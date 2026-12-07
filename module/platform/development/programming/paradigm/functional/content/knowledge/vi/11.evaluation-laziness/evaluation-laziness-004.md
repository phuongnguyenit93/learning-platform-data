# Khi nào một phép tính thực sự được kích hoạt?

Trong chương **Đánh giá và tính lười** của **Functional Programming**, câu hỏi “khi nào phép tính chạy?” quan trọng không kém “phép tính cho kết quả gì?”. Một biểu thức có thể đã được **mô tả**, một hàm có thể đã được **tạo**, nhưng việc tính ra giá trị có thể diễn ra ngay, chỉ khi có yêu cầu, hoặc không bao giờ diễn ra.

Điều này ảnh hưởng trực tiếp đến hiệu năng, khả năng xử lý dãy vô hạn, thứ tự tác dụng phụ, thời điểm phát sinh lỗi và cách suy luận về chương trình. **Lazy evaluation (đánh giá lười)** là chiến lược trì hoãn phép tính cho tới khi kết quả của nó thực sự cần thiết. Nhưng cần phân biệt sự trì hoãn với **đánh giá nghiêm ngặt (strict/eager evaluation)**, **thực thi bất đồng bộ (asynchronous execution)** và **ghi nhớ kết quả (memoization)**.

Các ví dụ TypeScript trong bài sử dụng ngôn ngữ JavaScript vốn chủ yếu đánh giá đối số theo kiểu nghiêm ngặt, đồng thời có những cơ chế trì hoãn tường minh như hàm bao (*thunk*) và generator. Một số ví dụ Haskell minh họa cách ngôn ngữ có đánh giá lười mặc định xử lý nhu cầu dùng kết quả.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **evaluation**, **demand**, **forcing**, **eager** và **lazy** bằng ví dụ cụ thể.
2. Xác định thời điểm đánh giá đối số, nhánh điều kiện, biểu thức trì hoãn, generator và Promise.
3. Phân biệt **call-by-value**, **call-by-name** và **call-by-need**, đặc biệt ở việc đánh giá lại hay chia sẻ kết quả.
4. Thiết kế pipeline chỉ xử lý những phần tử thật sự được yêu cầu.
5. Phân tích những đánh đổi về bộ nhớ, thời điểm lỗi, tác dụng phụ và khả năng tái sử dụng.

## 1. “Kích hoạt” một phép tính nghĩa là gì?

**Đánh giá biểu thức (evaluation)** là quá trình xác định giá trị hoặc hành vi của biểu thức theo quy tắc của ngôn ngữ. Khi nói một phép tính được “kích hoạt”, ta thường muốn biết **thời điểm phần công việc để tính giá trị bắt đầu thực hiện**. Điều đó không nhất thiết đồng nghĩa với thời điểm công việc hoàn thành.

Ví dụ, phép cộng hai số là công việc nhỏ có thể hoàn thành ngay. Một lời gọi đọc dữ liệu qua mạng có thể **bắt đầu** ngay nhưng **hoàn thành** sau đó. Một phép biến đổi lười có thể đã được mô tả nhưng chưa đọc phần tử nào của nguồn.

Một số thuật ngữ cần nắm:

| Thuật ngữ | Ý nghĩa | Câu hỏi cần đặt ra |
|---|---|---|
| **Eager/strict** (háo hức/nghiêm ngặt) | Giá trị đầu vào thường được tính trước khi sử dụng trong lời gọi | Có tính dù kết quả không được dùng không? |
| **Deferred** (trì hoãn) | Công việc được gói lại để có thể kích hoạt về sau | Ai sẽ gọi hoặc kích hoạt nó? |
| **Lazy** (lười) | Công việc chỉ được thực hiện khi một kết quả cần thiết được yêu cầu | Nhu cầu nào làm nó chạy? |
| **Demand** (nhu cầu) | Một ngữ cảnh cần biết giá trị để tiếp tục | Có thật sự cần kết quả hay không? |
| **Force** (buộc đánh giá) | Yêu cầu giá trị từ một phép tính đã được trì hoãn | Buộc đánh giá tới mức nào? |
| **Memoization** (ghi nhớ kết quả) | Lưu kết quả của phép tính đã thực hiện để tái sử dụng | Lần yêu cầu kế tiếp có phải tính lại không? |

Ta có thể hình dung một phép tính trì hoãn như sau:

```text
Tạo mô tả phép tính
         |
         v
   Chưa đánh giá
         |
         | có người cần giá trị (demand / force)
         v
      Đánh giá
         |
         +----> Trả kết quả (có thể ghi nhớ để dùng lại)
         |
         +----> Phát sinh lỗi nếu phép tính thất bại
```

Mấu chốt là **sự tồn tại của một mô tả phép tính không bảo đảm phép tính đã chạy**. Ngược lại, một phép tính trong môi trường eager vẫn có thể chạy dù người gọi không dùng giá trị trả về.

## 2. Trong JavaScript, đối số thường được tính trước lời gọi

Xét đoạn TypeScript:

```ts
function calculate(): number {
  console.log("Tính đối số");
  return 10 * 2;
}

function accept(value: number): number {
  console.log("Vào hàm accept");
  return value + 1;
}

const answer = accept(calculate());
// In lần lượt:
// Tính đối số
// Vào hàm accept
// answer === 21
```

Vì đối số của `accept` là biểu thức `calculate()`, JavaScript phải đánh giá biểu thức đối số ấy trước khi đi vào thân `accept`. Điều này vẫn đúng ngay cả khi `accept` không sử dụng tham số:

```ts
function ignore(_value: number): string {
  return "finished";
}

ignore(calculate()); // Vẫn in "Tính đối số"
```

Đây là minh họa của **call-by-value**: hàm nhận giá trị đã được đánh giá của đối số. Đối với đối tượng trong JavaScript, “giá trị” được truyền là một tham chiếu tới đối tượng; điều đó **không có nghĩa đối tượng bị sao chép sâu**.

### 2.1. Nghiêm ngặt không có nghĩa mọi biểu thức con đều chạy

Các toán tử điều kiện có quy tắc **short-circuit (đoản mạch)**: chỉ đánh giá phần cần thiết để xác định kết quả.

```ts
function expensiveCheck(): boolean {
  console.log("Đã kiểm tra");
  return true;
}

const a = false && expensiveCheck(); // Không gọi expensiveCheck
const b = true || expensiveCheck();   // Không gọi expensiveCheck
const c = true && expensiveCheck();  // Có gọi expensiveCheck

const value: number | null = null;
const fallback = value ?? (expensiveCheck() ? 1 : 0);
// Có gọi expensiveCheck vì vế trái của ?? là null.
```

Tương tự, trong biểu thức `condition ? whenTrue() : whenFalse()` chỉ một trong hai nhánh được đánh giá. Đối với `&&` và `||`, JavaScript trả về giá trị của toán hạng được chọn chứ không tự ép toàn bộ biểu thức thành boolean. Với `??`, vế phải chỉ chạy khi vế trái là `null` hoặc `undefined`.

Vì vậy, “JavaScript là ngôn ngữ eager” chỉ mô tả **chiến lược đánh giá thông thường**, không phủ nhận các quy tắc điều kiện hay cơ chế trì hoãn tường minh.

## 3. Trì hoãn bằng hàm bao: tạo trước, tính sau

Một **thunk** là hàm không nhận đối số được dùng để bao một phép tính, giúp kiểm soát thời điểm gọi phép tính đó:

```ts
function heavyWork(): number {
  console.log("Đang tính");
  return 6 * 7;
}

const eagerResult = heavyWork();
// In "Đang tính" ngay tại dòng trên.

const later = () => heavyWork();
// Chỉ tạo hàm; chưa in thêm gì.

const lazyResult = later();
// Lúc này mới in "Đang tính"; lazyResult === 42.
```

Hai biểu thức có ý nghĩa khác nhau:

- `heavyWork()` yêu cầu thực hiện công việc **ngay tại lời gọi**.
- `() => heavyWork()` tạo một **giá trị hàm** đại diện cho công việc; công việc chỉ chạy nếu có lời gọi `later()`.

Trong JavaScript, bản thân việc **truyền thunk** vẫn là truyền một giá trị theo cơ chế call-by-value. Điểm trì hoãn đến từ việc lập trình viên **không gọi hàm bao ngay**.

### 3.1. Call-by-name và call-by-need khác nhau ở việc tính lại

Trong lý thuyết ngôn ngữ lập trình có ba chiến lược đáng phân biệt:

| Chiến lược | Thời điểm đánh giá biểu thức đối số | Nếu giá trị cần dùng hai lần |
|---|---|---|
| **Call-by-value** | Trước khi vào thân hàm | Thường đánh giá một lần, rồi dùng giá trị đã có |
| **Call-by-name** | Khi biểu thức đối số được cần đến | Có thể đánh giá lại mỗi lần tham chiếu |
| **Call-by-need** | Khi biểu thức đối số được cần đến lần đầu | Ghi nhớ kết quả và chia sẻ cho lần dùng sau |

Hãy mô phỏng ý tưởng call-by-name bằng thunk được gọi hai lần:

```ts
function sumTwice(getNumber: () => number): number {
  return getNumber() + getNumber();
}

const withoutCache = () => {
  console.log("Tính 21");
  return 21;
};

const total = sumTwice(withoutCache);
// In "Tính 21" hai lần.
// total === 42
```

Phép mô phỏng này không biến TypeScript thành ngôn ngữ call-by-name: ta **chủ động gọi** `getNumber()` trong thân hàm. Nó minh họa hệ quả quan trọng: nếu không lưu kết quả, một phép tính trì hoãn có thể bị thực hiện nhiều lần.

### 3.2. Trì hoãn có ghi nhớ kết quả

Một thunk kiểu **call-by-need** có thể được mô phỏng bằng cách lưu kết quả sau lần đánh giá thành công đầu tiên:

```ts
function memoizeThunk<T>(compute: () => T): () => T {
  let state:
    | { kind: "pending" }
    | { kind: "ready"; value: T } = { kind: "pending" };

  return () => {
    if (state.kind === "ready") {
      return state.value;
    }

    const value = compute();
    state = { kind: "ready", value };
    return value;
  };
}

const withCache = memoizeThunk(() => {
  console.log("Tính 21");
  return 21;
});

const cachedTotal = sumTwice(withCache);
// Chỉ in "Tính 21" một lần.
// cachedTotal === 42
```

Thời điểm **tạo** `withCache` không kích hoạt phép tính. Lời gọi đầu tiên đánh giá `compute()` và lưu kết quả; lời gọi thứ hai trả về kết quả đã có. Trong cách triển khai cụ thể này, **nếu `compute()` ném lỗi thì lỗi không được lưu**, nên lần gọi kế tiếp sẽ thử tính lại.

Lưu ý rằng ví dụ dùng biến `state` có thể thay đổi bên trong closure. Đó là **cơ chế lưu đệm nội bộ**, không phải một hàm không dùng trạng thái theo nghĩa cứng nhắc. Với phép tính thuần khiết, cache thường không thay đổi kết quả quan sát được; nhưng nếu `compute` ghi log, đọc đồng hồ, ghi cơ sở dữ liệu hay làm việc khác có tác dụng phụ, trì hoãn và chỉ chạy một lần có thể **làm thay đổi hành vi**. Ví dụ log ở trên được thêm vào chính để người học nhìn thấy số lần kích hoạt.

## 4. Khi nào một ngôn ngữ có lazy evaluation mặc định buộc đánh giá?

Trong các ngôn ngữ có cơ chế lười như Haskell, một biểu thức có thể biểu diễn công việc chưa thực hiện. Hệ thống chỉ đánh giá phần **thật sự được yêu cầu** để tạo kết quả. Với cách hiện thực thông thường trong Haskell, tính lười đi cùng **chia sẻ kết quả** theo tinh thần call-by-need.

Ví dụ Haskell:

```haskell
answer = let unused = error "not evaluated" in 42
-- answer có giá trị 42: biến unused không được cần tới.

firstFive = take 5 [1..]
-- firstFive = [1,2,3,4,5]
```

Trong `answer`, việc định nghĩa `unused` không có nghĩa biểu thức gây lỗi đã được chạy. Vì kết quả là `42` và không cần `unused`, lời gọi `error` không bị buộc đánh giá. Trong `take 5 [1..]`, danh sách số nguyên được mô tả như một dãy vô hạn, nhưng để trả về năm phần tử đầu chỉ cần yêu cầu **một tiền tố hữu hạn**.

### 4.1. “Buộc đánh giá” không đồng nghĩa với “tính tất cả”

Trong hệ thống lười, giá trị phức hợp có thể được đánh giá **từng phần**. Chẳng hạn, nếu cần biết cấu trúc ngoài của danh sách để lấy phần tử đầu tiên, chương trình chưa nhất thiết phải tính toàn bộ phần đuôi.

```haskell
first = head (1 : undefined)
-- first = 1
```

`undefined` là một giá trị không thể được đánh giá thành kết quả bình thường. Tuy nhiên `head` chỉ cần phần tử đầu, nên phần đuôi không bị đánh giá trong ví dụ này.

Phân biệt hai cấp độ:

1. **Đánh giá đủ để nhận ra cấu trúc ngoài** của giá trị (ví dụ danh sách rỗng hay có phần tử).
2. **Đánh giá sâu** các thành phần bên trong nếu người tiêu thụ thực sự cần chúng.

Cách một ngôn ngữ hoặc thư viện “force” giá trị đến đâu phụ thuộc vào chiến lược và thao tác được sử dụng. Không nên mặc định rằng một yêu cầu nhỏ sẽ đánh giá toàn bộ cấu trúc.

### 4.2. Một phép tính có thể mãi không chạy

Nếu biểu thức trì hoãn không bao giờ được dùng, phép tính có thể **không được thực hiện**. Đây là một phần giá trị của tính lười: tránh các phép tính không phục vụ kết quả. Nhưng nó cũng có nghĩa việc đưa một tác dụng phụ vào chỗ trì hoãn khiến tác dụng phụ đó có thể xảy ra muộn hơn dự kiến, hoặc không xảy ra. Vì vậy phong cách hàm khuyến khích phần biến đổi dữ liệu là **thuần khiết**, còn tương tác với thế giới bên ngoài phải được quản lý rõ ràng.

## 5. Generator trong JavaScript: mỗi `next()` yêu cầu thêm công việc

JavaScript không có lazy evaluation mặc định cho mọi biểu thức, nhưng **generator** là một cơ chế cung cấp giá trị theo yêu cầu. Gọi một hàm `function*` tạo ra **iterator**; thân generator chưa chạy ngay tại thời điểm tạo iterator.

```ts
function* squaresFromOne(): Generator<number> {
  let n = 1;

  while (true) {
    console.log("Tính bình phương của " + n);
    yield n * n;
    n += 1;
  }
}

const cursor = squaresFromOne();
// Chưa in gì.

const first = cursor.next();
// In "Tính bình phương của 1".
// first = { value: 1, done: false }

const second = cursor.next();
// In "Tính bình phương của 2".
// second = { value: 4, done: false }
```

Mỗi lời gọi `next()` **tiếp tục chạy** generator đến khi có một `yield` tiếp theo hoặc đến khi kết thúc. Generator tạm dừng ở `yield`, giữ vị trí thực thi và trạng thái cục bộ để tiếp tục về sau.

Chú ý:

- **Tạo iterator** bằng `squaresFromOne()` không chạy thân generator.
- **Gọi `next()`** mới yêu cầu tính thêm giá trị.
- **Dùng lại cùng iterator** sẽ tiếp tục từ vị trí hiện tại, chứ không tự tính lại giá trị đầu.
- Generator thường **không memoize tất cả giá trị đã phát**. Nếu muốn đọc lại từ đầu, phải tạo iterator mới, hoặc thiết kế cơ chế lưu dữ liệu riêng.

Việc tạo iterator có thể vẫn đòi hỏi **đánh giá biểu thức đối số** được truyền vào lời gọi tạo generator. Tính lười ở đây liên quan đến **thân generator**, không phải mọi biểu thức bao quanh nó.

## 6. Dòng xử lý lười: chỉ làm phần việc cần cho đầu ra

Lợi ích của laziness rõ hơn khi ghép nhiều phép biến đổi. Xét bài toán: từ các số nguyên dương, chọn số chẵn, bình phương chúng và chỉ lấy **ba kết quả đầu tiên**.

Trước tiên, xây dựng các hàm generator thuần về phép biến đổi dữ liệu:

```ts
function* integersFrom(start: number): Generator<number> {
  let current = start;
  while (true) {
    yield current;
    current += 1;
  }
}

function* filterLazy<T>(
  input: Iterable<T>,
  predicate: (value: T) => boolean
): Generator<T> {
  for (const value of input) {
    if (predicate(value)) {
      yield value;
    }
  }
}

function* mapLazy<A, B>(
  input: Iterable<A>,
  project: (value: A) => B
): Generator<B> {
  for (const value of input) {
    yield project(value);
  }
}

function take<T>(input: Iterable<T>, limit: number): T[] {
  if (!Number.isInteger(limit) || limit < 0) {
    throw new RangeError("limit phải là số nguyên không âm");
  }

  const output: T[] = [];
  if (limit === 0) return output;

  for (const value of input) {
    output.push(value);
    if (output.length === limit) break;
  }

  return output;
}

const evens = filterLazy(integersFrom(1), n => n % 2 === 0);
const squares = mapLazy(evens, n => n * n);
const firstThree = take(squares, 3);

// firstThree = [4, 16, 36]
```

Phần tạo `evens` và `squares` chỉ **lắp ghép các mô tả biến đổi**. Chính `take(squares, 3)` tạo nhu cầu cần giá trị từ pipeline. Để lấy ba số chẵn đầu tiên, pipeline kiểm tra các số `1` đến `6` và chỉ bình phương `2`, `4` và `6`. Nó không cần sinh tiếp các số lớn hơn.

Luồng nhu cầu có thể hình dung:

```text
take(3) đòi một kết quả
    │
    ▼
mapLazy đòi một số chẵn
    │
    ▼
filterLazy đọc dãy nguồn cho tới khi gặp số chẵn
    │
    ▼
mapLazy bình phương số vừa nhận
    │
    ▼
take nhận kết quả, rồi yêu cầu tiếp nếu còn thiếu
```

### 6.1. So sánh với các phương thức mảng thông thường

Mã TypeScript sau nhìn giống một pipeline, nhưng dùng các phương thức mảng **đánh giá ngay**:

```ts
const values = [1, 2, 3, 4, 5, 6];

const eager = values
  .filter(n => n % 2 === 0)
  .map(n => n * n)
  .slice(0, 2);

// eager = [4, 16]
```

`filter` duyệt mảng đầu vào và tạo mảng trung gian; `map` tiếp tục biến đổi các phần tử đã lọc thành mảng mới; `slice` mới chọn hai phần tử đầu. `slice` **không thể quay ngược thời gian** để ngăn các bước `filter` và `map` đã chạy trước đó. Pipeline mảng như trên vẫn phù hợp với dữ liệu vừa phải vì rõ ràng, dễ đọc; cần chọn generator/iterator khi việc tiết kiệm tính toán hoặc xử lý dữ liệu theo dòng thực sự quan trọng.

### 6.2. Dãy vô hạn vẫn cần một điểm dừng

Ví dụ `integersFrom` có thể tiếp tục vô hạn. `take` tạo giới hạn rõ ràng nên đoạn mã hoàn thành. Nếu viết một bộ tiêu thụ cố lấy **toàn bộ** iterator vô hạn vào mảng, chương trình có thể không kết thúc và tiêu tốn tài nguyên. **Lazy không có nghĩa là không tốn chi phí; nó chỉ chuyển chi phí tới lúc có nhu cầu.**

## 7. Promise và `async/await`: bất đồng bộ không đồng nghĩa với lười

Một ngộ nhận phổ biến là: “`Promise` đại diện cho kết quả tương lai, nên công việc chưa bắt đầu”. Trong JavaScript, **executor của `new Promise(...)` được chạy ngay** khi tạo Promise:

```ts
const promise = new Promise<number>(resolve => {
  console.log("Executor bắt đầu");
  resolve(7);
});

console.log("Sau khi tạo Promise");

// In:
// Executor bắt đầu
// Sau khi tạo Promise
```

Promise biểu diễn **trạng thái hoàn tất trong tương lai hoặc đã hoàn tất**, chứ bản thân nó không bảo đảm trì hoãn công việc. Các callback đăng ký với `.then(...)` được xếp lịch theo cơ chế microtask; đây lại là vấn đề **lập lịch thời điểm chạy callback**, khác với câu hỏi phép tính gốc có bắt đầu hay chưa.

Tương tự, gọi một `async function` bắt đầu thực thi phần thân ngay và chạy đồng bộ cho đến điểm tạm dừng đầu tiên:

```ts
async function loadNumber(): Promise<number> {
  console.log("Trước await");
  await Promise.resolve();
  console.log("Sau await");
  return 42;
}

const pending = loadNumber();
console.log("Sau lời gọi");

// Thứ tự in:
// Trước await
// Sau lời gọi
// Sau await
```

Nếu một `async function` không có `await`, phần thân có thể chạy hết ngay khi gọi; kết quả vẫn được biểu diễn bằng Promise. Nếu gọi `fetch(url)`, yêu cầu mạng thường được khởi động ngay tại lời gọi; việc `await` Promise trả về không phải là tín hiệu duy nhất “bắt đầu gửi”.

Muốn **trì hoãn thời điểm khởi động** một thao tác bất đồng bộ, hãy trì hoãn chính **lời gọi tạo tác vụ**:

```ts
// Tạo một hàm, chưa gọi fetch.
const startRequest = (url: string) => () => fetch(url);

const requestLater = startRequest("/api/report");
// Chưa gửi yêu cầu tại đây.

// Chỉ lúc chủ động gọi:
// const responsePromise = requestLater();
```

Nên hỏi hai câu riêng: **“Tác vụ bắt đầu khi nào?”** và **“Kết quả trở nên sẵn sàng khi nào?”**. Với pipeline xử lý dòng bất đồng bộ, còn phải xét nguồn dữ liệu có tự đẩy giá trị (*push*) hay chỉ được lấy khi consumer gọi `next()` (*pull*), vì hành vi cụ thể phụ thuộc thư viện và nguồn I/O.

## 8. Tính lười làm thay đổi thời điểm lỗi và tác dụng phụ

Với tính toán eager, lỗi có thể xuất hiện ngay lúc tạo giá trị. Khi trì hoãn, cùng một lỗi có thể **chỉ xuất hiện khi kết quả được yêu cầu**.

```ts
function parsePositive(text: string): number {
  const value = Number(text);

  if (!Number.isFinite(value) || value <= 0) {
    throw new Error("Giá trị phải là số dương hữu hạn");
  }

  return value;
}

const deferred = () => parsePositive("invalid");
// Không ném lỗi khi tạo deferred.

// deferred(); // Ném lỗi tại lời gọi này.
```

Điều đó có hai mặt. Nếu nhánh không cần dữ liệu lỗi, chương trình tránh được một phép tính không cần thiết. Nhưng nếu cấu hình sai bị giấu trong thunk, lỗi có thể xuất hiện xa thời điểm khởi tạo, khiến việc định vị nguyên nhân khó hơn.

Với tác dụng phụ, thời gian và số lần thực thi cũng quan trọng:

```ts
let attempts = 0;

const action = () => {
  attempts += 1;
  return attempts;
};

const deferredA = action;             // Chưa tăng attempts.
const one = deferredA();              // attempts === 1
const two = deferredA();              // attempts === 2

const deferredOnce = memoizeThunk(action);
const three = deferredOnce();         // attempts === 3
const stillThree = deferredOnce();    // attempts vẫn là 3
```

Đây là lý do tránh đặt các thao tác như thanh toán, ghi log nghiệp vụ hay lưu dữ liệu vào một pipeline lazy mà không nêu rõ **ai tiêu thụ**, **khi nào tiêu thụ**, **có thể tiêu thụ nhiều lần hay không**, và **điều gì xảy ra nếu dừng giữa chừng**. Phong cách lập trình hàm giúp suy luận dễ hơn khi phần lớn phép biến đổi là **pure function** trên dữ liệu bất biến và tác dụng phụ được quản lý ở ranh giới rõ ràng.

## 9. Khi nào nên chọn eager, lazy hoặc memoized lazy?

Không có một chiến lược tốt nhất cho mọi trường hợp.

| Tình huống | Lựa chọn thường hợp lý | Lý do |
|---|---|---|
| Tính một phép cộng, kiểm tra nhỏ hoặc biến đổi rẻ | **Eager** | Dễ đọc và dễ xác định thời điểm lỗi |
| Xử lý nguồn lớn, chỉ lấy vài phần tử đầu | **Lazy iterator/generator** | Tránh xử lý toàn bộ dữ liệu không cần thiết |
| Mô tả pipeline và chỉ chạy khi có consumer | **Lazy** | Tách xây dựng phép tính khỏi yêu cầu kết quả |
| Phép tính thuần khiết đắt, cùng kết quả được dùng nhiều lần | **Lazy + memoization** | Tránh tính lại nếu giá trị được yêu cầu |
| Công việc có tác dụng phụ phải xảy ra đúng một lần | **Quản lý vòng đời tác vụ tường minh** | Cache đơn thuần không thay thế bảo đảm nghiệp vụ |
| Nguồn dữ liệu cần đóng tệp hoặc giải phóng kết nối | **Có quy tắc đóng/hủy rõ ràng** | Tiêu thụ một phần có thể khiến tài nguyên còn mở |

### 9.1. Những chi phí ít thấy

**Bộ nhớ giữ lại:** Một thunk có thể giữ tham chiếu tới một đối tượng lớn qua closure ngay cả khi chưa được gọi. Một cache có thể giữ kết quả lớn sau khi tính xong. Laziness chỉ tiết kiệm bộ nhớ nếu cách lưu và vòng đời dữ liệu phù hợp.

**Phí điều phối:** Tạo nhiều thunk, iterator và bước `next()` có thể tốn thêm chi phí so với vòng lặp trực tiếp. Đối với tập dữ liệu nhỏ và phép tính rẻ, eager thường đơn giản hơn.

**Thứ tự:** Với dữ liệu có thứ tự, phép biến đổi lazy có thể bảo toàn thứ tự phần tử, nhưng **thời điểm** chạy callback bị dời đến khi tiêu thụ. Nếu callback có tác dụng phụ, đổi từ eager sang lazy có thể đổi thứ tự hành vi quan sát được.

**Đánh giá lặp:** Trì hoãn mà không memoize có thể khiến phép tính đắt bị lặp lại. Ngược lại, memoize không giới hạn có thể làm bộ nhớ tăng. Chỉ cache khi có lợi ích và vòng đời phù hợp.

**Ngừng sớm và hủy:** Một consumer chỉ lấy vài phần tử có thể bỏ qua công việc phía sau. Với dữ liệu từ mạng, tệp hoặc cơ sở dữ liệu, cần thiết kế cơ chế hủy/đóng nguồn nếu còn tài nguyên đang hoạt động.

## 10. Bài tập dự đoán thời điểm chạy

Hãy tự viết thứ tự dòng được in trước khi xem đáp án.

### Bài 1: Hàm được gọi hay chỉ được tạo?

```ts
function show(label: string): number {
  console.log(label);
  return 10;
}

const first = show("A");
const second = () => show("B");
const chosen = false ? second() : first;
console.log("C", chosen);
```

**Câu hỏi:** Có in `B` không? Những dòng nào xuất hiện, theo thứ tự nào?

### Bài 2: Hai lần yêu cầu có phải hai lần tính?

```ts
let calls = 0;
const compute = () => {
  calls += 1;
  return 5;
};

const plain = () => compute();
const cached = memoizeThunk(compute);

plain();
plain();
cached();
cached();

console.log(calls);
```

**Câu hỏi:** `calls` bằng bao nhiêu? Vì sao hai loại thunk có hành vi khác nhau?

### Bài 3: Dòng dữ liệu vô hạn

Cho pipeline:

```ts
const chosen = take(
  mapLazy(
    filterLazy(integersFrom(1), n => n % 3 === 0),
    n => n + 1
  ),
  2
);
```

**Câu hỏi:** `chosen` bằng gì? Pipeline cần đọc bao nhiêu số nguồn đầu tiên?

<details>
<summary>Đáp án và giải thích</summary>

1. In `A` rồi `C 10`. `show("A")` được gọi ngay; `second` chỉ là hàm được tạo; nhánh `false ? second() : first` không gọi `second`.
2. `calls === 3`. `plain()` thực thi `compute()` hai lần; `cached()` thực thi lần đầu rồi dùng lại kết quả trong lần gọi thứ hai.
3. `chosen` là `[4, 7]`. Bộ lọc nhận hai bội số đầu của 3 là `3` và `6`, vì thế chỉ cần đọc sáu số nguồn đầu tiên.

</details>

## Ghi nhớ

- **Eager:** phép tính được thực hiện ngay khi ngữ cảnh đánh giá yêu cầu; đối số hàm trong JavaScript thông thường được đánh giá trước khi vào thân hàm.
- **Lazy:** phép tính được trì hoãn tới khi có nhu cầu về kết quả; phần không cần đến có thể không chạy.
- **Call-by-name** có thể đánh giá lại; **call-by-need** ghi nhớ để chia sẻ kết quả đã tính.
- **Thunk** và **generator** cho phép lập trình viên điều khiển thời điểm tính toán trong ngôn ngữ chủ yếu eager.
- **Promise/async** giải quyết việc hoàn tất và lập lịch bất đồng bộ, không tự động bảo đảm công việc ban đầu chưa khởi động.
- Tính lười rất hữu ích với **phép biến đổi thuần khiết**, pipeline lớn và tiêu thụ một phần dữ liệu. Hãy xác định rõ thời điểm lỗi, tác dụng phụ, quản lý tài nguyên và chi phí cache khi áp dụng trong thiết kế phần mềm.
