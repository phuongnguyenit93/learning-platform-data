# Xác định invariant để phát hiện chuyển trạng thái không hợp lệ

> **Chương:** Thiết kế trạng thái  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong một ứng dụng Angular, cùng một tính năng có thể nhận sự kiện từ nút bấm, HTTP, WebSocket, timer, router và NgRx Effects. Mỗi sự kiện đều có thể cập nhật trạng thái. Nếu chỉ viết `signal.set(...)` hoặc `store.dispatch(...)` khi nhận dữ liệu, UI có thể đi vào trạng thái **không hợp lệ dù từng dòng code riêng lẻ vẫn chạy**: progress vượt quá tổng số bản ghi, request cũ ghi đè request mới, màn hình báo hoàn thành sau lỗi kết nối, hoặc một entity đã bị xóa vẫn được chọn.

**Invariant** (bất biến trạng thái) là một điều kiện phải đúng đối với **mọi trạng thái hợp lệ có thể đạt tới**. Thiết kế invariant giúp phát hiện lỗi sớm tại ranh giới chuyển trạng thái, thay vì chờ template biểu hiện một tổ hợp dữ liệu mâu thuẫn.

Ví dụ, trong một tác vụ import có `processed` và `total`:

~~~text
Invariant: 0 <= processed <= total

Hợp lệ:   processed = 7,  total = 10
Không hợp lệ: processed = 12, total = 10
Không hợp lệ: processed = -1, total = 10
~~~

Nhưng invariant **không chỉ** là kiểm tra số học. Ngay cả khi `processed = 8` và `total = 10` đều hợp lệ, một event cũ có thể làm progress **giảm từ 9 xuống 8**. Muốn bắt lỗi đó cần thêm **quy tắc về chuyển trạng thái**, không chỉ kiểm tra snapshot cuối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **state invariant**, **transition invariant**, **precondition/postcondition** và **quy tắc thời gian** trong một workflow reactive.
2. Dùng **discriminated union** để loại bỏ những tổ hợp state vô nghĩa ngay từ type design.
3. Viết một hàm chuyển trạng thái **thuần**, kiểm tra input, trạng thái hiện hành và event rồi **chấp nhận hoặc từ chối** có lý do.
4. Bảo vệ state trước event **sai entity, sai thứ tự, revision cũ, request lỗi hoặc terminal đến muộn**.
5. Phân biệt kiểm tra type ở TypeScript với **kiểm tra runtime** đối với JSON/WebSocket/untrusted event.
6. Kết hợp invariant với Angular Signals, RxJS, `toSignal` và NgRx reducer/effect mà không tạo nhiều nơi ghi state.
7. Chọn cách xử lý vi phạm: từ chối event, báo lỗi lập trình, đối soát lại server hay ghi telemetry an toàn.
8. Viết unit test, bảng transition, marble test và integration test để chứng minh các state không hợp lệ **không thể được chấp nhận**.

## 1. Invariant là gì, và không phải là gì?

Một hệ thống có state `S` và tập sự kiện `E`. Mỗi sự kiện được áp dụng bằng một phép chuyển:

\[
\delta: S \times E \rightarrow S
\]

Gọi `P(s)` là predicate kiểm tra state. `P` là **invariant** nếu:

1. **Trạng thái khởi tạo thỏa:** `P(s₀) = true`.
2. **Mọi transition được phép bảo toàn:** với mọi `s` thỏa `P(s)` và event hợp lệ `e`, ta có `P(δ(s,e)) = true`.

Trong implementation production, transition có thể **từ chối event** thay vì tạo state mới:

~~~ts
type TransitionResult<S> =
  | { accepted: true; state: S }
  | { accepted: false; state: S; reason: string };
~~~

Khi bị từ chối, state cũ được giữ nguyên. Đây là một cách thực tế để bảo toàn invariant ở tầng client; nơi khác trong hệ thống vẫn có thể quyết định log, cảnh báo hoặc yêu cầu tải lại dữ liệu.

### 1.1. Bốn lớp điều kiện khác nhau

| Loại điều kiện | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **State invariant** | `0 <= processed <= total` | Một snapshot có hợp lệ không? |
| **Transition invariant** | Progress không được giảm trong cùng một job | `state trước → state sau` có hợp lệ không? |
| **Precondition của command** | Không nhận `start` khi đã running | Có được bắt đầu thao tác này ngay bây giờ không? |
| **Temporal/business invariant** | Chỉ event `jobSucceeded` từ server mới xác nhận thành công | Chuỗi sự kiện có chứng minh điều được hiển thị không? |

Một predicate snapshot không thể phát hiện mọi lỗi thời gian. Ví dụ:

~~~text
t0: processed = 9, total = 10
t1: processed = 8, total = 10
~~~

Cả hai snapshot thỏa `0 <= processed <= total`. Nhưng transition **9 → 8** vi phạm quy tắc progress không giảm. Do đó cần kiểm tra cả event lẫn trạng thái trước đó.

### 1.2. Invariant khác điều kiện hiển thị thông thường

`isLoading = true` không nhất thiết là một invariant; nó chỉ là giá trị hiện hành. Điều kiện `loading && success` **có thể** là trạng thái mâu thuẫn nếu domain chỉ cho phép một phase tại một thời điểm.

~~~ts
// Ba boolean độc lập cho phép 2^3 = 8 tổ hợp.
interface LoadFlags {
  loading: boolean;
  success: boolean;
  error: boolean;
}
~~~

Nếu nghiệp vụ thực chỉ có `idle / loading / success / error`, nhiều tổ hợp boolean là vô nghĩa. Dùng một union state làm giảm số trạng thái biểu diễn được:

~~~ts
type LoadState<T> =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; data: T }
  | { kind: 'error'; query: string; message: string };
~~~

Lúc này không thể tạo bằng code TypeScript hợp lệ một state đồng thời có `kind:'loading'` và `kind:'success'`. Type design hỗ trợ **đưa trạng thái sai ra khỏi không gian biểu diễn**.

Tuy nhiên TypeScript chỉ kiểm tra mã tại compile time; JSON từ server vẫn phải được xác thực runtime trước khi tin là `LoadState<T>`.

### 1.3. Luôn đặt invariant dựa trên hợp đồng nghiệp vụ

“Progress phải đúng 100% trước khi job thành công” có thể hợp lý nếu `processed` đếm **mọi bản ghi đã được xử lý**, kể cả dòng bị bỏ qua với lý do hợp lệ. Nhưng nếu `processed` chỉ đếm bản ghi đã nhập **thành công**, một job hoàn thành với 8/10 bản ghi và 2 bản ghi lỗi **không phải là vi phạm invariant**. Khi đó domain nên dùng:

~~~ts
interface ImportCounts {
  total: number;
  succeeded: number;
  rejected: number;
  pending: number;
}

// Ví dụ invariant phù hợp với contract này:
// succeeded + rejected + pending === total
~~~

Không sao chép invariant từ tên field một cách máy móc. Phải xác định **ý nghĩa, đơn vị, ràng buộc và trường hợp biên** trước khi viết predicate.

## 2. Các bước xác định invariant từ yêu cầu

Một cách hiệu quả là thực hiện theo thứ tự:

1. **Chọn aggregate/owner:** state thuộc một entity, một trang, một feature hay toàn ứng dụng?
2. **Liệt kê các trạng thái có nghĩa:** idle, running, succeeded, failed, unknown... tùy workflow.
3. **Viết các ràng buộc đúng mọi lúc:** không âm, không vượt total, ID nhất quán, không mất dữ liệu cần thiết.
4. **Liệt kê các event/command có thể đến:** từ UI, API, push event, timer và route.
5. **Vẽ các cạnh được phép trong state graph:** event nào cho phép chuyển phase nào?
6. **Xác định điều kiện thứ tự và phiên bản:** request ID, entity ID, revision và event đến muộn.
7. **Định nghĩa phản ứng khi vi phạm:** reject, ignore stale, reconcile hay fail fast.
8. **Viết test cho cả đường hợp lệ lẫn đường bị từ chối.**

### 2.1. Ví dụ yêu cầu import

Giả định một API nhập dữ liệu có hợp đồng rõ:

- Mỗi job có `jobId` riêng và một tổng số bản ghi `total > 0`.
- Server phát event `jobAccepted` khi đã chấp nhận job.
- Server phát `progressReported` với `processed` là số bản ghi **đã xử lý xong**.
- Trong cùng job, `processed` không giảm; luôn từ `0` đến `total`.
- Mỗi event thay đổi state có `revision` nguyên dương **tăng nghiêm ngặt** cho job đó.
- Server phát `jobSucceeded` riêng biệt sau khi xử lý hết `total` bản ghi.
- Server có thể phát `jobFailed`, kể cả sau khi progress đã đạt 100% nếu bước commit cuối thất bại.
- Sau khi job vào phase terminal, những event progress đến muộn không được làm phase quay lại running.
- Sau khi một phiên theo dõi kết thúc, thao tác `resetRequested` có thể đưa UI về idle; **reset UI không tự hủy job trên server**.

Với bài học này, `total=0` không được chấp nhận ở event `jobAccepted`; một sản phẩm cho phép import rỗng cần định nghĩa thêm luồng `empty/no-op succeeded` rõ ràng.

### 2.2. Bảng invariant ứng với yêu cầu

| Mã | Invariant | Phạm vi |
| --- | --- | --- |
| I1 | `idle` không chứa `jobId` hoặc progress cũ | State shape |
| I2 | Running/terminal phải có `jobId` không rỗng | State data |
| I3 | `total` là số nguyên an toàn dương | State data |
| I4 | `processed` là số nguyên trong `[0,total]` | State data |
| I5 | `revision` là số nguyên an toàn, không âm | State data |
| I6 | Progress của cùng job không được giảm | Transition |
| I7 | Event của job khác không được sửa state hiện hành | Correlation |
| I8 | Event revision cũ hoặc trùng không được ghi đè state mới | Temporal |
| I9 | Chỉ `jobSucceeded` hợp lệ mới đưa phase sang succeeded | Business |
| I10 | Không còn progress transition sau succeeded/failed | Terminal |
| I11 | `resetRequested` không được mặc nhiên hủy job running | Ownership |

Đây là **tập ràng buộc cụ thể** để team review, test và quan sát. Sau này nếu API thay đổi cách đánh revision hoặc ý nghĩa processed, phải cập nhật cả code và test.

## 3. Thiết kế state bằng discriminated union

Một bản nháp sai thường bắt đầu như sau:

~~~ts
interface ImportStateBroken {
  isRunning: boolean;
  isDone: boolean;
  hasError: boolean;
  jobId?: string;
  processed?: number;
  total?: number;
  reason?: string;
}
~~~

Với kiểu này, TypeScript không cấm:

~~~ts
const impossible: ImportStateBroken = {
  isRunning: true,
  isDone: true,
  hasError: true,
  processed: 500,
  total: 100
};
~~~

Ba boolean độc lập và optional fields để ngỏ quá nhiều trạng thái không hợp lệ. Thay bằng union:

~~~ts
type ImportState =
  | { kind: 'idle' }
  | {
      kind: 'running';
      jobId: string;
      revision: number;
      processed: number;
      total: number;
    }
  | {
      kind: 'succeeded';
      jobId: string;
      revision: number;
      processed: number;
      total: number;
      completedAt: string;
    }
  | {
      kind: 'failed';
      jobId: string;
      revision: number;
      processed: number;
      total: number;
      message: string;
    };

const INITIAL_IMPORT_STATE: ImportState = { kind: 'idle' };
~~~

Khi `kind='idle'`, TypeScript không cho đọc `state.jobId` nếu chưa narrowing. Khi `kind='succeeded'`, `completedAt` bắt buộc có. UI không còn phải giải mã ba boolean mâu thuẫn.

### 3.1. Quy tắc shape chưa đủ

Union vẫn cho phép:

~~~ts
const invalidRunning: ImportState = {
  kind: 'running',
  jobId: 'job-42',
  revision: 3,
  processed: -1,
  total: 10
};
~~~

TypeScript biết `processed` là number nhưng không tự suy ra `processed >= 0`. Vì thế cần **runtime invariant check** ở ranh giới tạo state.

### 3.2. Kiểm tra snapshot bằng predicate thuần

~~~ts
function isSafeNonNegativeInteger(value: number): boolean {
  return Number.isSafeInteger(value) && value >= 0;
}

function stateInvariantErrors(state: ImportState): string[] {
  if (state.kind === 'idle') return [];

  const errors: string[] = [];

  if (state.jobId.trim().length === 0) {
    errors.push('jobId must not be empty');
  }
  if (!Number.isSafeInteger(state.total) || state.total <= 0) {
    errors.push('total must be a positive safe integer');
  }
  if (!isSafeNonNegativeInteger(state.processed)) {
    errors.push('processed must be a nonnegative safe integer');
  }
  if (state.processed > state.total) {
    errors.push('processed must not exceed total');
  }
  if (!isSafeNonNegativeInteger(state.revision)) {
    errors.push('revision must be nonnegative');
  }

  if (state.kind === 'succeeded') {
    if (state.processed !== state.total) {
      errors.push('succeeded state must account for every record');
    }
    if (state.completedAt.trim().length === 0 ||
        Number.isNaN(Date.parse(state.completedAt))) {
      errors.push('completedAt must be a valid timestamp');
    }
  }

  if (state.kind === 'failed' &&
      state.message.trim().length === 0) {
    errors.push('failure message must not be empty');
  }

  return errors;
}
~~~

Hàm trả danh sách lỗi để test và debug. Khi đã chấp nhận event, state mới **phải** vượt qua kiểm tra. Đừng dùng `isValid = stateInvariantErrors(state).length === 0` như một cờ editable khác; đó là derived predicate.

**Lưu ý về mã runtime:** hàm này giả định object đầu vào **đã được nhận diện đúng shape của `ImportState`**. Nếu object lấy trực tiếp từ JSON/unknown hoặc bị ép kiểu bằng `as ImportState`, một property không đúng kiểu có thể làm `.trim()` throw. Hãy parse/validate dữ liệu không đáng tin trước khi dùng predicate này (mục 7).

### 3.3. Một số invariant được mã hóa ngay trong kiểu

| Ràng buộc | TypeScript có giúp không? | Cần runtime không? |
| --- | --- | --- |
| Idle không có progress fields | Có, bằng discriminated union | Cần khi nhận JSON |
| Succeeded bắt buộc có completedAt | Có | Cần kiểm tra giá trị hợp lệ |
| processed không âm | Không với `number` thường | Có |
| revision luôn tăng | Không, vì phụ thuộc state trước | Có trong transition |
| event đúng jobId | Không, phụ thuộc context | Có |
| terminal không quay lại running | Có thể giới hạn một phần bằng API | Có tại transition |

Hệ thống mạnh kết hợp **type-level restrictions** và **runtime transition rules**, chứ không chỉ chọn một trong hai.

## 4. Vẽ đồ thị chuyển trạng thái trước khi viết Effect

~~~mermaid
stateDiagram-v2
  [*] --> idle
  idle --> running: jobAccepted
  running --> running: progressReported hợp lệ
  running --> succeeded: jobSucceeded + processed=total
  running --> failed: jobFailed
  succeeded --> idle: resetRequested
  failed --> idle: resetRequested
~~~

Không có cạnh:

- `idle → succeeded` nếu chưa có `jobAccepted`.
- `running → idle` chỉ vì user đóng màn hình.
- `succeeded → running` từ một progress event đến muộn.
- `failed → succeeded` chỉ vì HTTP connection tự reconnect.

Những cạnh **không có trong đồ thị** chính là các transition phải từ chối hoặc chuyển qua một workflow/domain event khác được thiết kế riêng.

### 4.1. Sự kiện user và sự kiện server không đồng nghĩa

Người dùng nhấn nút “Bắt đầu import” chỉ phát **ý định yêu cầu tạo job**. Nó không chứng minh server đã chấp nhận job. Trong ví dụ state machine, `jobAccepted` phải đến từ response/event được xác minh của backend.

Nếu cần hiển thị thời gian chờ khi tạo job, mở rộng mô hình thêm phase `starting` và `unconfirmed` theo hợp đồng lệnh ghi; không tự gắn `running` khi click.

### 4.2. Progress 100% chưa phải terminal success

Giả sử `processed = total = 10` nhưng job vẫn ở phase `running`. Đây là một state **hợp lệ** nếu server cần commit/kết thúc chính thức. UI có thể hiển thị 100% tiến độ xử lý, nhưng **không** hiển thị “Import thành công” trước event `jobSucceeded`.

Nếu sau đó server phát `jobFailed` vì commit thất bại, state đi từ running sang failed mà không vi phạm invariant. Cách phân biệt phase và progress ngăn việc suy luận thành công sai từ một con số.

## 5. Viết hàm transition thuần có kết quả chấp nhận/từ chối

Hàm transition là nơi **duy nhất** quyết định một event có được thay đổi state hay không. Nó không gọi HTTP, không mutate Signal và không hiển thị toast.

### 5.1. Định nghĩa event và lý do từ chối

~~~ts
type ImportEvent =
  | {
      type: 'jobAccepted';
      jobId: string;
      total: number;
    }
  | {
      type: 'progressReported';
      jobId: string;
      revision: number;
      processed: number;
    }
  | {
      type: 'jobSucceeded';
      jobId: string;
      revision: number;
      completedAt: string;
    }
  | {
      type: 'jobFailed';
      jobId: string;
      revision: number;
      message: string;
    }
  | { type: 'resetRequested' };

type RejectReason =
  | 'NOT_IDLE'
  | 'NOT_RUNNING'
  | 'NOT_TERMINAL'
  | 'INVALID_PAYLOAD'
  | 'WRONG_JOB'
  | 'STALE_REVISION'
  | 'PROGRESS_REGRESSION'
  | 'PROGRESS_OVER_TOTAL'
  | 'NOT_ALL_PROCESSED';

type ImportTransitionResult =
  | { accepted: true; state: ImportState }
  | {
      accepted: false;
      state: ImportState;
      reason: RejectReason;
    };
~~~

**Tại sao một event có `jobId` và `revision`?** Một UI có thể nhận dữ liệu từ kết nối bị trễ, từ một stream đã đóng hoặc từ response của lần tải cũ. Không thể biết event nào còn hợp lệ chỉ từ `processed`. `jobId` xác định entity, `revision` định nghĩa thứ tự có thể kiểm tra.

### 5.2. Helper bảo toàn invariant sau mọi chuyển đổi

~~~ts
function assertNever(value: never): never {
  throw new Error('Unhandled event: ' + String(value));
}

function committed(state: ImportState): ImportTransitionResult {
  const errors = stateInvariantErrors(state);
  if (errors.length > 0) {
    // Đây là lỗi của implementation transition, không phải
    // một event business bình thường cần che bằng fallback.
    throw new Error(
      'Transition produced invalid state: ' + errors.join('; ')
    );
  }

  return { accepted: true, state };
}
~~~

Một event không hợp lệ theo business policy nên **bị từ chối có lý do**. Nhưng nếu code của chính reducer tạo ra state trái invariant, đó là **bug lập trình**. Test phải phát hiện, không nên âm thầm sửa số liệu hoặc bỏ qua.

### 5.3. Transition implementation

~~~ts
function transitionImport(
  state: ImportState,
  event: ImportEvent
): ImportTransitionResult {
  const reject = (
    reason: RejectReason
  ): ImportTransitionResult => ({
    accepted: false,
    state,
    reason
  });

  // Chỉ reset sau terminal; reset UI không hủy job đang chạy.
  if (event.type === 'resetRequested') {
    if (state.kind !== 'succeeded' &&
        state.kind !== 'failed') {
      return reject('NOT_TERMINAL');
    }
    return committed({ kind: 'idle' });
  }

  // Job mới chỉ được chấp nhận khi state hiện hành idle.
  if (event.type === 'jobAccepted') {
    if (state.kind !== 'idle') return reject('NOT_IDLE');
    if (event.jobId.trim().length === 0 ||
        !Number.isSafeInteger(event.total) ||
        event.total <= 0) {
      return reject('INVALID_PAYLOAD');
    }

    return committed({
      kind: 'running',
      jobId: event.jobId,
      revision: 0,
      processed: 0,
      total: event.total
    });
  }

  // Sau hai nhánh trên, các event còn lại đều là event
  // của một job phải đang trong phase running.
  if (state.kind !== 'running') {
    return reject('NOT_RUNNING');
  }
  if (event.jobId !== state.jobId) {
    return reject('WRONG_JOB');
  }

  if (!Number.isSafeInteger(event.revision) ||
      event.revision < 1) {
    return reject('INVALID_PAYLOAD');
  }
  if (event.revision <= state.revision) {
    return reject('STALE_REVISION');
  }

  switch (event.type) {
    case 'progressReported': {
      if (!isSafeNonNegativeInteger(event.processed)) {
        return reject('INVALID_PAYLOAD');
      }
      if (event.processed < state.processed) {
        return reject('PROGRESS_REGRESSION');
      }
      if (event.processed > state.total) {
        return reject('PROGRESS_OVER_TOTAL');
      }

      return committed({
        ...state,
        processed: event.processed,
        revision: event.revision
      });
    }

    case 'jobSucceeded': {
      if (event.completedAt.trim().length === 0 ||
          Number.isNaN(Date.parse(event.completedAt))) {
        return reject('INVALID_PAYLOAD');
      }
      if (state.processed !== state.total) {
        return reject('NOT_ALL_PROCESSED');
      }

      return committed({
        kind: 'succeeded',
        jobId: state.jobId,
        revision: event.revision,
        processed: state.processed,
        total: state.total,
        completedAt: event.completedAt
      });
    }

    case 'jobFailed': {
      if (event.message.trim().length === 0) {
        return reject('INVALID_PAYLOAD');
      }

      return committed({
        kind: 'failed',
        jobId: state.jobId,
        revision: event.revision,
        processed: state.processed,
        total: state.total,
        message: event.message
      });
    }

    default:
      return assertNever(event);
  }
}
~~~

**Các hành vi đã được xác định rõ:**

- `jobAccepted` đặt `processed=0` và `revision=0`; event tiếp theo phải có revision lớn hơn.
- Progress cùng giá trị `processed` nhưng revision cao hơn **được phép**: đó có thể là một snapshot mới không đổi số lượng.
- Progress có revision cũ, giảm processed hoặc vượt total **bị từ chối**, state cũ được giữ.
- Event `jobSucceeded` phải đến khi đã xử lý hết số lượng theo **hợp đồng ví dụ**, và chỉ event ấy mới thay phase thành succeeded.
- Event `jobFailed` vẫn có thể được chấp nhận khi processed đã bằng total vì commit cuối có thể thất bại.
- Sau terminal, mọi progress/success/failure đến muộn **không có cạnh transition hợp lệ**.
- Reset khi running không được chấp nhận; nếu cần **hủy job trên server**, phải định nghĩa command và response hủy riêng.

### 5.4. Kết quả từ chối không được làm state mới bị sai

~~~ts
const start = transitionImport(
  { kind: 'idle' },
  { type: 'jobAccepted', jobId: 'J1', total: 10 }
);

if (start.accepted) {
  const invalid = transitionImport(start.state, {
    type: 'progressReported',
    jobId: 'J1',
    revision: 1,
    processed: 12
  });

  console.log(invalid.accepted); // false
  console.log(invalid.state);    // Vẫn là running, processed=0
}
~~~

Không biến invalid event thành một “success giả” như `processed = Math.min(input, total)` nếu server chưa định nghĩa việc clamp là hợp lệ. Clamp sẽ **che dữ liệu sai từ backend** và khiến việc điều tra lỗi khó hơn.

### 5.5. Cần kiểm tra cả state đầu vào

Hàm `transitionImport` được thiết kế để chỉ nhận **state hợp lệ do owner tạo ra**. Nếu một bên ngoài có thể gọi nó với object bị mutate hoặc JSON chưa parse, invariant có thể đã sai **trước** event mới. Vì vậy:

~~~ts
function safelyTransition(
  state: ImportState,
  event: ImportEvent
): ImportTransitionResult {
  const currentErrors = stateInvariantErrors(state);
  if (currentErrors.length) {
    throw new Error(
      'State owner is already corrupted: ' +
      currentErrors.join('; ')
    );
  }

  return transitionImport(state, event);
}
~~~

Ở production, có thể đặt assertion này trong test/dev build hoặc tại boundary quan trọng để tránh quá nhiều phép kiểm tra runtime. Nhưng nếu nguồn vào là **dữ liệu bên ngoài**, vẫn phải validate dữ liệu thực tế thay vì bỏ qua vì performance.

## 6. Temporal invariant: thứ tự, correlation ID và kết quả đến muộn

Một state hợp lệ ở thời điểm hiện tại có thể bị phá bởi event được tạo **trong một bối cảnh cũ**. Các quy tắc về thời gian cần được thiết kế riêng.

### 6.1. Hai job trùng progress nhưng khác danh tính

~~~text
Job J1 running: revision=4, processed=7/10
User chuyển sang theo dõi job J2 (sau workflow reset/chọn job)
Event J1 đến muộn: revision=5, processed=9/10
~~~

Ngay cả khi `9/10` hợp lệ về mặt số học, nó **không được** ghi vào state của J2. `jobId` là một phần của invariant transition. Điều này tương tự response GET của query A không được ghi đè state query B.

### 6.2. Revision cũ hoặc trùng

~~~text
State: J1, revision 8, processed 60/100
Event: J1, revision 7, processed 65/100  -> từ chối
Event: J1, revision 8, processed 70/100  -> từ chối
Event: J1, revision 9, processed 65/100  -> chấp nhận
~~~

Ở ví dụ này, revision **tăng nghiêm ngặt**; cả event 7 và 8 đều không thể cập nhật state đã ở revision 8. Event 9 được phép dù processed chỉ tăng từ 60 lên 65. 

Nếu backend chỉ cung cấp timestamp không có version ổn định, không mặc nhiên so sánh timestamp client để giải quyết đồng thời. Cần hợp đồng ordering/correlation rõ hoặc lấy lại snapshot authoritative từ server.

### 6.3. Revision nhảy có được không?

Từ revision 3 nhận revision 7 có thể hợp lệ nếu mỗi event progress là một **snapshot tuyệt đối** của processed. Nhưng nếu event chỉ chứa delta, ví dụ `{incrementBy: 2}`, bỏ mất revision 4–6 có thể khiến state thiếu cập nhật.

**Quy tắc ví dụ trong bài:** progress event mang `processed` tuyệt đối, nên chỉ cần revision **lớn hơn** revision hiện hành. Khi chuyển sang delta events, cần bảo đảm sequence liền mạch hoặc có cách đồng bộ lại từ snapshot server; không tái sử dụng reducer cũ mà không xét hợp đồng.

### 6.4. Thứ tự từ client chưa chắc là thứ tự commit

Với thao tác ghi, client có thể:

~~~text
Gửi PUT A ----> server xử lý chậm
Gửi PUT B ----> server xử lý nhanh, commit version=12
Response B về trước
Response A về sau
~~~

Nếu state client chỉ dùng `lastResponseWins`, response A có thể làm UI quay về dữ liệu cũ. Ngay cả `switchMap` hủy subscription A cũng **không bảo đảm server không commit A**. Cần operation ID/expected version, logic conflict và kết quả authoritative từ backend.

### 6.5. Event đã terminal không hồi sinh workflow

Sau `jobSucceeded`, state terminal phải là **absorbing** đối với các event progress cũ. Trong mẫu trên, chỉ `resetRequested` hợp lệ để trở về idle; không có event “resume running” từ succeeded.

Nếu product cho phép **retry job thất bại**, retry phải tạo một logical operation/job mới hoặc một phase cụ thể có ngữ nghĩa rõ. Đừng tái sử dụng `jobId` và revision cũ mà không có hợp đồng vì event từ lần trước có thể trộn vào phiên mới.

## 7. Kiểu TypeScript không thay runtime validation

Event đến từ WebSocket, HTTP JSON hoặc storage có type **`unknown` ở biên thực tế**. Mã TypeScript:

~~~ts
const event = JSON.parse(payload) as ImportEvent;
~~~

chỉ **ép compiler tin bạn**, không xác minh property tồn tại, number có hợp lệ hay `jobId` có đúng kiểu. Event như `{ type: 'jobAccepted', jobId: 42, total: -5 }` vẫn lọt qua assertion ở compile time.

### 7.1. Một parser minh họa cho nguồn không tin cậy

~~~ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value)
  );
}

function validId(value: unknown): value is string {
  return typeof value === 'string' &&
    value.trim().length > 0;
}

function positiveInteger(value: unknown): value is number {
  return typeof value === 'number' &&
    Number.isSafeInteger(value) &&
    value > 0;
}

function nonnegativeInteger(value: unknown): value is number {
  return typeof value === 'number' &&
    Number.isSafeInteger(value) &&
    value >= 0;
}

function parseImportEvent(raw: unknown): ImportEvent | null {
  if (!isRecord(raw)) return null;

  switch (raw['type']) {
    case 'jobAccepted':
      if (!validId(raw['jobId']) ||
          !positiveInteger(raw['total'])) return null;
      return {
        type: 'jobAccepted',
        jobId: raw['jobId'],
        total: raw['total']
      };

    case 'progressReported':
      if (!validId(raw['jobId']) ||
          !positiveInteger(raw['revision']) ||
          !nonnegativeInteger(raw['processed'])) return null;
      return {
        type: 'progressReported',
        jobId: raw['jobId'],
        revision: raw['revision'],
        processed: raw['processed']
      };

    case 'jobSucceeded':
      if (!validId(raw['jobId']) ||
          !positiveInteger(raw['revision']) ||
          typeof raw['completedAt'] !== 'string' ||
          Number.isNaN(Date.parse(raw['completedAt']))) {
        return null;
      }
      return {
        type: 'jobSucceeded',
        jobId: raw['jobId'],
        revision: raw['revision'],
        completedAt: raw['completedAt']
      };

    case 'jobFailed':
      if (!validId(raw['jobId']) ||
          !positiveInteger(raw['revision']) ||
          !validId(raw['message'])) return null;
      return {
        type: 'jobFailed',
        jobId: raw['jobId'],
        revision: raw['revision'],
        message: raw['message']
      };

    case 'resetRequested':
      return { type: 'resetRequested' };

    default:
      return null;
  }
}
~~~

Parser chuyển dữ liệu untrusted sang kiểu event **chỉ khi cấu trúc cơ bản hợp lệ**. Hàm `transitionImport` tiếp tục kiểm tra những điều mà parser không thể biết: **state trước, jobId hiện hành, revision hiện hành và progress không giảm**.

Trong sản phẩm thật có thể dùng một runtime schema validator của dự án; quan trọng là có **hai bước rõ ràng**: *dữ liệu đúng shape* và *event hợp lệ trong workflow hiện tại*.

### 7.2. Không để external event giả dạng user intent

Trong mô hình ví dụ, `resetRequested` là **ý định từ UI**. Nếu parser được dùng trực tiếp cho WebSocket mà vẫn chấp nhận `resetRequested`, server hoặc một message lỗi có thể reset state client ngoài ý muốn.

Nên tách nguồn:

~~~ts
type ServerImportEvent =
  Exclude<ImportEvent, { type: 'resetRequested' }>;

function parseServerEvent(raw: unknown): ServerImportEvent | null {
  const parsed = parseImportEvent(raw);
  if (!parsed || parsed.type === 'resetRequested') return null;
  return parsed;
}
~~~

Ranh giới này giúp event domain từ server không có quyền kích hoạt command cục bộ không thuộc hợp đồng. Một thực thi nghiêm ngặt hơn còn cần xác thực session, authorization, expected job ID và schema version.

### 7.3. Không sửa dữ liệu sai bằng cách im lặng đổi nghĩa

Các cách sửa “cho qua” thường nguy hiểm:

~~~ts
// Anti-pattern: che dữ liệu backend sai.
const processed = Math.max(0, Math.min(rawProcessed, total));

// Anti-pattern: nếu event của job khác thì tự đổi active job.
this.activeJobId.set(event.jobId);
~~~

Nếu contract cho phép xử lý dữ liệu bất thường bằng normalization, hãy **định nghĩa rõ normalization ở boundary** và test. Không để một lỗi transport hay schema trở thành chuyển state nghiệp vụ bình thường mà không có dấu hiệu giám sát.

## 8. Áp dụng transition invariant trong Angular Signals

Angular Signals giúp trạng thái hiện hành và các giá trị dẫn xuất cập nhật dễ dàng. Nhưng `signal.set`/`signal.update` **không tự kiểm tra tính hợp lệ của phase hoặc event**. Cần xác định một state owner sở hữu duy nhất phép ghi.

### 8.1. Một service local giữ writable Signal riêng tư

~~~ts
import { computed, Injectable, signal } from '@angular/core';

interface ImportVm {
  phase: ImportState['kind'];
  percent: number;
  statusText: string;
  canReset: boolean;
}

function toImportVm(state: ImportState): ImportVm {
  switch (state.kind) {
    case 'idle':
      return {
        phase: 'idle',
        percent: 0,
        statusText: 'Chưa theo dõi tác vụ import.',
        canReset: false
      };

    case 'running':
      return {
        phase: 'running',
        percent: Math.round(
          (state.processed * 100) / state.total
        ),
        statusText:
          'Đã xử lý ' + state.processed +
          '/' + state.total + ' bản ghi.',
        canReset: false
      };

    case 'succeeded':
      return {
        phase: 'succeeded',
        percent: 100,
        statusText: 'Tác vụ đã hoàn tất theo xác nhận server.',
        canReset: true
      };

    case 'failed':
      return {
        phase: 'failed',
        percent: Math.round(
          (state.processed * 100) / state.total
        ),
        statusText: 'Tác vụ không hoàn tất thành công.',
        canReset: true
      };

    default:
      return assertNever(state);
  }
}

@Injectable()
export class ImportStateOwner {
  private readonly _state = signal<ImportState>(
    INITIAL_IMPORT_STATE
  );
  private readonly _lastReject = signal<
    RejectReason | 'MALFORMED_EVENT' | null
  >(null);

  readonly state = this._state.asReadonly();
  readonly lastReject = this._lastReject.asReadonly();
  readonly vm = computed(() => toImportVm(this._state()));

  dispatch(event: ImportEvent): boolean {
    const outcome = transitionImport(this._state(), event);

    if (!outcome.accepted) {
      this._lastReject.set(outcome.reason);
      return false;
    }

    this._lastReject.set(null);
    this._state.set(outcome.state);
    return true;
  }

  acceptServerPayload(raw: unknown): boolean {
    const event = parseServerEvent(raw);
    if (!event) {
      this._lastReject.set('MALFORMED_EVENT');
      return false;
    }
    return this.dispatch(event);
  }

  resetSession(): boolean {
    return this.dispatch({ type: 'resetRequested' });
  }
}
~~~

Điểm quan trọng là **component không có writable Signal** để tự sửa phase/progress. Nó chỉ gọi `dispatch` hoặc method có ý nghĩa nghiệp vụ; `transitionImport` bảo vệ invariants trước khi state đổi. `computed` tạo ViewModel **thuần**, không gửi HTTP hay cập nhật Signal từ bên trong.

### 8.2. Component và template chỉ đọc ViewModel

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';

@Component({
  selector: 'app-import-status',
  standalone: true,
  providers: [ImportStateOwner],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @let view = owner.vm();

    <h2>Trạng thái import</h2>
    <p role="status">{{ view.statusText }}</p>

    @if (view.phase !== 'idle') {
      <progress [value]="view.percent" max="100">
        {{ view.percent }}%
      </progress>
    }

    @if (view.phase === 'failed') {
      <p role="alert">Import gặp lỗi.</p>
    }

    <button type="button"
            [disabled]="!view.canReset"
            (click)="resetSession()">
      Đặt lại màn hình
    </button>
  `
})
export class ImportStatusComponent {
  readonly owner = inject(ImportStateOwner);

  resetSession(): void {
    this.owner.resetSession();
  }
}
~~~

Với `providers:[ImportStateOwner]`, mỗi instance component có owner riêng. Nếu muốn nhiều component cùng theo dõi một job, cung cấp owner ở parent/feature injector chung thay vì tạo nhiều instances có state không đồng bộ.

### 8.3. Không để template tự suy ra success từ 100%

~~~html
<!-- Sai nếu 100% progress chưa phải jobSucceeded. -->
@if (owner.vm().percent === 100) {
  <p>Import thành công.</p>
}
~~~

Đúng hơn:

~~~html
@if (owner.vm().phase === 'succeeded') {
  <p>Import thành công.</p>
}
~~~

Mã `toImportVm` còn giữ `phase='running'` khi progress đạt 100% nhưng chưa có terminal event. Một trường `percent` chỉ phản ánh tỷ lệ, **không phải trạng thái nghiệp vụ**.

### 8.4. `asReadonly()` chưa phải deep-freeze

Ở ví dụ này, state chỉ gồm primitive values nên việc expose `asReadonly()` tương đối dễ kiểm soát. Nếu state chứa array/object nested và consumer có thể mutate reference, `asReadonly()` **không đóng băng sâu** object. Hãy sử dụng immutable updates, defensive boundaries và điều kiện transition ở một owner duy nhất.

## 9. RxJS: invariant phải được bảo toàn ở mọi emission

Một Observable phát events theo thời gian. RxJS giúp điều phối subscription và concurrency; còn **quy tắc state hợp lệ** vẫn nên là hàm thuần có thể test độc lập.

### 9.1. Dùng `scan` để biến event stream thành state stream

~~~ts
import {
  map,
  Observable,
  scan,
  startWith
} from 'rxjs';

function importStates(
  events$: Observable<ImportEvent>
): Observable<ImportState> {
  return events$.pipe(
    scan(
      (state: ImportState, event: ImportEvent) =>
        transitionImport(state, event).state,
      INITIAL_IMPORT_STATE
    ),
    startWith(INITIAL_IMPORT_STATE)
  );
}
~~~

Mỗi event tạo **đúng một bước kiểm tra**. Nếu transition bị từ chối, hàm trả state cũ; subscriber vẫn có thể nhận lại cùng reference. Với Signal mặc định, khi set lại cùng reference, derived values có thể không cập nhật vì không có thay đổi thực tế, và điều đó là **đúng** khi state phải được giữ nguyên.

Tuy nhiên, stream ở trên **không bộc lộ lý do từ chối**. Nếu cần giám sát, quản lý một stream `TransitionResult` và tách state/rejection hoặc dùng một state owner có diagnostics riêng, tránh gọi `transitionImport` **hai lần** cho cùng một event ở hai pipeline không đồng bộ.

### 9.2. Tách `TransitionResult` khỏi state khi cần quan sát

~~~ts
import {
  filter,
  map,
  scan,
  share,
  startWith
} from 'rxjs';

const outcomes$ = events$.pipe(
  scan(
    (
      previous: ImportTransitionResult,
      event: ImportEvent
    ): ImportTransitionResult =>
      transitionImport(previous.state, event),
    { accepted: true, state: INITIAL_IMPORT_STATE }
      as ImportTransitionResult
  ),
  // Nhiều observers đồng thời dùng cùng một execution của scan.
  share()
);

const state$ = outcomes$.pipe(
  map(outcome => outcome.state),
  startWith(INITIAL_IMPORT_STATE)
);

const rejected$ = outcomes$.pipe(
  filter(
    (outcome): outcome is Extract<
      ImportTransitionResult,
      { accepted: false }
    > => !outcome.accepted
  )
);
~~~

Đoạn trên giả định `events$: Observable<ImportEvent>` đã được cung cấp. `share()` giúp các observers **đang cùng subscribe** dùng chung một lần thực thi `scan`, không tạo hai state machines độc lập. Nó **không phải durable state store hay replay cache**: nếu tất cả subscribers rời đi rồi kết nối lại, state accumulator có thể được khởi tạo lại. Nếu cần giữ state suốt vòng đời feature, một owner lâu sống như service Signal ở mục 8 thường dễ kiểm soát hơn.

### 9.3. `toSignal` là ranh giới đọc, không thay invariant

~~~ts
// Trong field initializer/injection context hợp lệ:
readonly importState = toSignal(
  importStates(this.importEvents$),
  { requireSync: true }
);

readonly vm = computed(() =>
  toImportVm(this.importState())
);
~~~

`requireSync:true` phù hợp vì `importStates` dùng `startWith(INITIAL_IMPORT_STATE)`, bảo đảm phát state ngay khi subscribe. Nó **không** tự làm các event từ WebSocket hay HTTP trở nên đồng bộ, và không tự xử lý lỗi nguồn.

Nếu `this.importEvents$` error chưa xử lý, `toSignal` có thể ném lỗi khi Signal được đọc. Với luồng job, nên mô hình hóa lỗi kết nối thành **trạng thái connection riêng**, không tự gắn `jobFailed` nếu backend chưa xác nhận job thất bại.

### 9.4. Hủy subscription không phải terminal event của job

Khi component bị destroy, `toSignal` hoặc `takeUntilDestroyed` có thể unsubscribe upstream. Điều đó chỉ nghĩa **client ngừng theo dõi**; server có thể vẫn đang chạy import.

Đừng viết:

~~~ts
// Anti-pattern: finalize chạy cả trên error và unsubscribe.
watchJob$.pipe(
  finalize(() => owner.dispatch({
    type: 'jobSucceeded',
    jobId: activeJobId,
    revision: currentRevision + 1,
    completedAt: new Date().toISOString()
  }))
);
~~~

Việc tự bịa `jobSucceeded` trong `finalize` là sai về nguồn chứng cứ. `finalize` phù hợp với cleanup/timing, không chứng minh success.

### 9.5. Phân biệt lỗi connection và lỗi domain

Một coordinator chỉ theo dõi **một job** có thể dùng:

~~~ts
import {
  DestroyRef,
  InjectionToken,
  inject,
  Injectable,
  signal
} from '@angular/core';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  catchError,
  EMPTY,
  Observable,
  tap
} from 'rxjs';

interface ImportTransport {
  watch(jobId: string): Observable<unknown>;
}

const IMPORT_TRANSPORT = new InjectionToken<ImportTransport>(
  'IMPORT_TRANSPORT'
);

type ConnectionState =
  | 'idle'
  | 'connected'
  | 'disconnected';

@Injectable()
export class ImportWatcher {
  private readonly transport = inject<ImportTransport>(
    IMPORT_TRANSPORT
  );
  private readonly owner = inject(ImportStateOwner);
  private readonly destroyRef = inject(DestroyRef);
  private readonly _connection = signal<ConnectionState>('idle');

  readonly connection = this._connection.asReadonly();

  // Được gọi sau khi jobAccepted đã được state owner chấp nhận.
  watchAcceptedJob(jobId: string): void {
    if (this.owner.state().kind !== 'running' ||
        this.owner.state().jobId !== jobId) {
      return;
    }

    this._connection.set('connected');
    this.transport.watch(jobId).pipe(
      tap(raw => this.owner.acceptServerPayload(raw)),
      catchError(() => {
        this._connection.set('disconnected');
        return EMPTY;
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe();
  }
}
~~~

**Giới hạn rõ của snippet:** `IMPORT_TRANSPORT` là injection token cần được ứng dụng provide bằng adapter thật; adapter streaming phải xác định cách reconnect và không được gọi `watchAcceptedJob` lặp để tạo nhiều subscriptions cùng job. Đây là phác thảo ranh giới source/owner, không phải một socket client hoàn chỉnh.

Lỗi transport chỉ cập nhật `connection='disconnected'`. `ImportStateOwner` vẫn giữ `running` vì **chưa có event `jobFailed` được xác thực**. Khi cần nối lại, feature có thể tra cứu snapshot authoritative rồi tiếp tục; không suy ra job thành công/thất bại chỉ từ trạng thái mạng.

## 10. Kết hợp NgRx: reducer thuần vẫn cần guard invariant

Trong NgRx, action diễn đạt event và reducer tính state kế tiếp. Đây là ranh giới tự nhiên để tái sử dụng `transitionImport`.

### 10.1. Action được nhận từ Effect hoặc nguồn dữ liệu đã xác thực

~~~ts
import { createAction, props } from '@ngrx/store';

export const importEventReceived = createAction(
  '[Import API] Event Received',
  props<{ event: ServerImportEvent }>()
);

export const importResetRequested = createAction(
  '[Import Page] Reset Requested'
);
~~~

Một action từ API khác một action từ UI. Đừng để một WebSocket message tự giả dạng `importResetRequested` chỉ vì payload có trường `type`.

### 10.2. Reducer dùng chung transition function

~~~ts
import { createReducer, on } from '@ngrx/store';

export const importReducer = createReducer(
  INITIAL_IMPORT_STATE,
  on(importEventReceived, (state, { event }) =>
    transitionImport(state, event).state
  ),
  on(importResetRequested, state =>
    transitionImport(state, { type: 'resetRequested' }).state
  )
);
~~~

Reducer **không log, toast, gọi HTTP hoặc navigate**. Nó dùng phép biến đổi thuần; event không hợp lệ trả lại state cũ. Việc trả lại cùng reference còn thuận lợi cho memoized selectors tránh tính lại không cần thiết.

Nếu team muốn phân tích mọi rejected event, đừng biến reducer thành nơi gọi logging service. Có thể kiểm tra event trước khi dispatch hoặc xây meta-reducer/diagnostics có chủ sở hữu thích hợp, bảo đảm mọi rule chỉ được định nghĩa một lần.

### 10.3. Selector không sửa state

~~~ts
import { createSelector } from '@ngrx/store';

// Giả định selectImportState là feature selector đã được khai báo.
export const selectImportVm = createSelector(
  selectImportState,
  toImportVm
);
~~~

Template có thể đọc selector qua `AsyncPipe` hoặc `store.selectSignal(selectImportVm)` tùy kiến trúc. Selector trả ViewModel để render, **không** hợp thức hóa một event sai hoặc phát side effect.

### 10.4. Effect phải giữ outer action stream sống sau lỗi I/O

~~~ts
readonly followJob$ = createEffect(() =>
  this.actions$.pipe(
    ofType(importFollowRequested),
    switchMap(({ jobId }) =>
      this.api.watch(jobId).pipe(
        map(raw => parseServerEvent(raw)),
        filter((event): event is ServerImportEvent =>
          event !== null
        ),
        map(event => importEventReceived({ event })),
        catchError(() => of(
          importConnectionLost({ jobId })
        ))
      )
    )
  )
);
~~~

Đoạn Effect giả định các action `importFollowRequested`/`importConnectionLost` và service API đã có; đây là **mảnh code wiring**, không phải toàn bộ NgRx feature. `catchError` ở **inner** làm cho một stream theo dõi bị lỗi không khiến toàn bộ Effect ngừng nhận các action follow sau.

`switchMap` hủy **subscription theo dõi cũ ở client** khi user chọn job mới. Nhưng state machine ví dụ chỉ quản lý **một job đang chạy trong một owner** và không tự đổi từ J1 running sang J2; feature thật phải định nghĩa command **detach/switch monitored job** hoặc dùng state map keyed by job ID. Đừng dùng `switchMap` để vượt qua rule state một cách ngầm định.

### 10.5. Invariant không thay authorization và server consistency

NgRx reducer hoặc Signal owner có thể từ chối một event sai revision, nhưng client có thể bị sửa mã, refresh giữa chừng hoặc nhận dữ liệu cũ. Backend vẫn phải thực thi:

- Quyền truy cập job và dữ liệu.
- Idempotency/operation identity cho thao tác ghi.
- Version/locking khi nhiều bên cùng cập nhật.
- Tính nhất quán của counters và terminal status.

**Client-side invariant là lớp bảo vệ trạng thái hiển thị và phát hiện lỗi**, không phải thay thế transaction/validation ở server.

## 11. Invariant theo nhiều trục state: domain, connection và thao tác ghi

Một anti-pattern là cố ép **mọi trạng thái** vào một union duy nhất rồi vô tình gộp những sự kiện không tương đương:

~~~ts
// Anti-pattern: không rõ error thuộc mạng, validator hay job server.
type Status = 'idle' | 'loading' | 'error' | 'success';
~~~

Trong feature import, có ít nhất ba trục khác nhau:

| Trục | Ví dụ | Chủ sở hữu |
| --- | --- | --- |
| **Domain job** | running, succeeded, failed | Job API và transition owner |
| **Kết nối quan sát** | connected, reconnecting, disconnected | Streaming adapter/connection owner |
| **Tạo job (lệnh ghi)** | idle, submitting, accepted, unconfirmed | Operation owner với idempotency/correlation |

### 11.1. “Không kết nối được” không phải “job failed”

Giả sử WebSocket đóng khi job đang chạy ở 7/10. Server có thể tiếp tục xử lý và hoàn tất. Nếu client tự chuyển domain state thành `failed`, UI sẽ đưa ra kết luận sai.

Cách mô hình hóa đơn giản:

~~~ts
interface ImportFeatureVm {
  job: ImportVm;
  connection:
    | 'connected'
    | 'reconnecting'
    | 'disconnected';
  canConfirmSuccess: boolean;
}

function toFeatureVm(
  job: ImportState,
  connection: ImportFeatureVm['connection']
): ImportFeatureVm {
  return {
    job: toImportVm(job),
    connection,
    canConfirmSuccess: job.kind === 'succeeded'
  };
}
~~~

Một feature có thể hiển thị “Không theo dõi được kết nối” **đồng thời** với state domain đang running. Đây không phải tổ hợp bất hợp lệ; nó phản ánh hai sự thật độc lập.

### 11.2. Kết quả tạo job chưa xác định cần operation state riêng

Người dùng nhấn “Bắt đầu import”; client gửi POST. Nếu response timeout, không thể kết luận backend chưa tạo job. Một operation owner có thể dùng:

~~~ts
type StartImportState =
  | { kind: 'idle' }
  | { kind: 'submitting'; operationId: string }
  | {
      kind: 'accepted';
      operationId: string;
      jobId: string;
    }
  | { kind: 'unconfirmed'; operationId: string }
  | { kind: 'rejected'; operationId: string; reason: string };
~~~

Invariant quan trọng:

- `operationId` được gắn với một ý định tạo job **cụ thể**.
- Khi `unconfirmed`, không tự tạo POST mới với operation ID khác.
- Nếu backend hỗ trợ idempotency key, retry phải tái sử dụng **cùng logical operation** đúng hợp đồng.
- Chỉ khi server xác nhận `jobId` hợp lệ mới chuyển sang theo dõi state domain cho job đó.

Đây là ví dụ invariant không thể giải quyết bằng một phép `processed <= total`. Nó liên quan **độ chắc chắn của kết quả ghi** và bằng chứng từ server.

### 11.3. Đừng gộp tất cả thành một boolean `busy`

Một feature có thể đang:

- chờ server tạo job;
- chạy async validator cho input file;
- theo dõi progress của job;
- reconnect stream;
- đối soát operation sau timeout.

Nếu dùng `busy=true/false` cho mọi trường hợp, button disabled và thông báo dễ sai. Mỗi loại busy phải có **owner và ý nghĩa**; ViewModel có thể dẫn xuất một `disableStartButton` từ những trạng thái ấy, nhưng không nên ghi ngược thành một source of truth thứ hai.

## 12. Invariant liên quan nhiều entity và tính nhất quán tham chiếu

State của một aggregate có thể hợp lệ riêng lẻ nhưng **quan hệ với aggregate khác** không còn đúng.

Ví dụ dashboard theo dõi nhiều job:

~~~ts
type TrackedJob = Exclude<
  ImportState,
  { kind: 'idle' }
>;

interface ImportDashboardState {
  jobs: Readonly<Record<string, TrackedJob>>;
  selectedJobId: string | null;
}
~~~

Các invariant mới:

1. Nếu `selectedJobId !== null` thì ID đó phải có trong `jobs`.
2. Với mỗi key `id`, `jobs[id].jobId === id`.
3. Mỗi job trong map phải thỏa `stateInvariantErrors(job).length === 0`.
4. Xóa một job đang được chọn phải có policy: bỏ chọn hoặc chuyển sang job khác.
5. Event update job A không được sửa dữ liệu job B.

### 12.1. Hàm kiểm tra cross-entity invariant

~~~ts
function dashboardInvariantErrors(
  state: ImportDashboardState
): string[] {
  const errors: string[] = [];

  if (state.selectedJobId !== null &&
      !Object.prototype.hasOwnProperty.call(
        state.jobs,
        state.selectedJobId
      )) {
    errors.push('selected job does not exist');
  }

  for (const [key, job] of Object.entries(state.jobs)) {
    if (job.jobId !== key) {
      errors.push('job map key does not match jobId');
    }
    errors.push(
      ...stateInvariantErrors(job)
        .map(message => key + ': ' + message)
    );
  }

  return errors;
}
~~~

Trong ví dụ, `Object.prototype.hasOwnProperty.call` phân biệt key thực sự có trong map với property kế thừa. Với dữ liệu do server trả, tiếp tục validate runtime trước khi truy cập các nested fields.

### 12.2. Một phép xóa an toàn cần cập nhật liên quan trong cùng transition

~~~ts
function removeTrackedJob(
  state: ImportDashboardState,
  jobId: string
): ImportDashboardState {
  if (!Object.prototype.hasOwnProperty.call(
    state.jobs,
    jobId
  )) {
    return state;
  }

  const nextJobs = { ...state.jobs };
  delete nextJobs[jobId];

  return {
    jobs: nextJobs,
    selectedJobId:
      state.selectedJobId === jobId
        ? null
        : state.selectedJobId
  };
}
~~~

Nếu chỉ xóa `jobs[jobId]` mà quên `selectedJobId`, state dashboard sẽ chứa tham chiếu không còn tồn tại. Một reducer/hàm thuần cho cả aggregate giúp bảo vệ invariant **trong một thao tác**, không yêu cầu hai component tự phối hợp hai lệnh.

### 12.3. Immutable updates là điều kiện thực tế của reactive state

~~~ts
// Anti-pattern: mutate object nested rồi set lại cùng reference.
const current = dashboardState();
delete (current.jobs as Record<string, TrackedJob>)['J1'];
dashboardState.set(current);
~~~

Đây vừa phá API readonly, vừa có thể khiến Signals/selectors không nhận thấy thay đổi đúng cách khi reference không đổi. Nên tạo snapshot mới bất biến qua một owner như `removeTrackedJob`, rồi mới `set(next)` nếu transition hợp lệ.

### 12.4. Invariant cấp ứng dụng nên đặt ở nơi có đủ dữ liệu

Nếu invariant cần đồng thời nhìn:

- đơn hàng và tồn kho;
- user hiện tại và quyền sửa;
- danh sách entity và selected ID;
- parent aggregate và các child records;

thì một component nhỏ **không nên tự đoán** tính đúng đắn khi nó chỉ có dữ liệu đã lọc. Đặt invariant ở domain/feature owner có dữ liệu đủ, và để backend là nguồn xác nhận cho các giao dịch đa-entity thật.

## 13. Khi invariant bị vi phạm: từ chối, đối soát hay fail fast?

“Phát hiện state sai” chưa đủ; cần quyết định **hành động sau khi phát hiện**.

### 13.1. Phân loại nguyên nhân

| Loại vi phạm | Ví dụ | Phản ứng gợi ý |
| --- | --- | --- |
| Event stale hợp lệ về cấu trúc | Revision 4 đến sau revision 6 | Bỏ qua và đếm metric; state không đổi |
| Event sai entity | J1 tới khi đang theo dõi J2 | Bỏ qua hoặc định tuyến tới đúng entity owner |
| Dữ liệu backend sai contract | processed âm hoặc vượt total | Reject, ghi telemetry an toàn, có thể refresh snapshot |
| Command không được phép ở phase hiện tại | Reset khi running | Từ chối; UI cho biết vì sao không được làm |
| State owner tự tạo snapshot sai | Succeeded với processed nhỏ hơn total | Throw/assert trong test/dev; coi là bug cần sửa |
| Mất kết nối, chưa rõ domain status | WebSocket error | Connection disconnected; không tạo jobFailed giả |
| Response thao tác ghi không xác định | POST timeout | Operation unconfirmed, đối soát/idempotency |
| Vi phạm quyền/điều kiện backend | User không được sửa entity | Hiển thị state phù hợp; server vẫn là nơi enforce |

### 13.2. Đừng biến tất cả thành một error state

Một event progress revision cũ có thể là hiện tượng bình thường trong hệ thống có reconnect và replay. Không nhất thiết đặt cả UI vào màn hình lỗi mỗi khi có stale event. Nhưng nếu backend **liên tục** gửi progress âm hoặc job ID sai, đó là dấu hiệu integration bug hoặc lỗi dữ liệu cần theo dõi.

Chính sách nên dựa trên loại vi phạm:

~~~ts
function severityFor(
  reason: RejectReason
): 'ignore' | 'warn' | 'investigate' {
  switch (reason) {
    case 'STALE_REVISION':
      return 'ignore';
    case 'WRONG_JOB':
    case 'NOT_RUNNING':
    case 'NOT_TERMINAL':
      return 'warn';
    default:
      return 'investigate';
  }
}
~~~

Đây là bảng severity **minh họa**. Trong hệ thống thực, `WRONG_JOB` có thể đáng báo động bảo mật nếu client nhận dữ liệu tenant khác. Không áp dụng một mapping cố định cho mọi domain.

### 13.3. Telemetry không làm lộ dữ liệu nhạy cảm

Một rejection record thường chỉ cần:

~~~ts
interface InvariantDiagnostic {
  eventType: ImportEvent['type'];
  reason: RejectReason;
  feature: 'import';
  // ID có thể hash/redact tùy chính sách bảo mật.
  correlationLabel?: string;
}
~~~

Không log toàn bộ payload chứa hồ sơ cá nhân, token, dữ liệu nhập, stack trace nhạy cảm. Dữ liệu đã được kiểm tra sai shape không nên được in nguyên văn vào console production. Nếu cần action history trong NgRx DevTools, có quy định môi trường, retention và redaction rõ.

### 13.4. Đối soát khi thiếu event

Nếu stream mất kết nối, client có thể bỏ lỡ revision mới. Khi reconnect:

1. Xác nhận vẫn đang theo dõi đúng `jobId` và auth context.
2. Lấy snapshot authoritative từ API nếu protocol không bảo đảm replay đủ.
3. Parse/validate snapshot theo schema riêng.
4. Áp dụng snapshot theo quy tắc revision/phase, không mù quáng xem là một progress delta.
5. Cập nhật connection state riêng sau khi dữ liệu được đồng bộ.

Nếu nguồn cung cấp **snapshot mới nhất**, chuyển đổi từ `running revision 3` sang `succeeded revision 9` có thể được phép qua một event `snapshotReconciled` **được thiết kế rõ** mà không yêu cầu client đã nhận đủ mọi progress ở giữa. Reducer sự kiện từng bước ở mục 5 cố ý **không** hỗ trợ nhảy trực tiếp như vậy; không ép response snapshot vào `jobSucceeded` thông thường rồi coi như đã bảo toàn mọi điều kiện.

### 13.5. Bỏ event có nghĩa là có thể bỏ thông tin

Guard invariant giúp không hỏng state hiện tại, nhưng việc từ chối một event có thể đồng thời khiến client **không biết** một thay đổi mới hợp lệ ở server. Ví dụ revision mới có processed nhỏ hơn giá trị đã biết do server đã thay đổi cách đếm; reducer sẽ reject như regression. Nếu protocol cho phép reset counters, cần event hoặc state model mới; không nên âm thầm tắt invariant.

Vì vậy invariant phải gắn với **versioned contract** và có đường sửa lỗi/đối soát khi contract đổi.

## 14. Unit test transition: kiểm tra cả đường thành công lẫn từ chối

Đối với state modeling, test có giá trị nhất thường là **unit test hàm chuyển trạng thái thuần**. Nó nhanh, không cần DOM/HTTP và có thể nêu đích danh invariant đang bảo vệ.

### 14.1. Một chuỗi hợp lệ từ idle đến succeeded

~~~ts
describe('transitionImport', () => {
  it('chấp nhận chuỗi import hợp lệ', () => {
    const started = transitionImport(
      INITIAL_IMPORT_STATE,
      {
        type: 'jobAccepted',
        jobId: 'J1',
        total: 10
      }
    );

    expect(started.accepted).toBeTrue();
    expect(started.state).toEqual({
      kind: 'running',
      jobId: 'J1',
      total: 10,
      processed: 0,
      revision: 0
    });

    const halfway = transitionImport(started.state, {
      type: 'progressReported',
      jobId: 'J1',
      revision: 1,
      processed: 6
    });
    expect(halfway.accepted).toBeTrue();

    const allProcessed = transitionImport(halfway.state, {
      type: 'progressReported',
      jobId: 'J1',
      revision: 2,
      processed: 10
    });
    expect(allProcessed.accepted).toBeTrue();
    expect(allProcessed.state.kind).toBe('running');

    const finished = transitionImport(allProcessed.state, {
      type: 'jobSucceeded',
      jobId: 'J1',
      revision: 3,
      completedAt: '2026-11-20T10:00:00Z'
    });

    expect(finished.accepted).toBeTrue();
    expect(finished.state.kind).toBe('succeeded');
    expect(stateInvariantErrors(finished.state)).toEqual([]);
  });
});
~~~

Test cố ý xác nhận sau progress 10/10 state **vẫn running**. Chỉ khi `jobSucceeded` hợp lệ đến mới chuyển succeeded.

### 14.2. Kiểm tra nhiều event sai với một state cố định

~~~ts
const RUNNING_6_OF_10: ImportState = {
  kind: 'running',
  jobId: 'J1',
  revision: 5,
  processed: 6,
  total: 10
};

describe('rejected events', () => {
  const cases: Array<{
    description: string;
    event: ImportEvent;
    reason: RejectReason;
  }> = [
    {
      description: 'wrong job ID',
      event: {
        type: 'progressReported',
        jobId: 'J2',
        revision: 6,
        processed: 7
      },
      reason: 'WRONG_JOB'
    },
    {
      description: 'duplicate revision',
      event: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 5,
        processed: 8
      },
      reason: 'STALE_REVISION'
    },
    {
      description: 'older revision',
      event: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 4,
        processed: 8
      },
      reason: 'STALE_REVISION'
    },
    {
      description: 'decreasing progress',
      event: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 6,
        processed: 5
      },
      reason: 'PROGRESS_REGRESSION'
    },
    {
      description: 'processed exceeds total',
      event: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 6,
        processed: 11
      },
      reason: 'PROGRESS_OVER_TOTAL'
    },
    {
      description: 'succeed before all processed',
      event: {
        type: 'jobSucceeded',
        jobId: 'J1',
        revision: 6,
        completedAt: '2026-11-20T10:00:00Z'
      },
      reason: 'NOT_ALL_PROCESSED'
    },
    {
      description: 'reset a running job',
      event: { type: 'resetRequested' },
      reason: 'NOT_TERMINAL'
    }
  ];

  for (const { description, event, reason } of cases) {
    it(description, () => {
      const outcome = transitionImport(RUNNING_6_OF_10, event);

      expect(outcome.accepted).toBeFalse();
      if (!outcome.accepted) {
        expect(outcome.reason).toBe(reason);
      }
      expect(outcome.state).toBe(RUNNING_6_OF_10);
    });
  }
});
~~~

Kỳ vọng `toBe(RUNNING_6_OF_10)` kiểm tra **cùng reference**, không chỉ deep equal. Hàm transition thuần từ chối event và giữ nguyên state cũ; nó không mutate `processed` rồi trả một bản sao “hợp lệ”.

### 14.3. Test terminal không hồi sinh và reset tạo phiên mới

~~~ts
it('terminal không nhận progress, nhưng có thể reset', () => {
  const succeeded: ImportState = {
    kind: 'succeeded',
    jobId: 'J1',
    revision: 7,
    processed: 10,
    total: 10,
    completedAt: '2026-11-20T10:00:00Z'
  };

  const late = transitionImport(succeeded, {
    type: 'progressReported',
    jobId: 'J1',
    revision: 8,
    processed: 10
  });
  expect(late.accepted).toBeFalse();
  expect(late.state.kind).toBe('succeeded');

  const reset = transitionImport(succeeded, {
    type: 'resetRequested'
  });
  expect(reset.accepted).toBeTrue();
  expect(reset.state).toEqual({ kind: 'idle' });

  const next = transitionImport(reset.state, {
    type: 'jobAccepted',
    jobId: 'J2',
    total: 3
  });
  expect(next.accepted).toBeTrue();
  expect(next.state.kind).toBe('running');
});
~~~

Reset ở đây chỉ reset **state UI theo dõi**, không hủy hoặc khởi chạy lại server job. Việc tạo job J2 phải có bằng chứng `jobAccepted` từ API riêng.

### 14.4. Test failed sau khi đã xử lý đủ

~~~ts
it('progress 100% vẫn có thể chuyển failed', () => {
  const fullyProcessed: ImportState = {
    kind: 'running',
    jobId: 'J1',
    revision: 4,
    processed: 10,
    total: 10
  };

  const outcome = transitionImport(fullyProcessed, {
    type: 'jobFailed',
    jobId: 'J1',
    revision: 5,
    message: 'Không commit được kết quả.'
  });

  expect(outcome.accepted).toBeTrue();
  expect(outcome.state.kind).toBe('failed');
  expect(stateInvariantErrors(outcome.state)).toEqual([]);
});
~~~

Đây là phản ví dụ trực tiếp cho quy tắc sai “`processed === total` ⇒ succeeded”. State failed với processed=total có thể hợp lệ nếu backend phân biệt việc xử lý dữ liệu và commit kết quả.

### 14.5. Test snapshot invariant độc lập

~~~ts
it('phát hiện số liệu âm và completed thiếu số bản ghi', () => {
  const invalidRunning: ImportState = {
    kind: 'running',
    jobId: 'J1',
    revision: 1,
    processed: -3,
    total: 10
  };

  expect(stateInvariantErrors(invalidRunning))
    .toContain('processed must be a nonnegative safe integer');

  const invalidSuccess: ImportState = {
    kind: 'succeeded',
    jobId: 'J1',
    revision: 5,
    processed: 8,
    total: 10,
    completedAt: '2026-11-20T10:00:00Z'
  };

  expect(stateInvariantErrors(invalidSuccess))
    .toContain('succeeded state must account for every record');
});
~~~

### 14.6. Test cross-entity invariant

~~~ts
it('xóa selected job thì selectedId về null', () => {
  const state: ImportDashboardState = {
    jobs: {
      J1: {
        kind: 'running',
        jobId: 'J1',
        revision: 2,
        processed: 3,
        total: 10
      }
    },
    selectedJobId: 'J1'
  };

  const next = removeTrackedJob(state, 'J1');

  expect(next.selectedJobId).toBeNull();
  expect(Object.keys(next.jobs)).toEqual([]);
  expect(dashboardInvariantErrors(next)).toEqual([]);
  // Kiểm tra hàm không mutate state ban đầu:
  expect(state.selectedJobId).toBe('J1');
  expect(state.jobs['J1']).toBeDefined();
});
~~~

## 15. Marble, TestBed và HTTP tests cho invariant theo thời gian

### 15.1. Marble test: chuỗi event bình thường

~~~ts
import { TestScheduler } from 'rxjs/testing';

it('scan giữ mọi trạng thái đúng theo chuỗi sự kiện', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const events$ = cold('--a--b--c|', {
      a: {
        type: 'jobAccepted',
        jobId: 'J1',
        total: 2
      },
      b: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 1,
        processed: 2
      },
      c: {
        type: 'jobSucceeded',
        jobId: 'J1',
        revision: 2,
        completedAt: '2026-11-20T10:00:00Z'
      }
    } satisfies Record<string, ImportEvent>);

    expectObservable(importStates(events$)).toBe('i-a--b--c|', {
      i: { kind: 'idle' },
      a: {
        kind: 'running',
        jobId: 'J1',
        revision: 0,
        processed: 0,
        total: 2
      },
      b: {
        kind: 'running',
        jobId: 'J1',
        revision: 1,
        processed: 2,
        total: 2
      },
      c: {
        kind: 'succeeded',
        jobId: 'J1',
        revision: 2,
        processed: 2,
        total: 2,
        completedAt: '2026-11-20T10:00:00Z'
      }
    });
  });
});
~~~

`startWith(INITIAL_IMPORT_STATE)` phát idle ở frame 0. Khi `a`/`b`/`c` đến, `scan` lần lượt tạo running, running với progress và succeeded. Trước `c`, processed đã đạt total nhưng phase vẫn running.

### 15.2. Marble test: event stale không làm UI phát state mới

~~~ts
import { distinctUntilChanged } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('event stale giữ nguyên state reference', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const events$ = cold('--a--b--c|', {
      a: {
        type: 'jobAccepted',
        jobId: 'J1',
        total: 3
      },
      b: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 0,
        processed: 1
      },
      c: {
        type: 'progressReported',
        jobId: 'J1',
        revision: 1,
        processed: 2
      }
    } satisfies Record<string, ImportEvent>);

    const distinctStates$ = importStates(events$).pipe(
      distinctUntilChanged()
    );

    expectObservable(distinctStates$).toBe('i-a-----c|', {
      i: { kind: 'idle' },
      a: {
        kind: 'running',
        jobId: 'J1',
        revision: 0,
        processed: 0,
        total: 3
      },
      c: {
        kind: 'running',
        jobId: 'J1',
        revision: 1,
        processed: 2,
        total: 3
      }
    });
  });
});
~~~

Event B có revision=0 không hợp lệ; reducer trả **đúng object state trước đó**. `distinctUntilChanged()` không phát một state UI mới chỉ vì nhận một event sai. Nếu cần biết lý do B bị từ chối, test `transitionImport` hoặc stream `TransitionResult` thay vì cố suy từ ViewModel.

### 15.3. Angular TestBed: state owner không nhận event sai

~~~ts
import { TestBed } from '@angular/core/testing';

it('ImportStateOwner giữ state khi nhận progress vượt total', () => {
  TestBed.configureTestingModule({
    providers: [ImportStateOwner]
  });

  const owner = TestBed.inject(ImportStateOwner);
  expect(owner.vm().phase).toBe('idle');

  owner.dispatch({
    type: 'jobAccepted',
    jobId: 'J1',
    total: 5
  });

  const accepted = owner.dispatch({
    type: 'progressReported',
    jobId: 'J1',
    revision: 1,
    processed: 8
  });

  expect(accepted).toBeFalse();
  expect(owner.lastReject()).toBe('PROGRESS_OVER_TOTAL');
  expect(owner.state()).toEqual({
    kind: 'running',
    jobId: 'J1',
    revision: 0,
    processed: 0,
    total: 5
  });
  expect(owner.vm().phase).toBe('running');
});
~~~

Test này xác nhận **cầu nối giữa pure transition và Signal owner**. Nó không phải test cho phép nhập liệu sai hoặc server trả đúng; mỗi ranh giới có trách nhiệm riêng.

### 15.4. HttpTestingController: dữ liệu API sai không được làm state hỏng

~~~ts
import {
  HttpClient,
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('event JSON sai entity bị từ chối ở owner', () => {
  TestBed.configureTestingModule({
    providers: [
      ImportStateOwner,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const owner = TestBed.inject(ImportStateOwner);
  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);

  owner.dispatch({
    type: 'jobAccepted',
    jobId: 'J1',
    total: 10
  });

  http.get<unknown>('/api/import-events/J1').subscribe(raw => {
    owner.acceptServerPayload(raw);
  });

  const request = httpMock.expectOne('/api/import-events/J1');
  request.flush({
    type: 'progressReported',
    jobId: 'J2',
    revision: 1,
    processed: 5
  });

  expect(owner.lastReject()).toBe('WRONG_JOB');
  expect(owner.vm().percent).toBe(0);
  expect(owner.state().kind).toBe('running');
  httpMock.verify();
});
~~~

Test chỉ kiểm tra việc **owner không chấp nhận event sai job ID**. Để bảo đảm server không gửi dữ liệu job khác user/tenant, vẫn cần authorization/integration test ở backend.

### 15.5. Những điều phải test ngoài reducer

| Ranh giới | Test cần có |
| --- | --- |
| Runtime parser | Unknown type, missing fields, wrong primitive types, `NaN`, âm, timestamp sai |
| Pure transition | Valid path; wrong job; stale revision; progress regression; terminal |
| Signal owner | Rejected event giữ state; ViewModel cập nhật sau event hợp lệ |
| RxJS stream | Thứ tự emissions, source cancellation, share/replay policy |
| HTTP/API | Error mapping, request count, response JSON chưa tin cậy |
| Connection | Disconnect không tự tạo jobFailed/jobSucceeded |
| NgRx | Reducer thuần, selectors, Effect không chết sau lỗi inner |
| Backend | Version/idempotency/permission/terminal semantics thật |

Không thể chứng minh mọi thứ chỉ bằng việc template hiển thị “100%” hoặc “Đã hoàn tất”. UI có thể trông đúng trong khi reducer đã chấp nhận một revision sai hoặc server đã ghi side effect trùng.

## 16. Kiểm tra invariant sau mọi bước: model-based và property-style tests

Các ví dụ unit test theo từng case là cần thiết, nhưng state machine có thể nhận **rất nhiều tổ hợp event**. Một kỹ thuật hữu ích là kiểm tra invariant sau **mọi transition** trong một chuỗi, kể cả khi transition bị từ chối.

### 16.1. Tính chất nền tảng cần bảo toàn

Với mọi state hợp lệ `s` và event `e`:

~~~text
transition(s, e) = accepted(next)
  => next phải thỏa mọi state invariants.

transition(s, e) = rejected(reason, same)
  => same phải là đúng state ban đầu.
~~~

Đây là tính chất phù hợp để thử bằng **model-based testing** hoặc property-based testing khi số lượng trường hợp tăng. Tuy nhiên test chỉ có ý nghĩa nếu tập event mô phỏng đúng các loại input từ protocol.

### 16.2. Một chuỗi kiểm thử độc lập, xen lẫn hợp lệ và không hợp lệ

~~~ts
it('bảo toàn invariant sau từng event của một sequence', () => {
  const sequence: ImportEvent[] = [
    { type: 'jobAccepted', jobId: 'J1', total: 5 },
    {
      type: 'progressReported',
      jobId: 'J1',
      revision: 1,
      processed: 2
    },
    {
      type: 'progressReported',
      jobId: 'J2',
      revision: 2,
      processed: 3
    }, // Wrong job
    {
      type: 'progressReported',
      jobId: 'J1',
      revision: 1,
      processed: 4
    }, // Duplicate revision
    {
      type: 'progressReported',
      jobId: 'J1',
      revision: 2,
      processed: 5
    },
    {
      type: 'jobSucceeded',
      jobId: 'J1',
      revision: 3,
      completedAt: '2026-11-20T10:00:00Z'
    },
    {
      type: 'progressReported',
      jobId: 'J1',
      revision: 4,
      processed: 5
    }, // Terminal: must not resume
    { type: 'resetRequested' },
    { type: 'jobAccepted', jobId: 'J2', total: 2 }
  ];

  let state: ImportState = INITIAL_IMPORT_STATE;
  let rejectedCount = 0;

  expect(stateInvariantErrors(state)).toEqual([]);

  for (const event of sequence) {
    const before = state;
    const outcome = transitionImport(before, event);

    if (!outcome.accepted) {
      rejectedCount++;
      expect(outcome.state).toBe(before);
    }

    state = outcome.state;
    expect(stateInvariantErrors(state)).toEqual([]);
  }

  expect(rejectedCount).toBe(3);
  expect(state).toEqual({
    kind: 'running',
    jobId: 'J2',
    total: 2,
    processed: 0,
    revision: 0
  });
});
~~~

Test kiểm tra một **trace** có job cũ, event sai ID, revision trùng, terminal event đến muộn và reset. Lợi ích là phát hiện lỗi trong **tương tác giữa các transition**, không chỉ kiểm tra mỗi method với state khởi tạo.

### 16.3. Kiểm tra nhiều dữ liệu biên mà không cần HTTP

~~~ts
it('mọi progress được chấp nhận đều nằm trong giới hạn', () => {
  const base: ImportState = {
    kind: 'running',
    jobId: 'J1',
    revision: 10,
    processed: 3,
    total: 7
  };

  for (let processed = -5; processed <= 12; processed++) {
    const outcome = transitionImport(base, {
      type: 'progressReported',
      jobId: 'J1',
      revision: 11,
      processed
    });

    if (outcome.accepted) {
      expect(outcome.state.kind).toBe('running');
      expect(stateInvariantErrors(outcome.state)).toEqual([]);
    } else {
      expect(outcome.state).toBe(base);
    }
  }
});
~~~

Đây là **boundary sweep** trên một khoảng giá trị, chưa phải property-based generator đầy đủ. Khi triển khai thật có thể dùng thư viện sinh dữ liệu hợp lệ/không hợp lệ theo schema để kiểm tra hàng trăm/nghìn traces, luôn giữ test deterministic hoặc ghi seed khi phát hiện lỗi.

### 16.4. Không nhầm test invariant với chứng minh backend

Một test client cho thấy reducer không chấp nhận progress âm; nó **không** chứng minh server không gửi progress âm. Một test HttpTestingController cho thấy request client hủy; nó **không** chứng minh server đã rollback. Do đó bộ kiểm thử nên chia:

- Unit/model tests cho chuyển đổi state.
- Integration tests cho adapter/parser/lifecycle.
- Backend/API contract tests cho ordering, revision, business terminal và authorization.
- E2E tests cho hành vi người dùng quan trọng.

**Invariant chỉ đáng tin nếu được thực thi tại ranh giới có quyền kiểm soát tương ứng.**

## 17. Anti-pattern khi thiết kế invariant cho reactive state

| Dấu hiệu | Vấn đề | Cách sửa |
| --- | --- | --- |
| Nhiều boolean `isLoading/isSuccess/isError` | Biểu diễn tổ hợp mâu thuẫn | Discriminated union |
| Chỉ kiểm tra state snapshot | Bỏ qua progress giảm, revision cũ | Transition guard dùng state trước |
| Tin `as ImportEvent` từ JSON | Type assertion không validate runtime | Parse/validate unknown |
| Dùng `Math.min/Math.max` để che progress sai | Mất tín hiệu bug integration | Reject hoặc normalization theo contract |
| Mọi component được `set` writable state | Invariant bị phân tán | Private state, command/reducer owner |
| `computed` tự gọi HTTP/sửa state | Side effect phụ thuộc recalculation | Pure computed; I/O ở workflow |
| Event từ job khác được ghi vào job đang chọn | Correlation sai | Check jobId hoặc keyed state owner |
| Chỉ dùng timestamp client làm thứ tự server | Đồng hồ lệch, không bảo đảm commit order | Revision/sequence/operation ID từ contract |
| Nhận revision bằng hoặc nhỏ hơn hiện hành | Response cũ ghi đè mới | Strict monotonic revision |
| Giả mọi revision nhảy là lỗi | Sai nếu event là absolute snapshot | Phân biệt delta với snapshot protocol |
| Progress=100% tự chuyển succeeded | Thành công giả khi bước commit lỗi | Chỉ nhận event terminal được xác minh |
| `finalize` phát `jobSucceeded` | Unsubscribe/error vẫn gọi finalize | Terminal chỉ từ domain event |
| WebSocket disconnect bị đổi thành jobFailed | Transport khác domain | Connection state riêng |
| Reset UI trong khi job running bị coi như hủy server | Mất theo dõi operation thật | Cancel command/ack riêng |
| Sau terminal nhận late progress làm running | Hồi sinh workflow sai | Terminal transition guard |
| `null`/`undefined` được dùng thay cho mọi state lỗi | Không phân biệt idle/loading/unknown | Typed state union |
| `asReadonly()` bị hiểu là deep immutable | Nested object vẫn mutate được | Immutable data, single writer |
| Selection trỏ tới entity đã xóa | Cross-entity invariant sai | Cập nhật selection cùng aggregate transition |
| Reducer gọi logging/toast/HTTP | Mất tính thuần, khó test replay | Effect/owner instrumentation riêng |
| NgRx action từ UI và API dùng chung tên | Nguồn sự kiện không rõ | Requested/Accepted/Succeeded tách biệt |
| Bắt lỗi RxJS ở ngoài stream lâu sống | Một lỗi làm chết mọi event sau | Catch trong inner khi cần tiếp tục |
| Retry POST với operation ID mới sau timeout | Có thể tạo side effect trùng | Idempotency/đối soát |
| Bỏ mọi invalid event mà không ghi nhận | Che lỗi API liên tục | Classify severity, telemetry an toàn |
| Log nguyên payload bất thường trong production | Rò dữ liệu nhạy cảm | Redaction và policy retention |
| Test chỉ một happy path | Không bắt stale/race/terminal | Table tests + timeline/model tests |
| Chuyển sang store rồi mặc định hết race | Store không tự chọn concurrency đúng | Vẫn cần transition rules và backend contract |

### 17.1. Khi nào phải thay đổi invariant, không phải “sửa event”?

Giả sử yêu cầu kinh doanh đổi từ “mọi bản ghi xử lý xong mới được thành công” thành “import thành công nếu ít nhất 95% bản ghi hợp lệ và phần còn lại có báo cáo từ chối”.

Không chỉ đổi một dòng:

~~~ts
// Không đủ: đổi 100% thành 95% mà không đổi domain contract.
const success = processed / total >= 0.95;
~~~

Cần định nghĩa lại `processed` nghĩa gì, có `succeeded/rejected/skipped` riêng không, source nào xác nhận success và API schema/revision nào thay đổi. Sau đó cập nhật state union, transition rules, UI messages và tests.

### 17.2. Đừng cố biểu diễn mọi bất định bằng `failed`

Kết quả ghi `unknown` sau timeout, kết nối `disconnected` và job thật sự `failed` là ba loại thông tin khác nhau. Nếu gộp chúng, state có vẻ đơn giản hơn nhưng UI có thể đưa ra hành động sai, như tự retry POST hoặc thông báo job thất bại khi server vẫn chạy.

### 17.3. Invariant có thể phản ánh một cam kết về người dùng

Trong một luồng nhập dữ liệu, các ràng buộc như “không hiển thị succeeded trước xác nhận server” và “không để response cũ ghi đè dữ liệu mới” thực chất là **cam kết về độ tin cậy** của giao diện. Invariant không chỉ là kỹ thuật tránh exception; nó giúp người dùng không nhìn thấy thông tin mâu thuẫn và không vô tình thực hiện các hành động nguy hiểm theo state sai.

## 18. Bài tập thực hành

Các tình huống dưới đây **độc lập** trừ những bước được nêu trong chính một bài. Không mang state của bài trước sang bài sau. Dùng hợp đồng import ở mục 2 và hàm `transitionImport` mục 5 trừ khi đề nói rõ một domain khác.

### 18.1. Bài A — Phân loại các ràng buộc

Một dashboard quản lý các job import có:

~~~ts
interface JobSummary {
  jobId: string;
  processed: number;
  total: number;
  revision: number;
}
~~~

Hãy phân loại các quy tắc sau thành **state invariant**, **transition invariant**, **cross-entity invariant** hoặc **business/temporal invariant**. Một quy tắc có thể thuộc nhiều loại nếu giải thích rõ:

1. `processed` không âm và không vượt `total`.
2. Progress của J1 không được giảm từ 7 xuống 6.
3. `selectedJobId` phải trỏ tới job có trong map.
4. Chỉ event `jobSucceeded` từ server mới xác nhận phase succeeded.
5. Event J2 không được sửa state J1.
6. Revision mới phải lớn hơn revision đang lưu.

Cho biết rule nào có thể được mã hóa một phần bằng TypeScript union và rule nào bắt buộc kiểm tra runtime.

### 18.2. Bài B — Trace import hợp lệ và không hợp lệ

State ban đầu là `{kind:'idle'}`. Sự kiện theo thứ tự:

| Bước | Event |
| --- | --- |
| 1 | `jobAccepted(J1, total=5)` |
| 2 | `progressReported(J1, revision=1, processed=2)` |
| 3 | `progressReported(J1, revision=2, processed=1)` |
| 4 | `progressReported(J1, revision=3, processed=5)` |
| 5 | `jobSucceeded(J1, revision=4, completedAt='2026-11-20T10:00:00Z')` |
| 6 | `progressReported(J1, revision=5, processed=5)` |
| 7 | `resetRequested` |
| 8 | `jobAccepted(J2, total=2)` |

Hãy ghi sau **mỗi bước**: được chấp nhận hay từ chối, lý do nếu từ chối, và state hiện hành gồm phase/jobId/revision/processed/total khi có.

### 18.3. Bài C — Sai job ID và revision

State hiện hành:

~~~ts
const current: ImportState = {
  kind: 'running',
  jobId: 'J8',
  revision: 7,
  processed: 6,
  total: 10
};
~~~

Xem **năm event độc lập**, luôn bắt đầu từ `current`:

1. `progressReported(J9, revision=8, processed=7)`.
2. `progressReported(J8, revision=6, processed=9)`.
3. `progressReported(J8, revision=7, processed=9)`.
4. `progressReported(J8, revision=8, processed=5)`.
5. `progressReported(J8, revision=9, processed=8)`.

Event nào được chấp nhận? Tại sao một event với processed cao hơn vẫn có thể bị từ chối?

### 18.4. Bài D — Progress 100% và thông báo thất bại

State hiện là:

~~~ts
const state: ImportState = {
  kind: 'running',
  jobId: 'J1',
  revision: 11,
  processed: 20,
  total: 20
};
~~~

Hai trường hợp **độc lập**:

- **D1:** server phát `jobSucceeded(J1, revision=12, completedAt hợp lệ)`.
- **D2:** server phát `jobFailed(J1, revision=12, message='Không commit được')`.

Cả hai có hợp lệ không? UI nên hiển thị gì trước event terminal, và sau mỗi trường hợp? Viết một invariant ngăn template báo “thành công” chỉ vì `processed === total`.

### 18.5. Bài E — Kiểm tra runtime của dữ liệu ngoài

Một WebSocket phát JSON:

~~~json
{
  "type": "progressReported",
  "jobId": 42,
  "revision": 8,
  "processed": -1
}
~~~

1. `as ImportEvent` có validate dữ liệu runtime không?
2. `parseServerEvent` cần từ chối vì những lý do shape nào?
3. Giả sử dữ liệu shape đúng nhưng `jobId='J2'` trong khi state đang theo dõi J1, lớp nào cần từ chối?
4. Vì sao không nên tự thay processed âm bằng 0 nếu protocol không nói vậy?
5. Một WebSocket message `{type:'resetRequested'}` có được tự reset UI không?

### 18.6. Bài F — Lỗi kết nối và vòng đời

Job J1 đang running, processed 8/10, revision 5. WebSocket báo transport error và component bị destroy.

1. Có được chuyển job sang `failed` chỉ từ transport error không?
2. `finalize` có thể chạy khi destroy không?
3. Có được phát `jobSucceeded` từ `finalize` không?
4. Khi mở lại màn hình, làm sao biết job thực tế đã thành công hay chưa?
5. Nếu POST tạo job trước đó timeout nhưng chưa rõ server đã tạo job, nên có state gì?

### 18.7. Bài G — Cross-entity invariant

Một dashboard có:

~~~ts
const dashboard: ImportDashboardState = {
  jobs: {
    J1: {
      kind: 'running',
      jobId: 'J1',
      revision: 1,
      processed: 3,
      total: 5
    },
    J2: {
      kind: 'succeeded',
      jobId: 'J2',
      revision: 4,
      processed: 2,
      total: 2,
      completedAt: '2026-11-20T10:00:00Z'
    }
  },
  selectedJobId: 'J1'
};
~~~

1. Nếu xóa J1 khỏi map nhưng giữ `selectedJobId='J1'` thì invariant nào hỏng?
2. `removeTrackedJob(dashboard, 'J1')` phải cho kết quả gì?
3. Nếu key của J2 trong map là `'J99'` nhưng `jobId='J2'` thì invariant nào hỏng?
4. Vì sao không nên để component A xóa job và component B tự quyết định xóa selection trong một callback riêng?

### 18.8. Bài H — Chọn cách xử lý invalid transition

Ghép từng trường hợp với cách xử lý hợp lý nhất: **ignore có ghi nhận**, **reject + thông báo phù hợp**, **reconcile từ server**, **fail fast trong test/dev**, hoặc **operation unconfirmed + đối soát**.

- H1: Progress revision 5 đến sau revision 7.
- H2: Reducer tự tạo succeeded state với processed 8/10 dù contract yêu cầu 10/10.
- H3: Người dùng bấm reset trong lúc job đang chạy.
- H4: WebSocket mất kết nối, không biết job đang ở revision nào.
- H5: POST tạo job timeout sau khi request đã gửi.
- H6: Server liên tục gửi processed lớn hơn total.

Giải thích vì sao không nên gộp tất cả thành một `error=true`.

### 18.9. Bài I — Angular Signals, RxJS và NgRx

Ba phần hệ thống:

- **I1:** Một component import đơn lẻ chỉ cần render phase/progress và nút reset.
- **I2:** Adapter WebSocket đẩy nhiều event có thể đến trễ/đứt kết nối.
- **I3:** Nhiều route cùng theo dõi và cập nhật jobs; team cần action history.

Với mỗi phần, chọn owner/công cụ phù hợp từ Signals service, RxJS, NgRx. Giải thích **invariant được thực thi ở đâu** và **vì sao không để template trực tiếp set progress**.

### 18.10. Bài J — Thiết kế bộ kiểm thử

Hãy đề xuất ít nhất một test cho mỗi yêu cầu:

- State đầu thỏa invariant.
- Progress không âm, không vượt total.
- Revision cũ không ghi đè mới.
- Event sai jobId bị từ chối.
- Sau succeeded, progress mới không hồi sinh running.
- Progress 100% chưa tự succeeded.
- JSON sai shape bị từ chối.
- Một chuỗi event xen lẫn hợp lệ/sai vẫn giữ invariant sau mọi bước.
- Mất kết nối không tự phát jobFailed.
- Server bảo đảm version/permission/idempotency của một operation ghi.

Phân biệt **pure unit/model test**, **marble test**, **Angular TestBed**, **HTTP integration** và **backend integration test**. Không cần viết toàn bộ code; cần nêu chính xác assertion và boundary.

## 19. Gợi ý đáp án và tự đối chiếu

### 19.1. Đáp án bài A — Phân loại

| Quy tắc | Loại chính | Giải thích |
| --- | --- | --- |
| 1. `0 <= processed <= total` | State invariant | Một snapshot đủ dữ liệu để kiểm tra |
| 2. `7 → 6` không được phép | Transition invariant | Phải biết giá trị trước và sau |
| 3. selectedJobId tồn tại trong map | Cross-entity invariant | Quan hệ giữa selection và entity map |
| 4. Succeeded chỉ từ server terminal event | Business/temporal invariant | Cần nguồn chứng cứ và phase transition |
| 5. Event J2 không sửa J1 | Correlation/transition invariant | So sánh event.jobId với owner hiện hành |
| 6. Revision mới lớn hơn hiện hành | Temporal/transition invariant | Không thể kiểm tra chỉ từ một snapshot |

Discriminated union có thể ngăn idle chứa progress hoặc succeeded thiếu completedAt về **shape**, nhưng không thể tự bảo đảm processed không âm, revision tăng hoặc ID tham chiếu còn tồn tại khi chương trình đang chạy. Những điều này cần runtime checks trong transition/owner.

### 19.2. Đáp án bài B — Trace theo từng event

| Bước | Kết quả | Lý do nếu từ chối | State sau bước |
| --- | --- | --- | --- |
| 1 | Chấp nhận | — | running J1, rev 0, 0/5 |
| 2 | Chấp nhận | — | running J1, rev 1, 2/5 |
| 3 | Từ chối | `PROGRESS_REGRESSION` | Giữ running J1, rev 1, 2/5 |
| 4 | Chấp nhận | — | running J1, rev 3, 5/5 |
| 5 | Chấp nhận | — | succeeded J1, rev 4, 5/5 |
| 6 | Từ chối | `NOT_RUNNING` | Giữ succeeded J1, rev 4, 5/5 |
| 7 | Chấp nhận | — | idle, không có job/progress |
| 8 | Chấp nhận | — | running J2, rev 0, 0/2 |

**Chi tiết cần chú ý:** Bước 3 có revision=2 mới hơn revision=1, nhưng processed giảm từ 2 xuống 1 nên vẫn bị từ chối. Bước 4 dùng revision=3 và processed=5, được chấp nhận vì event là snapshot **tuyệt đối**, không bắt buộc thấy revision=2 hợp lệ trước đó. Bước 6 không hồi sinh job terminal.

### 19.3. Đáp án bài C — Năm event độc lập

| Event | Kết quả | Lý do |
| --- | --- | --- |
| 1. J9 rev8 p7 | Từ chối | `WRONG_JOB` |
| 2. J8 rev6 p9 | Từ chối | `STALE_REVISION` |
| 3. J8 rev7 p9 | Từ chối | `STALE_REVISION` |
| 4. J8 rev8 p5 | Từ chối | `PROGRESS_REGRESSION` |
| 5. J8 rev9 p8 | Chấp nhận | Đúng job; rev tăng; progress tăng; không vượt total |

Event 2 và 3 có processed cao hơn 6 nhưng vẫn không hợp lệ vì **revision đã cũ hoặc trùng**. Không thể dùng “processed cao nhất thắng” làm policy vì nó bỏ qua version/correlation contract và có thể che trạng thái terminal.

### 19.4. Đáp án bài D — Thành công và thất bại ở 100%

Cả hai trường hợp đều có thể hợp lệ:

- **D1:** event `jobSucceeded` đúng J1, revision=12 lớn hơn 11, processed=total và timestamp hợp lệ ⇒ state `succeeded`.
- **D2:** event `jobFailed` đúng J1, revision=12 và message không rỗng ⇒ state `failed` dù processed=20/20.

Trước cả hai event, UI chỉ biết **running, đã xử lý 100% số lượng**, chưa có kết luận thành công. Sau D1 mới báo thành công; sau D2 báo thất bại/không commit được.

Invariant nghiệp vụ:

> *Phase succeeded chỉ được tạo bởi transition nhận event jobSucceeded đã xác minh, đúng job/revision và đáp ứng các tiền điều kiện.*

Không viết `if (percent===100) status='succeeded'` trong template hay effect.

### 19.5. Đáp án bài E — Dữ liệu untrusted

1. `as ImportEvent` chỉ là type assertion, **không** kiểm tra object ở runtime.
2. Parser phải từ chối vì `jobId` là number thay vì string không rỗng, và `processed=-1` không phải số nguyên không âm.
3. Nếu shape hợp lệ nhưng event thuộc J2 trong khi owner là J1, **transition/owner** từ chối với `WRONG_JOB`.
4. Clamp giá trị âm thành 0 có thể che bug protocol, không bảo đảm thể hiện đúng tiến độ thật.
5. Event `resetRequested` là lệnh local UI, không được parser của **server events** chấp nhận.

Parser kiểm tra shape; reducer kiểm tra ngữ cảnh và thứ tự; backend chịu trách nhiệm xác thực quyền và tính đúng đắn của dữ liệu authoritative.

### 19.6. Đáp án bài F — Mất kết nối

1. Không. Transport error có thể xảy ra khi server job vẫn đang chạy; đổi job sang failed là kết luận thiếu bằng chứng.
2. Có. `finalize` chạy khi complete/error/**unsubscribe**, trong đó có khi component destroy.
3. Không. `finalize` là lifecycle của subscription, không phải nguồn event thành công của job.
4. Khi mở lại, dùng `jobId` và API trạng thái authoritative/stream có replay được bảo đảm, parse snapshot, đối chiếu revision/phase và hiển thị kết quả đúng.
5. Nếu POST tạo job timeout và chưa xác minh server đã nhận/chấp nhận hay chưa, state `unconfirmed/unknown` với logical operation ID, không tự POST lại bằng một operation khác.

### 19.7. Đáp án bài G — Chọn entity còn tồn tại

1. Xóa J1 mà giữ `selectedJobId='J1'` làm hỏng invariant **selection phải trỏ đến entity tồn tại**.
2. `removeTrackedJob(dashboard, 'J1')` phải giữ J2, xóa J1, đặt `selectedJobId=null`, không mutate object dashboard ban đầu.
3. Key `J99` chứa object `jobId='J2'` vi phạm invariant **map key phải khớp jobId bên trong**.
4. Nếu hai component mutate hai phần state bằng callback độc lập, một callback có thể không chạy, chạy muộn hoặc nhận state khác; invariant cross-entity nên được bảo vệ ở một aggregate transition có đủ dữ liệu.

### 19.8. Đáp án bài H — Hành động khi vi phạm

| Trường hợp | Phản ứng phù hợp | Vì sao |
| --- | --- | --- |
| H1. Revision 5 sau 7 | Ignore có ghi nhận | Stale event không nên ghi đè state mới |
| H2. Reducer tạo succeeded 8/10 | Fail fast trong test/dev | Bug của implementation, cần sửa invariant/transition |
| H3. Reset khi running | Reject + thông báo/phản hồi phù hợp | UI reset không tự hủy server job |
| H4. Mất kết nối, revision chưa rõ | Reconcile từ server | Không thể suy domain state từ transport |
| H5. POST timeout | Unconfirmed + đối soát | Không biết server đã commit hay chưa |
| H6. Server liên tục gửi > total | Reject + điều tra; có thể reconcile snapshot | Protocol/backend data sai, không chỉ stale event |

Một boolean `error=true` làm mất thông tin về **nguyên nhân**, dẫn đến hướng giải quyết sai. Ví dụ stale revision thường chỉ bỏ qua, còn POST timeout cần đối soát trước khi retry.

### 19.9. Đáp án bài I — Chọn công cụ

| Phần | Owner/công cụ hợp lý | Nơi bảo vệ invariant |
| --- | --- | --- |
| I1 | Component/feature-scoped Signals service | Pure `transitionImport` bên trong command owner |
| I2 | RxJS adapter điều phối stream/reconnect/cancellation | Parser + pure transition trước khi cập nhật state |
| I3 | NgRx Store/Effects/Selectors hoặc store tương đương có event model rõ | Reducer dùng pure transition; Effect xác minh/điều phối nguồn |

Signals giúp đọc giá trị hiện hành, RxJS quản lý thời gian, NgRx cung cấp luồng action/state dễ quan sát ở quy mô rộng. **Không công cụ nào tự sinh invariant đúng**; invariant phải xuất phát từ domain và được dùng chung.

Template chỉ phát command/đọc ViewModel. Nếu template tự gọi `processed.set(999)`, nó có thể bỏ qua revision, job ID và range checks.

### 19.10. Đáp án bài J — Ma trận kiểm thử

| Yêu cầu | Mức test và assertion |
| --- | --- |
| Initial state hợp lệ | Unit: `stateInvariantErrors(INITIAL_IMPORT_STATE) = []` |
| Progress trong `[0,total]` | Unit: các giá trị -1, 0, total, total+1; accepted/rejected đúng |
| Revision cũ | Unit hoặc marble: `STALE_REVISION`, state cũ cùng reference |
| Sai job ID | Unit/TestBed: `WRONG_JOB`, không cập nhật ViewModel |
| Terminal không hồi sinh | Unit: progressed/succeeded rồi progress tiếp ⇒ `NOT_RUNNING` |
| 100% chưa success | Unit/ViewModel: running 10/10 vẫn `phase='running'` |
| JSON sai shape | Unit parser + HTTP integration: trả null/không ghi state |
| Chuỗi event xen kẽ | Model-based trace: mọi state sau mỗi bước thỏa invariant |
| Disconnect không jobFailed | RxJS/Angular integration: connection disconnected, domain state giữ nguyên |
| Server version/permission/idempotency | Backend/integration tests với concurrent/stale/duplicate operations |

Test UI cuối cùng có thể bổ sung kiểm tra nhãn/trạng thái cho người dùng, nhưng không thay thế test event ordering, request count hoặc invariant tại domain owner.

## 20. Checklist review invariant trước khi tích hợp feature

| Câu hỏi review | Cách kiểm chứng |
| --- | --- |
| **State mô tả đúng domain chưa?** | Có danh sách phases và hợp đồng ý nghĩa từng field |
| **Có loại bỏ tổ hợp boolean mâu thuẫn không?** | Dùng discriminated union khi phases loại trừ nhau |
| **Một snapshot có những điều kiện luôn đúng nào?** | Viết `stateInvariantErrors` hoặc validator tương đương |
| **Có điều kiện phụ thuộc state trước không?** | Kiểm tra progress không giảm, revision tăng, phase transition |
| **State khởi tạo có hợp lệ không?** | Test trực tiếp `P(s₀)` |
| **Mỗi accepted transition có bảo toàn invariant không?** | Test `P(next)` sau từng event |
| **Event bị từ chối có giữ nguyên state không?** | Kiểm tra same reference hoặc dữ liệu bất biến |
| **Ai được quyền cập nhật state?** | Writable Signals riêng tư; reducer/command owner rõ |
| **Command UI khác event server thế nào?** | Tách Requested/Accepted/Succeeded; không tin click là success |
| **Event có đúng entity không?** | Check jobId và context; nếu nhiều jobs dùng keyed owner |
| **Có revision/sequence contract không?** | Chống sự kiện đến muộn, trùng và đảo thứ tự |
| **Event là absolute snapshot hay delta?** | Chọn policy cho revision gaps đúng protocol |
| **Có state terminal rõ ràng không?** | Không hồi sinh từ succeeded/failed nếu domain không cho phép |
| **Progress 100% có thực sự là success không?** | Chỉ hiển thị success khi có terminal event đã xác thực |
| **Lỗi mạng có làm mất thông tin domain không?** | Connection và job/operation state tách riêng |
| **Unsubscribe có bị coi là complete nghiệp vụ không?** | Không phát terminal từ `finalize` |
| **Thao tác ghi có thể kết quả chưa xác định không?** | `unknown/unconfirmed` + đối soát/idempotency |
| **Dữ liệu JSON có được kiểm tra runtime không?** | Parser/schema validate trước transition |
| **Một external event có giả dạng local command được không?** | Server event parser loại trừ commands nội bộ |
| **Có cross-entity invariant không?** | Selection/key/foreign reference được kiểm tra cùng aggregate |
| **Nested state có thể bị mutate ngoài owner không?** | Immutable updates, readonly API, defensive boundaries |
| **Có bắt lỗi nghiệp vụ ngay trong reducer không?** | Reducer thuần trả accepted/rejected; side effects ở nơi riêng |
| **Có telemetry cho event sai contract không?** | Reason codes, phân loại severity, không lộ payload nhạy cảm |
| **Khi mất event có thể lấy snapshot mới không?** | Reconnect/reconciliation policy rõ |
| **Có test dữ liệu biên không?** | Negative, zero, max, NaN/Infinity, ID trống, timestamp không hợp lệ |
| **Có test thứ tự event không?** | Marble/TestScheduler và model trace |
| **Có test HTTP và cleanup không?** | HttpTestingController, owner lifecycle; không suy server rollback |
| **Backend có bảo vệ các invariant authoritative không?** | Version, quyền, transaction, idempotency |
| **Contract đổi thì thay gì?** | State type, parser, reducer, UI và tests được version/đồng bộ |

### 20.1. Mẫu invariant specification ngắn để đưa vào pull request

~~~text
Feature: Import Jobs
Owner: ImportStateOwner / Import feature Store
Valid phases: idle -> running -> succeeded|failed
State constraints:
  total is a positive safe integer
  0 <= processed <= total
  revision is a nonnegative safe integer
  succeeded requires processed=total
Transition constraints:
  jobAccepted only when idle
  progress only for current running job
  event revision > current revision
  processed never decreases
  only verified jobSucceeded marks success
  terminal states ignore late progress
  reset only after terminal; reset UI != server cancellation
External boundaries:
  validate JSON shape; verify jobId/auth context
  connectionLost != jobFailed
  POST timeout -> unconfirmed operation
Tests:
  pure table-driven cases, model trace, marble,
  Signal owner, HTTP parser, backend version/idempotency
Review trigger:
  change in meaning of processed or revision protocol
~~~

Một specification nhỏ như vậy giúp reviewer hỏi **“Event này có được phép tạo state kia không?”** thay vì chỉ hỏi liệu code build được hay chưa.

### 20.2. Quy tắc kết nối Signals, RxJS và NgRx

**Signals** giữ state hiện tại và tính ViewModel. **RxJS** điều phối các sự kiện bất đồng bộ, subscription, cancellation và thứ tự nguồn. **NgRx** có thể cung cấp action/reducer/effect conventions và lịch sử biến đổi để nhiều feature cùng quan sát. Cả ba đều nên dựa vào một **hợp đồng invariant nhất quán** chứ không tự thêm một bộ rule khác nhau ở template, service và reducer.

Không nhất thiết dùng NgRx để bảo vệ một state machine nhỏ; một service Signals có private state và pure transition đã đủ khi owner rõ. Ngược lại, nhiều writers, versioned operations, WebSocket, optimistic updates và nhu cầu audit là các dấu hiệu nên đánh giá một feature/application store có event model chuẩn.

**Kết luận:** Xác định invariant là cách biến yêu cầu nghiệp vụ thành **quy tắc có thể kiểm chứng** cho mọi state và chuyển đổi state. Hãy bắt đầu từ một mô hình state có kiểu, viết state invariants và bảng chuyển đổi hợp lệ, kiểm tra event theo **đúng entity, đúng revision, đúng phase và đúng contract**, rồi tập trung logic trong pure transition được Angular Signals/RxJS/NgRx tái sử dụng. Khi event sai, giữ state hợp lệ và xử lý vi phạm theo nguyên nhân: stale event có thể bỏ qua, lỗi lập trình phải được phát hiện, mất kết nối cần đối soát, còn thao tác ghi chưa xác định không được tự retry mù. Unit tests, model traces, marble tests và kiểm thử backend giúp chứng minh **không chỉ màn hình cuối đúng, mà cả con đường đi tới trạng thái ấy cũng hợp lệ**.








