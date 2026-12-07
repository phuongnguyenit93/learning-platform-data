# Tránh nuốt lỗi hoặc biến mọi thất bại thành giá trị thiếu

Trong lập trình hàm (*functional programming*), một ưu điểm của các kiểu như `Option`/`Maybe` và `Result`/`Either` là làm cho **những khả năng khác nhau của một phép tính** hiện rõ trong chữ ký hàm. Tuy nhiên, chỉ đưa `null`, `undefined` hay `Option.none` vào chương trình chưa đủ để xử lý lỗi đúng. Nếu mọi thứ — không tìm thấy dữ liệu, sai định dạng, mất mạng, không có quyền, hủy yêu cầu — đều được chuyển thành “không có giá trị”, chương trình sẽ **đánh mất lý do thất bại**. Hậu quả là giao diện, dịch vụ và người vận hành khó biết điều gì cần sửa, retry hay báo lỗi.

Bài học thuộc chương **Lỗi và giá trị thiếu**, đặt trọng tâm vào nguyên tắc: **giá trị thiếu là một trạng thái nghiệp vụ có nghĩa; lỗi là thông tin về việc một phép tính không hoàn tất đúng hợp đồng**. Chúng có thể cùng xuất hiện trong một hệ thống, nhưng không nên bị đồng nhất bằng một `catch` rộng rồi trả `null`. Chúng ta sẽ dùng các ví dụ TypeScript để mô hình hóa cách phân biệt, xử lý và kết hợp kết quả mà vẫn tôn trọng tính thuần khiết, dữ liệu bất biến và ranh giới tác dụng phụ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **không có dữ liệu hợp lệ** với **lỗi**, **ngoại lệ**, **Promise rejection** và **hủy thao tác**.
2. Nhận ra những cách **nuốt lỗi** phổ biến: `catch {}`, `catch { return null; }`, `catch { return [] }`, `.catch(() => undefined)` và giá trị mặc định che giấu lỗi.
3. Chọn có cơ sở giữa `Option<T>`, `Result<E, T>`, `Result<E, Option<T>>` và một tác vụ bất đồng bộ chứa kết quả có kiểu.
4. Chuyển lỗi kỹ thuật thành lỗi ứng dụng tại **ranh giới I/O** mà không đánh mất thông tin cần chẩn đoán hoặc tiết lộ dữ liệu nhạy cảm.
5. Kết hợp các phép tính bằng `map`, `flatMap` và xử lý lỗi có chủ đích, không đưa tất cả thất bại vào nhánh thiếu dữ liệu.
6. Thiết kế kiểm thử cho từng nhánh: thành công, không tìm thấy, đầu vào sai, không có quyền, dịch vụ hỏng, phản hồi không hợp lệ và hủy yêu cầu.
7. Đánh giá các đánh đổi khi sử dụng lỗi có kiểu, ngoại lệ, logging, retry và giá trị thay thế trong phần mềm thực tế.

## 1. Bốn tình huống trông giống nhau ở giao diện nhưng khác về ý nghĩa

Giả sử một ứng dụng tìm hồ sơ người dùng theo ID. Màn hình có thể không hiển thị tên người dùng trong bốn tình huống:

1. **Không tìm thấy hồ sơ:** truy vấn chạy đúng, kho dữ liệu xác nhận không có bản ghi tương ứng.
2. **ID không hợp lệ:** đầu vào không đúng quy tắc, nên không thể thực hiện truy vấn hợp lệ.
3. **Dịch vụ gặp sự cố:** kết nối bị từ chối, timeout, lỗi xác thực, HTTP 500 hoặc kho dữ liệu ngừng hoạt động.
4. **Yêu cầu bị hủy:** người dùng chuyển trang, thao tác bị hủy để tránh xử lý kết quả cũ.

Cả bốn đều có thể dẫn đến “chưa có hồ sơ để hiển thị”, nhưng **hành động phù hợp** khác nhau:

| Tình huống | Ý nghĩa | Cách xử lý thường hợp lý |
| --- | --- | --- |
| Không tìm thấy | Kết quả tìm kiếm hợp lệ nhưng không có phần tử | Hiển thị “Không tìm thấy”, có thể cho phép tạo mới |
| Đầu vào sai | Không thể giải thích hoặc chấp nhận yêu cầu | Hiển thị thông báo xác thực, yêu cầu sửa dữ liệu |
| Mất mạng/dịch vụ lỗi | Không thể xác định kết quả thật | Hiển thị lỗi tạm thời, cho retry khi an toàn |
| Không có quyền | Người gọi không được phép truy cập | Yêu cầu xác thực/cấp quyền, không suy ra bản ghi không tồn tại |
| Đã hủy | Không còn cần kết quả của tác vụ | Không coi là “không tìm thấy”; dọn dẹp/không cập nhật giao diện cũ |

Nếu mọi trường hợp trả về `null`, người gọi không biết nên thông báo “chưa có”, “hãy sửa ID” hay “thử lại”. Việc lược bỏ ý nghĩa này có thể gây **âm thầm sai dữ liệu**, không chỉ làm thông báo lỗi kém thân thiện.

Nguyên tắc cốt lõi:

> **Không tìm thấy** chỉ nên là giá trị thiếu khi một phép tìm kiếm đã hoàn thành hợp lệ và hợp đồng nghiệp vụ xem “không có phần tử” là kết quả bình thường. **Không thể tìm kiếm thành công** là một trạng thái khác.

## 2. “Nuốt lỗi” là gì và vì sao nguy hiểm?

*Swallowing errors* nghĩa là bắt hoặc nhận biết một thất bại rồi **không đưa thông tin hoặc chính sách xử lý phù hợp ra ngoài**. Đôi khi chương trình tiếp tục như thể thao tác đã thành công hoặc như thể dữ liệu chắc chắn không tồn tại.

### 2.1. Nuốt lỗi bằng `catch` trả `null`

```ts
type User = Readonly<{ id: string; displayName: string }>;

async function findUserBad(id: string): Promise<User | null> {
  try {
    return await queryUserFromDatabase(id);
  } catch {
    return null;
  }
}
```

Đoạn code giả định `queryUserFromDatabase` là hàm truy vấn do ứng dụng cung cấp. Vấn đề là `null` có thể xuất hiện khi **truy vấn đúng nhưng không có bản ghi** hoặc khi **kho dữ liệu ném lỗi**. Hai sự kiện bị trộn thành một.

Ở tầng gọi:

```ts
const user = await findUserBad('user-42');

if (user === null) {
  // Không thể biết: không có hồ sơ hay hệ thống đang hỏng?
  showEmptyState();
}
```

Nếu cơ sở dữ liệu ngừng hoạt động, ứng dụng có thể hiển thị “Không tìm thấy” và người dùng bị dẫn tới thao tác tạo lại hồ sơ vốn đã tồn tại.

### 2.2. Nuốt lỗi bằng mảng rỗng hoặc giá trị mặc định

```ts
async function loadOrdersBad(): Promise<readonly Order[]> {
  try {
    return await fetchOrders();
  } catch {
    return []; // Không phân biệt "không có đơn" với "không tải được".
  }
}
```

Đặc biệt với báo cáo, số liệu và dữ liệu tài chính, `[]` có thể làm phép `reduce` trả tổng `0`. Khi đó “không thể tải số liệu” bị diễn giải thành “doanh thu bằng 0”, một kết luận nghiệp vụ sai.

Các cách viết đáng cảnh giác:

```ts
// Nuốt lỗi hoàn toàn:
try {
  await saveRecord(record);
} catch {
  // Không có xử lý gì.
}

// Trả về giá trị thiếu dù lỗi là mất kết nối:
const value = await loadValue().catch(() => undefined);

// Ẩn đường lỗi bằng một tập hợp rỗng:
const records = await loadRecords().catch(() => []);
```

Đôi khi bỏ qua một lỗi là **chính sách được phép**, ví dụ một công việc phụ không quan trọng thất bại nhưng giao dịch chính vẫn tiếp tục. Tuy nhiên, khi ấy cần diễn đạt rõ **tác vụ nào được phép bỏ qua, vì sao, kết quả phụ có bị ảnh hưởng không, và có cần quan sát lỗi để vận hành không**. `catch` rỗng không thể hiện chính sách đó.

### 2.3. “Có fallback” không đồng nghĩa “đã xử lý đúng lỗi”

Một fallback có thể hợp lý khi thất bại đã được **phân loại**:

- Dùng cấu hình mặc định khi trường cấu hình **không được cung cấp**.
- Dùng ảnh đại diện thay thế khi **không có ảnh** theo hợp đồng dữ liệu.
- Dùng dữ liệu cache khi dịch vụ tạm thời không truy cập được **nếu** ứng dụng chấp nhận dữ liệu cũ và có chính sách TTL, cảnh báo, giám sát.

Ngược lại, tự động dùng `0` cho mọi lỗi đọc số dư, dùng `[]` cho mọi lỗi kiểm kê hoặc dùng `null` cho mọi lỗi phân quyền có thể che giấu sự cố nghiêm trọng. Fallback là **quyết định nghiệp vụ**, không phải phép biến đổi lỗi thành giá trị thiếu một cách mặc định.

## 3. Option và Result biểu diễn hai loại thông tin khác nhau

`Option<T>` (còn gọi là `Maybe<T>`) mô hình hóa **có hoặc không có một giá trị `T`**:

```ts
type Option<T> =
  | Readonly<{ tag: 'some'; value: T }>
  | Readonly<{ tag: 'none' }>;

const some = <T>(value: T): Option<T> => ({
  tag: 'some',
  value,
});

const none = <T>(): Option<T> => ({ tag: 'none' });
```

`Result<E, T>` (cũng thường gọi là `Either<E, T>`) mô hình hóa **thành công hoặc thất bại có thông tin lỗi**:

```ts
type Result<E, T> =
  | Readonly<{ tag: 'ok'; value: T }>
  | Readonly<{ tag: 'err'; error: E }>;

const ok = <E, T>(value: T): Result<E, T> => ({
  tag: 'ok',
  value,
});

const err = <E, T>(error: E): Result<E, T> => ({
  tag: 'err',
  error,
});
```

Khi cả lỗi và giá trị thiếu đều có ý nghĩa riêng, ta có thể kết hợp:

```ts
type Lookup<E, T> = Result<E, Option<T>>;

const found: Lookup<string, User> =
  ok<string, Option<User>>(some({ id: '42', displayName: 'An' }));

const missing: Lookup<string, User> =
  ok<string, Option<User>>(none());

const failed: Lookup<string, User> =
  err<string, Option<User>>('Dịch vụ không phản hồi');
```

Ba kết quả trên có ý nghĩa khác nhau và đều được thể hiện trong kiểu:

```text
Result<E, Option<T>>
       |
       +--- err(error)         -> không thực hiện thành công
       |
       +--- ok(none)           -> thành công, không có bản ghi
       |
       +--- ok(some(value))    -> thành công, có bản ghi
```

Không nên máy móc dùng `Result<Option<T>>` ở mọi nơi. Nếu một hàm thuần khiết tìm phần tử trong danh sách đã có và không thể gặp lỗi theo hợp đồng, `Option<T>` là đủ. Nếu một phép parse **bắt buộc** có kết quả hợp lệ hoặc trả lỗi giải thích, `Result<ParseError, T>` thường rõ hơn.

| Bài toán | Kiểu đầu ra thường phù hợp | Vì sao? |
| --- | --- | --- |
| Lấy phần tử đầu tiên của danh sách | `Option<T>` | Danh sách rỗng là trạng thái bình thường |
| Parse số nguyên từ chuỗi bắt buộc | `Result<ParseError, number>` | Sai định dạng cần thông báo lý do |
| Tìm bản ghi qua dịch vụ có thể lỗi | `Result<LookupError, Option<T>>` | Phân biệt lỗi truy vấn và không có bản ghi |
| Gửi yêu cầu bất đồng bộ có thể lỗi | `Promise<Result<E, T>>` hoặc `TaskResult<E, T>` | Thể hiện bất đồng bộ và lỗi có kiểu |
| Kiểm tra nhiều trường biểu mẫu độc lập | `Validation<Errors, T>` | Có thể cần thu thập nhiều lỗi một lần |

**Điều kiện quan trọng:** kiểu `Option` diễn đạt **không có giá trị**, không mô tả được nguyên nhân thất bại. Nếu phải phân biệt lý do, đừng dùng `none` thay cho `err`.

## 4. Thiết kế quy tắc: khi nào thiếu dữ liệu là hợp lệ?

Không có câu trả lời duy nhất cho mọi nghiệp vụ. Hãy xét nơi giá trị đến từ đâu và hợp đồng cụ thể của nó.

### 4.1. Trường tùy chọn trong dữ liệu đầu vào

Ví dụ: trường `age` có thể không được cung cấp; nhưng nếu đã được cung cấp thì phải là một số nguyên hợp lệ. Ta **không** nên biến mọi giá trị nhập sai thành `none`.

```ts
type FieldError = Readonly<{
  field: 'age';
  message: string;
}>;

function decodeOptionalAge(
  raw: unknown,
): Result<FieldError, Option<number>> {
  if (raw === null || raw === undefined) {
    return ok<FieldError, Option<number>>(none());
  }

  if (
    typeof raw !== 'number' ||
    !Number.isInteger(raw) ||
    raw < 0 ||
    raw > 130
  ) {
    return err<FieldError, Option<number>>({
      field: 'age',
      message: 'Tuổi phải là số nguyên từ 0 đến 130',
    });
  }

  return ok<FieldError, Option<number>>(some(raw));
}

decodeOptionalAge(undefined); // { tag: 'ok', value: { tag: 'none' } }
decodeOptionalAge(0);         // { tag: 'ok', value: { tag: 'some', value: 0 } }
decodeOptionalAge('18');      // { tag: 'err', error: {...} }
```

Ở đây `undefined`/`null` được **hợp đồng đầu vào** cho phép đại diện cho dữ liệu không cung cấp. Chuỗi `'18'` không phải số theo hợp đồng này nên được báo lỗi; nếu hệ thống muốn chấp nhận chuỗi số, phải định nghĩa một phép parse rõ ràng thay vì bỏ qua lỗi.

### 4.2. Tìm kiếm trên một tập hợp đã có

```ts
type Product = Readonly<{
  sku: string;
  title: string;
}>;

function findProduct(
  products: readonly Product[],
  sku: string,
): Option<Product> {
  const found = products.find((product) => product.sku === sku);
  return found === undefined ? none() : some(found);
}
```

Nếu đầu vào là mảng đã có, hợp lệ và `sku` là tên định danh được phép tra, tình huống không tìm thấy được biểu diễn tự nhiên bằng `none`. **Không có thao tác I/O** để thất bại do mất mạng. Đây là trường hợp sử dụng `Option` đúng mục đích.

### 4.3. Tìm kiếm qua một dịch vụ

Hàm có thể trả:

```ts
type FindUser = (
  id: string,
) => Promise<Result<LookupError, Option<User>>>;
```

Đây là một giao diện mô tả **ba điều**: cần chờ kết quả; có thể có lỗi; và khi thành công có thể không có người dùng. Các kiểu lồng nhau chỉ hữu ích nếu mỗi lớp mang một ý nghĩa rõ ràng như vậy.

## 5. Không dùng `catch` như máy xóa thông tin lỗi

Trong TypeScript/JavaScript, một `catch` có thể bắt cả ngoại lệ được ném bằng `throw` và Promise bị rejected khi được `await`. Giá trị bắt được nên được xem là `unknown`: không thể giả định nó luôn là `Error`.

```ts
function describeUnknownError(error: unknown): string {
  if (error instanceof Error) return error.message;
  if (typeof error === 'string') return error;
  return 'Lỗi không xác định';
}
```

Hàm này chỉ minh họa cách **kiểm tra loại dữ liệu** trước khi sử dụng. Trong hệ thống thực tế, thông báo lỗi thô có thể chứa URL nội bộ, dữ liệu nhạy cảm hoặc chi tiết triển khai; không nên đưa `error.message` trực tiếp cho người dùng cuối nếu chưa có chính sách hiển thị.

### 5.1. Bắt lỗi ở nơi có thể ra quyết định

Một nguyên tắc thực tế: chỉ bắt ngoại lệ tại lớp thực sự biết **cách diễn giải** và **cách xử lý**.

- Lớp gọi cơ sở dữ liệu có thể phân loại lỗi kết nối, timeout hoặc ràng buộc dữ liệu thành các mã lỗi ứng dụng.
- Lớp nghiệp vụ biết trường hợp nào được retry, trường hợp nào là lỗi người dùng, trường hợp nào yêu cầu dừng.
- Lớp HTTP/UI biết cách chuyển lỗi đã phân loại thành status, thông báo và hướng dẫn tiếp theo.

Nếu lớp thấp nhất không biết ý nghĩa lỗi, nó có thể **cho ngoại lệ truyền lên** hoặc bọc bằng lỗi có thông tin nguyên nhân — không nên tự trả `none` chỉ vì muốn giữ chữ ký hàm “đơn giản”.

### 5.2. Phân loại lỗi có kiểu

Ví dụ dùng một hợp lỗi `LookupError`:

```ts
type LookupError =
  | Readonly<{ kind: 'transport'; cause: unknown }>
  | Readonly<{ kind: 'cancelled' }>
  | Readonly<{ kind: 'unauthorized'; status: 401 | 403 }>
  | Readonly<{ kind: 'service'; status: number }>
  | Readonly<{ kind: 'invalid-response'; reason: string; cause?: unknown }>;
```

Đây là **discriminated union**: trường `kind` giúp người gọi phân biệt và xử lý từng tình huống. `cause` có kiểu `unknown` để giữ thông tin nguyên nhân kỹ thuật ở phạm vi nội bộ. Không nên tuần tự hóa nguyên vẹn `cause` vào phản hồi công khai; cần cơ chế ghi log an toàn và chính sách ẩn thông tin nhạy cảm.

Không bắt buộc mã lỗi nào cũng cần một class kế thừa `Error`. Dùng union dạng dữ liệu có thể giúp các hàm thuần khiết dễ pattern matching. Ngoại lệ vẫn phù hợp ở các lớp runtime, thư viện, hoặc những điều kiện không nằm trong đường đi nghiệp vụ dự kiến.

## 6. Ví dụ ranh giới I/O: phân biệt HTTP 404, lỗi HTTP và lỗi mạng

Giả định endpoint `GET /api/users/{id}` có hợp đồng rõ:

- `200` kèm JSON người dùng hợp lệ → có người dùng.
- `404` → **người dùng không tồn tại** (không phải lỗi routing trong hợp đồng endpoint này).
- `401`/`403` → không có quyền.
- Các mã thất bại khác → lỗi dịch vụ hoặc giao thức.
- Yêu cầu bị hủy → sự kiện hủy có kiểu riêng.

Nếu API khác dùng `404` cho lỗi định tuyến hoặc không cam kết “không có bản ghi”, không được áp đặt quy tắc trên một cách máy móc.

Đầu tiên định nghĩa các kiểm tra dữ liệu runtime:

```ts
type User = Readonly<{
  id: string;
  displayName: string;
}>;

function isUser(data: unknown): data is User {
  if (typeof data !== 'object' || data === null) return false;

  const obj = data as Record<string, unknown>;
  return (
    typeof obj.id === 'string' &&
    typeof obj.displayName === 'string'
  );
}

function isAbortError(error: unknown): boolean {
  return (
    typeof error === 'object' &&
    error !== null &&
    'name' in error &&
    (error as { name?: unknown }).name === 'AbortError'
  );
}
```

Tiếp theo, hiện thực một hàm tra cứu được **tiêm dependency** gọi HTTP để dễ kiểm thử:

```ts
type FetchUser = (url: string) => Promise<Response>;

async function findUserHttp(
  id: string,
  fetchUser: FetchUser,
): Promise<Result<LookupError, Option<User>>> {
  let response: Response;

  try {
    response = await fetchUser('/api/users/' + encodeURIComponent(id));
  } catch (cause: unknown) {
    if (isAbortError(cause)) {
      return err<LookupError, Option<User>>({ kind: 'cancelled' });
    }
    return err<LookupError, Option<User>>({
      kind: 'transport',
      cause,
    });
  }

  // 404 chỉ là "không tìm thấy" nếu hợp đồng API xác nhận điều đó.
  if (response.status === 404) {
    return ok<LookupError, Option<User>>(none());
  }

  if (response.status === 401 || response.status === 403) {
    return err<LookupError, Option<User>>({
      kind: 'unauthorized',
      status: response.status,
    });
  }

  if (!response.ok) {
    return err<LookupError, Option<User>>({
      kind: 'service',
      status: response.status,
    });
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch (cause: unknown) {
    if (isAbortError(cause)) {
      return err<LookupError, Option<User>>({ kind: 'cancelled' });
    }
    return err<LookupError, Option<User>>({
      kind: 'invalid-response',
      reason: 'Không đọc được JSON hợp lệ',
      cause,
    });
  }

  if (!isUser(body)) {
    return err<LookupError, Option<User>>({
      kind: 'invalid-response',
      reason: 'Thiếu trường hoặc sai kiểu dữ liệu người dùng',
    });
  }

  return ok<LookupError, Option<User>>(some(body));
}
```

Hàm này không dùng `catch` để chuyển tất cả lỗi thành `none`. Nó **chuyển lỗi tại ranh giới** thành các nhánh có kiểu, đồng thời chỉ trả `none` khi HTTP 404 **theo hợp đồng** được hiểu là không tồn tại.

Một vài lưu ý quan trọng:

1. **`fetch` không tự reject vì HTTP 404/500**. Nó thường hoàn tất thành công với đối tượng `Response`, nên phải kiểm tra `response.status` hoặc `response.ok`. Nó có thể reject do lỗi mạng hoặc bị hủy.
2. **`response.json()` có thể thất bại** vì nội dung không phải JSON hợp lệ hoặc lỗi khi đọc body. Dữ liệu parse được vẫn có thể **không đúng schema**, nên kiểm tra runtime là việc riêng.
3. **Bị hủy không phải “không tìm thấy”**. Ví dụ chọn mô hình hóa `cancelled` thành một biến thể lỗi để người gọi không nhầm; một ứng dụng khác có thể cho `AbortError` truyền lên như cơ chế điều khiển riêng.
4. **HTTP 204** không mang body. Nếu API hợp đồng cho phép 204, phải định nghĩa riêng ý nghĩa trước khi gọi `response.json()`; ví dụ trên giả định 200 kèm JSON.
5. **`cause` là dữ liệu kỹ thuật nội bộ**. Đừng đưa trực tiếp nó vào thông báo hoặc log không kiểm soát; hãy dùng mã lỗi, ID tương quan và thông tin đã được lọc.

Hàm ở trên minh họa **cách phân loại kết quả**, không phải thư viện client HTTP hoàn chỉnh. Tùy ứng dụng có thể cần timeout, retry, refresh token, tracing và bảo vệ dữ liệu nhạy cảm tại cùng ranh giới.

## 7. Xử lý kết quả mà không đánh mất ý nghĩa

Một hàm chuyển kết quả tra cứu thành trạng thái giao diện có thể được viết theo hai tầng: **xử lý Result trước**, sau đó xử lý **Option** trong nhánh thành công.

```ts
type UserView =
  | Readonly<{ tag: 'ready'; name: string }>
  | Readonly<{ tag: 'missing'; message: string }>
  | Readonly<{ tag: 'error'; message: string }>
  | Readonly<{ tag: 'cancelled' }>;

function assertNever(value: never): never {
  throw new Error('Biến thể chưa được xử lý: ' + String(value));
}

function toUserView(
  result: Result<LookupError, Option<User>>,
): UserView {
  if (result.tag === 'ok') {
    if (result.value.tag === 'none') {
      return { tag: 'missing', message: 'Không tìm thấy người dùng' };
    }
    return {
      tag: 'ready',
      name: result.value.value.displayName,
    };
  }

  switch (result.error.kind) {
    case 'cancelled':
      return { tag: 'cancelled' };
    case 'unauthorized':
      return { tag: 'error', message: 'Không có quyền truy cập' };
    case 'transport':
    case 'service':
      return {
        tag: 'error',
        message: 'Không thể tải hồ sơ. Vui lòng thử lại.',
      };
    case 'invalid-response':
      return {
        tag: 'error',
        message: 'Dữ liệu trả về không hợp lệ.',
      };
    default:
      return assertNever(result.error);
  }
}
```

`toUserView` là **pure function** với đầu vào đã được cấu trúc thành dữ liệu bất biến: cùng một kết quả tạo cùng trạng thái giao diện, không cần gọi mạng. Các tác dụng phụ như hiển thị toast, cập nhật giao diện và ghi log được thực hiện ở lớp bên ngoài.

Ưu điểm của `switch` trên `kind` là khi thêm một mã lỗi mới, kiểm tra kiểu `never` có thể giúp phát hiện vị trí chưa xử lý (với cấu hình TypeScript thích hợp). Không nên thay `default` bằng một nhánh trả “Không tìm thấy” cho mọi lỗi chưa biết.

### Cẩn thận với từ “không thể tải”

Nếu giao diện đang cần phân biệt “không có quyền”, “không có dữ liệu” và “thất bại tạm thời”, thông điệp **phải được dẫn xuất từ trạng thái có kiểu**, không dựa vào `if (!user)` khi mọi tình huống đã bị ép thành `null`.

## 8. `map` và `flatMap` giúp duy trì kênh lỗi

Thay vì bắt lỗi ở mọi bước rồi trả `undefined`, ta có thể dùng các hàm ghép trên `Result`:

```ts
function mapResult<E, A, B>(
  result: Result<E, A>,
  transform: (value: A) => B,
): Result<E, B> {
  return result.tag === 'ok'
    ? ok<E, B>(transform(result.value))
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

`mapResult` biến đổi giá trị thành công, giữ lỗi nguyên vẹn. `flatMapResult` nối một bước **có thể thất bại**: nếu bước trước đã lỗi, không gọi bước sau.

Ví dụ nhập số lượng sản phẩm:

```ts
type QuantityError =
  | Readonly<{ code: 'INVALID_NUMBER' }>
  | Readonly<{ code: 'NON_POSITIVE' }>;

function parseQuantity(raw: string): Result<QuantityError, number> {
  const value = Number(raw);

  return raw.trim() !== '' && Number.isSafeInteger(value)
    ? ok<QuantityError, number>(value)
    : err<QuantityError, number>({ code: 'INVALID_NUMBER' });
}

function requirePositive(
  quantity: number,
): Result<QuantityError, number> {
  return quantity > 0
    ? ok<QuantityError, number>(quantity)
    : err<QuantityError, number>({ code: 'NON_POSITIVE' });
}

function parseValidQuantity(
  raw: string,
): Result<QuantityError, number> {
  return flatMapResult(parseQuantity(raw), requirePositive);
}

parseValidQuantity('3');    // { tag: 'ok', value: 3 }
parseValidQuantity('0');    // { tag: 'err', error: { code: 'NON_POSITIVE' } }
parseValidQuantity('abc');  // { tag: 'err', error: { code: 'INVALID_NUMBER' } }
```

Nếu trả `None` cho `'abc'`, ta mất thông tin **người dùng cần nhập đúng kiểu số**. Khi một chuỗi bắt buộc sai định dạng, đó không phải tình huống “trường không được cung cấp” (trừ khi hợp đồng đầu vào cố ý định nghĩa như vậy).

### Giữ nguyên nguyên nhân, chỉ chuyển loại lỗi tại ranh giới

Một hàm chuyển lỗi `E1` sang `E2` có thể hữu ích khi đi từ lỗi hạ tầng sang lỗi nghiệp vụ:

```ts
function mapError<E1, E2, A>(
  result: Result<E1, A>,
  transform: (error: E1) => E2,
): Result<E2, A> {
  return result.tag === 'err'
    ? err<E2, A>(transform(result.error))
    : ok<E2, A>(result.value);
}
```

Việc chuyển loại lỗi nên **bảo toàn thông tin cần thiết** cho hành động tiếp theo. Ví dụ từ lỗi kết nối sang `SERVICE_UNAVAILABLE` là một phép phân loại có thể hợp lý; từ mọi lỗi kết nối sang “hồ sơ không tồn tại” là **sai ngữ nghĩa**.

## 9. Recovery là một quyết định, không phải xóa lỗi

*Recovery* là **xử lý một thất bại đã biết** để chuyển sang cách hoạt động khác có ý nghĩa. Chẳng hạn:

- Khi truy vấn **không tìm thấy** cấu hình tùy chọn, có thể dùng cấu hình mặc định.
- Khi dữ liệu cache hợp lệ nhưng dịch vụ tạm thời lỗi, ứng dụng có thể dùng cache theo chính sách **stale-while-revalidate** hoặc fallback được cho phép.
- Khi xác thực thất bại, yêu cầu người dùng sửa đầu vào hoặc đăng nhập lại.

Nhưng nếu phải biết bản ghi thật sự tồn tại hay không, không thể “recover” lỗi kết nối thành `none`. Recovery đúng cần biết **loại lỗi** và **ngữ cảnh nghiệp vụ**.

Ví dụ về một chính sách retry đơn giản:

```ts
function canRetryLookup(error: LookupError): boolean {
  return (
    error.kind === 'transport' ||
    (error.kind === 'service' && error.status >= 500)
  );
}
```

Đây chỉ là **quy tắc minh họa**: không phải mọi `5xx` đều nên retry ngay; còn cần giới hạn số lần thử, thời gian chờ, backoff, jitter và khả năng quá tải. Một số lỗi mạng thực tế cũng không an toàn để tự retry nếu thao tác đã có **tác dụng phụ không idempotent**. Đối với yêu cầu ghi tiền, tạo đơn hàng hoặc gửi thông báo, phải xác định liệu lần thử trước đã thực hiện một phần hay chưa.

### Ghi nhận lỗi nhưng không lộ dữ liệu nhạy cảm

```ts
type Logger = Readonly<{
  warn: (message: string, context: Readonly<Record<string, unknown>>) => void;
}>;

function reportLookupFailure(
  logger: Logger,
  error: LookupError,
  requestId: string,
): void {
  logger.warn('User lookup failed', {
    requestId,
    kind: error.kind,
    // Không tự đưa token, email, nội dung response hay toàn bộ cause vào log.
  });
}
```

Logging/tracing là tác dụng phụ **có chủ đích** ở lớp điều phối. Dữ liệu lỗi có kiểu giúp chọn trường phù hợp để quan sát mà không đẩy nguyên thông tin thô ra giao diện hoặc nhật ký.

Lưu ý: **ghi log không thay thế việc trả lỗi**. Nếu người gọi phải ra quyết định theo lỗi, hàm vẫn cần trả hoặc ném lỗi đúng hợp đồng. “Đã log rồi nên trả `null`” vẫn có thể làm tầng trên đưa ra hành động sai.

## 10. Giá trị mặc định: phân biệt thiếu dữ liệu và dữ liệu hợp lệ bằng 0

Toán tử `||` và `??` trong JavaScript có ý nghĩa khác nhau:

```ts
const quantity = 0;

quantity || 10; // 10: vì 0 là falsy
quantity ?? 10; // 0: vì 0 không phải null/undefined

const label = '';
label || 'Không có nhãn'; // 'Không có nhãn'
label ?? 'Không có nhãn'; // ''
```

Nếu `0`, `false` hoặc chuỗi rỗng là **giá trị hợp lệ**, dùng `||` để tạo fallback có thể thay đổi dữ liệu sai ý định. `??` chỉ thay thế khi giá trị là `null` hoặc `undefined`.

Tuy vậy, **`??` không tự xử lý lỗi**. Nếu một hàm đã biến mất mạng thành `undefined`:

```ts
const balance = (await loadBalanceBad()) ?? 0;
```

thì phép `??` vẫn che giấu lỗi: chương trình đã đánh mất thông tin ở `loadBalanceBad`. Chỉ nên áp dụng fallback sau khi **đã xác định** trường hợp thiếu dữ liệu là hợp lệ.

### Optional chaining không phải cơ chế xử lý lỗi tổng quát

```ts
const city = user?.address?.city;
```

Phép `?.` giúp truy cập thuộc tính khi một đối tượng có thể `null`/`undefined`, nhưng không xác minh toàn bộ dữ liệu đúng schema, không thay thế xử lý ngoại lệ I/O và không biến phản hồi sai định dạng thành kết quả hợp lệ. Nếu trường `address` là **bắt buộc** theo hợp đồng nhưng lại thiếu, im lặng dùng `undefined` có thể che giấu dữ liệu hỏng.

## 11. Bất đồng bộ: `Promise<Result<E, T>>` vẫn có thể bị rejected

Một chữ ký như:

```ts
type RemoteLookup = (
  id: string,
) => Promise<Result<LookupError, Option<User>>>;
```

giúp **mô hình hóa** lỗi ứng dụng, nhưng **TypeScript không ngăn mã runtime ném ngoại lệ hoặc Promise bị rejected**. Các trường hợp có thể xảy ra:

```text
Promise<Result<E, Option<T>>>
  |
  +--- fulfilled: err(E)
  |
  +--- fulfilled: ok(none)
  |
  +--- fulfilled: ok(some(T))
  |
  +--- rejected: ngoại lệ/lỗi runtime ngoài kênh Result
```

Ranh giới I/O có thể chọn **chuyển những lỗi dự kiến** thành `Result.err`. Nhưng cần tránh bắt mọi ngoại lệ rồi biến nó thành lỗi nghiệp vụ chung nếu điều đó che giấu bug lập trình. Ví dụ:

```ts
type ServiceError =
  | Readonly<{ code: 'UNAVAILABLE'; cause: unknown }>
  | Readonly<{ code: 'CANCELLED' }>;

async function runRemote<A>(
  task: () => Promise<A>,
): Promise<Result<ServiceError, A>> {
  try {
    return ok<ServiceError, A>(await task());
  } catch (cause: unknown) {
    if (isAbortError(cause)) {
      return err<ServiceError, A>({ code: 'CANCELLED' });
    }
    return err<ServiceError, A>({ code: 'UNAVAILABLE', cause });
  }
}
```

**Giới hạn quan trọng:** `runRemote` ở trên phân loại **mọi ngoại lệ không phải hủy** thành `UNAVAILABLE`. Nó chỉ nên dùng khi hợp đồng `task` thực sự bảo đảm rằng các ngoại lệ còn lại đều mang nghĩa lỗi hạ tầng. Nếu `task` có thể chứa bug `TypeError`, lỗi parse dữ liệu hoặc lỗi kiểm tra nghiệp vụ, cần phân loại chi tiết hơn hoặc cho lỗi lập trình truyền lên. Không có `try/catch` chung nào tự suy ra đúng nguyên nhân.

### `Promise.all` không tự xử lý ý nghĩa nghiệp vụ

```ts
const tasks = ids.map((id) => findUserHttp(id, fetchUser));
const results = await Promise.all(tasks);
// Khi fulfilled: Result<LookupError, Option<User>>[].
```

Nếu `findUserHttp` hoàn tất bằng `Result.err`, `Promise.all` vẫn coi Promise đó là **fulfilled**, vì dữ liệu `Result.err` là **một giá trị**. Ngược lại, nếu Promise thực sự rejected, `Promise.all` có thể rejected và **không tự hủy** những thao tác khác đã bắt đầu.

Muốn tổng hợp kết quả, cần quyết định:

- Có cần **tất cả** bản ghi hay cho phép trả kết quả từng phần?
- Lỗi một phần tử có làm toàn bộ thao tác thất bại không?
- Có phải giữ thông tin **không tìm thấy** khác với **lỗi hạ tầng** cho từng ID không?
- Khi một yêu cầu thất bại, những yêu cầu còn lại có được phép tiếp tục hay cần hủy?

Nếu muốn thu thập **trạng thái runtime** của tất cả Promise (bao gồm rejected), có thể dùng `Promise.allSettled` rồi phân loại lại:

```ts
const tasks = ids.map((id) => findUserHttp(id, fetchUser));
const settled = await Promise.allSettled(tasks);

for (const item of settled) {
  if (item.status === 'rejected') {
    // Ngoại lệ runtime: xử lý ở kênh phù hợp.
    continue;
  }

  if (item.value.tag === 'err') {
    // Lỗi ứng dụng đã được mô hình hóa.
    continue;
  }

  if (item.value.value.tag === 'none') {
    // Truy vấn thành công nhưng không có bản ghi.
    continue;
  }

  // Có User hợp lệ tại item.value.value.value.
}
```

`Promise.allSettled` **không tự tích lũy lỗi theo nghiệp vụ**; nó chỉ giúp thấy kết quả runtime của từng Promise. Việc dùng `continue` ở đoạn minh họa nhằm phân loại nhánh, **không** phải chính sách được khuyến nghị cho một hệ thống thật: trong hệ thống thật phải ghi nhận kết quả, truyền ra báo cáo hoặc quyết định recovery tương ứng.

## 12. Fail-fast và tích lũy lỗi: hai chính sách khác nhau

`Result` được ghép bằng `flatMap` thường phù hợp với **fail-fast**: nếu bước trước lỗi, không chạy bước sau.

```ts
function validateAndParse(
  raw: string,
): Result<QuantityError, number> {
  return flatMapResult(parseQuantity(raw), requirePositive);
}
```

Khi cần kiểm tra nhiều trường **độc lập**, ta có thể muốn trả về **tất cả lỗi** để người dùng sửa trong một lần. Đó là mục tiêu của `Validation` trong ngữ cảnh Applicative:

```ts
type Validation<E, T> =
  | Readonly<{ tag: 'valid'; value: T }>
  | Readonly<{ tag: 'invalid'; errors: readonly E[] }>;

type FormError = Readonly<{ field: string; message: string }>;

function validateName(value: string): Validation<FormError, string> {
  return value.trim().length > 0
    ? { tag: 'valid', value: value.trim() }
    : {
        tag: 'invalid',
        errors: [{ field: 'name', message: 'Tên không được rỗng' }],
      };
}

function validateAge(value: number): Validation<FormError, number> {
  return Number.isInteger(value) && value >= 18
    ? { tag: 'valid', value }
    : {
        tag: 'invalid',
        errors: [{ field: 'age', message: 'Tuổi phải từ 18 trở lên' }],
      };
}

type FormData = Readonly<{ name: string; age: number }>;

function validateForm(
  rawName: string,
  rawAge: number,
): Validation<FormError, FormData> {
  const name = validateName(rawName);
  const age = validateAge(rawAge);
  const errors: FormError[] = [];

  if (name.tag === 'invalid') errors.push(...name.errors);
  if (age.tag === 'invalid') errors.push(...age.errors);

  if (errors.length > 0) {
    return { tag: 'invalid', errors };
  }

  // Hai điều kiện này chỉ đúng sau khi không còn lỗi.
  if (name.tag === 'valid' && age.tag === 'valid') {
    return {
      tag: 'valid',
      value: { name: name.value, age: age.value },
    };
  }

  throw new Error('Trạng thái Validation không nhất quán');
}

validateForm('', 12);
// { tag: 'invalid', errors: [lỗi name, lỗi age] }
```

Hàm ở trên minh họa **tích lũy thông tin lỗi**, không biến lỗi thành `none`. Trong triển khai Applicative tổng quát, phép kết hợp lỗi thường dựa trên một Semigroup hoặc Monoid (ví dụ nối danh sách lỗi) và có luật tương ứng.

**Trường hợp đặc biệt:** `throw new Error(...)` ở cuối ví dụ là phản ứng với trạng thái **bất khả thi theo logic chương trình**, không phải lỗi nhập liệu thông thường. Nếu thiết kế tốt và TypeScript hỗ trợ phân tích điều kiện, có thể tổ chức code để không cần nhánh này. Điều quan trọng là không biến một lỗi lập trình thực sự thành “người dùng không nhập dữ liệu”.

## 13. Không tìm thấy dữ liệu không nhất thiết luôn là `Option.none`

Ngay cả “không tìm thấy” cũng phải được diễn giải theo **ngữ cảnh nghiệp vụ**.

Ví dụ:

- **Tìm kiếm tùy chọn:** truy vấn sản phẩm theo từ khóa, không có kết quả là bình thường → `Option.none` hoặc mảng rỗng khi truy vấn đã thành công.
- **Tham chiếu bắt buộc:** một đơn hàng khai báo `userId` nhưng người dùng tham chiếu không tồn tại → có thể là **lỗi bất biến dữ liệu**, không phải “đơn hàng không có người dùng cũng được”.
- **Cấu hình bắt buộc:** không có khóa cấu hình cần thiết để khởi động ứng dụng → **lỗi cấu hình**, không phải giá trị thiếu tùy chọn.
- **Cache miss:** không có dữ liệu trong cache thường là **kết quả bình thường** để tiếp tục tìm nguồn chính; **cache server mất kết nối** lại là sự cố khác.
- **Phân quyền:** một API có thể cố tình trả cùng thông điệp `404` khi tài nguyên tồn tại nhưng người dùng không có quyền, nhằm tránh tiết lộ sự tồn tại. Khi đó ý nghĩa `404` thuộc **hợp đồng bảo mật của endpoint**, không thể mặc định rằng mọi `404` đều chứng minh bản ghi không tồn tại.

Vì vậy câu hỏi không phải “`null` có nghĩa gì trong ngôn ngữ?”, mà là **“trong hợp đồng nghiệp vụ của hàm này, sự vắng mặt biểu diễn điều gì?”**. Khi không thể biết chắc vì thao tác lỗi, hãy trả lỗi chứ không suy đoán giá trị thiếu.

## 14. Kiểm thử để phát hiện nuốt lỗi

Không nên chỉ kiểm thử **trường hợp thành công**. Với một hàm có thể thiếu dữ liệu hoặc thất bại, ta nên có **ma trận đường đi**:

| Đầu vào / tình huống giả lập | Kết quả mong đợi | Điều không được xảy ra |
| --- | --- | --- |
| ID hợp lệ, API 200, JSON hợp lệ | `ok(some(user))` | Không đổi dữ liệu user |
| ID hợp lệ, API 404 theo hợp đồng | `ok(none)` | Không báo lỗi server 500 |
| API 401/403 | `err(unauthorized)` | Không trả `none` |
| API 503 | `err(service)` | Không trả mảng rỗng hoặc dữ liệu giả |
| Network rejected | `err(transport)` | Không báo “không tìm thấy” |
| AbortError | `err(cancelled)` theo chính sách ví dụ | Không coi là lỗi dữ liệu |
| API 200 với JSON sai schema | `err(invalid-response)` | Không ép kiểu `as User` rồi sử dụng mù |
| Trường age không cung cấp | `ok(none)` | Không báo lỗi bắt buộc nếu hợp đồng là tùy chọn |
| Trường age có chuỗi sai kiểu | `err(FieldError)` | Không tự bỏ qua thành `none` |
| Số lượng bằng 0 nhưng yêu cầu dương | `err(NON_POSITIVE)` | Không dùng `||` tự thay thành một số khác |

Một kiểm thử đơn giản cho hàm thuần khiết:

```ts
function expectEqual(actual: unknown, expected: unknown): void {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    throw new Error('Kết quả không như mong đợi');
  }
}

expectEqual(
  decodeOptionalAge(undefined),
  ok<FieldError, Option<number>>(none()),
);

expectEqual(
  decodeOptionalAge(0),
  ok<FieldError, Option<number>>(some(0)),
);

expectEqual(
  parseValidQuantity('0'),
  err<QuantityError, number>({ code: 'NON_POSITIVE' }),
);
```

`JSON.stringify` chỉ được dùng như phép so sánh giản lược cho **những cấu trúc dữ liệu nhỏ, thuần JSON** trong ví dụ. Nó không phải hàm so sánh sâu tổng quát cho `undefined`, `Error`, `Map`, giá trị vòng hoặc dữ liệu có khóa được xây dựng khác thứ tự. Với dự án thật, dùng assertion của test framework và so sánh phù hợp với kiểu dữ liệu.

### Kiểm thử ranh giới HTTP mà không cần mạng thật

Vì `findUserHttp` nhận `fetchUser` như một dependency, kiểm thử có thể cung cấp stub:

```ts
const notFoundResponse = async (_url: string): Promise<Response> =>
  new Response(null, { status: 404 });

const notFound = await findUserHttp('missing-id', notFoundResponse);
expectEqual(
  notFound,
  ok<LookupError, Option<User>>(none()),
);

const unavailableResponse = async (_url: string): Promise<Response> =>
  new Response(null, { status: 503 });

const unavailable = await findUserHttp('user-42', unavailableResponse);
if (
  unavailable.tag !== 'err' ||
  unavailable.error.kind !== 'service'
) {
  throw new Error('Phải phân biệt lỗi dịch vụ với không tìm thấy');
}
```

Test không cần kết nối mạng hoặc cơ sở dữ liệu. Những nhánh runtime phức tạp hơn như timeout, AbortError, JSON không hợp lệ và lỗi schema cũng nên có kiểm thử riêng. Đây là lợi ích của cách tách **lõi tính toán thuần khiết** và **lớp I/O**.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “`catch` trả `null` giúp chương trình an toàn hơn.” | Nó có thể che giấu lỗi và làm người gọi hành động sai. An toàn đòi hỏi phân loại và xử lý có chủ đích. |
| “Không có dữ liệu và không tải được dữ liệu đều là `None`.” | Một cái là kết quả hợp lệ, một cái là thất bại của thao tác. |
| “Đã dùng `Result` là không thể ném ngoại lệ nữa.” | JavaScript vẫn có ngoại lệ và Promise rejection ngoài `Result`. |
| “Lỗi 404 luôn đồng nghĩa bản ghi không tồn tại.” | Phụ thuộc hợp đồng API, routing và chính sách bảo mật. |
| “Dùng `?? 0` là giải pháp đúng cho mọi trường hợp không có số liệu.” | Chỉ đúng khi nullish có nghĩa thiếu hợp lệ và nghiệp vụ cho phép mặc định 0. |
| “`?.` thay thế kiểm tra schema.” | Optional chaining không xác thực dữ liệu và không phân loại lỗi giao thức. |
| “Ghi log rồi trả `none` là đã xử lý lỗi.” | Log không khôi phục thông tin kết quả mà người gọi cần biết. |
| “`Promise.all` tự chuyển các lỗi `Result.err` thành rejection.” | `Result.err` vẫn là giá trị fulfilled của Promise. |
| “`Promise.allSettled` tự biết cách khôi phục lỗi nghiệp vụ.” | Nó chỉ cung cấp trạng thái Promise; chính sách nghiệp vụ vẫn do chương trình quyết định. |
| “Mọi thứ thiếu dữ liệu đều cần lỗi.” | Trong trường hợp tùy chọn, `Option.none` là kết quả đúng và rõ ràng. |
| “Có fallback là đã xử lý xong lỗi.” | Fallback cần điều kiện được phép, thông tin về dữ liệu cũ và đôi khi cần báo trạng thái suy giảm dịch vụ. |

## 16. Bài tập tự luyện

### Bài 1 — chỉ ra chỗ nuốt lỗi

```ts
async function getInventory(): Promise<readonly Item[]> {
  try {
    return await readInventory();
  } catch {
    return [];
  }
}
```

**Câu hỏi:** Khi nào `[]` là kết quả hợp lệ? Vì sao `catch` ở đây có thể nguy hiểm?

**Gợi ý đáp án:** `[]` hợp lệ khi thao tác đọc **đã thành công** và xác nhận không có mặt hàng. Nếu dịch vụ lưu kho ngừng hoạt động, `catch` làm chương trình tưởng tồn kho trống, có thể dẫn tới quyết định đặt hàng hoặc báo cáo sai. Nên trả lỗi có kiểu hoặc cho ngoại lệ truyền đến lớp có thể xử lý.

### Bài 2 — chọn kiểu kết quả

Hãy chọn `Option`, `Result` hoặc `Result<Option>` cho ba phép tính:

1. Tìm phần tử có mã `sku` trong mảng đã tải hợp lệ.
2. Parse chuỗi ID bắt buộc là số nguyên dương.
3. Tìm hồ sơ qua API có thể mất mạng, nhưng hồ sơ hợp lệ có thể không tồn tại.

**Đáp án:** (1) `Option<Product>`; (2) `Result<ParseError, number>`; (3) `Promise<Result<LookupError, Option<User>>>` nếu bất đồng bộ.

### Bài 3 — dự đoán kết quả của `||` và `??`

```ts
const count = 0;
const a = count || 5;
const b = count ?? 5;
```

**Đáp án:** `a = 5`, `b = 0`. Nếu số `0` là giá trị hợp lệ, `??` phù hợp hơn để chỉ thay thế khi `null` hoặc `undefined`.

### Bài 4 — phân biệt Promise với Result

Một hàm trả `Promise<Result<E, T>>`. Nó fulfilled với `{ tag: 'err', error: e }`. `Promise.all` coi Promise ấy là fulfilled hay rejected?

**Đáp án:** fulfilled. `Result.err` là **giá trị bình thường** của Promise; Promise bị rejected là một đường khác. Phải đọc và xử lý `result.tag` khi Promise đã hoàn tất.

### Bài 5 — recovery có chủ đích

Ứng dụng tải danh sách sản phẩm. Khi trả `ok([])`, ứng dụng hiển thị “Chưa có sản phẩm”. Khi trả `err(service)`, nó có thể dùng cache cũ theo một chính sách cho phép. Tại sao không nên lập tức chuyển `err(service)` thành `ok([])`?

**Đáp án:** vì thao tác thất bại **không chứng minh** danh sách thật sự rỗng. `ok([])` sẽ che giấu trạng thái lỗi, có thể làm giao diện hoặc quyết định nghiệp vụ sai. Khi dùng cache, cần chỉ rõ dữ liệu đã cũ hoặc ít nhất lưu giữ thông tin trạng thái suy giảm dịch vụ cho tầng cần biết.

### Bài 6 — kiểm thử không tìm thấy và mất kết nối

Thiết kế hai stub cho `findUserHttp`: một stub trả `Response(404)` và một stub trả Promise bị rejected bằng `Error('network down')`. Hai kết quả tương ứng phải khác nhau thế nào?

**Đáp án:** stub `404` phải cho `ok(none)` nếu hợp đồng API quy định 404 là không có hồ sơ. Stub rejected không phải AbortError phải cho `err({ kind: 'transport', ... })`, không phải `ok(none)`.

### Bài 7 — phân tích lỗi ở ranh giới

Một API trả HTTP 200 với JSON `{ "id": 10, "displayName": null }`, trong khi kiểu `User` yêu cầu cả `id` và `displayName` là chuỗi. Có nên dùng `as User` rồi tiếp tục không?

**Đáp án:** không. Runtime JSON sai schema; phải trả lỗi phản hồi không hợp lệ, như `err(invalid-response)`. Ép kiểu TypeScript không biến JSON sai thành dữ liệu hợp lệ và có thể dẫn đến lỗi ở các bước sau.

## 17. Checklist cho một hàm có thể thiếu dữ liệu hoặc thất bại

Khi viết hoặc review code, lần lượt đặt câu hỏi:

1. **“Không có giá trị” có phải kết quả hợp lệ của phép tính này không?** Nếu có, định nghĩa rõ thời điểm trả `None`; nếu không, dùng lỗi có ý nghĩa.
2. **Những nguyên nhân thất bại nào tồn tại?** Đầu vào sai, không có quyền, lỗi hạ tầng, phản hồi không hợp lệ, timeout, cancellation hay bug chương trình?
3. **Mỗi nguyên nhân cần hành động gì?** Sửa đầu vào, bỏ qua có chủ đích, retry, fallback, dừng thao tác hay báo vận hành?
4. **Có `catch` nào xóa mất loại lỗi không?** Đặc biệt kiểm tra `catch {}`, `catch { return null }`, `catch { return [] }` và `.catch(() => undefined)`.
5. **Có giá trị mặc định che giấu dữ liệu hợp lệ không?** Kiểm tra `0`, `false`, chuỗi rỗng và ý nghĩa của `||`/`??`.
6. **Ranh giới I/O đã phân loại lỗi đúng chưa?** Tránh biến mọi HTTP 404 thành “không có dữ liệu” nếu API không cam kết; xác thực JSON và giới hạn lỗi công khai.
7. **Kênh lỗi bất đồng bộ đã được xác định chưa?** Phân biệt `Result.err`, Promise rejection, hủy tác vụ, lỗi runtime và tác vụ đã bắt đầu nhưng chưa hoàn tất.
8. **Các phép ghép giữ được ý nghĩa chưa?** Dùng `map` cho giá trị thành công, `flatMap` cho bước có thể thất bại, Validation khi cần nhiều lỗi độc lập.
9. **Có kiểm thử riêng cho từng nhánh quan trọng không?** Đặc biệt phải có test chứng minh **mất mạng không bị báo thành “không tìm thấy”**.
10. **Tác dụng phụ đặt ở đâu?** Kiểm soát log, HTTP, database, retries và cập nhật UI ở lớp điều phối; giữ phần chuyển đổi kết quả thành dữ liệu càng thuần khiết càng tốt.

**Kết luận:** `Option` giúp ta mô tả **sự vắng mặt hợp lệ**; `Result` giúp ta mang theo **lý do một phép tính không hoàn tất đúng**; Promise và các hiệu ứng runtime lại bổ sung những kênh cần xử lý riêng. Lập trình hàm không cổ vũ việc giấu lỗi sau `None`. Ngược lại, thiết kế theo phong cách hàm khuyến khích **mô hình hóa từng khả năng thành dữ liệu có kiểu**, biến đổi chúng bằng hàm có quy luật và chỉ chọn fallback hoặc bỏ qua lỗi khi **hợp đồng nghiệp vụ thực sự cho phép**.
