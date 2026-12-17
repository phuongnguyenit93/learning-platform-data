# Quản lý entity bằng phần mở rộng phù hợp khi cần

Một ứng dụng Angular cho thuê thiết bị cần hiển thị danh mục gồm máy ảnh, ống kính và đèn. Ban đầu, component nhận một mảng từ HTTP và dùng `signal<readonly Equipment[]>([])`. Cách đó đơn giản, dễ hiểu và hoàn toàn hợp lệ. Tuy nhiên, khi danh sách được chia sẻ ở nhiều màn hình, cần tìm nhanh theo ID, sửa riêng trạng thái còn hàng, xóa một thiết bị sau khi đồng bộ và giữ thứ tự hiển thị nhất quán, code thao tác mảng thủ công bắt đầu xuất hiện ở nhiều nơi.

NgRx SignalStore cung cấp khả năng quản lý trạng thái bằng Signals. Phần mở rộng **`@ngrx/signals/entities`** bổ sung cấu trúc và các helper để quản lý một tập entity theo định danh: `withEntities`, `setAllEntities`, `addEntity`, `updateEntity`, `removeEntity` và các thao tác liên quan. Nhưng **không phải danh sách nào cũng cần entity extension**. Quyết định tốt phụ thuộc bài toán cập nhật, quyền sở hữu, scope dữ liệu và chi phí duy trì tính nhất quán giữa ID, entity map, bộ lọc và kết quả HTTP.

Bài thuộc chương **NgRx SignalStore** trong module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ, bất đồng bộ, quản lý vòng đời đăng ký, hủy yêu cầu cũ và kiểm thử chuyển trạng thái. Trọng tâm trực tiếp là **quản lý entity bằng phần mở rộng phù hợp khi cần**, không mặc định chuẩn hóa toàn bộ state.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **entity**, **collection**, **ID**, **normalization**, **view model**, và **trạng thái request**.
2. Giải thích khi nào một `signal<readonly T[]>` là đủ và khi nào cần `withEntities<T>()`.
3. Hiểu các nguồn đọc do `withEntities` cung cấp: `ids()`, `entityMap()` và `entities()`.
4. Biết ý nghĩa của `setAllEntities`, `addEntity`, `updateEntity`, `removeEntity` và `removeAllEntities`, không dùng sai giữa **thay cả tập** và **cập nhật một bản ghi**.
5. Dùng `patchState` cùng entity updaters để bảo đảm cập nhật bất biến thay vì mutate object/array trả về từ Signal.
6. Tách entity state khỏi bộ lọc, lựa chọn, loading, error, phạm vi người dùng và trạng thái đồng bộ.
7. Dùng `withComputed` để tạo danh sách đã lọc, bản ghi được chọn và các thống kê mà không lưu những bản sao writable.
8. Tổ chức `withMethods` và `rxMethod` cho nạp danh sách từ API, dùng `switchMap` chặn kết quả tìm kiếm cũ khi phù hợp.
9. Biết tại sao `switchMap` hủy subscription ở client **không** chứng minh server đã ngừng xử lý hoặc rollback một thao tác ghi.
10. Kiểm tra CRUD, unknown ID, kết quả rỗng, cập nhật không liên quan, identity, stale results và scope/reset với Angular TestBed.
11. Xác định những trade-off khi có nhiều collection, khóa ID khác `id`, dữ liệu phân trang, cache theo query hoặc nhiều tenant.
12. Thiết kế public API của một SignalStore sao cho component chỉ yêu cầu intent, không tự ý `patchState` từ bên ngoài.

## 2. Bắt đầu từ nhu cầu, không bắt đầu từ thư viện

Trước khi chọn extension, trả lời ba câu hỏi:

- **Cần đọc ra sao?** Chỉ render một danh sách nhỏ, hay thường xuyên tìm/cập nhật một phần tử theo ID?
- **Cần ghi ra sao?** Mỗi response là cả danh sách mới, hay nhiều event cập nhật từng entity?
- **Ai sở hữu dữ liệu và vòng đời?** Dữ liệu chỉ sống trong một component, theo route, theo phiên đăng nhập, hay dùng chung giữa nhiều feature?

### 2.1. Bảng quyết định

| Tình huống | Một mảng Signal có thể đủ? | Entity extension có ích khi? |
| --- | --- | --- |
| Danh sách 5 lựa chọn cố định trong form | **Có** | Thường không cần |
| Danh sách chỉ thay nguyên mảng sau mỗi GET | **Có** | Có nhiều consumer dùng lookup/ID |
| Danh mục lớn, cần tìm theo ID thường xuyên | Có thể, nhưng mỗi lần tìm là duyệt mảng | Lookup theo ID và cập nhật riêng từng entity |
| WebSocket gửi event cập nhật một thiết bị | Phải `map` cả mảng mỗi lần | Updater nhắm entity theo ID |
| UI có chọn một thiết bị và giữ lựa chọn khi danh sách đổi | Có thể giữ `selectedId` | Entity map giúp suy ra selected entity |
| Danh sách phân trang từ server | Có, mỗi trang là một mảng | Cần cache/merge entity giữa nhiều trang |
| Bảng báo giá chỉ tồn tại cho một modal ngắn hạn | **Thường có** | Chỉ khi modal thật sự cần CRUD theo ID |
| Dữ liệu từ nhiều workspace/tenant | Không tự giải quyết quyền và scope | Extension chỉ hỗ trợ ID; scope/cache phải thiết kế riêng |

**Không dùng tiêu chí số phần tử đơn thuần.** Một mảng 2.000 phần tử chỉ render read-only có thể vẫn dễ quản lý hơn một bộ entity cache phức tạp. Ngược lại, một collection 20 thiết bị nhận nhiều bản cập nhật theo ID có thể hưởng lợi rõ rệt từ `withEntities`.

### 2.2. Entity extension không tự giải quyết những gì?

`withEntities` không thay thế:

- Validation/authorization của backend.
- Server-side pagination, sorting, search và phân quyền dữ liệu.
- HTTP request lifecycle, hủy request và retry.
- Query cache có namespace, TTL hoặc invalidation.
- Transaction/optimistic concurrency và idempotency của thao tác ghi.
- Quyết định một entity có thuộc collection hiện hành sau khi đổi filter/workspace hay không.
- Cơ chế lưu bền vững qua reload hoặc đồng bộ nhiều thiết bị.

Nó là **công cụ tổ chức entity trong client state**, không phải một cơ sở dữ liệu tự động.

## 3. Ví dụ xuyên suốt: danh mục thiết bị cho thuê

Định nghĩa domain tối giản:

```ts
export type Availability =
  | 'available'
  | 'rented'
  | 'maintenance';

export type Equipment = Readonly<{
  id: string;
  name: string;
  category: 'camera' | 'lens' | 'light';
  availability: Availability;
  pricePerDayVnd: number;
  workspaceId: string;
}>;

export type EquipmentFilter = Readonly<{
  search: string;
  availability: Availability | 'all';
}>;

export const DEFAULT_FILTER: EquipmentFilter = {
  search: '',
  availability: 'all',
};
```

Các dữ kiện thực hành giả định:

```ts
export const CAMERA_A: Equipment = {
  id: 'CAM-A',
  name: 'Máy ảnh A',
  category: 'camera',
  availability: 'available',
  pricePerDayVnd: 350_000,
  workspaceId: 'W1',
};

export const LENS_B: Equipment = {
  id: 'LENS-B',
  name: 'Ống kính B',
  category: 'lens',
  availability: 'rented',
  pricePerDayVnd: 180_000,
  workspaceId: 'W1',
};

export const LIGHT_C: Equipment = {
  id: 'LIGHT-C',
  name: 'Đèn C',
  category: 'light',
  availability: 'available',
  pricePerDayVnd: 90_000,
  workspaceId: 'W2',
};

export const W1_ITEMS: readonly Equipment[] = [
  CAMERA_A,
  LENS_B,
];
```

Tất cả giá trong bài là **VND/ngày**, không phải cents. Hai workspace W1 và W2 là dữ liệu thử, không phải người dùng thật. Ví dụ chỉ dùng một currency; hệ thống nhiều loại tiền phải ghi currency trong domain contract và không tự cộng giá khác currency.

### 3.1. Yêu cầu UI

Người dùng trong W1 cần:

- Nhìn thấy CAM-A và LENS-B theo thứ tự server trả.
- Lọc theo `available` và tìm theo tên.
- Chọn CAM-A bằng ID, hiển thị chi tiết.
- Cập nhật trạng thái CAM-A từ `available` sang `rented` sau một kết quả được xác nhận.
- Thay nguyên collection khi server trả snapshot mới cho **cùng scope**.
- Không cho một GET cũ của W1 ghi đè collection sau khi người dùng chuyển W2.
- Không hiển thị LIGHT-C ở W1 chỉ vì bản ghi tồn tại trong cache.

## 4. Phương án A: mảng Signal đơn giản vẫn là lựa chọn tốt

Với một modal có vòng đời ngắn, ít thao tác theo ID:

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable()
export class EquipmentListLocal {
  private readonly itemsState =
    signal<readonly Equipment[]>([]);

  readonly items = this.itemsState.asReadonly();

  readonly count = computed(() => this.items().length);

  replace(items: readonly Equipment[]): void {
    this.itemsState.set([...items]);
  }

  markRented(id: string): void {
    this.itemsState.update(items =>
      items.map(item =>
        item.id === id
          ? { ...item, availability: 'rented' }
          : item,
      ),
    );
  }
}
```

Ưu điểm: ít phụ thuộc, code rõ, chỉ một nguồn state. Bất lợi: mỗi cập nhật theo ID phải duyệt mảng; nhiều method tự viết dễ làm lệch invariant, trùng ID hoặc logic chọn/xóa.

Một component chỉ cần render danh sách 5 bản ghi có thể **không đáng** nhận thêm những khái niệm `ids/entityMap`, entity updaters và tập test tương ứng. Đây là tiêu chí đầu tiên để **không** dùng extension.

### 4.1. Không biến bất lợi của mảng thành lời hứa hiệu năng tuyệt đối

Không nên khẳng định `withEntities` luôn nhanh hơn mảng trong mọi test. Lookup qua map có đặc tính thuật toán tốt khi đọc theo ID, nhưng SignalStore vẫn cần tạo snapshot/cập nhật derived signals; sorting/filtering/rendering có thể chiếm phần lớn chi phí. Đo workload thật, tần suất updates và số consumer trước khi tối ưu.

## 5. Phương án B: `withEntities` tổ chức collection chuẩn hóa

NgRx SignalStore có extension `withEntities` từ `@ngrx/signals/entities`. Trong ví dụ, mọi `Equipment` có trường `id: string`, nên có thể dùng dạng không cần cấu hình custom ID.

```ts
import {
  signalStore,
  withState,
} from '@ngrx/signals';
import { withEntities } from '@ngrx/signals/entities';

export type EquipmentUiState = Readonly<{
  filter: EquipmentFilter;
  selectedId: string | null;
  workspaceId: string;
  loading: boolean;
  errorMessage: string | null;
}>;

export const EquipmentCatalogStore = signalStore(
  { providedIn: 'root' },

  withState<EquipmentUiState>({
    filter: DEFAULT_FILTER,
    selectedId: null,
    workspaceId: 'W1',
    loading: false,
    errorMessage: null,
  }),

  withEntities<Equipment>(),
);
```

Bằng cách tạo store này, phần entity của state được tổ chức theo **danh sách ID + dictionary** và cung cấp các Signals để đọc:

```ts
const ids = catalog.ids();             // readonly IDs
const map = catalog.entityMap();       // record theo ID
const rows = catalog.entities();       // danh sách có thứ tự
```

Tên Signal `ids`, `entityMap` và `entities` là dạng mặc định cho **một collection không tên**. Khi dùng nhiều named collections, tên signals/updaters liên quan sẽ thay đổi theo collection; tham khảo API tương ứng với phiên bản NgRx của dự án trước khi dùng option nâng cao.

### 5.1. Ba phần không được hiểu nhầm

| Nguồn đọc | Ý nghĩa | Tình huống sử dụng |
| --- | --- | --- |
| `ids()` | Thứ tự định danh trong collection | Track/render ordered list, kiểm tra số ID |
| `entityMap()` | Tra entity theo khóa ID | Chi tiết một thiết bị, lookup |
| `entities()` | Danh sách entity được dựng từ IDs/map | Bảng, filter/sort, view model |

Không nên **tự patch độc lập** cả `ids`, `entityMap` và `entities`. Extension quản lý quan hệ giữa chúng; hãy dùng **entity updater helpers** để cập nhật nhất quán.

### 5.2. Vì sao chuẩn hóa giúp tránh nhiều nguồn sự thật?

Dùng ba mảng state riêng:

```ts
// Anti-pattern: dễ lệch sau update/delete.
const equipments = signal<Equipment[]>([]);
const selectedEquipment = signal<Equipment | null>(null);
const equipmentDetails = signal<Record<string, Equipment>>({});
```

Một update CAM-A phải đồng bộ ít nhất hai nơi. Khi xóa, `selectedEquipment` có thể còn object không tồn tại trong list. Cách tốt hơn là:

- Collection giữ entity theo ID.
- `selectedId` giữ **khóa tham chiếu**, không copy entity.
- Một `computed` đọc `entityMap()[selectedId]` hoặc `null`.

Đó là sự khác biệt giữa **một nguồn dữ liệu và nhiều derived reads** với nhiều writable copies phải đồng bộ thủ công.

## 6. `patchState` + entity updater helpers: sửa qua contract, không mutate

Để viết methods, dùng `withMethods`. Ta tách phần thao tác entity thành một store mở rộng:

```ts
import {
  patchState,
  signalStore,
  withMethods,
  withState,
} from '@ngrx/signals';
import {
  addEntity,
  removeAllEntities,
  removeEntity,
  setAllEntities,
  updateEntity,
  withEntities,
} from '@ngrx/signals/entities';

export const EquipmentCatalogStore = signalStore(
  { providedIn: 'root' },
  withState<EquipmentUiState>({
    filter: DEFAULT_FILTER,
    selectedId: null,
    workspaceId: 'W1',
    loading: false,
    errorMessage: null,
  }),
  withEntities<Equipment>(),
  withMethods(store => ({
    replaceAll(items: readonly Equipment[]): void {
      patchState(store, setAllEntities([...items]));
    },

    addOne(item: Equipment): void {
      patchState(store, addEntity(item));
    },

    markRented(id: string): void {
      patchState(store, updateEntity({
        id,
        changes: { availability: 'rented' },
      }));
    },

    removeOne(id: string): void {
      patchState(store, removeEntity(id));
    },

    clearAll(): void {
      patchState(store, removeAllEntities());
    },
  })),
);
```

Đây là API nền để quan sát từng helper. Trong ứng dụng thật, **không nhất thiết export `replaceAll/addOne/removeOne` cho mọi component**: backend policy và authorization quyết định ai được thực hiện. Phần sau sẽ tạo public commands phù hợp hơn.

### 6.1. Ý nghĩa các updater

| Updater | Ý định | Cần cân nhắc |
| --- | --- | --- |
| `setAllEntities(items)` | Thay **toàn bộ** collection bằng snapshot mới | Không dùng khi chỉ tải một page rồi muốn giữ các page khác |
| `addEntity(item)` | Thêm một entity với ID chưa có | Trùng ID cần policy rõ, không dùng như upsert mặc định |
| `updateEntity({id,changes})` | Đổi trường của entity đang tồn tại | ID không tồn tại không thể coi như tạo mới |
| `removeEntity(id)` | Xóa entity theo ID | Phải làm rõ selected ID có còn hợp lệ không |
| `removeAllEntities()` | Xóa collection | Cần reset cả selected ID và request/scope state khi phù hợp |

**Quan trọng:** Helper thay đổi collection nhưng không biết mọi invariant của domain, ví dụ “thiết bị đang được thuê không được xóa”, hoặc “chỉ được cập nhật khi server xác nhận”. Business guard phải ở đúng owner trước khi gọi updater, không chỉ dựa vào nó.

### 6.2. Thêm entity trùng ID không được xem là upsert

```ts
// Không dùng addEntity để ngụ ý cập nhật mọi trường.
patchState(store, addEntity({
  ...CAMERA_A,
  availability: 'rented',
}));
```

Nếu CAM-A đã tồn tại, ý định này không rõ ràng: API updater có thể giữ entity cũ hoặc xử lý trùng theo quy tắc riêng, chứ **đừng giả định** nó thay như `setEntity`. Dùng `updateEntity` cho một entity đã biết tồn tại hoặc một updater có semantics upsert được hỗ trợ rõ trong phiên bản thư viện.

### 6.3. Không mutate dữ liệu từ `entityMap()`

```ts
// Sai: mutate object bên trong Signal state.
catalog.entityMap()['CAM-A'].availability = 'rented';

// Sai: cố đổi thứ tự trực tiếp.
catalog.ids().push('NEW-ID');

// Đúng: gọi method có chủ đích, bên trong dùng updater.
catalog.markRented('CAM-A');
```

Các dòng sai chỉ minh họa anti-pattern; TypeScript `Readonly` có thể ngăn một số mutation ở compile time, nhưng không phải bảo đảm runtime. Mutation tại chỗ có thể làm Signals, computed hoặc OnPush consumer **không nhận ra thay đổi tham chiếu**.

## 7. Khi nào dùng `setAllEntities`, khi nào cập nhật từng entity?

Một trong các lỗi thực tế dễ mắc nhất là nhầm **snapshot đầy đủ** với **delta**.

### 7.1. Snapshot GET đại diện cả collection

Giả sử GET `/api/equipments?workspace=W1` được xác nhận trả **tất cả thiết bị trong W1**:

```ts
const freshSnapshot: readonly Equipment[] = [
  { ...CAMERA_A, availability: 'rented' },
  LENS_B,
];

catalog.replaceAll(freshSnapshot);
```

Kết quả mong muốn: collection chính xác phản ánh snapshot mới; entity nào vắng mặt bị loại. Đây là lý do chọn `setAllEntities`. Sau khi thay toàn bộ, `selectedId` có thể đang trỏ ID không còn tồn tại; view model phải xử lý `null` hoặc method quản lý selection phải reset theo policy.

### 7.2. Một bản cập nhật từ event realtime

Server gửi sự kiện:

```ts
type EquipmentAvailabilityChanged = Readonly<{
  id: string;
  availability: Availability;
  version: number;
}>;
```

Nếu server đã xác thực version/outcome, có thể cập nhật entity cụ thể:

```ts
catalog.markRented('CAM-A');
```

Nhưng updater ví dụ `markRented` chưa dùng `version`. Trong hệ thống có nhiều sự kiện đến sai thứ tự, cần lưu version ở entity và kiểm tra event có mới hơn trước khi patch. **`withEntities` không tự chống stale event theo version**.

### 7.3. Khi GET chỉ trả một page

Giả sử trang 1 là CAM-A/LENS-B, trang 2 có LIGHT-C, và app muốn giữ cả hai page:

```text
GET page=1 → [CAM-A, LENS-B]
GET page=2 → [LIGHT-C]

Nếu gọi setAllEntities(page=2), page=1 biến mất.
```

Nếu product cần **cache hợp nhất nhiều trang**, thiết kế collection merge policy rõ ràng bằng các updaters phù hợp, đồng thời giữ `pageIds/queryKeys/hasMore/cursors` làm metadata riêng. Không dùng `setAllEntities` cho một page như thể đó là snapshot toàn bộ query.

Ngược lại, nếu UI chỉ hiển thị **trang hiện tại**, thay nguyên collection bằng page mới có thể hợp lý; cần gọi nó là “snapshot của trang hiện tại” để consumer không hiểu nhầm là mọi entity trong workspace.

## 8. Derived data với `withComputed`: selected entity, filter, count

Với SignalStore, derived state là `computed`, không phải một bản sao mutable.

```ts
import { computed } from '@angular/core';
import {
  signalStore,
  withComputed,
  withState,
} from '@ngrx/signals';
import { withEntities } from '@ngrx/signals/entities';

// Ví dụ tập trung vào derived reads:
export const EquipmentReadStore = signalStore(
  { providedIn: 'root' },
  withState<EquipmentUiState>({
    filter: DEFAULT_FILTER,
    selectedId: null,
    workspaceId: 'W1',
    loading: false,
    errorMessage: null,
  }),
  withEntities<Equipment>(),
  withComputed(store => ({
    selectedEquipment: computed(() => {
      const id = store.selectedId();
      return id ? store.entityMap()[id] ?? null : null;
    }),

    visibleEquipments: computed(() => {
      const { search, availability } = store.filter();
      const workspaceId = store.workspaceId();
      const query = search.trim().toLocaleLowerCase('vi');

      // filter tạo mảng mới. Không mutate entities().
      return store.entities()
        .filter(item =>
          item.workspaceId === workspaceId &&
          (availability === 'all' ||
            item.availability === availability) &&
          item.name.toLocaleLowerCase('vi').includes(query),
        );
    }),

    entityCount: computed(() => store.ids().length),
  })),
);
```

Đây là **đoạn biến thể** minh họa derived reads, không phải một store thứ hai nên được provide đồng thời với `EquipmentCatalogStore` trong app thật. Khi xây feature thực, hãy kết hợp `withState`, `withEntities`, `withComputed`, `withMethods` và `withHooks` (nếu có) trong **một** store owner hợp lý.

### 8.1. Chỉ lưu ID của lựa chọn

```ts
// Không giữ cả selectedEquipment như writable state.
selectedId: string | null;

// selectedEquipment() đọc từ entityMap() + selectedId().
```

Nếu thiết bị được cập nhật, `selectedEquipment()` tự phản ánh entity mới mà không cần đồng bộ hai bản copy. Nếu entity biến mất, derived value thành `null`; UI có thể hiển thị “Thiết bị không còn trong danh sách”.

### 8.2. Đếm bản ghi và số đang hiển thị khác nhau

- `entityCount()`: số IDs trong collection, kể cả các item bị filter ẩn.
- `visibleEquipments().length`: số item phù hợp workspace, query và trạng thái.
- Nếu collection có nhiều page hoặc cache nhiều scope, `entityCount` **không** tương đương tổng kết quả backend; dùng `totalFromServer` có ý nghĩa rõ nếu sản phẩm cần tổng số trên server.

### 8.3. Đừng tính lại filter trong mỗi component

Nếu nhiều component đều gọi `catalog.entities().filter(...)` với logic giống nhau, sẽ có nhiều đường định nghĩa quy tắc lọc. Đặt derived read ở store/facade giúp kiểm tra một lần, thay implementation một nơi và tránh consumer vô ý quên workspace guard.

## 9. Public API: SignalStore không đồng nghĩa public writable collection

Một feature có thể dùng nội bộ `withEntities` nhưng chỉ công khai các thao tác có ý nghĩa:

```ts
type EquipmentCatalogCommands = {
  search(filter: EquipmentFilter): void;
  select(id: string | null): void;
  refresh(): void;
};

// Public read contract có type cụ thể, không lộ entityMap.
import type { Signal } from '@angular/core';

type EquipmentCatalogRead = {
  readonly visibleEquipments: Signal<readonly Equipment[]>;
  readonly selectedEquipment: Signal<Equipment | null>;
};
```

Bảng quyền nên được review:

| Consumer | Được làm | Không nên làm |
| --- | --- | --- |
| Trang danh mục | Xem items, đổi filter, chọn ID, refresh | Gọi `setAllEntities` với dữ liệu tự tạo |
| Dialog chi tiết | Đọc selected entity, gửi command nghiệp vụ | Mutate `entityMap()` |
| Luồng xác nhận thuê | Phát command “đã thuê” sau outcome server | Tự sửa availability để giả định backend thành công |
| Session owner | Reset dữ liệu theo logout/đổi workspace | Dùng selectedId của user cũ |
| Test nội bộ feature | Có thể dùng updater để set fixture | Nhầm fixture patch với chứng minh backend behavior |

**Giới hạn public surface:** SignalStore được inject như một service, nên các members do `withEntities` tạo ra có thể truy cập ở code có quyền inject nó. Nếu cần **enforce** ranh giới giữa feature, chỉ export một facade hoặc injection token chỉ đọc/commands, và dùng module boundary lint, package exports. Đừng coi “không export method từ index.ts” là một cơ chế bảo mật tuyệt đối.

## 10. Kết hợp `withEntities` với RxJS khi nạp dữ liệu bất đồng bộ

Đến đây, các method `replaceAll` và `updateEntity` chỉ minh họa xử lý state đồng bộ. Trong feature thật, HTTP cần một owner rõ ràng. NgRx SignalStore có `rxMethod` từ `@ngrx/signals/rxjs-interop` để kết nối command với RxJS pipeline, thay vì mỗi component tự `subscribe()`.

Giả định API:

```text
GET /api/equipments?workspaceId=W1
→ Trả snapshot đầy đủ của workspace W1.
```

Nếu API chỉ trả một trang, phải thay chính sách ghi entity; không được mặc nhiên dùng `setAllEntities` cho mọi response.

### 10.1. HTTP adapter chỉ quản lý transport

```ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class EquipmentApi {
  private readonly http = inject(HttpClient);

  listWorkspace(
    workspaceId: string,
  ): Observable<readonly Equipment[]> {
    return this.http.get<readonly Equipment[]>(
      '/api/equipments',
      { params: { workspaceId } },
    );
  }
}
```

`HttpClient.get<T>` không runtime-validate JSON. Trong production, adapter cần validate/normalize dữ liệu ngoài mạng; server vẫn chịu trách nhiệm **authorization**. Điều kiện lọc workspace ở phía client chỉ là phòng vệ hiển thị.

### 10.2. Một store tích hợp entity, view model và HTTP

Đây là **biến thể hoàn chỉnh hơn**: thay thế những khai báo store độc lập dùng để giải thích từng phần ở mục 5, 6 và 8. Không khai báo tất cả những store minh họa cùng tên trong một module chạy thật.

```ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import {
  removeAllEntities,
  removeEntity,
  setAllEntities,
  updateEntity,
  withEntities,
} from '@ngrx/signals/entities';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  EMPTY,
  catchError,
  pipe,
  switchMap,
  tap,
} from 'rxjs';

type CatalogRuntimeState = EquipmentUiState & Readonly<{
  // Mỗi load/reset đổi một generation local.
  loadEpoch: number;
}>;

export const RentalEquipmentStore = signalStore(
  { providedIn: 'root' },

  withState<CatalogRuntimeState>({
    filter: DEFAULT_FILTER,
    selectedId: null,
    workspaceId: '',
    loading: false,
    errorMessage: null,
    loadEpoch: 0,
  }),

  withEntities<Equipment>(),

  withComputed(store => ({
    selectedEquipment: computed(() => {
      const id = store.selectedId();
      return id ? store.entityMap()[id] ?? null : null;
    }),

    visibleEquipments: computed(() => {
      const { search, availability } = store.filter();
      const query = search.trim().toLocaleLowerCase('vi');
      const workspaceId = store.workspaceId();

      return store.entities().filter(item =>
        item.workspaceId === workspaceId &&
        (availability === 'all' ||
          item.availability === availability) &&
        item.name.toLocaleLowerCase('vi').includes(query),
      );
    }),

    totalEntities: computed(() => store.ids().length),
  })),

  withMethods(store => {
    const api = inject(EquipmentApi);

    return {
      setFilter(filter: EquipmentFilter): void {
        patchState(store, { filter: { ...filter } });
      },

      selectEquipment(id: string | null): void {
        if (id === null) {
          patchState(store, { selectedId: null });
          return;
        }

        const entity = store.entityMap()[id];
        patchState(store, {
          selectedId:
            entity && entity.workspaceId === store.workspaceId()
              ? id
              : null,
        });
      },

      // Chỉ gọi sau outcome đã được backend xác nhận,
      // hoặc nằm trong optimistic workflow có rollback.
      availabilityConfirmed(
        id: string,
        availability: Availability,
      ): void {
        const current = store.entityMap()[id];
        if (!current ||
            current.workspaceId !== store.workspaceId()) {
          return;
        }

        patchState(store, updateEntity({
          id,
          changes: { availability },
        }));
      },

      removalConfirmed(id: string): void {
        if (!store.entityMap()[id]) return;
        patchState(
          store,
          removeEntity(id),
          {
            selectedId:
              store.selectedId() === id
                ? null
                : store.selectedId(),
          },
        );
      },

      // null = reset phiên: ngắt GET và không mở GET mới.
      loadWorkspace: rxMethod<string | null>(pipe(
        tap(workspaceId => {
          patchState(
            store,
            removeAllEntities(),
            {
              workspaceId: workspaceId ?? '',
              selectedId: null,
              filter:
                workspaceId === null
                  ? DEFAULT_FILTER
                  : store.filter(),
              loading: workspaceId !== null,
              errorMessage: null,
              loadEpoch: store.loadEpoch() + 1,
            },
          );
        }),

        switchMap(workspaceId => {
          if (workspaceId === null) return EMPTY;

          const expectedEpoch = store.loadEpoch();

          return api.listWorkspace(workspaceId).pipe(
            tap(rows => {
              if (store.loadEpoch() !== expectedEpoch ||
                  store.workspaceId() !== workspaceId) {
                return;
              }

              // Đây là kiểm soát hiển thị, KHÔNG thay
              // phân quyền và scope validation ở server.
              const scoped = rows.filter(item =>
                item.workspaceId === workspaceId,
              );

              patchState(
                store,
                setAllEntities([...scoped]),
                { loading: false, errorMessage: null },
              );
            }),

            catchError(() => {
              if (store.loadEpoch() === expectedEpoch) {
                patchState(store, {
                  loading: false,
                  errorMessage: 'Không tải được danh mục.',
                });
              }
              // Giữ rxMethod còn sống cho lần load sau.
              return EMPTY;
            }),
          );
        }),
      )),
    };
  }),
);
```

### 10.3. Các vai trò được tách rõ

| Phần | Vai trò |
| --- | --- |
| `withState` | Filter, selection, loading/error và `loadEpoch` |
| `withEntities` | Source of truth cho collection Equipment |
| `withComputed` | Selected entity, filtered list, tổng entity |
| `withMethods` | Commands/guards có ý nghĩa nghiệp vụ |
| `rxMethod` + `switchMap` | GET mới thay GET cũ, xử lý lỗi từng request |
| `setAllEntities` | Ghi snapshot **đầy đủ** của workspace hiện hành |
| `loadEpoch` | Chặn callback sai phiên kể cả khi workspace ID được sử dụng lại |

`rxMethod` có subscription lifecycle gắn với injection context/store owner theo cơ chế của NgRx SignalStore; UI không cần tự `subscribe()` vào method này. Khi chuyển sang tự viết Observable khác ngoài SignalStore, phải xác định rõ ai tạo/hủy subscription.

### 10.4. Tại sao reset cũng đi qua cùng một command stream?

Nếu user gọi `loadWorkspace(null)`:

1. `tap` lập tức tăng epoch, xóa collection và selection.
2. State trở về `workspaceId=''` và `loading=false`.
3. `switchMap` hủy inner HTTP đang chờ, trả `EMPTY`.
4. Một kết quả request cũ, nếu xuất hiện theo đường khác, không được dùng để cập nhật phiên mới.

Nếu logout rồi đăng nhập lại cùng workspace W1, **so sánh riêng workspaceId không đủ** để phát hiện callback từ phiên cũ. `loadEpoch` tăng trên mọi lần load/reset. Đây vẫn chỉ là correlation guard ở client; backend phải authorize dữ liệu theo phiên hiện hành.

### 10.5. Quy tắc khi đổi workspace

Ví dụ chọn **clear-on-new-scope**: chuyển từ W1 sang W2 xóa items W1 ngay trước khi tải W2. Điều này tránh hiển thị danh sách workspace trước như dữ liệu hiện hành.

Một sản phẩm khác có thể giữ cache nhiều workspace có chủ đích, nhưng khi đó cần **scope-aware cache keys**, phân quyền, TTL, eviction và test. Không chỉ giữ mọi entity trong cùng dictionary rồi dựa vào UI filter để coi là an toàn.

### 10.6. Không sao chép `switchMap` cho lệnh ghi

`switchMap` phù hợp với một GET mới thay GET cũ; nó **không** chứng minh POST bị rollback khi unsubscribe. Để tạo đơn thuê hoặc cập nhật tồn kho có side effect, cần guard duplicate intents, idempotency/optimistic concurrency phía backend và reconciliation khi mất response. Entity helper chỉ cập nhật client state, không thay transaction server.

## 11. Sorting và reference stability

`ids()` phản ánh thứ tự của collection, nhưng UI có thể cần thứ tự khác như giá/ngày hoặc tên. Hãy tạo **danh sách dẫn xuất** để sort.

```ts
import { computed } from '@angular/core';

const sortedByPrice = computed(() =>
  [...catalog.entities()].sort(
    (a, b) =>
      a.pricePerDayVnd - b.pricePerDayVnd ||
      a.id.localeCompare(b.id),
  ),
);
```

Không gọi `catalog.entities().sort(...)` trực tiếp: `sort` mutate array đầu vào, có thể phá dữ liệu mà consumer khác đang dùng.

### 11.1. Nên test giá trị hay tham chiếu?

Khi sửa CAM-A, item LENS-B không đổi thường có thể giữ reference cũ nếu helper cập nhật bất biến. Tuy nhiên, không nên biến mọi chi tiết structural sharing **không được thư viện cam kết** thành public contract. Test quan trọng nhất:

- CAM-A có availability mới.
- LENS-B vẫn giữ các field ban đầu.
- Không xuất hiện hai entity có ID trùng.
- `selectedEquipment()` và `visibleEquipments()` phản ánh state mới.
- Fixtures gốc không bị mutate.

Nếu cần đo số lần computed chạy, làm test/profiling riêng với workload thực.

## 12. Full snapshot, delta, page và optimistic update

| Response hoặc action | Updater phù hợp | Điều cần bảo vệ |
| --- | --- | --- |
| GET toàn bộ workspace W1 | `setAllEntities` | Thay toàn bộ collection đúng scope |
| Server xác nhận thiết bị mới | `addEntity` | ID chưa tồn tại; không dùng như upsert |
| Server xác nhận đổi availability | `updateEntity` | ID hiện có và outcome đúng version |
| Server xác nhận đã xóa | `removeEntity` | Loại selection stale |
| Reset/logout | `removeAllEntities` + UI reset | Ngắt request cũ và xóa dữ liệu phiên trước |
| Một page của kết quả phân trang | Merge hoặc replace **theo page policy** | Không xóa các page cần giữ |
| Realtime event có version | Guard version rồi update | Không ghi đè entity mới bằng event cũ |
| Optimistic change đang chờ POST | Patch + intent/rollback | Không gọi dữ liệu local là “server confirmed” |

### 12.1. Snapshot đầy đủ khác page

```text
GET page=1 → [CAM-A, LENS-B]
GET page=2 → [LIGHT-C]

Nếu setAllEntities(page=2) thì CAM-A/LENS-B biến mất.
```

Nếu UI chỉ giữ **trang hiện tại**, thay mảng/collection là đúng. Nhưng nếu cache các trang đã xem, cần merge cùng metadata `pageIds/queryKey/cursor`; extension không tự biết page policy.

### 12.2. Không tự xem update optimistic là thành công

```text
user muốn đổi CAM-A thành rented
  -> local optimistic patch + pending intent
  -> HTTP PATCH with expectedVersion
  -> server accepts: giữ state/version đã xác nhận
  -> server conflict: rollback/reload/reconcile
```

Bản cập nhật từ `updateEntity` không thay thế validation/authorization server. Khi lệnh ghi lỗi timeout, không luôn khẳng định server chưa thực hiện; cần endpoint status hoặc idempotency contract phù hợp.

## 13. Khóa entity không nhất thiết luôn là `id`

Ví dụ dùng `Equipment.id: string` nên dạng `withEntities<Equipment>()` mặc định đơn giản. Dữ liệu thật có thể có `sku`, `uuid`, khóa số hoặc composite key `tenantId/itemId`.

NgRx SignalStore entities hỗ trợ cấu hình identity/named collections qua API tương ứng, nhưng **chữ ký chi tiết ở các phiên bản có thể khác nhau**. Ở bài này, code chạy xuyên suốt dùng `id` để tránh trộn các kiểu cấu hình khác nhau; khi dự án cần `selectId` hoặc named collection, phải đối chiếu API của đúng phiên bản NgRx được cài.

### 13.1. Invariant của khóa

- ID ổn định trong vòng đời entity; không dùng vị trí array.
- ID duy nhất trong collection và **scope** mà collection đại diện.
- Không dùng tên hiển thị làm ID khi nó có thể trùng hoặc bị sửa.
- Với cache nhiều tenant, dùng namespace/key đủ phân biệt hoặc tách collection.
- Khi backend đổi ID, cần migration policy cho selection và các quan hệ.
- Nếu dùng composite key, encoding phải không mơ hồ, không tự ghép string bằng delimiter có thể xuất hiện trong dữ liệu chưa xử lý.

## 14. Nhiều collection và named entities

Có thể cần danh mục `Equipment` và `Manufacturer`. Không nên để hai entity types chung một dictionary với ID có khả năng trùng nhau.

```text
Equipment:
  ids/entityMap/entities

Manufacturer:
  named IDs/map/entities theo cấu hình collection

Quan hệ:
  equipment.manufacturerId → manufacturer map
```

Named collections cho phép tách các tập entity. Nhưng cần test updater đúng collection, relationship lookup, scope và lifecycle. Nếu hai tập có owner khác nhau, hai SignalStores cũng có thể tốt hơn một store khổng lồ. Khi dùng named collection, hãy kiểm tra tên signals và cấu hình helper của phiên bản NgRx cụ thể; không mặc định công thức tên cho mọi version.

## 15. Entity khác view model

Backend entity không nên tự động là contract của mọi component. Một row cần label trạng thái và phép hiển thị giá:

```ts
export type EquipmentRowVm = Readonly<{
  id: string;
  title: string;
  statusLabel: string;
  priceLabel: string;
  canReserve: boolean;
}>;

export function toRowVm(item: Equipment): EquipmentRowVm {
  return {
    id: item.id,
    title: item.name,
    statusLabel:
      item.availability === 'available'
        ? 'Có sẵn'
        : item.availability === 'rented'
          ? 'Đang thuê'
          : 'Bảo trì',
    priceLabel:
      item.pricePerDayVnd.toLocaleString('vi-VN') +
      ' đ/ngày',
    canReserve: item.availability === 'available',
  };
}
```

`canReserve` chỉ là gợi ý UI, **không** thay backend guard lúc tạo đơn. Có thể map `visibleEquipments` sang row VMs trong một `computed`, không tạo một writable array copy phải đồng bộ với entity collection.

### 15.1. Quan hệ giữa hai entity types

Nếu Equipment có `manufacturerId`, derive tên manufacturer từ map bằng ID thay vì copy toàn bộ manufacturer object vào mỗi thiết bị. Nếu phép join nặng hoặc filter nhiều tập, đo memoization và chia selectors/computed theo nhu cầu UI; không làm `find` trên mảng lớn ở mỗi hàng trong template.

## 16. Component hiển thị Signals, không sở hữu HTTP

```ts
import { Component, inject } from '@angular/core';

@Component({
  selector: 'app-equipment-catalog',
  standalone: true,
  template: `
    <section aria-label="Danh mục thiết bị">
      <h2>Thiết bị cho thuê</h2>

      @if (catalog.loading()) {
        <p>Đang tải danh mục...</p>
      }

      @if (catalog.errorMessage(); as message) {
        <p role="alert">{{ message }}</p>
      }

      <ul>
        @for (item of catalog.visibleEquipments();
              track item.id) {
          <li>
            <button
              type="button"
              (click)="catalog.selectEquipment(item.id)"
              [attr.aria-pressed]="
                catalog.selectedId() === item.id
              "
            >
              {{ item.name }} –
              {{ item.pricePerDayVnd }} VND/ngày
            </button>
          </li>
        } @empty {
          @if (!catalog.loading()) {
            <li>Không có thiết bị phù hợp.</li>
          }
        }
      </ul>

      @if (catalog.selectedEquipment(); as selected) {
        <p>Đã chọn: {{ selected.name }}</p>
      }
    </section>
  `,
})
export class EquipmentCatalogComponent {
  readonly catalog = inject(RentalEquipmentStore);
}
```

Route owner/facade có thể gọi `catalog.loadWorkspace('W1')` khi xác định scope. Không gọi HTTP từ `computed` hoặc template, vì việc Angular đọc derived state không phải một intent tải mạng. Store root sống lâu hơn view; nếu dữ liệu chỉ dành cho một route, cân nhắc provide store tại route/component để khớp ownership.

## 17. Test entity helpers: không cần HTTP để chứng minh CRUD

Các test ở mục này dùng **biến thể `EquipmentCatalogStore` từ mục 6** (có `replaceAll/addOne/markRented/removeOne/clearAll`). Chúng không dùng store HTTP `RentalEquipmentStore` của mục 10; tách fixture giúp biết rõ unit test đang kiểm tra khả năng nào.

### 17.1. Thiết lập TestBed

```ts
import { TestBed } from '@angular/core/testing';

describe('EquipmentCatalogStore entity helpers', () => {
  let store: InstanceType<typeof EquipmentCatalogStore>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [EquipmentCatalogStore],
    });

    store = TestBed.inject(EquipmentCatalogStore);
  });

  // Các test 17.2–17.6 dùng khung này.
});
```

Có thể inject SignalStore như service qua `TestBed`. Không cần `provideStore`, `provideEffects` hay mock actions của NgRx Store cổ điển: đây là **SignalStore**, không phải một reducer slice của `@ngrx/store`.

### 17.2. Thay nguyên snapshot đúng thứ tự

```ts
it('setAllEntities thay snapshot và giữ ID không trùng', () => {
  store.replaceAll(W1_ITEMS);

  expect(store.ids()).toEqual(['CAM-A', 'LENS-B']);
  expect(store.entities().map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);
  expect(store.entityMap()['CAM-A']).toEqual(CAMERA_A);

  // Một snapshot khác thiếu LENS-B sẽ loại ID đó.
  store.replaceAll([CAMERA_A]);

  expect(store.ids()).toEqual(['CAM-A']);
  expect(store.entityMap()['LENS-B']).toBeUndefined();
});
```

Test này chứng minh `setAllEntities` là **replace-all**, không phải “nối vào”. Với pagination cần cache nhiều page, không được tái dùng method này thiếu suy nghĩ.

### 17.3. Thêm entity mới và cập nhật một ID

```ts
it('add một entity, update CAM-A không sửa fixture gốc', () => {
  store.replaceAll([CAMERA_A]);
  store.addOne(LENS_B);

  expect(store.ids()).toEqual(['CAM-A', 'LENS-B']);

  store.markRented('CAM-A');

  expect(store.entityMap()['CAM-A'].availability)
    .toBe('rented');
  expect(store.entityMap()['LENS-B'].availability)
    .toBe('rented');

  // Fixture đầu vào không bị mutate.
  expect(CAMERA_A.availability).toBe('available');
  expect(W1_ITEMS[0].availability).toBe('available');
});
```

LENS-B vốn đã `rented` trong fixture, nên test có thể kiểm tra **một bản ghi khác không bị sửa** bằng cách assert thêm tên/giá:

```ts
expect(store.entityMap()['LENS-B'].name).toBe('Ống kính B');
expect(store.entityMap()['LENS-B'].pricePerDayVnd)
  .toBe(180_000);
```

Đừng dựa vào việc `updateEntity` tự validate quy tắc backend. Ở đây method tên `markRented` là **mô phỏng outcome đã được chấp nhận**; không phải button client được phép thay tồn kho bất chấp kết quả server.

### 17.4. Remove theo ID và clear toàn bộ collection

```ts
it('removeOne chỉ xóa một ID; clearAll xóa hết', () => {
  store.replaceAll(W1_ITEMS);

  store.removeOne('CAM-A');

  expect(store.ids()).toEqual(['LENS-B']);
  expect(store.entityMap()['CAM-A']).toBeUndefined();

  store.clearAll();

  expect(store.ids()).toEqual([]);
  expect(store.entities()).toEqual([]);
});
```

**Lưu ý:** `clearAll()` ở store đơn giản mục 6 chỉ xóa entity collection, **chưa reset `selectedId`, filter hoặc workspaceId**. Vì vậy nó không nên được quảng bá thành lệnh logout hoàn chỉnh. `RentalEquipmentStore.loadWorkspace(null)` ở mục 10 thể hiện reset đồng bộ nhiều phần state hơn.

### 17.5. Unknown ID và duplicate ID

```ts
it('không tự tạo entity khi update một ID vắng mặt', () => {
  store.replaceAll([CAMERA_A]);

  store.markRented('NOT-EXIST');

  expect(store.ids()).toEqual(['CAM-A']);
  expect(store.entityMap()['NOT-EXIST']).toBeUndefined();
});
```

Với duplicate ID, thay vì đoán helper `addEntity` sẽ upsert, hãy thiết kế public method có guard:

```ts
// Sketch mở rộng trong withMethods:
addIfNew(item: Equipment): void {
  if (store.entityMap()[item.id]) {
    return; // Hoặc phát domain conflict rõ ràng.
  }
  patchState(store, addEntity(item));
}
```

Ở production, việc có ID duplicate có thể là lỗi dữ liệu nghiêm trọng; cần log/validation tại owner và kiểm thử theo chính sách (ignore, reject, update rõ ràng). Đừng coi “UI vẫn render” là đủ.

### 17.6. Cập nhật theo ID không tương đương cập nhật mọi view

```ts
it('entity map và entities đều phản ánh update', () => {
  store.replaceAll(W1_ITEMS);
  store.markRented('CAM-A');

  expect(store.entityMap()['CAM-A'].availability)
    .toBe('rented');

  const byId = store.entities().find(x => x.id === 'CAM-A');
  expect(byId?.availability).toBe('rented');
});
```

Không cần lưu thêm một mảng `visibleCopy` để đồng bộ manual sau update. `entities()` thuộc hệ thống derived reads của entity extension.

## 18. Test derived Signals của store tích hợp

Các test tiếp theo dùng **`RentalEquipmentStore` từ mục 10**. Để tránh gọi HTTP thật, provide một `EquipmentApi` spy trả Observable với dữ liệu cố định.

### 18.1. Dựng store với API giả

```ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

describe('RentalEquipmentStore derived state', () => {
  let store: InstanceType<typeof RentalEquipmentStore>;
  let api: jasmine.SpyObj<EquipmentApi>;

  beforeEach(() => {
    api = jasmine.createSpyObj<EquipmentApi>(
      'EquipmentApi',
      ['listWorkspace'],
    );

    api.listWorkspace.and.callFake(workspaceId =>
      of(workspaceId === 'W1'
        ? W1_ITEMS
        : [LIGHT_C]),
    );

    TestBed.configureTestingModule({
      providers: [
        RentalEquipmentStore,
        { provide: EquipmentApi, useValue: api },
      ],
    });

    store = TestBed.inject(RentalEquipmentStore);
  });

  // Các test 18.2–18.6 dùng khung này.
});
```

`of(...)` phát đồng bộ và complete. `rxMethod` nhận input và chạy pipeline của store; do đó test có thể xác nhận Signal ngay sau `store.loadWorkspace('W1')`. Đây chỉ là fake API để test Signal state; kiểm tra URL/header/HTTP cancellation thật sẽ nằm ở mục 19.

### 18.2. Filter trạng thái và query hoạt động trên cùng collection

```ts
it('visibleEquipments lọc trạng thái + search ở W1', () => {
  store.loadWorkspace('W1');

  expect(store.entities().map(x => x.id))
    .toEqual(['CAM-A', 'LENS-B']);

  store.setFilter({
    search: '  MÁY  ',
    availability: 'available',
  });

  expect(store.visibleEquipments().map(x => x.id))
    .toEqual(['CAM-A']);

  // Filter chỉ đổi derived output, không xóa entity gốc.
  expect(store.ids()).toEqual(['CAM-A', 'LENS-B']);
});
```

Nếu UX cần tìm bỏ dấu hoặc fuzzy search, `toLocaleLowerCase('vi')` chưa thực hiện đủ. Không sửa expected text test để ngầm biến lowercase thành full-text search.

### 18.3. Selected entity không phải bản copy writable

```ts
it('selectedEquipment cập nhật theo ID khi entity đổi', () => {
  store.loadWorkspace('W1');
  store.selectEquipment('CAM-A');

  expect(store.selectedEquipment()?.name).toBe('Máy ảnh A');
  expect(store.selectedEquipment()?.availability)
    .toBe('available');

  store.availabilityConfirmed('CAM-A', 'rented');

  expect(store.selectedEquipment()?.availability)
    .toBe('rented');

  // Không mutate fixture gốc.
  expect(CAMERA_A.availability).toBe('available');
});
```

Đây là lợi ích của giữ `selectedId` rồi derive từ `entityMap`. Nếu chỉ giữ một object `selectedEquipment` đã copy khi người dùng chọn, nó có thể bị stale khi entity đổi.

### 18.4. ID không tồn tại không làm vỡ UI

```ts
it('chọn một ID không có trong map cho kết quả null', () => {
  store.loadWorkspace('W1');

  store.selectEquipment('UNKNOWN');

  expect(store.selectedId()).toBeNull();
  expect(store.selectedEquipment()).toBeNull();
});

it('remove selected entity tự xóa selection', () => {
  store.loadWorkspace('W1');
  store.selectEquipment('CAM-A');

  store.removalConfirmed('CAM-A');

  expect(store.entityMap()['CAM-A']).toBeUndefined();
  expect(store.selectedId()).toBeNull();
  expect(store.selectedEquipment()).toBeNull();
});
```

Business policy có thể muốn giữ một ID không tìm được để hiển thị “đang tải chi tiết” nếu entity chưa hydrate. Ví dụ này chọn policy khác: selection chỉ hợp lệ khi ID **hiện có** trong collection. Quan trọng là thiết kế và test policy, không mặc định mọi ứng dụng giống nhau.

### 18.5. Đổi workspace không dùng dữ liệu W1

```ts
it('W2 chỉ có LIGHT-C, không giữ CAM-A của W1', () => {
  store.loadWorkspace('W1');
  store.selectEquipment('CAM-A');

  store.loadWorkspace('W2');

  expect(store.workspaceId()).toBe('W2');
  expect(store.ids()).toEqual(['LIGHT-C']);
  expect(store.entityMap()['CAM-A']).toBeUndefined();
  expect(store.selectedEquipment()).toBeNull();
  expect(store.visibleEquipments().map(x => x.id))
    .toEqual(['LIGHT-C']);
});
```

Test này kiểm tra reset theo scope và bảo đảm không mượn list W1 ở màn hình W2. Tuy nhiên, server vẫn phải kiểm tra quyền truy cập thiết bị tại nguồn; client filter không thay authorization.

### 18.6. Tăng epoch sau mỗi load/reset

```ts
it('loadEpoch tăng và reset không mở HTTP mới', () => {
  store.loadWorkspace('W1');
  const epoch1 = store.loadEpoch();

  store.loadWorkspace(null);

  expect(store.loadEpoch()).toBe(epoch1 + 1);
  expect(store.workspaceId()).toBe('');
  expect(store.ids()).toEqual([]);
  expect(store.loading()).toBeFalse();

  expect(api.listWorkspace).toHaveBeenCalledTimes(1);
});
```

`loadEpoch` ở đây là một correlation marker, không phải server-side version hoặc token bảo mật. Khi app muốn giấu nó khỏi consumer, giữ store nội bộ và công khai facade/view model tương ứng.

## 19. Test HTTP thật ở Angular testing backend

Những test này dùng `HttpTestingController` để chứng minh URL, params, số request và **hủy subscription GET**. Không có backend thực.

### 19.1. Khung TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('RentalEquipmentStore HTTP lifecycle', () => {
  let store: InstanceType<typeof RentalEquipmentStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        RentalEquipmentStore,
      ],
    });

    store = TestBed.inject(RentalEquipmentStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify();
  });

  function expectWorkspace(id: string) {
    return http.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/equipments' &&
      request.params.get('workspaceId') === id,
    );
  }

  // 19.2–19.5 dùng chung khung này.
});
```

`provideHttpClient()` đặt **trước** `provideHttpClientTesting()` để testing backend thay thế transport. Nếu app dùng interceptor, test cần cung cấp và kiểm tra chính sách header/params tương ứng.

### 19.2. Full snapshot GET nạp entities đúng

```ts
it('GET W1 tải full collection và kết thúc loading', () => {
  store.loadWorkspace('W1');

  expect(store.loading()).toBeTrue();
  expect(store.ids()).toEqual([]);

  const request = expectWorkspace('W1');
  request.flush(W1_ITEMS);

  expect(store.loading()).toBeFalse();
  expect(store.errorMessage()).toBeNull();
  expect(store.ids()).toEqual(['CAM-A', 'LENS-B']);
});
```

Đọc Signal `ids`/`entities` không tạo HTTP mới; GET phát sinh từ **command `loadWorkspace`**.

### 19.3. Chuyển W2 hủy GET W1 đang chờ

```ts
it('load W2 hủy W1 và chỉ ghi dữ liệu W2', () => {
  store.loadWorkspace('W1');

  const requestA = expectWorkspace('W1');
  expect(requestA.cancelled).toBeFalse();

  store.loadWorkspace('W2');

  expect(requestA.cancelled).toBeTrue();
  expect(store.workspaceId()).toBe('W2');
  expect(store.ids()).toEqual([]);

  const requestB = expectWorkspace('W2');

  // Ngay cả nếu response chứa một entity khác scope
  // (server không nên làm vậy), VM chỉ nạp W2.
  requestB.flush([LIGHT_C, CAMERA_A]);

  expect(store.ids()).toEqual(['LIGHT-C']);
  expect(store.entityMap()['CAM-A']).toBeUndefined();
});
```

`TestRequest.cancelled` kiểm tra client unsubscribe. Không gọi `requestA.flush(...)` sau cancel để “giả lập response về muộn”; testing backend có thể không cho flush request đã cancelled. `loadEpoch` guard thuộc logic store và cần test riêng nếu adapter có thể phát callback ngoài cơ chế HttpClient.

### 19.4. Reset giữa lúc loading hủy GET và xóa cache

```ts
it('loadWorkspace(null) hủy GET đang chờ', () => {
  store.loadWorkspace('W1');
  const request = expectWorkspace('W1');

  store.loadWorkspace(null);

  expect(request.cancelled).toBeTrue();
  expect(store.workspaceId()).toBe('');
  expect(store.ids()).toEqual([]);
  expect(store.loading()).toBeFalse();

  http.expectNone(req => req.url === '/api/equipments');
});
```

Tương tự, khi route/component scope bị destroy, owner của `rxMethod` cần dọn subscription đúng lifecycle. Với store `providedIn:'root'`, **destroy component không đồng nghĩa destroy root store**; cần reset/cancel khi session đổi hoặc cung cấp store theo scope phù hợp.

### 19.5. HTTP lỗi không làm mất khả năng load tiếp

```ts
it('GET 503 báo lỗi, lần load sau vẫn hoạt động', () => {
  store.loadWorkspace('W1');

  expectWorkspace('W1').flush(
    { message: 'Temporary unavailable' },
    { status: 503, statusText: 'Service Unavailable' },
  );

  expect(store.loading()).toBeFalse();
  expect(store.errorMessage())
    .toBe('Không tải được danh mục.');

  store.loadWorkspace('W1');

  expectWorkspace('W1').flush(W1_ITEMS);

  expect(store.loading()).toBeFalse();
  expect(store.errorMessage()).toBeNull();
  expect(store.ids()).toEqual(['CAM-A', 'LENS-B']);
});
```

`catchError` ở bên trong request-specific `switchMap` biến lỗi thành state và trả `EMPTY` cho inner hiện hành; nó không hoàn tất phương thức load lâu dài. Nếu đặt catchError bên ngoài toàn bộ pipeline sai cách, lần load tiếp theo có thể không được xử lý.

## 20. Test scope và dữ liệu bất đồng bộ: khi nào cùng ID vẫn không phải cùng phiên?

Một response cũ có thể gây lỗi nghiêm trọng nếu chỉ so `workspaceId`. Ví dụ:

```text
t0  Session A mở workspace W1; GET A pending.
t1  User logout -> reset collection.
t2  Session B đăng nhập, cũng mở workspace W1; GET B pending.
t3  Response A tới muộn qua adapter không hỗ trợ cancel đúng.
t4  Nếu chỉ so workspaceId === 'W1':
    response A có thể ghi dữ liệu cũ vào session B.
```

**Chính sách ở store tích hợp:**

- `loadEpoch` tăng ở t0, t1, t2.
- Khi GET bắt đầu, capture `expectedEpoch`.
- Trước khi patch, kiểm tra `store.loadEpoch()===expectedEpoch` và scope.
- `switchMap` unsubscribe GET cũ; epoch guard bảo vệ bổ sung cho nguồn có callback/outcome ngoài HttpClient.

### 20.1. Đừng tự coi epoch là server authorization

`loadEpoch` được tạo trong RAM ở client. Nó không biết user có quyền đọc entity hay không và không ngăn client bị sửa. Backend vẫn phải xác nhận phiên đăng nhập và quyền với workspace W1, bất kể request ID giống hay khác.

### 20.2. Khi cần test outcome trễ ngoài HttpClient

`HttpTestingController` thường đánh dấu request đã hủy là `cancelled` và không cho flush lại. Nếu muốn chứng minh guard độc lập với cancellation, tách hàm commit thành một quyết định có thể test thuần:

```ts
type LoadContext = Readonly<{
  workspaceId: string;
  epoch: number;
}>;

export function belongsToCurrentLoad(
  current: LoadContext,
  result: LoadContext,
): boolean {
  return current.workspaceId === result.workspaceId &&
    current.epoch === result.epoch;
}

it('cùng workspace nhưng epoch cũ vẫn bị loại', () => {
  expect(belongsToCurrentLoad(
    { workspaceId: 'W1', epoch: 3 },
    { workspaceId: 'W1', epoch: 1 },
  )).toBeFalse();

  expect(belongsToCurrentLoad(
    { workspaceId: 'W1', epoch: 3 },
    { workspaceId: 'W1', epoch: 3 },
  )).toBeTrue();
});
```

Hàm thuần này mô tả **cùng guard** mà store đang dùng, nhưng không tự thay test HTTP. Nếu đổi code production sang dùng helper này, có thể tái sử dụng nó trong `tap` trước khi patch thay vì viết điều kiện lặp.

### 20.3. Teardown theo owner thực tế

Khi store là root service:

- Hủy component không nhất thiết hủy store.
- Những Signals/commands công khai vẫn sống trong root injector.
- Scope reset khi logout/workspace đổi phải được owner kích hoạt.
- Nếu app dùng SSR, mỗi request server cần dependency injector/state isolation phù hợp; không giữ user state trong biến module toàn cục giữa các request.

Khi store được provide ở route/component:

- Mỗi injector có thể có **store instance riêng**, với collection riêng.
- `rxMethod` gắn với lifecycle store, nhưng việc route reuse có thể kéo dài vòng đời hơn mong đợi.
- Đừng đăng ký cùng một state owner ở nhiều cấp injector nếu muốn tất cả component cùng xem một collection.

Trong cả hai trường hợp, client cancellation của POST hoặc việc destroy route **không chứng minh một lệnh ghi backend đã hoàn tác**.

## 21. Những anti-pattern và cách sửa

| Anti-pattern | Hệ quả | Cách tiếp cận phù hợp |
| --- | --- | --- |
| Dùng `withEntities` cho mọi danh sách tĩnh | Overhead khái niệm/API/test | Bắt đầu bằng mảng Signal |
| Lưu `entities` và một writable `itemsCopy` giống hệt | Hai nguồn sự thật | Dùng `entities()`/`computed` |
| Mutate `entityMap()[id]` | Reactive consumer có thể không thấy thay đổi | `patchState` + `updateEntity` |
| Mutate `entities().sort(...)` | Thứ tự source bị phá | `[...entities()].sort(...)` |
| Gọi `addEntity` để giả định upsert | Trùng ID/semantics mơ hồ | Dùng update/upsert có chủ đích |
| Gọi `setAllEntities(page2)` khi cần giữ page1 | Mất dữ liệu đã cache | Thiết kế merge/page cache |
| Coi `ids().length` là tổng kết quả toàn server | Sai với pagination | Có `totalCountFromServer` riêng |
| Chỉ giữ `selectedEquipment` writable object | Có thể stale khi entity update | Giữ `selectedId`, derive từ map |
| Dùng tên hiển thị làm ID | Trùng/đổi tên làm mất identity | ID backend ổn định |
| Gộp nhiều tenant cùng key `id` | Trùng entity/rò dữ liệu | Partition collection hoặc composite key |
| Đổi scope nhưng giữ GET cũ | Outcome cũ ghi vào state mới | `switchMap` + scope/epoch guard |
| Chỉ so workspace ID khi đổi session | Same workspace khác session vẫn có race | Generation/owner/session invalidation |
| Catch lỗi ngoài cả pipeline mà làm stream complete | Không load lại được sau một lỗi | `catchError` trong inner request |
| Gọi load từ `computed`/template | Side effect phát theo lần đọc | Command `loadWorkspace` có owner |
| Tạo mới root store để “reset” component | Không kiểm soát provider ownership | Reset commands/lifecycle rõ |
| Dùng với entity để thay authorization | Dữ liệu trái quyền vẫn ở client | Backend authorization |
| Hiểu unsubscribe POST là rollback | Có thể tạo trùng đơn khi retry | Idempotency + reconciliation |
| Thử `flush` request đã cancel | Test không mô phỏng đúng transport | Test cancellation và guard riêng |
| Kỳ vọng `setAllEntities` tự merge query cache | Ghi đè trang/scope khác | Thiết kế cache key/query metadata |
| Expose updater kỹ thuật cho mọi UI | Consumer có thể phá invariant | Public facade/intents có guard |

### 21.1. Không coi normalized map là state được lưu bền vững

NgRx SignalStore mặc định sống trong bộ nhớ ứng dụng. F5/reload có thể mất collection, selected ID, filter và pending intent. Nếu cần phục hồi:

- Xác định dữ liệu nào được phép lưu local.
- Version/schema và migration rõ ràng.
- Partition/invalidate cache theo user/session.
- Không lưu token bí mật hoặc dữ liệu nhạy cảm trong storage không kiểm soát.
- Re-fetch/verify với backend trước khi hiển thị dữ liệu cần quyền.

### 21.2. Đánh giá chi phí trước khi dùng extension

Một checklist quyết định ngắn:

1. Có nhiều thao tác đọc/cập nhật theo **ID ổn định** không?
2. Có yêu cầu tránh viết `map/filter` CRUD lặp lại không?
3. Tập entity có được dùng chung qua nhiều màn hình không?
4. API gửi **delta** hay chỉ full list? Có event realtime không?
5. Scope (user/workspace/query/page) đã được xác định chưa?
6. Đội có thể viết test cho replace, update, remove, unknown ID và race không?

Nếu đa số câu trả lời là “không”, giữ mảng Signal có thể là cách thiết kế tốt hơn. “Phù hợp khi cần” là **một quyết định kiến trúc**, không phải lời kêu gọi dùng tất cả extension.

## 22. Lộ trình chuyển từ mảng Signal sang entity extension

Không nên thay mọi component và API cùng lúc. Một kế hoạch di chuyển có thể làm theo các bước:

1. **Ghi nhận public contract hiện tại.** Component cần `items`, `selected`, `loading`, `setFilter`, `refresh` nào?
2. **Chốt ID và scope.** Mỗi Equipment có ID unique trong collection; quyết định một workspace hiện hành hay multi-workspace cache.
3. **Thay state nội bộ bằng `withEntities`.** Giữ public method/VM như cũ nếu được.
4. **Chuyển CRUD sang helpers.** `replaceAll` dùng cho full snapshot, `updateEntity` cho delta đã xác minh.
5. **Đưa selected object thành selected ID.** Derived selected entity từ `entityMap()`.
6. **Chuyển filter/sort sang `withComputed`.** Tránh duy trì mảng writable song song.
7. **Giữ HTTP ở một owner.** Dùng `rxMethod` hoặc service/facade rõ, `catchError` và cancellation policy.
8. **Thêm tests trước khi xóa code cũ.** Test snapshot, selection, filter, race và lỗi HTTP.
9. **Đo lại hiệu năng.** Xác nhận lợi ích thực tế; không chỉ dựa vào trực giác rằng dictionary luôn nhanh.
10. **Chặn deep imports.** Nếu extension được dùng nội bộ feature, ngoài feature chỉ nên thấy public view model và intents đã cam kết.

### 22.1. Một phép kiểm tra kiến trúc sau migration

Giả sử ban đầu component dùng:

```ts
// Public API cũ:
catalog.items();
catalog.selectEquipment(id);
catalog.refresh();
```

Sau migration, component vẫn nên có thể nhận **cùng dạng dữ liệu và commands**, dù bên trong đã chuyển từ array Signal sang `withEntities`. Nếu component ngoài feature phải biết `entityMap`, `ids` và cách patch từng ID mới dùng được, migration đã làm rò chi tiết implementation.

### 22.2. Khi nào không nên migrate?

- Một danh sách chỉ sống trong dialog và được đọc một lần.
- Không có update/delete riêng từng entity.
- Không có consumer theo ID hoặc nhu cầu cache.
- Vấn đề thực tế là HTTP chậm/UX trễ chứ không phải cấu trúc state.
- Chưa rõ scope tenant/query, khiến normalization làm phức tạp rủi ro stale data.

Khi đó nên cải thiện loading/error/cancellation ở thiết kế mảng hiện tại trước. Không thay cấu trúc chỉ vì thấy nhiều ví dụ SignalStore dùng entity extension.

## 23. Bài thực hành: lựa chọn cấu trúc state và kiểm thử collection

Sử dụng những fixture **CAMERA_A**, **LENS_B**, **LIGHT_C** của mục 3. Giá mỗi ngày: CAM-A = **350.000 VND**, LENS-B = **180.000 VND**, LIGHT-C = **90.000 VND**. W1 chứa CAM-A/LENS-B, W2 chứa LIGHT-C.

### 23.1. Kịch bản và kỳ vọng

| Mốc | Tác vụ | Kỳ vọng |
| --- | --- | --- |
| `T0` | Chưa load | `ids=[]`, loading false, selection null |
| `T1` | `loadWorkspace('W1')` | Loading true, collection cũ được xóa |
| `T2` | GET W1 trả CAM-A/LENS-B | `ids=['CAM-A','LENS-B']`, loading false |
| `T3` | `selectEquipment('CAM-A')` | selected là CAMERA_A |
| `T4` | `availabilityConfirmed('CAM-A','rented')` | selected cập nhật rented, fixture CAMERA_A vẫn available |
| `T5` | Filter `availability:'available'` | CAM-A bị ẩn, nhưng vẫn tồn tại trong `entityMap` |
| `T6` | Filter `availability:'all', search:'ống'` | Chỉ LENS-B phù hợp trong W1 |
| `T7` | `loadWorkspace('W2')` khi W1 không có GET pending | Selection null, collection W1 bị xóa; GET W2 |
| `T8` | GET W2 trả LIGHT-C | Chỉ LIGHT-C; CAM-A/LENS-B không có trong map |
| `T9` | `loadWorkspace('W1')` mở GET A rồi lập tức `loadWorkspace('W2')` mở GET B | A cancelled, B là request hiện hành |
| `T10` | GET B trả LIGHT-C | Chỉ LIGHT-C, không nhận dữ liệu của A |
| `T11` | `loadWorkspace(null)` | Hủy pending GET, reset collection/scope/loading |
| `T12` | Lại load W1, HTTP lỗi 503 | Error hiển thị, loading false, lần tải sau vẫn được phép |

Các mốc là **logic stages**, không gộp kết quả của những test độc lập. Để test T9–T10, dựng fixture mới, không dùng thứ tự những `it(...)` khác. Khi `T5` filter chỉ ẩn CAM-A; entity map vẫn chứa CAM-A. Khi `T7` đổi workspace, policy của ví dụ là clear collection nên không còn CAM-A.

### 23.2. Nhiệm vụ thực hành

1. Viết hai phiên bản: `signal<readonly Equipment[]>` và `withEntities<Equipment>()`. Nêu API và test phải có của mỗi phiên bản.
2. Dùng `setAllEntities` nạp W1, xác nhận thứ tự `ids` và dữ liệu map.
3. Dùng `updateEntity` đổi CAM-A thành rented, xác nhận không mutate fixture gốc.
4. Dùng `removeEntity` xóa CAM-A và không để selected ID trỏ vào bản ghi đã mất.
5. Viết `withComputed` cho filtered list, selected entity, total count.
6. Chứng minh filter chỉ thay kết quả dẫn xuất, không xóa IDs/entity map.
7. Viết `rxMethod` dùng `switchMap` và `catchError` trong inner cho full-list GET.
8. Viết Angular test chứng minh GET A cancelled khi load W2, không `flush` A sau cancel.
9. Dùng pure guard với epoch để kiểm tra callback W1 phiên cũ không được chấp nhận sau reset và load lại cùng workspace.
10. Test GET 503, rồi load lại thành công; chứng minh pipeline còn sống.
11. Mô tả vì sao `setAllEntities(page2)` sẽ làm mất page1 nếu cần cache hai trang.
12. Thiết kế chính sách nếu Equipment có `sku` thay vì `id`; chỉ dùng API custom ID khi đã xác minh đúng version thư viện.
13. Nêu cách mở rộng sang Manufacturer entities mà không trùng ID hoặc lưu hai bản copy manufacturer.
14. Giải thích tại sao `withEntities` không thay backend validation/authorization và idempotency của lệnh tạo đơn thuê.
15. Viết một bảng quyết định cho ba use cases: dropdown 5 mục, danh mục CRUD realtime, bảng kết quả chỉ xem một page.

### 23.3. Gợi ý tự đối chiếu

- **Dropdown 5 mục**: một mảng Signal thường là đủ.
- **Danh mục CRUD theo ID**: `withEntities` giúp đọc và cập nhật có chủ đích.
- **Bảng chỉ xem một page**: mảng hoặc `setAllEntities` cho page hiện hành đều có thể hợp lý, miễn nêu rõ policy.
- `T2`: CAM-A và LENS-B đúng W1, không có LIGHT-C.
- `T4`: selected derived entity phản ánh `rented`, còn CAMERA_A fixture không bị mutate.
- `T5`: availability filter ẩn CAM-A nhưng `entityMap()['CAM-A']` vẫn có entity.
- `T6`: tìm `'ống'` trong W1 chỉ thấy LENS-B.
- `T7–T8`: đổi W2 xóa collection W1, selection thành null và chỉ còn LIGHT-C.
- `T9–T10`: GET A cancelled; B trả dữ liệu W2 và thắng. Test cancellation phía client khác test stale event guard.
- `T11`: reset qua null không mở GET mới và ngắt GET hiện hành.
- `T12`: lỗi 503 được catch bên trong request, lần load sau còn hoạt động.
- Việc client gửi `Idempotency-Key` cho một POST không đủ chứng minh server không tạo trùng; phải có contract test phía backend.
- Muốn nhiều workspace/page cached cùng lúc, phải thêm query/scope metadata; entity extension không tự quản lý các quan hệ này.

## 24. Checklist review trước khi áp dụng entity extension

- [ ] Đã chứng minh mảng Signal thuần không còn phù hợp với nhu cầu hiện tại.
- [ ] Collection có ID ổn định và uniqueness policy được định nghĩa.
- [ ] Quyền sở hữu state rõ: component, route, feature hay root/session.
- [ ] Dùng `withEntities` cho collection đúng type, không gom các entity khác loại chung key.
- [ ] Đọc `ids()/entityMap()/entities()` đúng mục đích, không mutate trực tiếp.
- [ ] Dùng `patchState` + entity helpers thay vì thao tác dictionary thủ công.
- [ ] Phân biệt `setAllEntities` cho full snapshot với update/merge một phần.
- [ ] Trùng ID, unknown ID và xóa entity được xử lý có chủ đích.
- [ ] Selected entity được derive từ selected ID, tránh writable copy stale.
- [ ] Filter/sort/row VM là computed state thuần, không gọi HTTP trong computed.
- [ ] Sort trên bản sao, không mutate array source của Signal.
- [ ] Cache scope/user/workspace/page/query được xác định rõ.
- [ ] Đổi scope reset/partition đúng; không mượn data của tenant trước.
- [ ] Bất đồng bộ có owner, cancellation policy và guard outcome lỗi thời.
- [ ] `catchError` đặt đúng inner, lần gọi load sau vẫn hoạt động.
- [ ] Reset/logout có lệnh chủ động hủy/ẩn dữ liệu cũ.
- [ ] Lệnh ghi backend không bị coi là rollback vì client unsubscribe.
- [ ] Không nhầm local optimistic patch với xác nhận thành công từ server.
- [ ] Có TestBed tests cho full snapshot, CRUD, selection, filtering và lỗi HTTP.
- [ ] Có test request cancellation và scope mismatch, không flush request cancelled.
- [ ] API public chỉ expose những intents/VM cần thiết, không bắt consumer biết entity normalization.
- [ ] Named collection/custom ID chỉ được sử dụng khi đúng nhu cầu và API version.
- [ ] Dữ liệu API được validate và backend vẫn chịu trách nhiệm authorization.
- [ ] Đã đo performance và chi phí bảo trì, không chạy theo extension một cách máy móc.

**Ghi nhớ:** `withEntities` là công cụ quản lý **tập entity có ID** trong NgRx SignalStore, hữu ích khi cần lookup và cập nhật từng bản ghi. Nó không thay state modeling, query cache, HTTP orchestration hay backend authorization. Bắt đầu bằng một mảng Signal nếu bài toán đơn giản; khi nhu cầu CRUD theo ID tăng lên, dùng entity helpers để giữ `ids/entityMap/entities` nhất quán, dẫn xuất UI bằng `withComputed` và kiểm soát tải dữ liệu bằng `rxMethod` theo scope. Quyết định đúng không phải “dùng extension càng nhiều càng tốt”, mà là **chỉ thêm cấu trúc khi lợi ích về tính nhất quán, khả năng kiểm thử và bảo trì lớn hơn độ phức tạp nó mang đến**.



