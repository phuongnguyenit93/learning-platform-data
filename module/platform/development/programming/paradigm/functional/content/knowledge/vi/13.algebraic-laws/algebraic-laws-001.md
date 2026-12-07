# Vì sao cần quy luật khi thiết kế các phép biến đổi tổng quát?

## Mục tiêu học tập

Khi viết hàm cho một kiểu dữ liệu cụ thể, ta có thể kiểm tra kết quả bằng một vài ví dụ. Nhưng khi thiết kế một phép biến đổi **tổng quát** như `map`, `fold`, `combine` hay `flatMap`, thư viện không biết trước người dùng sẽ truyền kiểu giá trị, hàm biến đổi hay cấu trúc dữ liệu nào. **Quy luật đại số** (*algebraic laws*) giúp mô tả những tính chất mà mọi cách triển khai hợp lệ đều phải giữ.

Học xong bài này, người học có thể:

- Phân biệt **chữ ký kiểu** (API làm được gì) với **quy luật ngữ nghĩa** (API phải hành xử thế nào).
- Giải thích các luật **đồng nhất** (*identity*), **kết hợp** (*associativity*) và **hợp thành** (*composition*) bằng ví dụ.
- Nhận biết các luật cơ bản của **Functor**, **Monad** và cấu trúc **Monoid**, cùng lý do chúng quan trọng cho việc biến đổi dữ liệu.
- Dùng quy luật để suy luận về refactor, ghép pipeline, fold và việc tổng hợp dữ liệu theo nhóm.
- Phân biệt phép biến đổi tương đương về **giá trị quan sát được** với việc có cùng tham chiếu, cùng thời gian thực thi hoặc cùng tác dụng phụ.
- Thiết kế ví dụ kiểm tra quy luật và nhận diện các giả định dễ bị bỏ qua, đặc biệt là tính thuần, số thực dấu phẩy động và cách xử lý lỗi.

## 1. Kiểu dữ liệu trả lời “được phép làm gì”; quy luật trả lời “phải giữ điều gì”

Xét ý tưởng `map` cho một cấu trúc chứa giá trị: nhận một hàm biến đổi `A → B` rồi cho ra một cấu trúc chứa giá trị kiểu `B`.

```text
map : (A → B) → F<A> → F<B>
```

Chỉ nhìn chữ ký, ta chưa biết `map` có giữ nguyên **cấu trúc** hay **thứ tự** phần tử không. Một hiện thực kỳ lạ vẫn có thể cùng chữ ký:

```ts
function badMap<A, B>(
  values: readonly A[],
  f: (value: A) => B,
): B[] {
  return values.map(f).reverse();
}

badMap([1, 2, 3], (x) => x * 10); // [30, 20, 10]
```

`badMap` nhận đúng hàm `A → B` và trả `B[]`, nhưng đảo thứ tự sau khi biến đổi. Nếu thư viện quảng bá nó là phép `map` tuân thủ quy luật Functor, cách này sẽ không hợp lệ. Luật **identity** yêu cầu áp dụng hàm đồng nhất không làm thay đổi nội dung cấu trúc:

```text
map(id, [1, 2, 3]) ≈ [1, 2, 3]
badMap(id, [1, 2, 3]) = [3, 2, 1]   -- Vi phạm.
```

Ký hiệu `≈` ở đây có nghĩa là **tương đương theo ngữ nghĩa quan sát được** đã định nghĩa cho API. Hai mảng mới có thể khác tham chiếu trong bộ nhớ nhưng vẫn có cùng các phần tử theo thứ tự. Với các API mà danh tính đối tượng, thời điểm I/O hoặc hiệu ứng khác là một phần hợp đồng, khái niệm “quan sát được” phải được mở rộng tương ứng.

**Quy luật là phần của hợp đồng hành vi**, không phải chỉ là chú thích trang trí. Chúng cho phép người dùng suy luận về mã tổng quát mà không cần biết hiện thực bên trong.

### 1.1. “Đại số” ở đây nghĩa là gì?

Trong ngữ cảnh lập trình hàm, ta thường xét một **tập giá trị hoặc một cấu trúc kiểu**, một số **phép toán** và các **phương trình** mà chúng thỏa mãn. Ví dụ:

- Kiểu chuỗi cùng phép nối chuỗi và chuỗi rỗng.
- Kiểu danh sách cùng phép nối danh sách và danh sách rỗng.
- Kiểu `Option<A>` cùng phép `map` và các luật về cách `map` tương tác với hàm đồng nhất/hợp thành.
- Kiểu `Result<E, A>` cùng phép `flatMap` và các luật điều khiển chuỗi phép tính có thể thất bại.

Các cấu trúc trên **không nhất thiết là cùng một loại đại số**. Chẳng hạn, Monoid nói về một phép kết hợp hai giá trị và phần tử đơn vị; Functor nói về việc nâng một hàm biến đổi vào một ngữ cảnh; Monad mô tả cách nối những phép tính có ngữ cảnh. Mỗi cấu trúc có các luật riêng.

## 2. Ba dạng quy luật thường gặp

### 2.1. Luật đồng nhất: làm một việc “trung tính” không đổi kết quả

Một phép biến đổi tổng quát thường có thao tác hoặc giá trị không làm thay đổi ý nghĩa:

```text
id(x) = x

f(id(x)) = f(x)
id(f(x)) = f(x)
```

Với hàm hợp thành, `id` là hàm đơn vị. Với nối chuỗi, `""` là phần tử đơn vị:

```text
"" + s = s
s + "" = s
```

Luật đồng nhất giúp ta **thêm hoặc bỏ bước trung tính** mà không làm đổi ý nghĩa chương trình. Nếu `map(id, xs)` làm biến mất phần tử, ghi log bất ngờ hoặc đảo thứ tự, người gọi không thể coi nó là phép biến đổi trung tính.

### 2.2. Luật kết hợp: thay đổi cách nhóm không đổi kết quả

Một phép toán hai ngôi `⊕` có tính **kết hợp** khi:

```text
(a ⊕ b) ⊕ c = a ⊕ (b ⊕ c)
```

Tính kết hợp nói về **dấu ngoặc**, không phải đổi thứ tự các toán hạng. Chẳng hạn, nối chuỗi:

```text
("ab" + "c") + "d" = "abcd"
"ab" + ("c" + "d") = "abcd"
```

Nhưng nối chuỗi **không giao hoán**:

```text
"ab" + "cd" ≠ "cd" + "ab"
```

Khi phép kết hợp có tính kết hợp, hệ thống có thể gom các phần tử thành từng nhóm mà vẫn giữ đúng thứ tự ban đầu. Điều đó đặc biệt hữu ích cho `fold`, xử lý theo lô và tính toán theo cây.

### 2.3. Luật hợp thành: gộp các bước được phép khi chúng giữ ý nghĩa

Với các hàm thuần `f` và `g`, thường mong muốn:

```text
map(g, map(f, xs)) ≈ map(x => g(f(x)), xs)
```

Vế trái biến đổi hai lượt, vế phải hợp thành hai hàm thành một lượt. Quy luật cho ta lý do để xem chúng là **hai cách diễn đạt cùng một phép biến đổi**; nó không tự bảo đảm một cách viết nhanh hơn trong mọi runtime.

Với các hàm:

```text
compose(f, compose(g, h)) ≈ compose(compose(f, g), h)
compose(id, f) ≈ f
compose(f, id) ≈ f
```

Hợp thành hàm có tính kết hợp trong mô hình hàm thuần. Ta có thể sắp xếp lại dấu ngoặc khi đọc hoặc xây pipeline mà vẫn giữ ý nghĩa.

## 3. Tại sao tính thuần và khả năng thay thế biểu thức quan trọng?

**Referential transparency** là khả năng thay một biểu thức bằng giá trị của nó mà không làm thay đổi ý nghĩa quan sát được của chương trình, trong bối cảnh thích hợp. Các hàm thuần và dữ liệu bất biến làm những lập luận đại số trở nên đáng tin cậy.

Ví dụ hàm thuần:

```ts
const double = (n: number): number => n * 2;
const plusOne = (n: number): number => n + 1;

const first = [1, 2, 3].map(double).map(plusOne);
const second = [1, 2, 3].map((n) => plusOne(double(n)));

// first và second có cùng giá trị phần tử: [3, 5, 7].
```

Trong trường hợp này, hai phiên bản cùng biến mỗi phần tử `n` thành `2n + 1`, giữ nguyên thứ tự. Nếu `double` hoặc `plusOne` dựa vào trạng thái ngoài, quan hệ tương đương cần xét lại.

Ví dụ phản chứng với tác dụng phụ:

```ts
let log: string[] = [];

function recordDouble(n: number): number {
  log.push("double:" + n);
  return n * 2;
}

function recordIncrement(n: number): number {
  log.push("increment:" + n);
  return n + 1;
}

log = [];
[1, 2].map(recordDouble).map(recordIncrement);
// log = ["double:1", "double:2", "increment:2", "increment:4"]

log = [];
[1, 2].map((n) => recordIncrement(recordDouble(n)));
// log = ["double:1", "increment:2", "double:2", "increment:4"]
```

Hai pipeline trả **cùng mảng giá trị** `[3, 5]`, nhưng thứ tự log khác. Nếu log là hành vi mà hệ thống quan tâm, hai chương trình **không tương đương về hành vi quan sát được**.

Điều đó dẫn đến nguyên tắc:

> Dùng quy luật để refactor an toàn khi các điều kiện của quy luật được đáp ứng; phải nói rõ những hiệu ứng nào được phép quan sát và những giả định nào đang được sử dụng.

Trong JavaScript/TypeScript, ngay cả thao tác `map` trên mảng cũng có các chi tiết runtime như mảng thưa, getter, Proxy hoặc callback có đối số `index` và `array`. Khi nêu luật đại số của Functor cho danh sách, ta đang nói về **mô hình các giá trị danh sách và hàm thuần**; việc áp dụng cho mã JavaScript cụ thể cần xét những chi tiết phát sinh này.

## 4. Monoid: một phép kết hợp và một phần tử đơn vị

Một **Monoid** gồm một tập giá trị (hoặc kiểu giá trị) `M`, phép toán `combine: (M, M) → M` và phần tử `empty: M` thỏa:

```text
Luật kết hợp:
combine(combine(a, b), c) = combine(a, combine(b, c))

Luật đơn vị trái:
combine(empty, a) = a

Luật đơn vị phải:
combine(a, empty) = a
```

Hình dung `empty` là kết quả của việc “chưa tổng hợp phần tử nào”, còn `combine` là cách ghép hai kết quả từng phần.

Một vài ví dụ:

| Kiểu giá trị | Phép kết hợp | Phần tử đơn vị | Ghi chú |
| --- | --- | --- | --- |
| Chuỗi | Nối chuỗi | `""` | Giữ thứ tự; không giao hoán |
| Danh sách | Nối danh sách | `[]` | So sánh theo nội dung, không theo tham chiếu |
| Boolean | `&&` | `true` | Không gây tác dụng phụ |
| Boolean | `||` | `false` | Không gây tác dụng phụ |
| Số nguyên toán học | Cộng | `0` | Tính kết hợp trong miền số nguyên |
| Số nguyên toán học | Nhân | `1` | Tính kết hợp trong miền số nguyên |

**Cảnh báo khi dùng `number` trong JavaScript:** cộng floating-point không luôn có tính kết hợp vì làm tròn giữa các bước; `NaN`, vô cực hoặc tràn miền số cũng cần xem xét. Đừng suy trực tiếp từ quy luật trên số nguyên toán học sang mọi giá trị của kiểu `number`.

### 4.1. Vì sao Monoid giúp xây một `fold` tổng quát?

Với Monoid, ta có thể gấp danh sách theo cùng một quy tắc:

```ts
type Monoid<A> = Readonly<{
  empty: A;
  combine: (left: A, right: A) => A;
}>;

function foldMonoid<A>(
  items: readonly A[],
  monoid: Monoid<A>,
): A {
  return items.reduce(
    (acc, item) => monoid.combine(acc, item),
    monoid.empty,
  );
}

const textMonoid: Monoid<string> = {
  empty: "",
  combine: (a, b) => a + b,
};

foldMonoid(["Học ", "lập trình ", "hàm"], textMonoid);
// "Học lập trình hàm"

foldMonoid([], textMonoid); // ""
```

Giá trị `empty` định nghĩa kết quả khi không có phần tử. Tính kết hợp cho phép suy luận về cách nhóm thao tác, còn việc không cần biết chi tiết `A` khiến `foldMonoid` dùng được với nhiều kiểu dữ liệu.

**Chữ ký `Monoid<A>` chưa thể tự kiểm tra các luật.** Một đối tượng có đủ hai thuộc tính `empty` và `combine` vẫn có thể vi phạm kết hợp hoặc đơn vị. Tính đúng đắn phụ thuộc vào người thiết kế cung cấp một **instance hợp luật**.

### 4.2. Ví dụ phản chứng: “trung bình hai số” không kết hợp

Giả sử ta muốn tính trung bình dữ liệu bằng phép:

```ts
const meanOfTwo = (a: number, b: number): number => (a + b) / 2;

meanOfTwo(meanOfTwo(10, 20), 30); // 22.5
meanOfTwo(10, meanOfTwo(20, 30)); // 17.5
```

Hai cách nhóm cho kết quả khác nhau. Do đó, không thể dùng `meanOfTwo` như phép gộp Monoid để tính trung bình một tập giá trị theo nhóm tùy ý.

Thay vào đó, gộp **hai thống kê đủ thông tin**: tổng và số phần tử.

```ts
type Stats = Readonly<{
  total: number;
  count: number;
}>;

const statsMonoid: Monoid<Stats> = {
  empty: { total: 0, count: 0 },
  combine: (a, b) => ({
    total: a.total + b.total,
    count: a.count + b.count,
  }),
};

const asStats = (n: number): Stats => ({ total: n, count: 1 });

const aggregate = [10, 20, 30]
  .map(asStats)
  .reduce(statsMonoid.combine, statsMonoid.empty);

const average = (s: Stats): number | null =>
  s.count === 0 ? null : s.total / s.count;

// aggregate = { total: 60, count: 3 }
average(aggregate); // 20
```

Ở mức số nguyên toán học hoặc trong miền cộng không gây sai số, phép kết hợp cặp `(total, count)` thỏa các luật Monoid. Sau khi gộp xong mới chia `total / count`. Với số thực dấu phẩy động, việc đổi cách nhóm phép cộng vẫn có thể gây sai khác làm tròn; nếu yêu cầu tính chính xác cao, phải chọn biểu diễn và thuật toán phù hợp.

## 5. Functor: phép `map` phải tôn trọng hai quy luật

**Functor** mô tả một ngữ cảnh kiểu `F<A>` cùng khả năng đưa một hàm `A → B` thành phép biến đổi `F<A> → F<B>`, giữ lại ý nghĩa cấu trúc/ngữ cảnh mà không tùy tiện thay đổi nó.

Hai luật Functor cơ bản:

```text
1. Identity:
   map(id, fa) ≈ fa

2. Composition:
   map(g, map(f, fa)) ≈ map(x => g(f(x)), fa)
```

Luật identity đảm bảo rằng **không biến đổi giá trị** thì không biến đổi ý nghĩa cấu trúc. Luật composition bảo đảm việc **ghép hai phép biến đổi giá trị** không phụ thuộc cách ta phân chia thành các bước `map`.

### 5.1. Ví dụ `Option` tuân thủ quy luật

Kiểu `Option<A>` biểu diễn **có giá trị** (`some`) hoặc **không có giá trị** (`none`) mà không cần dùng `null` làm kết quả bất ngờ:

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> => ({ tag: "some", value });

const none: Option<never> = { tag: "none" };

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.tag === "some"
    ? some(f(option.value))
    : none;
}

const id = <A>(value: A): A => value;
const square = (n: number): number => n * n;
const toLabel = (n: number): string => "Giá trị: " + n;

// Identity: nội dung không đổi.
mapOption(some(3), id);   // { tag: "some", value: 3 }
mapOption(none, id);      // { tag: "none" }

// Composition: hai cách biến đổi có cùng ý nghĩa.
mapOption(mapOption(some(3), square), toLabel);
// { tag: "some", value: "Giá trị: 9" }

mapOption(some(3), (n) => toLabel(square(n)));
// { tag: "some", value: "Giá trị: 9" }
```

Với `none`, cả hai phép biến đổi đều giữ ngữ cảnh “không có giá trị”. Với `some(x)`, phép biến đổi tác động lên `x` rồi gói lại trong `some`. Một hiện thực `mapOption` mà tự chuyển `some` thành `none` ở một vài trường hợp tùy tiện có thể vẫn hợp kiểu, nhưng phá luật.

### 5.2. Vì sao cần luật Functor khi tạo API tổng quát?

Giả sử thư viện định nghĩa một hàm nâng phép tính vào mọi kiểu hỗ trợ `map`. Người dùng mong đợi các pipeline như sau có cùng kết quả theo hợp đồng:

```text
F<A> -- map(f) --> F<B> -- map(g) --> F<C>

  tương đương với

F<A> ---------- map(g ∘ f) --------> F<C>
```

Quy luật này giúp việc **trích xuất hàm**, **hợp nhất bước biến đổi** hoặc **đổi cách bố trí pipeline** có cơ sở. Không có luật, cùng một giao diện kiểu có thể diễn giải theo những cách bất ngờ; mọi phép biến đổi tổng quát đều phải kiểm tra chi tiết từng instance.

Luật Functor **không** quy định dữ liệu phải đánh giá sớm hay lười. Một ngữ cảnh có thể tính giá trị ngay, hoặc mô tả phép tính sẽ được thực hiện khi consumer yêu cầu. Chiến lược đánh giá và quản lý tác dụng phụ phải được thiết kế và mô tả riêng.

## 6. Monad: quy luật cho việc nối những phép tính có ngữ cảnh

Khi một bước có thể thất bại hoặc trả về một ngữ cảnh mới, `map` thường không đủ để nối các bước một cách trực tiếp.

Ví dụ:

```text
parseNumber : string → Result<number>
validate   : number → Result<number>
```

Nếu dùng `map` để đưa `validate` lên một `Result<number>`, ta có thể thu được ngữ cảnh lồng nhau `Result<Result<number>>`. Một thao tác như `flatMap` (còn gọi là `bind` hoặc `chain`) cho phép nối bước và **làm phẳng đúng một lớp ngữ cảnh**.

Với `of` (đưa một giá trị thuần vào ngữ cảnh) và `flatMap`, ba luật Monad cơ bản:

```text
1. Left identity:
   flatMap(of(a), f) ≈ f(a)

2. Right identity:
   flatMap(ma, of) ≈ ma

3. Associativity:
   flatMap(flatMap(ma, f), g)
   ≈ flatMap(ma, x => flatMap(f(x), g))
```

Ở đây `f : A → M<B>` và `g : B → M<C>`. Luật kết hợp nói về **cách nhóm thao tác nối các bước**, không nói rằng có thể tự ý đổi thứ tự `f` và `g`.

### 6.1. Xây `Result` với `flatMap`

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = string>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "err", error });

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}

function parsePositiveInt(raw: string): Result<number, string> {
  if (!/^[0-9]+$/.test(raw)) {
    return err("Phải là chuỗi chữ số không âm");
  }
  const n = Number(raw);
  if (!Number.isSafeInteger(n) || n === 0) {
    return err("Phải là số nguyên dương an toàn");
  }
  return ok(n);
}

function requirePort(n: number): Result<number, string> {
  return n <= 65535
    ? ok(n)
    : err("Cổng phải nằm trong khoảng 1..65535");
}

const parsed = parsePositiveInt("8080");
const checked = flatMapResult(parsed, requirePort);
// checked = { tag: "ok", value: 8080 }

const invalid = flatMapResult(
  parsePositiveInt("99999"),
  requirePort,
);
// invalid = { tag: "err", error: "Cổng phải nằm trong khoảng 1..65535" }
```

Nếu đầu vào là `err`, `flatMapResult` giữ lỗi, không gọi `next`. Nếu đầu vào là `ok`, hàm tiếp theo quyết định tiếp tục thành công hay thất bại. Mỗi phép tính thao tác trên giá trị tường minh, cho phép kiểm thử độc lập.

### 6.2. Đọc ba luật Monad bằng tình huống thực tế

- **Left identity:** đưa một giá trị vào `ok` rồi áp dụng bước `f` phải giống việc gọi `f` trực tiếp với giá trị đó. Lớp bọc ban đầu không được tự thêm hành vi.
- **Right identity:** nối thêm bước “chỉ bọc lại bằng `ok`” không được thay đổi kết quả, kể cả trường hợp lỗi.
- **Associativity:** xử lý `parse`, `validate`, `transform` theo kiểu “ghép hai bước trước” hoặc “ghép hai bước sau” phải giữ cùng luồng kết quả/lỗi.

Nếu một instance `flatMap` tự ý bỏ qua lỗi, thay đổi đầu vào, ghi log khác nhau theo nhóm hoặc lặp lại bước đã chạy, các phép refactor dựa vào luật có thể không còn an toàn.

**Không phải mọi API có phương thức tên `flatMap` đều tự động là Monad.** Phải xác định đúng `of`, cách `flatMap` hoạt động và chứng minh hoặc kiểm tra các luật. Trong mô hình có hiệu ứng (I/O, bất đồng bộ, trạng thái), khái niệm tương đương phải tính đến cách các hiệu ứng được biểu diễn và quan sát; không thể chỉ so sánh giá trị cuối cùng.

## 7. Quy luật làm cho tối ưu hóa và refactor có căn cứ

Các quy luật hữu ích vì chúng cho phép một nhà phát triển hoặc công cụ biến đổi cấu trúc biểu thức mà vẫn biết **điều gì phải được giữ lại**.

| Phép biến đổi | Ý tưởng | Điều kiện cần kiểm tra |
| --- | --- | --- |
| `map(id, xs)` thành `xs` | Bỏ bước không đổi giá trị | Luật identity; không có hiệu ứng quan sát cần giữ |
| `map(g, map(f, xs))` thành `map(g ∘ f, xs)` | Hợp nhất hai phép `map` | Luật composition, hàm thuần và ngữ nghĩa API phù hợp |
| `filter(p).filter(q)` thành `filter(x => p(x) && q(x))` | Gộp điều kiện lọc | Predicate thuần, phụ thuộc vào phần tử; xét short-circuit và hành vi iterator |
| `fold` theo các nhóm khác nhau | Tổng hợp theo từng khối hoặc cây | Phép combine kết hợp; seed đơn vị; giữ thứ tự nếu không giao hoán |
| Chuỗi `flatMap` thay cách đặt ngoặc | Tổ chức lại pipeline có ngữ cảnh | Luật associativity của Monad |

Lấy thao tác lọc làm ví dụ:

```ts
const numbers = [1, 2, 3, 4, 5, 6];

const positive = (n: number): boolean => n > 0;
const even = (n: number): boolean => n % 2 === 0;

const twoPasses = numbers.filter(positive).filter(even);
const onePass = numbers.filter((n) => positive(n) && even(n));

// twoPasses và onePass đều là [2, 4, 6].
```

Với predicate thuần chỉ phụ thuộc vào giá trị phần tử, phép gộp hợp lý và thường tránh tạo mảng trung gian. Nhưng nếu callback đọc `index`, ghi log hoặc phụ thuộc vị trí trong **mảng đã lọc** của bước thứ hai, hai phiên bản có thể khác hành vi. Đây là ví dụ cho thấy **quy luật chỉ có sức mạnh khi hợp đồng và giả định được nêu rõ**.

### 7.1. Quy luật không có nghĩa là “cứ đổi thứ tự tùy ý”

Tính kết hợp cho phép đổi **dấu ngoặc** nhưng không tự cho phép đổi thứ tự:

```text
(a ⊕ b) ⊕ c  =  a ⊕ (b ⊕ c)      -- Tính kết hợp

a ⊕ b        =  b ⊕ a            -- Tính giao hoán (một luật khác)
```

Ví dụ nối chuỗi theo nhóm vẫn tạo `"abc"` nếu thứ tự `a`, `b`, `c` được giữ. Nhưng đổi thành `"bac"` làm thay đổi kết quả. Một bộ gộp phân tán muốn thực thi theo thứ tự bất kỳ phải dựa vào **các tính chất bổ sung** hoặc cơ chế giữ thứ tự, không thể chỉ viện dẫn tính kết hợp.

## 8. Tương đương theo luật không nhất thiết là “giống hệt” trong runtime

Để sử dụng quy luật chính xác, cần nói rõ ta đang quan sát điều gì.

### 8.1. Giá trị bằng nhau không đồng nghĩa tham chiếu bằng nhau

```ts
const original = [1, 2, 3];
const mapped = original.map((x) => x);

original === mapped; // false: hai object mảng khác tham chiếu.

// Nhưng cả hai đều chứa [1, 2, 3] theo cùng thứ tự.
```

Một quy luật Functor cho danh sách thường nói về **nội dung và cấu trúc logic**, không đòi runtime dùng lại chính object cũ. Nếu API yêu cầu tham chiếu ổn định để cache hoặc tối ưu giao diện, đó là **hợp đồng bổ sung** ngoài các luật về giá trị.

### 8.2. Số dấu phẩy động có thể vi phạm luật toán học

```ts
const a = 1e16;
const b = -1e16;
const c = 1;

(a + b) + c; // 1
a + (b + c); // 0
```

Cả hai biểu thức có cùng hạng tử nhưng khác cách nhóm. `Number` của JavaScript dùng phép toán dấu phẩy động với làm tròn; phép cộng không thỏa chính xác luật kết hợp trên toàn bộ miền giá trị.

Nếu dùng Monoid cộng để phân lô dữ liệu tiền tệ, phải xem xét **kiểu biểu diễn tiền** (số nguyên an toàn, `BigInt` hoặc decimal chính xác), giới hạn miền giá trị và quy tắc làm tròn. Với tổng có sai số chấp nhận được, có thể nêu một **mức dung sai** khi so sánh; dung sai đó phải là quyết định của nghiệp vụ, không phải thay thế cho chứng minh luật đúng tuyệt đối.

### 8.3. Tính lười, lỗi và khả năng kết thúc

Một pipeline eager có thể đánh giá toàn bộ phần tử khi tạo mảng; một pipeline lazy có thể chỉ tính khi consumer yêu cầu. Vì vậy, ngay cả khi các hàm thuần tạo ra cùng giá trị nếu chạy hoàn tất, hai cách viết có thể khác **thời điểm ném lỗi, lượng bộ nhớ, số phần tử tiêu thụ và việc có kết thúc hay không**.

Ví dụ, ghép `map` của hai nguồn lazy có thể giữ nguyên luật Functor về các **giá trị quan sát được khi được yêu cầu**, nhưng tính toán nào đã chạy và khi nào chạy vẫn cần được diễn giải theo ngữ nghĩa lazy cụ thể. Quy luật không tự loại bỏ yêu cầu quản lý tài nguyên hoặc xử lý tác dụng phụ.

## 9. Thiết kế và kiểm chứng quy luật cho một API mới

Giả sử bạn đang xây một thư viện `Box<A>` có phương thức `map`. Để người dùng có thể dùng nó như một Functor, hãy:

1. **Xác định khái niệm tương đương.** Hai `Box` được coi là tương đương theo giá trị bên trong, thứ tự, lỗi hay danh tính?
2. **Nêu hợp đồng kiểu.** `map` nhận `A → B` và trả `Box<B>`; nếu có `flatMap`, trả lời nó làm phẳng loại ngữ cảnh nào.
3. **Viết luật thành phương trình.** Với Functor: identity và composition. Với Monoid: kết hợp và đơn vị hai phía. Với Monad: ba luật `flatMap`.
4. **Nêu các giả định.** Hàm truyền vào có thuần không? Có thể thay đổi trạng thái dùng chung không? Dữ liệu có thể không kết thúc hoặc ném ngoại lệ không?
5. **Thử trường hợp biên.** Giá trị rỗng, một phần tử, nhiều phần tử, lỗi, dữ liệu lồng nhau, số lớn, `NaN` hoặc giá trị đặc biệt nếu API hỗ trợ.
6. **Dùng kiểm tra sinh dữ liệu khi thích hợp.** Các bộ thử nghiệm property-based tạo nhiều đầu vào và hàm đại diện, giúp tìm phản ví dụ nhưng không thay thế chứng minh cho mọi giá trị.
7. **Ghi luật trong tài liệu API.** Người bảo trì cần biết được những phép tối ưu/refactor nào được phép và điều kiện của chúng.

### 9.1. Một bài kiểm tra minh họa các luật Functor

Ví dụ tự chứa, giả định `Option`, `mapOption` và `id` đã được định nghĩa ở mục 5:

```ts
import assert from "node:assert/strict";

const inputs: Option<number>[] = [
  none,
  some(0),
  some(1),
  some(-2),
  some(100),
];

const f = (n: number): number => n * 2;
const g = (n: number): number => n + 3;

for (const input of inputs) {
  // Identity: map(id) tương đương về cấu trúc và nội dung.
  assert.deepStrictEqual(mapOption(input, id), input);

  // Composition: map(g) sau map(f) giống map(g ∘ f).
  const sequential = mapOption(mapOption(input, f), g);
  const combined = mapOption(input, (n) => g(f(n)));
  assert.deepStrictEqual(sequential, combined);
}
```

Đây là các **ví dụ kiểm tra** một số trường hợp, chưa phải chứng minh hình thức. Để thử nhiều dữ liệu hơn, có thể dùng property-based testing với generator cho `Option<A>` và tập hàm thuần phù hợp. Với những quy luật trên miền vô hạn, kiểm thử hữu hạn chỉ hỗ trợ phát hiện vi phạm; một chứng minh dựa vào định nghĩa vẫn có giá trị bổ sung.

### 9.2. Phác thảo chứng minh luật Functor cho `Option`

Chỉ có hai dạng:

- Nếu `option = none`, mọi lời gọi `mapOption(none, f)` trả `none`. Cả identity và composition đều đúng vì hai vế đều `none`.
- Nếu `option = some(x)`, `mapOption(some(x), id) = some(id(x)) = some(x)`. Với composition, vế trái là `some(g(f(x)))` và vế phải cũng là `some(g(f(x)))`.

Vì hai trường hợp bao phủ mọi `Option` theo định nghĩa, các luật đúng đối với **hàm thuần**, theo cách hiểu tương đương cấu trúc của các giá trị. Chứng minh ngắn này chính là lợi ích khi cấu trúc dữ liệu có định nghĩa rõ và hàm không mang trạng thái ẩn.

## 10. Quy luật hỗ trợ thiết kế API, không thay thế ý nghĩa nghiệp vụ

Một API có thể **hợp luật nhưng vẫn giải sai bài toán**. Ví dụ, phép nối chuỗi hợp luật Monoid, nhưng dùng nó để nối các trường chứa thông tin nhạy cảm vào log vẫn có thể sai về nghiệp vụ. Tương tự, một mô hình thống kê dùng `(total, count)` cho phép ghép nhóm an toàn theo toán học, nhưng còn cần yêu cầu về lọc dữ liệu, thiếu dữ liệu và giới hạn số học.

Mặt khác, một phép biến đổi có chủ đích **không thỏa một luật nào đó** vẫn có thể hữu ích; điều quan trọng là **đừng gắn nhãn nó là cấu trúc hợp luật mà nó không đáp ứng**. Hàm `reverseMap` có thể được cung cấp rõ ràng như một thao tác “biến đổi rồi đảo” thay vì thay thế cho `map` chuẩn.

Với mô hình lập trình hàm ở mức ngôn ngữ, có thể nhớ ba tầng trách nhiệm:

- **Kiểu:** bảo đảm hình dạng đầu vào/đầu ra và những lời gọi có thể biểu diễn.
- **Quy luật:** bảo đảm các phép biến đổi/ghép nối giữ đúng quan hệ ngữ nghĩa đã hứa.
- **Yêu cầu nghiệp vụ và môi trường:** quyết định dữ liệu đúng, ranh giới tác dụng phụ, độ chính xác số học, hiệu năng và tài nguyên.

Khi cả ba tầng rõ ràng, thư viện tổng quát dễ sử dụng hơn, những thay đổi triển khai dễ kiểm chứng hơn và người đọc có cơ sở để suy luận mà không cần chạy từng trường hợp.

## 11. Câu hỏi và bài tập tự kiểm tra

**Bài 1 — Chữ ký và quy luật.** Vì sao `badMap` ở phần đầu vẫn có kiểu `(A[], A → B) → B[]` nhưng không thể được xem là phép `map` hợp luật cho danh sách? Hãy viết rõ luật bị vi phạm và phản ví dụ nhỏ nhất bạn tìm được.

**Bài 2 — Kết hợp hay giao hoán?** Cho phép nối chuỗi `+`, hãy kiểm tra:

```text
(a + b) + c = a + (b + c)

a + b = b + a
```

Phương trình nào đúng với mọi chuỗi? Phương trình nào sai? Điều đó ảnh hưởng ra sao khi gộp dữ liệu trên nhiều máy?

**Bài 3 — Monoid cho báo cáo.** Tạo `Monoid` cho `Stats` gồm `total` và `count`. Tính trung bình các số `[4, 6, 8, 10]` từ kết quả gộp và giải thích tại sao trung bình không nên được gộp bằng cách lấy trung bình hai nhóm mà bỏ qua kích thước nhóm.

**Bài 4 — Functor.** Với `Option` ở mục 5, chứng minh ngắn hai luật Functor bằng cách xét riêng `none` và `some(x)`.

**Bài 5 — Monad.** Với `Result` ở mục 6, giải thích vì sao:

```text
flatMapResult(err("hỏng"), f)
```

phải giữ nguyên lỗi nếu muốn duy trì hợp đồng nối phép tính. Chọn một trong ba luật Monad để kiểm tra cụ thể trên giá trị `err`.

**Bài 6 — Tác dụng phụ.** Hai phiên bản `map(f).map(g)` và `map(g ∘ f)` trả cùng mảng. Nếu `f` và `g` cùng ghi log, tại sao vẫn chưa đủ để khẳng định hai chương trình tương đương quan sát được?

**Bài 7 — Số thực.** Tính `(1e16 + -1e16) + 1` và `1e16 + (-1e16 + 1)` trong JavaScript. Kết quả nói gì về khả năng thay đổi dấu ngoặc khi tổng hợp dữ liệu theo nhóm?

### Gợi ý đáp án

- **Bài 1:** `badMap([1, 2], id) = [2, 1]`, khác `[1, 2]`; vi phạm luật identity.
- **Bài 2:** Nối chuỗi kết hợp nhưng không giao hoán. Có thể đổi cách nhóm, cần giữ thứ tự đầu vào.
- **Bài 3:** Gộp `{total: a.total+b.total, count: a.count+b.count}` với seed `{total: 0, count: 0}`; tổng `28`, số phần tử `4`, trung bình `7`.
- **Bài 4:** `none` giữ nguyên; `some(x)` đưa `id` hay `g ∘ f` vào bên trong đúng như định nghĩa.
- **Bài 5:** Khi `err`, `flatMapResult` không gọi `f`, vì thế luật right identity trả cùng lỗi.
- **Bài 6:** Thứ tự log xen kẽ khác; giá trị cuối không phản ánh toàn bộ tác dụng phụ quan sát được.
- **Bài 7:** Kết quả lần lượt `1` và `0`; floating-point không kết hợp chính xác trên toàn miền.

## Kết luận

**Quy luật đại số là hợp đồng ngữ nghĩa giúp các phép biến đổi tổng quát có thể được suy luận và hợp thành một cách đáng tin cậy.** Chữ ký kiểu chỉ mô tả cách gọi; các luật identity, composition và associativity mô tả những quan hệ phải giữ khi thay đổi cách tổ chức biểu thức. Functor và Monad dùng các quy luật ấy để chuẩn hóa phép biến đổi và nối tính toán trong ngữ cảnh; Monoid giúp tổng hợp dữ liệu theo phép kết hợp có đơn vị. Khi áp dụng vào phần mềm, luôn xác định rõ khái niệm tương đương, tính thuần, phạm vi số học và tác dụng phụ trước khi dùng luật để refactor hoặc tối ưu hóa.
