# Nối lựa chọn nhiều kết quả bằng danh sách

Trong **Functional Programming (lập trình hàm)**, một giá trị đôi khi không đại diện cho *một* kết quả chắc chắn mà đại diện cho **nhiều khả năng**. Ví dụ: một sản phẩm có ba màu, hai kích cỡ, một chuyến đi có nhiều chặng tiếp theo, hoặc một trạng thái trò chơi có nhiều nước đi hợp lệ. Khi bước tính tiếp theo phụ thuộc vào từng khả năng hiện có, ta cần một cách nối các bước mà không tự viết nhiều tầng vòng lặp.

**List Monad** giải quyết bài toán ấy bằng một ý tưởng gần gũi: biểu diễn các khả năng bằng danh sách; mỗi bước biến *một* lựa chọn thành *một danh sách lựa chọn mới*; cuối cùng nối các danh sách con thành danh sách kết quả. Trong JavaScript/TypeScript, thao tác này thường hiện ra dưới tên `flatMap`; trong Haskell là `>>=` hoặc `concatMap`.

Bài thuộc chương **Monad** của module `FUNCTIONAL_PROGRAMMING`. Ta sẽ học cách suy luận về kiểu, hàm thuần, dữ liệu bất biến, hàm bậc cao và phép hợp thành; chứng minh ba luật Monad trên danh sách; đồng thời xem xét khác biệt giữa *danh sách khả năng*, *tập hợp*, *giá trị thiếu*, *tác dụng phụ* và *đánh giá lười*.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn giải danh sách như **ngữ cảnh có 0, 1 hoặc nhiều kết quả**.
2. Phân biệt `map`, `flatMap`/`bind`, `filter` và `reduce` trong pipeline nhiều lựa chọn.
3. Dùng `flatMap` để sinh tích Descartes, nối lựa chọn phụ thuộc nhau và loại nhánh không hợp lệ.
4. Đọc và áp dụng các chữ ký `pure: A -> List<A>` và `bind: List<A> -> (A -> List<B>) -> List<B>`.
5. Phát biểu, giải thích và kiểm tra **ba luật Monad**: left identity, right identity và associativity.
6. Nhận ra ảnh hưởng của **thứ tự, phần tử lặp, lỗi, mutation, I/O, tính lười và số lượng nhánh** đến hành vi.
7. Quyết định khi nào danh sách là mô hình phù hợp, khi nào cần `Option`, `Result`, `Set` hoặc cơ chế tìm kiếm có giới hạn.

## 2. Danh sách như một tập các khả năng được liệt kê

Hãy tưởng tượng hàm `nextMoves` trả về mọi nước đi hợp lệ từ một vị trí:

~~~ts
function nextMoves(position: string): readonly string[] {
  if (position === "A") return ["B", "C"];
  if (position === "B") return ["D"];
  if (position === "C") return ["E", "F"];
  return [];
}

const candidates = nextMoves("A"); // ["B", "C"]
~~~

Một danh sách có thể biểu diễn:

| Giá trị | Cách hiểu như nhiều kết quả |
|---|---|
| `[]` | Không có lựa chọn/kết quả |
| `["B"]` | Đúng một lựa chọn |
| `["B", "C"]` | Hai khả năng |
| `["B", "B"]` | Hai nhánh tạo cùng giá trị `"B"`; danh sách **giữ phần tử lặp** |

Đối với **List Monad**, thứ tự và số lần xuất hiện của phần tử là một phần của cấu trúc danh sách. Nó không tự động là `Set`, không loại trùng, cũng không phải phân phối xác suất. Muốn diễn giải danh sách như phân phối xác suất, phải bổ sung trọng số và quy tắc chuẩn hóa; muốn loại trùng, phải áp dụng một thao tác khác với ngữ nghĩa rõ ràng.

Phép tính từ `A` sang `List<B>` có thể hiểu là một **phép tính nhiều kết quả** (*nondeterministic computation*):

\[
f:A\rightarrow\operatorname{List}(B).
\]

Ở đây, *nondeterministic* là mô hình **liệt kê nhiều khả năng**, không nhất thiết là việc hệ thống thực sự chọn ngẫu nhiên hoặc chạy song song.

## 3. Khác biệt cơ bản giữa map và flatMap

Với phép biến đổi trả **một giá trị**, ta dùng `map`:

~~~ts
const numbers = [1, 2, 3];
const doubled = numbers.map(n => n * 2);
// [2, 4, 6]
~~~

Nhưng khi mỗi phần tử tạo **nhiều giá trị**, `map` sẽ giữ cấu trúc danh sách lồng nhau:

~~~ts
const choices = [1, 2, 3];
const expand = (n: number): number[] => [n, -n];

const nested = choices.map(expand);
// [[1, -1], [2, -2], [3, -3]]

const flattened = choices.flatMap(expand);
// [1, -1, 2, -2, 3, -3]
~~~

`flatMap` thực hiện hai ý:

1. **Map:** với từng phần tử `a`, tính danh sách `f(a)`.
2. **Flatten một tầng:** nối các danh sách con **theo thứ tự phần tử ban đầu**.

~~~text
 Danh sách đầu:       [1,          2,          3]
                        |          |          |
         expand         v          v          v
                   [1, -1]     [2, -2]     [3, -3]
                        \          |         /
           concat        \         |        /
                          v        v       v
                    [1, -1, 2, -2, 3, -3]
~~~

Viết bằng hàm thuần trên danh sách dày, hữu hạn:

~~~ts
function flatMapList<A, B>(
  values: readonly A[],
  f: (item: A) => readonly B[]
): B[] {
  const result: B[] = [];

  for (const value of values) {
    for (const option of f(value)) {
      result.push(option);
    }
  }

  return result;
}

const result = flatMapList([1, 2, 3], n => [n, n * 10]);
// [1, 10, 2, 20, 3, 30]
~~~

Hàm trên dùng mutation **cục bộ** để xây kết quả, nhưng không sửa `values` hay danh sách con do `f` trả về. Khi `f` thuần, kết quả chỉ phụ thuộc dữ liệu đầu vào. Trong JavaScript, `Array.prototype.flatMap` còn có các chi tiết đặc thù như truyền `index` và mảng nguồn cho callback, bỏ qua lỗ hổng trong mảng thưa và chỉ làm phẳng một tầng. Những ví dụ List Monad ở đây dùng **danh sách hữu hạn, dày và callback chỉ phụ thuộc giá trị** để tập trung vào luật đại số.

## 4. Nối nhiều lựa chọn: tích Descartes

Giả sử một đơn hàng có hai loại đồ uống, ba kích cỡ và hai cách phục vụ. Mỗi cách chọn đồ uống cần được nối với từng kích cỡ và từng cách phục vụ:

~~~ts
const drinks = ["tea", "coffee"] as const;
const sizes = ["S", "M", "L"] as const;
const services = ["takeaway", "at-table"] as const;

const orders = drinks.flatMap(drink =>
  sizes.flatMap(size =>
    services.map(service => ({ drink, size, service }))
  )
);

console.log(orders.length); // 2 * 3 * 2 = 12
console.log(orders[0]);
// { drink: "tea", size: "S", service: "takeaway" }
console.log(orders[1]);
// { drink: "tea", size: "S", service: "at-table" }
~~~

Ba tầng lựa chọn tạo **tích Descartes**:

\[
D\times S\times V
=\{(d,s,v)\mid d\in D,\;s\in S,\;v\in V\}.
\]

Khi mọi lựa chọn độc lập và hữu hạn, số kết quả là:

\[
|D\times S\times V|=|D|\cdot|S|\cdot|V|=2\cdot3\cdot2=12.
\]

Trong đoạn code, **thứ tự kết quả** là thứ tự vòng lặp lồng nhau: đồ uống đổi chậm nhất, rồi kích cỡ, cuối cùng là cách phục vụ. `flatMap` không tự chuyển công việc thành tính toán song song.

### Vì sao một tầng cuối dùng map?

Ở hai tầng đầu, mỗi `drink` hoặc mỗi cặp `drink–size` còn cần tạo **một danh sách** các khả năng tiếp theo, nên cần `flatMap` để bỏ lớp danh sách thừa. Ở tầng cuối, mỗi `service` tạo **một object đơn hàng**, nên `map` đã đủ.

Nếu cả ba tầng đều dùng `map`, ta sẽ nhận mảng lồng nhiều cấp. Nếu dùng `flatMap` cả ở tầng cuối, callback cuối phải trả một danh sách, chẳng hạn `services.flatMap(service => [{ drink, size, service }])`; biểu thức đó cũng đúng nhưng rườm rà hơn.

## 5. Lựa chọn phụ thuộc nhau: sức mạnh của bind

Tích Descartes hữu ích khi mọi danh sách lựa chọn độc lập. Trong ứng dụng, lựa chọn sau thường **phụ thuộc vào lựa chọn trước**.

Ví dụ: cà phê chỉ bán cỡ M/L, còn trà có S/M/L:

~~~ts
type Drink = "tea" | "coffee";
type Size = "S" | "M" | "L";

const availableDrinks: readonly Drink[] = ["tea", "coffee"];

function sizesFor(drink: Drink): readonly Size[] {
  return drink === "tea"
    ? ["S", "M", "L"]
    : ["M", "L"];
}

const combinations = availableDrinks.flatMap(drink =>
  sizesFor(drink).map(size => ({ drink, size }))
);

// [
//   { drink: "tea", size: "S" },
//   { drink: "tea", size: "M" },
//   { drink: "tea", size: "L" },
//   { drink: "coffee", size: "M" },
//   { drink: "coffee", size: "L" }
// ]
~~~

Chữ ký:

\[
\begin{aligned}
\operatorname{sizesFor}&:\operatorname{Drink}
\rightarrow\operatorname{List}(\operatorname{Size}),\\
\operatorname{bind}&:\operatorname{List}(A)\rightarrow
(A\rightarrow\operatorname{List}(B))
\rightarrow\operatorname{List}(B).
\end{aligned}
\]

Mỗi `drink` có thể tạo số lượng `size` khác nhau. `flatMap` không giả định mỗi nhánh có cùng độ dài.

**Đây là điểm phân biệt lựa chọn phụ thuộc và phép kết hợp mọi cặp độc lập:** callback của `flatMap` nhận **giá trị của nhánh hiện tại** để quyết định danh sách nhánh tiếp theo. Vì thế, ta có thể mô tả logic rẽ nhánh phức tạp mà không mất bối cảnh từ bước trước.

## 6. List Monad gồm pure và bind

Một cách trình bày Monad có hai thao tác chính:

\[
\begin{aligned}
\operatorname{pure}&:A\rightarrow M(A),\\
\operatorname{bind}&:M(A)\rightarrow(A\rightarrow M(B))\rightarrow M(B).
\end{aligned}
\]

Khi chọn `M = List`:

- `pure(a) = [a]`: đặt một giá trị vào **ngữ cảnh đúng một khả năng**.
- `bind(xs, f) = concat(map(f, xs))`: mở rộng từng khả năng rồi nối kết quả.

~~~ts
function pureList<A>(value: A): A[] {
  return [value];
}

function bindList<A, B>(
  values: readonly A[],
  f: (value: A) => readonly B[]
): B[] {
  return values.flatMap(f);
}

const one = pureList(5); // [5]
const many = bindList(one, n => [n, -n]); // [5, -5]
~~~

Trong Haskell:

~~~haskell
pure 5 :: [Int]
-- [5]

[1, 2, 3] >>= \n -> [n, -n]
-- [1, -1, 2, -2, 3, -3]

concatMap (\n -> [n, -n]) [1, 2, 3]
-- [1, -1, 2, -2, 3, -3]
~~~

Ở đây, `>>=` đọc là *bind*. Nó **không phải phép hợp nhất tập hợp**: danh sách vẫn giữ nguyên thứ tự và phần tử lặp. `pureList` cũng khác tạo mảng tùy ý; nếu viết `pure(a) = [a, a]` thì ba luật Monad sẽ không còn đúng.

### Nối bước kế tiếp về mặt khái niệm

~~~mermaid
flowchart LR
  A["Danh sách khả năng: [a1, a2]"] --> B["bind với f"]
  B --> C["f(a1): [b1, b2]"]
  B --> D["f(a2): [b3]"]
  C --> E["Nối danh sách con"]
  D --> E
  E --> F["[b1, b2, b3]"]
~~~

Một phép bind có thể tạo **0, 1 hoặc nhiều** nhánh trên từng phần tử. Đây là cách xem List Monad như cơ chế **lựa chọn không tất định được liệt kê có thứ tự**.

## 7. Ba luật Monad cho danh sách

Để `pureList` và `bindList` thực sự tạo thành một Monad, chúng phải tuân thủ ba luật (xét theo **nội dung danh sách có thứ tự và phần tử lặp**). Các hàm callback trong chứng minh được giả định **thuần và toàn phần**, đầu vào là danh sách hữu hạn thông thường.

### Luật 1 — Left identity (đơn vị trái)

\[
\operatorname{bind}(\operatorname{pure}(a),f)=f(a).
\]

Đặt một giá trị vào danh sách một phần tử rồi bind với `f` phải tương đương gọi `f` trực tiếp:

~~~ts
const f = (n: number): number[] => [n, n + 1];

const left = pureList(4).flatMap(f);
const right = f(4);
// Cả hai: [4, 5]
~~~

Giải thích: `pure(4) = [4]`, còn `flatMap(f)` trên danh sách chỉ có `4` chính là kết quả `f(4)`.

### Luật 2 — Right identity (đơn vị phải)

\[
\operatorname{bind}(xs,\operatorname{pure})=xs.
\]

Với mọi danh sách, bind mỗi phần tử thành danh sách một phần tử rồi nối lại phải giữ nguyên nội dung:

~~~ts
const xs = [2, 2, 5];
const unchanged = xs.flatMap(pureList);
// [2, 2, 5] — giữ cả thứ tự và phần tử lặp.
~~~

Nếu một implementation tự động loại trùng, đảo phần tử hoặc bỏ phần tử `null` khi bind với `pure`, luật này sẽ bị vi phạm dưới ngữ nghĩa danh sách.

### Luật 3 — Associativity (kết hợp)

\[
\operatorname{bind}(\operatorname{bind}(xs,f),g)
=\operatorname{bind}\bigl(xs,\lambda x.\operatorname{bind}(f(x),g)\bigr).
\]

Đổi cách **nhóm** hai bước sinh lựa chọn không được thay đổi danh sách kết quả:

~~~ts
const start = [1, 2];
const expand = (n: number): number[] => [n, n * 10];
const label = (n: number): string[] => ["#" + n, "!" + n];

const groupedLeft = start.flatMap(expand).flatMap(label);
const groupedRight = start.flatMap(n =>
  expand(n).flatMap(label)
);

// Cả hai:
// ["#1", "!1", "#10", "!10", "#2", "!2", "#20", "!20"]
~~~

Với List, phép bind thực hiện **nối các danh sách con**. Phép nối danh sách có tính kết hợp, nên hai cách đặt ngoặc dẫn đến cùng chuỗi phần tử theo cùng thứ tự. Đây là nền tảng để tái cấu trúc chuỗi lựa chọn mà không đổi ý nghĩa logic.

**Không đánh đồng luật kết hợp với giao hoán:** ta có thể thay cách nhóm các bước bind, nhưng không tự ý **hoán đổi thứ tự các nhánh**. Hai lời gọi bind với callback có hiệu ứng cũng không thể mặc định biến đổi theo luật nếu ta quan tâm đến log, I/O hoặc thứ tự lỗi.

## 8. Chứng minh associativity theo thứ tự danh sách con

Giả sử \(xs=[x_1,x_2]\), \(f(x_1)=[a,b]\), \(f(x_2)=[c]\). Khi đó:

\[
\operatorname{bind}(xs,f)=[a,b,c].
\]

Vế trái của associativity tạo:

\[
g(a)\mathbin{+\!\!+}g(b)\mathbin{+\!\!+}g(c),
\]

trong đó \(\mathbin{+\!\!+}\) là phép nối danh sách. Vế phải tính:

\[
\underbrace{(g(a)\mathbin{+\!\!+}g(b))}_{\operatorname{bind}(f(x_1),g)}
\mathbin{+\!\!+}
\underbrace{g(c)}_{\operatorname{bind}(f(x_2),g)}.
\]

Hai biểu thức bằng nhau do **tính kết hợp của phép nối danh sách**. Nếu bất kỳ danh sách con nào rỗng, `[]` đóng vai trò phần tử đơn vị của phép nối và không tạo thêm phần tử kết quả. Nếu xuất hiện phần tử giống nhau, chúng vẫn được liệt kê đầy đủ.

Đây là lý do các **luật đại số** giúp nối phép tính: luật Monad của List bắt nguồn từ cấu trúc có thứ tự của phép nối danh sách, thay vì từ một cái tên phương thức.

## 9. Loại nhánh không hợp lệ bằng [] hoặc guard

Khi một nhánh không đáp ứng điều kiện, ta có thể trả **danh sách rỗng** để loại bỏ nhánh đó:

~~~ts
type Ticket = {
  readonly seat: number;
  readonly section: "A" | "B";
};

const seats: readonly number[] = [1, 2, 3, 4];

function validSection(seat: number): Ticket[] {
  if (seat % 2 === 0) {
    return [{ seat, section: "A" }];
  }
  return []; // Không tạo nhánh cho số ghế lẻ.
}

const tickets = seats.flatMap(validSection);
// [{ seat: 2, section: "A" }, { seat: 4, section: "A" }]
~~~

Mô hình tổng quát:

\[
\operatorname{guard}(p)=
\begin{cases}
[()] & \text{nếu }p\text{ đúng},\\
[] & \text{nếu }p\text{ sai}.
\end{cases}
\]

Trong Haskell, có thể dùng `guard` của `Control.Monad`:

~~~haskell
import Control.Monad (guard)

pairs :: [(Int, Int)]
pairs = do
  x <- [1, 2, 3]
  y <- [1, 2, 3]
  guard (x < y)
  pure (x, y)

-- [(1,2), (1,3), (2,3)]
~~~

Tại bước `guard (x < y)`, nhánh sai tạo `[]` nên **không sinh kết quả tiếp theo**. Nhánh đúng tạo một khả năng đơn vị, cho phép pipeline tiếp tục. Trong TypeScript, có thể viết điều tương đương bằng `flatMap` hoặc dùng `filter` khi chỉ cần giữ/bỏ những giá trị đã tạo.

~~~ts
const pairs = [1, 2, 3].flatMap(x =>
  [1, 2, 3]
    .filter(y => x < y)
    .map(y => [x, y] as const)
);
// [[1, 2], [1, 3], [2, 3]]
~~~

**Lưu ý:** `[]` chỉ nói «nhánh này không có kết quả»; nó **không nói vì sao** nhánh bị loại. Nếu ứng dụng cần ghi rõ lỗi xác thực, mã lỗi hay lý do từ chối, nên dùng `Result`, `Either` hoặc một kiểu có dữ liệu chẩn đoán trước khi quyết định cách gộp.

## 10. Nối các bước phụ thuộc và giữ ngữ cảnh trung gian

Khi nối lựa chọn theo nhiều bước, ta thường cần giữ giá trị đã chọn ở bước trước:

~~~ts
type Route = {
  readonly from: string;
  readonly via: string;
  readonly to: string;
};

const edges: Readonly<Record<string, readonly string[]>> = {
  A: ["B", "C"],
  B: ["D", "E"],
  C: ["E"],
  D: [],
  E: []
};

const neighbors = (node: string): readonly string[] =>
  edges[node] ?? [];

const twoHopRoutes: Route[] = neighbors("A").flatMap(via =>
  neighbors(via).map(to => ({
    from: "A",
    via,
    to
  }))
);

// [
//   { from: "A", via: "B", to: "D" },
//   { from: "A", via: "B", to: "E" },
//   { from: "A", via: "C", to: "E" }
// ]
~~~

Ở bước thứ hai, `via` đã được chọn ở bước đầu nên có thể dùng để tìm danh sách `neighbors(via)`. Khi tạo kết quả cuối, ta đưa `via` vào object để **không mất thông tin về đường đi**. Nếu chỉ trả `to`, hai đường khác nhau cùng đến `E` sẽ tạo hai bản ghi `"E"`; đó là kết quả đúng theo danh sách khả năng nhưng không đủ để dựng đường đi.

### Vì sao bind không tự biết đường đi?

`bind` quản lý việc **nối danh sách nhánh**, không tự lưu toàn bộ lịch sử của nhánh. Muốn kết quả chứa đường đi, ta phải đưa lịch sử vào giá trị:

~~~ts
type Path = readonly string[];

function extend(paths: readonly Path[]): Path[] {
  return paths.flatMap(path => {
    const current = path[path.length - 1];
    if (current === undefined) return [];

    return neighbors(current).map(next => [...path, next]);
  });
}

const firstStep = extend([["A"]]);
// [["A", "B"], ["A", "C"]]

const secondStep = extend(firstStep);
// [["A", "B", "D"], ["A", "B", "E"], ["A", "C", "E"]]
~~~

Nếu đồ thị có chu trình, lặp bước mở rộng vô hạn có thể sinh ngày càng nhiều đường đi. Trong hệ thống thực tế, cần giới hạn độ sâu, giới hạn số nhánh hoặc dùng tập trạng thái đã thăm khi bài toán yêu cầu loại đường lặp. Những quy tắc đó là **chính sách tìm kiếm** bổ sung, không tự có trong List Monad.

## 11. Do notation và list comprehension

Với Haskell, chuỗi các bước lựa chọn có thể được viết theo kiểu `do`:

~~~haskell
options :: [(String, String)]
options = do
  drink <- ["tea", "coffee"]
  size <- if drink == "tea"
          then ["S", "M", "L"]
          else ["M", "L"]
  pure (drink, size)

-- [("tea","S"), ("tea","M"), ("tea","L"),
--  ("coffee","M"), ("coffee","L")]
~~~

Viết tương đương bằng bind tường minh:

~~~haskell
optionsBind :: [(String, String)]
optionsBind =
  ["tea", "coffee"] >>= \drink ->
    (if drink == "tea"
     then ["S", "M", "L"]
     else ["M", "L"]) >>= \size ->
      pure (drink, size)
~~~

Và bằng **list comprehension**:

~~~haskell
optionsComprehension :: [(String, String)]
optionsComprehension =
  [ (drink, size)
  | drink <- ["tea", "coffee"]
  , size <- if drink == "tea"
            then ["S", "M", "L"]
            else ["M", "L"]
  ]
~~~

Ba cách đều tạo danh sách khả năng theo thứ tự duyệt các nhánh. `do` trong trường hợp này **không đồng nghĩa với I/O**: kiểu của `options` là một danh sách thuần, và mỗi phép `<-` chỉ lấy một giá trị từ ngữ cảnh List.

### Ngữ nghĩa ngắn gọn của do trên List

~~~haskell
do
  x <- xs
  y <- f x
  pure (x, y)
~~~

được hiểu theo ngữ nghĩa:

~~~haskell
xs >>= \x ->
  f x >>= \y ->
    pure (x, y)
~~~

Mỗi `x` mở ra các `y` phụ thuộc vào `x`. Tất cả cặp được **liệt kê**, không có một nhánh duy nhất được hệ thống tự lựa chọn.

## 12. Khác nhau giữa List, Option và Result

Các kiểu cùng mô tả một **ngữ cảnh của phép tính**, nhưng ý nghĩa khác nhau:

| Kiểu | Ý nghĩa | Khi nào phù hợp |
|---|---|---|
| `Option<A>` | Không có hoặc có đúng một giá trị `A` | Tra cứu có thể thiếu, parse một giá trị |
| `List<A>` | Không có, có một hoặc nhiều khả năng `A` | Sinh tổ hợp, tìm đường, thử nhiều khả năng |
| `Result<A,E>` | Thành công `A` hoặc lỗi `E` có thông tin | Cần giải thích lỗi hoặc giữ mã lỗi |
| `Set<A>` | Tập các giá trị khác nhau theo quan hệ bằng nhau được chọn | Cần loại trùng, không đặt trọng tâm vào số lần xuất hiện |

Ví dụ, `parseDate` trả `Option<Date>` thường hợp lý nếu chuỗi chỉ được hiểu theo **một** quy tắc cố định và có thể thất bại. Nhưng nếu một chuỗi nhập mơ hồ có thể được diễn giải thành **nhiều ngày hợp lệ**, một hàm trả `Date[]` là mô hình khả năng phù hợp hơn.

**Không dùng `List` để thay `Result` chỉ vì `[]` giúp xử lý thất bại dễ:** danh sách rỗng làm mất thông tin «thất bại ở bước nào và vì sao». Ngoài ra, nếu công việc có tính chất tạo hiệu ứng ra ngoài, cần phân biệt **liệt kê kế hoạch** với **thực thi tất cả kế hoạch**.

## 13. Functor, Applicative và Monad trên danh sách

Danh sách tham gia nhiều cấu trúc liên quan:

| Cấu trúc | Phép toán | Ý nghĩa |
|---|---|---|
| Functor | `map: (A -> B) -> List<A> -> List<B>` | Biến đổi từng khả năng thành một giá trị |
| Applicative | `pure` và `ap: List<(A -> B)> -> List<A> -> List<B>` | Kết hợp nhiều lựa chọn độc lập theo ngữ nghĩa List Applicative |
| Monad | `pure` và `bind: List<A> -> (A -> List<B>) -> List<B>` | Bước sau có thể phụ thuộc vào giá trị ở nhánh trước |

Ví dụ một triển khai `ap` theo **tích Descartes**:

~~~ts
function apList<A, B>(
  functions: readonly ((value: A) => B)[],
  values: readonly A[]
): B[] {
  return functions.flatMap(f => values.map(f));
}

const functions = [
  (n: number) => n + 1,
  (n: number) => n * 10
];

apList(functions, [2, 3]);
// [3, 4, 20, 30]
~~~

Ở đây, mỗi hàm được áp dụng lên mỗi giá trị. Với danh sách hữu hạn và hàm thuần, quy tắc trên tương thích với cách khai triển List Monad đã dùng. Một phép zip giữa hai danh sách theo vị trí là **một chiến lược kết hợp khác**; không được âm thầm đổi giữa tích Descartes và zip khi đang phát biểu các luật của cùng một instance.

Có thể định nghĩa map thông qua Monad:

\[
\operatorname{map}(f,xs)
=\operatorname{bind}(xs,\lambda x.\operatorname{pure}(f(x))).
\]

~~~ts
const fromBind = bindList([1, 2, 3], n =>
  pureList(n * 2)
);
// [2, 4, 6]
~~~

Sự khác nhau nằm ở **kiểu callback**: `map` nhận `A -> B`; `bind` nhận `A -> List<B>`, tức là callback có thể mở thêm hoặc loại bớt nhánh.

## 14. List không đồng nghĩa lựa chọn được chọn một lần

Khi viết:

~~~ts
const possibilities = [1, 2, 3].flatMap(n => [n, n * 10]);
// [1, 10, 2, 20, 3, 30]
~~~

chương trình **tạo mọi kết quả** (trong phiên bản eager của mảng), không «chọn ngẫu nhiên một kết quả». Không nên hiểu List Monad là bộ phát số ngẫu nhiên.

Hai nhánh có cùng giá trị vẫn là **hai nhánh riêng**:

~~~ts
const candidates = [1, 2].flatMap(n => [n % 2, 0]);
// [1, 0, 0, 0] — ba lần xuất hiện số 0.
~~~

Nếu muốn loại trùng:

~~~ts
const unique = [...new Set(candidates)];
// [1, 0]
~~~

thì đó là bước thay đổi ngữ nghĩa đầu ra, **không phải điều mà `bind` của List tự thực hiện**. Nếu bài toán đếm số đường đi, số lần sinh của mỗi giá trị có thể là thông tin quan trọng, nên loại trùng quá sớm sẽ làm sai kết quả.

## 15. Bùng nổ tổ hợp và chiến lược kiểm soát

Nếu mỗi bước tạo trung bình \(b\) nhánh và có \(d\) bước độc lập, số tổ hợp có thể tăng theo:

\[
N=b^d.
\]

Chẳng hạn, mỗi bước có 3 khả năng:

| Số bước \(d\) | \(3^d\) kết quả |
|---:|---:|
| 4 | 81 |
| 8 | 6.561 |
| 10 | 59.049 |
| 15 | 14.348.907 |

Mỗi `flatMap` trên mảng JavaScript tạo mảng mới theo kiểu **eager**. Nếu cần giữ hàng triệu tổ hợp, chi phí bộ nhớ và cấp phát có thể rất lớn. Thời gian tối thiểu cũng tỉ lệ với số kết quả thực sự sinh ra.

Các cách kiểm soát gồm:

1. **Loại nhánh sớm:** trả `[]` ngay khi điều kiện không hợp lệ, trước khi mở rộng thêm.
2. **Giới hạn độ sâu hoặc tổng số nhánh:** đặc biệt trong tìm kiếm trạng thái và đồ thị.
3. **Lọc ràng buộc trước khi tạo tích Descartes lớn:** tránh sinh nhiều tổ hợp rồi mới loại.
4. **Duyệt lười:** dùng generator/iterator để tạo kết quả theo nhu cầu mà không giữ toàn bộ mảng.
5. **Gom nhóm hoặc ghi nhận từng phần:** nếu mục tiêu là đếm/tổng hợp, đôi khi có thể tính trực tiếp mà không sinh mọi tổ hợp.

### Một generator thay cho mảng kết quả eager

~~~ts
function* flatMapLazy<A, B>(
  source: Iterable<A>,
  f: (value: A) => Iterable<B>
): Generator<B> {
  for (const item of source) {
    yield* f(item);
  }
}

const lazy = flatMapLazy([1, 2, 3], n => [n, n * 10]);

console.log(lazy.next().value); // 1
console.log(lazy.next().value); // 10
// Chưa cần xây sẵn [1,10,2,20,3,30].
~~~

`flatMapLazy` giữ mô hình «mở nhánh rồi nối» nhưng hoãn việc tạo phần tử tiếp theo đến khi có yêu cầu. Tuy vậy, tính lười **không làm biến mất tổng số nhánh tiềm năng**. Nếu người gọi yêu cầu tất cả kết quả, công việc vẫn có thể lớn. Khi nguồn là iterator một lần hoặc giữ tài nguyên, cần quy định rõ việc dừng sớm và đóng iterator.

### Công bằng khi duyệt các nguồn vô hạn

List Monad thường liệt kê theo kiểu **duyệt hết nhánh đầu rồi mới chuyển sang nhánh sau**. Với nguồn vô hạn, nhánh đầu có thể chiếm mãi thời gian, khiến các nhánh sau không bao giờ được thăm:

~~~haskell
-- Với danh sách vô hạn ở mỗi nhánh:
take 5 $ [1, 2] >>= \n -> [n, n + 1 ..]
-- [1, 2, 3, 4, 5]; chưa bao giờ tới nhánh n = 2.
~~~

Ở ví dụ này, tính lười cho phép lấy năm giá trị đầu mà không tạo cả danh sách vô hạn, nhưng thứ tự duyệt của bind **không công bằng** giữa các nhánh. Nếu yêu cầu bao quát nhiều nhánh vô hạn, cần chiến lược *interleaving*, duyệt theo độ sâu tăng dần hoặc cấu trúc tìm kiếm khác; không mặc định List Monad đáp ứng tính công bằng.

## 16. Tác dụng phụ và thay đổi thứ tự thực thi

Ba luật Monad được phát biểu trên **ngữ nghĩa thuần** của danh sách lựa chọn. Trong JavaScript, callback của `flatMap` có thể ghi log, sửa biến ngoài, đọc thời gian, ném lỗi hoặc gọi mạng. Khi ấy, hai biểu thức cho cùng danh sách kết quả **chưa chắc tương đương về tác dụng phụ**.

~~~ts
const events: string[] = [];

const f = (n: number): number[] => {
  events.push("f(" + n + ")");
  return [n, n + 10];
};

const g = (n: number): number[] => {
  events.push("g(" + n + ")");
  return [n * 2];
};

const a = [1, 2].flatMap(f).flatMap(g);
// events:
// f(1), f(2), g(1), g(11), g(2), g(12)

events.length = 0;
const b = [1, 2].flatMap(n => f(n).flatMap(g));
// events:
// f(1), g(1), g(11), f(2), g(2), g(12)

// a và b cùng có nội dung [2, 22, 4, 24].
// Nhưng lịch sử sự kiện khác nhau.
~~~

Trong biểu thức thứ nhất, toàn bộ `f` chạy trước lượt `g`. Trong biểu thức thứ hai, mỗi nhánh được mở rồi xử lý `g` ngay. **Associativity đúng với danh sách kết quả** nhưng không bảo toàn thứ tự log của callback có hiệu ứng.

Vì vậy:

- Nếu muốn áp dụng luật để **tái cấu trúc pipeline**, hãy giữ callback thuần, toàn phần và không làm thay đổi dữ liệu dùng chung.
- Nếu cần I/O, nên **tính danh sách lệnh như dữ liệu** rồi thực hiện ở ranh giới riêng, có chính sách lỗi, giới hạn tải và retry.
- Nếu phép tính thực sự cần chuỗi hiệu ứng, hãy dùng một mô hình hiệu ứng thích hợp (`IO`, `Task`, `Result` kết hợp với lớp điều phối, v.v.) thay vì xem `Array.flatMap` là cơ chế quản lý I/O.

### Mutation và aliasing

~~~ts
const shared: number[] = [];

function badChoices(n: number): number[] {
  shared.push(n);
  return shared; // Trả cùng một mảng mutable cho mọi nhánh.
}

const firstRun = [1, 2].flatMap(badChoices);
// firstRun có thể là [1, 1, 2] theo diễn tiến mutation.

const secondRun = [3].flatMap(badChoices);
// Bị ảnh hưởng bởi shared đã chứa [1, 2] từ lần trước.
~~~

Callback trên phụ thuộc vào **trạng thái ngoài** và thay đổi nó. Kết quả không còn chỉ phụ thuộc vào các đối số; những luật đại số không thể được áp dụng theo nghĩa hàm thuần. Nếu cần tích lũy trạng thái, hãy đưa trạng thái đó vào dữ liệu trả về hoặc quản lý nó trong phạm vi sở hữu cục bộ. Với dữ liệu bất biến, mỗi nhánh nên mang giá trị độc lập hoặc chia sẻ dữ liệu không thể bị sửa một cách an toàn.

## 17. Một ví dụ ứng dụng: xây cấu hình hợp lệ

Giả sử cần tạo các cấu hình triển khai thử nghiệm theo vùng, loại cơ sở dữ liệu và số bản sao. Mỗi vùng hỗ trợ một số cơ sở dữ liệu; cấu hình có một số ràng buộc về bản sao:

~~~ts
type Region = "north" | "south";
type Database = "postgres" | "sqlite";
type Replicas = 1 | 2 | 3;

type Deployment = {
  readonly region: Region;
  readonly database: Database;
  readonly replicas: Replicas;
};

const regions: readonly Region[] = ["north", "south"];

function databasesFor(region: Region): readonly Database[] {
  return region === "north"
    ? ["postgres", "sqlite"]
    : ["postgres"];
}

function replicasFor(db: Database): readonly Replicas[] {
  return db === "sqlite" ? [1] : [1, 2, 3];
}

function isAllowed(config: Deployment): boolean {
  return !(
    config.region === "south" &&
    config.replicas === 3
  );
}

const deployments = regions.flatMap(region =>
  databasesFor(region).flatMap(database =>
    replicasFor(database).flatMap(replicas => {
      const config = { region, database, replicas };
      return isAllowed(config) ? [config] : [];
    })
  )
);

// Kết quả theo thứ tự:
// north/postgres/1, north/postgres/2, north/postgres/3,
// north/sqlite/1, south/postgres/1, south/postgres/2.
console.log(deployments.length); // 6
~~~

Điểm đáng chú ý của ví dụ:

- `databasesFor(region)` và `replicasFor(database)` là những bước **phụ thuộc vào giá trị của nhánh trước**.
- `isAllowed` là hàm thuần: cùng cấu hình luôn cho cùng kết quả, không đọc/ghi trạng thái ngoài.
- Trả `[config]` giữ lại một nhánh; trả `[]` loại bỏ nhánh không hợp lệ.
- Các object cấu hình mới được tạo theo từng nhánh; các thuộc tính nguyên thủy không có tham chiếu mutable lồng nhau.
- Kết quả dùng cho **khám phá cấu hình**; nếu cần triển khai thật, phải tách bước thực thi có tác dụng phụ khỏi bước liệt kê.

Một cách giảm bùng nổ tổ hợp là đưa ràng buộc vào `replicasFor` hoặc bước sớm nhất có đủ thông tin để quyết định. Nếu hệ thống có hàng nghìn vùng, loại cấu hình và biến thể, cân nhắc generator để chỉ duyệt số cấu hình cần thiết.

## 18. Kiểm thử luật trên danh sách hữu hạn

Ta cần so sánh **nội dung theo thứ tự**, không so sánh tham chiếu của hai mảng mới tạo. Ví dụ với danh sách số và chuỗi đơn giản:

~~~ts
function sameArray<A>(
  left: readonly A[],
  right: readonly A[]
): boolean {
  return left.length === right.length &&
    left.every((value, index) => Object.is(value, right[index]));
}

const inputs = [
  [],
  [1],
  [1, 2],
  [2, 2, 3]
] as const;

const f = (n: number): number[] => [n, -n];
const g = (n: number): string[] => ["v" + n, "w" + n];

// Left identity.
for (const n of [0, 1, 3]) {
  console.assert(
    sameArray(pureList(n).flatMap(f), f(n))
  );
}

// Right identity và associativity.
for (const xs of inputs) {
  console.assert(
    sameArray(xs.flatMap(pureList), xs)
  );

  const left = xs.flatMap(f).flatMap(g);
  const right = xs.flatMap(n => f(n).flatMap(g));
  console.assert(sameArray(left, right));
}
~~~

Các phép thử này là **minh họa**; chúng không chứng minh luật cho mọi kiểu và mọi hàm. *Property-based testing* có thể sinh nhiều danh sách và hàm thuần khác nhau để tìm phản ví dụ. Với dữ liệu object, phải định nghĩa phép so sánh theo cấu trúc và giá trị thích hợp. Với callback có tác dụng phụ, cần kiểm thêm log, biến ngoài và ngoại lệ nếu đó là phần hợp đồng hành vi.

### Những trường hợp biên cần có

| Trường hợp | Kỳ vọng của List Monad |
|---|---|
| Danh sách đầu vào rỗng `[]` | Bind trả `[]`, không gọi callback |
| Callback luôn trả `[]` | Toàn bộ nhánh bị loại |
| Callback trả `[x]` | Mỗi nhánh giữ đúng một kết quả |
| Callback trả nhiều phần tử | Liệt kê theo thứ tự của từng danh sách con |
| Danh sách có phần tử lặp | Giữ nguyên số lần xuất hiện nếu callback không tự lọc |
| Callback thuần nhưng trả mảng mới mỗi lần | Luật xét theo nội dung, không yêu cầu cùng tham chiếu |
| Callback có I/O hoặc dùng state ngoài | Không suy ra tương đương về hiệu ứng từ luật trên danh sách |
| Nguồn vô hạn/lazy | Cần xem dừng sớm, tính công bằng và khả năng kết thúc |

## 19. Những hiểu lầm thường gặp

| Nhận định dễ nhầm | Cách hiểu đúng |
|---|---|
| «`flatMap` giống `map` nhưng nhanh hơn» | Nó nối các danh sách kết quả, thay đổi hình dạng dữ liệu và ý nghĩa callback |
| «List Monad tự chọn ngẫu nhiên một kết quả» | Nó mô tả/liệt kê các khả năng; chọn ngẫu nhiên là một thao tác khác |
| «List phải loại kết quả trùng» | Danh sách giữ cả thứ tự và phần tử lặp |
| «Trả `[]` là lỗi có đầy đủ lý do» | `[]` chỉ biểu diễn không có kết quả, không lưu nguyên nhân |
| «Bind luôn có một kết quả trên mỗi phần tử» | Callback có thể trả 0, 1 hoặc nhiều kết quả |
| «Ba luật Monad cho phép đảo thứ tự nhánh» | Luật associativity đổi cách nhóm, không cấp quyền giao hoán |
| «Có callback tên `flatMap` là chắc chắn Monad» | Phải có `pure`, chữ ký phù hợp và ba luật trên mô hình tương đương đã chọn |
| «Dùng `flatMap` với API mạng tự có quản lý retry» | Array flatMap không đảm bảo retry, hủy I/O hay tính đúng một lần |
| «Tính lười làm xử lý tổ hợp luôn rẻ» | Nó tiết kiệm cấp phát khi chỉ dùng một phần kết quả; tổng số nhánh tiềm năng vẫn có thể rất lớn |

## 20. Bài tập vận dụng

**Bài 1 — Map hay flatMap?** Cho `xs = [2, 3]` và `expand(n) = [n, n + 10]`. Dự đoán kết quả của `xs.map(expand)` và `xs.flatMap(expand)`.

**Bài 2 — Tích Descartes.** Có `colors = ["red", "blue"]`, `sizes = ["S", "M", "L"]`. Viết biểu thức `flatMap` tạo danh sách các object `{ color, size }`. Có bao nhiêu kết quả?

**Bài 3 — Loại nhánh.** Cho `[1, 2, 3, 4]`. Hãy dùng `flatMap` để giữ số chẵn và biến mỗi số chẵn `n` thành `[n, n * 10]`.

**Bài 4 — Ba luật.** Với `pure(a) = [a]` và `f(n) = [n, -n]`, hãy tính `pure(3).flatMap(f)`. Với `xs = [2, 2]`, tính `xs.flatMap(pure)`. Hai phép tương ứng minh họa luật nào?

**Bài 5 — Hai cách nhóm.** Cho `xs = [1, 2]`, `f(n) = [n, n + 1]`, `g(n) = ["#" + n]`. Viết hai vế associativity và kiểm tra kết quả theo thứ tự.

**Bài 6 — Mô hình hóa.** Khi tra cứu một khóa không có dữ liệu, khi cần trả nhiều kết quả tìm kiếm, khi cần báo «không có quyền truy cập», và khi cần loại bản ghi trùng, nên ưu tiên kiểu nào trong `Option`, `List`, `Result`, `Set`?

**Bài 7 — Bùng nổ tổ hợp.** Nếu có 5 bước, mỗi bước tạo 4 lựa chọn độc lập, số kết quả tối đa là bao nhiêu? Nếu chỉ cần 20 kết quả đầu, bạn sẽ điều chỉnh cách duyệt thế nào?

**Bài 8 — Tác dụng phụ.** Vì sao `xs.flatMap(f).flatMap(g)` và `xs.flatMap(x => f(x).flatMap(g))` có thể ghi log theo thứ tự khác nhau dù kết quả bằng nhau? Điều kiện nào giúp tái cấu trúc an toàn?

**Bài 9 — Đồ thị.** Từ `A` đến `B` và `C`; từ `B` đến `D`, từ `C` đến `D`. Sau hai bước, kết quả `["D", "D"]` có sai không? Nếu muốn phân biệt hai đường đi, nên giữ kiểu giá trị nào?

### Gợi ý đáp án

1. `map`: `[[2, 12], [3, 13]]`; `flatMap`: `[2, 12, 3, 13]`.
2. `colors.flatMap(color => sizes.map(size => ({ color, size })))`; có \(2\times3=6\) kết quả.
3. `[1,2,3,4].flatMap(n => n % 2 === 0 ? [n, n * 10] : [])` cho `[2, 20, 4, 40]`.
4. `pure(3).flatMap(f)` cho `[3, -3]`, minh họa **left identity**. `[2, 2].flatMap(pure)` cho `[2, 2]`, minh họa **right identity**.
5. Hai vế cùng trả `["#1", "#2", "#2", "#3"]` theo thứ tự. Một vế mở toàn bộ `f` trước rồi `g`, vế kia mở từng nhánh và tiếp tục với `g`.
6. Thiếu hoặc có một: `Option`; nhiều kết quả: `List`; lỗi cần lý do: `Result`; tập các giá trị không trùng theo tiêu chí bằng nhau: `Set`.
7. \(4^5=1024\) tổ hợp. Nếu chỉ cần 20 đầu, cân nhắc generator/lazy traversal và dừng sau 20 phần tử; không tạo sẵn toàn bộ mảng bằng `flatMap` eager.
8. Vế trái chạy toàn bộ `f` rồi chạy `g`; vế phải xử lý `f` và `g` theo từng nhánh. Luật áp dụng theo giá trị khi các hàm thuần, toàn phần và mô hình tương đương chỉ xét kết quả danh sách.
9. Không sai: có **hai đường đi khác nhau** dẫn đến cùng `D`. Muốn phân biệt, mang theo đường đi, ví dụ `[["A","B","D"], ["A","C","D"]]`.

## 21. Checklist thiết kế một pipeline nhiều lựa chọn

1. **Ngữ cảnh:** Đây thực sự là 0–n kết quả, hay là một kết quả có thể thiếu/lỗi?
2. **Chữ ký:** Bước tiếp theo có kiểu `A -> B` (dùng `map`) hay `A -> List<B>` (dùng `flatMap`)?
3. **Giữ thông tin:** Cần mang theo lựa chọn ở các bước trước trong object/tuple/path không?
4. **Thứ tự và phần tử lặp:** Chúng có ý nghĩa nghiệp vụ không? Có được phép loại trùng không?
5. **Luật:** `pure`, bind và phép so sánh đã chọn có thỏa left identity, right identity, associativity không?
6. **Tính thuần:** Callback có sửa trạng thái bên ngoài, ghi log, tạo I/O hoặc ném lỗi khiến hai biểu thức cùng giá trị khác hành vi không?
7. **Hiệu năng:** Có bao nhiêu nhánh tối đa? Có thể loại nhánh sớm hoặc duyệt lười không?
8. **Tính kết thúc:** Nguồn có vô hạn hoặc vòng lặp đồ thị không? Cần giới hạn độ sâu và cơ chế dừng nào?
9. **Kiểm thử:** Đã kiểm danh sách rỗng, phần tử lặp, callback trả rỗng, trường hợp nhiều kết quả và thứ tự duyệt chưa?

**List Monad** biến việc «một giá trị có nhiều kết quả tiếp theo» thành một mô hình hợp thành nhất quán: `pure` đưa giá trị vào một danh sách một phần tử, `bind` mở rộng từng khả năng rồi nối các kết quả, và ba luật Monad bảo đảm cách nhóm chuỗi phép tính không làm thay đổi danh sách kết quả theo ngữ nghĩa thuần. Mô hình này đặc biệt hữu ích cho sinh tổ hợp, diễn giải nhiều phương án, tìm kiếm và loại nhánh hợp lệ. Khi chuyển sang phần mềm thực tế, hãy giữ rõ **thứ tự, phần tử lặp, quyền sở hữu dữ liệu, giới hạn tìm kiếm và tác dụng phụ** để lợi ích của lập trình hàm đi cùng khả năng dự đoán hành vi.
