# Miền xác định, miền giá trị và ý nghĩa của chữ ký hàm

Trong **Functional Programming (lập trình hàm)**, hàm là đơn vị cơ bản để mô tả phép biến đổi dữ liệu và kết hợp các phép biến đổi thành chương trình. Muốn đọc, thiết kế hoặc hợp thành hàm một cách chính xác, trước hết cần trả lời ba câu hỏi: **Hàm nhận những đầu vào nào? Hàm có thể trả về những gì? Chữ ký hàm cam kết điều gì?** Những câu hỏi này dẫn đến miền xác định, tập đích, tập giá trị thực tế và kiểu của hàm.

Bài học tập trung vào mô hình toán học của hàm và cách chuyển mô hình ấy thành giao diện chương trình. Những khái niệm như hàm thuần (pure function), dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, tính toán lười (lazy evaluation) và các kiểu biểu diễn tác dụng phụ sẽ được dùng để làm rõ vì sao chữ ký hàm quan trọng trong thiết kế phần mềm.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt **miền xác định** (domain), **tập đích** (codomain) và **tập giá trị thực tế** (image/range) của một hàm.
2. Đọc ký hiệu \(f: A \rightarrow B\), giải thích các thành phần của chữ ký hàm và nhận ra những điều chữ ký chưa nói hết.
3. Phân biệt hàm **toàn phần** (total) với hàm **bộ phận** (partial), biết cách biến trường hợp thiếu giá trị hoặc thất bại thành dữ liệu có kiểu.
4. Kiểm tra điều kiện kiểu khi hợp thành hàm, đọc chữ ký của hàm bậc cao và hàm tổng quát (generic).
5. Xác định ranh giới giữa hợp đồng kiểu, quy tắc nghiệp vụ, tác dụng phụ và hành vi khi chạy chương trình.

## 2. Một hàm được mô tả bằng những tập hợp nào?

Về mặt toán học, ký hiệu

\[
f: A \rightarrow B,\qquad x \mapsto f(x)
\]

được hiểu như sau:

- **\(A\) — miền xác định (domain):** tập tất cả đầu vào mà hàm được định nghĩa.
- **\(B\) — tập đích (codomain):** tập mà kết quả của hàm được tuyên bố thuộc về.
- **\(f(A)=\{f(x)\mid x\in A\}\) — tập giá trị thực tế (image):** những kết quả hàm thực sự tạo được khi cho mọi đầu vào hợp lệ chạy qua hàm.

Theo định nghĩa hàm toàn phần trong toán học, **mỗi** \(x\in A\) phải có **đúng một** giá trị \(f(x)\in B\). Có thể nhiều đầu vào cùng cho một đầu ra; yêu cầu «đúng một» không có nghĩa các kết quả phải khác nhau.

~~~text
         Miền xác định A               Tập đích B
               a₁  ─────────────────►  b₁   ┐
               a₂  ─────────────────►  b₂   ├─ f(A) ⊆ B
               a₃  ─────────────────►  b₂   ┘
                                           b₃ (không đạt tới)
~~~

Trong sơ đồ, mỗi phần tử của \(A\) có một mũi tên đến \(B\). Hai phần tử khác nhau của \(A\) có thể cùng ánh xạ đến \(b_2\); còn \(b_3\) nằm trong tập đích nhưng không nhất thiết thuộc tập giá trị thực tế.

### Ví dụ quan trọng: \(f(x)=x^2\)

Đặt \(f:\mathbb{R}\rightarrow\mathbb{R}\) với \(f(x)=x^2\):

- Miền xác định: \(\mathbb{R}\) — mọi số thực.
- Tập đích: \(\mathbb{R}\) — theo cách khai báo hàm.
- Tập giá trị thực tế: \([0,+\infty)\) — không có số âm nào là bình phương của một số thực.

Vì vậy, **\(f(A)\subseteq B\)** và trong ví dụ này là tập con thực sự, không bằng \(B\). Nếu thay khai báo bằng \(f:\mathbb{R}\rightarrow[0,+\infty)\) nhưng giữ nguyên công thức \(x^2\), đầu ra tính toán không đổi; thứ thay đổi là **tập đích được cam kết**. Theo tập đích mới, \(f\) là hàm toàn ánh (surjective); theo tập đích \(\mathbb{R}\), nó không toàn ánh.

> **Lưu ý thuật ngữ:** Trong tài liệu tiếng Việt, «miền giá trị» đôi khi chỉ *tập đích*, đôi khi chỉ *tập các giá trị thực sự đạt được*. Từ *range* trong tiếng Anh cũng có thể được sử dụng theo hai cách. Khi cần chính xác, hãy ghi rõ **codomain (tập đích)** hay **image (tập giá trị thực tế)**, đặc biệt khi học tính toàn ánh hoặc thiết kế kiểu trả về.

### Một số ví dụ đối chiếu

| Hàm | Miền xác định | Tập đích đã chọn | Tập giá trị thực tế |
|---|---|---|---|
| \(f(x)=x^2\) | \(\mathbb{R}\) | \(\mathbb{R}\) | \([0,+\infty)\) |
| \(g(x)=1/x\) | \(\mathbb{R}\setminus\{0\}\) | \(\mathbb{R}\) | \(\mathbb{R}\setminus\{0\}\) |
| \(h(x)=\sqrt{x}\) | \([0,+\infty)\) | \([0,+\infty)\) | \([0,+\infty)\) |
| \(\operatorname{isEven}(n)\) | \(\mathbb{Z}\) | \(\{\text{false},\text{true}\}\) | \(\{\text{false},\text{true}\}\) |

Các tập trong cột «tập đích» là **lựa chọn khi khai báo hàm**, không phải tập duy nhất buộc phải chọn cho mỗi công thức. Chẳng hạn, cũng có thể khai báo \(\sqrt{x}\) nhận số thực không âm và trả về một phần tử của \(\mathbb{R}\); điều đó ít cung cấp thông tin hơn.

## 3. Từ ánh xạ toán học đến chữ ký hàm trong chương trình

**Chữ ký hàm (function signature)** mô tả giao diện mà người gọi có thể dựa vào: các tham số, kiểu dữ liệu của chúng, kiểu kết quả, và tùy ngôn ngữ còn có tên hàm, tham số kiểu, ràng buộc, thông tin tác dụng phụ hoặc điều kiện khác.

Viết bằng ký hiệu tổng quát:

\[
\operatorname{transform}: A \rightarrow B
\]

có nghĩa một lời gọi nhận giá trị kiểu \(A\) và dự kiến trả về giá trị kiểu \(B\). Đặt cạnh nhau hai cách đọc:

~~~haskell
-- Ký hiệu kiểu theo phong cách Haskell
lengthOf :: String -> Int
~~~

~~~ts
// TypeScript
function lengthOf(text: string): number {
  return text.length;
}
~~~

Cả hai cùng nêu đầu vào kiểu chuỗi và đầu ra kiểu số nguyên/kiểu số theo hệ kiểu tương ứng. Tuy nhiên, **\(A\rightarrow B\) trong toán học và kiểu hàm trong ngôn ngữ lập trình không hoàn toàn đồng nhất**:

- Trong toán học, miền xác định là một tập giá trị được định nghĩa chính xác; hàm toàn phần phải có kết quả cho mọi phần tử của tập đó.
- Trong chương trình, kiểu có thể rộng hơn miền đầu vào thực sự được hỗ trợ. Ví dụ kiểu `number` trong JavaScript/TypeScript bao gồm `NaN`, \(+\infty\) và \(-\infty\), trong khi một thuật toán có thể chỉ chấp nhận số hữu hạn.
- Kiểu kết quả cho biết nhóm giá trị *được phép* trả về; nó không nhất thiết cho biết mọi giá trị trong nhóm ấy đều có thể xảy ra.
- Một khai báo kiểu thông thường có thể chưa nêu điều kiện tiên quyết, lỗi ném ra, khả năng không kết thúc, hoặc tác dụng phụ.

### Một chữ ký kể được bao nhiêu?

Xét:

~~~ts
function discount(price: number, rate: number): number {
  return price * (1 - rate);
}
~~~

Chữ ký `discount(price: number, rate: number): number` **chưa nói rằng** `price` cần không âm, `rate` cần nằm trong đoạn \([0,1]\), kết quả cần làm tròn theo quy tắc tiền tệ hay hàm có được phép sửa trạng thái bên ngoài hay không. Những điều kiện đó là một phần của **hợp đồng hành vi**, phải được thể hiện bằng ràng buộc kiểu mạnh hơn, kiểm tra đầu vào, tài liệu hoặc kiểm thử thích hợp.

Một cách đọc chữ ký tốt gồm ba tầng:

1. **Tầng kiểu:** đối số và kết quả được khai báo thuộc kiểu nào?
2. **Tầng miền hợp lệ:** mọi giá trị của kiểu đầu vào có thực sự được xử lý không; có điều kiện nghiệp vụ nào không?
3. **Tầng hành vi:** kết quả có phụ thuộc chỉ vào đối số không; hàm có ném lỗi, ghi dữ liệu, truy cập mạng hay có thể không kết thúc không?

## 4. Hàm toàn phần và hàm bộ phận

Một hàm **toàn phần** (*total function*) luôn có đầu ra hợp lệ cho **mọi** đầu vào thuộc miền xác định của nó. Ngược lại, một phép tính **bộ phận** (*partial function*) không có kết quả cho một số đầu vào thuộc tập mà người lập trình đang ngầm xem là miền nhận vào.

Ví dụ toán học, \(x\mapsto 1/x\) là hàm toàn phần trên \(\mathbb{R}\setminus\{0\}\), nhưng **không** là hàm toàn phần từ \(\mathbb{R}\) vào \(\mathbb{R}\). Vấn đề nằm ở việc chọn miền xác định, chứ không phải ở phép chia tự thân.

Trong chương trình, thao tác lấy phần tử đầu tiên của danh sách bộc lộ điều tương tự:

~~~haskell
-- Chữ ký này không bảo đảm xử lý được danh sách rỗng.
head :: [a] -> a
~~~

`head []` trong Haskell gây lỗi khi đánh giá. Chữ ký `[a] -> a` không thể hiện trường hợp thất bại đó. Để thiết kế giao diện dễ suy luận hơn, có hai lựa chọn chính.

### Cách A: thu hẹp miền xác định

Nếu yêu cầu nghiệp vụ bảo đảm danh sách không rỗng, hãy đưa ràng buộc ấy vào kiểu:

~~~ts
type NonEmptyList<T> = readonly [T, ...T[]];

function first<T>(items: NonEmptyList<T>): T {
  return items[0];
}

const answer = first([10, 20, 30]); // 10
// first([]); // lỗi kiểu trong TypeScript
~~~

Ở đây, `NonEmptyList<T>` nói rõ miền đầu vào: danh sách có **ít nhất một** phần tử. `readonly` giúp ngăn một số thao tác thay đổi cấu trúc qua tham chiếu được gán kiểu này tại thời điểm kiểm tra TypeScript; nó không tự bảo đảm bất biến sâu hoặc chặn mọi sửa đổi tại runtime.

### Cách B: mở rộng tập kết quả để biểu diễn thiếu giá trị

Nếu danh sách rỗng là đầu vào hợp lệ, kết quả phải biểu diễn được việc không có phần tử đầu tiên:

~~~ts
type Option<T> =
  | { readonly tag: "some"; readonly value: T }
  | { readonly tag: "none" };

function safeFirst<T>(items: readonly T[]): Option<T> {
  if (items.length === 0) return { tag: "none" };
  return { tag: "some", value: items[0]! };
}

safeFirst([10, 20]); // { tag: "some", value: 10 }
safeFirst([]);       // { tag: "none" }
~~~

Dấu `!` ở `items[0]!` là khẳng định với bộ kiểm tra kiểu rằng giá trị tồn tại sau khi đã kiểm tra `length`; nó không phải phép kiểm tra tại runtime. Trong hai thiết kế trên, người gọi biết chính xác khi nào có dữ liệu, thay vì phải đoán điều gì xảy ra với danh sách rỗng.

Về mặt kiểu:

\[
\begin{aligned}
\operatorname{first}&:\operatorname{NonEmptyList}(A)\rightarrow A\\
\operatorname{safeFirst}&:\operatorname{List}(A)\rightarrow\operatorname{Option}(A)
\end{aligned}
\]

Điểm cốt lõi: **khi phép tính không xác định trên một số đầu vào, hãy quyết định rõ việc loại chúng khỏi miền nhận vào hay đưa khả năng thất bại vào kiểu kết quả**.

## 5. Khi tập giá trị thực tế nhỏ hơn kiểu trả về

Xét hàm lấy căn bậc hai của số thực. Về toán học, chữ ký chính xác có thể là:

\[
\sqrt{\phantom{x}}:\mathbb{R}_{\geq 0}\rightarrow\mathbb{R}_{\geq 0}
\]

Trong TypeScript, `number` không biểu diễn chính xác tập \(\mathbb{R}_{\geq 0}\). Đầu vào âm cần được xử lý, và `number` còn bao gồm những giá trị đặc biệt của số dấu phẩy động.

Một giao diện có thể xử lý mọi giá trị thuộc kiểu `number` bằng cách **trả lỗi dưới dạng dữ liệu**:

~~~ts
type Result<T, E> =
  | { readonly tag: "ok"; readonly value: T }
  | { readonly tag: "error"; readonly error: E };

type RootError = "NegativeInput" | "NonFiniteInput";

function checkedSqrt(x: number): Result<number, RootError> {
  if (!Number.isFinite(x)) {
    return { tag: "error", error: "NonFiniteInput" };
  }
  if (x < 0) {
    return { tag: "error", error: "NegativeInput" };
  }
  return { tag: "ok", value: Math.sqrt(x) };
}

checkedSqrt(9);       // { tag: "ok", value: 3 }
checkedSqrt(-1);      // { tag: "error", error: "NegativeInput" }
checkedSqrt(NaN);     // { tag: "error", error: "NonFiniteInput" }
~~~

Chữ ký thực tế lúc này là `number -> Result<number, RootError>`:

- **Miền nhận vào ở mức kiểu:** toàn bộ `number` (trong các giả định chạy JavaScript thông thường).
- **Tập kết quả ở mức kiểu:** hai nhánh `ok` hoặc `error`; người gọi phải xét nhánh trước khi dùng kết quả.
- **Tập giá trị thực tế của nhánh `ok`:** các kết quả căn bậc hai hữu hạn, không âm, biểu diễn được bằng số dấu phẩy động. Kiểu `number` chưa mã hóa riêng tính chất «không âm».

Như vậy, `Result` giúp một phép tính có điều kiện trở thành một hàm được định nghĩa cho tất cả đầu vào mà API tuyên bố nhận, dù một số đầu vào nhận kết quả là lỗi có cấu trúc. Đây là tiền đề để sử dụng `Either`/`Result`, `Option`/`Maybe` trong phong cách hàm.

**Đừng nhầm «đầu ra là một giá trị lỗi» với «hàm bị ném ngoại lệ».** Với `Result`, lỗi là một trường hợp trong kiểu trả về và có thể được xử lý bằng các phép biến đổi thông thường; ngoại lệ thường không xuất hiện trong chữ ký TypeScript.

## 6. Đọc chữ ký hàm nhiều tham số và hàm được curry hóa

Một hàm nhận hai tham số đôi khi được mô hình hóa như ánh xạ trên tích Descartes:

\[
\operatorname{add}: \mathbb{Z}\times\mathbb{Z}\rightarrow\mathbb{Z}.
\]

Ở đây, một đầu vào đầy đủ là cặp \((a,b)\). Trong mã TypeScript:

~~~ts
function add(a: number, b: number): number {
  return a + b;
}
~~~

Còn **currying** biến hàm nhận cặp đầu vào thành hàm nhận từng đối số:

\[
\operatorname{addCurried}: \mathbb{Z}\rightarrow(\mathbb{Z}\rightarrow\mathbb{Z}).
\]

~~~ts
const addCurried =
  (a: number) =>
  (b: number): number => a + b;

const addFive = addCurried(5); // number -> number
const result = addFive(3);     // 8
~~~

Do dấu mũi tên kết hợp về **bên phải**, chữ ký `A -> B -> C` được đọc là `A -> (B -> C)`: nhận một `A`, trả về **một hàm** nhận `B` và tạo `C`. Điều này giải thích vì sao áp dụng từng phần (*partial application*) hoạt động tự nhiên trong các ngôn ngữ và thư viện lập trình hàm.

**Phân biệt:** *Hàm bộ phận* là hàm thiếu kết quả cho một số đầu vào; *áp dụng từng phần* là cố định trước một hoặc nhiều đối số để tạo hàm mới. Hai khái niệm đều có chữ «phần» nhưng nói về hai hiện tượng khác nhau.

## 7. Chữ ký cho phép kiểm tra hợp thành hàm

Nếu

\[
f:A\rightarrow B,\quad g:B\rightarrow C,
\]

thì ta có thể hợp thành:

\[
(g\circ f):A\rightarrow C,\qquad (g\circ f)(x)=g(f(x)).
\]

Tập kết quả của \(f\) phải phù hợp với **miền đầu vào mà \(g\) có thể xử lý**. Kiểm tra sự phù hợp này trước khi chạy là một trong những lợi ích lớn nhất của hệ kiểu.

~~~ts
function compose<A, B, C>(
  g: (value: B) => C,
  f: (value: A) => B
): (value: A) => C {
  return (value: A) => g(f(value));
}

const normalize = (text: string): string => text.trim();
const countCodeUnits = (text: string): number => text.length;

const normalizedLength = compose(countCodeUnits, normalize);
normalizedLength("  hello  "); // 5
~~~

Ở ví dụ này:

\[
\operatorname{normalize}:\text{String}\rightarrow\text{String},\qquad
\operatorname{countCodeUnits}:\text{String}\rightarrow\text{Number}
\]

nên `normalizedLength` có chữ ký `String -> Number`. Trong JavaScript, `text.length` đếm đơn vị mã UTF-16, có thể khác số ký tự mà người dùng nhìn thấy. Nếu thay `countCodeUnits` bằng một hàm chỉ nhận `Date`, các kiểu không nối được với nhau; chương trình cần một bước chuyển đổi hoặc thiết kế giao diện khác.

Hợp thành càng dễ suy luận khi các hàm **thuần**: cùng đầu vào luôn cho cùng đầu ra và việc tính hàm không gây tác dụng phụ có thể quan sát được. Khi đó, biểu thức `g(f(x))` có thể được hiểu như việc thay thế giá trị và biến đổi dữ liệu. Kiểu `A -> B` tự nó **chưa chứng minh** một hàm là thuần.

### Hàm bậc cao và tham số kiểu

Hàm bậc cao nhận hàm làm đối số hoặc trả về hàm. Chẳng hạn, chữ ký khái niệm:

\[
\operatorname{map}:(A\rightarrow B)\rightarrow
\operatorname{List}(A)\rightarrow\operatorname{List}(B)
\]

nói rằng `map` nhận một phép biến đổi từ `A` sang `B`, rồi biến đổi một danh sách các `A` thành danh sách các `B`.

~~~ts
function mapList<A, B>(
  values: readonly A[],
  transform: (value: A) => B
): B[] {
  return values.map(transform);
}

const labels = mapList([1, 2, 3], n => "ID-" + n);
// ["ID-1", "ID-2", "ID-3"]
~~~

Các ký hiệu `A`, `B`, `C` là **tham số kiểu**, không phải giá trị cụ thể. Hàm `identity` sau đây có chữ ký tổng quát \(\forall A.\ A\rightarrow A\):

~~~ts
function identity<A>(value: A): A {
  return value;
}
~~~

Chữ ký tổng quát giúp phát biểu cùng một quy tắc cho nhiều kiểu dữ liệu mà vẫn giữ mối liên hệ giữa kiểu đầu vào và kiểu đầu ra. Trong hệ kiểu đủ chặt và với các giả định về tính thuần, tính toàn phần, những chữ ký đa hình đơn giản còn hạn chế rất mạnh các cách cài đặt hợp lệ. Tuy nhiên, trong TypeScript, ép kiểu không an toàn, ngoại lệ, tác dụng phụ hoặc không kết thúc có thể phá vỡ suy luận lý tưởng ấy.

## 8. Chữ ký, tác dụng phụ và giới hạn của hợp đồng kiểu

Trong mô hình lập trình hàm, cần phân biệt **giá trị kết quả** với **tác dụng của việc tính toán**. Hai hàm cùng khai báo `() => number` có thể khác nhau hoàn toàn:

~~~ts
const constant = (): number => 42;

let counter = 0;
const nextId = (): number => ++counter;
~~~

`constant()` thuần theo nghĩa đầu vào rỗng luôn dẫn tới giá trị `42` và không thay đổi trạng thái. `nextId()` ghi trạng thái ngoài hàm, nên hai lần gọi không thể tùy ý thay thế cho nhau dù chữ ký TypeScript giống hệt. Tương tự, hàm trả về `Promise<User>` có thể truy cập mạng và bị từ chối (reject); chỉ nhìn `Promise<User>` chưa thấy đầy đủ các tác dụng hay kiểu lỗi.

Một số hệ kiểu làm tác dụng của tính toán hiển thị trong giao diện. Ví dụ, trong Haskell:

~~~haskell
getLine :: IO String
~~~

`IO String` cho biết thao tác tương tác với môi trường có thể tạo một `String` khi được thực hiện trong ngữ cảnh `IO`. Nó không có nghĩa thao tác đọc luôn thành công hay luôn kết thúc. Trong các hệ sinh thái khác, lập trình viên thường dùng `Task`, `Effect`, `Future` hoặc những kiểu tương tự để phân biệt **mô tả phép tính** với **giá trị thuần đã có sẵn**.

Khả năng **đệ quy** và **lazy evaluation** cũng cho thấy giới hạn của cách nhìn chỉ dựa vào kiểu: một phép tính có thể có chữ ký kết quả phù hợp nhưng chạy mãi không xong; với cấu trúc dữ liệu lười, một kết quả vô hạn có thể được biểu diễn mà không cần tính toàn bộ ngay lập tức. Vì vậy, khi khẳng định hàm «toàn phần» theo nghĩa chặt, cần quan tâm cả việc **có trả kết quả cho mọi đầu vào hay không**, chứ không chỉ việc trình biên dịch chấp nhận kiểu.

### Functor và Monad nhìn từ chữ ký

Đây mới là góc nhìn chuẩn bị cho các bài sau, chưa cần học đầy đủ các luật đại số:

| Phép biến đổi | Chữ ký khái niệm | Ý nghĩa |
|---|---|---|
| `map` của Functor | \((A\to B)\to F(A)\to F(B)\) | Đổi giá trị bên trong một ngữ cảnh \(F\), giữ cấu trúc ngữ cảnh |
| `flatMap`/`bind` của Monad | \(F(A)\to(A\to F(B))\to F(B)\) | Nối các bước mà mỗi bước tạo một giá trị vẫn nằm trong ngữ cảnh |

Với `Option`, ngữ cảnh thể hiện khả năng **không có giá trị**; với `Result`, ngữ cảnh thể hiện **thành công hoặc lỗi**. Chữ ký của `map` và `flatMap` giải thích vì sao có thể xây dựng chuỗi xử lý dữ liệu mà không cần bỏ qua các trường hợp vắng mặt hoặc thất bại. Không phải mọi kiểu `F` đều là Functor hoặc Monad; cần có các phép toán phù hợp và thỏa các luật tương ứng.

## 9. Cách thiết kế chữ ký có ý nghĩa

Giả sử hệ thống bán hàng cần tính giá sau giảm giá. Hàm `discount(price: number, rate: number): number` cho thấy cấu trúc dữ liệu thô nhưng chưa truyền tải được quy tắc. Quy trình thiết kế chặt hơn là:

1. **Xác định miền nghiệp vụ.** `price` phải là số tiền hợp lệ; `rate` nằm trong khoảng cho phép. Có chấp nhận giá trị không hữu hạn không? Đơn vị tiền tệ và làm tròn là gì?
2. **Quyết định cách thể hiện ràng buộc.** Có thể xác thực tại biên hệ thống để tạo kiểu `Money` và `DiscountRate` đã được kiểm chứng, hoặc cho hàm nhận dữ liệu thô và trả `Result` khi không hợp lệ.
3. **Chọn tập kết quả.** Thành công chỉ tạo giá trị tiền hợp lệ hay phải có nhiều trường hợp như «không áp dụng» và «thiếu dữ liệu»?
4. **Tách phép tính thuần khỏi I/O.** Lấy giá từ cơ sở dữ liệu là một tác dụng; tính giá sau khi có dữ liệu có thể là hàm thuần. Cách tách này giúp kiểm thử và hợp thành dễ hơn.
5. **Kiểm tra toàn phần và bất biến.** Có đường chạy nào ném lỗi ngoài hợp đồng không? Có giá trị nào lọt qua hệ kiểu mà phá vỡ điều kiện nghiệp vụ không?

Với ngôn ngữ có kiểu mạnh, mục tiêu là làm cho **trạng thái không hợp lệ khó biểu diễn hơn**. Với hệ kiểu linh hoạt, cần kết hợp khai báo kiểu với xác thực runtime ở đúng ranh giới đầu vào. Chữ ký tốt làm rõ lời hứa; phần cài đặt phải giữ lời hứa ấy.

## 10. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
|---|---|
| «Miền giá trị luôn bằng kiểu trả về.» | Kiểu trả về thường tương ứng với **tập đích xấp xỉ**; tập kết quả thật sự có thể nhỏ hơn. |
| «`number -> number` nghĩa là hàm chấp nhận mọi số thực.» | `number` trong JavaScript có ngữ nghĩa số dấu phẩy động, bao gồm `NaN` và các giá trị vô hạn; cần xem điều kiện thực tế. |
| «Có chữ ký hợp lệ thì hàm luôn trả kết quả.» | Hàm có thể ném lỗi, gặp đầu vào ngoài miền được cài đặt, hoặc không kết thúc. |
| «Hàm trả `undefined` hoặc ném lỗi thì vẫn là `A -> B` toàn phần.» | Nếu `undefined` không thuộc \(B\) hoặc lỗi không được biểu diễn trong kết quả, hợp đồng đang thiếu một trường hợp. |
| «Hai hàm có cùng kiểu thì có cùng hành vi.» | Kiểu không đặc tả công thức, quy tắc nghiệp vụ hoặc tác dụng phụ. |
| «Dùng `readonly` thì dữ liệu chắc chắn bất biến tại runtime.» | `readonly` của TypeScript chủ yếu là ràng buộc ở thời điểm kiểm tra kiểu; bất biến runtime cần cơ chế/thiết kế riêng. |
| «Curry hóa và hàm bộ phận là một.» | Curry hóa đổi cách nhận đối số; tính bộ phận nói về những đầu vào chưa có kết quả xác định. |

## 11. Bài tập tự kiểm tra

**Bài 1.** Cho \(f:\mathbb{R}\to\mathbb{R}\), \(f(x)=x^2+1\). Xác định miền xác định, tập đích và tập giá trị thực tế. Nếu đổi tập đích thành \([1,+\infty)\), công thức có đổi không?

**Bài 2.** Cho \(g(x)=1/(x-2)\). Hãy chọn miền xác định để \(g\) trở thành hàm toàn phần nhận giá trị thực. Đầu ra có thể bằng \(0\) không?

**Bài 3.** Hai chữ ký `NonEmptyList<A> -> A` và `List<A> -> Option<A>` diễn đạt hai quyết định thiết kế khác nhau thế nào? Thiết kế nào phù hợp khi danh sách có thể rỗng?

**Bài 4.** Cho \(f:\text{String}\to\text{Number}\), \(g:\text{Number}\to\text{Boolean}\), \(h:\text{Date}\to\text{String}\). Những hợp thành `g ∘ f`, `f ∘ h` và `h ∘ g` có khớp kiểu không?

**Bài 5.** Một hàm có chữ ký `getTemperature(): number` đọc cảm biến vật lý. Có thể kết luận hàm này thuần hoặc toàn phần chỉ từ chữ ký không? Nêu ít nhất hai vấn đề còn phải xác minh.

<details>
<summary>Gợi ý đáp án</summary>

1. Miền xác định \(\mathbb{R}\); tập đích ban đầu \(\mathbb{R}\); tập giá trị thực tế \([1,+\infty)\). Thay tập đích không làm đổi phép tính \(x^2+1\).
2. Có thể chọn miền \(\mathbb{R}\setminus\{2\}\) và tập đích \(\mathbb{R}\); tập giá trị thực tế \(\mathbb{R}\setminus\{0\}\).
3. Kiểu thứ nhất **loại danh sách rỗng khỏi miền đầu vào**; kiểu thứ hai **cho phép danh sách rỗng và biểu diễn thiếu kết quả bằng `none`**. Khi danh sách có thể rỗng, kiểu thứ hai thường phù hợp trực tiếp hơn.
4. `g ∘ f` khớp kiểu (`String -> Boolean`); `f ∘ h` khớp kiểu (`Date -> Number`); `h ∘ g` không khớp vì `g` trả `Boolean` trong khi `h` nhận `Date`.
5. Không. Cần xem hàm có đọc trạng thái bên ngoài/tác dụng phụ hay không, cảm biến có thể lỗi hay mất kết nối không, giá trị đọc có hợp lệ/hữu hạn không, hàm có thể chặn hoặc không kết thúc không.

</details>

## 12. Ghi nhớ để đọc và thiết kế hàm

- **Miền xác định** trả lời: *Đầu vào nào được phép?* **Tập đích** trả lời: *Kết quả được cam kết thuộc tập nào?* **Tập giá trị thực tế** trả lời: *Những kết quả nào thật sự đạt tới?*
- Ký hiệu \(f:A\to B\) và chữ ký trong mã giúp định hướng thiết kế, nhưng mức bảo đảm cụ thể phụ thuộc vào ngôn ngữ, hệ kiểu và việc triển khai.
- Khi một trường hợp đầu vào có thể thất bại, hãy **thu hẹp kiểu đầu vào** hoặc **biểu diễn thất bại rõ ràng trong kiểu kết quả** bằng `Option`, `Result` hay cấu trúc thích hợp.
- Khi ghép hàm, hãy đối chiếu đầu ra của bước trước với đầu vào của bước sau. Chữ ký của hàm bậc cao và hàm generic cho phép mô tả các chuỗi biến đổi này ở mức tổng quát.
- Tính thuần, khả năng kết thúc, tác dụng phụ và bất biến dữ liệu liên quan trực tiếp đến việc suy luận về hàm; một chữ ký đơn giản không tự bảo đảm tất cả các tính chất ấy.
