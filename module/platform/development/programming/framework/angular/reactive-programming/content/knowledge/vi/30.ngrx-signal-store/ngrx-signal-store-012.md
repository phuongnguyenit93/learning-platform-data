# Kiểm thử method, giá trị dẫn xuất và vòng đời store

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular kết hợp **Signals, RxJS và NgRx** để tổ chức trạng thái và luồng sự kiện, phối hợp dữ liệu đồng bộ/bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Với **NgRx SignalStore**, logic thường được chia thành `withState`, `withComputed`, `withMethods`, `withHooks` và, khi cần RxJS, `rxMethod`. Bài toán kiểm thử không dừng lại ở câu hỏi “method trả đúng giá trị chưa?”: cần xác minh **state đã đổi theo hợp đồng**, **giá trị dẫn xuất luôn nhất quán**, và **đăng ký/teardown đúng vòng đời của store**.

Ví dụ, một SignalStore quản lý danh sách công việc cho một màn hình có thể:

- Cho phép chọn một task, đánh dấu hoàn thành, lọc danh sách bằng method đồng bộ.
- Tính `doneCount` và `selectedTask` bằng `computed`, không lưu thành hai writable field.
- Tải danh sách qua HTTP bằng `rxMethod` và `switchMap` để chỉ giữ kết quả truy vấn mới nhất.
- Khởi tạo một listener trong `onInit` và hủy nó trong `onDestroy` để không cập nhật state của màn hình đã bị phá hủy.

Nếu chỉ test state cuối cùng ở tình huống thuận lợi, bạn rất dễ bỏ sót **tính toán stale**, **request cũ ghi đè kết quả mới**, **subscriber không được hủy**, hoặc **store dùng scope root khi thực ra cần instance riêng cho mỗi component**. Bài thuộc chương **NgRx SignalStore** và đi từ hợp đồng thiết kế đến các test thực thi được bằng Jasmine, Angular TestBed và `HttpTestingController`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **method đồng bộ**, **derived signal**, **RxJS method** và **lifecycle hook** theo trách nhiệm và kiểu kiểm thử.
2. Tạo một SignalStore typed bằng `signalStore`, `withState`, `withComputed` và `withMethods`; thiết kế state tối thiểu để dễ kiểm tra.
3. Kiểm thử `patchState` với **đầu vào biên**, no-op, cập nhật bất biến và lựa chọn hiện hành không mồ côi.
4. Xác nhận `computed` luôn dẫn xuất từ state nguồn; hiểu **lazy evaluation**, memoization và dependency tracking, tránh đếm số lần recomputation như một cam kết API không có.
5. Kiểm thử `rxMethod` với **HTTP thành công, lỗi, request cũ bị hủy**, và lần request mới vẫn chạy được sau lỗi.
6. Kiểm thử `withHooks`: listener được tạo khi store khởi tạo và được dọn khi **injector/owner** bị hủy.
7. Phân biệt store `providedIn: 'root'` với store được cung cấp ở `providers` của component/route và hệ quả của mỗi scope.
8. Dùng **mock service** cho pure/contract tests, `HttpTestingController` cho integration tests, và kiểm thử một chuỗi chuyển đổi trạng thái thay vì chỉ nhìn snapshot cuối.
9. Nhận diện giới hạn của TypeScript types, frozen data, client cancellation và quan hệ giữa SignalStore với NgRx Store/Effects.

## 2. Bản đồ kiểm thử: mỗi feature có hợp đồng khác nhau

| Thành phần | Vai trò | Test cần chứng minh |
| --- | --- | --- |
| `withState` | Chứa nguồn trạng thái writable nội bộ | Initial state hợp lệ; shape và bất biến của source state. |
| `withMethods` | Lộ command/action API của store | Method cập nhật đúng state, no-op hợp lý, không mutate dữ liệu cũ. |
| `withComputed` | Tính read model từ source signals | Kết quả đúng sau nhiều chuỗi method; không lưu giá trị dẫn xuất bị stale. |
| `rxMethod` | Nhận value/signal/observable và đưa vào RxJS pipeline | Thứ tự, latest-only, error isolation và teardown theo owner. |
| `withHooks` | Khởi tạo/dọn resource theo đời store | `onInit` đăng ký đúng lúc; `onDestroy` cleanup đúng lúc; không leak. |
| Provider/injector | Xác định instance store sống bao lâu | Hai component có state độc lập nếu component-scoped; shared instance nếu root-scoped. |
| API boundary | Chuyển JSON/HTTP thành state dữ liệu | DTO validation, không tin TypeScript generic là runtime schema. |

**Khác với NgRx Store truyền thống:** SignalStore không bắt buộc phải có action/reducer/Effect. Method là API trực tiếp của một store instance. Tuy vậy, các nguyên tắc **một nguồn sự thật, bất biến khi cập nhật object, quản lý subscription và kiểm thử trạng thái bất đồng bộ** vẫn giữ nguyên.

### 2.1. Ba lớp kiểm thử phù hợp

1. **Synchronous store tests**: khởi tạo SignalStore trong TestBed, gọi method và đọc signal ngay. Không cần template/HTTP.
2. **Async method tests**: dùng fake API hoặc `HttpTestingController` để kiểm soát response, lỗi và việc unsubscribe. Không dùng network thật.
3. **Lifecycle/component tests**: đặt store trong injector có thể bị hủy, kiểm tra `onInit/onDestroy` và sự cô lập giữa các instances.

Không bắt mọi test dựng cả application component tree. Một test method `toggleDone` không cần HTTP; một test teardown cần **DestroyRef/injector đúng** chứ không thể giả bằng cách chỉ bỏ reference JavaScript tới store.

## 3. State machine của ví dụ: danh sách công việc

Giả định màn hình quản lý task từ một API:

```text
GET /api/tasks?q=<query>

Response:
  Task[] gồm id, title, done

User intents:
  choose(id | null)
  toggleDone(id)
  setShowDoneOnly(boolean)
  search(query)
  reset()
```

### 3.1. Những invariant cần giữ

- **I1.** Mỗi task có ID duy nhất; `title` không rỗng sau chuẩn hóa API.
- **I2.** `selectedId` là `null` hoặc trỏ tới task hiện có trong `tasks`.
- **I3.** `doneCount` bằng số task `done===true`; không phải writable field độc lập.
- **I4.** `visibleTasks` chỉ chứa các task thỏa filter hiện hành; không làm thay đổi array gốc.
- **I5.** `status` chỉ ở một trong `idle/loading/success/error`; khi bắt đầu request mới phải xóa lỗi cũ.
- **I6.** Kết quả của GET đã lỗi thời không được ghi đè request hiện hành.
- **I7.** Khi owner store bị hủy, các subscription do store sở hữu phải được cleanup.

I1–I5 chủ yếu kiểm tra **state và read model**; I6 liên quan **thứ tự sự kiện bất đồng bộ**; I7 liên quan **vòng đời DI**. Một test `expect(store.doneCount()).toBe(2)` không chứng minh được I6 hoặc I7.

### 3.2. Model typed

```ts
// tasks.models.ts
export interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
}

export type LoadStatus = 'idle' | 'loading' | 'success' | 'error';

export interface TasksState {
  readonly tasks: readonly Task[];
  readonly selectedId: string | null;
  readonly showDoneOnly: boolean;
  readonly query: string;
  readonly status: LoadStatus;
  readonly errorMessage: string | null;
}

export const initialTasksState: TasksState = {
  tasks: [],
  selectedId: null,
  showDoneOnly: false,
  query: '',
  status: 'idle',
  errorMessage: null
};
```

**Không lưu thêm** `doneCount`, `visibleTasks`, `isEmpty` hoặc `selectedTask` trong `TasksState`. Chúng là **giá trị dẫn xuất**. Việc giữ ít nguồn writable hơn giúp giảm số invariant phải đồng bộ sau mỗi method.

### 3.3. Dữ liệu ví dụ

```json
[
  { "id": "t-1", "title": "Học Signals", "done": true },
  { "id": "t-2", "title": "Viết kiểm thử", "done": false },
  { "id": "t-3", "title": "Đọc NgRx", "done": true }
]
```

Với dữ liệu này, `doneCount()===2`. Nếu `showDoneOnly()===true` thì `visibleTasks()` gồm `t-1` và `t-3`. Nếu chọn `t-2` rồi nhận danh sách mới chỉ còn `t-1`, selection phải về `null` theo I2.

## 4. Tách API service khỏi store để dễ mock

SignalStore không nên tự mở socket hoặc gọi network bên trong `computed`. API là một dependency được inject vào method bất đồng bộ. Chúng ta sẽ dùng `HttpClient` trong service và **mock service** khi test logic đồng bộ.

```ts
// tasks-api.service.ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Task } from './tasks.models';

@Injectable({ providedIn: 'root' })
export class TasksApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Task[]> {
    return this.http.get<readonly Task[]>(
      '/api/tasks',
      { params: { q: query } }
    );
  }
}
```

`HttpClient.get<readonly Task[]>` là **khai báo kiểu ở compile-time**, không tự validate nội dung JSON runtime. Trong dự án có nguồn API không đáng tin, đặt validator/adapter tại biên dữ liệu để kiểm tra ID duy nhất, `title` và `done` trước khi cập nhật store. Bài sẽ dùng response giả định hợp lệ để tập trung vào test SignalStore; mục 16 nói cách test dữ liệu sai.

### 4.1. Kiến trúc của một lượt tìm kiếm

```text
Component event
   │
   ▼
store.search(query)  ──────> rxMethod<string>
                              │
                              ├─ tap: status=loading
                              ▼
                           switchMap
                              │
                              ▼
                       TasksApi.search()
                        ┌─────┴─────┐
                        │           │
                     Success      Failure
                        │           │
                        ▼           ▼
                     patchState  patchState
                     tasks       status=error
                     status=success
                        │
                        ▼
                   computed read model
                        │
                        ▼
                  template signals
```

**Chính sách:** tìm kiếm là một GET **latest-only**. Request mới khiến request cũ không còn cần thiết; `switchMap` hủy subscription inner cũ. Điều này không chứng minh backend không nhận request, chỉ chứng minh consumer này không dùng kết quả GET cũ sau khi đã unsubscribe.

## 5. Tạo SignalStore với state, computed và methods

API cốt lõi của NgRx SignalStore trong ví dụ:

| API | Tác dụng |
| --- | --- |
| `signalStore(...)` | Định nghĩa store có DI token và những features kết hợp theo thứ tự. |
| `withState(initialState)` | Tạo source state/slices như `tasks()` và `selectedId()`. |
| `withComputed(store => (...))` | Tạo computed signals đọc các nguồn hiện hành. |
| `withMethods(store => (...))` | Định nghĩa các thao tác thay đổi state hoặc gọi rxMethod. |
| `patchState(store, partialOrUpdater)` | Cập nhật source state qua patch, hỗ trợ updater dựa trên state hiện tại. |
| `rxMethod<T>(pipe(...))` | Kết nối lời gọi method với pipeline RxJS và lifecycle store. |
| `withHooks(...)` | Chạy logic init/destroy đúng vòng đời instance. |

Các ví dụ dùng cách import thông dụng từ `@ngrx/signals` và `@ngrx/signals/rxjs-interop`. Khi triển khai dự án thực, cần đồng bộ phiên bản Angular, NgRx và RxJS với API mà codebase đang sử dụng.

### 5.1. Store đầy đủ (đồng bộ + bất đồng bộ)

```ts
// tasks.store.ts
import { computed, inject } from '@angular/core';
import {
  patchState, signalStore,
  withComputed, withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import {
  EMPTY, catchError, map, pipe, switchMap, tap
} from 'rxjs';
import {
  Task, TasksState, initialTasksState
} from './tasks.models';
import { TasksApi } from './tasks-api.service';

export const TasksStore = signalStore(
  // Store do component/feature provider sở hữu (xem mục 14).
  withState<TasksState>(initialTasksState),

  withComputed(store => ({
    doneCount: computed(() =>
      store.tasks().filter(task => task.done).length
    ),
    visibleTasks: computed(() => {
      const tasks = store.tasks();
      return store.showDoneOnly()
        ? tasks.filter(task => task.done)
        : tasks;
    }),
    selectedTask: computed(() => {
      const id = store.selectedId();
      return id === null
        ? null
        : store.tasks().find(task => task.id === id) ?? null;
    }),
    isBusy: computed(() => store.status() === 'loading'),
    canChoose: computed(() => store.tasks().length > 0)
  })),

  withMethods((store, api = inject(TasksApi)) => ({
    choose(id: string | null): void {
      if (id === store.selectedId()) return;
      if (id !== null && !store.tasks().some(t => t.id === id)) {
        return; // ID lạ không làm selection mồ côi.
      }
      patchState(store, { selectedId: id });
    },

    toggleDone(id: string): void {
      if (!store.tasks().some(task => task.id === id)) return;

      patchState(store, state => ({
        tasks: state.tasks.map(task =>
          task.id === id
            ? { ...task, done: !task.done }
            : task
        )
      }));
    },

    setShowDoneOnly(showDoneOnly: boolean): void {
      if (showDoneOnly === store.showDoneOnly()) return;
      patchState(store, { showDoneOnly });
    },

    reset(): void {
      // Tạo array/object mới để không dùng chung reference có thể mutate.
      patchState(store, {
        ...initialTasksState,
        tasks: []
      });
    },

    search: rxMethod<string>(pipe(
      map(query => query.trim()),
      tap(query => {
        patchState(store, {
          query,
          status: 'loading',
          errorMessage: null
        });
      }),
      switchMap(query => api.search(query).pipe(
        tap(tasks => {
          // API adapter cần validate DTO trước bước này khi cần.
          const cleanTasks: readonly Task[] =
            tasks.map(task => ({ ...task }));
          patchState(store, state => ({
            tasks: cleanTasks,
            status: 'success',
            errorMessage: null,
            selectedId:
              state.selectedId !== null &&
              cleanTasks.some(t => t.id === state.selectedId)
                ? state.selectedId
                : null
          }));
        }),
        catchError(() => {
          patchState(store, {
            status: 'error',
            errorMessage: 'Không tải được danh sách công việc'
          });
          // Complete inner, không làm chết pipeline rxMethod.
          return EMPTY;
        })
      ))
    ))
  }))
);
```

**Đọc model:** `TasksStore` là một token DI do `signalStore` tạo; sau khi inject, source/derived signals được đọc như `store.tasks()`, `store.doneCount()`, `store.visibleTasks()`. Methods được gọi như `store.choose('t-2')` hoặc `store.search('ngrx')`. Không cần thêm `BehaviorSubject` làm nguồn ghi thứ hai.

### 5.2. Những quyết định có chủ đích trong store

1. `toggleDone` dùng `map` và spread **chỉ task thay đổi**, không sửa array/source object cũ.
2. `choose` từ chối ID lạ; sau search success, `selectedId` được đưa về `null` nếu task không còn.
3. `doneCount`/`visibleTasks`/`selectedTask` được tính **từ source state** nên không cần đồng bộ bằng một Effect khác.
4. `search` dùng `rxMethod` + `switchMap` latest-only cho GET, khác với tác vụ PATCH cần ACK.
5. `catchError` đặt **trong inner HTTP** rồi trả `EMPTY` để lần tìm kiếm tiếp theo còn hoạt động.
6. `reset` đưa các field về trạng thái đầu nhưng không **tự động hủy** một GET đang active; nếu feature cần reset có tính hủy request, phải gắn thêm trigger/owner phù hợp (mục 13).

### 5.3. Một giới hạn quan trọng của demo

Tác vụ `toggleDone` chỉ cập nhật **state cục bộ** để minh họa method và computed. Nó **không** gửi PATCH server và không được gọi là “đã lưu thành công” trong nghiệp vụ thật. Khi cần ghi backend, thiết kế command method với optimistic/pessimistic policy, ACK, lỗi, revision và retry phù hợp; không dùng `switchMap` cho mọi mutation chỉ vì GET dùng nó.

## 6. Khởi tạo store trong TestBed

Store ví dụ không chỉ là một plain object; `signalStore` sử dụng **Angular injection context** khi tạo instance, đặc biệt vì `inject(TasksApi)` và `rxMethod`. Cách test đơn giản, thực tế là tạo injector bằng `TestBed`.

### 6.1. Mock API có thể điều khiển

```ts
// tasks.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { of, Observable } from 'rxjs';
import { Task } from './tasks.models';
import { TasksApi } from './tasks-api.service';
import { TasksStore } from './tasks.store';

describe('TasksStore: synchronous methods & computed', () => {
  let store: InstanceType<typeof TasksStore>;
  let api: jasmine.SpyObj<TasksApi>;

  const sample: readonly Task[] = [
    { id: 't-1', title: 'Học Signals', done: true },
    { id: 't-2', title: 'Viết kiểm thử', done: false },
    { id: 't-3', title: 'Đọc NgRx', done: true }
  ];

  beforeEach(() => {
    api = jasmine.createSpyObj<TasksApi>('TasksApi', ['search']);
    api.search.and.returnValue(of(sample));

    TestBed.configureTestingModule({
      providers: [
        TasksStore,
        { provide: TasksApi, useValue: api }
      ]
    });
    store = TestBed.inject(TasksStore);
  });

  it('khởi tạo đúng state nguồn và giá trị dẫn xuất', () => {
    expect(store.tasks()).toEqual([]);
    expect(store.selectedId()).toBeNull();
    expect(store.showDoneOnly()).toBeFalse();
    expect(store.query()).toBe('');
    expect(store.status()).toBe('idle');
    expect(store.errorMessage()).toBeNull();
    expect(store.doneCount()).toBe(0);
    expect(store.visibleTasks()).toEqual([]);
    expect(store.selectedTask()).toBeNull();
    expect(store.isBusy()).toBeFalse();
  });

  it('search thành công cập nhật source và computed', () => {
    store.search(' ngRx ');

    expect(api.search).toHaveBeenCalledOnceWith('ngRx');
    expect(store.status()).toBe('success');
    expect(store.query()).toBe('ngRx');
    expect(store.tasks()).toEqual(sample);
    expect(store.doneCount()).toBe(2);
    expect(store.visibleTasks()).toHaveSize(3);
    expect(store.canChoose()).toBeTrue();
  });
});
```

Trong ví dụ này, `of(sample)` là Observable **phát đồng bộ**, nên khi `store.search(' ngRx ')` được gọi, cả trạng thái loading và success có thể diễn ra trước assertion kế tiếp. Test này phù hợp để kiểm tra **kết quả cuối của mock đồng bộ**, nhưng **không** chứng minh UI có thời gian hiển thị loading. Muốn kiểm tra từng giai đoạn bất đồng bộ và cancellation, dùng `Subject`/`HttpTestingController` như các mục tiếp.

### 6.2. Tại sao không `new TasksStore()`?

`TasksStore` do `signalStore(...)` tạo trong hệ sinh thái DI; code store dùng `inject(TasksApi)` nên ngoài injection context sẽ không khởi tạo đúng. Đừng tạo một object giả có các field `tasks()/doneCount()` rồi coi như đã test code thật. `TestBed.inject(TasksStore)` giúp chạy đúng method/computed và dependency injection của SignalStore.

## 7. Kiểm thử method đồng bộ theo precondition và postcondition

Method không cần trả Observable hoặc Promise nếu nó chỉ thay một phần source state. Hãy kiểm tra **đầu vào hợp lệ**, **đầu vào không hợp lệ**, **nhánh không liên quan** và **dữ liệu trước đó**.

### 7.1. `choose`: ID hợp lệ, ID lạ và clear selection

```ts
// Các test dưới đây nằm trong describe có beforeEach ở mục 6.
it('chỉ cho chọn task tồn tại và cho phép bỏ chọn', () => {
  store.search('tasks'); // Mock API trả sample.
  store.choose('t-2');
  expect(store.selectedId()).toBe('t-2');
  expect(store.selectedTask()).toEqual({
    id: 't-2',
    title: 'Viết kiểm thử',
    done: false
  });

  store.choose('unknown');
  expect(store.selectedId()).toBe('t-2');

  store.choose(null);
  expect(store.selectedId()).toBeNull();
  expect(store.selectedTask()).toBeNull();
});
```

Nếu component cố chọn ID không nằm trong danh sách, method **không làm selectedId thành ID mồ côi**. Đây là invariant I2. Đừng chỉ test `store.choose('t-2')` rồi bỏ qua ID lạ: nhiều lỗi thực tế xảy ra sau khi danh sách bị reload, filter hoặc route thay đổi.

### 7.2. `toggleDone`: chỉ thay task đích, không mutate nguồn cũ

```ts
it('toggle đúng task, giữ nguyên object cũ', () => {
  store.search('tasks');

  const beforeArray = store.tasks();
  const beforeFirst = beforeArray[0];
  const beforeSecond = beforeArray[1];
  const beforeThird = beforeArray[2];

  store.toggleDone('t-2');

  expect(store.tasks()).not.toBe(beforeArray);
  expect(store.tasks()[0]).toBe(beforeFirst);
  expect(store.tasks()[1]).not.toBe(beforeSecond);
  expect(store.tasks()[2]).toBe(beforeThird);
  expect(beforeSecond.done).toBeFalse();
  expect(store.tasks()[1].done).toBeTrue();
  expect(store.doneCount()).toBe(3);
  expect(store.status()).toBe('success');
});

it('toggle ID không tồn tại là no-op theo state nguồn', () => {
  store.search('tasks');
  const before = store.tasks();
  const countBefore = store.doneCount();

  store.toggleDone('missing');

  expect(store.tasks()).toBe(before);
  expect(store.doneCount()).toBe(countBefore);
});
```

Đoạn `toggleDone` trong store sử dụng updater:

```ts
patchState(store, state => ({
  tasks: state.tasks.map(task =>
    task.id === id ? { ...task, done: !task.done } : task
  )
}));
```

Phép `map` tạo array mới và spread **chỉ task bị thay đổi**. Các task còn lại được chia sẻ reference, giúp giảm công việc của consumer và làm test identity rõ ràng. Một giải pháp như `store.tasks()[1].done = true` sẽ mutate object đang được consumer khác giữ và không phải một cập nhật SignalStore hợp lệ.

### 7.3. `setShowDoneOnly`: filter không phá danh sách nguồn

```ts
it('đổi filter chỉ thay read model, không sửa tasks', () => {
  store.search('tasks');
  const originalTasks = store.tasks();
  const originalSnapshot = JSON.stringify(originalTasks);

  store.setShowDoneOnly(true);

  expect(store.showDoneOnly()).toBeTrue();
  expect(store.visibleTasks().map(t => t.id)).toEqual([
    't-1', 't-3'
  ]);
  expect(store.tasks()).toBe(originalTasks);
  expect(JSON.stringify(store.tasks())).toBe(originalSnapshot);

  store.setShowDoneOnly(false);
  expect(store.visibleTasks()).toHaveSize(3);
});
```

`visibleTasks` có thể tạo **array mới khi phép tính thực sự chạy lại**, nhưng test này không nên assert “mỗi lần đọc `visibleTasks()` phải tạo array mới” — `computed` có memoization. Hãy kiểm tra **giá trị** và **việc không mutate source**.

### 7.4. `reset`: trạng thái sạch và các giá trị dẫn xuất tương ứng

```ts
it('reset đưa cả source và derived values về ban đầu', () => {
  store.search('tasks');
  store.choose('t-2');
  store.toggleDone('t-2');
  store.setShowDoneOnly(true);

  store.reset();

  expect(store.tasks()).toEqual([]);
  expect(store.selectedId()).toBeNull();
  expect(store.showDoneOnly()).toBeFalse();
  expect(store.query()).toBe('');
  expect(store.status()).toBe('idle');
  expect(store.errorMessage()).toBeNull();
  expect(store.doneCount()).toBe(0);
  expect(store.visibleTasks()).toEqual([]);
  expect(store.selectedTask()).toBeNull();
});
```

Trong demo, `reset` chỉ đặt lại state, **không hủy HTTP GET đang chạy**. Test này dùng mock `of(...)` đã complete, nên không có request còn chờ. Khi chức năng “Reset/Logout” có nghĩa **kết quả HTTP trước đó tuyệt đối không được áp dụng**, cần thiết kế thêm cancellation/request generation và test với request chưa hoàn thành (mục 13).

### 7.5. Kiểm thử một chuỗi method, không chỉ method riêng

```ts
it('giữ invariant qua chọn → toggle → filter → reload', () => {
  store.search('tasks');

  store.choose('t-2');
  store.toggleDone('t-2');
  expect(store.doneCount()).toBe(3);
  expect(store.selectedTask()?.done).toBeTrue();

  store.setShowDoneOnly(true);
  expect(store.visibleTasks().map(t => t.id)).toEqual([
    't-1', 't-2', 't-3'
  ]);

  // Lượt load mới không còn t-2.
  api.search.and.returnValue(of([
    { id: 't-1', title: 'Học Signals', done: true }
  ]));
  store.search('new list');

  expect(store.tasks().map(t => t.id)).toEqual(['t-1']);
  expect(store.selectedId()).toBeNull();
  expect(store.selectedTask()).toBeNull();
  expect(store.doneCount()).toBe(1);
});
```

**Vì sao cần chuỗi?** Nếu chỉ test `choose` và `search` độc lập, bạn có thể không phát hiện tình huống `selectedId` trỏ tới task đã biến mất sau lần search mới. Việc test **hành vi giao nhau** là cách kiểm chứng invariant xuyên method.

## 8. Kiểm thử `withComputed`: đúng giá trị, không tạo nguồn ghi thứ hai

Giá trị dẫn xuất là **read model**, không phải command. Với `computed`, tính toán được memoized và dependency tracking diễn ra khi computed được đọc. Vì thế test trước hết nên hỏi: **Sau một chuỗi thay đổi nguồn, kết quả có đúng không?**

### 8.1. Derived values phải đồng bộ với source

```ts
it('doneCount luôn được suy ra từ tasks hiện hành', () => {
  store.search('tasks'); // 2 done.
  expect(store.doneCount()).toBe(2);

  store.toggleDone('t-2');
  expect(store.doneCount()).toBe(3);

  store.toggleDone('t-1');
  expect(store.doneCount()).toBe(2);

  store.reset();
  expect(store.doneCount()).toBe(0);
});
```

Nếu store lưu thêm writable field `doneCount`, mọi method thay `tasks` phải nhớ cập nhật count. Chỉ cần quên một method sẽ tạo read model sai. `withComputed` loại bỏ việc phải đồng bộ bằng tay.

### 8.2. Computed có thể đọc dependency động

`visibleTasks` trong ví dụ:

```ts
visibleTasks: computed(() => {
  const tasks = store.tasks();
  return store.showDoneOnly()
    ? tasks.filter(task => task.done)
    : tasks;
})
```

Nó phụ thuộc `tasks` và `showDoneOnly`. Nếu code chuyển thành:

```ts
// KHÔNG NÊN: chụp snapshot ngoài computed.
const tasksOnce = store.tasks();
const visible = computed(() =>
  tasksOnce.filter(task => task.done)
);
```

thì computed không còn **đọc signal tasks() bên trong hàm tính**, nên có thể không theo dõi những lần load mới. Bản đúng đọc signal **trong callback computed**.

Test:

```ts
it('visibleTasks phản ánh list mới trong khi filter đang bật', () => {
  store.search('initial');
  store.setShowDoneOnly(true);
  expect(store.visibleTasks().map(t => t.id))
    .toEqual(['t-1', 't-3']);

  api.search.and.returnValue(of([
    { id: 'n-1', title: 'Task mới', done: false },
    { id: 'n-2', title: 'Task hoàn thành', done: true }
  ]));
  store.search('next');

  expect(store.visibleTasks().map(t => t.id))
    .toEqual(['n-2']);
});
```

### 8.3. Lazy evaluation và memoization: kiểm thử cẩn thận

`computed` thường **không đánh giá lại cho tới khi được đọc** sau khi dependency thay đổi. Để chứng minh ý tưởng, một Signal độc lập có thể được kiểm thử:

```ts
import { computed, signal } from '@angular/core';

it('computed không phải phép tính chạy ở mỗi lần đọc', () => {
  const source = signal(2);
  let evaluations = 0;
  const doubled = computed(() => {
    evaluations += 1;
    return source() * 2;
  });

  expect(evaluations).toBe(0); // Chưa đọc.
  expect(doubled()).toBe(4);
  expect(evaluations).toBe(1);

  expect(doubled()).toBe(4);
  expect(evaluations).toBe(1); // Dependency không đổi.

  source.set(3);
  expect(doubled()).toBe(6);
  expect(evaluations).toBe(2);
});
```

Test trên minh họa **ngữ nghĩa Angular `computed`** trong điều kiện kiểm soát, không phải test implementation nội bộ NgRx. Với business tests cho `withComputed`, ưu tiên assert **giá trị chính xác** thay vì khóa chặt số lần tính toán nội bộ (có thể thay đổi theo chiến lược dependency, equality và cách consumer đọc).

### 8.4. Dependency động phải bỏ nhánh không còn được đọc

```ts
import { computed, signal } from '@angular/core';

it('computed chỉ phụ thuộc nhánh thực sự được đọc', () => {
  const showExtra = signal(false);
  const regular = signal('A');
  const extra = signal('B');
  let runs = 0;

  const label = computed(() => {
    runs += 1;
    return showExtra() ? extra() : regular();
  });

  expect(label()).toBe('A');
  extra.set('C');
  expect(label()).toBe('A');
  expect(runs).toBe(1);

  showExtra.set(true);
  expect(label()).toBe('C');
  expect(runs).toBe(2);

  regular.set('D');
  expect(label()).toBe('C');
  expect(runs).toBe(2);
});
```

Ví dụ giải thích vì sao dependency tracking là **động**: trong một lần tính, callback chỉ đăng ký những signals thật sự được đọc. Với SignalStore, điều này giúp các computed có nhánh điều kiện không phải đánh giá lại vì mọi field không liên quan.

### 8.5. Đừng dùng computed để phát command

```ts
// SAI về trách nhiệm:
// computed(() => {
//   if (store.doneCount() === 5) {
//     api.save(); // Side effect trong phép dẫn xuất!
//   }
//   return store.doneCount();
// });
```

`computed` phải là phép dẫn xuất thuần, không gọi HTTP, dispatch command hoặc patch state. Nếu cần phản ứng với một thay đổi để tạo side effect, xác định owner rõ (command method, `rxMethod`, lifecycle hook hoặc Angular effect có teardown phù hợp) và kiểm thử riêng. Đừng kỳ vọng việc đọc computed bao nhiêu lần sẽ tương đương bấy nhiêu action nghiệp vụ.

## 9. Testing asynchronous `rxMethod` bằng controlled Observable

Với request thật, các thời điểm **trước khi response**, **sau response** và **sau lỗi** đều có ý nghĩa. Thay `of(sample)` bằng `Subject` để kiểm soát từng thời điểm.

### 9.1. Success và status transition

```ts
// rx-method.spec.ts
import { TestBed } from '@angular/core/testing';
import { Subject, Observable } from 'rxjs';
import { Task } from './tasks.models';
import { TasksApi } from './tasks-api.service';
import { TasksStore } from './tasks.store';

describe('TasksStore: rxMethod lifecycle', () => {
  let store: InstanceType<typeof TasksStore>;
  let api: jasmine.SpyObj<TasksApi>;

  beforeEach(() => {
    api = jasmine.createSpyObj<TasksApi>('TasksApi', ['search']);
    TestBed.configureTestingModule({
      providers: [
        TasksStore,
        { provide: TasksApi, useValue: api }
      ]
    });
    store = TestBed.inject(TasksStore);
  });

  it('idle → loading → success, clear lỗi cũ', () => {
    const response$ = new Subject<readonly Task[]>();
    api.search.and.returnValue(response$.asObservable());

    expect(store.status()).toBe('idle');
    store.search(' rxjs ');
    expect(store.query()).toBe('rxjs');
    expect(store.status()).toBe('loading');
    expect(store.isBusy()).toBeTrue();
    expect(api.search).toHaveBeenCalledOnceWith('rxjs');

    response$.next([
      { id: 't-8', title: 'Viết test', done: false }
    ]);
    response$.complete();

    expect(store.status()).toBe('success');
    expect(store.isBusy()).toBeFalse();
    expect(store.errorMessage()).toBeNull();
    expect(store.tasks().map(t => t.id)).toEqual(['t-8']);
  });
});
```

`Subject` ở đây đóng vai trò response có thể kiểm soát. Test có thể kiểm tra **loading trước khi next**. Nếu không kiểm soát thời gian, mock `of(...)` phát ngay và test sẽ chỉ nhìn thấy success.

### 9.2. Lỗi không làm chết stream và tìm kiếm sau vẫn chạy

```ts
it('HTTP lỗi được giữ trong state và request tiếp theo vẫn hoạt động', () => {
  const failed$ = new Subject<readonly Task[]>();
  const success$ = new Subject<readonly Task[]>();
  api.search.and.returnValues(
    failed$.asObservable(),
    success$.asObservable()
  );

  store.search('first');
  failed$.error(new Error('Mất kết nối'));

  expect(store.status()).toBe('error');
  expect(store.errorMessage())
    .toBe('Không tải được danh sách công việc');

  store.search('second');
  expect(store.status()).toBe('loading');
  expect(store.errorMessage()).toBeNull();

  success$.next([
    { id: 't-9', title: 'Tải lại thành công', done: true }
  ]);
  success$.complete();

  expect(api.search).toHaveBeenCalledTimes(2);
  expect(store.status()).toBe('success');
  expect(store.tasks()[0].id).toBe('t-9');
  expect(store.doneCount()).toBe(1);
});
```

**Điểm quyết định:** `catchError` nằm trong inner `api.search(query).pipe(...)`. Sau lỗi, `EMPTY` complete riêng inner; outer `rxMethod` vẫn tiếp nhận lời gọi `search` tiếp theo. Nếu đặt `catchError` ngoài toàn bộ `switchMap` rồi trả một Observable hữu hạn, pipeline ngoài có thể complete và bỏ các lệnh sau.

### 9.3. Latest-only: response cũ không ghi đè mới

```ts
it('search B unsubscribe source A và bỏ kết quả A', () => {
  const old$ = new Subject<readonly Task[]>();
  const newer$ = new Subject<readonly Task[]>();
  api.search.and.callFake(query =>
    query === 'a'
      ? old$.asObservable()
      : newer$.asObservable()
  );

  store.search('a');
  expect(old$.observers.length).toBe(1);

  store.search('ab');
  expect(old$.observers.length).toBe(0);
  expect(newer$.observers.length).toBe(1);

  newer$.next([
    { id: 'new', title: 'Kết quả hiện hành', done: true }
  ]);
  newer$.complete();

  // Subject cũ không còn subscriber của pipeline.
  old$.next([
    { id: 'old', title: 'Kết quả lỗi thời', done: false }
  ]);

  expect(store.query()).toBe('ab');
  expect(store.tasks().map(t => t.id)).toEqual(['new']);
  expect(store.status()).toBe('success');
});
```

`Subject.observers` hữu ích cho test ví dụ để nhìn subscription count, nhưng đó là thuộc tính RxJS có thể thay đổi/không được khuyến nghị dùng trong test dài hạn. Test đáng tin hơn cho HTTP thực là kiểm tra `TestRequest.cancelled` qua `HttpTestingController` (mục 10). Hãy chọn assertion ổn định nhất với phiên bản thư viện trong dự án.

### 9.4. `rxMethod` không biến command thành Promise

`store.search('ab')` chỉ đưa input vào pipeline; không phải một API có thể `await` để nhận `Task[]` như một Promise trả dữ liệu. **Kết quả được phản ánh vào store signals**, hoặc thành một result/notification riêng nếu bạn thiết kế. Nếu màn hình cần phân biệt “lệnh đã được nhận”, “đang chạy” và “server đã ACK”, mô hình status/command ID rõ ràng quan trọng hơn giá trị trả về của method.

## 10. Kiểm thử HTTP bằng `HttpTestingController`

Mock service rất hữu ích để kiểm tra business state, nhưng không chứng minh `HttpClient` thực sự gửi đúng URL/query, việc GET cũ bị hủy ở tầng HTTP hay xử lý response/error đúng khi dùng API service thật. `HttpTestingController` cho phép:

1. Bắt request dựa trên method, URL và query params.
2. Giữ request đang chờ trong test.
3. Phát response thành công hoặc lỗi giả.
4. Kiểm tra `TestRequest.cancelled` khi subscription bị hủy.
5. Gọi `verify()` để tìm request còn treo không được xử lý.

### 10.1. TestBed với TasksApi thật

```ts
// tasks.http.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TasksStore } from './tasks.store';

describe('TasksStore + real TasksApi + HTTP mock', () => {
  let store: InstanceType<typeof TasksStore>;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        TasksStore,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    store = TestBed.inject(TasksStore);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    http.verify({ ignoreCancelled: true });
  });

  it('gửi GET đúng query và chuyển loading → success', () => {
    store.search('  angular  ');
    expect(store.status()).toBe('loading');
    expect(store.query()).toBe('angular');

    const request = http.expectOne(req =>
      req.method === 'GET' &&
      req.url === '/api/tasks' &&
      req.params.get('q') === 'angular'
    );

    request.flush([
      { id: 't-7', title: 'Angular test', done: false },
      { id: 't-8', title: 'NgRx test', done: true }
    ]);

    expect(store.status()).toBe('success');
    expect(store.errorMessage()).toBeNull();
    expect(store.tasks()).toHaveSize(2);
    expect(store.doneCount()).toBe(1);
  });

  it('search B hủy HTTP GET A, chỉ dùng response của B', () => {
    store.search('a');
    const first = http.expectOne(req =>
      req.url === '/api/tasks' &&
      req.params.get('q') === 'a'
    );

    store.search('ab');
    expect(first.cancelled).toBeTrue();

    const second = http.expectOne(req =>
      req.url === '/api/tasks' &&
      req.params.get('q') === 'ab'
    );
    second.flush([
      { id: 't-new', title: 'Kết quả mới', done: true }
    ]);

    expect(store.query()).toBe('ab');
    expect(store.tasks().map(t => t.id)).toEqual(['t-new']);
    expect(store.status()).toBe('success');
    // Không flush first sau khi first đã bị hủy.
  });

  it('GET lỗi 503 rồi lần GET tiếp theo vẫn chạy', () => {
    store.search('broken');
    http.expectOne(req =>
      req.url === '/api/tasks' &&
      req.params.get('q') === 'broken'
    ).flush('Lỗi dịch vụ', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    expect(store.status()).toBe('error');
    expect(store.errorMessage())
      .toBe('Không tải được danh sách công việc');

    store.search('retry');
    expect(store.status()).toBe('loading');
    expect(store.errorMessage()).toBeNull();

    http.expectOne(req =>
      req.url === '/api/tasks' &&
      req.params.get('q') === 'retry'
    ).flush([
      { id: 't-9', title: 'Lần sau thành công', done: true }
    ]);

    expect(store.status()).toBe('success');
    expect(store.tasks()[0].id).toBe('t-9');
  });
});
```

Đây là **integration test giữa SignalStore, TasksApi và HttpClient testing backend**, nhưng không có server thực. `first.cancelled===true` xác nhận GET phía client đã unsubscribe; nó **không chứng minh** backend không từng nhận request. Với request ghi dữ liệu, không được suy từ cancellation rằng server chắc chắn rollback.

### 10.2. Khác nhau giữa cancel, error và completion

| Tình huống | Inner GET | State cuối trong store ví dụ |
| --- | --- | --- |
| GET A hoàn thành trước khi có B | A success | `success` với kết quả A, sau B sẽ lại `loading`. |
| GET A đang chờ, sau đó search B | A bị unsubscribe, B active | `loading` cho B cho tới khi B trả. |
| GET B trả thành công | B complete | `success`, tasks được cập nhật. |
| GET B trả lỗi 503 | B error được catch trong inner | `error`, errorMessage được ghi. |
| GET B đã lỗi, sau đó search C | Outer `rxMethod` còn hoạt động | `loading` rồi success/error của C. |
| Injector chứa store bị hủy | Inner active được dọn theo lifetime method/injector | Không có request mới từ instance đã hủy. |

**Phân biệt:** `finalize` chạy khi inner complete, error hoặc unsubscribe; không được sử dụng nó như bằng chứng request đã success. Một trạng thái `success` chỉ nên được cập nhật từ response/ACK hợp lệ.

## 11. Kiểm thử `withHooks` và cleanup subscription

`withHooks` giúp SignalStore thực hiện logic lúc **khởi tạo** hoặc **hủy** instance. Một trường hợp đơn giản là store theo dõi tick từ một service bên ngoài, nhưng không được giữ listener sau khi component sở hữu store biến mất.

### 11.1. Tạo store có hook rõ ràng

```ts
// lifecycle.store.ts
import {
  InjectionToken, inject
} from '@angular/core';
import {
  patchState, signalStore, withHooks,
  withMethods, withState
} from '@ngrx/signals';
import { Observable, Subscription } from 'rxjs';

// Cung cấp từ component/app, không cần network/Timer thật trong test.
export const TICK_SOURCE =
  new InjectionToken<Observable<void>>('TICK_SOURCE');

export const LifecycleStore = signalStore(
  withState({ tickCount: 0 }),

  withMethods(store => ({
    increment(): void {
      patchState(store, state => ({
        tickCount: state.tickCount + 1
      }));
    }
  })),

  withHooks(store => {
    const ticks$ = inject(TICK_SOURCE);
    let subscription: Subscription | undefined;

    return {
      onInit(): void {
        // Hook chỉ đăng ký listener một lần cho instance.
        subscription = ticks$.subscribe(() => store.increment());
      },
      onDestroy(): void {
        // Teardown explicit vì ta đã subscribe thủ công.
        subscription?.unsubscribe();
        subscription = undefined;
      }
    };
  })
);
```

**Tại sao phải unsubscribe?** `ticks$.subscribe(...)` là subscription được tạo **thủ công** trong hook. Nếu source có vòng đời dài (timer, socket, global event), chỉ hủy component mà không cleanup có thể giữ callback và store object trong bộ nhớ, hoặc tiếp tục tác động vào một owner không còn hiển thị.

`onDestroy` thuộc **lifetime của injector sở hữu store**, không phải tự động được gọi mỗi khi component tạm ẩn một đoạn template. Nếu store được cung cấp ở root, destroy của một component sử dụng store **không** hủy root store.

### 11.2. Test hook bằng một Subject điều khiển

```ts
// lifecycle.store.spec.ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';
import {
  LifecycleStore, TICK_SOURCE
} from './lifecycle.store';

@Component({
  standalone: true,
  template: '',
  providers: [LifecycleStore]
})
class LifecycleHostComponent {}

describe('LifecycleStore: withHooks', () => {
  it('onInit nhận tick, onDestroy dừng nhận tick', () => {
    const ticks$ = new Subject<void>();

    TestBed.configureTestingModule({
      imports: [LifecycleHostComponent],
      providers: [
        { provide: TICK_SOURCE, useValue: ticks$.asObservable() }
      ]
    });

    const fixture = TestBed.createComponent(LifecycleHostComponent);
    const store =
      fixture.debugElement.injector.get(LifecycleStore);

    expect(store.tickCount()).toBe(0);
    ticks$.next();
    ticks$.next();
    expect(store.tickCount()).toBe(2);

    fixture.destroy(); // Destroy injector của component/store.
    ticks$.next();

    expect(store.tickCount()).toBe(2);
    ticks$.complete();
  });
});
```

Test không đợi thời gian thật. `Subject` đóng vai trò sự kiện từ ngoài; ta **đếm state trước và sau khi destroy fixture**. Vì component khai báo `providers:[LifecycleStore]`, store thuộc **component injector**, nên `fixture.destroy()` là hành động thích hợp để kích hoạt cleanup.

### 11.3. Test ngược: thiếu cleanup sẽ gây lỗi gì?

Nếu loại bỏ `subscription?.unsubscribe()` ở `onDestroy`, test `ticks$.next()` sau `fixture.destroy()` có thể tiếp tục tăng `tickCount`, cho thấy listener vẫn giữ reference tới store. Với timer/socket dài hạn, đây là một dạng memory leak và logic chạy sai scope.

Tuy nhiên, test không cần biết hook được cài đặt bằng tên field `subscription` hay loại RxJS Subject nào. **Hợp đồng cần bảo vệ là: không có cập nhật từ nguồn ngoài sau khi owner đã bị hủy**.

## 12. Scope DI: root store và component-scoped store khác nhau thế nào?

SignalStore có thể là **singleton theo root injector** hoặc được tạo lại theo component/route injector. Đây là một lựa chọn thiết kế, không chỉ là chỗ đặt provider cho đẹp.

### 12.1. Root-scoped

```ts
import { signalStore, withState } from '@ngrx/signals';

export const AppPreferencesStore = signalStore(
  { providedIn: 'root' },
  withState({
    theme: 'light' as 'light' | 'dark'
  })
);
```

Root-scoped phù hợp với preferences dùng chung cho toàn app; khi một component bị destroy, root store vẫn sống. Vì thế dùng `onDestroy` ở root store để cleanup một listener “theo màn hình” sẽ không chạy khi màn hình đóng. Cần chọn scope đúng hoặc có start/stop theo feature owner.

### 12.2. Component-scoped

```ts
import { Component, inject } from '@angular/core';
import { TasksStore } from './tasks.store';

@Component({
  standalone: true,
  selector: 'app-tasks-panel',
  providers: [TasksStore],
  template: `
    <p>Đã hoàn thành: {{ store.doneCount() }}</p>
    <button (click)="store.search('angular')">Tải dữ liệu</button>
  `
})
export class TasksPanelComponent {
  readonly store = inject(TasksStore);
}
```

Mỗi instance `TasksPanelComponent` nhận **TasksStore riêng** vì provider nằm ở component. Khi component bị hủy, injector đó bị hủy và các cleanup liên quan diễn ra. Nếu sử dụng `TasksStore` ở root cho mọi tab màn hình, query và selection của một tab có thể vô tình ảnh hưởng tab khác; muốn độc lập phải phân scope hoặc key state.

### 12.3. Test hai component có hai state độc lập

```ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { of } from 'rxjs';
import { TasksStore } from './tasks.store';
import { TasksApi } from './tasks-api.service';

@Component({
  standalone: true,
  template: '',
  providers: [TasksStore]
})
class ScopedTasksHostComponent {}

it('hai host có hai TasksStore khác nhau', () => {
  const api = jasmine.createSpyObj<TasksApi>('TasksApi', [
    'search'
  ]);
  api.search.and.returnValue(of([
    { id: 't-1', title: 'Task một', done: false }
  ]));

  TestBed.configureTestingModule({
    imports: [ScopedTasksHostComponent],
    providers: [
      { provide: TasksApi, useValue: api }
    ]
  });

  const first = TestBed.createComponent(ScopedTasksHostComponent);
  const second = TestBed.createComponent(ScopedTasksHostComponent);
  const a = first.debugElement.injector.get(TasksStore);
  const b = second.debugElement.injector.get(TasksStore);

  expect(a).not.toBe(b);
  a.search('one');

  expect(a.tasks()).toHaveSize(1);
  expect(b.tasks()).toEqual([]);
  expect(b.status()).toBe('idle');

  first.destroy();
  second.destroy();
});
```

Hai store cùng inject **một API service giả** nhưng giữ **source state riêng**. Test này phân biệt rõ **dependency dùng chung** với **store instance dùng chung**.

### 12.4. Khi root là lựa chọn đúng

Root-scoped store hữu ích khi state thực sự có owner toàn ứng dụng, ví dụ theme hoặc session preferences. Khi đó:

- Test nên tạo/đóng TestBed giữa các specs để không mang state ngoài ý muốn.
- Không mong một component destroy làm root hook `onDestroy` chạy.
- Mọi consumer phải hiểu dữ liệu là **shared**, và cần session reset theo auth/tenant nếu có dữ liệu nhạy cảm.

Một rule đơn giản: **chọn lifetime nhỏ nhất vẫn đáp ứng nghiệp vụ**. Nếu tác vụ upload phải tiếp tục sau khi người dùng rời một view, component-scoped store có thể không phải owner thích hợp; một service/feature owner dài hơn cùng progress state sẽ hợp lý hơn.

## 13. Reset và destroy không phải cùng một sự kiện

Một lỗi kiến trúc phổ biến: người dùng đang tải danh sách, bấm Reset hoặc logout, state về `idle` nhưng HTTP cũ vẫn đang chạy. Khi GET trả, callback của `rxMethod` có thể **ghi tasks cũ lại** sau reset. Method `reset` đơn thuần gọi `patchState` **không tự dừng** inner HTTP.

### 13.1. Trace lỗi nếu reset chỉ patch state

```text
t0  store.search("nhóm A") → GET A đang chờ
t1  store.reset()          → tasks=[], status=idle
t2  GET A trả              → tasks của A lại xuất hiện
```

Đây không phải lỗi của `computed` hay `patchState`; nó là **thiếu chính sách ownership/cancellation cho một operation**. Để giải quyết, phải coi **reset là một event của chính pipeline đang giữ request**, hoặc quản lý `requestId/generation` và từ chối response cũ.

### 13.2. Mô hình một pipeline xử lý cả search và reset

Một phương án rõ là dùng một `rxMethod` nhận **discriminated union**:

```ts
// cancelable-tasks.store.ts
import { inject } from '@angular/core';
import {
  patchState, signalStore, withMethods, withState
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { EMPTY, catchError, pipe, switchMap, tap } from 'rxjs';
import {
  Task, TasksState, initialTasksState
} from './tasks.models';
import { TasksApi } from './tasks-api.service';

type LoadCommand =
  | { readonly kind: 'search'; readonly query: string }
  | { readonly kind: 'reset' };

export const CancelableTasksStore = signalStore(
  withState<TasksState>(initialTasksState),

  withMethods((store, api = inject(TasksApi)) => {
    const run = rxMethod<LoadCommand>(pipe(
      switchMap(command => {
        if (command.kind === 'reset') {
          // Do cùng đi qua switchMap, inner GET cũ đã bị
          // unsubscribe TRƯỚC khi nhánh này chạy.
          patchState(store, {
            ...initialTasksState,
            tasks: []
          });
          return EMPTY;
        }

        const query = command.query.trim();
        patchState(store, {
          query,
          status: 'loading',
          errorMessage: null
        });

        return api.search(query).pipe(
          tap(tasks => {
            const copied: readonly Task[] =
              tasks.map(task => ({ ...task }));
            patchState(store, state => ({
              tasks: copied,
              selectedId:
                state.selectedId !== null &&
                copied.some(t => t.id === state.selectedId)
                  ? state.selectedId
                  : null,
              status: 'success',
              errorMessage: null
            }));
          }),
          catchError(() => {
            patchState(store, {
              status: 'error',
              errorMessage: 'Không tải được dữ liệu'
            });
            return EMPTY;
          })
        );
      })
    ));

    return {
      search(query: string): void {
        run({ kind: 'search', query });
      },
      reset(): void {
        run({ kind: 'reset' });
      }
    };
  })
);
```

**Phân biệt với `TasksStore` đầu bài:** Đây là **một store thay thế dành riêng cho ví dụ cancellation**, không nên cùng cung cấp cả hai cho một component rồi để chúng thành hai nguồn sự thật. Điểm khác là `search` và `reset` chia sẻ **một outer command stream** đi qua `switchMap`; khi reset đến, nó unsubscribe GET cũ rồi patch state về idle.

### 13.3. Test reset trong lúc GET còn chờ

```ts
// cancelable-tasks.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { CancelableTasksStore } from './cancelable-tasks.store';

it('reset hủy GET đang chờ và không nhận kết quả cũ', () => {
  TestBed.configureTestingModule({
    providers: [
      CancelableTasksStore,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const store = TestBed.inject(CancelableTasksStore);
  const http = TestBed.inject(HttpTestingController);

  store.search('old');
  const oldRequest = http.expectOne(req =>
    req.url === '/api/tasks' &&
    req.params.get('q') === 'old'
  );
  expect(store.status()).toBe('loading');

  store.reset();

  expect(oldRequest.cancelled).toBeTrue();
  expect(store.status()).toBe('idle');
  expect(store.tasks()).toEqual([]);
  expect(store.query()).toBe('');

  store.search('new');
  http.expectOne(req =>
    req.url === '/api/tasks' &&
    req.params.get('q') === 'new'
  ).flush([{ id: 'new', title: 'Kết quả mới', done: true }]);

  expect(store.tasks().map(t => t.id)).toEqual(['new']);
  expect(store.status()).toBe('success');
  http.verify({ ignoreCancelled: true });
});
```

Đây là test cho **tác dụng hủy request khi reset**. Với thao tác PATCH/POST đã gửi, một unsubscribe tương tự **không chứng minh server rollback**; không áp dụng `switchMap` cho mọi command ghi chỉ để reset “dễ” hơn.

### 13.4. Một phương án khác: generation/request key guard

Thay vì hủy HTTP, store có thể lưu `activeRequestId` và `scopeId`; khi reset tăng generation/xóa active ID. Success chỉ được áp dụng nếu `requestId` vẫn khớp. Hướng này có ích khi nhiều nguồn trả dữ liệu, hoặc khi không thể chủ động cancel một nguồn. Tuy nhiên nếu HTTP không cần tiếp tục, **cancellation vẫn tiết kiệm tài nguyên**. Hai cơ chế có thể bổ trợ nhau: cancel ở consumer và guard kết quả tại state boundary.

## 14. Test destroy của store khi HTTP còn đang chạy

Ngoài Reset, injector destroy cũng cần dọn những subscription thuộc lifecycle store. Với `rxMethod` được tạo trong injection context của store, khi owner/component injector bị hủy, những kết nối theo lifecycle của method được cleanup. Có thể xác minh bằng HTTP testing backend.

```ts
// tasks-destroy.spec.ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { TasksStore } from './tasks.store';

@Component({
  standalone: true,
  template: '',
  providers: [TasksStore]
})
class TasksOwnerComponent {}

it('destroy component làm unsubscribe GET do rxMethod sở hữu', () => {
  TestBed.configureTestingModule({
    imports: [TasksOwnerComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const fixture = TestBed.createComponent(TasksOwnerComponent);
  const store = fixture.debugElement.injector.get(TasksStore);
  const http = TestBed.inject(HttpTestingController);

  store.search('still pending');
  const request = http.expectOne(req =>
    req.url === '/api/tasks' &&
    req.params.get('q') === 'still pending'
  );
  expect(request.cancelled).toBeFalse();

  fixture.destroy();

  expect(request.cancelled).toBeTrue();
  http.verify({ ignoreCancelled: true });
});
```

Test này khác mục 11: mục 11 kiểm tra một **subscription tự tạo bằng `subscribe` trong `withHooks`**; mục này kiểm tra **subscription inner HTTP do `rxMethod` sở hữu**. Cả hai cùng thuộc lifecycle store nhưng nguồn ownership khác nhau.

### 14.1. Nếu store được provide ở root thì sao?

Nếu đổi sang `signalStore({ providedIn:'root' }, ...)`, hủy một component sử dụng store **không hủy root injector**. GET có thể tiếp tục chạy, và đó có thể là hành vi đúng nếu store là shared owner. Test teardown phải tạo/destroy **đúng injector thực sự sở hữu store**; không thể dùng `fixture.destroy()` rồi tự động khẳng định request root-scoped đã hủy.

## 15. Dùng `withHooks` để kích hoạt tải lần đầu: kiểm thử không gọi trùng

Một store có thể muốn tự tải khi được khởi tạo. Với NgRx SignalStore, có thể khai báo hook **sau `withMethods`** để gọi method đã được định nghĩa:

```ts
// initial-load.store.ts
import { inject } from '@angular/core';
import {
  signalStore, withHooks, withMethods, withState, patchState
} from '@ngrx/signals';
import { TasksApi } from './tasks-api.service';

export const InitialLoadStore = signalStore(
  withState({ didStart: false }),
  withMethods((store, api = inject(TasksApi)) => ({
    start(): void {
      if (store.didStart()) return;
      patchState(store, { didStart: true });
      // Một ví dụ tối giản: chỉ ghi nhận đã bắt đầu.
      // HTTP thật nên dùng rxMethod với success/error state.
      void api;
    }
  })),
  withHooks({
    onInit(store) {
      store.start();
    }
  })
);
```

Hook `onInit` chạy khi store instance khởi tạo. Ví dụ cố tình chỉ ghi nhận `didStart` để không tạo subscription thủ công không dọn. Với ứng dụng thật, nếu `start()` gọi `rxMethod`, chính pipeline sẽ sở hữu HTTP và cleanup theo injector.

### 15.1. Test hook chạy cho mỗi instance, không phải mỗi lần template render

```ts
import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { InitialLoadStore } from './initial-load.store';
import { TasksApi } from './tasks-api.service';

@Component({
  standalone: true,
  providers: [InitialLoadStore],
  template: ''
})
class InitHostComponent {}

it('mỗi instance chạy onInit và có state riêng', () => {
  const api = jasmine.createSpyObj<TasksApi>('TasksApi', ['search']);
  TestBed.configureTestingModule({
    imports: [InitHostComponent],
    providers: [{ provide: TasksApi, useValue: api }]
  });

  const first = TestBed.createComponent(InitHostComponent);
  const second = TestBed.createComponent(InitHostComponent);
  const a = first.debugElement.injector.get(InitialLoadStore);
  const b = second.debugElement.injector.get(InitialLoadStore);

  expect(a).not.toBe(b);
  expect(a.didStart()).toBeTrue();
  expect(b.didStart()).toBeTrue();
  expect(api.search).not.toHaveBeenCalled(); // Demo chưa tải HTTP.

  first.destroy();
  second.destroy();
});
```

**Không diễn giải sai:** Test chỉ chứng minh `onInit` được thực thi và state của từng instance đã chuyển. `didStart=true` **không phải** một bằng chứng HTTP đã thành công. Nếu cần test một lần tải thật, dùng API spy hoặc `HttpTestingController` và kiểm tra một GET/instance cùng success/error.

## 16. Test validation ở biên HTTP và tính nhất quán của state

Trong `TasksApi` demo, TypeScript generic không xác nhận schema tại runtime. Nếu backend trả:

```json
[
  { "id": "t-1", "title": "Học Signals", "done": "yes" },
  { "id": "t-1", "title": "", "done": false }
]
```

thì input có `done` sai kiểu, ID trùng và title rỗng. Một `computed` đếm `task.done` có thể tính ra sai vì `"yes"` là truthy trong JavaScript. Do đó **kiểm thử method và derived state chỉ có ý nghĩa khi source state giữ được hợp đồng dữ liệu**.

### 16.1. Adapter runtime validation tối giản

```ts
// tasks.parse.ts
import { Task } from './tasks.models';

export function parseTasks(raw: unknown): readonly Task[] {
  if (!Array.isArray(raw)) {
    throw new Error('Task response không phải array');
  }

  const seen = new Set<string>();
  return raw.map((item: unknown): Task => {
    if (
      item === null ||
      typeof item !== 'object' ||
      Array.isArray(item)
    ) {
      throw new Error('Task không phải object');
    }
    const obj = item as Record<string, unknown>;
    if (
      typeof obj['id'] !== 'string' ||
      obj['id'].trim() === '' ||
      seen.has(obj['id']) ||
      typeof obj['title'] !== 'string' ||
      obj['title'].trim() === '' ||
      typeof obj['done'] !== 'boolean'
    ) {
      throw new Error('Task DTO không hợp lệ hoặc ID trùng');
    }
    seen.add(obj['id']);
    return {
      id: obj['id'],
      title: obj['title'],
      done: obj['done']
    };
  });
}
```

Hàm này chỉ **parse plain JSON DTO** với ba field cơ bản; production có thể cần kiểm tra giới hạn độ dài, định dạng ID, scope user/tenant và xử lý lỗi chi tiết. Không đưa raw error stack/headers/token vào SignalStore chỉ để hiển thị thông báo.

### 16.2. Adapter được đặt ở đâu?

Trong một ứng dụng thực, cách dễ bảo trì là:

```ts
// Fragment trong TasksApi.search(query):
return this.http.get<unknown>('/api/tasks', {
  params: { q: query }
}).pipe(
  map(raw => parseTasks(raw))
);
```

Đây là **fragment**, cần import `map` từ `rxjs`, `parseTasks` từ file parser và đặt trong method `search` của `TasksApi`. Khi parser ném lỗi, inner HTTP Observable phát error; `catchError` trong `TasksStore.search` chuyển nó thành trạng thái error thay vì ghi dữ liệu không hợp lệ.

### 16.3. Test adapter riêng và test integration

```ts
import { parseTasks } from './tasks.parse';

describe('parseTasks', () => {
  it('nhận dữ liệu hợp lệ', () => {
    expect(parseTasks([
      { id: 't-1', title: 'Học', done: false }
    ])).toEqual([
      { id: 't-1', title: 'Học', done: false }
    ]);
  });

  it('từ chối done không phải boolean', () => {
    expect(() => parseTasks([
      { id: 't-1', title: 'Học', done: 'yes' }
    ])).toThrow();
  });

  it('từ chối ID trùng và title rỗng', () => {
    expect(() => parseTasks([
      { id: 't-1', title: 'A', done: false },
      { id: 't-1', title: 'B', done: true }
    ])).toThrow();
    expect(() => parseTasks([
      { id: 't-1', title: '', done: false }
    ])).toThrow();
  });
});
```

Trong integration test, mock HTTP response có DTO sai; kỳ vọng store `status()==='error'` và **không thay danh sách canonical cũ bằng DTO lỗi**. Đó là hợp đồng cần bảo vệ cho mọi thứ được tính bởi `withComputed`.

## 17. Kiểm thử race và vòng đời: trace theo từng bước

Thực tế người dùng có thể thao tác nhanh hơn mạng:

```text
t0  Store idle
t1  search("ang")                 → loading, GET A
t2  search("angular")             → hủy A, loading, GET B
t3  GET B trả danh sách [t-1,t-2] → success, 2 task
t4  choose(t-2)                   → selectedTask=t-2
t5  toggleDone(t-2)               → doneCount tăng
t6  setShowDoneOnly(true)         → visibleTasks lọc theo done
t7  search("ngrx")                → GET C đang chờ
t8  reset                         → state idle (demo gốc)
t9  GET C trả                     → C ghi lại dữ liệu (vấn đề)
```

Phần t1–t6 được các method/computed/HTTP tests xử lý. Phần t7–t9 chỉ an toàn với **thiết kế reset có cancellation** hoặc request-generation guard như mục 13.

### 17.1. Những assertion cần viết sau từng bước

| Bước | Cần kiểm tra | Không nên chỉ kiểm tra |
| --- | --- | --- |
| t1 | `status=loading`, query A, đúng GET A | “Có gọi search A”. |
| t2 | A bị hủy, B được tạo, error cũ được clear | “Có GET B”. |
| t3 | tasks B, count B, status success | “HTTP B trả 200”. |
| t4 | selectedId trỏ task hiện có, selectedTask đúng | “Method choose được gọi”. |
| t5 | Không mutate task cũ; doneCount cập nhật | “Array có cùng số lượng phần tử”. |
| t6 | visibleTasks thay, tasks nguồn không đổi | “Filter button click được”. |
| t7 | GET C đang chờ | “Có progress indicator”. |
| t8 | GET C bị cancel **nếu reset có nghĩa cancel** | “tasks=[] tại một thời điểm”. |
| t9 | Dữ liệu cũ không quay lại | “Sau reset chỉ thấy empty trước khi flush”. |

Test chuỗi giúp phát hiện **các chuyển đổi tương tác**: một thao tác riêng lẻ đúng nhưng quy trình kết hợp lại sai. Đây là khác biệt giữa test “method unit” và test “hợp đồng lifecycle của một màn hình”.

### 17.2. Invariant checker thuần cho source state

Với state object snapshot, có thể viết:

```ts
// tasks.invariants.ts
import { TasksState } from './tasks.models';

export function taskInvariantErrors(
  state: TasksState
): readonly string[] {
  const errors: string[] = [];
  const ids = state.tasks.map(task => task.id);

  if (new Set(ids).size !== ids.length) {
    errors.push('I1: Task IDs trùng');
  }
  if (state.tasks.some(task =>
    typeof task.id !== 'string' ||
    task.id.trim() === '' ||
    task.title.trim() === '' ||
    typeof task.done !== 'boolean'
  )) {
    errors.push('I1: Task data không hợp lệ');
  }
  if (
    state.selectedId !== null &&
    !state.tasks.some(task => task.id === state.selectedId)
  ) {
    errors.push('I2: selectedId không tồn tại');
  }
  if (
    state.status === 'idle' &&
    state.errorMessage !== null
  ) {
    errors.push('I5: idle không được giữ error cũ');
  }
  return errors;
}
```

Hàm giả định input đã đúng shape `TasksState`; nếu nhận JSON tùy ý, **parse/schema validation phải chạy trước**. Invariant checker không thay thế unit test computed hoặc kiểm tra subscription; nó chỉ nhìn được snapshot dữ liệu.

### 17.3. Dùng checker trên mỗi bước method

```ts
import { taskInvariantErrors } from './tasks.invariants';
import { TasksStore } from './tasks.store';
import { TasksState } from './tasks.models';

function snapshot(
  store: InstanceType<typeof TasksStore>
): TasksState {
  return {
    tasks: store.tasks(),
    selectedId: store.selectedId(),
    showDoneOnly: store.showDoneOnly(),
    query: store.query(),
    status: store.status(),
    errorMessage: store.errorMessage()
  };
}

// Fragment trong Jasmine spec:
store.search('tasks');
expect(taskInvariantErrors(snapshot(store))).toEqual([]);
store.choose('t-2');
expect(taskInvariantErrors(snapshot(store))).toEqual([]);
store.toggleDone('t-2');
expect(taskInvariantErrors(snapshot(store))).toEqual([]);
store.setShowDoneOnly(true);
expect(taskInvariantErrors(snapshot(store))).toEqual([]);
```

Các ví dụ gọi `store` trong một TestBed đã khởi tạo (mục 6). Bằng cách kiểm tra **sau từng method**, bạn tránh trường hợp một state sai ở giữa nhưng `reset` cuối chuỗi lại che mất lỗi.

## 18. Khi nào cần fake clock hoặc virtual time?

Không phải mọi kiểm thử RxJS cần `fakeAsync` hoặc marble testing. Hãy chọn công cụ theo thứ cần kiểm soát:

| Công cụ | Dùng khi | Tránh lạm dụng |
| --- | --- | --- |
| Jasmine + đọc Signals | Method đồng bộ, computed, invariant | Không bắt HTTP/cancellation bằng thời gian thật. |
| `Subject` | Muốn điều khiển `next/error/complete` của Observable | Không khẳng định request URL/method thật. |
| `HttpTestingController` | Muốn kiểm tra request HTTP, cancel, response/error | Không dùng làm mock backend concurrency nhiều tab. |
| RxJS `TestScheduler` | Cần chứng minh toán tử theo timeline, `debounceTime/delay` | Không thay thế DI/injector teardown test. |
| `fakeAsync/tick` | Angular test với timer/scheduler hỗ trợ zone fakeAsync | Không giả định mọi async source đều được tick điều khiển. |
| Component fixture | Scope provider, hooks, template, destroy | Không cần dựng UI cho phép cộng doneCount thuần. |
| API/contract/e2e | Auth, ACK, server conflict, nhiều thiết bị | Không thay thế unit test logic dễ tái hiện. |

### 18.1. `debounceTime` cần test thời gian, nhưng bài này chưa debounce

Nếu thêm `debounceTime(250)` trước `switchMap`:

```ts
// Fragment: pipeline này cần thời gian ảo trong test.
rxMethod<string>(pipe(
  debounceTime(250),
  switchMap(query => api.search(query))
))
```

trong khoảng 250 ms khi người dùng vừa nhập query mới, **GET cũ có thể vẫn đang chạy** nếu stream mới chưa phát qua debounce. Tùy UX, có thể cần cancel request theo input mới **trước debounce** hoặc chỉ hiển thị result khớp draft query hiện hành. Không tự suy rằng “có `switchMap`” là đã hủy GET ngay lúc người dùng gõ.

### 18.2. Ví dụ TestScheduler cho operator độc lập

```ts
// search.operator.spec.ts — test RxJS, không phụ thuộc DI.
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

it('switchMap bỏ response của query cũ', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const queries$ = hot('-a-b------|', {
      a: 'a', b: 'b'
    });
    const get$ = (q: string) =>
      cold('---x|', { x: q });
    const result$ = queries$.pipe(switchMap(get$));

    expectObservable(result$).toBe(
      '------b---|',
      { b: 'b' }
    );
  });
});
```

Đây là kiểm thử **semantics RxJS `switchMap`**, không phải test end-to-end của SignalStore. Trong bài này, test `HttpTestingController` thực tế hơn để chứng minh lifecycle HTTP của `rxMethod`, còn marble test hữu ích khi bạn thêm debounce/throttle/delay hoặc cần đánh giá race phức tạp.

## 19. Những lỗi thường gặp khi kiểm thử SignalStore

| Triệu chứng | Nguyên nhân | Cách kiểm tra/sửa |
| --- | --- | --- |
| Test lỗi `inject() must be called from an injection context`. | Gọi logic dùng `inject` ngoài DI/TestBed. | `TestBed.configureTestingModule` và `TestBed.inject(TasksStore)`. |
| Hai test dùng chung state ngoài ý muốn. | Store root-scoped và injector/test chưa reset hợp lý. | Khởi tạo TestBed mỗi spec, không dùng singleton xuyên test. |
| Component A thay filter làm component B đổi theo. | Cả hai inject root store, cần scope riêng. | `providers:[TasksStore]` ở component hoặc partition state theo key. |
| Method cập nhật xong nhưng `doneCount` sai. | Lưu thêm writable count hoặc mutate object không qua signal update. | `withComputed` từ `tasks()`, `patchState` immutable. |
| `visibleTasks` không đổi sau load mới. | Snapshot `store.tasks()` bị chụp ngoài `computed`. | Đọc signal bên trong callback computed. |
| Test fail vì đếm số lần recompute. | Khóa test vào implementation chi tiết của memoization. | Assert output và dependency behavior, hạn chế spy count. |
| Chọn task đã xóa nhưng `selectedTask` vẫn hiện cũ. | `selectedId` không được reconcile khi danh sách thay. | Clear selection trong cùng update load success. |
| Test chỉ thấy success, không thấy loading. | Mock `of(...)` phát đồng bộ. | Dùng `Subject` hoặc HTTP request chưa flush. |
| Search B trả trước A nhưng A ghi đè. | `mergeMap` hoặc subscribe riêng, thiếu latest-only. | `rxMethod` với `switchMap`, test cancellation. |
| Sau GET lỗi, search tiếp không chạy. | CatchError ở outer khiến pipeline kết thúc. | CatchError trong inner, trả `EMPTY`. |
| Bấm Reset xong dữ liệu cũ xuất hiện lại. | `reset` patch state nhưng không hủy active GET. | Pipeline command union hoặc requestId guard. |
| Rời component nhưng timer vẫn tăng store. | Subscribe thủ công trong hook thiếu cleanup. | `withHooks.onDestroy` unsubscribe, fixture destroy test. |
| Hủy view nhưng root store vẫn đang chạy. | Store thực sự được provide ở root. | Chọn owner/scope đúng, không kỳ vọng view destroy hủy root. |
| `HttpTestingController.verify` báo request chưa xử lý. | Test chưa flush/hủy/match đủ HTTP. | Match request, flush/error hoặc kiểm tra cancel, verify cuối. |
| `HttpTestingController.flush` trên request đã hủy thất bại. | GET cũ đã bị `switchMap` unsubscribe. | Assert `cancelled`, không flush request canceled. |
| DTO có `done:'yes'` làm count sai. | TypeScript generic không validate JSON. | Parse adapter runtime, test input invalid. |
| Unit test qua nhưng request sai URL. | Chỉ mock service, không test HttpClient. | Integration test với HTTP testing backend. |
| App hiển thị “đã lưu” ngay sau local toggle. | Đồng nhất state cục bộ với server ACK. | Chỉ báo đã lưu sau mutation result thật. |
| PATCH bị hủy khi user gõ query mới. | Dùng chung `switchMap` cho GET và command ghi. | Tách owner và concurrency policy theo action semantics. |
| Memory leak chỉ xảy ra sau nhiều lần chuyển route. | Hook/timer/store không teardown theo đúng injector. | Destroy test và đo subscriptions trong feature lifecycle. |
| NgRx Store/SignalStore cùng giữ một danh sách writable. | Tạo hai nguồn sự thật, đồng bộ qua effect. | Chọn một owner; phía còn lại chỉ là view adapter. |

### 19.1. Anti-pattern: test mock luôn trả đúng giá trị cần assert

```ts
// Test này KHÔNG chứng minh code thật hoạt động:
const fakeStore = {
  doneCount: () => 2,
  toggleDone: () => undefined
};
expect(fakeStore.doneCount()).toBe(2);
```

Nó chỉ kiểm tra object giả. Một test có giá trị hơn là **tạo TasksStore thật trong TestBed**, mock đúng **dependency ở ranh giới API**, gọi `toggleDone` thật và đọc `doneCount` thật.

### 19.2. Anti-pattern: chỉ assert method được gọi

```ts
// Chỉ spy vào method không đủ:
spyOn(store, 'toggleDone');
store.toggleDone('t-2');
expect(store.toggleDone).toHaveBeenCalled();
```

Spy mặc định có thể **chặn implementation thật** tùy cách cấu hình. Hãy kiểm tra **state trước/sau**; nếu cần spy, dùng `and.callThrough()` và vẫn assert invariant. Đừng test một lời gọi thành công mà bỏ qua side effect đúng của method.

### 19.3. Anti-pattern: test hủy bằng cách xóa biến

```ts
// KHÔNG ĐỦ:
let storeRef = TestBed.inject(TasksStore);
storeRef = null as never;
// Không chứng minh injector bị destroy hoặc subscription đã dọn!
```

Garbage collection hay gán `null` cho reference JavaScript **không phải** thao tác hủy Angular injector. Muốn test `onDestroy` và cleanup của `rxMethod`, hãy destroy **component fixture hoặc injector đang sở hữu instance**.

## 20. Ma trận kiểm thử tối thiểu cho một SignalStore thực tế

| Nhóm | Trường hợp | Test gợi ý |
| --- | --- | --- |
| Initialization | Source state có giá trị mặc định hợp lệ | `TestBed.inject` → đọc signals. |
| Method success | `toggleDone` thay đúng task | So content, reference identity. |
| Method invalid | `choose('missing')` no-op | Assert selection vẫn đúng. |
| Method sequence | Chọn → toggle → filter → reload | Assert sau từng bước. |
| Derived count | `doneCount` thay khi source thay | Đọc computed sau nhiều transition. |
| Derived filter | `visibleTasks` không mutate source | Snapshot và identity của source array. |
| Derived selection | Task được chọn biến mất sau search mới | `selectedTask()===null`. |
| Async loading | Input search, request chưa complete | `status='loading'`. |
| Async success | HTTP trả hai tasks | `status='success'` và count đúng. |
| Async failure | HTTP 503 | `errorMessage` rõ, dữ liệu cũ theo policy. |
| Async recovery | Search tiếp sau lỗi | Request mới được tạo. |
| Latest-only | Search A → B khi A chưa xong | A canceled; B quyết định view. |
| Reset semantics | Reset khi GET đang chờ | Dùng CancelableTasksStore, A canceled. |
| API validation | DTO trùng ID, done sai kiểu | Reject, không ghi state sai. |
| Lifecycle init | Injector tạo store | Hook đăng ký một lần. |
| Lifecycle destroy | Destroy fixture | Subscription thủ công/HTTP được cleanup. |
| Scope | Hai components cùng provider | Hai instance độc lập. |
| Root sharing | Shared preferences | Cùng root instance; không kỳ vọng destroy view. |
| Domain/server | POST/PATCH ACK, revision, auth | Contract tests riêng, không chỉ test SignalStore. |

### 20.1. Thứ tự ưu tiên khi thời gian test có hạn

Nên ưu tiên:

1. **Hợp đồng business method và computed** qua pure TestBed tests.
2. **Error/cancellation** của `rxMethod` vì lỗi chỉ xuất hiện khi request đến lệch thứ tự.
3. **Teardown/ownership** nếu store có timers, subscription hoặc component-scoped HTTP.
4. **DTO validation** nếu dữ liệu từ bên ngoài.
5. **Integration HTTP** ở nơi quan trọng, không cần lặp lại mọi trường hợp đơn giản của method.

Mục tiêu là phủ những **ranh giới có thể sai**, không chỉ làm số test thật nhiều. Một test “search B cancel A” có giá trị hơn mười test chỉ kiểm tra cùng một happy path `of(tasks)`.

## 21. Bài tập thực hành

Các bài tập dưới đây dựa trên `TasksStore`, `CancelableTasksStore` và `LifecycleStore` đã định nghĩa trong bài. Hãy tự viết assertions trước rồi mới mở phần đáp án ở mục 22.

### Bài 1 — Khởi tạo SignalStore đúng injection context

Tạo một Jasmine test dùng `TestBed`, cung cấp `TasksStore` và mock `TasksApi`. Kiểm tra `status='idle'`, `doneCount=0`, `selectedTask=null`. Giải thích tại sao `new TasksStore()` hoặc một object giả không phải lựa chọn phù hợp khi store dùng `inject` và `rxMethod`.

### Bài 2 — Method chọn ID không hợp lệ

Sau khi API trả task t-1 và t-2, gọi `choose('t-2')`, `choose('not-exist')` rồi `choose(null)`. Ghi expected `selectedId` và `selectedTask` sau mỗi lệnh. Invariant nào được giữ?

### Bài 3 — Toggle bất biến

Store có task A(done=false) và B(done=true). Sau `toggleDone(A)`, hãy assert:

- A mới có `done=true`.
- A cũ không đổi.
- Array `tasks` có tham chiếu mới.
- Object B giữ tham chiếu cũ.
- `doneCount` tăng chính xác một.

### Bài 4 — Derived count không cần writable source

Một đồng nghiệp thêm field `doneCount` vào `withState` và cập nhật nó trong `toggleDone`, nhưng quên cập nhật ở `search`. Hãy mô tả bug sau một response mới và viết lại bằng `withComputed`.

### Bài 5 — Computed đọc snapshot cũ

Đồng nghiệp viết:

```ts
const tasksOnce = store.tasks();
const doneOnly = computed(() =>
  tasksOnce.filter(t => t.done)
);
```

Vì sao `doneOnly` có thể stale sau HTTP search success? Viết callback đúng để computed theo dõi source signal.

### Bài 6 — Filter không mutate state

Với tasks t-1(done), t-2(todo), t-3(done), gọi `setShowDoneOnly(true)`. Hãy viết test đọc `visibleTasks` chỉ còn t-1/t-3, trong khi `tasks` vẫn đủ ba phần tử và không bị `sort/splice`.

### Bài 7 — Selection và reload

Ban đầu selectedId=t-2. GET tiếp theo chỉ chứa t-1. Nếu method search success thay `tasks` mà không cập nhật `selectedId`, điều gì sai? Hãy viết logic cập nhật atomically và test `selectedTask()===null`.

### Bài 8 — Loading có thể biến mất trong test

Tại sao dùng `api.search.and.returnValue(of(tasks))` rồi assert ngay `status==='loading'` thường thất bại? Hãy dùng `Subject` để kiểm tra `idle → loading → success` ở ba thời điểm riêng.

### Bài 9 — Lỗi HTTP và phục hồi outer `rxMethod`

Tạo hai sources: GET A phát error, GET B phát danh sách hợp lệ. Cấu trúc `catchError` nên đặt ở đâu? Hãy assert sau failure A, `store.search('b')` vẫn tạo request B và có thể success.

### Bài 10 — Hủy request A khi B đến

Với `HttpTestingController`, gọi `search('a')` rồi `search('ab')` trước khi flush request đầu. Kiểm tra `first.cancelled===true`, flush request B và assert state chỉ chứa B. Vì sao không flush request đã cancel?

### Bài 11 — Reset khi GET đang chờ

Người dùng gọi `search('user A')`, sau đó `reset()`, nhưng GET A trả sau reset và ghi dữ liệu lại. `patchState` có tự hủy subscription không? Hãy đưa reset vào cùng `rxMethod` command stream qua `switchMap`, hoặc dùng request-generation guard.

### Bài 12 — Test `withHooks.onDestroy`

Tạo `Subject<void>` và cấp nó cho `TICK_SOURCE`. Tạo component có `providers:[LifecycleStore]`, phát hai tick, destroy fixture, phát tick tiếp. Expected `tickCount` sau mỗi giai đoạn là gì? Điều gì xảy ra nếu bỏ unsubscribe trong `onDestroy`?

### Bài 13 — Root vs component scope

Hai component độc lập cùng mở bảng task. Nếu store được `providedIn:'root'` thì hai bảng có cùng selection không? Nếu cả hai khai báo `providers:[TasksStore]`, điều gì thay đổi? Hãy viết test so sánh identity và state từng instance.

### Bài 14 — Test destroy một HTTP đang chờ

Một component-scoped `TasksStore` đang search. Dùng `HttpTestingController` bắt request, gọi `fixture.destroy()` rồi assert `cancelled`. Vì sao gán `store = null` không chứng minh cleanup?

### Bài 15 — `rxMethod` không phải Promise

Một caller viết:

```ts
const tasks = await store.search('ngrx');
console.log(tasks.length);
```

Vì sao đây không phải hợp đồng của `rxMethod` trong bài? Nếu UI muốn thông báo đang tải/thành công/lỗi, nên dựa vào gì? Nếu cần imperative result để tích hợp API khác, cần thiết kế thêm gì?

### Bài 16 — Parse JSON trước khi đưa vào Store

Server trả:

```json
[
  { "id": "t-1", "title": "A", "done": "yes" },
  { "id": "t-1", "title": "B", "done": true }
]
```

Hãy chỉ ra những điều sai với `Task`. Viết unit test `parseTasks` từ chối response này. Vì sao chỉ khai báo `http.get<Task[]>` không đủ?

### Bài 17 — Cần marble test khi có debounce

Một pipeline thêm `debounceTime(250)` trước `switchMap`. Người dùng nhập query A, một GET A đang chạy; sau đó nhập query B nhưng mới qua 100 ms. GET A có nhất thiết đã bị hủy chưa? Bạn kiểm thử bằng công cụ nào?

### Bài 18 — Tách command ghi khỏi GET latest-only

Một feature dùng `rxMethod` để PATCH profile và đang dùng `switchMap` vì copy từ search method. Hai lần Save liên tiếp có thể xảy ra chuyện gì? Có thể kết luận server đã rollback PATCH đầu không? Đề xuất một policy thay thế.

### Bài 19 — Invariant sau chuỗi method

Tạo state gồm ba task, chọn t-2, toggle t-2, filter done-only, reload một danh sách không có t-2, rồi reset. Hãy kiểm tra `selectedId`, `doneCount`, `visibleTasks` và source `tasks` sau **mỗi** method, không chỉ cuối chuỗi.

### Bài 20 — Tự thiết kế ma trận test

Một component-scoped SignalStore có form draft, computed `canSubmit`, một `rxMethod` load HTTP và một timer trong `withHooks`. Hãy đề xuất ít nhất tám test, phân chúng thành **method**, **derived**, **async**, **lifecycle** và **integration**, nêu mỗi test bảo vệ một lỗi gì.

## 22. Hướng dẫn đáp án và cách tự đối chiếu

<details>
<summary>Xem gợi ý đáp án cho 20 bài tập</summary>

**Bài 1.** `TestBed.configureTestingModule({providers:[TasksStore,{provide:TasksApi,useValue:apiSpy}]})`, sau đó `store=TestBed.inject(TasksStore)`. Ban đầu `status()=='idle'`, `doneCount()==0`, `selectedTask()==null`. DI context cần cho `inject(TasksApi)` và các features của SignalStore; một object giả chỉ test object giả.

**Bài 2.** Sau `choose('t-2')`, selectedId=t-2 và selectedTask là task t-2. Sau `choose('not-exist')`, state giữ nguyên. Sau `choose(null)`, selectedId=null/selectedTask=null. Invariant I2 yêu cầu selection luôn null hoặc trỏ ID hiện có.

**Bài 3.** Trước toggle giữ references `beforeArray`, `oldA` và `oldB`. Sau toggle: `store.tasks()!==beforeArray`, `store.tasks()[0]!==oldA`, `oldA.done===false`, `store.tasks()[1]===oldB`, count tăng từ 1 lên 2. Không mutate source task.

**Bài 4.** Writable `doneCount` có thể giữ con số cũ sau HTTP load thay toàn bộ tasks. Dùng `doneCount: computed(() => store.tasks().filter(t=>t.done).length)`; mỗi lần đọc sau source update, giá trị được suy ra từ state hiện hành.

**Bài 5.** `tasksOnce` chỉ là snapshot array tại thời điểm tạo computed, nên callback không đọc `store.tasks()` và không theo dõi lần cập nhật HTTP mới. Sửa thành `computed(() => store.tasks().filter(t=>t.done))`.

**Bài 6.** `visibleTasks().map(t=>t.id)` bằng `['t-1','t-3']`; `tasks().length===3`, `JSON.stringify(tasks())` bằng snapshot trước. Không gọi `sort/splice` trực tiếp trên source array.

**Bài 7.** Sau reload, selectedId=t-2 trở thành ID mồ côi. Trong cùng `patchState(store,state=>({...}))`, set `tasks:newTasks` và `selectedId:state.selectedId && newTasks.some(t=>t.id===state.selectedId) ? state.selectedId : null`. Assert `selectedId()===null` và `selectedTask()===null`.

**Bài 8.** `of(tasks)` phát value đồng bộ, nên ngay sau `store.search` có thể đã là `success`. Dùng `response$=new Subject<Task[]>()`, mock `api.search` trả `response$.asObservable()`; assert idle trước lệnh, loading sau lệnh trước `next`, success sau `next/complete`.

**Bài 9.** Đặt `catchError` **bên trong** `api.search(query).pipe(...)` được tạo từ `switchMap`; khi A lỗi, patch error state và trả `EMPTY`. Lần `store.search('b')` tạo inner mới, patch loading/clear error, rồi success khi B phát response.

**Bài 10.** Bắt first bằng `http.expectOne`, gọi search B, assert `first.cancelled`; bắt second, flush B, kiểm tra `tasks()` chỉ có kết quả B. Request A đã unsubscribe nên không flush nó; nếu cần kiểm tra kết quả muộn từ nguồn khác, thêm request ID guard.

**Bài 11.** `patchState` không tự hủy HTTP. Có thể dùng `rxMethod<LoadCommand>(pipe(switchMap(cmd=>cmd.kind==='reset' ? (patchState(...),EMPTY) : api.search(...))))` hoặc lưu generation/token và chỉ chấp nhận response khớp. Test phải giữ GET đang chờ lúc reset.

**Bài 12.** Từ 0, sau hai ticks =2. Sau `fixture.destroy()` và tick thêm, vẫn =2. Nếu hook không unsubscribe, listener có thể tiếp tục nhận tick và tăng count, gây leak. Test phải destroy injector owner.

**Bài 13.** Root-scoped store dùng chung nếu cùng root injector; hai màn hình có thể chia sẻ selection/query. Với provider component-scoped, `a!==b` và thay state a không làm b đổi. Test tạo hai fixture và dùng `fixture.debugElement.injector.get(TasksStore)`.

**Bài 14.** Bắt GET chưa flush, `fixture.destroy()` kích hoạt destroy của component injector; `rxMethod` dọn inner, `TestRequest.cancelled===true`. Gán biến bằng null không hủy Angular injector hay các subscriptions do injector sở hữu.

**Bài 15.** `rxMethod` trong bài là phương thức nhận input và cập nhật store qua stream, không trả Promise<Task[]> cho `await`. UI đọc `status()`, `errorMessage()` và `tasks()`; nếu caller cần result imperatively, tạo API service/command result riêng với contract, lifecycle và cancellation rõ.

**Bài 16.** `done:'yes'` sai boolean; ID `t-1` bị trùng. `parseTasks(raw)` phải ném lỗi; test `expect(()=>parseTasks(raw)).toThrow()`. `HttpClient.get<T>` không runtime validate JSON.

**Bài 17.** Chưa chắc. Nếu `debounceTime` giữ query B trong khoảng chờ, `switchMap` chưa nhận B nên GET A vẫn có thể active. Dùng `TestScheduler` hoặc fake clock để test thời điểm B được phát; bổ sung cancellation trigger ngay khi raw input đổi hoặc guard UI nếu UX yêu cầu.

**Bài 18.** `switchMap` unsubscribe PATCH đầu khi lệnh sau đến; server có thể đã nhận hoặc commit PATCH đầu. Nếu cả hai Save phải được thực hiện, cân nhắc `concatMap`/queue theo entity, ACK, revision/If-Match và idempotency. Không giả định cancel client tương đương rollback backend.

**Bài 19.** Sau chọn t-2, selectedTask=t-2. Sau toggle, doneCount tăng; filter on chỉ hiện done tasks, source tasks không mất. Sau reload không còn t-2, selectedId/selectedTask=null và count phản ánh list mới. Sau reset, tasks=[], status idle, count 0, filter false, selected null. Kiểm tra invariant **sau mỗi bước**.

**Bài 20.** Ví dụ tám test: (1) method submit từ chối form invalid, (2) method reset form đúng, (3) computed canSubmit cập nhật khi form thay, (4) computed không làm side effect, (5) load HTTP success, (6) HTTP failure rồi recovery, (7) latest-only hủy GET cũ, (8) onDestroy dọn timer; thêm (9) component scope độc lập, (10) destroy HTTP pending, (11) DTO invalid, (12) user/logout reset. Mỗi test nên dùng mock/cấp độ đúng trách nhiệm.

</details>

## 23. Checklist khi review và test NgRx SignalStore

1. **Owner:** Store được provide ở root, route hay component? `onDestroy` sẽ chạy khi injector nào bị hủy?
2. **Nguồn state:** `withState` chỉ giữ dữ liệu cần ghi? Các field có thể tính như count/selection view đã nằm trong `withComputed` chưa?
3. **Method contract:** Với ID hợp lệ/không hợp lệ, trùng, no-op và reset, behavior đã có test chưa?
4. **Immutability:** Mỗi update array/object có tạo bản sao đúng cấp và không mutate reference cũ không?
5. **Computed:** Callback đọc signals bên trong, không chụp snapshot ngoài? Test nhiều bước transition, không chỉ initial value?
6. **Async state:** Loading, success, error và clear error được kiểm tra ở những thời điểm khác nhau chưa?
7. **Cancellation:** `switchMap` được dùng đúng cho GET latest-only? Request cũ có bị hủy khi input mới tới; reset/logout có chính sách riêng không?
8. **Error isolation:** `catchError` nằm trong inner, outer `rxMethod` có tiếp tục nhận lời gọi sau lỗi không?
9. **Resource cleanup:** Subscription thủ công trong `withHooks` có `unsubscribe` trong `onDestroy`? Test destroy fixture đã chứng minh chưa?
10. **HTTP ownership:** Store component-scoped hay root-scoped? Request có được phép tiếp tục sau khi view đóng không?
11. **DTO:** API data đã validate runtime, có ID unique và field đúng kiểu? Test không tin TypeScript generic như schema checker?
12. **Integration:** `HttpTestingController` xác nhận URL/params, cancellation, 503 và request count; `verify()` đã sạch chưa?
13. **Scope isolation:** Hai component instances có share state theo đúng yêu cầu không? Login/logout có reset dữ liệu không?
14. **Tác vụ ghi:** Local toggle có bị hiểu nhầm là server ACK? PATCH/POST có concurrency, idempotency và xử lý conflict phù hợp không?
15. **Chất lượng test:** Có test chuỗi action và invariant qua các bước, hay chỉ test kết quả cuối sau reset?
16. **Không trùng nguồn sự thật:** Có đang lưu cùng list trong SignalStore, Component Signal, NgRx Store và BehaviorSubject rồi đồng bộ qua effects không?

## 24. Tổng kết

**Kiểm thử method, giá trị dẫn xuất và vòng đời store** yêu cầu xác định rõ từng loại hợp đồng. `withMethods` phải cập nhật đúng source state, xử lý input biên và không mutate dữ liệu cũ. `withComputed` phải phản ánh **state hiện hành** mà không tạo writable nguồn thứ hai. `rxMethod` phải giữ đúng thứ tự/cancellation/error isolation của RxJS, trong khi `withHooks` và Angular DI quyết định **resource sống tới khi nào**.

Với NgRx SignalStore trong Angular, dùng **Jasmine/TestBed** cho method và computed, **`Subject`/`HttpTestingController`** cho các thời điểm và HTTP race, cùng **component fixture destroy** cho teardown thực sự. Thiết kế rõ khác biệt giữa **reset state**, **hủy request**, **destroy injector** và **server ACK**. Khi kết hợp các test này với API validation và invariant theo chuỗi method, ứng dụng vừa phản hồi nhanh nhờ Signals, vừa tránh state stale, hủy nhầm tác vụ hoặc rò rỉ subscription.
