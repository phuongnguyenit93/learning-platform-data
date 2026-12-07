# Độc lập về dữ liệu và lý do Applicative không tự bảo đảm chạy song song

Trong lập trình hàm (*functional programming*), **Applicative** giúp kết hợp nhiều phép tính có cấu trúc đã biết trước. Ta có thể mô tả việc tạo một kết quả từ một số đầu vào đang nằm trong các ngữ cảnh như `Option`, `Validation`, `IO` hoặc tác vụ bất đồng bộ mà **không cần quyết định bước tiếp theo dựa trên giá trị trả về của bước trước**.

Điều này thường được diễn đạt ngắn gọn là “các phép tính Applicative độc lập”. Nhưng phát biểu ấy dễ bị hiểu sai thành: **cứ dùng Applicative là các phép tính chạy song song**. Hai khái niệm rất khác nhau:

- **Độc lập về lựa chọn phép tính:** chương trình có thể xác định trước những phép tính nào cần thực hiện, không cần đọc kết quả của một phép tính rồi mới chọn phép tính khác.
- **Chạy đồng thời hoặc song song:** bộ thực thi, thư viện và môi trường quyết định khi nào khởi động các phép tính, có cho chúng chồng lấp thời gian hay thực sự chạy trên nhiều lõi hay không.

Applicative chủ yếu nói về **cấu trúc và quy tắc kết hợp phép tính**. Nó **không tự đưa ra cam kết lịch biểu, cấp phát luồng, thứ tự I/O hay khả năng chạy song song của phần cứng**. Phân biệt điều này rất quan trọng khi thiết kế luồng xác thực dữ liệu, đọc nhiều dịch vụ, tổng hợp kết quả và xử lý tác dụng phụ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn đạt sự khác nhau giữa tính độc lập về **luồng dữ liệu**, **tác dụng phụ** và **lịch thực thi**.
2. Giải thích các phép `pure`, `map`, `ap` và `liftA2`, đồng thời nhận ra cấu trúc Applicative trong ví dụ.
3. Xác định trường hợp tập phép tính được biết trước và trường hợp bước sau thật sự phụ thuộc kết quả bước trước.
4. Viết một cách kết hợp tác vụ **tuần tự** và một cách kết hợp **đồng thời** từ cùng sơ đồ dữ liệu.
5. Phân tích chính xác hành vi của `Promise.all`, Promise eager, bất đồng bộ I/O và công việc CPU.
6. Hiểu vì sao Applicative giúp thu thập nhiều lỗi kiểm tra đầu vào mà việc chạy song song không phải điều kiện cần.
7. Cân nhắc thứ tự hiệu ứng, trạng thái chia sẻ, lỗi, hủy tác vụ, giới hạn đồng thời và tính thuần khiết khi lựa chọn cách thực thi.

## 1. Applicative mô tả việc kết hợp các giá trị trong ngữ cảnh

Với một cấu trúc chứa ngữ cảnh `F<A>`, **Functor** cung cấp phép ánh xạ một hàm thông thường:

\[
\mathrm{map} : (A \to B) \to F(A) \to F(B).
\]

**Applicative** cung cấp thêm cách đưa một giá trị vào ngữ cảnh và áp dụng **một hàm cũng nằm trong ngữ cảnh**:

\[
\begin{aligned}
\mathrm{pure}&: A \to F(A),\\
\mathrm{ap}&: F(A \to B) \to F(A) \to F(B).
\end{aligned}
\]

Trong Haskell, phép `ap` thường được viết dưới dạng toán tử `<*>`, còn `pure` là phương thức của lớp kiểu `Applicative`. Trong tài liệu kiểu hàm, một cách viết quen thuộc là:

```haskell
pure makeUser <*> validateName rawName <*> validateAge rawAge
```

`makeUser` là hàm nhận hai tham số theo dạng curry, `validateName` và `validateAge` tạo các giá trị trong cùng một ngữ cảnh kiểm tra. Nhìn vào biểu thức, ta **biết trước cả hai phép kiểm tra** cần được kết hợp; không cần kiểm tra tên trả về gì mới biết nên xây dựng phép kiểm tra tuổi nào.

Một phép tiện dụng được định nghĩa bằng `map` và `ap` là `liftA2`:

\[
\mathrm{liftA2} : (A \to B \to C)
\to F(A) \to F(B) \to F(C).
\]

`liftA2(combine, fa, fb)` có ý nghĩa: kết hợp hai giá trị nằm trong ngữ cảnh theo hàm `combine`, đồng thời tuân theo quy tắc của ngữ cảnh `F`. **Cách ngữ cảnh thực thi các phép tính** là một phần của cách cài đặt cụ thể, không suy ra chỉ từ kiểu của `liftA2`.

### Ví dụ với `Option`: ghép giá trị có thể thiếu

```ts
type Option<T> =
  | Readonly<{ tag: 'some'; value: T }>
  | Readonly<{ tag: 'none' }>;

const some = <T>(value: T): Option<T> => ({ tag: 'some', value });
const none = <T>(): Option<T> => ({ tag: 'none' });

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.tag === 'some'
    ? some(f(option.value))
    : none();
}

function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>,
): Option<B> {
  if (wrappedFunction.tag === 'none') return none();
  if (wrappedValue.tag === 'none') return none();
  return some(wrappedFunction.value(wrappedValue.value));
}

const makeLabel = (name: string) => (age: number) =>
  name + ' (' + age + ')';

const name: Option<string> = some('An');
const age: Option<number> = some(25);

const label = apOption(
  mapOption(name, makeLabel),
  age,
);

// { tag: 'some', value: 'An (25)' }
```

Ở đây `name` và `age` đã là các giá trị `Option`. `apOption` kết hợp chúng mà không cần biết về I/O, thread hay Promise. Ngữ cảnh `Option` biểu diễn **có hoặc không có giá trị**, hoàn toàn không đòi hỏi chạy song song.

**Điểm phân biệt:** một phép toán có chữ ký `ap` hay `liftA2` chưa đủ để bảo đảm là Applicative đúng nghĩa; các phép cài đặt còn cần tuân theo những **luật Applicative** như đồng nhất, hợp thành, đồng cấu và hoán đổi theo quy ước tương ứng. Những luật ấy cho phép tái cấu trúc biểu thức đúng ngữ nghĩa của ngữ cảnh, nhưng không phải lời hứa về lịch chạy.

## 2. “Độc lập” ở đây là độc lập về điều gì?

Xét ứng dụng cần lập hồ sơ người dùng từ ba đầu vào đã có:

```text
rawName ---------> validateName ---------+
                                         |
rawAge ----------> validateAge ----------+--> makeProfile
                                         |
rawEmail --------> validateEmail --------+
```

`validateAge(rawAge)` không cần biết `validateName(rawName)` có trả về tên nào để **xác định phép kiểm tra tuổi**. Tương tự, `validateEmail(rawEmail)` cũng được xác định trước. Ta có thể mô tả toàn bộ cấu trúc kiểm tra từ đầu.

Một trường hợp khác:

```text
userId ------> getUser
                  |
                  v
             user.address -----> getShippingFee
```

Ở đây, muốn biết **đối số của `getShippingFee`**, ta phải chờ `getUser` trả về địa chỉ. Đây là **phụ thuộc giá trị thực sự**: phép tính thứ hai được tạo hoặc tham số hóa dựa trên kết quả phép tính thứ nhất. Cách biểu diễn thông thường là chuỗi phụ thuộc bằng `flatMap`/`bind` (Monad), hoặc `await` tuần tự.

| Tình huống | Các bước được xác định trước? | Có phụ thuộc vào giá trị bước trước? |
| --- | --- | --- |
| Kiểm tra tên, tuổi, email đã có | Có | Không, để chọn từng phép kiểm tra |
| Đọc cấu hình giao diện và đọc danh sách danh mục độc lập | Có | Không, nếu hai lời gọi không cần kết quả của nhau |
| Lấy người dùng rồi mới biết địa chỉ để tính phí vận chuyển | Không hoàn toàn | Có |
| Lấy token rồi mới gọi API cần token đó | Không hoàn toàn | Có |
| Hai thao tác ghi vào cùng bảng dữ liệu | Có thể có | Có thể có phụ thuộc **trạng thái/hiệu ứng**, dù không truyền kết quả trực tiếp |

**Cần phân biệt ba tầng:**

1. **Phụ thuộc dữ liệu:** kết quả `A` có được dùng để tạo hoặc quyết định `B` hay không?
2. **Phụ thuộc hiệu ứng:** các bước có đọc/ghi chung cơ sở dữ liệu, file, biến mutable, khóa hoặc tài nguyên bên ngoài không?
3. **Khả năng chồng lấp lịch chạy:** runtime có hỗ trợ và cho phép hai việc tiến triển trong cùng khoảng thời gian không?

Applicative thường giúp thể hiện **tầng 1**: hình dạng chương trình được biết trước khi biết các giá trị kết quả. Điều đó **không loại trừ** phụ thuộc tầng 2 và **không tự quyết định** tầng 3.

## 3. Tại sao độc lập về dữ liệu không đồng nghĩa song song?

Hai phép tính có thể không nhận kết quả của nhau, nhưng trình thực thi vẫn chọn chạy **lần lượt**:

```ts
type Task<A> = () => Promise<A>;

function liftA2Sequential<A, B, C>(
  combine: (a: A, b: B) => C,
  taskA: Task<A>,
  taskB: Task<B>,
): Task<C> {
  return async () => {
    const a = await taskA();
    const b = await taskB();
    return combine(a, b);
  };
}
```

Lưu ý `taskB` được truyền dưới dạng **thunk bất đồng bộ** `() => Promise<B>`. Bộ kết hợp này không đọc giá trị `a` để chọn `taskB`: **cấu trúc được xác định trước**. Nhưng cách cài đặt cố ý **chỉ bắt đầu `taskB()` sau khi `taskA()` hoàn tất**.

Với cùng giao diện và cùng các tác vụ đầu vào, ta có thể chọn cài đặt chồng lấp thời gian:

```ts
function liftA2Concurrent<A, B, C>(
  combine: (a: A, b: B) => C,
  taskA: Task<A>,
  taskB: Task<B>,
): Task<C> {
  return async () => {
    const promiseA = taskA();
    const promiseB = taskB();

    const [a, b] = await Promise.all([promiseA, promiseB]);
    return combine(a, b);
  };
}
```

Ở cách này, `taskA()` và `taskB()` được **khởi động trước khi chờ** cả hai hoàn tất, với giả định chúng tuân theo hợp đồng trả Promise mà không ném lỗi đồng bộ trong lúc gọi. Nếu một hàm có thể ném lỗi đồng bộ, ta cần bọc/chuyển lỗi một cách thích hợp trước khi áp dụng chính sách “khởi động cả hai”.

Đây là **hai chính sách thực thi khác nhau cho cùng ý tưởng kết hợp các phép tính có hình dạng tĩnh**. Kiểu dữ liệu của hàm kết hợp không ép runtime phải chọn chính sách thứ hai.

### Minh họa bằng hai tác vụ độc lập

```ts
const getCurrencyRate: Task<number> = async () => {
  // Giả lập: có thể thay bằng lời gọi dịch vụ thật.
  return 25000;
};

const getCatalogCount: Task<number> = async () => {
  return 120;
};

const toDashboard = (rate: number, count: number) => ({
  exchangeRate: rate,
  productCount: count,
});

const sequentialDashboard = liftA2Sequential(
  toDashboard,
  getCurrencyRate,
  getCatalogCount,
);

const concurrentDashboard = liftA2Concurrent(
  toDashboard,
  getCurrencyRate,
  getCatalogCount,
);

// Cùng hình dạng kết quả:
// { exchangeRate: 25000, productCount: 120 }
// Nhưng khác cách lên lịch gọi task.
```

Trong ví dụ giả lập hai tác vụ hoàn tất ngay, không nên suy ra lợi ích thời gian chạy thực tế. Với I/O độc lập có thời gian chờ đáng kể, bắt đầu cả hai trước khi `await` có thể làm giảm độ trễ; nhưng **không tạo ra năng lực xử lý song song CPU một cách tự động**.

## 4. Cùng là Applicative, ngữ nghĩa hiệu ứng có thể khác

Applicative là một lớp trừu tượng, không phải một kiểu dữ liệu duy nhất. Một phép `<*>` trên một ngữ cảnh có thể mang ngữ nghĩa khác một phép `<*>` trên ngữ cảnh khác:

| Ngữ cảnh | Ý nghĩa điển hình của kết hợp | Điều gì xảy ra khi kết hợp? |
| --- | --- | --- |
| `Option` / `Maybe` | Giá trị có thể thiếu | Trả giá trị kết hợp khi đủ đầu vào; thiếu thì không có kết quả |
| `Either<Error, A>` kiểu fail-fast | Giá trị thành công hoặc lỗi | Thường trả một lỗi theo thứ tự kết hợp |
| `Validation<Errors, A>` | Thu thập lỗi kiểm tra độc lập | Có thể **cộng dồn nhiều lỗi** nếu phần lỗi có phép gộp phù hợp |
| `List` | Nhiều khả năng kết quả | Trong phiên bản Applicative thường gặp, kết hợp để tạo các tổ hợp giá trị |
| `IO` tuần tự | Chương trình chứa thao tác I/O | Có thể chạy các hiệu ứng theo một thứ tự đã xác định |
| `Task` với chính sách đồng thời | Chương trình bất đồng bộ được mô tả trước | Có thể bắt đầu nhiều tác vụ trước khi chờ tất cả |

**Applicative không bắt buộc mọi ngữ cảnh phải dùng cùng chiến lược thực thi.** Cần đọc **implementation** và hợp đồng hiệu ứng của thư viện đang dùng.

Một điểm quan trọng trong các hệ thống Haskell: việc biểu diễn hai tác vụ bằng `Applicative IO` **không mặc định biến chúng thành hai luồng chạy song song**. Lịch thực thi và đồng thời cần cơ chế phù hợp, chẳng hạn một thư viện hoặc kiểu bọc có ngữ nghĩa concurrent/parallel rõ ràng.

Ngược lại, trong TypeScript, `Promise.all` là công cụ điều phối nhiều Promise; nó không có nghĩa mọi cấu trúc Applicative trong hệ sinh thái JavaScript đều song song.

## 5. Applicative có thể tích lũy lỗi mà không cần chạy song song

Một lợi ích nổi bật của Applicative là **kiểm tra nhiều trường đầu vào độc lập và thu thập tất cả lỗi**. Điều này phụ thuộc vào cách định nghĩa phép kết hợp lỗi, không phụ thuộc xử lý đa luồng.

Ta định nghĩa một kiểu `Validation<E, A>`:

```ts
type Validation<E, A> =
  | Readonly<{ tag: 'valid'; value: A }>
  | Readonly<{ tag: 'invalid'; errors: readonly E[] }>;

const valid = <E, A>(value: A): Validation<E, A> => ({
  tag: 'valid',
  value,
});

const invalid = <E, A>(error: E): Validation<E, A> => ({
  tag: 'invalid',
  errors: [error],
});

function liftA2Validation<E, A, B, C>(
  combine: (a: A, b: B) => C,
  valueA: Validation<E, A>,
  valueB: Validation<E, B>,
): Validation<E, C> {
  if (valueA.tag === 'invalid' && valueB.tag === 'invalid') {
    return {
      tag: 'invalid',
      errors: [...valueA.errors, ...valueB.errors],
    };
  }

  if (valueA.tag === 'invalid') {
    return { tag: 'invalid', errors: valueA.errors };
  }

  if (valueB.tag === 'invalid') {
    return { tag: 'invalid', errors: valueB.errors };
  }

  return {
    tag: 'valid',
    value: combine(valueA.value, valueB.value),
  };
}
```

Trong đoạn này, dữ liệu lỗi được ghép bằng **phép nối danh sách**. Việc nối danh sách có tính kết hợp và có đơn vị là danh sách rỗng; đây là một **Monoid** thích hợp cho việc tích lũy lỗi, với điều kiện thứ tự lỗi được giữ nhất quán.

Ta viết hai phép kiểm tra thuần khiết:

```ts
function checkName(raw: string): Validation<string, string> {
  const name = raw.trim();
  return name.length > 0
    ? valid<string, string>(name)
    : invalid<string, string>('Tên không được rỗng');
}

function checkAge(raw: string): Validation<string, number> {
  const age = Number(raw);
  return Number.isInteger(age) && age >= 18 && age <= 120
    ? valid<string, number>(age)
    : invalid<string, number>('Tuổi phải là số nguyên từ 18 đến 120');
}

type Profile = Readonly<{ name: string; age: number }>;

function validateProfile(
  rawName: string,
  rawAge: string,
): Validation<string, Profile> {
  const nameV = checkName(rawName);
  const ageV = checkAge(rawAge);

  return liftA2Validation(
    (name, age): Profile => ({ name, age }),
    nameV,
    ageV,
  );
}

validateProfile('', 'abc');
// {
//   tag: 'invalid',
//   errors: [
//     'Tên không được rỗng',
//     'Tuổi phải là số nguyên từ 18 đến 120'
//   ]
// }

validateProfile('An', '25');
// { tag: 'valid', value: { name: 'An', age: 25 } }
```

**Không có Promise, thread hoặc cơ chế chạy đồng thời nào ở đây.** `checkName` rồi `checkAge` có thể chạy tuần tự trên một luồng. Điều tạo nên giá trị Applicative là **quy tắc kết hợp hai kết quả kiểm tra đã xác định trước** và **cộng dồn lỗi** khi cả hai thất bại.

Điều này khác với kiểu `Either` hoặc `Result` fail-fast thường được ghép bằng `flatMap`: bước sau có thể không được thực hiện khi bước trước lỗi. Cả hai có tình huống sử dụng hợp lý:

- **Thu thập nhiều lỗi** khi người dùng cần sửa nhiều trường biểu mẫu trong một lượt.
- **Fail-fast** khi bước sau không có nghĩa nếu bước trước thất bại, chẳng hạn phải phân tích cú pháp một mã định danh trước khi tra cứu tài nguyên tương ứng.

**Lưu ý về tính đúng:** nếu bước kiểm tra tuổi **thực sự cần** tên đã chuẩn hóa làm đầu vào để xác định quy tắc, ta không còn hai kiểm tra hoàn toàn độc lập về cấu trúc dữ liệu. Cần thể hiện phụ thuộc đó rõ ràng, thay vì cố ép vào một phép `liftA2`.

## 6. Phân biệt Applicative và Monad theo hình dạng phụ thuộc

Một cách diễn đạt giản lược về hai mẫu:

**Applicative:**

```text
input
 ├── computationA(input) ──┐
 └── computationB(input) ──┼── combine(a, b)
```

**Monad / bind:**

```text
input ── computationA ── a ── chooseComputationB(a) ── b
```

Trong phép Applicative, các phép tính được **chỉ định trước khi biết kết quả**. Trong phép Monad, `a` có thể quyết định **phép tính tiếp theo là gì**, kể cả số lượng và loại thao tác cần thực hiện.

Chẳng hạn, ví dụ TypeScript này có phụ thuộc thực sự:

```ts
type User = Readonly<{ id: string; address: string }>;

async function shippingQuote(
  userId: string,
  getUser: (id: string) => Promise<User>,
  getShippingFee: (address: string) => Promise<number>,
): Promise<number> {
  const user = await getUser(userId);
  return getShippingFee(user.address);
}
```

Không thể bắt đầu `getShippingFee(user.address)` trước khi có `user.address`, trừ khi địa chỉ đã được biết từ một nguồn độc lập. Do đó, chỉ dùng `Promise.all` cho hai lời gọi này là sai về luồng dữ liệu.

Tuy nhiên, **Monad không cấm chạy đồng thời**: trong một chương trình Monad, vẫn có thể tạo một nhóm tác vụ độc lập rồi điều phối chúng bằng cơ chế concurrent phù hợp. Khả năng diễn đạt phụ thuộc động và chính sách thực thi là hai chiều khác nhau.

## 7. Bản chất của `Promise.all` trong JavaScript

Ví dụ thường gặp:

```ts
const userPromise = fetchUser();
const configPromise = fetchConfig();

const [user, config] = await Promise.all([
  userPromise,
  configPromise,
]);
```

`fetchUser()` và `fetchConfig()` đã **được gọi** trước khi `Promise.all` chạy. Với những hàm bắt đầu I/O ngay khi được gọi, các thao tác đã được khởi động và có thể chồng lấp thời gian.

**`Promise.all` không phải lệnh tạo luồng CPU.** Nó trả về một Promise theo dõi kết quả của các giá trị/Promise đầu vào; nếu mọi đầu vào hoàn tất thành công thì trả mảng kết quả theo thứ tự đầu vào. Thời điểm các thao tác I/O được bắt đầu thường do **lời gọi tạo Promise** quyết định.

### 7.1. Khác biệt khi đặt `await`

Hai chương trình có cùng đầu ra khi thành công nhưng khác lịch khởi động:

```ts
// Tuần tự: chỉ bắt đầu B khi A đã hoàn tất.
async function sequential(): Promise<[number, number]> {
  const a = await fetchA();
  const b = await fetchB();
  return [a, b];
}

// Có thể chồng lấp: bắt đầu cả hai trước khi chờ.
async function overlapping(): Promise<[number, number]> {
  const aPromise = fetchA();
  const bPromise = fetchB();
  return Promise.all([aPromise, bPromise]);
}
```

Nếu `fetchA` và `fetchB` là các hàm tạo I/O không cần kết quả lẫn nhau, cách thứ hai có thể giảm tổng thời gian chờ. Nhưng điều đó phụ thuộc vào dịch vụ, giới hạn kết nối, tải hạ tầng và cách thực hiện của hai hàm.

### 7.2. `Promise.all` thất bại sớm, nhưng không tự hủy việc khác

Nếu một Promise đầu vào bị từ chối (*rejected*), Promise tổng hợp sẽ rejected với lý do tương ứng mà **không chờ** những Promise khác hoàn tất trước khi phát ra trạng thái rejected. Nhưng:

- Những thao tác đã khởi động **không tự dừng** chỉ vì Promise tổng hợp bị rejected.
- Tác dụng phụ của các thao tác khác vẫn có thể tiếp tục xảy ra.
- Nếu muốn hủy I/O, cần cơ chế hủy do API cung cấp, ví dụ `AbortController` khi thao tác hỗ trợ `AbortSignal`.
- Nếu cần thu thập trạng thái thành công/thất bại của **tất cả** tác vụ, có thể cân nhắc `Promise.allSettled` rồi tổng hợp theo chính sách riêng.

`Promise.allSettled` cũng không tự động biến mọi lỗi thành cấu trúc `Validation` có ngữ nghĩa nghiệp vụ. Chương trình cần quyết định cách gán lỗi cho từng tác vụ, cách kết hợp và nên trả kết quả nào.

### 7.3. “Concurrent” không nhất thiết là “parallel”

Hai yêu cầu mạng có thể **đồng thời** chờ phản hồi trên event loop, nhưng các callback JavaScript CPU-bound không mặc nhiên chạy trên nhiều lõi chỉ vì bọc chúng trong Promise:

```ts
function expensiveCalculation(n: number): number {
  let total = 0;
  for (let i = 0; i < n; i++) total += i;
  return total;
}

async function cpuTask(n: number): Promise<number> {
  return expensiveCalculation(n);
}

// Hai hàm async vẫn tính vòng lặp CPU đồng bộ
// khi được gọi trên luồng JavaScript hiện tại.
const tasks = [cpuTask(1_000_000), cpuTask(1_000_000)];
const [a, b] = await Promise.all(tasks);
```

Hai phép tính trong `cpuTask` hoàn thành phần CPU **trước khi** hàm trả Promise tương ứng; `Promise.all` chỉ nhận các Promise đã được tạo. Muốn thực thi CPU thực sự trên nhiều lõi cần hạ tầng phù hợp như worker threads, Web Workers hoặc tiến trình độc lập (tùy môi trường).

Vì vậy phải phân biệt:

- **Applicative:** cấu trúc kết hợp các phép tính.
- **Concurrency:** các thao tác có thể tiến triển chồng lấp trong thời gian.
- **Parallelism:** các phép tính thực sự được thực hiện đồng thời trên những tài nguyên xử lý khác nhau.

Không khái niệm nào tự động suy ra đầy đủ hai khái niệm còn lại.

## 8. Ngay cả các phép tính có hình dạng độc lập vẫn có thể xung đột hiệu ứng

Giả sử hai thao tác đều không cần kết quả của nhau để bắt đầu:

```ts
let counter = 0;

const incrementA = async (): Promise<number> => {
  const oldValue = counter;
  await Promise.resolve();
  counter = oldValue + 1;
  return counter;
};

const incrementB = async (): Promise<number> => {
  const oldValue = counter;
  await Promise.resolve();
  counter = oldValue + 1;
  return counter;
};

counter = 0;
await Promise.all([incrementA(), incrementB()]);
console.log(counter); // 1 trong lịch thực thi minh họa
```

Hai thao tác cùng **đọc một giá trị cũ trước khi nhường quyền qua `await`**, rồi cùng ghi `oldValue + 1`. Kết quả trong ví dụ là `1`, không phải `2`, do cập nhật bị mất (*lost update*). Mặc dù chương trình có thể nêu cả hai nhiệm vụ trước khi biết kết quả, chúng **không độc lập về trạng thái chia sẻ**.

Thứ tự thực hiện cũng có thể quan trọng khi không có xung đột dữ liệu:

```ts
const events: string[] = [];

const first = async () => {
  events.push('start A');
  await Promise.resolve();
  events.push('end A');
};

const second = async () => {
  events.push('start B');
  await Promise.resolve();
  events.push('end B');
};

await Promise.all([first(), second()]);
// Có thể thấy: start A, start B, end A, end B
```

Nếu ứng dụng yêu cầu `end A` phải xảy ra trước `start B`, ta cần **đồng bộ hoặc thực thi tuần tự**, bất kể hai hàm có thể được mô tả trong một biểu thức Applicative.

Ví dụ thực tế thường phức tạp hơn: hai thao tác cùng cập nhật cơ sở dữ liệu, cùng chiếm khóa, cùng dùng hạn mức API hoặc tạo giao dịch tài chính. Trong những trường hợp này, phải xét **tính độc lập của hiệu ứng**, ranh giới transaction, điều kiện tranh chấp và tính nhất quán, không chỉ xét việc các hàm có truyền giá trị cho nhau hay không.

## 9. Luật Applicative không đặt ra lịch chạy

Một Applicative đúng nghĩa phải tuân theo các luật đại số. Trong ký hiệu Haskell, bốn luật kinh điển thường được trình bày như sau:

```haskell
pure id <*> v = v

pure (.) <*> u <*> v <*> w = u <*> (v <*> w)

pure f <*> pure x = pure (f x)

u <*> pure y = pure ($ y) <*> u
```

Chúng lần lượt thường được gọi là **identity**, **composition**, **homomorphism** và **interchange**. Các luật xác định mối tương đương giữa **những biểu thức Applicative trong ngữ nghĩa của cấu trúc**:

- Luật đồng nhất nói rằng ánh xạ hàm đồng nhất không làm đổi ý nghĩa.
- Luật hợp thành cho phép gộp/tái nhóm ứng dụng hàm theo quy tắc.
- Luật đồng cấu liên hệ việc áp dụng hai giá trị thuần với kết quả thuần.
- Luật hoán đổi liên hệ việc một hàm trong ngữ cảnh áp dụng lên một giá trị thuần theo hai cách tương ứng.

**Không có luật nào nói “phải tạo một thread cho mỗi toán hạng”**. Luật là các ràng buộc về **ý nghĩa của kết quả hoặc hiệu ứng được mô hình hóa**, còn lựa chọn tuần tự, đồng thời hay song song thuộc ngữ nghĩa của kiểu dữ liệu và bộ thực thi cụ thể.

Khi một thư viện định nghĩa Applicative có hiệu ứng thứ tự, thay thế nó bằng cách thực thi đồng thời có thể làm thay đổi log, thời điểm lỗi, số lần gọi dịch vụ hoặc giá trị được đọc. Vì vậy không thể tùy ý cho rằng “cùng chữ ký `<*>`” nghĩa là hai cách chạy **hoàn toàn tương đương về mọi hiệu ứng**.

Trong những thư viện có hỗ trợ rõ ràng *parallel applicative*, việc chạy đồng thời là **lựa chọn thêm của ngữ cảnh thực thi**, phải được ghi trong hợp đồng của thư viện.

## 10. Độc lập tĩnh giúp tối ưu hóa, nhưng tối ưu hóa cần điều kiện

Việc biết sẵn sơ đồ tính toán có thể mang lại nhiều lợi ích:

1. **Phân tích trước:** xác định số bước và những tài nguyên dự kiến cần dùng.
2. **Tổng hợp nhiều kết quả:** ví dụ kết hợp ba validator mà không cần chờ validator trước để biết validator sau.
3. **Tối ưu hóa có điều kiện:** có thể gom nhóm, cache, lập lịch hoặc phân phối những phép tính mà ngữ nghĩa cho phép.
4. **Tách phần logic và điều phối:** mô tả *cần tính gì* trong một cấu trúc thuần khiết, còn trình thực thi quyết định *tính lúc nào và bằng cách nào*.

Nhưng không thể suy ra hiệu năng chỉ từ hình dạng sơ đồ. Chẳng hạn:

| Điều kiện | Ảnh hưởng đến việc chạy đồng thời |
| --- | --- |
| Hai truy vấn độc lập, dịch vụ có năng lực xử lý nhiều yêu cầu | Có thể giảm thời gian chờ |
| Hai yêu cầu cùng vượt hạn mức kết nối/API | Có thể bị xếp hàng hoặc bị từ chối |
| Tác vụ CPU chạy trên một luồng JavaScript | Không tạo song song đa lõi chỉ nhờ `Promise.all` |
| Các thao tác cùng sửa trạng thái chia sẻ | Có nguy cơ xung đột hoặc thay đổi thứ tự hiệu ứng |
| Một thao tác thực sự cần kết quả của thao tác kia | Phải tôn trọng phụ thuộc dữ liệu |
| Dữ liệu rất lớn, khởi động mọi tác vụ cùng lúc | Có thể gây áp lực bộ nhớ, socket và tài nguyên |

Với nhiều tác vụ độc lập, **giới hạn đồng thời** thường quan trọng hơn việc khởi động tất cả cùng lúc. Ví dụ ứng dụng chỉ cho tối đa năm yêu cầu mạng hoạt động một lúc; triển khai phù hợp là hàng đợi có giới hạn, dù cấu trúc Applicative vẫn mô tả toàn bộ tập công việc từ đầu.

## 11. Ví dụ kiến trúc: xây dựng dashboard từ hai nguồn

Giả sử màn hình dashboard cần hiển thị thông tin người dùng và thống kê hệ thống. Hai lời gọi được xác định từ đầu, không cần kết quả của nhau:

```ts
type UserSummary = Readonly<{ displayName: string }>;
type SystemStats = Readonly<{ activeUsers: number }>;
type Dashboard = Readonly<{
  title: string;
  online: number;
}>;

const toDashboard = (
  user: UserSummary,
  stats: SystemStats,
): Dashboard => ({
  title: 'Xin chào ' + user.displayName,
  online: stats.activeUsers,
});

type Api = Readonly<{
  loadUser: () => Promise<UserSummary>;
  loadStats: () => Promise<SystemStats>;
}>;

async function buildDashboardSequential(api: Api): Promise<Dashboard> {
  const user = await api.loadUser();
  const stats = await api.loadStats();
  return toDashboard(user, stats);
}

async function buildDashboardConcurrent(api: Api): Promise<Dashboard> {
  const userPromise = api.loadUser();
  const statsPromise = api.loadStats();
  const [user, stats] = await Promise.all([userPromise, statsPromise]);
  return toDashboard(user, stats);
}
```

**Tính toán thuần khiết** nằm ở `toDashboard`: nhận hai giá trị đã có và tạo một giá trị mới. Hai hàm `buildDashboard...` quyết định chính sách I/O.

Khi đọc mã này, cần trả lời hai câu hỏi riêng:

- **Có thể mô tả hai việc độc lập về dữ liệu không?** Có: `loadUser` và `loadStats` được xác định trước, không dùng kết quả của nhau.
- **Có nên chạy đồng thời không?** Tùy hợp đồng API, giới hạn tải, độ trễ, yêu cầu nhất quán và xử lý lỗi.

Nếu `loadStats` đọc trạng thái toàn cục nhất thiết phải khớp với cùng một phiên bản dữ liệu mà `loadUser` trả về, việc gọi song song **có thể không bảo đảm snapshot nhất quán**. Khi ấy cần cơ chế snapshot/transaction hoặc một giao diện máy chủ đảm bảo cùng phiên bản, chứ không thể giải quyết chỉ bằng thay `await`.

### Tách phần mô tả khỏi phần chạy

Cũng có thể đưa hai phép gọi thành `Task`, rồi chọn interpreter:

```ts
function makeDashboardTask(api: Api): Task<Dashboard> {
  return liftA2Sequential(
    toDashboard,
    api.loadUser,
    api.loadStats,
  );
}

function makeConcurrentDashboardTask(api: Api): Task<Dashboard> {
  return liftA2Concurrent(
    toDashboard,
    api.loadUser,
    api.loadStats,
  );
}
```

Ở đây mục đích là cho thấy **lựa chọn điều phối có thể được đóng gói** và vẫn giữ công thức tạo dashboard như cũ. Đây chưa phải một thư viện Applicative tổng quát có chứng minh luật; một thư viện thực tế phải làm rõ ngữ nghĩa hiệu ứng, exception và cả cách kiểm tra luật phù hợp.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Applicative nghĩa là chạy song song.” | Applicative mô tả phép kết hợp và cấu trúc phép tính; chạy song song là lựa chọn thực thi. |
| “Không có phụ thuộc kết quả tức không có phụ thuộc nào.” | Hai phép tính vẫn có thể chia sẻ trạng thái, tài nguyên, thứ tự hiệu ứng hoặc yêu cầu transaction. |
| “`Promise.all` bắt đầu mọi tác vụ.” | Với Promise eager thông thường, tác vụ thường được khởi động khi gọi hàm tạo Promise, trước `Promise.all`. |
| “Hai `async` function tự động chạy CPU trên hai lõi.” | `async`/`await` không tự cấp phát worker threads. |
| “Applicative luôn thu thập tất cả lỗi.” | Ngữ cảnh `Validation` được thiết kế để tích lũy lỗi; `Option` hoặc `Either` fail-fast có hành vi khác. |
| “Cứ ghép bằng `liftA2` là hai tác vụ đã an toàn để chạy đồng thời.” | Cần xem hiệu ứng, tải hạ tầng, lỗi, hủy, thứ tự và tính nhất quán. |
| “Monad không thể biểu đạt các thao tác chạy đồng thời.” | Monad biểu đạt được phụ thuộc động; đồng thời vẫn có thể được đưa vào bằng cơ chế thích hợp. |
| “`Promise.all` rejected thì các thao tác còn lại dừng.” | `Promise.all` không tự hủy Promise hoặc I/O đã khởi động. |
| “Có thể đổi từ tuần tự sang đồng thời mà không cần đánh giá lại ngữ nghĩa.” | Thời điểm và thứ tự tác dụng phụ có thể khác, dẫn đến kết quả quan sát được khác. |

## 13. Tự luyện tập

### Bài 1 — phân loại phụ thuộc

Đối với từng cặp thao tác, hãy cho biết liệu **phép tính thứ hai cần giá trị do phép thứ nhất trả về** hay không:

1. Kiểm tra định dạng email và kiểm tra độ dài mật khẩu đã nhập.
2. Tải hồ sơ người dùng, lấy mã vùng trong hồ sơ rồi tra phí vận chuyển.
3. Đọc thông số CPU và đọc dung lượng RAM từ hai API độc lập.
4. Ghi hàng tồn kho rồi gửi thông báo phải tham chiếu mã giao dịch ghi kho.

**Gợi ý đáp án:** (1) không; (2) có; (3) không, với giả định hai API thực sự độc lập; (4) có, vì thông báo cần mã giao dịch. Với (1) và (3), dù không phụ thuộc về **đầu ra**, vẫn phải xem hiệu ứng hay tài nguyên có xung đột không trước khi quyết định chạy đồng thời.

### Bài 2 — Applicative có phải song song?

Cho hai tác vụ `taskA` và `taskB` đều đã biết trước, không cần kết quả của nhau. `liftA2Sequential(f, taskA, taskB)` có hợp với cách biểu đạt Applicative không? Có chạy đồng thời không?

**Đáp án:** cấu trúc hai tác vụ và hàm kết hợp đã biết trước, nên phù hợp **mẫu kết hợp Applicative**. Nhưng implementation `liftA2Sequential` gọi `taskB` **sau** khi `taskA` hoàn tất, do đó không chạy đồng thời. Để khẳng định toàn bộ cấu trúc thực sự là một thể hiện Applicative đúng nghĩa còn cần kiểm tra luật tương ứng trong ngữ nghĩa tác vụ.

### Bài 3 — kiểm tra dữ liệu có hai lỗi

Gọi `validateProfile('', 'abc')` với cài đặt `Validation` ở mục 5. Có bao nhiêu thông báo lỗi? Có cần hai thread để thu được chúng không?

**Đáp án:** có **hai** thông báo: tên rỗng và tuổi không hợp lệ. Không cần hai thread; cơ chế tích lũy lỗi nằm ở `liftA2Validation` và phép nối danh sách lỗi.

### Bài 4 — điều gì xảy ra với Promise bị lỗi?

Hai lời gọi `fetchA()` và `fetchB()` đã bắt đầu rồi được đưa vào `Promise.all`. `fetchA` rejected trước khi `fetchB` hoàn tất. `fetchB` có tự hủy không?

**Đáp án:** không. Promise tổng hợp rejected khi gặp lỗi, nhưng `fetchB` có thể vẫn đang chạy. Muốn hủy phải dùng cơ chế do API cung cấp; để thu thập kết quả của mọi tác vụ có thể dùng `Promise.allSettled` theo chính sách cần thiết.

### Bài 5 — phát hiện phụ thuộc trạng thái

Cho hai thao tác cùng thực hiện `counter = counter + 1` bằng quy trình đọc, `await`, ghi lại. Chúng có dùng kết quả của nhau không? Có an toàn nếu chạy chồng lấp không?

**Đáp án:** không cần giá trị **trả về** của nhau để bắt đầu, nhưng có phụ thuộc vào **cùng một trạng thái mutable**. Chạy chồng lấp có thể gây *lost update*, như ví dụ mục 8. Cần cơ chế đồng bộ, transaction hoặc thiết kế cập nhật an toàn.

### Bài 6 — chọn mô hình điều phối

Bạn cần tạo báo cáo từ ba nguồn dữ liệu I/O độc lập. Mỗi nguồn mất thời gian chờ mạng và dịch vụ giới hạn tối đa hai yêu cầu hoạt động đồng thời. Bạn sẽ gọi tất cả bằng một `Promise.all` duy nhất hay dùng giới hạn đồng thời?

**Gợi ý đáp án:** cấu trúc ba phép tính có thể được mô tả theo phong cách Applicative vì đã biết trước. Tuy nhiên, cần **bộ điều phối giới hạn tối đa hai yêu cầu đồng thời** để tôn trọng ràng buộc dịch vụ; có thể chạy hai tác vụ, chờ một tác vụ kết thúc rồi mới khởi động tác vụ còn lại. Cần xác định thêm cách xử lý lỗi, retry và thứ tự kết quả.

## 14. Nguyên tắc thiết kế khi dùng Applicative

Khi cân nhắc Applicative trong phần mềm thực tế, hãy kiểm tra lần lượt:

1. **Các phép tính có thể được nêu đầy đủ trước khi biết kết quả không?** Nếu có, mẫu Applicative thường mô tả cấu trúc rõ ràng.
2. **Các phép tính chỉ độc lập về dữ liệu hay còn độc lập về hiệu ứng?** Kiểm tra cơ sở dữ liệu, file, bộ nhớ chia sẻ, khóa, thứ tự sự kiện và transaction.
3. **Ngữ cảnh `F` có ngữ nghĩa gì?** `Option`, `Validation`, `IO`, `Task`, `Promise` có những cách kết hợp và xử lý lỗi khác nhau.
4. **Thư viện hoặc interpreter có hứa thực thi đồng thời không?** Đọc hợp đồng thực tế; đừng suy từ chữ ký `ap` hay `liftA2`.
5. **Nếu chạy chồng lấp, tác vụ bắt đầu lúc nào và dừng thế nào?** Với Promise, phân biệt lúc gọi hàm, lúc `await`, trường hợp rejected và việc hủy.
6. **Có nên giới hạn đồng thời không?** Đánh giá độ trễ, CPU, bộ nhớ, connection pool, rate limit và áp lực lên dịch vụ.
7. **Có thể tách phần tính thuần khiết khỏi I/O không?** Mô hình hóa phép kết hợp dữ liệu bằng pure function, còn lịch chạy và lỗi do lớp điều phối chịu trách nhiệm.

Trong chương trình theo phong cách hàm, **Applicative đặc biệt hữu ích vì làm lộ cấu trúc của những phép tính có thể xác định trước**. Cấu trúc ấy có thể tạo điều kiện để tối ưu hoặc lập lịch, nhưng **chạy song song chỉ xuất hiện khi cách diễn giải hiệu ứng và môi trường thực thi thực sự hỗ trợ, cho phép và lựa chọn nó**. Giữ riêng hai khái niệm này giúp ta tận dụng sức mạnh của Applicative mà không suy luận sai về độ trễ, thứ tự tác dụng phụ hay tính đúng của hệ thống.
