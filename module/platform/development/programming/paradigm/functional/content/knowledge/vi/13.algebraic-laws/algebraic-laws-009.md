# Quy luật như cơ sở tái cấu trúc và xử lý song song

Trong **Functional Programming**, một đoạn mã có thể được thay bằng đoạn mã khác khi ta chứng minh được rằng hai đoạn biểu diễn **cùng một phép tính** trong những điều kiện đã xác định. Cơ sở của lập luận này là các **quy luật đại số** (*algebraic laws*): những đẳng thức mô tả cách các phép toán kết hợp, cách giá trị đơn vị hoạt động và cách các phép biến đổi có thể được hợp thành.

Những quy luật này không chỉ có ý nghĩa toán học. Chúng trả lời các câu hỏi thiết kế rất thực tế:

- Có thể chia một tập dữ liệu lớn thành nhiều phần, tổng hợp từng phần rồi ghép kết quả hay không?
- Có thể nhóm lại các phép tính, đổi thứ tự các bước trong pipeline hoặc gộp hai lần `map` thành một lần hay không?
- Khi nào có thể chạy các phần tính toán đồng thời mà vẫn nhận kết quả đúng?
- Vì sao một phép tối ưu đúng với số nguyên lại có thể sai với số thực dấu phẩy động?
- Tại sao callback ghi log, đọc đồng hồ hoặc sửa biến chung làm hỏng những phép biến đổi tưởng như hiển nhiên?

Bài học thuộc phần **Đại số và quy luật** của module **FUNCTIONAL_PROGRAMMING**. Trọng tâm là dùng tính thuần, dữ liệu bất biến, hàm bậc cao, `fold` và các quy luật liên quan đến Functor/Monad để **suy luận trước khi tái cấu trúc hoặc xử lý song song**. Các ví dụ sử dụng TypeScript; khi bàn về số tiền, ta ưu tiên `bigint` để minh họa phép cộng nguyên chính xác.

## 1. Quy luật đại số là hợp đồng về hành vi

Một quy luật có dạng:

\[
\text{biểu thức}_1 \equiv \text{biểu thức}_2
\]

Dấu `≡` ở đây mang ý nghĩa **tương đương theo điều mà chương trình được phép quan sát**. Trong một mô hình hàm thuần với đầu vào xác định, thường ta chỉ cần xem **giá trị kết quả**. Nhưng trong chương trình thực tế, điều có thể quan sát còn gồm lỗi, trạng thái được thay đổi, thứ tự ghi log, số lần gọi API và việc tính toán có kết thúc hay không.

Ví dụ với phép cộng số nguyên toán học:

\[
(a+b)+c = a+(b+c)
\]

Ta có thể **đổi cách nhóm** mà không đổi tổng. Ngược lại:

\[
(a-b)-c \ne a-(b-c)
\]

với nhiều giá trị `a`, `b`, `c`. Vì vậy, không thể đổi cách nhóm phép trừ tùy ý.

Trong thiết kế phần mềm, một quy luật có ba thành phần:

1. **Tập giá trị**: số nguyên, chuỗi, danh sách, đối tượng thống kê hoặc một kiểu dữ liệu khác.
2. **Phép toán**: `+`, nối chuỗi, gộp thống kê, hợp thành hàm, `map`, `flatMap`.
3. **Điều kiện áp dụng**: đầu vào hợp lệ, hàm thuần, kiểu số không bị tràn, không có phụ thuộc ẩn, và yêu cầu về thứ tự kết quả được xác định.

Một đoạn mã “có vẻ đúng theo đại số” chưa chắc được phép tái cấu trúc nếu điều kiện áp dụng không đúng. **Quy luật là chứng cứ cho phép biến đổi, không phải giấy phép bỏ qua tác dụng phụ hoặc đặc điểm runtime.**

## 2. Ba tính chất thường bị nhầm: kết hợp, đơn vị và giao hoán

Xét một phép toán hai ngôi:

\[
\oplus : M \times M \rightarrow M
\]

Trong đó `M` là tập giá trị đầu vào/đầu ra; phép toán phải **đóng** trên tập này, nghĩa là gộp hai giá trị thuộc `M` luôn thu được giá trị thuộc `M`.

### 2.1. Tính kết hợp (*associativity*)

Phép toán có tính kết hợp nếu:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Ý nghĩa: **được đổi dấu ngoặc**, tức đổi cách nhóm phép tính. Ví dụ:

~~~ts
const a = 10n;
const b = 20n;
const c = 30n;

console.assert((a + b) + c === a + (b + c));
console.assert(("a" + "b") + "c" === "a" + ("b" + "c"));
~~~

Chuỗi cũng có tính kết hợp với phép nối: `("a" + "b") + "c"` và `"a" + ("b" + "c")` đều tạo `"abc"`. Tuy nhiên, đây chỉ là **cách nhóm**; thứ tự các phần tử vẫn là `a`, `b`, `c`.

### 2.2. Phần tử đơn vị (*identity element*)

Một giá trị `e` là đơn vị hai phía của `⊕` nếu:

\[
e \oplus a = a = a \oplus e
\]

Ví dụ:

- Số nguyên với phép cộng: `e = 0`.
- Số nguyên với phép nhân: `e = 1`.
- Chuỗi với phép nối: `e = ""`.
- Danh sách với phép nối: `e = []`.
- Boolean với `AND`: `e = true`; với `OR`: `e = false`.

Đơn vị đặc biệt quan trọng khi dữ liệu đầu vào **rỗng** hoặc một phần xử lý song song **không có phần tử nào**.

### 2.3. Tính giao hoán (*commutativity*)

Phép toán có tính giao hoán nếu:

\[
a \oplus b = b \oplus a
\]

Ý nghĩa: **được đổi vị trí hai toán hạng**. Phép cộng `bigint` có tính giao hoán; phép nối chuỗi không có:

~~~ts
console.assert(5n + 8n === 8n + 5n);
console.assert("Hà" + "m" !== "m" + "Hà");
~~~

Đây là điểm phân biệt mấu chốt: **chia thành các nhóm để tính toán song song thường cần tính kết hợp; ghép các nhóm theo thứ tự bất kỳ còn cần tính giao hoán** (hoặc một cơ chế phục hồi thứ tự gốc).

| Phép toán trên tập giá trị phù hợp | Kết hợp? | Đơn vị | Giao hoán? |
| --- | --- | --- | --- |
| Cộng `bigint` | Có | `0n` | Có |
| Nhân `bigint` | Có | `1n` | Có |
| Nối chuỗi | Có | `""` | Không |
| Nối danh sách | Có | `[]` | Không |
| `AND` trên boolean | Có | `true` | Có |
| `OR` trên boolean | Có | `false` | Có |
| Phép trừ thông thường | Không | Không có đơn vị hai phía | Không |

Bảng thể hiện các quy luật **trên miền giá trị được nêu**, chứ không nói mọi biểu diễn tính toán đều có các tính chất này. Chẳng hạn, `number` của JavaScript dùng số thực IEEE 754 và phải xét sai số; sẽ được phân tích ở phần sau.

## 3. Semigroup và Monoid: cấu trúc đủ để gộp kết quả

Hai khái niệm thường gặp:

- **Semigroup**: một tập `M` với phép toán đóng `⊕` có tính **kết hợp**.
- **Monoid**: một semigroup có thêm **phần tử đơn vị** `e`.

Ở đây, `⊕` không nhất thiết là phép cộng số. Có thể là hợp nhất tập, nối danh sách, gộp thống kê hoặc hợp thành các phép biến đổi.

Ta mô tả một monoid bằng giao diện:

~~~ts
type Monoid<M> = Readonly<{
  empty: M;
  combine: (left: M, right: M) => M;
}>;

const bigintAddition: Monoid<bigint> = {
  empty: 0n,
  combine: (left, right) => left + right,
};

const stringConcat: Monoid<string> = {
  empty: "",
  combine: (left, right) => left + right,
};
~~~

Đây chỉ là **chữ ký chương trình**; TypeScript không tự chứng minh `combine` kết hợp hoặc `empty` là đơn vị. Một đối tượng có đúng kiểu `Monoid<M>` vẫn có thể vi phạm quy luật nếu callback thực hiện phép trừ, sửa trạng thái ngoài hoặc chọn sai giá trị `empty`.

Ví dụ gấp một mảng bằng một monoid:

~~~ts
function foldMonoid<M>(
  values: readonly M[],
  monoid: Monoid<M>
): M {
  return values.reduce(
    (acc, value) => monoid.combine(acc, value),
    monoid.empty
  );
}

console.assert(
  foldMonoid([2n, 3n, 5n], bigintAddition) === 10n
);
console.assert(
  foldMonoid(["H", "à", "m"], stringConcat) === "Hàm"
);
console.assert(foldMonoid([], bigintAddition) === 0n);
~~~

**Tại sao monoid hữu ích?** Vì nó cung cấp đúng hai thứ cần để tổng hợp dữ liệu rời rạc:

1. **Cách gộp hai kết quả** (`combine`).
2. **Kết quả khi không có dữ liệu** (`empty`).

Với các phép kết hợp đúng luật, ta có thể tính từng phần rồi ghép lại. Dữ liệu nguồn có thể là mảng, cây, luồng sự kiện hoặc các lô nằm trên nhiều máy.

## 4. Từ phép gấp tuần tự sang phép gấp theo khối

Giả sử ta có danh sách tiền hàng đã hợp lệ, mỗi phần tử là số xu không âm:

~~~ts
const amounts: readonly bigint[] = [
  125n, 240n, 315n, 620n,
];

const sumBigints = (values: readonly bigint[]): bigint =>
  values.reduce((total, value) => total + value, 0n);

console.assert(sumBigints(amounts) === 1300n);
~~~

Ta có thể chia mảng thành hai phần:

~~~ts
const left = amounts.slice(0, 2);  // [125n, 240n]
const right = amounts.slice(2);    // [315n, 620n]

const leftTotal = sumBigints(left);   // 365n
const rightTotal = sumBigints(right); // 935n

console.assert(leftTotal + rightTotal === 1300n);
~~~

Nhờ tính kết hợp và đơn vị của phép cộng `bigint`:

\[
\operatorname{sum}(xs \mathbin{+\!\!+} ys)
= \operatorname{sum}(xs) + \operatorname{sum}(ys)
\]

Trong đó `xs ++ ys` ký hiệu **nối hai danh sách**, còn dấu `+` bên phải là phép cộng tổng. Đây là một dạng **đồng cấu** (*homomorphism*): phép tổng hợp bảo toàn cấu trúc ghép của dữ liệu nguồn.

Tổng quát hơn, với phép nối danh sách `++` và monoid kết quả `(M, \oplus, e)`:

\[
\begin{aligned}
h([]) &= e\\
h(xs \mathbin{+\!\!+} ys) &= h(xs)\oplus h(ys)
\end{aligned}
\]

Nếu hai luật này đúng, ta có thể gấp từng khối độc lập rồi gộp các kết quả khối. **Khi một khối rỗng, kết quả của nó là `e`, nên không làm đổi tổng cuối.**

### Chia khối một cách tổng quát

~~~ts
function chunkArray<A>(
  items: readonly A[],
  size: number
): readonly (readonly A[])[] {
  if (!Number.isSafeInteger(size) || size <= 0) {
    throw new RangeError("Kích thước khối phải là số nguyên dương");
  }

  const chunks: A[][] = [];
  for (let i = 0; i < items.length; i += size) {
    chunks.push(items.slice(i, i + size));
  }
  return chunks;
}

const chunks = chunkArray(amounts, 2);
const partials = chunks.map(sumBigints);
const combined = sumBigints(partials);

console.assert(combined === sumBigints(amounts));
console.assert(combined === 1300n);
~~~

Ví dụ mới **chia việc tính** theo khối; nó chưa chạy song song. Muốn chạy đồng thời hoặc phân tán, cần một cơ chế lập lịch thực thi khác. Điều quan trọng là ta đã biết **vì sao phép chia khối hợp lệ**, thay vì chỉ hy vọng tổng cuối vẫn đúng.

### Đổi cách nhóm khác với đổi thứ tự

Nối chuỗi cũng là monoid. Ta có thể gộp theo khối nếu **giữ thứ tự khối**:

~~~ts
const pieces = ["A", "B", "C", "D"];

const sequential = pieces.join("");
const orderedChunks = ["A" + "B", "C" + "D"];

console.assert(orderedChunks.join("") === sequential); // "ABCD"
console.assert(orderedChunks.reverse().join("") !== sequential);
~~~

Ở ví dụ này, phép `reverse` sửa mảng `orderedChunks` cục bộ để minh họa sự thay đổi thứ tự. Trong phần logic thuần thực tế, nên tránh dựa vào thay đổi được chia sẻ; có thể dùng `[...orderedChunks].reverse()` để tạo một bản sao. Phép nối chuỗi **kết hợp nhưng không giao hoán**, nên không thể ghép các khối theo thứ tự hoàn tất tùy ý.

## 5. `foldMap`: đổi mỗi phần tử thành một giá trị có thể gộp

Thực tế, phần tử đầu vào và kết quả tổng hợp thường **khác kiểu nhau**. Một đơn hàng chứa mã đơn, trạng thái và tiền; thứ cần gộp lại chỉ là số tiền của đơn đã thanh toán.

Hàm `foldMap` tách hai bước:

1. `map` mỗi phần tử kiểu `A` thành một kết quả tạm kiểu `M`.
2. `combine` những kết quả tạm bằng một monoid.

~~~ts
function foldMap<A, M>(
  items: readonly A[],
  toSummary: (item: A) => M,
  monoid: Monoid<M>
): M {
  return items.reduce(
    (acc, item) => monoid.combine(acc, toSummary(item)),
    monoid.empty
  );
}

type Order = Readonly<{
  id: string;
  paid: boolean;
  amountCents: bigint;
}>;

const orders: readonly Order[] = [
  { id: "A", paid: true, amountCents: 125n },
  { id: "B", paid: false, amountCents: 500n },
  { id: "C", paid: true, amountCents: 315n },
];

const paidTotal = foldMap(
  orders,
  (order) => order.paid ? order.amountCents : 0n,
  bigintAddition
);

console.assert(paidTotal === 440n);
~~~

Kết quả của đơn chưa thanh toán là **đơn vị `0n`** nên nó không đóng góp vào tổng. Đây là ví dụ điển hình của tư duy biến đổi dữ liệu: chọn ý nghĩa cần tổng hợp, rồi sử dụng phép kết hợp đúng luật.

Trong code thực tế, cần đảm bảo `amountCents` đã được kiểm tra hợp lệ và cách xử lý hoàn tiền/phí phát sinh đúng quy tắc nghiệp vụ. Phép gấp chỉ gộp theo những quy tắc được cung cấp; nó không tự hiểu khái niệm “doanh thu”.

### Cùng một cấu trúc gộp được nhiều loại thống kê

Ta có thể tính **tổng** và **số lượng** trong một lượt duyệt:

~~~ts
type Stats = Readonly<{
  sumCents: bigint;
  count: bigint;
}>;

const statsMonoid: Monoid<Stats> = {
  empty: { sumCents: 0n, count: 0n },
  combine: (a, b) => ({
    sumCents: a.sumCents + b.sumCents,
    count: a.count + b.count,
  }),
};

const allStats = foldMap(
  orders,
  (order): Stats => order.paid
    ? { sumCents: order.amountCents, count: 1n }
    : statsMonoid.empty,
  statsMonoid
);

console.assert(allStats.sumCents === 440n);
console.assert(allStats.count === 2n);
~~~

`Stats` tạo thành một **monoid tích**: hai trường dùng phép cộng `bigint`, vì vậy quy tắc gộp toàn bộ đối tượng cũng có tính kết hợp và đơn vị.

Vì sao không lấy **trung bình của từng khối rồi trung bình các trung bình**? Bởi các khối có thể có kích thước khác nhau:

~~~text
Khối A: [10, 20]       → trung bình 15, có 2 phần tử
Khối B: [100]          → trung bình 100, có 1 phần tử

Trung bình của hai trung bình: (15 + 100) / 2 = 57.5  (sai)
Trung bình toàn bộ: (10 + 20 + 100) / 3 = 43⅓
~~~

Để tính trung bình đúng khi chia khối, phải **gộp cặp `(tổng, số lượng)` trước rồi mới chia ở cuối**. Nếu cần biểu diễn chính xác phân số tiền, có thể giữ tử số `sumCents` và mẫu số `count` dưới dạng `bigint`; chỉ chuyển sang số thực hoặc định dạng tiền tệ theo quy tắc làm tròn tại ranh giới hiển thị.

Đây là một bài học tổng quát: muốn gộp kết quả phân tán, hãy tìm **trạng thái trung gian có luật kết hợp**; kết quả cuối cùng không nhất thiết tự có cách gộp đúng.

## 6. Xử lý đồng thời hay song song dựa trên quy luật

Sau khi có `foldMap` và monoid, ta có thể mô tả phép tổng hợp theo ba giai đoạn:

~~~mermaid
flowchart LR
    A["Dữ liệu nguồn"] --> B["Chia các khối"]
    B --> C1["Tổng hợp khối 1"]
    B --> C2["Tổng hợp khối 2"]
    B --> C3["Tổng hợp khối 3"]
    C1 --> D["Gộp các kết quả"]
    C2 --> D
    C3 --> D
    D --> E["Kết quả cuối"]
~~~

Một biểu diễn điều phối bất đồng bộ có thể viết như sau:

~~~ts
async function aggregateChunks<A, M>(
  chunks: readonly (readonly A[])[],
  calculateChunk: (chunk: readonly A[]) => Promise<M>,
  monoid: Monoid<M>
): Promise<M> {
  const partials = await Promise.all(
    chunks.map((chunk) => calculateChunk(chunk))
  );
  return foldMonoid(partials, monoid);
}

// Minh họa các tác vụ có thể chạy đồng thời:
const result = await aggregateChunks(
  chunkArray(amounts, 2),
  async (chunk) => sumBigints(chunk),
  bigintAddition
);

console.assert(result === 1300n);
~~~

`Promise.all` khởi chờ các Promise được trả về từ `calculateChunk`; những lời gọi tính khối có thể **chồng lấn về thời gian** nếu chúng thực hiện I/O hoặc gửi công việc cho worker. Tuy nhiên, ví dụ `async (chunk) => sumBigints(chunk)` vẫn tính tổng đồng bộ trên luồng JavaScript đang gọi; **chỉ thêm `async`/`Promise.all` không khiến phép cộng CPU chạy song song trên nhiều lõi**. Muốn xử lý CPU song song thật, cần worker threads, Web Workers, tiến trình hoặc một hệ thống tính toán phân tán.

Về ngữ nghĩa, phép chia và gộp vẫn cần đúng những điều kiện sau:

- **Không mất và không nhân đôi phần tử** khi chia khối.
- `calculateChunk` thực hiện cùng một phép tổng hợp đã thỏa luật, với dữ liệu ổn định.
- `combine` có tính kết hợp và `empty` là đơn vị.
- Nếu phép gộp không giao hoán, **kết quả các khối phải được gộp theo đúng thứ tự mong muốn**.
- Tác dụng phụ, lỗi, hủy tác vụ và chạy lại phải có chính sách rõ ràng ngoài lớp tính toán thuần.

`Promise.all` cung cấp mảng `partials` theo **thứ tự Promise đầu vào**, kể cả khi các tác vụ hoàn tất theo thứ tự khác. Vì vậy, gộp từ trái sang phải vẫn có thể giữ thứ tự khối. Nếu ta cập nhật một accumulator chung ngay khi mỗi tác vụ hoàn tất, thứ tự gộp có thể phụ thuộc scheduler và gây kết quả sai với phép nối chuỗi hay nối danh sách.

### Có nhất thiết phép gộp phải giao hoán?

**Không**, nếu hệ thống giữ đúng thứ tự logic của dữ liệu. Với phép nối chuỗi, các khối `["AB", "CD"]` có thể được tính độc lập rồi gộp thành `"ABCD"`. Với một hệ thống chỉ trả kết quả tổng hợp theo **thứ tự hoàn tất ngẫu nhiên**, cần một trong hai cách:

1. Dùng phép kết hợp giao hoán khi bài toán cho phép.
2. Gắn vị trí/định danh thứ tự cho các phần rồi sắp đúng thứ tự trước khi kết hợp.

Trong cả hai trường hợp, **tính kết hợp** mới cho phép ta tự do thay đổi dấu ngoặc hoặc dùng cây gộp cân bằng. **Tính giao hoán** mới cho phép đổi thứ tự toán hạng.

### Chi phí của chia khối

Chia quá nhiều khối nhỏ có thể làm tăng chi phí cấp phát, truyền dữ liệu, khởi chạy worker và hợp nhất kết quả. Một số bài toán chỉ có lợi khi dữ liệu đủ lớn hoặc phép biến đổi từng phần tử đủ nặng. Quy luật đại số **bảo đảm ý nghĩa của phép biến đổi**, không tự bảo đảm tăng tốc; cần đo lường thực tế để chọn kích thước khối và số worker.

## 7. Luật Functor: cơ sở để gộp các bước `map`

Một **Functor** cung cấp phép `map` biến đổi giá trị nằm trong một ngữ cảnh mà giữ hình dạng ngữ cảnh. Hai quy luật quen thuộc:

**Luật đồng nhất:**

\[
\operatorname{map}(\operatorname{id}, fa) \equiv fa
\]

**Luật hợp thành:**

\[
\operatorname{map}(g,\operatorname{map}(f,fa))
\equiv \operatorname{map}(g\circ f,fa)
\]

Với mảng JavaScript thông thường, ta có thể hình dung:

~~~ts
const xs = [1, 2, 3];
const f = (n: number): number => n + 2;
const g = (n: number): number => n * 5;

const twoMaps = xs.map(f).map(g);
const oneMap = xs.map((n) => g(f(n)));

console.assert(
  JSON.stringify(twoMaps) === JSON.stringify(oneMap)
);
console.assert(
  JSON.stringify(xs.map((n) => n)) === JSON.stringify(xs)
);
~~~

Luật hợp thành cho phép thay **hai lần duyệt và hai mảng trung gian** bằng một bước `map` trên giá trị được tạo từ `g(f(x))`. Với mảng thông thường, các kết quả phần tử giống nhau khi `f` và `g` là những hàm thuần, xác định và có giá trị cho mọi phần tử đang xét.

**Điều kiện quan trọng:** các định luật Functor là định luật **về giá trị của cấu trúc**, không phải `===` về identity của hai mảng được cấp phát. JavaScript còn có mảng thưa, getter, Proxy, callback ném lỗi và đối tượng bị thay đổi trong lúc duyệt; không nên áp dụng một phép tối ưu này như luật vô điều kiện cho mọi đối tượng mảng.

### Một phản ví dụ khi callback có tác dụng phụ

~~~ts
const eventsSeparate: string[] = [];
const a = [1, 2].map((n) => {
  eventsSeparate.push("f" + n);
  return n + 1;
}).map((n) => {
  eventsSeparate.push("g" + n);
  return n * 2;
});

const eventsFused: string[] = [];
const b = [1, 2].map((n) => {
  eventsFused.push("f" + n);
  const intermediate = n + 1;
  eventsFused.push("g" + intermediate);
  return intermediate * 2;
});

console.assert(JSON.stringify(a) === JSON.stringify(b));
console.assert(eventsSeparate.join(",") === "f1,f2,g2,g3");
console.assert(eventsFused.join(",") === "f1,g2,f2,g3");
~~~

Hai kết quả đều là `[4, 6]`, nhưng **thứ tự quan sát được qua log khác nhau**. Nếu các callback truy cập trạng thái chung hoặc có ngoại lệ, khác biệt có thể ảnh hưởng trực tiếp tới kết quả hoặc quy trình nghiệp vụ.

Ngoài ra, với hai hàm có thể ném lỗi, phép gộp còn có thể làm đổi **thời điểm và thứ tự lỗi** dù không có ghi log. Vì vậy, khi lập luận về tương đương quan sát được, thường cần hàm **thuần, toàn phần** (*total*) trong miền dữ liệu đang xử lý.

## 8. Quy luật lọc và hợp thành: điều kiện đúng đến từ đâu?

Với các predicate thuần `p` và `q` trên một mảng thông thường, ta có:

\[
\operatorname{filter}(q,\operatorname{filter}(p,xs))
\equiv \operatorname{filter}(\lambda x.\,p(x)\land q(x),xs)
\]

Đoạn TypeScript minh họa:

~~~ts
const values = [1, 2, 3, 4, 5, 6];
const isEven = (n: number): boolean => n % 2 === 0;
const aboveTwo = (n: number): boolean => n > 2;

const separate = values.filter(isEven).filter(aboveTwo);
const fused = values.filter((n) => isEven(n) && aboveTwo(n));

console.assert(separate.join(",") === "4,6");
console.assert(fused.join(",") === "4,6");
~~~

Luật này có thể giảm số lần duyệt và tạo mảng trung gian. Nhưng `filter(isEven).filter(aboveTwo)` gọi `isEven` cho **toàn bộ phần tử** trước khi bắt đầu `aboveTwo`; bản gộp xen kẽ hai callback theo từng phần tử đủ điều kiện. Nếu predicate ghi log, đọc trạng thái ngoài hoặc ném lỗi, hai cách có thể không tương đương.

Không phải mọi cặp `map`/`filter` đều được đổi chỗ. Ví dụ:

~~~ts
const original = [1, 2, 3];

const output = original
  .map((n) => n * 2)
  .filter((n) => n > 2); // [4, 6]
~~~

Muốn lọc trước khi nhân đôi, phải **biến đổi cả điều kiện** từ `2n > 2` thành `n > 1` trên miền đầu vào phù hợp. Thay `filter(n => n > 2)` trực tiếp lên `original` rồi mới nhân đôi sẽ cho kết quả khác. Quy luật cần chứng minh **quan hệ giữa hai pipeline**, chứ không dựa vào tên hàm.

## 9. Các luật Monad và vì sao chúng giúp tái cấu trúc chuỗi bước

Trong các kiểu dữ liệu có ngữ cảnh như `Option` hoặc `Result`, một bước xử lý có thể trả **giá trị trong ngữ cảnh** thay vì giá trị trần. `flatMap` (còn gọi `bind`) kết nối các bước đó, ví dụ một bước trả `Result<B>` khi nhận `A`.

Ba luật cơ bản thường được dùng để suy luận:

**Đơn vị trái**

\[
\operatorname{flatMap}(\operatorname{of}(a),f) \equiv f(a)
\]

**Đơn vị phải**

\[
\operatorname{flatMap}(m,\operatorname{of}) \equiv m
\]

**Tính kết hợp**

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\equiv
\operatorname{flatMap}(m,\lambda x.\operatorname{flatMap}(f(x),g))
\]

Trong các biểu thức trên, `of` đưa giá trị vào ngữ cảnh, còn `f` và `g` là những hàm trả về **cùng loại ngữ cảnh**. Luật kết hợp nói rằng ta có thể **đổi cách nhóm các bước phụ thuộc nhau** mà giữ nguyên ý nghĩa của chương trình trong mô hình đang xét.

Ví dụ `Result` theo kiểu phân biệt nhánh:

~~~ts
type Result<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: string }>;

const ofResult = <A>(value: A): Result<A> =>
  ({ ok: true, value });

function flatMapResult<A, B>(
  result: Result<A>,
  next: (value: A) => Result<B>
): Result<B> {
  return result.ok ? next(result.value) : result;
}

const parsePositive = (value: number): Result<number> =>
  Number.isSafeInteger(value) && value > 0
    ? ofResult(value)
    : { ok: false, error: "Cần số nguyên dương" };

const double = (value: number): Result<number> =>
  ofResult(value * 2);

const left = flatMapResult(
  flatMapResult(ofResult(3), parsePositive),
  double
);

const right = flatMapResult(
  ofResult(3),
  (value) => flatMapResult(parsePositive(value), double)
);

console.assert(JSON.stringify(left) === JSON.stringify(right));
~~~

Trong ví dụ, mỗi bước thuần trả về `Result`, và lỗi được truyền tiếp mà không chạy các bước sau. Thay đổi dấu ngoặc của chuỗi `flatMap` không làm đổi kết quả. Khi một thư viện cung cấp `map`/`flatMap` nhưng **vi phạm các luật**, người dùng mất khả năng tái cấu trúc có thể dự đoán được.

Các luật Monad không đồng nghĩa “mọi callback đều được phép chạy song song”. `flatMap` thường mô tả **sự phụ thuộc** của bước tiếp theo vào giá trị bước trước, nên không thể tự ý đảo hoặc chạy đồng thời những bước phụ thuộc nhau. Muốn xử lý những tác vụ **độc lập** theo cách song song, cần một giao diện và quy luật phù hợp với việc kết hợp các tác vụ độc lập, cùng chính sách rõ cho hiệu ứng và lỗi.

## 10. Hợp thành hàm là một monoid, nhưng thứ tự vẫn quan trọng

Cho các hàm thuần từ `A` về `A`:

\[
f:A\to A,\qquad g:A\to A,\qquad h:A\to A
\]

Phép **hợp thành** có tính kết hợp:

\[
(f\circ g)\circ h = f\circ(g\circ h)
\]

Hàm đồng nhất `id(x)=x` là đơn vị:

\[
f\circ id = id\circ f = f
\]

Ví dụ:

~~~ts
type Endo<A> = (value: A) => A;

function compose<A>(f: Endo<A>, g: Endo<A>): Endo<A> {
  return (value) => f(g(value));
}

const identity = <A>(value: A): A => value;
const plusTwo: Endo<number> = (n) => n + 2;
const timesThree: Endo<number> = (n) => n * 3;
const minusOne: Endo<number> = (n) => n - 1;

const leftGroup = compose(compose(plusTwo, timesThree), minusOne);
const rightGroup = compose(plusTwo, compose(timesThree, minusOne));

console.assert(leftGroup(5) === rightGroup(5));
console.assert(compose(identity, plusTwo)(5) === plusTwo(5));
console.assert(compose(plusTwo, identity)(5) === plusTwo(5));

// Đổi thứ tự lại là chuyện khác:
console.assert(compose(plusTwo, timesThree)(5) === 17);
console.assert(compose(timesThree, plusTwo)(5) === 21);
~~~

Hợp thành hàm **không giao hoán nói chung**. Luật kết hợp giúp ta nhóm pipeline lại thành các hàm nhỏ mà vẫn giữ thứ tự thực thi; nó **không** cho phép tự do đổi vị trí các bước nghiệp vụ.

Với các hàm thuần và kết thúc bình thường, đây là một công cụ mạnh để tổ chức module. Với hàm I/O hoặc callback đọc trạng thái ngoài, tính kết hợp của việc tạo các closure vẫn chưa đủ để chứng minh rằng mọi hình thức đổi lịch chạy hay tối ưu hiệu ứng đều hợp lệ.

## 11. Những trường hợp phá vỡ một phép tái cấu trúc “đúng theo toán”

### 11.1. Số thực dấu phẩy động không có tính kết hợp tuyệt đối

JavaScript sử dụng số thực nhị phân IEEE 754 cho kiểu `number`. Với số có độ lớn rất khác nhau, phép làm tròn có thể làm kết quả thay đổi theo cách nhóm:

~~~ts
const a = 1e16;
const b = -1e16;
const c = 1;

const groupedLeft = (a + b) + c;
const groupedRight = a + (b + c);

console.assert(groupedLeft === 1);
console.assert(groupedRight === 0);
console.assert(groupedLeft !== groupedRight);
~~~

Trong số thực toán học, hai nhóm bằng nhau. Trong số thực máy, `b+c` làm mất đóng góp `1` vì sai số biểu diễn ở cỡ `1e16`. Vì thế, **tổng song song `number[]` có thể thay đổi chữ số cuối so với tổng tuần tự** khi thay đổi cây gộp.

Các hướng xử lý tùy bài toán: dùng `bigint` cho số nguyên, dùng thập phân có quy tắc rõ khi cần tiền tệ, sử dụng thuật toán cộng bù sai số hoặc đặt một tiêu chuẩn so sánh **xấp xỉ** nếu nghiệp vụ cho phép. Dù giảm sai số, không nên tuyên bố phép cộng float trở thành kết hợp tuyệt đối.

### 11.2. Phép trừ và chia không có tính kết hợp

~~~ts
console.assert((20 - 7) - 3 === 10);
console.assert(20 - (7 - 3) === 16);

console.assert((24 / 4) / 2 === 3);
console.assert(24 / (4 / 2) === 12);
~~~

Gộp các nhóm bằng phép trừ hoặc chia có thể sai từ nền tảng. Với các bài toán đó, đôi khi vẫn tìm được **trạng thái tổng hợp khác** có tính kết hợp: ví dụ tổng và số lượng để tính trung bình, hoặc cặp tham số để hợp thành một phép biến đổi tuyến tính. Cần thiết kế phép gộp phù hợp thay vì áp luật lên phép toán gốc.

### 11.3. Callback phụ thuộc thời gian, ngẫu nhiên hoặc trạng thái dùng chung

~~~ts
let nextId = 0;

const createId = (): number => {
  nextId += 1;
  return nextId;
};

const ids = [1, 2, 3].map(() => createId());
// Kết quả phụ thuộc số lần và thứ tự callback được gọi.
~~~

Nếu các phần tử được xử lý trên nhiều worker, thứ tự cấp ID dựa vào một bộ đếm chung có thể thay đổi hoặc tạo tranh chấp. Thay vì giả định `map` là thuần, hãy tách cấp phát định danh khỏi phép biến đổi dữ liệu hoặc sử dụng chiến lược tạo ID đáp ứng yêu cầu phân tán.

### 11.4. Ghép kết quả theo thứ tự hoàn thành

~~~ts
const labels = ["khối-1", "khối-2", "khối-3"];

// Đúng nếu cần giữ thứ tự nguồn:
const expected = labels.join("|");

// Sai nếu thứ tự này chỉ là thứ tự worker hoàn thành:
const finishedOrder = ["khối-3", "khối-1", "khối-2"];

console.assert(expected !== finishedOrder.join("|"));
~~~

Nếu chỉ cần gộp tập không có thứ tự, có thể chọn phép hợp tập; còn nếu đang tạo một văn bản, lịch sử sự kiện hoặc chuỗi yêu cầu theo thứ tự, cần giữ thứ tự logic của từng khối.

### 11.5. Ngoại lệ, lazy evaluation và dừng sớm

Thay `xs.map(f).map(g)` bằng `xs.map(x => g(f(x)))` có thể thay đổi **phần tử tại đó lỗi xảy ra đầu tiên**, bởi mã trước chạy mọi `f` rồi mới chạy `g`; mã sau chạy `f` và `g` cho từng phần tử. Nếu một bước ném lỗi, không phải mọi đầu ra đều được tính.

Tương tự, chuyển một chuỗi xử lý eager sang iterator lazy có thể khiến callback chỉ chạy khi dữ liệu được tiêu thụ, hoặc không chạy nếu dừng sớm. Với mã thuần, đây có thể là tối ưu. Với callback ghi giao dịch, gửi thông báo hay đóng tài nguyên, đây là **thay đổi hành vi** cần được thiết kế riêng.

## 12. Kiểm tra quy luật bằng các thuộc tính thay vì chỉ vài ví dụ

Quy luật đại số thường phát biểu cho **mọi giá trị hợp lệ**. Kiểm thử vài trường hợp cố định chỉ tìm được một số phản ví dụ, chưa thể chứng minh quy luật. Tuy vậy, các kiểm thử thuộc tính (*property-based testing*) rất hữu ích để phát hiện triển khai `combine` sai.

### 12.1. Ba phép kiểm tra cơ bản cho một monoid

~~~ts
function assertMonoidLaws<M>(
  monoid: Monoid<M>,
  samples: readonly M[],
  equal: (a: M, b: M) => boolean
): void {
  for (const a of samples) {
    console.assert(equal(monoid.combine(monoid.empty, a), a));
    console.assert(equal(monoid.combine(a, monoid.empty), a));

    for (const b of samples) {
      for (const c of samples) {
        const left = monoid.combine(monoid.combine(a, b), c);
        const right = monoid.combine(a, monoid.combine(b, c));
        console.assert(equal(left, right));
      }
    }
  }
}

assertMonoidLaws(
  bigintAddition,
  [0n, 1n, -3n, 100000000000n],
  (a, b) => a === b
);

assertMonoidLaws(
  stringConcat,
  ["", "A", "bc"],
  (a, b) => a === b
);
~~~

Đoạn kiểm thử này dùng tập mẫu nhỏ và kết quả so sánh của `equal`. Trong hệ thống thực tế, nên chọn giá trị biên, mảng rỗng, số lớn, dữ liệu có Unicode và các giá trị bất thường nếu miền dữ liệu cho phép.

### 12.2. Kiểm tra luật gộp theo phân hoạch

Đối với một hàm tổng hợp `h` và phép kết hợp `combine` có đơn vị `empty`, ta có thể kiểm tra:

~~~ts
const source = [10n, 20n, 30n, 40n];

for (let cut = 0; cut <= source.length; cut += 1) {
  const first = source.slice(0, cut);
  const second = source.slice(cut);

  const whole = sumBigints(source);
  const byParts = sumBigints(first) + sumBigints(second);

  console.assert(whole === byParts);
}
~~~

Trường hợp `cut=0` hoặc `cut=source.length` rất quan trọng vì có một khối rỗng. Những phép tổng hợp có giá trị khởi tạo sai thường thất bại ở đây.

Một thư viện kiểm thử thuộc tính có thể sinh nhiều mảng và nhiều vị trí cắt tự động, nhưng người viết vẫn phải xác định **miền dữ liệu hợp lệ** và **loại tương đương cần kiểm tra**. Ví dụ, không thể dùng so sánh `===` tuyệt đối để tuyên bố phép cộng float có tính kết hợp.

### 12.3. Một phản ví dụ phải khiến ta xem lại hợp đồng

Nếu tìm được ba giá trị `a,b,c` làm `combine(combine(a,b),c)` khác `combine(a,combine(b,c))`, không nên “vá” bằng cách bỏ trường hợp kiểm thử đó. Hãy xét:

- Phép toán có thực sự kết hợp trên **miền đầu vào** hay không?
- Kiểu dữ liệu được chọn có tạo sai số, tràn hoặc giá trị đặc biệt không?
- `combine` có sửa tham số hoặc phụ thuộc trạng thái ngoài không?
- Có cần loại bỏ dữ liệu không hợp lệ, hay chọn biểu diễn kết quả khác?

Kiểm thử quy luật là phương tiện tìm lỗi thiết kế trong khả năng tổng hợp của hệ thống, không chỉ kiểm tra cú pháp hàm.

## 13. Quy trình ra quyết định trước khi tái cấu trúc hoặc song song hóa

Khi chuẩn bị thay một phép tính tuần tự bằng một pipeline gộp, làm theo trình tự:

1. **Mô tả chính xác kết quả**: kết quả là tổng, trung bình, danh sách có thứ tự, báo cáo theo nhóm hay tập giá trị không có thứ tự?
2. **Xác định dữ liệu nguồn và trạng thái gộp**: phần nào của dữ liệu có thể tính độc lập? Có cần giữ cả tổng và số lượng, chỉ số vị trí hay phiên bản chính sách không?
3. **Nêu quy luật**: phép kết hợp có đóng, kết hợp và đơn vị không? Có giao hoán không? Nếu không, kết quả phải được ghép theo thứ tự nào?
4. **Kiểm tra tính thuần**: callback có đọc/ghi I/O, bộ đếm, ngẫu nhiên, đồng hồ, hoặc sửa đối tượng được chia sẻ không?
5. **Xét lỗi và tính kết thúc**: các phép biến đổi có thể ném lỗi, bỏ qua bước hoặc chỉ chạy một phần khi lazy không? Có thể chạy lại một khối an toàn không?
6. **Kiểm chứng bằng thuộc tính và ví dụ biên**: khối rỗng, một phần tử, nhiều phân hoạch, nhóm cân bằng/lệch, số lớn hoặc dữ liệu bất thường.
7. **Đo hiệu năng**: chỉ áp dụng worker, chunking hoặc fusion khi lợi ích thực tế bù được chi phí tạo khối, cấp phát, truyền dữ liệu và phối hợp.

Như vậy, quyết định song song hóa có hai lớp: **tính đúng đắn theo luật** và **hiệu quả vận hành**. Một phép biến đổi có thể đúng nhưng chậm hơn vì chi phí thực thi; cũng có thể nhanh hơn trong benchmark nhưng sai vì bỏ mất thứ tự hoặc hiệu ứng.

## 14. Bài tập thực hành

### Bài 1 — Phân biệt tính kết hợp và giao hoán

Xét các phép toán sau: cộng `bigint`, nối chuỗi, nối mảng, trừ số nguyên và `AND` trên boolean. Hãy chỉ rõ phép nào kết hợp, phép nào có đơn vị, phép nào giao hoán. Với từng phép không giao hoán, tự tạo một phản ví dụ cho việc đổi thứ tự.

### Bài 2 — Gộp doanh thu và số đơn theo khối

Từ dữ liệu `orders` ở mục 5, dùng `statsMonoid` để tính tổng tiền và số đơn thanh toán. Chia danh sách thành các khối kích thước `1`, `2` và `10`. Với mọi cách chia, kết quả phải có `sumCents = 440n` và `count = 2n`. Giải thích vì sao một khối rỗng không làm thay đổi kết quả.

### Bài 3 — Sai lầm khi gộp trung bình

Cho dữ liệu `[10, 20, 100]`. Tách thành `[10, 20]` và `[100]`. Hãy so sánh trung bình hai khối cộng rồi chia đôi với kết quả tính theo `(tổng, số lượng)`. Viết một `Monoid<Stats>` phù hợp và chỉ ra quy luật khiến kết quả đúng bất kể cách chia khối.

### Bài 4 — Tái cấu trúc `map` và `filter`

Với các hàm thuần `f(n)=n+1` và `g(n)=n*3`, viết lại `xs.map(f).map(g)` thành một `map` và kiểm tra cả mảng rỗng. Sau đó thêm callback ghi log và giải thích khác biệt về thứ tự gọi giữa hai cách. Tương tự, kiểm tra việc gộp hai lần `filter` bằng `&&`.

### Bài 5 — Một monoid “giả”

~~~ts
const broken: Monoid<number> = {
  empty: 0,
  combine: (a, b) => a - b,
};
~~~

Dùng `assertMonoidLaws` để tìm phản ví dụ. Hãy xác định riêng **luật đơn vị trái**, **đơn vị phải** và **luật kết hợp** có được thỏa mãn không. Đề xuất một phép kết hợp khác nếu mục tiêu nghiệp vụ thực chất là tính tổng.

### Bài 6 — Giữ thứ tự khi gộp kết quả đồng thời

Giả sử ba worker tạo các chuỗi `"AB"`, `"CD"` và `"EF"`, nhưng hoàn tất theo thứ tự `3,1,2`. Hãy mô tả cách gộp để luôn thu được `"ABCDEF"`. Giải thích vì sao **tính kết hợp** của nối chuỗi chưa đủ nếu ta chỉ nối theo thời điểm hoàn tất.

### Bài 7 — Float và yêu cầu chính xác

Dùng `a=1e16`, `b=-1e16` và `c=1` để chứng minh hai cách nhóm phép cộng `number` cho kết quả khác. Nếu hệ thống lưu tiền, hãy đề xuất cách biểu diễn và quy tắc làm tròn phù hợp để tính tổng và thống kê phân tán một cách có thể giải thích.

## Ghi nhớ

**Quy luật đại số là cơ sở để thay đổi cấu trúc của phép tính mà vẫn giữ ý nghĩa.** Tính **kết hợp** cho phép đổi cách nhóm; **phần tử đơn vị** cho phép xử lý dữ liệu rỗng; **tính giao hoán** cho phép đổi thứ tự toán hạng. Semigroup và Monoid gói những quy tắc ấy thành hợp đồng tổng hợp; `foldMap` và tính chất đồng cấu chỉ ra khi nào có thể chia dữ liệu thành các khối, xử lý độc lập và gộp kết quả.

Các luật Functor hỗ trợ hợp nhất phép `map`, các luật Monad hỗ trợ thay đổi cách nhóm những bước phụ thuộc theo ngữ cảnh, còn luật hợp thành hàm giúp tổ chức pipeline rõ ràng. Tuy nhiên, **sai số số thực, ngoại lệ, đánh giá lười, thứ tự hiệu ứng và trạng thái dùng chung** có thể khiến một phép tối ưu không giữ tương đương quan sát được. Trước khi tái cấu trúc hoặc song song hóa, hãy chỉ rõ miền dữ liệu, luật kết hợp, thứ tự cần bảo vệ và ranh giới tác dụng phụ; sau đó kiểm tra tính đúng đắn và đo hiệu quả bằng dữ liệu thực tế.
