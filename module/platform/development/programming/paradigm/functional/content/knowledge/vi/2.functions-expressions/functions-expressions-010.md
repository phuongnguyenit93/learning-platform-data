# Phạm vi từ vựng (lexical scope) và cách tra cứu biến

Trong **Functional Programming**, một hàm có thể được truyền như đối số, trả về từ hàm khác hoặc được lưu để gọi về sau. Muốn hiểu một hàm như vậy sẽ sử dụng giá trị nào, ta phải trả lời câu hỏi nền tảng: **khi gặp một tên biến trong thân hàm, chương trình tìm binding tương ứng ở đâu?**

**Phạm vi từ vựng (lexical scope, còn gọi là static scope)** là quy tắc mà việc liên kết **tên biến với nơi khai báo** chủ yếu được xác định bởi **cấu trúc lồng nhau của mã nguồn**, không bởi hàm nào tình cờ gọi hàm nào tại thời điểm chạy.

Xem ví dụ TypeScript/JavaScript:

~~~typescript
const language = "vi";

function greeting(): string {
  return language;
}

function caller(): string {
  const language = "en";
  return greeting();
}

console.log(caller()); // "vi", không phải "en"
~~~

`greeting` được **định nghĩa trong phạm vi** có binding `language = "vi"`. Dù `caller` khai báo một biến cùng tên, lời gọi `greeting()` vẫn tìm `language` theo **môi trường nơi `greeting` được định nghĩa**. Đây là khác biệt giữa **lexical scope** và cách hiểu sai rằng “hàm được gọi từ đâu thì lấy biến ở đó”.

Bài thuộc chương **Hàm và biểu thức** của module **FUNCTIONAL_PROGRAMMING**. Việc nắm đúng phạm vi từ vựng giúp suy luận về **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, closure, đệ quy và lazy evaluation**. Nó cũng chuẩn bị nền tảng để đọc các cấu trúc Functor/Monad: những callback được truyền vào `map`, `bind` hay `fmap` vẫn tra cứu biến theo phạm vi đã định nghĩa, không tự chuyển sang môi trường của hàm gọi.

Sau bài này, bạn có thể:

- Mô tả **scope**, **binding**, **lexical environment** và thuật toán tìm biến từ phạm vi trong ra ngoài.
- Dự đoán đúng kết quả khi có **phạm vi lồng nhau**, **shadowing**, callback và hàm trả về hàm.
- Phân biệt lexical scope với **dynamic scope**, **vòng đời giá trị**, **call stack** và **prototype lookup**.
- Giải thích chính xác closure giữ liên kết tới **binding**, không phải luôn chụp ảnh giá trị tại thời điểm định nghĩa.
- Sử dụng `let`, `const`, `var`, lambda, `let ... in` và `where` phù hợp với ngữ nghĩa ngôn ngữ.
- Nhận diện nguy cơ tác dụng phụ của trạng thái được closure chia sẻ; thiết kế hàm thuần và kiểm thử dựa trên môi trường đầu vào tường minh.

## 1. Từ vựng cơ bản: tên, binding, scope và giá trị

Trước khi nói “biến nằm trong hay ngoài”, cần phân biệt những thứ thường bị gọi chung là **biến**:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Identifier (tên)** | Ký hiệu xuất hiện trong mã | `price`, `rate`, `calculate` |
| **Declaration (khai báo)** | Nơi đưa tên vào một phạm vi | `const rate = 10` |
| **Binding (liên kết)** | Mối liên hệ giữa tên và vị trí lưu/giá trị theo ngữ nghĩa ngôn ngữ | Tên `rate` được ràng buộc với khai báo tương ứng |
| **Scope (phạm vi)** | Miền trong mã nguồn mà một binding có hiệu lực để tra cứu | Thân hàm, block, module |
| **Value (giá trị)** | Dữ liệu mà binding hiện cung cấp | Số `10`, object hoặc function |
| **Lexical environment (môi trường từ vựng)** | Mô hình các binding của một phạm vi và liên kết tới môi trường bao ngoài | `{rate ↦ 10, parent ↦ ...}` |

Ví dụ:

~~~typescript
const rate = 10;

function total(amount: number): number {
  const tax = amount * rate / 100;
  return amount + tax;
}
~~~

Trong thân `total`:

- `amount` là tham số, có binding trong phạm vi lần gọi hàm.
- `tax` được khai báo trong thân `total`, nên là tên cục bộ.
- `rate` **không khai báo trong thân `total`**, nhưng được tìm thấy ở môi trường bao ngoài.
- `number`, `return` và `const` là các thành phần cú pháp/kiểu, không phải những biến nghiệp vụ được tra cứu theo kiểu `rate`.

**Giá trị có thể thay đổi mà binding vẫn là binding đó**. JavaScript cho phép `let` được gán lại; với `const`, binding không được gán lại, nhưng object mà nó tham chiếu **vẫn có thể bị sửa** nếu không có cơ chế bất biến khác.

## 2. Quy tắc tra cứu biến: tìm từ trong ra ngoài

Đối với cách viết lexical scope thông thường, khi chương trình cần giải quyết một tên `x`, ta có thể hình dung quy tắc:

1. Xem **phạm vi hiện tại** có một binding mang tên `x` không.
2. Nếu có, sử dụng binding ấy theo quy tắc khởi tạo/truy cập của ngôn ngữ.
3. Nếu không có, chuyển tới **phạm vi từ vựng bao ngoài**.
4. Lặp lại cho tới môi trường module/toàn cục thích hợp.
5. Nếu không tồn tại binding hợp lệ, việc truy cập tên thường thất bại; chi tiết lỗi tùy ngôn ngữ và cú pháp.

**Quan trọng:** Nếu binding `x` đã được tìm thấy nhưng đang **chưa khởi tạo**, không được “bỏ qua nó để tìm một `x` ở ngoài”. Ví dụ JavaScript với `let` có *temporal dead zone* sẽ được trình bày ở phần sau.

### 2.1. Sơ đồ chuỗi môi trường

~~~text
Mã nguồn:

const x = "global";
function outer() {
  const y = "outer";
  return function inner() {
    const z = "inner";
    return `${x}-${y}-${z}`;
  };
}

Chuỗi môi trường của inner:

┌──────────────────────────────┐
│ inner: z = "inner"           │
└──────────────┬───────────────┘
               │ parent
               v
┌──────────────────────────────┐
│ outer: y = "outer"           │
└──────────────┬───────────────┘
               │ parent
               v
┌──────────────────────────────┐
│ module: x = "global"         │
└──────────────────────────────┘
~~~

Khi `inner` dùng `z`, tìm được ngay ở môi trường trong cùng. Với `y`, đi một lớp ra ngoài. Với `x`, đi tiếp tới môi trường module.

Đây là **mô hình ý nghĩa**, không bắt buộc runtime phải tạo đúng ba object môi trường ở bộ nhớ. Trình biên dịch có thể tối ưu bằng register, stack slot hoặc closure cell, miễn là hành vi quan sát phù hợp ngữ nghĩa.

### 2.2. Khi có nhiều biến cùng tên, lấy binding gần nhất

~~~typescript
const value = "module";

function outer(): string {
  const value = "outer";

  function inner(): string {
    const value = "inner";
    return value;
  }

  return inner();
}

console.log(outer()); // "inner"
~~~

`inner` không cần đi ra ngoài vì đã có binding `value` trong phạm vi gần nhất. Điều này gọi là **shadowing (che khuất tên)**; nó không xóa hoặc sửa những binding cùng tên ở các phạm vi bên ngoài.

## 3. Các loại phạm vi thường gặp

Không phải mọi ngôn ngữ đặt biên giới scope giống nhau. Với JavaScript/TypeScript hiện đại, các ví dụ quen thuộc gồm:

| Phạm vi | Đặc điểm | Ví dụ |
| --- | --- | --- |
| **Module** | Khai báo cấp module có thể được import/export theo hợp đồng module | `const exchangeRate = ...` ở đầu file module |
| **Function** | Tham số và khai báo trong hàm có phạm vi riêng | `function f(x) { ... }` |
| **Block** | `let`, `const`, `class` thường bị giới hạn bởi block `{ ... }` | `if (...) { const x = 1; }` |
| **Lexical scope lồng nhau** | Hàm hoặc block trong có thể truy cập tên của phạm vi bao ngoài | Hàm `inner` dùng biến `outer` |

Ví dụ block scope:

~~~typescript
const count = 5;

if (count > 0) {
  const message = "Có dữ liệu";
  console.log(message); // hợp lệ
}

// console.log(message); // ReferenceError: ngoài phạm vi
~~~

Ví dụ function scope:

~~~typescript
function sum(a: number, b: number): number {
  const result = a + b;
  return result;
}

// console.log(result); // không có binding result ở đây
~~~

**Global scope** và **module scope** không nhất thiết giống nhau. Trong môi trường module JavaScript/TypeScript, khai báo ở đầu file **không mặc định trở thành thuộc tính** của `globalThis`. Cơ chế nạp module, import/export và phạm vi runtime quyết định tên nào nhìn thấy được ở đâu.

## 4. Shadowing và giới hạn của việc “đặt trùng tên”

Shadowing xảy ra khi một khai báo ở phạm vi trong dùng **cùng tên** với một khai báo ở phạm vi ngoài.

~~~typescript
const threshold = 100;

function withinLimit(amount: number): boolean {
  const threshold = 50;
  return amount <= threshold;
}

console.log(withinLimit(70)); // false
console.log(threshold);       // 100
~~~

Ở trong `withinLimit`, `threshold` là **50**, không phải **100**. Biến ngoài vẫn tồn tại với giá trị 100 và không bị sửa.

### 4.1. Shadowing không có nghĩa “ghi đè biến toàn cục”

~~~typescript
let counter = 10;

function example(): number {
  let counter = 1;
  counter += 1;
  return counter;
}

console.log(example()); // 2
console.log(counter);   // 10
~~~

`counter` trong hàm là **binding khác** với `counter` ở ngoài. Việc tăng binding bên trong không cập nhật biến ngoài.

### 4.2. Đặt tên lặp có thể đúng kỹ thuật nhưng khó đọc

~~~typescript
const order = { id: "A" };

function mapOrders(orders: readonly { id: string }[]) {
  return orders.map((order) => order.id);
}
~~~

Tên `order` trong callback và `order` ở môi trường module là hai binding khác nhau. Mã này có thể chạy đúng, nhưng nếu phạm vi dài và tên lặp gây nhầm, nên dùng tên phản ánh vai trò như `selectedOrder` hoặc `currentOrder`.

Lời khuyên thiết kế: **shadowing có chủ đích và trong phạm vi ngắn** thường chấp nhận được; shadowing không chủ ý ở các tầng xa nhau có thể che bug khi refactor.

## 5. Lexical scope khác dynamic scope như thế nào?

Hai mô hình được phân biệt bởi câu hỏi: **điểm xuất phát để tìm biến ngoài hàm là đâu?**

| Lexical/static scope | Dynamic scope |
| --- | --- |
| Tìm theo các phạm vi **được viết lồng nhau tại nơi hàm định nghĩa** | Tìm theo **chuỗi lời gọi đang hoạt động** |
| Có thể dự đoán binding từ cấu trúc mã nguồn | Binding có thể phụ thuộc hàm gọi vào thời điểm chạy |
| Là cơ chế tra cứu biến thông thường của JavaScript/TypeScript, Haskell và nhiều ngôn ngữ FP | Xuất hiện trong một số hệ có tham số động, biến ngữ cảnh động hoặc cơ chế tương tự |

Ví dụ JavaScript/TypeScript có lexical scope:

~~~typescript
const mode = "production";

function describeMode(): string {
  return mode;
}

function runLocally(): string {
  const mode = "development";
  return describeMode();
}

console.log(runLocally()); // "production"
~~~

Nếu dùng **một ngôn ngữ giả định với dynamic scoping thuần**, hàm `describeMode` có thể nhìn thấy binding `mode = "development"` từ lời gọi `runLocally`. Nhưng đó **không phải** ngữ nghĩa tra cứu tên của mã JavaScript trên.

**Tránh nhầm:** một hàm có thể *đọc giá trị động* như đồng hồ, biến môi trường hoặc dữ liệu được truyền vào mà **vẫn có lexical scope**. Dynamic scope nói về **quy tắc xác định binding của một tên**, không phải chuyện dữ liệu có thay đổi theo thời gian hay không.

### 5.1. Cú pháp `this` không phủ định lexical scope

Trong JavaScript, `this` của **hàm thông thường** được xác định qua cơ chế gọi hàm/binding của `this`, khác với tra cứu tên từ vựng:

~~~typescript
const first = {
  label: "A",
  readLabel() {
    return this.label;
  }
};

const second = { label: "B", readLabel: first.readLabel };

console.log(first.readLabel());  // "A"
console.log(second.readLabel()); // "B"
~~~

Ở đây `this` phụ thuộc receiver khi gọi method. Điều đó **không làm các biến thường như `label` hoặc `taxRate` trở thành dynamic-scoped**.

Arrow function JavaScript **không có binding `this` riêng** theo cách của hàm thường: nó dùng `this` từ môi trường bao quanh. Đây là một quy tắc đặc biệt của `this`, không nên đánh đồng với việc một closure luôn “chụp giá trị” của mọi biến.

## 6. Closure: hàm mang theo môi trường từ vựng cần thiết

**Closure** là sự kết hợp giữa **hàm** và **các liên kết tới môi trường từ vựng mà hàm cần để xử lý những tên ở ngoài tham số/thân cục bộ**.

Ví dụ:

~~~typescript
function makeAdder(increment: number) {
  return (value: number): number => value + increment;
}

const addThree = makeAdder(3);
const addTen = makeAdder(10);

console.log(addThree(7)); // 10
console.log(addTen(7));   // 17
~~~

Khi `makeAdder(3)` trả về, lời gọi đã kết thúc. Nhưng `addThree` vẫn có thể tìm được **binding `increment` của lần gọi đó**. `addTen` được tạo từ lần gọi khác nên có môi trường riêng.

~~~text
makeAdder(3) -> closure A ----> increment của lần gọi A = 3

makeAdder(10)-> closure B ----> increment của lần gọi B = 10

addThree(7)  -> 7 + 3  = 10
addTen(7)    -> 7 + 10 = 17
~~~

Closure là công cụ quan trọng để tạo **hàm bậc cao** và **hàm chuyên biệt hóa bằng một phần đối số** (*partial application*).

### 6.1. Closure không luôn chụp ảnh giá trị tại thời điểm tạo

Hãy phân biệt **binding** và **giá trị hiện tại của binding**:

~~~typescript
function makeCounter() {
  let count = 0;

  return {
    increment(): number {
      count += 1;
      return count;
    },
    read(): number {
      return count;
    }
  };
}

const counter = makeCounter();
console.log(counter.read());      // 0
console.log(counter.increment()); // 1
console.log(counter.increment()); // 2
console.log(counter.read());      // 2
~~~

Hai method cùng truy cập **một binding `count`** từ lần gọi `makeCounter`. Khi `increment` gán lại `count`, `read` thấy giá trị mới. Closure **giữ được liên kết tới môi trường**, không nhất thiết sao chép các giá trị thành snapshot bất biến.

Đây là một **closure có trạng thái**, phù hợp với nhiều tác vụ thực tế nhưng không phải một ví dụ về hàm thuần: `increment()` có tác dụng thay đổi trạng thái giữa các lần gọi.

### 6.2. `const` không làm object sâu bên trong trở thành bất biến

~~~typescript
function makeReader() {
  const config = { rate: 5 };

  return {
    getRate: () => config.rate,
    updateRate: (next: number) => {
      config.rate = next;
    }
  };
}

const reader = makeReader();
console.log(reader.getRate()); // 5
reader.updateRate(8);
console.log(reader.getRate()); // 8
~~~

`const config` không thể được gán lại thành một object khác, nhưng **`config.rate` vẫn có thể bị sửa**. Nếu muốn hàm thuần, cần hạn chế hoặc loại bỏ những đường sửa trạng thái chia sẻ như trên.

## 7. Từ lexical scope đến currying và partial application

Một cách sử dụng closure hữu ích là tạo hàm chuyên biệt:

~~~typescript
const multiply =
  (factor: number) =>
  (value: number): number =>
    factor * value;

const double = multiply(2);
const triple = multiply(3);

console.log(double(9)); // 18
console.log(triple(9)); // 27
~~~

`factor` không phải tham số của hàm trong cùng, nhưng được tìm thấy trong lexical environment nơi hàm trong được tạo. Nhờ vậy, kết quả của `multiply(2)` là một hàm mới với `factor = 2`.

Ta có thể sử dụng trực tiếp với `map`:

~~~typescript
const input = [1, 2, 3, 4] as const;

const doubled = input.map(multiply(2));
// [2, 4, 6, 8]
~~~

Sự phụ thuộc vào môi trường được **cố định qua tham số** thay vì đọc một biến toàn cục có thể thay đổi. `multiply` và các hàm kết quả là **thuần** với đầu vào số hữu hạn thông thường, miễn không có hiệu ứng ngoài; sự khác biệt giữa các closure được giải thích bằng tham số `factor` mà mỗi closure nhận khi được tạo.

### 7.1. Hợp thành hàm và những tên tự do

~~~typescript
function compose<A, B, C>(
  f: (b: B) => C,
  g: (a: A) => B
): (a: A) => C {
  return (a) => f(g(a));
}

const addOne = (n: number) => n + 1;
const square = (n: number) => n * n;
const squareAfterAdding = compose(square, addOne);

console.log(squareAfterAdding(3)); // 16
~~~

Arrow function trả về từ `compose` tra cứu `f` và `g` trong phạm vi của lời gọi `compose`. Chúng là **tên tự do tương đối với thân arrow trong**, nhưng đã được ràng buộc trong môi trường bao ngoài. Một lập luận hợp thành không cần biết hàm được gọi từ đâu; chỉ cần biết `f`, `g`, `a` và giả thiết tính thuần phù hợp.

## 8. Lexical scope trong Haskell: `let`, `where` và lambda

Haskell sử dụng **lexical scope**, nhưng cách viết khác JavaScript và mang phong cách biểu thức nhiều hơn.

### 8.1. `let ... in`

~~~haskell
calculate :: Int
calculate =
  let base = 100
      tax  = 10
  in base + tax

-- calculate = 110
~~~

`base` và `tax` được ràng buộc trong biểu thức `let ... in`. Chúng không tự trở thành tên toàn cục bên ngoài biểu thức đó.

Shadowing:

~~~haskell
example :: Int
example =
  let x = 10
      f y = x + y
  in let x = 99
     in f 1

-- example = 11, không phải 100
~~~

`f` được định nghĩa tại phạm vi có binding `x = 10`; một `let x = 99` lồng vào **chỗ gọi** không thay đổi binding mà thân `f` sử dụng.

### 8.2. `where`

~~~haskell
finalPrice :: Int -> Int
finalPrice price = price + fee
  where
    fee = price `div` 10

finalPrice 200
-- 220
~~~

Binding `fee` trong `where` phục vụ phương trình hàm tương ứng. Nó có thể truy cập tham số `price` theo quy tắc phạm vi của Haskell.

### 8.3. Lambda và hàm trả về hàm

~~~haskell
makeAdder :: Int -> (Int -> Int)
makeAdder increment =
  \value -> value + increment

addThree :: Int -> Int
addThree = makeAdder 3

addThree 7
-- 10
~~~

Trong lambda `\value -> value + increment`, `value` bị lambda ràng buộc; `increment` đến từ tham số hàm bao ngoài. Ngữ nghĩa giống ý tưởng closure JavaScript, dù Haskell đánh giá không nghiêm ngặt và có mô hình bất biến mặc định cho binding thông thường.

**Lưu ý:** Với Haskell, `let`/`where` là những cấu trúc cho phép định nghĩa đệ quy theo ngữ nghĩa ngôn ngữ; khi phụ thuộc lẫn nhau hoặc tự tham chiếu không có cơ sở dừng, phép đánh giá có thể không kết thúc. Lexical scope cho biết một tên liên kết với khai báo nào, **không bảo đảm biểu thức có giá trị hữu hạn**.

## 9. Biến tự do và biến bị ràng buộc trong lambda calculus

Khái niệm scope có dạng hình thức trong **lambda calculus**:

\[
M ::= x \mid (M\,N) \mid (\lambda x.M).
\]

Một lambda `λx.M` **ràng buộc** những lần xuất hiện thích hợp của `x` trong thân `M`. Một lần xuất hiện không được lambda nào bao quanh ràng buộc là **biến tự do**.

Ví dụ:

~~~text
λx.x             -- x bị ràng buộc
λx.x y           -- x bị ràng buộc, y tự do
λx.λy.x y        -- x và y đều bị ràng buộc
λx.λx.x          -- x trong cùng do λx trong cùng ràng buộc
(λx.x) y         -- y tự do trong toàn biểu thức
~~~

Tập biến tự do được xác định bằng:

\[
\begin{aligned}
FV(x) &= \{x\},\\
FV(M\,N) &= FV(M)\cup FV(N),\\
FV(\lambda x.M) &= FV(M)\setminus\{x\}.
\end{aligned}
\]

Ví dụ:

\[
FV(\lambda x.x\,y)=\{y\}.
\]

Trong chương trình thực tế, một tên **tự do trong thân hàm nhỏ** có thể được tìm thấy ở **môi trường bao ngoài**; nó không nhất thiết là tên chưa định nghĩa trong cả chương trình.

### 9.1. Beta-reduction cần tôn trọng lexical binding

Quy tắc rút gọn:

\[
(\lambda x.M)\,N \longrightarrow_\beta M[x:=N],
\]

với **phép thế tránh bắt biến** (*capture-avoiding substitution*). Nếu thế ngây thơ làm một biến tự do trong đối số bị lambda ở thân hàm bắt giữ, kết quả sai.

~~~text
(λx.λy.x) y
  -- KHÔNG được rút thành λy.y, vì y tự do bị bắt.

≡α (λx.λz.x) y
→β λz.y
~~~

**Alpha-conversion** đổi tên biến bị ràng buộc từ `y` thành tên mới `z` trước khi thế. Phạm vi và liên kết tên phải được bảo toàn; chỉ đổi một ký hiệu trùng nhau mà không xét phạm vi có thể thay đổi nghĩa của biểu thức.

### 9.2. Tên khác nhau có thể biểu thị cùng ý nghĩa

~~~text
λx.x  ≡α  λy.y
~~~

Hai biểu thức cùng là hàm đồng nhất. Tên tham số không quan trọng bằng **cấu trúc binding**. Đây là cơ sở để trình biên dịch đổi tên biến cục bộ và để người lập trình refactor tên tham số khi không làm biến tự do bị bắt.

## 10. Phạm vi từ vựng khác vòng đời và call stack

Ba câu hỏi thường bị trộn:

| Câu hỏi | Khái niệm |
| --- | --- |
| Tên `x` trong đoạn mã **tham chiếu binding nào**? | **Scope / lexical name resolution** |
| Giá trị hoặc môi trường cần tồn tại **bao lâu**? | **Lifetime / reachability / garbage collection** |
| Hàm nào đang chạy và sẽ quay về đâu? | **Call stack / execution context** |

Ví dụ closure thoát khỏi lần gọi tạo ra nó:

~~~typescript
function createFormatter(prefix: string) {
  return (name: string): string => `${prefix}: ${name}`;
}

const formatError = createFormatter("ERROR");
console.log(formatError("Không tìm thấy")); // "ERROR: Không tìm thấy"
~~~

Lời gọi `createFormatter` đã kết thúc trước khi `formatError` chạy. Nhưng closure vẫn dùng được binding `prefix` từ môi trường định nghĩa. Vì vậy, không thể đồng nhất **kết thúc một stack frame** với **mọi dữ liệu cục bộ đã lập tức biến mất**.

Runtime có thể giữ lại phần môi trường cần thiết khi closure còn có thể được gọi. Khi không còn tham chiếu khả dụng tới closure và dữ liệu liên quan, bộ thu gom rác có thể giải phóng chúng theo chính sách runtime; người viết mã không cần giả định chính xác vị trí cấp phát.

### 10.1. Lời gọi đệ quy tạo môi trường tham số cho từng lần gọi

~~~typescript
function factorial(n: number): number {
  if (n <= 1) return 1;
  return n * factorial(n - 1);
}

console.log(factorial(4)); // 24
~~~

Mỗi lần gọi có giá trị tham số `n` của riêng nó, trong khi tên `factorial` liên kết tới hàm được khai báo trong phạm vi định nghĩa. Các lời gọi không phải đi tìm `factorial` theo phạm vi của hàm gọi trước đó.

**Đệ quy** có thể tiêu thụ nhiều stack và không dừng nếu thiếu điều kiện cơ sở. Lexical scope giải thích **binding của tên**, không giải quyết tự động bài toán độ sâu stack hoặc tính kết thúc.

## 11. JavaScript: `let`, `const`, `var`, hoisting và TDZ

Cơ chế phạm vi JavaScript hiện đại có những chi tiết dễ tạo lỗi.

### 11.1. `let` và `const` có block scope

~~~typescript
const threshold = 100;

if (threshold > 0) {
  let message = "Hợp lệ";
  const limit = threshold / 2;
  console.log(message, limit); // "Hợp lệ" 50
}

// message và limit không có phạm vi bên ngoài block.
~~~

`let` cho phép **gán lại** binding. `const` không cho phép gán lại binding sau khởi tạo, nhưng như đã thấy, object tham chiếu bởi `const` vẫn có thể bị sửa.

### 11.2. `var` thường có function scope, không có block scope

~~~typescript
function exampleVar() {
  if (true) {
    var message = "seen";
  }
  return message;
}

console.log(exampleVar()); // "seen"
~~~

Ở đây binding `message` thuộc phạm vi **hàm**, không giới hạn trong block `if`. Điều đó khác `let` hoặc `const`.

### 11.3. Temporal dead zone: đã có binding nhưng chưa được khởi tạo

~~~typescript
const value = "outer";

function demonstrate(): string {
  // return value; // ReferenceError nếu gọi trước khi `let value` được khởi tạo
  let value = "inner";
  return value;
}
~~~

Ngay cả trước dòng `let value = "inner"`, khai báo này đã tạo một **binding `value` thuộc phạm vi của hàm/block**. Truy cập nó trước khởi tạo gây **ReferenceError (TDZ)**; JavaScript **không bỏ qua binding trong để lấy `value = "outer"`**.

Trong các file TypeScript, trình kiểm tra kiểu thường cảnh báo kiểu lỗi dùng biến trước khai báo; ví dụ nêu trên để giải thích **ngữ nghĩa JavaScript**, không khuyến khích viết code cố tình truy cập TDZ.

Với `var`, binding được hoist và thường có giá trị ban đầu `undefined` trước câu lệnh gán:

~~~javascript
function exampleHoist() {
  console.log(value); // undefined
  var value = 10;
  return value;
}
~~~

**Hoisting không phải một thuật toán “di chuyển dòng code lên đầu”**. Đây là cách nói về việc binding được thiết lập ở giai đoạn khởi tạo phạm vi; hành vi truy cập trước khởi tạo khác nhau giữa `var`, `let`, `const` và function declaration.

### 11.4. Closure trong vòng lặp: `var` và `let`

~~~javascript
const oldCallbacks = [];
for (var i = 0; i < 3; i++) {
  oldCallbacks.push(() => i);
}
console.log(oldCallbacks.map(fn => fn())); // [3, 3, 3]

const newCallbacks = [];
for (let j = 0; j < 3; j++) {
  newCallbacks.push(() => j);
}
console.log(newCallbacks.map(fn => fn())); // [0, 1, 2]
~~~

Với `var i`, mọi closure dùng **cùng binding** của `i`, được cập nhật tới 3 sau vòng lặp. Với `let j` trong vòng `for` chuẩn, JavaScript tạo binding **theo từng vòng lặp** cho những callback này, nên mỗi hàm nhìn thấy giá trị riêng.

Không nên giải thích rằng closure `let` “luôn sao chép giá trị”: kết quả này đến từ **ngữ nghĩa tạo binding theo lượt lặp**, một trường hợp cụ thể của phạm vi và môi trường.

## 12. Tra cứu tên biến khác tra cứu thuộc tính object

Hai biểu thức:

~~~typescript
const user = { name: "Lan" };
console.log(user.name);
~~~

thực hiện **hai loại tra cứu khác nhau**:

1. **`user`** được giải quyết bằng quy tắc lexical scope để tìm binding.
2. **`.name`** truy cập thuộc tính của object được giá trị `user` tham chiếu, theo quy tắc property lookup của JavaScript.

Nếu object dùng prototype, lookup thuộc tính có thể lần theo **prototype chain**. Điều này **không phải** lexical scope chain.

~~~javascript
const parent = { role: "reader" };
const child = Object.create(parent);
child.name = "Lan";

console.log(child.name); // "Lan": thuộc tính riêng
console.log(child.role); // "reader": tra qua prototype
~~~

Trong `child.role`, `child` là tên biến được tra trong môi trường từ vựng; `role` là thuộc tính được tra trên object. Việc phân biệt tránh suy luận nhầm khi dùng JavaScript hướng đối tượng và FP trong cùng codebase.

Các tính năng như `with` trong JavaScript cũ hoặc **direct `eval`** có thể làm việc giải quyết tên và tối ưu hóa phức tạp hơn. Không nên dùng chúng làm mô hình mặc định để học lexical scope; trong strict mode, `with` không được cho phép.

## 13. Callback, bất đồng bộ và giá trị “cũ”

Closure rất hữu ích khi truyền callback cho `map`, `filter`, `Promise` hoặc bộ xử lý sự kiện:

~~~typescript
function filterAbove(
  threshold: number,
  values: readonly number[]
): number[] {
  return values.filter((value) => value > threshold);
}

console.log(filterAbove(5, [3, 6, 9])); // [6, 9]
~~~

Callback trong `filter` sử dụng `threshold` của lần gọi `filterAbove`. Nó không đi tìm một binding `threshold` ở trong implementation của `filter` hoặc ở nơi gọi callback.

### 13.1. Biến mutable có thể khiến callback thấy giá trị mới

~~~typescript
let status = "idle";
const reportStatus = () => status;

status = "running";
console.log(reportStatus()); // "running"
~~~

`reportStatus` tra cứu cùng binding `status` đã có lúc định nghĩa. Khi giá trị binding thay đổi, kết quả lúc gọi cũng thay đổi.

Đây là nơi cần phân biệt:

- **Binding** được chọn theo vị trí mã nguồn.
- **Giá trị hiện tại** của binding có thể được thay đổi bởi code có quyền gán.
- **Thời điểm callback chạy** quyết định nó quan sát trạng thái nào, khi trạng thái có thể thay đổi.

### 13.2. “Stale closure” thường là vấn đề môi trường được tạo mới

~~~typescript
function makeMessage(count: number) {
  const message = `Count = ${count}`;
  return () => message;
}

const oldMessage = makeMessage(1);
const newMessage = makeMessage(2);

console.log(oldMessage()); // "Count = 1"
console.log(newMessage()); // "Count = 2"
~~~

Hai closure được tạo trong **hai lần gọi khác nhau**, mỗi lần có binding/giá trị `message` riêng. Nếu ứng dụng giữ lại callback từ lần tạo cũ, nó vẫn tham chiếu tới môi trường cũ. Trong framework có vòng đời render hoặc xử lý sự kiện, hiện tượng này thường được gọi là **stale closure**, nhưng không phải lỗi của lexical scope.

Các giải pháp tùy môi trường gồm truyền dữ liệu mới vào hàm, tạo lại callback đúng thời điểm, quản lý trạng thái qua một nguồn được kiểm soát hoặc dùng API của framework để đọc giá trị cập nhật. Không nên chữa bằng cách gán bừa biến toàn cục, vì sẽ làm mất tính tường minh của phụ thuộc.

## 14. Phạm vi từ vựng không tự đảm bảo hàm thuần

Một hàm có lexical scope vẫn có thể có tác dụng phụ:

~~~typescript
let totalCalls = 0;

function doubleAndCount(value: number): number {
  totalCalls += 1;
  return value * 2;
}

doubleAndCount(3); // trả 6, nhưng thay đổi totalCalls
~~~

Tên `totalCalls` được tra theo lexical scope, nhưng phép gán bên trong là **side effect** đối với trạng thái bên ngoài hàm.

Ngược lại:

~~~typescript
function double(value: number): number {
  return value * 2;
}
~~~

`double` có thể được coi là hàm thuần: cùng đầu vào cho cùng kết quả, không sửa trạng thái bên ngoài. Lexical scope cung cấp **quy tắc tìm tên**, còn **purity** yêu cầu thêm về kết quả và hiệu ứng quan sát được.

### 14.1. Closure với cấu hình bất biến giúp suy luận

~~~typescript
function makeMultiplier(factor: number) {
  return (value: number) => factor * value;
}

const byTen = makeMultiplier(10);

console.log(byTen(2)); // 20
console.log(byTen(2)); // 20
~~~

`factor` là tham số được cung cấp một lần, không bị sửa và chỉ tham gia phép toán thuần. Một closure như vậy rất thuận tiện để dùng với `map`, `reduce`, `compose` hoặc `fmap`.

**Lưu ý:** Nếu factor là một object được lưu ở ngoài và có thể bị sửa, dùng `const config` hoặc `Readonly<T>` không đủ để biến phép tính thành thuần trên toàn thời gian. Cần kiểm soát dữ liệu **được capture** và các đường mutation thực tế.

## 15. Biến phụ thuộc ẩn thành đầu vào tường minh

Một mùi thiết kế phổ biến:

~~~typescript
let currentRate = 10;

function addFee(amount: number): number {
  return amount + amount * currentRate / 100;
}
~~~

Hàm `addFee` phụ thuộc một binding bên ngoài có thể thay đổi. Việc kiểm thử phải quản lý giá trị `currentRate` trước mỗi lần gọi; mã gọi không thấy phụ thuộc này trong chữ ký.

Cách 1 — **truyền phụ thuộc trực tiếp**:

~~~typescript
function addFee(
  amount: number,
  ratePercent: number
): number {
  return amount + amount * ratePercent / 100;
}

console.log(addFee(200, 10)); // 220
~~~

Cách 2 — **tạo hàm chuyên biệt với cấu hình được truyền**:

~~~typescript
function createFeeCalculator(ratePercent: number) {
  return (amount: number): number =>
    amount + amount * ratePercent / 100;
}

const fee10 = createFeeCalculator(10);
console.log(fee10(200)); // 220
~~~

Cả hai giúp phụ thuộc được **cung cấp có chủ đích**. Trong cách 2, closure vẫn sử dụng lexical scope, nhưng `ratePercent` là giá trị của tham số đã truyền khi tạo bộ tính.

**Lựa chọn:** truyền trực tiếp khi phụ thuộc thay đổi theo từng phép gọi; tạo factory khi có nhiều lời gọi dùng cùng một cấu hình và việc nhóm chúng theo một hàm mới giúp API rõ ràng.

### 15.1. Với đồng hồ, ngẫu nhiên hoặc I/O

~~~typescript
// Phụ thuộc ẩn:
function isExpiredHidden(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}

// Lõi thuần:
function isExpired(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}
~~~

Nếu lớp biên gọi `Date.now()` rồi đưa kết quả vào `isExpired`, phép kiểm tra trở nên dễ kiểm thử: cùng `expiresAtMs` và `nowMs` luôn cho cùng kết quả.

Tư duy này cũng áp dụng cho tác dụng phụ được mô hình hóa bằng `IO`, `Task` hay `Effect`: **việc chọn binding theo lexical scope** không đồng nghĩa truy cập tài nguyên ngoài trở thành thuần. Phải tách nguồn dữ liệu và hành động có hiệu ứng theo hợp đồng.

## 16. Case study: factory tính báo giá với lexical environment cố định

Giả sử nghiệp vụ cần tính tổng tiền theo đơn vị nhỏ nhất, thuế suất đã kiểm tra và danh sách sản phẩm. Mục tiêu là tạo một **hàm báo giá** sử dụng cấu hình đã chọn, nhưng không đọc biến thuế suất toàn cục mỗi lần.

~~~typescript
type PricingOptions = Readonly<{
  taxBasisPoints: number;
}>;

type OrderLine = Readonly<{
  quantity: number;
  unitPriceCents: bigint;
}>;

type Quote = Readonly<{
  subtotalCents: bigint;
  taxCents: bigint;
  totalCents: bigint;
}>;

// Tiền điều kiện: taxBasisPoints là số nguyên trong [0, 10000];
// mỗi quantity là số nguyên dương an toàn và unitPriceCents >= 0n.
function createQuoteCalculator(options: PricingOptions) {
  // Chụp giá trị nguyên thủy một cách rõ ràng;
  // không giữ tham chiếu tới object options bên ngoài.
  const taxBasisPoints = options.taxBasisPoints;

  return (lines: readonly OrderLine[]): Quote => {
    const subtotalCents = lines.reduce(
      (sum, line) =>
        sum + line.unitPriceCents * BigInt(line.quantity),
      0n
    );

    // Mô hình làm tròn nửa lên cho số tiền không âm.
    const taxCents = (
      subtotalCents * BigInt(taxBasisPoints) + 5_000n
    ) / 10_000n;

    return {
      subtotalCents,
      taxCents,
      totalCents: subtotalCents + taxCents
    };
  };
}

const options = { taxBasisPoints: 1_000 }; // 10%
const quoteWith10Percent = createQuoteCalculator(options);

const lines: readonly OrderLine[] = [
  { quantity: 2, unitPriceCents: 5_000n },
  { quantity: 1, unitPriceCents: 3_000n }
];

console.log(quoteWith10Percent(lines));
// { subtotalCents: 13000n, taxCents: 1300n, totalCents: 14300n }

options.taxBasisPoints = 2_000;
console.log(quoteWith10Percent(lines));
// Vẫn { subtotalCents: 13000n, taxCents: 1300n, totalCents: 14300n }
~~~

Kết quả **không đổi** vì hàm trả về capture **binding cục bộ `taxBasisPoints`** chứa giá trị primitive đã đọc tại thời điểm tạo. Nó **không** đọc `options.taxBasisPoints` mỗi lần gọi. Nếu cần dùng thuế suất mới, tạo một calculator mới hoặc truyền thuế suất vào mỗi lần tính.

Trong ví dụ, cấu hình và các dòng hàng được giả định đã **validate**. Một ứng dụng thật nên đưa dữ liệu từ JSON/HTTP qua các bước decode và validate, sau đó mới gọi `createQuoteCalculator` và xử lý mã hóa kết quả hoặc ghi database ở lớp biên.

### 16.1. Phiên bản giữ tham chiếu khác về hành vi

~~~typescript
function createLiveCalculator(options: { rate: number }) {
  return (amount: number) => amount * options.rate;
}

const settings = { rate: 2 };
const live = createLiveCalculator(settings);

console.log(live(10)); // 20
settings.rate = 3;
console.log(live(10)); // 30
~~~

Hàm `live` vẫn tuân lexical scope, nhưng môi trường của nó chứa **tham chiếu tới object `options`**, và object ấy bị sửa. **Lexical scope trả lời "tên nào?"**, còn **immutability/purity trả lời "giá trị có đổi và có hiệu ứng không?"**.

### 16.2. Kiểm thử không cần thao tác với toàn cục

~~~typescript
const calculate = createQuoteCalculator({
  taxBasisPoints: 500
});

const simple: readonly OrderLine[] = [
  { quantity: 1, unitPriceCents: 10_000n }
];

console.log(calculate(simple));
// { subtotalCents: 10000n, taxCents: 500n, totalCents: 10500n }
~~~

Không cần sửa cấu hình global, mock hàm đọc đồng hồ hoặc chạy lại server. Đây là một lợi ích thực tế của việc **cung cấp môi trường bằng tham số** và giữ phần tính toán thuần.

## 17. Debug cách tra cứu tên và kiểm thử hành vi

Khi mã có nhiều hàm lồng nhau hoặc callback, áp dụng quy trình:

1. **Khoanh biểu thức đang đọc biến**, ví dụ `return rate * amount`.
2. **Tìm binding cục bộ gần nhất** có tên đó trong phạm vi của hàm.
3. **Đi theo các phạm vi nguồn bao ngoài**, không đi theo chuỗi lời gọi runtime.
4. **Kiểm tra shadowing** và quy tắc khởi tạo (`let`/`const` TDZ, `var`).
5. **Xác định thời điểm closure được tạo** và phạm vi của **lần gọi tạo closure**.
6. **Kiểm tra binding hoặc object liên quan có bị sửa** trước thời điểm callback chạy không.
7. **Phân biệt tên biến với thuộc tính** (`config` so với `config.rate`) và với `this`.
8. **Kiểm thử cả kết quả lẫn trạng thái quan sát được** nếu code có mutation/hiệu ứng.

Ví dụ suy luận:

~~~typescript
const x = 1;

function build(x: number) {
  const y = x * 2;

  return function calc(z: number) {
    const x = z + 1;
    return x + y;
  };
}

const f = build(3);
console.log(f(4)); // 11
~~~

Giải thích:

- `build(3)` tạo binding tham số `x = 3`, suy ra `y = 6`.
- `calc(4)` tạo tham số `z = 4` và binding **mới** `x = 5`.
- Trong `return x + y`, `x` được tìm thấy ở phạm vi `calc` nên bằng 5; `y` được tìm ở môi trường bao ngoài của **lần gọi `build(3)`**, nên bằng 6.
- Kết quả **11**; biến `x = 1` ở module không được sử dụng trong phép cộng.

### 17.1. Kiểm thử tính ổn định và độc lập của các closure

~~~typescript
const plus1 = makeAdder(1);
const plus10 = makeAdder(10);

console.assert(plus1(5) === 6);
console.assert(plus10(5) === 15);
console.assert(plus1(5) === 6);
~~~

Các lời gọi trong ví dụ có cùng đầu vào tới mỗi closure và cho cùng đầu ra. Nếu closure cập nhật biến ngoài, các kiểm thử phải xét cả việc **thay đổi trạng thái**. Đừng dùng riêng việc thấy `console.assert` thành công để chứng minh một hàm bất kỳ là thuần trong mọi điều kiện.

## 18. Giới hạn thực tế: bộ nhớ, bảo mật và thiết kế module

### 18.1. Giữ closure quá lâu có thể giữ dữ liệu quá lâu

~~~typescript
function createHandler(largeData: readonly number[]) {
  const total = largeData.reduce((a, b) => a + b, 0);
  return () => total;
}
~~~

Hàm được trả về chỉ cần `total` khi gọi, nên một trình biên dịch/runtime tối ưu **có thể** không cần giữ toàn bộ `largeData`. Nhưng không nên mặc định một runtime sẽ tối ưu mọi closure theo đúng cách mong đợi. Nếu callback giữ tham chiếu tới object lớn hoặc listener không được gỡ, dữ liệu liên quan có thể tồn tại lâu hơn cần thiết.

Với hệ thống có cache hoặc sự kiện, nên:

- Tránh capture toàn bộ request, database client hoặc mảng lớn khi chỉ cần một giá trị nhỏ.
- Tháo đăng ký callback/listener khi không còn cần dùng.
- Dùng profiling để xác nhận việc giữ bộ nhớ trong runtime thực tế.
- Không dựa vào closure như công cụ tự động bảo đảm rò rỉ bộ nhớ sẽ không xảy ra.

### 18.2. Closure không tự tạo ranh giới bảo mật

~~~typescript
function createChecker(secret: string) {
  return (guess: string): boolean => guess === secret;
}
~~~

`secret` không được xuất trực tiếp từ chữ ký hàm, nhưng **ẩn trong closure không phải là một bảo đảm bảo mật tuyệt đối**. Mã trong cùng môi trường có thể quan sát hành vi, và việc đặt bí mật ở client hoặc code không tin cậy là sai mô hình bảo vệ. Bảo mật cần phân quyền, lưu giữ bí mật ở phía thích hợp, giới hạn truy cập và các thuật toán so sánh/xác thực phù hợp.

### 18.3. Không lạm dụng tên toàn cục

Một module có thể import các hằng và hàm thuần chung. Nhưng nếu phụ thuộc vào **biến module có thể sửa** ở khắp nơi, lời gọi hàm trở nên khó kiểm thử và phụ thuộc thứ tự chạy.

Một thiết kế cân bằng là:

- Dùng **constant bất biến rõ ràng** cho giá trị thực sự chung.
- Truyền **dữ liệu thay đổi theo yêu cầu** thành tham số.
- Dùng closure factory để cấu hình nhóm hàm cần chung một giá trị.
- Giữ **I/O, nguồn ngẫu nhiên, đồng hồ, logger** tại biên hoặc phụ thuộc được khai báo tường minh.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Hàm được gọi ở đâu thì dùng biến ở đó.” | Lexical scope tra theo **phạm vi định nghĩa**, không theo phạm vi của caller. |
| “Có binding bên trong chưa khởi tạo thì tìm tên bên ngoài.” | TDZ chặn truy cập binding trong; không tự fallback ra ngoài. |
| “Shadowing đã sửa hoặc xóa biến ngoài.” | Hai khai báo ở phạm vi khác nhau là **hai binding khác nhau**. |
| “Closure luôn sao chép mọi giá trị tại lúc tạo.” | Closure giữ liên kết tới môi trường/binding cần thiết; `let` và thuộc tính object có thể thay đổi. |
| “`const obj` nghĩa là `obj.value` không thể sửa.” | `const` cấm gán lại binding; object vẫn có thể mutate. |
| “Lexical scope làm hàm tự động thuần.” | Một hàm vẫn có thể sửa biến ngoài, đọc I/O hoặc thời gian. |
| “Một hàm cục bộ hết scope là closure không còn truy cập được.” | Closure có thể giữ môi trường cần thiết sau khi hàm tạo nó đã trả về. |
| “Scope chain giống prototype chain.” | Một bên giải tên lexical, bên kia tra thuộc tính trên object. |
| “`this` trong mọi function đều có lexical binding như biến thường.” | `this` của hàm thường có quy tắc riêng; arrow function dùng `this` từ môi trường bao ngoài. |
| “`var` trong `if` là biến chỉ dùng trong block.” | `var` là function-scoped trong ví dụ thông thường. |
| “Hàm bậc cao làm callback dùng biến của hàm gọi callback.” | Callback vẫn dùng lexical environment của nơi nó được tạo. |
| “Binding scope và vòng đời stack là một.” | Closure có thể giữ môi trường dù stack frame của hàm tạo đã kết thúc. |
| “`return f` từ hàm bao ngoài luôn gây memory leak.” | Dữ liệu được giữ tới khi còn reachable; chỉ giữ quá nhiều/không giải phóng tham chiếu mới có thể thành vấn đề. |

## 20. Bài tập thực hành có lời giải

### Bài 1 — Hàm dùng tên ở nơi nào?

~~~typescript
const value = 10;

function read(): number {
  return value;
}

function caller(): number {
  const value = 100;
  return read();
}

console.log(caller());
~~~

**Đáp án:** `10`. `read` được định nghĩa ở phạm vi nơi `value` là 10; `value = 100` trong `caller` không thay đổi binding mà `read` tra cứu.

### Bài 2 — Shadowing nhiều lớp

~~~typescript
const x = 1;

function outer(x: number) {
  return (y: number) => {
    const x = y * 2;
    return x + y;
  };
}

console.log(outer(10)(3));
~~~

**Đáp án:** `9`. Trong arrow function, `x` cục bộ bằng `3 * 2 = 6` và `y = 3`; các binding `x = 10` ở `outer` và `x = 1` ở module đều bị che khuất ở biểu thức cộng.

### Bài 3 — Closure có giá trị riêng

~~~typescript
function makePower(exponent: number) {
  return (base: number) => base ** exponent;
}

const squared = makePower(2);
const cubed = makePower(3);

console.log(squared(3), cubed(3));
~~~

**Đáp án:** `9 27`. Hai closure được tạo trong hai lời gọi khác nhau, mỗi cái truy cập binding `exponent` của lần gọi tạo nó.

### Bài 4 — Closure với `let` thay đổi

~~~typescript
function makeReaders() {
  let x = 0;
  return {
    read: () => x,
    increase: () => { x += 1; }
  };
}

const state = makeReaders();
console.log(state.read());
state.increase();
console.log(state.read());
~~~

**Đáp án:** `0`, rồi `1`. Hai closure cùng truy cập một binding `x`; `increase` sửa binding đó. `read` không trả snapshot lúc tạo.

### Bài 5 — `var` và `let` trong vòng lặp

Vì sao sau vòng `for` các callback capture `var i` đều có thể trả 3, còn callback capture `let j` lần lượt trả 0, 1, 2?

**Gợi ý lời giải:** `var i` có một binding function-scoped được cập nhật qua các lần lặp. Với dạng vòng `for (let j = ...)`, JavaScript tạo binding riêng theo lượt lặp, nên mỗi closure tham chiếu một môi trường khác nhau.

### Bài 6 — TDZ không đi ra biến ngoài

~~~javascript
const title = "outside";

function printTitle() {
  console.log(title);
  let title = "inside";
}
~~~

**Đáp án:** Gọi `printTitle()` gây **ReferenceError** do truy cập lexical binding `title` bên trong **trước khi khởi tạo**. Dù có `title = "outside"` ở ngoài, name resolution không bỏ qua binding trong.

### Bài 7 — Haskell và phạm vi định nghĩa

~~~haskell
result =
  let x = 4
      f y = x * y
  in let x = 100
     in f 3
~~~

**Đáp án:** `12`. `f` dùng `x = 4` ở phạm vi định nghĩa. `x = 100` được khai báo ở phạm vi trong nơi gọi `f 3`, không làm đổi binding của `f`.

### Bài 8 — Phân biệt `map` và mutation ẩn

~~~typescript
let offset = 1;
const addOffset = (x: number) => x + offset;
const values = [1, 2];

const a = values.map(addOffset);
offset = 10;
const b = values.map(addOffset);
~~~

**Đáp án:** `a = [2,3]`, `b = [11,12]`. Callback dùng một binding `offset` ở ngoài có thể đổi giá trị. Bản thân `Array.map` không tạo ra sự không thuần; **phụ thuộc mutable được closure sử dụng** gây kết quả thay đổi giữa hai lần gọi.

Để có phép biến đổi ổn định, có thể dùng:

~~~typescript
const addWith = (offset: number) =>
  (x: number) => x + offset;

const stable = values.map(addWith(1)); // [2,3]
~~~

### Bài 9 — Tách hàm thuần khỏi đồng hồ

Hàm `checkExpiry(expiresAt)` gọi `Date.now()` bên trong. Hãy viết lại để kết quả dự đoán được khi kiểm thử.

**Lời giải:**

~~~typescript
const isExpired = (expiresAtMs: number, nowMs: number) =>
  nowMs >= expiresAtMs;

console.log(isExpired(1_000, 999));   // false
console.log(isExpired(1_000, 1_000)); // true
~~~

Lớp biên có thể gọi `Date.now()` rồi truyền thời điểm vào `isExpired`. Như vậy môi trường thay đổi được đưa vào **đối số tường minh**.

### Bài 10 — Phân biệt binding và thuộc tính

~~~typescript
const settings = { rate: 2 };
const calculate = (x: number) => x * settings.rate;

settings.rate = 4;
console.log(calculate(3));
~~~

**Đáp án:** `12`. Tên `settings` vẫn trỏ tới binding lexical cũ; nhưng object mà binding tham chiếu đã bị sửa thuộc tính `rate` từ 2 thành 4.

Nếu muốn calculator sử dụng giá trị cố định lúc tạo, hãy đọc `rate` thành một **tham số hoặc binding primitive** trong factory:

~~~typescript
const makeCalculator = (rate: number) =>
  (x: number) => x * rate;

const fixed = makeCalculator(settings.rate);
console.log(fixed(3)); // 12 với rate được truyền là 4
~~~

## 21. Checklist khi suy luận về một tên biến

Trước khi kết luận một hàm sẽ dùng giá trị nào, hãy kiểm tra:

1. **Tên được khai báo ở đâu?** Xác định declaration và binding, không chỉ nhìn nơi gọi.
2. **Có binding cùng tên trong phạm vi gần hơn không?** Nếu có, nó shadow binding ngoài.
3. **Các phạm vi được lồng thế nào trong mã nguồn?** Đi theo lexical parent, không đi theo call stack.
4. **Binding đã được khởi tạo chưa?** Xét TDZ và khác biệt giữa `let`/`const`/`var` theo ngôn ngữ.
5. **Hàm có phải closure được trả về hoặc truyền đi không?** Xác định lần gọi đã tạo môi trường của nó.
6. **Binding có thể được gán lại không?** `let`, trạng thái module hoặc object có thể mutate.
7. **Truy cập đang là tên biến, thuộc tính object hay `this`?** Chúng có quy tắc khác nhau.
8. **Có sự thay đổi thời điểm gọi callback không?** Môi trường hoặc object liên quan đã đổi trước khi callback chạy chưa?
9. **Có thể biến phụ thuộc thành tham số tường minh không?** Đặc biệt với đồng hồ, config có thể sửa, random và I/O.
10. **Thiết kế đã giúp kiểm thử tính thuần và hành vi không?** Cùng đầu vào/điều kiện có cho kết quả và trạng thái đúng như mong đợi không?

**Lexical scope** giải thích một sự thật đơn giản nhưng sâu sắc: **tên biến được tra theo cấu trúc nơi mã được viết**, không chạy theo nơi hàm được gọi. Từ quy tắc đó, ta hiểu được shadowing, closure, currying, hợp thành hàm và việc các callback giữ môi trường qua thời gian. Đồng thời, cần nhớ **scope không đồng nghĩa với immutability hay purity**: một closure có thể dùng đúng binding lexical nhưng quan sát giá trị đang thay đổi. Thiết kế FP hiệu quả là **kiểm soát những phụ thuộc được capture**, đưa môi trường thay đổi thành đầu vào tường minh và cô lập các hiệu ứng ở ranh giới phù hợp.
