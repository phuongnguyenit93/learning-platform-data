# Quản lý tài nguyên với các giai đoạn cấp phát, sử dụng và giải phóng

Một chương trình không chỉ biến đổi giá trị trong bộ nhớ. Nó còn phải **mở tệp**, **kết nối cơ sở dữ liệu**, **lấy khóa**, **tạo socket**, **đăng ký listener** hoặc **khởi động giao dịch**. Những tài nguyên này không thể được quản lý giống một số nguyên hay chuỗi bất biến: chúng có vòng đời và thường chiếm giữ thứ gì đó bên ngoài chương trình. Nếu sử dụng xong nhưng không giải phóng, ứng dụng có thể cạn kết nối, giữ khóa quá lâu, làm đầy bộ mô tả tệp hoặc tiếp tục nhận sự kiện ngoài ý muốn.

Trong **Functional Programming (lập trình hàm)**, cách tiếp cận không phải là phủ nhận tác dụng phụ, mà là **mô hình hóa và giới hạn chúng**. Ta tách phần tính toán thuần khỏi phần tương tác môi trường, diễn đạt rõ ai sở hữu tài nguyên và đặt các thao tác **cấp phát – sử dụng – giải phóng** trong một phạm vi có thể suy luận.

Bài thuộc chương **Trạng thái và tác dụng phụ** của module `FUNCTIONAL_PROGRAMMING`. Những kiến thức về hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, kiểu dữ liệu, Functor/Monad và lazy evaluation sẽ giúp chúng ta thiết kế API quản lý tài nguyên mà không làm đánh mất lợi ích của lập trình hàm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tài nguyên có vòng đời** với giá trị dữ liệu thường, và nhận diện trạng thái tài nguyên trong chương trình.
2. Giải thích quy trình **acquire – use – release** và nguyên tắc **quyền sở hữu** (*ownership*).
3. Dùng `try/finally` hoặc mẫu `bracket` để giải phóng tài nguyên khi thành công, dừng sớm hoặc có lỗi.
4. Xử lý tài nguyên bất đồng bộ với `await`, xác định lỗi xảy ra ở từng giai đoạn và không đánh đồng timeout với hủy I/O.
5. Quản lý nhiều tài nguyên lồng nhau và quyết định cách bảo toàn lỗi gốc khi cleanup cũng thất bại.
6. Tránh các lỗi như đóng quá sớm, dùng sau khi đóng, chia sẻ handle sai phạm vi, để luồng lười thoát khỏi phạm vi sở hữu.
7. Viết phép kiểm thử theo dõi việc mở/đóng và xác định các đánh đổi thiết kế liên quan đến hiệu năng, độ an toàn và khả năng hợp thành.

## 2. Tài nguyên khác với một giá trị thuần như thế nào?

Một hàm thuần có thể được xem là ánh xạ đầu vào sang đầu ra:

\[
f:A\rightarrow B.
\]

Khi `f` chỉ cộng các số hoặc chuyển đổi chuỗi bất biến, ta có thể gọi lại với cùng đầu vào mà không làm môi trường bên ngoài thay đổi. Ngược lại, mở tệp hoặc kết nối không chỉ «trả một giá trị»: thao tác còn **cấp quyền truy cập** và có thể **chiếm dung lượng hữu hạn của hệ thống**.

| Đối tượng | Ví dụ | Cần giải phóng có chủ đích? | Điều cần quan tâm |
|---|---|---|---|
| Giá trị thông thường | Số, chuỗi bất biến | Thường không | Tính đúng đắn của phép tính |
| Bộ nhớ do runtime quản lý | Mảng/object JavaScript thông thường | Thường do garbage collector quản lý | Kích thước và tham chiếu còn sống |
| Tệp/handle | Bộ mô tả tệp | Có | Đóng đúng lúc, flush, lỗi I/O |
| Kết nối hoặc phiên làm việc | Database connection, socket | Có | Giới hạn pool, timeout, trạng thái kết nối |
| Khóa/transaction | Mutex, giao dịch | Có | Unlock/commit/rollback và tính nhất quán |
| Subscription/listener | Đăng ký nhận sự kiện | Có | Unsubscribe, tránh callback chạy sau khi không còn cần |

Không phải mọi tài nguyên đều có phương thức tên `close()`. Một giao dịch có thể cần `commit()` hoặc `rollback()`, một mutex cần `release()`, listener cần `unsubscribe()`. Điều quan trọng là **hành động kết thúc tương ứng với quyền sở hữu được cấp phát**.

### Cấp phát là tác dụng phụ có ý nghĩa

~~~ts
// Tính toán thuần: không thay đổi môi trường.
const addTax = (amount: number, rate: number): number =>
  amount * (1 + rate);

// Tác vụ có I/O: nhận kết quả từ thế giới bên ngoài.
declare function openDatabaseConnection(): Promise<Connection>;

type Connection = {
  query(sql: string): Promise<readonly string[]>;
  close(): Promise<void>;
};
~~~

`addTax` có thể được tái sử dụng trong các pipeline bất biến. `openDatabaseConnection` phụ thuộc vào quyền truy cập, trạng thái hệ thống và tài nguyên khả dụng. Hai phép tính cần được **suy luận với hợp đồng khác nhau**.

## 3. Ba giai đoạn acquire – use – release

Một phạm vi tài nguyên cơ bản gồm:

1. **Acquire (cấp phát):** Mở hoặc lấy quyền sở hữu tài nguyên.
2. **Use (sử dụng):** Thực hiện công việc trong phạm vi tài nguyên còn hợp lệ.
3. **Release (giải phóng):** Đóng, trả lại hoặc hoàn tất quyền sở hữu, dù công việc thành công hay thất bại.

~~~mermaid
flowchart TD
  S["Bắt đầu"] --> A["Acquire tài nguyên"]
  A --> Q{"Acquire thành công?"}
  Q -- "Không" --> X["Báo lỗi cấp phát; dọn phần đã mở nếu có"]
  Q -- "Có" --> U["Use trong phạm vi sở hữu"]
  U --> R["Release trong finally/bracket"]
  R --> Z["Trả kết quả hoặc báo lỗi"]
~~~

Có thể mô hình hóa một tài nguyên đơn giản bằng các trạng thái:

\[
\text{NotAcquired}\ \longrightarrow\ \text{Open}\ \longrightarrow\ \text{Closed}.
\]

Một số tài nguyên có trạng thái khác như `Committed`, `RolledBack` hoặc `Cancelled`. Với giao dịch, không thể thay mọi chuyển trạng thái bằng một lời gọi `close()` tùy tiện; phải xác định **thế nào là kết thúc thành công** và **thế nào là hủy bỏ**.

### Những bất biến quan trọng

- **Dùng khi đang mở:** Công việc không đọc/ghi qua handle đã đóng.
- **Không bỏ quên release:** Nếu đã nhận quyền sở hữu, phải có đường cleanup khi hoàn tất, lỗi hoặc hủy được xử lý.
- **Không giải phóng sai chủ sở hữu:** Một phạm vi không nên đóng tài nguyên mà phạm vi khác vẫn có quyền dùng, trừ khi hợp đồng cho phép.
- **Không giấu việc cấp phát:** Người gọi phải biết API nào trả dữ liệu sẵn và API nào tạo tài nguyên có vòng đời.
- **Không hứa «đúng một lần» nếu chưa được bảo đảm:** Nên hướng tới **một chủ sở hữu và một đường giải phóng logic**; API có thể cần idempotent release hoặc cơ chế chống đóng trùng.

## 4. Phản ví dụ: chỉ đóng tài nguyên trên đường thành công

Đây là lỗi quen thuộc khi viết code mệnh lệnh:

~~~ts
type SyncConnection = {
  query(sql: string): readonly string[];
  close(): void;
};

declare function openSyncConnection(): SyncConnection;

function loadNamesBad(): readonly string[] {
  const connection = openSyncConnection();
  const names = connection.query("SELECT name FROM users");
  connection.close();
  return names;
}
~~~

Nếu `query` ném ngoại lệ, chương trình **nhảy qua `connection.close()`**. Kết nối có thể bị giữ lại, làm cạn pool khi lỗi xảy ra nhiều lần.

Một số người sửa bằng cách đóng trong `catch`:

~~~ts
function loadNamesStillFragile(): readonly string[] {
  const connection = openSyncConnection();
  try {
    const names = connection.query("SELECT name FROM users");
    connection.close();
    return names;
  } catch (error) {
    connection.close();
    throw error;
  }
}
~~~

Mẫu này lặp code cleanup và có thể gây **đóng hai lần**: nếu `connection.close()` trên đường thành công lại ném lỗi, `catch` tiếp tục gọi `close()`. Nó cũng khó mở rộng khi có nhiều nhánh `return` hoặc thêm nhiều tài nguyên.

## 5. Giải pháp nền tảng: try/finally

`finally` diễn đạt «khi thoát khỏi phạm vi sử dụng, chạy cleanup», bất kể `use` trả kết quả hay ném ngoại lệ:

~~~ts
function loadNames(): readonly string[] {
  const connection = openSyncConnection();
  try {
    return connection.query("SELECT name FROM users");
  } finally {
    connection.close();
  }
}
~~~

Với đoạn mã này:

- `openSyncConnection()` chạy **trước** `try`, nên `finally` chỉ chạy khi tài nguyên đã được cấp phát thành công.
- Nếu `query` trả về, `finally` chạy trước khi hàm hoàn tất.
- Nếu `query` ném lỗi, `finally` vẫn chạy và lỗi được truyền tiếp nếu `close()` không gây lỗi khác.
- Nếu `close()` cũng ném ngoại lệ, lỗi cleanup có thể **che khuất** lỗi gốc; cần chính sách riêng khi muốn giữ cả hai.

**Quan trọng:** `finally` không bảo đảm được thực thi khi tiến trình bị kết thúc đột ngột, máy mất điện hoặc runtime không còn hoạt động. Những trường hợp đó cần cơ chế phục hồi của hệ điều hành, dịch vụ, giao dịch hoặc thiết kế nghiệp vụ.

## 6. Đóng gói bằng hàm bậc cao: withResource/bracket

Viết lại `try/finally` ở mọi nơi dễ bị bỏ sót. Ta có thể trừu tượng hóa thành một hàm bậc cao:

~~~ts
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

const names = withResource(
  openSyncConnection,
  conn => conn.query("SELECT name FROM users"),
  conn => conn.close()
);
~~~

Ba đối số có vai trò tách bạch:

| Tham số | Chữ ký | Trách nhiệm |
|---|---|---|
| `acquire` | `() -> R` | Tạo quyền sở hữu tài nguyên `R` |
| `use` | `R -> A` | Làm công việc chỉ khi `R` đang hợp lệ |
| `release` | `R -> void` | Giải phóng tài nguyên sau sử dụng |

Về mặt mô hình:

\[
\operatorname{bracket}(\operatorname{acquire},
\operatorname{use},\operatorname{release}):A.
\]

Mẫu này thường gọi là **bracket** hoặc **acquire–use–release**. Đây là ví dụ rõ nét về cách lập trình hàm dùng **hàm bậc cao** để biểu diễn quy tắc điều khiển tác dụng phụ một lần và áp dụng nhất quán.

### Tính thuần nằm ở đâu?

`withResource` **không phải hàm thuần** nếu `acquire`, `use` hoặc `release` thực hiện I/O. Nó chỉ làm vòng đời tài nguyên **rõ ràng và có cấu trúc**. Tính toán số học, lọc dữ liệu hoặc biến đổi kết quả nằm **bên trong** `use` vẫn có thể được tách thành các hàm thuần, dễ kiểm thử độc lập.

Ví dụ:

~~~ts
function normalizeNames(names: readonly string[]): string[] {
  return names
    .map(name => name.trim())
    .filter(name => name.length > 0);
}

const normalized = withResource(
  openSyncConnection,
  conn => normalizeNames(conn.query("SELECT name FROM users")),
  conn => conn.close()
);
~~~

`normalizeNames` không biết gì về kết nối. Phần I/O có phạm vi riêng, phần biến đổi dữ liệu có thể dùng lại ở nơi khác.

## 7. Tài nguyên bất đồng bộ: phải chờ cả use và release

Khi mở kết nối, sử dụng và đóng đều bất đồng bộ, mẫu bracket cần dùng `async/await`:

~~~ts
async function withResourceAsync<R, A>(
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

declare function openConnection(): Promise<Connection>;

const pendingNames = withResourceAsync(
  openConnection,
  connection => connection.query("SELECT name FROM users"),
  connection => connection.close()
);
~~~

Điểm dễ sai là **không chờ tác vụ sử dụng**:

~~~ts
// SAI: bỏ await trước lời gọi use.
async function withResourceBad<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();
  try {
    return use(resource);
  } finally {
    await release(resource);
  }
}
~~~

Với `return use(resource)`, biểu thức trả về tạo ra một Promise, rồi điều khiển có thể đi ngay vào `finally` và đóng tài nguyên **trước khi công việc bất đồng bộ hoàn tất**. Trong mẫu này, `return await use(resource)` bảo đảm sử dụng xong hoặc thất bại trước khi cleanup bắt đầu.

Tương tự, `release` là Promise nên phải được `await` nếu API cam kết tài nguyên đã đóng trước khi tác vụ kết thúc. Chỉ gọi `release(resource)` rồi bỏ Promise có thể làm lỗi cleanup không được quan sát đầy đủ.

## 8. Cấp phát thất bại và cấp phát một phần

Với mã:

~~~ts
const resource = await acquire();
try {
  await use(resource);
} finally {
  await release(resource);
}
~~~

nếu `acquire()` ném lỗi **trước khi trả một `resource` hợp lệ**, `try/finally` chưa được bắt đầu. Điều này đúng vì phạm vi gọi không có đối tượng để giải phóng. Nhưng nếu `acquire` đã **mở một phần tài nguyên rồi thất bại**, chính triển khai `acquire` phải dọn phần đã mở.

Ví dụ một bước cấp phát phụ thuộc vào bước trước:

~~~ts
type Session = {
  close(): Promise<void>;
  readonly id: string;
};

type Channel = {
  close(): Promise<void>;
};

declare function openSession(): Promise<Session>;
declare function openChannel(session: Session): Promise<Channel>;

async function acquirePair(): Promise<{
  readonly session: Session;
  readonly channel: Channel;
}> {
  const session = await openSession();

  try {
    const channel = await openChannel(session);
    return { session, channel };
  } catch (error) {
    await session.close();
    throw error;
  }
}
~~~

Nếu `openChannel` thất bại, `session.close()` có cơ hội chạy. Tuy nhiên, nếu chính `session.close()` cũng thất bại, lỗi cleanup có thể che lỗi cấp phát. Chính sách bảo toàn cả hai lỗi được trình bày ở mục 10.

### Thứ tự mở/đóng

Nếu đã mở **session rồi channel phụ thuộc session**, thông thường cần đóng **channel trước session**:

~~~text
Acquire: session -> channel -> use
Release: channel -> session
~~~

Nguyên tắc này tương tự ngăn xếp: vào phạm vi theo thứ tự nào thì thoát theo **thứ tự ngược lại** để không đóng tài nguyên cha khi tài nguyên con vẫn phụ thuộc vào nó.

## 9. Hai tài nguyên lồng nhau: giải phóng cả khi mở bước sau lỗi

~~~ts
type Transaction = {
  run(): Promise<void>;
  rollback(): Promise<void>;
};

declare function startTransaction(
  connection: Connection
): Promise<Transaction>;

async function useTwoResources(): Promise<void> {
  const connection = await openConnection();
  try {
    const transaction = await startTransaction(connection);
    try {
      await transaction.run();
    } finally {
      await transaction.rollback();
    }
  } finally {
    await connection.close();
  }
}
~~~

Mẫu trên minh họa **đóng theo thứ tự ngược** và bảo đảm đóng connection nếu `startTransaction` thất bại. Nhưng cần lưu ý: ví dụ luôn `rollback` khi rời phạm vi; nó phù hợp để minh họa cleanup của transaction thử nghiệm, **không phải** cách thực hiện một giao dịch cần `commit` khi thành công.

Với giao dịch thật, kết thúc thành công và thất bại có thể là **hai hành động khác nhau**:

~~~ts
type DbTransaction = {
  work(): Promise<void>;
  commit(): Promise<void>;
  rollback(): Promise<void>;
};

declare function beginTransaction(): Promise<DbTransaction>;

async function runTransaction(): Promise<void> {
  const tx = await beginTransaction();
  let committed = false;

  try {
    await tx.work();
    await tx.commit();
    committed = true;
  } finally {
    if (!committed) {
      await tx.rollback();
    }
  }
}
~~~

Đây chỉ là **mẫu khái niệm**; nếu `commit` thất bại vì kết nối bị ngắt, trạng thái giao dịch có thể **chưa xác định** (commit đã xảy ra hay chưa). Không phải driver nào cũng cho phép rollback sau lỗi commit. API thật cần hợp đồng về transaction outcome và cách xử lý kết quả không chắc chắn, thay vì tự động suy rằng rollback sẽ luôn đảo ngược mọi thao tác.

### Quản lý nhiều phạm vi bằng bracket

~~~ts
async function withSessionAndChannel<A>(
  use: (session: Session, channel: Channel) => Promise<A>
): Promise<A> {
  return withResourceAsync(
    openSession,
    async session =>
      withResourceAsync(
        () => openChannel(session),
        channel => use(session, channel),
        channel => channel.close()
      ),
    session => session.close()
  );
}
~~~

Phạm vi `channel` được lồng trong phạm vi `session`. Nếu mở channel thất bại, bracket bên ngoài vẫn chạy cleanup cho session. Nếu `use` thất bại, channel được giải phóng trước session. Đó là cách **hợp thành các vòng đời** bằng hàm bậc cao thay vì tự quản lý nhiều biến trạng thái.

## 10. Cleanup cũng có thể thất bại: phải chọn cách báo lỗi

Giả sử `use` ném lỗi A và `release` ném lỗi B:

~~~ts
try {
  await doWork();
} finally {
  await closeResource();
}
~~~

Trong JavaScript, nếu cả hai cùng ném lỗi, lỗi từ `finally` có thể thay thế lỗi đang được truyền từ `try`. Kết quả là người vận hành thấy B mà không thấy A, dù A mới là nguyên nhân công việc thất bại.

Ta có thể chủ động bảo toàn cả hai bằng một lớp điều phối:

~~~ts
async function withResourceReport<R, A>(
  acquire: () => Promise<R>,
  use: (resource: R) => Promise<A>,
  release: (resource: R) => Promise<void>
): Promise<A> {
  const resource = await acquire();

  let value!: A;
  let useFailed = false;
  let useError: unknown;
  try {
    value = await use(resource);
  } catch (error: unknown) {
    useFailed = true;
    useError = error;
  }

  let releaseFailed = false;
  let releaseError: unknown;
  try {
    await release(resource);
  } catch (error: unknown) {
    releaseFailed = true;
    releaseError = error;
  }

  if (useFailed && releaseFailed) {
    throw new AggregateError(
      [useError, releaseError],
      "Use và release đều thất bại"
    );
  }
  if (useFailed) throw useError;
  if (releaseFailed) throw releaseError;
  return value;
}
~~~

Đây là **một chính sách cụ thể**, không phải lựa chọn bắt buộc cho mọi hệ thống. Với một số API, báo lỗi cleanup làm nhiệm vụ thất bại là hợp lý; với hệ thống khác, cần giữ lỗi chính và gửi lỗi cleanup tới kênh quan sát riêng. Nếu việc release thất bại mà tài nguyên có thể còn sống, phải có chính sách khôi phục hoặc cảnh báo vì hệ thống có thể rò rỉ tài nguyên.

**Lưu ý về `AggregateError`:** có thể chứa các giá trị lỗi khác `Error` (JavaScript cho phép ném nhiều kiểu). Khi hiển thị hoặc ghi log, cần cẩn trọng với thông tin nhạy cảm của payload và không làm lộ nội dung nội bộ cho người dùng cuối.

## 11. Quyền sở hữu: ai mở, ai đóng?

Nguyên tắc thực dụng: **một quyền sở hữu tài nguyên nên có một điểm chịu trách nhiệm giải phóng rõ ràng**. Tài nguyên có thể được *mượn* trong phạm vi `use`, nhưng người mượn không tự ý kéo dài vòng đời hoặc đóng nó nếu hợp đồng không cho phép.

Xét ví dụ:

~~~ts
type FileHandle = {
  readLine(): string | null;
  close(): void;
};

declare function openFileHandle(): FileHandle;

function withFile<A>(use: (file: FileHandle) => A): A {
  const file = openFileHandle();
  try {
    return use(file);
  } finally {
    file.close();
  }
}

const firstLine = withFile(file => file.readLine());
~~~

Trong trường hợp này:

- `withFile` **sở hữu** handle và chịu trách nhiệm đóng.
- Callback `use` **mượn** handle trong phạm vi lời gọi.
- `firstLine` là dữ liệu được đọc ra, không còn cần handle khi callback kết thúc.

### Lỗi: trả handle đã đóng ra khỏi phạm vi

~~~ts
const escaped = withFile(file => file);
// withFile đã gọi file.close().
// escaped.readLine() cố sử dụng tài nguyên đã đóng.
~~~

API callback như `withFile` cho phép TypeScript trả về bất kỳ kiểu `A`, nên **hệ kiểu không tự ngăn** chuyện callback trả chính handle. Ta phải ghi rõ hợp đồng rằng người dùng không để tài nguyên thoát khỏi phạm vi, hoặc áp dụng các kỹ thuật ownership/typestate mạnh hơn khi ngôn ngữ cho phép.

Một lỗi tương tự là trả **iterator lười** mà việc đọc phần tử tiếp theo vẫn cần handle đã được đóng ở cuối callback. Trả object mang tham chiếu con đến handle cũng có thể gây lỗi tương tự.

## 12. Chia sẻ tài nguyên có thể gây đóng sớm hoặc dùng sau khi đóng

~~~ts
declare const sharedConnection: Connection;

async function requestA() {
  return withResourceAsync(
    async () => sharedConnection,
    conn => conn.query("SELECT 'A'"),
    conn => conn.close()
  );
}

async function requestB() {
  return withResourceAsync(
    async () => sharedConnection,
    conn => conn.query("SELECT 'B'"),
    conn => conn.close()
  );
}
~~~

Đoạn mã trên **không đúng về ownership** nếu cả A và B cùng mượn một kết nối. Mỗi bracket cho rằng mình **sở hữu độc quyền** và có quyền đóng, nên A có thể đóng kết nối khi B còn đang dùng.

Giải pháp phụ thuộc loại tài nguyên:

- **Cấp kết nối riêng mỗi phạm vi** qua một pool có cơ chế acquire/release (trả lại pool chứ không nhất thiết đóng kết nối vật lý).
- **Dùng một phạm vi chủ sở hữu chung** bao quanh cả các thao tác sử dụng tài nguyên, chỉ đóng sau khi tất cả hoàn tất.
- **Quản lý tham chiếu hoặc điều phối concurrency** nếu hệ thống thực sự cần chia sẻ cùng một tài nguyên và API hỗ trợ.

Không thể xem tài nguyên mutable là dữ liệu bất biến có thể chia sẻ tùy ý. Có thể chia sẻ **mô tả bất biến của yêu cầu**, nhưng việc mở và đóng handle cần một chiến lược vòng đời khác.

## 13. Tách quyết định thuần khỏi I/O bằng mô hình trạng thái

Quản lý tài nguyên là một vấn đề về **tác dụng phụ**, nhưng nhiều phép tính bên trong phạm vi sử dụng vẫn có thể thuần:

~~~ts
type Row = {
  readonly name: string;
  readonly active: boolean;
};

function selectActiveNames(rows: readonly Row[]): string[] {
  return rows
    .filter(row => row.active)
    .map(row => row.name.trim())
    .filter(name => name.length > 0);
}

type RowConnection = {
  readRows(): Promise<readonly Row[]>;
  close(): Promise<void>;
};

declare function openRowConnection(): Promise<RowConnection>;

async function loadActiveNames(): Promise<string[]> {
  return withResourceAsync(
    openRowConnection,
    async connection => {
      const rows = await connection.readRows();
      return selectActiveNames(rows);
    },
    connection => connection.close()
  );
}
~~~

`selectActiveNames` chỉ thao tác dữ liệu bất biến, không phụ thuộc handle. `loadActiveNames` kiểm soát ranh giới I/O bằng bracket. Đó là một **kiến trúc functional core, imperative shell**: phần lõi xử lý dữ liệu thuần; lớp bên ngoài điều phối tài nguyên, mạng và trạng thái thế giới.

### Trạng thái được truyền tường minh không đồng nghĩa tài nguyên tự giải phóng

Mô hình `State<S,A>` thường có kiểu ý niệm:

\[
\operatorname{State}(S,A)=S\rightarrow(A,S).
\]

Nó làm sự biến đổi trạng thái **tường minh** trong giá trị trả về thay vì sửa biến chung. Nhưng một handle tệp vẫn cần cleanup đúng hạn: việc viết một phép tính bằng `State` **không tự mở/đóng** tệp hoặc xử lý lỗi I/O. Trong Haskell, các phép toán thực sự tương tác môi trường nằm trong những cấu trúc hiệu ứng thích hợp; `bracket` là một cơ chế riêng bảo đảm vòng đời của tài nguyên.

## 14. Hủy và timeout: không phải chỉ là phát tín hiệu

Khi phép tính bất đồng bộ kéo dài, người dùng có thể hủy một yêu cầu. Ta thường muốn:

1. **Báo cho công việc đang chờ** rằng không cần tiếp tục.
2. **Làm cho thao tác I/O thực sự thoát ra** nếu driver hỗ trợ.
3. **Chạy release** khi điều khiển đi ra khỏi vùng sử dụng.
4. **Báo kết quả hủy** thay vì giả vờ có kết quả thành công.

JavaScript thường dùng `AbortController` và `AbortSignal`:

~~~ts
type AbortableConnection = {
  read(signal: AbortSignal): Promise<readonly string[]>;
  close(): Promise<void>;
};

declare function openAbortableConnection(
  signal: AbortSignal
): Promise<AbortableConnection>;

async function readWithAbort(
  signal: AbortSignal
): Promise<readonly string[]> {
  if (signal.aborted) {
    throw signal.reason ?? new Error("Đã hủy");
  }

  return withResourceAsync(
    () => openAbortableConnection(signal),
    connection => connection.read(signal),
    connection => connection.close()
  );
}
~~~

Hàm `readWithAbort` phụ thuộc vào **hợp đồng thực sự** của `openAbortableConnection` và `read(signal)`. Nếu `read` phớt lờ `signal` và chờ vô hạn, gọi `controller.abort()` **không bảo đảm** `read` thoát ra, nên `finally` của bracket chưa thể bắt đầu.

### Timeout chỉ trả về sớm không bảo đảm giải phóng

~~~ts
// Chỉ minh họa một hiểu lầm thường gặp:
// Promise.race([longRunningRead(), timeoutPromise()])
// có thể trả về do timeout nhưng longRunningRead() vẫn chạy.
~~~

Để tránh rò rỉ, timeout cần kết nối với cơ chế **ngắt I/O thực** hoặc khả năng đóng tài nguyên từ một kênh điều phối an toàn, đồng thời chờ/quan sát cleanup. Nếu tác vụ không thể hủy, phải thiết kế rõ giới hạn chờ, tài nguyên tối đa đang giữ và khả năng theo dõi các tác vụ chưa kết thúc.

**Hủy không đồng nghĩa rollback:** Một lời gọi đã gửi lệnh đến dịch vụ hoặc đã ghi dữ liệu trước khi nhận tín hiệu hủy vẫn có thể tạo tác dụng phụ. Với thanh toán, giao dịch hoặc gửi email, cần cơ chế idempotency/transaction hoặc quy tắc đối soát riêng.

## 15. Lazy evaluation và vòng đời tài nguyên

Tính lười làm thay đổi **thời điểm sử dụng tài nguyên**. Trong JavaScript, thân một generator thường chỉ chạy khi người gọi bắt đầu yêu cầu phần tử:

~~~ts
function* readLines(
  open: () => FileHandle
): Generator<string> {
  const file = open();
  try {
    while (true) {
      const line = file.readLine();
      if (line === null) return;
      yield line;
    }
  } finally {
    file.close();
  }
}
~~~

Lúc gọi `readLines(openFileHandle)`, thân generator chưa chạy; khi `next()` đầu tiên bắt đầu, nó mở handle. Nếu duyệt hết, `finally` chạy. Nếu `for...of` dừng sớm bằng `break`, cơ chế đóng iterator gọi `return()` khi có thể, giúp generator chạy `finally`.

~~~ts
for (const line of readLines(openFileHandle)) {
  if (line === "STOP") break;
}
~~~

Tuy vậy, nếu người dùng chỉ gọi `next()` một lần rồi bỏ iterator, không tiếp tục duyệt và không gọi `return()`, generator có thể vẫn giữ handle đang mở. Đây là lý do API trả stream/iterator cần **hợp đồng đóng của người tiêu thụ**; không được tự động giả định garbage collection sẽ giải phóng ngay tài nguyên.

Ngược lại, nếu **mở handle ngoài generator**, rồi trả generator chưa được duyệt, tài nguyên có thể đã mở nhưng khối `finally` trong generator chưa từng chạy. Thiết kế đúng thường đặt **acquire và release trong cùng phạm vi thực thi lười**, hoặc buộc người gọi sử dụng dữ liệu hết trong callback/bracket trước khi đóng tài nguyên.

### Phép biến đổi lười vẫn phải truyền thông tin đóng

Các toán tử `map`, `filter` và `take` tạo pipeline có thể hợp thành, nhưng một toán tử trung gian tự viết phải tôn trọng giao thức `return()`/`cancel()` của iterator hoặc stream nguồn. Nếu `take(10)` kết thúc mà không đóng nguồn đang giữ kết nối, việc giới hạn số kết quả không đồng nghĩa giới hạn thời gian tài nguyên được giữ.

Đặc biệt với **async generator**, `return()` có thể phải chờ một `next()` đang chạy hoàn tất; muốn hủy nhanh cần đường ngắt thao tác đọc đang chờ. Tính lười cải thiện bộ nhớ và tránh tính không cần thiết, nhưng đặt thêm trách nhiệm quản lý vòng đời.

## 16. Mẫu bracket trong Haskell và mối liên hệ với Monad

Haskell biểu diễn thao tác I/O bằng kiểu `IO A`. Một kiểu chữ ký khái niệm của `bracket` là:

~~~haskell
bracket :: IO a -> (a -> IO b) -> (a -> IO c) -> IO c
~~~

Để không nhầm thứ tự, chữ ký chuẩn của `Control.Exception.bracket` là **acquire, release, use**:

~~~haskell
import Control.Exception (bracket)
import System.IO (IOMode(ReadMode), openFile, hGetLine, hClose)

readFirstLine :: FilePath -> IO String
readFirstLine path =
  bracket
    (openFile path ReadMode)  -- acquire
    hClose                   -- release
    hGetLine                 -- use
~~~

Trong `bracket acquire release use`, nếu acquire thành công, release được thực hiện khi use kết thúc hoặc có ngoại lệ. Thư viện Haskell còn xử lý các chi tiết về **ngoại lệ bất đồng bộ** quanh acquire/release theo quy tắc của nó. Ta không nên tự cho rằng `try/finally` của JavaScript có cùng toàn bộ ngữ nghĩa về masking/hủy như `bracket` của Haskell.

### Monad không tự thay thế cleanup

`IO` cung cấp một cách **hợp thành các thao tác có hiệu ứng**:

~~~haskell
readAndPrint :: FilePath -> IO ()
readAndPrint path = do
  first <- readFirstLine path
  putStrLn first
~~~

Nhưng nếu chỉ nối các thao tác bằng bind (`>>=`) mà không đặt acquire/release vào phạm vi thích hợp, một lỗi ở giữa vẫn có thể bỏ quên việc đóng tài nguyên. **Monad mô hình hóa hợp thành phép tính**, còn **bracket mô hình hóa bảo đảm vòng đời** trên những phép tính ấy.

Với giá trị lazy, còn cần bảo đảm kết quả đã được **đọc/tách khỏi handle** trước khi bracket đóng. Nếu `use` trả một cấu trúc lazy vẫn đọc từ handle sau khi thoát, phần sử dụng sẽ gặp lỗi đọc tài nguyên đã đóng.

## 17. Scoped resource management và cơ chế tự động

Một số ngôn ngữ/runtime cung cấp cú pháp quản lý tài nguyên theo **phạm vi lexical**:

- C++ dùng RAII: destructor gắn với vòng đời đối tượng có ownership.
- Java có `try-with-resources` cho tài nguyên implement `AutoCloseable`.
- C# có `using` và `await using` cho các giao diện dispose.
- JavaScript hiện đại có đề xuất/cú pháp quản lý tài nguyên tường minh bằng `using` hoặc `await using` với `Symbol.dispose`/`Symbol.asyncDispose`; khả năng sử dụng phụ thuộc phiên bản runtime, công cụ biên dịch và thư viện.

Tuy cú pháp khác nhau, ý tưởng chung vẫn là **chủ sở hữu phạm vi chịu trách nhiệm release**. Đừng nhầm việc cú pháp hỗ trợ đóng tự động với bảo đảm không thể có lỗi cleanup; việc đóng vẫn có thể thất bại và có những trường hợp hủy, crash hoặc thứ tự phụ thuộc cần xử lý.

### Garbage collection không đủ

GC có nhiệm vụ quản lý bộ nhớ, không cam kết đóng kết nối hoặc khóa tại một thời điểm nghiệp vụ cụ thể. Những cơ chế dựa vào finalizer hoặc đối tượng không còn tham chiếu **không thay thế** việc đóng có chủ đích. Đặc biệt với connection pool, transaction, file descriptor và listener, dọn tài nguyên cần xảy ra khi **phạm vi công việc kết thúc**, không phải khi bộ thu gom bộ nhớ tình cờ chạy.

## 18. Một ví dụ hoàn chỉnh: xuất báo cáo với tài nguyên có phạm vi

Giả sử cần đọc dữ liệu từ nguồn và ghi báo cáo. Ta có thể tổ chức rõ ba lớp:

1. **Core thuần:** định dạng từng bản ghi.
2. **Adapter có tài nguyên:** đọc/ghi, mở/đóng.
3. **Orchestrator:** dùng bracket để sở hữu cả đầu vào và đầu ra.

~~~ts
type RecordItem = {
  readonly id: string;
  readonly amountInCents: bigint;
};

function formatReportLine(item: RecordItem): string {
  return item.id + "," + item.amountInCents.toString();
}

type InputResource = {
  next(): Promise<RecordItem | null>;
  close(): Promise<void>;
};

type OutputResource = {
  write(line: string): Promise<void>;
  close(): Promise<void>;
};

declare function openInput(): Promise<InputResource>;
declare function openOutput(): Promise<OutputResource>;

async function exportReport(): Promise<number> {
  return withResourceAsync(
    openInput,
    input => withResourceAsync(
      openOutput,
      async output => {
        let count = 0;
        while (true) {
          const row = await input.next();
          if (row === null) return count;
          await output.write(formatReportLine(row));
          count++;
        }
      },
      output => output.close()
    ),
    input => input.close()
  );
}
~~~

Phân tích đường đi:

- Mở input trước; nếu thất bại thì không cố đóng một handle chưa được nhận.
- Mở output trong phạm vi input; nếu mở output thất bại thì input vẫn được yêu cầu đóng.
- Khi đọc/ghi lỗi, output được yêu cầu đóng trước input.
- Khi hoàn tất, cả hai được yêu cầu đóng trước khi `exportReport` trả số bản ghi đã viết.
- `formatReportLine` là hàm thuần, kiểm thử bằng dữ liệu thông thường.

**Giới hạn:** Việc output đã được ghi một phần không có nghĩa báo cáo hoàn chỉnh khi lỗi xảy ra. Nếu yêu cầu **atomic export**, có thể cần ghi tệp tạm rồi đổi tên, cơ chế commit hoặc transaction phù hợp với môi trường lưu trữ. `bracket` bảo đảm cố gắng release, **không tự làm các tác dụng phụ trước đó có tính nguyên tử**.

## 19. Kiểm thử vòng đời tài nguyên bằng nhật ký sự kiện

Ta có thể xây một tài nguyên giả để theo dõi các lần acquire, use và release:

~~~ts
type TestResource = {
  use(): string;
  close(): void;
};

function fakeResource(events: string[]): TestResource {
  events.push("acquire");
  let closed = false;

  return {
    use() {
      if (closed) throw new Error("Đã đóng");
      events.push("use");
      return "ok";
    },
    close() {
      if (closed) throw new Error("Đóng hai lần");
      closed = true;
      events.push("release");
    }
  };
}

const events: string[] = [];
const value = withResource(
  () => fakeResource(events),
  resource => resource.use(),
  resource => resource.close()
);

console.assert(value === "ok");
console.assert(
  events.join(",") === "acquire,use,release"
);
~~~

Thử nhánh lỗi:

~~~ts
const failures: string[] = [];
try {
  withResource(
    () => fakeResource(failures),
    _resource => {
      failures.push("use-failed");
      throw new Error("Lỗi xử lý");
    },
    resource => resource.close()
  );
} catch (error) {
  console.assert(error instanceof Error);
}

console.assert(
  failures.join(",") === "acquire,use-failed,release"
);
~~~

Đây là phép kiểm tra **hành vi** của mã quản lý phạm vi, không chỉ kiểm tra giá trị trả về. Nếu callback ghi log, gọi mạng hoặc thay đổi biến ngoài, việc quan sát các sự kiện là cần thiết để khẳng định các tài nguyên không bị dùng sai vòng đời.

### Ma trận kiểm thử khuyến nghị

| Kịch bản | Điều cần xác minh |
|---|---|
| Acquire thất bại ngay | Use/release không được gọi với tài nguyên chưa tạo |
| Acquire mở một phần rồi lỗi | Phần đã mở được dọn tại chính phạm vi acquire |
| Use thành công | Release chạy trước khi trả kết quả |
| Use ném lỗi | Release vẫn chạy |
| Release ném lỗi | Lỗi cleanup được báo đúng chính sách |
| Use và release cùng lỗi | Không mất thông tin lỗi quan trọng |
| Có hai tài nguyên phụ thuộc | Đóng theo thứ tự ngược |
| Mở tài nguyên thứ hai thất bại | Tài nguyên thứ nhất vẫn được đóng |
| Callback trả handle/iterator lười | Phát hiện dữ liệu thoát khỏi phạm vi sở hữu |
| Hai tác vụ cùng dùng một handle | Không đóng sai chủ hoặc dùng sau khi đóng |
| Hủy trong lúc I/O đang chờ | Thao tác thật sự thoát khi hỗ trợ và release hoàn tất |

## 20. Đánh đổi trong thiết kế phần mềm

### Độ an toàn và sự thuận tiện

API callback/bracket có ranh giới vòng đời rõ, nhưng có thể khiến người dùng khó trả một stream lười ra ngoài. API stream cho phép xử lý dần, nhưng **chuyển thêm trách nhiệm đóng** sang phía tiêu thụ. Chọn mô hình dựa trên yêu cầu nghiệp vụ và khả năng bảo đảm quyền sở hữu.

### Hiệu năng và chi phí cấp phát

Mở/đóng kết nối trên mỗi bản ghi có thể rất tốn kém. Connection pool có thể tái sử dụng kết nối vật lý; khi đó release ở phạm vi thường có nghĩa **trả connection về pool**, không nhất thiết đóng socket. Một hệ thống có thể tối ưu bằng cách dùng chung **pool** có quản lý, trong khi mỗi công việc mượn một **lease** với vòng đời riêng.

### Lỗi và tính nhất quán

Đóng handle thành công không đảo ngược tác dụng phụ đã xảy ra. Gửi email, ghi tệp, ghi cơ sở dữ liệu và phát sự kiện đều có thể đã tạo thay đổi bên ngoài. Khi cần rollback hoặc chính sách «đúng một lần» theo nghiệp vụ, phải bổ sung transaction, idempotency key, outbox hoặc cơ chế đối soát phù hợp.

### Cấu trúc dữ liệu bất biến

Dữ liệu bất biến giúp nhiều nơi cùng đọc an toàn, nhưng **tài nguyên bên ngoài vẫn có trạng thái**. Có thể mô tả yêu cầu đọc/ghi bằng dữ liệu bất biến rồi đưa nó vào một lớp điều phối có tác dụng phụ, thay vì cố xem connection hoặc lock như những giá trị có thể sao chép tùy ý.

## 21. Bài tập vận dụng

**Bài 1 — Tìm lỗi rò rỉ.** Hàm mở kết nối, gọi `query` rồi đóng. Nếu `query` ném lỗi, chuyện gì xảy ra? Hãy sửa bằng `try/finally`.

**Bài 2 — Thứ tự cleanup.** Một hàm mở tệp A rồi mở một đối tượng decoder B phụ thuộc A. Khi kết thúc, nên đóng B hay A trước? Nếu mở B lỗi thì phải làm gì?

**Bài 3 — Bất đồng bộ.** Vì sao trong `withResourceAsync` cần `return await use(resource)` và `await release(resource)`? Điều gì có thể xảy ra nếu thiếu một trong hai `await`?

**Bài 4 — Đóng quá sớm.** `withFile` trả kết quả của callback rồi đóng handle. Callback trả chính handle hoặc generator đọc handle sau này. Vi phạm nguyên tắc nào?

**Bài 5 — Quyền sở hữu.** Hai tác vụ sử dụng một kết nối `sharedConnection`, mỗi tác vụ đóng nó trong `finally` riêng. Nêu rủi ro và hai cách thiết kế an toàn hơn.

**Bài 6 — Lỗi kép.** `use` lỗi A, `release` lỗi B. Cần chọn chính sách báo lỗi nào để không làm mất thông tin? Nêu lợi ích và giới hạn của `AggregateError`.

**Bài 7 — Hủy.** Một `read()` không hỗ trợ `AbortSignal` và có thể chờ mãi. Người gọi gọi `abort()`. Có thể kết luận `finally` sẽ chạy ngay không? Cần thay đổi hợp đồng nào?

**Bài 8 — Tính thuần.** Trong ví dụ `exportReport`, phần nào có thể được kiểm thử như hàm thuần và phần nào cần kiểm thử bằng tài nguyên giả? Vì sao?

**Bài 9 — Giao dịch.** Một API `commit()` ném lỗi vì mất kết nối. Tại sao không thể khẳng định rollback chắc chắn đảo ngược tác dụng đã xảy ra?

**Bài 10 — Lazy resource.** Một generator mở tệp khi `next()` đầu tiên được gọi. Người dùng lấy một phần tử rồi không đọc tiếp hoặc gọi `return()`. Vì sao tài nguyên có thể vẫn còn mở?

### Gợi ý đáp án

1. Lời gọi `close` ở sau `query` sẽ bị bỏ qua khi `query` ném lỗi. Đặt `query` trong `try` và `close` trong `finally`.
2. Đóng B trước A vì B phụ thuộc vào A. Nếu mở B thất bại, vẫn đóng A ở phạm vi bên ngoài.
3. Chờ `use` hoàn tất trước khi đóng tài nguyên; chờ `release` hoàn tất trước khi báo kết quả. Nếu thiếu, thao tác có thể tiếp tục trên tài nguyên đã đóng hoặc lỗi cleanup bị bỏ qua.
4. Vi phạm phạm vi **sở hữu tài nguyên**: handle đã được giải phóng trước khi người dùng hoàn tất thao tác cần nó.
5. Một tác vụ có thể đóng kết nối khi tác vụ kia vẫn đọc/ghi. Có thể cấp lease riêng qua pool, hoặc đặt hai tác vụ trong một phạm vi chủ sở hữu chung và đóng sau khi cả hai hoàn tất.
6. Có thể giữ cả A và B trong `AggregateError` để chẩn đoán, hoặc lưu lỗi chính và báo lỗi cleanup ở kênh quan sát phù hợp. Cần bảo vệ thông tin nhạy cảm và quy định dạng lỗi công khai.
7. Không. `abort()` chỉ phát tín hiệu; nếu `read()` không thoát, cleanup chưa bắt đầu. Cần hỗ trợ ngắt I/O, driver hoặc cơ chế đóng phù hợp và đợi kết quả đóng.
8. `formatReportLine` biến đổi dữ liệu thuần; `exportReport` mở/đóng nguồn và đầu ra, nên cần stub/fake để quan sát số lần mở, ghi, đóng và đường lỗi.
9. Việc mất kết nối có thể làm kết quả commit không xác định; rollback sau đó có thể thất bại hoặc không còn tác dụng. Cần hợp đồng transaction và cơ chế đối soát/trạng thái từ hệ lưu trữ.
10. Generator đang tạm dừng sau `yield`, chưa đi đến `finally`. Việc chỉ giữ một phần kết quả không tự cho runtime biết phải đóng; consumer cần duyệt hết hoặc gọi phương thức đóng phù hợp.

## 22. Checklist trước khi đưa vào hệ thống

1. **Ai sở hữu?** Tài nguyên được tạo ở đâu, ai có quyền sử dụng và ai chịu trách nhiệm đóng?
2. **Khi nào acquire?** Có mở sớm hơn thời điểm thật sự cần không? Nếu mở một phần rồi lỗi, ai dọn?
3. **Đường thành công:** Release có được gọi và chờ xong trước khi trả kết quả không?
4. **Đường lỗi:** Use lỗi có chạy cleanup không? Cleanup lỗi có che mất lỗi xử lý không?
5. **Nhiều tài nguyên:** Thứ tự mở/đóng có phản ánh quan hệ phụ thuộc không?
6. **Async:** Các Promise use/release có được `await` đúng không?
7. **Cancellation:** Tín hiệu hủy có tác động đến I/O đang chờ thật sự không?
8. **Vòng đời dữ liệu:** Có iterator, closure hoặc handle nào thoát khỏi phạm vi đã đóng mà vẫn cần tài nguyên không?
9. **Chia sẻ:** Tài nguyên có được mượn/cho thuê theo hợp đồng rõ ràng thay vì các phạm vi cùng tự nhận sở hữu không?
10. **Tính nhất quán:** Release có khác commit/rollback không, có cần idempotency hay giao dịch không?
11. **Kiểm thử:** Đã mô phỏng acquire lỗi, use lỗi, release lỗi, dừng sớm và hủy chưa?
12. **Tách core–shell:** Phần tính toán có thể thuần và độc lập khỏi I/O đã được tách ra chưa?

Quản lý tài nguyên không chỉ là «nhớ gọi `close()`». Đó là việc đặt **cấp phát, sử dụng và giải phóng** dưới một **hợp đồng quyền sở hữu có phạm vi**, để mọi đường rời khỏi công việc đều có cơ chế cleanup rõ ràng. `try/finally` và mẫu `bracket` giúp biểu diễn hợp đồng ấy; các hàm thuần giúp phần xử lý dữ liệu còn lại dễ kiểm thử và hợp thành. Khi có I/O bất đồng bộ, hủy, nhiều tài nguyên hoặc giao dịch, thiết kế phải nói rõ **khi nào tài nguyên thật sự kết thúc**, **lỗi nào được báo**, và **tác dụng phụ nào không thể tự đảo ngược**.
