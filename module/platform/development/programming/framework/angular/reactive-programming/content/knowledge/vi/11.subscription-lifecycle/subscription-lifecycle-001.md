# Xác định subscription hữu hạn, dài hạn và nguồn tự quản lý vòng đời

Trong một ứng dụng Angular, có subscription chỉ sống vài mili giây để nhận một phản hồi HTTP, nhưng cũng có subscription theo dõi thay đổi biểu mẫu, sự kiện router hoặc trạng thái trong Store suốt thời gian một màn hình tồn tại. Nếu xử lý mọi subscription giống nhau, chúng ta có thể **hủy quá sớm**, **quên giải phóng tài nguyên** hoặc hiểu nhầm rằng một nguồn tự hoàn tất cũng sẽ tự dừng mọi công việc mà nó đã khởi chạy.

Bài thuộc chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Ở bài này, trọng tâm là **phân loại nguồn**, **xác định chủ sở hữu subscription** và **chọn cách dọn dẹp đúng với vòng đời thực tế**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt nguồn **hữu hạn**, nguồn **dài hạn** và subscription được **framework hoặc công cụ quản lý vòng đời**.
2. Giải thích sự khác nhau giữa `complete`, `error`, `unsubscribe`, thao tác teardown và `finalize`.
3. Nhận diện đặc điểm vòng đời thường gặp của `HttpClient`, `of`, `timer`, `interval`, `fromEvent`, `FormControl.valueChanges`, `Router.events`, `Subject` và `Store.select`.
4. Chọn `AsyncPipe`, `toSignal`, `takeUntilDestroyed` hoặc unsubscribe thủ công theo nơi đọc dữ liệu.
5. Kiểm tra vòng đời của luồng bậc cao, request bị thay thế và nguồn dùng chung với `shareReplay`.
6. Viết kiểm thử chứng minh subscription dừng đúng lúc, không còn phát giá trị hoặc giữ tài nguyên sau khi chủ sở hữu kết thúc.

## 1. Ba câu hỏi trước khi viết subscribe()

Để quyết định có cần dọn subscription thủ công hay không, hãy hỏi theo **ba trục độc lập**:

1. **Nguồn kết thúc như thế nào?** Tự phát `complete/error`, chỉ kết thúc sau một điều kiện, hay có thể phát mãi?
2. **Ai giữ subscription?** Component tự gọi `subscribe`, template dùng `AsyncPipe`, `toSignal` tạo subscription hay NgRx quản lý Effect?
3. **Ai có thể hết nhu cầu trước khi nguồn kết thúc?** Component bị hủy, route thay đổi, query mới tới, người dùng đóng một phần UI?

~~~mermaid
flowchart TD
    SOURCE["Observable / nguồn sự kiện"] --> LIFE{"Nguồn tự kết thúc?"}
    LIFE -->|Có| FINITE["Hữu hạn: complete / error"]
    LIFE -->|Không hoặc chưa chắc| LONG["Dài hạn: cần chính sách dừng"]
    FINITE --> OWNER{"Ai sở hữu subscription?"}
    LONG --> OWNER
    OWNER --> TEMPLATE["AsyncPipe / toSignal: gắn với view/injector"]
    OWNER --> COMPONENT["subscribe thủ công: takeUntilDestroyed / unsubscribe"]
    OWNER --> FRAMEWORK["Effect / hệ thống quản lý: xem hợp đồng framework"]
    TEMPLATE --> VERIFY["Kiểm thử lifecycle và teardown"]
    COMPONENT --> VERIFY
    FRAMEWORK --> VERIFY
~~~

**Điểm dễ nhầm:** “hữu hạn”, “dài hạn” mô tả **hành vi của nguồn**, còn “tự quản lý vòng đời” thường mô tả **cơ chế sở hữu và giải phóng subscription**. Chúng không nhất thiết là ba loại loại trừ nhau. Một Observable HTTP hữu hạn vẫn có thể được đăng ký qua `AsyncPipe` và được hủy sớm khi người dùng rời màn hình.

### Bảng phân loại thực dụng

| Nguồn hoặc cách tiêu thụ | Kiểu thời gian điển hình | Ai đóng subscription? | Lưu ý |
| --- | --- | --- | --- |
| `of(1, 2, 3)`, `EMPTY`, `throwError` | Hữu hạn, thường đồng bộ | Nguồn complete/error | Có thể kết thúc ngay trong `subscribe` |
| `HttpClient.get(...)` thông thường | Hữu hạn khi có phản hồi hoặc lỗi | Nguồn kết thúc, hoặc consumer hủy sớm | Request treo/nguồn tùy biến có thể khiến việc chờ kéo dài |
| `timer(500)` | Hữu hạn (một lần) | Nguồn complete sau khi phát | Hủy sớm sẽ bỏ lịch đã đặt |
| `interval(1000)`, `timer(0, 1000)` | Dài hạn nếu không bị cắt | Consumer, `take`/`takeUntil` hoặc owner | Có lịch định kỳ cần được dọn |
| `fromEvent(button, 'click')` | Dài hạn cho tới khi dừng đăng ký | Consumer hoặc cơ chế view | Teardown tháo event listener do Observable gắn |
| `FormControl.valueChanges` | Thường được theo dõi lâu dài | Consumer trong feature | Không dựa vào giả định control sẽ auto-complete khi component biến mất |
| `Router.events` | Thường sống theo ứng dụng | Component/service hoặc view owner | Nguồn có thể sống lâu hơn component |
| `Subject` / `BehaviorSubject` do service giữ | Tùy chủ sở hữu; thường dài hạn | Consumer hoặc producer gọi `complete` | `asObservable()` không tự tạo giới hạn thời gian |
| `Store.select(...)` của NgRx | Thường dài hạn | Consumer / `AsyncPipe` / `toSignal` | Store thường sống qua nhiều màn hình |
| `AsyncPipe` trên bất kỳ Observable | Phụ thuộc vào nguồn | Angular quản lý subscription cho view | Unsubscribe khi view bị hủy hoặc expression đổi Observable |
| `toSignal(source$)` | Phụ thuộc vào nguồn | Theo injection context mặc định | Có subscription thực sự; không biến source thành “không cần cleanup” |
| `takeUntilDestroyed(destroyRef)` | Có thể cắt một nguồn dài hạn | Angular `DestroyRef` | Phạm vi dừng phụ thuộc vào nơi tạo `DestroyRef` |

Hai mục cuối là **cơ chế quản lý** chứ không phải “loại nguồn mới”. Chỉ nhìn tên lớp Observable chưa đủ; phải xem cách nguồn được tạo và vị trí chủ sở hữu.

## 2. Subscription, Observable và producer không phải một

Trong RxJS:

- **Observable** mô tả cách một nguồn có thể được đăng ký để nhận thông báo.
- **Subscription** đại diện cho một lượt đăng ký cụ thể và mang cơ chế `unsubscribe()`.
- **Producer** là công việc sinh thông báo: hàm đồng bộ, HTTP request, timer, listener hoặc SDK.
- **Observer** nhận `next`, `error`, `complete` khi subscription còn sống.

~~~typescript
import { Observable } from 'rxjs';

const oneShot$ = new Observable<number>(subscriber => {
  console.log('producer: bắt đầu');
  subscriber.next(42);
  subscriber.complete();

  return () => console.log('teardown: dọn tài nguyên');
});

console.log('trước subscribe');
const subscription = oneShot$.subscribe({
  next: value => console.log('next:', value),
  complete: () => console.log('observer: complete')
});
console.log('sau subscribe, closed =', subscription.closed);
~~~

Kết quả:

~~~text
trước subscribe
producer: bắt đầu
next: 42
observer: complete
teardown: dọn tài nguyên
sau subscribe, closed = true
~~~

Trong ví dụ này, mọi thao tác phát và hoàn tất xảy ra **đồng bộ** ngay lúc `subscribe`. `subscription.closed` đã là `true` khi chương trình đi đến dòng cuối. Việc còn một biến tham chiếu `subscription` không giữ cho công việc tiếp tục chạy; nguồn đã kết thúc.

**Không phải mọi Observable đều cold.** `new Observable(...)` ở trên thường tạo producer riêng cho mỗi lượt subscribe, trong khi `Subject` là nguồn multicasting mà nhiều observer có thể cùng nghe. Dù thuộc kiểu nào, **mỗi subscription** đều có vòng đời và việc unsubscribe một observer không mặc nhiên xóa toàn bộ nguồn còn đang phục vụ observer khác.

### Một nguồn, hai lượt đăng ký

~~~typescript
import { defer, of } from 'rxjs';

let executions = 0;
const data$ = defer(() => {
  executions++;
  return of('lượt ' + executions);
});

data$.subscribe(value => console.log('A:', value));
data$.subscribe(value => console.log('B:', value));
~~~

Kết quả:

~~~text
A: lượt 1
B: lượt 2
~~~

Lưu ý vòng đời **nguồn thực thi** khác với số biến Observable trong code. Hai subscription vào Observable cold có thể tạo hai lượt thực thi độc lập. Với HTTP Angular, điều này thường đồng nghĩa **hai request** nếu hai nơi subscribe riêng vào cùng một Observable cold mà chưa chia sẻ.

## 3. Hữu hạn nghĩa là nguồn có điểm kết thúc

Một Observable được xem là hữu hạn trong tình huống cụ thể nếu nó phát `complete` hoặc `error` sau một số bước hữu hạn; thời điểm kết thúc có thể đồng bộ hoặc bất đồng bộ.

~~~typescript
import { from, of, take, timer } from 'rxjs';

const numbers$ = of(1, 2, 3);       // Phát rồi complete ngay.
const later$ = timer(500);          // Phát 0 sau khoảng 500 ms rồi complete.
const fromPromise$ = from(Promise.resolve('OK'));
const firstTick$ = timer(0, 1000).pipe(take(1));
~~~

Với `HttpClient` thông thường, Observable trả phản hồi và complete sau khi request kết thúc thành công; khi request lỗi thì phát `error` và đóng subscription. Tuy nhiên, một request bị treo hoặc một interceptor/nguồn tùy biến có thể làm thời gian chờ kéo dài. **“Được thiết kế để kết thúc” không có nghĩa “kết thúc trước khi component bị hủy”.**

### Khi nào không cần unsubscribe thủ công?

Nếu bạn subscribe vào một nguồn hữu hạn **và** việc nó tiếp tục sau khi component không còn dùng không gây vấn đề, subscription sẽ tự đóng khi nguồn complete/error. Nhưng nếu kết quả cũ không còn hợp lệ, request tốn tài nguyên hoặc callback động chạm state đã bị hủy, nên quản lý hủy sớm theo vòng đời hoặc ý định nghiệp vụ.

Ví dụ: một HTTP request bắt đầu khi component đang mở nhưng người dùng rời route trước lúc server phản hồi. Không nên suy luận “vì HTTP hữu hạn nên chắc chắn không cần quan tâm”. `AsyncPipe`/`toSignal` hoặc `takeUntilDestroyed` vẫn giúp đóng subscription khi component rời đi, và `switchMap` giúp thay request khi điều kiện tìm kiếm đổi.

### complete không đồng nghĩa đã nhận dữ liệu

~~~typescript
import { EMPTY, firstValueFrom } from 'rxjs';

// EMPTY complete ngay nhưng không phát next.
firstValueFrom(EMPTY)
  .catch(error => console.log(error.name)); // EmptyError
~~~

`firstValueFrom` trả Promise của emission đầu tiên và unsubscribe sau khi nhận giá trị, nhưng nếu nguồn **không bao giờ phát và không bao giờ complete**, Promise có thể chờ vô hạn. Khi chuyển Observable dài hạn thành Promise, nên xác định điều kiện đảm bảo giá trị, timeout hoặc giới hạn vòng đời; không dùng `firstValueFrom` như một cách “tự động giải quyết mọi subscription dài hạn”.

## 4. Dài hạn không nhất thiết là rò rỉ bộ nhớ

Nguồn dài hạn là nguồn **có thể tiếp tục phát nhiều lần** và không tự complete theo thời gian sử dụng thông thường. Một vài ví dụ:

~~~typescript
import { fromEvent, interval, Subject } from 'rxjs';

const second$ = interval(1000);
const documentClick$ = fromEvent<MouseEvent>(document, 'click');
const notifications$ = new Subject<string>();
~~~

`interval` tiếp tục lên lịch phát, `fromEvent` đăng ký listener, và `Subject` có thể tiếp tục nhận `next` từ producer cho đến khi được complete/error. **Việc mọi consumer unsubscribe không tự động làm Subject complete**; chủ sở hữu nguồn phải quyết định khi nào ngừng producer.

**Nguồn dài hạn không tự nó là memory leak.** Vấn đề xuất hiện khi một subscription hoặc tài nguyên **sống lâu hơn chủ sở hữu mong muốn**. Ví dụ một service toàn cục giữ observer tham chiếu đến component đã bị hủy; khi đó component và dữ liệu của nó có thể vẫn bị giữ và vẫn nhận cập nhật. Ngược lại, một subscription dài hạn đúng vòng đời của ứng dụng có thể là chủ đích hoàn toàn hợp lệ.

### Ví dụ nguồn có teardown

~~~typescript
import { Observable } from 'rxjs';

const ticks$ = new Observable<number>(subscriber => {
  let count = 0;
  console.log('tạo timer');

  const id = setInterval(() => {
    subscriber.next(count++);
  }, 1000);

  return () => {
    clearInterval(id);
    console.log('dọn timer');
  };
});

const subscription = ticks$.subscribe(value => {
  console.log('tick:', value);
});

// Khi chủ sở hữu không cần nữa:
subscription.unsubscribe();
~~~

Nếu unsubscribe trước tick đầu, chỉ có các log `tạo timer` và `dọn timer`. Nếu để subscription sống vài giây, nó nhận tick cho đến lúc hủy. Điểm quyết định là **hàm teardown trả về từ Observable**: nó xóa timer gắn với chính lượt đăng ký ấy.

Với `fromEvent`, RxJS tạo và tháo listener tương ứng khi subscribe/unsubscribe. Nếu tự viết adapter cho SDK hoặc DOM API, cần trả về teardown thật sự; chỉ đặt `subscriber.closed` vào callback mà không tháo listener có thể ngăn delivery nhưng vẫn giữ tài nguyên bên ngoài.

## 5. complete, error, unsubscribe và finalize: bốn khái niệm khác nhau

| Khái niệm | Ai tạo? | Observer nhận gì? | Subscription và teardown |
| --- | --- | --- | --- |
| `complete()` | Producer | Callback `complete` | Đóng subscription, chạy teardown |
| `error(e)` | Producer | Callback `error` | Đóng subscription, chạy teardown |
| `unsubscribe()` | Consumer hoặc toán tử điều phối | **Không tự phát complete/error** | Đóng subscription, chạy teardown |
| `finalize(fn)` | Toán tử gắn vào pipeline | Không tạo thêm `next`/`complete` | `fn` chạy khi pipeline kết thúc bởi complete, error **hoặc** unsubscribe |

Ví dụ nguồn tự complete:

~~~typescript
import { finalize, Observable } from 'rxjs';

const source$ = new Observable<number>(subscriber => {
  console.log('producer start');
  subscriber.next(1);
  subscriber.complete();

  return () => console.log('source teardown');
});

source$.pipe(
  finalize(() => console.log('finalize'))
).subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('observer complete')
});
~~~

Kết quả:

~~~text
producer start
next 1
observer complete
source teardown
finalize
~~~

Ví dụ **hủy sớm**:

~~~typescript
import { finalize, Subject } from 'rxjs';

const events$ = new Subject<number>();
const subscription = events$.pipe(
  finalize(() => console.log('finalize'))
).subscribe({
  next: value => console.log('next', value),
  complete: () => console.log('complete')
});

events$.next(5);              // next 5
subscription.unsubscribe();  // finalize
events$.next(6);              // Không đến subscriber đã hủy.
~~~

Không có dòng `complete` trong ví dụ thứ hai: **unsubscribe không phát thông báo complete**. Đây là lý do `tap({ complete: ... })` không thay thế được `finalize` nếu muốn quan sát cả trường hợp hủy sớm.

### Hai lưu ý quan trọng

1. `finalize` không phân biệt lý do đóng. Nếu cần biết do complete, error hay người dùng hủy, thu thập tín hiệu phù hợp ở những điểm riêng trước khi đến `finalize`.
2. `finalize` hoạt động ở **phạm vi pipeline mà nó được gắn**. Với `switchMap`, `finalize` đặt **trong inner** chạy khi inner bị thay thế; `finalize` đặt **sau switchMap ở outer** chỉ chạy khi outer subscription kết thúc.

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant Outer as Luồng query
    participant Inner as HTTP inner
    participant Fin as finalize inner
    User->>Outer: query A
    Outer->>Inner: subscribe A
    User->>Outer: query B
    Outer->>Inner: unsubscribe A
    Inner-->>Fin: teardown / finalize A
    Outer->>Inner: subscribe B
    Inner-->>Outer: next B, complete
    Inner-->>Fin: finalize B
~~~

## 6. Ai tự quản lý vòng đời: nguồn hay công cụ tiêu thụ?

Cụm “tự quản lý vòng đời” cần được sử dụng chính xác:

- **Nguồn tự kết thúc:** `of`, HTTP thông thường, `timer(due)`; producer gửi complete/error, nên subscription tự đóng khi nguồn kết thúc.
- **Consumer được Angular quản lý:** `AsyncPipe` và `toSignal` tạo subscription và dọn theo view/injection context; nguồn có thể vẫn dài hạn.
- **Consumer khai báo ranh giới:** `takeUntilDestroyed`, `take(1)`, `takeUntil` cắt một nguồn theo điều kiện, không đòi nguồn vốn dĩ hữu hạn.
- **Framework sở hữu việc đăng ký:** ví dụ NgRx quản lý subscription cho effect đã đăng ký; vòng đời của effect phụ thuộc phạm vi đăng ký và chính sách của framework, không đồng nhất với vòng đời từng component.

Một nguồn dài hạn có thể được tiêu thụ **an toàn mà không có lời gọi unsubscribe thủ công** nếu dùng đúng cơ chế lifecycle. Nhưng “không phải gọi unsubscribe” không có nghĩa “không có subscription”.

## 7. Angular AsyncPipe: subscription gắn với view

`AsyncPipe` subscribe vào Observable đang được template đọc, chuyển emission thành giá trị hiển thị và thông báo cho Angular cập nhật view. Khi view bị hủy, Angular unsubscribe; khi biểu thức pipe chuyển sang **một Observable khác**, pipe unsubscribe nguồn trước rồi theo dõi nguồn mới.

~~~typescript
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { filter, map } from 'rxjs';

@Component({
  selector: 'app-navigation-status',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>URL hiện tại: {{ currentUrl$ | async }}</p>
  `
})
export class NavigationStatusComponent {
  private readonly router = inject(Router);

  readonly currentUrl$ = this.router.events.pipe(
    filter((event): event is NavigationEnd =>
      event instanceof NavigationEnd
    ),
    map(event => event.urlAfterRedirects)
  );
}
~~~

`Router.events` là nguồn dài hạn theo ứng dụng, nhưng **subscription của AsyncPipe** chỉ gắn với view của component. Bộ lọc `event instanceof NavigationEnd` vừa chọn đúng loại sự kiện vừa thu hẹp kiểu cho TypeScript; không cần một subscription thủ công chỉ để đồng bộ URL lên property của component.

**Khi nào ưu tiên AsyncPipe?** Khi mục đích subscription là **hiển thị dữ liệu trong template**. Không nên gọi `subscribe` chỉ để gán lại một property mà `AsyncPipe` có thể đọc trực tiếp, vì việc đó tạo thêm một điểm phải quản lý lifecycle.

### AsyncPipe không tự giải quyết mọi vấn đề

Nếu pipeline chứa `shareReplay({ bufferSize: 1, refCount: false })` trên nguồn vô hạn, việc hủy **subscription của AsyncPipe** không nhất thiết ngừng **subscription upstream bên trong shareReplay**. Cần xem hợp đồng chia sẻ nguồn (mục 11), không chỉ kiểm tra view đã biến mất.

## 8. toSignal: quyền đọc theo Signals nhưng vẫn có subscription

`toSignal` trong `@angular/core/rxjs-interop` subscribe vào Observable để duy trì một Signal có giá trị gần nhất. Theo mặc định, nó dọn subscription khi **injection context tạo ra nó** bị hủy; đây là cơ chế Angular-managed subscription.

~~~typescript
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CourseSelectionStore } from './course-selection.store';

@Component({
  selector: 'app-selection-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>Đã chọn {{ count() }} khóa học.</p>`
})
export class SelectionCounterComponent {
  private readonly store = inject(CourseSelectionStore);

  readonly state = toSignal(this.store.state$, {
    initialValue: { selectedIds: [] as readonly number[] }
  });

  readonly count = computed(() => this.state().selectedIds.length);
}
~~~

Mô hình trên giả định service `CourseSelectionStore` sở hữu Observable `state$` phát object `{selectedIds: readonly number[]}`. `initialValue` biểu thị state khi source chưa phát giá trị; nếu source là `BehaviorSubject` phát đồng bộ mỗi lần subscribe, có thể cân nhắc `requireSync: true` thay thế khi hợp đồng đó luôn đúng.

**Không tạo `toSignal` trong `computed`, trong getter của template hoặc liên tục mỗi lần render.** Mỗi lời gọi có thể tạo subscription mới. Tạo một lần trong injection context phù hợp và tái sử dụng Signal. Tùy chọn `manualCleanup` thay đổi hợp đồng cleanup nên chỉ dùng khi chủ đích quản lý thời gian sống của subscription và hiểu rõ nguồn; không coi đó là lựa chọn mặc định cho nguồn dài hạn.

Nếu `toSignal` được tạo trong **service root**, injection context có thể sống **suốt ứng dụng**, không phải đến khi một component cụ thể bị hủy. Phạm vi cung cấp service là một phần của thiết kế lifecycle.

## 9. takeUntilDestroyed: khi cần subscribe thủ công

Một số subscription có mục tiêu **thực hiện side effect** hoặc gọi API bên ngoài, không chỉ vẽ template. Khi đó, `takeUntilDestroyed` là cách khai báo vòng đời để Angular đóng subscription khi `DestroyRef` tương ứng bị hủy.

~~~typescript
import { Component, DestroyRef, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

@Component({
  selector: 'app-keyword-analytics',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="keyword">Từ khóa</label>
    <input id="keyword" [formControl]="keyword" />
  `
})
export class KeywordAnalyticsComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly keyword = new FormControl('', { nonNullable: true });

  constructor() {
    this.keyword.valueChanges.pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => {
      console.log('Từ khóa đã đổi:', value);
    });
  }
}
~~~

Đây là subscription dài hạn từ `FormControl.valueChanges`, nhưng **vòng đời consumer hữu hạn**: khi component bị hủy, `takeUntilDestroyed` kết thúc pipeline. Ví dụ dùng `console.log` như side effect minh họa; nếu chỉ cần hiển thị giá trị thì `AsyncPipe`/`toSignal` có thể phù hợp hơn.

### Vì sao truyền DestroyRef rõ ràng?

`takeUntilDestroyed()` có thể tự inject `DestroyRef` khi được gọi trong **injection context**. Nếu xây pipeline bên trong một method được gọi từ event handler, timeout hoặc callback nơi không còn injection context, hãy truyền `this.destroyRef` đã inject từ constructor/field initializer.

**Lưu ý về phạm vi:** `DestroyRef` lấy từ một root service chỉ bị hủy theo vòng đời service/root đó. Nếu subscription cần dừng khi **component** đóng, hãy đặt nó ở component hoặc truyền/ủy quyền vòng đời đúng chủ sở hữu, không mặc định rằng service root sẽ tự dừng khi route đổi.

### Mẫu Subject destroy$ trong ứng dụng cũ

Trong những phiên bản hoặc codebase chưa dùng `takeUntilDestroyed`, có thể gặp:

~~~typescript
import { OnDestroy } from '@angular/core';
import { Subject, takeUntil } from 'rxjs';

class LegacyConsumer implements OnDestroy {
  private readonly destroyed$ = new Subject<void>();

  connect(source$: Subject<string>): void {
    source$.pipe(takeUntil(this.destroyed$))
      .subscribe(value => console.log(value));
  }

  ngOnDestroy(): void {
    this.destroyed$.next();
    this.destroyed$.complete();
  }
}
~~~

`takeUntil(notifier$)` kết thúc khi notifier **phát một `next`**; chỉ gọi `destroyed$.complete()` mà chưa từng gọi `next()` sẽ **không** kích hoạt cắt subscription nguồn. Trong Angular hiện đại, `takeUntilDestroyed` giảm boilerplate và lỗi quên phát tín hiệu destroy. Mẫu legacy vẫn hữu ích để đọc hiểu mã cũ, không phải một khuôn mẫu bắt buộc cho mọi component mới.

## 10. Luồng bậc cao: vòng đời outer và inner có thể khác nhau

Trong một trang tìm kiếm:

- `FormControl.valueChanges` là **outer Observable dài hạn**.
- Mỗi `HttpClient.get` là một **inner Observable thường hữu hạn**.
- `switchMap` unsubscribe inner cũ khi query mới đến.
- `AsyncPipe` hoặc `takeUntilDestroyed` đóng **toàn bộ pipeline** khi component bị hủy.

~~~mermaid
sequenceDiagram
    participant Form as FormControl
    participant Outer as switchMap
    participant HTTPA as HTTP A
    participant HTTPB as HTTP B
    participant View as View subscription
    Form->>Outer: query A
    Outer->>HTTPA: subscribe A
    Form->>Outer: query B
    Outer->>HTTPA: unsubscribe A
    Outer->>HTTPB: subscribe B
    HTTPB-->>Outer: success(B), complete
    Outer-->>View: state B
    Note over Outer,View: Outer vẫn theo dõi FormControl
    View->>Outer: view destroy → unsubscribe
    Note over Form,View: Toàn bộ pipeline của view được dọn
~~~

### Ví dụ Angular Reactive Forms đầy đủ

~~~typescript
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError, concat, distinctUntilChanged, map, of,
  shareReplay, startWith, switchMap, timer
} from 'rxjs';

interface Course {
  readonly id: number;
  readonly title: string;
}

type SearchState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; items: readonly Course[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm khóa học</label>
    <input id="query" type="search" [formControl]="query" />

    @if (state$ | async; as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự để tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tìm "{{ state.query }}"...</p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('success') {
          <ul>
            @for (course of state.items; track course.id) {
              <li>{{ course.title }}</li>
            } @empty {
              <li>Không có kết quả.</li>
            }
          </ul>
        }
      }
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = new FormControl('', { nonNullable: true });

  readonly state$ = this.query.valueChanges.pipe(
    startWith(this.query.value),
    map(value => value.trim()),
    distinctUntilChanged(),
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ kind: 'idle' });
      }

      return concat(
        of<SearchState>({ kind: 'loading', query }),
        timer(300).pipe(
          switchMap(() => this.http.get<readonly Course[]>(
            '/api/courses',
            { params: { q: query } }
          )),
          map((items): SearchState => ({
            kind: 'success', query, items
          })),
          catchError(() => of<SearchState>({
            kind: 'error', query,
            message: 'Không tải được danh sách. Hãy thử lại.'
          }))
        )
      );
    }),
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
~~~

Ứng dụng cần cấu hình `provideHttpClient()`; endpoint là ví dụ. Phân tích lifecycle theo từng tầng:

| Tầng | Vòng đời | Điểm kết thúc |
| --- | --- | --- |
| `query.valueChanges` | Dài hạn | Consumer unsubscribe khi view không còn dùng |
| `timer(300)` bên trong mỗi query | Hữu hạn nếu đủ 300 ms | Phát rồi complete; hoặc bị `switchMap` mới hủy trước |
| `HttpClient.get` | Thường hữu hạn | Phản hồi/lỗi; có thể bị hủy khi query mới tới |
| `switchMap` ngoài | Dài hạn theo query stream | Hủy inner khi query đổi; outer sống tới lúc view rời |
| `shareReplay({refCount:true})` | Dùng chung khi có subscriber | Upstream rời khi không còn subscriber đang theo dõi |
| `AsyncPipe` | Theo view | Angular unsubscribe khi view bị hủy |

**Vì sao nhánh query rỗng phải đi qua `switchMap`?** Nếu đặt `filter(query => query.length >= 2)` **trước** `switchMap`, lúc người dùng xóa input, notification rỗng bị lọc mất. Inner HTTP cũ có thể tiếp tục, nên kết quả cũ vẫn được phát. Với code trên, mọi query mới tới `switchMap` để hủy inner trước rồi mới quyết định `idle` hay tìm kiếm.

**Không phải mọi việc đều dừng thật:** unsubscribe `HttpClient` thường hủy request ở client theo backend đang dùng, nhưng không cam kết server đã ngừng xử lý; Promise từ SDK không hỗ trợ abort vẫn có thể chạy nền. RxJS bảo vệ **delivery** tới subscription đã đóng; nếu SDK có side effect ghi state ngoài pipeline, cần thêm request ID/version gate tại điểm ghi.

### Cẩn thận với retry cùng query

`distinctUntilChanged` chặn emission lặp lại của cùng query đã chuẩn hóa. Nếu giao diện có nút **Thử lại** sau lỗi HTTP mà query không thay đổi, cần thêm một event retry hợp lệ vào điểm điều phối (ví dụ biến lượt request riêng). Chỉ gọi `setValue(query)` với cùng text chưa chắc kích hoạt request mới.

## 11. shareReplay và câu chuyện ai giữ nguồn sống

`shareReplay` rất hữu ích để hai component cùng đọc một state mà không tạo hai request cold độc lập, nhưng cần hiểu `refCount` khi nguồn **dài hạn**.

~~~typescript
import { interval, shareReplay, take } from 'rxjs';

const safeShared$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);

const a = safeShared$.subscribe(value => console.log('A', value));
const b = safeShared$.subscribe(value => console.log('B', value));

// Khi không còn component nào cần theo dõi:
a.unsubscribe();
b.unsubscribe(); // Upstream interval cũng có thể được dọn.
~~~

Với `refCount: true`, khi subscriber cuối cùng rời đi trước khi nguồn hoàn tất, `shareReplay` unsubscribe upstream. Khi một subscriber mới đến sau đó, với nguồn không hoàn tất như `interval`, pipeline có thể **bắt đầu lượt thực thi mới**. Nếu cần một state thực sự tồn tại liên tục qua việc mount/unmount view, hãy xác định rõ chủ sở hữu của store thay vì dựa vào replay cache ngầm.

So sánh:

~~~typescript
import { interval, shareReplay } from 'rxjs';

const potentiallyRetained$ = interval(1000).pipe(
  shareReplay({ bufferSize: 1, refCount: false })
);
~~~

Ở nguồn vô hạn `interval`, `refCount: false` có thể khiến upstream **tiếp tục chạy** sau khi mọi subscriber bên ngoài đã rời đi, vì cơ chế chia sẻ vẫn giữ kết nối nguồn. Không mặc định `AsyncPipe` hủy view là đủ để dừng timer này. Ngược lại, với một HTTP hữu hạn đã complete, bộ đệm replay sau complete có thể là hành vi cache **có chủ đích**; cần đánh giá từng loại nguồn.

### shareReplay không biến event thành state

Nếu Observable phát action `deleteClicked` và bạn cache event cuối bằng `shareReplay(1)`, subscriber muộn có thể nhận lại một sự kiện xóa cũ rồi thực hiện thao tác lần nữa. Cần phân biệt **state có current value** với **event xảy ra một lần**; chỉ chọn replay khi giá trị cũ có ý nghĩa cho subscriber đến sau.

## 12. Subject và quyền kết thúc nguồn

`Subject` cho phép producer chủ động `next`, `error` hoặc `complete`. Consumer có thể unsubscribe khỏi một Subject mà **không kết thúc Subject cho observer khác**:

~~~typescript
import { Subject } from 'rxjs';

const news$ = new Subject<string>();

const a = news$.subscribe(value => console.log('A:', value));
const b = news$.subscribe(value => console.log('B:', value));

news$.next('N1');    // A: N1; B: N1
a.unsubscribe();
news$.next('N2');    // Chỉ B: N2
news$.complete();    // B nhận complete nếu có handler.
b.unsubscribe();     // Không có tác dụng mới đáng kể sau complete.
~~~

Trong đoạn code trên, `news$.complete()` là **quyết định của producer**: thông báo rằng nguồn không còn phát giá trị. Còn `a.unsubscribe()` là **quyết định của observer A**: A không còn quan tâm. Đừng gọi `subject.unsubscribe()` để thay thế `subject.complete()`; unsubscribe trực tiếp Subject đóng chính đối tượng Subject, có hợp đồng khác và có thể khiến thao tác sau đó lỗi.

Nếu service tạo `Subject`, service phải định nghĩa vòng đời của chính nguồn: service sống bao lâu, khi nào còn subscriber mới, cần complete lúc nào. Không phải service nào cũng cần gọi complete khi component rời đi, đặc biệt với **service root dùng chung nhiều màn hình**.

## 13. Signals và NgRx: phân biệt vòng đời state với luồng đọc

Khi Angular dùng Signals hoặc NgRx, state có thể sống lâu hơn component đọc nó:

- **Signal:** bản thân một Signal đồng bộ không cần `subscribe()` như RxJS; nhưng một bridge `toSignal(observable$)` tạo subscription thật. Angular `effect` có cơ chế cleanup theo injection context; đó là vòng đời của effect, không tự sửa lifecycle của mọi Observable ngoài nó.
- **NgRx Store:** selector Observable thường dài hạn. Component đọc bằng `AsyncPipe` hoặc `toSignal` nên subscription gắn với view; state của Store có thể tiếp tục tồn tại sau khi component bị hủy.
- **NgRx Effects:** framework đăng ký các effect như những luồng xử lý action thường sống dài theo phạm vi cung cấp effect. Không đặt một `subscribe` mới bên trong mỗi action để “theo dõi mãi” mà không xác định chỗ hủy; sử dụng toán tử bậc cao (`switchMap`, `concatMap`, `exhaustMap`, `mergeMap`) và xử lý lỗi đúng nhánh.

Ví dụ NgRx Effect:

~~~typescript
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import { CoursesApi } from './courses-api';
import {
  loadRequested, loadSucceeded, loadFailed
} from './courses.actions';

export const loadCoursesEffect = createEffect(
  (
    actions$ = inject(Actions),
    api = inject(CoursesApi)
  ) => actions$.pipe(
    ofType(loadRequested),
    switchMap(() =>
      api.list().pipe(
        map(items => loadSucceeded({ items })),
        catchError(() => of(loadFailed({
          message: 'Không tải được khóa học'
        })))
      )
    )
  ),
  { functional: true }
);
~~~

Giả định `CoursesApi.list()` trả một Observable hữu hạn. `Actions` là luồng dài hạn, inner HTTP thường hữu hạn, và NgRx quản lý việc subscribe vào effect. `catchError` đặt bên trong `switchMap` để một lần HTTP lỗi không làm effect hoàn tất ngoài ý muốn. Chính sách `switchMap` phù hợp khi chỉ cần lần tải mới nhất; với lệnh ghi có side effect, có thể phải chọn toán tử khác theo nghiệp vụ.

**Sai lầm thường gặp:** tưởng rằng vì component đã dọn selector subscription nên action/effect của NgRx cũng bị hủy. Chúng có chủ sở hữu khác nhau. Chọn phạm vi provider và nơi điều phối theo **thời gian sống của feature**, không dựa vào việc view nào đang render.

## 14. Kiểm thử teardown đồng bộ

Một test tốt cần kiểm tra không chỉ giá trị đã nhận, mà còn **đường dọn tài nguyên**.

~~~typescript
import { finalize, Observable } from 'rxjs';

describe('Observable hữu hạn', () => {
  it('complete tự đóng subscription và chạy teardown', () => {
    const logs: string[] = [];

    const source$ = new Observable<number>(subscriber => {
      logs.push('open');
      subscriber.next(7);
      subscriber.complete();
      return () => logs.push('teardown');
    });

    const sub = source$.pipe(
      finalize(() => logs.push('finalize'))
    ).subscribe({
      next: value => logs.push('next ' + value),
      complete: () => logs.push('complete')
    });

    expect(sub.closed).toBeTrue();
    expect(logs).toEqual([
      'open',
      'next 7',
      'complete',
      'teardown',
      'finalize'
    ]);
  });
});
~~~

Test này không cần thời gian thật vì nguồn đồng bộ. Nó xác nhận `complete` kích hoạt cả teardown của nguồn và `finalize` của pipeline.

### Kiểm thử một subscription dài hạn

~~~typescript
import { Observable } from 'rxjs';

it('unsubscribe ngăn next tiếp và gọi teardown một lần', () => {
  let observer: { emit(value: number): void } | undefined;
  let teardowns = 0;
  const seen: number[] = [];

  const source$ = new Observable<number>(subscriber => {
    observer = { emit: value => subscriber.next(value) };
    return () => { teardowns++; };
  });

  const sub = source$.subscribe(value => seen.push(value));
  observer!.emit(1);
  sub.unsubscribe();
  observer!.emit(2);
  sub.unsubscribe(); // idempotent.

  expect(seen).toEqual([1]);
  expect(sub.closed).toBeTrue();
  expect(teardowns).toBe(1);
});
~~~

Adapter trên cố tình giữ một handle mô phỏng để kiểm chứng observer sau khi đóng không còn nhận emission. Với SDK thật, vẫn cần **gỡ callback/listener** trong teardown nếu SDK hỗ trợ; đóng subscriber không đồng nghĩa tài nguyên SDK đã được giải phóng.

## 15. Kiểm thử thời gian ảo và subscriptions với TestScheduler

Marble test có thể chứng minh một nguồn cold được unsubscribe tại mốc xác định mà không đợi timer thật.

~~~typescript
import { take } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('take(2) khiến nguồn dài hơn kết thúc sớm', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('-a-b-c-|', {
      a: 'A', b: 'B', c: 'C'
    });
    const result$ = source$.pipe(take(2));

    // B phát và result complete cùng frame 3.
    expectObservable(result$).toBe('-a-(b|)', {
      a: 'A', b: 'B'
    });

    // Nguồn được đăng ký tại 0 và ngừng ở frame 3.
    expectSubscriptions(source$.subscriptions).toBe('^--!');
  });
});
~~~

Ở đây `take(2)` biến một lượt subscription từ nguồn có ba emission thành kết quả chỉ nhận hai emission. Điều kiện dừng thuộc **consumer pipeline**, không chứng minh rằng nguồn gốc vốn đã hoàn tất ở frame 3.

### Luồng dài hạn ngắt theo thời gian đăng ký

~~~typescript
import { TestScheduler } from 'rxjs/testing';

it('nguồn dài hạn chỉ phát trong cửa sổ quan sát', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const source$ = cold('--a--b--c--d--e--');

    const subscription = '^--------!'; // Hủy ở frame 9.
    expectObservable(source$, subscription).toBe('--a--b--c');
    expectSubscriptions(source$.subscriptions).toBe(subscription);
  });
});
~~~

Ở frame 2, 5 và 8, subscriber nhận a/b/c; sau frame 9, nó không còn nhận d/e. Luồng không phát `complete` trong phạm vi được quan sát, nhưng subscription vẫn được đóng **chủ động và đúng mốc**.

## 16. Kiểm thử Angular tự dọn subscription theo view

### Kiểm tra AsyncPipe ngắt nguồn khi view bị hủy

~~~typescript
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Observable } from 'rxjs';

@Component({
  standalone: true,
  imports: [AsyncPipe],
  template: `<span>{{ value$ | async }}</span>`
})
class AsyncConsumerComponent {
  value$!: Observable<number>;
}

it('AsyncPipe chạy teardown khi destroy view', () => {
  let teardownCalls = 0;
  const source$ = new Observable<number>(subscriber => {
    subscriber.next(1);
    return () => { teardownCalls++; };
  });

  const fixture = TestBed.createComponent(AsyncConsumerComponent);
  fixture.componentInstance.value$ = source$;
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent.trim()).toBe('1');
  fixture.destroy();
  expect(teardownCalls).toBe(1);
});
~~~

Nguồn `source$` **không complete** trong test, nhưng teardown vẫn chạy khi view bị hủy. Đó là sự khác biệt giữa nguồn dài hạn và **subscription được framework quản lý**.

### Kiểm tra takeUntilDestroyed trong component

~~~typescript
import { Component, DestroyRef, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject } from 'rxjs';

@Component({ standalone: true, template: '' })
class ListenerComponent {
  private readonly destroyRef = inject(DestroyRef);
  readonly events = new Subject<number>();
  readonly received: number[] = [];

  constructor() {
    this.events.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => this.received.push(value));
  }
}

it('không tiếp nhận event sau khi component bị hủy', () => {
  const fixture = TestBed.createComponent(ListenerComponent);
  const component = fixture.componentInstance;

  component.events.next(1);
  fixture.destroy();
  component.events.next(2);

  expect(component.received).toEqual([1]);
});
~~~

Không phải gọi `subscription.unsubscribe()` trong component trên vì `takeUntilDestroyed` đã gắn consumer subscription với `DestroyRef`. Bài test xác nhận giá trị sau destroy không tới consumer; nếu source adapter có tài nguyên bên ngoài, cũng nên test teardown thực tế.

## 17. Những tình huống dễ phân loại sai

| Nhận định thiếu chính xác | Hệ quả | Cách xem đúng |
| --- | --- | --- |
| “HTTP complete nên tuyệt đối không cần hủy.” | Request có thể sống quá view, dữ liệu cũ ghi vào state | Xem cả điểm kết thúc tự nhiên và ý định hủy sớm |
| “Subject là hot nên unsubscribe một người sẽ kết thúc Subject.” | Nhầm vòng đời producer với observer | Unsubscribe chỉ đóng subscription đó |
| “unsubscribe sẽ gọi complete.” | Logic cleanup trong `complete` không chạy | Dùng `finalize` cho teardown chung |
| “AsyncPipe không tạo subscription.” | Khó thấy việc view đang giữ kết nối | AsyncPipe tạo và tự quản subscription |
| “toSignal luôn thuộc vòng đời component.” | Root service giữ subscription dài hơn mong muốn | Xem injection context của `toSignal` |
| “takeUntilDestroyed trong root service dừng khi route đổi.” | Listener sống qua nhiều màn hình | DestroyRef đi theo owner đã inject |
| “Nguồn dài hạn chắc chắn gây leak.” | Dọn nhầm những nguồn cần sống lâu | Leak là do lifetime vượt quá owner dự kiến |
| “shareReplay luôn ngừng upstream sau khi view destroy.” | Timer có thể vẫn chạy nếu `refCount: false` | Kiểm tra refCount và nguồn vô hạn/hữu hạn |
| “takeUntil cần notifier complete là đủ.” | Pipeline không được cắt | Notifier phải phát next để kích hoạt takeUntil |
| “switchMap hủy mọi công việc nền.” | Promise/job server vẫn chạy | Subscription ngừng delivery; abort tùy hợp đồng nguồn |
| “valueChanges phát seed như BehaviorSubject.” | Lần thay đổi đầu bị bỏ nhầm | `valueChanges` thường chỉ phát thay đổi; dùng `startWith` nếu cần seed |
| “Chỉ test kết quả cuối, không cần test teardown.” | Rò timer/listener hoặc subscription sót lại | Assert cả emissions, finalization và subscription lifetime |

## 18. Quy trình quyết định vòng đời trong một feature Angular

Khi gặp một Observable mới, hãy làm theo trình tự:

1. **Ghi nguồn gốc:** HTTP, timer, DOM event, FormControl, Router, Subject, selector Store hay SDK.
2. **Xác định hợp đồng kết thúc:** tự complete/error, chạy vô hạn, hoặc không bảo đảm sẽ có emission?
3. **Xác định chủ sở hữu:** template view, component, service feature, root service, NgRx Effect hay một tác vụ được tạo theo query?
4. **Xác định điểm dừng sớm:** rời màn hình, đổi route, input mới, nhấn Hủy, subscription cuối cùng rời nguồn chia sẻ.
5. **Chọn công cụ:** `AsyncPipe`/`toSignal` cho UI; `takeUntilDestroyed` cho side effect; `switchMap` cho inner bị thay thế; teardown rõ ràng trong adapter.
6. **Kiểm tra nguồn dùng chung:** có `shareReplay`/`share` không, `refCount` ra sao, cache event hay state, ai giữ kết nối lâu dài?
7. **Bảo vệ trạng thái:** không cho response cũ hoặc callback ngoài pipeline cập nhật state sau khi request/owner hết hiệu lực.
8. **Viết test lifecycle:** nguồn complete, nguồn error, unsubscribe sớm, view destroy, inner bị thay thế và không còn subscriber.

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> F{"Hữu hạn?"}
    F -->|"Có"| N["Nguồn tự complete/error"]
    F -->|"Dài hạn"| L["Cần ranh giới dừng"]
    N --> OWNER["Xác định chủ sở hữu"]
    L --> OWNER
    OWNER --> VIEW["UI: AsyncPipe / toSignal"]
    OWNER --> SIDE["Side effect: takeUntilDestroyed"]
    OWNER --> INNER["Theo query: switchMap"]
    VIEW --> TEST["Test teardown / lifetime"]
    SIDE --> TEST
    INNER --> TEST
~~~

## 19. Bài tập thực hành: quản lý màn hình khóa học

**Tình huống:** một trang Angular có bốn nguồn dữ liệu:

- `HttpClient.get('/api/courses')` để tải danh sách.
- `FormControl.valueChanges` phát mỗi khi bộ lọc tìm kiếm đổi.
- `Router.events` để ghi nhận điều hướng.
- `timer(0, 30_000)` để tự làm mới mỗi 30 giây.

Người dùng có thể đổi bộ lọc nhanh, chuyển sang route khác khi request còn chạy hoặc mở thêm một component đọc danh sách. Trang có một phần hiển thị UI và một phần analytics phải ghi lại các sự kiện điều hướng. Backend không bảo đảm mọi request trả về theo đúng thứ tự gửi.

### Yêu cầu

1. Phân loại **mỗi nguồn** là hữu hạn/dài hạn và xác định **consumer** nào chịu trách nhiệm đóng subscription.
2. Thiết kế pipeline kết hợp query và sự kiện làm mới; khi query mới tới, request cũ không được ghi đè UI.
3. Chọn `AsyncPipe` hoặc `toSignal` cho phần hiển thị, và `takeUntilDestroyed` cho phần analytics.
4. Xác định có cần `shareReplay({ bufferSize: 1, refCount: true })` nếu hai component cùng dùng `state$`; giải thích trường hợp nào không cần replay event.
5. Viết kiểm thử cho tình huống hai lần tải trả về đảo thứ tự và khi component bị hủy trước khi HTTP hoàn tất.
6. Chỉ rõ vì sao hủy subscription không có nghĩa server đã dừng xử lý.

### Gợi ý tự đối chiếu

| Thành phần | Câu trả lời trọng tâm |
| --- | --- |
| HTTP GET | Thường hữu hạn nhưng nên cho phép hủy sớm khi view/query hết hiệu lực |
| FormControl | Dài hạn theo vòng đời control; tiêu thụ theo view hoặc DestroyRef |
| Router.events | Dài hạn theo router; analytics trong component phải dừng khi component hủy |
| timer định kỳ | Dài hạn; phải ngắt khi không còn consumer mong muốn |
| UI | `AsyncPipe`/`toSignal` làm chủ subscription |
| Analytics | `takeUntilDestroyed` hoặc cơ chế tương đương gắn với owner |
| HTTP mới thay HTTP cũ | `switchMap` cho inner và xử lý lỗi bên trong nhánh |
| Nhiều nơi dùng chung state | Chia sẻ pipeline với chính sách refCount rõ ràng |

Một mẫu bảo vệ lifecycle cho analytics:

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { NavigationEnd, Router } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { filter } from 'rxjs';

// Trong component hoặc service có đúng vòng đời muốn theo dõi:
const router = inject(Router);
const destroyRef = inject(DestroyRef);

router.events.pipe(
  filter((event): event is NavigationEnd =>
    event instanceof NavigationEnd
  ),
  takeUntilDestroyed(destroyRef)
).subscribe(event => {
  console.log('Đã điều hướng đến', event.urlAfterRedirects);
});
~~~

Đoạn code này phải được đặt trong **injection context hợp lệ** (ví dụ constructor/field initializer), không đặt ở top-level của module JavaScript. Nếu analytics cần theo dõi mọi route suốt ứng dụng, chủ sở hữu nên là service có vòng đời ứng dụng; nếu chỉ theo dõi màn hình này, chủ sở hữu nên là component/feature.

## Tổng kết

Phân loại vòng đời subscription cần **hai góc nhìn cùng lúc**: một nguồn có tự kết thúc hay không, và ai chịu trách nhiệm đóng **lượt đăng ký cụ thể** khi không còn cần dữ liệu. Nguồn hữu hạn thường tự complete/error; nguồn dài hạn cần ranh giới kết thúc phù hợp; `AsyncPipe`, `toSignal` và `takeUntilDestroyed` là các cơ chế Angular quản lý subscription thay cho unsubscribe thủ công. Với luồng bậc cao, `switchMap` dọn inner cũ nhưng outer vẫn sống theo nguồn sự kiện; với luồng chia sẻ, `refCount` quyết định khi nào upstream ngừng. Luôn kiểm tra **teardown, quyền cập nhật state và vòng đời chủ sở hữu** bằng test, thay vì dựa vào giả định “có complete thì an toàn” hoặc “không gọi subscribe thì không cần quản lý”.
