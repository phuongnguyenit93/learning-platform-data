# Giữ cấu trúc action phù hợp theo dõi và báo cáo lỗi

Một người dùng mở trang đơn hàng, chuyển bộ lọc từ **đang xử lý** sang **đã giao**, sau đó gặp HTTP 500 và nhấn **Thử lại**. Nếu ứng dụng NgRx chỉ có các action như **SetLoading**, **SetData** và **SetError**, ta biết một số field đã thay đổi nhưng khó trả lời: *Lỗi thuộc yêu cầu nào? Ai bắt đầu yêu cầu? Có phải kết quả của bộ lọc cũ? Đây là lỗi từ API hay lỗi nhập liệu? Có nên thông báo cho người dùng hay gửi cảnh báo vận hành? Sau khi retry, lỗi trước có bị ghi đè không?*

Ngược lại, nếu action mang nguyên **HttpErrorResponse**, stack trace, URL đầy đủ, token hoặc toàn bộ payload của đơn hàng vào hệ thống log, khả năng truy vết tăng bề ngoài nhưng kéo theo nguy cơ **rò dữ liệu, action khó serialize và báo lỗi trùng lặp**.

Bài học **“Giữ cấu trúc action phù hợp theo dõi và báo cáo lỗi”** thuộc chương **Action và reducer** của module **ANGULAR_REACTIVE_PROGRAMMING**. Trong Angular, **Signals** biểu diễn trạng thái UI, **RxJS** điều phối sự kiện và công việc bất đồng bộ, còn **NgRx** cung cấp luồng action/reducer/selector/effect có thể quan sát và kiểm thử. Ta sẽ thiết kế một **hợp đồng action phục vụ cả state transition lẫn diagnostics**, nhưng không biến Store thành kho log hay để reducer thực hiện tác vụ báo lỗi.

Sau bài, bạn có thể:

1. Đặt tên action theo **nguồn phát và ý nghĩa sự kiện**, phân biệt **ý định**, **kết quả**, **thông báo lỗi** và **thao tác người dùng**.
2. Chọn payload đủ dùng cho reducer và truy vết, gồm **requestId**, **query key**, **nguyên nhân**, **thời điểm** và **mã lỗi an toàn**.
3. Thiết kế **lỗi có cấu trúc** thay vì lưu raw exception hoặc biến tất cả lỗi thành một chuỗi tùy ý.
4. Giữ reducer **thuần, bất biến và idempotent với outcome trễ**; không cho response cũ làm bẩn state hiện hành.
5. Gắn action với Effect HTTP, retry, cancel và phân biệt **cancellation** với **failure**.
6. Xây pipeline **telemetry không dispatch** để đếm lỗi mà không nhân đôi action hay ghi lộ thông tin.
7. Kiểm thử **timeline action**, reducer, selector, HTTP, telemetry, retry và reset theo session.
8. Có quy tắc **versioning, schema và chuẩn hóa báo cáo lỗi** khi nhiều feature cùng phát action.

## 1. Tư duy nền tảng: action là bản ghi sự kiện, không phải lệnh sửa field

Trong NgRx, một action tối thiểu có **type** duy nhất và có thể có **payload**. Action thường đại diện một trong hai ý nghĩa:

- **Intent / yêu cầu**: người dùng hoặc hệ thống đề nghị bắt đầu một công việc, ví dụ **[Orders Page] Load Requested**.
- **Outcome / sự kiện kết quả**: API đã hoàn thành hoặc thất bại, ví dụ **[Orders API] Load Succeeded** và **[Orders API] Load Failed**.

Reducer nhận **state hiện tại + action** và tạo **state mới**. Effect lắng nghe action để thực hiện HTTP/side effect rồi phát outcome action. Một màn hình đọc thông tin bằng selector hoặc Store Signal, không cần biết logic HTTP cụ thể.

~~~text
User/Router
   |
   v
[Orders Page] Load Requested
   |                  |
   |                  v
   |             OrdersEffects -> HttpClient
   |                  |
   |                  +---> [Orders API] Load Succeeded
   |                  |
   |                  +---> [Orders API] Load Failed
   v                  |
OrdersReducer <--------+
   |
   v
Orders feature state
   |
   +-- selectors / Store.selectSignal -> Angular component
   |
   +-- telemetry Effect -> log metadata an toàn
~~~

Action **không nên** là bản mô tả chi tiết implementation như **SetOrdersLoadingTrue** nếu điều người dùng thực sự làm là **Load Requested**. Các hành động “SetData”, “SetError” thường làm mất ngữ cảnh và cho phép bất kỳ component nào phát outcome tùy ý.

**Tuy nhiên, không phải mọi action phải được lưu vĩnh viễn.** NgRx Actions stream là luồng sự kiện tại runtime; Store giữ state hiện tại. DevTools có thể lưu lịch sử một phần khi được bật, nhưng **Store/DevTools không phải event store, không phải audit log tuân thủ pháp lý**.

## 2. Cấu trúc action nào giúp điều tra lỗi nhanh?

Mỗi action phải trả lời những câu hỏi tối thiểu, tùy loại:

| Câu hỏi khi điều tra | Nơi biểu đạt | Ví dụ |
| --- | --- | --- |
| **Sự kiện gì đã xảy ra?** | Action type | [Orders API] Load Failed |
| **Ai có trách nhiệm phát?** | Source trong type | Orders Page, Orders API |
| **Lượt yêu cầu nào?** | requestId / trace | req-42 |
| **Yêu cầu dữ liệu nào?** | queryKey / entity key | ["open",1] |
| **Vì sao bắt đầu?** | trigger | route, user, retry, refresh |
| **Khi nào bắt đầu/kết thúc?** | startedAtMs, receivedAtMs hoặc elapsedMs | 1200 ms |
| **Kết quả là loại gì?** | outcome action và error code | success, SERVER, RATE_LIMITED |
| **Có thể thử lại không?** | retryable hoặc policy | true với một số GET lỗi |
| **UI nên hiện gì?** | safe userMessage / selector | Không tải được đơn hàng |
| **Có được phép ghi state không?** | Reducer so key + requestId | false nếu lượt cũ |
| **Có cần báo cáo vận hành?** | Telemetry policy, không phải raw error | một sự cố 5xx |
| **Dữ liệu nào không được log?** | Allowlist metadata | không log order DTO, auth token |

Một outcome nên **giữ requestId của yêu cầu sinh ra nó**, thay vì phát ID mới khi API trả về. Nếu request A bị thay bởi B, ta vẫn xác định được outcome của A là lỗi/hồi đáp cũ.

### 2.1. Tách ba loại danh tính

~~~text
Feature/action source:
  [Orders Page] / [Orders API]

Query key:
  ["open", 1]      - tập dữ liệu được hỏi

RequestId:
  req-12           - lượt tải cụ thể của tập dữ liệu

Server traceId (nếu có):
  opaque-id        - mã theo dõi phía backend
~~~

**Query key** không đồng nghĩa **requestId**: retry cùng query phải có requestId mới. **RequestId** do client đặt cũng không tự thay thế request/correlation ID mà backend cấp. Server trace ID là giá trị từ một hệ thống khác; nếu đưa vào telemetry phải kiểm soát nguồn và giới hạn độ dài/nội dung.

### 2.2. Không coi mọi metadata là payload bắt buộc

Một action đồng bộ như **[Orders Page] View Mode Changed** có thể chỉ cần **viewMode**. Không ép nó mang requestId hay startedAtMs vì không có HTTP nào để theo dõi.

Một action HTTP như **Load Failed** nên mang đủ thông tin để xác định **key + requestId + loại lỗi**. Chỉ thêm metadata nếu câu hỏi điều tra hoặc business logic có thể sử dụng nó.

**Nguyên tắc:** đủ thông tin để phân biệt sự kiện, nhưng không tràn payload hoặc làm lộ dữ liệu.

## 3. Đặt tên action theo source và một ngôn ngữ sự kiện nhất quán

NgRx **createActionGroup** giúp đặt tên theo một **source** rõ và tạo action creators có type ổn định.

~~~typescript
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

export const OrdersPageActions = createActionGroup({
  source: 'Orders Page',
  events: {
    'View Mode Changed': props<{
      mode: 'table' | 'cards';
    }>(),
    'Selection Cleared': emptyProps(),
  },
});
~~~

Từ đó có:

~~~typescript
OrdersPageActions.viewModeChanged({ mode: 'cards' });
// type: '[Orders Page] View Mode Changed'

OrdersPageActions.selectionCleared();
// type: '[Orders Page] Selection Cleared'
~~~

**Source** cần gắn với nơi sở hữu ý định/outcome, không phải tên component đổi theo mỗi refactor:

- **[Orders Page]**: người dùng thay bộ lọc, nhấn retry.
- **[Orders API]**: công việc tải dữ liệu trả thành công/thất bại.
- **[Session]**: kết thúc phiên, làm sạch dữ liệu thuộc phiên.
- **[Orders Realtime]**: backend push thông tin cập nhật qua stream, nếu feature có loại nguồn này.

### 3.1. Những cặp tên tốt và tên khó truy vết

| Tên khó hiểu | Tên nên cân nhắc | Vì sao |
| --- | --- | --- |
| SetLoading | [Orders Page] Load Requested | Biết ngữ cảnh bắt đầu tải |
| SetData | [Orders API] Load Succeeded | Biết kết quả là từ API |
| SetError | [Orders API] Load Failed | Dễ phân loại failure |
| FetchOrders2 | [Orders Page] Refresh Requested | Diễn đạt ý định chứ không đếm code path |
| SomeError | [Checkout API] Payment Failed | Biết loại lỗi nghiệp vụ |
| UpdateGlobalState | [Cart] Item Added | Truy vết thay đổi domain |
| ButtonClicked | [Orders Page] Retry Clicked | Giữ ý nghĩa nghiệp vụ hơn tên sự kiện DOM |
| Done | [Orders API] Load Succeeded | Không nhầm thành hoàn tất bất kỳ thao tác nào |

Một số codebase chọn tên *events ở thì quá khứ* như **Search Submitted** hoặc *commands ở dạng requested* như **Load Requested**. Quan trọng là **nhất quán và phản ánh đúng thời điểm**: yêu cầu không phải thành công, teardown không phải thành công, người dùng nhấn nút không phải server đã xác nhận.

### 3.2. Một câu chuyện lỗi qua action timeline

~~~text
[Orders Page] Load Requested   queryKey=["open",1] requestId=req-17
[Orders Page] Load Requested   queryKey=["shipped",1] requestId=req-18
[Orders API]  Load Failed      queryKey=["shipped",1] requestId=req-18 code=SERVER
[Orders Page] Load Requested   queryKey=["shipped",1] requestId=req-19 trigger=retry
[Orders API]  Load Succeeded   queryKey=["shipped",1] requestId=req-19
~~~

Ta có thể kể lại câu chuyện mà không cần payload raw của đơn hàng hay thông tin khách hàng. Nếu xuất hiện **Load Succeeded(req-17)** sau req-18, reducer phải biết đây là outcome stale và từ chối cập nhật.

## 4. Payload theo nguyên tắc: đủ để diễn giải, nhưng an toàn và serializable

Một action tốt phải đi qua reducer và các công cụ debug mà không biến payload thành một exception object khó dự đoán.

**Nên:**

- Các giá trị thuần JSON như string, number, boolean, null, array, plain object.
- Enum/union hữu hạn như **trigger**, **error.code**, **status**.
- ID request được sinh trong một boundary rõ, có miền duy nhất trong phạm vi yêu cầu.
- Key truy vấn chuẩn hóa, chỉ gồm những chiều thực sự quyết định dữ liệu.
- Dữ liệu thành công hợp lệ cần cho Store, với quyền truy cập hợp lý.

**Tránh:**

- **HttpErrorResponse** trực tiếp trong action: chứa nhiều metadata/đối tượng có thể không serializable, thông điệp lỗi raw, URL và chi tiết nhạy cảm.
- **Error instance**, Subject, Observable, Promise, Date instance, DOM event, File object hoặc HttpRequest trong payload Store nếu không có chính sách chuyển đổi.
- Token, password, cookie, thông tin thanh toán, raw customer object trong **telemetry**.
- Hàm callback trong action để reducer gọi.
- Tự gắn timestamp bằng Date.now() trong reducer; điều đó phá tính thuần.

**Phân biệt:** Thành công của GET có thể cần **orders** trong outcome action để reducer lưu vào state. Điều đó không đồng nghĩa được phép **log toàn bộ action** ra hệ thống monitoring. Telemetry chỉ trích xuất trường metadata từ allowlist.

### 4.1. Ví dụ số lượng dữ liệu

Giả sử response chứa **300 đơn**, mỗi DTO trung bình **800 byte** (số giả định): payload dữ liệu có thể khoảng **240 KB**. Nếu gửi nguyên action success cho ba nơi (DevTools, error reporter, analytics), dung lượng xử lý có thể nhân lên mà không thêm giá trị chẩn đoán.

Một bản ghi telemetry thành công thông thường chỉ cần:

~~~text
actionType="[Orders API] Load Succeeded"
requestId="req-18"
queryClass="orders-list"
resultCount=300
durationMs=420
outcome="success"
~~~

**Dữ liệu 300 đơn vẫn có thể nằm trong action để reducer cập nhật Store**. Phần monitoring không cần sao chép chúng, đặc biệt khi chứa dữ liệu cá nhân.

## 5. Bài toán xuyên suốt: danh sách đơn hàng có lọc, retry và lỗi

Ta xây một feature **Orders** với hợp đồng:

- URL hoặc UI chọn **status** = all / open / shipped và **page** ≥ 1.
- Mỗi lần tải tạo **requestId mới** và trigger **route/user/retry/refresh**.
- GET mới thay GET trước vì màn hình chỉ hiển thị **một truy vấn hiện hành**.
- Reducer nhận outcome chỉ khi **requestId và queryKey** khớp lượt đang tải.
- Khi server lỗi, Store lưu **mã lỗi an toàn và thông điệp UI**, không giữ raw exception.
- Một telemetry Effect ghi **outcome, lỗi, thời lượng** nhưng không log DTO đơn hàng hoặc token.
- **Reset** sau logout xóa data; nếu cần hủy HTTP đang chờ, Effect phải phối hợp.
- Test có thể tái hiện timeline và lỗi mà không gọi backend thật.

### 5.1. Kiểu dữ liệu domain và truy vấn

~~~typescript
// orders.models.ts
export type OrderStatusFilter = 'all' | 'open' | 'shipped';

export type OrderQuery = {
  status: OrderStatusFilter;
  page: number;
};

export type OrderSummary = {
  id: string;
  status: 'open' | 'shipped';
  totalCents: number;
};

export type OrdersResponse = {
  items: readonly OrderSummary[];
  total: number;
};

export function normalizeOrderQuery(query: OrderQuery): OrderQuery {
  return {
    status: query.status,
    page:
      Number.isInteger(query.page) && query.page >= 1
        ? query.page
        : 1,
  };
}

export function orderQueryKey(query: OrderQuery): string {
  const q = normalizeOrderQuery(query);

  return JSON.stringify([q.status, q.page]);
}
~~~

Cùng filter nhưng khác page là **hai query khác nhau**. Nếu API còn dùng **pageSize, sort, tenant, locale**, các chiều ảnh hưởng response cũng phải thuộc key hoặc cache scope. Không dùng **order ID** và **customer name** làm telemetry query key nếu không cần.

### 5.2. Trace context cho một logical load

~~~typescript
// request-trace.ts
export type LoadTrigger =
  | 'route'
  | 'user'
  | 'retry'
  | 'refresh';

export type RequestTrace = {
  requestId: string;
  queryKey: string;
  trigger: LoadTrigger;
  startedAtMs: number;
};
~~~

**RequestTrace** là một plain object được phát tại thời điểm *yêu cầu bắt đầu*, không được reducer tự tạo. Với một retry thủ công, **queryKey có thể giữ nguyên** nhưng requestId phải đổi. Với tự động retry trong HTTP pipeline, một logical load có thể có nhiều network attempts; trường **attempt** cần bổ sung riêng nếu cần theo dõi từng lần thử.

### 5.3. Lỗi an toàn, có cấu trúc

~~~typescript
// request-error.ts
export type RequestErrorCode =
  | 'NETWORK'
  | 'UNAUTHORIZED'
  | 'FORBIDDEN'
  | 'NOT_FOUND'
  | 'VALIDATION'
  | 'CONFLICT'
  | 'RATE_LIMITED'
  | 'SERVER'
  | 'UNKNOWN';

export type SafeRequestError = {
  code: RequestErrorCode;
  httpStatus: number | null;
  retryable: boolean;
  userMessage: string;
};
~~~

**SafeRequestError** là dữ liệu *đã được chuẩn hóa*, không chứa raw stack, URL có query, token hoặc payload response. **retryable** là gợi ý UI/điều phối, không phải khẳng định mọi retry đều an toàn: chỉ retry tự động khi **operation có semantics phù hợp**, có backoff và giới hạn số lượt.

## 6. Action contract: giữ nguồn, ý định và kết quả tách bạch

Ta dùng **hai action groups** để phân biệt thao tác người dùng và outcome từ API.

~~~typescript
// orders.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import type {
  OrderQuery,
  OrdersResponse,
} from './orders.models';
import type { RequestTrace } from './request-trace';
import type { SafeRequestError } from './request-error';

export const OrdersPageActions = createActionGroup({
  source: 'Orders Page',
  events: {
    'Load Requested': props<{
      query: OrderQuery;
      trace: RequestTrace;
    }>(),
    'Reset': emptyProps(),
  },
});

export const OrdersApiActions = createActionGroup({
  source: 'Orders API',
  events: {
    'Load Succeeded': props<{
      trace: RequestTrace;
      response: OrdersResponse;
      receivedAtMs: number;
      durationMs: number;
    }>(),
    'Load Failed': props<{
      trace: RequestTrace;
      error: SafeRequestError;
      durationMs: number;
    }>(),
  },
});
~~~

Ví dụ action type hiển thị trong NgRx DevTools:

~~~typescript
OrdersPageActions.loadRequested({
  query: { status: 'open', page: 1 },
  trace: {
    requestId: 'req-42',
    queryKey: '["open",1]',
    trigger: 'user',
    startedAtMs: 1000,
  },
});
// type: '[Orders Page] Load Requested'

OrdersApiActions.loadFailed({
  trace: {
    requestId: 'req-42',
    queryKey: '["open",1]',
    trigger: 'user',
    startedAtMs: 1000,
  },
  error: {
    code: 'SERVER',
    httpStatus: 500,
    retryable: true,
    userMessage: 'Không tải được danh sách đơn hàng.',
  },
  durationMs: 430,
});
// type: '[Orders API] Load Failed'
~~~

**Lợi ích:** action success/failed mang **cùng trace từ request**, nên reducer và telemetry có thể nối hai đầu của một lượt tải. Không để API Effect tự phát một requestId mới ở thời điểm response về.

### Vì sao Reset là một action riêng?

**[Orders Page] Reset** biểu thị owner yêu cầu xóa trạng thái feature, ví dụ khi kết thúc phiên. Reset không phải **Load Failed** và không nên sinh thông báo lỗi. Nếu reset phải đi cùng sự kiện logout toàn ứng dụng, có thể thay event source thành **[Session] Logged Out** và để feature reducers/effects cùng phản ứng theo một hợp đồng thống nhất.

**Đừng viết action DebugErrorReported mỗi khi telemetry thành công** nếu không có state nghiệp vụ cần thay đổi; sẽ làm timeline dày lên và có nguy cơ tạo vòng lặp quan sát.


## 7. Reducer: bảo vệ timeline và quyền ghi state

Một lỗi khó điều tra là **response cũ thay thế state mới**. Hợp đồng action phải đi kèm reducer kiểm tra **requestId và queryKey**. Reducer phải phân biệt **idle**, **loading**, **success** và **error**, thay vì một số boolean rời.

### 7.1. State union cho một truy vấn đơn hàng hiện hành

~~~typescript
// orders.state.ts
import type {
  OrderQuery,
  OrderSummary,
} from './orders.models';
import type { RequestTrace } from './request-trace';
import type { SafeRequestError } from './request-error';

export type OrdersLoadState =
  | { status: 'idle' }
  | {
      status: 'loading';
      trace: RequestTrace;
    }
  | {
      status: 'success';
      trace: RequestTrace;
      items: readonly OrderSummary[];
      total: number;
      receivedAtMs: number;
    }
  | {
      status: 'error';
      trace: RequestTrace;
      error: SafeRequestError;
    };

export type OrdersFeatureState = {
  query: OrderQuery;
  load: OrdersLoadState;
};

export const initialOrdersState: OrdersFeatureState = {
  query: { status: 'all', page: 1 },
  load: { status: 'idle' },
};
~~~

**Success với items = []** là tải thành công nhưng rỗng. Lỗi API luôn gắn với **trace của request** gây ra nó; UI không được hiển thị error của query A sau khi đã chuyển sang query B.

### 7.2. Reducer thuần, không có side effect

~~~typescript
// orders.reducer.ts
import {
  createFeature,
  createReducer,
  on,
} from '@ngrx/store';

import {
  OrdersApiActions,
  OrdersPageActions,
} from './orders.actions';
import { initialOrdersState } from './orders.state';
import type { OrdersFeatureState } from './orders.state';
import {
  normalizeOrderQuery,
  orderQueryKey,
} from './orders.models';
import type { RequestTrace } from './request-trace';

function isCurrent(
  state: OrdersFeatureState,
  trace: RequestTrace,
): boolean {
  return (
    state.load.status === 'loading' &&
    state.load.trace.requestId === trace.requestId &&
    state.load.trace.queryKey === trace.queryKey
  );
}

export const ordersReducer = createReducer(
  initialOrdersState,

  on(OrdersPageActions.loadRequested, (
    state,
    { query, trace },
  ): OrdersFeatureState => {
    const normalized = normalizeOrderQuery(query);

    // Không nhận trace không thuộc query đang được yêu cầu.
    if (trace.queryKey !== orderQueryKey(normalized)) {
      return state;
    }

    return {
      ...state,
      query: normalized,
      load: {
        status: 'loading',
        trace,
      },
    };
  }),

  on(OrdersApiActions.loadSucceeded, (
    state,
    { trace, response, receivedAtMs },
  ): OrdersFeatureState => {
    if (!isCurrent(state, trace)) return state;

    return {
      ...state,
      load: {
        status: 'success',
        trace,
        items: [...response.items],
        total: response.total,
        receivedAtMs,
      },
    };
  }),

  on(OrdersApiActions.loadFailed, (
    state,
    { trace, error },
  ): OrdersFeatureState => {
    if (!isCurrent(state, trace)) return state;

    return {
      ...state,
      load: {
        status: 'error',
        trace,
        error,
      },
    };
  }),

  on(OrdersPageActions.reset, (): OrdersFeatureState => ({
    query: { ...initialOrdersState.query },
    load: { status: 'idle' },
  })),
);

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: ordersReducer,
});
~~~

**Các bất biến:**

1. **Load Requested** đặt loading cho đúng query, với trace do caller cấp.
2. **Load Succeeded/Failed** chỉ được nhận khi **cặp (requestId, queryKey)** khớp và status vẫn loading.
3. **Reset** xóa data/error và query hiện hành; outcome tới sau reset bị từ chối.
4. Array kết quả được copy để tránh chia sẻ reference có thể bị sửa từ bên ngoài.
5. Reducer **không gọi Date.now(), HttpClient, Router.navigate, console.error hoặc monitoring SDK**.

Một reducer trả lại **state cũ** cho outcome stale giúp tránh selector phát cập nhật thừa. Nếu cần **đếm stale outcomes**, làm ở nơi quan sát actions/effects, không thêm side effect vào reducer.

### 7.3. Dòng thời gian có race

~~~text
t=0    Load Requested A, req-11 -> loading A
t=50   Load Requested B, req-12 -> loading B
t=80   Load Succeeded B, req-12 -> success B
t=90   Load Failed A, req-11 -> ignored (state vẫn success B)
~~~

**Cùng query nhưng requestId khác** cũng phải bị từ chối nếu là lượt cũ. Outcome chỉ có data hoặc boolean thành công là không đủ để ra quyết định.

### 7.4. Anti-pattern: báo cáo lỗi bên trong reducer

~~~typescript
// SAI: reducer có side effect.
on(OrdersApiActions.loadFailed, (state, action) => {
  errorReporter.captureException(action.error);
  return { ...state };
});
~~~

Reducer có thể được chạy khi test, replay action hoặc debug. Nếu nó gọi reporter, cùng một action có thể tạo nhiều incident. **Báo cáo lỗi phải do một Effect/service instrumentation chịu trách nhiệm**.

## 8. Selectors: public read model an toàn cho UI

~~~typescript
// orders.selectors.ts
import { createSelector } from '@ngrx/store';
import { ordersFeature } from './orders.reducer';

export const selectOrdersView = createSelector(
  ordersFeature.selectQuery,
  ordersFeature.selectLoad,
  (query, load) => ({
    query,
    status: load.status,
    items:
      load.status === 'success'
        ? load.items
        : [],
    total:
      load.status === 'success'
        ? load.total
        : 0,
    error:
      load.status === 'error'
        ? load.error.userMessage
        : null,
    errorCode:
      load.status === 'error'
        ? load.error.code
        : null,
    canRetry:
      load.status === 'error'
        ? load.error.retryable
        : false,
  }),
);

export const selectCurrentRequestId = createSelector(
  ordersFeature.selectLoad,
  (load) =>
    load.status === 'idle'
      ? null
      : load.trace.requestId,
);

export const selectResultCount = createSelector(
  ordersFeature.selectLoad,
  (load) =>
    load.status === 'success'
      ? load.items.length
      : 0,
);
~~~

**UI không cần HttpErrorResponse gốc.** Nó chỉ cần một thông báo an toàn và trạng thái retry. Nếu muốn giữ dữ liệu khi refresh, thêm **refreshing + stale snapshot** vào union theo một chính sách rõ; không lấy kết quả A làm kết quả B chỉ vì muốn tránh spinner nhấp nháy.

## 9. Chuẩn hóa HTTP error ở data boundary

Một HTTP 500 có thể trả JSON bất kỳ hoặc HTML từ proxy. Đừng để exception raw và server body khó đoán tràn vào action.

~~~typescript
// normalize-request-error.ts
import { HttpErrorResponse } from '@angular/common/http';
import type { SafeRequestError } from './request-error';

export function normalizeRequestError(
  raw: unknown,
): SafeRequestError {
  if (!(raw instanceof HttpErrorResponse)) {
    return {
      code: 'UNKNOWN',
      httpStatus: null,
      retryable: false,
      userMessage: 'Đã xảy ra lỗi khi tải dữ liệu.',
    };
  }

  if (raw.status === 0) {
    return {
      code: 'NETWORK',
      httpStatus: null,
      retryable: true,
      userMessage: 'Không thể kết nối. Hãy kiểm tra mạng.',
    };
  }

  if (raw.status === 401) {
    return {
      code: 'UNAUTHORIZED',
      httpStatus: 401,
      retryable: false,
      userMessage: 'Phiên đăng nhập không còn hợp lệ.',
    };
  }

  if (raw.status === 403) {
    return {
      code: 'FORBIDDEN',
      httpStatus: 403,
      retryable: false,
      userMessage: 'Bạn không có quyền xem dữ liệu này.',
    };
  }

  if (raw.status === 404) {
    return {
      code: 'NOT_FOUND',
      httpStatus: 404,
      retryable: false,
      userMessage: 'Không tìm thấy dữ liệu yêu cầu.',
    };
  }

  if (raw.status === 400 || raw.status === 422) {
    return {
      code: 'VALIDATION',
      httpStatus: raw.status,
      retryable: false,
      userMessage: 'Bộ lọc không hợp lệ.',
    };
  }

  if (raw.status === 409) {
    return {
      code: 'CONFLICT',
      httpStatus: 409,
      retryable: false,
      userMessage: 'Dữ liệu đã thay đổi. Hãy tải lại.',
    };
  }

  if (raw.status === 429) {
    return {
      code: 'RATE_LIMITED',
      httpStatus: 429,
      retryable: true,
      userMessage: 'Hệ thống đang bận. Hãy thử lại sau.',
    };
  }

  if (raw.status >= 500) {
    return {
      code: 'SERVER',
      httpStatus: raw.status,
      retryable: true,
      userMessage: 'Máy chủ chưa phản hồi được yêu cầu.',
    };
  }

  return {
    code: 'UNKNOWN',
    httpStatus: raw.status,
    retryable: false,
    userMessage: 'Không thể tải danh sách đơn hàng.',
  };
}
~~~

**Không dùng raw.message** làm userMessage: chuỗi raw có thể chứa URL hoặc thông tin server. Mapper chuyển lỗi kỹ thuật thành **mã chuẩn hóa + thông điệp UI phù hợp**, đồng thời giữ **httpStatus** nếu hữu ích để phân tích.

**Không retry mọi lỗi:** 401/403 liên quan session/quyền, 400/422 liên quan request, 409 liên quan conflict. 429/5xx/network có thể retry với backoff/giới hạn đối với **GET** phù hợp; không retry vô hạn. **retryable** là policy cho GET minh họa, không phải lời hứa mọi thao tác ghi đều an toàn để lặp.

### Lỗi thao tác ghi cần hợp đồng khác

Với POST đặt hàng hoặc thanh toán, một lỗi mạng không chứng minh server chưa thực hiện yêu cầu. Cần **idempotency key, transaction status và reconciliation**, không áp một cờ retryable của GET cho giao dịch có tác động tài chính.

### Payload lỗi sau normalize

~~~typescript
{
  trace: {
    requestId: 'req-23',
    queryKey: '["open",2]',
    trigger: 'retry',
    startedAtMs: 1700000,
  },
  error: {
    code: 'RATE_LIMITED',
    httpStatus: 429,
    retryable: true,
    userMessage: 'Hệ thống đang bận. Hãy thử lại sau.',
  },
  durationMs: 320,
}
~~~

Không thêm raw **error.error**, headers, stack, token hoặc request body vào action. Nếu cần hỗ trợ kỹ thuật sâu, backend có thể cấp một **server trace ID** để liên hệ bản ghi phía server.


## 10. Facade: cấp requestId một lần, bảo toàn trace khi retry

Nếu mỗi component tự tăng một counter từ 1, hai component có thể phát cùng **req-1** cho các yêu cầu khác nhau. Một boundary điều phối cần cấp ID trong phạm vi được xác định.

~~~typescript
// request-id.service.ts
import { Injectable } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class ClientRequestIds {
  private sequence = 0;

  next(): string {
    // Unique trong một instance service; không phải UUID toàn cầu.
    return 'req-' + (++this.sequence);
  }
}
~~~

~~~typescript
// orders.facade.ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

import { ClientRequestIds } from './request-id.service';
import { OrdersPageActions } from './orders.actions';
import {
  normalizeOrderQuery,
  orderQueryKey,
} from './orders.models';
import type { OrderQuery } from './orders.models';
import type { LoadTrigger } from './request-trace';

@Injectable({ providedIn: 'root' })
export class OrdersFacade {
  private readonly store = inject(Store);
  private readonly ids = inject(ClientRequestIds);

  load(
    input: OrderQuery,
    trigger: LoadTrigger = 'user',
  ): void {
    const query = normalizeOrderQuery(input);

    const trace = {
      requestId: this.ids.next(),
      queryKey: orderQueryKey(query),
      trigger,
      startedAtMs: Date.now(),
    };

    this.store.dispatch(OrdersPageActions.loadRequested({
      query,
      trace,
    }));
  }

  reset(): void {
    this.store.dispatch(OrdersPageActions.reset());
  }
}
~~~

**ID generator trong ví dụ** tăng trong một instance root service, đủ để so thứ tự tác vụ trong một ứng dụng chạy. Hai tab hoặc hai SSR requests có thể cùng tạo **req-1**. Nếu cần trace xuyên hệ thống, hãy dùng một ID có tính duy nhất phù hợp (UUID hoặc server correlation ID) với chính sách privacy. **Không mã hóa user ID, email hoặc token vào requestId**.

### Retry phải có ID mới nhưng giữ query key

~~~typescript
// Mỗi lần gọi cấp requestId mới, dù query không đổi.
facade.load(
  { status: 'open', page: 1 },
  'retry',
);
~~~

Ta có thể phân tích **tỷ lệ phục hồi sau retry** nhờ trường trigger, không cần đoán qua tên nút bấm. Retry từ người dùng là một **logical load mới**. Retry tự động trong RxJS có thể dùng nhiều **HTTP attempts** nhưng vẫn cùng một logical load; muốn báo cáo attempts phải instrument riêng.

### Nếu filter được sở hữu bởi URL

Một ô filter có thể giữ **raw input** local; khi commit, component cập nhật query params của Router. Route owner đọc **queryParamMap**, parse và gọi **facade.load(query, 'route')**. Cách này giúp Back/Forward tái tạo được request. Tránh vừa dispatch load trực tiếp vừa điều hướng URL dẫn đến load cùng query hai lần nếu chưa có dedup.

## 11. Effect HTTP: outcome giữ trace ban đầu

HTTP được thực hiện ở **Effect/data boundary**. Đặt **catchError bên trong inner Observable** để HTTP 500 không kết thúc toàn bộ luồng lắng nghe action.

~~~typescript
// orders.api.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

import type {
  OrderQuery,
  OrdersResponse,
} from './orders.models';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  search(query: OrderQuery) {
    return this.http.get<OrdersResponse>('/api/orders', {
      params: {
        status: query.status,
        page: String(query.page),
      },
    });
  }
}
~~~

~~~typescript
// orders.effects.ts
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

import {
  OrdersApiActions,
  OrdersPageActions,
} from './orders.actions';
import { OrdersApi } from './orders.api';
import { normalizeRequestError } from './normalize-request-error';
import {
  normalizeOrderQuery,
  orderQueryKey,
} from './orders.models';

@Injectable()
export class OrdersEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrdersApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(OrdersPageActions.loadRequested),
      switchMap(({ query, trace }) => {
        const normalized = normalizeOrderQuery(query);

        // Không gửi HTTP cho action sai hợp đồng key.
        if (trace.queryKey !== orderQueryKey(normalized)) {
          return EMPTY;
        }

        return this.api.search(normalized).pipe(
          map((response) => {
            const now = Date.now();

            return OrdersApiActions.loadSucceeded({
              trace,
              response,
              receivedAtMs: now,
              durationMs: Math.max(
                0,
                now - trace.startedAtMs,
              ),
            });
          }),

          // Lỗi một GET thành action, Effect còn hoạt động.
          catchError((raw: unknown) => {
            const now = Date.now();

            return of(OrdersApiActions.loadFailed({
              trace,
              error: normalizeRequestError(raw),
              durationMs: Math.max(
                0,
                now - trace.startedAtMs,
              ),
            }));
          }),

          // Reset dừng GET đang pending, không phát Load Failed.
          takeUntil(
            this.actions$.pipe(
              ofType(OrdersPageActions.reset),
            ),
          ),
        );
      }),
    ),
  );
}
~~~

### Tại sao switchMap phù hợp ở đây?

**Orders feature trong ví dụ chỉ có một filter đang xem.** Khi Load Requested B đến, switchMap unsubscribe HTTP A và bắt đầu B; reducer đã chuyển loading sang trace B. Nếu A có callback/outcome muộn từ một nguồn khác, requestId guard loại bỏ.

Nếu cần mở **nhiều đơn hàng độc lập cùng lúc**, global switchMap sẽ hủy nhầm A khi B được yêu cầu. Khi đó dùng **per-entity request buckets**, dedup/cancel theo key, hoặc **mergeMap** cùng requestId guard; đừng sao chép một chính sách global latest-wins sang mọi domain.

### Reset là hủy, không phải lỗi

Vì **Reset** kích hoạt takeUntil, HTTP có thể bị unsubscribe. Điều đó không đồng nghĩa server trả 500 và cũng không đồng nghĩa dữ liệu đã thành công. Nếu muốn đo cancellation, dùng **disposition riêng** trong instrumentation, không phát **Load Failed** với code giả.

**Đừng áp switchMap cho mutation quan trọng**: unsubscribe POST ở client không đảm bảo server chưa xử lý. Với đặt hàng/thanh toán, cần idempotency, chống submit trùng và reconciliation.

## 12. Báo cáo lỗi an toàn bằng Effect không dispatch

Một **Telemetry Effect** có thể nghe chính outcome actions và gửi **metadata được phép** tới một adapter monitoring. Nó không cần phát action mới vì chức năng này không cập nhật state nghiệp vụ.

### 12.1. Mô hình bản ghi chẩn đoán

~~~typescript
// orders-monitoring.ts
import { Injectable } from '@angular/core';
import type { LoadTrigger } from './request-trace';
import type { RequestErrorCode } from './request-error';

export type OrdersMonitoringRecord = {
  kind: 'load-success' | 'load-failure' | 'load-canceled';
  feature: 'orders';
  requestId: string;
  queryClass: 'orders-list';
  trigger: LoadTrigger;
  durationMs: number;
  resultCount?: number;
  errorCode?: RequestErrorCode;
  httpStatus?: number | null;
};

@Injectable({ providedIn: 'root' })
export class OrdersMonitoringPort {
  record(event: OrdersMonitoringRecord): void {
    // Demo: chỉ metadata allowlist, KHÔNG log response hay PII.
    // Production: thay bằng SDK adapter có sampling/redaction.
    try {
      console.info('Orders metric:', event);
    } catch {
      // Monitoring không được làm hỏng công việc nghiệp vụ.
    }
  }
}
~~~

**Vì sao không gửi toàn bộ trace?** Trong ví dụ queryKey chỉ chứa status/page, nhưng nhiều feature khác có thể có query chứa tên/email/ID cá nhân. Mẫu này chỉ gửi **requestId**, **queryClass cố định**, trigger và chỉ số kỹ thuật. Khi dùng production SDK, thêm chính sách retention, sampling và masking; console logging chỉ là điểm minh họa.

### 12.2. Effect quan sát success/failed, không có output action

~~~typescript
// orders-monitoring.effects.ts
import { Injectable, inject } from '@angular/core';
import {
  Actions,
  createEffect,
  ofType,
} from '@ngrx/effects';
import { tap } from 'rxjs';

import { OrdersApiActions } from './orders.actions';
import { OrdersMonitoringPort } from './orders-monitoring';

@Injectable()
export class OrdersMonitoringEffects {
  private readonly actions$ = inject(Actions);
  private readonly monitoring = inject(OrdersMonitoringPort);

  readonly reportOutcomes$ = createEffect(
    () =>
      this.actions$.pipe(
        ofType(
          OrdersApiActions.loadSucceeded,
          OrdersApiActions.loadFailed,
        ),
        tap((action) => {
          if (
            action.type ===
            OrdersApiActions.loadSucceeded.type
          ) {
            this.monitoring.record({
              kind: 'load-success',
              feature: 'orders',
              requestId: action.trace.requestId,
              queryClass: 'orders-list',
              trigger: action.trace.trigger,
              durationMs: action.durationMs,
              resultCount: action.response.items.length,
            });

            return;
          }

          this.monitoring.record({
            kind: 'load-failure',
            feature: 'orders',
            requestId: action.trace.requestId,
            queryClass: 'orders-list',
            trigger: action.trace.trigger,
            durationMs: action.durationMs,
            errorCode: action.error.code,
            httpStatus: action.error.httpStatus,
          });
        }),
      ),
    { dispatch: false },
  );
}
~~~

**Điểm quan trọng:**

- **dispatch: false** nói rõ đây chỉ là tác vụ quan sát, không phát action trở lại Store.
- Một **Load Succeeded** có thể chứa dữ liệu thật trong action để reducer lưu, nhưng reporter chỉ nhận **resultCount**, không nhận items.
- Một **Load Failed** có thể chứa **userMessage**, nhưng reporter chỉ dùng **errorCode + httpStatus**, tránh log nhầm chuỗi hay URL.
- Monitoring adapter phải **không throw** làm hỏng Effect stream, đồng thời có retry/queue riêng nếu hệ thống telemetry gặp lỗi.
- **Success/failure ở đây là outcome của HTTP logical load**, không tự chứng minh reducer đã chấp nhận outcome. Reducer có thể bỏ outcome cũ theo requestId.

### 12.3. Có nên dispatch Error Reported?

Thông thường **không cần**. Nếu chức năng chỉ gửi báo cáo kỹ thuật, việc phát thêm **[Monitoring] Error Reported** có thể gây:

- Action timeline dài, khó lọc.
- Vòng lặp nếu monitoring Effect cũng nghe action của chính nó.
- Dữ liệu debug tăng, đặc biệt khi gửi thêm raw stack.
- Lẫn lộn **lỗi nghiệp vụ** và **việc gửi telemetry thành công**.

Chỉ đưa trạng thái gửi báo cáo vào Store khi nó **có ý nghĩa sản phẩm**, chẳng hạn người dùng chủ động tạo một ticket hỗ trợ và UI cần hiển thị tiến độ/ticket ID. Khi đó đó là một workflow riêng, không chỉ là instrumentation.

## 13. Theo dõi hủy request mà không nhầm với lỗi

Trong pipeline **switchMap**, việc request A bị hủy do B đến là hành vi bình thường, nhưng nếu hệ thống chỉ đếm **Load Requested + Load Succeeded/Failed**, ta có thể thấy request A “mất tích”.

Đó không nhất thiết là lỗi backend. Có thể cần một outcome **canceled** ở tầng instrumentation, với lý do được xác định rõ.

### 13.1. Phân biệt các cách kết thúc

| Kết quả | Tác động đúng lên UI | Bản ghi monitoring |
| --- | --- | --- |
| HTTP success | success của request hiện hành | load-success |
| HTTP error | error của request hiện hành | load-failure |
| B thay thế A | loading B; A không được ghi đè | load-canceled (superseded) nếu đo |
| Reset/logout | idle, xóa dữ liệu cũ | load-canceled (session reset) nếu đo |
| Owner bị destroy | Không cập nhật UI đã hủy | load-canceled (owner teardown) nếu đo |

**finalize** của RxJS chạy khi complete, error hoặc unsubscribe. Vì vậy, **finalize không đồng nghĩa success**, và không nên dùng finalize để dispatch **Load Succeeded**.

### 13.2. Gợi ý instrument cancellation

Trong **inner HTTP** của Effect, có thể dùng một flag do luồng đặt trước terminal success/error rồi quan sát **finalize**:

~~~typescript
// Minh họa một phần bên trong switchMap của OrdersEffects.
let terminalOutcome = false;

return this.api.search(normalized).pipe(
  map((response) => {
    terminalOutcome = true;

    return OrdersApiActions.loadSucceeded({
      trace,
      response,
      receivedAtMs: Date.now(),
      durationMs: Math.max(0, Date.now() - trace.startedAtMs),
    });
  }),
  catchError((raw) => {
    terminalOutcome = true;

    return of(OrdersApiActions.loadFailed({
      trace,
      error: normalizeRequestError(raw),
      durationMs: Math.max(0, Date.now() - trace.startedAtMs),
    }));
  }),
  takeUntil(
    this.actions$.pipe(ofType(OrdersPageActions.reset)),
  ),
  finalize(() => {
    if (!terminalOutcome) {
      this.monitoring.record({
        kind: 'load-canceled',
        feature: 'orders',
        requestId: trace.requestId,
        queryClass: 'orders-list',
        trigger: trace.trigger,
        durationMs: Math.max(0, Date.now() - trace.startedAtMs),
      });
    }
  }),
);
~~~

Đoạn này là **một biến thể của inner pipeline**, không đặt thêm bên cạnh Effect ở phần 11 rồi đăng ký song song. Nó giả định OrdersEffects đã inject **OrdersMonitoringPort**, cùng các toán tử và action tương ứng.

**Hạn chế:** telemetry ở ví dụ chỉ biết đã unsubscribe **trước terminal outcome**, chưa xác định nguyên nhân là **superseded**, **reset** hay **owner teardown**. Nếu cần attribution chính xác, phải ghi rõ nguyên nhân ở action/event điều phối hoặc trong một scheduler/cancel registry có owner. Không gắn nhãn **user canceled** chỉ vì finalize chạy.

### 13.3. Cancellation phía client không phải transaction rollback

**TestRequest.cancelled = true** khi dùng HttpTestingController chỉ xác nhận cleanup phía Angular client. Server có thể đã xử lý request. Với GET, hủy thường để tránh lãng phí; với POST có tác động nghiệp vụ phải áp chính sách xác nhận/idempotency riêng.


## 14. Scope và owner: ai có trách nhiệm giữ và xóa lịch sử lỗi hiện hành?

Hợp đồng action sẽ thiếu một nửa nếu không nêu **owner của state**. Trong ứng dụng nhiều route, một error của feature có thể còn trong Store sau khi component đã bị destroy.

~~~text
Orders route component
    |
    +-- OrdersFacade: dispatch action
    |
    +-- Orders feature slice trong NgRx Store
    |       |
    |       +-- query + request state + safe error
    |
    +-- OrdersEffects: HTTP và cancellation
    |
    +-- OrdersMonitoringEffects: metadata/error telemetry
    |
    +-- Session owner: reset khi logout/đổi tenant
~~~

### 14.1. Standalone providers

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

import { ordersFeature } from './orders/orders.reducer';
import { OrdersEffects } from './orders/orders.effects';
import { OrdersMonitoringEffects } from './orders/orders-monitoring.effects';

export const routes: Routes = [
  {
    path: 'orders',
    providers: [
      provideState(ordersFeature),
      provideEffects(
        OrdersEffects,
        OrdersMonitoringEffects,
      ),
    ],
    loadComponent: () =>
      import('./orders/orders-page.component').then(
        (m) => m.OrdersPageComponent,
      ),
  },
];
~~~

**provideState** đăng ký một **feature slice có key orders** vào Store của ứng dụng, không tạo một Store độc lập cho mỗi component. Việc đặt provider ở route cũng **không bảo đảm slice tự xóa đúng lúc rời URL**: route injectors, lazy loading và reuse có vòng đời riêng. Nếu **logout** phải xóa dữ liệu nhạy cảm, cần **Reset** theo event session với chính sách hủy request tương ứng.

### 14.2. Đặt đúng owner của lỗi

Một trang **/orders** có lỗi API 500, sau đó người dùng vào **/catalog**. Có thể chọn:

- **Giữ lỗi trong Orders feature** nếu muốn khi quay lại người dùng thấy trạng thái cùng nút retry.
- **Reset Orders feature** khi rời workflow nếu dữ liệu/phiên phải biến mất.
- **Đưa banner lỗi toàn app** chỉ với lỗi thực sự có phạm vi app-wide, chẳng hạn mất kết nối hoặc hết phiên, không mang mọi lỗi widget lên một GlobalErrorStore.

**Telemetry có phạm vi khác Store:** monitoring thường là hạ tầng app-wide, nhưng mỗi feature quyết định **event nào đáng báo cáo** và metadata nào hợp lệ. Không tạo một global **lastError** dùng chung cho mọi feature nếu mỗi widget cần lỗi riêng.

### 14.3. Logout/đổi tenant làm kết quả cũ hết quyền áp dụng

~~~text
User A: Load Requested req-51 -> GET đang pending
User A: Logout confirmed      -> Reset orders + cancel GET
User B: Login confirmed       -> state trống / dữ liệu B
Late outcome req-51           -> không được ghi vào state B
~~~

Reducer yêu cầu state đang loading với đúng trace. **Reset** đưa state về idle; Effect hủy HTTP pending. Nếu một nguồn không hợp tác hủy vẫn phát outcome, reducer từ chối trừ khi một lượt mới bị cấp lại cùng requestId. Vì vậy, ID generator phải có scope đủ rộng để **không tái sử dụng ID khi Store còn sống**.

**Quan trọng:** báo cáo lỗi cũng không được giữ data user A trong một queue telemetry không được làm sạch khi A logout. Các hệ thống monitoring phải có chính sách retention, consent và minimization độc lập với Store.

## 15. Action schema, serializability và chiến lược thay đổi hợp đồng

Một ứng dụng có nhiều feature sẽ có hàng chục hoặc hàng trăm action types. Để hỗ trợ DevTools, bug report và test ổn định, cần một số quy ước lâu dài.

### 15.1. Chọn kiểu dữ liệu thuần

~~~typescript
// Nên: payload thuần có thể biểu diễn bằng JSON.
const failure = OrdersApiActions.loadFailed({
  trace: {
    requestId: 'req-9',
    queryKey: '["shipped",1]',
    trigger: 'route',
    startedAtMs: 1000,
  },
  error: {
    code: 'SERVER',
    httpStatus: 503,
    retryable: true,
    userMessage: 'Máy chủ chưa phản hồi được yêu cầu.',
  },
  durationMs: 250,
});
~~~

~~~typescript
// Không nên: đưa exception và framework object thẳng vào action.
const badAction = {
  type: '[Orders API] Load Failed',
  error: rawHttpErrorResponse,
  request: rawHttpRequest,
  callback: () => retry(),
  createdAt: new Date(),
};
~~~

Trong action đầu, trace và error đều là plain object chứa dữ liệu đơn giản. Trong action sau, **HttpErrorResponse/HttpRequest/Function/Date instance** khiến logging và serialization khó đoán, thậm chí có thể chứa thông tin nhạy cảm.

Nếu một DTO từ backend chứa các trường **Date, BigInt, class instance** hoặc circular references, chuyển đổi sang trạng thái phù hợp **trước khi dispatch** thay vì tự động trải nguyên object qua NgRx.

### 15.2. Khi thay payload schema phải thay cả chuỗi

Giả sử trước đây action chỉ có **message**, nay thêm **errorCode**:

1. Cập nhật kiểu action group.
2. Cập nhật Effect/data mapper tạo payload.
3. Cập nhật reducer/selector dùng payload.
4. Cập nhật telemetry allowlist và test.
5. Cập nhật consumer hoặc adapter theo hợp đồng công khai.
6. Nếu có hệ thống replay/persist actions, cân nhắc **schema version và migration** của dữ liệu đã lưu.

Trong đa số SPA, action chỉ tồn tại trong runtime nên không cần gắn **schemaVersion** lên mọi action. Nhưng nếu action được lưu qua reload, gửi qua WebSocket, microfrontend hoặc hệ thống audit, **hợp đồng phiên bản** là bắt buộc: không phá schema của event đã tồn tại mà không có backward compatibility.

### 15.3. Action name cần ổn định nhưng không thần thánh hóa

Tên action xuất hiện trong DevTools và báo cáo, vì vậy đổi **[Orders API] Load Failed** thành **[Data] Error** giữa release có thể phá dashboards dựa vào type. Có thể mapping action types sang **stable metric names** như **orders.load.failure** trong monitoring adapter để giảm coupling.

**Đừng đổi tên sự kiện thành tên lỗi backend**: action là hợp đồng frontend, lỗi backend được chuẩn hóa vào **error.code**. HTTP 500, 503 đều có thể thuộc cùng nhóm **SERVER** khi dashboard muốn theo dõi một loại sự cố.

## 16. NgRx DevTools, runtime checks và giới hạn bảo mật

**Redux/NgRx DevTools** có ích để xem:

- Thứ tự action: requested → failed → retry requested → succeeded.
- Payload metadata như **trace.requestId**, **queryKey** và **error.code**.
- Feature state trước/sau để phát hiện reducer chấp nhận response cũ.
- Những sự kiện Reset hay route action dẫn tới việc xóa dữ liệu.

Tuy nhiên, **DevTools không phải hệ thống theo dõi lỗi production**:

- Lịch sử có thể bị giới hạn bởi phiên/trình duyệt.
- Có thể chứa payload success với data thật, nên không bật/log bừa bãi trên máy người dùng.
- Không bảo đảm toàn bộ lỗi server đều được ghi hoặc đồng bộ về monitoring.
- Replay action không đồng nghĩa replay HTTP, và reducer có side effect sẽ tạo báo cáo giả.

### 16.1. Cấu hình runtime checks

~~~typescript
import { provideStore } from '@ngrx/store';

export const storeProviders = [
  provideStore({}, {
    runtimeChecks: {
      strictStateImmutability: true,
      strictActionImmutability: true,
      strictStateSerializability: true,
      strictActionSerializability: true,
    },
  }),
];
~~~

Đây là mẫu cấu hình **root Store** riêng để minh họa các runtime checks của NgRx. Không đặt thêm một **provideStore()** khác nếu app.config đã cấu hình root Store. Có thể cần điều chỉnh tùy phiên bản NgRx và loại dữ liệu/feature đang dùng.

Các checks hỗ trợ phát hiện state/action bị mutate hoặc chứa dữ liệu không serializable. **Chúng không phát hiện việc log PII** nếu một payload chứa email ở dạng string hoàn toàn serializable; bảo vệ quyền riêng tư vẫn là trách nhiệm thiết kế.

### 16.2. DevTools chỉ ở môi trường phù hợp

~~~typescript
import { provideStoreDevtools } from '@ngrx/store-devtools';

const devtoolsProviders = [
  provideStoreDevtools({
    maxAge: 25,
    logOnly: true,
  }),
];
~~~

Ví dụ này cần được tích hợp **có điều kiện theo môi trường và quy định bảo mật**; không tự coi **logOnly** là redaction. Nếu actions chứa dữ liệu cá nhân cần cho Store, DevTools vẫn có thể nhìn thấy payload. Chỉ cấp quyền, che dữ liệu và bật theo chính sách rõ ràng.

### 16.3. Không báo lỗi bằng cách gửi cả store snapshot

Khi xảy ra HTTP 500, một error reporter **không cần toàn bộ state.orders, state.cart, state.session, route URL đầy đủ và list headers**. Gửi một bản ghi metadata có giới hạn giúp giảm rủi ro dữ liệu và tăng tính nhất quán giữa những lần báo cáo.

**Nên chọn một allowlist** cho mỗi loại sự kiện; mọi trường ngoài allowlist **không được chuyển vào monitoring**, kể cả khi thư viện SDK hỗ trợ tự động attach Redux actions.

## 17. Định nghĩa báo cáo lỗi hữu ích cho người vận hành

Một bản ghi error lý tưởng không chỉ là text “Request failed” mà có thể trả lời: *lỗi xảy ra ở feature nào, thuộc loại gì, ở lượt tải nào, tần suất bao nhiêu và có liên quan retry không?*

~~~text
metricName = "orders.load.failure"
feature = "orders"
operation = "orders-list"
outcome = "failure"
errorCode = "SERVER"
httpStatus = 503
requestId = "req-42"
trigger = "retry"
durationMs = 430
release = "theo release metadata không nhạy cảm"
~~~

**Release/version** nên do monitoring adapter lấy từ build metadata, không nhất thiết gắn vào mọi action. Nếu cần môi trường **production/staging**, thêm ở tầng telemetry. Tránh đưa URL nguyên văn, auth headers hoặc full order IDs vào bản ghi mặc định.

### 17.1. Các chỉ số khác nhau trả lời câu hỏi khác nhau

| Chỉ số | Đơn vị | Câu hỏi |
| --- | --- | --- |
| **load requested** | logical loads | Có bao nhiêu yêu cầu được đề nghị? |
| **load succeeded** | logical loads | Bao nhiêu lượt trả thành công? |
| **load failed** | logical loads | Bao nhiêu lượt lỗi? |
| **load canceled** | logical loads | Bao nhiêu lượt bị thay thế/đóng scope? |
| **HTTP attempts** | network requests | Backend chịu bao nhiêu GET thật? |
| **retry rate** | lượt người dùng thử lại | UX phục hồi có hoạt động không? |
| **duration p50/p95** | ms | Độ trễ ở các phân vị |
| **affected sessions** | số phiên/thiết bị ẩn danh | Lỗi lan rộng hay chỉ cá biệt? |

Không suy ra một tỷ lệ chỉ từ toàn bộ action names nếu chưa xác định **đơn vị đếm**. Ví dụ minh họa:

~~~text
200 logical load requests:
  180 succeeded
   12 failed
    8 canceled
-------------------
  200 requests accounted for
~~~

Trong số **192 lượt có terminal HTTP outcome** (180 success + 12 failure), tỷ lệ thất bại là **12 / 192 = 6,25%**. Nếu tính trên mọi request được bắt đầu, tỷ lệ failure là **12 / 200 = 6%**, còn cancellation rate là **8 / 200 = 4%**. Cả hai phép tính đều đúng với **mẫu số đã được ghi rõ**, nhưng chúng trả lời câu hỏi khác nhau.

Nếu 12 lỗi thuộc cùng một outage và người dùng retry nhiều lần, số failure actions **không bằng số người bị ảnh hưởng**. Monitoring cần aggregation theo **issue/release/operation** và chính sách sampling/dedup thay vì bắn một alert riêng cho mọi lần retry.

### 17.2. Thời gian bắt đầu và kết thúc

**durationMs = receivedAtMs - startedAtMs** là thời lượng theo đồng hồ client, đã clamp không âm trong ví dụ. Nếu tab bị sleep hoặc đồng hồ hệ thống đổi, số này có thể kém chính xác; ứng dụng đo hiệu năng chuyên sâu có thể dùng một **monotonic clock** do instrumentation cấp (ví dụ performance.now trong browser) và chỉ gửi duration, không lưu object Performance vào action.

**Thời gian điều hướng Router** và **thời gian HTTP của component** là hai phép đo khác nhau. Với action load triggered do Router, có thể cần correlation giữa navigation ID và requestId, nhưng không mặc định mọi request thuộc một navigation duy nhất (ví dụ refresh trong cùng route).

### 17.3. Không phân loại lỗi nghiệp vụ qua chuỗi bất định

Không nên báo cáo bằng việc kiểm tra **message.includes('timeout')** hoặc regex trên lỗi HTML gateway. Hãy dùng **error.code, httpStatus** và outcome. Message hiển thị có thể được dịch sang tiếng Việt/Anh, còn **mã lỗi ổn định** cho dashboard ít bị ảnh hưởng bởi localization.


## 18. Unit test reducer: timeline phải tái hiện được mà không có HTTP

Kiểm thử reducer là kiểm tra **state transition** và quyền ghi. Không cần TestBed, không cần API thực: chỉ cần initial state và actions với payload có giá trị xác định.

### 18.1. Load Requested → Loading → Success

~~~typescript
// orders.reducer.spec.ts
import { ordersReducer } from './orders.reducer';
import { initialOrdersState } from './orders.state';
import {
  OrdersApiActions,
  OrdersPageActions,
} from './orders.actions';
import type { RequestTrace } from './request-trace';

const Q_OPEN = { status: 'open' as const, page: 1 };

const TRACE_A: RequestTrace = {
  requestId: 'req-A',
  queryKey: JSON.stringify(['open', 1]),
  trigger: 'user',
  startedAtMs: 100,
};

it('lưu đúng trace và tải thành công', () => {
  const loading = ordersReducer(
    initialOrdersState,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: TRACE_A,
    }),
  );

  expect(loading.load).toEqual({
    status: 'loading',
    trace: TRACE_A,
  });

  const success = ordersReducer(
    loading,
    OrdersApiActions.loadSucceeded({
      trace: TRACE_A,
      response: {
        items: [
          { id: 'O-1', status: 'open', totalCents: 12000 },
        ],
        total: 1,
      },
      receivedAtMs: 340,
      durationMs: 240,
    }),
  );

  expect(success.load.status).toBe('success');

  if (success.load.status === 'success') {
    expect(success.load.items[0].id).toBe('O-1');
    expect(success.load.total).toBe(1);
    expect(success.load.receivedAtMs).toBe(340);
  }

  // Reducer không được mutate object initial.
  expect(initialOrdersState.load.status).toBe('idle');
});
~~~

Đây là test deterministic vì **receivedAtMs và durationMs** đều do action cung cấp. Reducer không lấy thời gian thực trong lúc tính toán.

### 18.2. Outcome của request cũ phải bị bỏ

~~~typescript
it('không cho response A cũ ghi đè query B', () => {
  const Q_B = { status: 'shipped' as const, page: 1 };

  const TRACE_B: RequestTrace = {
    requestId: 'req-B',
    queryKey: JSON.stringify(['shipped', 1]),
    trigger: 'user',
    startedAtMs: 200,
  };

  const afterA = ordersReducer(
    initialOrdersState,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: TRACE_A,
    }),
  );

  const afterB = ordersReducer(
    afterA,
    OrdersPageActions.loadRequested({
      query: Q_B,
      trace: TRACE_B,
    }),
  );

  const staleA = ordersReducer(
    afterB,
    OrdersApiActions.loadSucceeded({
      trace: TRACE_A,
      response: {
        items: [
          { id: 'OLD', status: 'open', totalCents: 100 },
        ],
        total: 1,
      },
      receivedAtMs: 400,
      durationMs: 300,
    }),
  );

  expect(staleA).toBe(afterB);
  expect(staleA.query).toEqual(Q_B);
  expect(staleA.load.status).toBe('loading');
});
~~~

**Stale outcome cùng query cũng phải bị bỏ:**

~~~typescript
it('requestId khác nhau dù query giống nhau', () => {
  const newer: RequestTrace = {
    ...TRACE_A,
    requestId: 'req-A2',
    trigger: 'retry',
    startedAtMs: 500,
  };

  const first = ordersReducer(
    initialOrdersState,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: TRACE_A,
    }),
  );

  const second = ordersReducer(
    first,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: newer,
    }),
  );

  const stale = ordersReducer(
    second,
    OrdersApiActions.loadFailed({
      trace: TRACE_A,
      error: {
        code: 'SERVER',
        httpStatus: 500,
        retryable: true,
        userMessage: 'Máy chủ chưa phản hồi được yêu cầu.',
      },
      durationMs: 420,
    }),
  );

  expect(stale).toBe(second);
  expect(stale.load.status).toBe('loading');
});
~~~

### 18.3. Lỗi có cấu trúc chỉ sửa state của lượt hợp lệ

~~~typescript
it('lỗi hợp lệ tạo error state an toàn', () => {
  const loading = ordersReducer(
    initialOrdersState,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: TRACE_A,
    }),
  );

  const failure = ordersReducer(
    loading,
    OrdersApiActions.loadFailed({
      trace: TRACE_A,
      error: {
        code: 'SERVER',
        httpStatus: 503,
        retryable: true,
        userMessage: 'Máy chủ chưa phản hồi được yêu cầu.',
      },
      durationMs: 900,
    }),
  );

  expect(failure.load.status).toBe('error');

  if (failure.load.status === 'error') {
    expect(failure.load.error.code).toBe('SERVER');
    expect(failure.load.trace.requestId).toBe('req-A');
  }
});
~~~

### 18.4. Reset rồi outcome tới muộn

~~~typescript
it('reset không cho dữ liệu cũ hồi sinh', () => {
  const loading = ordersReducer(
    initialOrdersState,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: TRACE_A,
    }),
  );

  const reset = ordersReducer(
    loading,
    OrdersPageActions.reset(),
  );

  expect(reset.load.status).toBe('idle');

  const late = ordersReducer(
    reset,
    OrdersApiActions.loadSucceeded({
      trace: TRACE_A,
      response: {
        items: [
          { id: 'PRIVATE', status: 'open', totalCents: 500 },
        ],
        total: 1,
      },
      receivedAtMs: 1000,
      durationMs: 900,
    }),
  );

  expect(late).toBe(reset);
  expect(late.load.status).toBe('idle');
});
~~~

Đây là một bất biến quan trọng khi **logout/đổi tenant**: request cũ không được làm xuất hiện dữ liệu phiên trước sau reset.

### 18.5. Action sai queryKey không được tạo loading

~~~typescript
it('bỏ action với trace không khớp query', () => {
  const wrong: RequestTrace = {
    ...TRACE_A,
    queryKey: '["shipped",1]',
  };

  const next = ordersReducer(
    initialOrdersState,
    OrdersPageActions.loadRequested({
      query: Q_OPEN,
      trace: wrong,
    }),
  );

  expect(next).toBe(initialOrdersState);
});
~~~

Reducer guard ở đây không thay cho validation đầu vào. Effect cũng phải kiểm tra trace/query trước khi gọi HTTP, tránh một công việc không có owner hợp lệ.

## 19. Unit test error mapper và selector

### 19.1. Error code độc lập message raw

~~~typescript
import { HttpErrorResponse } from '@angular/common/http';
import { normalizeRequestError } from './normalize-request-error';

it('ẩn nội dung response 503 khỏi userMessage', () => {
  const raw = new HttpErrorResponse({
    status: 503,
    statusText: 'Service Unavailable',
    error: {
      debug: 'secret-customer-info',
    },
  });

  const normalized = normalizeRequestError(raw);

  expect(normalized.code).toBe('SERVER');
  expect(normalized.httpStatus).toBe(503);
  expect(normalized.retryable).toBeTrue();
  expect(JSON.stringify(normalized))
    .not.toContain('secret-customer-info');
});

it('phân biệt network error và lỗi phân quyền', () => {
  const offline = normalizeRequestError(
    new HttpErrorResponse({ status: 0 }),
  );

  const forbidden = normalizeRequestError(
    new HttpErrorResponse({ status: 403 }),
  );

  expect(offline.code).toBe('NETWORK');
  expect(offline.retryable).toBeTrue();

  expect(forbidden.code).toBe('FORBIDDEN');
  expect(forbidden.retryable).toBeFalse();
});
~~~

Không kiểm tra thông điệp bằng việc đọc raw.error.debug, vì mapper cố ý **không đưa giá trị đó ra ngoài**. Nếu hệ thống cần chẩn đoán chi tiết, sử dụng server trace ID và logs có kiểm soát.

### 19.2. Selector không đưa raw error vào view

~~~typescript
import { selectOrdersView } from './orders.selectors';

it('selector chỉ trả safe error và retry policy', () => {
  const errorState = {
    status: 'error' as const,
    trace: TRACE_A,
    error: {
      code: 'SERVER' as const,
      httpStatus: 503,
      retryable: true,
      userMessage: 'Máy chủ chưa phản hồi được yêu cầu.',
    },
  };

  const view = selectOrdersView.projector(Q_OPEN, errorState);

  expect(view.status).toBe('error');
  expect(view.items).toEqual([]);
  expect(view.errorCode).toBe('SERVER');
  expect(view.canRetry).toBeTrue();
  expect(view.error).toBe('Máy chủ chưa phản hồi được yêu cầu.');
});
~~~

**Ưu điểm:** test được hợp đồng UI mà không phải tạo ComponentFixture hay backend. Khi muốn thêm nút Retry, component có thể đọc **canRetry** thay vì tự đoán qua raw HTTP code.


## 20. Test Effect và telemetry bằng HttpTestingController

Unit test reducer không chứng minh HTTP có thực sự được hủy khi search khác tới, hoặc **monitoring có nhận đúng metadata mà không lộ response**. Ta dùng NgRx providers và Angular HTTP testing backend.

### 20.1. TestBed setup

~~~typescript
// orders.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';

import {
  Store,
  provideState,
  provideStore,
} from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';

import { ordersFeature } from './orders.reducer';
import { OrdersEffects } from './orders.effects';
import { OrdersMonitoringEffects } from './orders-monitoring.effects';
import { OrdersMonitoringPort } from './orders-monitoring';
import { OrdersFacade } from './orders.facade';
import { selectOrdersView } from './orders.selectors';

describe('Orders action traces and reporting', () => {
  let store: Store;
  let facade: OrdersFacade;
  let http: HttpTestingController;
  let monitoring: jasmine.SpyObj<OrdersMonitoringPort>;

  beforeEach(() => {
    monitoring = jasmine.createSpyObj<OrdersMonitoringPort>(
      'OrdersMonitoringPort',
      ['record'],
    );

    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(ordersFeature),
        provideEffects(
          OrdersEffects,
          OrdersMonitoringEffects,
        ),
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: OrdersMonitoringPort,
          useValue: monitoring,
        },
      ],
    });

    store = TestBed.inject(Store);
    facade = TestBed.inject(OrdersFacade);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  // Các test dưới đây dùng setup trên.
});
~~~

**Lưu ý:** Các ví dụ test này là **các ca riêng biệt**, không đặt đồng thời vào một test rồi cộng dồn state. **provideHttpClientTesting()** đứng sau **provideHttpClient()**. TestBed tạo một root Store và đăng ký orders feature/Effects; test scope route injector riêng nếu cần kiểm tra lazy registration.

### 20.2. Success: action outcome và telemetry cùng requestId

~~~typescript
it('success: state đúng và monitoring không nhận DTO', () => {
  const view = store.selectSignal(selectOrdersView);

  facade.load({ status: 'open', page: 1 }, 'user');

  const request = http.expectOne(
    (req) =>
      req.url === '/api/orders' &&
      req.params.get('status') === 'open' &&
      req.params.get('page') === '1',
  );

  expect(view().status).toBe('loading');

  request.flush({
    items: [
      {
        id: 'ORDER-PRIVATE-123',
        status: 'open',
        totalCents: 45000,
      },
    ],
    total: 1,
  });

  expect(view().status).toBe('success');
  expect(view().total).toBe(1);

  expect(monitoring.record).toHaveBeenCalledTimes(1);

  const record = monitoring.record.calls.mostRecent().args[0];

  expect(record.kind).toBe('load-success');
  expect(record.feature).toBe('orders');
  expect(record.resultCount).toBe(1);

  // Reporter không được nhận nguyên dữ liệu đơn hàng.
  expect(JSON.stringify(record))
    .not.toContain('ORDER-PRIVATE-123');
});
~~~

**Outcome action vẫn phải mang response để reducer lưu data.** Chỉ **OrdersMonitoringEffects** trích ra resultCount. Đây là một lớp bảo vệ privacy ở boundary instrumentation, không có nghĩa việc lưu data trong NgRx Store tự động an toàn khỏi DevTools hoặc memory inspection.

### 20.3. HTTP 503: lỗi chuẩn hóa, không lộ raw response

~~~typescript
it('failure: chỉ báo code/status, không ghi raw body', () => {
  const view = store.selectSignal(selectOrdersView);

  facade.load({ status: 'shipped', page: 2 }, 'route');

  const request = http.expectOne(
    (req) =>
      req.params.get('status') === 'shipped' &&
      req.params.get('page') === '2',
  );

  request.flush(
    {
      debug: 'PRIVATE-CUSTOMER-EMAIL',
      stack: 'internal server stack',
    },
    {
      status: 503,
      statusText: 'Service Unavailable',
    },
  );

  expect(view().status).toBe('error');
  expect(view().errorCode).toBe('SERVER');
  expect(view().canRetry).toBeTrue();
  expect(view().error).not.toContain('PRIVATE');

  expect(monitoring.record).toHaveBeenCalledTimes(1);

  const record = monitoring.record.calls.mostRecent().args[0];

  expect(record.kind).toBe('load-failure');
  expect(record.errorCode).toBe('SERVER');
  expect(record.httpStatus).toBe(503);
  expect(record.trigger).toBe('route');

  expect(JSON.stringify(record))
    .not.toContain('PRIVATE-CUSTOMER-EMAIL');
  expect(JSON.stringify(record))
    .not.toContain('internal server stack');
});
~~~

Test này kiểm tra **hợp đồng báo lỗi**, không chỉ việc DOM có một alert. Nếu ai đó sửa monitoring thành **record(action)** hoặc **captureException(raw)**, test privacy trên sẽ phát hiện dữ liệu thừa.

### 20.4. Search mới thay search cũ; không báo cancel thành error

~~~typescript
it('B thay A, request A bị hủy và chỉ outcome B được ghi', () => {
  const view = store.selectSignal(selectOrdersView);

  facade.load({ status: 'open', page: 1 }, 'user');

  const requestA = http.expectOne(
    (req) => req.params.get('status') === 'open',
  );

  facade.load({ status: 'shipped', page: 1 }, 'user');

  expect(requestA.cancelled).toBeTrue();

  const requestB = http.expectOne(
    (req) => req.params.get('status') === 'shipped',
  );

  expect(view().query.status).toBe('shipped');
  expect(view().status).toBe('loading');

  requestB.flush({
    items: [
      {
        id: 'ORDER-B',
        status: 'shipped',
        totalCents: 1200,
      },
    ],
    total: 1,
  });

  expect(view().status).toBe('success');
  expect(view().items[0].id).toBe('ORDER-B');

  // Effect cơ bản chỉ report success/failed.
  // Hủy A không bị ghi nhận thành server error.
  expect(monitoring.record).toHaveBeenCalledTimes(1);
  expect(monitoring.record.calls.mostRecent().args[0].kind)
    .toBe('load-success');
});
~~~

Nếu ứng dụng bật biến thể **cancellation telemetry** ở phần 13, assertion về số record cần được thay đổi: sẽ có thêm một bản ghi **load-canceled**, nhưng vẫn **không** có load-failure của A.

### 20.5. Reset khi request đang chạy

~~~typescript
it('reset đưa state về idle và hủy HTTP pending', () => {
  const view = store.selectSignal(selectOrdersView);

  facade.load({ status: 'open', page: 3 }, 'user');

  const request = http.expectOne(
    (req) => req.params.get('page') === '3',
  );

  facade.reset();

  expect(request.cancelled).toBeTrue();
  expect(view().status).toBe('idle');
  expect(view().items).toEqual([]);

  // Teardown không được giả làm một lỗi HTTP.
  expect(monitoring.record).not.toHaveBeenCalled();
});
~~~

**Hai tầng bảo vệ:** reducer xóa state, Effect unsubscribe HTTP. Nếu một callback cũ vẫn phát ra do SDK khác, reducer guard tiếp tục loại nó. Logout/tenant switch cần test cả state, cancellation và khả năng data cũ xuất hiện lại.

### 20.6. Sau HTTP failure, retry vẫn hoạt động

~~~typescript
it('retry dùng requestId mới và phục hồi sau lỗi', () => {
  const view = store.selectSignal(selectOrdersView);
  const query = { status: 'open' as const, page: 1 };

  facade.load(query, 'user');

  const first = http.expectOne(
    (req) => req.params.get('status') === 'open',
  );

  first.flush(
    { message: 'Temporary error' },
    { status: 500, statusText: 'Server Error' },
  );

  expect(view().status).toBe('error');

  facade.load(query, 'retry');

  const second = http.expectOne(
    (req) => req.params.get('status') === 'open',
  );

  second.flush({
    items: [],
    total: 0,
  });

  expect(view().status).toBe('success');
  expect(view().items).toEqual([]);

  const records = monitoring.record.calls.allArgs().map(
    ([record]) => record,
  );

  expect(records.map((record) => record.kind)).toEqual([
    'load-failure',
    'load-success',
  ]);

  expect(records[0].requestId)
    .not.toBe(records[1].requestId);
  expect(records[1].trigger).toBe('retry');
});
~~~

**HTTP 500 không giết Effect**, vì catchError nằm bên trong switchMap. Request mới vẫn phát được và kết quả rỗng vẫn là success.

## 21. Component Angular đọc selector và hiển thị đúng lỗi

NgRx xử lý state; Angular Signals hỗ trợ component đọc và render. Component chỉ phát **ý định**, không phải action success/failed.

~~~typescript
// orders-page.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { OrdersFacade } from './orders.facade';
import { selectOrdersView } from './orders.selectors';

@Component({
  standalone: true,
  selector: 'app-orders-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './orders-page.html',
})
export class OrdersPageComponent {
  private readonly store = inject(Store);
  private readonly facade = inject(OrdersFacade);

  readonly view = this.store.selectSignal(selectOrdersView);

  showOpenOrders(): void {
    this.facade.load(
      { status: 'open', page: 1 },
      'user',
    );
  }

  showShippedOrders(): void {
    this.facade.load(
      { status: 'shipped', page: 1 },
      'user',
    );
  }

  retry(): void {
    const snapshot = this.view();

    if (!snapshot.canRetry) return;

    this.facade.load(snapshot.query, 'retry');
  }
}
~~~

~~~html
<h1>Đơn hàng</h1>

<button type="button" (click)="showOpenOrders()">
  Đang xử lý
</button>
<button type="button" (click)="showShippedOrders()">
  Đã giao
</button>

@let state = view();

@switch (state.status) {
  @case ('idle') {
    <p>Chọn bộ lọc để xem đơn hàng.</p>
  }

  @case ('loading') {
    <p role="status">Đang tải danh sách đơn hàng...</p>
  }

  @case ('error') {
    <p role="alert">{{ state.error }}</p>

    @if (state.canRetry) {
      <button type="button" (click)="retry()">
        Thử lại
      </button>
    }
  }

  @case ('success') {
    <p>Tổng số đơn phù hợp: {{ state.total }}</p>

    @if (state.items.length === 0) {
      <p>Không có đơn hàng nào phù hợp.</p>
    } @else {
      <ul>
        @for (order of state.items; track order.id) {
          <li>
            Mã đơn: {{ order.id }} —
            trạng thái: {{ order.status }}
          </li>
        }
      </ul>
    }
  }
}
~~~

**Tại sao component không gọi errorReporter?** Component chỉ sở hữu cách hiển thị; một lỗi HTTP có thể xuất hiện khi component đang ở background hoặc thay route. Báo cáo thuộc **outcome stream/data boundary**, không nên phụ thuộc việc một widget có được render hay không.

**Tại sao component không dispatch Load Failed?** Đó là sự kiện do API sinh. Nếu user cần báo lỗi thủ công, ví dụ “Gửi phản hồi”, đó là **một workflow support khác**, có action riêng với payload và chính sách privacy riêng.

### Nếu URL là nguồn sự thật của filter

Ví dụ này dispatch trực tiếp theo nút bấm để minh họa action. Nếu sản phẩm cần share link hoặc Back/Forward, hãy để component **navigate query params**, rồi route owner quan sát **queryParamMap** và gọi facade.load. Không vừa dispatch trực tiếp vừa update URL để vô tình tạo **hai Load Requested** từ một thao tác.

### Có nên hiện requestId cho người dùng?

Một mã hỗ trợ **opaque, không nhạy cảm, được tạo có quy tắc** có thể giúp support tra cứu lỗi. Nhưng **req-1** trong ví dụ chỉ duy nhất trong một service instance nên **không đủ để đối chiếu giữa các phiên/tabs**. Nếu muốn hiện mã hỗ trợ thực tế, ưu tiên server-issued traceId hoặc một correlation ID có scope và retention rõ; không hiển thị token hoặc ID nội bộ nhạy cảm.


## 22. Kết nối với log server, audit và hệ thống quan sát

Một action timeline ở browser chỉ giúp nhìn **ý định và kết quả phía client**. Nếu server gặp lỗi 503, backend có thể cần truy vết qua gateway, service và database. Cần một **correlation contract**, nhưng nó không đồng nghĩa tự gửi tất cả dữ liệu trong action cho backend.

### 22.1. Ba lớp dữ liệu theo dõi

~~~text
Angular application
  |
  +-- NgRx action
  |     type, requestId, queryKey, trigger, outcome
  |
  +-- Client telemetry
  |     operation class, code, status, duration, release
  |
  +-- HTTP/backend tracing
        server trace ID, gateway logs, service spans
        (không sao chép raw action/Store mặc định)
~~~

**NgRx action trace** giúp giải thích trạng thái UI. **Client telemetry** giúp biết số lượng lỗi/độ trễ mà client chứng kiến. **Backend trace** giúp biết lỗi phát sinh ở service nào và đường đi request. Một sự cố có thể cần đối chiếu cả ba.

### 22.2. Gắn correlation ID qua HTTP một cách an toàn

Nếu backend có giao ước chấp nhận header **X-Client-Request-Id**, client có thể gửi một **opaque ID** với mỗi HTTP request. Cần lưu ý:

- ID phải đủ duy nhất theo phạm vi hệ thống; bộ đếm **req-1** ở ví dụ không đủ nếu đối chiếu nhiều tab/thiết bị.
- Header chỉ gửi đến origin tin cậy; tránh phát tán thông tin qua endpoint bên thứ ba.
- Backend không được tin client ID như bằng chứng xác thực hoặc quyền truy cập.
- CORS và gateway phải cho phép header nếu request cross-origin.
- Backend có thể cấp **trace ID riêng** rồi trả về trong response header được phép đọc; adapter client chỉ lưu **ID đã validate**.
- Không đưa cookie, token hoặc user ID vào correlation ID chỉ vì tiện tìm log.

Một adapter HTTP minh họa cách truyền trace đã được cấp ở tầng client:

~~~typescript
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';

import type {
  OrderQuery,
  OrdersResponse,
} from './orders.models';
import type { RequestTrace } from './request-trace';

@Injectable({ providedIn: 'root' })
export class OrdersApiWithCorrelation {
  private readonly http = inject(HttpClient);

  search(query: OrderQuery, trace: RequestTrace) {
    return this.http.get<OrdersResponse>('/api/orders', {
      params: {
        status: query.status,
        page: String(query.page),
      },
      // Chỉ dùng nếu backend và chính sách privacy chấp nhận.
      headers: {
        'X-Client-Request-Id': trace.requestId,
      },
    });
  }
}
~~~

**Đây là phiên bản mở rộng, không chạy song song với OrdersApi ở phần 11.** Nếu dùng, Effect gọi **search(normalized, trace)** và phải thay generator ID bằng ID phù hợp correlation xuyên hệ thống. Không tự thêm header vào mọi request nếu backend chưa có hợp đồng.

### 22.3. Báo cáo lỗi tự động khác audit nghiệp vụ

Một action **[Orders API] Load Failed** chỉ mô tả **một lần tải thất bại**. Nó không có giá trị pháp lý chứng minh user đã thực hiện giao dịch, server đã nhận lệnh hay dữ liệu đã ghi. **Audit trail** có yêu cầu khác:

- Xác nhận identity và quyền ở server.
- Thời điểm đáng tin cậy, tính toàn vẹn và retention.
- Event business có semantics rõ và khó chỉnh sửa.
- Phân biệt hành động yêu cầu và hành động được server chấp thuận.
- Chính sách dữ liệu cá nhân và quyền truy cập báo cáo.

**Không coi Redux DevTools hoặc một mảng action ở client là audit log cuối cùng**. Với payment/order submit, theo dõi server transaction ID và idempotency; action request của client chỉ nói user đã thử thực hiện.

### 22.4. Giảm trùng lặp báo cáo lỗi

Một request có thể đồng thời kích hoạt:

1. **HttpInterceptor** tự log HTTP 503.
2. **OrdersMonitoringEffects** log Load Failed.
3. **GlobalErrorHandler** thu error không được catch.
4. Một component tự gọi errorReporter khi thấy error state.

Nếu cả bốn đều gửi alert cho cùng sự kiện, dashboard có thể đếm gấp nhiều lần. Chọn **một owner cho mỗi loại sự cố** hoặc thêm **dedup/correlation** ở reporter:

- Interceptor: network-level metrics, số attempts và endpoint class.
- Feature Effect: logical load, domain error code, trigger/retry.
- GlobalErrorHandler: exception không được xử lý, khác với HTTP failure đã được catch.
- UI: thông điệp cho người dùng, không tự tạo báo cáo kỹ thuật lặp.

Không bắt mọi tầng cùng log một raw exception. Việc có nhiều tín hiệu là hữu ích **nếu chúng trả lời các câu hỏi khác nhau và có khóa liên kết**.

## 23. Những lỗi thiết kế action khiến báo cáo sai

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Action chỉ tên **SetError** | Không biết feature/nguồn/lượt request | Source + event name + trace |
| Outcome không giữ requestId | Không phân biệt retry và response cũ | Giữ trace từ Load Requested |
| Query key không chuẩn hóa | Một query bị báo như nhiều yêu cầu khác nhau | Normalize trước dispatch |
| Raw HttpErrorResponse trong action | Có thể lộ URL/body, khó serialize | SafeRequestError với code/status |
| Error message là khóa báo cáo | Thay locale/text làm metrics bị phân mảnh | Enum error code ổn định |
| Reducer gọi monitoring SDK | Replay/test có thể gửi báo cáo trùng | Telemetry Effect hoặc adapter |
| Telemetry Effect dispatch chính action của nó | Loop hoặc action spam | dispatch: false khi không cần state |
| Reporter ghi toàn action success | Sao chép dữ liệu đơn hàng/PII | Allowlist metadata, resultCount |
| Retry mang lại requestId cũ | Không phân biệt các lượt | ID mới cho logical retry mới |
| Tự động retry được đếm là logical request mới | Sai rate và dashboard | Phân biệt attempts và logical loads |
| Hủy bằng switchMap được tính là lỗi server | False positive alerts | Cancellation là outcome riêng |
| Global switchMap cho nhiều entity | Hủy nhầm request độc lập | Per-key concurrency |
| takeUntil reset nhưng reducer không xóa state | Dữ liệu cũ còn hiển thị | Reset reducer và hủy Effect |
| Reducer reset nhưng Effect không hủy | Network vẫn chạy, tăng chi phí | Cancel theo owner và stale guard |
| Chỉ test success path | Không thấy lỗi retry/teardown/privacy | Error/cancel/stale/reporting tests |
| Một global error cho tất cả widget | Lỗi A hiển thị trong widget B | Error state theo query/entity key |
| Cùng action type cho sự kiện khác nghĩa | Không thể phân tích đáng tin | Action sources/events duy nhất |
| Runtime checks bị tắt để chứa Date/Map/Exception | Dễ có mutation và serialization bug | Chuẩn hóa payload và state |
| Feature DevTools toàn bộ người dùng production | Rủi ro lưu dữ liệu nhạy cảm | Redaction và policy môi trường |
| Client error action dùng như audit thanh toán | Không chứng minh server ghi nhận | Server audit/idempotency |
| Action schema thay đổi không cập nhật dashboard | Trend bị đứt, báo cáo sai | Versioning/mapping metric ổn định |
| Report một incident cho mỗi retry | Alert storm | Dedup theo issue, giới hạn/sampling |

### Cách nhận diện từ action timeline

~~~text
[Orders Page] Load Requested req-10
[Orders API]  Load Failed    req-10 code=SERVER
[Orders Page] Load Requested req-11 trigger=retry
[Orders API]  Load Failed    req-11 code=SERVER
[Orders Page] Load Requested req-12 trigger=retry
[Orders API]  Load Succeeded req-12
~~~

Đây là **ba logical load attempts do người dùng khởi phát**, trong đó có hai lần lỗi và một lần thành công. Đối với dashboard vận hành, có thể xem đây là một **chuỗi phục hồi của một thao tác người dùng** theo một session/flow identifier được ẩn danh, thay vì lập ba incident không liên quan. Hệ thống production cần quy tắc nhóm/thời hạn rõ, không chỉ so chuỗi keyword.

## 24. Bài tập tình huống và tự đối chiếu

Mỗi tình huống là một bài độc lập. Dữ kiện và con số ở từng bài chỉ áp dụng cho chính tình huống đó.

### Bài tập A — Action không có nguồn

Ứng dụng phát **SetError({ message: 'Failed' })** khi mở chi tiết đơn hàng. DevTools hiển thị action nhưng không biết thuộc GET nào.

**Yêu cầu:** Đề xuất tên action và tối thiểu ba trường payload.

**Tự đối chiếu:** Ví dụ **[Order Detail API] Load Failed** với **order/entity key**, **requestId** và **SafeRequestError { code, httpStatus, userMessage }**. Có thể thêm **trigger/durationMs** nếu phục vụ điều tra. Không gửi raw exception, token hoặc customer DTO vào telemetry.

### Bài tập B — Retry giống query

Người dùng tải **status=open,page=1**, gặp 503, nhấn Retry và GET sau thành công. Hai lượt đều hỏi cùng query.

**Yêu cầu:** Query key và requestId nên thế nào?

**Tự đối chiếu:** **Query key giữ nguyên** vì cùng tập dữ liệu; **requestId mới** cho retry, trigger = retry. Hai outcome cùng key vẫn phân biệt được; reducer chỉ nhận outcome của lượt đang loading.

### Bài tập C — Outcome cũ sau khi filter mới

~~~text
t0: Load Requested status=open     requestId=req-20
t1: Load Requested status=shipped  requestId=req-21
t2: Load Succeeded shipped        requestId=req-21
t3: Load Failed open              requestId=req-20
~~~

**Yêu cầu:** State cuối là gì? Có gửi telemetry cho lỗi req-20 không?

**Tự đối chiếu:** UI vẫn **success cho shipped**, reducer bỏ failure req-20. Nếu failure req-20 thực sự là một **network outcome** từ nguồn khác, monitoring có thể ghi một sự cố kỹ thuật của req-20, nhưng **không được gọi đó là lỗi UI hiện hành**. Nếu HTTP req-20 đã bị unsubscribe, thường sẽ không có failure action; cancellation có semantics khác và phải được phân loại riêng.

### Bài tập D — Báo cáo lỗi bị nhân đôi

Cùng HTTP 500 tạo ba bản ghi do HttpInterceptor, NgRx Error Effect và Component effect đều gọi reporter.

**Yêu cầu:** Quy tắc kiến trúc nào để không báo ba incident?

**Tự đối chiếu:** Định rõ **owner reporting cho mỗi loại sự kiện**; interceptor đo network attempts, feature telemetry đo logical load, global handler chỉ bắt unhandled exceptions. Nếu cùng báo một issue cần dedup bằng **correlation ID/request ID + operation + cửa sổ thời gian**; không log raw action ở tất cả tầng.

### Bài tập E — Lộ dữ liệu trong action log

**[Orders API] Load Succeeded** mang 250 đơn hàng; monitoring ghi nguyên action vào cloud log.

**Yêu cầu:** Điều gì cần thay trước tiên?

**Tự đối chiếu:** Trích xuất **allowlist metadata**: action type/metric name, requestId, duration, resultCount và trạng thái; không gửi list đơn hàng hoặc dữ liệu khách hàng. Data vẫn có thể cần trong action để reducer cập nhật Store, nhưng đường monitoring phải tách. Cân nhắc DevTools privacy riêng.

### Bài tập F — HTTP error payload không serializable

Effect dispatch **Load Failed({ error: new HttpErrorResponse(...) })**.

**Yêu cầu:** Nêu hai nguy cơ và giải pháp.

**Tự đối chiếu:** Raw error có thể mang nhiều field không phù hợp serialization và thông tin nhạy cảm/khó ổn định; DevTools/logging có thể phình hoặc lộ dữ liệu. Chuyển sang **SafeRequestError** bằng mapper ở Effect, chỉ giữ code/httpStatus/retryable/safeMessage.

### Bài tập G — Reducer tự báo sự cố

Trong reducer **on(Load Failed)**, code gọi **captureException**.

**Yêu cầu:** Vì sao điều này làm báo cáo kém tin cậy?

**Tự đối chiếu:** Reducer không còn thuần; cùng action qua test/replay/debug có thể gọi reporter nhiều lần, lỗi reporter làm hỏng state transition. Đặt tác vụ báo cáo trong **non-dispatching Effect/service**, reducer chỉ trả next state.

### Bài tập H — Tính tỷ lệ lỗi

Hệ thống ghi **120 logical loads**: **100 success**, **10 failure**, **10 cancellation**.

**Yêu cầu:** Tính failure rate trên terminal HTTP outcomes và cancellation rate trên tổng requested.

**Tự đối chiếu:** Terminal outcomes = **100 + 10 = 110**. Failure rate theo terminal outcomes = **10/110 ≈ 9,09%**. Cancellation rate theo requested = **10/120 ≈ 8,33%**. Ghi rõ mẫu số; không tính cancellation là HTTP failure.

### Bài tập I — Client requestId trùng giữa tab

Tab A và Tab B đều bắt đầu với **req-1** từ cùng mã generator. Monitoring dùng requestId làm khóa toàn cục duy nhất.

**Yêu cầu:** Sai ở đâu và sửa thế nào?

**Tự đối chiếu:** Counter chỉ duy nhất **trong một service instance**; hai tab có thể trùng. Nếu tracing xuyên tab/thiết bị, cần một **opaque globally unique correlation ID** hoặc backend trace ID; vẫn không mã hóa PII/token vào ID.

### Bài tập J — Lỗi 401 và 503

Người dùng gặp 401 khi hết phiên, sau đó một lần khác API 503 vì server quá tải.

**Yêu cầu:** Có nên cùng báo error = 'Failed' và cùng retryable=true không?

**Tự đối chiếu:** Không. **401 → UNAUTHORIZED, retryable=false**, thường cần auth flow; **503 → SERVER, retryable=true** cho GET có giới hạn/backoff. UI và telemetry dùng code ổn định; không dựa vào nội dung body tùy ý.

### Bài tập K — Hủy request cũ

User chuyển query A → B; switchMap unsubscribe GET A và B vẫn tải.

**Yêu cầu:** Có phát Load Failed(A) không? finalize có đồng nghĩa success không?

**Tự đối chiếu:** **Không** phát server failure cho A nếu chỉ bị unsubscribe; đây là cancellation/superseded. **finalize chạy cả khi complete/error/unsubscribe**, nên không đồng nghĩa success. Nếu muốn báo cancellation, dùng instrumentation riêng và chỉ ghi nguyên nhân khi thật sự biết.

### Bài tập L — Reset khi logout

User A logout trong khi GET A còn pending. Reducer reset state nhưng không hủy Effect.

**Yêu cầu:** Điều gì còn sai? Hai tầng bảo vệ?

**Tự đối chiếu:** HTTP vẫn hoạt động không cần thiết; một nguồn callback khác có thể phát outcome trễ. **Effect phải hủy theo event reset/logout**, reducer phải xóa state và giữ guard requestId/queryKey để không nhận dữ liệu cũ; session owner còn phải clear cache liên quan.

### Bài tập M — Dùng DevTools làm audit

Nhóm cho rằng action **[Checkout Page] Submit Clicked** đủ chứng minh một giao dịch đã được thanh toán.

**Yêu cầu:** Kết luận có hợp lệ không?

**Tự đối chiếu:** Không. Client action chỉ ghi ý định/nhấp nút, có thể bị giả hoặc mất; thanh toán cần **server-side authorization, transaction ID, xác nhận trạng thái và audit log đáng tin cậy**. NgRx là công cụ quản lý UI state, không thay dữ liệu kế toán.

### Bài tập N — Schema đổi và dashboard bị đứt

Trước release, dashboard lọc action **[Orders API] Load Failed**; sau release team đổi thành **[Common API] Error** và bỏ errorCode.

**Yêu cầu:** Làm sao giữ khả năng so sánh tỷ lệ lỗi giữa release?

**Tự đối chiếu:** Định nghĩa **stable metric name** như **orders.load.failure** tách khỏi action type, giữ **error code schema ổn định**, cập nhật adapter/test và migration cho event đã lưu nếu có. Không gộp nhiều domain error khác nghĩa thành một action chung mơ hồ.


## 25. Quy trình điều tra một lỗi bằng action và reducer

Khi người dùng báo “Bấm Retry rồi danh sách vẫn lỗi”, đừng chỉnh ngẫu nhiên cả component, reducer và HTTP. Hãy đi theo đường dữ liệu để xác định tầng nào làm sai.

~~~mermaid
flowchart TD
    A["Người dùng báo lỗi"] --> B{"Có Load Requested?"}
    B -->|Không| C["Kiểm tra UI, Router, facade"]
    B -->|Có| D{"Reducer chuyển loading đúng trace?"}
    D -->|Không| E["Kiểm tra action payload, queryKey, feature registration"]
    D -->|Có| F{"Effect tạo HTTP đúng?"}
    F -->|Không| G["Kiểm tra provideEffects, ofType, cancellation"]
    F -->|Có| H{"HTTP có outcome?"}
    H -->|Không| I["Kiểm tra timeout, unsubscribe, pending"]
    H -->|Có| J{"Outcome khớp requestId?"}
    J -->|Không| K["Stale outcome: xem request mới/reset"]
    J -->|Có| L{"State và selector đúng?"}
    L -->|Không| M["Kiểm tra reducer/selector bất biến"]
    L -->|Có| N["Kiểm tra template và telemetry"]
~~~

### Các bước kiểm tra thực tế

1. **Xác định action type**: có đúng source **[Orders Page]** hay báo lỗi từ feature khác?
2. **So requestId/queryKey** ở Load Requested và Load Succeeded/Failed; có sai key hoặc reuse ID?
3. **So trigger**: đây là tải do route, user, retry hay refresh?
4. **So status reducer**: có chuyển loading, rồi error/success theo đúng outcome? Outcome cũ được bỏ có chủ đích không?
5. **Kiểm tra Effect registration**: cùng feature có bị provide trùng hoặc chưa được đăng ký không?
6. **Kiểm tra số GET**: có hai subscription lạnh gây duplicate HTTP?
7. **Kiểm tra cancellation**: request bị switchMap thay thế, takeUntil reset hay owner teardown?
8. **Kiểm tra error mapper**: HTTP status 503 đã chuyển thành SERVER chưa, có giữ raw body ngoài ý muốn không?
9. **Kiểm tra monitoring**: reporter có nhận allowlist metadata, bị log trùng tại interceptor/component không?
10. **Kiểm tra session/tenant**: lỗi hoặc data này có thuộc phiên khác không? Reset đã xóa pending/data cũ chưa?
11. **Kiểm tra UI**: selectOrdersView có phản ánh trạng thái mới, component có dùng đúng Signal selector và template đã hiển thị chưa?
12. **Kiểm tra thử nghiệm hồi quy**: viết một test tái hiện đúng timeline thay vì chỉ chờ “thử lại bằng tay” hết lỗi.

### Ví dụ lỗi cụ thể

~~~text
[Orders Page] Load Requested req-61, query=["open",1]
[Orders Page] Load Requested req-62, query=["shipped",1]
[Orders API]  Load Failed    req-61, code=SERVER
[Orders API]  Load Succeeded req-62
~~~

**Nếu UI cuối là error**, reducer hoặc selector đang sai vì **failure req-61** không còn thuộc current request. Nếu telemetry vẫn có một record technical failure của req-61, cần xác định nó là lỗi API thật hay callback từ nguồn không hợp tác hủy; không tự diễn giải đây là lỗi của UI đang xem query shipped.

### Những gì chưa thể suy ra từ action trace

- Backend đã rollback hay chưa khi client unsubscribe.
- 401 có phải do user không có quyền, token hết hạn hay service authentication lỗi.
- Lỗi có ảnh hưởng bao nhiêu người khác ngoài phiên này.
- Một POST thanh toán có được commit hay chưa.
- Dữ liệu trong client Store là authority cuối cùng hay chỉ snapshot.
- Một event được gửi tới monitoring SDK có được backend lưu thành công hay không.

Để trả lời, cần bổ sung backend trace, transaction records, metrics, health checks hoặc service logs theo quyền truy cập và retention phù hợp.

## 26. Checklist trước khi phát hành action/reporting contract

### Action và trách nhiệm

1. **Mỗi action type có source và ý nghĩa đủ rõ không?** Có phân biệt UI intent và API outcome?
2. Có giữ tên ổn định để DevTools/monitoring đọc được giữa các phiên bản không?
3. Payload có đủ để biết **feature, requestId, queryKey, trigger** khi cần truy vết không?
4. Có tránh ép metadata HTTP lên action đồng bộ không liên quan không?
5. **RequestId được cấp tại một boundary chung**, không trùng trong scope state đang sống?
6. Retry thủ công có requestId mới, còn queryKey giữ nguyên nếu query không đổi không?
7. Nếu cần trace xuyên hệ thống, có ID thực sự phù hợp và được backend chấp nhận không?
8. Action outcome có giữ trace từ request bắt đầu, thay vì tạo một trace mới khi response về không?
9. Action payload có **plain JSON values**, tránh Date/Function/Observable/HttpErrorResponse thô không?

### Reducer, selector và state

10. Reducer có **thuần, bất biến và không gọi I/O/monitoring** không?
11. Có **requestId + queryKey guard** để từ chối outcome cũ, kể cả cùng query nhưng retry mới không?
12. **Reset** có xóa error/data đúng phạm vi owner và ngăn outcome sau logout hồi sinh state cũ không?
13. **Loading/success/empty/error** có được phân biệt bằng state union thay vì boolean mâu thuẫn không?
14. Selector có cung cấp **safe userMessage/errorCode/retryable** mà không phơi raw exception không?
15. Dữ liệu dẫn xuất như count có được tính từ state hợp lệ không?
16. Nếu nhiều request độc lập, có state theo key/entity thay vì một global loading/error không?
17. Có tránh dùng action creators như “cơ chế phân quyền” thay cho server authorization không?

### Effect, cancel, retry

18. Có đặt **catchError trong inner HTTP** để một lỗi không giết stream action về sau không?
19. Có chọn đúng **switchMap/mergeMap/concatMap/exhaustMap** theo semantics nghiệp vụ không?
20. **Reset/logout/owner teardown** có hủy HTTP đúng lúc và không phát false server error không?
21. Có phân biệt **logical load** với HTTP attempts khi dùng retry/backoff không?
22. Với mutation, có idempotency/transaction reconciliation thay vì giả định unsubscribe = rollback không?
23. Có tránh hai GET trùng do Router resolver, component và Effect cùng tải một DTO không?

### Báo cáo lỗi và quyền riêng tư

24. SafeRequestError có **code ổn định, httpStatus, retryable và userMessage an toàn** không?
25. Reporter chỉ nhận **allowlist metadata**, không nhận raw order payload, URL/query nhạy cảm, headers hoặc stack không?
26. Monitoring Effect có **dispatch: false** nếu không có state cần cập nhật không?
27. Adapter có xử lý lỗi SDK mà không làm hỏng Effect nghiệp vụ không?
28. Có quy tắc phân biệt **success, failure, cancellation và stale ignored outcome** không?
29. Có tránh báo cùng một incident ở interceptor, Effect, component và GlobalErrorHandler không?
30. Có định nghĩa **mẫu số và đơn vị** cho failure rate, retry rate và HTTP attempt count không?
31. Có chính sách DevTools/runtime checks/log retention/sampling/redaction theo môi trường không?
32. Khi logout/đổi tenant, dữ liệu user-scoped trong Store, HTTP, telemetry queues có được xử lý đúng không?

### Kiểm thử và vận hành

33. Test reducer có bao phủ **success, error, stale query, stale same-query retry và reset** không?
34. Test selector có bảo đảm UI không nhận raw error body và có phân biệt empty với failure không?
35. Test HttpTestingController có chứng minh request mới hủy request cũ và reset hủy pending không?
36. Test telemetry có bảo đảm **không log DTO/PII**, code/status/duration đúng và không double-report không?
37. Test sau HTTP failure có chứng minh Effect vẫn nhận yêu cầu mới không?
38. Test deep link/lazy providers có chứng minh feature actions/effects được đăng ký trước khi UI sử dụng không?
39. Khi action schema thay đổi, dashboard metric mappings và test có được cập nhật cùng release không?
40. Đội ngũ có một **owner cụ thể** cho việc sửa contract, sửa logging và điều tra sự cố không?

## 27. Tóm tắt: action phải giải thích được điều gì đã xảy ra

Một hệ thống có thể có nhiều action nhưng vẫn **khó theo dõi lỗi** nếu các action chỉ mô tả thao tác gán field. Cấu trúc tốt cần một câu chuyện nhất quán:

~~~text
[Orders Page] Load Requested
    trace: requestId, queryKey, trigger, startedAtMs
                    |
                    v
            NgRx reducer -> loading
                    |
                    v
            RxJS Effect -> HTTP GET
                    |
          +---------+-----------+
          |                     |
          v                     v
     Load Succeeded         Load Failed
     trace giữ nguyên       trace giữ nguyên
     data hợp lệ            SafeRequestError
          |                     |
          +----------+----------+
                     |
                     v
      Reducer so requestId + queryKey
          |                     |
        đúng                  cũ/sai
          |                     |
          v                     v
     cập nhật state          giữ state cũ
          |
          v
      selector / Store.selectSignal
          |
          v
      Angular UI: success/empty/error

Song song:
  OrdersMonitoringEffects (dispatch: false)
    -> allowlist metadata (không raw DTO/error)
    -> metrics / tracing / hỗ trợ chẩn đoán
~~~

**Ba nguyên tắc cốt lõi:**

1. **Action diễn đạt ý định và outcome:** nguồn phát rõ ràng, tên có ý nghĩa nghiệp vụ, payload đủ truy vết cùng key và requestId.
2. **Reducer chỉ quyết định state:** thuần, bất biến, kiểm soát lượt request hiện hành, không gọi monitoring hoặc HTTP.
3. **Báo cáo lỗi là một boundary riêng:** Error được chuẩn hóa, telemetry chỉ gửi trường cho phép; hủy và retry có semantics riêng; chỉ số vận hành có đơn vị và mẫu số xác định.

**Signals** giúp Angular component đọc state thuận tiện, **RxJS** quản lý concurrency/cancellation, và **NgRx** giữ action/reducer/selector/effect nhất quán. Một cấu trúc action phù hợp **không chỉ giúp tìm ra lỗi**, mà còn giúp tránh lỗi được báo sai, đếm sai hoặc làm lộ dữ liệu khi ứng dụng mở rộng.

### Tài liệu chính thức tham khảo theo phiên bản dự án

- [NgRx Store Actions](https://ngrx.io/guide/store/actions)
- [NgRx Store Reducers](https://ngrx.io/guide/store/reducers)
- [NgRx Store Selectors](https://ngrx.io/guide/store/selectors)
- [NgRx Effects](https://ngrx.io/guide/effects)
- [NgRx Runtime Checks](https://ngrx.io/guide/store/configuration/runtime-checks)
- [Angular HTTP Testing](https://angular.dev/guide/http/testing)

Bài học này trình bày hợp đồng kiến trúc và ví dụ để người học tự áp dụng. **Chạy test tích hợp, rà soát bảo mật production và vòng Content QA chuyên môn thuộc các bước kiểm tra tiếp theo**, không đồng nghĩa đã chạy hoặc publish trong bước viết Markdown.














