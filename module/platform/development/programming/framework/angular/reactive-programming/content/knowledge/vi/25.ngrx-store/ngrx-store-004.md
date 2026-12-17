# Thiết kế feature state với phạm vi và owner rõ

Một ứng dụng Angular có trang danh mục sản phẩm, giỏ hàng, lịch sử đơn hàng và màn hình đăng nhập. Nếu mọi component tự giữ một bản sao sản phẩm, filter, loading và error, chúng rất dễ lệch nhau. Nhưng nếu gom mọi thứ vào một **global NgRx Store** không có ranh giới, state cũng trở nên khó hiểu: ai được ghi, khi nào phải reset, vì sao màn hình A ảnh hưởng màn hình B, và dữ liệu của phiên cũ có còn tồn tại sau logout?

Vấn đề này không được giải quyết chỉ bằng cách tạo thêm **action**, **reducer** hay **selector**. Cần thiết kế **feature state có owner rõ**: mỗi tập trạng thái có miền nghiệp vụ, phạm vi người đọc/ghi, vòng đời, chính sách hủy request, tiêu chuẩn cache và điểm reset.

Bài học thuộc chương **NgRx Store** của module **ANGULAR_REACTIVE_PROGRAMMING**. Mục tiêu của module là tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy request cũ và kiểm thử các chuyển đổi trạng thái. Vì vậy, bài này vừa giải thích ranh giới kiến trúc, vừa triển khai một feature state NgRx với code và kiểm thử; không biến NgRx thành nơi chứa mọi trạng thái UI.

Sau bài học, bạn có thể:

1. Phân biệt **app state, feature state, local UI state, server state, URL state** và giá trị dẫn xuất.
2. Định nghĩa **owner** theo quyền cập nhật, phạm vi consumer, thời gian sống và giới hạn dữ liệu.
3. Thiết kế **feature key**, state shape, event/action contract và selector không làm lộ chi tiết implementation.
4. Chọn đúng nơi cấu hình **provideStore**, **provideState** và **provideEffects**, đặc biệt với feature lazy-loaded.
5. Dùng **createActionGroup**, **createReducer**, **createFeature**, **createSelector**, **Store.selectSignal** và Effect có **switchMap**.
6. Chặn response cũ bằng **requestId** và dọn request khi feature/session reset; phân biệt hủy với thành công.
7. Tách DTO backend, entity cache, query selection và UI draft, tránh nhân bản state mutable.
8. Kiểm thử reducer, selector, Effect, route provider và hành vi reset/đổi phiên.
9. Ra quyết định khi nào dùng NgRx Store, khi nào một **Signals service/SignalStore/ComponentStore** phù hợp hơn.

> **Phạm vi phiên bản:** Các ví dụ dựa trên API NgRx Store/Effects hiện đại và Angular standalone. Tên package/API có thể khác giữa các phiên bản; cần đối chiếu cấu hình và peer dependencies của dự án trước khi sao chép. Các đoạn mã có chung tên file minh họa một cấu trúc feature, không phải yêu cầu tạo thêm file ngoài bài Markdown này.

## 1. Feature state là gì? Đừng đồng nhất với mọi state trên một trang

**Feature state** là phần dữ liệu có ranh giới theo **một năng lực hoặc miền nghiệp vụ**. Ví dụ feature **catalog** sở hữu lựa chọn tìm kiếm, kết quả danh mục hiện hành và dữ liệu sản phẩm đang dùng; feature **cart** sở hữu giỏ hàng, số lượng và tổng tiền; feature **orders** sở hữu danh sách đơn hàng và quy trình trạng thái đơn.

~~~text
Angular application
│
├── Router / URL                  (điều hướng, query, page, id)
│
├── NgRx root Store               (hạ tầng lưu state)
│   ├── catalog feature state     (lọc/tìm sản phẩm)
│   ├── cart feature state        (các dòng giỏ hàng)
│   └── orders feature state      (quy trình đơn hàng)
│
├── Domain services / APIs        (HTTP, cache, quyền truy cập)
│
└── Component-local state         (focus, popover, draft chưa commit)
~~~

**Feature không nhất thiết trùng một route**. Một giỏ hàng có thể được dùng tại header, trang sản phẩm và checkout; ranh giới của nó là **domain cart**, không phải một URL duy nhất. Ngược lại, một popover trong trang catalog không trở thành feature state chỉ vì nó xuất hiện trên trang catalog.

### State, event và derived value

~~~typescript
import { computed, signal } from '@angular/core';

type CartLine = {
  productId: string;
  quantity: number;
  unitPrice: number;
};

const lines = signal<readonly CartLine[]>([]);

// Derived state: không cần thêm một biến writable độc lập.
const total = computed(() =>
  lines().reduce(
    (sum, line) => sum + line.quantity * line.unitPrice,
    0,
  ),
);

// UI state tạm thời: chỉ popover này cần.
const popoverOpen = signal(false);
~~~

Nếu **lines** cần nhiều route cùng đọc/ghi theo quy tắc nghiệp vụ, có thể nâng vào cart feature. **total** vẫn là selector/computed từ lines, không thành nguồn state thứ hai. **popoverOpen** thường giữ local.

### Cần bao nhiêu feature?

Không có tiêu chí cứng “mỗi route một reducer” hoặc “mỗi API một feature”. Tập hợp state cùng feature khi chúng:

- Phục vụ một **năng lực nghiệp vụ có owner thống nhất**.
- Có một bộ **action và bất biến** liên quan chặt chẽ.
- Có nhóm **consumer/selector** và chính sách reset/caching tương tự.
- Có thể thay đổi, kiểm thử hoặc bỏ khỏi ứng dụng mà không phải sửa tràn lan các feature không liên quan.

Tách feature khi dữ liệu có **vòng đời, quyền truy cập hoặc chính sách cập nhật khác nhau**, dù cùng xuất hiện trên một trang.

## 2. Phân loại state trước khi chọn owner

| Loại dữ liệu | Ví dụ | Nguồn sự thật ưu tiên |
| --- | --- | --- |
| **Local UI** | Dropdown mở, hover, focus, tab tạm thời | Component/Signal local |
| **Draft chưa commit** | Form đang gõ, validation, undo trong editor | Form/feature-scoped draft |
| **URL/navigation state** | Query, sort, page, product ID cần bookmark | Router URL/queryParamMap |
| **Domain state** | Cart lines, order workflow, selection chia sẻ | Feature Store/service theo domain |
| **Remote/server state** | Sản phẩm, lịch sử đơn, giá từ API | Server là authority; client chỉ cache/snapshot |
| **Async request state** | loading, error, refreshing, requestId | Owner của hoạt động tải, thường theo key/query |
| **Derived state** | Tổng tiền, số dòng đang chọn | createSelector/computed |
| **Transient event** | Click retry, bắt đầu thanh toán | Action/command, không cần lưu mãi như state |

Một dữ liệu có thể đồng thời là **remote data được cache trong feature Store**: backend là nguồn xác thực thực tế, còn NgRx giữ snapshot client để render. Cần xác định rõ khi nào snapshot bị stale.

### Không tạo hai writable nguồn sự thật

Ví dụ filter ở URL:

~~~text
/products?keyword=angular&page=2
            │
            ▼
ActivatedRoute.queryParamMap
            │
            ▼
Catalog action: route query synchronized
            │
            ▼
Feature selectors + HTTP
~~~

Nếu vừa có **WritableSignal keyword** trong component vừa có **store.catalog.keyword** và vừa có URL, cả ba đều được phép ghi tùy ý, có thể tạo vòng đồng bộ hoặc back/forward bị mất.

Hãy chọn **một nguồn chính**:

- URL sở hữu filter đã commit khi cần bookmark; Store phản ánh query của URL và dữ liệu tải theo key.
- Component sở hữu **raw text đang gõ**, khác nghĩa với filter đã commit.
- Feature Store sở hữu domain selection nếu lựa chọn đó phải được nhiều widget chia sẻ và không có lý do lưu trong URL.

## 3. Owner là một hợp đồng, không chỉ là nơi khai báo biến

**Owner của feature state** trả lời ít nhất năm câu hỏi:

1. **Ai được phép phát hành động làm thay đổi?** Component nào/feature nào có quyền dispatch?
2. **Ai được đọc?** Selector public nào là giao diện hỗ trợ, selector nào chỉ dùng nội bộ?
3. **State sống tới khi nào?** Trong một panel, một route feature, một lần đăng nhập, cả app hay qua reload?
4. **Ai làm sạch?** Action nào reset khi logout, đổi tenant, kết thúc quy trình, đóng phiên?
5. **Ai giải quyết tác vụ bất đồng bộ?** Effect nào giữ quyền hủy, retry và xử lý response cũ?

Ví dụ hợp đồng của catalog:

~~~text
Feature: catalog
Key:     "catalog"
Reads:   currentQuery, visibleProducts, status, error, selectedProduct
Writes:  searchRequested, productSelected, clearSelection, reset
Effects: GET /api/products cho query hiện hành, latest request wins
Owner:   Catalog feature; app session owner phát reset khi logout
Lifetime: theo feature registration; data phải được clear theo session
Privacy: không giữ response user/tenant A sau khi B đăng nhập
~~~

**Owner** không nhất thiết là một class duy nhất. NgRx phân chia trách nhiệm:

- **Action creators** mô tả sự kiện/ý định có tên và payload.
- **Reducer** quyết định next state đồng bộ, thuần và bất biến.
- **Selectors** cung cấp góc nhìn đọc cho consumer.
- **Effects** thực hiện side effect và phát outcome actions.
- **Facade/command service** (tùy chọn) làm cổng dispatch cho component, chuẩn hóa đầu vào/cấp request ID.
- **Feature/application lifecycle** quyết định registration, reset và cache invalidation.

Chính sự phân chia này giúp nhiều nhóm có thể thay đổi luồng bất đồng bộ mà không để một component gọi trực tiếp vào state của widget khác.

## 4. Phạm vi thực tế: local → component service → feature Store → app Store

| Lựa chọn | Khi nào đúng | Điều cần tránh |
| --- | --- | --- |
| **Component Signal/FormControl** | Chỉ một view cần, hủy cùng view | Đưa focus/draft nhỏ vào global Store |
| **Parent Signal** | Vài sibling cần cùng selection | Xâu chuỗi nhiều bản sao local |
| **Component-provided service** | Một panel phức tạp có nhiều widget | Đặt root khi mỗi panel cần instance độc lập |
| **Feature-scoped service/SignalStore/ComponentStore** | Local workflow cần command/effects nhưng không cần global action history | Lẫn state của hai instance nếu dùng singleton |
| **NgRx feature slice** | Domain dùng chung qua nhiều view, cần action/reducer/selector và trace | Tưởng feature key tự tạo instance độc lập cho mỗi panel |
| **App/root domain slice** | Cart/session/preferences dùng qua nhiều feature | Không reset khi logout/đổi tenant |

**Lưu ý quan trọng:** **NgRx Store** thường là một store ứng dụng; **provideState(feature)** đăng ký một **slice có tên** vào hạ tầng Store. Nó không tạo một store hoàn toàn riêng cho mỗi component giống cách **providers: [SomeService]** tạo service component-scoped. Cấu hình **provideState** trong route không có nghĩa hai instance cùng route tự có hai bản sao độc lập của **feature key**.

### Ví dụ phân biệt hai panel

Dashboard có hai bộ lọc catalog hoạt động độc lập ở hai panel. Nếu cả hai cùng dispatch **searchRequested** tới slice **catalog** có một trường **currentQuery**, panel B sẽ thay selection của panel A.

Có ba hướng:

- Giữ **query state local theo panel**, chỉ chia sẻ một **data cache theo query key**.
- Tạo **feature state dạng dictionary byPanelId**, mọi action/selector có panelId, cùng owner xác định vòng đời từng entry.
- Dùng **component-scoped SignalStore/ComponentStore** cho từng panel, tránh phức tạp hóa NgRx root nếu chỉ hai vùng UI độc lập.

**Đặt provider tại route không phải là giải pháp tự động tạo state per-panel.** Cần thiết kế danh tính state đúng.

## 5. Những tín hiệu cho thấy một feature đáng có NgRx Store

Cân nhắc NgRx khi:

- Nhiều component/route cần cùng **domain state** và cùng quy tắc cập nhật.
- Có nhiều **action có ý nghĩa nghiệp vụ**, khó lần theo bằng chuỗi callback.
- Reducer cần giữ **invariants** qua nhiều sự kiện, retry, rollback, cập nhật tối ưu.
- Cần **DevTools, action timeline, replay một phần luồng thay đổi** để debug.
- Có nhiều **HTTP/Observable effects**, cần thống nhất cancellation/concurrency theo action.
- Nhóm có quy ước kiến trúc và test reducer/selector/effect.

Ngược lại, nếu chỉ có một form editor một trang, một GET và một spinner, **Signals + component HTTP/resource** thường đủ. **NgRx không tự làm app nhanh, không tự cache đúng, cũng không tự loại race** nếu thiết kế action/effect sai.

### Đặt câu hỏi bằng dữ kiện, không phải số component

| Dấu hiệu | Chưa đủ để dùng NgRx | Thực sự cần làm rõ |
| --- | --- | --- |
| Component dài 800 dòng | Tách UI/helper trước | Có nhiều owner và bất biến state không? |
| Hai widget cùng GET | Share/cache API có thể đủ | Có cần nhiều điểm ghi state không? |
| Nhiều callback và subscription | Có thể tách service | Có cần action log và reducer thuần không? |
| Phải nhớ filter qua Back | URL thường hợp lý | Filter đã có nguồn sự thật chưa? |
| Giao dịch qua nhiều màn hình | Đáng cân nhắc feature store | Chính sách transaction và owner là gì? |
| Multi-tenant ứng dụng | Store giúp chia sẻ có kiểm soát | Scope/cache reset theo tenant đã rõ chưa? |

## 6. Chọn feature key và biên giới public

Một feature NgRx cần **key duy nhất và ổn định** để Store truy cập đúng slice.

~~~typescript
// catalog-state.model.ts
export const CATALOG_FEATURE_KEY = 'catalog' as const;

export type CatalogQuery = {
  keyword: string;
  category: string;
  page: number;
};

export type Product = {
  id: string;
  name: string;
  price: number;
};

export type CatalogResponse = {
  items: readonly Product[];
  total: number;
};
~~~

**Key** thể hiện domain slice, không phải một từ tùy ý ghép route: **catalog**, **orders**, **cart** rõ hơn các tên **data**, **common**, **globalThings**. Với nhiều ứng dụng hoặc microfrontend cùng một Store, cần tránh trùng feature key.

### Giữ một đường update có chủ ý

~~~text
UI / Router / Application session
          |
          v
CatalogActions (intent/outcome)
          |
          +----> catalogReducer
          |           |
          |           v
          |      Store.catalog
          |           |
          |           v
          |      selectors / selectSignal
          |           |
          |           v
          |        UI reads
          |
          +----> CatalogEffects -> API -> outcome action
~~~

Không cho component **gọi reducer**, **sửa entities object trực tiếp** hoặc tự phát một outcome **searchSucceeded** với dữ liệu tùy ý. Điều đó là quyền của data/effect hoặc một cơ chế được kiểm soát.

### Feature public API nên nhỏ

Ví dụ các tên xuất từ feature:

- **CatalogActions.searchRequested**, **CatalogActions.productSelected**, **CatalogActions.reset**.
- **selectCatalogView**, **selectCatalogSelectedProduct**, **selectCatalogResultCount**.
- Một facade cung cấp **search(query)** nếu muốn che giấu request ID và normalization.

Đừng export mọi cấu trúc nội bộ chỉ vì **createFeature** có generated selectors. Một feature có thể giữ các helper chi tiết ở phạm vi nội bộ, công khai selector ổn định theo ngữ nghĩa nghiệp vụ.


## 7. Thiết kế state shape: data, query, request và selection

Ta xây một **catalog feature** hiển thị một tìm kiếm hiện hành. Người dùng thay keyword/category/page, chọn sản phẩm và làm mới kết quả. Một GET mới có quyền thay GET trước; dữ liệu của GET cũ không được ghi đè lượt mới.

### 7.1. Chuẩn hóa query và tạo key ổn định

~~~typescript
// catalog-query.ts
import type { CatalogQuery } from './catalog-state.model';

export function normalizeCatalogQuery(input: CatalogQuery): CatalogQuery {
  return {
    keyword: input.keyword.trim(),
    category: input.category.trim() || 'all',
    page: Number.isInteger(input.page) && input.page >= 1
      ? input.page
      : 1,
  };
}

export function catalogQueryKey(input: CatalogQuery): string {
  const q = normalizeCatalogQuery(input);

  return JSON.stringify([
    q.keyword,
    q.category,
    q.page,
  ]);
}
~~~

Một **key** chứa tất cả chiều ảnh hưởng response. Không loại **page**, **sort** hoặc **locale** nếu API dùng chúng để quyết định dữ liệu. Nếu kết quả phụ thuộc **user/tenant**, key/cache cũng phải được phân vùng theo phiên hoặc reset khi phiên đổi.

### 7.2. Request state là union, không phải ba boolean

~~~typescript
// catalog-state.model.ts — tiếp phần kiểu đã khai báo
export type CatalogLoadState =
  | { status: 'idle' }
  | {
      status: 'loading';
      queryKey: string;
      requestId: number;
    }
  | {
      status: 'success';
      queryKey: string;
      ids: readonly string[];
      total: number;
      receivedAt: number;
    }
  | {
      status: 'error';
      queryKey: string;
      requestId: number;
      message: string;
    };

export type CatalogFeatureState = {
  query: CatalogQuery;
  load: CatalogLoadState;
  entities: Readonly<Record<string, Product>>;
  selectedProductId: string | null;
};

export const initialCatalogState: CatalogFeatureState = {
  query: {
    keyword: '',
    category: 'all',
    page: 1,
  },
  load: { status: 'idle' },
  entities: {},
  selectedProductId: null,
};
~~~

**Vì sao tách entities và load?**

- **query** cho biết truy vấn hiện hành theo tiêu chí nghiệp vụ.
- **load** cho biết status của lượt GET hiện hành và danh sách **ids** được trả về cho truy vấn ấy.
- **entities** là từ điển các DTO theo ID, giúp selector nhận sản phẩm mà không lưu nhiều bản sao array ở các field khác nhau.
- **selectedProductId** là một lựa chọn chia sẻ trong feature, không phải toàn bộ đối tượng Product được sao chép thêm một lần.

**Trạng thái success với ids = []** là kết quả thành công nhưng rỗng. Nó khác **idle** khi chưa có query và **error** khi API thất bại.

Một thiết kế đơn giản như trên giữ đúng **một truy vấn đang chọn**. Nếu feature phải cache nhiều query đồng thời, cần thêm **queriesByKey** thay vì một **load** chung. Không cố biến một slice current-query thành cache đa key chỉ bằng việc giữ entities.

### 7.3. Những bất biến của feature

1. **load.loading.queryKey** luôn biểu thị query của request đang chờ.
2. Kết quả chỉ được nhận nếu **requestId và queryKey** trùng request đang loading.
3. **selectedProductId** chỉ được chọn từ kết quả đã tải hợp lệ (theo chính sách ví dụ).
4. Selector **resultCount** lấy số ID của result hiện hành, không lấy tổng số entity từng được cache.
5. **Reset** xóa selection, kết quả và entities theo scope session nếu cần, không giữ data user cũ.
6. Reducer luôn trả **object mới khi có thay đổi**, không mutate state trước.

Một số bất biến có thể bảo vệ bằng TypeScript union, số khác phải được thực thi trong reducer/test.

## 8. Action contract: ý định và outcome có nghĩa nghiệp vụ

Action nên mô tả việc **đã xảy ra hoặc được yêu cầu**, không mô tả chi tiết mutable field cần set.

~~~typescript
// catalog.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import type {
  CatalogQuery,
  CatalogResponse,
} from './catalog-state.model';

export const CatalogActions = createActionGroup({
  source: 'Catalog',
  events: {
    'Search Requested': props<{
      query: CatalogQuery;
      requestId: number;
    }>(),
    'Search Succeeded': props<{
      query: CatalogQuery;
      requestId: number;
      response: CatalogResponse;
      receivedAt: number;
    }>(),
    'Search Failed': props<{
      query: CatalogQuery;
      requestId: number;
      message: string;
    }>(),
    'Product Selected': props<{ id: string }>(),
    'Selection Cleared': emptyProps(),
    'Reset': emptyProps(),
  },
});
~~~

Action creators tương ứng: **searchRequested**, **searchSucceeded**, **searchFailed**, **productSelected**, **selectionCleared**, **reset**.

### Vì sao action outcome phải mang lại query và requestId?

Giả sử:

~~~text
0 ms:  searchRequested(A, requestId=11)
50 ms: searchRequested(B, requestId=12)
120ms: response B thành công
200ms: response A xuất hiện trễ từ một nguồn không hợp tác hủy
~~~

Chỉ có **response data** không đủ để quyết định có cập nhật state không. **queryKey** xác định tập dữ liệu, còn **requestId** xác định lượt tải hiện hành của cùng tập dữ liệu. Đây là hai ranh giới khác nhau.

Trong ví dụ Effect ở phần sau, **switchMap** đã unsubscribe HTTP A khi B được yêu cầu. Reducer vẫn giữ **requestId guard** để bảo vệ chống các outcome đến muộn từ nguồn khác, thao tác thủ công hoặc thay đổi concurrency trong tương lai.

### Ai được phát outcome action?

- **Search Requested**: từ UI/Router/facade khi có một ý định tìm kiếm.
- **Search Succeeded/Failed**: từ Effect/data boundary sau HTTP.
- **Product Selected**: từ widget danh sách khi người dùng chọn một ID hợp lệ.
- **Reset**: từ owner session/feature khi kết thúc phạm vi dữ liệu.

Tách ý định và outcome giúp điều tra bug dễ hơn. Không để widget tự dispatch **searchSucceeded** chỉ để “đổ vài dòng vào bảng”.

## 9. Reducer thuần: cập nhật đúng feature và loại response cũ

~~~typescript
// catalog.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

import { CatalogActions } from './catalog.actions';
import {
  CATALOG_FEATURE_KEY,
  initialCatalogState,
} from './catalog-state.model';
import type {
  CatalogFeatureState,
  Product,
} from './catalog-state.model';
import {
  catalogQueryKey,
  normalizeCatalogQuery,
} from './catalog-query';

function isCurrentRequest(
  state: CatalogFeatureState,
  queryKey: string,
  requestId: number,
): boolean {
  return (
    state.load.status === 'loading' &&
    state.load.queryKey === queryKey &&
    state.load.requestId === requestId
  );
}

export const catalogReducer = createReducer(
  initialCatalogState,

  on(CatalogActions.searchRequested, (
    state,
    { query, requestId },
  ): CatalogFeatureState => {
    const normalized = normalizeCatalogQuery(query);

    if (!normalized.keyword) {
      return {
        ...state,
        query: normalized,
        selectedProductId: null,
        load: { status: 'idle' },
      };
    }

    return {
      ...state,
      query: normalized,
      selectedProductId: null,
      load: {
        status: 'loading',
        queryKey: catalogQueryKey(normalized),
        requestId,
      },
    };
  }),

  on(CatalogActions.searchSucceeded, (
    state,
    { query, requestId, response, receivedAt },
  ): CatalogFeatureState => {
    const queryKey = catalogQueryKey(query);

    if (!isCurrentRequest(state, queryKey, requestId)) {
      return state;
    }

    const nextEntities: Record<string, Product> = {
      ...state.entities,
    };

    for (const product of response.items) {
      nextEntities[product.id] = product;
    }

    return {
      ...state,
      entities: nextEntities,
      load: {
        status: 'success',
        queryKey,
        ids: response.items.map((item) => item.id),
        total: response.total,
        receivedAt,
      },
    };
  }),

  on(CatalogActions.searchFailed, (
    state,
    { query, requestId, message },
  ): CatalogFeatureState => {
    const queryKey = catalogQueryKey(query);

    if (!isCurrentRequest(state, queryKey, requestId)) {
      return state;
    }

    return {
      ...state,
      load: {
        status: 'error',
        queryKey,
        requestId,
        message,
      },
    };
  }),

  on(CatalogActions.productSelected, (
    state,
    { id },
  ): CatalogFeatureState => {
    // Selection chỉ hợp lệ nếu ID có trong result hiện hành.
    if (
      state.load.status !== 'success' ||
      !state.load.ids.includes(id)
    ) {
      return state;
    }

    if (state.selectedProductId === id) return state;

    return {
      ...state,
      selectedProductId: id,
    };
  }),

  on(CatalogActions.selectionCleared, (
    state,
  ): CatalogFeatureState => ({
    ...state,
    selectedProductId: null,
  })),

  on(CatalogActions.reset, (): CatalogFeatureState => ({
    ...initialCatalogState,
    query: { ...initialCatalogState.query },
    load: { status: 'idle' },
    entities: {},
  })),
);

export const catalogFeature = createFeature({
  name: CATALOG_FEATURE_KEY,
  reducer: catalogReducer,
});
~~~

**Giải thích lựa chọn:**

- **on(searchRequested)** làm status loading trước khi HTTP chạy; UI có thể render spinner ngay sau action.
- **isCurrentRequest** yêu cầu **cả queryKey lẫn requestId**. Response cũ cùng query nhưng ID khác sẽ bị bỏ.
- **entities** được tạo bản sao; không **state.entities[id] = product** trực tiếp.
- **selectedProductId** reset khi query mới xuất hiện. Đây là quy tắc ví dụ, không phải yêu cầu chung mọi sản phẩm.
- **reset** tạo state mới và xóa entities. Việc reset không tự hủy HTTP; Effect phải có teardown tương ứng.
- Reducer **không gọi Date.now()**, **không gọi HttpClient**, **không phát action** và **không đọc Router**. Giá trị **receivedAt** đến từ action outcome để reducer thuần và test có thể kiểm soát.

### Trường hợp cùng query được refresh hai lần

Nếu user đang ở query A và nhấn refresh hai lần:

~~~text
searchRequested(A, id=31) -> loading(A,31)
searchRequested(A, id=32) -> loading(A,32)
searchSucceeded(A, id=31) -> ignored
searchSucceeded(A, id=32) -> success(A)
~~~

Chỉ so **queryKey** sẽ không đủ. Guard theo **requestId** là điều kiện chính xác. Với nguồn HTTP cold và switchMap, lượt 31 thường bị hủy; guard vẫn bảo vệ state trong trường hợp callback khác hoặc action bị phát muộn.

### Giá trị entity dùng chung cần quy tắc version

Ví dụ trên cho phép một search success mới ghi Product vào **entities**. Nếu về sau có **detail endpoint** hay **giá cập nhật bằng WebSocket**, không được để một response list cũ không có đủ field ghi đè bản detail mới. Lúc ấy nên tách **entity ownership** và định nghĩa merge/version theo DTO, hoặc dùng **@ngrx/entity** và chính sách cập nhật hợp lệ. **createEntityAdapter** giúp quản lý collection, nhưng không tự giải quyết version/freshness/conflict.

## 10. Selectors: public read model, không để component đọc cấu trúc nội bộ

**createFeature** sinh các selectors cơ bản theo trường state. Có thể kết hợp bằng **createSelector** để export view model ổn định theo nghiệp vụ.

~~~typescript
// catalog.selectors.ts
import { createSelector } from '@ngrx/store';
import { catalogFeature } from './catalog.reducer';

export const selectCatalogView = createSelector(
  catalogFeature.selectQuery,
  catalogFeature.selectLoad,
  catalogFeature.selectEntities,
  (query, load, entities) => {
    const items =
      load.status === 'success'
        ? load.ids
            .map((id) => entities[id])
            .filter((product) => product !== undefined)
        : [];

    return {
      query,
      status: load.status,
      items,
      error:
        load.status === 'error'
          ? load.message
          : null,
      total:
        load.status === 'success'
          ? load.total
          : 0,
    };
  },
);

export const selectCatalogResultCount = createSelector(
  catalogFeature.selectLoad,
  (load) =>
    load.status === 'success'
      ? load.ids.length
      : 0,
);

export const selectCatalogSelectedProduct = createSelector(
  catalogFeature.selectSelectedProductId,
  catalogFeature.selectEntities,
  (id, entities) =>
    id ? entities[id] ?? null : null,
);
~~~

**ResultCount** là số ID của query hiện hành, **không phải** Object.keys(entities).length; entities có thể giữ DTO từ nhiều query trước, kể cả khi UI đang chọn query khác.

Selectors tạo ra view model từ một source of truth và được memoize theo inputs. Tuy nhiên, một selector tạo array mới khi input đổi vẫn có thể khiến consumer render lại; nên giữ state normalized, bất biến và tránh tạo object không cần thiết ở mọi nơi.

### Đọc selector bằng Signals trong component

~~~typescript
// catalog-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { Store } from '@ngrx/store';

import { CatalogActions } from './catalog.actions';
import {
  selectCatalogView,
  selectCatalogResultCount,
} from './catalog.selectors';
import { CatalogFacade } from './catalog.facade';

@Component({
  standalone: true,
  selector: 'app-catalog-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './catalog-page.html',
})
export class CatalogPageComponent {
  private readonly store = inject(Store);
  private readonly facade = inject(CatalogFacade);

  readonly view = this.store.selectSignal(selectCatalogView);
  readonly count = this.store.selectSignal(
    selectCatalogResultCount,
  );

  readonly keywordInput = signal('');

  search(): void {
    this.facade.search({
      keyword: this.keywordInput(),
      category: 'all',
      page: 1,
    });
  }

  selectProduct(id: string): void {
    this.store.dispatch(CatalogActions.productSelected({ id }));
  }
}
~~~

**Store.selectSignal(selector)** cho Angular component đọc một Signal dựa trên selector. NgRx vẫn là owner của feature state; **keywordInput** là bản nháp cục bộ (những ký tự user đang gõ), không bị đẩy vào Store từng keystroke khi sản phẩm chỉ commit lúc nhấn Tìm.

~~~html
<label for="catalog-keyword">Tìm sản phẩm</label>
<input
  id="catalog-keyword"
  #queryInput
  type="search"
  [value]="keywordInput()"
  (input)="keywordInput.set(queryInput.value)"
/>

<button type="button" (click)="search()">Tìm</button>

@let state = view();

@switch (state.status) {
  @case ('idle') {
    <p>Nhập từ khóa để tìm sản phẩm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tìm "{{ state.query.keyword }}"...</p>
  }
  @case ('error') {
    <p role="alert">{{ state.error }}</p>
    <button type="button" (click)="search()">Thử lại</button>
  }
  @case ('success') {
    <p>Trả về {{ count() }} mục trong trang này.</p>
    @if (state.items.length === 0) {
      <p>Không có sản phẩm phù hợp.</p>
    } @else {
      <ul>
        @for (item of state.items; track item.id) {
          <li>
            <button
              type="button"
              (click)="selectProduct(item.id)"
            >
              {{ item.name }} — {{ item.price }}
            </button>
          </li>
        }
      </ul>
    }
  }
}
~~~

**Trạng thái error không bị đổi thành success([])**; người dùng được báo lỗi và có nút retry. Khi query mới được dispatch, reducer chuyển ngay sang **loading** và dữ liệu query trước không được coi là kết quả chắc chắn của query mới.

Nếu muốn **giữ dữ liệu cũ khi refresh cùng query**, hãy thêm nhánh **refreshing** kèm snapshot và dấu hiệu stale trong union, không chỉ giữ array cũ rồi tự nhận là success mới.

## 11. Facade cấp requestId và chuẩn hóa input

Một vấn đề cần giải quyết khi nhiều widget có thể phát **searchRequested** là **ai cấp requestId**. Nếu mỗi component có bộ đếm riêng bắt đầu từ 1, các lượt cùng query có thể trùng ID.

Một lựa chọn là **một service cấp ID theo phạm vi ứng dụng/phiên** và một facade cho feature:

~~~typescript
// request-sequence.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class RequestSequence {
  private sequence = 0;

  next(): number {
    return ++this.sequence;
  }
}
~~~

~~~typescript
// catalog.facade.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

import { CatalogActions } from './catalog.actions';
import type { CatalogQuery } from './catalog-state.model';
import { normalizeCatalogQuery } from './catalog-query';
import { RequestSequence } from './request-sequence.service';

@Injectable()
export class CatalogFacade {
  private readonly store = inject(Store);
  private readonly ids = inject(RequestSequence);

  search(input: CatalogQuery): void {
    const query = normalizeCatalogQuery(input);

    this.store.dispatch(CatalogActions.searchRequested({
      query,
      requestId: this.ids.next(),
    }));
  }

  reset(): void {
    this.store.dispatch(CatalogActions.reset());
  }
}
~~~

**RequestSequence** dùng root DI để ID tăng trong cùng ứng dụng/phiên; khi feature route được tạo lại, bộ đếm không tự khởi động từ 1 trong lúc Store có thể còn tồn tại. Đây là **ID của client state transition**, không phải mã transaction hay một chứng thực bảo mật. Với hệ thống phân tán hoặc request theo nhiều tab/phiên, định nghĩa correlation/transaction ID riêng.

Không phải mọi feature đều cần facade. Khi action có payload đơn giản và component có quyền dispatch rõ ràng, direct dispatch có thể đủ. Facade hữu ích khi cần **normalize/validation/requestId/invariants** chung cho nhiều consumer.


## 12. Effect HTTP: ai thực hiện request và ai hủy?

Reducer chỉ xử lý state đồng bộ; **Effect** nhận action và thực hiện I/O. Ví dụ catalog chỉ có **một query hiện hành**, do vậy khi user tìm B sau A, HTTP của A không còn cần cho current-query screen. **switchMap** phù hợp.

### 12.1. Data service độc lập với Store

~~~typescript
// catalog.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

import type {
  CatalogQuery,
  CatalogResponse,
} from './catalog-state.model';

@Injectable({ providedIn: 'root' })
export class CatalogApi {
  private readonly http = inject(HttpClient);

  search(query: CatalogQuery) {
    return this.http.get<CatalogResponse>('/api/products', {
      params: {
        q: query.keyword,
        category: query.category,
        page: String(query.page),
      },
    });
  }
}
~~~

**CatalogApi** biết HTTP endpoint và DTO, **không** đọc trực tiếp Store hoặc phát hành động ứng dụng. Nếu API đổi URL, chỉ data boundary đổi. Nếu test cần trả một Observable giả, có thể mock **CatalogApi** thay vì dựng cả Router.

### 12.2. Effect: searchRequested → success/failed

~~~typescript
// catalog.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';

import {
  EMPTY,
  catchError,
  map,
  of,
  switchMap,
  takeUntil,
} from 'rxjs';

import { CatalogActions } from './catalog.actions';
import { CatalogApi } from './catalog.api';
import { normalizeCatalogQuery } from './catalog-query';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.searchRequested),

      // Một truy vấn hiện hành: truy vấn mới thay truy vấn cũ.
      switchMap(({ query, requestId }) => {
        const normalized = normalizeCatalogQuery(query);

        // Query rỗng: reducer đã chuyển state về idle.
        // switchMap cũng unsubscribe inner của query trước.
        if (!normalized.keyword) return EMPTY;

        return this.api.search(normalized).pipe(
          map((response) =>
            CatalogActions.searchSucceeded({
              query: normalized,
              requestId,
              response,
              receivedAt: Date.now(),
            }),
          ),

          // catchError phải ở trong inner để lần search
          // thất bại không giết cả stream action.
          catchError(() =>
            of(CatalogActions.searchFailed({
              query: normalized,
              requestId,
              message: 'Không tải được danh mục sản phẩm.',
            })),
          ),

          // Reset/logout dừng request đang pending,
          // không chờ một searchRequested mới mới hủy.
          takeUntil(
            this.actions$.pipe(
              ofType(CatalogActions.reset),
            ),
          ),
        );
      }),
    ),
  );
}
~~~

**Tại sao có cả switchMap lẫn takeUntil(reset)?**

- **switchMap** hủy GET A khi một **searchRequested(B)** tới; cả khi B rỗng, A bị hủy.
- **takeUntil(reset)** dừng GET đang chờ khi owner session/feature phát **reset**, dù không có yêu cầu tìm kiếm mới.
- **Reducer requestId guard** bảo vệ quyền ghi state nếu outcome cũ vẫn đến từ một nguồn khác hoặc một Effect trong tương lai dùng policy khác.
- **catchError** chuyển lỗi HTTP thành một action có ý nghĩa nghiệp vụ, không đưa raw server error trực tiếp vào UI.

**NgRx Effects đăng ký subscription cho Effect theo scope provider**. Không nên tạo một subscription thủ công vào **actions$** trong constructor rồi bỏ qua teardown. Nếu cần side effect khác, dùng một Effect có lifetime rõ hoặc service có DestroyRef tương ứng.

### 12.3. Tại sao không dùng concatMap hoặc exhaustMap cho tìm kiếm mới-thắng-cũ?

| Toán tử | Khi A pending, B được yêu cầu | Đánh đổi |
| --- | --- | --- |
| **switchMap** | Unsubscribe A, thực hiện B | Hợp lý cho một selection/query hiện hành |
| **concatMap** | Đợi A xong mới làm B | Giữ tất cả request, có thể hiển thị chậm với search |
| **mergeMap** | A và B chạy song song | Cần requestId guard; có thể tốn HTTP |
| **exhaustMap** | B bị bỏ qua khi A pending | Không phù hợp khi người dùng kỳ vọng B thắng |

Nếu feature cần **nhiều key/entity đồng thời**, một global switchMap trên action **loadProduct(id)** sẽ hủy P-1 khi P-2 được yêu cầu. Lúc đó cần **state theo key** và policy hủy/dedup **cho từng key**, không máy móc áp chính Effect trên.

### 12.4. Không chuyển chính sách cancel của GET sang thao tác ghi

Một thao tác **Submit Order** có thể đã được server xử lý dù Observable HTTP bị unsubscribe. Nếu user nhấn lần hai, dùng switchMap để hủy lần trước không chứng minh transaction trước chưa xảy ra. Với ghi quan trọng, cần **idempotency key phía server**, chiến lược queue/chống duplicate và reconciliation outcome.

**Feature Store** giúp thể hiện state giao dịch, nhưng **không biến cancel HTTP ở client thành rollback server**.

## 13. Đăng ký Store và feature ở đúng phạm vi

Trong Angular standalone, thường có **một root Store** và các feature slice được đăng ký bởi provider phù hợp.

### 13.1. Root: hạ tầng Store/Effects, Router và HttpClient

~~~typescript
// app.config.ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideEffects } from '@ngrx/effects';
import { provideStore } from '@ngrx/store';

import { routes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideRouter(routes),
    provideHttpClient(),
    provideStore(),
    provideEffects(),
  ],
};
~~~

**provideStore()** tạo hạ tầng NgRx Store. Các feature có thể đăng ký sau đó bằng **provideState**; **provideEffects** đăng ký Effects trong phạm vi phù hợp. Ứng dụng có thể có reducers/effects root riêng nếu chúng là app-wide; ví dụ này để trống ở root nhằm làm rõ feature lazy registration.

### 13.2. Feature route: provideState, provideEffects và facade

~~~typescript
// app.routes.ts
import type { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { catalogFeature } from './catalog/catalog.reducer';
import { CatalogEffects } from './catalog/catalog.effects';
import { CatalogFacade } from './catalog/catalog.facade';

export const routes: Routes = [
  {
    path: 'catalog',
    providers: [
      provideState(catalogFeature),
      provideEffects(CatalogEffects),
      CatalogFacade,
    ],
    loadComponent: () =>
      import('./catalog/catalog-page.component').then(
        (module) => module.CatalogPageComponent,
      ),
  },
];
~~~

Ở đây, owner của **feature slice** được thể hiện ở boundary của catalog: những route/consumer trong phạm vi đó biết action/selector của catalog. **CatalogFacade** thuộc route injector; **RequestSequence** thuộc root để bảo đảm ID không reset cùng mỗi instance facade.

**Những điều cấu hình này KHÔNG có nghĩa:**

1. Không tạo một Store độc lập cho từng lần mở trang catalog. NgRx Store vẫn là hạ tầng dùng chung theo app; slice có key **catalog**.
2. Không bảo đảm feature state bị **reset ngay lúc component rời route**. Route injector có thể được giữ/tái sử dụng tùy Router/lazy loading/route reuse và phiên bản. Điều cần reset phải do owner quy định bằng action.
3. Không tự đăng ký cùng key cho **hai panel độc lập** mà mỗi panel có data riêng; state cần byPanelId hoặc instance-scoped store.
4. Không tự bảo đảm data cache theo user/tenant hoặc SSR request. Cần phân vùng dữ liệu, reset và policy phù hợp.

### 13.3. Nếu nhiều route cần cùng catalog state?

Ví dụ **/catalog** và **/products/:id** cùng cần selection/cache sản phẩm:

- Có thể đăng ký feature ở **route parent chung** hoặc tầng ứng dụng phù hợp để cả hai có khả năng dùng slice khi nó đã được đăng ký.
- Nếu chỉ phần **catalog query** thuộc trang catalog nhưng **product entity cache** cần nhiều route, tách hai owner/slice hoặc đưa entity cache vào data layer chia sẻ.
- Không để component của một route cần selector feature chưa được đăng ký chỉ vì người dùng “thường” đến từ catalog trước. **Deep-link trực tiếp** cũng phải hoạt động.

Ví dụ route parent:

~~~typescript
import type { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

export const productAreaRoutes: Routes = [
  {
    path: '',
    providers: [
      provideState(catalogFeature),
      provideEffects(CatalogEffects),
      CatalogFacade,
    ],
    children: [
      {
        path: 'catalog',
        loadComponent: () =>
          import('./catalog-page.component').then(
            (m) => m.CatalogPageComponent,
          ),
      },
      {
        path: 'products/:id',
        loadComponent: () =>
          import('./product-detail.component').then(
            (m) => m.ProductDetailComponent,
          ),
      },
    ],
  },
];
~~~

Đoạn này minh họa **providers tại route parent**, không tự chứng minh parent route sẽ được destroy sau khi người dùng rời area. Nếu feature bị cần bởi các route ngoài parent, hoặc lazy registration không đồng bộ với lúc selector được tiêu thụ, đặt provider ở phạm vi rõ hơn.

### 13.4. App-wide domain slice không nhất thiết đăng ký theo route

**Cart** có thể được header, product page và checkout tiêu thụ. Nếu đăng ký cart slice chỉ tại checkout, header được render trước checkout có thể đọc selector khi feature chưa đăng ký.

Với một domain thật sự app-wide:

~~~typescript
import { provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

export const appStoreProviders = [
  provideStore(),
  provideState(cartFeature),
  provideEffects(CartEffects),
];
~~~

Đây là mẫu khái niệm với **cartFeature/CartEffects** thuộc feature cart đã định nghĩa ở nơi khác. Nếu cả app.config và appStoreProviders cùng dùng **provideStore()**, không được đăng ký root Store hai lần; chọn **một cách cấu hình root**. Feature key cũng chỉ nên được đăng ký trong scope đã định, tránh duplicate registration.

## 14. Vòng đời state không đồng nhất vòng đời route

Đây là điểm dễ sai nhất khi nói “owner rõ”.

~~~text
App bootstrap
  -> NgRx root Store hoạt động

Đi vào route catalog lần 1
  -> route/feature provider có thể đăng ký catalog slice
  -> CatalogEffects lắng nghe actions
  -> UI dispatch searchRequested

Rời catalog
  -> component hiện tại có thể bị destroy
  -> nhưng route injector, feature registration và cache
     KHÔNG nhất thiết bị hủy/reset ngay tại thời điểm ấy

Đăng nhập user khác
  -> feature state chỉ an toàn nếu session owner đã
     reset/clear dữ liệu cũ và dừng request cũ
~~~

**Đặt state trong feature không có nghĩa session reset được tự động hóa.** Phải xác định *event nào kết thúc quyền dùng dữ liệu*.

### 14.1. Reset theo sự kiện owner

Một phiên app có thể dispatch **CatalogActions.reset()** khi:

- Người dùng logout.
- Đổi tenant/workspace.
- Quyền truy cập feature bị thu hồi.
- Một workflow kết thúc và state không còn được giữ theo chính sách.

Với dữ liệu nhạy cảm, **reset cần xảy ra trước khi hiển thị dữ liệu của phiên mới**. HTTP đang pending phải bị hủy hoặc kết quả muộn phải bị loại. Ví dụ Effect ở phần 12 dừng GET khi thấy **CatalogActions.reset**; reducer xóa entities/selection.

### 14.2. Route leave không luôn cần reset

Nếu user rời **/catalog** để mở **/products/P-1** rồi quay lại, việc giữ một bộ lọc vừa tìm có thể là UX mong muốn. Reset trên **ngOnDestroy của mọi component** sẽ xóa quá sớm, nhất là khi cùng feature có các view khác còn sử dụng state.

Mặt khác, nếu một editor chứa draft nhạy cảm phải bị xóa khi rời màn hình, đừng dựa vào một root NgRx slice không có action clear. Tách **draft local** hoặc dispatch **discardDraft** ở boundary hoàn thành/hủy workflow có chủ đích.

### 14.3. Route reuse/lazy provider

Route-level providers được quản lý bởi **EnvironmentInjector** của Router. Việc injector tồn tại bao lâu tùy cấu hình Router, chính sách reuse/lazy load và bản Angular; không được suy luận **rời URL ⇒ provider destroyed ⇒ feature slice wiped** trong mọi trường hợp. Kiểm thử hành vi với router thực của ứng dụng, đặc biệt khi muốn unload/reset lazy feature.

### 14.4. Multiple app sessions và SSR

Trong SSR, mỗi request HTTP cần phạm vi injector/state phù hợp với request đó. Không giữ state riêng tư trong một **singleton module-scope JS object** dùng chung qua mọi SSR request. Khi hydrate ở browser, phải phân biệt dữ liệu công khai có thể transfer với dữ liệu cá nhân cần kiểm soát.

NgRx Store không tự bảo vệ dữ liệu nhạy cảm khi cache. **Server luôn phải kiểm tra quyền**; client phải xoá cache/feature state khi session đổi.

## 15. URL state, component draft và feature domain state cùng tồn tại thế nào?

Một ví dụ tìm kiếm theo URL:

~~~text
URL: /catalog?keyword=angular&page=2
       |
       v
ActivatedRoute.queryParamMap
       |
       v
parse + normalize CatalogQuery
       |
       v
CatalogFacade.search(query)
       |
       v
NgRx Catalog state: query + request + results
       |
       v
selectCatalogView -> UI
~~~

**URL** là nguồn sự thật cho query khi có yêu cầu bookmark/back/forward. Feature Store giữ **request state/result** của query được chọn, nhưng không nên lại tự điều hướng URL hai chiều bằng nhiều effect đọc-ghi lẫn nhau mà không có guard.

### 15.1. Một boundary chuyển URL thành action

~~~typescript
// catalog-route-query.component.ts (minh họa trong một route owner)
import {
  Component,
  DestroyRef,
  inject,
} from '@angular/core';
import { ActivatedRoute, RouterOutlet } from '@angular/router';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

import { CatalogFacade } from './catalog.facade';
import { normalizeCatalogQuery } from './catalog-query';

@Component({
  standalone: true,
  selector: 'app-catalog-route-owner',
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
export class CatalogRouteOwnerComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly facade = inject(CatalogFacade);
  private readonly destroyRef = inject(DestroyRef);

  constructor() {
    this.route.queryParamMap.pipe(
      map((params) =>
        normalizeCatalogQuery({
          keyword: params.get('keyword') ?? '',
          category: params.get('category') ?? 'all',
          page: Number(params.get('page') ?? 1),
        }),
      ),
      distinctUntilChanged(
        (a, b) =>
          a.keyword === b.keyword &&
          a.category === b.category &&
          a.page === b.page,
      ),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((query) => {
      this.facade.search(query);
    });
  }
}
~~~

Component đã import **RouterOutlet** và khai báo **imports: [RouterOutlet]** vì template chứa **router-outlet**. Đây là minh họa boundary **URL → action**; ứng dụng cần cung cấp route children phù hợp để outlet hiển thị view.

Trong thiết kế này **CatalogPageComponent** không nên đồng thời gọi **facade.search** cho mỗi thay đổi input rồi lại cập nhật URL để trigger thêm action lần nữa. Chọn một luồng:

1. UI commit search bằng **router.navigate(queryParams)**.
2. Route owner quan sát URL đã đổi.
3. Route owner dispatch một **searchRequested**.
4. Effect/Store cập nhật data.

### 15.2. Raw draft khác committed query

~~~typescript
readonly rawKeyword = signal('');

// Khi người dùng nhấn Enter:
// router.navigate(... keyword: rawKeyword().trim())
~~~

**rawKeyword** có thể đang chứa “ ang ” trong khi URL/Store vẫn có “angular” là query đã commit. Đây là hai trạng thái **khác ý nghĩa**, không phải hai bản sao cần đồng bộ hoàn toàn từng ký tự.

### 15.3. Khi cần tránh tìm kiếm lặp với cùng query

Nếu route query không đổi nhưng user bấm **Làm mới**, hành động vẫn cần một **requestId mới**. Đừng giả tạo query key khác để ép reload. Facade có thể cung cấp **refreshCurrent()** đọc selector hiện tại rồi dispatch **searchRequested** mới với cùng query. Tách *chọn query* và *làm mới dữ liệu* nếu workflow phức tạp hơn, nhưng cả hai cần có owner rõ.


## 16. Một feature key không tự biểu diễn nhiều phiên độc lập

**NgRx Store là shared application state**. Nếu một ứng dụng có hai tab catalog độc lập ở cùng màn hình, cả hai dispatch tới **CatalogActions.searchRequested** của một feature **catalog**, selection của panel B sẽ thay selection của panel A.

Khi phải quản lý nhiều instance, có hai lựa chọn chính.

### 16.1. Giữ UI state ở từng panel, chia sẻ data cache

~~~text
CatalogPanel A               CatalogPanel B
  local query = "angular"       local query = "rxjs"
         |                            |
         +--------- shared ----------+
                       |
           ProductDataCacheService
              keyed by query
                       |
                 HttpClient GET
~~~

Mỗi panel có **Signal local** hoặc **component-provided SignalStore**, trong khi dữ liệu máy chủ có thể dùng cache chung theo key. Giải pháp này hợp lý khi chỉ cần dedup GET mà không có workflow domain xuyên panel.

### 16.2. Nếu nhiều panel thật sự cần vào NgRx: thêm panelId

~~~typescript
type PanelRequestState =
  | { status: 'idle' }
  | {
      status: 'loading';
      requestId: number;
      query: CatalogQuery;
    }
  | {
      status: 'success';
      query: CatalogQuery;
      ids: readonly string[];
    }
  | {
      status: 'error';
      query: CatalogQuery;
      message: string;
    };

type DashboardFeatureState = {
  panels: Readonly<Record<string, PanelRequestState>>;
};

const initialDashboardState: DashboardFeatureState = {
  panels: {},
};
~~~

Mỗi action liên quan panel phải có **panelId** và **requestId** của công việc đang chạy:

~~~typescript
import { createActionGroup, props } from '@ngrx/store';

export const DashboardActions = createActionGroup({
  source: 'Dashboard Catalog',
  events: {
    'Panel Search Requested': props<{
      panelId: string;
      query: CatalogQuery;
      requestId: number;
    }>(),
    'Panel Closed': props<{ panelId: string }>(),
  },
});
~~~

Reducer minh họa cập nhật đúng bucket:

~~~typescript
const dashboardReducer = createReducer(
  initialDashboardState,

  on(DashboardActions.panelSearchRequested, (
    state,
    { panelId, query, requestId },
  ): DashboardFeatureState => ({
    ...state,
    panels: {
      ...state.panels,
      [panelId]: {
        status: 'loading',
        query,
        requestId,
      },
    },
  })),

  on(DashboardActions.panelClosed, (
    state,
    { panelId },
  ): DashboardFeatureState => {
    if (!(panelId in state.panels)) return state;

    const next = { ...state.panels };
    delete next[panelId];

    return { ...state, panels: next };
  }),
);
~~~

**Đoạn này chỉ minh họa state shape và reducer cập nhật bucket**, chưa có Effect HTTP. Một implementation đầy đủ phải bảo đảm **Panel Closed** hủy request của đúng panel, reducer không nhận callback muộn, và dữ liệu bị xóa theo vòng đời panel. Nếu nhiều panel thuộc các user/tenant khác nhau trong cùng app context, **panelId không thay thế session authorization**.

**Chọn mô hình per-panel trong NgRx khi** nhiều nơi thật sự cần quan sát và dispatch action theo panelId. Nếu panel state chỉ phục vụ một cây component, một service scoped tại panel sẽ gọn hơn.

## 17. Chia sẻ domain giữa các feature nhưng không phá owner

Thực tế, **catalog**, **cart** và **checkout** cùng cần Product ID và giá. Điều đó **không có nghĩa** ba feature nên ghi vào cùng một object có cấu trúc nội bộ công khai.

### 17.1. Ai sở hữu thay đổi giỏ hàng?

~~~text
CatalogPage                  ProductDetailPage
     |                               |
     +-- "Add to Cart" --------------+
                     |
                     v
               CartActions.itemAdded
                     |
                     v
               cartReducer
                     |
                     v
              Cart selectors
                     |
               Header / Checkout
~~~

**Catalog** gửi một **ý định domain** tới **Cart owner**; không được tự mutate **cart.lines**. **Cart** quyết định quantity, duplicate line policy và tổng tiền; **Catalog** chỉ biết API hành động công khai của cart.

Nếu nhóm dự án không muốn feature UI trực tiếp import action của feature khác, có thể cung cấp **CartCommands service/facade** hoặc một action integration rõ. Đừng tạo một action chung mơ hồ **SetGlobalState**.

### 17.2. Shared data không có nghĩa shared selection

Một Product có thể xuất hiện trong:

- Kết quả tìm kiếm catalog.
- Chi tiết sản phẩm.
- Đề xuất sản phẩm liên quan.
- Một dòng giỏ hàng.

**Product ID là shared domain identity**, còn **selectedProductId** của catalog thường thuộc catalog page. **Quantity** thuộc cart. **Product detail data** có thể thuộc query cache/service riêng để không giữ nhiều bản sao stale.

Nếu một API trả partial Product (chỉ id/name) và API khác trả full Product (mô tả/inventory), đừng **spread** payload cũ lên payload đầy đủ mà không có chính sách version/field completeness. **Normalized entities** là bước tối ưu lưu trữ, không tự làm dữ liệu nhất quán giữa nhiều nguồn.

### 17.3. Khi @ngrx/entity giúp được gì?

**@ngrx/entity** cung cấp adapter cho collection entity theo ID:

~~~typescript
import {
  createEntityAdapter,
  EntityState,
} from '@ngrx/entity';

type ProductEntityState = EntityState<Product> & {
  selectedId: string | null;
};

const productAdapter = createEntityAdapter<Product>({
  selectId: (product) => product.id,
});

const productEntityInitialState: ProductEntityState =
  productAdapter.getInitialState({
    selectedId: null,
  });

// Trong reducer:
// on(productLoaded, (state, { product }) =>
//   productAdapter.upsertOne(product, state),
// )
~~~

Adapter giúp thao tác **addOne/upsertOne/updateOne/removeOne**, quản lý IDs/entities bất biến và cung cấp selectors. Tuy nhiên:

- Nó không biết entity nào thuộc **user/tenant** nếu app không thiết kế.
- Không tự cung cấp TTL, request state hay hủy HTTP.
- Không kiểm tra payload cũ có ghi đè version mới hay không.
- Không quyết định **selectedId** của feature nào.
- Không thay được domain invariants và mutation workflow.

Dùng adapter khi collection đủ phức tạp để lợi ích normalized operations vượt chi phí thêm abstraction.

### 17.4. Session là owner của chính sách reset

Khi người dùng logout hoặc chuyển workspace, có thể cần reset nhiều feature:

~~~text
Session owner: Logout confirmed
        |
        +-- clear auth/session
        +-- reset catalog feature + cancel its GET
        +-- reset cart/checkout drafts
        +-- invalidate user-scoped data cache
        +-- navigate to login
~~~

**Reset theo owner session** là một workflow liên feature có chủ đích, không phải tùy ý xóa data từ một widget. Nếu dùng **SessionActions.loggedOut** như domain event chung, reducers và effects của các feature có thể cùng nghe event này với hợp đồng rõ ràng; ví dụ Catalog ở phần 12 sử dụng **CatalogActions.reset** do session coordinator phát.

**Thứ tự và timing cần được kiểm thử** nếu dữ liệu nhạy cảm: không đợi một GET mới tới sau logout mới xóa dữ liệu cũ. Khi session đổi, các request cũ cần bị hủy và callback/outcome trễ bị chặn.

## 18. Kiểm thử reducer và selectors không cần Angular TestBed

Reducer là hàm thuần: đưa state + action vào, nhận state mới. Đây là nơi kiểm tra **bất biến** và quyền ghi theo requestId.

### 18.1. Search Requested → Loading, rồi Success

~~~typescript
import { CatalogActions } from './catalog.actions';
import { catalogReducer } from './catalog.reducer';
import { initialCatalogState } from './catalog-state.model';

const query = {
  keyword: ' angular ',
  category: '',
  page: 1,
};

it('chuẩn hóa query và chuyển đúng request sang success', () => {
  const loading = catalogReducer(
    initialCatalogState,
    CatalogActions.searchRequested({
      query,
      requestId: 41,
    }),
  );

  expect(loading.query).toEqual({
    keyword: 'angular',
    category: 'all',
    page: 1,
  });

  expect(loading.load).toEqual({
    status: 'loading',
    queryKey: JSON.stringify(['angular', 'all', 1]),
    requestId: 41,
  });

  const success = catalogReducer(
    loading,
    CatalogActions.searchSucceeded({
      query,
      requestId: 41,
      response: {
        items: [
          { id: 'P-1', name: 'Signals', price: 100 },
        ],
        total: 1,
      },
      receivedAt: 1234,
    }),
  );

  expect(success.load.status).toBe('success');
  expect(success.entities['P-1']?.name).toBe('Signals');
  expect(initialCatalogState.entities).toEqual({});
});
~~~

Đặc biệt, reducer không được mutate **initialCatalogState.entities** khi tạo result mới. Nếu test fail ở assertion cuối, rất có thể một code path đang sửa object theo reference cũ.

### 18.2. Bỏ qua response cũ cùng query

~~~typescript
it('chỉ requestId mới có quyền ghi vào current query', () => {
  const q = {
    keyword: 'angular',
    category: 'all',
    page: 1,
  };

  const first = catalogReducer(
    initialCatalogState,
    CatalogActions.searchRequested({
      query: q,
      requestId: 7,
    }),
  );

  const second = catalogReducer(
    first,
    CatalogActions.searchRequested({
      query: q,
      requestId: 8,
    }),
  );

  const stale = catalogReducer(
    second,
    CatalogActions.searchSucceeded({
      query: q,
      requestId: 7,
      response: {
        items: [{ id: 'old', name: 'Cũ', price: 50 }],
        total: 1,
      },
      receivedAt: 500,
    }),
  );

  expect(stale).toBe(second);
  expect(stale.entities['old']).toBeUndefined();

  const latest = catalogReducer(
    stale,
    CatalogActions.searchSucceeded({
      query: q,
      requestId: 8,
      response: {
        items: [{ id: 'new', name: 'Mới', price: 60 }],
        total: 1,
      },
      receivedAt: 600,
    }),
  );

  expect(latest.load.status).toBe('success');
  expect(latest.entities['new']?.price).toBe(60);
});
~~~

**Cùng key không đồng nghĩa cùng lượt**. RequestId vẫn cần được kiểm tra nếu có refresh/cancel cùng query.

### 18.3. Bỏ qua outcome của query khác

~~~typescript
it('không để query A ghi đè khi selection đã sang B', () => {
  const a = { keyword: 'A', category: 'all', page: 1 };
  const b = { keyword: 'B', category: 'all', page: 1 };

  const afterA = catalogReducer(
    initialCatalogState,
    CatalogActions.searchRequested({
      query: a,
      requestId: 10,
    }),
  );

  const afterB = catalogReducer(
    afterA,
    CatalogActions.searchRequested({
      query: b,
      requestId: 11,
    }),
  );

  const lateA = catalogReducer(
    afterB,
    CatalogActions.searchFailed({
      query: a,
      requestId: 10,
      message: 'Lỗi A cũ',
    }),
  );

  expect(lateA).toBe(afterB);
  expect(lateA.query.keyword).toBe('B');
  expect(lateA.load.status).toBe('loading');
});
~~~

Trong thực tế switchMap đã hủy HTTP A khi B tới; test này bảo vệ thêm tầng reducer khi nguồn outcome đến muộn.

### 18.4. Selection chỉ áp dụng cho result hợp lệ

~~~typescript
it('không chọn ID ngoài kết quả của query hiện hành', () => {
  const loading = catalogReducer(
    initialCatalogState,
    CatalogActions.searchRequested({
      query: { keyword: 'angular', category: 'all', page: 1 },
      requestId: 1,
    }),
  );

  // Khi chưa có result, không chọn được.
  const ignored = catalogReducer(
    loading,
    CatalogActions.productSelected({ id: 'P-404' }),
  );

  expect(ignored.selectedProductId).toBeNull();
  expect(ignored).toBe(loading);
});
~~~

Đây là quy tắc **của ví dụ catalog**. Một editor chọn ID có sẵn từ deep link sẽ cần policy khác; không áp điều kiện **id thuộc current list** cho mọi feature một cách máy móc.

### 18.5. Reset tạo trạng thái sạch

~~~typescript
it('reset xóa cả entities và selection', () => {
  const loaded = catalogReducer(
    catalogReducer(
      initialCatalogState,
      CatalogActions.searchRequested({
        query: { keyword: 'angular', category: 'all', page: 1 },
        requestId: 1,
      }),
    ),
    CatalogActions.searchSucceeded({
      query: { keyword: 'angular', category: 'all', page: 1 },
      requestId: 1,
      response: {
        items: [{ id: 'P-1', name: 'A', price: 10 }],
        total: 1,
      },
      receivedAt: 1,
    }),
  );

  const selected = catalogReducer(
    loaded,
    CatalogActions.productSelected({ id: 'P-1' }),
  );

  const reset = catalogReducer(
    selected,
    CatalogActions.reset(),
  );

  expect(reset.load.status).toBe('idle');
  expect(reset.selectedProductId).toBeNull();
  expect(reset.entities).toEqual({});
  expect(reset.query.keyword).toBe('');
});
~~~

**Điểm test** là xóa cả dữ liệu server cache và lựa chọn có thể chứa tham chiếu tới phiên cũ. **Reset state không tự hủy HTTP**: cần kiểm tra Effect/cancellation riêng.

### 18.6. Test selector với pure projector

~~~typescript
import { selectCatalogView } from './catalog.selectors';

it('selector chỉ dựng danh sách result hiện hành', () => {
  const query = {
    keyword: 'angular',
    category: 'all',
    page: 1,
  };

  const load = {
    status: 'success' as const,
    queryKey: JSON.stringify(['angular', 'all', 1]),
    ids: ['P-2'],
    total: 1,
    receivedAt: 50,
  };

  const entities = {
    'P-1': { id: 'P-1', name: 'Cached old', price: 10 },
    'P-2': { id: 'P-2', name: 'Current', price: 20 },
  };

  const view = selectCatalogView.projector(
    query,
    load,
    entities,
  );

  expect(view.items).toEqual([
    { id: 'P-2', name: 'Current', price: 20 },
  ]);
  expect(view.total).toBe(1);
});
~~~

Selectors phải trả đúng **public read model**. Việc entities giữ P-1 từ lượt cũ không có nghĩa P-1 thuộc result đang chọn.


## 19. Kiểm thử Effect với HttpTestingController: side effect đúng owner

Kiểm thử reducer thuần chưa chứng minh **HTTP cũ được unsubscribe**, **reset hủy request**, hay **một lỗi HTTP không kết thúc stream action**. Để kiểm thử tầng Effect, dùng NgRx Store thật trong TestBed và Angular HTTP testing backend.

### 19.1. Cấu hình TestBed cho một feature

~~~typescript
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import { Store, provideStore, provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { catalogFeature } from './catalog.reducer';
import { CatalogEffects } from './catalog.effects';
import { CatalogFacade } from './catalog.facade';
import { selectCatalogView } from './catalog.selectors';

describe('Catalog feature HTTP effects', () => {
  let store: Store;
  let facade: CatalogFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(catalogFeature),
        provideEffects(CatalogEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
        CatalogFacade,
      ],
    });

    store = TestBed.inject(Store);
    facade = TestBed.inject(CatalogFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các ví dụ kiểm thử tiếp theo dùng chung setup này.
});
~~~

**Lưu ý:** Đây là **test feature provider ở TestBed scope**, không phải test route injector lifecycle. **provideState** và **provideEffects** được đăng ký tại TestBed để kiểm tra luồng action → reducer/effect → state. Nếu muốn kiểm tra lazy route registration thật, sử dụng **RouterTestingHarness** với route providers giống production, và test deep link/điều hướng riêng.

### 19.2. Dispatch search và nhận dữ liệu thành công

~~~typescript
it('search: loading -> success với đúng query', () => {
  const view = store.selectSignal(selectCatalogView);

  facade.search({
    keyword: 'angular',
    category: 'all',
    page: 1,
  });

  expect(view().status).toBe('loading');

  const request = http.expectOne(
    (req) =>
      req.url === '/api/products' &&
      req.params.get('q') === 'angular' &&
      req.params.get('page') === '1',
  );

  request.flush({
    items: [
      { id: 'P-1', name: 'Signals', price: 100 },
    ],
    total: 1,
  });

  const result = view();
  expect(result.status).toBe('success');
  expect(result.items[0].name).toBe('Signals');
  expect(result.total).toBe(1);
});
~~~

Đây là test có ý nghĩa đầy đủ hơn việc chỉ khẳng định reducer trả đúng state: nó kiểm tra **action đã kích hoạt Effect**, **HTTP request đúng endpoint/query**, và **outcome đưa state về success**.

### 19.3. Search B hủy GET A; dữ liệu A không ghi vào B

~~~typescript
it('latest query wins và request cũ bị hủy', () => {
  const view = store.selectSignal(selectCatalogView);

  facade.search({
    keyword: 'A',
    category: 'all',
    page: 1,
  });

  const requestA = http.expectOne(
    (req) => req.params.get('q') === 'A',
  );

  facade.search({
    keyword: 'B',
    category: 'all',
    page: 1,
  });

  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne(
    (req) => req.params.get('q') === 'B',
  );

  expect(view().query.keyword).toBe('B');
  expect(view().status).toBe('loading');

  requestB.flush({
    items: [{ id: 'B1', name: 'Product B', price: 20 }],
    total: 1,
  });

  const result = view();
  expect(result.status).toBe('success');
  expect(result.items[0].id).toBe('B1');
});
~~~

**TestRequest.cancelled** chứng minh request đã được **client HTTP testing backend teardown**. Nó **không chứng minh server rollback công việc**, nhất là với mutation.

### 19.4. Reset lúc đang loading dừng request và xóa state

~~~typescript
it('reset dừng HTTP và xóa feature state', () => {
  const view = store.selectSignal(selectCatalogView);

  facade.search({
    keyword: 'secret-query',
    category: 'all',
    page: 1,
  });

  const request = http.expectOne(
    (req) => req.params.get('q') === 'secret-query',
  );

  facade.reset();

  expect(request.cancelled).toBeTrue();
  expect(view().status).toBe('idle');
  expect(view().query.keyword).toBe('');
  expect(view().items).toEqual([]);
});
~~~

**Bảo đảm hai tầng:** reducer xóa dữ liệu và Effect hủy request còn mở. Nếu chỉ reducer reset mà Effect vẫn phát success sau logout, requestId guard có thể từ chối outcome nhưng network vẫn bị giữ và công việc phía ngoài có thể tiếp tục. Nếu chỉ unsubscribe mà không clear feature state, dữ liệu cũ vẫn có thể được render ngay khi user khác đăng nhập.

### 19.5. HTTP error không giết luồng action sau đó

~~~typescript
it('sau lỗi HTTP vẫn nhận search mới', () => {
  const view = store.selectSignal(selectCatalogView);

  facade.search({
    keyword: 'bad',
    category: 'all',
    page: 1,
  });

  const failed = http.expectOne(
    (req) => req.params.get('q') === 'bad',
  );

  failed.flush(
    { message: 'Internal error' },
    { status: 500, statusText: 'Internal Server Error' },
  );

  expect(view().status).toBe('error');

  facade.search({
    keyword: 'good',
    category: 'all',
    page: 1,
  });

  const next = http.expectOne(
    (req) => req.params.get('q') === 'good',
  );

  next.flush({
    items: [{ id: 'G1', name: 'Recovered', price: 25 }],
    total: 1,
  });

  expect(view().status).toBe('success');
  expect(view().items[0].id).toBe('G1');
});
~~~

Nếu **catchError** nằm bên ngoài **switchMap** và catch chỉ kết thúc source stream, Effect có thể ngừng nhận các action tiếp theo tùy implementation. Đặt catchError trong inner HTTP, chuyển lỗi thành **Search Failed** action, là mẫu đơn giản để Effect tiếp tục hoạt động.

### 19.6. Kiểm tra query rỗng không phát HTTP

~~~typescript
it('query rỗng chuyển idle và không gọi API', () => {
  facade.search({
    keyword: '   ',
    category: '',
    page: 1,
  });

  const view = store.selectSignal(selectCatalogView);
  expect(view().status).toBe('idle');

  http.expectNone('/api/products');
});
~~~

**Quy tắc ví dụ:** search rỗng = không có request hợp lệ. Một ứng dụng thực tế có thể chọn “query rỗng = hiển thị toàn bộ sản phẩm”, lúc đó cần đổi cả reducer, Effect và UI theo một hợp đồng nhất quán; đừng sửa riêng mỗi Effect.

### 19.7. Vì sao HttpTestingController chưa đủ để chứng minh requestId guard?

Request đã unsubscribe thường không còn cho test phát response HTTP hợp lệ. Nhưng trong hệ thống thật có:

- Callback SDK không hợp tác cancellation.
- Promise đã resolve nhưng callback được xếp vào microtask.
- Một nguồn action outcome từ import/cache/background sync.
- Hai request cùng key được cho phép chạy song song ở một Effect khác.

Bởi vậy, **unit test reducer với Search Succeeded có requestId cũ** ở phần 18 là lớp bảo vệ độc lập. Đừng bỏ requestId guard chỉ vì test HTTP hiện tại đã dùng switchMap.

### 19.8. Test scope/lifecycle của lazy feature

Khi chuyển **provideState** vào route-level providers, hãy có một test route:

1. Mở trực tiếp URL của feature (deep link) trong TestBed/RouterTestingHarness.
2. Đảm bảo selector của component dùng được **trước khi dispatch feature action**.
3. Điều hướng từ feature sang route khác và quay lại; kiểm tra có giữ state đúng policy không.
4. Với route reuse/lazy loading, kiểm tra **effect instance** và subscription có bị đăng ký trùng không.
5. Logout/đổi tenant trong lúc GET pending; xác nhận data bị clear và request bị hủy.
6. Nếu có nhiều panel song song, kiểm tra **hai panel có nên đọc cùng slice** hay cần state byPanelId.

Không tự giả định một feature slice tự reset chỉ vì **Router outlet** đã đổi component.

## 20. Kiến trúc reset và cache trong thực tế

### 20.1. Một ví dụ sai: biến việc rời route thành logout

~~~typescript
// Không đúng nếu feature cần giữ filter khi quay lại:
ngOnDestroy(): void {
  this.store.dispatch(CatalogActions.reset());
}
~~~

Đây không phải lỗi cú pháp, mà là lỗi **owner**. Một component rời đi có thể do người dùng mở trang chi tiết rồi quay lại; reset toàn feature sẽ xóa state cần giữ cho route khác. Nếu sản phẩm yêu cầu reset khi đóng session, reset tại **session owner**, không phải trong mọi component.

Ngược lại, nếu dữ liệu cực kỳ nhạy cảm và thật sự không được giữ sau khi rời một workflow, reset có thể được gọi tại **workflow exit boundary**, nhưng cần test đường đi bằng Back, refresh và route reuse.

### 20.2. Phân biệt fresh, stale và cached

State mẫu ở phần 7 giữ **entities từ các query đã tải** nhưng chỉ có **một load result hiện hành**. Nó **không phải cache truy vấn đa key có TTL**.

Nếu cần cache:

~~~text
Catalog state
  selectedQueryKey: K
  queriesByKey:
    K1 -> {status, ids, receivedAt, requestId}
    K2 -> {status, ids, receivedAt, requestId}
  entitiesById:
    P-1 -> Product snapshot/version
    P-2 -> Product snapshot/version
~~~

Cần thiết kế rõ:

- Query key từ **keyword/category/page/sort/locale** và quyền truy cập.
- **TTL** để quyết định khi nào snapshot có thể dùng lại.
- **Invalidation** khi mutation hoặc phiên người dùng làm dữ liệu không còn hợp lệ.
- **Eviction** để tránh cache tăng mãi theo số query.
- **Concurrency/dedup** để hai consumer cùng key không gọi GET trùng.
- **Version/field-completeness** khi cập nhật entity từ nhiều endpoint.

**NgRx không tự mang những policy này**; đó là trách nhiệm của domain/cache layer. Nếu nhu cầu chỉ là cache HTTP, có thể dùng data service/query cache chuyên biệt và để NgRx Store giữ **selection + workflow state**.

### 20.3. Auth và dữ liệu nhạy cảm

Một bản copy Product public có thể được cache theo category; một bản copy **Order của user A** phải được xóa khi A logout. Không dùng chung state giữa các tenant chỉ vì ID số giống nhau.

~~~text
User A đăng nhập
  -> GET orders/42 (scope A)
  -> store.orders chứa A/42

A logout
  -> reset orders/catalog/cart user-scoped
  -> cancel pending requests
  -> clear user query caches

User B đăng nhập
  -> chỉ tải dữ liệu thuộc scope B
  -> server vẫn xác thực quyền từng API
~~~

Client Store là công cụ UX; **server luôn là nơi thực thi phân quyền cuối cùng**. Đối với SSR/hydration, cache truyền từ server sang client cần tránh phát tán dữ liệu user khác qua HTML, global JS memory hoặc cache CDN không phân vùng.

### 20.4. RequestId không thay thế entity version

**RequestId** xác định lượt tải có quyền cập nhật **current query bucket**. Nhưng nếu cùng entity P-1 được tải từ API detail, WebSocket và list, bạn còn cần quy tắc **version/updatedAt/ETag** để không lấy payload cũ ghi đè mới. Không coi requestId của một search là version toàn cục của Product.

### 20.5. Làm gì nếu logic feature chỉ thuộc một panel?

Một service dùng **Signals** với **providers: [CatalogPanelStore]** có thể sở hữu query, loading và HTTP mà không tạo NgRx action/reducer/effect cho một tương tác cục bộ. Đây là một sự lựa chọn có chủ ý về **owner hẹp**, không phải “thiếu chuẩn”.

NgRx feature slice trở nên có giá trị khi nhiều view/domain event cùng tiêu thụ và nhóm cần quản lý bằng state transitions có thể truy vết.


## 21. Anti-pattern: những dấu hiệu feature state thiếu owner

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Một **AppState** khổng lồ không chia theo domain | Mọi nhóm sửa chung object, khó phân quyền | Tách feature key/action/selector rõ |
| Đưa hover/focus/dialog vào global Store | UI state sống quá lâu, stale khi view destroy | Giữ local Signal hoặc scoped service |
| Mọi component tự dispatch **Search Succeeded** | Component có quyền ghi outcome không kiểm soát | Effect/data owner phát outcome |
| Component đọc trực tiếp **state.catalog.entities** | Coupling cấu trúc nội bộ, đổi schema phá UI | Export selectors công khai |
| Một action **SetSomething/UpdateGlobalState** | Không biết lý do thay đổi | Action theo nghiệp vụ: requested/succeeded/failed |
| Reducer gọi HttpClient, Date.now hoặc router.navigate | Reducer không thuần, test khó | Side effect trong Effect/service; metadata qua action |
| Reducer mutate state.entities[id] | Selector memoization và update không đáng tin | Object spread hoặc adapter bất biến |
| Một **isLoading** cho nhiều key/entity | Request A có thể tắt spinner B | Request state theo key hoặc đúng current-query policy |
| Chỉ so query, không so requestId | Refresh cùng query bị response cũ ghi đè | Guard queryKey + requestId |
| **catchError** đặt ngoài pipeline action | Một HTTP lỗi có thể ngừng nghe action | Catch trong inner HTTP, phát failed action |
| **switchMap** cho giao dịch ghi bắt buộc | Client cancel không rollback server | Idempotency, queue/concurrency theo domain |
| **provideState** route và nghĩ mỗi panel có slice riêng | Hai panel giẫm selection | Per-panel scoped store hoặc byPanelId |
| Rời route là tự động reset feature | Dữ liệu nhạy cảm lưu sang session mới | Action reset theo owner/session và teardown |
| Header đọc feature lazy chưa được đăng ký | Selector chưa có slice như mong đợi | Đăng ký đúng scope trước consumer |
| Cache theo ID, không theo tenant | Dữ liệu phiên A xuất hiện cho B | Phân vùng quyền, reset/logout |
| Lưu **totalPrice** writable song song cart lines | Quên cập nhật một chỗ, total sai | Selector/computed |
| Lưu DTO trùng ở list/detail/cart không có version | Entity cache mâu thuẫn | Merge/version/field-completeness policy |
| Effect không hủy khi session reset | HTTP tiếp tục sau logout | takeUntil reset hoặc policy cancel hợp lệ |
| Test chỉ nhìn DOM thành công | Bỏ sót stale response, duplicate GET | Reducer + Effect HTTP/cancel tests |
| Log toàn bộ action payload chứa dữ liệu nhạy cảm | Rủi ro thông tin trong DevTools/logs | Redaction và môi trường logging phù hợp |

### Bốn cấp danh tính không được trộn

~~~text
Feature key: "catalog"        -> slice NgRx thuộc domain nào
Query key:   ["angular","all",1] -> kết quả theo tham số nào
Entity key:  "P-1"            -> bản ghi nào
RequestId:   101, 102        -> lượt HTTP nào được quyền ghi
~~~

**Feature key** xác định vị trí slice, **query key** xác định tập kết quả, **entity key** xác định bản ghi và **requestId** xác định lượt tải. Bỏ lẫn một cấp có thể gây lỗi owner/cache/race dù code reducer vẫn chạy.

### Quy trình debug ngắn

1. **Search Requested** có xuất hiện trong action timeline? Nếu không, UI/Router/facade dispatch sai.
2. **Feature reducer** có xử lý action để chuyển loading? Nếu không, kiểm tra đăng ký feature/reducer.
3. **Effect** đã được provide ở scope đúng và subscribe actions? Nếu không, HTTP sẽ không khởi tạo.
4. **CatalogApi** tạo đúng GET theo query hay không? HttpTestingController giúp xác nhận.
5. GET có bị hủy do **searchRequested khác hoặc reset**? Kiểm tra switchMap/takeUntil.
6. **Search Succeeded/Failed** có đến không? Catch error đúng cấp?
7. **RequestId/queryKey** có làm reducer từ chối một outcome? Nếu cũ, hành vi từ chối là đúng.
8. **Selector** có đang đọc đúng slice và current query? Không hiển thị entity cache ngoài result.
9. **Route provider** có tồn tại khi consumer đọc selector, kể cả deep link?
10. **Session reset** có xóa cache và dừng pending requests khi đổi user/tenant?

## 22. Bài tập tình huống và tự đối chiếu

Các bài tập dưới đây độc lập, không cộng dồn trạng thái giữa những tình huống.

### Bài tập A — Local form và cart

Product page có ô quantity đang focus, popup chọn màu và nút **Add to Cart**. Header/checkout cũng cần đọc giỏ hàng.

**Yêu cầu:** State nào local, state nào nên thuộc feature shared?

**Tự đối chiếu:** Focus, popup và quantity draft là **local UI state**. Các cart lines đã commit thuộc **cart owner** dùng qua nhiều route; total là selector từ lines. Product page phát **CartActions.itemAdded** hoặc cart command, không sửa cart state trực tiếp.

### Bài tập B — Hai panel độc lập

Dashboard có hai bộ lọc catalog cạnh nhau, A gõ “angular”, B gõ “rxjs”. Cả hai đều cần selection riêng.

**Yêu cầu:** Có nên dùng duy nhất **catalog.currentQuery**?

**Tự đối chiếu:** Không, B sẽ thay query A. Đặt state trong **component-scoped service/SignalStore** của từng panel, hoặc thiết kế **dashboard.panels[panelId]** trong NgRx. Mỗi action/result phải gắn panelId và requestId. **provideState** route không tự tạo một slice riêng cho từng panel.

### Bài tập C — Deep link vào lazy feature

Feature catalog đăng ký ở **/catalog**, nhưng header toàn app đọc selectCatalogView khi mở thẳng **/home**.

**Yêu cầu:** Điều gì sai về phạm vi?

**Tự đối chiếu:** Header tiêu thụ một feature có thể chưa được đăng ký. Nếu header thật sự cần dữ liệu catalog mọi nơi, chuyển owner/provider tới phạm vi có sẵn trước header, hoặc dùng read model riêng app-wide. Nếu header không cần, xóa dependency vào lazy slice. Test deep-link trực tiếp.

### Bài tập D — Logout không reset

User A tìm sản phẩm cá nhân rồi logout; B login trong cùng tab. NgRx catalog.entities vẫn giữ dữ liệu A.

**Yêu cầu:** Hai biện pháp client tối thiểu?

**Tự đối chiếu:** **Reset/xóa feature và cache user-scoped ngay khi logout**; **hủy HTTP pending và chặn response cũ**. Scope cache theo user/tenant và server authorization cũng bắt buộc theo chính sách; chỉ đổi feature key không bảo đảm an toàn.

### Bài tập E — Stale response cùng query

~~~text
Search Requested q="angular", requestId=4
Search Requested q="angular", requestId=5
Search Succeeded q="angular", requestId=5
Search Succeeded q="angular", requestId=4
~~~

**Yêu cầu:** Kết quả nào hợp lệ? Vì sao chỉ so query không đủ?

**Tự đối chiếu:** Result của requestId **5**; outcome id **4** phải bị bỏ. Hai action cùng queryKey nhưng khác generation, nên reducer kiểm tra queryKey và requestId hiện hành.

### Bài tập F — Reducer gọi HTTP

Một reducer **on(Search Requested)** gọi **HttpClient.get** rồi subscribe, ghi trực tiếp vào state.

**Yêu cầu:** Sai kiến trúc ở đâu?

**Tự đối chiếu:** Reducer phải thuần, đồng bộ và bất biến. HTTP ở **Effect/data boundary**, outcome action quay về reducer. Không tạo subscription hoặc mutate state trong reducer.

### Bài tập G — Resolver và NgRx cùng GET

Route **/products/:id** có resolver GET product, rồi CatalogEffects GET lại cùng product ngay sau activation.

**Yêu cầu:** Làm sao tránh trùng?

**Tự đối chiếu:** Dùng DTO resolver để khởi tạo Store có kiểm soát, hoặc shared data cache/dedup với khóa hợp lệ. Nếu cần refresh riêng, định nghĩa seed/refresh policy; không tự gọi GET thứ hai chỉ vì màn hình dùng NgRx.

### Bài tập H — Wizard nhiều route

Draft wizard cần sống qua Details và Review, nhưng xóa khi nhấn Cancel.

**Yêu cầu:** Owner và reset nên ở đâu?

**Tự đối chiếu:** Có thể dùng wizard shell/route service hoặc một feature state. Draft được **reset theo Cancel/Complete workflow**, không theo ngOnDestroy của mỗi step. Root NgRx không phải lựa chọn bắt buộc nếu workflow chỉ thuộc một feature.

### Bài tập I — Total của giỏ hàng bị lệch

Cart lưu lines và total như hai writable state; một action cập nhật quantity nhưng quên total.

**Yêu cầu:** Sửa thiết kế?

**Tự đối chiếu:** Dùng **selector** tính total từ lines nếu tổng là dẫn xuất thuần. Nếu giá phụ thuộc backend, tách rõ authority/repricing, không tự lưu hai nguồn truth cùng ý nghĩa.

### Bài tập J — Nhiều entity song song

Dashboard mở detail P-1 và P-2 cùng lúc; Effect dùng global switchMap trên loadProduct(id).

**Yêu cầu:** Kết quả?

**Tự đối chiếu:** P-2 có thể unsubscribe P-1 dù thẻ P-1 còn cần dữ liệu. Dùng per-entity buckets với **mergeMap** hoặc keyed request registry và dedup/cancel theo key, bảo vệ refresh bằng requestId.

### Bài tập K — Giao dịch bị hủy

Checkout dùng **switchMap** trên Submit Order để chỉ giữ request cuối.

**Yêu cầu:** Vì sao nguy hiểm?

**Tự đối chiếu:** Unsubscribe client không cam kết server chưa xử lý đơn. Cần **idempotency**, chống double submit, policy queue/ignore duplicate và xác nhận transaction từ server. NgRx chỉ tổ chức action/state.

### Bài tập L — Rời route nhưng feature state vẫn còn

User vào catalog, search, sang /home rồi quay lại. Team kỳ vọng state reset vì CatalogPageComponent bị destroy.

**Yêu cầu:** Có chắc đây là bug không?

**Tự đối chiếu:** Không. Route injector/feature registration không nhất thiết bị destroy/reset khi rời một component. Định nghĩa rõ UX: giữ filter để quay lại hay xóa khi kết thúc feature. Nếu phải reset, phát action đúng lifecycle boundary và kiểm thử.

### Bài tập M — DTO summary đè detail

List API trả id/name, detail API trả id/name/price/inventory. List response cũ ghi đè Product đầy đủ.

**Yêu cầu:** @ngrx/entity.upsertOne có tự giải quyết vấn đề không?

**Tự đối chiếu:** Không; adapter xử lý collection bất biến, không biết version hay field completeness. Tách summary/detail hoặc đặt rule merge/version theo endpoint và dữ liệu server.

## 23. Quy trình nâng local state lên NgRx feature

1. **Phân loại dữ liệu**: UI draft, URL, shared domain, remote, derived.
2. **Ghi owner contract**: ai đọc/ghi, reset khi nào, scope user/tenant.
3. **Chọn feature key**: duy nhất theo domain, không chỉ theo route.
4. **Định nghĩa union request state**: loading/success/error/idle theo key và requestId.
5. **Thiết kế actions**: intent và outcome có payload đủ để kiểm tra.
6. **Chuyển logic đồng bộ vào reducer thuần**: không I/O/mutation.
7. **Thay derived writable bằng selectors**: một nguồn truth.
8. **Chuyển HTTP qua Effects/data boundary**: chọn operator đúng semantics.
9. **Thiết kế reset và cancellation**: logout/tenant/change query/feature exit.
10. **Đăng ký provideState/provideEffects đúng scope**: root hay feature route.
11. **Di chuyển consumer từng bước**: selectSignal/selectors, xóa bản sao state cũ.
12. **Kiểm thử reducer, selector, Effect**: stale outcome, HTTP cancel, reset, deep link.
13. **Quan sát runtime**: action timeline, số GET trùng, cache invalidation và scope.
14. **Đánh giá lại chi phí**: panel đơn giản có thể vẫn nên dùng Signals service.


## 24. Checklist thiết kế feature state với owner rõ

Trước khi merge một NgRx feature, kiểm tra theo nhóm:

### Ranh giới domain và state

1. **Feature này biểu diễn domain nào?** Key có duy nhất, ngắn và không lẫn với các feature khác không?
2. Những dữ liệu trong slice có thực sự **cùng owner và lifecycle** không?
3. **UI state tạm thời** như hover/focus/dialog có bị đẩy lên global Store không cần thiết không?
4. **URL state** có nguồn sự thật rõ hay đang có hai writable copies cần effect đồng bộ vòng tròn?
5. **Remote server data** có được coi là snapshot/cache, không nhầm là authority cuối cùng không?
6. **Derived state** như count/total có là selector/computed thay vì writable field trùng lặp không?
7. Nếu có nhiều **panel/instance** cùng feature, đã dùng panelId hoặc scoped store thay vì một currentQuery chung chưa?

### Action, reducer và selector

8. Action names có nói rõ **nghiệp vụ và intent/outcome** (requested/succeeded/failed) không?
9. Mọi reducer branch có **thuần, đồng bộ và bất biến** không?
10. Các bất biến như **selection thuộc result hợp lệ** có được reducer bảo vệ không?
11. **RequestId/queryKey** có đủ để bỏ outcome đến muộn của cùng query hoặc query khác không?
12. Timestamp, UUID hay network data có được cấp từ **boundary action/effect** thay vì tạo ngẫu nhiên trong reducer không?
13. Component có đọc qua **selectors/selectSignal** thay vì phụ thuộc trực tiếp state tree nội bộ không?
14. Các selectors có dựa trên **source of truth** nhất quán, không đếm entity cache như số item của query hiện hành không?

### Side effect và data owner

15. **Effect đã được provide đúng scope** và hoạt động cả khi deep-link vào feature chưa?
16. Có chọn đúng **switchMap, mergeMap, concatMap, exhaustMap** theo nghiệp vụ, phân biệt GET mới-thắng-cũ và mutation phải đủ lượt không?
17. **catchError** có nằm đúng cấp để một GET lỗi không làm Effect ngừng nhận action sau không?
18. Khi **reset/logout**, HTTP pending có bị hủy hoặc outcome muộn bị chặn không?
19. Với shared cache, có **query/entity key, TTL, eviction, invalidation và session scope** không?
20. Với normalized DTO, có rule bảo vệ **version và field completeness** không?
21. Có tránh gọi GET trùng giữa resolver, component, Effect và nhiều consumer không?

### Phạm vi DI, bảo mật và kiểm thử

22. **provideStore** có được khai báo đúng một root owner, và **provideState** có đăng ký đúng slice trước khi UI đọc không?
23. Có hiểu route-level **provideState** không tự tạo Store độc lập cho mỗi component và không tự reset ngay khi rời URL không?
24. Khi logout/đổi tenant, có chính sách **reset dữ liệu nhạy cảm** trước khi user mới nhìn thấy state không?
25. Với SSR/hydration, có tránh cross-request cache leakage và serialize dữ liệu riêng tư không?
26. Test reducer có bao phủ **requestId cũ**, query khác và reset không?
27. Test selector có bao phủ **entities cache ngoài result hiện hành**, empty và error không?
28. Test Effect/HttpTestingController có kiểm tra **GET count, cancel, error recovery, reset** không?
29. Test Router/lazy route có bao phủ **deep link**, route reuse, registration và reset theo policy không?
30. Team có biết **owner cụ thể** phải thay đổi khi thêm một action/domain mới không, thay vì sửa ngẫu nhiên nhiều feature?

## 25. Kết luận: thiết kế theo domain, vòng đời và quyền cập nhật

Tạo một feature NgRx không chỉ là viết:

~~~typescript
const catalogFeature = createFeature({
  name: 'catalog',
  reducer: catalogReducer,
});
~~~

**Feature state có owner rõ** phải trả lời được: *state nào thuộc feature, ai phát hành động, ai đọc, ai hủy HTTP, lúc nào dữ liệu stale, khi nào reset, và vì sao state tiếp tục tồn tại hoặc biến mất theo vòng đời người dùng?*

~~~text
Domain boundary: CATALOG
        |
        +-- Feature key: catalog
        +-- State: query + request + entities + selection
        +-- Actions: requested / succeeded / failed / selected / reset
        +-- Reducer: thuần, bất biến, requestId guard
        +-- Selectors: public read model
        +-- Effects: HTTP, switchMap, error, cancel on reset
        +-- Provider: lazy feature route hoặc app-wide theo consumer
        +-- Lifecycle: reset theo owner session/workflow
        +-- Tests: reducer + selector + HTTP + route lifecycle
        |
        v
Angular component đọc Store.selectSignal(...)
        |
        +-- raw form/focus/draft vẫn là local state
        +-- URL params được đồng bộ theo một chiều rõ
        +-- server API vẫn là nguồn phân quyền cuối cùng
~~~

**Nguyên tắc cuối:** dùng **nghĩa nghiệp vụ và vòng đời dữ liệu** để vẽ feature boundary, không dùng số lượng component hoặc tên route làm tiêu chí duy nhất. **Signals** giúp view và state cục bộ phản ứng đơn giản, **RxJS** giúp chọn chính sách điều phối công việc, còn **NgRx** giúp những thay đổi state qua nhiều actor có hợp đồng action/reducer/selector/effect rõ ràng, kiểm thử được và dễ truy vết.

Một thiết kế tốt **không nâng mọi thứ lên global Store**, cũng **không để những state cần dùng chung bị nhân bản khắp component**. Nó đặt mỗi state ở **owner hẹp nhất vẫn đáp ứng phạm vi đọc/ghi, yêu cầu hủy và vòng đời của chính dữ liệu ấy**.

### Tài liệu chính thức để đối chiếu API theo phiên bản

- [NgRx Store Guide](https://ngrx.io/guide/store)
- [NgRx Feature Creators](https://ngrx.io/guide/store/feature-creators)
- [NgRx Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx Effects](https://ngrx.io/guide/effects)
- [Angular Signals](https://angular.dev/guide/signals)
- [Angular Dependency Injection](https://angular.dev/guide/di)

**Phạm vi hoàn thành của bài:** tài liệu trình bày thiết kế và các ví dụ tự chứa. Chạy bộ test tích hợp và vòng **Content QA chuyên môn** thuộc bước kiểm tra riêng của quy trình, không đồng nghĩa đã được chạy hoặc publish trong bước viết Markdown này.













