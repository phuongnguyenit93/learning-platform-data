# Functor và phép map bảo toàn ngữ cảnh

Trong lập trình hàm (*functional programming*), ta thường làm việc với những giá trị **nằm trong một ngữ cảnh**: một số có thể tồn tại hoặc không (`Option<number>`), một kết quả có thể thành công hoặc thất bại (`Result<number, Error>`), hoặc nhiều giá trị nằm trong một danh sách (`Array<number>`). Ta muốn **biến đổi giá trị bên trong** mà vẫn tôn trọng cách ngữ cảnh đó vận hành.

**Functor** là tên của một cấu trúc trừu tượng cung cấp phép **ánh xạ hàm** (*map*) lên giá trị nằm trong ngữ cảnh, kèm **hai quy luật** về tính nhất quán: luật đồng nhất (*identity*) và luật hợp thành (*composition*). Cách nói “`map` bảo toàn ngữ cảnh” giúp hình dung đặc điểm của những Functor quen thuộc, nhưng phải hiểu đúng: **cách bảo toàn cụ thể do cấu trúc quyết định**; chỉ có hàm tên `map` thì chưa đủ để kết luận cấu trúc tuân theo các luật Functor.

Bài thuộc chương **Functor** của module **FUNCTIONAL_PROGRAMMING**. Kiến thức kết nối với tư duy **hàm thuần**, **dữ liệu bất biến**, **hàm bậc cao**, **hợp thành**, **đệ quy**, **lazy evaluation**, cùng sự phân biệt giữa `map` với `flatMap` khi học **Monad**. Ví dụ dùng TypeScript để làm rõ ý tưởng; ký hiệu toán học là mô hình trừu tượng, không đòi hỏi một thư viện TypeScript cụ thể.

## 1. Nhìn thấy “giá trị” và “ngữ cảnh”

Hãy bắt đầu từ một hàm thuần thông thường:

```ts
const double = (value: number): number => value * 2;

double(5); // 10
```

Khi dữ liệu được đặt trong ngữ cảnh, ta thường không thể áp dụng trực tiếp hàm `number → number` cho toàn bộ cấu trúc:

```ts
const numbers = [2, 5, 8];
// double(numbers); // Sai kiểu: number[] không phải number.
```

Thay vào đó, ta cần một cơ chế “đưa hàm vào trong”:

```ts
const doubled = numbers.map(double);
// [4, 10, 16]
```

`map` nhận **hàm biến đổi phần tử** và trả **danh sách kết quả**. Cách nhìn tổng quát là:

```text
f:      A ---------------> B

map(f): F<A> -----------> F<B>
        |                   |
        ngữ cảnh F          cùng kiểu ngữ cảnh F
```

Ký hiệu `F<A>` có nghĩa “giá trị kiểu `A` trong ngữ cảnh `F`”. Ở đây:

- `A` và `B` là **kiểu của giá trị bên trong**.
- `F` là **cách tổ chức ngữ cảnh**: `Array`, `Option`, `Result` với một kiểu lỗi cố định, `Tree`, v.v.
- `map` nhận một phép biến đổi `A → B` và tạo phép biến đổi `F<A> → F<B>`.

**Điểm phân biệt:** `map` thường **thay kiểu phần tử** từ `A` sang `B`, trong khi vẫn giữ **loại ngữ cảnh bên ngoài** (`Option` vẫn là `Option`, `Array` vẫn là `Array`). “Bảo toàn” không có nghĩa các giá trị, tham chiếu hay mọi chi tiết triển khai phải giữ nguyên.

| Ngữ cảnh | Trước `map` | Sau `map` | Điều quan trọng được giữ |
| --- | --- | --- | --- |
| Danh sách | `[2, 5]` | `["2", "5"]` | Thứ tự và số vị trí phần tử của danh sách thông thường |
| `Option` | `Some(5)` | `Some("5")` | Nhánh `Some` vẫn là `Some` |
| `Option` | `None` | `None` | Nhánh thiếu giá trị vẫn thiếu |
| `Result` | `Ok(5)` | `Ok("5")` | Nhánh thành công vẫn thành công |
| `Result` | `Err("invalid")` | `Err("invalid")` | Nhánh lỗi và thông tin lỗi được giữ lại |
| Cây nhị phân | Nút lá chứa `5` | Nút lá chứa `"5"` | Hình dạng các nhánh và nút lá |

Bảng trên mô tả **những triển khai `map` thông dụng được định nghĩa cụ thể trong bài**, không phải một danh sách bất biến bắt buộc của mọi Functor có thể tồn tại.

## 2. Kiểu của `map`: nâng hàm lên ngữ cảnh

Ở mức mô hình, phép ánh xạ có thể viết:

\[
\operatorname{map}_F : (A \to B) \to (F(A) \to F(B)).
\]

Một số API đổi thứ tự tham số thành `(F<A>, A → B) → F<B>`. Ý tưởng tương đương: **cho một phép biến đổi trên giá trị, nhận phép biến đổi trên giá trị có ngữ cảnh**.

Trong TypeScript có thể minh họa với mảng:

```ts
function mapArray<A, B>(
  items: readonly A[],
  transform: (value: A) => B
): B[] {
  return items.map(transform);
}

const countDigits = (n: number): number => String(n).length;

const lengths = mapArray([4, 12, 135], countDigits);
// [1, 2, 3]
```

Với mỗi lời gọi:

```text
A = number
B = number
F<A> = readonly number[]
F<B> = number[]
```

Hoặc biến đổi sang kiểu khác:

```ts
const labels = mapArray([3, 7], n => `#${n}`);
// labels: string[]; kết quả ["#3", "#7"]
```

### Functor không chỉ là một hàm `map`

Trong lý thuyết phạm trù (*category theory*), một Functor ánh xạ **đối tượng** của một phạm trù sang đối tượng của một phạm trù và ánh xạ **các morphism/mũi tên** một cách phù hợp. Khi quy chiếu sang lập trình hàm, ta thường quan tâm đến các **kiểu** và **hàm thuần** giữa chúng. Functor phải tôn trọng phép đồng nhất và phép hợp thành.

Vì thế, hai yếu tố cần thiết khi nói về một Functor lập trình là:

1. **Cách ánh xạ** hàm `A → B` thành phép toán trên `F<A>` và `F<B>`.
2. **Các quy luật** cho phép chứng minh việc ánh xạ nhất quán với đồng nhất và hợp thành.

Tên phương thức `map`, `fmap`, `Select` hay tên khác chỉ là lựa chọn API. Một phương thức tên `map` nhưng làm sai các luật thì **không phải** một triển khai Functor hợp lệ theo ý nghĩa đang xét.

### TypeScript và giới hạn biểu diễn kiểu `F`

Ký hiệu `F<A>` trong bài là cách viết khái niệm. TypeScript có generics nhưng **không có cú pháp higher-kinded type tổng quát tích hợp sẵn** theo cách viết một `interface Functor<F>` thông thường với `F<A>` cho mọi `F`. Các thư viện có thể mô phỏng bằng quy ước type-level riêng; ở đây ta viết `mapOption`, `mapResult`, `mapTree` để ví dụ tự chứa và có thể đọc được mà không cần thư viện.

## 3. Ví dụ nền tảng: `Option` bảo toàn trường hợp có hoặc không có giá trị

`Option<T>` mô hình hóa khả năng một giá trị **có mặt** hoặc **không có mặt**:

```ts
type Option<T> =
  | Readonly<{ tag: "some"; value: T }>
  | Readonly<{ tag: "none" }>;

const some = <T>(value: T): Option<T> => ({
  tag: "some",
  value
});

const none = <T>(): Option<T> => ({ tag: "none" });
```

Định nghĩa phép ánh xạ:

```ts
function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> {
  if (option.tag === "none") {
    return { tag: "none" };
  }

  return {
    tag: "some",
    value: transform(option.value)
  };
}
```

Áp dụng:

```ts
const price = some(125);
const formatted = mapOption(price, value => `${value} đ`);
// { tag: "some", value: "125 đ" }

const missingPrice: Option<number> = none<number>();
const missingFormatted = mapOption(
  missingPrice,
  value => `${value} đ`
);
// { tag: "none" }
```

Hai tính chất dễ nhận thấy:

- Với `Some(value)`, `mapOption` gọi `transform` **một lần** lên giá trị đó và trả `Some` chứa kết quả (giả sử callback kết thúc bình thường).
- Với `None`, **không có giá trị nào để biến đổi**, nên `mapOption` trả `None`; callback **không được gọi**.

```ts
let calls = 0;

const absent = mapOption(none<number>(), n => {
  calls += 1;
  return n * 2;
});

// absent.tag === "none"
// calls === 0
```

Đoạn đếm lời gọi dùng tác dụng phụ **chỉ để quan sát**. Trong thiết kế theo phong cách hàm, callback đưa vào `map` nên **thuần và kết thúc** để các quy luật có ý nghĩa đúng theo tương đương giá trị.

### “Bảo toàn ngữ cảnh” ở đây chính xác là gì?

`mapOption` **không tự tạo ra giá trị khi thiếu**, không đổi `None` thành `Some` và không xóa tình trạng có mặt khi callback trả giá trị hợp lệ. Nó chỉ biến đổi **nội dung của `Some`**. Nếu callback có kiểu `A → B`, `mapOption` có kiểu `Option<A> → Option<B>`.

Giả sử sản phẩm không có giá bán:

```ts
const currentPrice: Option<number> = none();
const result = mapOption(currentPrice, n => n * 0.9);
```

`result` vẫn là `None`. Bản thân `map` không quyết định giá mặc định. Nếu nghiệp vụ muốn áp dụng giá mặc định, cần **một thao tác khác** thể hiện lựa chọn đó:

```ts
function getOrElse<T>(option: Option<T>, fallback: T): T {
  return option.tag === "some" ? option.value : fallback;
}

getOrElse(result, 0); // 0 (chính sách fallback do người gọi chọn)
```

Việc giữ `None` là một quyết định có cấu trúc; việc chọn `0` là **quy tắc nghiệp vụ**, không thể được ngầm suy từ luật Functor.

## 4. `Result` bảo toàn đường thành công và đường lỗi

`Result<T, E>` phân biệt **giá trị thành công** với **lỗi đã được biểu diễn tường minh**:

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
```

Với kiểu lỗi `E` giữ cố định, ta có phép ánh xạ trên giá trị thành công:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  if (!result.ok) {
    return { ok: false, error: result.error };
  }

  return {
    ok: true,
    value: transform(result.value)
  };
}
```

Ví dụ:

```ts
type ParseError = "EMPTY" | "INVALID";

const good: Result<number, ParseError> = {
  ok: true,
  value: 12
};

const bad: Result<number, ParseError> = {
  ok: false,
  error: "INVALID"
};

mapResult(good, n => n * 2);
// { ok: true, value: 24 }

mapResult(bad, n => n * 2);
// { ok: false, error: "INVALID" }
```

`mapResult` **giữ nguyên lỗi trong nhánh `Err`**. Với `Ok`, nó biến đổi giá trị bên trong. Sơ đồ:

```mermaid
flowchart LR
    A["Result<A, E>"] --> B{"Nhánh hiện tại?"}
    B -->|Ok| C["Áp dụng f: A → B"]
    C --> D["Ok(valueB)"]
    B -->|Err| E["Giữ error: E"]
    E --> F["Err(error)"]
```

Điều này có ích khi phân tách **xử lý lỗi** và **biến đổi kết quả thành công**. Ví dụ một phép xác thực có thể trả `Err("INVALID")`; chuỗi `map` sau đó sẽ không chạy callback khi đã có lỗi.

**Không nên hiểu nhầm:** callback của `mapResult` có thể tự ném ngoại lệ nếu được viết như vậy; kiểu `Result` **không tự bắt ngoại lệ**. Nếu `transform` có khả năng thất bại và trả về một `Result` khác, chỉ dùng `map` có thể tạo **ngữ cảnh lồng nhau**. Đó là lý do cần phân biệt `map` và `flatMap` ở phần sau.

## 5. `Array.map` giữ cấu trúc danh sách theo từng vị trí

Mảng là Functor quen thuộc nhất trong JavaScript/TypeScript: `map` duyệt các vị trí phần tử hiện có và tính phần tử kết quả tương ứng.

```ts
const numbers = [1, 2, 3, 4];

const isEven = (n: number): boolean => n % 2 === 0;
const flags = numbers.map(isEven);
// [false, true, false, true]
```

Ta đổi **kiểu giá trị bên trong** từ `number` sang `boolean`; mảng vẫn là mảng, các phần tử ở **cùng thứ tự** như trước và số vị trí vẫn bằng nhau.

Đối chiếu với hai hàm bậc cao khác:

```ts
const data = [1, 2, 3, 4];

data.map(n => n * 10);               // [10, 20, 30, 40]
data.filter(n => n % 2 === 0);       // [2, 4]
data.flatMap(n => [n, n + 100]);     // [1, 101, 2, 102, 3, 103]
```

- `map` biến đổi **mỗi phần tử** trong ngữ cảnh mảng theo quy tắc tương ứng.
- `filter` có thể **loại bỏ** phần tử nên số lượng có thể thay đổi.
- `flatMap` có thể **mở rộng/gộp** các mảng bên trong, nên số lượng có thể thay đổi.

`filter` và `flatMap` đều rất hữu ích, nhưng chúng **không phải phép `map` của Functor mảng** đang xét.

**Chi tiết JavaScript cần biết:** đối với một *sparse array* có vị trí trống (*hole*), `Array.prototype.map` bỏ qua callback tại các vị trí trống và giữ các vị trí trống tương ứng trong kết quả. `map` cũng trả một mảng mới; về danh tính tham chiếu, kết quả không phải chính mảng ban đầu.

```ts
const original = [1, 2];
const copied = original.map(x => x);

copied !== original; // true: là hai đối tượng mảng khác nhau.
```

Vì vậy luật Functor được đọc theo **tương đương giá trị/cấu trúc quan sát phù hợp**, không phải buộc hai đối tượng JavaScript có cùng `===`/`Object.is` về danh tính.

## 6. `Tree.map` và ý tưởng bảo toàn hình dạng cây

Một kiểu dữ liệu đệ quy làm rõ trực giác cấu trúc hơn mảng. Xét cây nhị phân với nút nhánh và nút lá:

```ts
type Tree<T> =
  | Readonly<{ tag: "leaf"; value: T }>
  | Readonly<{
      tag: "branch";
      left: Tree<T>;
      right: Tree<T>;
    }>;

function mapTree<A, B>(
  tree: Tree<A>,
  transform: (value: A) => B
): Tree<B> {
  if (tree.tag === "leaf") {
    return {
      tag: "leaf",
      value: transform(tree.value)
    };
  }

  return {
    tag: "branch",
    left: mapTree(tree.left, transform),
    right: mapTree(tree.right, transform)
  };
}
```

Một cây mẫu:

```ts
const tree: Tree<number> = {
  tag: "branch",
  left: { tag: "leaf", value: 3 },
  right: {
    tag: "branch",
    left: { tag: "leaf", value: 5 },
    right: { tag: "leaf", value: 8 }
  }
};

const mappedTree = mapTree(tree, n => `#${n}`);

// mappedTree có các lá "#3", "#5", "#8".
// Số nhánh, vị trí lá và cách nối các nhánh vẫn như tree.
```

Hình dung:

```mermaid
flowchart LR
    subgraph A["Trước map"]
      A0["Nhánh"] --> A1["Lá: 3"]
      A0 --> A2["Nhánh"]
      A2 --> A3["Lá: 5"]
      A2 --> A4["Lá: 8"]
    end
    subgraph B["Sau map"]
      B0["Nhánh"] --> B1["Lá: #3"]
      B0 --> B2["Nhánh"]
      B2 --> B3["Lá: #5"]
      B2 --> B4["Lá: #8"]
    end
```

Ở đây `mapTree` bảo toàn **hình dạng nhánh/lá**, chỉ thay nội dung các lá. Đây là ví dụ trực quan cho cách `map` biến đổi “giá trị bên trong” mà không can thiệp cấu trúc chứa nó.

**Đánh đổi thực tế:** ví dụ đệ quy giúp bộc lộ định nghĩa toán học, nhưng với cây rất sâu, JavaScript có giới hạn ngăn xếp. Cài đặt sản phẩm có thể cần chiến lược duyệt lặp, quản lý chia sẻ cấu trúc và đo chi phí cấp phát.

## 7. Hai luật Functor: điều kiện cốt lõi của `map`

Functor không chỉ có `map`; nó phải thỏa **luật đồng nhất** và **luật hợp thành** cho các hàm thích hợp. Đây là hai tính chất làm cho việc hợp thành pipeline có thể suy luận một cách nhất quán.

Trong các công thức dưới đây, dấu `≈` có nghĩa **tương đương về cấu trúc/quan sát theo mô hình đang xét**. Trong ví dụ TypeScript, ta chủ yếu so sánh các giá trị bất biến thuần và kết quả bình thường, không đòi hai cấu trúc mới tạo có cùng danh tính tham chiếu.

### 7.1. Luật đồng nhất (*identity law*)

Ánh xạ bằng hàm đồng nhất không được làm đổi giá trị theo nghĩa tương đương đã chọn:

\[
\operatorname{map}_F(\operatorname{id})(u) \approx u
\]

với:

\[
\operatorname{id}(x) = x
\]

Ví dụ:

```ts
const identity = <T,>(value: T): T => value;

const values = [2, 4, 6];

values.map(identity); // [2, 4, 6]
mapOption(some(5), identity); // Some(5)
mapOption(none<number>(), identity); // None
```

**Vì sao luật cần thiết?** Nếu chỉ đưa mỗi giá trị qua một hàm không làm gì, ngữ cảnh không được tự đổi sang trạng thái khác. Ví dụ một `mapOption` “nghịch” biến `None` thành `Some(defaultValue)` sẽ vi phạm luật trên với `None`.

### 7.2. Luật hợp thành (*composition law*)

Ánh xạ bằng hàm đã hợp thành phải tương đương với việc ánh xạ từng bước:

\[
\operatorname{map}_F(g \circ f)(u)
\approx
\operatorname{map}_F(g)(\operatorname{map}_F(f)(u))
\]

Trong đó:

\[
(g \circ f)(x) = g(f(x))
\]

Ví dụ:

```ts
const plusOne = (n: number): number => n + 1;
const square = (n: number): number => n * n;

const data = [1, 2, 3];

const separately = data
  .map(plusOne)
  .map(square);
// [4, 9, 16]

const combined = data
  .map(n => square(plusOne(n)));
// [4, 9, 16]
```

Cả hai chiến lược cho cùng kết quả về **giá trị** vì `plusOne` và `square` là các hàm thuần, kết thúc bình thường trên miền ví dụ.

Với `Option`:

```ts
const start = some(2);

const twoMaps = mapOption(
  mapOption(start, plusOne),
  square
);

const oneMap = mapOption(
  start,
  n => square(plusOne(n))
);

// Hai kết quả đều là Some(9).
```

Với `None`, cả hai phía đều là `None`, và các callback không được chạy.

### Khi nào nên thận trọng với luật?

Trong JavaScript, một callback có thể tạo tác dụng phụ:

```ts
const trace: string[] = [];

const f = (n: number) => {
  trace.push(`f(${n})`);
  return n + 1;
};

const g = (n: number) => {
  trace.push(`g(${n})`);
  return n * 2;
};

// [1, 2].map(f).map(g)
// Log: f(1), f(2), g(2), g(3).

// [1, 2].map(n => g(f(n)))
// Log: f(1), g(2), f(2), g(3).
```

Hai biểu thức có thể cho **cùng danh sách số**, nhưng **thứ tự log khác nhau**. Nếu tác dụng phụ là quan sát quan trọng, phép biến đổi “gộp hai `map` làm một” không còn bảo toàn đầy đủ hành vi.

Vì vậy, khi áp dụng luật Functor để chứng minh hoặc tối ưu pipeline:

- Ưu tiên callback **thuần** và **được xác định/kết thúc** trên các đầu vào xét đến.
- Xác định đúng khái niệm **tương đương** (giá trị, cấu trúc, ngữ nghĩa hiệu ứng), thay vì chỉ so sánh tham chiếu bằng `===`.
- Không lấy tên `map` làm bằng chứng. Luật cần được xem xét từ **định nghĩa cụ thể** và các giả định của môi trường chạy.

## 8. Ví dụ phản chứng: một phép `map` không tuân luật

Giả sử ta tự định nghĩa kiểu `Box<T>`:

```ts
type Box<T> = Readonly<{ value: T }>;
```

Một `map` đúng kỳ vọng:

```ts
function mapBox<A, B>(
  box: Box<A>,
  f: (value: A) => B
): Box<B> {
  return { value: f(box.value) };
}
```

Nó thỏa hai luật về giá trị, giả sử các hàm thành phần thuần và kết thúc.

Nhưng một triển khai “bổ sung hành vi không được yêu cầu” cho `Option<number>` sẽ sai:

```ts
// Chỉ là ví dụ PHẢN CHỨNG: không phải map Option hợp lệ.
function badMapOption(
  option: Option<number>,
  f: (n: number) => number
): Option<number> {
  if (option.tag === "none") {
    return { tag: "some", value: 0 };
  }

  return { tag: "some", value: f(option.value) };
}
```

Kiểm tra với hàm đồng nhất:

```ts
const original: Option<number> = none<number>();
const afterIdentity = badMapOption(original, n => n);

// original:      None
// afterIdentity: Some(0) -- sai luật đồng nhất.
```

Vấn đề không nằm ở việc tạo giá trị `0` tự thân mà là **biến đổi ngữ cảnh** trong lúc chỉ được yêu cầu áp dụng hàm đồng nhất cho nội dung. Hàm có thể hữu ích cho yêu cầu điền giá trị mặc định, nhưng cần **tên và hợp đồng khác** (chẳng hạn `getOrElse`, `orElse`, `recover`).

Một ví dụ không đạt luật hợp thành thường gặp là triển khai `map` **gọi callback nhiều lần không nhất quán** hoặc dựa vào trạng thái ngoài. Để kiểm tra chính xác, cần cung cấp các hàm và đầu vào phản chứng, như cách kiểm tra `None` ở trên.

## 9. Hai tầng ngữ cảnh: `map` hai lần vẫn giữ từng lớp

Các ngữ cảnh có thể lồng nhau:

```text
Option<Array<number>>
```

Nghĩa là **có thể có một danh sách số**, hoặc **không có danh sách**. Một `mapOption` chỉ đi qua **tầng `Option`**; bên trong vẫn là mảng.

```ts
const maybeNumbers: Option<readonly number[]> =
  some([1, 2, 3]);

const mapped = mapOption(
  maybeNumbers,
  numbers => numbers.map(n => n * 10)
);

// Some([10, 20, 30])
```

Nếu không có danh sách:

```ts
const missingNumbers: Option<readonly number[]> =
  none<readonly number[]>();

const mappedMissing = mapOption(
  missingNumbers,
  numbers => numbers.map(n => n * 10)
);

// None
```

`mapOption` giữ **tình trạng có/không** của tầng ngoài, còn `Array.map` giữ **cấu trúc danh sách** của tầng trong. Hai lớp `map` có thể hợp thành có chủ đích vì mỗi lớp biết cách diễn giải ngữ cảnh của chính nó.

### `map` không tự loại bỏ một lớp ngữ cảnh

Xét callback trả về `Option<B>`:

```ts
const parseNonEmpty = (text: string): Option<string> =>
  text.trim().length === 0
    ? none<string>()
    : some(text.trim());

const nested = mapOption(
  some("  hi  "),
  parseNonEmpty
);
// nested: Option<Option<string>>
// Some(Some("hi"))
```

Đây là kết quả hợp lệ của `map`: ta đưa giá trị qua callback, nhưng **không gộp** hai lớp `Option`.

Để nối các bước *cùng có khả năng thiếu giá trị*, ta thường dùng **`flatMap`/`bind`** thay cho `map`. Một ví dụ:

```ts
function flatMapOption<A, B>(
  option: Option<A>,
  f: (value: A) => Option<B>
): Option<B> {
  return option.tag === "some"
    ? f(option.value)
    : none<B>();
}

flatMapOption(some("  hi  "), parseNonEmpty);
// Some("hi"), không phải Some(Some("hi")).

flatMapOption(some("   "), parseNonEmpty);
// None
```

`flatMapOption` là ví dụ dẫn nhập về cách **Monad** hỗ trợ hợp thành phép tính có ngữ cảnh, nhưng việc gọi tên `flatMap` chưa đủ để chứng minh một cấu trúc là Monad; phải xét những luật tương ứng.

| Câu hỏi | `map` | `flatMap` kiểu `Option` |
| --- | --- | --- |
| Kiểu callback | `A → B` | `A → Option<B>` |
| Kiểu kết quả | `Option<B>` | `Option<B>` |
| Nếu callback trả `Option<B>` | `Option<Option<B>>` | Kết quả đã gộp thành `Option<B>` |
| Khi đầu vào là `None` | Giữ `None` | Giữ `None` |
| Mục tiêu | Biến đổi giá trị bên trong | Nối các phép tính có thể thiếu kết quả |

Ở dòng “kiểu kết quả” của `map`, `B` là **kiểu kết quả thực** của callback. Nếu callback trả `Option<C>`, đặt `B = Option<C>` sẽ nhận `Option<Option<C>>`.

## 10. Functor có thể là ngữ cảnh phụ thuộc vào môi trường: `Reader`

Không phải ngữ cảnh nào cũng nhìn như một hộp chứa vật lý. Với một kiểu môi trường `Env`, ta có thể coi `Reader<Env, A>` là **một hàm từ môi trường sang giá trị `A`**:

```ts
type Reader<Env, A> = (env: Env) => A;
```

Giữ `Env` cố định, `mapReader` biến đổi **kết quả do Reader tạo ra**:

```ts
function mapReader<Env, A, B>(
  reader: Reader<Env, A>,
  f: (value: A) => B
): Reader<Env, B> {
  return env => f(reader(env));
}
```

Ví dụ:

```ts
type Config = Readonly<{ minAge: number }>;

const getMinAge: Reader<Config, number> =
  config => config.minAge;

const showMinAge = mapReader(
  getMinAge,
  age => `Tuổi tối thiểu: ${age}`
);

showMinAge({ minAge: 18 });
// "Tuổi tối thiểu: 18"
```

Ở đây ngữ cảnh được giữ là **“cần môi trường `Config`”**. `map` không làm Reader mất sự phụ thuộc vào môi trường; nó **hợp thành hàm `f` sau `reader`**.

Trên cơ sở các hàm thuần, việc ánh xạ đồng nhất và hợp thành đều hợp lệ:

```text
mapReader(reader, identity) ~ reader

mapReader(mapReader(reader, f), g)
  ~ mapReader(reader, x => g(f(x)))
```

Về mặt mô hình, đây là một ví dụ quan trọng: **Functor rộng hơn khái niệm “container”**. Ngữ cảnh có thể là một phép tính đang chờ một môi trường đầu vào, hoặc những mô hình khác do kiểu và luật định nghĩa.

## 11. Phân biệt `map`, `filter`, `reduce`, `flatMap`, `mapError`

Các hàm bậc cao đều nhận hàm làm tham số, nhưng **khác vai trò**.

| Thao tác | Ý nghĩa | Hành vi điển hình |
| --- | --- | --- |
| `map` | Thay đổi giá trị bên trong ngữ cảnh | `Some(5)` → `Some("5")` |
| `filter` | Giữ hoặc bỏ giá trị theo điều kiện | `[1, 2, 3]` → `[2]` |
| `reduce` | Gộp nhiều phần tử thành kết quả tích lũy | `[1, 2, 3]` → `6` |
| `flatMap`/`bind` | Ghép phép tính trả ngữ cảnh rồi gộp ngữ cảnh lồng nhau | `Some("5")` + parse → `Some(5)` |
| `mapError`/`mapLeft` | Ánh xạ **nhánh lỗi**, thay vì nhánh thành công | `Err("bad")` → `Err({ code: "bad" })` |
| `getOrElse` | Lấy nội dung hoặc cung cấp giá trị mặc định | `None` → `0` |

Trong `Result`, có thể thiết kế `mapError` cho nhánh lỗi:

```ts
function mapError<T, E1, E2>(
  result: Result<T, E1>,
  f: (error: E1) => E2
): Result<T, E2> {
  return result.ok
    ? { ok: true, value: result.value }
    : { ok: false, error: f(result.error) };
}
```

Đây là một phép ánh xạ hợp lệ lên **tham số kiểu lỗi** khi cố định kiểu giá trị thành công. Nó khác với `mapResult` vừa định nghĩa, vốn giữ kiểu lỗi cố định và biến đổi **giá trị `Ok`**.

Ý tưởng này dẫn sang những khái niệm phong phú hơn như **bifunctor**, nơi có thể ánh xạ trên hai tham số kiểu. Tuy nhiên, để hiểu bài này chỉ cần xác định rõ **phần nào của ngữ cảnh được chọn làm đối tượng của `map`**.

## 12. Tính thuần, tác dụng phụ, bất biến và chiến lược đánh giá

Functor là khái niệm mô hình hóa phép ánh xạ; nó **không bảo đảm** mọi callback mà người dùng truyền vào đều thuần. Trong TypeScript:

```ts
let counter = 0;

const incrementWithEffect = (n: number): number => {
  counter += 1;
  return n + 1;
};

const outcome = [1, 2].map(incrementWithEffect);
// outcome = [2, 3], counter = 2
```

Đầu ra có thể đúng, nhưng kết quả quan sát của **toàn bộ chương trình** bao gồm thay đổi `counter`. Từ đây, các luật hợp thành chỉ đáng tin trong mô hình có giả định/điều kiện tương thích với hiệu ứng.

### Bất biến hỗ trợ suy luận

Với dữ liệu bất biến, phép ánh xạ không sửa dữ liệu đầu vào:

```ts
type Product = Readonly<{
  id: string;
  price: number;
}>;

const products: readonly Product[] = [
  { id: "A", price: 100 },
  { id: "B", price: 200 }
];

const saleProducts = products.map(product => ({
  ...product,
  price: product.price * 0.9
}));

// products vẫn chứa giá 100 và 200 theo logic của phép biến đổi.
// saleProducts chứa giá 90 và 180.
```

Ở đây callback tạo **giá trị mới** và không sửa `product`. `readonly` cung cấp giới hạn ở cấp kiểu TypeScript, chứ không tự đóng băng đối tượng tại runtime. Các quy tắc Functor về ánh xạ không thay thế trách nhiệm kiểm soát dữ liệu chia sẻ.

### Eager và lazy không thay đổi định nghĩa cốt lõi

`Array.prototype.map` trong JavaScript xử lý mảng **ngay khi gọi** (eager). Một `map` triển khai trên `Iterable`/generator có thể chỉ chạy callback khi phần tử được **yêu cầu** (lazy):

```ts
function* mapLazy<A, B>(
  source: Iterable<A>,
  transform: (value: A) => B
): Generator<B> {
  for (const value of source) {
    yield transform(value);
  }
}

const pending = mapLazy([1, 2, 3], n => n * 2);
// Chưa thực thi thân generator.

const iterator = pending[Symbol.iterator]();
iterator.next(); // { value: 2, done: false }
```

Cả hai cùng thể hiện ý tưởng ánh xạ phần tử trong ngữ cảnh, nhưng **khác chiến lược đánh giá** và **khác đặc tính lặp lại** của dữ liệu. Generator một lần sử dụng có thể không tương đương với mảng có thể duyệt lại; khi phát biểu luật Functor cho một loại luồng cụ thể cần định nghĩa đúng **ngữ nghĩa quan sát và cách tiêu thụ luồng**.

Các kỹ thuật lazy, memoization và hiệu ứng có thể tương tác phức tạp. Vì vậy không nên đồng nhất “Functor” với “lazy”, “bất đồng bộ”, “không có tác dụng phụ” hay “tự động nhanh hơn”.

## 13. Tình huống thực tế: chuẩn hóa dữ liệu có thể vắng mặt

Giả sử trang hồ sơ nhận thông tin tên hiển thị từ hệ thống. Trường tên có thể vắng mặt; nếu có, cần cắt khoảng trắng và chuyển sang chữ hoa đầu cho giao diện. Ta muốn **biến đổi dữ liệu mà không tự quyết định chính sách cho trường bị thiếu**.

```ts
type Profile = Readonly<{
  userId: string;
  displayName: Option<string>;
}>;

const normalizeName = (raw: string): string => {
  const trimmed = raw.trim();

  if (trimmed.length === 0) return trimmed;

  return trimmed.charAt(0).toLocaleUpperCase("vi-VN") +
    trimmed.slice(1);
};

const mapProfileName = (profile: Profile): Profile => ({
  ...profile,
  displayName: mapOption(
    profile.displayName,
    normalizeName
  )
});

const profile: Profile = {
  userId: "u-7",
  displayName: some("  an  ")
};

const normalized = mapProfileName(profile);
// normalized.displayName = Some("An")
// profile.displayName vẫn là Some("  an  ").
```

Nếu `displayName` là `None`, kết quả vẫn là `None`. Quyết định hiển thị chữ **“Chưa cung cấp”** được đặt ở bước giao diện:

```ts
const label = getOrElse(
  normalized.displayName,
  "Chưa cung cấp"
);
// "An"
```

Tách như vậy giúp giữ **ngữ nghĩa thiếu dữ liệu** trong tầng nghiệp vụ; còn giao diện có quyền chọn cách thể hiện. Nếu muốn coi chuỗi trắng là giá trị không hợp lệ, việc đó cần một phép kiểm tra có thể trả `Option`/`Result`, rồi hợp thành bằng `flatMap`, chứ không nên giấu trong một `map` cố tình đổi `Some` thành `None`.

### Sơ đồ luồng

```mermaid
flowchart TD
    A["Profile.displayName: Option<string>"] --> B{"Some hay None?"}
    B -->|Some| C["mapOption(normalizeName)"]
    C --> D["Some(tên đã chuẩn hóa)"]
    B -->|None| E["None: giữ tình trạng vắng mặt"]
    D --> F["getOrElse khi hiển thị"]
    E --> F
    F --> G["Chuỗi giao diện"]
```

Sự phân chia này giúp kiểm thử bằng các trường hợp **`Some("  an  ")`**, **`Some("")`** và **`None`**. Với `Some("")`, `mapOption` vẫn trả `Some("")`; chính sách rỗng chuỗi là yêu cầu riêng cần xác định rõ.

## 14. Cách kiểm tra hai luật bằng ví dụ và kiểm thử thuộc tính

Với `Option`, ta có thể kiểm tra hai luật trên những giá trị mẫu:

```ts
const id = <T,>(x: T): T => x;
const f = (n: number) => n + 3;
const g = (n: number) => `value=${n}`;

const inputs: readonly Option<number>[] = [
  none<number>(),
  some(0),
  some(2),
  some(-5)
];

const sameOption = <T>(
  left: Option<T>,
  right: Option<T>
): boolean => {
  if (left.tag !== right.tag) return false;

  return left.tag === "none" ||
    (
      right.tag === "some" &&
      Object.is(left.value, right.value)
    );
};

for (const input of inputs) {
  // Luật đồng nhất.
  if (!sameOption(mapOption(input, id), input)) {
    throw new Error("Vi phạm identity");
  }

  // Luật hợp thành.
  const separate = mapOption(
    mapOption(input, f),
    g
  );

  const composed = mapOption(
    input,
    n => g(f(n))
  );

  if (!sameOption(separate, composed)) {
    throw new Error("Vi phạm composition");
  }
}
```

Đoạn này sử dụng **một tập dữ liệu mẫu** và phép so sánh phù hợp với ví dụ (giá trị bên trong là số/chuỗi). Đây là cách **kiểm tra trực giác**, không phải chứng minh toán học cho mọi kiểu, mọi hàm hoặc mọi giá trị.

Khi xây thư viện, có thể dùng **property-based testing** với bộ sinh giá trị và hàm thử phù hợp. Cần lưu ý:

- Hệ thống so sánh phải khớp **ý nghĩa tương đương** của dữ liệu. `===` trên hai đối tượng hoặc mảng mới không phản ánh bằng nhau về cấu trúc.
- Các hàm thử nên **thuần**, có miền đầu vào rõ ràng và kết thúc trong trường hợp được kiểm tra.
- Kiểm thử chỉ bao phủ những trường hợp được sinh; chứng minh đầy đủ đòi lập luận từ **định nghĩa `map`** và luật.
- Một hiện thực dùng getter, đối tượng có khả năng thay đổi, ngoại lệ hoặc I/O có thể cần mô hình hiệu ứng khác với những ví dụ số thuần trong bài.

## 15. Những ngộ nhận thường gặp

| Nhận định | Kết luận |
| --- | --- |
| “Functor là tên khác của danh sách.” | **Sai.** `Array` là một ví dụ; `Option`, `Result`, `Tree` và `Reader` cũng có thể có phép ánh xạ Functor. |
| “Cứ có phương thức tên `map` là Functor.” | **Sai.** Cần đúng cấu trúc ánh xạ và hai luật identity/composition. |
| “`map` luôn giữ nguyên toàn bộ đối tượng.” | **Sai.** `map` thường tạo cấu trúc mới, có thể đổi kiểu và giá trị bên trong. |
| “`map` tự điền giá trị cho `None`.” | **Sai với `Option.map` thông dụng.** `None` được giữ nguyên. |
| “`map` xử lý tất cả lỗi trong callback.” | **Sai.** Callback ném lỗi có thể làm cả phép ánh xạ ném lỗi; bản thân `map` không phải bộ xử lý ngoại lệ. |
| “Luật Functor dùng `===` để so sánh mảng.” | **Sai.** Hai mảng có cùng phần tử nhưng khác tham chiếu có thể bằng nhau về cấu trúc. |
| “Hợp hai `map` luôn an toàn kể cả callback ghi log.” | **Sai nếu quan sát thứ tự tác dụng phụ.** Hai pipeline có thể đổi thứ tự gọi. |
| “`map` và `flatMap` là hai tên cho một việc.” | **Sai.** `flatMap` ghép những bước tạo thêm lớp ngữ cảnh. |
| “Functor buộc phải eager.” | **Sai.** Thời điểm đánh giá tùy triển khai và ngữ nghĩa cấu trúc. |
| “Functor không liên quan tới hàm thuần.” | **Chưa chính xác.** Hai luật thường được suy luận theo những hàm thuần và tương đương quan sát thích hợp. |

## 16. Bài tập tự kiểm tra

### Bài 1 — nhận diện ngữ cảnh

Cho:

```ts
const values = [1, 2, 3];
const output = values.map(n => String(n));
```

Hãy chỉ ra `F`, `A`, `B` trong ký hiệu `F<A> → F<B>`.

**Đáp án:** `F = Array`, `A = number`, `B = string`. Đầu vào là `Array<number>`, đầu ra là `Array<string>`.

### Bài 2 — dự đoán `Option.map`

Kết quả của hai phép tính sau là gì?

```ts
mapOption(some(4), n => n * n);
mapOption(none<number>(), n => n * n);
```

**Đáp án:** `Some(16)` và `None`. Với `None`, callback không chạy.

### Bài 3 — kiểm tra luật đồng nhất

Một kiểu `Maybe<T>` có phương thức `map` trả `Some(f(value))` nếu có giá trị, nhưng tự trả `Some(default)` nếu không có giá trị. Nó có phải `Option` Functor theo hai nhánh đã nêu không?

**Đáp án:** Không. Áp dụng hàm đồng nhất lên `None` lại thu được `Some(default)`; đã vi phạm identity. Thao tác điền giá trị mặc định nên có hợp đồng khác.

### Bài 4 — chứng minh composition cho `Option`

Xét:

\[
mapOption(mapOption(Some(x), f), g)
\]

và:

\[
mapOption(Some(x), g\circ f).
\]

Hai vế cho kết quả gì nếu `f` và `g` thuần và kết thúc?

**Đáp án:** Vế thứ nhất cho `Some(g(f(x)))`; vế thứ hai cũng cho `Some(g(f(x)))`. Với `None`, cả hai vế là `None`. Vì định nghĩa `Option` chỉ có hai nhánh, lập luận này bao phủ các trường hợp của cấu trúc với những giả định đã nêu.

### Bài 5 — phân biệt `map` và `flatMap`

Cho:

```ts
const parseId = (text: string): Option<number> => {
  const n = Number(text);
  return Number.isSafeInteger(n) && n > 0
    ? some(n)
    : none<number>();
};
```

Dự đoán kiểu và giá trị của:

```ts
const a = mapOption(some("42"), parseId);
const b = flatMapOption(some("42"), parseId);
```

**Đáp án:** `a` có kiểu `Option<Option<number>>` và là `Some(Some(42))`; `b` có kiểu `Option<number>` và là `Some(42)`. Nếu đầu vào là `Some("abc")`, `a` là `Some(None)`, còn `b` là `None`.

### Bài 6 — lập luận về `Reader.map`

Nếu:

```ts
type Env = Readonly<{ locale: string }>;

const locale: Reader<Env, string> =
  env => env.locale;

const upper = mapReader(locale, text => text.toUpperCase());
```

Hãy cho biết kiểu của `upper` và tại sao nó vẫn cần `Env`.

**Đáp án:** `upper` có kiểu `Reader<Env, string>`, tức `(env: Env) => string`. `mapReader` chỉ thay đổi kết quả từ `locale(env)`, nên **sự phụ thuộc vào môi trường đầu vào** được giữ.

### Bài 7 — hiệu ứng và composition

Nếu callback `f` và `g` cùng ghi log, liệu hai biểu thức dưới đây luôn cho cùng chuỗi log không?

```ts
items.map(f).map(g);
items.map(x => g(f(x)));
```

**Đáp án:** Không. Trên mảng JavaScript thông thường, biểu thức đầu gọi `f` cho toàn bộ phần tử trước rồi gọi `g`; biểu thức sau xen kẽ `f` và `g` theo phần tử. Luật composition được sử dụng cho tương đương thích hợp của **hàm thuần**, không bảo đảm bất biến thứ tự tác dụng phụ tùy ý.

## 17. Checklist khi áp dụng Functor vào thiết kế phần mềm

Trước khi quyết định dùng `map`, hãy tự hỏi:

1. **Ngữ cảnh `F` là gì?** `Array`, `Option`, `Result`, `Tree`, `Reader` hay loại khác?
2. **Giá trị bên trong là gì?** Callback có kiểu `A → B` phù hợp với loại giá trị cần biến đổi không?
3. **Cấu trúc được giữ thế nào?** `None` vẫn `None`, lỗi vẫn lỗi, danh sách giữ vị trí, cây giữ hình dạng hay Reader giữ môi trường?
4. **Callback có thuần không?** Nếu có log, I/O hoặc sửa trạng thái, việc hợp thành hai `map` có đổi quan sát không?
5. **Hai luật có hợp lệ không?** Ánh xạ `identity` có giữ nguyên ý nghĩa? Ánh xạ riêng `f`, rồi `g` có tương đương ánh xạ `g ∘ f`?
6. **Callback có trả thêm ngữ cảnh không?** Nếu trả `Option<B>` hoặc `Result<B,E>`, cần `map` để giữ lồng nhau hay `flatMap` để nối bước?
7. **Có ranh giới nghiệp vụ không?** Điền mặc định, khôi phục lỗi, lọc dữ liệu hay xác thực là các thao tác cần nêu rõ, không ngầm giao cho `map`.
8. **Chi phí thực tế ra sao?** Mảng eager tạo trung gian; cây sâu tốn ngăn xếp; luồng lazy có ràng buộc thời điểm chạy và khả năng duyệt lại.

**Điều cần ghi nhớ:** Functor cho ta cách **nâng một hàm từ giá trị thông thường lên giá trị trong ngữ cảnh**, sao cho phép đồng nhất và phép hợp thành vẫn nhất quán. `Option.map`, `Result.map`, `Array.map`, `Tree.map` và `Reader.map` minh họa các cách khác nhau để giữ đặc trưng của ngữ cảnh trong lúc biến đổi nội dung. Hiểu hai luật Functor giúp đọc, hợp thành và tái sử dụng các phép biến đổi một cách có cơ sở; đồng thời biết khi nào cần `flatMap`, xử lý lỗi hoặc một phép toán nghiệp vụ riêng.
