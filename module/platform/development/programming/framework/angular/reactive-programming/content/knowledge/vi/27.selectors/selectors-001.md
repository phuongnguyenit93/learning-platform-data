# Tạo selector thuần từ feature state

Một ứng dụng Angular có danh sách sản phẩm, ô tìm kiếm, bộ lọc tồn kho và panel chi tiết. Tất cả cùng đọc dữ liệu từ **NgRx Store**. Nếu mỗi component tự lấy toàn bộ `products` rồi lặp lại logic lọc/sắp xếp/chọn bản ghi, rất nhanh sẽ xuất hiện ba vấn đề: các màn hình tính toán khác nhau, khó kiểm thử phép dẫn xuất và mỗi lần Store cập nhật lại có thể tạo array/object mới ngoài ý muốn.

**Selector** giải quyết đúng ranh giới này: lấy dữ liệu từ state, **biến đổi bằng một hàm thuần**, và trả một kết quả có kiểu để các consumer sử dụng. Selector không gọi HTTP, không dispatch action, không ghi đè state. Với `createSelector`, NgRx còn **memoize kết quả projector** để tránh tính toán lại khi đầu vào liên quan chưa thay đổi.

Bài thuộc chương **Selector** trong module `ANGULAR_REACTIVE_PROGRAMMING`. Phạm vi module là tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề hôm nay tập trung vào **tạo selector thuần từ feature state**, hiểu đầu vào/projector, kết hợp selector và kiểm chứng bằng các unit test quyết định.

Sau bài học, bạn có thể:

- Xác định **feature state** và tạo selectors nền bằng `createFeature` hoặc `createFeatureSelector`.
- Dùng `createSelector` viết những projector thuần cho dữ liệu đơn, danh sách, filter, sort, trạng thái tải và view model.
- Giải thích **memoization**, tham chiếu và lý do reducer phải cập nhật bất biến.
- Viết selector theo ID bằng **selector factory**, tránh những lỗi với props cũ hoặc selector được tạo liên tục.
- Sử dụng `store.select(...)` hoặc `store.selectSignal(...)` trong Angular OnPush, không sao chép state thành nhiều nguồn dữ liệu writable.
- Kiểm thử projector, selector đầy đủ và tính ổn định tham chiếu; phát hiện mutation và logic sai trong các trường hợp rỗng/lỗi.

## 1. Selector là phép chiếu trạng thái, không phải nơi cập nhật trạng thái

Giả sử Store đang giữ:

```text
Root Store state
└── products
    ├── ids: ['P01', 'P02', 'P03']
    ├── entities: { P01: {...}, P02: {...}, P03: {...} }
    ├── query: 'ban'
    ├── onlyAvailable: true
    ├── sort: 'name'
    ├── selectedId: 'P02'
    └── load: { kind: 'ready' }
```

Component chỉ cần “danh sách đã lọc và sắp xếp”. Nó **không cần biết** cách duyệt `ids`, đọc `entities`, so khớp `query` và loại sản phẩm hết hàng.

```mermaid
flowchart TD
  S["NgRx Store: products feature state"] --> A["Input selectors"]
  A --> I["selectIds / selectEntities / selectQuery / selectOnlyAvailable"]
  I --> P["createSelector: projector thuần"]
  P --> V["selectVisibleProducts"]
  V --> C["Store.select / Store.selectSignal"]
  C --> UI["Angular OnPush template"]
  X["User interaction"] --> AC["dispatch Action"]
  AC --> RE["Reducer tạo state mới"]
  RE --> S
```

Đường **ghi**: `user event → action → reducer → state mới`.

Đường **đọc**: `state hiện tại → selector → Observable/Signal → template`.

Chúng có quan hệ với nhau nhưng không được đảo ngược. Một selector **không nên** thực hiện side effect như `store.dispatch(...)` hoặc `http.get(...)` để “cập nhật thứ đang thiếu”. Nếu cần tải dữ liệu, tổ chức trong Effect/service; selector chỉ chiếu **state hiện có**.

### 1.1. Ba nguyên tắc cốt lõi

1. **Thuần (*pure*):** cùng input values cho cùng output về mặt nội dung; không phụ thuộc clock, random, network hay biến mutable ngoài.
2. **Không mutation:** không `sort` trực tiếp một array có trong state, không sửa property của entity; chỉ tạo giá trị mới khi cần.
3. **Có thể kết hợp:** một selector có thể dùng kết quả các selector nhỏ để tạo giá trị lớn hơn mà không biết toàn bộ cấu trúc root state.

Đây cũng là lý do selector dễ unit test: bạn cấp input và assert output, không cần khởi động Router, HTTP backend hay component.

## 2. Từ bài toán UI đến mô hình feature state

Ta dùng feature **`products`** xuyên suốt. Yêu cầu:

- Backend trả dữ liệu sản phẩm gồm ID, tên, giá, số lượng tồn.
- Store giữ entity theo ID và thứ tự của danh sách.
- UI được tìm theo tên, lọc “còn hàng”, sắp xếp theo tên hoặc giá tăng.
- Một sản phẩm có thể được chọn để xem chi tiết.
- Trạng thái tải GET cần hiển thị riêng.
- Những phép tính cho template đều đi qua selectors.

### 2.1. TypeScript state có giới hạn trách nhiệm

```ts
// products.model.ts
export interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
}

export type ProductSort = 'name' | 'priceAsc';

export type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready' }
  | { kind: 'error'; message: string };

export interface ProductsState {
  ids: readonly string[];
  entities: Readonly<Record<string, Product>>;
  query: string;
  onlyAvailable: boolean;
  sort: ProductSort;
  selectedId: string | null;
  load: LoadState;
}

export const initialProductsState: ProductsState = {
  ids: [],
  entities: {},
  query: '',
  onlyAvailable: false,
  sort: 'name',
  selectedId: null,
  load: { kind: 'idle' }
};
```

Tại sao tách `ids` và `entities`?

- `entities['P02']` giúp truy cập một sản phẩm theo ID.
- `ids` lưu thứ tự có chủ đích của danh sách từ nguồn dữ liệu.
- Khi chọn một ID, ta không cần tìm tuyến tính trong array để lấy bản ghi.
- Hai dữ liệu phải **nhất quán**: `ids` không nên trỏ tới entity không tồn tại, trừ khi bạn cố ý có trạng thái dữ liệu chưa đầy đủ và selector xử lý nó.

`Readonly` giúp compiler báo một số mutation trực tiếp. Nó **không phải deep freeze runtime** và không đảm bảo đối tượng lồng trong `entities` hoàn toàn bất biến. Reducer vẫn phải dùng kỷ luật immutable updates.

### 2.2. State nguồn khác dữ liệu dẫn xuất

Những thứ nên là **state nguồn** ở ví dụ này: `ids`, `entities`, `query`, `onlyAvailable`, `sort`, `selectedId`, `load`.

Những thứ **không cần lưu thêm vào Store**: `visibleProducts`, `availableCount`, `selectedProduct`, `isLoading`. Chúng có thể được tính từ các state nguồn. Nếu lưu hai bản `products` và `visibleProducts` cùng writable, mỗi action mới tạo nghĩa vụ đồng bộ hai nơi — nguồn bug quen thuộc.

## 3. Actions và reducer tạo feature state bất biến

Selector đọc output của reducer; vì vậy cần thấy cả đường ghi để hiểu tại sao memoization hoạt động.

### 3.1. Actions diễn đạt sự kiện

```ts
// products.actions.ts
import { createAction, props } from '@ngrx/store';
import { Product, ProductSort } from './products.model';

export const productsLoadStarted = createAction(
  '[Products API] Load Started'
);

export const productsLoaded = createAction(
  '[Products API] Loaded',
  props<{ items: readonly Product[] }>()
);

export const productsLoadFailed = createAction(
  '[Products API] Load Failed',
  props<{ message: string }>()
);

export const queryChanged = createAction(
  '[Products Page] Query Changed',
  props<{ query: string }>()
);

export const availabilityToggled = createAction(
  '[Products Page] Availability Toggled'
);

export const sortChanged = createAction(
  '[Products Page] Sort Changed',
  props<{ sort: ProductSort }>()
);

export const productSelected = createAction(
  '[Products Page] Product Selected',
  props<{ id: string | null }>()
);
```

Khi cần thao tác bất đồng bộ, Effect có thể nhận `productsLoadStarted`, gọi HTTP rồi dispatch `productsLoaded/productsLoadFailed`. Selector **không** đảm nhận việc này.

### 3.2. Reducer chỉ tạo state mới

```ts
// products.reducer.ts
import { createFeature, createReducer, on } from '@ngrx/store';
import {
  availabilityToggled, productSelected,
  productsLoaded, productsLoadFailed,
  productsLoadStarted, queryChanged, sortChanged
} from './products.actions';
import {
  ProductsState, initialProductsState
} from './products.model';

const reducer = createReducer(
  initialProductsState,

  on(productsLoadStarted, state => ({
    ...state,
    load: { kind: 'loading' as const }
  })),

  on(productsLoaded, (state, { items }) => ({
    ...state,
    ids: items.map(item => item.id),
    entities: Object.fromEntries(
      items.map(item => [item.id, item])
    ),
    load: { kind: 'ready' as const }
  })),

  on(productsLoadFailed, (state, { message }) => ({
    ...state,
    load: { kind: 'error' as const, message }
  })),

  on(queryChanged, (state, { query }) => ({
    ...state,
    query
  })),

  on(availabilityToggled, state => ({
    ...state,
    onlyAvailable: !state.onlyAvailable
  })),

  on(sortChanged, (state, { sort }) => ({
    ...state,
    sort
  })),

  on(productSelected, (state, { id }) => ({
    ...state,
    selectedId: id
  }))
);

export const productsFeature = createFeature({
  name: 'products',
  reducer
});
```

**Điểm quan sát:**

- `queryChanged` tạo object state mới nhưng **giữ nguyên** tham chiếu `ids` và `entities`.
- `productSelected` đổi `selectedId`, không thay dữ liệu `entities`.
- `productsLoaded` tạo arrays/map mới từ kết quả GET. Nếu response được chia sẻ nơi khác có thể mutate, data boundary cần có chính sách copy/normalize phù hợp.
- `load` có thể đổi khi một request bắt đầu, nhưng `visibleProducts` không nhất thiết phải tính lại khi chỉ `load` thay đổi.
- Sử dụng `Object.fromEntries` cần môi trường TypeScript/JavaScript phù hợp; trong ứng dụng cũ có thể dùng vòng lặp tạo object mới.

### 3.3. Đăng ký feature bằng đúng key

```ts
// Ví dụ trong cấu hình standalone:
import { provideStore, provideState } from '@ngrx/store';
import { productsFeature } from './products.reducer';

const providers = [
  provideStore(),
  provideState(productsFeature)
];
```

Nếu ứng dụng đã cung cấp root Store, chỉ thêm `provideState(productsFeature)` vào đúng scope phù hợp; không tự tạo root Store thứ hai. Feature name `'products'` phải khớp cách đăng ký slice.

**Lưu ý lazy feature:** selector của feature chưa được đăng ký có thể không đọc được state như mong đợi. Consumer toàn ứng dụng không nên giả định feature `products` tồn tại ở root trước khi feature route được nạp; nếu cần shared summary luôn có, cân nhắc một owner root riêng.

## 4. `createFeature` sinh selector nền như thế nào?

`createFeature({ name, reducer })` tạo một feature object chứa tên, reducer và các **selectors cho feature state**. Với những property ở ví dụ:

```ts
import { productsFeature } from './products.reducer';

// Các selector được sinh theo tên property trong ProductsState:
productsFeature.selectProductsState;
productsFeature.selectIds;
productsFeature.selectEntities;
productsFeature.selectQuery;
productsFeature.selectOnlyAvailable;
productsFeature.selectSort;
productsFeature.selectSelectedId;
productsFeature.selectLoad;
```

`selectProductsState` là **feature selector**: lấy slice `root.products`. Các selector còn lại lấy property tương ứng, đã được gắn với feature key.

```text
root
 └── products (feature)
       |
       +--> selectProductsState
                |
                +--> selectIds
                +--> selectEntities
                +--> selectQuery
                +--> selectOnlyAvailable
                +--> selectSort
                +--> selectSelectedId
                +--> selectLoad
```

Một ưu điểm là không cần viết lại mọi hàm “`state => state.query`” và giảm nguy cơ selector dùng nhầm key khác `'products'`.

### 4.1. Cách thủ công với `createFeatureSelector`

Nếu codebase chưa dùng `createFeature` hoặc muốn viết rõ đường đi, bạn có thể tạo selector nền:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { ProductsState } from './products.model';

export const selectProductsStateManual =
  createFeatureSelector<ProductsState>('products');

export const selectQueryManual = createSelector(
  selectProductsStateManual,
  state => state.query
);

export const selectSelectedIdManual = createSelector(
  selectProductsStateManual,
  state => state.selectedId
);
```

**Hai cách là lựa chọn thay thế**, không cần tạo cả hai trong production chỉ để có hai tên khác nhau. Với `createFeature`, hãy tận dụng selectors sinh sẵn; với `createFeatureSelector`, kiểm feature key chính xác.

### 4.2. Selector có thể đơn giản đến mức nào?

`productsFeature.selectQuery` chỉ trả `string` đã nằm trong state. Đừng thêm một `createSelector(selectQuery, query => query)` nếu không có ý nghĩa. Selector mới nên biểu diễn một **phép dẫn xuất** hoặc một ranh giới dùng chung cần được đặt tên.

Ví dụ đáng tạo: `selectNormalizedQuery` — vì UI và API có thể cần query đã trim/lowercase theo policy cụ thể.

## 5. `createSelector`: input selectors và projector

Cú pháp khái quát:

```ts
const selectResult = createSelector(
  selectInputA,
  selectInputB,
  (a, b) => {
    // Projector: chỉ dùng input, trả output.
    return project(a, b);
  }
);
```

Có ba phần:

- **Input selectors**: chọn những giá trị liên quan từ state.
- **Projector**: hàm tổng hợp/biến đổi từ input values.
- **Memoization**: NgRx lưu kết quả tính theo những input của selector (chi tiết cache tùy implementation/version), tránh gọi lại projector không cần thiết.

### 5.1. Selector danh sách theo ID

```ts
// products.selectors.ts
import { createSelector } from '@ngrx/store';
import { productsFeature } from './products.reducer';
import { Product } from './products.model';

export const selectAllProducts = createSelector(
  productsFeature.selectIds,
  productsFeature.selectEntities,
  (ids, entities): readonly Product[] =>
    ids.flatMap(id => {
      const product = entities[id];
      return product === undefined ? [] : [product];
    })
);
```

`selectAllProducts` đọc **hai đầu vào** là `ids` và `entities`, rồi trả array theo thứ tự ID. Đoạn `flatMap` bỏ qua ID không tồn tại; trong một ứng dụng nghiêm ngặt, có thể xác định đây là invariant và kiểm data normalization thay vì âm thầm bỏ.

Điều **không** có trong selector này:

- Không HTTP.
- Không `dispatch`.
- Không `Date.now()`.
- Không mutate `ids` hay `entities`.
- Không biết Angular component đang sử dụng nó.

### 5.2. Selector sản phẩm đang được chọn

```ts
export const selectSelectedProduct = createSelector(
  productsFeature.selectEntities,
  productsFeature.selectSelectedId,
  (entities, selectedId): Product | null => {
    if (selectedId === null) return null;
    return entities[selectedId] ?? null;
  }
);
```

Quan trọng là **chọn input tối thiểu**. `selectSelectedProduct` không phụ thuộc `query`, `sort` hay `load`; nếu chỉ trạng thái tải đổi, projector không cần tính lại khi `entities` và `selectedId` giữ nguyên tham chiếu/giá trị.

### 5.3. Selector thống kê số sản phẩm còn hàng

```ts
export const selectAvailableCount = createSelector(
  selectAllProducts,
  products => products.filter(product => product.stock > 0).length
);
```

`selectAvailableCount` là selector **dẫn xuất từ selector khác**. Nó không phải là field `availableCount` trong Store, nên không có vấn đề quên cập nhật counter khi hàng đổi stock.

**Lưu ý:** đây là số sản phẩm còn hàng trong **danh sách được Store lưu**, không nhất thiết là tổng tồn kho toàn backend. Nếu một báo cáo cần thống kê toàn hệ thống, nên dùng dữ liệu/quy tắc backend phù hợp.

## 6. Kết hợp lọc, tìm kiếm và sắp xếp một cách thuần

UI yêu cầu “lọc sản phẩm còn hàng, tìm theo tên, sắp xếp theo tên hoặc giá tăng”.

### 6.1. Viết một selector có đầy đủ inputs

Đoạn sau **viết tiếp trong `products.selectors.ts` của phần 5**, nơi `createSelector`, `productsFeature` và `selectAllProducts` đã có sẵn; không import một symbol từ chính file đang định nghĩa nó.

```ts

export const selectVisibleProducts = createSelector(
  selectAllProducts,
  productsFeature.selectQuery,
  productsFeature.selectOnlyAvailable,
  productsFeature.selectSort,
  (products, query, onlyAvailable, sort) => {
    const normalizedQuery = query.trim().toLocaleLowerCase('vi-VN');

    const filtered = products.filter(product => {
      const matchesQuery =
        product.name.toLocaleLowerCase('vi-VN')
          .includes(normalizedQuery);
      const matchesAvailability =
        !onlyAvailable || product.stock > 0;

      return matchesQuery && matchesAvailability;
    });

    // Array filtered là bản mới; không sort array thuộc Store.
    return filtered.sort((a, b) => {
      if (sort === 'priceAsc') {
        return a.price - b.price ||
          a.name.localeCompare(b.name, 'vi-VN');
      }

      return a.name.localeCompare(b.name, 'vi-VN');
    });
  }
);
```

`Array.prototype.filter` luôn trả một array mới; vì vậy `filtered.sort` trong đoạn này **không mutate** `products`. Tuy nhiên, đổi thành `products.sort(...)` thì sai: `products` có thể là kết quả memoized của selector khác, được nhiều consumer chia sẻ.

Có thể viết cẩn thận hơn, đặc biệt khi filter có thể được tối ưu thành việc trả nguyên array cũ:

```ts
const sorted = [...filtered].sort(compareProducts);
```

Một bản sao trước `sort` giúp thể hiện invariant **không làm biến đổi input** ngay trong code review.

### 6.2. Projector có được tạo object/array mới không?

**Được.** Hàm thuần không có nghĩa “không được cấp phát bộ nhớ”. Việc tạo array dẫn xuất là bình thường; vấn đề là **tạo lại không cần thiết** khi state liên quan không đổi hoặc mutation input từ bên ngoài.

Với `createSelector`, nếu các input selectors trả cùng giá trị/tham chiếu, projector được memoize sẽ không nhất thiết chạy lại cho mỗi action không liên quan. Kết quả array trước đó được tái sử dụng theo cơ chế memoization của selector.

### 6.3. Ghi rõ chính sách locale và sort

`toLocaleLowerCase('vi-VN')` và `localeCompare(..., 'vi-VN')` là phép biến đổi thuần theo chính sách locale được cố định ở selector. Không nên lấy `navigator.language`/`Intl.DateTimeFormat` theo môi trường ngay trong projector nếu muốn test hoàn toàn quyết định giữa máy người dùng khác nhau.

Nếu locale phải đổi theo ngôn ngữ ứng dụng, hãy truyền **locale như input selector có giá trị trong state** hoặc chọn adapter/model boundary tương ứng. Locale là dependency dữ liệu, không nên là biến global ẩn.

## 7. Tạo view model từ các selectors nhỏ

Một component thường cần nhiều thông tin cùng lúc: danh sách đang hiển thị, trạng thái tải, số lượng, bản ghi đang chọn.

```ts
// products.selectors.ts
export const selectProductsViewModel = createSelector(
  selectVisibleProducts,
  productsFeature.selectLoad,
  selectSelectedProduct,
  (visibleProducts, load, selectedProduct) => ({
    visibleProducts,
    load,
    visibleCount: visibleProducts.length,
    selectedProduct,
    canShowEmptyMessage:
      load.kind === 'ready' && visibleProducts.length === 0
  })
);
```

**Lợi ích:**

1. Component không phải viết lại logic `load.kind === 'ready' && visibleProducts.length === 0`.
2. `visibleCount` luôn khớp danh sách thực sự hiển thị.
3. `selectedProduct` và `visibleProducts` dùng chung nguồn entities.
4. Mỗi selector trung gian có thể được test độc lập.
5. Component có thể subscribe **một view model** thay vì tự phối hợp nhiều nguồn.

### 7.1. Khi nào không nên tạo một ViewModel khổng lồ?

Nếu màn hình chỉ cần `isLoading`, chọn `productsFeature.selectLoad` hoặc một selector `selectIsLoading` riêng thường rõ hơn. View model gồm 20 field có thể bị tạo lại chỉ vì một field thay đổi, làm mọi consumer đọc toàn object nhận một reference mới.

**Thiết kế selector theo nhu cầu tiêu thụ.** Tách những nhóm UI độc lập khi có lợi về readability và performance; không tạo quá nhiều tầng tên cho phép tính tầm thường.

### 7.2. Phân biệt selected entity với visible list

Một sản phẩm có thể được chọn nhưng không nằm trong `visibleProducts` do người dùng đổi bộ lọc. Selector `selectSelectedProduct` dựa trên `entities + selectedId`, **không** dựa vào danh sách sau filter.

Nếu UX muốn tự xóa selection khi item không còn hiển thị, đó là **quy tắc hành vi** cần một action/reducer hoặc policy rõ; không nên để một selector dispatch action âm thầm khi phát hiện item bị ẩn.

## 8. “Thuần” nghĩa là gì trong thực tế?

Projector thuần phải trả cùng kết quả khi inputs giống nhau, không sửa bất kỳ object input nào và không gây tác dụng phụ quan sát được bên ngoài.

### 8.1. Những cách viết sai

```ts
// SAI: mutation mảng được truyền vào từ Store/selector khác.
const selectBadSorted = createSelector(
  selectAllProducts,
  products => products.sort((a, b) => a.price - b.price)
);

// SAI: phụ thuộc thời gian thực mà không khai báo input.
const selectBadIsFresh = createSelector(
  productsFeature.selectLoad,
  load => load.kind === 'ready' && Date.now() < expiration
);

// SAI: dispatch trong projector.
const selectBadProduct = createSelector(
  productsFeature.selectSelectedId,
  id => {
    store.dispatch(productSelected({ id })); // Side effect!
    return id;
  }
);

// SAI: HTTP/subscription trong selector.
const selectBadFetch = createSelector(
  productsFeature.selectSelectedId,
  id => http.get('/api/products/' + id).subscribe()
);
```

Với ví dụ `Date.now()`, ngay cả khi cache của selector được bỏ qua, output vẫn thay đổi theo thời gian trong khi state không đổi — vi phạm contract **dẫn xuất chỉ từ input**. Cách đúng: khi deadline cần thay đổi, **đưa thời gian hiện tại hoặc trạng thái hết hạn vào state có event cập nhật rõ**, hoặc để data/query layer kiểm freshness rồi dispatch kết quả.

### 8.2. Selector không phải validator sửa dữ liệu

Khi API trả một entity thiếu `price`, selector không nên cố “chữa” bằng cách mutate:

```ts
// SAI:
if (product.price == null) product.price = 0;
```

Việc validate/normalize dữ liệu nằm ở boundary HTTP/reducer/model adapter. Selector có thể biểu diễn fallback **trên output** có chủ đích, nhưng không được sửa nguồn input hay che lỗi hợp đồng backend ngoài ý muốn.

### 8.3. Tránh biến mutable đóng ngoài projector

```ts
let displayCurrency = 'VND';

const selectBadPriceLabel = createSelector(
  selectSelectedProduct,
  product => product
    ? formatPrice(product.price, displayCurrency)
    : ''
);
```

Nếu `displayCurrency` đổi mà state không đổi, memoized selector không nhất thiết tính lại. Đưa currency vào input selector:

```ts
const selectCurrency = (state: AppState) => state.settings.currency;

const selectPriceLabel = createSelector(
  selectSelectedProduct,
  selectCurrency,
  (product, currency) =>
    product ? formatPrice(product.price, currency) : ''
);
```

Ví dụ giả định `AppState` chứa `settings.currency` và `formatPrice` là hàm thuần. Nếu locale/currency lấy từ hệ thống i18n khác Store, hãy thiết kế cầu nối có notification rõ thay vì biến global ẩn.

## 9. Memoization không phải “cache dữ liệu server”

`createSelector` memoize **kết quả biến đổi** dựa trên input selectors; nó **không**:

- Tải dữ liệu từ backend.
- Giữ HTTP cache theo ID với TTL.
- Refetch khi user quay lại tab.
- Tự invalidate sau mutation server.
- Bảo đảm kết quả luôn mới hơn backend.
- Là lịch sử mọi lần gọi trong suốt phiên.

```text
Action cập nhật load state
     |
Root Store state object mới
     |
selectIds     → vẫn cùng array
selectEntities→ vẫn cùng object
     |
selectAllProducts
     |
Projector chưa cần chạy lại
     |
Trả lại array kết quả đã ghi nhớ
```

Mọi selector có cấu hình cache/memoization phụ thuộc implementation NgRx và cấu trúc sử dụng. Trong các trường hợp cơ bản, hiểu mô hình: **nếu đầu vào không đổi, projector có thể dùng lại kết quả đã tính**. Không giả định một memoized selector lưu mãi mọi tổ hợp tham số khác nhau hay có thể dùng làm hệ thống cache nghiệp vụ.

### 9.1. Input thay đổi nhưng kết quả giống nhau về nội dung

Giả sử reducer nhận `queryChanged({query:'ban'})` dù state.query đã là `'ban'`. Reducer ví dụ vẫn tạo root feature object mới. Vì input `selectQuery` trả **cùng string**, selector dẫn xuất có thể không cần tính lại.

Ngược lại, nếu reducer tạo một `entities` object mới có cùng nội dung, projector nhận **tham chiếu mới** có thể chạy lại. Đây là trade-off giữa cập nhật bất biến đúng lúc và tạo object không cần thiết.

### 9.2. Tối ưu reducer bằng phép kiểm đơn giản

```ts
on(queryChanged, (state, { query }) =>
  state.query === query
    ? state
    : { ...state, query }
)
```

Mẫu này hữu ích khi có nhiều action lặp cùng giá trị, nhưng không phải reducer nào cũng cần nhánh tối ưu. Trước tiên bảo đảm tính đúng và profiling theo nhu cầu thực.

### 9.3. Memoization và tính thuần hỗ trợ lẫn nhau

Nếu projector có side effect như `console.log` dùng làm logic hoặc tăng counter nghiệp vụ, số lần gọi thay đổi theo cache => hành vi sai. Vì thế **memoization chỉ an toàn khi projector thuần**.

Nếu muốn quan sát recomputation trong test/dev, spy projector ở **phạm vi test** hoặc dùng công cụ profiling; đừng gắn telemetry/network side effect vào mọi selector production.

## 10. Cập nhật bất biến quyết định selector có nhận thay đổi không

Sai lầm đặc biệt khó tìm:

```ts
// SAI: sửa một entity đang nằm trong Store bằng tham chiếu cũ.
state.entities['P01'].price = 50;

// Hoặc:
const products = state.ids;
products.push('P04');
```

Nếu `entities` và `ids` giữ nguyên tham chiếu, memoized selectors **có thể tiếp tục trả kết quả cũ** dù dữ liệu bên trong đã bị mutate. NgRx runtime checks trong môi trường phát triển có thể phát hiện một số mutation, nhưng không nên dựa hoàn toàn vào công cụ để đảm bảo immutability.

### 10.1. Reducer cập nhật đúng một entity

```ts
import { createAction, props, on } from '@ngrx/store';

export const productPriceChanged = createAction(
  '[Products API] Price Changed',
  props<{ id: string; price: number }>()
);

// Thêm trong createReducer(...)
on(productPriceChanged, (state, { id, price }) => {
  const product = state.entities[id];
  if (!product || product.price === price) return state;

  return {
    ...state,
    entities: {
      ...state.entities,
      [id]: {
        ...product,
        price
      }
    }
  };
});
```

Khi đó:

- Root feature state có tham chiếu mới.
- `entities` có tham chiếu mới.
- `entities[id]` có object mới.
- Các entity khác vẫn có tham chiếu cũ.
- Selectors phụ thuộc entities có thể tính lại; `selectSelectedProduct` trả object mới nếu đang chọn ID đó.

**Chú ý kiến trúc:** nếu dataset lớn và thường thay đúng một bản ghi, normalize entities/adapter và selectors theo ID có thể hạn chế tính toán cho view không liên quan, nhưng chỉ khi selector được thiết kế tránh nhận toàn bộ object mới không cần thiết.

### 10.2. Không phá bất biến ở component

```ts
// Không sửa object lấy từ selector:
const item = store.selectSignal(selectSelectedProduct)();
if (item) {
  item.price = 50; // SAI: đang mutate object trong Store!
}
```

Muốn sửa giá, dispatch một action:

```ts
store.dispatch(productPriceChanged({
  id: 'P01',
  price: 50
}));
```

Selector là **read model**. Component không có quyền ghi trực tiếp vào object nhận từ Store chỉ vì TypeScript cho phép.

## 11. Selector theo tham số: dùng factory theo ID

Rất nhiều màn hình cần **một sản phẩm theo ID của route**, không phải selection duy nhất do Store ghi.

### 11.1. Viết selector factory

```ts
import { createSelector } from '@ngrx/store';
import { productsFeature } from './products.reducer';
import { Product } from './products.model';

export const selectProductById = (id: string) =>
  createSelector(
    productsFeature.selectEntities,
    (entities): Product | null => entities[id] ?? null
  );
```

Mỗi lần gọi `selectProductById('P01')` tạo **một selector riêng**, giữ ID trong closure. Nếu test P01 rồi P02, hai selector không chia nhau một cache tham số duy nhất theo cách gây nhầm kết quả.

### 11.2. Không tạo selector mới trong template hoặc callback chạy liên tục

```ts
// KHÔNG nên: mỗi lần change detection có thể tạo selector mới.
getSelectedById(id: string) {
  return this.store.selectSignal(selectProductById(id));
}
```

Nếu template liên tục gọi `getSelectedById(...)`, nó có thể cấp phát nhiều selector/Signal, tốn chi phí và gây khó hiểu về lifecycle. Hãy **tạo selector theo key thay đổi ở một pipeline có owner** hoặc dùng selector cố định từ selectedId trong Store.

### 11.3. Phối hợp ID route và `store.select` bằng RxJS

```ts
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { Store } from '@ngrx/store';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  distinctUntilChanged, map, of, switchMap
} from 'rxjs';
import { selectProductById } from './products.selectors';

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (product(); as item) {
      <h2>{{ item.name }}</h2>
      <p>{{ item.price }}</p>
    } @else {
      <p>Không có sản phẩm theo ID hiện hành.</p>
    }
  `
})
export class ProductDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly store = inject(Store);

  readonly product = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      switchMap(id =>
        id === null
          ? of(null)
          : this.store.select(selectProductById(id))
      )
    ),
    { initialValue: null }
  );
}
```

Với component dùng route ID, `paramMap` có thể đổi khi Angular Router **tái sử dụng cùng component** giữa `/products/P01` và `/products/P02`. `switchMap` dừng subscription cũ và chuyển sang selector cho ID mới. `toSignal` subscribe một lần theo owner component và tự dọn khi component bị destroy trong injection context phù hợp.

**Quan trọng:** ở đây `switchMap` chuyển **selector stream theo route ID**, không tự khởi động GET dữ liệu. Nếu sản phẩm chưa có trong Store, Effect/service tải dữ liệu riêng; selector chỉ đọc hiện tại. Khi ID đổi sang `null`, nhánh `of(null)` giúp dừng subscription cũ — đừng đặt `filter(id => !!id)` trước `switchMap` nếu cần xóa state cũ khi ID không hợp lệ.

### 11.4. Khác với selector props lịch sử

Một số tài liệu NgRx cũ dùng:

```ts
// API kiểu selector props cũ, không nên làm mẫu mới:
store.select(selectProductByIdLegacy, { id: 'P01' });
```

Cách viết với props có vấn đề về memoization/tái sử dụng theo tham số và đã không còn là lựa chọn khuyến nghị cho code mới. **Selector factory** hoặc việc đưa ID hiện hành vào state làm input selector thường rõ hơn. Kiểm chính xác API của phiên bản NgRx đang dùng nếu bảo trì code legacy.

### 11.5. Khi nào cache selector factory?

Nếu mỗi hàng của một bảng 5.000 item tự tạo factory selector mới trong mọi lần render, sẽ có chi phí bộ nhớ. Không tự giữ `Map<string, Selector>` vô hạn mà không có eviction, đặc biệt với ID đến từ người dùng/tenant.

Các lựa chọn:

- Dùng một `selectVisibleProducts` trả array chung cho bảng.
- Dùng factory selector tạo **một lần trên mỗi component** đang sở hữu ID.
- Dùng collection selectors từ `@ngrx/entity` nếu phù hợp.
- Chỉ thêm cache theo key có giới hạn khi profiling chứng minh cần, và reset đúng scope/tenant.

## 12. `createFeature` và `extraSelectors`

NgRx hỗ trợ đặt selectors bổ sung ngay trong object `createFeature` qua `extraSelectors`, tiện khi muốn export một API feature thống nhất.

### 12.1. Phương án đóng gói selectors bên cạnh reducer

```ts
import {
  createFeature, createReducer, createSelector
} from '@ngrx/store';

export const productsFeatureWithExtra = createFeature({
  name: 'products',
  reducer,
  extraSelectors: ({ selectEntities, selectSelectedId }) => ({
    selectSelectedProduct: createSelector(
      selectEntities,
      selectSelectedId,
      (entities, id) => id === null ? null : entities[id] ?? null
    ),
    selectHasSelection: createSelector(
      selectSelectedId,
      id => id !== null
    )
  })
});
```

Ví dụ này minh họa một **cách tổ chức thay thế** cho phần selector bên ngoài `productsFeature`. Trong ứng dụng thực tế **không đăng ký cả `productsFeature` lẫn `productsFeatureWithExtra` với cùng key**. Hãy chọn một định nghĩa feature rồi dùng nhất quán.

Lợi ích:

- Các selectors có type suy luận từ feature state.
- Nơi gọi có thể dùng `productsFeature.selectSelectedProduct`.
- Giảm lặp lại feature key trong selectors.

Nhược điểm:

- File feature có thể phình nếu chứa mọi phép lọc/VM phức tạp.
- Một số selectors liên feature hoặc có dependency UI sẽ dễ tổ chức hơn ở file selectors riêng.

**Không có quy tắc bắt buộc tất cả selectors phải nằm trong `extraSelectors`.** Chọn theo module ownership và khả năng đọc code của team.

## 13. NgRx Entity: selectors được adapter hỗ trợ

Khi state có nhiều entity chuẩn hóa, `@ngrx/entity` giúp tạo operations/selectors thông dụng. Đây là **một biến thể kiến trúc**, không phải bước bắt buộc để học `createSelector`.

### 13.1. Ví dụ dựa trên `EntityState`

```ts
import { createEntityAdapter, EntityState } from '@ngrx/entity';
import { createFeature, createReducer, createSelector } from '@ngrx/store';

interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
}

interface ProductEntityState extends EntityState<Product> {
  selectedId: string | null;
}

const adapter = createEntityAdapter<Product>({
  selectId: product => product.id
});

const initialState: ProductEntityState = adapter.getInitialState({
  selectedId: null
});

const feature = createFeature({
  name: 'productEntities',
  reducer: createReducer(initialState),
  extraSelectors: ({ selectProductEntitiesState, selectSelectedId }) => {
    const entitySelectors = adapter.getSelectors(
      selectProductEntitiesState
    );

    return {
      ...entitySelectors,
      selectSelectedProduct: createSelector(
        entitySelectors.selectEntities,
        selectSelectedId,
        (entities, id) => id === null ? null : entities[id] ?? null
      )
    };
  }
});
```

`adapter.getSelectors(featureSelector)` trả các selector tiện dụng như:

- `selectIds`: thứ tự IDs.
- `selectEntities`: dictionary entities.
- `selectAll`: array entity theo ids.
- `selectTotal`: số entity.

Việc dùng `@ngrx/entity` **không** biến GET thành cache HTTP với TTL hoặc tự hủy request khi route đổi. Nó cung cấp **các phép cập nhật entity và selectors**. Chính sách tải dữ liệu, mutation, invalidation vẫn thuộc Effects/data layer.

### 13.2. Khả năng trùng tên selector

Khi `EntityState` có các field `ids` và `entities`, `createFeature` đã sinh selector theo property. Nếu spread `adapter.getSelectors` vào `extraSelectors`, có thể trùng key với những selector mặc định. NgRx examples hỗ trợ cách tổ chức này; cần bảo đảm object kết quả và kiểu khai báo hợp với phiên bản cụ thể, không tạo các selector công khai có ý nghĩa mơ hồ.

Nếu feature phức tạp, một lựa chọn minh bạch khác là **export `adapter.getSelectors(feature.selectFeatureState)` bên ngoài `createFeature`**, không buộc tất cả properties vào cùng object.

## 14. Đọc selector trong Angular: Observable hay Signal?

Có hai đường phổ biến trong ứng dụng Angular hiện đại:

- `store.select(selector)` trả **Observable**, phù hợp RxJS composition và `AsyncPipe`.
- `store.selectSignal(selector)` trả **Signal**, phù hợp template OnPush và `computed`.

Hai đường sử dụng **cùng selector thuần**, không cần tạo một bản business logic khác.

### 14.1. Component OnPush với `selectSignal`

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { Store } from '@ngrx/store';
import {
  availabilityToggled, queryChanged, productSelected
} from './products.actions';
import {
  selectProductsViewModel
} from './products.selectors';

@Component({
  selector: 'app-product-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Tìm sản phẩm</label>
    <input id="product-query" (input)="changeQuery($event)" />

    <button type="button" (click)="toggleAvailable()">
      Đổi lọc tồn kho
    </button>

    @if (vm(); as state) {
      @if (state.load.kind === 'loading') {
        <p role="status">Đang tải...</p>
      } @else if (state.load.kind === 'error') {
        <p role="alert">{{ state.load.message }}</p>
      }

      <p>Hiển thị {{ state.visibleCount }} sản phẩm.</p>
      @if (state.canShowEmptyMessage) {
        <p>Không có sản phẩm phù hợp.</p>
      }

      <ul>
        @for (product of state.visibleProducts; track product.id) {
          <li>
            <button type="button" (click)="select(product.id)">
              {{ product.name }} — {{ product.price }}
            </button>
          </li>
        }
      </ul>
    }
  `
})
export class ProductListComponent {
  private readonly store = inject(Store);

  readonly vm = this.store.selectSignal(selectProductsViewModel);

  changeQuery(event: Event): void {
    const query = (event.target as HTMLInputElement).value;
    this.store.dispatch(queryChanged({ query }));
  }

  toggleAvailable(): void {
    this.store.dispatch(availabilityToggled());
  }

  select(id: string): void {
    this.store.dispatch(productSelected({ id }));
  }
}
```

`selectSignal` cho Angular biết khi giá trị dùng trong template thay đổi; OnPush template nhận Signal update mà không cần subscribe thủ công hoặc sao chép array vào một `signal` writable khác.

### 14.2. Cùng selector với `AsyncPipe`

```ts
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { selectProductsViewModel } from './products.selectors';

@Component({
  selector: 'app-product-summary',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (vm$ | async; as vm) {
      <p>Đang hiển thị {{ vm.visibleCount }} sản phẩm.</p>
    }
  `
})
export class ProductSummaryComponent {
  private readonly store = inject(Store);

  readonly vm$ = this.store.select(selectProductsViewModel);
}
```

`AsyncPipe` subscribe/unsubscribe theo view. Dùng `store.select(...)` khi logic tiêu thụ còn kết hợp các Observable khác bằng RxJS; dùng `selectSignal` nếu state đã đến từ Store và consumer muốn một Signal đồng bộ.

**Không cần `toSignal(store.select(...))` chỉ để có một Signal** khi `Store.selectSignal` đã đáp ứng yêu cầu. `toSignal` vẫn hữu ích nếu pipeline đầu vào thực sự kết hợp Router, HTTP, form events hoặc Observable khác như ví dụ chọn ID ở phần 11.

### 14.3. Selector không cần đọc Signal từ bên ngoài

```ts
// SAI về tính thuần: closure phụ thuộc Signal không là input.
const locale = signal('vi-VN');

const selectBadNames = createSelector(
  selectAllProducts,
  items => items.map(item => item.name.toLocaleLowerCase(locale()))
);
```

Khi `locale()` đổi mà Store inputs không đổi, selector có thể tiếp tục trả kết quả cũ. Nếu locale là local Signal, dùng `computed` ở component **kết hợp selector Signal với locale Signal** cho phép dependency tracking rõ:

```ts
const items = store.selectSignal(selectAllProducts);
const locale = signal('vi-VN');

const displayNames = computed(() =>
  items().map(item =>
    item.name.toLocaleLowerCase(locale())
  )
);
```

Khi locale cần thống nhất cho toàn ứng dụng, đưa locale vào một nguồn shared state hoặc service có hợp đồng quan sát rõ, không giấu nó trong một projector.

## 15. Selector và RxJS là hai tầng khác nhau

NgRx selector là **hàm đồng bộ chiếu state**. RxJS là **mô hình stream theo thời gian**. Chúng thường phối hợp nhưng không thay thế nhau.

```text
User gõ query
      |
Action queryChanged
      |
Reducer cập nhật query
      |
Selector selectVisibleProducts → tính từ dữ liệu đang có

User yêu cầu tải mới
      |
Action productsLoadStarted
      |
NgRx Effect / HttpClient / RxJS switchMap
      |
productsLoaded / productsLoadFailed
      |
Reducer cập nhật entities/load
      |
Selector → UI state mới
```

### 15.1. Không gọi HTTP từ selector

Sai:

```ts
const selectProducts = createSelector(
  productsFeature.selectQuery,
  query => http.get<Product[]>('/api/products', {
    params: { q: query }
  })
);
```

Lỗi là selector trả **Observable khác nhau theo cache**, thay vì trả dữ liệu đã lưu trong state. Một selector có output là Observable vẫn là **phép dẫn xuất**, nhưng một phép dẫn xuất sinh request I/O trong projector là **side effect** và sẽ khó quản lý timing/cancellation.

Đúng: Effect hoặc service nhận query, dùng policy `switchMap`, dispatch result; selector đọc kết quả. Nếu filter client-side, không cần GET mỗi lần query đổi; chỉ cần cập nhật `query` trong Store và selector lọc entities hiện có.

### 15.2. Khi nào `debounceTime`?

Nếu query chỉ lọc danh sách đang có trong Store, có thể thay đổi đồng bộ theo từng phím — không nhất thiết debounce.

Nếu query kích hoạt HTTP search, cân nhắc debounce ở **đường request**:

```ts
// Sơ đồ Effect, cần thêm actions và gateway cụ thể:
actions$.pipe(
  ofType(searchRequested),
  debounceTime(250),
  switchMap(({ query }) =>
    gateway.search(query).pipe(
      map(items => searchSucceeded({ query, items })),
      catchError(() =>
        of(searchFailed({ query, message: 'Không tìm được' }))
      )
    )
  )
);
```

**Chú ý timing:** nếu `debounceTime` đứng trước `switchMap`, request đang chạy không bị unsubscribe ngay ở lần keypress mới mà chỉ khi debounced action đi qua. Nếu cần hủy request cũ ngay khi query mới đến, cấu trúc lại pipeline với `switchMap` outer nhận input mới ngay và `timer/debounce` trong inner.

Đây là quy tắc của **Effects/RxJS**, không phải selector. Đừng nhét timer/debounce vào projector.

## 16. State feature vắng mặt: selector không được giả định đăng ký đã xong

Khi `provideState(productsFeature)` chỉ nằm trong lazy route, root header có thể được tạo **trước khi route đó được load**, trong khi Store không có slice `products` ở thời điểm ấy.

```ts
// Đừng mặc định dùng trong root header khi feature chưa đăng ký:
readonly count = store.selectSignal(selectAvailableCount);
```

Không nên thêm `!` hoặc `as ProductsState` để che `undefined` runtime. Thay vào đó:

- Nếu header luôn cần số sản phẩm, tạo **summary state/service cấp root** với owner rõ.
- Nếu chỉ feature page cần selector, tạo consumer **sau khi feature registration được bảo đảm**.
- Nếu cần đọc optional feature từ một nơi khác, định nghĩa selector có fallback và contract cụ thể cho “chưa đăng ký”, kiểm cả ba trạng thái **absent/idle/ready**.

### 16.1. Reset state cũng có thể ảnh hưởng memoization

Một `reset` trả về initial state object mới khiến các input references đổi theo hình dạng cập nhật; selector có thể recompute. Không dùng memoization để giả định cache của dữ liệu server vẫn còn sau reset hoặc tính năng đã được tháo. Memoized output là tối ưu của phép tính, không phải source of truth.

### 16.2. Logout/tenant là boundary của cache, không phải selector

Nếu entities `P01` thuộc tenant A, sang tenant B có cùng ID thì selector `selectProductById('P01')` **chỉ có thể đọc** data đang được Store giữ. Nó không tự biết điều kiện phân quyền.

Khi auth context đổi, reducer/data layer phải **reset hoặc phân vùng key theo tenant** và từ chối response cũ. Server phải tiếp tục enforce authorization. Selector thuần là một phần trong hệ thống đúng, không thay các kiểm soát này.

## 17. Unit test selector không cần Angular TestBed

Một trong những ưu điểm lớn nhất của selector thuần là test trực tiếp như một hàm.

Ta dùng fixture state:

```ts
// products.selectors.spec.ts
import {
  Product, ProductsState, initialProductsState
} from './products.model';
import {
  selectAllProducts, selectSelectedProduct,
  selectAvailableCount, selectVisibleProducts,
  selectProductsViewModel
} from './products.selectors';

const products: readonly Product[] = [
  { id: 'P01', name: 'Bàn phím', price: 400, stock: 10 },
  { id: 'P02', name: 'Chuột', price: 250, stock: 0 },
  { id: 'P03', name: 'Bàn gỗ', price: 900, stock: 3 }
];

const state: ProductsState = {
  ...initialProductsState,
  ids: products.map(product => product.id),
  entities: Object.fromEntries(
    products.map(product => [product.id, product])
  ),
  query: 'bàn',
  onlyAvailable: true,
  sort: 'priceAsc',
  selectedId: 'P02',
  load: { kind: 'ready' }
};

const root = { products: state };
```

### 17.1. Test projector trực tiếp

NgRx `createSelector` trả một memoized selector có thuộc tính `projector`. Điều này cho phép kiểm logic chuyển đổi **không cần tạo root state**.

```ts
describe('products selectors - projector', () => {
  it('allProducts giữ thứ tự ids và bỏ id thiếu', () => {
    const result = selectAllProducts.projector(
      ['P02', 'not-found', 'P01'],
      state.entities
    );

    expect(result.map(item => item.id)).toEqual(['P02', 'P01']);
  });

  it('selectedProduct trả null khi ID không có', () => {
    expect(selectSelectedProduct.projector(
      state.entities, null
    )).toBeNull();

    expect(selectSelectedProduct.projector(
      state.entities, 'missing'
    )).toBeNull();

    expect(selectSelectedProduct.projector(
      state.entities, 'P02'
    )?.name).toBe('Chuột');
  });

  it('availableCount đếm stock > 0', () => {
    expect(selectAvailableCount.projector(products)).toBe(2);
  });
});
```

Test projector đặc biệt phù hợp với phép lọc/sort phức tạp. Tuy nhiên, nó **không kiểm đường chọn input từ root state**; vì vậy vẫn cần ít nhất một test selector đầy đủ.

### 17.2. Test đầy đủ từ root state

```ts
describe('products selectors - full selector', () => {
  it('đọc đúng feature key và áp dụng filter/sort', () => {
    const result = selectVisibleProducts(root);

    expect(result.map(item => item.id))
      .toEqual(['P01', 'P03']);
    expect(result.map(item => item.price))
      .toEqual([400, 900]);
  });

  it('selectedProduct không phụ thuộc kết quả filter', () => {
    const selected = selectSelectedProduct(root);

    // P02 hết hàng và không khớp "bàn", nhưng vẫn được chọn.
    expect(selected?.id).toBe('P02');
    expect(selectVisibleProducts(root).some(
      item => item.id === 'P02'
    )).toBeFalse();
  });

  it('view model chỉ báo empty khi load ready', () => {
    const result = selectProductsViewModel({
      products: {
        ...state,
        query: 'không-tồn-tại',
        load: { kind: 'ready' }
      }
    });

    expect(result.visibleCount).toBe(0);
    expect(result.canShowEmptyMessage).toBeTrue();
  });
});
```

Kết quả của test này xác nhận cả **feature key `products`**, thứ tự data và phép dẫn xuất. Khi selector thất bại chỉ vì root shape sai, sửa fixture/cấu hình theo key thật, không nên sửa selector logic đã đúng.

### 17.3. Kiểm rằng projector không mutate inputs

```ts
it('sort không thay đổi array đầu vào', () => {
  const input: readonly Product[] = [
    { id: 'B', name: 'Beta', price: 300, stock: 2 },
    { id: 'A', name: 'Alpha', price: 100, stock: 1 }
  ];

  const originalOrder = input.map(item => item.id);

  const visible = selectVisibleProducts.projector(
    input, '', false, 'priceAsc'
  );

  expect(visible.map(item => item.id)).toEqual(['A', 'B']);
  expect(input.map(item => item.id)).toEqual(originalOrder);
});
```

Với dữ liệu có nested object, có thể freeze sâu fixture nếu test cần phát hiện mutation lồng nhau; `Object.freeze` một array không tự freeze mọi object con. Nhưng test tinh gọn này đã bắt được lỗi phổ biến nhất là `products.sort(...)` trên nguồn trực tiếp.

## 18. Kiểm thử memoization và cập nhật bất biến

Memoization cần được kiểm ở mức **hành vi quan sát được**, không phụ thuộc số lượng cache entries ẩn của version cụ thể.

### 18.1. Khi inputs giữ nguyên, selector dùng lại kết quả

```ts
it('không tạo lại visible array khi chỉ load thay đổi', () => {
  const first = selectVisibleProducts(root);

  const rootWithLoadingChanged = {
    products: {
      ...state,
      load: { kind: 'loading' as const }
    }
  };

  const second = selectVisibleProducts(rootWithLoadingChanged);

  // ids/entities/query/onlyAvailable/sort cùng tham chiếu/giá trị.
  expect(second).toBe(first);
});
```

Lý do test hợp lý: `selectVisibleProducts` **không đọc `load`**. Nếu chỉ load thay đổi và inputs giữ nguyên, phép dẫn xuất sản phẩm nhìn thấy không cần được tính lại.

**Lưu ý:** nếu gọi selector với state khác xen giữa có cùng selector instance, chính sách cache của NgRx/version có thể ảnh hưởng việc giữ tham chiếu; ví dụ này kiểm hai lượt liên tiếp cơ bản theo cùng inputs.

### 18.2. Khi input có ý nghĩa thay đổi, output phải đổi đúng

```ts
it('đổi query làm danh sách thay đổi', () => {
  const first = selectVisibleProducts(root);

  const newRoot = {
    products: {
      ...state,
      query: 'chuột'
    }
  };

  const second = selectVisibleProducts(newRoot);

  // Vì onlyAvailable=true, P02 vẫn bị loại.
  expect(second).toEqual([]);
  expect(second).not.toBe(first);
});
```

Đừng chỉ assert reference mới rồi kết luận selector đúng; kiểm **nội dung nghiệp vụ** mới là quan trọng. Với `onlyAvailable=false`, query `'chuột'` sẽ trả P02.

### 18.3. Khi entity được cập nhật bất biến

```ts
it('giá mới xuất hiện trong selector khi entities đổi tham chiếu', () => {
  const before = selectSelectedProduct(root);
  expect(before?.price).toBe(250);

  const oldP02 = state.entities['P02'];
  if (!oldP02) throw new Error('Fixture thiếu P02');

  const updated: ProductsState = {
    ...state,
    entities: {
      ...state.entities,
      P02: {
        ...oldP02,
        price: 280
      }
    }
  };

  const after = selectSelectedProduct({ products: updated });
  expect(after?.price).toBe(280);
  expect(after).not.toBe(before);
  expect(state.entities['P02']?.price).toBe(250);
});
```

Trong ứng dụng thật, cập nhật `entities` phải được thực hiện **qua reducer/action hoặc EntityAdapter**, không bằng cách mutate fixture ở runtime.

## 19. Test component: `MockStore` chỉ kiểm cầu nối UI

Một selector đã được unit test có thể dùng trong component OnPush. Khi muốn kiểm DOM hiển thị đúng view model, không nhất thiết phải tạo reducer và toàn bộ HTTP/Effect pipeline.

```ts
import { TestBed } from '@angular/core/testing';
import { MockStore, provideMockStore } from '@ngrx/store/testing';
import {
  selectProductsViewModel
} from './products.selectors';
import { ProductListComponent } from './product-list.component';

describe('ProductListComponent', () => {
  it('render view model được MockStore cấp', () => {
    TestBed.configureTestingModule({
      imports: [ProductListComponent],
      providers: [
        provideMockStore({
          selectors: [
            {
              selector: selectProductsViewModel,
              value: {
                visibleProducts: [
                  { id: 'P01', name: 'Bàn phím', price: 400, stock: 10 }
                ],
                load: { kind: 'ready' },
                visibleCount: 1,
                selectedProduct: null,
                canShowEmptyMessage: false
              }
            }
          ]
        })
      ]
    });

    const fixture = TestBed.createComponent(ProductListComponent);
    const store = TestBed.inject(MockStore);

    fixture.detectChanges();

    expect(fixture.nativeElement.textContent)
      .toContain('Bàn phím');

    // Thao tác nút làm dispatch action; không đổi mock state tự động.
    const toggleButton = Array.from(
      fixture.nativeElement.querySelectorAll('button')
    ).find((button: Element) =>
      button.textContent?.includes('Đổi lọc tồn kho')
    ) as HTMLButtonElement | undefined;

    expect(toggleButton).toBeDefined();

    toggleButton!.click();
    // Có thể spy store.dispatch và assert action nếu đây là mục tiêu test.

    store.refreshState();
  });
});
```

Test này xác minh **component và Store selector integration**, không kiểm logic `selectVisibleProducts` vì selector đã được override. Muốn kiểm từ action → reducer → selector → DOM, tạo integration test với Store thực và dispatch actions, thay HTTP gateway ở lớp Effect nếu cần.

### 19.1. `MockStore.overrideSelector` sau khi tạo component

```ts
store.overrideSelector(selectProductsViewModel, {
  visibleProducts: [],
  load: { kind: 'ready' },
  visibleCount: 0,
  selectedProduct: null,
  canShowEmptyMessage: true
});

store.refreshState();
fixture.detectChanges();

expect(fixture.nativeElement.textContent)
  .toContain('Không có sản phẩm phù hợp.');
```

Khi test nhiều trường hợp, reset MockStore/overrides phù hợp giữa các `it`. Tránh để spy/override của test trước làm test sau phụ thuộc thứ tự.

## 20. Những lỗi dễ mắc khi viết selector

| Sai lầm | Triệu chứng | Cách sửa |
|---|---|---|
| Gọi HTTP trong selector | Request phụ thuộc cache, khó hủy/kiểm | Effect/data service làm I/O |
| Dispatch action trong projector | Side effects khó dự đoán, có thể lặp | Dispatch ở UI/service/Effect boundary |
| `state.items.sort(...)` trực tiếp | State bị mutate, selectors khác sai | `[...items].sort(...)` hoặc sort trên array mới |
| Đọc `Date.now()`/global locale trong projector | Input không đổi nhưng kết quả đáng lẽ đổi | Đưa dependency thành state/input hoặc xử lý ở data layer |
| Tạo `selectedProduct` writable trong state | Hai nguồn sự thật với `entities + selectedId` | Selector dẫn xuất |
| Input selector lấy cả root state | Action không liên quan gây recompute | Chọn field inputs tối thiểu |
| Tạo object/array trong input selector mỗi lần | Memoization của projector phía sau kém hiệu quả | Memoize phép biến đổi bằng `createSelector` |
| Mutate entity tại component | Selector stale, dev runtime checks có thể báo | Dispatch action immutable update |
| Tạo selector factory trong template | Nhiều instance/caches vô ích | Tạo theo owner ở constructor/route stream |
| Một selector theo ID dùng cho mọi hàng và tham số thay liên tục | Cache/identity khó hiểu, có thể recompute quá mức | Factory theo consumer hoặc selectAll chung |
| Tự giữ `Map` selectors theo mọi ID vĩnh viễn | Bộ nhớ tăng, khó xóa theo tenant | Cache có scope/eviction nếu thật sự cần |
| Dùng selector props cũ không cần thiết | API deprecated/pattern cũ | Factory hoặc selectedId trong state |
| Root header đọc lazy feature chưa đăng ký | `undefined`/projector lỗi | Owner root riêng hoặc optional selector |
| Cho một projector đọc Signal bên ngoài | Signal đổi nhưng NgRx inputs không đổi | Đưa input vào selector hoặc Angular `computed` |
| Coi memoization là HTTP cache | Dữ liệu cũ không invalidated/refetch | Thiết kế data/cache policy |
| Chỉ test projector, không test feature key | Logic pass nhưng root wiring sai | Thêm full-selector test |
| Chỉ test reference, không test nội dung | “Tối ưu” nhưng business logic sai | Assert cả giá trị và identity nếu cần |
| Over-mock tất cả selectors trong integration test | Không phát hiện wiring từ reducer | Test từng tầng, giữ Store thật ở integration test |
| Đổi state mà không đổi reference | Memoized selector giữ result cũ | Immutable updates ở reducer |

### 20.1. Cách điều tra selector “không chạy lại”

```text
Component vẫn hiển thị sản phẩm cũ?
               |
    Action mới đã dispatch?
       /                 \
     Không                Có
      |                   |
  Kiểm UI event       Reducer trả state mới?
                          |
                    Reference ids/entities đổi?
                          |
                   Selector input nào đổi?
                          |
               Projector có phụ thuộc biến ngoài?
                          |
               Memoization trả kết quả cũ hợp lệ?
                          |
                  Store.select/Signal emit?
                          |
                  OnPush template đã đọc đúng?
```

Đừng thêm `detectChanges()` hoặc tạo array mới trong template ngay khi thấy UI stale. Trước hết kiểm **state đã được cập nhật đúng chưa** và **selector có lấy đúng inputs không**.

## 21. Bài tập thực hành

### Bài A — Viết selector từ state có sẵn

Cho feature state:

```ts
type Order = {
  id: string;
  total: number;
  status: 'pending' | 'paid';
};

type OrdersState = {
  orders: readonly Order[];
  onlyPending: boolean;
};

// Giả sử đã có hai selectors:
// selectOrders: Selector<RootState, readonly Order[]>
// selectOnlyPending: Selector<RootState, boolean>
```

Hãy tạo `selectVisibleOrders` thuần: nếu `onlyPending=true` thì chỉ lấy đơn pending; ngược lại trả danh sách đầy đủ. Không làm mutation state. Trả lời: nên lưu `visibleOrders` vào Store hay dẫn xuất?

<details>
<summary>Đáp án bài A</summary>

```ts
import { createSelector } from '@ngrx/store';

export const selectVisibleOrders = createSelector(
  selectOrders,
  selectOnlyPending,
  (orders, onlyPending) =>
    onlyPending
      ? orders.filter(order => order.status === 'pending')
      : orders
);
```

Khi `onlyPending=false`, có thể trả nguyên `orders` vì không cần thay đổi nội dung; đó không phải mutation. Khi true, `filter` tạo array mới. Chỉ có một nguồn state là `orders/onlyPending`; **không cần lưu `visibleOrders` writable** vào Store.

</details>

### Bài B — Tìm lỗi mutation và memoization

Projector sau có vấn đề gì?

```ts
const selectSortedProducts = createSelector(
  selectAllProducts,
  items => items.sort((a, b) => a.price - b.price)
);
```

1. Tại sao có thể làm sai danh sách ở component khác?
2. Tại sao memoization khiến lỗi khó phát hiện?
3. Viết phiên bản đúng và một test bắt lỗi mutation.

<details>
<summary>Đáp án bài B</summary>

`sort` sửa array `items` tại chỗ. Array này có thể do selector khác memoize và nhiều consumer đang dùng. Sau đó một selector khác đọc cùng reference nhưng thấy thứ tự thay đổi không theo action/reducer hợp lệ; memoization có thể tiếp tục trả reference đã bị sửa, khiến UI khó debug.

Sửa:

```ts
const selectSortedProducts = createSelector(
  selectAllProducts,
  items => [...items].sort((a, b) => a.price - b.price)
);
```

Test:

```ts
const input = [
  { id: 'B', name: 'B', price: 200, stock: 1 },
  { id: 'A', name: 'A', price: 100, stock: 1 }
];
const before = input.map(p => p.id);

const output = selectSortedProducts.projector(input);

expect(output.map(p => p.id)).toEqual(['A', 'B']);
expect(input.map(p => p.id)).toEqual(before);
```

</details>

### Bài C — Selector theo ID khi route thay đổi

Một component hiển thị `/products/P01`, sau đó Router tái sử dụng component khi chuyển sang `/products/P02`. Cách viết sau có đúng không?

```ts
const id = route.snapshot.paramMap.get('id');
const product = store.selectSignal(
  selectProductById(id!)
);
```

Hãy phân tích và đề xuất pipeline khi ID có thể `null`, đồng thời cho biết selector có tự tải dữ liệu từ HTTP không.

<details>
<summary>Đáp án bài C</summary>

`snapshot` chỉ chụp ID tại một thời điểm; khi cùng component được tái sử dụng, ID mới có thể không được chọn. Ép `id!` bỏ qua kiểm null cũng có rủi ro.

Một pipeline thích hợp:

```ts
const product = toSignal(
  route.paramMap.pipe(
    map(params => params.get('id')),
    distinctUntilChanged(),
    switchMap(id =>
      id === null
        ? of(null)
        : store.select(selectProductById(id))
    )
  ),
  { initialValue: null }
);
```

`switchMap` dừng subscription selector theo ID cũ. **Selector không tự gọi HTTP**; nếu P02 chưa có trong Store, Effect/service phải fetch và dispatch dữ liệu, selector chỉ chiếu state có sẵn. Nếu ID không hợp lệ thì app có thể dùng guard/validator để redirect hoặc hiển thị lỗi.

</details>

### Bài D — Chọn input nhỏ và kiểm memoization

Một feature có `entities`, `selectedId`, `query` và `load`. Màn hình chi tiết chỉ cần entity đang chọn. Có người viết:

```ts
const selectSelectedProductBad = createSelector(
  productsFeature.selectProductsState,
  state => state.selectedId === null
    ? null
    : state.entities[state.selectedId] ?? null
);
```

1. Khi `load` đổi nhưng `entities + selectedId` giữ nguyên, projector có thể chạy lại không?
2. Viết phiên bản selectors hẹp hơn.
3. Nếu `selectedId='P02'` nhưng P02 bị loại khỏi filter query, selector có cần trả null không?
4. Nêu một unit test chứng minh output ổn định khi chỉ `load` đổi.

<details>
<summary>Đáp án bài D</summary>

1. **Có thể.** Selector đầu vào lấy **cả feature state**, nên reducer tạo object feature mới khi `load` đổi sẽ khiến projector nhận input reference mới.
2. Hẹp hơn:

```ts
const selectSelectedProduct = createSelector(
  productsFeature.selectEntities,
  productsFeature.selectSelectedId,
  (entities, id) =>
    id === null ? null : entities[id] ?? null
);
```

3. **Không**, nếu nghiệp vụ nói selection độc lập với filter. Selected entity có thể tồn tại trong Store dù không nằm trong visible list.
4. Test:

```ts
const first = selectSelectedProduct({ products: state });

const second = selectSelectedProduct({
  products: {
    ...state,
    load: { kind: 'loading' }
  }
});

expect(second).toBe(first);
```

Đây là kiểm **tham chiếu kết quả** khi những input liên quan không đổi. Cần test nội dung riêng cho ID null/không tồn tại và cập nhật entity mới.

</details>

## 22. Checklist trước khi dùng selector trong feature

**Định nghĩa đúng state**

- [ ] Feature state có key cố định và được đăng ký `provideState` đúng scope?
- [ ] Đã phân biệt **state nguồn** và **giá trị dẫn xuất** chưa?
- [ ] Nếu dữ liệu là entities theo ID, có giữ ids/dictionary nhất quán?
- [ ] Entity từ server có owner và quy tắc invalidation/cancel đúng?
- [ ] Có tránh giữ một `selectedProduct` writable song song với `selectedId + entities` không?

**Tính thuần**

- [ ] Projector chỉ dùng những input selectors được truyền vào?
- [ ] Không HTTP, `dispatch`, `Date.now()`, random hoặc DOM trong projector?
- [ ] Không mutate array/object của state trong `sort/splice/push` hoặc thay property entity?
- [ ] Các phép chuẩn hóa/currency/locale có policy đầu vào rõ, không phụ thuộc global mutable?
- [ ] Dữ liệu invalid được xử lý ở đúng boundary, không âm thầm sửa nguồn trong selector?

**Memoization**

- [ ] Input selectors có hẹp theo field cần thiết, tránh chọn cả feature state vô cớ?
- [ ] Reducer tạo reference mới khi field thực sự thay đổi và giữ reference cũ khi không cần?
- [ ] Selector có thể tái sử dụng kết quả khi state không liên quan đổi?
- [ ] Có phân biệt cache phép tính của selector với cache HTTP/server data?
- [ ] Selector factory theo ID có được tạo theo owner, không tạo mới liên tục trong template?
- [ ] Có tránh giữ Map selector theo ID vô hạn hoặc qua tenant khác mà thiếu cleanup?

**Tích hợp UI và RxJS**

- [ ] Component dùng `store.selectSignal` hoặc `store.select`/`AsyncPipe` phù hợp?
- [ ] OnPush template đọc Signal/Observable đúng thay vì sao chép state writable?
- [ ] Nếu route ID đổi, pipeline `paramMap` có phát ID mới, dừng selector cũ và xử lý null?
- [ ] Việc GET/retry/cancellation do Effect/service đảm nhiệm, không phải selector?
- [ ] Nếu feature lazy, có tránh đọc selector khi slice chưa đăng ký?
- [ ] Thông tin tenant/auth có reset và phân vùng đúng ngoài selector?

**Kiểm thử**

- [ ] Đã unit test `projector` với các giá trị rỗng, ID thiếu, lọc, sort, selection?
- [ ] Đã test selector đầy đủ từ root state để bắt sai feature key?
- [ ] Đã test projector không mutate input, đặc biệt với `sort`?
- [ ] Khi load đổi, một selector chỉ phụ thuộc entities/ID có trả kết quả ổn định không?
- [ ] Khi cập nhật entity bất biến, selector có trả dữ liệu mới đúng không?
- [ ] Component test dùng `MockStore` hiểu rõ nó không kiểm logic selector đã override?
- [ ] Integration test có giữ Store/reducer thật khi cần kiểm từ action tới DOM?

**Ghi nhớ:** `createFeature` cung cấp selectors nền của feature, còn `createSelector` kết hợp chúng thành những **phép dẫn xuất thuần, có memoization**. Chọn **input selectors nhỏ và đúng**, giữ reducer **immutable**, tránh side effects/mutation trong projector, và để **HTTP/command** ở Effect hoặc data service. NgRx selectors có thể cung cấp dữ liệu cho cả `store.select(...)` lẫn `store.selectSignal(...)` trong Angular OnPush; chúng **không** phải cache backend hay cơ chế sửa state. Khi selector có thể được kiểm như hàm thuần và giữ đúng identity khi inputs không đổi, feature sẽ dễ hiểu, dễ debug và dễ mở rộng hơn.

---

### Tài liệu tham khảo

- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, projector, memoization và selector composition.
- [NgRx — Feature creators](https://ngrx.io/guide/store/feature-creators): `createFeature` và các selectors nền của feature.
- [NgRx — createSelector API](https://ngrx.io/api/store/createSelector): hàm tạo memoized selector.
- [NgRx — MemoizedSelector API](https://ngrx.io/api/store/MemoizedSelector): `projector`, `release`, memoization methods.
- [NgRx — Entity adapter with feature creator](https://ngrx.io/guide/entity/recipes/entity-adapter-with-feature-creator): `adapter.getSelectors` và `extraSelectors`.
- [NgRx — Testing Store](https://ngrx.io/guide/store/testing): `MockStore` và selector overrides.
- [Angular — Signals](https://angular.dev/guide/signals): Signals, `computed` và OnPush.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal` và vòng đời subscription.
- [RxJS — Operators](https://rxjs.dev/guide/operators): `switchMap`, `distinctUntilChanged`, `catchError` và tổ chức streams.
