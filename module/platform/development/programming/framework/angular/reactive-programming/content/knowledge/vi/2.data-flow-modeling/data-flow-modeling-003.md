# Phân biệt nguồn hot với cold và thời điểm công việc được thực thi

Trong **ANGULAR_REACTIVE_PROGRAMMING**, một ứng dụng Angular thường kết hợp trạng thái đồng bộ từ **Signals**, sự kiện và tác vụ bất đồng bộ từ **RxJS**, cùng trạng thái dùng chung qua **NgRx**. Hiểu *hot* và *cold* giúp trả lời ba câu hỏi thiết kế quan trọng: **Ai tạo ra dữ liệu? Khi nào công việc thực sự bắt đầu? Nhiều nơi đăng ký có dùng chung một công việc hay không?** Đây là cơ sở để tránh gọi HTTP trùng, kiểm soát đăng ký và hủy yêu cầu cũ, cũng như kiểm thử chuyển đổi trạng thái.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt một `Observable` *cold* với luồng *hot* theo quan hệ giữa **producer** (nơi phát dữ liệu) và **subscriber** (nơi nhận dữ liệu).
2. Dự đoán thời điểm khởi chạy producer, thời điểm nhận giá trị và hành vi của subscriber đến muộn.
3. Giải thích sự khác nhau giữa `share()`, `shareReplay()`, `Subject`, `BehaviorSubject` và nguồn HTTP của Angular.
4. Chọn cách chia sẻ, hủy đăng ký và hủy công việc bất đồng bộ phù hợp; xác minh lựa chọn bằng phép thử quan sát được.

## 2. Hai trục cần phân biệt: nguồn dữ liệu và thời điểm thực thi

Một `Observable<T>` mô tả cách nhận giá trị theo thời gian. Tuy nhiên, **tạo đối tượng Observable**, **bắt đầu producer** và **phát giá trị** có thể xảy ra vào những thời điểm khác nhau.

- **Cold**: mỗi lần đăng ký thường khởi tạo một lần thực thi producer độc lập. Subscriber A và B có thể nhận các chuỗi dữ liệu riêng, tính từ lúc mỗi người đăng ký.
- **Hot**: producer hoặc trạng thái nguồn tồn tại độc lập với từng subscriber; nhiều subscriber quan sát cùng một dòng sự kiện/trạng thái. Subscriber đến muộn có thể bỏ lỡ các sự kiện đã phát, trừ khi nguồn có cơ chế lưu/phát lại.

Đây là cách phân loại **quan hệ giữa producer và subscriber**, không phải phép phân loại dữ liệu đồng bộ/bất đồng bộ. `of(1, 2)` là cold nhưng phát **đồng bộ** khi đăng ký; `interval(1000)` là cold nhưng phát **bất đồng bộ**. Một `Subject` có thể `next()` đồng bộ dù nó là hot.

| Câu hỏi | Cold | Hot |
| --- | --- | --- |
| Producer gắn với ai? | Thông thường được tạo riêng cho từng subscription. | Tồn tại chung hoặc bên ngoài từng subscription. |
| Hai subscriber có dùng chung một công việc? | Mặc định không. | Có thể cùng quan sát một producer/trạng thái. |
| Đăng ký muộn có bắt đầu lại chuỗi từ đầu? | Thường có, nếu nguồn có chuỗi xác định. | Không mặc định; tùy bộ đệm/replay của nguồn. |
| Ví dụ thường gặp | `of`, `defer`, `interval`, `HttpClient.get()`. | `Subject`, trạng thái ứng dụng được phát chung, các sự kiện phát từ nguồn bên ngoài. |

Không suy luận rằng mọi nguồn hot đều không phát lại: `BehaviorSubject`, `ReplaySubject` và `shareReplay()` cung cấp những dạng phát lại khác nhau. Ngược lại, không suy luận một Observable luôn *lười* chỉ vì nó được gọi là cold: biểu thức tạo ra đầu vào có thể đã thực thi trước khi `subscribe()`.

## 3. Cold: mỗi subscription có thể làm công việc từ đầu

```ts
import { defer, of, tap } from 'rxjs';

let executions = 0;

const numbers$ = defer(() => {
  executions += 1;
  console.log('Bắt đầu producer', executions);
  return of(10, 20).pipe(tap(value => console.log('Nguồn phát', value)));
});

console.log('Đã tạo Observable');
// Chưa chạy hàm truyền vào defer.

numbers$.subscribe(value => console.log('A nhận', value));
numbers$.subscribe(value => console.log('B nhận', value));
```

Thứ tự quan sát được:

```text
Đã tạo Observable
Bắt đầu producer 1
Nguồn phát 10
A nhận 10
Nguồn phát 20
A nhận 20
Bắt đầu producer 2
Nguồn phát 10
B nhận 10
Nguồn phát 20
B nhận 20
```

`defer()` chỉ gọi factory khi có subscription. Vì `of()` phát đồng bộ, mọi giá trị của A được xử lý trước khi lệnh đăng ký B bắt đầu. Với `interval()` hoặc HTTP, dữ liệu đến bất đồng bộ nhưng quy tắc **mỗi subscriber có một lần thực thi nguồn** vẫn giữ nguyên nếu chưa chia sẻ.

### Thời điểm thực thi có thể sớm hơn `subscribe()`

```ts
import { defer, from, of } from 'rxjs';

function calculate(): number {
  console.log('calculate chạy');
  return 42;
}

const a$ = of(calculate());              // calculate chạy NGAY tại dòng này.
const b$ = defer(() => of(calculate())); // calculate chạy khi MỖI lần subscribe.

const promise = fetch('/api/users');    // fetch đã bắt đầu tại dòng này.
const c$ = from(promise);               // subscribe không khởi chạy lại fetch.

const d$ = defer(() => from(fetch('/api/users')));
// Mỗi subscription của d$ mới gọi fetch.
```

Điểm mấu chốt: `of(calculate())` vẫn tạo Observable cold, nhưng đối số `calculate()` được JavaScript đánh giá ngay. Tương tự, **Promise là eager**: `from(promise)` chỉ bọc một công việc đã bắt đầu, nhiều subscriber nhận kết quả của cùng Promise. Muốn trì hoãn *việc tạo Promise*, dùng `defer()`. Hủy subscription đối với `from(fetch(...))` không tự bảo đảm hủy request gốc; khi cần hủy `fetch`, phải nối teardown với `AbortController` hoặc dùng API có hỗ trợ hủy phù hợp.

## 4. Hot: nhiều subscriber cùng quan sát một nguồn

```ts
import { Subject } from 'rxjs';

const events$ = new Subject<number>();

events$.next(1); // Chưa có ai nghe: giá trị 1 không được lưu.

const a = events$.subscribe(value => console.log('A:', value));
events$.next(2); // A: 2

const b = events$.subscribe(value => console.log('B:', value));
events$.next(3); // A: 3; B: 3

a.unsubscribe();
b.unsubscribe();
events$.complete();
```

`Subject` vừa là observer để nhận `next()` vừa là Observable để phát cho các subscriber. Lệnh `next()` không chờ một subscriber mới; subscriber B đến sau sự kiện 2 nên chỉ nhận sự kiện 3. Nếu bản thân sự kiện đến từ WebSocket, nút bấm, bộ đếm hoặc store, thời điểm sự kiện được sinh ra thuộc về nguồn đó.

Một nguồn sự kiện giao diện như `fromEvent(button, 'click')` có các sự kiện click tồn tại độc lập với từng người đăng ký. Mỗi subscription của `fromEvent` vẫn có thể gắn **một listener riêng** vào DOM; vì thế **hot không đồng nghĩa** với chỉ có một listener hay hoàn toàn không có chi phí trên mỗi subscription. Khi cần chia sẻ xử lý phía sau sự kiện, phải thiết kế cơ chế chia sẻ rõ ràng.

### Cùng là hot, hành vi subscriber đến muộn vẫn khác nhau

| Loại | Người đăng ký mới nhận gì ngay lúc đăng ký? | Tình huống phù hợp |
| --- | --- | --- |
| `Subject<T>` | Không nhận giá trị cũ. | Thông báo sự kiện tức thời, không cần lịch sử. |
| `BehaviorSubject<T>` | Giá trị hiện tại (cần giá trị khởi tạo). | Trạng thái hiện hành mà người mới cần đọc. |
| `ReplaySubject<T>(n)` | Tối đa `n` giá trị đã lưu, rồi nhận giá trị mới. | Phát lại một đoạn lịch sử hữu hạn. |
| `share()` | Dùng chung nguồn đang chạy, mặc định không replay giá trị đã phát. | Dùng chung producer trong khoảng có người nghe. |
| `shareReplay({ bufferSize: 1, ... })` | Phát lại tối đa một giá trị đã được cache cho người đăng ký mới, theo vòng đời cache. | Dùng chung dữ liệu với nhu cầu nhận giá trị gần nhất. |

`BehaviorSubject`/`ReplaySubject` là các loại Subject có khả năng lưu giá trị. `share()`/`shareReplay()` là **operator** tạo luồng dùng chung từ một Observable nguồn; chúng không biến mọi producer thành một nguồn toàn cục vĩnh viễn.

## 5. Chia sẻ cold Observable: `share` và `shareReplay`

```ts
import { interval, share, shareReplay, take } from 'rxjs';

const source$ = interval(1000).pipe(take(5));

const shared$ = source$.pipe(share());
const latest$ = source$.pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Với **mỗi biến `shared$` hoặc `latest$` ở trên** (chúng là hai đường xử lý riêng):

1. Tạo pipeline không làm `interval` chạy. Subscriber đầu tiên tạo kết nối tới `source$`.
2. Khi A và B cùng còn đăng ký, họ dùng chung một lần chạy `interval`, thay vì hai bộ đếm riêng.
3. Nếu B đến sau khi giá trị `0` đã phát: `shared$` đợi giá trị tiếp theo; `latest$` có thể phát lại ngay `0` rồi nhận các giá trị mới.
4. Khi nguồn chưa hoàn thành và mọi subscriber rời đi, `share()` mặc định ngắt nguồn. `shareReplay({ refCount: true })` cũng ngắt nguồn trong tình huống đó; nếu có lượt đăng ký sau, nó có thể khởi chạy một lần thực thi mới.

Sơ đồ mô hình thời gian với **một** pipeline `shareReplay({ bufferSize: 1, refCount: true })`:

```text
Thời điểm        t0           t1          t2          t3          t4
Producer         (chưa chạy)  --0---------1-----------2-----------3-->
A subscribe                   ^ nhận 0    nhận 1      nhận 2      nhận 3
B subscribe                                           ^ nhận lại 1,
                                                     rồi nhận 2, 3
```

Trong sơ đồ, B vào ngay trước khi `2` được phát nên nhận giá trị đã cache là `1` trước. Số liệu thời gian chỉ minh họa; thứ tự thực tế phụ thuộc thời điểm đăng ký.

Hai lưu ý quan trọng khi dùng operator chia sẻ:

- **Phải tái sử dụng cùng một Observable instance.** Nếu mỗi lần gọi `load()` lại tạo `http.get(...).pipe(shareReplay(...))`, các lần gọi `load()` vẫn có pipeline/cache riêng. Đặt stream dùng chung thành thuộc tính của service hoặc lưu theo khóa khi cần cache theo tham số.
- **`refCount` quyết định vòng đời kết nối.** Với nguồn dài hạn như `interval`/WebSocket, `shareReplay()` không có `refCount: true` có thể tiếp tục giữ subscription upstream sau khi giao diện đã rời đi. Ngược lại, `refCount: true` không phải chính sách cache vĩnh viễn: khi số người nghe về 0 trước khi nguồn hoàn tất, kết nối có thể bị hủy. Nguồn đã hoàn thành có thể giữ giá trị replay cho các subscription sau khi Observable dùng chung còn được giữ tham chiếu.

Đừng chọn `shareReplay` theo thói quen: quyết định trước **có thực sự muốn dùng chung không**, **subscriber đến muộn cần dữ liệu cũ không** và **khi nào được phép ngắt producer/cache**.

## 6. Áp dụng trong Angular: HTTP, giao diện và hủy yêu cầu cũ

### 6.1. `HttpClient` mặc định là cold

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { shareReplay } from 'rxjs';

interface User {
  id: number;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class UsersDataService {
  private readonly http = inject(HttpClient);

  // Một Observable instance được dùng chung trong vòng đời service.
  readonly users$ = this.http.get<readonly User[]>('/api/users').pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

`HttpClient.get()` chỉ mô tả request khi tạo Observable; **mỗi subscription vào luồng HTTP gốc** thường gửi một request mới. Đối với `users$` đã chia sẻ, các subscriber đồng thời dùng chung request và người đăng ký sau có thể nhận dữ liệu đã cache khi request hoàn tất. Nếu bỏ `shareReplay`, hai `AsyncPipe` độc lập dùng cùng luồng cold HTTP có thể gây hai request. Cache ở đây thuộc vòng đời Observable/service, không thay thế chính sách làm mới dữ liệu, xử lý lỗi hay vô hiệu hóa cache theo người dùng.

Trong template Angular:

```html
@if (data.users$ | async; as users) {
  @for (user of users; track user.id) {
    <p>{{ user.name }}</p>
  }
}
```

`AsyncPipe` đăng ký khi biểu thức được sử dụng trong view và tự hủy đăng ký khi view bị hủy hoặc Observable được thay thế. Với một request HTTP chưa hoàn thành, việc hủy subscription của `HttpClient` thông thường hủy request đang chờ ở phía trình duyệt; điều đó không có nghĩa máy chủ chắc chắn chưa xử lý yêu cầu.

### 6.2. Hot ở đầu vào, cold ở tác vụ: `switchMap`

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { FormControl } from '@angular/forms';
import { debounceTime, distinctUntilChanged, shareReplay, switchMap } from 'rxjs';

interface SearchResult {
  id: number;
  title: string;
}

@Injectable()
export class SearchState {
  private readonly http = inject(HttpClient);
  readonly keyword = new FormControl('', { nonNullable: true });

  readonly results$ = this.keyword.valueChanges.pipe(
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(q => this.http.get<readonly SearchResult[]>('/api/search', {
      params: { q }
    })),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

Ở đây, thay đổi của `FormControl` là sự kiện do tương tác bên ngoài tạo ra; mỗi lần `switchMap` nhận từ khóa mới, nó đăng ký vào **HTTP cold mới** và hủy đăng ký HTTP trước đó. Ví dụ người dùng nhập `a`, rồi nhanh chóng nhập `angular`: kết quả request cũ không còn được đưa xuống `results$`; với backend HTTP thông thường, request cũ cũng được hủy nếu còn đang chạy. `debounceTime(300)` chỉ khởi chạy tìm kiếm khi đầu vào ngừng thay đổi trong 300 ms. Dòng này cần có subscriber (ví dụ `AsyncPipe`) mới kích hoạt toàn bộ pipeline và xử lý HTTP.

Không đặt lời gọi HTTP trực tiếp trong mỗi callback `valueChanges.subscribe(...)` nếu yêu cầu cần loại bỏ kết quả lỗi thời: khi đó những request đã tự khởi chạy có thể vẫn hoàn thành và cập nhật giao diện sai thứ tự. `switchMap` phù hợp với trường hợp **chỉ kết quả mới nhất còn giá trị**; đối với yêu cầu phải xử lý tuần tự hoặc không được hủy, hãy xem xét `concatMap` hoặc `mergeMap` theo nghiệp vụ.

### 6.3. Signals và NgRx nhìn từ thời điểm đăng ký

| Công cụ | Thời điểm và đặc trưng cần nhớ |
| --- | --- |
| `signal(value)` | Lưu trạng thái đồng bộ; gọi `set`/`update` thay đổi trạng thái. Không áp mô hình cold/hot của RxJS trực tiếp cho một Signal. |
| `computed(() => ...)` | Tính giá trị suy ra theo cơ chế lazy/memoized khi được đọc và khi phụ thuộc thay đổi. Dùng cho phép tính trạng thái, không khởi chạy tác vụ bất đồng bộ tùy tiện. |
| `toSignal(observable$, { initialValue })` | **Đăng ký Observable ngay khi `toSignal` được tạo**, thay vì chờ template đọc Signal; thường tự dọn đăng ký theo ngữ cảnh Angular. Nếu đầu vào là cold HTTP, việc tạo `toSignal` có thể khởi chạy HTTP ngay. |
| `toObservable(signal)` | Chuyển thay đổi Signal sang luồng RxJS để phối hợp operator; cập nhật có cơ chế ổn định/lên lịch, không nên giả định mọi lần `set()` liên tiếp đều thành một event riêng. |
| `store.select(selector)` của NgRx | Quan sát **trạng thái Store dùng chung**; nhiều component đăng ký không tạo nhiều Store độc lập. Selector có thể memoize giá trị suy ra, nhưng mỗi subscriber vẫn cần quản lý vòng đời quan sát. |
| `Actions`/NgRx Effects | Luồng action là luồng sự kiện dùng chung; Effect điều phối tác vụ theo sự kiện và lựa chọn `switchMap`/`concatMap`/`exhaustMap`/`mergeMap` dựa vào yêu cầu xử lý. |

Ví dụ, nếu muốn đưa `users$` ở trên vào Signal:

```ts
import { Injectable, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Injectable()
export class UsersViewState {
  readonly users = toSignal(inject(UsersDataService).users$, {
    initialValue: [] as readonly User[]
  });
}
```

Khi instance `UsersViewState` được tạo trong injection context, `toSignal` đăng ký `users$` ngay. Với `users$` có `shareReplay`, lần đăng ký này có thể là người kích hoạt request; việc một template có đọc `users()` ngay hay không không quyết định lúc request bắt đầu. Nếu cần hủy khi component/service kết thúc, nên đặt `toSignal` trong ngữ cảnh có vòng đời phù hợp và tránh tạo nhiều `toSignal` lặp lại trên cùng Observable mà không cần thiết.

## 7. Chẩn đoán nhầm lẫn thường gặp

| Hiện tượng | Nguyên nhân có khả năng | Cách kiểm tra/cải thiện |
| --- | --- | --- |
| Một màn hình gọi cùng API hai lần | Hai subscription vào HTTP cold, hoặc hai lần gọi hàm tạo stream mới. | Đếm request trong Network/`HttpTestingController`; tái sử dụng Observable dùng chung ở scope phù hợp. |
| Subscriber đến muộn không thấy sự kiện trước đó | `Subject`/`share()` không lưu dữ liệu. | Nếu đây là trạng thái, dùng nơi lưu trạng thái hoặc replay có giới hạn; không ép sự kiện một lần thành trạng thái. |
| Rời màn hình nhưng bộ đếm vẫn chạy | Luồng dài hạn vẫn được giữ bởi subscription hoặc `shareReplay` không ngắt upstream. | Kiểm tra teardown, `AsyncPipe`, `takeUntilDestroyed`, `refCount` và ownership của service. |
| Vừa tạo Observable đã thấy HTTP chạy | Promise/fetch được tạo trước Observable, hoặc `toSignal()` đã đăng ký. | Đặt log ngay tại chỗ tạo Promise, trong `defer` và tại subscriber để tìm đúng thời điểm khởi chạy. |
| Kết quả tìm kiếm cũ ghi đè kết quả mới | Những request được khởi chạy độc lập và trả về sai thứ tự. | Dùng `switchMap` với nguồn đầu vào và một luồng kết quả dùng chung. |
| Tưởng `shareReplay` là cache toàn ứng dụng | Mỗi lần gọi hàm tạo một Observable/`shareReplay` mới. | Giữ chung instance trong service hoặc memoize theo key; thiết kế làm mới cache rõ ràng. |

Khi debug, đặt `tap()` **trước** `shareReplay()` để đếm lần nguồn thật sự phát và **sau** `shareReplay()` ở từng nhánh để quan sát dữ liệu đến mỗi subscriber. Đặt log tại factory `defer()` hoặc trong executor Observable để đếm **lần producer được khởi chạy**; chỉ đếm `tap(next)` có thể bỏ sót nguồn phát lỗi trước khi có giá trị.

## 8. Kiểm thử hành vi, không chỉ tên operator

Ví dụ kiểm thử ngắn với Jasmine và RxJS:

```ts
import { defer, of, shareReplay } from 'rxjs';

it('cold chạy lại, còn cùng shared instance dùng một producer', () => {
  let executions = 0;
  const cold$ = defer(() => {
    executions++;
    return of('ready');
  });

  const coldA: string[] = [];
  const coldB: string[] = [];
  cold$.subscribe(value => coldA.push(value));
  cold$.subscribe(value => coldB.push(value));

  expect(executions).toBe(2);
  expect(coldA).toEqual(['ready']);
  expect(coldB).toEqual(['ready']);

  const shared$ = cold$.pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );
  const sharedA: string[] = [];
  const sharedB: string[] = [];
  shared$.subscribe(value => sharedA.push(value));
  shared$.subscribe(value => sharedB.push(value));

  // Nguồn of() hoàn thành đồng bộ, shareReplay giữ giá trị đã hoàn tất.
  expect(executions).toBe(3);
  expect(sharedA).toEqual(['ready']);
  expect(sharedB).toEqual(['ready']);
});
```

Với HTTP, kiểm tra bằng `HttpTestingController`: hai subscription vào một `http.get()` cold tạo **hai** request; hai subscription vào cùng pipeline `shareReplay()` khi request còn chạy tạo **một** request. Với tìm kiếm dùng `switchMap`, gửi hai từ khóa liên tiếp trong kiểm thử và xác nhận request cũ được hủy/không đẩy kết quả xuống, trong khi kết quả mới được cập nhật. Có thể dùng `TestScheduler` để kiểm tra chính xác timeline của `interval`, `debounceTime` và subscriber đến muộn mà không phụ thuộc thời gian thực.

## 9. Bài tập tự đối chiếu

**Bài 1 — Dự đoán số lần thực thi.** Cho đoạn mã:

```ts
let count = 0;
const cold$ = defer(() => of(++count));

cold$.subscribe(console.log);
cold$.subscribe(console.log);
```

Hỏi: log nào xuất hiện và vì sao? Nếu thay `cold$` bằng `const shared$ = cold$.pipe(shareReplay({ bufferSize: 1, refCount: true }))` rồi đăng ký `shared$` hai lần thì kết quả thế nào, với `count` bắt đầu từ 0?

**Bài 2 — Chọn luồng cho tình huống.** Một ô tìm kiếm có thể thay đổi nhanh và chỉ kết quả từ khóa mới nhất được phép xuất hiện. Đầu vào là `FormControl.valueChanges`; mỗi truy vấn gọi `HttpClient.get()`. Chọn operator nào để xử lý tác vụ HTTP? Nếu hai widget cùng cần kết quả tìm kiếm, cần thêm điều gì để không phát sinh hai request trùng?

**Bài 3 — Truy tìm thời điểm khởi chạy.** So sánh `from(fetch('/api/items'))` với `defer(() => from(fetch('/api/items')))`. Nếu tạo Observable ở thời điểm T0 nhưng T1 mới `subscribe()`, request được bắt đầu tại thời điểm nào? Unsubscribe có tự hủy `fetch` không?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. `cold$` log `1`, `2`: mỗi subscription chạy lại factory. Với `shared$` được tạo một lần, hai subscription lần lượt log `1`, `1` vì `of` hoàn thành và `shareReplay` giữ giá trị; `count` chỉ tăng một lần.
2. Dùng `switchMap` để bỏ inner subscription cũ khi có truy vấn mới. Đưa `shareReplay({ bufferSize: 1, refCount: true })` **sau** `switchMap` trên một `results$` instance dùng chung, thay vì mỗi widget tự tạo pipeline gọi HTTP.
3. `fetch` của trường hợp đầu chạy tại T0, trường hợp `defer` chạy tại mỗi lần đăng ký ở T1 (và các lần đăng ký tiếp theo). Chỉ hủy đăng ký khỏi Observable bọc Promise không tự abort `fetch`; cần quản lý `AbortController` hoặc cơ chế hủy của nguồn.

</details>

## 10. Ghi nhớ khi thiết kế

Khi nhìn một dòng dữ liệu RxJS trong Angular, hãy đọc từ **nơi tạo producer** đến **nơi giữ subscription**. Hỏi lần lượt: producer có được tạo lại cho từng subscriber không; lệnh nào thực sự kích hoạt công việc; subscriber đến muộn có cần replay không; khi người nghe cuối cùng rời đi thì ai chịu trách nhiệm teardown? Các câu trả lời này dẫn tới lựa chọn giữa Observable cold, stream chia sẻ, trạng thái lưu trong Signals/NgRx và operator điều phối tác vụ. Bảo đảm việc chia sẻ phù hợp với vòng đời dữ liệu sẽ giúp luồng sự kiện dễ dự đoán, tránh công việc trùng lặp và kiểm soát yêu cầu bất đồng bộ chính xác hơn.
