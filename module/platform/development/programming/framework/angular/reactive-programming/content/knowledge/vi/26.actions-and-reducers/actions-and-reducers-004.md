# Tạo reducer thuần và giữ phép chuyển trạng thái có tính xác định

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, ứng dụng Angular tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy yêu cầu lỗi thời và kiểm thử những chuyển đổi trạng thái. Với **NgRx Store**, reducer là nơi chuyển **một trạng thái cũ và một action đã xảy ra** thành **trạng thái mới**. Chất lượng của phép chuyển đổi này quyết định mức độ dễ kiểm thử, replay, debug và mở rộng ứng dụng.

Bài thuộc chương **Action và reducer** và tập trung vào đề mục **“Tạo reducer thuần và giữ phép chuyển trạng thái có tính xác định”**.

Sau khi học xong, bạn có thể:

1. Định nghĩa **hàm thuần (pure function)**, **tính xác định (determinism)** và **cập nhật bất biến (immutable update)** trong một reducer.
2. Dùng `createActionGroup`, `props`, `emptyProps`, `createReducer` và `on` để mô tả những chuyển đổi trạng thái có kiểu rõ ràng.
3. Tổ chức một feature state với **một nguồn sự thật**, dữ liệu chuẩn hóa theo ID, trạng thái tải và **request identity**.
4. Tách mọi side effect như HTTP, `Date.now()`, `Math.random()`, router, storage, analytics và timer khỏi reducer.
5. Viết guard để một phản hồi lỗi thời không ghi đè trạng thái hiện hành, kể cả trường hợp **A → B → A** với cùng query key nhưng khác lượt request.
6. Dùng selector hoặc `Store.selectSignal` để dẫn xuất dữ liệu, thay vì lưu những bản sao writable không cần thiết.
7. Viết unit test kiểm tra **cùng input → cùng output**, không mutate input, giữ reference khi no-op và xử lý đúng các chuỗi action.
8. Hiểu ranh giới giữa reducer thuần và NgRx Effects/RxJS khi xử lý bất đồng bộ.

> **Nguyên tắc cốt lõi:** reducer phải trả lời được câu hỏi “với `state S` và `action A` đã cho, kết quả là gì?” mà **không cần biết thời gian hiện tại, mạng, router, trình duyệt, người dùng đang đăng nhập ngoài action/state, hoặc lịch thực thi bất đồng bộ**.

## 1. Reducer là một phép chuyển trạng thái

Mô hình:

\[
S_{n+1} = R(S_n, A_n)
\]

Trong đó:

- `S_n` là state tại bước `n`.
- `A_n` là action mô tả sự kiện xảy ra.
- `R` là reducer.
- `S_{n+1}` là state kế tiếp.

Ví dụ tối giản:

```ts
interface CounterState {
  readonly count: number;
}

type CounterAction =
  | { readonly type: 'increment' }
  | { readonly type: 'reset' };

function counterReducer(
  state: CounterState,
  action: CounterAction
): CounterState {
  switch (action.type) {
    case 'increment':
      return { count: state.count + 1 };

    case 'reset':
      return { count: 0 };

    default:
      return state;
  }
}
```

Nếu input luôn là:

```ts
const state = { count: 2 };
const action = { type: 'increment' } as const;
```

thì kết quả về **giá trị** luôn là `{ count: 3 }`. Reducer không cần gọi API, kiểm tra đồng hồ hay đọc biến toàn cục.

### 1.1. Ba điều kiện để reducer tốt

| Tính chất | Yêu cầu | Dấu hiệu vi phạm |
| --- | --- | --- |
| **Thuần** | Không có side effect có thể quan sát ngoài giá trị trả về; không mutate tham số | Gọi HTTP, ghi storage, thay object state cũ |
| **Xác định** | Cùng giá trị state và action → cùng giá trị next state | `Date.now()`, `Math.random()`, đọc global mutable |
| **Bất biến** | Thay đổi tạo state/object mới tại những nhánh cần thay; không sửa cây cũ | `state.items.push(...)` rồi `return state` |

**Thuần** và **xác định** liên hệ chặt nhưng không hoàn toàn đồng nghĩa:

- Một hàm không ghi ra bên ngoài nhưng đọc `Math.random()` vẫn **không xác định**.
- Một hàm luôn cho cùng output nhưng `console.log` hoặc ghi `localStorage` trong lúc chạy vẫn có **side effect**, nên không phải reducer thuần theo hợp đồng mong muốn.
- Một hàm nhận cùng input rồi **mutate chính input** có thể cho cùng kết quả lần đầu nhưng làm các lần tiếp theo phụ thuộc vào thứ tự gọi; nó không thuần.

### 1.2. “Cùng kết quả” không bắt buộc “cùng object reference”

```ts
function pureButAllocating(state: CounterState): CounterState {
  return { count: state.count };
}

const a = pureButAllocating({ count: 2 });
const b = pureButAllocating({ count: 2 });

// Giá trị bằng nhau:
a.count === b.count; // true

// Nhưng reference có thể khác nhau:
a === b; // false
```

Determinism là **tính nhất quán về giá trị/ý nghĩa**, không bắt buộc các lần gọi độc lập phải trả chính cùng một object. Tuy nhiên khi **action không làm thay đổi gì**, reducer nên `return state` để giữ reference, giúp selector memoization và các consumer tránh cập nhật thừa.

### 1.3. Không phải tính idempotent

Một reducer có action `increment`:

```text
count=2 + increment → count=3
count=3 + increment → count=4
```

Nó vẫn **hoàn toàn xác định** dù lặp action hai lần cho kết quả khác với lặp một lần. **Idempotency** là tính chất khác: thực hiện cùng một thao tác nhiều lần có kết quả cuối như thực hiện một lần, ví dụ “đặt theme thành dark”.

Đừng kỳ vọng mọi action đều idempotent; hãy xác định rõ ngữ nghĩa của từng sự kiện.

## 2. Vì sao NgRx cần reducer thuần?

NgRx Store xử lý một luồng action theo thứ tự. Reducer nhận các action và cập nhật state đồng bộ. Selector dẫn xuất dữ liệu từ state; Effect xử lý công việc bất đồng bộ và phát action kết quả.

```mermaid
flowchart TD
    UI["Angular component"] -->|"dispatch action"| STORE["NgRx Store"]
    STORE --> ACTION["Action đã có payload"]
    ACTION --> RED["Reducer thuần R(state, action)"]
    RED --> NEXT["State kế tiếp"]
    NEXT --> SELECT["Selectors / selectSignal"]
    SELECT --> UI
    ACTION --> FX["NgRx Effects"]
    FX -->|"HTTP / Router / Timer"| EXT["Hệ thống bên ngoài"]
    EXT -->|"success / failure action"| STORE
```

Khi reducer thuần và xác định:

- **Unit test đơn giản:** gọi reducer như một hàm, không cần Angular TestBed hoặc server.
- **Lập luận theo action sequence:** cùng state ban đầu và cùng action log → cùng các trạng thái kế tiếp, miễn hàm và phiên bản code không đổi.
- **Debug dễ hơn:** lỗi biến đổi state có thể xác định bằng action và state trước/sau.
- **Selector đáng tin:** việc update immutable tạo identity mới cho các nhánh thật sự thay đổi.
- **Kiểm soát race:** response HTTP cũ mang request ID có thể bị reducer loại bỏ theo điều kiện thuần.

**Giới hạn của replay:** nếu code reducer, schema, logic migration hoặc dữ liệu action đầu vào thay đổi, việc replay có thể có kết quả khác giữa các phiên bản ứng dụng. Nguyên tắc không phải “time travel luôn khôi phục thế giới ngoài”, mà là **reducer không tự tạo yếu tố bất định**.

## 3. Đặt ranh giới: action mô tả sự kiện, reducer mô tả kết quả

Hãy tưởng tượng một màn hình tìm kiếm khóa học:

- Người dùng đổi bộ lọc từ `angular` sang `rxjs`.
- UI cần tải dữ liệu mới.
- Người dùng chọn một khóa học từ kết quả.
- Server trả kết quả của truy vấn cũ **sau** kết quả mới.

Thiết kế tốt tách:

1. **Action đầu vào:** “bộ lọc đã đổi”, “yêu cầu tải đã bắt đầu”, “API đã tải thành công/thất bại”.
2. **Reducer:** đổi `query`, `status`, `items`, `selectedId` theo action và guard.
3. **Effect:** tạo request ID, gửi HTTP, hủy request lỗi thời và dispatch action success/failure.
4. **Selector:** tìm khóa học đang chọn, đếm số item, tính khả năng hiển thị.

### 3.1. Action có kiểu và payload rõ ràng

```ts
import {
  createActionGroup,
  emptyProps,
  props
} from '@ngrx/store';

interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

interface CourseQuery {
  readonly term: string;
  readonly category: 'all' | 'angular' | 'rxjs';
}

export const CoursesActions = createActionGroup({
  source: 'Courses',
  events: {
    'Query Changed': props<{ query: CourseQuery }>(),
    'Reload Requested': emptyProps(),
    'Load Requested': props<{
      requestId: string;
      queryKey: string;
    }>(),
    'Load Succeeded': props<{
      requestId: string;
      queryKey: string;
      courses: readonly Course[];
    }>(),
    'Load Failed': props<{
      requestId: string;
      queryKey: string;
      message: string;
    }>(),
    'Course Selected': props<{ id: string | null }>(),
    'Course Updated': props<{ course: Course }>(),
    Reset: emptyProps()
  }
});
```

NgRx tạo những action creator tương ứng:

```ts
CoursesActions.queryChanged({
  query: { term: 'rxjs', category: 'all' }
});

CoursesActions.reloadRequested();

CoursesActions.loadRequested({
  requestId: 'r-12',
  queryKey: '["rxjs","all"]'
});

CoursesActions.courseSelected({ id: 'C202' });

CoursesActions.reset();
```

**Chú ý:** `'Load Requested'` và `'Load Succeeded'` là **hai sự kiện khác nhau**. Một action “bắt đầu tải” không bảo đảm có dữ liệu. HTTP không chạy trong reducer; Effect sẽ tạo action kết quả.

### 3.2. Chọn tên event, không chỉ tên setter

| Mơ hồ hoặc dễ lộ mutation | Diễn đạt sự kiện có nghĩa |
| --- | --- |
| `setState(anything)` | `queryChanged({ query })` |
| `setLoading(true)` từ component | `loadRequested({ requestId, queryKey })` |
| `setItems(items)` từ mọi nơi | `loadSucceeded({ requestId, queryKey, courses })` |
| `setError(errorObject)` | `loadFailed({ requestId, queryKey, message })` |
| `setSelectedId(id)` | `courseSelected({ id })` |
| `setCourse(course)` | `courseUpdated({ course })` sau API xác nhận |

Không phải setter action luôn sai: có những action `setTheme` phù hợp. Nhưng với nghiệp vụ tải bất đồng bộ, tên action rõ **nguồn và ngữ nghĩa sự kiện** giúp phân biệt request, thành công, lỗi, rollback và reset.

### 3.3. Action phải thích hợp cho serializability

```ts
// Nên đưa vào action:
{ message: 'Không tải được khóa học.' }
{ savedAtIso: '2026-12-16T08:00:00Z' }
{ requestId: 'r-12' }

// Tránh đưa vào action:
new Error('HTTP 503')
new Date()
new Subscription()
new File([], 'image.png')
document.querySelector('button')
```

Các object có method, reference DOM/Observable hay dữ liệu không serialize được làm action log, persistence, devtools và runtime checks khó dự đoán. NgRx có các kiểm tra runtime giúp phát hiện action/state không thuần hoặc không serializable theo cấu hình; nhưng **runtime checks không thay thế thiết kế**.

## 4. Thiết kế state với invariants được viết trước

Ta dùng cùng một feature Courses trong toàn bài.

```ts
// courses.models.ts

export interface Course {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

export interface CourseQuery {
  readonly term: string;
  readonly category: 'all' | 'angular' | 'rxjs';
}

export type LoadStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface CoursesState {
  readonly query: CourseQuery;
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Course>>;
  readonly selectedId: string | null;
  readonly status: LoadStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

export const initialCoursesState: CoursesState = {
  query: { term: '', category: 'all' },
  ids: [],
  entities: {},
  selectedId: null,
  status: 'idle',
  activeRequestId: null,
  error: null
};
```

### 4.1. Vì sao tách `ids` và `entities`?

Một array `Course[]` đơn giản đủ cho danh sách nhỏ. Ở đây dùng cấu trúc chuẩn hóa để minh họa cách cập nhật một thực thể theo ID mà không sao chép cả mảng object:

```text
ids: ['C101', 'C202']

entities: {
  C101: { id:'C101', title:'Angular Signals', level:'basic' },
  C202: { id:'C202', title:'RxJS nâng cao', level:'advanced' }
}
```

- `ids` giữ thứ tự hiển thị do response quy định.
- `entities` tra cứu theo ID.
- `selectedId` là **nguồn lựa chọn**, còn `selectedCourse` là giá trị dẫn xuất.
- `status`, `error` và `activeRequestId` mô tả **một lượt tải hiện hành**.

Với tập dữ liệu lớn, `@ngrx/entity` cung cấp adapter/selectors để chuẩn hóa thuận tiện. Bài này viết phép biến đổi thuần thủ công để thấy rõ điều kiện bất biến.

### 4.2. Invariants của ví dụ

1. Mỗi ID có tối đa một entry trong `ids`.
2. Mọi ID trong `ids` đều có entity tương ứng.
3. Nếu `selectedId !== null`, entity được chọn phải có trong `entities`.
4. `activeRequestId` khác null **chỉ khi** `status === 'loading'`.
5. Một action success/failure **chỉ có quyền sửa state** nếu `requestId` và `queryKey` khớp với request đang hoạt động.
6. Đổi query loại bỏ danh sách/selection của query cũ theo UX của ví dụ và làm vô hiệu hóa request cũ.
7. Một action không liên quan hoặc không hợp lệ **không làm đổi state**.
8. Mọi phép chuyển đổi là đồng bộ và không sửa object của state cũ.

Những invariants này là **hợp đồng của feature ví dụ**. Một sản phẩm khác có thể muốn giữ danh sách stale trong lúc refetch; khi đó cần trạng thái `stale/refreshing` rõ ràng, không tự giữ item cũ dưới nhãn truy vấn mới.

### 4.3. Query key cần dựa trên tham số server thực sự sử dụng

```ts
export function normalizeQuery(query: CourseQuery): CourseQuery {
  return {
    term: query.term.trim(),
    category: query.category
  };
}

export function keyOf(query: CourseQuery): string {
  const normalized = normalizeQuery(query);

  return JSON.stringify([
    normalized.term,
    normalized.category
  ]);
}
```

Hàm `normalizeQuery` và `keyOf` là **hàm thuần**: cùng query luôn cho cùng kết quả, không đọc thời gian hoặc mutation toàn cục.

Nếu server còn phụ thuộc `sort`, `page`, `pageSize`, `locale`, `tenantId` hoặc permission scope, key phải chứa đủ những trường có ảnh hưởng. Key chỉ phục vụ đồng bộ state/cache client; server vẫn kiểm tra quyền.

## 5. Viết reducer thuần bằng `createReducer` và `on`

Đây là mã reducer hoàn chỉnh cho mô hình trên. Các helper là **hàm thuần** và nằm cùng tầng state, không gọi HTTP.

### 5.1. Hàm tạo index không mutate action payload

```ts
// courses.reducer.ts

import { createFeature, createReducer, on } from '@ngrx/store';
import { CoursesActions } from './courses.actions';
import {
  Course,
  CoursesState,
  initialCoursesState
} from './courses.models';
import { keyOf, normalizeQuery } from './courses.query';

// Sao chép từng object Course (các field trong ví dụ là primitive).
function indexCourses(courses: readonly Course[]): {
  ids: readonly string[];
  entities: Readonly<Record<string, Course>>;
} {
  const ids = [...new Set(courses.map(course => course.id))];

  // Object.fromEntries tạo các property theo ID, kể cả ID đặc biệt
  // như "__proto__", thay vì gán trực tiếp vào một object thường.
  const entities = Object.fromEntries(
    courses.map(course => [course.id, { ...course }] as const)
  ) as Record<string, Course>;

  return { ids, entities };
}

function ownsCourse(
  entities: Readonly<Record<string, Course>>,
  id: string
): boolean {
  return Object.prototype.hasOwnProperty.call(entities, id);
}

function isCurrentRequest(
  state: CoursesState,
  requestId: string,
  queryKey: string
): boolean {
  return state.status === 'loading' &&
    state.activeRequestId === requestId &&
    keyOf(state.query) === queryKey;
}
```

Ở hệ thống thật, API data cần được **validate ở biên nhận dữ liệu**. Helper trên giả định mỗi `Course` đã có `id/title/level` đúng schema. Nó clone object đơn giản để tránh giữ reference mutable từ payload; với model có object lồng nhau, cần chiến lược bất biến phù hợp từng tầng.

`Set` trong `indexCourses` chỉ là biến cục bộ được tạo trong mỗi lần gọi, không dựa vào state ngoài. Vì vậy helper vẫn **thuần**, dù nó tạo các object mới bên trong.

### 5.2. Reducer

```ts
// Tiếp tục trong courses.reducer.ts

const reducer = createReducer(
  initialCoursesState,

  // Query thay đổi -> bỏ dữ liệu scope cũ và request cũ.
  on(CoursesActions.queryChanged, (state, { query }) => {
    const nextQuery = normalizeQuery(query);

    // Không có thay đổi thực sự theo hợp đồng query server.
    if (keyOf(state.query) === keyOf(nextQuery)) {
      return state;
    }

    return {
      ...state,
      query: nextQuery,
      ids: [],
      entities: {},
      selectedId: null,
      status: 'idle' as const,
      activeRequestId: null,
      error: null
    };
  }),

  // 'Reload Requested' chỉ mô tả ý định.
  // Effect sẽ phát tiếp 'Load Requested' sau khi có requestId.
  on(CoursesActions.reloadRequested, state => state),

  on(
    CoursesActions.loadRequested,
    (state, { requestId, queryKey }) => {
      if (
        !requestId ||
        keyOf(state.query) !== queryKey
      ) {
        return state;
      }

      if (
        state.status === 'loading' &&
        state.activeRequestId === requestId
      ) {
        return state;
      }

      return {
        ...state,
        status: 'loading' as const,
        activeRequestId: requestId,
        error: null
      };
    }
  ),

  on(
    CoursesActions.loadSucceeded,
    (state, { requestId, queryKey, courses }) => {
      if (!isCurrentRequest(state, requestId, queryKey)) {
        return state;
      }

      const next = indexCourses(courses);

      return {
        ...state,
        ids: next.ids,
        entities: next.entities,
        selectedId:
          state.selectedId !== null &&
          ownsCourse(next.entities, state.selectedId)
            ? state.selectedId
            : null,
        status: 'ready' as const,
        activeRequestId: null,
        error: null
      };
    }
  ),

  on(
    CoursesActions.loadFailed,
    (state, { requestId, queryKey, message }) => {
      if (!isCurrentRequest(state, requestId, queryKey)) {
        return state;
      }

      return {
        ...state,
        status: 'error' as const,
        activeRequestId: null,
        error: message
      };
    }
  ),

  on(CoursesActions.courseSelected, (state, { id }) => {
    if (id === state.selectedId) return state;

    if (id !== null && !ownsCourse(state.entities, id)) {
      return state;
    }

    return {
      ...state,
      selectedId: id
    };
  }),

  // Chỉ gọi sau khi server/luồng nghiệp vụ đã xác nhận
  // phiên bản Course canonical mới.
  on(CoursesActions.courseUpdated, (state, { course }) => {
    if (!ownsCourse(state.entities, course.id)) {
      return state;
    }

    const previous = state.entities[course.id];

    if (
      previous.title === course.title &&
      previous.level === course.level
    ) {
      return state;
    }

    return {
      ...state,
      entities: {
        ...state.entities,
        [course.id]: { ...course }
      }
    };
  }),

  on(CoursesActions.reset, () => initialCoursesState)
);

export const coursesFeature = createFeature({
  name: 'courses',
  reducer
});
```

Mã chủ đích không gọi `Date.now()`, `Math.random()`, `fetch`, `HttpClient`, `localStorage`, `router.navigate`, `console.log`, `subscribe` hay `signal.set` từ bất kỳ handler `on(...)` nào.

### 5.3. Vì sao `reloadRequested` có handler no-op?

`reloadRequested` là **sự kiện người dùng yêu cầu tải lại**. Nó không tự có `requestId`; Effect cần tạo request identity ở bên ngoài reducer.

Do đó:

```ts
on(CoursesActions.reloadRequested, state => state)
```

chỉ giữ nguyên state. **Không bắt buộc** phải khai báo handler này — reducer mặc định cũng giữ state khi không có handler. Bài học thêm handler để làm rõ thiết kế: một action có thể kích hoạt Effect mà không trực tiếp sửa state; action `loadRequested` tiếp theo mới đưa state sang `loading`.

### 5.4. Điều kiện current-request là phép toán thuần

```ts
state.status === 'loading' &&
state.activeRequestId === requestId &&
keyOf(state.query) === queryKey
```

Tất cả dữ liệu cần thiết đã nằm trong **state/action**. Reducer không cần hỏi request nào hiện chạy ở service bên ngoài, hay đọc một biến `let latestRequestId` global.

Điều này giúp replay một chuỗi action từ initial state có thể tái dựng chính những quyết định chấp nhận/bỏ kết quả như lúc đầu.

### 5.5. Vì sao hành động cập nhật Course không tự gửi PUT?

`courseUpdated` trong ví dụ nghĩa là **một phiên bản được chấp nhận** của Course đã xuất hiện, ví dụ từ response server. Reducer cập nhật dictionary bất biến. Việc gọi `PATCH /api/courses/:id` phải nằm trong Effect/service.

Nếu cần optimistic update trước xác nhận, hãy có state/event tường minh như `updateRequested`, `updateSucceeded`, `updateFailed` và một chính sách rollback/reconcile chống response cũ. Không âm thầm coi object nhập từ form là dữ liệu server canonical.

## 6. Theo dõi phép chuyển trạng thái từng bước

Bắt đầu từ:

```ts
const s0 = initialCoursesState;
```

### 6.1. Người dùng tìm Angular

```ts
const queryA: CourseQuery = {
  term: 'angular',
  category: 'all'
};

const s1 = coursesFeature.reducer(
  s0,
  CoursesActions.queryChanged({ query: queryA })
);
```

Kỳ vọng:

```text
s1.query = { term: "angular", category: "all" }
s1.ids = []
s1.status = "idle"
s1.activeRequestId = null
s1.error = null

s0 không bị sửa.
```

Effect sau đó chuẩn bị request và phát:

```ts
const s2 = coursesFeature.reducer(
  s1,
  CoursesActions.loadRequested({
    requestId: 'r-A1',
    queryKey: keyOf(queryA)
  })
);
```

Kết quả:

```text
s2.status = "loading"
s2.activeRequestId = "r-A1"
```

### 6.2. Server trả danh sách Angular

```ts
const s3 = coursesFeature.reducer(
  s2,
  CoursesActions.loadSucceeded({
    requestId: 'r-A1',
    queryKey: keyOf(queryA),
    courses: [
      {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      },
      {
        id: 'C102',
        title: 'Angular RxJS',
        level: 'advanced'
      }
    ]
  })
);
```

Kỳ vọng:

```text
s3.ids = ["C101", "C102"]
s3.entities.C101.title = "Angular Signals"
s3.entities.C102.level = "advanced"
s3.status = "ready"
s3.activeRequestId = null
s3.error = null
```

Với những action thành công **thuộc request cũ**, reducer trả nguyên state thay vì thay danh sách.

### 6.3. Chọn khóa học

```ts
const s4 = coursesFeature.reducer(
  s3,
  CoursesActions.courseSelected({ id: 'C102' })
);
```

Kỳ vọng `s4.selectedId === 'C102'`. `s3.selectedId` vẫn là `null` vì reducer không mutate input.

Nếu chọn `'KHONG_TON_TAI'`, handler từ chối và trả **cùng reference**:

```ts
const unchanged = coursesFeature.reducer(
  s4,
  CoursesActions.courseSelected({ id: 'KHONG_TON_TAI' })
);

unchanged === s4; // true
```

Bất biến “selection phải trỏ tới entity tồn tại” được bảo vệ bởi một phép kiểm tra thuần.

## 7. Hai cách viết reducer sai thường gặp

### 7.1. Mutate state ngay trong handler

```ts
// SAI: minh họa anti-pattern, không dùng trong code chạy.
on(CoursesActions.courseSelected, (state, { id }) => {
  state.selectedId = id; // Vi phạm readonly và immutable.
  return state;
});
```

Bất kể TypeScript có chặn việc gán thuộc tính `readonly` hay không, hành vi runtime này vẫn không hợp lệ: state trước đã bị thay đổi. Selector memoization/devtools có thể không nhận ra state thay đổi khi reference giữ nguyên.

Một phản ví dụ khác:

```ts
// SAI:
on(CoursesActions.loadSucceeded, (state, { courses }) => {
  state.ids.push(...courses.map(course => course.id));
  return state;
});
```

Trong ví dụ của bài, `ids` là `readonly string[]` nên `push` còn bị TypeScript cấm. Nếu bỏ `readonly` hoặc ép `any`, lỗi mutation vẫn tồn tại.

### 7.2. Trộn dữ liệu dẫn xuất thành nguồn ghi riêng

```ts
interface BadCoursesState {
  items: Course[];
  selectedId: string | null;
  selectedCourse: Course | null;
  total: number;
}
```

Nếu `selectedCourse` và `total` đều có thể tính từ `items/selectedId`, mỗi action cập nhật items hoặc selectedId phải nhớ cập nhật **mọi bản sao**. Quên một nhánh sẽ tạo trạng thái mâu thuẫn.

Giữ `ids/entities/selectedId` làm nguồn, dùng selector để tính `selectedCourse` và `count`. Nếu giá trị dẫn xuất đắt, selector memoization giúp giảm tính lại khi input không đổi.

## 8. Cập nhật bất biến cho object lồng nhau

`{ ...state }` chỉ sao chép **một cấp**. Khi cần sửa sâu, phải sao chép mọi nhánh bị thay đổi.

### 8.1. Cập nhật entity đúng cách

```ts
const next = {
  ...state,
  entities: {
    ...state.entities,
    C101: {
      ...state.entities['C101'],
      title: 'Angular Signals — bản mới'
    }
  }
};
```

Cấu trúc:

```text
state trước
  ├── ids ───────────────────────┐ reference được dùng lại
  └── entities (object cũ)      │
         └── C101 (object cũ)   │

next
  ├── ids ───────────────────────┘
  └── entities (object mới)
         └── C101 (object mới)
```

Không cần sao chép **toàn bộ tree** nếu nhánh không thay đổi. Đây gọi là **structural sharing**.

### 8.2. Khi một action không thay đổi dữ liệu

```ts
if (previous.title === course.title &&
    previous.level === course.level) {
  return state;
}
```

`return state` là cách rõ ràng biểu diễn no-op. Nếu cứ tạo `{...state}` mỗi lần action không thay đổi gì, selector ở các cấp có thể bị kích hoạt lại dù nghiệp vụ không đổi.

### 8.3. `readonly` của TypeScript không deep-freeze runtime

```ts
interface DeepExample {
  readonly item: {
    readonly tags: readonly string[];
  };
}
```

Các chữ `readonly` chỉ bảo vệ ở cấp kiểu TypeScript. JavaScript runtime, object mutable được giữ ngoài ý muốn hoặc code ép `any` vẫn có thể mutate.

Với reducer, kết hợp:

- Kiểu `readonly` cho action/state payload.
- Tạo object mới khi thay đổi.
- Không giữ reference mutable của payload bên ngoài nếu payload có thể bị sửa.
- Bật runtime checks/test freeze thích hợp.
- Dùng `@ngrx/entity`/immutable helpers khi feature phức tạp.

**Không** dùng `JSON.parse(JSON.stringify(state))` mỗi lần reducer chạy: nó tốn tài nguyên, bỏ những kiểu dữ liệu không tương thích và làm mất structural sharing.

## 9. Mẫu không thuần: thời gian, ngẫu nhiên, môi trường

Reducer sai:

```ts
// SAI: cùng state/action có thể ra giá trị khác mỗi lần.
on(Actions.taskCreated, (state, { title }) => ({
  ...state,
  tasks: [
    ...state.tasks,
    {
      id: Math.random().toString(36),
      title,
      createdAt: Date.now()
    }
  ]
}));
```

`Math.random()` và `Date.now()` phụ thuộc môi trường ở thời điểm reducer chạy. Cùng action log replay ở thời điểm khác có thể ra ID và timestamp khác.

### 9.1. Chuyển dữ liệu bất định vào action trước khi dispatch

```ts
interface TaskCreatedPayload {
  readonly id: string;
  readonly title: string;
  readonly createdAtIso: string;
}

// Service/Effect/handler tạo dữ liệu ngoài reducer:
const action = TasksActions.taskCreated({
  id: crypto.randomUUID(),
  title: 'Ôn tập NgRx',
  createdAtIso: new Date().toISOString()
});
```

Reducer chỉ dùng payload:

```ts
on(TasksActions.taskCreated, (state, { id, title, createdAtIso }) => ({
  ...state,
  tasks: [
    ...state.tasks,
    { id, title, createdAtIso }
  ]
}));
```

**Khi replay**, action đã chứa cùng `id` và `createdAtIso` nên reducer tái dựng cùng giá trị. Đây không phải yêu cầu action creator **luôn** phải tạo dữ liệu trong component; nó có thể được tạo bởi service, Effect hoặc server. Điều quan trọng là **reducer không tự tạo giá trị bất định**.

### 9.2. Đọc global mutable cũng không xác định

```ts
// SAI:
on(Actions.itemsLoaded, (state, { items }) => ({
  ...state,
  items: items.filter(
    item => item.tenantId === currentTenantService.id
  )
}));
```

`currentTenantService.id` không nằm trong state/action; cùng input reducer có thể tạo output khác khi người dùng đổi tenant. Hãy đưa `tenantId`/security context đã được xác minh vào state hoặc action phù hợp, và kiểm tra quyền truy cập thực sự ở backend.

### 9.3. Không gọi side effect dù chỉ để log

```ts
// SAI:
on(Actions.saved, state => {
  analytics.track('saved');
  localStorage.setItem('draft', JSON.stringify(state));
  return state;
});
```

Reducer có thể bị gọi trong test/replay/khôi phục state. Side effect như analytics, storage, router, console logging cần đi vào Effect/service có owner và error policy rõ. Devtools hỗ trợ quan sát state mà không phải chèn `console.log` vào mỗi handler.

### 9.4. Không dùng hàm bất đồng bộ trong reducer

```ts
// SAI về hợp đồng:
on(Actions.loadRequested, async state => {
  const data = await http.get(...);
  return { ...state, data };
});
```

NgRx reducer cần trả **state đồng bộ**, không trả Promise/Observable. HTTP phải nằm ngoài reducer, rồi phát một action kết quả. Nếu muốn state biểu diễn “đang tải”, reducer xử lý action `loadRequested` ngay; khi response về mới xử lý `loadSucceeded/Failed`.

## 10. Tính xác định qua nhiều action và request identity

Một reducer không tự gọi HTTP vẫn có thể xử lý **response đến sai thứ tự** một cách xác định, nếu action chứa đủ thông tin để xác định request hiện hành.

### 10.1. Vì sao cần `queryKey`?

Giả sử người dùng thay bộ lọc:

```text
T0: query A = ["angular","all"]       → request A
T1: query B = ["rxjs","all"]          → request B
T2: request B trả trước
T3: request A trả sau
```

Nếu reducer xử lý bất cứ `loadSucceeded({courses})` nào bằng cách thay `items`, dữ liệu A cũ sẽ ghi đè B dù người dùng đang chọn B.

Cần chặn response không thuộc query hiện hành. `queryKey` cho biết request đã tải dữ liệu với bộ lọc nào.

### 10.2. Vì sao chỉ `queryKey` vẫn chưa đủ?

Trường hợp:

```text
T0: query A → request A#1, rất chậm
T1: query B → request B#2
T2: query A → request A#3, mới
T3: A#3 trả dữ liệu revision mới
T4: A#1 trả dữ liệu revision cũ
```

Ở T4, cả A#1 lẫn A#3 đều mang `queryKey=A`. Nếu reducer chỉ so key, A#1 có thể được nhận dù là request cũ. Cần đối chiếu **`requestId` của lượt hiện hành**, không chỉ danh tính dữ liệu.

### 10.3. Timeline bất biến của reducer

| Bước | Action | Query hiện hành | `activeRequestId` | Hành vi |
| --- | --- | --- | --- | --- |
| 1 | `queryChanged(A)` | A | null | Reset danh sách cũ |
| 2 | `loadRequested(r1,A)` | A | r1 | Loading A |
| 3 | `queryChanged(B)` | B | null | r1 mất quyền ghi |
| 4 | `loadRequested(r2,B)` | B | r2 | Loading B |
| 5 | `queryChanged(A)` | A | null | r2 mất quyền ghi |
| 6 | `loadRequested(r3,A)` | A | r3 | Loading A mới |
| 7 | `loadSucceeded(r3,A, mới)` | A | null | Nhận dữ liệu mới |
| 8 | `loadSucceeded(r1,A, cũ)` | A | null | **Bỏ qua; state không đổi** |

**Bất biến:** một success action chỉ được nhận nếu đồng thời có đúng **query key**, **request ID** và **trạng thái đang loading**.

### 10.4. Vì sao dùng guard ngay trong reducer dù Effect đã có `switchMap`?

`switchMap` unsubscribe request HTTP cũ **khi action/query mới đến inner pipeline**. Nhưng feature có thể có thêm nguồn kết quả khác:

- WebSocket đẩy cập nhật.
- Một Effect khác lắng nghe cùng action.
- Callback từ thư viện không hủy được.
- Action được dispatch thủ công từ test hoặc công cụ debug.
- Hệ thống optimistic update với nhiều writer.

Guard thuần ở reducer là một **đường phòng vệ về tính hợp lệ của state transition**, không phụ thuộc mọi nguồn bên ngoài luôn hủy đúng.

Lưu ý: reducer guard **không hủy request** và **không tự dừng server**. Chính sách hủy, retry và concurrency vẫn thuộc Effect/service.

## 11. Selector: giữ phép dẫn xuất ngoài reducer

`createFeature` tạo các selector cho field của feature:

```ts
coursesFeature.selectCoursesState
coursesFeature.selectQuery
coursesFeature.selectIds
coursesFeature.selectEntities
coursesFeature.selectSelectedId
coursesFeature.selectStatus
coursesFeature.selectError
```

Viết selector dẫn xuất:

```ts
// courses.selectors.ts

import { createSelector } from '@ngrx/store';
import { coursesFeature } from './courses.reducer';

export const selectVisibleCourses = createSelector(
  coursesFeature.selectIds,
  coursesFeature.selectEntities,
  (ids, entities) =>
    ids
      .map(id => entities[id])
      .filter((course): course is NonNullable<typeof course> =>
        course !== undefined
      )
);

export const selectSelectedCourse = createSelector(
  coursesFeature.selectEntities,
  coursesFeature.selectSelectedId,
  (entities, id) =>
    id === null ? null : entities[id] ?? null
);

export const selectCourseCount = createSelector(
  coursesFeature.selectIds,
  ids => ids.length
);

export const selectHasUnconfirmedLoad = createSelector(
  coursesFeature.selectStatus,
  status => status === 'loading'
);
```

Selector phải **thuần**:

- Không gọi HTTP.
- Không mutate `ids`, `entities` hoặc object `Course`.
- Không dispatch action.
- Không ghi Signal/Subject.
- Không tạo side effect/timer trong projector.

### 11.1. Chú ý `sort()` là mutable

```ts
// SAI: .sort() mutate array state đang có.
const ordered = state.ids.sort();

// ĐÚNG: tạo array mới trước khi sort.
const ordered = [...state.ids].sort();
```

Với một selector memoized, có thể tạo mảng sorted từ input khi input identity thay đổi. Khi cần thứ tự do server cung cấp, không tự sort client tùy tiện vì có thể phá hợp đồng phân trang/cursor.

### 11.2. Component đọc bằng `selectSignal`

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { coursesFeature } from './courses.reducer';
import {
  selectCourseCount,
  selectSelectedCourse,
  selectVisibleCourses
} from './courses.selectors';
import { CoursesActions } from './courses.actions';

@Component({
  selector: 'app-courses-list',
  standalone: true,
  template: `
    <h2>Khóa học</h2>

    @if (status() === 'loading') {
      <p>Đang tải...</p>
    }

    @if (error(); as message) {
      <p role="alert">{{ message }}</p>
    }

    <p>Đã tải: {{ count() }} khóa học</p>

    @for (course of courses(); track course.id) {
      <button
        type="button"
        (click)="selectCourse(course.id)"
      >
        {{ course.title }}
      </button>
    }

    @if (selectedCourse(); as selected) {
      <p>Đã chọn: {{ selected.title }}</p>
    }

    <button type="button" (click)="reload()">Tải lại</button>
  `
})
export class CoursesListComponent {
  private readonly store = inject(Store);

  readonly status = this.store.selectSignal(
    coursesFeature.selectStatus
  );
  readonly error = this.store.selectSignal(
    coursesFeature.selectError
  );
  readonly courses = this.store.selectSignal(selectVisibleCourses);
  readonly count = this.store.selectSignal(selectCourseCount);
  readonly selectedCourse = this.store.selectSignal(
    selectSelectedCourse
  );

  reload(): void {
    this.store.dispatch(CoursesActions.reloadRequested());
  }

  selectCourse(id: string): void {
    this.store.dispatch(
      CoursesActions.courseSelected({ id })
    );
  }
}
```

Component chỉ **dispatch action** và đọc selector. Không tự `store.setState` hoặc giữ một Signal writable thứ hai chứa cùng `courses`. Một local Signal cho modal/tab đang mở vẫn hoàn toàn hợp lệ nếu nó chỉ thuộc component.

## 12. Effect xử lý HTTP và tạo request ID ở ngoài reducer

Ví dụ một Effect cho GET theo query hiện hành. Luồng:

```text
queryChanged / reloadRequested
        │
        ▼
Effect đọc query hiện hành từ Store
        │
        ├── tạo requestId bên ngoài reducer
        ├── dispatch loadRequested(requestId, queryKey)
        └── GET /api/courses
                ├── success → loadSucceeded(...)
                └── error   → loadFailed(...)
```

### 12.1. Mã Effect

```ts
// courses.effects.ts

import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { Store } from '@ngrx/store';
import { concatLatestFrom } from '@ngrx/operators';
import {
  catchError,
  concat,
  map,
  of,
  switchMap
} from 'rxjs';

import { CoursesActions } from './courses.actions';
import { coursesFeature } from './courses.reducer';
import { keyOf } from './courses.query';
import { Course } from './courses.models';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly store = inject(Store);
  private readonly http = inject(HttpClient);

  // Identity do Effect sở hữu, KHÔNG đặt trong reducer.
  private sequence = 0;

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(
        CoursesActions.queryChanged,
        CoursesActions.reloadRequested
      ),
      concatLatestFrom(() =>
        this.store.select(coursesFeature.selectQuery)
      ),
      switchMap(([, query]) => {
        const queryKey = keyOf(query);
        const requestId = 'courses-' + ++this.sequence;

        return concat(
          // Phát action loading trước khi GET trả kết quả.
          of(CoursesActions.loadRequested({
            requestId,
            queryKey
          })),

          this.http.get<readonly Course[]>('/api/courses', {
            params: {
              q: query.term,
              category: query.category
            }
          }).pipe(
            map(courses =>
              CoursesActions.loadSucceeded({
                requestId,
                queryKey,
                courses
              })
            ),
            // Lỗi inner không làm chết luồng actions$.
            catchError(() =>
              of(CoursesActions.loadFailed({
                requestId,
                queryKey,
                message: 'Không tải được danh sách khóa học.'
              }))
            )
          )
        );
      })
    )
  );
}
```

### 12.2. Vì sao `concatLatestFrom`?

Reducer xử lý `queryChanged` để lưu query mới; Effect đọc `coursesFeature.selectQuery` từ Store tại thời điểm xử lý action. `concatLatestFrom` bổ sung snapshot selector cho event, nên Effect không phải dùng một mutable property trong component để biết “query hiện tại”.

Với phiên bản NgRx khác, có thể có API tương đương trong `@ngrx/effects`/`@ngrx/operators`; dùng import đúng với phiên bản dự án.

### 12.3. Vì sao `concat(of(loadRequested), http.get(...))`?

`loadRequested` phải vào reducer trước response success/failure. Nếu HTTP trả rất nhanh, đặc biệt trong mock test, state vẫn cần biết request ID hiện hành để chấp nhận result.

`concat` phát action loading trước, sau đó mới subscribe phần HTTP. Nó không tạo queue nhiều request qua nhiều action người dùng; **`switchMap` ở ngoài** vẫn chọn policy chỉ quan tâm GET mới nhất.

### 12.4. Vì sao request ID bên ngoài reducer?

`++this.sequence` là phép tăng mutable state trong **Effect**, không phải trong reducer. Action `loadRequested` chứa ID đã được tạo, nên trong action log mọi quyết định reducer vẫn xác định.

**Giới hạn minh họa:** chuỗi `'courses-1'` chỉ đủ phân biệt request trong một instance Effect. Nếu có nhiều effect instances, nhiều tab, SSR hoặc tái sử dụng request ID giữa các session, cần một identity strategy phù hợp phạm vi (ví dụ request token thật sự duy nhất trong scope), và reducer/Effect phải cùng tuân thủ policy.

### 12.5. Vì sao dùng `switchMap` chỉ cho GET?

Khi query B đến, `switchMap` unsubscribe HTTP A nếu còn chờ. Với `HttpClient`, việc unsubscribe thường hủy request phía client.

Nhưng hủy subscription **không** đảm bảo server đã rollback một mutation. Nếu action là `saveDraft`, `createOrder` hoặc `chargePayment`, cần chọn `concatMap`/`exhaustMap`/`mergeMap`, idempotency và conflict policy đúng nghiệp vụ. **Reducer vẫn thuần** bất kể Effect dùng operator nào.

## 13. Đăng ký Store/feature mà không đưa side effect vào reducer

Đoạn standalone registration tối thiểu:

```ts
// app.config.ts — root
import { ApplicationConfig } from '@angular/core';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { provideHttpClient } from '@angular/common/http';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(),
    provideEffects(),
    provideHttpClient()
  ]
};
```

Feature đăng ký theo route:

```ts
// courses.routes.ts
import { Routes } from '@angular/router';
import { provideState } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { coursesFeature } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

export const COURSES_ROUTES: Routes = [
  {
    path: '',
    providers: [
      provideState(coursesFeature),
      provideEffects(CoursesEffects)
    ],
    loadComponent: () =>
      import('./courses-list.component')
        .then(m => m.CoursesListComponent)
  }
];
```

Root `provideStore()` tạo hạ tầng Store; `provideState(coursesFeature)` đăng ký một nhánh có tên vào Store ấy. `provideEffects(CoursesEffects)` đăng ký pipeline HTTP. Không gọi `provideStore()` lần nữa ở route.

**NgRx Reducer không biết nơi provider được đăng ký.** Nó chỉ là hàm nhận state/action. Đây chính là lý do có thể unit test reducer mà không cần bootstrap Angular.

## 14. Kiểm thử reducer như hàm thuần

Phần này minh họa Jasmine/TypeScript. Mọi test reducer có thể chạy **không có TestBed, không có HttpClient, không có scheduler và không cần đợi HTTP**.

### 14.1. Cùng state/action → cùng giá trị output

```ts
import { CoursesActions } from './courses.actions';
import { coursesFeature } from './courses.reducer';
import {
  CoursesState,
  initialCoursesState
} from './courses.models';
import { keyOf } from './courses.query';

describe('courses reducer purity', () => {
  it('cùng input cho cùng next state', () => {
    const action = CoursesActions.queryChanged({
      query: { term: 'angular', category: 'all' }
    });

    const first = coursesFeature.reducer(
      initialCoursesState,
      action
    );

    const second = coursesFeature.reducer(
      initialCoursesState,
      action
    );

    expect(first).toEqual(second);
    expect(first.query.term).toBe('angular');
    expect(initialCoursesState.query.term).toBe('');
  });
});
```

`toEqual` kiểm tra **giá trị**, không bắt buộc object reference bằng nhau. Kiểm tra input cũ không bị sửa là phần quan trọng của purity.

### 14.2. Snapshot của state ban đầu không đổi sau action

```ts
it('không mutate state cũ khi chọn khóa học', () => {
  const before: CoursesState = {
    ...initialCoursesState,
    ids: ['C101'],
    entities: {
      C101: {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      }
    },
    status: 'ready'
  };

  const previousIds = before.ids;
  const previousEntities = before.entities;

  const after = coursesFeature.reducer(
    before,
    CoursesActions.courseSelected({ id: 'C101' })
  );

  expect(before.selectedId).toBeNull();
  expect(after.selectedId).toBe('C101');

  // Nhánh không đổi được chia sẻ reference.
  expect(after.ids).toBe(previousIds);
  expect(after.entities).toBe(previousEntities);

  // Root state mới khi thật sự có thay đổi.
  expect(after).not.toBe(before);
});
```

Đây là test **structural sharing**: chỉ thay selection, nên dictionary và thứ tự ID có thể được dùng lại mà không bị mutate.

### 14.3. No-op giữ cùng reference

```ts
it('trả nguyên state khi action không hợp lệ', () => {
  const before: CoursesState = {
    ...initialCoursesState,
    ids: ['C101'],
    entities: {
      C101: {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      }
    },
    status: 'ready'
  };

  const after = coursesFeature.reducer(
    before,
    CoursesActions.courseSelected({ id: 'C999' })
  );

  expect(after).toBe(before);
  expect(after.selectedId).toBeNull();
});
```

Action `courseSelected({id:'C999'})` không được phá invariant; reducer trả lại **đúng reference** state trước đó.

### 14.4. Test freeze để phát hiện mutation

```ts
it('không cần thay đổi object đầu vào đã freeze', () => {
  const frozenEntities = Object.freeze({
    C101: Object.freeze({
      id: 'C101',
      title: 'Angular Signals',
      level: 'basic' as const
    })
  });

  const frozen = Object.freeze({
    ...initialCoursesState,
    ids: Object.freeze(['C101']),
    entities: frozenEntities,
    status: 'ready' as const
  });

  const next = coursesFeature.reducer(
    frozen,
    CoursesActions.courseUpdated({
      course: {
        id: 'C101',
        title: 'Angular Signals 2',
        level: 'basic'
      }
    })
  );

  expect(frozen.entities.C101.title).toBe('Angular Signals');
  expect(next.entities.C101.title).toBe('Angular Signals 2');
  expect(next.entities).not.toBe(frozen.entities);
  expect(next.ids).toBe(frozen.ids);
});
```

`Object.freeze` chỉ **shallow** trên một object, nên test chủ động freeze những nhánh cần theo dõi. Không coi việc freeze một root object là deep freeze của toàn bộ state.

### 14.5. Test cập nhật entity trùng nội dung là no-op

```ts
it('không phát state mới khi Course Updated không đổi dữ liệu', () => {
  const before: CoursesState = {
    ...initialCoursesState,
    ids: ['C101'],
    entities: {
      C101: {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      }
    },
    status: 'ready'
  };

  const after = coursesFeature.reducer(
    before,
    CoursesActions.courseUpdated({
      course: {
        id: 'C101',
        title: 'Angular Signals',
        level: 'basic'
      }
    })
  );

  expect(after).toBe(before);
});
```

Điều này giúp tránh những update không cần thiết khi backend trả lại bản ghi giống hệt giá trị hiện có.

## 15. Kiểm thử chuỗi action và tính xác định

### 15.1. Một chuỗi action được replay từ initial state

```ts
it('replay cùng action log tạo cùng state cuối', () => {
  const query = {
    term: 'rxjs',
    category: 'all' as const
  };
  const queryKey = keyOf(query);

  const actions = [
    CoursesActions.queryChanged({ query }),
    CoursesActions.loadRequested({
      requestId: 'r1',
      queryKey
    }),
    CoursesActions.loadSucceeded({
      requestId: 'r1',
      queryKey,
      courses: [
        {
          id: 'C202',
          title: 'RxJS nâng cao',
          level: 'advanced'
        }
      ]
    }),
    CoursesActions.courseSelected({ id: 'C202' })
  ];

  const replay = () =>
    actions.reduce(
      (state, action) => coursesFeature.reducer(state, action),
      initialCoursesState
    );

  const first = replay();
  const second = replay();

  expect(first).toEqual(second);
  expect(first.status).toBe('ready');
  expect(first.selectedId).toBe('C202');
  expect(first.entities['C202'].title).toBe('RxJS nâng cao');
});
```

**Lưu ý TypeScript:** một array chứa nhiều action creator với payload khác nhau có thể cần type union phù hợp khi dự án bật các tùy chọn TypeScript chặt. Có thể khai báo `actions` là union của `ReturnType<typeof CoursesActions.*>` hoặc dùng helper dispatch action theo từng bước. Mục tiêu của ví dụ là mô tả **replay bằng một chuỗi action bất biến**.

### 15.2. Phân biệt deterministic replay và side effect replay

Từ action log ở trên, reducer tạo lại state cuối. **Không có** lần gửi HTTP thứ hai bởi reducer, vì action log đã chứa `loadSucceeded` và payload kết quả.

Nếu chạy lại Effects trên cùng các action `queryChanged/reloadRequested` mà không cách ly, HTTP có thể lại được gọi. “Replay reducer” và “phát lại toàn bộ hệ thống side effect” là hai hoạt động khác nhau. Khi test replay, chỉ gọi reducer với action payload đã có.

### 15.3. Một thứ tự action khác cho kết quả khác không phải mất determinism

```text
A: courseSelected(C101) → reset
B: reset → courseSelected(C101)
```

Hai chuỗi này **khác thứ tự**, nên kết quả được phép khác. Determinism chỉ yêu cầu **cùng state và cùng action theo cùng thứ tự** có kết quả như nhau.

Nếu ứng dụng có tác vụ song song, Effect/reducer phải xác định chính sách xử lý thứ tự mà hệ thống thực sự quan sát. Không yêu cầu mọi hoán vị action phải cho cùng state trừ khi đó là tính giao hoán của nghiệp vụ.

## 16. Kiểm thử race A → B → A chỉ với reducer

Không cần HTTP thật để chứng minh guard theo request ID.

### 16.1. Dữ liệu cố định cho thí nghiệm

```ts
const queryA = {
  term: 'angular',
  category: 'all' as const
};

const queryB = {
  term: 'rxjs',
  category: 'all' as const
};

const courseOld = {
  id: 'C101',
  title: 'Angular cũ',
  level: 'basic' as const
};

const courseNew = {
  id: 'C101',
  title: 'Angular mới',
  level: 'advanced' as const
};
```

Các request:

- `rA1`: query A lần thứ nhất, trả dữ liệu **cũ**.
- `rB2`: query B.
- `rA3`: query A lần thứ hai, trả dữ liệu **mới**.

### 16.2. Test reducer bỏ response A cũ

```ts
it('A#1 không ghi đè A#3 dù cùng query key', () => {
  let state = initialCoursesState;

  state = coursesFeature.reducer(
    state,
    CoursesActions.queryChanged({ query: queryA })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.loadRequested({
      requestId: 'rA1',
      queryKey: keyOf(queryA)
    })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.queryChanged({ query: queryB })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.loadRequested({
      requestId: 'rB2',
      queryKey: keyOf(queryB)
    })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.queryChanged({ query: queryA })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.loadRequested({
      requestId: 'rA3',
      queryKey: keyOf(queryA)
    })
  );

  // Kết quả hợp lệ của lượt A mới nhất.
  state = coursesFeature.reducer(
    state,
    CoursesActions.loadSucceeded({
      requestId: 'rA3',
      queryKey: keyOf(queryA),
      courses: [courseNew]
    })
  );

  expect(state.status).toBe('ready');
  expect(state.entities['C101'].title).toBe('Angular mới');

  const beforeLateResponse = state;

  // A#1 về trễ với cùng key A nhưng request ID khác.
  state = coursesFeature.reducer(
    state,
    CoursesActions.loadSucceeded({
      requestId: 'rA1',
      queryKey: keyOf(queryA),
      courses: [courseOld]
    })
  );

  expect(state).toBe(beforeLateResponse);
  expect(state.entities['C101'].title).toBe('Angular mới');
  expect(state.entities['C101'].level).toBe('advanced');
});
```

Đây là bằng chứng về **quyết định chấp nhận action** của reducer, không phải bằng chứng `HttpClient` đã hủy request cũ. Test cancellation cần chạy riêng ở tầng Effect/HTTP testing.

### 16.3. Test lỗi cũ không thay trạng thái mới

```ts
it('loadFailed của request cũ không xóa kết quả mới', () => {
  const query = {
    term: 'angular',
    category: 'all' as const
  };

  let state = coursesFeature.reducer(
    initialCoursesState,
    CoursesActions.queryChanged({ query })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.loadRequested({
      requestId: 'r1',
      queryKey: keyOf(query)
    })
  );

  // Reload: request r2 thay r1, cùng query.
  state = coursesFeature.reducer(
    state,
    CoursesActions.loadRequested({
      requestId: 'r2',
      queryKey: keyOf(query)
    })
  );

  state = coursesFeature.reducer(
    state,
    CoursesActions.loadSucceeded({
      requestId: 'r2',
      queryKey: keyOf(query),
      courses: [
        {
          id: 'C101',
          title: 'Angular mới',
          level: 'basic'
        }
      ]
    })
  );

  const before = state;

  state = coursesFeature.reducer(
    state,
    CoursesActions.loadFailed({
      requestId: 'r1',
      queryKey: keyOf(query),
      message: 'Request r1 lỗi sau r2.'
    })
  );

  expect(state).toBe(before);
  expect(state.status).toBe('ready');
  expect(state.error).toBeNull();
});
```

**Cần cả hai trường hợp:** thành công cũ và lỗi cũ đều không được phá state hiện hành.

## 17. Kiểm thử selector và integration với NgRx Store

### 17.1. Selector projector là phép tính thuần

```ts
import {
  selectSelectedCourse,
  selectCourseCount
} from './courses.selectors';

it('selector dẫn xuất từ entities và selectedId', () => {
  const entities = {
    C101: {
      id: 'C101',
      title: 'Angular Signals',
      level: 'basic' as const
    }
  };

  const chosen = selectSelectedCourse.projector(
    entities,
    'C101'
  );

  const none = selectSelectedCourse.projector(
    entities,
    null
  );

  expect(chosen?.title).toBe('Angular Signals');
  expect(none).toBeNull();
  expect(selectCourseCount.projector(['C101'])).toBe(1);
});
```

Projector test chứng minh logic dẫn xuất nhưng **không chứng minh feature provider đúng key**. Đăng ký với `provideState(coursesFeature)` cần được kiểm thử riêng.

### 17.2. Test Store + feature provider

```ts
import { TestBed } from '@angular/core/testing';
import {
  Store,
  provideState,
  provideStore
} from '@ngrx/store';
import { coursesFeature } from './courses.reducer';
import { CoursesActions } from './courses.actions';

describe('courses feature registration', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(coursesFeature)
      ]
    });
  });

  it('Store xử lý action qua reducer đã đăng ký', () => {
    const store = TestBed.inject(Store);

    const state = store.selectSignal(
      coursesFeature.selectCoursesState
    );

    store.dispatch(CoursesActions.queryChanged({
      query: { term: 'rxjs', category: 'all' }
    }));

    expect(state().query.term).toBe('rxjs');
    expect(state().status).toBe('idle');

    store.dispatch(CoursesActions.loadRequested({
      requestId: 'r1',
      queryKey: '["rxjs","all"]'
    }));

    expect(state().status).toBe('loading');
    expect(state().activeRequestId).toBe('r1');
  });
});
```

Trong test, action và reducer chạy đồng bộ; không cần gọi mạng thật để xem phép chuyển. Nếu cần kiểm tra lazy route thực tế, bổ sung `RouterTestingHarness`/integration test theo phiên bản Angular.

### 17.3. Vì sao test reducer không cần TestBed?

Reducer là một hàm thuần `R(state,action)`; do đó những test về logic nên **không inject Store**:

- Nhanh, dễ đọc, độc lập DI.
- Dễ replay action sequences.
- Dễ cố tình truyền response cũ/ID sai.
- Không cần scheduler, fake timers hoặc HTTP mocks.

TestBed chỉ cần khi bạn muốn kiểm tra **registration, selector integration, Effects hoặc component**.

## 18. Kiểm thử Effect và HTTP là một tầng khác

Dùng `HttpTestingController` kiểm tra Effect có hủy request GET cũ sau action mới, còn reducer guard xử lý kết quả cũ không hợp lệ ở mục 16.

### 18.1. Test tích hợp Effect với HTTP testing

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideEffects } from '@ngrx/effects';
import {
  Store,
  provideState,
  provideStore
} from '@ngrx/store';

import { CoursesActions } from './courses.actions';
import { coursesFeature } from './courses.reducer';
import { CoursesEffects } from './courses.effects';

describe('CoursesEffects HTTP policy', () => {
  let store: Store;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore(),
        provideState(coursesFeature),
        provideEffects(CoursesEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(Store);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('đổi query hủy HTTP cũ và giữ kết quả mới', () => {
    store.dispatch(CoursesActions.queryChanged({
      query: { term: 'angular', category: 'all' }
    }));

    const requestA = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'angular'
    );

    store.dispatch(CoursesActions.queryChanged({
      query: { term: 'rxjs', category: 'all' }
    }));

    expect(requestA.cancelled).toBeTrue();

    const requestB = httpMock.expectOne(req =>
      req.url === '/api/courses' &&
      req.params.get('q') === 'rxjs'
    );

    requestB.flush([
      { id: 'C202', title: 'RxJS nâng cao', level: 'advanced' }
    ]);

    const state = store.selectSignal(
      coursesFeature.selectCoursesState
    );

    expect(state().query.term).toBe('rxjs');
    expect(state().status).toBe('ready');
    expect(state().ids).toEqual(['C202']);
    expect(state().error).toBeNull();

    // Không flush requestA: request HTTP đã cancelled.
  });

  it('sau HTTP lỗi Effect vẫn nhận reload mới', () => {
    store.dispatch(CoursesActions.queryChanged({
      query: { term: 'angular', category: 'all' }
    }));

    httpMock.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush('Service Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    const state = store.selectSignal(
      coursesFeature.selectCoursesState
    );

    expect(state().status).toBe('error');
    expect(state().error).toBe(
      'Không tải được danh sách khóa học.'
    );

    store.dispatch(CoursesActions.reloadRequested());

    httpMock.expectOne(req =>
      req.params.get('q') === 'angular'
    ).flush([]);

    expect(state().status).toBe('ready');
    expect(state().error).toBeNull();
    expect(state().ids).toEqual([]);
  });
});
```

`TestRequest.cancelled` cho biết HTTP testing backend đã bị unsubscribe; nó **không bảo đảm backend production đã dừng xử lý**. Không cố `flush` một request đã bị hủy để mô phỏng “HTTP trả muộn”. Muốn kiểm tra reducer xử lý action muộn, dùng unit test ở mục 16.

### 18.2. Về scheduling trong test

NgRx Effects, Angular và runner có thể có điểm khác nhau giữa các phiên bản. Nếu action/Effect được xử lý theo lịch microtask trong cấu hình dự án, hãy dùng công cụ test phù hợp để flush/đợi trạng thái, **không thêm sleep thời gian thật** cho đến khi test ngẫu nhiên chạy qua.

Quan trọng nhất là phân biệt:

- **Reducer unit test:** quyết định thuần, không HTTP.
- **Effect test:** HTTP được subscribe/unsubscribe, action kết quả được phát.
- **Router/provider test:** feature reducer/effect được đăng ký ở injector cần thiết.

## 19. Các nguyên nhân thường làm reducer mất tính xác định

### 19.1. Đọc `Date.now()` hoặc tạo ID ngẫu nhiên trong handler

Chuyển timestamp/ID sang action payload; reducer chỉ dùng giá trị đã có. Cùng log phải tạo được cùng state.

### 19.2. Gọi HTTP hoặc storage bên trong reducer

HTTP và persistence cần Effect/service. Reducer không được subscribe hoặc trả Promise.

### 19.3. Mutate nested object/array

`state.entities[id].title = ...`, `state.ids.push(...)`, `state.items.sort()` trực tiếp đều vi phạm immutable state. Dùng spread/map hoặc entity adapter.

### 19.4. Lưu state dẫn xuất như một nguồn có quyền ghi mới

`selectedCourse` hoặc `courseCount` thường tính được từ `entities/selectedId` và `ids`. Dùng selector, không thêm nhiều field phải cập nhật cùng lúc.

### 19.5. Chỉ kiểm tra query key mà không kiểm tra request ID

A → B → A có cùng key nhưng hai lượt request A. Nếu nhiều nguồn kết quả có thể dispatch, request ID là guard cần thiết.

### 19.6. Không kiểm tra action lỗi thời trước khi ghi lỗi

`loadFailed` của A có thể đến khi B đã thành công. Nếu không guard, UI B đang ready bị ghi thành error A.

### 19.7. Xóa/mất dữ liệu của user trước bằng biến global thay vì state/action

Reducer không được đọc session mutable ở nơi khác. User/tenant scope phải có trong state/action và được bảo vệ ở backend. Logout cần action reset các feature/cache liên quan.

### 19.8. Dùng action payload chứa `Date`, `Error`, `File`, `Subscription`

Bảo vệ serializability và tính dự đoán của action log. Chuẩn hóa dữ liệu qua DTO/string/ID trước khi dispatch.

### 19.9. Trả một object mới cho mọi action dù không có thay đổi

Không làm state sai về giá trị nhưng gây selector/emission thừa; dùng `return state` khi no-op.

### 19.10. Bỏ qua trạng thái dữ liệu chưa có trong selector

Nếu `selectedId` chưa tải entity, selector phải trả null/undefined có chủ đích, không assume có object rồi throw trong template.

### 19.11. Xem runtime checks là đủ để chứng minh reducer thuần

Runtime checks có thể phát hiện mutation/serialization trong một số tình huống, nhưng không tự phát hiện mọi sự phụ thuộc thời gian, closure mutable, request identity và lỗi nghiệp vụ.

### 19.12. Dùng `switchMap` cho mọi action mà không xét side effect server

`switchMap` phù hợp cho GET mới nhất; nó không phải hợp đồng “save cũ đã rollback”. Concurrency nghiệp vụ thuộc Effect/server, còn reducer vẫn cần deterministic transition.

### 19.13. Trộn resource HTTP trực tiếp với reducer

`httpResource` hoặc RxJS pipeline là nguồn bất đồng bộ. Chúng có thể dispatch action, nhưng reducer không nên tạo resource, subscribe hay đợi response.

### 19.14. Test chỉ “dispatch thành công → items đúng”

Cần test cả no-op, immutable, replay, lỗi cũ, success cũ, A → B → A và những action khác không được phá invariant.

## 20. Bài tập thực hành

Xây một feature NgRx cho **Danh sách khóa học**. Thí nghiệm độc lập với backend thật, dùng các payload cố định để người học kiểm tra bằng reducer unit test.

### 20.1. State ban đầu

```ts
interface PracticeCourse {
  readonly id: string;
  readonly title: string;
  readonly level: 'basic' | 'advanced';
}

interface PracticeQuery {
  readonly term: string;
  readonly category: 'all' | 'angular' | 'rxjs';
}

type PracticeStatus = 'idle' | 'loading' | 'ready' | 'error';

interface PracticeState {
  readonly query: PracticeQuery;
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, PracticeCourse>>;
  readonly selectedId: string | null;
  readonly status: PracticeStatus;
  readonly activeRequestId: string | null;
  readonly error: string | null;
}

const practiceInitialState: PracticeState = {
  query: { term: '', category: 'all' },
  ids: [],
  entities: {},
  selectedId: null,
  status: 'idle',
  activeRequestId: null,
  error: null
};
```

### 20.2. Dữ liệu và action sequence cho Ca A

Tình huống bình thường:

1. `queryChanged({term:'angular',category:'all'})`.
2. `loadRequested({requestId:'r1',queryKey:'["angular","all"]'})`.
3. `loadSucceeded(r1)` trả:

```json
[
  { "id": "C101", "title": "Angular Signals", "level": "basic" },
  { "id": "C102", "title": "Angular RxJS", "level": "advanced" }
]
```

4. `courseSelected({id:'C102'})`.

Kết quả mong đợi: `status='ready'`, `ids=['C101','C102']`, `selectedId='C102'`, `activeRequestId=null`, `error=null`. `selectSelectedCourse` trả object C102. State ban đầu không bị thay đổi.

### 20.3. Ca B — response lỗi thời

Tạo một test **độc lập** từ state ban đầu:

1. `queryChanged(A)` với `A=['angular','all']`.
2. `loadRequested(rA1,A)`.
3. `queryChanged(B)` với `B=['rxjs','all']`.
4. `loadRequested(rB2,B)`.
5. `loadSucceeded(rB2,B)` trả C202:

```json
[
  { "id": "C202", "title": "RxJS nâng cao", "level": "advanced" }
]
```

6. Sau đó **cố tình dispatch** `loadSucceeded(rA1,A)` trả C101 của A.

Kỳ vọng: response rA1 bị bỏ; state vẫn `query=B`, `ids=['C202']`, `status='ready'`, `error=null`. Assert reducer trả **cùng reference** cho action lỗi thời.

### 20.4. Ca C — A → B → A cùng key, khác request

Tạo test **độc lập**:

1. `queryChanged(A) → loadRequested(rA1,A)`.
2. `queryChanged(B) → loadRequested(rB2,B)`.
3. `queryChanged(A) → loadRequested(rA3,A)`.
4. `loadSucceeded(rA3,A)` trả C101 revision mới:

```json
[
  { "id": "C101", "title": "Angular mới", "level": "advanced" }
]
```

5. `loadSucceeded(rA1,A)` trả C101 revision cũ:

```json
[
  { "id": "C101", "title": "Angular cũ", "level": "basic" }
]
```

Kỳ vọng: vẫn giữ **“Angular mới”**. Vì query key giống A, test phải bắt lỗi reducer **chỉ so key mà không so requestId**.

### 20.5. Ca D — lỗi và thử lại

Tạo test **độc lập**:

1. Query A và request r1 bắt đầu.
2. `loadFailed(r1,A,'HTTP 503')`.
3. `loadRequested(r2,A)`.
4. `loadSucceeded(r2,A,[])`.

Kỳ vọng cuối: `status='ready'`, `ids=[]`, `error=null`, `activeRequestId=null`. Một lỗi của r1 **không ngăn** action request mới hợp lệ của r2.

### 20.6. Yêu cầu viết code

1. Định nghĩa state và action dùng `createActionGroup`/`props` với payload serializable.
2. Dùng `createReducer`/`on` và `createFeature({name:'courses',reducer})`.
3. Viết helper `keyOf`, `indexCourses` và `isCurrentRequest` thuần.
4. Chặn `loadSucceeded/loadFailed` không khớp request hiện hành bằng `return state`.
5. Giữ `selectedId` hợp lệ khi danh sách tải lại; không lưu object `selectedCourse` như nguồn writable riêng.
6. Viết selector `selectVisibleCourses`, `selectSelectedCourse`, `selectCourseCount`.
7. Viết test replay cùng action log cho cùng kết quả; test state cũ bất biến.
8. Viết test Ca A, B, C, D, **mỗi ca khởi tạo state riêng**.
9. Viết một Effect GET với `switchMap`, tạo request ID bên ngoài reducer và bắt lỗi trong inner HTTP.
10. Giải thích vì sao không gọi `Math.random/Date.now/HttpClient` trong reducer.
11. Thử `Object.freeze` cho nhánh entity và xác minh reducer không mutate input.
12. So sánh `return state` khi action no-op với tạo `{...state}` không cần thiết.

### 20.7. Bảng tự đối chiếu

| Ca | Query cuối | Danh sách cuối | Status | Điểm phải kiểm tra |
| --- | --- | --- | --- | --- |
| A | A | C101, C102 | `ready` | Chọn C102 và giữ input bất biến |
| B | B | Chỉ C202 | `ready` | Bỏ `loadSucceeded(rA1,A)` |
| C | A | Chỉ C101 **“Angular mới”** | `ready` | Không nhận rA1 dù cùng query A |
| D | A | `[]` | `ready` | Lỗi 503 được xóa sau r2 thành công |

**Các ca A, B, C, D độc lập.** Không cộng các item giữa các ca. “Revision mới/cũ” trong Ca C chỉ thể hiện bằng nội dung/title/level của dữ liệu thử; nếu hệ thống thực có version server, mô hình sẽ cần field version và chiến lược reconcile tương ứng.

**Tiêu chí hoàn thành:** khi truyền cùng state/action vào reducer hai lần độc lập, kết quả bằng nhau về giá trị; không mutate input; response lỗi thời không sửa state; unit test không cần mạng, đồng hồ hoặc Angular TestBed.

## 21. Checklist review reducer trước khi merge

- [ ] Reducer chỉ nhận `state/action` và trả `nextState` đồng bộ.
- [ ] Không HTTP, subscription, router navigation, storage, logging hoặc analytics trong handler.
- [ ] Không `Date.now()`, `Math.random()` hoặc đọc global mutable.
- [ ] Action payload đủ request/query identity và serializable.
- [ ] State shape có một nguồn sự thật; dữ liệu dẫn xuất dùng selector.
- [ ] Các cập nhật immutable tạo reference mới đúng nhánh.
- [ ] Action không thay đổi gì trả lại `state` cũ.
- [ ] Không mutate array/object nested bằng `push/splice/sort` trực tiếp.
- [ ] Query change/reset không để dữ liệu scope cũ lẫn vào scope mới.
- [ ] Response HTTP success/failure đều được kiểm tra request ID/key.
- [ ] A → B → A có test để phân biệt lượt A cũ và mới.
- [ ] Invalid selection không phá invariant.
- [ ] Payload server được validate ở biên và không giữ reference mutable không cần thiết.
- [ ] Unit test reducer độc lập DI/HTTP.
- [ ] Test replay action log và freeze input theo trường hợp phù hợp.
- [ ] Test Effect cancellation và error recovery được tách khỏi unit test reducer.
- [ ] Root Store/feature provider được đăng ký đúng nơi và không trùng.
- [ ] Logout/đổi user có action/invalidation rõ cho state/cache riêng tư.
- [ ] Không nhầm deterministic với idempotent hoặc với khả năng rollback server.

## Ghi nhớ

- **Reducer là hàm thuần và xác định:** cùng `state/action` → cùng giá trị `nextState`, không cần môi trường bên ngoài.
- **Không mutate state cũ.** Dùng cập nhật bất biến, structural sharing và `return state` cho no-op.
- **Action đưa sự kiện và dữ kiện vào reducer.** Timestamp, ID ngẫu nhiên, kết quả HTTP, error message và request ID phải có từ bên ngoài reducer.
- **`createActionGroup`, `createReducer`, `on` và `createFeature`** cho phép tổ chức các chuyển trạng thái có kiểu rõ ràng và dễ kiểm thử.
- **Guard theo `requestId` và `queryKey`** giúp reducer bỏ phản hồi lỗi thời, kể cả A → B → A. `switchMap` ở Effect giúp hủy HTTP cũ nhưng không thay guard state khi có nhiều writer.
- **Selector và `Store.selectSignal` dành cho dữ liệu dẫn xuất/hiển thị**, không tạo thêm nguồn writable cho những giá trị tính được.
- **Unit test reducer không cần TestBed hay HTTP.** Test Effect/HTTP và provider registration là những tầng riêng.
- **Deterministic không phải idempotent và không phải mọi thứ tự action đều có cùng kết quả.** Một reducer tốt chỉ cam kết cùng state đầu và cùng chuỗi action sẽ tạo cùng state cuối.
