# Tính lazy và điều kiện kích hoạt nguồn khi subscribe

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện của Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ với tác vụ bất đồng bộ. Một câu hỏi xuất hiện thường xuyên là: *Vừa khai báo Observable thì công việc đã chạy chưa, hay phải có người đăng ký?* Trả lời chính xác giúp ngăn request HTTP ngoài ý muốn, tránh gọi API nhiều lần, quyết định lúc nào phải hủy yêu cầu cũ và viết kiểm thử có thể dự đoán.

Bài này tập trung vào **tính lazy (trì hoãn thực thi) và các điều kiện kích hoạt producer khi đăng ký Observable**. Việc một Observable có *hot* hay *cold* liên quan tới câu hỏi này, nhưng không đủ để khẳng định mọi thao tác đều chờ `subscribe()`.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Tách bạch **tạo Observable**, **đăng ký Observable**, **thực thi producer** và **nhận giá trị**.
2. Dự đoán chính xác thứ tự log và số lần chạy với `of`, `defer`, `interval`, `from(Promise)` và `HttpClient`.
3. Nhận diện các thao tác đăng ký ngầm trong Angular như `AsyncPipe`, `toSignal` và lời gọi `firstValueFrom`.
4. Giải thích vì sao một subscription có thể kích hoạt side effect, khi nào có thể hủy nó, và khi nào `shareReplay` làm thay đổi số lần chạy nguồn.
5. Kiểm thử bằng cách đếm lần khởi tạo producer hoặc quan sát request tại `HttpTestingController`.

## 2. Mô hình thời điểm: khai báo, đăng ký, thực thi, kết thúc

Với một Observable **cold có producer được khai báo bên trong** (ví dụ `new Observable(...)` hoặc `defer(...)`), hãy hình dung tiến trình sau:

```text
T0: tạo Observable       -> có mô tả cách lấy dữ liệu; producer chưa chạy
T1: gọi subscribe()      -> Observable thiết lập subscription và chạy producer
T2: next / error / complete -> observer nhận các thông báo tương ứng
T3: teardown             -> giải phóng tài nguyên khi complete/error/unsubscribe
```

**T0 không tự động là T1.** Dòng `const stream$ = ...` thường chỉ tạo mô tả, còn `subscribe()` là hành động **tiêu thụ** mô tả đó. Tuy nhiên, hai điểm cần chú ý:

- Producer đồng bộ có thể phát `next` rồi `complete` **ngay bên trong** lời gọi `subscribe()`, trước khi hàm trả về.
- Biểu thức JavaScript được dùng để **xây dựng** Observable vẫn được tính ở T0. Chẳng hạn `of(expensiveCalculation())` tính `expensiveCalculation()` ngay, dù `of` chỉ phát giá trị khi có đăng ký.

Vì thế, cần hỏi rõ: *“Công việc” đang nói đến là phép tính khi dựng đối số, thời điểm tạo Promise, thiết lập kết nối, hay việc phát giá trị cho subscriber?*

### Thí nghiệm 1: thời điểm chạy producer

```ts
import { defer, finalize, of } from 'rxjs';

let runs = 0;

const result$ = defer(() => {
  const id = ++runs;
  console.log('start producer ' + id);
  return of('data ' + id).pipe(
    finalize(() => console.log('teardown ' + id))
  );
});

console.log('observable created');
console.log('runs before subscribe = ' + runs);

result$.subscribe(value => console.log('A: ' + value));
result$.subscribe(value => console.log('B: ' + value));
```

Kết quả xác định được, theo đúng thứ tự:

```text
observable created
runs before subscribe = 0
start producer 1
A: data 1
teardown 1
start producer 2
B: data 2
teardown 2
```

`defer` lưu một **factory**. Mỗi subscription gọi lại factory, tạo lần chạy mới. `of` phát đồng bộ; vì thế subscription A hoàn tất trước khi dòng đăng ký B được thực thi. `finalize` chạy cả khi nguồn hoàn thành, lỗi hoặc bị hủy.

**Điểm quan sát:** Tạo Observable không làm tăng `runs`; đăng ký hai lần làm `runs` tăng hai lần. Ngay cả khi hai người đăng ký cùng **một đối tượng** `result$`, việc thực thi vẫn tách riêng nếu nguồn cold chưa được chia sẻ.

## 3. Khi “Observable lazy” dễ bị hiểu nhầm

Không phải mọi tác vụ lồng trong biểu thức tạo Observable đều được trì hoãn. Hãy so sánh:

| Biểu thức | Điều gì chạy lúc tạo biến? | Điều gì xảy ra khi đăng ký? |
| --- | --- | --- |
| `of(calculate())` | `calculate()` chạy **ngay** để tạo đối số. | `of` phát giá trị đã tính cho từng subscriber. |
| `defer(() => of(calculate()))` | Chỉ tạo Observable có factory. | `calculate()` chạy lại ở **mỗi** subscription. |
| `new Observable(subscriber => { ... })` | Tạo đối tượng Observable, chưa gọi callback producer. | Callback chạy khi đăng ký; teardown được giữ trong subscription. |
| `from(existingPromise)` | Promise đã tồn tại và có thể đang chạy. | Subscriber nhận kết quả khi Promise resolve/reject, không làm chạy lại Promise. |
| `from(fetch('/api/data'))` | `fetch` khởi chạy **ngay** lúc đánh giá đối số. | Quan sát Promise của request đã khởi chạy. |
| `defer(() => from(fetch('/api/data')))` | Chỉ tạo factory. | Mỗi subscription gọi một `fetch` mới. |
| `interval(1000)` | Chỉ tạo Observable. | Mỗi subscription thiết lập lịch phát riêng; số đầu tiên đến sau khoảng 1 giây. |

Ví dụ thực tế:

```ts
import { defer, from, of } from 'rxjs';

function calculatePrice(): number {
  console.log('calculatePrice executed');
  return 100;
}

const eagerArgument$ = of(calculatePrice()); // In log ngay tại đây.
const lazyCalculation$ = defer(() => of(calculatePrice()));

// Promise/fetch được khởi chạy trước khi có bất kỳ subscription nào.
const startedRequest = fetch('/api/items');
const observedStartedRequest$ = from(startedRequest);

// Request chỉ khởi chạy khi ai đó đăng ký, mỗi lần một request.
const newRequestOnSubscribe$ =
  defer(() => from(fetch('/api/items')));
```

Đối với `from(Promise)`, chỉ **ngừng lắng nghe** bằng `unsubscribe()` không đảm bảo hủy tác vụ Promise hoặc hủy `fetch` gốc. Nếu dùng `fetch` và cần hủy request, phải nối vòng đời của subscription với `AbortController` hoặc chọn tiện ích có hỗ trợ hủy như `fromFetch`. Không được suy luận rằng cứ gọi `unsubscribe()` là tác vụ bất đồng bộ bên ngoài chắc chắn dừng.

### Cold, hot và lazy là những câu hỏi liên quan nhưng khác nhau

- **Cold** mô tả xu hướng mỗi subscription có một lần thực thi producer riêng. Nhiều Observable cold còn trì hoãn producer cho tới khi `subscribe()`.
- **Hot** mô tả việc producer/sự kiện tồn tại chung hoặc độc lập với từng subscriber. Ví dụ `Subject.next()` vẫn có thể phát khi không ai đăng ký; subscriber đến muộn có thể bỏ lỡ thông báo đã phát.
- **Lazy** hỏi **điều kiện và thời điểm** công việc bắt đầu. Cần xem trực tiếp chỗ tạo Promise, chỗ side effect, callback của Observable và cơ chế subscription.

Ví dụ `fromEvent(button, 'click')` thường chỉ **gắn listener khi đăng ký**, nhưng hành động click của người dùng không được tạo ra bởi subscription. Nó gắn với sự kiện bên ngoài; mỗi subscription riêng còn có thể thêm listener riêng. Do đó không thể suy từ nhãn hot/cold rằng nguồn “chỉ tốn tài nguyên một lần”.

## 4. Những thao tác thật sự kích hoạt đăng ký

Chỉ khai báo hay ghép phần lớn operator bằng `pipe()` **không chạy producer**. Một số lệnh trực tiếp hoặc framework đứng ra đăng ký sẽ kích hoạt luồng.

| Vị trí sử dụng | Ai đăng ký? | Khi nào producer cold có thể bắt đầu? |
| --- | --- | --- |
| `source$.subscribe(observer)` | Chính mã ứng dụng. | Ngay tại lệnh `subscribe()`. |
| `source$.pipe(map(...), tap(...))` | Chưa có subscriber. | Chưa chạy do chỉ lắp pipeline; xem ngoại lệ đánh giá đối số ở mục 3. |
| `firstValueFrom(source$)` | Hàm tiện ích RxJS. | Ngay khi gọi hàm; Promise kết quả resolve từ giá trị đầu tiên, rồi hủy subscription. |
| `lastValueFrom(source$)` | Hàm tiện ích RxJS. | Ngay khi gọi hàm; chờ nguồn **complete** để lấy giá trị cuối. |
| `{{ stream$ \| async }}` hoặc `@if (stream$ \| async; as value)` | `AsyncPipe` của Angular. | Khi view chứa pipe được tạo/đánh giá; tự đăng ký và hủy theo vòng đời view/giá trị Observable. |
| `toSignal(source$, { initialValue })` | Interop Angular. | **Ngay khi `toSignal` được gọi**, trong injection context phù hợp. |
| `store.select(selector)` của NgRx | Thành phần/hàm tiêu thụ luồng Store. | Đăng ký đọc trạng thái Store dùng chung; không tạo lại Store cho từng người nghe. |
| `createEffect(...)` trong NgRx Effects | Cơ chế Effects khi đăng ký effect. | Framework đăng ký luồng effect; các tác vụ bên trong còn phụ thuộc vào action và operator như `switchMap`. |

`firstValueFrom` và `lastValueFrom` là các **subscription thật**, dù không có chữ `subscribe` tại nơi gọi. Với nguồn không bao giờ phát hoặc không hoàn tất, chúng có thể khiến Promise chờ mãi nếu không có `timeout`, `take` hoặc cơ chế kết thúc phù hợp.

### Dòng thời gian của một nguồn theo yêu cầu

```text
T0              T1                       T2                   T3
|---------------|------------------------|--------------------|
create source$  A subscribe             B subscribe          unsubscribe
                producer bắt đầu        cold: chạy mới
                                         shared: dùng nguồn đang chạy
```

Nếu không có thao tác tiêu thụ ở T1 và T2, **nguồn cold được viết đúng theo kiểu lazy** sẽ không tự phát sinh request, timer hay callback producer. Với `interval`, A và B tạo hai lịch riêng trừ khi được chia sẻ. Với luồng đã multicast, kết quả tùy cấu hình chia sẻ và vòng đời nguồn.

## 5. Ví dụ Angular: `HttpClient` chỉ gửi request khi có subscriber

Trong ứng dụng Angular, `HttpClient.get()` trả về Observable cold. Khai báo `this.http.get(...)` chưa gửi request; việc đăng ký vào Observable này mới khởi chạy request. **Mỗi lần đăng ký vào nguồn HTTP chưa chia sẻ thường tạo một request riêng**, kể cả hai đăng ký sử dụng cùng một biến.

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { tap } from 'rxjs';

export interface Product {
  id: number;
  title: string;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  // Tạo observable lúc service được khởi tạo, chưa phát HTTP request.
  readonly products$ = this.http.get<readonly Product[]>('/api/products').pipe(
    tap(() => console.log('HTTP response emitted'))
  );
}
```

Khi một component dùng `ProductsApi`:

```html
@if (api.products$ | async; as products) {
  @for (product of products; track product.id) {
    <p>{{ product.title }}</p>
  }
}
```

Giả sử component đã khai báo `readonly api = inject(ProductsApi)` và import `AsyncPipe` (hoặc `CommonModule`): lúc view đánh giá `api.products$ | async`, `AsyncPipe` đăng ký và HTTP mới bắt đầu. Khi view bị hủy, `AsyncPipe` tự hủy đăng ký. Nếu request còn đang chờ, hủy subscription từ `HttpClient` thông thường hủy request tại phía client, nhưng máy chủ có thể đã nhận và xử lý request.

**Những tình huống dễ vô tình đăng ký lại:**

1. Hai `AsyncPipe` độc lập cùng dùng `products$` cold có thể gửi hai HTTP request. Nếu cần dùng chung trong cùng vùng template, lấy giá trị một lần qua `@if (... | async; as products)` rồi truyền xuống các thành phần con.
2. Dùng hàm `loadProducts()` tạo `this.http.get(...)` mới ngay trong template có thể tạo Observable khác qua các lượt change detection; `AsyncPipe` sẽ hủy cái cũ, đăng ký cái mới. Nên giữ một Observable instance ổn định trong component/service.
3. `tap` nằm trên đường dữ liệu chỉ chạy khi có thông báo `next` đi qua. **Không thấy log của `tap` chưa chứng minh rằng request chưa bắt đầu**: nó có thể đang chờ hoặc kết thúc bằng lỗi. Dùng `defer`/đo số request để xác định điểm bắt đầu.

### Chia sẻ một lần chạy HTTP khi có nhiều người đăng ký

```ts
import { shareReplay } from 'rxjs';

readonly sharedProducts$ = this.http.get<readonly Product[]>('/api/products').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

Với **cùng một instance** `sharedProducts$`, subscriber đầu tiên kích hoạt HTTP; các subscriber đến trong lúc request đang chạy dùng chung một request. Khi HTTP hoàn thành, giá trị đã nhận có thể được phát lại cho người đăng ký sau. Nếu tất cả subscriber hủy trước lúc request hoàn thành, `refCount: true` cho phép ngắt kết nối với nguồn; lần đăng ký sau có thể tạo lại request.

`shareReplay` không tự tạo cache dùng chung toàn ứng dụng nếu mỗi lần gọi hàm lại tạo một pipeline mới. Cần quyết định rõ **scope** của Observable (component, service, key dữ liệu) và thời điểm cần làm mới dữ liệu. Với nguồn dài hạn, cấu hình không có `refCount: true` có thể giữ subscription upstream sau khi không còn người nghe.

## 6. Angular Signals: việc đọc Signal không kích hoạt lại RxJS theo cùng cách

Signal là cơ chế trạng thái đồng bộ của Angular. `signal()` chứa giá trị hiện tại; `computed()` tính trạng thái suy ra theo mô hình lazy/memoized khi được đọc, nhưng không vì thế mà nó là một Observable RxJS. Khi nối RxJS vào Signals, **người tạo subscription quyết định thời điểm làm việc**.

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-products',
  standalone: true,
  template: `
    @for (product of products(); track product.id) {
      <p>{{ product.title }}</p>
    }
  `
})
export class ProductsComponent {
  private readonly api = inject(ProductsApi);

  readonly products = toSignal(this.api.products$, {
    initialValue: [] as readonly Product[]
  });
}
```

`toSignal(this.api.products$, ...)` **đăng ký vào Observable ngay khi component được tạo**, không đợi đến khi template gọi `products()`. Vì `products$` là cold HTTP trong ví dụ, request có thể bắt đầu ngay lúc khởi tạo component. Angular quản lý teardown của `toSignal` trong ngữ cảnh vòng đời phù hợp theo mặc định.

Hãy phân biệt ba hành động:

- Gọi `signal(0)` tạo trạng thái đồng bộ với giá trị ban đầu; `set()` cập nhật trạng thái đó.
- Gọi `computed(() => expensiveRead())` tạo biểu thức suy ra, thường tính khi có người đọc và cache tới khi phụ thuộc thay đổi.
- Gọi `toSignal(cold$)` **tiêu thụ** Observable ngay qua một subscription. Nếu cần trì hoãn HTTP đến tương tác của người dùng, đừng chỉ dựa vào việc template chưa đọc Signal; hãy mô hình hóa điều kiện kích hoạt, ví dụ dùng stream hành động + `switchMap`.

## 7. Đăng ký là quyền sở hữu công việc: hủy, hoàn thành và hủy yêu cầu cũ

Mỗi lần `subscribe()` trả về một `Subscription`. Với nguồn còn hoạt động, `unsubscribe()` chạy teardown được producer/operator đăng ký. Với nguồn đã phát `complete` hoặc `error`, teardown cũng được thực hiện. Ngay cả khi `subscribe()` đã trả về, cần biết liệu nguồn đã hoàn tất đồng bộ hay còn đang chạy.

```ts
import { Observable } from 'rxjs';

const ticks$ = new Observable<number>(subscriber => {
  console.log('timer started');
  let value = 0;
  const timerId = setInterval(() => subscriber.next(++value), 1000);

  return () => {
    clearInterval(timerId);
    console.log('timer stopped');
  };
});

const subscription = ticks$.subscribe(value => console.log(value));
// Khi không còn cần quan sát:
subscription.unsubscribe();
```

Không có subscription thì đoạn `setInterval` ở **bên trong** callback Observable chưa chạy. Khi đăng ký, nó tạo timer; khi hủy, callback teardown dọn timer. Nếu mã tạo timer **bên ngoài** callback rồi chỉ trả về các lần phát của timer trong Observable, chỉ hủy đăng ký có thể không dọn tài nguyên được.

Trong Angular, ưu tiên `AsyncPipe` hoặc `takeUntilDestroyed()` để buộc subscription có vòng đời theo component/directive:

```ts
import { Component, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { debounceTime, distinctUntilChanged, switchMap } from 'rxjs';

@Component({
  selector: 'app-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: '<input [formControl]="query" placeholder="Từ khóa" />'
})
export class SearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = new FormControl('', { nonNullable: true });

  constructor() {
    this.query.valueChanges.pipe(
      debounceTime(250),
      distinctUntilChanged(),
      switchMap(q => this.http.get('/api/search', { params: { q } })),
      takeUntilDestroyed()
    ).subscribe(result => console.log(result));
  }
}
```

**Lúc khởi chạy:** constructor tạo pipeline rồi gọi `subscribe()`; nó bắt đầu nghe `valueChanges`. Chưa có HTTP ngay nếu chưa có sự kiện từ khóa (vì `valueChanges` không phát giá trị khởi tạo tự động). Sau mỗi từ khóa mới đi qua `debounceTime`, `switchMap` mới đăng ký HTTP cold. Khi có từ khóa mới, `switchMap` hủy inner HTTP cũ và chỉ cho phép kết quả từ request còn hiện hành đi tiếp. Khi component bị hủy, `takeUntilDestroyed()` dọn subscription. Với thao tác bắt buộc phải hoàn tất, chẳng hạn ghi nhận thanh toán, không tự động dùng `switchMap` nếu nghiệp vụ không cho phép hủy.

Ở ví dụ này, `subscribe()` thuộc component chỉ để minh họa quản lý side effect; khi cần hiển thị kết quả trên UI, có thể đặt kết quả vào một Observable/Signal và để Angular tự quản lý subscription.

## 8. Kiểm thử điểm bắt đầu bằng quan sát được

Đừng suy luận lazy chỉ qua tên biến `observable$`. Kiểm thử cần xác nhận **có hay không có producer/network request ở từng mốc**.

### 8.1. Kiểm thử lần chạy factory

```ts
import { defer, of } from 'rxjs';

it('defer chờ subscribe và chạy lại cho mỗi subscriber', () => {
  let calls = 0;
  const values$ = defer(() => {
    calls++;
    return of(calls);
  });

  expect(calls).toBe(0); // Mới tạo Observable.

  const receivedA: number[] = [];
  values$.subscribe(value => receivedA.push(value));
  expect(calls).toBe(1);
  expect(receivedA).toEqual([1]);

  const receivedB: number[] = [];
  values$.subscribe(value => receivedB.push(value));
  expect(calls).toBe(2);
  expect(receivedB).toEqual([2]);
});
```

### 8.2. Kiểm thử thời điểm gửi HTTP của Angular

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

it('HttpClient chưa gửi request trước khi subscribe', () => {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });

  const http = TestBed.inject(HttpClient);
  const httpMock = TestBed.inject(HttpTestingController);
  const data$ = http.get('/api/products');

  httpMock.expectNone('/api/products'); // Chưa có request.

  const subA = data$.subscribe();
  const subB = data$.subscribe();
  const requests = httpMock.match('/api/products');

  expect(requests.length).toBe(2); // Hai subscription cold.
  requests.forEach(request => request.flush([]));
  subA.unsubscribe();
  subB.unsubscribe();
  httpMock.verify();
});
```

Nếu đổi `data$` thành **một** `http.get(...).pipe(shareReplay({ bufferSize: 1, refCount: true }))`, hai subscription đồng thời trước khi `flush` sẽ chia sẻ **một** request. Với `HttpTestingController`, còn có thể kiểm tra `request.cancelled` sau khi hủy subscription của một HTTP request còn đang chờ. Khi kiểm thử cancellation, dùng `verify({ ignoreCancelled: true })` nếu cần bỏ qua các request đã bị hủy.

### 8.3. Công cụ quan sát thực tế

- Dùng Network tab để xem request bắt đầu tại thời điểm nào, số lần gọi và request nào bị hủy.
- Dùng `defer(() => { console.log('producer start'); return source$; })` để đặt log **trên đường đăng ký**, không chỉ dùng `tap(next)`.
- Dùng `finalize(() => console.log('teardown'))` để thấy vòng đời kết thúc vì `complete`, lỗi hoặc `unsubscribe`.
- Với luồng có `debounceTime`, `interval` hoặc nhiều người đăng ký vào các thời điểm khác nhau, dùng `TestScheduler`/marble test để xác nhận thứ tự mà không phụ thuộc thời gian thật.

## 9. Bài tập tự đối chiếu

**Bài 1 — Thứ tự log.** Không chạy code trước khi dự đoán:

```ts
import { defer, of } from 'rxjs';

console.log('A');
const one$ = of(console.log('B'));
const two$ = defer(() => of(console.log('C')));
console.log('D');
one$.subscribe();
two$.subscribe();
```

Những chữ cái nào được in ra, theo thứ tự nào? Vì sao `B` xuất hiện sớm hơn `C`?

**Bài 2 — Số request.** Một service khai báo `readonly products$ = this.http.get('/api/products')`. Hai component cùng đăng ký `products$` khi được tạo; chưa có component nào dùng `shareReplay`. Có bao nhiêu request? Nếu thêm `shareReplay({ bufferSize: 1, refCount: true })` vào một `products$` được lưu và dùng chung trong service, điều gì thay đổi?

**Bài 3 — Trigger ngầm.** Component tạo `const state = toSignal(api.products$, { initialValue: [] })` trong injection context, nhưng template không đọc `state()` trong 5 giây đầu. HTTP có thể bắt đầu trước khi template đọc không? Tại sao?

**Bài 4 — Hủy tác vụ.** Vì sao `unsubscribe()` khỏi `from(fetch('/api/products'))` chưa đủ để đảm bảo abort request? Cần thay đổi điều gì khi tự viết Observable quản lý `fetch`?

<details>
<summary>Đáp án tham khảo</summary>

1. `A`, `B`, `D`, `C`. Đối số của `of(...)` được đánh giá ngay lúc tạo `one$`, còn callback trong `defer` chỉ chạy khi đăng ký `two$`.
2. Thông thường có **hai** request từ hai subscription cold. Khi hai component đăng ký vào **cùng một instance** đã `shareReplay` trong lúc request đang chạy, nguồn HTTP được dùng chung nên chỉ cần **một** request; sau khi hoàn thành, dữ liệu có thể được replay theo chính sách cache.
3. **Có.** `toSignal` đăng ký ngay lúc được gọi, nên nó có thể kích hoạt HTTP cold dù chưa có lượt đọc Signal.
4. `fetch` đã khởi chạy khi đánh giá đối số, còn `from` chỉ quan sát Promise. Cần tạo `AbortController` trong producer được đăng ký và gọi `abort()` ở teardown, hoặc dùng nguồn có cơ chế hủy request đã tích hợp.

</details>

## 10. Checklist khi đưa vào ứng dụng

Trước khi nối một Observable vào UI, hãy trả lời: **(1)** Side effect nào được thực thi khi tạo biểu thức, side effect nào nằm trong producer? **(2)** Ai đăng ký và đăng ký lúc nào: component, `AsyncPipe`, `toSignal`, Promise bridge hay NgRx Effect? **(3)** Một hay nhiều subscription sẽ thực thi nguồn bao nhiêu lần? **(4)** Ai dọn subscription khi không còn cần dữ liệu? **(5)** Nếu có yêu cầu mới, kết quả yêu cầu cũ có được phép tiếp tục hay cần `switchMap` hủy nó?

Nắm các mốc này giúp bạn thiết kế luồng Angular rõ ràng: dữ liệu đồng bộ thuộc Signals/Store, tác vụ bất đồng bộ được phát động đúng điều kiện, subscription có vòng đời rõ ràng và kiểm thử xác nhận được lúc công việc thực sự bắt đầu.
