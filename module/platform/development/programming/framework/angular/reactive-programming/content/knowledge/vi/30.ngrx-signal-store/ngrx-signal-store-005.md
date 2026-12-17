# Quản lý cập nhật một phần theo nguyên tắc bất biến

Một trong những điểm thuận tiện nhất của **NgRx SignalStore** là khả năng thay đổi một phần state bằng `patchState`. Khi một bảng công việc chỉ đổi bộ lọc, ta không cần khai báo lại danh sách nhiệm vụ, trạng thái tải dữ liệu hay lựa chọn hiện tại. Nhưng sự thuận tiện này dễ dẫn tới hiểu nhầm: **“Patch một phần” không có nghĩa “deep merge mọi thuộc tính lồng nhau”**, và việc SignalStore hỗ trợ Signals **không cho phép mutate object/array tại chỗ** rồi mong toàn bộ view và `computed` luôn cập nhật đúng.

Giả sử một store chứa:

~~~ts
{
  tasks: [...],
  filter: { term: '', showDone: false },
  selectedIds: [],
  load: { kind: 'idle' }
}
~~~

Ta muốn thay `filter.term`. Một patch đúng cần **tạo object `filter` mới, giữ các field không đổi**, đồng thời giữ nguyên reference của `tasks` và `selectedIds`. Nếu sửa `filter.term` bằng mutation, dependency tracking có thể không nhận ra thay đổi. Nếu patch `filter` chỉ chứa `term` mà không giữ `showDone`, ta có thể đánh mất thông tin.

Bài học thuộc chương **NgRx SignalStore** trong module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS, NgRx, kết hợp state đồng bộ/bất đồng bộ, kiểm soát subscription, hủy request lỗi thời và kiểm thử state transitions. Trọng tâm là cách **cập nhật một phần nhưng vẫn bất biến** trong `signalStore` với `withState`, `withMethods`, `withComputed` và `patchState`, không phải lặp lại toàn bộ khái niệm state management của NgRx Store.

Một ví dụ xuyên suốt **Task Board** sẽ được xây từ các phép cập nhật nhỏ đến một store có API method rõ ràng, dữ liệu dẫn xuất, lưu/tải HTTP, kiểm thử reference và concurrency. Tất cả đoạn mã dùng Angular/NgRx hiện đại; đối chiếu phiên bản đã cài trong dự án khi áp dụng API.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **partial patch** của state root với **immutable update** của object/array nhiều cấp.
2. Tạo NgRx SignalStore dùng `signalStore`, `withState`, `withComputed` và `withMethods`.
3. Dùng hai dạng `patchState(store, partialObject)` và `patchState(store, state => partialObject)` đúng ngữ cảnh.
4. Giữ những field root không thay đổi và chủ động copy mọi cấp nằm trên đường dẫn được cập nhật.
5. Tránh mutation trong array, nested object, `Map`/`Set` và phần tử được chia sẻ.
6. Dùng `computed` dẫn xuất view-model thay vì duy trì bản sao writable.
7. Thiết kế store methods bảo vệ invariant: không ID trùng, không sửa task không tồn tại, no-op khi đầu vào không đổi.
8. Hiểu tác dụng của reference equality, structural sharing và khi nào việc clone quá rộng gây recomputation.
9. Cập nhật nhiều field liên quan trong **một patch** để tránh trạng thái trung gian không nhất quán.
10. Biết cách đặt snapshot/operation ID khi lưu hoặc tải dữ liệu bất đồng bộ, tránh response cũ ghi đè.
11. Dùng `rxMethod`, RxJS `switchMap` và `tapResponse` trong phạm vi thích hợp; không nhầm cancel client với rollback server.
12. Kiểm thử state trước/sau, reference, computed values, no-op, HTTP pending/error và vòng đời.
13. Nhận biết khi nào nên dùng entity updaters, một SignalStore theo feature hoặc NgRx Store có actions/reducers thay vì tự quản mọi collection.
14. Giải thích vì sao **ít dòng patch hơn** không có nghĩa một update **đúng hơn**.

## 1. “Cập nhật một phần” là cập nhật phần nào?

NgRx SignalStore có thể lưu một object state gồm nhiều slice:

~~~ts
interface BoardState {
  readonly tasks: readonly Task[];
  readonly filter: FilterState;
  readonly selectedIds: readonly string[];
  readonly load: LoadState;
}
~~~

Khi chỉ đổi `selectedIds`, ta muốn:

~~~text
BoardState trước:
  tasks ------------> Array A
  filter -----------> Object B
  selectedIds ------> Array C
  load -------------> Object D

BoardState sau:
  tasks ------------> Array A       (giữ nguyên)
  filter -----------> Object B      (giữ nguyên)
  selectedIds ------> Array C'      (mới)
  load -------------> Object D      (giữ nguyên)
~~~

Đây là **structural sharing**: chỉ thay references cần thay, không clone mọi nhánh và không mutate nhánh cũ.

### 1.1. Hai tầng của từ “partial”

- **Partial ở root:** `patchState(store, { selectedIds: nextIds })` chỉ chỉ định field `selectedIds`; các field root khác giữ lại.
- **Update nested:** khi field `filter` là một object, giá trị cung cấp cho `filter` phải là **object filter mới hợp lệ**, thường được tạo bằng spread `{ ...store.filter(), term: nextTerm }`.

Không suy từ partial ở root rằng `patchState(store, { filter: { term: 'rxjs' } })` sẽ tự giữ `filter.showDone`.

### 1.2. SignalStore không phải phép biến đổi mảng tự động

~~~ts
// Sai ý tưởng: state signal chỉ là một cửa sổ đọc,
// mutate array đang lưu không phải update bất biến.
store.tasks().push(nextTask);
~~~

Store read signals không cung cấp `set`/`update` công khai theo kiểu WritableSignal cho caller. Kể cả khi bạn có một reference mutable tới object/array bên trong, **không nên sửa trực tiếp**. Hãy gọi method bảo vệ invariants rồi method dùng `patchState`.

### 1.3. Một phép patch có thể đổi nhiều field

~~~ts
patchState(store, {
  tasks: nextTasks,
  selectedIds: nextSelectedIds,
});
~~~

Mục đích là thay hai phần liên quan của state trong cùng một lệnh, không phải tạo một lần patch riêng cho tasks và rồi patch thứ hai mới dọn selected ID.

## 2. Kiến trúc tối thiểu của SignalStore

Các khối NgRx SignalStore thường dùng:

~~~ts
import {
  signalStore,
  withState,
  withComputed,
  withMethods,
  patchState,
} from '@ngrx/signals';
~~~

Một ví dụ đếm số đơn giản:

~~~ts
import { computed } from '@angular/core';

export const CounterStore = signalStore(
  { providedIn: 'root' },

  withState({
    count: 0,
    label: 'Lượt thao tác',
  }),

  withComputed(({ count }) => ({
    isPositive: computed(() => count() > 0),
  })),

  withMethods(store => ({
    increment(): void {
      patchState(store, state => ({
        count: state.count + 1,
      }));
    },

    renameLabel(label: string): void {
      patchState(store, { label });
    },
  })),
);
~~~

Sử dụng trong component:

~~~ts
import { Component, inject } from '@angular/core';
import { CounterStore } from './counter.store';

@Component({
  selector: 'app-counter',
  standalone: true,
  template: `
    <p>{{ store.label() }}: {{ store.count() }}</p>
    <p>Tích cực: {{ store.isPositive() }}</p>

    <button type="button" (click)="store.increment()">
      Tăng
    </button>
  `,
})
export class CounterComponent {
  readonly store = inject(CounterStore);
}
~~~

NgRx tạo tín hiệu đọc state như `store.count()` và `store.label()`; các methods trong `withMethods` đóng vai trò **cổng ghi có chủ đích**.

### 2.1. `withState` không tự định nghĩa policy nghiệp vụ

`withState` thiết lập state cùng các Signals tương ứng. Nó không biết:

- Count có được âm không.
- Có giới hạn số ký tự cho label không.
- HTTP nào đang chạy.
- Một update có cần lưu server không.
- User nào có quyền sửa dữ liệu.

Những quyết định này thuộc methods, domain validation và backend.

### 2.2. `withComputed` không phải nơi gửi HTTP

~~~ts
withComputed(({ count }) => ({
  doubled: computed(() => count() * 2),
}))
~~~

Computed nên thuần: đọc nguồn và tính dữ liệu dẫn xuất. Không gọi API hay `patchState` để đồng bộ biến phụ từ computed, vì dễ tạo vòng lặp và side effect khó kiểm soát.

### 2.3. `withMethods` gom quyền ghi

Thay vì để component được tùy tiện sửa bất kỳ field nào:

~~~text
Component request:
  store.addTask(input)
        |
        v
Method validate ID + input
        |
        v
patchState(store, updater)
        |
        v
Task/state Signals thay đổi
        |
        v
computed và template nhận giá trị mới
~~~

Store methods là API có tên theo ý định; chúng dễ kiểm thử hơn “component gọi patchState tự do ở nhiều nơi”.

## 3. Hai dạng `patchState`: object và functional updater

### 3.1. Object partial cho giá trị đã xác định

~~~ts
patchState(store, {
  filter: {
    ...store.filter(),
    term: 'angular',
  },
});
~~~

Giá trị `filter` mới đã được tạo trước khi patch. Đây là cách đơn giản khi chỉ một lệnh đồng bộ có quyền ghi.

### 3.2. Functional updater dựa trên state mới nhất tại lúc thực thi

~~~ts
patchState(store, state => ({
  selectedIds: [...state.selectedIds, 't1'],
}));
~~~

`state` trong updater phản ánh state mà `patchState` đang cập nhật; tránh xây state mới từ một snapshot đã chụp lâu trước đó. Nếu nhiều command phụ thuộc giá trị hiện tại, updater là lựa chọn tự nhiên.

### 3.3. Hai dạng không khác nhau về nguyên tắc bất biến

Cả hai đều phải **trả về các giá trị mới** ở nhánh thay đổi. Functional updater không tự làm array immutable:

~~~ts
// Sai: mutate array cũ rồi trả lại cùng reference.
patchState(store, state => {
  state.selectedIds.push('t1');
  return { selectedIds: state.selectedIds };
});
~~~

Trong bài này `selectedIds` sẽ có kiểu `readonly string[]` để compiler cảnh báo khi cố push trực tiếp.

### 3.4. Khi nào dùng functional updater?

| Nhu cầu | Object partial | Updater function |
| --- | --- | --- |
| Set loading state đã biết | Phù hợp | Cũng được |
| Đổi label theo input | Phù hợp | Cũng được |
| Tăng counter từ hiện tại | Được nếu đọc ngay | **Ưu tiên** updater |
| Toggle boolean hiện tại | Được nếu đọc ngay | **Ưu tiên** updater |
| Thêm/xóa phần tử theo state hiện tại | Được nếu đọc ngay | **Ưu tiên** updater |
| Dùng snapshot lấy trước `await` | Rủi ro stale | Đọc fresh bằng updater |
| Cập nhật nhiều field dựa trên cùng state | Có thể phải chuẩn bị trước | **Ưu tiên** một updater |

Không cho rằng updater giải quyết mọi xung đột async. Nó bảo đảm tính toán từ state lúc gọi patch; **không thể tự xác định response HTTP nào là hợp lệ nhất**.

## 4. Patch nông không phải deep merge

Xét model:

~~~ts
interface FilterState {
  readonly term: string;
  readonly showDone: boolean;
  readonly sortBy: 'title' | 'priority';
}

interface ExampleState {
  readonly filter: FilterState;
  readonly tasks: readonly Task[];
}
~~~

State hiện tại:

~~~ts
{
  filter: {
    term: 'angular',
    showDone: false,
    sortBy: 'priority'
  },
  tasks: [...]
}
~~~

### 4.1. Cập nhật đúng một field nested

~~~ts
patchState(store, state => ({
  filter: {
    ...state.filter,
    term: 'rxjs',
  },
}));
~~~

Sau patch:

~~~ts
{
  filter: {
    term: 'rxjs',
    showDone: false,
    sortBy: 'priority'
  },
  tasks: [...] // Giữ reference không đổi.
}
~~~

### 4.2. Cập nhật sai khi không giữ các field còn lại

~~~ts
// Sai về mặt ý nghĩa: không giữ showDone và sortBy.
// TypeScript thường từ chối nếu FilterState được khai báo đầy đủ.
patchState(store, {
  filter: { term: 'rxjs' } as FilterState,
});
~~~

Ép kiểu `as FilterState` không tự tạo ra các field còn thiếu tại runtime. Nó chỉ khiến lỗi bị che khỏi compiler.

### 4.3. Sai khác với `Object.assign` tại chỗ

~~~ts
// Sai: sửa ngay object mà state đang giữ.
Object.assign(store.filter(), {
  term: 'rxjs',
});
~~~

Object `filter` cũ bị mutate. NgRx/Angular Signals có thể không quan sát được một identity change đúng nghĩa; các selector/computed và test snapshot trước sẽ thiếu ổn định.

### 4.4. Nguyên tắc chung

> Để cập nhật đường dẫn `state.a.b.c`, hãy tạo mới **tất cả các object/array nằm trên đường dẫn từ root slice tới `c`**; những nhánh anh em không thay đổi được giữ nguyên reference.

## 5. Object lồng nhau nhiều cấp

Giả sử state có cấu hình hiển thị:

~~~ts
interface DisplaySettings {
  readonly mode: 'compact' | 'comfortable';
  readonly colors: {
    readonly primary: string;
    readonly accent: string;
  };
}

interface SettingsState {
  readonly display: DisplaySettings;
  readonly locale: string;
}
~~~

Chỉ đổi màu accent:

~~~ts
patchState(store, state => ({
  display: {
    ...state.display,
    colors: {
      ...state.display.colors,
      accent: '#f97316',
    },
  },
}));
~~~

Sơ đồ identity:

~~~text
Trước                       Sau
display A                    display A'   (mới)
  colors B                     colors B'  (mới)
    primary "blue"               primary "blue" (giữ giá trị)
    accent  "green"              accent  "orange"

locale vẫn được giữ, không cần patch.
~~~

### 5.1. Các lỗi thường gặp

~~~ts
// Lỗi 1: mutate nested object.
store.display().colors.accent = '#f97316';

// Lỗi 2: clone outer nhưng mutate inner:
const display = { ...store.display() };
display.colors.accent = '#f97316';
patchState(store, { display });

// Lỗi 3: thay colors nhưng quên primary:
patchState(store, {
  display: {
    ...store.display(),
    colors: { accent: '#f97316' } as DisplaySettings['colors'],
  },
});
~~~

Ở lỗi 2, `display.colors` vẫn trỏ tới object B cũ: việc sửa `accent` **đã làm bẩn state trước**, dù object display mới được tạo sau đó.

### 5.2. TypeScript readonly giúp gì?

Khi model dùng `readonly`, compiler thường chặn assignment trực tiếp. Nhưng type assertion `as any` hoặc thư viện bên ngoài vẫn có thể mutate object runtime. Bất biến là **quy tắc thiết kế và kiểm thử**, không chỉ là đánh dấu kiểu.

### 5.3. Khi nested state quá sâu

Nếu một patch phải có 6 cấp spread ở nhiều methods, cân nhắc:

- Tách state thành slices gần use case.
- Chuẩn hóa entity theo ID.
- Viết updater thuần có tên và unit test.
- Dùng một immutable update library nếu team đã thống nhất và kiểm tra hiệu năng.

Không thay spread bằng mutation chỉ vì code dài.

## 6. Array: thêm, sửa, xóa, sort mà không mutate

Với `tasks: readonly Task[]`:

### 6.1. Thêm task

~~~ts
patchState(store, state => ({
  tasks: [...state.tasks, nextTask],
}));
~~~

Mảng mới; các task cũ giữ references.

### 6.2. Cập nhật một task theo ID

~~~ts
patchState(store, state => ({
  tasks: state.tasks.map(task =>
    task.id === targetId
      ? { ...task, done: !task.done }
      : task,
  ),
}));
~~~

Chỉ task đúng ID được clone; các item khác giữ reference.

### 6.3. Xóa task

~~~ts
patchState(store, state => ({
  tasks: state.tasks.filter(task => task.id !== targetId),
}));
~~~

`filter` tạo array mới. Nếu ID không tồn tại, vẫn có thể tạo array reference mới không cần thiết — phần sau sẽ giới thiệu **no-op guard**.

### 6.4. Sort đúng

~~~ts
patchState(store, state => ({
  tasks: [...state.tasks].sort((a, b) =>
    a.title.localeCompare(b.title),
  ),
}));
~~~

`sort` mutate array được gọi; spread trước giúp chỉ sort **bản sao mới**. Với SignalStore, nếu sort chỉ phục vụ view mà không phải business order, nên đặt trong `computed` để không thay state nguồn khi user đổi sort.

### 6.5. Anti-pattern array

~~~ts
// Sai:
store.tasks().push(nextTask);
store.tasks().splice(0, 1);
store.tasks().sort(compareTasks);

// Sai: clone array nhưng mutate object phần tử cũ.
const next = [...store.tasks()];
next[0].done = true;
patchState(store, { tasks: next });
~~~

Trường hợp cuối đặc biệt nguy hiểm: mảng mới nhưng item `next[0]` vẫn trỏ tới object trong state cũ. Cần tạo object phần tử mới bằng `map` hoặc cập nhật index có spread.

### 6.6. Không dùng JSON clone như một quy tắc chung

~~~ts
// Không khuyến nghị làm mặc định:
const copy = JSON.parse(JSON.stringify(store.tasks()));
~~~

Cách này có thể mất kiểu đặc biệt (Date/Map/undefined...), clone mọi object khiến recomputation lớn và che dấu việc chỉ cần sửa một item. Bất biến ưu tiên **copy đúng đường dẫn thay đổi**.

## 7. Map và Set: clone collection trước khi ghi

Một SignalStore có thể giữ `ReadonlyMap` hoặc `ReadonlySet` ở một field. Khi cần thay đổi, clone rồi patch reference mới.

~~~ts
interface TagState {
  readonly activeTags: ReadonlySet<string>;
}

function addTagToStore(
  store: { activeTags: () => ReadonlySet<string> },
  patch: (tags: ReadonlySet<string>) => void,
  tag: string,
): void {
  const existing = store.activeTags();

  if (existing.has(tag)) {
    return;
  }

  const next = new Set(existing);
  next.add(tag);
  patch(next);
}
~~~

Đoạn trên mô phỏng helper chung. Khi nằm trực tiếp trong `withMethods`, ta thường viết:

~~~ts
withMethods(store => ({
  addTag(tag: string): void {
    if (store.activeTags().has(tag)) return;

    const next = new Set(store.activeTags());
    next.add(tag);

    patchState(store, { activeTags: next });
  },
}))
~~~

`new Set(...)` tạo reference mới; `add` thao tác trên bản sao. Nếu state lưu ReadonlyMap:

~~~ts
const next = new Map(store.preferences());
next.set('density', 'compact');
patchState(store, { preferences: next });
~~~

### 7.1. Lưu ý với proxy và object không phải plain object

Không giả định mọi API deep state signal của NgRx SignalStore sẽ tạo nested signals cho Map/Set/Date hay class instances giống plain object. Một Signal cho cả collection cộng với reference mới là cách dễ lý giải. Nếu dữ liệu cần serialize vào localStorage, SSR hoặc DevTools, cân nhắc dùng Record/Array JSON-friendly thay vì Map/Set.

### 7.2. Đừng mutate đối tượng cũ rồi clone

~~~ts
// Sai:
const tags = store.activeTags() as Set<string>;
tags.add('urgent'); // Đã mutate state hiện hành.
patchState(store, { activeTags: new Set(tags) });
~~~

Dù patch cuối tạo Set mới, state trước đã bị sửa tại chỗ và những consumer có reference cũ đã nhìn thấy mutation ngoài ý muốn.

## 8. No-op và structural sharing

Một cách cập nhật đúng nhưng tạo reference mới khi dữ liệu không đổi vẫn có thể khiến computed tính lại.

~~~ts
// Mỗi lần gọi đều tạo array mới, ngay cả khi id không tồn tại:
patchState(store, state => ({
  tasks: state.tasks.map(task =>
    task.id === missingId
      ? { ...task, done: !task.done }
      : task,
  ),
}));
~~~

Mảng mới chứa cùng những task objects; `tasks` Signal có thể thấy reference thay đổi.

### 8.1. Kiểm tra trước khi patch

~~~ts
toggleTask(id: string): void {
  if (!store.tasks().some(task => task.id === id)) {
    return;
  }

  patchState(store, state => ({
    tasks: state.tasks.map(task =>
      task.id === id
        ? { ...task, done: !task.done }
        : task,
    ),
  }));
}
~~~

**Không gọi `patchState` nếu không có thay đổi có ý nghĩa**. Tương tự:

~~~ts
setTerm(term: string): void {
  if (store.filter().term === term) {
    return;
  }

  patchState(store, state => ({
    filter: {
      ...state.filter,
      term,
    },
  }));
}
~~~

### 8.2. Idempotency khi add

~~~ts
addTask(task: Task): void {
  if (store.tasks().some(current => current.id === task.id)) {
    return;
  }

  patchState(store, state => ({
    tasks: [...state.tasks, task],
  }));
}
~~~

Nhưng lưu ý: ID trùng có thể là lỗi nghiệp vụ cần hiện thông báo, không phải mọi domain đều nên im lặng no-op. Ví dụ này chọn policy **bỏ qua duplicate**; sản phẩm thật cần nêu rõ UX.

### 8.3. Không hứa “zero recomputation”

NgRx SignalStore sử dụng Signals và các cơ chế theo dõi dependencies; khi reference của slice cần thiết đổi, computed có thể tính lại. Ta tối ưu bằng stable references, no-op guard và input slices hẹp, **không** tối ưu bằng mutation khiến update bị bỏ sót.

## 9. Một patch cho nhiều state field phụ thuộc nhau

Ví dụ xóa task được chọn. Nếu patch tách làm hai:

~~~ts
// Không ưu tiên nếu hai state phải luôn nhất quán.
patchState(store, state => ({
  tasks: state.tasks.filter(task => task.id !== id),
}));

patchState(store, state => ({
  selectedIds: state.selectedIds.filter(itemId => itemId !== id),
}));
~~~

Một consumer phản ứng giữa hai lần patch có thể quan sát `selectedIds` vẫn chứa ID đã bị xóa.

### 9.1. Patch đồng thời

~~~ts
patchState(store, state => ({
  tasks: state.tasks.filter(task => task.id !== id),
  selectedIds: state.selectedIds.filter(selectedId =>
    selectedId !== id,
  ),
}));
~~~

Hai giá trị được tính từ cùng snapshot state trong updater. Đây là cách biểu diễn một **transition logic** nhất quán.

### 9.2. Guard no-op trước

~~~ts
removeTask(id: string): void {
  if (!store.tasks().some(task => task.id === id)) {
    return;
  }

  patchState(store, state => ({
    tasks: state.tasks.filter(task => task.id !== id),
    selectedIds: state.selectedIds.includes(id)
      ? state.selectedIds.filter(selectedId => selectedId !== id)
      : state.selectedIds,
  }));
}
~~~

Nếu task chưa tồn tại và selected ID cũng không tồn tại, method không patch. Nếu muốn “dọn selected ID mồ côi” kể cả task không có, đó là một command khác hoặc policy khác; không nên mập mờ.

### 9.3. Atomicity ở đây là gì?

Một lần `patchState` làm một chuyển trạng thái đồng bộ tại Store, nhưng **không phải transaction database** và không bảo đảm commit HTTP cùng lúc. Nếu hai field cần nhất quán trên server, backend vẫn phải cung cấp transaction hoặc validation tương ứng.

## 10. Derived state: `withComputed`, không lưu kết quả tính toán

Từ `tasks` và `filter` ta có thể dẫn xuất:

~~~ts
withComputed(({ tasks, filter, selectedIds }) => ({
  visibleTasks: computed(() => {
    const query = filter().term.trim().toLocaleLowerCase('vi-VN');

    return tasks().filter(task => {
      const matchesQuery = task.title
        .toLocaleLowerCase('vi-VN')
        .includes(query);

      const matchesStatus =
        filter().showDone || !task.done;

      return matchesQuery && matchesStatus;
    });
  }),

  selectedCount: computed(() => selectedIds().length),

  completedCount: computed(() =>
    tasks().filter(task => task.done).length,
  ),
}))
~~~

Không thêm `visibleTasks` như một field writable vào `withState` rồi dùng `effect` copy lại mỗi khi `tasks`/`filter` đổi.

### 10.1. “Một nguồn sự thật” không cấm giá trị dẫn xuất

`visibleTasks` là view được tính từ hai sources, **không có quyền ghi độc lập**. Khi task đổi tên hoặc bộ lọc đổi, computed tự quan sát dependency phù hợp.

### 10.2. Tránh side effect trong computed

~~~ts
// Anti-pattern: vừa tính vừa ghi state.
withComputed(store => ({
  count: computed(() => {
    patchState(store, { lastReadAt: Date.now() });
    return store.tasks().length;
  }),
}))
~~~

Computed có thể được evaluate lại hoặc memoize; phụ thuộc side effect vào tần suất đọc là không đáng tin cậy và có thể tạo vòng cập nhật.

### 10.3. Derived object mới có thể thay identity

~~~ts
const totals = computed(() => ({
  total: tasks().length,
  done: tasks().filter(t => t.done).length,
}));
~~~

Khi `tasks` đổi reference, `totals` có thể tạo object mới; đó thường là hành vi đúng. Nếu task không đổi nhưng field khác (`load`) đổi, totals không cần tính lại nếu dependency chỉ là tasks.

## 11. Thiết kế model xuyên suốt: Task Board

Ví dụ này cần một state vừa đủ thực tế nhưng không làm mờ chủ đề.

~~~ts
// board.models.ts
export type Priority = 'low' | 'normal' | 'high';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly done: boolean;
  readonly details: {
    readonly priority: Priority;
    readonly labels: readonly string[];
  };
}

export interface FilterState {
  readonly term: string;
  readonly showDone: boolean;
  readonly sortBy: 'title' | 'priority';
}

export type LoadState =
  | { readonly kind: 'idle' }
  | {
      readonly kind: 'loading';
      readonly requestId: number;
    }
  | {
      readonly kind: 'ready';
      readonly loadedAt: number;
    }
  | {
      readonly kind: 'error';
      readonly message: string;
    };

export interface BoardState {
  readonly tasks: readonly Task[];
  readonly filter: FilterState;
  readonly selectedIds: readonly string[];
  readonly load: LoadState;
}

export const initialBoardState: BoardState = {
  tasks: [],
  filter: {
    term: '',
    showDone: false,
    sortBy: 'title',
  },
  selectedIds: [],
  load: { kind: 'idle' },
};
~~~

### 11.1. Vì sao định nghĩa `readonly` trên nested fields?

Một phép patch phải **tạo reference mới**, không sửa danh sách labels cũ bằng `push` hoặc đổi `details.priority` tại chỗ. Kiểu `readonly` và `readonly string[]` hỗ trợ phát hiện lỗi khi biên dịch.

### 11.2. `LoadState` tại sao không chỉ là một boolean?

GET có thể chưa bắt đầu, đang chờ, thành công rỗng hay lỗi; `requestId` cần để biết response nào đang hiệu lực. Một boolean `loading` không đủ khi request cũ hoàn tất sau request mới.

### 11.3. Dữ liệu nào không nên nằm trong BoardState?

Một textarea đang gõ để tạo Task mới có thể là `FormControl`/Signal riêng của component. Tooltip đang mở hoặc focus của input thường là UI-local. Khi user bấm Add, component gửi snapshot của draft cho `addTask` — không dispatch từng ký tự vào shared state nếu không có nhu cầu.

## 12. Store chính: kết hợp `withState`, `withComputed`, `withMethods`

Ví dụ sau là **phần lõi đồng bộ**. Bài sẽ thêm HTTP và concurrency ở các mục sau.

~~~ts
// task-board.store.ts
import {
  computed,
} from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';

import {
  BoardState,
  FilterState,
  Priority,
  Task,
  initialBoardState,
} from './board.models';

function priorityRank(priority: Priority): number {
  switch (priority) {
    case 'high': return 0;
    case 'normal': return 1;
    case 'low': return 2;
  }
}

export const TaskBoardStore = signalStore(
  { providedIn: 'root' },

  withState<BoardState>(initialBoardState),

  withComputed(({ tasks, filter, selectedIds }) => ({
    visibleTasks: computed(() => {
      const currentFilter = filter();
      const query = currentFilter.term
        .trim()
        .toLocaleLowerCase('vi-VN');

      const filtered = tasks().filter(task =>
        task.title.toLocaleLowerCase('vi-VN').includes(query) &&
        (currentFilter.showDone || !task.done),
      );

      const compare =
        currentFilter.sortBy === 'priority'
          ? (a: Task, b: Task) =>
              priorityRank(a.details.priority) -
              priorityRank(b.details.priority) ||
              a.title.localeCompare(b.title) ||
              a.id.localeCompare(b.id)
          : (a: Task, b: Task) =>
              a.title.localeCompare(b.title) ||
              a.id.localeCompare(b.id);

      // Không mutate state.tasks.
      return [...filtered].sort(compare);
    }),

    completedCount: computed(() =>
      tasks().filter(task => task.done).length,
    ),

    selectedCount: computed(() =>
      selectedIds().length,
    ),
  })),

  withMethods(store => ({
    setTerm(term: string): void {
      if (store.filter().term === term) return;

      patchState(store, state => ({
        filter: {
          ...state.filter,
          term,
        },
      }));
    },

    setShowDone(showDone: boolean): void {
      if (store.filter().showDone === showDone) return;

      patchState(store, state => ({
        filter: {
          ...state.filter,
          showDone,
        },
      }));
    },

    setSortBy(sortBy: FilterState['sortBy']): void {
      if (store.filter().sortBy === sortBy) return;

      patchState(store, state => ({
        filter: {
          ...state.filter,
          sortBy,
        },
      }));
    },

    addTask(task: Task): boolean {
      if (
        task.id.trim().length === 0 ||
        task.title.trim().length === 0 ||
        store.tasks().some(existing => existing.id === task.id)
      ) {
        return false;
      }

      patchState(store, state => ({
        tasks: [...state.tasks, task],
      }));
      return true;
    },

    toggleDone(id: string): void {
      if (!store.tasks().some(task => task.id === id)) return;

      patchState(store, state => ({
        tasks: state.tasks.map(task =>
          task.id === id
            ? { ...task, done: !task.done }
            : task,
        ),
      }));
    },

    setPriority(id: string, priority: Priority): void {
      const current = store.tasks().find(task => task.id === id);
      if (!current || current.details.priority === priority) {
        return;
      }

      patchState(store, state => ({
        tasks: state.tasks.map(task =>
          task.id === id
            ? {
                ...task,
                details: {
                  ...task.details,
                  priority,
                },
              }
            : task,
        ),
      }));
    },

    addLabel(id: string, label: string): void {
      const value = label.trim();
      const current = store.tasks().find(task => task.id === id);

      if (
        !current ||
        !value ||
        current.details.labels.includes(value)
      ) {
        return;
      }

      patchState(store, state => ({
        tasks: state.tasks.map(task =>
          task.id === id
            ? {
                ...task,
                details: {
                  ...task.details,
                  labels: [...task.details.labels, value],
                },
              }
            : task,
        ),
      }));
    },

    toggleSelected(id: string): void {
      if (!store.tasks().some(task => task.id === id)) return;

      patchState(store, state => ({
        selectedIds: state.selectedIds.includes(id)
          ? state.selectedIds.filter(item => item !== id)
          : [...state.selectedIds, id],
      }));
    },

    removeTask(id: string): void {
      if (!store.tasks().some(task => task.id === id)) return;

      patchState(store, state => ({
        tasks: state.tasks.filter(task => task.id !== id),
        selectedIds: state.selectedIds.includes(id)
          ? state.selectedIds.filter(item => item !== id)
          : state.selectedIds,
      }));
    },

    clearSelection(): void {
      if (store.selectedIds().length === 0) return;

      patchState(store, { selectedIds: [] });
    },

    reset(): void {
      patchState(store, {
        tasks: [],
        filter: { ...initialBoardState.filter },
        selectedIds: [],
        load: { kind: 'idle' },
      });
    },
  })),
);
~~~

### 12.1. Đọc nhiều dạng state trong một Store

`store.tasks()`, `store.filter()`, `store.selectedIds()` và `store.load()` là Signals đọc state. `store.visibleTasks()`/`store.completedCount()`/`store.selectedCount()` là derived Signals.

Không gọi `store.tasks.set(...)` từ component; SignalStore cần bảo vệ state changes qua methods và `patchState`.

### 12.2. Khi nào thêm Task vào state nên copy sâu?

`addTask` đang nhận một object Task từ caller và lưu nguyên reference. Nó giả định input được đối xử bất biến và không bị caller mutate sau đó. Nếu input đến từ library mutable, hãy tạo snapshot riêng:

~~~ts
function copyTask(input: Task): Task {
  return {
    ...input,
    details: {
      ...input.details,
      labels: [...input.details.labels],
    },
  };
}
~~~

Sau đó lưu `copyTask(task)` trong `addTask`. Đừng dùng clone sâu mọi lúc khi caller và model đã có contract immutable; clone đúng ở **trust boundary**.

### 12.3. `reset()` có thể giữ source state ngoài ý muốn không?

Ví dụ reset tạo mảng/object mới cho các field cần reset. Nếu store có thêm state nhạy cảm theo session, phải đưa vào reset hoặc dùng owner có vòng đời phù hợp. Không tự tin rằng việc destroy component luôn destroy một SignalStore `providedIn:'root'`.

### 12.4. Không phải mọi tác vụ cần NgRx Entity

Với board nhỏ hoặc vừa, immutable `Task[]` là dễ đọc. Khi hàng nghìn Task cần lookup/update theo ID và nhiều query pages, có thể dùng `@ngrx/signals/entities` với `withEntities` và entity updaters, thay vì tự map array ở mọi method. Bất biến và ownership vẫn áp dụng; adapter/updater không tự xác nhận HTTP.


## 13. Angular component: state dùng chung, draft riêng và OnPush

Component nhận `TaskBoardStore` bằng DI, đọc các Signals được Store cung cấp và gọi method cho ý định của user.

~~~ts
// task-board.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { TaskBoardStore } from './task-board.store';
import { Task } from './board.models';

@Component({
  selector: 'app-task-board',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <section>
      <h2>Bảng công việc</h2>

      <label for="filter-term">Tìm theo tên</label>
      <input
        id="filter-term"
        type="search"
        [value]="store.filter().term"
        (input)="setFilterFromEvent($event)"
      />

      <label>
        <input
          type="checkbox"
          [checked]="store.filter().showDone"
          (change)="setShowDoneFromEvent($event)"
        />
        Hiện cả công việc đã hoàn thành
      </label>

      <button type="button" (click)="store.setSortBy('title')">
        Sắp xếp theo tên
      </button>

      <button type="button" (click)="store.setSortBy('priority')">
        Sắp xếp theo ưu tiên
      </button>

      <p data-testid="counts">
        Đã hoàn thành: {{ store.completedCount() }},
        Đã chọn: {{ store.selectedCount() }}
      </p>

      <ul>
        @for (task of store.visibleTasks(); track task.id) {
          <li>
            <label>
              <input
                type="checkbox"
                [checked]="task.done"
                (change)="store.toggleDone(task.id)"
              />
              {{ task.title }}
            </label>

            <span>({{ task.details.priority }})</span>

            <button
              type="button"
              [attr.data-testid]="'select-' + task.id"
              (click)="store.toggleSelected(task.id)"
            >
              Chọn / Bỏ chọn
            </button>

            <button
              type="button"
              [attr.data-testid]="'remove-' + task.id"
              (click)="store.removeTask(task.id)"
            >
              Xóa
            </button>
          </li>
        } @empty {
          <li>Không có công việc phù hợp.</li>
        }
      </ul>

      <label for="new-task-title">Thêm công việc</label>
      <input
        id="new-task-title"
        [value]="newTitle()"
        (input)="setNewTitleFromEvent($event)"
      />

      <button type="button" (click)="createTask()">
        Thêm
      </button>

      @if (message()) {
        <p role="status">{{ message() }}</p>
      }
    </section>
  `,
})
export class TaskBoardComponent {
  readonly store = inject(TaskBoardStore);

  // Form draft chỉ thuộc instance component.
  readonly newTitle = signal('');
  readonly message = signal('');

  private nextLocalId = 1;

  setFilterFromEvent(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    if (target) {
      this.store.setTerm(target.value);
    }
  }

  setShowDoneFromEvent(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    if (target) {
      this.store.setShowDone(target.checked);
    }
  }

  setNewTitleFromEvent(event: Event): void {
    const target = event.target as HTMLInputElement | null;
    if (target) {
      this.newTitle.set(target.value);
    }
  }

  createTask(): void {
    const title = this.newTitle().trim();
    if (!title) {
      this.message.set('Hãy nhập tên công việc.');
      return;
    }

    // ID này chỉ có ý nghĩa trong demo một producer tại client.
    const task: Task = {
      id: 'local-' + this.nextLocalId++,
      title,
      done: false,
      details: {
        priority: 'normal',
        labels: [],
      },
    };

    if (this.store.addTask(task)) {
      this.newTitle.set('');
      this.message.set('Đã thêm công việc vào state cục bộ.');
    } else {
      this.message.set('ID trùng hoặc dữ liệu không hợp lệ.');
    }
  }
}
~~~

### 13.1. Vì sao không ghi `newTitle` vào BoardState?

`newTitle` là **draft chưa được xác nhận** và chỉ một input quan tâm. Nếu TaskBoardStore được provide ở root, đưa draft lên Store có thể khiến form còn text cũ khi mở lại hoặc khiến component khác nhìn thấy trạng thái không cần thiết.

Lưu input trong `signal('')` hoặc `FormControl` cục bộ rồi gọi `addTask` khi user submit. Nếu sản phẩm yêu cầu draft tồn tại qua nhiều route, owner có thể cần được mở rộng, nhưng phải là quyết định nghiệp vụ.

### 13.2. NgRx SignalStore không tự tạo ID hợp lệ cho domain

Mã `local-1` dùng để minh họa. Khi task được lưu server, server thường cung cấp ID và client phải map ID tạm sang ID thật nếu có optimistic create. Không dùng counter cục bộ từ nhiều component làm khóa duy nhất trong sản phẩm nhiều tab/user.

### 13.3. `track task.id` và immutable update

Angular `@for` dùng ID ổn định để tái sử dụng DOM nodes phù hợp khi danh sách thay đổi. `patchState` tạo array mới nhưng giữ object reference của task không đổi, giúp UI giữ đúng identity; tuy nhiên Angular vẫn dựa trên `track` và change detection, không chỉ reference.

### 13.4. Bộ lọc cũng có thể giữ cục bộ

Trong ví dụ, `filter` thuộc SignalStore vì nhiều khu vực của bảng có thể dùng cùng bộ lọc. Nếu chỉ một component cần nó, local Signal/Reactive Forms sẽ đơn giản hơn. **Cập nhật bất biến** là nguyên tắc chung dù owner là SignalStore hay component.

## 14. Đọc kết quả sau patch: tránh hai nguồn writable

Một UI đôi khi copy Store ra một WritableSignal rồi subscribe/cập nhật hai chiều:

~~~ts
// Anti-pattern khi không có draft độc lập:
const localTasks = signal(store.tasks());

effect(() => {
  localTasks.set(store.tasks());
});

// Ở nơi khác:
localTasks.update(tasks => [...tasks, task]);
~~~

Giờ có **hai nguồn ghi**: `store.tasks` và `localTasks`. Một bên có thể ghi đè thay đổi bên kia, đặc biệt khi request async hoàn tất.

### 14.1. Dùng read-only Store Signal trực tiếp

~~~ts
readonly tasks = this.store.tasks;
readonly visibleTasks = this.store.visibleTasks;
~~~

Component có thể đọc `tasks()` và `visibleTasks()`, nhưng không có API `set`/`update` tự do. Các thay đổi phải qua methods có tên.

### 14.2. Ngoại lệ: edit draft có nghĩa nghiệp vụ khác

Khi user mở dialog đổi tên một task:

~~~ts
readonly titleDraft = signal(this.task.title);
~~~

`titleDraft` được phép khác `store.tasks()[...].title` vì đó là bản đang chỉnh chưa commit. Khi Save, lấy snapshot draft và gọi command. Nếu store/task thay đổi trong lúc draft đang dirty, UI cần policy conflict, không tự động reset draft mỗi lần store phát.

### 14.3. `computed` không nên copy state bằng effect

~~~ts
// Sai hướng: cập nhật một writable field phụ.
effect(() => {
  patchState(store, {
    completedCount: store.tasks().filter(task => task.done).length,
  });
});
~~~

Nếu `completedCount` luôn suy từ tasks, dùng `computed` và không lưu trong `withState`. Lưu hai nguồn làm xuất hiện thời điểm count sai khi một method quên cập nhật.

## 15. Snapshot trước `await`: một lỗi mất cập nhật rất phổ biến

Cùng một state có thể được thay đổi bởi nhiều thao tác:

~~~ts
async function unsafeAddAfterDelay(
  store: TaskBoardStoreInstance,
  incoming: Task,
): Promise<void> {
  const snapshot = store.tasks();

  await someAsyncOperation();

  // Sai: snapshot có thể là array cũ.
  patchState(store, {
    tasks: [...snapshot, incoming],
  });
}
~~~

Ở đây `TaskBoardStoreInstance` là alias kiểu phụ trợ, `someAsyncOperation` là Promise giả định. Để chạy snippet như một hàm độc lập, khai báo/import chúng rõ ràng:

~~~ts
import { TaskBoardStore } from './task-board.store';

type TaskBoardStoreInstance = InstanceType<typeof TaskBoardStore>;

declare function someAsyncOperation(): Promise<void>;
~~~

### 15.1. Dòng thời gian làm mất dữ liệu

~~~text
t0: tasks = [A]
t1: unsafeAddAfterDelay đọc snapshot [A]
t2: user thêm B bằng method đồng bộ -> tasks = [A,B]
t3: Promise resolve
t4: code dùng snapshot [A] + C -> tasks = [A,C]

=> B bị mất dù user đã thêm thành công.
~~~

### 15.2. Cách sửa: dùng updater ở thời điểm commit

~~~ts
async function addAfterDelay(
  store: TaskBoardStoreInstance,
  incoming: Task,
): Promise<void> {
  await someAsyncOperation();

  patchState(store, state => {
    if (state.tasks.some(task => task.id === incoming.id)) {
      return {};
    }

    return {
      tasks: [...state.tasks, incoming],
    };
  });
}
~~~

Updater đọc **state khi patch được gọi sau `await`**, không dùng array snapshot từ trước. Đây là cách tốt cho thao tác additive được phép merge theo ID.

Tuy nhiên, với kết quả HTTP lấy từ server, không có nghĩa “bất kỳ response đến sau cũng được commit”. Cần phân biệt **tính toán dựa trên state mới nhất** với **quyền chấp nhận kết quả của một operation**.

### 15.3. Khi phải lưu snapshot cũ?

Đôi khi người dùng bấm Save một draft ở thời điểm T0 và cần gửi đúng nội dung đã submit. Khi đó, snapshot của **payload command** là chủ đích:

~~~ts
const submittedTitle = this.titleDraft().trim();
await api.saveTitle(taskId, submittedTitle);
~~~

Nhưng sau khi response về, cần kiểm tra operation ID/version, không lấy snapshot `tasks` toàn bộ từ T0 rồi thay Store. **Snapshot của payload** và **snapshot của state để ghi đè** là hai khái niệm khác nhau.

### 15.4. `return {}` không tự bảo đảm mọi Signal giữ nguyên theo mọi implementation

Trong ví dụ updater, nếu phát hiện duplicate, cách **rõ ràng hơn về no-op** là kiểm tra và return từ method **trước khi gọi `patchState`**. `return {}` biểu diễn không yêu cầu đổi field root, nhưng không nên dùng nó thay cho policy kiểm soát việc method có thực hiện update hay không.

## 16. Dữ liệu bất đồng bộ: tách request state khỏi business state

Một API GET trả danh sách Task:

~~~ts
// board.api.ts
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { Task } from './board.models';

@Injectable({ providedIn: 'root' })
export class BoardApi {
  private readonly http = inject(HttpClient);

  loadAll(): Observable<readonly Task[]> {
    return this.http.get<readonly Task[]>('/api/tasks');
  }
}
~~~

### 16.1. Trạng thái tải nên có discriminated union

~~~ts
type LoadState =
  | { kind: 'idle' }
  | { kind: 'loading'; requestId: number }
  | { kind: 'ready'; loadedAt: number }
  | { kind: 'error'; message: string };
~~~

Không dùng `tasks.length === 0` để suy “chưa tải”. Dữ liệu server trả `[]` thành công vẫn là `ready`, khác `idle` hoặc `error`.

### 16.2. Thêm một SignalStore dành riêng cho ví dụ HTTP

Để không lẫn API `TaskBoardStore` đồng bộ ở mục 12 với các phụ thuộc HTTP, ta tạo **một store thứ hai minh họa chính sách tải dữ liệu**, có tên `RemoteBoardStore`. Trong dự án thật, bạn có thể gộp các methods sync/async trong cùng feature owner sau khi thống nhất workflow.

~~~ts
// remote-board.store.ts
import {
  computed,
  inject,
} from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';
import { rxMethod } from '@ngrx/signals/rxjs-interop';
import { tapResponse } from '@ngrx/operators';
import {
  map,
  pipe,
  switchMap,
  tap,
} from 'rxjs';

import {
  BoardState,
  Task,
  initialBoardState,
} from './board.models';
import { BoardApi } from './board.api';

function cloneServerTask(task: Task): Task {
  return {
    ...task,
    details: {
      ...task.details,
      labels: [...task.details.labels],
    },
  };
}

export const RemoteBoardStore = signalStore(
  { providedIn: 'root' },

  withState<BoardState>(initialBoardState),

  withComputed(({ tasks }) => ({
    taskCount: computed(() => tasks().length),
  })),

  withMethods((store, api = inject(BoardApi)) => {
    let nextRequestId = 0;

    return {
      loadAll: rxMethod<void>(
        pipe(
          // Mỗi command nhận một request ID riêng.
          map(() => ++nextRequestId),

          tap(requestId => {
            patchState(store, {
              load: { kind: 'loading', requestId },
            });
          }),

          // Chỉ lấy kết quả của lượt GET mới nhất.
          switchMap(requestId =>
            api.loadAll().pipe(
              tapResponse({
                next: tasks => {
                  const current = store.load();

                  if (
                    current.kind !== 'loading' ||
                    current.requestId !== requestId
                  ) {
                    return;
                  }

                  const nextTasks = tasks.map(cloneServerTask);
                  const nextIds = new Set(
                    nextTasks.map(task => task.id),
                  );

                  patchState(store, state => ({
                    tasks: nextTasks,
                    selectedIds: state.selectedIds.filter(id =>
                      nextIds.has(id),
                    ),
                    load: {
                      kind: 'ready',
                      loadedAt: Date.now(),
                    },
                  }));
                },

                error: (_error: unknown) => {
                  const current = store.load();

                  if (
                    current.kind !== 'loading' ||
                    current.requestId !== requestId
                  ) {
                    return;
                  }

                  patchState(store, {
                    load: {
                      kind: 'error',
                      message: 'Không tải được công việc.',
                    },
                  });
                },
              }),
            ),
          ),
        ),
      ),
    };
  }),
);
~~~

### 16.3. Đường đi của một refresh

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant C as Component
  participant S as RemoteBoardStore
  participant R as RxJS rxMethod
  participant H as HttpClient
  U->>C: Bấm tải lại
  C->>S: loadAll()
  S->>S: patch load=loading(requestId=1)
  S->>R: switchMap
  R->>H: GET /api/tasks
  H-->>R: Task[]
  R-->>S: tapResponse(next)
  S->>S: patch tasks + selectedIds + ready
  S-->>C: Signals cập nhật
~~~

Component đọc:

~~~ts
readonly store = inject(RemoteBoardStore);

refresh(): void {
  this.store.loadAll();
}
~~~

### 16.4. Tại sao một patch cập nhật cả tasks, selected IDs và load?

Sau khi GET trả snapshot toàn phần, những ID từng được chọn nhưng không còn trong danh sách mới phải được dọn để tránh selection mồ côi. Nếu patch `tasks` trước và `selectedIds` sau, consumer có thể quan sát trạng thái trung gian.

Một updater trả cả ba fields từ cùng state hiện hành giúp định nghĩa một transition nhất quán.

### 16.5. Tại sao clone data HTTP ở trust boundary?

Ví dụ tạo các Book/Task mới từ API để tránh giữ mutable references từ một adapter bên ngoài. Với HttpClient parse JSON mỗi request, dữ liệu thường là object mới rồi, nhưng clone minh họa ranh giới **không lưu và mutate dữ liệu được chia sẻ với caller**. Không yêu cầu deep-clone tất cả response bất kể kích thước.

### 16.6. Limit quan trọng: GET và edit cục bộ đang chồng lấn

`RemoteBoardStore` giả định GET full snapshot là nguồn được phép thay collection khi hoàn tất. Nếu user sửa task locally giữa lúc GET pending, response có thể ghi đè edit đó. `requestId` chỉ phân biệt **các lượt GET**, không phân biệt GET cũ và mutation mới.

Cần policy cụ thể (chặn edit lúc GET, re-fetch sau mutation, revision từ server, optimistic reconciliation hoặc giữ dirty entities) nếu domain cho phép thay đổi trong lúc tải. Phần concurrency phía sau phân tích chi tiết.

## 17. Vì sao đặt `tapResponse` trong inner HTTP?

Trong ví dụ:

~~~ts
switchMap(requestId =>
  api.loadAll().pipe(
    tapResponse({
      next: tasks => { /* commit */ },
      error: error => { /* patch error */ },
    }),
  ),
)
~~~

`tapResponse` từ `@ngrx/operators` cho phép xử lý next/error của Observable bên trong; luồng lệnh `rxMethod` có thể tiếp tục nhận các yêu cầu mới sau lỗi mạng.

### 17.1. Nếu dùng `subscribe` thủ công không dọn

~~~ts
// Anti-pattern:
loadAll(): void {
  api.loadAll().subscribe(tasks => {
    patchState(store, { tasks });
  });
}
~~~

Những lần gọi liên tiếp tạo subscriptions độc lập. Nếu GET A về sau GET B, A có thể ghi đè B. Nếu Store bị destroy, callback còn chạy nếu subscription không được quản lý đúng.

`rxMethod` hỗ trợ lifecycle theo injection context/store; `switchMap` thực hiện policy latest-only cho GET. Với các source Observable được truyền vào method, vẫn cần hiểu **stream subscription và owner** thay vì giả định “dùng NgRx thì mọi HTTP tự hủy đúng”.

### 17.2. Không dùng `finalize` vô điều kiện để set loading=false

~~~ts
// Rủi ro nếu đặt trong inner bị switchMap unsubscribe:
finalize(() => {
  patchState(store, { load: { kind: 'idle' } });
})
~~~

Khi GET A bị hủy bởi B, `finalize` của A có thể ghi `idle` đè state loading của B, tùy thứ tự thực thi/cách code cập nhật. Ví dụ chính đặt `loading` khi bắt đầu, `ready/error` khi kết thúc có xác nhận và guard `requestId`.

Nếu cần finalize cleanup riêng (như progress phụ), kiểm tra **operation identity** trước khi patch.

### 17.3. Hủy GET cũ không có nghĩa server hoàn tác

`switchMap` unsubscribe client request A khi command B đến. Với HTTP GET, điều này giúp không nhận/không hiển thị kết quả lỗi thời theo stream đã hủy. Nhưng server có thể đã nhận và xử lý A; không tuyên bố đã “thu hồi” request ở backend.

### 17.4. Command ghi không nên tự động dùng cùng policy

Đối với POST tạo Task hoặc PATCH đổi trạng thái, client unsubscribe không bảo đảm server rollback. Cần chọn giữa `exhaustMap`, `concatMap`, `mergeMap` hoặc keyed single-flight **theo nghiệp vụ**, và dùng server idempotency/version khi quan trọng.

## 18. Async stale snapshot: lúc nào dùng updater vẫn chưa đủ?

Hai yêu cầu GET có thể cùng được phát từ nhiều nơi; `switchMap` trong một rxMethod chỉ giải quyết những yêu cầu đi qua **cùng stream**. Nếu một callback ngoài stream hoặc một service khác cũng được phép patch `tasks`, việc tính từ state mới nhất không xác định **quyền commit**.

### 18.1. Tách kiểm tra request ID khỏi patch

~~~ts
function acceptLoadResult(
  store: RemoteBoardStoreInstance,
  requestId: number,
  tasks: readonly Task[],
): void {
  const current = store.load();

  if (
    current.kind !== 'loading' ||
    current.requestId !== requestId
  ) {
    return;
  }

  patchState(store, state => ({
    tasks: [...tasks],
    selectedIds: state.selectedIds.filter(id =>
      tasks.some(task => task.id === id),
    ),
    load: { kind: 'ready', loadedAt: Date.now() },
  }));
}
~~~

`RemoteBoardStoreInstance` là tên kiểu minh họa; khi tách helper khỏi store, có thể khai báo:

~~~ts
import { RemoteBoardStore } from './remote-board.store';

type RemoteBoardStoreInstance = InstanceType<typeof RemoteBoardStore>;
~~~

Đoạn code nêu rõ hai bước:

1. **Có được phép commit?** So `requestId`/trạng thái operation.
2. **Commit như thế nào?** Tạo immutable next values và patch đúng fields.

### 18.2. Lưu ý race giữa check và patch?

Với JavaScript đồng bộ, đoạn check rồi patch liên tiếp trong cùng lượt chạy không có `await` ở giữa nên bình thường không bị interleave bởi callback async khác. Nhưng nếu có `await` giữa hai bước, phải kiểm tra lại request ID hoặc đưa validation phù hợp vào updater/owner.

### 18.3. Không đặt timestamp trong computed để đo freshness

~~~ts
// Không dùng computed như timer:
readonly isFresh = computed(() =>
  Date.now() - store.load().loadedAt < 30_000,
);
~~~

Nếu chỉ `Date.now()` thay đổi mà Signal dependency không đổi, computed không tự chạy lại khi hết hạn. Cần clock/tick Signal hoặc freshness check tại thời điểm command, và test bằng injectable clock.

## 19. Cập nhật lạc quan và rollback phải bảo vệ bản mới hơn

Một số UI muốn hiển thị checkbox Done ngay khi user nhấn trước khi server trả response. Đó là **optimistic update**.

Timeline nguy hiểm:

~~~text
t0: task A.done = false
t1: user toggle A -> client patch done=true, PATCH1 pending
t2: user toggle A -> client patch done=false, PATCH2 pending
t3: PATCH2 thành công
t4: PATCH1 thất bại
t5: rollback snapshot từ PATCH1 -> done=false hoặc trạng thái cũ
    có thể vô tình ghi sai nếu snapshot/operation khác.
~~~

Cũng có thể server nhận hai PATCH đảo thứ tự; client cuối cùng đúng nhưng server cuối cùng sai.

### 19.1. Mô hình operation state theo ID

~~~ts
type SaveState =
  | {
      kind: 'saving';
      operationId: number;
      submittedDone: boolean;
    }
  | {
      kind: 'error';
      message: string;
    };
~~~

Một map `savingById: Record<string, SaveState>` giúp hai task khác nhau lưu độc lập. Khi success/failure về, chỉ áp dụng nếu `operationId` đang hiệu lực.

### 19.2. Một phương thức patch có guard operation

~~~ts
// Phần mở rộng riêng để minh họa theo dõi một thao tác.
interface SaveTrackingState {
  readonly savingById: Readonly<Record<string, SaveState>>;
}

export const TaskSaveTrackingStore = signalStore(
  { providedIn: 'root' },
  withState<SaveTrackingState>({ savingById: {} }),

  withMethods(store => ({
    beginSave(
      taskId: string,
      operationId: number,
      submittedDone: boolean,
    ): boolean {
      if (store.savingById()[taskId]?.kind === 'saving') {
        return false;
      }

      patchState(store, state => ({
        savingById: {
          ...state.savingById,
          [taskId]: {
            kind: 'saving',
            operationId,
            submittedDone,
          },
        },
      }));

      return true;
    },

    acceptSaveSuccess(taskId: string, operationId: number): void {
      const operation = store.savingById()[taskId];

      if (
        operation?.kind !== 'saving' ||
        operation.operationId !== operationId
      ) {
        return;
      }

      patchState(store, state => {
        const { [taskId]: ignored, ...savingById } =
          state.savingById;

        return { savingById };
      });
    },
  })),
);
~~~

Đây là **một SignalStore mở rộng riêng**, giả định kiểu `SaveState` đã được định nghĩa ở mục 19.1 và import các helper `signalStore/withState/withMethods/patchState` từ `@ngrx/signals`. Nó minh họa cách **ghi operation state theo ID** và chỉ dọn đúng outcome còn hiệu lực. Để thực sự gửi PATCH, cần nối thêm API/Effect hoặc `rxMethod`, xử lý `error` và chuẩn hóa operation IDs trong một owner. Nó không thay thế `TaskBoardStore` lõi ở mục 12.

### 19.3. Đừng rollback toàn bộ array cũ

~~~ts
// Anti-pattern khi PATCH chỉ đổi một task:
patchState(store, {
  tasks: oldTasksSnapshotFromBeforeRequest,
});
~~~

Điều này có thể xóa những task được thêm mới hoặc thay đổi hợp lệ khác trong thời gian pending. Rollback nên đủ hẹp theo task ID và revision, đồng thời kiểm tra operation còn hiệu lực.

### 19.4. Server vẫn là nguồn xác nhận cuối

Operation ID client giúp tránh stale UI callback, nhưng không đủ đảm bảo thứ tự commit giữa nhiều tab/thiết bị. Sử dụng ETag/version/precondition hoặc idempotency theo hợp đồng backend cho dữ liệu quan trọng.

## 20. Khi nhiều field liên quan, chọn state machine rõ ràng

Một trường hợp dễ lỗi:

~~~ts
interface BadAsyncState {
  readonly loading: boolean;
  readonly failed: boolean;
  readonly items: readonly Task[];
}
~~~

Có thể xuất hiện `loading=true` và `failed=true` cùng lúc, không rõ ý nghĩa. Discriminated union cho `LoadState` tốt hơn.

### 20.1. Mô hình empty khác error

~~~ts
type TaskViewModel =
  | { kind: 'idle' }
  | { kind: 'loading'; staleTasks: readonly Task[] }
  | { kind: 'empty' }
  | { kind: 'ready'; tasks: readonly Task[] }
  | { kind: 'error'; message: string };
~~~

Dẫn xuất từ state:

~~~ts
function toViewModel(
  tasks: readonly Task[],
  load: LoadState,
): TaskViewModel {
  switch (load.kind) {
    case 'idle':
      return { kind: 'idle' };

    case 'loading':
      return { kind: 'loading', staleTasks: tasks };

    case 'error':
      return {
        kind: 'error',
        message: load.message,
      };

    case 'ready':
      return tasks.length === 0
        ? { kind: 'empty' }
        : { kind: 'ready', tasks };
  }
}
~~~

Đây là một hàm thuần, có thể dùng trong `computed`. Nó không gửi HTTP hoặc patch state.

### 20.2. Partial patch chỉ giữ phần nào nên giữ?

Khi chuyển `loading→error`, ví dụ RemoteBoardStore chỉ patch `load` và giữ `tasks` cũ; UI có thể hiển thị stale items kèm error. Nếu sản phẩm yêu cầu không hiển thị dữ liệu cũ do thay user/quyền, phải đồng thời patch `tasks:[]` và `selectedIds:[]`.

**Giữ root fields không đổi** là tính năng, nhưng cũng là **một lựa chọn nghiệp vụ**; không phải mọi response error nên giữ mọi dữ liệu cũ.

### 20.3. Một global loading flag cho các thao tác khác nhau

Nếu Board vừa GET danh sách vừa PATCH task, cờ `loading:boolean` chung không thể mô tả chính xác hai operation đồng thời. Tách `load` và `savingById` hoặc operation state tương ứng, không coi `patchState` nhiều lần như cách chữa thiếu mô hình.

## 21. Khi nào dùng `withEntities` thay vì tự `map` mảng?

Nếu dữ liệu có hàng nghìn tasks, thường xuyên tìm theo ID và cập nhật từng entity, package `@ngrx/signals/entities` hỗ trợ normalized entity features/updaters cho SignalStore. Nguyên tắc bất biến **không thay đổi**, chỉ thay cách viết phép update.

Mẫu ý tưởng với API hiện đại:

~~~ts
import {
  signalStore,
  withMethods,
  patchState,
} from '@ngrx/signals';
import {
  withEntities,
  addEntity,
  updateEntity,
  removeEntity,
} from '@ngrx/signals/entities';

export const TaskEntityStore = signalStore(
  { providedIn: 'root' },
  withEntities<Task>(),

  withMethods(store => ({
    add(task: Task): void {
      patchState(store, addEntity(task));
    },

    rename(id: string, title: string): void {
      patchState(store, updateEntity({
        id,
        changes: { title },
      }));
    },

    remove(id: string): void {
      patchState(store, removeEntity(id));
    },
  })),
);
~~~

### 21.1. Ngữ nghĩa khác nhau của `patchState` khi dùng updater feature

`patchState` có thể nhận các state updaters như `addEntity(...)` hoặc `updateEntity(...)`. Những updater này biết cấu trúc normalized entity state do `withEntities` cung cấp. Nhưng **chúng vẫn là cập nhật state đồng bộ**, không phải lệnh HTTP và không tự xác thực việc server đã lưu.

### 21.2. Không dùng entity updater để sửa nested object thiếu bất biến

Nếu entity Task có `details.labels` lồng nhau, patch:

~~~ts
patchState(store, updateEntity({
  id,
  changes: {
    details: {
      ...existing.details,
      labels: [...existing.details.labels, 'urgent'],
    },
  },
}));
~~~

vẫn cần clone đúng object nested. Entity update không có quyền giả định deep merge toàn bộ domain object.

### 21.3. Entity state không phải cache theo query

`entities`/`ids` giúp lookup và cập nhật theo ID, nhưng chưa biết query/page/filter nào đã được tải hoặc TTL. Nếu dữ liệu server phân trang, cần thêm query-key/status/invalidation theo scope, thay vì nghĩ `withEntities` tự lưu cache API.

### 21.4. Khi nào mảng là đủ?

Với Task Board vừa phải, duyệt mảng bằng `map/filter` vẫn đơn giản và dễ test. Thêm Entity Store nếu nhu cầu lookup/update/shared entity thực sự đáng giá, không phải vì mọi method bắt buộc phải dùng entity adapter.


## 22. Test đồng bộ: không mutation, không mất field và đúng reference

Để kiểm thử đúng tính bất biến, **không chỉ assert giá trị sau patch**. Cần giữ snapshot/reference trước, rồi kiểm tra state cũ vẫn nguyên vẹn.

Ví dụ dùng Jasmine cùng Angular TestBed:

~~~ts
// task-board.store.spec.ts
import { TestBed } from '@angular/core/testing';
import { TaskBoardStore } from './task-board.store';
import { Task } from './board.models';

const angularTask: Task = {
  id: 't1',
  title: 'Học Angular Signals',
  done: false,
  details: {
    priority: 'normal',
    labels: ['angular'],
  },
};

const rxjsTask: Task = {
  id: 't2',
  title: 'Luyện RxJS',
  done: true,
  details: {
    priority: 'high',
    labels: ['rxjs'],
  },
};

function createStore() {
  TestBed.configureTestingModule({});
  return TestBed.inject(TaskBoardStore);
}
~~~

Mỗi `it` trong một file Jasmine thường chạy trong TestBed được reset giữa test theo cấu hình Angular testing mặc định. Không để một `TaskBoardStore` root từ test trước ảnh hưởng test sau.

### 22.1. Patch một field nested vẫn giữ các field còn lại

~~~ts
it('đổi filter.term giữ showDone, sortBy và tasks', () => {
  const store = createStore();

  store.addTask(angularTask);
  store.setSortBy('priority');
  store.setShowDone(true);

  const filterBefore = store.filter();
  const tasksBefore = store.tasks();
  const selectedBefore = store.selectedIds();

  store.setTerm('Signals');

  expect(store.filter()).toEqual({
    term: 'Signals',
    showDone: true,
    sortBy: 'priority',
  });

  // Object filter mới vì term đã đổi.
  expect(store.filter()).not.toBe(filterBefore);

  // Chỉ filter đổi; không clone nhánh không liên quan.
  expect(store.tasks()).toBe(tasksBefore);
  expect(store.selectedIds()).toBe(selectedBefore);

  // Snapshot trước vẫn còn term cũ.
  expect(filterBefore.term).toBe('');
});
~~~

Nếu method chỉ patch `filter:{term:'Signals'}`, test phát hiện `showDone/sortBy` biến mất.

### 22.2. Toggle một Task không mutate Task cũ hoặc Task khác

~~~ts
it('toggleDone thay đúng Task theo ID', () => {
  const store = createStore();

  store.addTask(angularTask);
  store.addTask(rxjsTask);

  const oldArray = store.tasks();
  const oldTask1 = oldArray[0];
  const oldTask2 = oldArray[1];

  store.toggleDone('t1');

  const nextArray = store.tasks();
  const nextTask1 = nextArray[0];
  const nextTask2 = nextArray[1];

  expect(nextArray).not.toBe(oldArray);
  expect(nextTask1).not.toBe(oldTask1);
  expect(nextTask1.done).toBe(true);

  // Task khác không bị clone vô cớ.
  expect(nextTask2).toBe(oldTask2);

  // State trước không bị mutate.
  expect(oldTask1.done).toBe(false);
  expect(oldArray[0].done).toBe(false);
});
~~~

Điểm mạnh của test là đo cả **identity** và nội dung. Nếu chỉ kiểm tra `nextTask1.done===true`, code mutate tại chỗ vẫn có thể vượt qua test.

### 22.3. Patch nested `details.labels` clone đúng ba cấp

~~~ts
it('addLabel giữ nested snapshot bất biến', () => {
  const store = createStore();
  store.addTask(angularTask);

  const oldArray = store.tasks();
  const oldTask = oldArray[0];
  const oldDetails = oldTask.details;
  const oldLabels = oldDetails.labels;

  store.addLabel('t1', 'urgent');

  const nextTask = store.tasks()[0];

  expect(store.tasks()).not.toBe(oldArray);
  expect(nextTask).not.toBe(oldTask);
  expect(nextTask.details).not.toBe(oldDetails);
  expect(nextTask.details.labels).not.toBe(oldLabels);

  expect(nextTask.details.labels)
    .toEqual(['angular', 'urgent']);

  expect(oldLabels).toEqual(['angular']);
  expect(oldDetails.labels).toBe(oldLabels);
});
~~~

Dù mảng `tasks` mới, việc giữ `details` cũ rồi `push` vào `labels` sẽ làm test snapshot thất bại.

### 22.4. Một patch xóa Task và dọn selection

~~~ts
it('removeTask dọn cả tasks và selectedIds', () => {
  const store = createStore();

  store.addTask(angularTask);
  store.addTask(rxjsTask);
  store.toggleSelected('t1');
  store.toggleSelected('t2');

  expect(store.selectedIds()).toEqual(['t1', 't2']);

  const before = store.tasks();

  store.removeTask('t1');

  expect(store.tasks().map(task => task.id)).toEqual(['t2']);
  expect(store.selectedIds()).toEqual(['t2']);
  expect(before.map(task => task.id)).toEqual(['t1', 't2']);
  expect(store.selectedCount()).toBe(1);
});
~~~

Test xác minh hai slice liên quan được chuyển trạng thái nhất quán. Không dựa vào thứ tự `effect` nào để “dọn selection sau”.

## 23. Test no-op và computed: không patch vô cớ

### 23.1. ID không tồn tại giữ reference hiện hành

~~~ts
it('toggle ID không có không tạo array mới', () => {
  const store = createStore();
  store.addTask(angularTask);

  const before = store.tasks();

  store.toggleDone('unknown');
  store.removeTask('unknown');
  store.setPriority('unknown', 'high');

  expect(store.tasks()).toBe(before);
});
~~~

### 23.2. Cập nhật cùng value không đổi filter reference

~~~ts
it('setTerm giá trị cũ là no-op', () => {
  const store = createStore();

  store.setTerm('Angular');
  const previous = store.filter();

  store.setTerm('Angular');

  expect(store.filter()).toBe(previous);
});
~~~

### 23.3. Duplicate label và Task ID phải tuân theo policy

~~~ts
it('không thêm ID hoặc label trùng', () => {
  const store = createStore();

  expect(store.addTask(angularTask)).toBe(true);
  const tasksAfterFirst = store.tasks();

  expect(store.addTask(angularTask)).toBe(false);
  expect(store.tasks()).toBe(tasksAfterFirst);

  store.addLabel('t1', 'urgent');
  const tasksAfterLabel = store.tasks();

  store.addLabel('t1', 'urgent');

  expect(store.tasks()).toBe(tasksAfterLabel);
  expect(store.tasks()[0].details.labels)
    .toEqual(['angular', 'urgent']);
});
~~~

Trong demo, duplicate là no-op/trả false; domain thật có thể cần một lỗi hiển thị thay vì im lặng. Test phải khớp **hợp đồng method đã thiết kế**.

### 23.4. Computed chỉ dẫn xuất từ state nguồn

~~~ts
it('completedCount và visibleTasks cập nhật đúng', () => {
  const store = createStore();

  store.addTask(angularTask);
  store.addTask(rxjsTask);

  // Mặc định ẩn task done.
  expect(store.completedCount()).toBe(1);
  expect(store.visibleTasks().map(task => task.id))
    .toEqual(['t1']);

  store.setShowDone(true);

  expect(store.visibleTasks().map(task => task.id))
    .toEqual(['t1', 't2']);

  store.setTerm('RxJS');

  expect(store.visibleTasks().map(task => task.id))
    .toEqual(['t2']);

  store.toggleDone('t2');

  expect(store.completedCount()).toBe(0);
});
~~~

### 23.5. Selector/computed không có quyền sửa dữ liệu

Khi `visibleTasks` trả mảng mới đã sort, test có thể kiểm tra thứ tự `tasks` nguồn không bị đổi:

~~~ts
it('sort trong computed không mutate tasks nguồn', () => {
  const store = createStore();

  store.addTask(rxjsTask);
  store.addTask(angularTask);

  const before = store.tasks();
  const idsBefore = before.map(task => task.id);

  store.setSortBy('title');
  expect(store.visibleTasks().map(task => task.id))
    .toEqual(['t1']); // t2 đang done nên bị ẩn.

  store.setShowDone(true);
  expect(store.visibleTasks().map(task => task.id))
    .toEqual(['t1', 't2']);

  expect(store.tasks()).toBe(before);
  expect(store.tasks().map(task => task.id)).toEqual(idsBefore);
});
~~~

Test này kiểm tra **view sort** không trở thành mutation của collection nguồn.

## 24. Test Angular component: UI gửi method, không tự mutate

Các test Store là unit tests cho state API. Một test DOM đơn giản chứng minh component đọc Signals và các events gọi methods đúng:

~~~ts
import { TestBed } from '@angular/core/testing';
import { TaskBoardComponent } from './task-board.component';
import { TaskBoardStore } from './task-board.store';

it('ô filter cập nhật Store và danh sách hiển thị', () => {
  TestBed.configureTestingModule({
    imports: [TaskBoardComponent],
  });

  const fixture = TestBed.createComponent(TaskBoardComponent);
  const store = TestBed.inject(TaskBoardStore);

  store.addTask(angularTask);
  store.addTask(rxjsTask);

  fixture.detectChanges();

  const input: HTMLInputElement =
    fixture.nativeElement.querySelector('#filter-term');

  input.value = 'Signals';
  input.dispatchEvent(new Event('input'));
  fixture.detectChanges();

  expect(store.filter().term).toBe('Signals');

  const text = fixture.nativeElement.textContent as string;
  expect(text).toContain('Học Angular Signals');
  expect(text).not.toContain('Luyện RxJS');

  fixture.destroy();
});
~~~

Test không cần spy vào hàm `patchState` nội bộ. Hợp đồng public là “nhập filter → state filter thay đổi → view dùng computed thấy kết quả”.

### 24.1. Draft tạo Task vẫn thuộc component

~~~ts
it('input thêm Task là draft trước khi nhấn Thêm', () => {
  TestBed.configureTestingModule({
    imports: [TaskBoardComponent],
  });

  const fixture = TestBed.createComponent(TaskBoardComponent);
  const store = TestBed.inject(TaskBoardStore);
  fixture.detectChanges();

  const input: HTMLInputElement =
    fixture.nativeElement.querySelector('#new-task-title');

  input.value = 'Viết bài kiểm thử';
  input.dispatchEvent(new Event('input'));
  fixture.detectChanges();

  expect(store.tasks()).toEqual([]);

  const buttons: HTMLButtonElement[] =
    Array.from(fixture.nativeElement.querySelectorAll('button'));
  const addButton = buttons.find(button =>
    button.textContent?.trim() === 'Thêm',
  );

  expect(addButton).toBeDefined();
  addButton!.click();
  fixture.detectChanges();

  expect(store.tasks().length).toBe(1);
  expect(store.tasks()[0].title).toBe('Viết bài kiểm thử');
  expect(input.value).toBe('');

  fixture.destroy();
});
~~~

Mục tiêu test là phân biệt **draft đang nhập** và **dữ liệu đã được commit vào SignalStore**. Nếu dự án dùng strict TypeScript, có thể type query buttons/handle null rõ ràng hơn; test minh họa cách kiểm tra behavior, không yêu cầu mọi form đều xử lý bằng DOM query thô.

### 24.2. OnPush và state reference

Một SignalStore với immutable updates giúp Angular theo dõi state mà component đọc qua Signals. Nhưng test chỉ nên assert DOM sau khi change detection chạy, không giả định internals về số vòng render mà framework không cam kết.

## 25. Test async: GET mới hủy GET cũ

`RemoteBoardStore` ở mục 16 sử dụng `rxMethod<void>` và `switchMap`. Để chứng minh cancellation, dùng HttpTestingController.

~~~ts
// remote-board.store.spec.ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { RemoteBoardStore } from './remote-board.store';

function configureRemoteStoreTest() {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  return {
    store: TestBed.inject(RemoteBoardStore),
    http: TestBed.inject(HttpTestingController),
  };
}
~~~

### 25.1. Hai GET, chỉ response B được commit

~~~ts
it('loadAll mới hủy GET cũ và nhận kết quả mới', () => {
  const { store, http } = configureRemoteStoreTest();

  store.loadAll();

  const requestA = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/tasks',
  );

  expect(store.load().kind).toBe('loading');

  store.loadAll();

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne(req =>
    req.method === 'GET' &&
    req.url === '/api/tasks',
  );

  requestB.flush([
    {
      id: 't2',
      title: 'Làm phần B',
      done: false,
      details: {
        priority: 'normal',
        labels: [],
      },
    },
  ]);

  expect(store.tasks().map(task => task.id))
    .toEqual(['t2']);

  expect(store.load().kind).toBe('ready');
  expect(store.taskCount()).toBe(1);

  http.verify({ ignoreCancelled: true });
});
~~~

**Chú ý:** `requestA.cancelled` chứng minh phía client unsubscribe. Nó không chứng minh server không nhận A.

### 25.2. GET lỗi rồi thử lại vẫn hoạt động

~~~ts
it('lỗi HTTP không kết thúc rxMethod', () => {
  const { store, http } = configureRemoteStoreTest();

  store.loadAll();

  const failed = http.expectOne('/api/tasks');

  failed.flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable',
  });

  expect(store.load()).toEqual({
    kind: 'error',
    message: 'Không tải được công việc.',
  });

  store.loadAll();

  const recovered = http.expectOne('/api/tasks');

  recovered.flush([]);

  expect(store.load().kind).toBe('ready');
  expect(store.tasks()).toEqual([]);
  expect(store.taskCount()).toBe(0);

  http.verify();
});
~~~

Lỗi GET không được trình bày như “danh sách rỗng hợp lệ”: `error` khác `ready` với `tasks=[]`.

### 25.3. Response server được clone ở boundary

~~~ts
it('không giữ reference labels mutable từ response', () => {
  const { store, http } = configureRemoteStoreTest();

  store.loadAll();

  const task = {
    id: 't1',
    title: 'Làm bài',
    done: false,
    details: {
      priority: 'normal' as const,
      labels: ['angular'],
    },
  };

  http.expectOne('/api/tasks').flush([task]);

  const fromStore = store.tasks()[0];

  expect(fromStore).not.toBe(task);
  expect(fromStore.details).not.toBe(task.details);
  expect(fromStore.details.labels).not.toBe(task.details.labels);
  expect(fromStore.details.labels).toEqual(['angular']);

  http.verify();
});
~~~

Test này minh họa boundary copy theo code `cloneServerTask`. Trong production, không cần deep clone mọi response nếu dữ liệu đã immutable, nhưng các object mutable từ nguồn ngoài phải được kiểm soát.

## 26. Test async: stale response, mutation và giả định về backend

Chỉ `requestId` cho GET không chống được GET snapshot cũ ghi đè local edit nếu hai thao tác khác loại chạy đồng thời.

### 26.1. Ví dụ phản chứng

~~~text
RemoteBoardStore loadAll() bắt đầu GET (server snapshot A).
User sửa một task locally ở một method khác.
GET thành công sau đó patch tasks = snapshot A.

=> Local edit bị ghi đè nếu chưa có reconcile policy.
~~~

Không nên viết một test khẳng định “`switchMap` bảo vệ mọi local edit” — điều đó không đúng. Muốn bảo vệ, cần thay thiết kế và test theo rule cụ thể.

### 26.2. Mô hình giữ revision cục bộ

Một phương án nếu domain cho phép local edits:

~~~ts
interface RevisionState {
  readonly localRevision: number;
  readonly tasks: readonly Task[];
}
~~~

Khi mutate local:

~~~ts
patchState(store, state => ({
  tasks: /* next immutable tasks */,
  localRevision: state.localRevision + 1,
}));
~~~

Khi bắt đầu GET, nhớ `revisionAtStart`; khi response về, nếu revision hiện tại khác, đừng thay cả `tasks` bằng snapshot cũ một cách mù quáng. Có thể revalidate, merge theo ID hoặc báo conflict tùy nghiệp vụ.

### 26.3. Giới hạn của revision

Một counter local giúp biết **đã có thay đổi kể từ khi GET bắt đầu**, nhưng không chứng minh dữ liệu server nào mới hơn khi có nhiều tab hoặc user khác. Dữ liệu quan trọng vẫn cần server version, ETag hoặc optimistic concurrency.

### 26.4. Test phải chứng minh chính sách được chọn

Nếu policy là “không cho sửa trong lúc GET”, test nút edit disabled/loading và method từ chối command. Nếu policy là “giữ local edits”, test edit sau lúc GET bắt đầu rồi flush GET cũ, assert edit không bị mất. Không gán chung kỳ vọng cho mọi app.

## 27. Test không có một bản ghi trùng và selection đúng sau xóa

Cập nhật một phần với array rất dễ vi phạm invariant nếu nhiều methods cùng thay dữ liệu.

### 27.1. Bảng invariants

| Invariant | Bảo vệ ở đâu? | Test nào? |
| --- | --- | --- |
| Task IDs duy nhất | `addTask` kiểm tra ID | Add duplicate trả false |
| Task ID không rỗng | Validation đầu vào | Add ID rỗng không patch |
| Label không lặp trong một Task | `addLabel` guard | Add cùng label hai lần |
| `selectedIds` không có ID trùng | `toggleSelected` | Toggle nhiều lần |
| `selectedIds` chỉ trỏ Task tồn tại | `toggleSelected`/`removeTask`/HTTP reconcile | Xóa selected Task |
| Không mutation state cũ | Spread đúng mỗi cấp | So references và snapshot |
| Count dẫn xuất luôn đúng | `withComputed` | Toggle done/selection |
| GET hiện hành thắng GET cũ | `switchMap` + `requestId` | Test cancelled B wins |
| Error GET không làm mất luồng command | Inner `tapResponse` | Error rồi retry |

### 27.2. Test toggleSelected idempotency theo semantics toggle

~~~ts
it('toggleSelected không tạo ID trùng', () => {
  const store = createStore();
  store.addTask(angularTask);

  store.toggleSelected('t1');
  expect(store.selectedIds()).toEqual(['t1']);

  store.toggleSelected('t1');
  expect(store.selectedIds()).toEqual([]);

  store.toggleSelected('t1');
  expect(store.selectedIds()).toEqual(['t1']);

  const unique = new Set(store.selectedIds());
  expect(unique.size).toBe(store.selectedIds().length);
});
~~~

`toggleSelected` là lệnh đổi trạng thái, không phải `selectOnce`. Hai lần toggle có ý nghĩa khác với gửi hai lần “set selected=true”; chọn API theo semantics và dùng test làm rõ.


## 28. Những anti-pattern dễ gặp khi dùng `patchState`

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| Nghĩ patch root là deep merge | Mất field nested không được cung cấp | Copy object nested bằng spread đúng cấp |
| `store.tasks().push(task)` | Mutate state cũ, Signal có thể không báo đổi | `patchState(store,state=>({tasks:[...state.tasks,task]}))` |
| Clone array rồi mutate phần tử cũ | Snapshot cũ bị sửa ngầm | `map` trả object item mới |
| Clone outer object nhưng mutate nested object | Reference con vẫn là object cũ | Clone từng cấp trên đường dẫn |
| `sort` trực tiếp trên mảng của state | Thứ tự state nguồn bị mutate | `[...items].sort(...)` hoặc computed |
| `Object.assign(store.filter(), changes)` | Thay object hiện hành tại chỗ | `filter:{...state.filter,...changes}` |
| Patch một object nested thiếu field | Mất `showDone/sortBy`, runtime lỗi | Trải field cũ và patch rõ |
| Dùng `as any` để ép patch sai type | Compiler không còn bảo vệ | Hoàn chỉnh model và payload |
| Dùng snapshot `tasks` trước `await` | Ghi đè cập nhật mới | Updater đọc state tại commit |
| Tin updater giải quyết mọi race HTTP | Response cũ vẫn có thể được chấp nhận | Request/operation ID và version policy |
| Tách hai patch cho một transition | Consumer có thể thấy trạng thái trung gian | Patch nhiều field cùng lúc |
| Patch khi giá trị không đổi | Reference mới gây recomputation | No-op guard trước patch |
| Patch clone cả root/nhiều nhánh không cần | Mất structural sharing | Chỉ thay slice cần sửa |
| Dùng `effect` copy derived count sang state | Hai nguồn sự thật, vòng update | `withComputed` |
| Gọi HTTP từ computed | Side effect phụ thuộc tần suất đọc | `rxMethod`/service/command |
| `subscribe` GET trong mỗi method không teardown | Response cũ ghi đè; leak | `switchMap` và lifecycle phù hợp |
| `finalize` A luôn set idle khi B đang tải | Race loading state | Guard request ID / patch outcome đúng lượt |
| Dùng `switchMap` cho mọi POST/PUT | Cancel client không rollback server | Chọn concurrency theo command |
| Một `loading` cho GET và nhiều PATCH | Nút/row hiển thị sai | Operation status riêng |
| Lưu cả entity nguồn và bản copy writable | Dữ liệu lệch nhau | Read-only Signal, draft tách nghĩa |
| Copy object HTTP ngoài trust boundary rồi tiếp tục mutate | State bị thay từ bên ngoài | Immutable contract/snapshot ở boundary |
| Dùng `JSON.parse(JSON.stringify(...))` cho mọi patch | Mất kiểu, clone rộng, tốn CPU | Copy đúng đường dẫn thay đổi |
| Dùng `withEntities` rồi quên nested immutable | Deep mutation vẫn tồn tại | `changes` chứa nested object mới |
| Nghĩ Store là nguồn thẩm quyền server | Quyền và version có thể bị giả mạo | Backend kiểm tra, reconcile response |
| Root SignalStore giữ state của user cũ | State leak qua session | Reset/cô lập owner khi logout |

### 28.1. Sự khác nhau giữa lỗi “không thấy đổi” và “mất dữ liệu”

**Mutation tại chỗ** khiến Signals/derived state có thể không thấy một identity mới đáng theo dõi:

~~~ts
const oldTask = store.tasks()[0];
(oldTask as any).done = true; // State cũ bị mutate.
~~~

**Shallow replacement sai** lại khiến data biến mất:

~~~ts
patchState(store, {
  filter: { term: 'angular' } as FilterState,
});
~~~

Hai lỗi có nguyên nhân khác nhau: một lỗi **không tạo identity mới đúng**, một lỗi **không bảo tồn nested fields**.

### 28.2. Cách review một patch nhiều cấp

Đọc đường dẫn đang sửa, ví dụ `tasks[i].details.labels`, rồi liệt kê các lớp:

~~~text
Root field: tasks     -> array mới.
Element:     tasks[i]  -> object Task mới.
Nested:      details   -> object details mới.
Leaf:        labels    -> array mới.
Sibling tasks[j]      -> giữ reference.
Other root fields     -> giữ reference.
~~~

Nếu thiếu một lớp clone mà lại mutate lớp đó, state trước có thể bị thay đổi.

### 28.3. Tối ưu không đồng nghĩa clone tất cả

Cách clone sâu toàn bộ root state trước mỗi patch sẽ tránh một số mutation nhưng tạo rất nhiều reference mới, gây tốn CPU, memory và recomputation. **Structural sharing** chính là ưu điểm của immutable update có chủ đích: nhánh không đổi vẫn được tái sử dụng.

## 29. Checklist trước khi chấp nhận một partial update

1. **State field nào thay đổi?** Cụ thể `filter`, `tasks` hay `selectedIds`?
2. **Có object nested không?** `patchState` không tự deep-merge.
3. **Đã giữ những field nested không đổi chưa?** Dùng spread đúng cấp.
4. **Đã clone array và item đúng đường dẫn chưa?**
5. **Có lệnh mutating array/map/set không?** `push/splice/sort/add/set` cần dùng trên bản sao.
6. **Các nhánh không đổi có giữ cùng reference không?**
7. **Đã dùng `readonly` trong model để giảm mutation nhầm chưa?**
8. **Method có guard ID không tồn tại/duplicate/no-op không?**
9. **Task ID có ổn định không?** Không dùng index sau sort/filter.
10. **Có nhiều field bắt buộc luôn nhất quán không?** Patch trong cùng một updater.
11. **Computed value có bị lưu thành writable field thứ hai không?**
12. **Có đọc snapshot state trước `await` không?** Nếu có, kiểm tra nguy cơ stale.
13. **HTTP response có request/operation ID hoặc version để quyết định được phép commit không?**
14. **GET mới có cần hủy GET cũ không?** `switchMap` đặt đúng scope?
15. **POST/PATCH có idempotency/concurrency phù hợp không?**
16. **Có dùng `finalize` ghi loading state vô điều kiện không?**
17. **Lỗi HTTP có được biểu diễn riêng với kết quả rỗng không?**
18. **Thao tác local UI có thật sự cần đưa vào root SignalStore không?**
19. **State có dữ liệu nhạy cảm không?** Có reset/cô lập theo user session?
20. **Có logic đồng bộ hai chiều giữa Store và WritableSignal khác không?**
21. **Với collection lớn, `withEntities` có đáng dùng hơn array map không?**
22. **Có cần cache theo query/TTL riêng không?** Entity state không tự giải quyết.
23. **Unit test có assert old snapshot không mutate không?**
24. **Test có đo identity nhánh đổi và nhánh không đổi không?**
25. **No-op có giữ reference, không gọi patch vô ích không?**
26. **Test có kiểm tra computed và DOM hiển thị không?**
27. **Test HTTP có kiểm tra cancel/error/retry và request count không?**
28. **Có test user logout/destroy owner khi lifecycle là một phần yêu cầu không?**

### 29.1. Ma trận kiểm thử tối thiểu

| Thao tác | Kết quả cần quan sát | Điều không được xảy ra |
| --- | --- | --- |
| `setTerm('angular')` | Term đổi; showDone/sortBy giữ nguyên | Filter field khác mất |
| `setTerm(same)` | No-op | Clone filter thừa |
| `toggleDone(t1)` | t1 clone, done đổi | t2 bị clone/mutate |
| `addLabel(t1,'urgent')` | Clone tasks→task→details→labels | Mutate labels cũ |
| `addLabel(t1,same)` | No-op | Label trùng |
| `addTask(duplicate)` | Bị từ chối | Hai Task cùng ID |
| `removeTask(selected t1)` | Task và selection cùng dọn | selected ID mồ côi |
| `setSortBy('priority')` | Visible order đổi | tasks source bị sort |
| GET A rồi GET B | A unsubscribe; B được commit | A ghi đè B |
| GET trả `[]` | Ready, count 0 | Bị hiểu nhầm là error |
| GET lỗi rồi retry | Error rồi ready | rxMethod không nhận nữa |
| PATCH cùng ID pending | Theo guard: không gửi duplicate | Chỉ reducer guard nhưng vẫn HTTP |
| Response PATCH cũ | Bị bỏ/được reconcile theo policy | Ghi lùi state mới |
| Destroy view | UI subscription dọn đúng owner | Rò rỉ callback trong view |
| Logout/chuyển user | Dữ liệu phiên trước bị clear | Cross-session stale data |

## 30. Bài tập tự luyện

**Bài 1 — Patch nông.** State có `filter={term:'angular',showDone:true,sortBy:'priority'}`. Viết một patch chỉ thay `term='rxjs'` và giữ đúng hai field còn lại.

**Bài 2 — Nhận diện mutation.** Một developer viết `const next=[...store.tasks()]; next[0].done=true; patchState(store,{tasks:next});`. Vì sao điều này **chưa** bất biến dù mảng đã clone? Viết cách sửa bằng `map`.

**Bài 3 — Cập nhật nested labels.** Với `tasks[i].details.labels`, thêm nhãn `urgent` mà không mutate snapshot. Nêu đủ các object/array cần tạo mới.

**Bài 4 — No-op guard.** Method `removeTask('not-exist')` hiện vẫn chạy `filter` tạo array mới. Thêm guard để giữ reference cũ.

**Bài 5 — Structural sharing.** State có Task A và B. Chỉ đổi priority của A. So sánh bằng `toBe` những reference nào phải đổi và reference nào nên giữ nguyên.

**Bài 6 — Một transition.** Khi xóa Task A đã được chọn, sửa `tasks` và `selectedIds` trong một `patchState`. Vì sao hai patch riêng có thể gây vấn đề?

**Bài 7 — Computed hay writable?** Store đang có `tasks` và `completedCount` đều writable, method thêm Task quên tăng count. Refactor sang `withComputed`.

**Bài 8 — Sort mảng.** Code hiện tại gọi `store.tasks().sort(compare)` khi user đổi sort mode. Viết phương án chỉ sort view bằng `computed`, không đổi source array.

**Bài 9 — Updater sau await.** Một hàm đọc `const snapshot=store.tasks()`, chờ Promise rồi patch `tasks:[...snapshot,newTask]`. Dùng timeline A/B/C chứng minh mất cập nhật; sửa bằng functional updater tại commit.

**Bài 10 — Update cùng value.** Vì sao `patchState(store, {filter:{...store.filter(),term:oldTerm}})` không nguy hiểm về logic như mutation nhưng có thể kém hiệu quả? Đề xuất no-op guard.

**Bài 11 — GET response lỗi thời.** GET A bắt đầu, GET B bắt đầu sau, A về cuối. Thiết kế `rxMethod` với `switchMap` và guard request ID; test `HttpTestingController` phải assert gì?

**Bài 12 — Finalize race.** `finalize(() => patchState(store,{load:{kind:'idle'}}))` ở GET A có thể gây vấn đề gì khi B đã loading? Nêu giải pháp.

**Bài 13 — GET và local edit.** Trong lúc GET snapshot pending, user toggle Task b1 thành done=true, rồi GET trả done=false. `switchMap` đã đủ bảo vệ edit chưa? Đề xuất policy cụ thể.

**Bài 14 — POST/PATCH command.** Hai request đổi cùng Task được gửi gần nhau. Vì sao cancel ở client không phải rollback? Nêu một chiến lược queue/single-flight hoặc operation ID cùng version server.

**Bài 15 — Trạng thái theo thao tác.** App vừa GET list vừa PATCH Task A và Task B. Vì sao một `loading:boolean` là không đủ? Hãy đề xuất LoadState và `savingById`.

**Bài 16 — Trust boundary.** Backend trả Task có nested `details.labels`. Vì sao clone array ngoài cùng đôi khi chưa đủ nếu adapter khác vẫn giữ reference tới object con? Viết `copyTask`.

**Bài 17 — NgRx SignalStore vs NgRx Store.** Phân biệt `patchState` trong SignalStore với NgRx Store action/reducer về cách tổ chức command, truy vết và state transition. Cả hai phải tuân thủ nguyên tắc bất biến như thế nào?

**Bài 18 — withEntities.** Với 50.000 tasks cần update theo ID, khi nào `withEntities` có lợi? `updateEntity` có tự deep-merge `details.labels` hoặc giải quyết conflict HTTP không?

**Bài 19 — Form draft.** Người dùng mở dialog chỉnh Task A, nhập tiêu đề mới nhưng chưa Save; server đẩy title khác. Nên giữ input draft ở đâu và tránh ghi đè thế nào?

**Bài 20 — Viết test.** Hoàn thiện một test kiểm tra `addLabel` clone đúng 4 lớp tham chiếu, `removeTask` dọn selection và GET error → retry vẫn hoạt động.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `patchState(store,state=>({filter:{...state.filter,term:'rxjs'}}))`. Không thay `showDone/sortBy`.
2. `next[0]` vẫn trỏ tới Task cũ. Dùng `tasks:state.tasks.map(t=>t.id===id?{...t,done:true}:t)`.
3. Tạo array tasks mới, Task mới, details mới và labels mới; những Task khác giữ reference.
4. Nếu `!store.tasks().some(t=>t.id===id)` thì return trước khi gọi patch.
5. `tasks`, Task A và `details` của A đổi nếu priority đổi; Task B cùng reference; `selectedIds`/`load` cùng reference.
6. Hai patch riêng có thể tạo trạng thái trung gian: Task đã xóa nhưng selected ID vẫn còn. Một updater trả cả hai fields.
7. `completedCount:computed(()=>tasks().filter(t=>t.done).length)`, không lưu count writable.
8. `computed(()=>[...tasks()].sort(compare))`; sort phải chạy trên bản sao, phụ thuộc sort mode Signal.
9. T0=[A], snapshot=[A], thêm B, Promise resolve rồi ghi [A,C] làm mất B. Sau await dùng `patchState(store,state=>({tasks:[...state.tasks,C]}))` kèm guard ID.
10. Patch tạo object filter mới dù term không đổi; kiểm tra `if(store.filter().term===term)return` để tránh recomputation.
11. GET B hủy subscription A; test `requestA.cancelled===true`, response B cập nhật state, A không ghi đè. Request ID guard bảo vệ outcome không hiệu lực.
12. Cleanup của A có thể ghi idle khi B đang chờ. Chỉ patch status khi operation ID còn hiện hành; tránh finalize unconditional.
13. Chưa đủ: switchMap chỉ so giữa các GET trong cùng stream. Có thể cấm edit lúc loading, dùng local revision/server version hoặc reconcile.
14. Server có thể đã nhận request; dùng single-flight/queue theo ID hoặc operationId + server ETag/version.
15. Tách `load:{kind:'loading'|...}` cho GET và `savingById:{[id]:...}` cho từng PATCH; không khóa mọi row.
16. `copyTask(input)` trả `{...input,details:{...input.details,labels:[...input.details.labels]}}`.
17. SignalStore có methods + `patchState`; NgRx Store dùng actions/reducers/effects và action log. Cả hai phải tạo next references đúng, không mutate state cũ.
18. Lookup/update theo ID nhiều sẽ hưởng lợi từ normalized entities; updater vẫn không tự deep merge hay kiểm soát thứ tự response.
19. Giữ `FormControl`/Signal draft riêng, chỉ commit khi Save. Nếu shared Task đổi trong lúc form dirty, hiển thị conflict hoặc merge theo chính sách.
20. So cả `toBe`/`not.toBe` và giá trị trước/sau; HTTP test dùng `HttpTestingController`, assert error state và request mới nhận sau lỗi.

</details>

## 31. Tổng kết và ghi nhớ

- **`patchState` cập nhật một phần ở cấp state root, không tự deep-merge object lồng nhau.** Khi đổi `filter.term`, hãy trả một `filter` mới giữ `showDone/sortBy`.
- **Bất biến cần đúng ở mọi cấp thay đổi.** Clone array, phần tử và nested object/array trên đường dẫn; giữ nhánh không liên quan để structural sharing hoạt động.
- **Đừng mutate rồi mới clone.** Khi đã sửa object cũ, state snapshot trước có thể bị thay đổi không thể phục hồi bằng một patch mới.
- **Functional updater đọc state hiện tại khi patch thực thi.** Tránh đọc snapshot trước `await` rồi ghi đè những thay đổi đến sau; nhưng vẫn cần operation IDs khi response có thể lỗi thời.
- **No-op guard là một phần của API tốt.** Input trùng, ID không tồn tại hoặc value không đổi thường không cần patch và không nên tạo references mới.
- **Cập nhật nhiều field có ràng buộc trong một patch.** Ví dụ xóa Task cùng dọn selected IDs.
- **Giữ derived values trong `withComputed`** thay vì lưu thêm writable fields và dùng effect để sao chép.
- **Store methods bảo vệ invariants và quyền ghi.** Component đọc state qua Signals, gọi methods theo ý định, giữ form draft tại owner phù hợp.
- **RxJS quản lý concurrency và lifecycle, không phải `patchState`.** `rxMethod` + `switchMap` phù hợp latest-only GET, còn POST/PATCH cần policy ghi khác.
- **Hủy subscription không hủy chắc chắn công việc phía server.** Backend phải xác thực quyền và bảo đảm consistency/idempotency/version khi cần.
- **`withEntities` giúp normalized update theo ID**, nhưng không thay thế nested immutable update, query cache, TTL hoặc conflict resolution.
- **Kiểm thử cả giá trị lẫn identity.** Một test chỉ nhìn state sau có thể bỏ qua mutation của state trước; thêm tests no-op, derived state, HTTP cancellation/error và cleanup.

Một partial update tốt không chỉ “làm ra state đúng ở hiện tại”. Nó còn **giữ nguyên state lịch sử, bảo toàn dữ liệu ở những nhánh không được sửa, không gây thay đổi tham chiếu vô ích và tôn trọng quyền commit khi có nhiều luồng bất đồng bộ**. Khi những điều kiện ấy được kiểm chứng, NgRx SignalStore trở thành một nơi rõ ràng để kết hợp Angular Signals, RxJS và logic nghiệp vụ mà không đánh đổi tính nhất quán của state.
