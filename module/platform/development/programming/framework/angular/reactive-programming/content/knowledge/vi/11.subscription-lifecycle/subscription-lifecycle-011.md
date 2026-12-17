# Phát hiện memory leak do đăng ký không được giải phóng

## 1. Vấn đề: component đã biến mất nhưng công việc vẫn chạy

Trong một ứng dụng Angular, người dùng mở trang chi tiết, chuyển sang trang khác rồi quay lại nhiều lần. Sau một thời gian, trang phản hồi chậm, thông báo xuất hiện lặp, CPU tăng hoặc bộ nhớ của tab trình duyệt tiếp tục lớn dần. Một nguyên nhân có thể là **subscription RxJS của component cũ vẫn được giữ lại** dù component đó đã bị hủy.

Ví dụ, component đăng ký một `Subject` thuộc service `providedIn: 'root'`. Service sống lâu theo ứng dụng; nếu component không hủy subscription, Subject có thể tiếp tục giữ observer. Callback của observer lại giữ tham chiếu tới component, Signal, form và các object mà callback sử dụng. Kết quả: một component không còn hiển thị vẫn có thể được giữ trong bộ nhớ và nhận giá trị mới.

Tuy nhiên, **không phải cứ gọi `subscribe()` là có memory leak**, và **không phải mọi lần tăng bộ nhớ đều do RxJS**. Yêu cầu HTTP tạo nhiều request, listener bị đăng ký trùng, bộ đệm cache lớn, lỗi change detection, timer còn chạy và memory leak là các vấn đề liên quan nhưng không đồng nhất.

Trong chương **Vòng đời đăng ký** của module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta học cách xác minh bằng dấu vết thực tế, xác định chủ thể sở hữu vòng đời, dọn subscription đúng nơi và kiểm thử việc giải phóng bằng Angular, RxJS. Cách làm áp dụng cho các luồng sự kiện, Signals, RxJS, NgRx và dữ liệu bất đồng bộ.

**Mục tiêu sau bài học:**

1. Nhận diện cơ chế giữ tham chiếu khiến component hoặc tài nguyên không được giải phóng.
2. Phân biệt subscription còn hoạt động hợp lệ, rò rỉ bộ nhớ, callback thừa và request trùng.
3. Dựng tình huống tái hiện ổn định khi tạo/hủy component nhiều lần.
4. Dùng logging vòng đời, `finalize`, bộ đếm subscription và công cụ Memory của trình duyệt để kiểm tra.
5. Sửa đúng theo trường hợp bằng `async` pipe, `toSignal()`, `takeUntilDestroyed()`, teardown tùy biến và chính sách chia sẻ luồng.
6. Kiểm thử subscription bị đóng, nguồn ngừng tiêu thụ và state không tiếp tục thay đổi sau khi component bị hủy.

## 2. “Leak” nghĩa là gì trong luồng RxJS?

**Memory leak** xảy ra khi những object **không còn cần cho chức năng đang chạy** vẫn có thể truy cập từ một tham chiếu còn sống, khiến bộ thu gom rác (*garbage collector*) không thể giải phóng chúng. Trong ngữ cảnh RxJS, subscription có thể là một mắt xích trong đường tham chiếu ấy.

Ví dụ về một đường giữ object:

```text
Root injector
  └── Service sống lâu
       └── Subject
            └── Danh sách observers
                 └── Subscription / callback
                      └── Tham chiếu tới component cũ
                           ├── Signal và state
                           ├── FormGroup / dữ liệu biểu mẫu
                           └── Các object liên quan
```

Một callback như `value => this.value.set(value)` thường sử dụng `this` của component. Nếu callback còn được Subject sống lâu giữ, component có thể tiếp tục tồn tại dù Angular đã hủy view của nó.

Điểm quan trọng: **bộ thu gom rác xử lý được các chu trình tham chiếu** nếu không còn đường truy cập từ các root còn sống. Vì vậy, chỉ thấy hai object tham chiếu lẫn nhau không đủ kết luận leak. Phải xác định chúng có còn được giữ bởi service, scheduler, event listener, cache, global registry hoặc nguồn sống lâu hay không.

### Bốn hiện tượng cần phân biệt

| Hiện tượng | Dấu hiệu | Có luôn là memory leak không? |
| --- | --- | --- |
| **Rò rỉ subscription** | Sau khi component hủy, observer/callback còn gắn với nguồn sống lâu và có thể giữ object cũ. | Có thể là leak; cần chứng minh có tham chiếu giữ lại và vượt vòng đời mong muốn. |
| **Tác vụ không cần thiết vẫn chạy** | `interval`, listener hoặc polling tiếp tục phát sau khi màn hình đóng. | Có thể vừa tốn CPU/mạng vừa giữ bộ nhớ; không phải lúc nào đã thấy bộ nhớ tăng tuyến tính. |
| **Request bị tạo lặp** | Component/tác vụ subscribe nhiều lần vào một HTTP Observable lạnh. | Thường là lỗi sử dụng hoặc trùng tác dụng phụ; bản thân request hữu hạn có thể hoàn thành và được dọn. |
| **Bộ nhớ cache được giữ có chủ đích** | Service/store giữ danh sách hoặc `shareReplay` giữ kết quả. | Không nhất thiết là leak; nhưng có thể là chính sách lưu giữ quá rộng hoặc thiếu invalidation. |

Trước khi sửa, hãy mô tả *vòng đời mong muốn*: “Khi component A bị hủy, không còn consumer A nào của luồng X”; “Khi mọi màn hình rời đi, polling Y phải dừng”; hoặc “Service trạng thái Z sống suốt phiên nhưng không được giữ dữ liệu của phiên cũ”.

## 3. Hiểu vòng đời subscription và nguồn dữ liệu

Một `Subscription` biểu diễn quyền nhận các thông báo từ Observable. Nó có thể dừng theo nhiều cách:

| Cách kết thúc | Điều xảy ra | Hệ quả thường gặp |
| --- | --- | --- |
| Nguồn gọi `complete()` | Subscription được đóng; teardown được thực thi. | HTTP trả xong, `of()`, `take(1)` khi đã nhận một giá trị. |
| Nguồn gọi `error(err)` | Subscription được đóng; teardown được thực thi. | HTTP lỗi mà chưa được phục hồi bằng `catchError`. |
| Consumer gọi `unsubscribe()` | Dừng theo dõi, chạy teardown; **không phát `complete` chỉ vì unsubscribe**. | Hủy theo vòng đời component, chuyển sang truy vấn khác. |
| `takeUntilDestroyed()` phát tín hiệu hủy theo DestroyRef | Đóng phần chuỗi được điều khiển khi context bị destroy. | Angular component/directive/service có vòng đời xác định. |
| `async` pipe hoặc `toSignal()` được dọn theo vòng đời phù hợp | Consumer tự bỏ subscription của mình. | Không cần `ngOnDestroy` thủ công cho subscription đó. |

**Nguồn hữu hạn** và **nguồn lâu sống** có mức rủi ro khác nhau:

```ts
import { HttpClient } from '@angular/common/http';
import { interval, of, Subject } from 'rxjs';

// Tự hoàn thành sau khi phát hết các giá trị.
const fixed$ = of(1, 2, 3);

// Có thể chạy vô hạn nếu không giới hạn hoặc unsubscribe.
const ticks$ = interval(1_000);

// Không tự complete chỉ vì component đã biến mất.
const events$ = new Subject<string>();

// HttpClient GET thường phát một kết quả rồi complete;
// code dưới đây giả định đã có biến http và productId:
// const request$ = http.get<Product>('/api/products/' + productId);
```

`HttpClient` thông thường là Observable hữu hạn: khi response thành công hoặc request lỗi, subscription kết thúc. Vì vậy việc không gọi `unsubscribe()` trên **một GET đã hoàn thành** không đồng nghĩa có leak kéo dài. Dù vậy, hủy GET khi component rời trang vẫn hữu ích: tránh công việc thừa và tránh dùng response cũ; một request bị treo hoặc chưa kết thúc vẫn giữ tài nguyên trong thời gian tồn tại.

`take(1)` cũng chỉ tự đóng **sau khi nhận được một giá trị**. Nếu nguồn không bao giờ phát hoặc không hoàn thành, subscription có thể tồn tại mãi. Đừng coi `take(1)` là chính sách vòng đời component trong mọi trường hợp.

### Hủy subscription khác hủy công việc ở máy chủ

`switchMap` hoặc `unsubscribe()` có thể làm Angular `HttpClient` abort request đang chờ ở phía trình duyệt. Điều đó **không đảm bảo** server rollback một giao dịch đã nhận, đặc biệt với lệnh ghi. Khi kiểm thử memory leak, ta xác minh consumer và tài nguyên client được giải phóng; không dùng kết quả đó để kết luận transaction server đã bị hủy.

## 4. Tái hiện lỗi: component đăng ký vào Subject sống lâu

Giả sử một service phát cập nhật giá từ nơi khác trong ứng dụng:

```ts
import { Injectable } from '@angular/core';
import { Subject } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class PriceEvents {
  private readonly priceSubject = new Subject<number>();

  readonly prices$ = this.priceSubject.asObservable();

  publish(price: number): void {
    this.priceSubject.next(price);
  }
}
```

Service được sở hữu bởi root injector và thường sống đến khi ứng dụng kết thúc. Đây là vòng đời hợp lệ cho nguồn dữ liệu chung.

### Component có lỗi: subscription không được dọn

```ts
import { Component, inject, signal } from '@angular/core';
import { PriceEvents } from './price-events';

@Component({
  selector: 'app-price-bad',
  standalone: true,
  template: `
    <p>Giá mới nhất: {{ price() ?? 'Chưa có' }}</p>
  `,
})
export class PriceBadComponent {
  private readonly prices = inject(PriceEvents);
  readonly price = signal<number | null>(null);

  constructor() {
    // Anti-pattern: không giữ Subscription, không có teardown.
    this.prices.prices$.subscribe(value => {
      this.price.set(value);
      console.log('PriceBadComponent nhận giá:', value);
    });
  }
}
```

Nếu router hoặc `@if` liên tục tạo/hủy `PriceBadComponent`, mỗi instance có thể tạo thêm một subscriber trong `PriceEvents`. Khi có cập nhật mới, các callback từ những instance đã bị hủy có thể vẫn chạy, và mỗi callback giữ lại tham chiếu tới instance tương ứng.

```text
Mở lần 1 -> tạo Component #1 -> Subject có 1 observer
Đóng #1    -> view bị hủy, observer vẫn nằm trong Subject
Mở lần 2 -> tạo Component #2 -> Subject có 2 observers
Đóng #2    -> cả hai observer vẫn còn
Mở lần 3 -> tạo Component #3 -> Subject có 3 observers
Giá đổi    -> có thể thấy 3 dòng log, dù chỉ 1 component hiện trên màn hình
```

Không phải cứ thấy log ba lần là đã chứng minh toàn bộ bộ nhớ tăng không giới hạn, nhưng đây là một **tín hiệu mạnh** để truy vết observer và component bị giữ sai vòng đời.

### Vì sao hủy component không tự unsubscribe mọi thứ?

Angular quản lý view, DI context và những tài nguyên đã tích hợp với vòng đời framework. Nhưng khi code tự gọi `subscribe()`, **subscription thủ công không tự động được liên kết với DestroyRef**. Cần nêu rõ cơ chế dọn, hoặc chọn API Angular tự quản lý subscription.

Việc gọi `this.prices.priceSubject.complete()` từ component cũng **không phải cách sửa**: Subject thuộc service chung, đóng nó có thể làm tất cả component khác mất nguồn dữ liệu. Hãy dọn **subscription của consumer**, không chấm dứt producer toàn ứng dụng để sửa lỗi vòng đời của một màn hình.

## 5. Quy trình phát hiện leak có bằng chứng

Đừng bắt đầu bằng việc thêm `takeUntilDestroyed()` vào tất cả pipeline một cách cơ học. Trước tiên, xác định leak xuất hiện trong thao tác nào và quan sát nó theo cách có thể lặp lại.

### Bước 1: Thiết kế một kịch bản có thể tái hiện

Ví dụ:

1. Tải ứng dụng và mở trang có component nghi ngờ.
2. Bật một chế độ phát giá hoặc một nguồn cập nhật có thể kiểm soát.
3. Mở rồi đóng component **20 lần** theo cùng một đường đi giao diện.
4. Sau mỗi lần đóng, phát một cập nhật có ID duy nhất hoặc ghi số consumer hiện còn đăng ký.
5. Kiểm tra có callback từ component đã hủy hay không.
6. Lặp lại sau khi sửa để so sánh cùng điều kiện.

Con số 20 lần chỉ là **kịch bản kiểm thử minh họa**; mục tiêu là tái hiện được xu hướng, không phải chờ đúng một ngưỡng mới coi là lỗi. Nếu việc điều hướng tạo nhiều request mà tất cả request đều hoàn thành và đối tượng sau đó được giải phóng, đó có thể là vấn đề hiệu năng hoặc gọi trùng chứ chưa phải leak.

### Bước 2: Ghi số subscription đang hoạt động ở đúng ranh giới

Trong giai đoạn chẩn đoán, thêm một operator đo khi nào có subscriber thực sự kết nối và khi nào chuỗi được dọn:

```ts
import {
  MonoTypeOperatorFunction,
  defer,
  finalize,
} from 'rxjs';

const activeByLabel = new Map<string, number>();

export function traceSubscriptions<T>(
  label: string,
): MonoTypeOperatorFunction<T> {
  return source$ => defer(() => {
    const nextCount = (activeByLabel.get(label) ?? 0) + 1;
    activeByLabel.set(label, nextCount);
    console.debug('[subscription OPEN]', label, nextCount);

    return source$.pipe(
      finalize(() => {
        const remaining = (activeByLabel.get(label) ?? 1) - 1;
        activeByLabel.set(label, remaining);
        console.debug('[subscription CLOSE]', label, remaining);
      }),
    );
  });
}
```

Gắn gần điểm consumer cần đo:

```ts
this.prices.prices$.pipe(
  traceSubscriptions('PriceBadComponent'),
).subscribe(value => this.price.set(value));
```

Trong ví dụ lỗi, mỗi lần mở có `OPEN` nhưng khi đóng không có `CLOSE`; số đếm tăng sau nhiều vòng. Sau khi sửa, mỗi vòng mở/đóng tạo một cặp `OPEN/CLOSE` và số consumer hiện hoạt động trở về mức mong đợi.

**Giới hạn của phép đo:** operator này đo **subscription qua điểm được đặt**, không đo trực tiếp số object trong heap, số TCP connection hay số lần producer thực thi. Nếu đặt trước/sau `shareReplay`, số đếm consumer và số subscription tới upstream có thể khác nhau. `finalize` cũng chạy khi luồng `complete` hoặc `error`, không chỉ khi `unsubscribe` do hủy component. Dùng log để khoanh vùng, sau đó xác minh nguyên nhân.

### Bước 3: Đối chiếu vòng đời Angular

Thêm ghi nhận tạm thời ở `ngOnDestroy` hoặc dùng `DestroyRef.onDestroy()` để biết chính xác thời điểm Angular hủy component:

```ts
import { DestroyRef, inject } from '@angular/core';

const destroyRef = inject(DestroyRef);
destroyRef.onDestroy(() => {
  console.debug('Angular đã destroy context của component');
});
```

Đoạn này nằm trong **injection context** của component/directive/service. Nếu log hủy xuất hiện nhưng subscription không đóng và callback vẫn chạy, có khả năng vòng đời RxJS đã bị tách khỏi vòng đời Angular.

### Bước 4: Chụp và so sánh bộ nhớ

Trong Chrome DevTools (hoặc công cụ Memory tương đương):

1. Tạo trạng thái nền ổn định, đóng các panel không cần thiết và tránh ghi log object lớn kéo dài.
2. Chụp **Heap snapshot** ban đầu sau khi trang đã ổn định.
3. Lặp lại thao tác mở/đóng component với cùng số lần.
4. Khi công cụ cho phép, yêu cầu garbage collection rồi chụp snapshot tiếp theo.
5. So sánh số instance của component, `Subscriber`, closure và object dữ liệu còn được giữ.
6. Với instance đáng nghi, xem **retaining path** để biết nó còn được giữ từ root nào: service, Subject, event listener, scheduler, cache hay biến global.

<u>Chỉ số cần chú ý:</u> *retained size* và đường tham chiếu giữ object có thể hữu ích hơn việc nhìn riêng kích thước heap tại một thời điểm. Bộ nhớ JavaScript có thể tăng do cache hợp lệ, warm-up hoặc chiến lược GC; một snapshot lớn hơn **chưa đủ** chứng minh memory leak.

Nếu thấy một component cũ còn sống theo đường `root service → Subject → subscriber callback → component`, và số instance tăng sau mỗi vòng điều hướng, bằng chứng mạnh hơn đáng kể. Đừng giữ tham chiếu tới component trong chính công cụ test, biến global hoặc log debug rồi nhầm đó là leak của ứng dụng.

### Bước 5: Kiểm tra nguồn gây công việc thừa

Sử dụng thêm các màn hình Network và Performance:

- **Network:** request còn chạy sau điều hướng, WebSocket mở thêm mỗi lần vào trang, polling liên tục khi không còn người dùng.
- **Performance:** callback hoặc timer vẫn hoạt động khi component không còn, CPU tăng theo số vòng mở/đóng.
- **Memory:** object bị giữ vượt vòng đời mong muốn, snapshot/retaining path hỗ trợ truy nguyên nhân.

Không có một tín hiệu duy nhất chứng minh tất cả. Cần kết hợp **log subscription, vòng đời component, heap và tác động thực tế**.

## 6. Cách sửa ưu tiên 1: `async` pipe sở hữu subscription của template

Nếu component chỉ cần hiển thị một Observable trong template, tránh `subscribe()` thủ công. Angular `AsyncPipe` đăng ký nguồn khi template sử dụng nó và tự hủy subscription khi view liên quan bị hủy; nó cũng xử lý khi tham chiếu Observable được bind thay đổi.

```ts
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { PriceEvents } from './price-events';

@Component({
  selector: 'app-price-async',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (price$ | async; as price) {
      <p>Giá mới nhất: {{ price }}</p>
    } @else {
      <p>Chưa có giá mới.</p>
    }
  `,
})
export class PriceAsyncComponent {
  private readonly service = inject(PriceEvents);
  readonly price$ = this.service.prices$;
}
```

`PriceAsyncComponent` không cần giữ biến `Subscription` và không cần tự gọi `unsubscribe()`. Khi component bị phá hủy, `AsyncPipe` dọn subscription.

**Chú ý dữ liệu:** điều kiện `@if (price$ | async; as price)` xem giá trị `0` là *falsy*, nên nếu 0 là một giá trị giá hợp lệ, template phải phân biệt “chưa có emission” với “giá bằng 0” theo cách khác, ví dụ sử dụng một union `{ kind: 'ready', price }` hoặc lưu giá trị vào biến local rồi kiểm tra `price !== null`. Mục tiêu của `AsyncPipe` là quản lý subscription, không phải tự giải quyết mọi chính sách trạng thái.

Ví dụ đầy đủ về trạng thái:

```ts
import { map, startWith } from 'rxjs';

type PriceView =
  | { kind: 'waiting' }
  | { kind: 'ready'; price: number };

const priceState$ = this.service.prices$.pipe(
  map((price): PriceView => ({ kind: 'ready', price })),
  startWith({ kind: 'waiting' } as PriceView),
);
```

Trong component có `service` như ở trên, template có thể đọc `priceState$ | async` rồi kiểm tra `kind`. Điều đó giúp không tạo số giả để ép UI hiển thị.

## 7. Cách sửa ưu tiên 2: `toSignal()` tự quản lý subscription theo injection context

Khi Angular template chủ yếu đọc Signal, dùng `toSignal()` để chuyển Observable sang Signal. Mặc định `toSignal` tạo subscription **ngay khi gọi** và tự hủy khi injection context tạo Signal bị hủy, trừ khi bạn yêu cầu chiến lược dọn thủ công.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { PriceEvents } from './price-events';

@Component({
  selector: 'app-price-signal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (price() !== null) {
      <p>Giá mới nhất: {{ price() }}</p>
    } @else {
      <p>Chưa có giá mới.</p>
    }
  `,
})
export class PriceSignalComponent {
  private readonly service = inject(PriceEvents);

  readonly price = toSignal(this.service.prices$, {
    initialValue: null as number | null,
  });
}
```

Trong ví dụ này, `toSignal()` được gọi ở field initializer của component, thuộc injection context. Khi Angular destroy component, subscription do `toSignal` sở hữu được dọn.

**Điểm cần nhớ:**

- Đừng gọi `toSignal(sameObservable$)` nhiều lần chỉ để đọc cùng một giá trị ở nhiều chỗ. Mỗi lời gọi có thể tạo **một subscription riêng**. Tạo một Signal rồi tái sử dụng nó trong template hoặc `computed`.
- `requireSync: true` chỉ phù hợp với nguồn **được bảo đảm phát đồng bộ** ngay khi subscribe; một `Subject` chưa có giá trị hoặc HTTP đang chờ không bảo đảm điều đó.
- Nếu không có `initialValue` và nguồn chưa phát, Signal có thể là `undefined`; template phải xử lý rõ.
- Tùy chọn `manualCleanup: true` thay đổi chính sách hủy mặc định; chỉ dùng khi bạn chủ động muốn subscription sống tới lúc Observable tự hoàn tất và biết ai sở hữu vòng đời đó.
- `toSignal` có thể ném lỗi khi đọc nếu Observable lỗi mà không được xử lý. Nếu UI cần một state lỗi có kiểu, hãy chuyển `error` thành giá trị `{ kind: 'failed' }` bằng `catchError` ở pipeline thích hợp.

## 8. Cách sửa ưu tiên 3: `takeUntilDestroyed()` cho tác dụng phụ chủ động

Không phải mọi subscription đều chỉ để hiển thị. Đôi khi component cần xử lý một sự kiện để gọi API, điều hướng hoặc phối hợp với thư viện bên ngoài. Khi cần `subscribe()` thủ công, hãy gắn vòng đời subscription với `DestroyRef`.

```ts
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { PriceEvents } from './price-events';
import { tap } from 'rxjs';

@Component({
  selector: 'app-price-managed',
  standalone: true,
  template: `
    <p>Số sự kiện giá đã nhận: {{ eventCount() }}</p>
  `,
})
export class PriceManagedComponent {
  private readonly service = inject(PriceEvents);
  private readonly destroyRef = inject(DestroyRef);

  readonly eventCount = signal(0);

  constructor() {
    this.service.prices$.pipe(
      tap(price => console.debug('Giá mới:', price)),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.eventCount.update(count => count + 1);
    });
  }
}
```

`takeUntilDestroyed(this.destroyRef)` gắn subscription vào vòng đời Angular component. Khi component bị hủy, cả chuỗi được unsubscribe, ngăn callback tiếp tục cập nhật `eventCount`. Truyền `DestroyRef` tường minh đặc biệt hữu ích khi pipeline được tạo trong method hoặc callback **ngoài injection context**.

### Vị trí toán tử có thể quyết định inner có được giải phóng không

Với luồng bậc cao có `switchMap`, đặt notifier dọn cả chuỗi **sau** phép flattening khi ý định là đóng cả inner:

```ts
import { switchMap } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Ở trong component có service, api và destroyRef.
const subscription = this.service.selection$.pipe(
  switchMap(id => this.api.watchChanges$(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(change => this.applyChange(change));
```

Khi `watchChanges$(id)` là Observable sống lâu, nếu chỉ hoàn tất **outer** trước `switchMap`, inner hiện tại có thể tiếp tục chạy. Vì vậy, cơ chế dọn cần bao phủ cả chuỗi có inner mà component sở hữu. Lưu ý: `switchMap` cũng unsubscribe inner cũ mỗi lần ID mới đến, nhưng **không tự đóng outer khi component bị destroy**.

### Mẫu cũ với `destroy$` và bẫy thường gặp

Trong code Angular cũ, bạn có thể gặp:

```ts
import { Subject, takeUntil } from 'rxjs';

private readonly destroy$ = new Subject<void>();

ngOnInit(): void {
  this.service.events$.pipe(
    takeUntil(this.destroy$),
  ).subscribe(value => this.consume(value));
}

ngOnDestroy(): void {
  this.destroy$.next();
  this.destroy$.complete();
}
```

Đây là các member của một component minh họa, không phải một file TypeScript độc lập. `takeUntil(notifier$)` phản ứng với **`next()` của notifier**, không phải chỉ vì notifier gọi `complete()`. Nếu chỉ gọi `this.destroy$.complete()` mà quên `next()`, cơ chế hủy mong muốn không diễn ra. Với Angular hỗ trợ API mới, `takeUntilDestroyed` thường đơn giản và ít boilerplate hơn.

## 9. `Subscription.add()` và teardown tùy biến

Trong một số tích hợp cũ hoặc thư viện không có sẵn `DestroyRef`, có thể tự quản lý nhóm subscription. Mẫu này hợp lệ nhưng đòi hỏi người sở hữu nhớ dọn đúng thời điểm:

```ts
import { OnDestroy } from '@angular/core';
import { Subscription } from 'rxjs';

export class LegacyConsumer implements OnDestroy {
  private readonly subscriptions = new Subscription();

  start(): void {
    this.subscriptions.add(
      someEvent$.subscribe(value => this.handle(value)),
    );
    this.subscriptions.add(
      anotherEvent$.subscribe(value => this.handleOther(value)),
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }
}
```

Đoạn code chỉ minh họa class quản lý subscription với `someEvent$`, `anotherEvent$`, `handle` và `handleOther` đã được định nghĩa ở ứng dụng. Nếu `start()` có thể được gọi nhiều lần, bạn vẫn phải ngăn đăng ký trùng hoặc dọn các subscription cũ theo nghiệp vụ; một nhóm `Subscription` không tự tránh duplicate.

### Teardown của Observable tùy biến

Khi viết `new Observable` để bọc timer, event listener hoặc API callback, **producer** phải trả về hàm dọn dẹp. Nếu thiếu teardown, consumer có gọi `unsubscribe()` cũng không thể ngắt tài nguyên ngoài đúng cách.

```ts
import { Observable } from 'rxjs';

function clockTicks(periodMs: number): Observable<number> {
  return new Observable<number>(subscriber => {
    let tick = 0;
    const timerId = setInterval(() => {
      subscriber.next(++tick);
    }, periodMs);

    // Chạy khi complete, error hoặc unsubscribe.
    return () => clearInterval(timerId);
  });
}

const subscription = clockTicks(1_000).subscribe(console.log);
// ...
subscription.unsubscribe(); // clearInterval được gọi.
```

Nếu nguồn là `ResizeObserver`, `WebSocket`, thư viện bản đồ hoặc plugin gọi callback, teardown tương ứng có thể là `disconnect()`, `removeEventListener()`, đóng kết nối hoặc gỡ callback, theo **quyền sở hữu tài nguyên** đã được thiết kế. Không phải lúc nào đóng kết nối chung cũng đúng: một subscriber rời đi không nên vô tình đóng tài nguyên còn được consumer khác sử dụng.

## 10. `shareReplay`, multicasting và rò rỉ tài nguyên nguồn

Một pipeline chia sẻ có thể làm giảm request trùng, nhưng chính sách giữ kết nối nguồn lại quyết định liệu công việc có tiếp tục khi không còn consumer.

### Nguồn vô hạn và `refCount`

```ts
import {
  interval,
  shareReplay,
  tap,
} from 'rxjs';

const liveValues$ = interval(1_000).pipe(
  tap(value => console.log('Nguồn phát:', value)),
  shareReplay({ bufferSize: 1, refCount: false }),
);
```

Nếu có subscriber bắt đầu kết nối `liveValues$` rồi tất cả unsubscribe, với `refCount: false` nguồn `interval` có thể **tiếp tục chạy** vì `shareReplay` không ngắt upstream chỉ do consumer về 0. Khi service còn giữ tham chiếu tới `liveValues$`, tài nguyên nguồn có thể sống lâu hơn mong muốn.

Nếu nhu cầu là “chạy nguồn chỉ khi có consumer”:

```ts
const liveWhileObserved$ = interval(1_000).pipe(
  tap(value => console.log('Nguồn đang được theo dõi:', value)),
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Với một nguồn chưa hoàn thành như `interval`, `refCount: true` giúp ngắt kết nối upstream khi subscriber cuối cùng rời đi. Khi có subscriber mới về sau, nguồn lạnh có thể được kết nối lại và chạy từ đầu. Điều này **không đồng nghĩa** tự động làm mới mọi cache HTTP: nguồn đã complete có thể tiếp tục có giá trị cache cho subscriber đến sau theo hành vi của `shareReplay`.

### Điểm cần kiểm tra ở pipeline chia sẻ

| Câu hỏi | Hệ quả nếu không xác định |
| --- | --- |
| Nguồn là HTTP hữu hạn hay WebSocket/interval sống lâu? | Chính sách lưu kết nối cần khác nhau. |
| Có ai giữ tham chiếu tới Observable chia sẻ sau khi màn hình đóng? | Service/root cache có thể còn giữ trạng thái hoặc upstream. |
| `refCount` là `true` hay `false`? | Quyết định ngắt nguồn khi số consumer về 0 đối với nguồn sống lâu. |
| Cache có dữ liệu nhạy cảm hoặc theo tài khoản không? | Cần invalidation và phân tách phiên; hủy view không tự xóa cache. |
| Vị trí `traceSubscriptions` trước hay sau `shareReplay`? | Đang đo một upstream dùng chung hay nhiều consumer phía dưới? |
| Khi đăng ký lại, nguồn có chạy lại không? | Có thể là hành vi mong muốn hoặc gây gọi HTTP lặp. |

**Không phải mọi subscription lâu sống đều là leak.** NgRx Store, root service theo dõi sự kiện hệ thống hoặc WebSocket dùng chung có thể được chủ đích giữ suốt phiên. Nhưng một pipeline không có consumer mà vẫn polling liên tục cần được đánh giá về vòng đời mong muốn, chi phí và trách nhiệm dọn.

## 11. Khi có higher-order Observable: hủy đúng lớp công việc

Các toán tử `switchMap`, `mergeMap`, `concatMap` và `exhaustMap` điều phối **inner subscriptions**. Khi phát hiện một luồng còn chạy sau khi component bị hủy, cần biết outer và inner thuộc quyền sở hữu nào.

```mermaid
flowchart TD
    UI["Angular component"] --> OUTER["selectedId$"]
    OUTER --> SW["switchMap"]
    SW --> INNER["watchChanges$(id) - nguồn sống lâu"]
    INNER --> STATE["Cập nhật state/template"]
    DESTROY["DestroyRef"] -.->|"takeUntilDestroyed sau switchMap"| SW
```

Những lỗi thường gặp:

1. **Subscription ngoài không được đóng:** `switchMap` chỉ hủy inner khi outer phát giá trị mới; nếu component rời đi mà outer còn subscription, chuỗi vẫn sống.
2. **Dọn outer nhưng bỏ quên inner:** đặt `takeUntil(notifier)` trước `switchMap` có thể làm outer complete nhưng giữ inner hiện tại đang chạy.
3. **Nested `subscribe()`:** mỗi lần outer phát lại tạo subscription con mà không có quan hệ teardown rõ ràng.

```ts
// Anti-pattern: subscription con tách khỏi subscription ngoài.
this.service.selectedId$.subscribe(id => {
  this.api.watchChanges$(id).subscribe(value => {
    this.render(value);
  });
});
```

Đoạn code sai không làm rõ cách hủy các `watchChanges$(id)` cũ khi ID đổi hoặc component bị hủy. Một cách diễn đạt đúng hơn:

```ts
this.service.selectedId$.pipe(
  switchMap(id => this.api.watchChanges$(id)),
  takeUntilDestroyed(this.destroyRef),
).subscribe(value => this.render(value));
```

Trong ngữ cảnh này, `switchMap` có nghĩa “chỉ theo dõi mục vừa chọn”. Với tác vụ cần xử lý **mọi sự kiện**, chọn toán tử khác theo ngữ nghĩa; việc dùng `switchMap` cho một `POST` tạo đơn hàng không chứng minh giao dịch cũ đã bị rollback khi unsubscribe. Dù chọn flattening nào, **vòng đời subscription chung** vẫn phải rõ.

## 12. NgRx, Signals và nguồn sống lâu: chọn đúng chủ sở hữu

Một store toàn ứng dụng thường tồn tại lâu hơn component. Đây không phải memory leak nếu nó đúng thiết kế. Rủi ro nằm ở việc component tạo **subscription riêng vào store** và không dọn, hoặc custom Effect/service duy trì tài nguyên mà không có chiến lược vòng đời.

### Với selector NgRx trong template

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { selectCartTotal } from './cart.selectors';

@Component({
  selector: 'app-cart-summary',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Tổng giỏ hàng: {{ total$ | async }}</p>
  `,
})
export class CartSummaryComponent {
  private readonly store = inject(Store);
  readonly total$ = this.store.select(selectCartTotal);
}
```

`AsyncPipe` sẽ ngừng theo dõi selector khi view bị hủy. Nếu chuyển selector sang Signal:

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context của component:
const total = toSignal(store.select(selectCartTotal), {
  initialValue: 0,
});
```

`initialValue: 0` chỉ đúng khi nghiệp vụ **biết chắc** tổng ban đầu bằng 0; nếu state chưa tải thì nên dùng `loading/ready/error` hoặc chọn Signal API của Store tương ứng nếu có trong phiên bản được dùng. Không dùng giá trị giả để lấp việc nguồn chưa phát.

### NgRx Effects có vòng đời khác component

Effects được đăng ký ở một injector/store scope và có thể **cố ý** chạy lâu. Một Effect theo dõi action có vòng đời dài không tự động là leak. Điều cần kiểm tra là:

- Effect được cung cấp ở root hay một feature scope, và vòng đời mong muốn của scope đó?
- Có tạo thêm manual subscription bên trong Effect mà không được quản lý không?
- Sau khi feature bị loại bỏ, tài nguyên ngoài như WebSocket/polling có dừng không theo thiết kế?
- `catchError` có được đặt ở inner request để một lỗi HTTP không làm cả luồng action ngừng hoạt động ngoài ý muốn?

Reducer có nhiệm vụ tính state mới, không nên tự tạo subscription hoặc tài nguyên ngoài. Trong ứng dụng Angular có nhiều nguồn đồng bộ và bất đồng bộ, chia rõ **owner của state**, **owner của tài nguyên** và **owner của consumer** giúp tránh cả leak lẫn cập nhật chồng chéo.

## 13. Kiểm thử teardown bằng Angular TestBed

Ta có thể kiểm tra việc một component đóng subscription ngay khi Angular destroy, không cần đợi trình duyệt GC. Ví dụ nguồn sau đây đếm số consumer đang hoạt động theo một Observable có teardown:

```ts
import { Injectable } from '@angular/core';
import { Observable, Subject } from 'rxjs';

@Injectable()
class TrackedEvents {
  private readonly source = new Subject<number>();
  active = 0;

  readonly events$ = new Observable<number>(subscriber => {
    this.active += 1;
    const inner = this.source.subscribe(subscriber);

    return () => {
      inner.unsubscribe();
      this.active -= 1;
    };
  });

  emit(value: number): void {
    this.source.next(value);
  }
}
```

Component dùng `takeUntilDestroyed`:

```ts
import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-tracked-consumer',
  standalone: true,
  template: `<span>{{ lastValue() }}</span>`,
})
class TrackedConsumer {
  private readonly events = inject(TrackedEvents);
  readonly lastValue = signal(0);

  constructor() {
    this.events.events$.pipe(
      takeUntilDestroyed(),
    ).subscribe(value => this.lastValue.set(value));
  }
}
```

Test vòng đời:

```ts
import { TestBed } from '@angular/core/testing';

describe('subscription lifecycle', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [TrackedEvents],
    });
  });

  it('đóng subscription khi component bị destroy', () => {
    const source = TestBed.inject(TrackedEvents);

    const fixture = TestBed.createComponent(TrackedConsumer);
    fixture.detectChanges();

    expect(source.active).toBe(1);
    source.emit(7);
    expect(fixture.componentInstance.lastValue()).toBe(7);

    fixture.destroy();
    expect(source.active).toBe(0);

    // Không còn subscriber của component này.
    source.emit(9);
    expect(fixture.componentInstance.lastValue()).toBe(7);
  });

  it('không tích lũy consumer qua nhiều vòng tạo/hủy', () => {
    const source = TestBed.inject(TrackedEvents);

    for (let i = 0; i < 5; i++) {
      const fixture = TestBed.createComponent(TrackedConsumer);
      fixture.detectChanges();
      expect(source.active).toBe(1);

      fixture.destroy();
      expect(source.active).toBe(0);
    }
  });
});
```

Đây là **test teardown**, không phải kiểm chứng rằng GC đã thu hồi một object trong heap. Trong test, code còn có thể giữ tham chiếu `fixture` hoặc `componentInstance` để kiểm tra, nên không dùng snapshot từ test này làm bằng chứng giải phóng bộ nhớ. Nhưng nếu `source.active` vẫn tăng sau mỗi lần `fixture.destroy()`, ta đã tìm được lỗi vòng đời subscription rõ ràng.

### Kiểm thử nguồn nóng bằng RxJS TestScheduler

Để xác minh `takeUntil` ngừng nhận sự kiện và đóng upstream đúng thời điểm, dùng marble test với thời gian ảo:

```ts
import { takeUntil } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('takeUntil teardown', () => {
  it('ngừng nhận giá trị khi notifier phát', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, expectObservable, expectSubscriptions }) => {
      const values$ = hot('-a-b-c-d-e-f-');
      const destroyed$ = hot('------x------');

      const result$ = values$.pipe(takeUntil(destroyed$));

      expectObservable(result$).toBe('-a-b-c|');
      expectSubscriptions(values$.subscriptions).toBe('^-----!');
    });
  });
});
```

Ở frame 6, notifier phát khiến subscription nguồn bị hủy; các sự kiện d/e/f sau đó không đến consumer. Nếu chỉ gọi `complete` trên notifier **mà không có `next`**, `takeUntil` không hủy source theo ý định này.

### Test nào cần thêm?

| Tình huống | Điều cần chứng minh |
| --- | --- |
| Component tạo/hủy một lần | Consumer đóng ngay sau destroy. |
| Component tạo/hủy nhiều lần | Số consumer không tích lũy. |
| Nguồn `Subject` phát sau khi view đã hủy | Callback cũ không tiếp tục sửa state. |
| `switchMap` đang có inner sống lâu | Hủy component cũng hủy inner hiện hành. |
| HTTP đang chờ | Hủy component khiến request client bị unsubscribe theo backend test. |
| `shareReplay(refCount: true)` với nguồn sống lâu | Upstream được dọn sau consumer cuối. |
| `shareReplay(refCount: false)` với nguồn sống lâu | Hiểu rõ vì sao upstream có thể tiếp tục chạy và có thực sự được phép không. |
| Service root theo dõi nguồn hệ thống | Subscription lâu sống có chủ đích; dọn đúng khi kết thúc owner. |
| Chuyển tài khoản | Cache/state theo tài khoản cũ không bị giữ hoặc hiển thị ngoài chính sách. |

## 14. Các bẫy chẩn đoán thường gặp

### Bẫy 1: chỉ cần thêm `unsubscribe()` cho mọi `HttpClient.get()`

Một GET hữu hạn thường hoàn thành và dọn subscription. Hủy chủ động khi component rời trang vẫn là thực hành tốt, nhưng **không giải thích mọi hiện tượng bộ nhớ tăng**. Phải tìm nguồn sống lâu, retained references hoặc cache giữ không đúng vòng đời.

### Bẫy 2: thấy `finalize()` chạy rồi coi đã giải phóng mọi object

`finalize` báo một subscription qua pipeline đã kết thúc. Service vẫn có thể giữ cache lớn, event listener riêng hoặc một subscription **khác**. Cần truy vết tài nguyên đúng owner.

### Bẫy 3: chỉ gọi `destroy$.complete()`

`takeUntil(destroy$)` yêu cầu notifier **phát `next()`** để dừng source. Hoàn tất notifier mà không phát giá trị không kích hoạt hành vi hủy mong muốn.

### Bẫy 4: dùng `shareReplay(1)` rồi tin rằng mọi subscriber rời đi thì nguồn ngừng

Phụ thuộc cấu hình `refCount` và tình trạng nguồn. Nguồn vô hạn với `refCount: false` có thể tiếp tục chạy; nguồn đã complete và cache có chính sách khác. Phải đo cả consumer và upstream.

### Bẫy 5: “Không thấy log nữa” nghĩa là chắc chắn không leak

Một callback có thể ngừng log nhưng object vẫn bị một registry hoặc cache giữ tham chiếu. Để xác nhận memory leak, xem vòng đời object và đường giữ trong heap khi cần.

### Bẫy 6: “Heap tăng” nghĩa là chắc chắn leak

GC không chạy theo mỗi lần đóng component; framework và trình duyệt có cache hợp lệ. Dùng thao tác lặp lại, snapshot sau điều kiện ổn định và retaining path thay cho một số đo duy nhất.

### Bẫy 7: đặt `takeUntilDestroyed` trước `switchMap` rồi nghĩ tất cả inner được dọn

Khi outer hoàn thành, `switchMap` có thể chờ inner hiện hành. Đặt dọn vòng đời cho **toàn chuỗi** sau flattening khi owner muốn dừng cả inner.

### Bẫy 8: tạo Observable mới liên tục trong template

Một getter tạo `http.get(...).pipe(...)` mới ở mỗi lần change detection có thể khiến `AsyncPipe` thay nguồn và đăng ký lại. Điều này tạo request thừa hoặc kết quả giật, chưa chắc là leak retained object. Hãy khai báo Observable ổn định dưới dạng field hoặc Signal/selector có chủ đích.

### Bẫy 9: dọn nhầm producer chung thay vì consumer riêng

Một component gọi `complete()` trên Subject toàn ứng dụng để ngăn callback của mình có thể phá các consumer khác. Hãy tách quyền sở hữu source và subscription rõ ràng.

### Bẫy 10: cố sửa mọi leak bằng scheduler hoặc debounce

`debounceTime` có thể giảm số emission nhưng **không tự đóng subscription** của component cũ. Scheduler điều khiển thời điểm xử lý, không thay thế teardown. Cần chẩn đoán đúng vòng đời, không chỉ làm log trông ít hơn.

## 15. Bài tập thực hành: màn hình giá trực tiếp bị chậm dần

**Bối cảnh:** Ứng dụng Angular có danh sách và trang chi tiết sản phẩm. Service root phát giá mới qua `Subject<number>` mỗi khi nhận thông báo từ nguồn bên ngoài. Người dùng mở/đóng màn hình chi tiết nhiều lần; mỗi lần mở component lại tự `subscribe()` và callback cập nhật một Signal. Sau nhiều vòng, một lần phát giá xuất hiện nhiều dòng log.

**Nhiệm vụ:**

1. Viết sơ đồ đường giữ tham chiếu giữa root service, Subject, subscription và component. Nêu điều kiện nào khiến component cũ không được GC thu hồi.
2. Tạo bản tái hiện bằng `PriceBadComponent` như trong bài, mở/đóng 10 lần. Theo dõi số callback khi service phát một giá mới. Phân biệt log tăng với bằng chứng từ heap.
3. Gắn operator `traceSubscriptions` vào đúng vị trí. Ghi lại số `OPEN` và `CLOSE` sau mỗi lượt. Giải thích vì sao không nên chỉ đo subscription sau `shareReplay` rồi suy ra số kết nối upstream.
4. Sửa theo **một trong hai hướng**: chuyển dữ liệu đọc đơn thuần sang `async` pipe/`toSignal()`; hoặc giữ subscription thủ công nhưng dùng `takeUntilDestroyed()` với `DestroyRef`.
5. Viết test Angular tạo/hủy component 5 lần và kiểm tra active subscription trở về 0 sau từng lần.
6. Nếu service sử dụng polling `interval` kết hợp `shareReplay`, cho biết điều gì xảy ra sau khi consumer cuối cùng rời đi với `refCount: true` và `refCount: false`.
7. Nâng cấp bài toán: người dùng chọn sản phẩm A rồi B, mỗi mã tạo một stream theo dõi giá. Dùng `switchMap` và đặt cơ chế dọn để đảm bảo chuyển ID ngừng theo dõi A, còn hủy component ngừng cả B.
8. Phân tích vì sao một `HttpClient.get()` hoàn thành bình thường có nguy cơ giữ bộ nhớ khác với một WebSocket hoặc Subject sống lâu.
9. Kiểm tra bằng DevTools Memory: làm thế nào để tránh giữ chính component trong biến global hoặc console khi so sánh retaining path?

**Tự đối chiếu:**

- “View đã bị hủy” không tự đồng nghĩa “mọi subscription thủ công đã được giải phóng”.
- Dấu hiệu thuyết phục là **số consumer còn hoạt động sai vòng đời**, callback sau destroy, hoặc object bị giữ bởi một nguồn sống lâu.
- `AsyncPipe`/`toSignal()` và `takeUntilDestroyed()` cung cấp các cơ chế teardown gắn với Angular, nhưng nguồn tùy biến cũng phải có hàm dọn tài nguyên đúng.
- `shareReplay` và các cache có thể có vòng đời dài hơn component; phải quyết định ngắt kết nối upstream và vô hiệu hóa cache theo nhu cầu.
- Kiểm thử subscription đóng và heap snapshot là **hai lớp bằng chứng bổ sung**, không thay thế nhau.

## 16. Checklist và tổng kết

Trước khi kết luận một thành phần đã hết memory leak, hãy xác nhận:

1. **Owner rõ ràng:** nguồn, subscriber và tài nguyên ngoài được sở hữu bởi component, service hay toàn phiên?
2. **Đường kết thúc đúng:** subscription complete, error hoặc unsubscribe theo vòng đời mong muốn; không còn callback không cần thiết sau destroy.
3. **Producer có teardown:** timer, listener, WebSocket, observer API hoặc nguồn tùy biến được dọn khi không còn ai sở hữu.
4. **Không nhầm luồng hữu hạn và vô hạn:** HTTP đã complete khác với polling/Subject sống lâu; `take(1)` không có bảo đảm tự dừng khi chưa nhận gì.
5. **Chia sẻ có chính sách:** `shareReplay`, cache và root store được giữ/ngắt theo yêu cầu thực tế, không chỉ theo mặc định vô tình.
6. **Angular quản lý consumer:** dùng `async` pipe/`toSignal()` cho dữ liệu trình bày, `takeUntilDestroyed()` cho subscription có tác dụng phụ; tránh nested subscribe thiếu teardown.
7. **Tách hủy client với server:** unsubscribe có thể ngừng HTTP client; không tự chứng minh giao dịch ghi trên máy chủ đã rollback.
8. **Bằng chứng kiểm thử:** tái hiện được, có log `OPEN/CLOSE`, test tạo/hủy nhiều lần, và khi cần có heap snapshot cùng retaining path chứng minh object không còn bị giữ sai.

**Nguyên tắc quan trọng nhất:** sửa memory leak không phải là thêm `unsubscribe()` một cách ngẫu nhiên, mà là **thiết kế đúng quyền sở hữu và vòng đời của mỗi nguồn, mỗi consumer và mỗi tài nguyên**, rồi xác minh các quan hệ ấy bằng phép đo và kiểm thử.
