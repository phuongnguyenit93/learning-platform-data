# Hàm là giá trị hạng nhất (first-class function) nghĩa là gì?

Trong nhiều ngôn ngữ lập trình, chúng ta quen xem số, chuỗi hoặc đối tượng là **giá trị**: có thể lưu vào biến, đưa vào một hàm, nhận từ một hàm khác và chứa trong danh sách. Khi **hàm cũng có thể được sử dụng như một giá trị**, ngôn ngữ hỗ trợ khái niệm *first-class function* — thường dịch là **hàm hạng nhất** hoặc **hàm là giá trị hạng nhất**.

Ví dụ, một cửa hàng cần tính tiền theo những quy tắc khác nhau. Thay vì viết một hàm dài với nhiều nhánh if cho từng quy tắc, chương trình có thể **truyền một hàm mô tả cách tính** vào một hàm khác chịu trách nhiệm duyệt dữ liệu. Cách viết này mở đường cho *higher-order functions* (hàm bậc cao), hợp thành các phép biến đổi, xử lý sự kiện và nhiều kỹ thuật quan trọng trong lập trình hàm.

Tuy nhiên, **hàm là giá trị** không đồng nghĩa **hàm thuần túy**. Một callback được lưu trong biến vẫn có thể đọc thời gian, ghi file hoặc thay đổi trạng thái ngoài. Mục tiêu của bài là hiểu chính xác những gì mô hình hàm hạng nhất cho phép, phân biệt nó với khái niệm liên quan và áp dụng mà không nhầm lẫn giữa **cú pháp, dữ liệu, hành vi và tác dụng phụ**.

Bài thuộc chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**, tập trung vào tư duy mô hình ngôn ngữ: pure function, bất biến, hợp thành, đánh giá và tác dụng phụ. Các ví dụ chính sử dụng **TypeScript/JavaScript** vì hàm ở đây xuất hiện trực tiếp dưới dạng giá trị; những phần sau đối chiếu **Java 8+** với functional interface và một ví dụ **Python** ngắn. Mỗi khối mã ghi rõ ngôn ngữ; những ví dụ hoàn chỉnh có hướng dẫn chạy riêng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn đạt ý nghĩa của **first-class function** bằng khả năng lưu, truyền, trả về và sử dụng hàm như giá trị.
2. Phân biệt **định nghĩa hàm**, **tham chiếu tới hàm** và **gọi hàm**.
3. Giải thích mối liên hệ nhưng không đồng nhất giữa **first-class function**, **higher-order function**, **lambda**, **anonymous function** và **closure**.
4. Viết ví dụ TypeScript gán hàm cho biến, lưu hàm trong collection, truyền hàm vào hàm khác và trả hàm từ một factory.
5. Sử dụng các kiểu hàm (function types) và hàm tổng quát (generic higher-order functions) để xây API có hợp đồng rõ.
6. Hiểu cách closure giữ kết nối với lexical environment, kể cả rủi ro khi capture biến mutable.
7. Nhận diện các functional interface phổ biến trong Java như Function, Predicate, Consumer, Supplier và IntUnaryOperator.
8. Hợp thành các phép biến đổi nhỏ theo đúng thứ tự, có thể kiểm tra kết quả và lỗi.
9. Phân biệt hàm được truyền như **hành vi trì hoãn** với **kết quả của một lần gọi hàm**.
10. Đánh giá tác dụng phụ, hiệu năng, vòng đời callback và những tình huống nên chọn một hàm cụ thể thay vì trừu tượng hóa quá mức.

## 1. Trực giác: hàm được đối xử như một giá trị

### 1.1. So sánh với dữ liệu thông thường

Với số nguyên, ta có thể:

~~~typescript
const number = 10;           // Gán giá trị cho biến.
const numbers = [10, 20];    // Lưu vào mảng.

function identity(x: number): number {
  return x;                  // Trả giá trị từ hàm.
}

console.log(identity(number)); // 10
~~~

Nếu ngôn ngữ cho phép ta làm những việc tương tự với **một hàm**, ta đang sử dụng hàm như giá trị:

~~~typescript
type NumberTransform = (x: number) => number;

const double: NumberTransform = x => x * 2;
const transformations: NumberTransform[] = [
  double,
  x => x + 3
];

function identityFunction(
  operation: NumberTransform
): NumberTransform {
  return operation;
}

const again = identityFunction(double);
console.log(again(5));                // 10
console.log(transformations[1](5));   // 8
~~~

Hàm double **không chạy** khi chỉ được gán vào transformations hay truyền vào identityFunction. Nó được **chuyển qua các vị trí lưu giữ giá trị**. Chỉ khi có một biểu thức gọi thích hợp, ví dụ **again(5)**, hành vi của hàm mới được thực hiện.

### 1.2. Bốn thao tác cơ bản

| Thao tác với hàm | Ví dụ TypeScript | Ý nghĩa |
| --- | --- | --- |
| **Gán** | const f = x => x + 1 | Biến giữ một giá trị có thể gọi |
| **Truyền** | apply(f, 5) | Hàm khác nhận hành vi dưới dạng đối số |
| **Trả về** | makeAdder(3) → function | Một lời gọi tạo/trả lại hàm mới |
| **Lưu trong cấu trúc** | [f, g] hoặc { calculate: f } | Lựa chọn hay kết hợp hành vi theo dữ liệu |

Trong những ngôn ngữ hỗ trợ hàm hạng nhất, các thao tác này có thể được kết hợp. Hàm có thể được gán sang biến khác, giữ trong một closure, truyền tiếp qua nhiều tầng và cuối cùng được gọi ở một nơi khác với nơi định nghĩa.

### 1.3. “Hạng nhất” không phải thứ hạng chất lượng

*First-class* là thuật ngữ về **khả năng biểu diễn và sử dụng giá trị** trong ngôn ngữ, không có nghĩa hàm “quan trọng hơn đối tượng”, “nhanh hơn” hay “mạnh hơn” các cách trừu tượng khác. Nó cũng **không bảo đảm** mọi hàm có thể so sánh equality, serialize sang JSON hoặc chuyển an toàn giữa tiến trình.

### 1.4. Sơ đồ dòng chảy của một hàm

~~~mermaid
flowchart LR
    A["Định nghĩa hàm double"] --> B["Giá trị hàm"]
    B --> C["Gán vào biến"]
    B --> D["Lưu trong danh sách"]
    B --> E["Truyền làm đối số"]
    E --> F["Hàm bậc cao"]
    F --> G["Gọi callback khi xử lý"]
    G --> H["Kết quả"]
~~~

Sơ đồ nhấn mạnh rằng **truyền hàm** và **thực thi hàm** là hai bước có thể diễn ra tại các thời điểm khác nhau.

## 2. Hàm, tham chiếu hàm và kết quả gọi hàm

Đây là khác biệt quan trọng nhất khi bắt đầu dùng callback.

### 2.1. Tên hàm không kèm dấu gọi

~~~typescript
function square(x: number): number {
  return x * x;
}

const operation = square;     // Giữ chính hàm.
const value = square(4);      // Chạy hàm, nhận số 16.

console.log(typeof operation); // "function"
console.log(typeof value);     // "number"
console.log(operation(5));     // 25
~~~

Trong ví dụ này, **square** là một function value; **square(4)** là biểu thức *invoke/call*, trả về một số. Đưa square vào một API yêu cầu callback là đúng; đưa square(4) vào API ấy thường sai kiểu.

### 2.2. Truyền hàm khác với gọi hàm sớm

~~~typescript
function runCalculation(
  calculate: () => number
): number {
  return calculate();
}

const correct = runCalculation(() => square(4));
// const wrong = runCalculation(square(4));
//                                  ^^^^^^^^
// square(4) là number, không phải () => number.
console.log(correct); // 16
~~~

**() => square(4)** là một hàm không tham số khi được gọi mới tính square(4). Nó tạo ra một lớp **trì hoãn phép tính**. Điều này có ích khi muốn người nhận quyết định *khi nào*, *bao nhiêu lần* và *trong điều kiện nào* hành vi sẽ chạy.

### 2.3. Một callback có thể chạy không lần nào, một lần hoặc nhiều lần

~~~typescript
function repeat(
  count: number,
  task: () => void
): void {
  for (let i = 0; i < count; i++) {
    task();
  }
}

repeat(3, () => console.log("Đang chạy"));
// In ra ba lần.
repeat(0, () => console.log("Không in ra"));
// Không in ra lần nào.
~~~

Nếu callback có tác dụng phụ, hợp đồng về số lần và thứ tự gọi trở thành yếu tố quan trọng. **First-class function không tự bảo đảm callback chỉ được chạy đúng một lần.**

### 2.4. Function value không đồng nhất với kết quả

~~~text
calculate = hàm (đối tượng/hành vi có thể gọi)
calculate() = biểu thức gọi hàm
calculate() trả Result = một giá trị kết quả của lần gọi
~~~

Một API có kiểu **() => Result** yêu cầu *một công việc có thể gọi sau*. Một API có kiểu **Result** yêu cầu *kết quả đã có*. Việc nhầm hai loại thường dẫn tới chạy I/O quá sớm, bỏ lỡ lazy evaluation hoặc lỗi kiểu.

## 3. Khái niệm liên quan nhưng không đồng nhất

### 3.1. First-class function và higher-order function

**First-class function** nói về **hàm như một giá trị được phép sử dụng**.

**Higher-order function (HOF)** nói về **một hàm nhận hàm làm tham số hoặc trả hàm làm kết quả**.

~~~typescript
const addOne = (x: number): number => x + 1;
// addOne là một giá trị hàm.

function applyTwice(
  operation: (x: number) => number,
  x: number
): number {
  return operation(operation(x));
}
// applyTwice là một hàm bậc cao.

console.log(applyTwice(addOne, 5)); // 7
~~~

Hai khái niệm có quan hệ chặt: nhờ có hàm như giá trị, ta tự nhiên viết API nhận/trả hàm. Nhưng chúng **không phải hai tên của cùng một đặc tính**. addOne là một function value bình thường; bản thân nó không phải HOF vì nó chỉ nhận và trả number.

### 3.2. Lambda và anonymous function

*Lambda expression* hoặc *anonymous function* là **cách viết biểu thức tạo một hàm**. Nó không phải định nghĩa đầy đủ của *first-class*.

~~~typescript
const named = function multiply(x: number): number {
  return x * 3;
};

const anonymous = (x: number): number => x * 3;
~~~

Cả hai đều có thể được sử dụng như function value. Hàm được khai báo bằng tên **function multiply** cũng có thể được truyền vào HOF. Vì vậy **không bắt buộc viết arrow function mới sử dụng hàm hạng nhất**.

### 3.3. Closure

*Closure* là một hàm đi cùng khả năng tham chiếu tới **môi trường từ vựng (lexical environment)** ở nơi nó được tạo.

~~~typescript
function makeMultiplier(factor: number) {
  return (value: number) => value * factor;
}

const triple = makeMultiplier(3);
console.log(triple(7)); // 21
~~~

Khi makeMultiplier trả về, tham số factor của lần gọi ấy vẫn có thể được closure **triple** sử dụng. Closure là cơ chế quan trọng giúp việc **trả hàm từ hàm khác** hữu dụng. Nhưng first-class function và closure không đồng nghĩa: một function value có thể không cần capture giá trị bên ngoài.

### 3.4. Pure function

Hàm thuần túy có đầu ra xác định bởi đầu vào và không tạo tác dụng phụ quan sát được. Một first-class function có thể **thuần túy** hoặc **có tác dụng phụ**:

~~~typescript
const pure = (x: number) => x * 2;

let calls = 0;
const impure = (x: number) => {
  calls += 1;             // Sửa trạng thái ngoài.
  return x * 2;
};
~~~

Cả pure và impure đều là function values. Việc lưu impure trong biến không làm nó thuần túy. Khi truyền callback vào map/filter/reduce hay một scheduler, cần biết rõ **hợp đồng tác dụng phụ**.

### 3.5. Bảng phân biệt nhanh

| Thuật ngữ | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| First-class function | Hàm có dùng được như giá trị? | const f = square |
| Higher-order function | Hàm có nhận/trả hàm khác? | applyTwice(f, x) |
| Lambda / anonymous function | Hàm được biểu diễn bằng cú pháp nào? | x => x + 1 |
| Closure | Hàm có giữ liên hệ với môi trường nơi tạo? | makeAdder(3) |
| Pure function | Cùng input có output/hiệu ứng quan sát ổn định? | x => x * 2 |
| Callback | Hàm được cung cấp để nơi khác gọi khi thích hợp? | values.map(transform) |
| Currying | Biến nhiều đối số thành chuỗi hàm nhận một đối số | a => b => a + b |
| Partial application | Cố định một phần đối số để tạo hàm chuyên biệt | makeDiscount(10) |

Không nên đánh đồng những thuật ngữ này khi review code. Một hàm có thể đồng thời là **lambda, closure, callback, pure function** trong những bối cảnh phù hợp; mỗi thuật ngữ mô tả một khía cạnh khác.

## 4. Lưu hàm trong biến, collection và cấu trúc dữ liệu

### 4.1. Hàm có thể đổi vị trí mà không đổi hành vi

~~~typescript
type Transformer = (x: number) => number;

function increase(x: number): number {
  return x + 1;
}

const first: Transformer = increase;
const second: Transformer = first;
console.log(first(9));   // 10
console.log(second(9));  // 10
~~~

first và second giữ tham chiếu đến **cùng một function object** trong ví dụ này. Việc sao chép tham chiếu không tự gọi hàm hoặc tạo một bản sao thuật toán. Cần phân biệt **tham chiếu của hàm** với **giá trị kết quả khi hàm chạy**.

### 4.2. Mảng các phép biến đổi

~~~typescript
type Step = (n: number) => number;

const steps: ReadonlyArray<Step> = [
  n => n + 3,
  n => n * 2,
  n => n - 1
];

let current = 5;
for (const step of steps) {
  current = step(current);
}

console.log(current); // ((5 + 3) * 2) - 1 = 15
~~~

Mảng **steps** lưu các hàm theo thứ tự. Vòng for dùng các function values ấy như dữ liệu để điều khiển một chuỗi xử lý. Đây là một ví dụ kết hợp **lưu hàm trong collection** với **hợp thành phép biến đổi theo thứ tự**.

### 4.3. Bản đồ tên thao tác sang hàm

~~~typescript
type Calculator = (value: number) => number;

const operations = new Map<string, Calculator>([
  ["double", value => value * 2],
  ["square", value => value * value],
  ["negate", value => -value]
]);

function runNamed(
  name: string,
  input: number
): number {
  const selected = operations.get(name);
  if (selected === undefined) {
    throw new Error("Không hỗ trợ thao tác: " + name);
  }
  return selected(input);
}

console.log(runNamed("double", 6)); // 12
console.log(runNamed("square", 6)); // 36
~~~

Điều quan trọng không phải chỉ thay một chuỗi if/switch bằng Map. **Các thao tác được đăng ký như những giá trị có thể gọi**, còn phần điều phối chỉ chọn đúng tên và gọi hành vi được cung cấp.

Nếu tên thao tác lấy từ người dùng, cần **giới hạn allowlist** và validate input; không biến dữ liệu từ bên ngoài thành quyền gọi hàm tùy ý. Hàm trong registry có thể có tác dụng phụ hoặc quyền truy cập nhạy cảm, nên registry cũng là một phần thiết kế **capability/security**.

### 4.4. Hàm là trường của object

~~~typescript
type Rule = Readonly<{
  id: string;
  accepts: (amountMinor: number) => boolean;
}>;

const minimumOrder: Rule = {
  id: "minimum-500",
  accepts: amount => amount >= 500
};

console.log(minimumOrder.accepts(700)); // true
~~~

Object này chứa **metadata** và một function value. Nó gợi liên hệ tới Strategy pattern, nhưng không cần một class mới cho mỗi policy nhỏ. Khi muốn **lưu cấu hình policy vào JSON**, chỉ nên serialize dữ liệu như id và minimum, sau đó **tái dựng hàm ở runtime**. Hàm JavaScript thông thường **không được JSON.stringify bảo toàn dưới dạng mã có thể thực thi**.

### 4.5. Hàm không phải dữ liệu có thể serialize như một số

~~~typescript
const rule = {
  id: "minimum",
  accepts: (n: number) => n >= 500
};

console.log(JSON.stringify(rule)); // {"id":"minimum"}
~~~

**Function-valued property bị bỏ qua** khi JSON.stringify một object thông thường. Không dùng eval hoặc cơ chế tải mã tùy ý từ JSON để “khôi phục hàm” khi chưa có thiết kế sandbox và an toàn phù hợp. Một cách rõ hơn là lưu **policy-as-data** với schema được validate rồi chọn implementation đã được đăng ký trong ứng dụng.

### 4.6. Hàm có tham chiếu và danh tính, nhưng không có equality theo ý nghĩa toán học

~~~typescript
const a = (x: number) => x * 2;
const b = (x: number) => x * 2;
const c = a;

console.log(a === b); // false
console.log(a === c); // true
~~~

Hai hàm a và b có cùng công thức trên những giá trị thường xét, nhưng được tạo thành **hai function objects khác nhau**. So sánh === kiểm tra danh tính object, **không chứng minh hai hàm tương đương về mọi input và hiệu ứng**.

Trong bài toán cache hoặc memoization, không dùng phép so sánh tham chiếu hàm như bằng chứng nghiệp vụ rằng hai chính sách giống nhau; nếu cần, có thể dùng **policy ID/version và dữ liệu cấu hình bất biến**.

## 5. Truyền hàm làm tham số: nền tảng của hàm bậc cao

### 5.1. Tách thuật toán duyệt khỏi điều kiện lựa chọn

~~~typescript
function countWhere<T>(
  values: ReadonlyArray<T>,
  accepted: (value: T) => boolean
): number {
  let count = 0;
  for (const value of values) {
    if (accepted(value)) {
      count += 1;
    }
  }
  return count;
}

const numbers = [3, -1, 0, 8, 12];
const positiveCount = countWhere(
  numbers, n => n > 0
);
const evenCount = countWhere(
  numbers, n => n % 2 === 0
);

console.log(positiveCount); // 3
console.log(evenCount);     // 3
~~~

Hàm **countWhere** cố định quá trình duyệt và đếm. Hành vi **accepted** được cung cấp riêng. Đó là ích lợi thiết kế chính: tránh sao chép cùng vòng lặp chỉ vì điều kiện lựa chọn khác nhau.

### 5.2. Generic function type

Ký hiệu **(value: T) => boolean** là kiểu của một hàm nhận T và trả boolean. Tham số kiểu **T** cho phép countWhere hoạt động trên số, chuỗi hay object mà vẫn giữ kiểm tra kiểu.

~~~typescript
type Product = Readonly<{
  sku: string;
  stock: number;
}>;

const products: ReadonlyArray<Product> = [
  { sku: "BOOK", stock: 4 },
  { sku: "PEN", stock: 0 },
  { sku: "BAG", stock: 2 }
];

const inStock = countWhere(
  products, p => p.stock > 0
);
console.log(inStock); // 2
~~~

Nếu T là Product, callback không nên tự tiện yêu cầu một tham số không liên quan như string. Compiler giúp phát hiện nhiều lỗi kiểu trước khi chạy. Tuy nhiên, dữ liệu JSON từ mạng vẫn cần được **validate runtime** để thật sự có các field mong đợi.

### 5.3. Hàm ánh xạ tổng quát

~~~typescript
function mapValues<T, U>(
  values: ReadonlyArray<T>,
  transform: (value: T) => U
): U[] {
  const result: U[] = [];
  for (const value of values) {
    result.push(transform(value));
  }
  return result;
}

const lengths = mapValues(
  ["cat", "house", "a"],
  word => word.length
);
console.log(lengths); // [3, 5, 1]
~~~

mapValues là HOF, vì **nhận transform làm tham số**; nó đồng thời tạo một danh sách mới. Có thể dùng Array.map sẵn có trong thực tế, nhưng tự viết giúp hiểu rằng **map không phải phép thuật**, mà là một thuật toán duyệt và gọi function values.

### 5.4. Callback không nhất thiết có một đối số

~~~typescript
function combine<T>(
  values: ReadonlyArray<T>,
  initial: T,
  merge: (accumulator: T, value: T) => T
): T {
  let result = initial;
  for (const value of values) {
    result = merge(result, value);
  }
  return result;
}

console.log(
  combine([1, 2, 3], 0, (a, b) => a + b)
); // 6
~~~

merge là một function value nhận **hai đối số**. Nó diễn đạt quy tắc gộp kết quả. Nếu muốn dùng combine cho phép gộp song song, sẽ cần hợp đồng bổ sung về **tính kết hợp và phần tử đơn vị**; việc nó nhận một hàm không tự bảo đảm những luật ấy.

### 5.5. Callback có thể bị gọi nhiều lần và đúng thứ tự đã định

~~~typescript
function firstMatching<T>(
  values: ReadonlyArray<T>,
  predicate: (value: T) => boolean
): T | undefined {
  for (const value of values) {
    if (predicate(value)) {
      return value;
    }
  }
  return undefined;
}

const found = firstMatching(
  [5, 12, 7, 18], n => n % 2 === 0
);
console.log(found); // 12
~~~

Hàm này **dừng sớm** sau khi thấy 12: predicate không được gọi cho 7 và 18. Khi truyền một callback có side effect, việc dừng sớm ảnh hưởng số lần effect xảy ra. Vì thế trong FP nên ưu tiên callback **không có tác dụng phụ** cho các phép filter/find/map khi hành vi gọi có thể thay đổi theo dữ liệu.

### 5.6. Passing behavior không có nghĩa phải xây abstraction cho mọi phép tính

~~~typescript
// Khi chỉ sử dụng một lần và không có điểm thay đổi thực:
function totalPositive(values: ReadonlyArray<number>): number {
  let total = 0;
  for (const n of values) {
    if (n > 0) total += n;
  }
  return total;
}
~~~

Nếu không có nhu cầu thay predicate, một hàm cụ thể **totalPositive** vẫn có thể là thiết kế dễ hiểu nhất. First-class function đem lại **khả năng trừu tượng hóa**; không bắt buộc sử dụng nó ở mọi nơi.

## 6. Trả hàm từ một hàm khác

Khả năng **return function** cho phép tạo những hành vi đã được cấu hình một phần. Nó thường xuất hiện trong **factory functions, closure, partial application, currying, dependency configuration** và các pipeline.

### 6.1. Một factory trả về hàm cộng theo ngưỡng

~~~typescript
type NumberOperation = (value: number) => number;

function makeAdder(delta: number): NumberOperation {
  return value => value + delta;
}

const addFive = makeAdder(5);
const addTwenty = makeAdder(20);

console.log(addFive(3));   // 8
console.log(addTwenty(3)); // 23
~~~

makeAdder nhận delta và **trả một function value**. Khi gọi makeAdder(5), kết quả không phải số 5 mà là một hàm **đang chờ đối số value**. Khi gọi addFive(3), hàm trả về mới thực hiện phép cộng.

### 6.2. Tách hai thời điểm

~~~text
Thời điểm 1 — Cấu hình:
  makeAdder(5)
       |
       v
  addFive: (number) -> number

Thời điểm 2 — Sử dụng:
  addFive(3)
       |
       v
  8
~~~

Tách thời điểm cấu hình và thời điểm gọi giúp tạo sẵn hành vi cho từng yêu cầu hoặc môi trường. Cần tránh để những phụ thuộc thay đổi bất ngờ **bị capture dưới dạng tham chiếu mutable**, làm mất tính nhất quán.

### 6.3. Factory trả một predicate

~~~typescript
function atLeast(minimum: number): (value: number) => boolean {
  return value => value >= minimum;
}

const eligibleForStandard = atLeast(500);
const eligibleForPremium = atLeast(1000);

console.log(eligibleForStandard(700)); // true
console.log(eligibleForPremium(700));  // false
~~~

Hàm atLeast không tự duyệt một danh sách; nó **trả về điều kiện**. Hàm vừa tạo có thể được truyền tiếp vào countWhere, firstMatching hoặc Array.filter.

### 6.4. Partial application

*Partial application* là việc cố định **một phần đối số** của một hàm để tạo ra hàm mới chờ các đối số còn lại:

~~~typescript
function calculatePrice(
  base: number,
  tax: number,
  shipping: number
): number {
  return base + tax + shipping;
}

const withBasePrice = (
  tax: number,
  shipping: number
) => calculatePrice(1000, tax, shipping);

console.log(withBasePrice(100, 50)); // 1150
~~~

withBasePrice giữ **base=1000**, còn tax và shipping được cung cấp sau. Trong ví dụ, số học đơn giản chỉ minh họa đóng một đối số; ứng dụng tiền tệ thật cần loại Money, quy tắc rounding, validation và xử lý overflow phù hợp.

### 6.5. Currying

*Currying* chuyển một hàm nhiều đối số thành **chuỗi các hàm mỗi hàm nhận một đối số**:

~~~typescript
const addCurried =
  (a: number) =>
  (b: number): number => a + b;

const addThree = addCurried(3);

console.log(addCurried(3)(4)); // 7
console.log(addThree(4));     // 7
~~~

Currying và partial application liên quan nhưng không đồng nghĩa:

- Currying **thay hình dạng lời gọi**, từ add(a,b) sang add(a)(b).
- Partial application **cố định một số đối số** để tạo một hàm chuyên biệt.

Một hàm đã curried rất thuận tiện để partial-apply. Nhưng không phải cứ tạo closure là ứng dụng đang thực hiện currying.

### 6.6. Trả hàm không có nghĩa tự động lazy toàn bộ chương trình

~~~typescript
function prepare(): () => number {
  const prepared = 10 * 2;  // Tính ngay khi gọi prepare.
  return () => prepared + 5; // Tính phần này khi gọi callback.
}

const work = prepare();
console.log(work()); // 25
~~~

Phần **prepared** được tính sớm; phần **prepared + 5** được trì hoãn tới lúc work chạy. Muốn trì hoãn cả phép tính, phải đặt nó **vào thân hàm được trả về**. Không tự gọi tất cả closure là lazy evaluation mà không phân biệt những bước diễn ra trước và sau.

## 7. Closure: hàm mang theo môi trường tạo ra nó

### 7.1. Lexical scope

~~~typescript
function createGreeting(prefix: string): (name: string) => string {
  return name => prefix + ", " + name;
}

const hello = createGreeting("Xin chào");
const welcome = createGreeting("Chào mừng");

console.log(hello("Lan"));   // Xin chào, Lan
console.log(welcome("Lan")); // Chào mừng, Lan
~~~

Mỗi lần createGreeting được gọi, một **môi trường lexical** với giá trị prefix của lần ấy được tạo. Hàm được trả về tiếp tục tham chiếu tới prefix sau khi lời gọi createGreeting đã hoàn tất.

**Closure không phải một cấu trúc dữ liệu JSON** mà ta có thể xem trực tiếp bằng JSON.stringify. Nó là cơ chế runtime/ngôn ngữ duy trì khả năng truy cập các binding cần thiết.

### 7.2. Capture biến với let: không phải lúc nào cũng là snapshot giá trị

~~~typescript
let threshold = 500;

const eligible = (amount: number): boolean =>
  amount >= threshold;

console.log(eligible(700)); // true
threshold = 1000;
console.log(eligible(700)); // false
~~~

Trong JavaScript/TypeScript, closure thường **tham chiếu đến binding của biến** ở scope ngoài. Nếu binding đó được gán lại, hàm có thể quan sát giá trị mới. Vì vậy **cùng amount và cùng function object có thể trả khác nhau**, làm hàm không còn xác định chỉ theo tham số amount.

### 7.3. Chốt snapshot để quyết định xác định

~~~typescript
let currentThreshold = 500;

const thresholdSnapshot = currentThreshold;
const eligibleForThisRequest =
  (amount: number): boolean =>
    amount >= thresholdSnapshot;

currentThreshold = 1000;

console.log(eligibleForThisRequest(700)); // true
~~~

Hàm giữ một **binding const chứa giá trị number** đã chốt. Việc thay currentThreshold không đổi kết quả của callback. Với một **object mutable**, const chỉ ngăn gán lại tham chiếu, không ngăn sửa field: cần snapshot bất biến/ownership rõ nếu muốn kết quả ổn định.

### 7.4. Closure có thể giữ trạng thái riêng

~~~typescript
function createCounter(): () => number {
  let count = 0;
  return () => {
    count += 1;
    return count;
  };
}

const counterA = createCounter();
const counterB = createCounter();

console.log(counterA()); // 1
console.log(counterA()); // 2
console.log(counterB()); // 1
~~~

Mỗi counter giữ một biến **count riêng**. Đây là ví dụ hữu ích của closure đóng gói trạng thái, nhưng **counterA không phải hàm thuần túy**: cùng đối số rỗng, lần gọi đầu và lần gọi sau trả kết quả khác nhau.

Một closure có state nội bộ không nhất thiết sai. Vấn đề là phải nhận biết **đây là một API có trạng thái**, công bố lifecycle, tránh sử dụng như phép tính thuần túy trong cache hoặc chạy song song nếu không có kiểm soát.

### 7.5. Closure và vòng đời bộ nhớ

Nếu một callback được giữ lâu trong registry/listener/scheduler, các giá trị nó capture **có thể tiếp tục được giữ trong bộ nhớ**:

~~~typescript
function registerLargeState(
  attach: (listener: () => void) => void
): void {
  const largeData = new Array<number>(100_000).fill(1);
  attach(() => {
    console.log(largeData.length);
  });
}
~~~

Nếu attach đăng ký callback lâu dài, nó có thể giữ cả largeData tới khi callback không còn reachable. Đó là chi phí **retention**, không chỉ chi phí tạo một hàm. Trong ứng dụng GUI/Node/browser, cần có cơ chế **unsubscribe/dispose** khi listener không còn cần.

### 7.6. Closure không tự tạo thread safety

Một callback capture Map mutable rồi được nhiều tác vụ gọi song song có thể tạo race nếu map bị sửa mà không có kiểm soát. Ngôn ngữ JavaScript thường dùng event loop cho nhiều tình huống, nhưng **async interleaving, worker threads và các tài nguyên bên ngoài** vẫn có vấn đề nhất quán.

Trong Java, lambda có thể capture tham chiếu đến object mutable dùng chung; biến local phải **final hoặc effectively final**, nhưng object được tham chiếu vẫn có thể bị sửa. Điều đó sẽ được minh họa riêng ở mục Java.

### 7.7. Closure giúp tách policy khỏi I/O

~~~typescript
type DiscountPolicy = Readonly<{ minimumMinor: number }>;

function makeEligibility(policy: DiscountPolicy) {
  const minimum = policy.minimumMinor;
  return (amountMinor: number): boolean =>
    amountMinor >= minimum;
}
~~~

Nếu policy được xác thực và có số minimum cố định, hàm được trả về **có thể thuần túy**. Shell có thể tải PolicySnapshot một lần, còn phần core chỉ sử dụng callback theo giá trị đã chốt. Không nên để callback ẩn gọi network trong mỗi lần kiểm tra nếu mục tiêu là xử lý nhất quán và dễ tái hiện.

## 8. Hợp thành hàm: từ những function values nhỏ thành một phép xử lý lớn

Khi hàm là giá trị, ta có thể **kết nối đầu ra của hàm này thành đầu vào của hàm khác**. Đây là ý tưởng của *function composition*.

### 8.1. Công thức hợp thành

Cho:

\[
f: B \rightarrow C,\quad g: A \rightarrow B
\]

thì:

\[
(f \circ g)(x)=f(g(x)),\qquad f\circ g:A\rightarrow C
\]

Đầu ra của g phải tương thích với đầu vào của f. Trong notation trên, **g chạy trước, f chạy sau**, dù f được viết bên trái trong biểu thức f ∘ g.

### 8.2. Compose generic trong TypeScript

~~~typescript
function compose<A, B, C>(
  after: (value: B) => C,
  before: (value: A) => B
): (value: A) => C {
  return input => after(before(input));
}

const trimText = (text: string) => text.trim();
const upper = (text: string) => text.toUpperCase();
const decorate = (text: string) => "[" + text + "]";

const normalize = compose(upper, trimText);
const format = compose(decorate, normalize);

console.log(format("  hello  ")); // [HELLO]
~~~

Trong ví dụ, hàm format là **một function value mới**, có thể gán, lưu trong mảng hoặc truyền vào một HOF khác. Nó chạy chuỗi **trim → uppercase → decorate** khi được gọi.

### 8.3. Pipe để đọc từ trái sang phải

Một số API thích kiểu *pipe*: hành động từ trái sang phải theo thứ tự truyền vào.

~~~typescript
function pipe2<A, B, C>(
  first: (value: A) => B,
  second: (value: B) => C
): (value: A) => C {
  return value => second(first(value));
}

const parseLength = pipe2(
  (word: string) => word.trim(),
  (word: string) => word.length
);

console.log(parseLength("  sea ")); // 3
~~~

compose và pipe2 đều dùng **function values**, nhưng quy ước thứ tự khác nhau. Khi review code, cần nêu rõ *before/after* để tránh lỗi đảo thứ tự trong xử lý tiền, chuẩn hóa hoặc validation.

### 8.4. Một pipeline có số bước thay đổi

~~~typescript
type Unary = (value: number) => number;

function pipeline(
  initial: number,
  steps: ReadonlyArray<Unary>
): number {
  return steps.reduce(
    (current, operation) => operation(current),
    initial
  );
}

const answer = pipeline(5, [
  n => n + 3,
  n => n * 2,
  n => n - 1
]);

console.log(answer); // 15
~~~

Kết quả giống vòng for ở mục 4. Trong trường hợp một collection rỗng, **reduce với initial rõ** trả lại initial. Phải cân nhắc ngữ nghĩa này khi xây API: pipeline rỗng có thể là phép đồng nhất, còn trong một luồng bắt buộc có ít nhất một bước, có thể cần validation khác.

### 8.5. Hợp thành không có nghĩa hoán đổi được thứ tự

~~~typescript
const plusTwo = (n: number) => n + 2;
const timesThree = (n: number) => n * 3;

console.log(timesThree(plusTwo(4))); // 18
console.log(plusTwo(timesThree(4))); // 14
~~~

Nói chung **f ∘ g không bằng g ∘ f**. Trong chính sách tính tiền, thứ tự áp thuế/chiết khấu có thể làm thay đổi tiền cuối cùng. Dùng HOF không cho phép tự động reorder các bước nghiệp vụ.

### 8.6. Luật kết hợp và phép đồng nhất

Đối với **các hàm thuần túy tương thích kiểu**, phép hợp thành có tính kết hợp theo ý nghĩa:

\[
h \circ (g \circ f)=(h \circ g)\circ f
\]

Và tồn tại phép đồng nhất:

\[
\operatorname{id}(x)=x,\quad f\circ\operatorname{id}
=\operatorname{id}\circ f=f
\]

Những quy tắc này giúp tổ chức và refactor chuỗi biến đổi. Khi callback có I/O, state mutable hoặc exception do thời điểm gọi, cần kiểm tra **ngữ nghĩa đánh giá** và tác dụng phụ thay vì chỉ áp dụng trực giác toán học một cách mù quáng.

### 8.7. Hợp thành hàm có thể lỗi

Nếu g đôi khi trả lỗi, kiểu trả về không còn là một giá trị B bình thường. Ví dụ parse một số có thể thất bại:

~~~typescript
type ParseResult =
  | Readonly<{ ok: true; value: number }>
  | Readonly<{ ok: false; error: string }>;

function parsePositiveInt(raw: string): ParseResult {
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value <= 0 ||
      !/^[0-9]+$/.test(raw)) {
    return { ok: false, error: "Không phải số nguyên dương" };
  }
  return { ok: true, value };
}

function doubleParsed(raw: string): ParseResult {
  const result = parsePositiveInt(raw);
  if (!result.ok) return result;
  const doubled = result.value * 2;
  if (!Number.isSafeInteger(doubled)) {
    return { ok: false, error: "Overflow" };
  }
  return { ok: true, value: doubled };
}
~~~

Ở đây cần xử lý nhánh Result trước khi chạy bước tiếp theo. Những khái niệm như **map/flatMap trên Result**, Applicative hoặc Monad có thể giúp trừu tượng hóa hợp thành những phép tính có ngữ cảnh, nhưng **không bắt buộc** phải dùng chúng để hiểu first-class function.

### 8.8. Hợp thành không tự bảo đảm thuật toán hiệu quả

Một chuỗi **Array.map(...).filter(...).map(...)** trong JavaScript tạo các mảng trung gian theo ngữ nghĩa Array methods, còn một vòng for có thể thực hiện trong một lượt duyệt. Trong Java, Stream với các intermediate operations stateless thường là lazy và có thể fuse. Quyết định thiết kế cần dựa vào **runtime, loại dữ liệu và benchmark đại diện**, không chỉ vẻ ngắn gọn của biểu thức hàm.

## 9. Ví dụ TypeScript độc lập: lưu, truyền, trả và hợp thành hàm

Chương trình dưới đây tổng hợp toàn bộ bốn thao tác của first-class function trong một file. Có thể lưu riêng với tên **FirstClassFunctionsDemo.ts** trong môi trường TypeScript hỗ trợ ES2015 trở lên, biên dịch rồi chạy kết quả JavaScript. Nó **không cần thư viện ngoài** và không thực hiện I/O ngoài console demo.

~~~typescript
type Transform = (value: number) => number;
type Condition = (value: number) => boolean;

function assertEqual(
  label: string,
  actual: number,
  expected: number
): void {
  if (actual !== expected) {
    throw new Error(
      label + ": expected " + expected + ", got " + actual
    );
  }
}

function makeAdder(delta: number): Transform {
  if (!Number.isSafeInteger(delta)) {
    throw new Error("delta không phải safe integer");
  }
  return value => {
    const result = value + delta;
    if (!Number.isSafeInteger(value) ||
        !Number.isSafeInteger(result)) {
      throw new Error("Cộng vượt miền số an toàn");
    }
    return result;
  };
}

function applyTwice(
  operation: Transform,
  initial: number
): number {
  return operation(operation(initial));
}

function runSteps(
  initial: number,
  steps: ReadonlyArray<Transform>
): number {
  let current = initial;
  for (const step of steps) {
    current = step(current);
  }
  return current;
}

function countWhere(
  values: ReadonlyArray<number>,
  accepted: Condition
): number {
  let total = 0;
  for (const value of values) {
    if (accepted(value)) total += 1;
  }
  return total;
}

function compose(
  after: Transform,
  before: Transform
): Transform {
  return input => after(before(input));
}

function main(): void {
  // 1. Gán hàm cho biến.
  const addThree = makeAdder(3);
  const twice = (n: number) => n * 2;
  assertEqual("Gán", addThree(4), 7);

  // 2. Truyền hàm vào một hàm khác.
  assertEqual("Truyền", applyTwice(addThree, 4), 10);

  // 3. Trả hàm từ factory.
  const addFive = makeAdder(5);
  assertEqual("Trả về", addFive(4), 9);

  // 4. Lưu hàm trong danh sách và chạy theo thứ tự.
  const steps: ReadonlyArray<Transform> = [
    addThree,
    twice,
    n => n - 1
  ];
  assertEqual("Danh sách", runSteps(5, steps), 15);

  // 5. Lưu hàm trong registry.
  const registry = new Map<string, Transform>([
    ["add3", addThree],
    ["double", twice]
  ]);
  const selected = registry.get("double");
  if (selected === undefined) {
    throw new Error("Thiếu operation double");
  }
  assertEqual("Registry", selected(6), 12);

  // 6. HOF nhận predicate.
  assertEqual(
    "Count",
    countWhere([1, 0, -2, 4, 6], n => n > 0),
    3
  );

  // 7. Hợp thành hàm.
  const composed = compose(twice, addThree);
  assertEqual("Compose", composed(5), 16);

  // 8. Định danh hàm khác với sự tương đương phép tính.
  const anotherTwice = (n: number) => n * 2;
  if (anotherTwice === twice) {
    throw new Error("Hai function objects không phải một");
  }

  console.log("PASS: first-class functions");
}

main();
~~~

### 9.1. Chương trình trên cho thấy điều gì?

1. **makeAdder** trả một hàm và giữ delta trong closure.
2. **applyTwice** nhận một function value, gọi nó hai lần.
3. **runSteps** giữ các hàm trong danh sách và dùng vòng for để thực thi có thứ tự.
4. **registry** dùng Map để tra cứu một function value theo tên.
5. **countWhere** nhận một predicate mà không cần biết công thức bên trong.
6. **compose** trả một hàm kết nối hai hành vi.
7. **anotherTwice !== twice** dù hai hàm có cùng biểu thức toán học.

Đây là một ví dụ về **cơ chế ngôn ngữ**, không phải gợi ý lưu code JavaScript động vào database. Nếu muốn tạo pipeline cấu hình được bởi người dùng, hãy xây tập thao tác được phép, schema rõ và bước validation.

### 9.2. Các thao tác nào thực thi tại thời điểm nào?

Trong main, **makeAdder(3)** chạy để tạo closure; thân closure chỉ chạy khi addThree được gọi. Khi tạo mảng steps, chưa có phần tử nào tự chạy; **runSteps** mới gọi chúng lần lượt. Tương tự, Map chỉ lưu hàm, còn **selected(6)** mới gọi nó.

### 9.3. Tính thuần túy của phần tính toán

Các hàm như makeAdder, applyTwice, runSteps, countWhere, compose không cần I/O và có thể thuần túy khi các function values được truyền vào **thuần túy**, dữ liệu ổn định và mọi phép tính tuân theo miền đã định. **main** có console.log nên bản thân main có tác dụng phụ. Việc tách phép tính khỏi phần hiển thị giúp test đầu ra mà không cần kiểm tra console.

### 9.4. Một lưu ý về phép toán số học JavaScript

TypeScript number dùng floating-point IEEE 754 và có giới hạn **safe integer**. Hàm makeAdder kiểm tra dữ liệu trong miền số nguyên an toàn; nhưng ví dụ twice chỉ minh họa cơ chế callback và **không kiểm tra overflow**. Nếu cần phép tính tiền hoặc tính toán nghiệp vụ có yêu cầu chính xác, tất cả callback phải cùng thực hiện validation/overflow policy, hoặc sử dụng kiểu dữ liệu thích hợp.

## 10. Java 8+: function values thông qua functional interface

### 10.1. Java cũng truyền được hành vi

Java có **lambda expressions** và **method references** từ Java 8. Nhưng khác với JavaScript, nơi mọi function object có thể được giữ trực tiếp trong một biến có kiểu function, một lambda Java thường cần một **target type là functional interface**.

~~~java
import java.util.function.IntUnaryOperator;

IntUnaryOperator doubleIt = n -> n * 2;
int result = doubleIt.applyAsInt(4); // 8
~~~

**IntUnaryOperator** là interface có một phương thức trừu tượng nhận int và trả int. Khi gán n -> n * 2, Java chuyển lambda theo target type đó. Biến **doubleIt** giữ một đối tượng hành vi có thể gọi qua phương thức applyAsInt.

Không nên nói Java 8 hoàn toàn giống cơ chế function objects của JavaScript: Java sử dụng **functional interface và target typing**, đồng thời có quy tắc capture và hệ kiểu khác. Nhưng ở góc nhìn thiết kế API, ta vẫn có thể **gán, truyền, trả và lưu các giá trị hành vi**.

### 10.2. Một số functional interface quan trọng

| Interface | Phương thức chính | Vai trò |
| --- | --- | --- |
| Function<T,R> | R apply(T value) | Biến đổi T thành R |
| UnaryOperator<T> | T apply(T value) | Biến đổi T thành cùng kiểu T |
| Predicate<T> | boolean test(T value) | Kiểm tra điều kiện |
| Consumer<T> | void accept(T value) | Thực thi hành động trên T, thường có side effect |
| Supplier<T> | T get() | Cung cấp T khi được gọi |
| BiFunction<T,U,R> | R apply(T t, U u) | Nhận hai đầu vào, trả R |
| BinaryOperator<T> | T apply(T a, T b) | Gộp hai giá trị cùng kiểu |
| IntUnaryOperator | int applyAsInt(int value) | Biến đổi int không cần boxing |
| IntPredicate | boolean test(int value) | Điều kiện trên int nguyên thủy |
| ToLongFunction<T> | long applyAsLong(T value) | Chuyển T thành long nguyên thủy |

**Consumer** thường đại diện cho một hành động I/O hoặc mutation, còn **Function/Predicate** thường được dùng cho phép tính. Tuy nhiên, interface không thể **tự bảo đảm purity**; một Function<T,R> vẫn có thể gọi network hay sửa static state.

### 10.3. Method reference là cách tạo hành vi từ phương thức có sẵn

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

Function<String, Integer> length = String::length;
Predicate<String> nonEmpty = text -> !text.isEmpty();

System.out.println(length.apply("functional")); // 10
System.out.println(nonEmpty.test("abc"));       // true
~~~

**String::length** không gọi length ngay. Nó tạo một biểu thức method reference phù hợp với target type **Function<String,Integer>**. Lời gọi thật xảy ra ở **length.apply(...)**. Chuỗi null vẫn cần kiểm tra theo hợp đồng; method reference không tự xử lý null.

### 10.4. Java và quy tắc capture effectively final

~~~java
int offset = 5;
IntUnaryOperator addOffset = value -> value + offset;

System.out.println(addOffset.applyAsInt(3)); // 8

// Không hợp lệ nếu uncomment vì offset không còn
// effectively final:
// offset = 10;
~~~

Java yêu cầu **biến cục bộ được lambda capture phải final hoặc effectively final**. Điều đó ngăn gán lại binding cục bộ như ví dụ JavaScript ở mục 7, nhưng **không ngăn sửa trạng thái của object được capture**:

~~~java
final int[] counter = {0};
IntUnaryOperator countCalls = value -> {
    counter[0]++;
    return value;
};

countCalls.applyAsInt(5);
countCalls.applyAsInt(5);
System.out.println(counter[0]); // 2
~~~

Đây là callback có side effect, không thuần túy, và không an toàn nếu nhiều thread cùng sửa counter[0] mà không có đồng bộ. Từ khóa final ở tham chiếu **không tạo bất biến sâu** cho mảng.

### 10.5. Hàm trả về lambda

~~~java
import java.util.function.IntUnaryOperator;

static IntUnaryOperator makeAdder(int delta) {
    return value -> Math.addExact(value, delta);
}

IntUnaryOperator addFive = makeAdder(5);
System.out.println(addFive.applyAsInt(3)); // 8
~~~

Đây là ví dụ Java tương đương với factory TypeScript. delta là một giá trị cục bộ effectively final, được lambda dùng khi gọi applyAsInt về sau.

### 10.6. Java Function.compose và andThen

~~~java
import java.util.function.Function;

Function<String, String> trim =
    text -> text.trim();
Function<String, Integer> length =
    String::length;

Function<String, Integer> countTrimmed =
    trim.andThen(length);

System.out.println(
    countTrimmed.apply("  cat  ")
); // 3
~~~

**trim.andThen(length)** nghĩa là trim chạy trước, length chạy sau. Với compose, thứ tự được diễn giải ngược theo ký hiệu toán học:

~~~java
Function<String, Integer> alsoCountTrimmed =
    length.compose(trim);
~~~

Cả hai chỉ hoạt động khi kiểu đầu ra/đầu vào tương thích. Đây là một lý do nên dùng **function types rõ** trong API.

## 11. Chương trình Java 8 độc lập: lưu, truyền và trả function values

Đặt mã nguồn dưới đây trong file **FirstClassFunctionsJavaDemo.java** của một project Java 8+ nếu cần chạy thử. Chương trình chỉ dùng thư viện chuẩn JDK. Nó thực hiện đủ các thao tác: **gán**, **truyền**, **trả**, **lưu trong List/Map**, **hợp thành** và **kiểm tra kết quả**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;
import java.util.function.IntPredicate;
import java.util.function.IntUnaryOperator;

public final class FirstClassFunctionsJavaDemo {
    private FirstClassFunctionsJavaDemo() {}

    static IntUnaryOperator makeAdder(int delta) {
        return value -> Math.addExact(value, delta);
    }

    static int applyTwice(
            IntUnaryOperator operation, int input) {
        Objects.requireNonNull(operation, "operation");
        return operation.applyAsInt(
            operation.applyAsInt(input)
        );
    }

    static int runSteps(
            int initial,
            List<IntUnaryOperator> operations) {
        Objects.requireNonNull(operations, "operations");
        int result = initial;
        for (IntUnaryOperator operation : operations) {
            result = Objects.requireNonNull(
                operation, "operation"
            ).applyAsInt(result);
        }
        return result;
    }

    static int countWhere(
            int[] values,
            IntPredicate accepted) {
        Objects.requireNonNull(values, "values");
        Objects.requireNonNull(accepted, "accepted");
        int count = 0;
        for (int value : values) {
            if (accepted.test(value)) {
                count = Math.addExact(count, 1);
            }
        }
        return count;
    }

    static void check(
            String label, int actual, int expected) {
        if (actual != expected) {
            throw new AssertionError(
                label + ": expected " + expected +
                ", got " + actual
            );
        }
    }

    public static void main(String[] args) {
        // 1. Gán function value cho biến kiểu functional interface.
        IntUnaryOperator addThree = makeAdder(3);
        IntUnaryOperator doubleIt =
            n -> Math.multiplyExact(n, 2);
        check("Gán", addThree.applyAsInt(4), 7);

        // 2. Truyền hành vi làm tham số.
        check("Truyền", applyTwice(addThree, 4), 10);

        // 3. Trả một lambda từ function factory.
        IntUnaryOperator addFive = makeAdder(5);
        check("Trả về", addFive.applyAsInt(4), 9);

        // 4. Lưu hàm trong List và duyệt theo thứ tự.
        List<IntUnaryOperator> steps = Arrays.asList(
            addThree,
            doubleIt,
            n -> Math.subtractExact(n, 1)
        );
        check("List", runSteps(5, steps), 15);

        // 5. Lưu hàm trong Map với tên hành động.
        Map<String, IntUnaryOperator> catalog =
            new HashMap<String, IntUnaryOperator>();
        catalog.put("add3", addThree);
        catalog.put("double", doubleIt);
        IntUnaryOperator selected = catalog.get("double");
        if (selected == null) {
            throw new AssertionError("Thiếu double");
        }
        check("Map", selected.applyAsInt(6), 12);

        // 6. HOF nhận predicate.
        check("Predicate",
            countWhere(
                new int[] {1, 0, -2, 4, 6},
                n -> n > 0
            ),
            3
        );

        // 7. Hợp thành hai function values.
        IntUnaryOperator combined =
            addThree.andThen(doubleIt);
        check("Composition", combined.applyAsInt(5), 16);

        // 8. Method reference và interface generic.
        Function<String, Integer> length = String::length;
        check("Method reference", length.apply("house"), 5);

        // 9. Không lưu kết quả số vào biến kiểu function.
        // IntUnaryOperator wrong = addThree.applyAsInt(5);

        System.out.println(
            "PASS: first-class behavior via Java interfaces"
        );
    }
}
~~~

### 11.1. Vai trò của target typing

Trong Java, biểu thức **n -> n + 1** cần ngữ cảnh kiểu để compiler xác định method signature của lambda. Vì vậy:

~~~java
IntUnaryOperator inc = n -> n + 1;  // Hợp lệ.

// Không hợp lệ nếu không cung cấp target functional interface:
// Object unknown = n -> n + 1;
~~~

Đây là điểm khác TypeScript/JavaScript. Một lambda Java không chỉ là một “hàm trần” có thể gán trực tiếp vào bất kỳ Object mà không có target type tương thích.

### 11.2. Primitive specialization tránh boxing không cần thiết

Trong ví dụ, IntUnaryOperator và IntPredicate xử lý **int nguyên thủy**, giúp tránh việc biến mọi giá trị thành Integer chỉ để truyền callback. Một **Function<Integer,Integer>** có thể phù hợp khi API generic cần nó, nhưng có đường boxing/unboxing tiềm tàng.

Hiệu năng thật sự phụ thuộc JIT, dữ liệu và số lần gọi; không khẳng định mọi lambda luôn được inline hoặc luôn tạo object mới mỗi lần.

### 11.3. Method reference không tự tạo pure function

~~~java
java.util.function.Consumer<String> print =
    System.out::println;

print.accept("hello"); // Ghi console: có side effect.
~~~

Method reference là cách biểu diễn **một hành vi có thể gọi**, nhưng bản thân hành vi có thể có I/O. Trong mô hình functional core / imperative shell, những Consumer như print thường thuộc vùng **thực thi hiệu ứng**.

### 11.4. Không mặc định so sánh hoặc serialize lambda như dữ liệu domain

Java lambda có identity/object representation do runtime quản lý. Không nên dựa vào **toString, tên class triển khai, identity hash, serialized lambda** như một định danh nghiệp vụ ổn định. Muốn lưu một policy có thể tái hiện, hãy lưu **policy ID/version và immutable configuration** rồi chọn implementation từ một registry được kiểm soát.

## 12. Đối chiếu ngắn giữa các ngôn ngữ

### 12.1. Python: hàm cũng là object

Python cho phép gán, truyền, trả và lưu function objects trực tiếp:

~~~python
def multiply(value, factor):
    return value * factor

def make_multiplier(factor):
    def operation(value):
        return multiply(value, factor)
    return operation

triple = make_multiplier(3)
operations = [triple, lambda x: x + 5]

def apply(operation, value):
    return operation(value)

print(apply(triple, 4))  # 12
print(operations[1](4))  # 9
~~~

Đây chỉ là ví dụ để **so sánh mô hình ngôn ngữ**; bài không yêu cầu cài môi trường Python và worker không chạy Python.

### 12.2. Capture closure khác nhau giữa các ngôn ngữ

Trong Python, một closure tạo trong vòng lặp có thể gặp vấn đề **late binding**:

~~~python
operations = [lambda x: x + i for i in range(3)]
print([f(10) for f in operations])  # [12, 12, 12]

fixed = [lambda x, i=i: x + i for i in range(3)]
print([f(10) for f in fixed])       # [10, 11, 12]
~~~

Ở ví dụ đầu, các closure dùng chung binding i từ phạm vi tạo comprehension; khi được gọi sau đó, i đã có giá trị cuối là 2. Ở ví dụ sau, **default argument i=i** giữ giá trị tương ứng cho từng lần tạo lambda.

Trong JavaScript, có khác biệt giữa **let** và **var** trong việc tạo binding theo vòng lặp. Trong Java, local variable capture phải effectively final. Những khác nhau này cho thấy cần đọc **lexical scoping/capture semantics** của ngôn ngữ, không chỉ học cú pháp lambda.

### 12.3. Bảng nhìn nhanh

| Khía cạnh | JavaScript/TypeScript | Java 8+ | Python |
| --- | --- | --- | --- |
| Biểu diễn hành vi | Function object | Functional interface instance | Function object/callable |
| Gán biến | const f = x => ... | Function<T,R> f = x -> ... | f = lambda x: ... |
| Truyền làm tham số | Function type | Interface mục tiêu | Callable hoặc hàm |
| Trả về hàm | Trực tiếp | Trả functional interface | Trực tiếp |
| Closure | Lexical binding, có thể capture let mutable | Local capture final/effectively final | Lexical scope, late binding có thể xảy ra |
| Type checking | TS chủ yếu ở compile time, JS runtime động | Static typing, generics và SAM | Dynamic runtime, annotations tùy chọn |
| Tác dụng phụ | Có thể có | Có thể có | Có thể có |
| JSON serialization hành vi | Không tự bảo toàn function | Không dùng policy lambda như JSON | Không tự bảo toàn callable như JSON |

**SAM** (*single abstract method*) là một cách mô tả functional interface trong Java. Dù biểu diễn khác nhau, mục tiêu thiết kế chung vẫn là **đưa một hành vi vào nơi có thể gán, truyền và sử dụng theo hợp đồng**.

### 12.4. Function pointer không luôn có khả năng closure tương đương

Trong các ngôn ngữ cấp thấp như C, **function pointer** có thể được lưu và truyền để gọi hàm; nhưng **một con trỏ hàm riêng lẻ không tự giữ biến capture** như closure trong JavaScript. Muốn mang môi trường, API C thường cần cặp **function pointer + context pointer** với lifecycle do người lập trình quản lý.

Vì vậy, “ngôn ngữ cho phép truyền hàm” và “ngôn ngữ cung cấp closure lexical tiện dụng” là hai khả năng liên quan nhưng cần phân biệt.

## 13. Callback trì hoãn, bất đồng bộ và tác dụng phụ

### 13.1. Truyền một hàm không có nghĩa nó chạy ngay

Một API nhận callback có thể **gọi ngay**, **gọi sau**, **gọi nhiều lần** hoặc **không gọi**:

~~~typescript
function executeIf(
  enabled: boolean,
  work: () => void
): void {
  if (enabled) {
    work();
  }
}

executeIf(false, () => {
  console.log("Không chạy");
});
~~~

Trường hợp này quan trọng khi work có I/O: nếu chưa đến điều kiện phù hợp, không nên thực hiện I/O trước rồi mới truyền kết quả. Chữ ký **() => void** đang biểu thị một **hành động có thể gọi**.

### 13.2. Thunk và deferred computation

Một **thunk** thường là hàm không tham số biểu diễn phép tính chưa thực hiện:

~~~typescript
type Thunk<T> = () => T;

function withFallback<T>(
  value: T | undefined,
  fallback: Thunk<T>
): T {
  return value === undefined ? fallback() : value;
}

const value = withFallback(
  42,
  () => {
    throw new Error("Không cần fallback");
  }
);
console.log(value); // 42
~~~

Hàm fallback chỉ chạy nếu value là undefined. Tính trì hoãn **được tạo bởi hợp đồng và cách dùng callback**, không phải tính chất mặc định của mọi function value.

### 13.3. Caching một phép tính bằng closure

~~~typescript
function once<T>(work: () => T): () => T {
  let completed = false;
  let cached!: T;
  return () => {
    if (!completed) {
      cached = work();
      completed = true;
    }
    return cached;
  };
}

let performed = 0;
const readOnce = once(() => {
  performed++;
  return "ready";
});

console.log(readOnce());  // ready
console.log(readOnce());  // ready
console.log(performed);   // 1
~~~

**once** trả một closure có state riêng. Nó có thể giảm số lần thực hiện work, nhưng **không phải pure function** vì ghi completed/cached; hai lần gọi cùng đối số rỗng có thể có hành vi khác nhau nếu work có side effect.

Ví dụ này là synchronous. Khi dùng Promise hoặc nhiều tác vụ đồng thời, cần thiết kế thêm **cache in-flight, lỗi, timeout và thời điểm retry**. Không tự áp dụng nguyên xi once cho mọi yêu cầu async.

### 13.4. Hàm bất đồng bộ cũng là một function value

~~~typescript
type User = Readonly<{ id: string; points: number }>;
type UserLoader = (id: string) => Promise<User>;

async function loadAll(
  ids: ReadonlyArray<string>,
  loadUser: UserLoader
): Promise<User[]> {
  return Promise.all(
    ids.map(id => loadUser(id))
  );
}
~~~

Hàm **loadAll** là HOF vì nhận loadUser. loadUser có thể gọi database/network, nên dù nó được truyền như function value, **loadAll vẫn là hoạt động có hiệu ứng** theo môi trường triển khai. Async không đồng nghĩa pure, và function value không làm Promise tự giải quyết lỗi.

### 13.5. Promise.all không giống xử lý tuần tự

~~~typescript
async function loadSequentially(
  ids: ReadonlyArray<string>,
  loadUser: UserLoader
): Promise<User[]> {
  const users: User[] = [];
  for (const id of ids) {
    users.push(await loadUser(id));
  }
  return users;
}
~~~

**loadAll** khởi tạo các lời gọi cho nhiều ID mà không chờ từng lời gọi hoàn tất rồi mới khởi tạo lời gọi kế; Promise.all trả kết quả thành công theo **thứ tự input**, không nhất thiết theo thứ tự hoàn tất. **loadSequentially** chờ từng lời gọi trước khi chuyển sang ID tiếp theo.

Nếu một Promise trong Promise.all reject, Promise.all reject nhưng **không tự hủy những công việc khác đã khởi chạy**. Vì thế khi callback có I/O, cần thêm **max concurrency, timeout, cancellation, rate limit và idempotency** nếu môi trường yêu cầu.

### 13.6. Đừng nhầm Array.map(async ...) với dữ liệu đã xử lý xong

~~~typescript
const ids = ["u1", "u2"];

// Kết quả là Promise<User>[], chưa phải User[]:
const pending: Promise<User>[] =
  ids.map(id => loadUserExample(id));

// loadUserExample là hàm minh họa do ứng dụng cung cấp.
const users: User[] = await Promise.all(pending);
~~~

Đoạn này là **minh họa trong hàm async**, không phải code độc lập vì loadUserExample phải được ứng dụng định nghĩa và await cần ngữ cảnh hợp lệ. Nó cho thấy **function callback có thể trả Promise**, dẫn đến kiểu dữ liệu kết quả là một danh sách Promise.

### 13.7. Callback và vòng đời resource

Một listener giữ tham chiếu đến callback trong thời gian dài có thể kéo dài vòng đời những object mà closure capture. Cần có hợp đồng **unsubscribe/dispose** rõ:

~~~typescript
type Unsubscribe = () => void;

interface EventSource {
  subscribe(
    callback: (message: string) => void
  ): Unsubscribe;
}

// Ví dụ sử dụng API giả định:
// const unsubscribe = source.subscribe(handleMessage);
// ... khi không dùng nữa ...
// unsubscribe();
~~~

Unsubscribe bản thân cũng là **một function value** — một hàm được trả về dùng để thực thi thao tác hủy đăng ký. Đây là một mẫu API phổ biến nhưng hàm unsubscribe có side effects lên bộ đăng ký listener.

### 13.8. Tránh coi callback như quyền thực thi vô hại

Nếu một hàm core nhận callback cho phép ghi dữ liệu hoặc gửi yêu cầu mạng, core có thể **thực thi năng lực gây hiệu ứng** thông qua callback đó. Function value là một loại **capability** khi nó được gắn với quyền truy cập tài nguyên. Để giữ pure core, truyền **giá trị đã được lấy và validate** thay vì quyền gọi I/O không giới hạn; dùng callback có hiệu ứng ở ranh giới orchestrator khi cần.

## 14. Tình huống ứng dụng: khi nào hàm như giá trị thực sự hữu ích?

### 14.1. Tái sử dụng thuật toán với điều kiện thay đổi

Một bộ lọc dùng chung có thể nhận Predicate hoặc function callback:

~~~typescript
type Order = Readonly<{
  id: string;
  amountMinor: number;
  paid: boolean;
}>;

const orders: ReadonlyArray<Order> = [
  { id: "A", amountMinor: 200, paid: false },
  { id: "B", amountMinor: 800, paid: true },
  { id: "C", amountMinor: 1200, paid: true }
];

const largeOrders = orders.filter(
  order => order.amountMinor >= 1000
);
const paidOrders = orders.filter(
  order => order.paid
);

console.log(largeOrders.map(o => o.id)); // ["C"]
console.log(paidOrders.map(o => o.id));  // ["B", "C"]
~~~

Array.filter là **HOF** vì nhận một predicate. Nó không cần một class riêng cho mỗi điều kiện nhỏ. Khi yêu cầu mới là lọc theo nhóm, caller có thể cung cấp callback khác mà không sửa phần duyệt của Array.filter.

### 14.2. Tạo policy đã chốt dữ liệu

~~~typescript
type TaxPolicy = Readonly<{
  version: string;
  basisPoints: number;
}>;

function taxCalculator(policy: TaxPolicy) {
  const rate = policy.basisPoints;
  if (!Number.isSafeInteger(rate) || rate < 0) {
    throw new Error("Policy không hợp lệ");
  }
  return (baseMinor: number): number => {
    const result = Math.floor(baseMinor * rate / 10_000);
    if (!Number.isSafeInteger(baseMinor) ||
        baseMinor < 0 ||
        !Number.isSafeInteger(result)) {
      throw new Error("Amount hoặc result không hợp lệ");
    }
    return result;
  };
}
~~~

Hàm trả về **capture một số rate**. Nếu tax policy được lấy và xác thực tại request boundary, callback có thể tính lại nhiều lần mà không tự hỏi remote config. Đây là ví dụ **data-driven closure**. Trong hệ thống tài chính thực, việc nhân number trước khi làm tròn có thể mất chính xác ở miền lớn: cần loại Money/chính sách rounding phù hợp, có thể dùng bigint hoặc decimal.

### 14.3. Registry của các thao tác được phép

Một hệ thống import có thể chọn thao tác theo cấu hình đã validate:

~~~typescript
type Formatter = (raw: string) => string;

const formatters = new Map<string, Formatter>([
  ["trim", text => text.trim()],
  ["upper", text => text.toUpperCase()],
  ["lower", text => text.toLowerCase()]
]);

function formatByName(
  name: string,
  raw: string
): string {
  const formatter = formatters.get(name);
  if (formatter === undefined) {
    throw new Error("Formatter chưa được hỗ trợ");
  }
  return formatter(raw);
}
~~~

Đây là **cách dùng giá trị hàm như một bản đồ lựa chọn hành vi**, nhưng không được coi tên nhập từ người dùng là lệnh tự do. Chỉ chạy những thao tác đã được cho phép; khi yêu cầu mới có thông tin locale, timezone hoặc policy version, đưa chúng thành input rõ.

### 14.4. So sánh và sắp xếp bằng hàm

~~~typescript
type Person = Readonly<{ name: string; age: number }>;
const people: Person[] = [
  { name: "A", age: 30 },
  { name: "B", age: 20 }
];

const compareByAge = (a: Person, b: Person) => a.age - b.age;
const sorted = [...people].sort(compareByAge);

console.log(sorted.map(p => p.name)); // ["B", "A"]
~~~

Comparator là một **function value** truyền cho Array.sort. Dùng bản sao **[...people]** để tránh sửa mảng people vì Array.sort mặc định **mutates mảng nhận lời gọi**.

Một comparator tốt phải tuân theo các tính chất về nhất quán và thứ tự; callback tùy tiện hoặc có side effects có thể làm kết quả sort khó dự đoán. Với số rất lớn hoặc chính sách tie-breaker, cần xem lại phép so sánh và tính ổn định theo môi trường.

### 14.5. Điều phối lỗi bằng một callback

~~~typescript
type ErrorHandler = (message: string) => void;

function validateName(
  raw: string,
  onError: ErrorHandler
): boolean {
  if (raw.trim().length === 0) {
    onError("Tên rỗng");
    return false;
  }
  return true;
}

validateName("  ", message => console.error(message));
~~~

Hàm validateName có tác dụng phụ **gián tiếp thông qua onError**. Nếu mục tiêu là pure core, thay callback hành động bằng giá trị kết quả:

~~~typescript
type Validation =
  | Readonly<{ ok: true; value: string }>
  | Readonly<{ ok: false; error: string }>;

function validateNamePure(raw: string): Validation {
  const name = raw.trim();
  return name
    ? { ok: true, value: name }
    : { ok: false, error: "Tên rỗng" };
}
~~~

Hai API có hợp đồng khác nhau: một cái **gọi hành động xử lý lỗi**, một cái **trả dữ liệu về lỗi**. Khi dùng callback, phải biết đó là phép tính thuần túy hay quyền thực thi effect.

### 14.6. Hàm trả một hàm để hủy đăng ký

~~~typescript
type Listener = (value: number) => void;

function createEmitter() {
  const listeners = new Set<Listener>();

  return {
    subscribe(listener: Listener): () => void {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    emit(value: number): void {
      for (const listener of listeners) {
        listener(value);
      }
    }
  };
}

const emitter = createEmitter();
const unsubscribe = emitter.subscribe(n => {
  console.log("Nhận:", n);
});
emitter.emit(1); // Nhận: 1
unsubscribe();
emitter.emit(2); // Không còn listener trên.
~~~

Ví dụ này minh họa **callback được lưu trong Set**, lời gọi emit thực thi hàm, và subscribe **trả hàm unsubscribe**. Đây là API có trạng thái và side effects (in console), không phải pure function. Trong production còn phải xét việc listener ném lỗi, gọi unsubscribe khi đang emit, và lifecycle để tránh giữ tài nguyên.

### 14.7. Test double: hàm giả thay cho hệ thống ngoài

~~~typescript
type RateReader = (pair: string) => Promise<number>;

async function fetchConvertedRate(
  pair: string,
  reader: RateReader
): Promise<number> {
  return reader(pair);
}

const fakeReader: RateReader = async pair => {
  if (pair !== "USD/VND") {
    throw new Error("Không có tỷ giá mô phỏng");
  }
  return 25_000;
};
~~~

Việc tiêm reader làm **phụ thuộc I/O tường minh và có thể giả lập**. Nhưng một reader thật vẫn có mạng/timeout; API không tự trở thành pure. Với một phép tính cần deterministic, shell tải tỷ giá một lần rồi truyền **RateSnapshot** vào pure core.

### 14.8. HOF và Strategy object là những cách biểu diễn hành vi có thể phối hợp

Một strategy có thể chứa một hoặc nhiều function values và metadata:

~~~typescript
type PricingStrategy = Readonly<{
  id: string;
  version: string;
  calculate: (amountMinor: number) => number;
  explain: (amountMinor: number) => string;
}>;
~~~

Nếu chỉ cần một predicate nhỏ, truyền thẳng hàm thường đơn giản hơn. Nếu quy tắc có **danh tính, nhiều thao tác liên quan, cấu hình, audit và vòng đời**, một strategy object có thể phù hợp hơn. **First-class functions cho phép** cả hai thiết kế; không bắt buộc chỉ một mẫu.

## 15. Những nhầm lẫn và lỗi thiết kế thường gặp

### 15.1. Nhầm tham chiếu với lời gọi

~~~typescript
function getNumber(): number {
  return 7;
}

function execute(work: () => number): number {
  return work();
}

console.log(execute(getNumber)); // 7
// execute(getNumber());         // Sai kiểu: number không phải callback.
~~~

Phân biệt **giao hành vi để nơi khác gọi** và **giao kết quả đã được tính**.

### 15.2. Tin rằng hàm trong biến luôn pure

~~~typescript
let attempts = 0;
const check = (n: number) => {
  attempts++;
  return n > 0;
};
~~~

Callback check có side effect và kết quả phụ thuộc hành vi ngoài nếu attempts ảnh hưởng tới logic; nó không được xem là pure chỉ vì có cú pháp arrow.

### 15.3. Capture một biến mutable rồi tưởng đã chốt policy

~~~typescript
let minimum = 500;
const accepts = (x: number) => x >= minimum;
minimum = 1000;
~~~

Đây là một closure đọc binding minimum, không phải snapshot của 500. Nếu toàn bộ batch cần một policy nhất quán, chốt **const minimumSnapshot = minimum** rồi tạo callback dùng minimumSnapshot.

### 15.4. Dùng callback mà không công bố số lần gọi

Một HOF gọi callback hai lần để kiểm tra lại, hoặc dừng sớm khi đủ điều kiện, có thể làm code gọi I/O trong callback chạy không đúng số lần dự kiến. Hãy tài liệu hóa **khi nào callback được gọi**, và tránh callback có effect trong những pipeline mà thứ tự/số lần gọi không phải hợp đồng.

### 15.5. Truyền hàm nhưng che một nguồn dữ liệu toàn cục

~~~typescript
// Không thật sự đưa phụ thuộc thời gian thành giá trị:
const expired = (deadline: number) =>
  Date.now() >= deadline;
~~~

Muốn pure core, một hàm rõ hơn là **expired(deadline, now)**, với now được chốt ở application boundary. Tiêm một Clock function giúp test orchestrator, nhưng không tự biến lời gọi đọc thời gian thành pure.

### 15.6. Quá lạm dụng hàm ẩn danh dài

~~~typescript
// Anti-pattern khái quát:
// items.map(item => {
//   // Hàng chục dòng, gọi HTTP, ghi log,
//   // sửa state, catch lỗi, xử lý retry...
// });
~~~

Nếu callback chứa nhiều trách nhiệm, hãy tách thành **hàm có tên, kiểu Result/Command/Decision hoặc một Strategy có hợp đồng rõ**, và đưa I/O ra khỏi pure transformation khi cần.

### 15.7. Lưu hàm trong JSON như thể đó là dữ liệu

Function object không được JSON serialize thành code có thể phục hồi một cách an toàn. Hãy lưu **operation name, policy ID/version, tham số** và chọn implementation đã được duyệt ở runtime. Không dùng eval trên dữ liệu không đáng tin.

### 15.8. So sánh hai hàm bằng source text hoặc dấu bằng

Hai function objects khác nhau có thể tính cùng công thức, còn cùng một function object có thể đọc trạng thái thay đổi và trả khác nhau. So sánh reference hoặc nội dung toString **không chứng minh tương đương ngữ nghĩa**. Dùng test theo hợp đồng và policy metadata khi cần.

### 15.9. Dùng callback có state chia sẻ trong parallel processing

Trong Java, một Predicate capture ArrayList rồi nhiều thread cùng add có thể gây data race hoặc lỗi dữ liệu. Functional interface không tự an toàn song song. Ưu tiên hàm **stateless**, reduction có accumulator riêng và combiner đúng; kiểm tra tài nguyên dùng chung.

### 15.10. Dùng closure để giữ object quá lớn

Một listener lâu dài capture một request context lớn, buffer hoặc model không cần thiết có thể làm object tiếp tục sống. Chỉ capture **dữ liệu cần thiết**, dùng unsubscribe/dispose khi hết vòng đời và kiểm tra heap retention bằng profiler khi có dấu hiệu rò tài nguyên.

### 15.11. Quên lỗi bất đồng bộ

~~~typescript
// Hàm async trả Promise, không trả User trực tiếp:
// const users = ids.map(async id => await loadUser(id));
// users là Promise<User>[], không phải User[].
~~~

Nếu cần đợi, dùng Promise.all hoặc xử lý tuần tự theo yêu cầu; khi gọi song song, giới hạn concurrency và xử lý timeout/cancellation.

### 15.12. Áp dụng composition mà bỏ qua thứ tự nghiệp vụ

Hàm **applyTax(applyDiscount(total))** có thể khác **applyDiscount(applyTax(total))**. Không được đảo thứ tự function values chỉ vì một biểu thức trông cân đối hơn.

### 15.13. Giả định một callback là hàm một đối số

Không đúng. Callback có thể nhận 0, 1, 2 hoặc nhiều đối số; một số API còn truyền thêm index/array/context. Khi chuyển một function có nhiều tham số trực tiếp vào Array.map, phải hiểu callback signature của Array.map.

~~~typescript
// Có thể gây bất ngờ:
// ["1", "2", "3"].map(parseInt)
//
// Array.map truyền (value, index, array);
// parseInt(value, radix) nhận đối số thứ hai là cơ số.

const parsed = ["1", "2", "3"].map(
  text => Number.parseInt(text, 10)
);
console.log(parsed); // [1, 2, 3]
~~~

Khi truyền hàm trực tiếp, **số lượng và ý nghĩa đối số do HOF cung cấp** phải tương thích với hàm nhận; đôi khi cần lambda bọc để ấn định ngữ nghĩa.

### 15.14. Dùng function value thay vì cấu trúc trạng thái có kiểu

Một state machine có mười giai đoạn không nhất thiết nên biểu diễn bằng Map<string,() => void> không kiểm tra. Khi có **trạng thái, lệnh và quy tắc chuyển hợp lệ**, có thể dùng **sum type + pure reducer** để bảo vệ invariant tốt hơn việc gọi callback tùy ý.

### 15.15. Lạm dụng HOF cho bài toán không có điểm thay đổi

Một vòng for ngắn, pure và dễ hiểu vẫn có giá trị. Nếu chỉ một quy tắc không bao giờ cần truyền đi, tạo ba tầng function factory có thể khiến việc debug khó hơn. **Trừu tượng hóa đúng điểm biến thiên thực tế**, không phải tối đa hóa số callback.

### 15.16. Quên ranh giới bảo mật của registry

Một registry có quyền xóa dữ liệu, chuyển tiền hoặc chạy lệnh hệ thống không phải một collection vô hại. **Không để string tùy ý từ client chọn năng lực đặc quyền** khi chưa có authentication, authorization, validation và audit phù hợp.

## 16. Kiểm thử một API sử dụng function values

### 16.1. Test kết quả của hàm được truyền

~~~typescript
function apply(
  operation: (n: number) => number,
  value: number
): number {
  return operation(value);
}

if (apply(n => n + 3, 4) !== 7) {
  throw new Error("Apply sai");
}
if (apply(n => n * 2, 4) !== 8) {
  throw new Error("Apply sai");
}
~~~

Hàm apply cố định cơ chế **gọi callback**. Hai test thể hiện caller có thể thay hành vi và kết quả đúng tương ứng mà không sửa apply.

### 16.2. Test factory tạo những closure độc lập

~~~typescript
function makePrefix(prefix: string): (s: string) => string {
  return text => prefix + text;
}

const first = makePrefix("A:");
const second = makePrefix("B:");

if (first("x") !== "A:x" ||
    second("x") !== "B:x") {
  throw new Error("Closure capture sai");
}
~~~

Đây là phép kiểm tra **mỗi lời gọi factory chốt đầu vào riêng**. Test không cần mock I/O.

### 16.3. Test HOF có short-circuit đúng hợp đồng

~~~typescript
let visited: number[] = [];

const result = firstMatching(
  [1, 4, 8, 9],
  n => {
    visited.push(n);
    return n % 2 === 0;
  }
);

if (result !== 4 ||
    visited.join(",") !== "1,4") {
  throw new Error("Short-circuit sai");
}
~~~

Đoạn này sử dụng firstMatching ở mục 5 và một **callback có side effect chỉ trong test** để quan sát số lần và thứ tự gọi. Trong production, nếu nghiệp vụ không yêu cầu effect, nên dùng predicate thuần túy.

### 16.4. Property-based thinking

Với các function values thuần túy xử lý số nguyên trong miền an toàn, có thể kiểm tra:

- **P1 — Identity:** pipe2(identity, f)(x) và f(x) trả cùng giá trị.
- **P2 — Composition:** compose(f,g)(x) = f(g(x)).
- **P3 — Associativity:** compose(h,compose(g,f))(x) và compose(compose(h,g),f)(x) trả cùng kết quả.
- **P4 — Factory:** makeAdder(delta)(x) = x + delta.
- **P5 — Không đổi input:** một HOF filter nhận ReadonlyArray không sửa dữ liệu nguồn.
- **P6 — Determinism:** callback thuần túy nhận cùng input trả cùng kết quả.
- **P7 — Không có công việc thừa theo hợp đồng:** HOF firstMatching không gọi predicate sau phần tử đầu tiên phù hợp.

Điều kiện cần nói rõ: callback phải có hợp đồng phù hợp, dữ liệu không bị sửa đồng thời và phép số học không đi ra ngoài miền chính xác. Với callback có side effects, những phép biến đổi đại số có thể làm thay đổi dấu vết hiệu ứng khi thực thi.

### 16.5. Test lỗi và input không hợp lệ

Hàm bậc cao có thể nhận null callback trong Java hoặc một function value không đáng tin từ nơi khác. API cần:

- Kiểm tra callback tồn tại và đúng kiểu ở những ranh giới thích hợp.
- Không nuốt lỗi bất ngờ để trả một giá trị giả hợp lệ.
- Nêu rõ callback có thể throw/reject và caller xử lý ra sao.
- Nếu callback có I/O, tách unit test HOF khỏi integration test của adapter.
- Với Promise, kiểm tra cả trường hợp resolve, reject, timeout và cancellation policy khi cần.

### 16.6. Đo hiệu năng đúng đối tượng

Nếu muốn đo chi phí truyền function value, phải giữ **cùng thuật toán, kiểu dữ liệu và số lần gọi callback**. Nếu một phiên bản dùng for trên int[] còn phiên bản kia dùng Array.map/Stream trên boxed objects, kết quả phản ánh nhiều khác biệt chứ không chỉ *function value overhead*.

Trên JVM, JIT có thể inline callback và tối ưu một số allocation; nhưng không có bảo đảm tất cả callback đều miễn phí. Với Java dùng **JMH** cho microbenchmark; với JavaScript/TypeScript cần bộ đo phù hợp runtime, warm-up và workload đại diện. Không đánh đổi độ rõ ràng dựa vào một lần đo thiếu kiểm soát.

## 17. Bài tập thực hành

Mỗi bài nên trả lời **đầu vào, đầu ra, điểm nào là function value, khi nào callback chạy và những side effects có thể có**. Các bài có mã ngắn nên viết thêm test với các trường hợp biên, thay vì chỉ cho một ví dụ thành công.

### Bài 1 — Định nghĩa first-class function

Hãy giải thích bằng lời của bạn “hàm là giá trị hạng nhất” và liệt kê bốn thao tác điển hình có thể thực hiện với một function value. Nó có nghĩa hàm tự động thuần túy không?

### Bài 2 — Phân biệt hàm và kết quả

Cho:

~~~typescript
function price(): number { return 500; }
const a = price;
const b = price();
~~~

Kiểu của a và b khác nhau thế nào? Biểu thức nào đã thực thi thân hàm price?

### Bài 3 — Viết hàm bậc cao

Viết hàm **applyTwice(operation, value)** với operation nhận một số và trả số. Tính applyTwice(x => x + 2, 3). Vì sao applyTwice là HOF mà callback x => x + 2 không phải HOF?

### Bài 4 — Ba khái niệm khác nhau

Phân biệt **lambda**, **closure** và **first-class function** bằng một ví dụ TypeScript. Một lambda không capture biến ngoài có bắt buộc là closure theo cách hiểu thông thường không?

### Bài 5 — Lưu hàm trong mảng

Tạo mảng chứa ba hàm **x+3, x×2, x−1**. Dùng một vòng for gọi từng hàm từ trái sang phải với input 5. Kết quả bao nhiêu?

### Bài 6 — Lưu hàm trong Map

Tạo Map<string,(n:number)=>number> với hai hành động "square" và "double". Viết function run(name,n), xử lý tên không hỗ trợ. Nếu tên đến từ client, còn cần kiểm tra gì?

### Bài 7 — Factory trả hàm

Viết makeMultiplier(factor) trả hàm nhận value. Tạo triple và quadruple, rồi thử chúng trên input 7. Đây có phải ví dụ của HOF không?

### Bài 8 — Partial application và currying

Viết add(a,b) và cách tạo hàm addFive bằng partial application. Sau đó viết phiên bản curried addCurried(a)(b). Phân biệt hai kỹ thuật.

### Bài 9 — Closure mutable

~~~typescript
let minimum = 500;
const accepted = (n: number) => n >= minimum;
minimum = 1000;
console.log(accepted(700));
~~~

Chương trình in gì? Vì sao closure không tự bảo đảm snapshot? Hãy sửa để giữ ngưỡng 500.

### Bài 10 — Stateful closure

Viết createCounter() trả hàm không tham số tăng count rồi trả count. Hai counter độc lập có chia sẻ biến count không? Hàm counter có pure không?

### Bài 11 — Composition và thứ tự

Cho plusTwo(x)=x+2, timesThree(x)=3x. Tính **compose(timesThree,plusTwo)(4)** và **compose(plusTwo,timesThree)(4)**. Có được hoán đổi thứ tự chỉ vì cả hai là hàm không?

### Bài 12 — Identity

Viết identity<T>(value:T):T và chứng minh với một hàm pure f rằng compose(f,identity) và compose(identity,f) cho kết quả tương đương khi kiểu tương thích.

### Bài 13 — Java functional interface

Trong Java 8, kiểu **Function<String,Integer>**, **Predicate<Integer>**, **Consumer<String>**, **Supplier<Long>** dùng để làm gì? Vì sao Consumer thường dễ có side effect?

### Bài 14 — Java target typing

Vì sao biểu thức **IntUnaryOperator inc = n -> n + 1** hợp lệ, còn gán lambda không ép kiểu trực tiếp cho Object thường không hợp lệ? Target type của lambda cung cấp những thông tin gì?

### Bài 15 — Java effectively final

Một lambda Java capture int offset rồi cố gán offset=10 sau đó. Điều gì xảy ra khi biên dịch? Nếu capture một ArrayList final rồi gọi add, điều đó có làm callback pure không?

### Bài 16 — Java method reference

Viết một Function<String,Integer> dùng **String::length**. So sánh việc truyền method reference với việc gọi "abc".length() rồi truyền số 3.

### Bài 17 — Python late binding

Giải thích kết quả khi tạo **[lambda x: x+i for i in range(3)]** trong Python và gọi từng hàm với input 10 sau vòng lặp. Nêu một cách tạo ba hàm lần lượt cộng 0, 1, 2.

### Bài 18 — Array.map(parseInt)

Vì sao **["1","2","3"].map(parseInt)** có thể cho kết quả không mong muốn? Hãy sửa bằng callback rõ tham số và cơ số.

### Bài 19 — So sánh hàm

Hai hàm **x => x*2** được tạo riêng có thể trả cùng kết quả. Vì sao so sánh **a === b** có thể false? Trong thiết kế policy cần dùng dữ liệu gì làm danh tính ổn định?

### Bài 20 — JSON và function values

Nếu object có field id và field calculate chứa một function, điều gì xảy ra khi JSON.stringify trong JavaScript? Bạn sẽ thiết kế format cấu hình có thể lưu và tải lại như thế nào?

### Bài 21 — Thunk và lazy evaluation

Viết withFallback(value, fallback) nhận callback không tham số. Hãy chứng minh fallback **không chạy** khi value đã tồn tại. Một callback được truyền có mặc định sẽ chạy đúng một lần không?

### Bài 22 — Callback async

Một hàm nhận UserLoader(id) trả Promise<User>. Vì sao ids.map(loadUser) không tạo trực tiếp User[]? Phân biệt Promise.all với vòng for dùng await tuần tự về thứ tự bắt đầu và xử lý lỗi.

### Bài 23 — Listener lifetime

Một event listener capture mảng rất lớn và được giữ trong registry suốt vòng đời ứng dụng. Nguy cơ gì có thể xảy ra? Một hàm unsubscribe được trả về giải quyết vấn đề nào?

### Bài 24 — HOF và purity

Một Predicate<Line> Java gọi database rồi trả true/false; một Strategy object khác giữ immutable threshold. Cả hai có phải pure không? Vì sao cách truyền hành vi không tự bảo đảm tính thuần túy?

### Bài 25 — Property-based tests

Hãy đưa ra ít nhất bốn thuộc tính có thể kiểm tra cho hàm makeAdder, compose, countWhere và firstMatching khi callback thuần túy và dữ liệu hợp lệ.

### Bài 26 — Thiết kế mini pipeline

Một API nhận danh sách số nguyên, cần **lọc số dương**, **nhân đôi** và **cộng tổng**. Thiết kế một pipeline bằng các function values và một phiên bản dùng vòng for. Xác định chỗ nào là HOF, nơi nào sử dụng function value, các trường hợp biên và nguy cơ overflow/side effect.

## 18. Gợi ý đáp án và tiêu chí tự đánh giá

### Bài 1 — Hàm như giá trị

First-class function nghĩa là ngôn ngữ cho phép sử dụng hàm trong những vai trò vốn dành cho giá trị: **gán vào biến**, **truyền làm đối số**, **trả từ một hàm** và **lưu trong object/collection**. Không có ràng buộc rằng function value phải thuần túy: một hàm có thể ghi log, đọc clock hoặc sửa shared state.

### Bài 2 — Hàm và kết quả

- **a** có kiểu **() => number**: nó tham chiếu đến hàm price.
- **b** có kiểu **number** và giá trị 500: lời gọi price() đã thực thi thân hàm.
- Gọi **a()** về sau cũng trả 500 trong ví dụ này.

Truyền a cho một API nhận callback hợp lệ; truyền b cho cùng API không hợp lệ theo kiểu.

### Bài 3 — Higher-order function

~~~typescript
function applyTwice(
  operation: (value: number) => number,
  initial: number
): number {
  return operation(operation(initial));
}

const answer = applyTwice(n => n + 2, 3);
console.log(answer); // 7
~~~

applyTwice là HOF vì **nhận hàm operation**. Callback n => n + 2 nhận number và trả number nên không phải HOF theo định nghĩa nhận/trả hàm, dù nó là một **function value**.

### Bài 4 — Lambda và closure

**Lambda** là cách viết hàm bằng biểu thức; **first-class function** là khả năng coi hàm như giá trị; **closure** liên quan đến lexical environment mà hàm tham chiếu:

~~~typescript
const double = (n: number) => n * 2; // Lambda không cần capture.

function makeAdder(delta: number) {
  return (n: number) => n + delta; // Capture delta.
}

const addFive = makeAdder(5); // Function value.
~~~

Theo nhiều mô tả runtime, cả một hàm không capture cũng được tạo trong lexical environment; nhưng trong thảo luận thiết kế, ta thường nhấn mạnh **closure capture các binding bên ngoài cần dùng**. Không nên đánh đồng cú pháp lambda với việc có shared mutable state.

### Bài 5 — Mảng hàm

~~~typescript
const steps = [
  (n: number) => n + 3,
  (n: number) => n * 2,
  (n: number) => n - 1
];

let value = 5;
for (const step of steps) {
  value = step(value);
}
console.log(value); // 15
~~~

Thứ tự là **5 → 8 → 16 → 15**. Trong lúc tạo mảng, các hàm chưa tự thực thi.

### Bài 6 — Map registry

~~~typescript
const registry = new Map<string, (n: number) => number>([
  ["square", n => n * n],
  ["double", n => n * 2]
]);

function run(name: string, value: number): number {
  const action = registry.get(name);
  if (!action) throw new Error("Thao tác không hỗ trợ");
  return action(value);
}

console.log(run("square", 4)); // 16
~~~

Đây là một **allowlist hai thao tác**. Nếu tên đến từ client, shell phải kiểm tra authentication/authorization khi cần, validate tên và input, không cho registry chứa những năng lực đặc quyền ngoài nhu cầu.

### Bài 7 — Factory và HOF

~~~typescript
function makeMultiplier(factor: number) {
  return (value: number) => value * factor;
}

const triple = makeMultiplier(3);
const quadruple = makeMultiplier(4);
console.log(triple(7));    // 21
console.log(quadruple(7)); // 28
~~~

makeMultiplier là HOF vì **trả về một hàm**. triple và quadruple chỉ nhận/trả number, không phải HOF. Chúng là các function values tạo bởi closure.

### Bài 8 — Currying và partial application

~~~typescript
function add(a: number, b: number): number {
  return a + b;
}

const addFive = (b: number) => add(5, b);
const addCurried =
  (a: number) => (b: number) => a + b;

console.log(addFive(4));       // 9
console.log(addCurried(5)(4)); // 9
~~~

Partial application cố định một hoặc nhiều tham số. Currying biến chữ ký nhiều tham số thành các lời gọi nhận từng tham số một. Một hàm đã curried dễ được partial-apply nhưng hai thuật ngữ không hoàn toàn thay thế nhau.

### Bài 9 — Closure với binding mutable

Chương trình in **false**, vì minimum đã là 1000 khi callback được gọi. Closure tham chiếu binding, không tự chốt giá trị ban đầu. Cách sửa:

~~~typescript
let minimum = 500;
const snapshot = minimum;
const accepted = (n: number) => n >= snapshot;

minimum = 1000;
console.log(accepted(700)); // true
~~~

Với object mutable thay cho number, cần copy/ownership phù hợp chứ không chỉ tạo biến const giữ tham chiếu.

### Bài 10 — Counter có trạng thái

~~~typescript
function createCounter(): () => number {
  let count = 0;
  return () => ++count;
}

const a = createCounter();
const b = createCounter();
console.log(a(), a(), b()); // 1 2 1
~~~

Mỗi lần gọi createCounter tạo một lexical environment mới, nên **a và b giữ count riêng**. Counter không pure vì cùng đối số rỗng mà kết quả thay đổi qua các lần gọi.

### Bài 11 — Thứ tự composition

- compose(timesThree,plusTwo)(4) = timesThree(6) = **18**.
- compose(plusTwo,timesThree)(4) = plusTwo(12) = **14**.

Không hoán đổi được vì **phép hợp thành không có tính giao hoán nói chung**.

### Bài 12 — Hàm đồng nhất

~~~typescript
function identity<T>(value: T): T {
  return value;
}
~~~

Với f thuần túy, f(identity(x)) = f(x) và identity(f(x)) = f(x) trong miền hợp lệ. Vì vậy hàm đồng nhất không làm thay đổi kết quả của chuỗi hợp thành. Hãy chú ý tính tương thích kiểu khi f biến đổi A thành B: identity phải phù hợp với kiểu tại vị trí nó được dùng.

### Bài 13 — Functional interfaces Java

- **Function<String,Integer>** nhận String và trả Integer, ví dụ độ dài.
- **Predicate<Integer>** nhận Integer và trả boolean.
- **Consumer<String>** nhận String và không trả kết quả hữu ích (void), ví dụ ghi log.
- **Supplier<Long>** nhận không đối số và cung cấp Long khi gọi.

Consumer thường được dùng cho hành động như in, gửi thông báo hoặc sửa state, nhưng **interface không bắt buộc nó phải có side effect**. Phân biệt *mục đích sử dụng thường gặp* với bảo đảm kiểu.

### Bài 14 — Java target typing

Biểu thức **n -> n + 1** không chỉ định độc lập kiểu của n và phương thức giao diện. Khi gán cho IntUnaryOperator, compiler biết **n là int**, hàm trả int và phải tương thích với **applyAsInt(int)**. Vì vậy:

~~~java
java.util.function.IntUnaryOperator inc =
    n -> n + 1;

// Không thể trực tiếp gán lambda không có target
// functional interface thích hợp cho Object:
// Object wrong = n -> n + 1;
~~~

Có thể ép kiểu lambda qua một functional interface khi API thật sự yêu cầu một Object, nhưng như vậy **mất thông tin hợp đồng có thể gọi ở cấp Object**. Trong thiết kế Java, khai báo tham số bằng interface đúng là cách rõ hơn.

### Bài 15 — Java effectively final

Nếu một biến cục bộ offset được lambda capture rồi gán lại, compiler báo lỗi vì offset không còn **effectively final**. Capturing một ArrayList qua tham chiếu final vẫn cho phép thay đổi nội dung List nếu object mutable, nên callback gọi list.add(...) **có side effect** và có thể cần kiểm soát concurrency.

### Bài 16 — Java method reference

~~~java
java.util.function.Function<String, Integer> length =
    String::length;

int a = length.apply("abc"); // 3
int b = "abc".length();      // 3
~~~

**String::length** trong ngữ cảnh target type tạo hành vi có thể gọi về sau. **"abc".length()** là biểu thức đã thực thi, trả int 3. Hai thứ có thể cho cùng một kết quả cụ thể nhưng không có cùng kiểu và vai trò.

### Bài 17 — Python late binding

Ba closure tạo trong list comprehension dùng cùng binding i, nên gọi sau đó với 10 thường cho **[12, 12, 12]**. Có thể chốt i bằng đối số mặc định:

~~~python
operations = [
    lambda x, i=i: x + i
    for i in range(3)
]
print([f(10) for f in operations])  # [10, 11, 12]
~~~

Ví dụ cho thấy lexical binding/capture semantics có thể khác nhau giữa các ngôn ngữ. Không suy rằng mọi lambda tự sao chép giá trị biến khi được tạo.

### Bài 18 — parseInt trong Array.map

~~~typescript
const unexpected = ["1", "2", "3"].map(parseInt);
// [1, NaN, NaN]

const expected = ["1", "2", "3"].map(
  text => Number.parseInt(text, 10)
);
// [1, 2, 3]
~~~

Array.map truyền **(value, index, array)**, còn parseInt nhận đối số thứ hai là **radix**. Index 0, 1, 2 bị đưa vào vị trí cơ số. Bọc lại bằng lambda giúp chỉ truyền string và cơ số 10 rõ nghĩa.

### Bài 19 — Function identity

**a === b** kiểm tra cùng object hay không, không kiểm tra tương đương toán học của hai hàm. Hai biểu thức arrow tạo hai function objects riêng thường có identity khác nhau dù cùng công thức. Nếu cần lưu/lựa chọn chính sách có thể truy vết, dùng **policy ID, version, cấu hình bất biến và test hợp đồng**, không dùng so sánh source text.

### Bài 20 — Serialize hàm

JSON.stringify bỏ qua function-valued property trong object. Ví dụ:

~~~typescript
const config = {
  id: "double",
  calculate: (n: number) => n * 2
};
console.log(JSON.stringify(config)); // {"id":"double"}
~~~

Thiết kế tốt hơn:

~~~json
{
  "operation": "multiply",
  "factor": 2,
  "schemaVersion": 1
}
~~~

Khi đọc lại, **validate schema**, chọn implementation từ registry đã được phép và truyền factor như dữ liệu. Không khôi phục function bằng eval từ nội dung cấu hình không đáng tin.

### Bài 21 — Thunk

~~~typescript
function withFallback<T>(
  value: T | undefined,
  fallback: () => T
): T {
  return value === undefined ? fallback() : value;
}

const result = withFallback(
  5,
  () => {
    throw new Error("Fallback không được chạy");
  }
);
console.log(result); // 5
~~~

Callback không chạy khi value đã có. **Không có cam kết callback luôn chạy đúng một lần** chỉ vì được truyền: HOF quyết định số lần gọi và có thể không gọi. Cần đọc hợp đồng API.

### Bài 22 — Async callback

Một callback loadUser trả **Promise<User>**, nên Array.map tạo **Promise<User>[]**. Promise.all nhận danh sách Promise và trả Promise kết quả khi tất cả thành công, giữ **thứ tự kết quả tương ứng thứ tự input**. Các lời gọi được khởi tạo không chờ từng cái hoàn tất; lỗi ở một Promise làm Promise.all reject nhưng không tự hủy các yêu cầu khác.

Vòng for với await mỗi lần xử lý **tuần tự**; phù hợp nếu cần thứ tự thực thi hoặc giới hạn rate nhưng có thể tăng tổng latency. Không có lựa chọn nào đúng cho mọi API: cần xét **max concurrency, retry, timeout và idempotency**.

### Bài 23 — Listener và bộ nhớ

Callback có thể giữ tham chiếu tới mảng lớn, làm mảng tiếp tục tồn tại dù request tạo ra nó đã kết thúc, gây **memory retention/leak** nếu quên hủy đăng ký. Hàm unsubscribe được trả về giúp caller **xóa listener khỏi registry** khi không dùng nữa. Nó là một function value nhưng thường **có side effect** lên registry.

### Bài 24 — HOF, Strategy và purity

Predicate gọi database **không thuần túy** dù có kiểu functional interface, vì kết quả và lỗi phụ thuộc vào dữ liệu/connection bên ngoài. Strategy chỉ giữ immutable threshold và có phương thức so sánh số thuần túy **có thể là pure** nếu không còn side effect nào khác. OO object và function values đều có thể thuần túy hoặc không; kiểu truyền hành vi **không tự quyết định**.

### Bài 25 — Property-based tests

Các thuộc tính có thể kiểm tra:

1. makeAdder(delta)(x) = x+delta với số học hợp lệ.
2. compose(f,g)(x) = f(g(x)).
3. compose(identity,f)(x) = f(x) và compose(f,identity)(x) = f(x) khi kiểu tương thích.
4. countWhere(values, luônFalse) = 0.
5. countWhere(values, luônTrue) = values.length.
6. firstMatching trả phần tử **đầu tiên** thỏa predicate hoặc undefined khi không có.
7. firstMatching không gọi predicate sau phần tử đã chọn theo cách cài trong bài.
8. Các hàm thuần túy không sửa input và cùng đầu vào cho kết quả tương đương.

Các phép thử phải quản lý miền số, dữ liệu bất biến và những trường hợp null/undefined theo hợp đồng của từng API.

### Bài 26 — Một mini pipeline

Một cách dùng function values:

~~~typescript
const positive = (n: number) => n > 0;
const double = (n: number) => n * 2;
const add = (sum: number, n: number) => sum + n;

function viaPipeline(
  values: ReadonlyArray<number>
): number {
  return values
    .filter(positive)
    .map(double)
    .reduce(add, 0);
}
~~~

Phiên bản một vòng for:

~~~typescript
function viaLoop(
  values: ReadonlyArray<number>
): number {
  let total = 0;
  for (const n of values) {
    if (n > 0) {
      total += n * 2;
    }
  }
  return total;
}

console.log(viaPipeline([-1, 2, 3])); // 10
console.log(viaLoop([-1, 2, 3]));     // 10
console.log(viaPipeline([]));         // 0
~~~

**Array.filter/map/reduce** là HOF vì nhận function values làm tham số. **positive/double/add** là các callback. **viaLoop** không nhận/trả hàm nhưng vẫn có thể thuần túy quan sát được với dữ liệu hợp lệ và ổn định.

Hai phiên bản cần cùng chính sách về **NaN, Infinity, số không nguyên, overflow, rounding và việc không sửa input**. Với các số lớn hơn miền Number safe integer, kết quả có thể sai về mặt tài chính; phải validate dữ liệu và dùng kiểu số phù hợp. Khi dữ liệu lớn, bản dùng Array.filter/map có thể cấp phát mảng trung gian; không suy kết luận hiệu năng khi chưa đo.

## 19. Tổng kết: hàm có thể được di chuyển và hợp thành như dữ liệu

### 19.1. Bản đồ tư duy

~~~mermaid
flowchart TD
    A["Hàm như giá trị hạng nhất"] --> B["Gán vào biến"]
    A --> C["Truyền làm tham số"]
    A --> D["Trả từ hàm khác"]
    A --> E["Lưu trong List / Map / Object"]
    C --> F["Higher-order function"]
    D --> G["Closure / Factory / Partial application"]
    F --> H["map / filter / reduce / callback"]
    G --> I["Cấu hình hành vi theo dữ liệu"]
    B --> J["Function composition"]
    E --> J
    H --> K["Pure functions khi không có effect"]
    I --> K
    K --> L["Dễ kiểm thử, tái sử dụng và suy luận"]
~~~

Sơ đồ nêu **khả năng thiết kế**, không khẳng định mọi hàm trong bốn vai trò đều pure. Khi callback đọc clock hoặc gọi network, cần tách hiệu ứng và kiểm soát lifecycle.

### 19.2. Checklist đọc và review code

| Câu hỏi | Vì sao cần kiểm tra? |
| --- | --- |
| Đây là function value hay kết quả gọi hàm? | Tránh gọi quá sớm hoặc truyền sai kiểu |
| HOF sẽ gọi callback khi nào và bao nhiêu lần? | Quyết định correctness và side effects |
| Callback có capture biến mutable không? | Tránh kết quả thay đổi ngoài ý muốn |
| Có cần chốt immutable snapshot không? | Giúp một request nhất quán |
| API có kiểu function rõ không? | Kiểm tra tương thích input/output |
| Có thể đặt tên hành vi cho dễ hiểu hơn không? | Tránh lambda dài khó bảo trì |
| Có cần policy object thay vì nhiều callback? | Khi có metadata, version, nhiều phép toán |
| Composition có đúng thứ tự không? | Thứ tự thay đổi kết quả nghiệp vụ |
| Có lỗi/Promise cần xử lý? | Không mất lỗi async hoặc giả định dữ liệu đã sẵn sàng |
| Callback có giữ tài nguyên quá lâu? | Tránh memory retention và rò listener |
| Registry có quyền đặc biệt không? | Bảo vệ authentication/authorization |
| Function có được serialize/cache sai cách không? | Phân biệt danh tính hàm và dữ liệu domain |
| Có đang nhầm cú pháp hàm với purity? | Kiểm tra I/O, trạng thái chia sẻ và mutation |

### 19.3. Tóm tắt các khái niệm cốt lõi

1. **First-class function**: hàm có thể dùng như giá trị — gán, truyền, trả về, lưu và gọi sau.
2. **Higher-order function**: hàm nhận hoặc trả một hàm; nó tận dụng khả năng truyền hành vi.
3. **Lambda/anonymous function**: cú pháp để biểu diễn hàm; không phải điều kiện duy nhất để dùng hàm hạng nhất.
4. **Closure**: một hàm giữ khả năng tham chiếu tới môi trường lexical, có thể giữ giá trị bất biến hoặc trạng thái mutable.
5. **Composition**: ghép các function values tương thích kiểu; phải giữ đúng thứ tự và hợp đồng lỗi.
6. **Purity**: tính chất của hành vi quan sát được, không phải của cú pháp arrow, for hay interface.
7. **Java functional interface**: mô hình API Java 8+ để truyền hành vi thông qua các đối tượng có một abstract method.
8. **Callback hiệu ứng**: hàm được truyền vẫn có thể gọi I/O, ném lỗi, chạy async hoặc giữ tài nguyên; phải có ranh giới.

### 19.4. Kết luận

**Hàm là giá trị hạng nhất** nghĩa là chương trình có thể **mang một hành vi đi qua nhiều vị trí** như mang một giá trị khác: đặt tên, giữ trong cấu trúc dữ liệu, truyền cho thuật toán tổng quát, trả ra từ một factory rồi gọi khi cần. Đây là nền tảng trực tiếp để xây **hàm bậc cao, callback, closure, currying, partial application và function composition**.

Điểm mấu chốt không phải viết mọi thứ bằng lambda, mà là hiểu **hành vi nào cần được thay thế hoặc hợp thành**, **khi nào nó được gọi**, **nó phụ thuộc vào giá trị nào**, và **nó có tác dụng phụ hay không**. Khi những ranh giới này rõ ràng, function values trở thành công cụ thực dụng giúp thiết kế phần mềm có thể kiểm thử, tái sử dụng và dễ suy luận hơn, đồng thời vẫn phối hợp tốt với vòng lặp, đối tượng chiến lược và các lớp ứng dụng có I/O.
