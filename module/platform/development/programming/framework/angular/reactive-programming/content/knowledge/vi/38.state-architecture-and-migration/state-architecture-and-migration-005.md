# Di trú component subscribe thủ công sang mô hình quản lý vòng đời rõ

Trong **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Ở chương **Di trú và kiến trúc**, một công việc thường gặp là chuyển từ component cũ có nhiều lời gọi `subscribe()` thủ công sang kiến trúc mà **mỗi subscription có owner, thời điểm kết thúc và nhiệm vụ rõ ràng**.

Vấn đề không đơn giản là “thay mọi `subscribe()` bằng `AsyncPipe`”. Có subscription chỉ để hiển thị dữ liệu, có subscription thực hiện side effect, có request HTTP cần **hủy khi query/route đổi**, có lệnh Save **không được bỏ** khi rời trang và có stream dài hạn thuộc service hoặc Store. Nếu chuyển máy móc, ta có thể hết memory leak nhưng lại làm mất lệnh ghi, hiển thị kết quả lỗi thời, tạo hai HTTP request hoặc thay đổi UX loading/error.

**Mục tiêu di trú:** chuyển từ *“component tự quản lý hàng loạt subscription rời rạc”* sang *“trạng thái được dẫn xuất từ một nguồn có chủ sở hữu, view sử dụng API reactive phù hợp, side effect được cleanup đúng vòng đời và cancellation được thiết kế theo nghiệp vụ”*.

> **Nguyên tắc:** Mỗi luồng phải trả lời được **Ai tạo? Ai subscribe? Ai hủy? Hủy khi nào? Khi bị hủy có mất dữ liệu hoặc side effect quan trọng không?** Nếu không trả lời được năm câu này, việc thay cú pháp chưa phải hoàn tất migration.

Các ví dụ dùng Angular standalone components với cú pháp template control flow hiện đại, Signals và các API từ `@angular/core/rxjs-interop`; cách cung cấp providers và một số hành vi scheduling có thể phụ thuộc phiên bản Angular của dự án. Bài độc lập, tự chứa từ code cũ đến code mới, phương án test và checklist triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **nested subscribe**, subscription chỉ để đồng bộ field, subscription không teardown và request race trong legacy Angular components.
2. Lập **bản đồ ownership** cho UI read model, HTTP GET, form input, router params, WebSocket, timer, command Save và state chia sẻ.
3. Quyết định khi nào dùng `AsyncPipe`, `toSignal`, `takeUntilDestroyed`, `DestroyRef`, facade/component-scoped service, ComponentStore/SignalStore hoặc NgRx Store/Effects.
4. Đổi code `subscribe(value => this.items = value)` thành **Observable view model** hoặc **Signal read model** mà không nhân đôi nguồn state.
5. Tạo pipeline declarative `route + form → switchMap(GET) → loading/success/error`, hủy request cũ khi query/route thay đổi.
6. Phân biệt **teardown khi consumer destroy** với **hủy inner do `switchMap`** và với **server rollback**.
7. Giữ side effect imperative hợp lệ nhưng gắn nó với `DestroyRef` và tránh subscribe lồng nhau.
8. Di trú từng bước mà không phá public template/API, hành vi cache, error handling, optimistic state hoặc scope của service.
9. Tổ chức test với `HttpTestingController`, `ComponentFixture`, controlled Subjects và fake clock để phát hiện leak, stale result và duplicate request.
10. Đánh giá kết quả migration bằng các bất biến có thể kiểm tra, không chỉ bằng việc số dòng `subscribe` giảm xuống.

## 2. Nhận diện “subscribe thủ công”: cú pháp không phải nguyên nhân duy nhất

`Observable.subscribe(...)` **không sai tự thân**. Nó là cách bắt đầu tiêu thụ một Observable. Vấn đề xảy ra khi component tự subscribe nhiều chỗ, không biết stream nào kết thúc hoặc làm sai responsibility của một tầng.

| Mẫu code | Nguy cơ | Hướng di trú thường phù hợp |
| --- | --- | --- |
| `api.get(...).subscribe(value => this.items = value)` | State copy, loading/error thủ công, race khi query mới | `vm$ | async` hoặc `toSignal(vm$)` cùng `switchMap`. |
| `route.paramMap.subscribe(() => api.get(...).subscribe(...))` | Nested subscriptions, GET cũ còn sống | `paramMap.pipe(switchMap(...))`. |
| `form.valueChanges.subscribe(...)` không cleanup | Stream dài hạn giữ component sau destroy | Đưa vào reactive pipeline, hoặc `takeUntilDestroyed` cho side effect thực. |
| `interval(...).subscribe(...)` trong component | Timer tiếp tục chạy sau đóng view | `AsyncPipe`/`toSignal` hoặc `takeUntilDestroyed` và pause policy. |
| `service.events$.subscribe(...)` chỉ để set một field render | Duplicated state và cập nhật không rõ OnPush | Template `AsyncPipe`, Signal read model. |
| `subscription.add(...)` khắp component | Một owner collection nhưng thiếu chính sách cancellation theo key | Map streams/operations theo scope, bỏ nested subscribe. |
| `saveClick$.pipe(switchMap(api.save))` | Có thể mất ACK của lệnh ghi | Queue/command policy theo nghiệp vụ, không copy GET pattern. |
| `http.get(...).subscribe(...)` một lần với cleanup rõ | Có thể hợp lệ vì HttpClient one-shot | Không bắt buộc đổi chỉ vì có `subscribe`; vẫn cần error/ownership đúng. |

### 2.1. Ba vấn đề khác nhau phải xử lý độc lập

1. **Subscription leak:** consumer của stream dài hạn sống lâu hơn owner; callback tiếp tục chạy sau destroy.
2. **Request race:** nhiều request hợp lệ về sai thứ tự, kết quả cũ ghi đè mới. Dù mỗi HTTP tự complete, vẫn có race.
3. **State duplication:** field `items`, `loading`, `error`, `count` đều writable và bị đồng bộ bằng callbacks; một bước chuyển state có thể thiếu field.

Chỉ thêm `unsubscribe()` có thể giải quyết một phần (1), nhưng không tự giải quyết (2) hoặc (3).

### 2.2. Đừng đo migration bằng “0 subscribe”

`AsyncPipe` và `toSignal` **vẫn subscribe ở phía dưới**. NgRx Effects runner cũng subscribe. Migration tốt là **chuyển subscription tới owner phù hợp với một hợp đồng rõ**. Code có `subscribe()` vẫn đúng khi nó thực hiện side effect quan trọng và cleanup đầy đủ.

### 2.3. Các bằng chứng cần có trước khi sửa

Với mỗi subscription hiện tại, ghi:

- Nguồn: hot/cold, hữu hạn/vô hạn, HTTP/event/Store/timer.
- Nơi tạo và nơi subscribe: component, facade, root service, Effects.
- Giá trị tiêu thụ: template binding, state command, analytics, browser API.
- Teardown hiện có: complete tự nhiên, `ngOnDestroy`, `takeUntil`, không có.
- Khi route/form đổi: giữ, hủy, queue hay chạy song song?
- Khi lỗi: show error, retry, fall back hay ngừng stream?
- Khi view bị destroy: hủy request, tiếp tục operation, hay persist và replay?

Nếu chưa rõ các điểm này, thay một `subscribe()` có thể chỉ **di chuyển lỗi** sang service khác.

## 3. Ví dụ xuyên suốt: màn hình Orders cũ có nhiều subscription

Một trang danh sách đơn hàng cần:

- Lấy `customerId` từ route parameter.
- Lấy ô tìm kiếm `query` từ `FormControl`.
- GET danh sách orders khi customer hoặc query đổi.
- Hiển thị loading, success, error.
- Hủy GET không còn liên quan khi user chuyển customer hoặc nhập query mới.
- Không để callback cũ chạy sau khi trang bị destroy.

### 3.1. Kiểu dữ liệu và API contract

```ts
// orders.models.ts
export interface Order {
  readonly id: string;
  readonly customerId: string;
  readonly description: string;
  readonly status: 'draft' | 'submitted' | 'completed';
  readonly version: number;
}

export interface OrdersQuery {
  readonly customerId: string;
  readonly term: string;
}

export type OrdersVm =
  | { readonly kind: 'no-customer' }
  | { readonly kind: 'loading'; readonly query: OrdersQuery }
  | {
      readonly kind: 'success';
      readonly query: OrdersQuery;
      readonly orders: readonly Order[];
    }
  | {
      readonly kind: 'error';
      readonly query: OrdersQuery;
      readonly message: string;
    };
```

```ts
// orders-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Order } from './orders.models';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  list(
    customerId: string,
    term: string
  ): Observable<readonly Order[]> {
    return this.http.get<readonly Order[]>('/api/orders', {
      params: { customerId, q: term }
    });
  }
}
```

Đây là API giả định cho bài. `HttpClient.get` trả **cold Observable**; mỗi subscription trực tiếp thường tạo một HTTP request. TypeScript generic không tự validate JSON thực. Backend phải tự xác thực quyền truy cập `customerId` và payload/version.

### 3.2. Component legacy: nested subscribe và writable fields rời rạc

```ts
// legacy-orders-page.component.ts — CỐ Ý SAI.
import {
  Component, OnDestroy, OnInit, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Subscription } from 'rxjs';
import { OrdersApi } from './orders-api.service';
import { Order } from './orders.models';

@Component({
  standalone: true,
  selector: 'app-legacy-orders-page',
  imports: [ReactiveFormsModule],
  template: `
    <input [formControl]="queryControl" />
    @if (loading) {
      <p>Đang tải...</p>
    }
  `
})
export class LegacyOrdersPageComponent implements OnInit, OnDestroy {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OrdersApi);
  private readonly subscription = new Subscription();

  readonly queryControl = new FormControl('', { nonNullable: true });
  orders: readonly Order[] = [];
  loading = false;
  error = '';
  customerId = '';

  ngOnInit(): void {
    this.subscription.add(
      this.route.paramMap.subscribe(params => {
        this.customerId = params.get('customerId') ?? '';
        this.load(); // Mỗi route change tạo một HTTP subscribe mới.
      })
    );

    this.subscription.add(
      this.queryControl.valueChanges.subscribe(() => this.load())
    );
  }

  load(): void {
    this.loading = true;
    this.error = '';
    // Subscription này KHÔNG được đưa vào this.subscription.
    this.api.list(this.customerId, this.queryControl.value).subscribe({
      next: orders => {
        this.orders = orders;
        this.loading = false;
      },
      error: () => {
        this.error = 'Không tải được đơn hàng';
        this.loading = false;
      }
    });
  }

  ngOnDestroy(): void {
    this.subscription.unsubscribe();
  }
}
```

*Ghi chú:* ví dụ legacy cố ý giữ vấn đề **subscription và state** làm trọng tâm, nhưng template dùng `@if` hợp lệ để không đưa thêm lỗi import không liên quan. Các ví dụ chính phía sau cũng dùng control flow mới.

### 3.3. Tại sao `ngOnDestroy` ở trên chưa đủ?

`this.subscription.unsubscribe()` chỉ hủy **hai subscriptions được `add`** (route, form). Các inner HTTP được tạo trong `load()` **không được thêm**. Dù ta thêm tất cả vào collection, vẫn có vấn đề:

1. GET A cho customer cũ có thể trả **sau** GET B và ghi đè orders mới.
2. Một lúc có thể có nhiều GET pending do user gõ nhanh.
3. `loading` của A có thể được set `false` trong khi B vẫn đang tải.
4. `error` của một request cũ có thể hiển thị dưới customer mới.
5. Các field writable có thể rơi vào tổ hợp bất nhất `loading=false, error!='', orders=old`.

Kết luận: **Teardown khi destroy** và **cancellation khi input đổi** là hai trục riêng.

## 4. Chọn đúng owner cho từng luồng

Trước khi viết lại code, vẽ ownership diagram:

```text
Application/Router/NgRx Root
   ├── ActivatedRoute.paramMap ──► page scope
   ├── OrdersApi HttpClient (chỉ định nghĩa cách tạo GET)
   └── NgRx Store/Effects (nếu state chia sẻ toàn app)

OrdersPageComponent / OrdersPageFacade
   ├── FormControl.valueChanges
   ├── route+query query intent
   ├── GET subscription do AsyncPipe/toSignal quản lý
   │       └── switchMap hủy GET cũ khi query thay
   └── view model loading/success/error

Component destroyed
   └── consumer teardown, inner GET active cũng được hủy
```

### 4.1. Bảng quyết định công cụ quản lý vòng đời

| Tình huống | Chủ sở hữu phù hợp | Công cụ ưu tiên |
| --- | --- | --- |
| Một Observable chỉ dùng trong template | View/component | `AsyncPipe`. |
| Template cần Signals/computed từ Observable | Component/facade injection context | `toSignal` với initialValue hoặc requireSync đúng contract. |
| Event stream tạo side effect imperative | Component/service có `DestroyRef` | `takeUntilDestroyed`. |
| Form control local | Component | `FormControl` + reactive pipeline; không copy sang state khác vô cớ. |
| URL/route query là nguồn điều hướng | Router | `paramMap/queryParamMap` → stream; không lưu writable bản sao nếu không cần. |
| State chia sẻ nhiều anh em cùng feature | Feature facade/service scoped | Injectable facade, `providers` hợp scope. |
| State chia sẻ toàn ứng dụng có nhiều actors | Store/domain owner | NgRx Store/Effects, selector/`selectSignal`. |
| Nhiều task độc lập cần command/ACK | Domain coordinator | Queue theo nghiệp vụ, `concatMap/mergeMap` và idempotency. |
| Cache HTTP có policy TTL/invalidation | Data/repository service | Cache keyed, explicit invalidation, owner/version rules. |
| Đồng bộ sau reload/offline | Durable storage/server | Outbox/ack/status lookup; không dựa vào RxJS memory. |

### 4.2. Kiểm tra phạm vi provider

`@Injectable({providedIn:'root'})` tạo một owner **dài hạn**. Nếu chuyển local UI state vào root service chỉ để “tránh subscribe trong component”, dữ liệu của hai route instances có thể bị chia sẻ ngoài ý muốn. Ngược lại, đặt queue Save bắt buộc trong `providers` của component có thể làm mất command khi component destroy. Scope phải được chọn từ **nghĩa nghiệp vụ**, không phải sự tiện tay.

## 5. Mẫu đích thứ nhất: ViewModel Observable + `AsyncPipe`

Mô hình này thường là bước di trú **ít thay đổi nhất** khi dự án đã dùng nhiều RxJS. View đọc một `vm$` thay vì component viết `subscribe` chỉ để gán các field.

### 5.1. Điều phối route, form và HTTP thành một pipeline

```ts
// orders-async-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  combineLatest, concat, distinctUntilChanged,
  map, of, catchError, debounceTime, startWith,
  switchMap, shareReplay
} from 'rxjs';
import { OrdersApi } from './orders-api.service';
import { OrdersQuery, OrdersVm } from './orders.models';

@Component({
  standalone: true,
  selector: 'app-orders-async-page',
  imports: [ReactiveFormsModule, AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm đơn hàng
      <input [formControl]="queryControl" />
    </label>

    @if (vm$ | async; as vm) {
      @switch (vm.kind) {
        @case ('no-customer') {
          <p data-testid="state">Chưa chọn khách hàng</p>
        }
        @case ('loading') {
          <p data-testid="state">Đang tải</p>
        }
        @case ('error') {
          <p data-testid="state">{{ vm.message }}</p>
        }
        @case ('success') {
          <p data-testid="state">Có kết quả</p>
          <p data-testid="count">{{ vm.orders.length }}</p>
          @for (order of vm.orders; track order.id) {
            <article class="order">{{ order.description }}</article>
          }
        }
      }
    }
  `
})
export class OrdersAsyncPageComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OrdersApi);

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });

  private readonly customerId$ = this.route.paramMap.pipe(
    map(params => params.get('customerId')),
    distinctUntilChanged()
  );

  private readonly term$ = this.queryControl.valueChanges.pipe(
    map(value => value.trim()),
    debounceTime(250),
    startWith(this.queryControl.value.trim()),
    distinctUntilChanged()
  );

  readonly vm$ = combineLatest([
    this.customerId$,
    this.term$
  ]).pipe(
    switchMap(([customerId, term]) => {
      if (!customerId) {
        return of<OrdersVm>({ kind: 'no-customer' });
      }

      const query: OrdersQuery = { customerId, term };
      const request$ = this.api.list(customerId, term).pipe(
        map((orders): OrdersVm => ({
          kind: 'success',
          query,
          orders
        })),
        catchError(() => of<OrdersVm>({
          kind: 'error',
          query,
          message: 'Không tải được đơn hàng'
        }))
      );

      return concat(
        of<OrdersVm>({ kind: 'loading', query }),
        request$
      );
    }),
    // Có ích khi thật sự có nhiều consumers của cùng vm$.
    shareReplay({ bufferSize: 1, refCount: true })
  );
}
```

### 5.2. Những thay đổi quan trọng so với code legacy

1. Không có `ngOnInit`, `ngOnDestroy` hoặc `subscribe()` trong component.
2. `AsyncPipe` subscribe `vm$` khi template render và cleanup khi view bị hủy.
3. `switchMap` unsubscribe GET cũ khi **cặp customerId/term mới được phát tới operator**.
4. Một union `OrdersVm` thay thế các field độc lập `loading`, `error`, `orders`.
5. `catchError` nằm **bên trong inner**: một HTTP error tạo trạng thái error nhưng không làm chết stream route/form.
6. Nếu `customerId` biến mất, pipeline phát `no-customer` và hủy GET cũ; không giữ lại data của customer trước dưới route thiếu ID.
7. `shareReplay({bufferSize:1,refCount:true})` có thể tránh tạo GET trùng do **nhiều consumers đồng thời của cùng instance `vm$`**. Nó **không** tự là cache bền, không thay invalidation/auth policy.

### 5.3. Một ngoại lệ thiết kế: debounce và cancellation không đồng thời

`term$` đã qua `debounceTime(250)`. Khi người dùng gõ term mới, `switchMap` chỉ nhận term đó **sau 250 ms im lặng**. Trong khoảng này GET cho term cũ **vẫn có thể phát success**. Đây không phải bug của `switchMap`; đó là ngữ nghĩa của pipeline.

Nếu yêu cầu là **“input thay ngay thì hủy GET cũ lập tức, nhưng gửi GET mới sau debounce”**, cần đặt `switchMap` **trước** timer debounce trên input thô, hoặc giữ identity guard để không render result cũ. Chúng ta sẽ xây lựa chọn này ở mục 9.

### 5.4. Khi nào `AsyncPipe` phù hợp nhất?

- Component chủ yếu hiển thị một hoặc vài Observable read models.
- Logic dẫn xuất và HTTP đã được tạo thành pipeline không có imperative side effect.
- Template có thể xử lý loading/error bằng typed union.
- Không cần dùng Signal/computed đặc thù hoặc integrate với state Signals khác.

**Không cần chuyển toàn bộ ứng dụng sang Signals** nếu `AsyncPipe` đã làm rõ owner và đạt yêu cầu UX.

## 6. Mẫu đích thứ hai: `toSignal` cho template và derived state

Nếu màn hình đã dùng Signals, có nhiều `computed` hoặc kết hợp với NgRx Signal selectors, `toSignal` là một bridge từ Observable sang Signal. Nó tạo subscription **theo injection context** và mặc định dọn theo `DestroyRef` của context đó.

### 6.1. Chuyển `vm$` hiện có sang Signal một lần

Trong ví dụ `OrdersAsyncPageComponent` ở mục 5, thay việc template đọc `vm$ | async` bằng:

```ts
// Fragment THAY THẾ trong component có readonly vm$ từ mục 5.
import { toSignal } from '@angular/core/rxjs-interop';
import { computed } from '@angular/core';

// Field initializer nằm trong injection context của component.
readonly vm = toSignal(this.vm$);

readonly visibleCount = computed(() => {
  const state = this.vm();
  return state?.kind === 'success'
    ? state.orders.length
    : 0;
});
```

Ở template, thay phần `@if (vm$ | async; as vm)` bằng:

```html
@if (vm(); as view) {
  @switch (view.kind) {
    @case ('no-customer') {
      <p data-testid="state">Chưa chọn khách hàng</p>
    }
    @case ('loading') {
      <p data-testid="state">Đang tải</p>
    }
    @case ('error') {
      <p data-testid="state">{{ view.message }}</p>
    }
    @case ('success') {
      <p data-testid="state">Có kết quả</p>
      <p data-testid="count">{{ visibleCount() }}</p>
      @for (order of view.orders; track order.id) {
        <article class="order">{{ order.description }}</article>
      }
    }
  }
} @else {
  <p data-testid="state">Đang khởi tạo</p>
}
```

**Đây là phương án thay thế, không phải yêu cầu hiển thị cả `vm$ | async` và `vm()` song song.** `toSignal(this.vm$)` bắt đầu subscribe ngay khi component được tạo (khác `AsyncPipe` subscribe khi template render). Nếu cả hai cùng được sử dụng, `shareReplay` có thể giúp tránh nhân đôi GET trong cùng instance; tốt hơn vẫn nên có **một read model boundary rõ** để tránh subscription không cần thiết.

### 6.2. `initialValue` và `requireSync`

Vì HTTP chưa phát dữ liệu đồng bộ khi subscribe, không nên tùy tiện dùng:

```ts
// Không phù hợp nếu Observable chưa phát đồng bộ.
const vm = toSignal(vm$, { requireSync: true });
```

`requireSync:true` chỉ đúng khi **Observable được đảm bảo phát giá trị đồng bộ ngay khi subscribe**, chẳng hạn một nguồn replaying được thiết kế cho contract đó. Khi chưa bảo đảm, dùng:

```ts
const vm = toSignal(vm$, {
  initialValue: { kind: 'no-customer' } as OrdersVm
});
```

Nhưng initial value trong ví dụ này có thể **gây hiểu nhầm** rằng URL không có customer dù router chưa phát. Cách đơn giản hơn là **để `undefined` ban đầu và render “Đang khởi tạo”** như `@if` ở trên, hoặc mở rộng union bằng một trạng thái `initializing`.

### 6.3. Một Observable — một bridge

```ts
// Anti-pattern: gọi toSignal nhiều lần từ cold HTTP Observable.
const first = toSignal(api.list('c-1', ''));
const second = toSignal(api.list('c-1', ''));
```

Hai lời gọi có thể tạo **hai HTTP subscriptions/requests**. Nên tạo `toSignal` **một lần** và dùng Signal đó cho computed/template; nếu cần nhiều consumers thật, thiết kế sharing/cache với lifetime phù hợp. Không gọi `toSignal` bên trong `computed` hoặc một click handler lặp đi lặp lại.

### 6.4. Value state khác event history

Signals đại diện **giá trị hiện hành**. Một dòng `saveRequested` gồm nhiều commands với payload giống nhau không nên biến thành một Signal để suy “đã nhận đủ từng event”: Signal có thể coalesce/không notify khi equality coi bằng nhau. Với **must-preserve events**, giữ command stream/NgRx actions/queue; dùng Signal chỉ để hiển thị trạng thái đang chờ và ACK.

## 7. Mẫu đích thứ ba: `takeUntilDestroyed` cho side effect imperative

Không phải mọi `subscribe` đều phải biến thành binding. Một callback thực hiện side effect như cập nhật browser title, đăng ký listener ngoài Angular, ghi audit *sau khi nhận sự kiện thật*, hoặc tích hợp thư viện không hỗ trợ Observable trực tiếp có thể cần `subscribe`.

**Quy tắc:** side effect rõ mục đích, nguồn được kiểm soát, lỗi được xử lý, và subscription bị dọn theo **đúng owner**.

### 7.1. Side effect theo route có cleanup explicit

```ts
// page-audit.component.ts
import {
  Component, DestroyRef, inject
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-page-audit',
  template: `<p>Đang xem đơn hàng</p>`
})
export class PageAuditComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('customerId')),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(customerId => {
      // Side effect minh họa: browser title của view hiện tại.
      document.title = customerId
        ? 'Đơn hàng của ' + customerId
        : 'Đơn hàng';
    });
  }
}
```

Code này hợp lý ở ứng dụng **chạy trên browser**; nếu có SSR, không thao tác `document` global trực tiếp. Nên dùng `Title` của `@angular/platform-browser` hoặc kiểm tra platform và chọn phase phù hợp. Ví dụ chỉ tập trung vào quản lý subscription owner.

### 7.2. Khi nào phải truyền `DestroyRef`?

`takeUntilDestroyed()` có thể tự inject `DestroyRef` khi được gọi trong **injection context hợp lệ** (constructor/field initializer/factory). Trong method callback, event handler hoặc một helper chạy ngoài injection context, nên truyền explicit:

```ts
private readonly destroyRef = inject(DestroyRef);

startSideEffect(): void {
  source$.pipe(
    takeUntilDestroyed(this.destroyRef)
  ).subscribe(value => {
    // Side effect có owner rõ.
  });
}
```

`source$` là dependency của class trong fragment. Điều quan trọng là **đúng DestroyRef của owner**. Nếu service được provide ở root, `takeUntilDestroyed` dọn lúc root injector destroy; nó không tự dọn khi **một component dùng service** đóng.

### 7.3. Có cần `destroy$ = new Subject<void>()` nữa không?

Mẫu truyền thống:

```ts
private readonly destroy$ = new Subject<void>();

ngOnDestroy(): void {
  this.destroy$.next();
  this.destroy$.complete();
}

source$.pipe(takeUntil(this.destroy$)).subscribe(...);
```

vẫn có thể hoạt động, nhưng mang nhiều boilerplate và dễ quên `next/complete`. Ở các Angular version hỗ trợ `takeUntilDestroyed`, có thể bỏ `destroy$` **nếu đúng owner**. Đừng tạo `DestroyRef` mới tùy ý; injection context được Angular kiểm soát.

### 7.4. Side effect không được vô tình tạo vòng state

```ts
// Anti-pattern: subscribe vào derived stream chỉ để set state bản sao.
total$.pipe(
  takeUntilDestroyed(this.destroyRef)
).subscribe(value => this.total.set(value));
```

Nếu `total` chỉ được dùng để render, ưu tiên `toSignal(total$)` hoặc `total$ | async`. Nếu là derived từ Signals thì `computed`. Subscription viết lại vào Signal thứ hai thường tạo hai nguồn trạng thái, khó trace timing và có nguy cơ loop.

## 8. Hai lớp cancellation: khi query đổi và khi owner chết

Với một GET read model, ta cần **hai** cancellation boundaries:

```text
Component / AsyncPipe / toSignal owns subscription
  │
  ▼
route + form query stream
  │
  ▼
switchMap(query) ──► HTTP GET A
       │
       └─ query B đến: unsubscribe GET A, subscribe GET B

Component destroyed:
  └─ unsubscribe outer consumer
       └─ mọi active inner được teardown
```

### 8.1. `takeUntilDestroyed` một mình không tạo latest-only

```ts
// Có teardown khi component chết, nhưng GET A/B vẫn có thể overlap.
queries$.pipe(
  mergeMap(query => api.list(query.customerId, query.term)),
  takeUntilDestroyed(destroyRef)
).subscribe(orders => {
  // Result cũ có thể đến sau và ghi đè mới.
});
```

`takeUntilDestroyed` xử lý **owner lifecycle**. Để GET mới thay GET cũ, cần `switchMap` hoặc request identity guard tùy domain. Hai toán tử giải quyết **hai câu hỏi khác nhau**.

### 8.2. `switchMap` một mình không giải quyết owner leak nếu outer stream sống mãi

```ts
// Nếu subscription do component tạo mà không teardown:
route.paramMap.pipe(
  switchMap(params => api.list(params.get('customerId') ?? '', ''))
).subscribe(...);
```

`switchMap` hủy HTTP cũ khi route param **phát mới**, nhưng subscription outer với `route.paramMap` vẫn sống nếu owner không unsubscribe. Nên đưa pipeline sang `AsyncPipe/toSignal` hoặc dùng `takeUntilDestroyed` cho side effect thực.

### 8.3. Hủy request của client không phải rollback server

`HttpClient` unsubscribe thường cancel phần request ở phía client. Điều đó không chứng minh backend không xử lý request đã nhận. Với GET idempotent, hủy request cũ thường là tối ưu hợp lý. Với PATCH/POST phải giữ mọi command, không dùng `switchMap` chỉ để tận dụng khả năng hủy GET.

### 8.4. Tách policy khi route đổi và khi click Save

| Luồng | Khi route/query thay | Khi component destroy |
| --- | --- | --- |
| GET read model latest-only | Hủy GET cũ, tạo GET mới. | Hủy GET active nếu view sở hữu. |
| Timer UI/polling scoped | Reset theo scope. | Dừng timer/polling. |
| Subscription browser event | Có thể thay owner theo UI. | Cleanup listener. |
| Save command có ACK bắt buộc | Không được bỏ chỉ vì query đổi. | Tiếp tục ở owner dài hạn hoặc persist theo contract. |

**Cùng một component có thể dùng cả `switchMap` cho GET và `concatMap` cho Save** mà không mâu thuẫn. Operator phải phản ánh nghiệp vụ của từng luồng.

## 9. Debounce và hủy GET ngay khi raw input thay đổi

Ở mục 5, `debounceTime(250)` đứng **trước** `switchMap`. Vậy action query mới đến lúc t=100 nhưng chưa qua debounce có thể để GET cũ hoàn thành tại t=180 và render kết quả cũ trong khi user đã nhập query mới.

Nếu UX yêu cầu **hủy ngay** khi raw input đổi nhưng **chờ 250 ms** để bắt đầu GET mới, dùng **outer `switchMap` trên raw query** rồi đặt timer bên trong:

```ts
// Fragment áp dụng cho cùng component/route/API.
import {
  combineLatest, concat, distinctUntilChanged,
  map, of, catchError, startWith, switchMap, timer
} from 'rxjs';
import { OrdersVm, OrdersQuery } from './orders.models';

const rawTerm$ = queryControl.valueChanges.pipe(
  startWith(queryControl.value),
  map(value => value.trim()),
  distinctUntilChanged()
);

const intent$ = combineLatest([
  route.paramMap.pipe(
    map(params => params.get('customerId')),
    distinctUntilChanged()
  ),
  rawTerm$
]);

const vm$ = intent$.pipe(
  switchMap(([customerId, term]) => {
    if (!customerId) {
      return of<OrdersVm>({ kind: 'no-customer' });
    }

    const query: OrdersQuery = { customerId, term };
    const response$ = timer(250).pipe(
      switchMap(() => api.list(customerId, term)),
      map((orders): OrdersVm => ({
        kind: 'success', query, orders
      })),
      catchError(() => of<OrdersVm>({
        kind: 'error', query,
        message: 'Không tải được đơn hàng'
      }))
    );

    return concat(
      of<OrdersVm>({ kind: 'loading', query }),
      response$
    );
  })
);
```

`route`, `queryControl` và `api` là dependencies đã được khởi tạo trong component/facade; đây là **phương án thay thế** cho pipeline ở mục 5, không ghép nối cả hai cùng lúc.

**Trace:** raw query B tới ⇒ outer switchMap unsubscribe **toàn bộ timer/HTTP của A ngay lúc đó**; đồng thời phát loading B; timer B đến hạn mới tạo GET B. Khi route thay, timer cũng đợi 250 ms; nếu route cần tải ngay, tách policy theo **nguồn thay đổi** thay vì áp một delay cho tất cả intents.

### 9.1. Không đặt `debounceTime` trên mọi action một cách máy móc

Một nút **Refresh** thường phải tạo GET ngay cả khi query không đổi. Nếu gộp refresh và query vào stream rồi `distinctUntilChanged` chỉ theo query text, refresh có thể bị bỏ. Cần phân biệt `{kind:'queryChanged'}` và `{kind:'refreshRequested'}` hoặc đưa refresh trigger vào một pipeline có policy riêng.

### 9.2. Race khi error A đến ngay lúc B được gõ

Với pipeline ở mục 5, error A có thể phát trong khoảng debounce của B và hiển thị dưới input B. Với pipeline `switchMap` trước timer, B hủy A ngay, nên error A không còn được phát qua inner đó. Nếu bạn vẫn chấp nhận hiển thị dữ liệu stale trong lúc nhập (stale-while-revalidate), cần hiển thị **nhãn query của kết quả** và guard scope.

## 10. Chỉ một source of truth và các derived states

Migration thường thất bại khi giữ cả field legacy và VM mới:

```ts
// Anti-pattern giai đoạn chuyển tiếp kéo dài quá lâu.
orders: readonly Order[] = [];
loading = false;
error = '';
readonly vm$ = ...;
readonly vm = toSignal(this.vm$);

// Nhiều nơi lại sync this.orders từ this.vm$.
```

Khi UI đọc `vm()` mà một code path khác vẫn sửa `this.orders`, người bảo trì không biết **nguồn nào mới là nguồn sự thật**.

### 10.1. Một union trạng thái thay ba biến writable

```ts
type OrdersVm =
  | { kind: 'no-customer' }
  | { kind: 'loading'; query: OrdersQuery }
  | { kind: 'success'; query: OrdersQuery; orders: readonly Order[] }
  | { kind: 'error'; query: OrdersQuery; message: string };
```

Union chặn một số tổ hợp vô nghĩa bằng type checking: không thể vừa `kind:'success'` vừa đòi `message` error nếu không thêm field. Với yêu cầu stale-while-refresh, hãy mô hình hóa union khác:

```ts
type StaleAwareVm =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      query: OrdersQuery;
      staleOrders: readonly Order[] | null;
    }
  | {
      kind: 'success';
      query: OrdersQuery;
      orders: readonly Order[];
    }
  | {
      kind: 'error';
      query: OrdersQuery;
      staleOrders: readonly Order[] | null;
      message: string;
    };
```

Không cần lưu `hasOrders` hay `count` như một writable state khác: `vm.orders.length` hoặc `computed` dẫn xuất từ VM. Khi query/scope đổi, cần quyết định dữ liệu cũ có được hiển thị không và gắn đúng nguồn.

### 10.2. Synchronous state và asynchronous events khác nhau

- **Signal:** phù hợp snapshot mới nhất, derived state, local UI flags.
- **Observable:** phù hợp stream theo thời gian, route/form changes, timers, HTTP cancellation.
- **NgRx Actions/commands:** phù hợp các sự kiện cần xử lý từng lần và có identity.
- **Backend data:** nguồn sự thật cho trạng thái đã commit; response có thể lỗi thời so với request khác.

Không biến **mọi event** thành writable Signal rồi dùng effect để đoán lại history. Ngược lại, không cần duy trì Observable phức tạp cho một boolean toggle local đơn giản.

## 11. Tách component khỏi query orchestration bằng feature facade

Khi component có nhiều controls, routes và nút tương tác, có thể chuyển **logic stream** sang một facade nhưng vẫn giữ **scope theo view**. Mục tiêu không phải “giấu subscribe vào service”, mà là tạo public API nhỏ:

- `queryControl` là nguồn input form.
- `vm` là **read-only state** cho template.
- Commands explicit như `refresh()` khi người dùng yêu cầu, không cho template thao tác với subscription.
- Provider của facade được đặt **đúng lifetime**.

### 11.1. Một facade tối giản có source và owner rõ

```ts
// orders-page.facade.ts
import { Injectable, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { FormControl } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  Subject, combineLatest, concat, of,
  catchError, debounceTime, distinctUntilChanged,
  map, startWith, switchMap, shareReplay,
  merge, withLatestFrom
} from 'rxjs';
import { OrdersApi } from './orders-api.service';
import { OrdersQuery, OrdersVm } from './orders.models';

@Injectable()
export class OrdersPageFacade {
  private readonly route = inject(ActivatedRoute);
  private readonly api = inject(OrdersApi);

  readonly queryControl = new FormControl('', {
    nonNullable: true
  });
  private readonly refreshClicks$ = new Subject<void>();

  private readonly customerId$ = this.route.paramMap.pipe(
    map(params => params.get('customerId')),
    distinctUntilChanged()
  );

  private readonly term$ = this.queryControl.valueChanges.pipe(
    map(value => value.trim()),
    debounceTime(250),
    startWith(this.queryControl.value.trim()),
    distinctUntilChanged()
  );

  private readonly filters$ = combineLatest([
    this.customerId$,
    this.term$
  ]).pipe(
    shareReplay({ bufferSize: 1, refCount: true })
  );

  private readonly intent$ = merge(
    this.filters$,
    this.refreshClicks$.pipe(
      withLatestFrom(this.filters$),
      map(([, filters]) => filters)
    )
  );

  private readonly vm$ = this.intent$.pipe(
    switchMap(([customerId, term]) => {
      if (!customerId) {
        return of<OrdersVm>({ kind: 'no-customer' });
      }

      const query: OrdersQuery = { customerId, term };
      return concat(
        of<OrdersVm>({ kind: 'loading', query }),
        this.api.list(customerId, term).pipe(
          map((orders): OrdersVm => ({
            kind: 'success', query, orders
          })),
          catchError(() => of<OrdersVm>({
            kind: 'error',
            query,
            message: 'Không tải được đơn hàng'
          }))
        )
      );
    })
  );

  readonly vm = toSignal(this.vm$);

  refresh(): void {
    this.refreshClicks$.next();
  }
}
```

`OrdersPageFacade` dùng `@Injectable()` **không provide root**, phù hợp khi có một instance cho mỗi trang. `toSignal` khởi tạo trong injection context của service, subscription được dọn khi **service injector owner** bị destroy. `refreshClicks$` được nối vào `intent$`, nên mỗi click có thể tải lại cùng bộ lọc; một filter change cũng tự tạo intent mà không cần gọi `refresh()`.

### 11.2. Component chỉ kết nối template

```ts
// orders-page.component.ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { ReactiveFormsModule } from '@angular/forms';
import { OrdersPageFacade } from './orders-page.facade';

@Component({
  standalone: true,
  selector: 'app-orders-page',
  imports: [ReactiveFormsModule],
  providers: [OrdersPageFacade],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label>
      Tìm đơn hàng
      <input [formControl]="facade.queryControl" />
    </label>
    <button type="button" (click)="facade.refresh()">Làm mới</button>

    @if (facade.vm(); as vm) {
      @switch (vm.kind) {
        @case ('no-customer') {
          <p data-testid="state">Chưa chọn khách hàng</p>
        }
        @case ('loading') {
          <p data-testid="state">Đang tải</p>
        }
        @case ('error') {
          <p data-testid="state">{{ vm.message }}</p>
        }
        @case ('success') {
          <p data-testid="state">Có kết quả</p>
          <p data-testid="count">{{ vm.orders.length }}</p>
          @for (order of vm.orders; track order.id) {
            <article class="order">{{ order.description }}</article>
          }
        }
      }
    }
  `
})
export class OrdersPageComponent {
  readonly facade = inject(OrdersPageFacade);
}
```

Đây là một kiến trúc **dễ test và có owner rõ**: template render `facade.vm()`; route/form/GET xử lý trong facade; **khi component injector bị destroy, facade/toSignal subscription kết thúc**. Hai component instances có hai facade instances; service API root có thể được dùng chung mà không tự chia sẻ UI state.

### 11.3. Thiết kế Refresh đúng mà không mất refresh trùng query

Trong facade ở mục 11.1, `intent$` là phép `merge` hai nguồn: (1) bộ lọc mới từ `filters$` và (2) mỗi click Refresh được kết hợp với bộ lọc hiện tại bằng `withLatestFrom(filters$)`. Vì vậy:

- Cập nhật customer/query tạo GET mới.
- Click Refresh **ngay cả khi query không đổi** vẫn tạo GET mới.
- `switchMap` trên `intent$` hủy GET trước khi có intent mới.
- `shareReplay` trên `filters$` ngăn hai nhánh của `merge` tạo hai subscription độc lập tới nguồn bộ lọc.

**Lưu ý rất quan trọng về subscription order:** `withLatestFrom(this.filters$)` chỉ có giá trị sau khi filter stream đã phát. Với `toSignal(this.vm$)` được tạo một lần trong facade, filter source được subscribe và thường phát giá trị ban đầu khi Router có `paramMap` hiện hành. Nhưng nếu route initial chưa phát, click Refresh sớm có thể bị bỏ; cần disable nút đến khi có filters hoặc giữ refresh intent trong một queue theo yêu cầu UX. Phải test tình huống này.

### 11.4. Một lựa chọn đơn giản hơn khi không cần Refresh

Nếu màn hình **không có nút Refresh**, bỏ hẳn `refreshClicks$` và đặt:

```ts
private readonly vm$ = combineLatest([
  this.customerId$, this.term$
]).pipe(
  switchMap(([customerId, term]) => {
    // Trả lại union loading/success/error như mục 11.1.
  })
);
```

Không nên mang thêm Subject, `merge` và sharing chỉ vì muốn “kiến trúc tương lai”. Di trú có thể tiến hành từng bước và chỉ bổ sung ý định mới khi có yêu cầu cụ thể.

### 11.5. Facade tạo ranh giới, không mặc định là nơi đặt mọi state

Facade nên điều phối **view read model** và commands của feature. API/repository chịu trách nhiệm HTTP DTO, cache policy; domain service/NgRx Effects chịu trách nhiệm side effect shared và command dài hạn. Nếu facade component-scoped nhận luôn Save bắt buộc sống qua navigation, owner bị sai dù syntax `takeUntilDestroyed` hoàn hảo.

## 12. Phân biệt nguồn dữ liệu router, FormControl và Signal

Một migration hay tạo ba nguồn state cho cùng query:

```ts
queryControl = new FormControl('');
queryText = signal('');
queryFromRoute = signal('');
```

Sau đó dùng effect đồng bộ qua lại giữa ba nguồn, dễ tạo vòng lặp hoặc update chậm. Trước khi thêm bridge:

1. Nếu query do **URL quyết định**, Router/queryParamMap là nguồn sự thật; input UI nên phản ánh URL và điều hướng khi user thay.
2. Nếu query là **draft local chưa ghi URL**, FormControl có thể là nguồn sự thật.
3. Nếu component hoàn toàn Signal-based, writable Signal `query = signal('')` là nguồn sự thật và input binding cần tạo update command.
4. Nếu query là **filter toàn feature chia sẻ**, đặt nguồn trong facade/Store có owner rõ, không copy vào từng sibling component.

### 12.1. FormControl → Signal một chiều khi cần computed

```ts
// Fragment dùng trong injection context.
import { toSignal } from '@angular/core/rxjs-interop';
import { startWith, distinctUntilChanged } from 'rxjs';

readonly term = toSignal(
  this.queryControl.valueChanges.pipe(
    startWith(this.queryControl.value),
    distinctUntilChanged()
  ),
  { initialValue: this.queryControl.value }
);
```

**Quan trọng:** `queryControl` vẫn là nguồn write; `term` chỉ là read-only bridge. Không để một effect đọc `term()` rồi lại gọi `queryControl.setValue` vô điều kiện, vì điều đó có thể tạo vòng phát events.

### 12.2. Signal → Observable khi cần operators theo thời gian

```ts
// Fragment trong service/component có injection context.
import {
  signal
} from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, switchMap } from 'rxjs';

readonly query = signal('');
private readonly query$ = toObservable(this.query).pipe(
  distinctUntilChanged()
);

// Sau đó sử dụng query$ làm nguồn cho GET latest-only.
// query$.pipe(switchMap(term => api.list(customerId, term)));
```

`toObservable` quan sát Signal qua cơ chế effect. **Không nên kỳ vọng mỗi `set` đồng bộ liên tiếp tương ứng một Observable emission**: các cập nhật Signal có thể được coalesced trước khi ổn định. Với **command phải giữ đủ từng event**, dùng Subject/Actions/queue thay vì `toObservable(signal)` để lưu history.

### 12.3. URL là nguồn sự thật khi có deep link

Một ứng dụng có URL `/customers/c-1/orders?q=phone` cần phục hồi filter khi reload/bookmark. Nếu lưu term chỉ trong local Signal, URL và UI có thể lệch nhau. Một hướng di trú:

```ts
// Fragment read-only từ Router.
readonly urlTerm$ = this.route.queryParamMap.pipe(
  map(params => params.get('q')?.trim() ?? ''),
  distinctUntilChanged()
);
```

Nếu người dùng sửa input cần ghi lại URL, dùng Router navigation command có policy về debounce, replaceUrl, history và encoding; không vừa để form control **và** URL cùng là owner độc lập. Test back/forward, queryParam mới, không tạo loop navigation.

## 13. Chọn giữa local facade, ComponentStore, SignalStore và NgRx Store

Không cần chuyển tất cả component sang NgRx chỉ để loại bỏ `subscribe`. Các abstraction là **các mức ownership khác nhau**:

| Quy mô | Đặc điểm | Một hướng đúng |
| --- | --- | --- |
| Một input, một GET và DOM | Không cần state giữa nhiều views | `vm$ | async` hoặc `toSignal(vm$)`. |
| Một màn hình nhiều filters/actions | Logic view model phức tạp hơn | Facade component-scoped, Signal/computed hoặc RxJS. |
| Một feature nhiều component đồng bộ state | Có read/write API và lifecycle feature | ComponentStore, SignalStore hoặc feature-scoped facade. |
| Nhiều routes/chức năng dùng entity cache | State sống lâu, cập nhật từ nhiều nguồn | NgRx Store/Effects, entity normalization, selectors. |
| Command liên quan server transaction | ACK, idempotency, retries, conflict | Domain coordinator/NgRx Effects có queue policy. |

### 13.1. Chọn Store bằng ownership, không vì thích cú pháp

SignalStore có thể diễn đạt local state gọn với `withState`, `withComputed` và `withMethods`. ComponentStore có `select$`, updater, Effect; NgRx Store có action/reducer/selectors global. **Không abstraction nào tự bảo đảm request hủy đúng, command ACK bền vững hoặc backend idempotency**. Operator và lifecycle vẫn phải được xác định.

### 13.2. Phân tách command và query khi feature lớn

Một facade/Store có thể expose:

```ts
interface OrdersReader {
  readonly vm: () => OrdersVm | undefined;
}

interface OrdersCommands {
  refresh(): void;
  submitOrder(command: SubmitOrderCommand): void;
}
```

`SubmitOrderCommand` là kiểu domain phải định nghĩa ở feature thực tế. Mục tiêu ở đây không phải chép nguyên interface vào code triển khai, mà là phân biệt **đọc snapshot** với **gửi command có intent/ID**. Reader không được phép gọi `subscribe()` rời rạc chỉ để “chắc có data”; command handler không được lén dùng `switchMap` của GET pipeline.

### 13.3. Đừng subscribe Store để copy sang component field

```ts
// Anti-pattern phổ biến:
store.select(selectOrders).subscribe(orders => {
  this.orders = orders;
});
```

Nếu chỉ để render, dùng `orders$ = store.select(selectOrders)` với `AsyncPipe` hoặc `orders = store.selectSignal(selectOrders)` và đọc `orders()` trong template. Với một callback side effect thật, gắn `takeUntilDestroyed`, và đảm bảo event stream/identity phù hợp.

### 13.4. Khi đổi Store scope, cần test isolation

Một local facade đặt `providers:[OrdersPageFacade]` ở component có lifetime riêng; nếu vô tình chuyển sang `providedIn:'root'`, hai màn hình customer A/B có thể dùng chung queryControl và VM. Regression test nên tạo **hai fixture/route instances** khi có thể và assert state không bị lẫn; nếu một root Store là đúng thiết kế, partition state theo customer/tenant/query key.

## 14. Sharing, cache và duplicate HTTP trong lúc migration

Trong quá trình chuyển từ subscription manual sang `AsyncPipe` hoặc `toSignal`, rất dễ **nghe một nguồn cold nhiều lần**:

```html
<!-- Nếu vm$ chưa được share, hai AsyncPipe có thể tạo hai subscriptions. -->
<p>{{ (vm$ | async)?.kind }}</p>
<p>{{ (vm$ | async)?.kind }}</p>
```

Giải pháp thông thường: **một alias template**:

```html
@if (vm$ | async; as vm) {
  <p>{{ vm.kind }}</p>
  <p>{{ vm.kind }}</p>
}
```

Hoặc chia sẻ Observable có chủ đích:

```ts
readonly vm$ = source$.pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true
  })
);
```

### 14.1. `shareReplay` là sharing, không tự là data cache chính sách đầy đủ

`shareReplay({bufferSize:1,refCount:true})` có thể **chia sẻ một active source subscription** và replay kết quả gần nhất cho subscribers mới trong cùng chain. Nhưng cần quyết định:

- Khi subscriber cuối unsubscribe, có hủy request đang chạy không?
- Khi quay lại route, có fetch lại hay dùng cache?
- Cache có key theo customer/query/tenant/authorization không?
- Sau Save, ai invalidate hoặc patch cache?
- Lỗi, retries và stale data có policy gì?

Không dùng một `shareReplay(1)` root singleton vô thời hạn cho dữ liệu riêng tư của nhiều tenants chỉ để “tránh duplicate HTTP”. Key/auth scope và invalidation là bắt buộc.

### 14.2. Khi nào không cần `shareReplay`?

Nếu chỉ có **một** `AsyncPipe` trên `vm$` hoặc **một** `toSignal(vm$)` và không có consumers khác, sharing có thể không cần. Thêm operators cho tương lai cũng làm tăng độ khó debugging reset/lifetime của stream.

### 14.3. Không chuyển cache thành writable state song song vô tình

Một repository cache keyed và một facade `vm` chỉ nên có nhiệm vụ riêng. Đừng để component tự nhận GET rồi ghi thẳng vào cả `Store`, `cacheService` và `localSignal` mà không có **single write authority**. Sau mutation, cần một kế hoạch invalidation/optimistic update nhất quán, có test.

## 15. Xử lý error/loading và tránh outer stream chết khi di trú

Một nested subscribe thường có `next/error` riêng. Khi đưa vào RxJS pipeline, vị trí `catchError` quyết định **stream form/route còn sống không**.

### 15.1. Sai: catch ngoài `switchMap` và complete nguồn thay đổi

```ts
// CỐ Ý SAI với yêu cầu search tiếp sau lỗi.
const vm$ = routeAndTerm$.pipe(
  switchMap(query => api.list(query.customerId, query.term)),
  catchError(() => of([]))
);
```

Sau HTTP error, `catchError` ngoài cùng thay thế **cả chain** bằng `of([])` rồi complete. Điều này có thể khiến các lần thay route/query sau **không tạo GET mới** qua subscription đó.

### 15.2. Đúng: catch trong inner của từng request

```ts
const vm$ = routeAndTerm$.pipe(
  switchMap(query =>
    api.list(query.customerId, query.term).pipe(
      map((orders): OrdersVm => ({
        kind: 'success', query, orders
      })),
      catchError(() => of<OrdersVm>({
        kind: 'error',
        query,
        message: 'Không tải được đơn hàng'
      })),
      startWith<OrdersVm>({
        kind: 'loading', query
      })
    )
  )
);
```

`routeAndTerm$` và `api` là dependencies của fragment; nên lọc trường hợp customerId null **trước khi** gọi API như ví dụ đầy đủ mục 5. Khi inner error, nó phát VM error và complete; outer stream tiếp tục lắng nghe route/form.

### 15.3. Không coi array rỗng là HTTP thành công

`catchError(() => of([]))` có thể làm UI hiển thị “Không có đơn” trong khi backend đang lỗi. Phân biệt:

- `loading`: chưa có kết quả request hiện hành.
- `success([])`: server trả danh sách rỗng thành công.
- `error`: request thất bại, có thể retry hoặc hiển thị data cũ có nhãn stale.
- `no-customer`: thiếu context, không tạo GET.

Một migration “chạy được” nhưng trộn error với empty state đã làm đổi contract sản phẩm.

### 15.4. Retry có thể làm dài lifetime của một inner

Nếu thêm `retry({count:2,delay:()=>timer(200)})` trong inner GET, khi query mới tới, `switchMap` phải hủy **cả HTTP attempt đang chạy và timer chờ retry**. Test cancellation trong retry delay. Ngược lại, nếu retry command Save quan trọng, dùng stable commandId và backend idempotency; không phụ thuộc GET cancellation policy.

## 16. Kế hoạch di trú từng bước cho component đang chạy production

Không nên sửa router, HTTP service, template và global Store cùng một lần nếu chưa có test làm baseline. Một kế hoạch **strangler migration** nhỏ giúp kiểm soát thay đổi hành vi.

### Bước 1 — Chụp hành vi hiện tại và xác lập bất biến

Ghi thành các acceptance scenarios:

- Mở `/customers/c-1/orders`: có đúng một GET cho customer c-1 và query ban đầu.
- Đổi sang customer c-2 trong lúc GET c-1 pending: GET c-1 bị hủy ở client; không render orders c-1 dưới route c-2.
- Gõ query nhanh: không tạo request cho mỗi ký tự nếu UX có debounce.
- HTTP 503: hiển thị lỗi, lần nhập tiếp theo vẫn tạo GET và có thể phục hồi.
- Destroy component: không còn GET pending/timer/listener thuộc view.
- Nhấn Refresh với cùng term: vẫn tải lại nếu đó là command được người dùng yêu cầu.
- Save đã accept: không mất chỉ vì GET query hoặc view chuyển route.

**Không tự suy rằng code legacy đang đúng.** Viết rõ trạng thái hiện tại (*observed*) và hành vi mong muốn (*target*) để phân biệt **bug fix có chủ đích** với regression.

### Bước 2 — Khoanh vùng read-only subscriptions trước

Thay subscription chỉ gán field bằng một read model Observable:

```ts
// Trước
this.api.list(id, term).subscribe(orders => {
  this.orders = orders;
});

// Sau: định nghĩa stream, view sở hữu subscription.
readonly orders$ = this.request$.pipe(
  switchMap(({ customerId, term }) =>
    this.api.list(customerId, term)
  )
);
```

`request$` phải thực sự được định nghĩa từ route/form và có ownership; fragment này chỉ minh họa thao tác tách nguồn đọc. **Đừng xóa subscription imperative** trước khi template đã chuyển sang `AsyncPipe`/`toSignal` và test UI tương ứng đạt.

### Bước 3 — Hợp nhất route và input, loại nested subscribe

Chuyển thành `combineLatest` hoặc `switchMap` phù hợp. Chuẩn hóa missing ID/query, giảm emissions trùng, đưa cancellation **đúng vị trí**. Từ thời điểm này không có chuyện mỗi callback tự subscribe HTTP riêng.

### Bước 4 — Xây state union và error boundary

Thay `orders/loading/error` writable bằng `OrdersVm`. Bắt lỗi trong mỗi HTTP inner, có loading ngay khi intent được chấp nhận. Chọn policy dữ liệu stale vs clear; không làm mất empty/error distinction.

### Bước 5 — Chuyển view binding, sau đó xóa legacy fields

Đổi template sang một alias `@if (vm$ | async; as vm)` hoặc `@if (vm(); as vm)`. Khi không còn consumer của legacy fields, xóa các fields và subscriptions cũ. Tránh duy trì hai nguồn state trong nhiều release mà không có guard.

### Bước 6 — Di trú side effect thật

Giữ các subscription cần imperative IO, nhưng chuyển sang `takeUntilDestroyed(destroyRef)` hoặc owner service phù hợp. Nếu side effect phải chạy lâu hơn view, đừng gắn nhầm DestroyRef component.

### Bước 7 — Chuyển state chia sẻ sang đúng feature owner

Chỉ khi cần, dùng facade component-scoped/feature-scoped, ComponentStore/SignalStore hoặc NgRx Store. Đảm bảo route instances/tenants không lẫn state, và command queue không chết khi view đóng nếu contract không cho phép.

### Bước 8 — Loại bỏ nhân đôi HTTP/cache và đo hậu quả

Kiểm tra `AsyncPipe` lặp nhiều lần, `toSignal` lặp lại, `shareReplay` thiếu/mất refCount, root caches không invalidation. Quan sát **request count, latency, memory/subscriber count, error rate và UX**.

### Bước 9 — Regression tests và rollout

Chạy test về cancellation/teardown/rapid navigation; release sau khi tiêu chí hoàn thành đáp ứng. Nếu có analytics, so sánh số GET và số lỗi trước/sau; không coi giảm HTTP là đạt nếu dữ liệu stale hoặc command bị mất.

## 17. Kiểm thử pipeline RxJS bằng virtual time

Trước khi dựng Angular fixture, hãy chứng minh **hợp đồng operator** bằng `TestScheduler.run`. Hai actions A/B ở frame 1 và 3; GET A và GET B là cold streams có relative delay.

### 17.1. Query mới hủy request cũ

```ts
// latest-query.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('latest-only query orchestration', () => {
  it('cancels obsolete HTTP inner when query B arrives', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({
      hot, cold, expectObservable, expectSubscriptions
    }) => {
      const queries$ = hot('-a-b----|', {
        a: 'c-1',
        b: 'c-2'
      });
      const slowA$ = cold('-----x|', {
        x: 'orders-c-1'
      });
      const fastB$ = cold('--x|', {
        x: 'orders-c-2'
      });

      const result$ = queries$.pipe(
        switchMap(id => id === 'c-1' ? slowA$ : fastB$)
      );

      expectObservable(result$).toBe(
        '-----b--|',
        { b: 'orders-c-2' }
      );
      expectSubscriptions(slowA$.subscriptions)
        .toBe('-^-!');      // A subscribe t1, cancel t3.
      expectSubscriptions(fastB$.subscriptions)
        .toBe('---^--!');   // B subscribe t3, complete t6.
    });
  });
});
```

Nếu chỉ assert “kết quả cuối là c-2”, có thể một implementation `mergeMap` + stale guard cũng pass nhưng vẫn giữ GET c-1 active. `expectSubscriptions` kiểm tra **resource lifecycle** riêng.

### 17.2. Owner teardown hủy active inner mà không chờ next query

```ts
// owner-teardown.spec.ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('unsubscribing consumer tears down active HTTP', () => {
  const scheduler = new TestScheduler((a, e) => {
    expect(a).toEqual(e);
  });

  scheduler.run(({
    hot, cold, expectObservable, expectSubscriptions
  }) => {
    const queries$ = hot('-a--------|', { a: 'c-1' });
    const request$ = cold('-------x|', { x: 'orders' });

    const result$ = queries$.pipe(
      switchMap(() => request$)
    );

    // Consumer unsubscribe ở t4, trước HTTP next ở t8.
    expectObservable(result$, '^---!').toBe('----');
    expectSubscriptions(request$.subscriptions).toBe('-^--!');
  });
});
```

Đây là test của **subscription owner**, không phải của `switchMap` nhận query mới. Khi outer consumer unsubscribes, cả active inner GET cũng được teardown. Angular `AsyncPipe`/`toSignal` dùng chính kiểu ownership này khi view/injector bị destroy.

### 17.3. Cần test lỗi rồi query mới

Nếu A lỗi frame 3 và B đến frame 5, `catchError` trong inner cho phép pipeline phát error VM của A rồi sau đó xử lý B. Nếu catch ngoài, outer stream có thể complete và bỏ B. Đây là test riêng, không suy từ test “A bị cancel” ở 17.1.

### 17.4. Cẩn trọng với marbles cùng frame

Ký hiệu `(ab)` biểu diễn hai emissions **cùng frame**; `^`/`!` biểu diễn subscribe/unsubscribe. Tính relative frame của cold HTTP từ **thời điểm subscribe**, không cộng từ frame 0 bất kể action đến khi nào. Nếu hai notifications xảy ra đúng cùng frame ở cạnh error/complete, test phải ghi rõ scheduler order hoặc đặt events lệch frame để không tạo assertion mơ hồ.

## 18. Angular test: HTTP A bị hủy khi router chuyển customer

Kiểm thử với `HttpTestingController` chứng minh request thật ở tầng `HttpClient` đã bị unsubscribe, URL/params đúng và view không bị dữ liệu cũ ghi đè.

### 18.1. Tạo route mock có thể phát thay đổi

```ts
// orders-async-page.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  provideHttpClient
} from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  ActivatedRoute, convertToParamMap, ParamMap
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { OrdersAsyncPageComponent } from './orders-async-page.component';
import { Order } from './orders.models';

describe('OrdersAsyncPageComponent migration', () => {
  let params$: BehaviorSubject<ParamMap>;

  beforeEach(() => {
    params$ = new BehaviorSubject<ParamMap>(
      convertToParamMap({ customerId: 'c-1' })
    );

    TestBed.configureTestingModule({
      imports: [OrdersAsyncPageComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: { paramMap: params$.asObservable() }
        }
      ]
    });
  });

  it('route B hủy GET A và render result B', async () => {
    const fixture = TestBed.createComponent(
      OrdersAsyncPageComponent
    );
    const http = TestBed.inject(HttpTestingController);
    fixture.detectChanges(); // AsyncPipe subscribe lần đầu.

    const first = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/orders' &&
      req.params.get('customerId') === 'c-1' &&
      req.params.get('q') === ''
    );
    expect(first.cancelled).toBeFalse();

    params$.next(convertToParamMap({ customerId: 'c-2' }));
    expect(first.cancelled).toBeTrue();

    const second = http.expectOne(req =>
      req.method === 'GET' &&
      req.params.get('customerId') === 'c-2'
    );
    const orderB: Order = {
      id: 'o-b',
      customerId: 'c-2',
      description: 'Đơn của B',
      status: 'draft',
      version: 1
    };
    second.flush([orderB]);

    await fixture.whenStable();
    const host: HTMLElement = fixture.nativeElement;
    expect(host.textContent).toContain('Đơn của B');
    expect(host.textContent).not.toContain('Đơn của A');

    fixture.destroy();
    http.verify({ ignoreCancelled: true });
  });
});
```

**Lưu ý về test isolation:** `BehaviorSubject` được tạo mới trong **mỗi `beforeEach`** để tránh lưu subscriptions/giá trị từ spec trước. Không dùng `params$.next` trên nguồn đã complete. Test ở trên minh họa đầy đủ `HttpTestingController` và Angular fixture lifecycle.

### 18.2. Assertion nào kiểm tra cái gì?

| Assertion | Tầng bằng chứng |
| --- | --- |
| `http.expectOne` với params c-1 | GET A được tạo, params đúng. |
| `first.cancelled===true` sau route c-2 | Client unsubscribe GET A. |
| `http.expectOne` với params c-2 | GET B thật sự được tạo. |
| `second.flush([orderB])` | Test cung cấp response B có kiểm soát. |
| `fixture.whenStable()` và đọc DOM | UI phản ánh B sau render. |
| `http.verify({ignoreCancelled:true})` | Không còn request ngoài ý muốn chưa xử lý. |

Không `flush` GET A đã canceled. Việc client cancel **không chứng minh backend chưa thấy GET A**.

### 18.3. Test route thiếu customer ID

Nếu customerId mới bằng `null`, pipeline phải hủy GET đang active và render `no-customer` **mà không gửi `/api/orders?customerId=`**. Test:

```ts
// Fragment trong spec đã tạo fixture + http và GET A pending.
params$.next(convertToParamMap({}));
expect(first.cancelled).toBeTrue();
http.expectNone(req => req.url === '/api/orders');

await fixture.whenStable();
expect(fixture.nativeElement.textContent)
  .toContain('Chưa chọn khách hàng');
```

Những assertions này giúp tránh **lộ dữ liệu customer cũ** dưới context không hợp lệ. Backend authorization vẫn là trách nhiệm bắt buộc của API.

## 19. Test debounce, retry/error recovery và cancellation khi nhập nhanh

Mục 18 kiểm tra route thay đổi tức thời. Form query có `debounceTime(250)` nên cần clock có thể kiểm soát — đừng dùng sleep thật.

### 19.1. `fakeAsync/tick` và `HttpTestingController`

```ts
// orders-input-debounce.spec.ts — cấu hình route mock như 18.1.
import {
  fakeAsync, tick, TestBed
} from '@angular/core/testing';
import { OrdersAsyncPageComponent } from './orders-async-page.component';
import { HttpTestingController } from '@angular/common/http/testing';

it('query mới chỉ tạo GET sau 250ms im lặng', fakeAsync(() => {
  const fixture = TestBed.createComponent(
    OrdersAsyncPageComponent
  );
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const initial = http.expectOne(req =>
    req.url === '/api/orders' &&
    req.params.get('q') === ''
  );
  initial.flush([]);
  fixture.detectChanges();

  fixture.componentInstance.queryControl.setValue('an');
  tick(100);
  fixture.componentInstance.queryControl.setValue('ang');
  tick(249);
  http.expectNone(req =>
    req.url === '/api/orders' &&
    req.params.get('q') === 'ang'
  );

  tick(1);
  const latest = http.expectOne(req =>
    req.url === '/api/orders' &&
    req.params.get('q') === 'ang'
  );
  latest.flush([]);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent)
    .toContain('Có kết quả');
  fixture.destroy();
  http.verify();
}));
```

Timeline ở đây: term “an” phát tại t0 (sau initial setup); “ang” phát t100; debounce deadline của “ang” ở t350. Sau `tick(249)` từ t100 là t349, chưa GET “ang”; thêm `tick(1)` tạo đúng GET. Nếu test tạo nhiều events trong cùng callback, hãy ghi rõ mốc thời gian để không nhầm deadline.

### 19.2. Test lỗi HTTP không làm chết route/form stream

```ts
// orders-error-recovery.spec.ts — dùng setup của 18.1.
it('GET lỗi rồi route mới vẫn tải được', async () => {
  const fixture = TestBed.createComponent(
    OrdersAsyncPageComponent
  );
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  http.expectOne(req =>
    req.url === '/api/orders' &&
    req.params.get('customerId') === 'c-1'
  ).flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });
  await fixture.whenStable();
  expect(fixture.nativeElement.textContent)
    .toContain('Không tải được đơn hàng');

  params$.next(convertToParamMap({ customerId: 'c-2' }));
  const second = http.expectOne(req =>
    req.url === '/api/orders' &&
    req.params.get('customerId') === 'c-2'
  );
  second.flush([]);

  await fixture.whenStable();
  expect(fixture.nativeElement.textContent)
    .toContain('Có kết quả');

  fixture.destroy();
  http.verify();
});
```

Trên đây là **fragment test đặt trong cùng `describe` của 18.1** để dùng `params$` route mock. Test chứng minh **outer stream còn sống sau error**. Nếu `catchError` bị chuyển ra ngoài `switchMap` và hoàn tất pipeline, GET thứ hai sẽ không được tạo.

### 19.3. Test dạng guard theo request identity

Nếu data không đi trực tiếp qua `switchMap` mà được nhận từ nhiều nguồn như cache/NgRx Effects/websocket, test riêng result thuộc query cũ bị reducer/facade bỏ. Ví dụ state active có `requestId:'r-b'` thì `SearchSucceeded({requestId:'r-a'})` **không được** ghi đè list B. Chỉ hủy HTTP trong một pipeline không bảo vệ được mọi nguồn result khác.

### 19.4. Kiểm tra retry timer teardown

Khi HTTP A lỗi, pipeline có `retry({count:2,delay:()=>timer(500)})`, và route chuyển sang B trong lúc chờ retry, subscription B phải hủy **timer retry của A**. Sau khi tiến clock quá 500 ms không được có GET A lần thứ hai. Test bằng virtual time với `expectSubscriptions` hoặc `fakeAsync/tick + HttpTestingController`; không dùng retry vô hạn để “chắc sẽ thành công”.

## 20. Test teardown khi component destroy

Legacy leak thường biểu hiện sau khi user rời trang: HTTP callbacks vẫn ghi field, timer tiếp tục chạy, hoặc event listener còn giữ component trong bộ nhớ. Migration phải có ít nhất một test **owner destroy**.

### 20.1. Hủy GET pending của `AsyncPipe`

```ts
// orders-teardown.spec.ts — dùng TestBed/route mock như 18.1.
it('destroy view unsubscribes pending GET', () => {
  const fixture = TestBed.createComponent(
    OrdersAsyncPageComponent
  );
  const http = TestBed.inject(HttpTestingController);
  fixture.detectChanges();

  const pending = http.expectOne(req =>
    req.url === '/api/orders' &&
    req.params.get('customerId') === 'c-1'
  );
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();
  expect(pending.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
```

**Điều chứng minh được:** AsyncPipe view consumer unsubscribe, khiến active inner GET bị canceled ở HttpClient. **Điều chưa chứng minh:** không còn cache/root background fetch ở service khác, hoặc server không xử lý GET đã nhận.

### 20.2. `toSignal` teardown theo injector facade

Ở `OrdersPageComponent`, facade được provide **tại component**, và `toSignal(this.vm$)` được tạo trong facade injection context. Test setup:

```ts
// Fragment test cho OrdersPageComponent (facade component-scoped).
const fixture = TestBed.createComponent(OrdersPageComponent);
const http = TestBed.inject(HttpTestingController);

// toSignal có thể subscribe ngay khi component/facade được tạo,
// không nhất thiết chờ fixture.detectChanges().
const pending = http.expectOne(req =>
  req.url === '/api/orders' &&
  req.params.get('customerId') === 'c-1'
);

fixture.destroy();
expect(pending.cancelled).toBeTrue();
http.verify({ ignoreCancelled: true });
```

Đây là fragment cần cấu hình TestBed như mục 18 với `OrdersPageComponent` (thay import component). Nếu test chuyển facade sang root provider, giả định “destroy component → toSignal unsubscribe” **không còn tự đúng**, vì DestroyRef của service root gắn với root injector. Điều đó là một **thay đổi kiến trúc** phải được kiểm tra.

### 20.3. Test imperative `takeUntilDestroyed` với controlled Subject

```ts
// event-owner.component.spec.ts
import {
  Component, DestroyRef, InjectionToken, inject
} from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Observable, Subject } from 'rxjs';

const EVENT_STREAM =
  new InjectionToken<Observable<string>>('EVENT_STREAM');

@Component({
  standalone: true,
  selector: 'app-event-owner',
  template: `<p>Event owner</p>`
})
class EventOwnerComponent {
  private readonly destroyRef = inject(DestroyRef);
  private readonly events$ = inject(EVENT_STREAM);
  readonly received: string[] = [];

  constructor() {
    this.events$.pipe(
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(value => {
      this.received.push(value);
    });
  }
}

it('does not receive events after fixture destroy', () => {
  const events$ = new Subject<string>();
  TestBed.configureTestingModule({
    imports: [EventOwnerComponent],
    providers: [
      { provide: EVENT_STREAM, useValue: events$.asObservable() }
    ]
  });

  const fixture = TestBed.createComponent(EventOwnerComponent);
  const component = fixture.componentInstance;
  events$.next('A');
  expect(component.received).toEqual(['A']);

  fixture.destroy();
  events$.next('B');
  expect(component.received).toEqual(['A']);
  events$.complete();
});
```

Test này không cần `fixture.detectChanges()` vì subscription được tạo trong constructor, còn assertion là **side effect consumer** (array `received`), không phải DOM. Nó phân biệt đúng tầng: `takeUntilDestroyed` xử lý teardown của owner.

### 20.4. Long-lived source cần kiểm tra cả unsubscribe count

Khi test WebSocket/event bus, có thể wrap source trong `new Observable(subscriber => { active++; ...; return () => active--; })` rồi assert:

1. Component create ⇒ `active=1`.
2. Component destroy ⇒ `active=0`.
3. Phát event sau destroy ⇒ callback/DOM không đổi.

Đừng chỉ assert view không render sau destroy: một listener leak có thể vẫn nhận dữ liệu và gọi side effect dù DOM không còn.

## 21. Kiểm thử không nhân đôi request khi đổi sang `AsyncPipe/toSignal`

Đổi code sang reactive template đôi khi gây ra request trùng:

```ts
// Ở component:
readonly orders$ = api.list('c-1', '');
readonly orders = toSignal(this.orders$);
```

```html
<!-- Nếu render orders$ | async đồng thời đọc orders() -->
<p>{{ (orders$ | async)?.length }}</p>
<p>{{ orders()?.length }}</p>
```

Đây là **hai consumers** của một cold GET, có thể tạo hai HTTP requests. Test:

```ts
// Fragment cho component bị lặp subscriptions.
const requests = http.match(req =>
  req.method === 'GET' &&
  req.url === '/api/orders'
);
expect(requests.length).toBe(2); // Reproduction của lỗi.
requests.forEach(request => request.flush([]));
```

Sau khi sửa bằng **một view model boundary** hoặc sharing hợp lệ, test acceptance chuyển thành **một GET duy nhất**:

```ts
const request = http.expectOne(req =>
  req.method === 'GET' &&
  req.url === '/api/orders'
);
request.flush([]);
http.expectNone(req => req.url === '/api/orders');
http.verify();
```

### 21.1. Khi `shareReplay` còn consumers root

Nếu một root cache chủ động giữ subscription hoặc dữ liệu, `fixture.destroy()` có thể không hủy network task vì **consumer root vẫn sống**. Điều đó có thể đúng cho background sync, nhưng phải được ghi nhận và test **owner đúng**. Không ép test component hủy mọi GET toàn hệ thống.

### 21.2. Khi `toSignal` được tạo trong constructor

`toSignal` subscribe ngay, không cần template đọc mới subscribe như `AsyncPipe`. Khi so request count, đặt `HttpTestingController.expectOne` **sau khi tạo fixture**, nhưng có thể **trước `fixture.detectChanges()`**. Đừng viết test phụ thuộc vào `detectChanges()` để `toSignal` bắt đầu hoạt động.

## 22. Phân biệt di trú read model và command stream có side effect

Một component thường vừa hiển thị Orders, vừa có nút “Đặt hàng”, “Hủy đơn”, “Xác nhận”. Chúng cần **ownership khác**:

```text
OrdersPageComponent
  ├─ FormControl query ───────────────► switchMap(GET) ─► VM Signal
  │                                      ↑ hủy khi query/view đổi
  │
  └─ Submit button ─► commandId + snapshot ─► Domain command coordinator
                                           ├─ queue/order policy
                                           ├─ backend idempotency/version
                                           └─ ACK/failure/reconciliation state
```

### 22.1. Không dùng `switchMap` cho Save cần bảo toàn

```ts
// Anti-pattern nếu mỗi Save là logical command phải xử lý.
saveClicks$.pipe(
  switchMap(command => api.save(command))
);
```

Request B làm client unsubscribe A, nhưng backend có thể đã commit A. Với **mọi command phải được thử theo thứ tự**, dùng `concatMap` trong **owner sống đủ lâu** và bắt lỗi trong inner:

```ts
// Fragment trong domain coordinator.
saveCommands$.pipe(
  concatMap(command =>
    api.save(command).pipe(
      map(ack => ({
        kind: 'success' as const, commandId: command.id, ack
      })),
      catchError(error => of({
        kind: 'unknown-or-failed' as const,
        commandId: command.id,
        error
      }))
    )
  )
);
```

`saveCommands$` và `api.save` thuộc một coordinator được khai báo ngoài component; đây là fragment về operator, không phải một queue bền vững hoàn chỉnh. Với independent commands, `mergeMap` có concurrency limit và version guards có thể phù hợp. Với Save quan trọng, browser reload còn yêu cầu durable outbox/ACK status lookup.

### 22.2. “Hủy vì user rời view” cũng là policy

Nếu view đóng, một GET chỉ để render nên bị hủy; một Save đã được chấp nhận có thể phải tiếp tục. Nếu bạn chuyển Save subscription từ component sang facade **component-scoped** rồi dùng `takeUntilDestroyed`, lệnh có thể vẫn bị hủy. Thay đổi cú pháp chưa giải quyết **lifetime mismatch**.

### 22.3. Phân biệt timeout và failure chắc chắn

HTTP POST/PATCH timeout có thể có outcome không rõ: server đã commit nhưng ACK mất. Không báo “chắc chắn không lưu” rồi gửi lại command ID mới. Cần idempotency key ổn định, đối soát command status, backend dedup và xử lý conflicts/version.

### 22.4. NgRx Effects không tự có lifetime giống component

Nếu command vào root NgRx Effects, destroy component không tự destroy Effects runner. Điều này có thể tốt cho Save tiếp tục sau navigation; nhưng root Effects vẫn không sống qua browser reload, và cần tách cache/auth/tenant scope. Unit test Effect không đăng ký runner và subscribe một Effect thêm lần thứ hai, vì có thể tạo duplicate HTTP.

## 23. Chẩn đoán các lỗi thường gặp sau migration

| Triệu chứng | Nguyên nhân có khả năng | Bằng chứng/test và hướng xử lý |
| --- | --- | --- |
| Rời trang vẫn nhận callback HTTP | Inner `subscribe` legacy không nằm trong owner cleanup. | Destroy fixture, `TestRequest.cancelled===true` cho GET owned by view. |
| GET cũ ghi đè GET mới | `mergeMap` hoặc nested subscribe trên query latest-only. | Test A pending rồi B, expect cancel A và DOM B. |
| GET A chỉ bị hủy sau 250 ms dù user đã nhập B | `debounceTime` đặt trước `switchMap`. | Test subscription window; chuyển outer switchMap trước timer nếu UX yêu cầu. |
| Sau HTTP 503, search tiếp không chạy | `catchError` ở outer làm hoàn tất stream. | Test error A → query B vẫn tạo GET. |
| View “Không có dữ liệu” khi server 503 | `catchError(() => of([]))` làm mất error semantics. | State union có `error`, test 503 và success empty riêng. |
| Loading biến mất khi GET B vẫn pending | Callbacks A/B cùng sửa boolean `loading`. | Một VM union gắn query identity. |
| OnPush Signal có data nhưng DOM không đổi | Template không đọc Signal, thiếu notification/fixture chưa render. | Test source, `whenStable`, DOM; kiểm tra `toSignal` owner. |
| Page render khi test ép detectChanges nhưng production không tự đổi | Test che thiếu scheduling/markForCheck với field thường. | Dùng `AsyncPipe`/Signal hoặc `markForCheck`; test không ép CD sau notification. |
| Angular báo thiếu injection context | `toSignal`/`takeUntilDestroyed()` được gọi ngoài context mà không truyền injector/DestroyRef. | Tạo bridge trong constructor/field initializer, truyền explicit DestroyRef trong method. |
| `toSignal(requireSync:true)` throw | Source chưa phát đồng bộ tại subscribe (HTTP/Subject). | Dùng `initialValue` hoặc xử lý `undefined` ở template. |
| Hai GET cho cùng URL | Dùng hai `AsyncPipe` trên cold source hoặc `toSignal` cộng `AsyncPipe`. | `HttpTestingController.match`/`expectOne`, một read model hoặc sharing có chủ đích. |
| Re-enter route hiển thị data tenant cũ | Root cache keyed sai hoặc facade root giữ local UI state. | Test scope/auth change, cache invalidation, provider scope. |
| Refresh click nhưng không có GET | `distinctUntilChanged` vô tình loại refresh giống filter hiện tại. | Test refresh cùng query; explicit refresh intent. |
| Refresh click quá sớm bị bỏ | `withLatestFrom` chưa nhận filters initial. | Disable button trước ready hoặc queue refresh intent, test cold initial route. |
| HTTP subscribe ngay trước detectChanges | `toSignal` subscribe trong constructor/facade initializer. | Assert request sau `createComponent`, không chờ template. |
| `AsyncPipe` không nhận `Subject.next` đầu | `next` xảy ra trước template subscribe và source không replay. | Render đầu tiên trước emission, hoặc thiết kế replaying read source. |
| Form và Signal cập nhật liên tục lặp nhau | Hai write owners với effects đồng bộ qua lại. | Chọn một source of truth, bridge một chiều, test no loop. |
| `computed` dựa trên field không reactive | Callback computed không đọc Signals đúng. | Thay field bằng Signal/derive từ VM, test dependency updates. |
| Timer/polling còn chạy sau destroy | `interval` subscription không teardown theo đúng owner. | Test active counter sau `fixture.destroy()` bằng fake clock. |
| GET bị hủy khi Save đang thực hiện | Dùng chung `switchMap` cho query và command writes. | Tách streams, Save queue có owner dài hạn; test command ACK. |
| Save mất khi đóng modal | Queue component-scoped, teardown đúng nhưng owner sai. | Chuyển queue sang feature/root/outbox theo contract. |
| Root queue mất sau reload | RxJS memory không durable. | Outbox/remote ACK contract, recovery test. |
| Reducer Store nhận result lỗi thời | Effect khác/cache/websocket ngoài `switchMap` gửi stale action. | Request ID/scope guard và reducer unit test. |
| ShareReplay giữ state cũ qua logout | Cache/root service không partition auth/tenant. | Invalidation/auth reset và security tests. |
| Mỗi test qua một mình nhưng chạy cả suite flaky | Mock route Subject/shared service/spy không reset giữa tests. | Fresh TestBed, Subject, fake clock và `http.verify` trong teardown. |
| Browser/SSR crash vì `document` | Side effect dùng browser global khi SSR. | `Title` service/platform-aware side effect; SSR integration test. |

### 23.1. Phân biệt ba cách “fix nhanh”

```ts
// 1) Chỉ thêm unsubscribe: xử lý lifecycle, không tự xử lý race.
this.subscriptions.add(
  route.paramMap.subscribe(() => this.load())
);

// 2) Dùng switchMap: xử lý latest-only race trong inner.
const results$ = route.paramMap.pipe(
  switchMap(params => api.list(params.get('customerId') ?? '', ''))
);

// 3) Dùng AsyncPipe/toSignal: giao consumption cho view/injector.
readonly vm = toSignal(vm$);
```

Một migration đầy đủ thường kết hợp **(2) và (3)** cho GET read model, hoặc **(2) + `takeUntilDestroyed`** khi consumer thực hiện side effect imperative. Không lấy (1) để thay (2) và ngược lại.

### 23.2. Một test chỉ count=0 subscriptions sau destroy chưa đủ

Nếu GET A và B đã cùng chạy rồi complete trước destroy, `activeSubscriptions=0` ở cuối vẫn có thể đúng dù đã xảy ra race và UI sai. Hãy test **đúng thời điểm**:

- A pending, B đến ⇒ A canceled trước khi A có thể phát.
- B đang pending, component destroy ⇒ B canceled.
- B lỗi, C đến ⇒ C vẫn được xử lý.

Đó là ba hợp đồng khác nhau: **latest-only**, **lifecycle**, **error recovery**.

### 23.3. Kết quả domain được phân biệt với trình bày UI

Không đưa HTTP response thẳng vào writable field rồi dùng `effect` để đoán trạng thái loading/success. Thay bằng typed outcome. View test nên assert DOM, còn domain/HTTP test assert request identity, payload và cancellation. Với async error, không để thông báo lỗi chứa PII hoặc raw exception của backend hiển thị công khai.

## 24. Ma trận chấp nhận migration theo từng tầng

Mục tiêu là chứng minh **hành vi tốt hơn và không mất khả năng cũ**. Một ma trận đầy đủ:

| Tầng | Tình huống | Kiểm thử chính | Điều cần chứng minh |
| --- | --- | --- | --- |
| Pure RxJS | Query A rồi B overlap | `TestScheduler.run` | A unsubscribe tại B, chỉ B result. |
| Pure RxJS | Consumer unsubscribe khi A pending | `expectSubscriptions` | Không emission sau teardown. |
| Router | customerId c-1 → c-2 | Controlled `paramMap` | A canceled và GET B có params đúng. |
| Router | customerId bị xóa | Controlled `paramMap` | Không GET với ID rỗng, VM no-customer. |
| Form | Query burst | `fakeAsync/tick` | Chỉ GET sau debounce đúng deadline. |
| Form | Query giống giá trị cũ | `distinctUntilChanged` test | Không GET dư trừ khi refresh. |
| Refresh | Click cùng query | `HttpTestingController` | GET vẫn được tạo theo intent refresh. |
| HTTP | GET A 503 rồi B success | HTTP testing | Error VM và stream còn sống. |
| HTTP | Search B đến trước A response | HTTP testing | A.cancelled, không stale DOM. |
| HTTP | Duplicate view consumers | Request count | Một GET nếu chỉ một read model consumer. |
| View | Loading state | ComponentFixture DOM | Hiển thị loading đúng query. |
| View | Success empty vs error | ComponentFixture DOM | Không trộn “không có kết quả” và HTTP lỗi. |
| View | OnPush Signals | `whenStable`, DOM | Signal notification làm DOM cập nhật. |
| Interop | `toSignal` từ cold source | Injection context + spy | Một subscription, initial policy đúng. |
| Interop | `toSignal` component destroy | Owner fixture | Source unsubscribed. |
| Imperative | `takeUntilDestroyed` side effect | Controlled Subject | Callback không chạy sau destroy. |
| State | Computed count từ VM | Signal/unit test | Không có writable count bản sao. |
| Facade | Hai page instances | Feature provider test | Không chia sẻ queryControl ngoài ý muốn. |
| Store | Success A sau request B | Reducer test | Request identity guard bỏ stale result. |
| Cache | Switch tenant/logout | Repository test | Invalidate và phân quyền đúng. |
| Save | Rời view khi Save pending | Domain coordinator test | Ownership theo contract, không hủy sai. |
| Save | Retry/mất ACK | Backend contract | ID ổn định, dedup và đối soát. |
| SSR | Render/chạy ngoài browser | Platform-aware integration | Không thao tác browser globals sai context. |

### 24.1. Definition of Done có thể đo được

Chỉ đánh dấu migration hoàn tất khi:

1. Không còn nested HTTP subscribe trong code path GET của feature.
2. Mỗi subscription còn lại có owner + teardown rõ.
3. Query A/B overlap, route switch, error recovery và destroy có regression tests.
4. Không còn duplicated writable state vô chủ hoặc request trùng ngoài policy.
5. Ngữ nghĩa empty/loading/error/stale đúng hợp đồng trước và sau migration.
6. Save/command flows không bị chuyển sang cancellation policy của GET.
7. Feature provider/cache/auth scope phù hợp với multi-tab/tenant.
8. Team biết dùng tool nào để debug một request bị hủy hay vẫn chạy.

### 24.2. Quy trình review code có thể áp dụng

Reviewer nên yêu cầu tác giả chỉ ra **một dòng code minh chứng** cho từng điều:

- **Source:** dữ liệu bắt đầu từ đâu? (`route.paramMap`/`form.valueChanges`/`Store`)
- **Projection:** ai kết hợp và lọc emissions? (`combineLatest`/`distinctUntilChanged`)
- **Concurrency:** ai quyết định GET trước bị hủy? (`switchMap`)
- **Read model:** ai mô hình hóa loading/success/error? (typed `OrdersVm`)
- **Consumer:** ai subscribe và đọc? (`AsyncPipe`/`toSignal`)
- **Owner:** subscription kết thúc với view/injector nào? (fixture teardown)
- **Test:** bằng chứng request cancel, DOM update và recovery?

Nếu thiếu một mắt xích, PR chưa đủ minh bạch dù code giảm 100 dòng.

## 25. Bài tập thực hành

Các bài tập độc lập trừ khi đề nói rõ dùng lại dữ kiện của màn hình Orders xuyên suốt bài. Hãy thử viết **lý do chọn owner/operator và test kiểm chứng** trước khi xem hướng dẫn tự đối chiếu ở mục 26. Với bài marble `TestScheduler.run`, giả định một frame là một đơn vị thời gian ảo.

### Bài 1 — Phân loại manual subscriptions

Một component có bốn `subscribe()`: (A) `route.paramMap` để tải data, (B) `form.valueChanges` để cập nhật filter, (C) `window resize stream` để gọi thư viện chart imperative, (D) `Store.select` chỉ để chép `orders` vào field render. Subscription nào nên đưa vào view-model pipeline và subscription nào có thể giữ với `takeUntilDestroyed`?

### Bài 2 — Nested subscribe còn điều gì sai sau khi thêm unsubscribe?

Legacy:

```ts
route.paramMap.subscribe(params => {
  api.list(params.get('customerId')!, '').subscribe(orders => {
    this.orders = orders;
  });
});
```

Developer thêm cả inner subscriptions vào `Subscription` collection và unsubscribe trong `ngOnDestroy`. Đã giải quyết được race A/B chưa? Viết pipeline đúng cho latest-only.

### Bài 3 — Xác định hai điểm cancellation

GET A active; query B tới; sau đó component destroy khi GET B vẫn pending. Hãy ghi **khi nào A/B bị hủy** và operator/API nào chịu trách nhiệm cho từng thời điểm.

### Bài 4 — AsyncPipe hay manual subscribe?

Một `orders$` chỉ được template đọc và không có side effect imperative. Chọn `AsyncPipe` hay `subscribe()` trong component? Cách kiểm tra DOM và unsubscribe sau destroy?

### Bài 5 — toSignal và thời điểm subscribe

Component field initializer gọi `toSignal(http.get('/api/orders'))`. HTTP subscription bắt đầu khi `createComponent` hay chỉ sau `fixture.detectChanges`? Vì sao `toSignal` không thể mặc định dùng `requireSync:true` với HTTP?

### Bài 6 — Initial value không gây hiểu nhầm

Khi Router chưa phát `customerId`, một người thêm `initialValue:{kind:'no-customer'}` cho VM dù có thể sau đó route có customer. Vấn đề UX/semantics là gì? Đề xuất cách khác.

### Bài 7 — Một source of truth cho query

Một trang vừa dùng `FormControl.valueChanges`, vừa dùng `signal('')`, vừa dùng URL query param để lưu cùng `term`. Team muốn effects tự đồng bộ ba biến. Nêu nguy cơ và chọn nguồn authoritative nếu deep link/back-forward là yêu cầu bắt buộc.

### Bài 8 — Computed hay writable count?

VM có `{kind:'success',orders:[...]}`. Component còn lưu `orderCount=signal(0)` và subscribe VM để set count. Có cần không? Viết derived count phù hợp.

### Bài 9 — Default/OnPush và DOM

`vm()` đúng nhưng DOM OnPush vẫn hiển thị data cũ trong test vì assert ngay sau HTTP `flush`. Bạn nên kiểm tra những gì và chờ công cụ nào để biết view đã render?

### Bài 10 — Debounce tính thời gian

Input “a” đến t0, “ab” đến t100, `debounceTime(250)`; không còn input sau đó. GET “ab” được tạo ở thời điểm nào nếu operator đứng ngay trước `switchMap`? GET A đang active có bị hủy ngay t100 không?

### Bài 11 — Cancel ngay nhưng đợi mới gửi

Yêu cầu: bất kỳ input mới đều phải hủy GET cũ ngay; chỉ gửi request cho input đứng yên 250 ms. Viết cấu trúc outer `switchMap` + inner timer và giải thích sự khác biệt với bài 10.

### Bài 12 — Marble query A/B

Cho hot `'-a-b----|'` với A t1, B t3; cold A `'-----x|'`, cold B `'--x|'`; dùng `switchMap`. Tính output và subscriptions A/B. Nếu consumer unsubscribe t4 thay vì để stream chạy hết, output có gì?

### Bài 13 — HTTP 503 và query tiếp theo

GET A trả 503; GET B đến sau đó. Nếu `catchError(() => of([]))` nằm ngoài `switchMap`, điều gì có thể xảy ra? Viết state/error boundary tốt hơn.

### Bài 14 — Loading false quá sớm

Legacy có hai requests A/B overlap, cả hai callback `finalize(()=>this.loading=false)`. A complete/cancel trước B. Tại sao UI loading có thể sai? Nêu hai cách sửa.

### Bài 15 — Hai AsyncPipe gây request trùng

Template đọc `(orders$ | async)` hai lần trong hai DOM nodes, nguồn là cold HTTP. Có thể tạo mấy GET? Hãy đưa hai giải pháp để không nhân đôi request và một test phát hiện.

### Bài 16 — shareReplay và cache auth

Một root cache dùng `shareReplay(1)` cho GET orders theo customer c-1. User logout rồi login tenant khác cũng mở customer ID trùng. Tại sao rất nguy hiểm? Cần key/invalidation/ownership nào?

### Bài 17 — takeUntilDestroyed ngoài injection context

Một method `onClick()` tạo subscription và gọi `takeUntilDestroyed()` không truyền gì. Vì sao có thể lỗi? Viết mẫu dùng explicit `DestroyRef`.

### Bài 18 — Root service không theo component destroy

Facade đặt `providedIn:'root'` và có `toSignal(vm$)`. User destroy page, nhưng subscription vẫn active. Có phải Angular hỏng không? Cách sửa nếu VM thật sự chỉ thuộc page?

### Bài 19 — Controlled Subject để test cleanup

Một component dùng `takeUntilDestroyed` subscribe event bus. Thiết kế test chứng minh sau destroy không còn callback và không còn subscriber active. Vì sao assert DOM không đổi chưa đủ?

### Bài 20 — Missing customerId

Route chuyển từ c-1 sang route thiếu `customerId` trong lúc GET c-1 active. Pipeline `filter(customerId => !!customerId)` trước `switchMap` có thể gây lỗi gì? Viết branch xử lý đúng.

### Bài 21 — Refresh cùng query

Người dùng bấm Refresh khi term và customerId không đổi. Nếu toàn stream có `distinctUntilChanged` chỉ theo query key, click có thể bị loại. Bạn sẽ mô hình hóa intent Refresh khác thế nào?

### Bài 22 — Refresh trước khi có filter

Facade dùng `refreshClicks$.pipe(withLatestFrom(filters$))`. Nếu user click khi `filters$` chưa phát, chuyện gì xảy ra? Đề xuất hai chính sách xử lý theo UX.

### Bài 23 — Chuyển sang NgRx có cần thiết?

Màn hình chỉ có một filter và một GET, không chia sẻ state. Developer đề nghị tạo NgRx action/reducer/effect chỉ để bỏ ba lời gọi `subscribe()`. Đánh giá chi phí/lợi ích và đề xuất phương án nhỏ hơn.

### Bài 24 — Hai instances cùng mở

Một component-scoped facade được đổi sang root service. Hai side panels độc lập có customerId khác nhau nhưng chia sẻ `queryControl`. Nêu regression và test identity/state cần thêm.

### Bài 25 — Save không được hủy khi rời trang

GET orders chỉ dùng cho view, nhưng nút Submit đã phát một command có `commandId` và backend đang xử lý. Nếu user chuyển route, GET và Save nên có lifetime thế nào? `switchMap` có phù hợp cho Save không?

### Bài 26 — Số HTTP requests và giá trị cuối

Sau migration, test chỉ assert DOM cuối hiển thị Orders B. Tại sao vẫn chưa chứng minh đã giảm các GET không cần thiết? Nêu thêm ít nhất hai assertions.

### Bài 27 — Migration plan có thể rollback

Bạn có một component 600 dòng chứa router subscriptions, form subscriptions, HTTP, timer, Save và analytics. Hãy đề xuất một thứ tự **ít nhất sáu bước** đủ an toàn cho production, kèm điểm kiểm thử cho mỗi nhóm.

### Bài 28 — Xây ma trận regression

Một trang Orders dùng route param, form debounce, Signal VM, component-scoped facade, refresh button, API GET và root Save coordinator. Đề xuất **ít nhất 10 test cases** thuộc bốn nhóm **state/render, request/cancellation, lifecycle/ownership, command/backend contract**. Nêu rõ test nào dùng `HttpTestingController`, `TestScheduler` và component fixture.

## 26. Đáp án và giải thích để tự đối chiếu

<details>
<summary>Mở gợi ý đáp án chi tiết cho 28 bài tập</summary>

**Bài 1.** (A) route param và (B) form changes nên đi vào **cùng một query-intent pipeline** với `combineLatest` hoặc thao tác tương đương, rồi `switchMap` GET; cả hai có read model đưa tới `AsyncPipe/toSignal`. (D) Store selector chỉ để render nên dùng `selectSignal` hoặc `AsyncPipe` trực tiếp. (C) side effect chart imperative có thể giữ `subscribe` nhưng cần `takeUntilDestroyed` với owner view và tránh gọi chart sau destroy. Không chuyển C thành writable Signal vô cớ.

**Bài 2.** Chưa. Unsubscribe tất cả lúc destroy chỉ sửa owner lifetime, không ngăn GET A trả sau GET B khi component vẫn sống. Cần `route.paramMap.pipe(map(id),switchMap(id=>api.list(id,'')))` và consumer do `AsyncPipe/toSignal` hoặc `takeUntilDestroyed` sở hữu. Nếu ID biến mất, phải phát no-customer và cancel request cũ chứ không đơn thuần filter bỏ emission.

**Bài 3.** A bị unsubscribe **khi B được phát tới `switchMap`** (ngay hoặc sau debounce, tùy pipeline); B được subscribe theo policy. Khi component destroy, `AsyncPipe` unsubscribes hoặc `toSignal` được dọn bởi injector, khiến outer subscription và active inner B bị hủy. Hai cancellation có trigger và mục đích khác nhau.

**Bài 4.** Ưu tiên `AsyncPipe` nếu Observable chỉ làm read model template. Một `@if(vm$ | async; as vm)` tránh nhiều consumers. Test render ban đầu, phát GET response có kiểm soát, `await fixture.whenStable()` và assert DOM. Destroy fixture trong lúc GET pending, assert `TestRequest.cancelled`.

**Bài 5.** `toSignal` subscribe khi được **khởi tạo trong injection context** (thường lúc component/facade constructor/field initialization), không đợi detectChanges như AsyncPipe. `HttpClient.get` chưa phát đồng bộ nên `requireSync:true` không phù hợp; dùng `initialValue` có nghĩa hoặc xử lý `undefined`/`initializing` trong template.

**Bài 6.** `no-customer` biểu thị **không có ID hợp lệ**, khác “router chưa phát data”; UI có thể nháy “Chưa chọn khách hàng” sai trước khi URL được xử lý. Dùng `toSignal(vm$)` có `undefined` ban đầu và template hiển thị “Đang khởi tạo”, hoặc mở rộng union với `{kind:'initializing'}` rồi chuyển khi paramMap phát.

**Bài 7.** Ba writable owners tạo loop, race, duplicate navigations và mismatch browser history. Nếu deep link/back là bắt buộc, **Router queryParamMap** là authoritative source; FormControl/Signal phản ánh URL qua binding có guard hoặc phục hồi state, user change tạo Router navigation theo policy. Test back/forward và không lặp event/navigation vô hạn.

**Bài 8.** Không cần writable count. Nếu VM là Signal: `readonly count=computed(()=>this.vm()?.kind==='success'?this.vm()!.orders.length:0)`, nhưng nên **đọc một lần vào biến** để type narrowing đúng, ví dụ `const value=this.vm();return value?.kind==='success'?value.orders.length:0;`. Với AsyncPipe, lấy `vm.orders.length` ở success template. Count derived không có lệnh `set` độc lập.

**Bài 9.** Trước hết assert `vm()` thực sự có success B, sau đó xác minh template đọc `vm()` hoặc `AsyncPipe`. Với state notification Angular, dùng `await fixture.whenStable()` rồi đọc `fixture.nativeElement.textContent`; nếu chỉ muốn test render khi CD được ép, `fixture.detectChanges()` nhưng **không tuyên bố đã test auto scheduling**. Kiểm tra OnPush, injector owner và DOM binding.

**Bài 10.** “ab” tới t100 và deadline là **t350**, nên nếu đứng trước `switchMap`, chỉ đến t350 mới hủy GET A (nếu còn active) và tạo GET “ab”. GET A **không tự bị cancel ở t100**, có thể phát success cũ trong thời gian chờ. Nếu UX không cho phép, đổi pipeline.

**Bài 11.** Dùng `rawQueries$.pipe(switchMap(query=>timer(250).pipe(switchMap(()=>api.list(...)))))`. Outer switchMap nhận raw input ngay, nên B cancel timer/HTTP A ngay khi B tới; timer mới chỉ delay việc gửi GET B. Nếu cần loading B ngay, bọc `concat(of(loadingB),timer(...).pipe(...))`. Route change có thể cần timer khác hoặc không delay.

**Bài 12.** A subscribe t1, bị hủy t3 khi B tới; B subscribe t3, next t5, complete t6, outer complete t8. Output `-----b--|`; A subscription `-^-!`; B `---^--!`. Nếu consumer unsubscribes t4 thì **không còn emission nào** (B dự kiến phát t5, A đã bị cancel t3); subscription B kết thúc t4, tức `---^!`.

**Bài 13.** `catchError` nằm ngoài có thể thay thế entire stream bằng `of([])` rồi complete, làm lần query B sau error không xử lý nữa. Đặt catch **trong** `api.list(...).pipe(...)`, map success thành `{kind:'success',orders}`, error thành `{kind:'error',message}`, thêm loading theo từng intent. Không map HTTP lỗi thành “success empty”.

**Bài 14.** `finalize` chạy cả khi cancel/error/complete, nên A có thể set loading false trong khi B còn active. Cách sửa (1) dùng **một union VM trong `switchMap`** với loading/success/error theo request hiện hành, không manual boolean; (2) nếu có state/Store nhiều nguồn, dùng `activeRequestId` guard trước khi cập nhật loading/result. Không dựa vào finalize để khẳng định ACK.

**Bài 15.** Có thể có **hai GET** vì hai AsyncPipe subscribe vào một cold HTTP Observable độc lập. Cách 1: một `@if (orders$ | async; as orders)` và dùng alias trong block; cách 2: sharing bằng `shareReplay({bufferSize:1,refCount:true})` theo owner phù hợp. Test `HttpTestingController.expectOne` thay vì thấy `match(...).length===2`, cùng `verify` để phát hiện duplicate.

**Bài 16.** Key `customerId` có thể trùng giữa tenants, nên root cache chưa phân biệt auth/tenant sẽ rò dữ liệu giữa phiên đăng nhập. Cần **key theo tenant/user/auth scope**, reset/invalidate khi logout/role change, TTL/revalidation và backend authorization. `shareReplay(1)` không tự bảo đảm data isolation hay cache invalidation.

**Bài 17.** `takeUntilDestroyed()` không có tham số cần injection context để lấy DestroyRef; trong một method thường không còn context, có thể báo lỗi. Tạo `private readonly destroyRef=inject(DestroyRef)` trong class rồi `source$.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(...)` trong method. Đảm bảo chỉ khởi tạo một subscription theo action cần thiết.

**Bài 18.** Không phải Angular hỏng. `toSignal` của root facade được dọn khi **root injector** destroy, không phải khi page component đóng. Nếu read model chỉ thuộc page, dùng `@Injectable()` + `providers:[Facade]` tại page hoặc chuyển subscription sang `AsyncPipe` của page. Nếu root ownership cố ý, test caching/background semantics thay vì mong page destroy cleanup.

**Bài 19.** Dùng controlled `Subject`/`Observable` có teardown counter, tạo component, phát A và assert callback nhận; destroy fixture, assert counter trở 0; phát B rồi assert callback count không tăng. Chỉ assert DOM không đổi chưa đủ vì component đã rời DOM nhưng listener leak có thể vẫn gọi analytics/network/side effects.

**Bài 20.** `filter` bỏ emission có missing ID, nên **không phát ý định mới tới `switchMap`**, GET c-1 có thể vẫn active và result hiển thị dưới route sai. Thay bằng `switchMap(id=>!id?of({kind:'no-customer'}):api.list(id,...).pipe(...))`; phát no-customer hủy GET cũ. Test `first.cancelled=true` và không GET với ID rỗng.

**Bài 21.** Xem Refresh là **event intent riêng**, không chỉ một query value mới. Một pattern là `merge(filters$,refreshClicks$.pipe(withLatestFrom(filters$),map(([,filters])=>filters)))` rồi `switchMap` GET; filter source được share đúng scope. Click cùng filters vẫn tạo emission mới từ refresh branch, không bị `distinctUntilChanged` loại ở outer intent stream.

**Bài 22.** `withLatestFrom` không phát khi source phụ `filters$` chưa có giá trị, nên click sớm có thể **bị bỏ**, không tự queue. Policy (1) disable Refresh cho đến khi filters ready; policy (2) ghi nhận ý định refresh, chạy khi filters sẵn (cần pending-intent state/queue và test). Đừng âm thầm mất click nếu UX hứa request sẽ được xử lý.

**Bài 23.** Với một filter và một GET không có state sharing, NgRx Store/Actions/Reducer/Effects tăng boilerplate/coordination hơn lợi ích. Bước nhỏ hơn: `combineLatest + switchMap + typed OrdersVm + AsyncPipe`, hoặc `toSignal` trong component. Chỉ mở rộng lên facade/Store nếu có nhiều components, shared cache, commands, audit hay lifecycle dài hạn.

**Bài 24.** Root facade có một `queryControl` và một VM, nên panel A và B có thể dùng chung term, ghi đè scope/hiển thị data sai. Nếu phải local, provide facade tại từng component và test `fixtureA.facade!==fixtureB.facade`, input A không đổi B, request params khớp customer mỗi panel. Nếu root shared cố ý, partition state theo scope key và test isolation.

**Bài 25.** GET owned by page nên hủy khi view/query thay. Save command đã accepted có thể phải tiếp tục ở domain coordinator/root/feature hoặc durable outbox; không gắn nhầm vào `takeUntilDestroyed` của page. `switchMap` không phù hợp khi mọi Save command/ACK phải được theo dõi: B có thể unsubscribe A dù server vẫn commit. Dùng ordered/independent queue và idempotency backend.

**Bài 26.** DOM B đúng không chứng minh A đã bị hủy hay không có HTTP trùng. Thêm `first.cancelled===true` hoặc `expectSubscriptions` của A, `HttpTestingController.expectOne` cho GET B, `http.expectNone` request dư, `verify`, và test destroy pending GET. Nếu state nhiều nguồn, thêm reducer requestId guard test.

**Bài 27.** Một thứ tự an toàn: (1) inventory subscriptions/owner và chụp baseline; (2) tests route/form/GET race; (3) hợp nhất read pipeline `route+form+switchMap`; (4) typed VM + error recovery và template `AsyncPipe`; (5) bỏ nested/manual read subscriptions; (6) side effects chart/analytics sang `takeUntilDestroyed`; (7) tách Save command sang coordinator đúng lifetime; (8) kiểm tra cache/duplicate HTTP và provider scope; (9) chạy regression/hành vi SSR/route. Mỗi bước có test ứng với tầng trước khi chuyển bước tiếp theo.

**Bài 28.** Ma trận ví dụ:

1. [State/render] Initial loading VM/DOM đúng; fixture.
2. [State/render] HTTP success B render orders B; fixture + HTTP.
3. [State/render] Empty success khác error 503; fixture + HTTP.
4. [Request/cancellation] c-1→c-2 hủy GET A; `HttpTestingController`.
5. [Request/cancellation] Query burst sau 250 ms chỉ tạo GET cuối; `fakeAsync/tick` + HTTP.
6. [Request/cancellation] Pure `switchMap` subscription timeline; `TestScheduler`.
7. [Request/cancellation] Refresh cùng query vẫn có GET; HTTP.
8. [Lifecycle] Destroy AsyncPipe/toSignal khi GET pending → cancelled; fixture + HTTP.
9. [Lifecycle] Component imperative side effect sau destroy không còn callback; Subject + fixture.
10. [Lifecycle] Hai page instances có facade khác nhau; fixture identity/state isolation.
11. [Request/cancellation] 503 rồi query mới vẫn hoạt động; HTTP.
12. [State/render] Không có customerId thì no-customer, không GET; route mock + fixture.
13. [Command/backend] Save tiếp tục khi page đóng theo owner; coordinator integration.
14. [Command/backend] Retry Save giữ commandId, server dedup/ACK status; backend contract.

Test `TestScheduler` chỉ chứng minh timeline Observable; `HttpTestingController` chỉ chứng minh HTTP client lifecycle; fixture chứng minh UI/owner; **backend contract tests** mới xác minh persistence/idempotency. Không dùng test duy nhất thay thế bốn nhóm.

</details>

## 27. Checklist review khi chuyển component sang lifecycle rõ

### 27.1. Kiểm kê source và state

1. **Nguồn:** Có liệt kê hết `route.paramMap`, `queryParamMap`, `FormControl.valueChanges`, HTTP, Store selectors, timers và event buses không?
2. **Scope:** Mỗi source/VM thuộc component, feature, root, tenant hay entity? Có hai view dùng cùng một singleton vô ý không?
3. **State authority:** URL, FormControl, Signal hay Store là chủ nguồn term/customerId? Có hai writable copies cần đồng bộ qua effect không?
4. **Derived state:** Count, hasData, canRefresh có được dẫn xuất thay vì duy trì writable state bản sao?
5. **Request identity:** GET result có gắn với query/scope hiện hành không? Có stale result từ cache/Effects khác không?

### 27.2. Hợp đồng subscription và cancellation

6. **Consumer:** Ai gọi subscribe cuối cùng — `AsyncPipe`, `toSignal`, Effect runner hay imperative side effect?
7. **Injection context:** `toSignal`/`takeUntilDestroyed` có đúng context hoặc explicit DestroyRef không?
8. **Destroy:** Component/facade có owner đúng, teardown GET/timers/listeners khi destroy không?
9. **Latest-only:** `switchMap` có ở đúng boundary để hủy GET cũ? Debounce có trì hoãn cancellation không?
10. **One-shot vs long-lived:** HTTP hoàn tất tự nhiên không được coi là lý do bỏ qua subscription outer route/form còn dài hạn.
11. **Side effects:** Subscription imperative còn lại có mục tiêu hợp lệ, error path và cleanup rõ?
12. **Write commands:** Save/Submit có policy riêng về queue/ACK, không bị hủy bởi query/view lifecycle trái yêu cầu?
13. **Unknown outcome:** Client timeout/cancel có bị nhầm với server rollback không?

### 27.3. RxJS, Signals và template

14. **Read model:** Có một union loading/success/error/no-customer (hoặc stale-aware) hợp lệ?
15. **Error:** `catchError` nằm trong HTTP inner để outer vẫn nghe các input mới?
16. **Initial state:** `toSignal` có initialValue đúng nghĩa hoặc template xử lý `undefined`? Không lạm dụng requireSync.
17. **Change detection:** OnPush template đọc Signals/AsyncPipe thật, test kiểm tra DOM sau render phù hợp?
18. **Duplicate subscription:** Không vừa `AsyncPipe` vừa `toSignal` trên cold GET không share/không cần thiết?
19. **Sharing/cache:** `shareReplay` có đúng refCount/lifetime/tenant key/invalidation, không giữ data nhạy cảm sau logout?
20. **Refresh:** Cùng filters vẫn tạo GET khi user thật sự click; refresh sớm được xử lý/disabled theo UX?
21. **Coalescing:** `toObservable`/Signals không được dùng làm command log nếu mọi event cần bảo toàn?

### 27.4. Testing, rollout và an toàn

22. **Overlap test:** A pending rồi B đến, assert A cancel và B render đúng.
23. **Error recovery:** GET 503 rồi query tiếp theo vẫn tạo request/hiển thị success.
24. **Destroy test:** `TestRequest.cancelled` và event subscriber count sau fixture.destroy.
25. **Timing test:** Debounce/retry timers dùng TestScheduler/fake clock, không sleep thật.
26. **HTTP tests:** `HttpTestingController.expectOne/expectNone/verify` kiểm tra cả params, số requests và hủy.
27. **State tests:** Reducer/Signal source identity và selector kết quả đúng scope, không chỉ DOM cuối.
28. **Multi-instance:** Test hai component/facade instances, route/tenant switch, cache isolation.
29. **SSR/platform:** Không thao tác browser globals vô điều kiện khi SSR/hydration.
30. **Regression policy:** PR có baseline, acceptance matrix, lý do operator/owner và rollback plan không?
31. **Backend security:** Backend vẫn xác thực customer/tenant và phân quyền; client cancellation chỉ là tối ưu đọc.
32. **Post-release:** Có quan sát request counts, pending subscriptions, error rate, latency và status UI khi rapid navigation không?

## 28. Tổng kết

**Di trú component subscribe thủ công sang mô hình quản lý vòng đời rõ** không có nghĩa phải xóa mọi `subscribe()`. Mục tiêu là đặt **subscription dưới đúng owner**, chuyển **state hiển thị** sang `AsyncPipe` hoặc `toSignal`, dùng **`takeUntilDestroyed`** cho các side effects imperative thực sự, và dùng **`switchMap`** để hủy GET lỗi thời khi route/query thay đổi. Những cơ chế này giải quyết những trách nhiệm **khác nhau**: *ai sở hữu consumer*, *khi nào hủy inner*, *state được dẫn xuất thế nào* và *DOM cập nhật khi nào*.

Với hệ thống nhiều component, hãy chọn **facade/ComponentStore/SignalStore/NgRx Store** theo phạm vi ownership và data sharing, không chọn chỉ vì muốn ẩn `subscribe`. Đừng tạo state bản sao từ FormControl, URL, Signal và Store; đừng dùng cache `shareReplay` như một thay thế cho invalidation/authorization; đừng biến GET latest-only và Save must-preserve thành cùng một concurrency policy. Lệnh ghi có ACK, version và idempotency cần owner/lifetime riêng, đôi khi cần durable outbox sau reload.

Một migration chỉ được xem là đáng tin khi test chứng minh: **GET A bị cancel khi B đến**, **HTTP lỗi không làm chết luồng input**, **component destroy dọn đúng subscription**, **không phát request trùng**, **DOM phản ánh đúng VM** và **các command quan trọng không bị bỏ do sai owner**. Khi mỗi luồng có nguồn, owner, transformation, cancellation và test bằng chứng rõ ràng, kiến trúc Angular với **Signals, RxJS và NgRx** trở nên dễ bảo trì, dễ kiểm thử và an toàn hơn khi mở rộng tính năng.
