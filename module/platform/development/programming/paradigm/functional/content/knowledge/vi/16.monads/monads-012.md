# Phân biệt Monad với bất đồng bộ, tác dụng phụ và một kiểu lớp cụ thể

Trong lập trình hàm, **Monad** thường xuất hiện cạnh các chủ đề **Promise**, **I/O**, **xử lý lỗi**, **giá trị tùy chọn** và **bất đồng bộ**. Vì những ví dụ thực tế này, người học dễ rút ra những kết luận sai: “Monad là cách chạy async”, “Monad là lớp bọc tác dụng phụ” hoặc “Monad là một class đặc biệt”. Những phát biểu ấy chỉ mô tả được một vài ứng dụng, **không phải định nghĩa Monad**.

Ở mức mô hình ngôn ngữ, Monad là **một cấu trúc có phép đưa giá trị vào ngữ cảnh và phép nối tiếp những bước tính toán trả về cùng dạng ngữ cảnh**, tuân thủ các quy luật nhất quán. Ý tưởng này áp dụng được cho những phép tính **hoàn toàn đồng bộ và thuần túy** như Option, Result và List; nó cũng có thể dùng để tổ chức những phép tính **bất đồng bộ hoặc có tác dụng phụ**, khi ta chọn một kiểu ngữ cảnh tương ứng.

Bài này thuộc chương **Monad** của module **FUNCTIONAL_PROGRAMMING**, kết nối các chủ đề hàm thuần túy, dữ liệu bất biến, hàm bậc cao, hợp thành và suy luận về tác dụng phụ. Trọng tâm là **phân biệt bản chất trừu tượng với cách triển khai cụ thể**, giúp bạn chọn công cụ đúng khi thiết kế phần mềm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu Monad bằng **mẫu kiểu M<A>**, hai phép **pure/of** và **flatMap/bind**, cùng ba quy luật Monad.
2. Chứng minh bằng ví dụ rằng **Option**, **Result** và **Array** có thể nối tiếp bằng flatMap **mà không cần bất đồng bộ hay I/O**.
3. Phân biệt Monad với **Promise, async/await, tác dụng phụ và một class hoặc interface cụ thể**.
4. Giải thích khác biệt giữa **giá trị biểu diễn công việc** và **thời điểm công việc thực sự chạy**.
5. Phân biệt nhu cầu **map**, **Applicative/map2** và **flatMap**, đặc biệt khi bước sau phụ thuộc giá trị bước trước.
6. Nhận diện giới hạn về ngoại lệ, bộ nhớ, thứ tự tác dụng phụ và cách kiểm tra luật trong TypeScript.

## 1. Ba hiểu nhầm phổ biến và cách sửa

| Hiểu nhầm | Vì sao dễ nhầm? | Cách hiểu chính xác |
| --- | --- | --- |
| **Monad là bất đồng bộ** | Promise có then, có thể nối tiếp công việc async | Option, Result và Array đều có thể là Monad **đồng bộ** |
| **Monad là tác dụng phụ** | Một số mô hình IO/Task dùng Monad để tổ chức I/O | Monad mô tả **cách hợp thành phép tính có ngữ cảnh**; nó không tự tạo, ngăn hoặc xử lý mọi tác dụng phụ |
| **Monad là một class** | Một số thư viện đặt tên class Maybe, IO, Task hoặc Monad | Monad là **hợp đồng về phép toán và quy luật**, có thể hiện thực bằng hàm thuần, kiểu tổng hoặc class |

Một cách ghi nhớ ngắn:

> **Monad trả lời “làm sao nối tiếp những bước mà mỗi bước cũng mang ngữ cảnh?”**, không tự trả lời “chạy trên thread nào?”, “có gửi HTTP không?” hay “phải kế thừa class nào?”.

Các câu hỏi về **thời điểm đánh giá**, **I/O**, **lập lịch**, **quản lý tài nguyên** và **đồng thời** là những vấn đề khác, dù chúng có thể xuất hiện trong cùng một chương trình sử dụng Monad.

## 2. Cấu trúc tối thiểu: pure và flatMap

Giả sử **M<A>** là một kiểu ngữ cảnh chứa hoặc biểu diễn một kết quả kiểu A:

- **pure / of** nhận A và đưa vào ngữ cảnh M<A>.
- **flatMap / bind** nhận M<A> và một hàm **A → M<B>**, rồi trả M<B>.

~~~text
pure    : A -> M<A>

flatMap : M<A> -> (A -> M<B>) -> M<B>
~~~

Thứ tự tham số có thể khác giữa thư viện, nhưng ý nghĩa cốt lõi giống nhau. Chẳng hạn, trong TypeScript ta có thể viết hàm **flatMapOption(input, next)**, còn một API hướng đối tượng có thể viết **input.flatMap(next)**.

### 2.1. Vì sao cần flatMap thay vì chỉ map?

**Functor.map** nhận hàm A → B:

~~~text
map : M<A> -> (A -> B) -> M<B>
~~~

Nếu bước tiếp theo **cũng có thể thất bại, vắng dữ liệu hoặc tạo nhiều kết quả**, callback sẽ trả **M<B>**, không phải B. Map thông thường giữ kết quả ấy **bên trong** ngữ cảnh ban đầu:

~~~text
map(M<A>, A -> M<B>)     = M<M<B>>
flatMap(M<A>, A -> M<B>) = M<B>
~~~

FlatMap vừa **chạy bước tiếp theo theo quy tắc của ngữ cảnh**, vừa tránh tạo một tầng lồng **M<M<B>>** không cần thiết. Nó không có nghĩa là “làm phẳng mọi kiểu dữ liệu bất kỳ”: kết quả phải tuân theo quy tắc của **chính loại ngữ cảnh M**.

### 2.2. Lý do gọi là “nối tiếp có phụ thuộc”

~~~text
M<A>
  |
  | flatMap(next)
  v
A --next--> M<B>
             |
             v
            M<B>
~~~

Ta thường **chưa biết bước tiếp theo cụ thể** cho đến khi có giá trị A. Chẳng hạn, từ một mã quốc gia hợp lệ, chọn chính sách vận chuyển phù hợp; từ mã người dùng đã tìm thấy, tạo truy vấn lấy đơn hàng của người đó.

Nhưng “nối tiếp” ở đây là **quan hệ phụ thuộc giữa các bước**, không nhất thiết là “chạy bất đồng bộ” hoặc “chạy tuần tự trên một luồng hệ điều hành”. Cách thực thi phụ thuộc kiểu M và hiện thực của flatMap.

### 2.3. Monad là cấu trúc kèm quy luật, không chỉ đúng chữ ký

Một cặp hàm có kiểu đúng **chưa đủ** để trở thành Monad. Chúng còn phải thỏa ba luật:

1. **Đơn vị trái (left identity):** flatMap(pure(a), f) = f(a).
2. **Đơn vị phải (right identity):** flatMap(ma, pure) = ma.
3. **Kết hợp (associativity):** flatMap(flatMap(ma, f), g) = flatMap(ma, a => flatMap(f(a), g)).

Các đẳng thức xét theo **ngữ nghĩa/tương đương quan sát được của ngữ cảnh**, không đòi mọi hiện thực trả về cùng tham chiếu bộ nhớ. Các luật sẽ được phân tích cùng ví dụ thực tế ở mục 8.

## 3. Option: một Monad hoàn toàn đồng bộ

**Option<A>** diễn đạt có một giá trị (**Some**) hoặc không có giá trị (**None**). Không cần Promise, mạng, thread hay I/O để dùng Option.

### 3.1. Hiện thực Option, pure và flatMap

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };

function some<A>(value: A): Option<A> {
  return { tag: "some", value };
}

function pureOption<A>(value: A): Option<A> {
  return some(value);
}

function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>,
): Option<B> {
  return input.tag === "some"
    ? next(input.value)
    : none;
}

function mapOption<A, B>(
  input: Option<A>,
  transform: (value: A) => B,
): Option<B> {
  return flatMapOption(input, value => some(transform(value)));
}
~~~

**None** khiến next không chạy; **Some(a)** chuyển a vào next để lấy Option mới. Mọi phép tính ở đây đều có thể là hàm thuần túy đồng bộ.

### 3.2. Quy trình phụ thuộc dữ liệu, không phụ thuộc async

Giả sử chỉ cho phép số lượng là số nguyên dương, rồi chỉ chấp nhận số lượng không vượt tồn kho:

~~~ts
function parseQuantity(raw: string): Option<number> {
  if (!/^[1-9]\d*$/.test(raw)) return none;

  const quantity = Number(raw);
  return Number.isSafeInteger(quantity)
    ? some(quantity)
    : none;
}

function withinStock(
  quantity: number,
  stock: number,
): Option<number> {
  return quantity <= stock ? some(quantity) : none;
}

const quantity = flatMapOption(
  parseQuantity("3"),
  q => withinStock(q, 5),
); // Some(3)

const tooMany = flatMapOption(
  parseQuantity("8"),
  q => withinStock(q, 5),
); // None

const invalid = flatMapOption(
  parseQuantity("abc"),
  q => withinStock(q, 5),
); // None, không gọi withinStock
~~~

**withinStock** cần **q** đã được parse để quyết định có tạo Some hay None. Đây là phép tính **có phụ thuộc giá trị**, nhưng vẫn hoàn toàn **đồng bộ**.

~~~text
parseQuantity("3")  --> Some(3)
                          |
                          v
                     withinStock(3, 5)
                          |
                          v
                        Some(3)

parseQuantity("abc") --> None --> bỏ qua withinStock
~~~

### 3.3. Điều gì xảy ra nếu dùng map?

~~~ts
const nested = mapOption(
  parseQuantity("3"),
  q => withinStock(q, 5),
);
// Option<Option<number>> = Some(Some(3))

const chained = flatMapOption(
  parseQuantity("3"),
  q => withinStock(q, 5),
);
// Option<number> = Some(3)
~~~

Map phù hợp khi callback trả **number**, **string** hoặc một giá trị thường. FlatMap phù hợp khi callback trả **Option<number>**, vì chính bước tiếp theo cũng có thể làm mất giá trị.

**Kết luận thứ nhất:** đã có một Monad hoạt động mà không có bất kỳ thao tác bất đồng bộ hoặc tác dụng phụ nào.

## 4. Result: Monad để nối tiếp những bước có thể thất bại

**Result<E, A>** biểu diễn phép tính **Ok(A)** hoặc **Err(E)**. Nó giữ **thông tin thất bại**, trong khi Option chỉ cho biết không có kết quả.

~~~ts
type Result<E, A> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

function ok<A>(value: A): Result<never, A> {
  return { tag: "ok", value };
}

function err<E>(error: E): Result<E, never> {
  return { tag: "err", error };
}

function flatMapResult<E, A, B>(
  input: Result<E, A>,
  next: (value: A) => Result<E, B>,
): Result<E, B> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}

function mapResult<E, A, B>(
  input: Result<E, A>,
  transform: (value: A) => B,
): Result<E, B> {
  return flatMapResult(input, value => ok(transform(value)));
}
~~~

### 4.1. Nối tiếp xác thực bằng flatMap

~~~ts
function readQuantity(raw: string): Result<string, number> {
  if (!/^[1-9]\d*$/.test(raw)) {
    return err("Số lượng phải là số nguyên dương");
  }

  const quantity = Number(raw);
  return Number.isSafeInteger(quantity)
    ? ok(quantity)
    : err("Số lượng vượt miền số nguyên an toàn");
}

function checkStock(
  quantity: number,
  stock: number,
): Result<string, number> {
  return quantity <= stock
    ? ok(quantity)
    : err("Không đủ tồn kho");
}

const validOrder = flatMapResult(
  readQuantity("3"),
  q => checkStock(q, 5),
); // Ok(3)

const outOfStock = flatMapResult(
  readQuantity("8"),
  q => checkStock(q, 5),
); // Err("Không đủ tồn kho")

const badInput = flatMapResult(
  readQuantity("abc"),
  q => checkStock(q, 5),
); // Err("Số lượng phải là số nguyên dương")
~~~

Khi readQuantity trả Err, checkStock **không được gọi**. Khi readQuantity trả Ok(q), checkStock nhận chính q đó và có thể **trả Err mới**. Ta đang hợp thành các phép tính có thể lỗi, không phải tổ chức bất đồng bộ.

### 4.2. Result không tự bắt mọi ngoại lệ

~~~ts
const result: Result<string, number> = ok(10);

// Nếu callback ném lỗi, flatMapResult ở trên không tự biến nó thành Err:
// flatMapResult(result, () => {
//   throw new Error("Lỗi ngoài dự kiến");
// });
~~~

Result là **giá trị biểu diễn một trong hai nhánh**. Nó không phải cơ chế try/catch toàn năng. Muốn đổi ngoại lệ thành Err, cần một bước xử lý có chủ đích ở ranh giới API. Không nên nuốt cả lỗi lập trình và đổi tất cả thành “lỗi nghiệp vụ”.

Kiểu E ở ví dụ được giữ cố định để code dễ theo dõi. Khi nhiều bước trả về các kiểu lỗi khác nhau, có thể xây dựng một kiểu lỗi hợp nhất hoặc dùng thư viện cung cấp phép kết hợp kiểu lỗi; bản chất Monad không yêu cầu E phải là string.

**Kết luận thứ hai:** quản lý lỗi có thể dùng Monad, nhưng Monad **không đồng nghĩa** với “mọi lỗi đều được bắt” hoặc “mọi lỗi đều được gộp”.

## 5. Array: Monad có ngữ nghĩa nhiều khả năng, không phải I/O

Mảng không chỉ hỗ trợ map; JavaScript còn có **Array.prototype.flatMap**:

~~~ts
const choices = [1, 2];

const nested = choices.map(n => [n, n * 10]);
// [[1, 10], [2, 20]]

const flattened = choices.flatMap(n => [n, n * 10]);
// [1, 10, 2, 20]
~~~

Với Array, flatMap áp dụng hàm **A → Array<B>** lên từng phần tử và nối các danh sách kết quả theo thứ tự. Nếu một nhánh trả mảng rỗng, nhánh đó không đóng góp kết quả.

~~~ts
type Color = "Đỏ" | "Xanh";
type Size = "S" | "M";

const colors: readonly Color[] = ["Đỏ", "Xanh"];
const sizes: readonly Size[] = ["S", "M"];

const variants = colors.flatMap(color =>
  sizes.map(size => ({ color, size })),
);

console.log(variants);
// [
//   { color: "Đỏ", size: "S" },
//   { color: "Đỏ", size: "M" },
//   { color: "Xanh", size: "S" },
//   { color: "Xanh", size: "M" }
// ]
~~~

Đây là mô hình nhiều khả năng (*nondeterministic choice*) theo nghĩa đại số: một đầu vào có thể dẫn đến nhiều kết quả. Không có network, thời gian chờ hay ghi trạng thái bắt buộc nào trong định nghĩa.

**Pure của List/Array** thường là hàm tạo một danh sách chỉ chứa giá trị: **x → [x]**. Với Array.flatMap và pure này, các luật Monad đúng trên **danh sách hữu hạn có ngữ nghĩa tuần tự**, khi callback thuần túy và ta xét kết quả theo giá trị.

Điều cần chú ý: nếu M và N có nhiều phần tử, việc tạo mọi cặp có thể sinh **M × N** kết quả, tốn CPU và bộ nhớ. Một phép toán là Monad hợp lệ không tự bảo đảm hiện thực có chi phí chấp nhận được.

**Kết luận thứ ba:** Monad cũng có thể mô hình hóa **nhiều kết quả**, hoàn toàn không liên quan đến bất đồng bộ hay xử lý lỗi.

## 6. Promise và async/await: một ứng dụng quen thuộc, không phải định nghĩa

Trong JavaScript, Promise có một thao tác gần với ý tưởng flatMap: **then** nhận callback có thể trả về một giá trị thường hoặc một Promise/thenable, rồi trả về một Promise đã được “làm phẳng” theo quy tắc Promise resolution.

~~~ts
const value = Promise.resolve(3);

const transformed = value.then(n => n * 2);
// Promise<number>, khi hoàn tất cho giá trị 6.

const dependent = value.then(n => Promise.resolve(n + 5));
// Vẫn là Promise<number>, không phải Promise<Promise<number>>.
~~~

Mã sau cũng diễn đạt việc lấy kết quả bước đầu rồi dùng nó tạo bước sau:

~~~ts
async function calculate(): Promise<string> {
  const quantity = await Promise.resolve(3);
  const price = await Promise.resolve(quantity * 80);
  return "Tổng: " + price;
}
~~~

Về trực giác, **then** và **await** giúp nối tiếp phép tính phụ thuộc. Nhưng cần phân biệt cẩn thận các chi tiết của Promise thực tế với một Monad thuần toán học.

### 6.1. Promise không phải lúc nào cũng lazy

~~~ts
function startRequest(): Promise<Response> {
  return fetch("/api/items");
}

const started = startRequest();
// fetch đã được gọi ngay ở dòng trên.

const later = () => startRequest();
// Chưa gọi fetch cho đến khi later() được thực thi.
~~~

Việc một Promise **chưa hoàn tất** không có nghĩa công việc **chưa bắt đầu**. Constructor Promise chạy executor đồng bộ; lời gọi fetch thường khởi động yêu cầu ngay; thân hàm async cũng bắt đầu khi hàm được gọi. Bởi vậy, **Promise ≠ phép tính lười**.

### 6.2. Async là vấn đề lịch thực thi, không phải luật Monad

~~~text
Promise:
  nói về trạng thái chờ/hoàn thành/thất bại của một kết quả.

Monad:
  nói về cấu trúc pure + flatMap và các luật hợp thành.

Hàm async/await:
  cung cấp cú pháp để chờ và nối tiếp tác vụ bất đồng bộ.
~~~

Một chương trình có thể sử dụng Monad Option mà không có async; có thể sử dụng async/await mà không bao giờ nhắc đến Monad; hoặc sử dụng một abstraction kiểu Task có các thao tác Monad để tổ chức luồng công việc bất đồng bộ.

### 6.3. Promise có ngữ nghĩa đặc thù và cần thận trọng với “luật”

**Promise.resolve** và **then** gợi trực giác về pure và flatMap, nhưng Promise JavaScript còn có những đặc tính riêng: **thenable assimilation**, lên lịch callback qua microtask, trạng thái rejection, tự chuyển ngoại lệ trong callback thành rejection và **không tự hủy công việc** khi Promise tổng thất bại.

Do đó, không nên lấy **so sánh bằng tham chiếu** hoặc **thứ tự log/thời điểm chạy** làm thước đo trực tiếp cho một đẳng thức Monad trên Promise. Nếu phát biểu luật, phải xác định rõ **quan hệ tương đương quan sát được** và phạm vi callback/hành vi đang xét. Những ví dụ Promise là công cụ trực giác hữu ích, **không phải bằng chứng rằng bất kỳ code Promise nào cũng tự động thỏa mọi luật**.

## 7. Monad không phải tác dụng phụ: phân biệt giá trị và hành động

Một **tác dụng phụ** là thay đổi hoặc tương tác có thể quan sát ngoài giá trị trả về, chẳng hạn ghi tệp, gửi HTTP, cập nhật biến dùng chung, ghi log hoặc đọc đồng hồ. **Monad không đồng nghĩa với bất kỳ hành vi nào trong số này**.

### 7.1. Một Monad thuần có thể không có tác dụng phụ

~~~ts
const safe = flatMapOption(
  some(4),
  n => some(n * n),
);
// Some(16), không sửa gì bên ngoài.
~~~

Không có cơ sở để gọi phép tính trên là I/O hay async. Option chỉ giữ quy tắc có/không có dữ liệu.

### 7.2. Có Monad không có nghĩa callback được đảm bảo thuần túy

~~~ts
const messages: string[] = [];

const unsafe = flatMapOption(
  some(4),
  n => {
    messages.push("Đã xử lý " + n);
    return some(n * n);
  },
);

console.log(messages); // ["Đã xử lý 4"]
~~~

Kết quả kiểu Option vẫn xuất hiện, nhưng callback đã có tác dụng phụ. Hệ thống kiểu TypeScript ở đây **không cấm** việc push vào mảng ngoài. Nếu sau đó đổi thứ tự hoặc cách nhóm các phép tính dựa trên luật đại số mà bỏ qua tác dụng phụ, ta có thể làm thay đổi hành vi chương trình.

Monad **không “thanh lọc” một hàm có tác dụng phụ** chỉ bằng cách bọc nó trong Some hoặc Ok. Tính thuần túy và cách diễn đạt tác dụng phụ là các quyết định riêng của thiết kế.

### 7.3. Task/IO biểu diễn hành động như một giá trị

Một cách hữu ích trong phong cách hàm là **mô tả hành động trước, thực thi sau**. Ví dụ, ta có thể dùng kiểu Task đơn giản là hàm không tham số trả Promise:

~~~ts
type Task<A> = () => Promise<A>;

function pureTask<A>(value: A): Task<A> {
  return () => Promise.resolve(value);
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}

const calculateLater = flatMapTask(
  pureTask(3),
  n => pureTask(n * 10),
);

// Tạo calculateLater chưa thực thi thân của các Task.
// const result = await calculateLater(); // Kết quả 30.
~~~

Đây là một mô hình tối giản, không phải một kiểu Task được tích hợp sẵn trong JavaScript. Cơ chế trì hoãn là **hàm () => Promise<A>**; Monad cho ta cách **hợp thành các hàm tạo công việc** mà không phải khởi chạy chúng ngay tại nơi mô tả.

### 7.4. Đưa I/O vào Task

~~~ts
function fetchText(url: string): Task<string> {
  return async () => {
    const response = await fetch(url);
    if (!response.ok) throw new Error("HTTP thất bại");
    return response.text();
  };
}

const source: Task<string> = fetchText("/api/report");

const reportLength: Task<number> = flatMapTask(
  source,
  text => pureTask(text.length),
);

// Tạo source và reportLength chưa gọi fetch.
// const length = await reportLength(); // Gọi mới bắt đầu yêu cầu.
~~~

Task này có thể được **gọi nhiều lần**, dẫn tới **nhiều yêu cầu mạng**. Nó không tự đảm bảo caching, retry, cancellation hay *exactly once*. Những chính sách ấy phải được thiết kế riêng. Thay vì mặc định “Monad quản lý mọi tác dụng phụ”, hãy xác định **ngữ cảnh cụ thể** và **hợp đồng thực thi**.

Trong ngôn ngữ có hệ thống hiệu ứng phong phú, một giá trị IO có thể biểu diễn hành động bằng một cấu trúc dữ liệu riêng hoặc cơ chế runtime đặc biệt. Việc đó **không biến định nghĩa Monad thành “I/O”**; nó chỉ là một cách ứng dụng Monad để tổ chức các phép tính có hiệu ứng.

## 8. Các luật Monad cho phép suy luận điều gì?

Luật Monad không chỉ để ghi nhớ thuật ngữ. Chúng cho phép **tái nhóm và loại bớt các bước pure dư thừa** khi các phép tính đang xét tuân thủ hợp đồng.

### 8.1. Luật đơn vị trái

~~~text
flatMap(pure(a), f) = f(a)
~~~

Nếu đưa a vào ngữ cảnh rồi ngay lập tức truyền vào f, kết quả tương đương với gọi f(a) trực tiếp.

~~~ts
const f = (n: number): Option<number> =>
  n > 0 ? some(n + 1) : none;

const left = flatMapOption(pureOption(3), f);
const right = f(3);
// Cả hai đều Some(4).
~~~

### 8.2. Luật đơn vị phải

~~~text
flatMap(ma, pure) = ma
~~~

Nếu lấy giá trị trong ngữ cảnh rồi đưa trở lại đúng ngữ cảnh mà không biến đổi, ngữ nghĩa ban đầu được giữ nguyên.

~~~ts
const original: Option<number> = some(3);
const roundTrip = flatMapOption(original, pureOption);
// Cả hai đều Some(3) về giá trị.
~~~

Với kiểu đối tượng, **roundTrip === original** không phải tiêu chuẩn chung: hiện thực có thể tạo wrapper mới vẫn tương đương về dữ liệu.

### 8.3. Luật kết hợp

~~~text
flatMap(flatMap(ma, f), g)
  =
flatMap(ma, a => flatMap(f(a), g))
~~~

Luật này cho phép thay đổi **cách nhóm các lần nối tiếp**, không có nghĩa ta được đảo thứ tự f và g.

~~~ts
const g = (n: number): Option<string> =>
  n % 2 === 0 ? some("Số chẵn " + n) : none;

const start: Option<number> = some(3);

const leftGrouped = flatMapOption(
  flatMapOption(start, f),
  g,
);

const rightGrouped = flatMapOption(
  start,
  n => flatMapOption(f(n), g),
);

// Cả hai đều Some("Số chẵn 4").
~~~

Điều kiện then chốt là f và g có **kiểu phù hợp** và các phép toán Monad thỏa luật. Khi callback có tác dụng phụ hay phụ thuộc trạng thái mutable, việc đối chiếu chỉ giá trị trả về **chưa đủ** để kết luận hai chương trình tương đương trong mọi bối cảnh.

### 8.4. Một kiểm thử nhỏ cho Option

~~~ts
function sameOption<A>(
  left: Option<A>,
  right: Option<A>,
  equals: (a: A, b: A) => boolean,
): boolean {
  if (left.tag !== right.tag) return false;
  if (left.tag === "none") return true;
  return equals(left.value, (right as { tag: "some"; value: A }).value);
}

const numberEq = (a: number, b: number): boolean => a === b;

console.assert(
  sameOption(
    flatMapOption(pureOption(3), f),
    f(3),
    numberEq,
  ),
);

console.assert(
  sameOption(
    flatMapOption(some(3), pureOption),
    some(3),
    numberEq,
  ),
);
~~~

Đây chỉ là **kiểm thử trên một vài giá trị mẫu**; không phải chứng minh luật với mọi đầu vào. Cần kiểm tra cả None, Some(0), giá trị biên và các hàm f/g khác nhau. Những thư viện property-based testing có thể tạo nhiều bộ dữ liệu, nhưng chỉ có thể hỗ trợ phát hiện phản ví dụ; kết hợp với suy luận về định nghĩa kiểu và phép toán vẫn là điều quan trọng.

**Monad khác Monoid**: Monad có các luật về **pure/flatMap trên kiểu có ngữ cảnh**, còn Monoid có một phép kết hợp hai giá trị cùng miền với phần tử đơn vị. Cả hai đều có quy luật “kết hợp” trong tên gọi toán học, nhưng **đối tượng được kết hợp và chữ ký phép toán khác nhau**.

## 9. Monad không nhất thiết là một class hay framework

Trong một số ngôn ngữ, Monad được biểu diễn bằng **type class** hoặc giao diện trừu tượng trên kiểu có tham số. Trong thư viện TypeScript, bạn có thể gặp **class Maybe**, **class IO**, hoặc một object chứa các hàm **of**, **map**, **chain**. Nhưng những chi tiết đó là **cách hiện thực API**, không phải bản chất định nghĩa.

### 9.1. Không cần class để có Monad

Toàn bộ Option trong mục 3 được hiện thực bằng:

- Một **discriminated union** của TypeScript.
- Một hàm tạo giá trị **some**.
- Một hàm **flatMapOption**.

Không có từ khóa class, không có inheritance, không có đối tượng đặc biệt bắt buộc. Quan hệ Monad xuất phát từ **kiểu và luật của các phép toán**.

### 9.2. Có class chưa chắc có Monad

~~~ts
class Box<A> {
  constructor(readonly value: A) {}

  map<B>(f: (a: A) => B): Box<B> {
    return new Box(f(this.value));
  }
}
~~~

Box hiện chỉ khai báo **map**, nên mới thể hiện khả năng giống Functor; chỉ riêng sự tồn tại của class Box **chưa cho ta một Monad đầy đủ**. Muốn nhận Box là một Monad, cần có phép đưa giá trị vào Box và phép flatMap phù hợp, cùng việc thỏa các luật.

Ngược lại, chỉ thêm phương thức đặt tên **flatMap** cũng chưa đủ: một hiện thực có thể âm thầm bỏ giá trị, tính lại callback nhiều lần hoặc phá luật đơn vị/kết hợp.

### 9.3. Vì sao khó viết một interface Monad tổng quát trong TypeScript?

Monad trừu tượng hóa **kiểu có tham số M<A>**, thay vì chỉ một kiểu dữ liệu A cụ thể. TypeScript không có cú pháp **higher-kinded types** trực tiếp như một số ngôn ngữ có hệ thống kiểu khác, nên viết một interface hoàn toàn chung cho M<A> không đơn giản.

Điều này dẫn đến nhiều phong cách thư viện:

- API theo **hàm riêng cho từng cấu trúc**, như flatMapOption, flatMapResult.
- API theo **phương thức**, như value.flatMap(f).
- Các mô phỏng **higher-kinded types (HKT)** hoặc hệ thống type class, khi dự án cần viết thuật toán đa hình trên nhiều kiểu ngữ cảnh.

Tất cả có thể diễn đạt cùng ý tưởng. Đừng chọn framework chỉ vì nó có tên “Monad”; hãy xem **quy luật**, **mô hình lỗi**, **thời điểm thực thi** và **chi phí học/duy trì** của API.

## 10. Quan hệ Functor → Applicative → Monad

Ba trừu tượng này có liên hệ, nhưng phục vụ các vấn đề khác nhau:

| Nhu cầu | Chữ ký điển hình | Trừu tượng |
| --- | --- | --- |
| Biến đổi một giá trị có ngữ cảnh | M<A> + (A → B) → M<B> | **Functor** |
| Kết hợp các ngữ cảnh đã biết độc lập | M<A> + M<B> + (A, B → C) → M<C> | **Applicative** |
| Chọn bước trả ngữ cảnh tiếp theo dựa vào A | M<A> + (A → M<B>) → M<B> | **Monad** |

Một Monad hợp lệ có thể suy ra Functor:

~~~ts
function mapViaFlatMap<A, B>(
  option: Option<A>,
  f: (a: A) => B,
): Option<B> {
  return flatMapOption(option, a => pureOption(f(a)));
}
~~~

Về mặt đại số, một Monad cũng có thể xác định các phép toán Applicative **tương thích**. Tuy nhiên, không phải mọi Applicative cho một kiểu dữ liệu đều giống với Applicative suy ra từ Monad của kiểu đó. Ví dụ:

- **Result** dạng nối tiếp thường giữ **lỗi đầu tiên**.
- **Validation** có Applicative tích lũy **nhiều lỗi độc lập**.

Khi bước hai phụ thuộc kết quả thành công của bước một, quy tắc “gộp mọi lỗi từ các kiểm tra độc lập” không tự biến thành flatMap có cùng ngữ nghĩa. Đây là lý do nên chọn **trừu tượng diễn đạt đúng phụ thuộc của công việc**, thay vì luôn dùng Monad cho mọi thứ.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Có dữ liệu trong ngữ cảnh M?"] --> B{"Bước tiếp theo trả kiểu gì?"}
    B -->|"B, giá trị thường"| C["Functor: map"]
    B -->|"M<B>, phụ thuộc vào A"| D["Monad: flatMap"]
    A --> E{"Có thêm M<B> độc lập?"}
    E -->|"Có"| F["Applicative: map2/ap"]
    E -->|"Không"| G["Xem lại yêu cầu dữ liệu"]
~~~

Sơ đồ mang tính định hướng, không phải thuật toán quyết định máy móc. Một kiểu ngữ cảnh có thể hỗ trợ cả ba, và việc chọn phương pháp còn phụ thuộc vào tính dễ đọc, chính sách lỗi, độ trễ và chi phí thực thi.

## 11. Khi nào dùng Monad và khi nào không?

### Trường hợp phù hợp

**Quy trình xác thực có phụ thuộc:** parse một ID, dùng ID đã hợp lệ để truy vấn tiếp, rồi dùng kết quả để kiểm tra một điều kiện mới. Với mỗi bước có thể thất bại, Result.flatMap giúp biểu diễn dòng điều khiển có chủ đích.

**Các bước có thể vắng dữ liệu:** lấy một khóa tùy chọn, tìm giá trị liên quan, rồi tính kết quả chỉ khi các bước trước đều có giá trị. Option.flatMap giúp tránh nhiều tầng Option lồng.

**Sinh nhiều khả năng:** từ một lựa chọn tạo ra danh sách lựa chọn tiếp theo. Array.flatMap có thể diễn đạt việc kết hợp những khả năng phụ thuộc nhau.

**Luồng Task có phụ thuộc:** chỉ khi Task đầu trả giá trị mới biết cần tạo Task nào tiếp theo. Một phép flatMapTask có thể mô tả luồng công việc mà không khởi chạy ngay ở nơi xây dựng.

### Trường hợp không cần phức tạp hóa

**Chỉ biến đổi giá trị:** nếu hàm có kiểu A → B và giữ nguyên ngữ cảnh, map đã đủ.

**Kết hợp dữ liệu độc lập:** nếu có sẵn hai Option hoặc hai phép kiểm tra không phụ thuộc nhau, Applicative/map2 có thể diễn đạt rõ sự độc lập và quy tắc gộp.

**Vòng lặp đơn giản:** một phép tính đồng bộ nhỏ không có ngữ cảnh lỗi/thiếu dữ liệu có thể viết bằng hàm thông thường mà không cần đưa Monad vào thiết kế API.

**Tác dụng phụ bắt buộc:** ghi cơ sở dữ liệu, gửi thông báo hay hoàn tất giao dịch cần chính sách về idempotency, rollback và giám sát. Bọc trong Task không thay thế những chính sách này.

### Đánh đổi thực tế

| Yếu tố | Lợi ích khi dùng mô hình Monad | Rủi ro cần quản lý |
| --- | --- | --- |
| Mã xử lý nhánh | Ít if/else lặp lại với Option/Result | Có thể khó đọc nếu nhóm chưa quen với kiểu ngữ cảnh |
| Hợp thành | Biểu diễn luồng tính toán có phụ thuộc rõ ràng | Chuỗi nhiều tầng kiểu lồng vẫn có thể phức tạp |
| Kiểm thử | Các luật chung giúp kiểm tra phép nối tiếp | Phải định nghĩa quan hệ bằng nhau phù hợp |
| Lỗi | Result giữ nhánh Err qua các bước | Không tự chuyển mọi ngoại lệ thành Err |
| Tác dụng phụ | Task có thể tách mô tả khỏi thực thi | Không tự đảm bảo chạy một lần, hủy, rollback |
| Hiệu năng | Có thể tránh các lớp dữ liệu lồng không cần thiết | FlatMap mảng có thể tạo rất nhiều phần tử; wrapper tạo cấp phát |
| Tái sử dụng | Cùng tư duy áp dụng cho nhiều ngữ cảnh | Trừu tượng HKT/type class có thể tăng chi phí bảo trì |

## 12. Bài tập thực hành

### Bài 1 — Phân loại đúng hay sai

Đánh giá từng khẳng định, giải thích bằng một ví dụ hoặc phản ví dụ:

1. “Có Monad nghĩa là có I/O.”
2. “Dùng Promise chắc chắn là lazy evaluation.”
3. “Option không cần bất đồng bộ vẫn có flatMap.”
4. “Một class tên Monad chắc chắn tuân thủ ba luật Monad.”
5. “Monad có thể giúp nối tiếp các bước mà bước sau phụ thuộc kết quả trước.”

### Bài 2 — Map và flatMap trên Option

Cho parseQuantity("3") và withinStock(3, 5) như mục 3. Dự đoán:

~~~ts
const withMap = mapOption(
  parseQuantity("3"),
  n => withinStock(n, 5),
);

const withFlatMap = flatMapOption(
  parseQuantity("3"),
  n => withinStock(n, 5),
);
~~~

Hai kết quả có kiểu gì? Điều gì xảy ra nếu parseQuantity("abc") trả None?

### Bài 3 — Result và ngoại lệ

Viết một pipeline: phân tích số lượng, kiểm tra tồn kho, rồi tạo nhãn “Đã chọn N sản phẩm”. Giữ kiểu **Result<string, string>**. Nếu bước kiểm tra tồn kho trả Err, bước định dạng có chạy không? Nếu callback cố ý ném ngoại lệ, nó có tự biến thành Err hay không?

### Bài 4 — Monad Array

Dùng Array.flatMap để tạo tất cả cặp giữa **[1, 2]** và **["A", "B", "C"]**. Dự đoán kích thước và thứ tự danh sách kết quả. Khi đầu vào có 10.000 phần tử mỗi bên, cần lưu ý điều gì?

### Bài 5 — Promise và Task

So sánh hai đoạn:

~~~ts
const a = fetch("/api/items");
const b = () => fetch("/api/items");
~~~

Đoạn nào bắt đầu yêu cầu mạng khi dòng được thực thi? Nếu gọi b() hai lần, điều gì có thể xảy ra? Giải thích vì sao việc bọc trong hàm thay đổi **tính lười**, không thay đổi **định nghĩa Monad**.

### Bài 6 — Kiểm tra ba luật

Chọn ma = Some(3), f(n) = Some(n + 1), g(n) = n chẵn ? Some("Even") : None. Hãy tính hai vế của các luật đơn vị trái, đơn vị phải và kết hợp. Thử thêm ma = None và chỉ ra những hàm nào không được gọi.

### Bài 7 — Chọn công cụ đơn giản nhất

Với từng yêu cầu, chọn map, map2/Applicative hoặc flatMap/Monad:

1. Chuyển Some(4) thành Some("4").
2. Kết hợp hai trường nhập liệu độc lập để tạo bản ghi.
3. Dựa vào mã quốc gia đã đọc để chọn Task truy vấn phí vận chuyển.
4. Gộp tất cả lỗi kiểm tra của ba trường độc lập.
5. Từ một số tạo danh sách các lựa chọn tiếp theo.

### Bài 8 — Thiết kế ranh giới tác dụng phụ

Một dịch vụ đọc mã đơn hàng, gọi API lấy đơn hàng, rồi ghi trạng thái mới vào cơ sở dữ liệu. Hãy mô tả phần nào là phép tính thuần túy và phần nào thực hiện I/O; việc sử dụng Task và flatMapTask giúp diễn đạt phụ thuộc ra sao? Nó có tự giải quyết retry, timeout và việc ghi lặp không?

### Gợi ý đáp án

- **Bài 1:** (1) Sai: Option là phản ví dụ; (2) Sai: Promise được tạo có thể khởi chạy công việc ngay; (3) Đúng; (4) Sai: class không chứng minh quy luật; (5) Đúng.
- **Bài 2:** Map tạo **Some(Some(3))** có kiểu Option<Option<number>>; flatMap tạo **Some(3)** kiểu Option<number>. Khi đầu là None, cả hai không gọi withinStock; map trả None và flatMap cũng trả None.
- **Bài 3:** Dùng flatMapResult qua các bước có thể lỗi; sau đó dùng mapResult để định dạng giá trị thành công. Err khiến các callback tiếp theo bị bỏ qua; ngoại lệ không tự thành Err trong hiện thực đã cho.
- **Bài 4:** Tạo 6 cặp theo thứ tự (1, A), (1, B), (1, C), (2, A), (2, B), (2, C). Với hai tập 10.000 phần tử, kết quả có thể đạt **100 triệu cặp**, rất tốn bộ nhớ.
- **Bài 5:** a gọi fetch ngay; b chưa gọi. Hai lần b() có thể tạo hai yêu cầu. Thunk quyết định thời điểm khởi chạy, không phải Monad tự biến Promise thành lazy.
- **Bài 6:** Các luật đều giữ giá trị Option ở hai vế nếu f/g thuần túy. Khi ma = None, flatMap bỏ qua callback; luật đơn vị trái kiểm tra từ một giá trị a cụ thể, không đặt trực tiếp ma vào vị trí a.
- **Bài 7:** (1) map, (2) Applicative/map2, (3) Monad/flatMap, (4) Applicative Validation, (5) flatMap trên Array.
- **Bài 8:** Xác thực đầu vào, tính trạng thái và quyết định chuyển trạng thái có thể là pure functions; HTTP và ghi DB là tác dụng phụ. Task có thể mô tả công việc rồi chỉ thực thi tại ranh giới; retry/timeout/idempotency/giao dịch vẫn cần thiết kế riêng.

## Ghi nhớ

- **Monad không đồng nghĩa với bất đồng bộ, tác dụng phụ hay một class**. Nó là **cấu trúc có pure và flatMap**, tuân theo ba luật đơn vị trái, đơn vị phải và kết hợp.
- **Option, Result, Array** là các ví dụ Monad **đồng bộ**: lần lượt diễn đạt vắng dữ liệu, lỗi và nhiều kết quả. Chúng chứng minh Monad không nhất thiết gắn với I/O.
- **Promise.then** và **async/await** gợi trực giác nối tiếp phép tính phụ thuộc, nhưng Promise có ngữ nghĩa bất đồng bộ cụ thể; Promise đã tạo không tự động là phép tính lười.
- **Task/IO** có thể sử dụng Monad để mô tả và nối tiếp các hành động, nhưng không tự bảo đảm tính thuần túy, việc chạy một lần, an toàn giao dịch, hủy hoặc retry.
- **map** biến đổi trong một ngữ cảnh; **Applicative** kết hợp các ngữ cảnh độc lập; **flatMap** nối tiếp bước trả ngữ cảnh phụ thuộc vào giá trị đã nhận.
- Khi dùng luật đại số để tái cấu trúc chương trình, cần xét thêm **tác dụng phụ, ngoại lệ, đối tượng mutable và quan hệ bằng nhau**; tên phương thức hay cú pháp hướng đối tượng không thay thế được các luật.

Hiểu Monad như **một quy tắc hợp thành phép tính có ngữ cảnh** giúp bạn phân biệt rõ lý thuyết với kỹ thuật triển khai. Nhờ đó, bạn có thể dùng Monad khi thật sự cần nối tiếp các bước phụ thuộc, nhưng vẫn chọn các công cụ đơn giản hơn khi bài toán chỉ cần map, kết hợp dữ liệu độc lập hoặc một hàm thuần túy thông thường.
