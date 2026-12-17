# Đóng gói API store để component chỉ phát ý định

Một màn hình Angular cho phép nhân viên chọn thiết bị trước khi lập phiếu thuê. Người dùng có thể tìm theo tên, lọc trạng thái, chọn một thiết bị, làm mới danh sách và chuyển sang workspace khác. Dữ liệu đến từ HTTP; kết quả tìm kiếm cũ không được ghi đè kết quả mới, và màn hình phải phân biệt rõ **không có thiết bị phù hợp** với **không tải được dữ liệu**.

Giải pháp vội vàng thường đưa một `ComponentStore` trực tiếp cho template rồi để component gọi `patchState`, tạo `Observable.subscribe`, cấp `requestId` hoặc quyết định dùng `switchMap`. Khi đó mỗi component phải biết quá nhiều chi tiết nội bộ. Bài học này thiết kế một ranh giới khác:

> **Component phát ý định nghiệp vụ; facade công khai một view model chỉ đọc; ComponentStore sở hữu state, updater, selector và Effects; HTTP adapter sở hữu transport.**

Đây là bài **“Đóng gói API store để component chỉ phát ý định”** của chương **NgRx ComponentStore**, thuộc module **ANGULAR_REACTIVE_PROGRAMMING** — tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy request cũ và kiểm thử chuyển trạng thái.

Bài sử dụng Angular hiện đại với component standalone, cú pháp template `@if`/`@for`, `ComponentStore` của `@ngrx/component-store` và `selectSignal`. Các endpoint và dữ liệu thuê thiết bị là **giả định học tập**, không phải API của một sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **public intent**, **public read model** và **internal state operation**.
2. Đóng gói `ComponentStore` sau một facade để component không cần biết `setState`, `patchState`, `updater` hay `effect`.
3. Thiết kế API nhỏ, gọi theo ngôn ngữ người dùng: `searchChanged`, `availabilityChanged`, `selectEquipment`, `refresh`, `openWorkspace` và `retry`.
4. Phân biệt **read-only Signal** và state writable; không lưu các bản sao writable của cùng dữ liệu.
5. Mô hình hóa `idle/loading/ready/error`, selection, filter và tính stale của dữ liệu.
6. Phân tách updater đồng bộ với Effect bất đồng bộ trong `ComponentStore`.
7. Dùng `switchMap` với debounce **bên trong inner stream** để hủy yêu cầu cũ ngay khi có intent mới.
8. Bảo vệ state bằng `requestId` và query key, không chỉ dựa vào cancellation phía client.
9. Quy định chính sách riêng cho `refresh` cùng query và cho tìm kiếm/scope khác.
10. Đặt providers đúng phạm vi component/route để state không vô tình chia sẻ giữa hai widget.
11. Kiểm thử bằng pure-function tests, `TestBed`, `HttpTestingController` và fake facade mà không cần dựng toàn bộ Store cho mọi UI test.
12. Nhận ra khi nào đủ dùng component-local `signal`, khi nào dùng `ComponentStore` và khi nào nên dùng state toàn ứng dụng.

## 2. Câu chuyện trước và sau khi đóng gói

### 2.1. Khi component biết quá nhiều

```ts
// Anti-pattern: component điều khiển internals.
export class EquipmentPickerBadComponent {
  readonly store = inject(EquipmentPickerStateStore);

  search(text: string): void {
    this.store.patchState({ search: text, loading: true });
    // Component tiếp tục tự debounce, gọi API,
    // subscribe và cập nhật kết quả/lỗi...
  }
}
```

Những vấn đề xuất hiện ngay:

- Component quyết định cấu trúc state (`search` và `loading`), thay vì mô tả nhu cầu tìm kiếm.
- Một màn hình khác có thể quên debounce, hủy request cũ hoặc đặt error flag.
- Component có thể cập nhật state thành `ready` khi không có HTTP success.
- Khi đổi shape state, nhiều component phải sửa.
- Kiểm thử nút bấm buộc dựng state/HTTP internals dù chỉ muốn kiểm tra intent.
- Vòng đời subscription phân tán giữa component và store.

`ComponentStore` có các API state/updater mà code nội bộ sử dụng được. **Vì thế chỉ đánh dấu một vài method là `private` chưa tạo boundary hoàn chỉnh** nếu consumer vẫn inject class store cụ thể và có quyền gọi các API kế thừa.

### 2.2. Sau khi đóng gói: component chỉ đọc và gửi intent

```ts
export class EquipmentPickerComponent {
  readonly picker = inject(EquipmentPickerFacade);

  onSearchInput(event: Event): void {
    const text = (event.target as HTMLInputElement).value;
    this.picker.searchChanged(text);
  }

  onRefresh(): void {
    this.picker.refresh();
  }
}
```

Template chỉ đọc `picker.vm()` và gọi những method có ý nghĩa. Nó không biết query key, request ID, API URL, operator RxJS hay cách reset stale data.

### 2.3. Sơ đồ dependency

```mermaid
flowchart LR
    UI[EquipmentPickerComponent] --> API[EquipmentPickerFacade]
    API --> STORE[ComponentStore nội bộ]
    STORE --> SELECT[Selectors / VM]
    STORE --> FX[ComponentStore Effect]
    FX --> HTTP[EquipmentApi / HttpClient]
    HTTP --> FX
    SELECT --> API
    API --> UI
```

Chiều phụ thuộc chủ động đi từ consumer vào **public facade**, không đi từ state internals lên template. Đường trả dữ liệu là một Signal/Observable chỉ đọc, không phải setter.

## 3. Phân biệt đúng các thuật ngữ

| Khái niệm | Trong ví dụ | Ai sở hữu? |
| --- | --- | --- |
| **Intent** | “Tìm máy ảnh”, “Chọn CAM-A”, “Làm mới” | UI phát, facade nhận |
| **Command method** | `searchChanged(text)` | Facade public |
| **State** | `filter`, `items`, `phase`, `activeRequestId` | ComponentStore internal |
| **Updater/state transition** | Vào loading, nhận success, chọn ID | ComponentStore internal |
| **Selector/view model** | `vm()`, `hasStaleData`, selected equipment | Store tính, facade công khai |
| **Effect** | Mở HTTP, cancel GET cũ, map lỗi | ComponentStore internal |
| **API adapter** | `GET /api/equipments` | Service transport |
| **Ownership/scope** | Một picker instance theo component | DI provider ở picker |
| **Authorization** | Quyền đọc thiết bị của workspace | Backend |

Một facade không bắt buộc là class riêng trong mọi dự án. Nếu nhóm code hoàn toàn nội bộ và không cần enforce ranh giới, có thể đưa public methods có tên rõ trực tiếp lên `ComponentStore`. Ở bài này, **class facade riêng** được dùng để làm boundary rõ nhất: phía ngoài không có lý do import class nội bộ.

## 4. Dữ liệu và hợp đồng ứng dụng

### 4.1. Thiết bị, bộ lọc và truy vấn

```ts
export type Availability =
  | 'available'
  | 'rented';

export type AvailabilityFilter =
  | Availability
  | 'all';

export type Equipment = Readonly<{
  id: string;
  name: string;
  availability: Availability;
  workspaceId: string;
  pricePerDayVnd: number;
}>;

export type EquipmentFilter = Readonly<{
  search: string;
  availability: AvailabilityFilter;
}>;

export type EquipmentQuery = Readonly<{
  workspaceId: string;
  filter: EquipmentFilter;
}>;

export const DEFAULT_FILTER: EquipmentFilter = {
  search: '',
  availability: 'all',
};
```

Tên method **`searchChanged`** có thể hiểu là ý định “giá trị người dùng đang tìm đổi”, không hứa bản thân method mở HTTP ngay. Facade được quyền thay debounce/caching trong tương lai mà component không phải sửa.

### 4.2. Dữ kiện học tập cố định

```ts
export const CAMERA_A: Equipment = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  availability: 'available',
  workspaceId: 'W1',
  pricePerDayVnd: 350_000,
};

export const LENS_B: Equipment = {
  id: 'LENS-B',
  name: 'Ống kính B',
  availability: 'rented',
  workspaceId: 'W1',
  pricePerDayVnd: 180_000,
};

export const LIGHT_C: Equipment = {
  id: 'LIGHT-C',
  name: 'Đèn C',
  availability: 'available',
  workspaceId: 'W2',
  pricePerDayVnd: 90_000,
};

export const W1_ITEMS: readonly Equipment[] = [
  CAMERA_A,
  LENS_B,
];
```

Giá là **VND/ngày**, không phải cents. Các workspace W1/W2 là dữ kiện giả định. Backend vẫn phải xác thực quyền truy cập workspace theo user/session. Lọc phía client chỉ làm giảm khả năng hiển thị sai, **không thay authorization**.

### 4.3. Tạo query key thuần, tránh va chạm

```ts
export function normalizeSearch(search: string): string {
  return search.trim().toLocaleLowerCase('vi');
}

export function queryKey(query: EquipmentQuery): string {
  return JSON.stringify([
    query.workspaceId,
    normalizeSearch(query.filter.search),
    query.filter.availability,
  ]);
}
```

Dùng `JSON.stringify` cho một tuple với thứ tự field cố định giúp tránh kiểu ghép chuỗi mơ hồ như `workspace + '|' + search`. Đây chỉ là **key local để nhận biết cùng truy vấn**, không phải hash bảo mật hoặc cache key server.

Ví dụ:

```ts
expect(queryKey({
  workspaceId: 'W1',
  filter: { search: '  MÁY ', availability: 'all' },
})).toBe(queryKey({
  workspaceId: 'W1',
  filter: { search: 'máy', availability: 'all' },
}));
```

Nếu sản phẩm cần tìm không dấu hoặc full-text search, `toLocaleLowerCase('vi')` chưa đáp ứng. Định nghĩa quy tắc chuẩn hóa phù hợp rồi bảo đảm HTTP và query key sử dụng **cùng quy tắc**.

## 5. Mô hình state: tách dữ liệu khỏi trạng thái tải

### 5.1. Một state slice đủ biểu diễn UI

```ts
export type PickerPhase =
  | 'idle'
  | 'loading'
  | 'ready'
  | 'error';

export type EquipmentPickerState = Readonly<{
  workspaceId: string | null;
  filter: EquipmentFilter;

  // Kết quả từ lần GET được chấp nhận gần nhất.
  items: readonly Equipment[];
  dataKey: string | null;

  // Lần request đang được phép ghi state.
  activeRequestId: number | null;

  phase: PickerPhase;
  errorMessage: string | null;
  selectedId: string | null;
}>;

export const INITIAL_PICKER_STATE: EquipmentPickerState = {
  workspaceId: null,
  filter: DEFAULT_FILTER,
  items: [],
  dataKey: null,
  activeRequestId: null,
  phase: 'idle',
  errorMessage: null,
  selectedId: null,
};
```

Không lưu cả `selectedEquipment` như một object writable. Chỉ giữ `selectedId`; view model tìm object từ `items` mới nhất. Khi kết quả mới không còn ID được chọn, store phải reset selection theo policy.

### 5.2. Read model không phơi các trường kỹ thuật

```ts
export type EquipmentPickerVm = Readonly<{
  workspaceId: string | null;
  filter: EquipmentFilter;
  items: readonly Equipment[];
  selectedId: string | null;
  selectedEquipment: Equipment | null;
  phase: PickerPhase;
  errorMessage: string | null;
  canRetry: boolean;
  hasStaleData: boolean;
}>;
```

VM không có `activeRequestId` hay `dataKey`. Consumer chỉ cần biết dữ liệu có được xác nhận cho query hiện tại chưa, có cần gắn nhãn stale và có nút thử lại hay không.

### 5.3. Projector thuần từ internal state sang VM

```ts
export function toPickerVm(
  state: EquipmentPickerState,
): EquipmentPickerVm {
  const currentKey = state.workspaceId === null
    ? null
    : queryKey({
        workspaceId: state.workspaceId,
        filter: state.filter,
      });

  const matchingData =
    state.dataKey !== null &&
    state.dataKey === currentKey;

  const selectedEquipment =
    state.items.find(x => x.id === state.selectedId) ?? null;

  return {
    workspaceId: state.workspaceId,
    filter: state.filter,
    items: state.items,
    selectedId: state.selectedId,
    selectedEquipment,
    phase: state.phase,
    errorMessage: state.errorMessage,
    canRetry:
      state.workspaceId !== null &&
      state.phase === 'error',
    hasStaleData:
      matchingData &&
      state.items.length > 0 &&
      (state.phase === 'loading' ||
        state.phase === 'error'),
  };
}
```

**Chính sách trong bài:** Chỉ giữ data cũ khi `refresh` cho **cùng query key**. Khi search/availability/workspace đổi, xóa rows cũ. Vì thế `hasStaleData` có thể true sau một lỗi refresh nhưng không bao giờ dùng rows W1 như thể là dữ liệu W2.

### 5.4. Các trạng thái không đồng nghĩa nhau

| Tình huống | `phase` | `items` | `hasStaleData` |
| --- | --- | --- | --- |
| Chưa có workspace | `idle` | `[]` | false |
| Tìm kiếm mới chưa có kết quả | `loading` | `[]` | false |
| GET thành công, không có bản ghi | `ready` | `[]` | false |
| GET lỗi, không có cache cùng key | `error` | `[]` | false |
| Refresh cùng key khi có dữ liệu | `loading` | Giữ snapshot cũ | true |
| Refresh cùng key lỗi | `error` | Giữ snapshot cũ | true |
| Chuyển W1 → W2 | `loading` | `[]` | false |

Một mảng rỗng là dữ liệu hợp lệ khi `phase='ready'`. **Lỗi HTTP không phải một kết quả rỗng thành công.** Đây là invariant mà facade và tests cần bảo vệ.

## 6. HTTP adapter: một nơi quản lý URL và DTO

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class EquipmentApi {
  private readonly http = inject(HttpClient);

  list(
    query: EquipmentQuery,
  ): Observable<readonly Equipment[]> {
    return this.http.get<readonly Equipment[]>(
      '/api/equipments',
      {
        params: {
          workspaceId: query.workspaceId,
          q: normalizeSearch(query.filter.search),
          availability: query.filter.availability,
        },
      },
    );
  }
}
```

`HttpClient.get<T>` là một lời khẳng định type cho TypeScript, **không runtime-validate response**. Trong ứng dụng thực, adapter cần kiểm tra schema, ID, số tiền và phân quyền server; ví dụ tập trung vào boundary ComponentStore.

HTTP request ở đây là GET đọc danh sách. Khi tác vụ thành **POST có thể tạo đơn thuê**, unsubscribe phía client không đủ khẳng định server rollback; cần idempotency key và reconciliation riêng.

## 7. Phân công file và phạm vi import

Một cấu trúc feature dễ bảo trì:

```text
features/equipment-picker/
  equipment-picker.contract.ts      # public types
  equipment-picker.facade.ts        # public intents + VM
  equipment-picker.providers.ts     # public provider function
  equipment-picker.component.ts     # UI, dùng facade
  internal/
    equipment-picker.state.ts       # state + toPickerVm
    equipment-picker.state-store.ts # ComponentStore, Effect
    equipment-picker.api.ts         # HTTP adapter
  index.ts                          # public entrypoint
```

Đường dẫn minh họa, không yêu cầu tạo thêm file ngoài Markdown được giao. Code trong một feature có quyền import các file `internal`; **consumer ngoài feature** chỉ nên import public entrypoint.

### 7.1. Quy tắc trách nhiệm

- `contract.ts`: types và giá trị public ổn định.
- `state.ts`: internal state shape, key/VM pure helpers (chỉ export nội bộ).
- `state-store.ts`: updaters, Effects, quản lý request ID và state transition.
- `facade.ts`: read VM, commands có tên theo use case.
- `providers.ts`: owner/scope DI, che class implementation.
- `component.ts`: inputs, events, rendering, accessibility.
- `api.ts`: transport và runtime data decoding nếu cần.

**Lưu ý TypeScript:** Một class nội bộ vẫn phải được `export` từ file của nó để facade/import nội bộ truy cập. “Internal” ở đây nghĩa là **không re-export từ public `index.ts`**, không phải dùng từ khóa `private` lên toàn bộ class.

## 8. API facade trước khi viết implementation

Thiết kế từ điều consumer cần, thay vì mở ra các method tiện sẵn của `ComponentStore`.

```ts
export interface EquipmentPickerCommands {
  openWorkspace(workspaceId: string | null): void;
  searchChanged(search: string): void;
  availabilityChanged(value: AvailabilityFilter): void;
  selectEquipment(id: string | null): void;
  refresh(): void;
  retry(): void;
}

export interface EquipmentPickerRead {
  readonly vm: Signal<EquipmentPickerVm>;
}
```

`Signal` được import type từ `@angular/core` trong file contract thực. Tránh API:

```ts
// Anti-pattern: bắt consumer biết implementation.
store.setState(newState);
store.patchState({ items: rows });
store.dispatch({ type: 'LOAD' });
store.runRequest({ requestId: 17, key: '...' });
store.subscribeToHttp();
```

**Một API công khai tốt là hợp đồng hành vi:** `searchChanged(text)` sẽ đổi bộ lọc và, theo chính sách hiện tại, yêu cầu search với debounce 250 ms. `refresh()` tải lại query hiện tại và có thể giữ dữ liệu cũ cùng key. `openWorkspace(null)` kết thúc scope và hủy GET còn chờ. Consumer không cần nắm được chi tiết để thực hiện đúng thao tác.

## 9. ComponentStore nội bộ: giữ quyền ghi và điều phối ở một owner

Ví dụ sau triển khai `EquipmentPickerStateStore` trong `internal/equipment-picker.state-store.ts`. Class được export **trong module nội bộ** để facade có thể import, nhưng không được re-export từ public entrypoint.

### 9.1. Job correlation và guard thuần

```ts
type LoadOrigin = 'search' | 'filter' | 'scope' | 'refresh';

export type QueryJob = Readonly<{
  requestId: number;
  key: string;
  query: EquipmentQuery;
  delayMs: number;
}>;

export function isCurrentJob(
  state: EquipmentPickerState,
  job: QueryJob,
): boolean {
  return state.workspaceId !== null &&
    state.activeRequestId === job.requestId &&
    state.workspaceId === job.query.workspaceId &&
    queryKey({
      workspaceId: state.workspaceId,
      filter: state.filter,
    }) === job.key;
}
```

Bộ đếm `requestId` và hàm `isCurrentJob` chỉ giúp tránh outcome **không thuộc yêu cầu hiện hành** được áp dụng. Chúng không thay quyền truy cập backend hay làm GET trở thành transaction.

### 9.2. Khai báo store và VM chỉ đọc

```ts
import { Injectable, inject } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';
import {
  EMPTY,
  catchError,
  of,
  switchMap,
  tap,
  timer,
} from 'rxjs';

@Injectable()
export class EquipmentPickerStateStore
  extends ComponentStore<EquipmentPickerState> {
  private readonly api = inject(EquipmentApi);
  private nextRequestId = 0;

  // ComponentStore quản lý state; Signal là read model.
  readonly vm = this.selectSignal(toPickerVm);

  constructor() {
    super(INITIAL_PICKER_STATE);
  }

  // Methods và Effect được khai báo tiếp bên dưới.
}
```

`super(INITIAL_PICKER_STATE)` khởi tạo state ngay, để facade có thể đọc `vm()` từ đầu. Không cần dùng `Subject` thứ hai chứa cùng `items`. Đối với những màn hình RxJS/AsyncPipe, `ComponentStore.select(...)` cũng có thể cung cấp Observable; không buộc mọi consumer dùng cả hai API.

**Quan trọng:** `ComponentStore` có các API kế thừa phục vụ thao tác state. Chỉ để component inject chính class này sẽ làm boundary phụ thuộc vào quy ước sử dụng. Ở mục 11, facade được tách thành **public injection token/class duy nhất**, còn class store không xuất qua public barrel.

### 9.3. Các command đồng bộ chỉ định ý định

Phần thân sau đặt **bên trong class `EquipmentPickerStateStore`**, cùng các fields đã khai báo ở 9.2:

```ts
openWorkspace(workspaceId: string | null): void {
  if (workspaceId === null) {
    // Logout/không có scope: xóa dữ liệu, hủy GET.
    this.setState(INITIAL_PICKER_STATE);
    this.runQuery(null);
    return;
  }

  const filter = this.get().filter;
  this.begin({
    workspaceId,
    filter,
  }, 'scope');
}

searchChanged(search: string): void {
  const state = this.get();
  const filter: EquipmentFilter = {
    ...state.filter,
    search,
  };

  if (state.workspaceId === null) {
    this.patchState({ filter });
    this.runQuery(null);
    return;
  }

  this.begin({
    workspaceId: state.workspaceId,
    filter,
  }, 'search');
}

availabilityChanged(value: AvailabilityFilter): void {
  const state = this.get();
  const filter: EquipmentFilter = {
    ...state.filter,
    availability: value,
  };

  if (state.workspaceId === null) {
    this.patchState({ filter });
    this.runQuery(null);
    return;
  }

  this.begin({
    workspaceId: state.workspaceId,
    filter,
  }, 'filter');
}

selectEquipment(id: string | null): void {
  if (id === null) {
    this.patchState({ selectedId: null });
    return;
  }

  const state = this.get();
  const current = state.items.find(item =>
    item.id === id &&
    item.workspaceId === state.workspaceId,
  );

  this.patchState({
    selectedId: current ? id : null,
  });
}

refresh(): void {
  const state = this.get();
  if (state.workspaceId === null) return;

  this.begin({
    workspaceId: state.workspaceId,
    filter: state.filter,
  }, 'refresh');
}

retry(): void {
  const state = this.get();
  if (state.phase !== 'error') return;
  this.refresh();
}
```

Một UI không được cấp `requestId`, không chọn operator và không truyền `dataKey`. Mỗi public method nêu **điều người dùng muốn**, nội bộ quyết định cách duy trì invariant.

### 9.4. Hàm `begin`: một chỗ bắt đầu request

```ts
// Trong EquipmentPickerStateStore:
private begin(
  query: EquipmentQuery,
  origin: LoadOrigin,
): void {
  const previous = this.get();
  const key = queryKey(query);
  const requestId = ++this.nextRequestId;

  const keepSnapshot =
    origin === 'refresh' &&
    previous.dataKey === key;

  this.patchState({
    workspaceId: query.workspaceId,
    filter: { ...query.filter },
    items: keepSnapshot ? previous.items : [],
    dataKey: keepSnapshot ? previous.dataKey : null,
    selectedId: keepSnapshot ? previous.selectedId : null,
    activeRequestId: requestId,
    phase: 'loading',
    errorMessage: null,
  });

  this.runQuery({
    requestId,
    key,
    query: {
      workspaceId: query.workspaceId,
      filter: { ...query.filter },
    },
    delayMs: origin === 'search' ? 250 : 0,
  });
}
```

Với `origin='search'`, người dùng gõ một ký tự mới thì store **cập nhật state ngay**, nhưng chỉ mở GET sau 250 ms không có search intent khác. Với `origin='filter'` hoặc `'scope'`, GET mở ngay theo policy của ví dụ. Với `refresh` cùng key đã tải thành công, giữ snapshot cũ có nhãn stale.

**Điểm cần bảo vệ:** `refresh` khi state đang tải cùng query mà chưa từng có data hợp lệ sẽ không giữ một snapshot bất kỳ vì `dataKey=null`. Việc gọi `refresh` nhiều lần thay request hiện hành, chứ không mở các GET song song.

### 9.5. Hai phương thức nhận outcome, có guard

```ts
// Trong EquipmentPickerStateStore:
private acceptSuccess(
  job: QueryJob,
  rows: readonly Equipment[],
): void {
  const state = this.get();

  if (!isCurrentJob(state, job)) return;

  // Chỉ là hàng rào hiển thị bổ sung.
  // Backend vẫn phải authorize workspace.
  const scoped = rows.filter(item =>
    item.workspaceId === job.query.workspaceId,
  );

  const selectedId =
    state.selectedId !== null &&
    scoped.some(item => item.id === state.selectedId)
      ? state.selectedId
      : null;

  this.patchState({
    items: [...scoped],
    dataKey: job.key,
    selectedId,
    phase: 'ready',
    errorMessage: null,
    activeRequestId: null,
  });
}

private acceptFailure(job: QueryJob): void {
  const state = this.get();
  if (!isCurrentJob(state, job)) return;

  // Giữ items cũ chỉ nếu begin() đã quyết định
  // đây là refresh cùng key.
  this.patchState({
    phase: 'error',
    errorMessage: 'Không tải được thiết bị.',
    activeRequestId: null,
  });
}
```

Khi API trả kết quả trống thành công, `acceptSuccess` nhận `[]` và chuyển `phase='ready'`. Khi API trả lỗi, `acceptFailure` chuyển `phase='error'`. Hai kết quả khác nghĩa dù cùng có `items=[]`.

Ở sản phẩm thực tế, dữ liệu ngoài mạng cần được validate trước khi `acceptSuccess`. Ví dụ `EquipmentApi` đang giả định JSON đúng schema; không biến việc lọc `workspaceId` trên client thành kiểm tra quyền.

### 9.6. Effect: cancel GET cũ trước khi đợi debounce mới

```ts
// Field trong EquipmentPickerStateStore:
private readonly runQuery = this.effect<QueryJob | null>(
  jobs$ => jobs$.pipe(
    switchMap(job => {
      // Command null dùng để cancel request đang active.
      if (job === null) return EMPTY;

      // Gate nằm BÊN TRONG switchMap:
      // input B hủy inner A ngay khi B tới,
      // không đợi 250 ms mới unsubscribe GET A.
      const gate$ = job.delayMs > 0
        ? timer(job.delayMs)
        : of(0);

      return gate$.pipe(
        switchMap(() =>
          this.api.list(job.query).pipe(
            tap(rows =>
              this.acceptSuccess(job, rows),
            ),
            catchError(() => {
              this.acceptFailure(job);
              // Lỗi một GET không làm chết Effect,
              // nên lần tìm kiếm sau vẫn chạy.
              return EMPTY;
            }),
          ),
        ),
      );
    }),
  ),
);
```

Về lifecycle, `ComponentStore.effect` quản lý subscription theo vòng đời store. Component không cần tự subscribe vào từng HTTP Observable. Tuy nhiên, **nếu store được provide ở root thì nó không bị hủy chỉ vì một component rời màn hình**. Vì vậy phạm vi provider có ảnh hưởng trực tiếp tới chính sách cleanup.

### 9.7. Vì sao không đặt debounce trước switchMap?

```ts
// Anti-pattern khi yêu cầu cancel ngay:
readonly loadBad = this.effect<QueryJob>(jobs$ =>
  jobs$.pipe(
    debounceTime(250),
    switchMap(job => this.api.list(job.query)),
  ),
);
```

Trong phiên bản này, khi GET A đang chạy và người dùng gõ B, action B phải đợi 250 ms **trước khi tới `switchMap`**. Trong khoảng đó GET A vẫn có thể trả về, trái chính sách latest-intent-wins tức thời của ví dụ.

Phiên bản đúng chuyển `timer(250)` vào inner `switchMap`: B tới sẽ unsubscribe GET A ngay, rồi mới đợi debounce để mở GET B.

Không phải mọi ứng dụng đều cần policy này; bài học quan trọng là **thời điểm hủy request phải là một hợp đồng được xác định và kiểm thử**, không chỉ chọn operator theo thói quen.

### 9.8. `updater` là chi tiết nội bộ, không phải API cho component

`ComponentStore` hỗ trợ định nghĩa updater chuyên biệt. Ví dụ, thay thế implementation `selectEquipment` ở mục 9.3 bằng một updater có guard:

```ts
// Biến thể bên trong EquipmentPickerStateStore.
private readonly assignSelectedId =
  this.updater<string | null>((state, id): EquipmentPickerState => {
    const allowed = id !== null && state.items.some(item =>
      item.id === id &&
      item.workspaceId === state.workspaceId,
    );

    return {
      ...state,
      selectedId: allowed ? id : null,
    };
  });

selectEquipment(id: string | null): void {
  this.assignSelectedId(id);
}
```

Đây là **biến thể thay thế** method cũ, không chép cả hai `selectEquipment` vào cùng class. Updater thuần trả state mới, giữ một điểm bảo vệ selection; component vẫn chỉ gọi `facade.selectEquipment(id)`. Nếu code nội bộ dùng `this.patchState` cho transition đơn giản, điều đó cũng hợp lệ: giá trị của boundary nằm ở **quyền sở hữu việc cập nhật**, không phải bắt mọi phép patch phải được viết bằng một updater riêng.

## 10. Những invariant mà store nội bộ phải giữ

| Sự kiện | State bắt buộc | Điều không được xảy ra |
| --- | --- | --- |
| `openWorkspace(null)` | `idle`, không items, selection null | GET cũ ghi lại rows |
| `openWorkspace('W1')` | `loading`, query W1 | Dùng rows của W2 như dữ liệu W1 |
| `searchChanged('máy')` | Filter đổi ngay, GET chờ 250 ms | GET trước không bị cancel |
| `availabilityChanged('available')` | Filter đổi, GET mới ngay | Nhầm filter với mutation items |
| `refresh()` cùng key đã có rows | Giữ snapshot, `hasStaleData=true` | Gọi stale rows là dữ liệu mới |
| GET thành công `[]` | `ready`, items rỗng | Hiển thị lỗi |
| GET lỗi không có cache | `error`, items rỗng | Hiển thị “không có thiết bị” như success |
| GET lỗi sau refresh cùng key | `error`, giữ stale rows | Xóa snapshot đã xác nhận |
| `selectEquipment('UNKNOWN')` | Selection null | Giữ object không tồn tại |
| GET mới không còn selected ID | Selection null | Trỏ selected object cũ |
| HTTP outcome sai `requestId` | Giữ state hiện tại | Ghi đè kết quả của query mới |

Các invariant là **hành vi public** dù người dùng không biết `dataKey`/`activeRequestId`. Một refactor sang SignalStore hoặc NgRx global Store vẫn phải giữ chúng nếu UI đã dựa vào hợp đồng này.

## 11. Facade công khai: component chỉ thấy Signal và commands

File `equipment-picker.facade.ts`:

```ts
import { Injectable, inject } from '@angular/core';
import type { Signal } from '@angular/core';

import type {
  AvailabilityFilter,
  EquipmentPickerVm,
} from './equipment-picker.contract';
import { EquipmentPickerStateStore } from
  './internal/equipment-picker.state-store';

@Injectable()
export class EquipmentPickerFacade {
  private readonly internal = inject(EquipmentPickerStateStore);

  readonly vm: Signal<EquipmentPickerVm> =
    this.internal.vm;

  openWorkspace(workspaceId: string | null): void {
    this.internal.openWorkspace(workspaceId);
  }

  searchChanged(search: string): void {
    this.internal.searchChanged(search);
  }

  availabilityChanged(value: AvailabilityFilter): void {
    this.internal.availabilityChanged(value);
  }

  selectEquipment(id: string | null): void {
    this.internal.selectEquipment(id);
  }

  refresh(): void {
    this.internal.refresh();
  }

  retry(): void {
    this.internal.retry();
  }
}
```

Facade không tạo `Subject`, không subscribe lại HTTP, không copy dữ liệu. Mọi lệnh ghi và mọi query thay đổi nằm ở **một owner — ComponentStore**.

### 11.1. Vì sao không public `dispatch(action)` hoặc `patch(patch)`?

```ts
// API tệ: không che được state implementation.
patch(patch: Partial<EquipmentPickerState>): void {
  this.internal.patchState(patch);
}
```

Khi consumer có thể gọi `patch({phase:'ready',items:[]})`, nó có thể tạo trạng thái không từng được server xác nhận. Phương thức `refresh()` thì ngược lại: là một intent có contract; store quyết định lúc nào chuyển phase và kết quả nào hợp lệ.

### 11.2. Vì sao facade không expose toàn bộ `internal`?

```ts
// Anti-pattern:
readonly rawStore = this.internal;
```

Dù facade class tên đẹp, consumer vẫn có thể gọi các API nội bộ qua `rawStore`. Chỉ public những read models và commands cần thiết. Trong TypeScript, `private` giúp compiler bảo vệ cách dùng; enforcement giữa modules còn cần public entrypoint, lint rules và code review.

### 11.3. Nếu muốn contract chỉ đọc hẹp hơn

Một màn hình chỉ cần `count` và `loading` có thể nhận một `EquipmentPickerSummaryVm` riêng. Không bắt mọi component subscribe một VM lớn nếu chỉ cần một trường. Tuy nhiên tránh tạo quá nhiều facade getters chỉ phản chiếu toàn bộ internal state.

## 12. DI provider: quyết định ai sở hữu state và cleanup

### 12.1. Một factory provider function cho component

File `equipment-picker.providers.ts`:

```ts
import type { Provider } from '@angular/core';

import { EquipmentPickerFacade } from
  './equipment-picker.facade';
import { EquipmentPickerStateStore } from
  './internal/equipment-picker.state-store';

export function provideEquipmentPicker(): Provider[] {
  return [
    EquipmentPickerStateStore,
    EquipmentPickerFacade,
  ];
}
```

Component khai báo `providers: [...provideEquipmentPicker()]`. Mỗi instance component có một injector riêng và vì thế **một instance store + facade riêng**.

### 12.2. So sánh các phạm vi

| Nơi provide | Hệ quả với ComponentStore | Khi nên chọn |
| --- | --- | --- |
| Component picker | Mỗi widget có state/subscriptions riêng | Hai picker có filter/scope độc lập |
| Route | Những component trong route có thể dùng chung store | Wizard nhiều bước cùng một flow |
| Root/application | State dùng chung lâu dài hơn mọi view | Chỉ khi có owner/session policy rõ |
| Mỗi child component | Mỗi child có bản riêng, dễ không đồng bộ | Chỉ khi child cố ý cần state độc lập |

**Quan trọng:** ComponentStore có thể được khai báo `@Injectable()` mà **không** `providedIn:'root'`. Tức là nơi cung cấp cụ thể được quyết định bởi providers ở boundary phù hợp.

### 12.3. Hai picker không nên tự chia sẻ một state

Một trang có hai bộ chọn: “thiết bị chính” và “thiết bị dự phòng”. Nếu mỗi picker tự cung cấp `provideEquipmentPicker()`, thay filter ở picker A không làm đổi picker B. Nếu vô tình provide một singleton ở root, hai picker có thể ghi đè workspace, items, selected ID và hủy HTTP của nhau.

Bảo vệ scope bằng **integration test có hai component instances**, không chỉ bằng nhận xét “facade được inject ở đâu”.

### 12.4. Facade không phải ranh giới bảo mật

JavaScript browser vẫn có thể bị người dùng quan sát, debugger có thể gọi những API không được export. Không export ComponentStore chỉ giảm **coupling kiến trúc**, không chặn người dùng truy cập dữ liệu đã được gửi đến browser. Backend phải authorize theo session/workspace trên từng request.

## 13. Component dùng facade, không import ComponentStore

Ví dụ component standalone (file `equipment-picker.component.ts`):

```ts
import {
  Component,
  Input,
  inject,
} from '@angular/core';

import { EquipmentPickerFacade } from
  './equipment-picker.facade';
import { provideEquipmentPicker } from
  './equipment-picker.providers';
import type { AvailabilityFilter } from
  './equipment-picker.contract';

@Component({
  selector: 'app-equipment-picker',
  standalone: true,
  providers: [...provideEquipmentPicker()],
  template: `
    <section aria-label="Bộ chọn thiết bị">
      <h2>Chọn thiết bị thuê</h2>

      @if (picker.vm(); as vm) {
        <label for="equipment-search">Tìm thiết bị</label>
        <input
          id="equipment-search"
          type="search"
          [value]="vm.filter.search"
          (input)="onSearchInput($event)"
        />

        <label for="availability">Trạng thái</label>
        <select
          id="availability"
          [value]="vm.filter.availability"
          (change)="onAvailabilityChange($event)"
        >
          <option value="all">Tất cả</option>
          <option value="available">Còn hàng</option>
          <option value="rented">Đang thuê</option>
        </select>

        <button type="button" (click)="picker.refresh()">
          Làm mới
        </button>

        @if (vm.phase === 'loading') {
          <p>Đang tải thiết bị...</p>
        }

        @if (vm.phase === 'error') {
          <p role="alert">{{ vm.errorMessage }}</p>
          @if (vm.canRetry) {
            <button type="button" (click)="picker.retry()">
              Thử lại
            </button>
          }
        }

        @if (vm.hasStaleData) {
          <p>Đang hiển thị dữ liệu từ lần tải trước.</p>
        }

        <ul>
          @for (item of vm.items; track item.id) {
            <li>
              <button
                type="button"
                [attr.aria-pressed]="vm.selectedId === item.id"
                (click)="picker.selectEquipment(item.id)"
              >
                {{ item.name }} –
                {{ item.pricePerDayVnd }} VND/ngày
              </button>
            </li>
          } @empty {
            @if (vm.phase === 'ready') {
              <li>Không có thiết bị phù hợp.</li>
            }
          }
        </ul>

        @if (vm.selectedEquipment; as chosen) {
          <p>Đang chọn: {{ chosen.name }}</p>
        }
      }
    </section>
  `,
})
export class EquipmentPickerComponent {
  readonly picker = inject(EquipmentPickerFacade);

  @Input({ required: true })
  set workspaceId(value: string | null) {
    this.picker.openWorkspace(value);
  }

  onSearchInput(event: Event): void {
    const text = (event.target as HTMLInputElement).value;
    this.picker.searchChanged(text);
  }

  onAvailabilityChange(event: Event): void {
    const raw = (event.target as HTMLSelectElement).value;
    const value: AvailabilityFilter =
      raw === 'available' || raw === 'rented'
        ? raw
        : 'all';

    this.picker.availabilityChanged(value);
  }
}
```

**Lưu ý template:** Các label/input IDs cố định phù hợp nếu mỗi instance được render riêng và không tạo ID trùng trong một document. Với **hai picker cùng trang**, cần tạo ID duy nhất theo instance (ví dụ dùng `id` được truyền qua input, hoặc cơ chế tạo ID có owner) để liên kết `label[for]` và input đúng, tránh lỗi accessibility.

### 13.1. Component không biết những gì?

Component chỉ xử lý DOM event và diễn đạt ý định. Nó không cần biết:

- State shape `EquipmentPickerState`.
- Khi nào `activeRequestId` tăng.
- `queryKey` được tạo thế nào.
- Debounce là 250 ms hay thay đổi sau này.
- `switchMap`, `timer`, `catchError` hay `takeUntil`.
- GET URL, query params, cancellation HTTP.
- Logic giữ stale rows khi refresh.
- Selection được xóa khi result không còn entity.
- Lỗi HTTP thành `phase='error'` bằng code nào.

Nếu refactor ComponentStore sang SignalStore, giữ facade contract và provider wiring tương thích thì consumer có thể **không phải sửa**.

### 13.2. Có nên gọi `openWorkspace` trong setter input?

Có, nếu input đó biểu diễn scope do parent sở hữu và mỗi thay đổi cần một load mới. Tuy nhiên, Angular có thể truyền cùng giá trị lại khi parent thay nguồn input/host bindings; có thể thêm guard so sánh workspace trước khi dispatch nếu product cần tránh reload không cần thiết.

Trong một app có user session, **thay đổi quyền hoặc login/logout** cũng phải invalidate dữ liệu dù workspace string không đổi. Đừng dùng duy nhất `workspaceId === previousWorkspaceId` để bỏ tất cả lần reset phiên.

## 14. Public entrypoint và dependency boundary

File `index.ts` của feature có thể chỉ export:

```ts
export { EquipmentPickerComponent } from
  './equipment-picker.component';

export { EquipmentPickerFacade } from
  './equipment-picker.facade';

export { provideEquipmentPicker } from
  './equipment-picker.providers';

export type {
  Availability,
  AvailabilityFilter,
  Equipment,
  EquipmentFilter,
  EquipmentPickerVm,
} from './equipment-picker.contract';
```

Không export:

```ts
// Không biến API nội bộ thành public surface mặc định.
export * from './internal/equipment-picker.state-store';
export * from './internal/equipment-picker.state';
export * from './internal/equipment-picker.api';
```

### 14.1. Chặn deep imports

Một barrel `index.ts` không đủ ngăn consumer viết `../../../equipment-picker/internal/...`. Dùng ESLint restricted imports, package exports hoặc module boundary rules của mono-repo để cấm import internals **từ bên ngoài feature**.

Code **bên trong feature** được import internal paths trực tiếp; không cần tự import ngược public barrel nếu điều đó tạo dependency vòng.

### 14.2. Thay đổi hành vi cũng là thay đổi API

| Thay đổi | Có thể ảnh hưởng consumer? |
| --- | --- |
| Đổi `items` từ array sang entity dictionary nội bộ nhưng VM giữ nguyên | Thường không |
| Đổi `ComponentStore` sang SignalStore nhưng facade giữ hợp đồng | Thường không |
| Đổi tên `searchChanged` thành `submitSearch` | Có, lỗi compile |
| Đổi search từ latest-only sang xử lý mọi request | Có, behavioral breaking |
| Đổi `refresh` từ force GET sang cache-hit-only | Có thể, behavioral breaking |
| Thay VM `phase`/`hasStaleData` semantics | Có |
| Chuyển provider từ component scope sang root | Có, làm thay đổi isolation/lifecycle |
| Thêm command mới cho use case được yêu cầu | Mở rộng API có chủ đích |

Đóng gói tốt nghĩa là **implementation có thể thay đổi** nhưng hành vi public cần được kiểm thử và công bố khi thay đổi.

## 15. Kiểm thử logic thuần: không cần dựng Angular

Trước khi kiểm tra `ComponentStore`, tách những phép quyết định thuần thành unit test. Chúng cho phản hồi nhanh, dễ xác định lỗi và không phụ thuộc scheduler.

### 15.1. Kiểm tra query key

```ts
describe('Equipment picker key', () => {
  it('chuẩn hóa khoảng trắng và chữ hoa ở search', () => {
    const a: EquipmentQuery = {
      workspaceId: 'W1',
      filter: {
        search: '  MÁY ',
        availability: 'all',
      },
    };

    const b: EquipmentQuery = {
      workspaceId: 'W1',
      filter: {
        search: 'máy',
        availability: 'all',
      },
    };

    expect(queryKey(a)).toBe(queryKey(b));
  });

  it('khác workspace hoặc trạng thái là khác key', () => {
    const a: EquipmentQuery = {
      workspaceId: 'W1',
      filter: DEFAULT_FILTER,
    };

    const b: EquipmentQuery = {
      workspaceId: 'W2',
      filter: DEFAULT_FILTER,
    };

    const c: EquipmentQuery = {
      workspaceId: 'W1',
      filter: {
        ...DEFAULT_FILTER,
        availability: 'available',
      },
    };

    expect(queryKey(a)).not.toBe(queryKey(b));
    expect(queryKey(a)).not.toBe(queryKey(c));
  });
});
```

Nếu dùng key chỉ có `search` và bỏ `workspaceId`, một lần refresh ở workspace mới có thể nhầm snapshot workspace trước là dữ liệu của cùng query. Với multi-tenant, key logic còn cần gắn đúng **session/user scope** hoặc reset state khi đổi owner; không xem string key là security token.

### 15.2. Kiểm tra VM khi có và không có stale data

```ts
const keyW1 = queryKey({
  workspaceId: 'W1',
  filter: DEFAULT_FILTER,
});

const readyW1: EquipmentPickerState = {
  ...INITIAL_PICKER_STATE,
  workspaceId: 'W1',
  items: W1_ITEMS,
  dataKey: keyW1,
  phase: 'ready',
  selectedId: 'CAM-A',
};

it('ready mapping đưa selected ID thành entity', () => {
  const vm = toPickerVm(readyW1);

  expect(vm.items.map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);
  expect(vm.selectedEquipment).toBe(CAMERA_A);
  expect(vm.hasStaleData).toBeFalse();
  expect(vm.canRetry).toBeFalse();
});

it('refresh cùng key giữ rows có nhãn stale', () => {
  const state: EquipmentPickerState = {
    ...readyW1,
    phase: 'loading',
    activeRequestId: 9,
  };

  const vm = toPickerVm(state);

  expect(vm.items.length).toBe(2);
  expect(vm.hasStaleData).toBeTrue();
  expect(vm.selectedEquipment?.id).toBe('CAM-A');
});

it('error sau refresh vẫn phân biệt lỗi và stale', () => {
  const vm = toPickerVm({
    ...readyW1,
    phase: 'error',
    errorMessage: 'Không tải được thiết bị.',
  });

  expect(vm.phase).toBe('error');
  expect(vm.hasStaleData).toBeTrue();
  expect(vm.canRetry).toBeTrue();
});

it('success rỗng khác một lỗi GET', () => {
  const vm = toPickerVm({
    ...readyW1,
    items: [],
    selectedId: null,
    phase: 'ready',
  });

  expect(vm.items).toEqual([]);
  expect(vm.phase).toBe('ready');
  expect(vm.canRetry).toBeFalse();
});
```

### 15.3. Kiểm tra guard request ID

```ts
const jobA: QueryJob = {
  requestId: 7,
  key: keyW1,
  query: {
    workspaceId: 'W1',
    filter: DEFAULT_FILTER,
  },
  delayMs: 0,
};

it('chỉ request hiện hành có thể ghi state', () => {
  const loading: EquipmentPickerState = {
    ...readyW1,
    activeRequestId: 7,
    phase: 'loading',
  };

  expect(isCurrentJob(loading, jobA)).toBeTrue();

  expect(isCurrentJob({
    ...loading,
    activeRequestId: 8,
  }, jobA)).toBeFalse();

  expect(isCurrentJob({
    ...loading,
    workspaceId: 'W2',
  }, jobA)).toBeFalse();

  expect(isCurrentJob({
    ...loading,
    filter: {
      ...DEFAULT_FILTER,
      availability: 'available',
    },
  }, jobA)).toBeFalse();
});
```

Đây là test **hợp đồng nhận outcome**, không cần HTTP. Khi request đã bị unsubscribe, việc thử `flush` response cũ trên `HttpTestingController` có thể thất bại; test guard thuần giúp kiểm tra trường hợp outcome sai mà không làm sai mô hình transport.

### 15.4. Projector không mutate input

```ts
it('toPickerVm không sửa items hoặc selected object', () => {
  const frozen = Object.freeze([
    Object.freeze({ ...CAMERA_A }),
    Object.freeze({ ...LENS_B }),
  ]);

  const state: EquipmentPickerState = {
    ...readyW1,
    items: frozen,
  };

  const vm = toPickerVm(state);

  expect(vm.items).toBe(frozen);
  expect(vm.selectedEquipment?.name).toBe('Máy ảnh A');
  expect(frozen[0].availability).toBe('available');
});
```

`toPickerVm` là phép map thuần; việc cập nhật state không thuộc projector. `Readonly` ở TypeScript không đảm bảo freeze runtime, nên test với `Object.freeze` có thể phát hiện mutation tình cờ.

## 16. Test facade + ComponentStore bằng API giả

Khi muốn kiểm chứng command public đổi state đúng mà không kiểm tra URL, dùng `EquipmentApi` spy trả Observable. Mục này kiểm thử **hành vi facade**, không yêu cầu component DOM.

### 16.1. TestBed theo boundary public

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { of, Subject, Observable, throwError } from 'rxjs';

describe('EquipmentPickerFacade contract', () => {
  let picker: EquipmentPickerFacade;
  let api: jasmine.SpyObj<EquipmentApi>;

  beforeEach(() => {
    api = jasmine.createSpyObj<EquipmentApi>(
      'EquipmentApi',
      ['list'],
    );

    api.list.and.callFake(query =>
      of(query.workspaceId === 'W1'
        ? W1_ITEMS
        : [LIGHT_C]),
    );

    TestBed.configureTestingModule({
      providers: [
        ...provideEquipmentPicker(),
        { provide: EquipmentApi, useValue: api },
      ],
    });

    picker = TestBed.inject(EquipmentPickerFacade);
  });

  // Các ca test ở 16.2–16.7 nằm trong describe này.
});
```

Test thuộc **feature** được phép import private `EquipmentApi` làm double. Consumer ngoài feature chỉ cần facade; một UI test ở mục 19 sẽ dùng fake facade và không cần biết API adapter.

### 16.2. Khi chưa có workspace, search không mở GET

```ts
it('chưa có workspace thì không tải HTTP', () => {
  picker.searchChanged('máy');

  expect(picker.vm().filter.search).toBe('máy');
  expect(picker.vm().phase).toBe('idle');
  expect(api.list).not.toHaveBeenCalled();
});
```

Component có thể nhận input user trước khi route xác lập workspace. State giữ bộ lọc để hiển thị, nhưng không đoán một workspace mặc định rồi tải nhầm dữ liệu.

### 16.3. Open workspace và chọn đúng entity

```ts
it('open W1 -> ready; chọn CAM-A bằng ID', () => {
  picker.openWorkspace('W1');

  expect(api.list).toHaveBeenCalledTimes(1);
  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);

  picker.selectEquipment('CAM-A');

  expect(picker.vm().selectedId).toBe('CAM-A');
  expect(picker.vm().selectedEquipment).toEqual(CAMERA_A);
});
```

Ở đây API giả phát qua `of(...)` và hoàn tất đồng bộ. Nó không kiểm tra network timing thực, nhưng phù hợp xác nhận public command và VM state.

### 16.4. Select không tồn tại phải không tạo object giả

```ts
it('select UNKNOWN không giữ selection lỗi thời', () => {
  picker.openWorkspace('W1');
  picker.selectEquipment('CAM-A');

  picker.selectEquipment('UNKNOWN');

  expect(picker.vm().selectedId).toBeNull();
  expect(picker.vm().selectedEquipment).toBeNull();
});
```

Không lưu riêng `selectedEquipment` như một state writable. Khi selection bị xóa, VM suy ra `null` thay vì giữ lại object cũ.

### 16.5. Thay filter phát GET mới, không sửa rows tại chỗ

```ts
it('đổi availability gửi filter mới', () => {
  picker.openWorkspace('W1');
  api.list.calls.reset();

  picker.availabilityChanged('available');

  expect(api.list).toHaveBeenCalledOnceWith({
    workspaceId: 'W1',
    filter: {
      search: '',
      availability: 'available',
    },
  });

  expect(picker.vm().filter.availability)
    .toBe('available');
  expect(picker.vm().phase).toBe('ready');
});
```

Ví dụ fake API trả nguyên W1_ITEMS, chưa lọc server theo availability. Test này chỉ chứng minh **request đã truyền đúng filter**, không khẳng định response giả phản ánh truy vấn thật. Nếu cần assert danh sách chỉ có CAM-A, API spy phải thực sự trả `[CAMERA_A]` khi availability='available', hoặc dùng `HttpTestingController` để chủ động flush response tương ứng.

### 16.6. Search chờ 250 ms từ intent mới

```ts
it('search debounce 250ms trước HTTP', fakeAsync(() => {
  picker.openWorkspace('W1');
  api.list.calls.reset();

  picker.searchChanged('má');

  expect(picker.vm().filter.search).toBe('má');
  expect(picker.vm().phase).toBe('loading');
  expect(api.list).not.toHaveBeenCalled();

  tick(249);
  expect(api.list).not.toHaveBeenCalled();

  tick(1);
  expect(api.list).toHaveBeenCalledTimes(1);
  expect(api.list.calls.mostRecent().args[0].filter.search)
    .toBe('má');
}));
```

Giá trị được dispatch ở thời điểm user gõ; **debounce chỉ trì hoãn HTTP**, không trì hoãn hiển thị input của VM. Khi chạy trong test setup không hỗ trợ `fakeAsync` (ví dụ một số dự án zoneless), dùng RxJS TestScheduler hoặc cơ chế đồng bộ được cấu hình phù hợp thay cho `tick`.

### 16.7. Lỗi một GET không làm hỏng các lần load sau

```ts
it('HTTP error -> error VM, retry -> ready', () => {
  api.list.and.returnValues(
    throwError(() => new Error('temporary')),
    of(W1_ITEMS),
  );

  picker.openWorkspace('W1');

  expect(picker.vm().phase).toBe('error');
  expect(picker.vm().canRetry).toBeTrue();
  expect(picker.vm().items).toEqual([]);

  picker.retry();

  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);
});
```

Nếu `catchError` đặt sai chỗ khiến outer Effect hoàn tất vĩnh viễn, retry sẽ không mở GET mới. Test này bảo vệ khả năng hồi phục.

## 17. Test refresh giữ snapshot cùng query

Một sản phẩm đôi khi muốn cho người dùng tiếp tục xem kết quả trước trong khi làm mới. Điều này chỉ an toàn khi rows đó thuộc **cùng query key**, chứ không phải dữ liệu của workspace/filter khác.

### 17.1. Refresh cùng key đang chờ

```ts
it('refresh cùng key giữ rows và báo stale', () => {
  const refreshResponse = new Subject<readonly Equipment[]>();

  api.list.and.returnValues(
    of(W1_ITEMS),
    refreshResponse.asObservable(),
  );

  picker.openWorkspace('W1');
  picker.selectEquipment('CAM-A');

  picker.refresh();

  expect(picker.vm().phase).toBe('loading');
  expect(picker.vm().hasStaleData).toBeTrue();
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);
  expect(picker.vm().selectedId).toBe('CAM-A');

  refreshResponse.next([LENS_B]);
  refreshResponse.complete();

  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().hasStaleData).toBeFalse();
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['LENS-B']);
  expect(picker.vm().selectedId).toBeNull();
});
```

Sau success mới, CAM-A không còn trong response nên selection được xóa. Bộ lọc và workspace vẫn cùng key; `hasStaleData` về false vì đây đã là snapshot mới được xác nhận.

### 17.2. Lỗi refresh không xóa snapshot cũ

```ts
it('refresh lỗi: phase error, vẫn có stale rows', () => {
  const pending = new Subject<readonly Equipment[]>();

  api.list.and.returnValues(
    of(W1_ITEMS),
    pending.asObservable(),
  );

  picker.openWorkspace('W1');
  picker.refresh();

  pending.error(new Error('network failed'));

  expect(picker.vm().phase).toBe('error');
  expect(picker.vm().canRetry).toBeTrue();
  expect(picker.vm().hasStaleData).toBeTrue();
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);
});
```

UI cần hiển thị cả **thông báo lỗi** lẫn **nhãn dữ liệu cũ**. Nếu template chỉ dựa trên mảng items khác rỗng để coi load thành công, người dùng có thể hiểu nhầm dữ liệu hiện tại đã được xác nhận.

### 17.3. Đổi filter phải loại snapshot của key trước

```ts
it('filter khác query key không giữ rows cũ', () => {
  const pending = new Subject<readonly Equipment[]>();

  api.list.and.returnValues(
    of(W1_ITEMS),
    pending.asObservable(),
  );

  picker.openWorkspace('W1');
  picker.selectEquipment('CAM-A');

  picker.availabilityChanged('rented');

  expect(picker.vm().phase).toBe('loading');
  expect(picker.vm().items).toEqual([]);
  expect(picker.vm().selectedId).toBeNull();
  expect(picker.vm().hasStaleData).toBeFalse();

  pending.next([LENS_B]);
  pending.complete();

  expect(picker.vm().items.map(x => x.id))
    .toEqual(['LENS-B']);
});
```

Đó là khác biệt giữa **refresh cùng key** và **chuyển sang query mới**. Chính sách này được cài trong `begin`; component không cần tự xử lý.

## 18. HTTP integration test: URL, cancellation, request cũ

Để kiểm tra transport thật của Angular và lifecycle request, dùng `HttpTestingController`. Test này không cần internet hay server đang chạy; HTTP backend được thay bằng testing backend.

### 18.1. Setup HTTP testing

```ts
import { TestBed, fakeAsync, tick } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentPicker HTTP integration', () => {
  let picker: EquipmentPickerFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        ...provideEquipmentPicker(),
      ],
    });

    picker = TestBed.inject(EquipmentPickerFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function expectQuery(
    workspaceId: string,
    search: string,
    availability: AvailabilityFilter,
  ) {
    return http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/equipments' &&
      request.params.get('workspaceId') === workspaceId &&
      request.params.get('q') === search &&
      request.params.get('availability') === availability,
    );
  }

  // Các test 18.2–18.6 dùng khung này.
});
```

`provideHttpClient()` phải đứng **trước** `provideHttpClientTesting()`. Nếu dự án dùng interceptor, auth context hoặc custom scheduler, test cần cấu hình/đồng bộ tương ứng. Không coi một TestBed test trong tài liệu là thay thế unit test endpoint thực của backend.

### 18.2. GET thành công và payload tương ứng

```ts
it('openWorkspace gọi GET W1 và nhận items', () => {
  picker.openWorkspace('W1');

  expect(picker.vm().phase).toBe('loading');

  const request = expectQuery('W1', '', 'all');
  request.flush(W1_ITEMS);

  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);
});
```

Không cần `store.subscribe` trong component để GET xảy ra: command kích hoạt ComponentStore Effect.

### 18.3. Scope B hủy GET của A ngay lập tức

```ts
it('mở W2 hủy GET W1 còn pending', () => {
  picker.openWorkspace('W1');
  const requestA = expectQuery('W1', '', 'all');

  expect(requestA.cancelled).toBeFalse();

  picker.openWorkspace('W2');

  expect(requestA.cancelled).toBeTrue();
  expect(picker.vm().workspaceId).toBe('W2');
  expect(picker.vm().items).toEqual([]);

  const requestB = expectQuery('W2', '', 'all');
  requestB.flush([LIGHT_C]);

  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['LIGHT-C']);
});
```

Đây là test cancellation phía client. Một request đã bị hủy thường không thể `flush` tùy tiện bằng testing backend; kiểm tra outcome cũ nên dùng guard thuần `isCurrentJob` ở mục 15.

### 18.4. Search intent B hủy GET A trước debounce

```ts
it('gõ search cancel GET hiện tại trước khi đủ 250ms', fakeAsync(() => {
  picker.openWorkspace('W1');

  const requestA = expectQuery('W1', '', 'all');

  picker.searchChanged('máy');

  // Hủy A ngay tại thời điểm B đến.
  expect(requestA.cancelled).toBeTrue();

  tick(249);
  http.expectNone(req =>
    req.url === '/api/equipments',
  );

  tick(1);
  const requestB = expectQuery('W1', 'máy', 'all');
  requestB.flush([CAMERA_A]);

  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().items.map(x => x.id))
    .toEqual(['CAM-A']);
}));
```

Nếu đặt `debounceTime` trước `switchMap`, test `requestA.cancelled` có thể thất bại vì A vẫn pending trong 250 ms chờ B. Đây là một test bắt lỗi **thứ tự operator** chứ không chỉ xác minh có debounce.

### 18.5. Reset scope hủy HTTP và xóa selection

```ts
it('openWorkspace(null) hủy GET và trở về idle', () => {
  picker.openWorkspace('W1');

  const request = expectQuery('W1', '', 'all');
  picker.openWorkspace(null);

  expect(request.cancelled).toBeTrue();
  expect(picker.vm().workspaceId).toBeNull();
  expect(picker.vm().phase).toBe('idle');
  expect(picker.vm().items).toEqual([]);
  expect(picker.vm().selectedId).toBeNull();

  http.expectNone(req =>
    req.url === '/api/equipments',
  );
});
```

Nếu store được provide ở root và user logout, cần **owner cấp session** gọi reset ngay; việc một route không còn hiển thị không tự chứng minh data trong root store đã bị xóa.

### 18.6. GET lỗi không tạo kết quả rỗng thành công

```ts
it('HTTP 503 -> error, retry -> ready', () => {
  picker.openWorkspace('W1');

  expectQuery('W1', '', 'all').flush(
    { message: 'Service unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(picker.vm().phase).toBe('error');
  expect(picker.vm().items).toEqual([]);
  expect(picker.vm().canRetry).toBeTrue();

  picker.retry();

  expectQuery('W1', '', 'all').flush(W1_ITEMS);

  expect(picker.vm().phase).toBe('ready');
  expect(picker.vm().canRetry).toBeFalse();
});
```

Người dùng nhận lỗi qua `vm.errorMessage`, không nhận raw server message chứa stack trace/token. Chính sách message chi tiết có thể mở rộng theo mã lỗi, nhưng đừng đưa dữ liệu nhạy cảm vào template/log.

## 19. Component test bằng fake facade, không dựng ComponentStore thật

Một component chỉ đọc `EquipmentPickerFacade.vm` và gọi command methods không cần biết cách store tải HTTP. Vì vậy **test UI** có thể thay facade bằng một object có cùng public contract.

### 19.1. Chuẩn bị fake VM và commands

```ts
import { signal } from '@angular/core';

const fakeVm: EquipmentPickerVm = {
  workspaceId: 'W1',
  filter: DEFAULT_FILTER,
  items: W1_ITEMS,
  selectedId: null,
  selectedEquipment: null,
  phase: 'ready',
  errorMessage: null,
  canRetry: false,
  hasStaleData: false,
};

const fakePicker = {
  vm: signal<EquipmentPickerVm>(fakeVm),

  openWorkspace: jasmine.createSpy('openWorkspace'),
  searchChanged: jasmine.createSpy('searchChanged'),
  availabilityChanged: jasmine.createSpy('availabilityChanged'),
  selectEquipment: jasmine.createSpy('selectEquipment'),
  refresh: jasmine.createSpy('refresh'),
  retry: jasmine.createSpy('retry'),
};
```

`vm` là Signal có thể đổi trong test, nhưng **component chỉ được đọc** nó. Test có thể gọi `fakePicker.vm.set(...)` để mô phỏng một state mới, không có nghĩa API facade production cung cấp setter.

### 19.2. Override provider ở cấp component

Vì `EquipmentPickerComponent` tự khai báo providers, một provider cùng token ở root `TestBed.configureTestingModule` có thể bị provider của component che. Cần override đúng scope:

```ts
import { TestBed } from '@angular/core/testing';

it('input event chỉ gọi public searchChanged', () => {
  TestBed.configureTestingModule({
    imports: [EquipmentPickerComponent],
  });

  TestBed.overrideComponent(EquipmentPickerComponent, {
    set: {
      providers: [{
        provide: EquipmentPickerFacade,
        useValue: fakePicker,
      }],
    },
  });

  const fixture = TestBed.createComponent(
    EquipmentPickerComponent,
  );

  fixture.componentRef.setInput('workspaceId', 'W1');
  fixture.detectChanges();

  const input = fixture.nativeElement.querySelector(
    '#equipment-search',
  ) as HTMLInputElement;

  input.value = 'máy';
  input.dispatchEvent(new Event('input'));

  expect(fakePicker.openWorkspace)
    .toHaveBeenCalledWith('W1');
  expect(fakePicker.searchChanged)
    .toHaveBeenCalledOnceWith('máy');

  fixture.destroy();
});
```

Mục đích test là chứng minh **DOM event → public command**; nó không kiểm chứng debounce hoặc HTTP, vốn đã có test ở mục 16–18.

### 19.3. Test chọn một entity mà không biết state internals

```ts
it('bấm CAM-A gọi selectEquipment với đúng ID', () => {
  TestBed.configureTestingModule({
    imports: [EquipmentPickerComponent],
  });

  TestBed.overrideComponent(EquipmentPickerComponent, {
    set: {
      providers: [{
        provide: EquipmentPickerFacade,
        useValue: fakePicker,
      }],
    },
  });

  const fixture = TestBed.createComponent(
    EquipmentPickerComponent,
  );

  fixture.componentRef.setInput('workspaceId', 'W1');
  fixture.detectChanges();

  const button = fixture.nativeElement.querySelector(
    'li button',
  ) as HTMLButtonElement;

  button.click();

  expect(fakePicker.selectEquipment)
    .toHaveBeenCalledOnceWith('CAM-A');

  fixture.destroy();
});
```

Không import `EquipmentPickerState`, `queryKey` hay API adapter để test một cú click. Đây là thước đo thực tế cho **mức giảm coupling** từ facade.

### 19.4. Test rendering các trạng thái bằng VM giả

```ts
// Trong một UI test đã override facade như trên:
fakePicker.vm.set({
  ...fakeVm,
  phase: 'error',
  errorMessage: 'Không tải được thiết bị.',
  canRetry: true,
});

fixture.detectChanges();

expect(fixture.nativeElement.textContent)
  .toContain('Không tải được thiết bị.');

const retryButton = Array.from(
  fixture.nativeElement.querySelectorAll('button'),
).find(button =>
  (button as HTMLButtonElement)
    .textContent?.includes('Thử lại'),
) as HTMLButtonElement | undefined;

expect(retryButton).toBeDefined();
retryButton?.click();

expect(fakePicker.retry).toHaveBeenCalled();
```

Đoạn này nằm trong cùng scope của một test có biến `fixture`; không phải file hoàn chỉnh độc lập. Khi mock VM chuyển sang error, template đọc Signal và render thông báo. Test không cần tạo HTTP 503 để chứng minh cách **component trình bày** trạng thái lỗi.

## 20. Hai picker cùng trang: test quyền sở hữu theo injector

Giả sử trang đặt thuê có hai picker: thiết bị chính và thiết bị dự phòng. Cả hai dùng cùng class public facade nhưng phải có state độc lập.

### 20.1. Test hai instances

```ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

it('hai EquipmentPickerComponent có facade riêng', () => {
  const apiStub: Pick<EquipmentApi, 'list'> = {
    list: query => of(
      query.workspaceId === 'W1'
        ? W1_ITEMS
        : [LIGHT_C],
    ),
  };

  TestBed.configureTestingModule({
    imports: [EquipmentPickerComponent],
    providers: [
      { provide: EquipmentApi, useValue: apiStub },
    ],
  });

  const a = TestBed.createComponent(EquipmentPickerComponent);
  const b = TestBed.createComponent(EquipmentPickerComponent);

  a.componentRef.setInput('workspaceId', 'W1');
  b.componentRef.setInput('workspaceId', 'W2');
  a.detectChanges();
  b.detectChanges();

  const facadeA = a.debugElement.injector.get(
    EquipmentPickerFacade,
  );

  const facadeB = b.debugElement.injector.get(
    EquipmentPickerFacade,
  );

  expect(facadeA).not.toBe(facadeB);
  expect(facadeA.vm().workspaceId).toBe('W1');
  expect(facadeB.vm().workspaceId).toBe('W2');

  facadeA.availabilityChanged('rented');

  expect(facadeA.vm().filter.availability).toBe('rented');
  expect(facadeB.vm().filter.availability).toBe('all');

  a.destroy();
  b.destroy();
});
```

Hai component chia sẻ `EquipmentApi` stub nhưng **không chia sẻ ComponentStore**. Nếu đưa store ra root sai phạm vi, test sẽ phát hiện việc thay filter của A ảnh hưởng B.

### 20.2. Test teardown khi component owner bị destroy

Có thể dùng một Observable có cleanup để kiểm tra ComponentStore Effect unsubscribes khi owner bị destroy:

```ts
import { Observable } from 'rxjs';

it('destroy owner hủy pending HTTP subscription', () => {
  const cancelled = jasmine.createSpy('cancelled');

  const apiStub: Pick<EquipmentApi, 'list'> = {
    list: () =>
      new Observable<readonly Equipment[]>(() => {
        // Không emit, để request pending.
        return () => cancelled();
      }),
  };

  TestBed.configureTestingModule({
    imports: [EquipmentPickerComponent],
    providers: [
      { provide: EquipmentApi, useValue: apiStub },
    ],
  });

  const fixture = TestBed.createComponent(
    EquipmentPickerComponent,
  );

  fixture.componentRef.setInput('workspaceId', 'W1');
  fixture.detectChanges();

  expect(cancelled).not.toHaveBeenCalled();

  fixture.destroy();

  expect(cancelled).toHaveBeenCalledTimes(1);
});
```

Đây là test cho **component-scoped store**. Nếu store được provide ở root, destroy component không tự destroy root service; khi đó phải có session/route owner chủ động reset request hoặc sử dụng DI scope khác.

### 20.3. Vấn đề label ID khi có hai picker

Mẫu template ở mục 13 dùng `id="equipment-search"`. Khi hai picker cùng xuất hiện trong một document, HTML IDs sẽ bị trùng. Ứng dụng thật cần ID riêng theo instance, ví dụ parent truyền `inputIdPrefix` hoặc tạo một stable ID trong component. Test accessibility nên assert mỗi `label[for]` trỏ đến đúng input của picker tương ứng.

Sửa vấn đề này không thay đổi **logic facade**, nhưng là lý do nên phân biệt **component boundary** (DOM/accessibility) với **store boundary** (state/HTTP).

## 21. Một API tốt cần nói rõ cả read model và command semantics

### 21.1. Read-only VM không có nghĩa mọi dữ liệu luôn bất biến runtime

`EquipmentPickerVm` dùng `Readonly` và mảng `readonly Equipment[]`. Điều đó ngăn một số thao tác ghi ở TypeScript, nhưng không deep-freeze object trong runtime. Component không được dùng type cast rồi `push` vào `vm().items` hoặc mutate `item.availability`.

Mọi mutation có chủ đích phải đi qua command và updater của state owner. Khi domain có thao tác cập nhật item, facade nên thêm method như `markUnavailableRequested(id)`; không expose một `setItem(item)` tùy ý nếu backend cần xác nhận.

### 21.2. Command không phải event đã xảy ra

Phân biệt hai câu:

- `reserveRequested(id)`: người dùng muốn đặt thiết bị.
- `reservationSucceeded(id, rentalId)`: backend đã xác nhận tạo đơn.

Nếu một lệnh ghi nghiệp vụ được thêm vào ComponentStore, không nên cho UI gọi trực tiếp `reservationSucceeded(...)`. UI phát **intent**, Effect/API xác minh kết quả rồi state owner mới cập nhật.

### 21.3. Facade không nên là “cổng chuyển tiếp mọi thứ”

Một class facade với 50 getters sao chép từng field nội bộ và một method tương ứng từng updater không tạo abstraction có giá trị. Hãy tổ chức theo **use cases**:

```text
Picker facade:
  vm()
  openWorkspace(...)
  searchChanged(...)
  availabilityChanged(...)
  selectEquipment(...)
  refresh()
  retry()
```

Nếu feature lớn hơn, có thể tách `EquipmentListFacade` và `EquipmentReservationFacade` theo owner/concurrency khác nhau. Nhưng không tách chỉ vì thêm hai method; một boundary gọn cần phản ánh nhu cầu consumer thực.

### 21.4. Thay `vm` bằng `vm$` khi consumer dùng RxJS

`ComponentStore` hỗ trợ selectors Observable, nên có thể dùng biến thể:

```ts
// Trong ComponentStore nội bộ:
readonly vm$ = this.select(
  state => toPickerVm(state),
);
```

Facade có thể export `vm$` như `Observable<EquipmentPickerVm>` chỉ đọc; component dùng `AsyncPipe` và không phải `subscribe()` thủ công. Tránh duy trì **hai nguồn state** riêng cho Signal và Observable. Nếu hỗ trợ cả hai, chúng phải derived từ **cùng ComponentStore state**.

**Không nhầm với HTTP sharing:** Hai component đọc `vm$` không tự tạo GET vì `ComponentStore.select` chỉ đọc state. GET đến từ command → Effect. Nếu một getter tự gọi `api.list(...)`, đó là kiến trúc khác và cần test sharing riêng.

### 21.5. Tránh deep imports thay vì chỉ tạo barrel

Nếu consumer khác import `EquipmentPickerStateStore` từ internal path, họ có thể bắt đầu phụ thuộc vào `get()`, `patchState`, `effect` và layout state. Public barrel phải đi kèm lint/module boundary rules và review; không dùng TypeScript visibility như một lớp security.

## 22. So sánh ComponentStore, Signals thuần, SignalStore và NgRx Store

Không phải mọi local state đều cần ComponentStore.

| Công cụ | Phù hợp khi | Trade-off |
| --- | --- | --- |
| Angular `signal` + `computed` | Local state nhỏ, ít async orchestration | Tự quản lý nhiều commands/teardown nếu phức tạp |
| NgRx `ComponentStore` | Một UI/feature owner, nhiều state transitions, Effects/RxJS | Class API và scope cần được đóng gói rõ |
| NgRx `SignalStore` | Muốn cấu trúc Signals với features/methods và extensions | Cần hiểu conventions/cách kết hợp features |
| NgRx global `Store` | State đa feature dùng chung, action/reducer/effect audit, tích hợp rộng | Boilerplate/global coupling nếu dùng cho một modal nhỏ |

Sự khác biệt chính không phải “công cụ nào mới nhất”. Cần hỏi: ai sở hữu state, bao nhiêu consumer, có cần action log/global orchestration không, trạng thái nào sống qua route, và chính sách concurrency thế nào?

### 22.1. Khi nào chỉ dùng signal là đủ?

Một bảng chọn 5 giá trị cố định có filter đồng bộ:

```ts
readonly search = signal('');
readonly selected = signal<string | null>(null);

readonly visible = computed(() =>
  OPTIONS.filter(option =>
    option.label.toLowerCase().includes(
      this.search().toLowerCase(),
    ),
  ),
);
```

Không cần xây ComponentStore + facade + Effect nếu không có lý do thực tế. Tuy nhiên khi có nhiều request, lỗi, selected ID, stale data và scope change, một owner có method/Effect rõ sẽ dễ test hơn.

### 22.2. Khi nào tránh ComponentStore root singleton?

Nếu hai modal phải có filter độc lập, root ComponentStore singleton làm dữ liệu trộn nhau. Nếu workspace/user thay đổi nhưng root store không reset, có nguy cơ dữ liệu stale hoặc rò UI. Component/route providers hợp lý hơn khi state gắn với một UI instance.

Khi thực sự cần state dùng chung toàn ứng dụng, có thể xem xét global NgRx Store hoặc một root-scoped service với **session invalidation** được thiết kế rõ, chứ không chỉ thêm `providedIn:'root'` cho tiện.

### 22.3. Khi nào facade riêng là quá mức?

Nếu `ComponentStore` chỉ dùng trong một component ở cùng một file và không có consumer khác, có thể public methods có tên intent trực tiếp trên store và cấm component dùng base state methods bằng quy ước/test. Facade riêng trở nên hữu ích khi cần enforce public API qua module boundary, dùng nhiều consumer, muốn dễ fake hoặc muốn thay implementation không chạm UI.

**Bài này chọn facade riêng có chủ đích** để minh họa ranh giới mạnh, không khẳng định đó là cấu trúc tối ưu cho mọi thành phần Angular.

## 23. Những lỗi thiết kế API và lifecycle thường gặp

### 23.1. Để component tự gọi HTTP rồi truyền kết quả vào store

```ts
// Anti-pattern: mỗi component tự quyết định lifecycle.
async refreshBad(): Promise<void> {
  const rows = await firstValueFrom(
    this.api.list(/* filter từ component */),
  );

  this.store.patchState({ items: rows });
}
```

Mẫu này vừa làm lộ state shape vừa khiến cancellation/error policy phân tán. Nếu user đổi workspace trong khi request còn chờ, kết quả có thể được patch vào state của workspace mới. Thay bằng `picker.refresh()` rồi để owner có `switchMap` và `requestId` guard.

### 23.2. Expose `Subject.next` hoặc generic updater

```ts
// Anti-pattern: consumer có quyền tạo transitions tùy ý.
readonly itemsSubject = new BehaviorSubject<Equipment[]>([]);

update(patch: Partial<EquipmentPickerState>) {
  this.internal.patchState(patch);
}
```

Khi phải đồng bộ `itemsSubject` với `ComponentStore.state$`, hai nguồn state có thể lệch nhau. Nếu consumer được tự `patch({phase:'ready'})`, test của store không thể bảo đảm invariant. Chỉ public Signal/Observable read-only và commands có ý nghĩa nghiệp vụ.

### 23.3. Dùng `effect` để đồng bộ hai bản state giống nhau

```ts
// Anti-pattern: sao chép cùng danh sách ở hai nơi.
this.store.items$.subscribe(items => {
  this.localItems.set(items);
});
```

Nếu component chỉ cần danh sách để render, hãy đọc trực tiếp `vm()` hoặc `vm$`. Nếu thật sự cần component-local state cho một form đang chỉnh sửa chưa lưu, đó là **một loại state khác** với owner và reconciliation policy riêng, không phải một bản copy tự động của Store.

### 23.4. Không có error state phân biệt dữ liệu rỗng

```ts
// Anti-pattern: biến mọi lỗi thành empty success.
catchError(() => of([]))
```

Nếu request lỗi mà UI hiển thị “Không có thiết bị”, người dùng không biết cần thử lại. Thay vào đó Effect cập nhật `phase='error'` và `errorMessage`; khi server trả `[]` hợp lệ, cập nhật `phase='ready'`.

### 23.5. Chỉ dùng `switchMap` mà bỏ state guard

`switchMap` hủy subscription trước, nhưng một outcome có thể tới từ nguồn khác: WebSocket, timer, callback/Promise không tôn trọng cancellation, hoặc test chủ động tiêm một action cũ. Guard theo `requestId` và query key là lớp bảo vệ **độ đúng của state** độc lập với hủy HTTP.

Không suy rằng `switchMap` luôn bảo đảm server ngừng xử lý; nó chỉ kiểm soát subscription ở client.

### 23.6. Dùng debounce trước khi cancel request

Nếu B tới khi GET A đang pending nhưng debounce nằm trước `switchMap`, A có thể hoàn tất trong 250 ms chờ B. Điều đó có thể sai với hợp đồng latest-intent-wins. Đặt timer trong inner của switchMap như mục 9.6 và test bằng `TestRequest.cancelled`.

### 23.7. Cung cấp ComponentStore sai scope

```ts
// Dễ sai nếu hai picker cần state độc lập:
@Injectable({ providedIn: 'root' })
class SharedPickerStore extends ComponentStore<EquipmentPickerState> {
  // ...
}
```

Nếu component A đổi workspace W1 → W2, component B dùng chung store cũng bị đổi. Nên chọn component providers hoặc route providers theo ownership. Đừng tự suy từ tên `ComponentStore` rằng mỗi component đương nhiên có một instance riêng.

### 23.8. Đổi scope nhưng giữ dữ liệu query khác

Nếu `refresh` giữ stale rows của W1 khi UI đã ở W2, đó là lỗi lớn. Mọi chính sách giữ cache cần so **query key có scope**, không chỉ so search text hay availability. Khi ứng dụng có nhiều session, còn cần reset/invalidate theo session owner.

### 23.9. Dùng UI để quyết định authorization

Facade không phải security boundary. Bất kỳ thiết bị nào server gửi đến client có thể bị người dùng quan sát, dù template không render nó. Mọi API cần kiểm tra quyền ở backend, đặc biệt khi query có workspace/tenant.

### 23.10. Coi unsubscribe một POST là rollback

Nếu sau này `EquipmentPickerFacade` có `confirmRental(id)`, lệnh này cần một workflow ghi tách biệt. Đừng dùng cùng `switchMap` latest-only của GET khi server có thể đã tạo đơn thuê. Thiết kế idempotency, trạng thái `unknown` khi mất response và cơ chế tra lại kết quả theo intent.

## 24. Cách rà soát ranh giới trong code review

Có thể dùng ma trận câu hỏi thay vì chỉ xem file nào có chữ “Facade”.

| Câu hỏi | Dấu hiệu đạt | Dấu hiệu cần sửa |
| --- | --- | --- |
| Component làm gì khi search? | Gọi `searchChanged(text)` | Tự tạo timer và HTTP subscription |
| Ai quyết định debounce? | ComponentStore Effect | Component hoặc mỗi consumer tự quyết |
| Ai biết request ID/query key? | Internal store | Template, consumer khác |
| Ai chuyển `phase`? | Internal state transition | UI gọi `patchState` |
| Component nhận data bằng gì? | `Signal<VM>` / `Observable<VM>` read-only | `BehaviorSubject.next`/writable Signal |
| Ai giữ selected object? | Derived từ selected ID/items | Nhiều writable copies |
| Refresh lỗi xảy ra sao? | Error + stale marker cùng key | Mảng rỗng như success |
| Hai picker có độc lập không? | Providers theo component owner | Root singleton ngoài ý định |
| Test UI cần những gì? | Fake facade, không cần HTTP | Phải dựng toàn bộ implementation |
| Test HTTP xác minh thế nào? | `HttpTestingController` ở feature | Dựa vào đếm render DOM |
| Khi đổi implementation? | Public contract giữ nguyên | Mọi component đổi import/actions |
| Khi logout? | Owner reset/cancel đúng scope | Chỉ ẩn route, root state vẫn giữ |

### 24.1. Đặt tên commands theo ý nghĩa

Những tên nên tránh nếu component chưa biết implementation:

```text
setItems()
patchLoading()
dispatchFetch()
commitSearchResult()
createSubscription()
pushError()
```

Những tên có ích cho consumer:

```text
openWorkspace(scope)
searchChanged(text)
availabilityChanged(value)
selectEquipment(id)
refresh()
retry()
```

Lệnh phía UI phải diễn đạt “người dùng muốn làm gì”, không diễn đạt “tôi muốn store sửa field nào”.

### 24.2. Bảo vệ API bằng test hơn là chỉ quy ước

Một test consumer dùng fake facade cho thấy component không **cần** Store internals. Module boundary rule ngăn component khác **deep import** Store. Contract test cho thấy hành vi facade không bị phá khi đổi implementation. Kết hợp ba cách:

1. Public entrypoint tối thiểu.
2. Lint/build rules chặn import private paths ngoài feature.
3. Test behavior public và reducer/Effect internals riêng.

Không coi một barrel file đơn lẻ là đủ bảo vệ dependency graph.

## 25. Bài thực hành: refactor bộ chọn thiết bị không sửa component

Dữ kiện dùng trong bài:

- Workspace **W1** có **CAM-A** (Máy ảnh A, `available`, 350.000 VND/ngày) và **LENS-B** (Ống kính B, `rented`, 180.000 VND/ngày).
- Workspace **W2** có **LIGHT-C** (Đèn C, `available`, 90.000 VND/ngày).
- Bộ lọc mặc định là `{search:'', availability:'all'}`.
- Search debounce **250 ms**, GET list mới thay GET cũ ngay khi có intent mới.
- `refresh` cùng query giữ snapshot cũ nếu đã có success; query/workspace mới thì xóa snapshot cũ.
- GET lỗi tạo `phase='error'`, không biến thành empty success.
- Query key phải gồm workspace + normalized search + availability.
- Chỉ xét **GET đọc dữ liệu**; không suy chính sách hủy POST từ ví dụ.

### 25.1. Kịch bản A: search, refresh và recovery

| Mốc thời gian ảo | Thao tác | Kỳ vọng |
| --- | --- | --- |
| `t=0ms` | `openWorkspace('W1')` | GET A bắt đầu; VM loading |
| `t=10ms` | `searchChanged('má')` | GET A cancelled ngay; timer 250 ms |
| `t=100ms` | `searchChanged('máy')` | Hủy timer trước, bắt đầu timer 250 ms mới |
| `t=349ms` | Quan sát HTTP | Chưa có GET search mới |
| `t=350ms` | Timer mới kết thúc | GET B với `q='máy'` |
| `t=400ms` | GET B trả `[CAM-A]` | VM ready, chỉ CAM-A |
| `t=410ms` | `selectEquipment('CAM-A')` | Selected ID và entity là CAM-A |
| `t=420ms` | `refresh()` | GET C ngay; giữ CAM-A có `hasStaleData=true` |
| `t=430ms` | GET C trả HTTP 503 | VM error, vẫn hiển thị CAM-A dạng stale |
| `t=440ms` | `retry()` | GET D ngay, cùng query key |
| `t=460ms` | GET D trả `[]` hợp lệ | VM ready, rows rỗng, selection null, không báo error |

Thời gian ảo được điều khiển bởi `fakeAsync/tick` trong một test tích hợp, không phải lịch chạy nền. GET B trả CAM-A vì label chứa “máy”. GET D trả rỗng là một **kết quả nghiệp vụ hợp lệ** giả định tại thời điểm mới, không cộng dồn từ các scenario khác.

### 25.2. Kịch bản B: đổi workspace và reset

Đây là **test độc lập**, bắt đầu với filter mặc định, không kế thừa search “máy” của kịch bản A.

| Mốc logic | Thao tác | Kỳ vọng |
| --- | --- | --- |
| `S0` | `openWorkspace('W1')` | GET W1 đang chờ |
| `S1` | `openWorkspace('W2')` | GET W1 cancelled, items xóa ngay |
| `S2` | GET W2 trả `[LIGHT-C]` | VM ready, chỉ LIGHT-C |
| `S3` | `selectEquipment('LIGHT-C')` | Selected là LIGHT-C |
| `S4` | `openWorkspace(null)` | VM idle, rows/selection/scope được reset |
| `S5` | Bất kỳ callback lỗi thời của W1 tới qua source khác | Bị guard từ chối |

Với `HttpTestingController`, **không flush GET W1 sau khi cancelled**; kiểm thử outcome sai bằng `isCurrentJob` hoặc một hàm transition thuần.

### 25.3. Nhiệm vụ thực hành

1. Viết `EquipmentPickerVm` chỉ chứa dữ liệu UI cần, không chứa `requestId`/`dataKey`.
2. Thiết kế sáu public commands: `openWorkspace`, `searchChanged`, `availabilityChanged`, `selectEquipment`, `refresh`, `retry`.
3. Tạo ComponentStore internal, state có `idle/loading/ready/error`, items, filter, selection, active request và key.
4. Viết `queryKey` thuần, test “MÁY” và “máy” cùng key, W1/W2 khác key.
5. Viết `toPickerVm`, test selected object dẫn xuất và stale flag.
6. Viết `begin` để xóa rows khi query khác nhưng giữ rows trên refresh cùng key.
7. Viết ComponentStore `effect` với `switchMap`, đặt debounce timer ở **bên trong** latest-only inner.
8. Test khi B tới, A cancelled **trước** 250 ms; test HTTP B được mở đúng thời điểm.
9. Test error/empty success khác nhau và lần retry sau lỗi hoạt động.
10. Test selected ID biến mất khi response mới không chứa entity đó.
11. Tạo facade inject ComponentStore, public VM Signal và commands; không export raw Store.
12. Tạo Component dùng facade trong template; không gọi `patchState` hoặc subscribe HTTP.
13. Test DOM input → `searchChanged` bằng fake facade, không cần HTTP/Store internals.
14. Test hai instances component có state độc lập nhờ providers riêng.
15. Test destroy owner hủy pending GET; giải thích tại sao root-scoped store khác.
16. Đưa ra phương án thay implementation bằng SignalStore nhưng giữ public contract, chỉ rõ test nào phải tiếp tục pass.
17. Thiết kế lint rule chặn deep imports từ feature khác.
18. Phân tích trường hợp thêm command POST tạo đơn thuê và vì sao không thể xem cancellation client là rollback server.

### 25.4. Gợi ý tự đối chiếu

- Search intent B đến ở `t=100ms`, timer 250 ms của B kết thúc ở **t=350ms**, không phải t=260ms.
- GET A bị cancel tại `t=10ms`; đừng để A sống tới lúc GET B bắt đầu.
- Trước `t=350ms` không có GET B. Khi B success, VM ready với CAM-A và không còn stale marker.
- `refresh` tại `t=420ms` mở GET C ngay vì không phải search typing; giữ CAM-A cùng key.
- HTTP 503 chuyển sang error với stale CAM-A; không gọi đó là “đã cập nhật mới nhất”.
- Retry tại `t=440ms` dùng query key cũ, không cần component truyền lại search/filter/requestId.
- Success `[]` tại `t=460ms` là ready rỗng, phải xóa selected CAM-A.
- Sang W2 ở kịch bản B, item W1 không được hiển thị trong W2.
- Component không cần import `ComponentStore`, `EquipmentApi` hoặc `queryKey` để hoạt động.
- Unit test projector/guard, HTTP Effect test và DOM fake-facade test trả lời **ba câu hỏi khác nhau**. Không bỏ hai nhóm chỉ vì một nhóm pass.
- Nếu migrate sang SignalStore, người dùng vẫn gọi cùng intents và đọc cùng `EquipmentPickerVm`; thay đổi internal helpers không buộc UI sửa.
- Authorization/idempotency backend vẫn cần thiết bất kể facade có ẩn được store internals hay không.

## 26. Checklist trước khi chấp nhận API ComponentStore

- [ ] Component chỉ gọi commands có ý nghĩa nghiệp vụ, không `patchState`/`setState`.
- [ ] VM dùng Signal/Observable chỉ đọc; không expose writable copy của cùng dữ liệu.
- [ ] ComponentStore có một owner rõ, được provide ở đúng component/route/root scope.
- [ ] Hai widget độc lập không vô ý dùng chung một state.
- [ ] Public entrypoint không re-export internal Store/HTTP/state shape.
- [ ] Internal updates giữ invariant, không phân tán sang component.
- [ ] Có pure query key và guard cho request ID cùng scope/filter.
- [ ] Search/availability/workspace/refresh có semantics rõ ràng, được test.
- [ ] Debounce nằm ở vị trí khiến request cũ bị hủy đúng thời điểm hợp đồng.
- [ ] GET B mới không để HTTP A cũ ghi đè state.
- [ ] Lỗi request không làm outer ComponentStore Effect ngừng hoạt động.
- [ ] Ready rỗng khác error không có data.
- [ ] Refresh cùng key có policy giữ stale rows/nhãn rõ.
- [ ] Query key khác không dùng snapshot cũ như dữ liệu mới.
- [ ] Selection được giữ bằng ID, derive entity và reset khi entity biến mất.
- [ ] Khi đổi workspace/logout, xóa hoặc phân vùng dữ liệu đúng scope.
- [ ] Component không tự subscribe HTTP, không đặt side effect trong selector.
- [ ] Teardown được test theo lifecycle thực của provider.
- [ ] Test thuần cho key/VM/guard không phụ thuộc Angular runtime.
- [ ] TestBed + API spy kiểm tra public intents và state transitions.
- [ ] HttpTestingController kiểm tra URL, params, số requests, cancellation và lỗi.
- [ ] DOM test dùng fake facade, không phải dựng HTTP để kiểm tra một nút bấm.
- [ ] Có test hai picker với hai facade/store instances độc lập.
- [ ] Có module boundary/lint hạn chế deep imports từ bên ngoài feature.
- [ ] Không xem TypeScript visibility/facade là authorization hoặc security control.
- [ ] Lệnh ghi nếu có dùng idempotency/rollback/reconciliation riêng, không copy policy GET.
- [ ] Khi thay implementation, public behavior tests vẫn pass.

**Ghi nhớ:** Mục tiêu của việc đóng gói `ComponentStore` không phải che giấu RxJS để trang trí mã nguồn. Mục tiêu là đặt **trách nhiệm và quyền quyết định ở đúng owner**: component diễn đạt intent, facade giữ hợp đồng đọc/ghi nhỏ và rõ, ComponentStore quản lý state transitions/Effects, còn API adapter thực hiện transport. Khi nội bộ thay đổi cách lưu data, debounce, request correlation hay công cụ state management, UI vẫn chỉ cần nói “tìm”, “chọn”, “làm mới” và “thử lại”. Đó là dấu hiệu một ranh giới API có ích, có thể kiểm thử và bảo trì lâu dài.




