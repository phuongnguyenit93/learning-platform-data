# Tách thứ tự hiển thị, bộ lọc và selection khỏi dữ liệu thực thể

> **Chương:** Entity state  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một màn hình quản lý thiết bị thuê hiển thị 200 thiết bị. Người dùng có thể lọc “Còn hàng”, gõ tên thiết bị, sắp xếp theo giá và chọn một thiết bị để xem chi tiết. Nếu mỗi thao tác lại ghi danh sách đã lọc/sắp xếp vào chính dữ liệu thực thể, ứng dụng có thể mất thiết bị khỏi Store, làm thay đổi thứ tự dùng chung cho màn hình khác hoặc giữ một object đang chọn đã lỗi thời sau khi cập nhật từ API.

**Nguyên tắc trọng tâm:** trong NgRx Entity, **entity data** và **view state** có trách nhiệm khác nhau. `ids`/`entities` mô tả tập dữ liệu thực thể đang được quản lý; `filter` và `sort` mô tả **cách nhìn** tập dữ liệu ấy; `selectedId` mô tả **đối tượng được chọn**, không phải bản sao của đối tượng. Từ các dữ kiện nguồn này, selector thuần tạo danh sách hiển thị, dữ liệu chi tiết được chọn và các con số tổng hợp. Khi dữ liệu thực thể đổi, các view tự dẫn xuất lại mà không cần đồng bộ thủ công.

Bài học xây dựng một feature thiết bị thuê với `@ngrx/entity`, reducer, selectors, Angular `selectSignal()`, RxJS Effects và kiểm thử. Ta cũng phân biệt trường hợp **sắp xếp/lọc hoàn toàn ở client** với **lọc/phân trang do server thực hiện**: không thể coi một trang dữ liệu đã tải là toàn bộ danh mục.

## 1. Vấn đề: ba loại state không nên trộn làm một

Giả sử API trả:

```json
[
  {
    "id": "EQ-10",
    "name": "Máy ảnh",
    "category": "camera",
    "dailyRateVnd": 180000,
    "availability": "available"
  },
  {
    "id": "EQ-20",
    "name": "Máy chiếu",
    "category": "projector",
    "dailyRateVnd": 120000,
    "availability": "rented"
  },
  {
    "id": "EQ-30",
    "name": "Máy ảnh chuyên dụng",
    "category": "camera",
    "dailyRateVnd": 350000,
    "availability": "available"
  }
]
```

Người dùng lọc `availability=available` và sắp xếp giá tăng dần. Danh sách hiển thị sẽ là `EQ-10` rồi `EQ-30`; `EQ-20` **vẫn tồn tại trong Store**. Nếu người dùng chọn `EQ-30` rồi một request cập nhật giá của EQ-30 thành công, vùng chi tiết phải đọc **bản thực thể mới**, không giữ object đã sao chép từ thời điểm click.

| Loại state | Dữ kiện ví dụ | Ai có thể thay đổi? | Có nên lưu bản sao? |
| --- | --- | --- | --- |
| **Entity data** | Thiết bị EQ-10 có giá 180.000 VND/ngày | Action tải/cập nhật/xóa dữ liệu | Một nguồn chuẩn hóa theo ID |
| **Filter** | Chỉ hiện thiết bị còn hàng, tên có “máy ảnh” | Người dùng hoặc URL | Lưu tiêu chí, không lưu cả kết quả lọc |
| **Sort** | Giá tăng dần, tên tăng/giảm | Người dùng hoặc URL | Lưu lựa chọn sort, không sắp xếp trực tiếp `ids/entities` |
| **Selection** | Đang chọn `EQ-30` | Click/route/action xóa | Lưu ID, không giữ object nhân bản |
| **Derived view** | Danh sách đã lọc/sort, chi tiết đã chọn | Selector tính tự động | Thường không cần writable state riêng |
| **Async metadata** | Loading/error, request ID | HTTP lifecycle | Lưu vì không suy từ entity data |

```mermaid
flowchart LR
    HTTP[API / Effect] --> ACTION[Entity actions]
    ACTION --> RED[Reducer + Entity adapter]
    RED --> ENT[ids / entities]
    FILTER[Filter criteria] --> SEL[Selectors thuần]
    SORT[Sort criteria] --> SEL
    CHOSEN[selectedId] --> SEL2[Selected entity selector]
    ENT --> SEL
    ENT --> SEL2
    SEL --> LIST[Danh sách hiển thị]
    SEL2 --> DETAIL[Chi tiết đang chọn]
```

**Một thay đổi trong thực thể** như cập nhật giá EQ-30 chỉ làm thay đổi entity data. Selector nhìn các đầu vào hiện hành để xác định EQ-30 có còn khớp filter không, vị trí theo sort mới là gì và vùng chi tiết phải hiển thị thuộc tính nào.

## 2. Anti-pattern: lưu trùng mảng gốc, danh sách đã lọc và selected object

Một state ban đầu có thể trông tiện:

```ts
// Anti-pattern — ba nguồn có thể ghi chứa thông tin lặp nhau.
interface BadEquipmentState {
  allItems: Equipment[];
  filteredItems: Equipment[];
  sortedItems: Equipment[];
  selectedEquipment: Equipment | null;
}
```

Các vấn đề xuất hiện:

1. Khi `EQ-30` đổi giá, phải sửa ba mảng và `selectedEquipment`. Nếu sót một nơi, UI hiển thị các phiên bản khác nhau.
2. Khi đổi filter, reducer có thể vô tình **ghi đè mảng gốc** bằng mảng kết quả; sau đó không còn dữ liệu để bỏ lọc.
3. Khi sắp xếp bằng `sort()`, có thể mutate chính mảng được chia sẻ.
4. `selectedEquipment` là snapshot cũ, không nhất thiết còn đồng bộ với entity đã được cập nhật/xóa.
5. Mỗi bản sao tốn bộ nhớ, tạo nhiều nhánh update và tăng số test phải duy trì.

Ví dụ sai điển hình:

```ts
// Không nên: trực tiếp thay dữ liệu nguồn bằng kết quả view.
on(filterChanged, (state, { availability }) => ({
  ...state,
  items: state.items.filter(
    item => item.availability === availability
  )
}));

// Không nên: sort() sửa mảng gốc.
state.items.sort((a, b) => a.dailyRateVnd - b.dailyRateVnd);

// Không nên: chọn bằng cách chép nguyên object.
return { ...state, selectedEquipment: clickedEquipment };
```

**Thiết kế đúng:** filter và sort **không xóa, không đảo thứ tự của entity data**. Selection chỉ nắm giữ ID; selector tìm entity tương ứng khi cần.

## 3. Hiểu chính xác EntityState: `ids` và `entities`

NgRx Entity cung cấp `EntityState<T>` với hai cấu trúc chính:

```ts
// Hình dạng khái niệm, không phải định nghĩa thư viện đầy đủ.
interface EntityState<T> {
  ids: string[] | number[];
  entities: { [id: string]: T | undefined };
}
```

Với thiết bị của ví dụ:

```ts
const normalized = {
  ids: ['EQ-10', 'EQ-20', 'EQ-30'],
  entities: {
    'EQ-10': {
      id: 'EQ-10',
      name: 'Máy ảnh',
      category: 'camera',
      dailyRateVnd: 180000,
      availability: 'available'
    },
    'EQ-20': {
      id: 'EQ-20',
      name: 'Máy chiếu',
      category: 'projector',
      dailyRateVnd: 120000,
      availability: 'rented'
    },
    'EQ-30': {
      id: 'EQ-30',
      name: 'Máy ảnh chuyên dụng',
      category: 'camera',
      dailyRateVnd: 350000,
      availability: 'available'
    }
  }
};
```

- `entities[id]` hỗ trợ tra cứu theo ID, không phải duyệt lại toàn mảng để tìm một entity mỗi lần.
- `ids` xác định các entity đang nằm trong collection và thứ tự **nội bộ của collection**. Nó không đương nhiên là thứ tự user chọn để hiển thị.
- Các method của adapter như `addOne()`, `upsertMany()`, `updateOne()`, `removeOne()` và `setAll()` giúp cập nhật bất biến.
- `getSelectors()` cung cấp các selector tiện dụng như `selectIds`, `selectEntities`, `selectAll` và `selectTotal`.

**Điểm dễ nhầm:** `EntityState<T>` không tự hiểu query, bộ lọc UI, phân trang của backend, entity nào đang được chọn hoặc trạng thái loading. Những dữ kiện này phải được mô hình hóa ở nơi thích hợp, hoặc dẫn xuất từ state khác.

## 4. `sortComparer` của adapter không phải lúc nào cũng là thứ tự màn hình

`createEntityAdapter()` cho phép truyền `sortComparer`. Một comparer có thể giữ `ids` được sắp xếp theo một thứ tự **cố định** khi adapter cập nhật collection. Ví dụ:

```ts
import { createEntityAdapter } from '@ngrx/entity';

const globallySortedAdapter = createEntityAdapter<Equipment>({
  selectId: equipment => equipment.id,
  sortComparer: (a, b) => a.name.localeCompare(b.name, 'vi-VN')
});
```

Cách này hợp lý nếu **mọi consumer** của collection đều muốn **một thứ tự chuẩn duy nhất**, ví dụ theo thứ tự mã tài liệu cố định. Nhưng khi user có thể chọn:

- Giá tăng dần.
- Giá giảm dần.
- Tên A → Z.
- Tên Z → A.

…thì dùng một `sortComparer` cố định để đại diện cả bốn lựa chọn là không phù hợp. Sort do user chọn là **view state có thể thay đổi**, nên tốt hơn là để selector sắp xếp một **bản sao** của danh sách.

Trong ví dụ xuyên suốt, ta chủ động chọn:

```ts
export const equipmentAdapter = createEntityAdapter<Equipment>({
  selectId: equipment => equipment.id,
  sortComparer: false
});
```

`sortComparer: false` nghĩa là adapter **không tự duy trì thứ tự sort có comparer**; `ids` là thứ tự collection theo các thao tác cập nhật, **không phải một thứ tự UI được bảo đảm theo tên hay giá**. Selector ở phần 8 sẽ tự tạo thứ tự hiển thị.

| Cách tổ chức | Phù hợp | Cần tránh |
| --- | --- | --- |
| Adapter `sortComparer` cố định | Thứ tự chuẩn được toàn feature dùng chung | Dùng để đổi theo từng click/locale của user |
| `sortComparer: false` + selector sort | Nhiều cách xem cùng collection | Gọi `sort()` trực tiếp trên `selectAll` |
| Server sort + phân trang | Dataset lớn, server mới biết toàn bộ kết quả | Chỉ sort trang đã tải rồi tuyên bố đó là toàn bộ thứ tự |

Nếu ứng dụng cần cả thứ tự server và một thứ tự client phụ trợ, có thể lưu **danh sách ID theo query/page** riêng, không ép thứ tự hiển thị vào cấu trúc entity chuẩn hóa dùng chung.

## 5. Định nghĩa model dữ liệu và view state có kiểu

Ta định nghĩa các kiểu vừa đủ cho catalog thiết bị thuê:

```ts
// equipment.models.ts
export type Availability =
  | 'available'
  | 'rented'
  | 'maintenance';

export type AvailabilityFilter = 'all' | Availability;

export interface Equipment {
  readonly id: string;
  readonly name: string;
  readonly category: 'camera' | 'projector' | 'lighting';
  readonly dailyRateVnd: number;
  readonly availability: Availability;
}

export interface EquipmentFilter {
  readonly availability: AvailabilityFilter;
  readonly search: string;
}

export type EquipmentSortField = 'name' | 'dailyRateVnd';
export type SortDirection = 'asc' | 'desc';

export interface EquipmentSort {
  readonly field: EquipmentSortField;
  readonly direction: SortDirection;
}

export interface EquipmentViewState {
  readonly filter: EquipmentFilter;
  readonly sort: EquipmentSort;
  readonly selectedId: string | null;
}
```

Ba nhóm `filter`, `sort`, `selectedId` nằm trong `EquipmentViewState` vì chúng mô tả **cách người dùng xem collection**, không thuộc tính của từng `Equipment`.

Một entity không được có thuộc tính như `selected: true` chỉ vì người dùng click card. Nếu selection là state của một màn hình, việc gán cờ đó vào entity khiến các màn hình khác nhìn thấy một thuộc tính không thuộc thực thể.

### Giữ trạng thái bất đồng bộ độc lập

Ngoài view state, một màn hình có GET dữ liệu phải biết khi nào đang tải, tải thành công hoặc lỗi:

```ts
// equipment.state.ts
import { EntityState, createEntityAdapter } from '@ngrx/entity';
import {
  Equipment, EquipmentViewState
} from './equipment.models';

export type EquipmentLoadState =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly requestId: string }
  | { readonly kind: 'success'; readonly requestId: string }
  | {
      readonly kind: 'error';
      readonly requestId: string;
      readonly message: string;
    };

export interface EquipmentState extends EntityState<Equipment> {
  readonly view: EquipmentViewState;
  readonly load: EquipmentLoadState;
}

export const equipmentAdapter = createEntityAdapter<Equipment>({
  selectId: equipment => equipment.id,
  sortComparer: false
});

export const initialEquipmentState: EquipmentState =
  equipmentAdapter.getInitialState({
    view: {
      filter: { availability: 'all', search: '' },
      sort: { field: 'name', direction: 'asc' },
      selectedId: null
    },
    load: { kind: 'idle' }
  });
```

Đây vẫn là **một feature state** để mã minh họa dễ theo dõi, nhưng trách nhiệm đã được tách theo các trường. Trong hệ thống lớn, có thể đặt `view` ở một feature/component Store khác hoặc để trạng thái filter/sort ở URL; việc tách ý nghĩa quan trọng hơn việc dùng đúng số lượng reducers.

**Dữ kiện nguồn so với giá trị dẫn xuất:** `selectedId` là lựa chọn của user nên được lưu khi cần; `selectedEquipment` chỉ là kết quả `entities[selectedId]`, vì vậy không cần lưu thêm. `visibleEquipmentIds` có thể dẫn xuất từ entities/filter/sort khi collection đã có đủ dữ liệu; không cần là writable state độc lập.

## 6. Các action: cập nhật dữ liệu và cập nhật view là hai sự kiện khác nhau

Đặt tên action theo nguồn và ý nghĩa:

```ts
// equipment.actions.ts
import { createAction, props } from '@ngrx/store';
import {
  Equipment, EquipmentFilter, EquipmentSort
} from './equipment.models';

// Dữ liệu thực thể đến từ API.
export const equipmentLoadRequested = createAction(
  '[Equipment Page] Load Requested',
  props<{ requestId: string }>()
);

export const equipmentLoadSucceeded = createAction(
  '[Equipment API] Load Succeeded',
  props<{
    requestId: string;
    items: readonly Equipment[];
  }>()
);

export const equipmentLoadFailed = createAction(
  '[Equipment API] Load Failed',
  props<{
    requestId: string;
    message: string;
  }>()
);

export const equipmentUpdated = createAction(
  '[Equipment API] Updated',
  props<{ equipment: Equipment }>()
);

export const equipmentRemoved = createAction(
  '[Equipment API] Removed',
  props<{ id: string }>()
);

// Ý định hiển thị của người dùng.
export const equipmentFilterChanged = createAction(
  '[Equipment Page] Filter Changed',
  props<{ filter: EquipmentFilter }>()
);

export const equipmentSortChanged = createAction(
  '[Equipment Page] Sort Changed',
  props<{ sort: EquipmentSort }>()
);

export const equipmentSelectionChanged = createAction(
  '[Equipment Page] Selection Changed',
  props<{ id: string | null }>()
);
```

Vì hai nhóm action phục vụ mục đích khác nhau, chúng có các đặc điểm khác nhau:

| Action | Phần state được đổi | Không cần đổi |
| --- | --- | --- |
| `equipmentLoadSucceeded` | `ids/entities` và load metadata | Filter/sort lựa chọn của user |
| `equipmentUpdated` | Dữ liệu entity theo ID | Selected ID và filter/sort |
| `equipmentRemoved` | Xóa entity; dọn selected ID nếu trùng | Các tiêu chí sort/filter |
| `equipmentFilterChanged` | `view.filter` | `ids/entities` |
| `equipmentSortChanged` | `view.sort` | `ids/entities` |
| `equipmentSelectionChanged` | `view.selectedId` | Toàn bộ entity data |

Nếu action `equipmentFilterChanged` làm thay đổi `entities`, đó là dấu hiệu đang **lọc dữ liệu gốc thay vì lọc góc nhìn** (ngoại lệ: filter được gửi lên backend và yêu cầu load một dataset khác; trường hợp đó cần model state/request riêng, xem phần 12).

## 7. Reducer: Entity adapter xử lý collection, view actions chỉ đổi view

Ví dụ reducer hoàn chỉnh:

```ts
// equipment.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  equipmentAdapter, initialEquipmentState
} from './equipment.state';
import {
  equipmentLoadRequested, equipmentLoadSucceeded,
  equipmentLoadFailed, equipmentUpdated, equipmentRemoved,
  equipmentFilterChanged, equipmentSortChanged,
  equipmentSelectionChanged
} from './equipment.actions';

export const equipmentReducer = createReducer(
  initialEquipmentState,

  on(equipmentLoadRequested, (state, { requestId }) => ({
    ...state,
    load: { kind: 'loading' as const, requestId }
  })),

  on(equipmentLoadSucceeded, (state, { requestId, items }) => {
    if (state.load.kind !== 'loading' ||
        state.load.requestId !== requestId) {
      return state; // Không nhận kết quả request đã lỗi thời.
    }

    // Ở ví dụ này API trả *toàn bộ* catalog hiện hành.
    const next = equipmentAdapter.setAll(
      items.map(item => ({ ...item })),
      state
    );

    // Nếu selected ID không còn trong catalog mới, xóa selection.
    const selectedId = next.view.selectedId;
    const validSelectedId = selectedId !== null &&
      next.entities[selectedId] !== undefined
      ? selectedId
      : null;

    return {
      ...next,
      view: {
        ...next.view,
        selectedId: validSelectedId
      },
      load: { kind: 'success' as const, requestId }
    };
  }),

  on(equipmentLoadFailed, (state, { requestId, message }) => {
    if (state.load.kind !== 'loading' ||
        state.load.requestId !== requestId) {
      return state;
    }
    return {
      ...state,
      load: {
        kind: 'error' as const,
        requestId,
        message
      }
    };
  }),

  on(equipmentUpdated, (state, { equipment }) => {
    // Upsert chỉ khi API đã xác nhận đây là entity thực.
    return equipmentAdapter.upsertOne({ ...equipment }, state);
  }),

  on(equipmentRemoved, (state, { id }) => {
    const next = equipmentAdapter.removeOne(id, state);
    if (next.view.selectedId !== id) return next;
    return {
      ...next,
      view: { ...next.view, selectedId: null }
    };
  }),

  on(equipmentFilterChanged, (state, { filter }) => {
    const current = state.view.filter;
    if (current.availability === filter.availability &&
        current.search === filter.search) {
      return state;
    }
    return {
      ...state,
      view: {
        ...state.view,
        filter: { ...filter }
      }
    };
  }),

  on(equipmentSortChanged, (state, { sort }) => {
    const current = state.view.sort;
    if (current.field === sort.field &&
        current.direction === sort.direction) {
      return state;
    }
    return {
      ...state,
      view: {
        ...state.view,
        sort: { ...sort }
      }
    };
  }),

  on(equipmentSelectionChanged, (state, { id }) => {
    // Chỉ chọn entity đã có trong collection hiện hành.
    if (id !== null && state.entities[id] === undefined) {
      return state;
    }
    if (state.view.selectedId === id) return state;
    return {
      ...state,
      view: { ...state.view, selectedId: id }
    };
  })
);
```

### Giải thích các điểm dễ bỏ sót

1. **Filter/sort action không dùng adapter.** Chúng chỉ tạo bản `view` mới. Các entity và thứ tự collection `ids` giữ nguyên.
2. **Selection chỉ lưu ID.** Khi dữ liệu entity theo ID được cập nhật, selector chi tiết đọc thông tin mới mà không cần action đồng bộ selected object.
3. **Xóa entity đang được chọn thì clear selection.** Nếu ID khác bị xóa, selection vẫn giữ nguyên.
4. **Load mới có requestId.** Response cũ không được áp dụng sau một request mới hơn, kể cả hai lần load dùng cùng tham số.
5. **`setAll()` thay tập entity hiện hành.** Chỉ dùng như vậy khi API thực sự trả **toàn bộ tập** theo hợp đồng; đừng dùng `setAll(page.items)` làm mất những entity đã tải từ các trang khác nếu state được thiết kế là cache nhiều trang.
6. **Upsert không đồng nghĩa mutation optimistic.** Action `equipmentUpdated` ở ví dụ giả định API đã xác nhận bản ghi; nếu muốn optimistic update, cần mô hình rollback/version riêng.
7. **Reducer không đọc HTTP hay URL.** Hợp đồng API và điều hướng được quản lý tại Effect/facade; reducer chỉ áp dụng action.

### Có nên xóa selection khi filter mới làm ẩn item đã chọn?

Ví dụ chọn EQ-20 đang “Đã thuê”, rồi lọc “Còn hàng”. EQ-20 sẽ **biến mất khỏi danh sách hiển thị**, nhưng vẫn tồn tại trong `entities`. Trong reducer trên, `selectedId` vẫn là `EQ-20`.

Đây là một **chính sách UX hợp lệ**: vùng chi tiết có thể tiếp tục hiển thị thiết bị người dùng đang xem, dù danh sách đã thay đổi. Nếu sản phẩm yêu cầu “item được chọn phải nằm trong danh sách hiện tại”, có thể dọn selection khi filter đổi, nhưng cần làm qua **quy tắc thuần** và có test. Đừng mặc định việc một entity bị ẩn cũng đồng nghĩa entity bị xóa.

## 8. Selectors: kết hợp dữ liệu thực thể với filter/sort theo yêu cầu

NgRx Entity cung cấp selectors của collection. Tạo selectors feature-level để component không cần biết cách lưu trữ nội bộ:

```ts
// equipment.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import {
  EquipmentState, equipmentAdapter
} from './equipment.state';
import {
  Equipment, EquipmentFilter, EquipmentSort
} from './equipment.models';

export const selectEquipmentState =
  createFeatureSelector<EquipmentState>('equipment');

const entitySelectors =
  equipmentAdapter.getSelectors(selectEquipmentState);

export const selectAllEquipment = entitySelectors.selectAll;
export const selectEquipmentEntities =
  entitySelectors.selectEntities;
export const selectEquipmentIds =
  entitySelectors.selectIds;
export const selectEquipmentTotal =
  entitySelectors.selectTotal;

export const selectEquipmentView = createSelector(
  selectEquipmentState,
  state => state.view
);

export const selectEquipmentFilter = createSelector(
  selectEquipmentView,
  view => view.filter
);

export const selectEquipmentSort = createSelector(
  selectEquipmentView,
  view => view.sort
);

export const selectSelectedEquipmentId = createSelector(
  selectEquipmentView,
  view => view.selectedId
);

export const selectEquipmentLoad = createSelector(
  selectEquipmentState,
  state => state.load
);
```

`selectAllEquipment` trả danh sách **tất cả entity trong collection hiện tại**, theo thứ tự `ids`. Nó **không tự lọc theo lựa chọn user**. Ta tạo một selector hiển thị riêng.

### 8.1. Hàm lọc và sắp xếp thuần

```ts
// equipment-view.ts
import {
  Equipment, EquipmentFilter, EquipmentSort
} from './equipment.models';

function normalizeSearch(value: string): string {
  return value.trim().toLocaleLowerCase('vi-VN');
}

export function buildVisibleEquipment(
  items: readonly Equipment[],
  filter: EquipmentFilter,
  sort: EquipmentSort
): readonly Equipment[] {
  const needle = normalizeSearch(filter.search);

  const visible = items.filter(item => {
    const matchingAvailability =
      filter.availability === 'all' ||
      item.availability === filter.availability;

    const matchingName =
      needle.length === 0 ||
      normalizeSearch(item.name).includes(needle);

    return matchingAvailability && matchingName;
  });

  const direction = sort.direction === 'asc' ? 1 : -1;

  return visible.sort((a, b) => {
    const primary = sort.field === 'dailyRateVnd'
      ? a.dailyRateVnd - b.dailyRateVnd
      : a.name.localeCompare(b.name, 'vi-VN');

    // ID bảo đảm thứ tự deterministic khi hai item có cùng
    // giá hoặc cùng tên; không cần dựa vào vị trí mảng nguồn.
    return primary === 0
      ? a.id.localeCompare(b.id)
      : direction * Math.sign(primary);
  });
}
```

Ở đây `items.filter(...)` tạo **mảng mới**, nên `visible.sort(...)` chỉ thay đổi mảng trung gian, **không mutate** `items` từ Store. Nếu muốn code tránh nhầm lẫn khi bảo trì, có thể viết rõ `return [...visible].sort(...)`; giá trị cuối như nhau vì `filter` đã cấp phát mảng.

**Một số hợp đồng nên viết rõ:**

- Tìm kiếm trong ví dụ không bỏ dấu tiếng Việt; `"máy ảnh"` và `"may anh"` là hai chuỗi khác nhau. Nếu UX cần tìm không dấu, thêm hàm chuẩn hóa Unicode có kiểm thử.
- `toLocaleLowerCase('vi-VN')` và `localeCompare(..., 'vi-VN')` cố định chính sách sort theo locale Việt Nam. Nếu locale là lựa chọn của user, đưa locale thành input selector.
- Sort theo giá dùng chênh lệch số; ví dụ giả định `dailyRateVnd` là số nguyên an toàn đã được API validate. Nếu giá có giới hạn lớn và nguy cơ sai số, chọn cách so sánh không trừ số.
- Comparator có **tie-breaker theo ID** để thứ tự hiển thị ổn định khi nhiều thiết bị cùng giá/tên.
- Sort là phép tính view, không thay đổi `ids` hoặc `entities`.

### 8.2. Selector danh sách hiển thị

```ts
// Thêm vào equipment.selectors.ts
import { buildVisibleEquipment } from './equipment-view';

export const selectVisibleEquipment = createSelector(
  selectAllEquipment,
  selectEquipmentFilter,
  selectEquipmentSort,
  (items, filter, sort) =>
    buildVisibleEquipment(items, filter, sort)
);

export const selectVisibleEquipmentCount = createSelector(
  selectVisibleEquipment,
  items => items.length
);

export const selectTotalEquipmentCount = createSelector(
  selectEquipmentTotal,
  total => total
);
```

`selectVisibleEquipmentCount` là số entity **đang hiện qua bộ lọc client**. `selectEquipmentTotal` là số entity **đang có trong collection**. Cả hai **không mặc nhiên là tổng số entity ở backend** nếu ứng dụng chỉ tải một trang.

`selectTotalEquipmentCount` trong ví dụ chỉ minh họa đặt tên rõ nghĩa; trên thực tế có thể dùng trực tiếp `selectEquipmentTotal`, không cần một selector chuyển tiếp không mang giá trị.

### 8.3. Selector entity đang được chọn

```ts
export const selectSelectedEquipment = createSelector(
  selectEquipmentEntities,
  selectSelectedEquipmentId,
  (entities, selectedId): Equipment | null =>
    selectedId === null
      ? null
      : entities[selectedId] ?? null
);

export const selectIsSelectionVisible = createSelector(
  selectVisibleEquipment,
  selectSelectedEquipmentId,
  (visible, selectedId) =>
    selectedId !== null &&
    visible.some(item => item.id === selectedId)
);
```

Hai selector trả lời **hai câu hỏi khác nhau**:

- “Đối tượng đang chọn là gì?” → đọc `entities[selectedId]`.
- “Đối tượng đang chọn có xuất hiện trong danh sách sau lọc không?” → đối chiếu selected ID với visible IDs.

Khi selected ID tồn tại nhưng bị ẩn do filter, `selectSelectedEquipment` vẫn trả entity, còn `selectIsSelectionVisible` là `false`. Khi entity bị xóa, reducer clear selected ID; selector không cần giữ snapshot cũ.

### 8.4. Selector không gọi API hoặc dispatch

Một anti-pattern là dùng selector để “tải chi tiết khi chưa có”:

```ts
// KHÔNG NÊN:
// createSelector(selectEntities, selectSelectedId, (entities, id) => {
//   if (id && !entities[id]) api.getEquipment(id).subscribe(...);
//   return id ? entities[id] : null;
// });
```

Selector phải **thuần và đồng bộ**, nên khi ID không nằm trong cache, nó trả `null` hoặc view state phù hợp. Component/facade/Effect quyết định có cần dispatch action tải chi tiết hay không. Memoization không phải cơ chế cache HTTP.

## 9. Component Angular dùng selectSignal để đọc view state

Component standalone có thể đọc trực tiếp selector đã dẫn xuất, còn user interactions dispatch action:

```ts
// equipment-page.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  equipmentFilterChanged,
  equipmentSortChanged,
  equipmentSelectionChanged
} from './equipment.actions';
import {
  selectVisibleEquipment,
  selectSelectedEquipment,
  selectSelectedEquipmentId,
  selectEquipmentLoad,
  selectVisibleEquipmentCount
} from './equipment.selectors';
import {
  AvailabilityFilter,
  EquipmentSortField,
  SortDirection
} from './equipment.models';

@Component({
  selector: 'app-equipment-page',
  standalone: true,
  template: `
    <div>
      <button type="button" (click)="setAvailability('all')">
        Tất cả
      </button>
      <button type="button" (click)="setAvailability('available')">
        Còn hàng
      </button>
      <button type="button" (click)="sortBy('dailyRateVnd', 'asc')">
        Giá thấp trước
      </button>
      <button type="button" (click)="sortBy('name', 'asc')">
        Tên A-Z
      </button>
    </div>

    @let status = load();
    @if (status.kind === 'loading') {
      <p role="status">Đang tải danh mục...</p>
    }
    @if (status.kind === 'error') {
      <p role="alert">{{ status.message }}</p>
    }

    <p>Đang hiển thị {{ visibleCount() }} thiết bị.</p>
    <ul>
      @for (item of visible(); track item.id) {
        <li>
          <button
            type="button"
            [attr.aria-pressed]="selectedId() === item.id"
            (click)="select(item.id)">
            {{ item.name }} - {{ item.dailyRateVnd }} VND/ngày
          </button>
        </li>
      } @empty {
        <li>Không có thiết bị khớp bộ lọc hiện tại.</li>
      }
    </ul>

    @if (selected(); as item) {
      <aside>
        <h2>Đang chọn: {{ item.name }}</h2>
        <p>Trạng thái: {{ item.availability }}</p>
        <p>Đơn giá: {{ item.dailyRateVnd }} VND/ngày</p>
      </aside>
    }
  `
})
export class EquipmentPageComponent {
  private readonly store = inject(Store);

  readonly visible = this.store.selectSignal(selectVisibleEquipment);
  readonly selected = this.store.selectSignal(selectSelectedEquipment);
  readonly selectedId = this.store.selectSignal(
    selectSelectedEquipmentId
  );
  readonly visibleCount = this.store.selectSignal(
    selectVisibleEquipmentCount
  );
  readonly load = this.store.selectSignal(selectEquipmentLoad);

  setAvailability(availability: AvailabilityFilter): void {
    // Trong ví dụ nút bấm, search được reset có chủ đích.
    this.store.dispatch(equipmentFilterChanged({
      filter: { availability, search: '' }
    }));
  }

  sortBy(
    field: EquipmentSortField,
    direction: SortDirection
  ): void {
    this.store.dispatch(equipmentSortChanged({
      sort: { field, direction }
    }));
  }

  select(id: string | null): void {
    this.store.dispatch(equipmentSelectionChanged({ id }));
  }
}
```

**Điểm mấu chốt:** template nhận `visible()`, không giữ một writable `filteredEquipment` trong component. Khi giá của entity thay đổi, NgRx reducer cập nhật entity qua adapter, selector tính view theo sort hiện tại và component hiển thị lại. Không cần effect sao chép `selectAllEquipment` sang `signal([...])` rồi theo dõi thủ công.

Trong ví dụ UI, dữ liệu cũ vẫn có thể hiện khi `load.kind === 'loading'` vì reducer không xóa `ids/entities` lúc bắt đầu refresh. Đây là lựa chọn *stale-while-revalidate* tối giản. Nếu UX không muốn, template có thể chỉ render list khi trạng thái success hoặc có policy hiển thị snapshot rõ ràng; không suy việc đã có entity đồng nghĩa request mới hoàn tất.

## 10. Đổi filter, sort và selection: ba chuyển đổi khác nhau

Xét cùng ba thiết bị từ phần mở đầu:

| Bước | Filter | Sort | Selected ID | Thứ tự hiển thị |
| --- | --- | --- | --- | --- |
| Ban đầu | Tất cả | Tên A–Z | null | EQ-10, EQ-30, EQ-20 theo tên |
| Chọn “Còn hàng” | available | Tên A–Z | null | EQ-10, EQ-30 |
| Sort giá giảm | available | Giá giảm | null | EQ-30, EQ-10 |
| Click EQ-30 | available | Giá giảm | EQ-30 | EQ-30, EQ-10 |
| Đổi filter sang rented | rented | Giá giảm | EQ-30 | EQ-20 |
| Xóa EQ-30 từ API | rented | Giá giảm | null | EQ-20 |

Trong cả sáu bước, **dữ liệu entity không thay đổi khi user chỉ thao tác lọc/sort/chọn**. Chỉ bước cuối (xóa qua API) thay đổi collection và dọn selection đã không còn hợp lệ. Nếu user chọn được EQ-30 rồi đổi filter sang rented, selected ID có thể tiếp tục tồn tại theo policy đã nói; danh sách chỉ đang ẩn nó.

### Không nên lưu `isSelected` trong từng entity

```ts
// Anti-pattern:
// on(selectionChanged, (state, { id }) =>
//   adapter.mapOne(
//     { id, map: e => ({ ...e, isSelected: true }) },
//     state
//   )
// );
```

Mã minh họa sai về **mô hình trạng thái**: muốn chọn item mới còn phải bỏ cờ chọn ở item cũ; nhiều màn hình có selection độc lập sẽ ghi đè nhau. `isSelected` là dữ liệu UI dẫn xuất từ `item.id === selectedId`, không phải thuộc tính nghiệp vụ của thiết bị.

### Nếu selection nhiều phần tử

Khi user tick nhiều card để thao tác hàng loạt, lưu **danh sách/set ID** riêng:

```ts
interface MultiSelection {
  readonly selectedIds: readonly string[];
}

function toggleSelection(
  selectedIds: readonly string[],
  id: string
): readonly string[] {
  return selectedIds.includes(id)
    ? selectedIds.filter(itemId => itemId !== id)
    : [...selectedIds, id];
}
```

Hàm trên thuần, phù hợp với state nhỏ. Với hàng nghìn ID, có thể chuẩn hóa selection theo ID cho việc tra cứu hiệu quả hơn; nếu bật NgRx strict serializability, cân nhắc tránh đưa `Set` trực tiếp vào Store. Cũng cần quy tắc khi entity bị xóa hoặc user đổi bộ lọc: giữ selection ẩn hay chỉ giữ những ID đang hiện?

## 11. Cập nhật entity: selector phản ứng theo data, không phải theo thao tác view

Giả sử EQ-30 đang được chọn, giá 350.000 VND/ngày. Server trả bản cập nhật đã xác nhận:

```ts
const updated: Equipment = {
  id: 'EQ-30',
  name: 'Máy ảnh chuyên dụng',
  category: 'camera',
  dailyRateVnd: 90000,
  availability: 'available'
};
```

Reducer nhận `equipmentUpdated({ equipment: updated })` và `equipmentAdapter.upsertOne(...)`. Khi user đang sort giá giảm, EQ-30 từ vị trí đầu **có thể chuyển xuống sau EQ-10** theo phép sort mới; vùng chi tiết vẫn hiển thị EQ-30 với giá 90.000 vì `selectedId` không đổi và selector đọc entity mới.

```mermaid
sequenceDiagram
    participant API as API result
    participant R as NgRx reducer
    participant ES as entities
    participant SEL as Selectors
    participant UI as Component
    API->>R: equipmentUpdated(EQ-30, giá 90000)
    R->>ES: upsertOne(EQ-30)
    ES->>SEL: entity reference mới
    SEL->>UI: visible list tính lại theo sort
    SEL->>UI: selectedEquipment = EQ-30 mới
    Note over UI: Không cần đồng bộ selected object
```

Đối với cập nhật chỉ thay một vài field, adapter còn cung cấp `updateOne({ id, changes }, state)`:

```ts
// Ví dụ reducer nhận dữ liệu đã được API xác nhận:
on(equipmentRateUpdated, (state, { id, dailyRateVnd }) =>
  equipmentAdapter.updateOne(
    {
      id,
      changes: { dailyRateVnd }
    },
    state
  )
);
```

Đoạn trên giả định action `equipmentRateUpdated` đã được định nghĩa. Mức giá phải được validate trước theo hợp đồng; reducer không xem mọi số bất kỳ là hợp lệ. Nếu server đổi ID của entity, nên dùng một quy trình rõ ràng để xử lý ID cũ, ID mới và selection; không coi ID là field có thể tự sửa tùy ý trong bản cập nhật.

### Không nhầm `upsertMany` với `setAll`

| Adapter method | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| `addOne/addMany` | Thêm những entity chưa có | Không tự giải quyết xung đột dữ liệu cũ |
| `upsertOne/upsertMany` | Thêm mới hoặc cập nhật entity theo ID | Dùng khi nhận delta hoặc batch cập nhật |
| `updateOne/updateMany` | Cập nhật field của những entity đã có | Không phải tạo entity chưa tồn tại |
| `removeOne/removeMany` | Xóa entity theo ID | Phải xử lý selected IDs và các tham chiếu liên quan |
| `setAll` | Thay toàn bộ collection | Chỉ đúng khi response đại diện toàn tập hiện hành |

Trên một màn hình lưu cache nhiều trang, `setAll(page.items)` mỗi khi đổi page sẽ xóa entity từ trang trước. Đó có thể là chủ đích nếu feature chỉ giữ **trang hiện hành**; nếu cần cache toàn danh mục, chọn cách quản lý entity + ID theo từng trang như phần 12.

## 12. Ranh giới quan trọng: lọc/sort ở client hay server?

Không phải mọi tập dữ liệu đều đủ nhỏ để tải hết rồi lọc/sort trên client.

### 12.1. Khi đã có toàn bộ danh mục

Đối với một catalog nhỏ, ví dụ API trả toàn bộ 200 thiết bị đã được phép xem:

```text
GET /api/equipment
→ 200 thiết bị
→ adapter.setAll(allItems)
→ filter/sort trong selector
```

Lúc này `selectVisibleEquipment` có thể tính danh sách **trên toàn bộ collection** và `selectEquipmentTotal` là tổng số entity của tập đã tải. Đổi filter/sort client không tạo HTTP request và không loại entity gốc.

### 12.2. Khi server phân trang hoặc lọc dữ liệu

Nếu backend có hàng chục nghìn thiết bị và trả:

```text
GET /api/equipment?availability=available&page=2&sort=price_desc
→ 20 items của page 2
→ totalCount = 4830
```

Thì **20 items không phải toàn bộ 4.830 thiết bị**. Nếu client sort tiếp 20 mục đó, nó chỉ thay **thứ tự trong trang 2**, không thể cho kết quả “giá cao nhất toàn bộ 4.830 thiết bị”.

Hợp đồng phân trang cần lưu tách:

| State | Ví dụ | Vai trò |
| --- | --- | --- |
| `entities` | Map của các entity đã tải | Tra cứu dữ liệu entity theo ID |
| `pagesByKey` hoặc `currentPageIds` | Danh sách ID theo trang và bộ lọc | Thứ tự và membership do server trả |
| `activeQuery` | Filter/sort/page user đang xem | Request key/UI state |
| `totalCount` | 4830 | Tổng theo bộ lọc do backend cung cấp |
| `loadStatus/requestId` | loading/success/error | Quản lý lifecycle và stale response |

Một biến thể state cho **cache nhiều trang**:

```ts
interface EquipmentQuery {
  readonly availability: AvailabilityFilter;
  readonly page: number;
  readonly sort: 'price_asc' | 'price_desc' | 'name_asc';
}

interface CachedEquipmentPage {
  readonly ids: readonly string[];
  readonly totalCount: number;
  readonly page: number;
  readonly receivedAtIso: string;
}

interface EquipmentPagesState extends EntityState<Equipment> {
  readonly activeQueryKey: string | null;
  readonly pagesByKey: Readonly<
    Record<string, CachedEquipmentPage>
  >;
}
```

`pagesByKey` là dữ liệu **nguồn** khi backend quyết định membership/thứ tự từng trang: ta không thể suy ra thứ tự của trang chưa tải từ `entities`. Còn `sort: 'price_desc'` của user là tiêu chí request, không phải thuộc tính của mỗi entity.

**Cẩn thận với cache:** một entity có thể xuất hiện trong nhiều bộ lọc/trang, và server có thể thay đổi sort khi giá cập nhật. Khi dữ liệu thay đổi, cache trang có thể không còn đúng. Cần chính sách invalidation, TTL/revision và phân vùng theo tài khoản/quyền. Không giữ `pagesByKey` mãi mãi cho mọi chuỗi query và mọi người dùng.

### 12.3. Selector theo danh sách ID server đã xác nhận

```ts
export function selectEntitiesInPage(
  ids: readonly string[],
  entities: Readonly<Record<string, Equipment | undefined>>
): readonly Equipment[] {
  return ids
    .map(id => entities[id])
    .filter((equipment): equipment is Equipment =>
      equipment !== undefined
    );
}
```

Với server pagination, selector nên dùng **danh sách ID của trang tương ứng query key**, không dùng `selectAll` rồi giả sử đó là trang được server chọn. Nếu có ID trong page cache nhưng entity đã bị invalidated, phải có chính sách loading/missing data thay vì im lặng coi trang hợp lệ.

## 13. Lọc và selection trong URL: ai là nguồn sự thật?

Những tham số như `?availability=available&sort=price_asc` thường cần bookmark, share link và hỗ trợ Back/Forward. Khi đó **URL có thể là nguồn sự thật cho filter/sort**; không nên duy trì hai writable state độc lập rồi cố đồng bộ hai chiều.

Ví dụ:

```text
/equipment?availability=available&sort=price_asc
```

Một facade/route owner có thể đọc `ActivatedRoute.queryParamMap` và dispatch action cập nhật view state **khi URL thay đổi**. Ngược lại, khi user chọn sort mới, dùng `Router.navigate()` để cập nhật query params:

```ts
// Ví dụ trong class đã inject Router và ActivatedRoute.
await router.navigate([], {
  relativeTo: route,
  queryParams: {
    availability: 'available',
    sort: 'price_desc'
  },
  queryParamsHandling: 'merge'
});
```

Luồng dữ liệu:

```text
User click sort
    ↓
Router.navigate(...) cập nhật URL
    ↓
ActivatedRoute.queryParamMap phát selection hợp lệ
    ↓
Facade chuẩn hóa tham số và cập nhật view state / load query
    ↓
Selector tạo danh sách mới
```

Không đồng thời chạy một effect “thấy `sort` trong Store thì `navigate`” và một subscription “thấy `queryParamMap` thì dispatch sort” mà không có guard: dễ tạo vòng lặp navigation và request trùng.

**Selection có nên vào URL?** Nếu trang chi tiết được chia sẻ bằng `/equipment/EQ-30`, entity đang xem nên được xác định từ **route param**, selector tra `entities[routeId]`. Nếu selection chỉ là một card đang highlight trong danh sách, có thể giữ local component state/Store view state. Nơi lưu phụ thuộc yêu cầu chia sẻ/back-forward, không phụ thuộc việc model có `selectedId` hay không.

**Đổi người dùng/tài khoản:** dữ liệu entity của người thuê có thể nhạy cảm. Khi đổi tài khoản, cần reset hoặc phân vùng cache, selection và query phù hợp. Không giữ selected ID của người A rồi render entity của người B có cùng ID trong cùng singleton Store.

## 14. Async data: Effect làm I/O, reducer giữ metadata, selectors không gọi HTTP

Để bài học tự chứa, ta thêm API service và Effect GET **toàn bộ catalog** theo hợp đồng của ví dụ phần 7.

### 14.1. API adapter

```ts
// equipment.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Equipment } from './equipment.models';

@Injectable({ providedIn: 'root' })
export class EquipmentApi {
  private readonly http = inject(HttpClient);

  getCatalog(): Observable<readonly Equipment[]> {
    return this.http.get<readonly Equipment[]>(
      '/api/equipment'
    );
  }
}
```

Generic của `HttpClient.get<Equipment[]>()` chỉ mô tả **kiểu TypeScript mong đợi**, không tự kiểm tra JSON server trả. Nếu dữ liệu bên ngoài có thể sai schema, adapter cần decoder/validator trước khi phát action success. Ví dụ này tập trung vào tổ chức entity/view state nên giả định backend tuân thủ hợp đồng.

### 14.2. Effect nhận load action và phát kết quả

```ts
// equipment.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions, createEffect, ofType
} from '@ngrx/effects';
import {
  catchError, map, of, switchMap
} from 'rxjs';
import { EquipmentApi } from './equipment.api';
import {
  equipmentLoadRequested,
  equipmentLoadSucceeded,
  equipmentLoadFailed
} from './equipment.actions';

@Injectable()
export class EquipmentEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(EquipmentApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(equipmentLoadRequested),
      switchMap(({ requestId }) =>
        this.api.getCatalog().pipe(
          map(items =>
            equipmentLoadSucceeded({ requestId, items })
          ),
          catchError(() => of(
            equipmentLoadFailed({
              requestId,
              message: 'Không tải được danh mục thiết bị.'
            })
          ))
        )
      )
    )
  );
}
```

Effect này dùng `switchMap` cho GET “danh mục mới nhất”: một yêu cầu load mới có thể hủy subscription của GET cũ. `catchError` nằm trong inner pipeline để một lỗi không khiến Effect ngừng phục vụ các action load tiếp theo.

Filter/sort **client-only** không dispatch `equipmentLoadRequested`; chúng chỉ làm selector tính lại. Nếu lọc ở server, việc đổi filter sẽ sinh **query request mới**, cần request key và đúng API; xem phần 12.

### 14.3. Đăng ký Store và Effect standalone

```ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { equipmentReducer } from './equipment.reducer';
import { EquipmentEffects } from './equipment.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore({ equipment: equipmentReducer }),
    provideEffects(EquipmentEffects)
  ]
};
```

Mã component ở phần 9 **không tự dispatch load** trong ví dụ để tách trọng tâm; feature owner (ví dụ route enter/facade) phải dispatch `equipmentLoadRequested({ requestId })` một lần theo chính sách tải của ứng dụng. Trong app có root Store sẵn, chỉ đăng ký feature đúng phạm vi và tránh tạo thêm root Store.

## 15. Kiểm thử reducer: view changes không mutate entity state

Một điểm mạnh của thiết kế tách rời là có thể kiểm thử nhanh: **đổi filter/sort/selection không được làm thay `ids/entities`**.

### 15.1. Dữ liệu test nhất quán

```ts
// equipment.fixtures.ts
import { Equipment } from './equipment.models';

export const fixtures: readonly Equipment[] = [
  {
    id: 'EQ-10',
    name: 'Máy ảnh',
    category: 'camera',
    dailyRateVnd: 180000,
    availability: 'available'
  },
  {
    id: 'EQ-20',
    name: 'Máy chiếu',
    category: 'projector',
    dailyRateVnd: 120000,
    availability: 'rented'
  },
  {
    id: 'EQ-30',
    name: 'Máy ảnh chuyên dụng',
    category: 'camera',
    dailyRateVnd: 350000,
    availability: 'available'
  }
];
```

### 15.2. Test thay filter không xóa entity

```ts
// equipment.reducer.spec.ts
import {
  equipmentReducer
} from './equipment.reducer';
import {
  initialEquipmentState
} from './equipment.state';
import {
  equipmentLoadRequested,
  equipmentLoadSucceeded,
  equipmentFilterChanged,
  equipmentSortChanged,
  equipmentSelectionChanged,
  equipmentUpdated,
  equipmentRemoved
} from './equipment.actions';
import { fixtures } from './equipment.fixtures';

function loadedEquipmentState() {
  const loading = equipmentReducer(
    initialEquipmentState,
    equipmentLoadRequested({ requestId: 'req-1' })
  );
  return equipmentReducer(
    loading,
    equipmentLoadSucceeded({
      requestId: 'req-1',
      items: fixtures
    })
  );
}

describe('Equipment reducer - data vs view', () => {
  it('đổi filter không mất bất kỳ entity nào', () => {
    const before = loadedEquipmentState();
    const after = equipmentReducer(
      before,
      equipmentFilterChanged({
        filter: { availability: 'available', search: '' }
      })
    );

    expect(after.ids).toBe(before.ids);
    expect(after.entities).toBe(before.entities);
    expect(after.view.filter.availability).toBe('available');
    expect(after.ids.length).toBe(3);
    expect(after.entities['EQ-20']).toBeDefined();
  });

  it('đổi sort không cập nhật entity, ids hoặc selection', () => {
    const before = loadedEquipmentState();
    const after = equipmentReducer(
      before,
      equipmentSortChanged({
        sort: { field: 'dailyRateVnd', direction: 'desc' }
      })
    );

    expect(after.ids).toBe(before.ids);
    expect(after.entities).toBe(before.entities);
    expect(after.view.selectedId).toBeNull();
    expect(after.view.sort).toEqual({
      field: 'dailyRateVnd',
      direction: 'desc'
    });
  });

  it('selection chỉ giữ ID, không giữ object copy', () => {
    const before = loadedEquipmentState();
    const selected = equipmentReducer(
      before,
      equipmentSelectionChanged({ id: 'EQ-30' })
    );

    expect(selected.view.selectedId).toBe('EQ-30');
    expect(selected.entities).toBe(before.entities);

    const updated = equipmentReducer(
      selected,
      equipmentUpdated({
        equipment: {
          ...fixtures[2],
          dailyRateVnd: 90000
        }
      })
    );

    expect(updated.view.selectedId).toBe('EQ-30');
    expect(updated.entities['EQ-30']?.dailyRateVnd).toBe(90000);
  });

  it('xóa entity đã chọn thì clear selectedId', () => {
    const selected = equipmentReducer(
      loadedEquipmentState(),
      equipmentSelectionChanged({ id: 'EQ-30' })
    );
    const after = equipmentReducer(
      selected,
      equipmentRemoved({ id: 'EQ-30' })
    );
    expect(after.view.selectedId).toBeNull();
    expect(after.entities['EQ-30']).toBeUndefined();
  });

  it('không chọn một ID không tồn tại trong collection', () => {
    const before = loadedEquipmentState();
    const after = equipmentReducer(
      before,
      equipmentSelectionChanged({ id: 'EQ-404' })
    );
    expect(after).toBe(before);
  });
});
```

Các phép assert tham chiếu `after.entities === before.entities` chứng minh reducer không tạo bản dữ liệu entity khác chỉ vì filter/sort đổi. Điều đó hữu ích với memoization của selector: nếu các input entity không đổi, selector khác không phải tính lại vì một bản sao data không cần thiết.

### 15.3. Test không nhận response HTTP lỗi thời

```ts
it('chỉ áp dụng catalog của request load hiện hành', () => {
  const loadingA = equipmentReducer(
    initialEquipmentState,
    equipmentLoadRequested({ requestId: 'req-A' })
  );
  const loadingB = equipmentReducer(
    loadingA,
    equipmentLoadRequested({ requestId: 'req-B' })
  );

  const oldResult = equipmentLoadSucceeded({
    requestId: 'req-A',
    items: fixtures
  });
  expect(equipmentReducer(loadingB, oldResult)).toBe(loadingB);

  const current = equipmentReducer(
    loadingB,
    equipmentLoadSucceeded({
      requestId: 'req-B',
      items: fixtures
    })
  );
  expect(current.load.kind).toBe('success');
  expect(current.ids.length).toBe(3);
});
```

Test này chỉ kiểm tra reducer và không cần HTTP mock. Trong Effect, `switchMap` giúp bỏ result của subscription cũ; guard theo requestId là lớp bảo vệ bổ sung khi action có thể đến từ cache hoặc nguồn khác.

## 16. Kiểm thử selector: danh sách, selection và bất biến

Hàm `buildVisibleEquipment()` thuần nên test được độc lập:

```ts
// equipment-view.spec.ts
import {
  buildVisibleEquipment
} from './equipment-view';
import { fixtures } from './equipment.fixtures';

describe('buildVisibleEquipment', () => {
  it('lọc available và sort theo giá giảm', () => {
    const result = buildVisibleEquipment(
      fixtures,
      { availability: 'available', search: '' },
      { field: 'dailyRateVnd', direction: 'desc' }
    );

    expect(result.map(item => item.id))
      .toEqual(['EQ-30', 'EQ-10']);
  });

  it('đổi search không xóa item gốc', () => {
    const before = fixtures.map(item => item.id);
    const result = buildVisibleEquipment(
      fixtures,
      { availability: 'all', search: 'chuyên dụng' },
      { field: 'name', direction: 'asc' }
    );

    expect(result.map(item => item.id)).toEqual(['EQ-30']);
    expect(fixtures.map(item => item.id)).toEqual(before);
  });

  it('không sort trực tiếp đầu vào đã freeze', () => {
    const frozen = Object.freeze([...fixtures]);
    const result = buildVisibleEquipment(
      frozen,
      { availability: 'all', search: '' },
      { field: 'dailyRateVnd', direction: 'asc' }
    );

    expect(result.map(item => item.id))
      .toEqual(['EQ-20', 'EQ-10', 'EQ-30']);
    expect(frozen.map(item => item.id))
      .toEqual(['EQ-10', 'EQ-20', 'EQ-30']);
  });
});
```

### 16.1. Test selector kết hợp khi entity đổi

```ts
import {
  selectVisibleEquipment,
  selectSelectedEquipment
} from './equipment.selectors';

it('selectedEquipment đọc entity mới theo ID', () => {
  const original = equipmentReducer(
    loadedEquipmentState(),
    equipmentSelectionChanged({ id: 'EQ-30' })
  );
  const updated = equipmentReducer(
    original,
    equipmentUpdated({
      equipment: {
        ...fixtures[2],
        dailyRateVnd: 90000
      }
    })
  );

  const oldSelected = selectSelectedEquipment({
    equipment: original
  });
  const newSelected = selectSelectedEquipment({
    equipment: updated
  });

  expect(oldSelected?.dailyRateVnd).toBe(350000);
  expect(newSelected?.dailyRateVnd).toBe(90000);
});

it('sort của view làm đổi thứ tự mà không đảo ids', () => {
  const original = loadedEquipmentState();
  const sorted = equipmentReducer(
    original,
    equipmentSortChanged({
      sort: { field: 'dailyRateVnd', direction: 'desc' }
    })
  );

  expect(selectVisibleEquipment({ equipment: sorted })
    .map(item => item.id))
    .toEqual(['EQ-30', 'EQ-10', 'EQ-20']);
  expect(sorted.ids).toEqual(original.ids);
});
```

Ở đây selector chi tiết không phụ thuộc filter/sort: đổi cách nhìn danh sách không làm bản thân `selectedEquipment` lỗi thời. Ngược lại, khi entity có ID tương ứng cập nhật, selector trả object mới theo state.

### 16.2. Test memoization với input ổn định

```ts
it('tái sử dụng view khi cùng root state', () => {
  const root = { equipment: loadedEquipmentState() };
  const first = selectVisibleEquipment(root);
  const second = selectVisibleEquipment(root);
  expect(second).toBe(first);
});
```

Không diễn giải `memoization` thành “selector chỉ chạy một lần mãi mãi”. Khi entity/filter/sort đổi, projector được phép tính lại; với selector factory được tạo mới, cache cũng là instance khác. Một selector **không được gọi HTTP** dù có memoization hay không.

## 17. Kiểm thử HTTP: thay view state không phát GET

Mục tiêu của thiết kế client-only filter/sort là: **GET được kích hoạt bởi action load, không bởi việc đọc/đổi view state**.

Một integration test qua Store, Effects và `HttpTestingController`:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { equipmentReducer } from './equipment.reducer';
import { EquipmentEffects } from './equipment.effects';
import {
  equipmentLoadRequested,
  equipmentFilterChanged,
  equipmentSortChanged,
  equipmentSelectionChanged
} from './equipment.actions';
import {
  selectVisibleEquipment
} from './equipment.selectors';
import { fixtures } from './equipment.fixtures';

describe('Equipment data và view tách rời', () => {
  let store: Store;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        provideStore({ equipment: equipmentReducer }),
        provideEffects(EquipmentEffects)
      ]
    });
    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('đổi filter/sort/chọn không phát thêm GET', () => {
    const visible = store.selectSignal(selectVisibleEquipment);

    expect(visible()).toEqual([]);
    httpMock.expectNone('/api/equipment');

    store.dispatch(equipmentLoadRequested({
      requestId: 'req-1'
    }));

    httpMock.expectOne('/api/equipment').flush(fixtures);
    expect(visible().length).toBe(3);

    store.dispatch(equipmentFilterChanged({
      filter: { availability: 'available', search: '' }
    }));
    store.dispatch(equipmentSortChanged({
      sort: { field: 'dailyRateVnd', direction: 'desc' }
    }));
    store.dispatch(equipmentSelectionChanged({ id: 'EQ-30' }));

    expect(visible().map(item => item.id))
      .toEqual(['EQ-30', 'EQ-10']);

    // Không có request mới khi chỉ thao tác view.
    httpMock.expectNone('/api/equipment');
  });
});
```

Ví dụ giả định Store/Effects đã khởi tạo đúng trong TestBed. Tùy phiên bản Angular/NgRx và lịch đăng ký Effect, có thể cần đồng bộ các tác vụ đang chờ trước khi `expectOne()`, chẳng hạn `TestBed.tick()` trong setup hỗ trợ. Không dựa vào `setTimeout()` ngẫu nhiên để “đợi” Effect.

**Ý nghĩa của test:** Nếu một developer sau này thêm HTTP vào selector hoặc dispatch load trong action filter client-only, `expectNone()` giúp phát hiện hành vi phát sinh GET không mong muốn.

### Kiểm thử response đến không đúng thứ tự

Đối với cùng một catalog được refresh, có thể dispatch `req-1` rồi `req-2` trong khi GET req-1 còn chờ. Với Effect `switchMap`:

```ts
// Phác thảo đặt trong test đã cấu hình Store/Effects/HTTP:
store.dispatch(equipmentLoadRequested({ requestId: 'req-1' }));
const oldRequest = httpMock.expectOne('/api/equipment');

store.dispatch(equipmentLoadRequested({ requestId: 'req-2' }));
expect(oldRequest.cancelled).toBeTrue();

const currentRequest = httpMock.expectOne('/api/equipment');
currentRequest.flush(fixtures);
```

Không `flush()` request đã bị hủy. Reducer test ở phần 15.3 còn chứng minh một success action lỗi thời từ nguồn khác sẽ bị từ chối theo requestId.

## 18. Hiệu năng, tính đồng bộ và vòng đời

### 18.1. Không tạo selector sort mới trong mỗi lần render

`createSelector()` memoize theo input; nếu tạo lại selector instance trong mỗi lần template chạy, cache bị mất. Định nghĩa selector ở module/feature hoặc tạo factory ở owner có vòng đời rõ. Trong example, `selectVisibleEquipment` là một selector cố định.

Với một danh sách lớn, `filter + sort` có chi phí khoảng O(n) để lọc và O(k log k) để sort k mục hợp lệ. Dùng selector memoized giúp giảm phép tính khi **đầu vào không đổi**, nhưng không biến một lần sort 100.000 phần tử thành miễn phí.

### 18.2. Không mutate entity để “tối ưu”

`readonly` trong TypeScript không tự đóng băng object tại runtime. Khi cần cập nhật một thiết bị, dùng `adapter.updateOne()` hoặc `upsertOne()` để tạo reference mới theo cơ chế adapter. Không sửa trực tiếp `state.entities[id]!.dailyRateVnd = ...`, vì việc sửa ngầm khiến selector memoization và các consumer khác thiếu nhất quán.

### 18.3. Không lưu thêm mảng visible dưới dạng writable state

Giữ hai nơi:

```text
entities + filter/sort + visibleItems (cập nhật thủ công)
```

…sẽ tạo bài toán đồng bộ. Selector cho phép biểu diễn:

```text
visibleItems = derive(entities, filter, sort)
```

Với nhiều nghìn bản ghi và nhiều consumer, cân nhắc chia nhỏ selector input, chuẩn hóa state theo ID và đo profile. Chỉ lưu kết quả “đã lọc” như **dữ liệu nguồn riêng** khi đó thực sự là kết quả truy vấn do server có thẩm quyền trả (ví dụ page IDs), không phải bản sao tùy tiện của một phép lọc client.

### 18.4. Signals và Local UI state

Không nhất thiết đưa mọi filter hay selection vào global NgRx Store. Nếu filter chỉ phục vụ **một widget tạm thời**, có thể dùng:

```ts
const filter = signal<EquipmentFilter>({
  availability: 'all',
  search: ''
});

const sorted = computed(() =>
  buildVisibleEquipment(allEquipment(), filter(), sort())
);
```

Trong đoạn trên, `allEquipment` và `sort` là các Signal giả định đã khai báo ở component/facade. Nguyên tắc vẫn y hệt: entity data là một nguồn, filter/sort là tiêu chí, computed dẫn xuất view. NgRx phù hợp khi nhiều component/route cần chia sẻ state; Signal cục bộ phù hợp khi quyền sở hữu view state chỉ nằm ở một component.

Không dùng `effect()` chỉ để sao chép `sorted()` sang một writable Signal khác. `computed()` là công cụ đúng cho giá trị có thể dẫn xuất thuần.

## 19. Bài thực hành: danh mục cho thuê thiết bị sự kiện

Một ứng dụng quản lý thiết bị cho thuê có 5 bản ghi:

| ID | Tên | Nhóm | Giá VND/ngày | Trạng thái |
| --- | --- | --- | ---: | --- |
| EQ-101 | Máy ảnh A | camera | 180.000 | available |
| EQ-102 | Máy chiếu B | projector | 120.000 | rented |
| EQ-103 | Máy ảnh C | camera | 350.000 | available |
| EQ-104 | Đèn LED D | lighting | 90.000 | maintenance |
| EQ-105 | Máy chiếu E | projector | 250.000 | available |

Ứng dụng cần hiển thị các bộ lọc “Tất cả”, “Còn hàng”, “Đã thuê”; sắp xếp theo tên hoặc giá tăng/giảm; và một vùng chi tiết cho item đang chọn. User có thể đổi filter/sort liên tục; một bản cập nhật giá từ API có thể đến trong lúc item đang được chọn.

**Yêu cầu thực hành:**

1. Định nghĩa `Equipment`, `EquipmentFilter`, `EquipmentSort` và `EquipmentViewState`. Không thêm `isSelected` hoặc `displayIndex` vào entity.
2. Tạo `EntityState<Equipment>` bằng `createEntityAdapter()` với `selectId` theo ID và `sortComparer: false`. Giải thích vì sao comparer cố định không đủ để đáp ứng sort thay đổi bởi user.
3. Viết reducer cho `loadSucceeded`, `filterChanged`, `sortChanged`, `selectionChanged`, `equipmentUpdated` và `equipmentRemoved`. Đổi filter/sort không được thay `entities`.
4. Viết selector `selectVisibleEquipment` lọc theo availability rồi sort giá, có tie-breaker ID; dùng mảng mới thay vì mutate `selectAll`.
5. Viết selector `selectSelectedEquipment` từ `entities[selectedId]`. Xác định policy khi item đang chọn bị filter ẩn và khi item bị xóa.
6. Test trạng thái selection không lỗi thời khi API cập nhật giá hoặc availability của item đã chọn.
7. Tạo integration test chứng minh việc đọc selector, đổi filter/sort/chọn **không gửi GET mới** nếu danh mục đã được tải toàn bộ.
8. Mở rộng thiết kế sang server-side pagination: xác định dữ liệu nào phải có trong `pagesByKey` và tổng bản ghi từ backend. Không sort một trang rồi khẳng định đã sắp xếp toàn bộ dataset.

### Dữ kiện tự đối chiếu

Với filter `available` và sort theo `dailyRateVnd asc`, danh sách hiển thị là:

```text
EQ-101 (180.000)
EQ-105 (250.000)
EQ-103 (350.000)
```

Với filter `available` và sort giá giảm:

```text
EQ-103 (350.000)
EQ-105 (250.000)
EQ-101 (180.000)
```

Nếu user chọn `EQ-103` rồi đổi filter sang `rented`, danh sách chỉ hiện `EQ-102`, nhưng theo policy **giữ selection ẩn** thì `selectedId` vẫn là `EQ-103` và chi tiết vẫn tra từ entity. Nếu API cập nhật giá EQ-103 thành 100.000, sau khi quay về filter available với sort giá tăng thì danh sách là `EQ-103, EQ-101, EQ-105`; vùng chi tiết đọc được giá 100.000. Nếu EQ-103 bị xóa, `selectedId` phải được clear theo reducer ví dụ.

Đây là các ca **độc lập theo từng bước**, không cộng dồn các giá trị giá/trạng thái đã thay đổi nếu đề bài không nói tiếp diễn. Khi dùng server-side pagination, chỉ kết luận trong tập dữ liệu được server trả; tổng của tất cả thiết bị phụ thuộc metadata server, không thể suy từ một trang.

## 20. Những lỗi thường gặp và cách sửa

| Lỗi | Tại sao sai? | Cách sửa |
| --- | --- | --- |
| Lưu `filteredItems` cùng `entities` làm hai writable state | Dễ lệch khi entity đổi | Lưu filter; selector dẫn xuất visible |
| Cho `filterChanged` gọi `setAll(filtered)` | Xóa những entity bị ẩn khỏi collection | Chỉ cập nhật filter |
| Gọi `sort()` trên `selectAll` | Mutate input có thể ảnh hưởng selector khác | Filter/copy trước rồi sort |
| Dùng `sortComparer` như sort UI thay đổi liên tục | Comparer adapter đại diện một thứ tự collection | Sort theo view state trong selector |
| Lưu nguyên `selectedEquipment` | Sau update, selected object có thể lỗi thời | Chỉ giữ selected ID |
| Gắn `selected: true` vào từng entity | UI state nhiễm vào domain và khó bỏ chọn | So `entity.id === selectedId` |
| Đổi filter rồi xóa selected ID tự động mọi lúc | Làm mất selection dù item chỉ bị ẩn | Chọn policy và viết test |
| Xóa entity nhưng giữ selected ID | UI có thể trỏ đến bản ghi không tồn tại | Clear/reconcile selection ở reducer |
| `setAll(page.items)` vào cache nhiều trang | Mất entity của các trang trước | Upsert + page IDs theo query |
| Lấy `entities.length` hoặc `ids.length` làm tổng server | Chỉ phản ánh collection đã tải | Lưu totalCount do API trả |
| Sort 20 item của trang 2 để suy thứ tự toàn backend | Dataset lớn chưa được nạp | Sort/filter ở server, lưu page order |
| Cả URL và Store đều ghi filter hai chiều không guard | Dễ navigation loop, nhiều requests | Một nguồn sự thật, một hướng cập nhật |
| Giữ cache theo key mà không xử lý account switch | Có thể lộ dữ liệu và hiển thị nhầm | Partition/reset theo phiên người dùng |
| Tạo selector mới trên mỗi render | Mất memoization, allocation thừa | Tạo tại feature/owner |
| Cho selector gọi HTTP khi thiếu ID | Side effect trong projector | Effect/service tải theo action rõ |

## 21. Checklist khi thiết kế Entity state

1. **Entity data có chuẩn hóa không?** `ids` và `entities` theo khóa ổn định, ID không đổi tùy tiện.
2. **Đã phân biệt order nội bộ và order hiển thị?** `sortComparer` cho thứ tự collection cố định; user sort ở view/selector.
3. **Filter chỉ lưu tiêu chí?** Không ghi danh sách đã lọc lên entity source.
4. **Selection có lưu ID thay vì object copy?** Selected entity được selector tra cứu.
5. **Có policy cho selection ẩn?** Khi filter loại item, giữ selection hay clear phải có quy tắc.
6. **Có xử lý entity bị xóa?** Clear selected ID, multi-selection và page cache liên quan.
7. **Adapter update có bất biến?** Không mutate object/mảng state ngoài reducer.
8. **Có phân biệt GET toàn bộ với GET một trang?** Chọn `setAll` hay upsert+page IDs theo hợp đồng.
9. **Tổng số bản ghi có đúng thẩm quyền?** `ids.length` không phải totalCount của server khi phân trang.
10. **Selectors có thuần không?** Lọc/sort trên bản sao; không dispatch, HTTP, storage hoặc thời gian ẩn.
11. **Có memoization phù hợp?** Không tạo selector factory bừa bãi; đo chi phí sort/filter tập lớn.
12. **Đã xác định URL là nguồn sự thật khi cần?** Bookmark, Back/Forward và deep links có policy rõ.
13. **Có chống stale request?** Effect với `switchMap`/requestId và reducer guard theo lượt.
14. **Có xử lý SSR/account isolation?** Không cache entity nhạy cảm giữa tài khoản/requests.
15. **Có test thay filter/sort không mutate data?** Assert `ids/entities` giữ nguyên reference.
16. **Có test selected entity đổi theo API?** Cùng ID nhưng object mới phải được hiển thị.
17. **Có test xóa selected entity?** UI không trỏ đến bản ghi đã bị xóa.
18. **Có test order và tie-breaker?** Kết quả sort ổn định với giá/tên giống nhau.
19. **Có test HTTP không trùng?** View-only actions không phát GET khi client có đủ dữ liệu.
20. **Đã tránh lưu derived state không cần thiết?** Giữ thực thể và tiêu chí; selector/computed tạo view.

## Kết luận

**Tách dữ liệu thực thể khỏi thứ tự hiển thị, bộ lọc và selection** là một trong những nguyên tắc quan trọng khi tổ chức state bằng NgRx Entity. `ids/entities` là nguồn dữ liệu chuẩn hóa; `filter`, `sort` và `selectedId` biểu diễn ý định/góc nhìn của người dùng; các selector thuần chuyển chúng thành danh sách và chi tiết hiển thị. Khi user chỉ đổi cách xem, không cần đụng vào entity data hoặc gửi HTTP mới nếu toàn bộ dữ liệu đã có. Khi một entity cập nhật, các view dẫn xuất từ ID tự nhận dữ liệu mới; khi bị xóa, reducer reconcile selection. Với dữ liệu server phân trang, cần tách thêm page IDs/query key và totalCount có thẩm quyền thay vì giả định collection đã tải là toàn bộ dataset. Cách thiết kế này giảm state trùng lặp, giữ memoization ổn định, hạn chế race và làm cho Angular Signals, RxJS và NgRx phối hợp dễ kiểm thử trong `ANGULAR_REACTIVE_PROGRAMMING`.

## Tài liệu tham khảo

- NgRx — [Entity](https://ngrx.io/guide/entity): `EntityState`, `createEntityAdapter()` và các adapter methods/selectors.
- NgRx — [Selectors](https://ngrx.io/guide/store/selectors): `createSelector()`, composition và memoization.
- NgRx — [Reducers](https://ngrx.io/guide/store/reducers): cập nhật state thuần và bất biến.
- NgRx — [Effects](https://ngrx.io/guide/effects): HTTP và dữ liệu bất đồng bộ ngoài reducer.
- NgRx — [Store](https://ngrx.io/guide/store): quản lý nguồn trạng thái và phản ứng theo action.
- Angular — [Signals](https://angular.dev/guide/signals): `computed()` và dẫn xuất state cục bộ.
- Angular — [Read route state](https://angular.dev/guide/routing/read-route-state): query params và đồng bộ trạng thái theo URL.
- Angular — [HTTP testing](https://angular.dev/guide/http/testing): kiểm thử GET và hủy request bằng `HttpTestingController`.
