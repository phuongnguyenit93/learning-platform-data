# Thiết kế selector theo định danh và tham số truy vấn

Một ứng dụng Angular quản lý thiết bị cho thuê có màn hình danh sách và màn hình chi tiết. Trang danh sách cần lọc theo thành phố, tình trạng sẵn sàng, từ khóa, kiểu sắp xếp và số trang; trang chi tiết cần lấy **đúng một thiết bị theo ID**. Nếu mỗi component tự viết `store.select(...)` rồi lọc/sắp xếp bằng logic khác nhau, hai màn hình có thể trả kết quả không nhất quán. Nếu một selector tùy tiện gọi HTTP hoặc thay đổi state, ta còn mất khả năng dự đoán và kiểm thử luồng dữ liệu.

**Selector** giải quyết ranh giới này: từ một **state đã có** và, khi cần, một **tham số đã xác định**, tạo ra giá trị mà giao diện cần đọc. Với NgRx, `createSelector` hỗ trợ kết hợp các selector đầu vào và ghi nhớ kết quả; **selector theo ID** và **selector theo tham số truy vấn** cần được thiết kế để vừa đúng dữ liệu, vừa dùng đúng cơ chế memoization.

Bài thuộc chương **Selector** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là **Thiết kế selector theo định danh và tham số truy vấn**: cách định nghĩa input, xây projector thuần, lựa chọn factory, dùng lại selector đúng vòng đời và phân biệt truy vấn dữ liệu đang có với một **lệnh tải HTTP mới**.

Các ví dụ sử dụng Angular standalone, TypeScript `strict`, NgRx Store/Entity và RxJS. Bộ dữ liệu trong bài là giả lập để tự tính kết quả, không liên quan API hay đơn thuê thật. Những snippet có comment “minh họa” được dùng để phân tích một quyết định riêng; các phần code chính được trình bày theo tên file và hướng dẫn ghép cùng nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt selector **theo định danh** (`id`), selector **theo tiêu chí truy vấn** (`query`) và lệnh **tải dữ liệu từ server**.
2. Tổ chức state danh sách chuẩn hóa bằng `EntityState`, `createEntityAdapter` và các selector cơ sở `selectEntities`/`selectAll`.
3. Xây `createSelector` thuần, có kiểu trả về rõ ràng, không mutate state hoặc gọi HTTP.
4. Viết **selector factory** `selectEquipmentById(id)` và `selectEquipmentPage(query)` với tham số được chụp bất biến.
5. Hiểu **memoization theo instance selector**, reference equality và vì sao tạo selector trong getter/template gây lãng phí.
6. Chuẩn hóa query, lọc, sắp xếp, đếm và phân trang đúng thứ tự; phân biệt tổng dữ liệu client với `totalCount` của server.
7. Kết hợp `ActivatedRoute.paramMap`, `switchMap`, `store.select` và `selectSignal` cho ID có thể đổi trong vòng đời component.
8. Quyết định nơi giữ query (URL, state cục bộ hay NgRx Store) mà không tạo hai nguồn sự thật.
9. Ngăn selector đọc nhầm dữ liệu user/tenant/epoch cũ và xử lý trạng thái loading/error/empty.
10. Kiểm thử projector thuần, selector trên state giả, integration với `MockStore` và component `OnPush`.

## 2. Selector nằm ở đâu trong luồng reactive?

Hãy tách rõ **người tạo dữ liệu**, **người lưu dữ liệu** và **người đọc dữ liệu**:

```mermaid
flowchart LR
  A["User / Route / Query"] --> B["Action / command"]
  B --> C["Effect / API"]
  C --> D["Reducer / Store"]
  D --> E["Selector theo ID hoặc Query"]
  E --> F["Observable / selectSignal"]
  F --> G["Component OnPush / Template"]
  A --> E
```

| Thành phần | Trách nhiệm | Không nên làm |
|---|---|---|
| **Action/command** | Diễn đạt ý định tải/chỉnh sửa/đổi ngữ cảnh | Tự làm projector |
| **Effect/API** | HTTP, retry, cancellation và chuẩn hóa kết quả bên ngoài | Tính VM thuần từ state bằng cách ghi thêm nhiều bản sao |
| **Reducer** | Cập nhật state bất biến theo action | Gọi HTTP hoặc đọc DOM |
| **Selector** | Đọc state và dẫn xuất giá trị theo ID/query | Dispatch, subscribe, sửa state hoặc gọi API |
| **Component** | Chọn tham số, đọc kết quả, phát sự kiện người dùng | Tự nhân bản business filter logic giữa nhiều view |

Điểm quan trọng: **`selectEquipmentById('E-01')` không tải thiết bị E-01 từ server.** Nó chỉ tìm trong state hiện tại. Nếu state chưa chứa E-01, kết quả có thể là `null`; một command/Effect khác phải quyết định có cần tải từ API hay không.

Tương tự, `selectEquipmentPage({cityId:'HCM', ...})` chỉ có thể lọc **những bản ghi đang có**. Nếu Store chỉ giữ trang 1 của server trong tổng 100 trang, selector không thể biết kết quả nằm ở trang 95 trừ khi server đã trả metadata/trang tương ứng.

## 3. Dữ liệu minh họa và những câu hỏi cần trả lời

Giả sử ứng dụng đã nhận và xác minh được **toàn bộ tập thiết bị hiện hành** của một người dùng có quyền truy cập:

| ID | Thiết bị | `cityId` | `available` | `pricePerDayVnd` |
|---|---|---|---|---:|
| `E-01` | Xe đạp địa hình | `HCM` | `true` | 60.000 |
| `E-02` | Máy ảnh | `HN` | `true` | 120.000 |
| `E-03` | Ống kính | `HCM` | `false` | 90.000 |
| `E-04` | Bàn làm việc | `HCM` | `true` | 50.000 |
| `E-05` | Máy khoan | `HCM` | `true` | 80.000 |

Đơn vị giá trong bảng là **VND/ngày**. Các ID chỉ là khóa ví dụ, không hàm ý thứ tự ưu tiên.

Ba truy vấn độc lập:

1. **Theo ID:** `E-03` trả thiết bị “Ống kính”, dù `available = false`; ID selector không tự áp dụng bộ lọc “đang sẵn sàng”.
2. **Theo query:** `cityId = HCM`, `onlyAvailable = true`, giá tăng dần, mỗi trang 2 mục. Có **3** kết quả phù hợp: `E-04` (50.000), `E-01` (60.000), `E-05` (80.000). Trang 1 gồm `E-04, E-01`; trang 2 gồm `E-05`.
3. **Theo text:** nếu thêm từ khóa `' máy '` cho query HCM/đang sẵn sàng, chỉ còn `E-05`. `E-02` cũng có tên chứa “Máy” nhưng ở thành phố HN nên không khớp query này.

Đây là **ba yêu cầu tính riêng**, không cộng số kết quả của chúng. Bài tập cuối dùng cùng dữ liệu để kiểm tra cả ID lookup và query derivation.

## 4. Mô hình domain và normalized entity state

`EntityState` giữ một danh sách ID và bảng thực thể theo ID. Điều này đặc biệt thuận tiện cho selector tra cứu định danh.

```ts
// equipment.models.ts
export interface Equipment {
  readonly id: string;
  readonly title: string;
  readonly cityId: string;
  readonly available: boolean;
  readonly pricePerDayVnd: number;
}

export type SortBy =
  | 'title-asc'
  | 'price-asc'
  | 'price-desc';

export type LoadStatus =
  | 'idle'
  | 'loading'
  | 'success'
  | 'failure';
```

```ts
// equipment.state.ts
import { EntityState, createEntityAdapter } from '@ngrx/entity';

export interface EquipmentState extends EntityState<Equipment> {
  readonly status: LoadStatus;
  readonly errorMessage: string | null;
  readonly scopeEpoch: number;
}

export const equipmentAdapter = createEntityAdapter<Equipment>({
  selectId: item => item.id,
  sortComparer: false,
});

export const initialEquipmentState: EquipmentState =
  equipmentAdapter.getInitialState({
    status: 'idle' as LoadStatus,
    errorMessage: null as string | null,
    scopeEpoch: 0,
  });
```

`ids` biểu diễn danh sách định danh, `entities` biểu diễn dictionary. Các thao tác như `setAll`, `upsertOne` và `removeOne` của entity adapter tạo state bất biến theo contract của NgRx. Không nên cập nhật trực tiếp `state.entities[id].title = ...` hoặc `state.ids.push(id)` trong reducer/projector.

Ở đây `sortComparer: false` có nghĩa adapter **không chủ động duy trì thứ tự domain nào** cho danh sách. Khi UI cần sort theo giá hoặc tên, selector/query projector sẽ tính thứ tự phù hợp với tiêu chí hiện hành.

`scopeEpoch` là số phiên bản ngữ cảnh **trong client** (ví dụ đổi tenant hoặc đăng nhập lại). Nó không phải token xác thực; backend vẫn phải kiểm tra quyền đối với dữ liệu và resource ID.

### Vì sao không lưu sẵn `filteredItems`?

```ts
// Chống mẫu: đồng thời lưu hai đại diện của cùng dữ liệu.
interface AvoidThisState {
  readonly allItems: readonly Equipment[];
  readonly filteredItems: readonly Equipment[];
  readonly selectedItem: Equipment | null;
}
```

Nếu một thiết bị đổi giá, ba bản sao có thể lệch nhau. Hợp lý hơn là giữ **nguồn dữ liệu** và **ID/query hiện hành**, rồi dùng selector hoặc `computed` dẫn xuất danh sách/thiết bị được chọn. Điều này không cấm lưu **response cache của một truy vấn server**, vì cache đó có vòng đời/metadata riêng; điểm cần tránh là nhân bản một giá trị thuần có thể tính lại mà không có lý do.

## 5. Selector cơ sở: chọn feature trước khi chọn dữ liệu

`createFeatureSelector` xác định nơi state của feature nằm trong Root Store. `getSelectors` từ entity adapter sinh các selector chuẩn.

```ts
// equipment.selectors.ts
import {
  createFeatureSelector,
  createSelector,
} from '@ngrx/store';

import { equipmentAdapter } from './equipment.state';
import { EquipmentState } from './equipment.state';

export const selectEquipmentFeature =
  createFeatureSelector<EquipmentState>('equipment');

export const {
  selectIds: selectEquipmentIds,
  selectEntities: selectEquipmentEntities,
  selectAll: selectAllEquipment,
  selectTotal: selectEquipmentTotal,
} = equipmentAdapter.getSelectors(selectEquipmentFeature);

export const selectEquipmentLoadStatus = createSelector(
  selectEquipmentFeature,
  state => state.status,
);

export const selectEquipmentError = createSelector(
  selectEquipmentFeature,
  state => state.errorMessage,
);

export const selectEquipmentScopeEpoch = createSelector(
  selectEquipmentFeature,
  state => state.scopeEpoch,
);
```

Các selector đóng vai trò khác nhau:

| Selector | Giá trị trả về | Dùng khi |
|---|---|---|
| `selectEquipmentEntities` | Dictionary `id → Equipment` | Tra cứu nhanh một ID |
| `selectAllEquipment` | Mảng tất cả thực thể trong state | Lọc/sort trên toàn tập đang lưu |
| `selectEquipmentIds` | Danh sách ID | Danh sách định danh hoặc các mối liên hệ |
| `selectEquipmentTotal` | Số thực thể **đang nằm trong Store** | Không đồng nghĩa tổng số server nếu Store chỉ giữ một trang |
| `selectEquipmentLoadStatus` | Pha tải dữ liệu | Quyết định loading/error/empty |
| `selectEquipmentScopeEpoch` | Phiên bản ngữ cảnh | Guard khi dữ liệu thay đổi phiên |

`'equipment'` phải khớp khóa feature được đăng ký trong ứng dụng, ví dụ `provideState('equipment', equipmentReducer)` trong cấu hình standalone. Nếu đăng ký tên khác, selector sẽ đọc sai nhánh; **không suy feature key từ tên file**.

Một selector nên có một nhiệm vụ dễ diễn đạt. Tạo selector dựa trên selector cơ sở giúp giảm việc nhiều phần của UI tự đi sâu vào `state.equipment.entities` và lặp cấu trúc Root Store.

## 6. Selector theo ID: factory với tham số bất biến

Trang chi tiết muốn một thiết bị theo ID. Có thể viết **selector factory** nhận ID rồi tạo một selector có projector riêng:

```ts
// equipment.selectors.ts (tiếp)
export function selectEquipmentById(id: string) {
  return createSelector(
    selectEquipmentEntities,
    entities => entities[id] ?? null,
  );
}
```

Ví dụ sử dụng:

```ts
const selectE03 = selectEquipmentById('E-03');

// Với state đã chứa bộ dữ liệu minh họa:
// store.select(selectE03) → Equipment của 'Ống kính'.
// store.select(selectEquipmentById('E-99')) → null
// nếu Store không có E-99.
```

**Điểm đúng:** factory **chụp giá trị ID** tại thời điểm gọi; selector chỉ đọc `entities` và trả object hoặc `null`. Nó không subscribe và không gọi API.

**Điểm thường nhầm:** `selectEquipmentById('E-03')` tạo **một instance selector mới** mỗi lần được gọi. Hai lời gọi với cùng ID có thể tạo hai cache memoization độc lập. Vì vậy:

```ts
// Không nên tạo selector mới trong getter được template gọi liên tục:
get selectedSelector() {
  return selectEquipmentById(this.equipmentId);
}

// Nên tạo một lần khi ID cố định cho vòng đời instance:
readonly selectedSelector = selectEquipmentById('E-03');
```

Với ID **có thể đổi theo route**, không dùng cách “tạo một lần với ID lúc khởi tạo” rồi quên cập nhật. Hãy đặt selection pipeline theo `paramMap` hoặc dùng `selectSignal(selectEquipmentEntities)` kết hợp một Signal ID (mục 12–13).

### Không nhầm ID với vị trí trong mảng

```ts
// Chống mẫu: coi ID là index.
const selected = allItems[Number(id)];
```

`E-03` không phải chỉ số array; thứ tự trong danh sách có thể đổi do sort/paging. Tra `entities[id]` là đúng nghĩa **định danh**. Nếu ID có thể null, hãy quyết định rõ `null` là “không chọn item” và không tự gán nó thành string `'null'` để truy xuất.

## 7. Selector và thời điểm chưa có dữ liệu

Nếu `selectEquipmentById('E-03')` trả `null`, có thể có nhiều nguyên nhân:

- Dữ liệu chưa được tải.
- API đang tải lại và state tạm chưa có bản ghi.
- Đã tải thành công nhưng E-03 không tồn tại hoặc bị xóa.
- User/tenant hiện tại không có quyền thấy E-03; backend không trả bản ghi này.
- Store chỉ chứa một phần dữ liệu, ví dụ **một trang server**, nên E-03 chưa nằm trong cache.

Do đó, **`null` từ selector theo ID không tự động nghĩa “404”**. Template cần kết hợp `status` (và nếu có `loadedIds`/metadata) để quyết định đang loading, không tìm thấy hay cần phát command tải ID.

```ts
export interface EquipmentDetailVm {
  readonly status: LoadStatus;
  readonly item: Equipment | null;
  readonly errorMessage: string | null;
}

export function selectEquipmentDetail(id: string) {
  return createSelector(
    selectEquipmentLoadStatus,
    selectEquipmentById(id),
    selectEquipmentError,
    (status, item, errorMessage): EquipmentDetailVm => ({
      status,
      item,
      errorMessage,
    }),
  );
}
```

Ở ví dụ này, `status` là trạng thái **tải toàn bộ danh sách**. Nếu sản phẩm có tải chi tiết từng ID, cần **trạng thái tải theo ID** hoặc query key riêng; không dùng một status toàn feature để kết luận chắc chắn về request chi tiết E-03. Đó là vấn đề mô hình dữ liệu, không phải lỗi của `createSelector`.

Khi đã có bản ghi E-03 trong dictionary, `selectEquipmentById('E-03')` trả item **bất kể** những filter của trang danh sách. Nếu UI chỉ muốn item đang thuộc kết quả lọc, đó là một yêu cầu selector khác, cần định nghĩa rõ quan hệ với query.

## 8. Query là một hợp đồng đầu vào, không phải mảng đã lọc

Một query cho trang danh sách cần những trường có ý nghĩa ổn định. Ta đặt tên cụ thể thay vì truyền một object `filters: any`:

```ts
// equipment-query.models.ts
export interface EquipmentQuery {
  readonly text: string;
  readonly cityId: string | null;
  readonly onlyAvailable: boolean;
  readonly sortBy: SortBy;
  readonly page: number;
  readonly pageSize: number;
}

export const DEFAULT_EQUIPMENT_QUERY: EquipmentQuery = {
  text: '',
  cityId: null,
  onlyAvailable: false,
  sortBy: 'title-asc',
  page: 1,
  pageSize: 2,
};
```

Lý do có `pageSize` trong query: **kích thước trang là một phần kết quả cần tính**, dù ở màn hình học tập này nó mặc định là 2. Nếu cùng query lọc/sort nhưng một màn hình có pageSize 10 và màn hình khác 20, không nên dùng một cache key giống nhau khi VM khác nhau.

### Chuẩn hóa query ở ranh giới

```ts
export function normalizeEquipmentQuery(
  input: EquipmentQuery,
): EquipmentQuery {
  return {
    text: input.text.trim().toLocaleLowerCase('vi'),
    cityId: input.cityId?.trim() || null,
    onlyAvailable: input.onlyAvailable,
    sortBy: input.sortBy,
    page: Number.isSafeInteger(input.page) && input.page >= 1
      ? input.page : 1,
    pageSize: [2, 10, 20].includes(input.pageSize)
      ? input.pageSize : 2,
  };
}
```

Hàm trả **một snapshot mới** có các giá trị nguyên thủy; không mutate input. Hai query `text = ' Xe '` và `text = 'xe'` được xem tương đương về tìm kiếm. Số trang không hợp lệ được đưa về 1; pageSize chỉ nhận các giá trị màn hình hỗ trợ.

**Quan trọng về nguồn query:** TypeScript chỉ kiểm tra code được biên dịch. Nếu `sortBy` đến từ query params URL, JSON bên ngoài hoặc localStorage, chuỗi ngoài tập `'title-asc' | 'price-asc' | 'price-desc'` phải được **kiểm tra runtime** trước khi xây `EquipmentQuery`; không ép `as SortBy` từ dữ liệu chưa tin cậy rồi giả định giá trị hợp lệ.

Ví dụ parser đơn giản:

```ts
export function parseSortBy(value: string | null): SortBy {
  if (value === 'price-asc' || value === 'price-desc') {
    return value;
  }
  return 'title-asc';
}
```

Khi dữ liệu đầu vào đến từ URL, còn phải parse `page` theo quy tắc riêng và xử lý khoảng giá/keyword/ID theo chính sách UI. Bản thân selector **không có trách nhiệm parse URL** hay xác minh quyền của user.

## 9. Projector thuần cho bộ lọc, sắp xếp và phân trang

Trước khi tạo selector NgRx, hãy viết một **hàm thuần** nhận mảng dữ liệu đã có và query rồi trả VM. Hàm này dễ test mà không cần Angular TestBed hoặc Store.

```ts
// equipment-query.ts
export interface EquipmentPageVm {
  readonly query: EquipmentQuery;
  readonly items: readonly Equipment[];
  readonly totalMatches: number;
  readonly page: number;
  readonly pageCount: number;
  readonly hasPrevious: boolean;
  readonly hasNext: boolean;
  readonly emptyReason: 'no-data' | 'no-matches' | null;
}

function compareEquipment(
  sortBy: SortBy,
): (a: Equipment, b: Equipment) => number {
  if (sortBy === 'price-asc') {
    return (a, b) =>
      a.pricePerDayVnd - b.pricePerDayVnd
      || a.id.localeCompare(b.id);
  }
  if (sortBy === 'price-desc') {
    return (a, b) =>
      b.pricePerDayVnd - a.pricePerDayVnd
      || a.id.localeCompare(b.id);
  }
  return (a, b) =>
    a.title.localeCompare(b.title, 'vi')
    || a.id.localeCompare(b.id);
}

export function deriveEquipmentPage(
  source: readonly Equipment[],
  rawQuery: EquipmentQuery,
): EquipmentPageVm {
  const query = normalizeEquipmentQuery(rawQuery);

  const filtered = source.filter(item =>
    item.title.toLocaleLowerCase('vi').includes(query.text)
    && (query.cityId === null || item.cityId === query.cityId)
    && (!query.onlyAvailable || item.available)
  );

  // sort() có side effect lên array nhận vào; luôn sao chép.
  const sorted = [...filtered].sort(compareEquipment(query.sortBy));
  const totalMatches = sorted.length;
  const pageCount = Math.ceil(totalMatches / query.pageSize);

  // Khi không có kết quả, giữ trang hiển thị là 1.
  const page = Math.min(
    query.page,
    Math.max(1, pageCount),
  );
  const start = (page - 1) * query.pageSize;
  const items = sorted.slice(start, start + query.pageSize);

  return {
    query,
    items,
    totalMatches,
    page,
    pageCount,
    hasPrevious: page > 1 && pageCount > 0,
    hasNext: page < pageCount,
    emptyReason: source.length === 0
      ? 'no-data'
      : totalMatches === 0 ? 'no-matches' : null,
  };
}
```

### Vì sao thứ tự này bắt buộc?

```text
Mảng đầy đủ đã tải và được quyền xem
   → filter theo text/city/available
   → sort tập kết quả đã lọc
   → totalMatches + pageCount
   → clamp trang hợp lệ
   → slice phần tử thuộc trang
```

Nếu phân trang trước filter, kết quả phù hợp ở trang sau sẽ không xuất hiện đúng theo nghĩa “trang 1 của kết quả”. Nếu lấy `items.length` sau `slice` làm `totalMatches`, UI chỉ thấy 1 hoặc 2 thay vì số 3 thực tế trong ví dụ.

`compareEquipment` có fallback theo `id` khi hai giá bằng nhau hoặc có cùng tiêu đề, giúp thứ tự ổn định và test có thể dự đoán. Không sử dụng `source.sort(...)` trực tiếp; state của NgRx phải được xem là bất biến.

**`emptyReason` trong hàm này chỉ xét mảng đầu vào.** Nếu Store đang loading và `source = []`, selector sẽ tính `no-data` nhưng template **không được gọi đó là “không có thiết bị”** trước khi trạng thái tải xác nhận thành công. Phần `status` phải được kết hợp ở VM tầng ngoài (mục 11).

## 10. Selector factory theo query: một instance cho một snapshot tham số

Khi query cố định trong một phần vòng đời, có thể xây selector factory bọc hàm thuần:

```ts
// equipment.selectors.ts (tiếp)
export function selectEquipmentPage(input: EquipmentQuery) {
  const query = normalizeEquipmentQuery(input);

  return createSelector(
    selectAllEquipment,
    (items): EquipmentPageVm =>
      deriveEquipmentPage(items, query),
  );
}
```

Ví dụ:

```ts
const hcmAvailablePage1 = selectEquipmentPage({
  ...DEFAULT_EQUIPMENT_QUERY,
  cityId: 'HCM',
  onlyAvailable: true,
  sortBy: 'price-asc',
  page: 1,
});

// store.select(hcmAvailablePage1) sẽ phát VM gồm
// 2 items trang 1, totalMatches = 3,
// pageCount = 2 khi Store chứa đủ 5 thiết bị.
```

Factory **đóng gói bản snapshot query** (`query` được chuẩn hóa thành một object mới). Thay đổi object `input` ở bên ngoài sau khi tạo selector **không** làm selector đó tự biết query mới. Nếu cần query mới, phải tạo selector khác hoặc thiết kế query thành một nguồn state reactive được đưa vào `createSelector` như một input riêng.

### Không tạo selector vô hạn trong getter

```ts
// Anti-pattern: mỗi lượt render một selector instance mới.
get pageSelector() {
  return selectEquipmentPage(this.currentQuery());
}
```

NgRx `createSelector` dùng memoization **trên từng instance selector**, không tự gộp cache giữa mọi instance do factory sinh ra. Một getter liên tục tạo selector mới không tận dụng cache cũ, còn nếu mỗi lần gọi `store.select(...)` với selector mới, có nguy cơ tạo subscription/công việc không cần thiết.

Chọn một trong ba cách:

1. **ID/query cố định khi component được tạo:** khởi tạo selector factory **một lần** và giữ thuộc tính.
2. **ID/query thay đổi bằng Observable (route, Reactive Forms):** dùng một pipeline `distinctUntilChanged` + `switchMap` để chuyển sang `store.select(selectEquipmentPage(query))` khi query thực sự đổi.
3. **ID/query là Signals trong component:** giữ selector Store **ổn định** cho dữ liệu nguồn (`selectEquipmentEntities`, `selectAllEquipment`), rồi dùng `computed` để lọc/tra cứu theo Signal hiện tại. Không gọi `store.selectSignal(selectorFactory(...))` ở bên trong `computed`.

Cả ba đều hợp lệ. Điều quyết định là **tham số thay đổi theo cơ chế nào**, **instance selector sống bao lâu** và **có muốn tái sử dụng phép dẫn xuất giữa nhiều view không**.

## 11. Chọn pha tải trước khi hiển thị kết quả query

Một selector cho kết quả query không nhất thiết phải gánh luôn trạng thái HTTP, nhưng **template cần biết cả hai**. Có thể xây VM với union để tránh hiển thị một mảng rỗng khi request chưa tải xong:

```ts
export type EquipmentListVm =
  | { readonly kind: 'idle' }
  | { readonly kind: 'loading' }
  | { readonly kind: 'failure'; readonly message: string }
  | ({ readonly kind: 'success' } & EquipmentPageVm);

export function selectEquipmentListVm(query: EquipmentQuery) {
  const pageSelector = selectEquipmentPage(query);

  return createSelector(
    selectEquipmentLoadStatus,
    selectEquipmentError,
    pageSelector,
    (status, error, page): EquipmentListVm => {
      if (status === 'idle') return { kind: 'idle' };
      if (status === 'loading') return { kind: 'loading' };
      if (status === 'failure') {
        return {
          kind: 'failure',
          message: error ?? 'Không thể tải thiết bị.',
        };
      }
      return { kind: 'success', ...page };
    },
  );
}
```

Khi `status === 'success'` và dữ liệu đầu vào thực sự rỗng, `emptyReason = 'no-data'` mới có nghĩa “không có bản ghi trong tập đã tải”. Khi `status === 'failure'`, VM không có `items`; template chỉ hiện lỗi và có thể phát action “Retry Requested”.

Thiết kế này giả định feature lưu **toàn bộ tập dữ liệu hiện hành** tương ứng `status`. Nếu backend phân trang, hoặc Store giữ nhiều query có trạng thái tải riêng, một `status` chung không đủ; cần `QueryResult` theo khóa query (mục 17). Không sử dụng kết quả của query A để tô nhãn thành công cho query B.

### Dữ liệu cũ trong lúc reload

VM trên lựa chọn **không hiển thị các item cũ khi đang tải**. Một UX khác có thể giữ item cũ và trạng thái `refreshing`, nhưng cần định nghĩa rõ dữ liệu đang là “stale”. Khi đổi người dùng/tenant, stale data của scope trước **không được phép** hiển thị dưới scope mới. Không dùng sự tiện lợi của selector làm lý do vượt qua ranh giới quyền.

## 12. ID từ route: `switchMap` sang selector đúng ID

Angular Router có thể giữ lại component khi URL đổi tham số nhưng vẫn ở cùng route. Do đó, code:

```ts
// Dễ sai nếu param đổi mà component không được tạo lại:
const id = this.route.snapshot.paramMap.get('equipmentId');
const selector = selectEquipmentById(id ?? '');
```

chỉ chụp ID tại thời điểm khởi tạo. Thay vì phụ thuộc hoàn toàn vào việc component được destroy/recreate, hãy nghe `paramMap`:

```ts
// equipment-detail.component.ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map, of, switchMap } from 'rxjs';

@Component({
  selector: 'app-equipment-detail',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (selected$ | async; as equipment) {
      <h2>{{ equipment.title }}</h2>
      <p>{{ equipment.pricePerDayVnd }} VND/ngày</p>
    } @else {
      <p>Chưa có chi tiết thiết bị trong Store.</p>
    }
  `,
})
export class EquipmentDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly selected$ = this.route.paramMap.pipe(
    map(params => params.get('equipmentId')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of(null)
        : this.store.select(selectEquipmentById(id))
    ),
  );
}
```

`AsyncPipe` subscribe/unsubscribe với vòng đời view. Khi `equipmentId` chuyển từ `E-03` sang `E-02`, `switchMap` ngắt subscription `store.select` theo ID cũ và tạo subscription selector cho ID mới. Không cần tự tạo/hủy `Subscription` trong component.

**`switchMap` ở đây không hủy một HTTP request**, vì `store.select` chỉ đọc Store. Nếu việc đổi ID còn phải tải một item thiếu dữ liệu, hãy phát action tải ID rồi dùng Effect điều phối HTTP riêng; selector không được gọi API.

**Nhánh `@else` chỉ biết selector đang trả `null`.** Để phân biệt loading/404/forbidden, component cần kết hợp một selector trạng thái tải chi tiết theo ID hoặc scope. Không suy “Store thiếu ID” nghĩa backend trả 404.

## 13. ID/query với Signals: đọc nguồn Store ổn định rồi `computed`

Khi một ứng dụng đang dùng Signals, có thể tránh việc tạo lại selector factory theo mọi thay đổi bằng cách subscribe **một selector cơ sở cố định**:

```ts
// equipment-detail-signals.component.ts
import {
  ChangeDetectionStrategy, Component, computed, inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map } from 'rxjs';

@Component({
  selector: 'app-equipment-detail-signals',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (selected(); as equipment) {
      <h2>{{ equipment.title }}</h2>
    } @else {
      <p>Không có item cho ID hiện tại trong Store.</p>
    }
  `,
})
export class EquipmentDetailSignalsComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly entities = this.store.selectSignal(selectEquipmentEntities);
  readonly equipmentId = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('equipmentId')),
      distinctUntilChanged(),
    ),
    { initialValue: null },
  );

  readonly selected = computed(() => {
    const id = this.equipmentId();
    return id === null ? null : this.entities()[id] ?? null;
  });
}
```

Trong cách này, `selectEquipmentEntities` là selector **ổn định**, `equipmentId` là Signal nhận giá trị route, và `selected` là phép tra cứu đồng bộ có cache theo dependency. Nếu route đổi hoặc dictionary Store đổi, `selected` có thể tính lại. `toSignal` được tạo một lần trong injection context, và mặc định gắn subscription với vòng đời thành phần.

**Không làm thế này**:

```ts
// Anti-pattern: tạo Signal mới và yêu cầu Store selection trong computed.
const selected = computed(() =>
  store.selectSignal(selectEquipmentById(equipmentId()))()
);
```

`computed` nên là phép tính thuần từ các Signal đã có; tạo thêm stream, subscribe hoặc Signal mới bên trong nó làm vòng đời tài nguyên khó đoán. Nếu ID chỉ là local state và dữ liệu đã có trong Store, dùng `entities()[id]` là đơn giản nhất.

### Truy vấn cục bộ với `computed`

```ts
// Trong component hoặc facade của trang danh sách:
readonly allEquipment = this.store.selectSignal(selectAllEquipment);
readonly query = signal<EquipmentQuery>({
  ...DEFAULT_EQUIPMENT_QUERY,
});

readonly pageVm = computed(() =>
  deriveEquipmentPage(this.allEquipment(), this.query())
);

setCity(cityId: string | null): void {
  this.query.update(q => ({ ...q, cityId, page: 1 }));
}

setPage(page: number): void {
  this.query.update(q => ({ ...q, page }));
}
```

Đoạn trên là **các thành viên đặt bên trong class Angular đã inject Store**; cần import `signal`, `computed` từ `@angular/core` và dùng `this.store` đã khởi tạo. Nó là lựa chọn **Signals-first** cho query cục bộ; không nhất thiết phải viết một `createSelector` mới cho mỗi giá trị của Signal.

Không gọi `this.query().page = page`: mutate object mà không `set/update` có thể không thông báo thay đổi đến consumer. Dùng object mới với spread để giữ luồng dữ liệu bất biến.

## 14. Query từ URL: dùng đúng một nguồn sự thật

Nếu sản phẩm muốn người dùng **sao chép đường dẫn tìm kiếm**, query params của Router thường là nguồn hợp lý cho `text`, `city`, `sort` và `page`. Trong trường hợp đó, component **không nên giữ thêm một bản WritableSignal query hoàn toàn độc lập** rồi tự đồng bộ hai chiều mỗi khi URL thay đổi.

Tạo một comparator cho **query đã được chuẩn hóa**:

```ts
export function sameEquipmentQuery(
  a: EquipmentQuery,
  b: EquipmentQuery,
): boolean {
  return a.text === b.text
    && a.cityId === b.cityId
    && a.onlyAvailable === b.onlyAvailable
    && a.sortBy === b.sortBy
    && a.page === b.page
    && a.pageSize === b.pageSize;
}
```

Component sử dụng `queryParamMap`:

```ts
// equipment-query-route.component.ts
import { AsyncPipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { distinctUntilChanged, map, switchMap } from 'rxjs';

@Component({
  selector: 'app-equipment-query-route',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      @if (vm.kind === 'loading') {
        <p>Đang tải thiết bị...</p>
      } @else if (vm.kind === 'failure') {
        <p role="alert">{{ vm.message }}</p>
      } @else if (vm.kind === 'success') {
        <p>Khớp {{ vm.totalMatches }} thiết bị.</p>
        @for (item of vm.items; track item.id) {
          <article>{{ item.title }}</article>
        }
        @if (vm.emptyReason === 'no-matches') {
          <p>Không có thiết bị phù hợp bộ lọc.</p>
        }
      }
    }
  `,
})
export class EquipmentQueryRouteComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly query$ = this.route.queryParamMap.pipe(
    map(params => normalizeEquipmentQuery({
      text: params.get('q') ?? '',
      cityId: params.get('city'),
      onlyAvailable: params.get('available') === '1',
      sortBy: parseSortBy(params.get('sort')),
      page: Number(params.get('page') ?? 1),
      pageSize: 2,
    })),
    distinctUntilChanged(sameEquipmentQuery),
  );

  readonly vm$ = this.query$.pipe(
    switchMap(query =>
      this.store.select(selectEquipmentListVm(query))
    ),
  );
}
```

Ở đây, mỗi lần query **thực sự khác** theo comparator, một selector factory mới được tạo rồi `switchMap` chuyển subscription Store sang selector đó. Không có HTTP trong `switchMap` này. `AsyncPipe` quản lý subscription cho component. Khi query không đổi (ví dụ chỉ đổi cách viết khoảng trắng), `distinctUntilChanged` tránh tạo selector mới.

Khi người dùng chọn thành phố khác hoặc đổi từ khóa, UI có thể dùng `Router.navigate([], { relativeTo: route, queryParams: ..., queryParamsHandling: 'merge' })` để sửa URL; quy tắc thông thường là **reset `page` về 1 khi bộ lọc thay đổi**. Đây là lệnh navigation tại event handler, không phải side effect trong selector.

**Nếu đã chọn URL là nguồn sự thật**, việc đặt thêm `querySignal.set(...)` trong mọi event handler rồi lại đọc URL có nguy cơ mất đồng bộ khi back/forward. Trong ứng dụng chỉ cần filter tạm thời, một Signal local như mục 13 cũng đúng; chọn theo yêu cầu deep-link, chia sẻ và vòng đời, không theo sở thích cú pháp.

## 15. Query được lưu trong NgRx Store: một selector ổn định cho toàn VM

Khi nhiều component cần biết **cùng query hiện hành**, có thể lưu query trong một feature UI thay vì tạo factory cho mọi query. Lúc này query là **input selector thứ hai**:

```ts
// equipment-search-ui.state.ts — biến thể khi query thuộc Store
export interface EquipmentSearchUiState {
  readonly query: EquipmentQuery;
}

export const selectEquipmentSearchUi =
  createFeatureSelector<EquipmentSearchUiState>('equipmentSearchUi');

export const selectCurrentEquipmentQuery = createSelector(
  selectEquipmentSearchUi,
  state => state.query,
);

export const selectCurrentEquipmentPage = createSelector(
  selectAllEquipment,
  selectCurrentEquipmentQuery,
  (items, query) => deriveEquipmentPage(items, query),
);
```

`selectCurrentEquipmentPage` là **một instance selector ổn định**; NgRx sẽ gọi projector lại khi danh sách hoặc query thay đổi theo cơ chế memoization. Khi reducer đổi filter, nó phải tạo **object query mới**; nếu mutate trực tiếp `state.query.cityId`, selector có thể không nhận ra thay đổi dựa trên reference.

```ts
// Bên trong một reducer xử lý action Query Changed:
return {
  ...state,
  query: { ...state.query, cityId: 'HCM', page: 1 },
};
```

Đây là **biến thể khác** với query URL và query Signal cục bộ; không đồng thời đưa ba nơi thành ba nguồn sự thật. Nếu muốn đồng bộ route ↔ Store, cần chọn chiều điều phối rõ ràng, có comparator và xử lý điều hướng back/forward thay vì một vòng effect A cập nhật B rồi B lại cập nhật A.

### Chọn phương án theo nguồn tham số

| Nguồn ID/query | Phương pháp hợp lý | Vòng đời selector |
|---|---|---|
| ID cố định khi tạo view | `selectEquipmentById(id)` | Một lần cho view |
| ID đổi theo route Observable | `paramMap → switchMap(store.select(factory(id)))` | Một lần cho mỗi ID khác |
| ID là Signal | `selectSignal(selectEntities) + computed` | Selector cơ sở ổn định |
| Query cục bộ là Signal | `selectSignal(selectAll) + computed(derivePage)` | Selector cơ sở ổn định |
| Query là URL | `queryParamMap → distinctUntilChanged → switchMap` | Một instance theo query chuẩn hóa |
| Query đã ở NgRx Store | `createSelector(selectAll, selectQuery, projector)` | Một instance ổn định |
| Query do server xử lý | Action/Effect tạo HTTP, selector đọc cache kết quả theo key | Phụ thuộc cache/status và query key |

Không có yêu cầu phải dùng **mọi cách** trong cùng feature. Hãy chọn đường đơn giản nhất vẫn đáp ứng đúng nguồn sự thật, vòng đời và khả năng kiểm thử.

## 16. Memoization thật sự lưu điều gì?

`createSelector` mặc định ghi nhớ **lần gọi và kết quả gần đây theo các input của projector**. Khi cùng một instance selector nhận cùng các giá trị input theo equality mặc định (thường là reference với object/array), nó có thể trả kết quả đã lưu mà không chạy lại projector.

Ví dụ:

```ts
const selectHcmPage = selectEquipmentPage({
  ...DEFAULT_EQUIPMENT_QUERY,
  cityId: 'HCM',
  onlyAvailable: true,
  sortBy: 'price-asc',
});

// NgRx có thể dùng lại projector result nếu selectAllEquipment
// vẫn trả cùng tham chiếu array qua hai lần đánh giá.
```

Những điều cần phân biệt:

1. **Memoization thuộc một instance selector.** Gọi lại `selectEquipmentPage(sameQuery)` tạo instance mới, không tự lấy cache của instance cũ.
2. **Query được chụp trong closure là cố định.** Muốn query đổi, phải dùng selector mới hoặc đưa query thành input selector reactive (mục 15).
3. **Object/array equality theo tham chiếu.** Hai object query có các field bằng nhau nhưng khác reference không mặc nhiên là một giá trị trong cache theo equality mặc định. Comparator trong `distinctUntilChanged` ở mục 14 xử lý trường hợp đó.
4. **Adapter selectors cũng có cache.** Một action chỉ đổi `status` mà giữ `ids/entities` nguyên reference thường không buộc `selectAllEquipment` tạo array mới; điều này phụ thuộc state updates bất biến đúng.
5. **Memoization không phải cache HTTP và không làm dữ liệu tự tươi mới.** Selector chỉ nhớ giá trị dẫn xuất từ state đã có. Nếu muốn fetch, invalidate hoặc retry, đó là việc của action/effect/data layer.
6. **Không hứa “không bao giờ tính lại”.** Projector có thể chạy lại khi đầu vào đổi hoặc khi instance/cache bị thay thế. Cần đo thực tế trước khi tối ưu sâu.

### Trường hợp mất cache do tạo input mới

```ts
// Chống mẫu: selector đầu vào luôn dựng mảng mới không cần thiết.
const selectClonedList = (state: { equipment: EquipmentState }) =>
  [...state.equipment.ids];
```

Nếu input selector tạo array mới mỗi lần đánh giá, selector phía sau có thể thấy reference khác và tính lại projector dù nội dung ID không đổi. Một input selector tốt thường trả trực tiếp state slice hoặc dùng `createSelector` để cache bản dẫn xuất, không tạo object/array mới vô ích.

### Có nên cache mọi selector theo tham số trong một Map?

Một Map toàn cục theo `id` hoặc JSON query có thể tăng hit rate khi nhiều component dùng chung tham số. Nhưng nếu ID/query thay đổi vô hạn, Map có thể **giữ rất nhiều instance selector và kết quả** không còn dùng. Trước khi thêm cache thủ công, hỏi:

- Số lượng ID/query tối đa có nhỏ và được giới hạn không?
- Khi user/tenant/phiên đổi, cache có phải được làm sạch không?
- Có cần TTL/LRU hay scope theo route để ngăn tăng bộ nhớ?
- Kết quả có đáng để cache vượt qua vòng đời component không?

**Mặc định an toàn để học:** tạo factory ở vòng đời nơi cần dùng, không tạo trong getter, và chưa dùng một global Map không giới hạn. Với số lượng lớn và profiling cho thấy thực sự tốn kém, mới thiết kế cache có chính sách hủy rõ ràng.

## 17. Selector theo query không thay thế server-side search

Một sai lầm nghiêm trọng: backend đã phân trang nhưng Store chỉ giữ **20 item của trang server 1**, rồi gọi `deriveEquipmentPage` trên 20 item đó và hiển thị `totalMatches = 20`. Kết quả chỉ mô tả tập **đang có trong bộ nhớ**, không phải tất cả thiết bị khớp trên server.

| Trường hợp | Ai lọc/sắp xếp/phân trang? | Tổng số lấy từ đâu? |
|---|---|---|
| Store chứa toàn bộ dataset nhỏ/vừa | Projector thuần tại client | `filtered.length` trước `slice` |
| Server trả từng trang theo query | Backend | `totalCount` từ response của chính query |
| Store chứa cache nhiều query server | Backend tạo kết quả, selector chọn cache entry | `totalCount` đã lưu trong entry theo query key |
| Live stream cập nhật entities | Reducer cập nhật normalized state, projector dẫn xuất theo chính sách | Phụ thuộc Store có đủ dữ liệu hay server là nguồn tổng số |

### Mô hình thay thế khi server trả một trang

```ts
// Biến thể riêng, không phải EquipmentState ở mục 4.
interface ServerQueryPage {
  readonly ids: readonly string[];
  readonly totalCount: number;
  readonly page: number;
  readonly pageSize: number;
  readonly scopeEpoch: number;
}

interface ServerEquipmentCache {
  readonly entities: Readonly<Record<string, Equipment>>;
  readonly pagesByKey: Readonly<Record<string, ServerQueryPage>>;
}

export function equipmentQueryKey(
  scopeEpoch: number,
  raw: EquipmentQuery,
): string {
  const query = normalizeEquipmentQuery(raw);
  return JSON.stringify([
    scopeEpoch, query.text, query.cityId, query.onlyAvailable,
    query.sortBy, query.page, query.pageSize,
  ]);
}
```

Key cần chứa các yếu tố ảnh hưởng kết quả và **scope phù hợp**. `scopeEpoch` chỉ là version client, không phải phương tiện phân quyền; server vẫn phải xác minh user/tenant. Nếu cache dùng chung giữa nhiều tài khoản, khóa/partition và invalidation phải xét danh tính/tenant tin cậy, không chỉ số đếm local.

Selector có thể **đọc cache entry đã lưu**:

```ts
// selectServerEquipmentCache là selector cơ sở của
// một feature cache riêng theo hợp đồng ServerEquipmentCache.
export function selectCachedServerPage(
  scopeEpoch: number,
  query: EquipmentQuery,
) {
  const key = equipmentQueryKey(scopeEpoch, query);

  return createSelector(
    selectServerEquipmentCache,
    (cache): {
      items: readonly Equipment[];
      totalCount: number;
      page: number;
    } | null => {
      const result = cache.pagesByKey[key];
      if (!result || result.scopeEpoch !== scopeEpoch) return null;

      const items = result.ids
        .map(id => cache.entities[id])
        .filter((item): item is Equipment => item !== undefined);

      return {
        items,
        totalCount: result.totalCount,
        page: result.page,
      };
    },
  );
}
```

`selectServerEquipmentCache` ở snippet là input selector **của biến thể cache server**, được cung cấp bởi feature tương ứng; không trộn nó vào `EquipmentState` của ví dụ client đầy đủ. Các ID của trang và tổng số do server trả được gắn với **query key**. Nếu một ID thiếu trong dictionary, selector hiện trả ít item hơn số IDs của entry; production nên có chính sách cache consistency (ví dụ invalidate entry hoặc tải lại) thay vì im lặng xem đó là dữ liệu hoàn chỉnh.

**Selector này không phát HTTP.** Khi `pagesByKey[key]` chưa có entry hoặc stale, component/effect cần một action như `[Equipment Query Page] Results Requested`; Effect gọi API và reducer lưu entry theo key. Khi query thay đổi nhanh, `switchMap` trong Effect thích hợp nếu chỉ muốn kết quả mới nhất, nhưng guard theo request ID/scope vẫn cần thiết cho những callback ngoài luồng có thể trả muộn.

## 18. Bản ghi thay đổi, xóa hoặc bị thay quyền: selector sẽ phản ứng thế nào?

Với normalized Store, khi reducer `upsertOne` thiết bị `E-03` hoặc `removeOne('E-03')`, input dictionary của selector sẽ thay đổi bất biến:

```ts
const afterUpdate = equipmentAdapter.upsertOne(
  {
    id: 'E-03',
    title: 'Ống kính mới',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 95000,
  },
  previousEquipmentState,
);

const afterDelete = equipmentAdapter.removeOne(
  'E-03',
  afterUpdate,
);
```

`previousEquipmentState` là EquipmentState hiện hành trong ví dụ reducer/test. `selectEquipmentById('E-03')` có thể trả object mới sau update và `null` sau delete. Selector query có thể cho E-03 xuất hiện trong kết quả “chỉ còn sẵn sàng” sau update. Không cần action `SET_FILTERED_ITEMS` để tự đồng bộ danh sách đã lọc với dictionary.

**Tuy nhiên**, khi đổi user hoặc tenant, backend có thể trả **một dataset mới có cùng ID**. Nếu state cũ còn được render trong lúc tải scope mới, selector theo ID có thể hiện dữ liệu sai quyền. Cần reset/invalidate Store theo scope và selector/view phải chỉ công bố dữ liệu khớp epoch hiện hành.

Ví dụ VM có guard:

```ts
// selectActiveScopeEpoch là selector từ auth/session state,
// phát epoch đã được xác minh. Không tự suy quyền từ ID.
export const selectSafeEquipmentListVm = createSelector(
  selectEquipmentFeature,
  selectActiveScopeEpoch,
  selectAllEquipment,
  (feature, activeEpoch, items): EquipmentListVm => {
    if (feature.scopeEpoch !== activeEpoch) {
      return { kind: 'loading' };
    }
    if (feature.status === 'idle') return { kind: 'idle' };
    if (feature.status === 'loading') return { kind: 'loading' };
    if (feature.status === 'failure') {
      return {
        kind: 'failure',
        message: feature.errorMessage ?? 'Không thể tải thiết bị.',
      };
    }
    return {
      kind: 'success',
      ...deriveEquipmentPage(
        items,
        DEFAULT_EQUIPMENT_QUERY,
      ),
    };
  },
);
```

Đây là biến thể **danh sách mặc định** không có query động để nhấn mạnh guard scope; có thể kết hợp selector query hiện hành vào input nếu màn hình cần. Trong ứng dụng thực, **signed-out** cần một nhánh VM riêng hoặc route guard; không coi một epoch khớp là bằng chứng người dùng đang có phiên. Backend phải kiểm tra quyền trên từng request, kể cả khi frontend chỉ đọc Store.

## 19. Bộ dữ liệu cố định để kiểm thử selector

Selector thuần có thể được kiểm tra trực tiếp bằng một dataset nhỏ, trong đó các phép lọc và thứ tự sắp xếp có thể tính bằng tay:

```ts
// equipment.fixtures.ts — dùng riêng trong các ví dụ test
export const equipmentFixture: Equipment[] = [
  {
    id: 'E-01',
    title: 'Xe đạp địa hình',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 60000,
  },
  {
    id: 'E-02',
    title: 'Máy ảnh',
    cityId: 'HN',
    available: true,
    pricePerDayVnd: 120000,
  },
  {
    id: 'E-03',
    title: 'Ống kính',
    cityId: 'HCM',
    available: false,
    pricePerDayVnd: 90000,
  },
  {
    id: 'E-04',
    title: 'Bàn làm việc',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 50000,
  },
  {
    id: 'E-05',
    title: 'Máy khoan',
    cityId: 'HCM',
    available: true,
    pricePerDayVnd: 80000,
  },
];

export function featureWithEquipment(
  items: readonly Equipment[],
): EquipmentState {
  // Adapter nhận mảng đầu vào; sao chép để tương thích cả API mutable.
  return equipmentAdapter.setAll([...items], {
    ...initialEquipmentState,
    status: 'success',
    scopeEpoch: 7,
  });
}
```

Đây là fixture **độc lập** với mọi request HTTP. Không dùng một danh sách đang mutate trong nhiều test mà không tạo state mới, vì một test thay giá hoặc sort tại chỗ có thể làm test khác phụ thuộc thứ tự chạy. Các hàm derivation ở mục 9 không mutate fixture.

### Dữ kiện kỳ vọng trước khi chạy test

| Query | `totalMatches` | `pageCount` với pageSize 2 | `items` của trang 1 |
|---|---:|---:|---|
| Không lọc, giá tăng dần | 5 | 3 | `E-04, E-01` |
| HCM, không lọc availability, giá tăng | 4 | 2 | `E-04, E-01` |
| HCM, chỉ available, giá tăng | 3 | 2 | `E-04, E-01` |
| HCM, chỉ available, trang 2, giá tăng | 3 | 2 | Trang 2 là `E-05` |
| HCM, available, text `' máy '` | 1 | 1 | `E-05` |
| Thành phố `DN` | 0 | 0 | `[]`, `no-matches` |
| Dataset rỗng, không lọc | 0 | 0 | `[]`, `no-data` |

Với giá tăng dần, thứ tự của tất cả 5 thiết bị là `E-04 (50.000), E-01 (60.000), E-05 (80.000), E-03 (90.000), E-02 (120.000)`. Query HCM/available bỏ E-03 do hết hàng và E-02 do khác thành phố.

## 20. Unit test hàm thuần, factory theo ID và query

Test một phép biến đổi thuần **không cần TestBed**. Điều này giúp khoanh vùng lỗi: sai kết quả lọc thuộc thuật toán query, còn không nhận được dữ liệu từ Store thuộc wiring/action/reducer.

```ts
// equipment-query.spec.ts
describe('deriveEquipmentPage', () => {
  const hcmAvailable: EquipmentQuery = {
    ...DEFAULT_EQUIPMENT_QUERY,
    cityId: 'HCM',
    onlyAvailable: true,
    sortBy: 'price-asc',
    page: 1,
  };

  it('lọc, sort, đếm rồi mới cắt trang', () => {
    const vm = deriveEquipmentPage(equipmentFixture, hcmAvailable);

    expect(vm.totalMatches).toBe(3);
    expect(vm.pageCount).toBe(2);
    expect(vm.page).toBe(1);
    expect(vm.items.map(item => item.id)).toEqual(['E-04', 'E-01']);
    expect(vm.hasPrevious).toBeFalse();
    expect(vm.hasNext).toBeTrue();
    expect(vm.emptyReason).toBeNull();
  });

  it('trang 2 giữ đúng tổng kết quả, không lấy items.length', () => {
    const vm = deriveEquipmentPage(equipmentFixture, {
      ...hcmAvailable,
      page: 2,
    });

    expect(vm.items.map(item => item.id)).toEqual(['E-05']);
    expect(vm.totalMatches).toBe(3);
    expect(vm.pageCount).toBe(2);
    expect(vm.hasPrevious).toBeTrue();
    expect(vm.hasNext).toBeFalse();
  });

  it('chuẩn hóa text và đưa page vượt phạm vi về trang hợp lệ', () => {
    const vm = deriveEquipmentPage(equipmentFixture, {
      ...hcmAvailable,
      text: '  MÁY  ',
      page: 99,
    });

    expect(vm.query.text).toBe('máy');
    expect(vm.items.map(item => item.id)).toEqual(['E-05']);
    expect(vm.totalMatches).toBe(1);
    expect(vm.page).toBe(1);
    expect(vm.pageCount).toBe(1);
  });

  it('phân biệt API thành công rỗng và bộ lọc không khớp', () => {
    const noData = deriveEquipmentPage([], hcmAvailable);
    const noMatches = deriveEquipmentPage(equipmentFixture, {
      ...hcmAvailable,
      cityId: 'DN',
    });

    expect(noData.emptyReason).toBe('no-data');
    expect(noMatches.emptyReason).toBe('no-matches');
    expect(noMatches.items).toEqual([]);
  });

  it('không sắp xếp làm mutate mảng nguồn', () => {
    const originalOrder = equipmentFixture.map(item => item.id);
    deriveEquipmentPage(equipmentFixture, hcmAvailable);
    expect(equipmentFixture.map(item => item.id)).toEqual(originalOrder);
  });
});
```

Các test trên chứng minh **ngữ nghĩa của projector**. Trường hợp rỗng vẫn cần `LoadStatus` của Store để biết một HTTP đã hoàn thành; hàm thuần nhận `[]` không tự phân biệt “chưa tải”.

### Kiểm thử trực tiếp projector của `createSelector`

`MemoizedSelector` có `projector` để test phép tính dựa trên **input đã được chọn**, không dựng cả Root Store:

```ts
describe('selector factories', () => {
  it('tra đúng ID từ entities và trả null nếu không tồn tại', () => {
    const byId = selectEquipmentById('E-03');
    const entities = { 'E-03': equipmentFixture[2] };

    expect(byId.projector(entities)?.id).toBe('E-03');
    expect(selectEquipmentById('E-99').projector(entities))
      .toBeNull();
  });

  it('query projector dùng cùng kết quả với hàm thuần', () => {
    const query: EquipmentQuery = {
      ...DEFAULT_EQUIPMENT_QUERY,
      cityId: 'HCM',
      onlyAvailable: true,
      sortBy: 'price-asc',
    };
    const selector = selectEquipmentPage(query);
    const vm = selector.projector(equipmentFixture);

    expect(vm.totalMatches).toBe(3);
    expect(vm.items.map(item => item.id)).toEqual(['E-04', 'E-01']);
  });
});
```

`projector` bypass các input selector và memoization của Root Store; nó thích hợp để xác minh **logic tính toán**. Để xác minh selector chọn đúng feature key, composition và cập nhật sau reducer, cần test với Root State hoặc `MockStore` (mục 21).

## 21. Kiểm thử selector trên `MockStore` và cập nhật entity

Selector nên phản ánh update/remove từ normalized Store **mà không có action phụ “set selected item”**. Test integration ở tầng Store có thể dùng `provideMockStore` và `setState` để cung cấp snapshot giả:

```ts
// equipment.selectors.store.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  MockStore,
  provideMockStore,
} from '@ngrx/store/testing';

describe('Equipment selectors with MockStore', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideMockStore({
          initialState: {
            equipment: featureWithEquipment(equipmentFixture),
          },
        }),
      ],
    });
  });

  it('đọc đúng ID và cập nhật khi entity đổi/xóa', () => {
    const store = TestBed.inject(MockStore);
    const seen: (Equipment | null)[] = [];
    const subscription = store.select(
      selectEquipmentById('E-03')
    ).subscribe(item => seen.push(item));

    expect(seen[seen.length - 1]?.title).toBe('Ống kính');

    const updated: Equipment = {
      ...equipmentFixture[2],
      title: 'Ống kính mới',
      available: true,
    };

    const afterUpdate = equipmentAdapter.upsertOne(
      updated,
      featureWithEquipment(equipmentFixture),
    );
    store.setState({ equipment: afterUpdate });
    expect(seen[seen.length - 1]?.title).toBe('Ống kính mới');

    const afterDelete = equipmentAdapter.removeOne(
      'E-03',
      afterUpdate,
    );
    store.setState({ equipment: afterDelete });
    expect(seen[seen.length - 1]).toBeNull();

    subscription.unsubscribe();
  });

  it('query selector nhận dữ liệu Store đúng feature key', () => {
    const store = TestBed.inject(MockStore);
    const page = selectEquipmentPage({
      ...DEFAULT_EQUIPMENT_QUERY,
      cityId: 'HCM',
      onlyAvailable: true,
      sortBy: 'price-asc',
    });
    let actual: EquipmentPageVm | undefined;

    const subscription = store.select(page).subscribe(vm => {
      actual = vm;
    });

    expect(actual?.totalMatches).toBe(3);
    expect(actual?.items.map(item => item.id))
      .toEqual(['E-04', 'E-01']);
    subscription.unsubscribe();
  });
});
```

`MockStore.setState` cung cấp một Root State mới cho selector; nó không dispatch action hoặc gọi HTTP. Do đó test này kiểm tra **selector và state composition**, không kiểm tra reducer đã xử lý action đúng hay Effect đã tải thành công. Mỗi lớp nên có test riêng thay vì một test dài khó phân tích lỗi.

### Kiểm tra memoization trên cùng một instance

```ts
const feature = featureWithEquipment(equipmentFixture);
const root = { equipment: feature };
const selector = selectEquipmentPage({
  ...DEFAULT_EQUIPMENT_QUERY,
  cityId: 'HCM',
});

const first = selector(root);
const second = selector(root);
expect(second).toBe(first); // Cùng input, cùng selector instance.

const statusOnly = {
  equipment: { ...feature, status: 'loading' as LoadStatus },
};
const third = selector(statusOnly);

// Nếu các selector adapter vẫn trả cùng input array reference,
// projector query không cần chạy lại vì chỉ status thay đổi.
expect(third).toBe(first);
```

Test minh họa đặc tính của **cùng instance selector** trên state bất biến. Nó không nên được hiểu thành lời hứa rằng mọi projector luôn trả cùng reference trong bất kỳ cách cấu hình memoization nào. Với output mới khi input thật sự đổi, điều quan trọng là **không mất tính đúng**: nếu E-03 đổi availability và bộ lọc cần cập nhật, projector phải chạy lại.

## 22. Kiểm thử component khi ID của route thay đổi

Test mô phỏng người dùng điều hướng từ `/equipment/E-03` sang `/equipment/E-02` **trên cùng component instance**, để xác minh `paramMap → switchMap → store.select(factory(id))` chuyển ID đúng:

```ts
// equipment-detail.component.spec.ts
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRoute,
  convertToParamMap,
  ParamMap,
} from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { provideMockStore } from '@ngrx/store/testing';

describe('EquipmentDetailComponent', () => {
  it('cập nhật item khi route đổi ID mà không tạo component mới',
    async () => {
      const params = new BehaviorSubject<ParamMap>(
        convertToParamMap({ equipmentId: 'E-03' }),
      );

      await TestBed.configureTestingModule({
        imports: [EquipmentDetailComponent],
        providers: [
          provideMockStore({
            initialState: {
              equipment: featureWithEquipment(equipmentFixture),
            },
          }),
          {
            provide: ActivatedRoute,
            useValue: { paramMap: params.asObservable() },
          },
        ],
      }).compileComponents();

      const fixture = TestBed.createComponent(EquipmentDetailComponent);
      fixture.detectChanges();

      const content = () =>
        (fixture.nativeElement as HTMLElement).textContent ?? '';
      expect(content()).toContain('Ống kính');

      params.next(convertToParamMap({ equipmentId: 'E-02' }));
      await fixture.whenStable();
      fixture.detectChanges();

      expect(content()).toContain('Máy ảnh');
      expect(content()).not.toContain('Ống kính');

      fixture.destroy();
      params.complete();
    }
  );
});
```

Test này không cần gọi HTTP vì dữ liệu đã nằm trong MockStore. Nó cũng không dựa vào việc router sẽ destroy rồi tạo lại component khi param đổi; một instance được giữ xuyên hai giá trị ID. Với dữ liệu thật được tải theo ID, bổ sung test riêng cho action/Effect HTTP và loading/error tương ứng.

### Khi cần kiểm tra cancellation của một luồng ID

`switchMap` chuyển nguồn theo ID có thể kiểm thử độc lập với Angular bằng marble:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
  const ids = hot('a---b------|', { a: 'E-03', b: 'E-02' });
  const old$ = cold('-----x|', { x: 'Ống kính' });
  const next$ = cold('--y|', { y: 'Máy ảnh' });

  const result$ = ids.pipe(
    switchMap(id => id === 'E-03' ? old$ : next$),
  );

  expectObservable(result$).toBe('------y----|', { y: 'Máy ảnh' });
  expectSubscriptions(old$.subscriptions).toBe('^---!');
  expectSubscriptions(next$.subscriptions).toBe('----^--!');
});
```

`old$` không kịp phát sau khi ID chuyển từ E-03 sang E-02; `switchMap` unsubscribe nguồn cũ. Đây là **kiểm thử quy tắc RxJS**, không khẳng định một HTTP server đã rollback hay một API cụ thể đã được gọi. Trong code route thực tế, `store.select` có thể phát giá trị hiện tại ngay khi subscribe, khác cold observable đang chậm trong marble, nhưng nguyên tắc chuyển subscription vẫn đúng.

## 23. Những lỗi thiết kế selector thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| Chuyển route E-03 → E-02 nhưng vẫn thấy E-03 | Selector theo ID được tạo một lần từ `route.snapshot` | Lắng nghe `paramMap` hoặc dùng Signal ID reactive |
| Query có cùng nội dung nhưng cứ tạo lại VM và stream | Tạo selector factory trong getter/template | Tạo một lần theo snapshot hoặc dùng comparator cho query |
| Lọc theo tên sau paging và bỏ sót kết quả | Lọc trên trang đã `slice` | Lọc → sort → count → phân trang (với dataset client đầy đủ) |
| Store chỉ chứa 20 item nhưng UI báo tổng 20 | Nhầm dữ liệu một trang server với toàn hệ thống | Lấy `totalCount` của server theo query key |
| Item detail trả `null` bị thông báo “404” ngay | Nhầm thiếu trong Store với backend không tồn tại | Kết hợp status/loadedIds và chính sách tải theo ID |
| `selectAllEquipment` bị mutate do sort | Projector gọi `items.sort(...)` | Tạo bản sao `[...items].sort(...)` |
| Selector có `subscribe()/dispatch()` | Trộn truy vấn state với side effect | Selector thuần; dùng Effect/handler cho HTTP |
| Selector đọc `Date.now()` hay ngẫu nhiên | Projector không còn là hàm xác định từ input | Đưa thời gian/seed thành input state hoặc command |
| Tạo `store.selectSignal(...)` trong `computed` | Tạo dynamic selection trong phép dẫn xuất | Giữ một base selector ổn định, tra ID bằng computed |
| `query` trong closure thay đổi nhưng VM không đổi | Mutate object sau khi tạo factory | Chụp immutable query, tạo selector mới khi query thực sự đổi |
| Recompute quá nhiều dù Store không đổi | Input selector luôn tạo mảng/object mới | Memoize input, chỉ tạo tham chiếu mới khi dữ liệu đổi |
| Selector lưu cache vô hạn theo mỗi ID/query | Global Map không có giới hạn | Giới hạn theo scope, TTL/LRU hoặc vòng đời component |
| Query text có khoảng trắng/hoa thường sinh kết quả/cached key khác | Không chuẩn hóa điều kiện đầu vào | `normalizeEquipmentQuery` và comparator |
| Query từ URL luôn báo trang 1 khi `page=0` | Parse số trang không có validation | Clamp và xử lý invalid/NaN |
| User B thấy item cùng ID của user A | Cache/Store không xóa khi đổi scope | Invalidate theo user/tenant/epoch, guard trước render |
| Tự xem selector là kiểm soát quyền | Dữ liệu lọc ở frontend nhưng backend trả quá nhiều | Backend bắt buộc kiểm tra quyền và trả dữ liệu đúng scope |
| Hai màn hình dùng hai thuật toán filter gần giống | Chép logic vào hai component | Đưa projector thành hàm thuần chia sẻ |
| `selectEquipmentTotal` bị xem là tổng server | `selectTotal` chỉ đếm entities trong Store | Phân biệt `totalMatches` client và `totalCount` server |
| `form.value` thiếu bộ lọc disabled làm selector ra kết quả sai | Aggregate Reactive Forms bỏ disabled control | Chuẩn hóa từ nguồn có hợp đồng (`getRawValue` khi cần), rồi tạo query |
| Update entity nhưng VM vẫn cũ | Reducer mutate dictionary tại chỗ, reference không đổi | Dùng update bất biến/entity adapter |

### Checklist trước khi dùng một selector theo tham số

Đọc chậm những câu sau khi review:

1. **ID hoặc query đến từ đâu?** URL, Signals local, Store hay một input cố định?
2. **Nó có thể đổi trong cùng component instance không?** Nếu có, đâu là pipeline chuyển tham số?
3. **Dữ liệu nguồn có đầy đủ không?** Nếu chỉ là trang server, selector có quyền suy tổng kết quả không?
4. **Kết quả khi item không tồn tại trong Store nghĩa là gì?** Đã tải/404/chưa tải/không có quyền?
5. **Projector có thuần không?** Có `sort` làm biến đổi array, gọi API, đọc clock, log sensitive data hay mutate object?
6. **Memoization có cache theo instance phù hợp không?** Có vô tình tạo selector mới trong render?
7. **Query có được chuẩn hóa không?** Text, city, sort, page, pageSize và định danh scope có nhất quán?
8. **Ai sở hữu vòng đời?** `AsyncPipe`, `toSignal`, `MockStore` hoặc một service có subscription cần cleanup?
9. **Có kiểm thử phép dẫn xuất và wiring không?** Unit test projector, Root Store/MockStore, route/DOM và scope.

Một selector tốt thường **ngắn hơn** toàn bộ bộ code bảo vệ bên ngoài nó. Điều đó là lợi thế: khi ranh giới API, ngữ cảnh, request và query đã được mô hình hóa đúng, selector chỉ cần ánh xạ state có sẵn thành dữ liệu hiển thị.

## 24. Bài tập thực hành: thiết kế selector cho danh sách và chi tiết thiết bị

Một ứng dụng Angular sử dụng NgRx Entity Store cho những thiết bị sau, đã được tải thành công và thuộc scope người dùng hiện hành:

| ID | Tên | Thành phố | Sẵn sàng | Giá (VND/ngày) |
|---|---|---|---|---:|
| `E-01` | Xe đạp địa hình | `HCM` | Có | 60.000 |
| `E-02` | Máy ảnh | `HN` | Có | 120.000 |
| `E-03` | Ống kính | `HCM` | Không | 90.000 |
| `E-04` | Bàn làm việc | `HCM` | Có | 50.000 |
| `E-05` | Máy khoan | `HCM` | Có | 80.000 |

State có `entities`, `ids`, `status`, `errorMessage`, `scopeEpoch`. Query có `text`, `cityId`, `onlyAvailable`, `sortBy`, `page`, `pageSize = 2`. Nhân vật người dùng và quyền truy cập đã được backend xử lý; dữ liệu trên **được giả định là tập client đầy đủ** cho phần A–B.

### Phần A — Selector theo định danh

1. Tạo `Equipment`, `EquipmentState`, `createEntityAdapter` và `selectEquipmentEntities`.
2. Viết `selectEquipmentById('E-03')`. Kết quả phải là bản ghi nào? Vì sao việc E-03 không sẵn sàng **không** tự làm selector trả `null`?
3. Viết `selectEquipmentById('E-99')`. Nó trả gì nếu Store chưa có ID? Vì sao kết quả ấy chưa đủ để kết luận backend trả 404?
4. Route đổi liên tục `E-03 → E-02` nhưng Angular tái sử dụng component. Viết pipeline `route.paramMap → distinctUntilChanged → switchMap(store.select(...))`.
5. Viết phương án Signals dùng `store.selectSignal(selectEquipmentEntities)`, `toSignal(route.paramMap)` và `computed`. Vì sao không tạo `store.selectSignal` mới bên trong computed?

### Phần B — Selector theo query

6. Viết `EquipmentQuery` và `normalizeEquipmentQuery`. Xử lý `'  MÁY  '` như thế nào? Xử lý `page = 0` hoặc `page = 99` thế nào?
7. Viết hàm thuần `deriveEquipmentPage(items, query)`. Với `cityId = HCM`, `onlyAvailable = true`, `sortBy = price-asc`, tính danh sách đầy đủ sau lọc/sort.
8. Với `pageSize = 2`, tính `totalMatches`, `pageCount`, các ID trang 1 và trang 2.
9. Thêm `text = ' máy '` nhưng giữ HCM + available. Có bao nhiêu item khớp? Vì sao `E-02` không được tính?
10. Viết selector factory `selectEquipmentPage(query)` và `selectEquipmentListVm(query)` có trạng thái `idle/loading/failure/success`.
11. Query lấy từ URL. Viết comparator `sameEquipmentQuery` và dùng `distinctUntilChanged` để hạn chế tạo selector mới khi hai query chuẩn hóa tương đương.
12. Nếu query được đặt trong NgRx Store thay vì URL, viết một selector duy nhất dùng cả `selectAllEquipment` và `selectCurrentEquipmentQuery`. Giải thích yêu cầu cập nhật query bất biến.

### Phần C — Khi dữ liệu không còn đầy đủ hoặc ngữ cảnh thay đổi

13. Giả sử API chỉ trả 20 bản ghi của trang server 1 trên tổng 1.500 kết quả. Vì sao không được hiển thị `selectEquipmentTotal = 20` làm tổng 1.500? Thêm `totalCount` vào hợp đồng response ở đâu?
14. Thiết kế `queryKey` chứa cả `sortBy/page/pageSize` và scope. Nếu backend trả kết quả của query A sau query B, cache/store phải chấp nhận/loại bỏ kết quả thế nào?
15. Khi user đổi tenant, Store vẫn giữ E-03 của tenant cũ trong lúc request mới đang tải. Nêu ba biện pháp phối hợp: reset/invalidate state, hủy request cũ và guard epoch ở VM.
16. Nếu E-03 được cập nhật từ `available = false` thành `true`, query HCM + available cần đổi tổng số thành bao nhiêu? Không tạo action `SET_FILTERED_ITEMS`.

### Phần D — Kiểm thử

17. Viết unit test projector `selectEquipmentById('E-03').projector(entities)`.
18. Viết test `deriveEquipmentPage` chứng minh **lọc → sort → count → phân trang**, không mutate array nguồn.
19. Viết test `MockStore`: từ E-03 đang tồn tại, gọi `upsertOne` làm đổi tên, sau đó `removeOne`; selector theo ID lần lượt trả object mới và `null`.
20. Viết test component khi route chuyển E-03 → E-02 trên cùng instance; xác minh DOM không tiếp tục hiển thị “Ống kính”.
21. Viết test selector factory **cùng instance và cùng input** trả cùng reference VM. Vì sao hai lần gọi hàm factory với cùng query không phải một cache chung?

### Tự đối chiếu kết quả

**Tra ID:** `E-03` trả “Ống kính”, dù không sẵn sàng. `E-99` trả `null` khi Store chưa có; để biết có phải không tồn tại thật hay chưa tải, cần trạng thái truy vấn/metadata phù hợp.

**Lọc HCM + available, giá tăng:** `E-04` (50.000), `E-01` (60.000), `E-05` (80.000). Vì pageSize 2, `totalMatches = 3`, `pageCount = 2`; trang 1 là `[E-04, E-01]`, trang 2 là `[E-05]`. Thêm từ khóa `' máy '` chỉ còn `E-05` vì E-02 thuộc HN. Với query thành phố không có item, đó là `no-matches` nếu dataset đã tải thành công, không phải `failure`.

**Sau update E-03 thành available:** query HCM + available có **4** mục (E-04, E-01, E-05, E-03) theo giá đang có; số trang tăng thành 2 với pageSize 2 nhưng trang 2 nay có 2 item. NgRx selector tự tính từ entities mới, không phải do một action ghi “danh sách đã lọc”.

**Truy vấn server:** nếu backend chỉ trả một trang, `totalCount` từ response server là cơ sở của phân trang toàn bộ; Store `selectTotal` chỉ đếm số entities đã cache. Kết quả theo query/phiên phải có key/tag đúng và không được hiển thị khi người dùng/tenant thay đổi.

## 25. Ghi nhớ

**Selector theo định danh** trả item từ normalized state bằng khóa ID, còn **selector theo tham số truy vấn** dẫn xuất kết quả từ các điều kiện đã xác định. Cả hai phải là phép tính **thuần**: không HTTP, không dispatch, không mutate state và không tự suy quyền truy cập. Khi cần dữ liệu chưa có, action và Effect phụ trách tải; selector chỉ đọc kết quả đã lưu.

Với NgRx, `createSelector` memoize **theo instance**. Hãy giữ selector factory ở vòng đời phù hợp, không tạo trong getter/template; khi ID/query đổi, dùng `switchMap` cho Observable từ route, hoặc dùng `selectSignal` của một nguồn Store ổn định kết hợp `computed` với tham số Signal. Nếu query được lưu trong Store, đưa nó thành **input selector** để một selector ổn định tính kết quả; nếu query lấy từ URL, chuẩn hóa và dùng comparator để tránh đổi instance không cần thiết.

Cuối cùng, luôn hỏi **Store có toàn bộ dữ liệu cần xét hay chỉ một trang server?** Lọc–sort–đếm–phân trang ở client chỉ đúng khi dataset đủ; với server paging phải dùng `totalCount` và query cache theo scope. Kiểm thử projector, Root Store/MockStore, route, memoization và reset phiên sẽ giúp selector trả **đúng bản ghi, đúng điều kiện, đúng thời điểm và đúng quyền hiển thị**.
