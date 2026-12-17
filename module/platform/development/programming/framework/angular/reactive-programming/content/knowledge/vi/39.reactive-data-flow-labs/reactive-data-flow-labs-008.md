# Tạo SignalStore kết hợp computed với luồng bất đồng bộ

Một màn hình Angular hiển thị danh mục thiết bị cho thuê theo **workspace** và **từ khóa tìm kiếm**. Sau khi server trả danh sách, người dùng có thể bật tùy chọn **chỉ hiện thiết bị còn hàng** hoặc lọc theo **nhóm thiết bị** mà không gọi lại API. Khi đổi từ khóa giữa lúc HTTP GET còn pending, kết quả cũ không được ghi đè kết quả mới. Khi API lỗi, màn hình phải hiển thị trạng thái thất bại rồi cho phép thử lại. Khi component đóng, subscription thuộc store của component phải được giải phóng.

Bài thực hành này xây dựng một **NgRx SignalStore** với `withState`, `withComputed`, `withMethods` và `rxMethod`. Hai loại luồng cần được tổ chức khác nhau:

- **Current state và derived state:** query, workspace, bộ lọc cục bộ, trạng thái request và danh sách nhìn thấy; biểu diễn bằng Signals và `computed`.
- **Side effects bất đồng bộ:** mỗi intent tìm kiếm, subscription HTTP, lỗi và việc hủy yêu cầu cũ; điều phối bằng RxJS ở ranh giới `rxMethod`.

Bài nằm trong chương **Thực hành tổng hợp** của module **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Các mã thiết bị, workspace và API sau đây là **dữ liệu học tập giả định**. Không có dữ kiện thực hành bổ sung hoặc ràng buộc đặc biệt ngoài chủ đề đã giao.

## 1. Mục tiêu và tiêu chí hoàn thành lab

Sau bài này, bạn có thể:

1. Xác định ranh giới giữa **remote state**, **local UI filters**, **derived state** và **command stream**.
2. Dùng `signalStore`, `withState`, `withComputed`, `withMethods` để thiết kế một store có nguồn dữ liệu rõ.
3. Biểu diễn HTTP lifecycle bằng discriminated union `idle/loading/ready/failure` thay vì nhiều boolean mâu thuẫn.
4. Viết `computed` để tạo danh sách hiển thị, tổng số kết quả, số mục còn hàng và trạng thái UI mà không phát thêm HTTP.
5. Dùng `rxMethod` + `switchMap` để xử lý intent tìm kiếm, hủy request đang pending khi có intent mới hoặc reset.
6. Giữ `catchError` ở đúng **inner Observable**, bảo đảm một lỗi không làm ngừng xử lý lần tìm sau.
7. Phân biệt kết quả rỗng hợp lệ với lỗi mạng và response sai hợp đồng.
8. Kiểm tra response thuộc workspace/query/requestId đang hoạt động trước khi commit state.
9. Sử dụng dependency injection để thay HTTP adapter bằng fake có thể tự chọn thời điểm phát dữ liệu.
10. Test SignalStore tại nhiều mốc: trước request, trong lúc pending, success, failure, retry, cancel và destroy.
11. Test adapter HTTP bằng `HttpTestingController` để xác minh query parameters, lỗi 503 và cancellation.
12. Kết nối SignalStore với standalone OnPush component mà không tạo hai owners hoặc subscribe thủ công.
13. Phân biệt `rxMethod` gọi với **giá trị command** và gọi với một **Signal/Observable source**; nhận diện những khác biệt về scheduling/coalescing.
14. Vận dụng các nguyên tắc tương tự trong một feature NgRx Store/Effects hoặc SignalStore phức tạp hơn.
15. Tự đánh giá bài lab với một timeline nhiều thao tác và checklist về correctness, vòng đời và hiệu năng.

**Đầu ra mong muốn:** một store có public API `setQuery`, `setOnlyAvailable`, `setCategory`, `search`, `retry`, `changeWorkspace`, `reset`; các Signals `remote`, `visibleItems`, `totalResults`, `visibleCount`, `loading`, `errorText`; và bộ test chứng minh không bị lỗi race/cancel/stale state.

## 2. Bài toán dữ liệu: nguồn nào thuộc về ai?

### 2.1. Dòng dữ liệu

```mermaid
flowchart TD
    UI[Angular OnPush Component] -->|search / retry / reset| M[SignalStore withMethods]
    UI -->|setCategory / setOnlyAvailable| M
    M -->|patchState| S[withState: query, workspace, local filters, remote]
    M -->|LoadCommand| R[rxMethod: switchMap]
    R -->|Observable GET| API[InventoryGateway]
    API -->|next / error| R
    R -->|guard requestId + key| S
    S --> C[withComputed: visibleItems, totals, loading, errorText]
    C -->|Signal read| UI
```

`withComputed` **không tự subscribe HTTP**. Nó chỉ đọc state mà store đã cập nhật. Còn `rxMethod` là nơi event/command đi qua pipeline bất đồng bộ.

### 2.2. Bốn nhóm dữ liệu

| Nhóm | Ví dụ | Chủ sở hữu | Có mở HTTP khi thay đổi không? |
| --- | --- | --- | --- |
| Remote query key | `workspaceId`, `query` | SignalStore | Chỉ khi người dùng phát command `search` |
| Local filter | `onlyAvailable`, `category` | SignalStore | **Không**; lọc trên response hiện có |
| Remote request lifecycle | `idle/loading/ready/failure` | SignalStore, cập nhật bởi `rxMethod` | Được cập nhật bởi tiến trình HTTP |
| Derived UI | `visibleItems`, `visibleCount`, `errorText` | `withComputed` | **Không**; tính lại theo Signals |

Nếu cứ gọi API mỗi khi bật “chỉ còn hàng”, bạn đã chuyển một phép lọc đơn giản thành remote side effect không cần thiết. Ngược lại, nếu thay `query` mà không tạo search command (theo policy nút Tìm của lab), **không** nên khẳng định HTTP đã mở.

### 2.3. Một source of truth

Không vừa lưu `items` ở private `BehaviorSubject`, vừa lưu `items` trong SignalStore, rồi dùng một Angular `effect` để sao chép qua lại. Trong lab này, **remote union state** là một nguồn sự thật duy nhất cho dữ liệu server hiện hành; `visibleItems` được suy ra từ đó. Phần UI chỉ đọc state và phát intent.

## 3. Dữ liệu giả định và hợp đồng API

### 3.1. Thiết bị

```ts
export type EquipmentCategory = 'camera' | 'lens' | 'light';
export type CategoryFilter = EquipmentCategory | 'all';

export type Equipment = Readonly<{
  id: string;
  name: string;
  workspaceId: string;
  category: EquipmentCategory;
  available: boolean;
}>;

export const CAMERA_A: Equipment = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  workspaceId: 'W1',
  category: 'camera',
  available: true,
};

export const LENS_B: Equipment = {
  id: 'LENS-B',
  name: 'Ống kính B',
  workspaceId: 'W1',
  category: 'lens',
  available: false,
};

export const LIGHT_C: Equipment = {
  id: 'LIGHT-C',
  name: 'Đèn C',
  workspaceId: 'W1',
  category: 'light',
  available: true,
};

export const LIGHT_W2: Equipment = {
  id: 'LIGHT-W2',
  name: 'Đèn tại workspace W2',
  workspaceId: 'W2',
  category: 'light',
  available: true,
};

export const W1_KIT: readonly Equipment[] = [
  CAMERA_A,
  LENS_B,
  LIGHT_C,
];
```

**Dữ kiện để tự kiểm tra:** giả sử server trả `W1_KIT` cho query `'kit'` ở W1. Tổng số kết quả = 3; số mục còn hàng trong dữ liệu gốc = 2; lọc `onlyAvailable=true` còn 2; thêm `category='camera'` còn 1. Không cộng giá trị của các kịch bản test độc lập.

### 3.2. Search key là giá trị bất biến

```ts
export type SearchKey = Readonly<{
  workspaceId: string;
  query: string;
}>;

export function sameKey(a: SearchKey, b: SearchKey): boolean {
  return a.workspaceId === b.workspaceId &&
    a.query === b.query;
}
```

Trong lab, một command `search()` chụp snapshot của cả workspace và query tại thời điểm người dùng yêu cầu. Không để callback HTTP tới muộn tự đọc một query mới rồi gắn kết quả cũ vào key mới.

### 3.3. Ranh giới adapter

```ts
import { InjectionToken } from '@angular/core';
import type { Observable } from 'rxjs';

export interface InventoryGateway {
  search(key: SearchKey): Observable<unknown>;
}

export const INVENTORY_GATEWAY =
  new InjectionToken<InventoryGateway>('INVENTORY_GATEWAY');
```

`Observable<unknown>` được dùng có chủ ý: dữ liệu từ mạng **chưa đáng tin** cho tới khi parse/validate. Một số codebase đặt validation trong gateway; đó cũng là lựa chọn hợp lệ nếu contract của port là `Observable<readonly Equipment[]>` đã được chuẩn hóa.

### 3.4. Adapter HTTP production

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

@Injectable()
export class HttpInventoryGateway implements InventoryGateway {
  private readonly http = inject(HttpClient);

  search(key: SearchKey): Observable<unknown> {
    return this.http.get<unknown>(
      '/api/inventory/search',
      {
        params: {
          workspaceId: key.workspaceId,
          q: key.query,
        },
      },
    );
  }
}
```

Giả định server xác thực người dùng và quyền đọc đối với `workspaceId`; phía client chỉ có thể kiểm tra lại scope của payload để tránh hiển thị nhầm. **Không coi kiểm tra `workspaceId` trên client là authorization của backend.**

## 4. State union để tránh loading/error mâu thuẫn

### 4.1. Trạng thái remote có correlation

```ts
export type FailureKind =
  | 'network'
  | 'unauthorized'
  | 'invalid-response';

export type RemoteState =
  | Readonly<{ tag: 'idle' }>
  | Readonly<{
      tag: 'loading';
      requestId: number;
      key: SearchKey;
    }>
  | Readonly<{
      tag: 'ready';
      requestId: number;
      key: SearchKey;
      items: readonly Equipment[];
    }>
  | Readonly<{
      tag: 'failure';
      requestId: number;
      key: SearchKey;
      kind: FailureKind;
      message: string;
    }>;

export type InventoryLabState = Readonly<{
  workspaceId: string;
  query: string;
  onlyAvailable: boolean;
  category: CategoryFilter;
  remote: RemoteState;
}>;

export const INITIAL_STATE: InventoryLabState = {
  workspaceId: 'W1',
  query: '',
  onlyAvailable: false,
  category: 'all',
  remote: { tag: 'idle' },
};
```

Nhờ union state, không thể đồng thời có `loading=true` và `error=true` trong cùng `remote`. `ready` với `items=[]` là một kết quả **thành công rỗng**; `failure` là lỗi thực sự.

### 4.2. Bảng chuyển trạng thái chính

| State hiện tại | Command/Outcome | State tiếp theo | Ghi chú |
| --- | --- | --- | --- |
| `idle` | `search()` với query rỗng | `idle` | Không gọi HTTP |
| Bất kỳ | `search()` với query có giá trị | `loading(id,key)` | `switchMap` thay inner cũ |
| `loading(id,key)` | response hợp lệ cùng id/key | `ready(id,key,items)` | Có thể `items=[]` |
| `loading(id,key)` | HTTP error hoặc validation error cùng id/key | `failure(id,key,kind)` | Outer command stream còn sống |
| `failure` | `retry()` | `loading(newId,key)` | Một request mới |
| `loading(A)` | `search(B)` | `loading(B)` | A bị unsubscribe |
| `loading(A)` | `reset()` | `idle` | A bị unsubscribe |
| Bất kỳ | `changeWorkspace(W2)` | `idle` | Xóa query/local filters, cancel request |
| Bất kỳ | `setOnlyAvailable(...)` | Giữ `remote` cũ | Chỉ derived list thay đổi |
| Bất kỳ | `setCategory(...)` | Giữ `remote` cũ | Không có HTTP mới |

**Invariant:** outcome chỉ được commit nếu `remote.tag==='loading'`, `requestId` đúng và `SearchKey` khớp. Với một owner có nhiều tabs, generation ID còn phải đủ duy nhất trong phạm vi owner.

### 4.3. Vì sao không dùng ba writable fields độc lập?

```ts
// Dễ sinh trạng thái trái nhau:
const loading = signal(false);
const error = signal<string | null>(null);
const items = signal<Equipment[]>([]);
```

Nếu request A bị hủy và `finalize` đặt `loading=false` sau khi B đã bắt đầu, các booleans có thể lệch nhau. Một union cho phép thay **một ảnh chụp remote state** duy nhất, rồi `computed` suy ra loading/error/items.

## 5. Validation response và error classifier

### 5.1. Parse dữ liệu `unknown` tại boundary

```ts
export class InvalidInventoryResponse extends Error {
  constructor() {
    super('INVALID_INVENTORY_RESPONSE');
    this.name = 'InvalidInventoryResponse';
  }
}

export function isEquipment(value: unknown): value is Equipment {
  if (!value || typeof value !== 'object') return false;

  const x = value as Partial<Equipment>;

  return typeof x.id === 'string' &&
    x.id.trim().length > 0 &&
    typeof x.name === 'string' &&
    x.name.trim().length > 0 &&
    typeof x.workspaceId === 'string' &&
    x.workspaceId.trim().length > 0 &&
    (x.category === 'camera' ||
      x.category === 'lens' ||
      x.category === 'light') &&
    typeof x.available === 'boolean';
}

export function parseEquipment(
  response: unknown,
  key: SearchKey,
): readonly Equipment[] {
  if (!Array.isArray(response) ||
      !response.every(isEquipment)) {
    throw new InvalidInventoryResponse();
  }

  const items: readonly Equipment[] = response;

  if (items.some(item => item.workspaceId !== key.workspaceId)) {
    throw new InvalidInventoryResponse();
  }

  return items.map(item => ({ ...item }));
}
```

`parseEquipment([])` hợp lệ: không có thiết bị nào khớp query. Nhưng `null`, object bọc sai cấu trúc hoặc một phần tử thiếu field là **invalid-response**. Hàm copy từng item để state không giữ trực tiếp reference mutable của fake/test adapter; nếu domain có nested mutable fields, cần thêm immutable boundary tương ứng.

### 5.2. Phân loại lỗi không tiết lộ server payload

```ts
import { HttpErrorResponse } from '@angular/common/http';

export function classifyError(error: unknown): FailureKind {
  if (error instanceof InvalidInventoryResponse) {
    return 'invalid-response';
  }

  if (error instanceof HttpErrorResponse &&
      (error.status === 401 || error.status === 403)) {
    return 'unauthorized';
  }

  return 'network';
}

export const ERROR_MESSAGES: Readonly<
  Record<FailureKind, string>
> = {
  network: 'Không tải được danh sách. Hãy thử lại.',
  unauthorized: 'Bạn không có quyền xem dữ liệu này.',
  'invalid-response': 'Phản hồi dữ liệu không hợp lệ.',
};
```

Trong ví dụ, lỗi runtime không rõ nguyên nhân cũng được map sang `network` để duy trì UI flow; production cần telemetry phân biệt lỗi transport và lỗi code mà không log payload nhạy cảm. `HttpClient.get<T>` chỉ đặt generic TypeScript, **không validate JSON**.

## 6. Khung SignalStore: `withState` và `withComputed`

### 6.1. Imports và bước tạo store

```ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  EMPTY,
  catchError,
  defer,
  map,
  switchMap,
  tap,
} from 'rxjs';

// Khai báo InventoryLabStore đầy đủ ở mục 7.
// signalStore được provide theo component/feature,
// không mặc nhiên dùng providedIn: 'root'.
```

`withState` expose Signals đọc state slices; `withComputed` tạo những selectors reactive thuần; `withMethods` chứa commands/side effects; `rxMethod` kết nối một command input với RxJS pipeline và tự gắn subscription với vòng đời injector của store.

### 6.2. Derived state có semantics rõ

```ts
// Phần này sẽ được lắp trong signalStore:
withComputed(({ remote, onlyAvailable, category }) => ({
  visibleItems: computed(() => {
    const r = remote();

    if (r.tag !== 'ready') {
      return [] as readonly Equipment[];
    }

    return r.items.filter(item =>
      (!onlyAvailable() || item.available) &&
      (category() === 'all' || item.category === category()),
    );
  }),

  totalResults: computed(() => {
    const r = remote();
    return r.tag === 'ready' ? r.items.length : 0;
  }),

  availableResults: computed(() => {
    const r = remote();
    return r.tag === 'ready'
      ? r.items.filter(x => x.available).length
      : 0;
  }),

  visibleCount: computed(() => {
    const r = remote();

    if (r.tag !== 'ready') return 0;

    return r.items.filter(item =>
      (!onlyAvailable() || item.available) &&
      (category() === 'all' || item.category === category()),
    ).length;
  }),

  loading: computed(() => remote().tag === 'loading'),

  errorText: computed(() => {
    const r = remote();
    return r.tag === 'failure' ? r.message : null;
  }),
}))
```

Ở trên, `visibleCount` tính filter một lần nữa để minh họa một implementation độc lập. Trong store thật, ta sẽ **tránh lặp** bằng một `withComputed` kế tiếp đọc `visibleItems()` để tính count. NgRx SignalStore features được kết hợp tuần tự; feature sau có thể đọc computed signals mà feature trước expose.

### 6.3. Không nhầm kết quả từ server và kết quả nhìn thấy

- `totalResults=3` khi server trả W1_KIT.
- `availableResults=2` là số thiết bị còn hàng trong **toàn bộ response**.
- `visibleCount=1` khi local filters bật `onlyAvailable=true` và chọn `category='camera'`.
- Toggle local filter **không sửa `remote.items`**; khi tắt filter, ba items cũ vẫn còn để hiển thị.

`withComputed` cần thuần: không gọi `gateway.search`, không `patchState`, không tạo HTTP trong getter. Derived Signals có memoization và được đánh giá theo dependency; chúng không cam kết tính lại đúng một lần cho mỗi command hoặc mỗi lượt template check.

## 7. Hoàn thiện SignalStore: computed + rxMethod bất đồng bộ

Đây là implementation chính của lab. Ghép nó với `Equipment`, `InventoryGateway`, `SearchKey`, `RemoteState`, `InventoryLabState`, `INITIAL_STATE`, `parseEquipment`, `classifyError` và `ERROR_MESSAGES` đã định nghĩa ở mục 3–5.

### 7.1. Command riêng cho mở GET và hủy GET

```ts
type LoadCommand =
  | Readonly<{
      kind: 'load';
      key: SearchKey;
      requestId: number;
    }>
  | Readonly<{ kind: 'cancel' }>;
```

Dùng command `cancel` thay vì hủy bằng cách tự unsubscribe một RxJS Subscription từ bên ngoài. Vì command vẫn đi qua `switchMap`, nó vừa hủy inner hiện hành vừa có thể đưa remote state về `idle`. Quan trọng: không dùng `takeUntil` trên toàn bộ stream lắng nghe commands; làm vậy dễ khiến một lần cancel chấm dứt khả năng tìm kiếm tiếp.

### 7.2. Store đầy đủ

```ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  EMPTY,
  catchError,
  defer,
  map,
  pipe,
  switchMap,
  tap,
} from 'rxjs';

export const InventoryLabStore = signalStore(
  withState<InventoryLabState>({ ...INITIAL_STATE }),

  // Phần 1: remote state -> visible items và UI metadata.
  withComputed(({ remote, onlyAvailable, category }) => ({
    visibleItems: computed(() => {
      const r = remote();

      if (r.tag !== 'ready') {
        return [] as readonly Equipment[];
      }

      const availableOnly = onlyAvailable();
      const selectedCategory = category();

      return r.items.filter(item =>
        (!availableOnly || item.available) &&
        (selectedCategory === 'all' ||
          item.category === selectedCategory),
      );
    }),

    totalResults: computed(() => {
      const r = remote();
      return r.tag === 'ready' ? r.items.length : 0;
    }),

    availableResults: computed(() => {
      const r = remote();
      return r.tag === 'ready'
        ? r.items.filter(item => item.available).length
        : 0;
    }),

    loading: computed(() => remote().tag === 'loading'),

    errorText: computed(() => {
      const r = remote();
      return r.tag === 'failure' ? r.message : null;
    }),
  })),

  // Phần 2: đọc computed ở feature trước,
  // tránh lặp logic lọc một lần nữa.
  withComputed(({ visibleItems }) => ({
    visibleCount: computed(() => visibleItems().length),
  })),

  withMethods((
    store,
    gateway = inject(INVENTORY_GATEWAY),
  ) => {
    let nextRequestId = 0;

    const load = rxMethod<LoadCommand>(pipe(
      switchMap(command => {
        // switchMap đã unsubscribe inner trước khi
        // thực thi projector của command mới.
        if (command.kind === 'cancel') {
          patchState(store, {
            remote: { tag: 'idle' } as RemoteState,
          });

          return EMPTY;
        }

        const { requestId, key } = command;

        patchState(store, {
          remote: {
            tag: 'loading',
            requestId,
            key,
          } as RemoteState,
        });

        return defer(() => gateway.search(key)).pipe(
          map(response => parseEquipment(response, key)),

          tap(items => {
            const active = store.remote();

            // Bảo vệ cả khi một outcome lỗi thời đi
            // vào store từ adapter không hỗ trợ abort.
            if (active.tag !== 'loading' ||
                active.requestId !== requestId ||
                !sameKey(active.key, key)) {
              return;
            }

            patchState(store, {
              remote: {
                tag: 'ready',
                requestId,
                key,
                items,
              } as RemoteState,
            });
          }),

          // Catch ở INNER: lỗi của một GET không làm
          // ngừng subscription xử lý LoadCommand tiếp theo.
          catchError(error => {
            const active = store.remote();

            if (active.tag === 'loading' &&
                active.requestId === requestId &&
                sameKey(active.key, key)) {
              const kind = classifyError(error);

              patchState(store, {
                remote: {
                  tag: 'failure',
                  requestId,
                  key,
                  kind,
                  message: ERROR_MESSAGES[kind],
                } as RemoteState,
              });
            }

            // Inner hoàn tất sau khi ghi failure state;
            // outer rxMethod vẫn sống để nhận command mới.
            return EMPTY;
          }),
        );
      }),
    ));

    const searchCurrent = (): void => {
      const key: SearchKey = {
        workspaceId: store.workspaceId(),
        query: store.query().trim(),
      };

      if (!key.query) {
        load({ kind: 'cancel' });
        return;
      }

      // Mỗi command search chủ động là một request mới,
      // kể cả query có nội dung giống lần trước.
      load({
        kind: 'load',
        key,
        requestId: ++nextRequestId,
      });
    };

    return {
      setQuery(raw: string): void {
        // Chỉ đổi input state, chưa gửi GET.
        patchState(store, { query: raw.trim() });
      },

      setOnlyAvailable(value: boolean): void {
        // Chỉ thay local filter.
        patchState(store, { onlyAvailable: value });
      },

      setCategory(value: CategoryFilter): void {
        patchState(store, { category: value });
      },

      search: searchCurrent,

      retry(): void {
        const current = store.remote();

        if (current.tag !== 'failure') {
          return;
        }

        // Không retry một failure gắn với query/workspace
        // cũ nếu người dùng đã sửa form.
        const now: SearchKey = {
          workspaceId: store.workspaceId(),
          query: store.query(),
        };

        if (!sameKey(now, current.key)) {
          return;
        }

        searchCurrent();
      },

      reset(): void {
        // Giữ workspace, xóa query và local filters.
        patchState(store, {
          query: '',
          onlyAvailable: false,
          category: 'all',
        });

        load({ kind: 'cancel' });
      },

      changeWorkspace(workspaceId: string): void {
        const next = workspaceId.trim();

        if (!next || next === store.workspaceId()) {
          return;
        }

        patchState(store, {
          workspaceId: next,
          query: '',
          onlyAvailable: false,
          category: 'all',
        });

        load({ kind: 'cancel' });
      },
    };
  }),
);
```

### 7.3. Điều cần nhìn ở implementation

- `withState` chỉ giữ **dữ liệu gốc của feature** và một remote state union.
- `withComputed` đầu tiên tính từ state source; `withComputed` thứ hai lấy `visibleItems` để tạo `visibleCount`. Không phải writable copy.
- `withMethods` là biên command và side effect. UI không có phương thức gọi thẳng `patchState` trên store.
- `rxMethod<LoadCommand>` nhận một event để thực thi pipeline, không được dùng như một writable state.
- `switchMap` hủy inner HTTP trước khi projector mở request mới hoặc xử lý cancel.
- `defer` xử lý trường hợp gateway method ném lỗi **đồng bộ** thay vì trả một Observable lỗi.
- `catchError` nằm trong inner và trả `EMPTY` **sau khi** ghi `failure`, vì thế UI không kẹt loading.
- `requestId`/`SearchKey` là lớp tương quan phòng vệ, không phải bằng chứng backend chưa xử lý request bị hủy.
- `reset` không đổi workspace vì nó chỉ reset các bộ lọc của workspace hiện hành. `changeWorkspace` reset các thuộc tính phụ thuộc scope rồi cancel request cũ.

### 7.4. Một lựa chọn rõ ràng: tìm kiếm khi bấm nút

Trong phiên bản này, `setQuery('camera')` chỉ cập nhật state của input. HTTP GET được mở khi gọi `search()`. Điều đó giúp test phân biệt rõ:

1. **Thay form state** — đồng bộ, chưa có side effect.
2. **Phát command tìm kiếm** — mở một request mới, giữ loading.
3. **Nhận response** — chuyển sang ready/failure.
4. **Đổi bộ lọc local** — chỉ computed thay đổi, không tải thêm.

Nếu UX yêu cầu tự tìm khi gõ, thêm debounce ở **command adapter** (xem mục 19) và xác định policy cancellation rõ; không lặng lẽ biến tất cả Signal updates thành HTTP.

## 8. Dùng SignalStore đúng API: đọc và cập nhật

### 8.1. Store không cần ngOnInit để read current state

Giả sử `InventoryLabStore` được Angular DI cung cấp:

```ts
const store = TestBed.inject(InventoryLabStore);

expect(store.workspaceId()).toBe('W1');
expect(store.query()).toBe('');
expect(store.remote()).toEqual({ tag: 'idle' });
expect(store.visibleItems()).toEqual([]);
expect(store.visibleCount()).toBe(0);
expect(store.loading()).toBeFalse();
expect(store.errorText()).toBeNull();
```

Đây là **Signals reads**; không cần `subscribe()` và không có HTTP tự mở. `rxMethod` đã được tạo khi store khởi tạo, nhưng chưa có `LoadCommand` nào được phát.

### 8.2. Chỉ sửa local filter không gọi gateway

```ts
store.setOnlyAvailable(true);
store.setCategory('camera');

expect(store.onlyAvailable()).toBeTrue();
expect(store.category()).toBe('camera');

// Chưa có response server:
expect(store.visibleItems()).toEqual([]);
```

`visibleItems=[]` lúc `idle` không đồng nghĩa API trả một success rỗng. Khi cần phân biệt, template đọc `remote().tag`. Đây là lý do không dùng riêng `visibleCount===0` làm điều kiện báo “Không có thiết bị”.

### 8.3. Không mutate kết quả `visibleItems()`

```ts
const visible = store.visibleItems();

// KHÔNG:
// (visible as Equipment[]).push(CAMERA_A);
// (visible[0] as {available:boolean}).available = false;
```

`computed` và state selectors trả **read models**; mutation từ UI có thể phá referential identity/memoization. Khi tính năng cho phép chỉnh sửa tình trạng thiết bị, phát command qua store/Effect và cập nhật remote state/entity cache bất biến sau outcome hợp lệ. `readonly` TypeScript không phải deep freeze ở runtime.

## 9. Hai timelines: success và HTTP cancellation

### 9.1. Success path với local computed filter

| Mốc | Hành động | `remote.tag` | `visibleCount()` | HTTP requests |
| --- | --- | --- | --- | --- |
| T0 | Store vừa tạo | `idle` | 0 | 0 |
| T1 | `setQuery('kit')` | `idle` | 0 | 0 |
| T2 | `search()` | `loading` | 0 | 1 |
| T3 | Server trả W1_KIT (3 mục) | `ready` | 3 | 1 |
| T4 | `setOnlyAvailable(true)` | `ready` | 2 | 1 |
| T5 | `setCategory('camera')` | `ready` | 1 | 1 |
| T6 | `setCategory('all')` | `ready` | 2 | 1 |
| T7 | `setOnlyAvailable(false)` | `ready` | 3 | 1 |

**Bằng chứng quan trọng:** từ T3 tới T7 không có request mới. Derived data thay đổi nhờ `computed`, không nhờ HTTP.

### 9.2. A pending, sau đó B

| Mốc | Hành động | Remote state mong đợi | Network/client effect |
| --- | --- | --- | --- |
| U0 | `setQuery('camera'); search()` | `loading(id=1,key=A)` | Mở GET A |
| U1 | A vẫn pending | Loading A | A còn subscription |
| U2 | `setQuery('lens'); search()` | `loading(id=2,key=B)` | Unsubscribe GET A, mở B |
| U3 | Fake cố phát A muộn | Loading B | A đã cancelled; không nhận outcome |
| U4 | B trả `[LENS_B]` | `ready(id=2,key=B)` | B complete |
| U5 | `setOnlyAvailable(true)` | Ready B, `visibleCount=0` | Không thêm GET |

**Hai loại an toàn:** `switchMap` kiểm soát subscription; correlation guard kiểm soát việc commit dữ liệu. Hủy GET ở client không tương đương việc backend chưa làm công việc nào.

## 10. Những lựa chọn kiến trúc trong lab

### 10.1. Vì sao dùng `rxMethod` mà không subscribe thủ công?

`rxMethod` tích hợp phương thức của SignalStore với một RxJS pipeline và gắn lifetime của pipeline với injection context. Ta không phải giữ một public `Subscription` tự quản lý cho mỗi component, trong khi vẫn dùng được `switchMap`, `catchError` và operators khác. Nó **không** thay mọi bài toán timeout/retry/backoff; bạn vẫn phải thiết kế chúng khi nghiệp vụ cần.

### 10.2. Vì sao không tạo HTTP trong `computed`?

`computed` có thể lazy, được cache và chạy lại khi dependency bị invalidated. Nếu gọi HTTP trong nó, số side effects sẽ phụ thuộc việc consumers đọc computed khi nào, làm test và cancellation khó đoán. Hãy giữ `computed` là hàm thuần từ current state.

### 10.3. Vì sao không dùng một `loading` boolean writable?

Bởi một state union chứa cả request key/id và outcome. Khi request A bị hủy, mọi cleanup của A không được phép tắt loading B. Nếu dùng `finalize(() => patchState(store,{loading:false}))` cho A, callback teardown của A có thể chạy đúng lúc B bắt đầu, gây trạng thái giả. Ở đây không cần finalize để quyết định state cuối; outcome và command transition chịu trách nhiệm.

### 10.4. Có cần `withHooks`?

`signalStore` hỗ trợ lifecycle hooks qua `withHooks`, nhưng lab chọn **load do người dùng kích hoạt** để test không phát sinh HTTP ngầm khi khởi tạo. Nếu sản phẩm cần auto-load, có thể phát một command `search()` từ `onInit` theo đúng provider scope và query contract, rồi test request phát lúc store tạo. Đừng vừa auto-load trong `withHooks` vừa gọi `search` trong component `ngOnInit` làm GET trùng.

### 10.5. SignalStore không tự là NgRx global Store

`signalStore` có thể là state owner cục bộ, route-scoped hoặc root-scoped tùy provider configuration. Nó không mặc định có action log/time-travel giống `@ngrx/store`. Khi feature cần audit, phối hợp nhiều screen, offline reconciliation hoặc quy tắc global phức tạp, cân nhắc kiến trúc NgRx Store/Effects; còn một bộ lọc feature có async owner rõ thường phù hợp với SignalStore.

## 11. Test pure helpers trước khi test async

### 11.1. Response hợp lệ và rỗng

```ts
describe('parseEquipment', () => {
  const key: SearchKey = {
    workspaceId: 'W1',
    query: 'kit',
  };

  it('nhận array hợp lệ và copy dữ liệu', () => {
    const result = parseEquipment(W1_KIT, key);

    expect(result).toEqual(W1_KIT);
    expect(result).not.toBe(W1_KIT);
    expect(result[0]).not.toBe(W1_KIT[0]);
  });

  it('mảng rỗng là response hợp lệ', () => {
    expect(parseEquipment([], key)).toEqual([]);
  });

  it('từ chối object bọc sai cấu trúc', () => {
    expect(() =>
      parseEquipment({ items: W1_KIT }, key),
    ).toThrowError(InvalidInventoryResponse);
  });

  it('từ chối một item từ workspace khác', () => {
    expect(() =>
      parseEquipment([LIGHT_W2], key),
    ).toThrowError(InvalidInventoryResponse);
  });
});
```

### 11.2. Phân loại lỗi

```ts
import { HttpErrorResponse } from '@angular/common/http';

describe('classifyError', () => {
  it('401/403 là unauthorized', () => {
    expect(classifyError(new HttpErrorResponse({
      status: 401,
      statusText: 'Unauthorized',
    }))).toBe('unauthorized');

    expect(classifyError(new HttpErrorResponse({
      status: 403,
      statusText: 'Forbidden',
    }))).toBe('unauthorized');
  });

  it('invalid schema khác network', () => {
    expect(classifyError(
      new InvalidInventoryResponse(),
    )).toBe('invalid-response');

    expect(classifyError(
      new HttpErrorResponse({
        status: 503,
        statusText: 'Service Unavailable',
      }),
    )).toBe('network');
  });
});
```

**Phạm vi của pure tests:** chúng kiểm tra dữ liệu và error classification. Chúng chưa chứng minh `rxMethod` đã giữ subscription sau lỗi, cũng chưa chứng minh HTTP GET có query param đúng. Các phần sau test những ranh giới ấy riêng.

## 12. Controlled fake: tự quyết định khi HTTP phát next, error hoặc bị hủy

Một spy luôn trả `of(W1_KIT)` là đủ để test success synchronous, nhưng chưa thể kiểm tra `loading` tồn tại khi request pending, `switchMap` hủy A trước khi B trả, hoặc request bị hủy khi component destroy.

Fake sau đây trả **cold Observable**. Mỗi lần thật sự subscribe, nó ghi một request object riêng. Test giữ request đó rồi tự gọi `respond` hoặc `fail`; không có HTTP thật hay timer thật.

### 12.1. Request object có lifecycle tường minh

```ts
import type { Subscriber } from 'rxjs';

export type FakeRequestStatus =
  | 'pending'
  | 'completed'
  | 'failed'
  | 'cancelled';

export class ControlledInventoryRequest {
  status: FakeRequestStatus = 'pending';

  constructor(
    readonly key: SearchKey,
    private readonly sink: Subscriber<unknown>,
  ) {}

  respond(payload: unknown): boolean {
    if (this.status !== 'pending' || this.sink.closed) {
      return false;
    }

    // Complete/error cũng gọi teardown; cần đổi
    // status TRƯỚC terminal notification.
    this.status = 'completed';
    this.sink.next(payload);
    this.sink.complete();
    return true;
  }

  fail(reason: unknown): boolean {
    if (this.status !== 'pending' || this.sink.closed) {
      return false;
    }

    this.status = 'failed';
    this.sink.error(reason);
    return true;
  }

  onUnsubscribe(): void {
    // Chỉ pending -> cancelled. Không đánh dấu
    // completed/failed thành "cancelled".
    if (this.status === 'pending') {
      this.status = 'cancelled';
    }
  }
}
```

`onUnsubscribe` được gọi bởi RxJS khi subscription teardown, bất kể complete/error/explicit unsubscribe. Vì vậy không được gán `cancelled=true` cho **mọi** teardown. Fake này phản ánh client lifecycle, không thể khẳng định server đã ngừng xử lý.

### 12.2. Gateway fake có danh sách request tách biệt

```ts
import { Observable } from 'rxjs';

export class FakeInventoryGateway
    implements InventoryGateway {
  readonly requests: ControlledInventoryRequest[] = [];

  search(key: SearchKey): Observable<unknown> {
    return new Observable(subscriber => {
      const request = new ControlledInventoryRequest(
        { ...key },
        subscriber,
      );

      this.requests.push(request);

      return () => request.onUnsubscribe();
    });
  }

  pending(
    query: string,
    workspaceId = 'W1',
  ): ControlledInventoryRequest {
    const matches = this.requests.filter(request =>
      request.status === 'pending' &&
      request.key.query === query &&
      request.key.workspaceId === workspaceId,
    );

    if (matches.length !== 1) {
      throw new Error(
        'Cần đúng một request pending cho ' +
        workspaceId + '/' + query +
        ', thực tế=' + matches.length,
      );
    }

    return matches[0];
  }
}
```

Vì request được ghi **trong subscribe callback** của `new Observable`, một lời gọi chỉ tạo Observable nhưng không subscribe sẽ không bị đếm nhầm thành HTTP đã gửi. Mỗi request có sink riêng, nên response A không tràn sang B.

### 12.3. Fake hữu ích ở cấp nào?

| Cần kiểm chứng | Controlled fake có chứng minh? |
| --- | --- |
| Store mở request A rồi B | Có, `requests`/`pending` |
| Store đang loading trước response | Có |
| API error thành `failure` | Có |
| B đến hủy subscription A | Có, `status='cancelled'` |
| Retry sau lỗi mở request mới | Có |
| Local filter không mở GET | Có, đếm requests |
| Response malformed bị từ chối | Có |
| Query parameters của HttpClient đúng | **Không**, phải test adapter HTTP |
| Backend thực sự xác thực workspace | **Không**, cần backend test |
| Server đã rollback mutation sau unsubscribe | **Không**, cần contract giao dịch |

## 13. TestBed setup cho SignalStore và fake

### 13.1. Fixture mới ở từng test

```ts
import { TestBed } from '@angular/core/testing';

describe('InventoryLabStore with controlled gateway', () => {
  let store: InstanceType<typeof InventoryLabStore>;
  let fake: FakeInventoryGateway;

  beforeEach(() => {
    fake = new FakeInventoryGateway();

    TestBed.configureTestingModule({
      providers: [
        InventoryLabStore,
        {
          provide: INVENTORY_GATEWAY,
          useValue: fake,
        },
      ],
    });

    store = TestBed.inject(InventoryLabStore);
  });

  // Các tests mục 13–17 dùng setup này.
});
```

Một `FakeInventoryGateway` mới cho mỗi `it` tránh yêu cầu pending của test trước bị đọc nhầm. Không đăng ký `HttpInventoryGateway` trong suite này: store chỉ phụ thuộc `InventoryGateway` token.

### 13.2. Initial state và computed

```ts
it('initial state hợp lệ, không tự mở HTTP', () => {
  expect(store.workspaceId()).toBe('W1');
  expect(store.query()).toBe('');
  expect(store.category()).toBe('all');
  expect(store.onlyAvailable()).toBeFalse();

  expect(store.remote()).toEqual({ tag: 'idle' });
  expect(store.loading()).toBeFalse();
  expect(store.totalResults()).toBe(0);
  expect(store.availableResults()).toBe(0);
  expect(store.visibleItems()).toEqual([]);
  expect(store.visibleCount()).toBe(0);
  expect(store.errorText()).toBeNull();

  expect(fake.requests).toEqual([]);
});
```

Không tạo HTTP chỉ vì tạo SignalStore hay đọc một computed. Nếu test có request trước khi gọi `search`, hãy kiểm tra `withHooks.onInit`, component lifecycle hoặc duplicate subscriptions.

### 13.3. Đổi form state chưa tạo request

```ts
it('setQuery chỉ thay current input, chưa gọi gateway', () => {
  store.setQuery('  kit  ');

  expect(store.query()).toBe('kit');
  expect(store.remote().tag).toBe('idle');
  expect(fake.requests.length).toBe(0);
});
```

Điều này phân biệt **controlled input state** với **command search**. Nếu yêu cầu sản phẩm là auto-search, test phải định nghĩa lại contract ở mục 19, thay vì coi đây là lỗi.

## 14. Test success và `computed` qua các mốc

### 14.1. Loading tồn tại khi request còn pending

```ts
it('giữ loading cho tới khi fake trả kết quả', () => {
  store.setQuery('kit');
  store.search();

  const current = store.remote();

  expect(current.tag).toBe('loading');
  if (current.tag === 'loading') {
    expect(current.requestId).toBe(1);
    expect(current.key).toEqual({
      workspaceId: 'W1',
      query: 'kit',
    });
  }

  expect(store.loading()).toBeTrue();
  expect(store.visibleCount()).toBe(0);
  expect(store.errorText()).toBeNull();

  const request = fake.pending('kit');
  expect(request.status).toBe('pending');

  // Từ đây test mới cho response tới.
  expect(request.respond(W1_KIT)).toBeTrue();

  const ready = store.remote();

  expect(ready.tag).toBe('ready');

  if (ready.tag === 'ready') {
    expect(ready.requestId).toBe(1);
    expect(ready.key.query).toBe('kit');
    expect(ready.items).toEqual(W1_KIT);
    expect(ready.items).not.toBe(W1_KIT);
  }

  expect(store.loading()).toBeFalse();
  expect(store.totalResults()).toBe(3);
  expect(store.availableResults()).toBe(2);
  expect(store.visibleCount()).toBe(3);
  expect(request.status).toBe('completed');
});
```

Test kiểm chứng cả **state trước khi response** và **state sau khi response**. Không dùng `setTimeout` để đoán lúc HTTP hoàn tất.

### 14.2. Local computed thay đổi mà không tạo thêm GET

```ts
it('lọc availability và category trên response có sẵn', () => {
  store.setQuery('kit');
  store.search();

  fake.pending('kit').respond(W1_KIT);

  expect(store.visibleItems()).toEqual(W1_KIT);
  expect(store.totalResults()).toBe(3);
  expect(store.visibleCount()).toBe(3);

  store.setOnlyAvailable(true);

  expect(store.visibleItems()).toEqual([
    CAMERA_A,
    LIGHT_C,
  ]);
  expect(store.totalResults()).toBe(3);
  expect(store.availableResults()).toBe(2);
  expect(store.visibleCount()).toBe(2);

  store.setCategory('camera');

  expect(store.visibleItems()).toEqual([CAMERA_A]);
  expect(store.visibleCount()).toBe(1);

  store.setCategory('all');
  expect(store.visibleCount()).toBe(2);

  store.setOnlyAvailable(false);
  expect(store.visibleCount()).toBe(3);

  // 4 local filter commands, không thêm HTTP.
  expect(fake.requests.length).toBe(1);
  expect(store.remote().tag).toBe('ready');
});
```

`visibleItems()` có thể tạo một mảng mới khi các dependencies đổi; đó là derived container, không phải dữ liệu gốc của server được sửa. Chỉ đọc computed nhiều lần **không** phải bằng chứng có nhiều HTTP requests.

### 14.3. Empty success không bị biến thành lỗi

```ts
it('[] là ready với zero results, không phải failure', () => {
  store.setQuery('không có');
  store.search();

  expect(fake.pending('không có').respond([])).toBeTrue();

  const remote = store.remote();

  expect(remote.tag).toBe('ready');

  if (remote.tag === 'ready') {
    expect(remote.items).toEqual([]);
  }

  expect(store.totalResults()).toBe(0);
  expect(store.visibleCount()).toBe(0);
  expect(store.errorText()).toBeNull();
});
```

Template nên hiển thị “Không có kết quả” khi `remote.tag==='ready'` và `visibleCount===0`; không hiển thị thông báo trống chỉ vì `visibleItems()` rỗng khi đang loading.

### 14.4. Local filter được thay trong lúc request pending

```ts
it('filter mới được áp dụng ngay khi response tới', () => {
  store.setQuery('kit');
  store.search();

  const request = fake.pending('kit');

  store.setOnlyAvailable(true);
  store.setCategory('light');

  expect(fake.requests.length).toBe(1);
  expect(store.remote().tag).toBe('loading');

  request.respond(W1_KIT);

  expect(store.totalResults()).toBe(3);
  expect(store.visibleItems()).toEqual([LIGHT_C]);
  expect(store.visibleCount()).toBe(1);
});
```

Mặc dù bộ lọc local đã đổi trong lúc GET pending, HTTP response vẫn thuộc cùng `SearchKey`; `computed` áp dụng current local filter khi remote thành ready.

## 15. Test `switchMap` hủy A khi B tới

### 15.1. Hai GET độc lập, không ghi đè kết quả B

```ts
it('search B hủy A, chỉ nhận B', () => {
  store.setQuery('camera');
  store.search();

  const a = fake.pending('camera');
  expect(a.status).toBe('pending');

  store.setQuery('lens');
  store.search();

  const b = fake.pending('lens');

  expect(a.status).toBe('cancelled');
  expect(b.status).toBe('pending');

  const loadingB = store.remote();
  expect(loadingB.tag).toBe('loading');
  if (loadingB.tag === 'loading') {
    expect(loadingB.requestId).toBe(2);
    expect(loadingB.key.query).toBe('lens');
  }

  // A không còn subscriber nên fake từ chối.
  expect(a.respond([CAMERA_A])).toBeFalse();
  expect(b.respond([LENS_B])).toBeTrue();

  const readyB = store.remote();
  expect(readyB.tag).toBe('ready');
  if (readyB.tag === 'ready') {
    expect(readyB.key.query).toBe('lens');
    expect(readyB.items).toEqual([LENS_B]);
  }

  expect(store.totalResults()).toBe(1);
  expect(fake.requests.length).toBe(2);
});
```

**Hai assertions khác nhau:** `a.status==='cancelled'` chứng minh unsubscribe; `readyB.key/query/items` chứng minh kết quả UI thuộc request B. Chỉ kiểm tra B hiện ra không chứng minh A đã bị cancel. Chỉ kiểm tra cancel cũng không chứng minh mapper B đúng.

### 15.2. Tìm cùng query lần hai vẫn là command mới

```ts
it('hai lần search cùng query tạo requestId mới', () => {
  store.setQuery('camera');
  store.search();

  const first = fake.pending('camera');

  store.search();
  const second = fake.pending('camera');

  expect(first).not.toBe(second);
  expect(first.status).toBe('cancelled');
  expect(second.status).toBe('pending');
  expect(fake.requests.length).toBe(2);

  const current = store.remote();
  expect(current.tag).toBe('loading');
  if (current.tag === 'loading') {
    expect(current.requestId).toBe(2);
  }

  second.respond([CAMERA_A]);
  expect(store.totalResults()).toBe(1);
});
```

Lab không dùng `distinctUntilChanged` trên commands vì nút Tìm cùng query lần hai có thể là **lệnh refresh có chủ ý**. Dedupe là một policy khác cần quyết định riêng; `switchMap` không tự dedupe.

### 15.3. Chỉ sửa input mà chưa submit không hủy GET cũ

```ts
it('setQuery không phải một command cancel', () => {
  store.setQuery('camera');
  store.search();

  const request = fake.pending('camera');

  // Người dùng đang gõ query mới nhưng chưa nhấn Tìm.
  store.setQuery('lens');

  expect(request.status).toBe('pending');
  expect(fake.requests.length).toBe(1);

  request.respond([CAMERA_A]);

  const result = store.remote();
  expect(result.tag).toBe('ready');

  if (result.tag === 'ready') {
    // Label kết quả phải đọc result.key, không
    // gắn lại với input query chưa submit.
    expect(result.key.query).toBe('camera');
  }
});
```

Đây là hệ quả **cố ý** của thiết kế search-on-submit. Nếu UX cần results luôn khớp từ khóa đang gõ, có thể thay policy bằng auto-search/debounce hoặc cancel ngay khi input đổi. Nhưng phải thay **cả contract lẫn tests**; đừng nửa tự động nửa thủ công.

## 16. Test error, retry và response không hợp lệ

### 16.1. Một HTTP error không làm rxMethod chết

```ts
it('503 của A không ngăn tìm lại B', () => {
  store.setQuery('camera');
  store.search();

  const a = fake.pending('camera');

  expect(a.fail(new HttpErrorResponse({
    status: 503,
    statusText: 'Service Unavailable',
  }))).toBeTrue();

  const failed = store.remote();
  expect(failed.tag).toBe('failure');

  if (failed.tag === 'failure') {
    expect(failed.kind).toBe('network');
    expect(failed.requestId).toBe(1);
  }

  expect(store.loading()).toBeFalse();
  expect(store.errorText()).toBe(ERROR_MESSAGES.network);

  store.setQuery('lens');
  store.search();

  const b = fake.pending('lens');
  expect(b.respond([LENS_B])).toBeTrue();

  const ready = store.remote();
  expect(ready.tag).toBe('ready');

  if (ready.tag === 'ready') {
    expect(ready.requestId).toBe(2);
    expect(ready.items).toEqual([LENS_B]);
  }

  expect(store.errorText()).toBeNull();
  expect(fake.requests.length).toBe(2);
});
```

Đây là test **cùng một store/rxMethod instance**; không tái tạo TestBed sau lỗi A. Nếu `catchError` bị chuyển ra ngoài `switchMap` và làm pipeline complete, lệnh B sẽ không tạo request mới.

### 16.2. Retry sau lỗi tạo requestId mới

```ts
it('retry sau failure mở một GET mới cho cùng key', () => {
  store.setQuery('camera');
  store.search();

  const first = fake.pending('camera');
  first.fail(new Error('network down'));

  const failed = store.remote();
  expect(failed.tag).toBe('failure');

  store.retry();

  const second = fake.pending('camera');
  expect(second).not.toBe(first);
  expect(fake.requests.length).toBe(2);

  const loading = store.remote();
  expect(loading.tag).toBe('loading');

  if (loading.tag === 'loading') {
    expect(loading.requestId).toBe(2);
  }

  second.respond([CAMERA_A]);
  expect(store.remote().tag).toBe('ready');
});
```

`retry()` ở đây là **command người dùng** sau failure. Không sử dụng RxJS `retry` ngầm/không giới hạn, tránh HTTP tăng đột biến hoặc retry những lỗi không phù hợp.

### 16.3. Không retry failure gắn với form state cũ

```ts
it('retry no-op nếu user đã sửa query sau failure', () => {
  store.setQuery('camera');
  store.search();

  fake.pending('camera').fail(new Error('503'));

  store.setQuery('lens');
  store.retry();

  expect(fake.requests.length).toBe(1);
  expect(store.remote().tag).toBe('failure');

  // Người dùng muốn tìm lens thì phát command search.
  store.search();
  expect(fake.requests.length).toBe(2);
  expect(fake.pending('lens').status).toBe('pending');
});
```

Không tự retry request A khi input đã đổi thành B rồi ghi kết quả A vào một label B. Trong UI có thể ẩn nút Retry khi key của failure khác key form hiện tại; phương thức store vẫn cần guard độc lập để chống gọi từ code khác.

### 16.4. HTTP 200 nhưng sai schema

```ts
it('malformed response vào invalid-response, sau đó vẫn tìm được',
  () => {
    store.setQuery('kit');
    store.search();

    fake.pending('kit').respond({
      items: W1_KIT,
    });

    const bad = store.remote();
    expect(bad.tag).toBe('failure');

    if (bad.tag === 'failure') {
      expect(bad.kind).toBe('invalid-response');
    }

    store.search();
    fake.pending('kit').respond(W1_KIT);

    expect(store.remote().tag).toBe('ready');
    expect(store.totalResults()).toBe(3);
  },
);
```

Dữ liệu sai cấu trúc **không** được biến thành `ready([])`. `map(parseEquipment)` throw `InvalidInventoryResponse` trong inner, `catchError` xử lý nó rồi tiếp tục nhận các commands sau.

### 16.5. Gateway method throw đồng bộ trước khi trả Observable

```ts
import { of } from 'rxjs';

// Đặt riêng, KHÔNG dùng beforeEach chung đã inject store.
describe('synchronous gateway throw', () => {
  it('defer bọc lỗi throw đồng bộ của gateway', () => {
  let calls = 0;

  const brokenGateway: InventoryGateway = {
    search() {
      calls++;

      if (calls === 1) {
        throw new Error('synchronous adapter failure');
      }

      return of([CAMERA_A]);
    },
  };

  // TestBed này chưa được cấu hình trong describe riêng.
  TestBed.configureTestingModule({
    providers: [
      InventoryLabStore,
      {
        provide: INVENTORY_GATEWAY,
        useValue: brokenGateway,
      },
    ],
  });

  const isolatedStore = TestBed.inject(InventoryLabStore);

  isolatedStore.setQuery('camera');
  isolatedStore.search();

  expect(isolatedStore.remote().tag).toBe('failure');

  isolatedStore.search();

  expect(calls).toBe(2);
  expect(isolatedStore.remote().tag).toBe('ready');
  });
});
```

Test này nằm trong một `describe` riêng, không reset TestBed giữa một test đang dùng fixture setup chung. Điều cần chứng minh là `defer` đưa synchronous throw vào inner error channel để `catchError` còn xử lý được.

### 16.6. HTTP 401/403 phân loại riêng

```ts
it('401 thành failure unauthorized', () => {
  store.setQuery('kit');
  store.search();

  fake.pending('kit').fail(new HttpErrorResponse({
    status: 401,
    statusText: 'Unauthorized',
  }));

  const result = store.remote();
  expect(result.tag).toBe('failure');

  if (result.tag === 'failure') {
    expect(result.kind).toBe('unauthorized');
  }

  expect(store.errorText())
    .toBe(ERROR_MESSAGES.unauthorized);
});
```

Production có thể yêu cầu đăng nhập lại hoặc chặn request khác khi 401/403. Bài test này kiểm tra **mapping state**, không xác nhận quyền server hay policy auth của sản phẩm.

## 17. Test reset, workspace và vòng đời owner

### 17.1. Reset khi A đang pending

```ts
it('reset hủy pending GET và không mở GET rỗng', () => {
  store.setQuery('kit');
  store.setOnlyAvailable(true);
  store.setCategory('camera');
  store.search();

  const a = fake.pending('kit');

  store.reset();

  expect(a.status).toBe('cancelled');
  expect(store.workspaceId()).toBe('W1');
  expect(store.query()).toBe('');
  expect(store.onlyAvailable()).toBeFalse();
  expect(store.category()).toBe('all');
  expect(store.remote()).toEqual({ tag: 'idle' });
  expect(store.errorText()).toBeNull();

  expect(a.respond(W1_KIT)).toBeFalse();
  expect(fake.requests.length).toBe(1);
});
```

`reset` phát `{kind:'cancel'}` qua cùng `rxMethod`; `switchMap` unsubscribe inner A, rồi remote về idle. Không được chỉ reset UI fields mà để GET A vẫn cập nhật một store “đã đặt lại”.

### 17.2. Query rỗng không tạo request

```ts
it('search với query rỗng không mở GET', () => {
  store.setQuery('   ');
  store.search();

  expect(store.remote()).toEqual({ tag: 'idle' });
  expect(fake.requests.length).toBe(0);
});
```

Ở đây query đã được trim trước khi lưu. Hợp đồng khác có thể tìm toàn bộ danh sách với query rỗng; nếu sản phẩm yêu cầu vậy, phải thay branch `!key.query` và test cụ thể, không coi tất cả API đều có cùng semantics.

### 17.3. Đổi workspace hủy W1 request và xóa filter cũ

```ts
it('đổi sang W2 hủy W1 và reset state phụ thuộc scope', () => {
  store.setQuery('kit');
  store.setOnlyAvailable(true);
  store.setCategory('camera');
  store.search();

  const a = fake.pending('kit', 'W1');

  store.changeWorkspace('W2');

  expect(a.status).toBe('cancelled');
  expect(store.workspaceId()).toBe('W2');
  expect(store.query()).toBe('');
  expect(store.onlyAvailable()).toBeFalse();
  expect(store.category()).toBe('all');
  expect(store.remote()).toEqual({ tag: 'idle' });
  expect(a.respond(W1_KIT)).toBeFalse();

  store.setQuery('light');
  store.search();

  const b = fake.pending('light', 'W2');
  b.respond([LIGHT_W2]);

  expect(store.totalResults()).toBe(1);
  expect(store.visibleItems()).toEqual([LIGHT_W2]);
});
```

**Phân quyền:** client guard không thay việc backend kiểm tra user có quyền W2. Trong ứng dụng thực, event logout/đổi tài khoản phải reset state và cache theo phạm vi phiên, không chỉ theo một chuỗi workspace.

### 17.4. Một workspace giống hiện hành không phá request

```ts
it('changeWorkspace cùng id là no-op theo policy này', () => {
  store.setQuery('kit');
  store.search();

  const a = fake.pending('kit', 'W1');

  store.changeWorkspace('W1');

  expect(store.query()).toBe('kit');
  expect(a.status).toBe('pending');
  expect(fake.requests.length).toBe(1);
});
```

Lab coi **thay workspace thực sự khác** mới là scope transition. Một ứng dụng có nút “Reload workspace” cần một command refresh riêng; không dựa vào `changeWorkspace('W1')` để tải lại.

### 17.5. Destroy injector giải phóng request

```ts
it('destroy TestBed injector unsubscribe inner đang pending', () => {
  store.setQuery('kit');
  store.search();

  const request = fake.pending('kit');
  expect(request.status).toBe('pending');

  TestBed.resetTestingModule();

  expect(request.status).toBe('cancelled');
  expect(request.respond(W1_KIT)).toBeFalse();
});
```

Test này dùng **TestBed injector** làm owner vì store được provide ở test root. Nó phải đứng ở test độc lập và không dùng `store` sau destroy. Khi dùng component-scoped provider trong UI, `fixture.destroy()` cũng là một boundary; phần component test sẽ chứng minh cụ thể.

### 17.6. Kết quả từ fake đã complete không thể phát lại

```ts
it('một HTTP one-shot request không respond hai lần', () => {
  store.setQuery('camera');
  store.search();

  const request = fake.pending('camera');
  expect(request.respond([CAMERA_A])).toBeTrue();
  expect(request.status).toBe('completed');
  expect(request.respond([LENS_B])).toBeFalse();

  expect(store.totalResults()).toBe(1);
});
```

Fake không được cho phát `next` sau `complete`; nếu không, unit tests có thể pass ở một trạng thái mà HTTP real không bao giờ tạo được. Với WebSocket/streaming API, dùng fake khác hỗ trợ nhiều emissions và lifecycle đúng.

## 18. Kiểm thử `HttpInventoryGateway` với HttpTestingController

Fake ở mục 12 kiểm tra store semantics và subscriber lifecycle. Nhưng nó không biết URL, request method hay query params. Để kiểm chứng **adapter thật**, dùng Angular HTTP testing backend.

### 18.1. TestBed với HTTP testing provider

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('InventoryLabStore + HTTP adapter', () => {
  let store: InstanceType<typeof InventoryLabStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        // Đăng ký HTTP trước, testing backend sau.
        provideHttpClient(),
        provideHttpClientTesting(),
        InventoryLabStore,
        {
          provide: INVENTORY_GATEWAY,
          useClass: HttpInventoryGateway,
        },
      ],
    });

    store = TestBed.inject(InventoryLabStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function expectSearch(
    workspaceId: string,
    query: string,
  ) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/inventory/search' &&
      req.params.get('workspaceId') === workspaceId &&
      req.params.get('q') === query,
    );
  }

  // Các test 18.2–18.6 dùng fixture này.
});
```

`provideHttpClient()` phải có **trước** `provideHttpClientTesting()` để testing backend thay thế HTTP transport. Không cần network thật. Nếu dự án có interceptors, đăng ký chúng phù hợp khi muốn kiểm thử tác động của interceptor.

### 18.2. Request đúng params và response thành ready

```ts
it('GET mang đúng workspace/query và cập nhật computed', () => {
  store.setQuery('kit');
  store.search();

  const request = expectSearch('W1', 'kit');

  expect(store.loading()).toBeTrue();

  request.flush(W1_KIT);

  expect(store.remote().tag).toBe('ready');
  expect(store.totalResults()).toBe(3);
  expect(store.availableResults()).toBe(2);

  store.setOnlyAvailable(true);
  store.setCategory('camera');

  expect(store.visibleItems()).toEqual([CAMERA_A]);
  expect(store.visibleCount()).toBe(1);

  // Sau flush, toggle local filters không tạo GET.
  http.expectNone(req =>
    req.url === '/api/inventory/search',
  );
});
```

### 18.3. HTTP 503 rồi GET sau vẫn thành công

```ts
it('503 của A không ngăn HTTP B', () => {
  store.setQuery('camera');
  store.search();

  const a = expectSearch('W1', 'camera');

  a.flush(
    { message: 'temporary failure' },
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  const failed = store.remote();
  expect(failed.tag).toBe('failure');

  if (failed.tag === 'failure') {
    expect(failed.kind).toBe('network');
  }

  // Không tạo mới store/TestBed.
  store.setQuery('lens');
  store.search();

  const b = expectSearch('W1', 'lens');
  b.flush([LENS_B]);

  expect(store.remote().tag).toBe('ready');
  expect(store.totalResults()).toBe(1);
});
```

Test này mạnh hơn việc chỉ nhìn thấy action/state failure A: nó chứng minh cùng SignalStore/rxMethod vẫn mở **request HTTP B**.

### 18.4. B thay A hủy Angular TestRequest cũ

```ts
it('GET A cancelled khi B đến', () => {
  store.setQuery('camera');
  store.search();

  const a = expectSearch('W1', 'camera');
  expect(a.cancelled).toBeFalse();

  store.setQuery('lens');
  store.search();

  expect(a.cancelled).toBeTrue();

  const b = expectSearch('W1', 'lens');
  b.flush([LENS_B]);

  const ready = store.remote();

  expect(ready.tag).toBe('ready');
  if (ready.tag === 'ready') {
    expect(ready.key.query).toBe('lens');
  }
});
```

**Không gọi `a.flush(...)` sau khi `a.cancelled===true`**. Test backend có thể từ chối flush request đã bị hủy. Muốn kiểm tra stale outcome guard độc lập, test reducer/state transition hoặc controlled fake đặc biệt thay vì giả lập một HTTP response mà client không còn subscriber.

### 18.5. JSON sai cấu trúc rồi GET tiếp vẫn được mở

```ts
it('200 sai payload dẫn tới failure, request sau vẫn chạy', () => {
  store.setQuery('kit');
  store.search();

  expectSearch('W1', 'kit').flush({
    items: W1_KIT,
  });

  const bad = store.remote();
  expect(bad.tag).toBe('failure');

  if (bad.tag === 'failure') {
    expect(bad.kind).toBe('invalid-response');
  }

  store.search();
  expectSearch('W1', 'kit').flush([]);

  expect(store.remote().tag).toBe('ready');
  expect(store.totalResults()).toBe(0);
});
```

Đây là trường hợp trả HTTP status **200** nhưng JSON không hợp đồng, khác HTTP 503. `parseEquipment` throw làm inner chuyển failure, nhưng outer `rxMethod` vẫn nghe command mới.

### 18.6. Reset không gửi GET rỗng

```ts
it('reset cancel và không gửi request query rỗng', () => {
  store.setQuery('kit');
  store.search();

  const a = expectSearch('W1', 'kit');

  store.reset();

  expect(a.cancelled).toBeTrue();
  expect(store.remote()).toEqual({ tag: 'idle' });

  http.expectNone(req =>
    req.url === '/api/inventory/search' &&
    req.params.get('q') === '',
  );
});
```

**Giới hạn:** HTTP testing backend không xác minh backend thật authorize workspace hay có xử lý request sau client cancellation. Các nghĩa vụ đó thuộc backend integration/contract tests.

## 19. Auto-search và debounce: biến thể có hợp đồng khác

Lab chính dùng nút Tìm để tách form state với command stream. Nếu thiết kế chuyển sang “tự tìm khi gõ”, cần thêm policy về khoảng lặng và tiêu chí request phải được hủy **khi nào**.

### 19.1. Không dùng `computed` để gọi search

```ts
// Anti-pattern:
// computed có thể chạy khi đọc, phụ thuộc invalidation.
// Không đặt side effect HTTP trong đây.
const autoSearch = computed(() => {
  store.search();
  return store.query();
});
```

Khi component không đọc computed hoặc chỉ đọc lại nhiều lần, lịch mở HTTP trở nên khó lý giải. `computed` phải thuần.

### 19.2. Tạo command channel cho keystrokes nếu cần every-event semantics

```ts
import {
  Subject,
  debounceTime,
  distinctUntilChanged,
  map,
  takeUntil,
} from 'rxjs';

const queryInput$ = new Subject<string>();

// Trong một owner có lifecycle riêng:
const debouncedQuery$ = queryInput$.pipe(
  map(value => value.trim()),
  debounceTime(250),
  distinctUntilChanged(),
);
```

Đây là sketch của **event adapter**, không phải mã hoàn chỉnh tạo subscription. Owner có thể subscribe với `takeUntilDestroyed` hoặc dùng `rxMethod`/store method để kết nối event với `store.setQuery` và `store.search`. Phải khai báo owner cleanup và điều kiện input blank rõ.

**Khác biệt quan trọng:** nếu chỉ hủy GET cũ **sau debounce**, request A vẫn active trong khoảng đang chờ 250 ms. Nếu UX yêu cầu xóa kết quả A ngay khi người dùng gõ B, cần phát lệnh cancel ngay ở input event trước khi chờ debounce, hoặc dùng state/key guard chặt chẽ. Không lấy debounce làm bảo đảm cancellation tức thời.

### 19.3. `rxMethod` nhận source Signal cũng có semantics khác

`rxMethod<T>` có thể nhận một value, một Signal hoặc một Observable source theo API phù hợp của NgRx Signals. Khi truyền **Signal state** thay vì gọi method bằng event, các cập nhật liên tiếp có thể chịu Angular stabilization/coalescing. Vì thế:

- **Latest-only search state:** việc gộp các giá trị trung gian có thể là yêu cầu hợp lý.
- **Mỗi click Submit/Save phải được xử lý:** đừng dùng một Signal “lastSaveCommand” để đại diện event bus; giữ RxJS `Subject` hoặc NgRx actions/command API.
- **Đếm số lần tải:** test actual subscription/request count, không suy từ số lần setter được gọi.

### 19.4. Retry/backoff phải nằm ở request-specific boundary

Nếu muốn tự retry GET 503, có thể thêm `retry({count:2,delay:...})` **trong inner Observable**, trước `catchError`. Cần thêm cancellation và tests xác định số lần, backoff và loại lỗi retry. Không retry 401/403 vô điều kiện; không dùng cùng policy cho POST tạo hợp đồng khi chưa có backend idempotency.

## 20. OnPush component: tiêu thụ SignalStore đúng owner

### 20.1. Standalone component tối giản

```ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-inventory-lab',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  providers: [InventoryLabStore],
  template: `
    <section aria-label="Tìm thiết bị">
      <label for="inventory-query">Từ khóa</label>
      <input
        id="inventory-query"
        #queryInput
        [value]="store.query()"
        (input)="store.setQuery(queryInput.value)"
      />

      <button
        type="button"
        (click)="store.search()">
        Tìm
      </button>

      <button
        type="button"
        (click)="store.reset()">
        Đặt lại
      </button>

      <button
        type="button"
        (click)="store.setOnlyAvailable(
          !store.onlyAvailable()
        )">
        Chỉ còn hàng
      </button>

      <button
        type="button"
        (click)="store.setCategory('camera')">
        Nhóm máy ảnh
      </button>

      <p class="workspace">
        Workspace: {{ store.workspaceId() }}
      </p>

      @if (store.loading()) {
        <p role="status">Đang tải...</p>
      }

      @if (store.errorText(); as message) {
        <p role="alert">{{ message }}</p>
        <button
          type="button"
          (click)="store.retry()">
          Thử lại
        </button>
      }

      @if (store.remote().tag === 'ready') {
        <p class="result-count">
          Hiển thị {{ store.visibleCount() }}
          trên tổng {{ store.totalResults() }}
        </p>

        @if (store.visibleCount() === 0) {
          <p>Không có thiết bị phù hợp.</p>
        }

        <ul>
          @for (
            item of store.visibleItems();
            track item.id
          ) {
            <li>
              {{ item.name }} —
              {{ item.available ? 'Còn hàng' : 'Đã thuê' }}
            </li>
          }
        </ul>
      }
    </section>
  `,
})
export class InventoryLabComponent {
  readonly store = inject(InventoryLabStore);
}
```

Component-scoped provider đảm bảo mỗi instance có state riêng; destroy component sẽ destroy store owner. Nếu feature cần chia sẻ state giữa nhiều routes/components, chuyển provider sang **feature/route scope có chủ đích** và test rõ lifetime. Không cấp root store chỉ vì muốn thuận tiện cho test.

### 20.2. Bốn thuộc tính cần nhìn trong template

1. SignalStore methods nhận intent qua Angular event.
2. `loading()`/`errorText()` là **computed**, không phải writable booleans do component giữ riêng.
3. `@if (remote().tag==='ready')` phân biệt không có kết quả với chưa tải/lỗi.
4. `@for track item.id` giữ identity rows theo ID ổn định; nó không tự giải quyết state update, cache hoặc request cancellation.

### 20.3. TestBed với component-scoped store

```ts
import { TestBed } from '@angular/core/testing';

describe('InventoryLabComponent', () => {
  let fake: FakeInventoryGateway;

  beforeEach(() => {
    fake = new FakeInventoryGateway();

    TestBed.configureTestingModule({
      imports: [InventoryLabComponent],
      providers: [
        {
          provide: INVENTORY_GATEWAY,
          useValue: fake,
        },
      ],
    });
  });

  // Các cases 20.4–20.6 dùng setup này.
});
```

Vì store nằm trong `providers` của component, `TestBed.inject(InventoryLabStore)` **không** lấy đúng component owner. Hãy dùng `fixture.componentInstance.store` hoặc `fixture.debugElement.injector.get(InventoryLabStore)`. Không cung cấp thêm một root store trong test rồi tưởng nó là instance template đang đọc.

### 20.4. Test DOM theo các mốc bất đồng bộ

```ts
it('loading -> ready -> local filter không thêm request',
  async () => {
    const fixture =
      TestBed.createComponent(InventoryLabComponent);

    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector('input')!;
    const buttons = root.querySelectorAll('button');

    // Button đầu tiên là Tìm; thao tác qua DOM thật.
    input.value = 'kit';
    input.dispatchEvent(new Event('input', { bubbles: true }));
    buttons[0].click();

    await fixture.whenStable();

    expect(root.textContent).toContain('Đang tải');
    expect(fake.requests.length).toBe(1);

    fake.pending('kit').respond(W1_KIT);
    await fixture.whenStable();

    expect(root.textContent)
      .toContain('Hiển thị 3 trên tổng 3');
    expect(root.textContent).toContain('Máy ảnh A');
    expect(root.textContent).toContain('Ống kính B');

    // Nút thứ 3 là local availability filter.
    buttons[2].click();
    await fixture.whenStable();

    expect(root.textContent)
      .toContain('Hiển thị 2 trên tổng 3');
    expect(fake.requests.length).toBe(1);

    fixture.destroy();
  },
);
```

Thao tác DOM qua `input.dispatchEvent`/`button.click` giúp kiểm tra cả event binding lẫn SignalStore. Fake giữ request pending để quan sát loading trước success. `fixture.whenStable()` đợi Angular xử lý notifications; nó **không** tự resolve một request pending, nên test phải gọi `fake.respond(...)`.

### 20.5. Test error UI và retry qua component

```ts
it('HTTP error hiển thị alert rồi Retry thành công',
  async () => {
    const fixture =
      TestBed.createComponent(InventoryLabComponent);

    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const input = root.querySelector('input')!;
    input.value = 'camera';
    input.dispatchEvent(new Event('input', { bubbles: true }));

    root.querySelector('button')!.click();
    fake.pending('camera').fail(new Error('offline'));

    await fixture.whenStable();

    expect(root.querySelector('[role="alert"]')
      ?.textContent).toContain('Không tải được');

    // Retry button chỉ xuất hiện khi errorText != null.
    const retry = Array.from(root.querySelectorAll('button'))
      .find(button => button.textContent?.includes('Thử lại'));

    expect(retry).toBeDefined();
    retry!.click();

    fake.pending('camera').respond([CAMERA_A]);
    await fixture.whenStable();

    expect(root.querySelector('[role="alert"]')).toBeNull();
    expect(root.textContent).toContain('Máy ảnh A');

    fixture.destroy();
  },
);
```

Test vừa kiểm tra **state failure** vừa xác minh người dùng có thể phát intent Retry sau lỗi; không thay Store mới để cứu pipeline.

### 20.6. Destroy component hủy GET của chính nó

```ts
it('destroy component-scoped SignalStore hủy pending GET',
  () => {
    const fixture =
      TestBed.createComponent(InventoryLabComponent);

    fixture.detectChanges();

    const store = fixture.componentInstance.store;
    store.setQuery('kit');
    store.search();

    const request = fake.pending('kit');
    expect(request.status).toBe('pending');

    fixture.destroy();

    expect(request.status).toBe('cancelled');
    expect(request.respond(W1_KIT)).toBeFalse();
  },
);
```

Ở đây `rxMethod` có owner là injector của SignalStore do component provide. Nếu store được provide ở root injector, `fixture.destroy()` **không nhất thiết** destroy store root; lúc đó test phải đổi theo scope thực tế, không kết luận cleanup sai chỉ vì một root store còn sống sau component destroy.

## 21. Mở rộng kiến trúc: thêm cache, phân trang và nhiều workspace

Lab hiện tại **không có cache**: mỗi lần `search()` với query không rỗng là một request mới. Đó là policy đơn giản, dễ kiểm tra. Khi sản phẩm lớn hơn, thêm cache phải làm rõ key, thời gian sống và cách invalidation.

### 21.1. Cache key phải chứa scope

```ts
export type InventoryCacheKey = Readonly<{
  workspaceId: string;
  query: string;
  page: number;
  pageSize: number;
}>;

export function cacheKeyOf(key: InventoryCacheKey): string {
  return JSON.stringify([
    key.workspaceId,
    key.query,
    key.page,
    key.pageSize,
  ]);
}
```

Không dùng mỗi `query` làm cache key nếu cùng query có thể được tìm trong W1/W2. Cache chưa đủ quyền khi user logout và login phiên khác; nên có **session/authorization scope** trong owner hoặc clear cache khi phiên thay đổi.

### 21.2. Computed không phải nơi duy trì TTL

`computed` có thể lọc, sắp xếp hoặc tính count trên dữ liệu cached, nhưng không nên tự `Date.now()` rồi xóa entry và gọi HTTP trong một getter. TTL/invalidation là policy của cache owner/Effect/async method, cần clock fake khi test.

### 21.3. Pagination thay đổi remote key và data union

Khi thêm trang:

```ts
type PagedSearchKey = SearchKey & Readonly<{
  page: number;
  pageSize: number;
}>;

type PagedResponse<T> = Readonly<{
  items: readonly T[];
  total: number;
  page: number;
  pageSize: number;
}>;
```

`totalResults` trong lab hiện tại là **số items của response**. Với pagination, nó có thể khác tổng số items toàn bộ kết quả từ server. Đừng giữ tên `totalResults` nhưng thay nghĩa không cập nhật UI/tests. Khi page key đổi, có thể dùng `switchMap` latest-only, còn infinite scroll cần thêm policy khác như `concatMap`/entity merge và guard theo page.

### 21.4. Khi nào dữ liệu stale được hiển thị có chủ đích?

Lab chọn xóa visible rows trong lúc remote loading vì `RemoteState.loading` không chứa `items`. Một app có thể muốn giữ dữ liệu cũ với nhãn stale:

```ts
type RefreshingRemote = Readonly<{
  tag: 'refreshing';
  key: SearchKey;
  requestId: number;
  staleItems: readonly Equipment[];
}>;
```

Khi refresh **cùng key**, việc giữ stale items có thể tốt cho UX. Khi đổi workspace, không được hiển thị dữ liệu W1 như kết quả mới của W2. Nếu mở rộng union, phải bổ sung tests phân biệt **stale được gắn nhãn** và **ready của key mới**.

## 22. Tối ưu computed và đọc Signals đúng cách

### 22.1. Dependency tracking của derived Signal

Trong `withComputed`, `visibleItems` phụ thuộc `remote`, `onlyAvailable` và `category`. Nó **không** phụ thuộc `query` trực tiếp. Do đó:

- `setOnlyAvailable` khiến visible list được tính lại khi đọc.
- `setCategory` khiến visible list được tính lại khi đọc.
- `setQuery` **chỉ đổi form state**, chưa thay remote hay local filters; visible list cũ giữ nguyên theo policy search-on-submit.
- `search` đặt remote loading; visible list chuyển về rỗng.
- Response ready tạo remote state mới; visible list được tính từ items mới.

Không kỳ vọng một `computed` sẽ chạy đúng một lần cho mỗi state update; Angular Signals có memoization và lazy evaluation.

### 22.2. Filter theo state nhưng tránh duplicate computation

Nhờ `withComputed` thứ hai:

```ts
withComputed(({ visibleItems }) => ({
  visibleCount: computed(() => visibleItems().length),
}))
```

`visibleCount` dùng kết quả của `visibleItems` thay vì lọc array lần thứ hai. Nếu UI chỉ dùng `visibleCount` mà không dùng list, việc tính list vẫn cần thiết để biết count; nếu dataset quá lớn và cần counts riêng từ server, thiết kế thêm API/selector phù hợp và benchmark.

### 22.3. Không mutate array từ remote state

```ts
// Anti-pattern minh họa:
// store.remote().items.push(otherItem)
// hoặc gán item.available = false trên object dùng chung.
```

Ngay cả khi TypeScript cho qua cast, mutation sẽ phá dữ liệu và làm Signal equality/derived memoization khó dự đoán. `patchState` nên nhận **state object mới**, và response parser đã tạo bản sao mỗi item. Với deep nested records, cần chính sách immutability nhất quán hơn copy một tầng.

### 22.4. `@for track id` không thay thế state correctness

`@for (item of visibleItems(); track item.id)` giữ identity DOM theo ID thiết bị. Nó không bảo đảm:

- HTTP đúng workspace;
- response A không về muộn;
- API không bị gọi hai lần;
- Signal derived state được tính đúng.

Các vấn đề đó thuộc request owner, correlation guard, source of truth và backend authorization.

### 22.5. Không kết luận “Signals luôn nhanh hơn”

Một source đã có memoized selectors và cache đúng có thể hiệu quả. Thay tất cả Observable bằng Signals chưa chứng minh performance tăng. Đo:

| Chỉ số | Bằng chứng |
| --- | --- |
| Số HTTP requests theo action | Fake gateway/HttpTestingController |
| Số lần recompute filter | Instrumentation tạm trong computed |
| Số lần OnPush view check | Angular DevTools Profiler/Test probe |
| Số DOM rows tạo/hủy | Browser devtools và track IDs |
| Độ trễ tương tác | Browser Performance trên workload thực |
| Subscription còn sống sau destroy | Teardown fake |

Performance chỉ có ý nghĩa khi correctness vẫn được bảo toàn; làm mất một command hoặc bỏ một response cần thiết không phải tối ưu hợp lệ.

## 23. SignalStore và NgRx Store/Effects: chia trách nhiệm

`NgRx SignalStore` và `NgRx Store/Effects` là hai cách tổ chức state khác nhau trong hệ sinh thái NgRx. Không cần dùng cả hai chỉ vì package có tên NgRx.

### 23.1. Khi local SignalStore phù hợp

- State thuộc một component/feature tương đối độc lập.
- UI đọc Signals, derived state không quá phức tạp.
- Có một async owner rõ: `rxMethod` cho HTTP/polling theo policy.
- Không cần global action history cho mọi transition.
- Scope component hoặc route phù hợp với lifetime của request.

### 23.2. Khi global Store/Effects có thể hợp lý hơn

- Nhiều routes chia sẻ entities/cache/permissions.
- Cần action-based audit, orchestration nhiều nguồn, hoặc debug action sequences.
- Nhiều Effects phải phối hợp và có reducer guards phức tạp.
- Việc replay/restore state theo phiên hoặc server reconciliation cần owner toàn feature.

Nếu chọn NgRx Store/Effects, có thể để component đọc `store.selectSignal(selectInventoryVm)`; bộ lọc derived trong selectors, HTTP trong Effects. Không tạo thêm một SignalStore writable mirror dữ liệu của NgRx Store mà không có hợp đồng owner rõ.

### 23.3. State vs event phải phân biệt

| Thông tin | State/Signal | Event/RxJS/NgRx action |
| --- | --- | --- |
| `onlyAvailable=true` hiện tại | Phù hợp | Không cần giữ mọi lần set |
| Bộ lọc category hiện tại | Phù hợp | Không cần ghi mọi lần chọn trùng |
| Mỗi click “Gửi yêu cầu đặt thuê” | Chỉ trạng thái hiện tại chưa đủ | Cần command event có thể phân biệt |
| Trạng thái submit loading/success/error | Phù hợp | Outcomes có thể vào reducer/store |
| Mỗi HTTP GET search-on-submit | Intent riêng cần xử lý | `rxMethod` nhận mỗi command |
| Telemetry mọi lần nhấn submit | Current value không lưu đủ occurrences | Event channel rõ |
| Danh sách items đã load | Phù hợp | HTTP stream cập nhật state |

Không dùng Signal giữ một “lastSubmit” rồi kỳ vọng một Angular effect xử lý **đủ từng lần set cùng payload**: Signal là current value, có equality/stabilization semantics khác event queue.

### 23.4. Đồng bộ form state và async state không có nghĩa hai nguồn ghi

UI form có thể là Reactive Forms hoặc Signal fields. Trong lab, input đọc `store.query()` và phát `setQuery`, còn `remote` phản ánh **lần query đã submit**. Đừng tạo một writable `items` ở component rồi đồng bộ từ store bằng `effect`; derived data cần đọc từ owner hiện hành.

## 24. Ma trận lỗi thực hành và cách phát hiện

| Lỗi triển khai | Hậu quả | Test bắt lỗi |
| --- | --- | --- |
| Gọi HTTP trong `withComputed` | Request phụ thuộc số lần đọc Signal | Initial/filtered tests assert request count |
| `setOnlyAvailable` gọi `search` | GET thừa khi lọc local | Test T3–T7 trong mục 9 |
| Chỉ có `loading` boolean riêng | A finalize có thể tắt spinner B | Test A pending → B |
| `catchError` ngoài `switchMap` | Một lỗi có thể làm pipeline command complete | A 503 → B success trên cùng store |
| `catchError(() => EMPTY)` mà không patch failure | UI kẹt loading | Test errorText/remote failure |
| `catchError(() => of([]))` | 503 bị coi là success rỗng | Test 503 khác ready([]) |
| Không dùng `defer`, gateway throw sync | Lỗi thoát projector, phá pipeline | Test synchronous throw |
| Không parse response unknown | Malformed JSON thành ready | Test 200 sai payload |
| Không guard workspace payload | W2 item xuất hiện ở W1 | Pure parse scope test |
| Không guard requestId/key | Outcome cũ ghi đè B | Test race/correlation |
| `reset` chỉ xóa input, không hủy GET | GET cũ ghi data sau reset | Fake cancel test |
| `changeWorkspace` không reset remote | Hiển thị W1 data cho W2 | Workspace test |
| `retry` không tạo command mới | Lỗi không hồi phục | Failure→retry→ready |
| `retry` dùng key form đã đổi mà không rõ policy | Retry sai query | Stale-form retry test |
| Dùng `exhaustMap` cho latest search | Query B có thể bị bỏ khi A pending | A pending→B test |
| Dùng `mergeMap` không guard | A trả muộn ghi đè B | Reverse responses test |
| Không có `switchMap`/cancel command | A vẫn pending sau reset | Fake status cancelled |
| Cùng query bị `distinctUntilChanged` tự dedupe | Nút refresh không tải lại | Same-query twice test |
| Quên provider scope | Các components dùng state lẫn nhau hoặc quá tách biệt | Component destroy/scope tests |
| Gọi `TestBed.inject` thay component injector | Test kiểm tra nhầm store instance | Component-scoped DOM test |
| HTTP fake trả `of(items)` ngay | Không test được pending/cancel | Controlled fake |
| Fake coi mọi teardown là cancelled | Completed request bị báo cancel | Fake terminal-state test |
| Gọi `fixture.detectChanges` để ép pass notification | Che lỗi scheduling của UI | `whenStable` khi phù hợp |
| Dựa vào `HttpTestingController` để suy server abort | Client cancel không là server rollback | Backend contract riêng |
| Bật retry vô hạn | HTTP lặp không giới hạn | Virtual time/attempt count |
| Cache chỉ theo query không theo workspace/session | Dữ liệu cross-scope | Scoped cache-key tests |
| Mutate `visibleItems()` hoặc `remote.items` | Mất immutability, derived state sai | State reference tests |
| Dùng `@for track $index` khi reorder | DOM identity theo vị trí | Row identity tests |
| Đọc `visibleCount===0` rồi báo “không có” khi loading | UX sai trạng thái | DOM loading/empty test |
| Xem client scope check là authorization | Không bảo vệ dữ liệu server | Backend security tests |

### 24.1. Điều phải đo ở mỗi failure mode

**Bị kẹt loading:** kiểm tra event success/error có được chuyển thành remote union state không, `catchError` có ở inner không và requestId guard có từ chối nhầm outcome mới không.

**Hiển thị kết quả cũ:** kiểm tra `switchMap`, identity của request key, trạng thái cancelled, query label và scope. Với auto-search debounce, kiểm tra cả khoảng trước khi debounce hoàn tất.

**Request thừa:** kiểm tra owner có hai subscriptions không, component có gọi `search` từ lifecycle và event cùng lúc không, local filters có vô tình mở HTTP không.

**State không cập nhật ở OnPush:** kiểm tra template thực sự đọc Signal, computed có dependency đúng không, object bị mutate cùng reference không và view có được Angular notify không.

**Thất bại chỉ trên CI:** loại bỏ real timeout, dùng fake request/HTTP testing backend và chủ động xác minh thời điểm trước/sau outcome; kiểm tra TestBed teardown giữa các ca.

## 25. Bài tập: tự xây SignalStore từ acceptance criteria

### 25.1. Đề bài

Triển khai một màn hình tìm thiết bị cho thuê theo dữ liệu mục 3. User nhập query, nhấn Tìm; client gọi một GET cho **workspace và query được submit**. Sau khi response hợp lệ, có thể lọc local theo trạng thái còn hàng và nhóm. Trong lúc HTTP pending, search mới thay search cũ; reset/đổi workspace hủy request. Error cho phép retry, nhưng không biến success rỗng thành error.

**Không viết unit tests bằng HTTP thật hoặc `setTimeout`.** Test phải kiểm soát response và quan sát request count/cancellation.

### 25.2. Tiêu chí chấp nhận

1. `InventoryLabState` có `workspaceId/query/onlyAvailable/category/remote`; `remote` là union state.
2. `InventoryLabStore` expose Signals và methods có tên rõ, không public writable `remote`.
3. `visibleItems`/`visibleCount` là computed, không mở HTTP.
4. `search()` chỉ mở HTTP khi query sau trim không rỗng.
5. HTTP response hợp lệ phải thuộc đúng workspace; response sai tạo `invalid-response`.
6. Request A pending bị hủy khi B search; B trả trước/đúng thì chỉ B được commit.
7. HTTP error A không làm pipeline mất khả năng nhận command B.
8. `retry()` sau failure cùng key mở request mới với requestId mới.
9. `reset()` giữ workspace nhưng xóa query/local filters và hủy pending GET.
10. `changeWorkspace('W2')` reset state W1, không tiếp tục hiển thị data W1.
11. Local-only filters không tăng số GET.
12. Component OnPush hiển thị loading, failure, ready và empty state khác nhau.
13. Destroy component-scoped provider giải phóng inner HTTP.
14. HTTP adapter test kiểm tra URL/method/query params, cancel và error status.
15. Một test đồng bộ chỉ đọc `store.query()` không bị nhầm với test DOM hoặc HTTP timing.

### 25.3. Timeline các thao tác độc lập

| Case | Trình tự do test quyết định | Kỳ vọng |
| --- | --- | --- |
| A | Init | Idle, 0 requests |
| B | `setQuery('kit')` | Chỉ input đổi, 0 requests |
| C | `search()`, giữ GET pending | Loading, 1 request |
| D | GET `kit` trả W1_KIT | Ready, total=3, visible=3 |
| E | Từ D, bật onlyAvailable | Visible=2, HTTP vẫn 1 |
| F | Từ E, category=camera | Visible=1, HTTP vẫn 1 |
| G | Query không có kết quả → GET trả `[]` | Ready rỗng, không failure |
| H | A=camera pending, B=lens search | A cancelled, B pending |
| I | B trả [LENS_B], A cố trả muộn | Chỉ B trong state |
| J | GET 503, gọi `retry()` | Failure rồi loading request mới |
| K | Retry thành công | Ready, errorText null |
| L | 200 trả object sai schema | Failure kind=invalid-response |
| M | W1 request pending, đổi W2 | W1 cancelled, local state reset |
| N | Gõ query mới trong khi GET cũ pending nhưng **chưa submit** | GET cũ vẫn chạy theo policy |
| O | Đã failure A, sửa form thành B rồi gọi retry | No-op, không GET mới |
| P | Component đang có request pending rồi destroy | Client subscription cancelled |
| Q | Search cùng query hai lần | Hai request IDs, request trước bị hủy nếu pending |
| R | Local category đổi trong khi GET pending | Không thêm request, filter áp dụng khi data tới |

Các case A–R là **những ca độc lập hoặc có mốc kế thừa được ghi rõ**, không phải một phép cộng tổng số HTTP của cả bộ đề. Với D–F, bắt đầu từ response W1_KIT; với các case khác, nên tạo fixture mới để assertions không phụ thuộc ca trước.

### 25.4. Nhiệm vụ lập trình

1. Định nghĩa model types/fixtures và hai hàm `sameKey`, `parseEquipment`.
2. Xây state union và initial state.
3. Viết `withComputed` cho visible items, counts, loading/error.
4. Viết `withMethods` cho form commands và tìm kiếm.
5. Dùng `rxMethod<LoadCommand>` với `switchMap`/`defer`/inner `catchError`.
6. Thêm requestId guard và key guard trước `patchState`.
7. Viết controlled fake request-per-subscription.
8. Viết unit tests A–R, bảo đảm lỗi và cancellation phân biệt được.
9. Viết HttpTestingController tests cho adapter thật.
10. Viết OnPush component và test DOM, provider scope và destroy.
11. Thử thay `switchMap` bằng `mergeMap`, ghi lại kết quả test H/I.
12. Thử chuyển `catchError` ra ngoài `switchMap`, ghi lại kết quả test J/K.
13. Đề xuất cách thêm phân trang/cache theo scope mà không làm sai ý nghĩa `totalResults`.
14. Giải thích vì sao current Signal state không tự giữ mọi event Submit.
15. Đề xuất cách đo hiệu năng khi danh sách tăng lên 1.000 items và đảm bảo correctness không giảm.

## 26. Đáp án tự đối chiếu cho timeline A–R

### 26.1. Nhóm khởi tạo và computed (A–G)

| Case | Đáp án | Lý do |
| --- | --- | --- |
| A | `remote=idle`, `requests=[]`, `visibleCount=0` | Store không auto-load |
| B | `query='kit'` nhưng remote vẫn idle | `setQuery` chỉ cập nhật form state |
| C | `remote=loading(id=1,key=W1/kit)`, có một GET pending | `search` phát LoadCommand |
| D | `remote=ready(id=1)`, total=3, available=2, visible=3 | Response W1_KIT hợp lệ |
| E | visible=2, tổng 3, requests=1 | Chỉ bật local filter còn hàng |
| F | visible=1 với [CAMERA_A], requests=1 | Giao của hai local predicates |
| G | `remote=ready(items=[])`, total=0, error=null | Empty success khác network failure |

Các trạng thái `visibleCount=0` khi idle/loading/failure đều có thể xảy ra. Do đó logic template không dựa độc nhất vào count để đoán một request đã success hay chưa.

### 26.2. Nhóm concurrency (H–I, N, Q, R)

- **H:** khi B được phát trong cùng `rxMethod`, `switchMap` unsubscribe A pending trước khi mở inner B. Fake A chuyển `cancelled`, fake B `pending`.
- **I:** fake A đã hủy nên `respond([CAMERA_A])` trả `false`; B trả [LENS_B] được commit với requestId mới.
- **N:** chỉ `setQuery('lens')` không phát LoadCommand, nên A vẫn active; kết quả hiện hành phải gắn nhãn theo `remote.key.query` đã submit, không gắn nhãn theo input chưa submit.
- **Q:** hai `search()` liên tiếp dù query giống nhau là hai intents độc lập: requestId tăng, request cũ pending bị hủy, request mới được mở.
- **R:** thay local category khi GET pending chỉ thay Signal `category`; response tới thì `computed visibleItems` đọc category mới mà không cần GET thêm.

**Khác biệt giữa event và state:** `query()` chỉ là giá trị form mới nhất. Mỗi `search()` là một command riêng, được `rxMethod` xử lý ngay theo policy của lab. Không cần tạo một writable Signal “lastCommand” rồi giả định từng lần `set` đều sinh một emission không mất mát.

### 26.3. Nhóm recovery và validation (J–K, L, O)

- **J:** HTTP 503 đi vào inner `catchError`, store chuyển `failure(kind='network')`; `retry()` với cùng key phát requestId mới và state trở lại loading.
- **K:** retry success tạo `ready`, `errorText()===null`. Pipeline vẫn sống vì catch ở inner.
- **L:** status 200 nhưng payload object thay vì array khiến `parseEquipment` throw `InvalidInventoryResponse`, store chuyển `failure(kind='invalid-response')`; lần search sau vẫn chạy.
- **O:** nếu người dùng sửa query sau failure nhưng chưa submit, `retry()` không âm thầm gọi lại key cũ; user phải `search()` query mới.

**Lỗi đồng bộ:** `defer(() => gateway.search(key))` cũng biến một synchronous throw của adapter thành inner Observable error. Không vì vậy mà mọi lỗi lập trình đều nên bị báo chung “mạng hỏng” trong production; cần phân loại và telemetry an toàn.

### 26.4. Nhóm reset, scope và lifetime (M, P)

- **M:** `changeWorkspace('W2')` thay workspace, reset input/local filters, rồi phát cancel command. Pending W1 bị unsubscribe, remote về idle; một tìm kiếm W2 về sau mới dùng W2 key.
- **P:** với `InventoryLabStore` được provide trong component, `fixture.destroy()` hủy owner của `rxMethod` và inner pending. Fake đánh dấu cancelled. Store root-scoped là contract lifetime khác.

**An toàn dữ liệu:** dù client đã cancel W1, backend vẫn phải xác thực quyền W2 và có thể đã xử lý W1 trước khi client unsubscribe. Không lấy `cancelled=true` làm bằng chứng backend đã rollback.

## 27. Thử nghiệm nâng cao: thay operator và quan sát hành vi

### 27.1. Bốn flattening operators dưới cùng một yêu cầu

| Operator trong `rxMethod` | Search B đến khi A pending | Recovery sau A error được catch | Thích hợp với use case |
| --- | --- | --- | --- |
| `switchMap` | Hủy A, mở B ngay | B mới vẫn được nhận | Latest-only search |
| `concatMap` | B xếp hàng sau A | B chạy khi A inner hoàn tất | Task queue cần giữ thứ tự |
| `mergeMap` | A và B song song | Hai task độc lập nếu inner errors được catch | Các requests độc lập cần concurrency |
| `exhaustMap` | B bị bỏ trong lúc A active | Lệnh mới sau A complete/error vẫn được nhận | Chặn double-submit trong lúc pending |

**Bài lab dùng `switchMap` có chủ đích.** Đổi thành `mergeMap` không phải một tối ưu tương đương: A có thể trả sau B và nếu không có correlation guard sẽ ghi đè state. Với requestId/key guard trong code này, stale A bị bỏ qua, nhưng A vẫn tiêu thụ tài nguyên network; test `a.status==='cancelled'` sẽ fail, đúng với sự thay đổi policy.

### 27.2. Nếu dùng `exhaustMap` mà test cho rằng B “không chạy” là bug

Giả sử A pending và user phát B. Với `exhaustMap`, B bị bỏ có chủ đích. Muốn test khả năng tiếp tục sau HTTP error phải phát **C sau khi A error đã được catch và inner complete**. Không dùng việc B bị bỏ như bằng chứng outer pipeline đã chết.

### 27.3. Không đặt `catchError` bên ngoài toàn pipeline

```ts
// SAI với một command stream phải tiếp tục nghe lâu dài:
rxMethod<LoadCommand>(pipe(
  switchMap(command => gateway.search(/* key */)),
  catchError(() => EMPTY),
));
```

Nếu error chạm tới outer pipeline và handler trả `EMPTY`, RxJS pipeline có thể complete; những `LoadCommand` sau không còn được xử lý. Hơn nữa, store có thể ở loading mãi vì không có failure state. Đúng hơn: `catchError` bên trong request-specific Observable, patch failure theo requestId rồi return `EMPTY` cho **chỉ inner ấy**.

### 27.4. Khi cần test timeout hoặc retry backoff

Dùng RxJS `TestScheduler.run` cho operators có time semantics như `debounceTime`, `delay` hoặc `retry` có delay. Dùng fake request-per-subscription hoặc `HttpTestingController` cho store/integration tests. Không trộn tùy tiện `fakeAsync/tick` với real timers, native Promise và virtual scheduler trong cùng một assertion; mỗi tầng nên có một nguồn điều khiển thời gian rõ.

### 27.5. Khi thêm optimistic update

Nếu user có thể đặt thuê thiết bị bằng POST, muốn đổi `available=false` ngay trên UI trước server confirm:

1. Định nghĩa command/outcome riêng cho mutation.
2. Gán ID/idempotency key theo giao dịch.
3. Đưa optimistic state và pending mutation vào store owner.
4. Xác định rollback/reconciliation khi server reject.
5. Không coi unsubscribe HTTP POST là bằng chứng transaction được rollback.
6. Viết tests cho double click, retry, out-of-order server responses, logout và scope.

Đây là một bài toán **khác** với GET latest-only trong lab. Không tái sử dụng `switchMap` search cho POST có side effect mà chưa thiết kế contract.

## 28. Checklist hoàn thành lab

### 28.1. Kiến trúc và API

- [ ] `InventoryLabStore` dùng `withState` cho current state và remote state union.
- [ ] Remote state không có các flags loading/error độc lập có thể mâu thuẫn.
- [ ] Có `workspaceId` và `query` là remote key; có requestId cho mỗi intent search.
- [ ] `onlyAvailable`/`category` là local filters, không buộc HTTP reload.
- [ ] `withComputed` tạo list/count/loading/error, không có side effects.
- [ ] `visibleCount` suy ra từ `visibleItems`, tránh lặp filter không cần thiết.
- [ ] `withMethods` giữ quyền cập nhật state và phát commands.
- [ ] `rxMethod` quản lý luồng GET/cancel theo lifetime store owner.
- [ ] `switchMap` dùng có chủ đích cho latest-only, không mặc định cho POST.
- [ ] `defer` bao adapter để synchronous throw vào inner error channel.
- [ ] `catchError` ở inner; error không làm command stream chết.
- [ ] Response chỉ được commit khi đúng requestId/key đang loading.
- [ ] Các updater không mutate object/array do store expose.
- [ ] Public component không tự `patchState` hoặc giữ writable items copy.

### 28.2. Hợp đồng dữ liệu

- [ ] Response `unknown` được validate tại đúng boundary.
- [ ] `[]` là success rỗng, không bị biến thành failure.
- [ ] HTTP 503 khác HTTP 401/403 và invalid JSON.
- [ ] Payload W2 không được chấp nhận vào W1 state.
- [ ] Backend vẫn xác thực quyền truy cập workspace.
- [ ] Không đưa raw HTTP error chứa thông tin nhạy cảm vào UI state/log.
- [ ] Đổi workspace reset local form, remote state và pending request cũ.
- [ ] Retry failure chỉ dùng đúng query/workspace hiện hành.
- [ ] Nếu dùng cache, key bao gồm scope và policy invalidation.
- [ ] Nếu dùng pagination, tổng số kết quả được định nghĩa lại rõ ràng.

### 28.3. Test bất đồng bộ

- [ ] Có controlled fake mới cho mỗi `it`.
- [ ] Fake tạo request **khi subscribe**, không chỉ khi method được gọi.
- [ ] Fake phân biệt pending, completed, failed và cancelled.
- [ ] Test loading khi request đang chờ.
- [ ] Test success trước/sau khi fake trả data.
- [ ] Test local filters không tăng request count.
- [ ] Test A pending→B, A cancelled và B ready đúng key.
- [ ] Test hai lần search cùng query tạo hai request IDs.
- [ ] Test chỉ sửa query chưa submit không hủy request theo policy đã chọn.
- [ ] Test HTTP error A rồi B success **cùng store instance**.
- [ ] Test retry failure A thành success với requestId mới.
- [ ] Test response malformed thành invalid-response rồi search tiếp.
- [ ] Test gateway throw đồng bộ có thể được catch.
- [ ] Test reset/changeWorkspace hủy request pending.
- [ ] Test query rỗng không tạo HTTP.
- [ ] Test HTTP adapter bằng `provideHttpClient` + `provideHttpClientTesting` đúng thứ tự.
- [ ] `http.verify()` xác nhận không còn request bất ngờ.
- [ ] Không cố flush `TestRequest` đã bị cancelled.
- [ ] Không dùng real timeout để đợi fake resolve.

### 28.4. Component và hiệu năng

- [ ] Component dùng OnPush và đọc Signals trực tiếp trong template.
- [ ] Loading, empty success, failure và ready được phân biệt bằng tag.
- [ ] Template events gọi store methods, không tự subscribe gateway.
- [ ] `@for` dùng track ID ổn định cho row identity.
- [ ] Test DOM đọc đúng state sau `fixture.whenStable()`/change detection phù hợp.
- [ ] Component-scoped store được lấy từ component injector, không nhầm root instance.
- [ ] Destroy component hủy inner pending theo đúng provider scope.
- [ ] Không tạo duplicate API request từ lifecycle và button event.
- [ ] Có số đo request count/DOM correctness trước khi tuyên bố tối ưu hiệu năng.
- [ ] Không dùng Signals làm event log cho mọi Submit khi requirement đòi đủ occurrences.

## 29. Tổng kết và bản đồ lựa chọn

| Nhu cầu của feature | Công cụ/nguyên tắc | Điều cần chứng minh |
| --- | --- | --- |
| Lưu query/local filters hiện hành | `withState` | Snapshot đúng, scope đúng |
| Tạo filtered view và counts | `withComputed`/`computed` | Không sửa remote items và không gọi HTTP |
| Phát intent search/retry/reset | `withMethods` | Mỗi command có nghĩa rõ |
| Điều phối GET bất đồng bộ | `rxMethod` + `switchMap` | B thay A, A unsubscribe |
| Xử lý API error | Inner `catchError` + failure union | A lỗi không làm B bị mất |
| Chặn outcome lỗi thời | requestId + `SearchKey` | Chỉ active request commit |
| Tách network khỏi store | `InventoryGateway` token | Unit test dùng fake, production dùng HTTP |
| Kiểm soát thời điểm response | Controlled cold fake | Pending/success/error/cancel |
| Xác nhận HTTP params thật | `HttpTestingController` | URL và query đúng |
| Render hiệu quả | OnPush + Signal reads + `@for track id` | DOM đúng, lifecycle đúng |
| Bảo vệ workspace | Client scope guard + backend authorization | Không hiển thị stale; server kiểm quyền |
| Tối ưu sâu | Cache key/Profiler/virtualization | Benchmark có bối cảnh và regression pass |

**Ghi nhớ:** Một SignalStore tốt không cố biến mọi luồng thành Signal. `withState` giữ **state hiện hành**; `withComputed` tạo **giá trị dẫn xuất thuần**; `withMethods` và `rxMethod` quản lý **command và side effect bất đồng bộ**; RxJS `switchMap` giải quyết latest-only cancellation; requestId/key guard bảo vệ commit; HTTP adapter giữ I/O ngoài store. Kiểm thử cần quan sát **trạng thái trước/sau response, số request, lỗi, hủy, scope và teardown**. Khi local filters làm thay đổi danh sách mà không thêm HTTP, và yêu cầu A không thể ghi đè B, lab đã đạt mục tiêu kết hợp Signals với luồng bất đồng bộ một cách nhất quán.
