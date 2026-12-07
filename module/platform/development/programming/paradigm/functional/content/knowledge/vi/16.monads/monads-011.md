# Kết hợp nhiều ngữ cảnh và nhận diện độ phức tạp phát sinh

Trong lập trình hàm (*functional programming*), một phép tính hiếm khi chỉ trả về một giá trị kiểu `T`. Đọc cấu hình có thể thất bại, tìm kiếm có thể không thấy dữ liệu, gọi dịch vụ có thể bất đồng bộ, còn một quy trình có thể cần truyền môi trường cấu hình hoặc trạng thái giữa nhiều bước. Những đặc tính này thường được mô hình hóa bằng **ngữ cảnh tính toán**:

- `Option<T>`: có một giá trị `T` hoặc không có.
- `Result<E, T>` / `Either<E, T>`: thành công với `T` hoặc thất bại với lỗi `E`.
- `Task<T>`: mô tả tác vụ có thể thực thi để tạo ra `T`, thường bất đồng bộ.
- `Reader<R, T>`: phép tính cần một môi trường `R` để tạo ra `T`.
- `State<S, T>`: phép tính nhận và trả về một trạng thái `S` cùng kết quả `T`.

Khi phần mềm lớn lên, những ngữ cảnh ấy thường xuất hiện **cùng lúc**, chẳng hạn `Task<Result<Error, Option<User>>>`: tác vụ bất đồng bộ có thể thất bại và, nếu thành công, vẫn có thể không tìm thấy người dùng. Khi đó, việc hiểu từng Monad riêng lẻ **chưa đủ**. Ta còn phải suy luận về **thứ tự các lớp ngữ cảnh**, cách kết hợp các bước, các đường đi thất bại, tác dụng phụ, hủy tác vụ và chi phí trừu tượng hóa.

Bài này trình bày cách đọc và kết hợp nhiều ngữ cảnh, đặc biệt lý do **không thể đơn giản ghép hai Monad tùy ý rồi mặc nhiên thu được một Monad mới**. Ta sẽ dùng TypeScript để diễn đạt các ví dụ, đồng thời liên hệ đến khái niệm **Monad transformer** trong những ngôn ngữ và thư viện hỗ trợ lập trình hàm mạnh hơn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `map`, `flatMap`/`bind` và `flatten` trong một ngữ cảnh, nhận diện khi nào kết quả lồng thêm một lớp ngữ cảnh.
2. Phân tích ý nghĩa của `Result<Option<T>, E>`, `Option<Result<E, T>>` và `Task<Result<E, T>>`; không nhầm “không có dữ liệu”, “lỗi nghiệp vụ” với Promise bị từ chối.
3. Viết helper kết hợp các thao tác bất đồng bộ có lỗi kiểu hóa mà không phải lặp lại các nhánh kiểm tra ở mọi bước.
4. Giải thích ý tưởng `OptionT`/`MaybeT`, `ExceptT`, `ReaderT`, `StateT` và vì sao thứ tự đặt các lớp có thể thay đổi ngữ nghĩa.
5. Nhận diện mức độ phức tạp do xếp chồng nhiều hiệu ứng: số nhánh, loại lỗi, thứ tự tác dụng phụ, kiểu tổng quát, khả năng debug, performance và kiểm thử.
6. Lựa chọn cách tổ chức luồng xử lý thực tế: dùng ngữ cảnh thống nhất, dùng transformer có kiểm soát, hay xử lý tường minh tại ranh giới.

## 1. Monad giải quyết điều gì khi chỉ có một ngữ cảnh?

Với một ngữ cảnh `M<A>`, phép `map` áp dụng hàm thông thường `A → B` mà vẫn giữ ngữ cảnh:

\[
\mathrm{map}: M(A)\times(A\rightarrow B)\rightarrow M(B).
\]

Nếu phép tính tiếp theo **tự trả về một giá trị có ngữ cảnh**, tức hàm có dạng `A → M<B>`, dùng `map` sẽ tạo thêm một lớp:

```text
M<A> --map(A -> M<B>)--> M<M<B>>
```

Monad cung cấp `flatMap`, còn gọi là `bind`/`chain`, để **kết hợp theo phụ thuộc** mà không giữ lớp lồng thừa:

\[
\mathrm{flatMap}: M(A)\times(A\rightarrow M(B))\rightarrow M(B).
\]

Điều quan trọng là phép tính sau có thể **phụ thuộc giá trị của phép tính trước**. Với `Option`, nếu không có giá trị thì callback tiếp theo thường không được gọi; với `Result` fail-fast, nếu có lỗi thì luồng xử lý thường dừng ở lỗi ấy.

### Ví dụ: hai phép kiểm tra với `Result`

```ts
type Result<E, A> =
  | Readonly<{ tag: 'ok'; value: A }>
  | Readonly<{ tag: 'err'; error: E }>;

const ok = <E, A>(value: A): Result<E, A> => ({
  tag: 'ok',
  value,
});

const err = <E, A>(error: E): Result<E, A> => ({
  tag: 'err',
  error,
});

function mapResult<E, A, B>(
  result: Result<E, A>,
  f: (value: A) => B,
): Result<E, B> {
  return result.tag === 'ok'
    ? ok<E, B>(f(result.value))
    : err<E, B>(result.error);
}

function flatMapResult<E, A, B>(
  result: Result<E, A>,
  next: (value: A) => Result<E, B>,
): Result<E, B> {
  return result.tag === 'ok'
    ? next(result.value)
    : err<E, B>(result.error);
}
```

Hai hàm trả về kết quả có lỗi có thể được ghép mà không tạo `Result<E, Result<E, B>>`:

```ts
type ErrorCode = 'EMPTY' | 'NOT_INTEGER' | 'NOT_POSITIVE';

function parseInteger(raw: string): Result<ErrorCode, number> {
  if (raw.trim() === '') return err<ErrorCode, number>('EMPTY');

  const value = Number(raw);
  return Number.isSafeInteger(value)
    ? ok<ErrorCode, number>(value)
    : err<ErrorCode, number>('NOT_INTEGER');
}

function requirePositive(value: number): Result<ErrorCode, number> {
  return value > 0
    ? ok<ErrorCode, number>(value)
    : err<ErrorCode, number>('NOT_POSITIVE');
}

const parsed = parseInteger('42');
const validNumber = flatMapResult(parsed, requirePositive);
// { tag: 'ok', value: 42 }

flatMapResult(parseInteger('-5'), requirePositive);
// { tag: 'err', error: 'NOT_POSITIVE' }

flatMapResult(parseInteger('abc'), requirePositive);
// { tag: 'err', error: 'NOT_INTEGER' }
```

Ở đây `requirePositive` chỉ chạy khi `parseInteger` thành công. Callback trong `flatMapResult` không cần tự xử lý nhánh `err` của phép tính trước.

**Phân biệt kỹ:** `Result` trong ví dụ là kiểu dữ liệu **thuần khiết**; không có I/O hay Promise. Bản thân Monad không phải tên khác của “bất đồng bộ”.

## 2. “Nhiều ngữ cảnh” nghĩa là những trạng thái nào đang cùng tồn tại?

Một kiểu lồng nhau như:

```ts
type Option<A> =
  | Readonly<{ tag: 'some'; value: A }>
  | Readonly<{ tag: 'none' }>;

type User = Readonly<{
  id: number;
  name: string;
}>;

type DomainError = Readonly<{
  code: 'INVALID_ID' | 'DB_UNAVAILABLE';
  message: string;
}>;

type LookupResult = Promise<Result<DomainError, Option<User>>>;
```

chứa **ba lớp ý nghĩa**:

1. `Promise`: việc lấy kết quả mang tính bất đồng bộ; trong JavaScript, thao tác thực tế có thể đã bắt đầu từ lúc tạo Promise.
2. `Result<DomainError, ...>`: thao tác trả về thành công hoặc một **lỗi ứng dụng có kiểu**.
3. `Option<User>`: ngay cả khi thao tác thành công, người dùng được yêu cầu có thể **không tồn tại**.

Các trường hợp có thể quan sát:

| Trường hợp | Kết quả được mô hình hóa | Ý nghĩa |
| --- | --- | --- |
| Tìm thấy người dùng | Promise fulfilled với `ok(some(user))` | Thành công và có dữ liệu |
| Không tìm thấy người dùng | Promise fulfilled với `ok(none)` | Truy vấn hoàn thành hợp lệ, nhưng không có bản ghi |
| Dịch vụ trả lỗi nghiệp vụ | Promise fulfilled với `err(domainError)` | Lỗi đã được đưa vào kiểu `Result` |
| Promise rejected | Rejected Promise | Thất bại nằm **ngoài** kênh `Result`, có thể do ngoại lệ, lỗi lập trình hoặc I/O chưa được chuyển đổi |
| Promise chưa hoàn tất | Pending Promise | Chưa thể biết kết quả; có thể cần timeout/hủy theo API |

**Đừng gộp “không tìm thấy”, “lỗi” và “rejected” thành một nhánh chung khi chúng có chính sách nghiệp vụ khác nhau.** Chẳng hạn không tìm thấy có thể trả HTTP 404, còn mất kết nối cơ sở dữ liệu có thể cần retry và ghi nhận sự cố.

### Thứ tự lớp ngữ cảnh không chỉ là cú pháp

So sánh:

```ts
type A = Result<DomainError, Option<User>>;
type B = Option<Result<DomainError, User>>;
```

Trong `A`, có thể biểu diễn **lỗi riêng** với **truy vấn thành công nhưng không có dữ liệu**. Trong `B`, toàn bộ kết quả kiểm tra có thể **không tồn tại**, kể cả trước khi ta biết thành công hay lỗi. Cả hai đều có thể diễn tả nhiều tình huống, nhưng **cách nhánh điều kiện và chính sách thiếu dữ liệu** khác nhau.

Một ví dụ quan trọng hơn về tính không giao hoán của ngữ cảnh:

```text
Result<E, Array<A>>   // Hoặc có lỗi chung, hoặc có danh sách A.
Array<Result<E, A>>   // Danh sách kết quả riêng lẻ, mỗi phần tử có thể lỗi.
```

Ở kiểu thứ hai, ba phần tử có thể lần lượt thành công, thất bại rồi thành công. Kiểu thứ nhất không giữ trực tiếp một danh sách mà mỗi phần tử mang lỗi riêng, trừ khi ta chọn biểu diễn lỗi chứa thông tin chi tiết. Vì vậy **đảo vị trí lớp ngữ cảnh làm đổi mô hình kết quả**.

## 3. Vì sao không thể tự động lấy `flatMap` của từng lớp để gộp mọi thứ?

Giả sử có `Option<Result<E, A>>` và một hàm thông thường `f: A → B`. `mapOption` ở lớp ngoài chỉ đưa callback đi đến **giá trị `Result<E, A>`**, chứ không tự mở lớp `Result` để lấy `A`. Muốn chuyển thành `Option<Result<E, B>>`, ta phải ánh xạ thêm ở lớp trong:

```text
Option<Result<E, A>>
    -- mapOption(r => mapResult(r, f)) -->
Option<Result<E, B>>
```

Nếu hàm tiếp theo có kiểu `g: A → Result<E, B>`, dùng `mapResult(r, g)` ở lớp trong sẽ tạo `Result<E, Result<E, B>>`. Khi đó cần **`flatMapResult(r, g)` ở lớp trong**, rồi mới dùng `mapOption` ở lớp ngoài:

```text
Option<Result<E, A>>
    -- mapOption(r => flatMapResult(r, g)) -->
Option<Result<E, B>>
```

Khi hàm tiếp theo còn trả về **ngữ cảnh khác**, chẳng hạn `A → Option<Result<E, B>>`, ta cần một chính sách cụ thể để kết hợp nhánh `none` và `err`. Các phép `flatMapOption` và `flatMapResult` riêng lẻ không tự nói:

- `none` có nên dừng toàn bộ quy trình không?
- Lỗi ứng dụng có nên được chuyển thành `none`, hay luôn giữ lỗi riêng?
- Các tác vụ bất đồng bộ có được bắt đầu trước khi biết bước trước thành công không?
- Khi có trạng thái, cập nhật trước khi lỗi có được giữ lại không?

Về mặt đại số, **phép hợp thành của hai Monad bất kỳ không mặc nhiên tạo thành một Monad cho mọi sự kết hợp**. Cần cấu trúc bổ sung hoặc các lựa chọn có luật để tương tác giữa hai lớp. Một *distributive law* thích hợp là một trong những cách lý thuyết mô tả điều kiện để có thể kết hợp hai Monad, nhưng không tồn tại tự động cho mọi cặp.

Trong thực hành, có ba cách thường gặp:

1. **Mở từng lớp và xử lý tường minh** tại những điểm ranh giới, rồi đóng lại theo kiểu mong muốn.
2. **Định nghĩa một ngữ cảnh tổng hợp chuyên dụng**, ví dụ `TaskResult<E, A> = () => Promise<Result<E, A>>`, cùng `map`/`flatMap` phù hợp.
3. **Sử dụng Monad transformer** của thư viện/ngôn ngữ để xếp chồng hiệu ứng có quy tắc, nếu sự phức tạp ấy thực sự cần.

## 4. Xây dựng một ngữ cảnh tổng hợp: `TaskResult<E, A>`

Trong JavaScript, kiểu `Promise<Result<E, A>>` đã diễn tả một tác vụ bất đồng bộ **đã được tạo hoặc đang chạy**. Để mô tả một **tác vụ chưa khởi động**, có thể dùng thunk:

```ts
type TaskResult<E, A> = () => Promise<Result<E, A>>;
```

Đây là một kiểu “công thức để chạy tác vụ”. Chỉ khi gọi `task()` thì thân tác vụ mới chạy. Cách này hữu ích để kiểm soát **thời điểm bắt đầu** một thao tác và xây dựng luồng có điều kiện.

### 4.1. Đưa một giá trị thuần khiết vào ngữ cảnh

```ts
function taskOf<E, A>(value: A): TaskResult<E, A> {
  return async () => ok<E, A>(value);
}

function taskFromResult<E, A>(
  result: Result<E, A>,
): TaskResult<E, A> {
  return async () => result;
}
```

`taskOf` đóng vai trò `pure` cho ngữ cảnh này: biểu diễn một tác vụ không cần làm I/O và luôn trả về giá trị thành công. `taskFromResult` nâng một kết quả `Result` đã có vào lớp tác vụ, dù kết quả ấy có thể là lỗi.

### 4.2. Ánh xạ trên giá trị thành công

```ts
function mapTaskResult<E, A, B>(
  task: TaskResult<E, A>,
  f: (value: A) => B,
): TaskResult<E, B> {
  return async () => mapResult(await task(), f);
}
```

`mapTaskResult` giữ chính sách lỗi và bất đồng bộ, chỉ biến đổi **giá trị thành công**; nó không chạy `f` khi tác vụ trả `err`. Đồng thời, vì trả về một `() => Promise<...>`, nó chưa chạy tác vụ khi chỉ xây dựng pipeline.

### 4.3. Ghép các bước phụ thuộc bằng `flatMap`

```ts
function flatMapTaskResult<E, A, B>(
  task: TaskResult<E, A>,
  next: (value: A) => TaskResult<E, B>,
): TaskResult<E, B> {
  return async () => {
    const result = await task();

    if (result.tag === 'err') {
      return err<E, B>(result.error);
    }

    return next(result.value)();
  };
}
```

Phép `flatMapTaskResult` có ba bước:

1. Gọi và chờ tác vụ trước.
2. Nếu nhận `err`, trả lại lỗi đó, **không gọi `next`**.
3. Nếu nhận `ok(value)`, dùng `value` để **chọn/tạo tác vụ sau**, rồi chạy tác vụ ấy.

Đây là một cơ chế **fail-fast** và **tuần tự theo phụ thuộc**. Nó không tự chạy song song, không tự retry và không tự chuyển Promise rejection thành `Result`. Những điều đó phải có thiết kế riêng.

### 4.4. Ví dụ hoàn chỉnh: đọc hồ sơ theo mã định danh

Ta có hai công đoạn: phân tích mã đầu vào thành số nguyên dương, rồi truy vấn người dùng. Chỉ có thể truy vấn khi mã hợp lệ:

```ts
type Profile = Readonly<{
  displayName: string;
}>;

function parseUserId(raw: string): Result<DomainError, number> {
  const value = Number(raw);
  const valid =
    raw.trim() !== '' &&
    Number.isSafeInteger(value) &&
    value > 0;

  return valid
    ? ok<DomainError, number>(value)
    : err<DomainError, number>({
        code: 'INVALID_ID',
        message: 'Mã người dùng phải là số nguyên dương hợp lệ',
      });
}

type UserRepository = Readonly<{
  findById: (id: number) => Promise<Result<DomainError, User>>;
}>;

function loadProfile(
  rawId: string,
  repository: UserRepository,
): TaskResult<DomainError, Profile> {
  const parsedTask = taskFromResult(parseUserId(rawId));

  return flatMapTaskResult(parsedTask, (id) =>
    mapTaskResult(
      () => repository.findById(id),
      (user): Profile => ({ displayName: user.name }),
    ),
  );
}

// Chỉ xây dựng TaskResult, chưa gọi repository.
// const task = loadProfile('42', repository);
// const result = await task();  // Bây giờ mới chạy truy vấn nếu mã hợp lệ.
```

Các phép tính thuần khiết là `parseUserId` và phép tạo `Profile`. Tác dụng phụ nằm trong `repository.findById`. Nếu mã không hợp lệ, `flatMapTaskResult` không tạo và không chạy tác vụ truy vấn; nếu kho dữ liệu trả `err`, lỗi được giữ nguyên.

**Giới hạn của ví dụ:** `UserRepository.findById` được định nghĩa trả `Result` nhưng vẫn có thể **ném ngoại lệ hoặc rejected Promise** ở mức JavaScript. Nếu muốn chỉ có một kênh lỗi `DomainError`, cần chuẩn hóa ngoại lệ/Promise rejection tại **ranh giới repository** thay vì mặc nhiên tin rằng kiểu TypeScript đã bao phủ toàn bộ các lỗi runtime.

## 5. Ba kênh “không nhận được giá trị”: thiếu dữ liệu, lỗi có kiểu, lỗi runtime

Một pipeline thực tế có thể phân biệt:

```text
Task<Result<E, Option<A>>>
          |
          +-- Task không hoàn tất / bị hủy / rejected
          |
          +-- Result err(e): lỗi nghiệp vụ/hạ tầng đã chuẩn hóa
          |
          +-- Result ok(None): thành công nhưng không có A
          |
          +-- Result ok(Some(a)): có A
```

Ví dụ dữ liệu tra cứu:

```ts
type MaybeUser = Option<User>;
type LookupTask = TaskResult<DomainError, MaybeUser>;

function renderLookup(result: Result<DomainError, MaybeUser>): string {
  if (result.tag === 'err') {
    return 'Không thể tra cứu: ' + result.error.message;
  }

  if (result.value.tag === 'none') {
    return 'Không tìm thấy người dùng';
  }

  return 'Xin chào ' + result.value.value.name;
}
```

Ở ví dụ này, `renderLookup` là một phép tính thuần khiết: nó chỉ chuyển một kết quả có cấu trúc thành chuỗi. Việc gọi kho dữ liệu, chọn HTTP status, ghi log và gửi phản hồi vẫn thuộc lớp điều phối bên ngoài.

**Không nên dùng một loại lỗi chung `null` cho tất cả tình huống.** “Không tồn tại” có thể là kết quả hợp lệ; “kho dữ liệu không truy cập được” lại cần xử lý vận hành. Chọn kiểu đúng giúp các trường hợp được thể hiện rõ trong chữ ký hàm và trong kiểm thử.

### Biến đổi riêng lớp `Option` bên trong `Result`

Một hàm có kiểu `Result<E, Option<A>>` không thể được đưa trực tiếp vào `mapOption`. Ta phải ánh xạ qua **hai lớp**:

```ts
const some = <A>(value: A): Option<A> => ({
  tag: 'some',
  value,
});

const none = <A>(): Option<A> => ({ tag: 'none' });

function mapOption<A, B>(
  option: Option<A>,
  f: (value: A) => B,
): Option<B> {
  return option.tag === 'some'
    ? some(f(option.value))
    : none();
}

function mapOptionalResult<E, A, B>(
  input: Result<E, Option<A>>,
  f: (value: A) => B,
): Result<E, Option<B>> {
  return mapResult(input, (option) => mapOption(option, f));
}

const found: Result<DomainError, Option<User>> =
  ok<DomainError, Option<User>>(
    some({ id: 42, name: 'An' }),
  );

const nameResult = mapOptionalResult(found, (user) => user.name);
// { tag: 'ok', value: { tag: 'some', value: 'An' } }
```

Ở đây không có phép `flatten` thần kỳ nào xóa đi mọi lớp. Kết quả vẫn là `Result<E, Option<B>>` vì **chúng ta muốn giữ lại cả hai ý nghĩa**: thành công/thất bại và có/không có dữ liệu.

## 6. Monad transformer: một cách tổ chức phép ghép nhiều lớp

Trong lập trình hàm có kiểu mạnh, **Monad transformer** cung cấp các cấu trúc và phép toán để thêm một loại hiệu ứng lên trên một Monad cơ sở. Các dạng thông dụng, dùng ký hiệu kiểu theo truyền thống Haskell, gồm:

| Transformer | Hình dạng gần đúng | Mục đích |
| --- | --- | --- |
| `MaybeT m a` | `m (Maybe a)` | Thêm khả năng thiếu giá trị lên nền `m` |
| `ExceptT e m a` | `m (Either e a)` | Thêm lỗi có kiểu lên nền `m` |
| `ReaderT r m a` | `r -> m a` | Thêm phụ thuộc môi trường đọc được |
| `StateT s m a` | `s -> m (a, s)` | Thêm việc truyền trạng thái qua các bước |
| `WriterT w m a` | `m (a, w)` | Thêm giá trị được tích lũy, thường cần `Monoid w` |

Ký hiệu `m` là **Monad cơ sở** đã có sẵn. Transformer thường mang theo các thao tác `lift` để **đưa một phép tính của Monad cơ sở vào ngữ cảnh nhiều lớp**. Mỗi thư viện có thể đặt tên hoặc tổ chức API khác nhau.

Ví dụ ý tưởng:

```haskell
-- Có thể xem ExceptT Error IO User như IO (Either Error User)
-- nhưng nhận các phép toán để ghép lỗi và I/O ở một lớp trừu tượng.

type App a = ExceptT AppError IO a
```

Phần TypeScript `TaskResult<E, A>` ở mục trước có thể xem là **một biến thể chuyên dụng của mô hình “lỗi có kiểu đặt trên tác vụ bất đồng bộ”**. Nó giúp tránh lặp các kiểm tra `err` nhưng chưa phải một framework transformer tổng quát và chưa tự có các instance hay luật được kiểm chứng.

### 6.1. Vai trò của `lift`

Giả sử đã có phép tính `m A`, nhưng hàm hiện tại đang dùng `ExceptT E m A`. Ta cần đưa phép tính **không có lỗi có kiểu** đó vào ngữ cảnh có lỗi:

```text
lift : m A -> ExceptT E m A
```

Trong phiên bản tác vụ tự viết, `taskOf` và `taskFromResult` minh họa việc *đưa giá trị hoặc kết quả vào ngữ cảnh*, nhưng **không phải chữ ký `lift` tổng quát của transformer**. Với một `Task<A> = () => Promise<A>` đã có, một phép nâng chuyên dụng có thể được viết như sau:

```ts
type Task<A> = () => Promise<A>;

function liftTask<E, A>(task: Task<A>): TaskResult<E, A> {
  return async () => ok<E, A>(await task());
}
```

Vì `liftTask` không bắt lỗi Promise rejection, nó chỉ đưa **đường thành công** vào `Result`; nếu tác vụ bị rejected thì Promise ngoài vẫn rejected. Muốn biến lỗi runtime thành `E` cần một hàm xử lý lỗi tại ranh giới, với **quy tắc phân loại lỗi có chủ đích**.

### 6.2. Vì sao transformer không phải phép cộng “miễn phí”?

Khi xếp thêm một lớp hiệu ứng, chương trình cần xác định:

- **Thứ tự lớp:** hiệu ứng nào ở ngoài, hiệu ứng nào ở trong.
- **Phép nâng:** đưa tác vụ thuần, truy cập môi trường, ghi log hoặc thất bại vào lớp nào.
- **Quy tắc lỗi:** loại lỗi nào dừng quy trình, loại nào tích lũy, loại nào được chuyển đổi.
- **Ngữ nghĩa hiệu ứng:** lỗi có làm mất cập nhật trạng thái hay chỉ làm mất giá trị trả về?
- **Tương tác với runtime:** thread, Promise, cancellation và tài nguyên bên ngoài.

Không phải thư viện nào cũng cần toàn bộ danh sách transformer. Một số tổ hợp được cung cấp dưới dạng ngữ cảnh riêng, chẳng hạn `ReaderTaskEither` trong những hệ sinh thái FP cho TypeScript. Mục tiêu là biểu đạt hợp đồng hiệu ứng rõ ràng, không phải xếp càng nhiều lớp càng tốt.

## 7. Thứ tự các lớp có thể làm thay đổi ngữ nghĩa

Đây là một trong những điểm khó nhất khi kết hợp nhiều ngữ cảnh. Hãy so sánh hai cách kết hợp **trạng thái** và **lỗi**:

### 7.1. Trạng thái nằm *bên trong* kênh lỗi

Một dạng tương tự `StateT S (Either E) A` có kiểu:

```text
S -> Either<E, (A, S)>
```

Cho trạng thái đầu vào `S`, phép tính hoặc:

- Trả `Right(value, newState)` khi thành công.
- Trả `Left(error)` khi thất bại; **không có cặp `(A, S)` thành công** mang trạng thái mới được trả ra qua kiểu kết quả ấy.

### 7.2. Kênh lỗi nằm *bên trong* trạng thái

Một dạng tương tự `ExceptT E (State S) A` có kiểu:

```text
S -> (Either<E, A>, S)
```

Ở dạng này, phép tính luôn trả lại một trạng thái `S` cùng với kết quả thành công hoặc lỗi. Do đó, khi thất bại, **trạng thái đã cập nhật vẫn có thể được trả ra** cho lớp gọi theo thiết kế đó.

So sánh:

| Thứ tự lớp | Hình dạng | Khi xảy ra lỗi |
| --- | --- | --- |
| `StateT S (Either E) A` | `S -> Either<E, (A,S)>` | Không trả trạng thái mới trong kết quả `Left` |
| `ExceptT E (State S) A` | `S -> (Either<E,A>, S)` | Trả kèm một trạng thái `S` ngay cả khi kết quả là lỗi |

Điều này **không tự quyết định việc transaction bên ngoài có rollback hay không**. Nếu có ghi dữ liệu vào cơ sở dữ liệu, khả năng hoàn tác phụ thuộc transaction thực tế. Bảng chỉ nói về **hình dạng giá trị thuần khiết được trả về** của hai cách ghép hiệu ứng.

### Ví dụ lựa chọn thiết kế: xử lý đơn hàng

Giả sử một bước tăng bộ đếm đã xử lý, rồi phát hiện đơn hàng không hợp lệ:

- Nếu nghiệp vụ muốn **không cập nhật bất kỳ trạng thái nào khi lỗi**, mô hình không trả trạng thái mới khi `Left` có thể thuận tiện.
- Nếu nghiệp vụ muốn giữ **số lượt thử xử lý**, kể cả thất bại, mô hình trả trạng thái cùng kết quả lỗi có thể phù hợp.

Đây là lý do **đổi thứ tự transformer không chỉ là refactor cú pháp**. Nó có thể đổi hợp đồng về trạng thái sau thất bại.

## 8. Kết hợp danh sách, lỗi và Validation: fail-fast khác tích lũy lỗi

Khi cần chuyển một danh sách đầu vào thành danh sách kết quả có thể lỗi, kiểu kết quả mong muốn là gì?

```text
Array<Result<E, A>>    // Mỗi phần tử tự mang lỗi hoặc thành công.
Result<E, Array<A>>    // Một kết quả chung: tất cả thành công hoặc một lỗi.
```

Một phép `traverse`/`sequence` có thể chuyển mô hình thứ nhất sang mô hình thứ hai **theo quy tắc kết hợp đã chọn**.

### 8.1. Fail-fast bằng `Result`

```ts
function traverseResult<E, A, B>(
  items: readonly A[],
  transform: (item: A) => Result<E, B>,
): Result<E, B[]> {
  const values: B[] = [];

  for (const item of items) {
    const result = transform(item);

    if (result.tag === 'err') {
      return err<E, B[]>(result.error);
    }

    values.push(result.value);
  }

  return ok<E, B[]>(values);
}

const numbers = traverseResult(
  ['1', '2', 'oops', '4'],
  parseInteger,
);
// { tag: 'err', error: 'NOT_INTEGER' }
```

Ở cách này, khi gặp lỗi ở `'oops'`, callback cho `'4'` **không chạy**. Việc `values.push(...)` chỉ thay đổi mảng cục bộ mới được tạo trong lời gọi; mảng đầu vào không bị sửa. Đó có thể là cách hiện thực hiệu quả mà vẫn có hợp đồng đầu vào–đầu ra thuần khiết nếu `transform` thuần khiết.

### 8.2. Tích lũy mọi lỗi bằng Applicative Validation

Nếu cần người dùng sửa **tất cả lỗi trong một lần**, kiểu `Validation` với phép kết hợp lỗi có thể phù hợp hơn:

```ts
type Validation<E, A> =
  | Readonly<{ tag: 'valid'; value: A }>
  | Readonly<{ tag: 'invalid'; errors: readonly E[] }>;

function validateAll<E, A, B>(
  items: readonly A[],
  transform: (item: A) => Validation<E, B>,
): Validation<E, B[]> {
  const values: B[] = [];
  const errors: E[] = [];

  for (const item of items) {
    const result = transform(item);
    if (result.tag === 'valid') values.push(result.value);
    else errors.push(...result.errors);
  }

  return errors.length > 0
    ? { tag: 'invalid', errors }
    : { tag: 'valid', value: values };
}
```

Đây là phép xử lý **kiểm tra độc lập và tích lũy lỗi**, gần với ngữ nghĩa Applicative Validation; nó không mặc nhiên là một cách `flatMap` fail-fast của `Result`. Nếu kiểm tra phần tử sau **cần giá trị đã được biến đổi của phần tử trước**, cần thiết kế phụ thuộc tuần tự thay vì giả định độc lập.

Một chương trình có thể dùng cả hai: **Validation** ở biên nhận dữ liệu để tích lũy lỗi biểu mẫu, rồi **Monad fail-fast** khi thực hiện tác vụ nghiệp vụ phụ thuộc. Đừng cố nhét mọi loại thất bại vào cùng một phép kết hợp nếu chính sách xử lý khác nhau.

## 9. Một ví dụ thực tế: báo giá đơn hàng qua nhiều ngữ cảnh

Bài toán: nhận mã đơn hàng dưới dạng chuỗi; kiểm tra mã; đọc đơn hàng từ dịch vụ; nếu đơn hàng có mã giảm giá, tìm coupon; rồi tính số tiền phải trả. Các lớp ý nghĩa gồm:

- **Lỗi đầu vào**: mã không phải số nguyên dương.
- **I/O bất đồng bộ**: truy vấn đơn hàng/coupon.
- **Lỗi hạ tầng hoặc nghiệp vụ**: dịch vụ không truy cập được, coupon không hợp lệ.
- **Dữ liệu tùy chọn**: đơn hàng có thể **không dùng coupon**.
- **Tính toán thuần khiết**: trừ tiền giảm giá, không cho tổng âm.

Đầu tiên định nghĩa kiểu dữ liệu:

```ts
type QuoteError = Readonly<{
  code: 'INVALID_ID' | 'ORDER_MISSING' | 'COUPON_INVALID' | 'SERVICE_FAILURE';
  message: string;
}>;

type Order = Readonly<{
  id: number;
  totalCents: number;
  couponCode: string | null;
}>;

type Coupon = Readonly<{
  code: string;
  discountCents: number;
}>;

type Quote = Readonly<{
  orderId: number;
  payableCents: number;
}>;

type QuoteDeps = Readonly<{
  loadOrder: (id: number) => TaskResult<QuoteError, Order>;
  findCoupon: (code: string) => TaskResult<QuoteError, Coupon>;
}>;
```

**Tiền điều kiện dữ liệu:** `totalCents` và `discountCents` đã được xác thực là số nguyên không âm trong phạm vi số nguyên an toàn; không tràn số trong phép tính. Nếu bài toán yêu cầu giá trị tiền rất lớn hoặc độ chính xác nghiêm ngặt, cần kiểu tiền chuyên dụng hoặc `bigint` cùng quy tắc làm tròn rõ ràng.

Hàm tính kết quả có thể là pure function:

```ts
function calculateQuote(
  order: Order,
  coupon: Coupon | null,
): Quote {
  const discount = coupon?.discountCents ?? 0;

  return {
    orderId: order.id,
    payableCents: Math.max(0, order.totalCents - discount),
  };
}
```

Tiếp theo, viết một pipeline thống nhất bằng `flatMapTaskResult`:

```ts
function parseOrderId(raw: string): Result<QuoteError, number> {
  const id = Number(raw);
  const valid = raw.trim() !== '' && Number.isSafeInteger(id) && id > 0;

  return valid
    ? ok<QuoteError, number>(id)
    : err<QuoteError, number>({
        code: 'INVALID_ID',
        message: 'Mã đơn hàng không hợp lệ',
      });
}

function loadOptionalCoupon(
  order: Order,
  deps: QuoteDeps,
): TaskResult<QuoteError, Coupon | null> {
  return order.couponCode === null
    ? taskOf<QuoteError, Coupon | null>(null)
    : deps.findCoupon(order.couponCode);
}

function makeQuote(
  rawId: string,
  deps: QuoteDeps,
): TaskResult<QuoteError, Quote> {
  return flatMapTaskResult(
    taskFromResult(parseOrderId(rawId)),
    (id) => flatMapTaskResult(
      deps.loadOrder(id),
      (order) => mapTaskResult(
        loadOptionalCoupon(order, deps),
        (coupon) => calculateQuote(order, coupon),
      ),
    ),
  );
}

// Tạo tác vụ:
// const task = makeQuote('42', deps);
//
// Chạy tác vụ:
// const result = await task();
```

Luồng điều khiển được định nghĩa rõ:

```text
parseOrderId
   |
   +--- err(INVALID_ID) ----------------------> kết thúc
   |
   v
loadOrder(id)
   |
   +--- err(...) -----------------------------> kết thúc
   |
   v
order.couponCode === null?
   |                       |
   | có coupon             | không có coupon
   v                       v
findCoupon(code)           null
   |                       |
   +--- err(...) ----------+-----------------> kết thúc nếu có lỗi
   |                       |
   +-----------+-----------+
               |
               v
       calculateQuote
               |
               v
          ok(Quote)
```

**Giải thích sự phụ thuộc:** cần `id` mới truy vấn được đơn hàng; cần `order.couponCode` mới xác định có truy vấn coupon hay không. Đây là **phụ thuộc dữ liệu động** phù hợp với `flatMap`; không thể đưa mọi bước vào `Promise.all` ngay từ đầu.

**Ranh giới I/O:** `deps.loadOrder` và `deps.findCoupon` bao bọc những thao tác có thể có tác dụng phụ. `calculateQuote` là phần lõi tính toán thuần khiết. Việc gọi `makeQuote` chỉ xây dựng tác vụ, nên các lời gọi I/O chỉ chạy khi `task()` được thực thi, với điều kiện các hàm trong `deps` thực sự tuân thủ hợp đồng thunk.

**Giới hạn nghiệp vụ:** trong mô hình minh họa, coupon tồn tại và hợp lệ khi `findCoupon` trả `ok(Coupon)`; nếu coupon không hợp lệ, repository phải trả `err(COUPON_INVALID)`. Nếu hệ thống dùng `Option<Coupon>` để biểu diễn coupon không tồn tại, cần quyết định rõ trường hợp thiếu coupon phải coi là “không giảm giá” hay là lỗi nghiệp vụ; không nên tự đồng nhất hai trường hợp.

### Khi nào cách viết tường minh lại tốt hơn?

Cùng luồng có thể biểu diễn bằng `async`/`await` và nhánh `if` rõ ràng, không nhất thiết dùng nhiều helper:

```ts
async function makeQuoteExplicit(
  rawId: string,
  deps: QuoteDeps,
): Promise<Result<QuoteError, Quote>> {
  const parsed = parseOrderId(rawId);
  if (parsed.tag === 'err') {
    return err<QuoteError, Quote>(parsed.error);
  }

  const loaded = await deps.loadOrder(parsed.value)();
  if (loaded.tag === 'err') {
    return err<QuoteError, Quote>(loaded.error);
  }

  const order = loaded.value;
  const couponResult = await loadOptionalCoupon(order, deps)();
  if (couponResult.tag === 'err') {
    return err<QuoteError, Quote>(couponResult.error);
  }

  return ok<QuoteError, Quote>(
    calculateQuote(order, couponResult.value),
  );
}
```

Hai cách có thể cho cùng kết quả **khi các phụ thuộc và lỗi có hợp đồng như đã nêu**, nhưng **không cùng mức độ trừu tượng hóa**. Pipeline `flatMap` làm nổi bật các phép ghép có quy luật; `async`/`await` giúp người mới theo dõi từng điểm dừng. Lựa chọn phụ thuộc độ phức tạp quy trình, quy ước nhóm và khả năng tái sử dụng.

## 10. Các nguồn độ phức tạp thực sự khi xếp ngữ cảnh

Xếp thêm một lớp kiểu không chỉ khiến chữ ký dài hơn. Nó có thể làm tăng **số ngữ nghĩa cần phối hợp**:

| Nguồn độ phức tạp | Biểu hiện khi ghép nhiều ngữ cảnh | Câu hỏi cần làm rõ |
| --- | --- | --- |
| **Số nhánh** | `none`, `err`, rejected Promise, timeout, cancelled | Nhánh nào là lỗi, nhánh nào là kết quả hợp lệ? |
| **Thứ tự lớp** | `Result<Option<A>>` vs `Option<Result<A>>` | Thứ tự nào phù hợp hợp đồng trả về? |
| **Đưa/tách ngữ cảnh** | `lift`, `map` nhiều tầng, `flatMap`, `sequence` | Có helper chuẩn để khỏi viết lại boilerplate không? |
| **Thứ tự thực thi** | Phụ thuộc dữ liệu, xử lý tuần tự, đồng thời | Có được phép đổi lịch chạy không? |
| **Trạng thái và I/O** | Ghi dữ liệu rồi thất bại, gọi API hai lần | Có transaction, idempotency, retry không? |
| **Hủy và tài nguyên** | Promise còn chạy, file/socket chưa đóng | Ai sở hữu tài nguyên và dọn dẹp thế nào? |
| **Lỗi theo tầng** | Lỗi parse, lỗi xác thực, lỗi hạ tầng | Chuyển loại lỗi ở ranh giới nào? |
| **Độ khó của kiểu** | Nhiều tham số `E`, `R`, `S`, `A`; inference khó | Kiểu nào nên đặt alias hoặc tách module? |
| **Kiểm thử** | Cần giả lập thời gian, failure, environment | Có thể kiểm thử phần lõi bằng đầu vào–đầu ra? |
| **Hiệu năng** | Closure, wrapper, Promise, phân bổ bộ nhớ | Phần nào gây chi phí đo được? |

Một pipeline có ba lớp ngữ cảnh không nhất thiết phức tạp gấp ba lần về số dòng code, nhưng có thể làm tăng mạnh **số tình huống phải xác định và kiểm thử**. Điều này thường đáng quan tâm hơn việc tên kiểu dài hay ngắn.

### Đừng đánh đồng wrapper với tác dụng phụ

Một giá trị `Result` thuần khiết không thực hiện I/O; một `Option` thuần khiết cũng vậy. Nhưng `Task` có thể thực thi I/O khi được gọi, `State` có thể diễn tả cập nhật trạng thái thuần khiết hoặc được gắn với mutable state trong triển khai cụ thể. Thêm kiểu wrapper không tự làm chương trình an toàn hoặc thuần khiết.

### Đừng đánh đồng “có Monad” với “đã chạy song song”

`flatMap` thường diễn đạt **phụ thuộc tuần tự**: bước sau cần giá trị bước trước. Các thao tác độc lập có thể kết hợp bằng Applicative hoặc cơ chế concurrent phù hợp, nhưng mọi thứ phụ thuộc **ngữ nghĩa thực thi của kiểu hiệu ứng**, không do tên `Monad` hay `Applicative` tự quyết định.

### Đừng đánh đồng Promise rejection với `Result.err`

Chữ ký `Promise<Result<E, A>>` không ngăn được rejected Promise tại runtime. Cách làm an toàn thường là **đổi lỗi không mong muốn sang một kiểu lỗi có ý nghĩa** ở ranh giới I/O khi phù hợp, đồng thời không che giấu lỗi lập trình nghiêm trọng bằng những mã lỗi nghiệp vụ vô nghĩa.

## 11. Monad laws vẫn cần đúng khi ghép ngữ cảnh

Một cách tổ chức `flatMap` có ích là vì các quy tắc đại số cho phép suy luận về các phép tính được ghép. Ba luật Monad thường được viết:

Với `pure`/`of` là phép đưa giá trị vào Monad, `m` là một phép tính trong Monad, `f, g` có kiểu phù hợp:

\[
\begin{aligned}
\mathrm{flatMap}(\mathrm{of}(a),f) &= f(a)
&&\text{(đơn vị trái)},\\
\mathrm{flatMap}(m,\mathrm{of}) &= m
&&\text{(đơn vị phải)},\\
\mathrm{flatMap}(\mathrm{flatMap}(m,f),g)
&= \mathrm{flatMap}(m,a\mapsto\mathrm{flatMap}(f(a),g))
&&\text{(kết hợp)}.
\end{aligned}
\]

Các phép bằng nhau được hiểu theo **ngữ nghĩa của Monad** và quan hệ tương đương thích hợp; với một ngữ cảnh có I/O, việc kiểm tra luật cần xét cả các tác dụng phụ được mô hình hóa, không chỉ so sánh tham chiếu object.

**Transformer phải bảo toàn luật** trong ngữ nghĩa của lớp kết hợp, chứ không chỉ trả về đúng kiểu TypeScript. Nếu viết helper tùy ý ghi log, chạy lại tác vụ hoặc bỏ qua lỗi theo cách khác nhau giữa hai vế, ta có thể phá vỡ tính tương đương mong đợi. Khi chọn một thư viện FP thực tế, nên xem phần tài liệu về luật, các kiểu hiệu ứng và hợp đồng thực thi của thư viện.

### Kiểm tra ý nghĩa của luật bằng `Result`

Ví dụ đơn vị trái:

```ts
const plusOne = (
  x: number,
): Result<string, number> => ok<string, number>(x + 1);

const left = flatMapResult(
  ok<string, number>(4),
  plusOne,
);

const right = plusOne(4);

// Cả left và right tương đương về giá trị:
// { tag: 'ok', value: 5 }
```

Một phép kiểm tra trên vài giá trị **không phải chứng minh** tất cả các luật; nhưng nó giúp phát hiện lỗi khi tự viết một helper. Những hàm callback dùng trong phép kiểm tra nên thuần khiết để không vô tình so sánh các luồng hiệu ứng khác nhau.

## 12. Lựa chọn giữa transformer, kiểu chuyên dụng và ranh giới tường minh

Không có một phương án đúng cho mọi hệ thống. Có thể dùng bảng sau để quyết định:

| Tình huống | Gợi ý |
| --- | --- |
| Hai bước đơn giản, một lỗi và một lời gọi mạng | `async`/`await` + `Result` tường minh có thể dễ đọc nhất |
| Nhiều bước liên tiếp cùng kiểu `TaskResult<E, A>` | Một `flatMapTaskResult`/`mapTaskResult` chuẩn có thể giảm lặp logic lỗi |
| Nhiều hàm chia sẻ môi trường cấu hình | Truyền dependency tường minh; cân nhắc `Reader`/`ReaderTaskEither` nếu lợi ích rõ |
| Nhiều đường đi của trạng thái và lỗi | Xem xét thứ tự `StateT`/`ExceptT`, hoặc mô hình hóa transaction rõ ràng |
| Kiểm tra nhiều trường độc lập cần nhiều lỗi | Applicative `Validation` phù hợp hơn `flatMap` fail-fast |
| Cần thu thập kết quả của nhiều tác vụ độc lập | `traverse`/`sequence` hoặc điều phối Promise có chính sách concurrency tường minh |
| Pipeline rất nhiều transformer khó debug | Tách lớp theo trách nhiệm, chuẩn hóa kiểu lỗi, đơn giản hóa ở ranh giới |

Các quy tắc thiết kế đáng cân nhắc:

1. **Mô hình hóa một loại “không có kết quả” bằng một ý nghĩa rõ ràng.** Ví dụ `None` = “không tìm thấy”, không đồng thời = “hạ tầng lỗi”.
2. **Đặt các hiệu ứng tại ranh giới.** Đọc mạng, ghi file, clock, random, log và database nên được tiêm qua giao diện có thể kiểm thử; các phép biến đổi thuần khiết nằm ở phần lõi.
3. **Sử dụng alias kiểu theo ngôn ngữ nghiệp vụ.** `TaskResult<QuoteError, Quote>` dễ hiểu hơn kiểu generic lồng bốn tầng không giải thích.
4. **Giảm số loại lỗi rải rác.** Phân loại và chuyển đổi lỗi tại ranh giới để pipeline không phải ghép nhiều loại `E` tùy tiện.
5. **Không che giấu nguồn khởi động tác vụ.** Thunk `() => Promise<...>` có ngữ nghĩa khác một Promise đã bắt đầu; chọn một cách nhất quán.
6. **Thiết kế chính sách tác dụng phụ.** Xác định retry, timeout, cancellation, resource cleanup, idempotency, transaction và observability độc lập với việc đã có `flatMap` hay chưa.
7. **Đo hiệu năng trước khi tối ưu.** Một số wrapper gây thêm cấp phát closure hoặc Promise, nhưng chi phí thực tế còn phụ thuộc workload; không nên từ chối cấu trúc rõ ràng chỉ vì giả định không được kiểm chứng.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Ghép hai Monad bất kỳ sẽ luôn được Monad mới.” | Không tự động; cần cách tương tác giữa các lớp có luật và ngữ nghĩa phù hợp. |
| “`map` đủ để nối một phép tính trả `Result` vào `Result`.” | `map` tạo `Result<E, Result<E, B>>`; muốn nối tuyến tính thường cần `flatMap`. |
| “`Result<Option<A>,E>` tương đương hoàn toàn `Option<Result<E,A>>`.” | Thứ tự lớp thể hiện cách phân loại lỗi và thiếu dữ liệu, không thể đổi tùy ý. |
| “`Promise<Result<E,A>>` không bao giờ rejected.” | TypeScript không chặn ngoại lệ hoặc Promise rejection ở runtime. |
| “`None` cũng chỉ là một loại lỗi.” | `None` có thể là kết quả thành công hợp lệ của truy vấn; chính sách nghiệp vụ cần phân biệt. |
| “Thêm transformer sẽ tự xử lý retry, timeout, hủy tác vụ.” | Các chính sách này cần cơ chế cụ thể tại lớp I/O/runtime. |
| “Các transformer đổi vị trí cho nhau tùy ý.” | Thứ tự State/Error có thể thay đổi việc giữ trạng thái khi thất bại. |
| “Monad cấm chạy song song.” | Monad mô tả phụ thuộc động; các phần độc lập vẫn có thể điều phối đồng thời nếu ngữ nghĩa cho phép. |
| “Càng nhiều hiệu ứng gộp trong một kiểu thì càng tốt.” | Mỗi lớp thêm nghĩa vụ hiểu, kiểm thử, gỡ lỗi và bảo trì; chọn lớp phù hợp nhu cầu. |
| “Dùng `flatMap` là mọi callback tự trở thành pure.” | Callback vẫn có thể đọc trạng thái mutable hoặc tạo tác dụng phụ, tùy ngữ cảnh. |

## 14. Bài tập tự luyện

### Bài 1 — chọn `map` hay `flatMap`

Cho `parseInteger: string -> Result<ErrorCode, number>` và `requirePositive: number -> Result<ErrorCode, number>`. Khi muốn nối hai kiểm tra mà không giữ `Result` lồng nhau, chọn `mapResult` hay `flatMapResult`?

**Đáp án:** `flatMapResult`. Nếu dùng `mapResult(parseInteger(raw), requirePositive)`, giá trị thành công có kiểu `Result<ErrorCode, number>` và toàn biểu thức có thể thành `Result<ErrorCode, Result<ErrorCode, number>>`.

### Bài 2 — phân biệt lỗi với không tìm thấy

Một tác vụ có kiểu `TaskResult<DomainError, Option<User>>`. Hãy phân biệt ba kết quả: `err(DB_UNAVAILABLE)`, `ok(none)` và `ok(some(user))`.

**Đáp án:** lỗi kho dữ liệu; truy vấn hợp lệ nhưng không có người dùng; truy vấn thành công và có người dùng. Nếu Task chứa Promise rejected, đó còn là đường thất bại runtime ngoài ba kết quả `Result` nói trên.

### Bài 3 — thứ tự State và Error

Với `S -> Either<E, (A,S)>` và `S -> (Either<E,A>, S)`, cách nào vẫn trả lại trạng thái trong giá trị trả về nếu phép tính báo lỗi?

**Đáp án:** dạng **thứ hai**. Dạng thứ nhất trả `Left(error)` mà không chứa `S` mới; dạng thứ hai luôn trả một `S` cùng với `Either<E,A>`.

### Bài 4 — thất bại trong `traverseResult`

Với `['1', '2', 'bad', '4']`, `traverseResult(items, parseInteger)` sẽ gọi `parseInteger` cho bao nhiêu phần tử và trả gì?

**Đáp án:** gọi cho **ba** phần tử đầu, dừng tại `'bad'`, trả `err('NOT_INTEGER')`; không gọi callback cho `'4'`. Đây là chính sách fail-fast của triển khai đã chọn.

### Bài 5 — khi nào cần đồng thời?

Một dịch vụ cần tải địa chỉ khách hàng từ ID, rồi tải chi phí giao hàng theo địa chỉ ấy. Có nên bắt đầu cả hai bằng `Promise.all` không?

**Đáp án:** không thể bắt đầu lời gọi chi phí giao hàng bằng địa chỉ chưa biết. Cần lấy địa chỉ trước, rồi mới tạo lời gọi sau. Nếu còn một truy vấn độc lập khác, ta có thể điều phối phần độc lập đó đồng thời khi an toàn về hiệu ứng và tài nguyên.

### Bài 6 — đánh giá chi phí trừu tượng hóa

Một endpoint chỉ gồm hai bước bất đồng bộ, nhưng dự án định dùng `ReaderT` + `StateT` + `ExceptT` + `WriterT` cho cả endpoint. Hãy nêu ít nhất ba câu hỏi cần trả lời trước khi chấp nhận thiết kế.

**Gợi ý đáp án:** Có thật sự cần truyền trạng thái qua các bước không? Log/tích lũy `Writer` có phù hợp với logging runtime hay chỉ là dữ liệu? Lỗi có cần giữ trạng thái khi thất bại không? Môi trường `Reader` có lợi hơn truyền dependencies tường minh không? Nhóm có thư viện, kiểm thử luật và kinh nghiệm vận hành không? Cách viết `async`/`await` + `Result` có đủ rõ và dễ bảo trì hơn không?

## 15. Checklist khi gặp một kiểu ngữ cảnh lồng nhau

Khi đọc một kiểu phức tạp như `Reader<R, TaskResult<E, Option<A>>>`, đừng cố “giải mã cả kiểu” chỉ trong một bước. Hãy đi theo thứ tự:

1. **Đọc từ ngoài vào trong:** cần môi trường `R`, từ đó tạo tác vụ; tác vụ có thể lỗi `E`; nếu thành công có thể có hoặc không có `A`.
2. **Liệt kê các nhánh kết quả:** giá trị có mặt, không có giá trị, lỗi có kiểu, Promise rejected, chưa hoàn tất hoặc bị hủy.
3. **Xác định phụ thuộc động:** bước nào cần kết quả của bước trước để chọn thao tác hoặc xác định đối số?
4. **Chọn đúng phép kết hợp:** `map` để biến giá trị bên trong; `flatMap` để nối phép tính cùng ngữ cảnh; `traverse` để gom nhiều phép tính; Applicative khi cấu trúc độc lập đã biết trước.
5. **Kiểm tra thứ tự lớp và hiệu ứng:** khi có `State`, `Writer`, `Error` hoặc I/O, đặt lớp nào ngoài lớp nào có thể đổi ngữ nghĩa thất bại.
6. **Làm rõ runtime:** khi nào Promise được khởi động, ai chịu trách nhiệm retry/timeout/cancellation, tài nguyên nào phải được giải phóng?
7. **Đánh giá độ phức tạp có đáng không:** ngữ cảnh bổ sung có giải quyết vấn đề thật hay chỉ khiến code khó đọc và khó kiểm thử?

**Kết luận:** Monad giúp nối những phép tính phụ thuộc giá trị mà không phải mở rồi đóng thủ công cùng một ngữ cảnh ở mọi bước. Khi **nhiều** ngữ cảnh cùng xuất hiện, lợi ích ấy đi kèm việc phải hiểu rõ **thứ tự, kiểu lỗi, khả năng thiếu dữ liệu, tác dụng phụ và ngữ nghĩa thực thi**. Thiết kế tốt không phải thiết kế dùng nhiều Monad nhất, mà là thiết kế mô hình hóa đúng các trường hợp, giúp ranh giới hiệu ứng rõ ràng và giữ độ phức tạp ở mức mà nhóm có thể kiểm chứng, bảo trì.
