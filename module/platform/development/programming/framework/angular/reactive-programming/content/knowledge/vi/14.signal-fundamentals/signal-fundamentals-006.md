# Signal chỉ đọc và cách giới hạn quyền cập nhật

> **Chương:** Signals  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, nhiều component có thể cùng quan sát một trạng thái. Nếu bất kỳ component nào cũng có thể gọi `set()` hoặc `update()` lên nguồn dữ liệu, quy tắc nghiệp vụ sẽ bị phân tán và khó xác định điều gì gây ra thay đổi. **Signal chỉ đọc** giúp công bố dữ liệu phản ứng cho consumer, trong khi quyền thay đổi nằm ở service, store hoặc component thực sự sở hữu trạng thái.

Nguyên tắc là **tách đường đọc khỏi đường ghi**: giao diện đọc signal, phát ý định bằng phương thức nghiệp vụ; nơi sở hữu state kiểm tra điều kiện rồi cập nhật. Bài này tập trung vào `Signal<T>`, `WritableSignal<T>`, `asReadonly()`, `computed()`, giới hạn sửa object/array, kiểm thử và cách áp dụng với RxJS, Signals và NgRx trong module `ANGULAR_REACTIVE_PROGRAMMING`.

## 1. Hợp đồng đọc khác hợp đồng ghi

| Kiểu Angular | Cách đọc | Cách thay đổi | Dùng ở đâu |
| --- | --- | --- | --- |
| `Signal<T>` | Gọi `value()` | Không có `set()` hoặc `update()` trên kiểu | API công khai cho consumer |
| `WritableSignal<T>` | Gọi `value()` | `set(value)`, `update(fn)` | State thuộc quyền cập nhật của chủ sở hữu |
| Signal từ `computed(fn)` | Gọi `derived()` | Không có setter | Trạng thái tính từ các signal nguồn |

```ts
import { Signal, WritableSignal, computed, signal } from '@angular/core';

const source: WritableSignal<number> = signal(2);
const readOnly: Signal<number> = source.asReadonly();
const doubled: Signal<number> = computed(() => source() * 2);

console.log(readOnly()); // 2
source.set(3);
console.log(readOnly()); // 3
console.log(doubled());  // 6

// readOnly.set(10); // Lỗi TypeScript: Signal<number> không có set().
// doubled.update(v => v + 1); // Lỗi TypeScript: computed là chỉ đọc.
```

`asReadonly()` tạo **một góc nhìn chỉ đọc tới cùng trạng thái**, không phải bản sao giá trị. Khi nguồn thay đổi, consumer vẫn đọc được giá trị mới. `computed()` cũng chỉ đọc, nhưng khác ở chỗ giá trị được tính từ các dependency mà hàm callback đã đọc. Angular tự theo dõi các dependency này và vô hiệu hóa kết quả được cache khi chúng thay đổi.

### Vì sao `readonly` của TypeScript chưa đủ?

```ts
class InsecureCounter {
  readonly count = signal(0);
}

const counter = new InsecureCounter();
counter.count.set(99); // Vẫn hợp lệ!
```

Từ khóa `readonly` ở thuộc tính class chỉ ngăn việc gán lại `counter.count` thành một signal khác; nó **không loại bỏ phương thức ghi** trên đối tượng `WritableSignal` đang được chia sẻ. Muốn giới hạn quyền ghi tại ranh giới API, phải giữ WritableSignal trong phần sở hữu riêng và expose kiểu Signal:

```ts
import { Injectable, Signal, signal } from '@angular/core';

@Injectable({ providedIn: 'root' })
export class CounterStore {
  private readonly _count = signal(0);
  readonly count: Signal<number> = this._count.asReadonly();

  increment(): void {
    this._count.update(current => current + 1);
  }

  reset(): void {
    this._count.set(0);
  }
}
```

Consumer đọc `store.count()` và đề nghị thay đổi bằng `store.increment()`. API này ngăn consumer vô tình ghi một giá trị bất kỳ vào signal. Những thao tác được phép vẫn do chính phương thức nghiệp vụ quyết định.

## 2. Ranh giới sở hữu trạng thái một chiều

```mermaid
flowchart LR
    UI[Component và template] -->|Gọi add, toggle, reset| CMD[Phương thức nghiệp vụ]
    CMD -->|set / update| SOURCE[WritableSignal riêng tư]
    SOURCE -->|asReadonly| PUBLIC[Signal công khai]
    SOURCE -->|computed| DERIVED[Signal suy ra]
    PUBLIC -->|Đọc| UI
    DERIVED -->|Đọc| UI
```

Khi tách ranh giới như trên, mỗi hành động có nơi kiểm tra dữ liệu, giữ các invariant và điều phối cập nhật. Thay vì cung cấp `setState(newState)` cho mọi component, nên công bố tên hành động phản ánh ý định như `addTask`, `toggleCompleted`, `selectTask` hoặc `clear`. Nhờ vậy UI không cần biết cách lưu trữ bên trong, và test có thể kiểm tra từng quy tắc nghiệp vụ.

Nơi sở hữu state cũng xác định **vòng đời**: một service `providedIn: 'root'` thường sống suốt phiên ứng dụng, trong khi service được cung cấp tại component/route có thể được tạo và hủy theo phạm vi tương ứng. `asReadonly()` kiểm soát mặt API đọc/ghi, còn phạm vi DI kiểm soát ai chia sẻ cùng instance trạng thái.

## 3. Ví dụ: quản lý công việc với state riêng tư

Một màn hình công việc cần danh sách task, task đang được chọn và số task chưa hoàn thành. Ta giữ các trường nguồn trong một state duy nhất để cập nhật nhất quán; những giá trị có thể tính từ state sẽ dùng `computed()`.

```ts
import { Injectable, Signal, computed, signal } from '@angular/core';

export interface Task {
  readonly id: string;
  readonly title: string;
  readonly completed: boolean;
}

export interface TaskState {
  readonly tasks: readonly Task[];
  readonly selectedId: string | null;
}

@Injectable({ providedIn: 'root' })
export class TaskStore {
  private readonly _state = signal<TaskState>({
    tasks: [],
    selectedId: null
  });

  readonly state: Signal<TaskState> = this._state.asReadonly();

  readonly remainingCount = computed(
    () => this.state().tasks.filter(t => !t.completed).length
  );

  readonly selectedTask = computed(() => {
    const { tasks, selectedId } = this.state();
    return tasks.find(t => t.id === selectedId) ?? null;
  });

  addTask(id: string, title: string): void {
    const normalizedId = id.trim();
    const normalizedTitle = title.trim();
    if (!normalizedId || !normalizedTitle) {
      throw new Error('ID và tiêu đề không được rỗng.');
    }

    this._state.update(current => {
      if (current.tasks.some(t => t.id === normalizedId)) {
        return current; // Không thêm ID trùng.
      }
      return {
        ...current,
        tasks: [
          ...current.tasks,
          { id: normalizedId, title: normalizedTitle, completed: false }
        ]
      };
    });
  }

  toggleCompleted(id: string): void {
    this._state.update(current => {
      if (!current.tasks.some(t => t.id === id)) return current;
      return {
        ...current,
        tasks: current.tasks.map(t =>
          t.id === id ? { ...t, completed: !t.completed } : t
        )
      };
    });
  }

  selectTask(id: string | null): void {
    this._state.update(current => {
      const valid = id === null || current.tasks.some(t => t.id === id);
      return valid ? { ...current, selectedId: id } : current;
    });
  }

  removeTask(id: string): void {
    this._state.update(current => ({
      ...current,
      tasks: current.tasks.filter(t => t.id !== id),
      selectedId: current.selectedId === id ? null : current.selectedId
    }));
  }

  clear(): void {
    this._state.set({ tasks: [], selectedId: null });
  }
}
```

Trong ví dụ trên:

1. `_state` là nguồn **có quyền ghi**, thuộc về store; `state` là hợp đồng **chỉ đọc** cho consumer.
2. `addTask`, `toggleCompleted`, `selectTask` bảo đảm tính hợp lệ và sử dụng `update()` với giá trị mới.
3. `removeTask` xóa task và đặt `selectedId` về `null` trong cùng một lần cập nhật, tránh trạng thái tạm thời không nhất quán.
4. `remainingCount` và `selectedTask` là dữ liệu suy ra; không có setter nên không thể bị cập nhật trái với danh sách nguồn.

Trong thực tế, cách xử lý ID trùng có thể là trả lỗi nghiệp vụ thay vì bỏ qua. Quy tắc phải được định nghĩa rõ trong store, không đặt rải rác ở component.

### Sử dụng store trong component

```ts
import { Component, inject } from '@angular/core';
import { TaskStore } from './task.store';

@Component({
  selector: 'app-task-panel',
  standalone: true,
  template: `
    <p>Chưa hoàn thành: {{ store.remainingCount() }}</p>
    @for (task of store.state().tasks; track task.id) {
      <button type="button" (click)="store.toggleCompleted(task.id)">
        {{ task.completed ? 'Hoàn tác' : 'Hoàn thành' }}:
        {{ task.title }}
      </button>
    }
  `
})
export class TaskPanelComponent {
  readonly store = inject(TaskStore);
}
```

Template đọc `store.state().tasks` và `store.remainingCount()` để Angular theo dõi signal khi render. Lệnh `toggleCompleted` đi qua API nghiệp vụ; component không có `store.state.set(...)`. Nếu trạng thái chỉ dùng trong một màn hình, cân nhắc cung cấp store ở phạm vi màn hình để tránh giữ dữ liệu sau khi rời tính năng.

## 4. `asReadonly()` không phải bất biến sâu

**Điểm dễ nhầm:** `asReadonly()` ngăn gọi `set()`/`update()` qua góc nhìn được cấp, nhưng **không sao chép hoặc đóng băng dữ liệu**. Nếu giá trị trong signal là mảng hay object, một tham chiếu bên ngoài vẫn có thể sửa nội dung gốc:

```ts
import { signal } from '@angular/core';

const original = [{ id: 'A', completed: false }];
const writable = signal(original);
const published = writable.asReadonly();

original[0].completed = true; // Vẫn sửa được object đã được chia sẻ.
console.log(published()[0].completed); // true
// Không có set/update: Angular không được thông báo đúng cách.
```

Với một mảng có kiểu thay đổi được, consumer thậm chí có thể gọi `published().push(...)` mặc dù `published` là `Signal<T[]>`. Vì vậy, muốn giới hạn quyền sửa **giá trị**, cần thêm hợp đồng bất biến cho chính dữ liệu:

| Cơ chế | Ngăn điều gì | Giới hạn |
| --- | --- | --- |
| `asReadonly()` / `Signal<T>` | Gọi setter của signal qua API được cấp | Không ngăn sửa object bên trong |
| `readonly` cho field, `readonly T[]` | Gán thuộc tính, `push`, `splice` ở cấp kiểu TypeScript | Không tự bảo vệ runtime; cần chú ý dữ liệu lồng nhau |
| `Readonly<T>` | Sửa các thuộc tính trực tiếp ở cấp kiểu | Chỉ áp dụng nông; nested object có thể vẫn mutable |
| Copy dữ liệu đầu vào | Giữ state không chia sẻ object mutable từ bên ngoài | Copy nông chỉ bảo vệ đúng tầng được sao chép |
| `Object.freeze` hoặc deep-freeze phù hợp | Cấm một số đột biến ở runtime | `Object.freeze` mặc định chỉ nông; deep-freeze có chi phí |

Ví dụ chuyển dữ liệu API thành object thuộc quyền sở hữu của store:

```ts
interface ApiTask {
  id: string;
  title: string;
  completed: boolean;
}

function normalizeTasks(rows: readonly ApiTask[]): readonly Task[] {
  return rows.map(row => ({
    id: row.id,
    title: row.title.trim(),
    completed: row.completed
  }));
}
```

Hàm `normalizeTasks` copy từng object của mô hình đơn giản trên. Nếu dữ liệu có cấu trúc lồng nhau, phải quyết định copy sâu, chuẩn hóa hoặc áp dụng một cơ chế immutable khác. Không mặc định JSON clone hoặc đóng băng sâu cho mọi payload lớn: cần cân nhắc tốc độ, bộ nhớ và các kiểu dữ liệu như `Date`, `Map`.

### Mutation tại chỗ và equality của signal

Mặc định, Angular Signals dùng `Object.is` để so sánh giá trị mới với cũ. Sửa object tại chỗ rồi `set` lại cùng một tham chiếu có thể không làm thay đổi được nhận diện:

```ts
const rows = signal([{ id: 'A', done: false }]);
const oldReference = rows();

oldReference[0].done = true;
rows.set(oldReference); // Cùng tham chiếu, không được coi là giá trị mới.

// Đúng: tạo đối tượng và mảng mới.
rows.update(previous => previous.map(row =>
  row.id === 'A' ? { ...row, done: true } : row
));
```

Để vừa giữ snapshot cũ vừa bảo đảm Angular quan sát thay đổi, hãy dùng phép cập nhật bất biến: spread, `map`, `filter` hoặc kỹ thuật tương đương. Khi thực sự không có thay đổi, có thể trả chính `current` để tránh cập nhật không cần thiết.

## 5. `computed()`: công bố dữ liệu suy ra, không cấp quyền ghi

`computed()` giúp giữ một nguồn dữ liệu thật và nhiều góc nhìn chỉ đọc:

```ts
const price = signal(250_000);
const quantity = signal(2);
const total = computed(() => price() * quantity());

console.log(total()); // 500000
quantity.set(3);
console.log(total()); // 750000
// total.set(0); // Lỗi TypeScript: total không phải WritableSignal.
```

Những giá trị nên cân nhắc `computed()`: số mục cần xử lý, danh sách được lọc, phần tử đang được chọn, trạng thái enable/disable của nút, thông tin tổng hợp và view model. Các giá trị này không cần được đồng bộ bằng setter riêng.

Tránh sử dụng `effect()` chỉ để sao chép giá trị từ signal nguồn sang một signal ghi được khác. `effect()` phù hợp hơn với side effect như log, đồng bộ API ngoài hoặc tích hợp hệ thống không phản ứng. Dùng effect để đẩy state qua lại có thể tạo vòng cập nhật, trạng thái trung gian và khó kiểm thử.

`computed()` cũng có thể trả về mảng hoặc object; kết quả đó **chỉ đọc ở cấp signal**, không mặc nhiên biến object thành immutable. Nếu consumer cần chỉ đọc cả mảng, nên định nghĩa rõ kiểu `Signal<readonly Item[]>` và bảo đảm phép tạo dữ liệu không để lộ tham chiếu mutable.

## 6. Áp dụng với RxJS, `toSignal()` và NgRx

Trong `ANGULAR_REACTIVE_PROGRAMMING`, dữ liệu còn có thể đến từ các nguồn bất đồng bộ: HTTP, WebSocket, router, sự kiện DOM hoặc NgRx Store. Chọn ai sở hữu quyền cập nhật trước khi chuyển đổi Observable sang Signal.

### Observable sang Signal

`toSignal()` nhận một Observable và tạo Signal chỉ đọc, thường dùng khi component muốn lấy giá trị mới nhất từ RxJS:

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { map } from 'rxjs';

@Component({
  selector: 'app-account-name',
  standalone: true,
  template: '<span>{{ accountName() }}</span>'
})
export class AccountNameComponent {
  private readonly accountApi = inject(AccountApi);

  readonly accountName = toSignal(
    this.accountApi.account$.pipe(map(account => account.name)),
    { initialValue: 'Đang tải...' }
  );
}
```

`accountName` có thể được đọc trong template nhưng không có `set()`. Nguồn `accountApi.account$` hoặc phương thức yêu cầu `reload()` của adapter/service quyết định cập nhật dữ liệu. `toSignal` thường subscribe ngay khi tạo và tự dọn theo `DestroyRef` của injection context; không nên tạo lại nó nhiều lần trong getter hoặc template. Với HTTP, dữ liệu có thể chưa đến ở lần render đầu nên cần `initialValue` hoặc kiểu trạng thái loading thích hợp.

Nếu xử lý sự kiện hay yêu cầu cũ bằng RxJS `switchMap`, quyền hủy subscription thuộc luồng consumer. Việc `toSignal` trả về giao diện chỉ đọc **không thay thế** cách kiểm soát vòng đời subscription, hủy yêu cầu cũ và cache.

### State của NgRx

Với NgRx Store, selector hoặc `selectSignal` cung cấp giao diện đọc; phần thay đổi nên qua action và reducer. Với NgRx SignalStore, có thể cung cấp các state/computed và phương thức nghiệp vụ tương ứng. Không nên để component tự tạo thêm một `WritableSignal` bản sao rồi đồng bộ với Store qua `effect()` nếu không có nhu cầu riêng rõ ràng.

### Biên dữ liệu của component: `input()` và `model()`

Signal input từ `input()` tạo `InputSignal<T>` cho component con **đọc giá trị do cha cung cấp**; component con không thể gọi `set()` trên input. `model()` tạo `ModelSignal<T>` có thể ghi và hỗ trợ cơ chế binding hai chiều. Hãy chọn `model()` khi child thực sự sở hữu một tương tác hai chiều theo hợp đồng; với trạng thái chỉ được thay đổi từ parent hoặc store, giữ `input()` và phát sự kiện/ý định để chủ sở hữu xử lý.

## 7. Kiểm thử quyền cập nhật và tính nhất quán

Đối với phần lõi đồng bộ của store, không cần chờ timer hoặc mạng. Kiểm tra state trước/sau hành động, giá trị computed và tính bất biến của snapshot cũ:

```ts
import { TestBed } from '@angular/core/testing';

describe('TaskStore', () => {
  let store: TaskStore;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [TaskStore] });
    store = TestBed.inject(TaskStore);
  });

  it('cập nhật qua hành động và giữ snapshot cũ', () => {
    expect(store.state().tasks).toEqual([]);
    expect(store.remainingCount()).toBe(0);

    store.addTask('T-1', '  Học Signals  ');
    expect(store.state().tasks).toEqual([{
      id: 'T-1', title: 'Học Signals', completed: false
    }]);
    expect(store.remainingCount()).toBe(1);

    const previous = store.state();
    store.toggleCompleted('T-1');

    expect(store.state()).not.toBe(previous);
    expect(previous.tasks[0].completed).toBe(false);
    expect(store.state().tasks[0].completed).toBe(true);
    expect(store.remainingCount()).toBe(0);
  });

  it('xóa task được chọn thì cũng bỏ lựa chọn', () => {
    store.addTask('T-2', 'Tìm hiểu RxJS');
    store.selectTask('T-2');
    expect(store.selectedTask()?.id).toBe('T-2');

    store.removeTask('T-2');
    expect(store.state().selectedId).toBeNull();
    expect(store.selectedTask()).toBeNull();
  });

  it('từ chối dữ liệu không hợp lệ', () => {
    expect(() => store.addTask(' ', 'Task')).toThrow();
    expect(() => store.addTask('T-3', '  ')).toThrow();
    expect(store.state().tasks).toEqual([]);
  });
});
```

Các assertion đọc trực tiếp giá trị sau cập nhật đồng bộ; `computed` tính lại khi được đọc nếu dependency thay đổi. Nếu store nhận dữ liệu bất đồng bộ từ HTTP hoặc Observable, hãy cấp nguồn giả bằng DI và kiểm tra riêng loading/error/success, hủy request cũ và thứ tự emission.

Quyền gọi `set()` bị chặn bởi kiểu `Signal<TaskState>` là **hợp đồng được kiểm tra ở thời điểm biên dịch**. Không nên dùng `any` trong unit test để cố gọi setter bị giấu rồi coi đó là bằng chứng về bảo mật; cơ chế bảo vệ backend và phân quyền người dùng vẫn cần được triển khai riêng.

## 8. Các lỗi thường gặp

| Cách làm dễ sai | Vì sao sai | Hướng khắc phục |
| --- | --- | --- |
| `public readonly count = signal(0)` | Consumer vẫn gọi được `count.set()` | Giữ source riêng tư; công bố `count.asReadonly()` |
| Chỉ gọi `asReadonly()` trên giá trị object/array có thể sửa | Consumer còn có thể mutate dữ liệu lồng nhau | Dùng `readonly`, immutable updates và copy tại ranh giới |
| `push` hoặc sửa thuộc tính trên `state()` | Có thể không kích hoạt cập nhật; snapshot cũ bị thay đổi | Tạo mảng/object mới bằng `update()` |
| Expose `setState(anything)` cho mọi component | Logic kiểm tra bị phân tán | Expose hành động nghiệp vụ có tên cụ thể |
| Giữ số lượng suy ra trong signal ghi được độc lập | Dữ liệu dễ lệch nhau | Dùng `computed()` |
| Dùng `effect()` để truyền state qua lại giữa các signal | Dễ gây vòng hoặc trạng thái trung gian | Chọn một nguồn và tính dẫn xuất |
| Dữ liệu phiên được lưu trong singleton không reset | Dữ liệu cũ tồn tại sau chuyển phiên | Clear/invalidate theo vòng đời và phạm vi DI |
| Xem readonly Signal như cơ chế kiểm tra quyền truy cập | TypeScript client có thể bị bỏ qua | Kiểm tra quyền ở backend, readonly chỉ giới hạn API client |

## 9. Bài thực hành: giới hạn quyền ghi của dashboard đơn hàng

Một dashboard quản lý `Order[]` với các trường `id`, `status` (`'pending' | 'paid' | 'cancelled'`) và `total`. Bảng đơn hàng và thẻ KPI đều cần đọc dữ liệu. Chỉ phương thức nghiệp vụ mới được chuyển đơn `pending → paid`; không cho phép đơn `cancelled` chuyển thành `paid`. Dữ liệu từ HTTP có thể còn được giữ ở tầng API sau khi truyền vào store.

**Yêu cầu:** tạo `OrdersStore` với `private _orders`; công bố `orders: Signal<readonly Order[]>` và `pendingTotal` từ `computed()`. Cung cấp `loadOrders(rows)` để nhận và copy dữ liệu từ API, `markPaid(id)` để chuyển trạng thái hợp lệ, `clear()` để dọn theo phiên. Component bảng gửi lệnh `markPaid(id)`; component KPI chỉ đọc `pendingTotal()`.

**Tự đối chiếu:** test cần chứng minh đơn đã hủy không thể được đánh dấu đã thanh toán, snapshot trước khi cập nhật không bị sửa, KPI thay đổi đúng sau hành động. Trong `markPaid`, dùng `update(current => current.map(...))` và giữ nguyên object của các đơn không đổi. Trong `loadOrders`, tạo object mới (copy cả tầng lồng nhau nếu có) để caller không thể sửa state qua tham chiếu còn giữ. Không expose `WritableSignal<Order[]>` trực tiếp cho component.

## 10. Checklist trước khi công bố state

- **Ai sở hữu quyền ghi?** Một service/store hoặc component có phạm vi sống xác định.
- **Consumer nhận kiểu gì?** `Signal<T>` hoặc `computed()` cho dữ liệu chỉ đọc; không phát tán `WritableSignal<T>` khi không cần.
- **Ai bảo đảm invariant?** Các phương thức nghiệp vụ kiểm tra tham số và chuyển trạng thái hợp lệ.
- **Dữ liệu có thể sửa sâu không?** Xem xét `readonly`, copy tại ranh giới và cập nhật bất biến.
- **Có nhiều bản state ghi được không?** Loại bỏ những bản có thể suy ra bằng `computed()`.
- **Vòng đời và nguồn bất đồng bộ ra sao?** Quy định clear/invalidate, subscription, request cũ và phạm vi DI phù hợp.
- **Kiểm thử chứng minh điều gì?** Trạng thái đúng, snapshot cũ được giữ, dữ liệu suy ra luôn nhất quán và không có đường ghi ngoài ý định.

## Kết luận

Signal chỉ đọc trong Angular là **hợp đồng quan sát trạng thái**. Giữ `WritableSignal<T>` trong nơi sở hữu, công bố `Signal<T>` qua `asReadonly()` hoặc `computed()` và dùng các phương thức nghiệp vụ để giới hạn quyền cập nhật. Với dữ liệu dạng object/array, kết hợp bất biến ở cấp kiểu và cấp dữ liệu vì `asReadonly()` không đóng băng sâu. Khi kết nối RxJS, `toSignal()` và NgRx, xác định rõ nơi sở hữu nguồn, vòng đời cập nhật và cách kiểm thử chuyển trạng thái để hệ thống nhất quán, dễ bảo trì và có thể mở rộng.
