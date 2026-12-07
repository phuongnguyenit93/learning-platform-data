# Đánh giá sớm (eager evaluation) và đánh giá lười (lazy evaluation)

## Mục tiêu học tập

Trong lập trình hàm, việc viết một biểu thức và việc **tính ra giá trị của biểu thức ấy** không nhất thiết xảy ra cùng một thời điểm. Sau bài này, người học có thể:

- Phân biệt **đánh giá sớm** (*eager/strict evaluation*) và **đánh giá lười** (*lazy evaluation*) theo thời điểm một phép tính thực sự được thực hiện.
- Giải thích sự khác nhau giữa **truyền giá trị** (*call by value*), **truyền theo tên** (*call by name*) và **truyền theo nhu cầu** (*call by need*).
- Nhận biết `Array.map`, `filter`, `reduce`, generator, iterator, thunk, `Promise` và biểu thức điều kiện trong JavaScript/TypeScript đang tính ngay hay hoãn tính.
- Xây dựng pipeline dữ liệu theo nhu cầu, kể cả với nguồn sinh giá trị không có điểm kết thúc xác định.
- Suy luận về tính thuần, tác dụng phụ, thứ tự đánh giá, khả năng kết thúc, thời gian thực thi và bộ nhớ khi chọn chiến lược đánh giá.

## 1. Đánh giá một biểu thức nghĩa là gì?

**Đánh giá** (*evaluation*) là quá trình thực thi các bước cần thiết để thu được giá trị của một biểu thức. Ví dụ, biểu thức `3 * (4 + 2)` được đánh giá thành `18`. Trong một chương trình lớn hơn, hệ thống phải quyết định **khi nào** tính `4 + 2`: ngay lúc gặp biểu thức, hay chỉ khi giá trị ấy thật sự được dùng.

Phân biệt hai ý tưởng cốt lõi:

- **Eager evaluation:** tính biểu thức ngay tại thời điểm quy tắc thực thi yêu cầu, dù kết quả có thể không được dùng về sau. Với hàm truyền đối số theo giá trị, đối số thường được tính trước khi thân hàm chạy.
- **Lazy evaluation:** trì hoãn tính biểu thức đến lúc chương trình thực sự cần kết quả (*demand*). Tùy cơ chế, kết quả có thể được tính lại hoặc lưu để dùng tiếp.

Ví dụ giả định có một hàm chỉ quan tâm đến đối số đầu:

```text
first(42, expensiveCalculation())
```

Trong cơ chế truyền giá trị, `expensiveCalculation()` phải được tính để tạo đối số thứ hai trước khi `first` chạy. Nếu đối số được truyền dưới dạng phép tính trì hoãn, `first` có thể trả `42` mà không cần tính đối số thứ hai.

**Điều quan trọng:** eager và lazy nói về **thời điểm tính toán**, không trực tiếp nói hàm đó thuần hay không, và cũng không đồng nghĩa với *đồng bộ/bất đồng bộ*. Một phép tính được trì hoãn vẫn có thể chạy đồng bộ khi được yêu cầu; một lời gọi bất đồng bộ có thể bắt đầu công việc ngay.

## 2. Mô hình truyền đối số: value, name, need

Hãy xét phép tính `f(x) = x + x` với đối số là `expensive()`. Ba mô hình thường được so sánh như sau:

| Cơ chế | Khi nào đánh giá `expensive()`? | Nếu `x` được dùng hai lần | Nếu `x` không được dùng |
| --- | --- | --- | --- |
| **Call by value** | Trước khi chạy thân `f` | Tính một lần; truyền giá trị đã tính | Vẫn tính đối số trước lời gọi |
| **Call by name** | Mỗi khi thân `f` cần giá trị `x` | Có thể tính hai lần | Không cần tính |
| **Call by need** | Lần đầu thân `f` cần `x` | Tính một lần rồi dùng kết quả được ghi nhớ | Không cần tính |

**Call by need** thường là ý nghĩa mà người học nhắc đến khi nói về *lazy evaluation có chia sẻ kết quả*. Call by name cũng trì hoãn nhưng không mặc định ghi nhớ. Việc ghi nhớ này gọi là **memoization**.

Trong JavaScript/TypeScript, lời gọi hàm thông thường là **call by value** theo nghĩa giá trị biểu thức đối số được xác định trước khi vào thân hàm. Đối với object, giá trị được truyền là một tham chiếu đến cùng object; điều đó **không** có nghĩa ngôn ngữ dùng call by reference theo nghĩa tham số là một biến có thể gán thay cho biến của người gọi.

### 2.1. Truyền giá trị: phần không dùng vẫn được đánh giá

```ts
function first(a: number, _b: number): number {
  return a;
}

function fail(): number {
  throw new Error("Đối số đã được đánh giá");
}

// Trong JavaScript, fail() chạy trước khi first() bắt đầu:
// first(42, fail()); // Ném lỗi
```

Đổi cách truyền đối số thứ hai thành hàm không tham số có thể trì hoãn tính toán một cách tường minh:

```ts
function firstDeferred(a: number, _getB: () => number): number {
  return a;
}

const result = firstDeferred(42, () => fail());
// result = 42; fail() không được gọi.
```

Hàm `() => fail()` là một **thunk**: một hàm bọc phép tính để nó chỉ chạy khi được gọi. Ví dụ này cho thấy cách *mô phỏng* tính lười tại một ranh giới API trong ngôn ngữ vốn đánh giá đối số hàm theo giá trị.

### 2.2. Thunk không mặc định ghi nhớ

```ts
let computations = 0;

const compute = (): number => {
  computations += 1;
  return 21;
};

const twice = (getValue: () => number): number =>
  getValue() + getValue();

const a = twice(compute); // 42
// computations = 2; thunk đã được gọi hai lần.
```

Đây là hành vi tương tự *call by name*: mỗi lần cần kết quả, ta gọi lại thunk. Thao tác tăng `computations` chỉ phục vụ minh họa số lần thực thi; chính nó là một tác dụng phụ, vì vậy `compute` **không** phải pure function.

### 2.3. Thunk có ghi nhớ: gần với call by need

```ts
function lazy<T>(factory: () => T): () => T {
  let evaluated = false;
  let cachedValue: T | undefined;

  return () => {
    if (!evaluated) {
      cachedValue = factory();
      evaluated = true;
    }

    return cachedValue as T;
  };
}

computations = 0;
const getOnce = lazy(compute);

getOnce(); // 21, computations = 1
getOnce(); // 21, computations vẫn = 1
twice(getOnce); // 42, computations vẫn = 1
```

Hai biến `evaluated` và `cachedValue` được đóng gói trong closure. Cờ `evaluated` cho phép lưu chính xác cả trường hợp `factory()` trả `undefined`, thay vì dùng `undefined` để suy đoán đã tính hay chưa.

Phiên bản trên chỉ **cache kết quả thành công**: nếu `factory()` ném lỗi, cờ chưa được bật và lần gọi tiếp theo sẽ thử tính lại. Nếu cần ghi nhớ cả lỗi, xử lý đồng thời nhiều yêu cầu, hủy tác vụ hoặc giới hạn thời gian cache, phải thiết kế cơ chế rõ ràng hơn. Đây là một tiện ích minh họa, không phải bản cài đặt đầy đủ ngữ nghĩa lazy của một ngôn ngữ.

## 3. Tính nghiêm ngặt có thể khác nhau theo từng cấu trúc ngôn ngữ

Không nên gắn nhãn cả ngôn ngữ JavaScript là “mọi thứ đều eager”. JavaScript dùng đánh giá nghiêm ngặt cho đối số hàm thông thường, nhưng nhiều cấu trúc điều khiển **chỉ đánh giá nhánh cần thiết**.

```ts
const loggedIn = true;

const message = loggedIn
  ? "Chào mừng"
  : fail(); // Không chạy fail() vì điều kiện là true.

false && fail(); // Không đánh giá vế phải.
true || fail();  // Không đánh giá vế phải.

const nullableLabel = (): string | null => "giá trị";
const chosen = nullableLabel() ?? fail();
// chosen = "giá trị"; vế phải không chạy vì vế trái không null/undefined.
```

Đối với `&&`, `||`, `??`, ngôn ngữ có **short-circuit evaluation**. `&&` không đánh giá vế phải khi vế trái là falsy; `||` bỏ qua vế phải khi vế trái là truthy; `??` bỏ qua khi vế trái khác `null` và `undefined`. Các toán tử này trả **giá trị của toán hạng được chọn**, không luôn trả boolean.

Trong khi đó, `Array.map`, `Array.filter`, `Array.reduce` chạy callback ngay khi được gọi đối với các phần tử chúng xử lý:

```ts
const numbers = [1, 2, 3, 4];

const squares = numbers.map((x) => x * x);
// squares = [1, 4, 9, 16]; cả bốn phần tử đã được tính.

const biggerThanFive = squares.filter((x) => x > 5);
// biggerThanFive = [9, 16]; đã kiểm tra cả bốn kết quả.
```

`map` ở đây có tính **khai báo về cách biến đổi dữ liệu**, nhưng vẫn **eager về thời điểm thực thi**. Tính khai báo, tính thuần và tính lười là ba chiều cần phân biệt.

## 4. Generator và iterator: xử lý dữ liệu theo nhu cầu trong JavaScript

JavaScript không mặc định lazy cho lời gọi hàm, nhưng hỗ trợ **iterator** và **generator** để sản sinh giá trị theo từng lần yêu cầu. Thân một generator bắt đầu chạy khi consumer gọi `next()`, sau đó tạm dừng tại `yield`.

```ts
function* countdown(): Generator<number> {
  console.log("Bắt đầu tạo giá trị");
  yield 3;
  yield 2;
  yield 1;
}

const iterator = countdown();
// Chưa in gì: tạo iterator chưa chạy thân generator.

iterator.next(); // In log; trả { value: 3, done: false }.
iterator.next(); // Trả { value: 2, done: false }.
```

Generator trì hoãn phần tính **sau** điểm tạm dừng. Tuy nhiên, mỗi iterator giữ **trạng thái duyệt**: gọi `next()` tiếp sẽ tiến thêm. Đây là state ẩn bên trong cơ chế iterator, dù phần biến đổi đầu vào có thể được viết bằng những hàm thuần.

### 4.1. Tự xây pipeline lazy từ những hàm bậc cao

Ta viết các phép biến đổi nhận `Iterable<T>` và trả generator. Mỗi bước chỉ yêu cầu phần tử ở nguồn khi phía sau thực sự đòi giá trị mới:

```ts
function* integersFrom(start = 1): Generator<number> {
  for (let n = start; ; n += 1) {
    yield n;
  }
}

function* mapIter<A, B>(
  source: Iterable<A>,
  transform: (item: A) => B,
): Generator<B> {
  for (const item of source) {
    yield transform(item);
  }
}

function* filterIter<A>(
  source: Iterable<A>,
  predicate: (item: A) => boolean,
): Generator<A> {
  for (const item of source) {
    if (predicate(item)) yield item;
  }
}

function* takeIter<A>(
  source: Iterable<A>,
  count: number,
): Generator<A> {
  if (!Number.isInteger(count) || count < 0) {
    throw new RangeError("count phải là số nguyên không âm");
  }

  if (count === 0) return;

  let taken = 0;
  for (const item of source) {
    yield item;
    taken += 1;
    if (taken === count) break;
  }
}

const evens = filterIter(integersFrom(1), (x) => x % 2 === 0);
const squaresOfEvens = mapIter(evens, (x) => x * x);
const firstFive = Array.from(takeIter(squaresOfEvens, 5));

// firstFive = [4, 16, 36, 64, 100]
```

Ta đã định nghĩa một nguồn có thể sinh số không giới hạn, nhưng chỉ tiêu thụ số phần tử đủ để tìm năm số chẵn đầu tiên. Mảng kết quả hữu hạn gồm năm phần tử; pipeline không tạo trước một mảng vô hạn. Bộ lọc phải xét các số lẻ để tìm số chẵn: **lấy năm đầu ra không nhất thiết chỉ tính năm đầu vào**.

```mermaid
flowchart LR
    S["Nguồn 1, 2, 3, ..."] --> F["filter: chỉ số chẵn"]
    F --> M["map: bình phương"]
    M --> T["take: 5 kết quả"]
    T --> R["[4, 16, 36, 64, 100]"]
```

**Lưu ý về việc tiêu thụ:** `Array.from(iterable)` tạo mảng bằng cách lấy các phần tử cho đến khi iterator kết thúc. Với `Array.from(integersFrom())`, phép duyệt không kết thúc, có thể chiếm tài nguyên cho đến khi chương trình gặp giới hạn; không chạy trên nguồn không hữu hạn nếu chưa có `take` hoặc điều kiện dừng khác.

### 4.2. Pipeline lười không đồng nghĩa với tính toán thuần

```ts
function* withLogging(): Generator<number> {
  console.log("Tạo số 1");
  yield 1;
  console.log("Tạo số 2");
  yield 2;
}

const stream = withLogging();
// Chưa có log.

stream.next(); // Log "Tạo số 1".
stream.next(); // Log "Tạo số 2".
```

Tác dụng phụ chỉ **bị hoãn** đến lúc consumer yêu cầu phần tử, chứ không biến mất. Tương tự, `filterIter` và `mapIter` có thể gọi callback có side effect. Trong thiết kế FP, nên giữ hàm `transform`/`predicate` thuần khi có thể và đặt log, I/O, lưu trữ ở ranh giới điều phối.

Một generator object thông thường là một iterator **duyệt một lần**. Nếu muốn hai lần duyệt độc lập, hãy tạo **hai iterator mới** từ một hàm generator, thay vì sử dụng lại iterator đã tiêu thụ. Điều này ảnh hưởng đến cách thiết kế API vì một luồng dữ liệu lười có thể có hành vi phụ thuộc lần đọc trước.

## 5. Lazy evaluation khác gì với bất đồng bộ?

**Lazy** trả lời: *đã bắt đầu tính chưa?* **Asynchronous** trả lời: *cách chương trình nhận kết quả và tiếp tục công việc ra sao khi tác vụ chưa hoàn tất?* Hai thuộc tính này độc lập.

Trong JavaScript, hàm executor truyền cho `new Promise(...)` chạy **ngay lúc khởi tạo Promise**, dù chưa ai đăng ký `.then()` hoặc `await`:

```ts
const job = new Promise<number>((resolve) => {
  console.log("Executor chạy ngay");
  resolve(42);
});

// Log đã xuất hiện; await không phải thao tác kích hoạt executor.
```

Tương tự, gọi `fetch(url)` thông thường sẽ khởi tạo yêu cầu mạng lúc gọi; chỉ việc chưa `await` kết quả không có nghĩa yêu cầu chưa bắt đầu. Muốn **trì hoãn việc khởi tạo**, có thể truyền vào một hàm tạo tác vụ:

```ts
type User = Readonly<{ id: string; name: string }>;

async function loadUser(id: string): Promise<User> {
  const response = await fetch(`/api/users/${encodeURIComponent(id)}`);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return (await response.json()) as User;
}

const deferredRequest = () => loadUser("u-123");
// Chưa có yêu cầu mạng ở dòng này.

// Tại ranh giới thực thi, consumer mới gọi:
// const user = await deferredRequest();
```

Sau khi gọi `deferredRequest()`, công việc bất đồng bộ bắt đầu; lần gọi sau sẽ bắt đầu **tác vụ mới**. Nếu muốn chia sẻ cùng một yêu cầu giữa nhiều consumer, cần một chính sách cache hoặc memoization cho Promise, kèm cách xử lý lỗi và vô hiệu hóa cache. Vì vậy không nên dùng hai từ “lazy” và “async” thay thế cho nhau.

## 6. Quan hệ với lập trình hàm, hàm thuần và hợp thành

Các khái niệm trong FP hướng tới những câu hỏi khác nhau:

| Khái niệm | Quan tâm đến | Có thể kết hợp với eager/lazy? |
| --- | --- | --- |
| **Pure function** | Cùng đầu vào cho cùng kết quả quan sát được; không có tác dụng phụ | Có; tính thuần không quyết định thời điểm gọi |
| **Immutable data** | Không thay đổi dữ liệu hiện có sau khi tạo | Có; giá trị bất biến vẫn có thể được tính ngay hoặc tính khi cần |
| **Higher-order function** | Nhận hoặc trả về hàm | Có; `Array.map` thường eager, `mapIter` lazy |
| **Composition** | Ghép các phép biến đổi thành phép biến đổi lớn | Có; pipeline lười chỉ thực hiện phần được consumer yêu cầu |
| **Recursion** | Định nghĩa bài toán qua trường hợp cơ sở và bài toán con | Có; trong ngôn ngữ lười, cấu trúc đệ quy có thể được khai triển từng phần |
| **Functor/Monad** | Biểu diễn phép biến đổi và nối phép tính trong một ngữ cảnh theo những quy luật nhất định | Không tự áp đặt chiến lược đánh giá; phải xem API và runtime cụ thể |

Ví dụ `map` của một kiểu dữ liệu có thể trả về một cấu trúc mới được tính ngay, hoặc một mô tả phép tính sẽ chạy sau. Chỉ nhìn thấy từ khóa `map` hoặc `flatMap` không đủ để kết luận về tính lười. Các luật Functor/Monad nói về ý nghĩa hợp thành, còn chiến lược đánh giá và tác dụng phụ phụ thuộc ngữ nghĩa triển khai.

Khi hàm biến đổi thuần, việc thay đổi thời điểm tính thường dễ suy luận hơn vì không có log hoặc cập nhật trạng thái ngoài xuất hiện ở các thời điểm khác nhau. Dù vậy, thay đổi chiến lược đánh giá vẫn có thể ảnh hưởng đến **khả năng kết thúc, thời điểm ném lỗi và tài nguyên sử dụng**.

## 7. Ngôn ngữ lười: ví dụ Haskell và khả năng xử lý danh sách vô hạn

Haskell sử dụng **non-strict semantics**, và các triển khai phổ biến áp dụng cơ chế tương tự **call by need** cho những biểu thức thích hợp. Chương trình có thể mô tả một danh sách không có phần tử cuối nhưng chỉ đánh giá số phần tử mà consumer thực sự đòi hỏi.

```haskell
-- Haskell: [1..] là danh sách số nguyên tăng dần không có điểm kết thúc.
take 5 (map (*2) [1..])
-- [2,4,6,8,10]

take 3 (filter even [1..])
-- [2,4,6]
```

`take` yêu cầu một số phần tử giới hạn; `map` và `filter` đáp ứng từng phần. Ta không phải tạo toàn bộ danh sách nguồn trước. Những ví dụ này minh họa **dữ liệu lười kết hợp với consumer có nhu cầu hữu hạn**.

### 7.1. Fold phải và tính lười

Một nét quan trọng của `foldr` trên danh sách lười: hàm kết hợp nhận kết quả của phần đuôi **dưới dạng phép tính có thể được trì hoãn**. Nếu hàm kết hợp không cần phần đuôi, fold có thể hoàn thành dù còn phần đuôi vô hạn.

```haskell
foldr (||) False (True : repeat False)
-- True
```

Toán tử `||` chỉ cần vế trái khi nó là `True`; `foldr` không phải duyệt hết các giá trị `False` ở đuôi. **Nhưng không phải mọi `foldr` đều dừng trên dữ liệu vô hạn**: chẳng hạn muốn tính tổng toàn bộ dãy số tự nhiên thì không có kết quả hữu hạn để trả.

Ngược lại, `foldl` thường cần đi đến cuối danh sách để trả giá trị tích lũy cuối, nên không thích hợp để hoàn tất một phép tổng hợp trên danh sách vô hạn. Với danh sách hữu hạn lớn trong Haskell, `foldl` lười còn có thể tích lũy nhiều thunk chưa được đánh giá; `foldl'` trong `Data.List` buộc tính giá trị tích lũy qua các bước và thường phù hợp hơn cho tổng, đếm.

**Không áp dụng trực tiếp điều này cho `Array.reduceRight` trong JavaScript.** `reduceRight` vẫn duyệt một mảng hữu hạn từ phải sang trái theo API eager; nó không nhận một danh sách lười vô hạn và không tự thực hiện short-circuit như ví dụ Haskell.

## 8. Khi chiến lược đánh giá thay đổi kết quả quan sát được

Trong mô hình lý tưởng với phép tính thuần, kết thúc bình thường và tài nguyên không bị giới hạn, eager và lazy có thể tạo **cùng giá trị đầu ra**. Trong ứng dụng thật, khác biệt quan trọng xuất hiện ở những trường hợp sau.

### 8.1. Phép tính không kết thúc

```haskell
-- Haskell: đối số thứ hai không được sử dụng.
const 42 undefined
-- 42
```

Haskell không buộc đánh giá `undefined` để thực hiện `const 42`, vì đối số thứ hai không được dùng. Trong JavaScript, `first(42, fail())` đã ném lỗi trước khi vào hàm. Đây là minh họa về **chiến lược đánh giá**, không phải lời khuyên dựa vào biểu thức lỗi hoặc vòng lặp vô hạn để điều khiển chương trình.

### 8.2. Tác dụng phụ và thứ tự xảy ra

Nếu hai phép tính ghi log hoặc cập nhật cùng dữ liệu bên ngoài, việc hoãn một phép có thể làm log xuất hiện muộn hơn, ít lần hơn hoặc hoàn toàn không xuất hiện. Memoization còn có thể giảm số lần I/O nhưng cũng có thể giữ lại kết quả đã cũ. Vì thế:

- Đặt phép tính nghiệp vụ thuần bên trong pipeline để dễ thay đổi chiến lược đánh giá.
- Tách thời điểm **khai báo công việc** khỏi thời điểm **thực thi I/O** bằng tên API và ranh giới gọi rõ ràng.
- Nếu cần hành động đúng một lần, không suy từ tính lười rằng việc đó sẽ được thực thi đúng một lần; phải có hợp đồng rõ ràng về số lần gọi, retry, hủy và cache.

### 8.3. Ngoại lệ và thời điểm xử lý lỗi

Một pipeline lazy có thể tạo ra thành công vài phần tử rồi mới ném lỗi tại phần tử tiếp theo. Ngược lại, một phép `Array.map` eager có thể ném lỗi ngay trong lúc xây dựng mảng, trước khi consumer nhận được mảng kết quả. Mã gọi cần xác định nơi thực sự **tiêu thụ** pipeline để đặt xử lý lỗi phù hợp.

## 9. Hiệu năng: tính ít hơn không phải lúc nào cũng tốt hơn

Sự khác biệt điển hình nằm ở lượng công việc cần thực hiện và lượng dữ liệu trung gian cần giữ.

| Tình huống | Eager | Lazy | Đánh đổi thực tế |
| --- | --- | --- | --- |
| Chỉ cần 10 kết quả đầu tiên của tập rất lớn | Có thể xử lý toàn bộ tập trước | Có thể ngừng sau khi đủ 10 kết quả | Lazy giúp tiết kiệm công việc nếu pipeline và nguồn hỗ trợ dừng sớm |
| Cần toàn bộ kết quả và dùng nhiều lần | Tính một lần, truy cập trực tiếp | Có thể phát sinh chi phí iterator, thunk và cache | Eager có thể đơn giản và nhanh hơn |
| Xử lý nguồn sự kiện theo luồng | Cần gom hoặc từng lô dữ liệu | Dùng iterator/stream để xử lý dần | Cần quản lý backpressure và vòng đời tài nguyên |
| Giữ tham chiếu đến dữ liệu đầu nguồn | Mảng trung gian có thể tốn bộ nhớ | Thunk/closure cũng có thể giữ tham chiếu lâu | Lazy không bảo đảm bộ nhớ thấp |
| Đầu vào không có điểm kết thúc | Không thể tạo toàn bộ mảng trước | Có thể đọc một tiền tố hữu hạn | Vẫn cần giới hạn, điều kiện dừng hoặc nhu cầu hữu hạn |
| Gọi callback có tác dụng phụ | Thường diễn ra khi tạo kết quả | Diễn ra lúc tiêu thụ kết quả | Thứ tự và số lần thực thi có thể thay đổi |

### 9.1. Vấn đề bộ nhớ: giữ thunk, giữ phần đầu của chuỗi

Lazy có thể giảm số phần tử được tạo, nhưng cũng có thể giữ các biểu thức trì hoãn, closure và dữ liệu nguồn chưa được giải phóng. Trong một số runtime, việc giữ tham chiếu đến phần đầu của một danh sách lười có thể ngăn bộ gom rác thu hồi phần đã xử lý. Trong Haskell, một chuỗi `foldl` không nghiêm ngặt có thể xây lên một *thunk chain* lớn.

Trong JavaScript, generator có thể giữ biến cục bộ, kết nối, handle hoặc iterator bên trong cho đến khi hoàn tất hay được đóng. Nếu dừng tiêu thụ sớm, cần để ý vòng đời tài nguyên; `for...of` thông thường gọi phương thức `return()` của iterator khi thoát sớm, và `try/finally` trong generator hữu ích để giải phóng tài nguyên:

```ts
function* resourceExample(): Generator<number> {
  console.log("Mở tài nguyên");
  try {
    yield 1;
    yield 2;
  } finally {
    console.log("Đóng tài nguyên");
  }
}

for (const value of resourceExample()) {
  console.log(value);
  break;
}
// Mở tài nguyên -> 1 -> Đóng tài nguyên
```

Ví dụ dùng log thay cho tài nguyên thật để cho thấy cơ chế đóng. Nếu consumer giữ iterator mà không hoàn tất hoặc gọi `return()`, không thể mặc định `finally` sẽ chạy ngay khi không còn sử dụng nó.

### 9.2. Không thể kết luận độ phức tạp chỉ từ chữ “lazy”

Một pipeline `filter` có thể phải đọc rất nhiều phần tử nguồn trước khi tìm thấy phần tử hợp lệ đầu tiên. Một bước `map` thuần vẫn có thể tốn thời gian lớn cho mỗi phần tử. Nếu memoization giữ tất cả kết quả từng tính, chi phí bộ nhớ tăng theo số phần tử đã xem.

Vì vậy, hãy so sánh **lượng dữ liệu thực sự tiêu thụ**, **chi phí mỗi bước**, **số lần lặp**, **lượng bộ nhớ giữ lại** và **việc giải phóng tài nguyên**. Chỉ dùng benchmark có đầu vào và ràng buộc tương tự ứng dụng khi cần tối ưu hiệu năng.

## 10. Cách chọn eager hay lazy trong thiết kế phần mềm

Một quy trình ra quyết định thực tế:

1. **Xác định nhu cầu đầu ra.** Consumer cần tất cả kết quả ngay hay chỉ một tiền tố, một kết quả đầu tiên hoặc kết quả theo yêu cầu?
2. **Xác định đặc điểm nguồn.** Dữ liệu nhỏ/hữu hạn, rất lớn, đến liên tục hay có thể vô hạn? Đọc nguồn có tốn I/O hoặc tài nguyên hay không?
3. **Xác định hành vi callback.** Hàm biến đổi có thuần không? Có log, lỗi, ngẫu nhiên, đồng hồ, ghi dữ liệu hoặc gọi mạng không?
4. **Kiểm tra tính lặp lại.** Consumer có duyệt kết quả nhiều lần không? Một iterator dùng một lần có đủ không, hay cần cache/khả năng tạo iterator mới?
5. **Đặt điều kiện dừng và giải phóng tài nguyên.** Với lazy, mọi nguồn có thể không kết thúc cần chính sách tiêu thụ hữu hạn hoặc dừng đúng lúc.
6. **Đo đạc khi cần.** Lựa chọn theo tính đúng đắn và độ rõ nghĩa trước; benchmark với dữ liệu thực tế khi tối ưu tài nguyên.

Ví dụ, với danh sách 20 mặt hàng trong giỏ, `array.map(...).reduce(...)` eager thường rõ ràng và đủ nhanh. Với hàng triệu bản ghi chỉ cần tìm 5 bản ghi hợp lệ đầu tiên, pipeline dùng iterator/stream có thể tránh tạo mảng trung gian không cần thiết. Với báo cáo tổng hợp toàn bộ dữ liệu, nguồn lazy vẫn cần duyệt hết nếu nghiệp vụ yêu cầu đủ kết quả; lợi ích chủ yếu có thể đến từ xử lý theo dòng và giảm bộ nhớ đệm.

## 11. Những ngộ nhận thường gặp

1. **“Lập trình hàm luôn đánh giá lười.”** Không đúng. Nhiều ngôn ngữ và API hỗ trợ FP nhưng vẫn eager; `Array.map` của JavaScript là ví dụ.
2. **“Lazy thì không bao giờ tính.”** Lazy chỉ hoãn đến khi có nhu cầu. Nếu consumer đòi toàn bộ kết quả, phép tính vẫn phải chạy.
3. **“Có `Promise` nghĩa là lazy.”** Promise mô tả kết quả bất đồng bộ; tạo Promise hoặc gọi API thường khởi động công việc ngay.
4. **“Truyền một callback đồng nghĩa với call by need.”** Callback chỉ hoãn công việc; nếu được gọi hai lần, tính toán có thể chạy hai lần. Call by need còn yêu cầu chia sẻ kết quả.
5. **“Dùng generator thì code thuần.”** Generator có trạng thái duyệt và có thể chứa tác dụng phụ. Lazy và purity độc lập.
6. **“Lazy luôn tiết kiệm bộ nhớ.”** Thunk, closure, bộ nhớ cache hoặc dữ liệu nguồn bị giữ lại có thể làm bộ nhớ tăng.
7. **“`reduceRight` giống `foldr` trong ngôn ngữ lazy.”** `Array.reduceRight` của JavaScript xử lý mảng hữu hạn theo API eager; `foldr` trên danh sách lười có thể khai thác nhu cầu hữu hạn.
8. **“Nếu phép tính cho cùng giá trị thì eager/lazy tương đương trong mọi trường hợp.”** Thời điểm lỗi, tác dụng phụ, khả năng kết thúc và mức dùng tài nguyên có thể khác.

## 12. Bài tập tự kiểm tra

**Bài 1 — Dự đoán số lần tính.** Cho đoạn mã sau, hãy cho biết `calls` sau ba lời gọi `get()` bằng bao nhiêu; sau đó thay `get = () => expensive()` bằng `get = lazy(expensive)` và giải thích sự khác biệt:

```ts
let calls = 0;
const expensive = () => { calls += 1; return 7; };
const get = () => expensive();

get();
get();
get();
```

**Bài 2 — So sánh pipeline.** Với `const nums = [1, 2, 3, 4, 5]`, hãy viết một phiên bản eager (`filter` rồi `map`) và một phiên bản lazy (`filterIter` rồi `mapIter`) để bình phương các số lẻ. Nếu chỉ lấy một kết quả đầu, phiên bản nào có thể tránh xử lý phần còn lại?

**Bài 3 — Phân biệt async/lazy.** Tại sao `const p = fetch(url)` có thể đã bắt đầu I/O dù chưa có `await p`? Sửa API để consumer là bên quyết định thời điểm khởi tạo tác vụ.

**Bài 4 — Hành vi khác nhau.** Giải thích tại sao `first(42, fail())` ném lỗi nhưng `firstDeferred(42, () => fail())` lại không. Nếu `firstDeferred` bắt đầu gọi `_getB()`, điều gì sẽ thay đổi?

**Bài 5 — Dữ liệu không hữu hạn.** Từ `integersFrom(1)`, hãy dùng `filterIter`, `mapIter` và `takeIter` để lấy bốn giá trị lập phương của các số chia hết cho `3`. Cho biết vì sao không nên dùng `Array.from(integersFrom(1))`.

### Đáp án định hướng

- Bài 1: thunk không cache làm `calls = 3`; `lazy(expensive)` làm `calls = 1` sau ba lần gọi nếu phép tính thành công.
- Bài 2: kết quả cuối là `[1, 9, 25]`; pipeline lazy có thể dừng sau khi nhận phần tử đầu, còn chuỗi `Array.filter(...).map(...)` đã duyệt và tạo kết quả ngay.
- Bài 3: `await` nhận kết quả, không khởi tạo lời gọi trước đó; truyền `() => fetch(url)` để hoãn việc gọi.
- Bài 4: truyền đối số theo giá trị đánh giá `fail()` trước; thunk hoãn việc ném lỗi cho đến khi được gọi.
- Bài 5: kết quả `[27, 216, 729, 1728]`, tương ứng `3³`, `6³`, `9³`, `12³`; nguồn chưa có điểm kết thúc nên cần giới hạn số đầu ra.

## Kết luận

**Eager evaluation** thực hiện tính toán khi các biểu thức được yêu cầu trong luồng thực thi nghiêm ngặt; **lazy evaluation** trì hoãn đến khi có nhu cầu và có thể ghi nhớ kết quả để tránh tính lại. Hướng tư duy của lập trình hàm cho phép mô tả các phép biến đổi giá trị rõ ràng, nhưng không bắt buộc mọi chương trình phải lười. Chọn chiến lược dựa trên nhu cầu tiêu thụ, tính thuần, khả năng kết thúc, số lần thực thi, chi phí bộ nhớ và ranh giới tác dụng phụ; khi đó ta có thể phối hợp eager và lazy trong cùng một thiết kế một cách có chủ đích.
