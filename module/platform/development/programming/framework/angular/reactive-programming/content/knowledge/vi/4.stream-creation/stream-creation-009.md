# Tránh giữ Promise chờ vô hạn khi nguồn không phát hoặc không complete

Một màn hình Angular chờ đăng nhập hoàn tất, một lệnh lưu dữ liệu chờ kết quả HTTP, hoặc một tiến trình xuất báo cáo phát tiến độ qua WebSocket: cả ba có thể được biểu diễn bằng Observable. Khi cần một kết quả duy nhất ở ranh giới với `async/await`, lập trình viên thường dùng `firstValueFrom` hoặc `lastValueFrom` để chuyển Observable thành Promise. Nếu chọn sai điều kiện kết thúc, Promise có thể ở trạng thái **pending vô thời hạn**, khiến hàm `async` không đi tiếp, spinner không tắt và tài nguyên liên quan tiếp tục được giữ.

Bài học thuộc chương **Nguồn và tạo luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**; phối hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là xác định chính xác một Promise đang chờ **giá trị đầu tiên** hay **thông báo hoàn tất**, đặt giới hạn chờ hữu hạn và đảm bảo đường hủy có thể dọn subscription.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt điều kiện giải quyết Promise của `firstValueFrom` và `lastValueFrom`, bao gồm `next`, `complete`, `error` và `unsubscribe`.
2. Chỉ ra vì sao Observable không phát dữ liệu, Observable phát liên tục nhưng không hoàn tất, và một chuỗi có `filter` có thể khiến Promise bị treo.
3. Phân biệt `EMPTY`, `NEVER`, nguồn hữu hạn và nguồn dài hạn bằng ví dụ cụ thể.
4. Đặt giới hạn cho **thời gian tới giá trị hợp lệ đầu tiên**, **khoảng trống giữa các giá trị** hoặc **toàn bộ thời gian tới kết thúc**, tùy yêu cầu nghiệp vụ.
5. Dùng `timeout`, `take`, `takeUntil`, `takeWhile`, điều kiện kết thúc nghiệp vụ và teardown để khép kín luồng.
6. Áp dụng vào `HttpClient`, `FormControl.valueChanges`, Angular Signals, NgRx selector và sự kiện WebSocket; kiểm thử cả trường hợp không bao giờ có thông báo kết thúc.

## 2. Promise chờ điều gì từ Observable?

Observable có ba loại thông báo: `next(value)` truyền dữ liệu; `error(reason)` kết thúc do lỗi; `complete()` kết thúc bình thường. Lệnh `unsubscribe()` là hành động hủy subscription từ phía consumer, không phải một thông báo `complete`.

Hai hàm chuyển đổi RxJS đặt tiêu chí khác nhau:

| Hàm | Khi nào Promise resolve? | Khi nào Promise reject? | Khi nào có thể pending mãi? |
| --- | --- | --- | --- |
| `firstValueFrom(source$)` | Khi nhận **`next` đầu tiên**; tự unsubscribe sau đó | Khi nhận `error`; hoặc `complete` mà chưa có `next` → `EmptyError` | Source không phát `next`, `error` hay `complete` |
| `lastValueFrom(source$)` | Khi nhận `complete`; trả về giá trị `next` **cuối cùng** trước đó | Khi nhận `error`; hoặc `complete` mà chưa có `next` → `EmptyError` | Source không `complete` và cũng không `error`, ngay cả khi đã phát nhiều `next` |

Ví dụ:

```ts
import { EMPTY, NEVER, of, firstValueFrom, lastValueFrom } from 'rxjs';

const first = await firstValueFrom(of(10, 20, 30)); // 10
const last = await lastValueFrom(of(10, 20, 30));   // 30

// Cả hai lệnh sau reject với EmptyError:
await firstValueFrom(EMPTY);
await lastValueFrom(EMPTY);

// Cả hai lệnh sau sẽ không tự resolve/reject:
// await firstValueFrom(NEVER);
// await lastValueFrom(NEVER);
```

`EMPTY` **complete ngay**, không phát giá trị; `NEVER` **không phát bất cứ thông báo nào**. Hai nguồn đều không có dữ liệu nhưng dẫn đến hành vi Promise hoàn toàn khác nhau.

### 2.1. Timeline của hai kiểu chờ

Quy ước `a` và `b` là `next`; `|` là `complete`; `#` là `error`; dấu `-` biểu thị thời gian:

```text
Nguồn hữu hạn:
source$                --a--b--|
firstValueFrom         --resolve(a)           (hủy theo dõi ở a)
lastValueFrom          --------resolve(b)     (đợi dấu |)

Nguồn dài hạn:
source$                --a--b--c--d--e--...
firstValueFrom         --resolve(a)
lastValueFrom          ----------------...    (pending vì không có |)

Nguồn không phát:
source$                ----------------...
firstValueFrom         ----------------...    (pending)
lastValueFrom          ----------------...    (pending)

Nguồn kết thúc rỗng:
source$                ----|
firstValueFrom         ----reject(EmptyError)
lastValueFrom          ----reject(EmptyError)
```

Bài học quan trọng: **có giá trị không đồng nghĩa đã hoàn tất**. `lastValueFrom` không thể suy ra "giá trị cuối" nếu nguồn không phát tín hiệu kết thúc. Ngược lại, `firstValueFrom` không cần đợi `complete`, nhưng vẫn cần một trong ba thông báo `next/error/complete` để Promise rời trạng thái pending.

### 2.2. Vì sao Promise pending có thể trở thành vấn đề vận hành?

`await` tạm dừng phần còn lại của hàm `async`. Nếu Promise không settle, câu lệnh trong `finally` cũng **chưa chạy**, vì `try` chưa kết thúc. Stack cục bộ, closure, subscription và những tài nguyên chúng giữ có thể tồn tại lâu hơn mong muốn. Tùy cách nguồn được tạo và được tham chiếu, nguy cơ gồm tăng bộ nhớ, listener không được dọn, spinner kéo dài, nút bấm bị khóa hoặc luồng xử lý nghiệp vụ không thể chuyển trạng thái.

```ts
async function waitForever(source$: Observable<string>) {
  showLoading();

  try {
    const value = await firstValueFrom(source$);
    showResult(value);
  } finally {
    // Không chạy khi await vẫn pending.
    hideLoading();
  }
}
```

`try/finally` vẫn cần thiết để dọn trạng thái **sau khi Promise settle**, nhưng nó không phải cơ chế đặt giới hạn thời gian. Phải xử lý ngay ở Observable trước bước chuyển sang Promise.

## 3. Xác định đúng loại nguồn trước khi chuyển thành Promise

Không thể chọn hàm chuyển đổi chỉ dựa vào kiểu `Observable<T>`. Cần biết hợp đồng vòng đời của **nguồn thực tế**, bao gồm các toán tử nằm giữa nguồn và lời gọi `firstValueFrom`/`lastValueFrom`.

| Nguồn thường gặp | Có phát không? | Có tự complete không? | Cách sử dụng một lần phù hợp |
| --- | --- | --- | --- |
| `of(1, 2, 3)` | Có, đồng bộ | Có | `firstValueFrom` lấy 1; `lastValueFrom` lấy 3 |
| `EMPTY` | Không | Có ngay | Xử lý `EmptyError` hoặc `defaultValue` có chủ đích |
| `NEVER` | Không | Không | Không chuyển trực tiếp; cần timeout/hủy |
| `interval(1000)` | Có sau 1 giây rồi lặp | Không | `firstValueFrom` lấy tick đầu; `lastValueFrom` cần ràng buộc hoàn tất |
| `Subject` chưa nhận sự kiện | Có thể không | Chỉ khi được gọi `complete/error` | `firstValueFrom` kèm giới hạn chờ sự kiện |
| `FormControl.valueChanges` | Khi control phát thay đổi | Không đảm bảo tự kết thúc | Chờ lần thay đổi có điều kiện; hoặc tiếp tục dùng Observable |
| `store.select(selector)` của NgRx | Thường có trạng thái hiện tại rồi cập nhật | Là luồng trạng thái dài hạn | Lấy trạng thái hợp lệ đầu tiên; không đợi complete |
| `HttpClient.get<T>()` thông thường | Thường phát response hoặc error | Thường complete sau response | `firstValueFrom` phù hợp cho nhu cầu một response, kèm giới hạn chờ |
| WebSocket/progress event | Có thể không phát, hoặc phát liên tục | Phụ thuộc giao thức ứng dụng | Lọc sự kiện đích và chờ có giới hạn |

Ví dụ một lời gọi nghe tưởng hợp lý nhưng treo:

```ts
import { interval, lastValueFrom } from 'rxjs';

// interval không tự complete:
// const lastTick = await lastValueFrom(interval(1000));
```

Lựa chọn thay thế dựa trên ý nghĩa:

- Chỉ cần tick đầu tiên: `firstValueFrom(interval(1000))`, có thể thêm `timeout`.
- Cần đúng ba tick: `lastValueFrom(interval(1000).pipe(take(3)))`, hoặc `firstValueFrom` sau phép biến đổi để lấy phần tử phù hợp.
- Cần kết quả khi một tác vụ **thực sự kết thúc**: mô hình hóa sự kiện hoàn tất nghiệp vụ và đặt một deadline cho sự kiện đó.
- Cần hiển thị tất cả tick khi component còn sống: **giữ Observable/Signal và quản lý subscription**, không ép luồng dài hạn thành một Promise.

## 4. Trường hợp 1: nguồn không phát giá trị hợp lệ

Hãy xét màn hình chờ người dùng đã đăng nhập. NgRx selector có thể phát `null` lúc khởi tạo; ta lọc bỏ `null` để chỉ chấp nhận user:

```ts
const user = await firstValueFrom(
  user$.pipe(
    filter((value): value is User => value !== null)
  )
);
```

Nếu người dùng không đăng nhập, `filter` chặn mọi phát xạ. Mặc dù `user$` vẫn phát `null`, Observable **sau `filter`** không có `next`. `firstValueFrom` tiếp tục pending. Đây là một phụ thuộc ngầm vào điều kiện nghiệp vụ: Promise không chờ **bất kỳ giá trị nào**, mà chờ **giá trị vượt qua bộ lọc**.

### 4.1. `take(1)` không cứu được một nguồn im lặng

`take(1)` hoàn tất sau khi nhận đủ một giá trị. Nếu đầu vào không có giá trị, nó không có lý do tự complete:

```ts
import { NEVER, take, firstValueFrom } from 'rxjs';

// Vẫn pending:
// await firstValueFrom(NEVER.pipe(take(1)));
```

Tương tự, nếu chỉ có `null` và bộ lọc đứng trước `take(1)`:

```ts
// Vẫn pending nếu chỉ phát null và không complete:
await firstValueFrom(
  user$.pipe(
    filter((user): user is User => user !== null),
    take(1)
  )
);
```

`firstValueFrom` vốn đã unsubscribe ngay sau `next` đầu tiên. `take(1)` có thể làm ý định trong pipeline dễ đọc hơn nhưng không phải điều kiện chờ hữu hạn.

### 4.2. Đặt timeout **sau** bộ lọc điều kiện hợp lệ

```ts
import {
  filter,
  firstValueFrom,
  Observable,
  timeout,
  TimeoutError
} from 'rxjs';

interface User {
  id: string;
}

async function waitForUser(user$: Observable<User | null>): Promise<User> {
  try {
    return await firstValueFrom(
      user$.pipe(
        filter((user): user is User => user !== null),
        timeout({ first: 5_000 })
      )
    );
  } catch (error) {
    if (error instanceof TimeoutError) {
      throw new Error('Không có user hợp lệ trong 5 giây');
    }
    throw error;
  }
}
```

`timeout({ first: 5_000 })` đặt hạn **5 giây tính từ lúc đăng ký tới `next` đầu tiên đi qua toán tử**. Nếu nguồn không phát, hoặc chỉ phát `null` và bị lọc, downstream nhận `TimeoutError`. `firstValueFrom` reject; subscription được dọn theo đường lỗi. Khi user hợp lệ đến kịp, `firstValueFrom` resolve và tự unsubscribe.

Vị trí toán tử rất quan trọng:

```ts
// KHÔNG ĐỦ nếu nguồn vẫn đều đặn phát null:
user$.pipe(
  timeout({ first: 5_000 }),
  filter((user): user is User => user !== null)
);
```

Ở đoạn này, giá trị `null` ban đầu đã vượt qua `timeout` rồi mới bị `filter` chặn. Timeout cho **giá trị đầu tiên của source** đã được thỏa mãn, trong khi Promise vẫn chờ user hợp lệ. Muốn giới hạn thời gian chờ **giá trị hợp lệ**, đặt `timeout` ở sau `filter`.

### 4.3. Nguồn complete rỗng khác với nguồn im lặng vô hạn

`firstValueFrom(EMPTY)` reject ngay bằng `EmptyError`. RxJS cho phép cấu hình `defaultValue` nếu nghiệp vụ có giá trị mặc định hợp lý:

```ts
import { EMPTY, firstValueFrom } from 'rxjs';

const item = await firstValueFrom(EMPTY, {
  defaultValue: null
}); // null
```

**`defaultValue` chỉ áp dụng nếu nguồn complete mà chưa phát `next`.** Nó không tác động tới `NEVER` hoặc một luồng không bao giờ complete. Dùng `defaultValue: null` phù hợp khi "không có dữ liệu" là kết quả hợp lệ; không nên dùng để che sự cố kết nối hoặc khi sự kiện bắt buộc chưa đến.

## 5. Trường hợp 2: nguồn có phát nhưng không bao giờ complete

Khi dùng `lastValueFrom`, nhận được nhiều `next` chưa đủ. Promise vẫn đợi `complete`:

```ts
import { interval, lastValueFrom } from 'rxjs';

// Mỗi giây đều có dữ liệu nhưng Promise không kết thúc:
// await lastValueFrom(interval(1000));
```

Tình huống này thường xảy ra khi gọi `lastValueFrom` trên:

- `FormControl.valueChanges` để lấy “giá trị nhập cuối cùng” nhưng không định nghĩa lúc ngừng nhập.
- `store.select(...)` vì nghĩ rằng state sẽ dừng đổi khi tải xong.
- WebSocket phát tiến độ không ngừng, hoặc server không gửi dấu mốc hoàn tất.
- Chuỗi `merge` hoặc `combineLatest` có một nguồn dài hạn khiến toàn bộ đầu ra không hoàn tất.
- Observable đã được bọc trong `retry`/`repeat` không giới hạn khiến điều kiện hoàn tất bị thay đổi.

### 5.1. Tạo điều kiện hoàn tất tường minh khi biết số lượng

Nếu cần ba sự kiện đầu tiên, `take(3)` biến nguồn dài hạn thành luồng hữu hạn:

```ts
import { interval, lastValueFrom, take } from 'rxjs';

const lastOfThree = await lastValueFrom(
  interval(1000).pipe(take(3))
);
// 2, sau lần phát thứ ba.
```

Ở đây chính `take(3)` tạo thông báo `complete` cho đầu ra và unsubscribe khỏi `interval`. Nhưng nếu chưa có đủ ba giá trị và nguồn im lặng, `take(3)` vẫn có thể đợi vô hạn. Khi cần thời hạn cho từng lần phát, bổ sung `timeout` phù hợp:

```ts
import { interval, lastValueFrom, take, timeout } from 'rxjs';

const value = await lastValueFrom(
  interval(1000).pipe(
    take(3),
    timeout({ first: 2_000, each: 2_000 })
  )
);
```

`first` giới hạn chờ giá trị đầu tiên; `each` giới hạn chờ giữa các giá trị tiếp theo. Nhờ `take(3)`, luồng hoàn tất khi nhận đủ ba tick. Nếu không có `take(3)`, một nguồn phát đều mỗi giây **sẽ không timeout** khi `each: 2_000`, nên `lastValueFrom` vẫn pending.

### 5.2. Chờ sự kiện kết thúc nghiệp vụ thay vì chờ WebSocket đóng

Giả sử hệ thống xuất báo cáo gửi các sự kiện:

```ts
type ExportEvent =
  | { kind: 'progress'; percent: number }
  | { kind: 'done'; downloadUrl: string }
  | { kind: 'failed'; reason: string };
```

WebSocket có thể tiếp tục mở sau khi báo cáo xong. Vì vậy đừng dùng `lastValueFrom(websocket$)` để suy ra hoàn tất. Nếu chỉ quan tâm sự kiện `done` đầu tiên:

```ts
import { filter, firstValueFrom, timeout } from 'rxjs';

const finished = await firstValueFrom(
  events$.pipe(
    filter(
      (event): event is Extract<ExportEvent, { kind: 'done' }> =>
        event.kind === 'done'
    ),
    timeout({ first: 30_000 })
  )
);

console.log(finished.downloadUrl);
```

Trong kịch bản thật, nên xử lý cả sự kiện `failed` ngay để không chờ tới timeout. Có thể chờ **sự kiện terminal đầu tiên** rồi phân nhánh:

```ts
type TerminalEvent = Extract<
  ExportEvent,
  { kind: 'done' | 'failed' }
>;

const terminal = await firstValueFrom(
  events$.pipe(
    filter(
      (event): event is TerminalEvent =>
        event.kind === 'done' || event.kind === 'failed'
    ),
    timeout({ first: 30_000 })
  )
);

if (terminal.kind === 'failed') {
  throw new Error(terminal.reason);
}
console.log(terminal.downloadUrl);
```

Cách này không phụ thuộc vào việc socket có bao giờ đóng. Thời hạn tính trên **sự kiện terminal hợp lệ**, vì `timeout` đứng sau `filter`. Những sự kiện `progress` tới liên tục cũng không vô hiệu hóa timeout.

### 5.3. Nếu thật sự cần `lastValueFrom`, giới hạn toàn bộ thời gian chờ hoàn tất

Đôi khi một giao thức đảm bảo sẽ gọi `complete` ở cuối và ta cần giá trị cuối; tuy nhiên lỗi giao thức có thể khiến nguồn kéo dài mãi. Khi ấy cần **deadline tổng**, không chỉ timeout khi không có dữ liệu.

Ví dụ sau tạo một notifier **phát lỗi** ở hạn 10 giây. `takeUntil` chuyển lỗi từ notifier xuống đầu ra, buộc `lastValueFrom` reject nếu luồng chưa complete:

```ts
import {
  lastValueFrom,
  mergeMap,
  Observable,
  takeUntil,
  throwError,
  timer
} from 'rxjs';

function withDeadline<T>(
  source$: Observable<T>,
  milliseconds: number
): Observable<T> {
  const deadline$ = timer(milliseconds).pipe(
    mergeMap(() =>
      throwError(() => new Error('JOB_DEADLINE_EXCEEDED'))
    )
  );

  return source$.pipe(takeUntil(deadline$));
}

const finalValue = await lastValueFrom(
  withDeadline(jobUpdates$, 10_000)
);
```

Hành vi:

- Nếu `jobUpdates$` complete trước hạn và đã phát giá trị, Promise resolve giá trị cuối.
- Nếu `jobUpdates$` complete rỗng, Promise reject `EmptyError`; có thể cấu hình `defaultValue` nếu hợp lệ.
- Nếu source báo `error` trước hạn, Promise reject lỗi đó.
- Nếu source vẫn hoạt động khi hết hạn, notifier phát `error`, subscription được đóng và Promise reject `JOB_DEADLINE_EXCEEDED`, **kể cả khi source liên tục phát giá trị**.

Đây là một cách biểu đạt deadline bằng RxJS. Trong mã sản xuất, có thể dùng một toán tử tiện ích đã được đội ngũ kiểm thử chung, hoặc giao thức có timeout trực tiếp. Điều cần giữ là deadline phải **chấm dứt bằng lỗi rõ ràng khi vượt hạn** và đảm bảo teardown.

**Không nên thay bằng `takeUntil(timer(10_000))` một cách vô thức.** Notifier đó phát `next` làm đầu ra **complete bình thường**. Với `lastValueFrom`, Promise có thể resolve bằng giá trị cuối cùng trước hạn, khiến ứng dụng tưởng tác vụ đã hoàn tất thành công, dù thực tế bị dừng do quá hạn.

## 6. Các bộ kết hợp cũng có thể giữ Promise chờ

Vấn đề không chỉ nằm ở một Observable duy nhất. Một bộ kết hợp nhiều nguồn có thể vô tình chờ điều kiện không bao giờ xảy ra.

### 6.1. `combineLatest` chờ mỗi nguồn phát ít nhất một lần

```ts
import { combineLatest, NEVER, of, firstValueFrom } from 'rxjs';

// Không có next và không complete:
// await firstValueFrom(combineLatest([of('ready'), NEVER]));
```

`combineLatest` chỉ phát bộ giá trị đầu tiên sau khi **tất cả** nguồn đã phát ít nhất một giá trị. Nếu một nguồn không bao giờ phát, đầu ra không phát. Có thể bổ sung giá trị khởi tạo có ý nghĩa bằng `startWith`, hoặc đặt `timeout` sau bộ kết hợp. Tuy nhiên, không tự thêm giá trị mặc định chỉ để "phá treo" khi dữ liệu thực tế bắt buộc.

### 6.2. `forkJoin` cần mỗi nguồn complete và có giá trị cuối

```ts
import { forkJoin, interval, of, lastValueFrom } from 'rxjs';

// interval vẫn chạy liên tục:
// await lastValueFrom(
//   forkJoin([of('configuration'), interval(1000)])
// );
```

`forkJoin` phù hợp kết hợp các request hữu hạn (ví dụ nhiều `HttpClient.get`), vì nó đợi **tất cả** nguồn hoàn tất rồi phát giá trị cuối mỗi nguồn. Chỉ một nguồn không hoàn tất cũng có thể khiến cả tổ hợp chờ. Nếu một nguồn complete mà không phát giá trị, `forkJoin` có thể complete mà không phát bộ kết quả; khi đó `lastValueFrom` reject `EmptyError`.

Nếu thực sự cần một giá trị từ luồng dài hạn, hãy biến thành luồng hữu hạn ở ranh giới phù hợp:

```ts
const combined = await firstValueFrom(
  forkJoin({
    config: configHttp$,
    firstTick: tick$.pipe(
      take(1),
      timeout({ first: 3_000 })
    )
  })
);
```

`forkJoin` đã phát một kết quả duy nhất rồi complete, nên `firstValueFrom` lấy kết quả đó. Tuy nhiên, `configHttp$` cũng cần chính sách timeout nếu có nguy cơ không bao giờ phản hồi; thời hạn cho riêng `tick$` không bảo vệ toàn bộ tổ hợp.

### 6.3. `Promise.all` và `Promise.race` không tự xử lý subscription bị treo

`Promise.all` chỉ hoàn tất khi mọi Promise con settle thành công; một Promise pending vô hạn có thể khiến toàn bộ tổ hợp pending. `Promise.race` với một Promise làm đồng hồ có thể giúp **bên chờ** kết thúc, nhưng **không tự unsubscribe** khỏi Observable được `firstValueFrom`/`lastValueFrom` tạo ra ở nhánh thua.

```ts
// PHẢN VÍ DỤ: race không tự hủy subscription của firstValueFrom.
const result = await Promise.race([
  firstValueFrom(events$),
  new Promise((_, reject) =>
    setTimeout(() => reject(new Error('timeout')), 5_000)
  )
]);
```

Nếu timeout thắng, subscription ẩn bên trong `firstValueFrom(events$)` có thể vẫn sống tới khi có sự kiện hoặc source tự đóng. Ưu tiên đặt `timeout` **bên trong Observable trước khi chuyển sang Promise**:

```ts
const result = await firstValueFrom(
  events$.pipe(timeout({ first: 5_000 }))
);
```

Theo đó, khi timeout xảy ra, RxJS phát lỗi qua pipeline, đóng subscription và chạy teardown theo cơ chế nguồn cung cấp.

## 7. Angular: ví dụ HTTP có thời hạn và trạng thái rõ ràng

Với `HttpClient.get` thông thường, mỗi subscription thường nhận một response rồi source complete. `firstValueFrom` phù hợp nếu một hàm `async` thực sự cần một giá trị để tiếp tục xử lý. Dù vậy, mạng có thể chậm, interceptor có thể giữ luồng, hoặc yêu cầu đã mất ý nghĩa khi người dùng đổi trang.

Ví dụ sau dùng service có `HttpClient`, `timeout` và phân loại lỗi:

```ts
import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  EmptyError,
  firstValueFrom,
  timeout,
  TimeoutError
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  async loadProducts(query: string): Promise<Product[]> {
    try {
      return await firstValueFrom(
        this.http.get<Product[]>('/api/products', {
          params: { q: query }
        }).pipe(
          timeout({ first: 5_000 })
        )
      );
    } catch (error) {
      if (error instanceof TimeoutError) {
        throw new Error('Tải sản phẩm quá thời hạn 5 giây');
      }
      if (error instanceof EmptyError) {
        throw new Error('API hoàn tất nhưng không trả dữ liệu');
      }
      throw error;
    }
  }
}
```

Ở đây timeout yêu cầu HTTP **phát giá trị đầu tiên trong 5 giây**. Nếu không, RxJS unsubscribe khỏi HTTP request ở phía client và `firstValueFrom` reject. Điều đó không có nghĩa server chắc chắn đã dừng xử lý. Đối với request có sự kiện progress qua `observe: 'events'`, hãy lọc đúng `HttpResponse` cần nhận rồi đặt `timeout` **sau `filter`**; sự kiện progress không được tính như response cuối cùng.

Dù timeout có thể chặn chờ vô hạn, trong UI Angular phản ứng theo nhiều lần nhập, `switchMap` thường là lựa chọn tự nhiên để **hủy request cũ khi có query mới**, giữ dòng dữ liệu dạng Observable thay vì tạo Promise riêng cho từng ký tự.

### 7.1. Đừng dùng `lastValueFrom` trên NgRx selector dài hạn

Một lỗi dễ gặp:

```ts
// PHẢN VÍ DỤ: selector vẫn tiếp tục phát state và thường không complete.
// const user = await lastValueFrom(store.select(selectCurrentUser));
```

Nếu chỉ cần user hợp lệ **đầu tiên**:

```ts
const user = await firstValueFrom(
  store.select(selectCurrentUser).pipe(
    filter((user): user is User => user !== null),
    timeout({ first: 5_000 })
  )
);
```

Giả định `selectCurrentUser` đã được khai báo với kết quả `User | null` và `User` là kiểu dữ liệu ứng dụng. Nếu cần giữ UI tự cập nhật khi user thay đổi, tiếp tục dùng selector/Observable hoặc chuyển bằng `toSignal` theo vòng đời Angular; không biến luồng trạng thái đang hoạt động thành một Promise “giá trị cuối”.

### 7.2. Ví dụ component: đợi một điều kiện rồi cập nhật Signal

Trong component, một hành động chỉ hợp lệ khi route chứa mã đơn hàng. Ta chờ mã hợp lệ đầu tiên nhưng phải dừng khi component bị hủy và báo lỗi nếu quá hạn. Ví dụ tập trung vào vòng đời; template được rút gọn:

```ts
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  EmptyError,
  filter,
  firstValueFrom,
  map,
  timeout,
  TimeoutError
} from 'rxjs';

type ViewState =
  | { kind: 'idle' }
  | { kind: 'waiting' }
  | { kind: 'ready'; orderId: string }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-order-detail',
  standalone: true,
  template: ''
})
export class OrderDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  readonly state = signal<ViewState>({ kind: 'idle' });

  async waitForOrderId(): Promise<void> {
    this.state.set({ kind: 'waiting' });

    try {
      const id = await firstValueFrom(
        this.route.paramMap.pipe(
          map(params => params.get('orderId')),
          filter((id): id is string => id !== null && id.length > 0),
          timeout({ first: 5_000 }),
          takeUntilDestroyed(this.destroyRef)
        )
      );

      if (!this.destroyRef.destroyed) {
        this.state.set({ kind: 'ready', orderId: id });
      }
    } catch (error) {
      // Destroy đã hủy subscription: đừng ghi trạng thái lên UI cũ.
      if (this.destroyRef.destroyed) return;

      const message =
        error instanceof TimeoutError
          ? 'Không có mã đơn hàng trong thời hạn chờ'
          : error instanceof EmptyError
            ? 'Luồng kết thúc trước khi có mã đơn hàng'
            : 'Không thể đọc mã đơn hàng';

      this.state.set({ kind: 'error', message });
    }
  }
}
```

Cần đọc vòng đời chính xác:

- `paramMap` có thể phát nhưng không chứa mã hợp lệ; `filter` chặn những giá trị đó.
- `timeout` đứng sau `filter`, vì điều cần chờ là **mã hợp lệ**.
- `firstValueFrom` unsubscribe ngay sau mã hợp lệ đầu tiên.
- `takeUntilDestroyed` khiến đầu ra **complete** khi component bị hủy. Nếu chưa có `next` hợp lệ, `firstValueFrom` reject với `EmptyError`; đây là hủy do vòng đời, không phải lỗi dữ liệu. Kiểm tra `destroyRef.destroyed` để tránh hiển thị thông báo lỗi cho component đã mất.
- Khi thời hạn chờ tới trước, `TimeoutError` làm Promise reject; subscription được dọn. Trong chương trình thực, hành động gọi `waitForOrderId` phải được điều phối để không tạo nhiều lượt chờ song song không cần thiết.

**Giới hạn của `takeUntilDestroyed`:** nó chỉ có tác dụng khi vòng đời gắn với `DestroyRef` kết thúc. Nếu component tồn tại lâu mà người dùng không tạo giá trị hợp lệ, ta vẫn cần timeout hoặc hành động hủy riêng. Khi dùng service được cung cấp ở root, `DestroyRef` của service không đồng nhất với vòng đời component; muốn ràng buộc theo component thì truyền `DestroyRef` hoặc ngữ cảnh hủy phù hợp.

## 8. Hủy chờ khi nguồn không còn cần thiết

Một lời gọi chờ có thể mất ý nghĩa trước deadline: người dùng đóng dialog, chuyển route hoặc bắt đầu truy vấn mới. Điều đúng đắn là **đóng subscription**, không chỉ bỏ qua phần kết quả trên UI.

### 8.1. Hủy bằng notifier

`takeUntil(cancel$)` khiến Observable đầu ra complete khi `cancel$` phát **`next`**. Nếu chưa có giá trị phù hợp, `firstValueFrom` reject `EmptyError`; caller cần biết khác biệt giữa “nguồn tự kết thúc rỗng” và “user hủy”.

```ts
import {
  firstValueFrom,
  Observable,
  Subject,
  takeUntil,
  timeout
} from 'rxjs';

async function waitForEvent(
  events$: Observable<string>,
  cancelled$: Observable<void>
): Promise<string> {
  return firstValueFrom(
    events$.pipe(
      takeUntil(cancelled$),
      timeout({ first: 5_000 })
    )
  );
}

const events$ = new Subject<string>();
const cancel$ = new Subject<void>();
const outcome = waitForEvent(events$, cancel$).then(
  value => ({ kind: 'received' as const, value }),
  error => ({ kind: 'stopped' as const, error })
);

// Khi người dùng đóng dialog:
cancel$.next();     // Nếu chưa có next từ events$, Promise gốc reject EmptyError.
cancel$.complete(); // Dọn notifier do ứng dụng quản lý.
```

Đoạn gọi `waitForEvent` phải có `try/catch` hoặc `.catch(...)` để xử lý Promise bị reject do hủy. Một phiên bản tốt hơn cho ứng dụng lớn có thể đặt mã lỗi riêng cho “cancelled” để phân biệt hủy có chủ đích với nguồn complete rỗng. Lưu ý, **`cancel$.complete()` đơn độc không kích hoạt `takeUntil`**; notifier cần phát `next`.

### 8.2. Promise đã bắt đầu không tự có phương thức `unsubscribe`

`firstValueFrom` và `lastValueFrom` trả về Promise, không trả về `Subscription`. Không thể gọi `promise.unsubscribe()`. Nếu bài toán cần hủy theo nhiều nguyên nhân phức tạp, cân nhắc:

- Giữ luồng ở dạng Observable và quản lý `Subscription`/`takeUntilDestroyed` đến khi UI không còn cần.
- Đưa notifier hủy vào pipeline **trước** khi gọi `firstValueFrom`.
- Dùng API hỗ trợ `AbortSignal` tại đúng lớp IO và nối tín hiệu hủy với teardown.
- Trả về cấu trúc chứa `Promise` và cơ chế `cancel` minh bạch nếu buộc phải dùng Promise ở biên hệ thống.

Ví dụ riêng cho API `fetch`: chuyển Promise từ `fetch` bằng `from(fetch(...))` **không mặc nhiên hủy network request** khi Observable bị unsubscribe. Muốn hủy network thực sự, cần `AbortController` và gọi `abort()` trong teardown theo chính sách của ứng dụng. Tương tự, timeout của một Promise ở tầng bao ngoài không tự động hủy công việc ngầm của nguồn.

### 8.3. Cẩn thận với `catchError` và giá trị mặc định

Mã này khiến timeout bị diễn giải thành mảng rỗng hợp lệ:

```ts
const items = await firstValueFrom(
  api.search(query).pipe(
    timeout({ first: 5_000 }),
    catchError(() => of([]))
  )
);
```

Nếu “không tìm thấy kết quả” và “request quá hạn” là hai trường hợp khác nhau, hãy dùng state phân biệt:

```ts
type Result<T> =
  | { kind: 'success'; data: T }
  | { kind: 'timeout' }
  | { kind: 'error'; message: string };
```

Hoặc giữ exception và xử lý `TimeoutError` ở bên ngoài. `catchError` có thể là hợp lý nếu fallback thực sự là hành vi nghiệp vụ được chấp nhận; vấn đề là **âm thầm biến mọi lỗi thành một thành công giả**.

## 9. Giới hạn thời gian: chọn đúng loại

Một timeout duy nhất không phù hợp với mọi lời hứa. Hãy hỏi điều kiện nào khiến Promise được phép hoàn tất.

| Mục tiêu | Điều kiện cần chờ | Chiến lược |
| --- | --- | --- |
| Lấy item đầu tiên | Một `next` bất kỳ | `firstValueFrom` + `timeout({ first: ms })` |
| Lấy user hợp lệ | `next` sau `filter` | `filter` rồi `timeout({ first: ms })` rồi `firstValueFrom` |
| Lấy đủ N mẫu | Đủ N `next`, sau đó hoàn tất | `take(N)`; thêm `timeout({ first, each })` nếu nguồn có thể im lặng |
| Lấy dấu `done` trên WebSocket | Sự kiện terminal hợp lệ, socket có thể còn mở | `filter(done/failed)` + `firstValueFrom` + timeout |
| Lấy giá trị cuối của stream hữu hạn | `complete` | `lastValueFrom` nếu nguồn chắc chắn hữu hạn; deadline tổng nếu có thể lỗi giao thức |
| Theo dõi tiến độ liên tục | Nhiều sự kiện trong suốt vòng đời màn hình | Dùng Observable/Signal, quản lý teardown; tránh Promise một lần |
| Hủy khi component mất | Vòng đời Angular kết thúc | `takeUntilDestroyed` và phân biệt hủy với lỗi nghiệp vụ |

**Phân biệt các kiểu timeout:**

- `timeout({ first: ms })` chặn thời gian quá lâu **trước giá trị đầu tiên tới điểm đặt toán tử**.
- `timeout({ each: ms })` chặn khoảng lặng quá lâu **giữa các giá trị**; nếu nguồn luôn phát đúng hạn nhưng không complete, nó có thể không bao giờ bắn lỗi.
- **Deadline tổng** chặn khoảng thời gian tối đa từ bắt đầu subscription tới terminal outcome, bất kể có bao nhiêu `next`. Có thể dùng notifier phát lỗi như `withDeadline` ở trên.

Nếu chỉ dùng `timeout({ first: ms })` với `lastValueFrom` và nguồn phát một giá trị rồi im lặng mãi, timeout đã hoàn thành nhiệm vụ của nó ở **giá trị đầu**; Promise vẫn đợi `complete`. Đó là lý do phải xác định đúng tiêu chí hoàn tất **trước khi chọn toán tử**.

## 10. Kiểm thử nguồn không phát và nguồn không complete

Kiểm thử thành công với `of(1, 2, 3)` là chưa đủ. Phải thử cả **nguồn im lặng**, **nguồn liên tục không complete**, **nguồn complete rỗng**, **hủy subscription** và **deadline**. Không viết test trực tiếp `await firstValueFrom(NEVER)` không có giới hạn, vì chính test cũng sẽ treo.

Các ví dụ dùng Jasmine và RxJS; thời gian 20 ms chỉ để test kết thúc hữu hạn, không phải cấu hình vận hành.

### 10.1. `EMPTY` reject, nhưng `defaultValue` có thể xử lý rỗng

```ts
import { EMPTY, EmptyError, firstValueFrom } from 'rxjs';

it('phân biệt complete rỗng với giá trị hợp lệ', async () => {
  await expectAsync(
    firstValueFrom(EMPTY)
  ).toBeRejectedWithError(EmptyError);

  const fallback = await firstValueFrom(EMPTY, {
    defaultValue: 'none'
  });

  expect(fallback).toBe('none');
});
```

`EMPTY` complete ngay nên kiểm thử chạy xong; `defaultValue` chỉ dùng cho ca complete rỗng, không giải quyết nguồn không complete.

### 10.2. `NEVER` chỉ kết thúc do timeout

```ts
import {
  NEVER,
  firstValueFrom,
  timeout,
  TimeoutError
} from 'rxjs';

it('không giữ Promise pending khi source im lặng', async () => {
  await expectAsync(
    firstValueFrom(
      NEVER.pipe(timeout({ first: 20 }))
    )
  ).toBeRejectedWithError(TimeoutError);
});
```

Nếu bỏ `timeout`, test trên không thể hoàn thành. Đây là một phép thử trực tiếp cho yêu cầu **giới hạn chờ hữu hạn**.

### 10.3. `firstValueFrom` tự unsubscribe sau `next`

```ts
import { Observable, firstValueFrom } from 'rxjs';

it('dọn subscription sau giá trị đầu tiên', async () => {
  let teardownCount = 0;

  const source$ = new Observable<number>(subscriber => {
    subscriber.next(42);
    return () => {
      teardownCount += 1;
    };
  });

  const result = await firstValueFrom(source$);

  expect(result).toBe(42);
  expect(teardownCount).toBe(1);
});
```

Teardown chạy dù producer không hề gọi `complete`, vì chính `firstValueFrom` ngắt đăng ký sau giá trị đầu tiên.

### 10.4. `lastValueFrom` cần hoàn tất hoặc deadline tổng

```ts
import {
  interval,
  lastValueFrom,
  take,
  timer,
  mergeMap,
  takeUntil,
  throwError
} from 'rxjs';

it('nhận cuối cùng khi nguồn hữu hạn', async () => {
  const result = await lastValueFrom(
    interval(1).pipe(take(3))
  );
  expect(result).toBe(2);
});

it('deadline tổng chặn nguồn phát liên tục nhưng không complete', async () => {
  const neverEnding$ = interval(1);

  const deadline$ = timer(20).pipe(
    mergeMap(() => throwError(() => new Error('deadline')))
  );

  await expectAsync(
    lastValueFrom(neverEnding$.pipe(takeUntil(deadline$)))
  ).toBeRejectedWithError('deadline');
});
```

Nguồn thứ hai vẫn phát đều, nên timeout kiểu `each` có thể không phát lỗi. Deadline tổng khép luồng bằng lỗi khi quá hạn.

### 10.5. Kiểm thử yêu cầu cũ không còn hiệu lực

Trong Angular, `switchMap` phù hợp hơn việc sinh nhiều Promise độc lập khi người dùng thay bộ lọc nhanh:

```ts
import { Subject, switchMap } from 'rxjs';

it('chỉ lấy dữ liệu của query mới nhất', () => {
  const query$ = new Subject<'old' | 'new'>();
  const old$ = new Subject<string>();
  const newest$ = new Subject<string>();
  const received: string[] = [];

  const subscription = query$.pipe(
    switchMap(q => q === 'old' ? old$ : newest$)
  ).subscribe(value => received.push(value));

  query$.next('old');
  query$.next('new');

  old$.next('stale');     // Inner cũ đã unsubscribe.
  newest$.next('fresh');

  expect(received).toEqual(['fresh']);
  subscription.unsubscribe();
});
```

Ngoài các test trên, một suite Angular thực tế cần kiểm thử state `waiting/success/error/cancelled`, hủy khi component destroy, và callback đến muộn không cập nhật UI. Với HTTP testing, xác minh request hết thời hạn đã được hủy ở phía client; không suy luận server chắc chắn đã dừng thực thi.

## 11. Bài thực hành: sửa luồng chờ báo cáo

Ứng dụng Angular cho phép người dùng xuất báo cáo. Khi nhấn nút, server trả một `jobId` rồi phát các thông báo tiến độ thông qua Observable `progress$(jobId)`. Mỗi thông báo có một trong ba dạng:

```ts
type JobMessage =
  | { status: 'running'; percent: number }
  | { status: 'finished'; url: string }
  | { status: 'failed'; errorCode: string };
```

**Giả định nghiệp vụ:**

1. `progress$(jobId)` là nguồn dài hạn, có thể tiếp tục mở sau khi phát `finished` hoặc `failed`.
2. Trong lúc chạy, nguồn phát `running` mỗi 500 ms.
3. Có lúc nguồn không phát gì do mất kết nối.
4. Nếu sau **15 giây** kể từ khi bắt đầu đăng ký vẫn chưa có `finished` hoặc `failed`, ứng dụng phải kết thúc lượt chờ bằng lỗi quá hạn.
5. Người dùng có thể đóng dialog trước hạn; khi đó không được cập nhật dialog đã bị hủy.

Code ban đầu:

```ts
async function exportAndWait(jobId: string): Promise<string> {
  const last = await lastValueFrom(progress$(jobId));
  return last.url;
}
```

**Yêu cầu:**

1. Giải thích vì sao `lastValueFrom` có thể pending mặc dù có thông báo `running` và ngay cả khi đã có `finished`.
2. Viết lại để chờ **sự kiện terminal hợp lệ đầu tiên**, không chờ source complete.
3. Đặt giới hạn **15 giây** đúng vị trí để các thông báo `running` không liên tục gia hạn thời gian.
4. Nêu cách phân biệt `failed`, `TimeoutError` và việc dialog bị hủy.
5. Chỉ ra vì sao `Promise.race` với đồng hồ thời gian nằm ngoài Observable chưa chắc dọn subscription.
6. Đề xuất hai kiểm thử: (a) nguồn đều đặn phát `running` nhưng không có terminal; (b) `finished` đến trước hạn và nguồn vẫn mở.

### Tự đối chiếu

Một lời giải ở ranh giới Observable và Promise:

```ts
import {
  filter,
  firstValueFrom,
  timeout
} from 'rxjs';

type TerminalJobMessage = Extract<
  JobMessage,
  { status: 'finished' | 'failed' }
>;

async function exportAndWait(
  jobId: string
): Promise<string> {
  const terminal = await firstValueFrom(
    progress$(jobId).pipe(
      filter(
        (message): message is TerminalJobMessage =>
          message.status === 'finished' ||
          message.status === 'failed'
      ),
      timeout({ first: 15_000 })
    )
  );

  if (terminal.status === 'failed') {
    throw new Error(terminal.errorCode);
  }

  return terminal.url;
}
```

Trong lời giải:

- `firstValueFrom` resolve khi có `finished` hoặc `failed` đầu tiên, đồng thời unsubscribe khỏi nguồn đang theo dõi, **không cần source complete**.
- `timeout` đặt **sau `filter`** nên `running` không được tính là giá trị hợp lệ. Sau 15 giây mà không có terminal, downstream phát `TimeoutError` và Promise reject.
- `failed` là kết quả nghiệp vụ được truyền qua `next` rồi được chuyển thành lỗi rõ ràng; `TimeoutError` là lỗi quá thời hạn chờ, cần thông báo khác.
- Khi dialog đóng, đưa notifier hủy hoặc `takeUntilDestroyed` vào pipeline **trước `firstValueFrom`**; nếu hủy trước khi có terminal, việc complete rỗng sẽ dẫn đến `EmptyError`. Đường gọi cần phân biệt ý định hủy và không cập nhật dialog đã bị destroy.
- `Promise.race` không tự unsubscribe khỏi `progress$` của nhánh Promise thua.
- Test (a): cho nguồn phát `running` mỗi 500 ms liên tục; Promise vẫn phải reject theo deadline 15 giây. Test (b): phát `finished` trong thời hạn, xác nhận Promise resolve URL và teardown chạy, dù nguồn không phát `complete`.

Không biến cả ba kết quả `finished`, `failed` và `timeout` thành một trạng thái `success`. Mỗi trạng thái cần hành vi UI khác nhau, đặc biệt khi người dùng có thể thử lại.

## 12. Checklist khi tạo Promise từ luồng RxJS

Trước khi viết `await firstValueFrom(...)` hoặc `await lastValueFrom(...)`, hãy kiểm tra:

- Điều kiện giải quyết là **`next` đầu tiên** hay **`complete` với giá trị cuối**? Nguồn có đảm bảo điều kiện đó không?
- Nếu đầu vào là `Subject`, `valueChanges`, `Router.events`, NgRx selector hoặc WebSocket, có đang giả định sai rằng luồng tự complete?
- Nếu có `filter`, `combineLatest` hoặc `forkJoin`, toàn bộ điều kiện phát giá trị hoặc hoàn tất có chắc xảy ra không?
- Nếu nguồn complete rỗng, caller sẽ xử lý `EmptyError` thế nào? `defaultValue` có thực sự hợp lệ về nghiệp vụ không?
- Nếu nguồn im lặng, timeout có áp dụng **sau bộ lọc** vào đúng giá trị cần đợi không?
- Nếu dùng `lastValueFrom`, có điều kiện hoàn tất tường minh và **deadline tổng** khi cần không? Một luồng phát đều có thể làm `timeout({ each })` không bao giờ báo lỗi.
- Nếu người dùng rời màn hình, thay truy vấn hoặc bấm hủy, subscription được dọn bằng cơ chế nào? Có tránh cập nhật UI sau khi destroy không?
- Nếu dùng `Promise.race`, nhánh Observable thua có còn sống không? Nếu chuyển `fetch` thành Observable, có cơ chế `AbortController` cho IO chưa?
- `finally` chỉ chạy sau khi Promise settle; có giới hạn hữu hạn để nó có cơ hội chạy không?
- Kiểm thử đã bao phủ nguồn `EMPTY`, `NEVER`, nguồn phát liên tục không complete, điều kiện lọc không bao giờ thỏa, lỗi và hủy chưa?

**Nguyên tắc ghi nhớ:** `firstValueFrom` cần một **giá trị hợp lệ đầu tiên**; `lastValueFrom` cần một **lần hoàn tất thật sự**. Nếu hệ thống không đảm bảo điều kiện đó, Promise có thể chờ vô hạn. Hãy xác định tín hiệu kết thúc nghiệp vụ, đặt giới hạn đúng ở luồng Observable, dọn subscription khi hủy và giữ trạng thái thành công, lỗi, quá hạn, hủy riêng biệt. Khi dữ liệu vốn phải cập nhật liên tục, duy trì nó dưới dạng Observable hoặc Signal thường phù hợp hơn việc ép thành Promise.
