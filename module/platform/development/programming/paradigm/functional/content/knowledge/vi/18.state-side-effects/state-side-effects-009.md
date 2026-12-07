# Xử lý ngoại lệ và hủy tác vụ trong vòng đời tài nguyên

Trong **Functional Programming**, các *pure function* có thể được đánh giá bằng cách nhìn vào đầu vào và đầu ra. Nhưng ứng dụng thực tế còn phải làm việc với **tệp, kết nối, khóa, luồng dữ liệu, phiên giao dịch, yêu cầu mạng và tác vụ bất đồng bộ**. Những đối tượng này có *vòng đời* và thường phải được giải phóng dù phép tính thành công, gặp ngoại lệ hay bị hủy.

Một lỗi phổ biến là chỉ viết mã dọn dẹp ở cuối luồng thành công. Khi một bước trước đó ném ngoại lệ, trả kết quả sớm hoặc nhận tín hiệu hủy, mã giải phóng không chạy. Lỗi khác là bắt ngoại lệ rồi âm thầm trả giá trị mặc định, vô tình nuốt mất tín hiệu hủy hoặc che khuất nguyên nhân. Trong bài học thuộc chương **Trạng thái và tác dụng phụ**, ta sẽ thiết kế ranh giới tài nguyên theo quy tắc **acquire → use → release**, kết hợp **`try/finally`**, mẫu **`bracket`** và **hủy hợp tác** (*cooperative cancellation*).

Mục tiêu không phải biến I/O thành phép tính không có tác dụng phụ. Mục tiêu là **đưa quyền sở hữu tài nguyên, thứ tự dọn dẹp, đường đi thất bại và chính sách hủy thành hợp đồng tường minh**, để phần lõi tính toán thuần khiết vẫn dễ kiểm thử, còn phần tương tác với môi trường thì được kiểm soát.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả trạng thái **chưa cấp phát – đang sử dụng – đang giải phóng – đã giải phóng** của một tài nguyên.
2. Dùng `try/finally` để dọn dẹp đúng khi thành công, `return` sớm hoặc ném ngoại lệ, kể cả trong hàm `async`.
3. Cài đặt mẫu **`bracket`** để đóng gói quyền sở hữu tài nguyên thành một phạm vi rõ ràng.
4. Phân biệt **lỗi nghiệp vụ**, **ngoại lệ kỹ thuật** và **yêu cầu hủy tác vụ**; xác định lỗi nào cần truyền lên.
5. Sử dụng `AbortController`/`AbortSignal` để biểu đạt hủy hợp tác và loại bỏ listener, timer sau khi hoàn tất.
6. Nhận diện rủi ro của `Promise.all`, tác vụ chạy song song, vòng lặp bất đồng bộ và cleanup thất bại.
7. Thiết kế kiểm thử các nhánh **success / failure / cancellation / cleanup failure**.

## 1. Tại sao vòng đời tài nguyên không giống giá trị thông thường?

Một giá trị bất biến như `{ id: 1, name: "Lan" }` có thể được chuyển giữa các hàm mà không cần bước “đóng” sau khi dùng. Trái lại, một tài nguyên thường gắn với **trạng thái bên ngoài chương trình**:

- Tay nắm tệp (*file handle*) đang giữ một mô tả tệp của hệ điều hành.
- Kết nối mạng đang dùng socket, bộ nhớ đệm hoặc một giao thức với phía bên kia.
- Khóa (*lock*) chặn các thao tác khác cho đến khi được nhả.
- Luồng dữ liệu (*stream*) có thể tiếp tục nhận dữ liệu ngay cả khi không còn người đọc.
- Một giao dịch cơ sở dữ liệu cần **commit** hoặc **rollback** theo quy tắc nghiệp vụ.
- Một tác vụ đang chạy có thể cần được yêu cầu ngừng và sau đó **chờ kết thúc**.

Việc không trả một giá trị mong muốn và việc không giải phóng tài nguyên là **hai vấn đề khác nhau**. Một phép tính có thể thất bại đúng theo nghiệp vụ nhưng vẫn phải đóng kết nối. Ngược lại, một phép tính có kết quả đúng nhưng không nhả khóa thì toàn hệ thống vẫn có thể gặp sự cố.

### 1.1. Sơ đồ vòng đời

```text
      Chưa sở hữu
           |
           | acquire thành công
           v
      Đang sở hữu
           |
           | use: thành công / lỗi / hủy
           v
      Đang dọn dẹp
           |
           | release thành công
           v
      Đã giải phóng
```

Trường hợp `acquire` thất bại trước khi trao quyền sở hữu cho người gọi cần được xử lý riêng. Nếu thao tác cấp phát đã lấy **một phần** tài nguyên rồi mới thất bại, **chính bước cấp phát phải dọn dẹp phần đã lấy**, vì bên ngoài chưa có đối tượng hoàn chỉnh để giải phóng.

Một nguyên tắc nền tảng:

> **Ai sở hữu việc cấp phát thì phải xác định ai chịu trách nhiệm giải phóng và thời điểm chuyển giao quyền sở hữu.**

Không nên dựa vào việc thu gom rác (*garbage collection*) để giải phóng kịp thời các kết nối, khóa và tác vụ cần kết thúc theo giao thức. Garbage collector quản lý bộ nhớ; việc nhả tài nguyên bên ngoài thường có yêu cầu thời điểm và quy tắc riêng.

## 2. Vì sao dọn dẹp ở “dòng cuối” là không đủ?

Ví dụ sau dễ gây rò rỉ:

```ts
type Connection = {
  read(): string;
  close(): void;
};

declare function openConnection(): Connection;

function readUnsafe(): string {
  const connection = openConnection();
  const result = connection.read();
  connection.close();
  return result;
}
```

Nếu `connection.read()` ném ngoại lệ, `connection.close()` không được gọi. Nếu sau này ta bổ sung một nhánh `return` ở giữa, việc đóng cũng có thể bị bỏ qua. Cần đặt quá trình sử dụng vào một **phạm vi có dọn dẹp bắt buộc**:

```ts
function readSafely(): string {
  const connection = openConnection();

  try {
    return connection.read();
  } finally {
    connection.close();
  }
}
```

`finally` được thực hiện khi khối `try` kết thúc bình thường, khi có `return`, hoặc khi một ngoại lệ được ném ra. Nếu `read()` ném mà `close()` hoàn tất bình thường, ngoại lệ của `read()` tiếp tục được truyền ra sau bước dọn dẹp.

### 2.1. `finally` không phải bảo đảm tuyệt đối

`finally` là công cụ rất quan trọng, nhưng không được hiểu như phép màu:

- Nếu tiến trình bị tắt cưỡng bức, mất nguồn hoặc môi trường thực thi sụp đổ, chương trình có thể không chạy đến `finally`.
- Nếu mã trong `finally` bị treo vô hạn hoặc ném lỗi, quá trình dọn dẹp có thể không hoàn tất.
- Nếu tài nguyên được cấp phát trước `try` mà việc cấp phát đã lấy một phần rồi thất bại, `finally` bên ngoài chưa chắc biết phải dọn phần nào.
- Nếu khối `try` khởi động tác vụ nền rồi **không chờ** tác vụ đó, `finally` có thể đóng tài nguyên trong khi tác vụ nền vẫn dùng nó.

Vì vậy, cần kết hợp `finally` với **quyền sở hữu rõ ràng**, **không để công việc thoát khỏi phạm vi tài nguyên**, và chính sách vận hành đối với các sự cố không thể xử lý trong tiến trình.

## 3. Bọc vòng đời bằng mẫu `bracket`

Trong lập trình hàm, **`bracket`** là mô hình tổ chức ba bước:

\[
\operatorname{bracket}(\operatorname{acquire},
\operatorname{use},
\operatorname{release}).
\]

Thay vì để mỗi nơi sử dụng tài nguyên tự nhớ `try/finally`, ta có thể định nghĩa một hàm tái sử dụng:

```ts
function withResource<R, A>(
  acquire: () => R,
  use: (resource: R) => A,
  release: (resource: R) => void
): A {
  const resource = acquire();

  try {
    return use(resource);
  } finally {
    release(resource);
  }
}
```

`R` là kiểu tài nguyên, `A` là kiểu kết quả. Chính hàm `withResource` quản lý thời gian tài nguyên được sở hữu. Hàm `use` chỉ nhận tài nguyên trong khoảng đó, rồi kết quả được trả về cho người gọi.

```ts
function readWithBracket(): string {
  return withResource(
    openConnection,
    connection => connection.read(),
    connection => connection.close()
  );
}
```

Mẫu này đem lại ba ích lợi:

1. **Quy tắc dọn dẹp nằm ở một chỗ**: khi `use` ném hoặc trả sớm, `release` vẫn được gọi.
2. **Phạm vi sở hữu nhìn thấy được**: tài nguyên đi vào `use` và bị giải phóng trước khi `withResource` trả kết quả.
3. **Tách biệt chính sách và nghiệp vụ**: mã sử dụng tài nguyên có thể tập trung vào phép tính, trong khi `bracket` chịu trách nhiệm về vòng đời.

### 3.1. Phạm vi sở hữu không thể bị “lách” bằng giá trị trả về

Một lỗi khó thấy là trả về **chính tài nguyên** hoặc trả về một callback còn sử dụng tài nguyên:

```ts
const readLater = withResource(
  openConnection,
  connection => () => connection.read(),
  connection => connection.close()
);

// readLater() lúc này dùng kết nối đã bị đóng.
```

Đây là vấn đề **resource escape**: một giá trị mang quyền truy cập tài nguyên đã thoát khỏi phạm vi sở hữu. Không phải cứ có `bracket` là an toàn; API còn cần ngăn việc trả về đối tượng sống phụ thuộc vào tài nguyên đã đóng hoặc quy định rõ thời gian sử dụng.

Trong các ngôn ngữ có hệ thống kiểu quản lý quyền sở hữu hoặc vòng đời (*ownership/lifetime*), một số lỗi này có thể được phát hiện khi biên dịch. TypeScript không tự bảo đảm điều đó, nên cần quy ước API, tài liệu và kiểm thử.

## 4. `async` và `finally`: phải chờ công việc **và** chờ dọn dẹp

Trong hệ thống hiện đại, cả việc mở, sử dụng lẫn đóng tài nguyên đều có thể bất đồng bộ. Hàm `withResource` đồng bộ ở trên không đủ nếu `use` trả về Promise mà mã không chờ nó.

Một phiên bản bất đồng bộ:

```ts
async function withAsyncResource<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  try {
    return await use(resource);
  } finally {
    await release(resource);
  }
}
```

Hai từ khóa `await` ở đây có tác dụng khác nhau:

- `await use(resource)` bảo đảm **chờ kết quả của tác vụ dùng tài nguyên** trước khi chuyển sang dọn dẹp.
- `await release(resource)` bảo đảm **đợi giải phóng hoàn tất** trước khi Promise do `withAsyncResource` trả về hoàn thành hoặc bị từ chối.

### 4.1. Lỗi thường gặp: `return` một Promise từ `try` mà không `await`

```ts
async function withResourceWrong<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  try {
    return use(resource); // SAI cho yêu cầu giữ tài nguyên đến khi use xong.
  } finally {
    await release(resource);
  }
}
```

Ở đây `return use(resource)` khởi động việc sử dụng rồi trả Promise mà **không chờ nó hoàn thành** trước khi chạy `finally`. Kết nối có thể bị đóng khi `use` vẫn đang chờ dữ liệu. `return await use(resource)` là cách viết có chủ đích để bảo toàn vòng đời.

Một quy tắc thực tế: khi tài nguyên phải sống cho đến khi một Promise hoàn thành, **Promise đó phải được chờ trong phạm vi `try` quản lý tài nguyên**.

### 4.2. Ví dụ với một tài nguyên giả lập

```ts
type Lease = Readonly<{
  fetchValue(): Promise<string>;
  close(): Promise<void>;
}>;

async function openLease(): Promise<Lease> {
  let closed = false;

  return {
    async fetchValue() {
      if (closed) throw new Error("Lease đã đóng");
      return "payload";
    },

    async close() {
      if (closed) return;
      closed = true;
      console.log("Đã giải phóng lease");
    }
  };
}

async function readPayload(): Promise<string> {
  return withAsyncResource(
    openLease,
    lease => lease.fetchValue(),
    lease => lease.close()
  );
}
```

Trong ví dụ, `close` được thiết kế để **không tạo thêm tác dụng xấu khi gọi lại**. Đây là tính chất hữu ích ở ranh giới giải phóng, nhưng không thể suy ra mọi API `close` đều idempotent; một số thư viện có thể báo lỗi nếu đóng lần thứ hai.

## 5. Nếu cả thao tác chính và dọn dẹp cùng thất bại?

Một vấn đề ít được chú ý: `finally` có thể **ném ngoại lệ mới**, khiến ngoại lệ ban đầu bị che khuất.

```ts
function dangerousFinally(): never {
  try {
    throw new Error("Không đọc được dữ liệu");
  } finally {
    throw new Error("Không đóng được kết nối");
  }
}

// Người gọi nhìn thấy lỗi "Không đóng được kết nối".
// Lỗi đọc ban đầu không còn là ngoại lệ được truyền ra.
```

Không có một cách xử lý duy nhất phù hợp với mọi ứng dụng. Có thể ưu tiên lỗi nghiệp vụ ban đầu, ưu tiên lỗi dọn dẹp nghiêm trọng, hoặc báo **cả hai**. Với hệ thống cần điều tra, lựa chọn bảo toàn cả hai nguyên nhân thường có ích.

### 5.1. Một `bracket` lưu cả hai lỗi

Ví dụ minh họa dùng `AggregateError` để không làm mất nguyên nhân:

```ts
async function withAsyncResourceReportingBoth<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  let value!: A;
  let operationFailed = false;
  let operationError: unknown;

  try {
    value = await use(resource);
  } catch (cause: unknown) {
    operationFailed = true;
    operationError = cause;
  }

  let cleanupFailed = false;
  let cleanupError: unknown;

  try {
    await release(resource);
  } catch (cause: unknown) {
    cleanupFailed = true;
    cleanupError = cause;
  }

  if (operationFailed && cleanupFailed) {
    throw new AggregateError(
      [operationError, cleanupError],
      "Cả thao tác và dọn dẹp đều thất bại"
    );
  }
  if (operationFailed) throw operationError;
  if (cleanupFailed) throw cleanupError;

  return value;
}
```

Ở đây `operationFailed` và `cleanupFailed` tách khỏi giá trị lỗi vì JavaScript cho phép `throw undefined`. Nếu chỉ kiểm tra `if (operationError)`, ta sẽ vô tình bỏ sót những ngoại lệ là giá trị *falsy*.

Khi **`acquire` ném lỗi trước khi trả tài nguyên**, hàm không gọi `release` vì chưa sở hữu đối tượng `R`. Trách nhiệm dọn phần cấp phát dở dang thuộc về `acquire`. Ngoài ra, nếu lỗi xảy ra trong chính mã tạo hoặc xử lý lỗi tổng hợp, ta vẫn cần chính sách quan sát sự cố ở tầng cao hơn.

### 5.2. Lưu cả lỗi dọn dẹp nhưng không nuốt lỗi nghiệp vụ

Một cách khác là **ghi nhận lỗi dọn dẹp** trong hệ thống logging nội bộ rồi truyền tiếp lỗi vận hành chính. Cách này có thể phù hợp khi giao diện người dùng chỉ cần biết thao tác thất bại, còn bộ phận vận hành cần biết thêm kết nối chưa được giải phóng.

Tuy nhiên, không nên làm thế này:

```ts
try {
  await performOperation();
} catch {
  // Không báo gì.
}

// Cố tình bỏ qua ngoại lệ rồi báo "thành công" sẽ che mất sự cố.
```

Nếu bắt lỗi để chuyển thành `Result`, cần bảo toàn ý nghĩa của thất bại. Nếu bắt lỗi để dọn dẹp, phải có quy tắc cụ thể về **lỗi nào được truyền tiếp** và **lỗi nào được ghi lại**.

## 6. Hủy tác vụ không phải là một ngoại lệ “thất bại bình thường”

**Cancellation (hủy tác vụ)** diễn đạt một yêu cầu: *phần công việc này không còn cần tiếp tục*. Hủy có thể đến từ người dùng đổi màn hình, yêu cầu hết hạn, tiến trình đang đóng hoặc một tác vụ cùng nhóm đã thất bại.

Trong hệ thống bất đồng bộ, “hủy” thường là **một giao thức hợp tác**:

1. Một thành phần phát **tín hiệu hủy**.
2. Tác vụ nhận hoặc quan sát tín hiệu.
3. Tác vụ **ngừng khởi động công việc mới** và cố gắng dừng công việc đang chờ nếu API hỗ trợ.
4. Tác vụ chạy dọn dẹp trong `finally`.
5. Thành phần sở hữu tác vụ **chờ tác vụ kết thúc**, rồi mới giải phóng tài nguyên chung hoặc báo đã hoàn tất.

Không phải lời gọi hủy nào cũng dừng ngay mọi thao tác. Một phép tính CPU không kiểm tra tín hiệu có thể tiếp tục chạy; một dịch vụ từ xa có thể đã ghi dữ liệu trước khi kết nối bị ngắt.

### 6.1. `AbortController` và `AbortSignal`

Trong JavaScript hiện đại, `AbortController` tạo ra một `AbortSignal` để truyền cho những API có hỗ trợ hủy:

```ts
const controller = new AbortController();
const signal = controller.signal;

console.log(signal.aborted); // false

controller.abort();

console.log(signal.aborted); // true
```

`AbortSignal` chỉ phản ánh tín hiệu. Nó **không tự động dừng** một tác vụ tùy ý nếu tác vụ không sử dụng tín hiệu ấy. Khi một API nhận `signal`, chính API đó quyết định cách phản ứng: từ chối Promise, dừng đọc dữ liệu, ngắt request, hoặc chỉ hủy được một phần công việc.

`AbortController.abort(reason)` có thể mang một **lý do hủy**. Giá trị lý do có thể là bất kỳ giá trị JavaScript nào; không nên giả định luôn là một đối tượng `DOMException`.

### 6.2. Kiểm tra hủy trước và trong khi làm việc

```ts
function requireNotAborted(signal: AbortSignal): void {
  if (signal.aborted) {
    throw signal.reason ??
      new DOMException("Tác vụ đã bị hủy", "AbortError");
  }
}

function sumWithCancellation(
  values: readonly number[],
  signal: AbortSignal
): number {
  let total = 0;

  for (const value of values) {
    requireNotAborted(signal);
    total += value;
  }

  return total;
}
```

Đoạn mã này kiểm tra trước mỗi lượt lặp, nhưng với một vòng lặp đồng bộ rất dài, **sự kiện hủy từ nơi khác trong cùng luồng JavaScript** có thể chưa được xử lý cho đến khi vòng lặp nhường quyền điều khiển. Với công việc CPU dài, cần chia nhỏ tác vụ để nhường event loop hoặc sử dụng worker phù hợp; chỉ thêm `signal.aborted` vào vòng lặp đồng bộ không đủ để giao diện luôn phản hồi ngay.

## 7. Tự viết thao tác chờ có thể hủy

Một tác vụ phải **vừa quan sát tín hiệu hủy, vừa giải phóng bộ nghe sự kiện và timer** khi hoàn tất. Ví dụ một hàm chờ thời gian:

```ts
function cancellationReason(signal: AbortSignal): unknown {
  return signal.reason ??
    new DOMException("Tác vụ đã bị hủy", "AbortError");
}

function delayWithSignal(
  milliseconds: number,
  signal: AbortSignal
): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(cancellationReason(signal));
      return;
    }

    const onAbort = () => {
      clearTimeout(timer);
      signal.removeEventListener("abort", onAbort);
      reject(cancellationReason(signal));
    };

    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, milliseconds);

    signal.addEventListener("abort", onAbort, { once: true });
  });
}
```

Với API minh họa này:

- Nếu tín hiệu đã bị hủy **trước khi gọi**, Promise bị từ chối ngay.
- Nếu hủy xảy ra trong lúc chờ, callback hủy **xóa timer** và từ chối Promise.
- Nếu chờ đủ thời gian, callback timer **gỡ listener hủy** rồi hoàn thành Promise.

Mã chỉ nhận `milliseconds` hữu hạn không âm theo hợp đồng của người gọi; khi xây dựng thư viện công khai cần thêm kiểm tra phạm vi đầu vào và cách xử lý thời gian quá lớn. Những hàm có vòng đời dài hoặc tạo nhiều listener nên được kiểm tra rò rỉ listener và bộ nhớ.

### 7.1. Hủy trong phạm vi tài nguyên

Ta có thể kết hợp `withAsyncResource` với `delayWithSignal`:

```ts
async function workInsideLease(
  signal: AbortSignal
): Promise<string> {
  return withAsyncResource(
    openLease,
    async lease => {
      requireNotAborted(signal);
      await delayWithSignal(100, signal);
      requireNotAborted(signal);
      return lease.fetchValue();
    },
    lease => lease.close()
  );
}
```

Nếu bị hủy ở bước `delayWithSignal`, Promise của `use` bị từ chối, sau đó `withAsyncResource` vẫn **chờ `lease.close()` chạy xong**. Đây là hành vi mong muốn: tác vụ dừng phần công việc không cần thiết, nhưng **không bỏ qua nghĩa vụ giải phóng**.

**Không nên mặc định truyền cùng tín hiệu đã bị hủy vào bước giải phóng.** Nếu `close()` nhận tín hiệu đã hủy và từ chối ngay, ta có thể làm mất cơ hội nhả kết nối hoặc khóa. Trong nhiều thiết kế, cleanup phải được bảo vệ khỏi tín hiệu hủy thông thường hoặc dùng một **ngân sách thời gian dọn dẹp riêng**. Dù vậy, cleanup có thể bị treo; hệ thống cần chính sách timeout hoặc giám sát phù hợp với tính chất tài nguyên.

## 8. Phân biệt hủy, timeout và lỗi vận hành

Ba tình huống có thể cùng kết thúc bằng một Promise bị từ chối nhưng mang **ý nghĩa khác nhau**:

| Tình huống | Ví dụ | Chính sách thường cần xem xét |
|---|---|---|
| **Hủy có chủ đích** | Người dùng chuyển trang, kết quả cũ không còn cần | Dừng công việc, cleanup, thường không hiển thị lỗi đỏ như sự cố |
| **Hết hạn** (*timeout/deadline*) | Yêu cầu vượt thời gian cho phép | Hủy nếu có thể, báo hết hạn, cân nhắc retry theo tính chất thao tác |
| **Lỗi vận hành** | Mất mạng, từ chối quyền, lỗi đĩa | Truyền lỗi có thông tin, ghi nhận, phục hồi có kiểm soát |

Không nên viết:

```ts
try {
  await doSomethingWithNetwork();
} catch {
  return "Dữ liệu mặc định";
}
```

nếu `doSomethingWithNetwork` có thể bị hủy. Nhánh `catch` đã đánh đồng **người dùng không còn muốn kết quả** với **hệ thống không lấy được dữ liệu**. Điều này có thể làm ứng dụng hiển thị kết quả cũ hoặc tiếp tục thực hiện các bước không còn cần thiết.

### 8.1. Đừng phân loại hủy chỉ bằng tên lỗi

Một số API từ chối bằng `DOMException` tên `AbortError` khi hủy; API khác có thể dùng `Error` riêng hoặc `signal.reason` đã được truyền vào. Vì thế logic phân loại cần dựa trên **hợp đồng của API và ngữ cảnh tác vụ**, không chỉ vào câu:

```ts
const isAbortError = (cause: unknown): boolean =>
  cause instanceof DOMException &&
  cause.name === "AbortError";
```

Hàm này có thể hữu ích với API cụ thể, nhưng **không nhận diện tất cả tình huống hủy**. Nếu chương trình chủ động chuyển một tín hiệu hủy kèm lý do riêng, nên giữ thông tin đó trong hợp đồng hoặc kiểu lỗi có nhãn. Đồng thời, không nên coi mọi ngoại lệ xảy ra sau khi `signal.aborted === true` đều bắt nguồn từ tín hiệu hủy: có thể có lỗi độc lập xảy ra trước hoặc đồng thời.

### 8.2. Timeout cần gắn với phạm vi muốn giới hạn

Một timeout đặt quanh `fetch(url)` có thể chỉ giới hạn **thời gian nhận response headers**. Nếu sau đó còn đọc `response.body`, phải xác định liệu thời gian đọc nội dung có thuộc cùng deadline hay không. Ngược lại, `Promise.race` giữa một lời gọi và timer chỉ giúp **người chờ dừng chờ**; nó không tự động dừng tác vụ thua cuộc.

Thiết kế đúng cần trả lời: *ta muốn giới hạn thời gian chờ, thời gian thực thi của tác vụ, hay toàn bộ vòng đời gồm cả cleanup?* Đây là ba hợp đồng có thể khác nhau.

## 9. `Promise.all` không tự hủy các tác vụ còn lại

Giả sử ba tác vụ dùng những tài nguyên khác nhau chạy đồng thời:

```ts
async function runThree(
  tasks: readonly (() => Promise<string>)[]
): Promise<string[]> {
  return Promise.all(tasks.map(task => task()));
}
```

Khi một Promise bị từ chối, Promise do `Promise.all` trả về cũng bị từ chối, nhưng **các Promise khác không tự bị hủy**. Chúng có thể tiếp tục gửi request hoặc ghi dữ liệu dù người gọi đã rời nhánh `await`.

Nếu các tác vụ còn lại đang sử dụng tài nguyên thuộc sở hữu của nhóm, việc đóng tài nguyên chung ngay khi `Promise.all` từ chối có thể tạo ra tình huống **dùng tài nguyên đã đóng**.

### 9.1. Yêu cầu hủy các tác vụ cùng nhóm và chờ chúng kết thúc

Một cách tổ chức có chủ đích, dành cho các tác vụ **hỗ trợ `AbortSignal`**:

```ts
async function runGroup<A>(
  tasks: readonly ((signal: AbortSignal) => Promise<A>)[]
): Promise<A[]> {
  const controller = new AbortController();

  const pending = tasks.map(task =>
    Promise.resolve().then(() => task(controller.signal))
  );

  try {
    return await Promise.all(pending);
  } catch (cause: unknown) {
    controller.abort(cause);
    await Promise.allSettled(pending);
    throw cause;
  }
}
```

Khi một tác vụ thất bại, hàm **yêu cầu hủy** các tác vụ còn lại rồi **chờ tất cả Promise kết thúc** trước khi truyền tiếp lỗi. Cách này hữu ích nếu sau đó có bước cleanup tài nguyên chung.

Nhưng có giới hạn quan trọng:

- `controller.abort(cause)` chỉ là **yêu cầu**, không bảo đảm tác vụ tự dừng.
- Nếu một tác vụ **phớt lờ tín hiệu và không bao giờ kết thúc**, `Promise.allSettled` cũng có thể chờ mãi.
- Bất kỳ tác vụ nào đã thực hiện tác dụng phụ thì việc hủy **không hoàn tác** được chúng.
- Khi cần hủy từ **bên ngoài nhóm**, phải truyền và liên kết tín hiệu của nhóm cha, thay vì chỉ tạo controller nội bộ như ví dụ.
- Các tác vụ có thể thất bại gần như đồng thời; hàm trên truyền lỗi đã khiến `Promise.all` bị từ chối, không tổng hợp mọi nguyên nhân.

Đây là ý tưởng gần với **structured concurrency (đồng thời có cấu trúc)**: các tác vụ con nằm trong vòng đời của một phạm vi cha, và phạm vi cha không kết thúc trước khi quyết định cách hủy/chờ các tác vụ con. JavaScript cơ bản không tự cưỡng chế đầy đủ nguyên tắc đó chỉ bằng `Promise.all`; kiến trúc ứng dụng hoặc thư viện phải thực hiện phần còn thiếu.

## 10. Luồng bất đồng bộ và kết thúc sớm

Một nguồn dữ liệu được tiêu thụ từng phần cũng có vòng đời. Trong JavaScript, **async generator** có thể dùng `try/finally` để đóng tài nguyên khi vòng lặp tiêu thụ kết thúc bình thường hoặc **thoát sớm bằng `break`**.

Ví dụ giả lập một nguồn có phương thức đọc theo lượt:

```ts
type RowSource = Readonly<{
  nextRow(): Promise<string | null>;
  close(): Promise<void>;
}>;

declare function openRowSource(): Promise<RowSource>;

async function* rows(): AsyncGenerator<string> {
  const source = await openRowSource();

  try {
    while (true) {
      const row = await source.nextRow();
      if (row === null) return;
      yield row;
    }
  } finally {
    await source.close();
  }
}

async function readFirstRow(): Promise<string | undefined> {
  for await (const row of rows()) {
    return row; // Vòng for-await kết thúc sớm.
  }
  return undefined;
}
```

Khi `for await...of` kết thúc sớm, nó gọi phương thức `return()` trên iterator nếu có. Với async generator đang tạm dừng ở `yield`, điều này cho phép `finally` của generator chạy và chờ `source.close()`.

### 10.1. Hủy một vòng lặp đang chờ dữ liệu

`return()` không bảo đảm một lời gọi `nextRow()` đang chờ vô hạn sẽ tự kết thúc ngay. Nếu nguồn có API hủy, cần truyền tín hiệu hoặc gọi phương thức hủy theo hợp đồng của nguồn, để **phép đọc đang chờ được giải phóng**. Các nguồn khác nhau có thể phân biệt:

- **Đóng** tay nắm nguồn dữ liệu.
- **Hủy** yêu cầu đọc đang diễn ra.
- **Nhả khóa** trên luồng mà không hủy toàn bộ nguồn.

Ví dụ, với một số API stream, `cancel()` và `releaseLock()` không đồng nghĩa. Phải chọn đúng thao tác theo **quyền sở hữu**: một consumer có thể chỉ được phép trả lại quyền đọc, chứ không được hủy nguồn dùng chung.

## 11. Dữ liệu lỗi có kiểu và trách nhiệm cleanup

Trong phong cách hàm, ta có thể dùng `Result<A,E>` để mô tả lỗi dự kiến:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const ok = <A>(value: A): Result<A, never> =>
  ({ ok: true, value });

const err = <E>(error: E): Result<never, E> =>
  ({ ok: false, error });
```

Một hàm đọc dữ liệu có thể trả `Result` mà **không ném ngoại lệ cho lỗi nghiệp vụ dự kiến**. Nhưng việc dùng `Result` **không thay thế** quản lý tài nguyên:

```ts
type ReadError = Readonly<{
  kind: "missing_data";
}>;

async function loadRecord(): Promise<Result<string, ReadError>> {
  return withAsyncResource(
    openLease,
    async lease => {
      const data = await lease.fetchValue();

      return data.length === 0
        ? err<ReadError>({ kind: "missing_data" })
        : ok(data);
    },
    lease => lease.close()
  );
}
```

Nếu `data` rỗng, hàm trả `Err` **như một giá trị thành công của Promise**, nhưng `withAsyncResource` vẫn giải phóng `lease` trước khi trả kết quả. Nếu `lease.fetchValue()` ném, `withAsyncResource` cũng chạy cleanup trước khi Promise bị từ chối.

Cần phân biệt ba loại đường đi:

| Đường đi | Biểu diễn ví dụ | Có cần cleanup? |
|---|---|---|
| Thành công | `Ok(value)` | Có |
| Lỗi nghiệp vụ dự kiến | `Err(missing_data)` | Có |
| Ngoại lệ, lỗi môi trường hoặc hủy | Promise bị từ chối / tín hiệu bị hủy | Có |

Với một số mô hình hiệu ứng, hủy được biểu diễn như kênh điều khiển riêng với kênh lỗi nghiệp vụ. Đây là lựa chọn có ý nghĩa: **người gọi không nên vô tình phục hồi từ hủy như thể đó là lỗi dữ liệu bình thường**.

### 11.1. “Dữ liệu bất biến” không giải quyết tài nguyên tự động

Ta có thể xây bộ xử lý hoàn toàn bất biến cho phần tính toán sau khi đọc dữ liệu:

```ts
function normalizeRows(rows: readonly string[]): readonly string[] {
  return rows
    .map(row => row.trim())
    .filter(row => row.length > 0);
}
```

Hàm này dễ kiểm thử vì không sở hữu tệp hay kết nối. Nhưng khâu **đọc `rows` từ nguồn** vẫn phải quản lý tài nguyên, hủy và lỗi theo vòng đời. Cách tổ chức thường hữu ích là:

```text
Imperative shell:
  acquire -> đọc / hủy / xử lý ngoại lệ -> release
                      |
                      v
Functional core:
  biến đổi dữ liệu bất biến bằng pure functions
                      |
                      v
Imperative shell:
  ghi kết quả / commit / báo lỗi
```

Đây là cách **cô lập tác dụng phụ ở ranh giới**, không phủ nhận rằng ứng dụng cần tác dụng phụ.

## 12. Kiểm thử cả bốn đường đi của vòng đời

Kiểm thử chỉ trường hợp thành công không đủ. Một lớp quản lý tài nguyên cần được kiểm tra ít nhất với các ca:

1. **Thành công:** `acquire`, `use`, `release` chạy đúng thứ tự.
2. **`use` ném lỗi:** `release` vẫn chạy và lỗi chính được truyền đúng chính sách.
3. **Hủy tác vụ:** mã sử dụng nhận tín hiệu; `release` chạy, không để tác vụ con dùng tài nguyên đã đóng.
4. **`release` ném lỗi:** lỗi dọn dẹp không bị bỏ qua hoặc che khuất lỗi trước đó trái với chính sách.

### 12.1. Kiểm tra thứ tự bằng log nội bộ

```ts
async function testLifecycle(): Promise<void> {
  const events: string[] = [];

  const value = await withAsyncResource(
    async () => {
      events.push("acquire");
      return { id: 1 };
    },
    async resource => {
      events.push("use:" + resource.id);
      return "done";
    },
    async resource => {
      events.push("release:" + resource.id);
    }
  );

  if (value !== "done") {
    throw new Error("Sai kết quả");
  }

  if (events.join("|") !== "acquire|use:1|release:1") {
    throw new Error("Sai thứ tự vòng đời");
  }
}
```

Ở đây dùng một mảng có thể thay đổi **trong ca kiểm thử** để quan sát thứ tự sự kiện, không phải khẳng định mã sản phẩm nên ghi log vào biến toàn cục.

### 12.2. Kiểm tra nhánh ngoại lệ

```ts
async function testCleanupOnFailure(): Promise<void> {
  let closed = false;
  let failed = false;

  try {
    await withAsyncResource(
      async () => ({ id: 1 }),
      async () => {
        throw new Error("use failed");
      },
      async () => {
        closed = true;
      }
    );
  } catch (cause: unknown) {
    failed = cause instanceof Error &&
      cause.message === "use failed";
  }

  if (!failed || !closed) {
    throw new Error("Không bảo toàn lỗi hoặc chưa cleanup");
  }
}
```

Các ca thử bổ sung nên xác nhận rằng:

- `release` được gọi **một lần** sau khi tài nguyên đã được cấp thành công.
- `release` **không bị gọi với tài nguyên không tồn tại** khi `acquire` thất bại.
- Hàm bao **chờ Promise dọn dẹp** trước khi hoàn thành.
- Khi `use` và `release` cùng ném lỗi, chính sách giữ hoặc tổng hợp lỗi được thực thi.
- Hủy trước khi bắt đầu và hủy giữa tác vụ được xử lý; listener/timer không còn giữ tham chiếu sau khi kết thúc.
- Với tác vụ con, chủ sở hữu không rời phạm vi khi con vẫn đang sử dụng tài nguyên được chia sẻ.

Một kiểm thử hủy tốt nên dùng **tác vụ có thể điều khiển thời điểm** thay vì chỉ trông chờ một timer ngẫu nhiên; cách đó giảm lỗi kiểm thử chập chờn do lịch thực thi.

## 13. Các đánh đổi và hướng dẫn lựa chọn

| Tình huống | Hướng thiết kế | Điều phải kiểm tra |
|---|---|---|
| Đọc một tệp đồng bộ | `try/finally` hoặc `withResource` | Đóng cả khi parse lỗi hay return sớm |
| Dùng tài nguyên bất đồng bộ | `withAsyncResource`, `await use` và `await release` | Không đóng sớm; không bỏ Promise cleanup |
| Có thể hủy thao tác | Truyền `AbortSignal` tới API có hỗ trợ | Hủy là hợp tác; phải dọn listener/timer |
| Một nhóm tác vụ cùng dùng tài nguyên | Phạm vi quản lý tác vụ con, tín hiệu hủy, chờ kết thúc | `Promise.all` không tự hủy các con |
| Nhiều lỗi cùng xảy ra | Chính sách bảo toàn lỗi gốc và lỗi cleanup | Không vô tình thay thế nguyên nhân chính |
| Có lỗi dữ liệu dự kiến | `Result` kết hợp `bracket` | Giá trị lỗi vẫn cần cleanup |
| Ghi dữ liệu cần tính nguyên tử | Transaction/commit/rollback thực tế | Hủy hoặc đóng kết nối không có nghĩa undo |

### 13.1. Những sai lầm dễ gặp

**Sai lầm 1 — Nuốt ngoại lệ để “ổn định” ứng dụng.** Bắt mọi lỗi rồi trả `[]` hoặc `null` có thể biến sự cố hủy, mất mạng hoặc lỗi lập trình thành kết quả hợp lệ giả.

**Sai lầm 2 — Đóng tài nguyên ngay sau khi khởi động Promise.** Nếu không `await` phần sử dụng, tài nguyên có thể bị đóng trước khi tác vụ hoàn thành.

**Sai lầm 3 — Nghĩ `abort()` đồng nghĩa đã dừng hoàn toàn.** Tín hiệu hủy cần được tác vụ hỗ trợ và chủ sở hữu vẫn phải chờ việc kết thúc hoặc có chính sách giới hạn riêng.

**Sai lầm 4 — Dùng cùng tín hiệu đã hủy để dừng luôn cleanup.** Nếu cleanup cũng bị hủy lập tức, khóa hoặc kết nối có thể chưa được giải phóng.

**Sai lầm 5 — Coi `finally` là rollback.** `finally` giải phóng tài nguyên, nhưng không tự hoàn tác thay đổi ở hệ thống bên ngoài.

**Sai lầm 6 — Để tài nguyên thoát khỏi phạm vi.** Trả về callback hoặc iterator vẫn tham chiếu tài nguyên đã đóng dẫn tới lỗi muộn, khó phát hiện.

**Sai lầm 7 — Không phân biệt lỗi dọn dẹp và lỗi chính.** Lỗi trong `finally` có thể che khuất ngoại lệ đầu; chính sách cần được chọn tường minh.

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao `connection.close()` đặt sau `connection.read()` mà không có `finally` có thể bị bỏ qua? Phải thay đổi cấu trúc gì?

**Câu 2.** Giải thích vì sao trong `async function`, `return await use(resource)` thường cần thiết khi `finally` có nhiệm vụ đóng tài nguyên mà `use` đang dùng.

**Câu 3.** Khi `use` ném lỗi A và `release` ném lỗi B, người gọi nhìn thấy lỗi nào với một `try/finally` thông thường? Hãy nêu một chính sách giữ thông tin của cả hai.

**Câu 4.** `AbortController.abort()` có tự động dừng mọi vòng lặp CPU hay hủy mọi Promise bất kỳ không? Muốn tác vụ hợp tác phải thêm điều gì?

**Câu 5.** `Promise.all` bị từ chối khi một tác vụ thất bại. Các tác vụ khác có tự động bị hủy không? Nếu chúng đang giữ kết nối chung, chủ nhóm nên làm gì trước khi đóng kết nối?

**Câu 6.** Tại sao `Promise.race([fetchData(), timeout()])` không tự bảo đảm yêu cầu mạng đã bị hủy khi timeout thắng?

**Câu 7.** Một `async generator` đang `yield` giá trị cho `for await...of`. Khi consumer `break`, bước dọn dẹp nào có thể xảy ra? Trường hợp nào còn phải dùng tín hiệu hủy cho thao tác đang chờ?

**Câu 8.** Một hàm trả `Err("missing_data")` thay vì ném. Nếu nó đang sở hữu tài nguyên, có còn phải gọi `release` không? Vì sao?

**Câu 9.** Cho biết lý do vì sao việc trả một hàm `() => resource.read()` ra khỏi `withResource` là nguy hiểm.

<details>
<summary>Đáp án gợi ý</summary>

1. `read()` có thể ném hoặc hàm trả sớm, nên `close()` phía sau không chạy. Đặt việc dùng trong `try`, giải phóng trong `finally` hoặc dùng `bracket`.
2. `await` buộc hàm chờ thao tác sử dụng hoàn tất trước khi chạy `finally`. `return use(resource)` có thể dẫn đến cleanup sớm trong khi Promise của `use` chưa hoàn tất.
3. Lỗi B từ `finally` thường che lỗi A. Có thể dùng `AggregateError` chứa cả hai, hoặc giữ lỗi A là nguyên nhân chính và ghi nhận B theo chính sách vận hành rõ ràng.
4. Không. Cần truyền `signal` đến API có hỗ trợ, kiểm tra `signal.aborted` hoặc lắng nghe `abort`, và nhường quyền điều khiển thích hợp với tác vụ CPU dài.
5. Không. Chủ nhóm nên yêu cầu hủy tác vụ còn lại nếu chúng hỗ trợ, **chờ** chúng kết thúc hoặc dùng chiến lược giới hạn riêng, rồi mới giải phóng tài nguyên chung.
6. `Promise.race` chỉ chọn kết quả của Promise hoàn thành trước; nó không làm gián đoạn Promise thua cuộc hoặc tác vụ mạng bên dưới.
7. `for await...of` có thể gọi `return()` để kích hoạt `finally` của async generator và chờ `close()`. Nếu một thao tác `nextRow()` đang chờ vô hạn, cần API hủy/đóng nguồn phù hợp để giải phóng lần đọc đó.
8. Có. `Err` chỉ là một **giá trị trả về**, còn tài nguyên phải được giải phóng trên mọi đường đi ra khỏi phạm vi sở hữu.
9. Callback vẫn giữ tham chiếu đến tài nguyên, nhưng `withResource` đã đóng tài nguyên trước khi trả callback. Gọi callback về sau có thể truy cập kết nối đã đóng.

</details>

## Ghi nhớ

- Vòng đời tài nguyên nên được diễn đạt thành **acquire → use → release**, với **quyền sở hữu và phạm vi** tường minh.
- **`try/finally`** và **`bracket`** giúp cleanup chạy khi thành công hoặc thất bại; với thao tác bất đồng bộ phải **`await` cả phần sử dụng lẫn phần giải phóng**.
- **Hủy tác vụ là hợp tác**, không tự động dừng mọi công việc. `AbortSignal` chỉ hữu ích khi API hoặc tác vụ thật sự sử dụng nó.
- **Lỗi chính và lỗi cleanup** có thể đồng thời xảy ra; cần chính sách bảo toàn hoặc tổng hợp thông tin, tránh che khuất nguyên nhân.
- **`Promise.all` không tự hủy các tác vụ còn lại**, và hủy request không đồng nghĩa rollback tác dụng phụ đã xảy ra.
- Giữ các phép biến đổi nghiệp vụ **thuần khiết**, nhưng tổ chức tài nguyên, ngoại lệ và hủy ở **ranh giới tác dụng phụ** bằng những hợp đồng có thể kiểm thử.
