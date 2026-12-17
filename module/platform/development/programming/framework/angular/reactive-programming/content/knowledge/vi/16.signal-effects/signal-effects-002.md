# Điều kiện tạo `effect` trong ngữ cảnh injection phù hợp

Trong **ANGULAR_REACTIVE_PROGRAMMING**, ứng dụng Angular phối hợp trạng thái đồng bộ của **Signals** với luồng bất đồng bộ của **RxJS** và công việc có tác dụng phụ trong **NgRx Effects**. Khi một Signal thay đổi, đôi khi ứng dụng cần đồng bộ một hệ thống bên ngoài: ghi cấu hình vào bộ nhớ trình duyệt, cập nhật thư viện biểu đồ hoặc dọn một timer đang hoạt động. Angular cung cấp `effect()` để đăng ký công việc phản ứng với những Signal được đọc trong callback. Tuy nhiên, có một điều kiện quan trọng: **mặc định, `effect()` phải được *tạo* trong injection context phù hợp, hoặc được cung cấp `Injector` tường minh**.

Bài này thuộc chương **Effect và side effect**, tập trung vào việc *tạo effect ở đâu*, *vì sao vị trí đó quyết định vòng đời*, *cách tạo effect khi không còn injection context* và *cách tránh biến effect thành cơ chế đồng bộ trạng thái hoặc gọi HTTP thiếu kiểm soát*. Mục đích là quản lý subscription, teardown và chuyển đổi trạng thái một cách có thể kiểm thử trong Angular.

## 1. Mục tiêu học tập

Học xong, bạn có thể:

1. Giải thích **injection context** là gì và vì sao `effect()` thường cần một context tại thời điểm khởi tạo.
2. Chỉ ra các vị trí tạo effect hợp lệ như **field initializer**, **constructor** và **provider factory**; nhận diện những callback thường không có injection context như `ngOnInit`, timer và Promise callback.
3. Sử dụng `inject(Injector)` với `effect(fn, { injector })` hoặc `runInInjectionContext(injector, fn)` khi tạo effect ở phương thức thông thường.
4. Phân biệt **thời điểm tạo effect** với **thời điểm callback effect thực thi**, và lý giải tại sao không được gọi `inject()` tùy tiện bên trong callback effect.
5. Quản lý tự động hoặc thủ công vòng đời bằng `DestroyRef`, `EffectRef.destroy()` và `onCleanup`.
6. Chọn đúng `computed`, `effect`, RxJS hay NgRx Effect theo chức năng, nhất là khi có I/O bất đồng bộ và yêu cầu hủy yêu cầu cũ.
7. Kiểm thử hành vi đăng ký, chạy lại khi dependency thay đổi và cleanup khi component bị hủy.

## 2. `effect()` làm gì?

`effect` đăng ký một callback phụ thuộc vào **những Signal được đọc trong lần chạy gần nhất**. Angular thực thi effect theo cơ chế scheduling của framework và chạy lại khi dependency có thay đổi có ý nghĩa.

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-effect-intro',
  standalone: true,
  template: `
    <button type="button" (click)="increment()">Tăng</button>
    <p>{{ count() }}</p>
  `
})
export class EffectIntroComponent {
  readonly count = signal(0);

  constructor() {
    effect(() => {
      console.log('Giá trị count:', this.count());
    });
  }

  increment(): void {
    this.count.update(value => value + 1);
  }
}
```

Khi Angular chạy callback, lệnh `this.count()` vừa **đọc giá trị hiện tại** vừa ghi nhận `count` là dependency. Khi `count` đổi, callback có thể được lên lịch chạy lại. `effect` khác một phép gán `const snapshot = count()`: snapshot chỉ chứa giá trị tại thời điểm đọc, không có đăng ký phản ứng.

**Điểm quan trọng về timing:** Lời gọi `effect(() => { ... })` **tạo và đăng ký effect**; nó không đồng nghĩa callback đã chạy đồng bộ ngay trong cùng lời gọi. Với component, effect được tích hợp với chu kỳ kiểm tra/thay đổi của Angular; effect cấp root có cơ chế scheduling khác. Không viết logic phụ thuộc vào giả định “`set()` xong là callback effect đã hoàn tất”.

### 2.1. `computed` và `effect` phục vụ hai mục đích khác nhau

| Nhu cầu | Công cụ | Ví dụ |
| --- | --- | --- |
| Cần một **giá trị dẫn xuất** đồng bộ | `computed` | `total = computed(() => quantity() * price())` |
| Cần **tác dụng phụ** khi một số Signal có giá trị mới | `effect` | Đồng bộ cấu hình với thư viện vẽ hoặc bộ nhớ trình duyệt |
| Cần xử lý luồng sự kiện, debounce hoặc hủy request | RxJS | `debounceTime`, `switchMap`, `takeUntilDestroyed` |
| Cần I/O theo action toàn ứng dụng | NgRx Effect/service | Gọi API, phát action success/failure |

`computed` tạo `Signal<T>` đọc được; `effect` trả về **`EffectRef`** để quản lý vòng đời, không phải Signal chứa kết quả. Tránh dùng effect để sao chép một Signal sang Signal khác nếu `computed` đã biểu diễn được quan hệ đó.

## 3. Injection context là gì?

**Dependency injection (DI)** giúp Angular cung cấp dịch vụ theo một hệ thống injector. **Injection context** là ngữ cảnh đồng bộ mà ở đó các API như `inject(Token)` biết đang sử dụng injector nào.

Một số vị trí thường có injection context:

- Field initializer của instance do Angular tạo (component, directive, injectable service).
- Constructor của class được Angular khởi tạo bằng DI.
- Provider factory hoặc factory của `InjectionToken` trong lúc Angular thực thi factory đó.
- Callback được gọi **đồng bộ** bằng `runInInjectionContext(injector, callback)`.

Một số vị trí **không tự động** có injection context:

- Phương thức lifecycle `ngOnInit`, `ngAfterViewInit`, `ngOnDestroy`.
- Event handler trong template, như `(click)="..."`, và phương thức được gọi tùy ý sau khi instance đã khởi tạo.
- Callback `setTimeout`/`setInterval`, Promise `then` hoặc phần code sau `await`.
- Hàm tiện ích thông thường được gọi ngoài phạm vi DI.

Một sự nhầm lẫn phổ biến là: “Hàm này nằm trong component, vậy ở đâu cũng gọi được `effect()` hoặc `inject()`”. **Không đúng**. Một component *được tạo bằng DI* không có nghĩa mọi lần gọi phương thức của component đều đang chạy trong injection context.

### 3.1. Vì sao `effect()` cần injector?

Effect không chỉ theo dõi Signal. Angular còn cần biết **ngữ cảnh chạy và quản lý vòng đời** của effect: ai sở hữu effect, lúc nào dọn effect và nó thuộc nhóm effect liên quan component hay nhóm chạy ở phạm vi rộng hơn. Injector giúp xác định những ranh giới đó.

Nếu gọi `effect()` mà không có injection context và không truyền tùy chọn `injector`, Angular báo lỗi runtime liên quan tới injection context (thường thuộc nhóm `NG0203`). Đừng sửa bằng cách “gọi lại ở một callback khác” mà không hiểu callback đó có còn context không.

## 4. Tạo effect trong field initializer: ngắn gọn, đúng vòng đời

Field initializer của class do Angular khởi tạo là nơi phù hợp để tạo effect phụ thuộc state của chính component:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-cart-count',
  standalone: true,
  template: `
    <button type="button" (click)="addOne()">Thêm một</button>
    <p>Số lượng: {{ count() }}</p>
  `
})
export class CartCountComponent {
  readonly count = signal(0);

  private readonly logEffect = effect(() => {
    console.log('Số lượng hiện tại:', this.count());
  });

  addOne(): void {
    this.count.update(value => value + 1);
  }
}
```

Ở ví dụ này, Angular đang tạo component nên field initializer có injection context. `count` được khai báo **trước** field effect; việc khởi tạo field trong TypeScript diễn ra theo thứ tự, do đó callback có thể tham chiếu state đã có. `logEffect` giữ `EffectRef` nhưng **không cần tự gọi `destroy()`** cho vòng đời mặc định: Angular tự dọn effect khi context sở hữu nó bị phá hủy.

**Không** tạo effect trên một class JavaScript thường bằng `new CartCountComponent()` ngoài Angular rồi kỳ vọng có DI context. Ví dụ component phải được Angular tạo; test tương ứng nên dùng `TestBed.createComponent()`.

## 5. Tạo effect trong constructor

Constructor của component, directive hoặc injectable service do Angular tạo cũng là vị trí đúng:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-selected-tab',
  standalone: true,
  template: `
    <button type="button" (click)="choose('overview')">Tổng quan</button>
    <button type="button" (click)="choose('activity')">Hoạt động</button>
    <p>Tab: {{ selectedTab() }}</p>
  `
})
export class SelectedTabComponent {
  readonly selectedTab = signal<'overview' | 'activity'>('overview');

  constructor() {
    effect(() => {
      console.log('Tab:', this.selectedTab());
    });
  }

  choose(tab: 'overview' | 'activity'): void {
    this.selectedTab.set(tab);
  }
}
```

Chữ ký thường gặp của Angular:

```ts
// Dạng sử dụng; Angular đã cung cấp hàm effect.
const ref = effect((onCleanup) => {
  // Đọc Signal, thực hiện side effect có chủ đích.
}, {
  // injector?: Injector,
  // manualCleanup?: boolean
});
```

`onCleanup` là **tham số callback tùy chọn**: nếu effect thiết lập tài nguyên cần dọn trước lần chạy sau hoặc khi bị hủy, callback có thể đăng ký hàm cleanup. Điều này khác với `EffectRef.destroy()` — phương thức chủ động dừng toàn bộ effect.

### 5.1. Injection context có phải điều kiện để *callback* chạy không?

Phải tách hai thời điểm:

1. **Khởi tạo effect:** lệnh `effect(...)` cần injection context hoặc một `Injector` được truyền rõ ràng.
2. **Chạy callback effect:** Angular chạy theo scheduler của effect; không được tự suy ra rằng callback đang có quyền gọi `inject()`.

Mẫu cần tránh:

```ts
import { effect, inject } from '@angular/core';
import { LoggerService } from './logger.service';

// KHÔNG NÊN: callback effect có thể chạy sau thời điểm tạo.
effect(() => {
  const logger = inject(LoggerService); // Phụ thuộc vào context sai chỗ.
  logger.log('Có thay đổi');
});
```

Mẫu nên dùng là **inject dependency khi đang có context**, rồi sử dụng instance đã nhận:

```ts
import { Component, effect, inject, signal } from '@angular/core';
import { LoggerService } from './logger.service';

@Component({
  selector: 'app-status-log',
  standalone: true,
  template: `<p>{{ status() }}</p>`
})
export class StatusLogComponent {
  private readonly logger = inject(LoggerService);
  readonly status = signal('idle');

  private readonly statusEffect = effect(() => {
    this.logger.log('Trạng thái: ' + this.status());
  });
}
```

`LoggerService` là ví dụ về một dịch vụ đã được cung cấp qua DI và có phương thức `log(message: string)`. Nếu không cần một dịch vụ thực, bạn có thể thay lời gọi bằng `console.log`. Không gọi `inject(LoggerService)` sau một `await`, trong callback timer hay trong callback effect chỉ vì code được khai báo bên trong component.

## 6. Vì sao `ngOnInit` không phải chỗ gọi `effect()` mặc định?

`ngOnInit` chạy khi Angular xử lý lifecycle hook, **không tự động là injection context**. Vì vậy mã sau là một anti-pattern:

```ts
import { Component, OnInit, effect, signal } from '@angular/core';

@Component({
  selector: 'app-bad-init',
  standalone: true,
  template: `<p>{{ query() }}</p>`
})
export class BadInitComponent implements OnInit {
  readonly query = signal('angular');

  ngOnInit(): void {
    // KHÔNG NÊN: thiếu injection context.
    effect(() => console.log(this.query()));
  }
}
```

Giải pháp **đơn giản nhất** là chuyển effect vào field initializer hoặc constructor nếu nó có thể được tạo ngay từ đầu. Chỉ dùng cách truyền injector tường minh khi cần thực sự tạo effect ở thời điểm muộn hơn.

### 6.1. Truyền `Injector` tường minh

```ts
import {
  Component, effect, inject, Injector, OnInit, signal
} from '@angular/core';

@Component({
  selector: 'app-delayed-effect',
  standalone: true,
  template: `<p>{{ query() }}</p>`
})
export class DelayedEffectComponent implements OnInit {
  private readonly injector = inject(Injector);
  readonly query = signal('angular');

  ngOnInit(): void {
    effect(() => {
      console.log('Query:', this.query());
    }, {
      injector: this.injector
    });
  }
}
```

`inject(Injector)` được gọi **trong field initializer**, lúc có context. Sau đó `ngOnInit` sử dụng **instance đã lưu** làm tùy chọn `injector` cho `effect`. Effect được tạo theo context của injector được truyền và mặc định được dọn khi context sở hữu nó bị hủy.

Đoạn mã này là một ví dụ hợp lệ về **khởi tạo muộn**, nhưng không phải lý do để luôn đợi đến `ngOnInit`. Việc tạo nhiều effect mỗi khi một phương thức chạy có thể khiến những effect trùng nhau tiếp tục hoạt động. Hãy quyết định rõ “tạo một lần”, “tạo khi bật tính năng” hay “thay effect cũ bằng effect mới”.

### 6.2. `runInInjectionContext`: đưa phần *đồng bộ* vào context

Một cách khác là gọi `runInInjectionContext(injector, fn)`:

```ts
import {
  Component, effect, inject, Injector,
  OnInit, runInInjectionContext, signal
} from '@angular/core';

@Component({
  selector: 'app-explicit-context',
  standalone: true,
  template: `<p>{{ value() }}</p>`
})
export class ExplicitContextComponent implements OnInit {
  private readonly injector = inject(Injector);
  readonly value = signal(1);

  ngOnInit(): void {
    runInInjectionContext(this.injector, () => {
      effect(() => console.log('Value:', this.value()));
    });
  }
}
```

`runInInjectionContext` làm cho những lời gọi cần injection context **trong callback đồng bộ** có thể sử dụng injector được chỉ định. Nó không giữ context vô thời hạn cho Promise/timer về sau:

```ts
// KHÔNG NÊN: đoạn sau await không còn injection context.
runInInjectionContext(injector, async () => {
  await Promise.resolve();
  effect(() => console.log('Không nên tạo theo cách này'));
});
```

Ví dụ chống mẫu trên giả định đã có biến `injector`. Nếu cần tạo effect **sau await**, giữ `Injector` từ trước và dùng `effect(fn, { injector })` ở lúc tạo, hoặc mở một `runInInjectionContext` **mới** quanh lời gọi đồng bộ tạo effect. Đừng mở một context rồi kỳ vọng nó đi theo mọi callback bất đồng bộ.

## 7. Bảng quyết định: có injection context tại nơi tạo effect không?

| Nơi gọi `effect()` | Có context mặc định? | Cách làm phù hợp |
| --- | --- | --- |
| Field initializer của Angular component/directive | Có khi Angular tạo instance. | `private readonly ref = effect(fn)`. |
| Constructor của Angular component/directive | Có. | `effect(fn)`. |
| Field initializer / constructor của injectable service do DI tạo | Có. | `effect(fn)`, cân nhắc scope service. |
| `useFactory` trong Angular providers | Có trong quá trình factory chạy. | Có thể tạo effect; xác định rõ owner và teardown. |
| Callback `runInInjectionContext(injector, () => ...)` | Có **trong phần đồng bộ của callback**. | Gọi `effect(fn)` tại đó. |
| `ngOnInit` và các lifecycle hook khác | Không mặc định. | Dùng injector đã lưu hoặc chuyển vào constructor. |
| Template event handler hoặc phương thức gọi từ event | Không mặc định. | Nếu cần tạo muộn, `effect(fn, { injector })`; tránh tạo mỗi click. |
| `setTimeout`/`setInterval` callback | Không mặc định. | Đưa injector tường minh; quản lý timer/effect. |
| Promise `then`, code sau `await` | Không mặc định. | Lưu injector và truyền khi tạo; không dựa vào context cũ. |
| Hàm tiện ích ngoài Angular | Không mặc định. | Nhận `Injector` từ caller hoặc yêu cầu caller gọi trong context. |

Bảng mô tả **điều kiện tại thời điểm lời gọi**. Nếu một callback vô tình được gọi đồng bộ bên trong `runInInjectionContext` thì nó có context trong lần gọi đó; nhưng không nên thiết kế API công khai dựa vào một ngữ cảnh ngầm khó thấy. Một hàm tiện ích đáng tin cậy nên công bố rõ yêu cầu context hoặc nhận `Injector`.

## 8. Thiết kế helper tái sử dụng có yêu cầu DI tường minh

Khi tạo các helper dùng chung, bạn có thể buộc caller sử dụng một injection context:

```ts
import {
  assertInInjectionContext, effect, EffectRef, Signal
} from '@angular/core';

export function createDebugEffect<T>(
  value: Signal<T>,
  label: string
): EffectRef {
  assertInInjectionContext(createDebugEffect);
  return effect(() => {
    console.debug(label, value());
  });
}
```

`assertInInjectionContext` giúp báo lỗi rõ hơn nếu helper được gọi ở nơi không phù hợp. Caller có thể gọi helper trong constructor hoặc field initializer của component do Angular tạo.

Một thiết kế khác nhận `Injector` tường minh, hữu ích khi gọi từ `ngOnInit` hoặc event handler:

```ts
import { effect, EffectRef, Injector, Signal } from '@angular/core';

export function createDebugEffectWithInjector<T>(
  value: Signal<T>,
  injector: Injector
): EffectRef {
  return effect(() => {
    console.debug('Value:', value());
  }, { injector });
}
```

Đối với helper tạo effect từ một event như nút “Bắt đầu theo dõi”, **giữ `EffectRef`** để chủ động hủy trước khi tạo lại. Nếu không, mỗi lần click có thể tạo thêm một effect theo dõi cùng Signal và ghi log/điều khiển DOM nhiều lần.

## 9. Vòng đời effect: ai là chủ sở hữu?

Một effect được tạo bình thường thông qua DI thường gắn với **context nơi nó được tạo**. Điều này có hậu quả đáng kể cho scope:

### 9.1. Effect trong component

Effect ở component/directive được quản lý theo vòng đời của component/directive. Khi view bị hủy, effect được dọn; nó không phải một consumer sống mãi.

### 9.2. Effect trong service cung cấp ở component

```ts
import { Component, effect, inject, Injectable, signal } from '@angular/core';

@Injectable()
export class WidgetTracker {
  readonly active = signal(false);

  constructor() {
    effect(() => {
      console.log('Widget active:', this.active());
    });
  }
}

@Component({
  selector: 'app-widget',
  standalone: true,
  providers: [WidgetTracker],
  template: `<p>Widget được quản lý theo component</p>`
})
export class WidgetComponent {
  // Việc inject này thực sự khởi tạo WidgetTracker và effect của service.
  private readonly tracker = inject(WidgetTracker);
}
```

Service `WidgetTracker` ở `providers` của component sử dụng injector có vòng đời gắn với component. Khi scope đó bị hủy, effect được dọn theo context tương ứng. `WidgetComponent` **inject `WidgetTracker`** để Angular khởi tạo service, do đó effect trong constructor của service mới được tạo. Chỉ khai báo provider mà không có consumer yêu cầu inject service chưa chắc đã tạo service/effect.

### 9.3. Effect trong root service

Nếu cùng service được cung cấp bằng `providedIn: 'root'` và được khởi tạo từ root injector, effect có thể sống cùng ứng dụng, **dù không còn widget hiển thị**. Đây là lựa chọn đúng nếu cần đồng bộ trạng thái toàn ứng dụng; cũng có thể gây lãng phí khi effect chứa polling hoặc kết nối dài hạn không còn cần.

**Phạm vi effect phụ thuộc context thực tế, không chỉ tên class.** Một service ở root, một service có provider trong component và một helper được gọi với injector khác nhau có thể có vòng đời khác nhau. Đừng giả định hủy component A sẽ ngắt mọi effect đang được service root sở hữu.

### 9.4. Phân biệt component effect và root effect

Angular phân biệt effect gắn với **component tree/change detection** và effect ở phạm vi **root**. Component effect được đồng bộ vào quá trình lifecycle/change detection liên quan view; root effect được lập lịch độc lập với cây component. Vì vậy:

- Không suy ra một thứ tự tuyệt đối giữa effect cấp root, việc render DOM và callback HTTP.
- Không dùng effect cấp root để thao tác trực tiếp vào DOM của một component đã có thể bị hủy.
- Khi cần tích hợp với DOM/layout, cân nhắc API gắn với render/lifecycle và môi trường browser phù hợp; tránh đo DOM từ callback effect bất kỳ.

## 10. `EffectRef.destroy()` và `manualCleanup`

Nếu cần ngừng một effect **trước khi component bị hủy**, giữ `EffectRef` và gọi `destroy()`:

```ts
import {
  Component, EffectRef, effect, inject, Injector, signal
} from '@angular/core';

@Component({
  selector: 'app-optional-tracking',
  standalone: true,
  template: `
    <button type="button" (click)="start()">Bắt đầu</button>
    <button type="button" (click)="stop()">Dừng</button>
    <p>{{ count() }}</p>
  `
})
export class OptionalTrackingComponent {
  private readonly injector = inject(Injector);
  private trackingRef: EffectRef | null = null;

  readonly count = signal(0);

  start(): void {
    // Không tạo trùng effect khi bấm Start nhiều lần.
    if (this.trackingRef) return;

    this.trackingRef = effect(() => {
      console.log('Tracking count:', this.count());
    }, { injector: this.injector });
  }

  stop(): void {
    this.trackingRef?.destroy();
    this.trackingRef = null;
  }
}
```

Lời gọi `start()` đến từ click handler, không có context mặc định, nên code truyền `Injector` đã lưu từ field initializer. `destroy()` dừng effect và kích hoạt cleanup đã đăng ký. Với cấu hình mặc định, Angular vẫn có thể tự hủy effect còn hoạt động khi context bị hủy; tham chiếu `trackingRef` ở đây chủ yếu giúp **dừng trước thời hạn**.

Tùy chọn `manualCleanup: true` chỉ nên dùng khi bạn **có chủ sở hữu chịu trách nhiệm rõ ràng gọi `destroy()`**. Nó tắt cơ chế tự đăng ký cleanup theo `DestroyRef` mặc định của context; nếu quên destroy, effect có thể sống lâu ngoài ý định.

```ts
import {
  DestroyRef, effect, inject, Injectable, Injector
} from '@angular/core';

@Injectable()
export class ManuallyOwnedEffect {
  private readonly injector = inject(Injector);
  private readonly destroyRef = inject(DestroyRef);

  private readonly ref = effect(() => {
    console.log('Effect được quản lý thủ công');
  }, {
    injector: this.injector,
    manualCleanup: true
  });

  constructor() {
    // Chủ động nối lại với vòng đời của injector sở hữu service.
    this.destroyRef.onDestroy(() => this.ref.destroy());
  }
}
```

Khối trên minh họa các câu lệnh cần đặt **trong injection context**, không phải mã chạy ở top-level một file thông thường. Nếu chỉ cần teardown theo vòng đời Angular mặc định, **không nên thêm `manualCleanup: true`** cho phức tạp.

## 11. `onCleanup`: dọn công việc của *mỗi lần chạy*

Effect có thể chạy nhiều lần trong cùng một vòng đời. Khi lần chạy A tạo timer/listener, lần chạy B không nên để lại tài nguyên của A.

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-timed-status',
  standalone: true,
  template: `
    <p>Nhịp: {{ tick() }}</p>
    <button type="button" (click)="setPeriod(500)">Nhanh</button>
    <button type="button" (click)="setPeriod(2000)">Chậm</button>
  `
})
export class TimedStatusComponent {
  readonly periodMs = signal(1_000);
  readonly tick = signal(0);

  private readonly timerEffect = effect((onCleanup) => {
    const period = this.periodMs();
    const handle = setInterval(() => {
      this.tick.update(value => value + 1);
    }, period);

    // Dọn interval cũ trước lần effect tiếp theo hoặc khi bị destroy.
    onCleanup(() => clearInterval(handle));
  });

  setPeriod(value: number): void {
    this.periodMs.set(value);
  }
}
```

Đây là **ví dụ minh họa rõ cơ chế cleanup**, không phải khuyến nghị dùng `setInterval` trong mọi component. Ở ứng dụng có SSR, việc tạo timer cần được giới hạn cho môi trường có browser hoặc đặt vào service phù hợp; nguồn thời gian RxJS với `takeUntilDestroyed` cũng có thể dễ kiểm thử hơn.

Phân biệt hai cấp dọn tài nguyên:

- **`onCleanup`**: dọn tài nguyên từ **lần chạy effect trước** trước khi chạy lại, và khi effect bị hủy.
- **`EffectRef.destroy()`** hoặc teardown của injection context: **dừng cả effect**, đồng thời xử lý cleanup liên quan.

Nếu bỏ `onCleanup`, mỗi lần đổi `periodMs` trong ví dụ có thể tạo một interval mới mà interval cũ vẫn chạy, làm bộ đếm tăng nhanh và gây leak. Chỉ hủy toàn bộ effect khi component biến mất là **không đủ** để dọn từng phiên của tác vụ dài hạn.

## 12. `effect` không tự hủy yêu cầu HTTP lỗi thời

Một lỗi thiết kế thường gặp là làm việc này:

```ts
// KHÔNG NÊN: giả định http là HttpClient đã inject.
effect(() => {
  const keyword = query();
  http.get('/api/search', { params: { q: keyword } })
    .subscribe(result => console.log(result));
});
```

Mỗi lần query thay đổi, effect có thể tạo **một subscription HTTP mới**, nhưng subscription cũ không tự bị hủy. Request cũ có thể hoàn thành muộn và ghi đè trạng thái mới, đồng thời một số subscription vẫn tồn tại sau khi màn hình không còn cần dữ liệu.

Để đồng bộ dữ liệu từ query sang HTTP, **RxJS `switchMap`** thường phù hợp hơn:

```ts
// search.state.ts
import { Injectable, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

interface SearchDto {
  items: readonly string[];
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly string[] }
  | { status: 'error'; query: string };

@Injectable()
export class SearchStateService {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  private readonly search$ = toObservable(this.query).pipe(
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(keyword => {
      if (keyword.length < 2) {
        return of<SearchState>({ status: 'idle' });
      }
      return this.http.get<SearchDto>('/api/search', {
        params: { q: keyword }
      }).pipe(
        map((dto): SearchState => ({
          status: 'success',
          query: keyword,
          items: dto.items
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          query: keyword
        })),
        startWith({
          status: 'loading',
          query: keyword
        } as SearchState)
      );
    })
  );

  readonly state = toSignal(this.search$, {
    initialValue: { status: 'idle' } as SearchState
  });

  changeQuery(value: string): void {
    this.query.set(value);
  }
}
```

Trong cấu trúc này, `toObservable` nối giá trị Signal sang Observable; `debounceTime` hạn chế request khi nhập nhanh; `switchMap` hủy subscription HTTP cũ khi từ khóa mới đến; `catchError` ở trong request để lỗi không làm chết toàn bộ luồng tìm kiếm; `toSignal` trả lại state đọc đồng bộ. **Không cần effect nào để gọi HTTP**.

Đây là một service được cung cấp trong injection context (ví dụ component `providers: [SearchStateService]`). `toSignal` cũng có yêu cầu injection context khi tạo consumer; đặt nó trong field initializer của service do Angular tạo là hợp lý.

**Lưu ý về hủy request:** Unsubscribe khỏi `HttpClient` request còn chờ thường abort request ở client, nhưng không bảo đảm server chưa nhận hoặc xử lý. Với API ghi dữ liệu, phải chọn chính sách điều phối công việc và idempotency phù hợp; `switchMap` không phải phép hoàn tác server.

### 12.1. Khi buộc phải dùng effect với công việc bất đồng bộ

Nếu một API imperative chỉ có Promise hoặc cung cấp hàm start/stop, `onCleanup` giúp tránh cập nhật lỗi thời. Ví dụ khung khái niệm:

```ts
import { isPlatformBrowser } from '@angular/common';
import {
  Component, effect, inject, PLATFORM_ID, signal
} from '@angular/core';

@Component({
  selector: 'app-imperative-search',
  standalone: true,
  template: `<p>{{ query() }}</p>`
})
export class ImperativeSearchComponent {
  readonly query = signal('');
  private readonly isBrowser = isPlatformBrowser(inject(PLATFORM_ID));

  private readonly requestEffect = effect((onCleanup) => {
    const keyword = this.query().trim();
    if (!this.isBrowser || keyword.length < 2) return;

    const controller = new AbortController();
    let active = true;

    onCleanup(() => {
      active = false;
      controller.abort();
    });

    void fetch('/api/search?q=' + encodeURIComponent(keyword), {
      signal: controller.signal
    })
      .then(response => {
        if (!response.ok) throw new Error('HTTP ' + response.status);
        return response.json();
      })
      .then(data => {
        if (active) console.log('Kết quả còn hợp lệ:', data);
      })
      .catch(error => {
        if (active && (error as Error).name !== 'AbortError') {
          console.error(error);
        }
      });
  });
}
```

Đoạn trên **không có tính năng debounce và chưa biểu diễn loading/error thành state**, chỉ minh họa cleanup/abort; nó không thay thế pipeline RxJS hoàn chỉnh. Trong code thực, cần truyền dữ liệu đã được kiểm tra kiểu, xử lý backend và bảo đảm không có response cũ ghi đè state mới. Vì thế khi dùng Angular `HttpClient`, hãy ưu tiên operator flattening như `switchMap` ở tầng stream thay cho việc tạo subscribe lồng nhau trong effect.

## 13. Đọc dependency trong effect và `untracked`

Effect theo dõi **những Signal thực sự được đọc trong lần chạy hiện tại**, giống cơ chế dependency động của `computed`:

```ts
import { Component, effect, signal } from '@angular/core';

@Component({
  selector: 'app-effect-dependencies',
  standalone: true,
  template: `<p>{{ active() }}</p>`
})
export class EffectDependenciesComponent {
  readonly active = signal(false);
  readonly description = signal('A');

  constructor() {
    effect(() => {
      if (this.active()) {
        console.log(this.description());
      }
    });
  }
}
```

Trong lần chạy mà `active()` bằng `false`, callback **không đọc `description()`**, nên thay đổi `description` có thể không làm effect chạy lại. Sau khi `active` thành `true`, lần chạy mới đọc `description` và bắt đầu theo dõi nó.

Khi một giá trị chỉ dùng để log **phụ trợ** và không nên trở thành dependency, dùng `untracked`:

```ts
import { Component, effect, signal, untracked } from '@angular/core';

@Component({
  selector: 'app-effect-untracked',
  standalone: true,
  template: `<p>{{ count() }}</p>`
})
export class EffectUntrackedComponent {
  readonly count = signal(0);
  readonly debugLabel = signal('Số lượng');

  constructor() {
    effect(() => {
      const current = this.count(); // Dependency.
      const label = untracked(() => this.debugLabel());
      console.log(label, current);
    });
  }
}
```

Đổi `debugLabel` một mình không phải lý do làm effect chạy lại, vì lần đọc ấy đã được bọc `untracked`. Nhưng `untracked` không biến callback thành thuần, cũng không trì hoãn hoặc hủy I/O. Nó chỉ **kiểm soát tập dependency được ghi nhận**.

## 14. Tránh đồng bộ hóa Signal bằng effect khi có thể dùng `computed`

Mẫu phản diện:

```ts
const firstName = signal('Lan');
const lastName = signal('Nguyễn');
const fullName = signal('');

// KHÔNG NÊN: tạo một state ghi được chỉ để sao chép giá trị dẫn xuất.
effect(() => {
  fullName.set(lastName() + ' ' + firstName());
});
```

Thiết kế tốt hơn:

```ts
import { computed, signal } from '@angular/core';

const firstName = signal('Lan');
const lastName = signal('Nguyễn');
const fullName = computed(() => lastName() + ' ' + firstName());

console.log(fullName()); // Nguyễn Lan
```

Lý do: phép ghép tên là **giá trị dẫn xuất**, không phải tác dụng phụ cần scheduler/cleanup. Tạo thêm writable Signal khiến ứng dụng có hai nguồn sự thật và có thể gặp trạng thái cập nhật chậm hoặc vòng phụ thuộc. Với việc cần cho phép người dùng ghi đè một giá trị nhưng vẫn suy ra mặc định theo nguồn, cân nhắc `linkedSignal` thay vì copy state bằng effect.

Đừng lạm dụng option hoặc cơ chế khác để ép effect ghi vào Signal. Mục tiêu là **đặt trách nhiệm đúng nơi**: `computed` cho tính toán thuần, `effect` cho tích hợp imperative khi thật sự cần.

## 15. Angular và NgRx: ranh giới ownership

Trong NgRx, **selector** là công thức thuần suy ra state; **Effect** xử lý action và tác vụ bất đồng bộ. Angular `effect` là một cơ chế khác, chủ yếu phản ứng khi Signal dependency đổi, nhưng đều cần ranh giới quyền sở hữu và vòng đời rõ ràng.

Ví dụ luồng nghiệp vụ:

```text
Người dùng bấm Lưu
        │
        ▼
Component event handler / dispatch action
        │
        ▼
NgRx Effect hoặc service gọi HTTP ───> success/failure
        │                                   │
        └──────────────> Store/Signal <──────┘
                                      │
                                      ▼
                             selector/computed (thuần)
                                      │
                                      ▼
                                 Angular template

Angular effect (nếu có): đồng bộ state với hệ thống imperative
                        theo một scope/lifecycle đã chọn.
```

Điều kiện injection context của Angular `effect` **không đồng nghĩa** NgRx Effect có thể được tạo hoặc quản lý bất cứ lúc nào theo logic component. NgRx Effects được đăng ký theo DI/configuration của feature hoặc ứng dụng; khi một component hủy subscription vào Store, nó không tự động hủy tác vụ HTTP mà một NgRx Effect ở scope lớn hơn đang chạy.

Nếu yêu cầu bất đồng bộ phải dừng khi view bị hủy, hãy xác định owner (component service, route scope, action cancel, khóa phiên) và kiểm thử ngắt request. Đừng trông chờ `DestroyRef` của một component sẽ dọn mọi tác vụ trong root service.

## 16. Kiểm thử điều kiện tạo effect và lifecycle

Một bộ test hữu ích cần xác nhận ba lớp: **nơi tạo**, **thời điểm chạy lại** và **cleanup**. Tránh khẳng định số lần chạy dựa vào mỗi lệnh `set()` đồng bộ, vì Angular có thể gộp các cập nhật theo quá trình stabilization.

### 16.1. Test component effect tạo trong injection context

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  selector: 'app-effect-test-host',
  standalone: true,
  template: `<p>{{ value() }}</p>`
})
class EffectTestHostComponent {
  readonly value = signal(0);
  readonly observed: number[] = [];

  constructor() {
    effect(() => {
      this.observed.push(this.value());
    });
  }
}

it('tạo trong constructor và quan sát giá trị mới', () => {
  TestBed.configureTestingModule({
    imports: [EffectTestHostComponent]
  });

  const fixture = TestBed.createComponent(EffectTestHostComponent);
  fixture.detectChanges();

  expect(fixture.componentInstance.observed).toEqual([0]);

  fixture.componentInstance.value.set(1);
  fixture.detectChanges();
  expect(fixture.componentInstance.observed).toEqual([0, 1]);

  fixture.destroy();
});
```

Callback effect ở ví dụ test có thao tác `push` vào mảng để **quan sát kết quả kiểm thử**, không phải mẫu thiết kế production. Tùy phiên bản Angular và môi trường test, effect có thể cần một vòng change detection/flush phù hợp mới được thực thi. Test nên điều khiển Angular testing lifecycle thay vì dùng `setTimeout` thật để “đợi” effect.

### 16.2. Kiểm tra helper được tạo trong injection context

```ts
import {
  effect, EffectRef, signal
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

it('tạo effect trong TestBed.runInInjectionContext', () => {
  TestBed.configureTestingModule({});
  const counter = signal(0);

  // Context tồn tại trong callback đồng bộ được truyền vào.
  const ref: EffectRef = TestBed.runInInjectionContext(() =>
    effect(() => console.log('Counter:', counter()))
  );

  expect(ref).toBeDefined();
  ref.destroy();
});
```

`TestBed.runInInjectionContext` là cách rõ ràng để kiểm tra các API yêu cầu context mà không phải tạo cả component khi không cần. Đoạn kiểm thử không khẳng định callback effect đã chạy tại thời điểm `expect(ref)`: **tạo thành công EffectRef** và **thực thi callback** là hai bước khác nhau.

### 16.3. Kiểm thử `onCleanup` khi dependency đổi và component bị hủy

```ts
import { Component, effect, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

const cleanupCalls: string[] = [];

@Component({
  selector: 'app-cleanup-test',
  standalone: true,
  template: `<p>{{ period() }}</p>`
})
class CleanupTestComponent {
  readonly period = signal('slow');

  constructor() {
    effect(onCleanup => {
      const current = this.period();
      onCleanup(() => cleanupCalls.push(current));
    });
  }
}

it('dọn phiên chạy trước và phiên cuối khi destroy', () => {
  cleanupCalls.length = 0;
  TestBed.configureTestingModule({
    imports: [CleanupTestComponent]
  });
  const fixture = TestBed.createComponent(CleanupTestComponent);

  fixture.detectChanges(); // Lần chạy đầu: slow.
  fixture.componentInstance.period.set('fast');
  fixture.detectChanges(); // Dọn slow rồi chạy fast.

  expect(cleanupCalls).toEqual(['slow']);

  fixture.destroy(); // Dọn phiên fast.
  expect(cleanupCalls).toEqual(['slow', 'fast']);
});
```

Test này xác nhận cleanup của **từng lần chạy**, không chỉ teardown cuối cùng. Nếu thay callback bằng `setInterval`, cần thêm kiểm tra sau khi hủy thì timer không còn phát; tránh để timer thật chạy xuyên qua nhiều test.

### 16.4. Test ngữ cảnh sai và cách sửa

Một test có thể tạo effect trong `ngOnInit` mà không có injector và xác nhận lỗi injection context; test đối chứng tạo effect với `{ injector: this.injector }` và xác nhận không lỗi. Không nên phụ thuộc vào **nguyên văn thông điệp lỗi** nếu phiên bản Angular có thể thay đổi wording. Tập trung kiểm tra *hành vi* — có context hợp lệ hay không và effect có được dọn khi owner bị hủy không.

Đối với code bất đồng bộ, thêm test khởi chạy query A, chuyển sang B trước khi A hoàn thành, rồi kiểm tra **result A không ghi đè B** và request cũ có teardown. Các kiểm thử request nên dùng `HttpTestingController` cùng pipeline RxJS thay vì phải giả lập network thực.

## 17. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Lỗi injection context khi gọi `effect` trong `ngOnInit`. | Lifecycle hook không tự động có context. | Tạo trong field/constructor hoặc truyền `Injector`. |
| Gọi `inject()` trong callback effect bị lỗi. | Callback thực thi sau thời điểm tạo, không có DI context theo suy luận của người viết. | Inject dependency trước khi tạo effect, dùng instance đã lưu. |
| `runInInjectionContext` bọc callback `async` nhưng vẫn lỗi sau `await`. | Injection context chỉ tồn tại trong phần chạy đồng bộ. | Truyền injector tường minh ở thời điểm tạo muộn. |
| Bấm Start nhiều lần làm log nhân lên. | Mỗi click tạo thêm một EffectRef mà không destroy cũ. | Lưu một ref, chống tạo trùng và chủ động destroy. |
| Đổi cấu hình timer làm nhiều timer cùng chạy. | Quên `onCleanup` cho lần chạy trước. | Cleanup timer/listener/subscription khi dependency thay đổi. |
| Rời màn hình nhưng root effect vẫn chạy. | Owner là root service thay vì component. | Chọn scope service phù hợp hoặc cơ chế stop theo nghiệp vụ. |
| UI cập nhật nhưng effect chưa chạy ngay trong `set()`. | Effect chạy theo scheduler của Angular. | Không suy luận callback chạy đồng bộ, dùng testing lifecycle. |
| Effect tạo một request mỗi lần Signal đổi; response cũ ghi đè mới. | Subscribe HTTP trong effect nhưng không cancel. | Dùng RxJS `switchMap` và cleanup theo owner. |
| Có vòng lặp cập nhật nhiều Signal. | Dùng effect sao chép state thay vì `computed`. | Chọn nguồn sự thật, dùng computed/selector cho giá trị suy ra. |
| Đọc một Signal phụ làm effect chạy lại không mong muốn. | Đã ghi nhận dependency ngoài ý định. | Dùng `untracked` cho giá trị thực sự không cần theo dõi. |
| SSR lỗi vì `window`/`localStorage` không tồn tại. | Side effect giả định môi trường browser. | Dùng `isPlatformBrowser` hoặc tích hợp phía client đúng lifecycle. |
| Test tạo effect bằng `new Component()` thất bại. | Class không được Angular khởi tạo trong DI context. | Dùng `TestBed.createComponent` hoặc `runInInjectionContext`. |

## 18. Bài tập thực hành

### Bài 1 — Xác định vị trí tạo effect

Cho các vị trí sau: (a) field initializer trong component; (b) constructor của service do Angular inject; (c) `ngOnInit`; (d) callback `setTimeout`; (e) callback đồng bộ trong `runInInjectionContext(injector, fn)`; (f) sau `await` trong callback đó. Với mỗi vị trí, hãy xác định **có injection context mặc định hay không**, và cách sửa nếu không.

### Bài 2 — Sửa lỗi `ngOnInit`

Một component có `readonly query = signal('angular')` và đang gọi `effect(() => console.log(this.query()))` trong `ngOnInit`. Viết hai cách sửa: chuyển effect vào constructor; hoặc giữ trong `ngOnInit` bằng cách lưu `Injector` sớm và truyền `{ injector }`.

### Bài 3 — Quản lý Start/Stop

Người dùng bật chế độ log bằng nút Start và tắt bằng Stop. Một component có `count` Signal và `Injector`. Viết code bảo đảm Start lặp lại **không tạo nhiều effect**, Stop gọi `EffectRef.destroy()`, Start sau Stop có thể tạo một effect mới. Vì sao không dùng `manualCleanup: true` nếu không cần?

### Bài 4 — Dọn timer theo phiên

Signal `periodMs` thay đổi từ 1.000 sang 500. Một effect tạo `setInterval` theo `periodMs()`. Hãy chỉ ra vị trí đăng ký `onCleanup` và những lần cleanup nào xảy ra khi đổi period và khi component bị hủy. Điều gì xảy ra nếu chỉ clear interval khi `ngOnDestroy`?

### Bài 5 — Tránh I/O trong effect khi có luồng tìm kiếm

Người dùng liên tục thay đổi `query`, yêu cầu chỉ hiển thị response của từ khóa mới nhất, có loading/success/error và hủy request cũ khi phù hợp. Chọn giữa `effect(() => http.get(...).subscribe())` và pipeline `toObservable(query).pipe(debounceTime(...), switchMap(...))`. Viết sơ đồ quyền sở hữu và test quan trọng nhất.

### Bài 6 — Chọn scope effect

Ứng dụng có một service `providedIn: 'root'` dùng effect để đồng bộ cấu hình toàn ứng dụng; một widget khác dùng effect để điều khiển thư viện biểu đồ chỉ tồn tại khi widget mở. Hai effect nên được tạo ở scope nào và được hủy lúc nào? Nếu thư viện biểu đồ cần DOM browser, cần thêm điều kiện nào?

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. (a), (b) có injection context khi Angular tạo instance; (e) có trong callback đồng bộ. (c), (d), (f) không có context mặc định. Chuyển lời gọi vào constructor/field hoặc truyền `Injector` đã lấy sớm. Sau `await` không được dựa vào context trước await.
2. Cách một: `constructor() { effect(() => console.log(this.query())); }`. Cách hai: `private readonly injector = inject(Injector); ngOnInit() { effect(() => console.log(this.query()), { injector: this.injector }); }`.
3. Lưu `EffectRef | null`, Start kiểm tra có ref trước khi `effect(fn, { injector })`, Stop gọi `ref?.destroy()` rồi đặt `null`. `manualCleanup` không cần vì default tự dọn khi context bị hủy; nếu bật manual cleanup mà quên `destroy()` có thể leak.
4. Trong callback `effect(onCleanup => { const ms = periodMs(); const id = setInterval(..., ms); onCleanup(() => clearInterval(id)); })`. Khi period đổi, dọn interval cũ trước khi lập interval mới; khi owner bị hủy, dọn interval cuối. Nếu chỉ clear lúc destroy, các interval cũ vẫn chạy chồng nhau giữa những lần đổi period.
5. Ưu tiên RxJS `switchMap`, không subscribe lồng nhau trong effect. `query Signal → toObservable → debounce → switchMap HTTP → state Observable → toSignal/AsyncPipe`; dùng `HttpTestingController` kiểm tra A bị hủy khi B đến, response cũ không ghi đè B và lỗi không làm hỏng lần tìm tiếp.
6. Cấu hình toàn ứng dụng có thể do root service sở hữu với cleanup theo ứng dụng; widget chart nên do component hoặc service scope của widget sở hữu để dọn khi widget rời. Với DOM, phải kiểm tra platform browser, element tồn tại đúng pha render và dọn instance chart khi owner hủy; effect cấp root không nên giữ tham chiếu DOM của widget.

</details>

## 19. Checklist trước khi gọi `effect()`

Hãy tự hỏi: **Có cần side effect thật sự không, hay `computed` đã đủ? Lời gọi `effect` đang ở field initializer/constructor hoặc có `Injector` tường minh chưa? Nếu dùng `runInInjectionContext`, lệnh tạo có ở trong đoạn đồng bộ không? Ai sở hữu effect — component, feature hay root service? Callback có đọc đúng Signal dependency, có `untracked` hợp lý và tránh `inject()` muộn không? Mỗi lần chạy có tạo timer, listener, subscription hoặc yêu cầu cần `onCleanup` không? Có cần chủ động `EffectRef.destroy()` không? Công việc bất đồng bộ có chính sách hủy request cũ, lỗi và xác nhận server riêng không?**

**Kết luận:** `effect()` là cầu nối từ trạng thái Signal sang những tác dụng phụ có chủ đích, nhưng **việc *tạo* effect phải diễn ra trong injection context phù hợp hoặc có `Injector` tường minh**. Constructor và field initializer do Angular khởi tạo là lựa chọn trực tiếp nhất; `ngOnInit`, event handler và callback bất đồng bộ thường cần injector đã lưu. Khi xác định rõ ownership, `onCleanup`, `EffectRef.destroy()` và ranh giới giữa `computed`/RxJS/NgRx, ứng dụng Angular có thể kết hợp dữ liệu đồng bộ, bất đồng bộ mà không tạo effect trùng, không để sót tài nguyên và có thể kiểm thử các thay đổi trạng thái.
