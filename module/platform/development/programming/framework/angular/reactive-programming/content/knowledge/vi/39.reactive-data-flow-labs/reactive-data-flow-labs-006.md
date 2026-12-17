# Tổ chức action, reducer, selector và effects cho danh sách, chi tiết

Một ứng dụng Angular có màn hình **danh sách bất động sản cho thuê** và **chi tiết bất động sản** thường bắt đầu rất đơn giản: gọi HTTP trong component danh sách, lưu mảng dữ liệu vào một biến; khi người dùng bấm một dòng, component chi tiết gọi API khác rồi hiển thị kết quả. Khi xuất hiện bộ lọc, phân trang, Refresh, điều hướng liên tục, đánh dấu yêu thích và yêu cầu hủy request cũ, cách làm này nhanh chóng tạo nhiều nguồn sự thật và các race conditions khó kiểm soát.

Bài thực hành thuộc chương **Thực hành tổng hợp** của module `ANGULAR_REACTIVE_PROGRAMMING`. Mục tiêu là **“Tổ chức action, reducer, selector và effects cho danh sách, chi tiết”**: gắn kết NgRx Store với luồng RxJS và Angular Signals, tổ chức state theo resource, điều phối dữ liệu đồng bộ/bất đồng bộ, quản lý vòng đời và xây các bài kiểm thử chuyển trạng thái.

Trong bài, chúng ta xây một feature mang tên `properties`. Màn hình danh sách cho phép tìm theo từ khóa, chọn thành phố, chuyển trang và làm mới; màn hình chi tiết đọc ID từ router; cả hai cùng hiển thị trạng thái yêu thích cục bộ. Mỗi request có `requestId` để reducer nhận đúng kết quả. Hai Effects GET riêng giúp **đổi chi tiết không hủy việc tải danh sách** và **thay truy vấn danh sách không hủy việc tải chi tiết**.

> **Phạm vi:** API `/api/properties` và dữ liệu giá thuê đều là ví dụ học tập. “Yêu thích” ở bài này chỉ là state phiên ứng dụng, **chưa được lưu vào backend**. Code được thiết kế theo các API Angular/NgRx hiện đại; trước khi triển khai cần đối chiếu phiên bản dự án và API thực tế. Bước viết nội dung không chạy build hay vòng Content QA chuyên môn.

## Mục tiêu sau bài học

Người học sẽ có thể:

1. Phân biệt **command của người dùng**, **action kết quả**, **state hiện hành** và **selector dẫn xuất**.
2. Thiết kế các action với `createActionGroup`, có payload rõ, gồm request/response và sự kiện UI.
3. Tổ chức một feature state có **list**, **detail** và **favorites** nhưng giữ vòng đời tải dữ liệu độc lập.
4. Viết reducer thuần bằng `createReducer`/`on`, cập nhật bất biến và giữ reference các nhánh không thay đổi.
5. Bảo vệ state khỏi response đến muộn bằng `requestId` và status guards.
6. Tạo selectors dùng `createFeature`, `createSelector` và `Store.selectSignal`, không lưu ViewModel dưới dạng writable state thứ hai.
7. Viết hai NgRx Effects riêng cho GET danh sách và GET chi tiết, với `switchMap` phù hợp mỗi resource.
8. Hủy request cũ **ngay khi input mới tới**, trong khi vẫn trì hoãn HTTP của text search bằng `timer`.
9. Cho phép nút Refresh gửi GET với cùng query; phân biệt query state và command event.
10. Gửi `detailClosed`/`listCleared` để dừng request đang chờ, không chỉ reset UI.
11. Viết API service trả cold Observables, không tự `subscribe` hoặc tự dispatch action.
12. Tạo một facade có methods `search`, `changePage`, `refreshList`, `openDetail`, `closeDetail` và `toggleFavorite`.
13. Cấu hình feature NgRx trong Angular standalone router, sử dụng provider scope rõ ràng.
14. Kết nối Reactive Forms và Router với facade bằng `takeUntilDestroyed`.
15. Viết unit tests cho reducer, selector và Effects; quan sát request cancellation bằng `HttpTestingController`.
16. Phân biệt reducer test và Effect test với integration test Store/Router/DOM.
17. Nhận diện các anti-pattern như subscribe trong component, duplicate HTTP, stale detail và state/derived state bị lặp.
18. Tự phát triển và kiểm thử một luồng danh sách–chi tiết dựa trên checklist và bài tập cuối bài.

## 1. Bối cảnh của phòng thực hành

Giả định sản phẩm có hai URL:

~~~text
/properties
/properties/:id
~~~

Màn hình `/properties` cần:

- Hiển thị danh sách 10 bất động sản mỗi trang và tổng số kết quả.
- Tìm theo từ khóa, ví dụ `studio`.
- Chọn thành phố, ví dụ `Hà Nội`.
- Chuyển trang trước/sau.
- Refresh cùng query để lấy dữ liệu mới.
- Hiển thị `loading`, `ready`, `error` và trường hợp danh sách thành công rỗng.
- Cho phép đánh dấu yêu thích cục bộ bằng biểu tượng.

Màn hình `/properties/p1` cần:

- Đọc ID `p1` từ router.
- Gọi API chi tiết chỉ cho ID mới nhất; nếu điều hướng từ `p1` sang `p2`, kết quả `p1` không được hiển thị nhầm.
- Hiển thị title, thành phố, giá thuê mỗi tháng, mô tả và tiện ích.
- Dùng cùng danh sách `favorites` để hiện trạng thái yêu thích.
- Khi rời màn hình chi tiết, hủy request chi tiết đang chạy nếu feature vẫn còn sống.

### 1.1. Hai resources, hai chính sách latest-only

~~~mermaid
flowchart TB
  U[Người dùng] --> L[List commands]
  U --> D[Route detail commands]
  L --> E1[List Effect: switchMap]
  D --> E2[Detail Effect: switchMap]
  E1 --> A1[GET /api/properties]
  E2 --> A2[GET /api/properties/:id]
  A1 --> O1[List succeeded/failed]
  A2 --> O2[Detail succeeded/failed]
  O1 --> R[NgRx Reducer]
  O2 --> R
  R --> S[Store State]
  S --> Q[Memoized selectors]
  Q --> UI[Angular selectSignal UI]
~~~

Hai `switchMap` nằm trong **hai pipelines độc lập**. Khi user chuyển chi tiết `p1 → p2`, chỉ GET chi tiết cũ phải được thay; không làm cancel GET danh sách chỉ vì cả hai cùng thuộc feature `properties`.

### 1.2. Tình huống lỗi phải giải quyết

~~~text
t0: Tìm "studio"       -> GET list A bắt đầu
t1: Gõ "loft"          -> GET A bị unsubscribe ngay
t2: Sau 250 ms         -> GET list B bắt đầu
t3: GET list B về      -> Store list = kết quả "loft"

t4: Mở chi tiết p1     -> GET detail C bắt đầu
t5: Mở chi tiết p2     -> GET detail C bị unsubscribe
t6: GET detail D về    -> Store detail = p2
~~~

Kết quả list B không cần hủy GET detail C; chúng đại diện **hai resources khác nhau**.

### 1.3. Hợp đồng backend minh họa

~~~http
GET /api/properties?q=studio&city=Ha%20Noi&page=1&pageSize=10
GET /api/properties/p1
~~~

Response danh sách:

~~~json
{
  "items": [
    {
      "id": "p1",
      "title": "Studio gần công viên",
      "city": "Hà Nội",
      "monthlyRentVnd": 8500000
    }
  ],
  "total": 17
}
~~~

Response chi tiết:

~~~json
{
  "id": "p1",
  "title": "Studio gần công viên",
  "city": "Hà Nội",
  "monthlyRentVnd": 8500000,
  "description": "Căn hộ có ánh sáng tự nhiên.",
  "amenities": ["Thang máy", "Ban công"]
}
~~~

`monthlyRentVnd` là số tiền theo đơn vị **đồng Việt Nam mỗi tháng**; giá trong dữ liệu trên chỉ phục vụ ví dụ. `page` được giả định bắt đầu từ **1**, `pageSize=10`, và `total` do server trả về sau lọc. Nếu API thật dùng trang bắt đầu từ 0 hoặc cursor, cần chuyển đổi hợp đồng tại API adapter và sửa tests.

## 2. Tiêu chí chấp nhận rõ ràng

| Tình huống | Hành vi đạt |
| --- | --- |
| Khởi tạo feature | List/detail idle, favorites rỗng |
| Tải list lần đầu | List loading rồi ready hoặc error |
| Gõ A rồi gõ B ngay | A bị unsubscribe trước khi B hết debounce |
| Refresh cùng query | Tạo request mới với requestId mới |
| Response A về muộn | Reducer từ chối nếu requestId không còn active |
| Chọn trang 2 | Query.page=2, GET dùng page=2 |
| Đổi term hoặc city | Page về 1 trong cùng action |
| GET list trả `[]` | Ready với `items=[]`, không phải error |
| GET list lỗi | Error có thể hiện Retry/Refresh |
| Mở p1 rồi p2 | Detail p2 thắng, không ảnh hưởng list |
| Đóng detail khi pending | Subscription detail được hủy |
| Toggle favorite | Chỉ favorite IDs đổi, list/detail data giữ reference |
| Component list bị destroy | Source FormControl unsubscribed |
| Feature provider bị destroy | Effects/router scope có lifecycle rõ |
| Unit test reducer | Không cần HTTP hoặc TestBed |
| Effect test | Kiểm tra request, cancel, error recovery |

**Ranh giới trách nhiệm:** Reducer bảo vệ state khỏi action kết quả lỗi thời; Effect là nơi thực hiện HTTP và unsubscribe; selector tính dữ liệu cho UI; component chỉ thu thập input và render.

## 3. Cấu trúc thư mục bài thực hành

~~~text
src/app/properties/
  data/
    property.models.ts
    property.actions.ts
    property.reducer.ts
    property.selectors.ts
    properties-api.service.ts
    property.effects.ts
    property.facade.ts
  pages/
    property-list.component.ts
    property-detail.component.ts
  properties.routes.ts

  testing/
    property.reducer.spec.ts
    property.selectors.spec.ts
    property.effects.spec.ts
~~~

Khi tách file, đổi đường import tương ứng; các code snippets ở những phần sau được trình bày như các phần của cùng feature.

### 3.1. Luồng phụ thuộc nên đi một chiều

~~~text
Component → Facade → Store.dispatch(Action)
                            │
              ┌─────────────┴────────────┐
              │                          │
           Reducer                     Effect
              │                          │
          Store state                    API
              │                          │
           Selector            Success/Failure Action
              │                          │
           Component ──────────────── Reducer
~~~

API service không cần biết NgRx Store. Reducer không cần biết HttpClient. Selectors không dispatch action. Facade không xử lý raw network response.

### 3.2. Vì sao không để API trong component?

Nếu hai components tự gọi API rồi tự giữ `items`, việc chuyển trang/điều hướng sẽ dễ xuất hiện hai nguồn sự thật. Khi một action là **đầu vào duy nhất của state transition**, reducer và test có thể mô tả rõ request nào được phép cập nhật list/detail.

### 3.3. Phạm vi feature

Đây là state dùng chung cho **hai routes** trong một khu vực ứng dụng. Không nhất thiết đưa tất cả lên root toàn app, nhưng cũng không nên tạo một store hoàn toàn riêng cho mỗi component nếu hai màn hình cần chia sẻ favorites và metadata.

## 4. Model dữ liệu và hợp đồng TypeScript

~~~ts
// data/property.models.ts
export interface PropertySummary {
  readonly id: string;
  readonly title: string;
  readonly city: string;
  readonly monthlyRentVnd: number;
}

export interface PropertyDetail extends PropertySummary {
  readonly description: string;
  readonly amenities: readonly string[];
}

export interface ListQuery {
  readonly term: string;
  readonly city: string | null;
  readonly page: number;     // 1-based
  readonly pageSize: number; // 10 trong lab
}

export interface ListResponse {
  readonly items: readonly PropertySummary[];
  readonly total: number;
}

export type ListRequestReason =
  | 'initial'
  | 'typed'
  | 'filter'
  | 'page'
  | 'refresh';

export type ListStatus =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'debouncing';
      readonly requestId: number;
    }
  | {
      readonly kind: 'loading';
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly requestId: number;
    }
  | {
      readonly kind: 'error';
      readonly requestId: number;
      readonly message: string;
    };

export type DetailStatus =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly requestId: number;
    }
  | {
      readonly kind: 'error';
      readonly requestId: number;
      readonly message: string;
    };
~~~

### 4.1. Tách summary và detail

Danh sách không cần tải toàn bộ `description` và `amenities` cho mỗi card. Một chi tiết được truy cập theo ID mới yêu cầu object đầy đủ. Việc tách contract giảm payload và tránh giả định một summary là detail hoàn chỉnh.

### 4.2. Query là một snapshot, không phải chuỗi rời

Một GET danh sách không chỉ phụ thuộc `term`, mà còn `city`, `page` và `pageSize`. Nếu chỉ log/gửi `term`, hai query khác trang có thể bị coi là cùng một request. Ngược lại, khi user đổi term, `page` phải về 1 **trong cùng action** để không gửi GET nhầm trang cũ.

### 4.3. Status là union, không chỉ `loading:boolean`

`ready+[]` nghĩa server xử lý thành công nhưng không có bất động sản phù hợp. `error` nghĩa không xác nhận được kết quả. `debouncing` nghĩa có input mới nhưng HTTP chưa gửi; nếu UI cần giải thích vì sao A đã bị hủy mà B chưa có request, trường này rất hữu ích.

### 4.4. Mỗi requestId thuộc một lần yêu cầu

`requestId` trong lab được facade tạo tăng dần trong instance. Reducer chỉ **so khớp ID**, không tự sinh ID bằng `Date.now()` hoặc `Math.random()`. Khi trace qua nhiều tabs/sessions, cần context mạnh hơn; ở bài thực hành, numeric ID đủ để minh họa chống response cũ.

## 5. State layout: ba nhánh với trách nhiệm khác nhau

~~~ts
// data/property.reducer.ts (phần model)
import {
  DetailStatus,
  ListQuery,
  ListStatus,
  PropertyDetail,
  PropertySummary,
} from './property.models';

export interface PropertyListState {
  readonly query: ListQuery;
  readonly items: readonly PropertySummary[];
  readonly total: number;
  readonly status: ListStatus;
}

export interface PropertyDetailState {
  readonly selectedId: string | null;
  readonly item: PropertyDetail | null;
  readonly status: DetailStatus;
}

export interface PropertiesState {
  readonly list: PropertyListState;
  readonly detail: PropertyDetailState;
  readonly favorites: readonly string[];
}

export function initialList(): PropertyListState {
  return {
    query: {
      term: '',
      city: null,
      page: 1,
      pageSize: 10,
    },
    items: [],
    total: 0,
    status: { kind: 'idle' },
  };
}

export function initialDetail(): PropertyDetailState {
  return {
    selectedId: null,
    item: null,
    status: { kind: 'idle' },
  };
}

export function initialProperties(): PropertiesState {
  return {
    list: initialList(),
    detail: initialDetail(),
    favorites: [],
  };
}

export const initialPropertiesState: PropertiesState =
  initialProperties();
~~~

### 5.1. Vì sao không một `status` chung?

Nếu list đang tải và người dùng mở detail, cả hai có thể đồng thời là loading. Một field `status` chung sẽ buộc một công việc ghi đè trạng thái công việc kia. Hai nhánh `list.status` và `detail.status` là hai vòng đời riêng.

### 5.2. Vì sao favorites tách khỏi HTTP results?

Trong lab, favorites là **tập ID cục bộ**. Khi user đổi trang, list result thay nhưng favorites không cần reset. Hai selectors list/detail cùng đọc một nguồn sự thật `favorites`.

**Giới hạn:** Favorites chưa đồng bộ server và chưa được lưu lâu dài. Nếu muốn persistence, cần actions/effects/API cùng policy lỗi, phiên user và idempotency riêng.

### 5.3. Tính bất biến

Tất cả fields dùng `readonly` ở TypeScript. Reducer sẽ trả object mới khi state thay đổi và giữ references các nhánh không bị ảnh hưởng. `readonly` không tự làm `Object.freeze` trong runtime; test cần xác minh snapshot cũ không bị mutate.

## 6. Taxonomy: chọn action đúng ý nghĩa

Ta chia actions thành ba nhóm:

| Nhóm | Action | Ai tạo | Dữ liệu cần có |
| --- | --- | --- | --- |
| Ý định list | `listRequested` | Facade | query snapshot, requestId, reason |
| Bước chuyển list | `listFetching` | Effect sau debounce | requestId |
| Kết quả list | `listSucceeded` / `listFailed` | Effect | requestId, payload/error |
| Kết thúc list | `listCleared` | Facade/logout | Không payload |
| Ý định detail | `detailRequested` | Facade/Router | ID, requestId |
| Kết quả detail | `detailSucceeded` / `detailFailed` | Effect | ID, requestId, payload/error |
| Kết thúc detail | `detailClosed` | Facade/Router | Không payload |
| State cục bộ | `favoriteToggled` | Facade | property ID |

### 6.1. Request action khác query state

Có thể cùng một `ListQuery` nhưng user bấm Refresh hai lần. Nếu chỉ dùng `distinctUntilChanged` so query, lần Refresh thứ hai sẽ bị bỏ. `listRequested` là **event** phải được xử lý mỗi lần, còn `query` trong Store là **state** giữ snapshot hiện hành.

### 6.2. Vì sao `listFetching` riêng?

Khi `reason='typed'`, Effect chờ 250 ms trước HTTP để debounce; trong khoảng đó reducer hiển thị `debouncing`. Khi timer kết thúc, Effect phát `listFetching` rồi mới subscribe GET. Với `refresh/page/initial/filter`, Effect phát `listFetching` ngay; reducer có thể coi action đó là no-op vì đã loading. Điều này làm timeline kiểm thử rõ ràng.

### 6.3. Vì sao success/failure mang requestId?

Action outcome có thể đến từ nhiều nguồn hoặc được dispatch muộn. Reducer biết chỉ nhận outcome khi status đang loading **đúng ID**. Effect `switchMap` vẫn có nhiệm vụ hủy subscription; hai lớp bảo vệ bổ sung nhau, không thay thế nhau.

## 7. Định nghĩa action creators bằng `createActionGroup`

~~~ts
// data/property.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import {
  ListQuery,
  ListRequestReason,
  ListResponse,
  PropertyDetail,
} from './property.models';

export const PropertyActions = createActionGroup({
  source: 'Properties',
  events: {
    'List Requested': props<{
      query: ListQuery;
      requestId: number;
      reason: ListRequestReason;
    }>(),

    'List Fetching': props<{
      requestId: number;
    }>(),

    'List Succeeded': props<{
      requestId: number;
      result: ListResponse;
    }>(),

    'List Failed': props<{
      requestId: number;
      message: string;
    }>(),

    'List Cleared': emptyProps(),

    'Detail Requested': props<{
      id: string;
      requestId: number;
    }>(),

    'Detail Succeeded': props<{
      id: string;
      requestId: number;
      detail: PropertyDetail;
    }>(),

    'Detail Failed': props<{
      id: string;
      requestId: number;
      message: string;
    }>(),

    'Detail Closed': emptyProps(),

    'Favorite Toggled': props<{
      id: string;
    }>(),
  },
});
~~~

Gọi action creators:

~~~ts
PropertyActions.listRequested({
  query: {
    term: 'studio',
    city: 'Hà Nội',
    page: 1,
    pageSize: 10,
  },
  requestId: 21,
  reason: 'typed',
});

PropertyActions.listSucceeded({
  requestId: 21,
  result: {
    items: [],
    total: 0,
  },
});

PropertyActions.detailRequested({
  id: 'p1',
  requestId: 22,
});

PropertyActions.favoriteToggled({ id: 'p1' });
~~~

### 7.1. Action type là lịch sử sự kiện có ý nghĩa

Tên `[Properties] List Requested` nói rõ việc mới được yêu cầu, khác `[Properties] List Succeeded` nói kết quả đã tới. Khi dùng NgRx DevTools, có thể tái dựng timeline từ action types; tuy nhiên **không log toàn payload nếu nó chứa dữ liệu nhạy cảm**.

### 7.2. Action success không đồng nghĩa backend đã luôn hợp lệ

Trong lab, Effect tin response do API adapter trả. Ứng dụng thật cần validate shape/status/authorization ở boundary thích hợp. Reducer có thể kiểm tra requestId và ID khớp, nhưng không thay server authorization.

### 7.3. Không dispatch success trực tiếp từ component

Component biết user click/search, không biết server đã trả gì. Việc tự dispatch `listSucceeded` từ component để “tắt loading” sẽ khiến state đánh dấu ready khi dữ liệu chưa được xác nhận.

## 8. Hai helper thuần cho reducer

~~~ts
// data/property.reducer.ts (cùng file với model state)
import {
  createReducer,
  on,
} from '@ngrx/store';

import { PropertyActions } from './property.actions';

function loadingMatches(
  status: ListStatus | DetailStatus,
  requestId: number,
): boolean {
  return (
    status.kind === 'loading' &&
    status.requestId === requestId
  );
}

function detailMatches(
  state: PropertyDetailState,
  id: string,
  requestId: number,
): boolean {
  return (
    state.selectedId === id &&
    loadingMatches(state.status, requestId)
  );
}
~~~

### 8.1. Guard không nên làm side effect

Hai helpers chỉ kiểm tra giá trị. Không gọi HTTP, dispatch hay ghi log trong reducer. Điều đó giúp unit test reducer không cần TestBed.

### 8.2. So cả ID và requestId của detail

Nếu người dùng mở `p1`, sau đó `p2`, rồi một callback success của `p1` được dispatch muộn, chỉ kiểm tra `requestId` có thể đủ khi IDs luôn unique. Tuy nhiên so thêm `id` làm rõ hợp đồng: **response của p1 không được áp dụng vào màn hình đang chọn p2**.

### 8.3. Kiểm tra kết quả status đúng giai đoạn

Nếu action `listSucceeded` tới khi reducer đang `debouncing`, nó phải bị bỏ; HTTP cho lượt này thậm chí chưa bắt đầu. Chỉ nhận kết quả khi đã qua `listFetching` và status đang `loading`, đúng requestId.


## 9. Reducer: xử lý vòng đời danh sách

Ghép phần này vào `property.reducer.ts` bên dưới các helpers của mục 8.

~~~ts
// data/property.reducer.ts
export const propertyReducer = createReducer(
  initialPropertiesState,

  on(
    PropertyActions.listRequested,
    (state, { query, requestId, reason }): PropertiesState => ({
      ...state,
      list: {
        ...state.list,
        query: { ...query },
        status: reason === 'typed'
          ? { kind: 'debouncing', requestId }
          : { kind: 'loading', requestId },
      },
    }),
  ),

  on(
    PropertyActions.listFetching,
    (state, { requestId }): PropertiesState => {
      const { status } = state.list;

      if (
        status.kind !== 'debouncing' ||
        status.requestId !== requestId
      ) {
        return state;
      }

      return {
        ...state,
        list: {
          ...state.list,
          status: { kind: 'loading', requestId },
        },
      };
    },
  ),

  on(
    PropertyActions.listSucceeded,
    (state, { requestId, result }): PropertiesState => {
      if (!loadingMatches(state.list.status, requestId)) {
        return state;
      }

      return {
        ...state,
        list: {
          ...state.list,
          items: result.items.map(item => ({ ...item })),
          total: result.total,
          status: { kind: 'ready', requestId },
        },
      };
    },
  ),

  on(
    PropertyActions.listFailed,
    (state, { requestId, message }): PropertiesState => {
      if (!loadingMatches(state.list.status, requestId)) {
        return state;
      }

      return {
        ...state,
        list: {
          ...state.list,
          status: {
            kind: 'error',
            requestId,
            message,
          },
        },
      };
    },
  ),

  on(
    PropertyActions.listCleared,
    (state): PropertiesState => ({
      ...state,
      list: initialList(),
    }),
  ),

  // Các handlers detail/favorite được bổ sung tại mục 10.
);
~~~

**Đọc đoạn code:** `createReducer` nhận state ban đầu và chuỗi `on(actionCreator, handler)`. Phần cuối `//...` là chú thích nơi ghép các handlers tiếp theo; khi tạo file thực, không đóng dấu `);` trước handlers detail/favorite.

### 9.1. `listRequested` thay query và status trong một lần

Người dùng đang ở page=3, đổi từ khóa thành `studio`. Facade sẽ tạo query mới có `page=1`, rồi dispatch **một action**. Reducer không đi qua trạng thái trung gian “term mới, page cũ” và không làm GET sai trang do hai actions rời nhau.

### 9.2. `listFetching` là no-op khi đã loading

Với `reason='page'|'refresh'|'initial'|'filter'`, reducer đặt `loading` ngay lúc request. Effect vẫn phát `listFetching` trước HTTP cho nhất quán event timeline; handler thấy status không phải `debouncing` nên trả cùng state reference. Đây là no-op có chủ đích.

### 9.3. Không ghi kết quả lỗi thời

~~~text
listRequested(A, id=1) → loading 1
listRequested(B, id=2) → debouncing 2
listSucceeded(id=1)   → không đổi state
listFetching(id=2)    → loading 2
listSucceeded(id=2)   → ready 2
~~~

Dù một success action A bị dispatch muộn từ nguồn khác, handler chỉ nhận outcome khi `status.kind==='loading'` và `requestId` trùng.

### 9.4. Giữ items cũ khi bắt đầu tải

Trong lab, khi `listRequested` xảy ra, reducer giữ `items` và `total` cũ nhưng đổi status. Component chỉ render các dòng ở trạng thái `ready`, tránh nhầm dữ liệu cũ là kết quả của query mới. Sản phẩm thực có thể chọn UX “stale while revalidate”, nhưng phải hiển thị rõ stale status.

### 9.5. Error không phải empty success

`listFailed` chỉ cập nhật `status` thành `error`, **không tự gán `items=[]` rồi đặt ready**. Nếu HTTP thành công trả 0 items, `listSucceeded` tạo `ready` và `items=[]`. Selector/template có thể hiển thị hai thông báo khác nhau.

### 9.6. List cleared chỉ reset list

`listCleared` tạo `initialList()` nhưng giữ `detail` và `favorites`. Điều này phù hợp khi user reset màn danh sách mà không muốn xóa yêu thích hay làm mất chi tiết đang tải. Nếu hành vi thực là logout, cần **một action reset toàn feature/session khác**.

## 10. Reducer: chi tiết và trạng thái yêu thích

Các handlers sau **đặt trong cùng** lời gọi `createReducer` ở mục 9, sau `on(PropertyActions.listCleared,...)`, không tạo một reducer thứ hai cho cùng feature.

~~~ts
// data/property.reducer.ts — nối tiếp danh sách on(...)
on(
  PropertyActions.detailRequested,
  (state, { id, requestId }): PropertiesState => ({
    ...state,
    detail: {
      selectedId: id,
      item: null,
      status: { kind: 'loading', requestId },
    },
  }),
),

on(
  PropertyActions.detailSucceeded,
  (state, { id, requestId, detail }): PropertiesState => {
    if (
      !detailMatches(state.detail, id, requestId) ||
      detail.id !== id
    ) {
      return state;
    }

    return {
      ...state,
      detail: {
        ...state.detail,
        item: {
          ...detail,
          amenities: [...detail.amenities],
        },
        status: { kind: 'ready', requestId },
      },
    };
  },
),

on(
  PropertyActions.detailFailed,
  (state, { id, requestId, message }): PropertiesState => {
    if (!detailMatches(state.detail, id, requestId)) {
      return state;
    }

    return {
      ...state,
      detail: {
        ...state.detail,
        status: {
          kind: 'error',
          requestId,
          message,
        },
      },
    };
  },
),

on(
  PropertyActions.detailClosed,
  (state): PropertiesState => ({
    ...state,
    detail: initialDetail(),
  }),
),

on(
  PropertyActions.favoriteToggled,
  (state, { id }): PropertiesState => {
    const knownInList = state.list.items.some(
      item => item.id === id,
    );

    const knownInDetail = state.detail.item?.id === id;

    if (!knownInList && !knownInDetail) {
      return state;
    }

    const alreadyFavorite = state.favorites.includes(id);

    return {
      ...state,
      favorites: alreadyFavorite
        ? state.favorites.filter(itemId => itemId !== id)
        : [...state.favorites, id],
    };
  },
),
);
~~~

### 10.1. Tại sao `detailRequested` xóa item cũ?

Nếu người dùng vừa xem p1 rồi điều hướng sang p2, không nên hiện thông tin chi tiết p1 dưới URL p2 khi HTTP p2 còn đang pending. Vì vậy `detailRequested` đặt `item:null` và `loading` cho đúng ID mới. Ngược lại, list giữ items cũ vì có thể có UX stale rõ ràng.

### 10.2. Chi tiết có cả `selectedId` và `requestId`

`selectedId` biểu diễn resource người dùng đang xem. `requestId` biểu diễn lượt tải hiện hành. Cùng ID p1 có thể được Refresh nhiều lần nên cần requestId để phân biệt outcome của lượt trước.

### 10.3. `detailClosed` không xóa favorites

Đóng màn chi tiết không có nghĩa người dùng bỏ đánh dấu yêu thích. Handler chỉ reset `detail`; cùng lúc một Effect sẽ unsubscribe GET detail pending khi thấy action `detailClosed`.

### 10.4. Favorite là một action đồng bộ

Không cần Effect nếu yêu thích chỉ tồn tại trong bộ nhớ phiên hiện tại. Nếu dữ liệu phải lưu ở server, `favoriteToggled` nên được thay/đi kèm action command có optimistic/confirmed/error semantics rõ, thay vì giả định local toggle đã lưu vĩnh viễn.

### 10.5. Chặn favorite ID không xuất hiện

Handler ở trên không thêm ID nếu không thấy trong list hoặc detail hiện tại. Đây là validation nhỏ của **lab**, không phải contract của mọi favorite system: với một global favorites cache, ID ở trang khác vẫn có thể hợp lệ. Test phải phản ánh chính xác chính sách đã chọn.

## 11. Invariants của reducer và reference identity

Sau khi có cả hai nhóm handlers, ta có thể mô tả các invariants:

~~~text
List:
  status=loading(reqId) -> chỉ success/failure cùng reqId được commit
  status=debouncing(reqId) -> chưa chấp nhận success/failure
  listCleared -> idle + query default + items []

Detail:
  selectedId=p2 -> success(p1) không được commit
  detailClosed -> idle + selectedId null + item null

Favorites:
  toggle p1 -> chỉ favorites reference đổi
  list/detail data không bị clone nếu không liên quan
~~~

### 11.1. Thay đổi list không clone detail

~~~ts
const next = propertyReducer(
  previous,
  PropertyActions.listRequested({
    query,
    requestId: 1,
    reason: 'refresh',
  }),
);

expect(next.detail).toBe(previous.detail);
expect(next.favorites).toBe(previous.favorites);
~~~

### 11.2. Thay đổi favorite không clone list/detail

~~~ts
const next = propertyReducer(
  previous,
  PropertyActions.favoriteToggled({ id: 'p1' }),
);

expect(next.list).toBe(previous.list);
expect(next.detail).toBe(previous.detail);
expect(next.favorites).not.toBe(previous.favorites);
~~~

### 11.3. Bảo vệ state trước

Không dùng `state.list.items.push(...)`, `state.favorites.splice(...)` hoặc mutate object chi tiết trước rồi return state. NgRx selectors thường memoize theo reference; mutation tại chỗ vừa phá tính thuần vừa làm view cập nhật không đáng tin cậy.

### 11.4. RequestId không giải quyết tất cả phiên bản dữ liệu

Nếu sau này có PATCH giá thuê/tiện ích, một GET snapshot cũ nhưng **đúng requestId** vẫn có thể ghi lùi kết quả PATCH mới hơn. Cần entity revision/ETag hoặc chính sách reconcile/invalidate; guard requestId chỉ loại **lượt request cũ** trong cùng resource pipeline.

## 12. API adapter: HTTP chỉ trả Observable

~~~ts
// data/properties-api.service.ts
import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpParams,
} from '@angular/common/http';
import { Observable } from 'rxjs';

import {
  ListQuery,
  ListResponse,
  PropertyDetail,
} from './property.models';

@Injectable({ providedIn: 'root' })
export class PropertiesApi {
  private readonly http = inject(HttpClient);

  getList(query: ListQuery): Observable<ListResponse> {
    let params = new HttpParams()
      .set('q', query.term)
      .set('page', String(query.page))
      .set('pageSize', String(query.pageSize));

    if (query.city !== null) {
      params = params.set('city', query.city);
    }

    return this.http.get<ListResponse>(
      '/api/properties',
      { params },
    );
  }

  getDetail(id: string): Observable<PropertyDetail> {
    return this.http.get<PropertyDetail>(
      '/api/properties/' + encodeURIComponent(id),
    );
  }
}
~~~

### 12.1. Không `subscribe()` trong API adapter

Nếu service tự `subscribe` rồi trả void, Effect không thể điều phối cancellation hoặc error bằng `switchMap`. API adapter nên trả **cold Observable** và để consumer sở hữu subscription.

### 12.2. `HttpParams` là bất biến

`params.set` trả instance mới; vì vậy phải viết `params = params.set(...)`. Nếu gọi `params.set('city',city)` mà không gán lại, request thực tế có thể thiếu city.

### 12.3. Chỉ rõ đơn vị, trang và query normalization

API adapter giả định page=1-based, pageSize=10, q là chuỗi đã trim, city là label được backend chấp nhận. Nếu backend dùng city ID, chuyển đổi trước khi gọi hoặc đổi model query; không tự giả định display label là API key chuẩn.

### 12.4. HttpClient type generic không tự validate response

`this.http.get<ListResponse>` là khai báo TypeScript phía client, không chứng minh JSON runtime đúng shape. Hệ thống production nên xác thực ở boundary nếu response không tin cậy; reducer lab nhận payload đã đúng contract để tập trung vào kiến trúc reactive.

## 13. Effect tải danh sách: cancel ngay, debounce sau

~~~ts
// data/property.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import {
  EMPTY,
  catchError,
  concat,
  map,
  of,
  switchMap,
  takeUntil,
  timer,
} from 'rxjs';

import { PropertyActions } from './property.actions';
import { PropertiesApi } from './properties-api.service';

@Injectable()
export class PropertyEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(PropertiesApi);

  readonly loadList$ = createEffect(() =>
    this.actions$.pipe(
      ofType(PropertyActions.listRequested),

      // Nhận command mới NGAY, trước khoảng chờ timer.
      switchMap(action => {
        const delay$ = action.reason === 'typed'
          ? timer(250)
          : of(0);

        return delay$.pipe(
          switchMap(() =>
            concat(
              // Action này đánh dấu HTTP sắp bắt đầu.
              of(PropertyActions.listFetching({
                requestId: action.requestId,
              })),

              this.api.getList(action.query).pipe(
                map(result =>
                  PropertyActions.listSucceeded({
                    requestId: action.requestId,
                    result,
                  }),
                ),

                catchError(() =>
                  of(PropertyActions.listFailed({
                    requestId: action.requestId,
                    message: 'Không tải được danh sách.',
                  })),
                ),
              ),
            ),
          ),

          // listCleared dừng timer hoặc HTTP còn pending.
          takeUntil(this.actions$.pipe(
            ofType(PropertyActions.listCleared),
          )),
        );
      }),
    ),
  );

  // loadDetail$ được thêm vào cùng class ở mục 14.
}
~~~

### 13.1. Tại sao `switchMap` nằm **ngoài** `timer(250)`?

Nếu dùng:

~~~ts
actions$.pipe(
  ofType(PropertyActions.listRequested),
  debounceTime(250),
  switchMap(action => api.getList(action.query)),
);
~~~

GET A sẽ không bị unsubscribe khi input B mới đến; A chỉ bị thay sau khi B qua debounce. Trong khoảng 250 ms đó, A có thể trả về và cập nhật list A dù người dùng đã nhập B. Đặt `switchMap` ngay sau `ofType` giúp input B unsubscribe inner A **ngay lúc nhận action**.

### 13.2. Vì sao lại có `concat`?

`concat(of(listFetching), http$)` phát action `listFetching` trước, sau đó mới subscribe HTTP. Khi user gõ, UI chuyển từ `debouncing` sang `loading` đúng lúc timer hết; với Refresh, `listFetching` thường là no-op vì reducer đã loading.

### 13.3. Vì sao `catchError` nằm trong HTTP inner?

Một HTTP lỗi được chuyển thành `listFailed` để **Effect tiếp tục nghe listRequested mới**. Nếu đặt `catchError` ngoài cùng rồi trả `EMPTY`, Effect stream có thể complete sau lỗi đầu tiên. Đây là lỗi đặc biệt nguy hiểm ở màn hình có nút Retry/Refresh.

### 13.4. Vì sao `listCleared` phải hủy cả timer?

Nếu chỉ reducer reset list, timer cũ có thể vẫn chạy rồi gửi GET sau khi UI đã chuyển idle. `takeUntil(actions$.pipe(ofType(listCleared)))` unsubscribe inner của lượt đó, bất kể đang chờ timer hay đang GET. Trong app thật, logout/đổi phiên cần policy toàn feature, nhưng lab dùng clear list rõ phạm vi.

### 13.5. `switchMap` không rollback backend

Với GET, unsubscribe là chính sách UI phù hợp: không cần kết quả cũ. Điều đó **không bảo đảm server đã ngừng xử lý GET**. Với POST/PATCH/DELETE, càng không được suy cancel client là rollback; cần operator/concurrency policy khác phù hợp nghiệp vụ.

### 13.6. Một Effect dùng action type cho một resource

`loadList$` không nghe `detailRequested`. Nếu gom list/detail vào cùng một `switchMap` global, mở chi tiết sẽ vô tình unsubscribe list; đó là điều muốn tránh trong bài.

## 14. Effect tải chi tiết: latest-only theo ID

Thêm field sau vào **cùng class `PropertyEffects`** ở mục 13:

~~~ts
// data/property.effects.ts — field tiếp theo
readonly loadDetail$ = createEffect(() =>
  this.actions$.pipe(
    ofType(PropertyActions.detailRequested),

    switchMap(action =>
      this.api.getDetail(action.id).pipe(
        map(detail =>
          PropertyActions.detailSucceeded({
            id: action.id,
            requestId: action.requestId,
            detail,
          }),
        ),

        catchError(() =>
          of(PropertyActions.detailFailed({
            id: action.id,
            requestId: action.requestId,
            message: 'Không tải được chi tiết.',
          })),
        ),

        takeUntil(this.actions$.pipe(
          ofType(PropertyActions.detailClosed),
        )),
      ),
    ),
  ),
);
~~~

### 14.1. Mỗi lần đổi ID là một inner HTTP mới

`detailRequested(p1)` tạo GET p1. Nếu trước khi p1 hoàn tất có `detailRequested(p2)`, `switchMap` unsubscribe GET p1 và subscribe p2. Reducer cũng kiểm tra `selectedId/id/requestId` để tránh kết quả p1 lỗi thời bị ghi lại bởi nguồn khác.

### 14.2. List đang tải không bị ảnh hưởng

`loadList$` và `loadDetail$` là hai Effects riêng. Khi detailRequested tới, chỉ pipeline detail nhận input; list request vẫn hoạt động. Tương tự, listRequested mới không can thiệp detail HTTP.

### 14.3. Đóng detail có thể hủy request đang chạy

Khi rời component chi tiết, facade phát `detailClosed`. Reducer đặt detail idle, còn `takeUntil` trong Effect unsubscribe GET detail pending. Nếu thay route nhưng component được reuse, `paramMap` phát ID mới; `switchMap` xử lý mà không cần component bị destroy.

### 14.4. Vì sao không làm `exhaustMap` ở detail?

`exhaustMap` sẽ bỏ ID p2 khi p1 đang pending, khiến URL đang ở p2 nhưng request p1 tiếp tục; đó không phải chính sách latest-only. `concatMap` sẽ xếp p2 sau p1, cũng không phù hợp điều hướng nhanh. `switchMap` đúng khi **giá trị mới thay giá trị cũ**.

## 15. Timeline chứng minh hai Effects độc lập

~~~text
t=0:  ListRequested(query studio, id=11, refresh)
      list.status=loading 11
      HTTP GET list 11 pending

t=1:  DetailRequested(p1, id=12)
      detail.status=loading 12
      HTTP GET detail 12 pending
      HTTP GET list 11 VẪN pending

t=2:  DetailRequested(p2, id=13)
      GET detail 12 bị unsubscribe
      detail.status=loading 13
      HTTP GET list 11 VẪN pending

t=3:  ListSucceeded(id=11)
      list.status=ready 11
      detail.status=loading 13

t=4:  DetailSucceeded(p2,id=13)
      detail.status=ready 13
      list.status=ready 11
~~~

Bảng kiểm chứng:

| Event | List state | Detail state | Subscription bị thay |
| --- | --- | --- | --- |
| List requested 11 | loading 11 | idle | Không |
| Detail requested p1/12 | loading 11 | loading 12 | Không |
| Detail requested p2/13 | loading 11 | loading 13 | Detail p1 |
| List success 11 | ready 11 | loading 13 | Không |
| Detail success 13 | ready 11 | ready 13 | Không |

### 15.1. Nên log theo resource và requestId

Ví dụ một log có `resource=list`, `requestId=11`; cái khác có `resource=detail`, `requestId=13`. Dù user thao tác gần nhau, không được kết luận chúng thuộc cùng cancellation boundary.

### 15.2. Action outcome đến muộn vẫn có thể bị reducer bỏ

Nếu một adapter/test cố tình dispatch `detailSucceeded(p1,12)` sau khi p2 đã requested, reducer guard trả cùng state. Effect cancellation giúp giảm việc và ngăn callback thông thường, reducer guard là lớp thứ hai.

### 15.3. Không có giao dịch nguyên tử giữa list/detail

Trong lab hai resources độc lập, nên ở một thời điểm list ready và detail loading là hợp lệ. Nếu sản phẩm cần list/detail luôn cùng revision, đó là **hợp đồng consistency mới** phải được thiết kế và kiểm thử riêng.

## 16. Selector: xây ViewModel từ state, không sao chép state

~~~ts
// data/property.selectors.ts
import {
  createFeature,
  createSelector,
} from '@ngrx/store';

import { propertyReducer } from './property.reducer';

export const propertyFeature = createFeature({
  name: 'properties',
  reducer: propertyReducer,
});

// createFeature tạo các selectors cho các field top-level:
// selectPropertiesState, selectList, selectDetail, selectFavorites.

export const selectListVm = createSelector(
  propertyFeature.selectList,
  propertyFeature.selectFavorites,

  (list, favorites) => ({
    query: list.query,
    status: list.status,
    total: list.total,

    rows: list.items.map(item => ({
      ...item,
      favorite: favorites.includes(item.id),
    })),

    canPrevious:
      list.status.kind === 'ready' &&
      list.query.page > 1,

    canNext:
      list.status.kind === 'ready' &&
      list.query.page * list.query.pageSize < list.total,
  }),
);

export const selectDetailVm = createSelector(
  propertyFeature.selectDetail,
  propertyFeature.selectFavorites,

  (detail, favorites) => ({
    selectedId: detail.selectedId,
    status: detail.status,
    item: detail.item,
    favorite:
      detail.item !== null &&
      favorites.includes(detail.item.id),
  }),
);

export const selectFavoriteCount = createSelector(
  propertyFeature.selectFavorites,
  favorites => favorites.length,
);
~~~

### 16.1. Vì sao không lưu `rows` có favorite flag trong Store?

`favorite` có thể tính từ `favorites` và `list.items`. Nếu vừa lưu `favorites` vừa lưu `rows[].favorite`, mỗi toggle phải đồng bộ hai nguồn; reducer rất dễ quên cập nhật một nhánh. Selector biến chúng thành một **ViewModel dẫn xuất**.

### 16.2. Memoization và structural sharing

`createSelector` memoize projector dựa trên input references. Khi detail state đổi mà list và favorites giữ reference, projector của `selectListVm` có thể không cần chạy lại. Khi favorite đổi, list VM cần tính lại để cập nhật icon; đó là đúng.

### 16.3. `Store.selectSignal` là nguồn chỉ đọc

Component/facade có thể dùng:

~~~ts
readonly listVm = this.store.selectSignal(selectListVm);
readonly detailVm = this.store.selectSignal(selectDetailVm);
~~~

Đừng gọi `listVm.set(...)`; state NgRx Store được cập nhật qua **actions → reducer**, không qua writable signal của component. Sử dụng Signals ở tầng view không loại bỏ giá trị của reducers/effects.

### 16.4. Tính `canNext` dựa trên total server

Nếu page=2, pageSize=10, total=17 thì `canNext=false`. Nếu API trả cursor thay vì total, công thức này không phù hợp; cần model `nextCursor`/`hasNextPage` từ response. Đề bài ở đây giả định phân trang theo số.


## 17. Facade: một cổng duy nhất cho UI gửi action

Component không cần biết request ID được tăng như thế nào hoặc action creator nào cần gọi. Facade gom các command theo ngôn ngữ nghiệp vụ; toàn bộ state vẫn thuộc NgRx Store.

~~~ts
// data/property.facade.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

import { PropertyActions } from './property.actions';
import {
  ListQuery,
  ListRequestReason,
} from './property.models';
import {
  selectDetailVm,
  selectFavoriteCount,
  selectListVm,
} from './property.selectors';

@Injectable()
export class PropertyFacade {
  private readonly store = inject(Store);
  private requestSequence = 0;

  readonly listVm = this.store.selectSignal(selectListVm);
  readonly detailVm = this.store.selectSignal(selectDetailVm);
  readonly favoriteCount = this.store.selectSignal(
    selectFavoriteCount,
  );

  loadInitial(): void {
    if (this.listVm().status.kind !== 'idle') {
      return;
    }

    this.requestList(
      this.listVm().query,
      'initial',
    );
  }

  search(rawTerm: string): void {
    const term = rawTerm.trim().toLowerCase();
    const current = this.listVm().query;

    if (current.term === term && current.page === 1) {
      return;
    }

    this.requestList({
      ...current,
      term,
      page: 1,
    }, 'typed');
  }

  changeCity(rawCity: string): void {
    const city = rawCity.trim() || null;
    const current = this.listVm().query;

    if (current.city === city && current.page === 1) {
      return;
    }

    this.requestList({
      ...current,
      city,
      page: 1,
    }, 'filter');
  }

  changePage(page: number): void {
    const vm = this.listVm();
    const current = vm.query;

    if (
      !Number.isInteger(page) ||
      vm.status.kind !== 'ready'
    ) {
      return;
    }

    const lastPage = Math.max(
      1,
      Math.ceil(vm.total / current.pageSize),
    );

    if (
      page < 1 ||
      page > lastPage ||
      page === current.page
    ) {
      return;
    }

    this.requestList({
      ...current,
      page,
    }, 'page');
  }

  refreshList(): void {
    // Cùng query vẫn là một công việc mới.
    this.requestList(
      this.listVm().query,
      'refresh',
    );
  }

  clearList(): void {
    this.store.dispatch(PropertyActions.listCleared());
  }

  openDetail(rawId: string): void {
    const id = rawId.trim();

    if (!id) {
      this.closeDetail();
      return;
    }

    this.store.dispatch(
      PropertyActions.detailRequested({
        id,
        requestId: this.nextRequestId(),
      }),
    );
  }

  closeDetail(): void {
    this.store.dispatch(
      PropertyActions.detailClosed(),
    );
  }

  toggleFavorite(id: string): void {
    this.store.dispatch(
      PropertyActions.favoriteToggled({ id }),
    );
  }

  private requestList(
    query: ListQuery,
    reason: ListRequestReason,
  ): void {
    this.store.dispatch(
      PropertyActions.listRequested({
        query,
        reason,
        requestId: this.nextRequestId(),
      }),
    );
  }

  private nextRequestId(): number {
    this.requestSequence += 1;
    return this.requestSequence;
  }
}
~~~

### 17.1. Query snapshot được tạo trước dispatch

`search` và `changeCity` dựng object query mới với `page:1`, thay vì dispatch lần lượt `termChanged` rồi `pageChanged`. Nhờ vậy Effect nhận một snapshot nhất quán, không có GET trung gian dùng filter mới và page cũ.

### 17.2. Search có guard no-op, Refresh thì không

Nếu user nhập lại cùng term đang ở page 1, `search` không tạo action mới. Điều này giảm request vì thay đổi whitespace/case không có ý nghĩa theo hợp đồng đã chọn. **Refresh** luôn `requestList` với ID mới, kể cả query object có giá trị giống hệt.

### 17.3. Không debounce bên trong facade

Facade dispatch `listRequested(reason:'typed')` **ngay** khi input mới được chấp nhận. Effect đặt timer bên trong outer `switchMap` để unsubscribe GET cũ tức thì. Nếu component/facade lại dùng `debounceTime(250)` **trước dispatch**, Effect không thể biết user đã thay query trong lúc đang chờ.

### 17.4. Pagination validation

`changePage` chỉ nhận integer trong [1, lastPage] khi dữ liệu đã ready. Nếu muốn cho phép bấm trang khác trong lúc loading, cần một policy khác (ví dụ cancellation sang trang mới); demo cố ý khóa phân trang khi chưa biết kết quả của query hiện hành.

### 17.5. Một requestSequence cho cả hai resources

Facade dùng một counter tăng dần cho list và detail. Hai resources vẫn có status/request ID riêng. Không bắt buộc số thứ tự liên tiếp theo từng resource; quan trọng là ID không bị tái sử dụng cho các lượt có thể cùng còn pending trong một lifetime.

### 17.6. Facade có đúng scope

`@Injectable()` không có `providedIn:'root'` trong ví dụ. Nó sẽ được provide ở **route parent** cùng feature Store/Effects, giúp hai component trong khu vực `properties` dùng một facade instance mà không giữ mãi state của phiên điều hướng khác.

## 18. Cấu hình NgRx trong Angular standalone

Root app cần router, HTTP và NgRx Store infrastructure:

~~~ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideRouter } from '@angular/router';
import { provideStore } from '@ngrx/store';

import { appRoutes } from './app.routes';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(),
    provideRouter(appRoutes),
  ],
};
~~~

Feature được đăng ký ở parent route, chia sẻ cho danh sách và chi tiết:

~~~ts
// properties/properties.routes.ts
import { Routes } from '@angular/router';
import { provideEffects } from '@ngrx/effects';
import { provideState } from '@ngrx/store';

import { propertyFeature } from './data/property.selectors';
import { PropertyEffects } from './data/property.effects';
import { PropertyFacade } from './data/property.facade';

import {
  PropertyListComponent,
} from './pages/property-list.component';
import {
  PropertyDetailComponent,
} from './pages/property-detail.component';

export const propertyRoutes: Routes = [
  {
    path: 'properties',
    providers: [
      provideState(propertyFeature),
      provideEffects(PropertyEffects),
      PropertyFacade,
    ],
    children: [
      {
        path: '',
        pathMatch: 'full',
        component: PropertyListComponent,
      },
      {
        path: ':id',
        component: PropertyDetailComponent,
      },
    ],
  },
];
~~~

Tích hợp vào app routes:

~~~ts
// app.routes.ts
import { Routes } from '@angular/router';
import { propertyRoutes } from './properties/properties.routes';

export const appRoutes: Routes = [
  ...propertyRoutes,
  {
    path: '',
    pathMatch: 'full',
    redirectTo: 'properties',
  },
];
~~~

### 18.1. Root Store và feature registration khác nhau

`provideStore()` tạo hạ tầng Store cấp app. `provideState(propertyFeature)` đăng ký slice của `properties`. Khi feature được cung cấp ở route, cần kiểm tra vòng đời registration ở phiên bản NgRx dự án; việc rời route không nhất thiết mang nghĩa “xóa mọi dữ liệu khỏi bộ nhớ” theo mọi cấu hình.

### 18.2. Feature có một parent owner

List → detail đều ở dưới `properties`, vì vậy route-level facade cùng Effects được share theo parent. Nếu tạo `provideState` và `provideEffects` riêng ở **mỗi child route**, có thể tạo duplicate subscriptions/feature instances hoặc reset state không như mong muốn.

### 18.3. Đừng vừa provide Effects ở root vừa ở route

Nếu cùng `PropertyEffects` được đăng ký hai nơi, action `listRequested` có thể được xử lý bởi hai Effect instances, gây hai GET. Chỉ đăng ký một lần cho ownership đã chọn; integration test có thể kiểm tra exact request count.

### 18.4. Không phải lúc nào route-scoped Store cũng là lựa chọn duy nhất

Một sản phẩm muốn Favorites tồn tại xuyên toàn app có thể đưa favorites vào một feature root riêng. Bài chọn route scope vì trọng tâm là luồng danh sách–chi tiết. Tách favorites sang owner dài hơn là một quyết định kiến trúc có thể kiểm thử tương tự.

## 19. Màn hình danh sách: Reactive Forms phát ý định ngay

Đây là component standalone cho `/properties`. Nó không biết `HttpClient` hoặc reducer; chỉ gọi facade và đọc Signal ViewModel.

~~~ts
// pages/property-list.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  inject,
} from '@angular/core';
import {
  FormControl,
  ReactiveFormsModule,
} from '@angular/forms';
import { RouterLink } from '@angular/router';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

import { PropertyFacade } from '../data/property.facade';

@Component({
  selector: 'app-property-list',
  standalone: true,
  imports: [
    ReactiveFormsModule,
    RouterLink,
  ],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h1>Bất động sản cho thuê</h1>

      <label for="property-search">Từ khóa</label>
      <input
        id="property-search"
        [formControl]="term"
        placeholder="Ví dụ: studio"
      />

      <label for="property-city">Thành phố</label>
      <select
        id="property-city"
        [formControl]="city"
      >
        <option value="">Tất cả</option>
        <option value="Hà Nội">Hà Nội</option>
        <option value="Đà Nẵng">Đà Nẵng</option>
      </select>

      <button
        type="button"
        (click)="facade.refreshList()"
      >
        Làm mới
      </button>

      <button
        type="button"
        (click)="clear()"
      >
        Đặt lại danh sách
      </button>

      @if (vm(); as page) {
        @switch (page.status.kind) {
          @case ('idle') {
            <p>Chưa tải danh sách.</p>
          }

          @case ('debouncing') {
            <p>Đang nhận từ khóa mới...</p>
          }

          @case ('loading') {
            <p role="status">Đang tải danh sách...</p>
          }

          @case ('error') {
            <p role="alert">
              {{ page.status.message }}
            </p>
            <button
              type="button"
              (click)="facade.refreshList()"
            >
              Thử lại
            </button>
          }

          @case ('ready') {
            <p>{{ page.total }} kết quả</p>

            @if (page.rows.length === 0) {
              <p>Không có bất động sản phù hợp.</p>
            } @else {
              <ul>
                @for (
                  row of page.rows;
                  track row.id
                ) {
                  <li>
                    <a
                      [routerLink]="['/properties', row.id]"
                    >
                      {{ row.title }}
                    </a>

                    <span>
                      {{ row.monthlyRentVnd }}
                      VND/tháng
                    </span>

                    <button
                      type="button"
                      (click)="facade.toggleFavorite(row.id)"
                    >
                      {{ row.favorite
                        ? 'Bỏ yêu thích'
                        : 'Yêu thích' }}
                    </button>
                  </li>
                }
              </ul>
            }

            <nav aria-label="Phân trang">
              <button
                type="button"
                [disabled]="!page.canPrevious"
                (click)="previousPage()"
              >
                Trang trước
              </button>

              <span>
                Trang {{ page.query.page }}
              </span>

              <button
                type="button"
                [disabled]="!page.canNext"
                (click)="nextPage()"
              >
                Trang sau
              </button>
            </nav>
          }
        }
      }
    </section>
  `,
})
export class PropertyListComponent implements OnInit {
  readonly facade = inject(PropertyFacade);
  private readonly destroyRef = inject(DestroyRef);

  readonly vm = this.facade.listVm;

  readonly term = new FormControl('', {
    nonNullable: true,
  });

  readonly city = new FormControl('', {
    nonNullable: true,
  });

  ngOnInit(): void {
    const query = this.vm().query;

    // Gắn lại form với state khi từ detail quay về list.
    this.term.setValue(query.term, { emitEvent: false });
    this.city.setValue(
      query.city ?? '',
      { emitEvent: false },
    );

    this.term.valueChanges.pipe(
      map(value => value.trim().toLowerCase()),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(term => this.facade.search(term));

    this.city.valueChanges.pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe(city => this.facade.changeCity(city));

    this.facade.loadInitial();
  }

  previousPage(): void {
    this.facade.changePage(
      this.vm().query.page - 1,
    );
  }

  nextPage(): void {
    this.facade.changePage(
      this.vm().query.page + 1,
    );
  }

  clear(): void {
    this.term.setValue('', { emitEvent: false });
    this.city.setValue('', { emitEvent: false });
    this.facade.clearList();
  }
}
~~~

### 19.1. Không debounce `valueChanges` trước dispatch

Pipeline FormControl chỉ chuẩn hóa và loại hai giá trị liên tiếp tương đương. **Không có `debounceTime` tại đây**: Effect cần nhận action mới ngay để unsubscribe GET cũ; timer 250 ms của Effect mới trì hoãn HTTP.

### 19.2. Vì sao `emitEvent:false` khi khôi phục form?

Khi quay từ màn hình detail về list, form cần hiển thị lại term/city đã có trong Store mà **không phát search command mới chỉ vì setValue từ code**. Điều này ngăn GET thừa do rehydration. Nếu UI thay đổi form để user chủ động tìm, để events phát bình thường.

### 19.3. Khi bấm Clear

`clear` đặt các controls về rỗng với `emitEvent:false`, sau đó dispatch `listCleared`. Reducer reset list về idle, Effect unsubscribe request pending. Nút này **không tự load lại mọi properties**. User có thể bấm Làm mới hoặc nhập một từ khóa mới để tạo request; đó là policy đã chọn.

### 19.4. Từ khóa và city thay đổi cùng lúc

Mỗi input user có thể tạo một action mới; Effect `switchMap` giữ GET mới nhất. Nếu sản phẩm cần một query form submit hoàn chỉnh (không tìm khi gõ), thay subscription các controls bằng command trên nút Search và snapshot cả hai giá trị. Đừng trộn hai policy không chủ đích.

### 19.5. Không có subscribe HTTP trong component

Hai `subscribe` trên `FormControl.valueChanges` là **subscriptions của input events**, được quản lý bằng `takeUntilDestroyed`, không phải HTTP subscribe. HTTP thuộc NgRx Effect, state thuộc reducer; component chỉ dùng `vm()`.

### 19.6. Tại sao không gọi `loadInitial` mỗi lần render?

Gọi trong `ngOnInit` và facade kiểm tra `status.kind==='idle'`. Nếu gọi `refreshList` trong template hoặc trong một `computed`, mỗi lần change detection/derivation có thể gây request loop và trạng thái khó hiểu.

## 20. Màn hình chi tiết: Route param → action → HTTP → ViewModel

~~~ts
// pages/property-detail.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  OnDestroy,
  inject,
} from '@angular/core';
import {
  ActivatedRoute,
  RouterLink,
} from '@angular/router';
import {
  takeUntilDestroyed,
} from '@angular/core/rxjs-interop';
import {
  distinctUntilChanged,
  map,
} from 'rxjs';

import { PropertyFacade } from '../data/property.facade';

@Component({
  selector: 'app-property-detail',
  standalone: true,
  imports: [RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <article>
      <a routerLink="/properties">Quay lại danh sách</a>

      @if (vm(); as detail) {
        @switch (detail.status.kind) {
          @case ('idle') {
            <p>Chưa chọn bất động sản.</p>
          }
          @case ('loading') {
            <p role="status">Đang tải chi tiết...</p>
          }
          @case ('error') {
            <p role="alert">
              {{ detail.status.message }}
            </p>
            <button
              type="button"
              (click)="retry()"
            >
              Thử lại
            </button>
          }
          @case ('ready') {
            @if (detail.item; as item) {
              <h1>{{ item.title }}</h1>
              <p>{{ item.city }}</p>
              <p>
                {{ item.monthlyRentVnd }}
                VND/tháng
              </p>
              <p>{{ item.description }}</p>

              <ul>
                @for (
                  amenity of item.amenities;
                  track amenity
                ) {
                  <li>{{ amenity }}</li>
                }
              </ul>

              <button
                type="button"
                (click)="facade.toggleFavorite(item.id)"
              >
                {{ detail.favorite
                  ? 'Bỏ yêu thích'
                  : 'Yêu thích' }}
              </button>
            }
          }
        }
      }
    </article>
  `,
})
export class PropertyDetailComponent implements OnDestroy {
  readonly facade = inject(PropertyFacade);
  private readonly route = inject(ActivatedRoute);

  readonly vm = this.facade.detailVm;

  constructor() {
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      takeUntilDestroyed(),
    ).subscribe(id => {
      if (id) {
        this.facade.openDetail(id);
      } else {
        this.facade.closeDetail();
      }
    });
  }

  retry(): void {
    const id = this.vm().selectedId;

    if (id !== null) {
      this.facade.openDetail(id);
    }
  }

  ngOnDestroy(): void {
    this.facade.closeDetail();
  }
}
~~~

### 20.1. Router có thể reuse cùng component instance

Nếu điều hướng từ `/properties/p1` sang `/properties/p2` và Angular tái sử dụng component, `ngOnInit` có thể không chạy lại. Vì vậy ta subscribe `route.paramMap`, dùng `distinctUntilChanged` và phát action cho mỗi ID mới.

### 20.2. Tại sao `takeUntilDestroyed()` trong constructor hợp lệ?

Constructor chạy trong Angular injection context. `takeUntilDestroyed()` không nhận `DestroyRef` tường minh ở đây và sẽ dùng context hiện hành. Nếu gọi cùng API trong method ngoài injection context, cần inject `DestroyRef` rồi truyền tham số rõ.

### 20.3. NgOnDestroy phát `detailClosed`

Khi component chi tiết thật sự destroy, action này reset `detail` và là notifier khiến Effect unsubscribe HTTP pending. Nó không xóa list/favorites. Trong môi trường dùng router reuse giữ component alive, không giả định URL đổi luôn destroy component; `paramMap` mới là nguồn chính cho chuyển ID.

### 20.4. Retry dùng ID hiện hành, requestId mới

Không tự lặp lại action outcome lỗi. Facade `openDetail(id)` tạo `detailRequested` mới với `requestId` mới; reducer chuyển sang loading, Effect tạo HTTP lại.

### 20.5. Loading/ready không làm hiện thông tin p1 dưới URL p2

`detailRequested` xóa `item` cũ khi chọn ID mới. Template chỉ render content khi `status.kind==='ready'` và có `item`. Kết quả p1 đến muộn bị Effect unsubscribe và/hoặc reducer guard loại bỏ.

## 21. Những điểm kết nối với Signals trong Angular

Bài thực hành dùng NgRx Store để sở hữu state, nhưng component đọc qua Signals:

~~~ts
readonly listVm = this.store.selectSignal(selectListVm);
readonly detailVm = this.store.selectSignal(selectDetailVm);
~~~

### 21.1. Đây không phải WritableSignal

`selectSignal` trả Signal chỉ đọc được dẫn xuất từ Store. Component không tự `set` vào nó; muốn đổi query, dispatch command qua facade. Điều này tránh tình trạng component giữ bản sao writable `loading`, `items` cạnh Store và quên đồng bộ.

### 21.2. State mới nhất khác sự kiện phải xử lý mỗi lần

`query.term` là state; người dùng Refresh là event. Nếu user bấm Refresh hai lần với cùng term, NgRx Effects vẫn nhận **hai `listRequested`** (mỗi action có request ID khác), không phụ thuộc việc Signal query đổi hay không.

### 21.3. Selector memoization và OnPush

Khi component template đọc `vm()`, Angular theo dõi Signal và lên lịch cập nhật khi state chọn thay đổi. NgRx selector memoization giảm tính toán khi input references không đổi. Tuy vậy, số lần projector chạy và số lần DOM render không nhất thiết tương đương; muốn đo hiệu năng cần test/profiler.

### 21.4. Không chạy side effect trong selector

~~~ts
// Anti-pattern:
const selectListVm = createSelector(
  selectList,
  list => {
    api.trackView(); // Không thuần.
    return list;
  },
);
~~~

Selectors là phép tính thuần từ state. Side effects như analytics, HTTP và storage cần owner riêng với chính sách retry/lifecycle phù hợp.

## 22. Timeline end-to-end: từ tìm kiếm tới chi tiết

~~~text
1. PropertyListComponent nhận valueChanges "studio".
2. PropertyFacade.search("studio") tạo query page=1 và requestId=5.
3. Dispatch ListRequested(query, id=5, reason=typed).
4. Reducer: list.status=debouncing(5).
5. Effect switchMap hủy HTTP list trước, bắt đầu timer(250).
6. Hết 250ms: Effect phát ListFetching(5).
7. Reducer: list.status=loading(5).
8. Effect subscribe GET /api/properties?q=studio&page=1&pageSize=10.
9. API trả {items:[p1],total:1}.
10. Effect phát ListSucceeded(id=5,result).
11. Reducer kiểm tra loading(5), ghi list ready với items/total.
12. selectListVm tính rows có favorite flag.
13. Angular component đọc listVm() và hiển thị một card.
14. User bấm card p1, Router chuyển /properties/p1.
15. PropertyDetailComponent nhận paramMap id=p1.
16. Facade dispatch DetailRequested(p1,id=6).
17. Reducer: detail.loading(6), item=null.
18. Effect detail subscribe GET /api/properties/p1.
19. API trả chi tiết p1.
20. Effect phát DetailSucceeded(p1,id=6,detail).
21. Reducer commit detail.ready(6), item=p1.
22. selectDetailVm hiển thị thông tin và favorite flag.
~~~

### 22.1. Nếu user gõ tiếp giữa bước 8–9

Một `ListRequested` mới tới Effect list. `switchMap` unsubscribe GET id=5 ngay; reducer chuyển status sang debouncing ID mới. Nếu vì bất kỳ lý do nào có `ListSucceeded(5)` bị dispatch muộn, reducer guard từ chối vì current status/request ID đã đổi.

### 22.2. Nếu user mở p2 giữa bước 18–19

`DetailRequested(p2,id=7)` làm Effect detail unsubscribe GET p1. Reducer đặt selectedId=p2, item=null, loading(7). Success của p1 không được áp dụng.

### 22.3. Nếu GET list và detail cùng pending

Không có lý do để cancel list chỉ vì detail bắt đầu: chúng thuộc hai pipelines latest-only riêng. Store có thể đồng thời chứa `list.loading(5)` và `detail.loading(6)`. Test sẽ chứng minh điều này.

### 22.4. Nếu người dùng bấm favorite trên list rồi vào detail

Action `favoriteToggled(p1)` sửa `favorites`. `selectDetailVm` tự tính `favorite:true` khi detail p1 ready mà không cần gọi lại HTTP. State của property detail không chứa bản sao `favorite` dễ lỗi thời.


## 23. Chuẩn bị fixtures nhất quán cho reducer và selector tests

Một lab tổng hợp dễ gặp lỗi “expected tự phát minh” khi mỗi testcase dùng một response khác nhau mà không ghi rõ dữ kiện. Ta tạo fixtures cố định và quy ước cách dựng state.

~~~ts
// data/property.reducer.spec.ts
import { PropertyActions } from './property.actions';
import {
  ListQuery,
  PropertyDetail,
  PropertySummary,
} from './property.models';
import {
  initialDetail,
  initialList,
  initialProperties,
  propertyReducer,
} from './property.reducer';
import {
  selectDetailVm,
  selectListVm,
} from './property.selectors';

const p1: PropertySummary = {
  id: 'p1',
  title: 'Studio gần công viên',
  city: 'Hà Nội',
  monthlyRentVnd: 8_500_000,
};

const p2: PropertySummary = {
  id: 'p2',
  title: 'Căn hộ hai phòng ngủ',
  city: 'Đà Nẵng',
  monthlyRentVnd: 13_000_000,
};

const p1Detail: PropertyDetail = {
  ...p1,
  description: 'Căn hộ có ánh sáng tự nhiên.',
  amenities: ['Thang máy', 'Ban công'],
};

const defaultQuery: ListQuery = {
  term: '',
  city: null,
  page: 1,
  pageSize: 10,
};

const studioQuery: ListQuery = {
  ...defaultQuery,
  term: 'studio',
};

const loftQuery: ListQuery = {
  ...defaultQuery,
  term: 'loft',
};

function listReady(
  items: readonly PropertySummary[] = [p1, p2],
  requestId = 1,
) {
  const started = propertyReducer(
    initialProperties(),
    PropertyActions.listRequested({
      query: defaultQuery,
      reason: 'refresh',
      requestId,
    }),
  );

  return propertyReducer(
    started,
    PropertyActions.listSucceeded({
      requestId,
      result: {
        items,
        total: items.length,
      },
    }),
  );
}

function detailReady(
  id = 'p1',
  detail: PropertyDetail = p1Detail,
  requestId = 2,
) {
  const started = propertyReducer(
    listReady(),
    PropertyActions.detailRequested({
      id,
      requestId,
    }),
  );

  return propertyReducer(
    started,
    PropertyActions.detailSucceeded({
      id,
      requestId,
      detail,
    }),
  );
}
~~~

### 23.1. Vì sao fixtures có giá tiền nguyên?

Đơn vị là đồng/tháng và test chỉ so các số cố định: 8.500.000 và 13.000.000. Nếu sản phẩm cần định dạng tiền theo locale, hãy test formatter riêng hoặc DOM; reducer không nên nhận trách nhiệm `Intl.NumberFormat`.

### 23.2. Dùng factory thay vì state object sửa qua lại giữa tests

`initialProperties()` tạo lists/objects mới; `listReady()` tạo state từ các actions thật. Nếu khai báo một biến mutable `currentState` dùng chung giữa nhiều `it`, tests có thể phụ thuộc thứ tự.

### 23.3. Các mẫu helper mô tả đúng trạng thái

`listReady` không tự gán `status:ready` bằng một cast khó hiểu; nó đi qua `listRequested → listSucceeded`, nên phản ánh contract reducer được học. Khi cần test một trạng thái bất hợp lệ/hypothetical, có thể dựng literal trực tiếp nhưng phải nói rõ lý do.

## 24. Unit test reducer: initial và list transitions

### 24.1. Khởi tạo từ `undefined`

~~~ts
it('trả initial state khi Store chưa có state', () => {
  const state = propertyReducer(
    undefined,
    { type: '@@INIT' },
  );

  expect(state).toEqual(initialProperties());

  expect(state.list).toEqual(initialList());
  expect(state.detail).toEqual(initialDetail());
  expect(state.favorites).toEqual([]);
});
~~~

Đây là test thuần: không cần `TestBed`, HTTP hoặc Angular DOM.

### 24.2. Unknown action không tạo state mới

~~~ts
it('unknown action không đổi reference', () => {
  const before = listReady();

  const after = propertyReducer(
    before,
    { type: '[Other Feature] Nothing' },
  );

  expect(after).toBe(before);
});
~~~

### 24.3. Typed list request lập tức vào trạng thái debouncing

~~~ts
it('listRequested typed đổi query và debouncing', () => {
  const before = listReady();

  const after = propertyReducer(
    before,
    PropertyActions.listRequested({
      query: studioQuery,
      requestId: 11,
      reason: 'typed',
    }),
  );

  expect(after.list.query).toEqual(studioQuery);
  expect(after.list.status).toEqual({
    kind: 'debouncing',
    requestId: 11,
  });

  // Lab giữ snapshot cũ, không hiện khi status != ready.
  expect(after.list.items).toBe(before.list.items);

  // Hai resources không can thiệp nhau.
  expect(after.detail).toBe(before.detail);
  expect(after.favorites).toBe(before.favorites);
});
~~~

### 24.4. `listFetching` đổi đúng lượt debouncing sang loading

~~~ts
it('listFetching chỉ nhận đúng debouncing requestId', () => {
  const requested = propertyReducer(
    initialProperties(),
    PropertyActions.listRequested({
      query: studioQuery,
      requestId: 11,
      reason: 'typed',
    }),
  );

  const wrong = propertyReducer(
    requested,
    PropertyActions.listFetching({
      requestId: 10,
    }),
  );

  expect(wrong).toBe(requested);
  expect(wrong.list.status.kind).toBe('debouncing');

  const fetching = propertyReducer(
    requested,
    PropertyActions.listFetching({
      requestId: 11,
    }),
  );

  expect(fetching.list.status).toEqual({
    kind: 'loading',
    requestId: 11,
  });

  expect(requested.list.status.kind)
    .toBe('debouncing');
});
~~~

### 24.5. Refresh không cần giai đoạn debouncing

~~~ts
it('Refresh cùng query bắt đầu lượt mới ngay', () => {
  const ready = listReady([p1], 1);

  const refreshing = propertyReducer(
    ready,
    PropertyActions.listRequested({
      query: ready.list.query,
      requestId: 2,
      reason: 'refresh',
    }),
  );

  expect(refreshing.list.query)
    .toEqual(ready.list.query);

  expect(refreshing.list.status).toEqual({
    kind: 'loading',
    requestId: 2,
  });

  expect(refreshing.list.items).toBe(ready.list.items);
});
~~~

### 24.6. Response thành công đúng lượt

~~~ts
it('listSucceeded đúng ID cập nhật list, total và ready', () => {
  const started = propertyReducer(
    initialProperties(),
    PropertyActions.listRequested({
      query: studioQuery,
      requestId: 11,
      reason: 'refresh',
    }),
  );

  const result = {
    items: [p1],
    total: 17,
  };

  const ready = propertyReducer(
    started,
    PropertyActions.listSucceeded({
      requestId: 11,
      result,
    }),
  );

  expect(ready.list.status).toEqual({
    kind: 'ready',
    requestId: 11,
  });

  expect(ready.list.total).toBe(17);
  expect(ready.list.items).toEqual([p1]);
  expect(ready.list.items).not.toBe(result.items);
  expect(ready.list.items[0]).not.toBe(p1);

  expect(started.list.total).toBe(0);
  expect(started.list.items).toEqual([]);
});
~~~

### 24.7. Response rỗng là ready, không error

~~~ts
it('listSucceeded([]) là kết quả hợp lệ', () => {
  const started = propertyReducer(
    listReady([p1]),
    PropertyActions.listRequested({
      query: loftQuery,
      requestId: 3,
      reason: 'refresh',
    }),
  );

  const ready = propertyReducer(
    started,
    PropertyActions.listSucceeded({
      requestId: 3,
      result: {
        items: [],
        total: 0,
      },
    }),
  );

  expect(ready.list.items).toEqual([]);
  expect(ready.list.total).toBe(0);
  expect(ready.list.status.kind).toBe('ready');
});
~~~

### 24.8. HTTP error không biến thành empty success

~~~ts
it('listFailed đúng ID chuyển error và giữ data cũ', () => {
  const before = listReady([p1], 1);

  const started = propertyReducer(
    before,
    PropertyActions.listRequested({
      query: loftQuery,
      requestId: 2,
      reason: 'refresh',
    }),
  );

  const failed = propertyReducer(
    started,
    PropertyActions.listFailed({
      requestId: 2,
      message: 'Không tải được danh sách.',
    }),
  );

  expect(failed.list.status).toEqual({
    kind: 'error',
    requestId: 2,
    message: 'Không tải được danh sách.',
  });

  expect(failed.list.items).toBe(started.list.items);
  expect(failed.list.items).toEqual([p1]);
});
~~~

### 24.9. `listCleared` chỉ reset list

~~~ts
it('listCleared giữ detail và favorites', () => {
  const ready = detailReady();

  const withFavorite = propertyReducer(
    ready,
    PropertyActions.favoriteToggled({ id: 'p1' }),
  );

  const cleared = propertyReducer(
    withFavorite,
    PropertyActions.listCleared(),
  );

  expect(cleared.list).toEqual(initialList());
  expect(cleared.detail).toBe(withFavorite.detail);
  expect(cleared.favorites).toBe(withFavorite.favorites);
  expect(cleared.favorites).toEqual(['p1']);
});
~~~

## 25. Unit test reducer: stale requests và bất biến

### 25.1. Success A bị bỏ khi B đang debouncing

~~~ts
it('bỏ success A sau khi B đã requested', () => {
  const a = propertyReducer(
    initialProperties(),
    PropertyActions.listRequested({
      query: studioQuery,
      requestId: 10,
      reason: 'refresh',
    }),
  );

  const b = propertyReducer(
    a,
    PropertyActions.listRequested({
      query: loftQuery,
      requestId: 11,
      reason: 'typed',
    }),
  );

  expect(b.list.status).toEqual({
    kind: 'debouncing',
    requestId: 11,
  });

  const stale = propertyReducer(
    b,
    PropertyActions.listSucceeded({
      requestId: 10,
      result: {
        items: [p1],
        total: 1,
      },
    }),
  );

  expect(stale).toBe(b);
  expect(stale.list.query.term).toBe('loft');
  expect(stale.list.items).toEqual([]);
});
~~~

### 25.2. Failure A cũng bị bỏ khi B đang loading

~~~ts
it('bỏ failure A không đè trạng thái loading B', () => {
  const a = propertyReducer(
    initialProperties(),
    PropertyActions.listRequested({
      query: studioQuery,
      requestId: 10,
      reason: 'refresh',
    }),
  );

  const b = propertyReducer(
    a,
    PropertyActions.listRequested({
      query: loftQuery,
      requestId: 11,
      reason: 'refresh',
    }),
  );

  const staleError = propertyReducer(
    b,
    PropertyActions.listFailed({
      requestId: 10,
      message: 'Lỗi GET A',
    }),
  );

  expect(staleError).toBe(b);
  expect(staleError.list.status).toEqual({
    kind: 'loading',
    requestId: 11,
  });
});
~~~

### 25.3. Success cùng ID sau khi đã ready là no-op

~~~ts
it('duplicate success không thay list đã ready', () => {
  const ready = listReady([p1], 10);

  const duplicate = propertyReducer(
    ready,
    PropertyActions.listSucceeded({
      requestId: 10,
      result: {
        items: [p2],
        total: 1,
      },
    }),
  );

  expect(duplicate).toBe(ready);
  expect(duplicate.list.items).toEqual([p1]);
});
~~~

Status không còn `loading`, nên outcome đến muộn không có quyền ghi ngay cả nếu requestId trùng một lượt trước.

### 25.4. List không được mutate khi thay dữ liệu

~~~ts
it('listSucceeded không sửa snapshot hoặc payload cũ', () => {
  const before = listReady([p1]);
  const oldList = before.list;
  const oldItems = oldList.items;

  const started = propertyReducer(
    before,
    PropertyActions.listRequested({
      query: loftQuery,
      requestId: 8,
      reason: 'page',
    }),
  );

  const next = propertyReducer(
    started,
    PropertyActions.listSucceeded({
      requestId: 8,
      result: {
        items: [p2],
        total: 1,
      },
    }),
  );

  expect(oldItems).toEqual([p1]);
  expect(next.list.items).toEqual([p2]);
  expect(next.list.items).not.toBe(oldItems);
  expect(next.list.items[0]).not.toBe(p2);

  expect(next.detail).toBe(before.detail);
  expect(next.favorites).toBe(before.favorites);
});
~~~

### 25.5. Vì sao không assert chỉ giá trị cuối?

Một reducer sai dùng `oldItems.splice(...)` có thể cho danh sách mới đúng nhưng đã mutate state trước, làm selector cache sai và time-travel không đáng tin cậy. Test giá trị kèm references giúp phát hiện.

## 26. Unit test reducer: detail độc lập và favorite

### 26.1. Mở p1 không làm biến đổi list

~~~ts
it('detailRequested chỉ thay detail state', () => {
  const before = listReady([p1, p2]);

  const next = propertyReducer(
    before,
    PropertyActions.detailRequested({
      id: 'p1',
      requestId: 50,
    }),
  );

  expect(next.detail).toEqual({
    selectedId: 'p1',
    item: null,
    status: {
      kind: 'loading',
      requestId: 50,
    },
  });

  expect(next.list).toBe(before.list);
  expect(next.favorites).toBe(before.favorites);
});
~~~

### 26.2. Chuyển p1 → p2 bỏ response p1

~~~ts
it('detail response cũ không thể ghi lên selected ID mới', () => {
  const first = propertyReducer(
    initialProperties(),
    PropertyActions.detailRequested({
      id: 'p1',
      requestId: 50,
    }),
  );

  const second = propertyReducer(
    first,
    PropertyActions.detailRequested({
      id: 'p2',
      requestId: 51,
    }),
  );

  const stale = propertyReducer(
    second,
    PropertyActions.detailSucceeded({
      id: 'p1',
      requestId: 50,
      detail: p1Detail,
    }),
  );

  expect(stale).toBe(second);
  expect(stale.detail.selectedId).toBe('p2');
  expect(stale.detail.item).toBeNull();
  expect(stale.detail.status.kind).toBe('loading');
});
~~~

### 26.3. Response detail đúng lượt chứa dữ liệu đầy đủ

~~~ts
it('detailSucceeded giữ selectedId và clone amenities', () => {
  const started = propertyReducer(
    listReady(),
    PropertyActions.detailRequested({
      id: 'p1',
      requestId: 55,
    }),
  );

  const ready = propertyReducer(
    started,
    PropertyActions.detailSucceeded({
      id: 'p1',
      requestId: 55,
      detail: p1Detail,
    }),
  );

  expect(ready.detail.item).toEqual(p1Detail);
  expect(ready.detail.item).not.toBe(p1Detail);
  expect(ready.detail.item?.amenities)
    .not.toBe(p1Detail.amenities);
  expect(ready.detail.status).toEqual({
    kind: 'ready',
    requestId: 55,
  });
  expect(ready.list).toBe(started.list);
});
~~~

### 26.4. Response có id không khớp payload bị từ chối

~~~ts
it('detail.id không đúng action.id là no-op', () => {
  const started = propertyReducer(
    initialProperties(),
    PropertyActions.detailRequested({
      id: 'p1',
      requestId: 55,
    }),
  );

  const next = propertyReducer(
    started,
    PropertyActions.detailSucceeded({
      id: 'p1',
      requestId: 55,
      detail: {
        ...p1Detail,
        id: 'p2',
      },
    }),
  );

  expect(next).toBe(started);
});
~~~

### 26.5. Detail failure và Retry

~~~ts
it('detail error không phá list; request mới có thể retry', () => {
  const list = listReady([p1]);

  const first = propertyReducer(
    list,
    PropertyActions.detailRequested({
      id: 'p1',
      requestId: 10,
    }),
  );

  const error = propertyReducer(
    first,
    PropertyActions.detailFailed({
      id: 'p1',
      requestId: 10,
      message: 'Không tải được chi tiết.',
    }),
  );

  expect(error.detail.status.kind).toBe('error');
  expect(error.list).toBe(list.list);

  const retry = propertyReducer(
    error,
    PropertyActions.detailRequested({
      id: 'p1',
      requestId: 11,
    }),
  );

  expect(retry.detail.status).toEqual({
    kind: 'loading',
    requestId: 11,
  });
  expect(retry.detail.item).toBeNull();
});
~~~

### 26.6. Đóng detail reset state nhưng giữ favorites

~~~ts
it('detailClosed xóa selected/detail và giữ list', () => {
  const before = detailReady();

  const closed = propertyReducer(
    before,
    PropertyActions.detailClosed(),
  );

  expect(closed.detail).toEqual(initialDetail());
  expect(closed.list).toBe(before.list);
  expect(closed.favorites).toBe(before.favorites);
});
~~~

### 26.7. Favorite toggle ở list cập nhật cả hai ViewModels

~~~ts
it('favoriteToggled đổi IDs mà không clone resource data', () => {
  const before = detailReady();
  const listRef = before.list;
  const detailRef = before.detail;

  const favorite = propertyReducer(
    before,
    PropertyActions.favoriteToggled({ id: 'p1' }),
  );

  expect(favorite.favorites).toEqual(['p1']);
  expect(favorite.favorites).not.toBe(before.favorites);
  expect(favorite.list).toBe(listRef);
  expect(favorite.detail).toBe(detailRef);

  const removed = propertyReducer(
    favorite,
    PropertyActions.favoriteToggled({ id: 'p1' }),
  );

  expect(removed.favorites).toEqual([]);
});
~~~

### 26.8. Favorite ID lạ là no-op

~~~ts
it('favoriteToggled ID không thấy trong list/detail', () => {
  const before = listReady([p1]);

  const after = propertyReducer(
    before,
    PropertyActions.favoriteToggled({
      id: 'not-loaded',
    }),
  );

  expect(after).toBe(before);
});
~~~

## 27. Unit test selector: projector và derived ViewModel

Selectors không thực hiện side effect. Test projector khi muốn xác minh phép tính từ các input slices:

~~~ts
// data/property.selectors.spec.ts
import { selectDetailVm, selectListVm } from './property.selectors';
import { initialDetail, initialList } from './property.reducer';

it('list VM gắn favorite đúng ID', () => {
  const list = {
    ...initialList(),
    items: [p1, p2],
    total: 17,
    status: {
      kind: 'ready' as const,
      requestId: 1,
    },
  };

  const vm = selectListVm.projector(list, ['p1']);

  expect(vm.rows.map(row => ({
    id: row.id,
    favorite: row.favorite,
  }))).toEqual([
    { id: 'p1', favorite: true },
    { id: 'p2', favorite: false },
  ]);

  expect(vm.canPrevious).toBeFalse();
  expect(vm.canNext).toBeTrue();
  expect(list.items).toEqual([p1, p2]);
});
~~~

### 27.1. Kiểm tra page 2/total 17 không còn Next

~~~ts
it('last page không cho chuyển tiếp', () => {
  const list = {
    ...initialList(),
    query: {
      ...defaultQuery,
      page: 2,
    },
    total: 17,
    status: {
      kind: 'ready' as const,
      requestId: 2,
    },
  };

  const vm = selectListVm.projector(list, []);

  expect(vm.canPrevious).toBeTrue();
  expect(vm.canNext).toBeFalse();
});
~~~

### 27.2. Empty ready không phải error

~~~ts
it('list VM giữ status ready khi danh sách rỗng', () => {
  const list = {
    ...initialList(),
    status: {
      kind: 'ready' as const,
      requestId: 3,
    },
    total: 0,
    items: [],
  };

  const vm = selectListVm.projector(list, []);

  expect(vm.status.kind).toBe('ready');
  expect(vm.rows).toEqual([]);
  expect(vm.canNext).toBeFalse();
});
~~~

### 27.3. Detail VM tính favorite từ một nguồn chung

~~~ts
it('detail VM không lưu bản sao favorite trong detail', () => {
  const detail = {
    ...initialDetail(),
    selectedId: 'p1',
    item: p1Detail,
    status: {
      kind: 'ready' as const,
      requestId: 9,
    },
  };

  expect(selectDetailVm.projector(detail, []).favorite)
    .toBeFalse();

  expect(selectDetailVm.projector(
    detail,
    ['p1'],
  ).favorite).toBeTrue();
});
~~~

### 27.4. Test memoization đúng tầng

`projector` test phép tính. Nếu muốn kiểm tra memoization, gọi selector bằng **root state** có feature `properties` và kiểm tra reference khi inputs không đổi; đừng đo số lần Angular render bằng số lần projector được gọi.

### 27.5. Khi ViewModel lớn, tránh tạo object vô cớ

Nếu projector map tất cả rows khi **bất kỳ field trong list slice** đổi, có thể tạo mảng mới dù chỉ status đổi. Với danh sách lớn, tách selectors nhỏ hơn: `selectListItems`, `selectFavoriteIds`, `selectRows`, `selectListStatus`, rồi ghép `selectListVm`. Bài chọn một projector dễ học; tối ưu sau khi đo bằng profiler.


## 28. Test Effects: điều khiển Actions và HTTP một cách độc lập

Reducer unit test chỉ chứng minh action outcome cũ được bỏ; để kiểm tra **khi một action mới đến, HTTP cũ bị unsubscribe**, ta cần test Effect riêng.

Có thể dùng `provideMockActions` cùng `Subject<Action>`, gọi trực tiếp output Observable của Effects và quan sát `HttpTestingController`. Cách này cô lập logic RxJS mà không cần dựng Store hoặc Router.

~~~ts
// data/property.effects.spec.ts
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  TestBed,
  fakeAsync,
  tick,
} from '@angular/core/testing';
import { provideMockActions } from '@ngrx/effects/testing';
import { Action } from '@ngrx/store';
import {
  Subject,
} from 'rxjs';

import { PropertyActions } from './property.actions';
import { PropertyEffects } from './property.effects';

function setupEffects() {
  const actions$ = new Subject<Action>();

  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideMockActions(() => actions$),
      PropertyEffects,
    ],
  });

  return {
    actions$,
    effects: TestBed.inject(PropertyEffects),
    http: TestBed.inject(HttpTestingController),
  };
}

function expectListGet(
  http: HttpTestingController,
  term: string,
  page = 1,
) {
  return http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/properties' &&
    req.params.get('q') === term &&
    req.params.get('page') === String(page) &&
    req.params.get('pageSize') === '10',
  );
}
~~~

### 28.1. Tại sao `provideMockActions` không phải MockStore?

`provideMockActions` cung cấp **Actions stream** giả cho Effect. Effect vẫn chạy operator thật và gọi `PropertiesApi`/`HttpClient`. Ta đang test RxJS concurrency, không test reducer. `provideMockStore` là công cụ khác, giả state/selectors cho component hoặc Effects cần đọc Store.

### 28.2. Test typed request chờ đúng 250 ms

~~~ts
it('typed đợi 250 ms rồi mới tạo GET', fakeAsync(() => {
  const { actions$, effects, http } = setupEffects();
  const output: Action[] = [];

  const subscription = effects.loadList$.subscribe(
    action => output.push(action),
  );

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 7,
    reason: 'typed',
  }));

  tick(249);

  http.expectNone(req =>
    req.url === '/api/properties',
  );

  expect(output).toEqual([]);

  tick(1);

  const pending = expectListGet(http, 'studio');

  expect(output.map(action => action.type)).toEqual([
    PropertyActions.listFetching.type,
  ]);

  pending.flush({
    items: [p1],
    total: 1,
  });

  expect(output.map(action => action.type)).toEqual([
    PropertyActions.listFetching.type,
    PropertyActions.listSucceeded.type,
  ]);

  expect(output[1]).toEqual(
    PropertyActions.listSucceeded({
      requestId: 7,
      result: {
        items: [p1],
        total: 1,
      },
    }),
  );

  http.verify();
  subscription.unsubscribe();
}));
~~~

**Điểm quan trọng:** `http.expectNone` trước 250 ms xác minh chưa gửi GET; `expectListGet` sau 250 ms xác minh request được tạo đúng lúc. Đây là test chính sách debounce bằng đồng hồ giả, không phải phép đo latency mạng thực tế.

### 28.3. Test B hủy GET A ngay khi user gõ

~~~ts
it('typed B hủy GET A trước khi timer B kết thúc', fakeAsync(() => {
  const { actions$, effects, http } = setupEffects();
  const output: Action[] = [];

  const subscription = effects.loadList$.subscribe(
    action => output.push(action),
  );

  // Refresh A tạo HTTP ngay.
  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 10,
    reason: 'refresh',
  }));

  const requestA = expectListGet(http, 'studio');

  expect(requestA.cancelled).toBeFalse();

  // Input B phải đến Effect ngay để cancel A.
  actions$.next(PropertyActions.listRequested({
    query: loftQuery,
    requestId: 11,
    reason: 'typed',
  }));

  expect(requestA.cancelled).toBeTrue();

  // Chưa có GET B trong thời gian debounce.
  http.expectNone(req =>
    req.url === '/api/properties',
  );

  tick(249);
  http.expectNone(req =>
    req.url === '/api/properties',
  );

  tick(1);

  const requestB = expectListGet(http, 'loft');

  requestB.flush({
    items: [p2],
    total: 1,
  });

  expect(output.filter(action =>
    action.type === PropertyActions.listSucceeded.type,
  )).toEqual([
    PropertyActions.listSucceeded({
      requestId: 11,
      result: {
        items: [p2],
        total: 1,
      },
    }),
  ]);

  http.verify({ ignoreCancelled: true });
  subscription.unsubscribe();
}));
~~~

Nếu đặt debounce trước `switchMap`, `requestA.cancelled` vẫn false ngay khi B được phát; test này sẽ thất bại đúng nguyên nhân.

### 28.4. Test hai typed inputs liên tiếp chưa tạo GET A

~~~ts
it('typed mới hủy timer của typed cũ', fakeAsync(() => {
  const { actions$, effects, http } = setupEffects();

  const subscription = effects.loadList$.subscribe();

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 1,
    reason: 'typed',
  }));

  tick(150);

  actions$.next(PropertyActions.listRequested({
    query: loftQuery,
    requestId: 2,
    reason: 'typed',
  }));

  tick(100);

  // Tổng từ A đã 250ms, B mới 100ms.
  http.expectNone(req =>
    req.url === '/api/properties',
  );

  tick(150);

  expectListGet(http, 'loft').flush({
    items: [],
    total: 0,
  });

  http.expectNone(req =>
    req.url === '/api/properties' &&
    req.params.get('q') === 'studio',
  );

  http.verify();
  subscription.unsubscribe();
}));
~~~

### 28.5. Test Refresh cùng query gửi GET ngay

~~~ts
it('Refresh cùng query vẫn có request mới', () => {
  const { actions$, effects, http } = setupEffects();
  const output: Action[] = [];

  const subscription = effects.loadList$.subscribe(
    action => output.push(action),
  );

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 7,
    reason: 'refresh',
  }));

  expectListGet(http, 'studio').flush({
    items: [p1],
    total: 1,
  });

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 8,
    reason: 'refresh',
  }));

  expectListGet(http, 'studio').flush({
    items: [p2],
    total: 1,
  });

  const successes = output.filter(action =>
    action.type === PropertyActions.listSucceeded.type,
  );

  expect(successes.length).toBe(2);
  expect(successes).toEqual([
    PropertyActions.listSucceeded({
      requestId: 7,
      result: {
        items: [p1],
        total: 1,
      },
    }),
    PropertyActions.listSucceeded({
      requestId: 8,
      result: {
        items: [p2],
        total: 1,
      },
    }),
  ]);

  http.verify();
  subscription.unsubscribe();
});
~~~

### 28.6. Test listCleared hủy request pending

~~~ts
it('listCleared unsubscribe GET đang chờ', () => {
  const { actions$, effects, http } = setupEffects();

  const subscription = effects.loadList$.subscribe();

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 5,
    reason: 'refresh',
  }));

  const request = expectListGet(http, 'studio');

  actions$.next(PropertyActions.listCleared());

  expect(request.cancelled).toBeTrue();

  http.verify({ ignoreCancelled: true });
  subscription.unsubscribe();
});
~~~

### 28.7. Test clear trong lúc typed timer chưa hết

~~~ts
it('listCleared hủy timer, không gửi HTTP', fakeAsync(() => {
  const { actions$, effects, http } = setupEffects();

  const subscription = effects.loadList$.subscribe();

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 5,
    reason: 'typed',
  }));

  tick(100);
  actions$.next(PropertyActions.listCleared());

  tick(1000);

  http.expectNone(req =>
    req.url === '/api/properties',
  );

  http.verify();
  subscription.unsubscribe();
}));
~~~

### 28.8. Test lỗi rồi thử lại vẫn xử lý được

~~~ts
it('HTTP 503 -> failed, request tiếp theo -> success', () => {
  const { actions$, effects, http } = setupEffects();
  const output: Action[] = [];

  const subscription = effects.loadList$.subscribe(
    action => output.push(action),
  );

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 10,
    reason: 'refresh',
  }));

  expectListGet(http, 'studio').flush(
    'Unavailable',
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  expect(output.some(action =>
    action.type === PropertyActions.listFailed.type,
  )).toBeTrue();

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 11,
    reason: 'refresh',
  }));

  expectListGet(http, 'studio').flush({
    items: [],
    total: 0,
  });

  expect(output.some(action =>
    action.type === PropertyActions.listSucceeded.type,
  )).toBeTrue();

  http.verify();
  subscription.unsubscribe();
});
~~~

`catchError` nằm trong từng HTTP inner giúp Effect tiếp tục nhận input sau một request lỗi. Kết quả `[]` của lượt sau là thành công, không nên được ghi thành failure.

## 29. Effect tests: detail latest-only và độc lập với list

### 29.1. Detail p1 bị unsubscribe khi p2 bắt đầu

~~~ts
it('mở p2 hủy HTTP detail p1', () => {
  const { actions$, effects, http } = setupEffects();
  const output: Action[] = [];

  const subscription = effects.loadDetail$.subscribe(
    action => output.push(action),
  );

  actions$.next(PropertyActions.detailRequested({
    id: 'p1',
    requestId: 20,
  }));

  const requestP1 = http.expectOne(
    '/api/properties/p1',
  );

  actions$.next(PropertyActions.detailRequested({
    id: 'p2',
    requestId: 21,
  }));

  expect(requestP1.cancelled).toBeTrue();

  const requestP2 = http.expectOne(
    '/api/properties/p2',
  );

  const detailP2: PropertyDetail = {
    ...p2,
    description: 'Căn hộ có hai phòng ngủ.',
    amenities: ['Thang máy'],
  };

  requestP2.flush(detailP2);

  expect(output).toEqual([
    PropertyActions.detailSucceeded({
      id: 'p2',
      requestId: 21,
      detail: detailP2,
    }),
  ]);

  http.verify({ ignoreCancelled: true });
  subscription.unsubscribe();
});
~~~

### 29.2. Đóng detail hủy HTTP đang pending

~~~ts
it('detailClosed unsubscribe detail GET', () => {
  const { actions$, effects, http } = setupEffects();

  const subscription = effects.loadDetail$.subscribe();

  actions$.next(PropertyActions.detailRequested({
    id: 'p1',
    requestId: 20,
  }));

  const pending = http.expectOne(
    '/api/properties/p1',
  );

  actions$.next(PropertyActions.detailClosed());

  expect(pending.cancelled).toBeTrue();

  http.verify({ ignoreCancelled: true });
  subscription.unsubscribe();
});
~~~

### 29.3. Hai Effects phải chạy độc lập

~~~ts
it('detail p1→p2 không hủy list pending', () => {
  const { actions$, effects, http } = setupEffects();
  const listOutput: Action[] = [];
  const detailOutput: Action[] = [];

  const listSub = effects.loadList$.subscribe(
    action => listOutput.push(action),
  );

  const detailSub = effects.loadDetail$.subscribe(
    action => detailOutput.push(action),
  );

  actions$.next(PropertyActions.listRequested({
    query: studioQuery,
    requestId: 11,
    reason: 'refresh',
  }));

  const pendingList = expectListGet(http, 'studio');

  actions$.next(PropertyActions.detailRequested({
    id: 'p1',
    requestId: 12,
  }));

  const pendingP1 = http.expectOne(
    '/api/properties/p1',
  );

  actions$.next(PropertyActions.detailRequested({
    id: 'p2',
    requestId: 13,
  }));

  expect(pendingP1.cancelled).toBeTrue();
  expect(pendingList.cancelled).toBeFalse();

  const pendingP2 = http.expectOne(
    '/api/properties/p2',
  );

  // Hai resources có thể hoàn tất theo thứ tự khác nhau.
  pendingList.flush({
    items: [p1],
    total: 1,
  });

  pendingP2.flush({
    ...p2,
    description: 'Mô tả chi tiết.',
    amenities: [],
  });

  expect(listOutput.some(action =>
    action.type === PropertyActions.listSucceeded.type,
  )).toBeTrue();

  expect(detailOutput).toEqual([
    PropertyActions.detailSucceeded({
      id: 'p2',
      requestId: 13,
      detail: {
        ...p2,
        description: 'Mô tả chi tiết.',
        amenities: [],
      },
    }),
  ]);

  http.verify({ ignoreCancelled: true });
  listSub.unsubscribe();
  detailSub.unsubscribe();
});
~~~

### 29.4. Detail HTTP error không giết Effect

~~~ts
it('detail 404 rồi retry cùng ID có thể thành công', () => {
  const { actions$, effects, http } = setupEffects();
  const output: Action[] = [];

  const subscription = effects.loadDetail$.subscribe(
    action => output.push(action),
  );

  actions$.next(PropertyActions.detailRequested({
    id: 'p1',
    requestId: 1,
  }));

  http.expectOne('/api/properties/p1').flush(
    'Not Found',
    {
      status: 404,
      statusText: 'Not Found',
    },
  );

  expect(output[0]).toEqual(
    PropertyActions.detailFailed({
      id: 'p1',
      requestId: 1,
      message: 'Không tải được chi tiết.',
    }),
  );

  actions$.next(PropertyActions.detailRequested({
    id: 'p1',
    requestId: 2,
  }));

  http.expectOne('/api/properties/p1')
    .flush(p1Detail);

  expect(output[1]).toEqual(
    PropertyActions.detailSucceeded({
      id: 'p1',
      requestId: 2,
      detail: p1Detail,
    }),
  );

  http.verify();
  subscription.unsubscribe();
});
~~~

### 29.5. Những gì Effect tests chưa chứng minh

Các tests trên chứng minh operator và HTTP phía client. Chúng **không** chứng minh reducer đã commit state, component đã render DOM hoặc backend đã dừng GET khi client unsubscribe. Các lớp này có tests riêng; với bug end-to-end, giữ một integration test chạy cả Store và Effects để kết nối.


## 30. Integration test: action → Effect → HTTP → reducer → selector

Các unit tests ở trên kiểm tra đúng từng tầng. Một integration test nhỏ giúp xác minh các tầng đã được **wiring đúng với NgRx Store thật**, không bị thiếu provider hoặc đăng ký Effect trùng.

~~~ts
// data/property.integration.spec.ts
import {
  provideHttpClient,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  provideEffects,
} from '@ngrx/effects';
import {
  provideState,
  provideStore,
} from '@ngrx/store';

import { PropertyEffects } from './property.effects';
import { PropertyFacade } from './property.facade';
import { propertyFeature } from './property.selectors';

it('Facade request -> Effect GET -> Store -> listVm', () => {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore(),
      provideState(propertyFeature),
      provideEffects(PropertyEffects),
      PropertyFacade,
    ],
  });

  const facade = TestBed.inject(PropertyFacade);
  const http = TestBed.inject(HttpTestingController);

  expect(facade.listVm().status.kind).toBe('idle');

  // Refresh chủ động tạo request ngay, không debounce.
  facade.refreshList();

  expect(facade.listVm().status.kind).toBe('loading');

  http.expectOne(req =>
    req.url === '/api/properties' &&
    req.params.get('q') === '' &&
    req.params.get('page') === '1' &&
    req.params.get('pageSize') === '10',
  ).flush({
    items: [p1],
    total: 1,
  });

  const vm = facade.listVm();

  expect(vm.status.kind).toBe('ready');
  expect(vm.rows.map(row => row.id)).toEqual(['p1']);
  expect(vm.total).toBe(1);
  expect(vm.rows[0].favorite).toBeFalse();

  facade.toggleFavorite('p1');

  expect(facade.listVm().rows[0].favorite).toBeTrue();
  http.expectNone(req => req.url === '/api/properties');

  http.verify();
});
~~~

### 30.1. Dữ kiện test và imports

`p1` là fixture đã định nghĩa ở mục 23. Khi tách các `.spec.ts` thành files riêng, đặt `p1/p2/studioQuery/loftQuery/p1Detail` trong **một helper fixture module** rồi import vào từng test; không import trực tiếp file `.spec.ts` khác vì file đó có thể đăng ký tests khi được import. Các đoạn trong bài được trình bày nối tiếp để tập trung vào code chủ đề, không phải một bản sao directory đã build.

### 30.2. Tại sao cần test exact HTTP count?

Nếu `PropertyEffects` bị provide trùng ở root và route, một command có thể tạo hai GET. `http.expectOne` sẽ phát hiện nhiều requests cùng matcher thay vì chỉ assert state cuối, vốn có thể trông đúng dù Effect chạy đôi.

### 30.3. Test không có HTTP khi toggle favorite

Favorite lab là state cục bộ. `facade.toggleFavorite('p1')` phải đổi ViewModel dựa trên `favorites` nhưng không tự gửi API. `http.expectNone` bảo vệ chính sách này. Khi bổ sung lưu favorites qua backend, cập nhật contract/test có chủ đích.

### 30.4. Khi test bị ảnh hưởng bởi lịch khởi tạo Effects

Bản mẫu giả định NgRx `provideEffects` đã được khởi tạo bởi TestBed environment providers khi dispatch. Nếu dự án dùng setup runner/NgRx version khác, đồng bộ khởi tạo Effects theo tài liệu phiên bản đang dùng; **không sửa bằng cách thêm `setTimeout` tùy tiện**. Unit test Effect ở mục 28 là điểm cô lập giúp biết lỗi là wiring hay logic.

## 31. Test component OnPush và router navigation

Một reducer/Effect test thành công chưa chứng minh user nhìn thấy UI đúng. Ta thêm test ở tầng DOM/Router để bảo vệ phần tích hợp Angular.

### 31.1. Kiểm tra màn list sau initial HTTP

~~~ts
// pages/property-list.component.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import {
  provideState,
  provideStore,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import {
  PropertyListComponent,
} from './property-list.component';
import { PropertyFacade } from '../data/property.facade';
import { PropertyEffects } from '../data/property.effects';
import { propertyFeature } from '../data/property.selectors';

it('list OnPush hiển thị dữ liệu sau GET', async () => {
  TestBed.configureTestingModule({
    imports: [PropertyListComponent],
    providers: [
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideStore(),
      provideState(propertyFeature),
      provideEffects(PropertyEffects),
      PropertyFacade,
    ],
  });

  const fixture = TestBed.createComponent(
    PropertyListComponent,
  );

  const http = TestBed.inject(HttpTestingController);

  // Khởi tạo component và ngOnInit -> loadInitial().
  fixture.detectChanges();

  http.expectOne(req =>
    req.url === '/api/properties' &&
    req.params.get('page') === '1',
  ).flush({
    items: [p1],
    total: 1,
  });

  await fixture.whenStable();

  const root = fixture.nativeElement as HTMLElement;

  expect(root.textContent)
    .toContain('Studio gần công viên');

  expect(root.textContent)
    .toContain('1 kết quả');

  http.verify();
  fixture.destroy();
});
~~~

### 31.2. `whenStable` và `detectChanges` không đồng nghĩa

`fixture.detectChanges()` khởi tạo view/`ngOnInit` và ép một vòng change detection; `await fixture.whenStable()` đợi các công việc Angular đang theo dõi hoàn tất. Với OnPush và Signals, test nên phân biệt **đọc state mới đồng bộ** với **DOM đã render**. Khi dùng HTTP test, phải `flush` pending request trước khi chờ ổn định nếu sự ổn định phụ thuộc request đó.

### 31.3. Router test cần quan sát `paramMap`, không chỉ tạo component

Một flow kiểm thử Router chuyên sâu bằng `RouterTestingHarness` hoặc `Router` thật:

1. Cấu hình `provideRouter(propertyRoutes)`, root Store, HTTP testing.
2. Navigate tới `/properties/p1`; bắt GET `/api/properties/p1`.
3. Khi p1 còn pending, navigate tới `/properties/p2`.
4. Assert p1 request `cancelled===true` và có GET p2.
5. Flush p2; assert DOM là tiêu đề p2, không còn p1.
6. Rời route chi tiết; kiểm tra action `detailClosed` đã reset detail (qua selector) và GET pending bị hủy nếu có.

### 31.4. Khi router tái sử dụng component

Test điều hướng p1→p2 phải chạy trên Router thật vì `RouteReuseStrategy` có thể giữ component và không gọi lại constructor/`ngOnInit`. Component của lab subscribe `ActivatedRoute.paramMap`, vì vậy vẫn bắt được ID mới và gọi `facade.openDetail` đúng lúc.

### 31.5. Cẩn thận về owner khi test

Trong cấu hình route thật, `PropertyFacade` nằm ở parent route injector, không phải TestBed root. Nếu test lấy `TestBed.inject(PropertyFacade)` trong khi facade chỉ được cung cấp ở route, bạn có thể gặp `NullInjectorError` hoặc vô tình tạo instance khác nếu provide thêm ở root. Lấy đúng injector theo scope hoặc kiểm thử qua DOM/Router.

## 32. Các lỗi thường gặp trong bài thực hành danh sách–chi tiết

| Anti-pattern | Triệu chứng | Cách tổ chức lại |
| --- | --- | --- |
| Component gọi `http.get().subscribe()` | Request race, teardown khó | Action → Effect → reducer |
| List và detail dùng một `switchMap` global | Mở detail hủy list | Hai Effects theo resource |
| `mergeMap` cho mọi search GET | GET A về sau B ghi đè | `switchMap` latest-only |
| `debounceTime` trước outer `switchMap` khi cần hủy ngay | A vẫn chạy trong 250 ms | Dispatch raw intent, timer trong inner |
| `distinctUntilChanged` trên mọi requests | Refresh cùng query bị bỏ | Reason/event + requestId |
| Đổi term và page bằng hai actions | GET query mới với page cũ | Query snapshot reset page=1 atomically |
| Dùng một `loading` cho list/detail | Spinner sai resource | Status riêng list/detail |
| Kết quả `[]` được coi là error | “Không có kết quả” sai | Ready empty khác HTTP error |
| `catchError` ở outer Effect, trả `EMPTY` | Lỗi đầu làm Effect chết | Catch trong HTTP inner |
| Không guard requestId | Stale action ghi đè mới | Reducer match active request |
| Chỉ guard ở reducer, không cancel HTTP | Request cũ vẫn tốn tài nguyên | `switchMap` và notifier clear/close |
| Close detail chỉ reset Store | HTTP vẫn chạy sau khi đóng | `takeUntil(detailClosed)` |
| Detail giữ p1 khi URL đã là p2 | Stale UI hiển thị sai | Reset item=null khi request mới |
| List success tự sửa detail | Hai resources phụ thuộc ngầm | Reducer chỉ sửa đúng slice |
| Có `favorite` trong từng row và một favorites store | Hai nguồn sự thật | Selector tính favorite flag |
| NgRx selector gọi API hoặc dispatch | Side effect không thuần | Effects/facade xử lý |
| Action creator trong template | Component biết chi tiết NgRx quá mức | Facade command methods |
| NgRx Store state bị mutate | Memoization/UI sai | Immutable updates |
| Cùng Effect được provide ở hai scopes | Hai HTTP mỗi dispatch | Một owner cho Effects |
| Root facade nhưng feature route-scoped | State ngoài route khó quản | Căn chỉnh DI scope |
| Dùng `TestBed.inject` cho route provider local | Lấy sai instance | Inject từ route/fixture đúng scope |
| Test Effect chỉ assert state cuối | Không phát hiện cancel/request thừa | HttpTestingController |
| Test selector bằng HTTP | Khó cô lập lỗi | Test projector thuần |
| Test reducer qua MockStore | MockStore không chạy reducer thật | Gọi reducer trực tiếp |
| Dùng `async/await` trộn `fakeAsync` tùy ý | Timer/microtask khó kiểm soát | Chọn một chiến lược |
| Client unsubscribe được coi là server rollback | Hiểu sai việc ghi | Backend versions/idempotency |
| Tất cả entities để trong một array query | Cache nhiều query khó nhất quán | Normalized cache khi cần |
| Dùng list total để tính next cho cursor API | Sai phân trang | Cursor/hasNext model khác |

### 32.1. “Test xanh giả” điển hình

~~~ts
// Không đủ:
expect(store.selectSignal(selectListVm)().rows)
  .toEqual([{ /* ... */ }]);
~~~

Ngay cả khi Effect gửi **hai HTTP** và chỉ kết quả cuối cùng đúng, assertion này vẫn có thể pass. Thêm `http.expectOne`/`expectNone`, kiểm tra `TestRequest.cancelled`, request ID và trạng thái giữa các bước.

### 32.2. Đừng tối ưu trước khi xác minh đúng

Một projector tạo array mới khi favorites đổi có thể ổn với danh sách 10 items. Chỉ tách entity cache, memoize theo ID hoặc sử dụng virtual scrolling khi có đo lường chứng minh vấn đề. Phần quan trọng trước tiên là **data owner và concurrency semantics đúng**.

## 33. Khi mở rộng sang mutation và cache dùng chung

Bài chính có GET list/detail và favorite cục bộ. Khi thêm API sửa dữ liệu, cần trả lời thêm câu hỏi về concurrency của writes.

### 33.1. Ví dụ nút “Cập nhật giá thuê”

Nếu có `PATCH /api/properties/p1`:

- Action `priceUpdateRequested` phải có `id`, `operationId`, payload và có thể `expectedRevision`.
- Effect không tự dùng `switchMap` latest-only nếu việc hủy một PATCH cũ không rollback server.
- Với một form submit, `exhaustMap` có thể chặn submit lặp trong lúc pending.
- Với nhiều IDs, có thể cần keyed concurrency: cùng ID single-flight, khác ID xử lý song song.
- Reducer chỉ áp dụng `priceUpdateSucceeded` nếu operation/version còn hợp lệ.
- Sau success, cần quyết định update detail, list summary và cache query nào.

### 33.2. RequestId cho GET không giải quyết xung đột GET–PATCH

~~~text
t0 GET list bắt đầu: server snapshot giá p1 = 8.500.000
t1 PATCH p1 thành công: giá p1 = 9.000.000
t2 GET list từ t0 trả về, requestId vẫn là current list request
t3 Nếu reducer replace list, p1 lại hiện 8.500.000
~~~

Để giải quyết cần server revision/ETag, invalidation/refetch, revision-aware merge hoặc business policy khác. `switchMap` và `requestId` chỉ bảo vệ **request thay thế trong cùng stream**, không tự giải quyết freshness giữa nhiều loại operation.

### 33.3. Khi nào dùng NgRx Entity?

Khi nhiều list queries, chi tiết và mutation cùng tham chiếu các bất động sản, cân nhắc normalized entity dictionary:

~~~ts
interface EntityCache {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, PropertySummary>>;
}
~~~

Các query results giữ **ID sets** theo query key, entity dictionary giữ bản ghi theo ID/version. Khi title hoặc giá đổi, selectors list/detail có thể đọc cùng entity. Tuy nhiên kiến trúc này cần policy về cache key, TTL, pagination, eviction, invalidation và phiên user; không biến `setAll` của một page thành việc xóa toàn bộ entity cache vô ý.

### 33.4. Khi nào SignalStore/ComponentStore hợp hơn?

- **ComponentStore**: phù hợp state và effects cục bộ cho một component/feature nhỏ, khi không cần action history global.
- **SignalStore**: phù hợp model Signals với methods/`rxMethod`, DI lifecycle và tính dẫn xuất cục bộ.
- **NgRx Store + Effects**: phù hợp nhiều consumers, action timeline, reducer thuần và chính sách chia sẻ rõ.

Không có công cụ nào tự giải quyết cancellation/versioning nếu người viết chọn sai resource owner hoặc operator. Dùng công cụ phù hợp phạm vi chia sẻ và mức phức tạp thật.

## 34. Checklist review kiến trúc danh sách–chi tiết

1. **Danh sách và chi tiết có state/status độc lập không?**
2. **Có một feature owner và DI scope rõ ràng không?**
3. **Actions có tên theo ý định/kết quả, không dùng action quá tổng quát không?**
4. **Query snapshot bao gồm term/city/page/pageSize không?**
5. **Đổi term/city có reset page=1 trong một request action không?**
6. **Refresh cùng query có request ID mới và không bị dedupe không?**
7. **Text input mới có đến Effect ngay để hủy GET trước không?**
8. **Debounce nằm trong outer `switchMap` khi yêu cầu hủy ngay không?**
9. **Trang trước/sau có validate range và 1-based semantics không?**
10. **GET list và detail có Effects riêng không?**
11. **Effect list có catch HTTP error trong inner không?**
12. **Detail Effect có latest-only theo route ID không?**
13. **List cleared/detail closed có hủy timer/HTTP pending không?**
14. **Reducer chỉ nhận success/failure đúng active requestId không?**
15. **Detail outcome có kiểm tra cả id và requestId không?**
16. **List ready empty được phân biệt error không?**
17. **Khi đổi detail ID, item cũ có được ẩn/reset đúng không?**
18. **Actions/reducer có bất biến, không mutate old state không?**
19. **Những slices không liên quan có giữ reference không?**
20. **Favorites có một source of truth và được derive trong selector không?**
21. **Selectors có thuần và memoized đúng input không?**
22. **Components có tránh subscribe HTTP và tránh giữ state bản sao không?**
23. **Route paramMap có bắt được điều hướng p1→p2 trên component được reuse không?**
24. **FormControl valueChanges có `takeUntilDestroyed` không?**
25. **Feature/Effects có được provide đúng một lần không?**
26. **Có test reducer initial/unknown/no-op không?**
27. **Có test stale list success/failure không?**
28. **Có test stale detail success/ID mismatch không?**
29. **Có test selector favorite và canNext/Prev không?**
30. **Có test `HttpTestingController` request count và cancelled không?**
31. **Có test error→retry mà không recreate Effects không?**
32. **Có test list pending không bị hủy khi detail đổi ID không?**
33. **Có ít nhất một Store+Effect integration test và một DOM test không?**
34. **Có phân biệt client unsubscribe với backend rollback không?**
35. **Nếu có mutations, entity revisions/caches/invalidation có policy không?**
36. **Có tránh log PII/token/raw payload trong action DevTools không?**
37. **Có xác minh phiên bản Angular/NgRx trước build/QA không?**

### 34.1. Test matrix tối thiểu

| Test | Tầng | Assertion cốt lõi |
| --- | --- | --- |
| Initial | Reducer | List/detail idle, favorites [] |
| ListRequested typed | Reducer | debouncing đúng ID |
| ListFetching | Reducer | loading đúng ID; ID sai no-op |
| ListSucceeded | Reducer | items/total/ready, immutable |
| Empty success | Reducer | ready + [] |
| ListFailed | Reducer | error, không nhầm rỗng |
| Stale list outcome | Reducer | same state reference |
| Detail p1→p2 | Reducer | p1 success bỏ, selected p2 |
| Favorite | Reducer | chỉ favorites đổi |
| Last page | Selector | canNext=false |
| Detail favorite | Selector | derived boolean đúng |
| Timer 249/250ms | Effect | trước timer không GET, sau có GET |
| Raw B khi A pending | Effect/HTTP | A.cancelled=true ngay |
| Refresh giống query | Effect/HTTP | hai GET qua hai commands |
| listCleared | Effect/HTTP | hủy timer và pending GET |
| detailClosed | Effect/HTTP | pending detail cancelled |
| List + detail đồng thời | Effect/HTTP | detail cancel không đụng list |
| HTTP 503 → retry | Effect/HTTP | failure rồi success |
| Wiring action→VM | Integration | API response vào Store selector |
| OnPush list | DOM | giá trị được hiển thị |
| Router p1→p2 | Router | mới nhất thắng, không stale DOM |


## 35. Bài tập thực hành có dữ kiện cụ thể

Mỗi bài tập dưới đây có thể làm độc lập hoặc ghép vào feature `properties` ở phần trước. Dùng đúng dữ kiện đã công bố:

~~~text
p1:
  title: Studio gần công viên
  city: Hà Nội
  monthlyRentVnd: 8.500.000

p2:
  title: Căn hộ hai phòng ngủ
  city: Đà Nẵng
  monthlyRentVnd: 13.000.000

List query:
  term: studio
  city: null
  page: 1
  pageSize: 10

API list:
  items: [p1]
  total: 17
~~~

Giá trị `total=17` nghĩa server có 17 bản ghi **phù hợp query**, nhưng response hiện tại chỉ có một dòng minh họa; đây là payload test để làm rõ paginator, không phải khẳng định trang production luôn đủ 10 items. Không lấy số lượng trong `items` thay cho `total`.

### Bài 1 — Vẽ lại data flow

Vẽ sơ đồ từ một lần user gõ `studio` đến card p1 xuất hiện, ghi rõ nơi tạo request ID, action nào reducer nhận trước HTTP và action nào chứa kết quả. Phân biệt 3 khối: **UI intent**, **async work** và **derived ViewModel**.

### Bài 2 — Chọn state layout

Thiết kế `PropertiesState` chứa `list`, `detail`, `favorites`. Giải thích vì sao không dùng `status` duy nhất và vì sao không lưu `row.favorite` làm writable state.

### Bài 3 — Action taxonomy

Đặt tên actions cho: mở trang danh sách, gõ từ khóa, chuyển page, Refresh, kết quả GET, lỗi GET, mở p1, chuyển sang p2, đóng detail, toggle favorite. Actions nào cần `requestId`? Actions nào chỉ sửa state đồng bộ?

### Bài 4 — Reset page khi filter thay đổi

Cho query hiện hành `{term:'studio',city:null,page:3,pageSize:10}`. User đổi city sang `'Hà Nội'`. Tạo **một** action `listRequested` với query snapshot đúng và giải thích vì sao không dispatch term/city/page thành ba actions riêng.

### Bài 5 — Refresh cùng query

User đang xem `term='studio'` ở page 1, bấm Refresh hai lần liên tiếp. Viết expected action sequence và hai request IDs. Vì sao không dùng `distinctUntilChanged` trên query object để bỏ lần thứ hai?

### Bài 6 — Debounce hủy ngay

GET A đang pending, user gõ B. Viết một Effect pipeline dùng outer `switchMap` và inner `timer(250)`. So sánh với `debounceTime(250)` đặt trước `switchMap` bằng timeline.

### Bài 7 — `listFetching`

Reducer nhận `listRequested(reason='typed',requestId=12)` rồi `listFetching(requestId=12)`. Expected status từng bước là gì? Nếu `listFetching(requestId=11)` đến muộn thì sao?

### Bài 8 — Thành công rỗng

GET list request 12 trả `{items:[],total:0}`. Expected `list.status.kind` là gì? Template phải khác gì so với HTTP 503?

### Bài 9 — Stale success

User phát A(id=10) rồi B(id=11), sau đó `listSucceeded(id=10)` được dispatch muộn. Viết reducer unit test chứng minh next state **cùng reference** với state đang chờ B.

### Bài 10 — Chuyển trang

Cho page=1, pageSize=10, total=17, status ready. User bấm Next. Facade nên dispatch query nào? Sau GET trang 2 thành công, `canNext` bằng gì?

### Bài 11 — Query trong API

Viết `PropertiesApi.getList` với `HttpParams` gồm q, page và pageSize, city tùy chọn. Nếu code gọi `params.set('city', city)` nhưng không gán, lỗi gì sẽ xuất hiện?

### Bài 12 — List và detail đồng thời

GET list A còn pending, user mở detail p1 rồi p2. Cần những subscriptions nào còn sống, cái nào bị hủy? Viết test với `HttpTestingController` chứng minh list A vẫn pending.

### Bài 13 — Detail stale ID

`detailRequested(p1,id=21)` rồi `detailRequested(p2,id=22)`. Một action `detailSucceeded(p1,id=21)` tới. Test reducer giữ `selectedId=p2`, `item=null` và status loading 22.

### Bài 14 — Detail closed

User đang chờ GET p1 rồi điều hướng về list. Action nào dùng để vừa reset detail state vừa báo Effect unsubscribe? Vì sao chỉ reducer reset là chưa đủ để tiết kiệm HTTP?

### Bài 15 — Lỗi rồi retry

Detail GET trả 404. User bấm Retry cùng ID p1. Thiết kế actions và expected status; chứng minh Effect còn tiếp nhận request mới sau lỗi.

### Bài 16 — Favorite shared

p1 xuất hiện trong list và detail. User bấm yêu thích ở list, sau đó mở detail. Đề xuất selector để detail tự hiển thị favorite true mà không lưu thêm một boolean trong detail.

### Bài 17 — Structural sharing

Bắt đầu với `listReady([p1,p2])`, dispatch `favoriteToggled(p1)`. Viết assertions cho root, list, detail và favorites references. Nhánh nào phải đổi, nhánh nào phải giữ?

### Bài 18 — Memoization

`selectListVm` nhận `list` và `favorites`. Khi detail state đổi nhưng hai inputs kia giữ reference, tại sao projector có thể không chạy lại? Tại sao điều đó không tự chứng minh DOM không render?

### Bài 19 — Store.selectSignal

Viết một Angular component chỉ đọc `selectListVm` bằng `selectSignal` và gọi facade khi user click. Giải thích vì sao không gọi `vm.set(...)`.

### Bài 20 — Router reuse

Điều hướng `/properties/p1 → /properties/p2` nhưng Angular reuse component. Vì sao chỉ đọc `route.snapshot.paramMap` trong `ngOnInit` có thể không đủ? Sửa bằng `paramMap` Observable.

### Bài 21 — Input subscriptions

Component có hai dòng `this.term.valueChanges.subscribe(...)` giống nhau. Hậu quả với action count và HTTP ra sao? Tại sao `switchMap` có thể che dấu lỗi bằng việc hủy request đầu?

### Bài 22 — Missing Effect provider

Reducer unit tests pass, nhưng user bấm Refresh không có network request. Nêu thứ tự kiểm tra root `provideStore`, feature `provideState`, `provideEffects`, action dispatch và API service.

### Bài 23 — Duplicate Effect provider

Một feature cung cấp `provideEffects(PropertyEffects)` ở cả root và route. Tại sao test chỉ assert state cuối chưa đủ? Test `expectOne`/Network quan sát gì?

### Bài 24 — Cursor pagination

Backend đổi sang `{items,nextCursor}`, không trả `total` hoặc `page`. Chỉ ra model, query action, reducer, selector và paginator cần đổi như thế nào.

### Bài 25 — PATCH trong lúc GET pending

GET list chứa giá p1 cũ, PATCH giá p1 mới thành công rồi GET cũ mới trả về. Vì sao `requestId` có thể vẫn đúng nhưng data bị ghi lùi? Đề xuất version/ETag hoặc reconciliation.

### Bài 26 — Favorite persistence

Nâng `favoriteToggled` từ local state lên lưu ở server. Bạn sẽ thêm những actions/effects/state nào để tránh double click tạo trạng thái UI và server không nhất quán?

### Bài 27 — Error placement

Một Effect dùng `switchMap(api.get)` rồi `catchError(() => EMPTY)` ở ngoài cùng. Sau lỗi đầu, Refresh không chạy nữa. Giải thích nguyên nhân và sửa để tiếp tục nghe actions.

### Bài 28 — So sánh lựa chọn kiến trúc

Với feature chỉ dùng trong một component, so sánh `ComponentStore` hoặc `SignalStore` với NgRx Store + Effects. Khi nào cần global action history, chia sẻ state qua routes hoặc reducer tests khiến NgRx Store phù hợp hơn?

### Bài 29 — Tạo test matrix

Đề xuất tối thiểu 12 tests chia ba tầng reducer/selector/Effect: phải có case A bị cancel, B được apply, detail độc lập với list, error retry và refresh cùng query.

### Bài 30 — Tự thiết kế một phiên bản tối ưu

Giả sử tổng số kết quả 50.000, mỗi page 50 items và danh sách được cache theo query. Thiết kế thêm `queryKey`, in-flight deduplication, TTL, cache invalidation và entity dictionary. Những điều này thay đổi sơ đồ owner và tests ra sao? Không cần viết toàn bộ code; trình bày contract cùng bảng state transitions.

## 36. Gợi ý tự đối chiếu

<details>
<summary>Xem gợi ý sau khi tự giải</summary>

1. FormControl/Router → Facade → request action → reducer loading/debouncing → Effect HTTP → outcome action → reducer ready/error → selector → `selectSignal`/DOM.
2. List và detail có request lifetimes độc lập; favorites là ID set chung. Không lưu duplicate favorite booleans.
3. List/detail requested và succeeded/failed có requestId. Favorite toggled và clear/close là command đồng bộ (vẫn có thể làm Effect hủy).
4. `{term:'studio',city:'Hà Nội',page:1,pageSize:10}` trong một `listRequested`, reason filter. Hai actions riêng có thể gửi query trung gian sai trang.
5. Hai `listRequested` cùng query nhưng requestId khác; Refresh là event mới, không phải state change cần dedup.
6. `actions$.pipe(ofType(listRequested),switchMap(a => timer(250).pipe(switchMap(()=>api.getList(a.query)))))`, với branch immediate cho Refresh. Outer switchMap nhận B ngay để hủy A.
7. `debouncing(12) → loading(12)`; fetching(11) no-op, phải giữ reference.
8. Ready + [], total=0, thông báo không có kết quả. HTTP 503 -> error với Retry.
9. Khi B đang debouncing/loading 11, success 10 return same state; không cập nhật items.
10. Query page=2, same term/city/pageSize; với total=17,pageSize=10, `canNext=false`.
11. `HttpParams` bất biến; quên gán làm thiếu city trên request.
12. List A vẫn pending; detail p1 bị cancel khi p2 tới; detail p2 pending/ready riêng.
13. Response p1/21 không khớp selected p2/22, reducer return same state.
14. `detailClosed` reset detail, `takeUntil(ofType(detailClosed))` trong Effect unsubscribe GET pending.
15. `detailFailed(p1,id1)` -> error, `detailRequested(p1,id2)` -> loading, outcome success id2 -> ready. Catch lỗi trong inner.
16. `selectDetailVm = createSelector(selectDetail,selectFavorites,...)`, derive favorite từ item.id.
17. Root và favorites đổi reference; list/detail giữ reference. Value favorites thêm p1 hoặc xóa nếu đã có.
18. Memoization dựa input references; Angular rendering còn phụ thuộc scheduler, template bindings và các Signals khác.
19. `vm = store.selectSignal(selectListVm)` chỉ đọc; commands qua facade dispatch actions.
20. `ActivatedRoute.paramMap.pipe(map(...),distinctUntilChanged(),takeUntilDestroyed())` vẫn phát khi URL param đổi trên component reused.
21. Một input tạo hai actions; nếu cả hai cùng latest-only, request đầu có thể bị hủy ngay, nhưng network/trace vẫn có việc thừa.
22. Kiểm tra đăng ký root Store, feature name/reducer, Effects scope, action creator/type, API HttpClient và request URL.
23. Hai Effect instances có thể gửi hai GET cho một action; `expectOne` báo nhiều matches, state cuối vẫn có thể đúng do reducer guard.
24. Query dùng cursor, response lưu nextCursor, selector canNext dựa sự tồn tại cursor; không tính `page*pageSize<total`.
25. RequestId không phân biệt entity revision giữa GET và PATCH; dùng server revision/ETag, invalidate/re-fetch hoặc revision-aware merge.
26. Các actions requested/succeeded/failed, pending/error theo ID, chống duplicate click trước HTTP, server idempotency và rollback/reconcile policy.
27. Outer catch trả EMPTY có thể complete toàn Effect; catch HTTP inner rồi phát failed action để outer tiếp tục nghe requests.
28. ComponentStore/SignalStore có thể đơn giản cho local owner; NgRx Store hỗ trợ action timeline/reducer tests và chia sẻ qua nhiều consumers, với chi phí tổ chức thêm.
29. Ít nhất initial, list typed/fetching/success/failed/stale, detail stale, favorite, selector page/favorite, Effect cancel/timer/refresh/error, độc lập list/detail.
30. Query cache theo normalized key có TTL/invalidation; entity dictionary giữ phiên bản, query cache giữ IDs; test cache hit/miss, stale, eviction, pagination và mutating entities.

</details>

### 36.1. Cách tự đánh giá trước khi xem gợi ý

Với mỗi bài, viết rõ:

- **Given:** state trước, query, ID và request pending.
- **When:** action hoặc event nào được phát.
- **Then:** state sau, HTTP subscriptions, DOM output.
- **Invariant:** nhánh nào giữ reference, outcome nào bị bỏ.
- **Giới hạn:** việc nào test hiện tại không chứng minh (backend rollback, router behavior, version conflict).

Không cần mở app hoàn chỉnh cho mọi câu hỏi. Dùng unit test thuần cho reducer/selector, HTTP testing cho Effects và Router/TestBed khi cần kiểm tra DOM hoặc DI scope.

## 37. Tài liệu tham khảo và phạm vi phiên bản

- [NgRx Store: Actions](https://ngrx.io/guide/store/actions): `createActionGroup`, `props`, event naming.
- [NgRx Store: Reducers](https://ngrx.io/guide/store/reducers): `createReducer`, `on`, immutable updates.
- [NgRx Store: Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization, ViewModel composition.
- [NgRx Store: Testing](https://ngrx.io/guide/store/testing): reducer/selector tests và MockStore khác nhau.
- [NgRx Effects](https://ngrx.io/guide/effects): `Actions`, `ofType`, effects và async outcomes.
- [NgRx API: createFeature](https://ngrx.io/api/store/createFeature): feature selectors và registration.
- [Angular Reactive Forms](https://angular.dev/guide/forms/reactive-forms): `FormControl.valueChanges`.
- [Angular Router](https://angular.dev/guide/routing): params, navigation, route-scoped providers.
- [Angular Signals](https://angular.dev/guide/signals): Signal reads, computed và change detection.
- [Angular RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `takeUntilDestroyed`, `toSignal`.
- [Angular HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và request cancellation.
- [RxJS API](https://rxjs.dev/api): `switchMap`, `timer`, `concat`, `catchError` và `takeUntil`.

**Giới hạn áp dụng:** Code dùng API từ Angular standalone hiện đại và NgRx có `createActionGroup`, `createFeature`, `provideState`, `provideEffects`, `selectSignal`. Các snippet cần ghép các imports/handlers theo hướng dẫn ở các mục có chú thích “nối tiếp”. Fixtures trong tests nên được trích ra module shared khi tách nhiều file. Hãy đối chiếu **major version thực tế** và compiler/test runner của dự án trước khi triển khai.

Ví dụ chỉ có GET list/detail và favorite cục bộ. Chính sách mutation, server authentication/authorization, entity revision, persistence, SSR, refresh cache xuyên phiên và routing guard phải được xây thêm nếu ứng dụng thực tế yêu cầu. Bài thực hành **chưa chạy build/test và chưa qua vòng Content QA/refactor chuyên môn**; đó là việc của giai đoạn kiểm tra tiếp theo.

## 38. Tổng kết

- **Chia state theo resource và vòng đời**: list, detail, favorites có trách nhiệm và tần suất cập nhật khác nhau.
- **Component phát command, Effect làm HTTP, reducer thuần quản state, selector dẫn xuất UI**. Mỗi tầng có thể test riêng.
- **Request action là event; query là state**. Refresh cùng query phải tạo một request mới, không bị dedup tùy tiện.
- **Dùng query snapshot nguyên tử** khi đổi term/city/page; reset trang về 1 đúng lúc.
- **Đặt `switchMap` ở ranh giới đúng**: typed input mới đến phải unsubscribe GET cũ ngay, timer ở bên trong cho debounce HTTP mới.
- **Tách hai Effects cho list/detail** để điều hướng chi tiết không hủy list và thay query list không hủy detail.
- **Reducer kiểm tra requestId trước khi commit**; detail kiểm tra cả selected ID và request ID.
- **Phân biệt debouncing, loading, ready, error và ready rỗng**. Không biến lỗi mạng thành mảng rỗng thành công.
- **Selectors không phải writable state**. `favorite` của mỗi row/detail được dẫn xuất từ danh sách favorites chung.
- **Cấu hình provider nhất quán**: root Store và feature Store/Effects/facade route-scoped theo một owner rõ.
- **Dùng `takeUntilDestroyed` cho input/router subscriptions**; dùng actions clear/close để hủy HTTP của feature khi cần.
- **Kiểm thử đúng tầng**: reducer references/invariants, selector projector, Effect HTTP count/cancellation, integration Store và DOM/Router.
- **Không nhầm client cancel với backend rollback**. Writes yêu cầu concurrency/version/idempotency policy riêng.
- **Không cache/nghiệp vụ vượt quá contract**. Total/page và entity cache chỉ đúng khi API và lifetime đã được định nghĩa rõ.

Một luồng reactive bền vững cho danh sách–chi tiết không phải chỉ là có `switchMap` hoặc một Store lớn. Nó là **sự phân chia đúng quyền sở hữu**: ai phát intent, ai quản lý công việc bất đồng bộ, kết quả nào còn quyền ghi state, dữ liệu nào được dẫn xuất và subscription nào được dọn. Khi các ranh giới này được thể hiện bằng actions, reducers, selectors, effects và các bài kiểm thử tương ứng, người học có thể mở rộng feature mà vẫn kiểm soát được tính nhất quán và khả năng chẩn đoán của ứng dụng Angular.
