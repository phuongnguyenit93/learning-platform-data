# Thiết kế state, computed value và methods theo API phiên bản dự án

> **Chương:** NgRx SignalStore  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

**NgRx SignalStore** cung cấp một cách tổ chức state dựa trên Angular Signals, trong đó có thể định nghĩa **dữ liệu nguồn**, **giá trị dẫn xuất** và **phương thức thay đổi state** ngay trong một store có thể inject. Câu hỏi thiết kế quan trọng không chỉ là “viết `signalStore()` như thế nào?”, mà là **phiên bản NgRx của dự án hỗ trợ những API nào, state nào thực sự cần lưu, computed nào nên dẫn xuất và methods nào được phép cập nhật dữ liệu?**

Giả sử một ứng dụng cho thuê thiết bị có danh sách sản phẩm. Người dùng lọc theo trạng thái, tìm tên, đổi thứ tự giá và chọn thiết bị để xem. Nếu lưu đồng thời `items`, `filteredItems`, `sortedItems` và `selectedItem` dưới dạng state có thể cập nhật, một thay đổi giá từ server có thể làm các bản sao lệch nhau. SignalStore cho phép chỉ giữ **`items`, tiêu chí lọc/sort và `selectedId`**, sau đó dùng `withComputed()` để tạo góc nhìn và `withMethods()` để định nghĩa những thao tác cập nhật có kiểm soát.

Bài này đi từ ví dụ **đồng bộ chạy được mà không cần HTTP** đến một store **bất đồng bộ** với `rxMethod()`, xử lý request cũ và lỗi tải. Trọng tâm xuyên suốt là **chọn API phù hợp phiên bản đã cài**, không lấy mã từ tài liệu bản mới rồi mặc nhiên cho rằng dự án đang hỗ trợ tất cả tính năng đó.

## 1. Xác minh phiên bản trước khi quyết định API

NgRx có nhiều package và nhiều lớp API: `@ngrx/store`, `@ngrx/effects`, `@ngrx/entity`, `@ngrx/signals`, `@ngrx/signals/rxjs-interop` và một số plugin như `@ngrx/signals/entities`. Các gói này có liên quan nhưng **không phải cùng một API**.

Ví dụ:

- `createReducer()` và `createSelector()` là cách làm quen thuộc của **NgRx Store**.
- `signalStore()`, `withState()`, `withComputed()`, `withMethods()` và `patchState()` thuộc **NgRx Signals**.
- `rxMethod()` là điểm tích hợp RxJS của **SignalStore**, không phải `createEffect()` của `@ngrx/effects`.
- `withEntities()` (khi phiên bản hỗ trợ) thuộc plugin entity cho **SignalStore**; nó không đồng nghĩa `createEntityAdapter()` của `@ngrx/entity`.

### 1.1. Checklist phiên bản tại dự án thực

Khi triển khai vào một repository cụ thể, người học hoặc người tích hợp cần kiểm tra:

```powershell
# Chạy tại thư mục gốc dự án Angular thật, khi được phép:
npm ls @angular/core @ngrx/signals @ngrx/store @ngrx/operators rxjs
```

Hoặc xem file khai báo phụ thuộc và **lockfile thực sự được dùng khi cài** (`package-lock.json`, `pnpm-lock.yaml` hay `yarn.lock`). Sau đó:

1. Xác định phiên bản **đang được cài**, không chỉ khoảng version trong `package.json`.
2. Mở tài liệu API hoặc tài liệu migration tương ứng **cùng major version**; chú ý peer dependencies Angular/RxJS/TypeScript.
3. Xác nhận **tên symbol và đường import** của từng API trước khi copy snippet.
4. Chỉ bổ sung `withProps()`, `deepComputed()`, `withEntities()`, `withLinkedState()` hoặc tính năng mới khi package dự án thực sự có và cách dùng phù hợp.
5. Dùng biên dịch TypeScript, unit test và build của chính dự án để xác nhận, không suy từ screenshot hay ví dụ của một phiên bản khác.

> **Giới hạn của bài học:** Bài này không đọc manifest hay lockfile của dự án thực tế, nên **không khẳng định** dự án hiện đang dùng một phiên bản NgRx cụ thể. Mã minh họa sử dụng nhóm API SignalStore cốt lõi được tài liệu NgRx hiện hành mô tả; những API bổ sung được ghi chú là **cần đối chiếu phiên bản** trước khi tích hợp. Đây không phải một ma trận tương thích đã xác nhận cho mọi major version.

### 1.2. Bảng quyết định theo mức ổn định của nhu cầu

| Nhu cầu | API cần kiểm tra | Quy tắc lựa chọn |
| --- | --- | --- |
| Lưu state đối tượng | `signalStore()`, `withState()` | Nền tảng của bài |
| Dẫn xuất danh sách, tổng, selection | `withComputed()` và Angular `computed()` | Ưu tiên dẫn xuất, không lưu lặp |
| Thay đổi state qua phương thức | `withMethods()`, `patchState()` | Giữ quyền ghi trong store |
| Tải HTTP có hủy request cũ | `rxMethod()` từ `@ngrx/signals/rxjs-interop` | Xác nhận gói/đường import |
| Xử lý success/error của stream | `tapResponse()` từ `@ngrx/operators` theo tài liệu đang dùng | Kiểm tra import, signature theo version |
| Khởi động/dọn tài nguyên | `withHooks()` | Dùng khi vòng đời thuộc store |
| Chia sẻ dependency/Observable có tên | `withProps()` | Có thể thay bằng `inject()` trong `withMethods()` nếu phiên bản chưa hỗ trợ |
| Quản lý entity chuẩn hóa | `withEntities()` và các updater tương ứng | Không dùng method của `@ngrx/entity` nhầm cho SignalStore |
| Feature tùy biến dùng lại | `signalStoreFeature()` | Chỉ thêm khi có nhiều use case thật |

**Không nâng cấp package chỉ để dùng một tiện ích mới trong bài:** trước tiên quyết định kiến trúc trên API đã có, rồi đánh giá riêng chi phí và rủi ro migration nếu tính năng mới thật sự cần thiết.

## 2. Mô hình tinh thần: ba lớp trách nhiệm

Một SignalStore có thể được định nghĩa bằng các **features** được kết hợp theo thứ tự:

```ts
import {
  signalStore,
  withState,
  withComputed,
  withMethods
} from '@ngrx/signals';

export const ExampleStore = signalStore(
  withState({ count: 0 }),
  withComputed(({ count }) => ({
    doubled: computed(() => count() * 2)
  })),
  withMethods((store) => ({
    increment(): void {
      patchState(store, { count: store.count() + 1 });
    }
  }))
);
```

Đoạn này cần thêm import:

```ts
import { computed } from '@angular/core';
import { patchState } from '@ngrx/signals';
```

Ba loại thành phần:

| Feature | Câu hỏi | Kết quả điển hình |
| --- | --- | --- |
| `withState(initialState)` | “Dữ kiện nguồn nào phải tồn tại?” | `count: Signal<number>` |
| `withComputed(...)` | “Từ dữ kiện nguồn tính được điều gì?” | `doubled: Signal<number>` |
| `withMethods(...)` | “Ai được quyền thay đổi và bằng quy tắc nào?” | `increment(): void` |

Khi component inject store, nó **đọc Signal bằng cách gọi**:

```ts
const store = inject(ExampleStore);
const count = store.count();
const doubled = store.doubled();
store.increment();
```

**Không viết** `store.count.set(1)` chỉ vì `count` phát sinh từ state: với cấu hình state được bảo vệ, việc cập nhật là trách nhiệm của methods. Cấu hình bảo vệ state là chi tiết liên quan phiên bản; nguyên tắc nên giữ là **component không làm chủ thao tác patch state từ bên ngoài**.

### Thứ tự feature có ý nghĩa

Trong:

```ts
signalStore(
  withState(initialState),
  withComputed((store) => (/* ... */)),
  withMethods((store) => (/* ... */))
);
```

Mỗi feature phía sau có thể dùng các phần đã được thêm **trước đó**. Nếu `withComputed()` cần một property do `withProps()` cung cấp, đặt `withProps()` trước. Nếu `withMethods()` cần `visibleItems`, đặt `withComputed()` trước. Đừng định nghĩa cùng tên key cho state/computed/method: một số phiên bản có cảnh báo hoặc chính sách ghi đè member; thiết kế tên rõ ràng để không phụ thuộc hành vi collision.

## 3. Chọn dữ liệu nào phải nằm trong state

Ví dụ xuyên suốt là danh mục thiết bị cho thuê:

```ts
// equipment.models.ts
export type EquipmentAvailability =
  | 'available'
  | 'rented'
  | 'maintenance';

export interface Equipment {
  readonly id: string;
  readonly name: string;
  readonly dailyRateVnd: number;
  readonly availability: EquipmentAvailability;
}

export type AvailabilityFilter =
  | 'all'
  | EquipmentAvailability;

export type SortMode =
  | 'nameAsc'
  | 'priceAsc'
  | 'priceDesc';

export interface EquipmentFilter {
  readonly availability: AvailabilityFilter;
  readonly text: string;
}

export interface EquipmentCatalogState {
  readonly items: readonly Equipment[];
  readonly filter: EquipmentFilter;
  readonly sort: SortMode;
  readonly selectedId: string | null;
}
```

Lý do giữ từng field:

- `items`: dữ liệu thực thể đã được API hoặc dữ liệu mẫu cung cấp.
- `filter`: lựa chọn của user; không thể suy ra chỉ từ `items`.
- `sort`: lựa chọn thứ tự hiển thị; không phải thuộc tính của entity.
- `selectedId`: thiết bị user đang chọn; **không** lưu bản sao `selectedEquipment`.

Những giá trị **không cần** đưa vào writable state:

```text
filteredItems = filter(items, filterCriteria)
sortedItems   = sort(filteredItems, sortMode)
selectedItem  = items.find(item => item.id === selectedId)
visibleCount  = sortedItems.length
totalPageRate = sortedItems.reduce(...)
```

Chúng là **derived state**, phù hợp với `withComputed()`. Nguyên tắc này tương tự `computed()` của Angular và selector của NgRx Store, nhưng cách khai báo và ownership khác nhau.

### 3.1. Những dữ kiện không thể tính từ items

Nếu backend phân trang và trả `totalCount = 4830` trong khi `items.length = 20`, tổng server là **dữ kiện nguồn** phải được lưu riêng. Không định nghĩa `totalCount = items.length` rồi khẳng định có 20 thiết bị trên hệ thống.

Tương tự, `loading/error` không được suy từ `items.length === 0`: chưa tải, tải thất bại và tải thành công nhưng rỗng là ba trạng thái khác nhau.

### 3.2. Không mang đối tượng kỹ thuật vào state

State nên gồm plain data (object, array, string, number, boolean, null) khi có thể. Tránh lưu nguyên `HttpErrorResponse`, `Subscription`, `Observable`, `FormGroup` hoặc DOM event vào state. Chúng có vòng đời riêng và không phải dữ kiện nghiệp vụ cần render.

Ngay cả khi SignalStore không có cùng mọi runtime check của NgRx Store, điều đó không có nghĩa các đối tượng kỹ thuật trên trở thành state tốt.

## 4. `withState()`: state nguồn và DeepSignal

Khởi tạo store catalog:

```ts
// equipment-catalog.store.ts
import {
  signalStore, withState
} from '@ngrx/signals';
import {
  EquipmentCatalogState
} from './equipment.models';

const initialState: EquipmentCatalogState = {
  items: [],
  filter: { availability: 'all', text: '' },
  sort: 'nameAsc',
  selectedId: null
};

export const EquipmentCatalogStore = signalStore(
  withState(initialState)
);
```

Các state slices được đọc như Angular Signal:

```ts
const catalog = inject(EquipmentCatalogStore);
const items = catalog.items();
const filter = catalog.filter();
const availability = catalog.filter.availability();
const selectedId = catalog.selectedId();
```

Tài liệu NgRx SignalStore mô tả các **nested signals (DeepSignal)** cho object state, thường được tạo lười khi truy cập. Với `filter` là object ổn định, có thể đọc `store.filter.text()` trong các phiên bản hỗ trợ kiểu nested signals này. Với state dạng **union** hay có thể `null`, không nên mặc định mọi nhánh luôn expose property Signal con; cách an toàn khi đọc trạng thái phân biệt là `const load = store.load()` rồi narrow theo `load.kind`.

**Lưu ý tên:** `store.filter()` trả toàn object filter hiện hành; `store.filter.availability()` đọc một thuộc tính qua nested signal khi API version cung cấp. Không viết `store.filter().availability.set(...)` vì object đó là dữ liệu đọc từ state, không phải nơi được phép mutate.

### 4.1. Dùng state factory khi cần dữ liệu theo injection context

Một số phiên bản hỗ trợ factory của `withState()`:

```ts
import { InjectionToken, inject } from '@angular/core';
import { signalStore, withState } from '@ngrx/signals';

const INITIAL_CATALOG_FILTER =
  new InjectionToken<EquipmentFilter>(
    'Initial Equipment Filter',
    {
      factory: () => ({ availability: 'all', text: '' })
    }
  );

export const FilterStore = signalStore(
  withState(() => ({
    filter: inject(INITIAL_CATALOG_FILTER)
  }))
);
```

Đây là một **store minh họa riêng** cho state factory, không thêm vào cùng file triển khai với `EquipmentCatalogStore` trùng tên. Hãy kiểm tra signature của version đang cài trước khi dùng factory; không đặt network request hay đọc browser storage không được kiểm soát ngay trong initial-state factory, nhất là khi có SSR.

### 4.2. Phạm vi provider quyết định ai chia sẻ state

```ts
@Component({
  selector: 'app-equipment-catalog',
  standalone: true,
  providers: [EquipmentCatalogStore],
  template: '...'
})
export class EquipmentCatalogComponent {
  readonly store = inject(EquipmentCatalogStore);
}
```

Store ở `providers` của component có **vòng đời theo component**. Hai instance component độc lập không mặc nhiên chia sẻ state. Nếu muốn toàn ứng dụng cùng nhìn một catalog, có thể dùng cấu hình root khi API version hỗ trợ:

```ts
export const SharedCatalogStore = signalStore(
  { providedIn: 'root' },
  withState(initialState)
);
```

Không cung cấp đồng thời một store ở root và trong component rồi kỳ vọng mọi nơi cùng đọc một instance: provider ở scope gần hơn có thể tạo **instance khác**. Với SSR và ứng dụng đa tài khoản, tránh cache toàn cục ở biến module; xác định chính sách reset/partition state khi phiên người dùng thay đổi.

## 5. `withComputed()`: dữ liệu dẫn xuất, không sao chép state

Ta tách phép lọc và sort thành **hàm thuần** trước, để có thể test không cần Angular.

```ts
// equipment-catalog.view.ts
import {
  Equipment, EquipmentFilter, SortMode
} from './equipment.models';

export function visibleEquipment(
  items: readonly Equipment[],
  filter: EquipmentFilter,
  sort: SortMode
): readonly Equipment[] {
  const search = filter.text.trim().toLocaleLowerCase('vi-VN');

  const matching = items.filter(item => {
    const byAvailability =
      filter.availability === 'all' ||
      item.availability === filter.availability;
    const byName =
      search.length === 0 ||
      item.name.toLocaleLowerCase('vi-VN').includes(search);
    return byAvailability && byName;
  });

  return matching.sort((a, b) => {
    const primary =
      sort === 'nameAsc'
        ? a.name.localeCompare(b.name, 'vi-VN')
        : a.dailyRateVnd - b.dailyRateVnd;

    const direction = sort === 'priceDesc' ? -1 : 1;
    return primary === 0
      ? a.id.localeCompare(b.id)
      : direction * Math.sign(primary);
  });
}
```

`filter()` tạo **mảng mới**, vì vậy `matching.sort()` chỉ sửa mảng dẫn xuất, **không sửa mảng `items` từ Store**. Nếu không cần filter, vẫn không được gọi `items.sort()` trực tiếp. Ở ứng dụng đa ngôn ngữ, truyền locale thành input nếu locale có thể đổi; không gọi biến môi trường ẩn trong computed.

### 5.1. Khai báo computed từ state

```ts
// Đoạn bổ sung vào signalStore, sau withState.
import { computed } from '@angular/core';
import { withComputed } from '@ngrx/signals';
import { visibleEquipment } from './equipment-catalog.view';

withComputed((store) => ({
  visibleItems: computed(() =>
    visibleEquipment(
      store.items(),
      store.filter(),
      store.sort()
    )
  ),
  selectedItem: computed(() =>
    store.items().find(item =>
      item.id === store.selectedId()
    ) ?? null
  ),
  allItemsCount: computed(() => store.items().length)
}))
```

Với ví dụ nhỏ, `selectedItem` được dẫn xuất từ mảng. Khi collection lớn, có thể chuẩn hóa dữ liệu theo ID và lookup qua map/entity plugin; **selection vẫn nên giữ ID**, không sao chép object.

Nếu muốn dẫn xuất `visibleCount` từ `visibleItems`, có hai cách:

```ts
// Cách A: computed riêng từ state input (không phụ thuộc
// vào member được khai báo trong cùng object).
visibleCount: computed(() =>
  visibleEquipment(
    store.items(), store.filter(), store.sort()
  ).length
)
```

Cách A có thể tính filter/sort lại khi cả `visibleItems` và `visibleCount` được đọc; để tránh nhân đôi công việc, đặt **một feature computed tiếp theo** dùng `visibleItems` đã được định nghĩa trước:

```ts
signalStore(
  withState(initialState),
  withComputed((store) => ({
    visibleItems: computed(() =>
      visibleEquipment(
        store.items(), store.filter(), store.sort()
      )
    )
  })),
  withComputed((store) => ({
    visibleCount: computed(() => store.visibleItems().length)
  }))
);
```

**Không khai báo `visibleCount` trong cùng object mà cứ giả định biến `store.visibleItems` đã có**, bởi factory được thực thi trước khi kết quả của chính feature đó được thêm vào store. Thứ tự composition là một phần của thiết kế API.

### 5.2. Computed chỉ đọc, cache theo dependency

Angular `computed()` nhớ những Signal đã được đọc khi tính toán. Khi `items/filter/sort` không đổi, giá trị được memoize; khi một dependency đổi, computed có thể được tính lại trong lần đọc tiếp theo.

Không làm các việc sau trong computed:

```ts
// Anti-pattern: tạo side effect trong computed.
const bad = computed(() => {
  // http.get(...).subscribe(); // Không được.
  // localStorage.setItem('filter', ...); // Không được.
  // store.setFilter(...); // Không dùng computed để ghi state.
  return store.items().length;
});
```

Không dùng `Date.now()` trực tiếp trong computed để tạo countdown: thời gian trôi nhưng computed **không có Signal thời gian làm dependency** nên không tự cập nhật. Nếu UI cần đồng hồ, cung cấp nguồn clock Signal/Observable riêng và đưa nó thành dependency.

## 6. `withMethods()` và `patchState()`: cổng ghi dữ liệu có kiểm soát

Methods diễn đạt **ý định và quy tắc nghiệp vụ**, chẳng hạn “đổi bộ lọc”, “chọn thiết bị”, “cập nhật giá đã được server xác nhận” — không để component tự sửa fields.

```ts
// Các methods minh họa, thêm sau withState/withComputed.
import { patchState, withMethods } from '@ngrx/signals';

withMethods((store) => ({
  setFilter(filter: EquipmentFilter): void {
    patchState(store, { filter: { ...filter } });
  },

  setSearchText(text: string): void {
    patchState(store, (state) => ({
      filter: {
        ...state.filter,
        text
      }
    }));
  },

  setSort(sort: SortMode): void {
    patchState(store, { sort });
  },

  select(id: string | null): void {
    if (id !== null &&
        !store.items().some(item => item.id === id)) {
      return;
    }
    patchState(store, { selectedId: id });
  }
}))
```

### Vì sao patch nested object cần spread?

`patchState(store, { filter: ... })` thay **giá trị field `filter`**, không có nghĩa nó tự trộn mọi nested property theo chính sách bạn mong đợi. Với:

```ts
filter: {
  availability: 'all',
  text: ''
}
```

Đổi `text` nên tạo object `filter` mới còn giữ `availability`. Đừng dùng mã dạng `patchState(store, { filter: { text } })` nếu type/hợp đồng yêu cầu field availability; dù ép `as any` để qua compile, state có thể mất field quan trọng.

### Không mutate mảng/object đang được chia sẻ

```ts
// Anti-pattern:
// store.items().push(newItem);
// store.items()[0].dailyRateVnd = 90000;

// Cập nhật bất biến:
patchState(store, (state) => ({
  items: state.items.map(item =>
    item.id === updated.id ? { ...updated } : item
  )
}));
```

Với các phương thức có thể tác động tới nhiều state slices, một `patchState()` duy nhất có thể cập nhật đồng thời data và selected ID để giữ bất biến. Tuy nhiên, **đừng đưa mọi dẫn xuất như `visibleItems` trở lại state** chỉ để “đồng bộ”.

## 7. Ví dụ hoàn chỉnh: EquipmentCatalogStore đồng bộ

Đây là phiên bản kết hợp **state + computed + methods** dùng các API cốt lõi. Các import và type liên quan đã được định nghĩa ở phần 3 và 5.

```ts
// equipment-catalog.store.ts
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';
import {
  Equipment,
  EquipmentCatalogState,
  EquipmentFilter,
  SortMode
} from './equipment.models';
import {
  visibleEquipment
} from './equipment-catalog.view';

const initialState: EquipmentCatalogState = {
  items: [],
  filter: { availability: 'all', text: '' },
  sort: 'nameAsc',
  selectedId: null
};

export const EquipmentCatalogStore = signalStore(
  withState(initialState),

  withComputed((store) => ({
    visibleItems: computed(() =>
      visibleEquipment(
        store.items(),
        store.filter(),
        store.sort()
      )
    ),
    selectedItem: computed(() =>
      store.items().find(item =>
        item.id === store.selectedId()
      ) ?? null
    ),
    allItemsCount: computed(() => store.items().length)
  })),

  withComputed((store) => ({
    visibleCount: computed(() => store.visibleItems().length)
  })),

  withMethods((store) => ({
    replaceItems(items: readonly Equipment[]): void {
      patchState(store, (state) => ({
        items: items.map(item => ({ ...item })),
        selectedId:
          state.selectedId !== null &&
          items.some(item => item.id === state.selectedId)
            ? state.selectedId
            : null
      }));
    },

    setFilter(filter: EquipmentFilter): void {
      patchState(store, { filter: { ...filter } });
    },

    setSearchText(text: string): void {
      patchState(store, state => ({
        filter: { ...state.filter, text }
      }));
    },

    setSort(sort: SortMode): void {
      patchState(store, { sort });
    },

    select(id: string | null): void {
      if (id !== null &&
          !store.items().some(item => item.id === id)) {
        return;
      }
      patchState(store, { selectedId: id });
    },

    upsertConfirmed(item: Equipment): void {
      patchState(store, state => {
        const exists = state.items.some(old =>
          old.id === item.id
        );
        return {
          items: exists
            ? state.items.map(old =>
                old.id === item.id ? { ...item } : old
              )
            : [...state.items, { ...item }]
        };
      });
    },

    removeConfirmed(id: string): void {
      patchState(store, state => ({
        items: state.items.filter(item => item.id !== id),
        selectedId:
          state.selectedId === id ? null : state.selectedId
      }));
    }
  }))
);
```

### Phân tích trách nhiệm

| Member | Loại | Có thể thay đổi trực tiếp từ component? |
| --- | --- | --- |
| `items()` | State Signal | Không; thông qua methods |
| `filter()` và `filter.text()` | State/DeepSignal | Không; thông qua `setFilter/setSearchText` |
| `sort()` | State Signal | Không; thông qua `setSort` |
| `selectedId()` | State Signal | Không; thông qua `select` |
| `visibleItems()` | Computed Signal | Không; dẫn xuất |
| `visibleCount()` | Computed Signal | Không; dẫn xuất |
| `selectedItem()` | Computed Signal | Không; tìm từ `items+selectedId` |
| `replaceItems()`, `upsertConfirmed()` | Method | Có thể gọi, nhưng phải tuân thủ quy tắc dữ liệu đã được xác nhận |

Tên `upsertConfirmed` cố ý nhắc rằng **entity được cập nhật từ một nguồn đã xác nhận**. Ứng dụng thật nên đưa logic API/validation vào adapter riêng; methods không mặc định biến mọi object user nhập thành dữ liệu server đã chấp nhận.

### Hành vi selection khi entity thay đổi

Nếu EQ-30 đang được chọn và có giá 350.000 VND/ngày, `upsertConfirmed()` cập nhật giá EQ-30 thành 90.000. `selectedId()` vẫn là EQ-30, nhưng `selectedItem()` tự nhìn bản entity mới. Nếu gọi `removeConfirmed('EQ-30')`, selected ID được đưa về `null`; UI không giữ object đã xóa.

Nếu người dùng đổi filter làm EQ-30 bị ẩn, ví dụ trên **giữ selection** theo chính sách UX. Có thể thêm computed `isSelectionVisible` để biểu thị item được chọn có còn nằm trong `visibleItems()`; không buộc phải xóa selected ID chỉ vì item không hiển thị.

### Giới hạn của store đồng bộ này

Store chưa có HTTP hoặc lifecycle loading/error; `replaceItems()` chỉ nhận dữ liệu **đã có**. Đừng gọi method này trực tiếp với raw JSON chưa kiểm tra, và đừng biến `visibleItems` thành nơi gọi API để bù dữ liệu thiếu. Phần 10 sẽ bổ sung store bất đồng bộ riêng để minh họa `rxMethod()`.

## 8. Component đọc computed và gọi methods

```ts
// equipment-catalog.component.ts
import { Component, inject } from '@angular/core';
import {
  EquipmentCatalogStore
} from './equipment-catalog.store';

@Component({
  selector: 'app-equipment-catalog',
  standalone: true,
  providers: [EquipmentCatalogStore],
  template: `
    <button type="button" (click)="store.setFilter({
      availability: 'all', text: ''
    })">Tất cả</button>

    <button type="button" (click)="store.setFilter({
      availability: 'available', text: ''
    })">Còn hàng</button>

    <button type="button" (click)="store.setSort('priceAsc')">
      Giá tăng
    </button>

    <button type="button" (click)="store.setSort('priceDesc')">
      Giá giảm
    </button>

    <p>{{ store.visibleCount() }} / {{ store.allItemsCount() }}
      thiết bị đang được hiển thị.</p>

    @for (item of store.visibleItems(); track item.id) {
      <button
        type="button"
        (click)="store.select(item.id)">
        {{ item.name }} · {{ item.dailyRateVnd }} VND/ngày
      </button>
    } @empty {
      <p>Không có thiết bị khớp điều kiện lọc.</p>
    }

    @if (store.selectedItem(); as selected) {
      <aside>
        <h3>{{ selected.name }}</h3>
        <p>Giá: {{ selected.dailyRateVnd }} VND/ngày</p>
      </aside>
    }
  `
})
export class EquipmentCatalogComponent {
  readonly store = inject(EquipmentCatalogStore);
}
```

Đoạn component chỉ trình bày cách **đọc và gửi ý định**. Tại đây chưa có owner nạp dữ liệu; ứng dụng có thể gọi `replaceItems()` từ một facade hoặc tải từ API adapter theo quy tắc ở phần sau. Không nên để mỗi widget con cùng mở GET, vì đó là cách tạo nguồn trùng dù có SignalStore.

**Cần lưu ý về template:** Nếu template tăng độ phức tạp, hãy giữ handler ngắn trong component, tránh truyền một object mutable được chia sẻ và sửa trong event handler. Store methods nhận giá trị có kiểu để test độc lập.

## 9. So sánh withState, withComputed và withMethods với Angular Signals thuần

SignalStore **không thay thế bản chất của Angular Signals**. Nó cung cấp cấu trúc đóng gói và compose features cho một state owner:

| Angular Signals thuần | SignalStore | Điểm chung |
| --- | --- | --- |
| `signal(initial)` | `withState(initialState)` | State nguồn phản ứng |
| `computed(fn)` | `withComputed(() => ({...}))` | Giá trị dẫn xuất memoized |
| Method của service gọi `signal.set/update` | `withMethods()` + `patchState()` | Điều phối cập nhật có kiểm soát |
| `effect()` | `withHooks()` hoặc methods/RxJS theo nhu cầu | Quản lý tương tác với hệ thống ngoài |
| Service trong DI | Store do `signalStore()` tạo và inject | Scope theo provider |

**Không phải mọi ứng dụng cần SignalStore.** Một component có hai biến UI đơn giản có thể dùng `signal()`/`computed()` trực tiếp. SignalStore đem lại lợi ích khi có nhóm state/methods cần phối hợp, nhiều computed dùng chung, dữ liệu bất đồng bộ và ranh giới ownership cần kiểm thử.

Ngược lại, nếu ứng dụng đã dùng NgRx Store global và reducers/actions/Effects được tổ chức tốt, không cần chuyển toàn bộ sang SignalStore. Có thể dùng SignalStore cho **state cục bộ của tính năng**; phải xác định rõ nguồn sự thật để tránh cùng một entity được cập nhật độc lập trong cả hai hệ thống.

## 10. Bất đồng bộ: tách HTTP adapter khỏi state và computed

Một trang khác có ô tìm đơn thuê theo tên khách. Backend trả danh sách phân trang theo query. Với dữ liệu **chưa nạp**, không thể chỉ `computed()` rồi mong có dữ liệu server; cần một phương thức bất đồng bộ.

### 10.1. State mang đủ loading/error/success

```ts
// rentals-search.models.ts
export interface RentalSummary {
  readonly id: string;
  readonly customerName: string;
  readonly dailyRateVnd: number;
}

export interface RentalSearchQuery {
  readonly text: string;
  readonly page: number;
}

export interface RentalSearchPage {
  readonly items: readonly RentalSummary[];
  readonly totalCount: number;
  readonly page: number;
}

export type RentalLoad =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading'; readonly requestId: number }
  | { readonly kind: 'success'; readonly requestId: number }
  | {
      readonly kind: 'error';
      readonly requestId: number;
      readonly message: string;
    };

export interface RentalSearchState {
  readonly query: RentalSearchQuery;
  readonly page: RentalSearchPage | null;
  readonly load: RentalLoad;
}

export const initialRentalSearchState: RentalSearchState = {
  query: { text: '', page: 1 },
  page: null,
  load: { kind: 'idle' }
};
```

**Vì sao `page: null` ban đầu?** Vì chưa có response; nó khác `{items: [], totalCount:0}` do backend xác nhận là trang rỗng. `load` là union phân biệt trạng thái, giúp template không tự đoán loading từ length.

**Vì sao `requestId` là number?** Trong ví dụ, một instance store là owner duy nhất phát request; số thứ tự tăng đủ để tương quan các GET chồng nhau, gồm **hai lần Refresh cùng query**. Nếu nhiều instance/store có chung một slice, cần chính sách ID toàn cục hoặc key theo scope.

### 10.2. HTTP adapter trả domain data và xác thực runtime

```ts
// rentals-search.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import {
  RentalSearchPage, RentalSearchQuery
} from './rentals-search.models';
import {
  decodeRentalSearchPage
} from './rentals-search.decoder';

@Injectable({ providedIn: 'root' })
export class RentalsSearchApi {
  private readonly http = inject(HttpClient);

  search(query: RentalSearchQuery): Observable<RentalSearchPage> {
    return this.http.get<unknown>('/api/rentals/search', {
      params: {
        q: query.text,
        page: query.page
      }
    }).pipe(
      map(raw => decodeRentalSearchPage(raw))
    );
  }
}
```

`decodeRentalSearchPage()` là hàm decoder phụ thuộc schema API thực, được định nghĩa cụ thể ở đây:

```ts
// rentals-search.decoder.ts
import {
  RentalSearchPage, RentalSummary
} from './rentals-search.models';

function isObject(value: unknown): value is Record<string, unknown> {
  return value !== null &&
    typeof value === 'object' &&
    !Array.isArray(value);
}

function decodeSummary(value: unknown): RentalSummary {
  if (!isObject(value) ||
      typeof value['id'] !== 'string' ||
      value['id'].length === 0 ||
      typeof value['customerName'] !== 'string' ||
      typeof value['dailyRateVnd'] !== 'number' ||
      !Number.isSafeInteger(value['dailyRateVnd']) ||
      value['dailyRateVnd'] < 0) {
    throw new Error('Rental item API response không hợp lệ.');
  }

  return {
    id: value['id'],
    customerName: value['customerName'],
    dailyRateVnd: value['dailyRateVnd']
  };
}

export function decodeRentalSearchPage(
  value: unknown
): RentalSearchPage {
  if (!isObject(value) ||
      !Array.isArray(value['items']) ||
      typeof value['totalCount'] !== 'number' ||
      !Number.isSafeInteger(value['totalCount']) ||
      value['totalCount'] < 0 ||
      typeof value['page'] !== 'number' ||
      !Number.isSafeInteger(value['page']) ||
      value['page'] < 1) {
    throw new Error('Rental page API response không hợp lệ.');
  }

  return {
    items: value['items'].map(decodeSummary),
    totalCount: value['totalCount'],
    page: value['page']
  };
}
```

Điều này nhấn mạnh `HttpClient.get<T>()` không xác minh JSON khi chạy. Nếu server trả `dailyRateVnd: "120000"`, decoder từ chối thay vì cho chuỗi lọt vào Store. Thất bại decode được xử lý như error của request, **không biến thành success với mảng rỗng**.

## 11. `rxMethod()`: methods nhận input và điều phối Observable

Theo API hiện hành, `rxMethod` được import từ `@ngrx/signals/rxjs-interop`. Phương thức tạo bởi `rxMethod` có thể nhận giá trị đầu vào và điều phối luồng RxJS; trong những phiên bản hỗ trợ, nó cũng nhận Signal/Observable làm nguồn đầu vào. Để code minh họa dễ kiểm thử, dưới đây gọi method với **giá trị query tường minh** khi user submit.

### 11.1. Store hoàn chỉnh tải danh sách

```ts
// rentals-search.store.ts
import { computed, inject } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import { pipe, switchMap } from 'rxjs';
import {
  RentalSearchQuery,
  initialRentalSearchState
} from './rentals-search.models';
import { RentalsSearchApi } from './rentals-search.api';

export const RentalsSearchStore = signalStore(
  withState(initialRentalSearchState),

  withComputed((store) => ({
    isLoading: computed(() => store.load().kind === 'loading'),
    items: computed(() => store.page()?.items ?? []),
    totalCount: computed(() => store.page()?.totalCount ?? null),
    isEmpty: computed(() =>
      store.load().kind === 'success' &&
      (store.page()?.items.length ?? 0) === 0
    )
  })),

  withMethods((store, api = inject(RentalsSearchApi)) => {
    let nextRequestId = 0;

    return {
      loadByQuery: rxMethod<RentalSearchQuery>(
        pipe(
          switchMap((query) => {
            const requestId = ++nextRequestId;

            patchState(store, {
              query: { ...query },
              page: null,
              load: {
                kind: 'loading' as const,
                requestId
              }
            });

            return api.search(query).pipe(
              tapResponse({
                next: page => {
                  const current = store.load();
                  if (current.kind !== 'loading' ||
                      current.requestId !== requestId) {
                    return;
                  }

                  patchState(store, {
                    page: {
                      ...page,
                      items: [...page.items]
                    },
                    load: {
                      kind: 'success' as const,
                      requestId
                    }
                  });
                },
                error: (_error: unknown) => {
                  const current = store.load();
                  if (current.kind !== 'loading' ||
                      current.requestId !== requestId) {
                    return;
                  }

                  patchState(store, {
                    load: {
                      kind: 'error' as const,
                      requestId,
                      message: 'Không tải được danh sách đơn thuê.'
                    }
                  });
                }
              })
            );
          })
        )
      )
    };
  })
);
```

**Hành vi theo thời gian:**

```text
User gửi query A
  → loadByQuery(A)
  → requestId = 1, state.loading(1)
  → HTTP A

User gửi query B trước khi A xong
  → switchMap unsubscribe HTTP A
  → requestId = 2, state.loading(2)
  → HTTP B

HTTP B thành công
  → if current.requestId === 2
  → patch page(B), state.success(2)

Nguồn cũ cố phát A sau đó
  → subscription A đã bị hủy, không cập nhật page
```

### 11.2. Tại sao kết hợp switchMap và requestId guard?

- `switchMap` xác lập semantics **latest request wins** cho GET danh sách. Nó hủy subscription của nhánh trước.
- Guard `current.requestId === requestId` ngăn callback/action từ một nguồn khác hoặc đường code cũ ghi vào state không còn phù hợp.
- Hai lần gọi `loadByQuery` với **cùng query** vẫn được phép thực hiện hai lượt vì ví dụ **không đặt `distinctUntilChanged()`**. Đây là hành vi cần cho nút Refresh cùng bộ lọc.
- `tapResponse()` giúp xử lý `next/error` của inner Observable theo API tương ứng, không để lỗi HTTP bình thường giết toàn bộ phương thức và ngăn lượt tìm tiếp theo.
- State query được cập nhật **ngay khi request bắt đầu**; page cũ được xóa trong ví dụ để không hiển thị nhầm kết quả A dưới query B.

**Giới hạn:** Unsubscribe GET ở client không chứng minh backend đã hủy xử lý. Với mutation như POST tạo đơn hoặc thanh toán, đừng dùng `switchMap` rồi giả định hủy an toàn; cần semantics xử lý riêng và idempotency/version ở server.

### 11.3. Không tự tạo vòng phản ứng khi feed Signal vào rxMethod

Một số ví dụ chính thức gọi `store.loadByQuery(store.query)`, cho phép rxMethod theo dõi Signal. Cách đó hợp lý nếu **query là đầu vào nguồn độc lập** và method không tạo một vòng tự kích hoạt.

Trong ví dụ trên, chính `loadByQuery` có `patchState(store, { query: {...query} })`. Nếu cùng lúc truyền `store.query` làm Signal đầu vào cho rxMethod, việc patch một object query mới trong pipeline có thể khiến Signal phát lại và gây request lặp. Vì vậy **chỉ gọi method với query value khi user yêu cầu**, hoặc thiết kế hai methods riêng: một method cập nhật query nguồn, một rxMethod theo dõi query mà không ghi lại query đó.

```ts
// Gọi có chủ đích, phù hợp với store ở trên.
store.loadByQuery({ text: 'máy ảnh', page: 1 });

// Không dùng đồng thời với logic patch query trên một cách mù quáng:
// store.loadByQuery(store.query);
```

### 11.4. Nếu dự án chưa dùng rxMethod?

Với phiên bản hoặc kiến trúc không có `rxMethod`, có thể dùng một **service/facade** quản lý Observable và lifecycle, rồi gọi các methods đồng bộ của SignalStore để cập nhật state. Không tự thay `rxMethod` bằng `subscribe()` rải rác trong mỗi component mà không có cleanup.

Nếu dùng Promise-based method thay cho Observable:

```ts
// Phác thảo: có async service trả Promise.
async function loadOnce(query: RentalSearchQuery): Promise<void> {
  patchState(store, {
    query,
    page: null,
    load: { kind: 'loading', requestId: 1 }
  });
  try {
    const page = await api.searchOnce(query);
    // Cần guard phiên bản / requestId trước khi ghi kết quả.
    patchState(store, {
      page,
      load: { kind: 'success', requestId: 1 }
    });
  } catch {
    patchState(store, {
      load: {
        kind: 'error',
        requestId: 1,
        message: 'Không tải được.'
      }
    });
  }
}
```

Đây là **phác thảo so sánh**, không phải mã hoàn chỉnh: `store`, `api.searchOnce()` và requestId giả định. Promise không tự hủy hoạt động khi query đổi, nên phải có guard và nếu API hỗ trợ thì kết hợp `AbortController`. Tránh dùng mẫu này cho concurrent requests trước khi bổ sung một bộ quản lý request ID thực.

## 12. Component tải dữ liệu và hiển thị bằng SignalStore

```ts
// rentals-search.component.ts
import { Component, inject, signal } from '@angular/core';
import { RentalsSearchStore } from './rentals-search.store';

@Component({
  selector: 'app-rentals-search',
  standalone: true,
  providers: [RentalsSearchStore],
  template: `
    <label>
      Tên khách:
      <input
        [value]="searchText()"
        (input)="updateText($event)"
      />
    </label>
    <button type="button" (click)="search()">Tìm</button>
    <button type="button" (click)="refresh()">Tải lại</button>

    @let load = store.load();
    @switch (load.kind) {
      @case ('idle') {
        <p>Nhập tên khách để tìm.</p>
      }
      @case ('loading') {
        <p role="status">Đang tải...</p>
      }
      @case ('error') {
        <p role="alert">{{ load.message }}</p>
      }
      @case ('success') {
        @for (rental of store.items(); track rental.id) {
          <p>{{ rental.id }} · {{ rental.customerName }}</p>
        } @empty {
          <p>Không có kết quả phù hợp.</p>
        }
        <p>Tổng số bản ghi: {{ store.totalCount() }}</p>
      }
    }
  `
})
export class RentalsSearchComponent {
  readonly store = inject(RentalsSearchStore);
  readonly searchText = signal('');

  updateText(event: Event): void {
    const input = event.target as HTMLInputElement | null;
    this.searchText.set(input?.value ?? '');
  }

  search(): void {
    this.store.loadByQuery({
      text: this.searchText().trim(),
      page: 1
    });
  }

  refresh(): void {
    this.store.loadByQuery(this.store.query());
  }
}
```

**Phân biệt ba nguồn:**

1. `searchText` là **draft UI cục bộ** đang được nhập, chưa chắc là query đã submit.
2. `store.query()` là **query đã được gửi yêu cầu**, nên dùng khi Refresh.
3. `store.page()` là **kết quả response** cho request đã hoàn tất, không dùng làm nguồn để tự sinh query.

Việc giữ draft text riêng **không phải lưu trùng dữ liệu**: draft có vòng đời và ý nghĩa khác với query đã submit. Nếu sản phẩm muốn tự tìm khi gõ, có thể dùng `rxMethod()` với `debounceTime` và Signal đầu vào, nhưng cần quyết định rõ thời điểm patch query và tránh vòng phản ứng như phần 11.3.

## 13. Xử lý thành công, lỗi, rỗng và refresh đúng nghĩa

Giả sử server trả:

```json
{
  "items": [],
  "totalCount": 0,
  "page": 1
}
```

Đây là **success rỗng**, không phải failure. Store sau khi map có:

```text
load.kind = "success"
page.items = []
page.totalCount = 0
isEmpty() = true
```

Nếu HTTP 503 hoặc body sai contract, Store chuyển:

```text
load.kind = "error"
page = null
isEmpty() = false
```

Nhờ đó template hiển thị “Không có kết quả” **chỉ khi server đã xác nhận thành công**. Việc UI đưa trạng thái error vào cùng mảng rỗng sẽ làm mất ý nghĩa nghiệp vụ và khiến nút Retry khó đặt đúng.

### 13.1. Tránh trộn tổng server và số mục trang

| Giá trị | Ví dụ | Nguồn |
| --- | ---: | --- |
| `store.items().length` | 2 | Mảng mục của trang hiện hành |
| `store.totalCount()` | 42 | Metadata do server trả |
| Tổng tiền của hai mục hiện có | 290.000 VND | Computed từ hai mục |
| Tổng tiền của **toàn bộ 42 mục** | Chưa biết | Cần số liệu server nếu không tải toàn bộ |

Không xây `withComputed(() => ({totalCount: items().length}))` nếu API chỉ trả một trang.

### 13.2. Khi nên giữ dữ liệu cũ trong lúc refresh

Ví dụ trên chọn `page: null` ngay khi loading để tránh hiển thị trang A như dữ liệu của query B. Một ứng dụng muốn *stale-while-revalidate* có thể giữ `lastSuccessPage` kèm `queryKey` của snapshot và load state riêng. Khi query đổi, UI phải biết snapshot đang hiển thị thuộc **query nào**; không giả vờ một trang cũ là kết quả mới.

### 13.3. Retry không dùng mã request cũ

Với `loadByQuery(this.store.query())`, mỗi lần gọi tạo `requestId` mới. Nếu `distinctUntilChanged` được thêm vào pipeline, nó có thể chặn retry cùng query. Khi cần cả dedup và refresh, hãy dùng trigger riêng (revision) hoặc phân biệt action/request type, thay vì trộn hai ý nghĩa.

## 14. `withHooks()` và lifecycle của store

Store có thể có hook vòng đời như `onInit` và `onDestroy` khi API version hỗ trợ. Ví dụ dưới đây chỉ minh họa **tự tải một lần lúc store được cung cấp**, thay cho việc component chủ động gọi method:

```ts
import { withHooks } from '@ngrx/signals';

// Đặt vào cuối các features của RentalsSearchStore nếu
// muốn tự tải khi instance được khởi tạo:
withHooks({
  onInit(store) {
    store.loadByQuery({ text: '', page: 1 });
  },
  onDestroy() {
    // Không cần tạo subscription thủ công cho rxMethod
    // ở ví dụ nếu lifecycle do rxMethod/store sở hữu.
  }
})
```

**Không cần vừa dùng `onInit()` tự tải, vừa để component `constructor` gọi một load giống hệt**: điều đó có thể tạo request thừa (lượt trước bị cancel, lượt sau mở lại). Chọn **một owner** khởi động.

Nếu bạn dùng một subscription **tự tạo** trong hook, nó phải được cleanup theo cơ chế phù hợp với phiên bản Angular/NgRx, ví dụ `DestroyRef` hoặc cleanup trong `onDestroy`. Không đồng nhất mọi subscribe do store tạo với rxMethod lifecycle tự quản lý.

### Phạm vi store và vòng đời request

- **Component-provided store:** mỗi component có một instance, thuận tiện cho filter/draft/request cục bộ; khi hủy component, store và resource gắn với injection context được dọn theo cơ chế thư viện.
- **Route-provided store:** các component trong cùng route có thể chia sẻ instance khi provider được đặt ở cấp route.
- **Root-provided store:** dùng chung qua nhiều route, nhưng phải tự xác định reset khi logout/account switch và tránh giữ cache không giới hạn.

Một GET được unsubscribe ở client khi store bị hủy hoặc query đổi **không chứng minh server đã dừng xử lý một mutation**. Dùng chính sách idempotency/version của backend cho tác vụ có tác động ghi.

## 15. Các API mở rộng và rủi ro lệch phiên bản

Các API mở rộng giúp xây SignalStore lớn hơn, nhưng **không phải điều kiện để viết một SignalStore đúng**.

### 15.1. `withProps()`: gom dependencies hoặc custom properties

Ở một số phiên bản, có thể thêm dependency đã inject qua `withProps()`:

```ts
import { inject } from '@angular/core';
import {
  signalStore, withProps, withState
} from '@ngrx/signals';

export const WithPropsExampleStore = signalStore(
  withState({ count: 0 }),
  withProps(() => ({
    _clock: inject(CLOCK)
  }))
);
```

Đây là **minh họa riêng**, `CLOCK` là InjectionToken kiểu Clock giả định đã được định nghĩa. Dấu gạch dưới thể hiện ý định dùng nội bộ trong quy ước tên, **không phải cơ chế bảo mật**. Nếu version chưa có `withProps()`, có thể inject dependency trực tiếp trong factory của `withMethods()` theo mẫu:

```ts
withMethods((store, clock = inject(CLOCK)) => ({
  recordSnapshot(): void {
    // Tạo timestamp ngoài computed và đưa vào state khi cần.
    patchState(store, { lastSnapshotIso: clock.nowIso() });
  }
}))
```

Đoạn method này giả định state có `lastSnapshotIso` và Clock port; dùng để chỉ ra ranh giới side effect, không phải file chạy độc lập. Không đọc `Date.now()` trong `withComputed()` rồi kỳ vọng computed cập nhật khi thời gian trôi.

### 15.2. `withEntities()`: quản lý tập entity lớn

Nếu catalog có hàng nghìn thiết bị và cần upsert/update/delete theo ID thường xuyên, xem plugin **`@ngrx/signals/entities`** trong phiên bản đã cài. Nó cung cấp cách chuẩn hóa và các updater theo API của SignalStore.

**Không dùng lẫn**:

```text
NgRx Store/Entity:
  @ngrx/entity → createEntityAdapter(), EntityState<T>

NgRx SignalStore Entities:
  @ngrx/signals/entities → withEntities(), updater tương ứng
```

Một tài liệu NgRx mới có thể dùng `setAllEntities`, `addEntity` hoặc named collection; dự án bản cũ có thể khác signature. Không copy action/reducer adapter của `@ngrx/entity` vào `patchState()` rồi giả định kiểu StateSource tương thích. Với dataset nhỏ, `items: readonly Equipment[]` và computed ở phần 7 đã đủ.

### 15.3. `withLinkedState()`, `deepComputed()` và custom feature

Một số phiên bản hiện hành có tính năng dẫn xuất/sắp xếp feature nâng cao. Chúng có thể hỗ trợ:

- Dữ liệu dẫn xuất có liên hệ giữa source và lựa chọn local.
- Truy cập nested computed phức tạp.
- Đóng gói nhóm state/computed/methods lặp lại ở nhiều store.

Trước khi áp dụng, xác định **vấn đề cụ thể** mà API cơ bản không giải quyết được, kiểm tra signature theo phiên bản và viết test migration. Không chuyển `selectedItem` — vốn có thể tính đơn giản từ `selectedId+items` — sang một writable copy chỉ vì có tính năng mới.

## 16. Quyết định phạm vi Store: local, route hay root?

| Tình huống | Scope thường hợp lý | Lưu ý |
| --- | --- | --- |
| Filter/sort bảng chỉ dùng trong một component | Component | Hủy state khi đóng bảng |
| Trang chi tiết nhiều component con chia sẻ một draft | Route/feature | Không tạo một instance ở từng con |
| Giỏ hàng dùng xuyên nhiều route | Root hoặc feature owner chung | Reset theo phiên người dùng |
| Cache entity giữa route | Store global hoặc repository chung | Key, TTL, invalidation, account isolation |
| Tìm kiếm có query và request riêng của mỗi tab | Mỗi tab một instance | Tránh tab A hủy GET của tab B |

**Vấn đề thường gặp:** hai component cùng inject một store được `providedIn:'root'` thì cùng ghi `query`, vì thế `switchMap` của một instance có thể coi request từ component B là “yêu cầu mới nhất” và hủy GET A. Điều này đúng nếu cả hai đang chia sẻ **một query duy nhất**; sai nếu hai widget phải hoạt động độc lập. Chọn DI scope dựa vào **quyền sở hữu state**, không vì root tiện inject.

## 17. Kiểm thử state, computed và methods không cần HTTP

Mã `EquipmentCatalogStore` ở phần 7 có thể test bằng TestBed với instance component-level:

```ts
// equipment-catalog.store.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  EquipmentCatalogStore
} from './equipment-catalog.store';
import { Equipment } from './equipment.models';

const equipmentFixtures: readonly Equipment[] = [
  {
    id: 'EQ-10', name: 'Máy ảnh',
    dailyRateVnd: 180000, availability: 'available'
  },
  {
    id: 'EQ-20', name: 'Máy chiếu',
    dailyRateVnd: 120000, availability: 'rented'
  },
  {
    id: 'EQ-30', name: 'Máy ảnh chuyên dụng',
    dailyRateVnd: 350000, availability: 'available'
  }
];

describe('EquipmentCatalogStore', () => {
  let store: InstanceType<typeof EquipmentCatalogStore>;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [EquipmentCatalogStore]
    });
    store = TestBed.inject(EquipmentCatalogStore);
    store.replaceItems(equipmentFixtures);
  });

  it('đổi filter và sort không xóa dữ liệu gốc', () => {
    const before = store.items();

    store.setFilter({
      availability: 'available',
      text: ''
    });
    store.setSort('priceDesc');

    expect(store.visibleItems().map(item => item.id))
      .toEqual(['EQ-30', 'EQ-10']);
    expect(store.items()).toBe(before);
    expect(store.allItemsCount()).toBe(3);
    expect(store.visibleCount()).toBe(2);
  });

  it('selection theo ID luôn nhìn bản cập nhật mới', () => {
    store.select('EQ-30');
    expect(store.selectedItem()?.dailyRateVnd).toBe(350000);

    store.upsertConfirmed({
      ...equipmentFixtures[2],
      dailyRateVnd: 90000
    });

    expect(store.selectedId()).toBe('EQ-30');
    expect(store.selectedItem()?.dailyRateVnd).toBe(90000);
  });

  it('xóa item đang chọn thì dọn selection', () => {
    store.select('EQ-30');
    store.removeConfirmed('EQ-30');
    expect(store.selectedId()).toBeNull();
    expect(store.selectedItem()).toBeNull();
  });

  it('không nhận selectedId không tồn tại', () => {
    store.select('EQ-404');
    expect(store.selectedId()).toBeNull();
  });

  it('thay toàn danh mục giữ selection nếu ID vẫn có', () => {
    store.select('EQ-10');
    store.replaceItems([equipmentFixtures[0]]);
    expect(store.selectedId()).toBe('EQ-10');
    store.replaceItems([]);
    expect(store.selectedId()).toBeNull();
  });
});
```

Các test khẳng định:

- `withComputed()` dẫn xuất đúng từ filter/sort.
- `setFilter/setSort` không mutate `items`.
- `selectedItem()` là computed, không phải object copy lỗi thời.
- Methods thực thi các quy tắc hợp lệ, kể cả khi entity bị xóa.

**TypeScript lưu ý:** `EquipmentCatalogStore` do `signalStore()` tạo là injectable type/constructor; cách viết `InstanceType<typeof EquipmentCatalogStore>` minh họa type instance khi API cho phép, nhưng test đơn giản cũng có thể để TypeScript suy kiểu từ `TestBed.inject()`. Khi version/library declaration khác nhau, ưu tiên inference từ injection hơn là ép một kiểu thủ công.

## 18. Kiểm thử rxMethod, lỗi và response đến sai thứ tự

Với `RentalsSearchStore`, ta có thể giả lập API bằng `Subject` để điều khiển chính xác thứ tự. Không cần network hoặc delay thật:

```ts
// rentals-search.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import {
  RentalsSearchStore
} from './rentals-search.store';
import { RentalsSearchApi } from './rentals-search.api';
import {
  RentalSearchPage,
  RentalSearchQuery
} from './rentals-search.models';

describe('RentalsSearchStore - rxMethod', () => {
  let store: InstanceType<typeof RentalsSearchStore>;
  let streams: Subject<RentalSearchPage>[];
  let requested: RentalSearchQuery[];

  beforeEach(() => {
    streams = [];
    requested = [];

    const fakeApi = {
      search(query: RentalSearchQuery) {
        requested.push(query);
        const stream = new Subject<RentalSearchPage>();
        streams.push(stream);
        return stream.asObservable();
      }
    };

    TestBed.configureTestingModule({
      providers: [
        RentalsSearchStore,
        { provide: RentalsSearchApi, useValue: fakeApi }
      ]
    });
    store = TestBed.inject(RentalsSearchStore);
  });

  afterEach(() => {
    streams.forEach(stream => stream.complete());
  });

  it('chỉ hiển thị response của query mới nhất', () => {
    store.loadByQuery({ text: 'A', page: 1 });
    const old = streams[0];

    store.loadByQuery({ text: 'B', page: 1 });
    const current = streams[1];

    current.next({
      items: [{
        id: 'R-B',
        customerName: 'B',
        dailyRateVnd: 150000
      }],
      totalCount: 5,
      page: 1
    });

    old.next({
      items: [{
        id: 'R-A',
        customerName: 'A',
        dailyRateVnd: 100000
      }],
      totalCount: 1,
      page: 1
    });

    expect(store.load().kind).toBe('success');
    expect(store.items().map(item => item.id)).toEqual(['R-B']);
    expect(store.totalCount()).toBe(5);
    expect(store.query().text).toBe('B');
    expect(requested.length).toBe(2);
  });

  it('lỗi không ngăn retry cùng query', () => {
    const query = { text: 'máy ảnh', page: 1 };

    store.loadByQuery(query);
    streams[0].error(new Error('HTTP 503'));
    expect(store.load().kind).toBe('error');
    expect(store.isEmpty()).toBe(false);

    store.loadByQuery(query);
    streams[1].next({
      items: [],
      totalCount: 0,
      page: 1
    });

    expect(store.load().kind).toBe('success');
    expect(store.isEmpty()).toBe(true);
    expect(store.totalCount()).toBe(0);
    expect(requested.length).toBe(2);
  });
});
```

Trong các phiên bản RxJS/NgRx có lịch phát khác nhau, có thể cần đồng bộ một microtask hoặc dùng công cụ testing tương ứng trước khi kiểm `streams[n]`. Không dùng `setTimeout()` ngẫu nhiên để tạo race. Với `Subject`, việc gọi `old.next()` sau khi `switchMap` đã unsubscribe giúp chứng minh **kết quả cũ không còn được store nhận**; nó không chứng minh backend hủy một mutation đã nhận.

### Đừng chỉ test “thành công”

Một bộ test hữu ích cho store bất đồng bộ gồm:

| Ca | Kết quả cần xác nhận |
| --- | --- |
| Lần đầu chưa load | `load.kind = idle`, `page = null` |
| Requested A | `loading` với request ID mới, `page = null` |
| B đến khi A đang chờ | A bị unsubscribe, B là request hiện hành |
| B thành công, A cố phát sau | Chỉ dữ liệu B được hiển thị |
| HTTP 503 | `error`, message an toàn, không kẹt loading |
| Retry cùng query sau lỗi | Có request mới, có thể chuyển sang success |
| HTTP 200 với mảng rỗng | `success` và `isEmpty = true` |
| JSON sai kiểu ở decoder | `error`, không giả danh sách rỗng |
| Component/store bị hủy | Không tiếp tục cập nhật state đã hủy |
| GET bị unsubscribe | Kiểm tra phía client, không suy backend đã rollback |

## 19. Kiểm thử HTTP contract với HttpTestingController

Unit test ở phần 18 giả lập API service; còn contract endpoint và decoder cần test riêng:

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import {
  RentalsSearchApi
} from './rentals-search.api';

describe('RentalsSearchApi', () => {
  let api: RentalsSearchApi;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RentalsSearchApi,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    api = TestBed.inject(RentalsSearchApi);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('gửi đúng query và giữ totalCount của backend', () => {
    let total: number | null = null;
    api.search({ text: 'máy ảnh', page: 2 })
      .subscribe(page => {
        total = page.totalCount;
      });

    const req = httpMock.expectOne(request =>
      request.method === 'GET' &&
      request.url === '/api/rentals/search' &&
      request.params.get('q') === 'máy ảnh' &&
      request.params.get('page') === '2'
    );

    req.flush({
      items: [{
        id: 'R-105',
        customerName: 'Hà Nguyễn',
        dailyRateVnd: 180000
      }],
      totalCount: 42,
      page: 2
    });

    expect(total).toBe(42);
  });

  it('body sai schema phải phát error', () => {
    let failure: unknown;
    api.search({ text: '', page: 1 }).subscribe({
      error: error => { failure = error; }
    });

    httpMock.expectOne(request =>
      request.url === '/api/rentals/search' &&
      request.params.get('page') === '1'
    ).flush({
      items: [{
        id: 'R-1',
        customerName: 'Khách',
        dailyRateVnd: '180000'
      }],
      totalCount: 1,
      page: 1
    });

    expect(failure).toBeDefined();
  });
});
```

Test adapter không cần SignalStore; test store không cần HTTP thật. Khi tích hợp thực tế, thêm test Store + adapter để xác nhận một sự kiện user chỉ tạo **một GET theo owner** và sự kiện filter client-only không vô tình gọi lại network.

## 20. Chọn sai API và các anti-pattern thường gặp

| Vấn đề | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Copy `withProps/withLinkedState` từ docs mới mà version dự án chưa có | Lỗi import hoặc type | Kiểm tra phiên bản và tài liệu tương ứng; dùng API core nếu đủ |
| Nhầm `@ngrx/entity` với `@ngrx/signals/entities` | Adapter/updater không phù hợp | Chọn đúng package cho Store đang dùng |
| Dùng `withComputed` để gọi HTTP | Side effect trong phép tính, request trùng | HTTP ở method/service với ownership rõ |
| Dùng `effect()` để chép computed vào writable state | Hai nguồn sự thật, dễ vòng update | Đọc computed trực tiếp |
| Mutate `store.items()` | Cache Signal không theo dõi mutation như kỳ vọng | `patchState` với object/mảng mới |
| `patchState({ filter: { text } })` làm mất field khác | Nested object thiếu dữ kiện | Spread `...state.filter` |
| Store có `items=[]` mà không có load state | Không phân biệt chưa tải/rỗng/lỗi | Union idle/loading/success/error |
| Dùng `items.length` làm tổng server | Sai khi backend phân trang | Giữ `totalCount` từ response |
| `selectedItem` là writable object copy | Lỗi thời khi entity cập nhật | Giữ selectedId, computed selectedItem |
| Dùng `rxMethod(store.query)` rồi trong pipeline patch query bằng object mới | Có thể tạo vòng tự kích hoạt | Một nguồn query và một hướng cập nhật |
| `distinctUntilChanged` chặn mọi Refresh cùng query | User không thể tải lại | Trigger refresh/revision hoặc bỏ distinct khi cần |
| Lỗi HTTP làm outer stream complete | Những lần tìm sau không chạy | `tapResponse`/catchError ở inner |
| Dùng `switchMap` cho POST và tưởng server hủy | Có thể bỏ theo dõi mutation còn chạy | Semantics mutation + idempotency/version |
| Mọi component cung cấp Store riêng dù cần chia sẻ | Nhiều state và GET trùng | Đặt provider đúng scope |
| Store root cho hai bộ lọc đáng ra độc lập | Query B hủy request của widget A | Scope store theo owner hoặc cache theo key |
| Dùng method từ UI để đưa raw JSON không validate | Data sai kiểu vào state | Decoder tại API adapter |
| Lưu timestamp qua `Date.now()` trong computed | Giá trị không tự đổi theo giờ | Clock Signal/source riêng |
| Viết tests gắn chặt timing ngẫu nhiên | Flaky khi CI/Angular version đổi | Subject, fake API, TestBed task flushing |
| Bật tắt `protectedState` chỉ để patch từ component | Phá encapsulation | Giữ methods là cổng ghi |

## 21. Bài thực hành: bảng thiết bị có filter, sort và tìm kiếm từ server

Một dashboard cho thuê thiết bị có danh mục client:

| ID | Thiết bị | Giá VND/ngày | Trạng thái |
| --- | --- | ---: | --- |
| EQ-101 | Máy ảnh A | 180.000 | available |
| EQ-102 | Máy chiếu B | 120.000 | rented |
| EQ-103 | Máy ảnh C | 350.000 | available |
| EQ-104 | Đèn LED D | 90.000 | maintenance |
| EQ-105 | Máy chiếu E | 250.000 | available |

Màn hình còn có ô “Tìm đơn thuê trên server” theo tên khách với phân trang. Backend trả:

```json
{
  "items": [
    {
      "id": "R-201",
      "customerName": "Mai An",
      "dailyRateVnd": 180000
    },
    {
      "id": "R-202",
      "customerName": "Minh Châu",
      "dailyRateVnd": 250000
    }
  ],
  "totalCount": 41,
  "page": 2
}
```

### Yêu cầu

1. Xác minh phiên bản thực tế của `@ngrx/signals` và các package Angular/RxJS liên quan trong dự án mà bạn có quyền truy cập. Liệt kê những API có sẵn: `signalStore`, `withState`, `withComputed`, `withMethods`, `patchState`, `rxMethod` và các tính năng mở rộng nếu cần.
2. Dùng `withState()` lưu catalog, availability filter, sort và selected ID. **Không lưu `visibleItems` hoặc `selectedItem` làm writable state**.
3. Dùng `withComputed()` dẫn xuất danh sách thiết bị còn hàng, sort theo giá và entity được chọn. Không mutate array đầu vào.
4. Dùng `withMethods()` định nghĩa `setFilter`, `setSort`, `select`, `upsertConfirmed` và `removeConfirmed`. Thử cập nhật giá của entity đang được chọn.
5. Đặt store catalog ở component scope và giải thích khi nào phải chuyển lên route/root scope.
6. Tạo store tìm kiếm server có `load` union, `page` và query, cùng `rxMethod()` cho GET latest-wins nếu API version hỗ trợ. Giữ `totalCount` của backend.
7. Viết test giả lập A → B, cho B thành công trước A và bảo đảm kết quả cũ không ghi đè. Viết test HTTP 503 rồi Retry cùng query thành công.
8. Viết test computed/patchState cho nested filter, selection theo ID và phương thức xóa; không dùng timer thật.
9. Trả lời điều gì phải thay đổi nếu version dự án **chưa hỗ trợ một feature** mà ví dụ mới dùng, và cách tránh trộn API NgRx Store/Entity với SignalStore.

### Tự đối chiếu dữ kiện

Với filter `available` và sort `priceAsc`, thứ tự thiết bị hiển thị phải là:

```text
EQ-101 (180.000)
EQ-105 (250.000)
EQ-103 (350.000)
```

Nếu `EQ-103` được chọn rồi backend xác nhận giá mới **100.000 VND/ngày**, `selectedId` vẫn là EQ-103, nhưng `selectedItem()` phải trả entity với giá 100.000. Danh sách `priceAsc` sau cập nhật là EQ-103, EQ-101, EQ-105. Khi xóa EQ-103, selection trở về `null`.

Với response tìm kiếm server ở trên, **trang 2 có 2 bản ghi**, nhưng `totalCount = 41`. Không suy rằng tổng toàn bộ đơn là 2; cũng không lấy tổng đơn giá hai bản ghi làm tổng tiền doanh thu 41 đơn. Khi người dùng phát query B trước khi query A hoàn tất, UI phải chỉ nhận kết quả được chấp nhận cho request B. Nếu HTTP lỗi, thông báo “Không tải được danh sách” khác với “Không có kết quả”.

## 22. Checklist trước khi đưa SignalStore vào dự án

1. **Đã xác minh installed version?** Không chỉ nhìn docs bản mới nhất hoặc package range.
2. **Imports khớp phiên bản?** `@ngrx/signals`, `rxjs-interop`, `@ngrx/operators`, entities plugin khi dùng.
3. **State chỉ gồm dữ kiện nguồn?** Không lưu lặp filtered/sorted/selected object.
4. **Có giữ metadata backend?** Pagination totalCount/version/request ID khác với length.
5. **withComputed thực sự thuần?** Không HTTP, storage, random hoặc Date.now không có dependency.
6. **Methods là cổng ghi state?** Component không patch state tùy ý.
7. **Nested updates có bất biến?** Spread nested object, không mutate mảng/object gốc.
8. **Feature order hợp lý?** Các member được tham chiếu phải được định nghĩa trước.
9. **Không có member key collision?** Tên state/computed/method rõ nghĩa.
10. **Loading, error, success rỗng phân biệt được?** Không suy từ `items=[]`.
11. **RxJS flattening operator đúng ý nghĩa?** Latest GET dùng switchMap; mutation có policy riêng.
12. **Retry cùng query được hỗ trợ?** Không vô tình bị distinctUntilChanged chặn.
13. **Request cũ bị từ chối?** Cancellation + requestId guard khi cần.
14. **Có một owner cho khởi động?** Component hoặc withHooks, không cả hai mở trùng GET.
15. **Provider scope có đúng?** Component/route/root theo nhu cầu chia sẻ và lifecycle.
16. **Có cân nhắc SSR?** Không đọc browser globals ở initialization chung, tránh state singleton ngoài scope request.
17. **Có bảo vệ account isolation?** Cache/root store cần reset/phân vùng sau logout.
18. **Có test synchronous methods/computed?** Assertion reference, filter/sort, selection và deletion.
19. **Có test async điều khiển thời gian?** Subject/HttpTestingController, không timeout thật.
20. **Có phân biệt Store và SignalStore?** Không trộn API action/reducer/entity updater ngoài ý muốn.
21. **Có kiểm tra chi phí computed?** Tập lớn cần filter/sort tối ưu hoặc server paging.
22. **Có nghĩ tới migration?** Khi nâng phiên bản, kiểm tra signature, typing, behavior và chạy lại tests.

## Kết luận

Thiết kế NgRx SignalStore hiệu quả bắt đầu từ **ba ranh giới**: `withState()` giữ dữ kiện nguồn, `withComputed()` tạo giá trị dẫn xuất và `withMethods()` đóng gói thao tác thay đổi state. `patchState()` giúp cập nhật có kiểm soát, còn `rxMethod()` (khi API version hỗ trợ) là một cách điều phối luồng HTTP bất đồng bộ với RxJS. Hãy tránh lưu lặp các bản sao view, tránh side effect trong computed và quản lý query/selection cùng vòng đời request bằng một owner rõ ràng.

Điểm không được bỏ qua là **API theo phiên bản dự án**: xác nhận packages/lockfile thật, đối chiếu tài liệu và typings của đúng major version, rồi mới chọn các feature mở rộng như `withProps()`, `withEntities()` hoặc `withLinkedState()`. Với code có kiểm thử state/computed/method, kiểm thử request lỗi thời và lỗi HTTP, SignalStore trở thành một phần phù hợp của kiến trúc **ANGULAR_REACTIVE_PROGRAMMING**: kết hợp Signals và RxJS nhưng vẫn giữ trách nhiệm tách bạch, state nhất quán và dễ bảo trì.

## Tài liệu tham khảo

- NgRx — [SignalStore](https://ngrx.io/guide/signals/signal-store): `signalStore()`, `withState()`, `withComputed()`, `withMethods()`, cấu hình provider và reactive methods.
- NgRx — [NgRx Signals](https://ngrx.io/guide/signals): hệ sinh thái SignalStore, SignalState và các plugin.
- NgRx — [API reference](https://ngrx.io/api): tra cứu các exports của phiên bản tài liệu hiện hành; phải đối chiếu version dự án.
- NgRx — [RxJS Integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod()`, đầu vào reactive và vòng đời.
- NgRx — [SignalStore Entities](https://ngrx.io/guide/signals/signal-store/entity-management): quản lý entity theo plugin và các updater.
- NgRx — [Prefer Protected State](https://ngrx.io/guide/eslint-plugin/rules/prefer-protected-state): khuyến nghị giới hạn quyền patch từ bên ngoài store.
- Angular — [Signals](https://angular.dev/guide/signals): Signal, computed và dependency tracking.
- Angular — [HTTP Testing](https://angular.dev/guide/http/testing): `HttpTestingController` và test backend không dùng mạng thật.
- RxJS — [switchMap](https://rxjs.dev/api/operators/switchMap): semantics hủy inner Observable khi input mới xuất hiện.
