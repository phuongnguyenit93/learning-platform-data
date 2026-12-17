# Ẩn quyền next và chỉ công khai giao diện đọc

Trong RxJS, `Subject<T>` vừa là `Observable<T>` để các consumer đăng ký nhận dữ liệu, vừa là một `Observer<T>` có thể nhận lệnh `next`, `error` và `complete`. Nếu một Angular service công khai trực tiếp `Subject`, bất kỳ component nào có tham chiếu tới nó đều có thể tự phát giá trị, thay trạng thái hoặc kết thúc luồng của tất cả người nghe. Khi số màn hình tăng lên, rất khó xác định ai đã gây ra lần chuyển trạng thái cụ thể.

Bài thuộc chương **Subject và multicast** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; phối hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu lỗi thời và kiểm thử trạng thái. Trọng tâm là một hợp đồng API đơn giản: **producer giữ độc quyền phát sự kiện; consumer chỉ được đọc và đăng ký**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao `readonly someSubject = new Subject(...)` vẫn cho phép code bên ngoài gọi `next()`.
2. Đóng gói `Subject`, `BehaviorSubject` hoặc `ReplaySubject` bằng `private` và công khai `Observable` qua `asObservable()`.
3. Thiết kế phương thức cập nhật theo ý nghĩa nghiệp vụ thay cho một cổng `setState` hoặc `next` tự do.
4. Phân biệt giao diện Observable chỉ đọc với tính bất biến của **dữ liệu bên trong** Observable.
5. Đánh giá lựa chọn loại Subject, cơ chế multicast, replay và vòng đời đăng ký trong Angular.
6. Kiểm thử consumer nhận đúng dữ liệu nhưng không thể điều khiển nguồn phát qua API công khai.

## 2. Vấn đề: một Subject có hai mặt

Xem service giỏ công việc sau:

```ts
import { Injectable } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

type Task = { id: string; title: string; done: boolean };

@Injectable({ providedIn: 'root' })
export class UnsafeTaskService {
  readonly tasks$ = new BehaviorSubject<Task[]>([]);
}
```

Từ một component khác, đoạn code này **vẫn hợp lệ**:

```ts
const tasks = inject(UnsafeTaskService);

// Component không chỉ đọc; nó có thể ghi và kết thúc nguồn.
tasks.tasks$.next([{ id: 'fake', title: 'Dữ liệu không hợp lệ', done: true }]);
tasks.tasks$.error(new Error('Dừng toàn bộ luồng'));
tasks.tasks$.complete();
```

`readonly` trong TypeScript chỉ ngăn **gán lại tham chiếu thuộc tính** như `tasks.tasks$ = anotherSubject`. Nó không xóa các phương thức `next`/`error`/`complete` trên đối tượng Subject và cũng không làm mảng `Task[]` trở thành bất biến.

Đây là lỗi **rò rỉ quyền ghi** (write authority leak): một consumer chỉ cần hiển thị danh sách lại nắm cả quyền thay thế danh sách, phát trạng thái không hợp lệ và kết thúc nguồn mà nhiều màn hình khác đang dùng.

| Quyền | Thành phần nên sở hữu | Ví dụ |
| --- | --- | --- |
| Tạo nguồn và lưu trạng thái hiện tại | Service/facade hoặc Store | Tạo `BehaviorSubject` ở trường `private`. |
| Phát giá trị mới | Code thuộc producer, theo luật nghiệp vụ | `addTask(title)`, `setCompleted(id, done)`. |
| Đăng ký và đọc giá trị | Component, template, service khác | `AsyncPipe` với `tasks$`, `toSignal(tasks$)`. |
| Ngừng lắng nghe | Từng consumer | `AsyncPipe` hủy subscription khi view biến mất. |
| Kết thúc nguồn chia sẻ | Bên sở hữu nguồn | Service theo scope phù hợp, không phải component tùy ý. |

**Nguyên tắc:** Đặt quyền phát dữ liệu gần nơi kiểm tra quy tắc nghiệp vụ; tách API đọc của consumer khỏi API phát của producer.

## 3. Mẫu chuẩn: Subject private, Observable public

Dùng hai thuộc tính với vai trò rõ ràng:

```ts
import { Injectable } from '@angular/core';
import { BehaviorSubject, Observable, distinctUntilChanged, map } from 'rxjs';

export type Task = Readonly<{
  id: string;
  title: string;
  done: boolean;
}>;

@Injectable({ providedIn: 'root' })
export class TaskFacade {
  private readonly tasksSubject =
    new BehaviorSubject<readonly Task[]>([]);

  // Đây là API đọc công khai.
  readonly tasks$: Observable<readonly Task[]> =
    this.tasksSubject.asObservable();

  // Một luồng dẫn xuất cũng chỉ công khai Observable.
  readonly completedCount$: Observable<number> = this.tasks$.pipe(
    map(tasks => tasks.filter(task => task.done).length),
    distinctUntilChanged(),
  );

  private nextId = 0;

  addTask(rawTitle: string): void {
    const title = rawTitle.trim();
    if (!title) return;

    const task: Task = {
      id: String(++this.nextId),
      title,
      done: false,
    };

    this.tasksSubject.next([...this.tasksSubject.value, task]);
  }

  setCompleted(id: string, done: boolean): void {
    const current = this.tasksSubject.value;

    // Không phát emission nếu không có thay đổi hợp lệ.
    if (!current.some(task => task.id === id && task.done !== done)) {
      return;
    }

    const updated = current.map(task =>
      task.id === id ? { ...task, done } : task,
    );

    this.tasksSubject.next(updated);
  }
}
```

Ví dụ dùng ID tăng dần trong phạm vi instance để minh họa. Trong ứng dụng thực tế có lưu dữ liệu bền vững, ID thường do backend hoặc cơ chế định danh phù hợp cấp; không dùng bộ đếm cục bộ để bảo đảm định danh duy nhất toàn hệ thống.

Hai thuộc tính quan trọng là:

- `private readonly tasksSubject`: chỉ code của `TaskFacade` được gọi `next` trên chủ thể này qua API TypeScript thông thường.
- `readonly tasks$: Observable<readonly Task[]>`: bên ngoài chỉ nhận **giao diện của Observable**, không có phương thức `next`, `error` hoặc `complete`.

`asObservable()` tạo lớp giao diện Observable bao quanh Subject; nó không tạo bản sao dữ liệu và không đổi cơ chế phát sự kiện bên trong. `BehaviorSubject` vẫn multicast cho nhiều consumer và vẫn cung cấp giá trị mới nhất cho subscription đến sau.

### So sánh ba kiểu công khai

| Cách khai báo | Bên ngoài gọi `next()` được không? | Đánh giá |
| --- | --- | --- |
| `readonly tasks$ = new BehaviorSubject<Task[]>([])` | **Có** | Chỉ khóa phép gán thuộc tính, vẫn lộ quyền ghi. |
| `readonly tasks$: Observable<Task[]> = this.tasksSubject` | Không qua **kiểu** `Observable`, nhưng đối tượng runtime vẫn chính là Subject | Hạn chế truy cập ở compile time, giao diện runtime chưa được bọc. |
| `private readonly tasksSubject = ...; readonly tasks$ = this.tasksSubject.asObservable()` | Không qua API công khai thông thường | Mẫu đóng gói nên chọn. |

Các modifier `private` và kiểu `Observable` là ranh giới thiết kế API ở TypeScript. Chúng **không phải** cơ chế bảo mật chống code độc hại: code dùng `any`, ép kiểu hoặc can thiệp runtime có thể phá vỡ các giả định tĩnh. `asObservable()` có mục đích tránh lạm dụng API và giữ rõ trách nhiệm, không thay thế kiểm soát truy cập tại backend.

## 4. Dòng dữ liệu một chiều trong Angular

Mọi ý định thay đổi dữ liệu đi vào qua phương thức của facade; mọi màn hình đọc trạng thái qua Observable công khai:

```mermaid
flowchart LR
    A[Thao tác của người dùng] --> B[Component gọi addTask / setCompleted]
    B --> C[TaskFacade kiểm tra quy tắc]
    C --> D[Private BehaviorSubject.next]
    D --> E[Public tasks$: Observable]
    E --> F[AsyncPipe hoặc toSignal]
    F --> G[Giao diện hiển thị]
    H[Consumer thứ hai] -->|subscribe| E
```

Component Angular có thể dùng như sau:

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { TaskFacade } from './task-facade';

@Component({
  selector: 'app-task-list',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <input #titleInput placeholder="Tên công việc" />
    <button (click)="add(titleInput.value); titleInput.value = ''">
      Thêm
    </button>

    @if (facade.tasks$ | async; as tasks) {
      @for (task of tasks; track task.id) {
        <p>
          {{ task.title }}:
          {{ task.done ? 'Hoàn thành' : 'Chưa hoàn thành' }}
          <button (click)="facade.setCompleted(task.id, !task.done)">
            Đổi trạng thái
          </button>
        </p>
      }
    }
  `,
})
export class TaskListComponent {
  readonly facade = inject(TaskFacade);

  add(title: string): void {
    this.facade.addTask(title);
  }
}
```

Ví dụ giả định `TaskFacade` ở cùng dự án và đường dẫn import được điều chỉnh cho phù hợp. Template dùng `AsyncPipe` để đăng ký `tasks$` và tự hủy subscription khi view bị hủy. Component có thể gọi `addTask` hoặc `setCompleted`, nhưng không thể dùng `facade.tasks$.next(...)` trong một ứng dụng được kiểm tra kiểu thông thường.

Mẫu này giúp:

1. **Tập trung luật cập nhật:** loại bỏ tên rỗng, bỏ qua trạng thái không đổi, chuẩn hóa ID và chuyển state ở một nơi.
2. **Truy vết nguyên nhân:** khi danh sách thay đổi, ta tìm ở các phương thức nghiệp vụ của facade.
3. **Tách vòng đời:** consumer rời trang thì chỉ ngừng đọc; nguồn dùng chung không bị consumer vô tình `complete()`.
4. **Đơn giản hóa kiểm thử:** test gọi phương thức công khai và quan sát emissions, không cần tự phát trực tiếp vào Subject nội bộ.

## 5. Observable chỉ đọc không đồng nghĩa dữ liệu bất biến

Đóng gói `next` mới giải quyết **quyền điều khiển luồng**. Nếu service phát một mảng có phần tử mutable, consumer vẫn có thể thay đổi object được chia sẻ mà không gọi `next`.

```ts
interface MutableTask {
  id: string;
  title: string;
  done: boolean;
}

const subject = new BehaviorSubject<MutableTask[]>([
  { id: '1', title: 'Ôn RxJS', done: false },
]);

const readOnly$ = subject.asObservable();

readOnly$.subscribe(tasks => {
  tasks[0].done = true; // Vẫn biên dịch nếu kiểu dữ liệu cho phép.
});

// Giá trị trong subject đã bị sửa tại chỗ;
// subscriber khác không nhất thiết nhận được một emission mới.
```

Trường hợp này có thể khiến giao diện hoặc luồng `distinctUntilChanged` không phản ánh được sự thay đổi như mong đợi, vì không có giá trị mới được phát. Do đó cần giữ **hai lớp hợp đồng** riêng:

- **Luồng chỉ đọc:** `private Subject` + `public Observable` ngăn consumer phát tín hiệu tùy ý.
- **Payload bất biến:** dùng `readonly Task[]` và `Readonly<...>`; producer tạo array/object mới khi cập nhật, tránh sửa tại chỗ.

Trong ví dụ `TaskFacade`, `Task` chỉ có các trường nguyên thủy và được đánh dấu `Readonly`; `readonly Task[]` ngăn gọi `push` hoặc thay phần tử trong TypeScript. Với cấu trúc lồng nhau như `Task.details.assignee`, `Readonly<Task>` chỉ bảo vệ **một cấp**; cần kiểu bất biến sâu hơn, sao chép có kiểm soát hoặc đóng băng runtime nếu đối tượng được truyền qua ranh giới không tin cậy. `readonly` của TypeScript cũng không tự đóng băng object ở runtime.

Một quy tắc thực hành quan trọng là **mọi cập nhật tạo tham chiếu mới**:

```ts
// Không nên: sửa state hiện tại rồi phát lại cùng tham chiếu.
const current = this.tasksSubject.value as Task[];
current[0].done = true;
this.tasksSubject.next(current);

// Nên: tạo danh sách và phần tử mới.
this.tasksSubject.next(
  this.tasksSubject.value.map(task =>
    task.id === id ? { ...task, done: true } : task,
  ),
);
```

Đoạn “không nên” chỉ mô tả anti-pattern, và có thể gây lỗi kiểu nếu đã dùng `Readonly<Task>` đúng cách. Không sử dụng cách ép kiểu để bỏ qua hàng rào bất biến của producer.

## 6. Chọn Subject theo ngữ nghĩa dữ liệu cần đọc

Việc ẩn `next` không quyết định thay bạn nên dùng loại Subject nào. Consumer có cần giá trị hiện tại hay chỉ cần sự kiện mới?

| Nguồn private | Consumer mới subscribe nhận gì? | Nên dùng cho |
| --- | --- | --- |
| `Subject<T>` | Chỉ nhận các sự kiện phát **sau khi** đăng ký; không có giá trị ban đầu. | Sự kiện thoáng qua: yêu cầu hiển thị thông báo, thao tác đã phát sinh. |
| `BehaviorSubject<T>` | Nhận ngay **giá trị hiện tại** (nếu nguồn chưa kết thúc), sau đó nhận giá trị mới. | State cục bộ/facade có giá trị khởi tạo xác định. |
| `ReplaySubject<T>(1)` | Nhận tối đa một giá trị trước đó nếu có, có thể chưa có giá trị khởi tạo. | Dữ liệu đến bất đồng bộ cần cấp lại giá trị gần nhất. |
| `ReplaySubject<T>(N)` | Nhận tối đa N emissions được lưu, tùy cấu hình cửa sổ thời gian. | Lịch sử ngắn cần phát lại, có ngân sách bộ nhớ rõ ràng. |

### 6.1. Sự kiện: Subject private, phương thức phát theo ý định

```ts
import { Injectable } from '@angular/core';
import { Observable, Subject } from 'rxjs';

export type Toast = Readonly<{
  message: string;
  level: 'info' | 'error';
}>;

@Injectable({ providedIn: 'root' })
export class ToastService {
  private readonly toastSubject = new Subject<Toast>();

  readonly toasts$: Observable<Toast> =
    this.toastSubject.asObservable();

  info(rawMessage: string): void {
    const message = rawMessage.trim();
    if (message) {
      this.toastSubject.next({ message, level: 'info' });
    }
  }

  error(rawMessage: string): void {
    const message = rawMessage.trim();
    if (message) {
      this.toastSubject.next({ message, level: 'error' });
    }
  }
}
```

Ở đây service công khai `info` và `error` như **phương thức nghiệp vụ**, còn `toastSubject.next` vẫn private. Một consumer mới không cần “phát lại thông báo cũ”; `Subject` thường phù hợp hơn `BehaviorSubject`.

Đừng nhầm phương thức `ToastService.error(...)` với `Subject.error(...)`. Phương thức service ở ví dụ phát một **giá trị thông báo lỗi** bằng `next`. Gọi `this.toastSubject.error(reason)` sẽ kết thúc toàn bộ stream và khiến những consumer tiếp theo không nhận được toast mới.

### 6.2. State: BehaviorSubject private

Với danh sách nhiệm vụ, bộ lọc, hoặc một cờ kết nối, consumer thường cần biết **giá trị hiện tại ngay lúc subscribe**. Khi đó `BehaviorSubject` có giá trị khởi tạo giúp màn hình mới không phải đợi producer phát lần tiếp theo.

Lưu ý: giá trị khởi tạo phải đúng về nghiệp vụ. Nếu dữ liệu chưa tải, đừng dùng mảng rỗng để biểu diễn cả “chưa tải” lẫn “đã tải nhưng không có dữ liệu”. Có thể mô hình hóa rõ state:

```ts
type LoadState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'ready'; data: T }
  | { status: 'error'; message: string };

private readonly stateSubject =
  new BehaviorSubject<LoadState<readonly Task[]>>({ status: 'idle' });

readonly state$: Observable<LoadState<readonly Task[]>> =
  this.stateSubject.asObservable();
```

Đoạn minh họa trên là các trường đặt **bên trong một lớp**, dùng cùng định nghĩa `Task` và import `Observable`, `BehaviorSubject` đã nêu ở mục trước. Trạng thái phát ra có ý nghĩa: `idle` khác `ready` với dữ liệu rỗng, và `error` khác cả hai.

## 7. Ẩn quyền next và multicast là hai quyết định khác nhau

`Subject` vốn là một nguồn **multicast**: một lần gọi `next(value)` gửi cùng emission cho các subscriber đang lắng nghe. `asObservable()` chỉ che API ghi; nó **không** tạo thêm subscriber, không lưu lịch sử mới và không biến `HttpClient.get(...)` thành một HTTP request dùng chung.

```ts
const source = new Subject<number>();
const public$ = source.asObservable();

const a: number[] = [];
const b: number[] = [];

const subA = public$.subscribe(value => a.push(value));
const subB = public$.subscribe(value => b.push(value));

source.next(7); // a = [7], b = [7]

subA.unsubscribe();
source.next(8); // a = [7], b = [7, 8]
subB.unsubscribe();

// Việc hai consumer unsubscribe không tự complete nguồn Subject.
```

Trong code trên, `source` chỉ xuất hiện trong phạm vi producer minh họa. Một service thực tế phải giữ nó `private`. Hai người nghe chia sẻ nguồn phát, nhưng mỗi người giữ subscription riêng. Hủy subscription của A không hủy B và không tự `complete()` Subject.

Nếu nguồn ban đầu là **cold Observable** như HTTP, việc tạo giao diện Observable chỉ đọc không làm thay đổi quy tắc “mỗi subscription có thể khởi động một request”. Khi cần chia sẻ upstream:

```ts
import { shareReplay } from 'rxjs';

readonly remoteState$ = this.api.loadTasks().pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

Đây là một thuộc tính lớp giả định đã có `this.api.loadTasks()` trả về Observable. `shareReplay` có nhiệm vụ chia sẻ subscription và phát lại giá trị theo cấu hình; nó không phải kỹ thuật ẩn `next`. Với HTTP hữu hạn, cần xác định cache tồn tại trong bao lâu và khi nào lấy mới. Với nguồn dài hạn, `refCount: true` thường giúp ngắt upstream khi không còn consumer; service sở hữu kết nối dùng chung phải định nghĩa riêng điều kiện ngừng kết nối.

**Phân biệt mục tiêu:**

- `asObservable()`: tách **quyền đọc** khỏi **quyền phát** đối với Subject.
- `share()`/`shareReplay()`: quyết định **chia sẻ một subscription upstream** và, nếu có, replay/cache.
- `readonly` trên dữ liệu: giới hạn **quyền sửa payload** ở cấp kiểu.
- `AsyncPipe`/`takeUntilDestroyed`: quản lý **vòng đời subscription của consumer**.

Các cơ chế này giải quyết bốn bài toán khác nhau và có thể xuất hiện cùng nhau trong một tính năng.

## 8. Tích hợp Signals và NgRx

### 8.1. Angular Signals: công khai signal chỉ đọc

Nếu producer dùng Signals làm nguồn sự thật, nguyên tắc đóng gói tương tự:

```ts
import { Injectable, computed, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CounterFacade {
  private readonly countState = signal(0);

  readonly count = this.countState.asReadonly();
  readonly doubled = computed(() => this.count() * 2);

  increment(): void {
    this.countState.update(value => value + 1);
  }

  reset(): void {
    this.countState.set(0);
  }
}
```

Consumer đọc `count()`/`doubled()`; chỉ facade được gọi `set`/`update` trên `countState`. `asReadonly()` là cơ chế tương ứng với `Subject.asObservable()` ở khía cạnh **không trao quyền ghi công khai**. Nó không tự ngăn việc mutate sâu object nếu signal chứa một đối tượng mutable.

Nếu một component muốn tiêu thụ `tasks$` dưới dạng signal, có thể gọi `toSignal(facade.tasks$, { initialValue: [] as readonly Task[] })` trong injection context thích hợp. `toSignal` subscribe ngay khi được tạo và mặc định cleanup khi context bị hủy. Tránh tạo nhiều cầu nối cho cùng nguồn lạnh khi không cần thiết. Đối với dữ liệu trạng thái đã là Signals, không buộc chuyển qua Subject rồi chuyển ngược lại chỉ để tạo một API đọc.

### 8.2. NgRx: giao diện đọc qua selector, cập nhật qua action

Khi trạng thái thuộc NgRx Store, lớp facade không cần tạo thêm `BehaviorSubject` chỉ để sao chép một phần state của Store:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

@Injectable({ providedIn: 'root' })
export class TaskStoreFacade {
  private readonly store = inject(Store);

  readonly tasks$ = this.store.select(selectTasks);
  readonly taskCount = this.store.selectSignal(selectTaskCount);

  addTask(title: string): void {
    const normalized = title.trim();
    if (normalized) {
      this.store.dispatch(TaskActions.addRequested({
        title: normalized,
      }));
    }
  }
}
```

`selectTasks`, `selectTaskCount` và `TaskActions.addRequested` được giả định đã khai báo trong feature NgRx. Consumer đọc selector Observable hoặc Signal; facade phát **action** thay vì trao thẳng quyền sửa Store. Reducer chịu trách nhiệm tạo state mới; Effect xử lý side effect hoặc request bất đồng bộ khi cần. Không tạo thêm “nguồn sự thật thứ hai” bằng cách đồng bộ thủ công Store vào một Subject công khai.

Nếu Effect nhận nhiều action tải dữ liệu, lựa chọn `switchMap`, `concatMap`, `mergeMap` hoặc `exhaustMap` phải theo đúng ngữ nghĩa nghiệp vụ. Việc ẩn `next` giúp kiểm soát quyền ghi nhưng **không tự giải quyết** chuyện request cũ, lỗi bất đồng bộ hay race condition.

## 9. Vòng đời subscription và quyền kết thúc luồng

Một `Subject` được service sở hữu không nên bị component khác gọi `complete()` chỉ vì component đó đóng. Khi view dùng `AsyncPipe` hoặc `toSignal`, cơ chế đó ngừng **subscription của view**; các consumer khác vẫn có thể nhận dữ liệu từ cùng service.

| Tình huống | Hành động nên làm | Ai chịu trách nhiệm? |
| --- | --- | --- |
| Component hiển thị `tasks$` bị hủy | Ngừng subscription của component. | `AsyncPipe`/`toSignal`/`takeUntilDestroyed`. |
| User bấm nút thêm task | Gọi `facade.addTask(...)`. | Facade kiểm tra và gọi `privateSubject.next(...)`. |
| Một component không muốn nhận toast nữa | Unsubscribe khỏi `toasts$`. | Chính consumer. |
| Nguồn dùng chung của feature thật sự ngừng | Producer có thể `complete()` và dọn tài nguyên. | Service/feature sở hữu nguồn. |
| Root service tồn tại cả vòng đời ứng dụng | Thường không cần component ép service `complete()`. | Scope của service quyết định vòng đời. |

Với service được cung cấp ở cấp component qua `providers: [LocalFacade]`, Angular tạo instance theo phạm vi đó. Nếu facade thực sự cần kết thúc Subject và thu hồi timer/socket nội bộ, nó có thể triển khai `OnDestroy` hoặc sử dụng `DestroyRef`. Với `providedIn: 'root'`, một component rời trang không đồng nghĩa service kết thúc; đóng nguồn root tại `ngOnDestroy` của component là lỗi vòng đời.

**Cảnh giác với API ghi quá rộng:** Dù Subject đã private, một phương thức công khai `replaceAll(data: Task[])` mà ai cũng gọi được vẫn mở rộng quyền sửa dữ liệu. Phương thức public nên tương ứng ý định nghiệp vụ có kiểm tra, ví dụ `addTask`, `setCompleted` và `removeTask`. Một luồng chỉ đọc là điểm bắt đầu, còn **quyền thay đổi trạng thái** phải được thiết kế cho từng trường hợp.

## 10. Kiểm thử giao diện chỉ đọc và quy tắc cập nhật

Không cần lấy Subject nội bộ để ép phát sự kiện trong unit test. Hãy gọi các phương thức mà consumer thực sự có và quan sát Observable công khai.

### 10.1. Kiểm thử state phát qua API hợp lệ

```ts
import { TestBed } from '@angular/core/testing';

describe('TaskFacade', () => {
  let facade: TaskFacade;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [TaskFacade],
    });
    facade = TestBed.inject(TaskFacade);
  });

  it('phát trạng thái đầu, thêm task và cập nhật bất biến', () => {
    const snapshots: (readonly Task[])[] = [];
    const subscription = facade.tasks$.subscribe(tasks => {
      snapshots.push(tasks);
    });

    facade.addTask('  Học RxJS  ');
    facade.setCompleted('1', true);
    facade.setCompleted('1', true); // Không phát lại state không đổi.

    expect(snapshots).toHaveLength(3);
    expect(snapshots[0]).toEqual([]);
    expect(snapshots[1]).toEqual([
      { id: '1', title: 'Học RxJS', done: false },
    ]);
    expect(snapshots[2]).toEqual([
      { id: '1', title: 'Học RxJS', done: true },
    ]);
    expect(snapshots[1]).not.toBe(snapshots[2]);
    expect(snapshots[1][0]).not.toBe(snapshots[2][0]);

    subscription.unsubscribe();
  });

  it('bỏ qua thao tác không hợp lệ', () => {
    const snapshots: (readonly Task[])[] = [];
    const subscription = facade.tasks$.subscribe(tasks =>
      snapshots.push(tasks),
    );

    facade.addTask('   ');
    facade.setCompleted('không-tồn-tại', true);

    expect(snapshots).toHaveLength(1);
    expect(snapshots[0]).toEqual([]);

    subscription.unsubscribe();
  });

  it('consumer đến sau nhận state hiện tại', () => {
    facade.addTask('Một công việc');
    const snapshots: (readonly Task[])[] = [];

    const subscription = facade.tasks$.subscribe(tasks =>
      snapshots.push(tasks),
    );

    expect(snapshots).toHaveLength(1);
    expect(snapshots[0][0].title).toBe('Một công việc');

    subscription.unsubscribe();
  });
});
```

Các test trên kiểm chứng quy tắc công khai của service và hành vi của `BehaviorSubject`, không phụ thuộc cách đặt tên Subject private. Test chỉ chứng minh invariant mà API đã cam kết: state rỗng ban đầu, chuẩn hóa input, cập nhật bằng tham chiếu mới, bỏ qua no-op và replay giá trị hiện tại.

### 10.2. Kiểm tra ở cấp kiểu

Vì thuộc tính public khai báo là `Observable<readonly Task[]>`, consumer không thấy `next`:

```ts
declare const facade: TaskFacade;

facade.tasks$.subscribe(tasks => console.log(tasks.length)); // Hợp lệ.

// Dòng sau bị TypeScript báo lỗi TS2339:
// Property 'next' does not exist on type 'Observable<readonly Task[]>'.
// facade.tasks$.next([]);
```

Đây là kiểm tra bằng compiler hoặc IDE, **không phải** phép thử bảo mật runtime. Đừng dùng `as any` để buộc một consumer truy cập nguồn private trong code production.

### 10.3. Kiểm thử multicast và vòng đời consumer

Khi hai consumer cùng subscribe `tasks$`, cả hai nhận state mới từ một lần gọi `addTask`. Nếu một consumer unsubscribe, consumer còn lại tiếp tục nhận được update. Test nên thể hiện hai subscription độc lập với trạng thái chung:

```ts
it('một consumer rời đi không ngừng nguồn của consumer khác', () => {
  const facade = TestBed.inject(TaskFacade);
  const a: number[] = [];
  const b: number[] = [];

  const subA = facade.tasks$.subscribe(tasks => a.push(tasks.length));
  const subB = facade.tasks$.subscribe(tasks => b.push(tasks.length));

  facade.addTask('A');
  subA.unsubscribe();

  facade.addTask('B');
  subB.unsubscribe();

  expect(a).toEqual([0, 1]);
  expect(b).toEqual([0, 1, 2]);
});
```

Nếu producer có tác vụ bất đồng bộ, cần kiểm thử thêm việc hủy request cũ và chuyển trạng thái `loading → ready/error`. Đây là trách nhiệm của luồng effect/HTTP nằm sau phương thức nghiệp vụ, tách biệt với trách nhiệm ẩn quyền `next`.

## 11. Lỗi thiết kế thường gặp

| Mẫu dễ lỗi | Hệ quả | Thay bằng |
| --- | --- | --- |
| `public readonly state$ = new BehaviorSubject(...)` | Consumer gọi được `next`/`error`/`complete`. | `private stateSubject` + `stateSubject.asObservable()`. |
| Chỉ dùng `readonly` và tin rằng Subject đã chỉ đọc | Khóa tham chiếu thuộc tính, không khóa phương thức của đối tượng. | Đặt kiểu public là `Observable<T>` và dùng `asObservable()`. |
| Công khai `getSubject()` hoặc `getValue()` trả object mutable | Rò rỉ quyền ghi hoặc tham chiếu state hiện tại. | Công khai selector/Observable; cập nhật bất biến qua method. |
| `replaceState(any)` cho mọi consumer | Mất kiểm soát luật chuyển trạng thái dù Subject private. | Phương thức theo nghiệp vụ, dữ liệu vào có kiểu và kiểm tra. |
| Component gọi `complete()` để “dọn cleanup” | Tất cả consumer dùng chung mất nguồn. | Component unsubscribe; producer quyết định kết thúc nguồn. |
| Dùng `Subject` cho state mà component mới cần ngay | Component đến sau không thấy giá trị trước đó. | `BehaviorSubject`/selector state có initial value. |
| Dùng `BehaviorSubject` cho sự kiện toast thoáng qua | Component mới có thể nhận lại sự kiện cũ. | `Subject` cho sự kiện không cần replay. |
| `asObservable()` rồi nghĩ HTTP đã được share | Nhiều consumer vẫn có thể gọi nhiều request lên cold source. | `share`/`shareReplay` khi cần dùng chung upstream. |
| Sửa mảng/object trong emission tại chỗ | Có thể đổi dữ liệu mà không có emission; bộ lọc tham chiếu bỏ sót thay đổi. | Kiểu immutable và tạo state mới. |
| Sao chép state từ NgRx Store vào Subject khác | Hai nguồn sự thật, dễ lệch state. | Công khai `store.select` hoặc `selectSignal` và dispatch action. |

## 12. Bài thực hành: facade thông báo đơn hàng

Một tính năng Angular theo dõi trạng thái giao hàng. Backend phát các bản cập nhật trạng thái đơn qua WebSocket; người dùng có thể đánh dấu một đơn là đã đọc. Sidebar và trang chi tiết đơn cùng hiển thị dữ liệu; trang chi tiết có thể bị đóng trong khi Sidebar vẫn mở. Tính năng hiện có ba thuộc tính công khai:

```ts
readonly orders$ = new BehaviorSubject<OrderView[]>([]);
readonly unreadCount$ = new BehaviorSubject<number>(0);
readonly incoming$ = new Subject<OrderMessage>();
```

Ở thiết kế này, các component có thể tự gọi `next` vào cả ba nguồn. Thậm chí `unreadCount$` có thể không khớp với danh sách đơn; nếu một component gọi `incoming$.complete()`, các màn hình khác mất sự kiện.

**Yêu cầu:**

1. Đề xuất cấu trúc facade với Subject private và giao diện Observable chỉ đọc cho ba luồng. Xác định luồng nào nên mang **state hiện tại**, luồng nào chỉ mang **sự kiện**.
2. Thiết kế phương thức `markAsRead(orderId)` và phương thức nội bộ nhận cập nhật từ socket. Mỗi lần cập nhật phải bảo toàn invariant: số chưa đọc bằng số đơn có `read === false` trong danh sách hiện tại.
3. Chọn nơi quản lý vòng đời socket dùng chung và subscription của từng view. Giải thích vì sao đóng trang chi tiết không có quyền gọi `complete()` lên nguồn của Sidebar.
4. Giải thích cách xử lý khi socket phát cập nhật cho một đơn đã bị xóa, khi callback cũ đến muộn, và khi service gặp lỗi kết nối: lỗi nào trở thành một **giá trị state** để màn hình tiếp tục hoạt động, lỗi nào thật sự kết thúc nguồn.
5. Viết ít nhất ba kiểm thử: consumer mới nhận snapshot hiện tại, thao tác đánh dấu đã đọc cập nhật cả danh sách và bộ đếm, hủy consumer A nhưng consumer B vẫn nhận cập nhật.

**Gợi ý tự đối chiếu:** Một `BehaviorSubject<readonly OrderView[]>` private có thể làm nguồn sự thật; `unreadCount$` được **dẫn xuất** từ `orders$` bằng `map` và `distinctUntilChanged` để tránh tự đồng bộ hai Subjects. `incoming$` có thể dùng Subject private nếu chỉ biểu diễn sự kiện thoáng qua. Nếu dữ liệu đến từ socket, service quản lý socket và đưa giá trị vào Subject sau bước xác thực/chuẩn hóa; các component chỉ gọi action của facade và đọc Observable. Nếu sử dụng NgRx, selector và action có thể thay thế các Subject quản lý state ở facade.

## 13. Checklist khi review API trạng thái

- [ ] Không có `Subject`, `BehaviorSubject` hoặc `ReplaySubject` mutable trong API công khai dành cho consumer.
- [ ] Producer giữ nguồn phát private và công khai `Observable<T>` qua `asObservable()` khi cần.
- [ ] Phương thức public thể hiện ý định nghiệp vụ, có kiểm tra input và invariant.
- [ ] Dữ liệu phát ra có kiểu readonly/immutable phù hợp; không sửa payload tại chỗ.
- [ ] Loại Subject khớp nhu cầu nhận giá trị hiện tại, event thoáng qua hoặc replay.
- [ ] Đã phân biệt quyền đọc với cơ chế multicast, cache, chia sẻ upstream.
- [ ] Component chỉ quản lý subscription của mình; producer sở hữu vòng đời nguồn chia sẻ.
- [ ] Với Signals, chỉ công khai `asReadonly()` nếu consumer không được `set`/`update`.
- [ ] Với NgRx, dùng selector/action thay vì sao chép state sang Subject khác.
- [ ] Unit test chỉ đi qua API công khai và xác minh emission, bất biến, replay và nhiều consumer.

**Ghi nhớ:** `Subject` là một đầu ghi kiêm đầu đọc. Trong Angular, hãy giữ đầu ghi bên trong service/facade, công khai đầu đọc bằng `asObservable()`, và đưa mọi thay đổi qua các phương thức có chủ đích. Cách này giúp nhiều màn hình cùng nhận dữ liệu mà không tranh quyền phát sự kiện hoặc vô tình kết thúc luồng của nhau.
