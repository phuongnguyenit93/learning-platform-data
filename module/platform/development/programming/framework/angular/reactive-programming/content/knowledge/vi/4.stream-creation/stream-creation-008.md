# Sử dụng firstValueFrom và lastValueFrom theo điều kiện phát và hoàn tất

Trong Angular, có lúc một hàm `async` cần **một kết quả** từ Observable để thực hiện bước tiếp theo: lấy cấu hình ban đầu, đợi một sự kiện xác nhận, hoặc tính kết quả cuối cùng của một tác vụ có điểm kết thúc rõ ràng. RxJS cung cấp `firstValueFrom()` và `lastValueFrom()` để chuyển **một lần tiêu thụ Observable** thành `Promise`.

Hai hàm trông gần giống nhau nhưng chờ **hai điều kiện khác nhau**:

- `firstValueFrom(source$)` giải quyết Promise ngay khi có **giá trị `next` đầu tiên**; nó tự hủy subscription và **không cần** Observable phát `complete`.
- `lastValueFrom(source$)` chờ Observable **phát `complete`**, rồi giải quyết Promise bằng **giá trị `next` cuối cùng** trước đó.

Sự khác biệt này đặc biệt quan trọng với nội dung **Nguồn và tạo luồng** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: khi tổ chức trạng thái Angular bằng **Signals, RxJS và NgRx**, ta thường phối hợp giá trị đồng bộ với HTTP bất đồng bộ, quản lý subscription, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Chọn sai điều kiện phát/hoàn tất có thể khiến Promise chờ mãi, bỏ lỡ dữ liệu hoặc kết thúc trước kết quả mong muốn.

## 1. Hiểu hợp đồng của Observable trước khi chuyển sang Promise

Một Observable có thể gửi ba loại thông báo đến người quan sát:

1. `next(value)`: dữ liệu mới, có thể xảy ra 0, 1 hoặc nhiều lần.
2. `complete()`: nguồn kết thúc bình thường; sau đó không phát thêm giá trị.
3. `error(reason)`: nguồn kết thúc do lỗi; sau đó không phát thêm giá trị.

**Hoàn tất** khác với **hủy đăng ký**. Một luồng có thể chưa từng gọi `complete()` nhưng consumer đã ngừng lắng nghe bằng `unsubscribe()`. Observable như `FormControl.valueChanges`, `Router.events` hay nguồn WebSocket thường tồn tại lâu dài. Ngược lại, `HttpClient.get()` ở chế độ trả body/response thông thường thường phát một giá trị rồi hoàn tất.

~~~text
Thời gian ------------------------------------------------------------>

Nguồn hữu hạn:  ----A-------B-------C--|
                   ^               ^
                   |               |
            firstValueFrom    lastValueFrom
            -> "A"            -> "C", sau khi có "|"

Nguồn lâu dài: ---A-------B-------C-------D----------...
                   ^
                   |
            firstValueFrom -> "A"
            lastValueFrom  -> vẫn chờ vì chưa có "|"

Nguồn rỗng:   -----------------------|
            firstValueFrom / lastValueFrom -> EmptyError mặc định
~~~

Trong sơ đồ, các chữ biểu thị `next`, dấu `|` biểu thị `complete`. Nếu nguồn phát `error` trước khi điều kiện của Promise được đáp ứng, Promise tương ứng **reject** với lỗi đó.

### Bảng quyết định nhanh

| Đặc tính | `firstValueFrom(source$)` | `lastValueFrom(source$)` |
|---|---|---|
| Điều kiện resolve | Giá trị `next` đầu tiên | `complete` sau khi đã có ít nhất một `next` |
| Có cần nguồn hoàn tất không? | Không | Có |
| Giá trị trả về nếu phát A, B, C rồi complete | A | C |
| Nếu complete mà không phát gì | Reject `EmptyError`, trừ khi có `defaultValue` | Reject `EmptyError`, trừ khi có `defaultValue` |
| Nếu nguồn báo lỗi trước khi Promise giải quyết | Reject với lỗi nguồn | Reject với lỗi nguồn |
| Với nguồn không phát và không complete | Pending mãi nếu không giới hạn/hủy qua pipeline | Pending mãi nếu không giới hạn/hủy qua pipeline |
| Với nguồn phát liên tục, không complete | Resolve ở giá trị đầu tiên | Pending mãi nếu không giới hạn hoàn tất |
| Subscription sau khi resolve | Tự unsubscribe ngay từ giá trị đầu tiên | Teardown khi nguồn complete |

**Không có lựa chọn nào luôn tốt hơn.** Điều kiện nghiệp vụ phải quyết định: bạn cần *giá trị đầu tiên thỏa điều kiện* hay *giá trị cuối khi công việc đã kết thúc*?

## 2. API và kiểu trả về trong TypeScript

Cách gọi cơ bản:

~~~typescript
import { firstValueFrom, lastValueFrom, of } from 'rxjs';

const source$ = of(10, 20, 30);

const first: number = await firstValueFrom(source$); // 10
const last: number = await lastValueFrom(source$);   // 30
~~~

Cả hai hàm đều trả `Promise<T>` nếu nguồn là `Observable<T>` và không cung cấp giá trị mặc định với kiểu khác. Vì vậy chúng có thể dùng trong hàm `async`, qua `await` hoặc `.then(...)`/`.catch(...)`.

~~~typescript
import { Observable, firstValueFrom } from 'rxjs';

async function readFirstNumber(numbers$: Observable<number>): Promise<number> {
  return firstValueFrom(numbers$);
}
~~~

Cách dùng có cấu hình mặc định khi nguồn hoàn tất rỗng:

~~~typescript
import { EMPTY, firstValueFrom, lastValueFrom } from 'rxjs';

const first = await firstValueFrom(EMPTY, { defaultValue: 'none' });
const last = await lastValueFrom(EMPTY, { defaultValue: 'none' });

console.log(first, last); // "none" "none"
~~~

`defaultValue` chỉ áp dụng khi Observable **complete mà chưa phát `next` nào**. Nó **không** tự xử lý lỗi nguồn, lỗi timeout hoặc tình huống nguồn không bao giờ complete.

## 3. firstValueFrom: giá trị đầu tiên và hủy lắng nghe ngay

Giả sử có một nguồn phát ba trạng thái:

~~~typescript
import { firstValueFrom, of } from 'rxjs';

const state$ = of('queued', 'processing', 'done');
const firstState = await firstValueFrom(state$);

console.log(firstState); // "queued"
~~~

`firstValueFrom`:

1. Tạo subscription vào `state$`.
2. Nhận giá trị `'queued'` đầu tiên.
3. Resolve Promise với `'queued'`.
4. **Unsubscribe** để không chờ `'processing'` hoặc `'done'`.

Từ đó suy ra: nếu yêu cầu nghiệp vụ là **đợi trạng thái `done`**, gọi `firstValueFrom(state$)` trực tiếp là sai. Phải lọc các giá trị trước khi chọn giá trị đầu tiên:

~~~typescript
import { filter, firstValueFrom, of } from 'rxjs';

const state$ = of('queued', 'processing', 'done');
const completedState = await firstValueFrom(
  state$.pipe(filter((state) => state === 'done'))
);

console.log(completedState); // "done"
~~~

Ở đây “đầu tiên” nghĩa là **giá trị đầu tiên đi qua toàn bộ chuỗi toán tử**, không nhất thiết là giá trị đầu tiên của nguồn gốc.

### Với nguồn lâu dài

~~~typescript
import { Subject, firstValueFrom } from 'rxjs';

const messages$ = new Subject<string>();
const firstMessagePromise = firstValueFrom(messages$);

messages$.next('hello');
messages$.next('world');

console.log(await firstMessagePromise); // "hello"
~~~

Không cần gọi `messages$.complete()`: Promise đã resolve ngay khi nhận `'hello'` và subscription đã được hủy. Tuy nhiên, nếu **không bao giờ có `next`** và nguồn cũng không complete/error, Promise sẽ tiếp tục pending.

Nguồn nóng (*hot*) như `Subject` không tự phát lại các giá trị trước thời điểm subscribe. Nếu gọi `messages$.next('hello')` **trước** `firstValueFrom(messages$)`, giá trị `'hello'` đã bị bỏ lỡ; lời gọi sẽ đợi giá trị mới.

## 4. lastValueFrom: giá trị cuối nhưng phải chờ complete

~~~typescript
import { lastValueFrom, of } from 'rxjs';

const steps$ = of('prepare', 'upload', 'finished');

const lastStep = await lastValueFrom(steps$);
console.log(lastStep); // "finished"
~~~

`lastValueFrom` không resolve ngay khi nhận `'finished'`. Nó lưu giá trị mới nhất, rồi **chờ thông báo `complete`** để xác nhận rằng không còn giá trị nào khác.

Sự khác biệt thấy rõ với `Subject`:

~~~typescript
import { lastValueFrom, Subject } from 'rxjs';

const progress$ = new Subject<number>();
const finalProgressPromise = lastValueFrom(progress$);

progress$.next(20);
progress$.next(70);
progress$.next(100);
// Tại đây Promise vẫn pending.

progress$.complete();
// Chỉ lúc này Promise mới có điều kiện resolve.

console.log(await finalProgressPromise); // 100
~~~

**Một giá trị có tên “final” hoặc bằng 100% không tự làm Observable complete.** Nguồn hoặc một toán tử trong pipeline phải phát completion. Ví dụ, `lastValueFrom(interval(1000))` không bao giờ tự resolve vì `interval` gốc không có điều kiện kết thúc. Có thể tạo pipeline hữu hạn:

~~~typescript
import { interval, lastValueFrom, take } from 'rxjs';

// Sau 3 giá trị: 0, 1, 2, take(3) phát complete.
const lastTick = await lastValueFrom(
  interval(1_000).pipe(take(3))
);

console.log(lastTick); // 2, sau khoảng 3 giây
~~~

`take(3)` giới hạn số lần phát và hoàn tất pipeline sau giá trị thứ ba; nhưng nếu nguồn không phát đủ ba giá trị và không hoàn tất thì Promise vẫn có thể pending. Số lần phát cần được kết hợp với kỳ vọng thời gian khi có rủi ro chờ lâu.

## 5. Bốn trường hợp cần dự đoán trước khi dùng

### 5.1. Nguồn complete rỗng: EmptyError

~~~typescript
import { EMPTY, EmptyError, firstValueFrom, lastValueFrom } from 'rxjs';

try {
  await firstValueFrom(EMPTY);
} catch (error) {
  console.log(error instanceof EmptyError); // true
}

try {
  await lastValueFrom(EMPTY);
} catch (error) {
  console.log(error instanceof EmptyError); // true
}
~~~

`EMPTY` complete ngay mà không phát giá trị. Không có giá trị đầu tiên để `firstValueFrom` trả về và không có giá trị cuối để `lastValueFrom` trả về. Nếu rỗng là trạng thái nghiệp vụ hợp lệ, dùng `defaultValue` hoặc mô hình hóa trường hợp không có kết quả thành kiểu dữ liệu cụ thể.

~~~typescript
import { EMPTY, firstValueFrom, Observable } from 'rxjs';

const source$: Observable<string> = EMPTY;
const result: string | null = await firstValueFrom(
  source$,
  { defaultValue: null }
);

console.log(result); // null
~~~

Việc khai báo `source$: Observable<string>` giúp thể hiện rõ kiểu giá trị mà nguồn có thể phát, còn `defaultValue: null` biểu thị trường hợp nguồn kết thúc mà không phát giá trị.

### 5.2. Nguồn báo error: Promise reject

~~~typescript
import { firstValueFrom, lastValueFrom, throwError } from 'rxjs';

const failed$ = throwError(() => new Error('API unavailable'));

await firstValueFrom(failed$).catch((error: Error) => {
  console.log(error.message); // "API unavailable"
});

await lastValueFrom(failed$).catch((error: Error) => {
  console.log(error.message); // "API unavailable"
});
~~~

Dù cấu hình `defaultValue`, lỗi nguồn vẫn làm Promise reject. Muốn chuyển lỗi thành giá trị, phải thiết kế rõ điều đó trong pipeline, chẳng hạn `catchError(() => of(fallback))`; cần cân nhắc liệu việc coi lỗi như dữ liệu có che giấu sự cố nghiêm trọng hay không.

### 5.3. Nguồn không phát và không complete: Promise treo

~~~typescript
import { NEVER, firstValueFrom, lastValueFrom } from 'rxjs';

// Hai Promise sau không tự resolve/reject:
const a = firstValueFrom(NEVER);
const b = lastValueFrom(NEVER);

// Không await trực tiếp a hoặc b trong ứng dụng thực tế
// nếu không có cơ chế giới hạn hoặc điều kiện kết thúc.
~~~

`NEVER` không `next`, không `complete`, cũng không `error`. Những hàm `async` đang await Promise như vậy có thể bị giữ trạng thái/chứa các tham chiếu cần thiết lâu hơn dự kiến.

### 5.4. Nguồn phát đều nhưng không complete: lastValueFrom vẫn treo

~~~typescript
import { interval, lastValueFrom } from 'rxjs';

const ticks$ = interval(1_000);

// ticks$ phát 0, 1, 2, 3, ... vô hạn.
// lastValueFrom(ticks$) không đủ điều kiện resolve.
~~~

Kết luận: **có dữ liệu** không đồng nghĩa **đã có điều kiện lấy giá trị cuối**.

## 6. Quy định điều kiện bằng filter, take, timeout và complete

Để biến một nguồn lâu dài thành tác vụ đợi có phạm vi, hãy xác định rõ:

- **Điều kiện dữ liệu:** giá trị nào là “đáp án” (`filter`)?
- **Điều kiện số lượng:** cần bao nhiêu giá trị (`take`)?
- **Điều kiện thời gian:** chờ tối đa bao lâu trước khi coi là lỗi (`timeout` hoặc deadline phù hợp)?
- **Điều kiện kết thúc:** làm thế nào pipeline complete để dùng `lastValueFrom`?
- **Điều kiện hủy theo vòng đời:** component/service còn tồn tại hay đã bị hủy?

### Chờ sự kiện đầu tiên thỏa điều kiện trong tối đa 5 giây

~~~typescript
import {
  filter,
  firstValueFrom,
  Observable,
  timeout,
} from 'rxjs';

interface ServerEvent {
  type: 'heartbeat' | 'ready' | 'message';
  payload?: string;
}

async function waitUntilReady(events$: Observable<ServerEvent>): Promise<ServerEvent> {
  return firstValueFrom(
    events$.pipe(
      filter((event) => event.type === 'ready'),
      timeout({ first: 5_000 })
    )
  );
}
~~~

`filter` loại bỏ heartbeat và message; `firstValueFrom` chỉ resolve khi gặp sự kiện `ready`. `timeout({ first: 5_000 })` áp dụng ở **sau `filter`**, nên nếu không có sự kiện `ready` trong 5 giây, pipeline phát lỗi `TimeoutError` và Promise reject. Nếu đặt timeout **trước** bộ lọc, heartbeat liên tục có thể khiến cách đánh giá khoảng chờ khác đi.

### Chờ giá trị cuối trong một cửa sổ thời gian cố định

Một nguồn WebSocket có thể không bao giờ complete. Nếu nghiệp vụ là **lấy thông điệp cuối cùng quan sát được trong 5 giây**, ta có thể chủ động kết thúc pipeline ở mốc thời gian đó:

~~~typescript
import {
  Observable,
  lastValueFrom,
  takeUntil,
  timer,
} from 'rxjs';

interface Notification {
  id: string;
  content: string;
}

async function latestWithinFiveSeconds(
  notifications$: Observable<Notification>
): Promise<Notification | null> {
  return lastValueFrom(
    notifications$.pipe(
      takeUntil(timer(5_000))
    ),
    { defaultValue: null }
  );
}
~~~

`takeUntil(timer(5_000))` complete pipeline khi timer phát, bất kể nguồn notification vẫn còn hoạt động. Nếu không có thông báo nào trong cửa sổ, `defaultValue: null` được dùng. Nếu nguồn báo lỗi trước deadline, Promise vẫn reject.

**Đây là kết quả cuối trong một cửa sổ quan sát, không phải “thông báo cuối cùng từ trước đến nay”.** Với luồng có thể chạy vô hạn, khái niệm “giá trị cuối tuyệt đối” không xác định cho đến khi nguồn thực sự chấm dứt.

### Timeout vì không có dữ liệu khác với giới hạn tổng thời gian

`timeout({ first: 5_000 })` giới hạn **thời gian đợi giá trị đầu tiên**. `timeout({ each: 5_000 })` giới hạn **khoảng cách giữa các giá trị**. Nếu một nguồn đều đặn phát mỗi giây nhưng không complete, `lastValueFrom(source$.pipe(timeout({ each: 5_000 })))` vẫn có thể pending vô hạn. Muốn có kết quả vào một hạn chót cố định, cần một điều kiện **complete theo hạn chót**, chẳng hạn `takeUntil(timer(...))`, hoặc một giao thức ứng dụng phát completion xác định.

## 7. Angular HttpClient: khi nào hai hàm trả cùng kết quả?

Trong cấu hình thông thường, `HttpClient.get<T>()` phát **một body response rồi complete**. Vì thế, với cùng một request đơn giản, cả hai hàm sẽ cho cùng dữ liệu nếu request thành công:

~~~typescript
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom, lastValueFrom, timeout } from 'rxjs';

interface UserProfile {
  id: number;
  displayName: string;
}

@Injectable({ providedIn: 'root' })
export class ProfileGateway {
  private readonly http = inject(HttpClient);

  loadWithFirst(id: number): Promise<UserProfile> {
    return firstValueFrom(
      this.http.get<UserProfile>('/api/profiles/' + id).pipe(
        timeout({ first: 8_000 })
      )
    );
  }

  loadWithLast(id: number): Promise<UserProfile> {
    return lastValueFrom(
      this.http.get<UserProfile>('/api/profiles/' + id).pipe(
        timeout({ first: 8_000 })
      )
    );
  }
}
~~~

Ví dụ giả định endpoint `GET /api/profiles/:id` trả JSON kiểu `UserProfile` và ứng dụng đã cấu hình `provideHttpClient()`. Cả hai phương thức khởi tạo **request riêng** khi được gọi và subscribe; gọi liên tiếp hai phương thức sẽ không mặc nhiên chia sẻ một request.

Với HTTP trả body một lần, `firstValueFrom` thường dễ diễn đạt mục tiêu “lấy phản hồi đầu tiên”. `lastValueFrom` vẫn hợp lệ vì HTTP body response bình thường complete. Tuy nhiên, nên hiểu sự khác biệt khi thay đổi cấu hình hoặc toán tử.

### Bẫy: HttpClient có thể phát nhiều HttpEvent

Nếu gọi `http.request()` hoặc `http.get()` với `observe: 'events'`, nguồn có thể phát nhiều sự kiện, như `Sent`, tiến độ và `HttpResponse`. Lúc này:

~~~typescript
import { HttpClient, HttpEventType } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

const events$ = http.get('/api/report', {
  observe: 'events',
  reportProgress: true,
});

// Giá trị đầu tiên có thể là HttpEventType.Sent, chưa phải body:
const firstEvent = await firstValueFrom(events$);
console.log(firstEvent.type === HttpEventType.Sent);
~~~

Đoạn mã minh họa giả định biến `http: HttpClient` đã được inject. Không nên dùng `firstValueFrom(events$)` để kỳ vọng nhận body cuối cùng. Hãy **lọc đúng loại sự kiện mong muốn** trước khi lấy giá trị:

~~~typescript
import { HttpClient, HttpResponse } from '@angular/common/http';
import { filter, firstValueFrom } from 'rxjs';

interface Report {
  title: string;
  records: number;
}

async function loadReport(http: HttpClient): Promise<Report | null> {
  const response = await firstValueFrom(
    http.get<Report>('/api/report', {
      observe: 'events',
      reportProgress: true,
    }).pipe(
      filter(
        (event): event is HttpResponse<Report> =>
          event instanceof HttpResponse
      )
    )
  );

  return response.body; // Có thể null theo kiểu HttpResponse<T>.
}
~~~

`lastValueFrom(events$)` thường nhận sự kiện cuối cùng khi request HTTP hoàn tất bình thường, nhưng dùng `filter` kiểu `HttpResponse` biểu đạt chính xác điều kiện nghiệp vụ và an toàn hơn khi cấu trúc dòng sự kiện thay đổi.

### Hủy request cũ không tự xuất hiện khi dùng Promise

Giả sử một ô tìm kiếm gọi `await firstValueFrom(http.get(...))` sau từng lần gõ. Mỗi lần gọi tạo một Promise/subscription độc lập; **gõ từ khóa mới không tự hủy Promise/request cũ**. Kết quả cũ có thể về sau và ghi đè giao diện.

Với tìm kiếm liên tục, nên giữ dữ liệu ở dạng Observable, dùng `debounceTime` và `switchMap` để chỉ theo dõi request mới nhất, rồi tiêu thụ bằng `AsyncPipe` hoặc `toSignal`. Promise phù hợp hơn với **một thao tác độc lập có điểm hoàn tất rõ ràng**.

## 8. FormControl, Router và WebSocket: chờ sự kiện đầu tiên có ý nghĩa

Các nguồn sự kiện Angular thường sống lâu. Muốn đợi **một điều kiện**, hãy dùng `firstValueFrom` trên một pipeline đã lọc và đặt giới hạn thời gian nếu cần.

### Đợi người dùng nhập từ khóa hợp lệ

~~~typescript
import { FormControl } from '@angular/forms';
import {
  filter,
  firstValueFrom,
  map,
  startWith,
  timeout,
} from 'rxjs';

const queryControl = new FormControl('', { nonNullable: true });

async function waitForValidQuery(): Promise<string> {
  return firstValueFrom(
    queryControl.valueChanges.pipe(
      startWith(queryControl.value),
      map((value) => value.trim()),
      filter((value) => value.length >= 3),
      timeout({ first: 10_000 })
    )
  );
}
~~~

`valueChanges` không đảm bảo phát giá trị hiện tại khi subscribe. `startWith(queryControl.value)` cho phép kiểm tra ngay nội dung đang có. Nếu không có từ khóa đủ ba ký tự trong 10 giây, Promise reject với `TimeoutError`. Hàm này **không biến cả `valueChanges` thành Observable hữu hạn**; chỉ subscription do `firstValueFrom` tạo ra kết thúc khi điều kiện đạt.

Trong component thực tế, nếu component có thể bị hủy trước khi Promise hoàn tất, cần ràng buộc vòng đời của pipeline hoặc dùng Observable/Signal trực tiếp. Ví dụ `takeUntilDestroyed(destroyRef)` có thể khiến pipeline complete sớm khi component bị hủy; nếu chưa từng có giá trị hợp lệ, `firstValueFrom` lúc đó sẽ reject `EmptyError` trừ khi có `defaultValue`. Hãy xử lý đường đi này có chủ đích.

### Đợi lần chuyển trang thành công tiếp theo

~~~typescript
import { Router, NavigationEnd } from '@angular/router';
import {
  filter,
  firstValueFrom,
  timeout,
} from 'rxjs';

async function waitForNextNavigationEnd(router: Router): Promise<string> {
  const event = await firstValueFrom(
    router.events.pipe(
      filter(
        (event): event is NavigationEnd =>
          event instanceof NavigationEnd
      ),
      timeout({ first: 10_000 })
    )
  );

  return event.urlAfterRedirects;
}
~~~

`router.events` tiếp tục sống qua nhiều lần điều hướng, nhưng `firstValueFrom` chỉ cần một `NavigationEnd` **diễn ra sau khi subscribe**. Nếu không có lần điều hướng phù hợp trong 10 giây, Promise reject; nó không tự khởi động điều hướng. Trong trường hợp thao tác là gọi `router.navigate(...)`, Promise mà chính phương thức này trả về thường là API phù hợp để biết điều hướng thành công hay thất bại; không nên tự đặt thêm một listener khi không cần.

### WebSocket: nhận thông điệp đầu tiên có mã xác nhận

~~~typescript
import { Observable, filter, firstValueFrom, timeout } from 'rxjs';

interface Reply {
  requestId: string;
  status: 'ok' | 'failed';
}

async function waitForReply(
  replies$: Observable<Reply>,
  requestId: string
): Promise<Reply> {
  return firstValueFrom(
    replies$.pipe(
      filter((reply) => reply.requestId === requestId),
      timeout({ first: 5_000 })
    )
  );
}
~~~

Ví dụ này chỉ đợi **phản hồi đúng `requestId`**. Nếu cần đảm bảo không bỏ lỡ sự kiện hot, phải thiết lập subscription **trước khi gửi yêu cầu** hoặc thiết kế cơ chế lưu/phát lại câu trả lời; `firstValueFrom` không khôi phục các sự kiện đã bị bỏ lỡ.

## 9. Promise là ảnh chụp một lần, Observable là luồng phản ứng

Bài toán giao diện của Angular thường cần cập nhật **liên tục** sau mỗi lần người dùng thao tác. Nếu chuyển Observable thành Promise quá sớm, ta mất hành vi cập nhật liên tục ở consumer:

~~~typescript
import { BehaviorSubject, firstValueFrom } from 'rxjs';

const count$ = new BehaviorSubject(1);

const initial = await firstValueFrom(count$);
console.log(initial); // 1

count$.next(2);
count$.next(3);

// initial vẫn bằng 1; Promise không cập nhật theo count$.
~~~

Nếu mục tiêu là **giữ giá trị hiện tại để template đọc**, hãy cân nhắc Signals/`toSignal`. Nếu mục tiêu là **hiển thị liên tục các giá trị Observable**, hãy cân nhắc `AsyncPipe`. Nếu mục tiêu là **đợi một kết quả duy nhất** và tiếp tục một hàm `async`, `firstValueFrom` hoặc `lastValueFrom` phù hợp.

~~~typescript
import { toSignal } from '@angular/core/rxjs-interop';
import { BehaviorSubject } from 'rxjs';

// Chạy trong injection context của component/service Angular:
const count$ = new BehaviorSubject(1);
const count = toSignal(count$, { initialValue: 1 });

console.log(count()); // 1
count$.next(2);
console.log(count()); // 2
~~~

`toSignal` giữ subscription và cập nhật giá trị hiện tại, trong khi Promise của `firstValueFrom` chỉ resolve một lần rồi kết thúc. Ngược lại, nếu đã có **một Signal đang sở hữu giá trị hiện tại**, hãy đọc `mySignal()` thay vì biến Signal thành Observable rồi gọi `firstValueFrom` chỉ để lấy giá trị hiện tại.

Với NgRx, `store.select(...)` cũng thường là một luồng dài hạn. `firstValueFrom(store.select(selector))` chỉ trả một giá trị được chọn lần đầu; không thể thay thế việc component tiếp tục quan sát selector. Có thể dùng `store.selectSignal(selector)` khi muốn đọc trạng thái dưới dạng Signal. `lastValueFrom(store.select(selector))` thường không phù hợp do Store selector không có completion tự nhiên trong vòng đời ứng dụng.

## 10. Lỗi, hủy và giới hạn của Promise

Chuyển Observable thành Promise **không trao cho Promise API `unsubscribe()`**. Hai hàm quản lý subscription ở bên trong:

- `firstValueFrom` tự unsubscribe khi nhận giá trị đầu.
- `lastValueFrom` tiếp tục subscribe cho đến complete/error, hoặc khi một toán tử upstream làm pipeline kết thúc.
- Promise không có phương thức `cancel()` chuẩn; nếu cần gắn thao tác với một vòng đời có thể hủy, nên giữ Observable để kiểm soát bằng `takeUntil`, `takeUntilDestroyed`, `switchMap` hoặc cơ chế hủy nguồn được thiết kế riêng.

### Phân loại lỗi thay vì giả định mọi reject giống nhau

~~~typescript
import { EmptyError, TimeoutError } from 'rxjs';

async function consumeSafely(): Promise<void> {
  try {
    const value = await waitForValidQuery();
    console.log('Từ khóa hợp lệ:', value);
  } catch (error) {
    if (error instanceof EmptyError) {
      console.log('Nguồn đã kết thúc mà không có giá trị.');
    } else if (error instanceof TimeoutError) {
      console.log('Quá thời gian chờ từ khóa hợp lệ.');
    } else {
      console.error('Lỗi nguồn hoặc xử lý:', error);
    }
  }
}
~~~

Dù Observable HTTP bị unsubscribe, điều đó **không đảm bảo server hủy phần xử lý đã bắt đầu**. Đừng dùng “cancel Promise” hoặc `switchMap` như cơ chế hoàn tác một lệnh ghi tiền, đơn hàng hay dữ liệu quan trọng. Các ràng buộc chống trùng và tính nhất quán nên được thực hiện tại API/backend theo yêu cầu nghiệp vụ.

### Tránh đổi toàn bộ thiết kế RxJS sang Promise

Trong Angular, Promise nên là **cầu nối tại ranh giới API cần `await`**. Nếu chức năng đã xử lý chuỗi sự kiện nhiều lần, giữ Observable giúp dùng `debounceTime`, `switchMap`, `concatMap`, `catchError`, `retry` và các cơ chế dọn subscription. Không nên tạo một Promise mới ở mỗi lần `valueChanges` phát chỉ để biến một bài toán luồng thành nhiều tác vụ không phối hợp.

### Lưu ý khi chuyển từ toPromise()

Ở các phiên bản RxJS cũ, `Observable.toPromise()` đã từng được dùng để chuyển Observable sang Promise và được đánh dấu deprecated trong RxJS 7. Với `firstValueFrom` và `lastValueFrom`, **nguồn hoàn tất rỗng mặc định làm reject `EmptyError`**, trong khi `toPromise()` trước đây có thể resolve `undefined`. Vì vậy khi chuyển mã cũ, cần kiểm tra kỹ trường hợp nguồn không phát giá trị và quyết định `defaultValue` hoặc cơ chế báo lỗi phù hợp.

## 11. Lựa chọn theo trường hợp sử dụng

| Mục tiêu | Cách tiếp cận | Điều kiện cần xác nhận |
|---|---|---|
| Lấy một HTTP body response, rồi `await` | `firstValueFrom(http.get<T>(...))` | Request phát body và hoàn tất hoặc báo lỗi; giới hạn chờ nếu cần |
| Lấy giá trị cuối của một batch Observable đã có completion | `lastValueFrom(batch$)` | Nguồn bảo đảm complete sau khi có dữ liệu |
| Đợi sự kiện đầu tiên đúng tiêu chí | `firstValueFrom(events$.pipe(filter(...), timeout(...)))` | Subscribe kịp thời; có xử lý không có sự kiện |
| Chụp trạng thái mới nhất của Signal ngay lúc này | `stateSignal()` | Signal đang nắm giá trị cần đọc |
| Hiển thị state liên tục theo Store hoặc form | `selectSignal`, `toSignal` hoặc `AsyncPipe` | Subscription tồn tại đúng vòng đời UI |
| Tìm kiếm liên tục, bỏ request cũ | `switchMap` trên Observable | Không tạo Promise độc lập cho mỗi lần nhập |
| Lấy thông báo cuối trong một khoảng 5 giây | `lastValueFrom(source$.pipe(takeUntil(timer(5000))), { defaultValue: ... })` | Đây là giá trị cuối **trong cửa sổ**, không phải cuối của nguồn vĩnh viễn |
| Chờ cả bộ kết quả hữu hạn từ nhiều API | `forkJoin` hoặc phối hợp Observable phù hợp | Mỗi nguồn có completion và cách xử lý lỗi rõ ràng |

Một quy tắc thiết kế hữu ích: **trước khi gọi `lastValueFrom`, hãy chỉ ra chính xác dòng code hoặc điều kiện nào làm pipeline `complete`**. Nếu không chỉ ra được, khả năng cao cần một toán tử giới hạn hoặc nên giữ nguồn ở dạng Observable/Signal.

## 12. Kiểm thử giá trị đầu, cuối, rỗng và timeout

Kiểm thử nên bao phủ **trạng thái Promise** và **vòng đời subscription**, không chỉ so sánh giá trị một lần.

Ví dụ dưới đây dùng cú pháp Jasmine quen thuộc trong dự án Angular:

~~~typescript
import {
  EMPTY,
  EmptyError,
  Subject,
  firstValueFrom,
  lastValueFrom,
  of,
  take,
} from 'rxjs';

describe('firstValueFrom và lastValueFrom', () => {
  it('lấy giá trị đầu từ nguồn hữu hạn', async () => {
    expect(await firstValueFrom(of(1, 2, 3))).toBe(1);
  });

  it('lấy giá trị cuối sau khi nguồn complete', async () => {
    expect(await lastValueFrom(of(1, 2, 3))).toBe(3);
  });

  it('reject EmptyError khi nguồn complete rỗng', async () => {
    await expectAsync(firstValueFrom(EMPTY))
      .toBeRejectedWith(jasmine.any(EmptyError));

    await expectAsync(lastValueFrom(EMPTY))
      .toBeRejectedWith(jasmine.any(EmptyError));
  });

  it('dùng defaultValue cho nguồn complete rỗng', async () => {
    expect(
      await firstValueFrom(EMPTY, { defaultValue: 'fallback' })
    ).toBe('fallback');
  });

  it('lastValueFrom trên Subject chỉ resolve sau complete', async () => {
    const source$ = new Subject<number>();
    const result = lastValueFrom(source$);

    source$.next(10);
    source$.next(30);
    source$.complete();

    expect(await result).toBe(30);
  });

  it('take(2) biến pipeline thành nguồn hữu hạn', async () => {
    expect(await lastValueFrom(of(4, 5, 6).pipe(take(2))))
      .toBe(5);
  });
});
~~~

Kiểm thử timeout nên dùng **thời gian ảo** khi thích hợp, ví dụ TestScheduler/marble tests hoặc `fakeAsync`/`tick` khi kiểm thử Angular, thay vì để test chờ nhiều giây thực. Các nhánh cần kiểm chứng thêm:

1. `firstValueFrom` unsubscribe sau giá trị đầu nên không giữ listener/timer.
2. `lastValueFrom` vẫn pending cho đến `complete`, kể cả đã có nhiều `next`.
3. `lastValueFrom` trên luồng có deadline trả giá trị cuối trong cửa sổ hoặc `defaultValue` khi không phát.
4. `timeout` gây reject đúng loại lỗi; `defaultValue` không che mất timeout.
5. Luồng hot phát sự kiện trước khi subscribe không tự phát lại, trừ khi nguồn có chiến lược replay.
6. Trong Angular, component bị hủy phải ngừng tác động phụ và không tiếp tục ghi trạng thái của view đã bị hủy.

Để kiểm thử việc **unsubscribe sau giá trị đầu** một cách độc lập với thời gian, có thể tạo một Observable có hàm teardown:

~~~typescript
import { Observable, firstValueFrom } from 'rxjs';

let released = false;

const source$ = new Observable<number>((subscriber) => {
  subscriber.next(42);

  return () => {
    released = true;
  };
});

const value = await firstValueFrom(source$);

console.log(value);    // 42
console.log(released); // true
~~~

Observable này phát giá trị đồng bộ, `firstValueFrom` nhận 42 và đóng subscription. Hàm teardown được thực hiện dù producer không gọi `complete()`.

## 13. Bài tập tự đối chiếu

Xét năm nguồn độc lập:

~~~typescript
import {
  EMPTY,
  NEVER,
  Subject,
  interval,
  of,
  take,
} from 'rxjs';

const a$ = of(2, 4, 6);
const b$ = EMPTY;
const c$ = NEVER;
const d$ = interval(1000).pipe(take(3));
const e$ = new Subject<number>();
~~~

**Câu hỏi:**

1. `firstValueFrom(a$)` và `lastValueFrom(a$)` trả giá trị nào? Cần đợi `complete` ở trường hợp nào?
2. `firstValueFrom(b$)` và `lastValueFrom(b$)` xảy ra điều gì? Sửa cách gọi để cả hai nhận `0` khi không có giá trị.
3. Khi chạy `firstValueFrom(c$)` và `lastValueFrom(c$)`, vì sao `await` không kết thúc? Bổ sung một điều kiện thời gian để tránh treo.
4. `lastValueFrom(d$)` trả kết quả nào và khi nào? `firstValueFrom(d$)` có phải đợi ba giá trị không?
5. Tạo Promise `lastValueFrom(e$)`, lần lượt phát 5 và 9. Cần làm gì để Promise trả 9?
6. Trong Angular, một ô tìm kiếm phát từ khóa liên tục còn mỗi request HTTP chỉ có một response. Nếu muốn kết quả của từ khóa mới nhất, nên tạo Promise cho mỗi lần nhập hay dùng một pipeline Observable có `switchMap`?

### Đáp án giải thích

1. Với `a$`, kết quả tương ứng là `2` và `6`. `firstValueFrom` không đợi completion; `lastValueFrom` đợi `complete`.
2. Với `b$`, cả hai mặc định reject `EmptyError`. Có thể gọi `firstValueFrom(b$, { defaultValue: 0 })` hoặc `lastValueFrom(b$, { defaultValue: 0 })`.
3. `c$` không phát gì và không complete; cả hai Promise pending. Có thể thêm `timeout({ first: ... })` để chuyển việc chờ vô thời hạn thành một lỗi có thể xử lý. Với `lastValueFrom` trên nguồn phát đều mà không complete, riêng timeout cho giá trị đầu chưa đủ.
4. `d$` phát 0, 1, 2 và `take(3)` complete nên `lastValueFrom` trả 2 sau lần phát thứ ba. `firstValueFrom` trả 0 ngay lần phát đầu và unsubscribe.
5. Gọi `e$.complete()` sau khi phát 9 để `lastValueFrom(e$)` resolve 9.
6. Dùng một pipeline Observable áp dụng `debounceTime`/`distinctUntilChanged`/`switchMap` và tiêu thụ bằng `AsyncPipe` hoặc `toSignal`. Các Promise độc lập không tự hủy request cũ khi từ khóa thay đổi.

## 14. Checklist trước khi đưa vào ứng dụng

- Nguồn phát giá trị nào, có thể **rỗng** không, và lỗi được xử lý ở đâu?
- Nhu cầu là **giá trị đầu tiên thỏa điều kiện** hay **giá trị cuối sau completion**?
- Nếu gọi `lastValueFrom`: **ai phát `complete`**? Khi nào?
- Nếu gọi `firstValueFrom`: điều gì xảy ra nếu **không có `next` nào**?
- Nguồn có thể sống lâu không? Có cần `filter`, `take`, `takeUntil` hoặc `timeout`?
- Nếu component bị hủy hoặc request mới đến, consumer cũ có còn được quyền cập nhật trạng thái không?
- Nếu nhiều màn hình cùng đọc trạng thái, dữ liệu nên nằm ở Signal/service/NgRx Store hay ở một lời gọi Promise nhất thời?
- Kiểm thử đã bao phủ trường hợp rỗng, lỗi, timeout, unsubscribe và cạnh tranh giữa các request chưa?

Điểm quan trọng nhất là **Promise chỉ được giải quyết khi điều kiện đã chọn xảy ra**: `firstValueFrom` chờ lần phát phù hợp đầu tiên, còn `lastValueFrom` chờ toàn bộ nguồn hoàn tất để biết giá trị cuối. Khi điều kiện này không được bảo đảm, phải giới hạn pipeline hoặc duy trì Observable/Signal thay vì ép nó thành Promise.

### Tài liệu tham khảo

- [RxJS — firstValueFrom](https://rxjs.dev/api/index/function/firstValueFrom)
- [RxJS — lastValueFrom](https://rxjs.dev/api/index/function/lastValueFrom)
- [RxJS — timeout](https://rxjs.dev/api/operators/timeout)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [Angular — Making HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Reactive forms](https://angular.dev/guide/forms/reactive-forms)
- [NgRx — Store](https://ngrx.io/guide/store)

