# Trì hoãn phép tính bằng hàm không tham số hoặc cấu trúc dữ liệu

Trong chương **Đánh giá và tính lười** của module **FUNCTIONAL_PROGRAMMING**, một câu hỏi quan trọng là: **khi nào một biểu thức thực sự được tính?** Việc mô tả *tính toán gì* và việc quyết định *tính vào lúc nào* là hai quyết định khác nhau. Tách chúng ra giúp chương trình tránh công việc chưa cần thiết, biểu diễn dữ liệu có thể tạo theo yêu cầu và quản lý ranh giới của các tác dụng phụ.

Kỹ thuật đơn giản nhất để trì hoãn phép tính trong ngôn ngữ thường đánh giá nghiêm ngặt như JavaScript/TypeScript là **bọc biểu thức trong hàm không tham số** (thunk). Cách tổng quát hơn là thiết kế **cấu trúc dữ liệu lười**, trong đó phần dữ liệu kế tiếp chỉ được tạo khi có người yêu cầu.

Bài học tập trung vào mô hình ngôn ngữ của Functional Programming: biểu thức thuần túy, hàm bậc cao, bất biến, đệ quy, lazy evaluation và cách suy luận về tác dụng phụ. Các kỹ thuật ở đây cũng là nền tảng để hiểu những giao diện trừu tượng hơn cho phép tính về sau; không cần học Functor hay Monad trước khi nắm được cách trì hoãn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **đánh giá ngay** (*eager/strict evaluation*) và **đánh giá khi cần** (*lazy/deferred evaluation*).
2. Sử dụng hàm không tham số để trì hoãn một biểu thức và biết chính xác lúc nào biểu thức được thực thi.
3. Phân biệt thunk tính lại mỗi lần gọi với thunk có **ghi nhớ kết quả** (*memoization*), kể cả khi kết quả hợp lệ là 0, false hoặc undefined.
4. Xây dựng chuỗi phần tử theo yêu cầu bằng **generator** hoặc **cấu trúc dữ liệu lười**, tránh tạo toàn bộ dữ liệu từ trước.
5. Nhận diện rủi ro liên quan đến phụ thuộc ẩn, tác dụng phụ, ngoại lệ, bộ nhớ, độ trễ và bất đồng bộ.

## 1. Đánh giá ngay và đánh giá trì hoãn

Trong JavaScript/TypeScript, đối số của một lời gọi hàm thông thường được **đánh giá trước khi hàm nhận đối số đó**. Nếu ta viết một phép tính tốn kém làm đối số, phép tính chạy ngay cả khi hàm sau đó không sử dụng kết quả.

~~~ts
function expensiveDetail(): string {
  console.log("Đang tính chi tiết");
  return "Báo cáo phân tích";
}

function renderCard(showDetail: boolean, detail: string): string {
  return showDetail ? detail : "Chỉ hiển thị tóm tắt";
}

renderCard(false, expensiveDetail());
// In: "Đang tính chi tiết"
// Trả về: "Chỉ hiển thị tóm tắt"
~~~

Hàm renderCard bỏ qua nội dung chi tiết, nhưng lời gọi expensiveDetail() đã chạy **trước khi** renderCard bắt đầu. Đây là hệ quả của việc đánh giá đối số ngay, không phải lỗi của toán tử điều kiện.

Để trì hoãn, thay giá trị đã tính bằng **một công thức có thể gọi sau**:

~~~ts
type Thunk<T> = () => T;

function renderCardLazy(
  showDetail: boolean,
  makeDetail: Thunk<string>,
): string {
  return showDetail ? makeDetail() : "Chỉ hiển thị tóm tắt";
}

renderCardLazy(false, () => expensiveDetail());
// Không in gì; chỉ trả về: "Chỉ hiển thị tóm tắt"

renderCardLazy(true, () => expensiveDetail());
// In: "Đang tính chi tiết"; trả về: "Báo cáo phân tích"
~~~

Hàm **() => expensiveDetail()** có thể tạo ngay mà chưa gọi expensiveDetail. Phép tính chỉ chạy khi nơi nhận gọi **makeDetail()**. Ta đã chuyển trách nhiệm quyết định *thời điểm* từ nơi tạo biểu thức sang nơi tiêu thụ biểu thức.

### Hai thời điểm phải phân biệt

| Thời điểm | Điều gì xảy ra? |
| --- | --- |
| Tạo thunk: const later = () => compute() | Tạo đối tượng hàm; thân compute chưa chạy |
| Buộc đánh giá (*force*): later() | Thực thi thân hàm, trả kết quả hoặc phát sinh lỗi/tác dụng phụ |

Trong mã thực tế, tên **delay** thường chỉ thao tác tạo thunk; **force** hoặc **run** thường chỉ thao tác thực thi thunk. Đây là tên gọi theo mô hình, không phải các từ khóa đặc biệt của JavaScript.

### Không phải mọi biểu thức đều được đánh giá ngay

JavaScript vốn có những toán tử **chỉ đánh giá nhánh cần thiết**. Ví dụ:

~~~ts
const value: string | null = "Đã có";

const result = value ?? expensiveDetail();
// expensiveDetail() không chạy vì value khác null/undefined

const canShow = false;
const selected = canShow ? expensiveDetail() : "Ẩn";
// Chỉ nhánh "Ẩn" được đánh giá
~~~

Đó là những trường hợp *short-circuit* đã có sẵn. Thunk hữu ích khi chính ta muốn thiết kế một API có khả năng trì hoãn hoặc truyền phép tính sang nơi khác.

## 2. Hàm không tham số (thunk): trì hoãn một biểu thức

Một **thunk** là một hàm thường không nhận tham số, biểu diễn phép tính có thể thực hiện về sau:

~~~ts
type Thunk<T> = () => T;

const calculateLater: Thunk<number> = () => 6 * 7;

// Chưa tính biểu thức trong thân hàm.
const answer = calculateLater(); // 42
~~~

Kiểu **Thunk<T>** trả lời câu hỏi: “Khi buộc thực thi phép tính này, ta nhận loại giá trị gì?”. Nó cũng biến phép tính thành **giá trị hạng nhất**: có thể đặt trong biến, truyền làm tham số, trả về từ hàm và lưu trong cấu trúc dữ liệu.

### 2.1. Lựa chọn một trong hai phép tính

~~~ts
function choose<T>(
  condition: boolean,
  onTrue: Thunk<T>,
  onFalse: Thunk<T>,
): T {
  return condition ? onTrue() : onFalse();
}

const label = choose(
  true,
  () => "Đủ điều kiện",
  () => expensiveDetail(),
);

console.log(label); // "Đủ điều kiện"; không gọi expensiveDetail
~~~

Ở đây hai lời gọi được **mô tả** trước, còn choose quyết định chỉ thực hiện một trong hai. Nếu truyền kết quả trực tiếp như choose(true, "Đủ điều kiện", expensiveDetail()), TypeScript cũng không chấp nhận vì tham số phải là hàm; về ngữ nghĩa, expensiveDetail sẽ chạy quá sớm.

### 2.2. Trì hoãn không đồng nghĩa với tính một lần

~~~ts
let runs = 0;

const counterThunk: Thunk<number> = () => {
  runs += 1;
  return runs;
};

console.log(counterThunk()); // 1
console.log(counterThunk()); // 2
console.log(runs);           // 2
~~~

Thunk chỉ trì hoãn **thời điểm** tính; mặc định **mỗi lời gọi đều tính lại**. Nếu phép tính có tác dụng phụ, mỗi lần gọi cũng có thể gây tác dụng phụ mới. Nếu biểu thức thuần túy, nhiều lần gọi với cùng dữ kiện ổn định cho cùng giá trị, nhưng vẫn có thể tốn chi phí lặp lại.

### 2.3. Closure có thể giữ phụ thuộc đang thay đổi

~~~ts
let rate = 0.1;
const calculateTax: Thunk<number> = () => 100 * rate;

rate = 0.2;
console.log(calculateTax()); // 20, không phải 10
~~~

Hàm giữ quyền truy cập tới biến rate trong môi trường bao quanh, chứ không tự chụp lại giá trị của rate lúc tạo thunk. Điều này rất quan trọng: trì hoãn có thể làm **khoảng thời gian giữa việc khai báo ý định và thực hiện phép tính dài hơn**, nên phụ thuộc ẩn càng khó nhận ra.

Để cố định giá trị, truyền dữ kiện qua tham số của hàm tạo:

~~~ts
function taxThunk(amount: number, rate: number): Thunk<number> {
  return () => amount * rate;
}

let currentRate = 0.1;
const fixedTax = taxThunk(100, currentRate);

currentRate = 0.2;
console.log(fixedTax()); // 10
~~~

Các tham số number trong ví dụ là giá trị được truyền vào khi tạo thunk. Với đối tượng hoặc mảng, closure vẫn có thể giữ **tham chiếu** đến dữ liệu bị sửa ở nơi khác. Nếu cần tính thuần túy, phải đảm bảo dữ liệu đầu vào được quản lý bất biến hoặc lấy snapshot thích hợp.

## 3. Tính lười và ghi nhớ kết quả là hai quyết định khác nhau

Một phép tính được gọi là **lazy** khi nó chỉ được thực hiện lúc có nhu cầu. **Memoization** là cơ chế giữ kết quả của phép tính để lần yêu cầu sau không phải tính lại.

| Cách đánh giá | Khi nào tính? | Gọi lần thứ hai |
| --- | --- | --- |
| Eager | Ngay ở nơi tạo biểu thức | Đã có giá trị được tính trước |
| Thunk không ghi nhớ | Khi gọi thunk | Tính lại |
| Thunk có ghi nhớ (*call-by-need* trong mô hình đơn giản) | Khi gọi lần đầu | Dùng kết quả đã lưu |

Sự phân biệt này liên quan đến các chiến lược đánh giá trong lý thuyết ngôn ngữ:

- **Call-by-value:** tính đối số trước khi gọi hàm, phổ biến ở JavaScript.
- **Call-by-name:** một biểu thức được trì hoãn và có thể tính lại mỗi lần được sử dụng; thunk thường mô phỏng được phần cốt lõi của hành vi đó.
- **Call-by-need:** trì hoãn và **chia sẻ kết quả sau lần tính đầu**; có thể hình dung là thunk cộng bộ nhớ đệm.

Một thunk thủ công chưa biến toàn bộ ngôn ngữ JavaScript thành ngôn ngữ lazy. Chỉ những vị trí ta chủ động bọc lại mới được trì hoãn.

### 3.1. Tạo thunk ghi nhớ một lần

~~~ts
function memoThunk<T>(produce: Thunk<T>): Thunk<T> {
  let ready = false;
  let stored!: T;

  return () => {
    if (!ready) {
      const computed = produce();
      stored = computed;
      ready = true;
    }
    return stored;
  };
}

let evaluations = 0;

const result = memoThunk(() => {
  evaluations += 1;
  return 21 * 2;
});

console.log(evaluations); // 0
console.log(result());    // 42
console.log(result());    // 42
console.log(evaluations); // 1
~~~

Lần đầu gọi result() sẽ chạy produce, lưu giá trị và chuyển cờ ready sang true. Các lần sau dùng lại stored. **Cờ ready tách riêng** là cần thiết: giá trị hợp lệ có thể là 0, false, chuỗi rỗng hoặc undefined; không thể dùng kiểm tra truthy để quyết định đã tính hay chưa.

Ví dụ này cố ý **chỉ lưu kết quả thành công**. Nếu produce ném ngoại lệ, ready vẫn bằng false; lần gọi tiếp theo sẽ thử lại. Một cơ chế khác có thể ghi nhớ cả ngoại lệ. Tùy bài toán, cả hai đều hợp lý, nhưng phải chọn rõ hợp đồng.

### 3.2. Khi nào memoization có thể gây sai?

Nếu thunk đọc thời gian, tỷ giá thay đổi hoặc trạng thái có thể cập nhật, việc ghi nhớ sẽ tạo ra giá trị **cũ** ở lần gọi tiếp theo:

~~~ts
let exchangeRate = 25_000;

const cachedRate = memoThunk(() => exchangeRate);
console.log(cachedRate()); // 25000

exchangeRate = 26_000;
console.log(cachedRate()); // Vẫn là 25000
~~~

Kết quả không sai so với hợp đồng “lấy một snapshot rồi dùng lại”, nhưng sẽ sai nếu người dùng kỳ vọng “luôn trả tỷ giá mới nhất”. Do đó, cache cần **phạm vi sống, quy tắc vô hiệu hóa** và các điều kiện đảm bảo dữ liệu ổn định.

Một thunk ghi nhớ giá trị lớn cũng có thể giữ đối tượng đó trong bộ nhớ rất lâu. Nếu người tiêu dùng thay đổi đối tượng trả về, những lần đọc sau sẽ thấy thay đổi đó. Ghi nhớ kết quả **không tự đảm bảo tính bất biến**.

## 4. Trì hoãn ở cấp cấu trúc dữ liệu

Thunk trì hoãn một phép tính đơn lẻ. Cấu trúc dữ liệu lười trì hoãn **từng phần của tập dữ liệu**: thay vì chuẩn bị đủ N phần tử, chương trình chỉ tạo phần tử khi được yêu cầu. Cách này đặc biệt có ích cho các chuỗi rất lớn, phân trang hoặc chuỗi có khả năng vô hạn.

### 4.1. Generator trong JavaScript/TypeScript

Generator được khai báo bằng **function\***. Phần thân hàm không chạy ngay khi gọi hàm để tạo generator object; nó chạy dần khi người tiêu thụ yêu cầu phần tử tiếp theo bằng next() hoặc qua phép lặp.

~~~ts
function* numbers(): Generator<number> {
  console.log("Bắt đầu generator");
  yield 10;
  console.log("Tạo phần tử tiếp theo");
  yield 20;
}

const sequence = numbers(); // Chưa in gì

console.log(sequence.next().value);
// In "Bắt đầu generator", sau đó in 10

console.log(sequence.next().value);
// In "Tạo phần tử tiếp theo", sau đó in 20
~~~

**yield** trả ra một giá trị và tạm dừng việc thực thi. Lần next() kế tiếp tiếp tục từ điểm dừng. Cách làm này tách quá trình **sản xuất** khỏi thời điểm **tiêu thụ**.

### 4.2. Chuỗi vô hạn nhưng chỉ lấy phần cần thiết

~~~ts
function* naturals(): Generator<number> {
  let n = 1;
  while (true) {
    yield n++;
  }
}

function* filterLazy<T>(
  source: Iterable<T>,
  predicate: (value: T) => boolean,
): Generator<T> {
  for (const item of source) {
    if (predicate(item)) yield item;
  }
}

function* mapLazy<A, B>(
  source: Iterable<A>,
  transform: (value: A) => B,
): Generator<B> {
  for (const item of source) {
    yield transform(item);
  }
}

function* takeLazy<T>(
  count: number,
  source: Iterable<T>,
): Generator<T> {
  if (count <= 0) return;

  let taken = 0;
  for (const item of source) {
    yield item;
    taken += 1;
    if (taken >= count) return;
  }
}

const firstThreeEvenSquares = [
  ...takeLazy(
    3,
    mapLazy(
      filterLazy(naturals(), n => n % 2 === 0),
      n => n * n,
    ),
  ),
];

console.log(firstThreeEvenSquares); // [4, 16, 36]
~~~

Chuỗi naturals không có điểm kết thúc, nhưng chương trình chỉ cần các số tự nhiên từ **1 đến 6** để tìm ba số chẵn đầu tiên, bình phương và lấy kết quả. Không tạo sẵn một mảng vô hạn, không tính đến hàng triệu phần tử tiếp theo.

Điều kiện thiết yếu là có một **người tiêu thụ hữu hạn** như takeLazy(3). Nếu cố biến toàn bộ naturals thành mảng, chẳng hạn [...naturals()], phép tính không hoàn tất và sẽ tiếp tục tiêu thụ tài nguyên.

Ở đoạn mã trên, mapLazy, filterLazy và takeLazy đều chỉ bắt đầu duyệt khi mảng ở ngoài dùng phép trải để tiêu thụ dữ liệu. Chính các hàm generator vẫn còn là mã được **chạy theo yêu cầu**, nên có thể hợp thành mà không sinh mảng trung gian.

### 4.3. Generator object khác với một nguồn có thể lặp lại

~~~ts
const once = naturals();

console.log(once.next().value); // 1
console.log(once.next().value); // 2

const again = naturals();
console.log(again.next().value); // 1
~~~

**once** giữ vị trí lặp hiện tại và đã tiêu thụ phần tử. Mỗi lời gọi naturals() tạo **một generator object mới** và bắt đầu từ 1. Vì vậy, nếu một API cần chạy cùng pipeline nhiều lần, hãy quản lý cách tạo iterator mới hoặc lưu kết quả khi cần. Không nên mặc định mọi Iterable đều có thể đọc lặp lại từ đầu: một generator object là dạng iterator một lần theo trạng thái của nó.

## 5. Cấu trúc liên kết lười: trì hoãn phần đuôi

Generator chỉ là một cách xây dựng chuỗi lazy. Ta cũng có thể biểu diễn dữ liệu bằng một cấu trúc trong đó **head** đã có, còn **tail** là thunk được gọi để tạo phần tiếp theo.

~~~ts
type Thunk<T> = () => T;

type Stream<T> = Readonly<{
  head: T;
  tail: Thunk<Stream<T>>;
}>;

function from(start: number): Stream<number> {
  return {
    head: start,
    tail: () => from(start + 1),
  };
}

function takeStream<T>(stream: Stream<T>, count: number): T[] {
  const result: T[] = [];
  let current = stream;

  for (let i = 0; i < count; i++) {
    result.push(current.head);
    if (i + 1 < count) current = current.tail();
  }

  return result;
}

const counting = from(1);
console.log(takeStream(counting, 5)); // [1, 2, 3, 4, 5]
~~~

Khi gọi from(1), chỉ node đầu tiên được tạo: head = 1, tail chứa **công thức** tạo node 2. Nếu gọi tail(), ta mới tạo node 2 và một công thức cho node 3. Đối với các thao tác chỉ cần một số phần tử hữu hạn, ta không cần tạo toàn bộ chuỗi vô hạn.

~~~text
Tạo from(1):

[head: 1 | tail: () => from(2)]
                   |
                   +-- chưa tạo node tiếp theo

Sau khi gọi tail():

[head: 1 | tail: thunk] --> [head: 2 | tail: thunk]
                                           |
                                           +-- chưa tạo node 3
~~~

**Chú ý:** ví dụ Stream này có dữ liệu **không có nút kết thúc**. Một danh sách lazy có thể hữu hạn thường phải thêm trường hợp empty/nil vào kiểu dữ liệu và xử lý nó khi duyệt. Ví dụ tập trung vào việc trì hoãn phần đuôi để làm rõ cơ chế.

### 5.1. Tạo lại phần đuôi hay ghi nhớ phần đuôi?

Với phiên bản ở trên, gọi **counting.tail()** hai lần có thể tạo **hai node mới** cùng giá trị head = 2. Chúng không phải một đối tượng chung. Nếu muốn chia sẻ node tiếp theo, bọc thunk phần đuôi bằng memoThunk đã viết ở mục 3:

~~~ts
function fromCached(start: number): Stream<number> {
  const next = memoThunk(() => fromCached(start + 1));

  return {
    head: start,
    tail: next,
  };
}

const stream = fromCached(1);
const secondA = stream.tail();
const secondB = stream.tail();

console.log(secondA === secondB); // true
~~~

Ta có hai tính chất khác nhau:

- **Lazy:** node kế tiếp chưa được tạo khi chỉ tạo node hiện tại.
- **Sharing/memoization:** sau khi tạo, node kế tiếp được chia sẻ giữa các lần truy cập.

Đây là trực giác nền tảng của nhiều cấu trúc dữ liệu lười trong các ngôn ngữ lập trình hàm. Dù vậy, việc ghi nhớ tất cả node cũng có thể **giữ lại bộ nhớ** của những đoạn chuỗi mà ứng dụng không còn cần, nếu còn các tham chiếu đến gốc.

## 6. Hoãn tính toán khác với thực hiện bất đồng bộ

Ba khái niệm dễ bị đánh đồng:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Lazy/deferred | Khi nào bắt đầu tính? | () => calculate() |
| Asynchronous | Khi nào có kết quả hoặc phản hồi? | Promise, await |
| Memoized | Có tính lại ở lần gọi sau? | memoThunk(compute) |

Một phép tính có thể **lazy nhưng đồng bộ**, như () => 2 + 2. Nó cũng có thể **eager nhưng bất đồng bộ**, như một Promise bắt đầu công việc ngay khi được tạo. Hoặc nó có thể **lazy và bất đồng bộ**, nếu thunk chỉ bắt đầu I/O khi được gọi.

### 6.1. Promise thông thường không tự làm công việc trở nên lazy

~~~ts
const promise = new Promise<number>(resolve => {
  console.log("Executor chạy ngay");
  resolve(42);
});

// Log xuất hiện ngay ở thời điểm new Promise, trước cả await.
async function getValue(): Promise<number> {
  return 42;
}

const started = getValue(); // Hàm async đã được gọi
~~~

Executor truyền cho constructor Promise được gọi **đồng bộ khi tạo Promise**. Thân một hàm async cũng bắt đầu chạy khi hàm được gọi và chạy đến lúc gặp điểm tạm dừng phù hợp; không thể dựa vào kiểu Promise để kết luận công việc đang bị trì hoãn.

### 6.2. Dùng thunk trả về Promise để hoãn bắt đầu I/O

~~~ts
type Task<T> = () => Promise<T>;

// Ví dụ minh họa trong môi trường có fetch.
const loadReport: Task<string> = async () => {
  const response = await fetch("/api/report");
  if (!response.ok) {
    throw new Error("Không tải được báo cáo");
  }
  return response.text();
};

// Tạo loadReport chưa gửi yêu cầu HTTP.
// const report = await loadReport(); // Gọi mới bắt đầu gửi yêu cầu
~~~

Kiểu **Task<T>** ở đây chỉ là tên ta tự đặt cho hàm trả Promise; JavaScript không có loại Task tích hợp này. Nhờ biểu diễn công việc dưới dạng một giá trị, ta có thể truyền nó vào bộ lập lịch, điều kiện kiểm tra hoặc hàm xử lý retry.

Nếu gọi loadReport() hai lần, mặc định có thể bắt đầu hai yêu cầu HTTP. Nếu ghi nhớ một **Promise đang chạy** thì các bên gọi có thể chia sẻ một lượt thực thi; tuy nhiên cần chủ động thiết kế cách xử lý lỗi, hủy yêu cầu, thời gian tồn tại của cache và retry. Ghi nhớ Promise thất bại lâu dài có thể khiến các lần thử lại nhận ngay cùng lỗi cũ.

### 6.3. Tác dụng phụ trở nên phụ thuộc vào thời điểm buộc đánh giá

~~~ts
const events: string[] = [];

const delayedAction = () => {
  events.push("Đã thực hiện");
  return events.length;
};

console.log(events.length); // 0
delayedAction();
console.log(events.length); // 1
~~~

Ở đây việc trì hoãn làm thay đổi **lúc nào** tác dụng phụ xảy ra. Nếu không ai gọi thunk, tác dụng phụ không xảy ra. Nếu gọi nhiều lần, tác dụng phụ xảy ra nhiều lần. Do đó, **trì hoãn không biến hàm có tác dụng phụ thành hàm thuần túy**.

Một thiết kế dễ suy luận là để phần tính toán thuần túy giữ dữ liệu và quy tắc kết hợp, còn lớp điều phối quyết định **lúc nào** tải dữ liệu, chạy phép tính hoặc gửi kết quả. Với thao tác có tác dụng lên thế giới bên ngoài, phải định nghĩa rõ có được chạy lại, bỏ qua hay ghi nhớ hay không.

## 7. Những lợi ích và đánh đổi khi áp dụng tính lười

### Lợi ích

**Tránh tính thứ không được dùng.** Một giao diện có thể chỉ dựng phần chi tiết khi được mở. Một pipeline có thể chỉ xử lý các bản ghi đủ để đáp ứng truy vấn.

**Tiêu thụ dữ liệu theo nhu cầu.** Chuỗi lớn có thể được xử lý từng phần tử; generator giúp không phải vật hóa toàn bộ các bước trung gian.

**Hợp thành linh hoạt.** Có thể mô tả một chuỗi map/filter/take hoặc ghép nhiều Task trước khi quyết định thực thi. Tính toán được truyền như dữ liệu thông qua hàm bậc cao.

**Biểu diễn cấu trúc có khả năng vô hạn.** Cấu trúc kiểu Stream có thể mô tả dãy số tự nhiên vì chỉ tạo phần cần thiết, thay vì cố lưu vô hạn phần tử.

### Chi phí và rủi ro

| Vấn đề | Vì sao xảy ra? | Hướng xử lý |
| --- | --- | --- |
| Độ trễ ở lần sử dụng đầu | Công việc nặng được dời sang lúc truy cập | Đo nơi phát sinh độ trễ; chủ động tính trước ở thời điểm phù hợp |
| Tính lặp lại không mong muốn | Thunk thường tính lại mỗi lần gọi | Memoize nếu dữ liệu ổn định và hợp đồng cho phép |
| Kết quả cache cũ | Phụ thuộc ngoài thay đổi nhưng cache còn sống | Giới hạn vòng đời, phiên bản hóa hoặc vô hiệu hóa cache |
| Giữ bộ nhớ lâu | Closure giữ tham chiếu, lazy node ghi nhớ liên kết | Quản lý vòng đời, tránh giữ gốc chuỗi quá lâu |
| Lỗi xuất hiện muộn | Phép tính chưa chạy tại nơi tạo thunk | Buộc đánh giá ở ranh giới rõ ràng, xử lý lỗi tại nơi tiêu thụ |
| Khó xác định thứ tự tác dụng phụ | Các thunk được force theo thứ tự người dùng yêu cầu | Tách tính toán thuần túy khỏi các lệnh I/O |
| Chuỗi không kết thúc | Nguồn có thể vô hạn mà người tiêu thụ yêu cầu hết | Dùng take, giới hạn, điều kiện dừng hoặc hủy |
| Chi phí lớp bọc | Closure, iterator và cache đều tốn cấp phát/điều phối | Đo hiệu năng rồi chọn cách triển khai phù hợp |

### Không phải generator nào cũng giúp giảm bộ nhớ

Ví dụ, nếu đầu vào đã là mảng một triệu phần tử, chuyển nó thành generator không tự loại bỏ bộ nhớ của **mảng nguồn**. Generator chủ yếu giúp **không tạo thêm dữ liệu trung gian hoặc không phải chuẩn bị toàn bộ nguồn mới**. Tương tự, nếu cuối cùng dùng Array.from để lấy hết mọi phần tử, mảng kết quả vẫn có thể lớn.

### Tính lười không bảo đảm an toàn tài nguyên

Một generator giữ trạng thái thực thi; một pipeline lazy đọc tệp hoặc cơ sở dữ liệu có thể giữ **con trỏ, kết nối hoặc bộ nhớ đệm** khi mới tiêu thụ một phần. Với nguồn I/O thực tế, phải có quy ước đóng/hủy tài nguyên khi dừng giữa chừng. Cơ chế cụ thể tùy API; không thể suy từ chữ lazy rằng tài nguyên tự được thu hồi đúng lúc.

### Về tính thuần túy và sự chia sẻ

Một phép tính thuần túy cho phép thay thế biểu thức bằng giá trị của nó mà không đổi hành vi quan sát được (*referential transparency*). Nhờ đó, việc tính muộn, tính sớm hoặc ghi nhớ **thường dễ biện luận hơn** về mặt kết quả, nếu không có giới hạn tài nguyên hoặc khác biệt về thời điểm lỗi làm thay đổi kỳ vọng. Ngược lại, khi thunk đọc đồng hồ, tạo số ngẫu nhiên, ghi log hoặc thay đổi dữ liệu ngoài, thứ tự force trở thành một phần của hành vi chương trình.

## 8. Quy trình lựa chọn cách trì hoãn

Trước khi biến một biểu thức thành thunk hoặc lazy collection, hãy trả lời:

1. **Có thực sự cần hoãn?** Nếu mọi nhánh đều luôn dùng kết quả, tính trực tiếp có thể ngắn và dễ debug hơn.
2. **Hoãn một kết quả hay hoãn từng phần tử?** Một phép tính riêng dùng thunk; chuỗi phần tử lớn dùng generator, iterator hoặc cấu trúc lazy.
3. **Có cần chia sẻ kết quả không?** Nếu có, cân nhắc memoization, xác định khi nào cache hết hiệu lực.
4. **Có tác dụng phụ không?** Nếu có, xác định ai có quyền force, force mấy lần, lỗi và retry xử lý thế nào.
5. **Nguồn có hữu hạn không?** Nếu không, bắt buộc có giới hạn hoặc điều kiện dừng phù hợp khi tiêu thụ.
6. **Dữ liệu có bị sửa sau khi tạo thunk không?** Nếu có, cân nhắc snapshot, bất biến hoặc truyền giá trị tường minh.
7. **Có ràng buộc về độ trễ/bộ nhớ không?** Hãy đo cả thời điểm tạo lẫn thời điểm tiêu thụ thay vì chỉ nhìn độ phức tạp trên giấy.

Trong nhiều trường hợp, cách viết dễ đọc là: mô tả phép tính bằng **pure function**, bọc bằng thunk khi cần trì hoãn, đặt thời điểm thực thi ở ranh giới rõ ràng và chỉ thêm cache khi có lý do về chi phí hoặc chia sẻ.

## 9. Bài tập tự kiểm tra

### Bài 1 — Dự đoán thứ tự thực thi

~~~ts
function printAndReturn(label: string): number {
  console.log(label);
  return 5;
}

function useFirst(a: number, b: number): number {
  return a;
}

const value = useFirst(
  printAndReturn("A"),
  printAndReturn("B"),
);
~~~

Hai chuỗi A và B có được in không, theo thứ tự nào? Hãy viết lại API useFirst để phép tính thứ hai không chạy khi không cần.

### Bài 2 — Thunk và memoThunk

~~~ts
let x = 0;
const read = () => ++x;
const remembered = memoThunk(read);

const a = remembered();
const b = remembered();
const c = read();
~~~

Dự đoán a, b, c và x sau ba lời gọi. Giải thích vì sao nhớ kết quả khác với việc chỉ trì hoãn.

### Bài 3 — Closure và trạng thái thay đổi

Viết thunk tính tổng tiền từ một giỏ hàng có thể sửa. Chứng minh kết quả có thể khác nếu giỏ thay đổi **sau khi tạo thunk nhưng trước khi gọi**. Sau đó sửa thiết kế bằng cách lấy snapshot dữ liệu hoặc dùng dữ liệu bất biến; giải thích vì sao việc bọc trong () => không tự đảm bảo tính thuần túy.

### Bài 4 — Lazy pipeline

Tạo một generator sinh các số nguyên dương từ 1, một generator chỉ nhận số chia hết cho 3 và một generator bình phương số. Chỉ lấy bốn phần tử đầu tiên. Hãy chỉ ra các số nguồn phải được sinh ra để có kết quả.

### Bài 5 — Thiết kế tải báo cáo

Giao diện có ba tab, chỉ một tab đang mở. Tab báo cáo cần gọi API và chuyển đổi một tập bản ghi lớn. Bạn sẽ trì hoãn bước nào bằng Task, bước nào bằng generator? Có cần memoize dữ liệu tải hay không? Mô tả cách xử lý khi người dùng mở tab hai lần, khi API lỗi và khi người dùng đóng tab sớm.

### Gợi ý đối chiếu

- **Bài 1:** JavaScript đánh giá cả hai đối số trước khi gọi useFirst, nên in A rồi B. Đổi tham số thành các Thunk<number> và chỉ gọi thunk thứ nhất.
- **Bài 2:** Lần remembered đầu trả 1 và ghi nhớ; lần hai vẫn 1; read trực tiếp tăng thành 2. Vì thế a = 1, b = 1, c = 2, x = 2.
- **Bài 3:** Thunk giữ tham chiếu đến giỏ, nên đọc giá trị tại lúc gọi. Dùng bản snapshot không bị sửa hoặc thiết kế đầu vào bất biến để xác định kết quả.
- **Bài 4:** Bốn số chia hết cho 3 đầu tiên là 3, 6, 9, 12; bình phương thành [9, 36, 81, 144]. Nguồn cần sinh số từ 1 đến 12 nếu bộ lọc tiêu thụ tuần tự.
- **Bài 5:** Task phù hợp để hoãn bắt đầu I/O; generator phù hợp khi xử lý bản ghi từng phần. Chọn quy tắc cache/retry/hủy rõ ràng theo yêu cầu sản phẩm và vòng đời dữ liệu.

## Ghi nhớ

- **Thunk** biến một phép tính thành hàm không tham số; tạo thunk chưa chạy biểu thức, gọi thunk mới thực hiện nó.
- **Lazy** là *khi nào tính*; **memoization** là *có giữ kết quả để khỏi tính lại không*. Thunk không memoize có thể chạy nhiều lần.
- **Generator** và **cấu trúc có tail là thunk** giúp tạo từng phần dữ liệu theo nhu cầu; nguồn vô hạn vẫn cần người tiêu thụ có giới hạn hoặc điều kiện dừng.
- **Bất đồng bộ không đồng nghĩa với trì hoãn**: Promise có thể bắt đầu công việc ngay khi tạo; thunk trả Promise mới quyết định lúc bắt đầu.
- Tính lười giúp tránh công việc thừa nhưng đòi hỏi suy luận kỹ hơn về **phụ thuộc ẩn, thứ tự tác dụng phụ, lỗi muộn, vòng đời cache và chi phí bộ nhớ**.

Hiểu rõ chỗ tạo biểu thức, chỗ **force** biểu thức và chỗ lưu kết quả là bước quan trọng để áp dụng lazy evaluation có chủ đích trong thiết kế phần mềm theo phong cách lập trình hàm.
