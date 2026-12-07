# Tính lại nhiều lần, ghi nhớ kết quả và sự khác nhau về ngữ nghĩa

## 1. Tại sao “tính khi cần” chưa đủ để mô tả lazy evaluation?

Trong Functional Programming (lập trình hàm), **thời điểm đánh giá** (*evaluation*) của một biểu thức quyết định khi nào chương trình thực hiện phép tính, có lặp lại phép tính hay không, và kết quả có được **chia sẻ** giữa các lần sử dụng hay không. Các lựa chọn đó có thể ảnh hưởng đến thời gian chạy, bộ nhớ, việc kết thúc của chương trình và các tác dụng phụ có thể quan sát.

Xét một định nghĩa ngắn:

```text
f(x) = x + x
e    = một phép tính tốn kém trả về 21
f(e) = ?
```

Giá trị toán học cuối cùng là `42` nếu `e` kết thúc và luôn trả về `21`. Tuy nhiên, chương trình có thể thực hiện theo nhiều cách:

- **Tính trước:** Tính `e` một lần, sau đó đưa giá trị `21` vào `f`.
- **Thay biểu thức rồi tính:** Đưa `e` vào hai vị trí sử dụng `x`, nên có thể tính `e` **hai lần**.
- **Hoãn và chia sẻ:** Chưa tính `e` ngay; khi `x` được dùng lần đầu, tính `e` rồi **ghi nhớ kết quả** cho lần dùng sau.

Cả hai cách sau đều trì hoãn việc đánh giá, nhưng **chỉ cách cuối tự động chia sẻ kết quả**. Vì vậy, khi nói về *lazy evaluation* cần tách hai câu hỏi: **“Khi nào tính?”** và **“Khi cần lần nữa thì tính lại hay dùng kết quả cũ?”**

Bài học thuộc chương **Đánh giá và tính lười**, tập trung vào các chiến lược đánh giá ở mức mô hình ngôn ngữ. Các ví dụ sử dụng TypeScript để mô phỏng; TypeScript/JavaScript **không tự biến đối số hàm thông thường thành lazy**. Trong những ngôn ngữ như Haskell, cách đánh giá lười và chia sẻ là một phần của ngữ nghĩa thực thi, mặc dù vẫn có các cơ chế yêu cầu đánh giá chặt (*strictness*).

## 2. Ba chiến lược: call by value, call by name và call by need

Định nghĩa ba cách nhận đối số phổ biến:

| Chiến lược | Khi nào đánh giá đối số? | Một đối số được sử dụng hai lần | Nếu đối số không bao giờ được sử dụng |
| --- | --- | --- | --- |
| **Call by value** (truyền theo giá trị) | Trước khi vào thân hàm | Tính biểu thức đối số một lần, dùng lại giá trị | Vẫn đánh giá đối số |
| **Call by name** (truyền theo tên) | Mỗi khi cần sử dụng biểu thức đối số | Có thể đánh giá lại hai lần | Không cần đánh giá |
| **Call by need** (truyền theo nhu cầu) | Lần đầu khi thực sự cần giá trị | Đánh giá lần đầu rồi chia sẻ kết quả | Không cần đánh giá |

Đây là mô hình ngữ nghĩa, không chỉ là ba kiểu cú pháp gọi hàm. Một hệ ngôn ngữ có thể kết hợp nhiều cơ chế tùy vị trí: ví dụ, ngôn ngữ vốn đánh giá chặt có thể cung cấp toán tử điều kiện ngắn mạch hoặc cấu trúc generator để trì hoãn tính toán cục bộ.

### 2.1. Call by value: đánh giá đối số trước khi gọi hàm

JavaScript và TypeScript đánh giá đối số hàm thông thường trước khi gọi hàm:

```ts
let computations = 0;

function expensive(): number {
  computations += 1;
  return 21;
}

function twiceValue(x: number): number {
  return x + x;
}

const answer = twiceValue(expensive());

// answer === 42
// computations === 1
```

`expensive()` được tính trước; hàm `twiceValue` nhận một giá trị kiểu `number`. Dù dùng `x` hai lần, phép tính ban đầu chỉ chạy một lần. Đổi lại, ngay cả hàm không sử dụng đối số cũng buộc tính trước:

```ts
function ignore(_x: number): string {
  return "ok";
}

// expensive() vẫn được gọi trước khi ignore() chạy.
const result = ignore(expensive());
```

Điều này có thể làm công việc thừa, hoặc tạo tác dụng phụ mà thân hàm không cần.

### 2.2. Call by name: hoãn nhưng có thể tính lại

Ta có thể mô phỏng **một vài đặc điểm** của call by name bằng cách truyền một hàm không có tham số, thường gọi là **thunk**:

```ts
let computations = 0;

function expensive(): number {
  computations += 1;
  return 21;
}

function twiceThunk(value: () => number): number {
  return value() + value();
}

const answer = twiceThunk(() => expensive());

// answer === 42
// computations === 2
```

`twiceThunk` gọi thunk hai lần; mỗi lần thunk chạy lại `expensive`. Trong ví dụ này, thunk có thể xem là biểu thức đã được trì hoãn. Nhưng **thunk trong JavaScript không tự động là call by name ở cấp ngôn ngữ**: người viết phải quyết định chỗ tạo, chỗ gọi và cách xử lý trạng thái.

Lợi ích của hoãn lộ rõ khi đối số không cần đến:

```ts
function ignoreThunk(_value: () => number): string {
  return "ok";
}

const result = ignoreThunk(() => expensive());
// expensive() không được gọi
```

### 2.3. Call by need: hoãn và ghi nhớ kết quả

Call by need thường được mô tả bằng một thunk mà sau lần tính thành công đầu tiên, những lần yêu cầu tiếp theo dùng lại kết quả đó:

```ts
function lazyOnce<T>(compute: () => T): () => T {
  let evaluated = false;
  let cached!: T;

  return () => {
    if (!evaluated) {
      const value = compute();
      cached = value;
      evaluated = true;
    }
    return cached;
  };
}

let computations = 0;

const delayed = lazyOnce(() => {
  computations += 1;
  return 21;
});

// Lúc này computations === 0
const first = delayed();   // 21, computations === 1
const second = delayed();  // 21, computations vẫn === 1
```

Giá trị `evaluated` là **cờ trạng thái** giúp phân biệt “chưa tính” với “đã tính ra `undefined`”. Nếu dùng `cached === undefined` để nhận biết cache rỗng, ta sẽ tính lại mãi khi kết quả hợp lệ chính là `undefined`.

Hàm `lazyOnce` là **mô phỏng đơn giản của memoized thunk**. Cách xử lý ngoại lệ trong mã này là: nếu `compute()` ném lỗi đồng bộ, `evaluated` vẫn là `false`, nên lần gọi sau **thử tính lại**. Một runtime call by need thực sự có thể định nghĩa cách ghi nhớ lỗi, phát hiện việc ép đánh giá đệ quy (*black hole*) và xử lý đồng thời theo những quy tắc khác. Không nên coi các lựa chọn trong ví dụ TypeScript là đặc tả cho mọi ngôn ngữ lười.

### 2.4. Đối chiếu bằng một lượt thực thi

Với biểu thức `f(e)` trong đó `f(x) = x + x` và `e` trả `21`, giả sử lời gọi kết thúc:

```text
Call by value:
    e -> 21
    f(21) -> 21 + 21 -> 42               [e: 1 lần]

Call by name:
    f(e) -> e + e -> 21 + 21 -> 42        [e: 2 lần]

Call by need:
    f(e) -> force(e) + shared(e)
         -> 21 + 21 -> 42                [e: 1 lần, khi cần]
```

Một sơ đồ về **nhu cầu và chia sẻ**:

```mermaid
flowchart TD
    A["Nhận biểu thức e"] --> B{"Chiến lược đánh giá"}
    B -->|Value| C["Tính e trước lời gọi"]
    C --> D["Thân hàm dùng giá trị đã tính"]
    B -->|Name| E["Giữ e chưa tính"]
    E --> F["Mỗi lần dùng: tính lại e"]
    B -->|Need| G["Giữ thunk chưa tính"]
    G --> H["Lần đầu dùng: tính e và lưu"]
    H --> I["Lần sau: đọc giá trị đã lưu"]
```

**Lưu ý về phạm vi chia sẻ:** Call by need ghi nhớ kết quả của **một ràng buộc/ô tính toán được chia sẻ**. Hai lần gọi độc lập tạo hai thunk riêng không tự dùng cùng một cache toàn cục. Ví dụ `lazyOnce(expensive)` được tạo hai lần thì mỗi thunk thường tính `expensive` một lần riêng khi được yêu cầu.

## 3. Phép tính không được dùng: sự khác nhau về kết thúc

Một khác biệt **ngữ nghĩa** quan trọng xuất hiện khi đối số không kết thúc:

```ts
function neverEnds(): never {
  while (true) {
    // Ví dụ lý thuyết: tuyệt đối không thực thi trong chương trình thật.
  }
}

function constantValue(_x: number): string {
  return "ready";
}

function constantThunk(_x: () => number): string {
  return "ready";
}

// constantValue(neverEnds());   // Không đến được thân hàm.
// constantThunk(neverEnds);     // Trả về "ready".
```

Trong call by value, `neverEnds()` phải chạy trước khi vào `constantValue`, nên lời gọi không kết thúc. Khi truyền thunk, `constantThunk` có thể bỏ qua hoàn toàn phép tính đó. Call by name và call by need cho phép bỏ qua những biểu thức không cần thiết.

Vì vậy không thể kết luận rằng **mọi biểu thức thuần đều quan sát được như nhau dưới mọi chiến lược đánh giá**. Nếu chỉ xét các biểu thức thuần **có kết thúc** và không có hành vi đặc biệt cần quan sát, các chiến lược có thể cho cùng một giá trị. Nhưng với biểu thức có thể không kết thúc, hoặc ném lỗi, sự khác nhau về thời điểm đánh giá ảnh hưởng trực tiếp đến việc có trả được kết quả hay không.

Một hàm **strict theo đối số** cần giá trị của đối số để có thể đưa ra kết quả; một hàm **non-strict** có thể cho kết quả mà không cần đánh giá một hoặc nhiều đối số. Chẳng hạn hàm luôn trả `"ready"` không cần giá trị đối số, nhưng call by value vẫn ép đánh giá đối số ở vị trí gọi.

**Tự kiểm tra:** Trong hàm `choose(flag, expensiveA, expensiveB)`, vì sao truyền hai giá trị đã tính trước có thể làm nhiều việc thừa hơn truyền hai thunk rồi chỉ gọi một nhánh? Khi nào điều kiện phải được kiểm tra trước?

## 4. Tác dụng phụ khiến khác biệt trở nên quan sát được

Pure function (hàm thuần) giúp ta thay một biểu thức bằng giá trị của nó mà không thay đổi hành vi bên ngoài. Tuy nhiên, **đọc thời gian, tăng biến đếm, ghi log, gọi API, lấy số ngẫu nhiên** đều có thể tạo khác biệt rõ ràng khi biểu thức được tính ở thời điểm khác nhau hoặc nhiều lần.

Xét thunk đọc trạng thái bên ngoài:

```ts
let currentPriceVnd = 100_000;
const readPrice = () => currentPriceVnd;

const byName = readPrice;
const byNeed = lazyOnce(readPrice);

const firstName = byName(); // 100000
const firstNeed = byNeed(); // 100000, ghi nhớ kết quả

currentPriceVnd = 120_000;

const secondName = byName(); // 120000
const secondNeed = byNeed(); // vẫn 100000
```

Kết quả khác nhau vì `readPrice` **không thuần**: nó phụ thuộc vào giá trị có thể thay đổi. Ghi nhớ kết quả thay đổi ý nghĩa của lần đọc tiếp theo; trong trường hợp này nó trả **ảnh chụp giá tại lần ép đánh giá đầu**, không phải giá hiện tại.

Một ví dụ khác với log:

```ts
function showBoth(read: () => number): number {
  const left = read();
  const right = read();
  return left + right;
}

function loggedValue(): number {
  console.log("evaluated");
  return 21;
}

showBoth(loggedValue);                // In "evaluated" hai lần
showBoth(lazyOnce(loggedValue));      // In "evaluated" một lần
```

Lúc dùng thunk có ghi nhớ, số lần ghi log thay đổi. Nếu thunk thực hiện thanh toán, gửi email hoặc ghi cơ sở dữ liệu, thay đổi số lần chạy là một **thay đổi nghiệp vụ** chứ không đơn thuần là tối ưu. Không thể dùng memoization như một cơ chế bảo đảm giao dịch đúng hoặc thay thế cho idempotency tại dịch vụ ngoài.

### 4.1. Thứ tự tác dụng phụ cũng là một phần của ngữ nghĩa

Nếu hai phép tính có thể ghi log, ghi dữ liệu hoặc ném lỗi, **thứ tự ép đánh giá** có thể quan trọng. Trong JavaScript, các đối số của lời gọi hàm thông thường được đánh giá theo thứ tự từ trái sang phải trước khi thân hàm chạy:

```ts
function trace(label: string): number {
  console.log(label);
  return label.length;
}

function add(a: number, b: number): number {
  return a + b;
}

add(trace("first"), trace("second"));
// Log "first" rồi "second", trước khi add chạy.
```

Nếu thay đối số bằng thunk, phần gọi có thể quyết định thứ tự và thời điểm:

```ts
function addThunks(
  left: () => number,
  right: () => number,
): number {
  const b = right();
  const a = left();
  return a + b;
}

addThunks(
  () => trace("first"),
  () => trace("second"),
);
// Log "second" rồi "first".
```

Trong ngôn ngữ thiên về FP, một chiến lược phổ biến là **giữ các phần tính toán thuần bên trong mô hình đánh giá**, còn thứ tự các hành động I/O được mô tả rõ ở ranh giới thực thi (chẳng hạn bằng cấu trúc tác vụ/hiệu ứng hoặc các cơ chế kiểu `IO`). Monad là một khái niệm hữu ích để mô hình hóa cách kết nối các tính toán có ngữ cảnh; **Monad không tự đồng nghĩa với lazy evaluation**. Hai chủ đề liên quan nhưng giải quyết hai vấn đề khác nhau: **đánh giá giá trị** và **kết nối các bước tính toán/hiệu ứng**.

## 5. Memoization và chia sẻ kết quả khác nhau thế nào?

**Memoization** thường chỉ kỹ thuật lưu kết quả của hàm ứng với đối số đã biết để các lời gọi trùng lặp không phải tính lại. **Call by need** áp dụng ý tưởng chia sẻ vào việc **đánh giá một biểu thức bị trì hoãn**. Hai khái niệm liên quan nhưng không đồng nhất.

| Thuộc tính | Memoized thunk của call by need | Memoization của hàm theo đối số |
| --- | --- | --- |
| Đối tượng lưu | Kết quả của một biểu thức/ô tính toán | Kết quả theo một hay nhiều khóa đầu vào |
| Thời điểm tính | Khi ô được ép đánh giá lần đầu | Khi gặp lời gọi với khóa chưa có trong cache |
| Phạm vi chia sẻ | Những người cùng tham chiếu ô/thunk | Các lời gọi dùng chung cache và cùng khóa |
| Kết quả khi gọi lại | Giá trị đã tính cho ô đó | Giá trị đã lưu cho khóa đó |
| Rủi ro | Giữ closure và dữ liệu được tham chiếu | Khóa sai, dữ liệu cũ, phình cache, chính sách vô hiệu hóa |

Ví dụ cache theo đối số cho một hàm thuần:

```ts
function memoizeNumber(
  f: (n: number) => number,
): (n: number) => number {
  const cache = new Map<number, number>();

  return (n) => {
    if (cache.has(n)) {
      return cache.get(n)!;
    }
    const result = f(n);
    cache.set(n, result);
    return result;
  };
}

const square = memoizeNumber((n: number) => n * n);

square(4); // Tính: 16
square(4); // Đọc cache: 16
square(5); // Tính giá trị khác: 25
```

Dùng `cache.has(n)` thay vì chỉ kiểm tra sự tồn tại của giá trị giúp xử lý đúng cả khi giá trị lưu là `0`, `undefined` hoặc các giá trị falsy khác trong những phiên bản tổng quát hơn.

Cache theo đối số chỉ hợp lý khi **khóa biểu diễn đầy đủ các phụ thuộc** của phép tính. Hàm `square` thuần nên cùng `n` luôn có cùng kết quả. Ngược lại, nếu hàm ngầm đọc `Date.now()`, bảng giá mới từ API hoặc trạng thái mutable, thì cache chỉ theo `n` có thể trả dữ liệu cũ. Khi cần cache dữ liệu động, phải làm rõ thời hạn sống (*TTL*), phiên bản dữ liệu, vô hiệu hóa cache hoặc thay đổi hợp đồng nghiệp vụ.

Một điểm dễ nhầm: **memoization không biến hàm phụ thuộc trạng thái ẩn thành pure function theo nghĩa ban đầu**. Nó chỉ làm một số lần gọi dùng lại giá trị; kết quả có thể phụ thuộc thứ tự gọi và thời điểm cache được tạo.

### 5.1. Chia sẻ phải xảy ra ở đúng ranh giới

```ts
let calls = 0;
const calculate = () => {
  calls += 1;
  return 42;
};

const shared = lazyOnce(calculate);
const a = shared(); // calls = 1
const b = shared(); // calls = 1

const separateA = lazyOnce(calculate);
const separateB = lazyOnce(calculate);
separateA();         // calls = 2
separateB();         // calls = 3
```

Một sai lầm khi thay eager bằng lazy là **tạo thunk mới mỗi lần truy cập**, ví dụ `lazyOnce(expensive)()` đặt trong một vòng lặp. Vì mỗi lần tạo thunk cũng tạo cache mới, chương trình vẫn tính lại. Muốn chia sẻ kết quả, phải giữ **cùng một thunk** hoặc cache với thời gian sống đúng phạm vi.

## 6. Lazy evaluation không đồng nghĩa caching mọi luồng dữ liệu

JavaScript hỗ trợ hoãn sinh phần tử bằng **generator**. Điều này minh họa rõ *trì hoãn* nhưng không đồng nghĩa với *ghi nhớ toàn bộ kết quả*:

```ts
function* numbers(): Generator<number> {
  console.log("begin");
  yield 10;
  yield 20;
}

const iterator = numbers();     // Chưa chạy thân generator
const first = iterator.next();  // Log "begin", trả { value: 10, done: false }
const second = iterator.next(); // Trả 20, không chạy lại phần trước
const last = iterator.next();   // Hoàn tất: done = true
```

Iterator là một **máy trạng thái tiến về phía trước**. Khi đã tiêu thụ một phần, nó không cung cấp cách chạy lại phần đó chỉ bằng cách gọi `next()`; nếu tạo generator mới thì các phép tính tương ứng có thể chạy lại.

```ts
const iterator = numbers();

const once = Array.from(iterator);   // [10, 20]
const twice = Array.from(iterator);  // []: iterator đã hết

const again = Array.from(numbers()); // [10, 20]: generator mới
```

Vì vậy:

- **Generator/iterator:** hoãn tạo phần tử và duyệt dần; thường là *one-shot* trên từng iterator, không tự memoize toàn bộ phần tử.
- **Memoized thunk:** hoãn một phép tính rồi trả lại cùng kết quả khi ép nhiều lần.
- **Cache danh sách/stream:** có thể ghi nhớ các phần tử đã tạo để nhiều người đọc dùng lại; cần thiết kế riêng về bộ nhớ, thứ tự và kết thúc.
- **Lazy sequence** của một số ngôn ngữ/thư viện: có thể kết hợp hoãn tính với caching từng phần tử; phải đọc hợp đồng cụ thể, không suy từ chữ “lazy”.

Đặc biệt, `lazyOnce(() => numbers())` chỉ ghi nhớ **đối tượng iterator được tạo**, không tự ghi nhớ các giá trị `10` và `20` đã yield ra. Nếu nhiều nơi cùng đọc iterator đó, chúng chia sẻ trạng thái tiến của iterator, có thể làm mất phần tử của nhau.

### 6.1. Ví dụ cắt ngắn phép tính

Giả sử ta chỉ cần ba số chẵn đầu tiên từ một nguồn rất lớn:

```ts
function* evenNumbers(limit: number): Generator<number> {
  for (let n = 0; n < limit; n += 1) {
    if (n % 2 === 0) yield n;
  }
}

const iterator = evenNumbers(1_000_000);
const firstThree = [
  iterator.next().value,
  iterator.next().value,
  iterator.next().value,
];
// [0, 2, 4]; không duyệt hết một triệu số
```

Khi chỉ đòi hỏi một tiền tố ngắn, lazy generation giảm số công việc thực hiện. Nếu cuối cùng tiêu thụ toàn bộ nguồn, lợi ích có thể chỉ là **tránh mảng trung gian**, và iterator có thể mang thêm chi phí điều phối. Không có quy tắc rằng lazy luôn nhanh hơn eager.

## 7. Cẩn trọng với Promise: chạy sớm, chia sẻ và lỗi

Promise trong JavaScript thường khiến người học nhầm lẫn giữa **kết quả chưa sẵn sàng** và **công việc chưa bắt đầu**. Một `Promise` đại diện cho trạng thái kết quả bất đồng bộ; **tạo Promise không đồng nghĩa trì hoãn bắt đầu công việc**.

```ts
function startTask(): Promise<number> {
  return new Promise((resolve) => {
    console.log("started");
    resolve(42);
  });
}

const promise = startTask(); // Log "started" ngay
// await promise;             // Chờ/nhận kết quả, không khởi động lại executor
```

Một hàm trả Promise có thể bắt đầu công việc ngay khi được gọi (ví dụ gửi request HTTP). Muốn **hoãn khởi động**, lưu một hàm sẽ tạo Promise:

```ts
const startLater = () => startTask(); // Chưa log

const firstPromise = startLater();    // Log "started"
const secondPromise = startLater();   // Log thêm lần nữa
```

Muốn trì hoãn **và** chia sẻ đúng một tác vụ bất đồng bộ, có thể ghi nhớ Promise:

```ts
const sharedTask = lazyOnce(() => startTask());

// Chưa có task nào bắt đầu
const p1 = sharedTask(); // Bắt đầu task đúng một lần
const p2 = sharedTask(); // Cùng Promise với p1

// p1 === p2
// await Promise.all([p1, p2]); // Cùng chờ một tác vụ
```

Điểm khác biệt về lỗi:

- Nếu `startTask()` **ném đồng bộ trước khi trả Promise**, `lazyOnce` ở trên không lưu được kết quả; lần sau sẽ thử lại.
- Nếu `startTask()` **trả một Promise rồi Promise bị reject**, Promise đã được cache, nên lần sau nhận **cùng Promise bị reject**; không có retry tự động.
- Nếu cần retry một tác vụ thất bại, phải chủ động định nghĩa khi nào xóa cache, thời gian chờ và giới hạn retry. Không nên giả định rằng ghi nhớ Promise mặc nhiên bảo đảm an toàn khi thực hiện I/O nhiều lần.

Đối với API gọi lặp, việc chia sẻ một Promise trong bộ nhớ chỉ tránh phát động nhiều lời gọi **trong phạm vi cache đó**. Nó không thay thế idempotency ở phía máy chủ, khóa giao dịch hoặc việc xử lý retry khi mạng thất bại.

## 8. Sự khác nhau về ngữ nghĩa: không chỉ là tốc độ

Đánh giá eager, đánh giá lại và ghi nhớ có thể khác nhau ở nhiều chiều. Bảng sau phân biệt sự **tương đương giá trị** với **tương đương hành vi quan sát được**.

| Tình huống | Eager/call by value | Lazy/call by name | Lazy/call by need |
| --- | --- | --- | --- |
| Đối số thuần, luôn kết thúc, dùng hai lần | Tính một lần trước lời gọi | Có thể tính hai lần | Tính một lần khi cần |
| Đối số không được dùng | Vẫn tính | Không tính | Không tính |
| Đối số không kết thúc, nhưng thân hàm bỏ qua | Cả lời gọi không kết thúc | Có thể trả kết quả | Có thể trả kết quả |
| Đối số có log/tăng biến đếm | Tác dụng phụ xảy ra lúc chuẩn bị lời gọi | Có thể xảy ra mỗi lần dùng | Xảy ra lần ép đầu (nếu được ép) |
| Đối số đọc trạng thái có thể đổi | Lấy giá trị ở thời điểm gọi | Mỗi lần dùng có thể thấy trạng thái khác | Giữ giá trị ở thời điểm ép lần đầu |
| Đối số tốn nhiều CPU, dùng nhiều lần | Thường tránh tính lặp | Có thể tốn CPU vì tính lại | Thường tiết kiệm CPU nhờ chia sẻ |
| Chi phí bộ nhớ | Giữ giá trị được đánh giá | Có thể tránh cache nhưng lặp tính | Giữ thunk và kết quả đã ép trong phạm vi chia sẻ |

Bảng mô tả mô hình cơ bản. Trình biên dịch tối ưu có thể thay đổi **cách thực hiện** trong phạm vi cho phép mà vẫn phải giữ ngữ nghĩa đã cam kết; không nên suy số lần máy thực thi phép tính thuần chỉ từ cú pháp chương trình. Đặc biệt, **thời gian chạy** và **lượng bộ nhớ cấp phát** thường không thuộc kết quả giá trị của biểu thức, nhưng vẫn là đặc điểm quan trọng với hiệu năng thực tế.

### 8.1. Thời gian: tính lại nhiều lần hay trả phí lưu trữ?

Giả sử tính `expensive()` tốn `T` đơn vị công việc và kết quả được dùng `m` lần:

- Nếu đánh giá lại mỗi lần, chi phí xấp xỉ `m × T`.
- Nếu hoãn và memoize, chi phí tính toán xấp xỉ `T` cộng chi phí kiểm tra/truy xuất cache.
- Nếu biểu thức không bao giờ được dùng, cả call by name và call by need có thể tránh trả `T`.
- Nếu giá trị rất rẻ và chỉ dùng một lần, memoization có thể không đem lại lợi ích đáng kể.

Ước lượng này giả định **cùng một kết quả hợp lệ có thể chia sẻ**. Nó không áp dụng nguyên xi khi đầu vào hay trạng thái bên ngoài đổi, có tác dụng phụ hoặc có chi phí tạo khóa/phân bổ cache lớn.

### 8.2. Bộ nhớ: ghi nhớ kết quả có thể giữ dữ liệu lâu hơn

Memoization đôi khi đổi **ít CPU hơn** lấy **nhiều bộ nhớ hơn**. Một thunk chưa ép có thể giữ closure cùng các đối tượng được capture; sau khi ép, cache có thể giữ kết quả lớn. Nếu chương trình còn tham chiếu thunk/cache lâu, bộ thu gom rác có thể chưa giải phóng được các đối tượng ấy.

```ts
function makeCachedReport(
  rows: ReadonlyArray<number>,
): () => number[] {
  return lazyOnce(() => rows.map((x) => x * 2));
}

const hugeRows = Array.from({ length: 500_000 }, (_, i) => i);
const report = makeCachedReport(hugeRows);

// report đang giữ một closure liên quan đến hugeRows.
// Sau lần gọi report(), kết quả mảng mới cũng được lưu lại.
```

Đối với tập dữ liệu lớn hoặc truy vấn dùng một lần, tạo giá trị theo nhu cầu mà **không cache toàn bộ** có thể phù hợp hơn. Đối với báo cáo nhỏ được đọc nhiều lần, cache giúp giảm tính lặp. Nếu cache sống lâu, phải xem xét giới hạn kích thước, TTL, cách hủy tham chiếu và đo đạc bộ nhớ thực tế.

### 8.3. Không được nhầm “đánh giá lại” với “tính sai”

Call by name không có nghĩa “tính sai”; nó tuân đúng chiến lược đánh giá được chọn. Với biểu thức thuần và có kết thúc, tính hai lần vẫn trả cùng một giá trị. Hạn chế chủ yếu là công việc lặp. Với biểu thức không thuần, tính hai lần còn có thể làm **thay đổi hành vi**. Ngược lại, memoization cũng không phải “luôn đúng hơn” vì nó có thể cố định giá trị mà nghiệp vụ muốn đọc mới ở mỗi lần gọi.

## 9. Đặt tính lười ở đâu trong thiết kế ứng dụng?

Hãy xét một ứng dụng hiển thị đơn hàng, cho phép xem tổng tiền nhanh và chỉ tạo báo cáo phân tích chi tiết khi người dùng mở tab “Thống kê”. Một thiết kế có thể là:

```text
Dữ liệu đơn hàng đã xác thực
    |
    +-- Hàm thuần tính tổng nhanh (eager, chi phí nhỏ)
    |
    +-- Thunk tạo báo cáo chi tiết (lazy)
            |
            +-- Lần đầu mở tab: tính báo cáo
            |
            +-- Mở lại cùng phiên bản dữ liệu: dùng kết quả ghi nhớ
```

Viết dưới dạng TypeScript:

```ts
type Order = Readonly<{
  id: string;
  category: string;
  amountVnd: number;
}>;

type CategoryTotal = Readonly<{ category: string; totalVnd: number }>;

function buildCategoryReport(
  orders: ReadonlyArray<Order>,
): ReadonlyArray<CategoryTotal> {
  const sums = new Map<string, number>();

  for (const order of orders) {
    sums.set(
      order.category,
      (sums.get(order.category) ?? 0) + order.amountVnd,
    );
  }

  return Array.from(sums, ([category, totalVnd]) => ({
    category,
    totalVnd,
  }));
}

function createReportView(
  orders: ReadonlyArray<Order>,
): { getReport: () => ReadonlyArray<CategoryTotal> } {
  const getReport = lazyOnce(() => buildCategoryReport(orders));
  return { getReport };
}
```

`buildCategoryReport` dùng biến cục bộ `Map` để tích lũy và không sửa `orders` hay trạng thái chia sẻ, nên từ cùng giá trị đầu vào hợp lệ nó tạo ra báo cáo tương đương. `createReportView` thiết lập thời điểm và phạm vi cache. Cả hai trách nhiệm được đặt tên rõ ràng.

Có một **giả định quan trọng**: `orders` cần được xem như một **snapshot bất biến của một phiên bản dữ liệu**. `ReadonlyArray` chỉ giới hạn phép sửa khi kiểm tra kiểu TypeScript, không thực thi đóng băng dữ liệu lúc chạy. Nếu một nơi khác có thể sửa mảng hoặc các phần tử của mảng, kết quả được cache có thể lỗi thời hoặc phụ thuộc vào lúc tab được mở lần đầu.

Khi dữ liệu đơn hàng thay đổi, tạo **view mới với snapshot mới** hoặc dùng cache theo khóa phiên bản; không nên sử dụng mãi thunk cũ rồi mong nó biết dữ liệu đã thay đổi:

```ts
const version1: ReadonlyArray<Order> = [
  { id: "O-1", category: "book", amountVnd: 100_000 },
];

const view1 = createReportView(version1);
const firstReport = view1.getReport();
// book -> 100000

const version2: ReadonlyArray<Order> = [
  ...version1,
  { id: "O-2", category: "book", amountVnd: 50_000 },
];

const view2 = createReportView(version2);
const secondReport = view2.getReport();
// book -> 150000

// view1 vẫn mô tả phiên bản trước.
```

### 9.1. Các quyết định nên ghi trong thiết kế

Trước khi bổ sung lazy evaluation hoặc memoization, người thiết kế nên trả lời:

1. **Phép tính được cần đến khi nào?** Có thực sự có đường đi phổ biến không dùng kết quả?
2. **Có thể tính lại được không?** Phép tính thuần hay có I/O, random, thời gian, trạng thái ẩn?
3. **Kết quả chia sẻ trong phạm vi nào?** Một lời gọi, một phiên làm việc, một phiên bản dữ liệu, hay toàn ứng dụng?
4. **Điều gì làm cache hết hiệu lực?** Thay đổi đầu vào, cấu hình, giá, quyền truy cập, phiên bản luật nghiệp vụ?
5. **Dữ liệu rỗng, lỗi và retry có nghĩa gì?** Có cache `undefined`, ngoại lệ, Promise bị reject không?
6. **Kích thước kết quả và thời gian sống ra sao?** Liệu cache có giữ một cây dữ liệu lớn không còn cần thiết?
7. **Khi nào kết quả bắt buộc được tính?** Điểm ép đánh giá có thể khiến lỗi xuất hiện muộn, không nằm tại nơi tạo thunk.

Không có một lựa chọn tối ưu cho mọi tình huống: hàm bậc cao, hợp thành, dữ liệu bất biến, đệ quy, lazy evaluation và Functor/Monad đều là **công cụ tư duy** trong FP. Tập trung vào khả năng suy luận đúng và tác dụng phụ được tổ chức rõ ràng quan trọng hơn việc làm mọi phép tính trở nên lười.

## 10. Những bẫy thường gặp khi mô phỏng call by need

### Bẫy 1 — Tạo thunk mới ở mỗi lần đọc

```ts
let calculations = 0;
function costly() {
  calculations += 1;
  return 7;
}

// Tạo mới mỗi lần: mỗi thunk có cache riêng.
const x = lazyOnce(costly)();
const y = lazyOnce(costly)();
// calculations === 2
```

**Cách sửa:** Lưu cùng một thunk nếu mong muốn chia sẻ:

```ts
const shared = lazyOnce(costly);
const a = shared();
const b = shared();
// Hai lần đọc cùng một cached value.
```

### Bẫy 2 — Cho rằng generator tự ghi nhớ giá trị

Như đã thấy, một iterator giữ **vị trí duyệt**, không lưu toàn bộ phần tử đã đọc cho người dùng khác. Muốn nhiều người cùng đọc kết quả, phải xác định sẽ tạo lại generator hay cache danh sách đã materialize.

### Bẫy 3 — Dùng cache với dữ liệu thay đổi mà không có quy tắc làm mới

`lazyOnce(() => Date.now())` ghi nhớ **thời điểm gọi thunk lần đầu**, chứ không cho biết “thời điểm hiện tại” trong các lần gọi sau. Với logic thời hạn, nên truyền thời gian như một **đầu vào được lấy từ lớp ngoài**, hoặc đặt chính sách cache có hạn sử dụng.

### Bẫy 4 — Cache lỗi khác với cache giá trị

Helper `lazyOnce` của bài này **thử lại** sau lỗi đồng bộ, nhưng **ghi nhớ Promise bị reject** vì Promise đã được trả về thành công từ `compute`. Hai hành vi không mâu thuẫn; chúng áp dụng ở hai ranh giới khác nhau. Khi triển khai thật, hãy mô tả hợp đồng retry thay vì dựa vào sự ngẫu nhiên của cách cài.

### Bẫy 5 — Thunk tự ép chính nó

```ts
let recursive!: () => number;
recursive = lazyOnce(() => recursive() + 1);

// recursive(); // Vòng ép đánh giá đệ quy, gây tràn stack.
```

Một runtime lazy đầy đủ có thể có cơ chế phát hiện việc tính vòng (*black hole*). Helper đơn giản ở đây **không có** cơ chế ấy. Tính lười không làm mọi định nghĩa đệ quy trở nên hợp lệ; một phép tính bị ép đánh giá đệ quy vô hạn vẫn có thể không kết thúc.

### Bẫy 6 — Dùng kết quả memoized như vật thể bất biến dù còn bị sửa

```ts
const getList = lazyOnce(() => [1, 2, 3]);

const listA = getList();
listA.push(4);

const listB = getList(); // [1, 2, 3, 4]
```

Thứ được chia sẻ ở đây là **cùng tham chiếu mảng**. Nếu người dùng sửa mảng, các nơi nhận kết quả sau sẽ thấy thay đổi. Kiểu `ReadonlyArray`, bản sao phòng vệ, đóng băng dữ liệu phù hợp hoặc cấu trúc bất biến có thể giúp xác định hợp đồng; kỹ thuật cache **không tự tạo bất biến**.

## 11. Bài thực hành tổng hợp và câu hỏi suy luận

### 11.1. Dự đoán số lần đánh giá

Không chạy mã ngay; hãy tự tính `calls` sau mỗi bước:

```ts
let calls = 0;

const work = () => {
  calls += 1;
  return 10;
};

function twice(fn: () => number): number {
  return fn() + fn();
}

const A = twice(work);
const B = twice(lazyOnce(work));
const C = lazyOnce(work);
const D = C();
const E = C();

// A === 20; calls === 2 sau A
// B === 20; calls === 3 sau B
// C được tạo: calls vẫn === 3
// D === 10; calls === 4 sau D
// E === 10; calls vẫn === 4
```

Giải thích tại sao `B` chỉ làm tăng `calls` một lần, và tại sao tạo `C` chưa làm tăng `calls`.

### 11.2. Dự đoán biểu thức nào được ép đánh giá

```ts
function firstIfTrue(
  flag: boolean,
  first: () => number,
  second: () => number,
): number {
  return flag ? first() : second();
}

const result = firstIfTrue(
  true,
  () => 100,
  () => {
    throw new Error("should not run");
  },
);
// result === 100
```

Nếu đổi tham số `first` và `second` sang kiểu `number`, rồi truyền trực tiếp hai biểu thức tính ra giá trị đó, điều gì sẽ xảy ra? Nêu rõ tác động của việc đánh giá đối số trước thân hàm.

### 11.3. Thiết kế một cache đúng phạm vi

Ứng dụng tạo báo cáo theo danh sách giao dịch. Báo cáo có thể mất nhiều thời gian, nhưng chỉ 20% người dùng mở tab thống kê. Hãy thiết kế:

- Hàm thuần `buildReport(transactions)` chỉ nhận dữ liệu hợp lệ và trả báo cáo.
- Một thunk chỉ tính khi tab được mở.
- Một cơ chế bảo đảm mở tab nhiều lần với **cùng phiên bản dữ liệu** dùng kết quả cũ.
- Một quy tắc tạo mới hoặc vô hiệu hóa cache khi dữ liệu giao dịch thay đổi.
- Chính sách rõ ràng khi tính báo cáo thất bại, khi có hai người cùng yêu cầu, và khi báo cáo giữ quá nhiều bộ nhớ.

Đánh giá giải pháp theo các tiêu chí: số lần chạy phép tính, điều kiện kết thúc, bộ nhớ giữ lại, tính ổn định của dữ liệu và vị trí tác dụng phụ.

### 11.4. Câu hỏi kiểm tra khái niệm

1. **Call by name** và **call by need** đều hoãn tính. Điều gì khiến số lần đánh giá khác nhau?
2. Với `f(x) = 1`, việc truyền một biểu thức không kết thúc làm call by value khác call by need ra sao?
3. Tại sao kết quả của `Date.now()` hoặc một hàm đọc biến toàn cục có thể làm memoization đổi hành vi?
4. Một `Promise` đã được tạo có giống một thunk chưa gọi không? Nếu không, tại sao?
5. Vì sao việc gọi `Array.from(iterator)` lần hai trên **cùng iterator** không tính lại từ đầu?
6. Khi nào ghi nhớ kết quả của một phép tính thuần có thể làm chương trình tốn bộ nhớ hơn?
7. Thế nào là sự khác nhau giữa **lưu giá trị cho một thunk** và **lưu bảng kết quả theo khóa đầu vào**?
8. Nếu một chương trình yêu cầu tính lại dữ liệu giá mới ở mỗi lần xem, nên chọn đánh giá lại hay cache? Phải làm rõ điều kiện nghiệp vụ nào trước khi quyết định?
9. Vì sao sự khác nhau về thời điểm xuất hiện lỗi cũng được xem là khác biệt ngữ nghĩa?
10. Có thể mô phỏng call by need bằng thunk trong TypeScript hay không? Phần nào vẫn cần do người lập trình hoặc thư viện quản lý?

**Điểm đạt của bài học:** Bạn phân biệt được **tính trước**, **hoãn và tính lại**, **hoãn và chia sẻ**; dự đoán chính xác thời điểm ép đánh giá và số lần thực thi; hiểu rằng tính thuần, tác dụng phụ, kết thúc và bộ nhớ quyết định lúc nào hai cách đánh giá thực sự tương đương. Khi vận dụng vào thiết kế phần mềm, bạn biết đặt cache đúng phạm vi, chọn chính sách làm mới, và giữ các hành động bên ngoài ở ranh giới có thể kiểm soát.
