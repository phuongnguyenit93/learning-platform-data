# Quản lý immutability và serializability của state, action

Trong **ANGULAR_REACTIVE_PROGRAMMING**, ứng dụng Angular kết hợp **Signals, RxJS và NgRx** để tổ chức trạng thái và luồng sự kiện, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Khi dữ liệu đã được đưa vào **NgRx Store**, mỗi lần reducer xử lý action cần tạo ra một state mới **có thể dự đoán, so sánh và quan sát lại**. Hai yêu cầu thiết kế đặc biệt quan trọng là **immutability** (không sửa state/action đã có) và **serializability** (biểu diễn state/action bằng dữ liệu có thể chuyển đổi, ghi nhận và khôi phục một cách ổn định).

Ví dụ, một reducer thêm công việc mới bằng `state.tasks.push(task)` có thể làm UI nhận một state trông như cũ theo tham chiếu, khiến selector không tính lại như mong đợi. Mặt khác, nếu action chứa một `HttpErrorResponse`, `Date`, `Map`, `File` hoặc `Observable`, việc ghi lại action, kiểm tra tính thuần, lưu snapshot hay phát lại lịch sử trong công cụ phát triển có thể trở nên khó khăn. Ngay cả khi JavaScript cho phép chứa các object đó, chúng không phải hợp đồng payload thích hợp cho Store thông thường.

Bài thuộc chương **NgRx Store**, giải thích hai tính chất trên, cách thiết kế state/action typed, reducer bất biến, selector dẫn xuất, Effects cho I/O, runtime checks và các bài kiểm thử xác nhận hành vi. Trọng tâm là **quản lý dữ liệu đúng**; không phải mọi object trong Angular đều cần được đưa lên Store.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **không mutate dữ liệu cũ** và **dữ liệu có thể serializable**, cũng như lý do NgRx cần cả hai.
2. Phân biệt **shallow copy** với **immutable update ở mọi cấp bị thay đổi**, nhận diện `push`, `splice`, `sort`, sửa property lồng nhau và mutate action payload.
3. Thiết kế state/action chủ yếu gồm **plain objects, arrays, strings, numbers, booleans, null** với quy tắc kiểu và phạm vi dữ liệu rõ ràng.
4. Thay `Date` bằng chuỗi ISO hoặc timestamp, `Map/Set` bằng entity dictionary/ID arrays, `Error` bằng thông tin lỗi thuần, và để những object runtime như `File`/`Observable` ngoài Store khi thích hợp.
5. Viết **reducer thuần, bất biến** và selector memoized; tránh lưu field dẫn xuất có thể tính lại từ nguồn.
6. Cấu hình và hiểu giới hạn của **NgRx runtime checks** cho state/action, bao gồm kiểm tra tính bất biến và khả năng tuần tự hóa.
7. Tổ chức Effects/HTTP để action kết quả vẫn serializable và request cũ được hủy theo yêu cầu nghiệp vụ.
8. Viết unit test chứng minh reducer không sửa state/action cũ, tham chiếu được thay đúng cấp, selector tính lại và action HTTP failure không mang object lỗi runtime.

## 2. Hai tính chất: khác nhau nhưng bổ trợ nhau

### 2.1. Immutability: dữ liệu đã phát không bị sửa lại

Với state `S₀` và action `A`, reducer tính:

\[
S_1 = reducer(S_0, A)
\]

**Immutability** yêu cầu reducer không làm thay đổi nội dung của `S₀` hoặc `A`. Nếu phải sửa một dòng công việc, reducer **trả về một state mới** cùng các object mới trên nhánh bị sửa. Những nhánh không đổi có thể **dùng lại tham chiếu cũ** để phục vụ memoization.

```text
Trước: S0 ──> entities ──> task#7 { status: "todo" }

Action: changeTaskStatus({ id: "7", status: "done" })

Sau:   S1 ──> entities' ─> task#7' { status: "done" }

S0.entities và task#7 vẫn còn nguyên.
Những task không đổi có thể dùng lại object cũ.
```

Điều này không đòi hỏi ứng dụng *deep clone toàn bộ Store* sau mỗi action. Cách cập nhật đúng là tạo bản sao ở **đường dẫn bị thay đổi** và giữ tham chiếu cho các nhánh không liên quan.

### 2.2. Serializability: dữ liệu có biểu diễn dễ ghi lại/khôi phục

NgRx thường phát huy lợi ích khi state/action có thể được biểu diễn bằng **dữ liệu thuần, ổn định**:

```json
{
  "type": "[Tasks Page] Change Status",
  "id": "task-7",
  "status": "done",
  "changedAtIso": "2026-12-16T10:20:00.000Z"
}
```

Thông tin trên chỉ gồm strings, có thể ghi vào nhật ký action hoặc truyền qua JSON mà không cần giữ class prototype, socket, DOM reference hoặc hàm. Việc có payload serializable **không đồng nghĩa** action đã hợp lệ về mặt nghiệp vụ hay được backend xác nhận; nó mới là điều kiện thuận lợi để hệ thống kiểm thử và quan sát.

### 2.3. Một đối tượng có thể chỉ đáp ứng một trong hai điều kiện

| Ví dụ | Immutability | Serializability | Nhận xét |
| --- | --- | --- | --- |
| `{ id:'7', status:'done' }` không bị mutate | Có nếu code tôn trọng hợp đồng | Có | Phù hợp cho state/action. |
| Object plain nhưng reducer sửa `status` trực tiếp | **Không** | Có | JSON được nhưng vi phạm immutable reducer. |
| Object `Date` không ai đụng đến | Có thể được đối xử như không đổi | **Không nên** trong Store | Prototype và API mutable, không phải dữ liệu JSON plain. |
| `Map<string, Task>` không mutate | Có thể được đối xử như không đổi | **Không** theo mô hình plain JSON thông dụng | `JSON.stringify(new Map(...))` không giữ entries như kỳ vọng. |
| Chuỗi ISO `'2026-12-16T...'` | Có | Có | Cần parse khi dùng API Date. |
| `File`/DOM element/`Observable` | Không phù hợp để quản lý bằng reducer | Không phù hợp | Giữ ở adapter/service/view; Store chứa ID, metadata hoặc trạng thái. |

**Đừng đánh đồng “`JSON.stringify` không throw” với “payload khôi phục đúng nghĩa”.** `JSON.stringify(new Map(...))` có thể cho `{}`; `undefined` trong object có thể bị bỏ; `NaN` và `Infinity` thường bị chuyển thành `null`. Kết quả là serialize *không lỗi* nhưng **mất thông tin**. Vì vậy định nghĩa serializable state cần cả **kiểu dữ liệu** lẫn **quy ước giá trị hợp lệ**.

## 3. Vì sao NgRx quan tâm tới identity và khả năng replay?

NgRx Store xử lý action qua reducer và phát state mới. Các selector memoized có thể dùng tham chiếu dữ liệu đầu vào để quyết định phép tính dẫn xuất có cần chạy lại không. Khi reducer mutate dữ liệu cũ rồi trả cùng tham chiếu:

- Một selector có thể cho kết quả **stale** vì input reference không thay đổi.
- UI dùng `store.selectSignal`/`AsyncPipe` có thể không quan sát được cập nhật theo mong đợi.
- Redux DevTools/time-travel hoặc test so sánh trước/sau không còn thấy snapshot đáng tin vì `S₀` đã bị sửa tại chỗ.
- Hai consumer đã giữ object state cũ có thể thấy nội dung tự thay đổi **ngoài một notification hợp lệ**.

Serializability giúp:

- Ghi lại action payload và state snapshot để kiểm tra/debug.
- Phát lại những chuyển đổi có thể dự đoán nếu reducer thuần.
- Lưu/khôi phục dữ liệu có chủ đích khi cần persistence.
- Cắt ranh giới rõ giữa **dữ liệu nghiệp vụ** và **object runtime** (service, callback, request, DOM).

**Giới hạn:** Serializable payload không bảo đảm một lần replay thực sự giống hệt nếu reducer đọc `Date.now()`, `Math.random()`, browser storage hoặc gọi API bên trong reducer. Vì thế ngoài immutable/serializable, reducer còn phải **thuần và xác định** đối với cùng input.

## 4. Những mutation phổ biến cần loại bỏ

### 4.1. Mảng: `push`, `splice`, `sort`, `reverse`

```ts
interface Task {
  id: string;
  title: string;
}
interface State {
  tasks: readonly Task[];
}
const oldState: State = {
  tasks: [{ id: '1', title: 'Viết tài liệu' }]
};
const newTask: Task = { id: '2', title: 'Kiểm thử' };

// SAI: ví dụ độc lập với oldState dùng cho cách ĐÚNG bên dưới.
const unsafeState: State = { tasks: [...oldState.tasks] };
(unsafeState.tasks as Task[]).push(newTask);
// Nội dung unsafeState.tasks đã bị mutate.

// ĐÚNG: tạo mảng mới, không sửa mảng nguồn.
const nextState: State = {
  ...oldState,
  tasks: [...oldState.tasks, newTask]
};
```

Để sửa/xóa/sắp xếp:

```ts
const changed = oldState.tasks.map(task =>
  task.id === '1' ? { ...task, title: 'Bản sửa' } : task
);

const removed = oldState.tasks.filter(task => task.id !== '1');

const sorted = [...oldState.tasks].sort(
  (a, b) => a.title.localeCompare(b.title, 'vi-VN')
);

// KHÔNG gọi oldState.tasks.sort(...), vì sort sửa mảng tại chỗ.
```

`ReadonlyArray<T>` hoặc `readonly T[]` giúp TypeScript phát hiện nhiều mutation khi compile. Tuy nhiên, TypeScript không deep-freeze dữ liệu ở runtime; một đoạn mã JavaScript không qua kiểm tra kiểu hoặc một cast có thể vẫn sửa object. Cần cả quy ước viết reducer và kiểm thử/runtime checks.

### 4.2. Object lồng nhau: spread ở cấp cha chưa đủ

```ts
interface ProfileState {
  readonly user: {
    readonly id: string;
    readonly preferences: {
      readonly theme: 'light' | 'dark';
      readonly language: string;
    };
  };
}

const state: ProfileState = {
  user: {
    id: 'u1',
    preferences: { theme: 'light', language: 'vi' }
  }
};

// SAI: ví dụ độc lập để không làm hỏng state ở phần ĐÚNG.
const unsafeSource: ProfileState = {
  user: {
    id: 'u2',
    preferences: { theme: 'light', language: 'vi' }
  }
};
const wrong = { ...unsafeSource };
(wrong.user.preferences as { theme: string }).theme = 'dark';
// unsafeSource.user.preferences.theme cũng đã bị mutate.

// ĐÚNG: sao chép từng cấp trên đường dẫn bị sửa.
const next: ProfileState = {
  ...state,
  user: {
    ...state.user,
    preferences: {
      ...state.user.preferences,
      theme: 'dark'
    }
  }
};
```

Những nhánh không đổi được tái sử dụng. Nếu dữ liệu lồng quá sâu khiến mỗi reducer phải spread rất nhiều lớp, cân nhắc **normalize entity state theo ID**, hoặc chia domain state thành các feature có owner rõ. Không thêm một thư viện mutable/immutable abstraction chỉ để che mất cấu trúc nghiệp vụ.

### 4.3. Action payload cũng không được mutate

```ts
import { Task } from './tasks.models';

// KHÔNG NÊN: sửa trực tiếp mảng nhận từ action.
function unsafeSort(tasks: Task[]): void {
  tasks.sort((a, b) => a.title.localeCompare(b.title));
}

// NÊN: tạo mảng mới rồi mới sắp xếp; dùng để suy ra IDs.
function sortedTaskIds(tasks: readonly Task[]): readonly string[] {
  const sorted = [...tasks].sort(
    (a, b) => a.title.localeCompare(b.title)
  );
  return sorted.map(task => task.id);
}
```

Một action có thể được nhiều reducer, Effect hoặc logger đọc. Nếu reducer A sửa mảng payload, reducer B có thể quan sát action đã bị thay đổi mà không có hợp đồng rõ; việc debug/replay cũng bị ảnh hưởng. **State và action đều là input đọc**, không phải vùng bộ nhớ reducer được phép sở hữu rồi mutate.

## 5. Dữ liệu nào thích hợp trong state/action?

Trong phần lớn dự án, một **hợp đồng plain JSON data** là điểm xuất phát tốt.

| Loại giá trị | Đề xuất | Lý do |
| --- | --- | --- |
| `string`, `boolean`, `null` | Dùng trực tiếp | Dễ serializable. |
| `number` hữu hạn | Dùng khi đơn vị/quy tắc rõ | Tránh `NaN`/`Infinity`; tiền có thể cần integer minor unit. |
| Plain object và array | Nên dùng | Không chứa method/prototype đặc biệt. |
| ID hoặc key | Nên dùng | Cho phép normalize, tra cứu và tránh object trùng. |
| `Date` | Lưu ISO string hoặc epoch milliseconds | Giữ dữ liệu thời gian; parse về `Date` tại tầng trình bày khi cần. |
| `Map`/`Set` | Lưu record/object và ID array | JSON không tự giữ cấu trúc của Map/Set. |
| `Error`/`HttpErrorResponse` | Lưu `code/message/status` đơn giản | Tránh object có prototype, request và thuộc tính runtime. |
| `File`/`Blob` | Không đưa file bytes vào Store thông thường | Dùng upload service; Store chứa upload ID/progress/status. |
| `Observable`/`Promise`/`Subscription` | Không lưu vào Store | Đây là đối tượng thực thi/lifecycle, không phải snapshot nghiệp vụ. |
| Angular service, `FormGroup`, DOM element | Không lưu vào Store | Gắn với DI/view/runtime; không serializable. |
| Function/closure | Không dùng làm action/state payload | Không thể replay có ý nghĩa từ JSON. |
| `BigInt`, `Symbol` | Không lưu trực tiếp | JSON không hỗ trợ nhất quán; dùng format string theo hợp đồng. |

### 5.1. `Date`: ý nghĩa nghiệp vụ phải đi cùng đơn vị

```ts
// KHÔNG NÊN làm action payload:
const payloadWithDate = {
  id: 'task-7',
  changedAt: new Date()
};

// NÊN: biểu diễn dữ liệu thời điểm cụ thể.
const payloadWithIso = {
  id: 'task-7',
  changedAtIso: new Date().toISOString()
};

// Hoặc dùng timestamp millisecond từ Unix epoch:
const changedAtMs = Date.now();
```

`Date` có thể được `JSON.stringify` chuyển thành ISO string, nhưng khi parse lại kết quả là **string**, không còn là `Date` instance. Vì vậy nếu trong Store code lúc đọc kỳ vọng `changedAt.getTime()`, chương trình có thể lỗi sau rehydration. Chọn **ISO string** hoặc **epoch milliseconds** ngay từ thiết kế để dữ liệu có cùng shape trước/sau serialization.

Với lịch theo múi giờ, phân biệt **instant** (thời điểm toàn cục) với **local date** (ví dụ ngày sinh hoặc ngày nghỉ). Một ISO instant không thay thế hoàn toàn bộ `localDate + timeZone` nếu nghiệp vụ phụ thuộc lịch địa phương.

### 5.2. Lỗi HTTP: chỉ đưa thông tin cần hiển thị vào action

```ts
interface SerializableFailure {
  readonly status: number | null;
  readonly code: string;
  readonly message: string;
}

// Payload action failure nên có kiểu plain:
const failure: SerializableFailure = {
  status: 503,
  code: 'SERVICE_UNAVAILABLE',
  message: 'Dịch vụ tạm thời không khả dụng'
};
```

**Không** dispatch nguyên `HttpErrorResponse` hoặc `Error` vào action. Chúng có các thuộc tính, prototype và tham chiếu runtime không cần thiết cho reducer. Tầng Effect/API adapter chuyển chúng thành dữ liệu tối thiểu; không đưa stack trace, token hoặc thông tin nhạy cảm vào Store/DevTools chỉ để debug.

### 5.3. `Map`, `Set` và dữ liệu normalized

```ts
// KHÔNG NÊN làm state canonical:
const selectedIds = new Set(['task-1', 'task-2']);
const taskMap = new Map([['task-1', { title: 'Viết bài' }]]);

// NÊN:
interface SerializableSelection {
  readonly selectedIds: readonly string[];
  readonly tasksById: Readonly<
    Record<string, { readonly title: string }>
  >;
}

const selection: SerializableSelection = {
  selectedIds: ['task-1', 'task-2'],
  tasksById: {
    'task-1': { title: 'Viết bài' }
  }
};
```

Nếu cần truy vấn nhanh, selector có thể tạo **`Map` như một derived object tạm thời** ngoài canonical Store; điều đó khác với lưu `Map` trực tiếp trong state. Đừng cho component mutate đối tượng derived rồi mong Store thay đổi. Nguồn sự thật vẫn là dictionary/ID arrays trong Store.

## 6. Ví dụ xuyên suốt: Task Board với state và action serializable

Ta xây dựng một bảng công việc tối giản. Giả định backend có `GET /api/tasks` trả danh sách:

```json
[
  {
    "id": "task-1",
    "title": "Viết bài học",
    "status": "todo",
    "updatedAtIso": "2026-12-16T08:00:00.000Z"
  },
  {
    "id": "task-2",
    "title": "Kiểm tra nội dung",
    "status": "doing",
    "updatedAtIso": "2026-12-16T08:05:00.000Z"
  }
]
```

State cần giữ:

- Entity **theo ID**, không chép cùng task vào nhiều vị trí ghi được.
- **Thứ tự ID** để render danh sách.
- **ID đang chọn**, không giữ một writable `selectedTask` thứ hai.
- Một **load state có kiểu**, không cần ba boolean `loading/success/error` độc lập.

Những giá trị như `allTasks`, `doneCount`, `selectedTask` và `canMarkDone` sẽ được **suy ra bằng selector**.

### 6.1. Model typed

```ts
// tasks.models.ts
export type TaskStatus = 'todo' | 'doing' | 'done';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly status: TaskStatus;
  readonly updatedAtIso: string;
}

export type TaskLoadState =
  | { readonly status: 'idle' }
  | { readonly status: 'loading' }
  | { readonly status: 'success' }
  | { readonly status: 'error'; readonly message: string };

export interface TasksState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Task>>;
  readonly selectedId: string | null;
  readonly load: TaskLoadState;
}
```

`TasksState` gồm **plain objects, arrays, strings và null**. Trường `updatedAtIso` là string; `load` dùng discriminated union để không có tổ hợp “đang tải đồng thời đã lỗi” nếu reducer chỉ trả các nhánh hợp lệ.

### 6.2. Action creators có payload thuần

```ts
// tasks.actions.ts
import { createAction, props } from '@ngrx/store';
import { Task, TaskStatus } from './tasks.models';

export const loadTasks = createAction('[Tasks Page] Load Tasks');

export const loadTasksSuccess = createAction(
  '[Tasks API] Load Tasks Success',
  props<{ tasks: readonly Task[] }>()
);

export const loadTasksFailure = createAction(
  '[Tasks API] Load Tasks Failure',
  props<{ message: string }>()
);

export const selectTask = createAction(
  '[Tasks Page] Select Task',
  props<{ id: string | null }>()
);

export const changeTaskStatus = createAction(
  '[Tasks Page] Change Task Status',
  props<{
    id: string;
    status: TaskStatus;
    changedAtIso: string;
  }>()
);
```

Action `changeTaskStatus` mang **dữ liệu thời điểm đã được tạo ở bên ngoài reducer**. Nếu reducer tự gọi `new Date()` hay `Date.now()`, cùng một action có thể tạo state khác nhau ở các lần replay; chuyển tính toán phụ thuộc thời gian ra command handler/Effect trước khi dispatch giúp reducer xác định với cùng input.

Tạo chuỗi ISO ở client trong ví dụ chỉ để minh họa local state. Nếu `updatedAtIso` phải là **thời điểm server xác nhận**, hãy dùng action success từ backend thay vì coi đồng hồ trình duyệt là authoritative.

### 6.3. Reducer bất biến, không mutate action

```ts
// tasks.reducer.ts
import { createReducer, on } from '@ngrx/store';
import {
  changeTaskStatus, loadTasks, loadTasksFailure,
  loadTasksSuccess, selectTask
} from './tasks.actions';
import { Task, TasksState } from './tasks.models';

export const initialTasksState: TasksState = {
  ids: [],
  entities: {},
  selectedId: null,
  load: { status: 'idle' }
};

export const tasksReducer = createReducer(
  initialTasksState,

  on(loadTasks, (state): TasksState => ({
    ...state,
    load: { status: 'loading' }
  })),

  on(loadTasksSuccess, (state, { tasks }): TasksState => {
    // Tạo object riêng để không mutate action payload sau này.
    const clonedTasks: Task[] = tasks.map(task => ({ ...task }));
    return {
      ...state,
      ids: clonedTasks.map(task => task.id),
      entities: Object.fromEntries(
        clonedTasks.map(task => [task.id, task])
      ),
      load: { status: 'success' }
    };
  }),

  on(loadTasksFailure, (state, { message }): TasksState => ({
    ...state,
    load: { status: 'error', message }
  })),

  on(selectTask, (state, { id }): TasksState => ({
    ...state,
    selectedId: id
  })),

  on(changeTaskStatus, (
    state, { id, status, changedAtIso }
  ): TasksState => {
    const task = state.entities[id];
    if (!task) return state; // Không có task, không có thay đổi.
    if (
      task.status === status &&
      task.updatedAtIso === changedAtIso
    ) return state;

    return {
      ...state,
      entities: {
        ...state.entities,
        [id]: { ...task, status, updatedAtIso: changedAtIso }
      }
    };
  })
);
```

Đánh giá từng nhánh:

1. `loadTasks` tạo object state mới và một union `load` hợp lệ, **giữ nguyên danh sách** trong lúc loading. Nếu yêu cầu phải xóa dữ liệu cũ khi đổi phạm vi user/tenant, cần **action reset riêng** chứ không dựa vào behavior ngẫu nhiên.
2. `loadTasksSuccess` tạo `ids` và `entities` mới, không `sort` hoặc `push` lên mảng `tasks` của action. Ví dụ này giả định response đã được adapter kiểm tra và có **ID duy nhất**.
3. `loadTasksFailure` giữ entity data cũ nhưng biểu diễn lỗi tải hiện hành rõ. UI phải quyết định có hiển thị dữ liệu cũ với nhãn stale hay tạm ẩn nó.
4. `selectTask` chỉ thay `selectedId` — không lưu bản sao `selectedTask`, vì selector có thể tra từ ID.
5. `changeTaskStatus` sao chép `state`, `entities` và task bị thay, **không sửa task cũ**; các task khác giữ tham chiếu cũ.

**Chính sách ví dụ:** nếu danh sách GET mới không chứa `selectedId` cũ, selector `selectedTask` sẽ trả `null`; `selectedId` có thể vẫn giữ ID. Nếu nghiệp vụ yêu cầu tự bỏ selection trong lần load success, đặt quy tắc đó **tường minh trong reducer**, có test tương ứng. Không tạo effect để đồng bộ `selectedTask` vào một writable state thứ hai.

### 6.4. Selector chỉ suy ra read model

```ts
// tasks.selectors.ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import { Task, TasksState } from './tasks.models';

export const selectTasksState =
  createFeatureSelector<TasksState>('tasks');

export const selectAllTasks = createSelector(
  selectTasksState,
  state => state.ids
    .map(id => state.entities[id])
    .filter((task): task is Task => task !== undefined)
);

export const selectDoneCount = createSelector(
  selectAllTasks,
  tasks => tasks.filter(task => task.status === 'done').length
);

export const selectSelectedTask = createSelector(
  selectTasksState,
  state => state.selectedId === null
    ? null
    : state.entities[state.selectedId] ?? null
);

export const selectCanMarkSelectedDone = createSelector(
  selectSelectedTask,
  task => task !== null && task.status !== 'done'
);

export const selectTasksLoad = createSelector(
  selectTasksState,
  state => state.load
);
```

Selector là các **phép tính thuần và memoized**. `selectDoneCount` không cần field `doneCount` trong Store. `selectSelectedTask` sẽ đọc dữ liệu entity hiện hành; nếu `entities` cập nhật đúng cách, nó không giữ một object selected stale riêng.

**Không dùng selector để gọi HTTP, ghi Store hay tạo notification cho mỗi action.** Selector quan tâm **state và giá trị dẫn xuất**, không phải event log. Hai action khác nhau có thể dẫn tới cùng state; một selector cũng có thể không phát giá trị mới nếu đầu vào không đổi.

## 7. Effects: I/O ở ngoài reducer, action kết quả vẫn serializable

NgRx Effect phù hợp để thực hiện HTTP GET, xử lý lỗi và phát action kết quả. Reducer không được inject `HttpClient`, `Router` hoặc đọc `localStorage` để quyết định state.

### 7.1. Một Effect tải danh sách theo chính sách latest-only

```ts
// tasks.effects.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  loadTasks, loadTasksFailure, loadTasksSuccess
} from './tasks.actions';
import { Task } from './tasks.models';

@Injectable()
export class TasksEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(loadTasks),
    switchMap(() => this.http.get<readonly Task[]>('/api/tasks').pipe(
      map(tasks => loadTasksSuccess({ tasks })),
      catchError(() => of(loadTasksFailure({
        message: 'Không thể tải danh sách công việc'
      })))
    ))
  ));
}
```

Ở đây `HttpClient.get<T>` cung cấp **kiểu TypeScript** cho response, nhưng bản thân generic **không validate JSON runtime**. API adapter nên kiểm tra schema, ID duy nhất, status hợp lệ và định dạng thời điểm nếu dữ liệu từ nguồn không đáng tin hoặc có rủi ro schema mismatch; sau đó dispatch plain `Task[]` đã chuẩn hóa.

`switchMap` phù hợp vì **một lượt load GET mới** khiến kết quả của lượt trước không còn cần thiết. Khi action `loadTasks` mới đến, subscription inner GET cũ bị hủy. Điều này **không bảo đảm server đã ngừng xử lý request**, chỉ bảo đảm pipeline này không nhận response cũ qua inner đã unsubscribe.

**Không áp dụng `switchMap` cho mọi action ghi dữ liệu.** Với POST/PATCH bắt buộc xử lý mọi lệnh, cần chính sách `concatMap`/`mergeMap`/`exhaustMap`, ACK, retry/idempotency và ownership phù hợp nghiệp vụ. Các tác vụ quan trọng không nên bị hủy âm thầm chỉ vì người dùng chuyển route.

### 7.2. Không dispatch nguyên `HttpErrorResponse`

```ts
// KHÔNG NÊN (về nguyên tắc payload):
// catchError(error => of(loadTasksFailure({ error })))
// Action chứa HttpErrorResponse/Error object runtime.

// NÊN:
catchError(() => of(loadTasksFailure({
  message: 'Không thể tải danh sách công việc'
})))
```

Đoạn nhỏ trên là **fragment để đặt bên trong Effect**, sử dụng `catchError` và `of` đã import ở đoạn đầy đủ. Trong ứng dụng cần thông tin HTTP status/code, adapter có thể tạo `{ status: number | null, code: string, message: string }`. Không dispatch nguyên Error stack hoặc dữ liệu nhạy cảm; thông báo hiển thị nên phù hợp quyền truy cập và quy tắc bảo mật.

### 7.3. Phân biệt state load và dữ liệu đã tải

Nếu `loadTasksFailure` đến sau khi UI từng tải thành công, reducer ví dụ giữ lại `ids/entities` nhưng đặt `load.status='error'`. Đây là một **chính sách stale-data** có chủ đích để UI có thể hiển thị dữ liệu trước kèm cảnh báo. Nếu không muốn giữ kết quả cũ khi đổi user/tenant, cần có **reset action** để xóa cache/state đúng scope; đừng coi “state lỗi” tự đồng nghĩa dữ liệu cũ đã biến mất.

### 7.4. Action payload chỉ là một hợp đồng dữ liệu

Action `loadTasksSuccess` chứa plain tasks có kiểu; **không thể tự đảm bảo** những điều sau:

- Request đã được backend phân quyền đúng.
- Dữ liệu có revision mới nhất ở hệ thống eventual-consistency.
- Consumer khác chưa dispatch một mutation sau khi GET bắt đầu.
- Một action success cũ không ghi đè data mới nếu có nhiều Effect khác nhau cùng phát success.

Nếu có nhiều nguồn tải, scope user/tenant, pagination hoặc mutation song song, cần **request key**, generation/version hoặc reducer guard tương ứng. Immutability và serializability tạo nền tảng tốt, nhưng **không thay thế concurrency control**.

## 8. Cấu hình Store và runtime checks

TypeScript `readonly` ngăn nhiều lỗi khi compile, nhưng không bảo vệ tuyệt đối dữ liệu JavaScript ở runtime. NgRx có các **runtime checks** giúp phát hiện vi phạm trong quá trình dispatch/reduce, đặc biệt hữu ích ở môi trường phát triển và test.

### 8.1. Ví dụ cấu hình standalone Angular

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { provideStore } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import { tasksReducer } from './tasks.reducer';
import { TasksEffects } from './tasks.effects';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(),
    provideStore(
      { tasks: tasksReducer },
      {
        runtimeChecks: {
          strictStateImmutability: true,
          strictActionImmutability: true,
          strictStateSerializability: true,
          strictActionSerializability: true
        }
      }
    ),
    provideEffects(TasksEffects)
  ]
};
```

Mã trên minh họa cấu hình **root Store** của ví dụ, với reducer đăng ký dưới key `'tasks'` để khớp `createFeatureSelector<TasksState>('tasks')`. Với dự án khai báo feature qua `provideState` hoặc NgModule, hãy đăng ký reducer ở đúng scope; ý nghĩa kiểm tra state/action vẫn tương tự. Các option/runtime checks cụ thể cần được đối chiếu với phiên bản NgRx mà dự án đang cài, đặc biệt khi có custom meta-reducers.

| Runtime check | Mục tiêu |
| --- | --- |
| `strictStateImmutability` | Phát hiện những thao tác mutate state đang được reducer xử lý. |
| `strictActionImmutability` | Phát hiện những thao tác mutate action/payload trong luồng xử lý. |
| `strictStateSerializability` | Phát hiện các giá trị state không phù hợp với cấu trúc serializable được NgRx kiểm tra. |
| `strictActionSerializability` | Phát hiện action có payload không phù hợp với cấu trúc serializable. |

NgRx cũng có các runtime checks khác ở một số phiên bản, như kiểm tra action type hoặc việc dispatch trong Angular zone. Chúng phục vụ các mục tiêu khác; **không thay thế** bốn kiểm tra cốt lõi của bài. Không nên dựa vào giả định mọi dự án đều có mặc định giống nhau — cấu hình tường minh giúp nhóm đọc được chính sách mong muốn.

### 8.2. Runtime check phát hiện lỗi gì?

Ví dụ một reducer cố tình mutate:

```ts
// KHÔNG NÊN — minh họa hành vi bị runtime checks cảnh báo.
on(changeTaskStatus, (state, { id, status }) => {
  const task = state.entities[id];
  if (task) {
    (task as { status: string }).status = status;
  }
  return state;
});
```

Với `strictStateImmutability`, việc cố gắng sửa task thuộc state hiện tại là một vi phạm; trong môi trường kiểm tra thích hợp, NgRx có thể ném lỗi thay vì để reducer lặng lẽ thay object cũ. Nhưng runtime checks không có nghĩa mọi lỗi nghiệp vụ đều được phát hiện. Một reducer trả **state mới nhưng tính tổng sai**, hoặc xử lý sai permission, vẫn có thể thỏa hai yêu cầu dữ liệu mà kết quả nghiệp vụ sai.

Một action mang `Date`:

```ts
// KHÔNG NÊN khi yêu cầu action payload là plain serializable.
const action = {
  type: '[Tasks Page] Example',
  date: new Date()
};
```

Ngay cả khi một công cụ có thể stringify Date thành string, object action ban đầu **không phải plain JSON object data** theo hợp đồng Store đang dùng. Hãy chuẩn hóa nó ở ranh giới command thành `{dateIso: string}`.

### 8.3. Giới hạn của runtime checks

- **Không thay thế type checking và validation backend.** Một action có `quantity = -4` vẫn có thể gồm toàn primitive và không mutate gì.
- **Không kiểm tra mọi đường dữ liệu ngoài Store.** Một array trong component service không đi qua reducer/action có thể bị mutate độc lập.
- **Không biến object thành immutable theo nghĩa cấu trúc dữ liệu vĩnh viễn.** Kiểm tra/freeze phục vụ phát hiện lỗi trong cơ chế và môi trường có hỗ trợ.
- **Không bảo đảm bảo mật.** Action serializable chứa token/password vẫn là rủi ro, nhất là khi DevTools/logging có thể ghi payload.
- **Không bảo đảm response HTTP đúng thứ tự.** Cần operator, key/version guard và chính sách lưu trữ.
- **Có thể có chi phí runtime.** Dữ liệu Store rất lớn hoặc action payload khổng lồ có thể làm check/DevTools nặng; nên xem xét dữ liệu nào thực sự cần giữ trong Store thay vì tắt kiểm tra để che thiết kế quá tải.

**Không xử lý lỗi bằng cách vô hiệu hóa runtime checks ngay khi thấy exception.** Hãy xem chính xác state/action nào có shape không phù hợp, đổi thành dữ liệu thuần hoặc chuyển object runtime ra một service có owner rõ ràng.

## 9. NgRx DevTools, log và persistence: vì sao serializable hữu ích?

Một state/action gồm plain values thường dễ:

1. Ghi lại lịch sử action và quan sát state trước/sau.
2. Kiểm tra reducer tái tạo cùng state từ cùng chuỗi action.
3. Chụp snapshot để hỗ trợ debug, có thể chuyển qua JSON.
4. Cấu hình persistence có chọn lọc (nếu nghiệp vụ cần).
5. Tách dữ liệu phục vụ UI khỏi những object runtime không thể replay.

Tuy nhiên, **“serializable” không tự động đồng nghĩa “nên persist”**. Một response chứa thông tin phiên, dữ liệu cá nhân hoặc quyền truy cập có thể serializable nhưng không phù hợp để lưu vào browser storage hay xuất qua DevTools/log.

### 9.1. DevTools chỉ nên bật theo chính sách môi trường

```ts
// Ví dụ cấu hình tùy chọn khi ứng dụng có @ngrx/store-devtools.
import { isDevMode } from '@angular/core';
import { provideStoreDevtools } from '@ngrx/store-devtools';

const devtoolsProvider = provideStoreDevtools({
  maxAge: 25,
  logOnly: !isDevMode()
});
```

Đây là **đoạn provider tùy chọn**, cần thêm vào `providers` khi ứng dụng đã cài package tương ứng và có chính sách bật/tắt thích hợp. `logOnly` là một cấu hình hạn chế thao tác DevTools, **không phải biện pháp bảo mật để vô hiệu hóa hoàn toàn ghi nhận dữ liệu**. Với sản phẩm chứa dữ liệu nhạy cảm, cân nhắc **không kích hoạt DevTools ở production** và sanitize/không dispatch những payload nhạy cảm.

### 9.2. Persistence: lưu gì, phiên bản nào, thuộc ai?

Nếu muốn khôi phục một bộ lọc hoặc bản nháp sau reload:

- Chọn rõ **một tập state phù hợp** để persist, không tự stringify toàn Store.
- Xác định `schemaVersion` và cách migrate khi model đổi.
- Giữ timestamp/revision và chính sách invalidate với dữ liệu server.
- Reset state theo **user/tenant/session** khi logout hoặc đổi tài khoản.
- Không đưa token/secret, dữ liệu thanh toán hoặc thông tin người dùng nhạy cảm vào storage chỉ vì chúng là plain strings.
- Thực hiện I/O lưu/đọc ở **service/Effect/hydration boundary**, không đọc `localStorage` trong reducer để giữ reducer thuần.

Một reducer phụ thuộc dữ liệu ngầm ngoài action/state có thể phá khả năng replay. Persistence nên cung cấp **một action khởi tạo/hydrate có payload đã kiểm tra**, hoặc cách cấu hình mà dự án cho phép, thay vì lén sửa state trong một getter.

## 10. Angular Signals và Store: đọc state mà không tạo nguồn ghi thứ hai

NgRx Store là nguồn sự thật cho task list của ví dụ. Component có thể dùng `store.selectSignal(...)` để đọc selectors như Signals và dùng action để yêu cầu thay đổi.

### 10.1. Component đầy đủ

```ts
// tasks-page.component.ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  changeTaskStatus, loadTasks, selectTask
} from './tasks.actions';
import {
  selectAllTasks, selectCanMarkSelectedDone,
  selectDoneCount, selectSelectedTask,
  selectTasksLoad
} from './tasks.selectors';
import { TaskStatus } from './tasks.models';

@Component({
  selector: 'app-tasks-page',
  standalone: true,
  template: `
    <h1>Công việc</h1>
    <button type="button" (click)="reload()">Tải lại</button>

    @if (load().status === 'loading') {
      <p role="status">Đang tải...</p>
    }
    @if (load().status === 'error') {
      <p role="alert">Không tải được dữ liệu.</p>
    }

    <p>Đã hoàn thành: {{ doneCount() }}</p>

    @for (task of tasks(); track task.id) {
      <button type="button" (click)="choose(task.id)">
        {{ task.title }} — {{ task.status }}
      </button>
    } @empty {
      <p>Chưa có công việc nào trong read model.</p>
    }

    @if (selected(); as task) {
      <section>
        <h2>Đang chọn: {{ task.title }}</h2>
        <button
          type="button"
          [disabled]="!canMarkDone()"
          (click)="markDone(task.id)"
        >
          Đánh dấu xong
        </button>
      </section>
    }
  `
})
export class TasksPageComponent {
  private readonly store = inject(Store);

  readonly tasks = this.store.selectSignal(selectAllTasks);
  readonly doneCount = this.store.selectSignal(selectDoneCount);
  readonly selected = this.store.selectSignal(selectSelectedTask);
  readonly canMarkDone =
    this.store.selectSignal(selectCanMarkSelectedDone);
  readonly load = this.store.selectSignal(selectTasksLoad);

  constructor() {
    this.reload();
  }

  reload(): void {
    this.store.dispatch(loadTasks());
  }

  choose(id: string): void {
    this.store.dispatch(selectTask({ id }));
  }

  markDone(id: string): void {
    // Tạo timestamp ngoài reducer; ví dụ dùng thời gian client.
    this.changeStatus(id, 'done');
  }

  private changeStatus(id: string, status: TaskStatus): void {
    this.store.dispatch(changeTaskStatus({
      id,
      status,
      changedAtIso: new Date().toISOString()
    }));
  }
}
```

Template đọc `tasks()`, `selected()`, `doneCount()` từ **selector Signals**, không cần tạo thêm writable `tasksLocal = signal([])` rồi dùng `effect` để chép Store sang local. Các method `reload/choose/markDone` là command handlers, chỉ dispatch action.

**Giới hạn minh họa:** `changeTaskStatus` hiện được reducer áp dụng **cục bộ** để dạy immutable update, chưa gửi PATCH lên backend. Nếu trạng thái công việc thực sự cần lưu server, cần command/Effect hoặc API service có chính sách optimistic update, rollback và ACK cụ thể; không tuyên bố “đã lưu trên server” chỉ vì Store thay đổi.

### 10.2. Còn `toSignal` và `toObservable`?

Khi Store đã có `selectSignal`, thường không cần:

```ts
// KHÔNG CẦN THIẾT CHO CÙNG MỘT SELECTOR:
const total$ = store.select(selectDoneCount);
const totalAsSignal = toSignal(total$, { initialValue: 0 });
```

`store.selectSignal(selectDoneCount)` là API đọc tiện lợi trong Angular. `toSignal` vẫn hữu ích khi nguồn là một Observable khác ngoài Store, ví dụ một service HTTP được scope theo component. `toObservable` dùng khi muốn chuyển **một Signal state** sang RxJS để kết hợp toán tử, nhưng **không được xem là event log cho từng lần `set`**.

Nếu cần xử lý **mỗi action** (analytics, command lưu dữ liệu), dùng action stream/NgRx Effect ở đúng scope. Đừng đếm thông báo selector để suy ra số lần action đã dispatch: nhiều action có thể cho **cùng state**, còn selector chỉ quan tâm dữ liệu dẫn xuất.

## 11. Những sai lầm ở action payload và cách sửa

### 11.1. Chứa `File` khi upload

Một component có thể nhận `File` từ input:

```ts
// KHÔNG NÊN dispatch raw File vào Store:
// store.dispatch(startUpload({ file }));

// Action plain data sau khi upload service giữ File:
interface UploadProgressActionData {
  readonly uploadId: string;
  readonly fileName: string;
  readonly percent: number;
  readonly status: 'queued' | 'uploading' | 'done' | 'error';
}
```

File bytes và object `File` thuộc **service sở hữu việc upload** hoặc một kho transient có key; Store chỉ theo dõi **upload ID, metadata và tiến độ** khi feature cần chia sẻ UI. Nếu upload phải tiếp tục sau khi view hủy, quyết định owner/tác vụ dựa trên nghiệp vụ; một File reference trong Store **không tự bảo đảm upload có thể khôi phục sau reload**.

### 11.2. Chứa `Set` cho selections

```ts
// KHÔNG NÊN làm state:
// selectedIds: new Set<string>()

interface SelectionState {
  readonly selectedIds: readonly string[];
}

function toggleSelected(
  selectedIds: readonly string[],
  id: string
): readonly string[] {
  return selectedIds.includes(id)
    ? selectedIds.filter(value => value !== id)
    : [...selectedIds, id];
}
```

Một mảng plain có thể serializable và reducer được viết bất biến. Nếu bài toán chọn rất nhiều ID, có thể dùng record `Record<string, true>` và selector dẫn xuất số lượng; tránh mutate `Set` cũ rồi mong selector phát giá trị mới.

### 11.3. Chứa `Date` từ API và chuyển nó vào action

```ts
import { Task } from './tasks.models';

// Adapter tại biên API:
interface ApiTask {
  readonly id: string;
  readonly title: string;
  readonly updated_at: string;
  readonly status: 'todo' | 'doing' | 'done';
}

function toStoreTask(api: ApiTask): Task {
  return {
    id: api.id,
    title: api.title,
    updatedAtIso: api.updated_at,
    status: api.status
  };
}
```

Hàm adapter ở đây là **mapping đơn giản** khi backend đã cam kết JSON shape hợp lệ. Trong thực tế nếu API không đáng tin hoặc có thay đổi schema, cần validation runtime và chính sách xử lý dữ liệu lỗi trước khi dispatch `loadTasksSuccess`. Đừng dùng `JSON.parse` hoặc ép kiểu TypeScript làm bằng chứng response đã đúng.

### 11.4. Action có `undefined` và số không hữu hạn

```ts
// KHÔNG NÊN cho payload persistence/replay:
const ambiguous = {
  type: '[Tasks Page] Example',
  previousId: undefined,
  cost: Number.NaN
};

// NÊN định nghĩa rõ hợp đồng:
const explicit = {
  type: '[Tasks Page] Example',
  previousId: null as string | null,
  costMinorUnits: 0
};
```

`JSON.stringify(ambiguous)` có thể **bỏ trường `previousId`** và chuyển `NaN` thành `null`. Hãy phân biệt dữ liệu **không có** bằng `null` nếu API cần giá trị tường minh, kiểm tra `Number.isFinite`/`Number.isSafeInteger` tại ranh giới nhập và không dùng một number tùy ý cho tiền lớn vượt miền an toàn.

### 11.5. Action chứa secret dù hoàn toàn serializable

Một `{ password: '...' }` hoặc `{ accessToken: '...' }` là plain object, **có thể serializable**, nhưng điều đó không khiến nó an toàn để xuất vào Store/DevTools. Chọn scope xử lý dữ liệu nhạy cảm ngắn nhất, không log raw payload; dùng service/API adapter phù hợp và chính sách bảo mật của ứng dụng.

## 12. Cập nhật entity bằng tham chiếu đúng: thay phần đổi, giữ phần còn lại

Khi reducer xử lý `changeTaskStatus({id:'task-1', ...})`:

```text
S0
 ├─ ids ────────────────> ['task-1', 'task-2'] ──────────┐
 └─ entities ───────────> E0                            │
                          ├─ task-1 ──> T1(todo)        │
                          └─ task-2 ──> T2(doing)       │

S1
 ├─ ids ─────────────────────────────────────────────────┘
 └─ entities ───────────> E1 (object mới)
                          ├─ task-1 ──> T1'(done) (mới)
                          └─ task-2 ──> T2(doing) (giữ)
```

Từ đó có thể viết các kỳ vọng test:

```ts
const next = tasksReducer(previous, changeTaskStatus({
  id: 'task-1',
  status: 'done',
  changedAtIso: '2026-12-16T10:20:00.000Z'
}));

expect(next).not.toBe(previous);
expect(next.ids).toBe(previous.ids);
expect(next.entities).not.toBe(previous.entities);
expect(next.entities['task-1'])
  .not.toBe(previous.entities['task-1']);
expect(next.entities['task-2'])
  .toBe(previous.entities['task-2']);
```

Ở đoạn minh họa trên, `previous` là một `TasksState` có chứa cả task-1/task-2, còn `tasksReducer` và `changeTaskStatus` là các export ở mục 6. Kết quả mong đợi: **chỉ những nhánh liên quan được copy**. Nếu dùng deep clone mọi entity sau mỗi action, selector trên mọi task có thể nhận tham chiếu mới không cần thiết và làm UI tính toán lại quá nhiều.

### 12.1. NgRx Entity là lựa chọn bổ sung, không phải điều kiện

Với nhiều entity, `@ngrx/entity` cung cấp adapter hỗ trợ thao tác thêm/sửa/xóa và normalized state dạng `ids/entities`. Ví dụ ở mục 6 tự xây dựng mô hình bằng `Object.fromEntries` và spread để người học thấy cơ chế immutable. Khi dùng Entity adapter, vẫn cần **action plain**, **state serializable**, **đúng ID key**, reducer thuần và xử lý lỗi/version đúng.

Việc dùng adapter không tự kiểm tra backend trả ID trùng, không tự giải quyết stale HTTP result, cũng không bảo đảm action không chứa `Date` hay `File`.

## 13. State cục bộ, Router, Forms và đối tượng runtime không nên dồn vào Store

Một ứng dụng Angular có nhiều mô hình state cùng tồn tại:

| Loại dữ liệu | Owner hợp lý | Điều không nên làm |
| --- | --- | --- |
| Tooltip/modal đang mở | `signal` trong component | Đưa mọi trạng thái hover vào Store nếu không có nhu cầu chia sẻ. |
| Bộ lọc cần Back/Forward | Router URL và `queryParamMap` | Giữ thêm writable filter độc lập rồi cố đồng bộ hai chiều. |
| Form input/touched/dirty/valid | `FormGroup` hoặc form API tương ứng | Dispatch nguyên `FormGroup` vào action. |
| Danh sách công việc toàn feature | Store hoặc domain service | Mutate entity trực tiếp từ component. |
| HTTP GET/load state | Effect/resource owner + Store read model | Để reducer gọi HTTP hoặc giữ `Subscription` trong Store. |
| File người dùng chọn | Upload service/view transient state | Dispatch File raw vào action/state. |
| Server revision đã xác nhận | Backend + plain ID/revision trong Store | Tin timestamp của client là server ACK. |
| Thao tác ghi bắt buộc xử lý | Command/Effect/service với ACK policy | Dùng `switchMap` latest-only cho mọi mutation. |

**Immutability và serializability không có nghĩa mọi state phải sống trong Store.** Chọn scope nhỏ nhất đủ dài, giảm dữ liệu cần quản lý và chỉ dispatch những sự kiện/ý định có ý nghĩa với feature.

### 13.1. Nếu component cần biến đổi object runtime

Ví dụ `Date` phục vụ định dạng:

```ts
function formatUpdatedAt(iso: string, locale = 'vi-VN'): string {
  const time = new Date(iso);
  return Number.isNaN(time.getTime())
    ? 'Không rõ thời điểm'
    : time.toLocaleString(locale);
}
```

Hàm chỉ **tính giá trị trình bày** từ string ISO; nó không đặt Date instance trở lại Store. Nếu format phụ thuộc locale/timezone, những giá trị đó cũng là input của phép dẫn xuất hoặc lấy từ context trình bày. Không gọi hàm có side effect trong selector.

### 13.2. Đừng dùng `effect` để sao chép Store sang một writable Signal

```ts
// KHÔNG NÊN làm hai nguồn sự thật cho cùng dữ liệu:
// const localTasks = signal<Task[]>([]);
// effect(() => localTasks.set(store.selectSignal(selectAllTasks)()));

// NÊN:
// readonly tasks = store.selectSignal(selectAllTasks);
```

Nếu một form cần **bản nháp chỉnh sửa khác với dữ liệu server**, local Signal hoặc FormGroup có thể là owner của draft. Nhưng phải gọi nó là **draft chưa commit**, có cơ chế save/cancel/reset và quy tắc conflict rõ; đó là thông tin độc lập hợp lệ, không phải một bản sao Store có quyền ghi tùy tiện.

## 14. Những ranh giới khác immutability/serializability không tự giải quyết

1. **Backend authorization:** action có `taskId='7'` và plain data vẫn phải được server xác thực quyền thao tác.
2. **Validations:** `TaskStatus` là TypeScript union, nhưng dữ liệu JSON runtime vẫn cần validate khi đi từ nguồn bên ngoài.
3. **Concurrency:** hai PATCH ghi một entity có thể commit đảo thứ tự; cần revision/ETag/optimistic concurrency.
4. **Replay và side effects:** Reducer có thể replay; một Effect gọi HTTP không nên bị xem như phép tính thuần có thể replay vô hạn mà không có chính sách idempotency.
5. **Cancellation:** `switchMap` giúp GET latest-only; hủy request ở client không đảm bảo backend rollback.
6. **Lifecycle:** Một Effect root có thể tiếp tục chạy sau khi component rời trang; một `toSignal` trong component được dọn cùng context. Chọn owner đúng.
7. **Sensitive data:** Plain data có thể bị log/DevTools ghi lại; phải hạn chế thông tin trong action và retention.
8. **Caching:** NgRx Store là state container, không tự biết TTL, query key, invalidation sau mutation hoặc phân vùng dữ liệu theo user/tenant.

Những yếu tố này phải được thiết kế **cùng** với data model. Một reducer immutable, action serializable nhưng ghi dữ liệu của user A vào state hiển thị cho user B vẫn là hệ thống sai.

## 15. Kiểm thử reducer: không sửa state/action cũ

Không chỉ kiểm tra “task cuối có status đúng”. Một test reducer tốt cần xác nhận:

- State trước không bị thay đổi.
- Action payload trước không bị thay đổi.
- Những nhánh **thay đổi** có tham chiếu mới.
- Những nhánh **không thay đổi** vẫn giữ tham chiếu khi hợp lý.
- Action không hợp lệ hoặc ID không tìm thấy không làm state thay đổi ngoài ý định.
- Tính toán không phụ thuộc đồng hồ hay dữ liệu ngoài reducer.

### 15.1. Test immutable update theo từng cấp

```ts
// tasks.reducer.spec.ts
import {
  changeTaskStatus, loadTasksSuccess,
  selectTask
} from './tasks.actions';
import {
  initialTasksState, tasksReducer
} from './tasks.reducer';
import { Task, TasksState } from './tasks.models';

const first: Task = {
  id: 'task-1',
  title: 'Viết bài',
  status: 'todo',
  updatedAtIso: '2026-12-16T08:00:00.000Z'
};
const second: Task = {
  id: 'task-2',
  title: 'Kiểm thử',
  status: 'doing',
  updatedAtIso: '2026-12-16T08:05:00.000Z'
};

const previous: TasksState = {
  ids: [first.id, second.id],
  entities: { [first.id]: first, [second.id]: second },
  selectedId: first.id,
  load: { status: 'success' }
};

describe('tasksReducer: immutability', () => {
  it('thay task được cập nhật mà không mutate input state', () => {
    const oldSnapshot = JSON.stringify(previous);

    const action = changeTaskStatus({
      id: 'task-1',
      status: 'done',
      changedAtIso: '2026-12-16T09:00:00.000Z'
    });
    const actionSnapshot = JSON.stringify(action);

    const next = tasksReducer(previous, action);

    expect(next).not.toBe(previous);
    expect(next.entities).not.toBe(previous.entities);
    expect(next.entities['task-1'])
      .not.toBe(previous.entities['task-1']);
    expect(next.entities['task-1'].status).toBe('done');

    // Không đổi thì tiếp tục dùng chung tham chiếu.
    expect(next.ids).toBe(previous.ids);
    expect(next.entities['task-2'])
      .toBe(previous.entities['task-2']);
    expect(next.load).toBe(previous.load);

    expect(previous.entities['task-1'].status).toBe('todo');
    expect(JSON.stringify(previous)).toBe(oldSnapshot);
    expect(JSON.stringify(action)).toBe(actionSnapshot);
  });

  it('ID không tìm thấy không thay đổi state', () => {
    const next = tasksReducer(previous, changeTaskStatus({
      id: 'unknown',
      status: 'done',
      changedAtIso: '2026-12-16T09:00:00.000Z'
    }));

    expect(next).toBe(previous);
  });

  it('đổi selection chỉ thay selectedId', () => {
    const next = tasksReducer(
      previous, selectTask({ id: 'task-2' })
    );

    expect(next).not.toBe(previous);
    expect(next.selectedId).toBe('task-2');
    expect(next.entities).toBe(previous.entities);
    expect(next.ids).toBe(previous.ids);
    expect(previous.selectedId).toBe('task-1');
  });

  it('load success tạo copy từ action tasks, không mutate payload', () => {
    const tasks: readonly Task[] = [second, first];
    const action = loadTasksSuccess({ tasks });
    const before = JSON.stringify(action);

    const next = tasksReducer(initialTasksState, action);

    expect(next.ids).toEqual(['task-2', 'task-1']);
    expect(next.entities['task-1']).toEqual(first);
    expect(next.entities['task-1']).not.toBe(first);
    expect(JSON.stringify(action)).toBe(before);
    expect(next.load.status).toBe('success');
  });
});
```

Test trên kiểm tra **hai chiều**: nội dung và reference identity. Nếu reducer mutate `previous.entities['task-1']` rồi trả state mới ở cấp root, test kiểm tra tham chiếu và snapshot cũ có thể phát hiện lỗi; một test chỉ nhìn `next.entities['task-1'].status` sẽ không đủ.

**Lưu ý:** `JSON.stringify` ở đây dùng để so sánh **trên dữ liệu test đã biết là plain JSON**. Nó không phải công cụ kiểm tra serializability tổng quát cho mọi object; ví dụ `Date` sẽ biến thành string, `Map` có thể biến thành `{}` và thông tin sẽ mất.

### 15.2. Thử frozen input để tăng khả năng phát hiện mutation

```ts
// Đoạn kiểm thử bổ sung trong Jasmine.
const task = Object.freeze({
  id: 'task-1',
  title: 'Viết bài',
  status: 'todo' as const,
  updatedAtIso: '2026-12-16T08:00:00.000Z'
});

const entities = Object.freeze({ 'task-1': task });
const ids = Object.freeze(['task-1']);

const frozenState: TasksState = Object.freeze({
  ids,
  entities,
  selectedId: 'task-1',
  load: Object.freeze({ status: 'success' as const })
});

const result = tasksReducer(frozenState, changeTaskStatus({
  id: 'task-1',
  status: 'done',
  changedAtIso: '2026-12-16T09:00:00.000Z'
}));

expect(frozenState.entities['task-1'].status).toBe('todo');
expect(result.entities['task-1'].status).toBe('done');
```

`Object.freeze` trên object **chỉ là shallow freeze**, nhưng ví dụ đã freeze các cấp được dùng cho bài test. Một helper deep-freeze có thể làm rộng phạm vi test; không nên viết custom freeze/clone phức tạp rồi coi nó là bằng chứng thay cho type safety và runtime checks.

### 15.3. Test action thực sự gồm dữ liệu thuần

```ts
import {
  changeTaskStatus, loadTasksSuccess
} from './tasks.actions';

it('action có thể round-trip qua JSON mà giữ cùng payload', () => {
  const action = changeTaskStatus({
    id: 'task-1',
    status: 'done',
    changedAtIso: '2026-12-16T10:20:00.000Z'
  });
  const decoded = JSON.parse(JSON.stringify(action));

  expect(decoded).toEqual(action);
  expect(typeof decoded.changedAtIso).toBe('string');
});
```

Test round-trip JSON hữu ích đối với **hợp đồng plain đã thiết kế**, nhưng không thay `strictActionSerializability`. Một object lạ vẫn có thể round-trip ra dữ liệu **bị mất thuộc tính** mà phép kiểm tra không nhận ra nếu test không so sánh đúng.

### 15.4. Test reducer như một hàm xác định

```ts
import { tasksReducer } from './tasks.reducer';
import { changeTaskStatus } from './tasks.actions';

it('cùng state và action cho cùng kết quả', () => {
  const action = changeTaskStatus({
    id: 'task-1',
    status: 'done',
    changedAtIso: '2026-12-16T10:20:00.000Z'
  });

  const firstResult = tasksReducer(previous, action);
  const secondResult = tasksReducer(previous, action);

  expect(firstResult).toEqual(secondResult);
  expect(previous.entities['task-1'].status).toBe('todo');
});
```

Nếu reducer tự tạo timestamp hoặc random ID trong callback, test tương tự có thể thất bại. Cùng state/action cho cùng kết quả là đặc tính cốt lõi để debug và replay state một cách đáng tin.

## 16. Kiểm thử Effects và HTTP: dữ liệu kết quả phải plain

Bộ test tích hợp sau dùng **Store thật trong TestBed** cùng `HttpTestingController` để chứng minh Effect GET tạo action kết quả, reducer lưu dữ liệu và một GET mới có thể hủy request cũ.

### 16.1. Setup Store + Effects + HttpTestingController

```ts
// tasks.effects.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { provideStore, Store } from '@ngrx/store';
import { provideEffects } from '@ngrx/effects';
import {
  loadTasks, loadTasksFailure
} from './tasks.actions';
import { TasksEffects } from './tasks.effects';
import { tasksReducer } from './tasks.reducer';
import {
  selectAllTasks, selectTasksLoad
} from './tasks.selectors';
import { Task, TaskLoadState } from './tasks.models';

describe('TasksEffects + Store', () => {
  let store: Store;
  let http: HttpTestingController;

  const response: readonly Task[] = [{
    id: 'task-1',
    title: 'Viết bài',
    status: 'todo',
    updatedAtIso: '2026-12-16T08:00:00.000Z'
  }];

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideStore({ tasks: tasksReducer }),
        provideEffects(TasksEffects),
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    store = TestBed.inject(Store);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('GET thành công → action result → Store state', () => {
    let seen: readonly Task[] = [];
    const subscription = store.select(selectAllTasks)
      .subscribe(tasks => seen = tasks);

    store.dispatch(loadTasks());
    const request = http.expectOne('/api/tasks');
    expect(request.request.method).toBe('GET');
    request.flush(response);

    expect(seen).toEqual(response);
    expect(seen[0]).not.toBe(response[0]);
    subscription.unsubscribe();
  });

  it('GET mới hủy GET cũ trong Effect latest-only', () => {
    store.dispatch(loadTasks());
    const oldGet = http.expectOne('/api/tasks');

    store.dispatch(loadTasks());
    expect(oldGet.cancelled).toBeTrue();

    const newGet = http.expectOne('/api/tasks');
    newGet.flush(response);

    let seen: readonly Task[] = [];
    const subscription = store.select(selectAllTasks)
      .subscribe(value => seen = value);
    expect(seen[0].id).toBe('task-1');
    subscription.unsubscribe();
  });

  it('HTTP lỗi tạo load state thuần; có thể thử lại', () => {
    let load: TaskLoadState = { status: 'idle' };
    const subscription = store.select(selectTasksLoad)
      .subscribe(value => load = value);

    store.dispatch(loadTasks());
    http.expectOne('/api/tasks').flush('Hệ thống lỗi', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(load).toEqual({
      status: 'error',
      message: 'Không thể tải danh sách công việc'
    });
    expect(JSON.parse(JSON.stringify(load))).toEqual(load);

    store.dispatch(loadTasks());
    http.expectOne('/api/tasks').flush(response);
    expect(load.status).toBe('success');
    subscription.unsubscribe();
  });
});
```

Test thứ hai kiểm tra `oldGet.cancelled` ở **client**; không tiếp tục `flush` một `TestRequest` đã hủy. Test thứ ba xác nhận lỗi HTTP chuyển thành **string message** trong state, không để nguyên `HttpErrorResponse`. Nếu cần kiểm tra chính action `loadTasksFailure` thay vì chỉ state cuối, có thể dùng marble test với mock `Actions` và spy các action Effect phát ra.

**Đối với runtime checks:** khi muốn bảo đảm chúng được thực thi trong test, hãy cấu hình runtime checks tường minh như mục 8 trong TestBed. Không dựa vào giả định runtime environment luôn bật cùng default ở mọi phiên bản NgRx.

## 17. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Selector không cập nhật sau reducer. | Mutate object/mảng rồi trả cùng tham chiếu. | Copy trên đường dẫn bị sửa, không `push/splice/sort` state cũ. |
| DevTools time-travel hiển thị snapshot cũ bị đổi. | Reducer hoặc Effect khác sửa reference state/action cũ. | Immutable reducer và runtime checks. |
| Runtime check báo state không serializable. | Store chứa `Date`/`Map`/`Set`/`Observable`/`File`. | Chuyển thành plain data hoặc đưa object runtime ra service. |
| Runtime check báo action không serializable. | Dispatch `Error`, `HttpErrorResponse`, FormGroup hoặc class instance. | Mapping payload sang code/message/ID/plain DTO. |
| `JSON.stringify` không lỗi nhưng Map mất entries. | JSON không tự biểu diễn Map entries. | Entity dictionary + ID arrays. |
| `Date.getTime()` lỗi sau rehydrate. | Date thành ISO string khi JSON parse. | Lưu ISO/epoch ngay từ đầu; parse tại nơi sử dụng. |
| Count/total trong Store lệch dữ liệu nguồn. | Lưu derived value như writable field riêng. | Selector `createSelector` hoặc `computed`. |
| Chọn task vẫn hiện title cũ sau load. | Lưu cả selected ID và selected object writable. | Chỉ lưu ID, selector tra entity hiện hành. |
| Reducer trả kết quả khác nhau khi replay. | Gọi `Date.now/Math.random` hoặc đọc trạng thái ngoài. | Tạo giá trị tại ranh giới action/Effect, payload thuần. |
| Gửi GET mới nhưng dữ liệu cũ ghi đè. | Effect thiếu cancel/key guard, kết quả đến muộn. | `switchMap` latest-only, request key/version. |
| POST bị bỏ khi action mới đến. | Dùng `switchMap` cho command phải xử lý đủ. | Đặt chính sách `concatMap`/queue/ACK/idempotency. |
| Upload không khôi phục được sau reload. | Lưu `File` hoặc `Subscription` trong Store. | Upload owner riêng, persistent protocol nếu cần. |
| Nhiều component giữ các bản sao khác nhau. | Store và writable Signal cùng được phép sửa domain state. | Một nguồn sự thật, component đọc selector Signal. |
| Logout vẫn còn dữ liệu của user cũ. | Không clear Store/cache theo phiên. | Reset action, scope key user/tenant, hủy watcher cũ. |
| Runtime checks tốn chi phí lớn. | Store giữ blob/object khổng lồ hoặc action quá nặng. | Giảm payload, phân scope, đo hiệu năng trước khi đổi policy. |
| Action thuần nhưng lộ thông tin nhạy cảm. | Dispatch secret/password vào Store/DevTools. | Không dispatch secrets, sanitize logs và hạn chế DevTools. |
| Store đã load nhưng dữ liệu không hợp lệ. | TypeScript generic không validate runtime JSON. | Validate DTO/schema ở API boundary, backend xác thực. |

## 18. Bài tập thực hành

### Bài 1 — Hai tính chất khác nhau

Một reducer dùng `state.items.push(item)` rồi trả `{...state}`. Dữ liệu trong `items` toàn strings và numbers. State/action có serializable không? Reducer có immutable không? Vì sao việc spread cấp root không tự sửa lỗi?

### Bài 2 — Chuyển `Date` thành dữ liệu Store phù hợp

Một action `taskCreated({ id, createdAt: new Date() })` được dispatch. Hãy chuyển payload sang kiểu plain, nêu format ISO và cách đọc lại thời điểm để hiển thị. Vì sao `new Date()` không nên tạo **trong reducer**?

### Bài 3 — Cập nhật object lồng nhau

State có `user.preferences.theme = 'light'`. Viết reducer tạo state mới với `theme='dark'`, giữ nguyên state cũ và các nhánh không đổi. Nếu chỉ gọi `const next = {...state}; next.user.preferences.theme='dark'` thì sai ở đâu?

### Bài 4 — Chọn action payload cho HTTP lỗi

`HttpClient.get` trả lỗi có `HttpErrorResponse`. Một Effect muốn dispatch failure. Bạn sẽ dispatch `{error}` nguyên object hay `{status, code, message}`? Hãy viết action creator typed và mô tả những trường cần bỏ để tránh lộ thông tin.

### Bài 5 — `Map`, `Set` và normalized entities

Một feature đang lưu `tasksMap = new Map<string, Task>()` và `selectedIds = new Set<string>()`. Hãy chuyển sang `entities: Record<string, Task>` và `selectedIds: string[]`, rồi viết một update immutable cho task ID `'7'` và một toggle selection.

### Bài 6 — Selector và identity

State lưu `ids/entities`, `selectedId` và thêm writable `selectedTask`. Hãy bỏ nguồn selectedTask thứ hai và tạo `selectSelectedTask` từ ID + entities. Giải thích chuyện gì xảy ra khi API cập nhật task đang chọn.

### Bài 7 — Test reducer

Cho state có task A/B; dispatch `changeTaskStatus(A,'done')`. Hãy viết các assertion về:

- Nội dung task A sau action;
- Task A ở state trước còn nguyên;
- `next.entities !== previous.entities`;
- Tham chiếu task B được giữ;
- Action payload không đổi.

### Bài 8 — Cấu hình runtime checks

Hãy nêu bốn runtime checks liên quan **state/action** và **immutability/serializability**. Runtime checks có tự phát hiện trạng thái `quantity=-10` hay request HTTP ghi vào user sai không? Tại sao không nên tắt check chỉ để “sửa” một object Date không serializable?

### Bài 9 — Reducer thuần

Một reducer tạo `id = Math.random()` và `createdAt = Date.now()` khi nhận `addTask({ title })`. Vì sao replay cùng action có thể khác kết quả? Chuyển bước tạo ID/thời điểm sang command handler hoặc Effect và thiết kế payload mới.

### Bài 10 — Action mỗi lần khác selector snapshot

Người dùng dispatch hai action `changeTaskStatus` liên tiếp nhưng status cuối vẫn là `done`. Một consumer `selectDoneCount` có được bảo đảm phát hai thông báo không? Nếu audit cần ghi cả hai thao tác, nên theo dõi ở đâu?

### Bài 11 — GET mới, POST cũ

Hai action `loadTasks` liên tiếp có thể dùng `switchMap` để GET latest-only. Nhưng hai action `saveTask` liên tiếp đều là command cần backend xác nhận. Vì sao không tự động dùng cùng `switchMap`? Hãy chọn chính sách flattening và nêu thêm giới hạn của queue trong bộ nhớ.

### Bài 12 — Upload file và DevTools

Người dùng chọn `File` 20 MB. Một component muốn dispatch `uploadRequested({ file })` và lưu file vào Store để “khôi phục” sau reload. Nêu ít nhất bốn vấn đề và đề xuất Store chỉ giữ những trường nào.

### Bài 13 — Kiểm thử Effect HTTP

Với `TasksEffects`, hãy viết test dùng `HttpTestingController`:

1. Dispatch `loadTasks`, bắt GET đầu tiên.
2. Dispatch `loadTasks` lần nữa khi GET trước chưa flush.
3. Xác nhận GET cũ `cancelled === true`.
4. Flush GET mới và kiểm tra selector trả dữ liệu.
5. Cho GET lỗi 503, kiểm tra failure state là plain data và lần load tiếp vẫn chạy.

### Bài 14 — Persistence và bảo mật

Store gồm filter công khai, task list theo user, token truy cập và upload progress. Bạn có nên persist toàn bộ Store sang localStorage không? Khi user A logout rồi B login, cần thay đổi gì? Chỉ ra dữ liệu serializable **nhưng không nên lưu**.

### Bài 15 — Serializability và round-trip JSON

So sánh:

```ts
const a = { type: 'X', values: new Map([['a', 1]]) };
const b = { type: 'X', values: { a: 1 } };
const c = { type: 'X', value: Number.NaN, optional: undefined };
```

Hãy dự đoán `JSON.stringify` có giữ nguyên thông tin của từng object không. Giải thích vì sao “stringify không throw” là một tiêu chí chưa đủ cho state/action contract.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. Mảng chỉ chứa primitive nên **có thể serializable**. Nhưng `push` sửa mảng thuộc state cũ, vi phạm **immutability**, dù sau đó copy root bằng spread. Dùng `items: [...state.items, item]`; reducer không sửa input.
2. Định nghĩa `taskCreated({ id: string, createdAtIso: string })` hoặc `createdAtEpochMs: number`. Tạo giá trị ở event/command boundary hoặc sau ACK tùy ý nghĩa nghiệp vụ; đọc ISO bằng `new Date(createdAtIso)` ở tầng hiển thị. Reducer không dùng đồng hồ để tránh replay cho kết quả khác.
3. Trả `{...state, user: {...state.user, preferences: {...state.user.preferences, theme:'dark'}}}`. Spread root không copy `user` hay `preferences`, nên chỉnh property trực tiếp vẫn sửa state cũ.
4. Dùng action `createAction('[Tasks API] Load Failure', props<{ status:number|null; code:string; message:string }>())`. Effect mapping `HttpErrorResponse` sang plain status/code/message, không dispatch Error, stack, request object, header nhạy cảm hoặc token.
5. Dùng `entities: { '7': task }`, `selectedIds: ['7']`. Sửa entity: `entities: {...state.entities, '7': {...state.entities['7'], status:'done'}}` khi task tồn tại. Toggle selected IDs bằng `filter` hoặc `[...ids,id]`, không mutate Map/Set.
6. Chỉ lưu `selectedId`; selector `createSelector(selectTasksState, state => state.selectedId === null ? null : state.entities[state.selectedId] ?? null)`. Khi entity được cập nhật bất biến, selected object mới được selector trả từ nguồn hiện hành.
7. Test `next.entities['A'].status === 'done'`, `previous.entities['A'].status === 'todo'`, `next.entities !== previous.entities`, `next.entities['A'] !== previous.entities['A']`, `next.entities['B'] === previous.entities['B']` và so sánh snapshot/action trước sau.
8. `strictStateImmutability`, `strictActionImmutability`, `strictStateSerializability`, `strictActionSerializability`. Chúng phát hiện nhóm lỗi cấu trúc chứ không xác thực quy tắc quantity, quyền backend hoặc ACK. Đổi Date thành ISO/epoch ở boundary thay vì tắt check.
9. `Math.random()` và `Date.now()` thay đổi giữa các lần chạy dù state/action giống nhau. Tạo ID và timestamp ngoài reducer, dispatch payload `{ id, title, createdAtIso }`; reducer chỉ dùng dữ liệu action.
10. **Không.** Selector biểu diễn trạng thái dẫn xuất, không là nhật ký mọi action. Hai action có thể tạo cùng giá trị hoặc một lần không làm state đổi. Audit quan sát từng **action/command** trong Effect hoặc tại ranh giới nghiệp vụ, và lưu bền vững nếu bắt buộc không mất.
11. `switchMap` hủy inner GET cũ để phục vụ latest-only. Với hai lệnh ghi đều cần xử lý, dùng `concatMap` nếu phải tuần tự hoặc `mergeMap` có giới hạn khi độc lập, cộng lỗi/retry/ACK phù hợp. Queue RxJS chỉ ở RAM, không sống qua reload/tab close; cần idempotency để retry an toàn.
12. File lớn không serializable, giữ RAM nặng, không khôi phục nguyên File chỉ từ Store, có thể lộ dữ liệu nếu log/DevTools, và vòng đời upload không rõ. Upload service sở hữu File/transmission; Store giữ `uploadId`, tên file an toàn để hiển thị, `percent`, `status` và lỗi đã chuẩn hóa.
13. Test như mục 16: `http.expectOne('/api/tasks')` sau mỗi dispatch; assert `oldGet.cancelled`, flush GET mới, đọc `selectAllTasks`. Sau 503, `selectTasksLoad` là `{status:'error',message:'...'}`, rồi load lại được.
14. Không persist toàn Store. Filter có thể lưu nếu không nhạy cảm; task list theo user cần chính sách cache/TTL/permission; token bí mật không được persist tùy tiện; upload progress có thể hết hiệu lực sau reload. Logout cần clear state/cache theo user A, cắt watchers cũ và phân vùng dữ liệu phiên B. **Có thể serializable nhưng vẫn không an toàn để lưu**.
15. `a` có `Map` nên có thể stringify thành `{"type":"X","values":{}}` và mất entry; `b` giữ cấu trúc plain `values.a===1`; `c` có thể stringify thành `{"type":"X","value":null}`, làm mất ý nghĩa `NaN` và bỏ `optional`. Vì vậy cần type/validation và kiểm tra round-trip đúng dữ liệu, không chỉ kiểm tra hàm stringify chạy được.

</details>

## 19. Case tổng hợp: review một pull request NgRx

Giả sử bạn nhận đoạn code sau trong một tính năng công việc:

```ts
// Code cần review: minh họa các lỗi cùng xuất hiện.
on(updateTaskFromApi, (state, { task, error }) => {
  state.tasks.push(task);
  state.lastUpdated = new Date();
  state.error = error; // Có thể là HttpErrorResponse.
  state.doneCount = state.tasks.filter(
    task => task.status === 'done'
  ).length;
  return state;
});
```

Hãy phân tích từng ranh giới:

| Dòng/ý tưởng | Vấn đề | Thay thế |
| --- | --- | --- |
| `state.tasks.push(task)` | Mutate array state cũ. | `tasks: [...state.tasks, sanitizedTask]`, hoặc upsert immutable theo ID. |
| `state.lastUpdated = new Date()` | Mutate root, Date object và reducer không thuần. | Thời điểm ISO được tạo ngoài reducer hoặc lấy từ ACK server. |
| `state.error = error` | Có thể đưa Error/HttpErrorResponse runtime vào Store. | Action failure mang `{status,code,message}` plain. |
| `state.doneCount = ...` | Lưu một giá trị có thể suy ra; dễ sai ở các action khác. | `selectDoneCount` từ tasks/entities. |
| `return state` | Giữ nguyên root reference dù nội dung đã bị mutate. | Trả state mới và thay những nhánh bị sửa. |

Một phương án sửa *đường success* ở mức ý tưởng:

```ts
// Fragment nằm bên trong createReducer(...).
on(updateTaskFromApiSuccess, (state, { task, receivedAtIso }) => ({
  ...state,
  // Fragment giả định state có tasks: readonly Task[].
  tasks: state.tasks.some(old => old.id === task.id)
    ? state.tasks.map(old =>
        old.id === task.id ? { ...task } : old
      )
    : [...state.tasks, { ...task }],
  lastUpdatedIso: receivedAtIso,
  error: null
}));
```

Trong fragment này, `updateTaskFromApiSuccess` là một action creator **đã định nghĩa ở feature** với plain payload `{task: Task, receivedAtIso: string}`; `state` thuộc model khác ví dụ normalized `TasksState` ở mục 6, để cho thấy cách chuyển một reducer dùng array sang immutable update. Với code production, ưu tiên **một model đã định nghĩa nhất quán** cho feature, không kết hợp tùy tiện hai kiểu state. `doneCount` vẫn được suy ra ở selector.

### 19.1. Đánh giá đủ năm tiêu chí

Khi review, một reducer đạt yêu cầu nếu:

1. **Input bất biến:** không chỉnh state/action cũ.
2. **Output rõ ràng:** trả object/mảng mới ở những nhánh cần thay, giữ nhánh không đổi.
3. **Payload thuần:** action và state dùng dữ liệu serializable có shape/đơn vị rõ.
4. **Hàm xác định:** không có I/O, đồng hồ, random, mutation global hoặc dependency ẩn.
5. **Bất biến nghiệp vụ:** validation, scope, permission và concurrency được xử lý ở đúng tầng, có test tương ứng.

Đây là tiêu chí thực tế tốt hơn việc chỉ thấy một lệnh `return {...state}` rồi kết luận reducer đã “immutable”.

## 20. Checklist thực hành trước khi đưa dữ liệu vào NgRx Store

1. **Nguồn sự thật:** State này thực sự dùng chung theo feature/app hay chỉ là Signal cục bộ của một widget?
2. **Kiểu dữ liệu:** Field có phải plain object/array/primitive không? Có `Date`, `Map`, `Set`, `File`, `Error`, `Observable`, callback hoặc DOM reference nào lọt vào không?
3. **Giá trị JSON:** Có `undefined`, `NaN`, `Infinity`, `BigInt`, dữ liệu vòng tham chiếu hoặc số tiền vượt miền an toàn không?
4. **Quyền sở hữu:** Action payload và state cũ có được coi là **chỉ đọc**? Có `push/splice/sort` hoặc sửa object con tại chỗ không?
5. **Immutable update:** Đã tạo bản sao ở mọi cấp bị thay đổi và giữ nhánh không đổi chưa?
6. **Reducer thuần:** Có đọc thời gian hiện tại, random, browser storage, HTTP hoặc trạng thái global không? Những dữ liệu đó đã được đưa vào action ở boundary đúng chưa?
7. **Derived values:** Tổng số lượng, doneCount, selectedTask, isEmpty, canSubmit có thể là selector/`computed` không?
8. **Runtime checks:** Cấu hình kiểm tra state/action và hành vi môi trường dev/test đã rõ chưa? Có che lỗi bằng cách tắt check không?
9. **HTTP/Effects:** DTO đã được kiểm tra runtime, lỗi đã chuyển thành plain action, GET cancellation và POST/PATCH policy đã đúng chưa?
10. **Lifecycle:** Subscription thuộc component, Effect hay root service? Rời view/logout/đổi tenant có dừng những consumer cũ không?
11. **Bảo mật và persistence:** Action/state có dữ liệu nhạy cảm mà DevTools/log/storage không nên giữ không? Có schema version và reset theo user/tenant chưa?
12. **Tests:** Có kiểm tra reference identity, snapshot state/action cũ, payload JSON round-trip, effect HTTP và request lỗi thời không?

## 21. Tổng kết

**Immutability** yêu cầu reducer không sửa state/action cũ mà tạo **những nhánh mới đúng chỗ**; **serializability** yêu cầu state/action mang **dữ liệu có cấu trúc thuần và có thể ghi lại/khôi phục một cách ổn định**. Hai tính chất này hỗ trợ NgRx selector memoization, giao diện Angular đọc state bằng Signals, kiểm thử reducer như hàm thuần và việc quan sát action/state một cách đáng tin.

Trong một ứng dụng Angular có Signals, RxJS và NgRx, hãy dùng **Store cho dữ liệu phù hợp phạm vi**, **selector/`selectSignal` để suy ra read model**, và **Effects/service để sở hữu I/O**. Khi xử lý dữ liệu từ HTTP, chuyển `Date`/`Error`/DTO runtime về plain payload có kiểm tra; khi thay đổi state, tránh mutation, giữ đúng reference identity và không lưu dư giá trị dẫn xuất. Cuối cùng, dùng runtime checks và các test về **immutability, serializability, cancellation và chuyển đổi trạng thái** để lỗi được phát hiện ngay tại ranh giới thay vì xuất hiện âm thầm ở UI.
