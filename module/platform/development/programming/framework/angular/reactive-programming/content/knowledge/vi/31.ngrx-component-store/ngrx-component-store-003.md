# Đọc state qua selector và ghép view model

Một trang Angular hiển thị danh sách thiết bị cho thuê cần cùng lúc biết **dữ liệu đã tải**, **bộ lọc hiện hành**, **thiết bị được chọn**, **trạng thái loading** và **lỗi API**. Nếu template đọc trực tiếp nhiều stream rời rạc rồi tự lồng nhiều `async` pipe hoặc component tự giữ thêm các bản sao `filteredItems`, `selectedItem`, `visibleCount`, những giá trị dẫn xuất dễ không thống nhất.

Với **NgRx ComponentStore**, ta có thể giữ một **state nguồn duy nhất** trong phạm vi feature, đọc các phần của state bằng `select(...)`, **ghép các selector thành view model (VM)** và để Angular template tiêu thụ một `vm$` bằng `AsyncPipe`. Đây là cách tổ chức dữ liệu cho giao diện; selector không phải nơi gửi HTTP, sửa state hoặc tạo subscription thủ công.

Bài thuộc chương **NgRx ComponentStore** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện trong Angular bằng Signals, RxJS và NgRx, phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký và hủy request cũ, đồng thời kiểm thử chuyển trạng thái. Trọng tâm của bài là **đọc state qua selector và ghép view model**, với tình huống thiết bị cho thuê, phần xử lý bất đồng bộ vừa đủ để thấy selector hoạt động đúng khi state chuyển pha.

Các ID, mức giá và API trong bài là dữ liệu **minh họa độc lập**, không phải thông tin từ hệ thống Rental App thật. Ví dụ code sử dụng Angular standalone, TypeScript `strict`, `@ngrx/component-store`, RxJS và `HttpClient`; đoạn nào là biến thể hoặc mảnh minh họa sẽ được ghi rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **state nguồn**, **selector**, **view model**, **updater**, **effect** và **template** trong ComponentStore.
2. Thiết kế state có kiểu cho danh sách thiết bị, bộ lọc, lựa chọn, trạng thái tải và lỗi.
3. Viết `this.select(state => ...)` để lấy các phần của state dưới dạng `Observable`.
4. Dùng `this.select(selectorA$, selectorB$, projector)` và `this.select({ ... })` để ghép dữ liệu thuần thành một `vm$`.
5. Xử lý filter/sort/count/selected item bất biến; không lưu giá trị có thể dẫn xuất như một state thứ hai.
6. Phân biệt **mảng chưa tải** và **kết quả đã tải nhưng rỗng** khi thiết kế trạng thái giao diện.
7. Hiểu emission, `distinctUntilChanged`, reference equality, thời điểm tính lại và tùy chọn debounce của selector.
8. Tổ chức ComponentStore theo đúng Angular DI scope, để các component con chia sẻ một instance khi cần.
9. Kết hợp `AsyncPipe`, `OnPush` và tùy chọn Signals mà không tạo `subscribe()` trong getter/template.
10. Kiểm thử selector/projector, VM và đường đi `HTTP → state → VM → DOM`.

## 2. Selector đứng ở đâu trong ComponentStore?

```mermaid
flowchart LR
  A["UI event / Route"] --> B["updater / effect"]
  B --> C["ComponentStore state"]
  C --> D["select: các slice nguồn"]
  D --> E["select: projector dẫn xuất"]
  E --> F["vm$ (Observable)"]
  F --> G["AsyncPipe / OnPush view"]
  B --> H["HTTP/data access"]
  H --> B
```

ComponentStore khác NgRx Store toàn cục ở chỗ thường được dùng cho state **cục bộ của một component hoặc feature**, không bắt buộc phải định nghĩa actions, reducers và selectors toàn cục. Nhưng tính đúng vẫn dựa trên nguyên tắc quen thuộc:

| Thành phần | Vai trò | Không nên làm |
|---|---|---|
| **State** | Lưu dữ liệu nguồn hiện tại | Lưu nhiều bản sao có thể lệch nhau |
| **Selector** | Đọc/biến đổi state thuần | Gọi API, `patchState`, thay đổi array tại chỗ |
| **View model** | Ghép các giá trị đủ cho template | Quyết định side effect tùy DOM |
| **Updater** | Thay state đồng bộ và bất biến | Làm HTTP hoặc hủy subscription thủ công |
| **Effect** | Xử lý Observable/I/O và cập nhật qua updater | Trộn logic hiển thị vào phản hồi server |
| **Template** | Đọc VM, phát intent người dùng | Tự tính lại cùng business filter ở nhiều nơi |

`this.select(...)` **trả Observable**, không trả trực tiếp giá trị state. Muốn hiển thị, dùng `AsyncPipe`, subscribe có quản lý vòng đời hoặc chuyển qua Signal có chủ đích. Không đặt `this.select(...)` trong hàm template gọi trên mỗi lượt change detection.

## 3. Bài toán xuyên suốt và dữ liệu kiểm tra bằng tay

Ta giả định một feature được phép xem toàn bộ tập dữ liệu sau khi API thành công:

| ID | Tên thiết bị | `cityId` | Sẵn sàng | Giá (VND/ngày) |
|---|---|---|---|---:|
| `E-14` | Xe đạp địa hình | `HCM` | Có | 60.000 |
| `E-27` | Máy ảnh | `HN` | Có | 120.000 |
| `E-31` | Ống kính | `HCM` | Không | 45.000 |
| `E-42` | Máy khoan | `HCM` | Có | 85.000 |
| `E-50` | Bàn làm việc | `HN` | Không | 90.000 |

Ba đầu ra mà giao diện cần:

1. **Danh sách** theo `cityId = HCM`, chỉ available, giá tăng dần: `E-14` (60.000) rồi `E-42` (85.000), tổng **2** mục.
2. **Chi tiết được chọn** theo `selectedId = E-31`: “Ống kính”, dù E-31 **không** nằm trong danh sách đang hiển thị khi bật onlyAvailable. Mục chọn và bộ lọc là hai khái niệm khác nhau.
3. **Trạng thái tải**: khi HTTP đang `loading`, UI phải hiển thị đang tải; khi API trả thành công rỗng, mới hiển thị “không có kết quả”; khi lỗi, hiển thị lỗi thay vì giả vờ tập dữ liệu đã tải xong.

Đây là các yêu cầu tính toán **trên cùng tập dữ liệu**, không cộng các số tiền thành tổng giá thuê. Ví dụ giả định API trả **toàn bộ dataset của scope hiện hành**; nếu backend chỉ trả một trang, selector không thể tự suy ra tổng kết quả toàn server.

## 4. Khai báo mô hình state trước khi viết selector

```ts
// equipment-catalog.models.ts
export interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

export type SortOrder = 'title-asc' | 'price-asc' | 'price-desc';
export type CatalogStatus = 'idle' | 'loading' | 'success' | 'error';
export type CatalogError = 'NETWORK_OR_SERVER' | 'INVALID_RESPONSE';

export interface CatalogFilters {
  readonly text: string;
  readonly cityId: string | null;
  readonly onlyAvailable: boolean;
  readonly sortOrder: SortOrder;
}

export interface CatalogState {
  readonly items: readonly Equipment[];
  readonly filters: CatalogFilters;
  readonly selectedId: string | null;
  readonly status: CatalogStatus;
  readonly errorCode: CatalogError | null;
}

export const initialCatalogState: CatalogState = {
  items: [],
  filters: {
    text: '',
    cityId: null,
    onlyAvailable: false,
    sortOrder: 'title-asc',
  },
  selectedId: null,
  status: 'idle',
  errorCode: null,
};
```

**State nguồn** có danh sách `items`, điều kiện `filters`, lựa chọn `selectedId` và pha tải `status/errorCode`. Không cần lưu:

```ts
// Không thêm các field này như nguồn state có thể tự sửa:
// filteredItems: Equipment[];
// visibleCount: number;
// selectedItem: Equipment | null;
// isLoading: boolean;
// showEmptyMessage: boolean;
```

Chúng đều là **giá trị dẫn xuất** từ các field đã có. Nếu giữ cả `items` và `filteredItems`, cập nhật một thiết bị có thể khiến hai mảng lệch nhau. Nếu giữ cả `status` và `isLoading`, một updater sai có thể tạo `status='success'` nhưng `isLoading=true`.

### Bất biến quan trọng

`items` và `filters` được xem là **bất biến**. Projector có thể `filter` ra mảng mới, nhưng không được `sort` trực tiếp trên mảng thuộc state:

```ts
// Sai:
// state.items.sort((a, b) => a.pricePerDayVnd - b.pricePerDayVnd);

// Đúng:
const sorted = [...state.items].sort(
  (a, b) => a.pricePerDayVnd - b.pricePerDayVnd
);
```

TypeScript `readonly` giúp ngăn một số thao tác sai lúc biên dịch, nhưng không tự deep-freeze mọi object ở runtime. Updater, API adapter và projector phải cùng tuân thủ hợp đồng bất biến.

## 5. ComponentStore theo vòng đời của Angular DI

Một store được định nghĩa bằng cách mở rộng `ComponentStore<State>`:

```ts
// equipment-catalog.store.ts — khung cơ bản
import { Injectable } from '@angular/core';
import { ComponentStore } from '@ngrx/component-store';

@Injectable()
export class EquipmentCatalogStore extends ComponentStore<CatalogState> {
  constructor() {
    super(initialCatalogState);
  }
}
```

**`@Injectable()` không có `providedIn: 'root'`** trong ví dụ này, vì chủ sở hữu dự kiến là một feature shell:

```ts
@Component({
  selector: 'app-equipment-catalog-shell',
  standalone: true,
  providers: [EquipmentCatalogStore],
  // ... template và imports được hoàn thiện ở mục sau.
  template: '<app-catalog-filters /><app-catalog-results />',
})
export class EquipmentCatalogShellComponent {}
```

Ví dụ shell này là **minh họa DI**, chưa bao gồm `imports` và khai báo child components; không sao chép nó song song với shell hoàn chỉnh ở mục 14.

| Nơi provide | Nghĩa của một instance | Hậu quả cần cân nhắc |
|---|---|---|
| `providers` tại mỗi card | Mỗi card một store | Không chia sẻ bộ lọc nếu mong cả trang dùng chung |
| `providers` tại feature shell | Shell và children chung một store | Phù hợp với filters/results/summary cùng workflow |
| Route provider | Scope theo injector route | Cần hiểu route reuse và thời điểm thực sự hủy |
| Root provider | Instance sống xuyên nhiều feature/route | Phải reset/cache partition khi đổi user/tenant/logout |

`ComponentStore` dọn những subscription **do chính `effect` của store quản lý** khi instance bị destroy. Nếu component tự `subscribe()` một Observable rồi giữ ở biến không dọn, việc dùng ComponentStore không làm subscription đó tự an toàn.

## 6. Selector cơ sở: đọc từng slice của state

Trong class `EquipmentCatalogStore`, định nghĩa các Observable selector:

```ts
// Các thành viên bên trong EquipmentCatalogStore
readonly items$ = this.select(state => state.items);
readonly filters$ = this.select(state => state.filters);
readonly selectedId$ = this.select(state => state.selectedId);
readonly status$ = this.select(state => state.status);
readonly errorCode$ = this.select(state => state.errorCode);
```

Khi một consumer subscribe `items$`, nó nhận danh sách `items` đang có theo luồng state của store. Khi reducer-like updater đổi `status` nhưng giữ `items` cùng reference, `items$` thông thường **không phát lại một item mới vô ích** nhờ cơ chế chọn và lọc giá trị trùng.

Tính chất cần nhớ:

- `items$` có kiểu `Observable<readonly Equipment[]>`; `selectedId$` có kiểu `Observable<string | null>`.
- `select` **không tạo bản sao state**; nó mô tả cách đọc một phần state.
- Selectors không tự `subscribe` bên trong class; subscription phát sinh ở consumer như `AsyncPipe`, `firstValueFrom`, hoặc một selector khác cần dữ liệu.
- Không dùng tên `items` thay `items$` nếu dự án có quy ước hậu tố `$` cho Observable; phân biệt Observable với Signal `items()` khi đọc code.

### Cùng dữ liệu, hai nguồn khác nhau

NgRx Store toàn cục thường dùng `store.select(someSelector)` với state root. ComponentStore dùng `this.select(state => ...)` trực tiếp trên **state của instance ComponentStore**. Hai API có điểm giống về đọc Observable, nhưng không có nghĩa feature ComponentStore tự xuất hiện trong Redux DevTools như một nhánh global Store.

Không được đọc `this.items$.value` như một `BehaviorSubject`: selector là Observable, không cung cấp thuộc tính `value` theo hợp đồng.

## 7. Projector thuần: filter và sort từ nguồn state

Tách thuật toán dẫn xuất thành hàm thuần để có thể test độc lập:

```ts
// equipment-catalog.projectors.ts
export function deriveVisibleEquipment(
  items: readonly Equipment[],
  filters: CatalogFilters,
): readonly Equipment[] {
  const normalizedText = filters.text.trim().toLocaleLowerCase('vi');

  const filtered = items.filter(item =>
    item.title.toLocaleLowerCase('vi').includes(normalizedText)
    && (filters.cityId === null || item.cityId === filters.cityId)
    && (!filters.onlyAvailable || item.available)
  );

  if (filters.sortOrder === 'price-asc') {
    return [...filtered].sort((a, b) =>
      a.pricePerDayVnd - b.pricePerDayVnd
      || a.id.localeCompare(b.id)
    );
  }

  if (filters.sortOrder === 'price-desc') {
    return [...filtered].sort((a, b) =>
      b.pricePerDayVnd - a.pricePerDayVnd
      || a.id.localeCompare(b.id)
    );
  }

  return [...filtered].sort((a, b) =>
    a.title.localeCompare(b.title, 'vi')
    || a.id.localeCompare(b.id)
  );
}

export function findSelectedEquipment(
  items: readonly Equipment[],
  selectedId: string | null,
): Equipment | null {
  if (selectedId === null) return null;
  return items.find(item => item.id === selectedId) ?? null;
}
```

**Projector thuần** nghĩa là cùng input `items/filters` cho cùng output, không HTTP, không `Date.now()`, không mutate state và không dispatch action. `deriveVisibleEquipment` trả array mới khi thực sự chạy; ComponentStore selector có thể hạn chế lần chạy không cần thiết bằng cách so sánh các input selector trước đó.

Ở dữ liệu mục 3:

```ts
const exampleFilters: CatalogFilters = {
  text: '',
  cityId: 'HCM',
  onlyAvailable: true,
  sortOrder: 'price-asc',
};

// Nếu items có đủ năm thiết bị:
// deriveVisibleEquipment(items, exampleFilters)
//   -> E-14 (60.000), E-42 (85.000)
// findSelectedEquipment(items, 'E-31')
//   -> Ống kính, dù không lọt vào visible list.
```

## 8. Ghép nhiều selector bằng `select(input$, input$, projector)`

Sau khi có các selector cơ sở, xây selector dẫn xuất trong **cùng class ComponentStore**:

```ts
// Các thành viên tiếp theo của EquipmentCatalogStore
readonly visibleItems$ = this.select(
  this.items$,
  this.filters$,
  (items, filters) => deriveVisibleEquipment(items, filters),
);

readonly visibleCount$ = this.select(
  this.visibleItems$,
  items => items.length,
);

readonly selectedItem$ = this.select(
  this.items$,
  this.selectedId$,
  (items, selectedId) => findSelectedEquipment(items, selectedId),
);

readonly isLoading$ = this.select(
  this.status$,
  status => status === 'loading',
);
```

Mỗi phép tính có input **được khai báo rõ ràng**. `visibleItems$` chỉ cần `items` và `filters`; không nên phụ thuộc trực tiếp vào `errorCode` nếu lỗi không ảnh hưởng logic filter. `selectedItem$` chỉ phụ thuộc `items` và `selectedId`; nó không vô tình biến mất khi người dùng bật `onlyAvailable`.

`visibleCount$` đọc từ **`visibleItems$`**, không tự lọc lại source rồi đếm lần hai. Khi logic bộ lọc đổi, cả danh sách và số đếm dùng chung kết quả dẫn xuất. Đó là lợi ích của **selector composition**.

### Chọn tên theo ngữ nghĩa

`selectedItem$` nói về **lựa chọn của người dùng trong toàn bộ items đã có**. Nếu UX muốn hiển thị lựa chọn **chỉ khi còn nằm trong danh sách lọc**, cần một selector có nghĩa khác:

```ts
readonly selectedVisibleItem$ = this.select(
  this.visibleItems$,
  this.selectedId$,
  (items, id) =>
    id === null ? null : items.find(item => item.id === id) ?? null,
);
```

Hai selector cho hai nhu cầu, không phải một selector “đúng” và một selector “sai”. Đặt tên theo **hợp đồng của UI**, tránh dựa vào ý nghĩa mơ hồ của chữ `selected`.

## 9. Ghép một `vm$` bằng `this.select({ ... })`

Thay vì để mỗi component con tự ghép 5–7 `async` pipe, ComponentStore cho phép tạo **một Observable view model** từ những selector đã có:

```ts
export type CatalogPhase =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'success' }
  | { readonly kind: 'error'; readonly code: CatalogError };

// Các thành viên bên trong EquipmentCatalogStore
readonly phase$ = this.select(
  this.status$,
  this.errorCode$,
  (status, errorCode): CatalogPhase => {
    switch (status) {
      case 'idle':
        return { kind: 'idle' };
      case 'loading':
        return { kind: 'loading' };
      case 'success':
        return { kind: 'success' };
      case 'error':
        return {
          kind: 'error',
          code: errorCode ?? 'NETWORK_OR_SERVER',
        };
    }
  },
);

readonly vm$ = this.select({
  phase: this.phase$,
  filters: this.filters$,
  visibleItems: this.visibleItems$,
  visibleCount: this.visibleCount$,
  selectedId: this.selectedId$,
  selectedItem: this.selectedItem$,
});
```

`this.select({ ... })` có thể nhận object gồm **những Observable selector** và tạo một Observable object chứa giá trị mới nhất của chúng. Cách này tiện khi template cần nhiều field cùng lúc. Ta vẫn chia selector thành nhiều bước: có thể test `visibleItems$`, `selectedItem$` độc lập và ghép chúng ở tầng ngoài.

VM có dạng:

```ts
interface CatalogViewModel {
  readonly phase: CatalogPhase;
  readonly filters: CatalogFilters;
  readonly visibleItems: readonly Equipment[];
  readonly visibleCount: number;
  readonly selectedId: string | null;
  readonly selectedItem: Equipment | null;
}
```

Trong một ứng dụng khai báo `CatalogViewModel` như contract công khai của UI, có thể dùng annotation kiểu/kiểm tra type trong tests. `this.select({ ... })` tự suy kiểu các field từ Observable đầu vào; không nên ép `as any` chỉ để bỏ qua mâu thuẫn giữa state và template.

### VM không phải state lưu riêng

Không gọi `this.patchState({ vm: ... })` khi một bộ lọc thay đổi. `vm$` chỉ là **phép dẫn xuất** của state nguồn, không phải bản sao sống song song. Khi `items`, `filters` hoặc `selectedId` đổi, các selector liên quan được đánh giá theo luồng của ComponentStore.

Với ví dụ mục 3, VM có thể đồng thời có:

```ts
{
  phase: { kind: 'success' },
  filters: {
    text: '',
    cityId: 'HCM',
    onlyAvailable: true,
    sortOrder: 'price-asc',
  },
  visibleItems: [/* E-14, E-42 */],
  visibleCount: 2,
  selectedId: 'E-31',
  selectedItem: {/* E-31: Ống kính */},
}
```

Object trên minh họa dữ liệu VM sau khi đã tải đủ danh sách; không phải một object `CatalogState` mới để dispatch hoặc lưu vào localStorage.

## 10. `loading`, `error` và `empty`: trạng thái nào được phép hiển thị?

Một mảng rỗng **không đủ** để kết luận backend không có thiết bị. Tại một thời điểm, `items = []` có thể đi cùng:

| `status` | `items.length` | Điều UI nên hiểu |
|---|---:|---|
| `idle` | 0 | Chưa kích hoạt tải |
| `loading` | 0 | Đang tải, chưa thể kết luận |
| `success` | 0 | Đã tải thành công, dữ liệu rỗng |
| `success` | 5, nhưng filter không khớp | Kết quả của bộ lọc rỗng |
| `error` | 0 | Tải thất bại; chưa kết luận dữ liệu không tồn tại |

Ta có thể thêm selector thuần:

```ts
readonly showEmpty$ = this.select(
  this.phase$,
  this.visibleCount$,
  (phase, count) => phase.kind === 'success' && count === 0,
);
```

Nhưng nếu VM đã có `phase` và `visibleCount`, template có thể tự dùng `vm.phase.kind === 'success' && vm.visibleCount === 0`. Không nên sinh **hai nguồn truth** cho cùng điều kiện; một selector bổ sung có giá trị khi quy tắc empty phức tạp hoặc nhiều view dùng lại.

### Empty dataset khác empty filter

Nếu UX cần phân biệt **API trả không bản ghi nào** với **có bản ghi nhưng bộ lọc không khớp**, bổ sung selector:

```ts
export type EmptyReason = 'no-data' | 'no-matches' | null;

// Các thành viên trong EquipmentCatalogStore
readonly emptyReason$ = this.select(
  this.status$,
  this.items$,
  this.visibleCount$,
  (status, items, visibleCount): EmptyReason => {
    if (status !== 'success' || visibleCount > 0) return null;
    return items.length === 0 ? 'no-data' : 'no-matches';
  },
);
```

`emptyReason$` được dẫn xuất từ `status/items/visibleCount`, không phải một field có thể sửa riêng. Một feature có backend phân trang cần trạng thái tải theo query/ID và metadata chính xác hơn; ở đây giả định `status` là trạng thái tải **toàn bộ danh sách**.

## 11. Updater thay đổi state; selector không thay đổi state

Trong ComponentStore, `updater` là hàm thay đổi state đồng bộ theo giá trị mới, trả **state mới**. Nó khác với `select` chỉ đọc dữ liệu.

```ts
// Các thành viên tiếp theo của EquipmentCatalogStore
readonly setText = this.updater((state, text: string) => ({
  ...state,
  filters: { ...state.filters, text },
}));

readonly setCity = this.updater(
  (state, cityId: string | null) => ({
    ...state,
    filters: { ...state.filters, cityId },
  }),
);

readonly setOnlyAvailable = this.updater(
  (state, onlyAvailable: boolean) => ({
    ...state,
    filters: { ...state.filters, onlyAvailable },
  }),
);

readonly setSortOrder = this.updater(
  (state, sortOrder: SortOrder) => ({
    ...state,
    filters: { ...state.filters, sortOrder },
  }),
);

readonly selectItem = this.updater(
  (state, selectedId: string | null) =>
    state.selectedId === selectedId
      ? state
      : { ...state, selectedId },
);

readonly markLoading = this.updater(state => ({
  ...state,
  items: [],
  status: 'loading' as const,
  errorCode: null,
}));

readonly markSucceeded = this.updater(
  (state, items: readonly Equipment[]) => ({
    ...state,
    items: [...items],
    status: 'success' as const,
    errorCode: null,
  }),
);

readonly markFailed = this.updater(
  (state, code: CatalogError) => ({
    ...state,
    items: [],
    status: 'error' as const,
    errorCode: code,
  }),
);
```

Các `as const` ở nhánh trạng thái giúp TypeScript giữ union literal `'loading' | 'success' | 'error'` thay vì suy thành `string` quá rộng trong một số ngữ cảnh. `markSucceeded` sao chép mảng nhận vào để state không dùng cùng tham chiếu với một mảng mutable ngoài store; không tự deep-clone từng item nếu hợp đồng data-access đã trả object bất biến.

Với phương pháp này, khi người dùng chọn thành phố HCM:

```text
setCity('HCM')
   → state.filters đổi bất biến
   → filters$ phát
   → visibleItems$ lọc/sort lại
   → visibleCount$ có thể phát số mới
   → vm$ phát VM tương ứng
   → AsyncPipe đánh dấu view cần kiểm tra
```

Không có action `SetFilteredItems` hoặc một `subscribe()` chỉ để gán `visibleCount`. Đây là **reactive derivation**, không phải side effect.

### Giảm emission thừa khi giá trị không đổi

`setText` ở trên tạo object mới kể cả khi text mới bằng text cũ. Với state lớn hoặc UI update liên tục, có thể giữ tham chiếu state khi không có thay đổi:

```ts
readonly setTextIfChanged = this.updater(
  (state, text: string) =>
    state.filters.text === text
      ? state
      : {
          ...state,
          filters: { ...state.filters, text },
        },
);
```

Không cần tối ưu mọi updater ngay từ đầu; trước hết giữ logic đúng, đo khi có vấn đề. Nhưng **bất biến + reference ổn định khi không đổi** giúp selector và `distinctUntilChanged` hoạt động hiệu quả.

## 12. Effect tải dữ liệu: đưa I/O vào đúng lớp

Để thấy VM chuyển từ idle → loading → success/error, ta thêm API và ComponentStore effect. Endpoint minh họa `GET /api/equipment` trả một array; dữ liệu JSON phải được kiểm tra runtime, không chỉ ép `http.get<Equipment[]>()`.

```ts
// equipment-catalog-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';

export class EquipmentContractError extends Error {
  constructor() {
    super('Danh sách thiết bị không đúng định dạng');
    this.name = 'EquipmentContractError';
  }
}

function parseEquipmentList(data: unknown): readonly Equipment[] {
  if (!Array.isArray(data)) throw new EquipmentContractError();

  return data.map((value: unknown): Equipment => {
    if (typeof value !== 'object' || value === null) {
      throw new EquipmentContractError();
    }

    const item = value as Record<string, unknown>;
    const price = item['pricePerDayVnd'];
    if (typeof item['id'] !== 'string'
      || item['id'].trim() === ''
      || typeof item['title'] !== 'string'
      || typeof item['cityId'] !== 'string'
      || typeof item['available'] !== 'boolean'
      || typeof price !== 'number'
      || !Number.isFinite(price)
      || !Number.isInteger(price)
      || price < 0) {
      throw new EquipmentContractError();
    }

    return {
      id: item['id'],
      title: item['title'],
      cityId: item['cityId'],
      available: item['available'],
      pricePerDayVnd: price,
    };
  });
}

@Injectable({ providedIn: 'root' })
export class EquipmentCatalogApiService {
  private readonly http = inject(HttpClient);

  loadAll(): Observable<readonly Equipment[]> {
    return this.http.get<unknown>('/api/equipment')
      .pipe(map(parseEquipmentList));
  }
}
```

`parseEquipmentList` tạo object có kiểu từ dữ liệu chưa tin cậy. Quy tắc giá là số nguyên VND không âm trong ví dụ; quy định nghiệp vụ thực tế và quyền truy cập phải được backend kiểm tra. Một response không phải array hoặc thiếu field sẽ dẫn đến lỗi hợp đồng, được Effect chuyển thành trạng thái error.

### Thêm `ComponentStore.effect` và cancellation

```ts
// Phần bổ sung vào EquipmentCatalogStore
import { inject } from '@angular/core';
import {
  EMPTY,
  Subject,
  catchError,
  switchMap,
  takeUntil,
  tap,
} from 'rxjs';

private readonly api = inject(EquipmentCatalogApiService);
private readonly invalidateRequests$ = new Subject<void>();

readonly loadAll = this.effect<void>(trigger$ =>
  trigger$.pipe(
    tap(() => this.markLoading()),
    switchMap(() =>
      this.api.loadAll().pipe(
        takeUntil(this.invalidateRequests$),
        tap(items => this.markSucceeded(items)),
        // Bắt lỗi BÊN TRONG inner để effect còn nghe lượt tải sau.
        catchError((error: unknown) => {
          this.markFailed(
            error instanceof EquipmentContractError
              ? 'INVALID_RESPONSE'
              : 'NETWORK_OR_SERVER'
          );
          return EMPTY;
        }),
      ),
    ),
  )
);

resetForScopeChange(): void {
  // Trước hết cắt callback/HTTP đang chạy của scope cũ.
  this.invalidateRequests$.next();
  // Sau đó clear state để không render dữ liệu cũ.
  this.setState(initialCatalogState);
}
```

Đoạn này nằm **bên trong class** và bổ sung cho constructor, selectors, updaters ở các mục trước. Import `inject` từ Angular và các toán tử RxJS vào file store, không copy vào body class.

**Chính sách cụ thể của ví dụ:** `switchMap` hợp lý với việc tải lại **một danh sách toàn feature**, nơi mỗi lượt GET mới thay lượt trước. Nếu cần tải nhiều entity E-14/E-27 **độc lập cùng lúc**, không dùng một `switchMap` toàn cục khiến E-27 hủy nhầm E-14. Khi ấy cần stream theo key, request ID và state theo entity, hoặc nhiều instance ComponentStore.

`takeUntil(invalidateRequests$)` dùng khi scope bị thay đổi **mà không có trigger load mới**. Nếu chỉ `setState(initialCatalogState)` lúc chuyển tenant nhưng HTTP của tenant trước vẫn còn subscribe, response cũ có thể làm dữ liệu cũ xuất hiện lại. Trong app thực, auth/session adapter phải gọi `resetForScopeChange()` khi đã xác minh đổi ngữ cảnh; ComponentStore không tự làm việc đó.

**Không nhầm cancellation với authorization:** unsubscribe GET tiết kiệm tài nguyên client, nhưng server vẫn phải xác thực và kiểm tra quyền; với POST/PATCH, unsubscribe không bảo đảm backend hoàn tác giao dịch. `NETWORK_OR_SERVER` là mã fallback của ví dụ, không khẳng định mọi lỗi đều do đường truyền.

### Tại sao lỗi được bắt trong inner?

```text
loadAll() → HTTP lỗi
   → catchError trong HTTP
   → markFailed('NETWORK_OR_SERVER')
   → effect gốc tiếp tục sống

loadAll() lần kế tiếp
   → markLoading()
   → HTTP mới
   → markSucceeded(...)
```

Nếu lỗi đi ra ngoài toàn bộ stream do `effect` sở hữu, một effect có thể hoàn tất hoặc không còn xử lý trigger như kỳ vọng. Đưa error handling vào từng HTTP là một phần của chính sách **giữ luồng tương tác sống sau lỗi riêng lẻ**.

## 13. Ghép toàn bộ class: thứ tự code và các phụ thuộc

Những snippet ở mục 6–12 là các phần của **một** `EquipmentCatalogStore`, không phải nhiều store khác nhau. Một cách bố trí file thực tế:

```text
equipment-catalog.models.ts      Equipment, CatalogState, types
equipment-catalog.projectors.ts  deriveVisibleEquipment, findSelectedEquipment
equipment-catalog-api.service.ts HttpClient + parseEquipmentList
equipment-catalog.store.ts       ComponentStore<...>
equipment-catalog-shell.ts       owner DI, gọi loadAll()
equipment-catalog-filters.ts     event → updater
equipment-catalog-results.ts     vm$ → AsyncPipe/template
```

Trong class store, tổ chức theo thứ tự **dependencies được khai báo trước nơi dùng**:

```ts
@Injectable()
export class EquipmentCatalogStore extends ComponentStore<CatalogState> {
  private readonly api = inject(EquipmentCatalogApiService);
  private readonly invalidateRequests$ = new Subject<void>();

  // 1) Selector state nguồn.
  readonly items$ = this.select(s => s.items);
  readonly filters$ = this.select(s => s.filters);
  readonly selectedId$ = this.select(s => s.selectedId);
  readonly status$ = this.select(s => s.status);
  readonly errorCode$ = this.select(s => s.errorCode);

  // 2) Selector dẫn xuất: visibleItems$, selectedItem$, phase$, ...
  // 3) View model từ selector đã có: readonly vm$ = this.select({...});
  // 4) Updaters: setText, setCity, markLoading, markSucceeded, ...
  // 5) Effects: readonly loadAll = this.effect<void>(...);

  constructor() {
    super(initialCatalogState);
  }
}
```

Đây là **sơ đồ bố cục**, không phải một class có thể copy chạy nguyên vẹn vì những thành viên ở bước 2–5 được lược bằng comment; dùng các đoạn khai báo tương ứng đã trình bày. Lợi ích của bố cục là người đọc có thể lần từ **state → selector → VM → cập nhật state → I/O** mà không cần tìm logic trong template.

## 14. Angular `OnPush` + `AsyncPipe`: template chỉ đọc một `vm$`

Thay vì subscribe từng field, template có thể đọc một object VM:

```ts
// equipment-catalog-shell.component.ts — bản hoàn chỉnh về DI/render
import { AsyncPipe } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  inject,
} from '@angular/core';

@Component({
  selector: 'app-equipment-catalog-shell',
  standalone: true,
  imports: [AsyncPipe],
  providers: [EquipmentCatalogStore],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (store.vm$ | async; as vm) {
      <section aria-label="Danh mục thiết bị">
        <label for="search">Tìm thiết bị</label>
        <input
          #search
          id="search"
          type="search"
          [value]="vm.filters.text"
          (input)="store.setText(search.value)"
        />

        <label for="city">Thành phố</label>
        <select
          #city
          id="city"
          [value]="vm.filters.cityId ?? ''"
          (change)="store.setCity(city.value || null)"
        >
          <option value="">Tất cả</option>
          <option value="HCM">TP. Hồ Chí Minh</option>
          <option value="HN">Hà Nội</option>
        </select>

        <label>
          <input
            #availableOnly
            type="checkbox"
            [checked]="vm.filters.onlyAvailable"
            (change)="store.setOnlyAvailable(availableOnly.checked)"
          />
          Chỉ hiện thiết bị sẵn sàng
        </label>

        <label for="sort">Sắp xếp</label>
        <select
          #sort
          id="sort"
          [value]="vm.filters.sortOrder"
          (change)="changeSort(sort.value)"
        >
          <option value="title-asc">Tên A–Z</option>
          <option value="price-asc">Giá tăng dần</option>
          <option value="price-desc">Giá giảm dần</option>
        </select>

        <button type="button" (click)="store.loadAll()">
          Tải lại danh sách
        </button>

        @switch (vm.phase.kind) {
          @case ('idle') {
            <p>Chưa tải danh sách.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải...</p>
          }
          @case ('error') {
            <p role="alert">Không thể tải danh sách.</p>
          }
          @case ('success') {
            <p>{{ vm.visibleCount }} thiết bị phù hợp.</p>
            @if (vm.visibleCount === 0) {
              <p>Không tìm thấy thiết bị theo bộ lọc.</p>
            } @else {
              @for (item of vm.visibleItems; track item.id) {
                <button
                  type="button"
                  (click)="store.selectItem(item.id)"
                >
                  {{ item.title }} — {{ item.pricePerDayVnd }} VND/ngày
                </button>
              }
            }
            @if (vm.selectedItem; as selected) {
              <aside>
                Đã chọn: {{ selected.title }}
              </aside>
            }
          }
        }
      </section>
    }
  `,
})
export class EquipmentCatalogShellComponent implements OnInit {
  readonly store = inject(EquipmentCatalogStore);

  ngOnInit(): void {
    this.store.loadAll();
  }

  changeSort(raw: string): void {
    if (raw === 'title-asc'
      || raw === 'price-asc'
      || raw === 'price-desc') {
      this.store.setSortOrder(raw);
    }
  }
}
```

**Những quyết định được chủ đích:**

- Có **một `AsyncPipe`** cho `vm$`, không tự `subscribe()` để gán biến view.
- `@for (...; track item.id)` dùng ID nghiệp vụ ổn định, không dùng index làm định danh khi sort/filter.
- Component gọi updater khi input đổi; không gọi HTTP từ template qua selector. `loadAll()` là method Effect duy nhất được gọi khi mở trang hoặc nhấn nút.
- `changeSort` kiểm tra chuỗi đầu vào runtime trước khi gọi updater; TypeScript `SortOrder` không tự kiểm tra giá trị từ DOM.
- `OnPush` kết hợp `AsyncPipe`: khi VM có emission mới, pipe đánh dấu view cần được kiểm tra. Không giả định DOM thay đổi đồng bộ ngay tại `setCity()`.

`vm.selectedItem` vẫn có thể giữ E-31 dù không nằm trong visible list sau khi filter. Nếu đây là UX không mong muốn, thay `selectedItem$` bằng `selectedVisibleItem$` hoặc viết updater reset lựa chọn khi filter đổi. **Phải xác định ngữ nghĩa trước**, đừng tùy tiện xóa selectedId trong projector vì projector không được thay state.

## 15. Nhiều component con cần dùng một VM chung

Khi trang được tách thành filter bar, results và summary, vẫn giữ **một chủ sở hữu**:

```text
EquipmentCatalogShell (providers: [EquipmentCatalogStore])
   ├─ EquipmentCatalogFilters → inject(Store) → setText/setCity
   ├─ EquipmentCatalogResults → inject(Store) → vm$ | async
   └─ EquipmentCatalogSummary → inject(Store) → visibleCount$
```

Nếu các child không tự provide `EquipmentCatalogStore`, chúng dùng **cùng instance của shell**. Ngược lại, nếu mỗi child có:

```ts
// Chống mẫu nếu ba child cần cùng một workflow:
@Component({
  providers: [EquipmentCatalogStore],
  // ...
})
export class EquipmentCatalogResultsComponent {}
```

thì results có thể nhìn một store khác với filter bar, và gõ filter ở component A không cập nhật component B. DI scope ảnh hưởng tính đúng của data flow không kém thuật toán selector.

### Có bắt buộc mọi child subscribe `vm$` không?

Không. Component danh sách có thể dùng `visibleItems$`; thanh tóm tắt dùng `visibleCount$`; một component phức tạp dùng `vm$`. Cả ba vẫn **dẫn xuất từ cùng state nguồn**. Một `vm$` toàn trang tiện để giảm các nhánh `async` lồng nhau, nhưng không bắt buộc một child nhỏ nhận mọi field mà nó không dùng.

Nếu child chỉ cần một item từ input cha, có thể **truyền `@Input()` hoặc Signal input** thay vì inject toàn bộ store. Chọn đường có API rõ nhất cho từng cấp component.

### Tránh kích hoạt HTTP trong từng child

Khi cả filter bar, results và summary đều gọi `loadAll()` trong `ngOnInit`, ba request có thể liên tục hủy nhau qua `switchMap`. Hãy giao trách nhiệm **khởi tải** cho shell hoặc một owner duy nhất. Selector phát giá trị không phải là lệnh yêu cầu tải; subcomponents đọc state không được vô tình gây side effect.

## 16. Tham số ID: selector cố định, selector động và những khác biệt

Nếu một card cần lấy một thiết bị theo ID từ danh sách đang có, có thể cung cấp ID khi tạo selector. Trong ComponentStore, một pattern là selector factory:

```ts
// Trong EquipmentCatalogStore
equipmentById$(id: string) {
  return this.select(
    this.items$,
    items => items.find(item => item.id === id) ?? null,
  );
}
```

Consumer tạo **một Observable cho mỗi ID có ý nghĩa**, không gọi factory liên tục trong getter của template:

```ts
// Khi ID cố định suốt vòng đời component:
readonly e14$ = this.store.equipmentById$('E-14');
```

Nếu ID đổi theo `ActivatedRoute.paramMap`, cần chuyển subscription khi param đổi:

```ts
// equipment-detail.component.ts
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { distinctUntilChanged, map, of, switchMap } from 'rxjs';

@Component({
  standalone: true,
  selector: 'app-catalog-detail',
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (selected$ | async; as item) {
      <h2>{{ item.title }}</h2>
    } @else {
      <p>Chưa có thiết bị trong danh sách đã tải.</p>
    }
  `,
})
export class CatalogDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly catalog = inject(EquipmentCatalogStore);

  readonly selected$ = this.route.paramMap.pipe(
    map(params => params.get('equipmentId')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of(null)
        : this.catalog.equipmentById$(id)
    ),
  );
}
```

Ở đây **không cần import/inject `Store` từ `@ngrx/store`**: danh sách đang nằm trong **ComponentStore cục bộ**. `AsyncPipe` dọn subscription khi component bị destroy; `switchMap` chuyển selector theo ID mới nếu component được router tái sử dụng.

**Lưu ý `null`:** Item không có trong ComponentStore có thể vì chưa tải, chưa được phép xem hoặc không nằm trong tập dữ liệu đã tải; không được suy selector trả `null` đồng nghĩa backend 404. Muốn hiển thị loading/404 thật cần status theo ID hoặc metadata từ API.

### Query có cần selector factory?

Nếu query được lưu **trong state ComponentStore**, `visibleItems$` đã nhận `filters$` làm input. Không cần tạo selector mới mỗi lần người dùng gõ. Nếu query là biến Observable ngoài store, có thể dùng `combineLatest` hoặc đưa query vào state qua updater; tránh đồng thời giữ hai bản query writable mà không có chủ sở hữu rõ ràng.

## 17. Khi nguồn tham số là Router hoặc Reactive Forms

Một ComponentStore có thể nhận sự kiện từ route/form; cần xác định **nguồn sự thật của query** trước khi ghép VM.

### Query từ Router

Nếu muốn chia sẻ link search và hỗ trợ back/forward, có thể xem URL là nguồn query. Shell nghe `queryParamMap` và gọi updater:

```ts
// Trích đoạn bên trong shell component
import { ActivatedRoute } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { map, distinctUntilChanged } from 'rxjs';

private readonly route = inject(ActivatedRoute);

constructor() {
  this.route.queryParamMap.pipe(
    map(params => ({
      text: params.get('q') ?? '',
      cityId: params.get('city'),
    })),
    distinctUntilChanged((a, b) =>
      a.text === b.text && a.cityId === b.cityId
    ),
    takeUntilDestroyed(),
  ).subscribe(({ text, cityId }) => {
    this.store.setText(text);
    this.store.setCity(cityId);
  });
}
```

Đây là **mảnh code minh họa cho phương án URL authoritative**, không copy cùng template ở mục 14 mà vẫn để input event gọi updater trực tiếp; khi URL là nguồn, input event nên gọi `router.navigate` cập nhật query params, rồi adapter mới cập nhật Store. Tránh tạo vòng URL → Store → URL hoặc hiển thị URL khác query đã áp dụng.

Khi cần nguyên tử hóa hai field và hạn chế emission trung gian, tạo **một updater** `setSearchCriteria({text,cityId})` thay vì gọi hai updater liên tiếp. Đó là cách giữ VM có một chuyển đổi nhất quán với một navigation event.

### Query từ Reactive Forms

`FormGroup` sở hữu giá trị, validity và trạng thái touched/dirty của input. Nếu ứng dụng có form lớn, không nhất thiết mirror mọi control vào ComponentStore. Có thể chỉ tạo snapshot query khi người dùng submit hoặc nhận `valueChanges` đã `debounceTime` để điều chỉnh bộ lọc.

```ts
// Phác thảo submit trong component có FormGroup typed.
const { text, cityId } = this.form.getRawValue();
this.store.setSearchCriteria({
  text: text.trim(),
  cityId: cityId || null,
});
```

Với cách này cần bổ sung updater `setSearchCriteria` như sau:

```ts
// Trong EquipmentCatalogStore
readonly setSearchCriteria = this.updater(
  (state, criteria: { text: string; cityId: string | null }) => ({
    ...state,
    filters: {
      ...state.filters,
      text: criteria.text,
      cityId: criteria.cityId,
    },
  }),
);
```

Lưu ý `getRawValue()` trả cả disabled control; cần lọc field/kiểm tra quyền trước khi gửi API. ComponentStore không thay thế chức năng validation của Reactive Forms.

## 18. Memoization, equality và thứ tự emission

Trong ComponentStore, `select` dẫn xuất Observable từ state và các selector khác. Cơ chế so sánh kết quả giúp consumer không nhận một giá trị **tương đương theo bộ so sánh mặc định** mỗi khi một phần state không liên quan thay đổi. Nhưng cần hiểu rõ điều gì được so sánh.

### Object mới có thể tạo emission mới

```ts
const before = {
  filters: { text: 'xe', cityId: null },
};
const after = {
  filters: { text: 'xe', cityId: null },
};

// before.filters !== after.filters
// dù các trường text/cityId bằng nhau.
```

Với object/array, equality mặc định dựa vào **tham chiếu**, không tự đi sâu so mọi field. Nếu updater luôn tạo `filters` mới dù text không đổi, `filters$` có thể phát và `visibleItems$` chạy lại. Đó là lý do `setTextIfChanged` ở mục 11 có ích khi thao tác lặp nhiều.

Với primitive như `visibleCount`:

```ts
readonly visibleCount$ = this.select(
  this.visibleItems$,
  items => items.length,
);
```

Nếu bộ lọc đổi nhưng kết quả vẫn có **2** item, projector có thể chạy lại nhưng `visibleCount$` thường không phát **giá trị số 2 trùng nhau**. Trong khi đó, `visibleItems$` có thể trả một array khác tham chiếu dù nội dung bằng nhau, nên VM có thể phát lại. Không coi selector là phép bảo đảm “một lần tính cho mọi query giống nội dung”.

### `select({ ... })` nhận nhiều giá trị đầu vào

Nếu một updater thay cả `items` và `status` trong cùng transition, các selector `items$`, `status$`, `phase$`, `visibleItems$` có thể phát ở những thời điểm khác nhau trong cùng lượt xử lý tùy cấu hình. VM ghép từ các stream không nên được hiểu là một **transaction snapshot atomic** trong mọi tình huống.

**Tránh UI trung gian không mong muốn** bằng các nguyên tắc:

1. Trong một updater, đổi những field thuộc cùng transition **bằng một state mới**, ví dụ `markSucceeded` đổi `items/status/errorCode` cùng lúc.
2. Để VM dùng `phase.kind` quyết định nhánh hiển thị; không render `visibleItems` khi status vẫn `loading`.
3. Khi cần gộp các synchronous emissions vào một lần hiển thị, có thể dùng cấu hình debounce của ComponentStore ở nơi phù hợp.

Trong các phiên bản NgRx ComponentStore hỗ trợ `SelectConfig`, ví dụ:

```ts
// Biến thể: coalesce emissions đồng bộ cho VM.
readonly vm$ = this.select({
  phase: this.phase$,
  filters: this.filters$,
  visibleItems: this.visibleItems$,
  visibleCount: this.visibleCount$,
  selectedId: this.selectedId$,
  selectedItem: this.selectedItem$,
}, { debounce: true });
```

**Đây là biến thể thay thế định nghĩa `vm$` ở mục 9, không khai báo cả hai trong cùng class.** `debounce: true` nhằm gộp các lần phát **đồng bộ** trong một lượt cập nhật state, không phải chờ người dùng ngừng gõ 300 ms. Nếu cần debounce input, dùng `debounceTime` ở luồng form/route riêng.

Một hệ quả quan trọng cho test: khi bật debounce selector, không nên ngay sau updater đồng bộ giả định VM đã phát; dùng `fakeAsync/flushMicrotasks()`, `fixture.whenStable()` hoặc thời điểm chờ thích hợp với scheduler/phiên bản thư viện.

### Không tạo selector mới trong getter/template

```ts
// Chống mẫu trong component:
get vm$() {
  return this.store.select(s => ({
    status: s.status,
    selectedId: s.selectedId,
  }));
}
```

Mỗi lần getter chạy có thể tạo một Observable selector mới và khiến `AsyncPipe` đổi subscription không cần thiết. Hãy **khai báo selector một lần trong ComponentStore** hoặc giữ một Observable ổn định như `readonly vm$ = this.store.vm$` trong component.

### Có cần tùy biến comparator?

Nếu dữ liệu thường xuyên tạo object mới cùng nội dung, có thể dùng `distinctUntilChanged` với comparator có ý nghĩa ở **ranh giới phù hợp**:

```ts
import { distinctUntilChanged } from 'rxjs';

const stableFilters$ = store.filters$.pipe(
  distinctUntilChanged((a, b) =>
    a.text === b.text
    && a.cityId === b.cityId
    && a.onlyAvailable === b.onlyAvailable
    && a.sortOrder === b.sortOrder
  ),
);
```

Đây là **mảnh code ở consumer** có biến `store` được inject. Nó không thay code lõi của store nếu không cần. Comparator chỉ hợp lệ nếu tất cả field **thực sự ảnh hưởng kết quả** đã được so; quên `sortOrder` sẽ làm UI giữ thứ tự cũ dù người dùng đổi sort.

## 19. Khi template muốn dùng Signals thay vì `async` pipe

NgRx ComponentStore tập trung vào Observable selectors. Nếu ứng dụng dùng Angular Signals cho view, có thể **chuyển một Observable VM ổn định sang Signal một lần**:

```ts
// component variant — dùng thay cho AsyncPipe ở mục 14
import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-catalog-summary-signal',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm(); as data) {
      <p>{{ data.visibleCount }} mục</p>
      @if (selectedTitle(); as title) {
        <p>Đã chọn: {{ title }}</p>
      }
    }
  `,
})
export class CatalogSummarySignalComponent {
  private readonly catalog = inject(EquipmentCatalogStore);
  readonly vm = toSignal(this.catalog.vm$, { initialValue: null });
  readonly selectedTitle = computed(() =>
    this.vm()?.selectedItem?.title ?? null
  );
}
```

`toSignal` subscribe vào `vm$` tại injection context và tự dọn theo vòng đời component mặc định. Việc gọi `vm()` hoặc `selectedTitle()` chỉ **đọc Signal đã tồn tại**, không tạo Observable mới.

**Không viết**:

```ts
// Chống mẫu: tạo subscription/Signal mới bên trong computed.
// readonly vm = computed(() => toSignal(this.catalog.vm$)());
```

Tùy phiên bản `@ngrx/component-store` được cài, API `selectSignal` có thể hỗ trợ chọn trực tiếp state thành Signal:

```ts
// Khi phiên bản ComponentStore hỗ trợ selectSignal:
readonly statusSignal = this.selectSignal(state => state.status);
```

Trước khi dùng API theo phiên bản này, kiểm tra package versions/type definitions của dự án; **bài học không giả định mọi phiên bản cũ đều có `selectSignal`**. Dù dùng `AsyncPipe` hay `toSignal`, **không biến cả hai thành hai nguồn state writable riêng**.

### Khi nào nên dùng đường nào?

| Nhu cầu | Cách thường đơn giản hơn |
|---|---|
| Template có một VM Observable và ít dẫn xuất thêm | `AsyncPipe` đọc `vm$` |
| Component đã dùng Signals và cần `computed` trên VM | `toSignal(vm$)` một lần |
| ComponentStore phiên bản hỗ trợ `selectSignal` và cần slice thuần | `selectSignal(projector)` |
| Hai component con cần cùng state | Provide cùng ComponentStore, mỗi child đọc selector cần thiết |
| State cực nhỏ chỉ trong một component | Có thể dùng `signal/computed` trực tiếp, không nhất thiết ComponentStore |

## 20. Đổi scope, callback cũ và tính đúng của VM

Một ComponentStore có thể được cung cấp ở feature shell, nhưng **shell không nhất thiết bị destroy ngay khi đổi tenant**. Nếu state chứa danh sách thiết bị theo quyền của tenant A, khi chuyển B cần thực hiện:

```text
Tenant A:
  loadAll() → HTTP đang chạy hoặc state success(A)

Session adapter xác minh Tenant B:
  → invalidateRequests$.next()
  → setState(initialCatalogState)
  → bắt đầu tải dữ liệu Tenant B khi đã có quyền hợp lệ

HTTP A cũ trả trễ:
  → subscription đã bị hủy: không gọi markSucceeded(A)
  → VM không được hiển thị A dưới tenant B.
```

Đây là lý do ở mục 12 có `resetForScopeChange()`, chứ không chỉ `markLoading()` khi gọi request B. `switchMap` mới chỉ hủy khi một trigger `loadAll()` mới xảy ra; đổi scope **không tự phát trigger** nếu auth adapter không làm.

### Khi cancellation không phải lớp bảo vệ duy nhất

Trong các tích hợp ngoài `HttpClient`, một SDK có thể dùng Promise hoặc callback không hỗ trợ hủy thực sự. Khi ấy cần **request generation/scope token** để chặn kết quả cũ trước khi cập nhật state:

```ts
// Pseudocode độc lập: token guard cho callback không thể hủy.
let generation = 0;

function resetScope(): void {
  generation++;
  clearVisibleData();
}

async function loadFromSdk(): Promise<void> {
  const current = ++generation;
  const result = await sdkReadAll();
  if (current !== generation) return;
  commitResult(result);
}
```

`clearVisibleData`, `sdkReadAll`, `commitResult` trong pseudocode là các thao tác của ứng dụng chưa khai báo trong bài; mục đích là **làm rõ thuật toán chống stale response**. Một hệ thống nghiêm ngặt hơn nên có `scopeEpoch` và `requestId` thực sự trong state/event, thay vì chỉ counter trong closure, đặc biệt khi có nhiều entity độc lập.

**Không dùng frontend scope token để phân quyền.** Backend vẫn phải xác thực session và tenant. Các cache khác như service `shareReplay`, IndexedDB hoặc bộ nhớ root injector cần kế hoạch invalidate riêng; `setState(initial)` chỉ reset đúng ComponentStore instance.

### Với server paging và nhiều query

Nếu `GET /api/equipment` của ứng dụng thực chỉ trả một trang, không được dùng `visibleCount$` làm tổng kết quả backend. Một VM trang server thường cần `queryKey`, `page`, `pageSize`, `totalCount` do API trả cùng trạng thái tải **theo query**. Khi query mới được phát, Effect hủy request cũ theo chính sách, guard kết quả tương ứng và VM chỉ đọc entry đã đúng key/scope.

Ví dụ này chọn **toàn bộ dataset trong một feature** để tập trung học `select` và VM; không thể suy các số đếm của client thành số liệu toàn hệ thống nếu nguồn không đầy đủ.

## 21. Bộ fixture dùng chung cho các bài kiểm thử

Trước khi kiểm tra selector hoặc UI, tạo một bộ dữ liệu nhỏ có thứ tự rõ ràng, để xác định kết quả bằng tay:

```ts
// equipment-catalog.fixtures.ts — chỉ dùng trong tests
export const catalogFixture: readonly Equipment[] = [
  {
    id: 'E-14',
    title: 'Xe đạp địa hình',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 60000,
  },
  {
    id: 'E-27',
    title: 'Máy ảnh',
    cityId: 'HN',
    available: true,
    pricePerDayVnd: 120000,
  },
  {
    id: 'E-31',
    title: 'Ống kính',
    cityId: 'HCM',
    available: false,
    pricePerDayVnd: 45000,
  },
  {
    id: 'E-42',
    title: 'Máy khoan',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 85000,
  },
  {
    id: 'E-50',
    title: 'Bàn làm việc',
    cityId: 'HN',
    available: false,
    pricePerDayVnd: 90000,
  },
];
```

Các dự đoán:

| Filter/sort | ID hiển thị | Số lượng |
|---|---|---:|
| HCM, available, giá tăng | `E-14, E-42` | 2 |
| HCM, tất cả, giá tăng | `E-31, E-14, E-42` | 3 |
| HN, available | `E-27` | 1 |
| HN, available, text “ống” | Không có ID | 0 |
| Chưa filter, giá tăng | `E-31, E-14, E-42, E-50, E-27` | 5 |

Nếu đã chọn `E-31` trước khi bật filter available, `selectedItem$` vẫn trả E-31 (lấy từ **toàn bộ `items`**), còn `selectedVisibleItem$` trả `null`. Đây là hai kết quả không mâu thuẫn vì hợp đồng chọn khác nhau.

## 22. Unit test projector không cần Angular

Phép lọc/sort thuần có thể test trực tiếp trước khi viết `TestBed`:

```ts
// equipment-catalog.projectors.spec.ts
describe('catalog projectors', () => {
  const hcmAvailable: CatalogFilters = {
    text: '',
    cityId: 'HCM',
    onlyAvailable: true,
    sortOrder: 'price-asc',
  };

  it('lọc HCM + available rồi sắp xếp giá tăng', () => {
    const items = deriveVisibleEquipment(
      catalogFixture, hcmAvailable
    );
    expect(items.map(item => item.id))
      .toEqual(['E-14', 'E-42']);
    expect(items.map(item => item.pricePerDayVnd))
      .toEqual([60000, 85000]);
  });

  it('tìm theo text không phân biệt hoa thường/khoảng trắng', () => {
    const items = deriveVisibleEquipment(catalogFixture, {
      ...hcmAvailable,
      text: '  MÁY  ',
    });
    expect(items.map(item => item.id)).toEqual(['E-42']);
  });

  it('giữ lựa chọn theo ID ngay cả khi item bị filter ẩn', () => {
    const selected = findSelectedEquipment(
      catalogFixture, 'E-31'
    );
    const visible = deriveVisibleEquipment(
      catalogFixture, hcmAvailable
    );

    expect(selected?.title).toBe('Ống kính');
    expect(visible.some(item => item.id === 'E-31')).toBeFalse();
  });

  it('trả null khi ID không có trong state', () => {
    expect(findSelectedEquipment(catalogFixture, 'E-99'))
      .toBeNull();
    expect(findSelectedEquipment(catalogFixture, null))
      .toBeNull();
  });

  it('không làm thay đổi thứ tự mảng đầu vào', () => {
    const before = catalogFixture.map(item => item.id);
    deriveVisibleEquipment(catalogFixture, {
      ...hcmAvailable,
      onlyAvailable: false,
    });
    expect(catalogFixture.map(item => item.id)).toEqual(before);
  });
});
```

Nếu projector test sai, sửa **logic dẫn xuất** trước; không cần đụng HTML hoặc HTTP. Một selector có code lọc đúng nhưng không được kết nối đúng input state sẽ được kiểm tra ở mục tiếp theo.

## 23. Test ComponentStore selector và VM qua `TestBed`

ComponentStore là injectable; để test các selector/projection của một instance, cung cấp store và API giả trong `TestBed`. Không cần `provideMockStore` của NgRx Store toàn cục chỉ để tạo một ComponentStore.

```ts
// equipment-catalog.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';

describe('EquipmentCatalogStore selectors', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentCatalogStore,
        {
          provide: EquipmentCatalogApiService,
          useValue: { loadAll: () => of(catalogFixture) },
        },
      ],
    });
  });

  it('ghép đúng một VM từ state và các projector', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    let vm!: CatalogViewModel;
    const subscription = store.vm$.subscribe(value => {
      vm = value;
    });

    expect(vm.phase.kind).toBe('idle');
    store.markSucceeded(catalogFixture);
    store.setCity('HCM');
    store.setOnlyAvailable(true);
    store.setSortOrder('price-asc');
    store.selectItem('E-31');

    expect(vm.phase.kind).toBe('success');
    expect(vm.visibleCount).toBe(2);
    expect(vm.visibleItems.map(item => item.id))
      .toEqual(['E-14', 'E-42']);
    expect(vm.selectedId).toBe('E-31');
    expect(vm.selectedItem?.title).toBe('Ống kính');

    subscription.unsubscribe();
  });

  it('phân biệt loading/error/success rỗng', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    let vm!: CatalogViewModel;
    let emptyReason!: EmptyReason;

    const vmSub = store.vm$.subscribe(value => { vm = value; });
    const emptySub = store.emptyReason$.subscribe(value => {
      emptyReason = value;
    });

    store.markLoading();
    expect(vm.phase.kind).toBe('loading');
    expect(emptyReason).toBeNull();

    store.markFailed('NETWORK_OR_SERVER');
    expect(vm.phase).toEqual({
      kind: 'error', code: 'NETWORK_OR_SERVER',
    });
    expect(emptyReason).toBeNull();

    store.markSucceeded([]);
    expect(vm.phase.kind).toBe('success');
    expect(vm.visibleCount).toBe(0);
    expect(emptyReason).toBe('no-data');

    vmSub.unsubscribe();
    emptySub.unsubscribe();
  });

  it('đổi onlyAvailable không thay source items và số đếm đúng', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    let sourceItems!: readonly Equipment[];
    let visibleCount = -1;

    const sourceSub = store.items$.subscribe(items => {
      sourceItems = items;
    });
    const countSub = store.visibleCount$.subscribe(count => {
      visibleCount = count;
    });

    store.markSucceeded(catalogFixture);
    const sourceAfterSuccess = sourceItems;
    expect(visibleCount).toBe(5);

    store.setOnlyAvailable(true);
    expect(visibleCount).toBe(3); // E-14, E-27, E-42
    expect(sourceItems).toBe(sourceAfterSuccess);
    expect(sourceItems.length).toBe(5);

    sourceSub.unsubscribe();
    countSub.unsubscribe();
  });
});
```

**Chú ý về timing:** những test này dùng selector không cấu hình `debounce: true`, nên theo dõi emission trong subscription với state updater đồng bộ. Nếu bật debounce ở `vm$` như biến thể mục 18, cần đồng bộ lượt phát theo scheduler trước assertion. Không đổi config rồi giữ nguyên test timing mà không kiểm tra.

### Test hai selector có ngữ nghĩa lựa chọn khác nhau

```ts
const store = TestBed.inject(EquipmentCatalogStore);
let selected!: Equipment | null;
let visibleSelected!: Equipment | null;

const a = store.selectedItem$.subscribe(item => { selected = item; });
const b = store.selectedVisibleItem$.subscribe(item => {
  visibleSelected = item;
});

store.markSucceeded(catalogFixture);
store.selectItem('E-31');
store.setOnlyAvailable(true);

expect(selected?.id).toBe('E-31');
expect(visibleSelected).toBeNull();

a.unsubscribe();
b.unsubscribe();
```

Đoạn test này **nằm trong TestBed setup ở trên**, với store đã có selector `selectedVisibleItem$` ở mục 8. Nó minh họa việc đặt tên selector theo hợp đồng: item được chọn vẫn tồn tại trong dataset nhưng không còn là item **đang hiển thị**.

## 24. Test Effect và HTTP: VM chuyển pha đúng

`HttpTestingController` kiểm tra luồng thực giữa ComponentStore Effect và API adapter:

```ts
// equipment-catalog.http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentCatalogStore loadAll', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        EquipmentCatalogStore,
        EquipmentCatalogApiService,
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('idle → loading → success với VM đúng dữ liệu API', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    const http = TestBed.inject(HttpTestingController);
    let vm!: CatalogViewModel;
    const subscription = store.vm$.subscribe(value => { vm = value; });

    expect(vm.phase.kind).toBe('idle');
    store.loadAll();
    expect(vm.phase.kind).toBe('loading');

    const request = http.expectOne('/api/equipment');
    expect(request.request.method).toBe('GET');
    request.flush(catalogFixture);

    expect(vm.phase.kind).toBe('success');
    expect(vm.visibleCount).toBe(5);
    expect(vm.visibleItems.length).toBe(5);

    subscription.unsubscribe();
    http.verify();
  });

  it('GET thứ hai hủy GET thứ nhất và chỉ nhận kết quả mới', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    const http = TestBed.inject(HttpTestingController);

    store.loadAll();
    const first = http.expectOne('/api/equipment');

    store.loadAll();
    const second = http.expectOne('/api/equipment');
    expect(first.cancelled).toBeTrue();

    second.flush([catalogFixture[0], catalogFixture[3]]);
    let vm!: CatalogViewModel;
    const subscription = store.vm$.subscribe(value => { vm = value; });
    expect(vm.phase.kind).toBe('success');
    expect(vm.visibleCount).toBe(2);
    expect(vm.visibleItems.map(item => item.id))
      .toEqual(['E-42', 'E-14']); // Sort mặc định: title-asc.

    subscription.unsubscribe();
    http.verify({ ignoreCancelled: true });
  });

  it('response sai hợp đồng chuyển error; lần sau vẫn tải được', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    const http = TestBed.inject(HttpTestingController);
    let vm!: CatalogViewModel;
    const subscription = store.vm$.subscribe(value => { vm = value; });

    store.loadAll();
    http.expectOne('/api/equipment').flush({ unexpected: true });
    expect(vm.phase).toEqual({
      kind: 'error', code: 'INVALID_RESPONSE',
    });

    store.loadAll();
    http.expectOne('/api/equipment').flush(catalogFixture);
    expect(vm.phase.kind).toBe('success');

    subscription.unsubscribe();
    http.verify();
  });

  it('reset phiên hủy HTTP đang chạy rồi xóa VM', () => {
    const store = TestBed.inject(EquipmentCatalogStore);
    const http = TestBed.inject(HttpTestingController);
    let vm!: CatalogViewModel;
    const subscription = store.vm$.subscribe(value => { vm = value; });

    store.loadAll();
    const pending = http.expectOne('/api/equipment');
    store.resetForScopeChange();

    expect(pending.cancelled).toBeTrue();
    expect(vm.phase.kind).toBe('idle');
    expect(vm.visibleCount).toBe(0);
    expect(vm.selectedItem).toBeNull();

    subscription.unsubscribe();
    http.verify({ ignoreCancelled: true });
  });
});
```

**Điểm cần phân biệt khi đọc test:**

- `request.cancelled` kiểm tra subscription HTTP phía client đã bị hủy. Nó **không** chứng minh server chưa nhận GET, và càng không phải rollback cho POST.
- `HttpTestingController.expectOne` đánh dấu request đã được match. Test match request cũ **trước khi** gọi `loadAll()` lần hai nên biết chính xác `first` và `second`.
- Test response sai hợp đồng dựa vào `parseEquipmentList` ném `EquipmentContractError`; `catchError` ở inner cập nhật `phase.error` nhưng không làm chết stream Effect.
- `http.verify({ignoreCancelled: true})` phù hợp khi có request cũ đã bị hủy; không dùng flag ấy để bỏ qua request chưa được xử lý mà vẫn active.

### Lưu ý về thứ tự tên theo tiếng Việt

Test GET thứ hai giả định `sortOrder='title-asc'` và `localeCompare('vi')`. Với `[E-14, E-42]`, tiêu đề **“Máy khoan”** đứng trước **“Xe đạp địa hình”**, nên VM có thứ tự `[E-42, E-14]`. Trong test production, nếu yêu cầu sort độc lập môi trường ICU/runtime, có thể cung cấp comparator theo tiêu chuẩn ứng dụng hoặc dùng sort theo giá/ID để tránh khác biệt locale. Không nên cứng mã thứ tự từ array response khi selector có sort riêng.

## 25. Kiểm thử template `OnPush` và một `AsyncPipe`

Test DOM chứng minh từ HTTP response đến VM rồi ra template, thay vì chỉ nhìn giá trị trong store. Feature shell ở mục 14 có `ngOnInit` gọi `loadAll()`; khi tạo component trong TestBed phải flush request ấy trước khi tương tác filter.

```ts
// equipment-catalog-shell.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

describe('EquipmentCatalogShellComponent', () => {
  it('hiển thị danh sách lọc và giữ selectedItem riêng', async () => {
    await TestBed.configureTestingModule({
      imports: [EquipmentCatalogShellComponent],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    const fixture = TestBed.createComponent(EquipmentCatalogShellComponent);
    const http = TestBed.inject(HttpTestingController);
    const store = fixture.debugElement.injector
      .get(EquipmentCatalogStore);

    fixture.detectChanges(); // ngOnInit -> loadAll()
    http.expectOne('/api/equipment').flush([...catalogFixture]);
    await fixture.whenStable();
    fixture.detectChanges();

    const root = fixture.nativeElement as HTMLElement;
    const text = () => root.textContent ?? '';

    // Chọn E-31 lúc nó còn hiển thị.
    const lensButton = Array.from(root.querySelectorAll('button'))
      .find(button => button.textContent?.includes('Ống kính'));
    expect(lensButton).toBeDefined();
    lensButton!.click();

    const city = root.querySelector('#city') as HTMLSelectElement;
    city.value = 'HCM';
    city.dispatchEvent(new Event('change', { bubbles: true }));

    const available = root.querySelector(
      'input[type="checkbox"]'
    ) as HTMLInputElement;
    available.checked = true;
    available.dispatchEvent(new Event('change', { bubbles: true }));

    const sort = root.querySelector('#sort') as HTMLSelectElement;
    sort.value = 'price-asc';
    sort.dispatchEvent(new Event('change', { bubbles: true }));

    await fixture.whenStable();
    fixture.detectChanges();

    expect(text()).toContain('2 thiết bị phù hợp');
    const visibleButtons = Array.from(root.querySelectorAll('button'))
      .filter(button => button.textContent?.includes('VND/ngày'));
    expect(visibleButtons.length).toBe(2);
    expect(visibleButtons[0].textContent).toContain('Xe đạp địa hình');
    expect(visibleButtons[1].textContent).toContain('Máy khoan');

    // E-31 vẫn được chọn theo toàn bộ items nhưng đã bị filter ẩn.
    expect(root.querySelector('aside')?.textContent)
      .toContain('Ống kính');
    expect(visibleButtons.some(button =>
      button.textContent?.includes('Ống kính')
    )).toBeFalse();

    fixture.destroy();
    http.verify();
  });
});
```

Test dùng `fixture.debugElement.injector.get` để lấy **store của shell**, không lấy nhầm một instance khác từ root. Nếu project có setup change detection khác, luôn dùng `fixture.whenStable()/detectChanges()` phù hợp thay vì dựa vào việc HTML phải đồng bộ tức thì với updater.

### Một tình huống khác cần kiểm thử: destroy khi đang tải

```ts
// Trích đoạn một test khác, dùng cùng cấu hình TestBed ở trên.
const fixture = TestBed.createComponent(EquipmentCatalogShellComponent);
const http = TestBed.inject(HttpTestingController);

fixture.detectChanges();
const request = http.expectOne('/api/equipment');
fixture.destroy();

expect(request.cancelled).toBeTrue();
http.verify({ ignoreCancelled: true });
```

Khi shell destroy, ComponentStore do shell provide cũng bị destroy; Effect subscription của store phải dọn GET đang chạy. Test này phân biệt **vòng đời store instance** với **vòng đời dữ liệu nằm ở API/backend**.

## 26. Những lỗi thường gặp khi đọc state và ghép view model

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Template có nhiều nested `async` pipe và các nhánh khó đọc | Tự ghép nhiều luồng trong view | Tạo `vm$` bằng `this.select({ ... })` |
| `visibleCount` không khớp `visibleItems` | Lưu riêng số đếm mutable | Dẫn xuất `visibleCount$` từ `visibleItems$` |
| Lọc/sort làm sai dữ liệu ở nơi khác | Projector mutate `state.items` | Dùng `filter` và `[...items].sort(...)` |
| Chỉ thay status nhưng danh sách tính lại vô ích | Input selectors tạo array/object mới mỗi lần | Giữ state bất biến và tham chiếu ổn định |
| Cùng filters nội dung nhưng VM phát liên tục | Updater tạo object mới khi giá trị không đổi | Return state cũ hoặc comparator theo field |
| Chỉ có một kết quả rỗng nhưng hiện “không có dữ liệu” khi đang tải | Kiểm tra `items.length===0` không xét status | Phân biệt idle/loading/success/error trong VM |
| Click E-31 rồi bật onlyAvailable làm mất lựa chọn bất ngờ | Dùng `selectedVisibleItem$` khi UX muốn selected theo toàn bộ data | Chọn selector đúng ngữ nghĩa |
| Selected item bị giữ mãi dù entity đã xóa | Lưu selected object copy ngoài state | Giữ ID và dẫn xuất object từ items; quy định xử lý ID không còn |
| Một getter trả Observable selector mới trên mỗi render | Mất tính ổn định subscription | Khởi tạo selector một lần |
| Dùng `this.items$.value` | Nhầm Observable với BehaviorSubject | Dùng `AsyncPipe` hoặc selector composition |
| `select` gọi HTTP, dispatch hoặc `patchState` | Trộn dẫn xuất với side effect | Updater/effect phụ trách cập nhật và I/O |
| Child filters thay đổi nhưng child results không đổi | Hai component provide hai store instance | Provide một lần tại feature shell |
| Hai panel độc lập chia sẻ nhầm filters | Store bị provide ở scope quá cao | Tách instance theo panel |
| Cả ba child gọi `loadAll` lúc khởi tạo | Không có owner của initial load | Shell điều phối một lần |
| Route ID đổi nhưng detail vẫn là ID ban đầu | Dùng `snapshot` cố định trong component reused | `paramMap` + `switchMap` hoặc Signal ID |
| Form/URL/Store giữ ba query writable không đồng bộ | Không xác định source of truth | Chọn nguồn authoritative và adapter một chiều |
| Bật `debounce: true` mà unit test assert phát ngay | Hiểu sai coalescing đồng bộ | Đồng bộ scheduler/fixture trước assertion |
| Dùng `debounce: true` để chờ người dùng gõ xong | Nhầm selector debounce với `debounceTime(300)` | Debounce ở input stream theo UX |
| GET cũ trả sau reset, dữ liệu tenant cũ xuất hiện | Chỉ reset state, không hủy request | Invalidate subscription và guard scope |
| HTTP error làm Effect không nghe nữa | `catchError` để sai cấp | Bắt lỗi trong inner HTTP |
| Số mục trong UI bị xem là `totalCount` backend | Store chỉ giữ một trang | Dùng metadata server theo query |
| Hai nguồn store cùng lưu `items` và tự sửa | Dữ liệu authoritative bị nhân bản | Chọn một owner; các nơi khác chỉ dẫn xuất |
| Bài test selector phụ thuộc trình duyệt | Trộn projector với DOM/HTTP | Tách unit projector, store, HTTP và component tests |

### Checklist code review

Trước khi merge một `vm$` mới, tự trả lời:

1. **Nguồn thật là gì?** `items`, `filters`, `selectedId`, `status` hay một cache server theo key?
2. **Giá trị nào dẫn xuất?** `visibleItems`, `count`, `selectedItem`, `isEmpty` có cần lưu trong state không?
3. **Mỗi projector có đủ input không?** Nếu sort thay đổi, selector có thật sự phụ thuộc `sortOrder`?
4. **Projector có thuần không?** Có mutation, HTTP, đọc thời gian thực hoặc gọi updater?
5. **VM hiển thị đúng pha không?** Idle/loading/error/empty đã được phân biệt?
6. **Ai subscribe?** `AsyncPipe` hay `toSignal`? Có tạo Observable mới trong getter không?
7. **Phạm vi store là gì?** Các children có đúng một instance chung hay mỗi panel một instance độc lập?
8. **Khi route/form/tenant đổi, nguồn tham số và vòng đời request được xử lý ở đâu?**
9. **Test đã có cả điều đúng và điều bị từ chối chưa?** Không chỉ happy path HTTP.

## 27. Bài tập thực hành: ghép VM cho trang thiết bị

Trang danh mục thiết bị dùng ComponentStore theo phạm vi feature shell. Dataset giả lập:

| Thiết bị | Thành phố | Available | Giá (VND/ngày) |
|---|---|---|---:|
| `E-14` — Xe đạp địa hình | HCM | Có | 60.000 |
| `E-27` — Máy ảnh | HN | Có | 120.000 |
| `E-31` — Ống kính | HCM | Không | 45.000 |
| `E-42` — Máy khoan | HCM | Có | 85.000 |
| `E-50` — Bàn làm việc | HN | Không | 90.000 |

API giả trả **toàn bộ năm item** khi thành công. Đây là một danh sách duy nhất, không phải năm HTTP request riêng hoặc năm yêu cầu thuê khác nhau.

### Phần A — Mô hình state và selector

1. Tạo `CatalogState` với `items`, `filters`, `selectedId`, `status`, `errorCode` và state ban đầu.
2. Viết `items$`, `filters$`, `selectedId$`, `status$`, `errorCode$` bằng `this.select(state => ...)`.
3. Viết `deriveVisibleEquipment` chỉ lấy thiết bị HCM, available, sort theo giá tăng dần. Tính danh sách ID và số đếm bằng tay.
4. Viết `visibleItems$` bằng hai input selector `items$`, `filters$`; viết `visibleCount$` dựa trên `visibleItems$`.
5. Viết `selectedItem$` lấy theo `selectedId` từ **toàn bộ items**. Nếu selectedId là E-31, điều gì xảy ra khi bật onlyAvailable?
6. Viết `selectedVisibleItem$` khác với `selectedItem$` và giải thích khi nào UI cần mỗi loại.
7. Ghép `vm$` bằng `this.select({ ... })` gồm `phase`, `filters`, `visibleItems`, `visibleCount`, `selectedItem`.
8. Phân biệt các trạng thái `idle/items=[]`, `loading/items=[]`, `success/items=[]`, `error/items=[]`. Khi nào được hiển thị “không có thiết bị”?

### Phần B — Updater, Effects và UI

9. Viết updater `setCity` và `setOnlyAvailable` có update bất biến. Khi filter đổi, có cần updater `setVisibleCount` không?
10. Viết `markLoading`, `markSucceeded`, `markFailed` sao cho `status/errorCode/items` nhất quán.
11. Tạo `loadAll` bằng ComponentStore `effect` và `switchMap`. Vì sao trường hợp **một danh sách mới thay danh sách cũ** phù hợp với `switchMap`?
12. Nếu API trả lỗi trong một lần GET, đặt `catchError` ở đâu để lần `loadAll()` tiếp theo vẫn hoạt động?
13. Đặt `providers: [EquipmentCatalogStore]` ở feature shell; ba child filters/results/summary sẽ inject instance nào?
14. Viết template `OnPush` đọc `vm$` qua một `AsyncPipe`, có `@switch` trên `phase.kind` và `@for` theo `item.id`.
15. Nếu ứng dụng muốn dùng Signals trong component, dùng `toSignal(vm$)` ở đâu? Vì sao không tạo nó bên trong `computed`?

### Phần C — Trường hợp biên và tối ưu

16. Khi `setText('xe')` được gọi hai lần với cùng giá trị, vì sao một updater tạo object mới có thể làm projector chạy lại? Nêu một cách tránh.
17. So sánh `select({ ... }, { debounce: true })` với `debounceTime(300)` từ Reactive Forms: cả hai có cùng mục tiêu không?
18. Route chuyển `/equipment/E-14` sang `/equipment/E-27` nhưng component không destroy. Viết pipeline `paramMap → distinctUntilChanged → switchMap` sang selector theo ID.
19. Nếu backend chỉ gửi 20 item của trang 1 trên tổng 1.000 item, `visibleCount = 20` có phải tổng số thiết bị theo bộ lọc trên server không? Cần metadata gì?
20. Đổi từ tenant A sang B khi GET A đang chờ. Chỉ gọi `setState(initialCatalogState)` đã đủ chưa? Cần xử lý subscription/callback và cache nào?

### Phần D — Kiểm thử

21. Viết unit test projector và xác minh `deriveVisibleEquipment` **không mutate array nguồn**.
22. Viết test ComponentStore `vm$` khi `setCity('HCM')`, `setOnlyAvailable(true)`, `setSortOrder('price-asc')`.
23. Viết test `selectedItem$` vẫn là E-31 nhưng `selectedVisibleItem$` trở thành `null` khi lọc available.
24. Viết test `idle → loading → error → loading → success` và bảo đảm selector không hiện empty trong pha loading.
25. Dùng `HttpTestingController` xác minh GET thứ hai hủy GET thứ nhất; dùng API response sai hợp đồng để kiểm tra error `INVALID_RESPONSE`.
26. Viết test DOM `OnPush`: sau khi nhận năm item, chọn E-31 rồi lọc HCM/available; danh sách hiện E-14/E-42 còn ô “Đã chọn” vẫn hiện Ống kính.
27. Hủy feature shell khi GET còn pending và kiểm tra `TestRequest.cancelled`; điều đó chứng minh gì và **không** chứng minh gì về backend?

### Đáp án tự đối chiếu

Với bộ lọc **HCM + available + giá tăng**, `visibleItems` là **E-14 (60.000), E-42 (85.000)** và `visibleCount = 2`. Nếu chỉ lọc HCM không yêu cầu available, kết quả giá tăng là **E-31 (45.000), E-14 (60.000), E-42 (85.000)**, có **3** mục. E-27 chỉ thuộc HN; E-50 thuộc HN và không available.

Khi `selectedId = E-31`, `selectedItem$` vẫn là **Ống kính** sau khi bật available vì nó tra **toàn bộ items**. `selectedVisibleItem$` mới trả `null` khi E-31 không lọt bộ lọc. Không nên thay tên hoặc hành vi một selector chỉ để sửa UX mà không xác định rõ lựa chọn mong muốn.

`status='loading'` với mảng rỗng phải hiện loading; `status='error'` hiện lỗi; chỉ `status='success'` với `visibleCount=0` mới hiển thị empty. `markSucceeded` chuyển `items/status/errorCode` nhất quán; không tạo field `visibleCount` writable. Một `vm$` duy nhất giúp template đọc trạng thái và dữ liệu đã dẫn xuất bằng `AsyncPipe`.

`switchMap` hủy GET cũ khi có trigger tải danh sách mới; `resetForScopeChange` phải ngắt GET trước khi xóa state. Hủy subscription phía client không chứng minh backend chưa thực hiện request; backend vẫn phải kiểm tra quyền với user/tenant. Với cache server theo query, đếm tổng phải dựa trên metadata API, không dựa vào số item hiện đang có.

## 28. Ghi nhớ

**ComponentStore selector là phép đọc thuần từ state**, không phải một lệnh tải hoặc một bản sao state mới. Hãy xây selector cơ sở trước, kết hợp chúng thành selector dẫn xuất, rồi ghép **`vm$` qua `this.select({ ... })`** để template có một hợp đồng dữ liệu rõ ràng. Những giá trị như danh sách lọc, số lượng, item được chọn, cờ loading/empty nên được **tính từ source state**, không lưu thành các field có thể bị update độc lập.

**Ngữ nghĩa quan trọng hơn số lượng selector.** `selectedItem$` từ toàn bộ items khác `selectedVisibleItem$` từ danh sách đã lọc; `items=[]` khi đang tải khác `items=[]` khi API đã thành công. Thêm `phase` hoặc discriminated VM giúp UI hiển thị trạng thái đúng mà không suy từ một array rỗng.

Cuối cùng, đảm bảo **ComponentStore được provide đúng scope**, projector không mutate dữ liệu, `AsyncPipe` hoặc `toSignal` quản lý subscription theo vòng đời, còn updater/effect chịu trách nhiệm thay đổi state và I/O. Kiểm thử riêng logic projector, selector/VM, HTTP/cancellation và DOM sẽ chứng minh các kết quả được đọc đúng **theo bộ lọc, trạng thái và thời điểm**, không chỉ khi chạy happy path.
