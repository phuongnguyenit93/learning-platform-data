# Quy luật đồng nhất và quy luật hợp thành

Trong **lập trình hàm (Functional Programming)**, **Functor** là một mô hình cho phép áp dụng hàm biến đổi lên giá trị nằm trong một ngữ cảnh. Với mảng, ngữ cảnh là nhiều phần tử; với kiểu `Option`, ngữ cảnh là “có thể có hoặc không có giá trị”. Ta thường thấy thao tác mang tên `map` hoặc `fmap`, nhưng **một kiểu dữ liệu có phương thức `map` chưa chắc là Functor đúng nghĩa**.

Functor được đặc trưng bởi **hai quy luật đại số**: *quy luật đồng nhất* (**identity law**) và *quy luật hợp thành* (**composition law**). Chúng bảo đảm phép ánh xạ không tự làm biến đổi ý nghĩa của ngữ cảnh, đồng thời tôn trọng cách ghép các hàm. Hiểu hai luật này giúp ta dùng hàm thuần khiết, dữ liệu bất biến, hợp thành và refactor pipeline mà vẫn suy luận được về kết quả.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Trình bày chữ ký khái niệm của `map` và giải thích ý nghĩa của `F<A>`.
2. Phát biểu, chứng minh bằng trường hợp đơn giản và kiểm tra **identity** và **composition**.
3. Áp dụng hai luật cho mảng và kiểu `Option`.
4. Phát hiện một mapper vi phạm luật dù có tên và kiểu trông hợp lý.
5. Giải thích khi nào thay hai phép `map` bằng một phép `map` hợp thành là an toàn.

## 1. Đặt vấn đề: Functor ánh xạ hàm vào ngữ cảnh

Giả sử `A` và `B` là các kiểu dữ liệu, `f: A \rightarrow B` là một hàm biến đổi. Ký hiệu `F<A>` mô tả việc chứa, bao bọc hoặc tổ chức giá trị kiểu `A` theo một ngữ cảnh `F`. Thao tác ánh xạ có chữ ký khái niệm:

\[
\operatorname{map}:(A\rightarrow B)\rightarrow F<A>\rightarrow F<B>.
\]

Diễn giải: cung cấp hàm `A → B` và giá trị nằm trong ngữ cảnh `F<A>`, ta được kết quả ở `F<B>`. Trong TypeScript, các chữ ký cụ thể có thể là:

```ts
// Một mảng số được biến đổi thành mảng chuỗi.
const labels: string[] = [1, 2, 3]
  .map(n => "Số " + n);
// ["Số 1", "Số 2", "Số 3"]

// Hình dạng tổng quát (không phải khai báo TypeScript trực tiếp):
// map: (A -> B, F<A>) -> F<B>
```

Hàm `n => "Số " + n` chỉ hiểu **một phần tử**. Phương thức `map` lo việc đi qua các phần tử của mảng. Nếu thay mảng bằng `Option<A>` thì công việc của `map` sẽ là xử lý trường hợp có hoặc không có giá trị.

Không phải mọi Functor đều là một “hộp” chứa dữ liệu theo nghĩa vật lý. Trong lý thuyết phạm trù, Functor ánh xạ cả **đối tượng** và **mũi tên (morphism)**, bảo toàn đồng nhất và hợp thành. Trong lập trình hàm, ta thường tiếp cận qua một phép `map` có dạng kiểu phù hợp và **phải thỏa hai luật**.

## 2. Quy luật đồng nhất (identity law)

Hàm đồng nhất nhận giá trị nào thì trả lại chính giá trị đó:

\[
\mathrm{id}(x)=x.
\]

Luật đồng nhất của Functor:

\[
\boxed{\operatorname{map}(\mathrm{id},fa)\equiv fa}
\]

với mọi `fa : F<A>`. Trong Haskell, người ta thường viết `fmap id = id`.

**Ý nghĩa:** ánh xạ một hàm không làm đổi giá trị thì **ý nghĩa của dữ liệu trong ngữ cảnh không thay đổi**. Một mapper không được âm thầm bỏ phần tử, nhân đôi phần tử, đảo thứ tự hoặc biến một trạng thái thiếu dữ liệu thành trạng thái có dữ liệu trong quá trình ánh xạ `id`.

### 2.1. Ví dụ với mảng

```ts
const identity = <T>(value: T): T => value;

const original = [4, 7, 9];
const mapped = original.map(identity);

// mapped chứa [4, 7, 9].
console.log(mapped === original); // false
```

Phép so sánh `mapped === original` trả về `false` vì `Array.prototype.map` trả về **một đối tượng mảng khác**. Luật đồng nhất nói về **tương đương theo ngữ nghĩa**, chẳng hạn cùng độ dài, cùng các phần tử theo cùng thứ tự, chứ không đòi hỏi đồng nhất tham chiếu.

Với mảng số dày đặc (*dense arrays*) ta có thể so sánh như sau:

```ts
function sameNumbers(
  a: readonly number[],
  b: readonly number[]
): boolean {
  return a.length === b.length &&
    a.every((value, index) => Object.is(value, b[index]));
}

console.log(sameNumbers(original, mapped)); // true
```

Hàm `sameNumbers` ở đây được dùng cho **mảng số dày đặc**. Mảng thưa, cấu trúc lồng nhau hoặc dữ liệu có cách so sánh riêng cần quan hệ tương đương phù hợp.

### 2.2. Vì sao luật này hữu ích?

Giả sử một pipeline có bước `.map(identity)`. Nếu mapper tuân luật đồng nhất, ta có thể xóa bước đó mà **giữ nguyên giá trị ngữ nghĩa** của kết quả.

```text
map(identity, values)  ≡  values
```

Luật này giúp phép biến đổi dễ tối giản và cho phép suy luận về các hàm hợp thành mà không cần dò từng vòng lặp bên trong cấu trúc.

## 3. Quy luật hợp thành (composition law)

Cho:

\[
f:A\rightarrow B,\qquad g:B\rightarrow C.
\]

Hợp thành hai hàm ký hiệu `g\circ f`, nghĩa là thực hiện `f` **trước**, rồi thực hiện `g`:

\[
(g\circ f)(x)=g(f(x)).
\]

Luật hợp thành:

\[
\boxed{\operatorname{map}(g,\operatorname{map}(f,fa))
\equiv
\operatorname{map}(g\circ f,fa)}.
\]

Trong Haskell:

```haskell
fmap (g . f) = fmap g . fmap f
```

**Ý nghĩa:** việc ánh xạ `f` vào ngữ cảnh rồi ánh xạ `g` phải tương đương với việc hợp thành `g` và `f` trước, sau đó ánh xạ một lần.

```text
F<A> -- map(f) --> F<B> -- map(g) --> F<C>
  |                                   ^
  |                                   |
  +------------- map(g ∘ f) ----------+

Hai đường biến đổi tạo kết quả tương đương.
```

### 3.1. Ví dụ số học

```ts
const addTwo = (n: number): number => n + 2;
const double = (n: number): number => n * 2;

const xs = [1, 3, 5];
const twoSteps = xs.map(addTwo).map(double);
const oneStep = xs.map(n => double(addTwo(n)));

// Cả hai cùng chứa [6, 10, 14].
```

Thứ tự vẫn là **cộng 2 rồi nhân 2**. Luật hợp thành **không cho phép đổi chỗ** hai hàm:

```ts
double(addTwo(1)); // 6
addTwo(double(1)); // 4
```

Hợp thành và giao hoán là hai khái niệm khác nhau. Functor bảo toàn hợp thành; luật đó không hề tuyên bố `g(f(x)) = f(g(x))`.

### 3.2. Một ứng dụng: map fusion

Trong một pipeline dữ liệu, thay:

```ts
const oldResult = xs.map(addTwo).map(double);
```

bằng:

```ts
const newResult = xs.map(n => double(addTwo(n)));
```

có thể giúp tránh tạo một mảng trung gian. Đây là ví dụ của **map fusion**: gộp hai bước ánh xạ thành một phép ánh xạ bằng hàm hợp thành.

Điều kiện cần xem xét là **hàm biến đổi có thuần khiết hay không**. Với callback gây tác dụng phụ, hai cách tổ chức có thể khác về thứ tự thực thi:

```ts
const f = (n: number) => {
  console.log("f(" + n + ")");
  return n + 1;
};

const g = (n: number) => {
  console.log("g(" + n + ")");
  return n * 2;
};

const data = [1, 2];

// data.map(f).map(g):
// f(1), f(2), g(2), g(3)

// data.map(n => g(f(n))):
// f(1), g(2), f(2), g(3)
```

Hai kết quả dạng mảng có thể cùng giá trị, nhưng **thứ tự log khác nhau**. Vì vậy, khi dùng luật Functor để thay thế chương trình, phải làm rõ thế nào là “quan sát tương đương”, đặc biệt với tác dụng phụ, lỗi và trạng thái thay đổi.

## 4. Tự xây dựng Functor `Option`

Để không phụ thuộc vào mảng, ta mô hình hóa một kiểu dữ liệu `Option<A>` có **hai trường hợp**: có giá trị `some` hoặc không có giá trị `none`.

```ts
type Option<A> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: A }>;

const none = <A>(): Option<A> => ({ kind: "none" });

const some = <A>(value: A): Option<A> => ({
  kind: "some",
  value
});

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B
): Option<B> {
  if (option.kind === "none") {
    return none<B>();
  }

  return some(f(option.value));
}
```

Điểm then chốt: nếu đầu vào là `none`, mapper trả `none` mà **không gọi `f`**. Nếu có `some(value)`, mapper chỉ biến đổi phần giá trị bên trong, giữ nguyên nhánh `some`.

### 4.1. Luật đồng nhất trên `Option`

```ts
const id = <T>(x: T): T => x;

const withScore: Option<number> = some(8);
const withoutScore: Option<number> = none<number>();

const mappedScore = mapOption(withScore, id);
const mappedNone = mapOption(withoutScore, id);

// mappedScore = { kind: "some", value: 8 }
// mappedNone = { kind: "none" }
```

Giải thích theo từng trường hợp:

- Với `some(x)`: `mapOption(some(x), id) = some(id(x)) = some(x)`.
- Với `none`: `mapOption(none, id) = none`.

Đây là cách **lập luận cho toàn bộ cấu trúc** của `Option`, vì kiểu chỉ có hai dạng như trên.

### 4.2. Luật hợp thành trên `Option`

```ts
const toLabel = (score: number): string => score + "/10";
const highlight = (label: string): string => "[" + label + "]";

const nestedMaps = mapOption(
  mapOption(withScore, toLabel),
  highlight
);
const composedMap = mapOption(
  withScore,
  score => highlight(toLabel(score))
);

// Cả hai: { kind: "some", value: "[8/10]" }.

const absentNested = mapOption(
  mapOption(withoutScore, toLabel),
  highlight
);
const absentComposed = mapOption(
  withoutScore,
  score => highlight(toLabel(score))
);

// Cả hai: { kind: "none" }.
```

Ở trường hợp `some(x)`, hai đường đều cho `some(g(f(x)))`. Ở trường hợp `none`, hai đường đều cho `none` mà không gọi callback. Như vậy, với các hàm thuần khiết, ta có một lời giải thích bao quát vì sao `mapOption` thỏa luật hợp thành.

Mô hình này cũng phù hợp với **dữ liệu bất biến**: không sửa giá trị `Option` đang có, mà tạo kết quả biểu diễn biến đổi mới. Việc callback chỉ cần biết kiểu `A` hoặc `B` giúp tách phép tính thuần khiết khỏi cơ chế xử lý ngữ cảnh.

## 5. Phản ví dụ: có `map` nhưng sai luật

Không phải mọi hàm có chữ ký phù hợp đều là một phép ánh xạ Functor hợp lệ. Xét mapper luôn đảo mảng sau khi biến đổi:

```ts
function mapAndReverse<A, B>(
  values: readonly A[],
  transform: (value: A) => B
): B[] {
  return values.map(transform).reverse();
}

const source = [1, 2, 3];
const changed = mapAndReverse(source, n => n);

// changed = [3, 2, 1], khác source = [1, 2, 3].
```

Việc dùng hàm đồng nhất không bảo toàn thứ tự trong mảng:

\[
\operatorname{mapAndReverse}(\mathrm{id},[1,2,3])
=[3,2,1]\not\equiv[1,2,3].
\]

Do vậy `mapAndReverse` **vi phạm identity law**. Trong ngữ cảnh mảng có thứ tự, thay đổi thứ tự phần tử chính là thay đổi ý nghĩa dữ liệu.

### 5.1. Qua identity chưa chắc qua composition

Một mapper có thể cho kết quả đúng khi đưa `id` vào nhưng thất bại với các hàm khác. Để thấy điều đó, xét hàm cố ý áp dụng callback **hai lần**:

```ts
// Chỉ minh họa trên number -> number, chưa phải fmap tổng quát.
function mapTwice(
  values: readonly number[],
  transform: (n: number) => number
): number[] {
  return values.map(n => transform(transform(n)));
}

const idNumber = (n: number): number => n;
const plusOne = (n: number): number => n + 1;
const timesTwo = (n: number): number => n * 2;

mapTwice([1], idNumber); // [1]

const left = mapTwice(
  mapTwice([1], plusOne),
  timesTwo
); // [12]

const right = mapTwice(
  [1],
  n => timesTwo(plusOne(n))
); // [10]
```

Nhánh trái đi qua `1 → 2 → 3 → 6 → 12`; nhánh phải đi qua `1 → 2 → 4 → 5 → 10`. Vậy hai vế của composition law **không tương đương**.

Đồng thời, `mapTwice` chỉ nhận hàm `number → number` nên chưa thỏa dạng polymorphic `map: (A → B) → F<A> → F<B>`; ví dụ này được sử dụng để minh họa độc lập vai trò của **kiểm tra hợp thành**. Kiểm tra riêng `map(id, x)` chưa đủ.

### 5.2. “Giữ cấu trúc” là trực giác, hai luật mới là tiêu chí

Với `Array`, việc giữ ngữ cảnh thường nghĩa là không xóa, thêm hoặc hoán đổi các phần tử. Với `Option`, việc giữ ngữ cảnh là không tự tạo `some` khi có `none`. Tuy nhiên, **không phải mọi Functor đều là container theo nghĩa thông thường**; “giữ hình dạng” là một cách hình dung hữu ích, còn hai luật identity và composition là tiêu chí chính xác.

## 6. Ký hiệu `≡`: tương đương theo cách nào?

Hai luật dùng ký hiệu `≡` thay vì `===` vì **đồng nhất tham chiếu** không phải lúc nào cũng thể hiện tương đương ngữ nghĩa.

```ts
const a = [10, 20];
const b = a.map(x => x);

console.log(a === b); // false: hai đối tượng khác nhau.
console.log(a.length === b.length); // true
console.log(a[0] === b[0]); // true
console.log(a[1] === b[1]); // true
```

Với mảng số, có thể so sánh số lượng và các giá trị theo vị trí. Với `Option<number>`, so sánh cả nhánh `kind` và giá trị trong `some`. Với tập hợp, người ta thường so sánh các thành viên mà không quan tâm thứ tự liệt kê.

Trong hệ thống thực, điều kiện so sánh còn phụ thuộc vào:

- **Kiểu dữ liệu:** mảng thưa, đối tượng lồng nhau, `NaN`, giá trị `-0`, đối tượng bất biến hay có thể thay đổi.
- **Tác dụng phụ:** ghi log, đọc đồng hồ, thay đổi biến, truy cập mạng hoặc ghi cơ sở dữ liệu.
- **Cách đánh giá:** callback có thể chạy khác thời điểm khi chuyển hai lượt `map` thành một lượt, hoặc khi thay eager bằng lazy.
- **Miền số học:** phép toán trên số dấu phẩy động có thể gặp sai số hoặc trường hợp đặc biệt; luật phải được đánh giá theo ngữ nghĩa thực tế.

Trong lập trình hàm, **pure function** và dữ liệu bất biến tạo điều kiện để phép so sánh giá trị phản ánh đúng hành vi chương trình. Một thay đổi giữ cùng mảng kết quả nhưng thay thứ tự gửi yêu cầu mạng **không mặc nhiên** là phép biến đổi tương đương toàn hệ thống.

## 7. Kiểm tra hai luật Functor

Về bản chất, luật là một phát biểu cho **mọi** giá trị và hàm thích hợp. Kiểm thử trên vài trường hợp là cách phát hiện lỗi; một tập ca hữu hạn chưa đủ làm chứng minh tổng quát. Tuy vậy, kiểm thử luật rất hữu ích khi phát triển thư viện có phép `map`.

### 7.1. Kiểm tra mảng

Sử dụng `sameNumbers` đã định nghĩa ở phần 2:

```ts
const examples: readonly (readonly number[])[] = [
  [],
  [0],
  [1, 2, 3],
  [-4, 0, 7]
];

const idNumber = (n: number): number => n;
const f = (n: number): number => n + 2;
const g = (n: number): number => n * 3;

for (const xs of examples) {
  if (!sameNumbers(xs.map(idNumber), xs)) {
    throw new Error("Vi phạm identity law");
  }

  const separate = xs.map(f).map(g);
  const composed = xs.map(n => g(f(n)));
  if (!sameNumbers(separate, composed)) {
    throw new Error("Vi phạm composition law");
  }
}
```

Đoạn kiểm tra trên chỉ bao phủ các mảng và hàm đã cho. Nếu dùng **property-based testing**, bộ kiểm thử có thể sinh nhiều mảng, giá trị biên và hàm biến đổi thuần khiết hơn. Kết quả vẫn cần được hiểu theo giới hạn của các ca đã kiểm tra.

### 7.2. Kiểm tra `Option`

Sử dụng kiểu `Option` và `mapOption` ở phần 4:

```ts
function sameOptionNumber(
  a: Option<number>,
  b: Option<number>
): boolean {
  if (a.kind !== b.kind) return false;
  if (a.kind === "none") return true;
  return b.kind === "some" && Object.is(a.value, b.value);
}

const options: readonly Option<number>[] = [
  none<number>(),
  some(0),
  some(4),
  some(-3)
];

const idNumber = (n: number): number => n;
const plusOne = (n: number): number => n + 1;
const square = (n: number): number => n * n;

for (const option of options) {
  if (!sameOptionNumber(mapOption(option, idNumber), option)) {
    throw new Error("Option vi phạm identity");
  }

  const separate = mapOption(
    mapOption(option, plusOne),
    square
  );
  const composed = mapOption(
    option,
    n => square(plusOne(n))
  );

  if (!sameOptionNumber(separate, composed)) {
    throw new Error("Option vi phạm composition");
  }
}
```

Đối với `Option`, một lập luận mạnh hơn kiểm thử hữu hạn là **phân tích hai trường hợp**:

| Trạng thái | Đồng nhất | Hợp thành |
|---|---|---|
| `none` | `map(none,id)=none` | Hai vế đều là `none` |
| `some(x)` | `some(id(x))=some(x)` | Hai vế đều là `some(g(f(x)))` |

Vì `Option` chỉ có hai nhánh cấu trúc này, lập luận theo nhánh giải thích được bản chất của việc bảo toàn hai luật, với các hàm thuần khiết trong miền hợp lệ.

## 8. Áp dụng khi thiết kế phần mềm

Nếu đang xây dựng một cấu trúc có `map`, hãy đặt các câu hỏi:

1. **Ngữ cảnh `F` biểu diễn gì?** Một danh sách có thứ tự, giá trị có thể thiếu, hay loại cấu trúc khác?
2. **Mapper làm gì với giá trị và ngữ cảnh?** Nó có tự ý thêm, bỏ, biến đổi metadata hoặc đổi thứ tự không?
3. **`map(id, value) ≡ value` có luôn đúng?** Nếu không, luật đồng nhất đã bị vi phạm.
4. **`map(g, map(f, value)) ≡ map(g ∘ f, value)` có luôn đúng?** Nếu không, luật hợp thành đã bị vi phạm.
5. **Hàm `f`, `g` có thuần khiết không?** Nếu không, phải xem xét tác dụng phụ trước khi tối ưu bằng luật.
6. **Dữ liệu đầu vào có được giữ bất biến và kết quả có thể so sánh đúng ngữ nghĩa không?** `Readonly` của TypeScript chỉ cung cấp hạn chế ở mức kiểm tra kiểu, không tự đóng băng đối tượng tại runtime.

Một Functor đúng luật cho người dùng quyền suy luận bằng những công thức chung thay vì cần biết mọi chi tiết nội bộ. Điều này hỗ trợ việc hợp thành hàm, tính toán trên cấu trúc dữ liệu và xây dựng các API dễ dự đoán.

### 8.1. Không nhầm `map` với `flatMap`

Functor áp dụng hàm dạng `A → B` vào một ngữ cảnh. Nếu hàm trả về **chính một ngữ cảnh mới** (`A → Option<B>`), ánh xạ thông thường tạo ra ngữ cảnh lồng:

```ts
const safeInverse = (n: number): Option<number> =>
  n === 0 ? none<number>() : some(1 / n);

const nested = mapOption(some(5), safeInverse);
// { kind: "some",
//   value: { kind: "some", value: 0.2 } }
```

Muốn kết hợp và làm phẳng hai lớp ngữ cảnh, ta thường cần `flatMap`/`chain`, gắn với các khái niệm **Monad**. Đây là một bước tiếp theo trong tư duy lập trình hàm, không thay thế hai quy luật Functor đang xét.

## 9. Bài tập tự kiểm tra

**Câu 1.** Viết hai luật Functor bằng ký hiệu `map` và giải thích tại sao `numbers.map(id) === numbers` có thể `false` dù luật đồng nhất vẫn đúng.

**Câu 2.** Cho `f(x)=x+3` và `g(x)=x*2`. Tính `[1,2].map(f).map(g)` và viết biểu thức tương đương chỉ dùng một lượt `map`.

**Câu 3.** Vì sao một mapper luôn đảo ngược danh sách sau khi áp dụng hàm lại không thỏa luật Functor trên mảng có thứ tự?

**Câu 4.** Với `none<number>()`, điều gì phải xảy ra khi dùng `mapOption(none<number>(), x => x+1)`?

**Câu 5.** Trong ứng dụng ghi log, việc thay hai lượt `map` bằng một lượt `map` hợp thành có thể làm thay đổi hành vi quan sát được như thế nào?

**Câu 6.** Một kiểu dữ liệu đã vượt qua kiểm tra `map(id, fa) ≡ fa`. Điều đó có đủ chứng minh nó là Functor đúng luật không? Vì sao?

<details>
<summary>Đáp án gợi ý</summary>

1. Identity: `map(id, fa) ≡ fa`; composition: `map(g, map(f, fa)) ≡ map(g ∘ f, fa)`. Hai mảng có thể tương đương nội dung dù khác tham chiếu đối tượng.
2. `[8,10]`. Viết `[1,2].map(x => g(f(x)))`.
3. Vì `map(id,[1,2,3])` khi đó thành `[3,2,1]`, vi phạm identity.
4. Kết quả vẫn là `none` và callback không được gọi.
5. Hai lượt duyệt thực hiện hết `f` trước rồi mới thực hiện `g`; một lượt hợp thành thực hiện `f` rồi `g` cho từng phần tử. Thứ tự log hoặc tác dụng phụ khác đi.
6. Chưa đủ. Phải kiểm tra thêm composition. `mapTwice` ở phần 5 cho phản ví dụ có identity nhưng không thỏa composition.

</details>

## Ghi nhớ

- **Functor** cung cấp cách ánh xạ một hàm vào ngữ cảnh và phải tuân thủ các luật đại số tương ứng.
- **Quy luật đồng nhất:** `map(id, fa) ≡ fa` — ánh xạ hàm đồng nhất không đổi ý nghĩa dữ liệu trong ngữ cảnh.
- **Quy luật hợp thành:** `map(g, map(f, fa)) ≡ map(g ∘ f, fa)` — ánh xạ hai lần tương đương ánh xạ một lần bằng hàm hợp thành.
- Hai luật là cơ sở để suy luận và tái cấu trúc các **pipeline thuần khiết**; việc xử lý tác dụng phụ, so sánh kết quả và giới hạn runtime vẫn cần được kiểm soát.
- Tên phương thức `map` hoặc chữ ký kiểu phù hợp **không tự bảo đảm** một cấu trúc là Functor đúng luật.
