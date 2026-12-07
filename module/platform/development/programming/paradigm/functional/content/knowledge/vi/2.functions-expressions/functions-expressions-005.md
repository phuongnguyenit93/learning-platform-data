# Hàm toàn phần (total function) và hàm bộ phận (partial function)

Trong lập trình hàm (*functional programming*), câu hỏi quan trọng không chỉ là “hàm nhận gì và trả gì?”, mà còn là **“hàm có xác định được kết quả cho mọi đầu vào thuộc miền mà nó tuyên bố chấp nhận không?”**. Câu hỏi này phân biệt **hàm toàn phần** (*total function*) và **hàm bộ phận** (*partial function*).

Bài thuộc chương **Hàm và biểu thức** của module **FUNCTIONAL_PROGRAMMING**. Kiến thức này giúp suy luận rõ ràng về miền đầu vào, nhánh lỗi, điều kiện dừng và cách hợp thành các hàm; đồng thời kết nối với hàm thuần, dữ liệu bất biến, hàm bậc cao và cách kiểm soát tác dụng phụ trong thiết kế phần mềm.

Sau bài học, người học có thể:

- Xác định miền đầu vào và đầu ra khi đánh giá tính toàn phần của một hàm.
- Phân biệt **hàm không xác định trên một số đầu vào** với **hàm trả về giá trị biểu diễn lỗi một cách có chủ đích**.
- Chuyển các thao tác có khả năng thất bại thành API tường minh bằng kiểu dữ liệu và kiểm tra đầu vào.
- Nhận ra rằng **hàm thuần** và **hàm toàn phần** là hai tiêu chí độc lập, và việc hợp thành đòi hỏi tính toàn phần của từng bước trong miền tương ứng.

## 1. Định nghĩa dựa trên miền xác định

Giả sử ta công bố một hàm từ tập đầu vào **A** sang tập kết quả **B**:

\[
f : A \to B
\]

- **Hàm toàn phần:** với **mọi** \(x \in A\), hàm xác định **đúng một** kết quả \(f(x) \in B\). Khi nói về chương trình thực thi, ta thường yêu cầu phép tính **kết thúc** với kết quả thuộc kiểu/miền đầu ra đã công bố.
- **Hàm bộ phận:** hàm chỉ xác định trên một tập con \(D \subseteq A\). Với \(x \in A \setminus D\), hàm có thể không cho kết quả hợp lệ, gây ngoại lệ hoặc không kết thúc. Ký hiệu toán học thường dùng là \(f : A \rightharpoonup B\).

Vì thế, **total hay partial phụ thuộc vào miền đầu vào đã định nghĩa**. Một công thức có thể là hàm bộ phận trên một miền rộng, nhưng là hàm toàn phần khi miền được giới hạn đúng.

| Hàm toán học | Miền công bố | Total hay partial? | Giải thích |
| --- | --- | --- | --- |
| \(f(x)=x^2\) | \(\mathbb{Z} \to \mathbb{Z}\) | Toàn phần | Số nguyên nào cũng có bình phương nguyên. |
| \(g(x)=1/x\) | \(\mathbb{R} \to \mathbb{R}\) | Bộ phận | Không xác định tại \(x=0\). |
| \(g(x)=1/x\) | \((\mathbb{R}\setminus\{0\}) \to \mathbb{R}\) | Toàn phần | Đã loại \(0\) khỏi miền được phép. |
| \(h(x)=\sqrt{x}\) | \(\mathbb{R} \to \mathbb{R}\) | Bộ phận | Không cho số thực khi \(x<0\). |
| \(h(x)=\sqrt{x}\) | \(\mathbb{R}_{\ge 0} \to \mathbb{R}_{\ge 0}\) | Toàn phần | Mọi đầu vào được phép đều có căn bậc hai thực không âm. |

**Điểm mấu chốt:** không thể chỉ nhìn thân hàm để kết luận nó toàn phần; cần biết **miền dữ liệu, các điều kiện tiền đề và mô hình kết quả**.

Trong ngôn ngữ lập trình, kiểu tĩnh như `number` hoặc `string[]` là cách mô tả miền, nhưng đôi khi **rộng hơn miền mà thuật toán thực sự xử lý được**.

## 2. Hàm bộ phận xuất hiện trong chương trình như thế nào?

Có nhiều cách một hàm không xử lý được hết miền đã công bố. Những biểu hiện thường gặp:

| Biểu hiện | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Ngoại lệ (*throw*) | Lấy phần tử đầu của mảng rỗng rồi ném lỗi | Một số đầu vào không trả kết quả thuộc kiểu đã khai báo. |
| Giá trị không hợp lệ cho nghiệp vụ | Chia cho \(0\) sinh `Infinity`/`NaN` trong JavaScript | Máy trả một giá trị, nhưng nó không thuộc miền kết quả hữu ích mà ta dự định. |
| Không kết thúc | Đệ quy không có nhánh dừng cho một số đầu vào | Không nhận được kết quả hữu hạn. |
| Trả về ngoài kỳ vọng | Lấy `items[0]` từ `[]` cho `undefined` | Nếu chữ ký chỉ hứa trả `T`, hợp đồng đầu ra có thể bị vi phạm. |
| Không phủ hết trường hợp | Thiếu nhánh xử lý cho một biến thể dữ liệu | Có đầu vào hợp lệ nhưng không có kết quả đúng hợp đồng. |

### Ví dụ 1: lấy phần tử đầu tiên

```ts
function firstOrThrow<T>(items: readonly T[]): T {
  for (const item of items) {
    return item;
  }

  throw new Error("Mảng rỗng không có phần tử đầu.");
}

firstOrThrow([10, 20]); // 10
firstOrThrow([]);       // ném lỗi
```

Chữ ký `readonly T[] -> T` cho thấy hàm **nhận cả mảng rỗng**, nhưng với `[]` nó không thể trả một giá trị `T`. Theo hợp đồng “trả `T` bình thường”, đây là hàm bộ phận. TypeScript không mã hóa ngoại lệ trong kiểu trả về `T`.

### Ví dụ 2: chia cho không

```ts
const quotient = (a: number, b: number): number => a / b;

quotient(12, 3); // 4
quotient(12, 0); // Infinity trong JavaScript
quotient(0, 0);  // NaN trong JavaScript
```

Khác với một số ngôn ngữ, JavaScript **không ném lỗi** khi thực hiện phép chia số thông thường cho \(0\). Vì thế cần nói rõ **hợp đồng mong muốn**: nếu ta cần *một thương là số hữu hạn*, hai trường hợp sau không đạt hợp đồng. Nếu hợp đồng chỉ là “trả một giá trị kiểu `number` theo ngữ nghĩa JavaScript”, phép toán vẫn cho kết quả kiểu `number`, kể cả `Infinity` hay `NaN`.

Điều này cho thấy “không hợp lệ với nghiệp vụ” **không tự động** đồng nghĩa “không xác định trong ngôn ngữ thực thi”; sự phân biệt phụ thuộc miền kết quả đã chọn.

### Ví dụ 3: thuật toán không dừng

```ts
function countdown(n: number): number {
  if (n === 0) return 0;
  return countdown(n - 1);
}

countdown(3);  // đi tới 0
countdown(-1); // không bao giờ tới 0 theo quy tắc đệ quy này
```

Trong mô hình tính toán lý tưởng, lời gọi `countdown(-1)` tiếp tục mãi; khi chạy JavaScript thực tế, thường kết thúc bằng lỗi tràn ngăn xếp (*stack overflow*). Nó không trả về kết quả bình thường của hàm. Các giá trị không nguyên, `NaN` hoặc `Infinity` cũng làm tiền đề “sẽ tới 0” không còn đúng.

## 3. Hai hướng thiết kế để làm rõ tính toàn phần

Với một hàm bộ phận, có hai hướng quen thuộc:

1. **Thu hẹp miền đầu vào**: chỉ cho phép các giá trị mà phép tính có nghĩa.
2. **Mở rộng miền đầu ra**: cho phép kết quả thành công **hoặc** một giá trị biểu diễn không thể tính được.

Hai hướng có thể kết hợp với nhau; lựa chọn phù hợp tùy dữ liệu đã được kiểm chứng hay đến từ bên ngoài.

```mermaid
flowchart TD
    A[Thao tác có đầu vào không hợp lệ] --> B{Thiết kế hợp đồng}
    B --> C[Thu hẹp miền đầu vào]
    B --> D[Mở rộng miền kết quả]
    C --> E[Kiểu NonEmptyArray]
    D --> F[Option hoặc Result]
    E --> G[Hàm có đầu vào hợp lệ]
    F --> H[Giá trị có nhánh thành công và thất bại]
    G --> I[Phép tính dễ suy luận]
    H --> I
```

### Hướng A: ràng buộc miền đầu vào bằng kiểu

Ví dụ, thay vì cho phép mọi mảng, chỉ chấp nhận **mảng chắc chắn có phần tử**:

```ts
type NonEmptyArray<T> = readonly [T, ...T[]];

function first<T>(items: NonEmptyArray<T>): T {
  return items[0];
}

const values: NonEmptyArray<number> = [10, 20];
first(values); // 10

// first([]); // Lỗi kiểu trong TypeScript ở vị trí gọi thông thường.
```

Miền công bố của `first` giờ là `NonEmptyArray<T>`, nên việc lấy phần tử đầu tiên có nghĩa với mọi giá trị trong miền đó. Đây là cách biến một phép tính bộ phận trên **mọi mảng** thành phép tính toàn phần trên **mảng không rỗng**.

Đổi lại, dữ liệu nhận từ API, file hoặc người dùng thường bắt đầu ở dạng mảng thông thường; ta phải **kiểm tra trước khi khẳng định nó không rỗng**. Kiểu TypeScript được kiểm tra lúc biên dịch, không tự kiểm tra dữ liệu runtime. `as`, `any`, JavaScript bên ngoài và dữ liệu không tin cậy vẫn có thể vượt qua bảo đảm kiểu.

### Hướng B: biểu diễn khả năng thiếu kết quả bằng `Option`

Nếu mảng rỗng là đầu vào bình thường, ta có thể trả về một trong hai trường hợp tường minh:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

function firstOption<T>(items: readonly T[]): Option<T> {
  // Vòng lặp trả ngay ở phần tử đầu, nếu có.
  for (const item of items) {
    return { tag: "some", value: item };
  }

  return { tag: "none" };
}

firstOption([10, 20]); // { tag: "some", value: 10 }
firstOption([]);       // { tag: "none" }
```

Giờ `firstOption` **trả một kết quả được định nghĩa cho cả mảng rỗng và không rỗng**. Lưu ý: “không có phần tử” được biểu diễn bằng **giá trị** `none`, chứ không làm hàm thất bại ngoài hợp đồng.

Dùng `Option<T>` thay vì chỉ `T | undefined` cũng giúp phân biệt mảng rỗng với mảng mà phần tử đầu **thực sự có giá trị `undefined`**.

```ts
function showFirst<T>(result: Option<T>): string {
  if (result.tag === "none") {
    return "Danh sách trống";
  }

  return `Phần tử đầu: ${String(result.value)}`;
}

showFirst(firstOption([5])); // "Phần tử đầu: 5"
showFirst(firstOption([]));  // "Danh sách trống"
```

### Hướng C: trả về `Result` khi cần lý do thất bại

Khi “không thể xử lý” có **nhiều nguyên nhân**, `Result<T, E>` truyền được thông tin lỗi có cấu trúc:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type DivideError =
  | "NON_FINITE_INPUT"
  | "ZERO_DENOMINATOR"
  | "NON_FINITE_RESULT";

function safeDivide(
  numerator: number,
  denominator: number
): Result<number, DivideError> {
  if (!Number.isFinite(numerator) || !Number.isFinite(denominator)) {
    return { ok: false, error: "NON_FINITE_INPUT" };
  }

  if (denominator === 0) {
    return { ok: false, error: "ZERO_DENOMINATOR" };
  }

  const value = numerator / denominator;

  // Hai toán hạng hữu hạn vẫn có thể cho kết quả Infinity do tràn số.
  if (!Number.isFinite(value)) {
    return { ok: false, error: "NON_FINITE_RESULT" };
  }

  return { ok: true, value };
}

safeDivide(12, 3); // { ok: true, value: 4 }
safeDivide(12, 0); // { ok: false, error: "ZERO_DENOMINATOR" }
```

Trong mô hình số JavaScript và với giả định hai tham số thực sự là `number`, hàm trên có nhánh trả `Result` cho mọi trường hợp, gồm `NaN`, vô cực, mẫu số bằng `0` và kết quả tràn thành vô cực.

Cả `Option` và `Result` đều không làm dữ liệu đầu vào *tự nhiên* hợp lệ hơn. Chúng **đưa khả năng thất bại vào kiểu kết quả**, để người gọi xử lý được bằng cùng cơ chế biểu thức và hợp thành như các giá trị thông thường.

## 4. Totality khác gì purity?

Đây là hai trục khác nhau:

- **Tính thuần (*purity*)** hỏi: kết quả có chỉ phụ thuộc đầu vào, và hàm có tránh tác dụng phụ quan sát được từ bên ngoài không?
- **Tính toàn phần (*totality*)** hỏi: với mọi đầu vào thuộc miền công bố, hàm có xác định được kết quả và kết thúc hay không?

| Loại | Ví dụ minh họa | Giải thích |
| --- | --- | --- |
| **Thuần + toàn phần** | `n => n * n` trên miền số nguyên toán học | Luôn có kết quả và không làm thay đổi trạng thái ngoài. |
| **Thuần + bộ phận** | Phép lấy phần tử đầu với miền là mọi danh sách, không có nhánh cho danh sách rỗng | Không cần tác dụng phụ để trở thành bộ phận; chỉ cần thiếu một trường hợp. |
| **Không thuần + toàn phần** | Hàm đọc bộ đếm dùng chung rồi trả về giá trị, trong mô hình bảo đảm đọc thành công | Mọi đầu vào có kết quả, nhưng phụ thuộc trạng thái ngoài. |
| **Không thuần + bộ phận** | Hàm đọc file rồi phân tích dữ liệu nhưng không xử lý trường hợp file mất hoặc nội dung lỗi | Vừa phụ thuộc I/O, vừa không bảo đảm có kết quả trên mọi trường hợp. |

Ví dụ rõ sự độc lập của hai tính chất:

```ts
let nextId = 0;

// Có tác dụng phụ: sửa biến ngoài, nhưng mỗi lần gọi thông thường đều trả số.
const allocateId = (): number => {
  nextId += 1;
  return nextId;
};

// Không sửa trạng thái ngoài nhưng có miền đầu vào gây ngoại lệ.
const requirePositive = (n: number): number => {
  if (n <= 0) throw new Error("Cần số dương.");
  return n;
};
```

Đánh giá tính toàn phần của `requirePositive` còn cần xem cách xử lý `NaN`: `NaN <= 0` là `false`, nên hàm trên trả `NaN`. Nếu hợp đồng yêu cầu **số dương hữu hạn**, nó cần kiểm tra cả `Number.isFinite(n)` và `n > 0`. TypeScript `number` tự nó không bảo đảm “hữu hạn” hoặc “số dương”.

Cũng cần phân biệt **ngoại lệ** với **tác dụng phụ**. Một hàm có thể tính toán hoàn toàn từ đầu vào rồi ném ngoại lệ cho trường hợp không hợp lệ; nó bộ phận theo hợp đồng kết quả bình thường nhưng không nhất thiết sửa trạng thái ngoài. Việc xem ngoại lệ như một hiệu ứng phụ thuộc vào cách mô hình hóa hiệu ứng của ngôn ngữ; không nên đồng nhất hai khái niệm.

## 5. Tính toàn phần khi dùng hàm bậc cao và hợp thành

FP khuyến khích ghép hàm nhỏ thành pipeline. Tuy nhiên, **hợp thành không tự động biến một hàm bộ phận thành hàm toàn phần**.

Giả sử `g: A -> B` và `f: B -> C`. Để `f(g(x))` có kết quả cho mọi `x` hợp lệ thuộc `A`, cần:

1. `g` xác định và kết thúc trên mọi `x` được phép.
2. Kết quả của `g` thuộc miền mà `f` chấp nhận.
3. `f` xác định và kết thúc trên các kết quả đó.

Không nhất thiết `f` phải toàn phần trên **mọi** giá trị có thể thuộc `B` nếu `g` chỉ sản sinh một tập con an toàn; nhưng hợp đồng và bất biến đó phải được làm rõ.

### `reduce` là ví dụ điển hình

```ts
const add = (a: number, b: number): number => a + b;

[2, 3, 4].reduce(add);    // 9
// [].reduce(add);        // TypeError: mảng rỗng không có giá trị ban đầu.

[].reduce(add, 0);        // 0
[2, 3, 4].reduce(add, 0); // 9
```

`reduce(add)` không hoạt động trên mảng rỗng. Với phép cộng, `0` là **phần tử đơn vị**: `0 + x = x`. Truyền giá trị khởi tạo `0` giúp biểu thức có trường hợp xác định cho mảng rỗng.

Dù vậy, một `reduce` có `initialValue` chưa chắc toàn phần nếu **callback** tự ném lỗi, không kết thúc hoặc yêu cầu điều kiện không được bảo đảm. Tương tự, callback của `map` hay `filter` có thể là hàm bộ phận.

### Ghép các bước có thể thất bại

Đừng bỏ qua nhánh `Result` khi tính bước tiếp theo. Ta có thể xây một hàm bậc cao nhỏ để nối các phép tính có thể thất bại:

```ts
function andThen<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok ? next(input.value) : input;
}

function reciprocal(value: number): Result<number, DivideError> {
  return safeDivide(1, value);
}

const half = andThen(
  safeDivide(100, 10), // { ok: true, value: 10 }
  reciprocal            // 1 / 10
);
// { ok: true, value: 0.1 }

const failed = andThen(safeDivide(5, 0), reciprocal);
// { ok: false, error: "ZERO_DENOMINATOR" }
```

`andThen` chỉ gọi bước sau **khi bước trước thành công**. Nhánh lỗi trở thành một phần bình thường của luồng dữ liệu, không bị bỏ quên hoặc cần ném ngoại lệ để thoát pipeline. Đây cũng là trực giác mở đầu cho thao tác kiểu `flatMap`/`bind` khi học **Monad**; chưa cần xem nó như một định nghĩa Monad đầy đủ hay kết luận hàm là toàn phần chỉ vì sử dụng `flatMap`.

**Lưu ý:** `andThen` chỉ kế thừa tính toàn phần nếu callback `next` toàn phần trên các giá trị có thể nhận và mã chạy trong các giả định hợp lệ. Nó không thể tự “sửa” callback không kết thúc.

**Liên hệ Functor và lazy evaluation:** thao tác kiểu `map` trên `Option`/`Result` gợi mở ý tưởng **Functor**: áp dụng một hàm cho giá trị bên trong ngữ cảnh. Tuy nhiên, callback ném ngoại lệ hoặc không dừng vẫn là vấn đề về tính toàn phần. Với **đánh giá lười** (*lazy evaluation*), lỗi hoặc phép tính không kết thúc có thể chỉ xuất hiện khi giá trị bị yêu cầu; trì hoãn đánh giá không tự biến một phép tính bộ phận thành toàn phần.

## 6. Điều kiện dừng và đệ quy

Trong lập trình hàm, đệ quy thường biểu diễn phép xử lý bằng cách chia bài toán thành các trường hợp nhỏ hơn. Muốn lập luận rằng một hàm đệ quy là toàn phần, cần chứng minh:

- **Trường hợp cơ sở** (*base case*) được định nghĩa.
- **Bước đệ quy tiến gần tới cơ sở** theo một thước đo giảm dần.
- **Không có đường đi hợp lệ nào lặp vô hạn** hoặc gọi lại với trạng thái không tiến triển.

Ví dụ với miền số nguyên không âm, định nghĩa toán học:

\[
S(0) = 0, \qquad S(n) = n + S(n-1)\quad (n>0)
\]

Với mọi \(n \in \mathbb{N}_0\), số lần gọi đệ quy giảm theo \(n\) và cuối cùng đến \(0\); đó là một lập luận kết thúc. Nếu công bố miền là **toàn bộ số nguyên**, trường hợp số âm chưa được giải quyết.

Trong JavaScript/TypeScript, một hiện thực đệ quy trực tiếp còn bị giới hạn bởi ngăn xếp và kiểu số hữu hạn. Vì thế nên phân biệt **toàn phần trong mô hình toán học** với **khả năng chạy an toàn cho mọi kích thước đầu vào trong môi trường thực tế**. Khi cần hỗ trợ dữ liệu lớn, có thể dùng vòng lặp, cấu trúc giảm dần có kiểm soát hoặc thuật toán khác sau khi đã đặt rõ giới hạn miền.

## 7. Ranh giới I/O, lỗi dự kiến và lỗi lập trình

Không phải mọi thao tác có khả năng thất bại đều nên biến thành `Option` hoặc `Result` ngay tại mọi cấp.

| Tình huống | Hướng xử lý thường phù hợp | Lý do |
| --- | --- | --- |
| Danh sách có thể rỗng theo nghiệp vụ | `Option<T>` hoặc miền `NonEmptyArray<T>` | “Không có phần tử” là trạng thái cần dự liệu. |
| Dữ liệu nhập không thỏa quy tắc | `Result<T, ValidationError>` | Người gọi cần lý do để phản hồi hoặc sửa đầu vào. |
| Chia số, có thể gặp mẫu số bằng 0 | Ràng buộc mẫu số hoặc `Result` | Làm rõ miền kết quả mong muốn. |
| Gọi dịch vụ mạng, đọc file | Xử lý ngoại lệ/rejection tại ranh giới I/O và chuyển lỗi dự kiến thành kết quả có kiểu khi hữu ích | I/O phụ thuộc hệ thống bên ngoài và có nhiều kiểu thất bại. |
| Bất biến nội bộ bị phá vỡ do lỗi chương trình | Có thể *fail fast*, ghi nhận lỗi và sửa nguyên nhân | Không phải lỗi lập trình nào cũng nên biến thành giá trị lỗi bị nuốt im lặng. |

Ví dụ điều phối bất biến và tác dụng phụ có ranh giới rõ:

```ts
type ServiceError =
  | DivideError
  | "SAVE_FAILED";

async function calculateAndSave(
  total: number,
  count: number,
  saveAverage: (value: number) => Promise<void>
): Promise<Result<number, ServiceError>> {
  const average = safeDivide(total, count);

  if (!average.ok) {
    return average;
  }

  try {
    await saveAverage(average.value);
    return average;
  } catch {
    return { ok: false, error: "SAVE_FAILED" };
  }
}
```

`safeDivide` là phần tính toán không cần I/O. `calculateAndSave` là phần **có tác dụng phụ** và diễn đạt lỗi lưu dữ liệu dự kiến bằng `Result`. Một `Promise<Result<...>>` vẫn có thể không kết thúc nếu dịch vụ treo, bị hủy, hoặc lỗi khác xảy ra ngoài phần `try`; **kiểu trả về không tự chứng minh tổng quát tính toàn phần** của thao tác I/O.

Để giữ hợp đồng đáng tin cậy, cần thống nhất ranh giới xác thực đầu vào, quy tắc timeout/hủy và cách chuyển lỗi dự kiến ở nơi thích hợp.

## 8. Ngộ nhận phổ biến

| Nhận định | Đánh giá |
| --- | --- |
| “Hàm có kiểu trả về `T` thì luôn trả `T`.” | **Sai.** Nó vẫn có thể ném lỗi, lặp vô hạn hoặc bị gọi từ dữ liệu runtime không đúng kiểu. |
| “Hàm không có tác dụng phụ là hàm toàn phần.” | **Sai.** Hàm thuần vẫn có thể thiếu nhánh cho một đầu vào hoặc không kết thúc. |
| “Trả `none` tức là hàm không xác định.” | **Sai.** Nếu `none` thuộc kiểu đầu ra, đó là **kết quả đã được định nghĩa**. |
| “Chỉ cần thêm `try/catch` là mọi hàm đều toàn phần.” | **Sai.** Vẫn còn các vấn đề như không kết thúc, lỗi không được bắt, và hợp đồng đầu ra không đầy đủ. |
| “Thêm giá trị ban đầu cho `reduce` sẽ bảo đảm toàn phần.” | **Chưa đủ.** Callback và miền giá trị tích lũy cũng phải được xét. |
| “TypeScript bảo đảm dữ liệu từ JSON khớp với kiểu khai báo.” | **Sai.** Kiểu TypeScript không tự xác thực dữ liệu khi chạy. |
| “Một hàm dùng `Result` chắc chắn không bao giờ thất bại.” | **Sai.** Việc dùng kiểu trả về có cấu trúc chỉ làm **những thất bại được mô hình hóa** trở nên tường minh. |

## 9. Tự kiểm tra

**Câu 1.** Xem hai chữ ký toán học sau. Cái nào toàn phần?

\[
f:\mathbb{Z}\to\mathbb{Z},\quad f(x)=x+1
\]
\[
g:\mathbb{Z}\to\mathbb{Z},\quad g(x)=10/x
\]

**Đáp án:** `f` toàn phần trên số nguyên; `g` bộ phận do không xác định ở \(x=0\) và với nhiều giá trị nguyên khác, \(10/x\) không phải số nguyên (ví dụ \(x=3\)). Cần xem **cả miền vào lẫn miền ra**.

**Câu 2.** Hàm dưới đây có toàn phần trên `readonly string[]` không?

```ts
function longest(items: readonly string[]): string {
  if (items.length === 0) {
    throw new Error("Thiếu dữ liệu");
  }

  return items.reduce(
    (best, current) => current.length > best.length ? current : best
  );
}
```

**Đáp án:** Không, vì mảng rỗng là đầu vào hợp lệ theo chữ ký nhưng gây ngoại lệ. Có thể đổi miền sang `NonEmptyArray<string>`, hoặc trả `Option<string>` nếu mảng rỗng là trường hợp bình thường.

**Câu 3.** Vì sao `safeDivide` trả `Result<number, DivideError>` có thể được xem là toàn phần đối với các giá trị `number` thông thường của JavaScript, nhưng không chứng minh mọi chương trình gọi nó đều toàn phần?

**Đáp án:** Hàm xử lý rõ ràng cả trường hợp thành công và không thành công cho miền `number`. Tuy nhiên chương trình gọi nó còn có thể dùng callback không kết thúc, phụ thuộc I/O, vượt qua kiểm tra kiểu hoặc diễn giải `Result` sai.

**Câu 4.** Khi thiết kế chức năng tính giá trung bình của một nhóm, hãy chọn chữ ký phù hợp nhất với nhu cầu: **không có phần tử nào** là tình huống người dùng có thể gặp bình thường.

**Gợi ý đáp án:**

```ts
type AverageError = "EMPTY_GROUP" | "NON_FINITE_VALUE";

function average(values: readonly number[]): Result<number, AverageError> {
  if (values.length === 0) {
    return { ok: false, error: "EMPTY_GROUP" };
  }

  if (!values.every(Number.isFinite)) {
    return { ok: false, error: "NON_FINITE_VALUE" };
  }

  const total = values.reduce((sum, value) => sum + value, 0);
  const result = total / values.length;

  if (!Number.isFinite(result)) {
    return { ok: false, error: "NON_FINITE_VALUE" };
  }

  return { ok: true, value: result };
}
```

Vì không thể bảo đảm đầu vào luôn có phần tử, `Result` cho phép xử lý trường hợp trống một cách bình thường. Hàm cũng kiểm tra các giá trị số không hữu hạn và kết quả tràn số theo hợp đồng đã chọn.

## 10. Checklist khi đọc hoặc thiết kế một hàm

Trước khi gọi một hàm là “total”, hãy kiểm tra:

1. **Miền vào:** những giá trị nào thực sự được phép? Có mảng rỗng, số `0`, `null`, `NaN`, giá trị ngoài khoảng hoặc dữ liệu không tin cậy không?
2. **Miền ra:** kết quả bình thường là gì? Các giá trị biểu diễn lỗi có nằm trong kiểu trả về và được mô tả rõ không?
3. **Tất cả nhánh:** mỗi đầu vào hợp lệ có đường trả kết quả không? Có ngoại lệ hoặc nhánh chưa phủ không?
4. **Điều kiện dừng:** với vòng lặp/đệ quy, có lập luận tiến tới kết thúc không?
5. **Hợp thành:** đầu ra của bước trước có thuộc miền hợp lệ của bước sau không? Callback có thể thất bại không?
6. **Ranh giới thế giới thực:** dữ liệu runtime, giới hạn số/ngăn xếp và I/O có được xử lý phù hợp với hợp đồng không?

Kỹ năng chính của bài học là **làm rõ miền và trường hợp thất bại trước khi hợp thành các phép tính**. Khi điều kiện tiền đề được biểu diễn bằng kiểu dữ liệu, hoặc trường hợp không thành công được trả thành `Option`/`Result`, luồng xử lý thường trở nên dễ đọc, dễ kiểm thử và ít dựa vào các giả định ẩn hơn.
