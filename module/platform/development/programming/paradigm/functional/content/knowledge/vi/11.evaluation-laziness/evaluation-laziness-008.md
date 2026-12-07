# Tác dụng phụ bị trì hoãn và cách thay đổi thứ tự quan sát

Một biểu thức có thể **được tạo ra lúc này nhưng chỉ được đánh giá lúc khác**. Đây là ý tưởng cốt lõi của *lazy evaluation* (đánh giá lười). Trong lập trình hàm, tính lười cho phép trì hoãn việc tính toán và chỉ tạo những giá trị thực sự cần. Tuy nhiên, khi phần tính toán chứa **tác dụng phụ** (*side effect*) như ghi log, gọi API, sửa biến dùng chung hoặc ném lỗi, việc trì hoãn còn làm thay đổi **thời điểm và thứ tự những gì người ngoài có thể quan sát**.

Ví dụ, hai đoạn mã cùng trả về `[4, 6]` chưa chắc tương đương nếu một đoạn ghi ba dòng log lúc tạo pipeline, còn đoạn kia ghi hai dòng khi pipeline được tiêu thụ. Sự khác biệt này quan trọng với kiểm thử, xử lý tài nguyên, luồng dữ liệu, giao dịch và hiệu năng.

Bài học thuộc phần **Đánh giá và tính lười** của module **Functional Programming**. Mục tiêu là hiểu khi nào hiệu ứng xảy ra, vì sao thay đổi thứ tự đánh giá có thể làm thay đổi hành vi, và cách thiết kế ranh giới rõ ràng giữa **mô tả phép tính**, **thực thi phép tính** và **tác dụng phụ**. Các ví dụ dùng JavaScript/TypeScript để có thể quan sát trực tiếp; với ngôn ngữ thuần và lười mặc định như Haskell, quy tắc thực thi hiệu ứng cần được nhìn theo cơ chế riêng của ngôn ngữ.

## 1. Phân biệt tạo biểu thức, đánh giá và quan sát

Hãy xét ba thời điểm khác nhau:

1. **Xây dựng phép tính**: tạo một hàm, generator, biểu thức hoặc kế hoạch xử lý.
2. **Yêu cầu kết quả**: gọi hàm, gọi `next()`, duyệt iterator hoặc chạy một tác vụ đã mô tả.
3. **Quan sát kết quả hoặc hiệu ứng**: nhận giá trị trả về, thấy dòng log, biến được sửa, HTTP request được gửi hoặc lỗi được phát ra.

Trong chương trình đánh giá nghiêm ngặt (*strict/eager*) như JavaScript thông thường, đối số của lời gọi hàm được đánh giá trước khi vào thân hàm:

~~~ts
const events: string[] = [];

function produceNumber(): number {
  events.push("produce");
  return 10;
}

function double(n: number): number {
  events.push("double");
  return n * 2;
}

const answer = double(produceNumber());

console.assert(answer === 20);
console.assert(events.join(",") === "produce,double");
~~~

Ngược lại, khi truyền **một hàm không tham số** (*thunk*) thay cho giá trị đã tính, người gọi có thể quyết định thời điểm đánh giá:

~~~ts
const events: string[] = [];

function produceNumber(): number {
  events.push("produce");
  return 10;
}

const deferred: () => number = () => produceNumber();

console.assert(events.length === 0); // Mới tạo phép tính.
const result = deferred();           // Đánh giá tại đây.
console.assert(result === 10);
console.assert(events.join(",") === "produce");
~~~

**Điểm phân biệt:** một thunk là **khả năng chạy một phép tính sau này**, còn một giá trị đã tính là **kết quả**. Việc gói lời gọi trong hàm trì hoãn cả phép tính lẫn hiệu ứng nằm bên trong; nó không biến phép tính có hiệu ứng thành hàm thuần.

### Các chiến lược đánh giá thường gặp

| Chiến lược | Ý tưởng | Hệ quả thường gặp |
| --- | --- | --- |
| *Call by value* | Tính đối số trước khi gọi hàm | Hiệu ứng trong đối số xảy ra trước khi thân hàm bắt đầu |
| *Call by name* | Dùng lại biểu thức chưa tính mỗi khi cần | Một biểu thức có thể bị đánh giá nhiều lần |
| *Call by need* | Trì hoãn, sau đó ghi nhớ kết quả khi cần lần đầu | Các lần dùng tiếp thường chia sẻ kết quả đã tính |
| *Explicit thunk* | Lập trình viên tự bọc phép tính trong hàm | Khi nào gọi và có gọi bao nhiêu lần do mã quyết định |

Đây là các **mô hình đánh giá**, không phải tên gọi thay thế cho mọi iterator hay Promise. Một hệ thống có thể kết hợp nhiều cơ chế: JavaScript đánh giá đối số theo kiểu eager, nhưng generator có thân hàm trì hoãn; thư viện cũng có thể tạo API lazy trên một ngôn ngữ eager.

## 2. Tác dụng phụ là điều người quan sát có thể nhận ra

Trong mô hình lập trình hàm, hàm thuần (*pure function*) được xác định bởi **đầu vào và giá trị trả về**; gọi nó không gây thay đổi quan sát được ở trạng thái bên ngoài. Ví dụ:

~~~ts
const square = (n: number): number => n * n;

square(3); // 9
square(3); // 9, không đổi trạng thái bên ngoài
~~~

Ngược lại, những hành vi sau là tác dụng phụ hoặc phụ thuộc vào môi trường:

- Thay đổi biến toàn cục hay đối tượng được nhiều nơi cùng giữ tham chiếu.
- Ghi log, hiển thị thông báo, đọc/ghi tệp và gửi yêu cầu mạng.
- Đọc đồng hồ hoặc nguồn ngẫu nhiên khiến kết quả không chỉ phụ thuộc đối số.
- Mở, sử dụng và đóng tài nguyên bên ngoài.
- Ném lỗi ra nơi gọi; dù không nhất thiết thay đổi trạng thái, lỗi vẫn là một **kết quả điều khiển quan sát được** và thời điểm phát sinh lỗi có thể quan trọng.

Ví dụ:

~~~ts
let totalCalls = 0;

function trackedSquare(n: number): number {
  totalCalls += 1;
  return n * n;
}

trackedSquare(3); // 9; totalCalls = 1
trackedSquare(3); // 9; totalCalls = 2
~~~

Hai lời gọi trả cùng `9`, nhưng chương trình có thể đọc `totalCalls` và phân biệt chúng. Vì vậy, **“cùng giá trị trả về” chưa đủ để kết luận hai phép tính tương đương về hành vi**.

Với các phép biến đổi thuần, có thể thay một lời gọi bằng giá trị của nó mà không làm đổi ý nghĩa chương trình (*referential transparency*). Với phép tính có hiệu ứng, việc gọi **bao nhiêu lần, vào lúc nào và theo thứ tự nào** cũng là một phần của hành vi.

## 3. Generator: hiệu ứng nằm trong thân hàm chỉ xuất hiện khi tiêu thụ

Trong JavaScript, gọi một *generator function* tạo ra một đối tượng iterator; thân generator **chưa chạy** cho tới khi gọi `next()`. Khi gặp `yield`, generator tạm dừng và tiếp tục từ đó ở lần gọi `next()` kế tiếp.

~~~ts
const trace: string[] = [];

function* makeNumbers(): Generator<number> {
  trace.push("bắt đầu");
  yield 10;
  trace.push("sau số 10");
  yield 20;
  trace.push("kết thúc");
}

const iterator = makeNumbers();
console.assert(trace.length === 0); // Chưa chạy thân generator.

console.assert(iterator.next().value === 10);
console.assert(trace.join("|") === "bắt đầu");

console.assert(iterator.next().value === 20);
console.assert(trace.join("|") === "bắt đầu|sau số 10");

iterator.next(); // Hoàn tất generator.
console.assert(trace.join("|") ===
  "bắt đầu|sau số 10|kết thúc");
~~~

Trục thời gian:

~~~text
Tạo iterator         next() thứ nhất       next() thứ hai        next() thứ ba
      │                    │                     │                     │
      ▼                    ▼                     ▼                     ▼
  chưa có log        "bắt đầu"; yield 10   "sau số 10"; yield 20   "kết thúc"
~~~

Điều này khác với `Array.prototype.map()`, vốn gọi callback trong lần thực thi `map` và tạo ngay mảng kết quả. Generator thường có ích khi nguồn dữ liệu lớn, giá trị tính tốn kém hoặc người gọi chỉ cần một phần kết quả. Nhưng nếu callback ghi log hay thay đổi trạng thái, **sự trì hoãn cũng áp dụng cho những hiệu ứng ấy**.

### Tạo đường ống lười bằng generator

~~~ts
function* mapLazy<A, B>(
  input: Iterable<A>,
  transform: (value: A) => B
): Generator<B> {
  for (const value of input) {
    yield transform(value);
  }
}

function* filterLazy<A>(
  input: Iterable<A>,
  predicate: (value: A) => boolean
): Generator<A> {
  for (const value of input) {
    if (predicate(value)) yield value;
  }
}

const trace: string[] = [];

const pipeline = filterLazy(
  mapLazy([1, 2, 3], (value) => {
    trace.push("map " + value);
    return value * 2;
  }),
  (value) => {
    trace.push("filter " + value);
    return value > 2;
  }
);

console.assert(trace.length === 0);

console.assert(pipeline.next().value === 4);
console.assert(trace.join("|") ===
  "map 1|filter 2|map 2|filter 4");

console.assert(pipeline.next().value === 6);
console.assert(trace[trace.length - 1] === "filter 6");
~~~

Để lấy kết quả đầu tiên, `filterLazy` phải yêu cầu `mapLazy` xử lý phần tử `1`, loại `2`, rồi xử lý phần tử `2` và giữ `4`. Hai bước **đan xen theo từng phần tử**. Nếu cùng callback được chạy qua mảng eager như `[1,2,3].map(...).filter(...)`, toàn bộ ba lần `map` diễn ra trước khi bắt đầu những lần `filter`. Kết quả cuối có thể giống, nhưng **thứ tự các log khác nhau**.

Đây là nguyên nhân không thể đánh đồng “mảng kết quả cuối cùng đúng” với “thời điểm thực thi không thay đổi”.

## 4. Tái sắp xếp pipeline có thể giữ giá trị nhưng đổi hiệu ứng

Giả sử quy tắc nghiệp vụ là lấy các số lớn hơn `1` rồi nhân đôi. Hai cách sau cho cùng danh sách `[4, 6]`:

~~~ts
const numbers = [1, 2, 3];

const first = numbers
  .map((n) => n * 2)
  .filter((n) => n > 2);

const second = numbers
  .filter((n) => n > 1)
  .map((n) => n * 2);

console.assert(JSON.stringify(first) === JSON.stringify(second));
~~~

Sự tương đương này đúng vì điều kiện đã được chuyển từ `2n > 2` về `n > 1`, không phải vì `map` và `filter` luôn có thể đổi chỗ tùy ý. Khi thêm log vào bước nhân đôi:

~~~ts
const trace1: string[] = [];
const result1 = [1, 2, 3]
  .map((n) => {
    trace1.push("x2 " + n);
    return n * 2;
  })
  .filter((n) => n > 2);

const trace2: string[] = [];
const result2 = [1, 2, 3]
  .filter((n) => n > 1)
  .map((n) => {
    trace2.push("x2 " + n);
    return n * 2;
  });

console.assert(JSON.stringify(result1) === JSON.stringify(result2));
console.assert(trace1.join(",") === "x2 1,x2 2,x2 3");
console.assert(trace2.join(",") === "x2 2,x2 3");
~~~

Sau thay đổi, phép nhân đôi được thực hiện **ít lần hơn**. Điều này thường là một tối ưu tốt nếu hàm thuần. Nhưng nếu `map` ghi sự kiện kiểm toán, tính tiền theo lượt gọi API hoặc tạo mã ngẫu nhiên, việc bỏ bớt những lần thực hiện có thể làm đổi nghiệp vụ. 

Muốn đổi thứ tự các phép biến đổi an toàn, cần xem cả:

1. **Ý nghĩa kết quả**: quy tắc lọc trước và sau có thật sự tương đương không?
2. **Tính thuần của các bước**: callback có đọc hoặc thay đổi trạng thái ngoài không?
3. **Hành vi khi lỗi**: bước nào có thể ném lỗi và lỗi có còn xảy ra không?
4. **Khả năng kết thúc**: pipeline mới có bỏ qua được phép tính tốn kém hoặc vô hạn không?

Với pipeline thuần, việc chỉ tính những phần tử cần thiết thường không làm thay đổi giá trị người gọi quan sát, miễn là chứng minh được tính tương đương. Với pipeline có tác dụng phụ, số lần thực hiện và thứ tự các hiệu ứng có thể quan trọng hơn lợi ích tiết kiệm tính toán.

## 5. Short-circuit: không phải bước nào cũng được chạy

**Đánh giá ngắn mạch** (*short-circuit evaluation*) bỏ qua phần biểu thức không cần để quyết định kết quả. Đây là một dạng chọn lọc việc đánh giá, kể cả trong ngôn ngữ vốn eager.

~~~ts
const trace: string[] = [];

const first = false && (trace.push("vế phải AND"), true);
const second = true || (trace.push("vế phải OR"), false);

console.assert(first === false);
console.assert(second === true);
console.assert(trace.length === 0);
~~~

Do vế trái đã đủ để xác định kết quả, vế phải không được thực thi, nên hiệu ứng ghi vào `trace` không xảy ra. Lưu ý rằng trong JavaScript, `&&` và `||` trả về giá trị của một toán hạng, không nhất thiết luôn trả về `boolean`; ở ví dụ này cả hai toán hạng đều là giá trị boolean.

Các phương thức mảng `some`, `every` và `find` cũng có thể dừng sớm:

~~~ts
const checked: number[] = [];

const found = [1, 2, 3, 4].some((n) => {
  checked.push(n);
  return n >= 3;
});

console.assert(found === true);
console.assert(checked.join(",") === "1,2,3");
~~~

Trong khi đó, `filter` thông thường sẽ kiểm tra mọi phần tử của mảng hiện hữu để tạo toàn bộ mảng kết quả. Nếu chuyển từ `filter(...).length > 0` sang `some(...)` với predicate có hiệu ứng, số lần gọi predicate sẽ đổi. Do đó, một phép tối ưu tưởng như hiển nhiên vẫn cần xem xét tính quan sát được của callback.

### “Đánh giá lười” không đồng nghĩa “chắc chắn sẽ chạy”

Một phép tính lười có thể bị:

- **Không chạy lần nào**, nếu không ai yêu cầu kết quả.
- **Chạy một phần**, nếu người dùng dừng ở kết quả đầu tiên.
- **Chạy tới hết**, nếu người dùng tiêu thụ toàn bộ cấu trúc.
- **Chạy lại**, nếu tạo một iterator khác hoặc gọi lại một thunk chưa ghi nhớ kết quả.

Không nên đặt logic bắt buộc như “lưu giao dịch phải xảy ra đúng một lần” vào callback của một pipeline chỉ **có thể** được tiêu thụ. Nếu không có cam kết rõ về việc và số lần tiêu thụ, hành vi đó không được bảo đảm.

## 6. Promise, async và Task: thời điểm khởi chạy khác nhau

Một hiểu lầm phổ biến là “có Promise thì mọi thứ đều lazy”. Với **Promise gốc của JavaScript**, hàm *executor* truyền vào `new Promise` được chạy **ngay khi tạo Promise**:

~~~ts
const trace: string[] = [];

const promise = new Promise<number>((resolve) => {
  trace.push("executor");
  resolve(42);
});

console.assert(trace.join("|") === "executor");

promise.then((value) => {
  trace.push("then " + value);
});

// Handler .then được đưa vào microtask, không chạy đồng bộ tại đây.
console.assert(trace.join("|") === "executor");
~~~

Handler `.then` được lên lịch thực thi bất đồng bộ ngay cả khi Promise đã hoàn thành; còn phần executor đã chạy đồng bộ. Tương tự, gọi một hàm `async` bắt đầu chạy phần thân **ngay lập tức cho tới điểm await tạm dừng đầu tiên**:

~~~ts
const trace: string[] = [];

async function operation(): Promise<number> {
  trace.push("trước await");
  await Promise.resolve();
  trace.push("sau await");
  return 42;
}

const pending = operation();
console.assert(trace.join("|") === "trước await");

// "sau await" sẽ được ghi ở một lượt microtask tiếp theo.
void pending;
~~~

Vì vậy, **thêm từ khóa `async` không tự biến một lời gọi thành lazy**. Với thao tác mạng, lời gọi `fetch(url)` bắt đầu công việc khi được thực hiện, chứ không chờ cho tới khi ai đó `await` Promise của nó.

### Mô tả một Task để trì hoãn việc khởi chạy

Ta có thể tự định nghĩa một kiểu tác vụ là hàm trả Promise:

~~~ts
type Task<A> = () => Promise<A>;

type Product = Readonly<{ id: string; priceCents: number }>;

function createLoadTask(
  id: string,
  loadProduct: (id: string) => Promise<Product>
): Task<Product> {
  return () => loadProduct(id);
}

const events: string[] = [];
const fakeLoader = async (id: string): Promise<Product> => {
  events.push("load " + id);
  return { id, priceCents: 1_500 };
};

const task = createLoadTask("P1", fakeLoader);
console.assert(events.length === 0); // Task mới được mô tả.

const pendingProduct = task();         // I/O được khởi chạy tại đây.
console.assert(events.join("|") === "load P1");

void pendingProduct;
~~~

Đây là một **Task kiểu “cold” do ta tự định nghĩa**: chỉ gọi `task()` mới bắt đầu thực hiện. Gọi `task()` hai lần thường khởi chạy hai lượt xử lý, trừ khi có cơ chế ghi nhớ hoặc chia sẻ rõ ràng. Bản thân giá trị Task có thể được chuyển tiếp như dữ liệu; **thực thi Task vẫn là công việc có tác dụng phụ**.

### `map` và `flatMap` trên Task

Đây cũng là cầu nối để hiểu sơ bộ Functor/Monad theo ngữ cảnh tác vụ:

~~~ts
type Task<A> = () => Promise<A>;

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B
): Task<B> {
  return async () => transform(await task());
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}

const base: Task<number> = async () => 5;
const doubled = mapTask(base, (n) => n * 2);
const plusThree = flatMapTask(doubled, (n) => async () => n + 3);

// Chỉ lúc gọi plusThree() các bước mới thực thi.
void plusThree(); // Promise với giá trị cuối là 13.
~~~

`mapTask` tạo Task mới để áp dụng một phép biến đổi lên kết quả của Task trước; `flatMapTask` tạo Task mới trong đó bước tiếp theo có thể phụ thuộc vào kết quả bước trước. Cả hai **mô tả thứ tự phụ thuộc**, chưa chạy Task ở thời điểm gọi `mapTask` hay `flatMapTask`.

Đây chỉ là mô hình nhỏ để hiểu ngữ cảnh bất đồng bộ và trì hoãn; tính đúng đắn của một abstraction Functor/Monad còn liên quan tới các định luật tương ứng. Nếu callback có hiệu ứng, thứ tự của những hiệu ứng ấy vẫn cần được xét rõ ràng.

## 7. Tác dụng phụ trong các lời gọi đồng thời: bắt đầu và hoàn tất

Khi có nhiều tác vụ bất đồng bộ, ta còn cần phân biệt **thứ tự bắt đầu**, **thứ tự hoàn thành** và **thứ tự dữ liệu kết quả**.

~~~ts
declare function fetchProduct(
  id: string
): Promise<{ id: string; priceCents: number }>;

const ids = ["P1", "P2", "P3"];

// Gọi fetchProduct cho mọi id trong lần map này.
const requests = ids.map((id) => fetchProduct(id));

// Chờ cả ba; mảng kết quả giữ thứ tự ids ban đầu.
const products = await Promise.all(requests);
~~~

`map` gọi `fetchProduct` theo thứ tự phần tử của mảng, **không đợi request trước hoàn tất** rồi mới gọi request sau. Nếu `fetchProduct` bắt đầu request ngay khi được gọi, các request có thể đang chạy chồng lấn. Thời điểm chúng hoàn thành phụ thuộc vào I/O, máy chủ, scheduler và nhiều yếu tố khác; **không được giả định thứ tự hoàn tất giống thứ tự trong `ids`**. Riêng `Promise.all` trả **mảng kết quả theo thứ tự Promise đầu vào** khi tất cả thành công.

Nếu nghiệp vụ đòi hỏi công việc sau chỉ bắt đầu khi công việc trước hoàn tất, một cách diễn đạt khác là:

~~~ts
const productsInSequence = [];

for (const id of ids) {
  const product = await fetchProduct(id);
  productsInSequence.push(product);
}
~~~

Đoạn này chờ kết quả một request rồi mới gọi request tiếp theo. Khi viết mã thật, cần khai báo kiểu của `productsInSequence` phù hợp với kiểu kết quả. Hai chiến lược có đánh đổi:

| Chiến lược | Thứ tự khởi chạy | Ưu điểm | Lưu ý |
| --- | --- | --- | --- |
| `Promise.all(ids.map(fetchProduct))` | Gọi liên tiếp mà không chờ từng kết quả | Có thể tận dụng đồng thời | Thứ tự hoàn tất bất định; cần giới hạn đồng thời với tải lớn |
| `for ... of` cùng `await` | Đợi lần trước hoàn tất rồi mới gọi lần sau | Dễ điều phối các tác vụ phụ thuộc thứ tự | Có thể chậm nếu các request hoàn toàn độc lập |
| Task được tạo rồi gọi có điều kiện | Có thể trì hoãn cả việc bắt đầu | Tránh khởi chạy công việc không cần thiết | Phải quyết định nơi chạy, số lần chạy, hủy và xử lý lỗi |

Các cơ chế lập lịch không thể suy ra chỉ từ kiểu `Promise`. Nếu việc ghi dữ liệu bắt buộc phải có **thứ tự tuyệt đối**, chỉ chọn `Promise.all` hay thêm `await` chưa đủ để bảo đảm tính nhất quán khi nhiều tiến trình hoặc máy chủ cùng hoạt động; có thể cần giao dịch, khóa hoặc cơ chế sắp xếp ở tầng lưu trữ.

## 8. Lỗi cũng có thể bị trì hoãn đến thời điểm tiêu thụ

Một generator có thể chứa lệnh `throw` nhưng **không ném lỗi khi mới được tạo**:

~~~ts
function* potentiallyBroken(): Generator<number> {
  yield 1;
  throw new Error("dữ liệu không hợp lệ");
}

const iterator = potentiallyBroken(); // Không ném lỗi.
console.assert(iterator.next().value === 1);

try {
  iterator.next(); // Lỗi phát sinh tại đây.
} catch (error) {
  console.assert(error instanceof Error);
}
~~~

Nếu chuyển một phép kiểm tra từ trước khi tạo pipeline sang bên trong generator, thời điểm phát hiện lỗi có thể chuyển từ **lúc thiết lập** sang **lúc duyệt**. Nếu không bao giờ duyệt tới đoạn có lỗi, lỗi ấy có thể không phát sinh.

Điều này có ảnh hưởng thực tế:

- `try/catch` đặt **chỉ quanh lệnh tạo iterator** không bắt được lỗi phát sinh trong lần `next()` sau đó.
- Một trang giao diện có thể hoạt động bình thường lúc dựng danh sách nhưng lỗi khi người dùng cuộn tới phần tử tiếp theo.
- Một luồng đọc tệp có thể chỉ bộc lộ lỗi dữ liệu khi người tiêu thụ thực sự đọc tới đoạn tương ứng.
- Khi chuyển sang xử lý đồng thời, tác vụ khác có thể đã bắt đầu trước khi một tác vụ thất bại.

Với Promise, lỗi có thể biểu diễn thành **rejection** và được xử lý qua `await` cùng `try/catch`, hoặc `.catch`. Không nên suy diễn từ việc tạo Promise thành công rằng toàn bộ công việc bất đồng bộ đã thành công.

**Thiết kế hợp đồng:** hãy nói rõ lỗi được xác thực **ngay lúc khởi tạo**, **khi bắt đầu chạy** hay **trong quá trình tiêu thụ**. Nếu đầu vào bắt buộc đúng định dạng trước khi ứng dụng tiếp nhận yêu cầu, hãy xác thực tường minh tại ranh giới phù hợp, thay vì trông chờ một pipeline lazy sẽ được duyệt hết để phát hiện sai.

## 9. Một thunk có thể chạy nhiều lần: trì hoãn khác với ghi nhớ

Một thunk thông thường **không tự ghi nhớ** kết quả:

~~~ts
let calls = 0;
const compute = (): number => {
  calls += 1;
  return calls;
};

console.assert(compute() === 1);
console.assert(compute() === 2); // Chạy lại phần thân.
~~~

Muốn mô phỏng hành vi *call by need* cho một phép tính đồng bộ, ta có thể tạo một wrapper ghi nhớ kết quả thành công:

~~~ts
function once<A>(compute: () => A): () => A {
  let completed = false;
  let cached!: A;

  return () => {
    if (!completed) {
      cached = compute();
      completed = true;
    }
    return cached;
  };
}

let calls = 0;
const deferredOnce = once(() => {
  calls += 1;
  return calls * 10;
});

console.assert(calls === 0);
console.assert(deferredOnce() === 10);
console.assert(deferredOnce() === 10);
console.assert(calls === 1);
~~~

Ở đây, tác dụng phụ tăng `calls` chỉ xảy ra **một lần sau lời gọi đầu tiên thành công**. Nếu thay `deferredOnce` bằng thunk không ghi nhớ, hiệu ứng xảy ra mỗi khi gọi. Wrapper này **không cache ngoại lệ**: nếu `compute` ném lỗi, `completed` vẫn là `false` và lần gọi sau sẽ thử lại. Muốn ghi nhớ cả lỗi cần một thiết kế khác.

Ghi nhớ là kỹ thuật tối ưu và quản lý thực thi, nhưng nó có thể đổi hành vi của phép tính có hiệu ứng. Chẳng hạn, cache một lời gọi lấy giờ hiện tại hoặc đọc dữ liệu đang thay đổi sẽ khiến các lần dùng sau nhận **giá trị cũ**. Do đó, không nên tự ý thêm memoization chỉ vì hàm được bọc trong thunk.

Một vấn đề khác là **tham chiếu có thể thay đổi**: wrapper trả lại cùng một đối tượng ở các lần gọi. Nếu người dùng sửa đối tượng đó, những lần đọc sau sẽ quan sát trạng thái đã sửa. Ghi nhớ giá trị không tự bảo đảm bất biến sâu.

## 10. Quản lý tài nguyên: trì hoãn mở phải đi kèm đóng đúng lúc

Tính lười có ích khi xử lý dòng dữ liệu lớn, nhưng tài nguyên như tệp, cursor cơ sở dữ liệu và kết nối mạng có vòng đời riêng. Một nguyên tắc tốt là **chỉ mở khi cần và bảo đảm đóng khi dừng**, kể cả khi người dùng chỉ đọc một phần hoặc xảy ra lỗi.

Generator có thể sử dụng `try/finally`:

~~~ts
const trace: string[] = [];

function* records(): Generator<number> {
  trace.push("mở nguồn");
  try {
    yield 1;
    yield 2;
    yield 3;
  } finally {
    trace.push("đóng nguồn");
  }
}

for (const value of records()) {
  console.assert(value === 1);
  break; // for...of gọi return() của iterator khi thoát sớm.
}

console.assert(trace.join("|") === "mở nguồn|đóng nguồn");
~~~

Khi `for...of` thoát sớm qua `break`, nó yêu cầu iterator đóng thông qua `return()` nếu có; điều này giúp `finally` trong generator đang tạm dừng được thực thi. Tuy nhiên, nếu tạo iterator thủ công, gọi `next()` một lần rồi **không bao giờ gọi tiếp hoặc `return()`**, việc dọn dẹp không tự động được bảo đảm ngay. Điều này cũng cần xem xét nếu pipeline có nhiều lớp iterator, thư viện stream hoặc API có cơ chế hủy riêng.

Với generator bất đồng bộ (`async function*`), các lần yêu cầu kết quả có thể cần `await`; việc đóng và hủy phải tuân thủ giao thức của nguồn dữ liệu. Không nên giả định mọi stream hoặc Promise đều tự hủy I/O chỉ vì người gọi ngừng quan tâm kết quả.

### Backpressure và tiêu thụ từng phần

Một iterator chỉ tạo phần tử khi người tiêu thụ yêu cầu có thể giúp giảm số phần tử tồn tại đồng thời trong bộ nhớ. Đây là nền tảng của *pull-based iteration* và có liên hệ với ý tưởng **backpressure**: tốc độ sản xuất gắn với tốc độ yêu cầu của phía tiêu thụ.

Tuy nhiên, một nguồn mạng hoặc bộ đệm nội bộ vẫn có thể tiếp tục sản xuất trước khi iterator được gọi, tùy cách API được triển khai. Việc dùng `Iterable` hoặc `AsyncIterable` không tự chứng minh toàn bộ hệ thống chỉ xử lý đúng lượng dữ liệu đang cần; phải xem cơ chế đệm, mở nguồn và hủy của từng thư viện.

## 11. Thiết kế hiệu ứng như một kế hoạch có thể kiểm tra

Khi hiệu ứng bắt buộc xảy ra, cách đáng tin cậy là **quyết định rõ ai chịu trách nhiệm thực thi**, thay vì đặt hành động ghi dữ liệu bên trong callback có thể không được duyệt.

Giả sử nghiệp vụ phát hiện đơn hàng cần gửi thông báo. Phần lõi có thể chỉ tạo **mô tả công việc**:

~~~ts
type Order = Readonly<{
  id: string;
  paid: boolean;
  email: string;
}>;

type Notification = Readonly<{
  orderId: string;
  recipient: string;
  message: string;
}>;

function planNotifications(
  orders: readonly Order[]
): readonly Notification[] {
  return orders
    .filter((order) => order.paid)
    .map((order) => ({
      orderId: order.id,
      recipient: order.email,
      message: "Đã xác nhận thanh toán",
    }));
}

type SendNotification =
  (notification: Notification) => Promise<void>;

async function runNotifications(
  jobs: readonly Notification[],
  send: SendNotification
): Promise<void> {
  for (const job of jobs) {
    await send(job);
  }
}
~~~

`planNotifications` nhận dữ liệu và trả **danh sách công việc**; nó có thể được kiểm thử bằng giá trị cố định mà không gửi bất kỳ thông báo nào. `runNotifications` là lớp điều phối có hiệu ứng: nó chọn chiến lược chạy tuần tự và xử lý những lỗi có thể phát sinh theo chính sách của hệ thống.

Phân tách này giúp trả lời những câu hỏi quan trọng: **khi nào bắt đầu gửi**, **gửi theo thứ tự nào**, **nếu thất bại sẽ thử lại ra sao**, **một tác vụ có được chạy hai lần không**. Trong môi trường phân tán, việc bảo đảm gửi “đúng một lần” không đến từ riêng `Promise` hay tính lười; thường cần định danh công việc, tính idempotent và cơ chế ghi nhận kết quả.

Một biến thể là lưu kế hoạch dưới dạng `Task` và chỉ thực thi ở biên hệ thống. Khi dùng Functor/Monad để hợp thành Task, cần phân biệt **biểu thức mô tả chuỗi tác vụ** với **lúc diễn giải và thực hiện chuỗi đó**. Việc mô tả thuần giúp suy luận dễ hơn, nhưng những hiệu ứng bên trong Task vẫn cần kiểm soát khi chạy.

## 12. Kiểm thử cả giá trị và dấu vết hiệu ứng

Với hàm thuần, kiểm thử thường chỉ cần so sánh kết quả:

~~~ts
const addTax = (amount: number, tax: number): number =>
  amount + tax;

console.assert(addTax(100, 8) === 108);
~~~

Với đoạn mã có tác dụng phụ bị trì hoãn, cần kiểm tra thêm **thời điểm chạy, số lần chạy và thứ tự quan sát**. Ta có thể tiêm một hàm ghi nhận sự kiện để kiểm thử mà không gửi log thật:

~~~ts
type RecordEvent = (event: string) => void;

function makeDeferredWork(
  record: RecordEvent
): () => number {
  return () => {
    record("start");
    record("finish");
    return 7;
  };
}

const trace: string[] = [];
const work = makeDeferredWork((event) => trace.push(event));

console.assert(trace.length === 0);       // Chưa thực thi.
console.assert(work() === 7);              // Thực thi lần một.
console.assert(trace.join("|") === "start|finish");

console.assert(work() === 7);              // Thực thi lần hai.
console.assert(trace.join("|") ===
  "start|finish|start|finish");
~~~

Kiểm thử này cho thấy rõ sự khác nhau giữa **tạo công việc** và **gọi công việc**, cũng như tính chất mỗi lần gọi đều chạy lại. Nếu thay `work` bằng wrapper `once`, số sự kiện sẽ giảm; đó là thay đổi cần có kiểm thử tương ứng.

Với hệ thống bất đồng bộ, nên kiểm tra **ràng buộc thứ tự thực sự cần**, chẳng hạn “ghi kết quả chỉ được thực hiện sau khi xác thực thành công”, thay vì kiểm tra một thứ tự hoàn thành ngẫu nhiên giữa các request độc lập. Một chuỗi log cụ thể từ scheduler không phải lúc nào cũng là hợp đồng ổn định của chương trình.

## 13. Đánh đổi khi dùng lazy evaluation cùng tác dụng phụ

| Khía cạnh | Lợi ích có thể đạt | Rủi ro nếu không làm rõ thời điểm đánh giá |
| --- | --- | --- |
| Tài nguyên tính toán | Không tính những phần tử không cần thiết | Công việc bắt buộc có thể không bao giờ chạy |
| Bộ nhớ | Có thể xử lý tuần tự thay vì tạo toàn bộ mảng | Bộ đệm, closure hoặc cache vẫn có thể giữ dữ liệu lớn |
| Kiểm thử | Dễ tiêm thunk/Task và ghi nhận thứ tự gọi | Kiểm thử chỉ kiểm tra giá trị có thể bỏ sót hiệu ứng |
| Xử lý lỗi | Chỉ đánh giá những bước thật sự cần | Lỗi xuất hiện muộn, tại nơi tiêu thụ |
| Hiệu năng | Có thể dừng sớm hoặc giảm số lần tính | Chi phí gọi iterator/thunk và cache có thể tăng |
| Đồng thời | Có thể quyết định khi nào bắt đầu Task | Thứ tự hoàn tất bất định; chạy lặp lại gây tác dụng phụ kép |
| Tài nguyên ngoài | Trì hoãn mở nguồn tới khi có nhu cầu | Quên đóng iterator, kết nối hoặc stream khi dừng sớm |

Không nên mặc định rằng “lazy luôn nhanh hơn” hoặc “eager luôn dễ hiểu hơn”. Với tập dữ liệu nhỏ cần dùng hết, việc tạo sẵn mảng có thể đơn giản và hiệu quả. Với dữ liệu lớn, vô hạn hoặc chỉ cần vài phần tử đầu, lazy có lợi thế đáng kể. Sự lựa chọn nên dựa trên **kiểu dữ liệu, mô hình sử dụng, chi phí tính toán và yêu cầu quan sát hiệu ứng**.

Một quy tắc thiết kế thực tế:

1. Giữ **logic biến đổi dữ liệu** thuần bất cứ khi nào hợp lý.
2. Ghi rõ **lúc nào việc tính toán bắt đầu**, đặc biệt với generator, thunk, Promise và Task.
3. Quy định **số lần chạy**: có thể chạy lại, có cache, hay cần tính idempotent.
4. Đặt **hiệu ứng bắt buộc** tại phần điều phối có trách nhiệm gọi, giám sát lỗi và dọn tài nguyên.
5. Khi tối ưu bằng cách đổi thứ tự hoặc dừng sớm, kiểm tra cả **giá trị kết quả** lẫn **hành vi quan sát được**.

## 14. Bài tập thực hành

### Bài 1 — Dự đoán dấu vết generator

Không chạy mã ngay. Hãy dự đoán mảng `log` sau mỗi câu lệnh, rồi chạy để đối chiếu:

~~~ts
const log: string[] = [];

function* sequence(): Generator<number> {
  log.push("A");
  yield 1;
  log.push("B");
  yield 2;
  log.push("C");
}

const iter = sequence();
iter.next();
iter.next();
iter.return(undefined);
~~~

Giải thích vì sao `"C"` không được ghi. Nếu thêm `finally { log.push("cleanup"); }` bao quanh phần thân, kết quả sẽ thay đổi thế nào khi gọi `return`?

### Bài 2 — Kết quả giống nhau, log khác nhau

Với mảng `[1, 2, 3, 4]`, hãy viết hai pipeline:

- `map(n => n * 3)` rồi lọc kết quả chia hết cho `2`.
- Lọc số chẵn trước rồi `map(n => n * 3)`.

Cả hai trả về `[6, 12]`. Thêm log vào callback của `map` để chứng minh hai pipeline có số lần thực hiện khác nhau. Hãy giải thích khi nào phép tối ưu này là hợp lý và khi nào nó có thể làm sai hành vi.

### Bài 3 — Lazy Promise có thật không?

Viết chương trình nhỏ ghi lại thứ tự ba sự kiện: `"create"`, `"executor"` và `"then"` khi tạo một `new Promise` đã resolve ngay. Sau đó gói thao tác tạo Promise vào thunk `() => new Promise(...)`. Xác định thời điểm hiệu ứng `"executor"` xảy ra ở hai trường hợp.

### Bài 4 — Chỉ thực hiện một lần

Dùng hàm `once` ở mục 9 để bọc một phép tính tăng bộ đếm. Kiểm tra bộ đếm sau khi tạo wrapper, sau lời gọi đầu và sau lời gọi thứ hai. Thử đổi `compute` thành một hàm ném lỗi ở lần gọi đầu rồi thành công ở lần thứ hai; giải thích vì sao wrapper hiện tại thử lại. Không sử dụng bản memoize này cho thao tác gửi giao dịch nếu chưa xác định rõ chính sách retry.

### Bài 5 — Lỗi và dọn dẹp

Tạo generator có `try/finally`, `yield` một giá trị, sau đó `throw`. Quan sát ba tình huống: duyệt hết, thoát `for...of` bằng `break` ngay sau giá trị đầu, và tạo iterator nhưng không duyệt. Chỉ ra trong tình huống nào lỗi xuất hiện và khi nào `finally` được gọi. Giải thích vì sao không nên đặt logic dọn dẹp bắt buộc chỉ dựa trên hy vọng một iterator sẽ được duyệt đến cuối.

## Ghi nhớ

**Tính lười thay đổi thời điểm đánh giá; nếu phép tính có tác dụng phụ, nó cũng thay đổi thời điểm, số lần và có thể cả thứ tự các hiệu ứng được quan sát.** Generator và thunk cho phép hoãn thực thi; short-circuit có thể bỏ hẳn một nhánh; memoization có thể làm một phép tính chỉ chạy một lần; Promise gốc của JavaScript bắt đầu executor ngay khi được tạo, còn Task dạng hàm có thể trì hoãn việc khởi chạy.

Trong lập trình hàm, tách **phép biến đổi thuần** khỏi **thực thi hiệu ứng** giúp việc tối ưu, hợp thành, đệ quy và xử lý lazy dễ suy luận hơn. Hãy luôn phân biệt *giá trị cuối cùng*, *thời điểm cần giá trị*, *thời điểm hiệu ứng thực sự xảy ra* và *cam kết về tài nguyên/lỗi*. Những yếu tố này cùng quyết định hành vi đúng của chương trình, không riêng mảng kết quả trả về.
