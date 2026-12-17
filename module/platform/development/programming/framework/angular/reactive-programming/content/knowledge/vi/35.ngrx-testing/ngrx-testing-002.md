# Kiểm tra state đầu vào không bị mutate

## 1. Một reducer trả đúng kết quả vẫn có thể đang phá state cũ

Trong Angular, NgRx Store nhận action, chạy reducer và cung cấp state mới cho selector, Signal, Observable và component. Giả sử màn hình công việc đang hiển thị tác vụ `T01` chưa hoàn thành. Khi người dùng nhấn **Hoàn tất**, ta mong tác vụ ấy có `done = true` mà các tác vụ khác giữ nguyên.

Đoạn code sau có thể cho ra **kết quả trông đúng**:

```ts
// ANTI-PATTERN — không dùng trong reducer thật.
function badToggle(state: BoardState, id: string): BoardState {
  const task = state.entities[id] as { done: boolean };
  task.done = !task.done; // SỬA TRỰC TIẾP object đang thuộc state đầu vào.
  return { ...state };   // Spread ở cấp root không chữa được mutation lồng nhau.
}
```

Sau lời gọi, `result.entities.T01.done` quả thật là `true`. Nhưng **`state.entities.T01.done` cũng đã bị đổi thành `true`**, vì reducer chỉnh sửa chính object của state cũ rồi chỉ sao chép root. Điều này phá khả năng so sánh snapshot, memoization của selector, time-travel debugging và các consumer đang giữ tham chiếu cũ.

Bài thuộc chương **Kiểm thử NgRx** của module **ANGULAR_REACTIVE_PROGRAMMING**. Module học cách tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Trong phạm vi bài này, ta đi sâu vào một hợp đồng nền tảng: **reducer có thể tạo state mới, nhưng không được mutate state hoặc action truyền vào**.

### Sau bài học, bạn có thể

1. Giải thích vì sao reducer NgRx phải là **hàm thuần** và vì sao `{ ...state }` chỉ sao chép nông.
2. Viết fixture có object/array lồng nhau và kiểm tra state đầu vào không đổi sau mọi action.
3. Dùng `Object.freeze` đệ quy đúng phạm vi plain objects/arrays để phát hiện phép ghi trái phép.
4. Kết hợp **snapshot trước/sau** với **reference identity** (`toBe`, `not.toBe`) để tránh test xanh giả.
5. Viết reducer bất biến cho update object, array, map dạng record, cập nhật một entity, thay tags và xóa entity.
6. Kiểm thử **structural sharing**: nhánh thay đổi có tham chiếu mới, nhánh không đổi được tái sử dụng.
7. Kiểm thử cả state và **action payload** không bị reducer sửa, kể cả action đến từ HTTP/Effect.
8. Dùng runtime checks của NgRx như lớp cảnh báo bổ sung, nhưng không dựa duy nhất vào cấu hình chạy của ứng dụng.
9. Phân biệt test reducer thật với `MockStore`/selector test; hiểu tại sao mock không tự chứng minh immutability.
10. Nhận diện giới hạn của `readonly`, `Object.freeze`, `Map`/`Set`, lớp custom, mutation sau khi reducer return và workflow bất đồng bộ.

## 2. Hợp đồng của reducer thuần

NgRx reducer có mô hình:

```ts
type Reducer<State, Action> = (
  currentState: State,
  action: Action,
) => State;
```

Một reducer tốt thỏa ba thuộc tính:

- **Không mutate input:** không sửa field, array, object lồng nhau hoặc payload của action đang nhận.
- **Quyết định được:** với cùng nội dung state và action, cho kết quả tương đương; không tự gọi HTTP, đọc đồng hồ, tạo UUID hoặc cập nhật biến global bên trong reducer.
- **Tạo state mới có chủ đích:** với thay đổi hợp lệ, tạo các object mới cho nhánh thay đổi; với action không liên quan/no-op, có thể trả **chính reference state cũ**.

### Một invariant có thể kiểm thử

Cho state đầu vào `S`, action `A` và kết quả `R = reducer(S,A)`:

```text
Trong mọi đường thực thi:
  S sau reducer === S trước reducer (nội dung sâu)
  A sau reducer === A trước reducer (nội dung sâu)

Nếu action là no-op:
  R === S (cùng reference, khi chính sách reducer quy định no-op)

Nếu action sửa T01:
  R !== S
  R.entities !== S.entities
  R.entities.T01 !== S.entities.T01
  R.entities.T02 === S.entities.T02 (nhánh không đổi)
  R.filters === S.filters   (bộ lọc không đổi)
  R.ids === S.ids           (thứ tự IDs không đổi)
```

**Không nhầm hai câu hỏi:** “state kết quả có đúng không?” và “reducer có phá input không?”. Test chỉ assert `expect(result.entities.T01.done).toBeTrue()` có thể pass ngay cả khi input đã bị sửa.

## 3. Bốn tầng cần kiểm tra

| Tầng | Ví dụ | Lỗi khó thấy |
| --- | --- | --- |
| Primitive field | `state.status='ready'` | Sửa trực tiếp root input. |
| Nested object | `state.filters.keyword='rxjs'` | Copy root nhưng giữ nguyên `filters` và sửa nó. |
| Array và object bên trong array | `state.ids.push('T03')`, `task.tags.push('ngrx')` | Mảng cũ bị sửa; selector không nhận một reference mới. |
| Normalized entity record | `state.entities['T01'].done=true` | Entity cũ bị đổi dù state root được spread. |

Thường cần kiểm tra một tầng thứ năm: **action payload**. Nếu reducer nhận `Load Succeeded` chứa mảng tasks rồi `sort()` trực tiếp trên mảng ấy, action bị sửa trước khi đến tooling, logging hoặc consumer khác.

### Vì sao TypeScript `readonly` chưa đủ?

`readonly` chỉ giúp compiler ngăn những phép gán **được kiểm tra kiểu**. JavaScript runtime không tự đóng băng đối tượng. Một cast `as any`, một thư viện mutable hoặc dữ liệu đọc qua API có thể thay đổi object thật.

### Vì sao dùng `toBe` quan trọng?

`toEqual` so **giá trị**, `toBe` so **tham chiếu** (đối với object). Với selector memoization và Angular `OnPush`/Signal equality, tham chiếu thường là tín hiệu xác định dữ liệu nào đổi. Nếu reducer tạo `{...state}` cho một action no-op, test `toEqual` vẫn xanh nhưng gây tính toán/render lại không cần thiết; `toBe` sẽ lộ ra khác biệt.

## 4. Kịch bản xuyên suốt: Board công việc

Ta có màn hình quản lý tác vụ. Hai công việc ban đầu:

| ID | Tiêu đề | Hoàn thành | Nhãn | Ưu tiên |
| --- | --- | --- | --- | --- |
| T01 | Kiểm thử reducer | Chưa | ngrx, test | high |
| T02 | Viết selector | Rồi | rxjs | low |

Màn hình có bộ lọc `keyword` và `showCompleted`, trạng thái tải từ API và `pendingRequestId` để từ chối phản hồi đến muộn.

### Mô hình TypeScript chỉ đọc

```ts
// board.model.ts
export type Priority = 'low' | 'high';
export type LoadStatus = 'idle' | 'loading' | 'ready' | 'error';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly tags: readonly string[];
  readonly meta: {
    readonly priority: Priority;
    readonly ownerId: string;
  };
}

export interface BoardFilters {
  readonly keyword: string;
  readonly showCompleted: boolean;
}

export interface BoardState {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Task>>;
  readonly filters: BoardFilters;
  readonly status: LoadStatus;
  readonly pendingRequestId: string | null;
  readonly error: string | null;
}

export const INITIAL_BOARD_STATE: BoardState = {
  ids: [],
  entities: {},
  filters: {
    keyword: '',
    showCompleted: true,
  },
  status: 'idle',
  pendingRequestId: null,
  error: null,
};

export const EXAMPLE_TASKS: readonly Task[] = [
  {
    id: 'T01',
    title: 'Kiểm thử reducer',
    done: false,
    tags: ['ngrx', 'test'],
    meta: { priority: 'high', ownerId: 'u1' },
  },
  {
    id: 'T02',
    title: 'Viết selector',
    done: true,
    tags: ['rxjs'],
    meta: { priority: 'low', ownerId: 'u2' },
  },
];
```

**Chọn normalized state** (`ids` + `entities`) để có thể kiểm tra update một entity mà không động tới entity khác. Với một list đơn giản, mảng task thông thường cũng hợp lệ; ở đây normalized shape giúp quan sát structural sharing rõ hơn.

## 5. Action: mô tả điều xảy ra, không truyền mutable state vào reducer

```ts
// board.actions.ts
import {
  createActionGroup,
  emptyProps,
  props,
} from '@ngrx/store';
import type { Task } from './board.model';

export const BoardPageActions = createActionGroup({
  source: 'Board Page',
  events: {
    'Filter Changed': props<{
      keyword: string;
      showCompleted: boolean;
    }>(),
    'Task Toggled': props<{ id: string }>(),
    'Task Title Updated': props<{ id: string; title: string }>(),
    'Task Tag Added': props<{ id: string; tag: string }>(),
    'Task Removed': props<{ id: string }>(),
    'Load Requested': props<{ requestId: string }>(),
    'Reset': emptyProps(),
  },
});

export const BoardApiActions = createActionGroup({
  source: 'Board API',
  events: {
    'Load Succeeded': props<{
      requestId: string;
      tasks: readonly Task[];
    }>(),
    'Load Failed': props<{
      requestId: string;
      message: string;
    }>(),
  },
});
```

Các action này không chứa cả `BoardState` và không có callback `(state) => ...`. Một ý định như `Task Toggled(id)` chỉ nói **tác vụ nào cần đổi**, reducer giữ quyền xác định transition. `Load Succeeded` mang tasks từ API; reducer phải bảo toàn payload như một **input đọc**, không `sort` hoặc `push` vào nó.

## 6. Reducer chuẩn: thay đúng nhánh, không sửa state đầu vào

```ts
// board.reducer.ts
import { createReducer, on } from '@ngrx/store';
import { BoardApiActions, BoardPageActions } from './board.actions';
import {
  INITIAL_BOARD_STATE,
} from './board.model';
import type {
  BoardState,
  Task,
} from './board.model';

function normalizeText(input: string): string {
  return input.trim().slice(0, 80);
}

function indexTasks(tasks: readonly Task[]): {
  readonly ids: readonly string[];
  readonly entities: Readonly<Record<string, Task>>;
} {
  const ids: string[] = [];
  const entities: Record<string, Task> =
    Object.create(null) as Record<string, Task>;

  for (const task of tasks) {
    if (!/^[A-Za-z0-9_-]+$/.test(task.id)) continue;
    if (Object.hasOwn(entities, task.id)) continue;
    ids.push(task.id);
    // Copy đúng các tầng đã biết của Task;
    // không sort/mutate mảng tasks của action.
    entities[task.id] = {
      ...task,
      tags: [...task.tags],
      meta: { ...task.meta },
    };
  }

  return { ids, entities };
}

export const boardReducer = createReducer(
  INITIAL_BOARD_STATE,

  on(BoardPageActions.filterChanged, (
    state, { keyword, showCompleted },
  ): BoardState => {
    const normalized = normalizeText(keyword);
    if (state.filters.keyword === normalized &&
        state.filters.showCompleted === showCompleted) {
      return state;
    }
    return {
      ...state,
      filters: { keyword: normalized, showCompleted },
    };
  }),

  on(BoardPageActions.taskToggled, (
    state, { id },
  ): BoardState => {
    const previous = state.entities[id];
    if (!previous) return state;
    return {
      ...state,
      entities: {
        ...state.entities,
        [id]: { ...previous, done: !previous.done },
      },
    };
  }),

  on(BoardPageActions.taskTitleUpdated, (
    state, { id, title },
  ): BoardState => {
    const previous = state.entities[id];
    const normalized = normalizeText(title);
    if (!previous || !normalized ||
        previous.title === normalized) {
      return state;
    }
    return {
      ...state,
      entities: {
        ...state.entities,
        [id]: { ...previous, title: normalized },
      },
    };
  }),

  on(BoardPageActions.taskTagAdded, (
    state, { id, tag },
  ): BoardState => {
    const previous = state.entities[id];
    const normalized = normalizeText(tag);
    if (!previous || !normalized ||
        previous.tags.includes(normalized)) {
      return state;
    }
    return {
      ...state,
      entities: {
        ...state.entities,
        [id]: {
          ...previous,
          tags: [...previous.tags, normalized],
        },
      },
    };
  }),

  on(BoardPageActions.taskRemoved, (
    state, { id },
  ): BoardState => {
    if (!Object.hasOwn(state.entities, id)) return state;
    const entities: Record<string, Task> = {
      ...state.entities,
    };
    delete entities[id]; // Chỉ xóa ở bản sao, không xóa input.
    return {
      ...state,
      ids: state.ids.filter(existing => existing !== id),
      entities,
    };
  }),

  on(BoardPageActions.loadRequested, (
    state, { requestId },
  ): BoardState => {
    if (!requestId ||
        (state.status === 'loading' &&
         state.pendingRequestId === requestId)) {
      return state;
    }
    return {
      ...state,
      status: 'loading',
      pendingRequestId: requestId,
      error: null,
    };
  }),

  on(BoardApiActions.loadSucceeded, (
    state, { requestId, tasks },
  ): BoardState => {
    if (state.status !== 'loading' ||
        state.pendingRequestId !== requestId) {
      return state;
    }
    const { ids, entities } = indexTasks(tasks);
    return {
      ...state,
      ids,
      entities,
      status: 'ready',
      pendingRequestId: null,
      error: null,
    };
  }),

  on(BoardApiActions.loadFailed, (
    state, { requestId, message },
  ): BoardState => {
    if (state.status !== 'loading' ||
        state.pendingRequestId !== requestId) {
      return state;
    }
    return {
      ...state,
      status: 'error',
      pendingRequestId: null,
      error: message,
    };
  }),

  on(BoardPageActions.reset, (): BoardState =>
    INITIAL_BOARD_STATE,
  ),
);
```

**Lưu ý về `Object.hasOwn`:** ví dụ này dùng API JavaScript hiện đại; nếu tsconfig/browser targets cũ không hỗ trợ, thay bằng `Object.prototype.hasOwnProperty.call(entities,id)`. Đừng dùng `id in entities` để bỏ qua cả thuộc tính kế thừa trên prototype. Hàm `indexTasks` còn giới hạn ID theo mẫu chữ/số/gạch và tạo record không có prototype để tránh những khóa nguy hiểm như `__proto__` trong payload. Đây mới là ví dụ về ranh giới dữ liệu; dự án thật vẫn cần schema validation đầy đủ và quy tắc xử lý ID trùng/không hợp lệ được đặc tả rõ.

### Những chỗ cần chú ý

- `filterChanged` tạo `filters` mới, nhưng **tái sử dụng** `ids` và `entities`.
- `taskToggled` tạo record `entities` mới và object của **duy nhất tác vụ được sửa**; các task còn lại không bị copy không cần thiết.
- `taskTagAdded` tạo array `tags` mới; không gọi `push` vào tags cũ.
- `taskRemoved` xóa key của **record copy**, còn `ids` mới được tạo bằng `filter`.
- `loadSucceeded` không mutate `action.tasks`; reducer tạo snapshot entity riêng, kể cả `tags`/`meta` lồng nhau.
- Action lỗi thời trả chính `state`; request mới không được biến đổi dữ liệu cũ chỉ vì status chuyển thành loading.
- `reset` trả một initial state cố định được coi là **bất biến**. Không code nào được mutate constant này; test cần tự tạo fixture mới, không sửa initial constant.

**Đây là state phục vụ kiểm thử immutability**, không phải bài hoàn chỉnh về xác thực payload API, chống race theo workspace hoặc concurrency ở server. Trong sản phẩm thực, response còn cần schema validation và context/session guard trước khi chấp nhận dữ liệu.

## 7. Vì sao shallow spread không bảo vệ object lồng nhau?

```ts
const next = { ...previous };

next !== previous;                 // true
next.entities === previous.entities; // true
next.filters === previous.filters;   // true
```

Toán tử spread sao chép **các thuộc tính ở cấp hiện tại**, không đệ quy qua cây object. Một update như:

```ts
const result = {
  ...state,
  filters: state.filters,
};

// BẤT BIẾN BỊ PHÁ:
(result.filters as { keyword: string }).keyword = 'ngrx';
```

cũng đồng thời sửa `state.filters.keyword` vì hai biến tham chiếu cùng object. Điều cần học là **chỉ sao chép nhánh mà bạn cần cập nhật**, nhưng phải sao chép **tất cả tầng trên đường đến giá trị thay đổi**.

### “Copy mọi thứ” có phải luôn tốt hơn?

Không. `structuredClone(state)` có thể tạo một state độc lập ở runtime, nhưng thường **không phải chiến lược update mặc định của reducer**: nó clone cả nhánh không thay, làm tăng chi phí và phá referential equality không cần thiết, có thể ảnh hưởng memoization/selectors và gặp vấn đề với những giá trị không clone được. Đừng lấy deep clone toàn state để che lấp cách update chưa rõ chủ đích.

## 8. Ba loại assertion bổ sung cho nhau

| Assertion | Kiểm tra | Bắt được lỗi nào? |
| --- | --- | --- |
| **Input unchanged**: snapshot/deep equality | Nội dung `state` và `action` gốc không bị thay. | Mutate root, object lồng, array và payload. |
| **Frozen input**: deep freeze trước reducer | Mọi phép ghi vào plain object/array bị khóa ở runtime, thường ném lỗi trong strict mode. | `push`, `sort`, `splice`, gán field, `delete` vào input frozen. |
| **Structural sharing**: `toBe`/`not.toBe` | Nhánh thay đổi có reference mới, nhánh không đổi giữ reference cũ, no-op trả state cũ. | Copy sai cấp, clone thừa, update không làm selector nhận khác biệt. |

**Không có một assertion đơn lẻ thay thế tất cả.** Deep freeze không chứng minh kết quả đúng nghiệp vụ. Snapshot có thể không bắt một phép mutate rồi phục hồi ngay trước khi return. Identity tests không đảm bảo input không bị sửa. Kết hợp chúng sẽ hiệu quả hơn.

## 9. Tạo fixture độc lập cho mỗi test

Đừng lấy một constant shared, toggle nó rồi để test sau kế thừa dữ liệu đã đổi. Mỗi ca test phải được cấp một **object graph mới**:

```ts
// board.fixture.ts (chỉ dành cho test)
import type { BoardState } from './board.model';

export function freshBoardState(): BoardState {
  return {
    ids: ['T01', 'T02'],
    entities: {
      T01: {
        id: 'T01',
        title: 'Kiểm thử reducer',
        done: false,
        tags: ['ngrx', 'test'],
        meta: { priority: 'high', ownerId: 'u1' },
      },
      T02: {
        id: 'T02',
        title: 'Viết selector',
        done: true,
        tags: ['rxjs'],
        meta: { priority: 'low', ownerId: 'u2' },
      },
    },
    filters: { keyword: '', showCompleted: true },
    status: 'ready',
    pendingRequestId: null,
    error: null,
  };
}
```

Mỗi lần gọi `freshBoardState()` tạo các arrays, records và nested objects khác nhau. Điều này tránh một test vô tình làm bẩn dữ liệu cho test khác.

### Tại sao không mutate `EXAMPLE_TASKS` trong test?

`EXAMPLE_TASKS` ở model là dữ liệu tham khảo dùng chung. Nếu một test viết `EXAMPLE_TASKS[0].tags.push(...)` bằng ép kiểu, test khác có thể nhận fixture thay đổi và hỏng theo thứ tự chạy. Khi test cần thay dữ kiện, hãy tạo bản sao từng tầng có liên quan ngay trong fixture thay vì viết vào constant chung.

## 10. Helper `deepFreezePlain` cho object và array bình thường

`Object.freeze(value)` **chỉ đóng băng cấp hiện tại**. Đóng băng `state` không tự đóng băng `state.entities.T01.tags`. Để bắt nested mutation, dùng helper đệ quy **có giới hạn rõ**:

```ts
// test-freeze.ts
export function deepFreezePlain<T>(
  value: T,
  visited: WeakSet<object> = new WeakSet<object>(),
): T {
  if (value === null || typeof value !== 'object') {
    return value;
  }

  // Dùng WeakSet để xử lý object graph có tham chiếu lặp.
  if (visited.has(value)) return value;
  visited.add(value);

  const prototype = Object.getPrototypeOf(value);
  const isPlain = Array.isArray(value) ||
    prototype === Object.prototype ||
    prototype === null;

  // Không giả vờ rằng freeze một Date/Map/Set/class
  // sẽ chặn được các phương thức mutable chuyên dụng.
  if (!isPlain) return value;

  // Vẫn duyệt children ngay cả khi root đã frozen nông.
  for (const child of Object.values(value)) {
    deepFreezePlain(child, visited);
  }

  Object.freeze(value);
  return value;
}
```

**Hợp đồng:** helper này dùng cho fixture dạng **plain object và array**, có thể gặp object với prototype null. Nó đóng băng các thuộc tính enumerable và các nested values đi qua `Object.values`. Với property qua Symbol/non-enumerable, accessor đặc biệt, typed arrays, `Map`/`Set`, `Date`, DOM nodes hoặc class instance, cần chính sách/test riêng.

### Kiểm tra helper trước khi tin nó

```ts
// test-freeze.spec.ts
import { deepFreezePlain } from './test-freeze';

it('đóng băng sâu object + array trong fixture', () => {
  const fixture = {
    ids: ['T01'],
    entities: {
      T01: { tags: ['ngrx'], meta: { priority: 'high' } },
    },
  };

  deepFreezePlain(fixture);

  expect(Object.isFrozen(fixture)).toBeTrue();
  expect(Object.isFrozen(fixture.ids)).toBeTrue();
  expect(Object.isFrozen(fixture.entities)).toBeTrue();
  expect(Object.isFrozen(fixture.entities.T01)).toBeTrue();
  expect(Object.isFrozen(fixture.entities.T01.tags)).toBeTrue();
  expect(Object.isFrozen(fixture.entities.T01.meta)).toBeTrue();
});

it('không lặp vô hạn trên object graph có reference quay lại', () => {
  const a: { next?: object } = {};
  a.next = a;

  expect(() => deepFreezePlain(a)).not.toThrow();
  expect(Object.isFrozen(a)).toBeTrue();
});
```

**Không dùng JSON serialize/deep clone trên dữ liệu cyclic**; helper freeze dùng WeakSet nên không bị lặp đệ quy trong trường hợp này. Tuy nhiên state/action NgRx thường nên là plain serializable data; một object graph cyclic trong Store vẫn là một dấu hiệu phải xem lại thiết kế.

### Đóng băng nhằm phát hiện lỗi, không phải sửa reducer

`deepFreezePlain(state)` làm phép ghi bất hợp lệ có khả năng ném `TypeError` trong JavaScript strict mode; nó **không biến một reducer mutable thành immutable**. Ở production, đóng băng toàn bộ state có thể tốn chi phí; đây là công cụ kiểm thử và runtime diagnosis, không phải lý do cho phép reducer tiếp tục dùng phép ghi trực tiếp.

## 11. Test reducer bị lỗi: kết quả đúng nhưng input bị mutate

### Version sai để thử “bẫy”

```ts
// broken-reducer.spec.ts
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';
import type { BoardState } from './board.model';

function brokenToggle(state: BoardState, id: string): BoardState {
  const task = state.entities[id] as { done: boolean };
  task.done = !task.done; // Ghi trực tiếp vào object thuộc input.
  return { ...state };   // Root copy không cứu được input.
}

describe('anti-pattern test', () => {
  it('đối chiếu trước/sau bắt mutation dù output đúng', () => {
    const state = freshBoardState();
    const before = structuredClone(state);

    const result = brokenToggle(state, 'T01');

    expect(result.entities.T01.done).toBeTrue(); // Xanh nhưng chưa đủ.
    expect(state).not.toEqual(before);           // Chứng minh đã bị mutate.
  });

  it('frozen nested state làm phép ghi sai bị phát hiện', () => {
    const state = deepFreezePlain(freshBoardState());

    expect(() => brokenToggle(state, 'T01')).toThrow();
  });
});
```

Hai test ở đây dùng để **giảng giải một implementation sai**, nên chúng cố ý assert rằng bug tồn tại. Khi sửa ứng dụng thật, thay các test ấy bằng test mong đợi **không có mutation** (`state===before` về nội dung và reducer không throw trên input frozen).

`structuredClone` chỉ được dùng trong test để tạo **snapshot độc lập** cho plain fixture. Môi trường test cần hỗ trợ API này; với runtime cũ, tạo fixture expected riêng hoặc dùng một helper clone có hợp đồng rõ. Tránh chuyển sang `JSON.parse(JSON.stringify(...))` cho state có `Date`, `undefined`, `Map`, `BigInt` hay class vì nó có thể làm mất thông tin.

### Trong JavaScript không strict thì sao?

Một phép gán vào object frozen có thể **không ném lỗi** trong một số ngữ cảnh không strict. TypeScript module hiện đại thường được biên dịch chạy strict, nhưng bài test mạnh vẫn nên kết hợp **snapshot state không đổi**. Không chỉ dựa vào `toThrow` như một bằng chứng duy nhất trong mọi môi trường.

## 12. Test chuẩn: reducer không mutate frozen input khi toggle task

```ts
// board.reducer.spec.ts
import { boardReducer } from './board.reducer';
import { BoardPageActions, BoardApiActions } from './board.actions';
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';
import type { BoardState } from './board.model';

describe('boardReducer immutability', () => {
  it('toggle T01 không đổi state/action gốc và giữ structural sharing', () => {
    const state = deepFreezePlain(freshBoardState());
    const action = deepFreezePlain(
      BoardPageActions.taskToggled({ id: 'T01' }),
    );
    const beforeState = structuredClone(state);
    const beforeAction = structuredClone(action);

    const next = boardReducer(state, action);

    // 1. Kết quả nghiệp vụ đúng.
    expect(next.entities.T01.done).toBeTrue();
    expect(next.entities.T02.done).toBeTrue();

    // 2. Không mutate bất kỳ input nào.
    expect(state).toEqual(beforeState);
    expect(action).toEqual(beforeAction);
    expect(state.entities.T01.done).toBeFalse();

    // 3. Tạo reference mới đúng đường cần cập nhật.
    expect(next).not.toBe(state);
    expect(next.entities).not.toBe(state.entities);
    expect(next.entities.T01).not.toBe(state.entities.T01);

    // 4. Không clone thừa nhánh không liên quan.
    expect(next.entities.T02).toBe(state.entities.T02);
    expect(next.entities.T01.tags).toBe(state.entities.T01.tags);
    expect(next.entities.T01.meta).toBe(state.entities.T01.meta);
    expect(next.ids).toBe(state.ids);
    expect(next.filters).toBe(state.filters);
  });
});
```

**Điểm dễ bỏ sót:** `next.entities.T01.tags === state.entities.T01.tags` là **hợp lệ ở case toggle** vì tags không đổi và được xem là immutable. Khi action **thay đổi tags**, phải tạo tags array mới. Structural sharing không có nghĩa “không được reuse bất kỳ object con nào”; nó có nghĩa **những object được reuse không bao giờ bị mutate**.

### Điều gì xảy ra nếu viết `state.entities.T01.done = true`?

Do `state.entities.T01` đã frozen, phép ghi sẽ bị phát hiện trong strict mode. Nếu reducer viết vào một array nested như `tags.push`, array đó cũng frozen. Nếu reducer chỉ tạo output đúng nhưng vô tình sửa một nhánh khác trước khi return, `expect(state).toEqual(beforeState)` cho thấy state gốc không còn đúng.

## 13. Test nested array: không được `push`, `sort`, `splice` trực tiếp

```ts
// Bổ sung trong board.reducer.spec.ts
it('thêm tag tạo mảng mới và không sửa tags của input', () => {
  const state = deepFreezePlain(freshBoardState());
  const oldTags = state.entities.T01.tags;
  const beforeState = structuredClone(state);
  const action = deepFreezePlain(
    BoardPageActions.taskTagAdded({
      id: 'T01',
      tag: '  angular ',
    }),
  );

  const next = boardReducer(state, action);

  expect(next.entities.T01.tags).toEqual([
    'ngrx', 'test', 'angular',
  ]);
  expect(next.entities.T01.tags).not.toBe(oldTags);
  expect(state.entities.T01.tags).toEqual(['ngrx', 'test']);
  expect(state).toEqual(beforeState);
  expect(action.tag).toBe('  angular '); // Không sửa action.

  expect(next.entities.T02).toBe(state.entities.T02);
  expect(next.ids).toBe(state.ids);
  expect(next.filters).toBe(state.filters);
});

it('thêm tag đã tồn tại là no-op, không clone state', () => {
  const state = deepFreezePlain(freshBoardState());

  const next = boardReducer(
    state,
    BoardPageActions.taskTagAdded({
      id: 'T01', tag: 'ngrx',
    }),
  );

  expect(next).toBe(state);
  expect(next.entities.T01.tags).toBe(state.entities.T01.tags);
});
```

### Anti-pattern phổ biến

```ts
// SAI:
const task = state.entities[id];
(task.tags as string[]).push(tag);
return { ...state };

// ĐÚNG:
return {
  ...state,
  entities: {
    ...state.entities,
    [id]: { ...task, tags: [...task.tags, tag] },
  },
};
```

`sort()`, `reverse()`, `splice()` đều **mutate array nhận vào**. Với xử lý danh sách:

```ts
// Không sort state.ids hoặc action.tasks trực tiếp.
const orderedIds = [...state.ids].sort();
const orderedTasks = [...action.tasks].sort(
  (a, b) => a.title.localeCompare(b.title),
);
```

Nếu project hỗ trợ `toSorted()`, đây là toán tử array không mutate input. Dù dùng `toSorted()` hay copy rồi `sort()`, test vẫn cần kiểm tra **mảng đầu vào giữ nguyên** sau transition.

## 14. Test nested object: metadata của tác vụ cũng phải bất biến

Task có `meta.priority` và `meta.ownerId`. Khi cập nhật priority theo command, chỉ thay object `meta` của một entity:

```ts
// Minh họa pattern update thuần, có thể dùng cho một case nghiệp vụ khác.
import type { BoardState, Priority } from './board.model';

export function changePriority(
  state: BoardState,
  id: string,
  priority: Priority,
): BoardState {
  const task = state.entities[id];
  if (!task || task.meta.priority === priority) return state;

  return {
    ...state,
    entities: {
      ...state.entities,
      [id]: {
        ...task,
        meta: { ...task.meta, priority },
      },
    },
  };
}
```

```ts
it('thay priority tạo meta mới, giữ meta của state cũ', () => {
  const state = deepFreezePlain(freshBoardState());
  const before = structuredClone(state);
  const next = changePriority(state, 'T01', 'low');

  expect(next.entities.T01.meta.priority).toBe('low');
  expect(state.entities.T01.meta.priority).toBe('high');
  expect(next.entities.T01.meta).not.toBe(state.entities.T01.meta);
  expect(next.entities.T01).not.toBe(state.entities.T01);
  expect(next.entities.T02).toBe(state.entities.T02);
  expect(next.entities.T01.tags).toBe(state.entities.T01.tags);
  expect(state).toEqual(before);
});
```

Trong dự án thật, nếu cập nhật priority là một action NgRx, đưa logic này vào một `on(BoardPageActions.priorityChanged,...)` và test reducer qua action. Ở đây dùng **hàm thuần độc lập** để làm rõ luật clone theo đường dẫn đến field, không giả vờ đã khai báo action `priorityChanged` trong model ở phần 5.

## 15. Test xóa entity: không `delete` trên input record

```ts
// Bổ sung trong board.reducer.spec.ts
it('xóa T01 chỉ tác động bản sao ids và entities', () => {
  const state = deepFreezePlain(freshBoardState());
  const before = structuredClone(state);

  const next = boardReducer(
    state,
    BoardPageActions.taskRemoved({ id: 'T01' }),
  );

  expect(next.ids).toEqual(['T02']);
  expect(next.entities.T01).toBeUndefined();
  expect(next.entities.T02).toBe(state.entities.T02);

  expect(state.ids).toEqual(['T01', 'T02']);
  expect(state.entities.T01.title).toBe('Kiểm thử reducer');
  expect(state).toEqual(before);

  expect(next.ids).not.toBe(state.ids);
  expect(next.entities).not.toBe(state.entities);
  expect(next.filters).toBe(state.filters);
});

it('xóa ID không tồn tại là no-op', () => {
  const state = deepFreezePlain(freshBoardState());
  const next = boardReducer(
    state,
    BoardPageActions.taskRemoved({ id: 'T99' }),
  );
  expect(next).toBe(state);
});
```

**Anti-pattern:** `delete state.entities[id]` hoặc `state.ids.splice(index,1)` sửa input. Đúng là tạo **record mới** rồi delete key trong record copy; tạo array `ids` mới bằng `filter` hoặc hàm update bất biến tương tự.

## 16. Test thay bộ lọc: không chạm danh sách và entity

```ts
// Bổ sung trong board.reducer.spec.ts
it('filterChanged chỉ tạo filters mới', () => {
  const state = deepFreezePlain(freshBoardState());
  const before = structuredClone(state);

  const next = boardReducer(
    state,
    BoardPageActions.filterChanged({
      keyword: '   RxJS   ',
      showCompleted: false,
    }),
  );

  expect(next.filters).toEqual({
    keyword: 'RxJS',
    showCompleted: false,
  });
  expect(next.filters).not.toBe(state.filters);
  expect(next.ids).toBe(state.ids);
  expect(next.entities).toBe(state.entities);
  expect(state.filters.keyword).toBe('');
  expect(state).toEqual(before);
});

it('filterChanged tương đương hiện tại là no-op', () => {
  const state = deepFreezePlain(freshBoardState());
  const next = boardReducer(
    state,
    BoardPageActions.filterChanged({
      keyword: '   ',
      showCompleted: true,
    }),
  );
  expect(next).toBe(state);
});
```

Kiểm thử không chỉ xác nhận filter mới. Nó còn xác nhận **hai nguồn dữ liệu không liên quan** (`ids` và `entities`) giữ nguyên tham chiếu; như vậy các selector phụ thuộc entity không phải tính lại chỉ vì từ khóa giao diện đổi.

## 17. Action payload cũng là input bất biến

Một lỗi thường xuất hiện ở handler tải dữ liệu:

```ts
// SAI: sort trực tiếp mảng do action giữ.
on(BoardApiActions.loadSucceeded, (state, { tasks }) => {
  const sorted = tasks as Task[];
  sorted.sort((a, b) => a.title.localeCompare(b.title));
  // Mảng tasks trong action đã bị thay thứ tự.
  return { ...state, /* ... */ };
});
```

NgRx Actions có thể được nhiều consumer quan sát: reducer khác, Effects, DevTools, logging. Nếu một reducer sửa `tasks`, consumer sau có thể thấy nội dung khác với action gốc. Đừng dùng action payload làm bộ nhớ làm việc mutable. Với payload đã được kiểm tra dữ liệu, tạo output mới hoặc index nó mà **không sửa input**.

### Test chính thức: freeze cả state và action chứa danh sách

```ts
// Bổ sung trong board.reducer.spec.ts
it('loadSucceeded không mutate nested state hoặc action.tasks', () => {
  const state = deepFreezePlain({
    ...freshBoardState(),
    status: 'loading' as const,
    pendingRequestId: 'r1',
  });
  const tasks = [
    {
      id: 'T03',
      title: 'Viết unit test',
      done: false,
      tags: ['ngrx', 'testing'],
      meta: { priority: 'high' as const, ownerId: 'u3' },
    },
    {
      id: 'T04',
      title: 'Đọc selectors',
      done: true,
      tags: ['selector'],
      meta: { priority: 'low' as const, ownerId: 'u2' },
    },
  ];
  const action = deepFreezePlain(
    BoardApiActions.loadSucceeded({ requestId: 'r1', tasks }),
  );
  const beforeState = structuredClone(state);
  const beforeAction = structuredClone(action);

  const next = boardReducer(state, action);

  expect(next.status).toBe('ready');
  expect(next.pendingRequestId).toBeNull();
  expect(next.ids).toEqual(['T03', 'T04']);
  expect(next.entities.T03.title).toBe('Viết unit test');
  expect(next.entities.T04.done).toBeTrue();

  // Bất biến: input không bị thay.
  expect(state).toEqual(beforeState);
  expect(action).toEqual(beforeAction);
  expect(action.tasks.map(task => task.id)).toEqual(['T03', 'T04']);

  // Result có snapshot riêng để consumer không mutate payload sau đó.
  expect(next.ids).not.toBe(state.ids);
  expect(next.entities).not.toBe(state.entities);
  expect(next.entities.T03).not.toBe(action.tasks[0]);
  expect(next.entities.T03.tags).not.toBe(action.tasks[0].tags);
  expect(next.entities.T03.meta).not.toBe(action.tasks[0].meta);
});
```

**Chú ý:** ở ví dụ này `action.tasks` được đóng băng. Nếu reducer gọi `tasks.sort(...)`, `tasks.push(...)` hoặc sửa `task.tags`, nó sẽ bị phát hiện ngay (trong strict mode). Ngay cả khi action không frozen, `expect(action).toEqual(beforeAction)` vẫn bắt thay đổi nội dung còn lại sau reducer.

### Vấn đề sâu hơn: alias giữa action và state kết quả

Nếu reducer chỉ viết:

```ts
const entities = Object.fromEntries(
  action.tasks.map(task => [task.id, task]),
);
```

thì state kết quả và action có thể **chia sẻ cùng object Task**. Đây chưa nhất thiết là mutation ngay tại thời điểm reducer return, nhưng nếu một consumer khác tiếp tục sửa `action.tasks[0]`, state có thể thay đổi ngoài reducer. Bài dùng clone `tags`/`meta` khi xây entity để có **ownership snapshot độc lập ở boundary nhận dữ liệu**. Với model sâu hơn, cần xác định rõ từng tầng nào có thể mutable và dùng validation/immutable update phù hợp, không giả định spread một tầng là “deep copy”.

## 18. Test đường lỗi và response đến muộn: input vẫn nguyên vẹn

Kiểm thử NgRx không chỉ chạy action thành công. Đôi khi reducer xử lý lỗi bằng cách viết trực tiếp `state.error = message` hoặc xóa `state.pendingRequestId` trên input.

```ts
it('loadFailed chỉ đổi status/error trên output, không mutate input', () => {
  const state = deepFreezePlain({
    ...freshBoardState(),
    status: 'loading' as const,
    pendingRequestId: 'r2',
  });
  const before = structuredClone(state);
  const action = deepFreezePlain(
    BoardApiActions.loadFailed({
      requestId: 'r2', message: 'Mạng không khả dụng',
    }),
  );

  const next = boardReducer(state, action);

  expect(next.status).toBe('error');
  expect(next.error).toBe('Mạng không khả dụng');
  expect(next.pendingRequestId).toBeNull();
  expect(next).not.toBe(state);
  expect(next.ids).toBe(state.ids);
  expect(next.entities).toBe(state.entities);
  expect(next.filters).toBe(state.filters);
  expect(state).toEqual(before);
  expect(state.error).toBeNull();
});

it('response r1 đến khi r2 active là no-op, không mutate input', () => {
  const state = deepFreezePlain({
    ...freshBoardState(),
    status: 'loading' as const,
    pendingRequestId: 'r2',
  });
  const before = structuredClone(state);
  const oldAction = deepFreezePlain(
    BoardApiActions.loadSucceeded({
      requestId: 'r1',
      tasks: [],
    }),
  );

  const result = boardReducer(state, oldAction);

  expect(result).toBe(state);
  expect(state).toEqual(before);
  expect(state.pendingRequestId).toBe('r2');
  expect(state.entities.T01.done).toBeFalse();
});
```

**Hai điều kiện khác nhau:** stale action **không được commit**, và reducer **không được mutate** input khi từ chối. Có thể viết một bug kiểu “xóa mảng rồi return state cũ” khiến `result===state` nhưng nội dung state đã bị sửa. Vì vậy `toBe` không đủ: vẫn phải deep-freeze hoặc so snapshot.

## 19. Kiểm tra một chuỗi action, giữ lại snapshot lịch sử

Test một transition đơn lẻ thường bắt được nhiều lỗi. Nhưng một bug đôi khi chỉ xuất hiện sau ba action liên tiếp. Hãy giữ các state quá khứ rồi khẳng định **không state nào bị sửa bởi action sau**.

```ts
// board.history.spec.ts
import { boardReducer } from './board.reducer';
import { BoardPageActions } from './board.actions';
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';

it('các snapshot quá khứ bất biến sau nhiều action', () => {
  const s0 = deepFreezePlain(freshBoardState());
  const s0Before = structuredClone(s0);

  const s1 = deepFreezePlain(boardReducer(
    s0, BoardPageActions.taskToggled({ id: 'T01' }),
  ));
  const s1Before = structuredClone(s1);

  const s2 = deepFreezePlain(boardReducer(
    s1, BoardPageActions.taskTagAdded({
      id: 'T01', tag: 'angular',
    }),
  ));
  const s2Before = structuredClone(s2);

  const s3 = boardReducer(
    s2, BoardPageActions.filterChanged({
      keyword: 'test', showCompleted: false,
    }),
  );

  expect(s0).toEqual(s0Before);
  expect(s1).toEqual(s1Before);
  expect(s2).toEqual(s2Before);
  expect(s0.entities.T01.done).toBeFalse();
  expect(s1.entities.T01.done).toBeTrue();
  expect(s1.entities.T01.tags).toEqual(['ngrx', 'test']);
  expect(s2.entities.T01.tags).toEqual([
    'ngrx', 'test', 'angular',
  ]);
  expect(s3.filters.keyword).toBe('test');

  // Tác vụ T02 chưa từng thay trong chuỗi action.
  expect(s0.entities.T02).toBe(s1.entities.T02);
  expect(s1.entities.T02).toBe(s2.entities.T02);
  expect(s2.entities.T02).toBe(s3.entities.T02);
});
```

**Tại sao freeze mỗi state sau khi nhận?** Nếu action sau sửa reference cũ được chia sẻ, object gốc có thể bị mutation. Bằng cách freeze `s0`, `s1` và `s2`, test tạo rào chắn qua từng transition. Nhưng cần nhớ deepFreeze có thể freeze **cả nhánh được chia sẻ bởi nhiều snapshots**, điều này **đúng và mong muốn** nếu reducer thực sự đối xử các nhánh shared là immutable.

### Không làm test thứ tự-dependent

Mỗi test dùng `freshBoardState()` riêng. Không dùng `let currentState` ở scope module rồi cập nhật qua nhiều `it(...)`. Jasmine/Vitest có thể chạy test khác thứ tự, và một bug sẽ biến thành nhiều failure khó hiểu.

## 20. Kiểm tra tất cả action bằng table-driven test

Ngoài test chi tiết từng action, ta có thể viết một test **đảm bảo tính bất biến đầu vào chung**. Test table cần ghi rõ input hợp lệ cho mỗi action, thay vì ngẫu nhiên gửi toàn action không hợp lệ rồi chỉ nhận no-op.

```ts
// board.immutability-table.spec.ts
import { boardReducer } from './board.reducer';
import {
  BoardApiActions,
  BoardPageActions,
} from './board.actions';
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';
import type { BoardState } from './board.model';

interface Case {
  readonly name: string;
  readonly state: () => BoardState;
  readonly action: () => Parameters<typeof boardReducer>[1];
}

const cases: readonly Case[] = [
  {
    name: 'filterChanged',
    state: freshBoardState,
    action: () => BoardPageActions.filterChanged({
      keyword: 'ngrx', showCompleted: false,
    }),
  },
  {
    name: 'taskToggled',
    state: freshBoardState,
    action: () => BoardPageActions.taskToggled({ id: 'T01' }),
  },
  {
    name: 'taskTitleUpdated',
    state: freshBoardState,
    action: () => BoardPageActions.taskTitleUpdated({
      id: 'T01', title: 'Kiểm thử state',
    }),
  },
  {
    name: 'taskTagAdded',
    state: freshBoardState,
    action: () => BoardPageActions.taskTagAdded({
      id: 'T01', tag: 'angular',
    }),
  },
  {
    name: 'taskRemoved',
    state: freshBoardState,
    action: () => BoardPageActions.taskRemoved({ id: 'T01' }),
  },
  {
    name: 'loadRequested',
    state: freshBoardState,
    action: () => BoardPageActions.loadRequested({
      requestId: 'r2',
    }),
  },
  {
    name: 'loadSucceeded',
    state: () => ({
      ...freshBoardState(),
      status: 'loading',
      pendingRequestId: 'r2',
    }),
    action: () => BoardApiActions.loadSucceeded({
      requestId: 'r2',
      tasks: [{
        id: 'T03', title: 'New', done: false,
        tags: ['new'],
        meta: { priority: 'low', ownerId: 'u3' },
      }],
    }),
  },
  {
    name: 'loadFailed',
    state: () => ({
      ...freshBoardState(),
      status: 'loading',
      pendingRequestId: 'r2',
    }),
    action: () => BoardApiActions.loadFailed({
      requestId: 'r2', message: 'HTTP 503',
    }),
  },
  {
    name: 'reset',
    state: freshBoardState,
    action: () => BoardPageActions.reset(),
  },
];

for (const scenario of cases) {
  it(scenario.name + ' giữ state và action đầu vào', () => {
    const state = deepFreezePlain(scenario.state());
    const action = deepFreezePlain(scenario.action());
    const beforeState = structuredClone(state);
    const beforeAction = structuredClone(action);

    expect(() => boardReducer(state, action)).not.toThrow();
    expect(state).toEqual(beforeState);
    expect(action).toEqual(beforeAction);
  });
}
```

**Lưu ý:** table này kiểm tra tính bất biến cho **đường đi đã nêu**, không tự suy ra mọi nhánh có thể của reducer. Một action có thể có nhánh no-op, nhánh success, nhánh error và nested structure khác nhau. Bổ sung case cho input biên (ID không tồn tại, tag trùng, response cũ) và test nghiệp vụ cụ thể ở các phần khác.

## 21. Test `reset` và initial state không bị biến thành shared mutable singleton

Reducer demo trả `INITIAL_BOARD_STATE` cho action reset. Điều này được phép nếu constant được đối xử **như dữ liệu bất biến**. Test sau phân biệt “trả về initial” với “mutate initial”:

```ts
// board.reset.spec.ts
import {
  INITIAL_BOARD_STATE,
} from './board.model';
import { boardReducer } from './board.reducer';
import { BoardPageActions } from './board.actions';
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';

it('reset trả initial và không mutate state cũ', () => {
  const current = deepFreezePlain(freshBoardState());
  const before = structuredClone(current);

  const result = boardReducer(current, BoardPageActions.reset());

  expect(result).toBe(INITIAL_BOARD_STATE);
  expect(result.ids).toEqual([]);
  expect(result.entities).toEqual({});
  expect(current).toEqual(before);
});

it('đổi state sau reset không được sửa initial constant', () => {
  deepFreezePlain(INITIAL_BOARD_STATE);
  const initialBefore = structuredClone(INITIAL_BOARD_STATE);

  const changed = boardReducer(
    INITIAL_BOARD_STATE,
    BoardPageActions.filterChanged({
      keyword: 'angular',
      showCompleted: false,
    }),
  );

  expect(changed).not.toBe(INITIAL_BOARD_STATE);
  expect(changed.filters).not.toBe(INITIAL_BOARD_STATE.filters);
  expect(INITIAL_BOARD_STATE).toEqual(initialBefore);
  expect(INITIAL_BOARD_STATE.filters.keyword).toBe('');
});
```

**Cẩn trọng:** test `deepFreezePlain(INITIAL_BOARD_STATE)` đóng băng một constant dùng chung, có thể ảnh hưởng những test khác nếu chúng giả định dữ liệu ấy mutable (mà bản thân giả định đã sai). Cách cô lập tốt hơn là đặt initial constant được freeze từ đầu trong module thiết kế immutable, hoặc tạo bản sao fixture cho mọi reducer test không cần chia sẻ mutation.

## 22. Test selector và memoization: mutation có thể làm UI “im lặng”

Selectors trong NgRx thường memoize kết quả dựa trên các input references. Nếu reducer mutate một entity nhưng **trả lại cùng record reference**, một selector có thể giữ kết quả cũ và consumer không nhìn thấy thay đổi như mong đợi.

### Selectors cho Board

```ts
// board.selectors.ts
import {
  createFeature,
  createSelector,
} from '@ngrx/store';
import { boardReducer } from './board.reducer';

export const boardFeature = createFeature({
  name: 'board',
  reducer: boardReducer,
});

export const selectAllTasks = createSelector(
  boardFeature.selectIds,
  boardFeature.selectEntities,
  (ids, entities) =>
    ids.map(id => entities[id]).filter(task => task !== undefined),
);

export const selectVisibleTasks = createSelector(
  selectAllTasks,
  boardFeature.selectFilters,
  (tasks, filters) => {
    const text = filters.keyword.toLocaleLowerCase('vi');
    return tasks.filter(task =>
      (filters.showCompleted || !task.done) &&
      task.title.toLocaleLowerCase('vi').includes(text),
    );
  },
);

export const selectTaskCount = createSelector(
  selectVisibleTasks,
  tasks => tasks.length,
);
```

`selectAllTasks` tạo mảng dẫn xuất từ `ids` và `entities`. Với action chỉ đổi filters, hai references này không đổi nên selector có thể trả lại chính mảng tasks đã memoize. `selectVisibleTasks` cần tính lại khi filters đổi; còn khi action no-op, kết quả của selector thường được reuse.

### Test với reducer thật và state đã freeze

```ts
// board.selectors.spec.ts
import { boardFeature, selectAllTasks, selectVisibleTasks }
  from './board.selectors';
import { boardReducer } from './board.reducer';
import { BoardPageActions } from './board.actions';
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';

it('toggle tạo input reference mới để selector thấy kết quả', () => {
  const before = deepFreezePlain(freshBoardState());
  const rootBefore = { board: before };

  const tasksBefore = selectAllTasks(rootBefore);
  expect(tasksBefore[0].done).toBeFalse();

  const after = boardReducer(
    before,
    BoardPageActions.taskToggled({ id: 'T01' }),
  );
  const rootAfter = { board: after };

  const tasksAfter = selectAllTasks(rootAfter);
  expect(tasksAfter[0].done).toBeTrue();
  expect(tasksAfter).not.toBe(tasksBefore);
  expect(tasksAfter[0]).not.toBe(tasksBefore[0]);
  expect(tasksAfter[1]).toBe(tasksBefore[1]);

  expect(before.entities.T01.done).toBeFalse();
});

it('lọc chỉ đổi filters không buộc selectAllTasks tính lại', () => {
  const before = deepFreezePlain(freshBoardState());
  const rootBefore = { board: before };
  const allBefore = selectAllTasks(rootBefore);
  const visibleBefore = selectVisibleTasks(rootBefore);

  const next = boardReducer(
    before,
    BoardPageActions.filterChanged({
      keyword: 'Viết', showCompleted: true,
    }),
  );

  const allAfter = selectAllTasks({ board: next });
  const visibleAfter = selectVisibleTasks({ board: next });

  expect(allAfter).toBe(allBefore);
  expect(visibleAfter).not.toBe(visibleBefore);
  expect(visibleAfter.map(task => task.id)).toEqual(['T02']);
});
```

**Nguyên tắc:** selector thuần không “sửa hộ” một reducer đã mutate input. Test selectors giúp cho thấy hậu quả của mutation lên cache/memoization, nhưng **test reducer frozen input mới trực tiếp chứng minh điều cần học của bài**.

## 23. NgRx runtime checks: lớp phòng vệ bổ sung

NgRx có các kiểm tra trong runtime nhằm giúp phát hiện mutation và nhiều loại lỗi state/action. Các cờ liên quan:

- `strictStateImmutability`: kiểm tra state không bị sửa trái phép trong luồng NgRx Store.
- `strictActionImmutability`: kiểm tra action/payload không bị mutation.
- `strictStateSerializability`: kiểm tra tính tuần tự hóa của state (khác vấn đề mutation).
- `strictActionSerializability`: kiểm tra tính tuần tự hóa của action (khác vấn đề mutation).

Với NgRx hiện đại, các immutability checks thường được bật mặc định ở môi trường phát triển; **hãy kiểm tra version và cấu hình thực tế**, không suy ra rằng mọi test runner/production build đều bật cùng một bộ kiểm tra.

### Ví dụ cấu hình explicit trong app standalone

```ts
// app.config.ts — minh họa cấu hình NgRx Store.
import type { ApplicationConfig } from '@angular/core';
import { provideStore } from '@ngrx/store';
import { boardReducer } from './board.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(
      { board: boardReducer },
      {
        runtimeChecks: {
          strictStateImmutability: true,
          strictActionImmutability: true,
        },
      },
    ),
  ],
};
```

Khi kết hợp nhiều feature lazy-loaded, runtime checks được cấu hình ở **root Store** và phụ thuộc đời sống providers. Ở codebase dùng `StoreModule.forRoot` thay vì `provideStore`, cấu hình tương đương được truyền cho `forRoot` theo version đang dùng.

### Những gì runtime checks không thay thế

| Có thể giúp phát hiện | Không tự chứng minh |
| --- | --- |
| Ghi vào state/action NgRx bị bảo vệ trong reducer hoặc code path được kiểm tra. | Reducer có đúng quy tắc nghiệp vụ không. |
| `push`/`sort`/gán property vào object hoặc array đã được đóng băng. | State kết quả có reference mới đúng tầng không. |
| Một số mutation xảy ra trong luồng Store của môi trường development. | Một unit test gọi trực tiếp reducer với raw fixture đã được instrument hay chưa. |
| Action payload bị sửa trong những đường đi được theo dõi. | Backend trả schema đúng và người dùng có quyền nhận dữ liệu. |
| Lỗi được phát hiện nhanh trong development. | Mọi hành động ngoài Store ở production luôn bị chặn. |

**Đừng tắt `strictStateImmutability` chỉ để một reducer mutable “chạy được”.** Hãy tìm phép ghi gốc và sửa thành transition bất biến. Bên cạnh đó, bài học vẫn sử dụng `deepFreezePlain` ở unit test để kiểm tra **reducer thật độc lập với config Store**.

## 24. Test meta-reducer tự đóng băng input (tùy chọn)

Nếu một dự án muốn instrument test Store mà không gắn helper vào từng call, có thể thêm một **meta-reducer chuyên test**. Meta-reducer bao quanh reducer gốc, kiểm tra input/action và output tại một boundary:

```ts
// freeze-test.meta-reducer.ts
import type { Action, ActionReducer } from '@ngrx/store';
import { deepFreezePlain } from './test-freeze';

export function freezeDuringTest<S, A extends Action = Action>(
  reducer: ActionReducer<S, A>,
): ActionReducer<S, A> {
  return (state: S | undefined, action: A): S => {
    if (state !== undefined) {
      deepFreezePlain(state);
    }
    deepFreezePlain(action);

    const next = reducer(state, action);
    deepFreezePlain(next);
    return next;
  };
}

// Dùng với kiểu cụ thể trong cấu hình test:
// const metaReducers: MetaReducer<BoardState>[] = [freezeDuringTest];
```

### Test trực tiếp wrapper, không cần Angular TestBed

```ts
// freeze-test.meta-reducer.spec.ts
import { freezeDuringTest } from './freeze-test.meta-reducer';
import type { ActionReducer } from '@ngrx/store';
import { BoardPageActions } from './board.actions';
import { freshBoardState } from './board.fixture';
import type { BoardState } from './board.model';

it('meta-reducer phát hiện reducer mutate nested state', () => {
  const broken: ActionReducer<BoardState> = (state, action) => {
    const current = state ?? freshBoardState();
    if (action.type === BoardPageActions.taskToggled.type) {
      const task = current.entities.T01 as { done: boolean };
      task.done = true; // Cố ý vi phạm.
    }
    return current;
  };
  const guarded = freezeDuringTest(broken);

  expect(() => guarded(
    freshBoardState(),
    BoardPageActions.taskToggled({ id: 'T01' }),
  )).toThrow();
});
```

**Giới hạn:** helper `deepFreezePlain` chỉ áp dụng cho plain object/array như đã định nghĩa. Nếu state dùng `Map`/`Set`/class custom, wrapper không tự phát hiện mọi mutation qua method của những class ấy. Cũng không nên thêm một custom freeze meta-reducer vào toàn ứng dụng chỉ để “thêm bảo mật”; hãy cân nhắc runtime checks sẵn có và chi phí performance của deep freeze.

### Thứ tự meta-reducers quan trọng

NgRx có thể compose nhiều meta-reducers (hydration, logging, instrumentation). Freeze input/output ở nơi khác nhau có thể ảnh hưởng cách một meta-reducer khác cập nhật state. Chính meta-reducers cũng phải tuân thủ bất biến; nếu persistence/hydration ghi trực tiếp vào state, đó vẫn là bug. Test từng boundary cụ thể thay vì mặc định “đã bật meta-reducer là mọi code path an toàn”.

## 25. Vì sao `provideMockStore` không phải test mutation của reducer?

NgRx cung cấp `MockStore` và `provideMockStore` để kiểm thử component/facade dựa trên state giả mà không cần khởi động reducer thật. Điều này rất hữu ích cho **consumer tests** nhưng là lớp kiểm thử khác.

```ts
// board-toolbar.component.spec.ts — ví dụ test mock, không phải reducer.
import { TestBed } from '@angular/core/testing';
import { MockStore, provideMockStore } from '@ngrx/store/testing';
import { BoardPageActions } from './board.actions';
import { freshBoardState } from './board.fixture';

it('MockStore có thể xác nhận action được dispatch', () => {
  TestBed.configureTestingModule({
    providers: [
      provideMockStore({
        initialState: { board: freshBoardState() },
      }),
    ],
  });

  const store = TestBed.inject(MockStore);
  const dispatch = spyOn(store, 'dispatch');

  store.dispatch(BoardPageActions.taskToggled({ id: 'T01' }));

  expect(dispatch).toHaveBeenCalledWith(
    BoardPageActions.taskToggled({ id: 'T01' }),
  );
  // KHÔNG kết luận boardReducer đã chạy.
});
```

Đoạn minh họa này chỉ xác nhận **lệnh dispatch được gọi**. `MockStore` không tự thực thi `boardReducer` khi bạn gọi `dispatch` như một Store thật có reducers được đăng ký. Nếu muốn chứng minh không mutate state đầu vào, hãy **gọi reducer thật** với input frozen hoặc dựng Store integration có `provideStore({board: boardReducer})`.

### `overrideSelector` và `refreshState` kiểm tra thứ khác

Khi test component sử dụng selector, `MockStore.overrideSelector(...)` cho phép cung cấp giá trị giả; `refreshState()` có thể kích hoạt phát lại theo cơ chế của MockStore. Test này chứng minh component **render đúng khi selector trả dữ liệu X**, không chứng minh reducer tạo X một cách bất biến.

### Quy tắc phân tầng

| Test | Dùng gì | Trả lời |
| --- | --- | --- |
| Reducer unit | `boardReducer(state, action)` và deep-frozen fixture | Có mutate state/action input không? |
| Selector unit | `selectAllTasks({board: state})` | Dẫn xuất đúng và memoization theo reference không? |
| Component unit | `provideMockStore`/`overrideSelector` | Component gọi action và render VM đúng không? |
| Store integration | `provideStore` + reducer thật + dispatch | Action đi qua reducer đúng cấu hình runtime không? |
| Effect/HTTP integration | `provideEffects` + `HttpTestingController` | Event async tạo action/result đúng và cancellation/ordering đúng không? |

Chọn test **ngắn nhất có thể chứng minh mệnh đề**. Với đề bài này, unit reducer frozen input là bằng chứng trực tiếp nhất.

## 26. Test store integration: giữ bất biến qua action dispatch

Trong những trường hợp cần kiểm tra cả cấu hình NgRx, có thể dựng Store thật trong `TestBed`.

```ts
// board.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { Store, provideStore } from '@ngrx/store';
import { BoardPageActions, BoardApiActions } from './board.actions';
import { boardReducer } from './board.reducer';
import { boardFeature } from './board.selectors';
import { EXAMPLE_TASKS } from './board.model';

it('Store thật chạy reducer và phát snapshot mới khi toggle', () => {
  TestBed.configureTestingModule({
    providers: [
      provideStore({ board: boardReducer }),
    ],
  });

  const store = TestBed.inject(Store);
  const history: Array<{
    ids: readonly string[];
    T01Done: boolean | undefined;
  }> = [];

  const subscription = store.select(boardFeature.selectBoardState)
    .subscribe(board => {
      history.push({
        ids: board.ids,
        T01Done: board.entities.T01?.done,
      });
    });

  // Khởi đầu là INITIAL_BOARD_STATE: chưa có entity nào.
  store.dispatch(BoardPageActions.loadRequested({ requestId: 'r1' }));
  // Integration test này có thể dispatch API success giả để đi qua reducer thật.
  store.dispatch(BoardApiActions.loadSucceeded({
    requestId: 'r1',
    tasks: EXAMPLE_TASKS,
  }));
  const before = history[history.length - 1];

  store.dispatch(BoardPageActions.taskToggled({ id: 'T01' }));
  const after = history[history.length - 1];

  expect(before.T01Done).toBeFalse();
  expect(after.T01Done).toBeTrue();
  expect(after.ids).toBe(before.ids); // Toggle không thay thứ tự IDs.

  subscription.unsubscribe();
});
```

Ví dụ dùng reducer thật với Store bắt đầu từ `INITIAL_BOARD_STATE` đã đăng ký. Chỉ khi muốn chứng minh **đúng object reference của mọi nhánh** mới cần lưu toàn bộ snapshot trong test; phần 12–19 đã thực hiện kiểm thử đó trực tiếp ở reducer.

**Không nhầm `history` là một hệ thống undo.** Nó lưu giá trị hoặc reference để assert. Nếu reducer mutate object cũ, `history` chứa tham chiếu có thể cũng nhìn dữ liệu đã đổi; đây là lý do test reducer frozen input vẫn cần thiết song song.

## 27. NgRx EntityAdapter: immutable API nhưng vẫn phải test

Với collections normalized lớn, `@ngrx/entity` có `createEntityAdapter` hỗ trợ add/update/remove bất biến ở tầng entity collection.

```ts
// board.entity-variant.ts — biến thể riêng, không thay boardReducer ở phần 6.
import { createEntityAdapter, type EntityState }
  from '@ngrx/entity';
import { createReducer, on } from '@ngrx/store';
import type { Task } from './board.model';
import { BoardPageActions } from './board.actions';

export interface TasksSlice extends EntityState<Task> {
  readonly busy: boolean;
}

export const adapter = createEntityAdapter<Task>({
  selectId: task => task.id,
});

const initial: TasksSlice = adapter.getInitialState({ busy: false });

export const tasksEntityReducer = createReducer(
  initial,
  on(BoardPageActions.taskToggled, (state, { id }) => {
    const task = state.entities[id];
    if (!task) return state;

    return adapter.updateOne({
      id,
      changes: { done: !task.done },
    }, state);
  }),
);
```

`updateOne` tạo collection mới theo contract của adapter khi entity thay đổi; **không tự deep-clone tất cả thuộc tính lồng nhau**. Nếu một action thay tags, cần truyền `changes:{tags:[...oldTags,newTag]}` thay vì `oldTags.push(...)` trước khi gọi adapter.

### Kiểm tra EntityAdapter vẫn không mutate input

```ts
// Test variant, cần import các tên từ block variant phía trên.
import { deepFreezePlain } from './test-freeze';
import { BoardPageActions } from './board.actions';
import { adapter, tasksEntityReducer } from './board.entity-variant';

it('EntityAdapter toggle không mutate input', () => {
  const task = {
    id: 'T01',
    title: 'Kiểm thử reducer',
    done: false,
    tags: ['ngrx'],
    meta: { priority: 'high' as const, ownerId: 'u1' },
  };

  // Ở file variant có thể export factory riêng tạo state từ adapter.
  // Đoạn dưới chỉ minh họa logic cần thực hiện khi adapter đã tồn tại:
  const state = deepFreezePlain(adapter.getInitialState({
    busy: false,
    ids: ['T01'],
    entities: { T01: task },
  }));
  const before = structuredClone(state);
  const after = tasksEntityReducer(
    state,
    BoardPageActions.taskToggled({ id: 'T01' }),
  );

  expect(after.entities.T01?.done).toBeTrue();
  expect(state).toEqual(before);
  expect(state.entities.T01?.done).toBeFalse();
  expect(after.entities).not.toBe(state.entities);
});
```

Đây là **biến thể riêng**, nên file test import `adapter` đã được export ở block trước. Điều cần hiểu là **adapter không loại bỏ trách nhiệm test immutability**, đặc biệt với nested arrays/objects và logic bạn tự viết quanh adapter.

## 28. `Map`, `Set`, `Date` và class instance: `Object.freeze` có giới hạn

Một nguyên nhân gây test xanh giả là tưởng `Object.freeze` chặn được mọi thay đổi của bất kỳ object nào.

```ts
// Test giải thích giới hạn, KHÔNG phải state NgRx được khuyến nghị.
it('Object.freeze(Map) không ngăn method Map.set', () => {
  const map = Object.freeze(new Map<string, number>([
    ['T01', 1],
  ]));

  map.set('T01', 2); // Map internal slots vẫn có thể đổi.
  expect(map.get('T01')).toBe(2);
  expect(Object.isFrozen(map)).toBeTrue();
});

it('Object.freeze(Date) không ngăn setTime', () => {
  const date = Object.freeze(new Date('2026-01-01T00:00:00Z'));
  date.setTime(0);
  expect(date.getTime()).toBe(0);
});
```

`Object.freeze` cấm thay property thông thường của object, nhưng các mutable methods thao tác vào **internal slots** của `Map`/`Set`/`Date` có thể tiếp tục làm thay đổi nội dung. Helper `deepFreezePlain` đã **cố ý bỏ qua** những loại này thay vì tạo cảm giác an toàn giả.

### Có thể dùng `Map`/`Set` trong Store không?

Không phải mọi ứng dụng đều cấm chúng, nhưng state/action NgRx nên ưu tiên **plain serializable data** để dễ debug, time-travel và test. Với danh sách ID, thay `Set<string>` bằng `readonly string[]` hoặc record membership tùy trường hợp; với map entity, dùng `Readonly<Record<string,Task>>` và immutable update. Nếu phải dùng `Map`/`Set`, cần **clone trước mutation** và test semantics chuyên biệt; đừng dựa vào `Object.freeze`.

```ts
// Nếu nghiệp vụ thật sự cần Set:
function addSelection(
  oldSet: ReadonlySet<string>,
  id: string,
): ReadonlySet<string> {
  if (oldSet.has(id)) return oldSet;
  const next = new Set(oldSet);
  next.add(id); // Chỉ mutate Set mới.
  return next;
}
```

Đây là hàm minh họa immutable update của Set, **không tự đảm bảo Set là kiểu state tốt nhất cho NgRx**. Nếu runtime checks/serialization của dự án không cho phép Set, hãy lưu dữ liệu ở dạng phù hợp ngay từ đầu.

### Accessor và class có side effects

Với class chứa getter/setter hoặc Proxy, phép `Object.values` có thể gọi getter, và `Object.freeze` có thể không nêu đủ semantics của một thư viện tùy chỉnh. Trong reducer, tránh đưa object có side effect vào state; test riêng adapter chuyển dữ liệu ngoài về plain object trước khi dispatch.

## 29. Mutation có thể xảy ra **sau** reducer, không chỉ **bên trong**

Giả sử reducer tạo state mới đúng, nhưng trả cùng reference với action payload:

```ts
// Ví dụ nguy cơ aliasing:
const task = action.tasks[0];
const nextState = {
  ...state,
  entities: { ...state.entities, [task.id]: task },
};

// Sau reducer return, code khác vô tình ghi:
// (action.tasks[0] as MutableTask).title = 'Sửa ngầm';
// nextState.entities[task.id].title cũng đổi theo.
```

Một test chỉ so snapshot **ngay sau reducer** có thể bỏ sót tác động đến sau. Test robust có thể kiểm tra:

1. State kết quả không giữ mutable reference thuộc API/action nếu hợp đồng yêu cầu ownership độc lập.
2. Test input và result được freeze ngay sau construction để những code consumer bên ngoài không tự ý sửa.
3. Các state snapshots cũ được giữ nguyên qua chuỗi actions.

### Test snapshot ownership độc lập

```ts
// Bổ sung trong board.reducer.spec.ts
it('output không alias Task/tags/meta do API action giữ', () => {
  const tasks = [{
    id: 'T03',
    title: 'API result',
    done: false,
    tags: ['http'],
    meta: { priority: 'low' as const, ownerId: 'u3' },
  }];
  const state: BoardState = {
    ...freshBoardState(),
    status: 'loading',
    pendingRequestId: 'r1',
  };
  const next = boardReducer(
    deepFreezePlain(state),
    BoardApiActions.loadSucceeded({
      requestId: 'r1', tasks,
    }),
  );

  expect(next.entities.T03).not.toBe(tasks[0]);
  expect(next.entities.T03.tags).not.toBe(tasks[0].tags);
  expect(next.entities.T03.meta).not.toBe(tasks[0].meta);

  // Do result sở hữu bản copy, đổi dữ liệu fake API sau đó
  // không làm giá trị Store bị thay ngầm.
  tasks[0].title = 'Thay đổi nguồn';
  tasks[0].tags.push('late');
  tasks[0].meta.ownerId = 'u9';

  expect(next.entities.T03.title).toBe('API result');
  expect(next.entities.T03.tags).toEqual(['http']);
  expect(next.entities.T03.meta.ownerId).toBe('u3');
});
```

**Phạm vi:** đoạn test cố ý cho fake payload mutable sau reducer để chứng minh object result **độc lập**. Trong production, không nên mutate action thật; test không khuyến khích làm vậy. Nếu response có nested object sâu hơn, `{...task}` và copy riêng `tags`/`meta` của model hiện tại không đủ cho mọi tầng khác—cần schema và cloning policy tương ứng.

### Có cần deep-clone mọi payload không?

Không nhất thiết. Nếu dữ liệu đầu vào đã là immutable value và toàn bộ hệ thống tuân thủ contract, structural sharing có thể được dùng an toàn. Ví dụ bài chọn **copy tại boundary API** để dễ chứng minh ownership và chống mutable producer khác; đó là quyết định thiết kế, không phải luật “mọi reducer bắt buộc deep-clone toàn bộ action”.

## 30. Component Angular Signals: hậu quả thực tế của mutation

NgRx Store có thể cung cấp state qua Observable selectors hoặc `Store.selectSignal`. Một component `OnPush` đọc Signals:

```ts
// board-counter.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { Store } from '@ngrx/store';
import { selectTaskCount } from './board.selectors';
import { BoardPageActions } from './board.actions';

@Component({
  selector: 'app-board-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p data-testid="count">Phù hợp: {{ count() }}</p>
    <button type="button" (click)="toggleFirst()">
      Đổi trạng thái T01
    </button>
  `,
})
export class BoardCounterComponent {
  private readonly store = inject(Store);
  readonly count = this.store.selectSignal(selectTaskCount);

  toggleFirst(): void {
    this.store.dispatch(
      BoardPageActions.taskToggled({ id: 'T01' }),
    );
  }
}
```

Component này **không** mutate `store.selectSignal(...)`. Nó phát một action, reducer quyết định transition. Nếu reducer sửa object cũ rồi trả cùng references, selector có thể không phát hiện dependency thay đổi, dẫn tới giá trị memoized cũ.

### DOM test chỉ hỗ trợ, không thay được frozen reducer test

Một DOM test có thể render count, click button rồi assert count cập nhật. Nhưng:

- Nếu data hiện có thay đổi mà count vẫn bằng nhau (ví dụ toggle khi `showCompleted=true`), test có thể không lộ mutation.
- Nếu một effect ngoài reducer tình cờ làm view render lại, DOM có thể đúng dù state cũ đã bị mutate.
- Nếu test dùng `provideMockStore`, reducer thật hoàn toàn không chạy.

Vì thế, **test reducer đông cứng input** ở phần 12 là kiểm thử trực tiếp nhất; DOM test chỉ kiểm tra sự phối hợp giữa dispatch, selector, Signal và template.

### Không gọi `patchState`/writable update ngoài owner

Với NgRx Store, component dispatch action thay vì sửa state. Với SignalStore, các method dùng `patchState` cũng cần xử lý bất biến tương tự ở state cập nhật. Cả hai mô hình cần **không mutate object được dùng làm input**, cho dù consumer đọc qua Angular Signal hay RxJS Observable.

## 31. Kiểm thử kiểu `readonly` bằng `@ts-expect-error`

Khi có TypeScript type checker, có thể bổ sung một tệp kiểm tra kiểu để phát hiện update sai trước runtime:

```ts
// board.readonly.type-test.ts — chỉ chạy qua TypeScript compiler.
import type { BoardState } from './board.model';

declare const state: BoardState;

// @ts-expect-error: state không cho phép thay filter in-place.
state.filters.keyword = 'ngrx';

// @ts-expect-error: ids readonly không có push().
state.ids.push('T03');

// @ts-expect-error: entity field done readonly.
state.entities.T01.done = true;

// @ts-expect-error: nested tags readonly không có push().
state.entities.T01.tags.push('angular');

// @ts-expect-error: meta field readonly.
state.entities.T01.meta.priority = 'low';
```

Với `tsc --noEmit`, TypeScript báo nếu một `@ts-expect-error` không còn liên quan, ví dụ một type vô tình trở thành mutable. Đây là **kiểm thử hợp đồng kiểu**, không phải kiểm thử runtime; `as any` hoặc JavaScript thuần vẫn có thể vượt compile-time restriction.

**Khác biệt cần nhớ:** `readonly Task[]` không cho gọi `push` trên mảng nhưng không tự bảo đảm mỗi object Task không thể mutate; vì vậy Task fields trong model cũng có `readonly`, và nested `meta`/`tags` được đặt readonly.

## 32. Kiểm thử việc chuẩn bị fixture không làm đổi dữ liệu input

Một nguồn bug khác nằm ở **test setup** chứ không phải reducer:

```ts
// Anti-pattern test setup:
const state = freshBoardState();
const ids = state.ids as string[];
ids.sort(); // Test đã mutate state trước khi gọi reducer.
const result = boardReducer(state, action);
```

Nếu fixture bị thay trước khi test chạy, expectation có thể không còn mô tả điều bạn nghĩ là input. Cần:

- Tạo fixture mới trong từng test.
- Freeze fixture **trước** lời gọi reducer (nếu dùng freeze).
- Không `sort`/`push`/`splice` vào reference có nguồn từ fixture.
- Khi muốn thứ tự khác, dùng `[...fixture.ids].reverse()` để tạo array mới và tạo state object mới theo contract.
- Snapshot đầu vào **trước reducer** và assert đầu vào còn nguyên **sau reducer**.
- Không dùng global mutable `let state` để tái sử dụng giữa nhiều test cases.

### Example: fixture có thứ tự đảo mà không mutate bản gốc

```ts
const original = freshBoardState();
const reversed: BoardState = {
  ...original,
  ids: [...original.ids].reverse(),
};

expect(original.ids).toEqual(['T01', 'T02']);
expect(reversed.ids).toEqual(['T02', 'T01']);
expect(reversed.ids).not.toBe(original.ids);
```

Đoạn này minh họa biến và type cần import từ `board.fixture`/`board.model`. Khi chỉ thay `ids`, hai state có thể chia sẻ entities và filters **nếu coi các object ấy là immutable**.

## 33. Kiểm thử tổ hợp chuỗi action và các invariant

Một reducer có thể đúng với từng action độc lập nhưng sai khi nhận nhiều action theo thứ tự bất thường. Có thể kiểm tra một tập tổ hợp ngắn nhằm bắt **state cũ bị mutate bởi action tiếp theo**:

```ts
// board.sequence.spec.ts
import type { Action } from '@ngrx/store';
import { BoardPageActions } from './board.actions';
import { boardReducer } from './board.reducer';
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';
import type { BoardState } from './board.model';

const steps: readonly Action[] = [
  BoardPageActions.taskToggled({ id: 'T01' }),
  BoardPageActions.taskToggled({ id: 'T02' }),
  BoardPageActions.taskTagAdded({ id: 'T01', tag: 'angular' }),
  BoardPageActions.taskRemoved({ id: 'T02' }),
  BoardPageActions.filterChanged({
    keyword: 'ngrx', showCompleted: false,
  }),
  BoardPageActions.reset(),
];

it('6³ chuỗi action không mutate state/input ở từng bước', () => {
  let checked = 0;

  for (const a of steps) {
    for (const b of steps) {
      for (const c of steps) {
        let state: BoardState = deepFreezePlain(freshBoardState());
        const history: BoardState[] = [state];
        const historySnapshots = [structuredClone(state)];

        for (const action of [a, b, c]) {
          const currentBefore = structuredClone(state);
          const next = deepFreezePlain(boardReducer(state, action));

          expect(state).toEqual(currentBefore);
          history.push(next);
          historySnapshots.push(structuredClone(next));
          state = next;
        }

        for (let i = 0; i < history.length; i++) {
          expect(history[i]).toEqual(historySnapshots[i]);
        }
        checked++;
      }
    }
  }

  expect(checked).toBe(216);
});
```

**6³ = 216** là số tổ hợp xác định với tập sáu action phía trên (có lặp và có trường hợp no-op). Không dùng random không seed để làm test CI khó tái hiện. Kỹ thuật này giúp kiểm tra immutability qua nhiều bước nhưng **không thay thế assertion nghiệp vụ**: một reducer trả state cũ cho mọi action cũng không mutate input, song lại sai về chức năng.

### Khi muốn property-based testing

Với thư viện sinh dữ liệu có seed, có thể sinh action sequences gồm thêm ID lạ, tag trùng, ký tự Unicode, request ID không khớp và kết quả trả chậm; rồi kiểm tra:

```text
Với mỗi transition:
  input state không đổi
  action input không đổi
  no-op trả cùng state
  output tuân type invariants
  IDs và entities nhất quán
  mọi task được giữ immutable
```

Nếu một chuỗi dài fail, sử dụng khả năng **shrinking** để tìm chuỗi ngắn nhất tái hiện lỗi. Không cần property-based library để bắt đầu; một tập case xác định có expected result rõ là nền tảng quan trọng.

## 34. Không mutate trong selector, Effect hoặc component

Tên bài nhấn mạnh state **đầu vào reducer**, nhưng trong ứng dụng NgRx, một object có thể bị mutate ở nơi khác khi consumer giữ reference:

```ts
// ANTI-PATTERN: selector projector sửa array của input.
const badSelector = createSelector(
  boardFeature.selectIds,
  ids => (ids as string[]).sort(),
);

// ANTI-PATTERN: component sửa entity nhận từ Store.
const task = store.selectSignal(selectTaskById)();
(task as { done: boolean }).done = true;

// ANTI-PATTERN: Effect sửa payload của action.
tap(action => {
  (action.tasks as Task[]).sort(compareByName);
});
```

Đây là **pseudocode anti-pattern**; các tên `selectTaskById`, `store` và `compareByName` chưa được định nghĩa trong bài. Mục đích là chỉ ra rằng **tất cả nơi đọc state/action đều phải đối xử với dữ liệu là bất biến**, không chỉ reducer.

### Tách trách nhiệm kiểm thử

- **Reducer tests**: đóng băng state/action, gọi reducer trực tiếp, so kết quả và input.
- **Selector tests**: dùng input frozen, gọi selector; kiểm tra selector không thay array/object của input và tính toán đúng.
- **Effect tests**: phát action frozen vào Actions Observable; kiểm tra Effect không mutate action khi dựng HTTP parameters hoặc map response.
- **Component tests**: cung cấp selectors/Signals readonly, phát DOM events rồi xác nhận component dispatch action; không trực tiếp chỉnh object Store.

Với NgRx, selector nên là phép dẫn xuất thuần; một danh sách được sắp xếp nên dùng `[...ids].sort()` hoặc tạo array mới tương đương. Nếu selector mutate input, reducer có thể hoàn toàn đúng nhưng state vẫn bị phá qua read path.

### Test selector cụ thể: đọc không sửa input

```ts
// board.selectors.spec.ts — thêm vào file test selectors.
import { freshBoardState } from './board.fixture';
import { deepFreezePlain } from './test-freeze';
import { selectVisibleTasks } from './board.selectors';

it('selector đọc frozen state mà không thay thứ tự IDs/tags', () => {
  const state = deepFreezePlain(freshBoardState());
  const before = structuredClone(state);

  const visible = selectVisibleTasks({ board: state });

  expect(visible.map(task => task.id)).toEqual(['T01', 'T02']);
  expect(state).toEqual(before);
  expect(state.ids).toEqual(['T01', 'T02']);
});
```

Nếu selector dùng `state.ids.sort()` hoặc `state.entities[id].tags.push(...)`, freeze input sẽ làm lỗi phát hiện sớm trong strict mode. Nhưng test selectors **không thay thế** test reducer, vì hai đường code này có nhiệm vụ khác nhau.

## 35. Mười tám lỗi phổ biến khi kiểm tra input mutation

### Lỗi 1: Chỉ assert state kết quả

Reducer mutate input rồi trả `{...state}`; result đúng, nhưng snapshot trước đã bị phá. Thêm snapshot input, deep freeze và identity tests.

### Lỗi 2: Chỉ `Object.freeze(state)` ở root

`state.entities.T01.tags` vẫn mutable nếu chưa được freeze đệ quy. Dùng helper sâu đúng phạm vi plain objects/arrays.

### Lỗi 3: So input sau với chính input

`expect(state).toEqual(state)` luôn vô nghĩa. Snapshot phải là **một object độc lập tạo trước lời gọi reducer**, không chỉ hai biến trỏ cùng object.

### Lỗi 4: Chỉ kiểm tra `result !== state`

`{...state}` tạo root reference mới nhưng nested entity có thể đã bị mutate. Test từng reference trên đường update và kiểm tra nội dung input cũ.

### Lỗi 5: Dùng `toEqual` cho action no-op nhưng bỏ `toBe`

Reducer tạo object mới vô ích cho action không đổi; nội dung bằng nhau nhưng memoization bị ảnh hưởng. Với chính sách no-op của bài, assert `result===state`.

### Lỗi 6: `push`/`sort` trực tiếp vào array

`ids.sort()`, `tags.push(...)` hoặc `tasks.splice(...)` làm thay input. Dùng copy array trước khi thao tác hoặc phương thức immutable.

### Lỗi 7: `delete` trực tiếp trên `state.entities`

`delete state.entities[id]` sửa input. Clone record trước, rồi mới delete trên record mới.

### Lỗi 8: Mutate task rồi spread root

`task.done = true; return {...state}` vẫn phá object task thuộc state cũ. Copy entity record và task được thay.

### Lỗi 9: Ghi vào action payload trong reducer

`action.tasks.sort(...)` thay dữ liệu action được consumer khác đọc. Freeze action và snapshot để bắt lỗi.

### Lỗi 10: Tưởng `readonly` là deep freeze runtime

TypeScript chỉ bảo vệ code có type checking; cast `any` có thể bỏ qua. Dùng test runtime cho bất biến.

### Lỗi 11: Tưởng `Object.freeze(new Map())` chặn `Map.set`

Các mutable internal slots không bị bảo vệ như plain field. Chọn data shape serializable phù hợp hoặc test Map/Set riêng.

### Lỗi 12: Tái sử dụng fixture mutable giữa nhiều `it`

Một test làm thay data của test khác. Dùng factory trả object graph mới và không sửa `INITIAL_BOARD_STATE`.

### Lỗi 13: Frozen input nhưng không kiểm tra correctness

Reducer luôn trả state cũ cũng không mutate input, nhưng action hợp lệ không được áp dụng. Kết hợp test kết quả đúng với test input unchanged.

### Lỗi 14: Clone toàn bộ state để né thiết kế update

Deep clone mọi thứ làm mất structural sharing, tăng chi phí và có thể tạo lỗi với dữ liệu không serializable. Clone có chủ đích các nhánh cần update.

### Lỗi 15: Dùng `provideMockStore` và kết luận reducer immutable

MockStore không chạy reducer thật như integration Store. Gọi reducer trực tiếp với frozen fixture.

### Lỗi 16: Chỉ tin runtime checks mặc định

Cấu hình/phiên bản/build khác nhau; unit test reducer gọi trực tiếp có thể không đi qua meta-reducers. Test explicit và xác minh cấu hình đúng.

### Lỗi 17: NgRx EntityAdapter là immutable nên khỏi cần test

Adapter cập nhật collection, nhưng code tự viết quanh nó vẫn có thể mutate tags/meta hoặc payload. Test nested branches và result reference.

### Lỗi 18: Một consumer mutate object sau reducer return

Reducer có thể không mutate ngay nhưng state/action cùng giữ object mutable. Cần quyết định ownership tại boundary dữ liệu và bảo vệ read paths.

## 36. Bài tập thực hành: tìm mutation trong từng ca độc lập

**Dữ kiện chung:** Board có hai tác vụ như phần 4; bộ lọc ban đầu `{keyword:'',showCompleted:true}` và `status='ready'`, `pendingRequestId=null`. Các tình huống dưới đây **độc lập**, mỗi ca tạo `freshBoardState()` mới. Không cộng dồn tags, trạng thái hoàn thành hoặc số lượng tasks giữa các tình huống.

### Ca A — Toggle task bằng cách mutate trước khi copy root

```ts
function toggleBad(state: BoardState, id: string): BoardState {
  const task = state.entities[id] as { done: boolean };
  task.done = !task.done;
  return { ...state };
}
```

**Yêu cầu:** chỉ ra input nào bị mutate, viết test `deepFreezePlain` khiến code lỗi, sửa bằng copy record `entities` và object task, kiểm tra `T02` giữ cùng reference.

### Ca B — Thêm tag bằng `push`

```ts
const task = state.entities.T01;
(task.tags as string[]).push('angular');
return { ...state, entities: { ...state.entities } };
```

**Yêu cầu:** sửa bằng `tags:[...task.tags,'angular']`, tạo object task mới. Assert state cũ chỉ có `['ngrx','test']`, output có `['ngrx','test','angular']`.

### Ca C — Sắp xếp mảng từ API

Action `Load Succeeded(r1)` có hai tasks đầu vào [T04, T03] theo thứ tự đó. Handler dùng `action.tasks.sort(...)`.

**Yêu cầu:** freeze action và state, chứng minh sort trực tiếp làm thay action. Viết lại `[...action.tasks].sort(...)` nếu nghiệp vụ thực sự yêu cầu sort; kiểm tra action vẫn giữ [T04,T03] và output theo thứ tự đã định. Nếu UI chỉ cần sort khi render, cân nhắc selector tạo array mới thay vì sort ở reducer.

### Ca D — Xóa entity bằng `delete state.entities[id]`

**Yêu cầu:** khi xóa T01, output ids chỉ còn T02, input ids vẫn [T01,T02], input entities vẫn chứa T01. T02 object và filters cùng reference; output ids/entities là reference mới.

### Ca E — Action no-op bị clone thừa

Người dùng gửi `Filter Changed({keyword:'   ',showCompleted:true})`. Bộ lọc đã là `keyword=''` và `showCompleted=true`.

**Yêu cầu:** reducer trả **cùng state reference**. Viết test `toBe` và giải thích vì sao `toEqual` không phát hiện clone thừa.

### Ca F — API result bị thay sau reducer

Handler load success đưa trực tiếp `action.tasks[0]` vào `state.entities.T03`. Sau đó API layer sửa `tasks[0].meta.ownerId`.

**Yêu cầu:** xác định bug aliasing; sửa bằng snapshot Task riêng, clone tags/meta theo model, test sau khi sửa payload giả thì output vẫn giữ giá trị cũ.

### Ca G — `Map` bị “đóng băng”

`Object.freeze(new Map([['T01',task]]))` được đưa vào state. Một helper gọi `map.set('T01',newTask)`.

**Yêu cầu:** giải thích vì sao freeze không ngăn `Map.set`; đổi sang normalized record hoặc viết cơ chế immutable Map + test chuyên biệt. Không coi `readonly Map` ở TypeScript là bảo vệ runtime.

### Ca H — Stale error r1 khi r2 active

Board đang `loading` với `pendingRequestId='r2'`. Action `Load Failed({requestId:'r1',message:'timeout'})` đến muộn.

**Yêu cầu:** output phải là chính state đầu vào, không thay status/error và **không mutate bất kỳ field nào**. Test `toBe`, deepFreeze và snapshot input.

### Ca I — Selector tự `sort` state.ids

Selector muốn hiển thị ID theo alphabet nhưng gọi `state.ids.sort()`.

**Yêu cầu:** làm test selector với frozen BoardState, chứng minh lỗi. Sửa bằng `[...ids].sort()` hoặc `ids.toSorted()` theo target JS, kiểm tra state.ids không đổi và output đã sort.

### Ca J — Hai consumer cùng giữ reference entity

Một component đọc `task` và một Effect cũng đọc cùng task. Component ép kiểu rồi sửa `task.done` ngoài Store.

**Yêu cầu:** giải thích vì sao reducer không được đổ lỗi nếu mutation xảy ra trên **read path**; đề xuất test selector/component, thống nhất owner cập nhật bằng action, và dùng runtime checks khi phù hợp.

### Bảng tự đối chiếu

| Ca | Kết quả phải đạt |
| --- | --- |
| A | Input T01 không đổi; output T01 mới; T02 và filters giữ reference. |
| B | Tags input không đổi; tags output là array mới. |
| C | Action payload không bị sort trực tiếp; output theo policy có chủ đích. |
| D | Chỉ delete trên record copy; input entities/ids bất biến. |
| E | No-op trả `same reference`, không clone thừa. |
| F | Không có alias mutable giữa action task và state task. |
| G | `Object.freeze(Map)` không đủ; dùng representation hoặc test riêng. |
| H | Stale failure no-op, status còn loading r2. |
| I | Selector đọc thuần, không mutate array của state. |
| J | Consumer không viết trực tiếp vào entity; cập nhật đi qua action/reducer. |

**Bài tập nâng cao:** mở rộng test table sang các chuỗi `toggle → addTag → remove → reset` và `loadRequested(r1) → loadRequested(r2) → loadSucceeded(r1)`. Giữ các snapshot s0,s1,..., kiểm tra input không đổi sau mọi transition. Thêm test runtime checks trong Store thật nhưng không bỏ unit test frozen reducer.

## 37. Checklist review reducer và test bất biến state

1. **Hợp đồng rõ:** reducer nhận state/action chỉ đọc, trả state; không side effect, không gọi API hoặc thay biến global.
2. **State type sử dụng `readonly`:** bao gồm nested object, arrays, entity fields và metadata.
3. **Action payload được coi là immutable input:** không sort/splice/push hoặc gán field vào action.
4. **Fixture tạo mới mỗi test:** không chia sẻ mutable state qua nhiều `it`.
5. **Đóng băng đủ sâu:** plain object/array lồng nhau, không chỉ root.
6. **Test helper có giới hạn rõ:** `Map`/`Set`/`Date`/class không được bảo vệ tương đương plain object.
7. **Lấy snapshot trước reducer:** snapshot phải độc lập, không lấy cùng reference.
8. **Kiểm tra không throw trên input frozen** đối với reducer đúng.
9. **So input sau reducer với snapshot:** cả state và action không đổi về nội dung.
10. **Assert output nghiệp vụ:** toggle, add tag, filter, remove, load success/failure có kết quả đúng.
11. **Assert đúng reference mới:** root, entity record, entity sửa, nested tags/meta khi thay.
12. **Assert nhánh không đổi reuse reference:** entity khác, filters/ids không liên quan.
13. **No-op trả cùng state:** ID không tồn tại, filter giống nhau, tag trùng, stale result.
14. **Không mutate arrays:** dùng `filter`/`map`/spread, hoặc phương thức immutable phù hợp.
15. **Không mutate nested objects:** clone theo đường dẫn đến field cần update.
16. **Delete chỉ trên bản sao:** không xóa trực tiếp key trong state.entities.
17. **Không clone vô tội vạ:** deep-clone toàn state thường mất structural sharing và tăng chi phí.
18. **Kiểm tra alias API/action:** nested Task/tags/meta trong output có ownership rõ.
19. **Snapshot lịch sử qua nhiều action:** s0/s1 không bị action s2/s3 sửa về sau.
20. **Các action async cũng immutable:** response cũ/failed/loading không được mutate input khi bị từ chối.
21. **Kiểm tra `INITIAL_BOARD_STATE`:** được coi là immutable singleton, không bị test/handler sửa.
22. **NgRx runtime checks có chủ đích:** kiểm tra `strictStateImmutability` và `strictActionImmutability` ở config phù hợp.
23. **Không dựa duy nhất vào runtimeChecks:** direct reducer unit test có thể không đi qua Store/metaReducers.
24. **Meta-reducer test nếu dùng:** freeze đúng vị trí, không làm thay business logic, nhận biết giới hạn.
25. **EntityAdapter vẫn cần test:** nested array/meta và logic dùng adapter có thể sai.
26. **Selector test chỉ đọc input:** không sort/push state arrays trong projector.
27. **Memoization có expected identity:** test selector reuse với state no-op và recalculation khi nhánh thực sự đổi.
28. **MockStore đúng nhiệm vụ:** test component dispatch/render; không dùng làm bằng chứng reducer bất biến.
29. **Store integration dùng reducer thật:** khi test wiring/providers, đăng ký `provideStore` đúng feature.
30. **Kiểm tra TypeScript:** `@ts-expect-error` cho những phép mutate bị cấm, không lạm dụng `any`.
31. **Không dùng TestBed khi không cần:** reducer và pure helpers có thể test rất nhanh không DI.
32. **Chạy chuỗi action xác định:** trường hợp toggle/tag/remove/reset và stale async không phá snapshots cũ.
33. **Không phụ thuộc test order:** tránh global state mutable và clone fixture đúng lúc.
34. **Không lấy `Object.isFrozen` làm toàn bộ chứng cứ:** phải kiểm tra nội dung, output và object identity.
35. **Kiểm tra target/version:** `Object.hasOwn`, `structuredClone`, `toSorted` và NgRx config hợp với TS/JS runtime của project.
36. **Phân quyền và schema ở server:** immutability reducer không xác thực quyền hoặc đảm bảo payload HTTP đúng schema.
37. **Review mọi nơi có quyền đọc state:** reducers, selectors, Effects, components và middleware phải không mutate references chung.

## 38. Tổng kết: kiểm tra input bất biến là một hợp đồng có thể chứng minh

Để kiểm tra **state đầu vào không bị mutate** trong NgRx, đừng chỉ nhìn state sau cùng:

- **Reducer là hàm thuần:** state hiện hành và action là **input đọc**, không phải vùng nhớ để sửa.
- **`{...state}` không phải deep clone:** mọi nhánh được thay đổi phải được copy tới đúng cấp, từ root xuống array/object đích.
- **Deep freeze** giúp phát hiện phép ghi lên plain objects/arrays; cần hiểu giới hạn với `Map`, `Set`, `Date` và các giá trị không phải plain object.
- **Snapshot trước/sau** chứng minh nội dung input giữ nguyên, trong khi **`toBe`/`not.toBe`** chứng minh structural sharing/no-op đúng chính sách.
- **Action payload cũng phải giữ nguyên**; response API là input, không được reducer sort hoặc mutate trực tiếp.
- **Tái sử dụng reference bất biến là đúng:** chỉ nhánh thay đổi cần object mới; clone quá nhiều có thể làm selector memoization mất hiệu quả.
- **Tách test theo tầng:** reducer trực tiếp, selector, MockStore component, Store integration và Effects/HTTP trả lời các câu hỏi khác nhau.
- **Runtime checks hỗ trợ phát hiện lỗi**, nhưng không thay thế test frozen reducer với fixtures có expected outcomes.
- **Kiểm tra nhiều transition liên tiếp** và snapshot lịch sử để bắt các tác động đến muộn hoặc từ tham chiếu dùng chung.
- **Nguyên tắc áp dụng sang SignalStore và Signals:** nguồn dữ liệu đã công khai cho consumer đọc vẫn phải được cập nhật bất biến bởi owner phù hợp; quyền đọc một reference không có nghĩa quyền sửa object bên trong.

### Tài liệu chính thức để đối chiếu phiên bản

- [NgRx Store — khái niệm state, action, reducer và selector](https://ngrx.io/guide/store).
- [NgRx Store — Reducers và immutable state](https://ngrx.io/guide/store/reducers).
- [NgRx Store — Runtime Checks](https://ngrx.io/guide/store/configuration/runtime-checks).
- [NgRx Store — Testing](https://ngrx.io/guide/store/testing).
- [NgRx Store — API `createReducer`](https://ngrx.io/api/store/createReducer).
- [NgRx Store — API `createFeature`](https://ngrx.io/api/store/createFeature).
- [NgRx Store Testing — `provideMockStore`](https://ngrx.io/api/store/testing/provideMockStore).
- [NgRx Entity — adapters và entity state](https://ngrx.io/guide/entity).
- [NgRx ESLint — explicit return type của `on`](https://ngrx.io/guide/eslint-plugin/rules/on-function-explicit-return-type).
- [Angular Signals và change detection](https://angular.dev/guide/signals).
- [TypeScript Handbook — Type Manipulation và `Readonly`](https://www.typescriptlang.org/docs/handbook/2/mapped-types.html).
- [MDN — `Object.freeze()`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze).
- [MDN — `structuredClone()`](https://developer.mozilla.org/en-US/docs/Web/API/Window/structuredClone).

**Nguyên tắc cuối:** một reducer đúng không chỉ tạo ra **state mới đúng giá trị**, mà còn bảo đảm **state và action đầu vào vẫn nguyên vẹn**. Hãy chứng minh điều đó bằng **fixture độc lập, đóng băng sâu, snapshot trước/sau, identity assertions và test các chuỗi action**. Khi hợp đồng ấy được kiểm tra liên tục, Angular Signals, selectors và NgRx Store có thể dựa trên các tham chiếu bất biến để cập nhật giao diện một cách nhất quán, có thể dự đoán và dễ truy vết.
