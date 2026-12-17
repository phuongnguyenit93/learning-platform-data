# Kiểm thử SignalStore và ComponentStore ở phạm vi provider phù hợp

Một màn hình Angular có hai bảng nhiệm vụ, mỗi bảng cho phép chọn dòng và nghe sự kiện cập nhật riêng. Khi bảng A bị hủy, ta mong subscription của A ngừng, còn bảng B vẫn tiếp tục nhận sự kiện. Nếu store được provide tại component, kỳ vọng này hợp lý; nếu cùng store được provide ở root, hai bảng đang dùng **một instance** và hủy A không mặc nhiên giải phóng store. Ngược lại, nếu màn hình muốn chia sẻ bộ lọc giữa các tab con mà mỗi tab lại tự provide store, các tab sẽ có **hai state độc lập** ngoài ý muốn.

Trong chương **Kiểm thử NgRx**, bài **“Kiểm thử SignalStore và ComponentStore ở phạm vi provider phù hợp”** giải quyết chính xác những câu hỏi đó. Chủ đề thuộc mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm không chỉ là một selector hay updater đúng, mà là **store được tạo ở injector nào, ai dùng chung instance đó, khi nào store bị hủy và tài nguyên nào thực sự được dọn**.

Sau bài, bạn có thể:

- Phân biệt **NgRx SignalStore** (`@ngrx/signals`), **NgRx ComponentStore** (`@ngrx/component-store`) và **NgRx Store toàn cục** (`@ngrx/store`).
- Lập hợp đồng **provider scope** cho component, parent, route/feature và root.
- Viết Jasmine/TestBed tests lấy instance từ **đúng injector** thay vì vô tình inject root store.
- Kiểm thử hai component instances độc lập và hai child components dùng chung một parent-provided store.
- Kiểm thử `withHooks.onInit/onDestroy` của SignalStore; hiểu `ngrxOnStoreInit/ngrxOnStateInit` và `provideComponentStore`.
- Kiểm thử RxJS `ComponentStore.effect`, `switchMap` và resource teardown khi provider owner destroy.
- Dùng `HttpTestingController` để xác nhận đúng request, hủy request cũ và hủy khi fixture destroy.
- Thay dependency bằng fake gateway hoặc mock API **ở đúng DI scope**.
- Kiểm tra thay đổi route ID, logout, đổi tenant/session và Promise trả muộn mà store vẫn sống.
- Phân biệt test state logic, test lifecycle, test DOM và test giao thức backend.

## 1. “Đúng phạm vi provider” là một hợp đồng có thể kiểm thử

Angular có **cây dependency injectors**, không có một store instance duy nhất cho mọi token bất kể khai báo. Một token có thể được cung cấp ở nhiều mức, và injector gần consumer nhất quyết định instance consumer nhận được.

~~~text
Application/root injector
  ├─ Authentication/session services
  ├─ Có thể có GlobalStore/RootSignalStore
  │
  └─ Route/feature injector
       └─ ProjectWorkspace (có thể provide WorkspaceStore)
            ├─ BoardPanel A (có thể provide PanelStore)
            │    ├─ CardList A1
            │    └─ Toolbar A2
            └─ BoardPanel B (có thể provide PanelStore)
                 ├─ CardList B1
                 └─ Toolbar B2
~~~

Nếu **WorkspaceStore được provide tại ProjectWorkspace**, CardList và Toolbar ở dưới nó có thể dùng **cùng** instance WorkspaceStore, trong khi BoardPanel A và B có thể sở hữu **hai** PanelStore khác nhau.

### Ma trận phạm vi

| Cách khai báo provider | Ai dùng instance? | Khi nào thường được hủy? | Test bắt buộc |
|---|---|---|---|
| `providedIn: 'root'` | Những consumers cùng root injector, nếu không bị override | Khi root injector thực sự destroy | Hủy component **không** tự destroy root store |
| `@Component({providers:[Store]})` | Component và descendants trong cùng nhánh injector | Khi owner component bị destroy | Hai fixtures tạo hai instances; teardown độc lập |
| Provider trên parent component | Nhiều child dùng chung parent instance | Khi **parent**, không phải một child, bị destroy | Hai child inject cùng ref; destroy child không đóng store |
| Route `providers` hoặc feature EnvironmentInjector | Consumers thuộc injector route/feature đó | Theo vòng đời injector thực tế của router | Chuyển param/reuse route **không giả định** luôn destroy |
| `TestBed.configureTestingModule({providers:[Store]})` | Root injector **của môi trường test đó** | Khi TestBed teardown/reset | Không nhầm với provider trên component fixture |
| `fixture.debugElement.injector` | Injector gắn với host element | Theo fixture owner | Dùng để kiểm tra local instance |

**Quan trọng:** “route đổi” và “component destroy” không phải cùng một sự kiện. Router có thể reuse component hoặc giữ route injector tùy cấu hình/cơ chế cache. Việc `fixture.destroy()` kiểm tra component-scoped cleanup **không chứng minh** một root/route-scoped service sẽ được hủy mỗi lần chuyển URL.

### Một invariant đơn giản

~~~text
Hai panel độc lập:
  instance(A) !== instance(B)
  destroy(A) -> cleanup(A)
  instance(B) còn sống và tiếp tục cập nhật.

Hai child cùng parent workspace:
  instance(child1) === instance(child2)
  destroy(child1) -> không destroy parent store
  destroy(parent) -> cleanup(parent store).

Root:
  instance(routeA) === instance(routeB) nếu cùng root token
  destroy(routeA) -> root store vẫn sống.
~~~

Bài test cần assert **cả identity và lifecycle**, không chỉ state cuối.

## 2. SignalStore và ComponentStore có các API vòng đời khác nhau

| Tiêu chí | NgRx SignalStore | NgRx ComponentStore |
|---|---|---|
| Package | `@ngrx/signals` | `@ngrx/component-store` |
| Khai báo | `signalStore(withState, withMethods, withComputed, withHooks, ...)` | `class XStore extends ComponentStore<State>` |
| Đọc state | Signal `store.count()`, computed Signals | Selectors Observable `store.count$`, hoặc selectSignal ở phiên bản hỗ trợ |
| Cập nhật | `patchState(store, ...)`; methods do feature cung cấp | `updater(...)`, `patchState(...)`, `setState(...)` |
| Xử lý async | Methods, `rxMethod`, interop RxJS, gateway/service | `effect(...)` với RxJS operators |
| Hook setup/cleanup | `withHooks({onInit,onDestroy})` | `ngrxOnStoreInit/ngrxOnStateInit` (khi provide qua `provideComponentStore`); `ngOnDestroy` theo DI owner |
| Provider component | `providers:[MySignalStore]` | `providers:[provideComponentStore(MyComponentStore)]` nếu dùng lifecycle hooks |
| Root scope | `signalStore({providedIn:'root'},...)` hoặc provider root theo cấu hình | Có thể provide root nếu cần, nhưng phải hiểu lifecycle và hooks |
| Kiểm thử | Đọc Signals đồng bộ; TestBed cho injection/destroy | Subscribe/selectors/effects; TestBed cho provider hooks/destroy |

**Đừng lẫn `withHooks` của SignalStore với `OnStoreInit` của ComponentStore.** Chúng không phải hai tên cho một API. Và `provideComponentStore` có vai trò đặc biệt với **ComponentStore lifecycle hooks** — dùng `providers:[MyComponentStore]` có thể tạo instance bình thường nhưng **không kích hoạt** các hook NgRx `ngrxOnStoreInit/ngrxOnStateInit` theo cách mà `provideComponentStore` hỗ trợ.

### Phân biệt thêm với NgRx Store toàn cục

`Store.selectSignal(selector)` của `@ngrx/store` là API đọc global Store dưới dạng Signal, **không biến global Store thành SignalStore** và không tạo lifecycle hook cho selector. Reducer/Effect của global Store có phạm vi khác. Trong bài này ta kiểm thử **SignalStore và ComponentStore** như các providers có identity riêng.

## 3. Thiết kế test theo ba lớp độc lập

Không nên nhét mọi loại test vào một fixture quá lớn. Một bộ test bền vững thường chia:

1. **Logic state:** gọi method/updater và assert giá trị; biết initial state, derived state, transition.
2. **DI/lifecycle:** tạo một hay hai owners; assert cùng/khác instance, subscription được tạo/dọn đúng lúc.
3. **Integration async/UI:** fake API/`HttpTestingController`, route param change, fixture destroy và DOM nếu cần.

Ví dụ với bộ đếm:

~~~text
Logic:
  count = 0
  increment() -> 1
  increment() -> 2

Scope:
  A.count = 2, B.count = 0
  destroy A, B vẫn tăng được.

Async:
  A subscribe gateway khi connect
  destroy A -> activeSubscriptions giảm 1
  B tiếp tục nghe -> activeSubscriptions còn 1
~~~

Nếu test chỉ chứng minh `count()===2` mà không tạo hai instances, nó **không kiểm tra provider scope**. Nếu test chỉ chứng minh `A !== B` mà không theo dõi teardown, nó chưa chứng minh tài nguyên được hủy.

## 4. Ví dụ SignalStore: state riêng và stream thuộc mỗi panel

Ta xây một store cho một bảng nhiệm vụ. Mỗi bảng có thể chọn ID, kết nối với một fake gateway phát event và đếm số message. Mọi nguồn event **gắn với một panel ID**; không được làm hỏng panel khác khi panel A ngừng.

### 4.1. Model và abstraction của gateway

~~~typescript
// panel-events.api.ts
import { Observable } from 'rxjs';

export interface PanelMessage {
  readonly panelId: string;
  readonly id: string;
  readonly text: string;
}

export abstract class PanelEventsApi {
  abstract eventsFor(
    panelId: string,
  ): Observable<PanelMessage>;
}
~~~

`PanelEventsApi` là DI token/contract giả định. Test sẽ cấp fake implementation, production có thể dùng WebSocket gateway hoặc HTTP polling. Nó **không quy định component tự đóng socket chia sẻ**: subscriber của panel chỉ sở hữu subscription riêng.

### 4.2. Tạo NgRx SignalStore

~~~typescript
// panel-signal.store.ts
import {
  computed,
  inject,
} from '@angular/core';
import {
  Subscription,
} from 'rxjs';
import {
  patchState,
  signalStore,
  withComputed,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';

import {
  PanelEventsApi,
  PanelMessage,
} from './panel-events.api';

export interface PanelSignalState {
  readonly panelId: string | null;
  readonly messages: readonly PanelMessage[];
  readonly status: 'idle' | 'listening' | 'error';
}

const initialState: PanelSignalState = {
  panelId: null,
  messages: [],
  status: 'idle',
};

export const PanelSignalStore = signalStore(
  withState<PanelSignalState>(initialState),

  withComputed(({ messages }) => ({
    messageCount: computed(() => messages().length),
  })),

  withMethods((store, api = inject(PanelEventsApi)) => {
    let subscription: Subscription | null = null;
    let generation = 0;
    let disposed = false;

    const disconnect = (): void => {
      subscription?.unsubscribe();
      subscription = null;
    };

    return {
      connect(panelId: string): void {
        if (disposed) return;

        // Vô hiệu hóa callbacks của lượt kết nối trước.
        const mine = ++generation;
        disconnect();

        patchState(store, {
          panelId,
          messages: [],
          status: 'listening',
        });

        subscription = api.eventsFor(panelId).subscribe({
          next: (event) => {
            if (
              disposed
              || generation !== mine
              || store.panelId() !== panelId
              || event.panelId !== panelId
            ) {
              return;
            }

            patchState(store, (state) => ({
              messages: [...state.messages, event],
            }));
          },

          error: () => {
            if (
              !disposed
              && generation === mine
              && store.panelId() === panelId
            ) {
              patchState(store, {
                status: 'error',
              });
            }
          },
        });
      },

      disconnect(): void {
        generation++;
        disconnect();
        patchState(store, initialState);
      },

      release(): void {
        if (disposed) return;
        disposed = true;
        generation++;
        disconnect();
      },
    };
  }),

  withHooks({
    onDestroy(store) {
      store.release();
    },
  })
);
~~~

**Giải thích thiết kế:**

- `withState` giữ dữ liệu mutable theo từng instance; `withComputed` tính `messageCount` từ state, không subscribe HTTP.
- `connect` mở **một subscription** mới, dọn cái trước khi đổi panel ID.
- `generation` và `panelId` guard trước mỗi `patchState` để bỏ event không thuộc kết nối hiện hành.
- `disconnect` chủ động ngắt kết nối ngay cả khi store vẫn sống (ví dụ panel tạm ẩn).
- `onDestroy` giải phóng subscription cuối khi DI owner bị hủy.
- `PanelEventsApi` có thể dùng chung ở root mà không bắt component đóng WebSocket root của consumer khác.

Vì store không tự cần kết nối lúc tạo, ví dụ chủ động để `connect` là command. Nếu một store luôn phải subscribe ngay khi được inject, có thể chuyển setup sang `withHooks.onInit`, nhưng khi đó cần đủ identity đầu vào tại thời điểm khởi tạo. **Không dùng onInit để đoán panel ID chưa được parent cung cấp.**

### 4.3. Không nhầm “unsubscribe” với “gateway hoàn toàn đóng”

~~~text
Gateway root có một nguồn sự kiện dùng chung.
  Panel A subscribe -> 1 consumer
  Panel B subscribe -> 2 consumers
  Panel A disconnect -> 1 consumer
  Panel B vẫn tiếp tục nhận event.

Nếu gateway giữ WebSocket singleton:
  destroy A không có nghĩa socket được close.
  Gateway/connection manager quyết định thời điểm close.
~~~

Khi kiểm thử, đếm **active consumer subscriptions** ở gateway. Nếu cần test socket thực sự đóng khi hết consumer, đó là test riêng cho gateway ownership và `shareReplay/refCount` policy.

## 5. Component provider: mỗi fixture có một store riêng

~~~typescript
// panel-host.component.ts
import {
  Component,
  inject,
} from '@angular/core';

import { PanelSignalStore } from './panel-signal.store';

@Component({
  selector: 'app-panel-host',
  standalone: true,
  providers: [PanelSignalStore],
  template: `
    <p data-testid="count">{{ store.messageCount() }}</p>
    <p data-testid="status">{{ store.status() }}</p>
  `,
})
export class PanelHostComponent {
  readonly store = inject(PanelSignalStore);
}
~~~

`providers:[PanelSignalStore]` tạo **một instance trong injector của mỗi host component** khi store được inject. Hai lần `TestBed.createComponent(PanelHostComponent)` tạo hai component injectors, nên hai stores khác nhau. Nếu component có child inject cùng token nhưng child **không provide lại**, child nhận chính instance của host (trừ khi có injector khác override).

### 5.1. Cách lấy instance thật từ fixture

~~~typescript
const fixture = TestBed.createComponent(PanelHostComponent);
fixture.detectChanges();

const fromComponent = fixture.componentInstance.store;
const fromElementInjector = fixture.debugElement.injector.get(
  PanelSignalStore
);

expect(fromElementInjector).toBe(fromComponent);
~~~

**Đừng mặc định dùng `TestBed.inject(PanelSignalStore)` trong test này.** Nếu token **chỉ** được provide tại component, root TestBed injector có thể không có nó; nếu token cũng được provide tại root, `TestBed.inject` có thể trả **instance khác**. Để test local state, lấy `fixture.componentInstance.store` hoặc `fixture.debugElement.injector.get(...)`.

## 6. Một fake gateway có thể đo subscription và teardown

Chúng ta dùng `Subject` làm bus và bọc nó trong `Observable` với teardown callback đếm số consumer thực sự active. Nó giúp test **identity + lifecycle**, không cần mở WebSocket hay dùng timer thật.

~~~typescript
// panel-test-helpers.ts
import {
  Observable,
  Subject,
} from 'rxjs';
import {
  PanelEventsApi,
  PanelMessage,
} from './panel-events.api';

export class FakePanelEventsApi implements PanelEventsApi {
  private readonly bus = new Subject<PanelMessage>();

  activeSubscriptions = 0;
  totalSubscriptions = 0;
  totalTeardowns = 0;

  eventsFor(panelId: string): Observable<PanelMessage> {
    return new Observable<PanelMessage>((observer) => {
      this.activeSubscriptions++;
      this.totalSubscriptions++;

      const sub = this.bus.subscribe({
        next: (message) => {
          if (message.panelId === panelId) {
            observer.next(message);
          }
        },
        error: (error) => observer.error(error),
        complete: () => observer.complete(),
      });

      return () => {
        sub.unsubscribe();
        this.activeSubscriptions--;
        this.totalTeardowns++;
      };
    });
  }

  emit(message: PanelMessage): void {
    this.bus.next(message);
  }

  complete(): void {
    this.bus.complete();
  }
}
~~~

Mỗi lần `eventsFor` được subscribe, `activeSubscriptions` tăng; unsubscribe/complete/error sẽ gọi teardown và giảm. `totalSubscriptions` giúp phát hiện đăng ký trùng; `totalTeardowns` giúp xác nhận cleanup được gọi.

**Giới hạn:** fake này đo **subscription từ từng panel**; nó không chứng minh backend đã dừng hoặc WebSocket singleton đã đóng. Vì test thuần đồng bộ, có thể assert ngay sau `connect()`/`fixture.destroy()` mà không đợi `setTimeout`.

## 7. Test SignalStore ở component scope: hai fixtures, hai instances

Mỗi `PanelHostComponent` đã khai báo `providers:[PanelSignalStore]`, trong khi fake gateway được provide tại TestBed root. Tạo hai fixtures sẽ tạo **hai local stores**, cùng dùng **một fake gateway** để đo subscription.

~~~typescript
// panel-signal.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { PanelEventsApi } from './panel-events.api';
import { PanelSignalStore } from './panel-signal.store';
import { PanelHostComponent } from './panel-host.component';
import { FakePanelEventsApi } from './panel-test-helpers';

describe('PanelSignalStore component scope', () => {
  let api: FakePanelEventsApi;

  beforeEach(() => {
    api = new FakePanelEventsApi();
    TestBed.configureTestingModule({
      imports: [PanelHostComponent],
      providers: [
        { provide: PanelEventsApi, useValue: api },
      ],
    });
  });

  it('hai fixtures sở hữu hai store instances', () => {
    const a = TestBed.createComponent(PanelHostComponent);
    const b = TestBed.createComponent(PanelHostComponent);

    const storeA = a.componentInstance.store;
    const storeB = b.componentInstance.store;

    expect(storeA).not.toBe(storeB);
    expect(
      a.debugElement.injector.get(PanelSignalStore)
    ).toBe(storeA);
    expect(
      b.debugElement.injector.get(PanelSignalStore)
    ).toBe(storeB);

    expect(storeA.status()).toBe('idle');
    expect(storeB.status()).toBe('idle');

    a.destroy();
    b.destroy();
  });

  it('destroy A không đóng subscription của B', () => {
    const a = TestBed.createComponent(PanelHostComponent);
    const b = TestBed.createComponent(PanelHostComponent);
    a.detectChanges();
    b.detectChanges();

    const storeA = a.componentInstance.store;
    const storeB = b.componentInstance.store;

    storeA.connect('A');
    storeB.connect('B');

    expect(api.activeSubscriptions).toBe(2);

    api.emit({ panelId: 'A', id: 'a1', text: 'A cập nhật' });
    api.emit({ panelId: 'B', id: 'b1', text: 'B cập nhật' });

    expect(storeA.messageCount()).toBe(1);
    expect(storeB.messageCount()).toBe(1);

    a.destroy();

    expect(api.activeSubscriptions).toBe(1);
    expect(api.totalTeardowns).toBe(1);

    api.emit({ panelId: 'B', id: 'b2', text: 'B vẫn sống' });
    expect(storeB.messageCount()).toBe(2);

    b.destroy();

    expect(api.activeSubscriptions).toBe(0);
    expect(api.totalTeardowns).toBe(2);
  });

  it('connect lại dọn lượt trước và chỉ giữ một subscription', () => {
    const fixture = TestBed.createComponent(PanelHostComponent);
    const store = fixture.componentInstance.store;

    store.connect('A');
    expect(api.activeSubscriptions).toBe(1);

    store.connect('B');
    expect(api.activeSubscriptions).toBe(1);
    expect(api.totalSubscriptions).toBe(2);
    expect(api.totalTeardowns).toBe(1);
    expect(store.messages()).toEqual([]);

    api.emit({ panelId: 'A', id: 'lateA', text: 'Tin cũ' });
    expect(store.messages()).toEqual([]);

    api.emit({ panelId: 'B', id: 'b', text: 'Tin mới' });
    expect(store.messageCount()).toBe(1);

    fixture.destroy();
    expect(api.activeSubscriptions).toBe(0);
  });

  it('disconnect dọn resource khi component chưa bị destroy', () => {
    const fixture = TestBed.createComponent(PanelHostComponent);
    const store = fixture.componentInstance.store;

    store.connect('A');
    store.disconnect();

    expect(api.activeSubscriptions).toBe(0);
    expect(store.status()).toBe('idle');
    expect(store.messages()).toEqual([]);

    store.connect('B');
    expect(api.activeSubscriptions).toBe(1);

    fixture.destroy();
    expect(api.activeSubscriptions).toBe(0);
  });
});
~~~

**Các assertions có vai trò khác nhau:** `toBe/not.toBe` đo **instance identity**; `messageCount()` đo logic; `activeSubscriptions` đo **resource lifecycle**. Test chỉ khẳng định số message đúng mà không đo subscription chưa chứng minh không có leak.

### 7.1. Vì sao không nên lấy local store bằng TestBed.inject?

~~~typescript
// KHÔNG dùng để lấy store cục bộ của PanelHostComponent:
const wrong = TestBed.inject(PanelSignalStore);

// ĐÚNG:
const fixture = TestBed.createComponent(PanelHostComponent);
const local = fixture.componentInstance.store;
const alsoLocal = fixture.debugElement.injector.get(PanelSignalStore);
expect(local).toBe(alsoLocal);
~~~

Với cấu hình chỉ có provider trên component, `TestBed.inject(PanelSignalStore)` có thể báo không có provider ở root TestBed. Nếu nơi khác cũng provide token này ở root, `TestBed.inject` có thể trả **instance root khác**, làm test nhầm phạm vi.

## 8. SignalStore onInit/onDestroy: test hook chạy đúng một lần

Một SignalStore có thể cài `withHooks` để tự setup resource khi DI tạo instance. Thay vì dùng socket thật, hãy inject một probe để đo số lần chạy hook.

~~~typescript
// hook-probe-signal.store.ts
import { Injectable, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withHooks,
  withState,
} from '@ngrx/signals';

@Injectable()
export class SignalHookProbe {
  initCount = 0;
  destroyCount = 0;
}

export const HookedSignalStore = signalStore(
  withState({ ready: false }),
  withHooks((store) => {
    const probe = inject(SignalHookProbe);

    return {
      onInit() {
        probe.initCount += 1;
        patchState(store, { ready: true });
      },
      onDestroy() {
        probe.destroyCount += 1;
      },
    };
  })
);
~~~

~~~typescript
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';

@Component({
  standalone: true,
  template: '',
  providers: [HookedSignalStore],
})
class HookedHost {
  readonly store = inject(HookedSignalStore);
}

it('một instance chỉ init một lần, destroy theo host', () => {
  TestBed.configureTestingModule({
    imports: [HookedHost],
    providers: [SignalHookProbe],
  });

  const probe = TestBed.inject(SignalHookProbe);
  expect(probe.initCount).toBe(0);

  const a = TestBed.createComponent(HookedHost);
  const b = TestBed.createComponent(HookedHost);

  expect(a.componentInstance.store.ready()).toBeTrue();
  expect(b.componentInstance.store.ready()).toBeTrue();
  expect(probe.initCount).toBe(2);

  const sameA = a.debugElement.injector.get(HookedSignalStore);
  expect(sameA).toBe(a.componentInstance.store);
  expect(probe.initCount).toBe(2);

  a.destroy();
  expect(probe.destroyCount).toBe(1);

  b.destroy();
  expect(probe.destroyCount).toBe(2);
});
~~~

**Điểm tinh tế:** khai báo `providers` không tự bảo đảm code của store chạy ngay nếu chẳng ai inject token đó. Test trên có `readonly store = inject(...)` ở host, nên việc tạo fixture thực sự khởi tạo store. Test một host không inject store sẽ không có lý do kỳ vọng `onInit` chạy.

## 9. Root SignalStore: chia sẻ identity, không hủy khi đóng consumer

~~~typescript
// root-preferences.store.ts
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';

export const RootPreferencesStore = signalStore(
  { providedIn: 'root' },
  withState({
    density: 'comfortable' as 'comfortable' | 'compact',
  }),
  withMethods((store) => ({
    setDensity(density: 'comfortable' | 'compact'): void {
      patchState(store, { density });
    },
  }))
);
~~~

~~~typescript
@Component({ standalone: true, template: '' })
class PreferencesConsumer {
  readonly preferences = inject(RootPreferencesStore);
}

it('hai consumers root nhận cùng một instance', () => {
  TestBed.configureTestingModule({
    imports: [PreferencesConsumer],
  });

  const a = TestBed.createComponent(PreferencesConsumer);
  const b = TestBed.createComponent(PreferencesConsumer);
  const root = TestBed.inject(RootPreferencesStore);

  expect(a.componentInstance.preferences).toBe(root);
  expect(b.componentInstance.preferences).toBe(root);

  a.componentInstance.preferences.setDensity('compact');
  expect(b.componentInstance.preferences.density())
    .toBe('compact');

  a.destroy();
  // Root store vẫn sống qua một component destroy.
  expect(b.componentInstance.preferences.density())
    .toBe('compact');

  b.destroy();
});
~~~

Một root store có thể được **shadow** bằng provider gần consumer hơn:

~~~typescript
@Component({
  standalone: true,
  providers: [RootPreferencesStore],
  template: '',
})
class LocalPreferencesConsumer {
  readonly preferences = inject(RootPreferencesStore);
}

it('provider trên component tạo local instance khác root', () => {
  TestBed.configureTestingModule({
    imports: [LocalPreferencesConsumer],
  });

  const root = TestBed.inject(RootPreferencesStore);
  root.setDensity('compact');

  const fixture = TestBed.createComponent(
    LocalPreferencesConsumer
  );

  const local = fixture.componentInstance.preferences;
  expect(local).not.toBe(root);
  expect(local.density()).toBe('comfortable');
  expect(root.density()).toBe('compact');

  fixture.destroy();
});
~~~

`providedIn:'root'` không phải một lệnh cấm override. Khi test provider scope, hãy kiểm tra **injector gần nhất**, không suy instance từ tên store.

## 10. Parent-provided store: hai children dùng chung, child destroy không dọn parent

~~~typescript
import { Component, inject, signal } from '@angular/core';

@Component({
  standalone: true,
  selector: 'app-panel-child',
  template: '',
})
class PanelChild {
  readonly store = inject(PanelSignalStore);
}

@Component({
  standalone: true,
  imports: [PanelChild],
  providers: [PanelSignalStore],
  template: `
    @if (showFirst()) {
      <app-panel-child />
    }
    <app-panel-child />
  `,
})
class SharedPanelParent {
  readonly showFirst = signal(true);
  readonly store = inject(PanelSignalStore);
}
~~~

~~~typescript
import { By } from '@angular/platform-browser';

it('hai child chung parent store, destroy child không destroy store', () => {
  const api = new FakePanelEventsApi();

  TestBed.configureTestingModule({
    imports: [SharedPanelParent],
    providers: [{ provide: PanelEventsApi, useValue: api }],
  });

  const fixture = TestBed.createComponent(SharedPanelParent);
  fixture.detectChanges();

  const parentStore = fixture.componentInstance.store;
  const children = fixture.debugElement.queryAll(
    By.directive(PanelChild)
  );

  expect(children.length).toBe(2);
  expect(children[0].injector.get(PanelSignalStore))
    .toBe(parentStore);
  expect(children[1].injector.get(PanelSignalStore))
    .toBe(parentStore);

  parentStore.connect('shared');
  expect(api.activeSubscriptions).toBe(1);

  fixture.componentInstance.showFirst.set(false);
  fixture.detectChanges();

  expect(fixture.debugElement.queryAll(
    By.directive(PanelChild)
  ).length).toBe(1);
  expect(api.activeSubscriptions).toBe(1);

  fixture.destroy();
  expect(api.activeSubscriptions).toBe(0);
});
~~~

Nếu child tự thêm `providers:[PanelSignalStore]`, nó sẽ nhận một instance riêng, và assertions `toBe(parentStore)` thất bại. Dùng parent provider khi các child cần chia sẻ state **trong cùng workflow**, nhưng không muốn kéo UI state lên root toàn app.

## 11. ComponentStore: lifecycle hooks đòi hỏi provider đúng API

`ComponentStore` không phải SignalStore với tên khác. Nó là một class kế thừa `ComponentStore<State>`, chủ yếu expose state bằng Observable selectors, cập nhật qua updater và xử lý stream bằng `effect`.

Hai interface `OnStoreInit` và `OnStateInit` có các phương thức **`ngrxOnStoreInit`** và **`ngrxOnStateInit`**. Khi muốn NgRx gọi chúng trong luồng DI, dùng helper **`provideComponentStore(StoreClass)`** trong providers theo hướng dẫn của phiên bản `@ngrx/component-store` đang cài.

### 11.1. Counter đo callback của ComponentStore

~~~typescript
// component-hook-probe.ts
import { Injectable } from '@angular/core';

@Injectable()
export class ComponentHookProbe {
  storeInitCalls = 0;
  stateInitCalls = 0;
}
~~~

### 11.2. ComponentStore đầy đủ: state, updater và effect

~~~typescript
// board-component.store.ts
import { Injectable, inject } from '@angular/core';
import {
  ComponentStore,
  OnStateInit,
  OnStoreInit,
} from '@ngrx/component-store';
import {
  EMPTY,
  catchError,
  switchMap,
  tap,
} from 'rxjs';

import {
  PanelEventsApi,
  PanelMessage,
} from './panel-events.api';
import { ComponentHookProbe } from './component-hook-probe';

interface BoardState {
  readonly panelId: string | null;
  readonly messages: readonly PanelMessage[];
  readonly status: 'idle' | 'listening' | 'error';
}

const initialBoard: BoardState = {
  panelId: null,
  messages: [],
  status: 'idle',
};

@Injectable()
export class BoardComponentStore
  extends ComponentStore<BoardState>
  implements OnStoreInit, OnStateInit {

  private readonly api = inject(PanelEventsApi);
  private readonly probe = inject(ComponentHookProbe);

  readonly messages$ = this.select((s) => s.messages);
  readonly messageCount$ = this.select((s) => s.messages.length);
  readonly status$ = this.select((s) => s.status);

  constructor() {
    super(initialBoard);
  }

  ngrxOnStoreInit(): void {
    this.probe.storeInitCalls++;
  }

  ngrxOnStateInit(): void {
    this.probe.stateInitCalls++;
  }

  private readonly receive = this.updater(
    (state, message: PanelMessage): BoardState => {
      if (state.panelId !== message.panelId) {
        return state; // Message thuộc stream/panel cũ.
      }

      return {
        ...state,
        messages: [...state.messages, message],
      };
    }
  );

  // Mỗi lần trigger mới thì switchMap dọn inner trước.
  readonly connect = this.effect<string>((panelIds$) =>
    panelIds$.pipe(
      switchMap((panelId) => {
        this.patchState({
          panelId,
          messages: [],
          status: 'listening',
        });

        return this.api.eventsFor(panelId).pipe(
          tap((message) => this.receive(message)),
          catchError(() => {
            this.patchState({ status: 'error' });
            // Lỗi một inner không chấm dứt effect outer.
            return EMPTY;
          })
        );
      })
    )
  );

  readonly reset = this.updater(
    (_state): BoardState => ({ ...initialBoard })
  );
}
~~~

**Giải nghĩa:**

- `super(initialBoard)` thiết lập state của instance.
- Selectors `messageCount$`/`status$` là streams; test cần subscribe để quan sát.
- `receive` là một updater, không thực hiện subscribe hay side effect.
- `connect` là ComponentStore `effect`: trigger nhận một `panelId`, mở inner stream tương ứng.
- `switchMap` hủy inner A khi trigger panel B; `catchError` bên trong tránh error một inner giết luôn effect outer.
- Những subscriptions do ComponentStore effect quản lý gắn với vòng đời ComponentStore. Khi DI owner destroy instance, `ComponentStore.ngOnDestroy` dọn effect subscriptions.
- `ngrxOnStoreInit`/`ngrxOnStateInit` chỉ đếm hooks để test. **Không gọi thủ công** các phương thức này từ component/test nhằm “giả lập” DI.

### 11.3. Provider dùng lifecycle hooks

~~~typescript
// board-component-host.component.ts
import { Component, inject } from '@angular/core';
import { provideComponentStore } from '@ngrx/component-store';
import { BoardComponentStore } from './board-component.store';

@Component({
  selector: 'app-board-component-host',
  standalone: true,
  providers: [provideComponentStore(BoardComponentStore)],
  template: `
    <p>Bảng nhiệm vụ.</p>
  `,
})
export class BoardComponentHost {
  readonly store = inject(BoardComponentStore);
}
~~~

**Bẫy:** nếu thay `providers:[provideComponentStore(BoardComponentStore)]` thành `providers:[BoardComponentStore]`, class vẫn có thể được inject và updater/effect vẫn hoạt động; nhưng NgRx **không đảm bảo gọi** `ngrxOnStoreInit/ngrxOnStateInit` theo lifecycle factory mà helper cung cấp. Đó là lỗi cấu hình mà một test chỉ gọi updater có thể bỏ sót.

## 12. Test provider hooks của ComponentStore: helper so với provider trực tiếp

~~~typescript
// board-component.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { BoardComponentStore } from './board-component.store';
import { BoardComponentHost } from './board-component-host.component';
import { ComponentHookProbe } from './component-hook-probe';
import { PanelEventsApi } from './panel-events.api';
import { FakePanelEventsApi } from './panel-test-helpers';

describe('ComponentStore hooks / provider scope', () => {
  let fakeApi: FakePanelEventsApi;
  let probe: ComponentHookProbe;

  beforeEach(() => {
    fakeApi = new FakePanelEventsApi();
    TestBed.configureTestingModule({
      imports: [BoardComponentHost],
      providers: [
        ComponentHookProbe,
        { provide: PanelEventsApi, useValue: fakeApi },
      ],
    });

    probe = TestBed.inject(ComponentHookProbe);
  });

  it('provideComponentStore gọi hook mỗi instance một lần', () => {
    expect(probe.storeInitCalls).toBe(0);
    expect(probe.stateInitCalls).toBe(0);

    const a = TestBed.createComponent(BoardComponentHost);
    const b = TestBed.createComponent(BoardComponentHost);

    const storeA = a.componentInstance.store;
    const storeB = b.componentInstance.store;

    expect(storeA).not.toBe(storeB);
    expect(probe.storeInitCalls).toBe(2);
    expect(probe.stateInitCalls).toBe(2);

    expect(a.debugElement.injector.get(BoardComponentStore))
      .toBe(storeA);

    a.destroy();
    b.destroy();
  });
});
~~~

Một phiên bản NgRx có thể có chi tiết implementation về thời điểm callback `ngrxOnStateInit` so với việc tạo selector; hãy đối chiếu API phiên bản cài. Test này cố ý gọi `super(initialState)` nên state có ngay khi store được khởi tạo. Nếu dùng ComponentStore không có initial state rồi gọi `setState` sau, thời điểm `OnStateInit` sẽ gắn với state initialization, không phải mặc định lúc constructor.

### 12.1. Provider thường không thay thế provideComponentStore lifecycle integration

~~~typescript
import { Component, inject } from '@angular/core';

@Component({
  standalone: true,
  providers: [BoardComponentStore], // CỐ Ý khác helper.
  template: '',
})
class PlainBoardHost {
  readonly store = inject(BoardComponentStore);
}

it('provider class thường không chạy NgRx init hooks', () => {
  const api = new FakePanelEventsApi();

  TestBed.configureTestingModule({
    imports: [PlainBoardHost],
    providers: [
      ComponentHookProbe,
      { provide: PanelEventsApi, useValue: api },
    ],
  });

  const probe = TestBed.inject(ComponentHookProbe);
  const fixture = TestBed.createComponent(PlainBoardHost);

  expect(fixture.componentInstance.store).toBeTruthy();

  // Không dùng provideComponentStore:
  expect(probe.storeInitCalls).toBe(0);
  expect(probe.stateInitCalls).toBe(0);

  fixture.destroy();
});
~~~

Hai test nên ở **hai `describe`/TestBed configurations độc lập**; đừng cấu hình lại TestBed sau khi đã tạo fixture của suite trước. Bản thân `ComponentStore` vẫn có cơ chế `ngOnDestroy` khi DI hủy; khác biệt ở đây là **hooks NgRx OnStoreInit/OnStateInit**, không có nghĩa provider class thường không bao giờ dọn resource.

### 12.2. Không inject store từ root nếu đang test hooks component

~~~typescript
// KHÔNG làm thế này để test local provider:
const store = TestBed.inject(BoardComponentStore);

// ĐÚNG khi provider được khai báo trên BoardComponentHost:
const fixture = TestBed.createComponent(BoardComponentHost);
const store = fixture.componentInstance.store;
expect(store).toBe(
  fixture.debugElement.injector.get(BoardComponentStore)
);
~~~

Nếu TestBed đồng thời cung cấp một `BoardComponentStore` ở root, `TestBed.inject` tạo **instance thứ ba** ngoài hai component stores và làm count hooks/active subscriptions khó hiểu. Trong test lifecycle, chỉ provide root các dependencies dùng chung, không tự động provide chính store local một lần nữa.

## 13. Test ComponentStore effect: mỗi instance tự dọn RxJS inner

Như SignalStore, `BoardComponentStore` dùng fake gateway từ mục 6. Nhưng thay vì đọc `messageCount()`, ta subscribe `messageCount$` và quan sát emission.

~~~typescript
it('A và B độc lập, destroy A chỉ dọn stream A', () => {
  const a = TestBed.createComponent(BoardComponentHost);
  const b = TestBed.createComponent(BoardComponentHost);

  const storeA = a.componentInstance.store;
  const storeB = b.componentInstance.store;

  const seenA: number[] = [];
  const seenB: number[] = [];

  const subA = storeA.messageCount$.subscribe(
    (value) => seenA.push(value)
  );
  const subB = storeB.messageCount$.subscribe(
    (value) => seenB.push(value)
  );

  storeA.connect('A');
  storeB.connect('B');

  expect(fakeApi.activeSubscriptions).toBe(2);

  fakeApi.emit({ panelId: 'A', id: 'a1', text: 'Tin A' });
  fakeApi.emit({ panelId: 'B', id: 'b1', text: 'Tin B' });

  expect(seenA[seenA.length - 1]).toBe(1);
  expect(seenB[seenB.length - 1]).toBe(1);

  a.destroy();

  expect(fakeApi.activeSubscriptions).toBe(1);

  fakeApi.emit({ panelId: 'B', id: 'b2', text: 'Tin B 2' });
  expect(seenB[seenB.length - 1]).toBe(2);

  subA.unsubscribe();
  subB.unsubscribe();

  b.destroy();
  expect(fakeApi.activeSubscriptions).toBe(0);
});
~~~

**Chọn assertion chính:** `fakeApi.activeSubscriptions` trước/sau `fixture.destroy` chứng minh effect inner được dọn. `messageCount$` xác nhận event processing của instance đúng, nhưng nếu chỉ kiểm tra mảng `seenB`, một subscription A bị leak có thể bị bỏ sót.

### 13.1. Trigger effect hai lần: switchMap phải hủy lượt cũ

~~~typescript
it('connect A rồi B trên cùng ComponentStore không nhân đôi inner', () => {
  const fixture = TestBed.createComponent(BoardComponentHost);
  const store = fixture.componentInstance.store;

  store.connect('A');
  expect(fakeApi.activeSubscriptions).toBe(1);

  store.connect('B');

  expect(fakeApi.activeSubscriptions).toBe(1);
  expect(fakeApi.totalSubscriptions).toBe(2);
  expect(fakeApi.totalTeardowns).toBe(1);

  fixture.destroy();
  expect(fakeApi.activeSubscriptions).toBe(0);
});
~~~

### 13.2. ComponentStore updater không cần subscribe API

~~~typescript
const seen: number[] = [];
const sub = store.messageCount$.subscribe(
  (value) => seen.push(value)
);

// Gọi updater có thể quan sát thông qua selector$.
store.reset();
expect(seen[seen.length - 1]).toBe(0);
sub.unsubscribe();
~~~

Đoạn này giả định `store` đã inject và có state hợp lệ trong context test. Không dùng `setTimeout` để “chờ” một updater cơ bản nếu operator pipeline không debounce/asynchronous; khi selector dùng `{debounce:true}` hoặc async scheduler, cần test thích hợp.

### 13.3. Đúng provider mà sai effect vẫn leak

Ngay cả component-scoped store có thể mở resource ngoài cơ chế effect (ví dụ gọi `new WebSocket` trong method rồi quên đóng). Test dùng `ComponentStore.effect` auto-cleanup **không bảo vệ** các resources không được gắn vào effect subscription tree. Với timer/listener/third-party library, owner phải dispose rõ bằng `ngOnDestroy` hoặc service/resource manager. Nếu override `ngOnDestroy` trong subclass ComponentStore, phải bảo đảm cleanup của base class vẫn chạy — không bỏ qua `super.ngOnDestroy()`.

## 14. HttpTestingController: kiểm tra request thuộc đúng store và lúc hủy

Marble tests chỉ chứng minh semantics của RxJS operators; Angular `HttpTestingController` giúp quan sát khi nào `HttpClient` tạo request, khi nào request bị unsubscribe và component nào chịu trách nhiệm teardown.

### 14.1. Adapter HTTP nhỏ cho cùng PanelEventsApi

~~~typescript
// http-panel-events.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  PanelEventsApi,
  PanelMessage,
} from './panel-events.api';

@Injectable()
export class HttpPanelEventsApi implements PanelEventsApi {
  private readonly http = inject(HttpClient);

  eventsFor(panelId: string): Observable<PanelMessage> {
    return this.http.get<PanelMessage>(
      '/api/panels/' + encodeURIComponent(panelId) + '/latest'
    );
  }
}
~~~

Adapter này trả **một HTTP GET hữu hạn** cho mục đích kiểm thử, khác gateway WebSocket có stream dài hạn. Production phải xác minh scope, quyền, dữ liệu response và policy lỗi ở service/store. `HttpClient.get<T>` chỉ mô tả kiểu TypeScript, không tự validate JSON lúc chạy.

### 14.2. SignalStore cancel GET A khi connect B, cancel B khi destroy

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

it('SignalStore địa phương cancel đúng hai lượt GET', () => {
  TestBed.configureTestingModule({
    imports: [PanelHostComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      HttpPanelEventsApi,
      {
        provide: PanelEventsApi,
        useExisting: HttpPanelEventsApi,
      },
    ],
  });

  const fixture = TestBed.createComponent(PanelHostComponent);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.connect('A');
  const reqA = http.expectOne('/api/panels/A/latest');

  store.connect('B');
  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne('/api/panels/B/latest');
  expect(reqB.cancelled).toBeFalse();

  fixture.destroy();
  expect(reqB.cancelled).toBeTrue();

  http.verify({ ignoreCancelled: true });
});
~~~

- `reqA.cancelled` sau `connect('B')` chứng minh **lượt request A đã mất consumer** do store thay ID.
- `reqB.cancelled` sau `fixture.destroy()` chứng minh **component-provided store** đã teardown request đang pending.
- Test này **không** kết luận backend chưa nhận request A/B. Với PATCH/POST đã gửi, unsubscribe phía client **không phải rollback**.

### 14.3. ComponentStore effect cũng phải dọn pending HTTP

~~~typescript
it('ComponentStore effect cancel A khi switchMap và B khi destroy', () => {
  TestBed.configureTestingModule({
    imports: [BoardComponentHost],
    providers: [
      ComponentHookProbe,
      provideHttpClient(),
      provideHttpClientTesting(),
      HttpPanelEventsApi,
      {
        provide: PanelEventsApi,
        useExisting: HttpPanelEventsApi,
      },
    ],
  });

  const fixture = TestBed.createComponent(BoardComponentHost);
  const store = fixture.componentInstance.store;
  const http = TestBed.inject(HttpTestingController);

  store.connect('A');
  const reqA = http.expectOne('/api/panels/A/latest');

  store.connect('B');
  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne('/api/panels/B/latest');
  fixture.destroy();

  expect(reqB.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
~~~

Không nhầm nguồn hủy: với A, `switchMap` unsubscribe vì ID thay; với B, DI destroy của ComponentStore dọn effect. Hai tình huống phải được test vì ứng dụng có thể gặp cả hai.

### 14.4. Hai fixtures tạo hai HTTP requests độc lập

~~~typescript
it('destroy A không cancel GET B ở fixture khác', () => {
  // Suite này dùng providers HTTP như mục 14.2.
  const a = TestBed.createComponent(PanelHostComponent);
  const b = TestBed.createComponent(PanelHostComponent);
  const http = TestBed.inject(HttpTestingController);

  a.componentInstance.store.connect('A');
  b.componentInstance.store.connect('B');

  const reqA = http.expectOne('/api/panels/A/latest');
  const reqB = http.expectOne('/api/panels/B/latest');

  a.destroy();

  expect(reqA.cancelled).toBeTrue();
  expect(reqB.cancelled).toBeFalse();

  reqB.flush({ panelId: 'B', id: 'b1', text: 'B vẫn nhận' });
  expect(b.componentInstance.store.messageCount()).toBe(1);

  b.destroy();
  http.verify({ ignoreCancelled: true });
});
~~~

**Phạm vi test:** hai stores riêng có thể dùng chung một `HttpTestingController` do TestBed root cung cấp. Điều đó không làm hai requests hay lifecycle của hai component trở thành một.

## 15. Mock đúng injector: fake API khác fake store

Có hai mục tiêu test:

- **Test store thật:** giữ store thật, thay `PanelEventsApi` bằng fake; assert state và subscriptions.
- **Test component consumer:** có thể thay store bằng fake API surface; assert template/click hoạt động, nhưng **không** lấy test đó làm bằng chứng lifecycle của store thật.

Đối với bài này, ta ưu tiên fake dependency để mọi hook/updater/effect của store **thật** vẫn chạy.

### 15.1. Root fake được local store dùng nếu không bị shadow

~~~typescript
const fakeApi = new FakePanelEventsApi();

TestBed.configureTestingModule({
  imports: [PanelHostComponent],
  providers: [
    { provide: PanelEventsApi, useValue: fakeApi },
  ],
});

const fixture = TestBed.createComponent(PanelHostComponent);
fixture.componentInstance.store.connect('A');

expect(fakeApi.activeSubscriptions).toBe(1);
fixture.destroy();
~~~

`PanelHostComponent` provide `PanelSignalStore` nhưng không provide gateway, nên Angular đi lên ancestor injector để tìm fake `PanelEventsApi` trong TestBed.

### 15.2. Override component provider khi cần fake tại component scope

~~~typescript
const rootFake = new FakePanelEventsApi();
const localFake = new FakePanelEventsApi();

TestBed.configureTestingModule({
  imports: [PanelHostComponent],
  providers: [
    { provide: PanelEventsApi, useValue: rootFake },
  ],
});

TestBed.overrideComponent(PanelHostComponent, {
  set: {
    providers: [
      PanelSignalStore,
      { provide: PanelEventsApi, useValue: localFake },
    ],
  },
});

const fixture = TestBed.createComponent(PanelHostComponent);
fixture.componentInstance.store.connect('A');

expect(localFake.activeSubscriptions).toBe(1);
expect(rootFake.activeSubscriptions).toBe(0);

fixture.destroy();
expect(localFake.activeSubscriptions).toBe(0);
~~~

**Lưu ý:** `overrideComponent(..., {set:{providers:[...]}})` thay toàn bộ providers của component. Khi override, phải cung cấp lại `PanelSignalStore`. Nếu đang test `BoardComponentHost` có ComponentStore lifecycle hooks, giữ `provideComponentStore(BoardComponentStore)` trong mảng, đừng vô tình đổi thành provider class thường.

### 15.3. Thứ tự override và inject

~~~text
1. configureTestingModule(...)
2. overrideProvider(...) / overrideComponent(...)
3. TestBed.createComponent(...) / TestBed.inject(...)
4. Run test assertions
5. fixture.destroy() / http.verify()
~~~

Không override sau khi injector đã khởi tạo rồi mong các stores đang tồn tại tự đổi dependency. Mỗi test nên có TestBed mới hoặc cleanup theo test runner; không tái sử dụng root stores không reset giữa hai ca độc lập.

### 15.4. Test state phải lấy store từ fixture đúng owner

Nếu `TestBed.inject(BoardComponentStore)` là provider root trong test, đó không nhất thiết là store của `BoardComponentHost`. Luôn assert:

~~~typescript
const fixture = TestBed.createComponent(BoardComponentHost);
const store = fixture.componentInstance.store;

expect(store).toBe(
  fixture.debugElement.injector.get(BoardComponentStore)
);
~~~

Đây là **điểm bảo vệ** giúp test không “xanh giả” do inject nhầm một singleton hoàn toàn khác.

## 16. State assertions: SignalStore đọc đồng bộ, ComponentStore subscribe selector

SignalStore:

~~~typescript
const fixture = TestBed.createComponent(PanelHostComponent);
const store = fixture.componentInstance.store;

expect(store.messageCount()).toBe(0);
store.connect('A');

api.emit({ panelId: 'A', id: 'a1', text: 'Tin mới' });

expect(store.messageCount()).toBe(1);
fixture.destroy();
~~~

ComponentStore:

~~~typescript
const fixture = TestBed.createComponent(BoardComponentHost);
const store = fixture.componentInstance.store;

const seen: number[] = [];
const sub = store.messageCount$.subscribe(
  (count) => seen.push(count)
);

store.connect('A');
api.emit({ panelId: 'A', id: 'a1', text: 'Tin mới' });

expect(seen[seen.length - 1]).toBe(1);

sub.unsubscribe();
fixture.destroy();
~~~

`messageCount()` là Signal: gọi hàm để đọc. `messageCount$` là Observable selector: subscribe hoặc dùng Angular `AsyncPipe`. Test dựa vào `setTimeout` để “chờ” một updater không debounce sẽ chậm và không ổn định. Tuy nhiên, nếu selector có `debounce`, effect có timer hoặc DOM cần render, dùng cơ chế thời gian/fixture phù hợp.

### 16.1. Test template không chỉ nhìn state

Một SignalStore có thể đúng nhưng template render sai; `fixture.detectChanges()` hoặc `await fixture.whenStable()` giúp kiểm tra HTML sau khi Signals cập nhật. Một ComponentStore dùng Observable qua `AsyncPipe` cũng cần change detection để test DOM, không chỉ assert `seen`.

### 16.2. Computed/selectors không nên tạo side effect

Đọc một `computed` hoặc selector nhiều lần không nên tạo thêm HTTP/subscription. Nếu `activeSubscriptions` tăng chỉ vì test gọi `store.messageCount()` hoặc subscribe selector thuần, logic đã trộn side effects vào read layer. Test cũng nên phát hiện các bất thường đó.

## 17. Route reuse: param thay đổi nhưng store có thể vẫn là instance cũ

Chuyển từ `/boards/A` sang `/boards/B` không bảo đảm Angular destroy component cũ. Nếu Router reuse instance, `withHooks.onInit` hoặc `ngrxOnStoreInit` sẽ **không tự chạy lại**. Component phải nghe route param và gọi command/effect đổi nguồn.

~~~typescript
// routed-panel.component.ts
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, filter, map } from 'rxjs';

@Component({
  standalone: true,
  providers: [PanelSignalStore],
  template: '',
})
class RoutedPanel {
  private readonly route = inject(ActivatedRoute);
  private readonly destroyRef = inject(DestroyRef);
  readonly store = inject(PanelSignalStore);

  constructor() {
    this.route.paramMap.pipe(
      map((params) => params.get('panelId')),
      filter((id): id is string => id !== null),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((id) => this.store.connect(id));
  }
}
~~~

### 17.1. Test cùng instance qua hai giá trị route

~~~typescript
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  ParamMap,
} from '@angular/router';
import { Subject } from 'rxjs';

it('route A -> B thay nguồn, không tạo store thứ hai', () => {
  const routeParams$ = new Subject<ParamMap>();
  const api = new FakePanelEventsApi();

  TestBed.configureTestingModule({
    imports: [RoutedPanel],
    providers: [
      { provide: PanelEventsApi, useValue: api },
      {
        provide: ActivatedRoute,
        useValue: { paramMap: routeParams$.asObservable() },
      },
    ],
  });

  const fixture = TestBed.createComponent(RoutedPanel);
  const store = fixture.componentInstance.store;

  routeParams$.next(convertToParamMap({ panelId: 'A' }));
  expect(store.panelId()).toBe('A');
  expect(api.activeSubscriptions).toBe(1);

  routeParams$.next(convertToParamMap({ panelId: 'B' }));

  expect(fixture.componentInstance.store).toBe(store);
  expect(store.panelId()).toBe('B');
  expect(api.activeSubscriptions).toBe(1);
  expect(api.totalSubscriptions).toBe(2);
  expect(api.totalTeardowns).toBe(1);

  // Duplicate param không nên mở thêm stream.
  routeParams$.next(convertToParamMap({ panelId: 'B' }));
  expect(api.totalSubscriptions).toBe(2);

  fixture.destroy();

  expect(api.activeSubscriptions).toBe(0);
  routeParams$.next(convertToParamMap({ panelId: 'C' }));
  expect(api.totalSubscriptions).toBe(2);
});
~~~

Test trên xác minh **logic paramMap với component đang sống**. Nếu muốn khẳng định Router thực tế destroy/reuse injector nào, cần test navigation bằng `RouterTestingHarness` với route config của ứng dụng; một fake ParamMap không thay thế integration test router.

### 17.2. Route provider có lifecycle khác component provider

~~~typescript
// Route config minh họa, các class do ứng dụng khai báo.
import { Routes } from '@angular/router';

export const routes: Routes = [
  {
    path: 'boards/:panelId',
    providers: [BoardFeatureService],
    loadComponent: () =>
      import('./board-page.component')
        .then((module) => module.BoardPageComponent),
  },
];
~~~

Một provider trên route nằm ở EnvironmentInjector của route, không nhất thiết bị hủy khi một component child bị destroy hoặc khi chỉ thay tham số cùng route. **Đừng suy route-scoped lifetime từ `fixture.destroy()` của component-scoped test.**

## 18. Root store: logout là chuyển phiên, không phải onDestroy

Nếu root store giữ dữ liệu riêng tư user A và A logout để user B đăng nhập cùng tab, root instance vẫn có thể sống. `onDestroy` của root không được xem là logout handler.

### 18.1. Root SignalStore có command reset phiên

~~~typescript
// session-badges.store.ts
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';

interface SessionScope {
  readonly userId: string;
  readonly tenantId: string;
  readonly epoch: number;
}

interface Badge {
  readonly id: string;
  readonly text: string;
}

interface BadgeState {
  readonly scope: SessionScope | null;
  readonly badges: readonly Badge[];
}

const initialBadgeState: BadgeState = {
  scope: null,
  badges: [],
};

export const SessionBadgesStore = signalStore(
  { providedIn: 'root' },
  withState<BadgeState>(initialBadgeState),

  withMethods((store) => ({
    activate(scope: SessionScope): void {
      patchState(store, { scope, badges: [] });
    },

    receive(scope: SessionScope, badge: Badge): void {
      const current = store.scope();

      if (
        !current
        || current.userId !== scope.userId
        || current.tenantId !== scope.tenantId
        || current.epoch !== scope.epoch
      ) {
        return;
      }

      patchState(store, (state) => ({
        badges: [...state.badges, badge],
      }));
    },

    logout(): void {
      patchState(store, initialBadgeState);
    },
  }))
);
~~~

Auth coordinator chỉ gọi `activate` với scope đã được xác minh. Guard phía client giúp tránh callback cũ commit sai state; backend vẫn phải xác thực quyền. Với root store có subscriptions/cache, logout còn phải unsubscribe hoặc invalidate các nguồn private ngay.

### 18.2. Test logout mà root injector vẫn sống

~~~typescript
it('logout xóa A và bỏ callback A sau khi B login', () => {
  TestBed.configureTestingModule({});

  const store = TestBed.inject(SessionBadgesStore);
  const A = { userId: 'A', tenantId: 'alpha', epoch: 1 };
  const B = { userId: 'B', tenantId: 'beta', epoch: 2 };

  store.activate(A);
  store.receive(A, { id: 'a1', text: 'Private A' });

  expect(store.badges().length).toBe(1);

  store.logout();

  expect(store.scope()).toBeNull();
  expect(store.badges()).toEqual([]);

  store.activate(B);
  store.receive(A, { id: 'lateA', text: 'Stale A' });

  expect(store.badges()).toEqual([]);

  store.receive(B, { id: 'b1', text: 'Private B' });
  expect(store.badges()).toEqual([
    { id: 'b1', text: 'Private B' },
  ]);
});
~~~

Root `ComponentStore` cũng cần một command/Effect theo session để ngừng source và reset state ngay khi logout; `ngOnDestroy` không tự đến lúc này. Test state reset không phải test unsubscribe: nếu có WebSocket root, phải đếm subscription/connection trước và sau logout.

## 19. Callback bất đồng bộ đến muộn: guard operation generation

`HttpClient` và RxJS `switchMap` có thể unsubscribe inner Observable cũ. Nhưng SDK trả Promise, callback ngoài RxJS hoặc transport không tuân thủ cancellation vẫn có thể trả kết quả sau khi context đổi. Cần guard **lượt yêu cầu** trước khi update Signal/ComponentStore.

### 19.1. Mẫu loader nhỏ có identity guard

~~~typescript
import { signal } from '@angular/core';

interface Detail {
  readonly id: string;
  readonly title: string;
}

function createDetailLoader() {
  const scope = signal<string | null>(null);
  const detail = signal<Detail | null>(null);
  let generation = 0;
  let disposed = false;

  return {
    scope: scope.asReadonly(),
    detail: detail.asReadonly(),

    async load(
      nextScope: string,
      fetch: () => Promise<Detail>,
    ): Promise<void> {
      const mine = ++generation;
      scope.set(nextScope);
      detail.set(null);

      const data = await fetch();

      if (
        disposed
        || mine !== generation
        || scope() !== nextScope
      ) {
        return;
      }

      detail.set(data);
    },

    invalidate(): void {
      generation++;
      scope.set(null);
      detail.set(null);
    },

    release(): void {
      disposed = true;
      generation++;
      scope.set(null);
      detail.set(null);
    },
  };
}
~~~

Đây là helper logic đơn giản cho test, **không phải một NgRx Store thứ ba**. Trong SignalStore có thể giữ generation trong `withMethods` closure và gọi release ở `onDestroy`; trong ComponentStore có thể đưa vào effect/facade theo auth scope.

### 19.2. Test B trả trước A và A không được ghi lại state

~~~typescript
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((ok) => { resolve = ok; });
  return { promise, resolve };
}

it('Promise A tới muộn không làm đổi state của B', async () => {
  const loader = createDetailLoader();
  const A = deferred<Detail>();
  const B = deferred<Detail>();

  const pendingA = loader.load('alpha/A', () => A.promise);
  const pendingB = loader.load('beta/B', () => B.promise);

  B.resolve({ id: 'B', title: 'B mới' });
  await pendingB;
  expect(loader.detail()?.id).toBe('B');

  A.resolve({ id: 'A', title: 'A cũ' });
  await pendingA;
  expect(loader.scope()).toBe('beta/B');
  expect(loader.detail()?.title).toBe('B mới');
});

it('release trước khi Promise resolve chặn commit', async () => {
  const loader = createDetailLoader();
  const request = deferred<Detail>();

  const pending = loader.load('alpha/A', () => request.promise);
  loader.release();

  request.resolve({ id: 'A', title: 'Kết quả muộn' });
  await pending;

  expect(loader.scope()).toBeNull();
  expect(loader.detail()).toBeNull();
});
~~~

Không cần `setTimeout`; fake Promise cố tình resolve sai thứ tự. Test này chứng minh guard của helper, **chưa chứng minh** ComponentStore/SignalStore thực sự gọi `release` khi DI destroy. Để kiểm tra wiring, đặt helper trong store thật và thêm test `fixture.destroy()`.

## 20. Tab ẩn, SSR và các lifecycle không đồng nghĩa

- **Tab ẩn:** một thư viện UI có thể giữ component sống; `onDestroy` chưa chạy. Dùng command `disconnect/pause` nếu nghiệp vụ yêu cầu ngừng stream ngay khi ẩn.
- **Parent-child:** child bị hủy không làm parent-provided store bị hủy. Test phải bám đúng owner.
- **Route param:** đổi `:id` không nhất thiết destroy route hoặc component; dùng stream của router để đổi nguồn có chủ đích.
- **Logout:** root injector thường còn sống; phải reset cached/private state và dừng work theo phiên.
- **Promise:** không có cơ chế unsubscribe mặc định; guard generation/session/request identity.
- **SSR:** không mở browser-only `WebSocket`, `window`/DOM timers trong hook init khi render server. Dùng `isPlatformBrowser` và owner đúng.
- **ComponentStore effect:** subscriptions do effect quản lý được dọn theo store lifecycle; tài nguyên tạo *ngoài* effect cần `ngOnDestroy` hoặc resource manager.
- **DestroyRef:** lấy từ root service thuộc root scope không thể tự dừng một consumer component đang bị hủy.

Ví dụ test server platform cho store có browser guard:

~~~typescript
import { PLATFORM_ID } from '@angular/core';

TestBed.configureTestingModule({
  providers: [
    { provide: PLATFORM_ID, useValue: 'server' },
    // Store/browser-service có logic isPlatformBrowser(...)
  ],
});
~~~

Phải assert **không tạo tài nguyên browser** khi server platform; không chỉ assert state idle. Đó là test môi trường độc lập với test provider identity.

## 21. Ma trận chọn provider và loại kiểm thử tương ứng

Chọn provider scope phải bắt đầu từ câu hỏi **“Ai là chủ sở hữu dữ liệu và nguồn sự kiện này?”**, không phải “để root cho tiện”.

| Yêu cầu | Provider được cân nhắc | Test phải chứng minh |
|---|---|---|
| Hai bảng độc lập, mỗi bảng có filter riêng | Mỗi component provide SignalStore/ComponentStore | A !== B; state và teardown độc lập |
| Toolbar và list chia sẻ filter của cùng một panel | Provider trên parent panel | Hai children inject **cùng** store; hủy một child không destroy parent |
| Nhiều route con cùng chia sẻ draft trong workspace | Provider route/feature/parent có lifetime workspace | Di chuyển child không mất draft; destroy owner mới cleanup |
| Preferences toàn app | Root store | Hai consumers cùng instance; hủy consumer không reset root |
| Private session feed toàn app | Root với command reset/logout | Logout dọn data/subscriptions ngay, không đợi root destroy |
| Modal edit mỗi lần mở có draft mới | Modal content provider | Đóng modal thật sự destroy store; mở lại có instance mới |
| Tab giữ DOM khi ẩn nhưng cần pause stream | Panel store + explicit pause/disconnect | Hidden dừng stream dù store còn instance |
| View nhận ID theo route đang reuse | Component store + route param stream | ID đổi → cancel nguồn cũ, cùng instance vẫn có thể tồn tại |
| Server request SSR | Request/feature scope phù hợp | Không chia sẻ private state sai request, không mở browser resource |
| Hai task độc lập gửi HTTP | Two owners hoặc per-entity executor | Request/response A không thay state B |
| One shared WebSocket, nhiều consumers | Root gateway + consumer local stores | Destroy A unsubscribe consumer; gateway B vẫn sống |
| Store không có resource/hook | Provider nơi cần state, không lạm dụng lifecycle | Identity/state đúng; không cần hook rỗng |
| ComponentStore dùng OnStoreInit/OnStateInit | `provideComponentStore` ở owner mong muốn | Hook đúng số lần; không gọi tay |

### 21.1. Một root-provided ComponentStore được kiểm thử ra sao?

Khi ComponentStore cần sống suốt TestBed/root feature, **không dùng BoardComponentHost** đã tự provide store ở component, vì nó sẽ che provider root. Dùng consumer không khai báo store:

~~~typescript
@Component({
  standalone: true,
  template: '',
})
class RootBoardConsumer {
  readonly board = inject(BoardComponentStore);
}
~~~

~~~typescript
it('ComponentStore ở root TestBed chia sẻ qua consumers', () => {
  const api = new FakePanelEventsApi();

  TestBed.configureTestingModule({
    imports: [RootBoardConsumer],
    providers: [
      ComponentHookProbe,
      { provide: PanelEventsApi, useValue: api },
      provideComponentStore(BoardComponentStore),
    ],
  });

  const a = TestBed.createComponent(RootBoardConsumer);
  const b = TestBed.createComponent(RootBoardConsumer);
  const rootStore = TestBed.inject(BoardComponentStore);

  expect(a.componentInstance.board).toBe(rootStore);
  expect(b.componentInstance.board).toBe(rootStore);

  rootStore.connect('shared');
  expect(api.activeSubscriptions).toBe(1);

  a.destroy();
  b.destroy();

  // Root store còn sống sau khi consumers bị hủy.
  expect(api.activeSubscriptions).toBe(1);

  // Trong bài test riêng, reset TestBed để destroy root owner.
  TestBed.resetTestingModule();
  expect(api.activeSubscriptions).toBe(0);
});
~~~

Ở production, root `BoardComponentStore` sống theo application injector. Nếu người dùng logout, **không** gọi `TestBed.resetTestingModule`; phải có một command reset/disconnect theo auth session như mục 18. Test này chỉ minh họa DI lifecycle **của root injector trong môi trường TestBed**.

### 21.2. Đo resource đúng lớp

~~~text
Component store (owner A) ── subscription A ──┐
                                              ├─ Root shared gateway
Component store (owner B) ── subscription B ──┘

Destroy A:
  - subscription A phải teardown;
  - subscription B phải còn;
  - root gateway không bị A close ngoài ý muốn.

Destroy B:
  - subscription B phải teardown;
  - gateway root có thể còn sống theo chính sách của nó.
~~~

Nếu test chỉ đếm `gateway.connected === true`, nó không cho biết subscription A đã leak. Nếu test chỉ đếm `activeSubscriptions===0` sau **cả hai** destroyed, nó có thể bỏ sót lỗi A không teardown đúng thời điểm. Cần assert **ngay sau mỗi destroy**.

## 22. Bài thực hành: bảng nhiệm vụ độc lập, shared toolbar và root preferences

Đây là bài thực hành độc lập, không phụ thuộc backend thực tế. Dùng `PanelSignalStore`, `BoardComponentStore`, `FakePanelEventsApi` và `RootPreferencesStore` ở các mục trước. Một người học có thể dựng TestBed/Jasmine theo code đầy đủ đã trình bày trong bài.

### 22.1. Dữ liệu và giả định

Một gateway root phát các event theo cấu trúc:

~~~typescript
const events = {
  a1: { panelId: 'A', id: 'a1', text: 'A cập nhật 1' },
  b1: { panelId: 'B', id: 'b1', text: 'B cập nhật 1' },
  b2: { panelId: 'B', id: 'b2', text: 'B cập nhật 2' },
  aLate: { panelId: 'A', id: 'a-old', text: 'A cũ' },
};
~~~

**Quy ước:** `FakePanelEventsApi.eventsFor(panelId)` chỉ chuyển event cùng panelId tới subscriber; mỗi subscription tăng `activeSubscriptions` một đơn vị. Khi unsubscribe/complete/error, teardown giảm một đơn vị. Không có WebSocket thật, HTTP thật hoặc tác vụ ngoài các sự kiện được nêu.

### 22.2. Phần A — Hai component SignalStore độc lập

| Mốc | Sự kiện |
|---|---|
| t0 | Tạo PanelHost A và PanelHost B |
| t1 | Store A `connect('A')` |
| t2 | Store B `connect('B')` |
| t3 | Gateway phát a1 và b1 |
| t4 | Hủy fixture A, fixture B còn sống |
| t5 | Gateway phát b2 và aLate |
| t6 | Hủy fixture B |

Trả lời:

1. Có bao nhiêu `PanelSignalStore` instances ở t0?
2. `activeSubscriptions` ở t0, t1, t2, t4, t6 là bao nhiêu?
3. Sau t3, `messageCount()` của A/B là bao nhiêu?
4. Sau t5, `messageCount()` của B là bao nhiêu? A có được nhận aLate không?
5. Có cần đóng root gateway ở t4 không?
6. Dùng `fixture.debugElement.injector.get(PanelSignalStore)` chứng minh điều gì?
7. Nếu cả hai hosts vô tình dùng một root store, assertions nào phải FAIL?

### 22.3. Phần B — Parent-provided SignalStore, children dùng chung

Một parent có hai `PanelChild` và duy nhất **một** `providers:[PanelSignalStore]` ở parent. Parent kết nối `'shared'`; child đầu bị hủy khi một flag ẩn nó. Child thứ hai vẫn hiển thị.

1. `child1.store === child2.store` có đúng không?
2. Có mấy subscription gateway nếu parent chỉ gọi `connect('shared')` một lần?
3. Khi destroy child1, store của parent có tự bị hủy không?
4. Khi destroy parent, `activeSubscriptions` phải là bao nhiêu?
5. Nếu thêm `providers:[PanelSignalStore]` vào từng child, test identity sẽ thay đổi thế nào?

### 22.4. Phần C — ComponentStore với provideComponentStore

Bắt đầu lại với **hai** `BoardComponentHost`, mỗi host dùng:

~~~typescript
providers: [provideComponentStore(BoardComponentStore)]
~~~

Giả định component đều inject store, `super(initialBoard)` cấp state ban đầu và `ComponentHookProbe` của test đang có count 0.

1. Sau khi tạo hai hosts, `storeInitCalls` và `stateInitCalls` là bao nhiêu?
2. Hai host có cùng store instance không?
3. Trigger `storeA.connect('A')` và `storeB.connect('B')`: có bao nhiêu consumer subscriptions?
4. Destroy A: subscription count còn bao nhiêu?
5. Trigger connect B lần nữa khi B còn sống: `switchMap` có tạo hai inner B active không?
6. Nếu thay component provider bằng `[BoardComponentStore]` thường, hai lifecycle hooks NgRx còn được helper gọi không?
7. Nếu một test lấy `TestBed.inject(BoardComponentStore)` thay vì từ fixture, nó đang kiểm tra injector nào?

### 22.5. Phần D — HTTP GET và route reuse

Một `PanelHostComponent` dùng `HttpPanelEventsApi` (mục 14):

| Mốc | Hành động |
|---|---|
| 1 | `store.connect('A')` tạo GET A |
| 2 | `http.expectOne('/api/panels/A/latest')` |
| 3 | `store.connect('B')` tạo GET B |
| 4 | Đọc `reqA.cancelled` |
| 5 | `http.expectOne('/api/panels/B/latest')` |
| 6 | `fixture.destroy()` khi B chưa flush |
| 7 | Đọc `reqB.cancelled` |

1. `reqA.cancelled` ở bước 4 bằng gì?
2. `reqB.cancelled` ở bước 7 bằng gì?
3. Có thể kết luận backend đã rollback một PATCH tương tự không?
4. Nếu route đổi từ A sang B nhưng component được reuse, hook `onInit` có tự chạy lại không?
5. Cần test gì để chứng minh route param B đã thay đúng source trong cùng instance?

### 22.6. Phần E — Root store và phiên người dùng

Root `SessionBadgesStore` có phiên A = `{userId:'A',tenantId:'alpha',epoch:5}`, sau đó logout và B đăng nhập với `{userId:'B',tenantId:'beta',epoch:6}`.

1. Root store có tự destroy ở thời điểm logout không?
2. `badges` thuộc A phải được xử lý thế nào?
3. Callback A mang epoch 5 tới sau B epoch 6 có được `receive` không?
4. Nếu client unsubscribe HTTP GET A, có chứng minh backend chưa xử lý không?
5. Nếu một SDK trả Promise không cancel được, cần guard gì để ngăn A ghi đè B?

### 22.7. Phần F — Viết bộ test giao nộp

Viết ít nhất các test:

- Hai component SignalStores độc lập.
- Destroy A, B vẫn nhận event và resource A được dọn.
- Parent/child shared instance và lifetime theo parent.
- NgRx `provideComponentStore` hooks được gọi đúng một lần mỗi instance.
- NgRx ComponentStore effect `switchMap` dọn inner khi đổi ID/destroy.
- `HttpTestingController` chứng minh cancellation A/B đúng mốc.
- Root logout reset dữ liệu riêng tư dù root injector còn sống.
- Promise A resolve muộn không ghi lại state B.
- Một test âm tính: provider sai scope/hook sai phải khiến test thất bại.

**Tiêu chí đạt:** không chỉ quan sát state cuối, mà phải chỉ rõ **instance identity, active subscriptions, thời điểm cleanup và callback được phép commit**.

## 23. Đáp án tự đối chiếu của bài thực hành

### Phần A — Hai component riêng

| Mốc | Số instances từ hai fixtures | Active subscriptions | Kết quả |
|---|---:|---:|---|
| t0 | 2 | **0** | Stores mới ở trạng thái idle |
| t1 | 2 | **1** | A nghe gateway |
| t2 | 2 | **2** | A và B nghe riêng |
| t3 | 2 | **2** | A.count=1, B.count=1 |
| t4 | A destroyed, B còn 1 | **1** | Teardown A |
| t5 | B còn 1 | **1** | B.count=2; aLate không đến B |
| t6 | Cả hai destroyed | **0** | Teardown B |

Không đóng gateway root ở t4 vì B vẫn là consumer hợp lệ. `fixture.debugElement.injector.get` chứng minh store được lấy từ component injector đúng owner. Nếu store vô tình là root singleton, `storeA!==storeB` và test state isolation/subscription count có thể FAIL.

### Phần B — Parent shared

Hai children inject **cùng một instance** của parent; một lần `connect('shared')` tạo **một subscription**. Hủy child1 không hủy store parent. Hủy parent đưa subscription về **0**. Nếu child tự provide token, identity assertions `childStore===parentStore` sẽ FAIL và có thể có state khác nhau.

### Phần C — ComponentStore

- Sau tạo hai hosts, `storeInitCalls=2` và `stateInitCalls=2` với `provideComponentStore`, mỗi instance một lần.
- Hai component stores là **hai instances**.
- Kết nối A/B tạo **2 active subscriptions**.
- Hủy A còn **1**; B vẫn hoạt động.
- Kích hoạt B thêm lần nữa: `switchMap` dọn inner cũ rồi subscribe inner mới, active count vẫn **1**.
- Plain class provider không thực hiện lifecycle hook integration của `provideComponentStore`; dù class có thể inject và effect hoạt động.
- `TestBed.inject` lấy từ TestBed root injector, **không phải** local component injector khi component tự provide store.

### Phần D — HTTP và route

`reqA.cancelled===true` sau connect B, `reqB.cancelled===true` sau fixture destroy. Client cancellation không rollback mutation backend. Route reuse giữ instance hiện tại; phải lắng nghe `ActivatedRoute.paramMap` và test A→B khiến old subscription teardown, new subscription mở, trong khi identity của store giữ nguyên.

### Phần E — Logout và callback cũ

Root store **không tự destroy** lúc logout. Phải reset `badges` và invalidate private caches/streams theo scope. Callback A epoch5 bị từ chối trong phiên B epoch6. Unsubscribe GET chỉ chứng minh client ngừng theo dõi/hủy transport theo khả năng. Promise cần `generation/requestId` kết hợp `userId/tenantId/sessionEpoch` guard trước khi commit state.

### Tự chấm bài test

Một bộ test đạt khi có thể cố ý đưa vào ba lỗi sau và thấy ít nhất một assertion FAIL:

1. **Chuyển `PanelSignalStore` từ component provider lên root** nhưng vẫn mong hai bảng độc lập.
2. **Bỏ `provideComponentStore`** trong nơi đang dùng `OnStoreInit/OnStateInit`.
3. **Quên unsubscribe inner** khi destroy/đổi route, hoặc cho stale Promise A cập nhật data B.

Test nào chỉ kiểm tra DOM text hoặc số lượng state cuối mà vẫn PASS với cả ba lỗi thì chưa đủ khả năng bảo vệ provider scope.

## 24. Lỗi thường gặp khi test SignalStore và ComponentStore theo provider scope

| Triệu chứng | Nguyên nhân phổ biến | Cách xác nhận và sửa |
|---|---|---|
| Hai panel ảnh hưởng state của nhau | Cùng nhận root store thay vì instance local | Assert `storeA!==storeB` từ hai fixtures |
| Hai children không share selection của parent | Child tự thêm provider shadow parent | Assert child injector trả cùng parent store |
| Hủy A khiến B ngừng nhận event | A đóng shared gateway root thay vì subscription A | Đếm active subscriptions; B vẫn phải còn một |
| Hủy A mà consumer count không giảm | Store sai scope hoặc quên teardown | Assert count ngay sau `a.destroy()` |
| Hủy cả A/B mới thấy count về 0 | Lỗi teardown A bị che bởi cleanup muộn | Assert sau từng lần destroy, không chỉ cuối |
| `TestBed.inject(Store)` khác store của fixture | Test lấy root instance, component tự provide store | Dùng `fixture.componentInstance.store` hoặc element injector |
| Mock API không được store dùng | Provider fake ở injector xa, bị component override | `overrideComponent` đúng providers, kiểm tra fake counter |
| Override provider làm TestBed lỗi | Gọi override sau khi TestBed đã khởi tạo | Override trước `inject/createComponent` |
| ComponentStore hook không chạy | `providers:[StoreClass]` thay vì `provideComponentStore` | Test `ngrxOnStoreInit/ngrxOnStateInit` count |
| ComponentStore hooks chạy nhiều hơn dự kiến | Tạo thêm root provider/fixture hoặc inject thừa | Đếm instances và lấy store từ đúng injector |
| State/updater đúng nhưng effect không chạy | Chưa trigger `store.connect` hoặc thiếu subscription | Test outer trigger và fake gateway activity |
| Effect A giữ listener sau connect B | Dùng `mergeMap` hoặc subscribe không dọn | Dùng `switchMap`/replace subscription và assert count |
| Effect ngừng vĩnh viễn sau một error | `catchError` ở sai tầng | Bắt lỗi trong inner, test event B sau lỗi A |
| Test ComponentStore gọi `messageCount$()` | Nhầm Observable với Signal | Subscribe selector$, không gọi như Signal |
| Test SignalStore dùng `subscribe` trên một number | Nhầm Signal read với Observable | Đọc `messageCount()` trực tiếp |
| Đọc selector làm phát request mới | Trộn side effect vào projector/getter | Tách effect/command, test số subscriptions không tăng khi read |
| Component destroy nhưng HTTP vẫn pending | Store hoặc DestroyRef thuộc root, không phải component | Test `req.cancelled` với `fixture.destroy()` |
| Root store biến mất khi một panel đóng | Root token bị shadow hoặc scope được chọn sai | Assert identity root qua hai consumers |
| Root store giữ dữ liệu user A sau logout | Chờ `onDestroy` mới reset | Test `logout/invalidate` khi root còn sống |
| Route A→B vẫn hiển thị data A | Component được reuse; hook init không chạy lại | Test paramMap phát B và connect B đúng instance |
| Tab hidden nhưng stream vẫn active | Tab không destroy component | Explicit `pause/disconnect` theo visibility |
| Promise A về muộn ghi đè state B | Thiếu generation/scope guard | Deferred Promise B resolve trước A |
| Shared source còn upstream sau consumer unsubscribe | Gateway giữ singleton / `shareReplay` policy | Test gateway owner riêng, không suy từ consumer |
| `ComponentStore.ngOnDestroy` được override mà không gọi super | Base cleanup bị bỏ qua | Gọi `super.ngOnDestroy()` nếu override |
| Browser test PASS nhưng SSR crash | Store init dùng `window/WebSocket` không guard | `PLATFORM_ID='server'` + kiểm tra resource không tạo |
| Unit test PASS nhưng DOM cũ | Chưa detect changes hoặc template đọc state mirror | Component test và `fixture.detectChanges()` |
| HTTP bị cancel nhưng UI tuyên bố server rollback | Nhầm client teardown với business transaction | Backend idempotency/version/status reconciliation |
| Root ComponentStore effect sống sau logout | Root instance chưa destroy | Command reset/disconnect theo auth scope |
| Provider type thay đổi khi refactor nhưng test vẫn PASS | Test chỉ kiểm tra một store hoặc một DOM value | Viết regression tests so scope, hook, teardown |
| Nhiều tests rò state qua nhau | Tái sử dụng root instance/Subject ngoài TestBed reset | Mỗi `beforeEach` tạo fake và owner mới |
| Test chỉ xem `closed===true` | Subscription có thể complete hoặc error tự nhiên | Đo thời điểm teardown và nguyên nhân |
| Dùng ``ngrxOnStoreInit` trong SignalStore | Trộn API của hai packages | SignalStore dùng `withHooks`, ComponentStore dùng hooks với helper |
| Cần share state nhưng provide ở mỗi modal child | Provider quá hẹp | Nâng owner lên modal parent hoặc feature scope |

### 24.1. Quy trình gỡ lỗi theo thứ tự

1. **Liệt kê các injector:** application, route, parent, child, TestBed.
2. **Xác định nơi provide thật:** `providedIn:'root'`, component `providers` hay `provideComponentStore`.
3. **Xác định nơi inject:** test lấy token ở TestBed root hay fixture element injector?
4. **Đếm instances:** hai consumers mong chia sẻ hay độc lập?
5. **Đếm resource sống:** trước connect, sau connect, sau destroy A, sau destroy B.
6. **Xác định hook:** SignalStore `withHooks` hay ComponentStore `OnStoreInit/OnStateInit`?
7. **Kiểm tra command:** route ID đổi, tab hidden, logout có dừng nguồn trước destroy không?
8. **Kiểm tra callback guard:** request ID/tenant/session epoch có chặn response cũ?
9. **Kiểm tra HTTP:** `expectOne/expectNone/cancelled/verify` đúng thời điểm?
10. **Kiểm tra test âm tính:** cố tình làm sai scope/hook, test có fail không?

### 24.2. Không “sửa leak” bằng cách đưa mọi store lên root

Đưa store lên root có thể khiến trạng thái và subscriptions **sống lâu hơn**, làm bộ nhớ còn nặng hơn. Ngược lại, đưa toàn bộ store xuống component lại làm mất state cần chia sẻ khi di chuyển child. **Chọn theo lifetime và ownership thật**, rồi mới chọn kỹ thuật test.

## 25. Checklist trước khi bàn giao bộ test NgRx provider scope

- [ ] Đã phân biệt đúng `@ngrx/signals`, `@ngrx/component-store` và `@ngrx/store`?
- [ ] Store cần independent state hay shared state giữa các consumers?
- [ ] Đã xác định DI owner: component, parent, route/feature hay root?
- [ ] Mỗi test cấu hình `TestBed` độc lập, fake gateway mới và teardown đúng?
- [ ] Test local store lấy qua `fixture.componentInstance.store`/element injector?
- [ ] Không vô tình dùng `TestBed.inject` để test instance cục bộ?
- [ ] Nếu cần shared root store, hai consumers có nhận cùng instance?
- [ ] Nếu root token bị component provider shadow, test có chứng minh instance khác?
- [ ] Hai fixtures độc lập có `storeA!==storeB`?
- [ ] Parent-provided store có `child1.store===child2.store`?
- [ ] Destroy một child không gọi cleanup của parent store ngoài ý muốn?
- [ ] Destroy parent/component đúng owner có cleanup subscription?
- [ ] Test đếm resource ngay sau destroy A, không chờ cả A/B cùng hủy?
- [ ] Fake API đo được `activeSubscriptions/totalSubscriptions/totalTeardowns`?
- [ ] Fake được provide tại injector mà store thực sự resolve?
- [ ] Nếu override component providers, có cung cấp lại đúng store/provider helper?
- [ ] `overrideComponent/overrideProvider` chạy trước khi injector khởi tạo?
- [ ] SignalStore có `withHooks.onInit/onDestroy` được kiểm tra đúng instance?
- [ ] Có biết `onInit` chỉ chạy khi store thực sự được tạo/inject?
- [ ] Với ComponentStore dùng `OnStoreInit/OnStateInit`, có `provideComponentStore`?
- [ ] Test có phát hiện provider class thường làm thiếu NgRx init hooks?
- [ ] Hook count là mỗi instance một lần, không tăng vì inject lại cùng injector?
- [ ] ComponentStore `effect` được test bằng trigger và output state?
- [ ] `switchMap`/teardown có dọn inner A trước khi subscribe B?
- [ ] Error trong inner Effect có không làm outer effect ngừng nhận commands tiếp?
- [ ] Observable selectors của ComponentStore được subscribe đúng cách?
- [ ] Signals của SignalStore được đọc đúng dạng `store.signal()`?
- [ ] Derived selectors/computed không tạo side effect?
- [ ] Có test Angular HTTP với `HttpTestingController` khi store dùng `HttpClient`?
- [ ] `expectOne/expectNone` chứng minh đúng requests tạo từ từng owner?
- [ ] `TestRequest.cancelled` đúng sau khi scope đổi/component destroy?
- [ ] Không đồng nhất client HTTP unsubscribe với backend rollback?
- [ ] Route reuse có test paramMap đổi ngay trong cùng instance?
- [ ] Có phân biệt route EnvironmentInjector và component injector lifecycle?
- [ ] Tab hidden nhưng không destroyed có command pause nếu cần?
- [ ] Root store reset dữ liệu riêng tư ngay khi logout, không đợi onDestroy?
- [ ] Backend authorization vẫn được kiểm tra độc lập với client scope?
- [ ] Promise/callback đến muộn có generation/request ID và session guard?
- [ ] Có test deferred Promise B resolve trước A mà state cuối vẫn là B?
- [ ] SSR test có guard browser-only resource nếu store có timer/socket/DOM?
- [ ] Test có kiểm tra cleanup resources tạo bên ngoài ComponentStore.effect?
- [ ] Nếu override `ngOnDestroy` của ComponentStore, vẫn gọi base cleanup?
- [ ] Test component DOM dùng change detection/stability tương ứng?
- [ ] Có test âm tính: thay local store bằng root → test FAIL?
- [ ] Có test âm tính: bỏ provideComponentStore → hook test FAIL?
- [ ] Có test âm tính: quên unsubscribe/guard stale callback → test FAIL?
- [ ] Đã đối chiếu phiên bản Angular/NgRx/RxJS đang cài trước khi sao chép APIs?

**Kết luận:** Kiểm thử NgRx SignalStore và ComponentStore phải xác nhận **scope, identity và vòng đời thực**, không chỉ giá trị state. SignalStore thường dùng `withHooks` và Signals; ComponentStore dùng class/updater/effect và `provideComponentStore` khi cần lifecycle hooks NgRx. TestBed root injector khác component injector; một fixture bị hủy không tự destroy root store hay store của parent. Fake gateway đo subscription, `HttpTestingController` đo HTTP teardown, và các test route/logout/Promise giúp xác nhận mọi chuyển ngữ cảnh mà instance vẫn sống. **Một bộ test đáng tin cậy nói rõ ai sở hữu store, ai được chia sẻ state, khi nào nguồn phải dừng và callback nào còn quyền ghi dữ liệu.**

## 26. Tài liệu tham khảo

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — SignalStore lifecycle hooks](https://ngrx.io/guide/signals/signal-store#lifecycle-hooks)
- [NgRx — SignalStore API](https://ngrx.io/api/signals)
- [NgRx — ComponentStore](https://ngrx.io/guide/component-store)
- [NgRx — ComponentStore lifecycle](https://ngrx.io/guide/component-store/lifecycle)
- [NgRx — ComponentStore API](https://ngrx.io/api/component-store)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Store testing](https://ngrx.io/guide/store/testing)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [Angular — Dependency injection hierarchy](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [Angular — Dependency injection](https://angular.dev/guide/di)
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed)
- [Angular — Component testing](https://angular.dev/guide/testing/components-basics)
- [Angular — Testing HTTP requests](https://angular.dev/guide/http/testing)
- [Angular — HttpTestingController](https://angular.dev/api/common/http/testing/HttpTestingController)
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — Router testing](https://angular.dev/guide/routing/testing)
- [Angular — RouterTestingHarness](https://angular.dev/api/router/testing/RouterTestingHarness)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — SSR](https://angular.dev/guide/ssr)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [RxJS — Observable](https://rxjs.dev/guide/observable)













