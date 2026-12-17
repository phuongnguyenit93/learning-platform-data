# Mutate object trong Signal hoặc Store làm bỏ lỡ cập nhật

Một danh sách công việc trong Angular hiển thị số việc đã hoàn thành. Người dùng bấm **Đánh dấu hoàn thành**; trong DevTools, object `task.done` đã chuyển từ `false` sang `true`, nhưng bộ đếm `computed`, selector NgRx hoặc giao diện OnPush vẫn hiện giá trị cũ. Sau khi click thêm một nút khác, dữ liệu đôi khi “đột nhiên” cập nhật. Lỗi gây nhầm lẫn vì **dữ liệu trong bộ nhớ thực sự đã thay đổi**, nhưng hệ thống phản ứng **không nhận được tín hiệu thay đổi hợp lệ**.

Nguyên nhân thường gặp: **mutate object/array tại chỗ rồi giữ nguyên tham chiếu**. Angular Signals, NgRx selectors và nhiều RxJS operators sử dụng **đồng nhất tham chiếu (reference identity)** hoặc các quy tắc equality/memoization để quyết định có phát tín hiệu, tính lại hoặc render hay không. Nếu phá vỡ hợp đồng cập nhật bất biến, trạng thái trong bộ nhớ và các giá trị dẫn xuất có thể **không nhất quán**.

Bài học thuộc chương **Mẫu và lỗi thường gặp** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, chuyên tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp xử lý đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **“Mutate object trong Signal hoặc Store làm bỏ lỡ cập nhật”**: nhận diện, lý giải, sửa và kiểm thử dạng lỗi này.

**Giới hạn ví dụ:** các đoạn TypeScript minh họa Angular Signals hiện đại, NgRx Store, NgRx SignalStore và RxJS. Chúng được tách thành các phương án thay thế để học; không nên cùng tạo nhiều chủ sở hữu writable cho một feature trong ứng dụng thật. Mọi endpoint HTTP và ID công việc được dùng cho mục đích minh họa. TypeScript `readonly` giúp phát hiện lỗi lúc biên dịch nhưng không bảo đảm object bất biến tuyệt đối tại runtime.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác nhau giữa **thay đổi giá trị bên trong object** và **thay đổi tham chiếu object**.
2. Dự đoán kết quả của `Object.is`, equality tùy chỉnh, Signal `set`/`update`, `computed` và NgRx `createSelector` khi gặp mutation.
3. Nhận biết các anti-pattern `push`, `splice`, `sort`, `reverse`, `Object.assign`, gán thuộc tính sâu, mutate `Map`/`Set`/`Date` mà không tạo snapshot mới.
4. Viết cập nhật bất biến cho object, array, phần tử theo ID, cấu trúc lồng nhau và dữ liệu normalized.
5. Phân biệt **Angular Signal**, **NgRx Store reducer**, **NgRx Entity adapter**, **NgRx SignalStore** và **BehaviorSubject** trong việc phát hiện thay đổi.
6. Hiểu vì sao `asReadonly()`, `readonly` TypeScript, `Object.freeze` và runtime checks có tác dụng, giới hạn khác nhau.
7. Tránh “sửa” lỗi chỉ bằng `markForCheck()`, `detectChanges()`, `setTimeout` hoặc ép emit mà không khôi phục tính nhất quán của state.
8. Viết unit tests cho Signal/computed, reducer và selectors để bắt tham chiếu không đổi, mutation input, lỗi stale memoization.
9. Kiểm thử UI OnPush, SignalStore và nguồn HTTP bất đồng bộ với request identity, không để mutation làm trộn dữ liệu giữa các phiên.
10. Xây chính sách **structural sharing**: chỉ thay các nhánh thực sự thay đổi và giữ tham chiếu các nhánh không liên quan.
11. Biết lúc nào phải dùng deep clone, normalization, thư viện immutable update hoặc thay cấu trúc dữ liệu thay vì spread nông một tầng.
12. Chẩn đoán và sửa một regression mà object đã đổi nhưng UI/computed/selector chưa cập nhật.

## 2. Triệu chứng thực tế và nguyên nhân gốc

### 2.1. Một đoạn Signal trông có vẻ hợp lý nhưng sai

```ts
import { computed, signal } from '@angular/core';

interface Task {
  id: string;
  title: string;
  done: boolean;
}

const tasks = signal<Task[]>([
  { id: 'T-1', title: 'Đọc RxJS', done: false },
  { id: 'T-2', title: 'Viết test', done: true }
]);

const completedCount = computed(
  () => tasks().filter(task => task.done).length
);

console.log(completedCount()); // 1

// SAI: mutate object trong mảng Signal mà không ghi state mới.
tasks()[0].done = true;

console.log(tasks()[0].done); // true
console.log(completedCount()); // Vẫn có thể là 1!
```

Vì sao? `tasks()[0].done = true` không gọi `tasks.set` hoặc `tasks.update`; runtime không biết đã xuất hiện một lần ghi dữ liệu bên trong object. `completedCount` từng được tính và cache, dependency Signal `tasks` không được báo thay đổi, nên lần đọc sau có thể trả **giá trị dẫn xuất cũ**.

Mô hình Task đầu tiên **cố ý khai báo các field có thể ghi** để tái hiện bug lúc runtime. Khi chuyển sang code đúng, hãy dùng `readonly`/`ReadonlyArray` để TypeScript bắt nhiều trường hợp mutation ngay khi biên dịch (xem mục 5). Lỗi vẫn có thể lọt vào qua `any`, thư viện JavaScript, type cast hoặc object tham chiếu bị mutate ở nơi khác.

Không nên xem ví dụ này là bảo đảm rằng “mọi component đều giữ nguyên mãi”: một event, thay đổi dependency khác hoặc cơ chế change detection khác có thể khiến phần template được kiểm tra lại. Nhưng **một binding trực tiếp đọc dữ liệu đã mutate** và **một computed/selector memoized** có thể có các giá trị khác nhau. Đó chính là trạng thái khó debug.

### 2.2. Gọi `update` nhưng vẫn trả cùng mảng cũng sai

```ts
// SAI: callback thay mảng hiện hữu rồi trả lại CÙNG reference.
tasks.update(current => {
  current.push({
    id: 'T-3',
    title: 'Tìm lỗi',
    done: false
  });
  return current;
});
```

Với equality mặc định của Angular Signal, thay đổi đầu ra được kiểm bằng `Object.is`. `current` và mảng được return là **một reference**, nên Signal có thể coi là **không có thay đổi**, dù length đã khác. Chỉ “có dùng `update`” không đủ; updater phải trả **giá trị mới hợp lệ** và không sửa snapshot cũ.

### 2.3. Bản sửa đúng

```ts
tasks.update(current => [
  ...current,
  {
    id: 'T-3',
    title: 'Tìm lỗi',
    done: false
  }
]);

tasks.update(current =>
  current.map(task =>
    task.id === 'T-1'
      ? { ...task, done: true }
      : task
  )
);
```

Ở lần thêm, mảng mới được tạo. Ở lần cập nhật, mảng mới **và object Task tương ứng** đều được tạo, còn các Task khác giữ nguyên reference. `tasks` báo thay đổi, computed phụ thuộc `tasks` được đánh dấu dirty và sẽ tính lại khi cần đọc.

### 2.4. NgRx cũng gặp lỗi tương tự

```ts
// SAI TRONG REDUCER:
on(taskCompleted, (state, { id }) => {
  const task = state.items.find(item => item.id === id);
  if (task) task.done = true;  // Mutate state cũ.
  return state;                // Trả đúng reference cũ.
});
```

Một NgRx selector memoized nhìn `state.items` theo reference có thể không tính lại. NgRx runtime checks/development mode có thể phát hiện mutation tùy cấu hình; **không dựa vào “lỗi sẽ tự ném” để thay thế reducer đúng**. Với dữ liệu bị mutate, lịch sử DevTools, time-travel và tests cũng có thể sai lệch vì các snapshot cũ đã bị thay đổi.

## 3. Reference identity, equality và signal invalidation

### 3.1. Reference là identity của object, không phải toàn bộ nội dung

```ts
const first = {
  profile: { name: 'Lan' },
  roles: ['reader']
};
const alias = first;
const shallowCopy = { ...first };

console.log(Object.is(first, alias));        // true
console.log(Object.is(first, shallowCopy));  // false
console.log(Object.is(first.profile, shallowCopy.profile)); // true
console.log(Object.is(first.roles, shallowCopy.roles));     // true
```

**Spread nông** `{...first}` chỉ tạo object gốc mới, không clone `profile` hay `roles`. Do đó:

```ts
shallowCopy.profile.name = 'Mai';
console.log(first.profile.name); // 'Mai': đã mutate nhánh chia sẻ.
```

Ở ví dụ production, nếu `first` là state snapshot cũ, hành động trên vừa sửa cả snapshot cũ. Một lần emit reference mới ở cấp gốc **không đủ** để bảo đảm toàn bộ state bất biến.

### 3.2. Equality mặc định của Signals

Một writable Signal mặc định dùng đồng nhất theo `Object.is` cho giá trị mới/cũ, thay vì deep comparison mọi trường. Vì vậy:

| Biểu thức | Object reference mới? | Signal thấy thay đổi theo equality mặc định? |
| --- | --- | --- |
| `count.set(count() + 1)` | Primitive mới | Có nếu giá trị khác |
| `user.set(user())` | Không | Không |
| `user().name = 'Mai'` | Không gọi setter | Không được thông báo |
| `user.update(u => ({...u, name:'Mai'}))` | Có | Có |
| `list.update(xs => [...xs])` | Có, dù phần tử cũ | Có |
| `list.update(xs => { xs.push(x); return xs; })` | Không | Không |
| `user.set({...user()})` | Có ở root, nhánh nested vẫn chia sẻ | Root có, deep immutability chưa được đảm bảo |

`Object.is` có vài khác biệt với `===` như `NaN` và `-0`; chúng ít ảnh hưởng với object reference nhưng quan trọng khi dạy về equality. Đối với collection trong Signals, vấn đề chính là **same object reference**.

### 3.3. Computed và bộ nhớ đệm

`computed` là dẫn xuất **lazy và memoized**. Nó chỉ theo dõi Signal thực sự được đọc khi chạy. Ví dụ:

```ts
const user = signal({
  name: 'Lan',
  settings: { compact: false }
});

let calculations = 0;
const compactLabel = computed(() => {
  calculations++;
  return user().settings.compact
    ? 'Compact'
    : 'Comfortable';
});

console.log(compactLabel(), calculations); // Comfortable, 1

// SAI: không thông báo user Signal.
user().settings.compact = true;
console.log(compactLabel(), calculations); // Có thể Comfortable, 1

// ĐÚNG: tạo cả settings mới lẫn user mới.
user.update(current => ({
  ...current,
  settings: {
    ...current.settings,
    compact: true
  }
}));

console.log(compactLabel()); // Compact
```

**Cảnh báo:** sau khi đã mutate `settings.compact=true`, lần `update` đúng ở cuối vẫn phát vì root reference mới, nhưng snapshot trước đó đã bị sửa. Trong ứng dụng thật **không nên mutate trước rồi “bù” bằng spread**; hãy bắt đầu từ state còn nguyên, thực hiện đúng một immutable update.

### 3.4. Custom equality có thể làm lỗi khó hơn

Angular cho phép cấu hình equality cho Signal hoặc computed khi cần:

```ts
import { signal } from '@angular/core';

interface SearchSettings {
  readonly query: string;
  readonly page: number;
}

const settings = signal<SearchSettings>(
  { query: '', page: 1 },
  { equal: (a, b) =>
    a.query === b.query && a.page === b.page
  }
);
```

Equality tùy chỉnh cho phép bỏ qua thay đổi không có ý nghĩa, nhưng **phải khớp hợp đồng consumer**. Ví dụ nếu selector còn phụ thuộc `sort` mà comparator chỉ xét `query/page`, thay `sort` có thể bị bỏ qua.

Một deep comparator cũng **không cứu được mutation tại chỗ**: nếu cả “old” và “new” cùng trỏ đến object đã bị mutate, comparator nhìn thấy **cùng nội dung hiện tại**. Không có bản snapshot cũ để so, nên khó hoặc không thể phát hiện sai khác.

## 4. Angular OnPush và Signals: vì sao đôi lúc UI đổi, đôi lúc không?

### 4.1. Signal đọc trong OnPush template là dependency

Khi template của component OnPush đọc một Signal, Angular theo dõi dependency đó và có thể đánh dấu component để kiểm tra khi Signal **thông báo thay đổi**. Nhưng Angular không tự quan sát mỗi lệnh `array.push` hay `obj.field=...`. Vì vậy:

```ts
import {
  ChangeDetectionStrategy, Component, computed, signal
} from '@angular/core';

@Component({
  selector: 'app-tasks-broken',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <p>Hoàn thành: {{ completed() }}</p>
    <button (click)="markFirstDone()">Xong việc đầu</button>
  `
})
export class TasksBrokenComponent {
  readonly tasks = signal([
    { id: 'T-1', done: false },
    { id: 'T-2', done: true }
  ]);

  readonly completed = computed(
    () => this.tasks().filter(task => task.done).length
  );

  markFirstDone(): void {
    // SAI: mutate phần tử không báo đổi cho Signal.
    this.tasks()[0].done = true;
  }
}
```

Một click handler có thể kích hoạt change detection của component, nhưng `completed` vẫn là computed đã cache vì `tasks` không invalidated. Do đó **“đã chạy change detection” không đồng nghĩa “computed được tính lại”**. Không sửa bằng cách gọi `detectChanges()` sau mutation; phải sửa update logic.

### 4.2. Bản đúng cho component

```ts
markFirstDone(): void {
  this.tasks.update(current =>
    current.map(task =>
      task.id === 'T-1'
        ? { ...task, done: true }
        : task
    )
  );
}
```

Đây là sửa **tại nguồn sự thật**. Component nhận thay đổi state, computed invalidated, template sử dụng giá trị mới mà không cần ép render bằng timer hoặc trigger event không liên quan.

### 4.3. Vì sao một binding hiện mới, binding khác cũ?

Template có thể đọc hai loại dữ liệu:

```html
<!-- binding trực tiếp lấy object đã bị mutate -->
<span>{{ tasks()[0].done }}</span>

<!-- binding lấy kết quả computed đã cache -->
<span>{{ completed() }}</span>
```

Nếu event làm template được kiểm tra lại, binding đầu có thể đọc `true` từ object bị mutate trong khi `completed()` vẫn trả giá trị cache cũ. Đây là **triệu chứng của state mutation**, không phải “Angular bị lỗi cập nhật”. Nếu cả hai binding không được kiểm tra, giao diện có thể cùng đứng yên; kết quả tùy scope và thời điểm check.

### 4.4. Input object/array cho child OnPush

Một parent truyền cùng object reference:

```html
<app-task-card [task]="selectedTask()"></app-task-card>
```

Nếu parent mutate `selectedTask().done` tại chỗ, child OnPush có thể không được đánh dấu qua **input reference change**, và child có thể dùng dữ liệu cũ. Nếu parent tạo object mới và `selectedTask.set({...old, done:true})`, input reference thay đổi, bảo vệ đường cập nhật thông thường.

Đừng suy rằng “OnPush luôn không render khi object bị mutate”: event xảy ra trong subtree hoặc thay đổi dependency khác có thể làm child được check. Quy tắc bền vững là **state transitions bất biến**, không dựa vào các trigger tình cờ.

## 5. Ví dụ hoàn chỉnh: service dùng Signal và cập nhật bất biến

Xây một service quản lý bảng công việc. State chứa tasks, bộ lọc và metadata lồng nhau. Các thao tác **không bao giờ sửa object cũ**, kể cả khi cập nhật một nhãn trong mảng tags.

### 5.1. Mô hình dữ liệu

Tệp `task-board.model.ts`:

```ts
export type TaskFilter = 'all' | 'active' | 'completed';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly metadata: {
    readonly category: string;
    readonly tags: ReadonlyArray<string>;
  };
}

export interface TaskBoardState {
  readonly tasks: ReadonlyArray<Task>;
  readonly filter: TaskFilter;
  readonly version: number;
}

export const initialTaskBoardState: TaskBoardState = {
  tasks: [
    {
      id: 'T-1',
      title: 'Tìm hiểu Signals',
      done: false,
      metadata: {
        category: 'angular',
        tags: ['reactive']
      }
    },
    {
      id: 'T-2',
      title: 'Viết RxJS test',
      done: true,
      metadata: {
        category: 'testing',
        tags: ['rxjs']
      }
    }
  ],
  filter: 'all',
  version: 0
};
```

Số `version` chỉ minh họa việc tăng phiên bản khi **một cập nhật thực sự được chấp nhận**; Angular Signal vẫn phát vì root object mới. **Không dùng version counter như cách chữa mutation:** nếu code mutate nested state rồi chỉ tăng counter, các selector đọc theo tham chiếu nhánh cũ và snapshot DevTools vẫn có thể sai.

### 5.2. Service có private writable Signal

Tệp `task-board.store.ts`:

```ts
import { Injectable, computed, signal } from '@angular/core';
import {
  initialTaskBoardState
} from './task-board.model';
import type {
  Task, TaskBoardState, TaskFilter
} from './task-board.model';

@Injectable({ providedIn: 'root' })
export class TaskBoardStore {
  private readonly writableState =
    signal<TaskBoardState>(initialTaskBoardState);

  readonly state = this.writableState.asReadonly();

  readonly tasks = computed(() => this.state().tasks);
  readonly filter = computed(() => this.state().filter);

  readonly completedCount = computed(
    () => this.tasks().filter(task => task.done).length
  );

  readonly visibleTasks = computed(() => {
    const filter = this.filter();
    const tasks = this.tasks();
    if (filter === 'all') return tasks;
    return tasks.filter(task =>
      filter === 'completed' ? task.done : !task.done
    );
  });

  add(input: Task): void {
    // Sao chép cả dữ liệu nested do caller truyền tới.
    const snapshot: Task = {
      ...input,
      metadata: {
        ...input.metadata,
        tags: [...input.metadata.tags]
      }
    };

    this.writableState.update(current => {
      if (current.tasks.some(task => task.id === snapshot.id)) {
        return current; // Duplicate ID: no-op theo contract.
      }

      return {
        ...current,
        tasks: [...current.tasks, snapshot],
        version: current.version + 1
      };
    });
  }

  complete(id: string): void {
    this.writableState.update(current => {
      const target = current.tasks.find(task => task.id === id);
      if (!target || target.done) return current;

      return {
        ...current,
        tasks: current.tasks.map(task =>
          task.id === id
            ? { ...task, done: true }
            : task
        ),
        version: current.version + 1
      };
    });
  }

  rename(id: string, title: string): void {
    const cleanTitle = title.trim();
    if (!cleanTitle) return;

    this.writableState.update(current => {
      const target = current.tasks.find(task => task.id === id);
      if (!target || target.title === cleanTitle) return current;

      return {
        ...current,
        tasks: current.tasks.map(task =>
          task.id === id
            ? { ...task, title: cleanTitle }
            : task
        ),
        version: current.version + 1
      };
    });
  }

  addTag(id: string, tag: string): void {
    const cleanTag = tag.trim();
    if (!cleanTag) return;

    this.writableState.update(current => {
      const target = current.tasks.find(task => task.id === id);
      if (
        !target ||
        target.metadata.tags.includes(cleanTag)
      ) return current;

      return {
        ...current,
        tasks: current.tasks.map(task =>
          task.id === id
            ? {
                ...task,
                metadata: {
                  ...task.metadata,
                  tags: [...task.metadata.tags, cleanTag]
                }
              }
            : task
        ),
        version: current.version + 1
      };
    });
  }

  remove(id: string): void {
    this.writableState.update(current => {
      if (!current.tasks.some(task => task.id === id)) {
        return current;
      }
      return {
        ...current,
        tasks: current.tasks.filter(task => task.id !== id),
        version: current.version + 1
      };
    });
  }

  setFilter(filter: TaskFilter): void {
    this.writableState.update(current =>
      current.filter === filter
        ? current
        : {
            ...current,
            filter,
            version: current.version + 1
          }
    );
  }

  reset(): void {
    // Reset dùng snapshot mới, không tái sử dụng mảng mutable
    // có thể đã bị code bên ngoài giữ và sửa.
    this.writableState.set({
      tasks: initialTaskBoardState.tasks.map(task => ({
        ...task,
        metadata: {
          ...task.metadata,
          tags: [...task.metadata.tags]
        }
      })),
      filter: 'all',
      version: this.writableState().version + 1
    });
  }
}
```

Ở mỗi command, **root state mới** được tạo nếu có thay đổi. Khi cập nhật một Task, **Task mới** được tạo nhưng các Task khác giữ cùng reference. Khi cập nhật tags, cả `metadata` và `tags` cũng phải được copy.

Nếu đây là dữ liệu theo user/tenant, `providedIn:'root'` không tự bảo đảm cleanup khi logout. Cần auth/session coordinator gọi `reset()` hoặc phân vùng state theo context; không đưa task riêng của user A vào giao diện user B. Chi tiết context/epoch được trình bày ở mục 15.

### 5.3. Component OnPush đọc computed

Tệp `task-board.component.ts`:

```ts
import {
  ChangeDetectionStrategy, Component, inject
} from '@angular/core';
import { TaskBoardStore } from './task-board.store';

@Component({
  selector: 'app-task-board',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Công việc</h2>
      <p role="status">
        Đã hoàn thành: {{ store.completedCount() }}
      </p>

      @for (task of store.visibleTasks(); track task.id) {
        <article>
          <span>{{ task.title }}</span>
          <span>{{ task.done ? 'Xong' : 'Đang làm' }}</span>
          <button type="button"
                  (click)="store.complete(task.id)"
                  [disabled]="task.done">
            Hoàn thành
          </button>
        </article>
      }
    </section>
  `
})
export class TaskBoardComponent {
  readonly store = inject(TaskBoardStore);
}
```

Template chỉ đọc Signals và dispatch command qua service. Không sửa `task.done` trực tiếp trong template; không đặt side effect trong `computed`. Dùng `track task.id` giúp DOM tái sử dụng phần tử hợp lý; **track đúng không chữa việc Signal không phát**.

### 5.4. Các bất biến cần bảo vệ

Với state trước `complete('T-1')` là S0, sau là S1:

```text
S0 !== S1                         // Root state mới.
S0.tasks !== S1.tasks             // Array mới.
S0.tasks[0] !== S1.tasks[0]       // Task thay đổi: object mới.
S0.tasks[1] === S1.tasks[1]       // Task không đổi: reuse reference.
S0.tasks[0].done === false        // Snapshot trước vẫn đúng.
S1.tasks[0].done === true         // Snapshot mới đúng.
completedCount() === 2           // Dẫn xuất đúng.
```

Điều này gọi là **structural sharing**: tạo reference mới cho các nhánh thay đổi và giữ nguyên các nhánh không thay đổi. Nó vừa bảo toàn tính đúng của snapshot, vừa giảm tính toán lại không cần thiết ở selectors/computed phụ thuộc nhánh ổn định.

## 6. Các thao tác mutate phổ biến và cách viết immutable

### 6.1. Array: `push`, `splice`, `sort`, `reverse`

```ts
interface Item { readonly id: string; readonly rank: number }
const items: ReadonlyArray<Item> = [
  { id: 'A', rank: 2 },
  { id: 'B', rank: 1 }
];

// SAI nếu dùng trên mảng mutable thuộc state:
// state.items.push(newItem);
// state.items.splice(index, 1);
// state.items.sort((a, b) => a.rank - b.rank);
// state.items.reverse();

const added = [...items, { id: 'C', rank: 3 }];
const removed = items.filter(item => item.id !== 'A');
const sorted = [...items].sort((a, b) => a.rank - b.rank);
const reversed = [...items].reverse();
```

Với môi trường JavaScript hỗ trợ, `toSorted`, `toReversed` và `toSpliced` cũng tạo **mảng mới**. Đừng giả định chúng luôn có ở mọi runtime cũ nếu dự án chưa polyfill/target tương thích; `[...xs].sort(...)` là lựa chọn phổ biến.

### 6.2. Object: gán field và `Object.assign`

```ts
interface Profile {
  readonly name: string;
  readonly settings: {
    readonly theme: 'light' | 'dark';
    readonly language: string;
  };
}

const profile: Profile = {
  name: 'Lan',
  settings: {
    theme: 'light',
    language: 'vi'
  }
};

// SAI khi đang giữ cùng object state:
// (profile as any).name = 'Mai';
// Object.assign(profile, { name: 'Mai' });
// (profile.settings as any).theme = 'dark';

const renamed: Profile = {
  ...profile,
  name: 'Mai'
};

const changedTheme: Profile = {
  ...profile,
  settings: {
    ...profile.settings,
    theme: 'dark'
  }
};
```

`Object.assign({}, profile, {name:'Mai'})` tạo root mới nhưng vẫn **shallow**. Câu hỏi không chỉ “có spread chưa?” mà là **mọi reference nằm trên đường đi tới phần tử được cập nhật đã đổi chưa?**

### 6.3. Cập nhật một item theo ID

```ts
function replaceTask(
  tasks: ReadonlyArray<Task>,
  id: string,
  patch: Pick<Task, 'title' | 'done'>
): ReadonlyArray<Task> {
  return tasks.map(task =>
    task.id === id
      ? { ...task, ...patch }
      : task
  );
}
```

Hàm minh họa giả định **đã xác nhận ID tồn tại và patch thực sự thay đổi**; nếu không, `map` vẫn tạo array và object mới dù dữ liệu giống cũ. Trong service, nên detect no-op để tránh invalidation không cần thiết. Với nested patch, phải copy nhánh metadata tương ứng, không đơn thuần spread patch từ client không kiểm schema.

### 6.4. Nested state: chỉ spread root vẫn có thể sai

```ts
type SettingsState = {
  readonly user: {
    readonly settings: {
      readonly theme: string;
      readonly notifications: {
        readonly email: boolean;
      };
    };
  };
};

function enableEmail(s: SettingsState): SettingsState {
  return {
    ...s,
    user: {
      ...s.user,
      settings: {
        ...s.user.settings,
        notifications: {
          ...s.user.settings.notifications,
          email: true
        }
      }
    }
  };
}
```

Ở đây root, `user`, `settings` và `notifications` đều mới. Một selector chỉ phụ thuộc `user.settings.notifications` có reference mới để nhận biết update; snapshot S0 không bị mutate.

### 6.5. `Map`, `Set` và `Date`

```ts
const ids = new Set(['T-1']);
const map = new Map([['T-1', { done: false }]]);
const deadline = new Date('2026-01-01T00:00:00Z');

// SAI cho state lưu reference đang được theo dõi:
// ids.add('T-2');
// map.get('T-1')!.done = true;
// deadline.setUTCDate(2);

const nextIds = new Set(ids).add('T-2');
const nextMap = new Map(map);
nextMap.set('T-1', {
  ...map.get('T-1')!,
  done: true
});
const nextDeadline = new Date(deadline.getTime());
nextDeadline.setUTCDate(2);
```

`new Map(oldMap)` chỉ copy entries **nông**; object trong Map vẫn có thể chia sẻ reference. `Set/Map` và `Date` có mutator methods không bị TypeScript `Readonly<T>` thông thường chặn hết. NgRx Store thường ưu tiên **plain serializable objects/arrays** để làm việc với selectors, DevTools và persistence; nếu cần Map/Set, phải có policy clone, equality, serialization rõ.

### 6.6. Mảng ngoài mới, object trong cũ vẫn là alias

```ts
const oldTasks = [{ id: 'T-1', done: false }];
const newTasks = [...oldTasks];
newTasks[0].done = true; // SAI: oldTasks[0] cũng đã đổi!

console.log(Object.is(oldTasks, newTasks));       // false
console.log(Object.is(oldTasks[0], newTasks[0])); // true
console.log(oldTasks[0].done);                    // true
```

Đây là một dạng khó hơn: Signal root thấy array mới và render được, nhưng **snapshot trước bị phá hủy** và selector con nhận nguyên object reference có thể không nhận ra field vừa đổi. Không phải cứ UI có vẻ cập nhật là state đã bất biến.

## 7. NgRx Store: mutation phá reducer và selector memoization

NgRx Store dựa trên các action mô tả sự kiện, reducer đồng bộ tạo state mới và selector đọc dữ liệu dẫn xuất. Store có thể phát action đều đặn nhưng **không bảo đảm một selector đã thấy nested mutation** nếu reference của selector input vẫn là cũ.

### 7.1. NgRx model, actions và reducer đúng

Tệp `tasks.actions.ts`:

```ts
import { createAction, props } from '@ngrx/store';
import type { Task, TaskFilter } from './task-board.model';

export const tasksLoaded = createAction(
  '[Tasks API] Loaded',
  props<{ tasks: ReadonlyArray<Task> }>()
);

export const taskCompleted = createAction(
  '[Tasks Page] Completed',
  props<{ id: string }>()
);

export const taskRenamed = createAction(
  '[Tasks Page] Renamed',
  props<{ id: string; title: string }>()
);

export const taskTagAdded = createAction(
  '[Tasks Page] Tag Added',
  props<{ id: string; tag: string }>()
);

export const filterChanged = createAction(
  '[Tasks Page] Filter Changed',
  props<{ filter: TaskFilter }>()
);
```

Tệp `tasks.reducer.ts`:

```ts
import { createReducer, on } from '@ngrx/store';
import type { TaskBoardState, Task } from './task-board.model';
import { initialTaskBoardState } from './task-board.model';
import {
  tasksLoaded, taskCompleted, taskRenamed,
  taskTagAdded, filterChanged
} from './tasks.actions';

function copyTask(task: Task): Task {
  return {
    ...task,
    metadata: {
      ...task.metadata,
      tags: [...task.metadata.tags]
    }
  };
}

export const tasksReducer = createReducer(
  initialTaskBoardState,

  on(tasksLoaded, (state, { tasks }): TaskBoardState => ({
    ...state,
    // Không lưu trực tiếp mảng/object do caller có thể còn sở hữu.
    tasks: tasks.map(copyTask),
    version: state.version + 1
  })),

  on(taskCompleted, (state, { id }): TaskBoardState => {
    const target = state.tasks.find(task => task.id === id);
    if (!target || target.done) return state;

    return {
      ...state,
      tasks: state.tasks.map(task =>
        task.id === id
          ? { ...task, done: true }
          : task
      ),
      version: state.version + 1
    };
  }),

  on(taskRenamed, (state, { id, title }): TaskBoardState => {
    const cleanTitle = title.trim();
    const target = state.tasks.find(task => task.id === id);
    if (!target || !cleanTitle ||
        target.title === cleanTitle) return state;

    return {
      ...state,
      tasks: state.tasks.map(task =>
        task.id === id
          ? { ...task, title: cleanTitle }
          : task
      ),
      version: state.version + 1
    };
  }),

  on(taskTagAdded, (state, { id, tag }): TaskBoardState => {
    const cleanTag = tag.trim();
    const target = state.tasks.find(task => task.id === id);
    if (!target || !cleanTag ||
        target.metadata.tags.includes(cleanTag)) {
      return state;
    }

    return {
      ...state,
      tasks: state.tasks.map(task =>
        task.id === id
          ? {
              ...task,
              metadata: {
                ...task.metadata,
                tags: [...task.metadata.tags, cleanTag]
              }
            }
          : task
      ),
      version: state.version + 1
    };
  }),

  on(filterChanged, (state, { filter }): TaskBoardState =>
    state.filter === filter
      ? state
      : {
          ...state,
          filter,
          version: state.version + 1
        }
  )
);
```

**Điểm cốt lõi:** reducer không chỉnh sửa `state`, `state.tasks`, `task.done` hay `task.metadata.tags`. Khi `tasksLoaded` nhận payload từ Effects, code sao chép object cùng mảng nested để giảm nguy cơ một code path ngoài Store tiếp tục mutate action payload rồi phá state. Với payload nhiều tầng sâu hơn, cần chiến lược clone phù hợp schema/normalization.

### 7.2. NgRx selector memoization và stale result

Tệp `tasks.selectors.ts`:

```ts
import {
  createFeatureSelector, createSelector
} from '@ngrx/store';
import type { TaskBoardState } from './task-board.model';

export const selectTasksState =
  createFeatureSelector<TaskBoardState>('tasks');

export const selectTasks = createSelector(
  selectTasksState,
  state => state.tasks
);

export const selectCompletedCount = createSelector(
  selectTasks,
  tasks => tasks.filter(task => task.done).length
);

export const selectVisibleTasks = createSelector(
  selectTasks,
  createSelector(
    selectTasksState,
    state => state.filter
  ),
  (tasks, filter) => {
    if (filter === 'all') return tasks;
    return tasks.filter(task =>
      filter === 'completed' ? task.done : !task.done
    );
  }
);
```

Khi `selectTasks` vẫn trả **cùng array reference**, `selectCompletedCount` có thể tái sử dụng kết quả projector lần trước. Một reducer sai đột biến item trong mảng rồi return chính state cũ khiến các đầu vào selector không đổi reference. Even khi một action khác cập nhật field không liên quan và tạo root mới nhưng vẫn giữ cùng `tasks` reference, **selector đếm task** có thể vẫn lấy kết quả đã memoized cũ.

**Không gán mọi hiện tượng stale cho OnPush:** selector memoization và component check là **hai tầng khác nhau**. Việc ép render không buộc projector của selector chạy nếu inputs vẫn được xem là không đổi.

### 7.3. Đoạn reducer sai thường gặp

```ts
// SAI: mutate task tại chỗ.
on(taskCompleted, (state, { id }) => {
  const selected = state.tasks.find(task => task.id === id);
  if (selected) {
    // Cast cố ý minh họa code legacy/bỏ qua readonly.
    (selected as { done: boolean }).done = true;
  }
  return {
    ...state,
    version: state.version + 1
  };
});
```

Đoạn này **có root state mới** nhưng `state.tasks` và các Task bên trong vẫn cùng reference đã bị mutate. Vì thế selector `selectTasks` hoặc `selectCompletedCount` có thể không nhận ra thay đổi. Đây là lỗi khác `return state` trực tiếp, khó phát hiện hơn vì xem log root reference thấy đã đổi.

### 7.4. `Store.selectSignal` không chữa reducer mutation

Trong Angular:

```ts
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import {
  selectCompletedCount
} from './tasks.selectors';

@Component({
  selector: 'app-tasks-counter',
  standalone: true,
  template: `
    <p>Hoàn thành: {{ completed() }}</p>
  `
})
export class TasksCounterComponent {
  private readonly store = inject(Store);
  readonly completed = this.store.selectSignal(selectCompletedCount);
}
```

`selectSignal` giúp template Angular đọc kết quả selector qua Signal, nhưng **không kiểm từng field bên trong object có bị mutate**. Nó không thể suy ra một dependency change mà reducer/selector không thông báo. Muốn fix phải sửa reducer/reference discipline, không thay `select` bằng `selectSignal` rồi hy vọng.

### 7.5. Runtime checks và DevTools

NgRx hỗ trợ các runtime checks cho tính bất biến của state/action ở những phiên bản/cấu hình thích hợp; dự án có thể bật rõ trong cấu hình Store:

```ts
import type { ApplicationConfig } from '@angular/core';
import { provideStore } from '@ngrx/store';
import { tasksReducer } from './tasks.reducer';

export const appConfig: ApplicationConfig = {
  providers: [
    provideStore(
      { tasks: tasksReducer },
      {
        runtimeChecks: {
          strictStateImmutability: true,
          strictActionImmutability: true
        }
      }
    )
  ]
};
```

**Phân biệt hỗ trợ và bảo đảm:** checks có thể bắt một số mutation khi runtime phát hiện theo cách freeze/kiểm tra state, nhưng không thay thế TypeScript, unit tests và thiết kế immutable. Khả năng phát hiện cũng phụ thuộc cấu hình, build mode, extension và phiên bản NgRx. Nếu app dùng custom meta-reducer, library hoặc data types khác plain objects, cần kiểm chính sách tương thích thay vì giả định mọi mutation đều ném exception.

NgRx DevTools ghi lại các action/state snapshots; mutation làm mất tính chính xác của lịch sử, tái hiện và time travel. Một lịch sử có vẻ “state thay đổi trước action” là tín hiệu cần rà soát **aliasing và thay đổi ngoài reducer**.

## 8. NgRx Entity adapter và normalized state

Khi có hàng trăm hoặc hàng nghìn entities, thường nên lưu một bộ IDs và dictionary thay vì mảng object lớn được sao chép tùy tiện.

### 8.1. Entity model và adapter

Tệp `tasks-entities.reducer.ts`:

```ts
import {
  createEntityAdapter, EntityState
} from '@ngrx/entity';
import { createReducer, on } from '@ngrx/store';
import type { Task } from './task-board.model';
import {
  tasksLoaded, taskCompleted, taskTagAdded
} from './tasks.actions';

interface TaskEntitiesState extends EntityState<Task> {
  readonly loaded: boolean;
}

const adapter = createEntityAdapter<Task>({
  selectId: task => task.id
});

const initial = adapter.getInitialState({
  loaded: false
});

export const tasksEntitiesReducer = createReducer(
  initial,

  on(tasksLoaded, (state, { tasks }) =>
    adapter.setAll(
      tasks.map(task => ({
        ...task,
        metadata: {
          ...task.metadata,
          tags: [...task.metadata.tags]
        }
      })),
      { ...state, loaded: true }
    )
  ),

  on(taskCompleted, (state, { id }) => {
    const task = state.entities[id];
    if (!task || task.done) return state;

    // Adapter tạo state/entry phù hợp; không mutate entity cũ.
    return adapter.updateOne({
      id,
      changes: { done: true }
    }, state);
  }),

  on(taskTagAdded, (state, { id, tag }) => {
    const task = state.entities[id];
    const cleanTag = tag.trim();
    if (!task || !cleanTag ||
        task.metadata.tags.includes(cleanTag)) {
      return state;
    }

    return adapter.updateOne({
      id,
      changes: {
        metadata: {
          ...task.metadata,
          tags: [...task.metadata.tags, cleanTag]
        }
      }
    }, state);
  })
);

export const taskEntitySelectors = adapter.getSelectors();
```

**Không mutate rồi gọi adapter**:

```ts
// SAI: object trong entity dictionary đã bị sửa trước.
// state.entities[id]!.done = true;
// return adapter.updateOne({ id, changes: state.entities[id]! }, state);
```

Adapter giúp tạo immutable updates, nhưng **nó không tự clone mọi cấp bên trong `changes`**. Nếu `changes.metadata` tham chiếu một object nested đã mutate, snapshot trước vẫn có thể bị phá. Hãy tạo nested reference mới khi thay tags.

### 8.2. ID và thứ tự danh sách khác nhau

NgRx Entity `ids` biểu diễn entities hiện có trong cache. Với nhiều query/phân trang, các ID thuộc từng kết quả truy vấn cần registry/list state riêng (ví dụ `listIdsByQuery`). Không dùng `selectAll` của toàn entity cache để tuyên bố “đây là kết quả query hiện tại”.

Khi cập nhật entity immutable, một selector phụ thuộc entity đó có thể nhận reference mới; nhưng **query membership, filter/sort/page** có thể vẫn sai nếu server vừa thay title/category. Khi mutation thành công, ngoài sửa entity còn cần invalidate/refetch danh sách liên quan theo đúng context. Hai vấn đề **immutable update** và **cache freshness** khác nhau, thường xảy ra cùng lúc.

### 8.3. Khi nào normalization có lợi?

| Dạng state | Ưu điểm | Rủi ro nếu thiết kế sai |
| --- | --- | --- |
| `tasks: Task[]` | Đơn giản cho danh sách nhỏ | Copy mảng nhiều, alias nested |
| `{ids, entities}` | Truy cập/cập nhật theo ID, chia sẻ reference tốt | Update metadata nested vẫn có thể mutate |
| Query list IDs riêng | Phân biệt nhiều filter/page | Cần invalidation khi membership đổi |
| EntityState + canonical server revision | Hỗ trợ merge có policy | Revision cũ từ read replica có thể ghi đè nếu không guard |

Normalization không tự đảm bảo immutability nếu code bỏ qua adapter và sửa `entities[id]` trực tiếp. Cần sử dụng các lệnh adapter hoặc reducer update bất biến, kèm tests.

## 9. NgRx SignalStore: `patchState` không phải giấy phép mutate

NgRx SignalStore dùng Signals, `withState`, `withComputed` và `withMethods` để quản lý trạng thái. `patchState` cập nhật state từ các patch hợp lệ nhưng **không tự biết nested object đã bị sửa trước đó**.

### 9.1. Ví dụ SignalStore đúng

Tệp `tasks-signal.store.ts`:

```ts
import { computed } from '@angular/core';
import {
  patchState, signalStore, withComputed,
  withMethods, withState
} from '@ngrx/signals';
import type { Task } from './task-board.model';

interface SignalTasksState {
  readonly tasks: ReadonlyArray<Task>;
  readonly selectedId: string | null;
}

const initial: SignalTasksState = {
  tasks: [],
  selectedId: null
};

export const TasksSignalStore = signalStore(
  withState<SignalTasksState>(initial),

  withComputed(store => ({
    completedCount: computed(
      () => store.tasks().filter(task => task.done).length
    ),
    selectedTask: computed(() =>
      store.tasks().find(
        task => task.id === store.selectedId()
      ) ?? null
    )
  })),

  withMethods(store => ({
    load(tasks: ReadonlyArray<Task>): void {
      patchState(store, {
        tasks: tasks.map(task => ({
          ...task,
          metadata: {
            ...task.metadata,
            tags: [...task.metadata.tags]
          }
        }))
      });
    },

    complete(id: string): void {
      const current = store.tasks();
      if (!current.some(task =>
        task.id === id && !task.done
      )) return;

      patchState(store, {
        tasks: current.map(task =>
          task.id === id
            ? { ...task, done: true }
            : task
        )
      });
    },

    select(id: string | null): void {
      patchState(store, { selectedId: id });
    }
  }))
);
```

**Sai ở đâu nếu dùng mutation?**

```ts
// KHÔNG LÀM:
// const tasks = store.tasks();
// tasks[0].done = true;        // Mutate task nằm trong Signal.
// patchState(store, { tasks }); // Same array reference.
```

Thay vì vậy, dùng `map` trả array mới và object Task mới. `withComputed` chỉ hoạt động đáng tin cậy khi dependencies Signals được cập nhật đúng semantics.

### 9.2. `patchState` và shallow updates

Một patch:

```ts
patchState(store, { selectedId: 'T-1' });
```

chỉ thay field `selectedId`; không có lý do clone mọi Task. Ngược lại:

```ts
patchState(store, {
  tasks: store.tasks().map(task =>
    task.id === 'T-1'
      ? { ...task, done: true }
      : task
  )
});
```

đổi reference field `tasks` và object Task tương ứng. Hãy kiểm tra no-op/idempotency trước khi patch nếu cần tiết kiệm invalidations. **Đừng dùng `patchState(store,{tasks:store.tasks()})` như cách “đánh thức UI” sau khi đã mutate tasks**.

### 9.3. Component-scoped và root-scoped

`providers:[TasksSignalStore]` ở component tạo Store theo injector component, giúp mỗi instance có state riêng. Nếu Store root-scoped dùng cho dữ liệu user, logout/tenant switch phải reset/partition theo context; việc một component bị destroy không làm root state biến mất.

Scope phù hợp có thể giảm việc dữ liệu sai bị chia sẻ nhưng **không tự ngăn mutation**. Hai Store tách biệt vẫn có thể cùng trỏ vào một object mutable được truyền từ ngoài nếu không copy đầu vào ở boundary.

## 10. RxJS và `BehaviorSubject`: có emit nhưng UI vẫn có thể bỏ lỡ

Một lỗi khác là suy luận “`BehaviorSubject.next` luôn tạo update đúng”. `next` thực sự phát một giá trị đến subscribers hiện hành, kể cả reference giống cũ. Tuy nhiên **downstream** có thể dùng `distinctUntilChanged`, selectors, `toSignal` hoặc memoization dựa trên equality; các tầng này **có quyền bỏ qua emission** theo contract.

### 10.1. `next` cùng reference với mutation

```ts
import { BehaviorSubject, distinctUntilChanged, map } from 'rxjs';

interface CounterState {
  readonly stats: { completed: number };
}

const initial: CounterState = {
  stats: { completed: 1 }
};

const subject = new BehaviorSubject<CounterState>(initial);
const seen: number[] = [];

const subscription = subject.pipe(
  distinctUntilChanged(),
  map(state => state.stats.completed)
).subscribe(count => seen.push(count));

// SAI: sửa nested object hiện tại (cast minh họa).
(subject.value.stats as { completed: number }).completed = 2;
subject.next(subject.value); // Emit same reference.

console.log(seen); // [1], vì distinctUntilChanged bỏ same reference.
subscription.unsubscribe();
```

Nếu bỏ `distinctUntilChanged`, subscriber phía trên **có thể nhận số 2**, nhưng hành vi vẫn nguy hiểm: snapshot `initial` đã bị mutate và một selector/computed ở tầng khác có thể không nhận được update. Vì vậy sửa đúng là **tạo state mới**, không xóa `distinctUntilChanged` cho qua.

### 10.2. Cập nhật đúng với `BehaviorSubject`

```ts
const next: CounterState = {
  ...subject.value,
  stats: {
    ...subject.value.stats,
    completed: 3
  }
};

subject.next(next);
```

Nếu service công bố `readonly state$: Observable<CounterState>`, subscriber nên đọc qua `AsyncPipe` hoặc `toSignal`, không được sửa trực tiếp object lấy từ emission. Hãy giữ `BehaviorSubject` private, chỉ công bố Observable và các command hợp lệ.

### 10.3. `toSignal` không làm sâu dữ liệu trở thành reactive

```ts
import { toSignal } from '@angular/core/rxjs-interop';
import { computed } from '@angular/core';

// Đoạn sau phải chạy trong Angular injection context.
const stateSignal = toSignal(subject.asObservable(), {
  requireSync: true
});
const completed = computed(
  () => stateSignal().stats.completed
);
```

`BehaviorSubject` có giá trị đồng bộ ngay khi subscribe nên `requireSync:true` phù hợp với nguồn này (nếu không có operators làm mất emission đồng bộ). Nhưng khi gọi `subject.next(sameReference)` sau khi mutate, Signal do `toSignal` tạo ra có thể thấy **cùng reference theo equality mặc định** và không invalidated computed. Không dùng `requireSync` như cách bảo đảm mọi nested mutation được phát hiện; nó chỉ nói về emission đồng bộ ban đầu.

**Vòng đời:** `toSignal` sở hữu subscription theo injection context (trừ cấu hình đặc biệt) và nên tạo **một lần**, không tạo trong getter/template rồi vô tình có nhiều subscriptions vào cold HTTP.

### 10.4. Mutation trong `tap` cũng phá dữ liệu của subscriber khác

```ts
import { map, tap } from 'rxjs';

// SAI: sửa array nhận từ HTTP/cache rồi tiếp tục chia sẻ nó.
const sortedWrong$ = courses$.pipe(
  tap(courses => courses.sort((a, b) =>
    a.title.localeCompare(b.title)
  ))
);

// ĐÚNG: tạo mảng mới cho việc sắp xếp.
const sortedCorrect$ = courses$.pipe(
  map(courses => [...courses].sort((a, b) =>
    a.title.localeCompare(b.title)
  ))
);
```

Biến `courses$` trong snippet là `Observable<Course[]>` do API/facade cung cấp. Đoạn này minh họa **ranh giới biến đổi Observable**, không phải tệp độc lập. Nếu mảng được `shareReplay` hoặc cache service giữ lại, `tap(...sort)` có thể **âm thầm sửa bản cache** cho mọi subscriber, làm UI khác thấy thứ tự thay đổi mà không có sự kiện state chính thức.

### 10.5. `shareReplay` không đóng băng object đã replay

`shareReplay({bufferSize:1,refCount:true})` chia sẻ/có thể replay **cùng object references**, không biến chúng thành immutable. Subscriber A sửa `array[0]` thì subscriber B có thể đọc dữ liệu đã bị sửa dù không có HTTP mới. Cần xác định dữ liệu từ shared stream là **readonly theo contract**, và tránh trả bản tham chiếu có quyền mutate; clone dữ liệu ở boundary hoặc dùng immutable/normalized representation.

Chú ý: `shareReplay` quản lý subscription/replay, **không tự tạo invalidation** khi mutation server xảy ra. Khi HTTP PATCH thành công, cần cập nhật Store immutable và invalidate/refetch cache liên quan — đó là một trách nhiệm khác.

## 11. `readonly`, `Object.freeze`, `asReadonly` và defensive copying

### 11.1. Bốn cơ chế khác nhau

| Cơ chế | Bảo vệ chính | Giới hạn quan trọng |
| --- | --- | --- |
| TypeScript `readonly` / `ReadonlyArray` | Ngăn nhiều cú pháp gán, `push`/`splice` lúc type-check | Bị xóa khi runtime, cast/`any` vượt qua |
| Signal `asReadonly()` | Không cho consumer gọi `set`/`update` trên Signal công bố | Không freeze object được Signal chứa |
| `Object.freeze(object)` | Ngăn thay đổi property ở **object đó** tại runtime | Freeze nông; nested object còn mutable |
| Deep freeze cho plain objects | Ngăn mutate object/array nested của snapshot | Cần chi phí duyệt; không bảo vệ Map/Set/Date nội tại như nhiều người nghĩ |
| Defensive copy | Tách quyền sở hữu input/output references | Copy nông vẫn chia sẻ nested objects |
| NgRx runtime immutability checks | Hỗ trợ phát hiện mutation trong quy trình phát triển | Tùy cấu hình/phiên bản; không thay tests |

### 11.2. Vì sao `asReadonly` không đủ?

```ts
import { signal } from '@angular/core';

const mutable = signal({
  person: { name: 'Lan' }
});

const publicState = mutable.asReadonly();

// Không có publicState.set(...).
// Nhưng nếu model bên trong không khai báo readonly:
publicState().person.name = 'Mai'; // Mutation runtime vẫn có thể xảy ra.
```

Giải pháp: tách **command API** khỏi read API, dùng kiểu deep readonly nếu phù hợp, tránh công bố object có đường mutate không kiểm soát, và tạo snapshot mới khi cập nhật. Bất biến là **kỷ luật dữ liệu và quyền sở hữu**, không chỉ một modifier của Signal.

### 11.3. Deep readonly hỗ trợ type-check

```ts
type DeepReadonly<T> =
  T extends (...args: never[]) => unknown ? T :
  T extends ReadonlyArray<infer U> ?
    ReadonlyArray<DeepReadonly<U>> :
  T extends object ?
    { readonly [K in keyof T]: DeepReadonly<T[K]> } :
  T;

interface MutableView {
  title: string;
  tags: string[];
  settings: { compact: boolean };
}

type ImmutableView = DeepReadonly<MutableView>;

declare const view: ImmutableView;
// view.title = 'Khác';         // Lỗi TS.
// view.tags.push('angular');    // Lỗi TS.
// view.settings.compact = true; // Lỗi TS.
```

Helper này **minh họa** cho plain objects/arrays. Với class, Date, Map/Set, functions hoặc readonly brands, generic `DeepReadonly` thường cần quy tắc chuyên biệt; nếu dùng thư viện immutable types, phải xét model của ứng dụng và hiệu suất type-check.

### 11.4. Freeze plain data để fail nhanh trong test

```ts
function deepFreezePlain<T>(value: T): T {
  if (value === null || typeof value !== 'object') {
    return value;
  }
  if (Object.isFrozen(value)) return value;

  for (const child of Object.values(value)) {
    deepFreezePlain(child);
  }
  Object.freeze(value);
  return value;
}

const snapshot = deepFreezePlain({
  tasks: [
    { id: 'T-1', done: false }
  ]
});

// Strict mode: cố gán field đã freeze thường ném TypeError.
// snapshot.tasks[0].done = true;
```

Lưu ý: freeze không đệ quy vào các internal slots của `Map/Set/Date` chỉ bằng `Object.values`. `Object.freeze(new Map())` không làm `map.set(...)` ngừng hoạt động. Đối với state phức tạp, ưu tiên plain serializable objects hoặc công cụ immutable chuyên dụng có hợp đồng được test.

### 11.5. Defensive copy tại boundary API

Một lớp API có thể trả dữ liệu mới từ backend, nhưng component hoặc third-party library giữ reference để mutate sau này:

```ts
function ownTaskSnapshot(
  tasks: ReadonlyArray<Task>
): ReadonlyArray<Task> {
  return tasks.map(task => ({
    ...task,
    metadata: {
      ...task.metadata,
      tags: [...task.metadata.tags]
    }
  }));
}
```

Khi lưu dữ liệu từ nguồn bên ngoài vào state, clone **theo schema** tại boundary. Khi công bố state, không nên clone toàn bộ cây mỗi lần đọc vì làm mất memoization/structural sharing; thay vào đó công bố readonly view, API commands rõ, freeze/dev checks và bảo vệ các boundary dễ bị mutate.

### 11.6. `structuredClone` không phải phép màu cho mọi state

`structuredClone` có thể clone nhiều dạng data và có ích khi tách dữ liệu plain/structured cloneable. Nhưng nó có hạn chế với functions, một số class/prototype, DOM nodes, Signal/Observable và loại dữ liệu không cloneable; việc deep clone mỗi update cũng có thể đắt và **mất structural sharing**.

Khi chỉ đổi `task.done`, giải pháp thường tốt hơn là `map` hoặc Entity adapter cập nhật đúng nhánh, không deep clone toàn bộ app state. Deep clone có ích ở **boundary nhập snapshot lớn** hoặc khi tính toàn vẹn snapshot quan trọng hơn hiệu suất, nhưng phải được đánh giá rõ.

## 12. Cơ chế tưởng là sửa lỗi nhưng không bảo đảm correctness

### 12.1. “Gọi `markForCheck` hoặc `detectChanges` cho chắc”

Nếu `completedCount`/selector đang cache kết quả từ reference không đổi, ép component chạy change detection chỉ khiến template **đọc lại kết quả dẫn xuất đã cache**. Có thể tạm thấy binding trực tiếp thay đổi, tạo ảo giác đã sửa. Fix là tạo state mới và invalidation hợp lệ.

### 12.2. “Dùng `setTimeout` để UI cập nhật”

```ts
// SAI: biến bug state thành bug phụ thuộc thời gian.
tasks()[0].done = true;
setTimeout(() => {
  // Trigger refresh unrelated.
}, 0);
```

Timer không sửa aliasing, memoization hay snapshot đã mutate. Trên app zoneless/OnPush, việc “sau một lúc UI đổi” còn dễ che bug thật. Khi test, dùng scheduler ảo để kiểm timing của yêu cầu nghiệp vụ, **không thêm delay để qua test**.

### 12.3. “Ép emit chính object cũ”

```ts
// SAI: caller đã mutate state; root reference không đổi.
storeSignal.set(storeSignal());
behaviorSubject.next(behaviorSubject.value);
```

Với Signal equality mặc định, `set(sameRef)` thường không báo thay đổi. Với BehaviorSubject, `next(sameRef)` có emit ở nguồn nhưng có thể bị distinct/`toSignal`/selector bỏ. Cả hai đều không khôi phục snapshot cũ đã bị phá.

### 12.4. “Tạo shallow copy sau khi mutate”

```ts
// SAI: mutation xảy ra trước khi tạo array mới.
const current = tasks();
current[0].done = true;
tasks.set([...current]);
```

Signal có thể phát vì outer array mới, nhưng object của snapshot cũ đã bị mutate. Một child/selector phụ thuộc item reference vẫn có thể stale. Correct update phải **tạo item mới trước khi ghi**, không chỉnh sửa item cũ.

### 12.5. “Bỏ mọi comparator cho chắc”

Xóa `distinctUntilChanged` hay ép tất cả selectors recompute sẽ tăng công việc nhưng **không ngăn mutation**. Cần giữ sự kiện cập nhật đúng nghĩa, tham chiếu mới cho dữ liệu thay đổi và tests kiểm snapshots không đổi. Comparator chỉ nên thay khi chính contract equality là sai, không phải để che mutation.

## 13. Unit tests với Angular Signals: bắt lỗi trước khi nhìn UI

Trước khi test template hoặc HTTP, hãy chứng minh một computed **được invalidated khi state thực sự đổi** và các snapshots trước không bị mutate. Đây là test nhanh, deterministic, không cần chạy browser.

### 13.1. Reproduce bug: mutation không invalidated computed

Tệp `signal-mutation.spec.ts`:

```ts
import { computed, signal } from '@angular/core';

describe('Signal reference identity', () => {
  it('mutate nested item không làm computed tự tính lại', () => {
    const tasks = signal([
      { id: 'T-1', done: false },
      { id: 'T-2', done: true }
    ]);
    let evaluations = 0;
    const count = computed(() => {
      evaluations++;
      return tasks().filter(task => task.done).length;
    });

    expect(count()).toBe(1);
    expect(evaluations).toBe(1);

    // Cố ý tái hiện anti-pattern trong test phân tích.
    tasks()[0].done = true;

    expect(tasks()[0].done).toBeTrue();
    expect(count()).toBe(1); // Đã cache: stale.
    expect(evaluations).toBe(1);
  });

  it('update trả chính array cũ cũng không thông báo', () => {
    const tasks = signal([{ id: 'T-1', done: false }]);
    const oldRef = tasks();
    const count = computed(
      () => tasks().filter(task => task.done).length
    );
    expect(count()).toBe(0);

    tasks.update(current => {
      current[0].done = true;
      return current;
    });

    expect(tasks()).toBe(oldRef);
    expect(count()).toBe(0);
  });

  it('immutable update tạo reference mới và tính lại', () => {
    const tasks = signal([
      { id: 'T-1', done: false },
      { id: 'T-2', done: true }
    ]);
    const count = computed(
      () => tasks().filter(task => task.done).length
    );
    const previousArray = tasks();
    const previousTask = previousArray[0];

    expect(count()).toBe(1);
    tasks.update(current => current.map(task =>
      task.id === 'T-1'
        ? { ...task, done: true }
        : task
    ));

    expect(tasks()).not.toBe(previousArray);
    expect(tasks()[0]).not.toBe(previousTask);
    expect(tasks()[1]).toBe(previousArray[1]);
    expect(previousTask.done).toBeFalse();
    expect(count()).toBe(2);
  });
});
```

Hai test đầu **cố ý mô tả lỗi** để học sinh quan sát cơ chế; trong suite product, test chính nên đòi outcome đúng như test thứ ba. Test đầu pass không có nghĩa mutation là đúng — nó xác nhận vì sao code sai làm computed stale.

### 13.2. Test service theo các commands, không spy `update`

Tệp `task-board.store.spec.ts`:

```ts
import { TestBed } from '@angular/core/testing';
import { TaskBoardStore } from './task-board.store';

describe('TaskBoardStore immutable commands', () => {
  let store: TaskBoardStore;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [TaskBoardStore]
    });
    store = TestBed.inject(TaskBoardStore);
  });

  it('complete cập nhật count và không đổi snapshot cũ', () => {
    const before = store.state();
    const tasksBefore = before.tasks;
    const itemBefore = before.tasks[0];
    const unrelatedBefore = before.tasks[1];

    expect(store.completedCount()).toBe(1);
    store.complete('T-1');

    const after = store.state();
    expect(after).not.toBe(before);
    expect(after.tasks).not.toBe(tasksBefore);
    expect(after.tasks[0]).not.toBe(itemBefore);
    expect(after.tasks[1]).toBe(unrelatedBefore);
    expect(itemBefore.done).toBeFalse();
    expect(after.tasks[0].done).toBeTrue();
    expect(store.completedCount()).toBe(2);
    expect(after.version).toBe(before.version + 1);
  });

  it('complete đã xong là no-op, không tạo reference giả', () => {
    const before = store.state();
    store.complete('T-2');
    expect(store.state()).toBe(before);
    expect(store.completedCount()).toBe(1);
  });

  it('addTag tạo nhánh metadata/tags mới', () => {
    const before = store.state();
    const itemBefore = before.tasks[0];
    const metadataBefore = itemBefore.metadata;
    const tagsBefore = metadataBefore.tags;

    store.addTag('T-1', 'signals');
    const after = store.state();

    expect(after.tasks).not.toBe(before.tasks);
    expect(after.tasks[0]).not.toBe(itemBefore);
    expect(after.tasks[0].metadata).not.toBe(metadataBefore);
    expect(after.tasks[0].metadata.tags).not.toBe(tagsBefore);
    expect(tagsBefore).toEqual(['reactive']);
    expect(after.tasks[0].metadata.tags)
      .toEqual(['reactive', 'signals']);
    expect(after.tasks[1]).toBe(before.tasks[1]);
  });

  it('cách ly reference của object do caller đưa vào', () => {
    const external = {
      id: 'T-3',
      title: 'Kiểm thử deep copy',
      done: false,
      metadata: {
        category: 'testing',
        tags: ['external']
      }
    };

    store.add(external);
    const stored = store.tasks().find(task => task.id === 'T-3');
    expect(stored).toBeDefined();
    expect(stored).not.toBe(external);
    expect(stored!.metadata).not.toBe(external.metadata);
    expect(stored!.metadata.tags).not.toBe(external.metadata.tags);

    // Caller giữ quyền mutate dữ liệu riêng của mình.
    external.metadata.tags.push('changed-outside');
    external.title = 'Tên bị sửa bên ngoài';

    expect(stored!.title).toBe('Kiểm thử deep copy');
    expect(stored!.metadata.tags).toEqual(['external']);
  });

  it('đổi filter không sửa mảng tasks', () => {
    const before = store.state();
    store.setFilter('active');
    const after = store.state();

    expect(after).not.toBe(before);
    expect(after.tasks).toBe(before.tasks);
    expect(store.visibleTasks().map(task => task.id))
      .toEqual(['T-1']);
  });
});
```

Test structural sharing không đòi **mọi object phải thay tham chiếu**; ngược lại, việc kiểm `after.tasks[1]===before.tasks[1]` giúp phát hiện một deep clone toàn state không cần thiết. Đây là yêu cầu **hiệu suất và memoization** khi đã được thiết kế rõ, không phải bảo đảm chung của mọi immutable library.

### 13.3. Test custom equality có thể bỏ qua thay đổi có ý nghĩa

```ts
it('comparator thiếu field làm Signal bỏ lỡ update', () => {
  const state = signal(
    { query: 'angular', page: 1, sort: 'asc' },
    {
      equal: (a, b) =>
        a.query === b.query && a.page === b.page
    }
  );

  const sort = computed(() => state().sort);
  expect(sort()).toBe('asc');

  state.set({ query: 'angular', page: 1, sort: 'desc' });

  // Đúng theo comparator SAI, nhưng sai theo contract UI.
  expect(sort()).toBe('asc');
});
```

Comparator thật sự đúng phải xét mọi chiều ảnh hưởng consumer (ví dụ `sort`) hoặc dùng equality mặc định. Test này chỉ tái hiện lỗi; khi sửa comparator, expected theo contract phải là `'desc'`.

### 13.4. OnPush component test: click làm computed mới đúng

Tệp `task-board.component.spec.ts`:

```ts
import { TestBed } from '@angular/core/testing';
import { TaskBoardComponent } from './task-board.component';
import { TaskBoardStore } from './task-board.store';

it('OnPush UI cập nhật count sau command bất biến', () => {
  TestBed.configureTestingModule({
    imports: [TaskBoardComponent],
    providers: [TaskBoardStore]
  });

  const fixture = TestBed.createComponent(TaskBoardComponent);
  fixture.detectChanges();
  const store = TestBed.inject(TaskBoardStore);

  expect(store.completedCount()).toBe(1);
  expect(fixture.nativeElement.textContent)
    .toContain('Đã hoàn thành: 1');

  const button = fixture.nativeElement
    .querySelector('button') as HTMLButtonElement;
  button.click();
  fixture.detectChanges();

  expect(store.completedCount()).toBe(2);
  expect(fixture.nativeElement.textContent)
    .toContain('Đã hoàn thành: 2');
  fixture.destroy();
});
```

Test này chạy command thật và kiểm output thật; không spy vào `ChangeDetectorRef.markForCheck`, vì lời gọi mark không chứng minh computed đã nhận state change đúng.

## 14. Reducer/selector/Entity/SignalStore tests cho tính bất biến

### 14.1. Deep-freeze input state để fail sớm khi mutate

Để các tệp test độc lập có cùng dữ kiện, tạo fixture **dùng chung** thay vì import một `*.spec.ts` từ test khác.

Tệp `task-board.fixtures.ts`:

```ts
import type { TaskBoardState } from './task-board.model';

export function fixtureState(): TaskBoardState {
  return {
    filter: 'all',
    version: 10,
    tasks: [
      {
        id: 'T-1',
        title: 'Angular',
        done: false,
        metadata: {
          category: 'angular',
          tags: ['reactive']
        }
      },
      {
        id: 'T-2',
        title: 'RxJS',
        done: true,
        metadata: {
          category: 'rxjs',
          tags: ['testing']
        }
      }
    ]
  };
}
```

Tệp `tasks.reducer.spec.ts`:

```ts
import { tasksReducer } from './tasks.reducer';
import {
  taskCompleted, taskTagAdded, tasksLoaded
} from './tasks.actions';
import { fixtureState } from './task-board.fixtures';

function freezePlain<T>(value: T): T {
  if (value && typeof value === 'object' &&
      !Object.isFrozen(value)) {
    for (const inner of Object.values(value)) {
      freezePlain(inner);
    }
    Object.freeze(value);
  }
  return value;
}

it('taskCompleted không sửa frozen state đầu vào', () => {
  const before = freezePlain(fixtureState());
  const tasksBefore = before.tasks;
  const targetBefore = before.tasks[0];
  const otherBefore = before.tasks[1];

  const after = tasksReducer(
    before, taskCompleted({ id: 'T-1' })
  );

  expect(after).not.toBe(before);
  expect(after.tasks).not.toBe(tasksBefore);
  expect(after.tasks[0]).not.toBe(targetBefore);
  expect(after.tasks[1]).toBe(otherBefore);
  expect(targetBefore.done).toBeFalse();
  expect(after.tasks[0].done).toBeTrue();
  expect(after.version).toBe(11);
});

it('tag update tạo metadata và tags mới, không mutate payload', () => {
  const before = freezePlain(fixtureState());
  const oldItem = before.tasks[0];
  const after = tasksReducer(
    before,
    taskTagAdded({ id: 'T-1', tag: 'signals' })
  );

  expect(after.tasks[0]).not.toBe(oldItem);
  expect(after.tasks[0].metadata).not.toBe(oldItem.metadata);
  expect(after.tasks[0].metadata.tags).not.toBe(oldItem.metadata.tags);
  expect(oldItem.metadata.tags).toEqual(['reactive']);
  expect(after.tasks[0].metadata.tags)
    .toEqual(['reactive', 'signals']);
});

it('tasksLoaded không giữ reference mutable của action payload', () => {
  const external = [
    {
      id: 'T-3',
      title: 'API',
      done: false,
      metadata: {
        category: 'backend',
        tags: ['http']
      }
    }
  ];

  const after = tasksReducer(
    fixtureState(),
    tasksLoaded({ tasks: external })
  );

  expect(after.tasks).not.toBe(external);
  expect(after.tasks[0]).not.toBe(external[0]);
  expect(after.tasks[0].metadata.tags)
    .not.toBe(external[0].metadata.tags);

  external[0].metadata.tags.push('mutated-outside');
  expect(after.tasks[0].metadata.tags).toEqual(['http']);
});
```

Freeze giúp bắt mutation **lúc chạy**, trong khi kiểm reference/snapshot làm rõ hợp đồng và không bị phụ thuộc hoàn toàn vào môi trường runtime. Không nên deep freeze mọi state production ở mỗi update nếu performance không cho phép; dùng dev checks/tests theo chính sách.

### 14.2. Selector test: cùng input reference sẽ bị memoize

```ts
import {
  selectCompletedCount
} from './tasks.selectors';
import { tasksReducer } from './tasks.reducer';
import { taskCompleted } from './tasks.actions';

it('immutable reducer làm selector count tính đúng', () => {
  const before = fixtureState();
  const stateBefore = { tasks: before };
  expect(selectCompletedCount(stateBefore)).toBe(1);

  const after = tasksReducer(
    before,
    taskCompleted({ id: 'T-1' })
  );

  expect(selectCompletedCount({ tasks: after })).toBe(2);
  expect(before.tasks[0].done).toBeFalse();
});

it('cùng reference sau mutation có thể trả memoized result cũ', () => {
  const before = fixtureState();
  const root = { tasks: before };
  expect(selectCompletedCount(root)).toBe(1);

  // Cố ý tái hiện anti-pattern với cast trong test chẩn đoán.
  (before.tasks[0] as { done: boolean }).done = true;

  expect(selectCompletedCount(root)).toBe(1);
  expect(before.tasks[0].done).toBeTrue();
});
```

Đây là hai tests có mục tiêu khác nhau: test thứ nhất bảo vệ reducer đúng; test thứ hai **giải thích** vì sao cùng tham chiếu là nguy hiểm. Nếu một refactor vô tình bỏ `map` immutable, test thứ nhất phải fail hoặc freeze throw — không chấp nhận sửa expected thành stale value.

### 14.3. Entity adapter: cập nhật một entity không sửa entity khác

Tệp `tasks-entities.reducer.spec.ts`:

```ts
import {
  tasksEntitiesReducer
} from './tasks-entities.reducer';
import {
  tasksLoaded, taskCompleted, taskTagAdded
} from './tasks.actions';
import { fixtureState } from './task-board.fixtures';

it('Entity adapter thay entity đã đổi, giữ reference entity khác', () => {
  const initial = tasksEntitiesReducer(undefined, {
    type: '@@INIT'
  });

  const loaded = tasksEntitiesReducer(
    initial,
    tasksLoaded({
      tasks: fixtureState().tasks
    })
  );
  const oldTarget = loaded.entities['T-1']!;
  const oldOther = loaded.entities['T-2']!;

  const next = tasksEntitiesReducer(
    loaded,
    taskCompleted({ id: 'T-1' })
  );

  expect(next.entities['T-1']).not.toBe(oldTarget);
  expect(next.entities['T-1']?.done).toBeTrue();
  expect(oldTarget.done).toBeFalse();
  expect(next.entities['T-2']).toBe(oldOther);
});

it('Entity adapter tag update không sửa nested tags cũ', () => {
  const initial = tasksEntitiesReducer(undefined, {
    type: '@@INIT'
  });
  const loaded = tasksEntitiesReducer(
    initial,
    tasksLoaded({ tasks: fixtureState().tasks })
  );
  const oldTarget = loaded.entities['T-1']!;

  const updated = tasksEntitiesReducer(
    loaded,
    taskTagAdded({ id: 'T-1', tag: 'signals' })
  );

  expect(oldTarget.metadata.tags).toEqual(['reactive']);
  expect(updated.entities['T-1']!.metadata.tags)
    .toEqual(['reactive', 'signals']);
  expect(updated.entities['T-1']!.metadata.tags)
    .not.toBe(oldTarget.metadata.tags);
});
```

Adapter test không assert “`updateOne` đã được gọi đúng một lần”. Nó kiểm **input snapshot không đổi** và **entity mới có dữ liệu đúng** — bền hơn nếu reducer đổi sang một immutable implementation tương đương.

### 14.4. SignalStore test: computed cập nhật, item cũ không mutate

Tệp `tasks-signal.store.spec.ts`:

```ts
import { TestBed } from '@angular/core/testing';
import { TasksSignalStore } from './tasks-signal.store';
import { fixtureState } from './task-board.fixtures';

it('SignalStore complete tạo immutable array và computed mới', () => {
  TestBed.configureTestingModule({
    providers: [TasksSignalStore]
  });

  const store = TestBed.inject(TasksSignalStore);
  store.load(fixtureState().tasks);

  expect(store.completedCount()).toBe(1);
  const previous = store.tasks();
  const previousTarget = previous[0];
  const previousOther = previous[1];

  store.complete('T-1');

  expect(store.tasks()).not.toBe(previous);
  expect(store.tasks()[0]).not.toBe(previousTarget);
  expect(store.tasks()[1]).toBe(previousOther);
  expect(previousTarget.done).toBeFalse();
  expect(store.completedCount()).toBe(2);
});
```

Với SignalStore, đọc trực tiếp `store.tasks()`/`store.completedCount()` và kết quả commands là đủ cho unit test này. Không cần `provideMockActions` vì `patchState` không tự phát global NgRx actions. Nếu method gọi HTTP, bổ sung HttpTestingController test cancellation/stale response theo owner.

## 15. HTTP, cancellation và kết quả cũ: immutability chỉ là một nửa

Một implementation có thể update state **bất biến** nhưng vẫn sai nếu chấp nhận response HTTP từ query/user cũ. Ngược lại, xử lý latest-wins bằng `switchMap` vẫn có thể giữ object reference mutable do backend trả về. Ứng dụng reactive đúng cần **cả hai**:

1. **Reference correctness:** state snapshot và entities được copy/update immutable.
2. **Temporal/context correctness:** chỉ kết quả thuộc request và ngữ cảnh còn hợp lệ mới được commit.

### 15.1. Race và aliasing thường xuất hiện cùng nhau

```text
T0: User A, query='angular', GET A đang pending
T1: User A sửa Task T-1.done=true ở UI
T2: User chuyển sang query='rxjs', GET B bắt đầu
T3: GET B trả mảng Task[] -> UI ready B
T4: GET A trả muộn object Task đã chia sẻ từ cache cũ
T5: UI vô tình mutate Task của A bằng sort/push hoặc gán field

Hậu quả có thể gồm:
  - Kết quả A ghi đè B (thiếu request guard)
  - Snapshot B bị đổi ngầm (alias từ cache/HTTP)
  - Selector/computed tiếp tục hiện số cũ (same ref)
```

Chỉ sử dụng `switchMap` không giải quyết mọi callback bên ngoài RxJS hoặc mutation object đã lưu. Chỉ clone array không giải quyết callback đến từ user/tenant khác. Hai loại kiểm thử cần được viết riêng.

### 15.2. Ví dụ facade sở hữu HTTP và Signal

Tệp `remote-tasks.facade.ts`:

```ts
import {
  Injectable, computed, inject, signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import {
  takeUntilDestroyed
} from '@angular/core/rxjs-interop';
import {
  Subject, catchError, map, of, switchMap, takeUntil
} from 'rxjs';
import type { Task } from './task-board.model';

interface DataContext {
  readonly tenantId: string;
  readonly userId: string;
}

type RemotePhase = 'idle' | 'loading' | 'ready' |
  'empty' | 'error' | 'cancelled';

interface RemoteState {
  readonly context: DataContext | null;
  readonly epoch: number;
  readonly requestId: number | null;
  readonly query: string;
  readonly phase: RemotePhase;
  readonly items: ReadonlyArray<Task>;
  readonly error: string | null;
}

interface FetchCommand {
  readonly context: DataContext;
  readonly epoch: number;
  readonly requestId: number;
  readonly query: string;
}

type FetchResult =
  | (FetchCommand & {
      readonly kind: 'success';
      readonly tasks: ReadonlyArray<Task>;
    })
  | (FetchCommand & {
      readonly kind: 'error';
    });

function contextKey(value: DataContext): string {
  return JSON.stringify([value.tenantId, value.userId]);
}

function copyTasks(tasks: ReadonlyArray<Task>):
  ReadonlyArray<Task> {
  return tasks.map(task => ({
    ...task,
    metadata: {
      ...task.metadata,
      tags: [...task.metadata.tags]
    }
  }));
}

@Injectable({ providedIn: 'root' })
export class RemoteTasksFacade {
  private readonly http = inject(HttpClient);
  private readonly requests$ = new Subject<FetchCommand>();
  private readonly stop$ = new Subject<void>();
  private readonly writable = signal<RemoteState>({
    context: null,
    epoch: 0,
    requestId: null,
    query: '',
    phase: 'idle',
    items: [],
    error: null
  });
  private nextId = 0;

  readonly state = this.writable.asReadonly();
  readonly completed = computed(
    () => this.state().items.filter(task => task.done).length
  );

  constructor() {
    this.requests$.pipe(
      switchMap(command =>
        this.http.get<Task[]>(
          '/api/tenants/' +
            encodeURIComponent(command.context.tenantId) +
            '/tasks',
          { params: { q: command.query } }
        ).pipe(
          map((tasks): FetchResult => ({
            ...command,
            kind: 'success',
            tasks
          })),
          catchError(() => of<FetchResult>({
            ...command,
            kind: 'error'
          })),
          takeUntil(this.stop$)
        )
      ),
      takeUntilDestroyed()
    ).subscribe(result => {
      const current = this.writable();
      if (
        current.context === null ||
        current.phase !== 'loading' ||
        current.requestId !== result.requestId ||
        current.epoch !== result.epoch ||
        contextKey(current.context) !==
          contextKey(result.context)
      ) {
        return; // Result cũ hoặc đã Cancel/đổi context.
      }

      if (result.kind === 'error') {
        this.writable.update(state => ({
          ...state,
          phase: 'error',
          requestId: null,
          error: 'Không tải được công việc.',
          items: []
        }));
        return;
      }

      const items = copyTasks(result.tasks);
      this.writable.update(state => ({
        ...state,
        items,
        requestId: null,
        phase: items.length ? 'ready' : 'empty',
        error: null
      }));
    });
  }

  activate(context: DataContext | null): void {
    const previous = this.writable();
    if (
      previous.context !== null &&
      context !== null &&
      contextKey(previous.context) === contextKey(context)
    ) return;
    if (previous.context === null && context === null) return;

    this.stop$.next(); // Hủy GET của context cũ.
    this.writable.set({
      context: context === null ? null : { ...context },
      epoch: previous.epoch + 1,
      requestId: null,
      query: '',
      phase: 'idle',
      items: [],
      error: null
    });
  }

  search(rawQuery: string): void {
    const state = this.writable();
    if (state.context === null) return;

    const query = rawQuery.trim();
    if (!query) {
      this.stop$.next();
      this.writable.update(old => ({
        ...old,
        requestId: null,
        query: '',
        phase: 'idle',
        items: [],
        error: null
      }));
      return;
    }

    const command: FetchCommand = {
      context: { ...state.context },
      epoch: state.epoch,
      requestId: ++this.nextId,
      query
    };

    this.writable.update(old => ({
      ...old,
      query,
      phase: 'loading',
      requestId: command.requestId,
      items: [],
      error: null
    }));
    this.requests$.next(command);
  }

  cancel(): void {
    const state = this.writable();
    if (state.phase !== 'loading') return;
    this.writable.update(old => ({
      ...old,
      phase: 'cancelled',
      requestId: null
    }));
    this.stop$.next();
  }
}
```

Đây là **một phương án facade dùng Signals + RxJS**; không dùng song song với NgRx global Store hoặc SignalStore khác để cùng sở hữu GET này. `switchMap` unsubscribe request A khi query B đến, `stop$` dừng GET khi Cancel/context switch, token `epoch+requestId+context` ngăn result cũ commit. `copyTasks` tách object/array API khỏi state để giảm rủi ro mutation ngoài owner.

**Giới hạn rõ ràng:** `HttpClient.get<Task[]>()` là generic TypeScript, không validate runtime JSON. Sản phẩm có dữ liệu không tin cậy cần validate schema trước `copyTasks`. Facade này chưa có policy timeout/retry/dedupe hay cache invalidation do mutation server; chúng là hợp đồng độc lập cần bổ sung và test khi yêu cầu.

### 15.3. HTTP integration test: data và quyền sở hữu snapshot

Tệp `remote-tasks.facade.spec.ts`:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { RemoteTasksFacade } from './remote-tasks.facade';

describe('RemoteTasksFacade immutable HTTP state', () => {
  let facade: RemoteTasksFacade;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        RemoteTasksFacade,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    facade = TestBed.inject(RemoteTasksFacade);
    http = TestBed.inject(HttpTestingController);
    facade.activate({ tenantId: 'T-1', userId: 'U-1' });
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));

  function expectSearch(tenant: string, query: string) {
    return http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/tenants/' + tenant + '/tasks' &&
      req.params.get('q') === query
    );
  }

  it('GET success lưu snapshot riêng, không chia sẻ array API', () => {
    const apiPayload = [{
      id: 'T-1',
      title: 'API',
      done: false,
      metadata: { category: 'angular', tags: ['reactive'] }
    }];

    facade.search('angular');
    expect(facade.state().phase).toBe('loading');
    expectSearch('T-1', 'angular').flush(apiPayload);

    const stored = facade.state().items;
    expect(facade.state().phase).toBe('ready');
    expect(stored).not.toBe(apiPayload);
    expect(stored[0]).not.toBe(apiPayload[0]);
    expect(stored[0].metadata.tags)
      .not.toBe(apiPayload[0].metadata.tags);

    apiPayload[0].metadata.tags.push('outside');
    expect(stored[0].metadata.tags).toEqual(['reactive']);
  });

  it('query B hủy A, B là dữ liệu hiện hành', () => {
    facade.search('angular');
    const oldGet = expectSearch('T-1', 'angular');

    facade.search('rxjs');
    expect(oldGet.cancelled).toBeTrue();
    expect(facade.state().phase).toBe('loading');

    expectSearch('T-1', 'rxjs').flush([{
      id: 'R-1',
      title: 'RxJS',
      done: true,
      metadata: { category: 'rxjs', tags: [] }
    }]);

    expect(facade.state().query).toBe('rxjs');
    expect(facade.state().items[0].id).toBe('R-1');
    expect(facade.completed()).toBe(1);
  });

  it('đổi tenant reset và hủy GET cũ', () => {
    facade.search('private');
    const oldGet = expectSearch('T-1', 'private');
    const previousEpoch = facade.state().epoch;

    facade.activate({ tenantId: 'T-2', userId: 'U-2' });

    expect(oldGet.cancelled).toBeTrue();
    expect(facade.state().epoch).toBe(previousEpoch + 1);
    expect(facade.state().items).toEqual([]);
    expect(facade.state().phase).toBe('idle');

    facade.search('rxjs');
    expectSearch('T-2', 'rxjs').flush([]);
    expect(facade.state().phase).toBe('empty');
  });
});
```

Tests này bảo vệ **hai ranh giới**: dữ liệu API không còn alias trực tiếp với state và GET stale bị unsubscribe/không commit. `TestRequest.cancelled===true` là bằng chứng hủy **subscription phía client**, không chứng minh backend đã dừng xử lý request.

### 15.4. Khi mutation server thành công nhưng GET cũ vẫn có thể trả muộn

Giả sử user đánh dấu Task xong qua PATCH, server trả Task canonical mới nhưng GET list cũ đang pending. Nếu PATCH success chỉ mutate `state.items[0].done=true`, cả **immutability** và **freshness** đều sai.

Lựa chọn đúng thường là:

1. Cập nhật Task canonical bất biến: thay object Task theo ID, tạo nhánh state mới.
2. Đánh dấu list/query cache liên quan là stale, tăng version/epoch hoặc request token thích hợp.
3. Hủy GET cũ nếu còn pending; reducer/SignalStore guard ngăn result stale kể cả khi không thể abort task gốc.
4. Revalidate theo chính sách, lưu ý GET mới từ read replica đôi khi còn có revision cũ — cần policy revision/ETag nếu backend yêu cầu read-your-writes.

**Đừng trộn khái niệm:** “Signal không phát vì cùng reference” là lỗi **notification/immutability**; “GET A trả sau PATCH và ghi đè dữ liệu mới” là lỗi **temporal consistency**. Một flow có thể gặp cả hai, và cần tests phân biệt.

## 16. Quy trình chẩn đoán khi dữ liệu đã đổi mà UI không cập nhật

### 16.1. Quan sát đúng ranh giới

Khi gặp lỗi “click xong DevTools thấy object mới nhưng UI cũ”, đừng thêm `detectChanges` ngay. Hãy trả lời:

1. **Ai sở hữu dữ liệu?** Private writable Signal, NgRx Store, SignalStore, BehaviorSubject hay object cục bộ của component?
2. **Command nào đã chạy?** Button handler, Effect, reducer hay callback HTTP?
3. **Đã mutate trực tiếp chưa?** Tìm `push`, `splice`, `sort`, `reverse`, `obj.field=`, `Object.assign(old,...)`, `Map.set` và `Set.add` ở các đường ghi state.
4. **Reference nào đổi?** So `Object.is(before,after)` ở root, array, entity, nested metadata; đừng chỉ in nội dung JSON vì hai reference khác nhau vẫn có thể chứa dữ liệu giống nhau.
5. **Snapshot trước có bị sửa không?** Lưu một `before` trước command, kiểm lại `before.tasks[0].done` sau command.
6. **Computed/selector có invalidated không?** Kiểm số lần projector/chuyển giá trị trong test, không phụ thuộc DevTools render.
7. **Component có được check không?** Với OnPush, xem Signal/template dependencies và input reference. Nếu computed stale, việc check thêm chưa chắc giải quyết.
8. **Có object alias từ API/cache không?** Kiểm source payload, `shareReplay`, input props, third-party library, defensive copy.
9. **Có async result lỗi thời không?** Nếu state immutable nhưng dữ liệu vẫn sai, kiểm requestId/context/epoch và cancellation.
10. **Viết regression test tại boundary:** unit Signal/computed; reducer/selector; HTTP/OnPush integration nếu cần.

### 16.2. Kỹ thuật log reference có mục đích

```ts
const before = store.state();
const taskBefore = before.tasks.find(t => t.id === 'T-1');

store.complete('T-1');

const after = store.state();
const taskAfter = after.tasks.find(t => t.id === 'T-1');

console.table({
  rootSame: Object.is(before, after),
  tasksArraySame: Object.is(before.tasks, after.tasks),
  taskSame: Object.is(taskBefore, taskAfter),
  oldTaskStillFalse: taskBefore?.done === false,
  newTaskTrue: taskAfter?.done === true
});
```

Đây là **kỹ thuật debug cục bộ**, không giữ log toàn bộ state (có thể có PII/access token) trong production. Khi cần quan sát entity riêng tư, chỉ log metadata/ID đã được phép và sanitize. Test tự động dùng `expect(...).toBe(...)` sẽ bền hơn log tay.

### 16.3. Diễn giải kết quả

| Root same? | Array same? | Changed entity same? | Khả năng lỗi |
| --- | --- | --- | --- |
| Có | Có | Có | Mutation tại chỗ; Signal hoặc Store không nhận thay đổi |
| Không | Có | Có | Chỉ đổi root; selector phụ thuộc array/entity vẫn stale |
| Không | Không | Có | Copy array nhưng mutate item; snapshot cũ bị sửa |
| Không | Không | Không | Thường là immutable path đúng; vẫn kiểm nested references và async freshness |

Nếu root/array/entity đều mới nhưng nested `metadata.tags` vẫn cùng reference **và tags vừa bị mutate**, vẫn sai. Cần tiếp tục so theo đúng đường dẫn thay đổi.

### 16.4. Decision tree

```text
UI không cập nhật?
   |
   +-- State thật sự được ghi bởi command chưa?
   |      |
   |      +-- Chưa -> kiểm handler/Effects/API
   |      |
   |      +-- Rồi
   |           |
   |           +-- Có mutate object/array cũ?
   |           |      |
   |           |      +-- Có -> sửa immutable update
   |           |      +-- Không
   |           |             |
   |           |             +-- Computed/selector đọc đúng dependency?
   |           |             +-- Custom equality có bỏ field?
   |           |             +-- OnPush input reference đã thay?
   |           |
   |           +-- Kết quả bất đồng bộ đúng request/context?
   |                  |
   |                  +-- Không -> switch/cancel/epoch guard
   |                  +-- Có -> kiểm UI subscriptions/ownership
   |
   +-- Regression tests:
          immutable snapshots + Signal/selector output
          + HTTP cancellation/context + DOM behavior
```

## 17. Chọn primitive và phạm vi cập nhật

### 17.1. Một bảng so sánh thực dụng

| Primitive | Ai sở hữu writable state? | Cách thay đổi đúng | Anti-pattern thường gặp |
| --- | --- | --- | --- |
| Angular `signal` | Service/component có writable Signal | `set(newValue)` / `update(old => newValue)` | `signal().x=...` hoặc update return old |
| Angular `computed` | Không writable, đọc dependencies | Dẫn xuất thuần từ Signals đã được thông báo | Mutate trong computed/effect để “đồng bộ” |
| NgRx Store | Reducer sau action | Return state mới, clone nhánh thay | Mutate `state.entities[id]` rồi return state |
| NgRx Entity | Reducer + adapter | `updateOne`/`upsertMany` với changes immutable | Sửa entity trước khi gọi adapter |
| NgRx SignalStore | `withMethods` + `patchState` | Patch bằng reference mới cho field/nhánh đổi | Mutate `store.tasks()` rồi patch same ref |
| RxJS `BehaviorSubject` | Private subject trong service | `next(newSnapshot)`, chủ động quản lý equality | `value.item.done=true;next(value)` |
| `toSignal` | Subscription từ Observable | Observable phát snapshot có semantics đúng | Tin `toSignal` sẽ theo dõi deep object mutation |

Không có primitive nào tự biến một object mutable được trả từ API thành immutable nếu app tiếp tục chia sẻ reference cho consumer có quyền sửa. Lựa chọn primitive dựa trên **hợp đồng đọc/ghi, vòng đời, concurrency, selector và ownership**, không dựa vào hy vọng “framework tự nhận mọi thay đổi”.

### 17.2. Khi nào tạo object mới, khi nào reuse?

- **Cập nhật Task T-1:** tạo root + tasks array + T-1 mới; reuse T-2 nếu không đổi.
- **Chỉ đổi filter:** tạo root mới, giữ tasks array và entities nguyên.
- **Đổi nested tags T-1:** tạo root + array + T-1 + metadata + tags mới.
- **No-op:** không có Task ID đó, title sau trim không đổi, tag đã tồn tại → có thể trả đúng state trước.
- **Nhận full server snapshot:** copy/normalize dữ liệu mới ở boundary, thay thế theo revision/context policy.
- **Logout/đổi tenant:** reset/partition theo context, không giữ data riêng của phiên trước trong active view.

### 17.3. Hiệu năng: immutable không có nghĩa clone tất cả

Giả sử 10.000 Tasks; thay một Task bằng:

```ts
const next = current.map(task =>
  task.id === selectedId
    ? { ...task, done: true }
    : task
);
```

cần duyệt mảng O(n) và tạo mảng mới, nhưng **không clone 9.999 Task còn lại**. Với bảng lớn/cập nhật thường xuyên, NgRx Entity/normalized dictionary giúp truy cập theo ID, selectors theo entity và phân trang. Nếu vẫn có yêu cầu `selectAll` lớn mỗi frame, cần xem lại granularity/selectors/virtual scrolling. Đừng quay về mutation để “tối ưu”; hãy cải thiện representation và đường phụ thuộc.

### 17.4. Deep equality hay identity?

Deep equality có thể giảm emission của snapshot mới nhưng **tốn chi phí so sánh**, và nếu cả hai tham số comparator bị mutate trỏ vào cùng object thì không thể phục hồi bản cũ để so. Identity mặc định + immutable writes thường dễ dự đoán hơn. Custom equality chỉ nên dùng khi tiêu chí “hai state tương đương” được xác định rõ theo business contract, ví dụ search query normalized.

## 18. Bảng anti-pattern và cách sửa

| Mẫu sai | Vì sao nguy hiểm | Cách sửa có thể test |
| --- | --- | --- |
| `signal().items.push(x)` | Không gọi setter, same ref | `update(s => ({...s,items:[...s.items,x]}))` |
| `signal.update(xs => {xs.push(x);return xs;})` | Trả array cũ, equality bỏ | Return `[...xs,x]` |
| `signal().item.done=true` | Computed không invalidated | Clone item theo ID trong updater |
| `signal.set(signal())` sau mutation | Same reference | Cập nhật immutable từ snapshot chưa bị mutate |
| `asReadonly()` rồi consumer mutate nested | Readonly view không deep freeze | Readonly model + commands + defensive ownership |
| `Object.assign(state,patch)` | Mutate state gốc | `{...state,...patch}` và copy nested |
| `{...state}` sau khi mutate nested | Snapshot cũ vẫn bị sửa | Clone toàn bộ đường dẫn thay đổi |
| `[...items]` rồi mutate `items[0]` | Item vẫn alias | `map(item=>id?{...item,...}:item)` |
| `array.sort(...)` trên state | Sort đổi mảng cũ tại chỗ | `[...array].sort(...)` hoặc `toSorted` |
| `array.reverse()` trên state | Đảo thứ tự cache ngoài ý muốn | `[...array].reverse()` |
| `array.splice(...)` trên state | Mất phần tử trong snapshot cũ | `filter`/`slice`/`toSpliced` |
| `Map.set` hoặc `Set.add` trên state cũ | Same collection reference | Clone container và values liên quan |
| `date.setTime` trên Date state | Internal Date đổi tại chỗ | `new Date(old.getTime())` rồi sửa |
| `behaviorSubject.value.x=...;next(value)` | distinct/toSignal có thể bỏ | `next(newSnapshot)` |
| Mutate trong `tap` HTTP/cache | Subscriber khác nhận object đã sửa | `map` tạo snapshot mới |
| Mutate object trả từ `shareReplay` | Cùng reference cho nhiều subscribers | Readonly contract + copy boundary |
| Reducer `return state` sau mutate | Selector/Store có thể không phát | Return immutable new state |
| Reducer return new root, giữ nested mutated | Selector nested vẫn stale | Clone nhánh nested bị đổi |
| `adapter.updateOne` nhưng `changes` đã mutate | Old entity snapshot bị phá | Tạo immutable changes trước adapter |
| `patchState(store,{tasks:store.tasks()})` | Same nested ref, stale computed | `map`/spread tạo array+entity mới |
| Custom equality bỏ field quan trọng | New value được coi “equal” | Comparator đúng business contract |
| `detectChanges` chữa stale computed | Computed vẫn cache giá trị cũ | Fix state update/selector dependency |
| `setTimeout` để UI “tự tươi” | Race/flaky, không sửa data | Immediate immutable transition |
| Deep clone mọi thứ mỗi event | Tốn bộ nhớ/CPU, mất sharing | Structural sharing/normalized state |
| Chỉ test giá trị cuối | Không biết snapshot cũ có bị mutate | Freeze + identity + old/new assertions |
| Chỉ test root reference khác | Nested item vẫn có thể alias | Kiểm đường tham chiếu thay đổi |
| Chỉ test UI sau click khác | Change detection có thể che bug | Test computed/selector trực tiếp |
| Chỉ dùng `switchMap` chống stale dữ liệu | Callback ngoài pipeline còn đến muộn | RequestId/context/epoch guard |
| Chỉ sửa entity sau PATCH | Query membership/count có thể stale | Invalidate/refetch dependencies |
| Dùng `readonly` rồi tin runtime an toàn | JS/cast có thể mutate | Tests, freeze/dev checks, ownership |

### 18.1. Quy trình review code trước khi merge

Review theo chiều **đường ghi dữ liệu** thay vì chỉ nhìn template:

1. Mọi state-changing command có đi qua một owner rõ ràng không?
2. Reducer/updater có dùng mutator methods trên đầu vào không?
3. Các reference nested trên đường update có đổi không?
4. Có object bên ngoài giữ alias vào state không?
5. Selectors/computed có dependencies đầy đủ và equality đúng không?
6. OnPush inputs và child references có được thay khi dữ liệu đổi không?
7. No-op có được xử lý theo policy mà không tạo update giả không?
8. HTTP/cache result có được validate, copy và guard theo context không?
9. Unit tests có freeze/snapshot/reference checks và UI integration tests không?

Mục tiêu không phải ép mọi update phải clone cả cây, mà là **bảo vệ dữ liệu trước, dữ liệu sau và thông báo thay đổi theo đúng contract**.

## 19. Bài tập thực hành

### Bài 1 — Phân biệt value và reference

Cho:

```ts
const a = {
  user: { name: 'Lan' },
  tags: ['angular']
};
const b = a;
const c = { ...a };
const d = {
  ...a,
  user: { ...a.user },
  tags: [...a.tags]
};
```

Tính kết quả của `Object.is(a,b)`, `Object.is(a,c)`, `Object.is(a.user,c.user)`, `Object.is(a.tags,d.tags)`. Nếu thực hiện `c.user.name='Mai'`, `a.user.name` sẽ là gì? Vì sao?

### Bài 2 — Signal có dữ liệu mới nhưng computed cũ

```ts
const tasks = signal([
  { id: 'T-1', done: false },
  { id: 'T-2', done: true }
]);
const count = computed(
  () => tasks().filter(task => task.done).length
);

const first = count();
tasks()[0].done = true;
const second = count();
```

Hãy dự đoán `first` và `second`. Viết immutable update để `count()===2`. Giải thích vì sao chỉ gọi `markForCheck` không bảo đảm computed tính lại.

### Bài 3 — `update` trả same reference

Code sai:

```ts
tasks.update(current => {
  current.push({ id: 'T-3', done: false });
  return current;
});
```

Hãy sửa để tăng length đúng và computed phụ thuộc `tasks` được invalidated. Viết test kiểm `newArray!==oldArray` nhưng các item không đổi vẫn giữ reference.

### Bài 4 — Nested settings

State:

```ts
const state = {
  user: {
    profile: { name: 'Lan' },
    settings: {
      theme: 'light',
      notifications: { email: false, push: true }
    }
  },
  projects: [{ id: 'P-1' }]
};
```

Cập nhật `notifications.email=true` theo structural sharing. Liệt kê các reference bắt buộc thay và những reference nên giữ. Tại sao `{...state}` sau khi sửa `notifications.email` trực tiếp vẫn sai?

### Bài 5 — Array sorting và cache

Một `BehaviorSubject<Course[]>` cache danh sách Course. Component A chạy:

```ts
cache.value.sort((a, b) =>
  a.title.localeCompare(b.title)
);
```

Component B đọc cùng cache và thấy thứ tự khác nhưng không có `next` mới. Chỉ ra nguyên nhân, viết phép sắp xếp bất biến, và nêu một test bảo đảm array nguồn chưa bị reorder.

### Bài 6 — OnPush không cứu computed stale

Component OnPush hiển thị `{{ tasks()[0].done }}` và `{{ completedCount() }}`. Click handler thực hiện `tasks()[0].done=true`. Vì sao binding trực tiếp có thể hiển thị true trong khi computed vẫn hiển thị số cũ? Viết handler đúng và nêu một Angular TestBed test cho trạng thái hiển thị.

### Bài 7 — NgRx reducer có root mới nhưng task cũ

Reducer:

```ts
on(taskCompleted, (state, { id }) => {
  const task = state.tasks.find(x => x.id === id);
  if (task) (task as {done: boolean}).done = true;
  return { ...state, version: state.version + 1 };
});
```

Vì sao selector `selectCompletedCount` có thể giữ kết quả cũ dù root reference mới? Viết reducer đúng và một test assert reference của root/array/changed Task/unrelated Task và snapshot trước.

### Bài 8 — NgRx Entity nested metadata

Entity `C-101` có:

```ts
metadata: {
  category: 'angular',
  tags: ['intro']
}
```

Thêm tag `signals` bằng `adapter.updateOne` sao cho entity, metadata và tags cũ không bị mutate. Nêu vì sao `adapter.updateOne` không tự clone mọi nested field.

### Bài 9 — BehaviorSubject và distinct

```ts
const subject = new BehaviorSubject({
  profile: { name: 'Lan' }
});
const names: string[] = [];
subject.pipe(
  distinctUntilChanged(),
  map(s => s.profile.name)
).subscribe(n => names.push(n));

subject.value.profile.name = 'Mai';
subject.next(subject.value);
```

`names` sẽ là gì với reference equality mặc định? Viết cách cập nhật đúng và xác định vì sao `BehaviorSubject.next` không bảo đảm mọi downstream subscriber thấy thay đổi.

### Bài 10 — `asReadonly` và caller alias

Một service công bố `state.asReadonly()` chứa `task.metadata.tags`. Caller không có `set` nhưng vẫn có reference tới object nested. Hãy nêu ít nhất ba biện pháp để giảm nguy cơ caller mutate state; phân biệt compile-time và runtime. Trong trường hợp API trả một object MutableTask, service có nên lưu nguyên reference đó không?

### Bài 11 — Custom equality sai hợp đồng

```ts
const config = signal(
  { query: 'angular', sort: 'asc' },
  { equal: (a, b) => a.query === b.query }
);
```

Gọi `config.set({query:'angular',sort:'desc'})`. UI có thể không nhận thay đổi vì sao? Sửa equality theo hợp đồng, rồi đưa ra một test có thể bắt lỗi này. Một deep comparator có cứu được mutation tại chỗ không?

### Bài 12 — Test input snapshot không mutate

Cho state với hai Tasks T-1 và T-2. Command `complete('T-1')` chỉ thay T-1. Hãy viết assertions kiểm:

1. Root state và tasks array mới.
2. T-1 object mới.
3. T-2 object giữ reference.
4. T-1 trong snapshot trước vẫn `done=false`.
5. Count mới đúng.

Giải thích vì sao chỉ kiểm `count===2` chưa đủ.

### Bài 13 — Defensive copy từ HTTP/cache

HTTP trả `apiPayload: Task[]` có nested `metadata.tags`. Store lưu bằng `state.set({tasks:apiPayload})`; sau đó một module khác làm `apiPayload[0].metadata.tags.push('unsafe')`. Hãy chỉ ra trạng thái Store ra sao và tại sao computed có thể chưa chạy lại. Viết hàm copy theo schema và test object/array/tags references.

### Bài 14 — Kết hợp mutation và request cũ

Timeline:

```text
T0 GET tasks query A bắt đầu, requestId=11, epoch=5
T1 PATCH T-1.done=true thành công, canonical Task revision=7
T2 Store cập nhật immutable T-1 và invalidate query A
T3 GET cũ A trả Task revision=6
T4 GET mới từ read replica cũng có thể trả revision=6
```

Phân biệt cách xử lý ở T3 và T4. Vì sao chỉ `switchMap` hoặc chỉ clone object không đủ? Nếu backend bảo đảm revision monotonic, đề xuất rule giữ canonical version và nêu giới hạn của rule này với membership/list.

### Bài 15 — Refactor một feature thực tế

Một app có Angular Signals cho UI, NgRx Store cho danh sách, NgRx Entity cho Task detail và `shareReplay` cache HTTP. Sau khi user hoàn thành Task, `completedCount` sai cho tới khi reload. Code có cả `tasks.push`, `state.entities[id].done=true`, `tap(xs=>xs.sort(...))` và component gọi `detectChanges()`.

Hãy thiết kế kế hoạch sửa:

- Chọn **owner duy nhất** cho writable Task state.
- Phân chia entity cache và query list IDs.
- Sửa cập nhật Task/metadata theo immutable rule.
- Xử lý HTTP cache invalidation và context/epoch.
- Viết ma trận tests ở tầng Signal, reducer/selector, HTTP và OnPush component.
- Nêu ít nhất ba thay đổi không nên dùng như “bản vá nhanh”.

## 20. Đáp án gợi ý và cách tự đối chiếu

### Bài 1 — Identity và shallow copy

`Object.is(a,b)===true` vì `b` là alias. `Object.is(a,c)===false` vì `c` có root mới. `Object.is(a.user,c.user)===true` vì spread nông không clone `user`. `Object.is(a.tags,d.tags)===false` vì `d.tags` được copy bằng spread array.

Khi `c.user.name='Mai'` thì `a.user.name==='Mai'`, do `a.user` và `c.user` là **cùng object**. Bài học: reference mới ở root không chứng minh nested immutability.

### Bài 2 — Computed stale và cách sửa

`first===1`, `second` có thể vẫn là `1` vì computed đã cache, và Signal `tasks` không phát notification khi field bị mutate trực tiếp. Sửa:

```ts
tasks.update(current => current.map(task =>
  task.id === 'T-1'
    ? { ...task, done: true }
    : task
));

expect(count()).toBe(2);
```

`markForCheck()` chỉ yêu cầu kiểm template; nó không tự invalidated cache của computed nếu Signal dependency không đổi. Không mutate rồi ép UI render, hãy ghi state mới ngay từ đầu.

### Bài 3 — `update` phải trả mảng mới

```ts
const oldArray = tasks();
const oldFirst = oldArray[0];

tasks.update(current => [
  ...current,
  { id: 'T-3', done: false }
]);

expect(tasks()).not.toBe(oldArray);
expect(tasks()[0]).toBe(oldFirst);
expect(tasks().length).toBe(oldArray.length + 1);
```

Mảng mới giúp Signal báo thay đổi; phần tử cũ không đổi nên tiếp tục giữ tham chiếu, không cần deep clone chúng. Nếu có computed count theo length, nó được invalidated và tính lại khi đọc.

### Bài 4 — Nested update

```ts
const next = {
  ...state,
  user: {
    ...state.user,
    settings: {
      ...state.user.settings,
      notifications: {
        ...state.user.settings.notifications,
        email: true
      }
    }
  }
};
```

Phải thay root, `user`, `settings`, `notifications`. Nên giữ `projects`, `profile` và các phần tử trong projects vì chúng không đổi. Nếu mutate `state.user.settings.notifications.email` trước rồi spread root, snapshot `state` đã bị sửa nên vi phạm bất biến dù `next!==state`.

### Bài 5 — Sorting bất biến

`cache.value.sort(...)` sửa chính mảng subject đang giữ. Component B quan sát **cùng reference** nên có thể thấy thứ tự mới ở lần đọc tiếp theo mà không có `next` mới; các computed/selector khác có thể stale.

Sửa:

```ts
const previous = cache.value;
const sorted = [...previous].sort((a, b) =>
  a.title.localeCompare(b.title)
);
cache.next(sorted);

expect(sorted).not.toBe(previous);
expect(previous.map(c => c.id)).toEqual(originalIds);
```

`originalIds` phải là snapshot `previous.map(c=>c.id)` lấy **trước** thao tác. Nếu mỗi component chỉ cần sắp xếp hiển thị, có thể `map(xs => [...xs].sort(...))` trong view layer thay vì ghi lại cache toàn cục.

### Bài 6 — OnPush và computed

Click/event có thể kích hoạt check template; binding đọc `tasks()[0].done` thấy `true` trong object đã mutate. Nhưng `completedCount()` có thể trả cache từ lần trước do Signal `tasks` không invalidated. Sửa handler:

```ts
markFirstDone(): void {
  this.tasks.update(items => items.map(item =>
    item.id === 'T-1'
      ? { ...item, done: true }
      : item
  ));
}
```

Test Angular: create component OnPush, `fixture.detectChanges()`, assert counter ban đầu 1; click nút; detectChanges; assert counter 2 và label Task phù hợp. Unit Signal test riêng nên xác nhận computed count nhận notification đúng.

### Bài 7 — Reducer root mới nhưng selector cũ

Reducer sai sửa `task.done` **trong mảng state cũ** rồi tạo root object mới. `selectTasks` vẫn trả cùng mảng reference; `selectCompletedCount` memoized theo mảng nên có thể không chạy projector.

Sửa:

```ts
on(taskCompleted, (state, { id }) => {
  const target = state.tasks.find(t => t.id === id);
  if (!target || target.done) return state;

  return {
    ...state,
    tasks: state.tasks.map(t =>
      t.id === id
        ? { ...t, done: true }
        : t
    )
  };
});
```

Test assertions:

```ts
expect(after).not.toBe(before);
expect(after.tasks).not.toBe(before.tasks);
expect(after.tasks[0]).not.toBe(before.tasks[0]);
expect(after.tasks[1]).toBe(before.tasks[1]);
expect(before.tasks[0].done).toBeFalse();
expect(after.tasks[0].done).toBeTrue();
```

Nếu thứ tự tasks không chắc chắn, lấy phần tử theo ID trước/sau thay vì index. Test count theo selector nên là 2 sau reducer.

### Bài 8 — Entity adapter và metadata

```ts
const task = state.entities['C-101']!;

return adapter.updateOne({
  id: 'C-101',
  changes: {
    metadata: {
      ...task.metadata,
      tags: [...task.metadata.tags, 'signals']
    }
  }
}, state);
```

Adapter tạo state/entity updates, nhưng `changes.metadata` vẫn là payload do developer cung cấp. Nếu trước đó code `task.metadata.tags.push('signals')`, mảng tags cũ đã bị mutate. Test phải assert `oldTask.metadata.tags===['intro']` và `newTask.metadata.tags===['intro','signals']`, kèm kiểm tags references khác nhau.

### Bài 9 — BehaviorSubject emit same reference

`names` sau hai thao tác trên vẫn có thể là `['Lan']` vì `distinctUntilChanged` nhìn `subject.value` cùng reference; emission thứ hai bị bỏ. Cập nhật bất biến:

```ts
const old = subject.value;
subject.next({
  ...old,
  profile: {
    ...old.profile,
    name: 'Mai'
  }
});

expect(names).toEqual(['Lan', 'Mai']);
expect(old.profile.name).toBe('Lan');
```

`BehaviorSubject.next` là emission ở nguồn, không phải lời hứa rằng mọi downstream sẽ xử lý same-reference emission. `distinctUntilChanged` có thể bỏ nó; `toSignal`/computed hoặc NgRx selectors cũng có equality riêng. Cần reference mới và không mutate snapshot cũ.

### Bài 10 — `asReadonly` và quyền sở hữu

Ba biện pháp trở lên:

1. Công bố `asReadonly()` và **commands** thay vì writable Signal, ngăn consumer gọi setter trực tiếp (API design).
2. Sử dụng `ReadonlyArray` và nested `readonly`/`DeepReadonly` để type-check nhiều thao tác mutate.
3. Clone/cách ly object mutable từ API/caller ở boundary; không lưu nguyên reference nếu bên ngoài còn quyền sửa.
4. Deep freeze plain data trong test hoặc dùng NgRx runtime checks ở development.
5. Hạn chế cast `any`/expose mutable objects và viết regression tests cho snapshot cũ.

`asReadonly` chỉ chặn các phương thức ghi của Signal; object nested vẫn có thể bị mutate tại runtime. `readonly` TypeScript không tồn tại sau transpilation, còn `Object.freeze` hoạt động runtime nhưng mặc định freeze nông. Nếu API cung cấp object mutable, service nên tạo snapshot thuộc quyền sở hữu của mình.

### Bài 11 — Custom equality

Comparator chỉ xét `query`. Hai config có `query='angular'` nhưng `sort` khác được coi “equal”, nên Signal không thông báo. Một comparator phù hợp:

```ts
const config = signal(
  { query: 'angular', sort: 'asc' },
  {
    equal: (a, b) =>
      a.query === b.query &&
      a.sort === b.sort
  }
);

const sort = computed(() => config().sort);
expect(sort()).toBe('asc');

config.set({ query: 'angular', sort: 'desc' });
expect(sort()).toBe('desc');
```

Nếu có các field khác ảnh hưởng đến UI, comparator phải xét đủ hoặc dùng identity mặc định. Deep comparator không cứu mutation tại chỗ khi cả old/new reference trỏ cùng object đã sửa: không có snapshot cũ để so.

### Bài 12 — Kiểm snapshot và sharing

```ts
const before = store.state();
const oldArray = before.tasks;
const oldTarget = oldArray.find(t => t.id === 'T-1')!;
const oldOther = oldArray.find(t => t.id === 'T-2')!;

store.complete('T-1');

const after = store.state();
const newTarget = after.tasks.find(t => t.id === 'T-1')!;
const newOther = after.tasks.find(t => t.id === 'T-2')!;

expect(after).not.toBe(before);
expect(after.tasks).not.toBe(oldArray);
expect(newTarget).not.toBe(oldTarget);
expect(newOther).toBe(oldOther);
expect(oldTarget.done).toBeFalse();
expect(newTarget.done).toBeTrue();
expect(store.completedCount()).toBe(2);
```

Chỉ `count===2` chưa đủ vì code có thể mutate old Task, rồi trigger một signal không liên quan khiến count tính lại. Assertions tham chiếu và snapshot giúp bắt đúng nguyên nhân và bảo vệ time-travel/history.

### Bài 13 — HTTP alias và defensive copy

`state.set({tasks:apiPayload})` lưu **cùng array reference** mà caller vẫn giữ. Khi bên ngoài gọi `apiPayload[0].metadata.tags.push('unsafe')`, object nested trong Store cũng bị sửa; vì không có Signal `set`/`update` mới, computed có thể vẫn cache kết quả cũ.

Sửa theo schema:

```ts
function copyTasks(
  input: ReadonlyArray<Task>
): ReadonlyArray<Task> {
  return input.map(task => ({
    ...task,
    metadata: {
      ...task.metadata,
      tags: [...task.metadata.tags]
    }
  }));
}

const copied = copyTasks(apiPayload);
state.set({ tasks: copied });

expect(copied).not.toBe(apiPayload);
expect(copied[0]).not.toBe(apiPayload[0]);
expect(copied[0].metadata).not.toBe(apiPayload[0].metadata);
expect(copied[0].metadata.tags)
  .not.toBe(apiPayload[0].metadata.tags);
```

Để test trọn vẹn, mutate `apiPayload[0].metadata.tags` sau khi lưu rồi assert `state().tasks[0].metadata.tags` không đổi. Tùy schema, cần validate và copy thêm các nested fields khác; một hàm copy chỉ biết tags chưa phải deep clone phổ quát.

### Bài 14 — Immutable update không đủ giải quyết replica stale

**T3:** GET A mang `requestId=11` và epoch cũ so với invalidation sau PATCH. Dùng `switchMap`/`takeUntil` để unsubscribe GET A, và guard token/context/epoch để từ chối result cũ dù có adapter ngoài pipeline phát action.

**T4:** GET được gửi **sau** PATCH nên có thể mang epoch/requestId hiện hành, nhưng read replica chưa thấy revision 7 và trả revision 6. Chỉ request token **không** bảo vệ khỏi read replica stale. Nếu backend bảo đảm revision tăng đơn điệu **trong cùng entity/context**:

```ts
interface VersionedTask {
  readonly id: string;
  readonly done: boolean;
  readonly revision: number;
}

function keepNewest(
  current: VersionedTask | undefined,
  incoming: VersionedTask
): VersionedTask {
  return current &&
    current.revision > incoming.revision
      ? current
      : incoming;
}
```

Đừng áp quy tắc này nếu revision không so sánh được xuyên tenant/ownership, hoặc ID được tái sử dụng với nghĩa khác. Và **giữ entity revision 7 không chứng minh query membership/count/order đã fresh**; list có thể thừa/thiếu Task so với server. Cần policy revalidation, ETag/session consistency hoặc nguồn dữ liệu có read-your-writes guarantee khi nghiệp vụ cần.

### Bài 15 — Kế hoạch sửa feature

Một kế hoạch khả thi:

1. **Chọn một owner writable:** NgRx Store/Entity giữ canonical Tasks, còn Angular Signals trong UI là `store.selectSignal(...)` hoặc selectors/computed đọc; tránh một Signal writable riêng sao chép state và sync hai chiều.
2. **Sửa mutations ở reducer:** `updateOne` hoặc immutable `map`, tạo metadata/tags mới nếu field đó đổi; no-op trả state cũ.
3. **Tách entities và query lists:** Entity cache giữ entities theo ID; danh sách theo query/sort/page giữ IDs và freshness riêng. Mutation title/done có thể ảnh hưởng filter/count nên phải invalidate đúng dependencies.
4. **Sửa RxJS:** bỏ `tap(xs => xs.sort(...))`, dùng `map(xs => [...xs].sort(...))` ở view layer hoặc tạo sorted selector thuần; không mutate object từ `shareReplay`.
5. **Bảo vệ API boundary:** validate payload, copy/normalize dữ liệu có alias, có một HTTP owner, quản lý invalidate/reload và query/context token. Nếu async stale, dùng cancellation + requestId/epoch guard.
6. **Viết tests nhiều tầng:** Signal/computed counts, reducer frozen state/snapshot, selectors mới khi entity đổi, HTTP race/cancel, OnPush DOM click, logout context isolation.

Ba “bản vá nhanh” nên tránh: gọi `detectChanges()` sau mutation, `setTimeout` để ép UI vẽ, `subject.next(subject.value)`/`signal.set(signal())` với reference cũ. Cũng không nên deep clone **toàn bộ** state sau mọi command hoặc xóa mọi equality comparator để che lỗi. Đúng hơn là sửa **nguồn ghi dữ liệu** và chứng minh bằng tests.

## 21. Tổng kết và checklist áp dụng

### 21.1. Những nguyên tắc quan trọng nhất

1. **Mutation có thể đổi nội dung mà không đổi identity.** Angular Signals, NgRx selectors và nhiều downstream RxJS consumers dựa vào identity để invalidation/memoization.
2. **Không mutate state trước khi tạo bản mới.** Một shallow copy sau mutation chỉ có vẻ hợp lý ở root nhưng snapshot trước đã bị phá.
3. **Cập nhật theo đường dẫn:** thay root, collection, entity và nested objects trên đường tới field thay đổi; giữ các nhánh không liên quan bằng structural sharing.
4. **`readonly` và `asReadonly` có giới hạn.** Chúng giúp thiết kế API/type-check nhưng không tự freeze object nested tại runtime.
5. **Reducer và Entity adapter phải nhận changes immutable.** Adapter không thể hoàn tác một mutation đã xảy ra bên ngoài nó.
6. **`patchState` không tự thấy deep mutation.** SignalStore cũng cần array/object reference mới và ownership rõ.
7. **`BehaviorSubject.next(sameRef)` không đồng nghĩa UI sẽ cập nhật.** `distinctUntilChanged`/`toSignal`/memoized selectors có thể bỏ emission.
8. **OnPush không phải nguyên nhân duy nhất.** Computed stale có thể vẫn stale sau khi template được check.
9. **HTTP/cache alias cũng nguy hiểm.** Chia sẻ object từ `shareReplay` hoặc payload API có thể khiến consumer sửa Store mà không có action chính thức.
10. **Immutability và async correctness là hai điều kiện riêng.** State mới đúng reference nhưng vẫn có thể nhận response cũ của request/tenant khác; cần cancellation và identity guard.
11. **Test phải bảo vệ snapshot trước.** Không chỉ assert output mới đúng mà còn assert data cũ nguyên vẹn và các references được thay đúng nhánh.
12. **Không sửa bằng timer/ép render.** Fix ở owner của writable state, không vá triệu chứng trên giao diện.

### 21.2. Checklist trước khi merge

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Writable state có đúng một owner? | Command/reducer/method rõ, không sync hai writable stores |
| Có `push/splice/sort/reverse` trên state cũ không? | Không; dùng immutable array operations |
| Có gán thuộc tính nested của object cũ không? | Không; clone đường thay đổi |
| Sau update root/array/changed item có reference mới? | Có khi nội dung thực sự đổi |
| Unchanged items có được share reference hợp lý? | Có, khi structural sharing là policy |
| Snapshot trước command có còn đúng? | Có test xác nhận |
| Signal computed có tính lại đúng? | Có unit Signal test |
| NgRx selector có nhận new arguments khi dữ liệu đổi? | Có reducer/selector tests |
| Entity adapter changes có nested immutable? | Có test old/new metadata/tags |
| SignalStore có patch reference mới? | Có test computed/phase |
| `asReadonly` có bị hiểu nhầm là deep freeze? | Không; dùng readonly/ownership |
| API input/cache có alias ngoài Store? | Copy/normalize khi cần |
| `BehaviorSubject` có phát same-ref và bị distinct bỏ? | Không mutate, next new snapshot |
| OnPush child inputs có reference mới? | Có khi input entity đổi |
| Custom equality có đủ field ý nghĩa? | Có test field change không bị bỏ |
| GET cũ/PATCH success có race không? | Có cancellation + request guard |
| Logout/tenant switch có reset/partition cache? | Có test isolation |
| Runtime checks/deep freeze có được dùng hợp lý? | Development/test có, không lạm dụng production |
| Tests có kiểm snapshot cũ và output mới? | Có, không chỉ test UI cuối |

### 21.3. Sơ đồ cuối cùng

```mermaid
flowchart TD
  C[UI command / API result] --> O[One writable owner]
  O --> V{Request and context still valid?}
  V -- No --> DROP[Ignore stale result]
  V -- Yes --> U[Immutable update]
  U --> N[New root + changed path references]
  N --> R[Signal invalidation or Store emission]
  R --> S[Computed / memoized selectors]
  S --> UI[OnPush / Signal template]

  X[Mutate old object / same reference] -.-> B[Missing notification or stale memoization]
  B -.-> UI
  T[Freeze / readonly / tests] -.-> U
```

**Kết luận:** khi thấy **object đã đổi nhưng Signal/Store không cập nhật**, đừng mặc định cho rằng Angular thiếu change detection. Hãy tìm **mutation và aliasing**, so các reference trên đường cập nhật, bảo vệ snapshots, rồi kiểm tra dependency/equality của computed và selectors. Một immutable transition đúng cho phép Angular Signals, RxJS và NgRx nhận diện thay đổi nhất quán; cancellation và request identity tiếp tục bảo vệ tính đúng khi có dữ liệu bất đồng bộ.

## Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): writable Signal, `set`/`update`, equality, computed và readonly views.
- [Angular — ChangeDetectionStrategy](https://angular.dev/api/core/ChangeDetectionStrategy): cơ chế OnPush/check và vòng đời cập nhật.
- [Angular — Skipping component subtrees](https://angular.dev/best-practices/skipping-subtrees): các ranh giới OnPush và sự kiện thay đổi.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable` và quản lý subscription.
- [Angular — Testing components](https://angular.dev/guide/testing/components-basics): TestBed/fixture và change detection.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController` và cancellation.
- [NgRx — Store](https://ngrx.io/guide/store): actions, reducers và tính bất biến.
- [NgRx — Selectors](https://ngrx.io/guide/store/selectors): `createSelector`, memoization và projectors.
- [NgRx — Runtime checks](https://ngrx.io/guide/store/configuration/runtime-checks): kiểm tra immutability/serializability trong runtime.
- [NgRx — Entity](https://ngrx.io/guide/entity): `EntityState`, `createEntityAdapter`, `updateOne` và normalization.
- [NgRx — Store testing](https://ngrx.io/guide/store/testing): reducer/selectors tests và MockStore.
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store): `withState`, `patchState`, `withMethods` và `withComputed`.
- [NgRx — RxJS integration](https://ngrx.io/guide/signals/rxjs-integration): `rxMethod` và Observable inputs.
- [RxJS — BehaviorSubject](https://rxjs.dev/api/index/class/BehaviorSubject): current value và subscription semantics.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): equality/filter các emissions liên tiếp.
- [RxJS — shareReplay](https://rxjs.dev/api/operators/shareReplay): replay references và subscription sharing.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): latest-wins và inner cancellation.
- [RxJS — takeUntil](https://rxjs.dev/api/operators/takeUntil): teardown khi notifier phát.
- [MDN — Object.is](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/is): quy tắc same-value comparison.
- [MDN — Object.freeze](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Object/freeze): shallow freeze và giới hạn với nested objects.
- [MDN — structuredClone](https://developer.mozilla.org/en-US/docs/Web/API/Window/structuredClone): structured cloning và những dữ liệu không cloneable.
- [MDN — Array.prototype.toSorted](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/toSorted): non-mutating sorting.
- [TypeScript — Object types](https://www.typescriptlang.org/docs/handbook/2/objects.html): `readonly`, type modifiers và structural typing.










