# Kiểm thử tính toàn vẹn giữa ids, entities và trạng thái liên quan

Một ứng dụng Angular hiển thị danh sách sản phẩm đã tải từ API. Người dùng chọn sản phẩm **P-101**, đổi bộ lọc, nhận một bản cập nhật sản phẩm **P-202** từ WebSocket, xóa **P-101**, rồi quay lại trang. Nếu NgRx Store giữ **ids**, **entities**, **selectedId**, **resultIds**, **loading** và **total** nhưng không có một hợp đồng toàn vẹn chung, UI có thể gặp những lỗi khó tìm: danh sách có ID không tồn tại, entity có dữ liệu nhưng không có trong danh sách, sản phẩm đã xóa vẫn được chọn, hoặc response cũ của bộ lọc trước làm sống lại dữ liệu sai.

Các lỗi này thường **không xuất hiện khi chỉ kiểm tra một nút bấm**. Chúng xuất hiện sau một *chuỗi* action hợp lệ: load → upsert → select → remove → refresh → cancel → logout. Vì vậy, mục tiêu của bài không chỉ là biết dùng **@ngrx/entity**, mà còn là **viết được bộ kiểm thử xác nhận mọi đường cập nhật luôn bảo toàn các mối quan hệ giữa entity collection và state xung quanh**.

Bài **“Kiểm thử tính toàn vẹn giữa ids, entities và trạng thái liên quan”** thuộc chương **Entity state** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module tập trung tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS, NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, hủy request cũ và kiểm thử chuyển đổi trạng thái. Trong bài này, **NgRx Entity** quản lý collection theo khóa, **reducers** giữ bất biến, **selectors/Signals** dẫn xuất UI, và **Effects/RxJS** ngăn outcome cũ làm hỏng state hiện hành.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

1. Giải thích **EntityState**, **ids**, **entities**, **selectId** và các thao tác adapter.
2. Định nghĩa bất biến **không ID trùng**, **không ID mồ côi**, **không entity vô danh**, **khóa trùng entity.id** và **không sửa state cũ**.
3. Phân biệt **toàn bộ entity cache** với **tập ID thuộc kết quả truy vấn hiện hành**, cùng **selectedId**, **total** và **request status**.
4. Viết **hàm kiểm tra toàn vẹn** có thể gọi trong unit test sau *mỗi* action.
5. Thiết kế reducer với **addOne/upsertMany/updateOne/removeOne/setAll** và biết mỗi thao tác phải xử lý state liên quan ra sao.
6. Kiểm tra **sortComparer**, thứ tự adapter IDs và thứ tự kết quả API không được đồng nhất một cách tùy tiện.
7. Chặn kết quả đến muộn bằng **queryKey/requestId/context generation**, kể cả khi collection dùng adapter.
8. Viết unit tests cho reducer, selector, chuỗi chuyển đổi trạng thái, input trùng, xóa selection, snapshot replacement và reset.
9. Thiết kế **property-based/randomized tests** và kiểm thử Effect/HttpTestingController mà không nhầm hủy HTTP với toàn vẹn reducer.
10. Xác định ranh giới bảo mật/caching theo user hoặc workspace; biết vì sao **@ngrx/entity không tự giải quyết TTL, phân quyền hay version conflict**.

> **Phiên bản:** Mã minh họa dùng Angular standalone, NgRx Store/Effects và **@ngrx/entity** theo các API phổ biến của NgRx hiện đại. Đối chiếu phiên bản package của dự án khi sử dụng. Các khối code mô tả cấu trúc một feature, không chỉ thị tạo file khác ngoài Markdown được giao.

## 2. Bản đồ dữ liệu: ba tập khóa dễ bị nhầm

Xét một feature **products** có ba mục đích:

- Cache sản phẩm đã biết theo ID.
- Hiển thị một *trang kết quả* theo bộ lọc.
- Cho người dùng chọn một sản phẩm.

~~~text
ProductsFeatureState
│
├── ids = ["P-101", "P-202", "P-303"]
│       Danh sách khóa CỦA TOÀN BỘ ENTITY CACHE
│
├── entities
│     "P-101" -> {id:"P-101", name:"A"}
│     "P-202" -> {id:"P-202", name:"B"}
│     "P-303" -> {id:"P-303", name:"C"}
│
├── selectedId = "P-202"
│       Lựa chọn trong tập entity đã có
│
├── query = {keyword:"angular", page:2, pageSize:10}
│
└── load = {
      status:"success",
      resultIds:["P-202", "P-303"],
      total:25
    }
        Danh sách khóa CỦA TRUY VẤN HIỆN HÀNH
        total là TỔNG MATCHING trên server, không phải cache size
~~~

Phân biệt **ids** và **resultIds**:

- **ids** là danh sách khóa adapter đang quản; với adapter không sort, nó thường phản ánh thứ tự thêm, không phải thứ tự search.
- **resultIds** là thứ tự kết quả của **một query/page cụ thể** do API cung cấp.
- **entities** có thể còn dữ liệu từ các trang hoặc query trước để phục vụ cache.
- **selectedId** là lựa chọn domain/UI được feature chia sẻ, không phải ID ngầm có trong trang hiện hành.
- **total** có thể lớn hơn số sản phẩm được trả trong một page; không lấy **ids.length** để thay cho **total**.

### Hai ví dụ đối lập

**Toàn vẹn:** ids có ba khóa, entities có đúng ba bản ghi; resultIds chỉ gồm hai khóa trong entities; selectedId tồn tại; total=25 dù một page chỉ chứa hai items.

**Không toàn vẹn:** ids=["P-101","P-202"], entities chỉ còn P-202. Adapter selector **selectAll** có thể xuất ra giá trị thiếu hoặc type bị sai; component lặp danh sách có thể không còn dữ liệu như mong đợi.

Một tình huống khác: entities chứa P-303 nhưng ids thiếu P-303. Khi component đọc bằng **selectEntities**, P-303 xuất hiện; khi component đọc **selectAll**, P-303 không được trả. Cả hai view đang nhìn vào cùng slice nhưng thấy nội dung khác nhau.

## 3. Các bất biến cần kiểm thử, không chỉ kiểm tra độ dài

Giả sử **Product.id** là chuỗi ID duy nhất không rỗng và không được sửa tại client.

| Mã | Bất biến | Cách phát hiện |
| --- | --- | --- |
| **E1** | Mỗi phần tử trong ids là duy nhất | Set(ids).size === ids.length |
| **E2** | Mỗi ID trong ids có entity tương ứng | entities[id] tồn tại |
| **E3** | Mỗi entity được lưu có một ID trong ids | Object.keys(entities) trùng tập ids |
| **E4** | Key của entities khớp Product.id | entities[id].id === id |
| **E5** | selectedId là null hoặc trỏ tới entity có thật | selectedId === null hoặc entities[selectedId] |
| **E6** | resultIds không trùng nhau | Set(resultIds).size === resultIds.length |
| **E7** | Mọi resultId được giữ đều có entity tương ứng | resultIds ⊆ ids |
| **E8** | Một result thuộc đúng queryKey đang được hiển thị | queryKey === key(query) |
| **E9** | Result hiện hành chỉ bị thay bởi outcome đúng requestId | reducer guard requestId |
| **E10** | Reducer không mutate state trước | frozen state, reference/purity tests |
| **E11** | Sau reset/log out không còn entity user-scoped | state sạch và outcome cũ bị bỏ |
| **E12** | total là metadata server, không đồng nghĩa cache size | không dùng adapter selectTotal làm server total |

**E1–E4** là cốt lõi của **EntityState**. **E5–E9** là các quan hệ với **trạng thái liên quan** do ứng dụng tự thêm. **E10–E11** liên quan lifecycle/correctness. **E12** là một bất biến về **ngữ nghĩa**, không phải chỉ so sánh mảng.

### Vì sao chỉ assert số lượng chưa đủ?

~~~typescript
const ids = ['P-1', 'P-2'];
const entities = {
  'P-2': { id: 'P-2', name: 'B', priceCents: 200 },
  'P-3': { id: 'P-3', name: 'C', priceCents: 300 },
};

// Cùng là 2; vẫn sai:
// - P-1 không có entity
// - P-3 không có ID trong ids
~~~

Hai số **ids.length = 2** và **Object.keys(entities).length = 2** bằng nhau nhưng dữ liệu không nhất quán. Test đúng phải so **tập khóa** và đối chiếu **entity.id**.

## 4. Thiết kế Product và adapter theo ID ổn định

Định nghĩa domain type đơn giản:

~~~typescript
// products.model.ts
export type Product = {
  id: string;
  name: string;
  priceCents: number;
  version: number;
};

export type ProductQuery = {
  keyword: string;
  page: number;
  pageSize: number;
};

export type ProductsPage = {
  items: readonly Product[];
  total: number;
};

export function normalizeProductQuery(
  input: ProductQuery,
): ProductQuery {
  return {
    keyword: input.keyword.trim().toLowerCase(),
    page: Number.isInteger(input.page) && input.page > 0
      ? input.page
      : 1,
    pageSize: Number.isInteger(input.pageSize) &&
      input.pageSize >= 1 && input.pageSize <= 100
      ? input.pageSize
      : 20,
  };
}

export function productQueryKey(
  input: ProductQuery,
): string {
  const q = normalizeProductQuery(input);

  return JSON.stringify([
    q.keyword,
    q.page,
    q.pageSize,
  ]);
}
~~~

Chọn **id** làm entity key vì đây là danh tính ổn định. Không dùng **index của array** làm ID: khi sort, filter, delete hoặc pagination thay đổi, cùng một index có thể đại diện Product khác.

### 4.1. Tạo adapter

~~~typescript
// products.state.ts
import {
  createEntityAdapter,
  EntityState,
} from '@ngrx/entity';

import type {
  Product,
  ProductQuery,
} from './products.model';

export const productAdapter = createEntityAdapter<Product>({
  selectId: (product) => product.id,

  // Ví dụ chính giữ thứ tự add/insertion theo adapter.
  // Không đồng nhất thứ tự ids với sort từ API.
  sortComparer: false,
});
~~~

**EntityState** có hai trường adapter quản lý:

~~~typescript
// Sơ đồ hình dạng dữ liệu (rút gọn).
type ProductEntityCollection = {
  ids: string[] | number[];
  entities: Record<string, Product | undefined>;
};
~~~

NgRx dùng kiểu **Dictionary** cho entities và có thể hỗ trợ string/number ID. Trong bài, Product ID luôn là **string**, vì vậy helper test và query key cũng dùng string. Với entity có ID số, đừng so khóa object (string) trực tiếp với số mà không chuẩn hóa.

### 4.2. Không cập nhật định danh như một field thường

~~~text
Product {id:"P-1", name:"A"}
        |
        +-- đổi name -> updateOne hợp lý
        |
        +-- đổi id từ "P-1" sang "P-2"
              -> thay đổi identity, cần chính sách riêng
                 cho selection, query result, references
~~~

Nếu nghiệp vụ cần đổi ID thực, đó không chỉ là sửa một field: phải điều phối **remove old key / add new key** hoặc migration được kiểm soát, đồng thời cập nhật selectedId, resultIds và các tham chiếu ở feature khác. Test phải phát hiện **entity stored at key P-1 nhưng product.id đã thành P-2**.

## 5. State shape: entity cache và query result là hai lớp

Mô hình cho **một truy vấn hiện hành**:

~~~typescript
// products.state.ts — tiếp theo adapter.
export type QueryLoadState =
  | { status: 'idle' }
  | {
      status: 'loading';
      queryKey: string;
      requestId: number;
    }
  | {
      status: 'success';
      queryKey: string;
      requestId: number;
      resultIds: readonly string[];
      total: number;
      receivedAtMs: number;
    }
  | {
      status: 'error';
      queryKey: string;
      requestId: number;
      message: string;
    }
  | {
      status: 'stale';
      queryKey: string;
      resultIds: readonly string[];
      lastKnownTotal: number;
      reason: 'mutation' | 'snapshot-replaced' | 'version-conflict';
    };

export interface ProductsState extends EntityState<Product> {
  query: ProductQuery;
  load: QueryLoadState;
  selectedId: string | null;
}

export const initialProductsState: ProductsState =
  productAdapter.getInitialState({
    query: {
      keyword: '',
      page: 1,
      pageSize: 20,
    },
    load: { status: 'idle' } as QueryLoadState,
    selectedId: null as string | null,
  });
~~~

**Vì sao có trạng thái stale?** Khi xóa một sản phẩm trong result page, client biết ID đó không còn; nhưng **không chắc tổng số matching trên server đã giảm chính xác 1**, không chắc page tiếp theo đã được dồn dữ liệu. Thay vì tùy tiện sửa **total** và tuyên bố success mới, ta giữ **lastKnownTotal**, cắt resultId đã xóa rồi gắn trạng thái **stale** để UI biết cần re-fetch.

**Lưu ý:** Đây là một chính sách thiết kế cụ thể. Ứng dụng khác có thể chọn **optimistic update tổng số** nếu server contract cho phép, nhưng phải test rollback và reconciliation. Tính toàn vẹn cấu trúc không tự chứng minh số đếm nghiệp vụ là đúng.

### 5.1. selectedId có thuộc resultIds không?

Không nhất thiết. Nếu người dùng chọn P-1 ở page 1 rồi mở page 2, sản phẩm P-1 vẫn có thể tồn tại trong cache và selection vẫn có ý nghĩa.

Trong bài, quy tắc **selectedId là null hoặc trỏ tới entities**; không buộc selectedId thuộc resultIds. Nếu sản phẩm yêu cầu selection chỉ trong trang hiện tại, hãy đổi quy tắc và test tương ứng (clear selection mỗi khi query thay đổi).

### 5.2. total khác entity count

~~~text
Server: 180 products matching keyword "angular"
Page 1: 20 products
Page 2: 20 products
NgRx entity cache sau hai page: có thể 40 product

Adapter selectTotal: 40
Query resultIds của page 2: 20
Server total: 180
~~~

Ba con số **40, 20, 180** có ý nghĩa khác nhau. Từng selector phải đặt tên chính xác: **cachedEntityCount**, **visibleResultCount**, **serverMatchingTotal**.

## 6. Action contract cho từng thao tác làm thay đổi toàn vẹn

Action outcome từ API mang query và requestId để chống response đến muộn. Action mutation chỉ phát khi server xác nhận hoặc nằm trong một workflow optimistic có rollback.

~~~typescript
// products.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import type {
  Product,
  ProductQuery,
  ProductsPage,
} from './products.model';

export const ProductsPageActions = createActionGroup({
  source: 'Products Page',
  events: {
    'Load Requested': props<{
      query: ProductQuery;
      requestId: number;
    }>(),
    'Product Selected': props<{
      id: string | null;
    }>(),
    'Reset': emptyProps(),
  },
});

export const ProductsApiActions = createActionGroup({
  source: 'Products API',
  events: {
    'Load Succeeded': props<{
      query: ProductQuery;
      requestId: number;
      response: ProductsPage;
      receivedAtMs: number;
    }>(),
    'Load Failed': props<{
      query: ProductQuery;
      requestId: number;
      message: string;
    }>(),
    'Product Upserted': props<{ product: Product }>(),
    'Product Deleted': props<{ id: string }>(),
    'Snapshot Replaced': props<{
      products: readonly Product[];
    }>(),
  },
});
~~~

**Quyền phát action:** component phát **Load Requested** hoặc **Product Selected**; **ProductsApiActions** mô tả kết quả từ data boundary/Effect/server event đã được xác minh. Không để component phát **Snapshot Replaced** với dữ liệu tùy ý chỉ vì muốn “set danh sách”.

**Định danh request:** requestId do một facade/counter cấp trong phạm vi đủ rộng; cùng query được refresh hai lần phải có hai ID khác nhau. Với dữ liệu nhiều user/tenant, dùng session/context generation trong identity hoặc reset mạnh và tránh tái sử dụng ID trước khi old outcomes không còn khả năng ghi.


## 7. Helper thuần: khử trùng ID và bảo vệ phiên bản entity

API có thể trả trùng Product ID do lỗi join/pagination; một WebSocket cũng có thể gửi snapshot cũ sau bản cập nhật mới. **Không nên tự tin rằng adapter sẽ biết chính sách nghiệp vụ của ứng dụng.**

Ta dùng **version** tăng đơn điệu của một Product. Giả định backend cấp version trên cùng miền identity (bao gồm user/workspace nếu cần), và cùng ID + version biểu thị cùng một bản dữ liệu. Nếu backend không có version đáng tin cậy, phải thiết kế policy khác; không tự coi client Date.now() là version server.

~~~typescript
// products.rules.ts
import type { Product } from './products.model';

export function preferLatestById(
  input: readonly Product[],
): Product[] {
  const result = new Map<string, Product>();

  for (const product of input) {
    const previous = result.get(product.id);

    if (!previous || product.version > previous.version) {
      result.set(product.id, product);
    }
  }

  return [...result.values()];
}

export function keepLatestFromCache(
  incoming: readonly Product[],
  cached: Readonly<Record<string, Product | undefined>>,
): Product[] {
  return incoming.map((product) => {
    const old = cached[product.id];

    return old && old.version >= product.version
      ? old
      : product;
  });
}
~~~

**preferLatestById** chọn bản version cao nhất khi input có ID trùng, giữ thứ tự xuất hiện đầu tiên của ID trong Map; thứ tự ấy chỉ là policy ví dụ. Cả hai hàm đều **không sửa array/object đầu vào**.

**Lưu ý nguy cơ conflict:** Nếu hai DTO cùng ID và cùng version nhưng nội dung khác nhau, hàm trên giữ bản xuất hiện đầu. Một ứng dụng nghiêm ngặt nên coi đó là **payload conflict** và báo lỗi validation ở API boundary, thay vì lặng lẽ chọn một bản tùy ý.

### 7.1. Kiểm tra DTO trước khi phát success action

Reducer cần tránh làm I/O/throw từ lỗi transport không ổn định. API boundary có thể validate response tối thiểu:

~~~typescript
// validate-products-page.ts
import type {
  Product,
  ProductsPage,
} from './products.model';

function isProduct(value: unknown): value is Product {
  if (
    typeof value !== 'object' ||
    value === null ||
    !('id' in value) ||
    !('name' in value) ||
    !('priceCents' in value) ||
    !('version' in value)
  ) {
    return false;
  }

  const product = value as Product;

  return (
    typeof product.id === 'string' &&
    product.id.length > 0 &&
    typeof product.name === 'string' &&
    Number.isInteger(product.priceCents) &&
    product.priceCents >= 0 &&
    Number.isInteger(product.version) &&
    product.version >= 0
  );
}

export function validateProductsPage(
  input: unknown,
): ProductsPage {
  if (
    !input ||
    typeof input !== 'object' ||
    !('items' in input) ||
    !('total' in input)
  ) {
    throw new Error('Invalid products response');
  }

  const candidate = input as {
    items: unknown;
    total: unknown;
  };

  if (
    !Array.isArray(candidate.items) ||
    !candidate.items.every(isProduct) ||
    !Number.isInteger(candidate.total) ||
    (candidate.total as number) < 0
  ) {
    throw new Error('Invalid products response');
  }

  const products = candidate.items as Product[];
  const uniqueIds = new Set(products.map((p) => p.id));

  if (uniqueIds.size !== products.length) {
    // Chặt chẽ hơn adapter: API không được gửi hai bản cùng ID.
    throw new Error('Duplicate product ids in page');
  }

  if ((candidate.total as number) < products.length) {
    throw new Error('Server total is lower than page size');
  }

  return {
    items: products,
    total: candidate.total as number,
  };
}
~~~

Đây là **validator minh họa**, chưa bao quát schema JSON thực, currency/price precision, Unicode ID, quota và giới hạn kích thước response. Với production có thể dùng một schema validator phù hợp dự án.

**Vì sao vừa có validator vừa có preferLatestById?** Validator bảo vệ **đầu vào từ API**; helper/reducer vẫn có thể nhận outcome action từ những nguồn khác (import, background sync, test hoặc internal event). Một ứng dụng có thể chọn strict fail ở boundary và defensive normalize ở state layer. Điều quan trọng là phải **tài liệu hóa policy** và test mỗi nguồn dữ liệu.

## 8. Reducer: adapter thao tác collection, code ứng dụng giữ state liên quan

Đây là phần trung tâm: adapter giúp cập nhật **ids/entities** bất biến, nhưng không tự quyết định **selectedId**, **resultIds**, **total**, **request status** hay **cache freshness**. Các trường này phải được xử lý theo cùng một action.

### 8.1. Helper xử lý request hiện hành và trạng thái stale

~~~typescript
// products.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

import {
  ProductsApiActions,
  ProductsPageActions,
} from './products.actions';
import {
  initialProductsState,
  productAdapter,
} from './products.state';
import type {
  ProductsState,
  QueryLoadState,
} from './products.state';
import {
  normalizeProductQuery,
  productQueryKey,
} from './products.model';
import type { Product } from './products.model';
import {
  keepLatestFromCache,
  preferLatestById,
} from './products.rules';

function isCurrentLoad(
  state: ProductsState,
  queryKey: string,
  requestId: number,
): boolean {
  return (
    state.load.status === 'loading' &&
    state.load.queryKey === queryKey &&
    state.load.requestId === requestId
  );
}

function invalidateAfterMutation(
  load: QueryLoadState,
  survivingIds: ReadonlySet<string>,
  reason: 'mutation' | 'snapshot-replaced',
): QueryLoadState {
  if (load.status === 'success' || load.status === 'stale') {
    return {
      status: 'stale',
      queryKey: load.queryKey,
      resultIds: load.resultIds.filter(
        (id) => survivingIds.has(id),
      ),
      lastKnownTotal:
        load.status === 'success'
          ? load.total
          : load.lastKnownTotal,
      reason,
    };
  }

  // HTTP pending hoặc error cũ không còn là current result.
  // Outcome cũ sẽ bị reducer từ chối sau khi bỏ trạng thái loading.
  return { status: 'idle' };
}

function allEntityIds(
  state: ProductsState,
): Set<string> {
  return new Set(state.ids.map(String));
}
~~~

**Đọc kỹ:** khi một mutation thay đổi entity collection trong lúc query đang **loading**, helper chuyển load về **idle**. Điều này chủ ý **vô hiệu hóa outcome của request đang chạy**: nếu response tải từ trước mutation về trễ, reducer không nhận nó. Effect nên hủy/refresh công việc để tránh tốn HTTP; không phải chỉ reducer chuyển idle là đủ để giải quyết network.

### 8.2. createReducer với những cập nhật toàn vẹn

~~~typescript
// products.reducer.ts — tiếp theo các helper.
export const productsReducer = createReducer(
  initialProductsState,

  on(ProductsPageActions.loadRequested, (
    state,
    { query, requestId },
  ): ProductsState => {
    const normalized = normalizeProductQuery(query);

    return {
      ...state,
      query: normalized,
      load: {
        status: 'loading',
        queryKey: productQueryKey(normalized),
        requestId,
      },
    };
  }),

  on(ProductsApiActions.loadSucceeded, (
    state,
    { query, requestId, response, receivedAtMs },
  ): ProductsState => {
    const queryKey = productQueryKey(query);

    if (!isCurrentLoad(state, queryKey, requestId)) {
      return state;
    }

    const uniqueProducts = preferLatestById(response.items);
    const hasNewerEntityInCache = uniqueProducts.some((product) => {
      const existing = state.entities[product.id];

      return existing !== undefined &&
        existing.version > product.version;
    });

    const upserts = keepLatestFromCache(
      uniqueProducts,
      state.entities,
    );

    const withEntities = productAdapter.upsertMany(
      upserts,
      state,
    );

    return {
      ...withEntities,
      // Entity cache mới hơn response có thể đã thay
      // filter membership/sort. Đánh dấu page stale.
      load: hasNewerEntityInCache
        ? {
            status: 'stale',
            queryKey,
            resultIds: uniqueProducts.map((p) => p.id),
            lastKnownTotal: response.total,
            reason: 'version-conflict',
          }
        : {
            status: 'success',
            queryKey,
            requestId,
            // API page, không phải mọi adapter IDs.
            resultIds: uniqueProducts.map((p) => p.id),
            total: response.total,
            receivedAtMs,
          },
    };
  }),

  on(ProductsApiActions.loadFailed, (
    state,
    { query, requestId, message },
  ): ProductsState => {
    const queryKey = productQueryKey(query);

    if (!isCurrentLoad(state, queryKey, requestId)) {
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

  on(ProductsPageActions.productSelected, (
    state,
    { id },
  ): ProductsState => {
    if (id !== null && !state.entities[id]) {
      // Không tạo selectedId mồ côi.
      return state;
    }

    if (state.selectedId === id) return state;

    return {
      ...state,
      selectedId: id,
    };
  }),

  on(ProductsApiActions.productUpserted, (
    state,
    { product },
  ): ProductsState => {
    const previous = state.entities[product.id];

    // Bản cũ/tương đương không ghi đè entity mới hơn.
    if (previous && previous.version >= product.version) {
      return state;
    }

    const withEntities = productAdapter.upsertOne(
      product,
      state,
    );

    return {
      ...withEntities,
      load: invalidateAfterMutation(
        state.load,
        allEntityIds(withEntities),
        'mutation',
      ),
    };
  }),

  on(ProductsApiActions.productDeleted, (
    state,
    { id },
  ): ProductsState => {
    if (!state.entities[id]) {
      // Server vừa xác nhận delete một ID chưa có trong cache.
      // Nếu query đang pending, response cũ vẫn có thể chứa ID này.
      // Vô hiệu hóa pending snapshot dù collection không thay đổi.
      if (state.load.status === 'loading') {
        return {
          ...state,
          load: { status: 'idle' },
        };
      }

      return state;
    }

    const withoutEntity = productAdapter.removeOne(
      id,
      state,
    );

    return {
      ...withoutEntity,
      selectedId:
        state.selectedId === id
          ? null
          : state.selectedId,
      load: invalidateAfterMutation(
        state.load,
        allEntityIds(withoutEntity),
        'mutation',
      ),
    };
  }),

  on(ProductsApiActions.snapshotReplaced, (
    state,
    { products },
  ): ProductsState => {
    const normalized = preferLatestById(products);
    const replaced = productAdapter.setAll(
      normalized,
      state,
    );

    return {
      ...replaced,
      selectedId:
        state.selectedId &&
        replaced.entities[state.selectedId]
          ? state.selectedId
          : null,
      load: invalidateAfterMutation(
        state.load,
        allEntityIds(replaced),
        'snapshot-replaced',
      ),
    };
  }),

  on(ProductsPageActions.reset, (): ProductsState =>
    productAdapter.getInitialState({
      query: { keyword: '', page: 1, pageSize: 20 },
      load: { status: 'idle' } as QueryLoadState,
      selectedId: null as string | null,
    }),
  ),
);

export const productsFeature = createFeature({
  name: 'products',
  reducer: productsReducer,
});
~~~

### 8.3. Điều adapter giúp và phần adapter không biết

| Action | Adapter làm gì? | Phần reducer phải tự làm |
| --- | --- | --- |
| **loadSucceeded** | upsertMany duy trì ids/entities | Bảo vệ requestId, resultIds, total, queryKey |
| **productUpserted** | upsertOne/update entity | Chống version cũ, đánh dấu query stale |
| **productDeleted** | removeOne xóa ID và entity | Clear selectedId, cắt resultIds, invalidate |
| **snapshotReplaced** | setAll thay toàn collection | Prune selection, prune result IDs, stale policy |
| **productSelected** | Không có gì | Chỉ chọn ID đang tồn tại |
| **reset** | getInitialState tạo collection mới | Reset query/load/selection và session scope |

Đây chính là chủ đề của bài: **adapter giữ hai cấu trúc collection nhất quán**, còn **tính toàn vẹn của cả feature** đòi hỏi reducer xử lý tất cả mối quan hệ bên ngoài collection.

### 8.4. Cẩn thận với upsertMany và version

Có hai lớp thời gian:

~~~text
t0   GET list bắt đầu; server trả Product P-1 version 3
t1   WebSocket nhận Product P-1 version 4 -> productUpserted
t2   GET list trả kết quả version 3
~~~

Nếu **t2 là response được chấp nhận**, reducer nên **không ghi version 3 đè version 4**. Hàm **keepLatestFromCache** xử lý điều này. Nếu mutation đã làm query stale và vô hiệu hóa pending GET, reducer bỏ cả outcome của t2.

**Không suy ra:** mọi backend đều có version tăng đơn điệu. Nếu không có ETag/revision đáng tin, có thể cần merge policy do domain quyết định hoặc cache invalidate rồi fetch bản có thẩm quyền, thay vì tự so timestamp máy client.

## 9. Selectors: không đồng nhất cached entities với danh sách nhìn thấy

~~~typescript
// products.selectors.ts
import {
  createFeatureSelector,
  createSelector,
} from '@ngrx/store';

import {
  productAdapter,
} from './products.state';
import type { ProductsState } from './products.state';

export const selectProductsState =
  createFeatureSelector<ProductsState>('products');

export const {
  selectIds: selectCachedProductIds,
  selectEntities: selectProductEntities,
  selectAll: selectAllCachedProducts,
  selectTotal: selectCachedEntityCount,
} = productAdapter.getSelectors(selectProductsState);

export const selectSelectedProduct = createSelector(
  selectProductsState,
  (state) => {
    const id = state.selectedId;

    return id === null
      ? null
      : state.entities[id] ?? null;
  },
);

export const selectVisibleProducts = createSelector(
  selectProductsState,
  (state) => {
    if (
      state.load.status !== 'success' &&
      state.load.status !== 'stale'
    ) {
      return [];
    }

    return state.load.resultIds
      .map((id) => state.entities[id])
      .filter(
        (product): product is NonNullable<typeof product> =>
          product !== undefined,
      );
  },
);

export const selectProductListView = createSelector(
  selectProductsState,
  selectVisibleProducts,
  (state, visible) => ({
    query: state.query,
    status: state.load.status,
    visible,
    selectedId: state.selectedId,
    canShowStale:
      state.load.status === 'stale',
    total:
      state.load.status === 'success'
        ? state.load.total
        : null,
    lastKnownTotal:
      state.load.status === 'stale'
        ? state.load.lastKnownTotal
        : null,
    error:
      state.load.status === 'error'
        ? state.load.message
        : null,
  }),
);
~~~

**Tại sao selector filter undefined nếu invariant đã bảo đảm entity tồn tại?** Đây là lớp phòng vệ ở UI trước dữ liệu chưa được xác minh (hydrate state cũ, snapshot lỗi, migration). Nhưng **test integrity phải thất bại nếu resultIds tham chiếu entity không tồn tại**; đừng dựa vào filter để che lỗi. Selector im lặng bỏ một ID khiến màn hình “đỡ crash” nhưng không làm state trở nên đúng.

### 9.1. Không dùng adapter selectAll thay cho resultIds

**selectAllCachedProducts** đọc toàn bộ cache; **selectVisibleProducts** đọc những ID thuộc query hiện tại. Nếu người dùng đã tải ba page, selectAll có thể có 60 Products nhưng page hiện tại chỉ có 20. Nếu component dùng selectAll cho danh sách kết quả tìm kiếm, UI sẽ hiển thị cả sản phẩm không thuộc filter đang chọn.

### 9.2. Dùng NgRx Store.selectSignal cho Angular template

~~~typescript
// products-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';

import { selectProductListView } from './products.selectors';
import { ProductsPageActions } from './products.actions';

@Component({
  standalone: true,
  selector: 'app-products-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './products-page.html',
})
export class ProductsPageComponent {
  private readonly store = inject(Store);

  readonly view = this.store.selectSignal(
    selectProductListView,
  );

  selectProduct(id: string): void {
    this.store.dispatch(
      ProductsPageActions.productSelected({ id }),
    );
  }
}
~~~

~~~html
@let vm = view();

@switch (vm.status) {
  @case ('idle') {
    <p>Chưa tải danh sách sản phẩm.</p>
  }
  @case ('loading') {
    <p role="status">Đang tải sản phẩm...</p>
  }
  @case ('error') {
    <p role="alert">{{ vm.error }}</p>
  }
  @case ('stale') {
    <p role="status">
      Dữ liệu đã thay đổi; cần làm mới kết quả.
    </p>
    <ul>
      @for (p of vm.visible; track p.id) {
        <li>{{ p.name }}</li>
      }
    </ul>
  }
  @case ('success') {
    <p>Tổng phù hợp trên server: {{ vm.total }}</p>
    @if (vm.visible.length === 0) {
      <p>Không có sản phẩm trong trang hiện tại.</p>
    } @else {
      <ul>
        @for (p of vm.visible; track p.id) {
          <li>
            <button
              type="button"
              (click)="selectProduct(p.id)"
            >
              {{ p.name }}
            </button>
          </li>
        }
      </ul>
    }
  }
}
~~~

**Ngữ nghĩa quan trọng:** Trong template này, trạng thái **stale** cho phép người dùng xem snapshot cũ với cảnh báo; **loading/error** không hiển thị như success. Ứng dụng thực tế cần nút refresh, a11y và trường hợp price đã thay đổi theo chính sách sản phẩm. Dữ liệu thanh toán/tồn kho phải xác thực từ server khi thực hiện giao dịch.

## 10. Mục tiêu kiểm thử: reducer, selector và Effect là ba lớp khác nhau

Sơ đồ trách nhiệm kiểm thử:

~~~mermaid
flowchart TD
  A["Action sequence"] --> B["Reducer + NgRx Entity Adapter"]
  B --> C{"E1–E12 toàn vẹn?"}
  C -->|Không| D["Fail unit/property test"]
  C -->|Có| E["Selectors"]
  E --> F["UI view model đúng query/selection/total?"]
  A --> G["Effect + HttpClient"]
  G --> H["HTTP/cancel/error/retry đúng?"]
  H --> I["Outcome action có requestId đúng?"]
  I --> B
~~~

**Reducer test** chứng minh state đúng khi đã có action. **Selector test** chứng minh cách đọc state đúng. **Effect/HTTP test** chứng minh request nào được gọi hoặc unsubscribe. **Một test DOM hiển thị ba sản phẩm không đủ để chứng minh toàn bộ invariant**.

Trong các ví dụ dưới đây, code test dùng **Jasmine** và NgRx reducer function trực tiếp. Có thể chuyển sang Jest/Vitest theo dự án, miễn ý nghĩa assertions không đổi.


## 11. Viết một hàm assertIntegrity dùng lại sau mọi action

Thay vì lặp hàng chục assertion cho mỗi unit test, tạo một helper **kiểm tra quan hệ giữa nhiều field**. Nó không thay những kỳ vọng chi tiết của từng test, nhưng bảo đảm mỗi state kiểm tra đều thỏa hợp đồng chung.

~~~typescript
// products.integrity.spec-helper.ts
import type { ProductsState } from './products.state';
import { productQueryKey } from './products.model';

export function assertProductsIntegrity(
  state: ProductsState,
): void {
  // Entity IDs trong bài là string. Nếu domain dùng number ID,
  // phải chuẩn hóa riêng; object dictionary keys luôn là string.
  const ids = state.ids.map(String);
  const idSet = new Set(ids);

  // E1: không có ID trùng.
  expect(idSet.size).toBe(ids.length);

  const entityKeys = Object.keys(state.entities);

  // E2 + E3: ids và entities có đúng cùng tập khóa.
  expect(entityKeys.slice().sort()).toEqual(ids.slice().sort());

  // E4: mỗi entity nói cùng ID với key nơi nó được lưu.
  for (const id of ids) {
    const entity = state.entities[id];

    expect(entity)
      .withContext('Missing entity for ' + id)
      .toBeDefined();

    expect(entity?.id)
      .withContext('Wrong entity.id for ' + id)
      .toBe(id);
  }

  // E5: selection hợp lệ hoặc null.
  if (state.selectedId !== null) {
    expect(idSet.has(state.selectedId))
      .withContext('Dangling selection')
      .toBeTrue();
  }

  const load = state.load;

  if (load.status !== 'idle') {
    // E8: query metadata khớp truy vấn hiện hành.
    expect(load.queryKey).toBe(
      productQueryKey(state.query),
    );
  }

  if (
    load.status === 'success' ||
    load.status === 'stale'
  ) {
    // E6: result IDs không trùng.
    const resultSet = new Set(load.resultIds);
    expect(resultSet.size).toBe(load.resultIds.length);

    // E7: mọi ID đang được UI dùng đều nằm trong cache.
    for (const id of load.resultIds) {
      expect(idSet.has(id))
        .withContext('Missing result entity: ' + id)
        .toBeTrue();
    }
  }

  if (load.status === 'success') {
    // E12: server total là số matching có thể > page length.
    // Đây chỉ là sanity check, KHÔNG đòi total === ids.length.
    expect(Number.isInteger(load.total)).toBeTrue();
    expect(load.total).toBeGreaterThanOrEqual(
      load.resultIds.length,
    );
  }

  if (load.status === 'stale') {
    expect(Number.isInteger(load.lastKnownTotal)).toBeTrue();
    expect(load.lastKnownTotal).toBeGreaterThanOrEqual(0);
  }
}
~~~

**Điểm tinh tế:** Object.keys(state.entities) liệt kê cả khóa có value **undefined**. So tập khóa phát hiện key mồ côi; vòng lặp E2/E4 tiếp tục yêu cầu entity tương ứng phải thực sự được định nghĩa. Vì vậy cả trường hợp **ID có entity undefined** và **entity key không nằm trong ids** đều bị phát hiện.

### 11.1. Biến helper thành quy ước của feature test

~~~typescript
import { productsReducer } from './products.reducer';
import { initialProductsState } from './products.state';
import { ProductsPageActions } from './products.actions';
import { assertProductsIntegrity } from './products.integrity.spec-helper';

it('giữ invariant ngay từ trạng thái ban đầu', () => {
  assertProductsIntegrity(initialProductsState);
});

it('giữ invariant khi yêu cầu tải mới', () => {
  const next = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: { keyword: 'angular', page: 1, pageSize: 20 },
      requestId: 11,
    }),
  );

  assertProductsIntegrity(next);
  expect(next.load.status).toBe('loading');
});
~~~

**Không chỉ assert E1–E4.** Nếu chỉ test collection, một reducer có thể xóa entity đúng cách nhưng quên **selectedId**, làm UI giữ lựa chọn mồ côi; collection vẫn đúng còn feature sai.

## 12. Test load success: một query page và nhiều entity cache

### 12.1. Request → response → adapter collection

~~~typescript
// products.reducer.spec.ts
import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';
import {
  initialProductsState,
} from './products.state';
import { productsReducer } from './products.reducer';
import { assertProductsIntegrity } from './products.integrity.spec-helper';

const QUERY_A = {
  keyword: 'angular',
  page: 1,
  pageSize: 20,
};

const P1 = {
  id: 'P-1',
  name: 'Signals',
  priceCents: 10000,
  version: 1,
};

const P2 = {
  id: 'P-2',
  name: 'RxJS',
  priceCents: 20000,
  version: 1,
};

it('upsert cache và lưu resultIds riêng', () => {
  const loading = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: QUERY_A,
      requestId: 101,
    }),
  );

  const success = productsReducer(
    loading,
    ProductsApiActions.loadSucceeded({
      query: QUERY_A,
      requestId: 101,
      response: {
        items: [P2, P1],
        total: 150,
      },
      receivedAtMs: 500,
    }),
  );

  assertProductsIntegrity(success);

  expect(success.ids.slice().sort()).toEqual([
    'P-1',
    'P-2',
  ]);

  expect(success.entities['P-1']?.name).toBe('Signals');

  expect(success.load.status).toBe('success');

  if (success.load.status === 'success') {
    expect(success.load.resultIds).toEqual(['P-2', 'P-1']);
    expect(success.load.total).toBe(150);
  }

  // 150 là server total, không phải số ID cache.
  expect(success.ids.length).toBe(2);
});
~~~

**Chủ đích:** resultIds giữ thứ tự API page (P-2, P-1). ids của adapter không được sử dụng để suy ra thứ tự trang; với sortComparer=false, thứ tự thêm phụ thuộc thao tác, và nếu cache đã có entity trước đó, nó có thể khác thứ tự API page.

### 12.2. Trang khác cập nhật cache nhưng không xóa page trước

~~~typescript
it('upsertMany có thể giữ entity của trang trước', () => {
  const page1 = { keyword: '', page: 1, pageSize: 2 };
  const page2 = { keyword: '', page: 2, pageSize: 2 };

  let state = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: page1,
      requestId: 1,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: page1,
      requestId: 1,
      response: { items: [P1, P2], total: 4 },
      receivedAtMs: 100,
    }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.loadRequested({
      query: page2,
      requestId: 2,
    }),
  );

  const P3 = {
    id: 'P-3',
    name: 'NgRx',
    priceCents: 30000,
    version: 1,
  };

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: page2,
      requestId: 2,
      response: { items: [P3], total: 4 },
      receivedAtMs: 200,
    }),
  );

  assertProductsIntegrity(state);

  expect(state.ids.length).toBe(3);
  expect(state.entities['P-1']).toBeDefined();
  expect(state.entities['P-2']).toBeDefined();
  expect(state.entities['P-3']).toBeDefined();

  if (state.load.status === 'success') {
    expect(state.load.resultIds).toEqual(['P-3']);
    expect(state.load.total).toBe(4);
  }
});
~~~

Đây là tính chất **cache được giữ qua query** của ví dụ. Nếu session policy muốn không cache trang cũ, chọn **setAll** hoặc invalidation khác một cách có chủ đích, và test vòng đời ấy.


## 13. Test duplicate ID, payload sai và version cũ

### 13.1. Hai item trùng ID: lựa chọn của boundary và reducer

~~~typescript
import { preferLatestById } from './products.rules';

it('helper khử trùng ID và giữ version cao', () => {
  const rows = [
    { ...P1, version: 1, name: 'Cũ' },
    { ...P1, version: 3, name: 'Mới' },
    { ...P2, version: 2 },
  ];

  const normalized = preferLatestById(rows);

  expect(normalized.map((p) => p.id)).toEqual([
    'P-1',
    'P-2',
  ]);

  expect(normalized[0].version).toBe(3);
  expect(normalized[0].name).toBe('Mới');
});
~~~

Nếu action Success bị phát với hai item trùng ID, reducer ở phần 8 sẽ dedup. Nhưng **API boundary** đã định nghĩa payload trùng là lỗi:

~~~typescript
import { validateProductsPage } from './validate-products-page';

it('validator từ chối response trùng ID', () => {
  expect(() =>
    validateProductsPage({
      items: [P1, { ...P1, version: 2 }],
      total: 2,
    }),
  ).toThrowError(/Duplicate product ids/);
});
~~~

**Hai test không mâu thuẫn:** một test xác nhận helper phòng vệ trước outcome từ nguồn nội bộ, test kia xác nhận hợp đồng đầu vào API. Hệ thống có thể chọn một policy strict-only khác, nhưng phải rõ tầng nào chịu trách nhiệm báo lỗi.

### 13.2. Snapshot version cũ không ghi đè entity mới

~~~typescript
it('load không ghi version 2 lên entity version 5', () => {
  const newest = {
    ...P1,
    name: 'Product V5',
    version: 5,
  };

  let state = productsReducer(
    initialProductsState,
    ProductsApiActions.productUpserted({
      product: newest,
    }),
  );

  const q = {
    keyword: '',
    page: 1,
    pageSize: 20,
  };

  state = productsReducer(
    state,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 7,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 7,
      response: {
        items: [{ ...P1, version: 2 }],
        total: 1,
      },
      receivedAtMs: 1000,
    }),
  );

  assertProductsIntegrity(state);

  expect(state.entities['P-1']?.version).toBe(5);
  expect(state.entities['P-1']?.name).toBe('Product V5');
  expect(state.load.status).toBe('stale');

  if (state.load.status === 'stale') {
    expect(state.load.reason).toBe('version-conflict');
  }
});
~~~

**Response đến đúng request** chưa chứng minh kết quả còn fresh. Cache giữ entity version mới hơn theo quy tắc **prefer-latest server revision**; reducer đánh dấu **stale/version-conflict** vì tên/category/giá mới có thể đã thay thứ tự hoặc điều kiện filter. UI nên refetch thay vì coi page snapshot cũ là success mới.

### 13.3. Mutation với version thấp hơn không thay state

~~~typescript
it('upsert version thấp hơn không phá reference hoặc freshness', () => {
  const fresh = productsReducer(
    initialProductsState,
    ProductsApiActions.productUpserted({
      product: { ...P1, version: 8 },
    }),
  );

  const old = productsReducer(
    fresh,
    ProductsApiActions.productUpserted({
      product: { ...P1, version: 7, name: 'Tên cũ' },
    }),
  );

  expect(old).toBe(fresh);
  expect(old.entities['P-1']?.version).toBe(8);
  assertProductsIntegrity(old);
});
~~~

Reducer trả **cùng reference** khi outcome không có hiệu lực. Điều này vừa bảo vệ correctness, vừa giúp selectors tránh cập nhật UI không cần thiết.

## 14. Test selection, delete và trạng thái stale liên quan

### 14.1. Không chọn ID không có trong cache

~~~typescript
it('Product Selected không tạo selectedId mồ côi', () => {
  const invalid = productsReducer(
    initialProductsState,
    ProductsPageActions.productSelected({ id: 'P-404' }),
  );

  expect(invalid).toBe(initialProductsState);
  expect(invalid.selectedId).toBeNull();
  assertProductsIntegrity(invalid);
});
~~~

### 14.2. Xóa entity đang chọn phải clear selection và prune result

~~~typescript
it('delete loại ID khỏi entities, ids, selection và resultIds', () => {
  const q = {
    keyword: 'angular',
    page: 1,
    pageSize: 20,
  };

  let state = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 1,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 1,
      response: { items: [P1, P2], total: 25 },
      receivedAtMs: 100,
    }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.productSelected({
      id: 'P-1',
    }),
  );

  expect(state.selectedId).toBe('P-1');

  const deleted = productsReducer(
    state,
    ProductsApiActions.productDeleted({ id: 'P-1' }),
  );

  assertProductsIntegrity(deleted);

  expect(deleted.selectedId).toBeNull();
  expect(deleted.ids.map(String)).not.toContain('P-1');
  expect(deleted.entities['P-1']).toBeUndefined();
  expect(deleted.entities['P-2']).toBeDefined();
  expect(deleted.load.status).toBe('stale');

  if (deleted.load.status === 'stale') {
    expect(deleted.load.resultIds).toEqual(['P-2']);
    expect(deleted.load.lastKnownTotal).toBe(25);
    expect(deleted.load.reason).toBe('mutation');
  }
});
~~~

**Vì sao không assert total = 24?** Query page có thể được server bổ sung item khác hoặc mutation đồng thời từ actor khác; lastKnownTotal=25 là snapshot cũ cần refresh. Tự trừ một rồi coi tổng mới chính xác có thể sai khi pagination/filter thay đổi.

### 14.3. Xóa ID không tồn tại là thao tác vô hiệu

~~~typescript
it('delete unknown id không tạo state mới', () => {
  const next = productsReducer(
    initialProductsState,
    ProductsApiActions.productDeleted({ id: 'missing' }),
  );

  expect(next).toBe(initialProductsState);
  assertProductsIntegrity(next);
});
~~~

Adapter xử lý removeOne có thể bỏ ID không tồn tại, nhưng reducer còn có trách nhiệm **không vô cớ đánh dấu query stale** khi không có entity nào bị xóa.

### 14.4. Selected ID có thể ngoài current resultIds

~~~typescript
it('selection được phép nằm ngoài current resultIds', () => {
  let state = productsReducer(
    initialProductsState,
    ProductsApiActions.productUpserted({ product: P1 }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.productSelected({ id: 'P-1' }),
  );

  const q = { keyword: 'rxjs', page: 1, pageSize: 20 };

  state = productsReducer(
    state,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 3,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 3,
      response: { items: [P2], total: 1 },
      receivedAtMs: 200,
    }),
  );

  assertProductsIntegrity(state);
  expect(state.selectedId).toBe('P-1');

  if (state.load.status === 'success') {
    expect(state.load.resultIds).toEqual(['P-2']);
  }
});
~~~

Đây là **policy của feature minh họa**: selection thuộc cache thay vì current page. Nếu ứng dụng yêu cầu selection phải thuộc trang đang xem, hãy đổi reducer và assertion E5 thành “selectedId thuộc resultIds hoặc null”, rồi clear selection khi query đổi.


## 15. Test setAll, snapshot replacement và ID bị loại

**upsertMany** giữ cache cũ; **setAll** là thay toàn bộ collection. Vì vậy, sau setAll cần kiểm tra tất cả tham chiếu từ **selectedId** và **resultIds**. Không thể mặc định selection vẫn hợp lệ.

### 15.1. Snapshot mới loại sản phẩm đang được chọn

~~~typescript
it('setAll loại entity cũ và dọn selection/resultIds', () => {
  const q = {
    keyword: '',
    page: 1,
    pageSize: 20,
  };

  let state = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 1,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 1,
      response: { items: [P1, P2], total: 2 },
      receivedAtMs: 100,
    }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.productSelected({ id: 'P-2' }),
  );

  const P3 = {
    id: 'P-3',
    name: 'New Product',
    priceCents: 30000,
    version: 2,
  };

  const replaced = productsReducer(
    state,
    ProductsApiActions.snapshotReplaced({
      products: [P1, P3],
    }),
  );

  assertProductsIntegrity(replaced);

  expect(replaced.ids.slice().sort()).toEqual(['P-1', 'P-3']);
  expect(replaced.entities['P-2']).toBeUndefined();
  expect(replaced.selectedId).toBeNull();
  expect(replaced.load.status).toBe('stale');

  if (replaced.load.status === 'stale') {
    expect(replaced.load.resultIds).toEqual(['P-1']);
    expect(replaced.load.reason).toBe('snapshot-replaced');
  }
});
~~~

**Điểm kiểm thử:** Adapter đã thay ids/entities, nhưng reducer phải đồng thời **clear selectedId** và **lọc resultIds**. Nếu chỉ gọi setAll rồi return state, một test kiểm tra adapter selectTotal có thể vẫn pass trong khi UI giữ tham chiếu tới entity đã bị xóa.

### 15.2. Snapshot rỗng phải clear toàn bộ tham chiếu

~~~typescript
it('snapshot rỗng không để lại selection mồ côi', () => {
  let state = productsReducer(
    initialProductsState,
    ProductsApiActions.productUpserted({
      product: P1,
    }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.productSelected({ id: 'P-1' }),
  );

  const empty = productsReducer(
    state,
    ProductsApiActions.snapshotReplaced({
      products: [],
    }),
  );

  assertProductsIntegrity(empty);

  expect(empty.ids.length).toBe(0);
  expect(Object.keys(empty.entities)).toEqual([]);
  expect(empty.selectedId).toBeNull();
});
~~~

Nếu lựa chọn phải được giữ qua một snapshot tạm thời rỗng do loading, **không dùng setAll([]) làm biểu diễn loading**. Loading là trạng thái async riêng; xóa toàn bộ entity cache vì GET chưa xong sẽ tạo churn và làm mất selection không cần thiết.

## 16. Thứ tự ID: sortComparer, API result order và test ổn định

Một adapter với **sortComparer** có thể sắp xếp **ids** theo trường của entity. Nhưng kết quả tìm kiếm API có thể đã xếp theo **relevance, price, stock, rank**. Đừng dùng adapter order thay cho API page order nếu chúng khác nhau.

### 16.1. Test adapter có sortComparer

~~~typescript
import {
  createEntityAdapter,
} from '@ngrx/entity';
import type { Product } from './products.model';

const sortedAdapter = createEntityAdapter<Product>({
  selectId: (product) => product.id,
  sortComparer: (a, b) =>
    a.name.localeCompare(b.name) ||
    a.id.localeCompare(b.id),
});

it('adapter sorted duy trì thứ tự theo name + id', () => {
  let state = sortedAdapter.getInitialState();

  state = sortedAdapter.addMany([
    { id: 'B', name: 'Zulu', priceCents: 10, version: 1 },
    { id: 'A', name: 'Alpha', priceCents: 20, version: 1 },
  ], state);

  expect(state.ids).toEqual(['A', 'B']);

  state = sortedAdapter.updateOne({
    id: 'B',
    changes: { name: 'Aaron' },
  }, state);

  expect(state.ids).toEqual(['B', 'A']);
});
~~~

**Không lấy một sortComparer tùy chọn làm yêu cầu bắt buộc của NgRx Entity.** Adapter của ví dụ xuyên suốt dùng **sortComparer: false** để chỉ quản collection, còn **resultIds** giữ thứ tự API page.

### 16.2. Assert thứ tự nào thì đúng?

- Với **adapter sorted**, test có thể assert chính xác **ids** theo comparator đã khai báo.
- Với **adapter unsorted**, khi chỉ kiểm tra toàn vẹn, so **tập khóa** thay vì ép một thứ tự không phải business requirement.
- Với **resultIds của search**, assert thứ tự API trả về nếu trang phải giữ relevance/order của server.
- Với **selection**, assert selectedId và entity tương ứng, không suy ra selected là phần tử thứ N của ids.

### 16.3. Không thay entity.id qua updateOne khi chưa có migration policy

Một update thông thường:

~~~typescript
const changeName = {
  id: 'P-1',
  changes: {
    name: 'Signals nâng cao',
  },
};
~~~

Hợp lệ vì ID không đổi. Nhưng payload:

~~~typescript
const changeIdentity = {
  id: 'P-1',
  changes: {
    id: 'P-NEW',
  },
};
~~~

Đây là **thay đổi identity**, không đơn thuần đổi field. Tùy phiên bản/implementation adapter có thể xử lý việc đổi key, nhưng các tham chiếu như **selectedId, resultIds, pending request key, foreign keys** không tự sửa theo. Hãy định nghĩa một **rename/migration command** có chủ đích với test toàn vẹn xuyên feature, hoặc thiết kế domain ID bất biến.

## 17. Async race: mutation đang chạy làm invalidation thay vì nhận snapshot cũ

Bất biến cốt lõi của EntityState không tự ngăn những lỗi theo thời gian. Một GET response hợp lệ về mặt schema nhưng **không còn hợp lệ theo ngữ cảnh** cũng phải bị từ chối.

### 17.1. Load cũ về sau mutation

~~~typescript
it('mutation trong lúc loading làm response cũ mất quyền ghi', () => {
  const q = {
    keyword: 'angular',
    page: 1,
    pageSize: 20,
  };

  const loading = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 30,
    }),
  );

  const afterMutation = productsReducer(
    loading,
    ProductsApiActions.productUpserted({
      product: { ...P1, name: 'Mới', version: 5 },
    }),
  );

  // Mutation đã làm query pending không còn authoritative.
  expect(afterMutation.load.status).toBe('idle');

  const oldResponse = productsReducer(
    afterMutation,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 30,
      response: {
        items: [{ ...P1, name: 'Cũ', version: 1 }],
        total: 1,
      },
      receivedAtMs: 100,
    }),
  );

  expect(oldResponse).toBe(afterMutation);
  expect(oldResponse.entities['P-1']?.version).toBe(5);
  assertProductsIntegrity(oldResponse);
});
~~~

**Reducer đã bảo vệ state**, nhưng HTTP của request 30 có thể vẫn tiếp tục tiêu thụ network. Effect cần cancel hoặc tự refetch khi có mutation làm query stale. Việc reducer chuyển idle **không tự tạo request mới**; UI cần một refresh policy để tránh trạng thái không cập nhật.

### 17.2. Query A → B, response A đến cuối

~~~typescript
it('response khác query không ghi đè current result', () => {
  const a = { keyword: 'angular', page: 1, pageSize: 20 };
  const b = { keyword: 'rxjs', page: 1, pageSize: 20 };

  const pendingA = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: a,
      requestId: 71,
    }),
  );

  const pendingB = productsReducer(
    pendingA,
    ProductsPageActions.loadRequested({
      query: b,
      requestId: 72,
    }),
  );

  const lateA = productsReducer(
    pendingB,
    ProductsApiActions.loadSucceeded({
      query: a,
      requestId: 71,
      response: { items: [P1], total: 1 },
      receivedAtMs: 500,
    }),
  );

  expect(lateA).toBe(pendingB);
  expect(lateA.query.keyword).toBe('rxjs');
  expect(lateA.entities['P-1']).toBeUndefined();
  assertProductsIntegrity(lateA);
});
~~~

### 17.3. Cùng query nhưng refresh có requestId mới

~~~typescript
it('requestId mới thắng response của refresh cũ', () => {
  const first = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: QUERY_A,
      requestId: 90,
    }),
  );

  const second = productsReducer(
    first,
    ProductsPageActions.loadRequested({
      query: QUERY_A,
      requestId: 91,
    }),
  );

  const stale = productsReducer(
    second,
    ProductsApiActions.loadSucceeded({
      query: QUERY_A,
      requestId: 90,
      response: { items: [P1], total: 1 },
      receivedAtMs: 100,
    }),
  );

  expect(stale).toBe(second);

  const newest = productsReducer(
    stale,
    ProductsApiActions.loadSucceeded({
      query: QUERY_A,
      requestId: 91,
      response: { items: [P2], total: 1 },
      receivedAtMs: 200,
    }),
  );

  assertProductsIntegrity(newest);

  if (newest.load.status === 'success') {
    expect(newest.load.resultIds).toEqual(['P-2']);
  }
});
~~~

**RequestId không phải entity version:** requestId bảo vệ *lượt query đang được xem*; product.version bảo vệ *bản entity nào mới hơn*. Cần cả hai khi dữ liệu có nhiều nguồn cập nhật.

### 17.4. Reset không cho old session hồi sinh

~~~typescript
it('Reset xóa entity state và bỏ outcome cũ', () => {
  const pending = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: QUERY_A,
      requestId: 101,
    }),
  );

  const reset = productsReducer(
    pending,
    ProductsPageActions.reset(),
  );

  assertProductsIntegrity(reset);

  expect(reset.ids).toEqual([]);
  expect(Object.keys(reset.entities)).toEqual([]);
  expect(reset.selectedId).toBeNull();
  expect(reset.load.status).toBe('idle');

  const late = productsReducer(
    reset,
    ProductsApiActions.loadSucceeded({
      query: QUERY_A,
      requestId: 101,
      response: { items: [P1], total: 1 },
      receivedAtMs: 999,
    }),
  );

  expect(late).toBe(reset);
  assertProductsIntegrity(late);
});
~~~

**Caveat session:** nếu requestId counter bị reset về 1 khi user mới login trong lúc old outcomes vẫn có thể tới, sẽ có khả năng trùng identity. Dùng generation/session scope đủ rộng hoặc request ID không tái sử dụng trong vòng đời Store. Tách cache theo user/tenant và để backend kiểm tra quyền là yêu cầu độc lập.


## 18. Test nhận diện state hỏng: đừng để bộ kiểm tra có false negative

Một test helper đúng phải fail khi state bị phá theo **nhiều cách khác nhau**. Không nên kiểm chứng helper Jasmine bằng **expect(() => assertProductsIntegrity(...)).toThrow()**, vì các matcher của Jasmine thường **ghi nhận expectation failure**, không nhất thiết ném exception. Để minh họa negative testing, viết hàm chẩn đoán thuần trả danh sách lỗi.

~~~typescript
// inspect-products-integrity.ts — helper chỉ dùng trong test.
import type { ProductsState } from './products.state';

export function inspectProductsIntegrity(
  state: ProductsState,
): string[] {
  const issues: string[] = [];
  const ids = state.ids.map(String);
  const idSet = new Set(ids);
  const keys = Object.keys(state.entities);

  if (ids.length !== idSet.size) {
    issues.push('DUPLICATE_ID');
  }

  for (const id of ids) {
    if (!state.entities[id]) {
      issues.push('MISSING_ENTITY_FOR_ID');
    } else if (state.entities[id]?.id !== id) {
      issues.push('ENTITY_ID_MISMATCH');
    }
  }

  for (const key of keys) {
    if (!idSet.has(key)) {
      issues.push('ORPHAN_ENTITY_KEY');
    }
  }

  if (
    state.selectedId !== null &&
    !idSet.has(state.selectedId)
  ) {
    issues.push('DANGLING_SELECTION');
  }

  if (
    state.load.status === 'success' ||
    state.load.status === 'stale'
  ) {
    if (
      new Set(state.load.resultIds).size !==
      state.load.resultIds.length
    ) {
      issues.push('DUPLICATE_RESULT_ID');
    }

    for (const id of state.load.resultIds) {
      if (!idSet.has(id)) {
        issues.push('DANGLING_RESULT_ID');
      }
    }
  }

  return issues;
}
~~~

Một state cố ý hỏng:

~~~typescript
import {
  inspectProductsIntegrity,
} from './inspect-products-integrity';

it('hàm kiểm tra phải phát hiện cấu trúc giả bị hỏng', () => {
  const wrong: ProductsState = {
    ...initialProductsState,
    ids: ['P-1', 'P-1'],
    entities: {
      'P-2': P2,
    },
    selectedId: 'P-404',
    load: {
      status: 'success',
      queryKey: productQueryKey(initialProductsState.query),
      requestId: 1,
      resultIds: ['P-9', 'P-9'],
      total: 2,
      receivedAtMs: 10,
    },
  };

  const issues = inspectProductsIntegrity(wrong);

  expect(issues).toContain('DUPLICATE_ID');
  expect(issues).toContain('MISSING_ENTITY_FOR_ID');
  expect(issues).toContain('ORPHAN_ENTITY_KEY');
  expect(issues).toContain('DANGLING_SELECTION');
  expect(issues).toContain('DUPLICATE_RESULT_ID');
  expect(issues).toContain('DANGLING_RESULT_ID');
});
~~~

Test thứ hai giúp xác nhận **bộ kiểm tra thực sự nhìn thấy lỗi**, thay vì có nhánh logic bỏ sót. Hàm **assertProductsIntegrity** ở phần 11 còn kiểm tra cả **entity.id**, **queryKey** và **server total**; hai helper phục vụ hai mục đích: assert đầy đủ cho state hợp lệ và liệt kê loại lỗi trong một negative fixture.

### 18.1. Mutation testing về mặt tư duy

Thử tưởng tượng vô tình xóa một dòng trong reducer:

- Bỏ **selectedId: null** khi xóa entity đang chọn → test delete và E5 phải fail.
- Bỏ **filter resultIds** khi removeOne → E7 phải fail.
- Dùng **state.ids.length** thay **response.total** → test pagination phải fail.
- Bỏ **isCurrentLoad** → test stale request phải fail.
- Gọi **adapter.upsertMany** bằng Product version cũ → test version phải fail.
- Mutate **state.entities[id]** trực tiếp → frozen-state/runtime checks phải fail.
- Thay **resultIds** bằng **adapter.ids** → test query page cache khác phải fail.

Nếu sửa như trên mà test suite vẫn xanh, bộ test đang có **blind spot**. Đây là cách tư duy mutation testing hữu ích ngay cả khi không chạy công cụ tự động tạo mutants.

## 19. Kiểm tra tính bất biến của reducer và adapter

NgRx selector/OnPush dựa vào tính bất biến và tham chiếu mới khi state thật sự đổi. Một reducer có thể đưa ra kết quả đúng về mặt giá trị nhưng **mutate state cũ**, khiến logic memoization hoặc time-travel khó tin cậy.

### 19.1. Deep-freeze một input riêng cho test

~~~typescript
function deepFreeze<T>(value: T): T {
  if (
    value !== null &&
    typeof value === 'object' &&
    !Object.isFrozen(value)
  ) {
    for (const child of Object.values(
      value as Record<string, unknown>,
    )) {
      deepFreeze(child);
    }

    Object.freeze(value);
  }

  return value;
}
~~~

~~~typescript
it('adapter reducer không được mutate input state', () => {
  // Sao chép plain fixture để không đóng băng fixture chung.
  const privateCopy = JSON.parse(
    JSON.stringify(initialProductsState),
  ) as ProductsState;

  const frozen = deepFreeze(privateCopy);

  const next = productsReducer(
    frozen,
    ProductsApiActions.productUpserted({
      product: P1,
    }),
  );

  expect(next).not.toBe(frozen);
  expect(frozen.ids.length).toBe(0);
  expect(Object.keys(frozen.entities)).toEqual([]);
  expect(next.entities['P-1']).toBeDefined();
  assertProductsIntegrity(next);
});
~~~

**Lưu ý:** JSON clone chỉ phù hợp với state toàn giá trị thuần JSON như ví dụ; nó không phải phương pháp clone tổng quát cho Date/Map/BigInt. Trong NgRx, nên giữ state serializable và sử dụng runtime checks; unit test deep-freeze là một lớp bảo vệ bổ sung.

### 19.2. Referencial equality khi không có thay đổi

~~~typescript
it('action không hợp lệ giữ nguyên state reference', () => {
  const selectedUnknown = productsReducer(
    initialProductsState,
    ProductsPageActions.productSelected({
      id: 'P-404',
    }),
  );

  const deletedUnknown = productsReducer(
    selectedUnknown,
    ProductsApiActions.productDeleted({
      id: 'P-404',
    }),
  );

  expect(selectedUnknown).toBe(initialProductsState);
  expect(deletedUnknown).toBe(initialProductsState);
});
~~~

Không ép mọi action phải tạo object mới. Nếu không có thay đổi thực sự, giữ state reference giúp selector giảm việc tính toán/render lại.

## 20. Randomized state-machine test: chạy nhiều chuỗi action độc lập

Một vài test cố định thường bỏ sót tổ hợp hiếm: **select → load → delete → snapshot replace → retry**. Có thể dùng **seeded pseudo-random generator** để tạo nhiều chuỗi action hợp lệ và gọi **assertProductsIntegrity** sau mỗi bước. Vì seed cố định, khi test fail có thể tái hiện.

~~~typescript
// products.randomized.spec.ts
import { ProductsPageActions, ProductsApiActions } from './products.actions';
import { productsReducer } from './products.reducer';
import { initialProductsState } from './products.state';
import { assertProductsIntegrity } from './products.integrity.spec-helper';
import type { Product } from './products.model';

function randomSource(seedValue: number) {
  let seed = seedValue >>> 0;

  return (max: number) => {
    seed = (
      Math.imul(seed, 1664525) + 1013904223
    ) >>> 0;

    return seed % max;
  };
}

it('400 bước thao tác luôn bảo toàn invariant', () => {
  const nextInt = randomSource(20261216);
  let state = productsReducer(
    initialProductsState,
    ProductsPageActions.reset(),
  );

  let requestId = 1000;

  for (let step = 0; step < 400; step++) {
    const option = nextInt(8);
    const id = 'P-' + String(nextInt(20));
    const version = nextInt(20) + 1;

    const product: Product = {
      id,
      name: 'Product ' + id,
      priceCents: nextInt(10000),
      version,
    };

    switch (option) {
      case 0:
        state = productsReducer(
          state,
          ProductsApiActions.productUpserted({ product }),
        );
        break;

      case 1:
        state = productsReducer(
          state,
          ProductsApiActions.productDeleted({ id }),
        );
        break;

      case 2: {
        const ids = state.ids.map(String);
        const chosen = ids.length > 0
          ? ids[nextInt(ids.length)]
          : null;

        state = productsReducer(
          state,
          ProductsPageActions.productSelected({
            id: chosen,
          }),
        );
        break;
      }

      case 3:
        state = productsReducer(
          state,
          ProductsPageActions.loadRequested({
            query: {
              keyword: step % 2 === 0 ? 'angular' : 'rxjs',
              page: 1 + nextInt(3),
              pageSize: 20,
            },
            requestId: ++requestId,
          }),
        );
        break;

      case 4:
        if (state.load.status === 'loading') {
          const q = state.query;
          const rid = state.load.requestId;

          state = productsReducer(
            state,
            ProductsApiActions.loadSucceeded({
              query: q,
              requestId: rid,
              response: {
                items: [product],
                total: 25,
              },
              receivedAtMs: step,
            }),
          );
        }
        break;

      case 5:
        if (state.load.status === 'loading') {
          state = productsReducer(
            state,
            ProductsApiActions.loadFailed({
              query: state.query,
              requestId: state.load.requestId,
              message: 'Simulated failure',
            }),
          );
        }
        break;

      case 6: {
        const subset = state.ids
          .map(String)
          .filter((_, index) => index % 2 === 0)
          .map((key) => state.entities[key])
          .filter((p): p is Product => p !== undefined);

        state = productsReducer(
          state,
          ProductsApiActions.snapshotReplaced({
            products: subset,
          }),
        );
        break;
      }

      default:
        state = productsReducer(
          state,
          ProductsPageActions.reset(),
        );
        break;
    }

    // Kiểm tra SAU TỪNG action, không chỉ cuối 400 bước.
    assertProductsIntegrity(state);
  }
});
~~~

**Đây là seeded randomized test, chưa phải full property-based testing.** Nó có ích vì mô phỏng nhiều đường cập nhật, nhưng các distribution/operation được lập trình thủ công. Một thư viện như **fast-check** có thể sinh/shrink chuỗi hành động để rút ngắn ca fail; khi tích hợp phải đảm bảo generator chỉ tạo action có schema và preconditions phù hợp.

### 20.1. Vì sao assert sau từng bước?

Giả sử bước 70 xóa entity và tạo selectedId mồ côi; bước 71 Reset vô tình “sửa” lại toàn vẹn. Nếu chỉ assert sau bước 400, test sẽ xanh dù state từng sai ở bước 70. Kiểm tra **sau mỗi transition** xác định được bước đầu tiên phá bất biến.

### 20.2. Seed và shrink

Khi fail, log tối thiểu **seed, số bước, loại action, các ID không nhạy cảm**; không log toàn bộ Product DTO của môi trường thật. Với property-based test, dùng shrink tìm chuỗi ngắn nhất như:

~~~text
1. ProductUpserted(P-1)
2. ProductSelected(P-1)
3. ProductDeleted(P-1)
=> selectedId vẫn là P-1, vi phạm E5.
~~~

Một counterexample ba bước dễ giải thích và sửa hơn log ngẫu nhiên 400 bước không có ghi chú.


## 21. Effect HTTP: nơi bảo vệ input và hủy request, không thay reducer invariant

NgRx reducer kiểm tra outcome **sau khi** action được phát. Để tránh network thừa, Effect cần quản lý subscription. Với một query hiện hành, **switchMap** hủy GET của query cũ khi đổi filter; **takeUntil** dừng GET khi reset hoặc mutation khiến pending result không còn đáng tin.

### 21.1. API service trả response đã validate

~~~typescript
// products.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { map } from 'rxjs';

import type { ProductQuery } from './products.model';
import { validateProductsPage } from './validate-products-page';

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: ProductQuery) {
    return this.http.get<unknown>('/api/products', {
      params: {
        keyword: query.keyword,
        page: String(query.page),
        pageSize: String(query.pageSize),
      },
    }).pipe(
      // Validation error đi tới catchError của Effect.
      map((response) => validateProductsPage(response)),
    );
  }
}
~~~

**Vì sao HTTP nhận unknown?** Generic type của HttpClient chỉ là **type annotation tại compile time**, không chứng minh JSON thực từ server hợp lệ. **validateProductsPage** kiểm tra runtime; khi payload trùng ID, thiếu field hoặc total vô lý, nó phát lỗi và Effect chuyển thành **Load Failed**, không phát success action chứa state hỏng.

### 21.2. Effect của một query hiện hành

~~~typescript
// products.effects.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  catchError,
  filter,
  map,
  of,
  switchMap,
  takeUntil,
  withLatestFrom,
} from 'rxjs';

import {
  ProductsApiActions,
  ProductsPageActions,
} from './products.actions';
import { ProductsApi } from './products.api';
import {
  normalizeProductQuery,
  productQueryKey,
} from './products.model';
import { selectProductsState } from './products.selectors';

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(ProductsApi);
  private readonly store = inject(Store);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(ProductsPageActions.loadRequested),

      // Một query hiện hành: query mới thay query trước.
      switchMap(({ query, requestId }) => {
        const normalized = normalizeProductQuery(query);

        const invalidation$ = this.actions$.pipe(
          ofType(
            ProductsPageActions.reset,
            ProductsApiActions.productUpserted,
            ProductsApiActions.productDeleted,
            ProductsApiActions.snapshotReplaced,
          ),
          // NgRx Actions đến sau reducer. Chỉ hủy khi mutation
          // thật sự làm lượt query này mất quyền được ghi state.
          withLatestFrom(this.store.select(selectProductsState)),
          filter(([, current]) =>
            current.load.status !== 'loading' ||
            current.load.requestId !== requestId ||
            current.load.queryKey !== productQueryKey(normalized),
          ),
        );

        return this.api.search(normalized).pipe(
          map((response) =>
            ProductsApiActions.loadSucceeded({
              query: normalized,
              requestId,
              response,
              receivedAtMs: Date.now(),
            }),
          ),

          // Catch ở inner để lỗi một GET không giết Effect.
          catchError(() =>
            of(ProductsApiActions.loadFailed({
              query: normalized,
              requestId,
              message: 'Không tải được danh sách sản phẩm.',
            })),
          ),

          // Chỉ hủy khi reducer đã invalidated pending work.
          // Upsert version cũ không thay state => không hủy.
          takeUntil(invalidation$),
        );
      }),
    ),
  );
}
~~~

**Hai lớp cùng giữ đúng state:**

- **Effect** ngăn GET cũ tiếp tục và tránh phát success sau khi query đã thay, reset hoặc mutation xảy ra.
- **Reducer** so queryKey/requestId; mutation khiến trạng thái loading không còn, nên outcome trễ từ nguồn khác không được ghi state.

**Lựa chọn policy:** một event **productUpserted** version cũ mà reducer bỏ qua **không hủy** GET hiện hành. Sau khi reducer xử lý mutation, Effect đọc state: nếu current request vẫn đang loading với cùng requestId/queryKey, event đó không làm mất quyền của GET. Nếu reducer chuyển idle/stale/reset, **takeUntil** mới hủy inner. Cách này dựa trên thứ tự NgRx reducer xử lý action trước luồng Effects; cần test với provider/runtime NgRx đang sử dụng.

**Khác biệt quan trọng:** action **Product Deleted** chỉ phát sau khi server xác nhận xóa. Với optimistic delete cần thêm action rollback/reconcile và tests riêng; không coi cancellation của HTTP mutation là rollback.

### 21.3. Root/feature provider

~~~typescript
// app.config.ts
import type { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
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

~~~typescript
// app.routes.ts
import type { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { productsFeature } from './products/products.reducer';
import { ProductsEffects } from './products/products.effects';

export const routes: Routes = [
  {
    path: 'products',
    providers: [
      provideState(productsFeature),
      provideEffects(ProductsEffects),
    ],
    loadComponent: () =>
      import('./products/products-page.component').then(
        (m) => m.ProductsPageComponent,
      ),
  },
];
~~~

**provideState** tại route đăng ký một slice vào Store ứng dụng, không tạo Store riêng cho từng component. Khi rời route, vòng đời injector/slice tùy Router; **không được coi rời URL là tự động reset dữ liệu riêng tư**. Session owner phải phát Reset khi lifecycle yêu cầu và dọn các cache khác có quyền riêng.


## 22. Test Effect + EntityState bằng HttpTestingController

Reducer tests chứng minh từng outcome giữ invariant; HTTP tests chứng minh **Effect tạo/hủy request** và outcome đi qua validation trước khi chạm reducer. Dùng NgRx Store thật trong TestBed cùng testing backend Angular.

### 22.1. Cấu hình

~~~typescript
// products.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  Store,
  provideStore,
  provideState,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { productsFeature } from './products.reducer';
import { ProductsEffects } from './products.effects';
import {
  ProductsPageActions,
  ProductsApiActions,
} from './products.actions';
import { selectProductsState } from './products.selectors';
import { assertProductsIntegrity } from './products.integrity.spec-helper';

describe('Products entity integrity and HTTP', () => {
  let store: Store;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(productsFeature),
        provideEffects(ProductsEffects),
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các test dưới đây là những ca độc lập.
});
~~~

**Thứ tự:** provideHttpClient() trước provideHttpClientTesting(). Đây là test feature trong TestBed scope, không chứng minh Router lazy route injector lifetime. Nếu cần kiểm tra deep link/route reuse, thêm RouterTestingHarness với providers tương đương production.

### 22.2. Success cập nhật collection và query metadata

~~~typescript
it('một GET cập nhật ids/entities và resultIds', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 1,
  }));

  expect(current().load.status).toBe('loading');

  const req = http.expectOne((r) =>
    r.url === '/api/products' &&
    r.params.get('keyword') === 'angular' &&
    r.params.get('page') === '1',
  );

  req.flush({
    items: [P2, P1],
    total: 50,
  });

  const state = current();
  assertProductsIntegrity(state);

  expect(state.ids.length).toBe(2);

  if (state.load.status === 'success') {
    expect(state.load.resultIds).toEqual(['P-2', 'P-1']);
    expect(state.load.total).toBe(50);
  }
});
~~~

Đừng chỉ assert **HTTP đã gửi**. Phải đọc state sau outcome và xác nhận **cả dữ liệu adapter và metadata truy vấn**.

### 22.3. GET A bị hủy khi filter B thay A

~~~typescript
it('switchMap hủy request A khi query B đến', () => {
  const qA = { keyword: 'angular', page: 1, pageSize: 20 };
  const qB = { keyword: 'rxjs', page: 1, pageSize: 20 };

  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: qA,
    requestId: 10,
  }));

  const reqA = http.expectOne(
    (r) => r.params.get('keyword') === 'angular',
  );

  store.dispatch(ProductsPageActions.loadRequested({
    query: qB,
    requestId: 11,
  }));

  expect(reqA.cancelled).toBeTrue();

  const reqB = http.expectOne(
    (r) => r.params.get('keyword') === 'rxjs',
  );

  reqB.flush({
    items: [P2],
    total: 1,
  });

  const state = current();
  assertProductsIntegrity(state);

  expect(state.query.keyword).toBe('rxjs');
  expect(state.entities['P-1']).toBeUndefined();

  if (state.load.status === 'success') {
    expect(state.load.resultIds).toEqual(['P-2']);
  }
});
~~~

**GET A bị unsubscribe** không chứng minh server chưa xử lý một thao tác ghi; trong ví dụ chỉ là GET query. Reducer stale guard vẫn cần vì không phải mọi nguồn outcome đều đến từ HttpClient có teardown.

### 22.4. Mutation đang loading hủy GET cũ

~~~typescript
it('mutation vô hiệu hóa pending result và cancel HTTP', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 20,
  }));

  const pending = http.expectOne(
    (r) => r.url === '/api/products',
  );

  store.dispatch(ProductsApiActions.productUpserted({
    product: { ...P1, version: 5 },
  }));

  expect(pending.cancelled).toBeTrue();

  const state = current();
  assertProductsIntegrity(state);

  expect(state.load.status).toBe('idle');
  expect(state.entities['P-1']?.version).toBe(5);
});
~~~

**Hai tầng:** Effect unsubscribe GET; reducer giữ entity vừa cập nhật và bỏ quyền ghi của snapshot pending. Ứng dụng vẫn cần chính sách refresh tiếp theo để list không nằm ở idle mãi.


### 22.5. API trả duplicate ID: state không nhận payload lỗi

~~~typescript
it('invalid response không phá entity state', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 30,
  }));

  const req = http.expectOne(
    (r) => r.url === '/api/products',
  );

  req.flush({
    items: [P1, { ...P1, version: 2 }],
    total: 2,
  });

  const state = current();

  assertProductsIntegrity(state);
  expect(state.load.status).toBe('error');
  expect(state.ids.length).toBe(0);
  expect(Object.keys(state.entities)).toEqual([]);
});
~~~

Validator phát lỗi khi trùng ID; **catchError ở inner Effect** chuyển thành Load Failed. Payload hỏng **không được cập nhật một phần** vào entities. Nếu chọn policy dedup thay vì fail, phải sửa validator và test theo cùng hợp đồng.

### 22.6. HTTP 500 không làm Effect ngừng nhận action

~~~typescript
it('sau lỗi 500 vẫn nhận lượt tải tiếp theo', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 40,
  }));

  const failing = http.expectOne(
    (r) => r.url === '/api/products',
  );

  failing.flush(
    { debug: 'raw server info' },
    { status: 500, statusText: 'Server Error' },
  );

  expect(current().load.status).toBe('error');

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 41,
  }));

  const next = http.expectOne(
    (r) => r.url === '/api/products',
  );

  next.flush({ items: [P1], total: 1 });

  expect(current().load.status).toBe('success');
  assertProductsIntegrity(current());
});
~~~

Nếu catchError nằm ngoài toàn bộ action stream rồi kết thúc Effect, lượt thứ hai có thể không tạo GET. Đặt catch trong inner HTTP như ví dụ để một lỗi không giết feature.

### 22.7. Reset đồng thời xóa cache và hủy HTTP

~~~typescript
it('Reset xóa data và abort request đang pending', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 60,
  }));

  const pending = http.expectOne(
    (r) => r.url === '/api/products',
  );

  store.dispatch(ProductsPageActions.reset());

  expect(pending.cancelled).toBeTrue();
  expect(current().ids).toEqual([]);
  expect(current().selectedId).toBeNull();
  expect(current().load.status).toBe('idle');
  assertProductsIntegrity(current());
});
~~~

**Reset trong Store không tự hủy HTTP**; Effect nghe Reset nên mới unsubscribe. Nếu data cache nằm ngoài Store, session owner còn phải invalidate cache đó.

### 22.8. Test nhập sai schema không đồng nghĩa lỗi mạng

~~~typescript
it('response thiếu Product.id không được báo success', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 70,
  }));

  const request = http.expectOne(
    (r) => r.url === '/api/products',
  );

  request.flush({
    items: [
      { name: 'Không có ID', priceCents: 100, version: 1 },
    ],
    total: 1,
  });

  expect(current().load.status).toBe('error');
  expect(current().ids).toEqual([]);
  assertProductsIntegrity(current());
});
~~~

**Status HTTP 200 không tự chứng minh entity response hợp lệ.** Một response malformed có thể có transport success nhưng **schema validation failure**. Nên phân biệt nhóm lỗi này trong monitoring nếu cần, thay vì gắn nhãn lỗi kết nối.


### 22.9. Upsert version cũ không hủy lượt query còn hợp lệ

~~~typescript
it('mutation no-op không làm GET pending bị hủy', () => {
  const current = store.selectSignal(selectProductsState);

  // Cache có P-1 v5 trước khi bắt đầu query.
  store.dispatch(ProductsApiActions.productUpserted({
    product: { ...P1, version: 5, name: 'Mới' },
  }));

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 81,
  }));

  const pending = http.expectOne(
    (r) => r.url === '/api/products',
  );

  // Event v3 bị reducer bỏ, không thay load.status.
  store.dispatch(ProductsApiActions.productUpserted({
    product: { ...P1, version: 3, name: 'Cũ' },
  }));

  expect(pending.cancelled).toBeFalse();
  expect(current().load.status).toBe('loading');

  pending.flush({
    items: [{ ...P1, version: 4, name: 'Snapshot' }],
    total: 1,
  });

  // GET hoàn thành, nhưng entity cache v5 mới hơn payload v4.
  // Không gọi current query là fresh success.
  expect(current().load.status).toBe('stale');
  expect(current().entities['P-1']?.version).toBe(5);
  expect(current().entities['P-1']?.name).toBe('Mới');
  assertProductsIntegrity(current());
});
~~~

Nếu Effect lắng nghe mọi productUpserted mà không xét reducer đã thay state hay chưa, nó có thể unsubscribe GET nhưng để state **loading mãi**. Test này buộc hai tầng thống nhất cùng một policy.

### 22.10. Delete của ID chưa nằm trong cache vẫn invalidates query pending

~~~typescript
it('server delete unknown ID cũng làm snapshot pending hết hiệu lực', () => {
  const current = store.selectSignal(selectProductsState);

  store.dispatch(ProductsPageActions.loadRequested({
    query: QUERY_A,
    requestId: 82,
  }));

  const pending = http.expectOne(
    (r) => r.url === '/api/products',
  );

  // Product có thể thuộc response pending dù chưa từng vào cache.
  store.dispatch(ProductsApiActions.productDeleted({
    id: 'P-OUTSIDE-CACHE',
  }));

  expect(pending.cancelled).toBeTrue();
  expect(current().load.status).toBe('idle');
  assertProductsIntegrity(current());
});
~~~

**Vì sao khác delete unknown khi idle?** Khi idle không có snapshot pending cần vô hiệu, nên reducer trả nguyên state. Khi loading, deletion đã được server xác nhận có thể ảnh hưởng dữ liệu sắp đến dù ID chưa có trong cache; state phải chuyển idle và Effect hủy GET.



## 23. Test selectors: dữ liệu hiển thị phải đúng lớp

Selector tests độc lập với HTTP và Angular component. Chúng kiểm tra consumer có vô tình lấy **cachedEntityCount** làm server total, hay dùng **selectAll** thay resultIds.

### 23.1. Dùng một state có cache nhiều hơn result hiện hành

~~~typescript
// products.selectors.spec.ts
import {
  selectCachedEntityCount,
  selectAllCachedProducts,
  selectSelectedProduct,
  selectVisibleProducts,
  selectProductListView,
} from './products.selectors';

it('selectors phân biệt cache, current result và total', () => {
  const q = { keyword: '', page: 1, pageSize: 10 };

  let state = productsReducer(
    initialProductsState,
    ProductsApiActions.productUpserted({ product: P1 }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 15,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 15,
      response: { items: [P2], total: 90 },
      receivedAtMs: 100,
    }),
  );

  state = productsReducer(
    state,
    ProductsPageActions.productSelected({ id: 'P-1' }),
  );

  const root = { products: state };

  expect(selectCachedEntityCount(root)).toBe(2);
  expect(selectAllCachedProducts(root).length).toBe(2);
  expect(selectVisibleProducts(root).map((p) => p.id))
    .toEqual(['P-2']);
  expect(selectSelectedProduct(root)?.id).toBe('P-1');

  const vm = selectProductListView(root);

  expect(vm.total).toBe(90);
  expect(vm.visible.length).toBe(1);
  expect(vm.status).toBe('success');
  assertProductsIntegrity(state);
});
~~~

**Nếu test chỉ dùng một query với tất cả dữ liệu nằm trong cùng page**, cached count và visible count thường bằng nhau, nên một selector sai vẫn có thể pass. Cố ý tạo cache ngoài result để bắt đúng lỗi này.

### 23.2. Stale view không khẳng định server total mới

~~~typescript
it('sau xóa, view phân biệt lastKnownTotal với total mới', () => {
  const q = { keyword: '', page: 1, pageSize: 10 };

  let state = productsReducer(
    initialProductsState,
    ProductsPageActions.loadRequested({
      query: q,
      requestId: 20,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.loadSucceeded({
      query: q,
      requestId: 20,
      response: { items: [P1, P2], total: 100 },
      receivedAtMs: 500,
    }),
  );

  state = productsReducer(
    state,
    ProductsApiActions.productDeleted({ id: 'P-1' }),
  );

  const vm = selectProductListView({
    products: state,
  });

  expect(vm.status).toBe('stale');
  expect(vm.total).toBeNull();
  expect(vm.lastKnownTotal).toBe(100);
  expect(vm.visible.map((p) => p.id)).toEqual(['P-2']);
  assertProductsIntegrity(state);
});
~~~

### 23.3. Selector không được mutate ids/resultIds để sort

Sai:

~~~typescript
// SAI: sort() sửa array đầu vào của selector.
const resultIds = state.load.resultIds as string[];
resultIds.sort();
~~~

Đúng:

~~~typescript
// Chỉ khi UI thực sự cần sort client:
const sortedIds = [...state.load.resultIds].sort();
~~~

Trong ví dụ này, **server page order là nguồn hiển thị**, nên không cần sort ở selector. Nếu sản phẩm dùng sort client, hãy tạo derived array mới và test thứ tự rõ; không mutate resultIds vì nó nằm trong NgRx Store.


## 24. Những ranh giới ngoài adapter vẫn phải bảo toàn

### 24.1. Multi-tenant: cùng Product ID không chắc cùng entity

Giả sử hai workspace đều có Product ID **P-1**. Nếu dùng adapter selectId chỉ bằng product.id trong một cache dùng chung, Product của workspace B có thể ghi lên Product A.

Có hai thiết kế cơ bản:

- **Session-scoped cache:** khi đổi workspace, clear feature và pending requests trước khi tải B. Khi đó product.id có thể đủ trong *scope đã tách*.
- **Composite key:** nếu phải cache đồng thời nhiều workspace, định danh entity gồm cả workspace và product.

~~~typescript
import { createEntityAdapter } from '@ngrx/entity';

type WorkspaceProduct = Product & {
  workspaceId: string;
};

const scopedProductAdapter =
  createEntityAdapter<WorkspaceProduct>({
    selectId: (p) => p.workspaceId + '::' + p.id,
    sortComparer: false,
  });
~~~

Với composite key, bất biến E4 cần đổi thành:

~~~typescript
// Sơ đồ assertion khái niệm:
const expectedKey = product.workspaceId + '::' + product.id;
expect(actualEntityKey).toBe(expectedKey);
~~~

Không thể tiếp tục assert **entities[key].id === key**, vì key giờ bao gồm workspace. **Bất biến đúng là adapter.selectId(entity) khớp khóa**. Bài xuyên suốt dùng Product ID chuỗi đơn nên helper so trực tiếp entity.id; khi thay schema phải đổi helper ngay.

### 24.2. SSR, hydration và state persistence

Một snapshot lưu trong **localStorage** hoặc truyền từ SSR có thể không còn hợp lệ sau khi app được nâng phiên bản. Trước khi hydrate EntityState:

1. Kiểm tra schema/state version.
2. Kiểm tra ids/entities đúng tập khóa, không duplicate hoặc missing.
3. Kiểm tra selectedId và resultIds vẫn hợp lệ, hoặc clear chúng.
4. Kiểm tra scope user/tenant và cache freshness.
5. Nếu không chắc, **bỏ snapshot và tải lại từ server** thay vì cố vá dữ liệu sai.
6. Không tái sử dụng state riêng tư của SSR request A cho request B.

**Không đưa dữ liệu cá nhân vào localStorage/TransferState theo mặc định.** Tính serializable không đồng nghĩa được phép persistence. Server vẫn phải xác thực quyền đọc hoặc thao tác theo từng endpoint.

### 24.3. Entity cache eviction phải cập nhật tham chiếu

Nếu cache có giới hạn 1.000 sản phẩm và thuật toán eviction xóa P-1, test phải kiểm tra:

- **ids/entities** không còn P-1.
- Nếu selectedId=P-1: clear selection hoặc có policy lazy re-fetch.
- Nếu resultIds chứa P-1: đánh dấu result stale, prune ID hoặc giữ query record và re-fetch khi render.
- Nếu một component detail còn phụ thuộc P-1, eviction không được tự biến detail thành success với product undefined.

Nếu không muốn làm phức tạp selection, giữ **pin/reference count** cho entity đang được sử dụng hoặc dùng cache policy per-query; không xóa ngẫu nhiên các key đang có consumer.

### 24.4. Foreign keys giữa các feature

~~~text
orders.entities["O-1"]
  -> lineItems:
       productId = "P-1"

products.entities["P-1"]
  -> Product cache có thể tồn tại hoặc chưa được tải
~~~

Không được coi mọi **productId trong đơn hàng** là lỗi nếu Products cache chưa tải P-1; đó thường là **weak reference** có thể fetch theo yêu cầu. Ngược lại, selectedId và resultIds trong chính Product feature được định nghĩa là **strong reference** nên phải tồn tại trong entities. Viết test theo ý nghĩa tham chiếu, không áp một quy tắc chung “mọi foreign key đều phải có” cho toàn ứng dụng.

### 24.5. Reserved keys và ID format

Entities được lưu trong dictionary JavaScript. Đối với ID đến từ nguồn không tin cậy, cần validation độ dài, ký tự, namespace và chống **key đặc biệt** (ví dụ các chuỗi có thể tương tác với prototype nếu dùng object thuần). Việc dùng adapter không thay schema validation và chính sách bảo mật dữ liệu.

Domain có thể quy định Product ID chỉ được chứa chữ/số/dấu gạch ngang/gạch dưới, hoặc dùng UUID. Khi chuẩn hóa ID, phải bảo đảm hai ID hợp lệ không vô tình collapse thành một key như **P-01** và **P-1** nếu chúng thực sự khác nhau theo backend.

## 25. Optimistic update và rollback: giữ toàn vẹn xuyên nhiều bước

Một nút Xóa có thể cần phản hồi UI ngay lập tức trước khi server xác nhận. Nếu reducer xóa entity khỏi ids/entities/selectedId/resultIds trước HTTP, rồi DELETE thất bại, việc chỉ **addOne entity trở lại** không tự khôi phục selection, vị trí trong result hoặc total.

### 25.1. Những gì rollback phải quyết định

Giả sử trước thao tác:

~~~text
ids = ["P-1","P-2"]
entities = {P-1, P-2}
resultIds = ["P-2","P-1"]   // thứ tự của query
selectedId = "P-1"
load = success {total:15}
~~~

Optimistic delete P-1 dẫn tới:

~~~text
ids = ["P-2"]
entities = {P-2}
resultIds = ["P-2"]
selectedId = null
load = stale {lastKnownTotal:15}
~~~

Server trả 409. Có ít nhất ba lựa chọn nghiệp vụ:

1. **Rollback theo snapshot trước mutation**, nhưng chỉ nếu không có action mới nào đã thay đổi cùng state trong lúc chờ.
2. **Fetch lại authoritative state từ server**, thường an toàn khi có nhiều actor/concurrency.
3. **Giữ state stale và hiện conflict**, cho người dùng chọn retry/reload.

Không nên vô điều kiện gán **stateBeforeDelete** trở lại vì sau đó user có thể đã chọn P-2 hoặc đổi query; rollback snapshot cũ sẽ ghi đè các hành động mới.

### 25.2. Identity của mutation và revision bảo vệ rollback

Một thiết kế optimistic hoàn chỉnh cần:

~~~typescript
type PendingDelete = {
  mutationId: string;
  productId: string;
  previousEntity: Product;
  previousSelectedId: string | null;
  previousResultIndex: number | null;
  baseVersion: number;
};
~~~

Reducer có thể giữ một **pendingMutations** dictionary theo mutationId, áp chính sách rollback chỉ khi mutation vẫn hiện hành và state chưa bị thay thế bởi revision mới. Nếu hai thao tác optimistic trên cùng entity chồng nhau, cần thứ tự hoặc reconciliation cụ thể.

**Phạm vi của bài:** không cung cấp reducer optimistic đầy đủ vì nó phụ thuộc nghiệp vụ, nhưng bộ test toàn vẹn tối thiểu phải có:

- **Optimistic Deleted → API Succeeded**: P-1 biến mất vĩnh viễn khỏi collection và references.
- **Optimistic Deleted → API Failed**: rollback/re-fetch không tạo ID trùng hoặc selection mồ côi.
- **Optimistic Deleted(P-1) → Load Query B → API Failed(P-1)**: rollback không ghi đè query B.
- **Delete(P-1) → server version mới của P-1 → rollback cũ**: version mới không bị snapshot cũ ghi đè.
- **Logout trong lúc pending delete**: không phục hồi dữ liệu phiên cũ vào Store mới.

### 25.3. Mối quan hệ với NgRx Effects

NgRx Effect có thể dùng **concatMap** nếu mutation phải được xử lý lần lượt, **exhaustMap** nếu bỏ double-click cùng command, hoặc policy per-entity nếu nhiều sản phẩm độc lập. **switchMap hủy HTTP ở client không bảo đảm server rollback thao tác xóa**. Với mutation quan trọng, luôn kiểm tra trạng thái server/idempotency và thiết kế outcome rõ.

### 25.4. Một bảng kiểm thêm cho optimistic state

| Tình huống | Bất biến phải giữ |
| --- | --- |
| Thao tác đang pending | Entity hiện tại và pending mutation tương thích |
| Server thành công | Không có rollback muộn làm entity sống lại |
| Server thất bại | Không nhân đôi ID, không tạo entity/selection mồ côi |
| Query đổi giữa hai outcome | Không khôi phục resultIds của query trước |
| Entity version đã tăng | Không ghi version cũ lên mới |
| Logout/đổi tenant | Không phục hồi dữ liệu của scope cũ |

**Khái niệm cốt lõi:** Một action có thể cần cập nhật nhiều trường state theo cùng một transaction đồng bộ trong reducer. Bất biến cấu trúc và bất biến nghiệp vụ phải được assert sau mỗi bước, kể cả bước rollback.


## 26. Bài tập thực hành và tự đối chiếu

Mỗi bài dưới đây là **một tình huống độc lập**. Đọc yêu cầu, tự viết state hoặc test trước khi so với phần tự đối chiếu. Các con số không cộng dồn giữa các bài.

### Bài tập A — So độ dài không phát hiện lỗi

~~~text
ids = ["P-1","P-2"]
entities:
  "P-2" -> {id:"P-2", name:"B"}
  "P-3" -> {id:"P-3", name:"C"}
~~~

**Yêu cầu:** Hai cấu trúc có cùng số phần tử. Nêu hai bất biến bị phá và cách assert.

**Tự đối chiếu:** **P-1 thiếu entity** (E2); **P-3 là entity mồ côi không có ID trong ids** (E3). So tập khóa của Object.keys(entities) và ids sau sort phải bằng nhau, đồng thời verify mỗi entity.id khớp key.

### Bài tập B — ID trùng

~~~text
ids = ["P-1","P-1","P-2"]
entities có đúng P-1 và P-2
~~~

**Yêu cầu:** Invariant nào fail dù mọi ID trong ids đều có entity?

**Tự đối chiếu:** E1: **Set(ids).size = 2** khác **ids.length = 3**. Cần assert uniqueness, không chỉ kiểm tra mọi ID đều có entity.

### Bài tập C — Entity đúng key nhưng selectedId sai

Sau khi delete P-2, adapter đã remove P-2 khỏi ids/entities. **selectedId** vẫn là P-2.

**Yêu cầu:** Adapter có tự giải quyết không? Viết hai assertion.

**Tự đối chiếu:** Adapter không quản selectedId. Reducer phải clear selection khi delete đúng ID. Assert **entities['P-2'] === undefined** và **selectedId === null**, rồi gọi assertProductsIntegrity để bắt E5.

### Bài tập D — Page count khác total

API trả page 3 gồm 8 sản phẩm, server báo **total=68**. Cache trước đó có 30 entity không nằm trong page này.

**Yêu cầu:** Chỉ số nào nên trả cho widget “Tổng phù hợp”, “Số đang xem”, “Số đã cache”?

**Tự đối chiếu:** **68** = serverMatchingTotal; **8** = resultIds.length/visible count; số cache có thể là **38** nếu 8 entity đều mới, ít hơn nếu trùng. Dùng adapter selectTotal để trả “Tổng phù hợp” là sai, trừ khi server contract bảo đảm cache chứa trọn toàn tập.

### Bài tập E — Hai trang cùng cache

~~~text
Page 1 resultIds = ["P-1","P-2"]
Page 2 resultIds = ["P-3","P-4"]
Cache sau khi tải hai trang có 4 entity
~~~

**Yêu cầu:** Khi hiển thị page 2, có nên dùng adapter selectAll không?

**Tự đối chiếu:** Không nếu UI chỉ hiển thị page 2; dùng **resultIds của page 2** để lấy Product từ entities. Adapter selectAll trả cả P-1/P-2 từ cache. Khi một lần load khác tới, query result phải được gắn với queryKey/requestId hiện hành.

### Bài tập F — Payload trùng ID khác version

API trả hai row P-1, version 2 và version 5.

**Yêu cầu:** Hai chính sách xử lý hợp lý? Test ở đâu?

**Tự đối chiếu:** Có thể **từ chối payload tại API validator** và phát Load Failed; hoặc **dedup theo version cao nhất** ở normalization boundary có chủ đích. Nếu validator strict, test invalid response không chạm reducer. Nếu dedup, test helper và invariant ID uniqueness/resultIds uniqueness. Đừng để cùng endpoint lúc fail lúc silently choose tùy component.

### Bài tập G — Sort adapter khác API relevance

Server trả resultIds **["P-9","P-3","P-7"]** theo relevance, còn adapter có sortComparer theo name và ids thành **["P-3","P-7","P-9"]**.

**Yêu cầu:** UI search theo relevance nên đọc tập nào?

**Tự đối chiếu:** Dùng **resultIds** để giữ thứ tự server. Adapter ids dành cho normalized collection; comparator chỉ ảnh hưởng adapter selectAll. Test phải assert thứ tự resultIds độc lập.

### Bài tập H — Đổi id bằng updateOne

Product ở key P-1 được update thành object có id=P-NEW.

**Yêu cầu:** Những trường liên quan nào phải kiểm tra?

**Tự đối chiếu:** Cần bảo đảm **adapter key khớp selectId(product)**, selectedId, resultIds, pending request identity, foreign keys và cache/query references. Nếu domain ID bất biến, từ chối update identity. Nếu phải rename, làm transaction/migration có test; không coi đó là update field thông thường.

### Bài tập I — Result ID không còn entity

~~~text
resultIds = ["P-1","P-5"]
ids = ["P-1"]
entities có duy nhất P-1
~~~

**Yêu cầu:** Selector có thể filter P-5 để không crash. Vậy state đã đúng chưa?

**Tự đối chiếu:** **Chưa.** E7 bị phá: resultIds phải là tập con của ids. Selector filter chỉ là phòng vệ hiển thị; assertProductsIntegrity vẫn phải fail. Reducer removeOne/setAll phải prune resultIds hoặc đánh dấu result invalid.


### Bài tập J — Delete nhưng total không chắc

Trước delete: **resultIds có 10 ID**, **total=100**. User xóa một entity mà server xác nhận.

**Yêu cầu:** Có thể chắc total mới bằng 99 không?

**Tự đối chiếu:** Không luôn. Pagination/filter/concurrent mutations có thể thay đổi matching set. Ví dụ chọn **stale {lastKnownTotal:100}**, cắt ID đã xóa rồi refetch authoritative count. Nếu business bảo đảm đếm giảm đúng 1, có thể optimistic total nhưng phải test rollback và concurrent changes.

### Bài tập K — Request A về sau B

~~~text
Load Requested q=A, requestId=10
Load Requested q=B, requestId=11
Load Succeeded q=B, requestId=11
Load Succeeded q=A, requestId=10
~~~

**Yêu cầu:** Bất biến nào cần ngăn kết quả A thay state?

**Tự đối chiếu:** Reducer chỉ nhận outcome khi **status đang loading và cả queryKey + requestId khớp**. Sau success B, state không còn loading; outcome A bị bỏ. switchMap Effect có thể hủy HTTP A nhưng reducer guard vẫn cần.

### Bài tập L — Refresh cùng query

Hai lượt đều tải q=A nhưng requestId lần lượt 12 và 13. Response 12 về sau khi 13 đã bắt đầu.

**Yêu cầu:** Vì sao queryKey không đủ?

**Tự đối chiếu:** Cùng query nhưng khác lượt generation. Nếu chỉ so queryKey, response 12 có thể ghi đè kết quả request 13. Cần requestId guard; refresh mới không tái dùng ID cũ.

### Bài tập M — WebSocket version mới hơn GET

WebSocket gửi P-1 **version 8**. Một GET list đến sau với P-1 **version 6**, nhưng requestId list vẫn khớp.

**Yêu cầu:** Có nhận list success không? Có ghi đè entity không?

**Tự đối chiếu:** Nếu GET vẫn hợp lệ về query, có thể nhận **query result metadata** của list. Nhưng **entity snapshot phải giữ version 8** theo policy prefer-latest, không upsert version 6 lên 8. Nếu WebSocket mutation đã invalidated pending query, bỏ toàn outcome và refresh. Test cả temporal request guard lẫn entity version guard.

### Bài tập N — Snapshot replacement và selection

Cache trước: P-1, P-2, P-3; selectedId=P-2; resultIds=["P-2","P-3"]. API thay snapshot chỉ còn P-1/P-3.

**Yêu cầu:** Sau setAll, còn những tham chiếu nào hợp lệ?

**Tự đối chiếu:** ids/entities còn P-1/P-3; selectedId phải clear; resultIds có thể còn ["P-3"] trong **stale state** hoặc query bị invalidate để refetch. Không để P-2 nằm trong selection/resultIds.

### Bài tập O — Optimistic delete rollback sai

Xóa P-1 optimistic; user chuyển sang query B. API delete trả 409, code gán lại toàn bộ stateBeforeDelete.

**Yêu cầu:** Lỗi gì xảy ra?

**Tự đối chiếu:** Rollback chồng **query B** bằng query cũ A, phục hồi selection và resultIds không thuộc view hiện tại. Cần mutationId/revision guard hoặc authoritative refetch, không replay snapshot mù. Test chuỗi Delete → QueryChanged → Failure.

### Bài tập P — Cùng Product ID ở hai tenant

shop-A có P-1 giá 100; shop-B có P-1 giá 200. Cả hai cùng dùng entity cache theo product.id.

**Yêu cầu:** Hai cách tránh ghi đè sai scope?

**Tự đối chiếu:** Reset cache khi đổi tenant hoặc dùng **composite entity key** gồm tenantId + productId với access scope đúng. Với composite key, E4 phải so bằng adapter.selectId(entity), không so entity.id trần với key. Server vẫn phải xác thực quyền.

### Bài tập Q — Chỉ kiểm tra state cuối

Một randomized test chạy 500 actions rồi assert integrity đúng một lần. Ở bước 150 selectedId mồ côi, bước 151 Reset xóa selection, cuối test pass.

**Yêu cầu:** Sửa test ra sao?

**Tự đối chiếu:** Assert integrity **sau từng action**, ghi seed/step/action type để tái hiện. Sử dụng property-based shrinking nếu có để tìm chuỗi gây lỗi ngắn nhất.

### Bài tập R — HTTP 200 nhưng dữ liệu không hợp lệ

API trả HTTP 200 với items=[{name:'No ID'}], total=1.

**Yêu cầu:** Effect có nên dispatch Load Succeeded không?

**Tự đối chiếu:** Không. HttpClient generic type không validate runtime. API boundary phải kiểm tra Product.id, name, price/version rồi chuyển lỗi validation thành Load Failed. Reducer không nên nhận malformed entity.


## 27. Anti-pattern: vì sao test xanh mà feature vẫn sai?

| Anti-pattern | Hậu quả | Assertion hoặc test cần thêm |
| --- | --- | --- |
| Chỉ so **ids.length === keys.length** | Tập ID có thể lệch nhau | So sorted keys và ID set |
| Chỉ assert **selectAll.length** | Không bắt entity mồ côi/chênh key | E1–E4 đầy đủ |
| Chỉ assert **adapter.removeOne** | selectedId/resultIds vẫn treo | Delete test toàn feature |
| Dùng **selectedIndex** thay selectedId | Sort/pagination làm chọn nhầm | Chọn theo immutable entity ID |
| Dùng adapter **selectTotal** làm server total | Phân trang báo số sai | Test cache nhiều page |
| Dùng **selectAll** cho search result | Hiển thị entity ngoài filter | Test resultIds riêng |
| Dùng **setAll** mỗi page | Mất cache/selection của page khác | Test pagination + selection policy |
| Gọi **upsertMany** rồi quên query metadata | UI hiển thị page cũ hoặc loading mãi | Test status/queryKey/resultIds |
| Xóa entity nhưng không prune references | Selector trả undefined | E5/E7 sau delete |
| Response version cũ ghi đè bản mới | UI lùi dữ liệu | Test monotonic version |
| Entity mới hơn snapshot nhưng query vẫn success | Membership/sort có thể stale | Version-conflict → stale |
| Chỉ so queryKey, bỏ requestId | Refresh cùng query race | Test same-key stale outcome |
| Reset Store nhưng HTTP pending còn sống | Tốn request; có thể có old outcome | HTTP cancellation + reducer guard |
| Hủy HTTP mà không reset data session | Dữ liệu user cũ vẫn render | Session reset tests |
| Effect hủy cả on no-op upsert | Có thể để state loading vô hạn | Test no-op mutation |
| Mutation pending không invalidate GET | GET cũ phục hồi bản đã xóa | Delete during loading test |
| Viết test sau 400 actions một lần | Lỗi tạm thời bị Reset che đi | Assert sau từng action |
| Test invalid state bằng toThrow quanh Jasmine expect | False assumption về matcher | Pure diagnostic issue list |
| Mutate state.entities[id] trực tiếp | Selector memoization/OnPush sai | Deep-freeze/runtime checks |
| Đổi Product ID như đổi name | Foreign keys/selection trỏ sai | Migration test E4/E5/E7 |
| Cache chung hai tenant theo product.id | Data user/workspace lẫn nhau | Composite key hoặc reset scope |
| Rollback toàn snapshot trước delete | Chồng query/selection mới | Mutation revision guard |
| Serialize cache không validate khi hydrate | Data version cũ/ID sai | Migration + validator |
| NgRx Entity được xem là server cache hoàn chỉnh | Thiếu TTL/invalidation/permissions | Data owner + cache policy |
| Test chỉ một entity và một page | Dễ bỏ sót các lỗi quan hệ | Test nhiều page, selection, mutation |

### Quy trình debug với một lỗi toàn vẹn

1. **Xem action gần nhất** đã thay entity collection: load success, upsert, delete, setAll, reset hay rollback?
2. **Kiểm tra đúng feature key** và NgRx provider scope; có đang đọc hai slice khác nhau không?
3. **So ids và Object.keys(entities)** sau action; có duplicate, missing hay orphan?
4. **So adapter.selectId(entity) với key**: ID có bị đổi do update/transform không?
5. **Kiểm tra selectedId/resultIds**: có tham chiếu entity đã xóa không?
6. **Kiểm tra queryKey, requestId**: outcome này có thuộc query đang hiển thị không?
7. **Kiểm tra Product.version**: snapshot cũ có ghi đè entity mới hơn không?
8. **Kiểm tra total**: widget đang đọc server total hay cached total?
9. **Kiểm tra selector**: có vô tình dùng selectAll hoặc sort mutable array không?
10. **Kiểm tra Effect HTTP**: có duplicate GET, cancel thiếu, schema invalid không?
11. **Kiểm tra session/workspace**: entity cache đã reset/phân vùng quyền đúng chưa?
12. **Thu gọn thành test** tái hiện chuỗi action gây lỗi; gọi assertIntegrity sau mỗi bước.

## 28. Checklist đưa kiểm thử toàn vẹn EntityState vào production

### Collection và định danh

1. **selectId** có ổn định, duy nhất theo domain/scope và không dựa index không?
2. Nếu có workspace/tenant, entity key đã bao gồm context hoặc Store được reset đúng lúc chưa?
3. Bất biến **ids duy nhất** có được assert ở mọi test chuỗi action không?
4. Tập keys của **entities** có đúng bằng ids không?
5. Mỗi entity lưu ở **đúng key do selectId trả về** không?
6. ID input có được validate kiểu, length, format, reserved keys không?
7. Các thao tác **add/upsert/update/remove/setAll/removeAll** có policy rõ không?
8. Việc **đổi entity ID** có bị chặn hoặc thực hiện qua migration có kiểm thử không?
9. Có bảo vệ entity **version/revision** khỏi snapshot cũ không?
10. Hai item trùng ID trong một API page có policy **reject/dedup** nhất quán không?

### State liên quan

11. **selectedId** là null hoặc trỏ tới entity đang tồn tại không?
12. Khi entity bị xóa, selectedId có được clear hoặc xử lý theo nghiệp vụ không?
13. **resultIds** có duy nhất và luôn tham chiếu entity hợp lệ không?
14. **resultIds** có giữ đúng thứ tự API/query, độc lập với adapter.ids không?
15. Khi **setAll**, đã prune selection và query references chưa?
16. Khi **removeOne/removeMany/cache eviction**, có cập nhật tham chiếu ngoài collection không?
17. **Server total** có được tách khỏi cachedEntityCount/resultIds.length không?
18. Khi mutation ảnh hưởng page, có đánh dấu **stale** hoặc recompute theo hợp đồng server không?
19. Khi version cache mới hơn query response, có tránh tuyên bố fresh success sai không?
20. **QueryKey** có chứa đủ filter/page/pageSize/sort/locale khi ảnh hưởng response không?
21. **RequestId** có phân biệt retry/refresh cùng query không?
22. Khi session/context reset, có xóa data/selection/query và bỏ old outcomes không?
23. Nếu dùng optimistic rollback, có guard mutationId/revision và tránh ghi đè state mới không?

### Pure reducer và API boundary

24. Reducer có **thuần, bất biến, không gọi HttpClient/Date.now** không?
25. NgRx adapter methods có được gọi với đúng state/ID schema không?
26. API có validate JSON runtime, thay vì chỉ tin vào TypeScript generic của HttpClient không?
27. Invalid response có tạo Load Failed an toàn mà không chạm entity cache một phần không?
28. Effect có hủy GET old query bằng switchMap khi policy latest-wins không?
29. Mutation làm pending query invalid có hủy GET cũ không?
30. Mutation no-op có tránh cancel gây loading vô hạn không?
31. HTTP 500 có được catch ở inner để Effect vẫn nhận action mới không?
32. Có tránh coi HTTP cancel ở client là backend rollback với mutation không?

### Bộ kiểm thử và hiệu năng

33. Có **assertProductsIntegrity** dùng lại trong tất cả reducer test chính không?
34. Helper có **negative fixtures** chứng minh bắt được duplicate/missing/orphan không?
35. Test có bao phủ **pagination nhiều page** và cached/result/server total khác nhau không?
36. Test có bao phủ **selection ngoài page hiện hành** theo policy đã chọn không?
37. Test có bao phủ **delete selected entity** và **snapshot replace** không?
38. Test có bao phủ **query A/B race** và **same-query requestId mới** không?
39. Test có bao phủ **version conflict** từ WebSocket/HTTP không?
40. Test có bao phủ **Reset/logout + late outcome** không?
41. Có kiểm tra **deep-freeze input** và reference equality cho no-op action không?
42. Có seeded randomized/property tests và **assert sau mỗi transition** không?
43. Khi test fail, có thể tái hiện bằng **seed + action sequence** mà không log PII không?
44. Test HttpTestingController có xác minh **số GET, cancellation, schema failure, recovery** không?
45. Test selectors có bảo đảm UI không dùng cache size làm server total không?
46. Với sorted adapter, có test **sortComparer** và update làm thay order không?
47. Với SSR/persistence, có kiểm tra hydrate state cũ và scope dữ liệu không?
48. Có tách unit tests nhanh khỏi những bài test Router/integration nặng theo đúng stage QA không?
49. Invariant checker O(n log n) có chỉ dùng trong test/dev, không chạy toàn bộ cache ở mọi emission production không?
50. Team có biết **owner** của việc sửa entity schema, cache policy, action contract và tests không?

## 29. Kết luận: toàn vẹn là hợp đồng xuyên nhiều field và nhiều thời điểm

**NgRx Entity** giúp giữ normalized collection:

~~~text
ids                     entities
  "P-1" ----------------> "P-1": Product
  "P-2" ----------------> "P-2": Product
  "P-3" ----------------> "P-3": Product
~~~

Nhưng một feature thật còn có:

~~~text
ProductFeatureState
    |
    +-- ids <---------------------------> entities
    |      E1–E4: uniqueness, 1-1 key map
    |
    +-- selectedId --------------------> entities[id]
    |      E5: null hoặc entity tồn tại
    |
    +-- load.resultIds ----------------> entities[id]
    |      E6–E7: unique và subset
    |
    +-- query + load.queryKey
    |      E8: metadata đúng query
    |
    +-- requestId + load.status
    |      E9: outcome mới có quyền ghi
    |
    +-- version / receivedAt / stale / total
    |      E10–E12: freshness và ngữ nghĩa
    |
    +-- owner/session/context
           reset/cache isolation
~~~

Bốn kết luận cần nhớ:

1. **Không chỉ test adapter.** Test toàn bộ state quan hệ: ids, entities, selection, resultIds, query metadata, status và total.
2. **Không chỉ test một action.** Test chuỗi action, stale outcomes, snapshot replacement, mutation và rollback; assert invariant sau **từng transition**.
3. **Không chỉ test giá trị cuối.** Kiểm tra immutability, selector semantics, HTTP cancellation/validation và version freshness.
4. **Không chỉ test một tenant hay một page.** Xác định scope của ID/cache, vòng đời session và phân biệt dữ liệu được cache với dữ liệu server có thẩm quyền.

**Signals** giúp component đọc NgRx selectors bằng Store.selectSignal, **RxJS/Effects** quản công việc bất đồng bộ, và **@ngrx/entity + reducer** tạo normalized state. Không thành phần nào tự thay thế **bộ kiểm thử bất biến xuyên suốt**.

### Nguồn tham khảo chính thức để đối chiếu API

- [NgRx Entity Guide](https://ngrx.io/guide/entity)
- [NgRx Store Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx Store Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx Feature Creators](https://ngrx.io/guide/store/feature-creators)
- [NgRx Effects](https://ngrx.io/guide/effects)
- [Angular HTTP Testing](https://angular.dev/guide/http/testing)
- [Angular Signals](https://angular.dev/guide/signals)

**Phạm vi bước viết:** Các ví dụ và tests trong bài dùng để học, tái hiện và bảo vệ hợp đồng state. Việc thực thi build/test thực tế, Content QA chuyên môn và phát hành thuộc các bước kiểm tra tiếp theo, không được coi là đã chạy trong bước tạo Markdown này.






















