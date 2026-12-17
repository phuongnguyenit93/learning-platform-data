# Tránh lưu lặp dữ liệu có thể tính bằng computed hoặc selector

> **Chương:** Trạng thái cục bộ  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một màn hình Angular có danh sách công việc, bộ lọc hiện tại, số việc chưa hoàn thành và danh sách việc đang hiển thị. Nếu cả bốn đều là các biến trạng thái có thể ghi, bất kỳ hành động thêm, xóa, hoàn thành hoặc thay bộ lọc nào cũng phải sửa nhiều nơi. Chỉ cần quên cập nhật một biến, giao diện có thể hiện “Còn 3 việc” trong khi danh sách chỉ còn 2 việc.

**Nguyên tắc quan trọng:** lưu những dữ kiện thật sự độc lập, còn những giá trị **tính được một cách xác định từ các dữ kiện đó** nên được *dẫn xuất* bằng `computed()` của Angular Signals hoặc *selector* của NgRx. Với RxJS, cùng ý tưởng được biểu diễn bằng các toán tử như `map` và `combineLatest`. Đây là cách giữ **một nguồn sự thật (single source of truth)**, bảo đảm tính nhất quán và giảm số đường cập nhật cần kiểm thử.

## 1. Thế nào là trạng thái nguồn và trạng thái dẫn xuất?

Xét một danh sách việc có những dữ kiện:

- `tasks`: tập bản ghi thực sự có thể thêm, sửa, xóa.
- `filter`: lựa chọn `'all'`, `'active'` hoặc `'completed'` của người dùng.
- `selectedId`: mã công việc đang được người dùng chọn.

Từ những dữ kiện này, ta **có thể tính**:

- `visibleTasks`: danh sách phù hợp `filter`.
- `pendingCount`: số việc chưa hoàn thành.
- `completedCount`: số việc đã hoàn thành.
- `selectedTask`: bản ghi có `id === selectedId`, hoặc `null` nếu không tồn tại.
- `canClearCompleted`: có công việc hoàn thành nào để xóa hay không.

| Giá trị | Nên lưu? | Lý do |
| --- | --- | --- |
| Danh sách task từ một nguồn có thẩm quyền | Có | Không suy ra được nếu chưa có dữ liệu |
| Bộ lọc do người dùng chọn | Có | Là ý định độc lập của người dùng |
| ID mục được chọn | Có | Không tự suy ra từ danh sách nếu người dùng được chọn |
| Danh sách sau lọc | Thường không | Tính từ `tasks + filter` |
| Tổng số việc chưa hoàn thành | Thường không | Tính từ `tasks` |
| Bản sao object đang chọn | Thường không | Tra từ `tasks + selectedId` |
| Thông báo “đã hết việc” | Không | Tính từ số việc chưa hoàn thành và trạng thái tải |

```mermaid
flowchart LR
    A[State nguồn: tasks] --> C[computed: visibleTasks]
    B[State nguồn: filter] --> C
    A --> D[computed: pendingCount]
    A --> E[computed: selectedTask]
    F[State nguồn: selectedId] --> E
    C --> UI[Template Angular]
    D --> UI
    E --> UI
```

Đường dữ liệu chỉ có một chiều: **hành động nghiệp vụ cập nhật trạng thái nguồn → phép dẫn xuất tính ra góc nhìn → UI đọc**. Một component không tự đặt `pendingCount = 0`, vì giá trị này phải phản ánh nội dung thật của `tasks`.

## 2. Anti-pattern: sao chép state qua nhiều biến ghi được

Đoạn code sau có vẻ dễ hiểu ban đầu:

```ts
import { signal } from '@angular/core';

interface Task {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

const tasks = signal<readonly Task[]>([]);
const pendingCount = signal(0);
const visibleTasks = signal<readonly Task[]>([]);

function addTask(task: Task): void {
  tasks.update(old => [...old, task]);
  pendingCount.update(count => count + 1);
  visibleTasks.set(tasks()); // Sai nếu đang lọc 'completed'.
}
```

Tại đây có ít nhất ba lỗi tiềm ẩn:

1. Nếu một task mới đã hoàn thành, `pendingCount` vẫn tăng sai.
2. Nếu người dùng đang lọc task hoàn thành, `visibleTasks.set(tasks())` hiển thị cả task chưa hoàn thành.
3. Nếu một đường cập nhật khác xóa hoặc chuyển trạng thái task mà không sửa hai signal còn lại, thông tin lệch nhau.

Có thể thêm những `effect()` để mỗi lần `tasks` đổi sẽ gọi `pendingCount.set(...)` và `visibleTasks.set(...)`. Tuy nhiên điều đó **không loại bỏ sự dư thừa**: ta vẫn lưu một kết quả có thể tính, phụ thuộc vào lịch chạy effect và tạo các đường ghi không cần thiết.

### Sửa bằng `computed()`

```ts
import { computed, signal } from '@angular/core';

type TaskFilter = 'all' | 'active' | 'completed';

const tasks = signal<readonly Task[]>([]);
const filter = signal<TaskFilter>('all');

const pendingCount = computed(
  () => tasks().filter(task => !task.completed).length
);

const visibleTasks = computed(() => {
  const items = tasks();
  switch (filter()) {
    case 'active':
      return items.filter(task => !task.completed);
    case 'completed':
      return items.filter(task => task.completed);
    default:
      return items;
  }
});

tasks.set([{ id: 'T-1', title: 'Học Signals', completed: false }]);
console.log(pendingCount());       // 1
console.log(visibleTasks().length); // 1

filter.set('completed');
console.log(visibleTasks().length); // 0
```

Giờ `pendingCount` và `visibleTasks` **không có setter công khai**. Angular theo dõi các Signal được đọc trong `computed`, làm mất hiệu lực kết quả được lưu tạm khi dependency thay đổi và tính lại khi có consumer đọc. Không cần một effect khác để chép giá trị giữa hai signal.

**Chú ý:** `computed()` không tự đóng băng object hay array được trả về. Muốn consumer không tùy ý sửa bản ghi, cần dùng các kiểu `readonly` và cách cập nhật bất biến; phần sau sẽ áp dụng điều đó.

## 3. Thiết kế local store: chỉ lưu dữ kiện độc lập

Thay vì mỗi component giữ một tập signal chắp vá, một local store có thể đóng gói nguồn, hành động và phép dẫn xuất. Store này được cung cấp ở phạm vi component để mỗi màn hình sở hữu state độc lập.

### 3.1. Định nghĩa trạng thái gốc

```ts
import { Injectable, computed, signal } from '@angular/core';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

export type TaskFilter = 'all' | 'active' | 'completed';

export interface TaskState {
  readonly tasks: readonly Task[];
  readonly filter: TaskFilter;
  readonly selectedId: string | null;
}

@Injectable()
export class TaskLocalStore {
  private readonly _state = signal<TaskState>({
    tasks: [],
    filter: 'all',
    selectedId: null
  });

  // Consumer chỉ đọc, không thể gọi state.set(...) qua API này.
  readonly state = this._state.asReadonly();

  readonly visibleTasks = computed<readonly Task[]>(() => {
    const { tasks, filter } = this.state();
    switch (filter) {
      case 'active':
        return tasks.filter(task => !task.completed);
      case 'completed':
        return tasks.filter(task => task.completed);
      default:
        return tasks;
    }
  });

  readonly pendingCount = computed(
    () => this.state().tasks.filter(task => !task.completed).length
  );

  readonly completedCount = computed(
    () => this.state().tasks.filter(task => task.completed).length
  );

  readonly selectedTask = computed<Task | null>(() => {
    const { tasks, selectedId } = this.state();
    return tasks.find(task => task.id === selectedId) ?? null;
  });

  readonly canClearCompleted = computed(
    () => this.completedCount() > 0
  );

  addTask(id: string, title: string): void {
    const normalizedId = id.trim();
    const normalizedTitle = title.trim();
    if (!normalizedId || !normalizedTitle) {
      throw new Error('ID và tiêu đề không được rỗng.');
    }

    this._state.update(current => {
      if (current.tasks.some(task => task.id === normalizedId)) {
        return current; // Không tạo bản ghi trùng ID.
      }
      return {
        ...current,
        tasks: [
          ...current.tasks,
          {
            id: normalizedId,
            title: normalizedTitle,
            completed: false
          }
        ]
      };
    });
  }

  setFilter(filter: TaskFilter): void {
    this._state.update(current =>
      current.filter === filter ? current : { ...current, filter }
    );
  }

  toggleCompleted(id: string): void {
    this._state.update(current => {
      if (!current.tasks.some(task => task.id === id)) return current;

      return {
        ...current,
        tasks: current.tasks.map(task =>
          task.id === id
            ? { ...task, completed: !task.completed }
            : task
        )
      };
    });
  }

  selectTask(id: string | null): boolean {
    const current = this.state();
    if (id !== null && !current.tasks.some(task => task.id === id)) {
      return false;
    }
    this._state.update(state =>
      state.selectedId === id
        ? state
        : { ...state, selectedId: id }
    );
    return true;
  }

  removeTask(id: string): void {
    this._state.update(current => {
      if (!current.tasks.some(task => task.id === id)) return current;
      return {
        ...current,
        tasks: current.tasks.filter(task => task.id !== id),
        selectedId: current.selectedId === id ? null : current.selectedId
      };
    });
  }

  clearCompleted(): void {
    this._state.update(current => {
      if (!current.tasks.some(task => task.completed)) return current;
      const remaining = current.tasks.filter(task => !task.completed);
      const selectedStillExists = remaining.some(
        task => task.id === current.selectedId
      );
      return {
        ...current,
        tasks: remaining,
        selectedId: selectedStillExists ? current.selectedId : null
      };
    });
  }
}
```

**Điểm thiết kế then chốt:** `TaskState` chỉ chứa `tasks`, `filter` và `selectedId`. Mọi con số, danh sách lọc và object được chọn đều dẫn xuất. Các phương thức cập nhật nguồn trong **một lần** `update()` và trả về mảng/object mới khi thực sự có thay đổi.

Với `removeTask()`, việc xóa một task đồng thời bỏ lựa chọn đang trỏ tới task đó. Không cần dùng effect để theo dõi một `selectedTask` bị mất rồi đặt một signal khác về `null`. Nếu nghiệp vụ muốn **giữ ID đã chọn dù bản ghi chưa tải về**, đây lại là yêu cầu riêng cần thiết kế rõ; không có chính sách nào đúng cho mọi màn hình.

### 3.2. Local store được dùng trong component

```ts
import { Component, inject } from '@angular/core';
import { TaskLocalStore } from './task-local.store';

@Component({
  selector: 'app-task-panel',
  standalone: true,
  providers: [TaskLocalStore],
  template: `
    <p>Còn {{ store.pendingCount() }} công việc</p>

    <button type="button" (click)="store.setFilter('all')">
      Tất cả
    </button>
    <button type="button" (click)="store.setFilter('active')">
      Đang làm
    </button>
    <button type="button" (click)="store.setFilter('completed')">
      Hoàn thành
    </button>

    @for (task of store.visibleTasks(); track task.id) {
      <button type="button"
              (click)="store.toggleCompleted(task.id)">
        {{ task.completed ? 'Làm lại' : 'Hoàn thành' }}:
        {{ task.title }}
      </button>
    } @empty {
      <p>Không có công việc nào phù hợp bộ lọc.</p>
    }

    <button type="button"
            [disabled]="!store.canClearCompleted()"
            (click)="store.clearCompleted()">
      Xóa công việc đã hoàn thành
    </button>
  `
})
export class TaskPanelComponent {
  readonly store = inject(TaskLocalStore);
}
```

Template chỉ gọi các Signal dẫn xuất để đọc và các phương thức nghiệp vụ để cập nhật. Khi người dùng chuyển filter, `visibleTasks()` sẽ trả dữ liệu theo filter mới mà không cần `setVisibleTasks()`. Khi `toggleCompleted()` thay đổi một bản ghi, `pendingCount()`, `completedCount()` và danh sách lọc phản ánh cùng một nguồn dữ liệu.

Vì `TaskLocalStore` được đặt trong `providers` của component, mỗi instance của panel nhận store của riêng mình. Nếu nhiều màn hình cần chia sẻ công việc, có thể chuyển ownership của nguồn sang service ở phạm vi route hoặc root, nhưng **không tạo thêm một bản sao ghi được chỉ để chia sẻ**.

## 4. Khi nào `computed()` đủ, khi nào cần trạng thái ghi được?

Một tiêu chí thực tế là hỏi: **nếu xóa giá trị này và giữ lại toàn bộ trạng thái nguồn, có tính lại chính xác được không?**

- Nếu có, và phép tính thuần/deterministic, thường dùng `computed()`.
- Nếu giá trị phản ánh **quyết định độc lập của người dùng**, nó có thể phải được lưu, dù kết quả cuối cùng liên quan tới dữ liệu nguồn.
- Nếu giá trị được nhận trực tiếp từ hệ thống ngoài và không thể suy ra từ dữ liệu đã tải, nó có thể là một dữ kiện nguồn riêng.
- Nếu giá trị là snapshot được chốt ở một thời điểm (ví dụ giá báo đơn hàng đã duyệt), đừng tự tính lại từ bảng giá mới nếu yêu cầu nghiệp vụ coi snapshot là độc lập.

### Ví dụ: selected ID so với selected object

```ts
const tasks = signal<readonly Task[]>([
  { id: 'A', title: 'Học RxJS', completed: false }
]);
const selectedId = signal<string | null>('A');

// Tính object từ ID thay vì lưu bản sao object.
const selectedTask = computed(
  () => tasks().find(task => task.id === selectedId()) ?? null
);
```

Nếu object có ID A đổi tên hoặc bị xóa, `selectedTask()` sẽ cập nhật theo danh sách mới. Nếu ta lưu `selectedTaskObject = signal(tasks()[0])` riêng, giá trị này có thể bị cũ khi danh sách được cập nhật bất biến.

**Trường hợp khác:** ô chỉnh sửa tên task có thể cần `draftTitle = signal('...')` độc lập. Đó là bản **nháp chưa lưu**, không phải bản sao dư thừa của tên gốc: người dùng phải được nhập, hủy hoặc lưu mà không làm đổi dữ liệu chính ngay. Cần đặt tên và vòng đời của draft rõ ràng, chẳng hạn reset khi mở form cho một task mới hoặc khi người dùng bấm Hủy.

### Trường hợp lựa chọn phụ thuộc nguồn nhưng vẫn chỉnh được

Nếu người dùng chọn một tab trong danh sách tab khả dụng, chỉ `computed(() => tabs()[0])` sẽ không cho phép họ chủ động chọn tab khác. Lưu `selectedId` cùng danh sách là hợp lý; hoặc dùng `linkedSignal()` nếu muốn kết hợp quyền chọn thủ công với quy tắc giữ/reset khi danh sách nguồn đổi:

```ts
import { linkedSignal, signal } from '@angular/core';

const tabs = signal<readonly string[]>(['overview', 'details']);
const currentTab = linkedSignal<readonly string[], string | null>({
  source: tabs,
  computation: (available, previous) => {
    const old = previous?.value;
    if (old !== null && old !== undefined && available.includes(old)) {
      return old;
    }
    return available[0] ?? null;
  }
});

currentTab.set('details'); // Quyết định của người dùng.
tabs.set(['overview', 'history']);
console.log(currentTab()); // 'overview': lựa chọn cũ hết hợp lệ.
```

Đây là ví dụ **cần một giá trị có thể ghi thật sự**, nhưng vẫn tránh chép state bằng `effect(() => selected.set(tabs()[0]))`. Lựa chọn tự đặt lại khi source đổi phải theo chính sách nghiệp vụ; với tài khoản ngân hàng, việc tự chọn phần tử đầu có thể không an toàn, nên cân nhắc trả `null` để người dùng xác nhận lại.

## 5. NgRx: selector là phép dẫn xuất tương đương

Khi trạng thái được quản lý bởi NgRx Store, không nên để reducer lưu đồng thời `items`, `visibleItems`, `pendingCount` và `selectedItem`. Store nên lưu những dữ kiện nguồn, còn selector tính ra các góc nhìn mà component cần.

Ví dụ feature tên `tasks` có cấu trúc:

```ts
import {
  createFeatureSelector,
  createSelector
} from '@ngrx/store';

interface TaskFeatureState {
  readonly items: readonly Task[];
  readonly filter: TaskFilter;
  readonly selectedId: string | null;
}

export const selectTaskFeature =
  createFeatureSelector<TaskFeatureState>('tasks');

export const selectTaskItems = createSelector(
  selectTaskFeature,
  feature => feature.items
);

export const selectTaskFilter = createSelector(
  selectTaskFeature,
  feature => feature.filter
);

export const selectVisibleTasks = createSelector(
  selectTaskItems,
  selectTaskFilter,
  (items, filter) => {
    switch (filter) {
      case 'active':
        return items.filter(task => !task.completed);
      case 'completed':
        return items.filter(task => task.completed);
      default:
        return items;
    }
  }
);

export const selectPendingCount = createSelector(
  selectTaskItems,
  items => items.filter(task => !task.completed).length
);

export const selectSelectedId = createSelector(
  selectTaskFeature,
  feature => feature.selectedId
);

export const selectSelectedTask = createSelector(
  selectTaskItems,
  selectSelectedId,
  (items, id) => items.find(task => task.id === id) ?? null
);
```

Reducer chỉ cần quản lý dữ kiện nguồn. Chẳng hạn hành động hoàn thành task được xử lý bất biến:

```ts
import { createAction, createReducer, on, props } from '@ngrx/store';

export const taskToggled = createAction(
  '[Tasks] Task toggled',
  props<{ id: string }>()
);

export const filterChanged = createAction(
  '[Tasks] Filter changed',
  props<{ filter: TaskFilter }>()
);

const initialState: TaskFeatureState = {
  items: [],
  filter: 'all',
  selectedId: null
};

export const taskReducer = createReducer(
  initialState,
  on(taskToggled, (state, { id }) => ({
    ...state,
    items: state.items.map(task =>
      task.id === id
        ? { ...task, completed: !task.completed }
        : task
    )
  })),
  on(filterChanged, (state, { filter }) => ({
    ...state,
    filter
  }))
);
```

Đây là ví dụ feature; khi tích hợp vào ứng dụng, cần đăng ký feature state bằng đúng key `'tasks'` (ví dụ thông qua `provideState('tasks', taskReducer)` nếu dùng cấu hình standalone). Nếu đăng ký dưới key khác, `createFeatureSelector('tasks')` không tìm đúng state.

Trong component, NgRx có thể cung cấp cả Observable từ `select()` và Signal từ `selectSignal()`:

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Component({
  selector: 'app-task-summary',
  standalone: true,
  template: '<p>Còn {{ pendingCount() }} công việc</p>'
})
export class TaskSummaryComponent {
  private readonly store = inject(Store);
  readonly pendingCount = this.store.selectSignal(selectPendingCount);
}
```

Component **không** cần một `pendingCount = signal(0)` rồi đăng ký `store.select(selectPendingCount).subscribe(value => pendingCount.set(value))`. Cách viết đó vừa tạo bản sao state, vừa tăng trách nhiệm quản lý subscription. Có thể dùng trực tiếp `store.selectSignal(selector)` hoặc `store.select(selector) | async` ở template.

### Memoization của selector

`createSelector` lưu kết quả projector dựa trên các đầu vào được chọn. Khi tham chiếu `items` và giá trị `filter` không đổi, selector thường có thể tái sử dụng kết quả thay vì lọc lại. Khi reducer tạo **mảng mới** sau cập nhật, selector nhận input thay đổi và tính lại.

Điều này tạo ra một ràng buộc quan trọng: **không mutate trực tiếp state**. Nếu code dùng `state.items.push(...)` rồi trả chính object cũ, memoization theo tham chiếu có thể xem input không đổi, khiến selector không được tính lại. Cả NgRx và Signals đều hưởng lợi từ các phép cập nhật bất biến.

Một selector chỉ được memoize không có nghĩa “tính đúng mãi mãi” nếu dữ liệu ngoài được sửa lén qua tham chiếu. Muốn bảo đảm dữ liệu mới được phát hiện, mọi thay đổi phải đi qua reducer/store hoặc phương thức cập nhật phù hợp.

## 6. RxJS cũng nên dẫn xuất bằng luồng, không tự lưu hai bản

Một dự án có thể chưa dùng Signals ở mọi nơi. Nếu nguồn là Observable, dùng `combineLatest` và `map` để kết hợp nguồn thay vì subscribe rồi ghi vào thêm một `BehaviorSubject` cho dữ liệu dẫn xuất:

```ts
import {
  BehaviorSubject, combineLatest, map
} from 'rxjs';

const tasksSubject = new BehaviorSubject<readonly Task[]>([]);
const filterSubject = new BehaviorSubject<TaskFilter>('all');

const visibleTasks$ = combineLatest([
  tasksSubject.asObservable(),
  filterSubject.asObservable()
]).pipe(
  map(([tasks, filter]) => {
    switch (filter) {
      case 'active':
        return tasks.filter(task => !task.completed);
      case 'completed':
        return tasks.filter(task => task.completed);
      default:
        return tasks;
    }
  })
);

const pendingCount$ = tasksSubject.pipe(
  map(tasks => tasks.filter(task => !task.completed).length)
);
```

Tại đây `tasksSubject` và `filterSubject` là nguồn, `visibleTasks$` và `pendingCount$` là các luồng dẫn xuất. `combineLatest` phát khi **mỗi nguồn đã phát ít nhất một lần**, và `BehaviorSubject` giúp có giá trị khởi tạo đồng bộ. Nếu một nguồn là HTTP Observable chưa phát, cần xử lý trạng thái chưa có dữ liệu thay vì mặc định kết quả là rỗng.

Trong Angular template, có thể tiêu thụ `visibleTasks$ | async`; hoặc tạo Signal một lần bằng `toSignal(visibleTasks$, { initialValue: [] })` trong injection context. Lựa chọn `initialValue: []` chỉ phù hợp khi danh sách rỗng ban đầu có ý nghĩa; với dữ liệu từ HTTP, nên có union `loading/success/error` để tránh hiểu loading là success rỗng.

**Không đồng nhất lưu trữ với chia sẻ subscription.** Việc tạo selector/derived Observable không tự bảo đảm một request HTTP chỉ chạy một lần cho nhiều subscriber. Khi dữ liệu nguồn là cold HTTP, việc dùng `shareReplay`, cache hoặc adapter có vòng đời riêng có thể cần thiết; đó là **cơ chế chia sẻ nguồn**, không phải lý do lưu thêm một bản `pendingCount` hay `visibleTasks` có thể ghi độc lập.

## 7. Những trường hợp “nhìn có vẻ tính được” nhưng không nên tự tính

Quy tắc tránh state trùng lặp không có nghĩa mọi tổng số, snapshot hay giá trị hiển thị đều phải tính lại từ mảng hiện có. Cần xét **nguồn có đủ dữ liệu và quyền xác định giá trị không**.

### 7.1. Tổng số bản ghi của backend phân trang

API trả trang 2 có 20 đơn hàng và header `X-Total-Count: 127`. Danh sách chỉ chứa 20 bản ghi đang tải, nên:

```ts
// Sai nếu đang phân trang server-side:
const totalOrders = computed(() => pageItems().length);

// Đúng về mặt mô hình: đây là hai dữ kiện khác nhau.
const pageItems = signal<readonly Order[]>([]);
const totalCount = signal<number | null>(null); // Từ metadata server.
```

Ở ví dụ này, `pageItems` và `totalCount` đều là **thông tin nguồn từ server**. `totalCount` không thể suy ra từ số phần tử của một trang. Tuy nhiên ta vẫn có thể `computed(() => Math.ceil(totalCount()! / pageSize()))` khi đã kiểm tra `totalCount() !== null`, hoặc triển khai computed với guard trả `null` khi metadata thiếu.

Nếu dữ liệu trang và tổng số phải đi cùng một phản hồi, nên lưu chúng trong **cùng một trạng thái response** để tránh hiển thị header của query cũ với body của query mới:

```ts
interface PageResult<T> {
  readonly items: readonly T[];
  readonly totalCount: number | null;
}

const currentPage = signal<PageResult<Order>>({
  items: [],
  totalCount: null
});
```

Điểm quan trọng không phải giảm số thuộc tính bằng mọi giá, mà là **không lưu hai biểu diễn của cùng một sự thật có thể tính từ nhau**.

### 7.2. Snapshot nghiệp vụ cần giữ nguyên

Giá đã được duyệt trên một đơn hàng có thể cần lưu độc lập dù nó từng được tính từ giá niêm yết và chiết khấu. Khi bảng giá thay đổi, giá của đơn đã chốt **không được tự thay đổi theo**. Đây là một dữ kiện nghiệp vụ có thời điểm và nguồn xác nhận riêng, không còn là derived value sống.

### 7.3. Bản nháp người dùng

Một form có `originalProfile` và `draftProfile`. Dù draft ban đầu được copy từ original, nó cần tồn tại độc lập vì người dùng phải có thể sửa rồi Hủy hoặc Lưu. Trùng nội dung ở **thời điểm khởi tạo** chưa chắc là state dư thừa nếu hai giá trị có vòng đời và quyền cập nhật khác nhau.

### 7.4. Trạng thái tải, lỗi và tính hợp lệ

Với danh sách lấy từ HTTP, `[]` có thể là “chưa tải” hoặc “server xác nhận danh sách rỗng”. Đừng dùng `computed(() => items().length === 0)` làm “đã hết dữ liệu” khi chưa có trạng thái success. Cần lưu hoặc phát trạng thái `idle/loading/success/error` từ nguồn tải; phần empty mới được dẫn xuất **trong nhánh success**.

### 7.5. Dữ liệu phụ thuộc thời gian thực hoặc hệ thống ngoài

Một computed như `computed(() => deadline() < Date.now())` **không tự cập nhật theo thời gian** nếu không có Signal nào thay đổi. Đồng hồ thực không phải dependency Signal. Nếu cần cập nhật trạng thái quá hạn, hãy có một nguồn thời gian được quản lý vòng đời rõ ràng (chẳng hạn timer RxJS chuyển sang Signal) rồi dùng computed từ `deadline()` và `now()`.

## 8. Chi phí tính toán, memoization và mức độ tách selector

Giữ dữ liệu dẫn xuất dưới dạng `computed` hoặc selector **không có nghĩa phải lọc lại toàn bộ danh sách mỗi lần template chạy**. Angular computed cache theo dependency; NgRx selector memoize dựa trên input. Dù vậy, hiệu năng vẫn phụ thuộc vào cách chia nhỏ state và các tham chiếu:

- **Nguồn được tạo object/mảng mới:** Ngay cả khi chỉ một task thay đổi, computed lọc toàn bộ danh sách có thể phải tính lại. Đây có thể là chi phí chấp nhận được cho danh sách nhỏ.
- **Dẫn xuất quá nhiều lần:** Nếu nhiều nơi gọi cùng phép lọc nhưng mỗi nơi tự tạo computed riêng, cân nhắc công bố một computed/selector chung ở store thay vì lặp logic.
- **Chỉ mục, Map hoặc entity adapter:** Với hàng chục nghìn bản ghi, có thể dùng cấu trúc được chuẩn hóa và selector theo entity để truy xuất nhanh hơn, nhưng cần kiểm chứng bằng đo đạc.
- **Mảng trả về mới:** Nếu computed luôn tạo mảng mới khi input đổi, component có thể cần nhận biết thay đổi tham chiếu. `track task.id` trong `@for` giúp Angular giữ identity DOM theo khóa ổn định.
- **Đừng tự cache mọi thứ:** Việc thêm các writable signals để “tránh tính lại” tạo chi phí đồng bộ, bug và bộ nhớ. Hãy đo bằng profiling trước, tối ưu thuật toán hoặc cấu trúc đầu vào trước khi duy trì một bản cache riêng.

Ví dụ chia nhỏ selector NgRx để tránh chạy phép lọc khi chỉ `selectedId` thay đổi:

```ts
const selectVisible = createSelector(
  selectTaskItems, // Chỉ thay khi tập item có tham chiếu mới.
  selectTaskFilter, // Chỉ thay khi filter đổi.
  (items, filter) =>
    filter === 'all'
      ? items
      : items.filter(task =>
          filter === 'completed' ? task.completed : !task.completed
        )
);
```

Vì projector chỉ nhận `items` và `filter`, thay `selectedId` đơn thuần không buộc selector lọc lại nếu hai input vẫn giống cũ. Cách chia selector thành các đầu vào tối thiểu thường hiệu quả hơn một selector nhận toàn bộ feature state rồi lọc theo mọi thay đổi bất kỳ.

**Lưu ý riêng về equality:** Signals mặc định dùng so sánh tương đương `Object.is`. Nếu sửa một mảng tại chỗ rồi `set` lại cùng tham chiếu, Angular có thể không ghi nhận thay đổi. NgRx selector cũng dựa nhiều vào tham chiếu đầu vào để memoize. Bởi vậy, cập nhật bất biến không chỉ là quy ước style mà còn là điều kiện để hệ thống phản ứng đúng.

## 9. Kiểm thử: chỉ thay đổi nguồn, mọi giá trị dẫn xuất phải đúng

Unit test của local store có thể đọc computed ngay sau khi chạy method đồng bộ. Không cần timer hay kích hoạt `effect()` để chép state.

```ts
import { TestBed } from '@angular/core/testing';

describe('TaskLocalStore', () => {
  let store: TaskLocalStore;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [TaskLocalStore] });
    store = TestBed.inject(TaskLocalStore);
  });

  it('tính count và filtered list từ cùng nguồn', () => {
    store.addTask('T-1', 'Đọc Signals');
    store.addTask('T-2', 'Đọc RxJS');

    expect(store.pendingCount()).toBe(2);
    expect(store.completedCount()).toBe(0);

    store.toggleCompleted('T-1');
    expect(store.pendingCount()).toBe(1);
    expect(store.completedCount()).toBe(1);

    store.setFilter('active');
    expect(store.visibleTasks().map(task => task.id))
      .toEqual(['T-2']);

    store.setFilter('completed');
    expect(store.visibleTasks().map(task => task.id))
      .toEqual(['T-1']);
  });

  it('không sửa snapshot cũ khi toggle', () => {
    store.addTask('T-3', 'Viết test');
    const snapshot = store.state();

    store.toggleCompleted('T-3');

    expect(store.state()).not.toBe(snapshot);
    expect(snapshot.tasks[0].completed).toBe(false);
    expect(store.state().tasks[0].completed).toBe(true);
  });

  it('xóa task đang được chọn thì selectedTask trở về null', () => {
    store.addTask('T-4', 'Chọn task');
    expect(store.selectTask('T-4')).toBe(true);
    expect(store.selectedTask()?.id).toBe('T-4');

    store.removeTask('T-4');

    expect(store.state().selectedId).toBeNull();
    expect(store.selectedTask()).toBeNull();
    expect(store.pendingCount()).toBe(0);
  });

  it('không chấp nhận ID không tồn tại để làm lựa chọn', () => {
    expect(store.selectTask('missing')).toBe(false);
    expect(store.state().selectedId).toBeNull();
  });
});
```

Với NgRx selector, có thể kiểm thử projector thuần để xác nhận logic lọc mà không cần khởi tạo Store thật:

```ts
describe('Tasks selectors', () => {
  const items: readonly Task[] = [
    { id: 'A', title: 'A', completed: false },
    { id: 'B', title: 'B', completed: true }
  ];

  it('đếm task chưa hoàn thành', () => {
    expect(selectPendingCount.projector(items)).toBe(1);
  });

  it('lọc đúng theo trạng thái', () => {
    const actual = selectVisibleTasks.projector(items, 'completed');
    expect(actual.map(task => task.id)).toEqual(['B']);
  });
});
```

Test projector kiểm tra công thức; integration test của feature NgRx mới xác nhận reducer, action, selector và provider được nối đúng key. Không cần dùng HTTP trong unit test của phép lọc thuần. Nếu nguồn đến từ HTTP, hãy mock adapter hoặc dùng `HttpTestingController` ở bài test tải dữ liệu riêng, đồng thời kiểm tra loading/error/empty.

## 10. Bài thực hành: dashboard giỏ hàng

Một giỏ hàng Angular có các bản ghi `CartLine` gồm `productId`, `unitPriceCents`, `quantity` và `selected`. Người dùng được tăng/giảm số lượng, chọn dòng và lọc để chỉ xem dòng đang chọn. Giao diện hiển thị tổng tiền, tổng số sản phẩm, danh sách đang hiển thị và trạng thái cho phép thanh toán.

**Yêu cầu thiết kế:**

1. Xác định những dữ kiện cần lưu: danh sách dòng giỏ hàng và bộ lọc hiển thị; các số lượng theo từng dòng thuộc bản ghi nguồn.
2. Dùng `computed()` hoặc NgRx selectors để tính `totalQuantity`, `selectedTotalCents`, `visibleLines` và `canCheckout`. Không lưu những giá trị này thành bốn biến có setter độc lập.
3. Viết phương thức/action `setQuantity(productId, quantity)` kiểm tra số nguyên không âm; quy định rõ `quantity = 0` nghĩa là xóa dòng hay giữ dòng với số lượng 0.
4. Cập nhật bất biến để snapshot trước đó không bị sửa. Khi một dòng được bỏ chọn, tổng tiền của các dòng đang chọn phải thay đổi ngay.
5. Thêm test chuyển số lượng, chọn/bỏ chọn, filter, giỏ trống và kiểm tra đúng tổng tiền.

**Ví dụ tự đối chiếu:** giỏ có dòng A giá `125_000` xu, số lượng `2`, được chọn; dòng B giá `60_000` xu, số lượng `1`, không được chọn. Khi đó `selectedTotalCents = 2 × 125_000 = 250_000` xu. Nếu chọn thêm B thì tổng thành `310_000` xu. Nếu giảm A xuống số lượng 1, tổng là `185_000` xu. Các giá trị này phải xuất hiện từ **cùng một danh sách nguồn**, không cần gọi `setTotal()` sau mỗi thao tác.

**Một ngoại lệ cần giải thích:** nếu backend trả một `finalPayableCents` đã áp dụng mã giảm giá độc quyền, thuế hoặc quy tắc làm tròn phía server mà client không đủ dữ liệu để tính, con số server xác nhận là **dữ kiện nguồn khác**. Không tự thay nó bằng computed từ các dòng hàng chưa bao gồm toàn bộ quy tắc.

## 11. Checklist tránh trạng thái trùng lặp

1. **Nguồn sự thật là gì?** Ghi ra các dữ kiện độc lập cần lưu trước khi thêm computed/selector.
2. **Có giá trị nào tái tính được hoàn toàn?** Nếu có, ưu tiên dẫn xuất thay vì lưu một setter khác.
3. **Đã phân biệt ý định và kết quả?** `filter` hoặc `selectedId` là ý định; `visibleTasks` và `selectedTask` là kết quả.
4. **Có dùng effect để copy state?** Thay các phép chép thuần bằng `computed` hoặc selector; effect phù hợp hơn cho hệ thống ngoài.
5. **Nguồn có đầy đủ dữ liệu không?** Tổng server phân trang, snapshot được chốt và bản nháp có thể là các dữ kiện độc lập.
6. **Mọi cập nhật có bất biến?** Tạo object/mảng mới để Signals và selector nhận biết thay đổi.
7. **Có xử lý dữ liệu chưa có/lỗi không?** Không coi `[]` hoặc `0` là dữ liệu server đã xác nhận nếu vẫn đang tải.
8. **Phạm vi ownership đúng chưa?** Local component, route hay root tùy ai thực sự cần chia sẻ state.
9. **Derived value có đắt không?** Đo trước, chia nhỏ dependency và sử dụng memoization đúng cách.
10. **Test đã kiểm tra invariant?** Thay state nguồn một lần, xác minh toàn bộ góc nhìn vẫn nhất quán; không cần cập nhật thủ công nhiều biến.

## Kết luận

Một ứng dụng Angular phản ứng tốt không phải ứng dụng có nhiều Signal hay nhiều trường trong Store, mà là ứng dụng **xác định rõ trạng thái nào thực sự cần được lưu**. Với trạng thái cục bộ, dùng `computed()` để tính danh sách lọc, bộ đếm, tổng tiền và mục được chọn từ nguồn. Với NgRx, dùng `createSelector()`, `selectSignal()` hoặc Observable selector thay vì sao chép kết quả sang state thứ hai. Với RxJS, dùng `map`/`combineLatest` để xây các luồng dẫn xuất. Chỉ lưu riêng một giá trị khi nó có **nguồn, vòng đời hoặc ý nghĩa nghiệp vụ độc lập** như bản nháp, snapshot hoặc tổng được server xác nhận. Cách tổ chức này giảm lỗi lệch dữ liệu, đơn giản hóa chuyển đổi trạng thái và làm cho kiểm thử trong `ANGULAR_REACTIVE_PROGRAMMING` đáng tin cậy hơn.
