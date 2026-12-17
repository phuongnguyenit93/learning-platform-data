# Phát hiện subscription còn sống sau khi component bị hủy

Một màn hình Angular quản lý cho thuê thiết bị có thẻ trạng thái đang nghe sự kiện từ một service singleton. Khi người dùng rời route, component đã bị hủy và DOM không còn, nhưng callback `subscribe` vẫn chạy mỗi khi service phát sự kiện. Mỗi lần vào lại màn hình lại có thêm một subscriber; một sự kiện dần kích hoạt hai, ba, bốn callback, có thể kéo theo thao tác tính toán hoặc ghi log bị lặp. Không nhìn thấy component trên màn hình **không chứng minh subscription đã được hủy**.

Bài thuộc chương **Hiệu năng và chẩn đoán** trong module **ANGULAR_REACTIVE_PROGRAMMING**, có mục tiêu tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Trọng tâm ở đây là **phát hiện**, tái hiện và kiểm thử subscription còn sống *sau khi component bị hủy*, sau đó sửa nguyên nhân ở đúng owner. Các mã thiết bị, sự kiện và thời điểm dưới đây chỉ là dữ kiện thực hành giả định.

## 1. Mục tiêu học tập và đầu ra kiểm chứng

Hoàn thành bài, bạn có thể:

1. Phân biệt **component destroyed**, **subscription closed**, **Observable source còn sống** và **tài nguyên thực sự đã được giải phóng**.
2. Tạo một hot Observable có thể đếm số subscribers đang hoạt động, số teardown và số callback được xử lý, không dùng timer thật.
3. Viết test **chứng minh một leak** bằng `fixture.destroy()` và việc phát sự kiện *sau destroy*, rồi sửa test và implementation.
4. Sử dụng `takeUntilDestroyed()` và `DestroyRef` theo đúng injection context/owner.
5. Biết khi nào cần `AsyncPipe`, `toSignal`, `takeUntilDestroyed`, `Subscription.unsubscribe` hoặc một teardown callback.
6. Phân biệt `complete`/`error`/`unsubscribe` và tránh suy “finalize đã chạy” đồng nghĩa “bị destroy”.
7. Xác định rủi ro `takeUntil`/`takeUntilDestroyed` nằm trước higher-order operators như `switchMap` hoặc `mergeMap`.
8. Phát hiện subscriptions lồng nhau, nhiều subscriptions cho cùng một cold HTTP source, cache `shareReplay` không có `refCount`, và owner root/feature/component bị nhầm.
9. Kiểm thử hủy GET đang pending, interval, DOM events, WebSocket và subscriptions của UI với đúng công cụ.
10. Dùng Angular DevTools, Chrome Memory/Performance và instrumentation để khoanh vùng đối tượng không còn cần thiết nhưng vẫn được giữ lại.
11. Phân biệt signal/effect lifecycle với RxJS subscription lifecycle; không coi một root service tiếp tục hoạt động là leak mặc định.
12. Xây dựng regression suite để số callbacks và số active subscriptions không tăng sau nhiều lần mount/unmount.

**Tiêu chí đạt:** với một source hot không complete, khi component còn sống có đúng một consumer subscription; khi destroy, số active consumer subscriptions trở về 0, teardown xảy ra và event sau destroy không gọi callback của component đó. Đồng thời, source root vẫn được phép tồn tại vì nó là owner có chủ đích.

## 2. Bốn thực thể không được nhầm lẫn

```mermaid
flowchart TD
  ROOT[Root EventBus / long-lived source] --> HOT[Hot Observable]
  HOT --> SUB[Subscription của component]
  SUB --> CB[Callback tham chiếu component]
  CB --> STATE[State/UI hoặc side effect]
  DESTROY[Component destroy] -->|cần teardown| SUB
  SUB -->|unsubscribe| CLEAN[Release observer và tài nguyên liên quan]
  HOT -->|có thể tiếp tục sống| ROOT
```

| Đối tượng | Lifetime mong đợi | Điều cần chứng minh |
| --- | --- | --- |
| Component instance | Từ lúc create đến `fixture.destroy()`/Angular destroy | View và injector component được destroy |
| Consumer `Subscription` | Thường không dài hơn component nếu nó đọc dữ liệu chỉ phục vụ component | `closed===true` hoặc teardown callback chạy |
| Root `Subject`/NgRx Store/service | Có thể tồn tại suốt phiên/app | **Không** tự coi là leak |
| HTTP/timer/WebSocket underlying resource | Theo owner và nghiệp vụ | Có cleanup/cancel khi không còn consumer hoặc còn owner chính đáng |
| Observer callback | Chỉ gọi khi consumer còn hợp lệ | Không xử lý event sau destroy |
| Detached view | Có thể còn instance dù không được check | `detach()` không đồng nghĩa `destroy()` |

### 2.1. Leak là gì trong ngữ cảnh này?

Một dạng leak thường gặp là: Observable sống lâu hơn component, subscription còn đăng ký với source, closure của observer giữ reference đến component. Dù DOM đã biến mất, component có thể vẫn bị giữ trong bộ nhớ hoặc side effect còn chạy. Một subscription hoàn thành tự nhiên trước destroy không tạo leak chỉ vì từng tồn tại.

**Cẩn thận:** “Không còn render DOM” không phải phép đo leak. Sau khi view destroy, callback có thể tiếp tục tăng một field mà người dùng không thấy. Phải quan sát subscription/teardown/side effect trực tiếp.

### 2.2. Một root subscription vẫn tồn tại chưa chắc sai

Service root có thể sở hữu WebSocket kết nối để đồng bộ toàn bộ ứng dụng, global NgRx Effect hoặc bộ giám sát phiên. Khi một màn hình rời route, **consumer của màn hình** phải rút khỏi nguồn, nhưng **source root** có thể tiếp tục. Chỉ kết luận leak nếu lifetime thực tế không còn phục vụ owner hoặc có tài nguyên/observer dư thừa theo contract.

### 2.3. Completion không tương đương unsubscribe do destroy

Một RxJS subscription tự đóng nếu source `complete` hoặc `error`. Khi đó teardown xảy ra bình thường, dù component không gọi unsubscribe. Với `HttpClient.get` one-shot, subscription thường hoàn tất sau response. Nhưng nếu component bị hủy **trước** response và source vẫn pending, phải xác định có unsubscribe/cancel theo owner không. Với `interval`, `Subject` hoặc WebSocket không complete, thiếu cleanup rất dễ tái hiện hơn.

### 2.4. “Observer count” là công cụ chẩn đoán, không phải API kinh doanh

Đừng xây logic production dựa vào một property nội bộ `subject.observers` hoặc private fields của RxJS. Test nên dùng **Observable wrapper** kiểm đếm subscription/teardown. Nó cho phép biết chính xác số consumer thực sự còn đăng ký và không gắn chặt với cấu trúc nội bộ RxJS.

## 3. Mô hình sự kiện xuyên suốt và contract test

Giả sử mỗi sự kiện mô tả một thao tác chọn hoặc trả lại thiết bị trong một workspace.

```ts
export type EquipmentEvent = Readonly<{
  eventId: string;
  equipmentId: string;
  workspaceId: string;
  kind: 'selected' | 'released';
}>;

export const EVENT_A: EquipmentEvent = {
  eventId: 'EV-001',
  equipmentId: 'CAM-A',
  workspaceId: 'W1',
  kind: 'selected',
};

export const EVENT_B: EquipmentEvent = {
  eventId: 'EV-002',
  equipmentId: 'LENS-B',
  workspaceId: 'W1',
  kind: 'released',
};

export const EVENT_W2: EquipmentEvent = {
  eventId: 'EV-003',
  equipmentId: 'LIGHT-W2',
  workspaceId: 'W2',
  kind: 'selected',
};
```

### 3.1. Các điều kiện kiểm thử

- Nguồn sự kiện là **hot** và không tự complete trong lúc test; một event chỉ phát khi test gọi `emit`.
- Component chỉ xử lý sự kiện `workspaceId==='W1'` trong các ví dụ đơn giản.
- Khi component còn sống, một event phù hợp tăng số xử lý đúng 1.
- Khi component bị hủy, event phù hợp về sau **không làm tăng** số xử lý.
- Sau destroy, active subscriptions của component bằng 0; nếu component mới được mount, chỉ có một subscription mới.
- Các ca test là **độc lập**; không cộng counters từ test A sang test B.

### 3.2. Vì sao fake không nên tự complete ngay?

Nếu fake trả `of(EVENT_A)`, Observable phát và complete đồng bộ. Cả implementation đúng lẫn implementation quên cleanup có thể đều để `subscription.closed===true` trước khi component destroy, làm bài test **không phát hiện lỗi**. Muốn chứng minh owner cleanup, phải giữ nguồn active qua mốc destroy.

## 4. Controlled hot source có telemetry chính xác

### 4.1. Một Observable riêng bao quanh Subject

```ts
import {
  Observable,
  Subject,
  Subscription,
} from 'rxjs';

export class TrackedEventSource {
  private readonly bus = new Subject<EquipmentEvent>();

  active = 0;
  totalSubscriptions = 0;
  totalTeardowns = 0;
  delivered = 0;

  readonly events$ = new Observable<EquipmentEvent>(
    subscriber => {
      this.active++;
      this.totalSubscriptions++;

      const upstream: Subscription = this.bus.subscribe({
        next: event => {
          this.delivered++;
          subscriber.next(event);
        },
        error: error => subscriber.error(error),
        complete: () => subscriber.complete(),
      });

      return () => {
        upstream.unsubscribe();
        this.active--;
        this.totalTeardowns++;
      };
    },
  );

  emit(event: EquipmentEvent): void {
    this.bus.next(event);
  }

  completeForTest(): void {
    this.bus.complete();
  }
}
```

**Nguyên tắc đo:**

- `totalSubscriptions` tăng **mỗi lần subscribe** vào `events$`.
- `active` tăng khi subscribe và giảm **đúng một lần** khi teardown thực thi.
- `totalTeardowns` đếm teardown do complete, error **hoặc** unsubscribe; nó không tự phân loại nguyên nhân.
- `delivered` đếm mỗi lần wrapper chuyển event cho một subscriber. Nếu có 2 subscribers, một `emit` có thể tăng `delivered` thêm 2.
- `emit` không tạo subscription. Nó chỉ phát qua `Subject` đang tồn tại.
- Nếu fake này complete trước destroy, active=0 không chứng minh component đã chủ động cleanup; vì vậy test leak phải giữ source chưa complete.

### 4.2. Bảng timeline cơ sở

| Mốc | Hành động | Active subscriptions | Delivered | Teardowns |
| --- | --- | --- | --- | --- |
| T0 | Tạo source, chưa có component | 0 | 0 | 0 |
| T1 | Tạo một component subscribe | 1 | 0 | 0 |
| T2 | Emit EVENT_A | 1 | 1 | 0 |
| T3 | Destroy component **đúng cleanup** | 0 | 1 | 1 |
| T4 | Emit EVENT_B sau destroy | 0 | 1 | 1 |
| T5 | Mount component thứ hai | 1 | 1 | 1 |
| T6 | Emit EVENT_A | 1 | 2 | 1 |
| T7 | Destroy component thứ hai | 0 | 2 | 2 |

Nếu implementation thiếu cleanup, T3 sẽ còn active=1, T4 delivered tăng dù component đã destroy, T5 active=2, và T6 delivered tăng thêm 2. Dãy số giúp tái hiện lỗi mà không cần đo heap hoặc đợi GC.

### 4.3. Kiểm tra wrapper độc lập trước khi dùng TestBed

```ts
describe('TrackedEventSource', () => {
  it('đếm subscription và teardown đúng', () => {
    const source = new TrackedEventSource();
    const seen: EquipmentEvent[] = [];

    const sub = source.events$.subscribe(event =>
      seen.push(event),
    );

    expect(source.active).toBe(1);
    expect(source.totalSubscriptions).toBe(1);

    source.emit(EVENT_A);
    expect(seen).toEqual([EVENT_A]);
    expect(source.delivered).toBe(1);

    sub.unsubscribe();

    expect(sub.closed).toBeTrue();
    expect(source.active).toBe(0);
    expect(source.totalTeardowns).toBe(1);

    source.emit(EVENT_B);
    expect(seen).toEqual([EVENT_A]);
    expect(source.delivered).toBe(1);
  });

  it('unsubscribe lặp không giảm active hai lần', () => {
    const source = new TrackedEventSource();
    const sub = source.events$.subscribe();

    sub.unsubscribe();
    sub.unsubscribe();

    expect(source.active).toBe(0);
    expect(source.totalTeardowns).toBe(1);
  });
});
```

`Subscription.unsubscribe()` là idempotent đối với subscription đã đóng; wrapper teardown chỉ chạy một lần. Điều này tạo cơ sở tin cậy cho mọi test destroy ở các mục tiếp.

## 5. Phiên bản lỗi: component subscribe mà không cleanup

### 5.1. Token cấp source cho component

```ts
import { InjectionToken } from '@angular/core';
import type { Observable } from 'rxjs';

export const EQUIPMENT_EVENTS =
  new InjectionToken<Observable<EquipmentEvent>>(
    'EQUIPMENT_EVENTS',
  );
```

Dùng token giúp test thay source bằng `TrackedEventSource.events$` và production cung cấp một service adapter phù hợp. Không tạo `Subject` ngay trong component nếu cần mô phỏng một root service sống lâu hơn component.

### 5.2. Component cố tình bị lỗi

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Subscription } from 'rxjs';

@Component({
  selector: 'app-leaky-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="event-count">{{ handled }}</p>
  `,
})
export class LeakyCardComponent {
  private readonly events$ = inject(EQUIPMENT_EVENTS);

  handled = 0;
  lastEventId: string | null = null;

  private readonly dangling: Subscription =
    this.events$.subscribe(event => {
      if (event.workspaceId !== 'W1') return;

      // Closure đang giữ reference đến "this".
      this.handled++;
      this.lastEventId = event.eventId;
    });

  // Chỉ dùng để dọn SAU khi test đã chứng minh leak,
  // không phải giải pháp production.
  releaseForTest(): void {
    this.dangling.unsubscribe();
  }
}
```

Component không implement cleanup hook. Angular hủy view/component injector, nhưng **không tự unsubscribe mọi lần `subscribe()` thủ công** của developer. Không thể dùng OnPush, signals, `fixture.destroy()` hoặc biến mất khỏi DOM làm bằng chứng RxJS subscription đã đóng.

### 5.3. Vì sao leak dễ bị bỏ qua?

- DOM đã mất, người dùng không thấy `handled` tiếp tục tăng.
- Một số source finite (HTTP trả nhanh) tự complete, che lỗi trong QA.
- Một test chỉ mở màn hình một lần sẽ không thấy số consumer tăng.
- Nếu event source filter không phát sau destroy, test “không còn callback” có thể pass dù subscription vẫn đang sống.
- Browser devtools cho thấy memory tăng không phải lúc nào cũng dễ liên kết với subscriber cụ thể; instrumentation theo source/owner thường chỉ ra vấn đề nhanh hơn.

## 6. Phiên bản đúng: `takeUntilDestroyed` gắn subscription với owner

### 6.1. Component an toàn

```ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-safe-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="safe-count">{{ handled }}</p>
  `,
})
export class SafeCardComponent {
  private readonly events$ = inject(EQUIPMENT_EVENTS);
  private readonly destroyRef = inject(DestroyRef);

  handled = 0;
  lastEventId: string | null = null;

  constructor() {
    this.events$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(event => {
      if (event.workspaceId !== 'W1') return;

      this.handled++;
      this.lastEventId = event.eventId;
    });
  }
}
```

**Điểm quan trọng:**

1. `DestroyRef` được lấy từ injector **của component**, nên owner phù hợp với lifetime component.
2. `takeUntilDestroyed(this.destroyRef)` làm subscription complete/unsubscribe khi component bị destroy.
3. `constructor` chạy trong injection context; truyền `DestroyRef` tường minh giúp code dễ di chuyển sang helper mà không cần đoán injection context.
4. `Subject`/root service vẫn sống sau khi một consumer unsubscribe. Đó là đúng.
5. Thay đổi field `handled` trong manual subscription có thể cần Signal/`ChangeDetectorRef.markForCheck` để DOM cập nhật khi view còn sống, nhất là OnPush/zoneless. **Teardown correctness và change-detection correctness là hai phép kiểm tra khác nhau.**

### 6.2. Không cần `ngOnDestroy` chỉ để làm một việc `takeUntilDestroyed` đã bảo đảm

Nếu mọi subscription có owner/teardown rõ qua `takeUntilDestroyed`, không nhất thiết phải thêm một `Subject<void>` destroy$ và gọi `next()/complete()` thủ công. Với nguồn subscribe đặc biệt hoặc tài nguyên không phải Observable, `DestroyRef.onDestroy`/`ngOnDestroy` vẫn hữu ích.

### 6.3. Sơ đồ quyền sở hữu

```mermaid
flowchart LR
    ROOT[Long-lived EventBus] --> STREAM[events$]
    STREAM --> SUB[Component RxJS subscription]
    CR[Component DestroyRef] --> TU[takeUntilDestroyed]
    TU --> SUB
    DEST[Component destroyed] --> CR
    SUB -->|unsubscribe| RELEASE[Observer removed]
    ROOT -->|continues| OTHER[Other consumers]
```

`takeUntilDestroyed` không “destroy” source root, chỉ kết thúc consumer subscription nằm trong pipeline của component. Khi bạn muốn nguồn root tắt hoàn toàn, đó là lifecycle policy riêng của service/session owner.

## 7. TestBed: tái hiện leak và chứng minh sửa đúng

### 7.1. Fixture cho component bị lỗi

```ts
import { TestBed } from '@angular/core/testing';

describe('LeakyCardComponent: regression demonstration', () => {
  let source: TrackedEventSource;

  beforeEach(() => {
    source = new TrackedEventSource();

    TestBed.configureTestingModule({
      imports: [LeakyCardComponent],
      providers: [
        {
          provide: EQUIPMENT_EVENTS,
          useValue: source.events$,
        },
      ],
    });
  });

  // Các tests 7.2–7.4 dùng setup này.
});
```

Mỗi test tạo `TrackedEventSource` mới. Không inject một service có source state tích lũy từ test khác. Test này intentionally dùng implementation lỗi, nên phải **gọi `releaseForTest()`** ở cuối để không làm nhiễm các tests tiếp theo.

### 7.2. Test phát hiện một subscription sống sau destroy

```ts
it('phát hiện callback vẫn chạy sau component destroy', () => {
  const fixture = TestBed.createComponent(LeakyCardComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;

  expect(source.active).toBe(1);
  expect(source.totalSubscriptions).toBe(1);

  source.emit(EVENT_A);
  expect(component.handled).toBe(1);
  expect(component.lastEventId).toBe('EV-001');

  fixture.destroy();

  // Test cố ý mô tả BUG, không phải kỳ vọng production.
  expect(source.active).toBe(1);
  expect(source.totalTeardowns).toBe(0);

  source.emit(EVENT_B);

  // DOM đã destroy nhưng callback vẫn xử lý event!
  expect(component.handled).toBe(2);
  expect(source.delivered).toBe(2);

  // Dọn leak cố ý của chính test này.
  component.releaseForTest();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(1);
});
```

**Bằng chứng mạnh gồm hai phần:** `active===1` ngay sau destroy và callback xử lý EVENT_B dù view không còn. Nếu chỉ assert `handled===2` mà không đo active, bạn chưa xác định callback đến từ subscription nào; nếu chỉ thấy active=1, cần xác định đó thực sự thuộc component hay một owner hợp lệ khác.

### 7.3. Test tái hiện accumulation qua ba lần mở/đóng

```ts
it('mỗi lần mount/unmount lỗi tạo thêm consumer', () => {
  const destroyedComponents: LeakyCardComponent[] = [];

  for (let i = 0; i < 3; i++) {
    const fixture = TestBed.createComponent(LeakyCardComponent);
    fixture.detectChanges();

    const component = fixture.componentInstance;
    destroyedComponents.push(component);
    fixture.destroy();

    expect(source.active).toBe(i + 1);
  }

  expect(source.totalSubscriptions).toBe(3);
  expect(source.totalTeardowns).toBe(0);

  source.emit(EVENT_A);

  expect(source.delivered).toBe(3);

  for (const component of destroyedComponents) {
    expect(component.handled).toBe(1);
    component.releaseForTest();
  }

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(3);
});
```

Đây là cách tái hiện hiện tượng “vào route 3 lần thì cùng một event chạy 3 callbacks” mà không cần click UI hay chụp heap. Nếu một app có root source với consumer khác, không kỳ vọng số active của **toàn bộ root** về 0; hãy đo đúng **component consumer subscriptions**.

### 7.4. Test hoàn tất nguồn có thể che leak

```ts
it('source complete trước destroy làm test leak yếu đi', () => {
  const fixture = TestBed.createComponent(LeakyCardComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;
  expect(source.active).toBe(1);

  source.completeForTest();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(1);

  fixture.destroy();

  // Component không có teardown method tự động,
  // nhưng source đã complete nên consumer đóng rồi.
  expect(source.active).toBe(0);
  component.releaseForTest();
});
```

Một test chỉ nhìn `active===0` sau destroy sẽ **pass** với implementation rò rỉ nếu fake `complete()` trước destroy. Với nguồn long-lived, hãy để source chưa complete qua mốc destroy.

## 8. TestBed: `takeUntilDestroyed` làm active trở về 0

### 8.1. Fixture component an toàn

```ts
describe('SafeCardComponent: teardown contract', () => {
  let source: TrackedEventSource;

  beforeEach(() => {
    source = new TrackedEventSource();

    TestBed.configureTestingModule({
      imports: [SafeCardComponent],
      providers: [
        {
          provide: EQUIPMENT_EVENTS,
          useValue: source.events$,
        },
      ],
    });
  });

  // Các test 8.2–8.5 dùng setup này.
});
```

### 8.2. Test chính: không còn subscriber sau destroy

```ts
it('destroy component hủy RxJS subscription của nó', () => {
  const fixture = TestBed.createComponent(SafeCardComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;

  expect(source.active).toBe(1);
  expect(source.totalSubscriptions).toBe(1);

  source.emit(EVENT_A);

  expect(component.handled).toBe(1);
  expect(component.lastEventId).toBe('EV-001');

  fixture.destroy();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(1);

  const countAfterDestroy = component.handled;
  const deliveredAfterDestroy = source.delivered;

  source.emit(EVENT_B);

  expect(component.handled).toBe(countAfterDestroy);
  expect(source.delivered).toBe(deliveredAfterDestroy);
});
```

`fixture.destroy()` gọi lifecycle cleanup của Angular cho component, `takeUntilDestroyed` phát tín hiệu hoàn tất cho consumer, dẫn đến unsubscribe của upstream `TrackedEventSource.events$`. Không cần source root complete.

### 8.3. Sự kiện W2 không được tính vào W1

```ts
it('event khác workspace không làm tăng handled', () => {
  const fixture = TestBed.createComponent(SafeCardComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;

  source.emit(EVENT_W2);

  expect(source.delivered).toBe(1);
  expect(component.handled).toBe(0);

  fixture.destroy();
  expect(source.active).toBe(0);
});
```

Test này cũng minh họa vì sao chỉ quan sát `handled` không đủ để phát hiện leak: một subscription vẫn có thể active và **nhận** event nhưng callback lọc bỏ, khiến counter nghiệp vụ không đổi. Kiểm tra cả `active`/`delivered`/teardown.

### 8.4. Mount lại vẫn chỉ có một consumer

```ts
it('ba vòng mount/unmount không tích lũy subscriber', () => {
  const seen: SafeCardComponent[] = [];

  for (let i = 0; i < 3; i++) {
    const fixture = TestBed.createComponent(SafeCardComponent);
    fixture.detectChanges();

    expect(source.active).toBe(1);
    source.emit(EVENT_A);

    const component = fixture.componentInstance;
    seen.push(component);
    expect(component.handled).toBe(1);

    fixture.destroy();
    expect(source.active).toBe(0);
  }

  expect(source.totalSubscriptions).toBe(3);
  expect(source.totalTeardowns).toBe(3);
  expect(source.delivered).toBe(3);

  source.emit(EVENT_B);

  for (const component of seen) {
    expect(component.handled).toBe(1);
  }

  expect(source.delivered).toBe(3);
});
```

Thử nghiệm này đủ mạnh để phát hiện regression “mỗi lần route vào tạo một subscription nhưng destroy không dọn”. Đừng hardcode `totalSubscriptions===3` cho toàn app root nơi các consumers hợp lệ khác cũng subscribe; số liệu ở đây được cô lập bằng fake riêng.

### 8.5. Hai components sống song song: chỉ hủy đúng owner

```ts
it('destroy A không hủy subscription của component B', () => {
  const a = TestBed.createComponent(SafeCardComponent);
  const b = TestBed.createComponent(SafeCardComponent);

  a.detectChanges();
  b.detectChanges();

  expect(source.active).toBe(2);

  source.emit(EVENT_A);

  expect(a.componentInstance.handled).toBe(1);
  expect(b.componentInstance.handled).toBe(1);

  a.destroy();

  expect(source.active).toBe(1);

  source.emit(EVENT_B);

  expect(a.componentInstance.handled).toBe(1);
  expect(b.componentInstance.handled).toBe(2);

  b.destroy();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(2);
});
```

Đây là đặc điểm quan trọng của lifetime theo component: cleanup consumer A không được vô tình complete root `Subject` làm B mất sự kiện.

## 9. `DestroyRef` và injection context: đúng owner, đúng thời điểm

### 9.1. `takeUntilDestroyed()` không truyền tham số

Trong constructor, field initializer hoặc function đang có Angular injection context, `takeUntilDestroyed()` có thể tự inject `DestroyRef`:

```ts
constructor() {
  this.events$.pipe(
    takeUntilDestroyed(),
  ).subscribe(event => {
    this.handle(event);
  });
}
```

Ở đây `handle` đại diện một method có sẵn của component thực; đoạn trên là **sketch**, không phải một class hoàn chỉnh. Khi code chạy trong callback bất đồng bộ, method event handler hoặc utility ngoài injection context, không mặc định gọi `takeUntilDestroyed()` không tham số.

### 9.2. Truyền `DestroyRef` tường minh cho helper

```ts
import {
  DestroyRef,
} from '@angular/core';
import {
  Observable,
  Subscription,
} from 'rxjs';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

export function observeEquipment(
  source$: Observable<EquipmentEvent>,
  owner: DestroyRef,
  onEvent: (event: EquipmentEvent) => void,
): Subscription {
  return source$.pipe(
    takeUntilDestroyed(owner),
  ).subscribe(onEvent);
}
```

Khi gọi helper từ component, truyền `this.destroyRef` thuộc component. Đừng truyền một `DestroyRef` root chỉ vì helper nằm trong root service: nếu owner là root injector, subscription có thể tiếp tục sau khi component đã bị hủy.

### 9.3. Lấy `DestroyRef` không sai nhưng gắn nhầm owner là lỗi

```ts
@Injectable({ providedIn: 'root' })
export class RootListener {
  private readonly destroyRef = inject(DestroyRef);

  watch(source$: Observable<EquipmentEvent>): void {
    source$.pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(/* ... */);
  }
}
```

Subscription trên thuộc **root service**, không phải component gọi `watch()`. Nếu `watch()` được gọi mỗi lần component mount, mỗi call có thể thêm một subscription sống đến khi root destroy. Cần đổi API để component truyền `DestroyRef` của mình, hoặc thiết kế root service thành **một subscription root duy nhất** có owner rõ và chia sẻ trạng thái cho các components.

### 9.4. `DestroyRef.onDestroy` cho tài nguyên không phải Observable

```ts
import {
  DestroyRef,
  inject,
} from '@angular/core';

export function attachRawListener(
  target: EventTarget,
  owner: DestroyRef,
  handle: EventListener,
): void {
  target.addEventListener('message', handle);

  owner.onDestroy(() => {
    target.removeEventListener('message', handle);
  });
}
```

Ví dụ dùng `EventTarget` như nguồn native DOM/event adapter. Khi làm việc với browser API bên ngoài test, tránh truy cập global/window ở SSR nếu không được bảo vệ. `DestroyRef.onDestroy` cũng phù hợp cho timers, WebSocket, resize observers hoặc third-party SDK có API `dispose`.

## 10. `Subscription.add` và `ngOnDestroy`: lựa chọn thủ công hợp lệ

`takeUntilDestroyed` thường gọn nhất, nhưng có mã cũ hoặc API yêu cầu quản lý subscriptions bằng tay. Điều quan trọng vẫn là **ownership và teardown test**.

### 10.1. Gom subscriptions vào một composite

```ts
import {
  Component,
  OnDestroy,
  inject,
} from '@angular/core';
import { Subscription } from 'rxjs';

@Component({
  selector: 'app-legacy-managed-card',
  standalone: true,
  template: '<p>Legacy managed</p>',
})
export class LegacyManagedCard implements OnDestroy {
  private readonly source$ = inject(EQUIPMENT_EVENTS);
  private readonly subscriptions = new Subscription();

  handled = 0;

  constructor() {
    this.subscriptions.add(
      this.source$.subscribe(event => {
        if (event.workspaceId === 'W1') this.handled++;
      }),
    );
  }

  ngOnDestroy(): void {
    this.subscriptions.unsubscribe();
  }
}
```

`Subscription.add` giúp gom subscriptions và teardown callbacks. Một lần `unsubscribe()` trên composite sẽ đóng tất cả child subscriptions còn sống. Nếu có code tạo subscription sau thời điểm destroy, thêm nó vào một composite đã đóng sẽ dẫn đến unsubscribe ngay; tuy vậy việc chạy logic sau destroy vẫn phải được ngăn ở boundary nghiệp vụ.

### 10.2. Test composite cleanup

```ts
it('ngOnDestroy đóng composite subscription', () => {
  const source = new TrackedEventSource();

  TestBed.configureTestingModule({
    imports: [LegacyManagedCard],
    providers: [
      {
        provide: EQUIPMENT_EVENTS,
        useValue: source.events$,
      },
    ],
  });

  const fixture = TestBed.createComponent(LegacyManagedCard);
  fixture.detectChanges();

  expect(source.active).toBe(1);

  fixture.destroy();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(1);
});
```

### 10.3. Vì sao không cần cả `destroy$` Subject lẫn `Subscription` nếu không có lý do?

Hai cơ chế cleanup song song có thể làm code khó review hơn dù unsubscribe idempotent. Chọn một strategy phù hợp trong cùng owner và có test hồi quy. Các nguồn nằm ở service root hoặc shared cache có lifecycle khác thì không nên cưỡng ép gắn vào component chỉ vì code dễ viết.

## 11. `AsyncPipe`: test cleanup được mà không gọi subscribe thủ công

### 11.1. Component template-owned subscription

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AsyncPipe } from '@angular/common';

@Component({
  selector: 'app-async-event-card',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="latest-id">
      {{ (events$ | async)?.eventId ?? 'chưa có' }}
    </p>
  `,
})
export class AsyncEventCard {
  readonly events$ = inject(EQUIPMENT_EVENTS);
}
```

`AsyncPipe` subscribe cho view, đánh dấu view khi có emission mới và tự unsubscribe khi view bị destroy hoặc expression nguồn thay đổi. Nó không tự complete root Subject.

### 11.2. Test teardown của AsyncPipe

```ts
it('AsyncPipe dọn subscription khi destroy view', () => {
  const source = new TrackedEventSource();

  TestBed.configureTestingModule({
    imports: [AsyncEventCard],
    providers: [
      {
        provide: EQUIPMENT_EVENTS,
        useValue: source.events$,
      },
    ],
  });

  const fixture = TestBed.createComponent(AsyncEventCard);
  fixture.detectChanges();

  expect(source.active).toBe(1);

  source.emit(EVENT_A);
  fixture.detectChanges();

  expect(
    (fixture.nativeElement as HTMLElement)
      .querySelector('.latest-id')?.textContent?.trim(),
  ).toBe('EV-001');

  fixture.destroy();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(1);

  source.emit(EVENT_B);
  expect(source.delivered).toBe(1);
});
```

Test này cố ý gọi `fixture.detectChanges()` sau emission để kiểm tra **DOM render**. Việc dùng explicit check ở đây không ảnh hưởng assertion về teardown. Nếu muốn chứng minh scheduling tự động khi `AsyncPipe` nhận emission, thay bước manual check bằng `await fixture.whenStable()` trong suite phù hợp.

### 11.3. AsyncPipe cleanup chỉ là consumer cleanup

Nếu source là `shareReplay({bufferSize:1,refCount:false})` trên một HTTP polling root stream, `AsyncPipe` unsubscribe khi component destroy nhưng source shared có thể vẫn subscribe upstream. Đây là hai lifetimes khác nhau: view consumer và shared resource. Phần sharing sẽ phân tích ở mục 18.

## 12. `toSignal` và signal-derived UI: teardown theo injector

### 12.1. Khi component chuyển Observable thành Signal

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import {
  toSignal,
} from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-signal-event-card',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p class="signal-id">
      {{ latest()?.eventId ?? 'chưa có' }}
    </p>
  `,
})
export class SignalEventCard {
  private readonly events$ = inject(EQUIPMENT_EVENTS);

  readonly latest = toSignal(this.events$, {
    initialValue: null as EquipmentEvent | null,
  });
}
```

`toSignal` subscribe nguồn Observable khi tạo trong Angular injection context và, **theo mặc định**, cleanup subscription khi injector/owner tương ứng bị destroy. `initialValue` chỉ phục vụ việc template có giá trị ban đầu; nó không thay tính hot/finite của source.

### 12.2. Test owner teardown

```ts
it('toSignal dọn source subscription khi component destroy',
  () => {
    const source = new TrackedEventSource();

    TestBed.configureTestingModule({
      imports: [SignalEventCard],
      providers: [
        {
          provide: EQUIPMENT_EVENTS,
          useValue: source.events$,
        },
      ],
    });

    const fixture = TestBed.createComponent(SignalEventCard);
    fixture.detectChanges();

    expect(source.active).toBe(1);

    source.emit(EVENT_A);
    expect(fixture.componentInstance.latest()?.eventId)
      .toBe('EV-001');

    fixture.destroy();

    expect(source.active).toBe(0);
    expect(source.totalTeardowns).toBe(1);
  },
);
```

### 12.3. Hai lỗi hay gặp khi dùng `toSignal`

1. **Tạo `toSignal` lặp trong getter/template/helper:** mỗi lần gọi có thể subscribe thêm một lần, nhất là với cold HTTP Observable. Hãy tạo Signal **một lần** ở constructor/field initializer của đúng owner.
2. **Dùng `manualCleanup:true` nhưng nguồn long-lived không complete:** tùy lựa chọn API này, cleanup tự động không còn gắn vào destroy; nếu giữ nguồn vô hạn, bạn có thể tạo subscription sống ngoài lifetime mong muốn. Chỉ dùng manual cleanup khi đã biết rõ source tự hoàn tất và kiểm chứng resource ownership.

### 12.4. Signal `computed` không phải Observable subscription

Một `computed(() => latest()?.eventId)` chỉ đăng ký dependencies trong hệ thống reactivity của Angular; nó không tạo thêm RxJS subscription nếu `latest` đã là Signal. Đừng dùng số lần computed recomputation để suy có bao nhiêu RxJS subscribers. Đo đúng `TrackedEventSource.active` tại boundary `toSignal`.

## 13. Bẫy quan trọng: đặt operator hủy trước `switchMap`

Một pipeline có `takeUntilDestroyed` chưa chắc đã dọn được **mọi inner subscription**. Vị trí của operator hủy so với higher-order mapping là một phần của hợp đồng teardown.

### 13.1. Sai: chỉ đóng outer, inner còn sống

```ts
// Anti-pattern khi inner$ không tự complete:
outer$.pipe(
  takeUntilDestroyed(destroyRef),
  switchMap(() => inner$),
).subscribe(handleInner);
```

Khi component destroy, `takeUntilDestroyed` hoàn tất **outer**. `switchMap` nhận completion từ outer nhưng có thể **chờ active inner hoàn tất**; nếu inner là hot stream không complete, callback vẫn có thể chạy sau destroy.

### 13.2. Đúng: hủy sau higher-order operator

```ts
outer$.pipe(
  switchMap(() => inner$),
  takeUntilDestroyed(destroyRef),
).subscribe(handleInner);
```

Khi owner destroy, subscription ở đầu ra `switchMap` bị unsubscribe, truyền cleanup tới **cả outer và inner active**. Với các higher-order operators khác như `mergeMap`, `concatMap`, `exhaustMap`, phải xác minh teardown tương tự.

```mermaid
flowchart TD
  A[outer$] --> B{switchMap}
  I[inner$ pending] --> B
  B --> T[takeUntilDestroyed]
  T --> C[component consumer]
  D[DestroyRef destroyed] --> T
  T -->|unsubscribe upstream| B
```

### 13.3. Khi nào test không phát hiện được lỗi?

Nếu inner là `of(value)` hoặc HTTP đã complete trước destroy, outer complete có thể làm toàn pipeline hoàn tất tự nhiên. Muốn bắt operator ordering bug, dùng **inner không tự complete**, ví dụ controlled Subject hoặc `NEVER` và đo active inner ngay sau destroy.

## 14. TestBed: mô phỏng inner leak và chứng minh thứ tự đúng

### 14.1. Token inner và hai components so sánh

```ts
import {
  Component,
  DestroyRef,
  InjectionToken,
  inject,
} from '@angular/core';
import { Observable, switchMap } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

export const INNER_EQUIPMENT_EVENTS =
  new InjectionToken<Observable<EquipmentEvent>>(
    'INNER_EQUIPMENT_EVENTS',
  );

@Component({
  selector: 'app-broken-inner',
  standalone: true,
  template: '<p>Broken inner</p>',
})
export class BrokenInnerCard {
  private readonly outer$ = inject(EQUIPMENT_EVENTS);
  private readonly inner$ = inject(INNER_EQUIPMENT_EVENTS);
  private readonly destroyRef = inject(DestroyRef);

  handled = 0;

  private readonly subscription = this.outer$.pipe(
    takeUntilDestroyed(this.destroyRef), // Sai vị trí.
    switchMap(() => this.inner$),
  ).subscribe(() => this.handled++);

  releaseForTest(): void {
    this.subscription.unsubscribe();
  }
}

@Component({
  selector: 'app-safe-inner',
  standalone: true,
  template: '<p>Safe inner</p>',
})
export class SafeInnerCard {
  private readonly outer$ = inject(EQUIPMENT_EVENTS);
  private readonly inner$ = inject(INNER_EQUIPMENT_EVENTS);
  private readonly destroyRef = inject(DestroyRef);

  handled = 0;

  private readonly subscription = this.outer$.pipe(
    switchMap(() => this.inner$),
    takeUntilDestroyed(this.destroyRef), // Đúng vị trí.
  ).subscribe(() => this.handled++);
}
```

### 14.2. Fixture có hai nguồn độc lập

```ts
describe('higher-order subscriptions', () => {
  let outer: TrackedEventSource;
  let inner: TrackedEventSource;

  beforeEach(() => {
    outer = new TrackedEventSource();
    inner = new TrackedEventSource();

    TestBed.configureTestingModule({
      imports: [BrokenInnerCard, SafeInnerCard],
      providers: [
        {
          provide: EQUIPMENT_EVENTS,
          useValue: outer.events$,
        },
        {
          provide: INNER_EQUIPMENT_EVENTS,
          useValue: inner.events$,
        },
      ],
    });
  });

  // Mục 14.3–14.4 dùng setup này.
});
```

### 14.3. Sai: outer active=0 nhưng inner active=1 sau destroy

```ts
it('operator hủy trước switchMap làm inner sống sót', () => {
  const fixture = TestBed.createComponent(BrokenInnerCard);
  fixture.detectChanges();
  const component = fixture.componentInstance;

  expect(outer.active).toBe(1);
  expect(inner.active).toBe(0);

  outer.emit(EVENT_A);  // Bắt đầu inner subscription.
  expect(inner.active).toBe(1);

  inner.emit(EVENT_A);
  expect(component.handled).toBe(1);

  fixture.destroy();

  expect(outer.active).toBe(0);

  // Bug thực tế: inner không hủy cùng component.
  expect(inner.active).toBe(1);

  inner.emit(EVENT_B);
  expect(component.handled).toBe(2);

  // Dọn leak do test cố ý tạo.
  component.releaseForTest();
  expect(inner.active).toBe(0);
});
```

### 14.4. Đúng: hủy cả hai sources

```ts
it('operator hủy sau switchMap đóng outer và inner', () => {
  const fixture = TestBed.createComponent(SafeInnerCard);
  fixture.detectChanges();

  outer.emit(EVENT_A);
  inner.emit(EVENT_A);

  expect(fixture.componentInstance.handled).toBe(1);
  expect(outer.active).toBe(1);
  expect(inner.active).toBe(1);

  fixture.destroy();

  expect(outer.active).toBe(0);
  expect(inner.active).toBe(0);

  const count = fixture.componentInstance.handled;
  inner.emit(EVENT_B);
  expect(fixture.componentInstance.handled).toBe(count);
});
```

**Điểm chẩn đoán:** chỉ đo outer sẽ cho `active=0` ở cả implementation đúng lẫn sai. Muốn phát hiện leak phải quan sát inner subscription hoặc callback side effect sau destroy.

### 14.5. So sánh các higher-order operators

| Operator | Khi outer complete nhưng inner còn sống | Vì sao cần test teardown |
| --- | --- | --- |
| `switchMap` | Có thể chờ current inner | Inner vô hạn giữ callback |
| `mergeMap` | Có thể chờ nhiều inner | Các request/stream song song không được dọn |
| `concatMap` | Có thể đợi inner/queue hoàn tất | Hàng đợi tiếp tục sau component destroy |
| `exhaustMap` | Có thể đợi active inner hoàn tất | Double-submit guard không thay lifecycle cleanup |

Đặt một operator hủy phù hợp **sau flattening** hoặc bảo đảm các inner có teardown riêng. Không lấy việc từng có `takeUntilDestroyed` trong file làm bằng chứng mọi inner đã dừng.

## 15. Nested subscribe và owner của các subscription được tạo thêm

### 15.1. Anti-pattern

```ts
outer$.subscribe(event => {
  inner$.subscribe(detail => {
    updateUi(event, detail);
  });
});
```

Mỗi emission outer tạo thêm inner subscriber. Unsubscribe outer **không tự unsubscribe các inner** vì chúng được tạo độc lập. Nếu route mount/unmount nhiều lần, số subscriptions có thể tăng theo cả số mounts lẫn số events.

### 15.2. Refactor theo policy latest-only

```ts
outer$.pipe(
  switchMap(event =>
    inner$.pipe(map(detail => ({ event, detail }))),
  ),
  takeUntilDestroyed(destroyRef),
).subscribe(({ event, detail }) => {
  updateUi(event, detail);
});
```

Đây là **sketch** cần các biến `outer$`, `inner$`, `destroyRef`, `updateUi` và import `map/switchMap` của feature. Nếu phải xử lý tất cả inner song song, dùng `mergeMap` với giới hạn concurrency, nhưng vẫn có teardown chung ở owner.

### 15.3. Nếu API bắt buộc subscribe thủ công

Dùng `Subscription.add(innerSubscription)` vào một composite do component sở hữu, rồi `unsubscribe` composite khi destroy. Hoặc trả một cleanup callback cho `DestroyRef.onDestroy`. Quan trọng là đo **mọi inner** sau destroy, không chỉ subscription đầu tiên.

## 16. `finalize` chạy do complete, error **và** unsubscribe

### 16.1. Không suy nguyên nhân từ finalize

```ts
import { Subject, finalize, tap } from 'rxjs';

it('unsubscribe có finalize nhưng không complete', () => {
  const source = new Subject<number>();
  const events: string[] = [];

  const sub = source.pipe(
    tap({
      complete: () => events.push('complete'),
      error: () => events.push('error'),
    }),
    finalize(() => events.push('finalize')),
  ).subscribe();

  source.next(1);
  sub.unsubscribe();

  expect(events).toEqual(['finalize']);
});

it('complete cũng có finalize', () => {
  const source = new Subject<number>();
  const events: string[] = [];

  source.pipe(
    tap({ complete: () => events.push('complete') }),
    finalize(() => events.push('finalize')),
  ).subscribe();

  source.complete();

  expect(events).toEqual(['complete', 'finalize']);
});

it('error cũng có finalize', () => {
  const source = new Subject<number>();
  const events: string[] = [];

  source.pipe(
    tap({ error: () => events.push('error') }),
    finalize(() => events.push('finalize')),
  ).subscribe({
    error: () => events.push('handled-error'),
  });

  source.error(new Error('test error'));

  expect(events).toEqual([
    'error',
    'handled-error',
    'finalize',
  ]);
});
```

`finalize` phản ánh pipeline kết thúc. Nó **không** cho biết đó là complete bình thường, lỗi hay component destroy. Muốn test cleanup theo destroy, giữ một hot source chưa complete qua mốc destroy; so sánh counters trước/sau và có thể ghi nhãn lifecycle của owner.

### 16.2. Không dùng finalize A để xóa loading B

Với HTTP latest-only, `switchMap` unsubscribe GET A khi B tới; `finalize(A)` chạy ngay. Nếu A callback đặt `loading=false` trên state chung mà không kiểm tra request key, nó có thể tắt spinner B. Dùng union state/requestId guard và tách **resource teardown** khỏi **state transition**.

## 17. HTTP pending sau destroy: dùng HttpTestingController

### 17.1. Component HTTP probe

```ts
import {
  Component,
  DestroyRef,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

type DeviceResponse = Readonly<{ id: string }>;

@Component({
  selector: 'app-http-probe',
  standalone: true,
  template: `
    <p class="http-status">{{ status() }}</p>
  `,
})
export class HttpProbeComponent {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  readonly status = signal('idle');

  load(): void {
    this.status.set('loading');

    this.http.get<DeviceResponse>(
      '/api/device/CAM-A',
    ).pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe({
      next: value => this.status.set('ready:' + value.id),
      error: () => this.status.set('error'),
    });
  }
}
```

### 17.2. Request đang pending bị cancel khi fixture destroy

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('HttpProbeComponent cleanup', () => {
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      imports: [HttpProbeComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('hủy GET pending khi destroy', () => {
    const fixture = TestBed.createComponent(HttpProbeComponent);
    fixture.detectChanges();

    const component = fixture.componentInstance;
    component.load();

    const req = http.expectOne('/api/device/CAM-A');

    expect(req.request.method).toBe('GET');
    expect(req.cancelled).toBeFalse();
    expect(component.status()).toBe('loading');

    fixture.destroy();

    expect(req.cancelled).toBeTrue();
    // Component đã destroy: không cần callback cập nhật UI.
    expect(component.status()).toBe('loading');

    // Không gọi req.flush(...) sau cancelled.
  });

  it('GET complete trước destroy không phải leak', () => {
    const fixture = TestBed.createComponent(HttpProbeComponent);
    fixture.detectChanges();

    fixture.componentInstance.load();

    const req = http.expectOne('/api/device/CAM-A');
    req.flush({ id: 'CAM-A' });

    expect(fixture.componentInstance.status())
      .toBe('ready:CAM-A');

    fixture.destroy();
    expect(req.cancelled).toBeFalse();
  });
});
```

`provideHttpClient()` đứng trước `provideHttpClientTesting()` để dùng testing backend. `HttpTestingController.expectOne` xác nhận request thật và lấy nó khỏi danh sách outstanding của controller. Test không gọi network thật.

### 17.3. Ba hợp đồng cần tách

1. **Component destroy:** unsubscribe mọi HTTP request pending thuộc component.
2. **Request A bị thay bằng B:** cần `switchMap`/command owner hoặc cơ chế cancel latest-only riêng; `takeUntilDestroyed` không tự hủy A khi component còn sống.
3. **Server đã commit hay chưa:** unsubscribe GET/POST ở client không chứng minh backend rollback. Với POST mutation cần idempotency/reconciliation riêng.

Nếu `load()` gọi hai lần trước destroy, ví dụ tạo hai GET subscriptions. Cả hai sẽ được hủy khi component destroy nhưng vẫn là hai requests đang chạy song song trước đó. Đừng nhầm cleanup đúng với chống duplicate HTTP.

## 18. `shareReplay`, `refCount` và shared upstream vẫn sống

### 18.1. `refCount:true`

```ts
import { shareReplay } from 'rxjs';

it('refCount=true unsubscribe upstream khi consumer cuối rời',
  () => {
    const source = new TrackedEventSource();

    const shared$ = source.events$.pipe(
      shareReplay({
        bufferSize: 1,
        refCount: true,
      }),
    );

    const a = shared$.subscribe();
    const b = shared$.subscribe();

    // Hai downstream, một upstream.
    expect(source.active).toBe(1);

    a.unsubscribe();
    expect(source.active).toBe(1);

    b.unsubscribe();
    expect(source.active).toBe(0);
    expect(source.totalTeardowns).toBe(1);
  },
);
```

### 18.2. `refCount:false`

```ts
it('refCount=false có thể giữ shared upstream', () => {
  const source = new TrackedEventSource();

  const shared$ = source.events$.pipe(
    shareReplay({
      bufferSize: 1,
      refCount: false,
    }),
  );

  const onlyConsumer = shared$.subscribe();
  expect(source.active).toBe(1);

  onlyConsumer.unsubscribe();
  expect(onlyConsumer.closed).toBeTrue();

  // Shared upstream vẫn active vì policy không refCount.
  expect(source.active).toBe(1);

  // Dọn chủ động source long-lived sau phép đo.
  source.completeForTest();
  expect(source.active).toBe(0);
});
```

### 18.3. Khi nào đây là leak?

Nếu shared feed root được thiết kế để tiếp tục thu dữ liệu suốt phiên, upstream active dù không có view có thể là **đúng kiến trúc**. Nếu stream route-local poll liên tục nhưng route đã đóng và không còn consumer, upstream vẫn chạy là vấn đề tài nguyên. Hỏi owner, scope, cache invalidation, nguồn finite/infinite và thời điểm logout. `AsyncPipe`/`takeUntilDestroyed` dọn **downstream consumer**, không tự thay đổi policy của shared upstream.

**Không thêm `shareReplay` vô điều kiện để chữa leak:** nó có thể giảm subscriptions trùng từ cold HTTP nhưng cũng làm resource sống lâu hơn cần thiết nếu policy không rõ. Viết cả tests số requests lẫn teardown theo owner.

## 19. DOM events, WebSocket và resources không phải RxJS tự động

Không phải mọi leak đều xuất phát từ `Observable.subscribe`. Một callback đăng ký vào DOM API, WebSocket, ResizeObserver, IntersectionObserver hoặc SDK cũng có thể giữ component sống sau destroy. RxJS `fromEvent` biến event source thành Observable có teardown; `takeUntilDestroyed` gắn nó với component owner.

### 19.1. EventTarget được inject thay vì dùng global browser object

```ts
import {
  InjectionToken,
} from '@angular/core';

export const DEVICE_TARGET =
  new InjectionToken<EventTarget>('DEVICE_TARGET');
```

### 19.2. Component sử dụng `fromEvent`

```ts
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import {
  fromEvent,
} from 'rxjs';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-native-event-card',
  standalone: true,
  template: '<p>Native events</p>',
})
export class NativeEventCard {
  private readonly target = inject(DEVICE_TARGET);
  private readonly destroyRef = inject(DestroyRef);

  handled = 0;

  constructor() {
    fromEvent(this.target, 'equipment').pipe(
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(() => {
      this.handled++;
    });
  }
}
```

### 19.3. Test callback không chạy sau destroy và listener được gỡ

```ts
it('fromEvent gỡ native listener khi component destroy', () => {
  const target = new EventTarget();

  const removeSpy = spyOn(
    target,
    'removeEventListener',
  ).and.callThrough();

  TestBed.configureTestingModule({
    imports: [NativeEventCard],
    providers: [
      {
        provide: DEVICE_TARGET,
        useValue: target,
      },
    ],
  });

  const fixture = TestBed.createComponent(NativeEventCard);
  fixture.detectChanges();

  target.dispatchEvent(new Event('equipment'));

  const component = fixture.componentInstance;
  expect(component.handled).toBe(1);

  fixture.destroy();

  expect(removeSpy).toHaveBeenCalled();

  target.dispatchEvent(new Event('equipment'));
  expect(component.handled).toBe(1);
});
```

Test này cần môi trường browser có `EventTarget`; với SSR/Node có thể dùng fake interface/adapter thay. Không chỉ test `handled` vì callback có thể lọc bỏ; test cả việc `removeEventListener` thực sự được gọi.

### 19.4. `fromEvent` gỡ listener, không nhất thiết đóng shared socket

Nếu source là WebSocket dùng chung trong root service, việc một component unsubscribe khỏi `fromEvent(socket,'message')` không bắt buộc gọi `socket.close()`. Kết nối root có thể phục vụ các consumers khác. Nếu socket được tạo **riêng cho component**, component owner mới phải chịu trách nhiệm đóng kết nối khi destroy. Tách **consumer subscription cleanup** và **underlying resource lifetime**.

### 19.5. SDK không hỗ trợ Observable

```ts
type DisposableHandle = Readonly<{
  dispose(): void;
}>;

export function registerSdkObserver(
  subscribeSdk: () => DisposableHandle,
  owner: DestroyRef,
): void {
  const handle = subscribeSdk();
  owner.onDestroy(() => handle.dispose());
}
```

`subscribeSdk` là một hàm adapter do ứng dụng cung cấp; ví dụ không giả định SDK cụ thể. Với nhiều registrations, bảo đảm mỗi handle có owner và cleanup đúng, không chỉ đóng handle đầu tiên.

## 20. Timer và interval: kiểm thử bằng thời gian ảo, không ngủ thật

### 20.1. Một interval thuộc component

```ts
import {
  Component,
  inject,
  signal,
} from '@angular/core';
import {
  interval,
} from 'rxjs';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-clock-card',
  standalone: true,
  template: `
    <p>{{ ticks() }}</p>
  `,
})
export class ClockCard {
  readonly ticks = signal(0);

  constructor() {
    interval(1000).pipe(
      takeUntilDestroyed(),
    ).subscribe(() => {
      this.ticks.update(x => x + 1);
    });
  }
}
```

`takeUntilDestroyed()` không truyền tham số hợp lệ ở constructor vì đang có injection context. Nếu copy code này vào callback chạy ngoài context, cần truyền `DestroyRef` tường minh.

### 20.2. `fakeAsync/tick` trong Angular Zone.js test environment

```ts
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';

it('interval không tick sau khi component destroy',
  fakeAsync(() => {
    TestBed.configureTestingModule({
      imports: [ClockCard],
    });

    const fixture = TestBed.createComponent(ClockCard);
    fixture.detectChanges();

    tick(3000);
    expect(fixture.componentInstance.ticks()).toBe(3);

    fixture.destroy();

    tick(5000);
    expect(fixture.componentInstance.ticks()).toBe(3);
  }),
);
```

Đây là test dành cho cấu hình hỗ trợ `fakeAsync`/Zone.js testing. Khi app/test environment zoneless hoặc dùng scheduler riêng, ưu tiên nguồn thời gian giả được inject hoặc RxJS `TestScheduler` phù hợp. Không trộn real timers, `fakeAsync` và virtual scheduler trong cùng ca khi không biết ai sở hữu đồng hồ.

### 20.3. Hai kết luận cần tách

- Component `ticks()` ngừng tăng sau destroy: **behavior observation**.
- Interval upstream subscription đã unsubscribe và scheduler không còn task thuộc component: **resource cleanup**.

Test mạnh hơn có thể inject một tracked clock Observable giống `TrackedEventSource` để assert active=0; không chỉ nhìn một state có thể ngừng tăng vì callback return sớm.

### 20.4. Polling thuộc feature hay component?

Polling một danh sách chỉ cần khi màn hình mở thường nên gắn với component/route lifecycle. Polling để làm mới một global notification center có thể thuộc root service. Nếu dùng `shareReplay` hoặc NgRx Effect root, component destroy không tự dừng polling. Đó là quyết định kiến trúc phải có chủ sở hữu và test riêng.

## 21. Angular Signals, effect và NgRx: mỗi loại có lifetime khác

### 21.1. Angular `effect` không phải RxJS `subscribe`

Một Angular `effect` được tạo trong component injection context thường được gắn cleanup với lifecycle component. `computed` chỉ tạo giá trị dẫn xuất và không tạo RxJS subscription. Nhưng nếu `effect` được tạo trong **root service**, nó có thể sống tới khi root service/injector destroy.

```ts
import {
  Component,
  effect,
  inject,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-effect-probe',
  standalone: true,
  template: '<p>Signal effect</p>',
})
export class SignalEffectProbe {
  readonly counter = signal(0);

  constructor() {
    effect(() => {
      // Theo dõi dependencies của counter().
      // Không tạo thủ công RxJS subscribe trong đây.
      const value = this.counter();
      void value;
    });
  }
}
```

Không viết `effect(() => source$.subscribe(...))` mà không dùng cleanup vì mỗi lần effect re-run có thể tạo subscription mới. Nếu cần tích hợp Observable, ưu tiên `toSignal` tại owner hoặc đăng ký một lần rồi sử dụng `DestroyRef`.

### 21.2. `effect(onCleanup)` cho resource mở theo dependency

```ts
import {
  effect,
} from '@angular/core';

effect(onCleanup => {
  const key = searchKeySignal();

  const sub = sourceForKey(key).subscribe(
    handleResult,
  );

  onCleanup(() => {
    sub.unsubscribe();
  });
});
```

Đây là **sketch**: `searchKeySignal`, `sourceForKey` và `handleResult` do feature cung cấp. `onCleanup` chạy trước một lần re-run hoặc khi effect bị destroy, giúp hủy resource thuộc **lần effect trước**. Tuy vậy, với HTTP/retry/debounce/ordering phức tạp, RxJS `switchMap`/NgRx Effects hoặc `rxMethod` vẫn thường biểu diễn chính sách rõ hơn.

### 21.3. Root NgRx Store có subscriptions lâu dài là bình thường

Một component dùng `store.select(selectVm).pipe(takeUntilDestroyed(...))` phải hủy **consumer subscription** khi view destroy. NgRx Store/effects runner ở root có thể tiếp tục hoạt động, vì đó là owner toàn ứng dụng. Không yêu cầu mọi global Effect dừng mỗi khi một page đóng.

`Store.selectSignal(...)` cung cấp Signal read API; component không cần tự tạo một `subscribe` chỉ để copy vào field. Nếu một feature có HTTP Effects root bắt đầu từ route, cần thiết kế cancellation/feature removal khi phù hợp. **Component destroy không mặc nhiên unsubscribe một NgRx Effect được provide root.**

### 21.4. SignalStore và `rxMethod`

Một `signalStore` được provide ở component scope có thể sở hữu `rxMethod`/subscriptions và cleanup khi component injector bị destroy. Nếu store được provide root, những subscriptions đó có owner root. Test phải inject **đúng instance**: `fixture.componentInstance.store` hoặc injector component cho scoped provider, không chỉ `TestBed.inject` rồi suy đó là store thuộc view.

### 21.5. Một bảng scope để tránh kết luận sai

| Nơi tạo/owner | Khi component A destroy | Kỳ vọng |
| --- | --- | --- |
| A gọi `Observable.subscribe`, gắn `DestroyRef(A)` | A destroy | A consumer subscription đóng |
| A dùng `AsyncPipe` | View A destroy | View subscription đóng |
| A dùng `toSignal` mặc định trong component | A injector destroy | RxJS subscription của A đóng |
| Service root tạo `toSignal` | View A destroy | Root subscription có thể tiếp tục |
| NgRx Effect root | View A destroy | Root Effect có thể tiếp tục |
| Route-level service | Route injector destroy | Resource thuộc route được dọn |
| `shareReplay refCount:false` root feed | Last view unsubscribe | Shared upstream có thể còn hoạt động |
| Native WebSocket của A | A destroy | A owner đóng socket nếu không shared |

## 22. Kiểm tra hai sources và nhiều component instances

Trong ứng dụng thực, một màn hình có thể subscribe vào nhiều feeds: inventory updates, selection events, auth state và pagination changes. Một source bị leak có thể bị che nếu chỉ nhìn tổng số active trên source khác.

### 22.1. Đếm từng source riêng

```ts
const inventorySource = new TrackedEventSource();
const selectionSource = new TrackedEventSource();

// Khi component dùng cả hai:
expect(inventorySource.active).toBe(1);
expect(selectionSource.active).toBe(1);

// Sau destroy đúng:
expect(inventorySource.active).toBe(0);
expect(selectionSource.active).toBe(0);
```

Đây là **phác thảo assertions** cho component có hai injected sources; đừng dùng nó như một test hoàn chỉnh nếu chưa tạo fixture. Ý chính là đừng cộng `inventorySource.active + selectionSource.active` rồi không biết source nào còn một subscription.

### 22.2. Gắn owner ID trong instrumentation

Một wrapper test có thể nhận `ownerId` và ghi lại các lần subscribe/unsubscribe:

```ts
type SubscriptionLog = Readonly<{
  ownerId: string;
  action: 'subscribe' | 'teardown';
  sourceName: string;
}>;

const subscriptionLog: SubscriptionLog[] = [];

// Ví dụ tại boundary subscribe:
subscriptionLog.push({
  ownerId: 'route-visit-2/card-1',
  action: 'subscribe',
  sourceName: 'inventory',
});
```

Trong production có thể dùng diagnostic telemetry giới hạn và không log payload nhạy cảm. Với test, owner ID giúp phân biệt subscriptions còn hợp lệ từ những components đang mở và subscriptions thuộc visits đã destroy.

### 22.3. Câu hỏi khi count không về 0

- Source này có consumer hợp lệ ở component B hoặc root service không?
- Component A có được destroy thật hay chỉ bị ẩn qua CSS/`@if` khác?
- Có inner subscription không complete dù outer đã đóng không?
- Có `shareReplay` giữ upstream sau khi downstream unsubscribe không?
- Consumer đã complete tự nhiên trước destroy chưa?
- Root/route/component provider scope có bị thay trong TestBed không?
- Có registration ngoài RxJS như `addEventListener`/SDK cần dọn riêng không?

## 23. Chẩn đoán bằng Angular DevTools và Chrome Memory

Instrumentation giúp tái hiện leak trong unit test, nhưng một app thực có thể có nhiều nguồn phát sinh retention paths. Khi đó dùng profiler để điều tra, không dùng screenshot một lần làm bằng chứng định lượng.

### 23.1. Quy trình quan sát có kiểm soát

1. **Chọn một hành động lặp:** mở route danh sách thiết bị, nhận một event, rời route. Lặp 5–10 vòng với cùng dữ liệu.
2. **Dùng source counters tạm:** số subscribe/unsubscribe, số active, số lần handler chạy trên từng event.
3. **Ghi baseline:** trước mount A, sau mount A, sau destroy A, sau mount B.
4. **Dùng Angular DevTools** để xác minh component tree, lifecycle và khi cần change detection profile; công cụ này hỗ trợ bối cảnh UI nhưng không trực tiếp chứng minh mọi RxJS subscription đã đóng.
5. **Dùng Chrome DevTools Memory** (heap snapshots/allocations tùy phiên bản browser) để điều tra components đã destroy nhưng vẫn được giữ bởi retaining paths.
6. **Quan sát đường giữ reference:** Subject/Subscription → observer callback → closure → component instance hoặc service/SDK listener tương ứng.
7. **Tắt những references do chính test/devtools giữ** trước khi diễn giải heap. Một biến `fixture`/mảng component trong test hoặc console history có thể tự giữ instance sau destroy.
8. **Tái tạo và xác minh bản sửa:** số active consumers về baseline, event sau destroy không gọi callback, không tích lũy listeners qua nhiều vòng.
9. **So sánh nhiều lần**, tránh kết luận chỉ từ một snapshot chưa chạy GC hoặc browser đang làm việc khác.
10. **Không log dữ liệu người dùng thật** vào diagnostics; chỉ ghi source name, owner ID, counts và lifecycle theo chính sách của dự án.

### 23.2. Vì sao WeakRef/GC không nên là assertion CI mặc định?

Garbage collection không có lịch deterministic, và chính test/harness có thể giữ reference đến component. Một test kiểu “`WeakRef.deref()` phải undefined ngay sau `fixture.destroy()`” dễ flaky, thậm chí thất bại dù subscriptions đã dọn đúng. Với CI, kiểm chứng **behavior + cleanup contracts** bằng controlled fake. Dùng heap snapshots như bằng chứng bổ sung khi điều tra issue bộ nhớ ở runtime thực.

### 23.3. Metrics cần phân biệt

| Metric | Chứng minh được gì? | Không chứng minh được gì? |
| --- | --- | --- |
| `TrackedEventSource.active` | Số subscriptions tới wrapper đang active | Mọi resources của app đã được dọn |
| `totalTeardowns` | Số teardown đã xảy ra | Vì destroy hay complete/error |
| Callback counter | Có xử lý event sau mốc nào | Không còn subscriber khi callback bị filter |
| `HttpTestingController.cancelled` | HTTP client request bị cancel | Server chắc chắn rollback |
| `removeEventListener` spy | Native listener được gỡ | Toàn bộ SDK/connection đã đóng |
| Angular DevTools profiler | CD/render activity | Retention path của mọi component |
| Chrome Memory heap snapshot | Dấu hiệu object retention/reference graph | CI deterministic teardown tự động |
| Network panel | Request/connection còn hoạt động | Tất cả subscriber references |
| FPS/CPU | Performance symptom | Định danh chính xác subscription bị leak |

### 23.4. Đừng suy “ít callback hơn” là hẳn đã hết leak

Một callback có thể tự kiểm tra `destroyed=true` rồi return, nhưng subscription vẫn active và vẫn giữ component. Correct fix là unsubscribe/remove listener ở owner. Một test chỉ kiểm tra counter nghiệp vụ có thể pass vì guard ấy; cần đo active/teardown.

## 24. Ma trận chẩn đoán: symptom → nguyên nhân → kiểm chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Mỗi lần vào route, event xử lý thêm một lần | Manual subscription không teardown | Loop mount/unmount + active counter |
| DOM đã mất nhưng log vẫn xuất hiện | Closure/observer giữ component | Emit sau fixture destroy, spy callback |
| Outer active=0, inner active=1 | `takeUntilDestroyed` trước `switchMap` | Two-source controlled fake |
| Active=0 dù component không có cleanup | Source tự complete trước destroy | Giữ source hot chưa complete để tái hiện |
| Một GET vẫn pending sau route leave | Thiếu unsubscribe hoặc owner root ngoài ý muốn | `HttpTestingController.cancelled` |
| Hai HTTP GET cùng query từ một screen | Duplicate subscriptions hoặc lifecycle call | Gateway/HTTP request count |
| AsyncPipe view biến mất nhưng timer vẫn chạy | `shareReplay refCount:false` hoặc root poll | Đếm upstream source sau last consumer |
| Route A dừng nhưng root WebSocket còn mở | Có thể đúng root ownership | Kiểm tra scope/consumer khác |
| Destroy A làm B mất event | Code complete root Subject thay vì unsubscribe A | Test hai active components |
| Interval tiếp tục tick sau destroy | Timer subscription không teardown | fakeAsync/test scheduler/tracked clock |
| Native listener xử lý sau destroy | Thiếu `removeEventListener` | Spy remove + dispatch after destroy |
| Root service có active subscriptions | Có thể đúng lifetime | Inventory owner/provider và shutdown |
| `ngDoCheck` vẫn chạy bất thường | CD/render logic, không chắc RxJS leak | Profiler + source counters riêng |
| Heap snapshot còn component reference | Có thể leak, test/devtools cũng giữ reference | Retaining path + release test refs |
| Cancelled GET nhưng vẫn thấy stale state | State/race bug bên cạnh teardown | requestId/scope guard, reducer tests |

## 25. Hai thí nghiệm bổ sung: `takeWhile` và vòng mount/unmount thực

### 25.1. Vì sao `takeWhile(() => alive)` chưa chắc dọn khi destroy?

Một anti-pattern trong code Angular cũ:

```ts
import {
  Component,
  OnDestroy,
  inject,
} from '@angular/core';
import {
  Subscription,
  takeWhile,
} from 'rxjs';

@Component({
  selector: 'app-take-while-card',
  standalone: true,
  template: '<p>takeWhile probe</p>',
})
export class TakeWhileCard implements OnDestroy {
  private readonly events$ = inject(EQUIPMENT_EVENTS);
  private alive = true;

  handled = 0;

  private readonly subscription: Subscription =
    this.events$.pipe(
      takeWhile(() => this.alive),
    ).subscribe(() => {
      this.handled++;
    });

  ngOnDestroy(): void {
    this.alive = false;
  }

  releaseForTest(): void {
    this.subscription.unsubscribe();
  }
}
```

`takeWhile` chỉ đánh giá predicate **khi nguồn phát một giá trị tiếp theo**. Sau `ngOnDestroy`, nếu source im lặng, `this.alive=false` chưa làm subscription đóng. Đó là lý do `takeWhile` không nên thay thế một tín hiệu teardown chủ động.

### 25.2. Test phát hiện subscription bị treo lúc nguồn im lặng

```ts
it('takeWhile(alive) không tự unsubscribe khi nguồn im lặng',
  () => {
    const source = new TrackedEventSource();

    TestBed.configureTestingModule({
      imports: [TakeWhileCard],
      providers: [
        {
          provide: EQUIPMENT_EVENTS,
          useValue: source.events$,
        },
      ],
    });

    const fixture = TestBed.createComponent(TakeWhileCard);
    fixture.detectChanges();

    const component = fixture.componentInstance;

    expect(source.active).toBe(1);

    fixture.destroy();

    // Chưa có emission sau destroy -> predicate chưa chạy.
    expect(source.active).toBe(1);
    expect(source.totalTeardowns).toBe(0);

    // Giá trị tiếp theo mới khiến predicate trả false.
    source.emit(EVENT_A);

    expect(source.active).toBe(0);
    expect(component.handled).toBe(0);

    component.releaseForTest();
  },
);
```

Trong hệ thống thực, một nguồn im lặng hàng giờ vẫn có thể giữ subscription/closure hàng giờ. `takeUntilDestroyed` hoặc teardown explicit gắn với destroy không cần đợi emission sau.

### 25.3. Host dùng `@if` để mô phỏng mount/unmount child

```ts
import {
  Component,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-toggle-host',
  standalone: true,
  imports: [SafeCardComponent],
  template: `
    @if (visible()) {
      <app-safe-card />
    }
  `,
})
export class ToggleHost {
  readonly visible = signal(true);
}
```

### 25.4. Regression qua năm lần hủy/tạo

```ts
it('toggle @if năm vòng không tích lũy subscriptions',
  () => {
    const source = new TrackedEventSource();

    TestBed.configureTestingModule({
      imports: [ToggleHost],
      providers: [
        {
          provide: EQUIPMENT_EVENTS,
          useValue: source.events$,
        },
      ],
    });

    const fixture = TestBed.createComponent(ToggleHost);
    const host = fixture.componentInstance;
    fixture.detectChanges();

    expect(source.active).toBe(1);

    for (let i = 0; i < 5; i++) {
      host.visible.set(false);
      fixture.detectChanges();

      expect(source.active).toBe(0);
      expect(source.totalTeardowns).toBe(i + 1);

      source.emit(EVENT_A);
      expect(source.active).toBe(0);

      host.visible.set(true);
      fixture.detectChanges();

      expect(source.active).toBe(1);
      expect(source.totalSubscriptions).toBe(i + 2);
    }

    fixture.destroy();

    expect(source.active).toBe(0);
    expect(source.totalSubscriptions).toBe(6);
    expect(source.totalTeardowns).toBe(6);
  },
);
```

Dùng `@if` tạo và hủy **instance child thực**, gần với lifecycle khi route thay đổi hơn việc gọi trực tiếp `ngOnDestroy()` trên một class mới. Không nên gọi tay `ngOnDestroy()` để giả lập Angular destroy trong test, vì có thể bỏ qua các `DestroyRef` callbacks và cleanup của view/injector.

### 25.5. `take(1)`, `firstValueFrom` và nguồn finite

- `take(1)` tự unsubscribe sau emission thứ nhất, nên một source phát ngay có thể đóng trước destroy dù không có `takeUntilDestroyed`.
- Một nguồn `NEVER` kết hợp `take(1)` sẽ không tự hoàn tất và có thể giữ subscription qua destroy nếu không có teardown khác.
- `firstValueFrom(source$)` cũng cần source phát/complete hoặc có chính sách timeout/cancel hợp lệ; đừng để Promise chờ vô hạn chỉ vì component đã destroy.
- Với `firstValueFrom(source$.pipe(takeUntilDestroyed(ref)))`, nếu destroy hoàn tất stream trước emission, Promise có thể reject `EmptyError`; hãy xử lý kết quả/cancellation ở owner thay vì tạo unhandled rejection.

Do đó **số lượng emission mong đợi** và **lifetime của source** quyết định có cần cleanup chủ động hay không.

## 26. Bài thực hành: truy tìm subscription còn sống

### 26.1. Dữ kiện chung

- Nguồn `TrackedEventSource` là hot, không complete trong phần lớn bài.
- EVENT_A: `EV-001`, CAM-A, W1, selected.
- EVENT_B: `EV-002`, LENS-B, W1, released.
- EVENT_W2: `EV-003`, LIGHT-W2, W2, selected.
- Mỗi ca tạo source và fixture mới, trừ khi một timeline ghi rõ nhiều mounts của cùng source.
- Không dùng HTTP thật, timers thật hoặc bắt buộc browser GC phải chạy.
- Một source `completeForTest()` chỉ được gọi ở ca **minh họa completion**, không gọi trước khi test teardown do destroy.
- Consumer có thể filter workspace W1; khi cần test nguồn còn active, đo cả source `active`, không chỉ `handled`.

### 26.2. Timeline bài chính

| Mốc | Hành động | Active kỳ vọng với SafeCard | Teardowns | Callback W1 sau mốc |
| --- | --- | --- | --- | --- |
| T0 | Source mới, chưa mount | 0 | 0 | Không |
| T1 | Mount SafeCard A | 1 | 0 | Có |
| T2 | Emit EVENT_A | 1 | 0 | A handled=1 |
| T3 | Destroy A | 0 | 1 | Không |
| T4 | Emit EVENT_B | 0 | 1 | A handled vẫn 1 |
| T5 | Mount SafeCard B | 1 | 1 | Có |
| T6 | Emit EVENT_A | 1 | 1 | B handled=1, A vẫn 1 |
| T7 | Destroy B | 0 | 2 | Không |
| T8 | Emit EVENT_W2 | 0 | 2 | Không ai nhận |

Bảng chỉ áp dụng cho **SafeCard** đúng cleanup. Khi thay bằng **LeakyCard**, sau T3 active vẫn 1, T4 A handled tăng, sau T5 active 2, T6 cả A và B cùng nhận event. Đó là failure signature cần chẩn đoán.

### 26.3. Các nhiệm vụ thực hành

1. Viết `TrackedEventSource` với active/totalSubscriptions/totalTeardowns/delivered.
2. Chứng minh một `Subscription.unsubscribe()` gọi hai lần không làm teardown chạy hai lần.
3. Tạo `LeakyCard`, mount rồi destroy; assert source active vẫn là 1 và callback xử lý event sau destroy.
4. Thêm `releaseForTest()` để dọn leak cố ý ngay trong test; không để tests nhiễm nhau.
5. Sửa bằng `takeUntilDestroyed` và test active về 0 sau destroy.
6. Tạo hai SafeCard đồng thời; destroy A không làm B mất subscription.
7. Lặp ba vòng mount/unmount; chứng minh active không tích lũy.
8. Dùng EVENT_W2 để chỉ ra `handled===0` chưa chứng minh subscription đã đóng.
9. Đổi fake thành `of(EVENT_A)`, giải thích tại sao test leak yếu đi.
10. Viết `AsyncEventCard` dùng `AsyncPipe` và kiểm tra teardown của view.
11. Viết `SignalEventCard` dùng `toSignal`, kiểm tra active sau destroy.
12. Tạo `BrokenInnerCard` với `takeUntilDestroyed` đứng trước `switchMap`; đo outer/inner sau destroy.
13. Sửa `takeUntilDestroyed` nằm cuối pipeline; đo inner=0 sau destroy.
14. So sánh `shareReplay refCount:true` và `false` bằng source long-lived.
15. Viết `HttpTestingController` test pending GET bị canceled khi component destroy.
16. Viết `fakeAsync` test interval dừng tăng sau destroy trong environment phù hợp.
17. Viết `fromEvent` test listener bị remove khi component destroy.
18. Dùng `@if` toggle host qua năm vòng và assert totalSubscriptions=totalTeardowns ở cuối.
19. Phân loại một root NgRx Effect còn active sau route leave là leak hay hợp lệ, nêu owner.
20. Đề xuất cách đo heap retention mà không coi WeakRef/GC là phép kiểm tra deterministic trong CI.
21. Tạo `TakeWhileCard`: sau destroy nhưng source im lặng, vì sao active vẫn 1?
22. Giải thích vì sao `finalize` count tăng không đủ xác định nguyên nhân teardown.
23. Phân biệt request A bị thay bằng request B với toàn component destroy; chọn operator đúng cho từng trigger.
24. Phân biệt HTTP client cancel và backend rollback khi POST tạo hợp đồng.

### 26.4. Bài mẫu 1: test leak có cleanup rõ

```ts
it('component lỗi còn nhận event sau destroy', () => {
  const source = new TrackedEventSource();

  TestBed.configureTestingModule({
    imports: [LeakyCardComponent],
    providers: [
      {
        provide: EQUIPMENT_EVENTS,
        useValue: source.events$,
      },
    ],
  });

  const fixture = TestBed.createComponent(LeakyCardComponent);
  fixture.detectChanges();

  const component = fixture.componentInstance;

  source.emit(EVENT_A);
  expect(component.handled).toBe(1);

  fixture.destroy();

  expect(source.active).toBe(1);

  source.emit(EVENT_B);
  expect(component.handled).toBe(2);

  component.releaseForTest();
  expect(source.active).toBe(0);
});
```

**Nhận định:** test này cố tình pass khi thấy bug, nhằm **chẩn đoán**. Một regression test cho production sau khi sửa phải đổi kỳ vọng thành `active===0` và `handled` không tăng sau destroy; không để một test “mong đợi leak” trở thành tiêu chí phát hành.

### 26.5. Bài mẫu 2: regression test ngăn leak tái xuất hiện

```ts
it('sau destroy SafeCard không có callback hoặc consumer', () => {
  const source = new TrackedEventSource();

  TestBed.configureTestingModule({
    imports: [SafeCardComponent],
    providers: [
      {
        provide: EQUIPMENT_EVENTS,
        useValue: source.events$,
      },
    ],
  });

  const fixture = TestBed.createComponent(SafeCardComponent);
  fixture.detectChanges();

  source.emit(EVENT_A);
  const component = fixture.componentInstance;

  expect(component.handled).toBe(1);
  expect(source.active).toBe(1);

  fixture.destroy();

  expect(source.active).toBe(0);
  expect(source.totalTeardowns).toBe(1);

  source.emit(EVENT_B);

  expect(component.handled).toBe(1);
  expect(source.delivered).toBe(1);
});
```

### 26.6. Bài mẫu 3: source có hai consumers

```ts
it('hủy component A không làm root source complete', () => {
  const source = new TrackedEventSource();

  TestBed.configureTestingModule({
    imports: [SafeCardComponent],
    providers: [
      {
        provide: EQUIPMENT_EVENTS,
        useValue: source.events$,
      },
    ],
  });

  const a = TestBed.createComponent(SafeCardComponent);
  const b = TestBed.createComponent(SafeCardComponent);

  a.detectChanges();
  b.detectChanges();

  expect(source.active).toBe(2);

  a.destroy();
  expect(source.active).toBe(1);

  source.emit(EVENT_A);
  expect(b.componentInstance.handled).toBe(1);

  b.destroy();

  expect(source.active).toBe(0);
});
```

Một implementation sửa leak bằng cách gọi `rootSubject.complete()` trong `ngOnDestroy(A)` có thể phá bài mẫu này: B mất nguồn dù B vẫn còn sống. Cleanup phải đúng **consumer owner**, không tắt root resource của người khác.

## 27. Đáp án đối chiếu và giải thích bằng số liệu

### 27.1. Đáp án timeline T0–T8

| Mốc | Active | Subscriptions tích lũy | Teardowns tích lũy | Delivered tích lũy |
| --- | --- | --- | --- | --- |
| T0 | 0 | 0 | 0 | 0 |
| T1 | 1 | 1 | 0 | 0 |
| T2 | 1 | 1 | 0 | 1 |
| T3 | 0 | 1 | 1 | 1 |
| T4 | 0 | 1 | 1 | 1 |
| T5 | 1 | 2 | 1 | 1 |
| T6 | 1 | 2 | 1 | 2 |
| T7 | 0 | 2 | 2 | 2 |
| T8 | 0 | 2 | 2 | 2 |

Những số liệu này chỉ đúng với **một `TrackedEventSource` riêng** và đúng một SafeCard consumer ở mỗi thời điểm. Nếu một root service khác subscribe đồng thời, hãy đếm per-owner chứ không áp đặt bảng này cho cả ứng dụng.

### 27.2. Đáp án về leak khi chỉ lọc event W2

`TrackedEventSource.delivered` vẫn tăng nếu wrapper chuyển EVENT_W2 tới component, nhưng `SafeCard.handled` có thể không tăng vì callback lọc workspace. Nếu bạn chỉ assert `handled` không đổi sau destroy, một subscription leaked nhưng không xử lý dữ liệu W2 có thể làm test pass. Assert `source.active===0` và `totalTeardowns` sau destroy là bằng chứng tốt hơn.

### 27.3. Đáp án `takeWhile`, `takeUntilDestroyed` và operator ordering

- `takeWhile(() => alive)` không đóng subscription cho tới **emission tiếp theo** làm predicate được đánh giá false.
- `takeUntilDestroyed(destroyRef)` có notification do Angular lifecycle khi owner destroy, không cần chờ source phát.
- `takeUntilDestroyed` **trước `switchMap`** có thể chỉ complete outer, để active inner không complete vẫn sống.
- `takeUntilDestroyed` **sau `switchMap`** unsubscribe đầu ra, dẫn teardown qua outer và active inner.
- Nếu inner tự complete ngay, test có thể không làm lộ bug; dùng controlled hot inner pending qua mốc destroy.

### 27.4. Đáp án về `shareReplay`

Với hai downstream subscribers vào một `shareReplay({bufferSize:1,refCount:true})` instance:

- Upstream active = 1, không phải 2.
- Unsubscribe subscriber A: upstream active vẫn 1 do B còn.
- Unsubscribe subscriber B: upstream active về 0.
- Với `refCount:false` và source không complete, upstream có thể vẫn active sau B unsubscribe. Đó có thể là cache/polling chủ ý hoặc vấn đề tài nguyên tùy owner.

**Không suy rằng `AsyncPipe` không hoạt động** chỉ vì `source.active` upstream còn 1 trong trường hợp refCount=false. View subscription có thể đã đóng đúng; upstream có sharing lifetime khác.

### 27.5. Đáp án HTTP

`req.cancelled===true` sau `fixture.destroy()` chứng minh Angular HTTP client request bị unsubscribe/cancelled trong testing backend. Nếu `req.flush(...)` đã thành công trước destroy, request tự complete; không đòi phải `cancelled===true` sau completion.

Nếu hai GET cùng tồn tại khi component còn sống, `takeUntilDestroyed` chỉ bảo vệ destroy, không bảo đảm latest-only. Muốn A bị hủy khi B tới, thêm `switchMap`/cancel policy và correlation guard trong async state owner.

### 27.6. Đáp án interval, native listener và root scope

- Với `interval(1000)` trong môi trường `fakeAsync`, sau `tick(3000)` counter là 3; sau destroy và `tick(5000)` thêm, counter vẫn 3. Có thể kiểm chứng cleanup chắc hơn bằng tracked clock source.
- Với `fromEvent`, test `removeEventListener` spy để chứng minh listener được gỡ, không chỉ kiểm tra callback không tăng.
- Root NgRx Effect/WebSocket vẫn sống sau một page destroy có thể hoàn toàn đúng, nếu nó do root owner quản lý và còn phục vụ feature khác.
- Nếu root service được gọi `watch(componentCallback)` mỗi lần route mở mà không có unregister, các callbacks thuộc components cũ là leak dù root service tồn tại hợp lệ.

### 27.7. Vì sao không dùng Garbage Collection làm câu trả lời duy nhất?

GC có thể chạy bất đồng bộ và không deterministic. DevTools/test variable còn reference tới fixture có thể khiến component xuất hiện trong heap snapshot dù subscriptions đã được dọn. Trong CI, đo **các hợp đồng deterministic**: subscribe/teardown counts, no callback after destroy, cancel pending HTTP và remove native listener. Khi vẫn thấy bộ nhớ tăng trong production, kết hợp heap snapshots với retaining paths để tìm nguồn giữ object.

### 27.8. Phân biệt test phát hiện và test phòng ngừa

Test của `LeakyCard` cố tình **mong đợi active=1 sau destroy**, để chứng minh bug có thể tái hiện. Test production cho `SafeCard` phải **mong đợi active=0** và không có callbacks về sau. Sau khi sửa bug, test có thể giữ bản chứng minh anti-pattern dưới dạng ví dụ học tập, nhưng CI phải chạy regression test của implementation đúng, không đặt “leak tồn tại” thành tiêu chuẩn phát hành.

## 28. Anti-pattern: những cách tạo false-positive hoặc false-negative

| Anti-pattern | Vì sao sai | Cách test/sửa |
| --- | --- | --- |
| Assert component không còn trong DOM | DOM destroy không chứng minh RxJS unsubscribe | Active/teardown + event sau destroy |
| Chỉ nhìn field không đổi sau destroy | Callback có thể filter hoặc return sớm | Đo source subscription trực tiếp |
| Chỉ test source `of(...)` | Auto-complete trước destroy che thiếu cleanup | Hot source chưa complete |
| Gọi `source.complete()` trước destroy | Active về 0 vì completion, không vì lifecycle | Giữ source mở qua destroy |
| Kiểm tra `Subject.observers` nội bộ | Coupling với implementation RxJS | Tracked Observable wrapper |
| Kiểm tra chỉ outer sau `switchMap` | Inner có thể còn sống | Đo outer lẫn inner |
| `takeUntilDestroyed` trước `switchMap` | Outer complete nhưng inner có thể sống | Đặt downstream/inner teardown |
| `takeWhile(() => alive)` trong `ngOnDestroy` | Cần emission tiếp theo để predicate chạy | `takeUntilDestroyed`/explicit unsubscribe |
| Nested subscribe không add vào owner | Inner không bị outer unsubscribe | Higher-order operator/composite |
| Gắn component subscription vào root DestroyRef | Sống lâu hơn component | Dùng component DestroyRef |
| Component gọi `rootSubject.complete()` khi destroy | Hủy nguồn của consumers khác | Unsubscribe riêng consumer |
| Dùng `takeUntilDestroyed()` ngoài injection context | Có thể throw lỗi injection context | Truyền explicit `DestroyRef` |
| `toSignal` lặp trong getter | Tạo subscriptions nhiều lần | Tạo một lần ở owner |
| `toSignal(manualCleanup:true)` trên nguồn vô hạn | Có thể không auto-cleanup | Để default/owner explicit |
| AsyncPipe nhưng upstream `shareReplay refCount:false` | Downstream dọn, upstream có thể còn | Kiểm tra shared owner và refCount |
| `finalize` chạy, kết luận do destroy | Complete/error cũng chạy finalize | Test phân biệt terminal reason |
| Unsubscribe GET, suy server rollback | Chỉ client subscription bị cancel | Backend idempotency/reconciliation |
| Không `http.verify()` | Request dư/outstanding bị bỏ sót | Verify trong teardown |
| Flush request đã bị cancelled | Sai semantics testing backend | Test cancelled, stale outcome riêng |
| Dùng timer thật để đợi leak | Flaky, chậm, không deterministic | Fake source/`tick`/virtual scheduler |
| Dùng WeakRef GC ngay sau destroy | GC nondeterministic, test giữ reference | Teardown test + heap diagnostic |
| Đòi mọi root subscription về 0 khi route destroy | Root owner có thể hợp lệ | Đếm per-component consumer |
| Một component có 2 subscriptions nhưng test kỳ vọng 1 | Không kiểm kê số consumers thực | Instrument từng source |
| Dùng OnPush thay cleanup | View strategy không unsubscribe | DestroyRef/AsyncPipe/toSignal |
| Tắt logging callback để “fix” leak | Source vẫn giữ observer và tài nguyên | Unsubscribe/remove listener |
| Gán flag destroyed rồi return trong observer | Không release closure/source subscription | Teardown chủ động |
| Coi một test đã destroy fixture là đủ | Chưa chứng minh callback/resource dừng | Emit sau destroy, assert active 0 |
| Không reset fake giữa `it` | Counters cộng dồn, test kết luận sai | Mỗi test tạo nguồn mới |
| Dùng profiler FPS làm bằng chứng subscriber count | CD/render khác memory/subscription lifetime | Counters + heap snapshots |
| Destroy component nhưng tiếp tục dùng instance như app thật | Hành vi không còn có ý nghĩa người dùng | Chỉ giữ reference để đo test |

### 28.1. Một lưu ý về source finite

Không phải mọi `subscribe` thiếu `takeUntilDestroyed` đều gây leak. `of`, `first`, finite HTTP GET đã complete có thể giải phóng observer. Tuy vậy, nếu component có thể bị hủy khi request vẫn pending hoặc callback gây side effects sau route leave, cần owner cleanup theo contract. Đừng dùng quy tắc “mọi subscribe đều leak” thay cho phân tích lifecycle thực.

### 28.2. Một lưu ý về subscription count tăng nhưng không giữ component

Một root service có thể tự subscribe nhiều lần khi cấu hình thay đổi, nhưng các old subscriptions đã được unsubscribe và active ổn định. `totalSubscriptions` tăng không có nghĩa leak nếu `totalTeardowns` tăng tương ứng; số **active** và ownership mới là tín hiệu quan trọng. Đặt ngưỡng theo điều kiện cụ thể, ví dụ “sau 10 vòng mở/đóng route, active consumer subscriptions = 0”.

## 29. Checklist review và regression trước khi đóng issue

### 29.1. Owner và lifetime

- [ ] Đã xác định source là hot/cold, finite/infinite.
- [ ] Đã xác định subscriber owner: component, route, feature hay root.
- [ ] Đã liệt kê tất cả `subscribe`, `fromEvent`, timers và SDK listeners.
- [ ] Không nhầm component bị ẩn/`detach` với component đã destroy.
- [ ] Component-owned subscriptions có cleanup đúng khi destroy.
- [ ] Root/shared source vẫn tồn tại nếu có owner và consumers hợp lệ.
- [ ] Không complete shared root Subject chỉ để hủy một component.
- [ ] Không truyền nhầm root `DestroyRef` cho callback thuộc component.
- [ ] NgRx Store/Effects hoặc SignalStore được provide theo scope chủ đích.

### 29.2. RXJS operator và lifecycle

- [ ] `takeUntilDestroyed` nằm sau higher-order operators khi cần hủy cả active inner.
- [ ] Nested `subscribe` có composite owner hoặc được refactor thành composition.
- [ ] Không dùng `takeWhile(alive)` làm cleanup duy nhất với silent source.
- [ ] `finalize` chỉ dọn tài nguyên, không mặc nhiên sửa shared loading state của request mới.
- [ ] `shareReplay` có `refCount`/cache lifetime rõ cho nguồn vô hạn.
- [ ] `toSignal` được tạo một lần đúng injection context và lifecycle.
- [ ] `AsyncPipe` được ưu tiên cho template-only Observable consumption khi phù hợp.
- [ ] `firstValueFrom`/`take(1)` có kế hoạch cho nguồn không bao giờ phát.
- [ ] HTTP one-shot đã complete được phân biệt với HTTP pending bị cancel.
- [ ] HTTP POST không giả định rollback khi unsubscribe.

### 29.3. Bằng chứng kiểm thử

- [ ] Test dùng controlled hot source không complete trước destroy.
- [ ] Test chứng minh active=1 trước destroy khi có một consumer.
- [ ] Test xác minh active=0 **ngay sau destroy** với implementation đúng.
- [ ] Test phát event sau destroy để xác minh callback không còn xử lý.
- [ ] Test đo teardown count, không chỉ nhìn DOM.
- [ ] Test sự kiện bị filter không làm nhầm subscription đã đóng.
- [ ] Có test nhiều vòng mount/unmount không tích lũy subscribers.
- [ ] Có test hai components cùng sống: destroy một không hủy consumer còn lại.
- [ ] Có test outer và inner riêng cho higher-order stream.
- [ ] Có test `AsyncPipe`/`toSignal` cleanup nếu feature dùng chúng.
- [ ] Có test `HttpTestingController.cancelled` khi GET pending.
- [ ] Có `http.verify()` và không flush request đã cancelled.
- [ ] Có test native listener `removeEventListener` nếu feature dùng DOM/SDK events.
- [ ] Có fake clock/scheduler cho timer, không sleep thật.
- [ ] Mỗi test tạo fixture/source mới, không leak chính bài test.
- [ ] Khi test cố ý tạo leak, có manual `releaseForTest` cuối test.
- [ ] Test không phụ thuộc timing nondeterministic của browser GC.
- [ ] Nếu dùng profiler, retaining path được đối chiếu với subscription owner.

### 29.4. Hiệu năng và vận hành

- [ ] Đã đo số callbacks per event trước/sau sửa trên một route lặp.
- [ ] Đã đối chiếu số active consumers sau mount/unmount về baseline.
- [ ] Đã kiểm tra CPU/timer/HTTP không tiếp tục khi không còn owner.
- [ ] Đã đánh giá shared root connections là hợp lệ hay bất thường.
- [ ] Không log payload nhạy cảm vào diagnostic telemetry.
- [ ] Có regression test ngăn lỗi tái xuất hiện sau refactor RxJS operators.
- [ ] Đã kiểm tra việc sửa cleanup không làm các components khác mất sự kiện.
- [ ] Đã kiểm tra stale HTTP/error handling vẫn giữ data-flow correctness.
- [ ] Không tuyên bố performance cải thiện chỉ vì callback counter giảm; nếu cần đo thực, dùng profiler trên workload tương đương.

## 30. Tổng kết: phát hiện bằng bằng chứng lifecycle, không bằng cảm giác

| Phép kiểm tra | Kịch bản | Kết quả đúng |
| --- | --- | --- |
| Hot source tracking | Component active | Một consumer subscription được đếm |
| Destroy đúng | `fixture.destroy()` | Active về 0, teardown tăng |
| Event sau destroy | Emit khi component không còn | Callback không chạy |
| Mount/unmount nhiều lần | 3–5 vòng | Active về baseline sau mỗi destroy |
| Two-components isolation | Destroy A khi B sống | Chỉ A unsubscribe |
| Higher-order pipeline | Outer→inner không complete | Cả outer và inner active về 0 sau destroy |
| `takeWhile` silent-source test | Destroy khi source im lặng | Phát hiện active còn 1 nếu cleanup chỉ dựa predicate |
| `AsyncPipe` | Destroy view | View subscription đóng |
| `toSignal` | Destroy component injector | RxJS subscription thuộc component đóng |
| HTTP GET pending | Destroy trước `flush` | `TestRequest.cancelled===true` |
| HTTP GET complete | `flush` trước destroy | Complete tự nhiên, không cần cancel |
| Shared replay | Last downstream unsub | Upstream theo policy `refCount` |
| Native event | Destroy component | Listener được remove |
| Timer | Tick sau destroy | Không còn work thuộc owner |
| Profiler/Memory | Nhiều lần route visit | Không có retaining path bất thường được xác minh |

**Điểm cốt lõi:** một component đã bị hủy nhưng `Observable` vẫn tồn tại **không tự là leak**; leak là khi **consumer subscription/callback/tài nguyên thuộc component** vẫn tồn tại ngoài lifetime đáng có. Muốn phát hiện, dùng một hot source không tự complete, đo `active/teardown` ngay trước và sau `fixture.destroy()`, phát event sau destroy và lặp nhiều vòng mount/unmount. Với RxJS higher-order streams, kiểm tra cả inner và đặt cleanup tại đúng vị trí; với `AsyncPipe`/`toSignal`, xác định injector owner; với `shareReplay`, xem xét shared upstream; với HTTP/timer/native event, kiểm chứng resource teardown theo API tương ứng. Chỉ khi **state đúng, owner đúng, teardown đúng và không còn callback ngoài lifetime** mới coi issue subscription leak đã được giải quyết.
