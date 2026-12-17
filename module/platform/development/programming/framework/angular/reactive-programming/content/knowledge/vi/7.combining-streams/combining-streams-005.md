# merge để hợp nhất sự kiện độc lập

Trong một màn hình Angular, cùng một hành động nghiệp vụ có thể bắt nguồn từ nhiều nơi: người dùng nhấn **Làm mới**, bộ đếm thời gian yêu cầu tải lại, hoặc hệ thống phát thông báo có dữ liệu mới. Các nguồn này không nhất thiết chờ nhau. Ta cần gom chúng về một đường xử lý chung, nhưng vẫn giữ được ý nghĩa rằng **mỗi sự kiện đến là một sự kiện riêng**. Toán tử tạo Observable `merge` trong RxJS phục vụ chính nhu cầu đó.

Bài học thuộc chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**, tập trung tổ chức trạng thái và sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm của bài này là hợp nhất **sự kiện độc lập**, không phải ghép nhiều giá trị thành một object hay tự động điều phối HTTP.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chính xác hành vi `merge(a$, b$)` đối với `next`, `error`, `complete` và `unsubscribe`.
2. Dự đoán thứ tự emission khi hợp nhất nguồn đồng bộ, nguồn bất đồng bộ và nguồn hot.
3. Phân biệt `merge` với `concat`, `combineLatest`, `zip`, `forkJoin`, `mergeWith` và `mergeMap`.
4. Hợp nhất các sự kiện có nguồn gốc khác nhau bằng kiểu hợp phân biệt (*discriminated union*) của TypeScript.
5. Tổ chức một feature Angular kết hợp sự kiện làm mới thủ công và lịch tự động, đồng thời hủy request cũ bằng `switchMap`.
6. Kiểm thử thứ tự phát, quy tắc hoàn tất, lỗi và việc chia sẻ subscription.

## 1. merge hợp nhất điều gì?

`merge` nhận nhiều Observable làm đầu vào, **subscribe tới các nguồn** và phát ra từng thông báo `next` của chúng trên **một Observable kết quả**. Nó không chờ các nguồn có đủ dữ liệu, không tạo cặp giá trị và không mặc định gán độ ưu tiên cho nguồn nào.

~~~mermaid
flowchart LR
    A["Nút Làm mới: click$"] --> M["merge(click$, timer$, socket$)"]
    T["Đồng hồ: timer$"] --> M
    S["Thông báo server: socket$"] --> M
    M --> E["Luồng sự kiện hợp nhất"]
    E --> H["Một pipeline xử lý"]
    H --> ST[("Trạng thái giao diện")]
    ST -. "Template đọc" .-> UI["Angular UI"]
~~~

Với một sự kiện phát ra từ bất kỳ nguồn nào, `merge` **chuyển tiếp sự kiện đó xuống subscriber**. Nó không tự debounce, không tự loại trùng, không giới hạn tốc độ và cũng không bảo đảm các tác vụ phát sinh từ sự kiện trước đã xong trước khi sự kiện sau tới.

Giả sử hai nguồn có dòng thời gian sau (các khoảng cách minh họa, không phải thời gian thực):

~~~text
Nguồn A:  --a1-------a2----------|
Nguồn B:  -----b1---------b2-----|
merge:    --a1--b1---a2---b2-----|
~~~

Mỗi `a1`, `a2`, `b1`, `b2` đi qua **riêng lẻ**. Khác với `combineLatest`, `merge` không chờ `A` và `B` cùng có giá trị để tạo một tuple.

### Hợp đồng thông báo cơ bản

| Tình huống | Hành vi của `merge` |
| --- | --- |
| Một nguồn phát `next(x)` | Observable kết quả phát `next(x)` |
| Nhiều nguồn phát gần nhau | Các giá trị được chuyển tiếp theo thứ tự nguồn thực tế phát tới; không có cơ chế sắp xếp theo timestamp |
| Một nguồn hoàn tất sớm | Luồng kết quả **chưa hoàn tất** nếu còn nguồn khác đang hoạt động |
| **Tất cả** nguồn hoàn tất | Luồng kết quả phát `complete` |
| Một nguồn phát `error` chưa được xử lý | Luồng kết quả phát `error`, đóng kết quả và unsubscribe các nhánh còn lại |
| Subscriber hủy luồng kết quả | Các đăng ký nguồn do lần subscribe đó sở hữu cũng được hủy |

Điều quan trọng: quy tắc trên mô tả **một lần subscribe vào Observable kết quả**. Nếu nhiều nơi subscribe vào `merge` của các nguồn cold mà không chia sẻ, mỗi nơi có thể khởi chạy **một bộ subscription vào tất cả nguồn**.

## 2. Nguồn đồng bộ: merge không bắt buộc phát xen kẽ

Đôi khi người học hình dung `merge` sẽ lấy lần lượt một phần tử của A, một phần tử của B. Điều đó **không đúng** với nguồn đồng bộ.

~~~typescript
import { defer, merge, of } from 'rxjs';

const left$ = defer(() => {
  console.log('subscribe A');
  return of('A1', 'A2');
});

const right$ = defer(() => {
  console.log('subscribe B');
  return of('B1', 'B2');
});

console.log('trước merge.subscribe');

merge(left$, right$).subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('complete')
});

console.log('sau merge.subscribe');
~~~

**Thứ tự log của ví dụ đồng bộ này:**

~~~text
trước merge.subscribe
subscribe A
next A1
next A2
subscribe B
next B1
next B2
complete
sau merge.subscribe
~~~

Vì `of('A1', 'A2')` phát đồng bộ và hoàn tất ngay, lần subscribe vào A có thể phát cả hai giá trị trước khi `merge` tiếp tục đăng ký vào B. `merge` không tự tạo cơ chế luân phiên giữa hai Observable. Nếu nguồn phát theo lịch riêng, các emission mới có thể đan xen tùy thời điểm.

**Không suy ra rằng A luôn có ưu tiên hơn B.** Log trên do **thứ tự đăng ký và tính đồng bộ của nguồn cụ thể**. Khi dữ liệu đến qua HTTP, WebSocket hoặc timer, thứ tự thực tế phụ thuộc vào thời điểm phát; không được dùng `merge` để xác lập ưu tiên nghiệp vụ.

## 3. Nguồn sự kiện hot: ai phát trước thì được xử lý trước

Ví dụ có hai `Subject`: một nguồn phát thao tác từ người dùng, một nguồn phát thông báo từ server. Cả hai là nguồn sự kiện độc lập, không nhất thiết có cùng cấu trúc.

~~~typescript
import { merge, Subject, map } from 'rxjs';

const button$ = new Subject<void>();
const socket$ = new Subject<string>();

const event$ = merge(
  button$.pipe(map(() => ({ kind: 'manual' as const }))),
  socket$.pipe(map(message => ({
    kind: 'server' as const,
    message
  })))
);

const subscription = event$.subscribe(event => {
  if (event.kind === 'manual') {
    console.log('MANUAL');
  } else {
    console.log('SERVER', event.message);
  }
});

socket$.next('course-updated');
button$.next();
socket$.next('course-deleted');

subscription.unsubscribe();
button$.next(); // Không còn subscriber nào qua subscription này.
~~~

Kết quả:

~~~text
SERVER course-updated
MANUAL
SERVER course-deleted
~~~

`merge` **giữ nguyên thứ tự gọi `next`** trong ví dụ đồng bộ trên. Nếu thao tác nhập tay đến trong khi server đang gửi sự kiện theo lịch bất đồng bộ, thứ tự sẽ phản ánh lịch nhận thực tế, không phải thứ tự đặt các Observable trong đối số của `merge`.

### Dòng thời gian của hai nguồn

~~~mermaid
sequenceDiagram
    participant U as Button Subject
    participant S as Server Subject
    participant M as merge
    participant H as Subscriber
    S->>M: server: course-updated
    M->>H: server: course-updated
    U->>M: manual
    M->>H: manual
    S->>M: server: course-deleted
    M->>H: server: course-deleted
~~~

Vì `Subject` thuần **không lưu lịch sử**, subscriber đăng ký sau một sự kiện sẽ không nhận lại sự kiện đó. `merge` cũng không biến `Subject` thành cơ chế replay; nếu cần nhớ dữ liệu hiện tại, hãy thiết kế state riêng hoặc nguồn có hợp đồng replay rõ ràng.

## 4. Hợp nhất nhiều loại sự kiện mà không mất kiểu dữ liệu

Khi hai nguồn có cùng kiểu `string` nhưng mang ý nghĩa khác nhau, code khó biết chuỗi nào là “nhấn làm mới” và chuỗi nào là “thông báo server”. Cách an toàn hơn là chuẩn hóa từng nguồn thành **event có trường phân biệt** trước khi `merge`.

~~~typescript
import { merge, Subject, map } from 'rxjs';

type CourseEvent =
  | { type: 'manual-refresh' }
  | { type: 'server-updated'; courseId: number; version: number }
  | { type: 'route-changed'; category: string };

const refreshClick$ = new Subject<void>();
const serverUpdate$ = new Subject<{
  courseId: number;
  version: number;
}>();
const routeCategory$ = new Subject<string>();

const events$ = merge(
  refreshClick$.pipe(
    map((): CourseEvent => ({ type: 'manual-refresh' }))
  ),
  serverUpdate$.pipe(
    map(({ courseId, version }): CourseEvent => ({
      type: 'server-updated', courseId, version
    }))
  ),
  routeCategory$.pipe(
    map((category): CourseEvent => ({
      type: 'route-changed', category
    }))
  )
);

events$.subscribe(event => {
  switch (event.type) {
    case 'manual-refresh':
      console.log('Người dùng yêu cầu làm mới');
      break;
    case 'server-updated':
      console.log('Khóa học', event.courseId, 'version', event.version);
      break;
    case 'route-changed':
      console.log('Danh mục', event.category);
      break;
  }
});
~~~

Lợi ích của `type`: TypeScript thu hẹp kiểu trong từng nhánh. Bạn không phải đoán ý nghĩa sự kiện từ việc “giá trị nào vừa tới”. Thêm sự kiện mới cũng không cần sửa cơ chế hợp nhất; chỉ cần chuẩn hóa nguồn mới vào cùng kiểu và cập nhật các nơi xử lý.

**Một sự kiện không phải toàn bộ trạng thái.** Nếu muốn dựng state từ các event, dùng reducer thuần (ví dụ `scan`) hoặc dispatch action vào NgRx Store. Đừng gán ngẫu nhiên từng event thành state cuối cùng nếu các loại event khác nhau mang lượng thông tin khác nhau.

### Ví dụ reducer thuần cho sự kiện cộng số

~~~typescript
import { merge, Subject, map, scan, startWith } from 'rxjs';

const click$ = new Subject<void>();
const externalDelta$ = new Subject<number>();

const increment$ = merge(
  click$.pipe(map(() => 1)),
  externalDelta$
);

const total$ = increment$.pipe(
  scan((total, delta) => total + delta, 0),
  startWith(0)
);

total$.subscribe(total => console.log('Tổng', total));

click$.next();        // Tổng 1
externalDelta$.next(3); // Tổng 4
click$.next();        // Tổng 5
~~~

Kết quả bắt đầu bằng `Tổng 0` (từ `startWith(0)`), rồi `Tổng 1`, `Tổng 4`, `Tổng 5`. Lưu ý `scan` giữ accumulator **trên từng subscription**; nếu nhiều người subscribe vào `total$` không được chia sẻ, họ có thể có lịch state khác nhau với nguồn hot và thời điểm đăng ký khác nhau. Với state dùng chung, chọn **một chủ sở hữu state** và cơ chế multicast phù hợp.

## 5. merge khác gì các toán tử kết hợp luồng khác?

Một bài toán có “hai Observable” chưa đủ để chọn toán tử. Hỏi trước: bạn cần **mỗi sự kiện**, **một tổ hợp giá trị mới nhất**, **cặp theo vị trí**, hay **kết quả cuối khi tất cả hoàn tất**?

| Toán tử | Khi nào phát? | Hình dạng đầu ra | Phù hợp |
| --- | --- | --- | --- |
| `merge(a$, b$)` | Mỗi khi **bất kỳ nguồn** phát | Giá trị từ chính nguồn vừa phát | Hợp nhất click, timer, thông báo |
| `concat(a$, b$)` | Xử lý A rồi mới subscribe B sau khi A complete | Từng giá trị của A, sau đó B | Tuần tự hóa các luồng hoàn tất |
| `combineLatest([a$, b$])` | Sau khi cả hai có ít nhất một giá trị, phát khi một bên thay đổi | Tuple `[latestA, latestB]` | Kết hợp bộ lọc và trang hiện tại |
| `zip(a$, b$)` | Khi có đủ một giá trị chưa ghép từ **mỗi** nguồn | Tuple ghép theo thứ tự emission | Ghép các cặp dữ liệu có quan hệ |
| `forkJoin([a$, b$])` | Khi mọi nguồn hoàn tất và mỗi nguồn có kết quả thích hợp | Tuple các giá trị cuối | Chờ nhiều HTTP độc lập cùng hoàn thành |
| `race(a$, b$)` | Nguồn đầu tiên phát thông báo thắng; các nguồn còn lại bị hủy | Giá trị từ nguồn thắng | Chọn nguồn phản hồi đầu |

Ví dụ khác biệt trực tiếp:

~~~typescript
import { combineLatest, merge, of } from 'rxjs';

merge(of('A1', 'A2'), of('B1')).subscribe(console.log);
// A1
// A2
// B1

combineLatest([
  of('A1', 'A2'),
  of('B1')
]).subscribe(console.log);
// ['A2', 'B1']
~~~

Với `combineLatest` ở ví dụ đồng bộ, A phát hết trước khi B phát, nên tuple đầu tiên chứa **giá trị cuối cùng của A** và giá trị B. Trong ứng dụng, đừng dùng `merge(keyword$, page$)` nếu muốn một request có đủ cả `keyword` lẫn `page`; sử dụng `combineLatest` hoặc Signal `computed` để xây một tổ hợp đầu vào có ý nghĩa.

### merge, mergeWith và mergeMap

- `merge(a$, b$)` là **hàm tạo Observable** hợp nhất các đầu vào.
- `a$.pipe(mergeWith(b$))` là **toán tử trong pipe** diễn đạt ý định tương đương cho hai nguồn.
- `mergeMap(project)` là **toán tử ánh xạ mỗi giá trị sang một Observable bên trong** và hợp nhất các Observable nội bộ đó, có thể cho nhiều tác vụ chồng lấp.

~~~typescript
import { merge, mergeWith, of } from 'rxjs';

const a$ = of('A');
const b$ = of('B');

merge(a$, b$).subscribe(console.log); // A, B
a$.pipe(mergeWith(b$)).subscribe(console.log); // A, B
~~~

`merge` **không tự gọi HTTP cho từng sự kiện**. Việc gọi API đến từ toán tử biến đổi cao hơn như `switchMap`, `concatMap`, `mergeMap` hoặc callback có side effect mà bạn thêm vào pipeline.

## 6. Quy tắc hoàn tất, lỗi và hủy đăng ký

### Một nguồn complete không khiến toàn bộ merge complete

~~~typescript
import { merge, of, Subject } from 'rxjs';

const ongoing$ = new Subject<number>();

merge(of(1), ongoing$).subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('merge complete')
});

ongoing$.next(2);
ongoing$.complete();
~~~

Kết quả:

~~~text
next 1
next 2
merge complete
~~~

`of(1)` đã complete sớm, nhưng kết quả đợi tới khi `ongoing$` hoàn tất. Nếu một nguồn không bao giờ complete (ví dụ một chuỗi sự kiện DOM), `merge` cũng thường không tự complete; cần quản lý vòng đời khi subscriber không còn cần dữ liệu.

### Một nguồn error chưa được bắt sẽ kết thúc tất cả

~~~typescript
import { merge, Subject } from 'rxjs';

const clicks$ = new Subject<string>();
const server$ = new Subject<string>();

merge(clicks$, server$).subscribe({
  next: value => console.log('next', value),
  error: error => console.log('error', error.message),
  complete: () => console.log('complete')
});

clicks$.next('click-1');
server$.error(new Error('Mất kết nối'));
clicks$.next('click-2'); // Không còn tới subscriber merge.
~~~

Kết quả:

~~~text
next click-1
error Mất kết nối
~~~

Sau `error`, subscription của luồng kết quả bị đóng; `click-2` không đến. Nếu lỗi mạng chỉ xảy ra ở một nhánh có thể phục hồi, hãy xử lý **ngay trong nhánh đó**, trước khi đưa vào `merge`:

~~~typescript
import { catchError, EMPTY, merge, Subject } from 'rxjs';

const userEvents$ = new Subject<string>();
const serverEvents$ = new Subject<string>();

const safeServer$ = serverEvents$.pipe(
  catchError(error => {
    console.error('Nguồn server lỗi', error);
    return EMPTY;
  })
);

const events$ = merge(userEvents$, safeServer$);
~~~

`EMPTY` kết thúc riêng nhánh server; các sự kiện người dùng từ `userEvents$` vẫn được xử lý. Tuy nhiên, nhánh server **không tự kết nối lại** sau khi `EMPTY` được phát. Nếu cần reconnect, phải bổ sung chính sách retry/recreate nguồn phù hợp thay vì giả định `merge` tự làm điều đó.

### Hủy đúng phạm vi subscription

Khi subscription vào `merge` được `unsubscribe`, các subscription upstream tương ứng cũng bị hủy. Điều đó có thể dọn listener, timer hoặc HTTP client đang hoạt động, nhưng **không chứng minh server đã dừng xử lý yêu cầu**. Nếu hai nơi subscribe độc lập vào cùng một `merge` cold, hủy một nơi không có nghĩa nơi kia cũng bị hủy.

Trong Angular, ưu tiên `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` phù hợp với vòng đời. Với luồng chia sẻ bằng `shareReplay({ bufferSize: 1, refCount: true })`, upstream chỉ bị unsubscribe khi số subscriber giảm về 0 trước khi upstream hoàn tất theo hợp đồng của toán tử.

## 7. merge là hợp nhất sự kiện, không phải chính sách xử lý đồng thời

Giả sử người dùng nhấn làm mới, rồi 20 ms sau timer cũng yêu cầu làm mới. `merge` chuyển tiếp **cả hai sự kiện**; cách giải quyết khi tác vụ HTTP trước chưa xong là một quyết định *sau merge*.

| Toán tử xử lý sự kiện sau `merge` | Khi sự kiện mới đến lúc tác vụ cũ còn chạy | Hợp với tình huống |
| --- | --- | --- |
| `switchMap` | Unsubscribe tác vụ cũ, chuyển sang tác vụ mới | Chỉ cần dữ liệu mới nhất: tìm kiếm, làm mới danh sách |
| `concatMap` | Đưa tác vụ mới vào hàng đợi, đợi tác vụ trước hoàn tất | Mọi lệnh phải xử lý tuần tự |
| `exhaustMap` | Bỏ qua sự kiện mới khi tác vụ hiện tại chưa xong | Chống gửi lặp form khi đang xử lý |
| `mergeMap` | Chạy nhiều tác vụ cùng lúc; kết quả có thể về khác thứ tự | Công việc song song độc lập, không cạnh tranh state |

~~~mermaid
flowchart TD
    A["click$"] --> M["merge"]
    B["timer$"] --> M
    M --> P{"Chính sách nghiệp vụ?"}
    P --> S["switchMap: chỉ yêu cầu mới nhất"]
    P --> C["concatMap: xếp hàng"]
    P --> X["exhaustMap: bỏ trong lúc bận"]
    P --> G["mergeMap: chạy song song"]
~~~

**Không thể thay `switchMap` bằng `merge` để tự động hủy HTTP cũ.** Nếu dùng `mergeMap` trả kết quả từ API, một request chậm có thể trả về sau request mới và ghi đè giao diện. Nếu các tác vụ có side effect trên server, ngay cả `switchMap` cũng chỉ kiểm soát subscription ở client, không bảo đảm tác vụ server đã bị hoàn tác.

### Thứ tự, tốc độ và dữ liệu trùng

`merge` không sắp xếp sự kiện theo thời gian gửi từ các hệ thống bên ngoài. Nếu cần thứ tự domain như `version 101` trước `version 102`, phải áp dụng sequence/version hoặc cơ chế xử lý nhất quán ở điểm cập nhật state. Khi nhiều nguồn có tần suất lớn, thêm chính sách `throttleTime`, `auditTime`, `bufferTime`, giới hạn concurrency hoặc queue phù hợp; đừng coi `merge` là cơ chế backpressure.

`merge` cũng không loại trùng. Nếu timer và nút cùng phát yêu cầu trong một khoảnh khắc, có thể tạo hai lượt xử lý; chỉ đưa `distinctUntilChanged` sau `merge` nếu xác định rõ tiêu chí so sánh. Hai sự kiện cùng `kind` chưa chắc là trùng về nghĩa nghiệp vụ.

## 8. Ví dụ Angular hoàn chỉnh: tải danh sách từ hai nguồn kích hoạt

**Yêu cầu nghiệp vụ:** màn hình khóa học tải danh sách khi mở, tự làm mới mỗi 60 giây và cho phép nhấn nút **Làm mới** bất cứ lúc nào. Nếu lần tải mới bắt đầu khi HTTP cũ còn chạy, UI chỉ chấp nhận kết quả của lần mới nhất. Trạng thái hiển thị gồm `loading`, `success` và `error`; lỗi ở một lần tải không làm chết khả năng tải lại về sau.

Ta dùng:

- `Subject<void>` làm sự kiện nhấn nút (không có state cần replay).
- `timer(0, 60_000)` làm nguồn lịch tự động, phát lần đầu vào lượt scheduling ban đầu rồi theo chu kỳ 60 giây.
- `merge` làm **một luồng trigger**; mỗi trigger giữ trường `kind` để biết nguyên nhân.
- `switchMap` hủy nhánh request cũ khi trigger mới đến.
- `shareReplay` chia sẻ pipeline khi nhiều subscriber cùng đọc `state$`.
- `AsyncPipe` gắn subscription với vòng đời template.

### Component TypeScript

~~~typescript
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import {
  catchError, concat, map, merge, of, shareReplay,
  Subject, switchMap, timer
} from 'rxjs';

interface Course {
  id: number;
  title: string;
}

type ReloadEvent =
  | { kind: 'manual' }
  | { kind: 'timer'; tick: number };

type LoadState =
  | { kind: 'loading'; reason: ReloadEvent['kind'] }
  | { kind: 'success'; items: readonly Course[] }
  | { kind: 'error'; message: string };

@Component({
  selector: 'app-course-list',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="reload()">
      Làm mới
    </button>

    @if (state$ | async; as state) {
      @switch (state.kind) {
        @case ('loading') {
          <p role="status">
            Đang tải ({{ state.reason }})...
          </p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('success') {
          <ul>
            @for (course of state.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Chưa có khóa học.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CourseListComponent {
  private readonly http = inject(HttpClient);
  private readonly manualReload$ = new Subject<void>();

  private readonly reloadEvent$ = merge(
    this.manualReload$.pipe(
      map((): ReloadEvent => ({ kind: 'manual' }))
    ),
    timer(0, 60_000).pipe(
      map((tick): ReloadEvent => ({ kind: 'timer', tick }))
    )
  );

  readonly state$ = this.reloadEvent$.pipe(
    switchMap(trigger =>
      concat(
        of<LoadState>({
          kind: 'loading',
          reason: trigger.kind
        }),
        this.http.get<readonly Course[]>('/api/courses').pipe(
          map((items): LoadState => ({
            kind: 'success',
            items
          })),
          catchError(() => of<LoadState>({
            kind: 'error',
            message: 'Tải danh sách thất bại. Hãy làm mới lại.'
          }))
        )
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  reload(): void {
    this.manualReload$.next();
  }
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()`, và endpoint `/api/courses` trả về danh sách khóa học. Ở ứng dụng có SSR hoặc tính năng chạy nền, cần quyết định rõ **lịch tự tải nào chỉ nên hoạt động ở client** và thời điểm dừng lịch; ví dụ này minh họa mô hình subscription trong component.

### Đường đi từ event đến giao diện

~~~mermaid
flowchart TD
    BUTTON["Người dùng nhấn Làm mới"] --> SB["manualReload$: next()"]
    CLOCK["timer: 0 và mỗi 60 giây"] --> TM["ReloadEvent: timer"]
    SB --> MA["ReloadEvent: manual"]
    MA --> MERGE["merge: mỗi trigger đi qua"]
    TM --> MERGE
    MERGE --> SM["switchMap: hủy HTTP cũ"]
    SM --> LO["Phát loading"]
    LO --> HTTP["HTTP GET /api/courses"]
    HTTP -->|Thành công| OK["success(items)"]
    HTTP -->|Lỗi đã catch| ER["error(message)"]
    LO --> SH["shareReplay(1)"]
    OK --> SH
    ER --> SH
    SH --> VIEW["AsyncPipe → Template → Giao diện"]
~~~

### Đọc theo bốn tình huống

1. **Mở màn hình:** `AsyncPipe` subscribe `state$`; timer bắt đầu phát sự kiện tick đầu, `switchMap` phát `loading` và gọi HTTP. `timer(0, ...)` được lên lịch, không khẳng định emission xảy ra đồng bộ trong constructor.
2. **Nhấn Làm mới khi HTTP cũ còn chạy:** `manualReload$` phát event, `merge` chuyển tiếp ngay; `switchMap` unsubscribe nhánh cũ và bắt đầu request mới. Nếu HTTP cũ trả sau đó, kết quả cũ không cập nhật `state$` qua subscription đã bị hủy.
3. **HTTP trả lỗi:** `catchError` ở nhánh request đổi lỗi thành `{kind:'error'}`. Lần nhấn Làm mới tiếp theo vẫn có thể phát trigger và gọi HTTP mới.
4. **Rời màn hình:** `AsyncPipe` unsubscribe; vì `shareReplay` có `refCount: true`, khi không còn subscriber, pipeline sẽ ngừng đăng ký các nguồn đang dùng, bao gồm timer và request chưa hoàn tất.

**Điều không làm:** `merge` không tự giới hạn số lần gửi request. Trong trường hợp timer và click phát gần nhau, vẫn có thể bắt đầu rồi hủy nhanh một HTTP. Nếu điều đó gây tốn tải, có thể thêm chính sách gộp trigger hoặc không nhận click khi đang tải, nhưng phải phù hợp nghiệp vụ và có kiểm thử. Một request client được hủy không đồng nghĩa tác vụ trên server được hoàn tác.

### Nếu cùng dữ liệu được đọc bằng Signal

`toSignal(state$, { initialValue: ... })` là lựa chọn khi component cần giao diện Signal. Tuy nhiên mỗi lần gọi `toSignal` tạo subscription vào Observable truyền vào; hãy tạo **một Signal dùng chung trong đúng ngữ cảnh**, không gọi `toSignal` lặp lại từ template. Khi nguồn đã dùng `shareReplay` và các subscriber đang hoạt động, chúng chia sẻ request; nếu dữ liệu chỉ thuộc component và không cần Observable ở template, việc tạo một Signal kết quả rồi đọc từ nhiều nơi cũng là phương án hợp lý.

Với NgRx, component có thể dispatch các action như `refreshRequested({source:'manual'})` hoặc `refreshRequested({source:'timer'})`. Effect lắng nghe action hợp nhất và chọn `switchMap` hoặc toán tử phù hợp, rồi dispatch action thành công/thất bại. Reducer cập nhật Store; `merge` không thay thế reducer, selector hay quyết định quyền ghi state.

## 9. Lưu ý về chia sẻ nguồn và khởi tạo state

Một điểm dễ nhầm là **nhiều subscriber vào Observable đã được tạo bằng merge**:

~~~typescript
import { defer, merge, of } from 'rxjs';

let starts = 0;
const cold$ = defer(() => {
  starts++;
  return of('startup ' + starts);
});

const merged$ = merge(cold$, of('static'));

merged$.subscribe(value => console.log('A:', value));
merged$.subscribe(value => console.log('B:', value));
~~~

Kết quả:

~~~text
A: startup 1
A: static
B: startup 2
B: static
~~~

Mỗi subscriber chạy một lần **merge cold** riêng, nên `starts` tăng hai lần. `merge` không multicast theo mặc định. Khi cần chia sẻ, dùng service sở hữu source, `share`/`shareReplay` hoặc một store được thiết kế phù hợp. Cần phân biệt **sự kiện** với **state**: `shareReplay(1)` có thể làm subscriber muộn nhận lại *event* cuối, dẫn tới việc xử lý lặp thao tác; với action một lần, thường không muốn replay tùy tiện.

Tương tự, nếu muốn một UI có state ban đầu trước khi event đầu tiên đến, dùng `startWith` hoặc nguồn state có seed phù hợp. `merge` không tự thêm emission khởi tạo:

~~~typescript
import { map, merge, Subject, scan, startWith } from 'rxjs';

const plus$ = new Subject<number>();
const minus$ = new Subject<number>();

const balance$ = merge(
  plus$,
  minus$.pipe(map(amount => -amount))
).pipe(
  scan((balance, change) => balance + change, 0),
  startWith(0)
);
~~~

Ở đây `startWith(0)` chỉ tạo state ban đầu cho **mỗi subscription**. Nếu cần một số dư dùng chung thật sự qua nhiều subscriber với yêu cầu cập nhật nhất quán, hãy giữ state ở chủ sở hữu duy nhất (Signal, store/service hoặc NgRx) thay vì hy vọng mọi subscription vào `scan` có cùng lịch.

## 10. Kiểm thử merge và dòng thời gian

### 10.1. Test sự kiện đồng bộ

~~~typescript
import { merge, Subject } from 'rxjs';

describe('merge độc lập', () => {
  it('chuyển tiếp mỗi sự kiện từ đúng nguồn', () => {
    const click$ = new Subject<string>();
    const socket$ = new Subject<string>();
    const events: string[] = [];

    const sub = merge(click$, socket$).subscribe(value => {
      events.push(value);
    });

    socket$.next('S1');
    click$.next('C1');
    socket$.next('S2');

    expect(events).toEqual(['S1', 'C1', 'S2']);
    sub.unsubscribe();
  });

  it('chỉ complete khi cả hai nguồn hoàn tất', () => {
    const a$ = new Subject<number>();
    const b$ = new Subject<number>();
    let completed = false;

    merge(a$, b$).subscribe({
      complete: () => { completed = true; }
    });

    a$.complete();
    expect(completed).toBe(false);
    b$.complete();
    expect(completed).toBe(true);
  });
});
~~~

### 10.2. Marble test: giữ nguyên mốc thời gian của các nguồn

Với `TestScheduler`, ta biểu diễn emission bằng vị trí ký tự trong marble string, không dùng thời gian mạng thực:

~~~typescript
import { merge } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('merge timeline', () => {
  it('xen các sự kiện theo thời điểm phát', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable }) => {
      const manual$ = hot('--m------m----|', { m: 'MANUAL' });
      const server$ = hot('-----s-----s--|', { s: 'SERVER' });

      const events$ = merge(manual$, server$);

      expectObservable(events$).toBe('--m--s---m-s--|', {
        m: 'MANUAL',
        s: 'SERVER'
      });
    });
  });
});
~~~

Trong ví dụ này, `manual$` phát ở frame 2 và 9, còn `server$` phát ở frame 5 và 11; `merge` giữ các emission đó ở các frame tương ứng, hoàn tất ở frame 14 khi **cả hai nguồn** đều đã complete. Nếu hai Observable phát cùng frame, thứ tự callback có thể phụ thuộc thứ tự đăng ký/scheduling; đừng biến cách sắp xếp nội bộ thành cam kết thứ tự nghiệp vụ.

### 10.3. Kịch bản kiểm thử cho component Angular

| Kịch bản | Kích thích | Điều cần kiểm tra |
| --- | --- | --- |
| Mở màn hình | `AsyncPipe` bắt đầu đăng ký | Tick đầu kích hoạt một request tải dữ liệu |
| Nhấn nút | Gọi `reload()` | Có trigger thủ công và request tương ứng |
| Hai trigger liên tiếp | Timer đang tải, sau đó nhấn nút | Request cũ bị unsubscribe; kết quả cũ không ghi đè mới |
| Request thành công | Mock HTTP trả danh sách | State `success` chứa đúng danh sách |
| Request lỗi | Mock HTTP phát lỗi | State `error`; nhấn lại vẫn tải được |
| Hai subscriber | Cùng theo dõi `state$` | `shareReplay` ngăn tạo hai request upstream đồng thời |
| Rời màn hình | Phá hủy view | Timer/subscription gắn với component được dọn |
| Một nguồn hoàn tất | Dừng chỉ một nguồn trong ví dụ kiểm thử | Merge còn sống nếu nguồn kia chưa hoàn tất |

Có thể dùng `HttpTestingController` và `fakeAsync/tick` ở lớp Angular để quan sát request khi timer phát, và kiểm tra cờ `cancelled` khi request cũ được hủy. Không dựa vào việc request trên mạng thật nhanh hay chậm để khẳng định hành vi `switchMap`.

## 11. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`merge` chờ A và B cùng có giá trị.” | `merge` phát **mỗi** giá trị khi một nguồn phát; `combineLatest` mới kết hợp các giá trị hiện có. |
| “`merge` luôn luân phiên A rồi B.” | Nguồn đồng bộ có thể phát hết A trước B; nguồn async đan xen theo thời điểm. |
| “Một nguồn complete là merge complete.” | Chỉ complete khi **tất cả** nguồn hoàn tất. |
| “Một nguồn lỗi thì các nguồn còn lại vẫn tiếp tục như cũ.” | Lỗi chưa được bắt chấm dứt merge; cần xử lý lỗi trong nhánh nếu muốn cô lập. |
| “Hợp nhất hai HTTP request làm chúng chỉ còn một request.” | `merge` không chia sẻ/khử trùng; mỗi nguồn vẫn có thể gọi HTTP. |
| “`merge` tự hủy request trước khi trigger mới đến.” | Cần `switchMap` hoặc chính sách khác sau merge. |
| “Thứ tự tham số merge quyết định ưu tiên sự kiện.” | Không có bảo đảm ưu tiên bất đồng bộ theo thứ tự đối số. |
| “merge và mergeMap là một.” | `mergeMap` tạo inner Observable từ mỗi emission rồi hợp nhất các inner. |
| “Gọi shareReplay trên event stream luôn an toàn.” | Replay sự kiện có thể làm subscriber muộn xử lý lặp một command. |
| “Có nhiều người subscribe thì merge tự multicast.” | Các subscription cold có thể khởi động nguồn riêng nếu chưa có `share`/store. |

## 12. Bài tập thực hành: ba nguồn yêu cầu đồng bộ

**Tình huống:** một màn hình quản lý khóa học có ba nguồn yêu cầu cập nhật:

- Người dùng nhấn **Tải lại**: `manual$` phát `{ kind: 'manual' }`.
- Đồng hồ 30 giây: `clock$` phát `{ kind: 'clock', tick }`.
- Hệ thống thông báo thay đổi khóa học: `changes$` phát `{ kind: 'server', courseId }`.

Chức năng cần hiển thị kết quả tải **mới nhất**. Khi một sự kiện mới đến trong lúc request cũ đang chạy, kết quả request cũ không được hiển thị. Lỗi ở một lần gọi API không làm chết việc làm mới tiếp theo. Hai component cùng xem danh sách nhưng không được tạo hai HTTP request riêng cho cùng một lượt tải.

### Yêu cầu

1. Vẽ sơ đồ từ ba nguồn tới `merge`, bước chọn chính sách HTTP, state và template.
2. Viết kiểu hợp TypeScript giữ nguyên nguồn gốc của từng sự kiện.
3. Chọn `switchMap`, `concatMap`, `exhaustMap` hay `mergeMap` sau `merge`; giải thích dựa trên yêu cầu “chỉ mới nhất”.
4. Giải thích vì sao một giá trị từ `changes$` không cần chờ `clock$` có emission.
5. Dự đoán hành vi khi `clock$` phát lúc request thủ công còn chạy, và khi cả hai component rời màn hình.
6. Đề xuất ít nhất bốn kịch bản kiểm thử, bao gồm lỗi API và phản hồi cũ đến muộn.

### Gợi ý tự đối chiếu

Một thiết kế hợp lệ:

~~~typescript
import {
  catchError, concat, map, merge, of, shareReplay, switchMap
} from 'rxjs';

type ReloadEvent =
  | { kind: 'manual' }
  | { kind: 'clock'; tick: number }
  | { kind: 'server'; courseId: number };

const reload$ = merge(
  manual$,
  clock$,
  changes$
);

const state$ = reload$.pipe(
  switchMap(trigger =>
    concat(
      of({ kind: 'loading' as const, source: trigger.kind }),
      api.loadCourses().pipe(
        map(items => ({ kind: 'success' as const, items })),
        catchError(() => of({
          kind: 'error' as const,
          message: 'Không tải được dữ liệu'
        }))
      )
    )
  ),
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Đoạn mã giả định `manual$`, `clock$`, `changes$` là các Observable đã được tạo với đúng kiểu `ReloadEvent`, và `api.loadCourses()` trả về Observable kết quả. Nếu các nguồn ban đầu có kiểu khác, phải dùng `map` để chuẩn hóa chúng trước khi đưa vào `merge`. Trong RxJS 7, có thể để TypeScript suy ra kiểu hợp từ các nguồn đã chuẩn hóa thay vì bắt buộc truyền type argument vào `merge`.

Vì `switchMap` nhận **từng trigger** của `merge`, nó dừng nhánh cũ trước khi xử lý trigger mới. `shareReplay` chia sẻ pipeline khi cả hai component cùng đăng ký; `refCount` giúp ngắt upstream khi không còn subscriber. Để kiểm thử, kiểm tra cả thứ tự state và việc HTTP cũ bị hủy, không chỉ đếm số lần `merge` phát event.

## Tổng kết

`merge` hợp nhất các luồng **sự kiện độc lập** thành một dòng `next` chung mà không chờ đủ giá trị từ tất cả nguồn. Nó giữ mỗi emission theo lịch phát, chỉ hoàn tất khi mọi nguồn hoàn tất và bị kết thúc nếu một nguồn phát lỗi chưa được xử lý. Trong Angular, `merge` đặc biệt hữu ích để hợp nhất click, timer, router event hoặc thông báo server; **chính sách chạy tác vụ, hủy request cũ và cập nhật state** phải được thiết kế ở những bước tiếp theo như `switchMap`, reducer hoặc NgRx Effect. Hiểu ranh giới đó giúp xây luồng phản ứng dễ kiểm thử, không nhầm hợp nhất sự kiện với ghép trạng thái hoặc kiểm soát concurrency.
