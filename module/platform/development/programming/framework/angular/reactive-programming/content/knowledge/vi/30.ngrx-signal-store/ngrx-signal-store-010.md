# Thiết lập hook khởi tạo, hủy và giải phóng tài nguyên trong NgRx SignalStore

Một màn hình Angular hiển thị thông báo theo thời gian thực có thể dùng NgRx SignalStore để giữ danh sách thông báo và số thông báo chưa đọc. Khi màn hình được tạo, ứng dụng cần bắt đầu nhận sự kiện; khi màn hình bị hủy, cần ngừng lắng nghe, hủy timer hoặc đóng kết nối mà màn hình thực sự sở hữu. Nếu không xác định **ai sở hữu tài nguyên và khi nào owner kết thúc vòng đời**, một subscription sống lâu có thể tiếp tục cập nhật state không còn người dùng, khiến request thừa, handler chạy lặp hoặc dữ liệu của phiên đăng nhập cũ xuất hiện lại.

NgRx SignalStore cung cấp **`withHooks`**, thường với **`onInit`** và **`onDestroy`**, để gắn logic thiết lập/dọn dẹp vào **vòng đời của instance store**. Tuy nhiên, hook không phải phép màu: `onDestroy` của store được cung cấp ở root không tự chạy khi một component rời màn hình; `unsubscribe` một HTTP request không bảo đảm backend chưa xử lý; và một Promise không thể ngừng chỉ vì một boolean `isLoading` chuyển về false.

Bài học thuộc chương **NgRx SignalStore** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Phạm vi mô-đun là tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp của bài là **“Thiết lập hook khởi tạo, hủy và giải phóng tài nguyên”**.

**Kết quả học tập:** Sau bài này, bạn có thể:

- Phân biệt lifecycle của component, Angular DI injector và SignalStore.
- Viết `withHooks({onInit,onDestroy})` và dạng factory để inject dependency đúng ngữ cảnh.
- Chọn phạm vi cung cấp store: component, route, feature hoặc root; hiểu hệ quả đối với cleanup.
- Quản lý RxJS `Subscription`, `DestroyRef`, `takeUntilDestroyed`, timer, listener và kết nối bên ngoài.
- Dùng `rxMethod` hoặc Effect đúng nhu cầu mà không tạo hai nguồn trạng thái cạnh tranh.
- Tách `destroy` khỏi `logout`, `cancel request`, `retry` và hủy công việc thật trên server.
- Chặn dữ liệu bất đồng bộ đến muộn bằng request/scope identity, không chỉ dựa vào teardown.
- Kiểm thử việc hook gọi đúng vòng đời và tài nguyên được giải phóng đúng một lần.

## 1. Hook là một phần của lifecycle, không phải một action nghiệp vụ

Một SignalStore có thể sở hữu dữ liệu cục bộ cho một widget hoặc phục vụ cả ứng dụng. Khi **instance store được tạo bởi Angular DI**, nó trải qua các giai đoạn:

~~~mermaid
flowchart LR
  A["Injector cung cấp store"] --> B["Lần đầu có consumer inject store"]
  B --> C["Khởi tạo state / methods / computed"]
  C --> D["withHooks.onInit"]
  D --> E["Store đang sống"]
  E --> F["Injector / provider scope bị hủy"]
  F --> G["withHooks.onDestroy"]
  G --> H["Teardown tài nguyên thuộc store"]
~~~

**Không đồng nhất các sự kiện:**

| Sự kiện | Có phải lifecycle store? | Ý nghĩa |
|---|---|---|
| Component được tạo và inject store từ `providers` của nó | Thường dẫn tới tạo một instance store mới | `onInit` chạy với instance mới |
| Component chỉ đọc Signal đã được tạo | Không | Đọc state, không khởi tạo lại hook mỗi lần đọc |
| Một action/người dùng bấm Refresh | Không | Là intent nghiệp vụ; không gọi lại `onInit` để refresh |
| Route param đổi nhưng component được reuse | Không nhất thiết | Store có thể là instance cũ; dùng method/scope change |
| Component mang store trong `providers` bị destroy | Có, với owner DI tương ứng | `onDestroy` chạy khi provider scope thực sự bị hủy |
| Component rời màn hình nhưng store `providedIn:'root'` | **Không** | Root instance vẫn sống, hook destroy chưa chạy |
| User logout trong khi root store còn sống | **Không** | Phải có action/method reset/cancel theo phiên |
| Observable HTTP complete | Không | Kết thúc một công việc, không hủy store |
| App/browser đóng đột ngột | Không bảo đảm hook chạy | Không dùng hook như cơ chế commit dữ liệu bắt buộc |

Một rule dễ nhớ: **`onInit` và `onDestroy` nói về sự tồn tại của *instance store*, không nói về lần mở/đóng một request, một phiên đăng nhập hay một tương tác.**

## 2. SignalStore, withState, withMethods, withComputed và withHooks

Các khối cơ bản của `@ngrx/signals`:

- `signalStore(...)`: tạo store injectable với các tính năng đã khai báo.
- `withState(...)`: tạo state signals/khả năng đọc các field hiện hành.
- `withComputed(...)`: tạo Signals dẫn xuất từ state và dependencies đã có.
- `withMethods(...)`: công khai phương thức thực thi thay đổi, thường gọi `patchState` hoặc phối hợp command.
- `withHooks(...)`: gắn callback vòng đời vào instance.
- `withProps(...)` (ở phiên bản hỗ trợ): đưa dependencies và thuộc tính được dùng lại vào store, tránh inject lặp.
- `rxMethod(...)` trong gói RxJS interop của NgRx Signals: một công cụ xây workflow từ input sang pipeline RxJS; không phải hook.

Ví dụ tối giản chỉ quan sát lifecycle và cập nhật state:

~~~typescript
// counter.store.ts
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';

interface CounterState {
  readonly count: number;
  readonly started: boolean;
}

export const CounterStore = signalStore(
  withState<CounterState>({
    count: 0,
    started: false,
  }),

  withComputed(({ count }) => ({
    doubled: computed(() => count() * 2),
  })),

  withMethods((store) => ({
    increment(): void {
      patchState(store, { count: store.count() + 1 });
    },

    markStarted(): void {
      patchState(store, { started: true });
    },
  })),

  withHooks({
    onInit(store) {
      store.markStarted();
      // Không tạo HTTP ở reducer/computed.
    },

    onDestroy(_store) {
      // Chỗ dọn tài nguyên nếu store này sở hữu chúng.
    },
  })
);
~~~

`withHooks` có thể nhận một đối tượng với callback hoặc **factory** trả về hook object (mẫu factory đặc biệt hữu ích khi cần inject dependency). Hook có quyền gọi method có sẵn trong feature đã được khai báo phía trước.

**Không dùng `onInit` để thay cho mọi hành vi user:** `markStarted` là một bước khởi tạo một lần của store. Người dùng bấm cộng thì gọi `increment()`; không có lý do gọi lại `onInit`.

### Tại sao state nên nằm ở withState thay vì biến rời?

~~~typescript
// PHẢN VÍ DỤ khi biến rời cũng được coi là UI state:
let count = 0;

// Không có Signal dependency tracking cho component đọc count.
// Một consumer khác không tự biết count đã thay đổi.
~~~

Dữ liệu UI reactive nên nằm trong SignalStore state hoặc Signals có owner rõ. Ngược lại, **`Subscription`, timer handle hay WebSocket handle không phải data UI**, thường phù hợp để giữ trong closure riêng của feature/hook nhằm cleanup, không đặt vào `withState` rồi render.

## 3. Phạm vi provider quyết định khi nào onDestroy có thể chạy

Đây là quyết định quan trọng nhất trước khi viết bất kỳ subscription nào.

| Nơi đăng ký | Khái niệm owner | Khi `onInit` chạy | Khi `onDestroy` chạy |
|---|---|---|---|
| `@Component({providers:[FeatureStore]})` | Một component instance | Khi injector tạo/inject instance store | Khi component/provider injector bị hủy |
| Provider trong một route/feature | Route/DI scope được cấu hình | Khi store lần đầu được resolve trong scope | Khi injector chứa instance thực sự bị hủy |
| `signalStore({providedIn:'root'}, ...)` | Root application injector | Khi root store lần đầu được inject/khởi tạo | Thường khi root injector/app bị hủy, **không phải khi route đổi** |
| Provider của TestBed | TestBed injector | Khi test inject store | Khi test injector được hủy/reset |
| Provider cùng tên ở hai component | Hai instance tách biệt | Mỗi instance riêng | Mỗi instance có lifecycle riêng |

**Điểm tinh tế:** đăng ký provider không đồng nghĩa instance được khởi tạo ngay. Tùy cách DI được resolve, instance có thể chỉ được tạo khi có consumer inject lần đầu. Vì vậy đừng dựa vào `onInit` như một “application startup callback toàn cục chắc chắn chạy” nếu không có nơi thực sự khởi tạo store.

### 3.1. Store cục bộ theo component

~~~typescript
// alerts-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AlertsStore } from './alerts.store';

@Component({
  selector: 'app-alerts-panel',
  standalone: true,
  providers: [AlertsStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Đã nhận {{ store.receivedCount() }} thông báo.</p>
    <p>Trạng thái: {{ store.status() }}</p>

    <ul>
      @for (item of store.messages(); track item.id) {
        <li>{{ item.text }}</li>
      }
    </ul>
  `,
})
export class AlertsPanelComponent {
  readonly store = inject(AlertsStore);
}
~~~

Mỗi `AlertsPanelComponent` có **một AlertsStore instance riêng**. Khi panel bị destroy, instance đó đủ điều kiện cleanup. Nếu hai panel cùng tồn tại, chúng có thể tạo **hai subscriptions riêng** vào nguồn (không nhất thiết hai WebSocket connections, tùy service cung cấp stream).

### 3.2. Store ở root

~~~typescript
export const SessionStore = signalStore(
  { providedIn: 'root' },
  withState({
    userId: null as string | null,
    sessionEpoch: 0,
  }),
  withMethods((store) => ({
    clearSession(): void {
      patchState(store, {
        userId: null,
        sessionEpoch: store.sessionEpoch() + 1,
      });
    },
  })),
  withHooks({
    onInit() {
      // Có thể thiết lập listener cấp ứng dụng nếu thực sự cần.
    },
    onDestroy() {
      // Không chạy mỗi lần user logout hoặc đổi route.
    },
  })
);
~~~

Với root store, **logout phải gọi một command reset** (và dừng luồng riêng tư theo scope) ngay khi phiên không còn hiệu lực. Không được “đợi onDestroy” vì app vẫn chạy và root instance vẫn còn.

### 3.3. Route scope không phải lúc nào cũng là component scope

Nếu dùng lazy routes với `providers`, lifecycle của route/environment injector phụ thuộc cách Router tổ chức và giữ injector, có thể khác vòng đời của một component được activate/deactivate. Nếu yêu cầu **bảo đảm mỗi lần một panel đóng sẽ hủy subscription**, component `providers:[Store]` là điểm sở hữu rõ hơn. Nếu chọn provider route, phải test hành vi hủy trong phiên bản Angular/router/cấu hình reuse đang chạy.

## 4. Tách loại tài nguyên trước khi chọn cách cleanup

Có nhiều tài nguyên được gọi chung là “subscription” nhưng cleanup khác nhau:

| Tài nguyên | Thiết lập | Cleanup cần quan tâm |
|---|---|---|
| RxJS Observable subscription | `source$.subscribe(...)` | `unsubscribe()` hoặc `takeUntilDestroyed` |
| Observable HTTP bằng `HttpClient` | Subscribe HTTP cold stream | Unsubscribe để dừng quan sát/abort transport khi còn pending |
| Browser `setInterval` | `setInterval(callback,ms)` | `clearInterval(handle)` |
| Browser `addEventListener` | Đăng ký handler | `removeEventListener` với đúng target/handler/options |
| WebSocket do store sở hữu | `new WebSocket(url)` | `close()` và xử lý trạng thái kết nối; teardown khi không còn owner |
| EventSource / SSE | `new EventSource(url)` | `close()` |
| External chart/editor/widget | `new LibraryWidget(...)` | `destroy()/dispose()` theo API thư viện |
| Object URL | `URL.createObjectURL(blob)` | `URL.revokeObjectURL(url)` |
| Abortable fetch/async API | `AbortController` và `signal` | `abort()` khi request không còn hợp lệ |
| Effect của Angular | `effect(fn)` | Cleanup lần chạy trước qua `onCleanup` và destroy theo injection context |
| Signal derived `computed` | `computed(...)` | Thường không có subscription/teardown thủ công cần tạo |

**Đặt cleanup ở nơi sở hữu:** nếu service dùng chung sở hữu một WebSocket, store component chỉ nên unsubscribe khỏi stream do service phát, **không tự `close()` kết nối dùng chung** khiến các component khác mất dữ liệu. Nếu store thật sự tự mở và sở hữu connection, chính nó có trách nhiệm close.

## 5. withHooks không thay thế chính sách khởi tạo có điều kiện

Có ba kiểu khởi tạo thường bị trộn:

1. **Khởi tạo state thuần:** giá trị ban đầu cho `withState`; không cần `onInit`.
2. **Thiết lập lâu dài khi store tồn tại:** đăng ký hot event stream, observer hoặc connection; hợp với `onInit`/`onDestroy`.
3. **Tải dữ liệu theo tham số người dùng:** HTTP GET theo query, route ID, tenant hay lệnh Refresh; hợp với method/`rxMethod` và request identity, không nên xem là “store được inject thì tự luôn tải query A”.

Ví dụ một route `/projects/:id` có thể **tái sử dụng cùng component** khi chỉ đổi `id`. Nếu `onInit` chụp ID lúc đầu rồi chỉ gọi một lần, store tiếp tục ở project cũ. Để đúng, hãy cho route param stream phát đến **method chuyển scope** hoặc `rxMethod`; `onInit` chỉ setup một lần và `onDestroy` teardown. Cần phân biệt **store lifecycle** với **parameter lifecycle**.

### Anti-pattern: gọi onInit để refresh

~~~typescript
// Sai về tư duy:
// component.refresh() {
//   store.onInit(); // Hook không phải public command API.
// }

// Đúng:
store.refresh();
~~~

Không gọi hook trực tiếp trong component. Hook có thể chạy trong ngữ cảnh DI của store; gọi lại tùy tiện dễ tạo nhiều subscription hoặc biến ngữ nghĩa của `onInit` thành khó kiểm soát.

## 6. Ví dụ đầy đủ: SignalStore nhận luồng sự kiện và tự unsubscribe

Một panel thông báo chỉ sống khi component chứa nó xuất hiện. Ta dùng một gateway cấp ứng dụng để phát event; **component-scoped SignalStore chỉ sở hữu subscription**, còn gateway sở hữu nguồn sự kiện dùng chung. Không mở WebSocket giả trong reducer hay Signal computed.

### 6.1. Model và gateway cung cấp luồng hot

~~~typescript
// alerts.gateway.ts
import { Injectable } from '@angular/core';
import { Observable, Subject } from 'rxjs';

export interface AlertMessage {
  readonly id: string;
  readonly text: string;
  readonly level: 'info' | 'warning' | 'error';
}

@Injectable({ providedIn: 'root' })
export class AlertsGateway {
  private readonly eventSubject = new Subject<AlertMessage>();

  readonly alerts$: Observable<AlertMessage> =
    this.eventSubject.asObservable();

  // Chỉ minh họa nguồn sự kiện; ứng dụng thật sẽ
  // lấy event từ WebSocket/SSE hoặc service khác.
  emitDemo(message: AlertMessage): void {
    this.eventSubject.next(message);
  }
}
~~~

`Subject` ở đây là một **hot source**, không phải request HTTP: nhiều consumer có thể cùng nghe một nguồn. `AlertsGateway` được cung cấp ở root, do đó component không tự `complete()` subject của gateway chỉ vì panel bị destroy.

### 6.2. State và phương thức cập nhật

~~~typescript
// alerts.store.ts
import { computed, inject } from '@angular/core';
import { Subscription } from 'rxjs';
import {
  patchState,
  signalStore,
  withComputed,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';
import { AlertMessage, AlertsGateway } from './alerts.gateway';

type AlertsStatus =
  | 'idle' | 'listening' | 'closed' | 'error';

interface AlertsState {
  readonly messages: readonly AlertMessage[];
  readonly status: AlertsStatus;
  readonly errorMessage: string | null;
}

const initialState: AlertsState = {
  messages: [],
  status: 'idle',
  errorMessage: null,
};

export const AlertsStore = signalStore(
  withState<AlertsState>(initialState),

  withComputed(({ messages }) => ({
    receivedCount: computed(() => messages().length),
    warningCount: computed(() =>
      messages().filter((message) =>
        message.level === 'warning'
      ).length
    ),
  })),

  withMethods((store) => ({
    markListening(): void {
      patchState(store, {
        status: 'listening',
        errorMessage: null,
      });
    },

    accept(message: AlertMessage): void {
      // Tránh hai event cùng ID nếu gateway replay.
      patchState(store, (state) => {
        if (
          state.messages.some((entry) => entry.id === message.id)
        ) {
          return {};
        }

        return {
          messages: [...state.messages, message].slice(-50),
        };
      });
    },

    markClosed(): void {
      patchState(store, {
        status: 'closed',
      });
    },

    markError(message: string): void {
      patchState(store, {
        status: 'error',
        errorMessage: message,
      });
    },

    clear(): void {
      patchState(store, { messages: [] });
    },
  })),

  withHooks((store) => {
    const gateway = inject(AlertsGateway);

    // Tài nguyên nội bộ; không đưa Subscription vào withState.
    let subscription: Subscription | null = null;

    return {
      onInit() {
        store.markListening();

        subscription = gateway.alerts$.subscribe({
          next: (message) => store.accept(message),
          error: () => {
            store.markError('Luồng thông báo bị gián đoạn.');
          },
          complete: () => store.markClosed(),
        });
      },

      onDestroy() {
        subscription?.unsubscribe();
        subscription = null;
      },
    };
  })
);
~~~

**Đọc dòng vòng đời:**

1. Angular tạo `AlertsStore` khi component inject instance.
2. Các Signals và methods được khởi tạo theo feature.
3. `onInit` đánh dấu `listening` và tạo **một** subscription tới `gateway.alerts$`.
4. Mỗi event làm `accept` cập nhật state bất biến; derived count Signal phản ánh số message.
5. Khi component provider scope bị hủy, `onDestroy` unsubscribe và bỏ reference tới subscription.
6. Gateway root vẫn sống, có thể tiếp tục phục vụ các panel khác.

**`onDestroy` không xóa gateway và không cần `clear()` lúc component destroy.** Instance store đã kết thúc vòng đời nên state không còn là nguồn dùng chung nữa. Ngược lại, với root store riêng tư, logout phải reset state chủ động dù root store chưa bị hủy.

### 6.3. Component đọc SignalStore

~~~typescript
// alerts-panel.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { AlertsStore } from './alerts.store';

@Component({
  selector: 'app-alerts-panel',
  standalone: true,
  providers: [AlertsStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Thông báo</h2>
    <p role="status">Luồng: {{ store.status() }}</p>
    <p>
      Số thông báo: {{ store.receivedCount() }},
      số cảnh báo: {{ store.warningCount() }}.
    </p>

    @if (store.status() === 'error') {
      <p role="alert">{{ store.errorMessage() }}</p>
    }

    <button type="button" (click)="store.clear()">
      Xóa danh sách hiển thị
    </button>

    <ul>
      @for (message of store.messages(); track message.id) {
        <li>{{ message.text }}</li>
      } @empty {
        <li>Chưa có thông báo.</li>
      }
    </ul>
  `,
})
export class AlertsPanelComponent {
  readonly store = inject(AlertsStore);
}
~~~

Khi Angular template đọc `store.messages()` và `store.receivedCount()`, change detection theo dõi Signal dependencies. Không cần `AsyncPipe` cho Signal đọc trực tiếp. Component không tự gọi `subscribe` để copy từng event sang WritableSignal khác.

### 6.4. Lưu ý về bộ đệm

Ví dụ giữ tối đa **50 message gần nhất** theo thứ tự nhận. `receivedCount` ở ví dụ thực ra là **số message đang lưu**, không phải tổng số event từ lúc kết nối. Nếu cần “tổng lượt nhận” hoặc “số chưa đọc”, phải thêm state/logic đúng ngữ nghĩa; không dùng `messages.length` thay thế mọi loại count. Cách bỏ duplicate bằng ID chỉ là demo; backend có thể dùng event version, sequence và scope để bảo đảm idempotency.

## 7. Inject dependency ở factory, không đợi callback bất đồng bộ

`withHooks` có thể dùng dạng factory nhận store:

~~~typescript
withHooks((store) => {
  const api = inject(AlertsGateway);
  const destroyRef = inject(DestroyRef);

  return {
    onInit() {
      // api và destroyRef đã được lấy khi có injection context.
    },
    onDestroy() {
      // Cleanup dùng reference đã nắm giữ.
    },
  };
});
~~~

**Tại sao lấy dependencies trong factory?** Các factory của SignalStore được thực thi trong DI context phù hợp khi tạo store, nên `inject` tại đây là cách rõ ràng. Không gọi `inject()` tùy ý trong một callback bất đồng bộ của `subscribe`, `setTimeout` hay `Promise.then` vì có thể không còn injection context.

~~~typescript
// PHẢN VÍ DỤ:
stream$.subscribe(() => {
  const api = inject(AlertsGateway); // Không an toàn ngoài DI context.
  api.emitDemo({
    id: 'x',
    text: 'Không nên inject lúc callback chạy',
    level: 'warning',
  });
});
~~~

Trong code bình thường, inject dependency một lần ở factory/field initializer, rồi dùng biến closure trong handler.

### Hai dạng withHooks

~~~typescript
// Dạng đơn giản khi không cần inject thêm dependency:
withHooks({
  onInit(store) {
    store.markListening();
  },
  onDestroy() {
    // Nếu không sở hữu tài nguyên, có thể không cần hook này.
  },
});

// Dạng factory cho DI và tài nguyên closure:
withHooks((store) => {
  const source = inject(AlertsGateway);
  let sub: Subscription | null = null;

  return {
    onInit() {
      sub = source.alerts$.subscribe((msg) =>
        store.accept(msg)
      );
    },
    onDestroy() {
      sub?.unsubscribe();
      sub = null;
    },
  };
});
~~~

**Chỉ chọn một dạng cho logic có owner rõ.** Không đăng ký cùng subscription trong cả `withMethods` constructor-like setup và `withHooks.onInit`; nếu có hai người khởi tạo, có thể nhận event hai lần hoặc mở hai kết nối.

## 8. Subscription thủ công và takeUntilDestroyed: chọn một owner cleanup

Trong ví dụ `AlertsStore`, `Subscription` được giữ trong closure rồi unsubscribe tại `onDestroy`. Cách này phù hợp để minh họa trực tiếp hook.

Angular cung cấp `DestroyRef` và `takeUntilDestroyed` trong `@angular/core/rxjs-interop`. Khi store có DI scope rõ, chúng cho phép teardown declarative.

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { withHooks } from '@ngrx/signals';

withHooks((store) => {
  const gateway = inject(AlertsGateway);
  const destroyRef = inject(DestroyRef);

  return {
    onInit() {
      gateway.alerts$.pipe(
        takeUntilDestroyed(destroyRef)
      ).subscribe((message) => store.accept(message));
    },
  };
});
~~~

Ở mẫu này, `takeUntilDestroyed(destroyRef)` dọn subscription khi owner DI bị destroy, nên **không cần** thêm một `Subscription` thủ công chỉ để lặp lại `unsubscribe`. Hai mẫu là **thay thế nhau**, không phải hai bước bắt buộc cùng thực hiện.

### Lưu ý quan trọng về destroy scope

`DestroyRef` được inject tại đúng ngữ cảnh tạo store. Nó thuộc vòng đời của ngữ cảnh đó. Nếu store ở root, `takeUntilDestroyed` cũng chỉ hoàn tất khi root scope bị destroy; nó **không tự unsubscribe khi user logout**. Đó là lý do root store cần một luồng hủy riêng theo phiên.

### Nguy cơ khi dùng takeUntilDestroyed không truyền DestroyRef

Một số helper gọi `takeUntilDestroyed()` ngay trong hàm tạo ở injection context có thể hợp lệ, nhưng nếu gọi trong phương thức được kích hoạt về sau bởi click/timer, implicit `inject(DestroyRef)` có thể không có context.

~~~typescript
// RÕ RÀNG HƠN:
// Lấy DestroyRef ở nơi có DI context.
const destroyRef = inject(DestroyRef);

// Sử dụng về sau với tham số tường minh:
source$.pipe(takeUntilDestroyed(destroyRef))
  .subscribe(handleEvent);
~~~

Đặt helper này vào nơi thiết lập subscription phù hợp, không tạo subscription mới mỗi lần template đọc Signal.

## 9. Nguồn hữu hạn, nguồn vô hạn và nguồn chia sẻ

Không phải mọi nguồn Observable đều cần cách cleanup giống nhau:

| Nguồn | Có tự hoàn tất? | Điều cần làm |
|---|---|---|
| `of(value)` | Thường hoàn tất đồng bộ | Không cần giữ subscription thủ công chỉ để dọn sau complete |
| `http.get<T>(url)` | Thường complete sau response | Nếu owner bị hủy khi request pending, unsubscribe/abort để tránh callback lỗi thời |
| `interval(1000)` | Không tự dừng | Unsubscribe hoặc `takeUntilDestroyed` |
| `FormControl.valueChanges` | Không phải HTTP hữu hạn | Quản lý vòng đời ở form/component owner |
| `Subject.asObservable()` | Khi Subject complete/error | Consumer unsubscribe, không tự complete Subject dùng chung |
| WebSocket/SSE | Phụ thuộc adapter | Unsubscribe stream và đóng kết nối ở **owner** của transport |
| Promise đã bắt đầu | Không có subscription RxJS chuẩn | Abort nếu API hỗ trợ, và guard kết quả trước khi ghi state |
| `computed(...)` | Không phải subscription RxJS do ta tạo | Không thêm teardown thủ công chỉ vì computed đọc nhiều signals |

Một nguồn HTTP hoàn tất bình thường sẽ không để lại subscription sống mãi. Tuy nhiên, **request chưa hoàn tất** khi đóng panel vẫn có thể nhận callback không còn ý nghĩa; và một `Promise` không thể hủy bằng `subscription.unsubscribe` nếu promise đã được khởi chạy độc lập.

### onDestroy không cần chạy “cho đủ hai hook”

Nếu SignalStore chỉ chứa `withState`, `withComputed` và methods đồng bộ, không sở hữu timer/stream/widget, có thể **không cần `withHooks`**. Nếu chỉ có setup tự nhiên mà không cần tài nguyên dọn, có thể chỉ khai báo `onInit`. Một hook `onDestroy` rỗng không giúp ứng dụng an toàn hơn.

## 10. Không đăng ký luồng mới trong getter, computed hoặc template

~~~typescript
// PHẢN VÍ DỤ: getter có side effect, mỗi lần đọc có thể subscribe thêm.
get messages() {
  this.gateway.alerts$.subscribe((message) => {
    this.store.accept(message);
  });

  return this.store.messages();
}
~~~

Nếu getter bị đọc nhiều lần, mỗi lần có thể tạo một subscription mới, dẫn tới event trùng và không có reference để cleanup.

~~~typescript
// PHẢN VÍ DỤ: computed phải là phép tính dẫn xuất.
const messages = computed(() => {
  gateway.alerts$.subscribe(...); // Không được làm.
  return store.messages();
});
~~~

Projector của `computed` hoặc selector có thể chạy ít/nhiều lần theo dependency tracking; **không có contract về “đúng một lần”** để mở tài nguyên. Đặt việc thiết lập stream ở hook hoặc method có owner, và chỉ lưu dữ liệu UI trong `withState`.

### Không nhân đôi state bằng mirror writable

~~~typescript
// Một kiểu thừa không cần thiết:
const localMessages = signal<AlertMessage[]>([]);

effect(() => {
  localMessages.set([...store.messages()]);
});

// Một consumer khác lại set localMessages nhưng Store không biết,
// tạo hai nguồn writable cạnh tranh.
~~~

Nếu local state cần filter hoặc sort, dùng `computed`. Nếu cần draft trước Save, đặt owner và luồng commit rõ ràng; không mặc nhiên mirror state của SignalStore chỉ vì component đang dùng Signals.

## 11. Một subscription bị hủy không có nghĩa kết nối dùng chung bị đóng

Giả sử gateway root sở hữu WebSocket và ba panel subscribe vào cùng luồng:

~~~text
WebSocket/Gateway (owner: root)
          |
          +--- Subscription của panel A ---X onDestroy A
          |
          +--- Subscription của panel B ---- vẫn còn
          |
          +--- Subscription của panel C ---- vẫn còn
~~~

`onDestroy` của SignalStore A chỉ được unsubscribe **subscription A**. Nếu nó tự gọi `gateway.socket.close()` khi gateway đang phục vụ B và C, đó là lỗi ownership.

Muốn giảm tải khi không còn consumer, gateway có thể quản lý reference counting, `share`/`shareReplay` với chính sách reset phù hợp hoặc một connection manager riêng. Nhưng cũng cần tránh cache/replay dữ liệu riêng tư sau logout. Không áp `shareReplay(1)` vô hạn ở singleton rồi cho rằng thay trang tự xóa giá trị cũ.

## 12. Browser timers, event listeners và external resources

`withHooks` hữu ích khi store **thật sự là owner** của timer hoặc listener. Mẫu sau chỉ chạy ở browser; với server-side rendering cần thêm điều kiện môi trường được bàn ở mục sau.

### 12.1. Timer có handle được dọn đúng

~~~typescript
import { inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withHooks,
  withState,
} from '@ngrx/signals';

export const ElapsedStore = signalStore(
  withState({
    elapsedSeconds: 0,
  }),

  withHooks((store) => {
    let timer: ReturnType<typeof setInterval> | null = null;

    return {
      onInit() {
        // Tránh tạo hai timers nếu owner gọi setup lại.
        if (timer !== null) return;

        timer = setInterval(() => {
          patchState(store, (state) => ({
            elapsedSeconds: state.elapsedSeconds + 1,
          }));
        }, 1000);
      },

      onDestroy() {
        if (timer !== null) {
          clearInterval(timer);
          timer = null;
        }
      },
    };
  })
);
~~~

**Đừng cập nhật timer mỗi lần component render.** Timer chỉ thuộc store instance. Nếu app dùng SSR, đoạn này cần guard browser vì server không nên tạo interval chạy mãi. Nếu cần timer chính xác theo elapsed wall-clock trong tab bị throttling, đếm +1/giây không đủ; dùng timestamp nguồn clock với logic hiển thị phù hợp.

### 12.2. Event listener phải dùng cùng callback reference

~~~typescript
withHooks((store) => {
  const onVisibilityChange = () => {
    // Ví dụ cập nhật trạng thái app theo document.visibilityState.
    // Không dùng DOM tại server nếu chưa guard browser.
    store.markVisibility(document.visibilityState === 'visible');
  };

  return {
    onInit() {
      document.addEventListener(
        'visibilitychange',
        onVisibilityChange
      );
    },
    onDestroy() {
      document.removeEventListener(
        'visibilitychange',
        onVisibilityChange
      );
    },
  };
});
~~~

Ở đây giả định store có method `markVisibility(boolean)`. Nếu viết `addEventListener('...', () => ...)` rồi `removeEventListener('...', () => ...)` bằng **hai arrow functions khác nhau**, listener cũ sẽ không bị gỡ. Trong production, kiểm tra browser trước; với service dùng chung sở hữu listener, đừng để nhiều component store mở cùng listener nếu không cần.

### 12.3. WebSocket và EventSource

Nếu store mở riêng một WebSocket, giữ connection trong closure:

~~~typescript
withHooks((store) => {
  let socket: WebSocket | null = null;

  return {
    onInit() {
      // Chỉ minh họa; cần guard SSR, auth, reconnect policy.
      socket = new WebSocket('wss://example.invalid/events');
      socket.addEventListener('message', (event) => {
        store.acceptParsedEvent(event.data);
      });
    },

    onDestroy() {
      socket?.close(1000, 'Panel disposed');
      socket = null;
    },
  };
});
~~~

Đoạn này cố ý là **phác thảo tích hợp**: `acceptParsedEvent`, URL, auth, schema validation và reconnect policy phải được định nghĩa trước khi chạy thực tế. Không tin dữ liệu mạng chỉ vì `event.data` là string. Khi socket shared qua gateway root, store **không** close nó.

Với `EventSource`, dọn bằng `eventSource.close()`. Với third-party charts/editors, gọi đúng `dispose()`/`destroy()` do library công bố. Với `ResizeObserver`, dùng `disconnect()`; với object URL, `URL.revokeObjectURL(url)`. Hook là nơi tập trung cleanup, nhưng **cách cleanup luôn phụ thuộc loại tài nguyên**.

### 12.4. Phân biệt giải phóng và reset

Giải phóng timer/observer/connection là cleanup kỹ thuật. Reset message state khi user nhấn Clear là **command nghiệp vụ/UI**. Xóa dữ liệu nhạy cảm khi logout là **session invalidation**. Ba việc có thể xảy ra gần nhau nhưng không nên gộp thành một method `destroyEverything()` mang ý nghĩa mơ hồ.

## 13. Angular effect và onCleanup: khác với withHooks

Angular Signals có `effect` và callback `onCleanup`. Đây là một công cụ hợp lý khi muốn setup tài nguyên **phụ thuộc giá trị Signal có thể thay đổi khi store còn sống**.

~~~typescript
import { effect, inject } from '@angular/core';

const feed = inject(ProjectFeedService);
const selectedProject = inject(ProjectSelectionStore);

effect((onCleanup) => {
  const projectId = selectedProject.projectId();

  if (projectId === null) return;

  const sub = feed.eventsForProject(projectId).subscribe(
    (event) => selectedProject.receive(event)
  );

  // Gọi khi effect chạy lại do projectId đổi,
  // hoặc khi effect bị destroy theo owner.
  onCleanup(() => sub.unsubscribe());
});
~~~

Đây là **mẫu code trong một injection context** với các service/method giả định đã được định nghĩa. Ngay khi `selectedProject.projectId()` đổi, Angular effect có cơ chế cleanup subscription thuộc lần chạy trước và thiết lập subscription cho project mới.

### So sánh ba lớp cleanup

| Công cụ | Khi setup? | Khi cleanup? | Phù hợp |
|---|---|---|---|
| `withHooks.onInit/onDestroy` | Một lần trong lifecycle store | Khi store owner bị hủy | Listener/connection thuộc toàn bộ store |
| `effect(onCleanup)` | Khi effect chạy và dependencies được đọc | Trước rerun và khi effect bị hủy | Resource phụ thuộc Signal (projectId, tabId) |
| RxJS `switchMap` | Mỗi outer emission | Khi outer emission mới thay inner, hoặc teardown | HTTP/query stream latest-only |
| `takeUntilDestroyed` | Khi source được subscribe | Khi owner `DestroyRef` destroy | Subscription cần bám DI lifetime |
| Command `disconnect()/cancel()` | Khi business scope/user intent đổi | Ngay tại thời điểm command | Ngừng resource mà không cần chờ store destroy |

**Không phải mọi derived Signal cần effect.** Để tính `count = messages().length`, dùng `computed` chứ không mở effect chỉ để `patchState({count})`. Dùng effect cho tương tác với hệ thống ngoài hoặc resource thực sự có side effect, không tạo vòng phản hồi không cần thiết.

### Không gọi effect trong một method tùy ý ngoài injection context

~~~typescript
// PHẢN VÍ DỤ về lifecycle:
function openProject() {
  effect(() => {
    // Nếu gọi khi button click mà không truyền Injector
    // hoặc thiếu injection context, có thể lỗi.
  });
}
~~~

Tạo effect trong factory/constructor có DI context, hoặc cung cấp `Injector`/scope rõ theo Angular API. Nếu mỗi lần click lại tạo effect mà không destroy, sẽ có nhiều effect theo dõi cùng Signal.

## 14. rxMethod: khi input thay đổi nhiều lần trong cùng store

NgRx Signals RxJS interop cung cấp `rxMethod` (trong `@ngrx/signals/rxjs-interop` ở phiên bản hỗ trợ) cho workflow nhận value/Signal/Observable làm input. Nó thích hợp khi store cần quản lý **một chuỗi yêu cầu** hơn là tạo/huỷ lại toàn bộ instance store.

Ví dụ search GET chỉ lấy kết quả của truy vấn mới nhất:

~~~typescript
// search.store.ts — ví dụ API SearchApi.search(query): Observable<Item[]>
import { inject } from '@angular/core';
import { tapResponse } from '@ngrx/operators';
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  debounceTime,
  distinctUntilChanged,
  pipe,
  switchMap,
  tap,
} from 'rxjs';

interface Item {
  readonly id: string;
  readonly title: string;
}

interface SearchState {
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly query: string;
  readonly items: readonly Item[];
  readonly error: string | null;
}

export const SearchStore = signalStore(
  withState<SearchState>({
    status: 'idle',
    query: '',
    items: [],
    error: null,
  }),

  withMethods((store, api = inject(SearchApi)) => ({
    search: rxMethod<string>(
      pipe(
        debounceTime(250),
        distinctUntilChanged(),
        tap((query) => {
          patchState(store, {
            status: 'loading',
            query,
            error: null,
          });
        }),
        switchMap((query) =>
          api.search(query).pipe(
            tapResponse({
              next: (items) => patchState(store, {
                status: 'ready',
                items,
                error: null,
              }),
              error: () => patchState(store, {
                status: 'error',
                items: [],
                error: 'Không tải được kết quả.',
              }),
            })
          )
        )
      )
    ),
  }))
);
~~~

`SearchApi` là một injectable API service **được ứng dụng triển khai**; đoạn ví dụ giả định nó được cung cấp đúng trong DI. `tapResponse` giúp xử lý cả next/error trong inner HTTP mà không kết thúc toàn bộ luồng nhận input sau lỗi; `switchMap` bỏ đăng ký GET cũ khi query mới đã qua debounce. Đây là **state cục bộ cho một search instance**, không tự động làm cache đa user và không thay backend authorization.

### Khi nào dùng withHooks cùng rxMethod?

Nếu muốn tự bắt đầu một workflow khi store khởi tạo:

~~~typescript
// Phần feature thêm sau withMethods, giả định có:
// - readonly query Signal
// - search: rxMethod<string>
withHooks({
  onInit(store) {
    store.search(store.query);
  },
});
~~~

Khi truyền một **Signal** vào `rxMethod`, bạn đang tạo một binding dài hạn: khi Signal đổi, pipeline nhận input mới. Phân biệt với `store.search('angular')` chỉ đẩy một giá trị. Cần kiểm tra API/teardown của `rxMethod` trong phiên bản NgRx đang dùng; lifecycle tự động gắn với injection owner theo hợp đồng thư viện, còn dừng workflow **trước khi store bị hủy** cần một policy riêng. Với ví dụ này, có thể dùng public method thay vì hook nếu chỉ search khi user click, không tự gọi khi khởi tạo.

### Hai bẫy của search

1. `debounceTime(250)` trì hoãn lúc **query mới tới switchMap**; trong cửa sổ debounce, request cũ có thể vẫn chạy. Nếu UX cần lập tức che kết quả của query cũ ngay khi input thay, phải mô hình hóa pending draft/identity ở UI; đừng nghĩ debounce và cancellation tức thì là một.
2. `switchMap` hợp với GET latest-only. Với POST/PATCH có tác dụng ghi, unsubscribe phía client **không phải rollback backend**; chọn toán tử và command semantics theo nghiệp vụ.

## 15. Root SignalStore: logout không kích hoạt onDestroy

SignalStore cấp ứng dụng có thể giữ state trong nhiều route. Nếu user A logout rồi user B đăng nhập cùng tab, store `providedIn:'root'` thường vẫn là **một instance**, nên `onDestroy` không chạy ở thời điểm đó. Không được đợi destroy để xóa dữ liệu riêng tư hoặc ngừng luồng thuộc phiên A.

### 15.1. API chuyển phiên rõ ràng

~~~typescript
// session-feed.store.ts
import { inject } from '@angular/core';
import { Observable, Subscription } from 'rxjs';
import {
  patchState,
  signalStore,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';

interface SessionScope {
  readonly userId: string;
  readonly tenantId: string;
  readonly epoch: number;
}

export interface FeedEntry {
  readonly id: string;
  readonly text: string;
}

// Contract: ứng dụng phải cung cấp implementation cho API này.
export abstract class ScopedFeedApi {
  abstract eventsFor(scope: SessionScope): Observable<FeedEntry>;
}

interface FeedState {
  readonly scope: SessionScope | null;
  readonly entries: readonly FeedEntry[];
  readonly status: 'idle' | 'listening' | 'error';
}

const initialFeedState: FeedState = {
  scope: null,
  entries: [],
  status: 'idle',
};

export const SessionFeedStore = signalStore(
  { providedIn: 'root' },
  withState<FeedState>(initialFeedState),

  withMethods((store, api = inject(ScopedFeedApi)) => {
    let subscription: Subscription | null = null;

    const disconnect = (): void => {
      subscription?.unsubscribe();
      subscription = null;
    };

    return {
      activate(scope: SessionScope): void {
        disconnect();

        // Reset ngay trước khi mở kết nối của phiên mới.
        patchState(store, {
          scope,
          entries: [],
          status: 'listening',
        });

        const expected = scope;

        subscription = api.eventsFor(scope).subscribe({
          next: (entry) => {
            const current = store.scope();

            if (
              !current
              || current.userId !== expected.userId
              || current.tenantId !== expected.tenantId
              || current.epoch !== expected.epoch
            ) {
              return; // Event cũ không được ghi state.
            }

            patchState(store, (state) => ({
              entries: [...state.entries, entry].slice(-100),
            }));
          },
          error: () => {
            const current = store.scope();

            if (
              current
              && current.userId === expected.userId
              && current.tenantId === expected.tenantId
              && current.epoch === expected.epoch
            ) {
              patchState(store, { status: 'error' });
            }
          },
        });
      },

      deactivate(): void {
        disconnect();
        patchState(store, initialFeedState);
      },

      closeTransport(): void {
        disconnect();
      },
    };
  }),

  withHooks({
    onInit() {
      // Chưa biết user đã đăng nhập hay chưa.
      // Auth coordinator sẽ gọi activate(scope).
    },
    onDestroy(store) {
      store.closeTransport();
    },
  })
);
~~~

`ScopedFeedApi` là abstraction có implement/provider thực tế ở ứng dụng; code trên không giả định một WebSocket cụ thể. `activate` phải được gọi bởi auth/session coordinator đã xác minh user/tenant, không nhận scope do người dùng tùy ý tự gõ.

**Hai cơ chế bổ sung nhau:** `disconnect()` unsubscribe stream khi scope đổi; callback vẫn so `userId/tenantId/epoch` trước khi ghi dữ liệu. Nếu một Promise hoặc một nguồn khác cố phát kết quả cũ sau khi đã ngừng theo dõi, **identity guard** ngăn dữ liệu A ghi vào state B.

### 15.2. Luồng logout đề xuất

~~~text
User logout hoặc phiên hết hiệu lực:
  1. Invalidate auth scope ở client ngay.
  2. SessionFeedStore.deactivate()
     -> unsubscribe stream và clear entries.
  3. Reset/invalidate các Store/cache khác chứa private data.
  4. Chuyển UI sang signed-out.
  5. Hoàn tất giao thức logout với backend theo contract.
~~~

Không trì hoãn reset client đến lúc network logout response trở về. Nếu UI B có quyền khác A, để root store A vẫn phát dữ liệu trong lúc logout đang chờ là lỗi isolation.

`onDestroy` cuối cùng vẫn dọn subscription khi root injector thực sự kết thúc, nhưng **không thay thế `deactivate` trong một phiên app sống lâu**.

### 15.3. Cùng tenant không có nghĩa cùng phiên

~~~text
A: {userId:"u1",tenantId:"alpha",epoch:7}
logout
B: {userId:"u1",tenantId:"alpha",epoch:8}

Hai lần đăng nhập có cùng user/tenant nhưng không cùng epoch.
Result của epoch=7 không được commit vào epoch=8.
~~~

ID/epoch phía client bảo vệ consistency; quyền truy cập thực tế phải được backend xác thực trên từng request. Persisted Store, IndexedDB và service worker cũng cần reset/partition theo phiên nếu chứa dữ liệu riêng tư.

## 16. Promise, AbortController và callback đến muộn

Ngừng RxJS subscription có thể dừng theo dõi Observable, nhưng một Promise đã khởi chạy **không hứa sẽ cancel**. Nếu API hỗ trợ `AbortSignal`, dùng `AbortController`; đồng thời so operation identity trước khi ghi state.

### 16.1. Store tải settings theo account

~~~typescript
// settings.store.ts
import { inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withHooks,
  withMethods,
  withState,
} from '@ngrx/signals';

interface Settings {
  readonly timezone: string;
  readonly theme: 'light' | 'dark';
}

export abstract class SettingsApi {
  abstract fetch(
    accountId: string,
    signal: AbortSignal,
  ): Promise<Settings>;
}

interface SettingsState {
  readonly accountId: string | null;
  readonly data: Settings | null;
  readonly status: 'idle' | 'loading' | 'ready' | 'error';
  readonly error: string | null;
}

const initialSettings: SettingsState = {
  accountId: null,
  data: null,
  status: 'idle',
  error: null,
};

export const SettingsStore = signalStore(
  withState<SettingsState>(initialSettings),

  withMethods((store, api = inject(SettingsApi)) => {
    let generation = 0;
    let controller: AbortController | null = null;
    let disposed = false;

    return {
      async load(accountId: string): Promise<void> {
        generation += 1;
        const ownGeneration = generation;

        controller?.abort();
        const current = new AbortController();
        controller = current;

        patchState(store, {
          accountId,
          data: null,
          status: 'loading',
          error: null,
        });

        try {
          const data = await api.fetch(
            accountId,
            current.signal
          );

          if (
            disposed
            || current.signal.aborted
            || ownGeneration !== generation
            || store.accountId() !== accountId
          ) {
            return;
          }

          patchState(store, {
            data,
            status: 'ready',
          });
        } catch (_error: unknown) {
          if (
            disposed
            || current.signal.aborted
            || ownGeneration !== generation
            || store.accountId() !== accountId
          ) {
            return;
          }

          patchState(store, {
            status: 'error',
            error: 'Không tải được cấu hình.',
          });
        } finally {
          if (controller === current) controller = null;
        }
      },

      invalidate(): void {
        generation += 1;
        controller?.abort();
        controller = null;
        patchState(store, initialSettings);
      },

      release(): void {
        disposed = true;
        generation += 1;
        controller?.abort();
        controller = null;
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

Ở đây `onInit` không tự gọi `load` vì account ID phải do component/auth workflow cung cấp sau đó. `onDestroy` dùng `release` để abort khi owner kết thúc; `invalidate` dừng request và reset **khi tài khoản/phiên đổi mà store chưa bị hủy**.

### 16.2. Timeline minh họa

~~~text
t=0    load("A") -> generation=1
t=40   load("B") -> generation=2, abort A
t=90   B trả -> ready(dataB)
t=120  A vẫn resolve -> generation 1 != 2 -> bỏ qua
t=160  component destroy -> release(), disposed=true
t=190  callback cũ tới -> bỏ qua trước patchState
~~~

Chỉ gọi `controller.abort()` chưa đủ nếu API không thực sự dùng AbortSignal hoặc công việc đã hoàn thành. `generation + accountId + disposed` là lớp bảo vệ thứ hai.

### 16.3. Abort client không đồng nghĩa rollback server

Một POST/PATCH có thể đã được backend commit trước khi client abort. Với thao tác tạo đơn/gửi tiền, cần idempotency key, version hoặc GET đối chiếu kết quả, không đánh dấu “chưa thực hiện” chỉ vì Promise bị reject `AbortError`. **Cleanup một consumer và hủy nghiệp vụ đã bắt đầu trên server là hai hợp đồng khác nhau.**

## 17. Route reuse, tab ẩn và dialog đóng: quan sát đúng lifecycle

| Tình huống | Có chắc store destroy? | Giải pháp |
|---|---|---|
| Component có `providers:[Store]` thực sự bị destroy | Thông thường có | Hook `onDestroy` cleanup |
| Chuyển route nhưng Router reuse cùng component | Không | Method đổi ID/scope + cancel/refresh |
| Tab chuyển sang hidden nhưng DOM giữ nguyên | Không | `pause()/resume()` hoặc Signal-driven effect |
| Dialog content component bị hủy khi đóng | Nếu thư viện thật sự destroy | Component-scoped provider cleanup |
| Child component bị hủy nhưng store nằm ở parent | Không | Parent quyết định vòng đời resource |
| Root store khi user logout | Không | `deactivate()/invalidate()` theo phiên |
| Browser bị crash/đóng đột ngột | Không thể bảo đảm hook chạy | Dữ liệu quan trọng phải lưu qua workflow/transaction thật |

### 17.1. Route ID thay đổi trong cùng component

~~~typescript
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

// Trong component có project store riêng:
const route = inject(ActivatedRoute);
const destroyRef = inject(DestroyRef);

route.paramMap.pipe(
  map((params) => params.get('projectId')),
  distinctUntilChanged(),
  takeUntilDestroyed(destroyRef)
).subscribe((id) => {
  projectStore.selectProject(id);
});
~~~

`projectStore.selectProject` là method giả định: nó cần đổi active project, hủy work cũ và reset state đúng identity. **Không** gọi `onInit` thủ công để bắt một route ID mới; hook chỉ chạy khi instance store được khởi tạo.

### 17.2. Component chưa bị destroy thì cleanup cũng chưa chạy

Có thư viện tab/dialog **giữ component** khi panel không hiển thị. Nếu nghiệp vụ yêu cầu dừng camera/stream ngay khi tab ẩn, event “tab hidden” phải gọi command `pause()`, hoặc dùng `effect(onCleanup)` phụ thuộc `visible()` để unsubscribe ở lần chạy lại. Đừng giả định mọi UI “đóng” đều tương ứng destroy.

## 18. SSR, hydration và tài nguyên chỉ tồn tại ở browser

Trong Angular SSR, code có thể chạy ở môi trường không có `window`, `document`, `WebSocket` hoặc DOM. `onInit` không nên tạo timer/socket browser vô điều kiện.

~~~typescript
// browser-clock.store.ts
import { PLATFORM_ID, inject } from '@angular/core';
import { isPlatformBrowser } from '@angular/common';
import {
  patchState,
  signalStore,
  withHooks,
  withState,
} from '@ngrx/signals';

export const BrowserClockStore = signalStore(
  withState({ ticks: 0 }),

  withHooks((store) => {
    const browser = isPlatformBrowser(inject(PLATFORM_ID));

    let handle: ReturnType<typeof setInterval> | null = null;

    return {
      onInit() {
        if (!browser) return;

        handle = setInterval(() => {
          patchState(store, (state) => ({
            ticks: state.ticks + 1,
          }));
        }, 1000);
      },

      onDestroy() {
        if (handle !== null) {
          clearInterval(handle);
          handle = null;
        }
      },
    };
  })
);
~~~

**Đừng nhầm khởi tạo SignalStore với DOM đã render.** Nếu một thư viện chart cần `ViewChild` hoặc element có kích thước thật, hãy dùng lifecycle/render hook phù hợp ở Angular component rồi quản lý resource ở owner tương ứng. `withHooks.onInit` không đảm bảo phần tử DOM đã sẵn sàng.

### Cần lưu ý thêm khi chạy SSR

- Không mở browser timer/WebSocket trong server request.
- Không giữ root singleton mutable chứa dữ liệu riêng tư của mọi user nếu không phân vùng request/session.
- Hydration có thể đi qua server state và client state khác thời điểm; thiết kế trạng thái idle/loading rõ ràng.
- Cleanup khi server render kết thúc không phải sự kiện logout nghiệp vụ.
- Không dùng `onDestroy` để bảo đảm thao tác lưu quan trọng “khi tab đóng”, vì browser unload không bảo đảm callback có thể hoàn tất.

## 19. Kiểm thử với TestBed: onInit mở đúng một subscription và onDestroy dọn đúng lúc

Bài test tốt không chỉ kiểm tra `store.messages()` có nội dung, mà còn phải **đếm resource đang sống** trước/sau khi component bị hủy. Nếu chỉ assert DOM rỗng sau destroy, ta chưa chứng minh subscription ngừng chạy.

### 19.1. Tạo một nguồn thử nghiệm có thể đếm subscriber

~~~typescript
// alerts.store.spec.ts
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import {
  Observable,
  Subject,
} from 'rxjs';

import {
  AlertMessage,
  AlertsGateway,
} from './alerts.gateway';
import { AlertsStore } from './alerts.store';

@Component({
  standalone: true,
  providers: [AlertsStore],
  template: `
    <p>{{ store.receivedCount() }}</p>
  `,
})
class AlertsHostComponent {
  readonly store = inject(AlertsStore);
}

describe('AlertsStore lifecycle', () => {
  let bus: Subject<AlertMessage>;
  let activeSubscriptions: number;

  beforeEach(() => {
    bus = new Subject<AlertMessage>();
    activeSubscriptions = 0;

    const counted$ = new Observable<AlertMessage>(
      (observer) => {
        activeSubscriptions += 1;
        const sub = bus.subscribe(observer);

        // Teardown callback chạy khi unsubscribe/complete/error.
        return () => {
          sub.unsubscribe();
          activeSubscriptions -= 1;
        };
      }
    );

    TestBed.configureTestingModule({
      imports: [AlertsHostComponent],
      providers: [
        {
          provide: AlertsGateway,
          useValue: { alerts$: counted$ },
        },
      ],
    });
  });

  // Các test dưới đây nằm trong describe này.
});
~~~

`counted$` dùng một `Subject` do test kiểm soát. Mỗi subscription làm `activeSubscriptions` tăng; cleanup làm nó giảm. Không phải fake server thật, nhưng đủ để test **lifecycle ownership** của store.

### 19.2. Hook init subscribe một lần khi store instance được tạo

~~~typescript
it('onInit tạo một subscription cho một instance', () => {
  const fixture = TestBed.createComponent(AlertsHostComponent);
  fixture.detectChanges();

  const store = fixture.componentInstance.store;

  expect(activeSubscriptions).toBe(1);
  expect(store.status()).toBe('listening');
  expect(store.receivedCount()).toBe(0);

  // Inject lại cùng provider từ injector component.
  const sameStore = fixture.debugElement.injector.get(
    AlertsStore
  );
  expect(sameStore).toBe(store);
  expect(activeSubscriptions).toBe(1);

  bus.next({
    id: 'm1',
    text: 'Một cảnh báo',
    level: 'warning',
  });

  expect(store.receivedCount()).toBe(1);
  expect(store.warningCount()).toBe(1);

  fixture.destroy();
  expect(activeSubscriptions).toBe(0);
});
~~~

Test này bảo đảm việc đọc/inject lại **cùng instance** không chạy `onInit` thêm lần nữa. Nó cũng xác nhận `onDestroy` đã unsubscribe khi host component bị hủy.

### 19.3. Hai component có hai instance, dọn độc lập

~~~typescript
it('hủy panel A không làm chết subscription của panel B', () => {
  const fixtureA = TestBed.createComponent(
    AlertsHostComponent
  );
  const fixtureB = TestBed.createComponent(
    AlertsHostComponent
  );
  fixtureA.detectChanges();
  fixtureB.detectChanges();

  expect(activeSubscriptions).toBe(2);

  fixtureA.destroy();
  expect(activeSubscriptions).toBe(1);

  bus.next({
    id: 'm2',
    text: 'Chỉ B còn nhận',
    level: 'info',
  });

  expect(
    fixtureB.componentInstance.store.messages().length
  ).toBe(1);

  fixtureB.destroy();
  expect(activeSubscriptions).toBe(0);
});
~~~

Nếu store dùng `providedIn:'root'` thay cho `providers:[AlertsStore]` ở mỗi host, hai component sẽ dùng **cùng instance**, và destroy A không làm root store tự unsubscribe. Đó không phải lỗi của `onDestroy`; đó là hệ quả scope.

### 19.4. Khi stream error, không tự động reconnect

~~~typescript
it('error từ gateway cập nhật trạng thái store', () => {
  const fixture = TestBed.createComponent(
    AlertsHostComponent
  );
  fixture.detectChanges();

  bus.error(new Error('Connection lost'));

  expect(
    fixture.componentInstance.store.status()
  ).toBe('error');
  expect(activeSubscriptions).toBe(0);

  fixture.destroy();
  expect(activeSubscriptions).toBe(0);
});
~~~

Theo hợp đồng RxJS, Observable đã error sẽ kết thúc subscription. `onDestroy` gọi `unsubscribe` lần nữa là thao tác an toàn/idempotent với Subscription, nhưng **không tự kết nối lại**. Nếu sản phẩm cần reconnect, phải có policy rõ về backoff, giới hạn retry, user/session scope và teardown timers; không tạo infinite reconnect loop trong callback error không có owner.

## 20. Kiểm thử root store: deactivation khác destruction

Root store **không bị hủy** khi logout, nhưng `deactivate` phải dừng luồng và xóa state ngay. Ta có thể test bằng fake API có Subject riêng theo mỗi session epoch.

~~~typescript
// session-feed.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { Observable, Subject } from 'rxjs';
import {
  SessionFeedStore,
  ScopedFeedApi,
  FeedEntry,
} from './session-feed.store';

describe('SessionFeedStore scope lifecycle', () => {
  it('logout dừng stream A và xóa private entries', () => {
    const streamA = new Subject<FeedEntry>();
    const streamB = new Subject<FeedEntry>();

    let activeA = 0;
    let activeB = 0;

    const api: ScopedFeedApi = {
      eventsFor: (scope) => new Observable<FeedEntry>(
        (observer) => {
          if (scope.epoch === 1) {
            activeA += 1;
            const sub = streamA.subscribe(observer);
            return () => {
              sub.unsubscribe();
              activeA -= 1;
            };
          }

          activeB += 1;
          const sub = streamB.subscribe(observer);
          return () => {
            sub.unsubscribe();
            activeB -= 1;
          };
        }
      ),
    };

    TestBed.configureTestingModule({
      providers: [
        { provide: ScopedFeedApi, useValue: api },
      ],
    });

    const store = TestBed.inject(SessionFeedStore);

    store.activate({
      userId: 'A',
      tenantId: 'alpha',
      epoch: 1,
    });

    expect(activeA).toBe(1);
    streamA.next({ id: 'a1', text: 'Riêng tư A' });
    expect(store.entries().length).toBe(1);

    store.deactivate();

    // Root store còn sống nhưng data A đã bị xóa.
    expect(activeA).toBe(0);
    expect(store.status()).toBe('idle');
    expect(store.entries()).toEqual([]);
    expect(store.scope()).toBeNull();

    streamA.next({ id: 'lateA', text: 'Cũ' });
    expect(store.entries()).toEqual([]);

    store.activate({
      userId: 'B',
      tenantId: 'beta',
      epoch: 2,
    });

    expect(activeB).toBe(1);
    streamB.next({ id: 'b1', text: 'Đúng B' });

    expect(store.entries()).toEqual([
      { id: 'b1', text: 'Đúng B' },
    ]);

    store.deactivate();
    expect(activeB).toBe(0);
  });
});
~~~

Bài test này không dựa vào việc hủy TestBed để reset: **lệnh deactivate do auth workflow gọi trực tiếp**. Nó minh họa chính xác vì sao `onDestroy` của root store không được dùng như logout handler.

## 21. Kiểm thử Promise trả muộn, ngay cả khi API không tôn trọng AbortSignal

Để xác nhận `generation` guard, fake API cố tình **không từ chối Promise** khi `AbortController.abort()` được gọi.

~~~typescript
// settings.store.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  SettingsStore,
  SettingsApi,
} from './settings.store';

describe('SettingsStore async lifecycle', () => {
  it('không nhận result của A sau khi B đã được chọn',
    async () => {
      const resolvers = new Map<
        string,
        (value: {
          timezone: string;
          theme: 'light' | 'dark';
        }) => void
      >();

      const fakeApi: SettingsApi = {
        fetch: (accountId, _signal) =>
          new Promise((resolve) => {
            resolvers.set(accountId, resolve);
          }),
      };

      TestBed.configureTestingModule({
        providers: [
          SettingsStore,
          { provide: SettingsApi, useValue: fakeApi },
        ],
      });

      const store = TestBed.inject(SettingsStore);

      const pendingA = store.load('A');
      const pendingB = store.load('B');

      // B trả trước.
      resolvers.get('B')!({
        timezone: 'Asia/Ho_Chi_Minh',
        theme: 'dark',
      });
      await pendingB;

      expect(store.accountId()).toBe('B');
      expect(store.status()).toBe('ready');
      expect(store.data()?.theme).toBe('dark');

      // A vẫn resolve dù signal A đã bị abort.
      resolvers.get('A')!({
        timezone: 'UTC',
        theme: 'light',
      });
      await pendingA;

      expect(store.accountId()).toBe('B');
      expect(store.data()?.theme).toBe('dark');
    }
  );

  it('invalidate xóa state và chặn Promise cũ',
    async () => {
      let resolveA!: (value: {
        timezone: string;
        theme: 'light' | 'dark';
      }) => void;

      const fakeApi: SettingsApi = {
        fetch: (_accountId, _signal) =>
          new Promise((resolve) => {
            resolveA = resolve;
          }),
      };

      TestBed.configureTestingModule({
        providers: [
          SettingsStore,
          { provide: SettingsApi, useValue: fakeApi },
        ],
      });

      const store = TestBed.inject(SettingsStore);

      const pending = store.load('A');
      store.invalidate();

      resolveA({
        timezone: 'UTC',
        theme: 'light',
      });
      await pending;

      expect(store.status()).toBe('idle');
      expect(store.accountId()).toBeNull();
      expect(store.data()).toBeNull();
    }
  );
});
~~~

Test chỉ dùng API typed giả định trong bài; nếu backend dùng RxJS Observable thay Promise, test tương ứng nên theo dõi `unsubscribe`/`HttpTestingController`. Điều cần chứng minh là **A không được commit sau khi owner đã chuyển sang B**, không phải chỉ “gọi abort xong là chắc chắn không có callback”.

## 22. Test timer và cleanup tài nguyên không thuộc RxJS

Một timer trực tiếp có thể được kiểm thử bằng `fakeAsync`/`tick` để không đợi đồng hồ thật:

~~~typescript
import {
  Component,
  inject,
} from '@angular/core';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { ElapsedStore } from './elapsed.store';

@Component({
  standalone: true,
  providers: [ElapsedStore],
  template: '',
})
class TimerHost {
  readonly elapsed = inject(ElapsedStore);
}

it('timer dừng tăng sau khi host bị destroy', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [TimerHost],
  });

  const fixture = TestBed.createComponent(TimerHost);
  fixture.detectChanges();

  const store = fixture.componentInstance.elapsed;
  expect(store.elapsedSeconds()).toBe(0);

  tick(3100);
  expect(store.elapsedSeconds()).toBe(3);

  fixture.destroy(); // withHooks.onDestroy -> clearInterval

  const snapshot = store.elapsedSeconds();
  tick(3000);

  // Chỉ đọc Signal còn tham chiếu trong test;
  // không dùng instance đã destroy trong app thật.
  expect(store.elapsedSeconds()).toBe(snapshot);
}));
~~~

Bài kiểm thử này minh họa resource cleanup bằng timer. Trong suite thực tế, có thể thay `setInterval` bằng ClockPort/mock scheduler được inject để kiểm tra `clear`/`dispose` trực tiếp và tránh phụ thuộc môi trường SSR/browser.

### Kiểm thử browser guard

Nếu store dùng `isPlatformBrowser`, tạo test với `PLATFORM_ID` tương ứng server để bảo đảm `onInit` không tạo browser timer hoặc truy cập `document`. Không phải lúc nào một unit test JSDOM cũng phát hiện lỗi SSR nếu nó luôn giả lập browser, vì vậy chạy SSR smoke test của ứng dụng khi tính năng được deploy server-side.

## 23. Ma trận quyết định: chọn hook, owner và cơ chế cleanup

Trước khi dùng `withHooks`, hãy trả lời “**Tài nguyên thuộc ai?**” và “**Sự kiện nào phải khiến tài nguyên ngừng?**”.

| Nhu cầu | Owner hợp lý | Setup | Cleanup |
|---|---|---|---|
| Widget riêng nghe event hot | Component-scoped SignalStore | `onInit` subscribe | `onDestroy` unsubscribe |
| Root session feed qua nhiều route | Root SignalStore | `activate(scope)` sau auth | `deactivate()` khi logout; `onDestroy` khi app destroy |
| HTTP search chỉ cần query mới nhất | Feature method/`rxMethod` | Theo query mới | `switchMap` và request identity guard |
| Route project ID đổi liên tục | Feature owner theo route | Theo `route.paramMap` | `switchMap` hoặc method đổi scope |
| Timer của component | Component/store owner | `onInit` | `clearInterval` trong `onDestroy` |
| Listener phụ thuộc `visible()` | Angular effect | `effect(onCleanup)` | Khi visible đổi hoặc owner destroy |
| WebSocket dùng chung widgets | Gateway singleton | Gateway connection manager | Gateway đóng theo số consumer/owner |
| WebSocket riêng panel | Panel store/service | Browser-guarded `onInit` | `close()` trong `onDestroy` |
| Chart cần element đã render | Angular component | Render lifecycle | Component owner dispose |
| Form draft | Local Signal/FormControl/store | Form/dialog init | Cancel draft hoặc destroy |
| Save/submit nghiệp vụ | Command/Effect/backend | User intent | Server xác nhận; abort không phải rollback |
| Logout/xóa dữ liệu riêng tư | Auth coordinator | Khi auth scope invalid | Reset/cache invalidate ngay |
| SSR | Server request injector | Nguồn server-safe | Không mở browser timer/socket |
| Unit test component store | Fixture + local provider | Khi inject store | `fixture.destroy()` |
| Test root store | TestBed/root provider | Khi test inject store | `deactivate` cho logout, TestBed cleanup cho owner |

**Nguyên tắc:** tài nguyên phải dừng **trước khi store bị hủy** thì `onDestroy` không thể là cơ chế duy nhất. Tài nguyên tồn tại suốt vòng đời store thì hook phù hợp. Tài nguyên phụ thuộc giá trị Signal đổi cần method/`rxMethod`, RxJS `switchMap` hoặc `effect(onCleanup)`.

### Phân biệt NgRx SignalStore với Store.selectSignal

NgRx SignalStore (`@ngrx/signals`) khác global NgRx Store (`@ngrx/store`). `Store.selectSignal(selector)` chỉ là cách đọc global Store bằng Signal trên phiên bản hỗ trợ, **không phải lifecycle hook của SignalStore**. Không áp `withHooks` vào NgRx reducer hoặc giả định selector có `onDestroy` riêng.

### Tương thích phiên bản

API `signalStore/withState/withMethods/withHooks`, `rxMethod` và các features khác có thể khác theo phiên bản Angular/NgRx. Hãy kiểm tra các phiên bản `@ngrx/signals`, `@angular/core`, `rxjs` và peer dependencies đang cài; không dùng `as any` để “giả” có một API chưa tồn tại ở runtime.

## 24. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Event bị lặp | Hai nơi cùng subscribe hoặc mỗi Refresh tạo subscription mới | Một owner setup; test đếm subscriptions |
| Rời component nhưng stream vẫn chạy | Store ở root, không phải component | Chọn provider scope đúng hoặc `pause()/disconnect()` |
| User B thấy data A | Chờ root `onDestroy` mới reset | Auth coordinator `deactivate` ngay lúc logout |
| Root connection vẫn nghe A | Không dừng stream khi auth đổi | Disconnect transport và reset scope |
| Click Refresh mở nhiều luồng | Method subscribe mà không dọn lượt trước | `switchMap` hoặc replace Subscription |
| Route đổi ID mà data cũ còn | `onInit` chỉ chạy một lần | Route param stream → method/`rxMethod` |
| Tab ẩn nhưng timer vẫn chạy | Component không bị destroy | Explicit pause/effect theo visibility |
| Destroy panel A làm B mất socket | A close singleton của gateway | Gateway quản lý socket, A chỉ unsubscribe |
| Không thấy onInit chạy | Store provide nhưng chưa ai inject | Xác nhận DI consumer thật sự tạo instance |
| onDestroy không chạy lúc browser đóng | Unload/crash không có guarantee | Không dùng hook để commit nghiệp vụ |
| `inject()` báo thiếu context | Gọi trong callback async/click | Inject sớm trong factory |
| `takeUntilDestroyed()` lỗi | Không có DestroyRef lúc gọi | Inject sớm, truyền `destroyRef` tường minh |
| Timer vẫn chạy sau destroy | Quên `clearInterval` | Giữ handle và cleanup hook |
| Listener không được remove | Hai callback khác reference | Giữ cùng handler reference |
| WebSocket reconnect sau logout | Retry timer không có owner/scope guard | Hủy retry và disconnect theo session |
| Một HTTP error làm search ngừng nhận query | Catch error sai tầng | `tapResponse`/`catchError` trong inner |
| GET A ghi đè B | Thiếu ID/epoch | `switchMap` và guard trước `patchState` |
| Promise A vẫn ghi sau abort | API không tôn trọng AbortSignal | Generation/disposed/scope guard |
| POST abort nhưng server vẫn tạo đơn | Nhầm abort với rollback | Idempotency và reconcile status |
| SSR báo `window is not defined` | Browser globals onInit không guard | `isPlatformBrowser` |
| Chart init khi element chưa có | Xem store init là render hook | Dùng component render lifecycle |
| Computed mở subscribe | Projector có side effect | Computed thuần, subscribe ở owner |
| Clear state nhưng stream replay A | Cache replay không invalid theo phiên | Partition/invalidate cache theo auth |
| Hai panel tạo hai subscriptions bị gọi là leak | Hai component-scoped instances hợp lệ | So subscriber count với số owner sống |
| Store mất state khi rời màn hình | Provider quá hẹp | Dùng scope rộng hơn khi thực sự cần |
| Tạo Effect mỗi lần click | Thiếu vòng đời EffectRef | Tạo effect một lần trong DI hoặc destroy rõ |
| Không biết tài nguyên nào phải dọn | Subscription/timer/socket trộn vào UI state | Kiểm kê resource và ownership |

### Quy trình chẩn đoán 10 bước

1. Kiểm tra provider scope: root, route hay component.
2. Xác định có bao nhiêu instance và ai inject chúng.
3. Đếm subscription/connection khi tạo/hủy owner.
4. Kiểm tra onInit hoặc method có đăng ký trùng không.
5. Kiểm tra onDestroy/DestroyRef dọn đúng scope.
6. Kiểm tra logout, route param change, tab hidden — sự kiện **không nhất thiết destroy store**.
7. Kiểm tra request ID/epoch/scope trước khi ghi state bất đồng bộ.
8. Kiểm tra gateway có giữ tài nguyên dùng chung cho consumer khác không.
9. Kiểm tra SSR và thời điểm DOM sẵn sàng.
10. Viết test cho happy path, error, destroy, hai owners và callback lỗi thời.

Đừng “sửa leak” bằng cách chuyển mọi store thành root — cách đó làm subscriptions sống lâu hơn. Đừng chuyển mọi store sang component nếu state cần chia sẻ qua nhiều route. **Provider scope phải phản ánh vòng đời nghiệp vụ**, rồi cleanup đúng tài nguyên.

## 25. Bài thực hành: hai panel, một gateway và hai phiên đăng nhập

Dùng các model đã xây dựng trong bài, không phụ thuộc hệ thống bên ngoài. Ứng dụng Angular học tập có **AlertsPanel A** và **AuditPanel B**, mỗi panel khai báo `providers:[AlertsStore]`. Cả hai subscribe vào cùng gateway root phát các sự kiện thông báo. Ứng dụng còn có `SessionFeedStore` ở root cho dữ liệu riêng tư theo phiên.

### Dữ kiện

- Gateway phát tuần tự:
  - `m1 = {id:'m1',text:'Tác vụ hoàn thành',level:'info'}`.
  - `m2 = {id:'m2',text:'Cần duyệt',level:'warning'}`.
  - `m3 = {id:'m3',text:'Đã đồng bộ',level:'info'}`.
- Mỗi `AlertsStore` giữ tối đa 50 thông báo và bỏ event trùng ID **đang còn trong bộ đệm**.
- Ban đầu A và B đều mở, với hai store instances riêng.
- Gateway phát m1, m2; A bị đóng/destroy; gateway phát m3; sau đó A được mở lại thành một component instance mới.
- Root `SessionFeedStore` lần lượt active phiên A `{userId:'A',tenantId:'alpha',epoch:4}`, logout, rồi active phiên B `{userId:'B',tenantId:'beta',epoch:5}`.
- Promise lấy cấu hình A có thể trả về sau khi app đã chuyển sang B; giả định implementation **không tôn trọng AbortSignal**.
- Ứng dụng còn một GET search latest-only và một POST submit nghiệp vụ; không đánh đồng việc unsubscribe hai loại này.
- Ứng dụng có SSR; server không được mở WebSocket hoặc interval của browser.

### Phần A — Vòng đời của panel

1. Khi cả A và B cùng mở, có bao nhiêu subscription từ hai stores tới gateway?
2. Sau m1, m2, `messages.length` và `warningCount` của từng store là bao nhiêu?
3. Đóng A, còn mấy subscriptions? Có nên đóng gateway root không?
4. Sau khi gateway phát m3, B có bao nhiêu thông báo? A có được nhận m3 không?
5. Mở lại A tạo store instance mới: `onInit` sẽ chạy ở đâu và danh sách mặc định có gì?
6. Nếu cả hai panel dùng **cùng root store** thay cho providers cục bộ, số subscription và việc đóng A thay đổi thế nào?
7. Gateway phát lại m2 khi B đang giữ m2; `accept` có thêm một bản sao không?
8. Nếu gateway replay m1 sau khi m1 đã bị đẩy ra ngoài bộ đệm 50 items, cơ chế dedup demo còn nhớ m1 không?

### Phần B — Đổi phiên khi root store vẫn sống

| Mốc | Sự kiện |
|---|---|
| t=0 ms | `activate(A,alpha,epoch4)` |
| t=20 ms | Feed A phát event `a1` |
| t=50 ms | Logout, coordinator gọi `deactivate()` |
| t=70 ms | `activate(B,beta,epoch5)` |
| t=90 ms | Feed B phát event `b1` |
| t=120 ms | Promise thuộc A resolve muộn |
| t=160 ms | B chuyển sang route khác |
| t=180 ms | A đăng nhập lại alpha, `epoch6` |

Câu hỏi:

1. Có thể đợi root `onDestroy` để xóa a1 ở t=50 không?
2. Ở t=50, cần giải phóng gì và reset state nào?
3. Sau t=90, feed root có thể chứa dữ liệu nào?
4. Ở t=120, cần guard những identity nào trước `patchState`?
5. Chuyển route ở t=160 có khiến root store bị destroy không?
6. Ở t=180, callback epoch4 có được ghi dữ liệu cho phiên A epoch6 không?
7. Với `HttpClient.get`, unsubscribe chứng minh được gì và **không** chứng minh được gì?

### Phần C — Chọn công cụ tương ứng

| Nhu cầu | Chọn API hoặc cơ chế |
|---|---|
| Hot Subject sống bằng panel | `withHooks.onInit/onDestroy` hoặc `takeUntilDestroyed` |
| Stream phụ thuộc projectId đổi khi panel còn sống | `switchMap` hoặc `effect(onCleanup)` |
| Timer của panel khi destroy | `clearInterval` |
| Root feed ngừng ngay lúc logout | `deactivate()` |
| GET search latest-only | `rxMethod` + `switchMap` + request identity guard |
| Promise không tôn trọng abort | `AbortController` + generation/scope/disposed guard |
| WebSocket chia sẻ giữa nhiều panels | Gateway/connection manager sở hữu socket |
| DOM chart cần element đã sẵn sàng | Component render lifecycle |
| POST gửi giao dịch | Idempotency, backend status và reconciliation |
| Browser timer khi SSR | `isPlatformBrowser` trước setup |

### Phần D — Nhiệm vụ lập trình

1. Cài `AlertsStore` gồm `withState/withComputed/withMethods/withHooks`, giữ subscription trong closure.
2. Cài hai panel mỗi cái `providers:[AlertsStore]`, template dùng `messages()` và `warningCount()`.
3. Tạo fake `counted$` để test `activeSubscriptions` tăng từ 0 lên 1, rồi về 0 sau `fixture.destroy()`.
4. Tạo hai fixtures cùng lúc, destroy một fixture và xác nhận fixture còn lại vẫn nhận message.
5. Cài root `activate/deactivate`, test logout xóa entries **trước khi root injector bị hủy**.
6. Tạo fake Promise: A bắt đầu trước, B bắt đầu sau nhưng B trả trước; A trả muộn. Assert state cuối giữ data B.
7. Test cleanup `setInterval` hoặc listener với fake clock/event source.
8. Test môi trường `PLATFORM_ID='server'` không mở browser timer/WebSocket.
9. Với GET search, đặt error handling trong inner HTTP để lỗi một query không phá workflow.
10. Giải thích tại sao không dùng `onDestroy` của panel để xác nhận “thanh toán đã hủy” ở server.

### Đáp án tự đối chiếu — hai panel

- Ban đầu có **2 subscriptions**, vì hai panel sở hữu hai SignalStore instances.
- Sau m1, m2: **mỗi panel có 2 thông báo**, trong đó **1 warning**.
- Destroy A: còn **1 subscription** cho B; gateway root vẫn sống.
- Sau m3: B có **3 thông báo**, `warningCount=1`; A đã unsubscribe nên không nhận m3.
- Mở lại A: instance mới chạy `onInit` khi được inject, danh sách khởi tạo **rỗng** nếu gateway chỉ là hot Subject không replay và không có persisted data.
- Nếu dùng root store chia sẻ, thường chỉ có **1 subscription của root instance**, cả hai panel đọc cùng history; destroy A không hủy root store/stream.
- Event m2 lặp với ID đang có bị bỏ qua. Nhưng dedup demo chỉ quét **tối đa 50 entries hiện giữ**; không bảo đảm exactly-once qua mọi lịch sử.

### Đáp án tự đối chiếu — phiên và request

- t=50 **không chờ onDestroy root**. `deactivate` unsubscribe stream A, clear entries và scope; các caches riêng tư khác cũng phải invalidate theo auth boundary.
- t=90 chỉ `b1` thuộc phiên B được giữ; `a1` đã bị xóa khỏi root feed.
- t=120 phải guard `userId/tenantId/epoch` và thêm request/operation identity nếu response phụ thuộc một lượt request cụ thể. Abort có thể không được API thực thi.
- t=160 root store vẫn có thể sống; route navigation không phải logout.
- t=180 callback của epoch4 bị từ chối dù user/tenant Alpha giống nhau, vì epoch6 là phiên mới.
- Unsubscribe GET có thể dừng theo dõi/abort phía client, nhưng **không chứng minh backend chưa nhận hoặc chưa xử lý GET**.
- Với POST đã gửi, chỉ backend có thể xác nhận commit/cancel; dùng idempotency hoặc reconcile status khi kết quả client không chắc chắn.

### Đáp án tự đối chiếu — chọn cleanup

**Nguồn gắn với panel:** setup hook và teardown khi destroy. **Nguồn phụ thuộc project ID đổi:** replace inner qua `switchMap` hoặc effect `onCleanup`. **Nguồn root phụ thuộc auth:** reset bằng command ngay tại logout. **Timers/listeners:** clear/remove với handle/reference đúng. **Promise:** abort nếu có, luôn guard callback cũ. **Browser/DOM:** chọn platform và render lifecycle đúng.

**Tiêu chí đạt:** sau mỗi thay đổi owner hoặc auth scope, có thể chứng minh không còn resource sai phạm vi và không có callback thuộc lượt cũ được phép sửa state hiện hành.

## 26. Checklist trước khi bàn giao feature hooks

- [ ] Xác định store được provide ở component, route, feature hay root?
- [ ] Biết khi nào instance thực sự được inject/tạo, không nhầm đăng ký provider với onInit?
- [ ] `onInit` chỉ dùng cho thiết lập thuộc lifecycle store, không được dùng như Refresh command?
- [ ] `onDestroy` chỉ được kỳ vọng khi DI owner thật sự destroy?
- [ ] Logout, đổi tenant, đổi route ID, tab hidden có cơ chế dừng riêng khi store vẫn sống?
- [ ] Dependencies được `inject` tại factory/injection context, không ở async callback?
- [ ] Mỗi subscription có một owner teardown, không subscribe lặp trong getter/computed?
- [ ] `takeUntilDestroyed` dùng đúng `DestroyRef` scope, không vô tình bám root nếu tài nguyên thuộc panel?
- [ ] Nguồn `interval/valueChanges/Subject/WebSocket` được dọn theo vòng đời thiết kế?
- [ ] Timer `clearInterval` và event listener `removeEventListener` dùng đúng handle/callback?
- [ ] Component không tự close WebSocket/Subject do gateway chung sở hữu?
- [ ] `computed` không tạo HTTP, dispatch hay subscription mới?
- [ ] Có phân biệt `withHooks`, `effect(onCleanup)` và `rxMethod` theo loại thay đổi?
- [ ] Search mới có concurrency/cancellation policy; hiểu debounce không đồng nghĩa hủy tức thì?
- [ ] HTTP errors được xử lý trong inner pipeline để workflow tiếp tục sau lỗi?
- [ ] Promise dùng AbortSignal nếu API hỗ trợ và có generation/scope guard khi response muộn?
- [ ] `onDestroy` không được coi là rollback đã xác nhận ở server?
- [ ] Root store có `deactivate/invalidate` để reset private data ngay tại logout?
- [ ] Callback async kiểm tra user/tenant/sessionEpoch/request identity trước `patchState`?
- [ ] Replay buffers, query caches, persisted Store cùng tuân theo isolation khi đổi user?
- [ ] Route reuse và dialog/tab hidden đã được test đúng với router/UI library thật?
- [ ] Browser timers/DOM/WebSocket được guard SSR?
- [ ] Tác vụ chart/DOM được khởi tạo sau render ở component owner phù hợp?
- [ ] Test có subscriber counters chứng minh `fixture.destroy` dọn resources?
- [ ] Test hai stores component-scoped dọn độc lập, không đóng nguồn shared?
- [ ] Test root logout không đợi `onDestroy`?
- [ ] Test Promise A đến muộn không ghi đè state B?
- [ ] Đã đối chiếu Angular/NgRx/RxJS versions với APIs `withHooks` và `rxMethod`?
- [ ] Không thêm `onDestroy` rỗng chỉ để “đủ mẫu” khi store không sở hữu tài nguyên?

**Kết luận:** `withHooks.onInit` và `withHooks.onDestroy` liên kết setup/cleanup với **vòng đời thực của NgRx SignalStore instance**. Store thuộc component có thể dọn subscription, timer và observer khi component bị hủy; store thuộc root cần lệnh **deactivate/reset theo phiên** để không giữ dữ liệu cũ khi logout. Với tài nguyên phụ thuộc tham số đổi, dùng `effect(onCleanup)` hoặc RxJS `switchMap`; với HTTP/Promise, so request/scope identity trước mọi cập nhật state. **Thiết kế reactive đúng không chỉ tạo được stream, mà còn chứng minh ai sở hữu, khi nào nó dừng và kết quả nào còn hợp lệ.**

### Tài liệu tham khảo

- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)
- [NgRx — SignalStore lifecycle hooks](https://ngrx.io/guide/signals/signal-store#lifecycle-hooks)
- [NgRx — Signals RxJS integration](https://ngrx.io/guide/signals/rxjs-integration)
- [NgRx — SignalStore API](https://ngrx.io/api/signals)
- [NgRx — rxMethod](https://ngrx.io/api/signals/rxjs-interop/rxMethod)
- [NgRx — Store](https://ngrx.io/guide/store)
- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Effect cleanup](https://angular.dev/guide/signals#effect-cleanup-functions)
- [Angular — DestroyRef](https://angular.dev/api/core/DestroyRef)
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed)
- [Angular — DI hierarchy](https://angular.dev/guide/di/hierarchical-dependency-injection)
- [Angular — Component lifecycle](https://angular.dev/guide/components/lifecycle)
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests)
- [Angular — HTTP testing](https://angular.dev/guide/http/testing)
- [Angular — SSR](https://angular.dev/guide/ssr)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil)
- [RxJS — catchError](https://rxjs.dev/api/operators/catchError)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — removeEventListener](https://developer.mozilla.org/en-US/docs/Web/API/EventTarget/removeEventListener)
- [MDN — WebSocket.close](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket/close)











