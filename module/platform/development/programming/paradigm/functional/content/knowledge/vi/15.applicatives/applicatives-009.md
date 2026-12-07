# Quan hệ giữa Applicative, Functor và việc kết hợp ngữ cảnh

Trong lập trình hàm (**FUNCTIONAL_PROGRAMMING**), nhiều phép tính không xử lý một giá trị đơn lẻ: dữ liệu có thể nằm trong danh sách, có thể vắng mặt, có thể thất bại, hoặc được tạo từ một công việc bất đồng bộ. **Functor** giúp áp dụng hàm vào giá trị nằm bên trong một ngữ cảnh. **Applicative** đi thêm một bước: kết hợp **nhiều giá trị đang nằm trong các ngữ cảnh** để tạo một kết quả cũng mang ngữ cảnh ấy.

Chẳng hạn, việc định dạng **một** số lượng có thể thực hiện bằng map trên Option. Nhưng để tạo nhãn gồm **số lượng và đơn giá**, cả hai đều có thể thiếu; ta cần một phép kết hợp hai Option mà vẫn tôn trọng trạng thái thiếu dữ liệu. Tương tự, muốn xây dựng một đối tượng từ nhiều trường nhập liệu độc lập, ta cần quyết định khi nào trả lỗi đầu tiên và khi nào tích lũy các lỗi.

Bài thuộc chương **Applicative** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là mối quan hệ giữa Functor, Applicative và phép kết hợp ngữ cảnh ở mức mô hình ngôn ngữ: hàm bậc cao, hợp thành, dữ liệu bất biến, suy luận về tác dụng phụ và các đánh đổi khi thiết kế phần mềm. Các ví dụ dùng TypeScript nhưng không yêu cầu thư viện lập trình hàm chuyên dụng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **map** chỉ cần một ngữ cảnh, còn **Applicative** có thể ghép nhiều ngữ cảnh.
2. Đọc và sử dụng ba phép toán **pure/of**, **ap** và **map2/lift2**, đồng thời hiểu cách map được suy ra từ pure và ap.
3. Áp dụng Applicative cho **Option**, **Result** và **Array**; chỉ ra ý nghĩa riêng của việc kết hợp trong từng trường hợp.
4. Phân biệt **Result dừng ở lỗi đầu tiên** với **Validation tích lũy lỗi độc lập**.
5. Phát biểu các luật Applicative cơ bản, chỉ ra giới hạn khi hàm có tác dụng phụ hoặc khi kiểu dữ liệu có ngữ nghĩa đặc biệt.
6. Chọn giữa Functor, Applicative và Monad khi xây dựng pipeline biến đổi và xử lý dữ liệu.

## 1. Functor xử lý một ngữ cảnh; Applicative kết hợp nhiều ngữ cảnh

Giả sử có một hàm thuần túy biến đổi một số thành nhãn:

~~~ts
const showPrice = (amount: number): string => amount + " đồng";
~~~

Nếu số tiền là **Option<number>**, ta có thể dùng map: với Some thì định dạng; với None thì giữ nguyên trạng thái không có dữ liệu.

~~~text
Option<number> --map(showPrice)--> Option<string>
~~~

Nhưng nếu cần tính thành tiền từ **Option<number> cho số lượng** và **Option<number> cho đơn giá**, map của một Option chưa giải thích phải ghép Option thứ hai như thế nào:

~~~text
Option<number> (số lượng) ------\
                                +--> Option<number> (thành tiền)
Option<number> (đơn giá) -------/
~~~

Đây là nhu cầu của Applicative: **đưa một hàm nhiều đối số vào làm việc với nhiều giá trị được bọc trong cùng kiểu ngữ cảnh**.

Hai chữ ký khái niệm:

~~~text
Functor:
map  : F<A> -> (A -> B) -> F<B>

Applicative:
pure : A -> F<A>
ap   : F<(A -> B)> -> F<A> -> F<B>

Hàm tiện ích có thể suy ra:
map2 : F<A> -> F<B> -> (A -> B -> C) -> F<C>
~~~

Ký hiệu F<A> biểu thị một **kiểu chứa/điều phối giá trị A**, không phải một đối tượng hàm JavaScript thông thường. Với Result, cần giữ cố định kiểu lỗi E, tức ngữ cảnh sẽ có dạng F<A> = Result<E, A>. Trong TypeScript thuần, không có cách biểu diễn đầy đủ kiểu cao hơn (*higher-kinded types*) dưới dạng một interface đơn giản, vì vậy ta sẽ dùng các hàm cụ thể cho từng cấu trúc.

### So sánh nhanh

| Cấu trúc | Câu hỏi giải quyết | Phép toán tiêu biểu |
| --- | --- | --- |
| **Functor** | Có một F<A>; làm sao biến đổi A thành B mà giữ F? | map |
| **Applicative** | Có nhiều F<A>, F<B>; làm sao kết hợp theo hàm A × B → C? | pure, ap, map2 |
| **Monad** | Sau khi lấy A, làm sao **chọn bước tiếp theo** trả F<B> dựa vào chính A? | flatMap/bind |

Applicative có khả năng của Functor: một Applicative hợp lệ cung cấp hoặc có thể suy ra phép map. Ngược lại, **chỉ biết map không đủ** để suy ra một cách ghép nhiều ngữ cảnh theo các luật Applicative.

## 2. Ba phép toán nền tảng: pure, ap và map2

### 2.1. pure (hoặc of): đưa giá trị thuần vào ngữ cảnh

**pure(x)** đặt một giá trị x vào ngữ cảnh F mà không thay đổi nội dung x:

~~~text
pure(7):
  Option  -> Some(7)
  Result  -> Ok(7)
  Array   -> [7]            (với Applicative tích Descartes)
~~~

Pure **không có nghĩa** rằng mọi giá trị được bọc trước đó đều được tính bởi một hàm thuần túy; đây là tên của một phép toán đại số. Với Option, pure không phải phép đọc dữ liệu tùy chọn, mà là **tạo Some** từ một giá trị đã có. Với Result, pure không phải phép có thể lỗi, mà là **tạo Ok**.

### 2.2. ap: áp dụng một hàm cũng đang nằm trong ngữ cảnh

**ap(ff, fa)** nhận:

- ff: giá trị kiểu F<(A → B)>, nghĩa là **hàm A → B đã được bọc trong F**;
- fa: giá trị kiểu F<A>;
- kết quả: F<B>.

Với Option:

~~~text
ap(Some(n => n * 2), Some(3)) = Some(6)
ap(None,             Some(3)) = None
ap(Some(n => n * 2), None)    = None
~~~

Tư duy này có vẻ lạ lúc đầu vì **hàm cũng được bọc**. Nhưng từ đó, ta có thể ánh xạ qua nhiều ngữ cảnh bằng kỹ thuật **currying**: đổi hàm hai tham số thành hàm nhận tham số đầu rồi trả về hàm nhận tham số thứ hai.

~~~ts
const multiply = (a: number, b: number): number => a * b;

const curriedMultiply =
  (a: number) =>
  (b: number): number =>
    multiply(a, b);

console.log(curriedMultiply(3)(5)); // 15
~~~

### 2.3. map2/lift2: kết hợp hai ngữ cảnh bằng hàm hai tham số

Thường ta không cần cầm trực tiếp một F chứa hàm. API **map2** tiện đọc hơn:

~~~text
map2(fa, fb, combine)

fa      : F<A>
fb      : F<B>
combine : (A, B) -> C
result  : F<C>
~~~

Ví dụ:

~~~text
map2(Some(2), Some(100), (quantity, unitPrice) => quantity * unitPrice)
  = Some(200)
~~~

**map2 và lift2** thường diễn đạt cùng mục tiêu nhưng có thể khác thứ tự đối số và cách curry giữa các thư viện. Khi dùng một thư viện cụ thể, phải đọc chữ ký API của chính thư viện ấy.

## 3. Cài đặt Option để thấy mối quan hệ Functor–Applicative

Ta định nghĩa Option là tổng của hai trường hợp:

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };

function some<A>(value: A): Option<A> {
  return { tag: "some", value };
}

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return input.tag === "some" ? some(f(input.value)) : none;
}

function pureOption<A>(value: A): Option<A> {
  return some(value);
}

function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>,
): Option<B> {
  if (wrappedFunction.tag === "none") return none;
  if (wrappedValue.tag === "none") return none;
  return some(wrappedFunction.value(wrappedValue.value));
}
~~~

Khi có đầy đủ dữ liệu, apOption thực thi hàm; nếu **một trong hai ngữ cảnh là None**, kết quả là None. Ta không phải tự quyết định nhiều nhánh kiểm tra ở mỗi lời gọi.

### 3.1. map có thể suy ra từ pure và ap

~~~ts
function mapViaAp<A, B>(
  input: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return apOption(pureOption(f), input);
}

console.log(mapViaAp(some(4), n => n + 1));
// { tag: "some", value: 5 }

console.log(mapViaAp(none as Option<number>, n => n + 1));
// { tag: "none" }
~~~

Đẳng thức khái niệm:

~~~text
map(fa, f) = ap(pure(f), fa)
~~~

Điều này giải thích quan hệ **Applicative bao hàm khả năng Functor**. Trong một hiện thực Applicative, map và pure/ap phải **nhất quán**: chúng không thể tùy tiện thực hiện những kiểu biến đổi khác nhau.

### 3.2. Xây dựng map2 bằng map và ap

~~~ts
function map2Option<A, B, C>(
  fa: Option<A>,
  fb: Option<B>,
  combine: (a: A, b: B) => C,
): Option<C> {
  const partiallyApplied = mapOption(
    fa,
    a => (b: B): C => combine(a, b),
  );

  return apOption(partiallyApplied, fb);
}

const quantity: Option<number> = some(3);
const unitPrice: Option<number> = some(80);

const total = map2Option(
  quantity,
  unitPrice,
  (q, price) => q * price,
);

console.log(total); // Some(240)

console.log(
  map2Option(some(3), none as Option<number>, (q, price) => q * price),
); // None
~~~

Nhìn vào **partiallyApplied**: map qua fa biến **Option<A>** thành **Option<(B → C)>**. Sau đó ap đưa hàm được bọc ấy áp dụng lên **Option<B>**. Quy tắc Some/None tự động được duy trì.

Khi ba giá trị độc lập cùng cần thiết, ta có thể lặp lại ý tưởng:

~~~ts
function map3Option<A, B, C, D>(
  fa: Option<A>,
  fb: Option<B>,
  fc: Option<C>,
  combine: (a: A, b: B, c: C) => D,
): Option<D> {
  const partial = map2Option(
    fa,
    fb,
    (a, b) => (c: C) => combine(a, b, c),
  );
  return apOption(partial, fc);
}

const label = map3Option(
  some("A"),
  some(2),
  some("chiếc"),
  (sku, quantity, unit) => sku + ": " + quantity + " " + unit,
);
// Some("A: 2 chiếc")
~~~

## 4. Applicative của Result: kết hợp nhiều phép tính có thể lỗi

Result có hai trường hợp **Ok** hoặc **Err**. Khi dùng map, chỉ giá trị Ok được biến đổi. Với map2, cần một quy tắc ghép **hai Result**:

~~~ts
type Result<E, A> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

function ok<A>(value: A): Result<never, A> {
  return { tag: "ok", value };
}

function err<E>(error: E): Result<E, never> {
  return { tag: "err", error };
}

function mapResult<E, A, B>(
  input: Result<E, A>,
  f: (a: A) => B,
): Result<E, B> {
  return input.tag === "ok" ? ok(f(input.value)) : input;
}

function map2Result<E, A, B, C>(
  ra: Result<E, A>,
  rb: Result<E, B>,
  combine: (a: A, b: B) => C,
): Result<E, C> {
  if (ra.tag === "err") return ra;
  if (rb.tag === "err") return rb;
  return ok(combine(ra.value, rb.value));
}
~~~

Phép map2Result này có chiến lược **giữ lỗi đầu tiên theo thứ tự đối số**: nếu cả hai là Err, lấy lỗi của ra. Không cần cùng kiểu của giá trị thành công: A có thể là number và B là string.

~~~ts
const parsedQuantity: Result<string, number> = ok(3);
const parsedSku: Result<string, string> = ok("BK-01");

const line = map2Result(
  parsedQuantity,
  parsedSku,
  (quantity, sku) => ({ sku, quantity }),
);
// Ok({ sku: "BK-01", quantity: 3 })

const failedLine = map2Result(
  err<string>("Số lượng không hợp lệ"),
  err<string>("Mã sản phẩm trống"),
  (quantity: number, sku: string) => ({ sku, quantity }),
);
// Err("Số lượng không hợp lệ")
~~~

**Lưu ý quan trọng về thời điểm đánh giá:** JavaScript đánh giá hai đối số đầu tiên **trước khi gọi map2Result**. Vì vậy, map2Result trả lỗi đầu tiên **không có nghĩa** việc tính ra và rb ở nơi gọi đã được bỏ qua nếu cả hai được tạo bởi hàm có tác dụng phụ. Nếu cần thực sự dừng chạy ngay khi phép tính đầu lỗi, phải chủ động điều phối bằng thunk hoặc một cơ chế nối tiếp phù hợp.

~~~ts
function readQuantity(): Result<string, number> {
  console.log("Đọc số lượng");
  return err("Số lượng sai");
}

function readSku(): Result<string, string> {
  console.log("Đọc mã sản phẩm");
  return err("Mã sai");
}

map2Result(
  readQuantity(),
  readSku(),
  (quantity, sku) => ({ quantity, sku }),
);
// Cả hai câu log đều chạy khi đánh giá đối số.
// Sau đó kết quả mới là Err("Số lượng sai").
~~~

Về mặt mô hình, Applicative chủ yếu mô tả cách **kết hợp các kết quả trong ngữ cảnh**. Nó không tự quy định chiến lược lập lịch I/O hay bỏ qua tác vụ mà ứng dụng đã khởi chạy.

## 5. Validation: tại sao kết hợp ngữ cảnh có thể tích lũy lỗi?

Trong biểu mẫu đăng ký, các trường **tên**, **email** và **tuổi** có thể được kiểm tra độc lập. Người dùng thường muốn thấy **mọi lỗi cùng lúc**. Nếu dùng Result dừng ở lỗi đầu tiên, một lượt kiểm tra chỉ cho biết một vấn đề, dù các trường còn lại cũng sai.

Ta có thể dùng **Validation<E, A>**: thành công chứa A, thất bại chứa **danh sách lỗi E**. Applicative của Validation kết hợp các lỗi của những phép kiểm tra độc lập.

### 5.1. Mô hình Validation và map2

~~~ts
type Validation<E, A> =
  | Readonly<{ tag: "valid"; value: A }>
  | Readonly<{ tag: "invalid"; errors: readonly E[] }>;

function valid<A>(value: A): Validation<never, A> {
  return { tag: "valid", value };
}

function invalid<E>(...errors: E[]): Validation<E, never> {
  // Trong sản phẩm thật, nên bảo đảm có ít nhất một lỗi.
  return { tag: "invalid", errors };
}

function mapValidation<E, A, B>(
  input: Validation<E, A>,
  f: (a: A) => B,
): Validation<E, B> {
  return input.tag === "valid"
    ? valid(f(input.value))
    : input;
}

function map2Validation<E, A, B, C>(
  va: Validation<E, A>,
  vb: Validation<E, B>,
  combine: (a: A, b: B) => C,
): Validation<E, C> {
  if (va.tag === "invalid" && vb.tag === "invalid") {
    return invalid(...va.errors, ...vb.errors);
  }
  if (va.tag === "invalid") return va;
  if (vb.tag === "invalid") return vb;
  return valid(combine(va.value, vb.value));
}
~~~

Nếu cả hai đều Valid, hàm combine được gọi. Nếu chỉ một nhánh sai, giữ lỗi của nhánh đó. Nếu cả hai sai, nối danh sách lỗi theo **thứ tự đối số**. Một phép kết hợp lỗi như **nối danh sách** có tính kết hợp, làm nền tảng cho việc gộp ba hay nhiều kết quả độc lập.

So sánh:

~~~text
Result (giữ lỗi đầu tiên):
  Err(["Tên trống"]) + Err(["Email sai"])
    -> Err(["Tên trống"])

Validation (gộp lỗi):
  Invalid(["Tên trống"]) + Invalid(["Email sai"])
    -> Invalid(["Tên trống", "Email sai"])
~~~

Đây là **hai cách hiện thực Applicative khác nhau**, vì quy tắc kết hợp lỗi khác nhau. Việc lựa chọn tùy yêu cầu nghiệp vụ. Không nên nhầm **map của Result** với **khả năng tích lũy lỗi**: map đơn thuần chỉ đổi giá trị thành công; hành vi gộp lỗi được quyết định khi kết hợp **nhiều ngữ cảnh**.

### 5.2. Tạo đối tượng từ ba phép kiểm tra độc lập

~~~ts
type User = Readonly<{
  name: string;
  email: string;
  age: number;
}>;

function checkName(name: string): Validation<string, string> {
  return name.trim() === ""
    ? invalid("Tên không được để trống")
    : valid(name.trim());
}

function checkEmail(email: string): Validation<string, string> {
  return email.includes("@") && email.trim() !== ""
    ? valid(email.trim())
    : invalid("Email thiếu ký tự @");
}

function checkAge(age: number): Validation<string, number> {
  return Number.isSafeInteger(age) && age >= 18
    ? valid(age)
    : invalid("Tuổi phải từ 18 trở lên");
}

function map3Validation<E, A, B, C, D>(
  va: Validation<E, A>,
  vb: Validation<E, B>,
  vc: Validation<E, C>,
  combine: (a: A, b: B, c: C) => D,
): Validation<E, D> {
  const partial = map2Validation(
    va,
    vb,
    (a, b) => (c: C) => combine(a, b, c),
  );
  return map2Validation(partial, vc, (build, c) => build(c));
}

const checked = map3Validation(
  checkName("   "),
  checkEmail("invalid-email"),
  checkAge(21),
  (name, email, age): User => ({ name, email, age }),
);

// Invalid({
//   errors: ["Tên không được để trống", "Email thiếu ký tự @"]
// })
~~~

Cách thiết kế này giúp người dùng sửa nhiều trường cùng lúc. Hai kiểm tra tên/email không phụ thuộc kết quả của nhau; cả ba kiểm tra được **khai báo bằng dữ liệu gốc**. Hàm checkEmail ở đây là ví dụ minh họa rất đơn giản; kiểm tra email thực tế cần hợp đồng riêng và thường cần thêm bước xác minh khi sử dụng.

### 5.3. Vì sao thứ tự và cấu trúc lỗi quan trọng?

Nối danh sách lỗi có tính kết hợp:

~~~text
([e1] ++ [e2]) ++ [e3] = [e1] ++ ([e2] ++ [e3])
~~~

Nhưng nó **không giao hoán**:

~~~text
[e1] ++ [e2] != [e2] ++ [e1]
~~~

Applicative không đòi hỏi thay đổi thứ tự các giá trị. Khi hiển thị lỗi theo thứ tự trường nhập, việc giữ nguyên thứ tự gộp rất hữu ích. Trong hệ thống cần hiển thị không phụ thuộc thứ tự, ta có thể chuẩn hóa lỗi bằng một quy tắc riêng, nhưng phải nhất quán với hợp đồng UI và kiểm thử.

Validation tích lũy lỗi **không tự dừng sớm**. Nếu mỗi kiểm tra có tác dụng phụ, việc chạy tất cả có thể gây chi phí và hành vi mà ta không mong muốn; vì thế nên ưu tiên các phép kiểm tra trường **thuần túy**, và tách các bước I/O phức tạp ra khỏi logic gộp lỗi nếu cần.

## 6. Array là Applicative theo nhiều cách: tích Descartes

Array.map biến đổi từng phần tử trong một danh sách. Nhưng khi cần kết hợp **hai danh sách lựa chọn độc lập**, một cách hiểu Applicative tự nhiên là sinh ra **mọi cặp kết hợp có thể có**.

~~~ts
function pureArray<A>(value: A): A[] {
  return [value];
}

function apArray<A, B>(
  functions: readonly ((a: A) => B)[],
  values: readonly A[],
): B[] {
  const output: B[] = [];
  for (const f of functions) {
    for (const value of values) {
      output.push(f(value));
    }
  }
  return output;
}

function map2Array<A, B, C>(
  as: readonly A[],
  bs: readonly B[],
  combine: (a: A, b: B) => C,
): C[] {
  const partiallyApplied = as.map(
    a => (b: B) => combine(a, b),
  );
  return apArray(partiallyApplied, bs);
}

const colors = ["Đỏ", "Xanh"];
const sizes = ["S", "M", "L"];

const variants = map2Array(
  colors,
  sizes,
  (color, size) => color + "-" + size,
);

console.log(variants);
// ["Đỏ-S", "Đỏ-M", "Đỏ-L", "Xanh-S", "Xanh-M", "Xanh-L"]
~~~

Mỗi màu kết hợp với **tất cả kích cỡ**. Nếu danh sách có m và n phần tử, kết quả có tối đa **m × n** phần tử; với ba danh sách, số kết hợp có thể tăng theo tích ba kích thước. Đây là quy tắc **tích Descartes (Cartesian product)** và có thể tạo lượng dữ liệu rất lớn.

~~~text
Array<A>       × Array<B>         -> Array<(A, B)>
["Đỏ","Xanh"]  × ["S","M","L"]     -> 6 cặp
~~~

### 6.1. Khác với zip

Một ý nghĩa khác là **ghép phần tử cùng vị trí**:

~~~ts
function zipWith<A, B, C>(
  as: readonly A[],
  bs: readonly B[],
  combine: (a: A, b: B) => C,
): C[] {
  const result: C[] = [];
  const length = Math.min(as.length, bs.length);
  for (let i = 0; i < length; i++) {
    result.push(combine(as[i]!, bs[i]!));
  }
  return result;
}

console.log(zipWith([1, 2, 3], [10, 20], (a, b) => a + b));
// [11, 22]
~~~

**Tích Descartes** tạo mọi cặp; **zip** chỉ ghép theo vị trí và dừng khi một bên hết. Đây là **hai ý nghĩa kết hợp khác nhau**. Không thể lấy pureArray(x) = [x] của Applicative tích Descartes rồi thay ap bằng zipWith một cách tùy tiện: một số luật Applicative, như identity với danh sách dài hơn một phần tử, sẽ bị vi phạm. Một kiểu zip có Applicative hợp lệ cần thiết kế **pure** và ngữ cảnh tương ứng, ví dụ stream hằng vô hạn cho phiên bản zip trên stream.

### 6.2. Map và Applicative trên mảng có chi phí khác nhau

| Phép toán | Kích thước kết quả thường gặp | Khi phù hợp |
| --- | --- | --- |
| Array.map trên mảng N phần tử hiện diện | N | Đổi từng phần tử |
| map2Array với hai mảng M và N phần tử | M × N | Sinh mọi kết hợp |
| zipWith với hai mảng M và N phần tử | min(M, N) | Ghép theo vị trí |
| Array.filter | Từ 0 đến N | Loại phần tử không thỏa điều kiện |

Vì vậy, cùng từ **map2**, lựa chọn Applicative cụ thể quyết định ngữ nghĩa. Đừng mặc định “kết hợp hai danh sách” luôn có nghĩa ghép theo chỉ số.

## 7. Mô hình hóa quan hệ bằng công thức và sơ đồ

Trong một hiện thực Applicative hợp lệ, có thể xem **map** như trường hợp một ngữ cảnh của **ap**:

~~~text
map(fa, f) = ap(pure(f), fa)
~~~

Còn map2 có thể được xây dựng bằng **map và ap**:

~~~text
map2(fa, fb, combine)
  = ap(map(fa, a => (b => combine(a, b))), fb)
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    FA["F<A>"] --> M["map với curry(combine)"]
    M --> FF["F<(B → C)>"]
    FB["F<B>"] --> AP["ap"]
    FF --> AP
    AP --> FC["F<C>"]
    P["pure: C → F<C>"] -.-> FC
~~~

**Hàm tính toán combine** chỉ biết A và B. Phép map2 mới chịu trách nhiệm vận chuyển hàm đó qua ngữ cảnh F. Nhờ vậy có thể tái sử dụng cùng một phép tính thuần túy cho Option, Result, Validation hoặc Array mà không phải đưa các nhánh xử lý ngữ cảnh vào thân combine.

### 7.1. Applicative kết hợp các phép tính độc lập

Nếu phép tính thứ hai **không cần biết kết quả của phép tính thứ nhất để được tạo ra**, Applicative là công cụ thích hợp:

~~~text
F<A> và F<B> đã được mô tả độc lập
       |
       v
map2(fa, fb, combine) : F<C>
~~~

Điều này làm cấu trúc phụ thuộc rõ ràng: ứng dụng có thể biết trước cần hai nguồn dữ liệu. Tuy vậy, “độc lập” ở đây nói về **sự phụ thuộc dữ liệu của phép tính**, không có nghĩa hai nguồn được tự động chạy song song hoặc không bao giờ chia sẻ trạng thái ngoại vi.

## 8. Applicative và Monad: giới hạn của kết hợp độc lập

Nếu cần **dùng giá trị của bước đầu để quyết định bước tiếp theo**, map2 đơn giản không còn diễn đạt trọn vẹn nhu cầu. Ví dụ:

1. Đọc mã quốc gia đã hợp lệ.
2. **Dựa vào mã đó**, chọn danh mục phương thức giao hàng phù hợp.

Hàm ở bước 2 có kiểu **A → F<B>**, chứ không phải F<B> đã có sẵn trước khi biết A. **flatMap/bind** diễn đạt phép nối tiếp phụ thuộc này.

Ví dụ với Option:

~~~ts
function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

function shippingMethods(country: string): Option<readonly string[]> {
  if (country === "VN") return some(["standard", "express"]);
  if (country === "JP") return some(["air"]);
  return none;
}

const selectedCountry: Option<string> = some("VN");

const available = flatMapOption(
  selectedCountry,
  country => shippingMethods(country),
);
// Some(["standard", "express"])
~~~

Nếu country là None, bước shippingMethods không chạy. Nếu Some, hàm quyết định ngữ cảnh mới dựa vào giá trị country. Điều này khác với việc đưa vào **hai Option đã có** rồi kết hợp bằng map2.

| Câu hỏi | Functor | Applicative | Monad |
| --- | --- | --- | --- |
| Có một F<A> và hàm A → B? | Có | Có | Có |
| Ghép F<A> và F<B> độc lập bằng A × B → C? | Chưa đủ | Có | Có thể xây dựng |
| Bước sau có kiểu A → F<B>, phụ thuộc vào A? | Chưa đủ | Chưa đủ cho trường hợp tổng quát | Có |
| Phép toán nổi bật | map | pure, ap, map2 | flatMap/bind |

Một Monad hợp lệ có thể định nghĩa các thao tác Applicative tương thích, và Applicative có thể định nghĩa Functor tương thích. Nhưng **mỗi lớp trừu tượng có mục tiêu diễn đạt riêng**. Chọn phép toán đơn giản nhất đáp ứng bài toán sẽ giúp người đọc nhìn ra phụ thuộc của các bước.

### Vì sao Validation gộp lỗi có ý nghĩa riêng?

Nếu các kiểm tra độc lập, Applicative có thể **chạy/đánh giá theo chính sách ứng dụng và gộp lỗi từ cả hai bên**. Nếu bước sau phụ thuộc kết quả thành công của bước đầu, nó không thể được xác định đầy đủ khi bước đầu thất bại. Vì vậy một phép **flatMap dừng khi thất bại** thường có ngữ nghĩa khác với **map2Validation tích lũy lỗi**.

Không nên dùng tên “Monad” để suy rằng mọi ngữ cảnh Applicative đều có thể được nối tiếp bằng flatMap **với cùng quy tắc tích lũy**. Việc kết hợp các lỗi độc lập là điểm mạnh cụ thể của Applicative Validation.

## 9. Các luật Applicative và sự nhất quán với Functor

Cũng như Functor có luật identity và composition, Applicative có các luật về **pure** và **ap**. Chúng giúp kết quả không phụ thuộc cách viết biểu thức tương đương ở mức đại số.

### 9.1. Identity

Áp dụng hàm đồng nhất được bọc không được đổi giá trị theo ngữ nghĩa của ngữ cảnh:

~~~text
ap(pure(x => x), v) = v
~~~

Ví dụ:

~~~ts
const v: Option<number> = some(5);
const identity = (n: number): number => n;

console.log(apOption(pureOption(identity), v));
// Some(5)
~~~

Với Option và các cấu trúc tạo đối tượng mới, **bằng nhau về ngữ nghĩa** không bắt buộc là cùng tham chiếu JavaScript.

### 9.2. Homomorphism

Nếu cả hàm và giá trị đều được đưa vào ngữ cảnh bằng pure, kết quả tương đương với tính bình thường rồi mới pure:

~~~text
ap(pure(f), pure(x)) = pure(f(x))
~~~

Đây là lý do pure không nên tự ý thay đổi nội dung giá trị theo một quy tắc phụ.

### 9.3. Interchange

Với u là một hàm đang nằm trong ngữ cảnh và y là một giá trị thuần:

~~~text
ap(u, pure(y))
  =
ap(pure(f => f(y)), u)
~~~

Hai bên đều đưa y qua các hàm nằm trong u, theo cấu trúc ngữ cảnh hợp lệ.

### 9.4. Composition

Với u: F<(B → C)>, v: F<(A → B)> và w: F<A>, việc ghép các hàm phải nhất quán với ghép ứng dụng:

~~~text
compose(f, g) = x => f(g(x))

ap(ap(ap(pure(compose), u), v), w)
  =
ap(u, ap(v, w))
~~~

Trong ký hiệu trên, **compose** được hiểu ở dạng curry:

~~~ts
const compose =
  <B, C>(f: (b: B) => C) =>
  <A>(g: (a: A) => B) =>
  (a: A): C =>
    f(g(a));
~~~

Luật composition bảo đảm các bước áp dụng hàm lồng ngữ cảnh tương thích với phép hợp thành thông thường. Các luật được phát biểu cho một **bộ pure/ap cụ thể**; chỉ ghép hai hàm bất kỳ đúng kiểu TypeScript chưa đủ để có Applicative hợp lệ.

### 9.5. Quan hệ với hai luật Functor

Khi map được định nghĩa bằng **ap(pure(f), value)** và các luật Applicative đúng, ta có thể suy luận về hai luật Functor:

~~~text
map(v, id) = v

map(map(v, f), g)
  =
map(v, x => g(f(x)))
~~~

Nếu một API vừa cung cấp map trực tiếp vừa cung cấp pure/ap, hai cách biểu diễn **phải nhất quán**. Do đó, khi thiết kế một kiểu dữ liệu mới, viết mỗi hàm rồi kiểm tra độc lập là chưa đủ; cần kiểm tra cả quan hệ giữa chúng.

## 10. Applicative không quyết định thời điểm thực thi I/O

Nhiều bài toán cần kết hợp hai yêu cầu mạng hoặc hai phép đọc dữ liệu. Muốn trì hoãn việc khởi chạy, ta có thể biểu diễn công việc bất đồng bộ dưới dạng **Task<A> = () → Promise<A>**:

~~~ts
type Task<A> = () => Promise<A>;

function map2Task<A, B, C>(
  ta: Task<A>,
  tb: Task<B>,
  combine: (a: A, b: B) => C,
): Task<C> {
  return async () => {
    const [a, b] = await Promise.all([ta(), tb()]);
    return combine(a, b);
  };
}

const readName: Task<string> = async () => "Lan";
const readPoints: Task<number> = async () => 42;

const profile: Task<string> = map2Task(
  readName,
  readPoints,
  (name, points) => name + ": " + points + " điểm",
);

// Đến đây chưa thực thi thân của readName/readPoints.
// const text = await profile(); // Lúc gọi mới bắt đầu cả hai Task.
~~~

Ở ví dụ này, **map2Task chủ động dùng Promise.all** để bắt đầu hai Task trong cùng một lượt chạy và chờ cả hai. Đây là lựa chọn cài đặt; chữ “Applicative” tự thân **không ra lệnh thực thi song song**. Một hiện thực khác có thể chạy tuần tự nếu hợp đồng về thứ tự hiệu ứng yêu cầu.

Khi một Task thất bại, Promise.all từ chối kết quả tổng hợp, nhưng **không tự hủy** Task còn lại. Nếu có ghi dữ liệu, gửi thông báo hoặc thao tác không thể hoàn tác, phải xác định chính sách hủy, thử lại, idempotency và quản lý giao dịch theo đúng ngữ cảnh.

Một pure function được áp dụng qua Task có thể vẫn thuần túy; nhưng toàn bộ Task thực hiện I/O **không trở thành hàm thuần túy** chỉ vì được ghép bằng map2. Điều hữu ích là ta **thể hiện rõ phần kết hợp dữ liệu và phần thực thi tác dụng phụ**.

## 11. Những sai lầm thường gặp

### 11.1. Nhầm map2 với một lần map

Map đổi phần giá trị **trong một ngữ cảnh**. Map2 ghép dữ liệu từ **hai ngữ cảnh**. Nếu cố viết các nhánh xử lý None và Err thủ công ở mỗi bước, mã dễ lặp logic và thiếu nhất quán; nhưng cũng không nên dùng Applicative cho phép tính chỉ cần map đơn giản.

### 11.2. Cho rằng pure xử lý được lỗi hoặc trạng thái thiếu

**pureOption(x)** tạo Some(x), **pureResult(x)** tạo Ok(x). Chúng không tự xác thực x hoặc xử lý API lỗi. Muốn tạo None/Err phải có quy tắc kiểm tra hoặc nguồn dữ liệu thực tế.

### 11.3. Dùng map2Result và kỳ vọng mọi lỗi đều được thu thập

Map2Result ở mục 4 ưu tiên lỗi ra. Khi yêu cầu hiển thị **tất cả lỗi kiểm tra độc lập**, hãy chọn kiểu Validation cùng quy tắc tích lũy lỗi; đừng tự thêm hành vi này vào map thông thường.

### 11.4. Dùng tích Descartes với tập dữ liệu quá lớn

Ghép 1.000 lựa chọn ở mỗi bên có thể tạo **1.000.000 cặp**, chưa kể kết hợp các chiều khác. Cần giới hạn đầu vào, dùng iterator hoặc lọc/giảm miền lựa chọn khi nghiệp vụ cho phép.

### 11.5. Gộp các phép tính thật ra có phụ thuộc

Nếu phép tính thứ hai phải biết giá trị của phép tính đầu tiên để **chọn công việc tiếp theo**, dùng flatMap/bind hoặc một cấu trúc điều phối rõ ràng. Applicative hữu ích nhất khi các ngữ cảnh đầu vào đã được xác định độc lập.

### 11.6. Bỏ qua luật hoặc tác dụng phụ

Hai hàm có chữ ký pure và ap hợp kiểu chưa chắc tạo Applicative hợp lệ. Luật identity/homomorphism/interchange/composition phải đúng theo quan hệ tương đương phù hợp. Nếu hàm kết hợp ghi log, sửa đối tượng dùng chung hoặc phụ thuộc thời điểm, thay đổi cách nhóm có thể làm khác hành vi quan sát được.

### 11.7. Nhầm nguyên lý với cơ chế TypeScript

TypeScript không tự có **higher-kinded types** như một số ngôn ngữ lập trình hàm khác; việc dùng các hàm cụ thể như map2Option hay map2Result là hợp lý cho bài học và codebase vừa phải. Trong thư viện FP, có thể gặp các giao diện mô phỏng HKT phức tạp hơn để viết code đa hình theo F; không nên thêm lớp trừu tượng đó nếu chưa có nhu cầu tái sử dụng thực sự.

## 12. Lựa chọn mô hình phù hợp trong ứng dụng

| Nhu cầu | Công cụ thường hợp lý | Vì sao |
| --- | --- | --- |
| Định dạng một giá trị đã có trong Option | mapOption | Chỉ biến đổi một ngữ cảnh |
| Ghép số lượng và đơn giá, cả hai tùy chọn | map2Option | Cần cả hai giá trị; thiếu một thì None |
| Ghép hai Result và ưu tiên lỗi đầu | map2Result | Hợp đồng xử lý một lỗi rõ ràng |
| Xác thực nhiều trường độc lập và hiện mọi lỗi | map2Validation / map3Validation | Kết hợp danh sách lỗi từ nhiều nhánh |
| Sinh mọi cặp biến thể màu × kích cỡ | map2Array (Cartesian) | Cần toàn bộ tổ hợp |
| Ghép cặp theo vị trí | zipWith / kiểu Zip chuyên biệt | Ngữ nghĩa khác tích Descartes |
| Chọn danh mục tiếp theo theo kết quả bước trước | flatMap/bind | Bước sau phụ thuộc giá trị trước |
| Kết hợp hai Task độc lập | map2Task với lịch thực thi rõ | Tách mô tả công việc và thời điểm chạy |

Một quy tắc thực hành: **diễn đạt phép tính thuần túy bằng hàm A × B → C trước**, sau đó chọn ngữ cảnh và cách ghép phù hợp. Việc này tách **logic nghiệp vụ** khỏi **quy tắc None/Err, tích lũy lỗi, tổ hợp danh sách hoặc thực thi Task**, giúp kiểm thử và thay đổi thiết kế dễ hơn.

## 13. Bài tập thực hành

### Bài 1 — Suy luận kết quả Option

Cho:

~~~ts
const a: Option<number> = some(4);
const b: Option<number> = some(5);
const c: Option<number> = none;
~~~

Hãy tính kết quả của map2Option(a, b, (x, y) => x + y), map2Option(a, c, (x, y) => x + y), và apOption(pureOption((n: number) => n * 2), a). Trường hợp nào hàm kết hợp không được gọi?

### Bài 2 — Rút map2 từ map và ap

Viết lại map2Option theo công thức:

~~~text
map2(fa, fb, f) = ap(map(fa, a => b => f(a, b)), fb)
~~~

Giải thích kiểu của giá trị sau bước map đầu tiên và tại sao kết quả trả về vẫn là Option<C>.

### Bài 3 — Kiểm tra lỗi độc lập

Một biểu mẫu nhập họ tên trống, email không có ký tự @ và tuổi 16. Hãy viết kết quả khi ghép ba kiểm tra qua map3Validation. So sánh với cách dùng map2Result theo thứ tự họ tên → email → tuổi. Trong trường hợp nào nên tích lũy lỗi?

### Bài 4 — Sinh các biến thể sản phẩm

Cho màu ["Đen", "Trắng"] và kích cỡ ["S", "M", "L"]. Dự đoán kết quả map2Array và số phần tử tạo ra. Sau đó so sánh với zipWith trên cùng hai danh sách.

### Bài 5 — Applicative hay Monad?

Phân loại các tình huống:

1. Đọc hai trường độc lập rồi ghép thành bản ghi.
2. Đọc mã người dùng rồi dựa vào mã đó để tạo yêu cầu lấy lịch sử giao dịch.
3. Đổi số lượng trong Some(3) thành chuỗi.
4. Gộp hai danh sách thông báo lỗi độc lập.

Nêu phép toán chủ đạo và lý do.

### Bài 6 — Kiểm tra các luật

Với Option đã cài đặt, hãy kiểm tra:

~~~text
ap(pure(id), Some(3)) = Some(3)
ap(pure(x => x + 2), pure(5)) = pure(7)
~~~

Thử tương tự với None. Giải thích vì sao so sánh cấu trúc/giá trị thích hợp hơn so sánh tham chiếu ===.

### Bài 7 — Thiết kế Task an toàn

Hai Task độc lập đọc cấu hình và danh sách sản phẩm. Hãy mô tả ưu/nhược của việc dùng Promise.all trong map2Task so với chạy tuần tự. Nếu một Task thất bại còn Task kia đang ghi dữ liệu, điều gì cần được kiểm soát?

### Gợi ý đáp án

- **Bài 1:** Some(9), None, Some(8). Khi một Option là None, hàm combine trong map2Option không được gọi.
- **Bài 2:** Sau map(fa), nhận Option<(B → C)>; ap cùng Option<B> tạo Option<C>. Currying đổi một hàm hai đối số thành hàm một đối số trả về hàm.
- **Bài 3:** Validation tích lũy ba lỗi theo thứ tự trường. Result giữ lỗi đầu theo hợp đồng. Nên tích lũy khi các kiểm tra độc lập và muốn báo mọi lỗi trong một lượt.
- **Bài 4:** Tích Descartes tạo 6 cặp; zip tạo 2 cặp theo vị trí. Hai mục tiêu là khác nhau.
- **Bài 5:** (1) Applicative; (2) Monad/flatMap; (3) Functor/map; (4) Applicative Validation hoặc phép nối tập lỗi tùy mô hình.
- **Bài 6:** Hai đẳng thức đúng theo ngữ nghĩa Option. Với None, ap(pure(id), None) = None. Object Some có thể được tạo mới nên !== về tham chiếu vẫn có thể bằng nhau về giá trị.
- **Bài 7:** Promise.all có thể giảm tổng thời gian chờ của hai tác vụ độc lập; chạy tuần tự có thể hữu ích khi cần hạn chế tải hoặc có ràng buộc thứ tự. Promise.all không tự hủy tác vụ khác khi một nhánh thất bại; cần chính sách hủy/rollback/idempotency phù hợp.

## Ghi nhớ

- **Functor** biểu diễn phép **map một hàm A → B vào một ngữ cảnh F<A>**; **Applicative** bổ sung **pure** và **ap** để kết hợp nhiều ngữ cảnh đã được xác định độc lập.
- Có thể suy ra **map(fa, f) = ap(pure(f), fa)** và xây dựng **map2** bằng map kết hợp với ap. Các hàm này phải tuân theo những luật Applicative và nhất quán với Functor.
- **Option** ghép dữ liệu nếu các nhánh đều Some; **Result** có thể giữ lỗi đầu; **Validation** có thể tích lũy mọi lỗi độc lập; **Array** theo tích Descartes sinh mọi tổ hợp.
- **Applicative và Monad** đều mở rộng khả năng Functor, nhưng **flatMap** của Monad còn diễn đạt bước tính tiếp theo phụ thuộc **giá trị đã nhận ở bước trước**.
- Quy tắc kết hợp ngữ cảnh **không tự quyết định** chạy song song, dừng tác vụ, bắt ngoại lệ hay bảo đảm tính thuần túy. Chi phí, thứ tự lỗi, trạng thái mutable và tác dụng phụ vẫn phải được thiết kế rõ ràng.

Khi phân biệt được **biến đổi một giá trị trong ngữ cảnh**, **kết hợp nhiều ngữ cảnh độc lập** và **nối tiếp phép tính phụ thuộc**, bạn sẽ biết khi nào nên dùng map, Applicative hay flatMap; từ đó thiết kế pipeline lập trình hàm dễ suy luận và kiểm thử hơn.
