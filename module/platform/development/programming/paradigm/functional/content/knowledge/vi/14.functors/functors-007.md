# Phân biệt một API có tên map với một Functor tuân thủ quy luật

Trong lập trình, ta thường gặp phương thức `map`: ánh xạ từng phần tử của mảng, đổi giá trị trong `Option`, biến đổi dữ liệu của một lời gọi bất đồng bộ hoặc chuyển đổi các cặp khóa–giá trị. Tuy cùng có tên `map`, **không phải API nào tên `map` cũng là phép ánh xạ của một Functor đúng nghĩa**. Một Functor không được xác định bởi tên hàm hoặc cú pháp gọi; nó được xác định bởi **kiểu phép ánh xạ** và **hai quy luật phải được bảo toàn**.

Bài thuộc chương **Functor** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là xây dựng cách đánh giá một API dựa trên hợp đồng có thể kiểm chứng: hàm thuần (*pure function*), dữ liệu bất biến, hàm bậc cao, hợp thành, tác dụng phụ và các giới hạn khi làm việc với phép tính lười hoặc bất đồng bộ. Những kết nối với Monad sẽ được giới thiệu để tránh nhầm lẫn giữa việc **biến đổi giá trị bên trong ngữ cảnh** và **nối các phép tính tạo thêm ngữ cảnh**.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Giải thích vì sao một phương thức có tên `map` chưa đủ để kết luận cấu trúc đó là Functor.
2. Đọc chữ ký khái niệm `map: (A -> B) -> F<A> -> F<B>` và xác định kiểu ngữ cảnh `F` được giữ lại.
3. Phát biểu và áp dụng **luật đồng nhất** (*identity*) và **luật hợp thành** (*composition*).
4. Phân biệt các ví dụ hợp luật như `Array`, `Option`, `Result` và `Reader` với các API `map` làm đảo thứ tự, loại bớt dữ liệu hoặc mất khóa.
5. Kiểm tra luật bằng ví dụ và kiểm thử tính chất, chọn phép so sánh giá trị thích hợp thay vì chỉ so sánh tham chiếu.
6. Xác định khi nào tối ưu hóa chuỗi `map` an toàn và khi nào tác dụng phụ, lỗi, mutation, lazy evaluation hoặc I/O làm thay đổi hành vi.

## 2. Một API tên map có thể có nhiều nghĩa

Ví dụ TypeScript:

~~~ts
const doubles = [1, 2, 3].map(n => n * 2);
// [2, 4, 6]

const unique = [1, 1, 2].filter((n, i, xs) =>
  xs.indexOf(n) === i
);
// [1, 2]
~~~

`Array.prototype.map` áp dụng callback để tạo một mảng kết quả. `filter` loại phần tử theo điều kiện. Một thư viện vẫn **có thể đặt tên `map` cho thao tác lọc hoặc tổng hợp**; cái tên đó không bảo đảm bất kỳ luật nào. Tương tự, chữ `map` còn có thể chỉ việc ánh xạ **khóa** trong `Map<K, V>`, việc tạo một đối tượng mới hoặc việc chạy một tác vụ.

Để đánh giá API, hãy hỏi:

| Câu hỏi | Ý nghĩa |
|---|---|
| Nó nhận một hàm `A -> B` thuần túy không? | Xem API có dạng ánh xạ giá trị hay yêu cầu thêm chỉ số, trạng thái, khóa hoặc tác dụng phụ |
| Nó biến `F<A>` thành `F<B>` không? | Kiểm tra có giữ cùng dạng ngữ cảnh kiểu `F` hay không |
| Ánh xạ bằng hàm đồng nhất có trả về giá trị tương đương ban đầu không? | Kiểm tra **identity** |
| Ánh xạ hai hàm liên tiếp có tương đương ánh xạ hợp thành của chúng không? | Kiểm tra **composition** |
| Khái niệm «tương đương» bao gồm những gì? | Phân biệt nội dung, tham chiếu, thứ tự, tác dụng phụ, lỗi và thời điểm đánh giá |

Điểm cốt lõi: **tên `map` là quy ước API; Functor là một hợp đồng đại số**.

## 3. Chữ ký khái niệm của phép ánh xạ Functor

Giả sử `F` là một **bộ tạo kiểu** (*type constructor*) có một vị trí kiểu có thể biến đổi. Ví dụ:

- `F<A> = Array<A>`: ngữ cảnh là danh sách.
- `F<A> = Option<A>`: ngữ cảnh có hoặc không có giá trị.
- Với kiểu lỗi `E` đã cố định, `F<A> = Result<A, E>`: ngữ cảnh thành công/thất bại, ánh xạ vào phía thành công.
- Với môi trường `R` đã cố định, `F<A> = Reader<R, A> = (R) -> A`: ngữ cảnh là phép tính phụ thuộc vào môi trường.

Phép ánh xạ Functor có dạng:

\[
\operatorname{map}_F:(A\rightarrow B)\rightarrow F(A)\rightarrow F(B).
\]

Đọc từ trái sang phải: cung cấp hàm chuyển một giá trị kiểu \(A\) sang kiểu \(B\), sau đó áp dụng phép chuyển ấy **bên trong ngữ cảnh \(F\)** để nhận \(F(B)\). `map` là **hàm bậc cao** vì nhận một hàm làm đối số.

~~~text
          f: A ─────────────► B
             │                │
         đưa vào F         đưa vào F
             │                │
             ▼    map_F(f)    ▼
           F<A> ───────────► F<B>
~~~

Trong TypeScript, chưa có cách trực tiếp biểu diễn một tham số kiểu bậc cao `F<_>` cho mọi constructor bằng một generic thông thường. Vì vậy, ở bài học này ta dùng các hàm cụ thể như `mapOption`, `mapResult` hoặc `mapReader`. Một thư viện mô phỏng *higher-kinded types* (HKT) có thể cung cấp giao diện trừu tượng hơn, nhưng tên `Functor` trong kiểu của thư viện vẫn **không tự chứng minh** các luật của implementation.

### «Giữ ngữ cảnh» nghĩa là gì?

Với `Option`, `none` vẫn là `none`; `some(a)` trở thành `some(f(a))`. Với `Array`, phép ánh xạ thông thường giữ thứ tự và số vị trí của mảng, biến mỗi giá trị từ kiểu \(A\) sang \(B\). Với `Reader`, hàm mới vẫn nhận cùng môi trường \(R\), chỉ biến đổi kết quả.

Đó là các ví dụ cụ thể. Không nên biến câu «giữ ngữ cảnh» thành quy tắc cứng rằng **mọi** Functor phải gọi callback một lần cho mỗi phần tử, cấp phát đúng một đối tượng mới hoặc giữ nguyên tham chiếu. Quy luật được phát biểu bằng **sự tương đương của giá trị trong mô hình đang xét**, và cấu trúc của từng `F` quyết định ý nghĩa của việc giữ ngữ cảnh.

## 4. Hai luật Functor: identity và composition

Đặt \(\operatorname{id}_A(x)=x\), với mọi \(x\in A\). Đặt \((g\circ f)(x)=g(f(x))\).

### Luật 1 — Đồng nhất (*identity*)

\[
\operatorname{map}_F(\operatorname{id}_A,\ fa)=fa.
\]

Nếu ánh xạ một giá trị trong `F<A>` bằng hàm **không làm gì với giá trị**, kết quả phải tương đương với `fa`. Một `map` lén đảo danh sách, thêm dấu thời gian hoặc tăng bộ đếm quan sát được sẽ làm hỏng luật này.

### Luật 2 — Hợp thành (*composition*)

Với \(f:A\rightarrow B\) và \(g:B\rightarrow C\):

\[
\operatorname{map}_F(g,\operatorname{map}_F(f,fa))
=\operatorname{map}_F(g\circ f,fa).
\]

Nghĩa là **hai lượt ánh xạ liên tiếp** phải tương đương với **một lượt ánh xạ bằng hàm hợp thành**, xét theo giá trị ngữ cảnh. Trong mã:

~~~ts
const f = (n: number): number => n + 1;
const g = (n: number): string => "n=" + n;
const xs = [1, 2, 3];

const separate = xs.map(f).map(g);
const fused = xs.map(n => g(f(n)));
// Cả hai có nội dung ["n=2", "n=3", "n=4"].
~~~

Hai luật được viết gọn trong ngôn ngữ hàm kiểu Haskell:

~~~haskell
fmap id = id
fmap (g . f) = fmap g . fmap f
~~~

Đây là **phương trình về hành vi**, không phải phép so sánh địa chỉ bộ nhớ. Kiểu của một phương thức có thể đúng nhưng vẫn vi phạm cả hai luật.

## 5. Bằng nhau theo giá trị, không nhất thiết cùng tham chiếu

Trong JavaScript, nhiều phép `map` tạo đối tượng mới:

~~~ts
const source = [10, 20];
const mapped = source.map(x => x);

console.assert(mapped !== source); // Hai mảng khác tham chiếu.
console.assert(mapped.length === source.length);
console.assert(mapped[0] === source[0]);
console.assert(mapped[1] === source[1]);
~~~

Mặc dù `mapped !== source`, luật identity **vẫn đúng theo nội dung danh sách**. Nếu chỉ dùng `===` để kiểm thử luật cho mảng, đối tượng hoặc hàm, ta có thể báo sai một implementation hợp lệ.

Các dạng tương đương thường dùng:

| Ngữ cảnh | Cách xác định tương đương |
|---|---|
| Mảng số đơn giản | Cùng độ dài, cùng phần tử ở từng vị trí |
| `Option<A>` | Cùng nhánh `none` hoặc `some`; ở `some`, giá trị bên trong tương đương |
| `Result<A, E>` | Cùng nhánh lỗi/thành công và payload tương đương |
| `Reader<R, A>` | Cho cùng kết quả với mọi đầu vào môi trường \(R\) (*tương đương ngoại diên*) |
| Luồng hoặc tác vụ có I/O | Cần làm rõ có tính thứ tự, lỗi, timing, log và hiệu ứng vào tương đương hay không |

Phép thử trên một số giá trị mẫu **chưa chứng minh** hai hàm `Reader` bằng nhau trên mọi môi trường. Với ngữ cảnh có hiệu ứng, tương đương của các giá trị trả về có thể chưa đủ để kết luận hành vi tương đương.

## 6. Ví dụ hợp luật: Option/Maybe

Định nghĩa `Option<A>` để biểu diễn có hoặc không có giá trị:

~~~ts
type Option<A> =
  | { readonly tag: "none" }
  | { readonly tag: "some"; readonly value: A };

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B
): Option<B> {
  return option.tag === "none"
    ? { tag: "none" }
    : { tag: "some", value: f(option.value) };
}

const number: Option<number> = { tag: "some", value: 21 };
const missing: Option<number> = { tag: "none" };

mapOption(number, n => n * 2);
// { tag: "some", value: 42 }

mapOption(missing, n => n * 2);
// { tag: "none" }
~~~

**Giải thích luật identity:**

- Với `none`, `mapOption(none, id)` trả `none`.
- Với `some(a)`, `mapOption(some(a), id)` trả `some(id(a)) = some(a)`.

**Giải thích luật composition:**

- Với `none`, hai vế đều là `none` và không cần gọi `f` hoặc `g`.
- Với `some(a)`, hai lượt ánh xạ tạo `some(g(f(a)))`; ánh xạ hàm hợp thành cũng tạo `some(g(f(a)))`.

Trong mô hình thuần với các hàm `f`, `g` toàn phần, hai luật đúng với **mọi giá trị** thuộc `Option`. Đây là một lập luận theo **phân tích từng trường hợp**, không chỉ là ví dụ chạy thử.

Điều đáng chú ý: `mapOption` **không gọi callback khi gặp `none`** nhưng vẫn là Functor hợp luật. Như vậy, không có quy tắc nào bắt callback phải chạy đối với một giá trị không tồn tại.

## 7. Ví dụ hợp luật: Array/List

Với mảng bình thường trong JavaScript:

~~~ts
const values = [2, 4, 6];
const id = <T>(value: T): T => value;

const idMapped = values.map(id);
// [2, 4, 6]

const twiceThenLabel = values
  .map(n => n * 2)
  .map(n => "#" + n);

const fused = values.map(n => "#" + (n * 2));
// Đều có nội dung ["#4", "#8", "#12"].
~~~

Trong mô hình danh sách, luật composition đúng vì phần tử thứ \(i\) ở cả hai phía đều là \(g(f(x_i))\); các phần tử giữ nguyên thứ tự. Identity đúng vì phần tử thứ \(i\) vẫn là \(x_i\).

Với JavaScript, cần chú ý sự khác biệt giữa **mô hình List thuần** và API đầy đủ của `Array.prototype.map`:

~~~ts
const indexed = ["a", "b"].map((value, index) =>
  index + ":" + value
);
// ["0:a", "1:b"]
~~~

Callback thực tế của `Array.prototype.map` có thể nhận cả **chỉ số** và **mảng nguồn**. Chữ ký cơ bản của `Functor` chỉ nói đến `A -> B`. Ta có thể dùng `Array.prototype.map` như một phép ánh xạ Functor khi callback chỉ phụ thuộc vào **giá trị phần tử** và là hàm thuần. Khi callback đọc chỉ số, mảng nguồn hoặc sửa chúng, phép biến đổi đã mang thêm thông tin/hành vi ngoài chữ ký Functor đơn giản; phải kiểm chứng luật dưới giao diện chính xác mà ứng dụng sử dụng.

Mảng thưa (*sparse array*) trong JavaScript có các vị trí trống mà `map` bỏ qua; chúng cần một mô hình tương đương rõ ràng nếu dùng để kiểm thử. Các ví dụ trong bài dùng mảng dày, hữu hạn và callback toàn phần để tập trung vào hai luật.

## 8. Ví dụ hợp luật: Result/Either với phía thành công

Một kiểu `Result<A, E>` mang giá trị thành công hoặc lỗi:

~~~ts
type Result<A, E> =
  | { readonly tag: "ok"; readonly value: A }
  | { readonly tag: "error"; readonly error: E };

function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B
): Result<B, E> {
  return result.tag === "error"
    ? { tag: "error", error: result.error }
    : { tag: "ok", value: f(result.value) };
}

const ok: Result<number, string> =
  { tag: "ok", value: 12 };
const failed: Result<number, string> =
  { tag: "error", error: "MISSING_DATA" };

mapResult(ok, n => "ID-" + n);
// { tag: "ok", value: "ID-12" }

mapResult(failed, n => "ID-" + n);
// { tag: "error", error: "MISSING_DATA" }
~~~

Ở đây, `E` được **giữ cố định** và chỉ kiểu thành công biến đổi từ `A` sang `B`. `mapResult` thỏa luật Functor theo cùng lập luận hai trường hợp như `Option`.

Điều này không có nghĩa một `Result` chỉ được phép có một loại `map`. Nhiều thư viện cung cấp thêm `mapError` để biến đổi phía lỗi; mỗi phép có hợp đồng riêng. Nếu một API `map` tự ý biến lỗi thành thành công hoặc làm mất thông tin lỗi dù callback chỉ là hàm đồng nhất, luật identity có thể bị vi phạm.

## 9. Ví dụ hợp luật nhưng dễ bỏ sót: Reader

Một hàm phụ thuộc vào môi trường cũng có thể mang cấu trúc Functor. Đặt:

\[
\operatorname{Reader}(R,A)=R\rightarrow A.
\]

Nếu ta đang có phép tính nhận môi trường `R` để tạo `A`, có thể biến kết quả `A` sang `B` bằng cách **hợp thành hàm**:

~~~ts
type Reader<R, A> = (env: R) => A;

function mapReader<R, A, B>(
  source: Reader<R, A>,
  f: (value: A) => B
): Reader<R, B> {
  return env => f(source(env));
}

type Config = { readonly discountRate: number };

const getRate: Reader<Config, number> =
  config => config.discountRate;

const describeRate = mapReader(
  getRate,
  rate => Math.round(rate * 100) + "%"
);

describeRate({ discountRate: 0.15 }); // "15%"
~~~

**Luật identity:** `mapReader(source, id)` trả hàm `env => id(source(env))`, nên cho cùng kết quả với `source(env)` ở mọi môi trường.

**Luật composition:** ánh xạ qua `f` rồi `g` trả hàm `env => g(f(source(env)))`; ánh xạ bằng `g ∘ f` cũng như vậy.

Hai hàm được tạo ra có thể là hai đối tượng hàm khác nhau về `===`; luật đánh giá theo **hành vi trên đầu vào**. Nếu `source` đọc biến ngoài thay đổi hoặc `f` có tác dụng phụ, suy luận thuần có thể không còn áp dụng trực tiếp.

### Có Functor không gọi hàm ánh xạ nào không?

Có. Xét một cấu trúc `Constant<C, A>` chỉ thực sự chứa `C`, còn tham số kiểu `A` không xuất hiện ở dữ liệu:

~~~ts
type Constant<C, A> = {
  readonly value: C;
  // Dấu kiểu tùy chọn, không được gán giá trị ở runtime.
  readonly __phantom?: A;
};

function mapConstant<C, A, B>(
  box: Constant<C, A>,
  _f: (a: A) => B
): Constant<C, B> {
  return { value: box.value };
}
~~~

`mapConstant` không cần gọi `_f` vì **không có giá trị `A` nào bên trong để biến đổi**. Trường `__phantom` chỉ dùng để đưa tham số kiểu `A` vào định nghĩa TypeScript; trong mô hình Constant này, nó luôn vắng mặt ở runtime, không phải dữ liệu được phép bổ sung. Identity và composition vẫn đúng theo giá trị `C`. Ví dụ này cho thấy việc **«có thực sự gọi callback?» không phải tiêu chí đủ hoặc cần để quyết định một Functor**; phải nhìn cấu trúc và kiểm tra luật.

## 10. Phản ví dụ 1: Một map âm thầm đảo danh sách

Hãy xét một API trông có chữ ký như `map`:

~~~ts
function mapReversed<A, B>(
  items: readonly A[],
  f: (a: A) => B
): B[] {
  return items.map(f).reverse();
}

const values = [1, 2, 3];
const identity = <T>(x: T): T => x;

mapReversed(values, identity); // [3, 2, 1]
// Trong khi values là [1, 2, 3].
~~~

Đầu vào là mảng, đầu ra cũng là mảng và callback có kiểu `A -> B`. Nhưng luật identity yêu cầu `mapReversed(xs, id)` tương đương `xs` theo nội dung; ở đây thứ tự đã đổi. Do đó **API này không phải phép Functor map đúng luật cho ngữ cảnh danh sách thông thường**.

Mặt khác, bản thân phép `reverse` không sai: nó là một phép biến đổi hợp lệ khi được gọi **tường minh**. Vấn đề là giấu một phép biến đổi cấu trúc bổ sung sau tên `map`, rồi tuyên bố API tuân luật Functor.

### Một biến thể khác: loại trùng trong map

~~~ts
function mapAndDeduplicate<A, B>(
  items: readonly A[],
  f: (a: A) => B
): B[] {
  return [...new Set(items.map(f))];
}

mapAndDeduplicate([1, 1, 2], identity);
// [1, 2] khác danh sách gốc [1, 1, 2].
~~~

Tác vụ **lọc trùng** có giá trị trong ứng dụng, nhưng không thể dùng luật identity của Functor danh sách để biện minh cho việc đó. Nếu muốn cấu trúc `Set`, cần định nghĩa phép tương đương và các luật theo **Set** từ đầu; không tự đổi mô hình ở giữa mà vẫn coi đó là `map` của List.

## 11. Phản ví dụ 2: mapKeys làm mất dữ liệu khi trùng khóa

Chữ `map` trong `Map<K, V>` dễ gây nhầm: ánh xạ **giá trị** khi giữ nguyên khóa thường có dạng Functor theo tham số kiểu `V`. Ngược lại, ánh xạ **khóa** có thể gây xung đột: hai khóa khác nhau trở thành cùng một khóa và một giá trị bị ghi đè.

~~~ts
function mapKeys<K, L, V>(
  input: ReadonlyMap<K, V>,
  f: (key: K) => L
): Map<L, V> {
  const out = new Map<L, V>();
  for (const [key, value] of input) {
    out.set(f(key), value);
  }
  return out;
}

const original = new Map<number, string>([
  [1, "A"],
  [2, "B"],
  [3, "C"]
]);

const f = (key: number): string =>
  key === 2 ? "y" : "x";
const g = (_key: string): string => "z";

const twice = mapKeys(mapKeys(original, f), g);
const once = mapKeys(original, key => g(f(key)));

console.log(twice.get("z")); // "B"
console.log(once.get("z"));  // "C"
~~~

**Tại sao?**

1. Sau `f`, khóa `x` đại diện cho cả khóa gốc 1 và 3. Map còn thứ tự chèn `x` rồi `y`, với giá trị tương ứng `"C"` và `"B"`.
2. Sau `g`, hai khóa đều thành `z`; thao tác cuối ghi đè bằng `"B"`.
3. Nếu dùng `g ∘ f` ngay trên map gốc, ba phần tử được duyệt theo thứ tự 1, 2, 3; giá trị cuối ở `z` là `"C"`.

Hai vế của luật composition **khác nhau**, dù hàm ánh xạ khóa có một kiểu đầu vào/đầu ra trông tương tự `map`. Đây là phản ví dụ rất mạnh vì **luật identity với hàm khóa đồng nhất vẫn có thể đúng**, nhưng **composition thất bại** khi xung đột khóa.

Điều này không kết luận rằng *mọi* cách làm việc với `Map` đều không thể có Functor. Chẳng hạn, giữ nguyên khóa và chỉ ánh xạ **giá trị** bằng `mapValues` có thể tuân hai luật.

~~~ts
function mapValues<K, A, B>(
  input: ReadonlyMap<K, A>,
  f: (value: A) => B
): Map<K, B> {
  const out = new Map<K, B>();
  for (const [key, value] of input) {
    out.set(key, f(value));
  }
  return out;
}
~~~

Với callback thuần, khóa được bảo toàn và mỗi giá trị được biến đổi độc lập, nên hai luật đúng theo nội dung map. Cần luôn chỉ rõ **tham số kiểu nào** đang được ánh xạ.

## 12. Tác dụng phụ có thể làm hỏng luật dù kết quả trông đúng

Giả sử một thư viện cài đặt `map` như sau:

~~~ts
const events: string[] = [];

function mapWithTracking<A, B>(
  items: readonly A[],
  f: (value: A) => B
): B[] {
  events.push("mapped");
  return items.map(f);
}

const source = [1, 2];
const id = (n: number): number => n;

mapWithTracking(source, id);
// Mảng kết quả [1, 2], nhưng events đã thêm "mapped".
~~~

Theo **nội dung mảng**, luật identity trông như đúng. Theo **hành vi quan sát được của cả chương trình**, `mapWithTracking(source, id)` không tương đương việc chỉ dùng `source`: một sự kiện đã được ghi thêm. Khi hợp thành hai `mapWithTracking`, hàm ghi hai sự kiện; ánh xạ hợp thành chỉ ghi một sự kiện. Do đó composition cũng không giữ nguyên hành vi nếu tính các sự kiện vào mô hình tương đương.

Tương tự, nếu callback ghi log, cập nhật bộ đếm, gọi mạng, đọc đồng hồ hoặc ném lỗi, biến đổi hai lượt `map` thành một lượt có thể thay đổi **thứ tự**, **số lần** và **thời điểm** tác dụng phụ.

~~~ts
const trace: string[] = [];
const f = (n: number): number => {
  trace.push("f" + n);
  return n + 1;
};
const g = (n: number): number => {
  trace.push("g" + n);
  return n * 2;
};

const first = [1, 2].map(f).map(g);
// trace = ["f1", "f2", "g2", "g3"]

trace.length = 0;
const second = [1, 2].map(n => g(f(n)));
// trace = ["f1", "g2", "f2", "g3"]
// first và second đều có nội dung [4, 6].
~~~

Đây là ví dụ quan trọng của **referential transparency**: với hàm thuần, ta có thể thay biểu thức bằng kết quả hoặc biểu thức tương đương mà không thay đổi hành vi. Với tác dụng phụ, việc chỉ so sánh các giá trị cuối cùng có thể bỏ sót khác biệt. Vì thế, dùng luật Functor để **tối ưu hoặc tái cấu trúc** thường phải giả định callback thuần và toàn phần, hoặc có một mô hình hiệu ứng được đặc tả chặt chẽ.

## 13. Tính lười, bất đồng bộ và API tên map

Các API trên nguồn lười có thể áp dụng `map` **khi người gọi yêu cầu phần tử**, thay vì ngay lúc tạo pipeline:

~~~ts
function* mapLazy<A, B>(
  source: Iterable<A>,
  f: (value: A) => B
): Generator<B> {
  for (const value of source) {
    yield f(value);
  }
}

const lazy = mapLazy([1, 2, 3], n => n * 2);
// Chưa chạy vòng lặp trong thân generator.
console.log(lazy.next().value); // 2
~~~

Ở mức **danh sách giá trị sinh ra**, phép ánh xạ generator này có thể thỏa identity/composition cho các nguồn và callback thuần, với cách so sánh phù hợp. Nhưng muốn công bố rằng cả API streaming là một Functor đáng tin cậy, còn phải xác định:

- Luồng là **one-shot iterator** hay có thể tạo một iterator mới mỗi lần duyệt?
- Khi `break` hoặc hủy, có chuyển tín hiệu đóng nguồn và giải phóng tài nguyên không?
- Nếu callback gây lỗi hoặc tác dụng phụ, thứ tự và thời điểm chạy có thay đổi khi hợp thành không?
- Với nguồn vô hạn, phép so sánh «toàn bộ kết quả» chỉ có thể diễn giải qua quan sát hữu hạn, tính tương đương của các tiền tố hoặc một ngữ nghĩa phù hợp hơn.

### Promise.then có phải Functor map không?

`Promise.then` nhận callback và trả một promise mới, nên trông giống `map`. Khi callback trả giá trị thông thường, nó có thể được dùng để biến đổi giá trị thành công. Tuy nhiên, `then` còn **hấp thụ/flatten** những giá trị là promise hoặc thenable:

~~~ts
const source = Promise.resolve(3);

const transformed = source.then(n => n + 1);
// Promise<number>

const asyncTransformed = source.then(async n => n + 1);
// Vẫn Promise<number>, không phải Promise<Promise<number>>.
~~~

Vì thế, `then` là API có ngữ nghĩa **nối phép tính bất đồng bộ** gần với `bind/flatMap` hơn một `map` tổng quát đơn thuần, nhất là khi callback trả thêm ngữ cảnh. Cần xét cả đường thành công, lỗi và thời điểm đánh giá trước khi gán cho một phương thức bất đồng bộ các luật Functor. Không phải cứ phương thức nhận callback là thỏa chữ ký `(A -> B) -> F<A> -> F<B>` trên mọi kiểu \(B\).

## 14. Đừng nhầm map với flatMap hoặc fold

Với `Option`, nếu callback tự trả về `Option<B>`, thì `mapOption` cho kết quả **lồng ngữ cảnh**:

\[
\operatorname{map}_F:(A\to F(B))\to F(A)\to F(F(B)).
\]

~~~ts
function parsePositive(raw: string): Option<number> {
  const n = Number(raw);
  return Number.isFinite(n) && n > 0
    ? { tag: "some", value: n }
    : { tag: "none" };
}

const raw: Option<string> =
  { tag: "some", value: "12" };

const nested = mapOption(raw, parsePositive);
// { tag: "some", value: { tag: "some", value: 12 } }
~~~

Khi muốn **không còn lớp `Option` lồng nhau**, dùng phép `flatMap`:

~~~ts
function flatMapOption<A, B>(
  option: Option<A>,
  f: (value: A) => Option<B>
): Option<B> {
  return option.tag === "none"
    ? { tag: "none" }
    : f(option.value);
}

const flat = flatMapOption(raw, parsePositive);
// { tag: "some", value: 12 }
~~~

**Functor** mô tả cách nâng hàm thuần lên ngữ cảnh; **Monad** bổ sung cấu trúc để nối những phép tính tạo ngữ cảnh và thỏa bộ luật riêng. Còn `fold` thường **rút gọn/tổng hợp** nhiều phần tử thành một giá trị bằng accumulator và phép kết hợp.

~~~ts
const prices = [10, 20, 30];

const labeled = prices.map(n => "Giá: " + n);
// ["Giá: 10", "Giá: 20", "Giá: 30"]

const total = prices.reduce((sum, n) => sum + n, 0);
// 60
~~~

Không nên đánh đồng `map`, `flatMap` và `fold` chỉ vì chúng đều là hàm bậc cao dùng callback.

## 15. Hai luật giúp biến đổi chương trình như thế nào?

Trong pipeline thuần:

~~~ts
const orders = [
  { id: "A", amount: 100 },
  { id: "B", amount: 200 }
] as const;

const formatAmount = (n: number): string =>
  n.toFixed(0) + " VND";
const addPrefix = (s: string): string =>
  "Số tiền: " + s;

const twoMaps = orders
  .map(order => formatAmount(order.amount))
  .map(addPrefix);

const oneMap = orders.map(order =>
  addPrefix(formatAmount(order.amount))
);
// Hai mảng có cùng nội dung.
~~~

Đây là tối ưu thường gọi là **map fusion**. Nó có thể giảm số lần duyệt và số mảng trung gian, đồng thời giữ kết quả theo quy luật composition của Functor danh sách.

Tuy nhiên, cần kiểm chứng bốn tiền đề trong ứng dụng thực tế:

1. **Callback thuần:** không phụ thuộc vào log, state, số lần gọi, I/O hay thời điểm.
2. **Kiểu và miền hợp lệ:** `f` luôn tạo giá trị `B` mà `g` xử lý được; không âm thầm ném lỗi ở trường hợp cần xét.
3. **Ngữ cảnh giống nhau:** đang dùng cùng phép map của cùng Functor, không thêm thao tác lọc, sắp xếp hay xóa khóa giữa hai lượt.
4. **Mô hình quan sát:** chỉ cần bảo toàn giá trị cuối, hay còn yêu cầu thứ tự log, bộ nhớ, hủy, lỗi và timing?

Trong một số API lazy hoặc streaming, map fusion còn ảnh hưởng đến số lần đọc nguồn, việc cấp phát iterator và vòng đời tài nguyên. Luật đại số nói về **đẳng thức trong mô hình đã chọn**; nó không thay thế việc phân tích tác dụng phụ và hiệu năng của runtime.

## 16. Thiết kế một API map có thể kiểm chứng

Nếu đang xây thư viện hoặc mô hình dữ liệu mới, hãy đi theo trình tự:

1. **Định nghĩa ngữ cảnh `F`.** Nó chứa phần tử, đại diện kết quả có thể thiếu, đại diện phép tính phụ thuộc môi trường hay chỉ giữ metadata?
2. **Chỉ rõ vị trí kiểu được map.** Với `Result<A, E>`, đó là `A`; với `Map<K, V>` có thể là `V`; không dùng tên `map` để che việc đang thay đổi khóa hay hình dạng dữ liệu.
3. **Viết chữ ký `(A -> B) -> F<A> -> F<B>`.** Xem callback có cần biết chỉ số, mutate nguồn hoặc làm I/O không. Nếu cần, cân nhắc API riêng với hợp đồng rộng hơn.
4. **Định nghĩa phép tương đương.** So sánh phần tử theo nội dung, nhánh lỗi, hành vi của hàm, hay cả sự kiện bên ngoài? Không lấy `===` của mọi object làm chuẩn.
5. **Kiểm tra identity cho mọi biến thể.** Không chỉ trường hợp thành công, mà cả rỗng, lỗi, đầu vào biên.
6. **Kiểm tra composition với các cặp `f` và `g` đa dạng.** Một API có thể qua identity nhưng vẫn sai composition (ví dụ ánh xạ khóa gây collision).
7. **Rà soát mutation và tác dụng phụ.** Một implementation có thể tạo đúng mảng kết quả nhưng đồng thời sửa nguồn hoặc state ngoài.
8. **Đặc tả lười/hủy nếu có.** API streaming cần quy định số lần duyệt, quyền sở hữu iterator và đường giải phóng tài nguyên.

### Bảng quyết định nhanh

| API hoặc cách cài đặt | Có thể xem là Functor map? | Lý do |
|---|---|---|
| `Array.map(f)` với callback thuần chỉ dùng phần tử | Có, theo mô hình danh sách | Giữ phần tử theo vị trí, thỏa identity và composition |
| `mapOption(f)` như mục 6 | Có | Giữ nguyên nhánh `none`/`some`, biến đổi giá trị trong `some` |
| `mapResult(f)` trên phía `ok` | Có | Giữ nhánh lỗi, biến đổi kết quả thành công |
| `mapReader(f)` | Có | Hợp thành với kết quả của hàm môi trường |
| `mapConstant(f)` | Có | Cấu trúc không chứa giá trị kiểu `A`; hai luật vẫn đúng |
| `mapReversed(f)` | Không, với List thông thường | Vi phạm identity |
| `mapAndDeduplicate(f)` | Không, với List thông thường | Vi phạm identity khi có phần tử lặp |
| `mapKeys(f)` ghi đè collision | Không, nói chung | Có phản ví dụ vi phạm composition |
| `mapWithTracking(f)` | Không theo tương đương có hiệu ứng | Đổi số sự kiện khi áp dụng luật |
| Một API `map` có callback thêm index hoặc I/O | Chưa thể kết luận | Phải xác định lại chữ ký và mô hình tương đương |

## 17. Kiểm thử hai luật: đừng chỉ kiểm một ví dụ

Kiểu TypeScript không tự buộc hai luật. Với `Option<number>`, ta có thể tạo các trường hợp và đối chiếu theo **giá trị**:

~~~ts
function equalOption<A>(
  left: Option<A>,
  right: Option<A>,
  equalValue: (a: A, b: A) => boolean
): boolean {
  if (left.tag !== right.tag) return false;
  if (left.tag === "none") return true;
  return right.tag === "some"
    && equalValue(left.value, right.value);
}

const samples: readonly Option<number>[] = [
  { tag: "none" },
  { tag: "some", value: -2 },
  { tag: "some", value: 0 },
  { tag: "some", value: 7 }
];

const identity = (n: number): number => n;
const f = (n: number): number => n + 10;
const g = (n: number): string => "value=" + n;

for (const sample of samples) {
  const byIdentity = mapOption(sample, identity);
  console.assert(
    equalOption(byIdentity, sample, (a, b) => a === b)
  );

  const sequential = mapOption(mapOption(sample, f), g);
  const composed = mapOption(sample, n => g(f(n)));
  console.assert(
    equalOption(sequential, composed, (a, b) => a === b)
  );
}
~~~

Đây là kiểm thử mẫu; trong môi trường thực tế, có thể dùng **property-based testing** để sinh nhiều giá trị của `F<A>`, chọn nhiều cặp hàm thuần `f, g` và thu nhỏ trường hợp sai. Đừng giới hạn ở số dương: cần kiểm thử danh sách rỗng, nhánh lỗi, trùng khóa, dữ liệu lồng nhau và kiểu đầu vào/đầu ra khác nhau.

### Kiểm thử cần đủ ba lớp

| Lớp | Cần kiểm tra |
|---|---|
| Hợp đồng kiểu | `map` nhận `A -> B` và tạo `F<B>` với ngữ cảnh cố định |
| Luật đại số | Identity và composition theo phép tương đương đã chọn |
| Hành vi thực thi | Mutation, ngoại lệ, I/O, lazy evaluation, cancel, thứ tự callback và hiệu năng |

Một bài kiểm thử chỉ so sánh nội dung mảng có thể bỏ qua thao tác ghi log; một bài kiểm thử chỉ dùng `===` có thể báo sai vì mảng được tạo mới. **Bộ test phải bám vào hợp đồng thực tế**.

## 18. Bài tập tự kiểm tra

**Bài 1 — Chữ ký.** API nhận `(A -> B)` và `Option<A>`, trả `Option<B>`. Chỉ từ chữ ký, đã đủ khẳng định nó là Functor map chưa? Nêu hai luật còn cần kiểm tra.

**Bài 2 — Identity.** Cho:

~~~ts
function mapSorted(
  values: readonly number[],
  f: (n: number) => number
): number[] {
  return values.map(f).sort((a, b) => a - b);
}
~~~

Hãy tìm đầu vào và hàm `f` khiến luật identity thất bại.

**Bài 3 — Phân tích Option.** Vì sao `mapOption({ tag: "none" }, f)` được phép không gọi `f`? Hãy giải thích identity và composition của nhánh này.

**Bài 4 — Composition bị mất khi đổi khóa.** Dùng dữ liệu ở mục 11 để giải thích vì sao `mapKeys(mapKeys(original, f), g)` khác `mapKeys(original, x => g(f(x)))`.

**Bài 5 — Tính thuần.** Với `[1, 2].map(f).map(g)` và `[1, 2].map(x => g(f(x)))`, nếu mỗi callback ghi một dòng log, kết quả và thứ tự log có giống nhau không?

**Bài 6 — Reader.** Xây dựng `mapReader(reader, f)` rồi chứng minh bằng biến đổi biểu thức rằng hai luật đúng với mọi `env` khi `reader` và `f` thuần.

**Bài 7 — Map hay flatMap?** Cho `Option<string>` và `parsePositive: string -> Option<number>`. Vì sao dùng `mapOption` tạo `Option<Option<number>>`, còn `flatMapOption` tạo `Option<number>`?

**Bài 8 — Thiết kế API.** Một thư viện cung cấp `map` trên danh sách nhưng tự động bỏ mọi kết quả `null`. Hãy cho phản ví dụ vi phạm identity. Đề xuất một API đặt tên rõ hơn và cách sử dụng nếu thực sự cần cả ánh xạ và lọc.

### Gợi ý đáp án

1. **Chưa đủ**. Chữ ký mô tả hình dạng phép toán; phải kiểm chứng `map(id, fa) ≡ fa` và `map(g, map(f, fa)) ≡ map(g ∘ f, fa)`.
2. Chọn `values = [3, 1, 2]` và `f = n => n`. Kết quả `mapSorted(values, f)` là `[1, 2, 3]`, khác thứ tự đầu vào.
3. Nhánh `none` không chứa `A` để đưa vào callback; ánh xạ bằng bất kỳ hàm nào vẫn là `none`. Vì thế cả hai vế identity và composition đều là `none`.
4. Vì `f` làm khóa 1 và 3 cùng thành `x`; thao tác gộp xung đột đã mất thông tin thứ tự và giá trị. Khi áp dụng `g` sau đó, `"B"` là giá trị cuối; áp dụng hàm hợp thành một lượt thì `"C"` là giá trị cuối. Composition sai.
5. Nội dung kết quả có thể giống nhau, nhưng thứ tự log khác: hai lượt map chạy mọi `f` rồi mọi `g`, còn một lượt map chạy `f` rồi `g` cho từng phần tử.
6. `mapReader(reader, id)(env) = id(reader(env)) = reader(env)`. Với composition, `mapReader(mapReader(reader, f), g)(env) = g(f(reader(env))) = mapReader(reader, g ∘ f)(env)`.
7. `map` chỉ thay giá trị bên trong lớp `some`; hàm `parsePositive` đã trả thêm `Option` nên xuất hiện hai lớp. `flatMap` thay giá trị rồi không giữ lớp ngữ cảnh bổ sung ấy.
8. Chọn `[null, 1]` và hàm đồng nhất; kết quả còn `[1]` nên identity sai. Có thể đặt tên `filterMap`/`mapNotNull` với hợp đồng rõ ràng, hoặc dùng `map` rồi `filter` trong hai bước riêng.

## 19. Ghi nhớ khi dùng Functor trong thiết kế phần mềm

- **Một API tên `map` không mặc nhiên là Functor.** Điều cần đánh giá là chữ ký biến đổi `F<A> -> F<B>` và hai luật **identity** và **composition**.
- **Luật được phát biểu theo ngữ nghĩa giá trị.** Mảng/hàm mới có thể khác tham chiếu với giá trị cũ mà vẫn tương đương; một API có side effect có thể trả đúng giá trị nhưng khác hành vi.
- **Cần biết mình đang ánh xạ gì.** `Result` thường map phía thành công; `Map<K, V>` map giá trị an toàn hơn map khóa nếu việc trùng khóa làm mất dữ liệu.
- **Luật cho phép hợp thành và tối ưu hóa.** Trong môi trường thuần, hai `map` có thể được gộp thành một map với hàm hợp thành; khi có I/O, mutation, lỗi hoặc lazy evaluation, phải phân tích thêm hành vi thực thi.
- **Functor khác Monad và fold.** `map` biến đổi giá trị bên trong ngữ cảnh, `flatMap` nối các phép tính sinh ngữ cảnh, còn `fold` tích lũy kết quả.
- **Hệ kiểu hỗ trợ phát hiện nhiều sai sót nhưng không tự chứng minh luật đại số.** Thiết kế API có hợp đồng rõ, kiểm thử các luật theo mô hình tương đương chính xác và rà soát tác dụng phụ là cách vận dụng Functor hiệu quả trong lập trình thực tế.
