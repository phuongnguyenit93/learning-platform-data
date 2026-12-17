# Xử lý error và complete khi nguồn được chuyển thành Signal

> **Chương:** Signals và RxJS  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Angular cung cấp `toSignal()` để đưa giá trị phát từ một RxJS Observable vào hệ thống Signals. Điều này rất thuận tiện cho template: thay vì quản lý `subscribe()` thủ công, component có thể đọc `state()` và Angular tự theo dõi giá trị thay đổi. Tuy nhiên, Observable không chỉ có giá trị. Nó còn có **thông báo lỗi (`error`)** và **thông báo kết thúc bình thường (`complete`)**. Signal lại không có hai kênh thông báo này theo cùng ngữ nghĩa.

Nếu bỏ qua sự khác biệt đó, giao diện có thể **ném lỗi khi đọc Signal**, giữ spinner vô hạn dù luồng đã hoàn tất, hoặc báo “thành công” chỉ vì subscription bị hủy khi người dùng chuyển trang. Bài học này tập trung vào cách thiết kế **hợp đồng trạng thái rõ ràng trước khi chuyển Observable thành Signal**.

Sau khi học, bạn có thể:

1. Mô tả hành vi của `toSignal` khi nguồn phát `next`, `error`, `complete`, khi chưa có giá trị và khi bị hủy.
2. Phân biệt **lỗi Observable chưa xử lý** với **giá trị trạng thái lỗi được mô hình hóa**.
3. Giải thích vì sao `complete` mặc định **không trở thành một giá trị mới** của Signal.
4. Chọn vị trí của `catchError`, `retry`, `startWith`, `materialize` và `finalize` theo yêu cầu nghiệp vụ.
5. Xây dựng state `loading/success/error` cho Angular HTTP, và state `active/completed/failed` cho một luồng phát nhiều giá trị.
6. Kiểm thử Signal sau khi Observable lỗi/hoàn tất, kiểm thử vòng đời và thời điểm hủy trong Angular.

## 1. Hai mô hình khác nhau: thông báo Observable và giá trị Signal

Một Observable có thể phát **không, một hoặc nhiều** giá trị `next`, sau đó kết thúc bằng **tối đa một** trong hai tín hiệu terminal:

- `complete`: nguồn kết thúc bình thường, không còn thông báo tiếp theo.
- `error`: nguồn kết thúc do lỗi, không còn thông báo tiếp theo.

Một Observable cũng có thể **không bao giờ kết thúc**, ví dụ WebSocket, stream sự kiện DOM hoặc `interval` chưa giới hạn.

~~~text
Nguồn hoàn tất:      next(A) -- next(B) -- complete
Nguồn thất bại:      next(A) -- error(E)
Nguồn còn hoạt động: next(A) -- next(B) -- ... (chưa terminal)
Nguồn trống:         complete
Nguồn im lặng:       ... (không next, không complete)
~~~

Signal thì có giao diện chủ yếu là **đọc giá trị hiện hành** bằng `value()` và cơ chế dependency theo các lần đọc. Signal không có phương thức tương đương `value.complete()` hay một kênh `subscribe({ error, complete })` mà template có thể đọc trực tiếp.

### 1.1. Ánh xạ mặc định khi dùng `toSignal`

| Thông báo / tình huống nguồn | Điều xảy ra khi chuyển bằng `toSignal` |
| --- | --- |
| `next(value)` | Giá trị Signal được cập nhật theo `value` |
| `error(error)` **chưa xử lý** | Lỗi được lưu để **ném ra khi đọc Signal** |
| `complete()` | Subscription nguồn kết thúc; Signal **giữ giá trị cuối cùng** |
| Chưa có `next` | Signal trả `initialValue` nếu có, hoặc `undefined` theo overload thông thường |
| `EMPTY` hoàn tất không phát `next` | Signal giữ giá trị ban đầu/`undefined`; không có “cờ complete” tự sinh |
| `NEVER` không phát và không kết thúc | Signal cũng giữ giá trị ban đầu/`undefined`, dù nguồn vẫn chờ |
| Consumer bị destroy, subscription được dọn | Signal không tự chuyển thành “completed”; đó là lifecycle của owner |

**Hệ quả quan trọng:** chỉ đọc Signal, ta không phân biệt được `EMPTY` đã hoàn tất với `NEVER` còn im lặng nếu không thiết kế trạng thái terminal riêng.

### 1.2. Sơ đồ chuyển đổi

~~~mermaid
flowchart LR
    O["Observable: next / error / complete"] --> T["toSignal"]
    T --> S["Signal: giá trị hiện hành"]
    O -. "error chưa được xử lý" .-> E["Đọc Signal có thể throw"]
    O -. "complete" .-> C["Giữ lại giá trị cuối"]
    S --> V["Template đọc state()"]
~~~

`toSignal` không tự quyết định một lỗi mạng nên hiển thị nút Thử lại, một danh sách trống là thất bại hay thành công, hoặc khi nào một import được xem là hoàn tất. Đó là **ngữ nghĩa nghiệp vụ** phải được mô hình hóa ở nguồn hoặc trong lớp ViewModel.

## 2. Thử nghiệm tối thiểu: next, error và complete

Các đoạn sau sử dụng API của Angular Signals/RxJS. `toSignal` cần **injection context** theo mặc định; trong test có thể gọi trong `TestBed.runInInjectionContext(...)`, còn trong component thường gọi tại field initializer hoặc constructor.

### 2.1. `next` cập nhật; `complete` giữ giá trị cuối

~~~ts
import { signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

// Ví dụ thực hiện bên trong injection context Angular:
const source$ = new Subject<number>();
const count = toSignal(source$, { initialValue: 0 });

console.log(count()); // 0

source$.next(10);
console.log(count()); // 10

source$.next(20);
console.log(count()); // 20

source$.complete();
console.log(count()); // 20, không có thông báo "completed" mới.
~~~

Signal **không tự hoàn tất** khi nguồn hoàn tất. Nó tiếp tục là một getter có thể đọc giá trị cuối cùng. Giá trị đó có thể vẫn hoàn toàn hợp lệ, chẳng hạn tổng số record đã nhận sau khi một HTTP GET hoàn tất.

### 2.2. Lỗi chưa xử lý sẽ được ném khi đọc Signal

~~~ts
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

const source$ = new Subject<number>();
const latest = toSignal(source$, { initialValue: 0 });

source$.next(5);
console.log(latest()); // 5

source$.error(new Error('Mất kết nối'));

// Lỗi của source được ném khi consumer đọc Signal:
try {
  console.log(latest());
} catch (error) {
  console.error('Đọc Signal gặp lỗi:', error);
}
~~~

Đây là hành vi **lan truyền lỗi**, không phải một giá trị kiểu `{ kind: 'error' }`. Nếu template có `{{ latest() }}`, lần đọc đó có thể làm lỗi nổi lên trong quá trình đánh giá template. Angular error handling có thể báo lỗi, nhưng điều đó **không tạo giao diện lỗi thân thiện theo nghiệp vụ**.

Không nên dựa vào việc template tự `try/catch` vì biểu thức template không phải nơi thích hợp để xử lý luồng error. Muốn state lỗi hiển thị rõ, hãy **chuyển lỗi Observable thành giá trị ViewModel trước khi gọi `toSignal`**.

### 2.3. Nguồn hoàn tất đồng bộ

~~~ts
import { of } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

const answer = toSignal(of(1, 2, 3), {
  requireSync: true
});

console.log(answer()); // 3
~~~

`of(1, 2, 3)` phát cả ba giá trị rồi complete **ngay trong lúc subscribe**; `toSignal` giữ giá trị cuối 3. `requireSync: true` hợp lệ vì nguồn chắc chắn phát ít nhất một `next` đồng bộ khi đăng ký.

Ngược lại, Angular `HttpClient.get` thường phát bất đồng bộ khi nhận HTTP response, nên **không** dùng `requireSync: true` trực tiếp trên HTTP Observable chưa có emission đồng bộ. Có thể dùng `initialValue` hoặc thiết kế state có `startWith(loading)`.

### 2.4. `EMPTY` và `NEVER` nhìn giống nhau nếu thiếu trạng thái

~~~ts
import { EMPTY, NEVER } from 'rxjs';
import { toSignal } from '@angular/core/rxjs-interop';

const empty = toSignal(EMPTY, {
  initialValue: 'đang chờ'
});
const never = toSignal(NEVER, {
  initialValue: 'đang chờ'
});

console.log(empty()); // "đang chờ" — dù source đã complete.
console.log(never()); // "đang chờ" — source chưa complete.
~~~

Nếu UI dùng cùng nhãn **“đang chờ”** trong cả hai trường hợp, một tác vụ đã kết thúc không có dữ liệu có thể bị hiển thị là đang chạy mãi. Khi **hoàn tất không có giá trị** mang ý nghĩa riêng, ta cần phát **một giá trị trạng thái terminal** trước khi kết nối Observable sang Signal.

## 3. Chọn chính sách lỗi trước `toSignal`

Lỗi của Observable có thể xuất hiện do HTTP 404, 500, network timeout, lỗi parse, lỗi backend, hoặc một operator ở giữa pipeline ném exception. Không nên áp dụng cùng một fallback cho tất cả tình huống mà không phân tích hợp đồng.

### 3.1. Phân biệt hai thiết kế

**Thiết kế A — để lỗi nổi lên khi đọc Signal:**

~~~ts
const products = toSignal(
  http.get<Product[]>('/api/products'),
  { initialValue: [] as Product[] }
);
~~~

Khi GET lỗi, `products()` có thể throw. Đồng thời `initialValue: []` làm UI không phân biệt **chưa tải** với **đã tải thành công nhưng không có sản phẩm**. Thiết kế này chỉ phù hợp khi thực sự muốn coi lỗi là lỗi chương trình được xử lý ở một ranh giới cao hơn, chứ không phải lỗi nghiệp vụ cần hiển thị.

**Thiết kế B — biểu diễn lỗi thành dữ liệu trạng thái có kiểu:**

~~~ts
import { catchError, map, of, startWith } from 'rxjs';

type LoadState<T> =
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };

const state$ = http.get<Product[]>('/api/products').pipe(
  map((data): LoadState<Product[]> => ({
    kind: 'success',
    data
  })),
  catchError(() => of<LoadState<Product[]>>({
    kind: 'error',
    message: 'Không thể tải danh sách sản phẩm.'
  })),
  startWith({ kind: 'loading' } as LoadState<Product[]>)
);

const state = toSignal(state$, {
  requireSync: true
});
~~~

`state` bây giờ có một giá trị hợp lệ theo union state từ lúc đầu và không ném lỗi **vì lỗi HTTP đã được chuyển thành thông báo `next` mang state `error`**. Phân biệt rõ:

- `loading`: đang chờ kết quả.
- `success` với `data: []`: GET hoàn tất về mặt dữ liệu và trả danh sách trống.
- `error`: yêu cầu thất bại theo chính sách của feature.

Vì `startWith` phát `loading` đồng bộ, ví dụ `requireSync: true` này có cơ sở. **Đừng bỏ `startWith` rồi vẫn giữ `requireSync`** nếu nguồn không phát đồng bộ.

### 3.2. `catchError` là ranh giới quy đổi từ lỗi sang giá trị

~~~ts
const safe$ = source$.pipe(
  catchError(error => {
    return of<LoadState<Product[]>>({
      kind: 'error',
      message: 'Không tải được dữ liệu.'
    });
  })
);
~~~

`catchError` thay một nguồn đã lỗi bằng một Observable thay thế; khi `of(errorState)` phát rồi complete, `toSignal` giữ **giá trị errorState**. Không còn lỗi gốc truyền đến `toSignal` theo nhánh đó.

Điều này khác với:

~~~ts
import { throwError } from 'rxjs';

const stillThrows$ = source$.pipe(
  catchError(error => {
    // Vẫn phát error; toSignal sẽ nhìn thấy lỗi đó.
    return throwError(() => error);
  })
);
~~~

Chính sách có thể cần rethrow trong một số luồng lỗi chương trình, nhưng nếu template phải hiển thị một trạng thái rõ ràng, cần **xử lý lỗi có chủ đích trước ranh giới `toSignal`**. Không dùng `catchError(() => of([]))` nếu một mảng rỗng có nghĩa “thành công không có dữ liệu” khác với “không kết nối được”.

### 3.3. `retry` được đặt trước hay sau `catchError`?

~~~ts
import { retry, catchError, of, timer } from 'rxjs';

const state$ = http.get<Product[]>('/api/products').pipe(
  retry({
    count: 2,
    delay: (_error, retryIndex) => timer(300 * retryIndex)
  }),
  map((data): LoadState<Product[]> => ({
    kind: 'success',
    data
  })),
  catchError(() => of<LoadState<Product[]>>({
    kind: 'error',
    message: 'Đã thử tải lại nhưng chưa thành công.'
  })),
  startWith({ kind: 'loading' } as LoadState<Product[]>)
);
~~~

Thứ tự này có ý nghĩa: HTTP có thể được thử lại tối đa 2 lần **bổ sung**; khi hết lượt thì lỗi cuối được chuyển thành state `error`. Nếu `catchError` chuyển lỗi thành `of(errorState)` **trước** `retry`, operator retry phía sau không còn lỗi để quan sát và sẽ không gửi lại GET như mong đợi.

**Giới hạn an toàn:** retry chỉ nên dùng khi hợp đồng của tác vụ cho phép. Với một POST tạo đơn/thu tiền, lỗi transport có thể xảy ra **sau khi server đã commit**; retry mù có thể nhân đôi giao dịch. `toSignal` không thay đổi rủi ro này. Với thao tác ghi, cần idempotency phía server, định danh logical operation và đối soát kết quả bất định trước khi bật retry.

## 4. `complete` không tự chuyển thành `completed` trong Signal

Một nguồn HTTP GET thông thường phát dữ liệu rồi complete. Đối với giao diện, nhận response thành công thường đã đủ để hiển thị `success`; không nhất thiết cần trạng thái `completed` riêng.

Tuy nhiên, có những luồng mà **hoàn tất mang ý nghĩa nghiệp vụ khác với giá trị phát gần nhất**, ví dụ:

- Tiến độ import đang ở 95% nhưng nguồn hoàn tất: cần hiển thị “Đã hoàn tất” theo hợp đồng của nguồn.
- Quá trình export phát nhiều mảnh dữ liệu rồi complete: cần biết mảnh cuối đã được phát.
- Một task chỉ báo “đã xử lý xong” qua `complete`, không có thông điệp kết thúc riêng.
- Một luồng có thể hoàn tất mà **không phát giá trị nào**: “không có bản ghi nào để xử lý” khác “vẫn đang đợi”.

Nếu chỉ viết:

~~~ts
const progress = toSignal(progress$, { initialValue: 0 });
~~~

thì sau khi `progress$` hoàn tất, `progress()` vẫn trả số phần trăm cuối. Nó **không tự chuyển thành 100**, không có flag `done` và không báo vì sao nguồn chấm dứt. Đừng tự suy rằng `complete` có nghĩa nghiệp vụ đã **thành công**: nguồn có thể hoàn tất do `take(n)`, `takeUntil` hoặc một chính sách dừng sớm.

### 4.1. Cách đơn giản: phát marker thành giá trị khi complete

Với nguồn mà `complete` thực sự là dấu hiệu thành công:

~~~ts
import { endWith, map, startWith } from 'rxjs';

type BasicProgress =
  | { kind: 'waiting' }
  | { kind: 'progress'; percent: number }
  | { kind: 'completed' };

const basicProgress$ = percentSource$.pipe(
  map((percent): BasicProgress => ({
    kind: 'progress',
    percent
  })),
  endWith({ kind: 'completed' } as BasicProgress),
  startWith({ kind: 'waiting' } as BasicProgress)
);

const basicProgress = toSignal(basicProgress$, {
  requireSync: true
});
~~~

`endWith(...)` phát một giá trị **sau khi nguồn hoàn tất bình thường**. Vì vậy Signal có thể giữ `{kind:'completed'}`. Nếu nguồn **error** và không có xử lý chuyển lỗi thành hoàn tất, `endWith` không tự phát completed.

**Bẫy vị trí operator:**

~~~ts
const misleading$ = percentSource$.pipe(
  catchError(() => of(-1)), // Đổi lỗi thành giá trị rồi complete.
  endWith('completed')      // Sau lỗi cũng phát 'completed'!
);
~~~

Ở đây `catchError` trả một Observable hoàn tất thành công, nên `endWith` ở ngoài **không còn biết** đã có lỗi ban đầu và vẫn phát completed. Nếu UI coi completed là “nghiệp vụ thành công”, thiết kế sai.

Một cách cho trường hợp đơn giản là **đặt marker completed ở nhánh nguồn bình thường rồi mới bắt lỗi**:

~~~ts
type ProgressState =
  | { kind: 'progress'; percent: number }
  | { kind: 'completed' }
  | { kind: 'failed'; message: string };

const states$ = percentSource$.pipe(
  map((percent): ProgressState => ({ kind: 'progress', percent })),
  endWith({ kind: 'completed' } as ProgressState),
  catchError(() => of<ProgressState>({
    kind: 'failed',
    message: 'Không xử lý được tác vụ.'
  }))
);
~~~

Khi nguồn error, `endWith` không phát completed; `catchError` đổi lỗi thành state failed. Khi nguồn complete, marker completed được phát. **Thứ tự operator quyết định ngữ nghĩa terminal**.

### 4.2. `materialize`: biến cả ba loại thông báo thành dữ liệu

Khi cần kiểm soát đầy đủ `next/error/complete`, RxJS `materialize()` biến notification của Observable thành **giá trị `next`** chứa loại thông báo:

| Thông báo nguồn | Sau `materialize` |
| --- | --- |
| `next(value)` | `Notification { kind: 'N', value }` được phát như một giá trị |
| `error(error)` | `Notification { kind: 'E', error }` được phát như một giá trị, sau đó nguồn materialized hoàn tất |
| `complete()` | `Notification { kind: 'C' }` được phát như một giá trị, sau đó nguồn materialized hoàn tất |

~~~ts
import { materialize, of } from 'rxjs';

of('A', 'B').pipe(materialize()).subscribe(note => {
  console.log(note.kind, note.value);
});

// N A
// N B
// C undefined
~~~

Tại thời điểm `materialize` phát `Notification('E')`, chính Observable đã materialize không còn error xuống downstream theo cách cũ; terminal lỗi đã trở thành **một thông báo giá trị có thể ánh xạ sang state**.

Vì `materialize` còn biểu diễn **complete không có giá trị**, nó phù hợp khi cần xử lý `EMPTY`, `throwError` và `of(...)` bằng cùng một pipeline có kiểu.

### 4.3. Một hàm chuyển Observable thành state terminal có giữ giá trị cuối

Ta sẽ giữ nguyên giá trị cuối để giao diện có thể hiển thị cả **tiến độ đã đạt được** khi tác vụ kết thúc. Hàm dưới đây không cần Angular injection context; chỉ trả Observable của trạng thái.

~~~ts
import {
  materialize,
  Notification,
  Observable,
  scan,
  startWith
} from 'rxjs';

type StreamState<T> =
  | { kind: 'waiting' }
  | { kind: 'active'; latest: T }
  | {
      kind: 'completed';
      latest: T | undefined;
      hasValue: boolean;
    }
  | {
      kind: 'failed';
      message: string;
      latest: T | undefined;
      hasValue: boolean;
    };

function safeMessage(error: unknown): string {
  return error instanceof Error
    ? error.message
    : 'Nguồn dữ liệu gặp lỗi.';
}

function toStreamState<T>(
  source$: Observable<T>
): Observable<StreamState<T>> {
  const initial: StreamState<T> = { kind: 'waiting' };

  return source$.pipe(
    materialize(),
    scan(
      (
        previous: StreamState<T>,
        note: Notification<T>
      ): StreamState<T> => {
        if (note.kind === 'N') {
          return {
            kind: 'active',
            latest: note.value as T
          };
        }

        // Theo giao thức Observable, một terminal xuất hiện
        // sau các next trước đó và chỉ xuất hiện tối đa một lần.
        const hadValue = previous.kind === 'active';
        const latest = hadValue ? previous.latest : undefined;

        if (note.kind === 'C') {
          return {
            kind: 'completed',
            latest,
            hasValue: hadValue
          };
        }

        return {
          kind: 'failed',
          message: safeMessage(note.error),
          latest,
          hasValue: hadValue
        };
      },
      initial
    ),
    startWith(initial)
  );
}
~~~

**Ý nghĩa của hai thuộc tính `latest` và `hasValue`:** nguồn có thể phát chính giá trị `undefined` nếu kiểu `T` cho phép. `hasValue` nói rõ đã từng có `next` hay chưa, tránh nhầm “giá trị undefined hợp lệ” với “chưa có dữ liệu”.

### 4.4. Đọc kết quả trong Angular

~~~ts
// Trong field initializer của component/service có injection context:
readonly state = toSignal(
  toStreamState(this.importEvents$),
  { requireSync: true }
);
~~~

`startWith(initial)` bảo đảm nguồn đã chuẩn hóa phát state `waiting` đồng bộ khi `toSignal` subscribe. Sau đó:

- Nguồn `next(40)` → state `active` với `latest: 40`.
- Nguồn `next(70)` → state `active` với `latest: 70`.
- Nguồn `complete()` → state `completed`, `latest: 70`, `hasValue: true`.
- Nguồn `error(Error('Hỏng'))` → state `failed`, giữ `latest` và thông báo lỗi.
- Nguồn `EMPTY` → state `completed` với `hasValue: false`.

Thông báo `complete` và `error` đã được **mô hình hóa thành các giá trị** trước khi đưa vào Signal. Bởi vậy template có thể phân nhánh an toàn mà không dựa vào việc bắt lỗi khi đọc Signal.

### 4.5. Chỉ ghi `completed` khi đúng hợp đồng của nguồn

Sự tồn tại của `Notification('C')` chứng minh **Observable kết thúc bình thường**, chưa chắc chứng minh một job trên server thành công. Ví dụ:

~~~ts
const limited$ = serverEvents$.pipe(
  take(5)
);
~~~

`limited$` complete sau 5 thông báo, nhưng có thể job phía server vẫn đang chạy. Nếu UI báo “Hoàn thành import” vì Observable này complete, đó là lỗi diễn giải. Cần chọn một nguồn có hợp đồng rằng **complete nghĩa là job kết thúc**, hoặc quan sát một event domain rõ ràng như `{type:'job-succeeded'}`.

**Tóm lại:** `materialize` giúp giữ nguyên sự khác nhau giữa các loại terminal ở tầng RxJS; việc đặt nhãn “đã hoàn thành nghiệp vụ” vẫn là trách nhiệm của thiết kế API.

## 5. `finalize` không đồng nghĩa với `complete`

Một lỗi phổ biến là đặt:

~~~ts
const job$ = api.watchJob(jobId).pipe(
  finalize(() => {
    // Sai: finalize cũng chạy khi error hoặc unsubscribe.
    showSuccess('Đã xử lý xong');
  })
);
~~~

`finalize` được gọi khi subscription kết thúc bởi:

1. Nguồn `complete`.
2. Nguồn `error`.
3. Consumer `unsubscribe`, bao gồm khi `toSignal` dọn subscription lúc component bị hủy.
4. Một operator như `switchMap` hủy inner cũ vì sự kiện mới.

Vì thế `finalize` thích hợp để **dọn tài nguyên, đóng kết nối phụ, dừng đo thời gian hoặc ghi nhận subscription đã kết thúc**. Nó **không** phải nguồn thông tin “tác vụ đã thành công”.

~~~ts
const observed$ = source$.pipe(
  tap({
    next: value => logger.recordValue(value),
    error: error => logger.recordFailure(error),
    complete: () => logger.recordSourceComplete()
  }),
  finalize(() => logger.recordSubscriptionClosed())
);
~~~

Trong đoạn này, callback `tap({complete})` chỉ chạy khi có thông báo `complete` đi qua vị trí của nó; callback `finalize` chạy cả khi bị hủy. Tuy nhiên việc ghi log bên trong `tap` **không tự cập nhật Signal** thành state completed: để template biết, phải phát một giá trị (ví dụ `endWith` hoặc `materialize`) hoặc cập nhật một state owner có hợp đồng rõ ràng.

## 6. Ví dụ Angular hoàn chỉnh: HTTP tìm kiếm có state lỗi nhưng tiếp tục nhận yêu cầu mới

Một màn hình tìm sản phẩm nhận nhiều từ khóa trong vòng đời component. Yêu cầu nghiệp vụ:

- Nhập từ khóa sẽ tạo HTTP GET tìm kiếm.
- Truy vấn mới làm kết quả của truy vấn trước **không còn hợp lệ**.
- Mỗi lần tìm phát trạng thái `loading` rồi `success` hoặc `error`.
- HTTP lỗi không làm toàn bộ hộp tìm kiếm “chết”; người dùng vẫn tìm tiếp.
- Một response thành công chứa mảng rỗng **không được coi là lỗi**.
- Khi HTTP GET hoàn tất sau response, Signal giữ trạng thái success; UI không cần một terminal marker riêng.

### 6.1. Model và API

~~~ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

interface Product {
  id: string;
  title: string;
  price: number;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; products: Product[] }
  | { kind: 'error'; query: string; message: string };

@Injectable({ providedIn: 'root' })
export class ProductSearchApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products/search', {
      params: { q: query }
    });
  }
}
~~~

Service chỉ biết request và kiểu dữ liệu. Nó không tự subscribe và không cập nhật Signal của component khi nhận response. Việc một lần query lỗi có làm ngừng hộp tìm kiếm hay không thuộc pipeline ở **tầng điều phối feature**.

### 6.2. Component với `FormControl`, `switchMap` và `toSignal`

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  inject
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule
} from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input id="query" type="search"
           [formControl]="queryControl" />

    @let view = state();
    @switch (view.kind) {
      @case ('idle') {
        <p>Nhập từ khóa để tìm kiếm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tìm: {{ view.query }}</p>
      }
      @case ('error') {
        <p role="alert">{{ view.message }}</p>
      }
      @case ('success') {
        <p>Tìm thấy {{ view.products.length }} sản phẩm.</p>
        @for (product of view.products; track product.id) {
          <article>
            <h3>{{ product.title }}</h3>
            <p>{{ product.price }}</p>
          </article>
        } @empty {
          <p>Không có sản phẩm phù hợp.</p>
        }
      }
    }
  `
})
export class ProductSearchComponent {
  private readonly api = inject(ProductSearchApi);

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });

  private readonly searchState$ =
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
      map(query => query.trim()),
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(query => {
        if (query.length === 0) {
          return of<SearchState>({ kind: 'idle' });
        }

        return this.api.search(query).pipe(
          map((products): SearchState => ({
            kind: 'success',
            query,
            products
          })),
          catchError(() => of<SearchState>({
            kind: 'error',
            query,
            message: 'Không thể tìm kiếm. Vui lòng thử lại.'
          })),
          startWith({ kind: 'loading', query } as SearchState)
        );
      })
    );

  readonly state = toSignal(this.searchState$, {
    initialValue: { kind: 'idle' } as SearchState
  });
}
~~~

Ứng dụng cần cấu hình `provideHttpClient()` và API nhận query parameter `q`. Code dùng cú pháp control flow của Angular hiện đại.

**Các điểm mấu chốt:**

1. `toSignal` đăng ký `searchState$` ngay trong injection context của component và mặc định dọn subscription theo vòng đời component.
2. Mỗi HTTP là inner Observable do `switchMap` sở hữu. Khi query mới **đã qua debounce**, inner cũ bị unsubscribe ở client và response của inner ấy không thể cập nhật state phía downstream.
3. `catchError` ở **bên trong inner** đổi lỗi một HTTP thành `SearchState.error`. Sau khi inner đó complete, `valueChanges` **vẫn sống** để xử lý query tiếp theo.
4. `startWith(loading)` nằm **trong inner** để phát trạng thái tải cho **mỗi lần tìm**, không chỉ khi component khởi tạo.
5. HTTP GET thông thường phát một response rồi complete. Signal giữ state `success` hoặc `error` gần nhất; **không phải thêm một state completed** sau mỗi GET nếu response đã là kết quả cuối theo hợp đồng.

### 6.3. Phạm vi `catchError` quyết định khả năng tiếp tục sử dụng màn hình

Một cách đặt operator dễ gây lỗi:

~~~ts
// Anti-pattern với form cần dùng lâu dài:
const stopsAfterFirstError$ = queryControl.valueChanges.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of<Product[]>([]))
);
~~~

Khi inner HTTP báo lỗi, `catchError` ở **bên ngoài** `switchMap` thay toàn bộ chuỗi bằng `of([])` rồi complete. `toSignal` sẽ giữ `[]` cuối cùng; những lần gõ tiếp theo **không còn gửi HTTP**, dù component vẫn đang hiện trên màn hình.

Sai lầm ở đây vừa là **vị trí xử lý lỗi**, vừa là **dùng mảng rỗng để đại diện lỗi**. Với form hoặc event stream cần tồn tại lâu, thường nên xử lý lỗi của từng request trong inner, giữ outer đang lắng nghe.

### 6.4. Mỗi trạng thái có ý nghĩa giao diện độc lập

| State | Diễn giải | Hành vi UI |
| --- | --- | --- |
| `idle` | Chưa có từ khóa hợp lệ | Hướng dẫn nhập |
| `loading` | Truy vấn đã bắt đầu và đang chờ kết quả | Hiển thị tiến trình |
| `success` với danh sách không rỗng | HTTP trả dữ liệu | Hiển thị sản phẩm |
| `success` với `[]` | HTTP thành công, không có sản phẩm phù hợp | Thông báo kết quả trống |
| `error` | Request tương ứng thất bại | Thông báo lỗi; vẫn cho nhập truy vấn mới |

**Chi tiết thời gian:** vì `debounceTime(250)` đứng **trước `switchMap`**, khi người dùng vừa gõ phím mới, HTTP cũ chưa bị hủy cho đến khi query mới qua debounce. Nếu yêu cầu “hủy request cũ ngay khi ký tự đổi”, chuyển timer vào inner của `switchMap` để sự kiện thay đổi đầu vào kích hoạt hủy ngay.

~~~ts
import { timer, switchMap } from 'rxjs';

const requests$ = queryChanges$.pipe(
  switchMap(query =>
    timer(250).pipe(
      switchMap(() => api.search(query))
    )
  )
);
~~~

Đoạn này chỉ minh họa **vị trí hủy**, chưa bao gồm state/error. Việc hoàn thiện ViewModel phải theo chính sách thời gian của sản phẩm, không chỉ chọn operator vì cú pháp ngắn.

### 6.5. Khi cần phân biệt “complete” của toàn bộ tương tác

Ở ví dụ search, outer `queryControl.valueChanges` thường tồn tại cho đến khi form/component bị dọn. Vì vậy **không có một complete nghiệp vụ cho toàn bộ hoạt động tìm kiếm** để chờ.

Khi component bị destroy, `toSignal` unsubscribe. Không được coi unsubscribe này là “đã tìm kiếm thành công” hay “đã hoàn thành mọi yêu cầu”. Nếu một workflow thật sự có một thời điểm kết thúc riêng, hãy biểu diễn nó thành **state domain** hoặc dùng luồng mà terminal complete có hợp đồng rõ như mục 4.

## 7. Ví dụ luồng nhiều giá trị: theo dõi tiến độ và thông báo terminal

Giả sử một nguồn streaming phát các phần trăm hoàn tất của một tác vụ import:

~~~ts
interface ImportProgress {
  percent: number;
  processed: number;
}

// Một adapter API phù hợp có thể trả Observable<ImportProgress>.
// Hợp đồng ví dụ: complete thật sự nghĩa là import đã hoàn tất.
declare const importProgress$: Observable<ImportProgress>;
~~~

Ta có thể dùng `toStreamState` đã xây ở mục 4:

~~~ts
const importState$ = toStreamState(importProgress$);

// Khi tạo trong injection context:
const importState = toSignal(importState$, {
  requireSync: true
});
~~~

Template chỉ đọc union state:

~~~html
@let view = importState();

@switch (view.kind) {
  @case ('waiting') {
    <p>Đang khởi tạo import...</p>
  }
  @case ('active') {
    <p role="status">
      Đã xử lý {{ view.latest.processed }} bản ghi
      ({{ view.latest.percent }}%).
    </p>
  }
  @case ('completed') {
    <p>Luồng import đã kết thúc bình thường.</p>
    @if (view.hasValue) {
      <p>Tiến độ cuối: {{ view.latest?.percent }}%.</p>
    } @else {
      <p>Luồng hoàn tất mà không phát tiến độ.</p>
    }
  }
  @case ('failed') {
    <p role="alert">Import lỗi: {{ view.message }}</p>
    @if (view.hasValue) {
      <p>Giá trị cuối được nhận: {{ view.latest?.percent }}%.</p>
    }
  }
}
~~~

Trong ví dụ, `complete` được ánh xạ sang `completed` vì **hợp đồng adapter** đã nói rõ terminal complete tương đương tác vụ import hoàn thành. Nếu source chỉ là luồng kết nối WebSocket bị đóng bình thường trong khi job vẫn chạy, **không dùng hợp đồng ấy**; cần đọc event domain xác nhận import hoàn tất từ server.

### 7.1. Phân biệt lỗi kết nối với lỗi tác vụ

Một adapter SSE/WebSocket có thể gặp:

- **Lỗi transport**: mất kết nối, server chưa chắc dừng job.
- **Event nghiệp vụ failure**: server thông báo job đã thất bại.
- **Complete của kết nối**: stream không còn phát, nhưng job có thể còn trạng thái cần tra cứu.

Không tự gộp cả ba thành `{kind:'failed'}` hoặc `{kind:'completed'}`. Nếu có operation ID, có thể xác minh job qua một API đọc trạng thái rồi mới cập nhật ViewModel. State như `reconnecting` hoặc `unknown` có thể phù hợp khi kết quả chưa rõ.

### 7.2. Muốn khởi động lại job cần một nguồn mới

Một `Subject` sau `complete()` hoặc `error()` không thể “mở lại” để phát tiếp cùng subscription cũ. Một Signal chứa state completed cũng không tự làm source sống lại. Nếu người dùng bắt đầu job mới, hãy tạo một **logical operation mới**, với ID và Observable tương ứng, rồi điều phối bằng `switchMap`/`concatMap`/`exhaustMap` tùy quy tắc concurrency.

Ví dụ quy tắc chỉ theo dõi job đang được chọn:

~~~ts
const selectedJobState$ = selectedJobId$.pipe(
  switchMap(jobId =>
    toStreamState(jobApi.watchProgress(jobId))
  )
);

const selectedJobState = toSignal(selectedJobState$, {
  initialValue: { kind: 'waiting' } as StreamState<ImportProgress>
});
~~~

Khi chuyển sang job khác, `switchMap` unsubscribe kết nối theo dõi job cũ; việc hủy theo dõi **không có nghĩa hủy job đã khởi chạy trên server**.

## 8. Vòng đời `toSignal`, `DestroyRef` và `manualCleanup`

`toSignal` tạo **một subscription vào Observable ngay khi được gọi**, không chờ đến lúc template đọc Signal lần đầu. Trong Angular component/service, mặc định subscription được dọn khi injection context tương ứng bị destroy.

~~~ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-status',
  standalone: true,
  template: `<p>Trạng thái: {{ status() }}</p>`
})
export class StatusComponent {
  private readonly source = inject(StatusService);

  // Một lần tạo Signal => một subscription của source.
  readonly status = toSignal(this.source.status$, {
    initialValue: 'đang chờ'
  });
}
~~~

**Không** gọi `toSignal(this.source.status$)` từ getter, `computed` hoặc template để “lấy nhanh giá trị”. Mỗi lần gọi `toSignal` mới có thể tạo subscription mới; với HTTP cold, nhiều subscription có thể gửi thêm request.

### 8.1. Hủy subscription không phát `complete` mới

~~~ts
const source$ = api.watchProgress(jobId).pipe(
  finalize(() => diagnostics.connectionClosed())
);

const state = toSignal(
  toStreamState(source$),
  { initialValue: { kind: 'waiting' } as StreamState<ImportProgress> }
);
~~~

Nếu component bị destroy khi job chưa hoàn tất, Angular unsubscribe kết nối; callback `finalize` chạy, nhưng `materialize` **không nhận một notification `complete` từ nguồn chỉ vì bị unsubscribe**. Vì vậy state không được chuyển sang `completed` giả.

Đây là điểm phân biệt cần thiết: **terminal message của nguồn** và **quyết định hủy quan sát của consumer** là hai sự kiện khác nhau. Nếu ứng dụng cần nhớ “đã hủy theo dõi”, nó phải được quản lý ở owner thích hợp, không coi đó là thành công nghiệp vụ.

### 8.2. `manualCleanup: true` dành cho nguồn tự quản lý kết thúc

Trong một số tình huống, nguồn có vòng đời độc lập với injection context và cần tiếp tục hoạt động cho đến khi **tự complete/error**. `toSignal` hỗ trợ:

~~~ts
const result = toSignal(finiteSource$, {
  initialValue: 'pending',
  manualCleanup: true
});
~~~

Với `manualCleanup: true`, `toSignal` **không cần** tự dùng `DestroyRef` để gắn cleanup vào component; subscription sẽ tồn tại đến khi nguồn kết thúc hoặc một cơ chế teardown upstream khác tác động. Đây không phải giá trị mặc định nên chọn cho mọi nguồn.

Nếu `finiteSource$` thực chất là `NEVER`, WebSocket hoặc interval vô hạn, `manualCleanup: true` có thể giữ tài nguyên sau khi component rời đi. Ngay cả với HTTP, continuation sau destroy phải phù hợp ownership; đừng dùng để “cứu” một POST quan trọng bằng cách giữ component subscription, vì lệnh ghi trên server vẫn cần chính sách idempotency và đối soát.

### 8.3. `injector`, `requireSync` và nguồn bị hủy

| Tùy chọn / đặc điểm | Ý nghĩa chính | Điều không được suy ra |
| --- | --- | --- |
| `initialValue` | Giá trị Signal trước `next` đầu tiên | Không có nghĩa source đã phát dữ liệu |
| `requireSync: true` | Yêu cầu nguồn phát ít nhất một giá trị đồng bộ khi subscribe | Không làm HTTP bất đồng bộ trở thành đồng bộ |
| `injector` | Cung cấp injection context rõ ràng khi gọi ngoài nơi inject mặc định | Không tự định nghĩa chính sách retry/error |
| `manualCleanup: true` | Không tự dọn theo DestroyRef | Không bảo đảm nguồn hữu hạn hoặc tránh leak |
| `equal` | Có thể xác định hai giá trị Signal được coi là tương đương | Không che lỗi hoặc thông báo complete; không thay đổi terminal semantics |

Nếu dùng `requireSync` và nguồn không phát đồng bộ, Angular có thể ném lỗi **ngay khi thiết lập Signal** do vi phạm điều kiện đồng bộ. Điều này khác với lỗi Observable phát **sau đó** và được ném khi Signal được đọc.

### 8.4. Ưu tiên một owner rõ ràng

Các cách phù hợp để Angular tiêu thụ Observable:

- **Template với `AsyncPipe`:** pipe tự subscribe/unsubscribe theo view.
- **Component muốn đọc Signal:** gọi `toSignal` một lần tại injection context và dùng lại Signal.
- **Phải `subscribe` thủ công vì side effect có chủ đích:** dùng `takeUntilDestroyed` và đặt teardown tại ranh giới downstream của flattening.
- **NgRx Effects:** sở hữu xử lý action/I/O theo lifecycle của feature; reducer/selector giữ logic thuần và state.

Không tạo nhiều subscriber tùy ý chỉ để “nghe complete”, rồi một subscriber khác để “nghe next”. Hãy biến terminal event thành một union state **trong một pipeline** nếu nó là thông tin UI cần thiết.

## 9. Hoàn tất trong các loại nguồn khác nhau

Không thể dùng một chiến lược “complete = success” chung cho tất cả Observable. Quy tắc phải xuất phát từ **ngữ nghĩa của nguồn**:

| Nguồn | Hành vi thông thường | Cách biểu diễn cho Signal |
| --- | --- | --- |
| Angular `HttpClient.get<T>()` | Thường phát response rồi complete | `loading → success(data)`; complete chỉ kết thúc subscription |
| HTTP tạo/cập nhật tài nguyên | Thường phát response rồi complete; có side effect server | State result/unknown theo hợp đồng API, không retry bừa |
| `of(1,2,3)` | Phát nhiều giá trị đồng bộ rồi complete | Signal giữ 3, hoặc phát marker complete nếu thật sự cần |
| `EMPTY` | Complete, không `next` | Cần terminal state nếu phải phân biệt với đang chờ |
| `NEVER` | Không `next`, không complete | Initial state tiếp tục tồn tại; timeout nếu nghiệp vụ cần giới hạn |
| `interval(1000)` | Phát liên tục, không tự complete | Signal luôn giữ tick mới nhất; lifecycle cần cleanup |
| `fromEvent` | Thường vô hạn cho đến khi unsubscribe | Không suy hủy listener thành complete nghiệp vụ |
| `WebSocket/SSE` | Kết nối có thể đóng/lỗi độc lập với job server | Phân biệt trạng thái kết nối và trạng thái job |
| Job progress với hợp đồng “complete = done” | Progress rồi complete | Có thể `materialize` thành `completed` |
| Nguồn có `take(1)` hoặc `takeUntil(...)` | Complete do operator dừng sớm | Không tự khẳng định server đã hoàn tất công việc |

### 9.1. Khi chỉ cần kết quả cuối, đừng tạo trạng thái thừa

Một GET lấy hồ sơ người dùng không cần state “complete” tách biệt với “success”, vì response hợp lệ đã cung cấp dữ liệu cần hiển thị. Tạo `{kind:'completed'}` ngay sau `success` có thể làm template mất dữ liệu nếu kiểu completed không giữ `user`.

Ngược lại, một stream tiến độ có thể phát 90%, 95%, 99% rồi mới complete. Nếu UI không có terminal marker, màn hình sẽ giữ 99% mãi và trông như chưa xong. Tách `active/completed` là một quyết định nghiệp vụ đúng trong trường hợp đó.

### 9.2. Nguồn có lỗi sau nhiều giá trị

~~~text
N: dữ liệu 1       N: dữ liệu 2       E: lỗi
      |                 |               |
      v                 v               v
 active(1)          active(2)       failed(latest=2)
~~~

Khi luồng báo lỗi sau dữ liệu trước đó, hai chính sách đều có thể đúng:

1. **Giữ dữ liệu cuối và hiển thị lỗi:** hữu ích nếu dữ liệu có thể tiếp tục xem trong trạng thái degraded.
2. **Không tin dữ liệu cũ nữa:** state lỗi không cung cấp dữ liệu, yêu cầu tải lại.

Hàm `toStreamState` ở mục 4 chọn chính sách thứ nhất: giữ `latest` và `hasValue` khi terminal error. Đây không phải quy tắc toàn cục. Một hệ thống bảo mật, số dư tài khoản hoặc quyền truy cập có thể cần loại bỏ dữ liệu cũ ngay khi context thay đổi.

### 9.3. Timeout và kết quả chưa xác định

~~~ts
import { timeout, catchError, of } from 'rxjs';

const boundedState$ = http.get<Product[]>('/api/products').pipe(
  timeout({ first: 8000 }),
  map((data): LoadState<Product[]> => ({
    kind: 'success',
    data
  })),
  catchError(() => of<LoadState<Product[]>>({
    kind: 'error',
    message: 'Tải dữ liệu quá thời gian cho phép.'
  })),
  startWith({ kind: 'loading' } as LoadState<Product[]>)
);
~~~

Pipeline trên có cùng kiểu `LoadState<Product[]>` ở nhánh success/error/loading. Timeout báo lỗi nếu không nhận giá trị trong khoảng cấu hình và có thể hủy HTTP ở client. Với **GET đọc**, state lỗi thường hợp lý; với **POST ghi**, timeout không chứng minh server chưa commit, nên dùng state `unknown` và tra cứu operation ID thay vì báo chắc chắn thất bại.

## 10. Cẩn trọng với chia sẻ, replay và lỗi đã lưu

Khi nhiều component cần cùng dữ liệu, một Observable thường được chia sẻ trước khi chuyển sang Signal. Nhưng **chia sẻ subscription** và **quy đổi terminal state** là hai chính sách riêng:

~~~ts
import { shareReplay } from 'rxjs';

const sharedState$ = http.get<Product[]>('/api/products').pipe(
  map((data): LoadState<Product[]> => ({
    kind: 'success',
    data
  })),
  catchError(() => of<LoadState<Product[]>>({
    kind: 'error',
    message: 'Lỗi tải dữ liệu.'
  })),
  startWith({ kind: 'loading' } as LoadState<Product[]>),
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Nếu hai consumer `toSignal(sharedState$)`, họ có thể dùng chung một subscription nguồn và nhận lại state cuối theo chính sách `shareReplay`. Tuy nhiên:

- `shareReplay` không tự biết khi nào dữ liệu lỗi/thành công đã **hết hiệu lực**.
- Nếu nguồn hoàn tất thành `errorState` **dưới dạng giá trị**, giá trị này có thể được replay cho subscriber đến muộn; không tự retry chỉ vì có subscriber mới.
- Nếu dữ liệu phụ thuộc user/tenant/route, cache phải có owner và chính sách invalidation phù hợp.
- Gọi `http.get(...).pipe(shareReplay(...))` riêng trong **mỗi lời gọi hàm service** vẫn tạo các Observable cache **khác nhau**, không chia sẻ toàn cục.

Một lỗi khó phát hiện là hiển thị state error đã cache mãi cho dù mạng đã phục hồi. Nếu tính năng có nút **Tải lại**, hãy mô hình hóa nó bằng event điều khiển một lần request mới (ví dụ `refresh$.pipe(switchMap(...))`) hoặc cơ chế xóa cache rõ ràng.

### 10.1. `catchError` trước và sau replay

Nếu `catchError` nằm **trước `shareReplay`**, state error có thể được đưa vào cache như một **giá trị cuối** của nguồn đã complete. Nếu `catchError` nằm **sau** `shareReplay`, mỗi consumer có thể tự chuyển lỗi thành một fallback riêng trong khi chính sách reset/reconnect của shared source áp dụng cho nguồn trước đó.

Hai cấu trúc có thể phục vụ mục đích khác nhau. Quy tắc chung là **xác định một state owner, số lượng request được phép, cách retry và invalidation**, thay vì chỉ đảo vị trí operator để làm lỗi “biến mất”.

## 11. Kiểm thử Angular: nguồn complete và lỗi sau khi `toSignal`

Khi test, cần phân biệt **điều được chứng minh**:

- Test Signal xác nhận giá trị đọc và lỗi đọc.
- Test RxJS xác nhận thứ tự `next/error/complete` và state mapper.
- Test Angular HTTP xác nhận số request, khả năng tiếp tục hoạt động sau lỗi và cancellation ở client.
- Test backend mới có thể chứng minh một job đã thật sự hoàn thành hoặc một thao tác ghi được thực hiện đúng một lần.

### 11.1. Test: Signal giữ giá trị cuối sau complete

~~~ts
import { TestBed } from '@angular/core/testing';
import { toSignal } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

describe('toSignal terminal behavior', () => {
  it('giữ giá trị next cuối cùng khi Observable complete', () => {
    TestBed.configureTestingModule({});
    const source$ = new Subject<number>();

    const latest = TestBed.runInInjectionContext(() =>
      toSignal(source$, { initialValue: 0 })
    );

    expect(latest()).toBe(0);
    source$.next(10);
    source$.next(20);
    expect(latest()).toBe(20);

    source$.complete();
    expect(latest()).toBe(20);
  });
});
~~~

Test chứng minh `complete` **không tự ghi state terminal vào Signal**; người đọc vẫn nhận 20. Nếu hệ thống nghiệp vụ phải hiển thị “đã xong”, nó cần phát completed state như mục 4.

### 11.2. Test: lỗi không xử lý được ném khi đọc

~~~ts
it('throw khi đọc Signal sau lỗi Observable chưa được xử lý', () => {
  TestBed.configureTestingModule({});
  const source$ = new Subject<number>();

  const value = TestBed.runInInjectionContext(() =>
    toSignal(source$, { initialValue: -1 })
  );

  source$.next(5);
  expect(value()).toBe(5);

  source$.error(new Error('network failed'));

  expect(() => value()).toThrowError('network failed');
});
~~~

Test không cần render template. Nó xác nhận cơ chế `toSignal` **không ngầm chuyển Error sang `{kind:'error'}`**. Nếu muốn giao diện tự xử lý lỗi mạng, cần bọc nguồn bằng `catchError` trước chuyển đổi.

### 11.3. Test: chuyển lỗi thành state thì đọc Signal không throw

~~~ts
import { catchError, map, of } from 'rxjs';

it('đọc được error state thay vì throw', () => {
  TestBed.configureTestingModule({});
  const source$ = new Subject<number>();

  type State =
    | { kind: 'loading' }
    | { kind: 'success'; count: number }
    | { kind: 'error'; message: string };

  const state = TestBed.runInInjectionContext(() =>
    toSignal(
      source$.pipe(
        map((count): State => ({ kind: 'success', count })),
        catchError(() => of<State>({
          kind: 'error',
          message: 'Không thể tải.'
        }))
      ),
      { initialValue: { kind: 'loading' } as State }
    )
  );

  source$.error(new Error('Transport error'));

  expect(state()).toEqual({
    kind: 'error',
    message: 'Không thể tải.'
  });
});
~~~

Sau `catchError(() => of(errorState))`, source đã được thay bằng Observable phát errorState rồi complete. Signal giữ lại state error cuối cùng và không ném lỗi ở nhánh này.

### 11.4. Test: `EMPTY` và `NEVER` cần terminal marker nếu muốn phân biệt

~~~ts
import { EMPTY, NEVER } from 'rxjs';

it('không thể biết EMPTY khác NEVER chỉ qua initialValue', () => {
  TestBed.configureTestingModule({});

  const values = TestBed.runInInjectionContext(() => ({
    empty: toSignal(EMPTY, { initialValue: 'pending' }),
    never: toSignal(NEVER, { initialValue: 'pending' })
  }));

  expect(values.empty()).toBe('pending');
  expect(values.never()).toBe('pending');
});
~~~

Hai nguồn có vòng đời hoàn toàn khác nhau, nhưng Signal không tự có trường `isCompleted`. Một kiểu state có `completed` được phát bởi `materialize` có thể diễn đạt khác biệt đó.

### 11.5. Test điều kiện đồng bộ của `requireSync`

~~~ts
import { of, Subject } from 'rxjs';

it('chỉ requireSync khi nguồn phát đồng bộ', () => {
  TestBed.configureTestingModule({});

  const synchronous = TestBed.runInInjectionContext(() =>
    toSignal(of(1, 2, 3), { requireSync: true })
  );
  expect(synchronous()).toBe(3);

  const delayed$ = new Subject<number>();

  expect(() =>
    TestBed.runInInjectionContext(() =>
      toSignal(delayed$, { requireSync: true })
    )
  ).toThrow();
});
~~~

Đây là test hợp đồng API: Subject chưa phát giá trị đồng bộ khi subscribe, nên `requireSync: true` không thể được bảo đảm. Không nên dùng nó để “bắt” HTTP trả ngay; hãy cung cấp `initialValue` hoặc thiết kế nguồn state có emission đồng bộ.

## 12. Marble test: biến terminal event thành giá trị có thể kiểm thử

Hàm `toStreamState` đã tách khỏi Angular nên có thể được kiểm thử bằng RxJS `TestScheduler` mà không khởi tạo fixture, DOM hay HTTP.

### 12.1. Nguồn phát hai giá trị rồi complete

~~~ts
import { TestScheduler } from 'rxjs/testing';

it('phát waiting, active, rồi completed với latest cuối', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a--b--|', {
      a: 10,
      b: 20
    });

    const states$ = toStreamState(source$);

    expectObservable(states$).toBe('w-a--b--(c|)', {
      w: { kind: 'waiting' },
      a: { kind: 'active', latest: 10 },
      b: { kind: 'active', latest: 20 },
      c: {
        kind: 'completed',
        latest: 20,
        hasValue: true
      }
    });
  });
});
~~~

Mốc 0 phát waiting từ `startWith`; mốc 2/5 là next; mốc 8 nguồn complete, `materialize` phát notification `C`, `scan` tạo state completed, rồi Observable đã materialize complete trong **cùng frame**. Ký hiệu `(c|)` biểu diễn completed value và terminal complete cùng thời điểm.

### 12.2. Nguồn lỗi sau một giá trị

~~~ts
it('phát failed và giữ latest khi source error', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('--a--#', {
      a: 42
    }, new Error('network'));

    const states$ = toStreamState(source$);

    expectObservable(states$).toBe('w-a--(e|)', {
      w: { kind: 'waiting' },
      a: { kind: 'active', latest: 42 },
      e: {
        kind: 'failed',
        message: 'network',
        latest: 42,
        hasValue: true
      }
    });
  });
});
~~~

Điều cần xác nhận không chỉ là có error state: **đó không phải một terminal error của `states$`**, mà là một `next` chứa `{kind:'failed'}`. Vì thế `toSignal(states$)` có thể đọc trạng thái lỗi mà không throw.

### 12.3. `EMPTY` hoàn tất ngay

~~~ts
it('đánh dấu completed dù nguồn không phát dữ liệu', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = cold('|');
    const states$ = toStreamState(source$);

    expectObservable(states$).toBe('(wc|)', {
      w: { kind: 'waiting' },
      c: {
        kind: 'completed',
        latest: undefined,
        hasValue: false
      }
    });
  });
});
~~~

Không có `next`, nhưng `materialize` vẫn thấy `complete`. Vì vậy state chuyển sang completed trong cùng frame mà nguồn được đăng ký; khác với `toSignal(EMPTY, {initialValue:'pending'})` vốn chỉ giữ pending.

### 12.4. Nguồn im lặng chưa hoàn tất

~~~ts
it('NEVER chỉ giữ waiting, không tự completed', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('----------'); // Không phát, không complete.
    const states$ = toStreamState(source$);

    expectObservable(states$, '------!').toBe('w', {
      w: { kind: 'waiting' }
    });
    expectSubscriptions(source$.subscriptions).toBe('^-----!');
  });
});
~~~

Source còn sống cho đến lúc test unsubscribe ở mốc 6. Điều đó **không** khiến `toStreamState` phát completed: subscription bị hủy không phải một thông báo complete từ nguồn.

### 12.5. Test số lần thực thi và lỗi với nguồn cold

Nếu một ViewModel được đọc bởi hai `toSignal` độc lập từ cùng một HTTP Observable cold, hai subscriptions có thể gửi hai GET. Nếu cần nhiều consumer, phải quyết định có chia sẻ ở feature owner hay không. Kiểm tra bằng `HttpTestingController.expectOne` hoặc spy đếm số lần gọi tại API boundary, **không chỉ kiểm tra giá trị cuối cùng**.

## 13. Test Angular HTTP: lỗi một query không kết thúc nguồn form

Với `ProductSearchComponent` ở mục 6, ta cần xác nhận HTTP đầu lỗi vẫn cho phép query thứ hai hoạt động và request đang chờ được hủy khi component rời đi.

### 13.1. Dùng `HttpTestingController` để tạo response lỗi rồi thành công

~~~ts
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  fakeAsync,
  TestBed,
  tick
} from '@angular/core/testing';

it('HTTP error thành state, query tiếp theo vẫn gửi request', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const component = fixture.componentInstance;
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  component.queryControl.setValue('loi');
  tick(250);

  const failedRequest = httpMock.expectOne(req =>
    req.url === '/api/products/search' &&
    req.params.get('q') === 'loi'
  );
  failedRequest.flush(
    { message: 'Server unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  expect(component.state().kind).toBe('error');

  component.queryControl.setValue('rxjs');
  tick(250);

  const nextRequest = httpMock.expectOne(req =>
    req.url === '/api/products/search' &&
    req.params.get('q') === 'rxjs'
  );
  nextRequest.flush([
    { id: 'P1', title: 'RxJS', price: 100 }
  ]);

  const finalState = component.state();
  expect(finalState.kind).toBe('success');
  if (finalState.kind === 'success') {
    expect(finalState.products.map(p => p.id)).toEqual(['P1']);
  }

  fixture.destroy();
  httpMock.verify();
}));
~~~

Điểm được chứng minh: lỗi của query `loi` chỉ đóng **inner HTTP đó**; nó không khiến `valueChanges` hoặc Signal trở thành “chết vĩnh viễn”. Sau lỗi, `component.state()` trả một **giá trị error state** thay vì throw, và query mới tiếp tục làm việc.

### 13.2. Destroy component hủy request phía client, không biến thành success

~~~ts
it('hủy HTTP đang chờ khi component bị destroy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [ProductSearchComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(ProductSearchComponent);
  const httpMock = TestBed.inject(HttpTestingController);

  fixture.componentInstance.queryControl.setValue('slow');
  tick(250);

  const pending = httpMock.expectOne(req =>
    req.url === '/api/products/search' &&
    req.params.get('q') === 'slow'
  );

  expect(pending.cancelled).toBeFalse();
  fixture.destroy();
  expect(pending.cancelled).toBeTrue();
  httpMock.verify({ ignoreCancelled: true });
}));
~~~

`toSignal` sở hữu subscription và mặc định dọn nó theo component. `HttpTestingController` cho thấy request test bị **cancel ở client**, chứ không chứng minh server đã hoàn tác bất cứ side effect nào.

### 13.3. Test phân biệt complete với destroy

Một bài test đơn vị có thể dùng một component probe với `Subject` làm nguồn:

~~~ts
import {
  Component
} from '@angular/core';
import {
  finalize,
  Subject
} from 'rxjs';

it('destroy gọi finalize nhưng không tạo completed state', () => {
  const progress$ = new Subject<number>();
  const onFinalize = jasmine.createSpy('finalize');

  @Component({
    standalone: true,
    template: ''
  })
  class Probe {
    readonly state = toSignal(
      toStreamState(progress$.pipe(
        finalize(() => onFinalize())
      )),
      { initialValue: { kind: 'waiting' } as StreamState<number> }
    );
  }

  TestBed.configureTestingModule({
    imports: [Probe]
  });

  const fixture = TestBed.createComponent(Probe);
  progress$.next(60);
  expect(fixture.componentInstance.state()).toEqual({
    kind: 'active',
    latest: 60
  });

  fixture.destroy();
  expect(onFinalize).toHaveBeenCalledTimes(1);
  // Nguồn chưa phát complete, chỉ có unsubscribe.
  expect(fixture.componentInstance.state().kind).toBe('active');
});
~~~

Đoạn test minh họa quy tắc lifecycle: việc dọn subscription sau destroy làm callback `finalize` chạy, **không phát notification complete** qua `materialize`. Ở ứng dụng thực, không tiếp tục dùng state của một component đã bị destroy; phép đọc cuối trong test chỉ để xác nhận giá trị không bị đổi thành completed giả.

### 13.4. Những trường hợp test bổ sung

| Kịch bản | Điều cần kiểm chứng |
| --- | --- |
| HTTP thành công với `[]` | `kind:'success'`, không phải error |
| HTTP 500 rồi query mới | Lần sau vẫn có GET và thành công được cập nhật |
| Query B đến trước response A | Subscription HTTP A bị hủy theo chính sách `switchMap` |
| Source `EMPTY` | `toStreamState` phát `completed/hasValue:false` |
| Source `NEVER` | State chỉ waiting, không giả complete |
| Nguồn phát nhiều giá trị rồi error | Failed giữ last nếu feature đã chọn chính sách giữ |
| Component destroy khi HTTP pending | Client request cancelled; không có terminal success giả |
| Lỗi chưa xử lý đi thẳng vào `toSignal` | Đọc Signal ném lỗi theo API |
| `requireSync` với source không phát đồng bộ | Có lỗi hợp đồng khi tạo Signal |
| Nhiều consumer một HTTP cold | Kiểm tra có nhân đôi GET hay không |

## 14. Phân biệt lỗi của dữ liệu, lỗi nghiệp vụ và lỗi chương trình

Không phải error nào cũng nên trở thành một thông báo cùng nội dung. Cần định nghĩa **phân loại phù hợp với sản phẩm**:

| Loại vấn đề | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Lỗi tải dữ liệu có thể khôi phục | GET timeout, mạng tạm mất | State error, tùy nghiệp vụ có nút thử lại hoặc retry có giới hạn |
| Không có kết quả hợp lệ | GET trả `[]` | State success trống |
| Không có quyền | API trả 403 theo hợp đồng | State forbidden hoặc điều hướng theo policy, không giả `[]` |
| Dữ liệu đã bị xóa | API trả 404 cho item | State not-found riêng nếu feature cần |
| Lỗi server không rõ nguyên nhân | HTTP 500 | Thông báo an toàn cho người dùng, log chi tiết ở kênh chẩn đoán |
| Lỗi lập trình/vi phạm invariant | Một hàm `map` đọc thuộc tính sai kiểu | Không nên luôn nuốt như “không có dữ liệu”; cần test và giám sát |
| Kết quả thao tác ghi chưa xác định | POST timeout sau khi đã gửi | State unknown/verification, tránh retry tạo side effect trùng |
| Kết nối streaming đóng nhưng job vẫn chạy | SSE đóng trước event hoàn tất | State disconnected/reconnecting, đối soát job nếu cần |

### 14.1. Đừng biến mọi lỗi thành mảng rỗng

~~~ts
const unsafe$ = api.load().pipe(
  catchError(() => of([]))
);
~~~

Ở đây người dùng không thể phân biệt hai trường hợp:

1. Server trả thành công danh sách rỗng.
2. Server lỗi và client tự thay bằng danh sách rỗng.

Thay vào đó, cho lỗi một loại state rõ ràng và bảo toàn khả năng khôi phục. Để tránh lộ thông tin nhạy cảm, **không hiển thị nguyên văn error nội bộ** cho người dùng khi nó có thể chứa URL, stack trace, token hoặc chi tiết hạ tầng.

### 14.2. Không nên nuốt mọi lỗi chương trình bằng catchError vô điều kiện

`catchError` bắt error từ upstream, gồm cả lỗi được ném bởi một operator như `map`. Nếu ngay lập tức chuyển **tất cả** thành “Mạng lỗi”, có thể che một bug mapping và khiến người dùng không biết nguyên nhân thực.

Trong code production, nên phân biệt lỗi API mong đợi với lỗi vi phạm invariant cần được ghi nhận/điều tra theo chuẩn của dự án. Có thể dùng error classifier và một state `unexpected-error` hoặc cơ chế report lỗi, nhưng không được để template tự xử lý exception bằng các biểu thức phức tạp.

### 14.3. Một state owner, một định nghĩa terminal

Với feature Angular, hãy xác định:

1. **Owner nguồn:** ai tạo `Observable` HTTP/stream?
2. **Policy event:** query mới có hủy inner cũ không?
3. **Policy error:** error nào được chuyển thành state, error nào cần báo lên tầng cao?
4. **Policy complete:** terminal complete có phải thành công nghiệp vụ, hay chỉ đóng nguồn?
5. **Owner state:** ai lưu `loading/success/error/completed`?
6. **Owner subscription:** `AsyncPipe`, `toSignal`, NgRx Effect hay subscription được dọn thủ công?
7. **Test:** làm sao phân biệt kết thúc bình thường, lỗi và hủy do destroy?

Nếu các câu hỏi này có câu trả lời rõ, template thường chỉ còn một `@switch(view.kind)` đơn giản.

## 15. Anti-pattern thường gặp khi chuyển Observable thành Signal

1. **Giả định `toSignal` tự bắt lỗi:** nguồn error chưa xử lý khiến lỗi được ném khi đọc Signal; template không tự nhận `{kind:'error'}`.
2. **Giả định `complete` làm Signal không đọc được nữa:** nguồn complete bình thường, Signal vẫn giữ giá trị cuối.
3. **Dùng `[]` làm initialValue cho mọi dữ liệu:** làm mờ ranh giới giữa chưa tải và success với mảng rỗng.
4. **Dùng `EMPTY` như “trả về không có dữ liệu”:** `EMPTY` complete mà không có `next`; Signal giữ initialValue, có thể bị kẹt loading.
5. **Gắn `requireSync: true` trực tiếp lên `HttpClient.get`:** HTTP thường không phát giá trị đồng bộ khi subscribe; cần một initial value hoặc state đồng bộ rõ ràng.
6. **Dùng `finalize(() => completed.set(true))` cho success:** `finalize` chạy khi error và unsubscribe, có thể báo thành công giả.
7. **Cho rằng `tap({complete})` tự tạo state completed trong Signal:** `tap` chỉ quan sát notification, không tự phát giá trị mới.
8. **Đặt `catchError(() => of([]))` ngoài `switchMap` của form:** có thể khiến toàn bộ luồng nhập complete sau lỗi đầu, không còn tìm kiếm tiếp.
9. **Đặt `endWith(completed)` sau nhánh `catchError` đã nuốt lỗi:** có thể phát completed cả khi nguồn gốc thất bại.
10. **Lạm dụng `retry` trên POST ghi không idempotent:** tạo side effect trùng nếu server đã xử lý nhưng response bị mất.
11. **Gọi `toSignal` mới mỗi lần getter chạy:** tạo nhiều subscription vào nguồn cold, có thể gửi thêm HTTP.
12. **Dùng `manualCleanup: true` cho luồng vô hạn mà không owner:** để timer/kết nối sống lâu sau component.
13. **Đồng nhất `unsubscribe` với `complete`:** dọn subscription không phải terminal message của nguồn.
14. **Đọc một stream đang chờ như một lệnh đã xong vì source hiện không phát:** không có emission không chứng minh complete.
15. **Cache state lỗi mãi bằng `shareReplay`:** người dùng mở lại thấy lỗi cũ dù mạng đã phục hồi; cần invalidate/refresh.
16. **Hiểu stream connection complete là job server complete:** hai loại vòng đời khác nhau nếu adapter không có hợp đồng.
17. **Phát completed ngay sau mọi HTTP success dù không giữ dữ liệu:** template có thể không còn trường dữ liệu để render; chỉ tạo marker khi thực sự cần.
18. **Test chỉ kiểm tra HTML cuối:** không thấy sự khác nhau giữa complete/error/unsubscribe hoặc request trùng.

## 16. Bài tập thực hành

### 16.1. Bài A — Dự đoán `toSignal` với các nguồn

Giả định tất cả lời gọi `toSignal` nằm trong injection context hợp lệ, không dùng `manualCleanup`. Với từng đoạn, hãy trả lời **giá trị cuối cùng đọc được**, **có throw hay không**, và **đã hoàn tất ở tầng Observable hay chưa**.

**A1:**

~~~ts
const x = toSignal(of(5, 8), {
  initialValue: -1
});
console.log(x());
~~~

**A2:**

~~~ts
const x = toSignal(EMPTY, {
  initialValue: 'loading'
});
console.log(x());
~~~

**A3:**

~~~ts
const x = toSignal(NEVER, {
  initialValue: 'loading'
});
console.log(x());
~~~

**A4:**

~~~ts
const source$ = new Subject<number>();
const x = toSignal(source$, { initialValue: 0 });
source$.next(40);
source$.error(new Error('Mất kết nối'));
console.log(x());
~~~

**A5:** nếu đổi A4 thành `source$.complete()` sau `next(40)` thay vì `error`, câu trả lời thay đổi thế nào?

### 16.2. Bài B — Hai luồng có cùng giá trị hiện hành nhưng khác vòng đời

Một component hiển thị `'loading'` và dùng:

~~~ts
const a = toSignal(EMPTY, { initialValue: 'loading' });
const b = toSignal(NEVER, { initialValue: 'loading' });
~~~

1. Template có thể phân biệt nguồn nào đã hoàn tất chỉ từ `a()` và `b()` không?
2. Hãy sử dụng `toStreamState` để có trạng thái `completed` cho A và `waiting` cho B.
3. Nêu vì sao một state `completed` không nhất thiết có nghĩa một công việc server hoàn thành.

### 16.3. Bài C — Đặt `catchError` theo phạm vi

Cho nguồn query dài hạn:

~~~ts
const result$ = queryChanges$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of([]))
);
const result = toSignal(result$, { initialValue: [] });
~~~

1. Sau khi API cho query đầu tiên lỗi, liệu query thứ hai có tiếp tục tạo request không? Vì sao?
2. Vì sao `[]` không phải fallback tốt nếu UI cần phân biệt lỗi và thành công rỗng?
3. Viết lại với `SearchState` union, `catchError` nằm trong inner và trạng thái `loading` cho mỗi query.
4. Lỗi từ inner sau khi chuyển thành `errorState` có làm `toSignal` throw khi đọc không?

### 16.4. Bài D — Complete marker bị đặt sai vị trí

So sánh:

~~~ts
const first$ = source$.pipe(
  catchError(() => of(-1)),
  endWith(999)
);

const second$ = source$.pipe(
  endWith(999),
  catchError(() => of(-1))
);
~~~

Giả định `source$` báo `error` trước khi phát bất kỳ giá trị nào, và `999` được ứng dụng hiểu là “thành công hoàn tất”.

1. `first$` phát những giá trị nào và vì sao?
2. `second$` phát những giá trị nào và vì sao?
3. Pipeline nào có nguy cơ báo hoàn tất thành công giả?
4. Vì sao dùng một union state `completed/failed` dễ review hơn dùng số sentinel `-1` và `999`?

### 16.5. Bài E — Progress stream với terminal state

Một Observable được giả lập:

~~~ts
const progress$ = new Subject<number>();
const state$ = toStreamState(progress$);
~~~

Giả định một consumer đã subscribe vào `state$`, sau đó lần lượt:

1. `progress$.next(10)`.
2. `progress$.next(75)`.
3. `progress$.complete()`.

Hãy ghi đầy đủ chuỗi state, gồm các field `latest` và `hasValue`. Sau đó giải một **tình huống độc lập**: nguồn chỉ phát `next(10)` rồi `error(new Error('disk full'))`. Chỉ ra state cuối và thông báo lỗi.

### 16.6. Bài F — `finalize` và component destroy

Cho:

~~~ts
const source$ = api.watchProgress('job-1').pipe(
  finalize(() => {
    successToast('Import thành công');
  })
);

const state = toSignal(source$, { initialValue: 0 });
~~~

1. Nếu component bị destroy trước khi import hoàn tất, toast có thể chạy không?
2. Nếu nguồn báo error thì sao?
3. Thay thế bằng mô hình state terminal không nhầm teardown với nghiệp vụ.
4. Nếu adapter chỉ đóng kết nối streaming khi job vẫn đang chạy, có được dựa vào `complete` làm success không?

### 16.7. Bài G — Test Angular/HTTP

Đề xuất bộ kiểm thử cho feature tìm kiếm có:

- Một query báo HTTP 503.
- Query khác báo success với `[]`.
- Một query đang chờ nhưng component bị destroy.
- Một source phát `next(7)` rồi complete.
- Một source phát `next(7)` rồi error.

Với mỗi trường hợp, chọn **TestBed/HttpTestingController**, **TestScheduler**, hoặc **unit test Signal**, và mô tả output/state, số request hay cancellation cần assert.

### 16.8. Bài H — Phân biệt contract của một job

Hai API cung cấp cùng dãy `next(20), next(80)` rồi complete:

- **API A:** hợp đồng ghi rõ complete nghĩa job đã hoàn tất thành công.
- **API B:** complete chỉ nghĩa kết nối SSE được đóng; job có thể vẫn chạy trên server.

Nếu dùng `toStreamState`, hai nguồn có state `completed` như nhau. Hãy giải thích vì sao **cùng một xử lý RxJS** có thể đúng với A nhưng sai với B. Đề xuất dữ liệu/event cần bổ sung cho B để hiển thị trạng thái job đúng.

## 17. Gợi ý đáp án và tự đối chiếu

### 17.1. Đáp án bài A

| Trường hợp | Giá trị / lỗi khi đọc Signal | Vòng đời Observable |
| --- | --- | --- |
| A1: `of(5,8)` | `8` | Đã `complete` đồng bộ |
| A2: `EMPTY` | `'loading'` | Đã `complete` mà không có `next` |
| A3: `NEVER` | `'loading'` | Chưa phát và chưa complete |
| A4: `next(40)` rồi error | Lần đọc `x()` **throw `Error('Mất kết nối')`** | Đã kết thúc bằng error |
| A5: `next(40)` rồi complete | `40` | Đã complete bình thường |

Sự khác biệt giữa A2/A3 cho thấy **giá trị Signal hiện hành không mang đầy đủ vòng đời**. Sự khác biệt A4/A5 cho thấy **error chưa được xử lý không phải một giá trị terminal state**, còn complete không làm mất dữ liệu cuối.

### 17.2. Đáp án bài B

Không thể phân biệt A/B chỉ bằng giá trị `'loading'` của Signal thường. Khi chuyển nguồn bằng:

~~~ts
const a = toSignal(toStreamState(EMPTY), {
  requireSync: true
});
const b = toSignal(toStreamState(NEVER), {
  requireSync: true
});
~~~

thì A là `{kind:'completed', latest:undefined, hasValue:false}`, còn B là `{kind:'waiting'}`. Tuy nhiên, **completed** ở đây nghĩa là **Observable complete**. Muốn gọi là *job server hoàn tất*, hợp đồng của source phải bảo đảm điều đó.

### 17.3. Đáp án bài C

`catchError` bên ngoài `switchMap` thay thế cả chuỗi sau lần lỗi đầu; `of([])` phát rồi complete, nên outer không còn lắng nghe query. `[]` cũng làm mờ ranh giới giữa error và success empty.

Một phương án đúng:

~~~ts
type State =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: Product[] }
  | { kind: 'error'; query: string; message: string };

const state$ = queryChanges$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map((items): State => ({
        kind: 'success',
        query,
        items
      })),
      catchError(() => of<State>({
        kind: 'error',
        query,
        message: 'Tìm kiếm thất bại.'
      })),
      startWith({ kind: 'loading', query } as State)
    )
  )
);

const state = toSignal(state$, {
  initialValue: { kind: 'loading', query: '' } as State
});
~~~

Vì error của HTTP đã thành một giá trị state, `toSignal` không phải nhận terminal error ở nhánh đó. Query kế tiếp vẫn được xử lý vì outer chưa complete. Tính năng thực tế cần định nghĩa thêm state `idle` cho query rỗng và có thể debounce tùy yêu cầu.

### 17.4. Đáp án bài D

- `first$`: `catchError` biến lỗi thành `next(-1)` rồi complete; `endWith` tiếp tục phát `999`. Kết quả theo thứ tự **-1, 999**. Nếu 999 mang nghĩa success, pipeline báo thành công giả.
- `second$`: `endWith` không phát khi nguồn error; `catchError` nhận lỗi và phát **-1**. Không có 999.

Nên dùng state có tên thay vì sentinel:

~~~ts
type Terminal =
  | { kind: 'completed' }
  | { kind: 'failed'; message: string };
~~~

Việc đặt `endWith(completed)` **trước `catchError`** giữ đúng ngữ nghĩa khi lỗi ở source. Với luồng nhiều giá trị cần giữ latest, dùng `materialize` và `scan` như mục 4.

### 17.5. Đáp án bài E

Trường hợp complete:

~~~text
waiting
active(latest=10)
active(latest=75)
completed(latest=75, hasValue=true)
~~~

Trường hợp lỗi **độc lập**:

~~~text
waiting
active(latest=10)
failed(message="disk full", latest=10, hasValue=true)
~~~

Không cộng dồn hai tình huống vào một Subject: sau khi đã complete, không còn phát error tiếp; sau error, nguồn cũng đã terminal.

### 17.6. Đáp án bài F

`finalize` chạy khi complete, error và unsubscribe. Destroy component có thể làm toast thành công xuất hiện dù job còn chạy; error cũng có thể làm toast xuất hiện. Đây là một anti-pattern.

Thay bằng pipeline phát state terminal rõ:

~~~ts
const jobState = toSignal(
  toStreamState(api.watchProgress('job-1')),
  { initialValue: { kind: 'waiting' } as StreamState<number> }
);
~~~

Nếu hợp đồng adapter bảo đảm `complete` nghĩa import thành công, template có thể hiển thị thành công ở nhánh `completed`; nếu nguồn báo error thì hiển thị `failed`. Nếu complete chỉ là đóng kết nối SSE, **không** được gọi là job thành công: cần event domain hoặc API đọc trạng thái job.

### 17.7. Đáp án bài G

| Tình huống | Công cụ | Kỳ vọng cần assert |
| --- | --- | --- |
| Query A trả HTTP 503, rồi query B được gửi | `HttpTestingController` + `fakeAsync` | State A error; B vẫn tạo GET mới |
| GET success trả `[]` | HTTP testing hoặc pure mapper test | State success với danh sách rỗng |
| Component destroy khi GET pending | Angular fixture + `HttpTestingController` | Request cancelled ở client, không success giả |
| `next(7)` rồi complete | Unit test Signal | Signal giữ 7; với state mapper có completed(latest=7) |
| `next(7)` rồi error | Unit test Signal / marble | Signal thô throw khi đọc; mapper phát failed(latest=7) |
| `EMPTY` và `NEVER` | Marble TestScheduler | EMPTY có completed marker; NEVER chỉ waiting |

Với HTTP kiểm tra **request count**, tránh chỉ khẳng định text xuất hiện trong DOM; với marble xác nhận thứ tự và thời điểm terminal; với Angular lifecycle xác nhận cancellation nhưng không tự suy luận server rollback.

### 17.8. Đáp án bài H

Toán tử RxJS chỉ biết một notification `complete`, không biết ngữ nghĩa của nó ở backend.

Với **API A**, source có hợp đồng rằng complete chính là job thành công; `{kind:'completed'}` phản ánh đúng domain.

Với **API B**, complete chỉ nghĩa kết nối SSE đóng. Muốn biết job thành công, cần một **event rõ ràng** (chẳng hạn `{ type:'job-succeeded', jobId }`) hoặc GET tra cứu trạng thái theo `jobId`. Khi kết nối bị đóng nhưng chưa xác minh, nên hiển thị `disconnected/reconnecting/unknown`, không `completed`. Đây là khác biệt giữa **transport lifecycle** và **business lifecycle**.

## 18. Liên hệ NgRx và các luồng HTTP progress

### 18.1. NgRx: error được chuyển thành action, không để selector nhận error HTTP

Trong ứng dụng sử dụng NgRx Store, các Effects thường điều phối I/O và trả về action kết quả; reducers cập nhật state; selectors tạo dữ liệu cho template. Khi cần đọc selector qua Signal:

~~~ts
import { inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { toSignal } from '@angular/core/rxjs-interop';

// Giả định feature đã định nghĩa selectProductsViewModel.
class ProductsVmFacade {
  private readonly store = inject(Store);

  readonly vm = toSignal(
    this.store.select(selectProductsViewModel),
    { initialValue: { kind: 'loading' } as ProductsVm }
  );
}
~~~

Trong kiến trúc này, một request API lỗi nên được **Effect** chuyển thành `loadProductsFailure` theo chính sách, và **reducer** lưu state lỗi. Selector phát `{kind:'error', message}` như một **giá trị bình thường**; `toSignal` chỉ cần đọc giá trị selector. Không nên để Effect chết sau một HTTP error nếu feature phải tiếp tục xử lý action tải tiếp theo.

~~~ts
// Phác thảo Effect; các action và API giả định đã định nghĩa.
readonly loadProducts$ = createEffect(() =>
  this.actions$.pipe(
    ofType(loadProductsRequested),
    switchMap(() =>
      this.api.getProducts().pipe(
        map(products => loadProductsSucceeded({ products })),
        catchError(() => of(loadProductsFailed({
          message: 'Không thể tải sản phẩm.'
        })))
      )
    )
  )
);
~~~

Đoạn Effect thể hiện nguyên tắc **bắt lỗi trong inner** để luồng actions vẫn hoạt động. Việc biến state NgRx thành Signal không thay đổi chính sách concurrency; `switchMap` ở đây phù hợp khi một yêu cầu tải mới làm kết quả trước không còn hợp lệ.

**Completion của Store selector** thường không phải một tín hiệu “feature đã thành công”. Selector được dùng để quan sát state trong thời gian feature còn hoạt động; nếu muốn biểu diễn một workflow hoàn tất, reducer/store cần có state nghiệp vụ rõ ràng như `completed`.

### 18.2. Upload progress đạt 100% chưa chắc server đã commit

Angular `HttpClient` có thể trả luồng `HttpEvent` khi dùng `observe: 'events'` và `reportProgress: true`:

~~~ts
import {
  HttpEvent,
  HttpEventType
} from '@angular/common/http';

type UploadState =
  | { kind: 'uploading'; percent: number }
  | { kind: 'success'; id: string }
  | { kind: 'error'; message: string };

function uploadEventToState(
  event: HttpEvent<{ id: string }>
): UploadState | null {
  if (event.type === HttpEventType.UploadProgress) {
    if (event.total === undefined || event.total === 0) {
      return { kind: 'uploading', percent: 0 };
    }

    return {
      kind: 'uploading',
      percent: Math.round(100 * event.loaded / event.total)
    };
  }

  if (event.type === HttpEventType.Response && event.body) {
    return {
      kind: 'success',
      id: event.body.id
    };
  }

  return null;
}
~~~

Phép mapper thuần trên phân biệt:

- **UploadProgress:** byte đã gửi từ client; có thể đạt 100% **trước khi server xử lý thành công**.
- **HTTP Response có body hợp lệ:** tín hiệu phản hồi nghiệp vụ được ví dụ coi là thành công theo hợp đồng endpoint.
- **Error:** cần xử lý bằng `catchError` ở pipeline, không giả upload thành công khi tiến độ 100%.

Nếu endpoint chỉ xác nhận “đã nhận file, sẽ xử lý sau”, response cũng chưa phải hoàn tất toàn bộ job. Trong trường hợp đó, lấy `jobId` từ response rồi theo dõi state job qua API phù hợp; không dùng `complete` của HTTP upload làm bằng chứng xử lý hậu kỳ đã hoàn thành.

## 19. Checklist trước khi chuyển Observable thành Signal

| Câu hỏi review | Cách kiểm tra |
| --- | --- |
| Nguồn có phát đồng bộ khi subscribe không? | Chỉ dùng `requireSync: true` nếu có bảo đảm; nếu không, dùng `initialValue` |
| Trạng thái ban đầu có ý nghĩa nghiệp vụ không? | Không mặc định `[]` hoặc 0 là success khi chưa tải |
| Observable có thể error không? | Xác định lỗi được để throw hay chuyển thành giá trị state trước `toSignal` |
| Template cần hiển thị lỗi không? | Có union state `error`; không kỳ vọng template tự catch lỗi đọc Signal |
| `catchError` đã đặt đúng phạm vi chưa? | Nếu nguồn ngoài phải sống, xử lý lỗi bên trong inner `switchMap` |
| Có retry không? | Đúng nguồn và hợp đồng; không tự retry POST ghi không idempotent |
| Nguồn hoàn tất thì Signal làm gì? | Biết nó giữ giá trị cuối, không tự phát completed |
| Complete có ý nghĩa nghiệp vụ không? | Nếu cần, phát marker bằng `endWith` hoặc `materialize` theo hợp đồng |
| Có nguồn `EMPTY` không? | Phân biệt hoàn tất không dữ liệu với đang chờ |
| Có nguồn `NEVER` hoặc streaming vô hạn không? | Xác định timeout, reconnect và owner cleanup |
| Marker `completed` có phát sau lỗi không? | Kiểm tra thứ tự `catchError/endWith` hoặc dùng `materialize` |
| Có dùng `finalize` để báo success không? | Không: finalize còn chạy khi error/unsubscribe |
| HTTP/connection complete có chắc là job done? | Kiểm tra hợp đồng backend, đừng trộn lifecycle transport và nghiệp vụ |
| `toSignal` được gọi bao nhiêu lần? | Gọi một lần trong owner, tránh tạo subscription vào nguồn cold lặp |
| Có dùng `manualCleanup: true` không? | Chỉ khi chủ động quản lý nguồn hữu hạn/lifecycle |
| State error sau cache có thể cũ không? | Có refresh/invalidation theo route/user/tenant và nghiệp vụ |
| Có test cancellation khi destroy không? | `HttpTestingController.cancelled` hoặc marble unsubscribe |
| Có test complete/error/EMPTY/NEVER không? | Kiểm tra giá trị Signal và terminal-state mapper riêng |
| Test có nhầm client unsubscribe với rollback server không? | Chỉ khẳng định hành vi quan sát phía client |
| NgRx có state lỗi rõ ràng không? | Effect phát failure action, selector trả state, không để lỗi HTTP làm ngừng effect |

**Kết luận:** `toSignal()` kết nối hai cơ chế phản ứng **khác ngữ nghĩa**: Observable có thông báo `next/error/complete`, còn Signal chủ yếu lưu và cung cấp **giá trị hiện hành**. Theo mặc định, `next` cập nhật Signal, `error` chưa xử lý làm lần đọc Signal ném lỗi, còn `complete` giữ nguyên giá trị cuối. Khi lỗi hoặc hoàn tất là điều người dùng phải thấy, hãy **mô hình hóa chúng thành giá trị state có kiểu trước khi chuyển đổi**, dùng `catchError`, `endWith` hoặc `materialize` tại vị trí đúng. Đồng thời phân biệt **kết thúc nguồn, hủy subscription và hoàn tất nghiệp vụ** để Angular, RxJS, Signals và NgRx có thể phối hợp mà không tạo trạng thái sai hoặc side effect ngoài dự tính.







