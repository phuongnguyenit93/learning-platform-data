# Call-by-value, call-by-name và call-by-need

Khi gọi một hàm, ta thường tập trung vào **hàm làm gì** mà ít hỏi **đối số được tính vào lúc nào**. Câu hỏi thứ hai là chủ đề của *chiến lược đánh giá* (*evaluation strategy*). Nó quyết định chương trình có tính biểu thức đối số ngay trước lời gọi, có đợi đến khi tham số được sử dụng hay không, và nếu tham số được sử dụng nhiều lần thì có tính lại biểu thức hay tái sử dụng kết quả đã tính.

Ba chiến lược kinh điển là **call-by-value** (truyền theo giá trị), **call-by-name** (truyền theo tên) và **call-by-need** (truyền theo nhu cầu, thường gắn với *lazy evaluation* có chia sẻ kết quả). Chúng liên quan trực tiếp đến tư duy lập trình hàm (*functional programming*): giúp hiểu phép tính thuần khiết, đệ quy, cách tránh tính toán thừa, cũng như ảnh hưởng của tác dụng phụ (*side effects*) khi thời điểm thực thi thay đổi.

Trong bài này, ví dụ chủ yếu dùng TypeScript/JavaScript để **mô phỏng** các chiến lược. Cần nhớ: JavaScript thông thường đánh giá **đối số lời gọi hàm trước khi vào thân hàm**. Một hàm nhận callback hoặc thunk là kỹ thuật lập trình do ta chủ động tạo ra, không làm cho toàn bộ JavaScript chuyển sang call-by-name hoặc call-by-need.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt lúc đánh giá đối số, số lần đánh giá và khả năng lưu kết quả của ba chiến lược.
2. Vẽ được từng bước đánh giá một biểu thức khi tham số không được dùng, dùng một lần hoặc nhiều lần.
3. Giải thích vì sao call-by-name có thể tính lặp lại, còn call-by-need trì hoãn **và ghi nhớ** kết quả.
4. Viết một *thunk* và một bộ ghi nhớ thunk trong TypeScript, đồng thời nhận ra giới hạn của việc mô phỏng.
5. Phân tích tác động đối với tính thuần khiết, tác dụng phụ, ngoại lệ, khả năng kết thúc, bộ nhớ và hiệu năng.
6. Phân biệt call-by-need với các cơ chế khác như short-circuit, generator, `Promise`, `map` và `reduce`.

## 1. Chiến lược đánh giá quyết định điều gì?

Xét lời gọi giả định:

```text
combine(expensive())
```

`expensive()` là một **biểu thức** có thể phải tính toán lâu, phát sinh lỗi hoặc tạo tác dụng phụ. `combine` có thể dùng giá trị tham số không lần nào, một lần hoặc nhiều lần. Chiến lược đánh giá trả lời:

- `expensive()` được chạy **trước khi** vào `combine` hay chỉ khi `combine` cần nó?
- Nếu `combine` đọc tham số hai lần, `expensive()` chạy **một lần hay hai lần**?
- Nếu tham số không bao giờ được đọc, biểu thức đối số có cần chạy không?

| Chiến lược | Khi nào tính biểu thức đối số? | Nếu tham số được dùng nhiều lần | Nếu không sử dụng tham số |
| --- | --- | --- | --- |
| **Call-by-value (CBV)** | Trước khi thực thi thân hàm | Kết quả đã tính được dùng lại | Biểu thức vẫn được tính trước |
| **Call-by-name (CBN)** | Mỗi lần tham số thực sự được yêu cầu | Có thể **tính lại** biểu thức mỗi lần | Không tính |
| **Call-by-need (CBNeed)** | Lần đầu tham số thực sự được yêu cầu | **Ghi nhớ và chia sẻ** kết quả của lần đầu | Không tính |

Hai từ khóa giúp nhớ:

- **Strict/eager (nghiêm ngặt/chủ động):** đánh giá biểu thức đối số trước khi thân hàm sử dụng nó, như cách gọi hàm thông thường theo CBV.
- **Non-strict/lazy (không nghiêm ngặt/trì hoãn):** không bắt buộc tính một biểu thức nếu kết quả của nó không cần cho đầu ra. CBN và CBNeed đều có thể tránh tính đối số không được dùng; CBNeed có thêm cơ chế chia sẻ.

**Không đồng nhất “lazy” với “nhanh”.** Trì hoãn có thể tránh công việc thừa, nhưng có thể tạo chi phí quản lý và giữ các giá trị trung gian trong bộ nhớ lâu hơn.

## 2. Truy vết cùng một biểu thức dưới ba chiến lược

Giả sử có định nghĩa toán học:

```text
twice(x) = x + x
slow()   = 20 + 1

twice(slow())
```

Biểu thức `slow()` chỉ mang ý nghĩa trả về `21` và không có tác dụng phụ. Vì `twice` sử dụng tham số `x` hai lần, ta quan sát được sự khác nhau ở **số lần tính toán**:

### 2.1. Call-by-value: tính trước, truyền kết quả

```text
twice(slow())
  -> tính slow() = 21              [1 lần]
  -> gán x = 21
  -> x + x
  -> 21 + 21
  -> 42
```

Sau khi `slow()` được tính, thân hàm sử dụng **giá trị** `21`. Không có lý do phải chạy lại biểu thức ban đầu khi đọc `x`.

### 2.2. Call-by-name: thay biểu thức theo nhu cầu

```text
twice(slow())
  -> x + x
  -> slow() + slow()
  -> 21 + slow()                   [lần tính 1]
  -> 21 + 21                       [lần tính 2]
  -> 42
```

Ta có thể hình dung tham số `x` là một biểu thức đang chờ tính. Mỗi lần vị trí của `x` cần giá trị, biểu thức tương ứng được tính. Trong ngữ nghĩa hình thức, call-by-name không chỉ là thao tác thay chuỗi văn bản; phép thay thế phải tránh hiện tượng **bắt nhầm biến** (*variable capture*). Cách hình dung trên chỉ phục vụ việc hiểu luồng đánh giá.

### 2.3. Call-by-need: tính muộn một lần, sau đó chia sẻ

```text
twice(slow())
  -> tạo một thunk chung cho x, chưa chạy slow()
  -> cần x lần đầu: tính slow() = 21 [1 lần]
  -> lưu kết quả 21 vào thunk
  -> cần x lần hai: lấy 21 từ cache
  -> 21 + 21
  -> 42
```

**Thunks** là những phép tính được đóng gói để có thể thực thi sau. Call-by-need sử dụng một thunk **được chia sẻ** giữa các lần tham chiếu và cập nhật trạng thái của thunk sau khi tính.

Trong ví dụ thuần khiết, cả ba cách đều cho `42` nhưng số lần xử lý có thể khác nhau. Với biểu thức rất đắt, call-by-name có thể gây tính toán lặp lại; call-by-need tránh được điều đó bằng ghi nhớ kết quả.

## 3. Hai trường hợp làm khác biệt trở nên rõ ràng

### 3.1. Tham số không bao giờ được sử dụng

Xét hàm:

```text
ignore(x) = "ready"
ignore(expensive())
```

Với **call-by-value**, `expensive()` được tính trước cả khi `ignore` chạy, dù thân hàm không cần `x`. Với **call-by-name** và **call-by-need**, `expensive()` không cần được tính, vì `x` không được yêu cầu.

Hệ quả còn rõ hơn nếu biểu thức đối số **không kết thúc** hoặc **ném lỗi**. Trong một mô hình thuần khiết, `ignore(nonTerminating())` có thể không kết thúc dưới CBV nhưng có thể trả về `"ready"` dưới CBN/CBNeed vì không đụng đến tham số.

Không cần tạo vòng lặp vô hạn để quan sát ý nghĩa này. Ví dụ JavaScript an toàn hơn dùng một hàm ném lỗi:

```ts
function fail(): number {
  throw new Error('Biểu thức đối số đã được đánh giá');
}

function ignoreEager(_x: number): string {
  return 'ready';
}

function ignoreThunk(_getX: () => number): string {
  return 'ready';
}

// ignoreEager(fail()); // Ném lỗi trước khi vào thân ignoreEager.
ignoreThunk(fail);     // 'ready': callback chưa từng được gọi.
```

Trong ví dụ thứ hai, việc truyền **tham chiếu hàm** `fail` không chạy thân `fail`. Đây là cách mô phỏng tính trì hoãn bằng thunk; không có nghĩa JavaScript tự động dùng call-by-name.

### 3.2. Tham số được sử dụng nhiều lần

Xét `twice(x)` bên trên. CBV đánh giá đối số trước và dùng lại giá trị; CBN đánh giá mỗi khi cần; CBNeed đánh giá khi cần lần đầu và dùng lại. Đây là khác biệt chủ chốt giữa **call-by-name** và **call-by-need**.

| Trường hợp | CBV | CBN | CBNeed |
| --- | --- | --- | --- |
| Đối số không được dùng | Vẫn tính | Bỏ qua | Bỏ qua |
| Đối số dùng đúng một lần | Tính trước | Tính lúc cần | Tính lúc cần |
| Đối số dùng hai lần | Thường tính 1 lần | Có thể tính 2 lần | Tính 1 lần |
| Đối số tốn thời gian | Có thể làm việc thừa | Có thể tính lặp | Tiết kiệm tính lặp, có chi phí cache |
| Đối số có tác dụng phụ | Phụ xảy ra trước thân hàm | Có thể xảy ra mỗi lần đọc | Có thể chỉ xảy ra lần đầu đọc |

Các dòng về tác dụng phụ chỉ mô tả điều gì sẽ xảy ra **nếu** cho phép biểu thức gây tác dụng phụ trong mô hình. Khi xây dựng hệ thống, ta không nên tùy ý đổi chiến lược đánh giá cho phần I/O mà không xem lại ý nghĩa nghiệp vụ và thứ tự sự kiện.

## 4. Mô phỏng ba chiến lược bằng TypeScript

JavaScript dùng CBV cho lời gọi hàm thông thường, nhưng ta có thể chủ động truyền **thunk**: một hàm không đối số có nhiệm vụ cung cấp giá trị khi được gọi.

Đầu tiên, hai hàm tiêu thụ:

```ts
// Nhận giá trị đã được tính.
function twiceValue(value: number): number {
  return value + value;
}

// Nhận phép tính chưa chạy: mỗi lần gọi thunk sẽ yêu cầu một giá trị.
function twiceThunk(read: () => number): number {
  return read() + read();
}
```

`twiceValue` mô phỏng cách nhìn CBV. Nếu truyền `compute()`, JavaScript đánh giá `compute()` trước khi vào `twiceValue`. Còn với `twiceThunk(compute)`, thân `twiceThunk` quyết định lúc nào gọi `compute` và gọi bao nhiêu lần — gần với CBN.

### 4.1. Một helper ghi nhớ thunk

Để mô phỏng **call-by-need**, ta cần giữ lại kết quả lần đầu. Phiên bản sau chủ đích xử lý **thunk đồng bộ**, đồng thời lưu cả kết quả thành công lẫn lỗi đồng bộ và phát hiện việc gọi lại chính thunk khi nó đang tính:

```ts
function memoThunk<T>(compute: () => T): () => T {
  type State =
    | { tag: 'empty' }
    | { tag: 'running' }
    | { tag: 'value'; value: T }
    | { tag: 'error'; error: unknown };

  let state: State = { tag: 'empty' };

  return (): T => {
    switch (state.tag) {
      case 'value':
        return state.value;
      case 'error':
        throw state.error;
      case 'running':
        throw new Error('Thunk bị yêu cầu lại khi đang tính');
      case 'empty':
        break;
    }

    state = { tag: 'running' };

    try {
      const result = compute();
      state = { tag: 'value', value: result };
      return result;
    } catch (error) {
      state = { tag: 'error', error };
      throw error;
    }
  };
}
```

Ý nghĩa của các trạng thái:

- `empty`: phép tính chưa chạy; lần đọc đầu tiên sẽ chạy `compute()`.
- `running`: một lời gọi đang thực thi; gọi lại chính thunk lúc này được xem là lỗi vòng phụ thuộc.
- `value`: kết quả đã có; các lần đọc tiếp theo trả về kết quả được lưu.
- `error`: lần chạy đầu ném lỗi đồng bộ; các lần đọc tiếp theo ném lại **cùng giá trị lỗi**, không tính lại.

Đây là một kỹ thuật mô phỏng **tính toán theo nhu cầu**, không phải bộ thực thi đầy đủ cho một ngôn ngữ lazy. Ví dụ, đối với `Promise`, hàm trên chỉ ghi nhớ đối tượng `Promise` được trả về: thất bại bất đồng bộ sẽ thể hiện qua trạng thái rejected của Promise, không đi vào nhánh `catch` đồng bộ. Bài toán cache, retry và huỷ tác vụ bất đồng bộ cần chính sách riêng.

### 4.2. Đếm lần đánh giá thực tế

```ts
let executions = 0;

const compute = (): number => {
  executions += 1; // Chỉ dùng làm bộ đếm minh họa.
  return 21;
};

executions = 0;
const a = twiceValue(compute());
console.log(a, executions); // 42, 1  (CBV)

executions = 0;
const b = twiceThunk(compute);
console.log(b, executions); // 42, 2  (mô phỏng CBN)

executions = 0;
const shared = memoThunk(compute);
const c = twiceThunk(shared);
console.log(c, executions); // 42, 1  (mô phỏng CBNeed)

const d = twiceThunk(shared);
console.log(d, executions); // 42, 1  (vẫn cùng cache)
```

Tham chiếu `shared` giữ kết quả sau lần ép đánh giá đầu tiên. Nếu tạo **một thunk mới** bằng `memoThunk(compute)`, thunk đó có cache riêng và có thể tính lại từ đầu. Đây là lý do call-by-need cần khái niệm **chia sẻ một ô nhớ cho phép tính**, không đơn giản chỉ là “mỗi lần gọi hàm đều bọc bằng memoize”.

Bộ đếm `executions` cố ý tạo tác dụng phụ để quan sát số lần chạy; bản thân `compute` trong ví dụ vì thế không còn là pure function. Phần tiếp theo giải thích vì sao điều đó quan trọng.

## 5. Tác dụng phụ: thời điểm tính có thể thay đổi kết quả

Trong các phép tính **thuần khiết**, việc tính cùng một biểu thức nhiều lần không thay đổi giá trị hay trạng thái bên ngoài. CBN và CBNeed thường cho cùng kết quả cuối cùng, chỉ khác lượng công việc và bộ nhớ sử dụng.

Với biểu thức có tác dụng phụ, kết quả có thể khác:

```ts
let counter = 0;

const next = (): number => {
  counter += 1;
  return counter;
};

counter = 0;
twiceValue(next());         // 1 + 1 = 2; counter = 1

counter = 0;
twiceThunk(next);           // 1 + 2 = 3; counter = 2

counter = 0;
twiceThunk(memoThunk(next)); // 1 + 1 = 2; counter = 1
```

Không phải chiến lược nào “đúng” hơn ở đây: chúng đang **quy định những thời điểm thực hiện tác dụng phụ khác nhau**. Việc đổi cách đánh giá có thể làm đổi số lần ghi log, đọc đồng hồ, gọi dịch vụ hoặc lấy số ngẫu nhiên. Trong ứng dụng thực tế, cần quyết định rõ hành vi mong muốn và tách I/O khỏi các phép biến đổi thuần khiết.

Ví dụ với dữ liệu có thể thay đổi:

```ts
let rate = 10;

const readRate = () => rate;
const savedRate = memoThunk(readRate);

savedRate(); // 10: lần đọc đầu, cache lưu 10
rate = 20;

readRate();  // 20: đọc trực tiếp giá trị hiện tại
savedRate(); // 10: giá trị đã lưu
```

Đây là hậu quả có thể mong muốn khi ta cần **đóng băng một snapshot**; cũng có thể là lỗi “dữ liệu cũ” nếu chương trình cần đọc thông tin mới nhất. Khi xét memoization hoặc lazy evaluation, luôn hỏi **giá trị có phụ thuộc trạng thái thay đổi hay không** và **cache sống trong phạm vi nào**.

## 6. Khi nào phép tính kết thúc?

Chiến lược đánh giá không chỉ quyết định nhanh/chậm. Nó có thể quyết định **một biểu thức có lấy được kết quả hay không**, khi đối số không bao giờ cần tới.

Xét biểu thức tượng trưng:

```text
forever() = forever()      // Không cho ra giá trị
first(x, y) = x

first(5, forever())
```

- **CBV:** phải tính `forever()` trước khi chạy `first`, nên lời gọi không đi đến kết quả.
- **CBN:** thân `first` chỉ cần `x`, không yêu cầu `y`, nên có thể trả về `5`.
- **CBNeed:** tương tự CBN, thunk của `y` không bị ép đánh giá; trả về `5`.

Điều này liên quan đến khái niệm **strictness** của một hàm đối với tham số. Nói một hàm **strict ở tham số** (trong ngữ nghĩa thuần khiết) nghĩa là nếu đối số ấy không có kết quả, việc tính kết quả hàm cũng không thể hoàn tất. `first` **không strict** ở tham số thứ hai vì kết quả của nó không phụ thuộc tham số đó.

Sự khác biệt về kết thúc rất quan trọng đối với chương trình đệ quy, cấu trúc dữ liệu vô hạn và các nhánh không cần tính. Dù vậy, CBN/CBNeed **không làm cho một phép tính vô hạn tự động kết thúc**; chúng chỉ có thể tránh ép đánh giá những phần không cần thiết.

### Có thể tính vô hạn rồi “lấy vài phần tử đầu”?

Với cấu trúc lazy, chương trình có thể mô tả một dãy vô hạn mà chưa tạo toàn bộ dãy. Sau đó, phép lấy vài phần tử đầu chỉ yêu cầu những nút cần thiết. Chẳng hạn trong Haskell, khái niệm được minh họa bằng:

```haskell
take 5 [1..]  -- [1,2,3,4,5]
```

Haskell thường dùng đánh giá lười có chia sẻ (*call-by-need*) cho các biểu thức phù hợp. Chương trình không cần sinh mọi số tự nhiên trước khi trả về năm phần tử đầu.

Trong JavaScript, generator tạo ra một hiệu ứng **sinh dần theo yêu cầu** tương tự về cách sử dụng, nhưng generator **không tự biến mọi biểu thức thành call-by-need**:

```ts
function* naturals(start = 1): Generator<number, void, unknown> {
  let current = start;
  while (true) {
    yield current;
    current += 1;
  }
}

const iterator = naturals();
iterator.next().value; // 1
iterator.next().value; // 2
iterator.next().value; // 3
```

Generator giữ trạng thái vị trí duyệt và chỉ tiếp tục chạy khi được yêu cầu `next()`. Nó không hứa tự cache kết quả của mọi lần đánh giá một biểu thức bất kỳ như mô hình call-by-need.

## 7. Phân biệt call-by-need với các cơ chế lazy khác trong JavaScript

“Lazy” được dùng cho nhiều kỹ thuật có **cùng mục tiêu tránh làm việc sớm**, nhưng không phải tất cả đều triển khai ba chiến lược truyền tham số.

| Cơ chế | Điều gì được trì hoãn? | Có ghi nhớ kết quả một cách tự động không? |
| --- | --- | --- |
| Đối số hàm JavaScript thông thường | Không: đối số được tính trước lời gọi | Giá trị đã tính được gán cho tham số |
| Thunk `() => expensive()` | Chạy `expensive()` đến khi callback được gọi | Không: gọi callback lần nữa có thể tính lại |
| `memoThunk(() => expensive())` | Chạy đến lần ép đánh giá đầu | Có, trong phạm vi một thunk được tạo ra |
| `&&`, `||`, `??`, toán tử ba ngôi `?:` | Nhánh/toán hạng không cần đến | Không tạo cache tổng quát cho biểu thức |
| Generator `function*` | Tiếp tục thân generator đến lần `next()` | Giữ trạng thái iterator, không đồng nghĩa memoize biểu thức |
| `Array.map`, `Array.filter`, `Array.reduce` | Không: xử lý các phần tử mảng ngay khi gọi | Không tạo phép đánh giá lazy chung |
| `Promise` chuẩn | Executor của `new Promise(...)` chạy ngay khi tạo Promise | Trạng thái hoàn tất của **cùng Promise** được giữ và chia sẻ |

### 7.1. Short-circuit không phải chiến lược của mọi hàm

```ts
const cached = true;

const needsRefresh = !cached && expensiveCheck();
// expensiveCheck không được gọi vì vế trái của && là false.

const label = cached ? 'Đã có' : expensiveLabel();
// expensiveLabel không được gọi.
```

Đó là các toán tử có ngữ nghĩa **đánh giá có điều kiện**. Nhưng ở lời gọi `ordinaryFunction(first(), second())`, JavaScript tính biểu thức đối số trước khi bắt đầu thân `ordinaryFunction`, trừ khi ta **chủ động** truyền một thunk thay cho kết quả.

### 7.2. Promise thường háo hức hơn ta tưởng

```ts
const job = new Promise<number>((resolve) => {
  console.log('executor chạy ngay');
  resolve(42);
});

// Chưa cần await job để executor bắt đầu chạy.
```

Để trì hoãn cả việc tạo Promise, có thể viết một hàm:

```ts
const startJob = (): Promise<number> =>
  new Promise((resolve) => {
    console.log('executor chạy khi startJob() được gọi');
    resolve(42);
  });

// Chưa gọi startJob() nên chưa chạy executor.
```

`Promise` giữ một kết quả hoàn tất hoặc lỗi cho nhiều người sử dụng **cùng một đối tượng Promise**. Tuy nhiên, một Promise đã tạo **không mặc định lazy**, và việc gọi `startJob()` hai lần sẽ tạo hai Promise, khởi động hai tác vụ riêng.

## 8. Call-by-value là chiến lược đánh giá, không phải “sao chép mọi đối tượng”

Một nhầm lẫn thường gặp là suy ra “truyền theo giá trị” phải tạo bản sao sâu của tất cả đối tượng đầu vào. Trong JavaScript, đối số được tính ra **giá trị**, và với đối tượng thì giá trị đó là một **tham chiếu đến đối tượng**. Hàm nhận bản sao của giá trị tham chiếu nên có thể sửa đối tượng được trỏ tới:

```ts
const user = { points: 5 };

function addPoint(data: { points: number }): void {
  data.points += 1;
}

addPoint(user);
console.log(user.points); // 6
```

Đó vẫn là lời gọi hàm đánh giá đối số trước khi chạy thân hàm. Call-by-value **không tự bảo đảm bất biến dữ liệu**, không đồng nghĩa pure function và không phải “sao chép đối tượng”. Nếu cần bảo vệ đầu vào, hãy sử dụng hợp đồng bất biến, kiểu `Readonly` phù hợp, sao chép có chủ đích hoặc cấu trúc dữ liệu bất biến.

Tương tự, call-by-need **không tự bảo đảm hàm thuần khiết**: cache vẫn có thể giữ một tham chiếu đến đối tượng mà phần khác của hệ thống tiếp tục sửa. Lưu một tham chiếu khác hoàn toàn với lưu một snapshot bất biến.

## 9. Đánh đổi về thời gian, bộ nhớ và khả năng gỡ lỗi

Không có chiến lược nào tối ưu trong mọi chương trình.

### Call-by-value

**Ưu điểm:** quy tắc gọi hàm đơn giản; tham số bên trong thân hàm đã có giá trị; thường dễ theo dõi thời điểm xảy ra lỗi hoặc tác dụng phụ. Nếu tham số dùng nhiều lần, biểu thức đối số thông thường chỉ được đánh giá trước một lần.

**Đánh đổi:** có thể thực hiện phép tính không cần thiết khi tham số không được dùng, ví dụ trong những nhánh điều kiện hoặc hàm không strict đối với một đối số. Với cấu trúc không thể dựng hết ngay từ đầu, CBV thuần túy có thể không phù hợp nếu không thêm trì hoãn tường minh.

### Call-by-name

**Ưu điểm:** tránh đánh giá đối số không cần thiết và có thể cải thiện hành vi kết thúc đối với những đối số không được dùng.

**Đánh đổi:** biểu thức được tham chiếu nhiều lần có thể bị tính lặp lại, thậm chí tăng mạnh chi phí khi các bước phụ thuộc lồng nhau. Nếu cho phép tác dụng phụ, mỗi lần đọc có thể quan sát một trạng thái khác.

### Call-by-need

**Ưu điểm:** giữ lợi ích tránh tính toán khi chưa cần như call-by-name, đồng thời **chia sẻ kết quả** khi dùng lại; thích hợp với nhiều cấu trúc dữ liệu lazy và phép biến đổi thuần khiết.

**Đánh đổi:** cần bộ nhớ để giữ thunk và kết quả; giá trị lớn có thể bị giữ sống lâu do tham chiếu cache (*space retention*). Thời điểm thực thi không thể biết chỉ bằng vị trí tạo biểu thức, khiến theo dõi lỗi, log, bộ nhớ và độ trễ khó hơn. Các phụ thuộc vòng có thể dẫn đến tính toán không kết thúc hoặc cần phát hiện “thunk đang tính” (*black hole detection*).

Một số vấn đề khác cần cân nhắc:

- **Memoization có phạm vi:** cache kết quả trong một lần tính khác với cache toàn cục lâu dài. Cache toàn cục cần quy định thời hạn, khóa, dung lượng và điều kiện vô hiệu hóa.
- **Ngoại lệ:** ghi nhớ lỗi hay thử lại mỗi lần là lựa chọn thiết kế. `memoThunk` trong bài ghi nhớ lỗi đồng bộ; một API lazy khác có thể chọn chính sách khác.
- **Bất đồng bộ và đồng thời:** có thể cần chia sẻ cùng Promise đang chạy (*in-flight deduplication*), xử lý hủy tác vụ và retry. Thunk đồng bộ của bài không phải giải pháp đầy đủ cho các trường hợp đó.
- **Hiệu năng thực tế:** trì hoãn tránh công việc thừa nhưng cũng thêm các nhánh kiểm tra, đối tượng closure và vùng nhớ cache. Hãy đo trên workload đại diện thay vì suy ra chiến lược nào “luôn nhanh hơn”.

## 10. Ví dụ thiết kế ứng dụng: trì hoãn một phụ thuộc đắt

Giả sử muốn báo giá một giỏ hàng. Khi tổng tiền trước thuế bằng `0`, nghiệp vụ không cần đọc tỷ lệ thuế từ một dịch vụ cấu hình. Một thiết kế truyền thẳng **kết quả** đọc thuế sẽ khiến lời gọi dịch vụ diễn ra ngay cả khi không cần:

```ts
type Line = Readonly<{ unitCents: number; quantity: number }>;

const subtotal = (lines: readonly Line[]): number =>
  lines.reduce(
    (sum, line) => sum + line.unitCents * line.quantity,
    0,
  );

function totalWithTaxEager(
  lines: readonly Line[],
  taxRate: number,
): number {
  const base = subtotal(lines);
  return base === 0 ? 0 : Math.round(base * (1 + taxRate));
}

// totalWithTaxEager([], readTaxRate());
// readTaxRate() vẫn phải chạy trước khi vào hàm.
```

Ta có thể **truyền phép đọc thuế** như một thunk:

```ts
function totalWithTaxOnDemand(
  lines: readonly Line[],
  getTaxRate: () => number,
): number {
  const base = subtotal(lines);
  if (base === 0) return 0;

  const rate = getTaxRate(); // Chỉ đọc khi thực sự cần.
  return Math.round(base * (1 + rate));
}

// totalWithTaxOnDemand([], readTaxRate);
// readTaxRate chưa bị gọi vì giỏ hàng rỗng.
```

Ở đây có **hai lớp khác nhau**:

1. `subtotal` là phép tính thuần khiết nếu đầu vào là các số đã được xác thực hợp lệ và không bị thay đổi trong khi tính.
2. `getTaxRate` là một phụ thuộc có thể truy cập cấu hình, đồng hồ hoặc dịch vụ bên ngoài. Ta truyền nó tường minh để kiểm soát thời điểm I/O.

Việc sử dụng thunk giúp bỏ qua I/O không cần thiết, nhưng **không biến thao tác I/O thành thuần khiết**. Hệ thống cần xử lý lỗi đọc cấu hình và xác định tỷ lệ thuế phải được cố định tại thời điểm nào trong vòng đời giao dịch.

Nếu một phép tính **thuần khiết và đắt** được cần nhiều lần trong một chuỗi xử lý, ta có thể kết hợp trì hoãn với ghi nhớ:

```ts
const getExpensiveScore = memoThunk(() => {
  // Một thuật toán CPU đắt, không phụ thuộc trạng thái bên ngoài.
  return [3, 1, 4, 1, 5].reduce((sum, n) => sum + n * n, 0);
});

function scoreReport(getScore: () => number): string {
  const high = getScore() >= 50;
  return (high ? 'high: ' : 'low: ') + String(getScore());
}

scoreReport(getExpensiveScore); // 'high: 52'; thuật toán chỉ tính một lần.
```

Ở ví dụ này, `3² + 1² + 4² + 1² + 5² = 52`. Nếu muốn mỗi báo cáo độc lập có cache riêng, hãy tạo thunk bên trong từng lần xây dựng báo cáo thay vì đặt một thunk duy nhất vào vùng trạng thái chia sẻ lâu dài.

## 11. Liên hệ với các khái niệm khác trong lập trình hàm

| Khái niệm | Mối liên hệ với chiến lược đánh giá |
| --- | --- |
| **Pure function** | Cho phép suy luận rằng đánh giá lại cùng biểu thức không làm thay đổi kết quả hay thế giới bên ngoài; thuận lợi cho chia sẻ kết quả |
| **Dữ liệu bất biến** | Hạn chế tình huống cache giữ tham chiếu đến dữ liệu bị sửa sau khi tính |
| **Hàm bậc cao** | Nhận/thao tác với thunk hoặc callback để kiểm soát thời điểm chạy |
| **Hợp thành hàm** | Ghép các phép biến đổi; chiến lược đánh giá ảnh hưởng lúc từng bước được thực thi |
| **Đệ quy** | Trì hoãn có thể tránh ép một nhánh không cần đến; không chữa được mọi trường hợp đệ quy vô hạn |
| **Lazy evaluation** | Call-by-need là một mô hình tiêu biểu: trì hoãn và ghi nhớ; nhưng “lazy” còn xuất hiện trong iterator, generator và API khác |
| **Functor/Monad** | Mô tả cách ánh xạ/ghép phép tính trong một ngữ cảnh; chúng không tự quyết định ngôn ngữ sử dụng CBV, CBN hay CBNeed |

Ví dụ, `Array.map` có thể dùng callback là pure function nhưng **eager** trên mảng JavaScript. Ngược lại, một generator có thể **lazy** mà thân generator vẫn sửa biến bên ngoài. Do đó, **tính thuần khiết**, **chiến lược đánh giá** và **cách trình bày API** là những khía cạnh riêng cần xem xét.

## 12. Những nhầm lẫn cần tránh

**“Có lambda là có lazy evaluation.”** Không đúng. `const f = () => expensive()` tạo một thunk, nhưng `f()` vẫn chạy `expensive()` mỗi lần gọi; muốn ghi nhớ kết quả phải có cơ chế riêng.

**“Call-by-name và call-by-need giống nhau.”** Hai cách đều trì hoãn; call-by-need còn chia sẻ kết quả lần đánh giá đầu tiên. Chúng có thể có chi phí và hành vi khác nhau khi phép tính có tác dụng phụ.

**“Call-by-value luôn tính toàn bộ mọi thứ trong chương trình.”** CBV nói về cách đánh giá **đối số của lời gọi hàm**; các cấu trúc điều khiển như `if`, `&&`, `||` có thể có quy tắc riêng để chỉ đánh giá nhánh được chọn.

**“Đã memoize thì dữ liệu luôn mới.”** Cache chia sẻ kết quả cũ; nếu phép tính đọc trạng thái thay đổi thì việc lưu lại kết quả có thể không phù hợp với nhu cầu đọc thông tin mới.

**“Dùng Promise tức là trì hoãn đến await.”** Executor của `new Promise` chạy ngay khi tạo, và một hàm `async` cũng bắt đầu chạy khi được gọi; `await` không phải lệnh kích hoạt tác vụ chưa bắt đầu.

**“Lazy luôn tiết kiệm bộ nhớ.”** Có thể tránh tạo dữ liệu không cần thiết, nhưng các thunk/cấu trúc kết quả được giữ lại quá lâu có thể làm tăng mức dùng bộ nhớ.

## 13. Tự luyện tập

### Bài 1 — truy vết số lần chạy

Cho `f(x) = x * 3 + x` và một biểu thức `g()` thuần khiết trả về `5`. Nếu gọi `f(g())`, hãy cho biết `g()` được tính bao nhiêu lần ở CBV, CBN, CBNeed.

*Đáp án:* lần lượt **1, 2, 1**; kết quả cuối là `20` trong cả ba trường hợp.

### Bài 2 — đối số không cần thiết

Cho `choose(x, y) = x` và `y` là biểu thức không bao giờ kết thúc. Chiến lược nào có thể trả về giá trị `x` mà không chờ `y`?

*Đáp án:* **CBN và CBNeed** có thể trả về khi không có thao tác nào khác buộc phải đánh giá `y`. Với CBV thông thường, phải đánh giá `y` trước khi vào hàm.

### Bài 3 — callback được gọi bao nhiêu lần?

```ts
let calls = 0;
const read = () => {
  calls++;
  return 8;
};

const result = twiceThunk(read);
```

*Đáp án:* `result = 16` và `calls = 2`. Để kết quả vẫn là `16` nhưng `calls = 1`, truyền `memoThunk(read)` vào `twiceThunk`.

### Bài 4 — cache và dữ liệu có thể thay đổi

```ts
let count = 3;
const readCount = memoThunk(() => count * 10);

count = 4;
const first = readCount();
count = 5;
const second = readCount();
```

*Đáp án:* `first = 40` và `second = 40` vì **lần ép đánh giá đầu** xảy ra sau khi `count` đổi thành `4`; lần sau dùng cache, dù `count` đã là `5`.

### Bài 5 — thiết kế API

Giả sử hàm tính báo cáo chỉ cần đọc dữ liệu thống kê từ mạng nếu người dùng yêu cầu phần thống kê chi tiết. Hãy đề xuất cách truyền phụ thuộc để tránh gọi mạng khi không cần.

*Gợi ý:* nhận một hàm `loadDetails: () => Promise<Details>` thay cho một Promise đã được tạo trước; chỉ gọi `loadDetails()` trong nhánh cần dữ liệu. Nếu nhiều phần của báo cáo cùng yêu cầu dữ liệu, cân nhắc chia sẻ cùng Promise **trong phạm vi một lần dựng báo cáo**, có chính sách xử lý lỗi và retry tường minh.

Khi thiết kế hoặc đọc một hàm, hãy đặt ba câu hỏi: **biểu thức đối số được tính khi nào, có thể bị tính bao nhiêu lần, và kết quả có được chia sẻ không?** Ba câu trả lời này phân biệt call-by-value, call-by-name và call-by-need; đồng thời chỉ ra nơi chi phí tính toán và tác dụng phụ có thể xuất hiện.
