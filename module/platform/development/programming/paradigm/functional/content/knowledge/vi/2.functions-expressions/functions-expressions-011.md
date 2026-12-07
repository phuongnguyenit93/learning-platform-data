# Giá trị hàm, danh tính đối tượng và ý nghĩa của so sánh hàm

Trong lập trình hàm, **hàm là giá trị**: có thể gán cho biến, truyền làm đối số, lưu trong cấu trúc dữ liệu hoặc trả về từ một hàm khác. Nhưng «hàm là giá trị» không có nghĩa hai hàm viết giống nhau sẽ được ngôn ngữ coi là cùng một đối tượng, cũng không có nghĩa so sánh hai hàm bằng `===` cho biết chúng tính toán giống nhau.

Trong JavaScript/TypeScript, hàm còn là **đối tượng có danh tính tham chiếu** (*object identity*). Hai closure có thể trả cùng kết quả cho mọi đầu vào mà vẫn khác tham chiếu; ngược lại, một hàm giữ nguyên tham chiếu nhưng đọc trạng thái mutable có thể cho kết quả khác ở các thời điểm khác nhau. Hiểu rõ hai tầng ý nghĩa này là điều kiện để thiết kế API hàm bậc cao, memoization, callback, subscription và các phép biến đổi đại số an toàn.

Bài thuộc chương **Hàm và biểu thức** trong module `FUNCTIONAL_PROGRAMMING`. Nội dung gắn với tư duy hàm thuần (*pure function*), dữ liệu bất biến, hợp thành, tác dụng phụ và cách suy luận về Functor/Monad ở mức mô hình ngôn ngữ.

> **Quy ước:** Các đoạn mã TypeScript là ví dụ nhỏ, thường có thể chạy độc lập; khi nhiều đoạn cùng khai báo tên biến, hãy hiểu chúng là những phạm vi minh họa riêng. Những phép so sánh `===` trong bài nói về ngữ nghĩa JavaScript, không phải phép chứng minh tương đương toán học.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **hàm là giá trị hạng nhất** (*first-class value*) và phân biệt thân hàm, đối tượng hàm, lời gọi hàm.
2. Dự đoán kết quả `===` và `Object.is` khi so sánh hai biến hàm, hai biểu thức tạo closure, các hàm `bind` và các phương thức.
3. Phân biệt **đồng nhất tham chiếu** (*referential identity*), **tương đương theo kết quả** (*extensional equivalence*) và **tương đương quan sát được** (*observational equivalence*).
4. Hiểu vì sao **cùng tham chiếu không bảo đảm cùng kết quả theo thời gian**, và **khác tham chiếu không chứng minh hai hàm khác nghĩa**.
5. Vận dụng danh tính hàm để quản lý callback, unsubscribe, cache bằng `Map`/`WeakMap` và nhận biết lỗi do tạo lại hàm.
6. Biết giới hạn của so sánh chuỗi mã nguồn và kiểm thử hữu hạn; diễn giải đúng các luật Functor/Monad khi hai vế trả hàm hoặc đối tượng mới.

## 2. Hàm là một giá trị: không chỉ là cú pháp gọi

Trong lập trình mệnh lệnh, ta có thể quen xem hàm là «đoạn code được chạy». Trong lập trình hàm, cần bổ sung một góc nhìn: **hàm có thể được truyền đi như dữ liệu**.

~~~ts
type Unary = (value: number) => number;

const double: Unary = n => n * 2;
const increment: Unary = n => n + 1;

// Gán một giá trị hàm cho biến khác.
const operation: Unary = double;

// Truyền hàm làm đối số.
function apply(value: number, f: Unary): number {
  return f(value);
}

apply(5, double);    // 10
apply(5, increment); // 6

// Lưu các hàm trong danh sách.
const transformations: readonly Unary[] = [double, increment];
transformations.map(fn => fn(5)); // [10, 6]
~~~

`double` và `increment` là **giá trị hàm**. Biểu thức `double(5)` là **lời gọi** hàm với đối số `5` và có kết quả `10`. Không nhầm hai thao tác:

~~~ts
const f = double;    // Tham chiếu đến hàm, không gọi.
const value = double(5); // Gọi hàm, nhận số 10.
~~~

Đây là nền tảng của **hàm bậc cao** (*higher-order function*) — hàm nhận hàm hoặc trả hàm. Các toán tử `map`, `filter`, `reduce` và `flatMap` đều dựa trên khả năng truyền hàm như giá trị.

### Hàm cũng có thể được trả về

~~~ts
function makeAdder(offset: number): (value: number) => number {
  return value => value + offset;
}

const add3 = makeAdder(3);
const add10 = makeAdder(10);

add3(4);  // 7
add10(4); // 14
~~~

`makeAdder` không trả về một con số mà trả về **một giá trị có thể được gọi**. Hàm trả về ghi nhớ tham số `offset` thông qua **closure**, dù lời gọi `makeAdder` đã kết thúc. Danh tính của các hàm được tạo ra sẽ là trọng tâm của các mục tiếp theo.

## 3. Trong JavaScript, hàm là đối tượng có danh tính

Đối với các giá trị nguyên thủy như số hoặc chuỗi, toán tử `===` so sánh theo quy tắc dành cho giá trị nguyên thủy. Đối với **đối tượng**, bao gồm hàm, `===` chủ yếu hỏi: *hai biến có trỏ đến cùng một đối tượng không?*

~~~ts
const first = (n: number) => n + 1;
const alias = first;
const second = (n: number) => n + 1;

console.assert(first === alias);  // true: cùng object hàm.
console.assert(first !== second); // true: hai object hàm khác nhau.

console.assert(first(10) === second(10)); // true: cùng kết quả 11.
~~~

**Điểm quan trọng:** Hai biểu thức `n => n + 1` giống hệt nhau về mặt chữ viết nhưng khi được đánh giá riêng đã tạo **hai đối tượng hàm riêng**. `===` không phân tích thân hàm, không thử đầu vào và không chứng minh hai phép tính có cùng ý nghĩa.

### Alias không tạo hàm mới

~~~ts
function square(n: number): number {
  return n * n;
}

const refA = square;
const refB = square;
console.assert(refA === refB); // true
~~~

Hai biến nhận **cùng giá trị hàm đã tồn tại**. Từ khóa `function` so với cú pháp `=>` không phải tiêu chí quyết định bằng nhau; điều quyết định ở đây là **có tạo đối tượng mới hay chỉ truyền tham chiếu hiện có**.

### Hai đối tượng thông thường cũng có quy tắc tương tự

~~~ts
const a = { value: 1 };
const b = { value: 1 };
const c = a;

console.assert(a !== b); // true: hai object.
console.assert(a === c); // true: cùng object.
~~~

Hàm là một trường hợp của nguyên lý **danh tính đối tượng** này, với khả năng được gọi bổ sung.

## 4. Cùng một biểu thức hàm có thể tạo nhiều đối tượng

Hãy xét nơi **biểu thức tạo hàm** được đánh giá:

~~~ts
function makeMultiplier(factor: number) {
  return (n: number): number => n * factor;
}

const times2a = makeMultiplier(2);
const times2b = makeMultiplier(2);
const times3 = makeMultiplier(3);

console.assert(times2a !== times2b);
console.assert(times2a(5) === times2b(5)); // 10
console.assert(times2a(5) !== times3(5));  // 10 khác 15
~~~

Mỗi lần gọi `makeMultiplier` đều đánh giá biểu thức `n => n * factor` trong một môi trường lexical mới và tạo một giá trị hàm mới. Hai closure có thể giữ cùng giá trị `factor = 2` nhưng vẫn **khác danh tính**.

~~~ts
const callbacks = [1, 2, 3].map(
  number => () => number
);

callbacks[0](); // 1
callbacks[1](); // 2
callbacks[2](); // 3

console.assert(callbacks[0] !== callbacks[1]);
~~~

Mỗi phần tử chứa một hàm mới, ghi nhớ `number` của lần chạy callback tương ứng. Đây là cách rất hữu ích để biểu diễn phép tính trì hoãn, nhưng cũng giải thích vì sao việc dựng lại callback liên tục có thể làm thay đổi kết quả so sánh tham chiếu.

**Phân biệt:**

| Biểu thức | Ý nghĩa | Tạo hàm mới? |
|---|---|---|
| `const g = f` | Sao chép tham chiếu của giá trị hàm `f` | Không |
| `const g = (x) => f(x)` | Tạo hàm bọc gọi `f` | Có |
| `const g = makeAdder(3)` | Gọi factory trả closure | Thường có trong ví dụ này |
| `const g = f.bind(obj)` | Tạo hàm đã liên kết receiver/đối số | Có |
| `const g = obj.method` | Đọc thuộc tính chứa giá trị hàm | Không, nếu getter không tự tạo hàm |

Một **function declaration** ở cấp một phạm vi cũng tạo binding ổn định tới giá trị hàm trong phạm vi đó. Nhưng nếu khai báo nằm **bên trong một lần gọi hàm tạo factory**, mỗi lần gọi factory có thể có môi trường và giá trị hàm riêng. Không nên kết luận «hàm có tên thì luôn là singleton toàn chương trình».

## 5. Các toán tử so sánh hàm thực sự kiểm tra điều gì?

Trong JavaScript, những lựa chọn thường thấy là `===`, `!==`, `Object.is` và `==`.

~~~ts
const f = (x: number) => x * 2;
const same = f;
const g = (x: number) => x * 2;

console.assert(f === same);
console.assert(Object.is(f, same));

console.assert(f !== g);
console.assert(!Object.is(f, g));
~~~

Với **hai giá trị thực sự là đối tượng hàm**, `===` và `Object.is` kiểm tra cùng quan hệ danh tính. Sự khác nhau nổi tiếng giữa `Object.is` và `===` liên quan tới các giá trị số như `NaN` và `+0`/`-0`, không phải khả năng so sánh nội dung hai hàm:

~~~ts
console.assert(NaN !== NaN);
console.assert(Object.is(NaN, NaN));

console.assert(+0 === -0);
console.assert(!Object.is(+0, -0));
~~~

`==` không giúp so sánh ý nghĩa hai hàm. Khi cả hai vế là đối tượng, nó cũng kiểm tra danh tính; khi khác kiểu, toán tử này còn có các quy tắc ép kiểu khó đọc. **Nên dùng `===`** khi mục tiêu thực sự là kiểm tra cùng tham chiếu.

### Câu hỏi không được trả lời bởi ===

`f === g` **không** trả lời:

- `f(x)` và `g(x)` có bằng nhau cho mọi `x` không?
- Hai hàm có tác dụng phụ giống nhau không?
- Hai lời gọi có cùng ném lỗi hoặc cùng kết thúc không?
- Hai hàm có cùng chi phí chạy, số lượt gọi I/O hoặc thứ tự log không?
- Mã nguồn hai hàm có giống nhau không?

Nó chỉ cho biết hai giá trị hiện được so sánh có **cùng danh tính đối tượng hàm** hay không.

## 6. Ba mức «bằng nhau» cần phân biệt

Khi nói «hai hàm bằng nhau», hãy xác định tiêu chuẩn trước.

### Mức 1 — Đồng nhất tham chiếu (*referential identity*)

\[
f \equiv_{\mathrm{ref}} g
\quad\Longleftrightarrow\quad
\text{f và g tham chiếu cùng đối tượng hàm}.
\]

Kiểm tra bằng `f === g` trong JavaScript. Đây là quan hệ **có thể tính trực tiếp tại runtime**, hữu ích khi quản lý callback, key của `Map` hoặc memoization dựa vào tham chiếu.

### Mức 2 — Tương đương theo kết quả (*extensional equivalence*)

Với hai hàm thuần, toàn phần \(f,g:A\to B\) và một quan hệ bằng nhau đã chọn trên \(B\):

\[
f \equiv_{\mathrm{ext}} g
\quad\Longleftrightarrow\quad
\forall x\in A,\ f(x)=g(x).
\]

Hai hàm khác object có thể tương đương theo kết quả:

~~~ts
const plusOne = (x: number) => x + 1;
const successor = (x: number) => 1 + x;

console.assert(plusOne !== successor);
console.assert(plusOne(5) === successor(5));
~~~

**Cảnh báo:** Một ví dụ `x = 5` chưa chứng minh hai hàm trên có cùng kết quả với **mọi** đầu vào JavaScript. Trên miền toán học số nguyên chính xác, phép cộng giao hoán cho ta lập luận; khi đưa sang kiểu `number` IEEE 754, cần xem các trường hợp như `NaN`, vô cực, `-0` và quan hệ bằng nhau mong muốn. Chỉ nên phát biểu tính tương đương trên **miền đã xác định**.

### Mức 3 — Tương đương quan sát được (*observational equivalence*)

Hai phép tính được coi là tương đương quan sát được nếu trong **ngữ cảnh và mô hình quan sát đã quy định**, việc thay thế phép tính này bằng phép tính kia không tạo khác biệt mà người dùng hay hệ thống có thể quan sát.

Quan sát có thể gồm kết quả, exception, log, trạng thái bị sửa, I/O, thứ tự sự kiện hoặc khả năng kết thúc:

~~~ts
const quiet = (n: number): number => n * 2;
const noisy = (n: number): number => {
  console.log("Đang nhân đôi");
  return n * 2;
};

quiet(4); // 8, không log.
noisy(4); // 8, có log.
~~~

Theo **giá trị số trả về**, hai hàm giống nhau cho các đầu vào số phù hợp. Nhưng nếu tính cả console log vào hành vi quan sát, chúng **không tương đương**.

### Bảng tổng kết

| Tiêu chí | Hỏi điều gì? | Có thể kết luận từ `===` không? |
|---|---|---|
| Đồng nhất tham chiếu | Hai biến trỏ cùng một hàm object? | **Có** |
| Cùng kết quả với mọi đầu vào | Hai phép tính có cùng đầu ra trên toàn miền? | **Không** |
| Cùng hành vi quan sát | Kết quả, lỗi và hiệu ứng có tương đương theo mô hình? | **Không** |
| Cùng kiểu TypeScript | Hai hàm có chữ ký tương thích? | **Không**; kiểu là câu hỏi riêng |

Vì vậy, trong bài toán thiết kế và kiểm thử, nên tránh dùng câu «hai hàm bằng nhau» mà không chỉ rõ **bằng nhau theo nghĩa nào**.

## 7. Closure giúp giữ môi trường, không đảm bảo bất biến

Một closure không chỉ mang thân hàm mà còn được liên kết tới **môi trường lexical** nơi nó được tạo. Môi trường đó có thể chứa giá trị bất biến **hoặc trạng thái thay đổi**.

~~~ts
function makeFixedAdder(offset: number) {
  return (n: number) => n + offset;
}

const add7 = makeFixedAdder(7);
console.assert(add7(3) === 10);
console.assert(add7(3) === 10);
~~~

Nếu `offset` không bị sửa và phép tính không có hiệu ứng, hàm trả về cho cùng kết quả trên cùng đầu vào. Nhưng closure sau cũng hợp lệ về cú pháp:

~~~ts
function makeCounter() {
  let count = 0;
  return () => {
    count += 1;
    return count;
  };
}

const counter = makeCounter();
const alias = counter;

console.assert(counter === alias); // true
console.assert(counter() === 1);
console.assert(alias() === 2);
console.assert(counter() === 3);
~~~

**Cùng đối tượng hàm** nhưng kết quả đổi vì nó có **trạng thái ẩn**. Danh tính tham chiếu không kéo theo tính thuần (*purity*) hoặc tính ổn định của kết quả.

### Closure giữ binding, không phải ảnh chụp giá trị

~~~ts
let multiplier = 2;
const multiply = (n: number) => n * multiplier;
const sameMultiply = multiply;

console.assert(multiply === sameMultiply);
console.assert(multiply(5) === 10);

multiplier = 4;
console.assert(sameMultiply(5) === 20);
~~~

Giá trị hàm không đổi tham chiếu, nhưng nội dung của biến được đọc đã thay đổi. Với object, `const` cũng chỉ làm **binding không được gán lại**, không tự làm object bất biến:

~~~ts
const config = { multiplier: 2 };
const calculate = (n: number) => n * config.multiplier;

config.multiplier = 4;
console.assert(calculate(5) === 20);
~~~

**Thiết kế theo phong cách hàm:** nếu muốn một closure thuần, hãy giữ các giá trị bị capture bất biến theo nghĩa thực tế hoặc truyền giá trị phụ thuộc làm tham số tường minh. Điều này quan trọng hơn chuyện tham chiếu hàm có thay đổi hay không.

## 8. Hàm có thể mang thuộc tính mutable giống object

JavaScript cho phép gắn thuộc tính lên một đối tượng hàm:

~~~ts
type TaggedFunction = ((n: number) => number) & {
  label: string;
};

const fn = ((n: number) => n + 1) as TaggedFunction;
fn.label = "increment";

const alias = fn;
console.assert(alias === fn);
console.assert(alias.label === "increment");

fn.label = "successor";
console.assert(alias.label === "successor");
~~~

Vậy **hàm là giá trị** nhưng không có nghĩa mọi đối tượng hàm đều bất biến. Có thể sửa thuộc tính object hàm mà không đổi danh tính; thuộc tính còn có thể được quan sát bởi mã khác.

Trong thiết kế functional, thông thường nên **tách metadata và chức năng**:

~~~ts
type Rule = Readonly<{
  id: string;
  run: (value: number) => number;
}>;

const rule: Rule = {
  id: "increment",
  run: n => n + 1
};
~~~

Khi cần biết *quy tắc nghiệp vụ nào* đang được sử dụng, so sánh `rule.id` (theo hợp đồng định danh) thường rõ hơn so sánh hai tham chiếu callback. Tuy nhiên, `id` phải do hệ thống quy định, không được tạo tùy tiện hoặc giả định hai id bằng nhau luôn chứng minh hai implementation có cùng hành vi.

## 9. bind tạo hàm mới, dù cùng nguồn và cùng đối số

Phương thức `Function.prototype.bind` tạo một **đối tượng hàm bound mới**, gắn receiver `this` và có thể gắn sẵn một số đối số:

~~~ts
const counter = {
  base: 10,
  add(this: { base: number }, n: number): number {
    return this.base + n;
  }
};

const bound1 = counter.add.bind(counter);
const bound2 = counter.add.bind(counter);

console.assert(bound1(5) === 15);
console.assert(bound2(5) === 15);
console.assert(bound1 !== bound2);       // Hai hàm bound mới.
console.assert(counter.add === counter.add); // Cùng method object.
~~~

Mỗi lần gọi `bind` đều trả một đối tượng hàm khác, kể cả nếu cùng receiver và cùng đối số gắn trước. Vì vậy, không thể dùng `===` để kết luận hai bound function có ý nghĩa như nhau.

~~~ts
function add(a: number, b: number): number {
  return a + b;
}

const add5a = add.bind(null, 5);
const add5b = add.bind(null, 5);

console.assert(add5a(2) === add5b(2)); // Cùng 7.
console.assert(add5a !== add5b);       // Khác object.
~~~

**Hệ quả thực tế:** nếu đã đăng ký `obj.handler.bind(obj)` làm callback, tạo lại `obj.handler.bind(obj)` để hủy đăng ký sẽ không cung cấp cùng tham chiếu. Hãy giữ kết quả `bind` trong một biến ổn định.

## 10. Phương thức của đối tượng: hàm và receiver là hai thứ

Khi một method nằm trên prototype của class, nhiều instance thường dùng **cùng đối tượng hàm**, nhưng khi gọi qua từng instance, giá trị `this` có thể khác.

~~~ts
class Counter {
  constructor(readonly base: number) {}

  add(n: number): number {
    return this.base + n;
  }
}

const a = new Counter(10);
const b = new Counter(20);

console.assert(a.add === b.add); // true: cùng method trên prototype.
console.assert(a.add(5) === 15);
console.assert(b.add(5) === 25);
~~~

Ở đây, `a.add === b.add` chỉ nói rằng hai truy cập thuộc tính trả **cùng function object**. Nó không nói rằng **hai lời gọi với receiver khác nhau** phải cho cùng kết quả.

Nếu tách method khỏi object:

~~~ts
const standalone = a.add;
// standalone(5) có thể ném TypeError hoặc không có receiver hợp lệ
// khi thân method cố truy cập this.base.

const bound = a.add.bind(a);
console.assert(bound(5) === 15);
~~~

Một lời gọi phương thức bao gồm cả **hàm được gọi và receiver được liên kết theo cách gọi**. Đó là lý do so sánh riêng function object đôi khi không đủ để xác định hành vi của một thao tác.

### Có ngoại lệ: getter tạo hàm mới mỗi lần đọc

~~~ts
const service = {
  get handler() {
    return (n: number) => n + 1;
  }
};

console.assert(service.handler !== service.handler);
~~~

Thuộc tính `handler` là **getter**; mỗi lần truy cập lại đánh giá một biểu thức hàm mới. Vì vậy, câu «`obj.method === obj.method` luôn đúng» là khái quát quá mức — cần biết thuộc tính thực sự trả giá trị hàm đã lưu hay tạo lại giá trị mới.

## 11. So sánh hàm làm khóa Map và Set

`Map` và `Set` trong JavaScript có thể dùng function object như khóa/phần tử. Với khóa là hàm, quan hệ nhận diện là **danh tính đối tượng**, không phải tương đương đầu ra.

~~~ts
type Transform = (n: number) => number;

const first: Transform = n => n + 1;
const second: Transform = n => n + 1;
const alias = first;

const registry = new Map<Transform, string>();
registry.set(first, "first");
registry.set(second, "second");

console.assert(registry.size === 2);
console.assert(registry.get(alias) === "first");
console.assert(registry.get(second) === "second");
~~~

Điều tương tự đúng với `Set`:

~~~ts
const actions = new Set<Transform>();
actions.add(first);
actions.add(alias);
actions.add(second);

console.assert(actions.size === 2);
~~~

Với các primitive, `Map`/`Set` sử dụng quan hệ **SameValueZero** (chẳng hạn `NaN` được xem như cùng khóa); với đối tượng và hàm, chúng vẫn phân biệt **theo tham chiếu**.

`WeakMap` cũng có thể dùng function object làm khóa, hữu ích khi metadata cần gắn với vòng đời của đối tượng mà không giữ khóa sống chỉ vì chính map. Nhưng sự tiện lợi đó không tạo ra cơ chế tự kiểm tra hàm nào tương đương về toán học.

### Khi nào dùng khóa định danh khác?

Nếu ứng dụng muốn lưu một *quy tắc nghiệp vụ* có danh tính ổn định qua các lần khởi tạo callback, hãy tạo ID do miền nghiệp vụ kiểm soát:

~~~ts
type Check = Readonly<{
  id: "min-age" | "verified";
  test: (age: number) => boolean;
}>;

const minAge: Check = {
  id: "min-age",
  test: age => age >= 18
};

const activeRules = new Map<Check["id"], Check>();
activeRules.set(minAge.id, minAge);
~~~

Ở đây, khóa `"min-age"` biểu diễn **danh tính quy tắc theo miền**, không phải danh tính object hàm. Cần có hợp đồng về tính duy nhất, phiên bản và cách xử lý khi nội dung quy tắc thay đổi.

## 12. Lỗi phổ biến: hủy callback bằng một hàm khác

Nhiều API listener yêu cầu truyền **đúng tham chiếu callback đã đăng ký** để gỡ bỏ. Mô hình tối giản:

~~~ts
const listeners = new Set<() => void>();

function makeListener(): () => void {
  return () => console.log("changed");
}

listeners.add(makeListener());
const removedWrong = listeners.delete(makeListener());

console.assert(removedWrong === false);
console.assert(listeners.size === 1);
~~~

Hai lần gọi `makeListener()` trả hai object hàm khác nhau, nên lần `delete` không nhận diện listener cũ.

Cách đúng là giữ tham chiếu:

~~~ts
const listeners = new Set<() => void>();
const handler = () => console.log("changed");

listeners.add(handler);
const removed = listeners.delete(handler);

console.assert(removed === true);
console.assert(listeners.size === 0);
~~~

Trong API trình duyệt như `addEventListener`/`removeEventListener`, ngoài việc giữ cùng tham chiếu callback, còn cần khớp các tham số nhận diện listener theo hợp đồng API (đặc biệt là loại sự kiện và tùy chọn capture). Nếu dùng `AbortSignal` để quản lý đăng ký, hãy bảo đảm vòng đời của tín hiệu phù hợp phạm vi cần lắng nghe.

### Cách tổ chức với factory

~~~ts
function makeSubscription(onUpdate: () => void) {
  const callbacks = new Set<() => void>();

  return {
    subscribe(): () => void {
      callbacks.add(onUpdate);
      return () => {
        callbacks.delete(onUpdate);
      };
    },
    emit(): void {
      callbacks.forEach(callback => callback());
    }
  };
}

const subscription = makeSubscription(() => console.log("update"));
const unsubscribe = subscription.subscribe();
subscription.emit();
unsubscribe();
~~~

API trả hàm `unsubscribe` giúp người dùng **không phải tự tái tạo callback** để gỡ đăng ký. Tuy nhiên, nếu muốn gọi `unsubscribe` nhiều lần thì cần định nghĩa rõ hợp đồng idempotence; trong ví dụ này, `Set.delete` sau lần đầu chỉ trả `false` nên không gây lỗi.

## 13. Danh tính hàm trong memoization và cache

Một cache dùng function object làm khóa có thể phù hợp khi ta muốn lưu kết quả **riêng cho từng hàm**:

~~~ts
type NumericFn = (n: number) => number;

const cache = new WeakMap<NumericFn, Map<number, number>>();

function evaluateCached(fn: NumericFn, input: number): number {
  let values = cache.get(fn);
  if (values === undefined) {
    values = new Map<number, number>();
    cache.set(fn, values);
  }

  if (values.has(input)) {
    return values.get(input)!;
  }

  const output = fn(input);
  values.set(input, output);
  return output;
}

const f = (n: number) => n * n;
const g = (n: number) => n * n;

evaluateCached(f, 3); // Lưu kết quả riêng cho f.
evaluateCached(g, 3); // Không dùng entry của f vì g !== f.
~~~

Việc tách cache theo **tham chiếu hàm** không phải lỗi: hai hàm khác nhau có thể cần không gian cache riêng. Nhưng nếu code liên tục tạo lại hàm tương đương, cache có thể bị **phân mảnh**, giảm tỷ lệ trúng cache.

### Một lỗi nguy hiểm hơn: hàm giữ tham chiếu nhưng thay đổi hành vi

~~~ts
let factor = 2;
const multiply = (n: number) => n * factor;

evaluateCached(multiply, 5); // 10 được cache.
factor = 3;
evaluateCached(multiply, 5); // Vẫn 10 trong cache ở ví dụ trên.
// Nhưng nếu gọi multiply(5) trực tiếp thì kết quả là 15.
~~~

Memoization giả định rằng cùng key mang tới kết quả đủ ổn định. Khi hàm đọc trạng thái mutable, cache theo `(function identity, input)` không phản ánh đầy đủ phụ thuộc và có thể trả dữ liệu lỗi thời.

**Giải pháp thiết kế:** ưu tiên hàm thuần; nếu kết quả thực sự phụ thuộc vào cấu hình hoặc phiên bản, đưa chúng vào **khóa dữ liệu** hoặc đưa vào **tham số** tường minh. Không dùng danh tính hàm như chứng nhận tính thuần.

## 14. Callback ổn định không đồng nghĩa closure có dữ liệu mới nhất

Các hệ thống UI, subscription hoặc scheduler đôi khi so sánh callback theo tham chiếu để biết có cần đăng ký lại hoặc tính lại. Một tham chiếu ổn định có thể giảm công việc dư thừa, nhưng nếu closure đã ghi nhớ một snapshot cũ, nó có thể sử dụng dữ liệu lỗi thời.

~~~ts
function makeMessageHandler(message: string) {
  return () => console.log(message);
}

const oldHandler = makeMessageHandler("phiên bản cũ");
const newHandler = makeMessageHandler("phiên bản mới");

console.assert(oldHandler !== newHandler);
~~~

Nếu giữ `oldHandler` mãi, nó tiếp tục quan sát `message` của lần tạo trước, vì tham số đó thuộc closure cũ. Nếu tạo lại handler mới và đưa vào một cơ chế dựa trên tham chiếu, cơ chế ấy có thể phải hủy/đăng ký hoặc tính lại.

**Đánh đổi:** Một số framework có cơ chế giữ tham chiếu callback ổn định dựa trên danh sách phụ thuộc. Dù dùng framework nào, cần bảo đảm **dữ liệu bị capture được cập nhật khi cần** hoặc chuyển giá trị cần thiết vào **tham số của lần gọi**. Tối ưu danh tính không nên làm sai ý nghĩa hành vi.

~~~ts
// Đẩy dữ liệu thay đổi vào tham số:
const showMessage = (message: string) => console.log(message);

showMessage("phiên bản cũ");
showMessage("phiên bản mới");
~~~

Đây là cách giảm nguy cơ một callback sống lâu hơn dữ liệu mà nó đã capture, nếu hợp đồng gọi cho phép truyền dữ liệu tường minh.

## 15. So sánh kết quả hàm cũng cần chọn quan hệ bằng nhau phù hợp

Một sai lầm khác là nói «hai hàm tương đương nếu trả kết quả `===`». Điều này chỉ đúng khi kiểu đầu ra và quan hệ bằng nhau mong muốn hỗ trợ cách so sánh ấy.

~~~ts
const f = (n: number) => ({ doubled: n * 2 });
const g = (n: number) => ({ doubled: 2 * n });

console.assert(f(3) !== g(3)); // Hai object kết quả khác tham chiếu.
~~~

Nếu muốn so sánh **nội dung object**, cần phép so sánh cấu trúc (*deep equality*) hoặc bộ quan sát thích hợp:

~~~ts
const left = f(3);
const right = g(3);

console.assert(left.doubled === right.doubled); // true
~~~

Với mảng, cần xem độ dài, thứ tự và từng phần tử. Với `Option` hoặc `Result`, cần so sánh nhánh và payload. Với hàm trả về hàm, cần tiếp tục so sánh theo **hành vi trên đầu vào**; so sánh tham chiếu của hai closure mới thường không đủ.

### NaN, âm không và số dấu phẩy động

~~~ts
const sameNaN = (n: number) => Number.NaN;
const anotherNaN = (n: number) => Number.NaN;

console.assert(sameNaN(1) !== anotherNaN(1));
console.assert(Object.is(sameNaN(1), anotherNaN(1)));
~~~

Nếu hợp đồng coi hai kết quả `NaN` là cùng một giá trị quan sát được, `Object.is` phù hợp hơn `===` ở trường hợp này. Nhưng `Object.is(+0, -0)` lại là `false`, trong khi `+0 === -0` là `true`. **Không có một phép so sánh duy nhất tự động đúng cho mọi mô hình dữ liệu.**

## 16. Không thể chứng minh tương đương tổng quát bằng vài test

Giả sử:

~~~ts
const f = (n: number) => Math.abs(n);
const g = (n: number) => n;

for (const n of [0, 1, 2, 10, 100]) {
  console.assert(f(n) === g(n)); // Đều pass.
}

console.assert(f(-3) !== g(-3)); // Phản ví dụ.
~~~

Năm trường hợp dương và không cho thấy hai hàm **trùng kết quả trên tập test**; chúng không chứng minh bằng nhau trên toàn miền số.

Có thể phân biệt ba mức bằng chứng:

1. **Ví dụ cụ thể:** cho thấy biểu thức đúng trên một đầu vào.
2. **Property-based testing:** sinh nhiều đầu vào để tìm phản ví dụ, nhưng thường không bao phủ vô hạn giá trị.
3. **Chứng minh theo cấu trúc/luật:** lập luận cho mọi giá trị trong miền được định nghĩa, với các giả định được nêu rõ.

Với miền hữu hạn rất nhỏ, ta có thể kiểm tra **mọi** đầu vào. Ví dụ, hai hàm Boolean:

~~~ts
type BoolFn = (a: boolean, b: boolean) => boolean;

const impl1: BoolFn = (a, b) => !(a && b);
const impl2: BoolFn = (a, b) => !a || !b;

const bools = [false, true] as const;

for (const a of bools) {
  for (const b of bools) {
    console.assert(impl1(a, b) === impl2(a, b));
  }
}
~~~

Vì miền `boolean × boolean` chỉ có bốn cặp đầu vào, việc kiểm hết bảng chân trị là chứng cứ đầy đủ cho **giá trị Boolean đầu ra** khi hai callback thuần và luôn kết thúc. Nhưng vẫn phải xét tác dụng phụ nếu callback không thuần.

### Giới hạn lý thuyết

Với chương trình tổng quát có thể chứa vòng lặp, đệ quy, ngoại lệ hoặc không kết thúc, bài toán quyết định liệu **hai hàm có hành vi tương đương trên mọi đầu vào** không có thuật toán tổng quát luôn đưa ra đáp án đúng. Đây là một dạng của vấn đề bất khả quyết trong lý thuyết tính toán, liên quan đến bài toán dừng.

Vì vậy, JavaScript **không thể** cung cấp một toán tử `functionDeepEquals(f,g)` có thể quyết định đúng về ngữ nghĩa cho mọi hàm tùy ý. Điều này không ngăn chứng minh cho **các trường hợp cụ thể** hay thiết kế một ngôn ngữ biểu thức có miền hữu hạn để kiểm tra hết.

## 17. Không dùng toString để kết luận hai hàm tương đương

Một ý tưởng nghe có vẻ hợp lý là so sánh mã nguồn:

~~~ts
const f = (x: number) => x + 1;
const g = (x: number) => x + 1;

const sourceLooksSame =
  f.toString() === g.toString();
~~~

Ngay cả khi chuỗi kết quả trùng nhau, ta vẫn không chứng minh được hai hàm có cùng **môi trường bị capture**:

~~~ts
function makeAdder(offset: number) {
  return (x: number) => x + offset;
}

const add1 = makeAdder(1);
const add2 = makeAdder(2);

// Hai closure dùng cùng biểu thức nguồn,
// nhưng phép tính khác nhau do offset khác nhau.
console.assert(add1(5) === 6);
console.assert(add2(5) === 7);
~~~

`Function.prototype.toString` chỉ cung cấp một biểu diễn nguồn theo quy tắc runtime; nó **không xuất nội dung closure**, không bao gồm state bên ngoài và có thể khác nhau khi mã được transpile, minify hoặc dùng native/bound function. Cùng hành vi cũng có thể được viết bằng hai đoạn mã khác nhau.

**Không dùng `toString()` hoặc hash mã nguồn làm phép so sánh ý nghĩa hàm** trong logic nghiệp vụ hay bảo mật.

## 18. TypeScript: chữ ký tương thích không phải danh tính hoặc tương đương

Hệ kiểu giúp nói một hàm **có thể được gọi như thế nào**:

~~~ts
type NumberTransform = (n: number) => number;

const increment: NumberTransform = n => n + 1;
const double: NumberTransform = n => n * 2;

function applyTransform(
  value: number,
  transform: NumberTransform
): number {
  return transform(value);
}

applyTransform(3, increment); // 4
applyTransform(3, double);    // 6
~~~

Cả hai đều có kiểu `NumberTransform`, nhưng **khác công thức** và **khác danh tính đối tượng**. TypeScript kiểm tra chữ ký ở thời điểm biên dịch; các kiểu `type`/`interface` thường bị xóa khi biên dịch sang JavaScript, nên không có cơ chế so sánh nội dung hàm tại runtime chỉ vì hai hàm có cùng kiểu.

Đối với hàm generic:

~~~ts
type Endomorphism<A> = (value: A) => A;

const idNumber: Endomorphism<number> = n => n;
const plusOne: Endomorphism<number> = n => n + 1;
~~~

Cùng kiểu \(A\to A\) không bảo đảm đó là **hàm đồng nhất**. Trong đại số, tên `id` có **luật ngữ nghĩa** \(id(x)=x\), không phải chỉ một chữ ký `A -> A`.

**Ghi nhớ:** kiểu hỗ trợ phát hiện các cách dùng không hợp lệ, còn tính bằng nhau của hai phép tính đòi hỏi **luật, giả định và phép so sánh hành vi** thích hợp.

## 19. Luật Functor và Monad nói về tương đương ngữ nghĩa

Trong lập trình hàm, ta thường gặp các luật đại số như:

\[
\operatorname{map}(id,fa)\equiv fa
\]

và

\[
\operatorname{map}(g,\operatorname{map}(f,fa))
\equiv \operatorname{map}(g\circ f,fa).
\]

Dấu \(\equiv\) ở đây biểu thị **tương đương theo ngữ nghĩa của cấu trúc**, không phải `===` của JavaScript.

~~~ts
const xs = [1, 2, 3];
const id = <T>(value: T): T => value;

const mapped = xs.map(id);

console.assert(mapped !== xs); // Mảng kết quả mới.
console.assert(mapped.join(",") === xs.join(",")); // "1,2,3"
~~~

Trong mô hình danh sách giá trị, hai mảng có cùng nội dung theo cùng thứ tự, nên ví dụ phù hợp với luật identity của List Functor **theo giá trị**. Với kiểu phần tử phức tạp, `join` không phải phép so sánh cấu trúc đủ mạnh; đây chỉ là ví dụ số đơn giản.

Tương tự, Reader Functor biến đổi **hàm đọc môi trường**:

~~~ts
type Reader<R, A> = (env: R) => A;

function mapReader<R, A, B>(
  reader: Reader<R, A>,
  f: (a: A) => B
): Reader<R, B> {
  return env => f(reader(env));
}

const readBase: Reader<{ base: number }, number> =
  env => env.base;

const identity = (n: number) => n;
const mappedReader = mapReader(readBase, identity);

console.assert(mappedReader !== readBase);
console.assert(mappedReader({ base: 8 }) === readBase({ base: 8 }));
~~~

Trong mô hình thuần, luật nói `mappedReader` và `readBase` cho cùng kết quả với **mọi môi trường hợp lệ**, không yêu cầu chúng là cùng object hàm. Một test với `{ base: 8 }` mới chỉ là một minh họa.

### Cùng ý tưởng ở Monad

Luật đồng nhất trái:

\[
\operatorname{flatMap}(\operatorname{pure}(a),f)\equiv f(a)
\]

và luật kết hợp:

\[
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
\equiv
\operatorname{flatMap}(m,\lambda x.\operatorname{flatMap}(f(x),g)).
\]

Khi kết quả là `Option`, `List`, `Reader` hoặc tác vụ có hiệu ứng, **quan hệ tương đương cần được xác định theo từng cấu trúc**. Với tác dụng phụ không được mô hình hóa, hai vế có thể trùng giá trị cuối nhưng khác thứ tự chạy, log hoặc ngoại lệ. Không lấy `===` làm máy chứng minh luật Monad.

## 20. Thiết kế API khi thật sự cần nhận diện «cùng quy tắc»

Nhiều hệ thống muốn trả lời câu hỏi «quy tắc đang chọn có phải quy tắc đã dùng trước đó?». Đây thường là câu hỏi về **danh tính nghiệp vụ**, không phải về phép tính tương đương trên mọi đầu vào.

Thay vì:

~~~ts
const checkAdult = (age: number) => age >= 18;
const anotherCheckAdult = (age: number) => age >= 18;

// Không phải cách nhận diện quy tắc theo ý nghĩa.
console.assert(checkAdult !== anotherCheckAdult);
~~~

hãy mô hình hóa quy tắc như **dữ liệu có tên**:

~~~ts
type AgeRule = Readonly<{
  kind: "minimum-age";
  minimum: number;
}>;

function evaluateRule(rule: AgeRule, age: number): boolean {
  switch (rule.kind) {
    case "minimum-age":
      return age >= rule.minimum;
  }
}

const adultA: AgeRule = {
  kind: "minimum-age",
  minimum: 18
};
const adultB: AgeRule = {
  kind: "minimum-age",
  minimum: 18
};

const sameRuleData =
  adultA.kind === adultB.kind &&
  adultA.minimum === adultB.minimum;

console.assert(sameRuleData); // true
console.assert(evaluateRule(adultA, 20) === true);
~~~

Ở đây, định nghĩa **«cùng quy tắc»** được chọn rõ: cùng `kind` và `minimum`. Ta có thể lưu, serialize, so sánh, version và kiểm thử dữ liệu này. Hàm `evaluateRule` là **bộ diễn giải thuần** trên dữ liệu quy tắc.

Nếu nhiều loại quy tắc:

~~~ts
type AccessRule =
  | Readonly<{ kind: "minimum-age"; minimum: number }>
  | Readonly<{ kind: "verified" }>;

function canAccess(rule: AccessRule, user: {
  readonly age: number;
  readonly verified: boolean;
}): boolean {
  switch (rule.kind) {
    case "minimum-age":
      return user.age >= rule.minimum;
    case "verified":
      return user.verified;
  }
}
~~~

Đây là một mẫu thiết kế **data-oriented/functional**: thay vì so sánh hai callback không thể phân tích, ta so sánh **mô tả bất biến** của hành vi mà miền ứng dụng thật sự quan tâm.

**Giới hạn:** Hai quy tắc dữ liệu khác nhau đôi khi cũng có thể cho cùng kết quả trên toàn miền (ví dụ một điều kiện dư thừa); so sánh cấu trúc vẫn không tự giải quyết tương đương logic tổng quát. Nó chỉ cung cấp **định nghĩa danh tính hữu ích và kiểm soát được**.

## 21. Hiệu năng và vòng đời của giá trị hàm

Tạo closure mới là thao tác thường gặp và bản thân nó không sai. Nhưng danh tính hàm có thể ảnh hưởng hiệu năng khi ứng dụng:

- Dùng callback làm key cache hoặc key subscription.
- Lưu callback lâu dài và giữ cả object lớn bị capture trong closure.
- Tạo hàng nghìn callback mới ở đường chạy nóng mà không cần thiết.
- Dựa vào tham chiếu ổn định để quyết định có tính lại hoặc gửi lại dữ liệu.

Ví dụ closure có thể giữ object không còn được dùng trực tiếp:

~~~ts
function makeReporter(records: readonly string[]) {
  return () => console.log("Số bản ghi:", records.length);
}

const records = Array.from({ length: 100_000 }, (_, i) => String(i));
const reporter = makeReporter(records);
// Khi reporter còn được giữ, closure có thể tiếp tục giữ tham chiếu
// đến records, tùy tối ưu của runtime.
~~~

Trong thiết kế, đừng lưu callback dài hạn hơn nhu cầu hoặc capture nguyên object khi chỉ cần một giá trị nhỏ:

~~~ts
function makeCountReporter(count: number) {
  return () => console.log("Số bản ghi:", count);
}

const smallReporter = makeCountReporter(records.length);
~~~

**Đánh đổi:** không nên tối ưu bằng cách ép mọi callback dùng chung một tham chiếu nếu điều đó khiến dữ liệu bị capture sai hoặc làm luồng điều khiển khó hiểu. Đo hiệu năng thực tế và xác định **đơn vị danh tính nào có ý nghĩa** trước khi tạo cache hoặc cơ chế giữ tham chiếu.

## 22. Các nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
| «Hai hàm viết giống nhau thì `===`» | `===` trên hàm kiểm tra cùng đối tượng, không đọc thân hàm |
| «Hai biến có cùng chữ ký TypeScript là cùng hàm» | Chữ ký nói về cách gọi, không nói về danh tính hay kết quả |
| «`f !== g` chứng minh hai hàm tính khác nhau» | Hai closure khác tham chiếu vẫn có thể tương đương hành vi |
| «`f === g` chứng minh hàm thuần» | Một object hàm có thể đọc state mutable và trả kết quả khác theo thời gian |
| «`Object.is` so sánh sâu các function» | Với object hàm, nó cũng dựa trên danh tính |
| «`bind` không tạo hàm mới nếu đối số giống nhau» | Mỗi lần `bind` tạo một hàm bound mới |
| «`obj.method === obj.method` luôn đúng» | Getter có thể tạo hàm mới mỗi lần đọc |
| «Có thể xóa listener bằng cách tạo lại arrow giống cũ» | Cần giữ đúng tham chiếu callback đã đăng ký |
| «Cache theo function identity luôn đúng» | Hàm có trạng thái ẩn có thể làm cache trả kết quả lỗi thời |
| «Hai hàm pass cùng một số test là bằng nhau» | Test hữu hạn thường chỉ chứng minh trên tập đã thử |
| «So sánh `toString()` là kiểm tra tương đương ngữ nghĩa» | Chuỗi nguồn không chứa đủ môi trường/hiệu ứng |
| «Luật Functor đòi hỏi hai mảng/hàm kết quả phải `===`» | Luật được phát biểu theo tương đương giá trị/ngữ nghĩa |

## 23. Bài tập vận dụng

**Bài 1 — Tham chiếu hay kết quả?**

~~~ts
const f = (x: number) => x + 2;
const g = f;
const h = (x: number) => x + 2;
~~~

Dự đoán `f === g`, `f === h`, `f(3) === h(3)` và giải thích.

**Bài 2 — Closure được tạo lại.** Với `makeAdder(5)` gọi hai lần, hai hàm trả về có cùng tham chiếu không? Chúng có thể trả cùng kết quả trên các số nguyên an toàn không?

**Bài 3 — Hàm thay đổi kết quả.** Viết một closure `makeCounter`, sau đó đặt hai biến cùng tham chiếu đến closure đó. Vì sao hai lần gọi qua hai biến có thể trả số khác nhau dù `===` là `true`?

**Bài 4 — bind và unsubscribe.** Một listener được đăng ký bằng `obj.handle.bind(obj)`. Vì sao `remove(obj.handle.bind(obj))` không tìm thấy listener cũ? Sửa thiết kế.

**Bài 5 — Phương thức có receiver.** Hai instance `Counter(10)` và `Counter(20)` sử dụng một method khai báo trên prototype. Vì sao `a.add === b.add` đúng nhưng `a.add(5) !== b.add(5)`?

**Bài 6 — Cache sai.** Một hàm đọc biến `factor` mutable. Cache kết quả bằng cặp `(function reference, input)` có thể sai khi nào? Hãy đề xuất cách đưa phụ thuộc vào khóa.

**Bài 7 — So sánh đầu ra.** Hai hàm đều trả object `{ value: 1 }` mới. Dùng `f() === g()` để so sánh giá trị có hợp lý không? Viết phép so sánh đúng cho cấu trúc đơn giản này.

**Bài 8 — Phản ví dụ thử nghiệm.** Hai hàm `abs(n)` và `n => n` bằng nhau trên các đầu vào nào? Tìm phản ví dụ chứng minh chúng không tương đương trên toàn bộ số thực.

**Bài 9 — Hàm như giá trị.** Tạo hàm `compose(f,g)` trả một hàm tương ứng với \(f(g(x))\). Tại sao `compose(f,g) !== compose(f,g)` có thể đúng dù hai hàm tạo ra cho cùng kết quả nếu `f,g` thuần?

**Bài 10 — Luật Functor.** `xs.map(x => x) === xs` có thường đúng trong JavaScript không? Luật `map(id,xs) ≡ xs` nên được hiểu như thế nào?

**Bài 11 — Danh tính nghiệp vụ.** Hệ thống có hai hàm callback khác nhau đều kiểm tra tuổi tối thiểu 18. Nếu cần lưu «đang bật quy tắc 18+», nên dùng tham chiếu hàm hay cấu trúc dữ liệu nào?

**Bài 12 — Bằng nhau quan sát được.** Hai hàm cho cùng giá trị Boolean nhưng một hàm ghi log còn hàm kia không. Có được thay thế tự do trong mọi ngữ cảnh không? Nêu giả định cần có.

### Đáp án gợi ý

1. `f === g` là `true` vì cùng tham chiếu; `f === h` là `false` vì hai object khác nhau; `f(3) === h(3)` là `true` vì đều bằng `5`.
2. Hai lời gọi `makeAdder(5)` tạo hai closure khác tham chiếu. Trên miền số nguyên mà phép cộng có cùng ngữ nghĩa xác định và không gây hiệu ứng, chúng cho kết quả tương đương.
3. `makeCounter` capture `count` mutable. Cùng function object nhưng trạng thái thay đổi sau mỗi lần gọi.
4. `bind` tạo giá trị hàm mới. Lưu `const handler = obj.handle.bind(obj)`, dùng đúng `handler` cho đăng ký và hủy.
5. Method object thường nằm trên prototype và được chia sẻ; khi gọi `a.add(5)` và `b.add(5)`, receiver `this` lần lượt là `a` và `b`, nên `base` khác.
6. Khi `factor` đổi, cache cũ không biết phụ thuộc đã đổi. Truyền `factor` thành tham số và đưa nó vào khóa, hoặc thiết kế hàm thuần cho một cấu hình bất biến.
7. `===` so object theo tham chiếu, nên thường `false`. Trong trường hợp cấu trúc chỉ có `value`, so sánh `f().value === g().value`; với object phức tạp cần so sánh sâu theo mô hình dữ liệu.
8. Bằng nhau với `n >= 0` trên số thực. Phản ví dụ `n = -3`: `abs(-3) = 3` còn hàm đồng nhất trả `-3`.
9. Mỗi lần gọi factory `compose` dưới dạng `return x => f(g(x))` tạo closure mới. Trong khi hai closure có thể tương đương hành vi, chúng không cùng tham chiếu.
10. Thông thường `false` vì `map` trả mảng mới. Luật Functor nói hai danh sách **tương đương nội dung theo thứ tự**, không đòi cùng tham chiếu.
11. Dùng ID hoặc dữ liệu quy tắc như `{ kind: "minimum-age", minimum: 18 }`, với tiêu chuẩn so sánh và phiên bản do miền nghiệp vụ quy định.
12. Không nếu log là hành vi được quan sát. Chỉ có thể coi tương đương trong một mô hình bỏ qua log và các hiệu ứng khác; an toàn hơn là dùng hàm thuần khi dựa vào luật thay thế.

## 24. Checklist suy luận về so sánh hàm

1. **Đang so sánh gì?** Hai tham chiếu object, kết quả trên một số đầu vào hay toàn bộ hành vi?
2. **Hàm được tạo ở đâu?** Giá trị đã tồn tại được truyền đi hay một biểu thức tạo closure mới được đánh giá?
3. **Có receiver không?** Gọi method qua object có khác với gọi function trần hoặc bound function không?
4. **Closure capture gì?** Có biến, object mutable hoặc tài nguyên bên ngoài làm kết quả thay đổi theo thời gian không?
5. **Đầu ra thuộc kiểu gì?** So sánh tham chiếu hay cấu trúc, dùng `===` hay quan hệ bằng nhau miền dữ liệu?
6. **Kiểu TypeScript có nói đủ không?** Chữ ký tương thích không thay cho chứng minh luật.
7. **Hành vi quan sát gồm gì?** Exception, log, thời gian, I/O, mutation hoặc việc không kết thúc có quan trọng không?
8. **Cache/subscription cần danh tính nào?** Tham chiếu callback, ID quy tắc hay dữ liệu cấu hình được version?
9. **Có thử trường hợp biên chưa?** Đầu vào âm, rỗng, `NaN`, đối tượng mới, thay đổi trạng thái và sự kiện hủy?
10. **Có đang dùng luật đại số không?** Nếu có, định nghĩa quan hệ tương đương và giả định về tính thuần/toàn phần.
11. **Có cần so sánh ngữ nghĩa thật không?** Nếu chỉ cần nhận diện quy tắc hoặc chiến lược, hãy dùng dữ liệu mô tả rõ ràng thay vì cố so sánh code.

**Tóm lại:** Trong JavaScript/TypeScript, hàm vừa là **giá trị được truyền như dữ liệu**, vừa là **đối tượng có danh tính tham chiếu**. Toán tử `===` chỉ giúp nhận diện cùng đối tượng, **không chứng minh hai hàm có cùng kết quả hoặc hành vi**. Để suy luận theo phong cách lập trình hàm, ta cần xác định miền đầu vào, giữ dữ liệu và closure bất biến khi cần, phát biểu quan hệ tương đương theo giá trị và quản lý callback/cache theo danh tính thích hợp. Phân biệt được ba tầng **tham chiếu – kết quả – hành vi quan sát** sẽ giúp thiết kế API hàm bậc cao rõ ràng hơn và áp dụng các quy luật đại số một cách chính xác.
