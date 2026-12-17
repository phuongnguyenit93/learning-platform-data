# Phân biệt selector lưu cache theo lời gọi với cache dữ liệu nghiệp vụ

Một trang danh mục Angular dùng NgRx có thể đọc sản phẩm qua `createSelector`. Người viết thấy selector không phải tính lại danh sách mỗi lần component render và kết luận: “NgRx đã cache kết quả tìm kiếm rồi; không cần cache HTTP”. Kết luận này **sai ở ranh giới trách nhiệm**.

**Selector memoization** giữ lại *kết quả của phép tính thuần* theo những input đã quan sát của **một selector instance**. Nó có thể tránh chạy lại phép lọc, phép cộng hoặc phép ghép entity khi đầu vào không đổi. **Cache dữ liệu nghiệp vụ** giữ *dữ liệu đã lấy từ server hoặc kết quả một yêu cầu nghiệp vụ* với khóa truy vấn, thời điểm lấy, trạng thái đang tải, quyền truy cập và quy tắc làm mới. Hai loại cache có thể kết hợp nhưng **không thay thế nhau**.

Ví dụ, `selectVisibleProducts` có thể tái sử dụng một mảng đã lọc mà không thực hiện lại projector. Điều đó không cho biết GET `/api/products?q=angular&page=1` đã từng được gửi, còn hợp lệ bao lâu, có user khác đang đăng nhập không, hay một lần cập nhật giá vừa khiến dữ liệu cũ trở nên lỗi thời.

Bài này thuộc chương **Selector** của module **ANGULAR_REACTIVE_PROGRAMMING**, nơi Angular Signals, RxJS và NgRx phối hợp để tổ chức state và luồng sự kiện, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử state transitions. Ta sẽ đi từ cách `createSelector` hoạt động đến một mô hình **query cache** có mã, kết hợp `HttpClient`/Effects/Signals và kiểm thử các hành vi dễ nhầm.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chính xác sự khác nhau giữa **memoization của projector** và **cache kết quả nghiệp vụ**.
2. Nhận biết phạm vi của một `createSelector` instance, input selectors, equality và referential identity.
3. Giải thích vì sao selector nhận cùng đầu vào có thể bỏ qua phép tính, nhưng **không hề chặn một HTTP request mới**.
4. Dùng `createFeature`, `createSelector`, selectors theo ID, selector factory và `store.selectSignal` mà không vô tình tạo lại selector mỗi lần render.
5. Phân biệt selector factory **mỗi lời gọi tạo một instance** với **registry cache selector theo key**, bao gồm nguy cơ tăng bộ nhớ.
6. Thiết kế key truy vấn đủ dữ liệu (query, category, page, sort, user scope...) và tránh cache collision.
7. Mô hình `notRequested/loading/ready/error`, TTL, refresh, in-flight deduplication, invalidation và logout theo chính sách.
8. Dùng NgRx reducer bất biến để lưu entity và danh sách ID theo query, để selector luôn đọc state mới nhất.
9. Lựa chọn `switchMap`, `mergeMap`, `exhaustMap` hoặc cơ chế single-flight theo khóa đúng nghiệp vụ; không trông chờ selector xử lý concurrency.
10. Test projector call count, cache hit/miss, key isolation, request trùng, dữ liệu stale, hủy request và invalidation.
11. Phân biệt vai trò của `shareReplay`, Angular `computed`, `toSignal` với selectors và server/query cache.
12. Nhận diện trường hợp **không cần cache dữ liệu** dù dùng selector, và trường hợp **phải có cache nghiệp vụ** dù projector gần như không tốn chi phí.

## 1. Từ “cache” đang che giấu hai hợp đồng khác nhau

Hãy đối chiếu hai câu hỏi:

- **Câu hỏi tính toán:** “Với đúng input hiện hành, tôi có phải chạy lại phép tính lọc/ghép dữ liệu không?”
- **Câu hỏi dữ liệu:** “Tôi có một bản dữ liệu server đủ mới, đúng tham số, đúng người dùng và có thể dùng lại mà không GET nữa không?”

Câu hỏi đầu thuộc **selector memoization**. Câu hỏi sau thuộc **business/query cache**.

| Tiêu chí | Memoization của selector | Cache dữ liệu nghiệp vụ |
| --- | --- | --- |
| Đối tượng lưu | Kết quả projector thuần, theo arguments của selector | Dữ liệu/metadata của GET hoặc tác vụ nghiệp vụ |
| Key chủ yếu | Input values/references nhận bởi selector instance | Query key gồm tham số và security/data scope |
| Nơi thường sống | Trong closure của selector instance/memoizer | NgRx state, service/cache, resource hoặc tầng server |
| Thời hạn | Theo instance và chiến lược memoizer | TTL/stale policy, invalidate, session hoặc event |
| Có chặn HTTP? | **Không** | Có thể, nếu cơ chế request kiểm tra cache |
| Có biết lỗi/pending? | Không tự biết | Thường lưu trạng thái request |
| Có biết server mới cập nhật? | Không | Chỉ khi có cơ chế invalidation/revalidation |
| Có deduplicate request đồng thời? | Không | Cần quy tắc single-flight/in-flight riêng |
| Có phân tách user/tenant? | Không tự động | Bắt buộc xem xét trong key/scope |
| Có tồn tại qua reload không? | Không mặc định | Chỉ khi có persistence phù hợp |
| Test cốt lõi | Projector chạy mấy lần? | API bị gọi mấy lần, dữ liệu nào được tái sử dụng? |

**Quy tắc ngắn:** *Memoized result* có thể tính rất nhanh mà dữ liệu đã cũ; *fresh cached data* có thể vẫn cần projector tính lại một lần để render.

### 1.1. Ba tầng không đồng nghĩa nhau

~~~mermaid
flowchart TD
  A[Người dùng mở catalog q=angular] --> B{Business query cache còn fresh?}
  B -->|Có| C[Đọc entities + query IDs trong Store]
  B -->|Không| D[Gửi HTTP hoặc revalidate]
  D --> E[Cập nhật NgRx query cache / entities]
  E --> C
  C --> F[Selector projector]
  F --> G[Memoized selector result]
  G --> H[selectSignal / AsyncPipe / Component]
~~~

`createSelector` tham gia **sau khi** dữ liệu đã có trong Store. Nó không tự quyết định nhánh “cache còn fresh?” và không gửi/hủy GET.

### 1.2. Một ví dụ lỗi do hiểu nhầm

~~~ts
const selectBooks = createSelector(
  selectProducts,
  products => products.filter(p => p.category === 'books'),
);
~~~

Dù `selectBooks` không tính lại khi `products` cùng reference, nếu component sau mỗi lần tạo gọi:

~~~ts
this.store.dispatch(CatalogActions.loadRequested());
~~~

thì Effect vẫn có thể tạo HTTP mới theo từng action. **Selector memoization không ngăn action dispatch hoặc HTTP trong Effect.**

Ngược lại, một cache có thể trả về mảng product ID cũ mà selector vẫn tái tính vì `entities` đã đổi reference. Đó là hai tầng xử lý độc lập.

## 2. `createSelector` nhớ điều gì?

NgRx `createSelector` nhận các **input selectors** và một **projector**.

~~~ts
import { createSelector } from '@ngrx/store';

export const selectVisibleProducts = createSelector(
  selectProducts,
  selectCategoryFilter,
  (products, category) =>
    category === 'all'
      ? products
      : products.filter(p => p.category === category),
);
~~~

Với một selector instance:

1. NgRx lấy giá trị từ các input selectors.
2. Memoizer kiểm tra những input/arguments cần so sánh.
3. Nếu arguments được coi là không đổi theo cơ chế equality của memoizer, kết quả trước được dùng lại.
4. Nếu arguments đã đổi, projector có thể chạy và memoizer giữ kết quả mới.

Theo cơ chế memoization mặc định thường gặp của NgRx, kết quả cho **tổ hợp input gần nhất** được ghi nhớ; không nên suy ra tự động có một kho cache không giới hạn cho mọi danh mục đã từng được xem. Phiên bản/cấu hình memoizer tùy chỉnh có thể thay đổi chi tiết này.

### 2.1. Memoization là một thuộc tính của **selector instance**

~~~ts
const a = createSelector(
  selectProducts,
  products => products.length,
);

const b = createSelector(
  selectProducts,
  products => products.length,
);
~~~

`a` và `b` là **hai instance** có vùng ghi nhớ riêng. Chúng mô tả cùng phép tính nhưng không dùng chung memoized result chỉ vì source text giống nhau.

Nếu tạo selector mới mỗi khi template gọi một getter, memoization cũ sẽ không tự chuyển sang instance vừa tạo.

### 2.2. Referential equality và immutable update

~~~ts
interface Product {
  readonly id: string;
  readonly name: string;
}

const productsA: readonly Product[] = [
  { id: 'p1', name: 'Angular' },
];

const productsB = productsA;     // Cùng reference.
const productsC = [...productsA]; // Mảng mới, nội dung tương tự.
~~~

Theo equality tham chiếu thông thường:

- `productsA === productsB` là `true`.
- `productsA === productsC` là `false`.

Nếu projector nhận `productsC`, nó có thể được chạy lại dù dữ liệu nhìn bằng mắt vẫn giống. **NgRx mặc định không tự thực hiện deep equality trên toàn bộ mảng object.**

### 2.3. Input selector được thiết kế hẹp hơn state toàn bộ

~~~ts
// Tốt: lấy đúng mảng đang cần.
export const selectProducts = createSelector(
  selectCatalogState,
  state => state.products,
);

// Dễ gây recomputation thừa khi phần khác đổi:
export const selectEverythingVisible = createSelector(
  selectWholeApplicationState,
  state => heavyCalculation(state.catalog.products),
);
~~~

Nếu input selector là toàn bộ application state, action không liên quan cũng thường tạo một root state object mới. Projector có thể chạy lại nhiều lần không cần thiết.

Nếu input selector chỉ trỏ tới `state.catalog.products` và reducer giữ reference ấy khi chỉ sửa `userPreferences`, projector có cơ hội được bỏ qua.

## 3. Thí nghiệm nhỏ: đếm lời gọi projector

Để kiểm chứng memoization, không chỉ đo DOM. Hãy đếm số lần **projector thực sự chạy**.

~~~ts
import { createSelector } from '@ngrx/store';

interface DemoState {
  readonly catalog: {
    readonly ids: readonly string[];
  };
  readonly theme: string;
}

const selectIds = (state: DemoState) => state.catalog.ids;

let executions = 0;

const selectIdCount = createSelector(
  selectIds,
  ids => {
    executions += 1;
    return ids.length;
  },
);

const state1: DemoState = {
  catalog: { ids: ['p1', 'p2'] },
  theme: 'light',
};

const state2: DemoState = {
  ...state1,
  theme: 'dark',
};

const state3: DemoState = {
  ...state2,
  catalog: {
    ids: [...state2.catalog.ids],
  },
};

console.log(selectIdCount(state1)); // 2
console.log(selectIdCount(state1)); // 2
console.log(selectIdCount(state2)); // 2
console.log(executions);            // 1

console.log(selectIdCount(state3)); // 2
console.log(executions);            // 2
~~~

**Điều gì đã xảy ra?**

- Gọi `state1` lần hai: input `ids` không đổi.
- Đổi `theme` ở `state2`: input `ids` vẫn cùng reference.
- Clone `ids` ở `state3`: projector chạy lại dù `length` vẫn là 2.

Ở đây **hai điều cần đo riêng**:

1. **Projector executions:** phép tính có chạy lại không?
2. **Emissions/render:** consumer có nhận giá trị mới hoặc cập nhật UI không?

Projector có thể chạy lại để trả cùng số `2`; điều đó không buộc mọi consumer phải nhận emission khác nếu lớp chọn state dùng equality phù hợp.

### 3.1. Test gọi `projector` trực tiếp là một kiểu test khác

~~~ts
expect(selectIdCount.projector(['p1', 'p2'])).toBe(2);
~~~

Gọi `projector` trực tiếp giúp test phép tính thuần nhưng **bỏ qua lớp memoization**. Không dùng phép test này rồi kết luận selector nhớ kết quả được mấy lần.

Muốn test memoization, **gọi selector instance với root state** như thí nghiệm trước, rồi theo dõi số lần projector được thực thi.

### 3.2. Vì sao không dùng `Date.now()` trong projector?

~~~ts
// Anti-pattern: projector không thuần theo input.
const selectFreshness = createSelector(
  selectLastFetchedAt,
  fetchedAt => Date.now() - fetchedAt < 30_000,
);
~~~

Nếu `fetchedAt` không đổi, memoizer có thể dùng lại boolean đã tính, kể cả sau khi 30 giây trôi qua. Selector không tự phát lại vì đồng hồ thay đổi.

**Cách đúng:** lưu `fetchedAt` trong dữ liệu cache và kiểm tra freshness tại thời điểm **command/request policy** chạy (truyền clock có thể test được), hoặc đưa thời gian/tick trở thành input rõ nếu thật sự muốn hiển thị countdown.

## 4. Không đồng nhất một phép tính với một request

So sánh:

~~~ts
// Selector thuần:
const selectFavoriteCount = createSelector(
  selectFavoriteIds,
  ids => ids.length,
);
~~~

~~~ts
// Effect có side effect:
readonly load$ = createEffect(() =>
  this.actions$.pipe(
    ofType(CatalogActions.loadRequested),
    switchMap(action =>
      this.http.get('/api/catalog', {
        params: { q: action.query },
      }).pipe(
        map(items => CatalogActions.loadSucceeded({ items })),
      ),
    ),
  ),
);
~~~

Mã Effect là ví dụ cấu trúc, giả định các action và dependencies đã được khai báo. Một lần dispatch `loadRequested` mới vẫn đến Effect, **bất kể selector favoriteCount đã memoize bao nhiêu lần**.

Để giảm HTTP lặp, cần chính sách ở nơi điều phối request: guard theo cache key, in-flight deduplication, TTL và invalidation.

### 4.1. Selector không nên tự gọi HTTP

~~~ts
// Sai: projector có side effect không thuộc hợp đồng selector.
const selectResult = createSelector(
  selectQuery,
  query => http.get('/api/catalog', { params: { q: query } })
    .subscribe(),
);
~~~

Projector có thể bị gọi lại hoặc bị bỏ qua vì memoization; nó cũng không sở hữu teardown HTTP. Không dựa vào tần suất gọi selector để điều phối side effect.

### 4.2. Selector còn phải thuần và đồng bộ

Một selector phù hợp có thể:

- Tìm entity theo ID.
- Tính tổng tiền từ cart lines.
- Ghép ids với entities.
- Lọc danh sách theo category.
- Chuyển status state thành view-model.

HTTP, timer, mutation storage hoặc dispatch action nên nằm ở handler/service/Effect được sở hữu rõ ràng.

## 5. Selector factory nhận tham số: mỗi lần gọi có thể tạo cache mới

Một mẫu rất phổ biến:

~~~ts
export const selectProductById = (id: string) =>
  createSelector(
    selectProductEntities,
    entities => entities[id],
  );
~~~

Cách này **đúng** khi consumer tạo selector **một lần cho một ID ổn định**:

~~~ts
export class ProductTileComponent {
  private readonly store = inject(Store);

  // Giả định ID cố định được cung cấp khi tạo instance.
  private readonly productId = 'p42';

  private readonly productSelector =
    selectProductById(this.productId);

  readonly product = this.store.selectSignal(
    this.productSelector,
  );
}
~~~

Không nên hiểu rằng hàm `selectProductById('p42')` gọi nhiều lần luôn trả **cùng instance**. Với factory bên trên, mỗi lần gọi `createSelector` đều tạo một selector mới.

### 5.1. Anti-pattern trong getter

~~~ts
// Sai: mỗi lần gọi getter lại tạo selector instance.
get product$() {
  return this.store.select(
    selectProductById('p42'),
  );
}
~~~

Nếu template thường xuyên đánh giá getter và dùng `| async`, bạn có thể tạo selector/Observable mới lặp lại, khiến subscription và memoization kém ổn định.

**Khắc phục:** tạo selector/Observable/Signal **một lần** trong field/constructor, sau đó template chỉ đọc property ấy.

### 5.2. Anti-pattern trong template

~~~html
<!-- Ý tưởng sai nếu method dưới đây tạo selector mới: -->
<p>{{ productFor('p42') | async }}</p>
~~~

Không gọi factory tạo selector mới trong template cho mỗi lần render. Hãy sử dụng property ổn định, hoặc chọn kiến trúc dynamic ID với một `selectEntities` và `computed` như mục 7.

### 5.3. Đừng nhầm tham số selector với cache key HTTP

`selectProductById('p42')` chỉ định **entity nào cần đọc từ Store**. Nếu product `p42` chưa từng được tải, selector có thể trả `undefined`. Việc đã tạo selector theo ID **không tự gửi GET p42** và cũng không đánh dấu dữ liệu ấy đủ mới.

## 6. Memoization của factory không phải cache nhiều ID tự động

~~~ts
const a1 = selectProductById('p1');
const a2 = selectProductById('p2');
const a3 = selectProductById('p1');
~~~

Với factory `createSelector` đơn giản:

- `a1` và `a3` là hai instance khác nhau.
- Cùng ID không bảo đảm cùng memoized result.
- Mỗi instance ghi nhớ các arguments nó đã nhận theo memoizer.
- Các instance không tự thực hiện HTTP.

Nếu màn hình có 10.000 rows và mỗi lần render tạo selector mới, tốn bộ nhớ/CPU không cần thiết. Ngược lại, việc cố giữ một Map selector **vĩnh viễn theo mọi ID từng xuất hiện** cũng có thể gây tăng bộ nhớ.

### 6.1. Registry selector theo key là một tối ưu riêng

~~~ts
import {
  MemoizedSelector,
  createSelector,
} from '@ngrx/store';

type RootState = {
  readonly catalog: {
    readonly entities: Readonly<Record<string, Product>>;
  };
};

const selectEntities = (state: RootState) =>
  state.catalog.entities;

// Một Map giữ lại instance theo ID trong phạm vi module.
const selectorsById = new Map<
  string,
  MemoizedSelector<RootState, Product | undefined>
>();

export function getProductSelector(id: string) {
  let selector = selectorsById.get(id);

  if (!selector) {
    selector = createSelector(
      selectEntities,
      entities => entities[id],
    );
    selectorsById.set(id, selector);
  }

  return selector;
}
~~~

Đây là **cache đối tượng selector**, không phải **cache dữ liệu product**. Một selector có thể vẫn trả `undefined` nếu entity chưa có; nó đọc Store hiện hành mỗi khi consumer gọi với state.

### 6.2. Vì sao registry cũng cần giới hạn vòng đời?

Nếu user tìm một triệu ID duy nhất, Map giữ một triệu selector instances. Mỗi instance có closure và memoized values, dù product tương ứng đã bị loại khỏi Store.

Có thể:

- Tạo selector một lần **theo component** nếu ID chỉ sống cùng component.
- Tạo registry theo **feature service** và clear khi feature destroy.
- Giới hạn Map bằng LRU/capacity hoặc chủ động `delete(id)` khi không còn consumer.
- Đừng dùng module-global Map cho dữ liệu user-specific nếu cần cô lập SSR/user sessions.

Nếu có khả năng selector vẫn được consumer khác sử dụng, không giải phóng tùy tiện. Chính sách giải phóng phải dựa vào **owner và số consumer**, không chỉ việc đang ở trang nào.

### 6.3. Registry là tùy chọn, không phải mặc định

Nếu mỗi tile chỉ đọc một ID và tạo selector một lần trong instance, code đơn giản đã đủ. Registry Map chỉ đáng tạo khi có **đo lường/reuse thực tế**. Đừng thêm một cache để giải quyết sự phức tạp do tạo selector sai nơi; sửa chỗ khởi tạo trước.

## 7. Khi ID đổi liên tục: kết hợp selectSignal và computed

Một component chi tiết sản phẩm có thể được Router tái sử dụng từ `/products/p1` sang `/products/p2`. Nếu giữ selector factory cố định với ID ban đầu, component có thể hiển thị p1 mãi.

Thay vì tạo selector mới theo mọi lần route param đổi, đọc một nguồn entities ổn định:

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
} from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (product(); as item) {
      <h2>{{ item.name }}</h2>
    } @else {
      <p>Chưa có dữ liệu cho ID này.</p>
    }
  `,
})
export class ProductDetailComponent {
  private readonly store = inject(Store);

  readonly productId = input.required<string>();

  // Một selector read bridge ổn định.
  private readonly entities = this.store.selectSignal(
    selectProductEntities,
  );

  readonly product = computed(() =>
    this.entities()[this.productId()],
  );
}
~~~

Ví dụ giả định `selectProductEntities` đã định nghĩa cho feature. `input.required<string>()` là Signal input nhận giá trị từ parent; nếu ID đổi, `computed` đọc ID mới và tra entities hiện hành.

**Cách này không giữ riêng memoized selector instance cho từng ID.** Nó phù hợp với lookup O(1) rất rẻ và param thường thay đổi. Nếu phép tính theo ID nặng, có thể dùng selector factory ổn định hoặc registry giới hạn key.

### 7.1. NgRx và Angular Signals đều có memoization, nhưng khác owner

- `createSelector` memoize kết quả projector dựa trên input selectors của instance.
- `computed` memoize phép tính Signal dựa trên dependencies thực tế được đọc.
- `store.selectSignal` cung cấp read bridge từ NgRx state sang Signal cho component.

Cả ba **không tự quản lý TTL hay GET cache server**.

### 7.2. Một source of truth cho entity

Không tạo WritableSignal `localProduct` khác rồi liên tục sync từ `entities()[id]` nếu component không thực sự cần draft độc lập. Nếu người dùng đang sửa product, hãy gọi bản ấy là **editDraft** và định nghĩa commit/reconcile riêng.

## 8. NgRx selector với nhiều input: tại sao tính lại dù chỉ một field đổi?

~~~ts
export const selectSortedProducts = createSelector(
  selectProductEntities,
  selectSortMode,
  (entities, sortMode) => {
    const items = Object.values(entities);

    return [...items].sort((a, b) =>
      sortMode === 'name'
        ? a.name.localeCompare(b.name)
        : a.id.localeCompare(b.id),
    );
  },
);
~~~

Selector này có hai input: `entities` và `sortMode`. Nếu một trong hai đổi, phép sort có thể chạy lại. Nếu action không liên quan chỉ sửa `notifications` và reducer giữ references cho `entities`/`sortMode`, projector có thể được bỏ qua.

### 8.1. Tránh projector trả object mới khi input không liên quan đổi

~~~ts
// Ít chính xác: input root state thay đổi thường xuyên.
const selectToolbarVm = createSelector(
  selectAppState,
  state => ({
    count: state.catalog.ids.length,
    dark: state.theme.dark,
  }),
);
~~~

Nếu root state đổi vì HTTP khác, projector vẫn có thể tạo object mới, khiến `store.select`/`selectSignal` thấy reference khác. Tách input selectors:

~~~ts
const selectToolbarVm = createSelector(
  selectCatalogIds,
  selectIsDark,
  (ids, dark) => ({
    count: ids.length,
    dark,
  }),
);
~~~

Projector giờ có cơ hội chỉ chạy lại khi ids hoặc dark đổi. Nếu output là object mới sau lần thay đổi có ý nghĩa, đó có thể là hành vi đúng.

### 8.2. Clone không cần thiết cũng gây recomputation

~~~ts
// Reducer không nên clone entities cho action không liên quan:
return {
  ...state,
  entities: { ...state.entities },
  unrelatedFlag: true,
};
~~~

Dù nội dung entities không thay đổi, clone tạo reference mới. Selector có thể phải chạy lại; nếu list lớn, CPU bị lãng phí.

Sửa reducer để chỉ clone nhánh thật sự bị thay:

~~~ts
return {
  ...state,
  unrelatedFlag: true,
};
~~~

### 8.3. Cẩn trọng với mutable state

Nếu mutate entity:

~~~ts
state.entities['p1'].name = 'Tên mới';
return state;
~~~

selector có thể không thấy input reference mới và trả memoized object cũ. Vi phạm immutable state không thể được sửa bằng cách “gọi lại selector nhiều lần”. Giữ immutable reducer là điều kiện nền tảng.

## 9. `shareReplay` khác cả hai loại cache trên

RxJS thường dùng:

~~~ts
const response$ = http.get<Product[]>('/api/catalog').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
);
~~~

`shareReplay` có thể chia sẻ **một subscription upstream** giữa các subscriber đang dùng **cùng một Observable instance** và replay emission đã nhận. Nhưng nó không tự có:

- Key cho `q=angular` so với `q=rxjs`.
- TTL theo cache policy.
- Quy tắc invalidate khi sản phẩm đổi giá.
- Phân biệt user A/user B.
- Revalidation/refresh.
- Lưu bền qua reload.

Nếu mỗi lần gọi service lại tạo `http.get(...).pipe(shareReplay(...))`, đó vẫn là **nhiều Observable instances**; không đương nhiên deduplicate tất cả HTTP.

### 9.1. Một bảng phân biệt ba công cụ

| Công cụ | Giữ gì? | Phạm vi mặc định | Dễ nhầm |
| --- | --- | --- | --- |
| `createSelector` | Kết quả phép tính thuần | Selector instance | Tưởng đã cache dữ liệu API |
| `computed` | Giá trị dẫn xuất từ Signals | Computed Signal instance | Tưởng có TTL hoặc HTTP cache |
| `shareReplay` | Emission của một Observable | Observable instance/lifetime | Tưởng tự dedup mọi URL/query |
| Business query cache | Payload + status + metadata theo key | Store/service/cache owner | Cần tự thiết kế invalidation, freshness |

`shareReplay` có thể là một thành phần **bên trong** query cache service, nhưng bản thân operator chưa đủ để định nghĩa một business cache an toàn.

## 10. Cache nghiệp vụ cần key, trạng thái và thời gian

Giả sử API:

~~~http
GET /api/catalog?q=angular&category=books&page=1&pageSize=20&sort=name
~~~

Nếu chỉ cache theo `q='angular'`, request cho category `software` có thể dùng nhầm dữ liệu `books`. Nếu cache chỉ theo URL mà bỏ **user scope** khi endpoint có personalization, có thể lộ dữ liệu của phiên trước.

Một cache entry cần ít nhất trả lời:

- Dữ liệu gắn với **query key nào**?
- Đã từng tải chưa?
- Có request **đang chạy** cho key đó không?
- Thành công hay lỗi?
- Nếu thành công, lấy lúc nào?
- Được coi là fresh trong bao lâu?
- Khi nào bị invalidate hoặc xóa?
- Người dùng/tenant nào có quyền đọc dữ liệu?

### 10.1. Trạng thái của một query key

~~~ts
type QueryEntry =
  | {
      kind: 'loading';
      requestId: number;
      staleIds: readonly string[];
    }
  | {
      kind: 'ready';
      ids: readonly string[];
      fetchedAt: number;
    }
  | {
      kind: 'error';
      message: string;
      staleIds: readonly string[];
    };
~~~

Nếu không có entry cho key → **chưa từng tải** hoặc đã bị invalidate. `ready` với `ids: []` nghĩa là **HTTP thành công và kết quả rỗng**; không được coi là cache miss chỉ vì danh sách có 0 phần tử.

### 10.2. Cần query status tách khỏi entity data

Một cache có thể giữ:

~~~ts
interface CatalogState {
  readonly entities: Readonly<Record<string, Product>>;
  readonly queries: Readonly<Record<string, QueryEntry>>;
}
~~~

- `entities` chứa bản product mới nhất biết được theo ID.
- `queries[key]` chứa danh sách IDs theo truy vấn và metadata cache.
- Selector ghép IDs và entities để render.

Nếu entity `p1` đổi tên, một selector ghép lại có thể hiển thị tên mới ngay cả khi `queries[key].ids` chưa đổi. Đây là **tái tính dữ liệu dẫn xuất từ state mới**, không phải gửi lại GET.

### 10.3. Entity store không thay query cache

Có mọi product entities của trang 1 **không chứng minh** trang 2 của cùng query đã được tải. Danh sách IDs theo key là một thông tin nghiệp vụ khác với dictionary entity.

Ngược lại, query cache chứa IDs cũ nhưng entity đã bị xóa hoặc user scope đổi cũng không bảo đảm view đúng; cần invalidation/normalization có chủ đích.

## 11. Chuẩn hóa query key để không va chạm

Định nghĩa một input có đủ tham số:

~~~ts
export type Category = 'all' | 'books' | 'software';
export type SortMode = 'relevance' | 'name';

export interface CatalogQuery {
  readonly viewerScope: string;
  readonly term: string;
  readonly category: Category;
  readonly page: number;
  readonly pageSize: number;
  readonly sort: SortMode;
}

function positiveInteger(
  value: number,
  fallback: number,
  maximum: number,
): number {
  if (!Number.isFinite(value)) {
    return fallback;
  }

  return Math.min(maximum, Math.max(1, Math.trunc(value)));
}

export function normalizeCatalogQuery(
  query: CatalogQuery,
): CatalogQuery {
  return {
    viewerScope: query.viewerScope,
    term: query.term
      .trim()
      .replace(/\s+/g, ' ')
      .toLocaleLowerCase('vi-VN'),
    category: query.category,
    page: positiveInteger(query.page, 1, 1_000_000),
    pageSize: positiveInteger(query.pageSize, 20, 100),
    sort: query.sort,
  };
}

export function catalogKey(query: CatalogQuery): string {
  const q = normalizeCatalogQuery(query);

  return JSON.stringify([
    q.viewerScope,
    q.term,
    q.category,
    q.page,
    q.pageSize,
    q.sort,
  ]);
}
~~~

`JSON.stringify` một **tuple có thứ tự cố định** tránh va chạm kiểu nối chuỗi `term + ':' + category` khi giá trị có dấu `:`. Đừng dùng cách “serialize object tùy ý” rồi giả định mọi property order và domain đều được kiểm soát.

`positiveInteger` chuẩn hóa số trang/kích thước trang về số nguyên hữu hạn trong giới hạn minh họa, tránh trường hợp `NaN`/`Infinity` bị `JSON.stringify` chuyển thành `null` và tạo khóa mơ hồ. Giới hạn thực tế phải theo hợp đồng API/backend; không mặc định mọi API đều hỗ trợ một triệu trang.

### 11.1. Chuẩn hóa là một phần hợp đồng API

`' Angular '` và `'angular'` có thể là cùng query nếu backend không phân biệt khoảng trắng/chữ hoa. Nếu backend phân biệt hoa/thường hoặc dấu tiếng Việt, normalization phải phù hợp. Không tự loại dấu để tăng hit rate nhưng làm thay đổi ý nghĩa tìm kiếm.

### 11.2. Viewer scope không phải secret

`viewerScope` minh họa phân vùng cache cho user/tenant/session. **Không nhét access token hoặc mật khẩu** vào query key vì key có thể xuất hiện trong log/DevTools. Lấy scope từ thông tin phiên không nhạy cảm và **xóa cache khi logout/chuyển danh tính**, hoặc cô lập hoàn toàn instance cache.

### 11.3. Key còn thiếu những gì?

Tùy API, có thể cần thêm locale, tiền tệ, quyền truy cập, feature flags, API version, bộ lọc kho hàng, inventory region... Nếu payload thay đổi theo tham số mà key không bao gồm, bạn có nguy cơ dùng nhầm dữ liệu.

**Không có khóa cache phổ quát.** Key là một phần của hợp đồng trả dữ liệu.


## 12. Fresh, stale, in-flight và invalidation là chính sách nghiệp vụ

Một cache entry `ready` không nhất thiết luôn được dùng lại. Nếu API trả dữ liệu thay đổi liên tục, một kết quả lấy từ 10 phút trước có thể không còn phù hợp.

Giả sử chính sách demo: **TTL = 30.000 ms** (30 giây) tính từ thời điểm **nhận response thành công**.

~~~ts
export const CATALOG_TTL_MS = 30_000;

export function shouldFetchCatalog(
  entry: QueryEntry | undefined,
  now: number,
  ttlMs = CATALOG_TTL_MS,
): boolean {
  if (!entry) {
    return true; // Chưa tải hoặc vừa invalidate.
  }

  if (entry.kind === 'loading') {
    return false; // Đang có HTTP cho key này.
  }

  if (entry.kind === 'error') {
    return true; // Cho phép user chủ động retry.
  }

  // Entry ready: đồng hồ lùi hoặc đã hết TTL đều revalidate.
  return (
    now < entry.fetchedAt ||
    now - entry.fetchedAt >= ttlMs
  );
}
~~~

**Điều không nên làm:** gọi `Date.now()` trong projector và mong selector tự cập nhật sau 30 giây. `shouldFetchCatalog` chạy **khi có yêu cầu đảm bảo dữ liệu** (`ensureLoaded`/refresh), sử dụng thời gian được lấy từ nguồn clock có thể kiểm thử.

### 12.1. Bảng quyết định rõ ràng

| Entry của key K | `ensureLoaded(K)` | Lý do |
| --- | --- | --- |
| Không tồn tại | Gửi GET | Cache miss |
| `loading(requestId=7)` | Không gửi GET thứ hai | In-flight deduplication |
| `ready(ids=[], fetchedAt mới)` | Không gửi GET | Kết quả rỗng vẫn là hit |
| `ready(ids=[...], còn TTL)` | Không gửi GET | Fresh cache hit |
| `ready(..., quá TTL)` | Gửi GET | Revalidation |
| `error` | Cho phép GET khi user yêu cầu retry | Error không phải kết quả thành công |
| Đã `invalidated` | Gửi GET | Bản index không còn tin cậy |
| Người dùng đổi viewer scope | Dùng key khác hoặc clear | Không được dùng nhầm dữ liệu của phiên khác |

TTL là **giả định của bài tập**, không phải số mặc định của NgRx. Dữ liệu tồn kho, giá bán, quyền truy cập và báo cáo có thể có chính sách rất khác nhau.

### 12.2. Revalidate không nhất thiết xóa dữ liệu cũ khỏi UI

Khi `ready(K)` hết TTL và bắt đầu request mới, ta có thể giữ `staleIds` để hiển thị kết quả trước kèm nhãn “Đang làm mới”. Một số màn hình lại muốn ẩn dữ liệu cũ để tránh hiểu nhầm. Đó là **quyết định UX riêng**, không thuộc memoization.

### 12.3. “Error rồi retry” không phải vòng tự động vô hạn

Hàm `shouldFetchCatalog` cho phép retry khi có **lời gọi ensureLoaded mới**. Nó không tự phát event retry sau mỗi error. Auto-retry nếu cần phải có giới hạn, backoff và chính sách rate limit, đặc biệt với API đắt đỏ.

## 13. Mã mẫu: Product và CatalogState dùng chung

Để có ví dụ end-to-end, giả định API trả danh sách Product theo query. Store giữ entities và query index theo key.

~~~ts
// catalog.models.ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly category: 'books' | 'software';
}

export type Category = 'all' | 'books' | 'software';
export type SortMode = 'relevance' | 'name';

export interface CatalogQuery {
  readonly viewerScope: string;
  readonly term: string;
  readonly category: Category;
  readonly page: number;
  readonly pageSize: number;
  readonly sort: SortMode;
}

export type QueryEntry =
  | {
      kind: 'loading';
      requestId: number;
      staleIds: readonly string[];
    }
  | {
      kind: 'ready';
      ids: readonly string[];
      fetchedAt: number;
    }
  | {
      kind: 'error';
      message: string;
      staleIds: readonly string[];
    };

export interface CatalogState {
  readonly entities: Readonly<Record<string, Product>>;
  readonly queries: Readonly<Record<string, QueryEntry>>;
}

export const initialCatalogState: CatalogState = {
  entities: {},
  queries: {},
};
~~~

Ở bước học này `CatalogQuery`/`catalogKey` và `shouldFetchCatalog` đã được trình bày trước; khi tổ chức code thật, đưa chúng vào các file model/util tương ứng và import, không định nghĩa lại kiểu hai lần trong cùng file.

### 13.1. Entity state và query state khác nhau

~~~text
entities:
  p1: {id:"p1", name:"Angular căn bản", category:"books"}
  p2: {id:"p2", name:"RxJS nâng cao", category:"software"}

queries:
  key(q="angular", page=1):
    {kind:"ready", ids:["p1"], fetchedAt:...}
  key(q="rxjs", page=1):
    {kind:"ready", ids:["p2"], fetchedAt:...}
~~~

Một entity có thể xuất hiện trong nhiều query indexes. Khi cập nhật entity `p1`, các selector ghép IDs với entities có thể hiển thị phiên bản mới mà không cần copy Product sang mọi query entry.

**Lưu ý:** entity cache vẫn có vòng đời riêng; nếu xóa entity `p1` khỏi dictionary mà một query index còn `ids:['p1']`, view phải xử lý thiếu entity và policy invalidation phải được xác định.

## 14. Actions: phân biệt requested, succeeded, failed và invalidated

~~~ts
// catalog.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import {
  CatalogQuery,
  Product,
} from './catalog.models';

export const CatalogActions = createActionGroup({
  source: 'Catalog Query Cache',
  events: {
    'Load Started': props<{
      key: string;
      query: CatalogQuery;
      requestId: number;
    }>(),
    'Load Succeeded': props<{
      key: string;
      requestId: number;
      items: readonly Product[];
      fetchedAt: number;
    }>(),
    'Load Failed': props<{
      key: string;
      requestId: number;
      message: string;
    }>(),
    'Invalidated': props<{ key: string }>(),
    'Cleared': emptyProps(),
  },
});
~~~

Tại sao có `key` và `requestId`?

- **`key`:** biểu diễn một truy vấn nghiệp vụ, dùng để tìm cache entry.
- **`requestId`:** biểu diễn **một lượt tải** cho key đó, giúp bỏ qua kết quả đến muộn khi request mới đã thay thế.
- **`fetchedAt`:** thời điểm response được xác nhận thành công; TTL dựa trên nó.
- **`query`:** input đã chuẩn hóa để API thực hiện GET; lưu trong action thay vì đọc draft UI trong Effect.

Một key có thể có nhiều request IDs ở các thời điểm khác nhau. **Key và request ID không phải cùng khái niệm.**

### 14.1. Đừng lấy timestamp trong reducer

Reducer phải là hàm thuần. Hãy tạo `fetchedAt` trong Effect hoặc command handler có clock rõ ràng, rồi chuyển qua action. Nhờ đó replay action/test reducer luôn cho cùng kết quả với cùng payload.

### 14.2. Invalidation không nhất thiết xóa toàn bộ entities

`Invalidated({key})` trong ví dụ loại **query entry**. Nó không tự xóa mọi Product trong `entities`, vì một Product có thể được query khác dùng.

Nếu logout/chuyển user, `Cleared()` sẽ xóa cả entities và query entries trong demo để tránh dữ liệu phiên trước còn lại. Các hệ thống đa tenant nên cô lập state chặt hơn và xử lý quyền truy cập phía server.

## 15. Reducer bất biến bảo vệ request ID

Đoạn reducer sau có thể nằm trong `catalog.reducer.ts`. Nó không HTTP và không phụ thuộc đồng hồ.

~~~ts
// catalog.reducer.ts
import {
  createReducer,
  on,
} from '@ngrx/store';
import { CatalogActions } from './catalog.actions';
import {
  CatalogState,
  Product,
  QueryEntry,
  initialCatalogState,
} from './catalog.models';

function previousIds(
  entry: QueryEntry | undefined,
): readonly string[] {
  if (!entry) return [];

  if (entry.kind === 'ready') {
    return entry.ids;
  }

  return entry.staleIds;
}

export const catalogReducer = createReducer(
  initialCatalogState,

  on(CatalogActions.loadStarted, (
    state,
    { key, requestId },
  ): CatalogState => {
    const staleIds = previousIds(state.queries[key]);

    return {
      ...state,
      queries: {
        ...state.queries,
        [key]: {
          kind: 'loading',
          requestId,
          staleIds,
        },
      },
    };
  }),

  on(CatalogActions.loadSucceeded, (
    state,
    { key, requestId, items, fetchedAt },
  ): CatalogState => {
    const active = state.queries[key];

    if (
      active?.kind !== 'loading' ||
      active.requestId !== requestId
    ) {
      return state; // Không nhận kết quả cũ.
    }

    const entities: Record<string, Product> = {
      ...state.entities,
    };

    for (const item of items) {
      entities[item.id] = item;
    }

    return {
      ...state,
      entities,
      queries: {
        ...state.queries,
        [key]: {
          kind: 'ready',
          ids: items.map(item => item.id),
          fetchedAt,
        },
      },
    };
  }),

  on(CatalogActions.loadFailed, (
    state,
    { key, requestId, message },
  ): CatalogState => {
    const active = state.queries[key];

    if (
      active?.kind !== 'loading' ||
      active.requestId !== requestId
    ) {
      return state;
    }

    return {
      ...state,
      queries: {
        ...state.queries,
        [key]: {
          kind: 'error',
          message,
          staleIds: active.staleIds,
        },
      },
    };
  }),

  on(CatalogActions.invalidated, (
    state,
    { key },
  ): CatalogState => {
    if (!state.queries[key]) {
      return state;
    }

    const { [key]: removed, ...remaining } = state.queries;

    return {
      ...state,
      queries: remaining,
    };
  }),

  on(CatalogActions.cleared, (): CatalogState =>
    initialCatalogState,
  ),
);
~~~

### 15.1. Sự kiện của request cũ bị loại ở reducer

~~~text
Load Started K / requestId=11
Load Started K / requestId=12
Load Succeeded K / requestId=11   -> BỎ QUA
Load Succeeded K / requestId=12   -> ÁP DỤNG
~~~

Reducer check `active.requestId` bảo vệ state trong trường hợp response cũ tới sau. Nó **không tự hủy HTTP của request 11**: đó là trách nhiệm Effect/request orchestration.

### 15.2. Invalidate trong lúc HTTP còn chạy

~~~text
Load Started K / requestId=18
Invalidated K        -> Xóa entry K
Load Succeeded K / 18
  active = undefined -> BỎ QUA
~~~

Như vậy kết quả sau invalidation không đưa cache K trở lại tình trạng ready ngoài ý muốn. Nhưng request HTTP có thể vẫn chạy lãng phí; nếu ứng dụng cần hủy mạng ngay, phải thêm **cancellation policy trong Effect** (xem mục 19).

### 15.3. Không dựa vào mảng `ids` để biết đã fetch chưa

~~~ts
// Sai: [] có thể là response thành công rỗng.
if (entry?.kind === 'ready' && entry.ids.length > 0) {
  return 'cache hit';
}
~~~

Cache hit dựa vào **status + TTL + key**, không phải số kết quả. Một trang tìm kiếm “không có sản phẩm” vẫn là kết quả hợp lệ có thể cache trong khoảng thời gian phù hợp.

### 15.4. Vấn đề stale entity khi nhiều query dùng chung

Reducer ghi `entities[item.id] = item` từ response mới nhất **theo thứ tự response nhận được**, không nhất thiết theo version của từng entity. Nếu hai query GET trả cùng Product với dữ liệu phiên bản khác nhau và response cũ đến sau, entity có thể bị ghi lùi.

Đối với dữ liệu có cập nhật chồng lấn mạnh, cần **version/updatedAt từ server**, kiểm tra trong reducer, hoặc policy query/request hợp đồng. Request ID chỉ bảo vệ **theo query key**, không đảm bảo thứ tự cập nhật entity xuyên mọi key.

## 16. Selectors đọc cache; chúng không quyết định cache hit

Khi state đã có, selector chỉ cần lấy dữ liệu và tạo view-model phù hợp.

~~~ts
// catalog.selectors.ts
import {
  createFeature,
  createSelector,
} from '@ngrx/store';
import { catalogReducer } from './catalog.reducer';
import {
  CatalogState,
  Product,
  QueryEntry,
} from './catalog.models';

export const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer,
});

export const selectCatalogEntities =
  catalogFeature.selectEntities;

export const selectCatalogQueries =
  catalogFeature.selectQueries;

export const selectQueryEntry = (key: string) =>
  createSelector(
    selectCatalogQueries,
    queries => queries[key],
  );

export type QueryVm =
  | { kind: 'idle' }
  | {
      kind: 'loading';
      staleItems: readonly Product[];
    }
  | {
      kind: 'ready';
      items: readonly Product[];
      fetchedAt: number;
    }
  | { kind: 'empty'; fetchedAt: number }
  | {
      kind: 'inconsistent';
      missingIds: readonly string[];
    }
  | {
      kind: 'error';
      message: string;
      staleItems: readonly Product[];
    };

function resolveProducts(
  ids: readonly string[],
  entities: Readonly<Record<string, Product>>,
): readonly Product[] {
  return ids
    .map(id => entities[id])
    .filter((item): item is Product => item !== undefined);
}

export function buildQueryVm(
  entry: QueryEntry | undefined,
  entities: Readonly<Record<string, Product>>,
): QueryVm {
  if (!entry) {
    return { kind: 'idle' };
  }

  switch (entry.kind) {
    case 'loading':
      return {
        kind: 'loading',
        staleItems: resolveProducts(entry.staleIds, entities),
      };

    case 'ready': {
      if (entry.ids.length === 0) {
        return { kind: 'empty', fetchedAt: entry.fetchedAt };
      }

      const missingIds = entry.ids.filter(
        id => entities[id] === undefined,
      );

      if (missingIds.length > 0) {
        return { kind: 'inconsistent', missingIds };
      }

      return {
        kind: 'ready',
        items: resolveProducts(entry.ids, entities),
        fetchedAt: entry.fetchedAt,
      };
    }

    case 'error':
      return {
        kind: 'error',
        message: entry.message,
        staleItems: resolveProducts(entry.staleIds, entities),
      };
  }
}

export const selectQueryVm = (key: string) =>
  createSelector(
    selectQueryEntry(key),
    selectCatalogEntities,
    (entry, entities) => buildQueryVm(entry, entities),
  );
~~~

### 16.1. Vì sao dùng `selectQueryEntry(key)` làm input?

Nếu `selectQueryVm(K1)` trực tiếp nhận cả `queries` object, bất kỳ entry K2 nào đổi cũng làm object `queries` có reference mới, khiến projector K1 có thể chạy lại.

Tách input:

~~~ts
selectQueryEntry(K1) -> state.queries[K1]
~~~

giúp projector của `selectQueryVm(K1)` nhận cùng **entry reference** nếu chỉ K2 đổi. Dù parent `queries` object có đổi, input selector K1 có thể trả cùng entry và downstream memoization có cơ hội bỏ qua phép ghép.

### 16.2. Nhưng entities đổi thì K1 có thể vẫn tính lại

`selectQueryVm(K1)` còn nhận `entities`. Khi một Product được cập nhật, `entities` có reference mới, nên projector K1 có thể chạy lại.

Đó là hành vi đúng về tính nhất quán: Product trong query K1 có thể cần hiển thị thuộc tính mới. **Bỏ qua projector bằng mọi giá không phải mục tiêu**; mục tiêu là không tính lại khi input cần thiết không thay đổi.

### 16.3. Mất entity không biến một cache ready thành HTTP request

`buildQueryVm` tách `ready(ids=[])` khỏi `inconsistent(missingIds)` khi query index tham chiếu entity bị thiếu. Nó chỉ trả view-model, **không tự gửi GET**; tầng facade/command phải có policy invalidation/reload khi người dùng yêu cầu khắc phục.

### 16.4. Mỗi lần gọi `selectQueryVm(key)` vẫn tạo selector mới

Factory hữu ích khi component tạo **một lần** cho một key ổn định. Nếu key thay đổi liên tục, dùng một tập input Signals ổn định và `computed` (mục 20), hoặc registry giới hạn vòng đời; tránh tạo factory trong getter/template.

## 17. Cache gate: một facade xử lý ensureLoaded

Đến đây reducer và selector vẫn **chưa ngăn HTTP request**. Ta cần một command API để quyết định khi nào bắt đầu GET.

~~~ts
// catalog-clock.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CatalogClock {
  now(): number {
    return Date.now();
  }
}
~~~

Clock được inject cho phép test TTL bằng một giá trị thời gian ảo, không phải sleep 30 giây.

~~~ts
// catalog-cache.facade.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogActions } from './catalog.actions';
import { CatalogClock } from './catalog-clock';
import {
  CatalogQuery,
} from './catalog.models';
import {
  selectCatalogQueries,
} from './catalog.selectors';
import {
  catalogKey,
  normalizeCatalogQuery,
} from './catalog-query';
import {
  shouldFetchCatalog,
} from './catalog-cache-policy';

@Injectable({ providedIn: 'root' })
export class CatalogCacheFacade {
  private readonly store = inject(Store);
  private readonly clock = inject(CatalogClock);

  private sequence = 0;

  private readonly entries = this.store.selectSignal(
    selectCatalogQueries,
  );

  ensureLoaded(
    rawQuery: CatalogQuery,
    forceRefresh = false,
  ): boolean {
    const query = normalizeCatalogQuery(rawQuery);
    const key = catalogKey(query);
    const entry = this.entries()[key];

    // Demo: một request cho key tại một thời điểm.
    if (entry?.kind === 'loading') {
      return false;
    }

    if (
      !forceRefresh &&
      !shouldFetchCatalog(entry, this.clock.now())
    ) {
      return false;
    }

    this.store.dispatch(CatalogActions.loadStarted({
      key,
      query,
      requestId: ++this.sequence,
    }));

    return true;
  }

  invalidate(rawQuery: CatalogQuery): void {
    const key = catalogKey(rawQuery);

    this.store.dispatch(
      CatalogActions.invalidated({ key }),
    );
  }

  clearForSessionChange(): void {
    this.store.dispatch(
      CatalogActions.cleared(),
    );
  }
}
~~~

### 17.1. Đâu là business cache gate?

Chính đoạn kiểm tra:

~~~ts
if (entry?.kind === 'loading') return false;

if (
  !forceRefresh &&
  !shouldFetchCatalog(entry, this.clock.now())
) {
  return false;
}
~~~

mới quyết định **không dispatch action tạo HTTP** trong các trường hợp cache hit hoặc đang có request cùng key. Selector `selectCatalogQueries` chỉ cung cấp state để facade đọc; bản thân selector không chặn API.

### 17.2. Vì sao facade là root trong ví dụ?

Demo cần cache chia sẻ giữa những route/component, nên một facade root có sequence tăng ổn định trong cùng app client. Trong hệ thống thật có thể cung cấp theo feature/environment injector. Nếu có **nhiều facade instances phát request IDs cho cùng một key**, sequence độc lập có thể trùng; cần một owner duy nhất hoặc sử dụng ID duy nhất theo phạm vi phù hợp.

### 17.3. Force refresh khác với cache miss

`forceRefresh=true` cho phép tải lại dù entry `ready` còn TTL. Tuy nhiên demo **vẫn từ chối** nếu key đang `loading`. Đây là policy *single-flight*: nhiều lần bấm refresh liên tiếp trong lúc pending không tạo nhiều HTTP.

Nếu nghiệp vụ yêu cầu refresh mới phải **thay thế request đang chạy**, cần hành vi khác (cancel theo key và request ID mới). Không sửa một boolean rồi kỳ vọng `mergeMap` tự hủy tác vụ.

### 17.4. Facade gate có thể bị bypass

Nếu một component khác được phép trực tiếp dispatch `CatalogActions.loadStarted`, nó có thể tạo HTTP dù cache còn fresh. Trong codebase thật, quy ước hoặc API quyền truy cập phải bảo đảm **mọi yêu cầu tải theo cache policy đi qua một owner**; nếu cần mạnh hơn, đặt dedup/guard trong Effect hoặc một cache service tập trung.

**Store không có “magic” tự chặn duplicate action.**

## 18. Effect: HTTP thực sự được gửi ở đây

~~~ts
// catalog.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import {
  CatalogQuery,
  Product,
} from './catalog.models';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: CatalogQuery) {
    return this.http.get<readonly Product[]>(
      '/api/catalog',
      {
        params: {
          q: query.term,
          category: query.category,
          page: query.page,
          pageSize: query.pageSize,
          sort: query.sort,
        },
      },
    );
  }
}
~~~

`viewerScope` có trong **cache key** để tách phiên, không gửi như một “chứng chỉ truy cập”. Auth thật phải theo session/cookie/token chính thức, server xác thực quyền. Không tin một query param tự xưng là user ID.

~~~ts
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  map,
  mergeMap,
  of,
} from 'rxjs';
import { CatalogActions } from './catalog.actions';
import { CatalogApi } from './catalog.api';
import { CatalogClock } from './catalog-clock';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);
  private readonly clock = inject(CatalogClock);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.loadStarted),

      // Cho phép GET của các key độc lập chạy đồng thời.
      mergeMap(({ key, query, requestId }) =>
        this.api.search(query).pipe(
          map(items =>
            CatalogActions.loadSucceeded({
              key,
              requestId,
              items,
              fetchedAt: this.clock.now(),
            }),
          ),
          catchError(() => of(
            CatalogActions.loadFailed({
              key,
              requestId,
              message: 'Không tải được danh mục.',
            }),
          )),
        ),
      ),
    ),
  );
}
~~~

**Điểm quan trọng:** `mergeMap` cho phép tải K1 và K2 song song để mỗi key có cache entry riêng. Nếu dùng một `switchMap` trên **toàn stream `loadStarted`**, request K2 có thể hủy GET K1 dù hai key hoàn toàn độc lập. Nếu dùng `exhaustMap` toàn cục, GET K2 có thể bị bỏ khi K1 đang tải.

### 18.1. Dedupe cùng key ở đâu?

Ví dụ dùng facade `ensureLoaded` để chặn dispatch thứ hai cho key đang `loading`; reducer cập nhật state **đồng bộ** khi action được dispatch, nên lần gọi `ensureLoaded` kế tiếp thấy entry loading.

Nhưng `mergeMap` **không tự deduplicate theo key**. Nếu ai đó bypass facade và dispatch hai `loadStarted` cho cùng K, cả hai HTTP vẫn có thể chạy. Guard `requestId` ở reducer chỉ ngăn response cũ ghi đè, **không tiết kiệm network**.

Có thể nâng cấp bằng một **Map in-flight requests theo key** hoặc điều phối per-key trong Effect, cùng quy tắc cleanup/eviction. Đừng dùng một `shareReplay` toàn cục không có key.

### 18.2. Error không kết thúc Effect

`catchError` ở **HTTP inner** chuyển lỗi thành action `loadFailed`. Nếu lỗi đầu làm outer Actions stream complete, lần retry sau sẽ không được xử lý. Viết test “GET K lỗi → user retry K → GET mới thành công”.

### 18.3. Các kết quả có thể tới không theo thứ tự bắt đầu

GET K2 có thể hoàn tất trước K1. Đó là hành vi bình thường khi cache nhiều key. Reducer lưu theo `key`, còn component lấy đúng key hiện hành. Đừng dùng một `currentResults` global chứa kết quả của “request vừa hoàn tất”, vì K1 về muộn có thể đè UI đang xem K2.

## 19. Invalidation, hủy request và vòng đời cache

Một mutation thay đổi giá/sản phẩm có thể khiến query `category=books` không còn hợp lệ. Những nguồn invalidation thường gặp:

- Tạo/xóa sản phẩm.
- Cập nhật thuộc tính ảnh hưởng filter/sort/pagination.
- Logout/đổi user/tenant.
- Thay đổi quyền truy cập dữ liệu.
- Backend gửi tín hiệu cập nhật phiên bản dữ liệu.
- TTL hết hạn và có người dùng yêu cầu refresh.

Một action invalidation trong reducer **xóa entry cache**. Nó không tự hủy HTTP in-flight. Để hủy GET cho key khi bị invalidate, có thể dùng `takeUntil` trong inner Effect:

~~~ts
import {
  filter,
  takeUntil,
} from 'rxjs';

const cancelThisKey$ = this.actions$.pipe(
  ofType(CatalogActions.invalidated),
  filter(event => event.key === key),
);

// Bên trong mergeMap của Effect:
return this.api.search(query).pipe(
  map(items => CatalogActions.loadSucceeded({
    key,
    requestId,
    items,
    fetchedAt: this.clock.now(),
  })),
  catchError(() => of(
    CatalogActions.loadFailed({
      key,
      requestId,
      message: 'Không tải được.',
    }),
  )),
  takeUntil(cancelThisKey$),
);
~~~

Đoạn trên minh họa **cơ chế cancel riêng theo key**, giả định các biến `key/query/requestId` đang ở scope của `mergeMap`. Nếu logout phát `Cleared`, cần đưa cả event logout/clear vào cancellation policy; **ví dụ rút gọn này chỉ hủy khi `Invalidated(key)`**.

### 19.1. Hủy client không phải rollback server

Unsubscribe HTTP GET có thể dừng xử lý phía client; backend có thể đã nhận request. Với command ghi POST/PUT/DELETE, chọn concurrency/idempotency theo hợp đồng nghiệp vụ, không mặc định hủy và coi như chưa xử lý.

### 19.2. Invalidate mọi key liên quan có thể phức tạp

Khi một Product đổi category, nhiều query keys chịu ảnh hưởng. Nếu không biết chính xác, có thể invalidate cả vùng catalog cache theo policy. Nếu biết quan hệ key-entity, có thể invalidate có chọn lọc.

**Memoization selector không có thông tin nào tự giải quyết invalidation này.** Selector chỉ tính trên state hiện có.

### 19.3. Eviction cần khác invalidation

- **Invalidation:** dữ liệu không còn được tin cậy; cần fetch lại theo policy.
- **Eviction:** giải phóng bộ nhớ theo capacity/LRU/lifetime.
- **Logout clear:** xóa dữ liệu phiên/identity.
- **TTL expiry:** dữ liệu có thể vẫn trong memory nhưng **không còn fresh**.

Một cache entry đã stale không tự biến mất khỏi Store nếu không có logic xóa. TTL chỉ thay quyết định **có nên revalidate**, không tạo GC tự động.

## 20. Component dùng cache với Signals nhưng không tạo selector mỗi render

Với query hiện hành thay đổi, một component có thể giữ **hai read Signals ổn định** từ Store rồi dùng `computed` lấy đúng entry.

~~~ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { CatalogCacheFacade } from './catalog-cache.facade';
import {
  buildQueryVm,
  selectCatalogEntities,
  selectCatalogQueries,
} from './catalog.selectors';
import {
  CatalogQuery,
} from './catalog.models';
import { catalogKey } from './catalog-query';

@Component({
  selector: 'app-catalog-cached',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="load()">Tải danh mục</button>
    <button type="button" (click)="refresh()">Làm mới</button>
    <button type="button" (click)="showSecondPage()">
      Trang 2
    </button>

    @if (vm(); as view) {
      @switch (view.kind) {
        @case ('idle') {
          <p>Chưa tải dữ liệu cho truy vấn này.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải...</p>
          @if (view.staleItems.length) {
            <p>Đang hiển thị dữ liệu cũ.</p>
          }
        }
        @case ('empty') {
          <p>Không có kết quả.</p>
        }
        @case ('inconsistent') {
          <p role="alert">
            Dữ liệu cache chưa đồng bộ. Hãy làm mới.
          </p>
        }
        @case ('ready') {
          <ul>
            @for (item of view.items; track item.id) {
              <li>{{ item.name }}</li>
            }
          </ul>
        }
        @case ('error') {
          <p role="alert">{{ view.message }}</p>
        }
      }
    }
  `,
})
export class CachedCatalogComponent {
  private readonly store = inject(Store);
  private readonly cache = inject(CatalogCacheFacade);

  readonly query = signal<CatalogQuery>({
    viewerScope: 'public',
    term: 'angular',
    category: 'all',
    page: 1,
    pageSize: 20,
    sort: 'relevance',
  });

  // Hai selectors được tạo/bridge đúng một lần.
  private readonly entries = this.store.selectSignal(
    selectCatalogQueries,
  );

  private readonly entities = this.store.selectSignal(
    selectCatalogEntities,
  );

  readonly currentKey = computed(() =>
    catalogKey(this.query()),
  );

  readonly vm = computed(() =>
    buildQueryVm(
      this.entries()[this.currentKey()],
      this.entities(),
    ),
  );

  load(): void {
    this.cache.ensureLoaded(this.query());
  }

  refresh(): void {
    this.cache.ensureLoaded(this.query(), true);
  }

  showSecondPage(): void {
    this.query.update(q => ({
      ...q,
      page: 2,
    }));

    this.load();
  }
}
~~~

### 20.1. Đây là sự kết hợp hợp lệ của Signals và NgRx

- **NgRx Store** giữ dữ liệu cache business đã được nhiều nơi chia sẻ.
- **`selectSignal`** cung cấp state đọc từ Store.
- **`query` Signal** là **trạng thái lựa chọn màn hình hiện tại**, không phải bản sao writable của cache.
- **`computed(vm)`** tạo view-model từ query key hiện tại và Store.
- **Facade** quyết định có GET hay dùng cache, không dựa vào projector.

Tạo một read bridge theo component không có nghĩa copy dữ liệu vào một WritableSignal. Component không được tự sửa `entities` hoặc `queries`.

### 20.2. Chuyển sang trang 2 không tự động là cache hit

Khi `page` đổi, `catalogKey(query)` đổi. Nếu K(page=2) đã được tải fresh, facade không gửi GET. Nếu chưa có, nó phát `loadStarted`.

Selector chỉ đọc `queries[key]`; nếu thiếu, `vm.kind === 'idle'` cho tới khi command `load()` gọi facade. Đây là một hợp đồng rõ hơn việc “thấy idle trong selector rồi tự fetch HTTP” — selector vẫn thuần.

### 20.3. Chỗ cần tránh chi phí không cần thiết

`computed(vm)` phụ thuộc vào toàn bộ `entries` object và `entities` object; nếu cache nhiều key cập nhật liên tục, nó có thể tính lại ngay cả khi key hiện hành không đổi. Với phép ghép nhẹ thì thường chấp nhận được.

Nếu projector nặng, dùng `selectQueryVm(key)` với instance ổn định cho key cố định, hoặc registry có eviction, và **đo lường** trước khi tối ưu. Không chuyển side effect vào computed để tránh recomputation.

### 20.4. Chỉ nên tự tải khi người dùng yêu cầu?

Ví dụ dùng nút để giải thích ranh giới. Trong ứng dụng thực, có thể có owner gọi `ensureLoaded` khi màn hình tạo/đổi query theo event hoặc effect có lifecycle:

~~~ts
// Ý tưởng: handler điều hướng/filter change gọi ensureLoaded.
// Không gọi cache.ensureLoaded(...) bên trong computed().
function applyQuery(next: CatalogQuery): void {
  this.query.set(next);
  this.cache.ensureLoaded(next);
}
~~~

`computed` phải chỉ **dẫn xuất**, không dispatch action hoặc gửi HTTP. Nếu dùng Angular `effect` để đồng bộ query → command, hãy xác định rõ cleanup, tần suất effect chạy và tránh vòng update ngược Store→query→Store.


## 21. Kiểm thử memoization: đếm projector, không đếm request

Một selector có thể được gọi nhiều lần nhưng projector chỉ chạy một lần. Test cần phân biệt **lời gọi selector** và **lời gọi projector**.

### 21.1. Root state thay đổi không liên quan

~~~ts
import { createSelector } from '@ngrx/store';

interface TestState {
  readonly catalog: {
    readonly entities: Readonly<Record<string, { id: string }>>;
  };
  readonly notifications: number;
}

const selectTestEntities = (state: TestState) =>
  state.catalog.entities;

it('không chạy projector khi input reference không đổi', () => {
  let runs = 0;

  const selector = createSelector(
    selectTestEntities,
    entities => {
      runs += 1;
      return Object.keys(entities).length;
    },
  );

  const state1: TestState = {
    catalog: {
      entities: { p1: { id: 'p1' } },
    },
    notifications: 0,
  };

  expect(selector(state1)).toBe(1);
  expect(selector(state1)).toBe(1);
  expect(runs).toBe(1);

  // Root state mới, entities vẫn cùng reference.
  const state2: TestState = {
    ...state1,
    notifications: 1,
  };

  expect(selector(state2)).toBe(1);
  expect(runs).toBe(1);

  // Clone entities, giá trị count vẫn 1.
  const state3: TestState = {
    ...state2,
    catalog: {
      entities: { ...state2.catalog.entities },
    },
  };

  expect(selector(state3)).toBe(1);
  expect(runs).toBe(2);
});
~~~

**Kết luận:** cùng selector instance, memoization bỏ phép tính khi input reference không đổi. Test này **không hề tạo HTTP**, vì cache projector không phải query cache.

### 21.2. Hai selector instances có memoizer riêng

~~~ts
it('mỗi createSelector instance tự memoize', () => {
  let runs = 0;

  const makeSelector = () => createSelector(
    selectTestEntities,
    entities => {
      runs += 1;
      return Object.keys(entities).length;
    },
  );

  const first = makeSelector();
  const second = makeSelector();

  const state: TestState = {
    catalog: {
      entities: { p1: { id: 'p1' } },
    },
    notifications: 0,
  };

  expect(first(state)).toBe(1);
  expect(first(state)).toBe(1);
  expect(runs).toBe(1);

  expect(second(state)).toBe(1);
  expect(runs).toBe(2);
});
~~~

Cùng ID và cùng phép tính **không tạo một cache singleton tự động** nếu bạn gọi factory tạo selector mới mỗi lần.

### 21.3. Gọi projector trực tiếp là một test khác

~~~ts
expect(selector.projector(entities)).toBe(1);
~~~

Gọi `projector` trực tiếp bỏ qua cơ chế memoization. Cách này tốt để test **phép tính thuần**, nhưng **không** chứng minh selector có tái sử dụng kết quả hay không. Muốn đo memoization, gọi chính selector với root state.

## 22. Kiểm thử reducer: request ID bảo vệ đúng entry

Reducer là hàm thuần nên không cần HTTP/TestBed. Quan sát cả state cũ để kiểm tra tính bất biến.

### 22.1. Late success cũ không ghi đè request mới

~~~ts
import { catalogReducer } from './catalog.reducer';
import { CatalogActions } from './catalog.actions';
import { initialCatalogState } from './catalog.models';

it('bỏ success không thuộc request hiện hành', () => {
  const query = {
    viewerScope: 'public',
    term: 'angular',
    category: 'all' as const,
    page: 1,
    pageSize: 20,
    sort: 'relevance' as const,
  };
  const key = catalogKey(query);

  const a = catalogReducer(
    initialCatalogState,
    CatalogActions.loadStarted({
      key, query, requestId: 11,
    }),
  );

  const b = catalogReducer(
    a,
    CatalogActions.loadStarted({
      key, query, requestId: 12,
    }),
  );

  const late = catalogReducer(
    b,
    CatalogActions.loadSucceeded({
      key,
      requestId: 11,
      items: [
        { id: 'old', name: 'Cũ', category: 'books' },
      ],
      fetchedAt: 1_000,
    }),
  );

  expect(late).toBe(b); // No-op, không mutate.

  const fresh = catalogReducer(
    late,
    CatalogActions.loadSucceeded({
      key,
      requestId: 12,
      items: [
        { id: 'new', name: 'Mới', category: 'books' },
      ],
      fetchedAt: 2_000,
    }),
  );

  expect(fresh.queries[key]).toEqual({
    kind: 'ready',
    ids: ['new'],
    fetchedAt: 2_000,
  });
  expect(fresh.entities['new'].name).toBe('Mới');
  expect(b.entities['new']).toBeUndefined();
});
~~~

Test chứng minh **state guard**, không chứng minh HTTP request 11 đã bị hủy. Đó là một test khác ở Effect.

### 22.2. Invalidate rồi bỏ late response

~~~ts
it('invalidate làm late response không thể phục hồi cache', () => {
  const query = {
    viewerScope: 'public',
    term: 'rxjs',
    category: 'all' as const,
    page: 1,
    pageSize: 20,
    sort: 'relevance' as const,
  };
  const key = catalogKey(query);

  const loading = catalogReducer(
    initialCatalogState,
    CatalogActions.loadStarted({
      key, query, requestId: 15,
    }),
  );

  const invalidated = catalogReducer(
    loading,
    CatalogActions.invalidated({ key }),
  );

  expect(invalidated.queries[key]).toBeUndefined();

  const late = catalogReducer(
    invalidated,
    CatalogActions.loadSucceeded({
      key,
      requestId: 15,
      items: [
        { id: 'p1', name: 'RxJS', category: 'books' },
      ],
      fetchedAt: 1_500,
    }),
  );

  expect(late).toBe(invalidated);
  expect(late.queries[key]).toBeUndefined();
});
~~~

### 22.3. Query K1 và K2 giữ trạng thái độc lập

~~~ts
it('hai query keys không ghi đè nhau', () => {
  const q1 = {
    viewerScope: 'public',
    term: 'angular',
    category: 'all' as const,
    page: 1,
    pageSize: 20,
    sort: 'relevance' as const,
  };
  const q2 = { ...q1, page: 2 };
  const k1 = catalogKey(q1);
  const k2 = catalogKey(q2);

  const a = catalogReducer(
    initialCatalogState,
    CatalogActions.loadStarted({
      key: k1, query: q1, requestId: 1,
    }),
  );

  const b = catalogReducer(
    a,
    CatalogActions.loadStarted({
      key: k2, query: q2, requestId: 2,
    }),
  );

  const c = catalogReducer(
    b,
    CatalogActions.loadSucceeded({
      key: k2,
      requestId: 2,
      items: [],
      fetchedAt: 2_000,
    }),
  );

  expect(c.queries[k1]?.kind).toBe('loading');
  expect(c.queries[k2]).toEqual({
    kind: 'ready',
    ids: [],
    fetchedAt: 2_000,
  });
});
~~~

`ready(ids=[])` của K2 nghĩa là đã fetch thành công và không có kết quả; không phải cache miss.

## 23. Test TTL, in-flight và query key

### 23.1. Đồng hồ giả, không sleep thật

~~~ts
it('ready rỗng còn fresh trước TTL', () => {
  const entry: QueryEntry = {
    kind: 'ready',
    ids: [],
    fetchedAt: 10_000,
  };

  expect(shouldFetchCatalog(entry, 10_000)).toBe(false);
  expect(shouldFetchCatalog(entry, 39_999)).toBe(false);
  expect(shouldFetchCatalog(entry, 40_000)).toBe(true);
});

it('loading không tạo request trùng', () => {
  const entry: QueryEntry = {
    kind: 'loading',
    requestId: 3,
    staleIds: [],
  };

  expect(shouldFetchCatalog(entry, 10_000)).toBe(false);
});

it('lỗi cho phép user chủ động retry', () => {
  const entry: QueryEntry = {
    kind: 'error',
    message: 'Unavailable',
    staleIds: ['p1'],
  };

  expect(shouldFetchCatalog(entry, 10_000)).toBe(true);
});
~~~

`shouldFetchCatalog(error)===true` chỉ có nghĩa **lời gọi ensure mới được phép gửi GET**, không có vòng tự động retry vô hạn.

### 23.2. Cùng query ngữ nghĩa, khác scope phải khác key

~~~ts
it('key phụ thuộc đủ query params và viewer scope', () => {
  const q: CatalogQuery = {
    viewerScope: 'userA',
    term: '  Angular  ',
    category: 'books',
    page: 1,
    pageSize: 20,
    sort: 'name',
  };

  expect(catalogKey(q)).toBe(
    catalogKey({ ...q, term: 'angular' }),
  );

  expect(catalogKey(q)).not.toBe(
    catalogKey({ ...q, category: 'software' }),
  );

  expect(catalogKey(q)).not.toBe(
    catalogKey({ ...q, page: 2 }),
  );

  expect(catalogKey(q)).not.toBe(
    catalogKey({ ...q, viewerScope: 'userB' }),
  );
});
~~~

### 23.3. Đồng hồ đi lùi

~~~ts
it('clock lùi trước fetchedAt buộc revalidate', () => {
  const entry: QueryEntry = {
    kind: 'ready',
    ids: ['p1'],
    fetchedAt: 50_000,
  };

  expect(shouldFetchCatalog(entry, 49_000)).toBe(true);
});
~~~

Trong sản phẩm thật, thời gian lấy dữ liệu, server time và clock drift cần được chọn theo chính sách có thể kiểm thử; đây là hành vi cụ thể của demo.

## 24. TestBed: business cache phải giảm HTTP thật

Test projector call count **không thể thay thế** test mạng. Với NgRx Effects, cần `provideStore`, `provideState`, `provideEffects` và `HttpTestingController`.

### 24.1. Providers cho test tích hợp

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  provideState,
  provideStore,
  Store,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { CatalogCacheFacade } from './catalog-cache.facade';
import { CatalogClock } from './catalog-clock';
import { CatalogEffects } from './catalog.effects';
import {
  catalogFeature,
  selectCatalogQueries,
} from './catalog.selectors';

const defaultQuery: CatalogQuery = {
  viewerScope: 'public',
  term: 'Angular',
  category: 'all',
  page: 1,
  pageSize: 20,
  sort: 'relevance',
};
~~~

Mỗi test dưới đây dựng TestBed mới. `CatalogClock` được thay bằng fake có cùng method `now()`; không phải chờ 30 giây thật.

### 24.2. Miss → pending → ready → hit → TTL expired

~~~ts
it('cache fresh và in-flight không gửi GET trùng', () => {
  let now = 1_000;

  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideState(catalogFeature),
      provideEffects(CatalogEffects),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: CatalogClock, useValue: { now: () => now } },
    ],
  });

  const facade = TestBed.inject(CatalogCacheFacade);
  const http = TestBed.inject(HttpTestingController);
  const store = TestBed.inject(Store);

  // Miss -> request đầu.
  expect(facade.ensureLoaded(defaultQuery)).toBe(true);

  const first = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/catalog' &&
    req.params.get('q') === 'angular' &&
    req.params.get('page') === '1',
  );

  // Pending cùng key -> không gửi GET thứ hai.
  expect(facade.ensureLoaded(defaultQuery)).toBe(false);
  http.expectNone(req => req.url === '/api/catalog');

  first.flush([
    { id: 'p1', name: 'Angular', category: 'books' },
  ]);

  const key = catalogKey(defaultQuery);
  const entries = store.selectSignal(selectCatalogQueries);

  expect(entries()[key]?.kind).toBe('ready');

  now += 29_999;
  expect(facade.ensureLoaded(defaultQuery)).toBe(false);
  http.expectNone(req => req.url === '/api/catalog');

  now += 1; // Hết TTL = 30.000 ms.
  expect(facade.ensureLoaded(defaultQuery)).toBe(true);

  const second = http.expectOne(req =>
    req.url === '/api/catalog' &&
    req.params.get('q') === 'angular',
  );

  second.flush([
    { id: 'p1', name: 'Angular mới', category: 'books' },
  ]);

  expect(entries()[key]?.kind).toBe('ready');
  http.verify();
});
~~~

**Điều được chứng minh:** facade/query cache ngăn duplicate network khi pending hoặc fresh. Selector chỉ cung cấp dữ liệu để đọc trạng thái ấy.

### 24.3. HTTP thành công nhưng rỗng vẫn là hit

~~~ts
it('ready ids=[] không gửi GET lại trước TTL', () => {
  let now = 2_000;

  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideState(catalogFeature),
      provideEffects(CatalogEffects),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: CatalogClock, useValue: { now: () => now } },
    ],
  });

  const facade = TestBed.inject(CatalogCacheFacade);
  const http = TestBed.inject(HttpTestingController);

  expect(facade.ensureLoaded(defaultQuery)).toBe(true);

  const first = http.expectOne(req =>
    req.url === '/api/catalog',
  );

  first.flush([]);

  expect(facade.ensureLoaded(defaultQuery)).toBe(false);
  http.expectNone(req => req.url === '/api/catalog');

  http.verify();
});
~~~

Nếu implementation dùng `ids.length > 0` như điều kiện cache hit, test này sẽ phát hiện GET thừa.

### 24.4. Hai keys tải song song, response về đảo thứ tự

~~~ts
it('K1/K2 lưu độc lập khi response về ngược thứ tự', () => {
  let now = 3_000;

  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideState(catalogFeature),
      provideEffects(CatalogEffects),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: CatalogClock, useValue: { now: () => now } },
    ],
  });

  const facade = TestBed.inject(CatalogCacheFacade);
  const store = TestBed.inject(Store);
  const http = TestBed.inject(HttpTestingController);

  const q1 = defaultQuery;
  const q2 = { ...q1, page: 2 };

  expect(facade.ensureLoaded(q1)).toBe(true);
  expect(facade.ensureLoaded(q2)).toBe(true);

  const request1 = http.expectOne(req =>
    req.url === '/api/catalog' &&
    req.params.get('page') === '1',
  );

  const request2 = http.expectOne(req =>
    req.url === '/api/catalog' &&
    req.params.get('page') === '2',
  );

  // K2 xong trước, K1 vẫn loading.
  request2.flush([
    { id: 'p2', name: 'Trang 2', category: 'books' },
  ]);

  const entries = store.selectSignal(selectCatalogQueries);

  expect(entries()[catalogKey(q1)]?.kind).toBe('loading');
  expect(entries()[catalogKey(q2)]?.kind).toBe('ready');

  request1.flush([
    { id: 'p1', name: 'Trang 1', category: 'books' },
  ]);

  expect(entries()[catalogKey(q1)]?.kind).toBe('ready');
  expect(entries()[catalogKey(q2)]?.kind).toBe('ready');

  http.verify();
});
~~~

Cả hai HTTP được phép chạy vì **khác key**; `mergeMap` trong Effect không được hiểu là “chỉ kết quả mới nhất” trên toàn catalog.

## 25. Invalidation: không nhận late result khác với hủy request

Trong implementation chính, reducer xóa entry khi `Invalidated`, nhưng Effect `mergeMap` **không tự cancel HTTP**. Ta cần test đúng behavior đã viết.

~~~ts
it('invalidated key không nhận late HTTP result', () => {
  let now = 4_000;

  TestBed.configureTestingModule({
    providers: [
      provideStore(),
      provideState(catalogFeature),
      provideEffects(CatalogEffects),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: CatalogClock, useValue: { now: () => now } },
    ],
  });

  const facade = TestBed.inject(CatalogCacheFacade);
  const http = TestBed.inject(HttpTestingController);
  const store = TestBed.inject(Store);

  facade.ensureLoaded(defaultQuery);

  const pending = http.expectOne(req =>
    req.url === '/api/catalog',
  );

  const key = catalogKey(defaultQuery);
  const entries = store.selectSignal(selectCatalogQueries);

  facade.invalidate(defaultQuery);
  expect(entries()[key]).toBeUndefined();

  // Effect minh họa chưa áp dụng takeUntil khi invalidate.
  expect(pending.cancelled).toBe(false);

  pending.flush([
    { id: 'old', name: 'Cũ', category: 'books' },
  ]);

  // Reducer bỏ late success vì không còn loading entry.
  expect(entries()[key]).toBeUndefined();

  http.verify();
});
~~~

Nếu bổ sung `takeUntil` theo key (mục 19), expectation thay thành `pending.cancelled === true` và kiểm tra theo chính sách test request đã cancel. **Không khẳng định request bị hủy khi code mới chỉ invalidates state**.

### 25.1. Network dedup không thể suy từ kết quả cuối

Nếu một caller bypass facade và dispatch hai `loadStarted` trực tiếp cho cùng K, Effect `mergeMap` có thể gửi hai HTTP. Reducer giữ kết quả của request ID mới nhất nhưng **cả hai request đã tiêu tốn tài nguyên**.

Cần test `expectOne`/`expectNone` hoặc đếm request, không chỉ assert `entities` cuối đúng.

### 25.2. Invalidation cũng khác TTL expiry

- `Invalidated` có thể xóa entry ngay.
- TTL hết hạn chỉ khiến lần `ensureLoaded` tiếp theo được phép fetch.
- Eviction để giải phóng memory có thể không liên quan freshness.
- Logout cần clear theo user/session boundary.

Mỗi chính sách có lý do và trigger khác nhau; không gọi tất cả là “selector cache bị reset”.

## 26. Store consumer và selector memoization có lifetime riêng

~~~ts
// Chọn một phương án theo UI:
readonly vm$ = store.select(
  selectQueryVm(myStableKey),
);

readonly vm = store.selectSignal(
  selectQueryVm(myStableKey),
);
~~~

Hai field là **ví dụ thay thế**, không phải lời khuyên tạo cả hai cho một template. Vì `selectQueryVm` là factory, gọi nó hai lần tạo hai selector instances.

### 26.1. View destroy không bắt buộc xóa business cache

Khi component bị destroy:

- `AsyncPipe` unsubscribe từ Observable của view.
- Component/selector instance cục bộ có thể được giải phóng nếu không còn nơi giữ reference.
- NgRx `entities/queries` vẫn còn nếu Store feature owner tiếp tục sống.
- Component mới có thể dùng lại `ready(K)` nếu key/scope/TTL hợp lệ.

Đây là **lý do thiết kế cache nghiệp vụ khác vòng đời selector/view**.

### 26.2. `toSignal` và `computed` không tạo TTL

`toSignal` subscribe vào Observable và mặc định cleanup theo injection context. `computed` memoize state dẫn xuất theo Signal dependencies. Chúng **không** tự biết data đã stale, quyền access mới hay thời điểm cần GET lại.

### 26.3. Đổi user/session

Một root NgRx cache giữ dữ liệu user A **không tự xóa** khi component A destroy hoặc user logout. Dù key có `viewerScope`, normalized `entities` vẫn có thể chứa dữ liệu nhạy cảm phiên A.

Logout/session switch phải có clear/cô lập cache phù hợp; backend vẫn phải kiểm tra quyền truy cập. Không coi memoization hay key prefix là biện pháp bảo mật.


## 27. Những trường hợp biên mà memoization không giải quyết

### 27.1. Kết quả ready nhưng thiếu entity

Giả sử query K trả `ids:['p1','p2']`. Sau đó một mutation xóa entity `p2` khỏi dictionary mà không invalidate query K. Selector `resolveProducts` chỉ ghép được p1.

Nếu template kết luận “chỉ có p1” hoặc “không có sản phẩm” mà không báo hiệu query index thiếu dữ liệu, UI có thể che giấu lỗi nhất quán.

Trong production có thể mở rộng `QueryVm` với nhánh:

~~~ts
type CacheIntegrity =
  | { kind: 'consistent' }
  | {
      kind: 'inconsistent';
      missingIds: readonly string[];
    };

function checkIntegrity(
  ids: readonly string[],
  entities: Readonly<Record<string, Product>>,
): CacheIntegrity {
  const missingIds = ids.filter(id => entities[id] === undefined);

  return missingIds.length === 0
    ? { kind: 'consistent' }
    : { kind: 'inconsistent', missingIds };
}
~~~

Sau đó khi `ready` mà `ids.length > 0` và có missing IDs, có thể hiển thị trạng thái cache cần làm mới hoặc dispatch command invalidate/reload **ở facade**, không ở projector. Nhánh `empty` phải chỉ dành cho **server trả IDs rỗng hợp lệ**, không được suy từ việc toàn bộ entity references bị mất.

`buildQueryVm` trong mục 16 đã báo nhánh `inconsistent` nếu có ID bị thiếu. Helper `checkIntegrity` ở đây minh họa cách tách kiểm tra thành hàm tái sử dụng. Nhưng việc thực sự invalidate/reload vẫn thuộc facade/command; selector không được dispatch action. Ở hệ thống có nhiều mutation, nên bảo đảm indexes được cập nhật hoặc invalidated đúng lúc.

### 27.2. Dữ liệu cùng Product ID đến từ hai keys

~~~text
GET K1 (page=1) bắt đầu trước, payload có p1 version=4
GET K2 (page=2) bắt đầu sau, payload có p1 version=5

K2 về trước: entities.p1 = version 5
K1 về sau:   entities.p1 = version 4  <-- Có thể sai
~~~

`requestId` theo key không ngăn tình huống trên vì K1 và K2 đều là request hợp lệ của **hai keys khác nhau**.

Nếu API cung cấp entity revision, hãy so version trước khi ghi vào dictionary. Một lựa chọn khác là không dùng chung entity dictionary cho những snapshot không tương thích. Không thể sửa lỗi dữ liệu đến muộn giữa keys chỉ bằng selector memoization.

### 27.3. Cache trước và sau mutation

Một PUT đổi category của p1 từ `books` sang `software` có thể ảnh hưởng:

- Query category=books: p1 không còn thuộc kết quả.
- Query category=software: p1 có thể xuất hiện.
- Sort name: thứ tự có thể đổi nếu name cũng cập nhật.
- Pagination: phần tử bị đẩy sang trang khác.

Chỉ sửa `entities.p1` làm UI hiển thị thuộc tính mới nhưng **không tự sắp lại các arrays IDs theo query đã cache**. Hãy invalidate những queries bị ảnh hưởng hoặc cập nhật index có chính sách đầy đủ, rồi revalidate.

### 27.4. Stale-while-revalidate và hiển thị dữ liệu cũ

Một UI có thể muốn giữ items cũ khi request làm mới đang chạy:

~~~text
ready(ids=p1,p2,fetchedAt=10:00)
  → loading(requestId=17,staleIds=p1,p2)
  → ready(ids=p1,p3,fetchedAt=10:01)
~~~

Selector có thể ghép `staleIds` thành `staleItems`. Nhưng UI cần ghi nhãn rõ “dữ liệu trước đó/đang làm mới” để tránh hiểu p2 chắc chắn còn hợp lệ. Với tài chính, phân quyền hay tồn kho, có thể không được phép trình bày stale data như dữ liệu mới.

### 27.5. TTL không phải bộ hẹn giờ

Nếu `ready(K)` đã hết TTL mà không có ai gọi `ensureLoaded(K)`, cache vẫn có thể nằm trong state. TTL **chỉ thay đổi quyết định khi có một lần kiểm tra freshness**; nó không tự gọi API khi thời gian trôi qua.

Nếu cần chủ động background refresh, phải có scheduler/timer hoặc framework resource có policy và lifecycle rõ; dọn timer theo owner.

## 28. Quyết định đúng khi kết hợp Angular Signals, RxJS và NgRx

NgRx selector, Angular `computed` và RxJS operator đều có tối ưu, nhưng mỗi công cụ có ranh giới:

| Mục tiêu | Công cụ phù hợp | Tránh nhầm |
| --- | --- | --- |
| Tính số yêu thích từ IDs | NgRx `createSelector` hoặc `computed` | Không lưu thêm count writable |
| Đọc entity theo ID cố định | Selector factory tạo một lần | Không factory trong template |
| Đọc entity theo ID Signal thay đổi | `store.selectSignal(entities) + computed` | Không tái tạo selector mỗi change detection |
| Chia sẻ kết quả một Observable | `shareReplay` với lifetime xác định | Không tự thành cache mọi query |
| Một GET chỉ thuộc một view | `switchMap` + AsyncPipe/`toSignal` | Không bắt buộc đưa lên Store |
| GET nhiều key dùng chung qua route | Business query cache + Effects | Selector không chặn HTTP |
| Tránh hai GET cùng key khi pending | In-flight gate/single-flight | Guard ở reducer chỉ bỏ stale result |
| Lấy lại dữ liệu sau TTL | Clock + cache policy + request command | `Date.now()` trong selector không re-run |
| Lưu dữ liệu sau mutation | Invalidation + reload/reconcile | Memoized result có thể stale |
| Hủy GET cũ khi query người dùng đổi | `switchMap` trên query hiện hành | Global `mergeMap` không latest-only |
| Tải hai key độc lập cùng lúc | `mergeMap` có kiểm soát | Global `switchMap` có thể hủy key khác |
| Bảo vệ client sau logout | Clear/cô lập state và auth backend | Có viewer key chưa đủ |

### 28.1. Trường hợp không cần business cache

Một modal chỉ hiển thị danh sách country tĩnh hoặc một GET tạm duy nhất, không có consumer khác, có thể chỉ cần Observable + AsyncPipe. Việc thiết kế query TTL/eviction/lifecycle store cho modal đó có thể phức tạp hơn giá trị mang lại.

### 28.2. Trường hợp business cache quan trọng dù selector rất rẻ

Một bảng tìm kiếm có nhiều trang, quay lại sau vài giây và muốn giữ kết quả, thường có lợi từ cache theo `q/page/sort`. Projector của nó có thể chỉ là `ids.map(id => entities[id])`, tính rất nhanh, nhưng nếu không có query cache, ứng dụng vẫn có thể gửi GET trùng mỗi lần quay lại.

**Độ nặng projector không quyết định giá trị của server cache.**

## 29. Các anti-pattern thường gặp

| Anti-pattern | Vì sao sai | Cách thay thế |
| --- | --- | --- |
| “Selector đã cache HTTP” | Memoization chỉ giữ projector result | Cache gate trước Effect/HTTP |
| Tạo `selectById(id)` trong getter | Instance mới mỗi lần gọi | Selector property ổn định |
| Dùng một Map selector vĩnh viễn cho mọi ID | Tăng memory, giữ closures | Scope theo owner, LRU/eviction khi cần |
| Dùng `Date.now()` trong selector để tính fresh | Không có clock input, memoization giữ kết quả cũ | Clock ở request policy hoặc tick input |
| Gọi HTTP trong projector | Side effect và teardown không kiểm soát | Handler/service/Effect |
| Cache theo `term` nhưng bỏ page/sort | Key collision, dữ liệu sai | Key đủ mọi tham số ảnh hưởng payload |
| Đưa token vào query key | Có thể lộ qua logs/DevTools | Scope không nhạy cảm và auth đúng |
| Không clear cache khi logout | Dữ liệu phiên trước còn trong memory | Session-scoped cache/clear |
| Dùng `ids.length > 0` để xác định cache hit | Response rỗng bị tải lại vô hạn | Status ready + fetchedAt |
| Dùng `switchMap` toàn bộ keys | K2 hủy GET K1 không liên quan | Per-key policy hoặc `mergeMap` có guard |
| Dùng `mergeMap` rồi tưởng tự dedup | Có thể gửi hai GET cùng key | Facade/single-flight |
| Chỉ check request ID ở reducer | Không tiết kiệm HTTP cũ | Cần unsubscribe policy riêng |
| Không guard late response sau invalidate | Entry có thể được phục hồi sai | So active ID trong reducer |
| `shareReplay` trong mỗi lần gọi HTTP | Mỗi Observable instance vẫn GET riêng | Cache Observable theo key nếu phù hợp |
| Cache ready không có TTL/invalidation | Dữ liệu mãi stale | Freshness policy |
| Clone entities ở action không liên quan | Projector chạy thừa | Immutable update đúng nhánh |
| Mutate entity tại chỗ | Selector có thể không phát cập nhật | Trả object/reference mới |
| Cache chỉ có entities, không có query index | Không biết page/query nào đã tải | Lưu query metadata/IDs |
| Dùng cache query index cũ sau mutation | Filter/sort/page sai | Invalidate/reconcile indexes |
| Hai user dùng chung global mutable cache SSR | Nguy cơ lộ dữ liệu giữa request | Request isolation, clear session |
| Chỉ test selector projector | Không chứng minh giảm HTTP | `HttpTestingController.expectNone` |
| Chỉ test state cuối | Không thấy duplicate GET/cancel | Test pending, key, TTL, invalidation |

## 30. Checklist thiết kế selector và cache nghiệp vụ

Trước khi quyết định “đã cache rồi”, hãy trả lời:

1. **Đang nói về projector memoization hay business data cache?**
2. **Selector instance được tạo ở đâu?** Một lần trong property hay mỗi render?
3. **Input selectors có đủ hẹp không?** Action không liên quan có khiến projector chạy lại?
4. **Reducer có clone nhánh không đổi hoặc mutate nhánh đang dùng không?**
5. **Selector projector có thuần không?** Không HTTP, Date.now, dispatch, mutation.
6. **Nếu selector nhận ID, ID có ổn định hay đổi theo route?**
7. **Nếu giữ registry selectors, có chính sách eviction/lifetime không?**
8. **Query key bao gồm mọi tham số thay đổi response không?**
9. **Có chia cache theo user/tenant/session không?** Có clear khi logout?
10. **Có phân biệt “chưa tải” và “HTTP thành công rỗng” không?**
11. **Cache entry có status loading/error/ready và fetchedAt không?**
12. **TTL được đo từ đâu?** Có injectable clock cho test không?
13. **Dữ liệu stale có được hiển thị không?** Có nhãn và revalidation policy?
14. **Một query đang loading có chặn GET trùng không?**
15. **Refresh khi cache fresh có được thực hiện theo intent không?**
16. **K1 và K2 được chạy song song hay latest-only?** Operator đã đúng chưa?
17. **Late result sau invalidate có bị guard bằng request ID không?**
18. **Khi cần hủy request, Effect có teardown thật không?**
19. **Mutation nào làm query index stale?** Có invalidate hoặc reconcile?
20. **Entities nhiều query có revision/version policy không?**
21. **Cache có giới hạn memory/eviction không?** Không tăng vô hạn theo key.
22. **UI đọc Store bằng selector/Signal ổn định không?**
23. **Component destroy có dọn HTTP local/subscription đúng không?**
24. **Test có đếm projector riêng và HTTP riêng không?**
25. **Test có cache hit rỗng, TTL boundary, duplicate pending và logout không?**
26. **Phạm vi cache có thật sự cần lớn hơn component không?**

### 30.1. Ma trận test tối thiểu

| Test | Điều cần chứng minh |
| --- | --- |
| Gọi cùng selector cùng input | Projector không tính lại |
| Input reference đổi | Projector có thể tính lại |
| Tạo selector factory hai lần | Memoizer không tự dùng chung |
| Cache miss | Một GET đúng params |
| Cùng key đang pending | Không GET trùng |
| Ready với ids rỗng | Cache hit hợp lệ |
| Fresh trước TTL | Không GET |
| Vừa đạt TTL | Cho phép GET revalidate |
| Key khác page/category/user | Cache riêng, không lẫn |
| K1/K2 response đảo thứ tự | Mỗi entry đúng key |
| Late response sau invalidate | Reducer bỏ outcome |
| Invalidation có cancel policy | `TestRequest.cancelled` theo đúng implementation |
| GET lỗi rồi retry | Error state, lần sau GET được |
| Logout | Không còn data của session trước |
| Mutation entity | Indexes bị invalidate/reconcile |
| Component destroy | Subscriptions local được cleanup |

## 31. Bài tập tự luyện

**Bài 1 — Phân biệt hai cache.** Một màn hình dùng `selectVisibleProducts`, sau khi người dùng đổi route về lại danh mục, app gửi GET mới dù projector không tính lại. Đây có phải lỗi `createSelector` không? Cần thay đổi ở đâu?

**Bài 2 — Đếm projector.** Selector nhận `entities` và tạo mảng IDs. Root state đổi `notifications` nhưng reference `entities` giữ nguyên. Projector có chạy lại theo memoization mặc định không? Nếu reducer clone `entities` không cần thiết thì sao?

**Bài 3 — Factory selector.** Một getter gọi `selectProductById('p1')` mỗi lần đọc. Vì sao memoization không được tận dụng? Đề xuất hai hướng: tạo property selector một lần hoặc dùng `selectSignal(entities) + computed`.

**Bài 4 — Key collision.** Cache chỉ dùng `term`. Hai request `q=angular&category=books&page=1` và `q=angular&category=software&page=2` bị coi là một. Viết function tạo key đầy đủ và nêu cách xử lý viewer scope.

**Bài 5 — Kết quả rỗng.** GET K trả `[]` thành công. Sau 5 giây, user quay lại K. TTL 30 giây. Có gửi GET không? Vì sao `ids.length===0` không thể biểu diễn cache miss?

**Bài 6 — TTL.** Entry `ready(fetchedAt=1000)`, TTL 30.000 ms. Tại now=30.999 và now=31.000, `shouldFetchCatalog` trả gì? Nếu đồng hồ về now=500 thì sao?

**Bài 7 — In-flight.** User mở hai component cùng gọi `ensureLoaded(K)` khi K chưa cache. Mô tả làm sao chỉ một GET được gửi. Viết test `HttpTestingController` assert request count.

**Bài 8 — Key khác nhau.** K1 trang 1 và K2 trang 2 cùng tải; K2 về trước. Nếu Effect dùng global `switchMap` thì chuyện gì có thể xảy ra? Đề xuất policy phù hợp cho hai cache entries độc lập.

**Bài 9 — Request ID.** Load Started K id=41, Load Started K id=42, Success id=41 đến sau. Reducer nên làm gì? Có phải như vậy HTTP 41 đã được hủy?

**Bài 10 — Invalidate.** GET K đang pending rồi user xóa sản phẩm, dispatch `Invalidated(K)`. Phân biệt (a) reducer bỏ late result, (b) Effect unsubscribe HTTP K. Viết test cho cả hai mức.

**Bài 11 — shared entity.** K1 và K2 cùng chứa p1, response K2 có p1 version 8 về trước, K1 có p1 version 7 về sau. Request ID theo key có ngăn ghi lùi entities không? Cần dữ liệu/rule gì?

**Bài 12 — shareReplay.** Service có method trả `http.get(url).pipe(shareReplay(1))`, gọi method hai lần cùng URL. Có chắc chỉ một HTTP không? Cần điều kiện gì để share thực sự?

**Bài 13 — Invalidating filters.** Product p1 đổi category books → software. Vì sao chỉ update `entities.p1.category` chưa đủ nếu query indexes cache được sắp/ lọc ở server?

**Bài 14 — NgRx vs local.** Một dialog chỉ tìm user một lần rồi đóng; kết quả không dùng nơi khác. Cần business query cache trong root Store không? Phác thảo solution local với RxJS + AsyncPipe.

**Bài 15 — SSR và quyền riêng tư.** Hai user A và B chạy SSR. Vì sao module-level Map cache theo term không an toàn khi response cá nhân hóa? Nêu đủ hai biện pháp: request isolation và session-aware invalidation.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Không phải lỗi selector; nó chỉ memoize phép tính. Cần cache gate/query entry theo key trước HTTP hoặc chấp nhận GET mới theo policy.
2. Cùng entities reference thì projector có thể được bỏ qua. Clone entities thành object mới làm input đổi và gây recomputation dù nội dung tương tự.
3. Mỗi factory call tạo instance memoizer riêng; giữ selector property ổn định hoặc đọc entities một lần và dùng computed theo ID Signal.
4. Key bao gồm term được chuẩn hóa, category, page, size, sort và scope user/tenant/locale nếu ảnh hưởng payload. Không dùng secret làm key.
5. Không GET nếu ready còn TTL; mảng rỗng là response thành công hợp lệ, còn miss là entry không tồn tại.
6. Tại 30.999, age=29.999 nên false; tại 31.000, age=30.000 nên true. Clock lùi trước fetchedAt được demo coi cần revalidate.
7. Một facade/single-flight owner kiểm tra entry loading và chỉ dispatch loadStarted lần đầu. Test expectOne một GET, lần ensure thứ hai trả false, expectNone request bổ sung.
8. Global switchMap có thể hủy K1 khi K2 tới. Dùng mergeMap cho keys độc lập kèm single-flight per key, hoặc per-key concurrency policy.
9. Bỏ Success id=41 vì active id=42. Reducer guard không chứng minh unsubscribe HTTP; cần kiểm thử Effect/HttpTestingController riêng.
10. Reducer xóa entry và bỏ success muộn; nếu muốn hủy client HTTP phải thêm takeUntil/cancel theo key, test TestRequest.cancelled chính xác theo implementation.
11. Không: hai IDs đều hợp lệ ở hai keys. Cần entity revision/updatedAt đáng tin hoặc policy không ghi lùi data xuyên keys.
12. Không: mỗi method call tạo Observable instance riêng. Cần cùng Observable được giữ/chia sẻ, hoặc cache request Observable theo key và lifecycle rõ.
13. Query category books có thể phải loại p1, software có thể thêm p1, sort/page có thể đổi; cần invalidate/reconcile query indexes.
14. Thường không cần root cache. Dùng FormControl.valueChanges, debounce, distinct, switchMap, inner catchError và AsyncPipe hoặc toSignal theo view.
15. Cache module-global không cách ly user data. Dùng request-scoped state/injector, key đúng scope và clear khi logout/session switch; server vẫn xác thực quyền.

</details>

## Ghi nhớ

- **`createSelector` memoize kết quả của phép tính thuần theo input và selector instance.** Nó không tự lưu response HTTP, biết TTL hay chặn request.
- **Business cache** cần query key đúng, status loading/ready/error, fetchedAt, TTL, invalidation, ownership và security/session scope.
- **Selector factory gọi lại tạo instance mới.** Khởi tạo một lần khi key ổn định; nếu giữ registry keyed selectors, quản lý memory/eviction.
- **Immutable state quyết định memoization có ích.** Đừng mutate reference cũ hoặc clone nhánh không đổi vô cớ.
- **`shareReplay` và Angular `computed` cũng không tự là business cache.** Chúng có cách memoize/chia sẻ riêng theo instance và lifecycle.
- **Cache hit có thể chứa mảng rỗng.** Không dùng `ids.length` để quyết định đã fetch hay chưa.
- **Một request ID guard bảo vệ state nhưng không tiết kiệm network nếu request vẫn chạy.** Dedupe/cancel cần policy ở nơi điều phối HTTP.
- **K1 và K2 có thể chạy độc lập**, trong khi “chỉ cần query hiện hành” có thể cần `switchMap`. Chọn theo mục đích.
- **TTL, invalidation và eviction khác nhau.** TTL không tự tick/reload, invalidation không mặc định unsubscribe, eviction giải phóng memory.
- **Không quên dữ liệu xuyên keys và xuyên user.** Entity revision, query indexes và logout clear là những vấn đề nghiệp vụ, không thuộc memoizer.
- **Test đúng lớp:** projector calls cho selector, request counts/TTL/invalidation cho business cache và teardown cho lifecycle.

Một hệ thống Angular phản ứng hiệu quả không phải nơi mọi thứ đều được gọi là “cache”, mà là nơi **đầu ra tính toán được tái sử dụng khi input không đổi** và **dữ liệu nghiệp vụ chỉ được dùng lại khi đúng key, đúng phạm vi, đủ mới và còn hợp lệ**. Phân định rõ hai lớp ấy giúp NgRx Selectors, Signals, RxJS và HTTP phối hợp chính xác hơn, ít request thừa hơn và có những kiểm thử phản ánh đúng hợp đồng.
