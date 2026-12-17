# Unit test reducer với state trước, action và state sau

Một reducer của NgRx có thể được kiểm thử như một **hàm thuần**: nhận **state trước** và **action**, trả về **state sau**. Không cần khởi động ứng dụng Angular, không cần dispatch qua `Store` thật, không cần mock HTTP, và không phải chờ một Observable hay Signal phát giá trị. Chính sự đơn giản này làm reducer unit test trở thành nơi đáng tin cậy để bảo vệ quy tắc chuyển đổi trạng thái của ứng dụng.

Ví dụ: danh sách công việc có hai bản ghi. Người dùng chọn công việc `t1` rồi xóa nó. Reducer không chỉ phải loại `t1` khỏi danh sách; nó còn phải bỏ lựa chọn `selectedId='t1'`, giữ nguyên `t2` và **không sửa trực tiếp state cũ**. Một test chỉ kiểm tra rằng danh sách sau xóa có một phần tử sẽ bỏ sót nhiều lỗi.

Trong chương **Kiểm thử NgRx** thuộc module **ANGULAR_REACTIVE_PROGRAMMING**, ta áp dụng mô hình kiểm thử này cho state dùng chung với Angular Signals, RxJS và NgRx: action đồng bộ, kết quả HTTP bất đồng bộ, lỗi mạng, yêu cầu cũ bị thay thế và thao tác ghi theo từng ID. Tuy nhiên, **trọng tâm của bài là unit test reducer**, không phải test `Effects`, `Selectors` hay component; những ranh giới đó sẽ được phân biệt rõ.

Bài dùng một ví dụ xuyên suốt: **Task Board** với danh sách công việc, bộ lọc, lựa chọn, tiến trình tải và tiến trình đổi tên. Mã minh họa được chia thành model, actions, reducer và spec để người học có thể tự dựng bài kiểm thử, rồi mở rộng bằng các ca lỗi và dữ liệu biên.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích chính xác hợp đồng `nextState = reducer(previousState, action)`.
2. Viết test đơn giản bằng Jasmine với `createReducer` và action creators của `createActionGroup`.
3. Xác minh state khởi tạo khi input state là `undefined`.
4. Xác minh unknown action không làm thay đổi reference state.
5. Phân biệt so sánh **giá trị** (`toEqual`) và **tham chiếu** (`toBe`, `not.toBe`).
6. Kiểm tra action payload được áp dụng đúng cho từng field.
7. Kiểm tra reducer không mutate object/array cũ khi add, update, remove.
8. Kiểm tra structural sharing: nhánh không đổi giữ reference, nhánh đổi tạo reference mới.
9. Kiểm tra no-op: action không hợp lệ hoặc không có ý nghĩa trả nguyên state.
10. Kiểm tra state có nhiều field liên quan được cập nhật nhất quán trong một transition.
11. Phân biệt `idle`, `loading`, `ready`, `error` và thành công với danh sách rỗng.
12. Dùng `requestId` để loại kết quả GET đến muộn.
13. Dùng `operationId` để loại outcome của lượt đổi tên cũ.
14. Kiểm tra lỗi HTTP được thể hiện thành action/result state, không biến mất thành danh sách rỗng.
15. Đưa thời điểm, ID hoặc kết quả không thuần vào **action payload** thay vì gọi `Date.now`/`Math.random` trong reducer.
16. Kiểm tra action ghi thành công không tự làm “hồi sinh” entity đã xóa.
17. Xây test fixtures độc lập và bảng given–when–then theo nhiều chuỗi thao tác.
18. Phân biệt những gì reducer test **có thể** và **không thể** chứng minh về RxJS cancellation, HTTP và Angular rendering.

## 1. Reducer là hàm chuyển trạng thái, không phải nơi gọi API

Dạng tổng quát:

~~~ts
type Reducer<State, Action> = (
  previousState: State | undefined,
  action: Action,
) => State;
~~~

Một reducer NgRx là một hàm đồng bộ dựa trên state và action. Nếu state/action giống nhau, kết quả phải có ý nghĩa nhất quán, không phụ thuộc vào đồng hồ hay lời gọi HTTP.

~~~mermaid
flowchart LR
  A["State trước (S₀)"] --> R["Reducer thuần"]
  B["Action (A)"] --> R
  R --> C["State sau (S₁)"]
  C --> D["Selector / Store.selectSignal / UI"]
~~~

Ví dụ tối thiểu:

~~~ts
interface CounterState {
  readonly count: number;
}

type CounterAction =
  | { type: 'increment' }
  | { type: 'reset' };

function counterReducer(
  state: CounterState,
  action: CounterAction,
): CounterState {
  switch (action.type) {
    case 'increment':
      return { ...state, count: state.count + 1 };

    case 'reset':
      return { ...state, count: 0 };
  }
}
~~~

Test cơ bản:

~~~ts
it('increment làm count tăng một đơn vị', () => {
  const previous = { count: 2 };

  const next = counterReducer(
    previous,
    { type: 'increment' },
  );

  expect(next).toEqual({ count: 3 });
  expect(previous).toEqual({ count: 2 });
});
~~~

Với NgRx hiện đại, phần lớn ứng dụng dùng `createActionGroup`, `createReducer` và `on` thay vì một switch thủ công. Nhưng hình thức unit test **không đổi**: truyền state và action, kiểm tra state sau.

### 1.1. Ba đầu vào/thông tin quan trọng trong test

~~~text
Given:
  previousState được dựng cố định.

When:
  action creator tạo đúng event/payload.
  reducer(previousState, action) được gọi trực tiếp.

Then:
  nextState có giá trị dự kiến.
  previousState không bị mutate.
  các reference đổi/không đổi theo quy tắc.
~~~

### 1.2. Reducer unit test không cần `Store.dispatch`

~~~ts
// Reducer unit test:
const next = tasksReducer(previous, TaskActions.taskToggled({
  id: 't1',
}));
~~~

Khác với integration test:

~~~ts
// Store integration test (không cần cho câu hỏi thuần reducer):
store.dispatch(TaskActions.taskToggled({ id: 't1' }));
~~~

Test qua Store có thể hữu ích khi kiểm tra DI/selectors/feature registration, nhưng nó bổ sung nhiều thành phần vào một phép kiểm thử vốn là **hàm thuần**. Bài này ưu tiên gọi reducer trực tiếp.

### 1.3. Effect và reducer có trách nhiệm khác nhau

- **Effects**: nhận action, thực hiện HTTP/RxJS/timer, dispatch action outcome.
- **Reducer**: nhận action đã có kết quả/payload, chuyển state đồng bộ.
- **Selectors/Signals**: đọc state, tính dữ liệu dẫn xuất.
- **Component**: nhận sự kiện user, dispatch và hiển thị.

Reducer test có thể chứng minh “`loadSucceeded(requestId=2)` được áp dụng”, nhưng không tự chứng minh `switchMap` đã thật sự unsubscribe HTTP request cũ.

## 2. Những tính chất reducer unit test cần bảo vệ

| Tính chất | Ví dụ điều cần assert |
| --- | --- |
| Khởi tạo | `reducer(undefined, {type:'@@INIT'})` trả initial state |
| Deterministic | State + action cố định → expected value cố định |
| Immutability | State cũ vẫn nguyên, object mới ở đường dẫn thay đổi |
| Structural sharing | Item/field không thay vẫn cùng reference |
| No-op | Unknown action, ID không có, value không đổi → trả nguyên state |
| Business invariant | Không có ID trùng, selected ID phải tồn tại |
| Correlation | Response requestId cũ bị bỏ |
| Error state | Error riêng biệt với ready rỗng |
| Race protection | Operation ID cũ không ghi vào state hiện tại |
| Reset | Quay về đầy đủ state khởi tạo, không giữ metadata cũ |
| Input boundary | Reducer nhận payload đã định nghĩa; không gọi network |
| Chuyển trạng thái | Lần lượt loading → ready/error đúng event |

### 2.1. “Kết quả đúng” chưa đủ

Một implementation sai có thể sửa trực tiếp state cũ rồi trả lại chính reference đó:

~~~ts
// Sai:
function badReducer(
  state: { tasks: { id: string; done: boolean }[] },
): typeof state {
  state.tasks[0].done = true;
  return state;
}
~~~

Test chỉ kiểm tra `next.tasks[0].done===true` vẫn pass. Nhưng state trước đã bị sửa, có thể làm memoized selectors và Signals không nhận được reference mới. Test cần giữ snapshot và kiểm tra tính bất biến.

### 2.2. Không có nghĩa “luôn phải clone”

Khi action không có ý nghĩa — ví dụ chọn lại ID đang chọn — reducer có thể trả **chính state cũ**. Đó là tối ưu hợp lệ và thường là một phần hợp đồng để tránh phát cập nhật không cần thiết.

### 2.3. State trước là dữ kiện, không phải thứ phải sửa

Trong bài, `previousState` được xem là bất biến. Không viết test mutate state trước **sau khi** đã truyền vào reducer rồi so kết quả; nếu muốn chuẩn bị fixture, hãy tạo object mới hoặc dùng helper.

## 3. Thiết kế dữ liệu ví dụ: Task Board

Ta chọn một danh sách ngắn nhưng có đủ trường để kiểm thử update lồng nhau và bất đồng bộ.

~~~ts
// task.models.ts
export type Priority = 'low' | 'normal' | 'high';

export interface TaskItem {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly priority: Priority;
  readonly tags: readonly string[];
}

export interface TaskFilter {
  readonly term: string;
  readonly showDone: boolean;
}

export type TaskLoadState =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly fetchedAt: number;
    }
  | {
      readonly kind: 'error';
      readonly message: string;
    };

export type RenameStatus =
  | {
      readonly kind: 'saving';
      readonly operationId: number;
      readonly submittedTitle: string;
    }
  | {
      readonly kind: 'error';
      readonly message: string;
    };

export interface TasksState {
  readonly tasks: readonly TaskItem[];
  readonly selectedId: string | null;
  readonly filter: TaskFilter;
  readonly load: TaskLoadState;
  readonly renames: Readonly<Record<string, RenameStatus>>;
}

export function makeInitialTasksState(): TasksState {
  return {
    tasks: [],
    selectedId: null,
    filter: {
      term: '',
      showDone: false,
    },
    load: { kind: 'idle' },
    renames: {},
  };
}

export const initialTasksState: TasksState =
  makeInitialTasksState();
~~~

### 3.1. Vì sao state chứa `readonly`?

Mục tiêu là **phòng tránh mutation** trong reducer và giảm rủi ro sửa state gốc. `readonly TaskItem[]` khiến `push/splice/sort` trực tiếp trên field state không hợp lệ về kiểu. Tuy nhiên TypeScript không tự deep-freeze runtime object: test immutability vẫn cần thiết.

### 3.2. Vì sao có hàm factory initial state?

`makeInitialTasksState()` tạo mảng/object mới cho mỗi fixture cần snapshot. Nếu một test hoặc code sai vô tình mutate object dùng chung, có thể làm bẩn test khác. Reducer có thể dùng initial constant (coi bất biến), còn các test cần state riêng nên gọi factory.

### 3.3. `TaskLoadState` không dùng một boolean

GET có thể chưa chạy, pending, thành công rỗng hoặc lỗi. Một boolean `loading` không thể nói liệu `tasks=[]` là chưa tải hay đã tải thành công. Discriminated union còn cho phép test “response cũ khi đang loading lượt mới” rõ ràng.

### 3.4. Metadata đổi tên theo ID

`renames['t1']` và `renames['t2']` độc lập. Khi hai Task được lưu song song, reducer phải biết response nào thuộc `operationId` nào. Nó không điều phối HTTP — việc nhận/cancel/queue lệnh nằm ngoài reducer — nhưng kiểm tra **quyền áp dụng outcome** là trách nhiệm của state transition.

### 3.5. Giả định của ví dụ

- ID là chuỗi ổn định, đã được server/domain cấp; reducer không tạo ID bằng random.
- `fetchedAt` trong outcome là timestamp có sẵn từ action/effect, không gọi đồng hồ trong reducer.
- Payload Task từ action phải được coi là immutable; reducer có thể copy tại ranh giới để minh họa snapshot.
- `loadSucceeded` là snapshot **đầy đủ** của danh sách Task đang xem; ứng dụng phân trang/query cache cần policy khác.
- Mục tiêu bài là học reducer test, không triển khai bộ caching/Effects production hoàn chỉnh.

## 4. Actions là các sự kiện đã được đặt tên và có kiểu

Sử dụng `createActionGroup` từ `@ngrx/store`:

~~~ts
// task.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';

import {
  TaskItem,
} from './task.models';

export const TaskActions = createActionGroup({
  source: 'Task Board',
  events: {
    'Load Started': props<{
      requestId: number;
    }>(),

    'Load Succeeded': props<{
      requestId: number;
      tasks: readonly TaskItem[];
      fetchedAt: number;
    }>(),

    'Load Failed': props<{
      requestId: number;
      message: string;
    }>(),

    'Task Added': props<{
      task: TaskItem;
    }>(),

    'Task Toggled': props<{
      id: string;
    }>(),

    'Task Removed': props<{
      id: string;
    }>(),

    'Tag Added': props<{
      id: string;
      tag: string;
    }>(),

    'Task Selected': props<{
      id: string | null;
    }>(),

    'Search Term Changed': props<{
      term: string;
    }>(),

    'Show Done Changed': props<{
      showDone: boolean;
    }>(),

    'Rename Started': props<{
      id: string;
      operationId: number;
      title: string;
    }>(),

    'Rename Succeeded': props<{
      id: string;
      operationId: number;
      task: TaskItem;
    }>(),

    'Rename Failed': props<{
      id: string;
      operationId: number;
      message: string;
    }>(),

    'Reset': emptyProps(),
  },
});
~~~

NgRx tạo action creators có tên camelCase:

~~~ts
TaskActions.loadStarted({ requestId: 7 });
TaskActions.loadSucceeded({
  requestId: 7,
  tasks: [],
  fetchedAt: 12_000,
});
TaskActions.taskToggled({ id: 't1' });
TaskActions.taskSelected({ id: null });
TaskActions.renameFailed({
  id: 't1',
  operationId: 3,
  message: 'Không lưu được.',
});
TaskActions.reset();
~~~

### 4.1. Unit test reducer nên dùng action creator thật

~~~ts
const action = TaskActions.taskToggled({ id: 't1' });
const next = tasksReducer(previous, action);
~~~

Không hardcode action type string nếu đã có action creator; việc sử dụng creator giúp phát hiện payload thiếu/sai ngay tại TypeScript compile time. Dùng literal `{type:'@@TEST_UNKNOWN'}` khi **chủ ý** kiểm thử unknown action.

### 4.2. Action payload phải đủ để reducer thuần

Không viết reducer gọi `Date.now()` để đặt `fetchedAt`. Tạo timestamp ở effect/service khi HTTP hoàn tất, đưa vào `TaskActions.loadSucceeded({ ..., fetchedAt })`. Test có thể truyền timestamp cố định (ví dụ `12_000`) và assert chính xác.

### 4.3. Action không phải lời chứng thực backend

Bất cứ code hợp lệ nào có thể dispatch `renameSucceeded` với một payload, nhưng business rule về quyền ghi dữ liệu vẫn thuộc backend. Reducer xử lý outcome theo hợp đồng và guards; test reducer không chứng minh network thực sự thành công.

## 5. Reducer hoàn chỉnh: `createReducer` và `on`

Đây là implementation xuyên suốt để tất cả test ở phần tiếp theo có cùng đối tượng được kiểm thử.

~~~ts
// task.reducer.ts
import {
  createReducer,
  on,
} from '@ngrx/store';

import { TaskActions } from './task.actions';
import {
  TaskItem,
  TasksState,
  initialTasksState,
  makeInitialTasksState,
} from './task.models';

function hasTask(
  tasks: readonly TaskItem[],
  id: string,
): boolean {
  return tasks.some(task => task.id === id);
}

export const tasksReducer = createReducer(
  initialTasksState,

  on(TaskActions.loadStarted, (
    state,
    { requestId },
  ): TasksState => {
    if (
      state.load.kind === 'loading' &&
      state.load.requestId === requestId
    ) {
      return state;
    }

    return {
      ...state,
      load: {
        kind: 'loading',
        requestId,
      },
    };
  }),

  on(TaskActions.loadSucceeded, (
    state,
    { requestId, tasks, fetchedAt },
  ): TasksState => {
    if (
      state.load.kind !== 'loading' ||
      state.load.requestId !== requestId
    ) {
      return state;
    }

    // Nhận snapshot đầy đủ: copy theo đường dẫn nested.
    const nextTasks = tasks.map(task => ({
      ...task,
      tags: [...task.tags],
    }));
    const nextIds = new Set(
      nextTasks.map(task => task.id),
    );

    return {
      ...state,
      tasks: nextTasks,
      selectedId:
        state.selectedId !== null &&
        nextIds.has(state.selectedId)
          ? state.selectedId
          : null,
      load: {
        kind: 'ready',
        fetchedAt,
      },
    };
  }),

  on(TaskActions.loadFailed, (
    state,
    { requestId, message },
  ): TasksState => {
    if (
      state.load.kind !== 'loading' ||
      state.load.requestId !== requestId
    ) {
      return state;
    }

    // Giữ tasks trước đó để UI có thể hiển thị stale data.
    return {
      ...state,
      load: {
        kind: 'error',
        message,
      },
    };
  }),

  on(TaskActions.taskAdded, (
    state,
    { task },
  ): TasksState => {
    if (
      task.id.trim().length === 0 ||
      task.title.trim().length === 0 ||
      hasTask(state.tasks, task.id)
    ) {
      return state;
    }

    return {
      ...state,
      tasks: [
        ...state.tasks,
        {
          ...task,
          tags: [...task.tags],
        },
      ],
    };
  }),

  on(TaskActions.taskToggled, (
    state,
    { id },
  ): TasksState => {
    if (!hasTask(state.tasks, id)) {
      return state;
    }

    return {
      ...state,
      tasks: state.tasks.map(task =>
        task.id === id
          ? { ...task, done: !task.done }
          : task,
      ),
    };
  }),

  on(TaskActions.tagAdded, (
    state,
    { id, tag },
  ): TasksState => {
    const normalizedTag = tag.trim();
    const currentTask = state.tasks.find(
      task => task.id === id,
    );

    if (
      !currentTask ||
      normalizedTag.length === 0 ||
      currentTask.tags.includes(normalizedTag)
    ) {
      return state;
    }

    return {
      ...state,
      tasks: state.tasks.map(task =>
        task.id === id
          ? {
              ...task,
              tags: [
                ...task.tags,
                normalizedTag,
              ],
            }
          : task,
      ),
    };
  }),

  on(TaskActions.taskSelected, (
    state,
    { id },
  ): TasksState => {
    if (state.selectedId === id) {
      return state;
    }

    if (
      id !== null &&
      !hasTask(state.tasks, id)
    ) {
      return state;
    }

    return {
      ...state,
      selectedId: id,
    };
  }),

  on(TaskActions.taskRemoved, (
    state,
    { id },
  ): TasksState => {
    if (!hasTask(state.tasks, id)) {
      return state;
    }

    const { [id]: ignored, ...remainingRenames } =
      state.renames;

    return {
      ...state,
      tasks: state.tasks.filter(task => task.id !== id),
      selectedId:
        state.selectedId === id
          ? null
          : state.selectedId,
      renames: remainingRenames,
    };
  }),

  on(TaskActions.searchTermChanged, (
    state,
    { term },
  ): TasksState => {
    const normalizedTerm = term.trim();

    if (state.filter.term === normalizedTerm) {
      return state;
    }

    return {
      ...state,
      filter: {
        ...state.filter,
        term: normalizedTerm,
      },
    };
  }),

  on(TaskActions.showDoneChanged, (
    state,
    { showDone },
  ): TasksState => {
    if (state.filter.showDone === showDone) {
      return state;
    }

    return {
      ...state,
      filter: {
        ...state.filter,
        showDone,
      },
    };
  }),

  on(TaskActions.renameStarted, (
    state,
    { id, operationId, title },
  ): TasksState => {
    const normalizedTitle = title.trim();
    const currentTask = state.tasks.find(
      task => task.id === id,
    );

    if (
      !currentTask ||
      normalizedTitle.length === 0 ||
      currentTask.title === normalizedTitle ||
      state.renames[id]?.kind === 'saving'
    ) {
      return state;
    }

    return {
      ...state,
      renames: {
        ...state.renames,
        [id]: {
          kind: 'saving',
          operationId,
          submittedTitle: normalizedTitle,
        },
      },
    };
  }),

  on(TaskActions.renameSucceeded, (
    state,
    { id, operationId, task },
  ): TasksState => {
    const current = state.renames[id];

    if (
      current?.kind !== 'saving' ||
      current.operationId !== operationId ||
      task.id !== id
    ) {
      return state;
    }

    const { [id]: ignored, ...remainingRenames } =
      state.renames;

    // Không thêm lại Task nếu view/list đã bỏ ID này.
    const nextTasks = hasTask(state.tasks, id)
      ? state.tasks.map(currentTask =>
          currentTask.id === id
            ? { ...task, tags: [...task.tags] }
            : currentTask,
        )
      : state.tasks;

    return {
      ...state,
      tasks: nextTasks,
      renames: remainingRenames,
    };
  }),

  on(TaskActions.renameFailed, (
    state,
    { id, operationId, message },
  ): TasksState => {
    const current = state.renames[id];

    if (
      current?.kind !== 'saving' ||
      current.operationId !== operationId
    ) {
      return state;
    }

    return {
      ...state,
      renames: {
        ...state.renames,
        [id]: {
          kind: 'error',
          message,
        },
      },
    };
  }),

  on(TaskActions.reset, (): TasksState =>
    makeInitialTasksState(),
  ),
);
~~~

### 5.1. Reducer không inject service và không subscribe

Mỗi `on` handler chỉ chuyển state. Không có `HttpClient`, `Store.dispatch`, `Subject.next`, `Date.now`, `Math.random` hoặc `Promise`. Vì vậy các test có thể chạy như các hàm TypeScript/Jasmine thuần.

### 5.2. State cũ không bị mutate

`...state` tạo root object mới khi có thay đổi. `tasks.map`/`filter` tạo array mới; phần tử cần sửa dùng `{...task}`. Với `tagAdded`, cả array `tags` mới được tạo. Các nhánh không liên quan vẫn giữ nguyên reference.

### 5.3. No-op trả lại state gốc

Các trường hợp ID không tồn tại, title rỗng, tag trùng hoặc toggle selection cùng ID đều `return state`. Điều đó giúp selectors dựa trên reference không cần tính lại khi action không thay đổi dữ liệu có ý nghĩa.

### 5.4. Load response có guard `requestId`

`loadSucceeded` và `loadFailed` chỉ đổi state nếu hiện đang `loading` với cùng `requestId`. Điều này giúp reducer tránh ghi một outcome không còn quyền áp dụng. Nhưng reducer không thể tự cancel HTTP; cần test Effects/HTTP riêng nếu muốn chứng minh cancel ở client.

### 5.5. Rename theo từng Task có guard `operationId`

`renameSucceeded` và `renameFailed` yêu cầu ID và operation ID tương ứng một trạng thái `saving` hiện hành. Outcome cũ hoặc outcome sau khi Task bị xóa không được phép ghi dữ liệu mới lên state hiện tại.

### 5.6. Một giới hạn cố ý: GET snapshot và PATCH không được hòa giải theo revision

Nếu server trả GET snapshot cũ sau một PATCH đã thành công, `loadSucceeded` có thể thay lại danh sách bằng snapshot cũ dù `requestId` của GET vẫn là hiện hành. Để ngăn điều đó cần chính sách version/reconciliation riêng; test reducer không nên tuyên bố request ID đã giải quyết mọi xung đột liên loại. Bài sẽ minh họa bài toán này ở phần nâng cao.

### 5.7. Vì sao `reset` trả một initial state mới?

Hàm factory tạo arrays/objects riêng; reducer trả state mới cho command reset. Nếu yêu cầu no-op reset khi đã ở initial, có thể thêm guard và test khác. Ví dụ này coi reset là command tạo snapshot ban đầu mới.

## 6. Cấu trúc một file reducer spec

~~~text
src/app/task-board/
  task.models.ts
  task.actions.ts
  task.reducer.ts
  task.reducer.spec.ts
~~~

`task.reducer.spec.ts` chỉ cần import:

~~~ts
import { TaskActions } from './task.actions';
import {
  TaskItem,
  TasksState,
  makeInitialTasksState,
} from './task.models';
import { tasksReducer } from './task.reducer';
~~~

Không cần import `TestBed`, `provideMockStore` hay `HttpTestingController` cho các reducer unit tests.

### 6.1. Assertion style: `toEqual` và `toBe`

~~~ts
expect(next).toEqual(expected);       // Cấu trúc/giá trị.
expect(next).not.toBe(previous);      // Root reference.
expect(previous.tasks).toBe(oldItems); // Nhánh cũ.
expect(next.tasks[1]).toBe(oldItem2); // Structural sharing.
~~~

Một reducer có thể trả object mới với giá trị đúng, nhưng vẫn mutate nested object cũ trước đó. Vì thế cần kiểm tra đồng thời **state trước vẫn nguyên vẹn**.

### 6.2. Fixtures cố định

~~~ts
// task.reducer.spec.ts
const taskA: TaskItem = {
  id: 't1',
  title: 'Học Signals',
  done: false,
  priority: 'normal',
  tags: ['angular'],
};

const taskB: TaskItem = {
  id: 't2',
  title: 'Thực hành RxJS',
  done: true,
  priority: 'high',
  tags: ['rxjs'],
};

function stateWith(
  tasks: readonly TaskItem[] = [],
): TasksState {
  return {
    ...makeInitialTasksState(),
    tasks: tasks.map(task => ({
      ...task,
      tags: [...task.tags],
    })),
  };
}

function titleOf(
  state: TasksState,
  id: string,
): string | undefined {
  return state.tasks.find(task => task.id === id)?.title;
}
~~~

### 6.3. Vì sao không dùng `taskA` mutable qua nhiều test?

`taskA` và `taskB` là fixtures với TypeScript `readonly`. Helper `stateWith` tạo copies, nên một test lỗi mutation ít có khả năng làm bẩn fixture chung. Nếu môi trường test hỗ trợ, có thể freeze fixture để phát hiện mutation sớm — nhưng vẫn phải test invariants, không dựa hoàn toàn vào freeze.

### 6.4. Tên test nên nêu hành vi

Nên viết:

~~~ts
it('taskRemoved xóa ID được chọn và giữ task khác', () => {
  // ...
});
~~~

Thay vì:

~~~ts
it('works', () => {
  // ...
});
~~~

Tên đầy đủ giúp người đọc biết ngay **given/when/then** khi test đỏ, đặc biệt khi suite có nhiều transitions với cùng action type.


## 7. Test khởi tạo: `undefined` state và action bất kỳ

Khi NgRx Store gọi reducer lần đầu, state feature chưa có giá trị được cung cấp. Reducer dùng initial state đã khai báo trong `createReducer`.

~~~ts
describe('tasksReducer - initial state', () => {
  it('trả initial state khi state là undefined', () => {
    const next = tasksReducer(
      undefined,
      { type: '@@INIT' },
    );

    expect(next).toEqual({
      tasks: [],
      selectedId: null,
      filter: {
        term: '',
        showDone: false,
      },
      load: { kind: 'idle' },
      renames: {},
    });
  });
});
~~~

### 7.1. Test này cần so những gì?

- `tasks` là array rỗng, không phải `undefined`.
- `selectedId` là `null` — một state “chưa chọn” có ý nghĩa rõ.
- `filter.term` và `filter.showDone` có default đúng.
- `load.kind` là `idle`, không phải `loading`.
- `renames` là object rỗng, chưa có operation.

### 7.2. Đừng chỉ dùng `toBeTruthy`

~~~ts
expect(next).toBeTruthy();
~~~

Một state thiếu `filter` hoặc có `load.kind='error'` vẫn truthy. Unit test initial cần kiểm tra các field quan trọng chứ không chỉ sự tồn tại của object.

### 7.3. Unknown action không đổi state

~~~ts
it('không xử lý action không thuộc reducer', () => {
  const previous = stateWith([taskA]);

  const next = tasksReducer(
    previous,
    { type: '[Other Feature] Something Happened' },
  );

  expect(next).toBe(previous);
  expect(next).toEqual(previous);
});
~~~

`toBe(previous)` chứng minh reducer không clone vô ích khi action type không khớp handler nào. `toEqual(previous)` xác minh giá trị; trong trường hợp cùng reference, assertion giá trị có thể dư nhưng giúp diễn đạt mục tiêu.

### 7.4. Mỗi test phải có fixture riêng

`stateWith([taskA])` tạo state mới trong từng `it`. Không có nguy cơ test trước chọn `t1` khiến test sau tưởng đã chọn nếu dùng chung một mutable singleton.

## 8. Mẫu Given–When–Then cho một action đồng bộ

Xét action `TaskActions.taskToggled({id:'t1'})`.

~~~ts
it('taskToggled đổi done đúng ID', () => {
  // GIVEN: một task chưa xong, một task đã xong.
  const previous = stateWith([taskA, taskB]);

  // WHEN: toggle t1.
  const action = TaskActions.taskToggled({
    id: 't1',
  });
  const next = tasksReducer(previous, action);

  // THEN: chỉ t1 đổi done.
  expect(next.tasks).toEqual([
    { ...taskA, done: true },
    taskB,
  ]);

  expect(previous.tasks[0].done).toBeFalse();
  expect(previous.tasks[1].done).toBeTrue();
});
~~~

Ba bước tách biệt giúp người đọc biết rõ **đầu vào**, **sự kiện** và **kết quả mong muốn**.

### 8.1. Test thêm root reference

~~~ts
expect(next).not.toBe(previous);
expect(next.tasks).not.toBe(previous.tasks);
~~~

Một transition thực sự thay đổi task phải trả root và danh sách mới. Nếu reducer sửa `previous.tasks[0].done` rồi trả cùng object, test sẽ thất bại.

### 8.2. Test item không đổi giữ reference

~~~ts
expect(next.tasks[0]).not.toBe(previous.tasks[0]);
expect(next.tasks[1]).toBe(previous.tasks[1]);
~~~

Không chỉ bảo vệ correctness mà còn xác minh structural sharing. Khi task B không đổi, không cần clone object B, giúp selectors/Angular Signals ít phải tính lại.

### 8.3. Test metadata khác không đổi

~~~ts
expect(next.filter).toBe(previous.filter);
expect(next.load).toBe(previous.load);
expect(next.renames).toBe(previous.renames);
expect(next.selectedId).toBe(previous.selectedId);
~~~

Reducer chỉ toggle `done`; không có lý do để thay `filter/load/renames/selectedId`.

## 9. Test toggle lần thứ hai dùng đúng state mới

Một lỗi phổ biến là viết test luôn truyền cùng state ban đầu cho nhiều action, rồi tưởng đang kiểm tra “toggle hai lần”.

**Sai ngữ nghĩa chuỗi**:

~~~ts
const previous = stateWith([taskA]);

const first = tasksReducer(
  previous,
  TaskActions.taskToggled({ id: 't1' }),
);

const second = tasksReducer(
  previous, // Sai: vẫn dùng state cũ.
  TaskActions.taskToggled({ id: 't1' }),
);
~~~

Cả `first` và `second` đều là kết quả của *một lần toggle từ initial*, nên cùng `done=true`. Test đúng phải đưa **state sau bước 1 thành state trước bước 2**:

~~~ts
it('toggle hai lần quay về giá trị ban đầu', () => {
  const initial = stateWith([taskA]);

  const afterFirst = tasksReducer(
    initial,
    TaskActions.taskToggled({ id: 't1' }),
  );

  expect(afterFirst.tasks[0].done).toBeTrue();

  const afterSecond = tasksReducer(
    afterFirst,
    TaskActions.taskToggled({ id: 't1' }),
  );

  expect(afterSecond.tasks[0].done).toBeFalse();

  // Không sửa ngược state đã tạo ở bước trước.
  expect(afterFirst.tasks[0].done).toBeTrue();
  expect(initial.tasks[0].done).toBeFalse();
});
~~~

### 9.1. Giá trị có thể trở về cũ, reference vẫn khác

Sau hai lần toggle, `afterSecond.tasks[0].done` bằng `initial.tasks[0].done`, nhưng `afterSecond.tasks[0]` là object mới. **Giá trị bằng nhau không có nghĩa là reference giống nhau**.

~~~ts
expect(afterSecond.tasks[0])
  .not.toBe(initial.tasks[0]);

expect(afterSecond.tasks[0])
  .not.toBe(afterFirst.tasks[0]);
~~~

### 9.2. Toggle ID không tồn tại là no-op

~~~ts
it('toggle ID không tồn tại trả cùng state', () => {
  const previous = stateWith([taskA, taskB]);

  const next = tasksReducer(
    previous,
    TaskActions.taskToggled({ id: 'missing' }),
  );

  expect(next).toBe(previous);
  expect(next.tasks).toBe(previous.tasks);
});
~~~

Nếu implementation dùng `state.tasks.map(task => ...)` mà không kiểm tra ID trước, nó có thể tạo **array mới không cần thiết** dù không có item nào thay đổi. Test `toBe(previous)` phát hiện vấn đề này.

## 10. Test thêm Task: không trùng ID, không sửa input

~~~ts
it('taskAdded thêm một item hợp lệ', () => {
  const previous = stateWith([taskA]);

  const next = tasksReducer(
    previous,
    TaskActions.taskAdded({ task: taskB }),
  );

  expect(next.tasks.map(task => task.id))
    .toEqual(['t1', 't2']);

  expect(next.tasks[1]).toEqual(taskB);

  expect(previous.tasks.map(task => task.id))
    .toEqual(['t1']);

  expect(next).not.toBe(previous);
  expect(next.tasks).not.toBe(previous.tasks);
  expect(next.tasks[0]).toBe(previous.tasks[0]);
});
~~~

### 10.1. Action thêm ID đã tồn tại

~~~ts
it('taskAdded trùng ID không thay collection', () => {
  const previous = stateWith([taskA]);

  const duplicate: TaskItem = {
    ...taskB,
    id: 't1',
  };

  const next = tasksReducer(
    previous,
    TaskActions.taskAdded({ task: duplicate }),
  );

  expect(next).toBe(previous);
  expect(next.tasks.length).toBe(1);
  expect(next.tasks[0].title).toBe('Học Signals');
});
~~~

### 10.2. ID/title rỗng không hợp lệ

~~~ts
it('taskAdded từ chối ID hoặc title chỉ gồm khoảng trắng', () => {
  const previous = stateWith([taskA]);

  const actions = [
    TaskActions.taskAdded({
      task: { ...taskB, id: '  ' },
    }),
    TaskActions.taskAdded({
      task: { ...taskB, title: '   ' },
    }),
  ];

  for (const action of actions) {
    const next = tasksReducer(previous, action);

    expect(next).toBe(previous);
  }
});
~~~

Giả định “ID/title không rỗng” đã có trong reducer; đây là **validation rule cụ thể**, không phải quy tắc mọi NgRx reducer đều bắt buộc áp dụng.

### 10.3. Reducer có nên clone action payload?

Trong ví dụ, `taskAdded` dùng:

~~~ts
{
  ...task,
  tags: [...task.tags],
}
~~~

để tạo một snapshot nested mới trong state. Tính thuần yêu cầu reducer **không mutate payload action**; clone dữ liệu đầu vào là một lựa chọn bảo vệ reference ở boundary. NgRx thường giả định actions immutable và có thể bật runtime checks; không cần deep clone không giới hạn cho mọi action, nhưng phải hiểu ai sở hữu object.

### 10.4. Test state và input không chia sẻ tags array

~~~ts
it('taskAdded không dùng chung tags array của payload', () => {
  const previous = stateWith([]);

  const action = TaskActions.taskAdded({
    task: taskA,
  });

  const next = tasksReducer(previous, action);

  expect(next.tasks[0].tags).toEqual(['angular']);
  expect(next.tasks[0].tags).not.toBe(taskA.tags);
  expect(next.tasks[0].tags).not.toBe(action.task.tags);
});
~~~

Khi contract state cần snapshot độc lập từ payload, test reference như trên có ích. Trong dự án coi action payload immutable tuyệt đối và cố tình chia sẻ reference, test có thể chọn contract khác — đừng quy định clone tất cả chỉ để “đẹp test”.

## 11. Test update nested: thêm tag không mutate array cũ

Action `tagAdded` sửa `task.tags`. Reducer đúng phải tạo mảng `tasks` mới, object Task mới cho ID cần sửa, và array `tags` mới.

~~~ts
it('tagAdded cập nhật bất biến ba cấp', () => {
  const previous = stateWith([taskA, taskB]);
  const oldTasks = previous.tasks;
  const oldTaskA = oldTasks[0];
  const oldTaskB = oldTasks[1];
  const oldTagsA = oldTaskA.tags;

  const next = tasksReducer(
    previous,
    TaskActions.tagAdded({
      id: 't1',
      tag: 'signals',
    }),
  );

  expect(next.tasks[0].tags)
    .toEqual(['angular', 'signals']);

  expect(next).not.toBe(previous);
  expect(next.tasks).not.toBe(oldTasks);
  expect(next.tasks[0]).not.toBe(oldTaskA);
  expect(next.tasks[0].tags).not.toBe(oldTagsA);

  expect(next.tasks[1]).toBe(oldTaskB);
  expect(oldTagsA).toEqual(['angular']);
  expect(oldTaskA.tags).toBe(oldTagsA);

  expect(next.filter).toBe(previous.filter);
  expect(next.load).toBe(previous.load);
});
~~~

### 11.1. Kiểm tra tag được trim đúng

~~~ts
it('tagAdded trim tag trước khi lưu', () => {
  const previous = stateWith([taskA]);

  const next = tasksReducer(
    previous,
    TaskActions.tagAdded({
      id: 't1',
      tag: '  testing  ',
    }),
  );

  expect(next.tasks[0].tags)
    .toEqual(['angular', 'testing']);
});
~~~

### 11.2. Tag trùng/rỗng/ID không có phải no-op

~~~ts
it('tagAdded không clone state cho input vô nghĩa', () => {
  const previous = stateWith([taskA]);

  const actions = [
    TaskActions.tagAdded({
      id: 't1',
      tag: 'angular',
    }),
    TaskActions.tagAdded({
      id: 't1',
      tag: '   ',
    }),
    TaskActions.tagAdded({
      id: 'unknown',
      tag: 'urgent',
    }),
  ];

  for (const action of actions) {
    expect(tasksReducer(previous, action))
      .toBe(previous);
  }
});
~~~

### 11.3. Sai thường gặp: clone array ngoài nhưng mutate item

~~~ts
// Implementation sai:
const nextTasks = [...state.tasks];
const task = nextTasks.find(item => item.id === id);

// Thao tác này sửa object đang nằm trong state trước:
(task as { tags: string[] }).tags.push(tag);

return {
  ...state,
  tasks: nextTasks,
};
~~~

Mảng `tasks` đã được clone, nhưng object `task` vẫn là reference cũ. Snapshot `previous.tasks[0].tags` bị thay đổi. Test `oldTagsA` nêu trên sẽ phát hiện.

## 12. Test chọn Task: hợp lệ, null và no-op

~~~ts
it('taskSelected chọn ID tồn tại', () => {
  const previous = stateWith([taskA, taskB]);

  const next = tasksReducer(
    previous,
    TaskActions.taskSelected({ id: 't1' }),
  );

  expect(next.selectedId).toBe('t1');
  expect(previous.selectedId).toBeNull();

  expect(next.tasks).toBe(previous.tasks);
  expect(next.filter).toBe(previous.filter);
  expect(next).not.toBe(previous);
});
~~~

### 12.1. Chọn lại cùng ID không đổi reference

~~~ts
it('chọn lại ID đang chọn là no-op', () => {
  const selected = {
    ...stateWith([taskA]),
    selectedId: 't1',
  };

  const next = tasksReducer(
    selected,
    TaskActions.taskSelected({ id: 't1' }),
  );

  expect(next).toBe(selected);
});
~~~

### 12.2. Không chấp nhận selected ID không tồn tại

~~~ts
it('taskSelected từ chối ID không tồn tại', () => {
  const previous = stateWith([taskA]);

  const next = tasksReducer(
    previous,
    TaskActions.taskSelected({ id: 'missing' }),
  );

  expect(next).toBe(previous);
  expect(next.selectedId).toBeNull();
});
~~~

### 12.3. Bỏ lựa chọn bằng `null`

~~~ts
it('taskSelected(null) xóa lựa chọn hiện hành', () => {
  const previous: TasksState = {
    ...stateWith([taskA]),
    selectedId: 't1',
  };

  const next = tasksReducer(
    previous,
    TaskActions.taskSelected({ id: null }),
  );

  expect(next.selectedId).toBeNull();
  expect(previous.selectedId).toBe('t1');
});
~~~

Khi selection đã là `null`, action `taskSelected({id:null})` sẽ trả cùng state theo guard, không tạo object mới không cần thiết.

## 13. Test xóa Task: hai field liên quan phải nhất quán

Yêu cầu: xóa t1 đang được chọn, để lại t2, xóa metadata rename của t1, nhưng giữ metadata rename của t2.

~~~ts
it('taskRemoved xóa Task, selection và rename theo ID', () => {
  const previous: TasksState = {
    ...stateWith([taskA, taskB]),
    selectedId: 't1',
    renames: {
      t1: {
        kind: 'saving',
        operationId: 10,
        submittedTitle: 'Signals nâng cao',
      },
      t2: {
        kind: 'error',
        message: 'Tạm thời chưa lưu được.',
      },
    },
  };

  const oldTaskB = previous.tasks[1];
  const oldRenameT2 = previous.renames['t2'];

  const next = tasksReducer(
    previous,
    TaskActions.taskRemoved({ id: 't1' }),
  );

  expect(next.tasks.map(task => task.id))
    .toEqual(['t2']);

  expect(next.selectedId).toBeNull();
  expect(next.renames['t1']).toBeUndefined();
  expect(next.renames['t2']).toEqual(oldRenameT2);

  expect(next.tasks[0]).toBe(oldTaskB);
  expect(next.renames['t2']).toBe(oldRenameT2);

  // State trước hoàn toàn không bị sửa.
  expect(previous.tasks.map(task => task.id))
    .toEqual(['t1', 't2']);
  expect(previous.selectedId).toBe('t1');
  expect(previous.renames['t1']?.kind).toBe('saving');

  expect(next).not.toBe(previous);
  expect(next.tasks).not.toBe(previous.tasks);
  expect(next.renames).not.toBe(previous.renames);
});
~~~

### 13.1. Không tạo selected ID mồ côi

~~~text
Trước:
  tasks: [t1, t2]
  selectedId: t1

Action:
  taskRemoved(t1)

Sau:
  tasks: [t2]
  selectedId: null
~~~

Nếu reducer chỉ gọi `filter` trên tasks mà quên `selectedId`, test sẽ phát hiện trạng thái không còn nhất quán.

### 13.2. Xóa Task không được chọn giữ selection

~~~ts
it('xóa t2 không đổi selectedId=t1', () => {
  const previous: TasksState = {
    ...stateWith([taskA, taskB]),
    selectedId: 't1',
  };

  const next = tasksReducer(
    previous,
    TaskActions.taskRemoved({ id: 't2' }),
  );

  expect(next.tasks.map(task => task.id))
    .toEqual(['t1']);
  expect(next.selectedId).toBe('t1');
});
~~~

### 13.3. Xóa ID không tồn tại là no-op

~~~ts
it('remove missing không clone state', () => {
  const previous = stateWith([taskA]);

  const next = tasksReducer(
    previous,
    TaskActions.taskRemoved({ id: 'unknown' }),
  );

  expect(next).toBe(previous);
});
~~~

### 13.4. Outcome rename muộn sau xóa không được thêm lại Task

Một Task từng ở trạng thái saving có thể bị xóa trong lúc server xử lý rename. Reducer không thể bảo đảm server đã rollback rename, nhưng có thể ngăn response muộn **hồi sinh Task trong danh sách hiện hành**:

~~~ts
it('renameSucceeded muộn không hồi sinh Task đã xóa', () => {
  const loaded = stateWith([taskA]);

  const saving = tasksReducer(
    loaded,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 10,
      title: 'Tên mới',
    }),
  );

  const removed = tasksReducer(
    saving,
    TaskActions.taskRemoved({ id: 't1' }),
  );

  const late = tasksReducer(
    removed,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 10,
      task: { ...taskA, title: 'Tên mới' },
    }),
  );

  expect(late).toBe(removed);
  expect(late.tasks).toEqual([]);
  expect(late.renames['t1']).toBeUndefined();
});
~~~

## 14. Test bộ lọc: patch một field không mất field còn lại

~~~ts
it('searchTermChanged giữ showDone', () => {
  const previous: TasksState = {
    ...stateWith([taskA]),
    filter: {
      term: 'rxjs',
      showDone: true,
    },
  };

  const next = tasksReducer(
    previous,
    TaskActions.searchTermChanged({
      term: '  angular  ',
    }),
  );

  expect(next.filter).toEqual({
    term: 'angular',
    showDone: true,
  });

  expect(previous.filter).toEqual({
    term: 'rxjs',
    showDone: true,
  });

  expect(next.filter).not.toBe(previous.filter);
  expect(next.tasks).toBe(previous.tasks);
});
~~~

### 14.1. Lỗi shallow replacement thường gặp

~~~ts
// Sai: quên copy showDone.
return {
  ...state,
  filter: { term: normalizedTerm },
} as TasksState;
~~~

Ép kiểu `as TasksState` không tự tạo ra `showDone`. Test khẳng định toàn object filter sau action sẽ phát hiện field bị mất.

### 14.2. Term tương đương sau trim là no-op

~~~ts
it('term mới bằng term cũ sau trim không đổi state', () => {
  const previous: TasksState = {
    ...stateWith([taskA]),
    filter: {
      term: 'angular',
      showDone: false,
    },
  };

  const next = tasksReducer(
    previous,
    TaskActions.searchTermChanged({
      term: '  angular  ',
    }),
  );

  expect(next).toBe(previous);
});
~~~

Chú ý: chỉ trim khoảng trắng vì reducer demo định nghĩa như thế. Nếu backend cần phân biệt khoảng trắng hoặc case, normalization phải theo contract domain; test không được tự giả định.

### 14.3. Đổi showDone giữ term và tasks

~~~ts
it('showDoneChanged chỉ đổi flag của filter', () => {
  const previous: TasksState = {
    ...stateWith([taskA, taskB]),
    filter: {
      term: 'ngrx',
      showDone: false,
    },
  };

  const next = tasksReducer(
    previous,
    TaskActions.showDoneChanged({
      showDone: true,
    }),
  );

  expect(next.filter).toEqual({
    term: 'ngrx',
    showDone: true,
  });

  expect(next.tasks).toBe(previous.tasks);
  expect(next.load).toBe(previous.load);

  expect(tasksReducer(
    next,
    TaskActions.showDoneChanged({ showDone: true }),
  )).toBe(next);
});
~~~

### 14.4. Vì sao lọc danh sách không nhất thiết nằm trong reducer?

Nếu `visibleTasks` luôn suy từ `state.tasks` + `state.filter`, hãy dùng selector:

~~~ts
// Minh họa selector thuần:
function visibleTasks(
  state: TasksState,
): readonly TaskItem[] {
  const query = state.filter.term.toLowerCase();

  return state.tasks.filter(task =>
    task.title.toLowerCase().includes(query) &&
    (state.filter.showDone || !task.done),
  );
}
~~~

Không cần tạo writable `visibleTasks` trong state rồi cập nhật hai nguồn khi filter đổi. Bài test reducer tập trung vào việc **filter state chuyển đúng**; test selector riêng kiểm tra logic tìm/lọc.

## 15. Test trạng thái tải: `loadStarted` từ idle

~~~ts
it('loadStarted chuyển idle sang loading', () => {
  const previous = stateWith([taskA]);

  const next = tasksReducer(
    previous,
    TaskActions.loadStarted({
      requestId: 101,
    }),
  );

  expect(previous.load).toEqual({ kind: 'idle' });
  expect(next.load).toEqual({
    kind: 'loading',
    requestId: 101,
  });

  // Trong lúc tải, demo giữ data cũ.
  expect(next.tasks).toBe(previous.tasks);

  expect(next).not.toBe(previous);
  expect(next.load).not.toBe(previous.load);
});
~~~

### 15.1. Load mới thay request ID của load cũ

~~~ts
it('loadStarted B thay marker đang loading A', () => {
  const loadingA: TasksState = {
    ...stateWith([taskA]),
    load: {
      kind: 'loading',
      requestId: 11,
    },
  };

  const loadingB = tasksReducer(
    loadingA,
    TaskActions.loadStarted({
      requestId: 12,
    }),
  );

  expect(loadingB.load).toEqual({
    kind: 'loading',
    requestId: 12,
  });

  expect(loadingA.load).toEqual({
    kind: 'loading',
    requestId: 11,
  });

  expect(loadingB.tasks).toBe(loadingA.tasks);
});
~~~

### 15.2. Cùng request ID khi đã loading là no-op

~~~ts
it('loadStarted cùng ID không clone state đang loading', () => {
  const loading: TasksState = {
    ...stateWith([taskA]),
    load: {
      kind: 'loading',
      requestId: 11,
    },
  };

  const next = tasksReducer(
    loading,
    TaskActions.loadStarted({
      requestId: 11,
    }),
  );

  expect(next).toBe(loading);
});
~~~

Reducer chỉ thấy action và state, không biết điều đó có đồng nghĩa **HTTP trùng đã được tạo** hay không. Test effect/facade riêng phải chứng minh nguồn không gửi request thừa.

## 16. Test thành công: loading → ready và snapshot mới

~~~ts
it('loadSucceeded đúng requestId thay snapshot và set ready', () => {
  const previous: TasksState = {
    ...stateWith([taskA]),
    selectedId: 't1',
    load: {
      kind: 'loading',
      requestId: 101,
    },
  };

  const next = tasksReducer(
    previous,
    TaskActions.loadSucceeded({
      requestId: 101,
      tasks: [taskB],
      fetchedAt: 12_000,
    }),
  );

  expect(next.tasks).toEqual([taskB]);
  expect(next.tasks.map(task => task.id))
    .toEqual(['t2']);

  // t1 không còn trong snapshot mới.
  expect(next.selectedId).toBeNull();

  expect(next.load).toEqual({
    kind: 'ready',
    fetchedAt: 12_000,
  });

  expect(previous.tasks.map(task => task.id))
    .toEqual(['t1']);
  expect(previous.selectedId).toBe('t1');

  expect(next.filter).toBe(previous.filter);
  expect(next).not.toBe(previous);
});
~~~

### 16.1. Nếu selection vẫn tồn tại thì giữ nó

~~~ts
it('loadSucceeded giữ selectedId khi ID còn trong data', () => {
  const previous: TasksState = {
    ...stateWith([taskA]),
    selectedId: 't1',
    load: {
      kind: 'loading',
      requestId: 101,
    },
  };

  const next = tasksReducer(
    previous,
    TaskActions.loadSucceeded({
      requestId: 101,
      tasks: [taskA, taskB],
      fetchedAt: 12_000,
    }),
  );

  expect(next.selectedId).toBe('t1');
});
~~~

### 16.2. Kết quả GET rỗng vẫn là thành công

~~~ts
it('loadSucceeded với [] chuyển sang ready', () => {
  const previous: TasksState = {
    ...stateWith([taskA]),
    selectedId: 't1',
    load: {
      kind: 'loading',
      requestId: 5,
    },
  };

  const next = tasksReducer(
    previous,
    TaskActions.loadSucceeded({
      requestId: 5,
      tasks: [],
      fetchedAt: 5_000,
    }),
  );

  expect(next.tasks).toEqual([]);
  expect(next.selectedId).toBeNull();
  expect(next.load).toEqual({
    kind: 'ready',
    fetchedAt: 5_000,
  });
});
~~~

### 16.3. Không test `tasks.length===0` như điều kiện “chưa tải”

State `ready+[]` là kết quả hợp lệ. Nếu UI chỉ xét `tasks.length===0`, nó không phân biệt “chưa từng GET”, “không có kết quả” và “GET lỗi”. Reducer test cần giữ các trạng thái này tách biệt.

## 17. Test kết quả lỗi thời: request ID không khớp

Kịch bản:

~~~text
t0: loadStarted(11)  -> loading 11
t1: loadStarted(12)  -> loading 12
t2: loadSucceeded(11) đến muộn
t3: reducer bỏ action của 11, vẫn loading 12
t4: loadSucceeded(12) -> ready với data mới
~~~

~~~ts
it('bỏ loadSucceeded cũ khi lượt mới đang loading', () => {
  const initial = stateWith([taskA]);

  const loadingA = tasksReducer(
    initial,
    TaskActions.loadStarted({
      requestId: 11,
    }),
  );

  const loadingB = tasksReducer(
    loadingA,
    TaskActions.loadStarted({
      requestId: 12,
    }),
  );

  const stale = tasksReducer(
    loadingB,
    TaskActions.loadSucceeded({
      requestId: 11,
      tasks: [taskA],
      fetchedAt: 1_000,
    }),
  );

  // Quan trọng: state object giữ nguyên reference.
  expect(stale).toBe(loadingB);
  expect(stale.load).toEqual({
    kind: 'loading',
    requestId: 12,
  });

  const accepted = tasksReducer(
    stale,
    TaskActions.loadSucceeded({
      requestId: 12,
      tasks: [taskB],
      fetchedAt: 2_000,
    }),
  );

  expect(accepted.tasks).toEqual([taskB]);
  expect(accepted.load).toEqual({
    kind: 'ready',
    fetchedAt: 2_000,
  });
});
~~~

### 17.1. Vì sao reducer guard và `switchMap` đều hữu ích?

`switchMap` trong Effect có thể unsubscribe GET A khi B được nhận. Nhưng reducer guard giúp bảo vệ nếu một action outcome cũ vẫn bị dispatch từ đường khác, test thủ công, cache callback hoặc race ngoài luồng chính.

Hai điều cần test **ở hai tầng**:

- Reducer unit test: `loadSucceeded(11)` bị bỏ khi `loading(12)`.
- Effect/HTTP test: `TestRequest.cancelled===true` khi B làm A bị unsubscribe.

Không viết test reducer rồi khẳng định network đã được hủy.

### 17.2. Duplicate success sau ready là no-op

~~~ts
it('không áp dụng loadSucceeded khi không còn loading', () => {
  const ready: TasksState = {
    ...stateWith([taskA]),
    load: {
      kind: 'ready',
      fetchedAt: 3_000,
    },
  };

  const next = tasksReducer(
    ready,
    TaskActions.loadSucceeded({
      requestId: 7,
      tasks: [taskB],
      fetchedAt: 4_000,
    }),
  );

  expect(next).toBe(ready);
});
~~~

Ngay cả nếu `requestId` trùng một request từng tồn tại, khi state không còn `loading` thì outcome không có quyền ghi. Điều này ngăn duplicate completion bất ngờ thay snapshot.

## 18. Test lỗi tải: loading → error, không ghi mất data cũ

~~~ts
it('loadFailed đúng request ID báo error và giữ tasks', () => {
  const loading: TasksState = {
    ...stateWith([taskA]),
    load: {
      kind: 'loading',
      requestId: 7,
    },
  };

  const oldTasks = loading.tasks;

  const next = tasksReducer(
    loading,
    TaskActions.loadFailed({
      requestId: 7,
      message: 'Không tải được công việc.',
    }),
  );

  expect(next.load).toEqual({
    kind: 'error',
    message: 'Không tải được công việc.',
  });

  // Policy demo: giữ stale data khi GET lỗi.
  expect(next.tasks).toBe(oldTasks);
  expect(next.tasks).toEqual([{
    ...taskA,
    tags: ['angular'],
  }]);

  expect(loading.load).toEqual({
    kind: 'loading',
    requestId: 7,
  });
});
~~~

### 18.1. Failure của request cũ không được ghi đè loading mới

~~~ts
it('bỏ loadFailed của request đã lỗi thời', () => {
  const loadingB: TasksState = {
    ...stateWith([taskA]),
    load: {
      kind: 'loading',
      requestId: 8,
    },
  };

  const next = tasksReducer(
    loadingB,
    TaskActions.loadFailed({
      requestId: 7,
      message: 'Lỗi của A',
    }),
  );

  expect(next).toBe(loadingB);
  expect(next.load.kind).toBe('loading');
});
~~~

### 18.2. Retry sau lỗi là một `loadStarted` mới

~~~ts
it('retry sau error chuyển về loading rồi ready', () => {
  const errorState: TasksState = {
    ...stateWith([taskA]),
    load: {
      kind: 'error',
      message: 'Timeout',
    },
  };

  const retrying = tasksReducer(
    errorState,
    TaskActions.loadStarted({
      requestId: 9,
    }),
  );

  expect(retrying.load).toEqual({
    kind: 'loading',
    requestId: 9,
  });

  const ready = tasksReducer(
    retrying,
    TaskActions.loadSucceeded({
      requestId: 9,
      tasks: [],
      fetchedAt: 9_000,
    }),
  );

  expect(ready.load.kind).toBe('ready');
  expect(ready.tasks).toEqual([]);
});
~~~

Unit test này chứng minh reducer có **transition để tiếp tục sau lỗi**. Nó không chứng minh Effect còn subscribe sau HTTP error; muốn kiểm tra điều đó, test Effects với `provideMockActions`/`HttpTestingController` hoặc marble scheduler riêng.


## 19. Test bắt đầu đổi tên: không sửa dữ liệu khi chưa được xác nhận

Màn hình có thể cho user chỉnh tiêu đề, nhưng trạng thái danh sách trong ví dụ **chỉ thay khi server xác nhận**. Action `renameStarted` đánh dấu một operation đang pending và lưu payload đã submit.

~~~ts
it('renameStarted ghi saving theo ID, chưa sửa title', () => {
  const previous = stateWith([taskA, taskB]);

  const next = tasksReducer(
    previous,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 41,
      title: '  Signals nâng cao  ',
    }),
  );

  expect(next.renames['t1']).toEqual({
    kind: 'saving',
    operationId: 41,
    submittedTitle: 'Signals nâng cao',
  });

  // Title đã được xác nhận trong collection chưa đổi.
  expect(titleOf(next, 't1')).toBe('Học Signals');
  expect(titleOf(previous, 't1')).toBe('Học Signals');

  expect(next.tasks).toBe(previous.tasks);
  expect(next.renames).not.toBe(previous.renames);
  expect(next).not.toBe(previous);
});
~~~

### 19.1. No-op khi ID thiếu, title rỗng hoặc không thay đổi

~~~ts
it('renameStarted bỏ lệnh không hợp lệ', () => {
  const previous = stateWith([taskA]);

  const actions = [
    TaskActions.renameStarted({
      id: 'missing',
      operationId: 1,
      title: 'Tên mới',
    }),
    TaskActions.renameStarted({
      id: 't1',
      operationId: 2,
      title: '   ',
    }),
    TaskActions.renameStarted({
      id: 't1',
      operationId: 3,
      title: 'Học Signals',
    }),
  ];

  for (const action of actions) {
    expect(tasksReducer(previous, action))
      .toBe(previous);
  }
});
~~~

### 19.2. Đổi tên cùng ID đang saving không tạo state mới

~~~ts
it('renameStarted lần hai khi đang saving là no-op', () => {
  const previous = stateWith([taskA]);

  const saving = tasksReducer(
    previous,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 41,
      title: 'Tên 1',
    }),
  );

  const duplicate = tasksReducer(
    saving,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 42,
      title: 'Tên 2',
    }),
  );

  expect(duplicate).toBe(saving);
  expect(duplicate.renames['t1']).toEqual({
    kind: 'saving',
    operationId: 41,
    submittedTitle: 'Tên 1',
  });
});
~~~

**Lưu ý rất quan trọng:** reducer trả same state ở action thứ hai **không ngăn Effects nhận action này**. Nếu Effect dùng `mergeMap` trên mọi `renameStarted` mà không có gate trước HTTP, vẫn có thể gửi **hai PATCH**. Muốn kiểm chứng “không gửi HTTP trùng”, phải test effect/facade ở tầng khác.

### 19.3. Hai ID độc lập có thể cùng saving

~~~ts
it('renames giữ trạng thái độc lập cho hai ID', () => {
  let state = stateWith([taskA, taskB]);

  state = tasksReducer(
    state,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 1,
      title: 'Signals mới',
    }),
  );

  state = tasksReducer(
    state,
    TaskActions.renameStarted({
      id: 't2',
      operationId: 2,
      title: 'RxJS mới',
    }),
  );

  expect(state.renames['t1']?.kind).toBe('saving');
  expect(state.renames['t2']?.kind).toBe('saving');

  expect(state.tasks).toEqual([taskA, taskB]);
});
~~~

Đây là trạng thái **có thể chứa hai operations**. Nó không chứng minh HTTP đã được chạy song song; `mergeMap/exhaustMap/concatMap` ở Effect mới quyết định điều đó.

## 20. Test đổi tên thành công: chỉ nhận đúng operation

~~~ts
it('renameSucceeded cập nhật Task đã xác nhận và dọn saving', () => {
  const previous = stateWith([taskA, taskB]);

  const saving = tasksReducer(
    previous,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 41,
      title: 'Signals nâng cao',
    }),
  );

  const confirmed: TaskItem = {
    ...taskA,
    title: 'Signals nâng cao',
  };

  const next = tasksReducer(
    saving,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 41,
      task: confirmed,
    }),
  );

  expect(titleOf(next, 't1'))
    .toBe('Signals nâng cao');

  expect(next.renames['t1']).toBeUndefined();

  // Giữ nguyên task khác và những field không liên quan.
  expect(next.tasks[1]).toBe(saving.tasks[1]);
  expect(next.filter).toBe(saving.filter);
  expect(next.load).toBe(saving.load);

  // State trước vẫn có title cũ và saving.
  expect(titleOf(saving, 't1')).toBe('Học Signals');
  expect(saving.renames['t1']?.kind).toBe('saving');

  expect(next.tasks).not.toBe(saving.tasks);
  expect(next.tasks[0]).not.toBe(saving.tasks[0]);
});
~~~

### 20.1. Response id không khớp bị bỏ

~~~ts
it('renameSucceeded có task.id khác action.id là no-op', () => {
  const saving = tasksReducer(
    stateWith([taskA, taskB]),
    TaskActions.renameStarted({
      id: 't1',
      operationId: 41,
      title: 'Tên mới',
    }),
  );

  const next = tasksReducer(
    saving,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 41,
      task: {
        ...taskB,
        title: 'Bị gửi nhầm',
      },
    }),
  );

  expect(next).toBe(saving);
});
~~~

Một API production nên chuyển response sai ID thành lỗi nhất quán thay vì để `saving` vô hạn; **ví dụ chỉ kiểm tra reducer không áp dụng payload sai**. Phần xác thực và phát action lỗi do Effects/service đảm nhiệm.

### 20.2. Một outcome cũ không được ghi đè lượt mới

Giả sử lượt 41 thất bại, người dùng thử lại bằng operation 42; sau đó một callback success của 41 đến muộn.

~~~ts
it('bỏ renameSucceeded cũ sau khi retry operation khác', () => {
  const initial = stateWith([taskA]);

  const op41 = tasksReducer(
    initial,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 41,
      title: 'Tên lỗi thời',
    }),
  );

  const failed41 = tasksReducer(
    op41,
    TaskActions.renameFailed({
      id: 't1',
      operationId: 41,
      message: 'Network error',
    }),
  );

  const op42 = tasksReducer(
    failed41,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 42,
      title: 'Tên mới nhất',
    }),
  );

  expect(op42.renames['t1']).toEqual({
    kind: 'saving',
    operationId: 42,
    submittedTitle: 'Tên mới nhất',
  });

  const stale = tasksReducer(
    op42,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 41,
      task: {
        ...taskA,
        title: 'Tên lỗi thời',
      },
    }),
  );

  expect(stale).toBe(op42);
  expect(titleOf(stale, 't1')).toBe('Học Signals');

  const accepted = tasksReducer(
    stale,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 42,
      task: {
        ...taskA,
        title: 'Tên mới nhất',
      },
    }),
  );

  expect(titleOf(accepted, 't1'))
    .toBe('Tên mới nhất');

  expect(accepted.renames['t1'])
    .toBeUndefined();
});
~~~

### 20.3. Operation ID không chứng minh thứ tự commit server

Nếu HTTP PATCH 41 vẫn được server thực thi sau PATCH 42, reducer có thể bỏ response 41 và UI đúng theo operation 42, nhưng **server có thể đang lưu title của 41**. Với dữ liệu quan trọng, cần version/ETag/conditional update hoặc serial queue/idempotency từ backend.

Reducer unit test chỉ chứng minh **quy tắc chấp nhận state outcome trên client**.

## 21. Test đổi tên thất bại và thử lại

~~~ts
it('renameFailed đặt error, giữ title đã xác nhận', () => {
  const previous = stateWith([taskA]);

  const saving = tasksReducer(
    previous,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 7,
      title: 'Tên muốn lưu',
    }),
  );

  const failed = tasksReducer(
    saving,
    TaskActions.renameFailed({
      id: 't1',
      operationId: 7,
      message: 'Xung đột phiên bản.',
    }),
  );

  expect(failed.renames['t1']).toEqual({
    kind: 'error',
    message: 'Xung đột phiên bản.',
  });

  expect(titleOf(failed, 't1')).toBe('Học Signals');
  expect(failed.tasks).toBe(saving.tasks);
  expect(saving.renames['t1']?.kind).toBe('saving');
});
~~~

### 21.1. Lỗi từ operation ID cũ là no-op

~~~ts
it('renameFailed cũ không phá trạng thái saving hiện hành', () => {
  const saving: TasksState = {
    ...stateWith([taskA]),
    renames: {
      t1: {
        kind: 'saving',
        operationId: 8,
        submittedTitle: 'Tên B',
      },
    },
  };

  const next = tasksReducer(
    saving,
    TaskActions.renameFailed({
      id: 't1',
      operationId: 7,
      message: 'Lỗi từ lượt A',
    }),
  );

  expect(next).toBe(saving);
  expect(next.renames['t1']?.kind).toBe('saving');
});
~~~

### 21.2. Sau error có thể bắt đầu lượt mới

~~~ts
it('renameStarted sau error được nhận nếu vẫn hợp lệ', () => {
  const errorState: TasksState = {
    ...stateWith([taskA]),
    renames: {
      t1: {
        kind: 'error',
        message: 'Tạm thời lỗi.',
      },
    },
  };

  const next = tasksReducer(
    errorState,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 9,
      title: 'Tên thử lại',
    }),
  );

  expect(next.renames['t1']).toEqual({
    kind: 'saving',
    operationId: 9,
    submittedTitle: 'Tên thử lại',
  });
});
~~~

Test này không chứng minh một thao tác retry HTTP 409 là an toàn về nghiệp vụ. Nó chỉ xác nhận reducer cho phép transition từ `error` sang `saving` khi có command mới. Server contract sẽ quyết định có cần refetch/reconcile trước khi retry hay không.

## 22. Test outcome đến sau khi danh sách đã thay đổi

Không phải mọi callback đến muộn đều chỉ khác `operationId`. Có khi Task biến mất khỏi **view hiện tại** vì user chuyển bộ lọc hoặc GET trả một snapshot khác.

Reducer `renameSucceeded` của ví dụ có guard: nếu operation ID còn active nhưng Task không nằm trong danh sách, dọn metadata rename mà không thêm Task trở lại.

~~~ts
it('renameSucceeded không thêm Task đã rời result list', () => {
  const saving = tasksReducer(
    stateWith([taskA, taskB]),
    TaskActions.renameStarted({
      id: 't1',
      operationId: 15,
      title: 'Tên xác nhận',
    }),
  );

  const loading = tasksReducer(
    saving,
    TaskActions.loadStarted({
      requestId: 100,
    }),
  );

  const replaced = tasksReducer(
    loading,
    TaskActions.loadSucceeded({
      requestId: 100,
      tasks: [taskB],
      fetchedAt: 10_000,
    }),
  );

  expect(replaced.tasks.map(task => task.id))
    .toEqual(['t2']);

  // Operation metadata còn active trong ví dụ.
  expect(replaced.renames['t1']?.kind)
    .toBe('saving');

  const confirmed = tasksReducer(
    replaced,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 15,
      task: {
        ...taskA,
        title: 'Tên xác nhận',
      },
    }),
  );

  expect(confirmed.tasks.map(task => task.id))
    .toEqual(['t2']);

  expect(confirmed.tasks).toBe(replaced.tasks);
  expect(confirmed.renames['t1']).toBeUndefined();
});
~~~

### 22.1. Tại sao vẫn dọn metadata rename?

Nếu server đã xác nhận thao tác, `renames['t1']` không nên giữ mãi `saving`. Tuy nhiên việc không còn Task trong danh sách hiện tại **không có nghĩa server chưa cập nhật**. ComponentStore/NgRx Store cấp cao hơn có thể cần cache entity chung và invalidation query.

### 22.2. Không dùng `setOne` để tự hồi sinh nếu view chỉ chứa result list

Trong một normalized global cache, một entity được cập nhật có thể vẫn được giữ ngay cả khi không thuộc kết quả của query hiện tại. Còn trong **một danh sách kết quả tìm kiếm theo query**, tự thêm Task chỉ vì PATCH success có thể làm hỏng tính đúng của bộ lọc. Test phải phù hợp **owner và semantics của collection**.

## 23. Test `reset` sau nhiều transitions

Reset phải trả **toàn bộ** state về giá trị ban đầu, không chỉ xóa danh sách.

~~~ts
it('reset dọn tasks, filter, selection, load và renames', () => {
  let state = stateWith([taskA, taskB]);

  state = tasksReducer(
    state,
    TaskActions.taskSelected({ id: 't1' }),
  );

  state = tasksReducer(
    state,
    TaskActions.searchTermChanged({
      term: 'angular',
    }),
  );

  state = tasksReducer(
    state,
    TaskActions.showDoneChanged({
      showDone: true,
    }),
  );

  state = tasksReducer(
    state,
    TaskActions.renameStarted({
      id: 't2',
      operationId: 2,
      title: 'RxJS mới',
    }),
  );

  state = tasksReducer(
    state,
    TaskActions.loadStarted({
      requestId: 12,
    }),
  );

  expect(state.tasks.length).toBe(2);
  expect(state.selectedId).toBe('t1');
  expect(state.load.kind).toBe('loading');

  const reset = tasksReducer(
    state,
    TaskActions.reset(),
  );

  expect(reset).toEqual(makeInitialTasksState());
  expect(reset).not.toBe(state);
  expect(reset.tasks).not.toBe(state.tasks);
  expect(reset.filter).not.toBe(state.filter);
  expect(reset.renames).not.toBe(state.renames);

  expect(state.selectedId).toBe('t1');
  expect(state.load.kind).toBe('loading');
});
~~~

### 23.1. Tại sao không chỉ kiểm tra `reset.tasks=[]`?

Nếu `selectedId='t1'` hoặc `renames['t2']` còn sót sau reset, state có metadata không hợp lệ. Test toàn state cho command reset thích hợp hơn việc chỉ so mảng tasks.

### 23.2. Reset không tự hủy HTTP

Nếu một Effect vẫn có GET/PATCH pending, reducer reset state nhưng **request server chưa chắc bị hủy**. Trong ví dụ, các outcome cũ sẽ bị bỏ nếu không còn trạng thái `loading/saving` hợp lệ. Tuy nhiên phải có **Effects test** để chứng minh hủy subscription hoặc tránh dispatch outcome cũ khi session thay đổi.

### 23.3. NgRx Store root và đăng xuất

Nếu state chứa dữ liệu liên quan user, logout cần action reset đúng tất cả features/caches hoặc thay provider scope. Reducer unit test cho `reset` là một phần, nhưng không chứng minh toàn bộ app đã xóa mọi nguồn dữ liệu nhạy cảm.

## 24. Kiểm thử purity và tính deterministic

Một reducer thuần có tính chất: với cùng state/action hợp lệ, **kết quả về mặt giá trị** phải như nhau dù được gọi ở hai thời điểm khác nhau.

~~~ts
it('cùng state/action cho cùng giá trị state sau', () => {
  const previous = stateWith([taskA, taskB]);
  const action = TaskActions.taskToggled({
    id: 't1',
  });

  const first = tasksReducer(previous, action);
  const second = tasksReducer(previous, action);

  expect(first).toEqual(second);

  // Hai lần được chạy độc lập từ previous, không mutate.
  expect(previous.tasks[0].done).toBeFalse();
});
~~~

### 24.1. Không bắt hai kết quả mới có cùng reference

~~~ts
expect(first).toEqual(second);
~~~

là assertion đúng để xác minh deterministic **value**. Hai lần reducer chạy từ cùng state và cùng action có thể tạo **hai object mới khác reference**:

~~~ts
expect(first).not.toBe(second);
~~~

Với implementation này, assertion reference khác có thể đúng, nhưng nó không phải bản chất của “purity”; đừng gắn hợp đồng performance không cần thiết vào test nếu không có yêu cầu.

### 24.2. Ví dụ reducer không thuần vì đồng hồ

~~~ts
// Sai: kết quả phụ thuộc thời điểm chạy.
on(TaskActions.loadSucceeded, (state, action) => ({
  ...state,
  load: {
    kind: 'ready',
    fetchedAt: Date.now(),
  },
}))
~~~

Một lần replay action có thể cho timestamp khác. Cách đúng của ví dụ:

~~~ts
on(TaskActions.loadSucceeded, (state, action) => ({
  ...state,
  load: {
    kind: 'ready',
    fetchedAt: action.fetchedAt,
  },
}))
~~~

Đây chỉ là phần minh họa cách dùng timestamp; **handler thực tế còn phải kiểm tra `requestId` và cập nhật tasks**, như implementation ở mục 5.

### 24.3. Không tạo ID ngẫu nhiên trong reducer

~~~ts
// Sai:
const task = {
  ...action.task,
  id: crypto.randomUUID(),
};
~~~

ID cần được tạo ở boundary phù hợp (user command creator/effect/backend) rồi đưa vào action, để cùng action có kết quả deterministic. Không sửa IDs khi reducer đã nhận payload có ID ổn định.

### 24.4. Không gọi HTTP, subscribe, dispatch hay log dữ liệu nhạy cảm

Reducer được Store gọi khi mỗi action được xử lý. Bất kỳ side effect nào trong reducer có thể bị lặp khi replay/devtools/time-travel hoặc làm test phụ thuộc môi trường. Ngoài ra, không log raw auth tokens/PII từ action. Đưa HTTP, analytics và timing sang Effects/services có policy rõ.

## 25. Bắt lỗi mutation bằng test và `Object.freeze`

Các assertions giữ snapshot giúp nhận ra mutation:

~~~ts
it('taskToggled không sửa object nguồn', () => {
  const previous = stateWith([taskA]);

  const oldTask = previous.tasks[0];
  const oldDone = oldTask.done;
  const oldTags = oldTask.tags;

  const next = tasksReducer(
    previous,
    TaskActions.taskToggled({ id: 't1' }),
  );

  expect(next.tasks[0].done).toBeTrue();
  expect(oldTask.done).toBe(oldDone);
  expect(oldTags).toBe(oldTask.tags);
  expect(next.tasks[0]).not.toBe(oldTask);
});
~~~

### 25.1. Tùy chọn: freeze fixture trước khi truyền vào reducer

~~~ts
function freezeTask(
  item: TaskItem,
): TaskItem {
  Object.freeze(item.tags);
  return Object.freeze(item);
}

it('reducer không ghi vào dữ liệu đã freeze', () => {
  const previous = stateWith([taskA]);

  const frozenTasks = previous.tasks.map(freezeTask);

  const frozenState: TasksState = Object.freeze({
    ...previous,
    tasks: Object.freeze(frozenTasks),
    filter: Object.freeze({ ...previous.filter }),
    load: Object.freeze({ ...previous.load }),
    renames: Object.freeze({ ...previous.renames }),
  });

  const next = tasksReducer(
    frozenState,
    TaskActions.taskToggled({ id: 't1' }),
  );

  expect(next.tasks[0].done).toBeTrue();
  expect(frozenState.tasks[0].done).toBeFalse();
});
~~~

Nếu reducer cố gắng mutate object đã freeze trong strict mode, runtime thường ném `TypeError`. Nhưng freeze **không phải** bằng chứng tổng quát cho mọi nhánh: một object nested không freeze vẫn có thể bị sửa. Chỉ dùng freeze khi fixtures/logic đủ đơn giản hoặc đã có helper deepFreeze được kiểm tra kỹ.

### 25.2. Không cần freeze action payload ở mọi test

NgRx có runtime checks như `strictStateImmutability` và `strictActionImmutability` trong môi trường phù hợp. Có thể dùng chúng kết hợp unit tests, nhưng các test nên kiểm tra contract trực tiếp. Tránh biến một bài test reducer thành bài kiểm thử library deep freeze hoặc cấu hình production runtime checks.

### 25.3. Freeze khác readonly TypeScript

`readonly` là type-level; `Object.freeze` là runtime shallow freeze. Không cái nào tự đảm bảo nested data thật sự immutable mọi nơi. Reducer vẫn phải dùng spread/map/filter đúng đường dẫn thay đổi.


## 26. Từ một action sang chuỗi actions: test state transitions có thứ tự

Nhiều lỗi không xuất hiện khi kiểm tra một action riêng lẻ. Ví dụ: load thành công → chọn Task → toggle → bắt đầu rename → xóa Task → nhận rename success cũ. Một reducer đúng phải giữ invariants qua **toàn chuỗi**.

### 26.1. Gọi reducer theo thứ tự, chuyển state sau thành state trước

~~~ts
it('chuỗi hành động duy trì selectedId hợp lệ', () => {
  let state = makeInitialTasksState();

  state = tasksReducer(
    state,
    TaskActions.taskAdded({ task: taskA }),
  );

  state = tasksReducer(
    state,
    TaskActions.taskAdded({ task: taskB }),
  );

  state = tasksReducer(
    state,
    TaskActions.taskSelected({ id: 't1' }),
  );

  expect(state.selectedId).toBe('t1');
  expect(state.tasks.map(item => item.id))
    .toEqual(['t1', 't2']);

  state = tasksReducer(
    state,
    TaskActions.taskToggled({ id: 't1' }),
  );

  expect(state.tasks.find(item => item.id === 't1')?.done)
    .toBeTrue();

  state = tasksReducer(
    state,
    TaskActions.taskRemoved({ id: 't1' }),
  );

  expect(state.tasks.map(item => item.id))
    .toEqual(['t2']);
  expect(state.selectedId).toBeNull();
});
~~~

### 26.2. Test tại checkpoint, không chỉ kết quả cuối

Nếu chỉ assert `state.selectedId===null` ở cuối, một lỗi tạm thời ở action `taskSelected` có thể không được thấy. Kiểm tra sau các bước có nghĩa giúp biết chính xác transition nào sai.

### 26.3. Phân biệt action bị bỏ với state chuyển thành cùng giá trị

Một action có thể dẫn đến giá trị giống trước nhưng vẫn tạo reference mới (ví dụ toggle hai lần). Một action khác được reducer coi là **no-op** và trả reference cũ (chọn cùng ID). Không đánh đồng hai trường hợp này trong test.

## 27. Table-driven tests: nhiều input, một quy tắc

Khi một reducer handler có nhiều nhánh validation giống nhau, bảng test giúp bao phủ mà không copy-paste quá nhiều.

~~~ts
describe('taskSelected - inputs không hợp lệ', () => {
  const cases: readonly {
    readonly id: string;
    readonly label: string;
  }[] = [
    { id: 'missing', label: 'ID không có' },
    { id: '', label: 'ID rỗng' },
    { id: 't-999', label: 'ID ngoài danh sách' },
  ];

  for (const testCase of cases) {
    it(testCase.label + ' là no-op', () => {
      const previous = stateWith([taskA]);

      const next = tasksReducer(
        previous,
        TaskActions.taskSelected({
          id: testCase.id,
        }),
      );

      expect(next).toBe(previous);
    });
  }
});
~~~

### 27.1. Table-driven đúng nghĩa là những ca độc lập

Mỗi case gọi `stateWith` riêng. Không dùng một `let currentState` ở ngoài rồi để case sau nhận state do case trước tạo, trừ khi bạn **đang chủ ý** kiểm thử chuỗi transitions.

### 27.2. Nếu các ca có expected khác nhau

~~~ts
const rows = [
  {
    input: '  angular ',
    expected: 'angular',
  },
  {
    input: 'rxjs',
    expected: 'rxjs',
  },
  {
    input: '   ',
    expected: '',
  },
] as const;

for (const row of rows) {
  it('chuẩn hóa search term thành ' + row.expected, () => {
    const previous = stateWith([taskA]);

    const next = tasksReducer(
      previous,
      TaskActions.searchTermChanged({
        term: row.input,
      }),
    );

    expect(next.filter.term).toBe(row.expected);
  });
}
~~~

### 27.3. Đừng nhồi mọi action vào một `switch` test helper

Test code cũng cần dễ đọc. Nếu helper tạo actions bằng một `switch` rất dài, reviewer phải hiểu **hai implementations** (reducer và test helper) có thể lặp cùng bug. Khi mỗi action có khác biệt nghiệp vụ, giữ test riêng với expected literal rõ.

## 28. Tự kiểm tra invariants sau mỗi action

Một số invariants không phụ thuộc vào action cụ thể:

~~~ts
function expectTasksInvariant(
  state: TasksState,
): void {
  const ids = state.tasks.map(task => task.id);
  const unique = new Set(ids);

  expect(unique.size).toBe(ids.length);

  if (state.selectedId !== null) {
    expect(ids).toContain(state.selectedId);
  }
}
~~~

Dùng sau mỗi transition:

~~~ts
it('không có ID trùng và selected ID mồ côi', () => {
  let state = stateWith([taskA, taskB]);

  const actions = [
    TaskActions.taskSelected({ id: 't1' }),
    TaskActions.taskToggled({ id: 't2' }),
    TaskActions.taskRemoved({ id: 't1' }),
  ];

  for (const action of actions) {
    state = tasksReducer(state, action);
    expectTasksInvariant(state);
  }
});
~~~

### 28.1. Invariant helper không thay assertions cụ thể

Nếu chỉ gọi `expectTasksInvariant(state)`, reducer có thể xóa nhầm cả t1 lẫn t2 mà invariant vẫn đúng — danh sách rỗng không có duplicate hay selected ID mồ côi. Cần kèm assertion **kết quả dự kiến của từng action**.

### 28.2. Property-based testing là một mở rộng

Khi có thư viện sinh dữ liệu như fast-check, có thể tự tạo chuỗi actions và kiểm tra invariants (không có ID trùng, selectedId hợp lệ, không mutation...). Nhưng đây là **tùy chọn**; unit tests deterministic ở các ví dụ đã đủ để nắm nền tảng. Không cần cài thêm thư viện chỉ để kiểm tra vài actions đơn giản.

### 28.3. Cảnh báo với input state bất hợp lệ

`expectTasksInvariant` giả định initial state hợp lệ. Nếu muốn thử reducer tự phục hồi khi nhận state không hợp lệ, phải định nghĩa **hợp đồng phục hồi** riêng; không mặc định mọi reducer tự sanitize tất cả corruption từ bên ngoài.

## 29. Một bộ test bao phủ hành vi chính cần có gì?

Với Task Board, nhóm test nên được đặt theo transition/business rule:

~~~text
tasksReducer
  initial
    ✓ undefined + @@INIT -> initial state
    ✓ unknown action -> same state

  local state changes
    ✓ add task hợp lệ
    ✓ reject duplicate/empty ID
    ✓ toggle đúng ID
    ✓ missing ID no-op
    ✓ tag nested immutable
    ✓ select valid/null
    ✓ remove selection + rename metadata
    ✓ filter patch giữ field còn lại

  remote loading outcomes
    ✓ idle -> loading
    ✓ loading A -> loading B
    ✓ B pending bỏ success/failure A
    ✓ success B -> ready
    ✓ success [] -> ready empty
    ✓ failure B -> error, giữ data cũ
    ✓ retry -> loading mới

  remote writing outcomes
    ✓ renameStarted -> saving, giữ title
    ✓ duplicate same-ID rename -> state no-op
    ✓ different-ID operations độc lập
    ✓ current success -> update Task
    ✓ error -> giữ title, hiện error
    ✓ retry operation mới
    ✓ stale success/failure bị bỏ
    ✓ removed item không bị hồi sinh

  reset/purity
    ✓ reset toàn feature
    ✓ previous state không mutate
    ✓ unchanged branches giữ references
    ✓ deterministic payload timestamp/IDs
~~~

### 29.1. Không nên chỉ đếm số lượng test

Một suite có 50 tests cùng kiểm tra “title đúng sau success” không chắc bao phủ tốt hơn một suite 15 tests phân biệt initial, no-op, stale result, immutable snapshot, error và reset. Chất lượng nằm ở **rủi ro và business rule được kiểm chứng**, không phải số testcase.

### 29.2. Chọn dữ liệu làm hai nhánh có kết quả khác nhau

Nếu muốn test `showDone`, fixture phải có **cả task đã xong và chưa xong**. Nếu muốn test sort theo title/priority, fixture phải khiến hai chế độ trả thứ tự khác. Nếu test guard stale, request IDs phải khác. Test dùng dữ liệu không phân biệt các nhánh có thể pass khi implementation sai.

## 30. Giới hạn: reducer test KHÔNG chứng minh điều gì?

| Điều cần chứng minh | Reducer unit test có chứng minh? | Test phù hợp hơn |
| --- | --- | --- |
| State ban đầu của reducer | Có | `reducer(undefined, initAction)` |
| Payload `taskAdded` được áp dụng đúng | Có | Unit test |
| State cũ không mutate | Có | Snapshot/references/freeze |
| Guard `requestId` bỏ outcome cũ | Có | Unit test |
| Effect có gọi đúng API không | Không | Effect test |
| `switchMap` có hủy HTTP A khi B đến | Không | Effect + HttpTestingController/marble |
| Sau HTTP error Effect có tiếp tục nghe action | Không | Effect test |
| Component OnPush có render đúng không | Không | Angular TestBed DOM test |
| Selector memoization/recomputation | Không trực tiếp | Selector unit test |
| Feature reducer có được register đúng route không | Không | Integration test |
| Backend đã lưu thật chưa | Không | Contract/E2E/integration server test |
| Backend rollback khi client cancel | Không | Backend integration/transaction test |
| Action đã tới Store từ form click chưa | Không | Component Store integration test |
| NgRx Entity adapter invariant | Có thể test qua reducer | Reducer/adapter unit test |

### 30.1. `provideMockStore` có phải cách test reducer không?

`provideMockStore` hữu ích cho component/service cần **giả lập Store selectors/dispatch**. Nhưng khi kiểm tra một reducer thuần, mock Store có thể vô tình khiến test không chạy reducer thật:

~~~ts
// Không phải reducer unit test:
provideMockStore({
  selectors: [{
    selector: selectTasks,
    value: [taskA],
  }],
});
~~~

Code trên cung cấp dữ liệu selector giả. Nó không chứng minh `TaskActions.taskAdded` sẽ làm `tasksReducer` thêm Task đúng.

### 30.2. `MockStore.setState` cũng không gọi reducer thật

Khi bạn gọi `mockStore.setState(nextState)`, bạn đang **đẩy state test** vào MockStore, không kiểm tra outcome từ `reducer(previous, action)`. Đừng dùng nó làm bằng chứng reducer xử lý action chính xác.

### 30.3. Test selectors là bài toán khác

Selector thuần có thể được test bằng projector hoặc gọi selector với root state:

~~~ts
// Ví dụ minh họa:
const selectVisibleTasks = createSelector(
  selectTasks,
  selectFilter,
  (tasks, filter) => tasks.filter(task =>
    filter.showDone || !task.done,
  ),
);
~~~

Test `selectVisibleTasks` xác minh derived list, nhưng không thay test reducer áp dụng `showDoneChanged` cho state đúng.

### 30.4. Signals chỉ là cách đọc state, không thay unit test reducer

~~~ts
// Trong component NgRx Store:
readonly tasks = this.store.selectSignal(selectTasks);
~~~

Khi action đến Store, reducer quyết định state mới và selectors/Signals phản ánh nó. Test `tasksReducer` nên độc lập với Angular Signal scheduling; test UI có thể kiểm tra template đọc Signal đúng trong một suite riêng.

## 31. Request ID không giải quyết mọi xung đột bất đồng bộ

Một tình huống khó hơn GET A vs GET B:

~~~text
t0: GET danh sách bắt đầu, snapshot server có t1.title='Cũ'
t1: PATCH t1 thành công, reducer cập nhật title='Mới'
t2: GET snapshot từ t0 trả về sau PATCH
t3: reducer loadSucceeded đúng requestId
t4: tasks bị set lại title='Cũ'
~~~

Reducer có thể đã kiểm tra `requestId` rất tốt, vì chỉ có **một GET hiện hành**. Nhưng GET ấy vẫn chứa **entity revision cũ hơn mutation**. Do đó cần policy khác nếu app cho phép GET và PATCH song song.

### 31.1. Đoạn test phản chứng

~~~ts
it('minh họa GET snapshot cũ có thể đè PATCH mới', () => {
  const initial = stateWith([taskA]);

  const loading = tasksReducer(
    initial,
    TaskActions.loadStarted({
      requestId: 101,
    }),
  );

  const saving = tasksReducer(
    loading,
    TaskActions.renameStarted({
      id: 't1',
      operationId: 5,
      title: 'Tên mới',
    }),
  );

  const confirmed = tasksReducer(
    saving,
    TaskActions.renameSucceeded({
      id: 't1',
      operationId: 5,
      task: {
        ...taskA,
        title: 'Tên mới',
      },
    }),
  );

  expect(titleOf(confirmed, 't1')).toBe('Tên mới');

  const staleSnapshot = tasksReducer(
    confirmed,
    TaskActions.loadSucceeded({
      requestId: 101,
      tasks: [taskA],
      fetchedAt: 5_000,
    }),
  );

  // Hành vi thực của reducer demo:
  expect(titleOf(staleSnapshot, 't1'))
    .toBe('Học Signals');
});
~~~

Đây là **test phản chứng minh họa một giới hạn đã biết**, không phải expected behavior mong muốn cho một sản phẩm cần conflict handling. Nó cho thấy request ID chỉ giải quyết quyền commit giữa **nhiều GET**, không giải quyết freshness giữa GET và mutation.

### 31.2. Những hướng sửa khi sản phẩm thực sự cần bảo vệ

- Server cung cấp entity version/ETag; reducer chỉ áp dụng entity mới hơn hoặc dùng optimistic concurrency.
- Invalidate/re-fetch có kiểm soát sau mutation với policy không ghi lùi.
- Track local mutation revision và reconcile từng entity trước khi replace.
- Tách normalized entity dictionary khỏi query-result IDs.
- Nếu đơn giản, chặn edit trong lúc GET hoặc ngược lại, nhưng cần UX rõ.

### 31.3. Đừng thêm một assertion “mọi conflict đã được giải quyết” vào reducer cũ

Khi thay đổi policy, phải sửa **model, action payload, reducer, effect coordination và test** nhất quán. Unit test chỉ có giá trị khi expected state phản ánh một contract đã chọn, không phải kỳ vọng không được implementation hỗ trợ.

## 32. Những anti-pattern cần tránh khi viết reducer unit test

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chỉ test `next.tasks.length` | Không phát hiện sửa nhầm item/metadata | Assert ID, object, invariants |
| Không test initial | State thiếu field có thể bị bỏ sót | `undefined + @@INIT` |
| Test ngay qua MockStore | Có thể không chạy reducer thật | Gọi reducer trực tiếp |
| Assert `toEqual` mà không giữ previous | Mutation có thể vượt qua | Snapshot và `toBe/not.toBe` |
| Dùng `toBe` với object được clone hợp lệ | False negative | `toEqual` cho value, `toBe` cho identity |
| Mutate fixture chung giữa tests | Test phụ thuộc thứ tự | Factory/stateWith |
| Truyền lại state initial ở bước 2 | Không kiểm tra chuỗi thật | State sau làm state trước tiếp |
| Không test unknown action | Không biết no-op semantics | Literal unknown type |
| Mọi action đều clone state | Selector tính lại thừa | Guard no-op; test same reference |
| Không test ID missing/duplicate | State có ID trùng, update sai | Edge-case table |
| Dùng `push/splice/sort` trên state array | Mutation snapshot cũ | map/filter/spread |
| Clone array nhưng mutate phần tử cũ | Vẫn phá nested reference | Clone phần tử/field cần sửa |
| Test tag mới nhưng không kiểm tra oldTags | Mutation nested khó thấy | Assert before/after tags refs |
| Load success không kiểm request ID | GET cũ ghi đè mới | Guard + stale test |
| Load error bị chuyển thành ready+[] | UI báo sai “không có kết quả” | Test error distinct |
| Rename success không kiểm operation ID | Response cũ ghi lùi | Guard + stale operation tests |
| Remove không xóa selection | ID mồ côi | Test multi-field transition |
| Rename result làm sống lại item đã xóa | View bị ô nhiễm | Guard existence/owner |
| Dùng `Date.now` trong reducer | Không replay deterministic | Timestamp trong action |
| Dùng random ID trong reducer | State khác mỗi lần chạy | ID từ action |
| Dùng spy HTTP trong reducer test | Sai tầng, test khó hiểu | Effect test riêng |
| Cho rằng reducer guard chặn HTTP | Effect vẫn nghe action | Gate trước HTTP, test Effects |
| Dùng `shareReplay`/`switchMap` trong test reducer | Không kiểm được concurrency thật | RxJS/marble/HTTP test |
| Chỉ test happy path | Missing failures/races | Error, retry, stale, reset |
| Dùng snapshot GET làm global cache phân trang | setAll làm mất pages | Query-key/normalized cache policy |
| Test action type bằng string hardcode | Dễ lệch action creator | Dùng typed action creators |
| Chạy cả app cho một pure reducer | Test chậm, khó isolate lỗi | Unit test thuần |
| Assert exact object reference của two independent runs | Không phải purity | Assert deterministic values |
| Bảo rằng test pass nghĩa backend đã lưu | Sai ranh giới | Contract/E2E/backend test |

### 32.1. Một test “xanh giả” rất điển hình

~~~ts
it('bad test không phát hiện mutation', () => {
  const previous = {
    tasks: [{
      id: 't1',
      done: false,
    }],
  };

  function badToggle(state: typeof previous) {
    state.tasks[0].done = true;
    return state;
  }

  const next = badToggle(previous);

  // Pass, nhưng state trước đã bị hỏng.
  expect(next.tasks[0].done).toBeTrue();
});
~~~

Test tốt phải kiểm tra:

~~~ts
expect(next).not.toBe(previous);
expect(previous.tasks[0].done).toBeFalse();
~~~

Với `badToggle`, cả hai assertions sẽ thất bại, chỉ ra lỗi thật.

### 32.2. “Đã có TypeScript readonly rồi” không thay test

Runtime HTTP payload, thư viện thứ ba hoặc một ép kiểu `as any` vẫn có thể mutate object. `readonly` hỗ trợ compiler, còn unit test xác minh invariants khi thực thi.


## 33. Checklist trước khi chấp nhận một reducer unit test

### 33.1. Chuẩn bị và cấu trúc

1. **Có đúng reducer/function được kiểm thử không?** Hay test chỉ gọi MockStore?
2. **Có test state `undefined` khởi tạo không?**
3. **Có test unknown action giữ nguyên state không?**
4. **Actions dùng creator typed từ `createActionGroup/createAction` chứ?**
5. **Fixtures có giá trị cố định, không phụ thuộc thời gian/random/network không?**
6. **Mỗi test có state fixture mới, không phụ thuộc thứ tự test trước không?**
7. **Tên test có nói được hành vi given–when–then không?**
8. **Khi test chuỗi, bước sau nhận đúng state sau của bước trước không?**
9. **Có giữ expected values độc lập với implementation không?**
10. **Có test những action phát sinh từ nghiệp vụ thật thay vì chỉ một happy path không?**

### 33.2. Giá trị và trạng thái

11. **Sau action, các field thay đổi đúng giá trị không?**
12. **Field liên quan như selectedId được dọn đồng thời khi xóa không?**
13. **Một payload rỗng thành công có thành `ready` chứ không phải error/idle không?**
14. **Loading/error/ready có discriminated union và transition rõ không?**
15. **Filter patch có giữ thuộc tính còn lại không?**
16. **Update theo ID có sửa đúng item và giữ items khác không?**
17. **Thao tác duplicate/missing/invalid có đúng policy không?**
18. **Reset có đưa lại *toàn bộ* state không, không chỉ list rỗng?**
19. **Nếu có entity adapter, IDs/entities/selection có còn nhất quán không?**
20. **Nếu có nhiều operations, metadata theo ID có hoạt động độc lập không?**

### 33.3. Immutability và reference

21. **State cũ sau reducer vẫn nguyên vẹn không?**
22. **Root reference có đổi khi có transition thực không?**
23. **Array/object trên đường dẫn thay đổi có clone đúng mức không?**
24. **Nested array như `tags` có giữ snapshot cũ không?**
25. **Những item không đổi có giữ cùng reference không?**
26. **Những root fields không liên quan có giữ cùng reference không?**
27. **No-op có return same state thay vì clone tất cả không?**
28. **Test có phân biệt `toEqual` (giá trị) và `toBe` (identity) không?**
29. **Có cần freeze fixtures để bắt mutation sớm không?**
30. **Không có side effect trong reducer chứ?**

### 33.4. Async outcome, phạm vi và độ tin cậy

31. **Request ID có được check trước khi nhận load success/failure không?**
32. **Operation ID có được check trước khi nhận rename success/failure không?**
33. **Stale outcome có trả same state không?**
34. **Response đến sau delete có được ngăn hồi sinh item không?**
35. **GET snapshot cũ sau PATCH có policy riêng nếu nghiệp vụ cần không?**
36. **Timestamp/ID được cung cấp từ action thay vì tự tạo trong reducer không?**
37. **Test reducer có tránh tuyên bố đã cancel HTTP không?**
38. **Kiểm thử effect có tách ra nếu phải chứng minh request count/cancel/retry không?**
39. **Test selector/Signal/DOM có được tách đúng tầng không?**
40. **Backend authorization/version/idempotency có được xử lý ngoài reducer không?**

### 33.5. Ma trận các test quan trọng của Task Board

| Given state | Action | Expected state sau | Reference cần kiểm tra |
| --- | --- | --- | --- |
| `undefined` | `@@INIT` | Initial đầy đủ | Giá trị initial |
| Có t1 | Unknown | Không đổi | `next===previous` |
| t1.done=false | Toggle t1 | t1.done=true | t1 clone, item khác giữ |
| Có t1 | Add t2 | t1,t2 | Array mới, t1 giữ |
| Có t1 | Add trùng t1 | Không đổi | Same state |
| t1.tags=[angular] | Add tag signals | 2 tags | tags array mới |
| selectedId=t1 | Remove t1 | selectedId=null | Collection mới |
| Filter(showDone=true) | Term changed | Term mới, flag giữ | Filter mới |
| Load idle | Started 1 | Loading 1 | tasks giữ |
| Loading 2 | Success 1 | Không đổi | Same state |
| Loading 2 | Success 2 | Ready + snapshot | New tasks/load |
| Loading 2 | Failed 1 | Không đổi | Same state |
| Loading 2 | Failed 2 | Error, giữ tasks | tasks giữ |
| Saving op41 | Success op40 | Không đổi | Same state |
| Saving op41 | Success op41 | Update title | Item clone, cleanup |
| Saving op41 | Failed op41 | Error, title cũ | tasks giữ |
| Task đã xóa | Success rename muộn | Không hồi sinh | Same state |
| State phức tạp | Reset | Initial đầy đủ | New snapshot |

## 34. Bài tập tự luyện

**Bài 1 — Hàm thuần.** Viết một reducer đơn giản cho `{count:0}` với action `increment/decrement/reset`. Test state trước, action và state sau; đảm bảo previous không bị mutate.

**Bài 2 — Initial state.** Dùng `tasksReducer(undefined,{type:'@@INIT'})`. Viết assertion cho `tasks`, `selectedId`, `filter`, `load` và `renames`.

**Bài 3 — Unknown action.** Với danh sách chứa t1/t2, truyền action type không được đăng ký. Vì sao `toBe(previous)` là assertion mạnh hơn `toEqual(previous)`?

**Bài 4 — Toggle.** Cho t1.done=false, t2.done=true. Gửi `taskToggled(t1)`. Kiểm tra giá trị và reference của root, tasks array, t1, t2, filter.

**Bài 5 — Toggle hai lần.** Viết test reducer toggle t1 hai lần. Giải thích vì sao phải dùng state sau lần 1 làm input của lần 2.

**Bài 6 — ID không tồn tại.** Gửi `taskToggled('missing')`. Vì sao bạn có thể muốn reducer return same state?

**Bài 7 — Duplicate add.** Action thêm Task trùng ID nhưng title khác. State có nên có hai Task cùng ID không? Viết test đúng với policy ví dụ.

**Bài 8 — Nested tag.** Gửi `tagAdded(t1,'signals')`. Viết assertions cho reference root, tasks array, t1, tags, t2 và snapshot trước.

**Bài 9 — Filter.** `filter={term:'rxjs',showDone:true}`, action đổi term sang `' angular '`. Test sau reducer giữ nguyên `showDone` và trim đúng.

**Bài 10 — Select ID.** `selectedId=null`, chọn t1 hợp lệ. Chọn lại t1. Chọn unknown. Test giá trị và no-op references từng bước.

**Bài 11 — Delete selection.** t1 đang được chọn, t2 không được chọn. Sau xóa t1, expected state gì? Có field nào khác ngoài tasks cần sửa?

**Bài 12 — Load success rỗng.** State đang loading request 7. Action `loadSucceeded({requestId:7,tasks:[],fetchedAt:7000})`. Vì sao expected `ready+[]` không phải error?

**Bài 13 — Stale GET.** `loadStarted(1)` rồi `loadStarted(2)`, sau đó success(1). Viết test đảm bảo same state và load vẫn thuộc request 2.

**Bài 14 — Stale failure.** Error của request 1 đến sau lúc request 2 đang loading. Có được ghi `error` vào state mới không? Viết assertion.

**Bài 15 — Retry.** Từ error state, dispatch loadStarted(3), rồi success(3) với taskB. Assert từng checkpoint.

**Bài 16 — Rename started.** Action rename t1 sang title mới. Vì sao title trong collection chưa đổi? State saving gồm những gì?

**Bài 17 — Same-ID rename.** Trong lúc t1 saving operation 41, nhận `renameStarted(t1,op42)`. Reducer no-op có chứng minh không có HTTP PATCH thứ hai không? Cần test gì nữa?

**Bài 18 — Response đảo thứ tự.** Operation 41 failed, operation 42 started, rồi success 41 tới muộn. Test guard `operationId` và outcome hợp lệ của 42.

**Bài 19 — Response sau remove.** t1 đang saving, user remove t1, success t1 tới. Assert danh sách và state metadata để không “hồi sinh” Task.

**Bài 20 — Reset.** Tạo state có tasks, selection, filter, error và rename pending. Dispatch reset. Kiểm tra toàn state với initial.

**Bài 21 — Determinism.** Viết test gọi cùng reducer hai lần từ cùng state/action. Vì sao so `toEqual` là mục tiêu chính, còn `toBe` giữa hai next objects không phải yêu cầu purity?

**Bài 22 — Freeze.** Freeze nested `tags` rồi thử action tagAdded. Implementation đúng cần làm gì để không ghi vào object đã freeze?

**Bài 23 — Test phản chứng.** GET snapshot bắt đầu trước khi PATCH thành công; sau PATCH, GET cũ trả về nhưng `requestId` vẫn hợp lệ. Điều gì xảy ra với reducer demo? Nêu một policy server revision để sửa.

**Bài 24 — Scope test.** Nhóm nào cần pure reducer test, nhóm nào cần Effects/HttpTestingController, nhóm nào cần component TestBed: (a) filter changed, (b) HTTP cancel, (c) DOM OnPush, (d) stale action guard?

**Bài 25 — Table-driven.** Viết 3 test cases cho action `taskSelected` với ID rỗng, unknown và ID hợp lệ. Nêu expected reference và selectedId.

**Bài 26 — Invariant.** Tạo helper kiểm tra không có Task ID trùng và selectedId thuộc danh sách. Chạy helper sau chuỗi Add–Select–Toggle–Remove, nhưng thêm assertions cụ thể để test không “xanh giả”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `increment` trả object mới với `count+1`, `decrement` trừ 1 theo contract, `reset` về initial; previous giữ nguyên.
2. `tasks=[]`, `selectedId=null`, filter rỗng/showDone false, load idle, renames trống.
3. Unknown action hợp lệ phải trả **cùng state reference**; `toEqual` không phát hiện clone không cần thiết.
4. Root/tasks/t1 mới; t2 và filter giữ reference. Previous t1.done vẫn false.
5. State sau lần 1 làm input lần 2. Truyền initial cả hai lần chỉ test một toggle lặp lại.
6. Không có gì thay đổi; same reference giảm notify/recomputation và diễn đạt no-op.
7. Không trùng ID theo ví dụ: state giữ một t1, action thứ hai return previous.
8. Root/tasks/t1/tags tạo reference mới; t2 giữ reference; oldTags vẫn chỉ có 'angular'.
9. Filter sau là `{term:'angular',showDone:true}`; root/filter mới, tasks giữ reference.
10. Chọn t1 → selectedId=t1; chọn lại t1 → same state; chọn unknown → same state theo policy.
11. Tasks còn t2, selectedId=null; rename metadata t1 cũng được dọn nếu có.
12. Thành công rỗng có `load={kind:'ready',fetchedAt:7000}` và `tasks=[]`; error là outcome khác.
13. Success1 bị bỏ, `next===loading2`, `load.requestId===2`.
14. Không; stale failure return same state, vẫn loading request2.
15. Error→loading(3)→ready với taskB, assert load kind/ID và tasks sau từng action.
16. Demo non-optimistic: title confirmed giữ nguyên; `renames[t1]={kind:'saving',operationId,submittedTitle}`.
17. Không: Effect vẫn có thể nghe action và gửi HTTP. Cần gate/filter trước HTTP và test request count bằng HttpTestingController.
18. Success41 không còn quyền commit khi saving42; return same state. Success42 được áp dụng.
19. Sau remove t1, saving metadata xóa; late success không thêm t1; same state.
20. Dùng `expect(reset).toEqual(makeInitialTasksState())`, đồng thời assert state trước không mutate.
21. Cùng inputs → cùng **giá trị** output; các lần clone có thể tạo references riêng.
22. Dùng `tasks.map` tạo Task mới và `tags:[...oldTags,newTag]`; không `push` vào array cũ.
23. Request ID chỉ phân biệt GETs; stale GET có thể ghi lùi title. Sửa bằng entity version/ETag, invalidation hoặc reconciliation theo revision.
24. Reducer: (a), (d); Effects/HTTP: (b); component DOM: (c).
25. Rỗng/unknown không có trong list → same state; t1 tồn tại → new state có selectedId=t1.
26. Helper kiểm tra uniqueness và selection hợp lệ, nhưng cần assert chính xác IDs/flags theo từng action để tránh reducer xóa hết data mà test vẫn pass.

</details>

## 35. Tham khảo và lưu ý khi áp dụng

Các APIs được minh họa theo cách dùng phổ biến của NgRx Store và Angular hiện đại. Khi triển khai trong dự án, đối chiếu major version đã cài:

- [NgRx Store guide – Reducers](https://ngrx.io/guide/store/reducers): cấu trúc reducer, `createReducer`, `on` và bất biến.
- [NgRx Store guide – Actions](https://ngrx.io/guide/store/actions): `createAction`, `createActionGroup`, `props`, `emptyProps`.
- [NgRx Store API – createReducer](https://ngrx.io/api/store/createReducer): hợp đồng đầu vào/đầu ra reducer.
- [NgRx Store guide – Runtime checks](https://ngrx.io/guide/store/configuration/runtime-checks): phát hiện state/action mutation và các ràng buộc runtime.
- [NgRx Store guide – Testing](https://ngrx.io/guide/store/testing): phân biệt reducer, selector, Store/Effects testing.
- [Angular testing](https://angular.dev/guide/testing): khi nào cần TestBed và component integration tests.
- [RxJS API](https://rxjs.dev/api): operator `switchMap` và các cơ chế hủy/luồng để test ở tầng Effects.

Ví dụ Task Board sử dụng dữ liệu giả định, ID ổn định và timestamps cố định để dễ unit test. Reducer demo chưa giải quyết toàn bộ xung đột GET snapshot cũ vs PATCH đã xác nhận, multi-query cache, phiên user hay server revisions. Những giới hạn này được nêu rõ để người học **không hiểu nhầm reducer test pass là toàn hệ thống đã nhất quán**.

Theo phạm vi bước viết nội dung, bài cung cấp mã và test minh họa có giải thích, nhưng **không chạy vòng Content QA/refactor chuyên môn hoặc build/test trên repository**; bước kiểm tra chuyên môn sau đó sẽ đánh giá tính tương thích phiên bản, yêu cầu nghiệp vụ và khả năng tích hợp cụ thể.

## 36. Tổng kết

- **Reducer unit test luôn bắt đầu từ bộ ba: state trước → action → state sau.** Gọi trực tiếp `tasksReducer(previous, action)`, không cần `TestBed` hay MockStore.
- **Test initial state** bằng `undefined + init action`; test unknown action phải trả state cũ nguyên reference.
- **Test giá trị và bất biến cùng lúc.** `toEqual` cho cấu trúc, `toBe/not.toBe` cho identity; giữ snapshot cũ để phát hiện mutation.
- **Kiểm tra structural sharing đúng mức.** Chỉ item/nhánh được sửa có reference mới; không clone những phần không thay đổi.
- **No-op cũng là hành vi cần test.** ID thiếu, duplicate, cùng value hoặc stale outcome nên trả lại state hiện hành nếu policy yêu cầu.
- **Một action có thể sửa nhiều state fields liên quan.** Xóa Task đang chọn phải đồng thời dọn selection và metadata liên quan.
- **Dùng union cho status.** `idle/loading/ready/error` có ý nghĩa khác nhau; GET trả `[]` thành công không phải lỗi.
- **Guard kết quả bất đồng bộ bằng identity.** `requestId` loại GET outcome cũ, `operationId` loại rename outcome cũ — nhưng không thay thế version/reconciliation giữa GET và PATCH.
- **Reducer phải thuần.** Timestamp, ID, response lấy từ action; không gọi `Date.now`/`Math.random`/HTTP/dispatch trong reducer.
- **Bảo vệ response đến sau delete.** Không để outcome cũ tự thêm lại entity vào danh sách hiện hành.
- **Kiểm tra nhiều bước và dữ liệu biên.** Unit tests theo chuỗi actions, bảng đầu vào và các invariants; tránh chỉ assert kết quả cuối.
- **Không kết luận vượt phạm vi.** Reducer test không chứng minh `switchMap` đã cancel HTTP, Effects còn subscribe sau lỗi, UI OnPush render hay backend đã commit. Những yêu cầu đó cần test khác ở đúng tầng.

Một reducer tốt tạo ra **state mới chính xác, nhất quán, không mutate state cũ và không phụ thuộc vào side effect**. Một bộ unit test tốt biến những đặc tính ấy thành các assertions có thể đọc và lặp lại: từ giá trị khởi tạo, qua từng action, đến các response đến muộn và thao tác không hợp lệ. Đó là nền tảng để tổ chức dòng sự kiện bằng NgRx, RxJS và Angular Signals mà không đánh đổi tính minh bạch của các chuyển đổi trạng thái.
