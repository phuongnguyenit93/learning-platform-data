# Đóng gói mutation và không công khai nguồn có quyền ghi

## Mục tiêu bài học

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, Angular dùng **Signals, RxJS và NgRx** để tổ chức trạng thái, xử lý dữ liệu đồng bộ/bất đồng bộ, kiểm soát subscription và hủy yêu cầu cũ. Khi trạng thái được đưa vào một **service** dùng chung, câu hỏi không chỉ là “dữ liệu hiện tại là gì?” mà còn là **“ai được phép thay đổi dữ liệu, thay đổi theo quy tắc nào và ai chịu trách nhiệm giữ tính nhất quán?”**

Bài thuộc chương **Dịch vụ trạng thái**, tập trung vào nguyên tắc:

> **Service sở hữu nguồn có quyền ghi; consumer chỉ nhận giao diện đọc và gửi ý định thay đổi qua các phương thức nghiệp vụ. Không công khai `WritableSignal`, `Subject` hoặc `BehaviorSubject` cho mọi component tùy ý gọi `set`/`update`/`next`.**

Sau bài học, bạn có thể:

1. Phân biệt **nguồn trạng thái có quyền ghi**, **giao diện đọc** và **lệnh nghiệp vụ** (*command*).
2. Dùng `private readonly _state = signal(...)`, `_state.asReadonly()` và `computed` để tạo API service với quyền ghi được đóng gói.
3. Viết mutation theo **cập nhật bất biến**, kiểm tra dữ liệu đầu vào và duy trì bất biến nghiệp vụ.
4. Phân biệt `readonly` của TypeScript, `Signal<T>`, `WritableSignal<T>` và tính **bất biến sâu** của object.
5. Chọn phạm vi Dependency Injection thích hợp: singleton root, route hoặc component; không nhầm đóng gói với chia sẻ toàn ứng dụng.
6. Áp dụng cùng nguyên tắc cho RxJS `BehaviorSubject.asObservable()`, hoặc NgRx Store với actions, reducers và selectors.
7. Đóng gói tải HTTP bất đồng bộ trong service, dùng `switchMap` để hủy request cũ và không để consumer ghi trực tiếp loading/error.
8. Kiểm thử các lệnh mutation, dữ liệu dẫn xuất, vòng đời và khả năng consumer chỉ đọc.

## 1. Vì sao service trạng thái cần ranh giới ghi?

Giả sử trang bán khóa học có một giỏ hàng được nhiều component sử dụng:

- `CourseCatalogComponent` có nút “Thêm vào giỏ”.
- `CartDrawerComponent` hiển thị số lượng và nút tăng/giảm.
- `CartSummaryComponent` hiển thị tổng tiền.
- Một thành phần checkout cần biết giỏ hiện có hợp lệ hay không.

Nếu mọi component đều có quyền sửa mảng giỏ hàng, mỗi nơi có thể tự quy định một luật:

```text
Catalog:      thêm item với quantity = 1
CartDrawer:   giảm quantity xuống -2
CartSummary:  tự sửa subtotal để khớp UI
Checkout:     xóa item mà không báo các nơi khác
```

Đó không phải lỗi của Signal hay Observable; đó là **lỗi về chủ sở hữu mutation**. Mọi nơi cùng viết vào một nguồn khiến việc duy trì quy tắc dữ liệu trở nên khó dự đoán.

Thiết kế nên có một điểm điều phối:

```mermaid
flowchart TD
  A["Catalog component"] --> CMD["Command API: addCourse(...)"]
  B["Cart component"] --> CMD2["Command API: setQuantity(...) / removeCourse(...)"]
  C["Checkout component"] --> CMD3["Command API: clear(...) khi hợp lệ"]
  CMD --> S["CartStateService"]
  CMD2 --> S
  CMD3 --> S
  S --> W["private WritableSignal"]
  W --> R["public readonly Signal"]
  W --> D["public computed: count / subtotal / canCheckout"]
  R --> UI["Consumer templates"]
  D --> UI
```

**Lưu ý:** “chỉ có service được ghi” là **hợp đồng tổ chức state trong ứng dụng**, không phải lớp bảo mật thay thế backend. Người dùng cuối vẫn có thể gửi HTTP trực tiếp hoặc thay đổi mã JavaScript ở môi trường của họ; server phải kiểm tra giá, quyền và các quy tắc nghiệp vụ quan trọng.

## 2. Anti-pattern: đưa `WritableSignal` ra ngoài

Ví dụ một service cố tình thiết kế sai:

```ts
import { Injectable, signal } from '@angular/core';

interface CartLine {
  courseId: string;
  title: string;
  unitPriceVnd: number;
  quantity: number;
}

@Injectable({ providedIn: 'root' })
export class UnsafeCartService {
  // SAI: tất cả consumer có thể gọi .set() và .update().
  readonly lines = signal<CartLine[]>([]);
}
```

Từ bất kỳ component nào có thể inject service:

```ts
// Chỉ minh họa những hành động KHÔNG NÊN cho phép.
cart.lines.set([]); // Xóa toàn bộ giỏ, không qua quy tắc nghiệp vụ.

cart.lines.update(items => [
  ...items,
  {
    courseId: 'c1',
    title: 'Angular Signals',
    unitPriceVnd: -100_000,
    quantity: -5
  }
]); // Ghi dữ liệu không hợp lệ.

// Đột biến tại chỗ còn nguy hiểm hơn:
cart.lines().push({
  courseId: 'c2',
  title: 'RxJS',
  unitPriceVnd: 180_000,
  quantity: 1
}); // Không bảo đảm Angular nhận biết thay đổi.
```

Ba vấn đề khác nhau:

1. **Rò quyền ghi:** consumer tùy ý sửa dữ liệu ngoài những lệnh service mong muốn.
2. **Không bảo toàn bất biến:** quantity âm, giá âm, trùng ID, tổng tiền sai hoặc vi phạm quy trình.
3. **Đột biến không phản ứng:** sửa mảng bên trong Signal mà không tạo một lần ghi Signal với tham chiếu mới có thể không invalidated những `computed` đang phụ thuộc.

`readonly lines = signal(...)` ở ví dụ **chỉ ngăn gán lại property** `lines` của class. Nó **không** ngăn `lines.set(...)` vì giá trị property vẫn là một `WritableSignal`.

### 2.1. Không trả thẳng nguồn ghi qua getter

```ts
private readonly _state = signal({ count: 0 });

// Vẫn SAI nếu trả về WritableSignal:
get state() {
  return this._state;
}
```

Tên `state` hoặc từ khóa `get` không thay đổi quyền của object được trả. Consumer vẫn có thể gọi `service.state.set(...)`. Muốn tạo **giao diện đọc**, hãy công khai một Signal readonly.

### 2.2. Không giải quyết bằng quy ước “mọi người nhớ đừng gọi set”

Một team có thể thống nhất rằng component chỉ được đọc `service.lines()`, nhưng nếu API công khai `WritableSignal`, TypeScript và IDE vẫn gợi ý `set`/`update`. Một thay đổi tương lai có thể vô tình bỏ qua validation.

Một API tốt làm **việc đúng dễ viết, việc sai khó viết**. Hãy thể hiện ranh giới ngay trong chữ ký public.

## 3. Mẫu Signal service: private writable, public readonly

Mẫu cơ bản:

```ts
import { Injectable, computed, signal } from '@angular/core';

interface CounterState {
  readonly value: number;
}

@Injectable({ providedIn: 'root' })
export class CounterStateService {
  private readonly _counter = signal<CounterState>({ value: 0 });

  // Public chỉ có Signal<CounterState>, không có .set() hoặc .update().
  readonly counter = this._counter.asReadonly();

  // Derived state cũng chỉ đọc.
  readonly doubled = computed(() => this._counter().value * 2);

  increment(): void {
    this._counter.update(state => ({
      ...state,
      value: state.value + 1
    }));
  }

  reset(): void {
    this._counter.set({ value: 0 });
  }
}
```

Consumer:

```ts
const current = service.counter().value;
const doubled = service.doubled();

// Gọi lệnh nghiệp vụ:
service.increment();

// Không hợp lệ theo API public TypeScript:
// service.counter.set({ value: 42 });
// service.doubled.set(100);
```

### 3.1. `asReadonly()` thực hiện điều gì?

`WritableSignal<T>.asReadonly()` tạo một **Signal<T>` chỉ dành cho đọc**, không có API `set`/`update`/`asReadonly` để consumer sửa từ bề mặt công khai. Khi private source được cập nhật, public Signal vẫn phản ánh dữ liệu mới.

```text
private _counter: WritableSignal<State>
          │
          ├── service.increment() → _counter.update(...)
          │
          └── public counter: Signal<State>
                                │
                                ▼
                           template / computed
```

Đây là một ranh giới **khả năng thao tác (capability)**:

| API | Consumer có thể làm gì? |
| --- | --- |
| `private _counter: WritableSignal<T>` | Service đọc và ghi; bên ngoài class không truy cập theo TypeScript |
| `public counter = _counter.asReadonly()` | Consumer gọi `counter()` để đọc |
| `public doubled = computed(...)` | Consumer đọc giá trị dẫn xuất |
| `increment()` / `reset()` | Consumer yêu cầu service thay đổi theo quy tắc đã định |

### 3.2. Phân biệt `private readonly` và `asReadonly`

Trong câu lệnh:

```ts
private readonly _counter = signal(0);
```

- `private` giới hạn truy cập property theo TypeScript.
- `readonly` giới hạn **gán lại property** `_counter`.
- `signal(0)` trả `WritableSignal<number>`, nên **bên trong class** vẫn được phép gọi `_counter.set(1)`.
- `asReadonly()` tạo **bề mặt đọc** khi cần công khai cho component khác.

Không nên hiểu `readonly` là “mảng hoặc object bên trong tự động bị đóng băng”.

### 3.3. `Signal<T>` được typed readonly không đồng nghĩa khóa an toàn tuyệt đối

Bạn cũng có thể khai báo:

```ts
import { Signal } from '@angular/core';

private readonly _counter = signal(0);

// Bề mặt TypeScript cho consumer là Signal<number>.
readonly counter: Signal<number> = this._counter;
```

Về TypeScript, consumer không có method `set` trên type `Signal<number>`. Tuy nhiên, property này vẫn trỏ trực tiếp đến cùng object WritableSignal phía dưới. Nếu mục tiêu là **công khai một wrapper read-only rõ nghĩa**, ưu tiên `asReadonly()` thay vì công khai cùng reference rồi chỉ “che” method bằng annotation.

Cả hai đều là **ranh giới API trong ứng dụng**, không thay thế các cơ chế an toàn tại runtime hoặc kiểm soát quyền ở backend.

## 4. Giới hạn quan trọng: readonly Signal không bất biến sâu

`asReadonly()` không “deep-freeze” những object hoặc mảng mà Signal đang giữ. Người tiêu thụ vẫn nhận một tham chiếu giá trị JavaScript.

```ts
interface Person {
  name: string;
  tags: string[];
}

const _person = signal<Person>({
  name: 'An',
  tags: ['angular']
});

const person = _person.asReadonly();

const value = person();
value.tags.push('rxjs'); // JavaScript vẫn có thể mutate object lồng nhau.
```

Điều trên **không** đi qua `_person.set/update`; các nơi dẫn xuất có thể không được thông báo chính xác. Vì vậy một service có ranh giới đọc tốt vẫn cần quy tắc **bất biến của dữ liệu**.

### 4.1. Tạo kiểu readonly cho dữ liệu công khai

```ts
interface CourseLine {
  readonly courseId: string;
  readonly title: string;
  readonly quantity: number;
}

private readonly _lines = signal<readonly CourseLine[]>([]);

readonly lines = this._lines.asReadonly();
```

TypeScript không cho các thao tác sau khi code tuân thủ kiểu:

```ts
// Các dòng này có chủ đích bị comment vì không hợp lệ:
// service.lines().push(...);
// service.lines()[0].quantity = 100;
// service.lines.set([]);
```

`readonly CourseLine[]` và `readonly quantity` giúp ngăn thay đổi ngoài ý muốn **ở thời điểm biên dịch**. Nhưng code JavaScript không đáng tin hoặc ép kiểu `any` vẫn có thể thay đổi dữ liệu; đối với dữ liệu cần ranh giới runtime nghiêm ngặt, cân nhắc bản sao, immutable model hoặc freeze ở nơi phù hợp.

### 4.2. Cập nhật bất biến thay vì mutate mảng đã công khai

```ts
// SAI: giữ cùng tham chiếu array và sửa trực tiếp.
this._lines().push(newLine);

// ĐÚNG: tạo mảng mới qua một lần ghi Signal.
this._lines.update(current => [
  ...current,
  newLine
]);
```

Với một phần tử đang có:

```ts
this._lines.update(current =>
  current.map(line =>
    line.courseId === targetId
      ? { ...line, quantity: line.quantity + 1 }
      : line
  )
);
```

Mảng mới và object mới thể hiện một bản cập nhật có ý nghĩa. Tránh gọi `set` với **cùng object đã sửa bên trong**, vì equality mặc định có thể không coi đó là thay đổi.

### 4.3. Không đưa bản sao mutable vào public API khác

Nếu có method:

```ts
getAll(): CartLine[] {
  return this._lines() as CartLine[];
}
```

thì bạn vừa cho consumer quyền thao tác trực tiếp trên mảng nguồn, dù đã có `asReadonly` cho property khác. Rà soát **mọi public getter, method và event output**, không chỉ một field `lines`.

Nếu consumer cần xuất dữ liệu để sửa nháp độc lập với store, trả **bản sao** theo đúng yêu cầu độ sâu, và đặt tên như `createEditableDraft()` để thể hiện đó không còn là nguồn live.

## 5. Thiết kế command API theo nghiệp vụ, không theo tên `set`

Đóng gói không chỉ có nghĩa đổi `public setState(next)` thành một method khác. Cần phân biệt API cấp thấp và lệnh diễn đạt **ý định người dùng**.

| API để lộ tùy ý | API giàu ý nghĩa hơn | Quy tắc service chịu trách nhiệm |
| --- | --- | --- |
| `setLines(lines)` | `addCourse(course)` | Trùng ID được gộp số lượng |
| `updateItem(id, arbitraryPatch)` | `setQuantity(id, quantity)` | Số lượng là số nguyên trong giới hạn |
| `setTotal(number)` | Không cần; dùng `computed` | Tổng từ đơn giá × số lượng |
| `removeAt(index)` | `removeCourse(courseId)` | Dùng identity ổn định, không dựa vị trí |
| `setState({ ... })` từ component | `clear()`, `restoreDraft(...)` nếu thực sự có | Mỗi command bảo vệ invariants |
| `setLoading(boolean)` từ template | `load(id)` hoặc `select(id)` | Service sở hữu vòng đời HTTP |

**Command** có thể trả `void`, `boolean`, `Result` hoặc Observable kết quả theo nhu cầu. Không cần biến mọi phương thức thành bất đồng bộ: mutation Signal thuần có thể xử lý đồng bộ và test dễ dàng.

### 5.1. Đặt validation ở biên command

Ví dụ số lượng hàng mua:

- `quantity` phải là số nguyên an toàn.
- Chấp nhận `quantity = 0` như lệnh xóa khỏi giỏ.
- Chặn số âm và số vượt giới hạn được định nghĩa.
- Không tạo hai dòng có cùng `courseId`.
- Nếu course chưa có, `setQuantity` không được âm thầm tạo dòng không có giá.

Các quy tắc này thuộc về service, không phân tán vào từng component. Template có thể disable nút trừ khi quantity = 1 để UX tốt, nhưng service vẫn phải tự bảo vệ vì consumer khác cũng có thể gọi nó.

### 5.2. Đừng đặt API `setState(partial)` làm cổng ghi duy nhất nếu có invariants liên trường

```ts
// Dễ cho consumer đưa dữ liệu bất nhất:
setState(patch: Partial<CartState>): void {
  this._state.update(state => ({ ...state, ...patch }));
}
```

Nếu state có `lines`, `totalVnd` và `canCheckout`, consumer có thể chỉ sửa một trường khiến phần còn lại lệch. Hãy **giữ nguồn tối thiểu** và tính các giá trị còn lại bằng `computed`.

Trong một số hệ thống, setter generic là hợp lệ ở lớp infrastructure được kiểm soát chặt, nhưng không phải API thích hợp để mọi component thực hiện mutation nghiệp vụ.

## 6. Ví dụ Angular hoàn chỉnh: `CartStateService`

Ta xây một service giỏ hàng cho khóa học. Đây là state **trong bộ nhớ client**, không phải dữ liệu thanh toán có giá trị pháp lý. Backend thực tế vẫn phải tính lại đơn giá và xác thực quyền mua khi checkout.

### 6.1. Dữ liệu và hợp đồng

```ts
export interface CatalogCourse {
  readonly id: string;
  readonly title: string;
  readonly unitPriceVnd: number;
}

export interface CartLine {
  readonly courseId: string;
  readonly title: string;
  readonly unitPriceVnd: number;
  readonly quantity: number;
}
```

Bất biến của giỏ hàng:

1. Mỗi `courseId` xuất hiện tối đa một lần.
2. `quantity` trong mỗi dòng là số nguyên từ **1 đến 99**.
3. `unitPriceVnd` không âm và là số nguyên an toàn (đơn vị **VND**).
4. `subtotalVnd` tính từ tất cả dòng, không lưu thành một WritableSignal thứ hai.
5. Consumer chỉ có quyền đọc `lines` và các `computed`; muốn thay đổi phải gọi command.

### 6.2. Mã service

```ts
import { Injectable, computed, signal } from '@angular/core';

export interface CatalogCourse {
  readonly id: string;
  readonly title: string;
  readonly unitPriceVnd: number;
}

export interface CartLine {
  readonly courseId: string;
  readonly title: string;
  readonly unitPriceVnd: number;
  readonly quantity: number;
}

const MAX_QUANTITY = 99;

@Injectable({ providedIn: 'root' })
export class CartStateService {
  // Quyền ghi thuộc về class.
  private readonly _lines = signal<readonly CartLine[]>([]);

  // Consumer nhận bề mặt đọc.
  readonly lines = this._lines.asReadonly();

  // Không lưu các giá trị dẫn xuất thành state có thể ghi.
  readonly totalQuantity = computed(() =>
    this._lines().reduce((sum, line) => sum + line.quantity, 0)
  );

  readonly subtotalVnd = computed(() =>
    this._lines().reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    )
  );

  readonly isEmpty = computed(() => this._lines().length === 0);

  readonly canCheckout = computed(() =>
    !this.isEmpty() &&
    this.totalQuantity() > 0 &&
    Number.isSafeInteger(this.subtotalVnd())
  );

  addCourse(course: CatalogCourse): void {
    const id = course.id.trim();

    if (!id || !course.title.trim()) {
      throw new Error('Mã và tên khóa học không được rỗng.');
    }

    if (
      !Number.isSafeInteger(course.unitPriceVnd) ||
      course.unitPriceVnd < 0
    ) {
      throw new RangeError('Đơn giá VND phải là số nguyên không âm.');
    }

    this._lines.update(current => {
      const existing = current.find(line => line.courseId === id);

      if (!existing) {
        return [
          ...current,
          {
            courseId: id,
            title: course.title.trim(),
            unitPriceVnd: course.unitPriceVnd,
            quantity: 1
          }
        ];
      }

      if (existing.quantity >= MAX_QUANTITY) {
        throw new RangeError('Số lượng đã đạt giới hạn.');
      }

      // Một ID duy nhất; tăng số lượng theo trạng thái mới nhất.
      return current.map(line =>
        line.courseId === id
          ? { ...line, quantity: line.quantity + 1 }
          : line
      );
    });
  }

  setQuantity(courseId: string, quantity: number): void {
    if (
      !Number.isSafeInteger(quantity) ||
      quantity < 0 ||
      quantity > MAX_QUANTITY
    ) {
      throw new RangeError('Số lượng phải là số nguyên từ 0 đến 99.');
    }

    const id = courseId.trim();

    this._lines.update(current => {
      if (!current.some(line => line.courseId === id)) {
        throw new Error('Không tìm thấy khóa học trong giỏ hàng.');
      }

      if (quantity === 0) {
        return current.filter(line => line.courseId !== id);
      }

      return current.map(line =>
        line.courseId === id
          ? { ...line, quantity }
          : line
      );
    });
  }

  removeCourse(courseId: string): void {
    const id = courseId.trim();

    // Idempotent: gọi lại khi đã xóa không sinh lỗi.
    this._lines.update(current =>
      current.some(line => line.courseId === id)
        ? current.filter(line => line.courseId !== id)
        : current
    );
  }

  clear(): void {
    this._lines.set([]);
  }
}
```

### 6.3. Vì sao mã này đúng ranh giới mutation?

- `_lines` có kiểu `WritableSignal<readonly CartLine[]>` nhưng là **private**.
- `lines` có kiểu `Signal<readonly CartLine[]>`; template và component có thể **đọc**, không thể `set` qua API công khai.
- `addCourse`, `setQuantity`, `removeCourse` và `clear` là **các điểm ghi duy nhất**.
- Mọi trường hợp ghi đều thông qua `set` hoặc `update` với **mảng mới**; không gọi `push`/`splice` lên dữ liệu nguồn.
- `totalQuantity`, `subtotalVnd`, `isEmpty`, `canCheckout` được tính từ nguồn, không phải được đồng bộ bằng `effect`.
- Tất cả component dùng **cùng** quy tắc quantity và identity của khóa học.

### 6.4. Vì sao `update` thường phù hợp hơn đọc snapshot rồi `set`?

Hai kiểu code:

```ts
// Kém phù hợp nếu snapshot bị giữ để dùng sau:
const snapshot = this._lines();

asyncTask().then(() => {
  this._lines.set([...snapshot, newLine]);
});
```

Nếu có mutation khác xảy ra giữa lúc lấy snapshot và callback hoàn thành, `set([...snapshot,...])` có thể **ghi đè một thay đổi hợp lệ mới hơn**.

Với cập nhật đồng bộ, ưu tiên:

```ts
this._lines.update(current => [
  ...current,
  newLine
]);
```

Hàm update nhận **state hiện tại tại thời điểm mutation**. Khi một tác vụ bất đồng bộ hoàn tất, service vẫn cần xác định request/command còn hợp lệ hay không; `update` giúp tránh snapshot cũ cho biến đổi cục bộ, nhưng **không tự giải quyết race giữa những tác vụ HTTP**.

### 6.5. Bất biến về số tiền là trách nhiệm server trong giao dịch thật

`subtotalVnd` chỉ phục vụ hiển thị. Một consumer độc hại có thể sửa JS hoặc gọi API ngoài ứng dụng; backend checkout không được tin vào giá gửi từ browser. Khi thực hiện thanh toán, server phải kiểm tra khóa học, giá bán hiện hành, khuyến mãi, tồn kho/quyền truy cập và tổng đơn hàng.

Đóng gói mutation bảo vệ **tính nhất quán trong client code**; bảo mật và tính toàn vẹn của giao dịch vẫn thuộc hệ thống server.

## 7. Component chỉ đọc Signal và gửi command

Một component Angular chỉ cần inject service. Không phải chuyển mọi field của service thành `signal` cục bộ thứ hai.

```ts
import { Component, inject } from '@angular/core';
import { CartStateService } from './cart-state.service';

@Component({
  selector: 'app-cart',
  standalone: true,
  template: `
    <h2>Giỏ hàng khóa học</h2>

    <button type="button" (click)="addDemoCourse()">
      Thêm Angular Signals
    </button>

    @for (line of cart.lines(); track line.courseId) {
      <section>
        <strong>{{ line.title }}</strong>
        <span> — {{ line.quantity }} khóa học</span>

        <button
          type="button"
          (click)="cart.setQuantity(line.courseId, line.quantity - 1)">
          -
        </button>

        <button
          type="button"
          [disabled]="line.quantity >= 99"
          (click)="cart.setQuantity(line.courseId, line.quantity + 1)">
          +
        </button>

        <button
          type="button"
          (click)="cart.removeCourse(line.courseId)">
          Xóa
        </button>
      </section>
    } @empty {
      <p>Giỏ hàng chưa có khóa học.</p>
    }

    <p>Tổng số lượng: {{ cart.totalQuantity() }}</p>
    <p>Tạm tính (VND): {{ cart.subtotalVnd() }}</p>

    <button type="button" [disabled]="!cart.canCheckout()">
      Tiếp tục thanh toán
    </button>
  `
})
export class CartComponent {
  readonly cart = inject(CartStateService);

  addDemoCourse(): void {
    this.cart.addCourse({
      id: 'c1',
      title: 'Angular Signals',
      unitPriceVnd: 250_000
    });
  }
}
```

Component trên **không** làm việc sau:

```ts
// Không hợp lệ:
// this.cart.lines.set(...);

// Không cần đồng bộ bản sao:
// effect(() => this.localLines.set(this.cart.lines()));

// Không cần tự cập nhật subtotal:
// this.subtotal.set(this.cart.lines().reduce(...));
```

Template có thể gọi method nghiệp vụ công khai để biểu đạt hành động. Nếu yêu cầu cần confirm, analytics hoặc xử lý lỗi, component có thể gọi một handler của chính nó rồi chuyển sang command service; **không vì vậy mà lộ `_lines`**.

### 7.1. UI validation không thay thế service validation

Nút “+” bị disable tại quantity 99. Nhưng một unit test, một component khác hoặc một luồng code vẫn có thể gọi `setQuantity(id, 100)`. Service vẫn kiểm tra phạm vi. UI hỗ trợ trải nghiệm; service chịu trách nhiệm về quy tắc state trong ứng dụng.

### 7.2. Không nên tạo component field có quyền ghi chỉ để mirror service

Phản ví dụ:

```ts
readonly localLines = signal<readonly CartLine[]>([]);

constructor() {
  effect(() => this.localLines.set(this.cart.lines()));
}
```

`localLines` lúc này là một bản sao writable của dữ liệu đã có ở `cart.lines`, tạo thêm nguy cơ lệch. Nếu cần danh sách được lọc theo từ khóa local:

```ts
readonly filter = signal('');

readonly visibleLines = computed(() => {
  const q = this.filter().trim().toLowerCase();

  return this.cart.lines().filter(line =>
    line.title.toLowerCase().includes(q)
  );
});
```

Đó là **dẫn xuất** hợp lý, không phải trạng thái nguồn thứ hai.

## 8. Kiểm thử mutation và giao diện đọc

### 8.1. Khởi tạo service trong TestBed

```ts
import { TestBed } from '@angular/core/testing';
import { CartStateService } from './cart-state.service';

describe('CartStateService', () => {
  let cart: CartStateService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [CartStateService]
    });

    cart = TestBed.inject(CartStateService);
  });

  it('khởi đầu rỗng và tổng tiền bằng 0', () => {
    expect(cart.lines()).toEqual([]);
    expect(cart.totalQuantity()).toBe(0);
    expect(cart.subtotalVnd()).toBe(0);
    expect(cart.isEmpty()).toBeTrue();
    expect(cart.canCheckout()).toBeFalse();
  });
});
```

### 8.2. Thêm cùng ID phải gộp số lượng

```ts
it('chỉ tạo một dòng cho cùng courseId', () => {
  const angular = {
    id: 'c1',
    title: 'Angular Signals',
    unitPriceVnd: 250_000
  };

  cart.addCourse(angular);
  cart.addCourse(angular);

  expect(cart.lines().length).toBe(1);
  expect(cart.lines()[0].courseId).toBe('c1');
  expect(cart.lines()[0].quantity).toBe(2);
  expect(cart.totalQuantity()).toBe(2);
  expect(cart.subtotalVnd()).toBe(500_000);
});
```

Với cùng course ID, service không lưu hai dòng trùng. Điều đó làm việc tính tổng và xử lý số lượng nhất quán ở mọi component.

### 8.3. Thêm khóa học khác và sửa số lượng

```ts
it('tính tổng tiền từ state nguồn và cập nhật đồng bộ', () => {
  cart.addCourse({
    id: 'c1',
    title: 'Angular Signals',
    unitPriceVnd: 250_000
  });
  cart.addCourse({
    id: 'c2',
    title: 'RxJS',
    unitPriceVnd: 180_000
  });

  cart.setQuantity('c1', 2);

  // 2 * 250000 + 1 * 180000
  expect(cart.totalQuantity()).toBe(3);
  expect(cart.subtotalVnd()).toBe(680_000);
  expect(cart.canCheckout()).toBeTrue();

  cart.setQuantity('c1', 0); // Xóa c1 bằng quy tắc command.
  expect(cart.lines().map(line => line.courseId)).toEqual(['c2']);
  expect(cart.totalQuantity()).toBe(1);
  expect(cart.subtotalVnd()).toBe(180_000);

  cart.clear();
  expect(cart.isEmpty()).toBeTrue();
  expect(cart.subtotalVnd()).toBe(0);
});
```

Không cần `fakeAsync` hoặc flush effect: `computed` đọc dữ liệu dẫn xuất mới đồng bộ sau khi service thay đổi nguồn.

### 8.4. Validation được tập trung trong service

```ts
it('từ chối số lượng và giá không hợp lệ', () => {
  expect(() => cart.addCourse({
    id: 'c1',
    title: 'Angular Signals',
    unitPriceVnd: -100
  })).toThrowError(RangeError);

  cart.addCourse({
    id: 'c1',
    title: 'Angular Signals',
    unitPriceVnd: 250_000
  });

  expect(() => cart.setQuantity('c1', -1))
    .toThrowError(RangeError);

  expect(() => cart.setQuantity('c1', 100))
    .toThrowError(RangeError);

  expect(() => cart.setQuantity('khong-co', 1))
    .toThrowError(Error);

  expect(cart.lines()).toEqual([{
    courseId: 'c1',
    title: 'Angular Signals',
    unitPriceVnd: 250_000,
    quantity: 1
  }]);
});
```

Việc test trạng thái vẫn hợp lệ sau khi command bị từ chối giúp phát hiện những mutation một nửa. Nếu một command cần cập nhật nhiều trường nguồn, ưu tiên một lần `_state.update(...)` trả object mới có cấu trúc nhất quán, thay vì lần lượt `set` nhiều field không liên quan rồi hy vọng mọi consumer chỉ đọc sau khi xong.

### 8.5. Giao diện không cho consumer gọi `set`

Đây là kiểm tra TypeScript hơn là runtime unit test:

```ts
import { Signal } from '@angular/core';

function renderCart(lines: Signal<readonly CartLine[]>): number {
  return lines().length;
}

// Hợp lệ:
renderCart(cart.lines);

// Các dòng sau phải không compile nếu bỏ comment:
// cart.lines.set([]);
// cart.lines.update(current => current.slice(1));
```

Nếu dùng `@ts-expect-error` trong file kiểm thử kiểu, hãy bảo đảm TypeScript thực sự kiểm tra file đó. Trong bài học này không cố tình thêm lỗi compile vào ứng dụng minh họa.

**Giới hạn:** người có quyền sửa mã hoặc gọi `as any` luôn có thể bypass TypeScript; đó không phải mục tiêu bảo mật của API service.

## 9. Async state: vẫn đóng gói quyền ghi khi có HTTP

Dịch vụ trạng thái thường không chỉ lưu giỏ hàng đồng bộ. Một màn hình chi tiết có thể yêu cầu:

1. Component yêu cầu chọn khóa học ID `A`.
2. Service tải `GET /api/courses/A` và đánh dấu `loading`.
3. Người dùng chọn `B` trong lúc A chưa xong.
4. Service hủy đăng ký HTTP A, tải B.
5. B trả trước, A trả muộn; UI vẫn phải hiển thị B.
6. Một HTTP lỗi chỉ chuyển state `error` cho yêu cầu hiện tại, không khiến luồng input chết.

Không nên công khai:

```ts
readonly loading = signal(false);
readonly error = signal<string | null>(null);
readonly course = signal<CourseDetail | null>(null);
```

Nếu các property trên công khai dưới dạng WritableSignal, component có thể đặt `loading=false` trước khi HTTP xong, hoặc ghi một response cũ vào `course`.

### 9.1. Mô hình trạng thái rõ các nhánh

```ts
interface CourseDetail {
  readonly id: string;
  readonly title: string;
}

type DetailState =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; course: CourseDetail }
  | { kind: 'error'; id: string; message: string };
```

Union state tránh những tổ hợp vô nghĩa như `loading=true` cùng `error` cũ và `course` khác ID mà không có hợp đồng rõ ràng.

### 9.2. Ví dụ service đọc dữ liệu với private source

```ts
import {
  DestroyRef,
  Injectable,
  computed,
  inject,
  signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

interface CourseDetail {
  readonly id: string;
  readonly title: string;
}

type DetailState =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; course: CourseDetail }
  | { kind: 'error'; id: string; message: string };

@Injectable({ providedIn: 'root' })
export class CourseDetailsStateService {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  // Hai nguồn ghi chỉ thuộc về service.
  private readonly _selectedId = signal<string | null>(null);
  private readonly _result = signal<DetailState>({ kind: 'idle' });

  // Consumer chỉ được đọc ID.
  readonly selectedId = this._selectedId.asReadonly();

  // Khi input vừa đổi nhưng emission RxJS chưa xử lý,
  // không để kết quả của ID trước bị hiển thị như ID mới.
  readonly view = computed<DetailState>(() => {
    const id = this._selectedId();
    const result = this._result();

    if (id === null) return { kind: 'idle' };

    return result.kind !== 'idle' && result.id === id
      ? result
      : { kind: 'loading', id };
  });

  constructor() {
    // Chỉ một cầu nối và một subscription trong vòng đời service.
    toObservable(this._selectedId).pipe(
      switchMap(id => {
        if (id === null) {
          return of<DetailState>({ kind: 'idle' });
        }

        return this.http.get<CourseDetail>(
          '/api/courses/' + encodeURIComponent(id)
        ).pipe(
          map((course): DetailState => {
            if (course.id !== id) {
              throw new Error('Response mang sai course ID.');
            }

            return { kind: 'ready', id, course };
          }),
          startWith({
            kind: 'loading',
            id
          } as DetailState),
          // Lỗi ở inner: ID tiếp theo vẫn có thể tải.
          catchError(() => of<DetailState>({
            kind: 'error',
            id,
            message: 'Không thể tải khóa học.'
          }))
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(state => this._result.set(state));
  }

  selectCourse(rawId: string | null): void {
    const id = rawId?.trim() || null;
    this._selectedId.set(id);
  }

  clearSelection(): void {
    this._selectedId.set(null);
  }
}
```

### 9.3. Service này giữ quyền ghi ở đâu?

- Component chỉ gọi `selectCourse(id)` hoặc `clearSelection()`; không thể gọi `_selectedId.set`.
- Observable trả kết quả HTTP được subscribe **bên trong service**; chỉ service có quyền ghi `_result`.
- `view` là **computed** dựa trên ID hiện tại và kết quả HTTP tương ứng.
- `switchMap` hủy inner HTTP cũ khi **emission ID mới** đến; `catchError` trong inner giúp một lỗi không làm chết nguồn ID.
- `takeUntilDestroyed` ràng buộc subscription với **DestroyRef của service** (không phải bất kỳ component nào đang đọc service).
- Nếu `selectCourse('B')` được gọi khi `_result` đang là dữ liệu của A, `view()` lập tức chọn nhánh `loading B` nếu kết quả cũ có ID khác, thay vì tiếp tục hiển thị A như dữ liệu B.

**Giới hạn quan trọng:** `view` ở đây so khớp ID để ngăn dữ liệu A hiển thị dưới lựa chọn B. Nó **không** tự giải quyết mọi race `A → B → A` khi request A cũ và request A mới có cùng ID. `switchMap` mới là cơ chế ngắt inner cũ; nếu kết hợp API callback không thể hủy với nhiều writer song song, cần thêm **request ID/generation** để kiểm tra phiên yêu cầu.

### 9.4. Vì sao không gọi HTTP bằng `effect` rồi tự gán state?

Một effect kiểu:

```ts
effect(() => {
  const id = this._selectedId();
  if (!id) return;

  this.http.get<CourseDetail>('/api/courses/' + id).subscribe(course => {
    this._result.set({ kind: 'ready', id, course });
  });
});
```

có thể tạo các subscription HTTP độc lập sau mỗi lần ID đổi. Nếu không cleanup, A trả chậm sẽ có cơ hội ghi đè B. `switchMap` quản lý hủy theo input thích hợp hơn với màn hình đọc dữ liệu mới nhất.

Với thao tác ghi server (thêm vào giỏ, lưu thanh toán), **không dùng `switchMap` vô điều kiện**: hủy request ở client không chứng minh backend đã rollback. Những command bất đồng bộ cần chính sách riêng như `concatMap`, `exhaustMap`, idempotency và phản hồi xác nhận.

### 9.5. Nếu service là singleton root

Trong ví dụ `providedIn: 'root'`, `CourseDetailsStateService` có thể sống qua nhiều màn hình. Hủy một component đang đọc `view` **không tự hủy** subscription thuộc service root. Đó có thể là đúng nếu state dùng chung; nếu không, cung cấp service theo phạm vi component hoặc route.

Đừng chuyển mọi dịch vụ thành singleton chỉ vì muốn tránh tạo service mới: một singleton cho **lựa chọn đang xem** có thể gây xung đột giữa hai màn hình mở cùng lúc. Chọn phạm vi owner theo ý nghĩa trạng thái.

## 10. Trường hợp RxJS truyền thống: `BehaviorSubject` cũng phải được che quyền `next`

Trước Signals, nhiều Angular service lưu state bằng `BehaviorSubject`. Nguyên tắc đóng gói hoàn toàn giống nhau.

### 10.1. Ví dụ sai: public Subject

```ts
import { BehaviorSubject } from 'rxjs';

class UnsafeCourseSelection {
  readonly selectedId$ = new BehaviorSubject<string | null>(null);
}

// Mọi consumer có thể làm:
selection.selectedId$.next('ID-bất-kỳ');
selection.selectedId$.complete(); // Đóng nguồn chung.
```

Khi công khai `BehaviorSubject`, consumer không chỉ có quyền phát `next` mà còn có thể gọi `error`/`complete`. Điều này làm quyền sở hữu vòng đời và dữ liệu trở nên mơ hồ.

### 10.2. Mẫu đúng: private Subject + public Observable

```ts
import { Injectable } from '@angular/core';
import { BehaviorSubject, distinctUntilChanged } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class LegacySelectionService {
  private readonly selectedIdSubject =
    new BehaviorSubject<string | null>(null);

  readonly selectedId$ = this.selectedIdSubject.asObservable().pipe(
    distinctUntilChanged()
  );

  select(id: string | null): void {
    const next = id?.trim() || null;
    this.selectedIdSubject.next(next);
  }
}
```

Consumer có thể `subscribe` hoặc dùng `AsyncPipe`, nhưng không thể gọi `selectedId$.next(...)`. Nếu cần dùng Signals trong một component, chỉ gọi `toSignal(selectedId$)` **một lần** trong injection context phù hợp; không tạo bridge trong getter/template.

### 10.3. `asObservable()` không deep-freeze dữ liệu

Nếu `BehaviorSubject` phát một mảng chứa object mutable, subscriber vẫn có thể giữ tham chiếu và sửa nội dung. Vì thế vẫn cần:

- Kiểu `readonly T[]` và các field object `readonly`.
- Mutation bất biến ở service.
- Không trả trực tiếp các object nội bộ mutable cho consumer có khả năng sửa chúng.
- Giới hạn quyền ghi ở API source, không chỉ đổi tên `subject` thành `observable`.

### 10.4. Không tạo cả Signal và BehaviorSubject làm hai nguồn ghi cho cùng một dữ liệu

```ts
// Anti-pattern nếu cả hai đều được tự set/next từ nhiều nơi.
private readonly _itemsSignal = signal<Course[]>([]);
private readonly _itemsSubject = new BehaviorSubject<Course[]>([]);
```

Nếu cả hai cùng đại diện một danh sách, cần câu trả lời rõ: **cái nào là nguồn sự thật?** Với ứng dụng thiên về Signals, có thể giữ Signal nguồn rồi dùng `toObservable(this._itemsSignal)` **một lần** khi consumer cần RxJS. Với hệ thống RxJS có sẵn, có thể giữ private BehaviorSubject và chuyển sang Signal bằng `toSignal` ở ranh giới thích hợp.

Không cần hai nguồn writable chỉ để hỗ trợ hai kiểu API đọc.

## 11. NgRx: đóng gói mutation bằng action và reducer

Trong NgRx Store, component không gọi `store.setState(...)` để sửa trực tiếp state toàn cục. Thay vào đó:

1. Component hoặc facade **dispatch action** biểu diễn ý định.
2. Reducer kiểm tra action và tạo state mới **thuần, bất biến**.
3. Selector hoặc `selectSignal` cung cấp dữ liệu đọc.
4. NgRx Effect điều phối tác vụ bất đồng bộ theo action khi cần.

Ví dụ một facade mỏng:

```ts
import { Injectable, inject } from '@angular/core';
import { Store } from '@ngrx/store';

// CartActions, selectCartLines, selectCartSubtotalVnd
// là những thành phần được định nghĩa trong feature NgRx thật.

@Injectable({ providedIn: 'root' })
export class CartFacade {
  private readonly store = inject(Store);

  readonly lines = this.store.selectSignal(selectCartLines);

  readonly subtotalVnd = this.store.selectSignal(
    selectCartSubtotalVnd
  );

  addCourse(courseId: string): void {
    this.store.dispatch(
      CartActions.addCourseRequested({ courseId })
    );
  }

  setQuantity(courseId: string, quantity: number): void {
    this.store.dispatch(
      CartActions.quantityChanged({ courseId, quantity })
    );
  }
}
```

Các token `CartActions`, `selectCartLines` và `selectCartSubtotalVnd` chỉ là tên ví dụ. Cần import action/selector thật của feature khi triển khai. Bất biến về quantity hoặc quyền mua phải được đặt tại lớp nghiệp vụ thích hợp, không mặc định tin mọi action payload.

### 11.1. Cùng một nguyên tắc, các bề mặt khác nhau

| Kiến trúc | Nguồn mutation | API đọc | API ghi có kiểm soát |
| --- | --- | --- | --- |
| Signals service | `private WritableSignal` | `asReadonly()`, `computed` | Public command method |
| RxJS service | `private BehaviorSubject/Subject` | `asObservable()` + operators | Method gọi `next` |
| NgRx Store | State do reducer sở hữu | Selector / `selectSignal` | Action → reducer/Effect |
| NgRx SignalStore | State và phương thức do feature store định nghĩa | Computed/selectors trong store | Methods/patchState bên trong store |

NgRx có thể phù hợp khi nhiều feature cần trạng thái chia sẻ, action audit, effect phức tạp hoặc developer tooling. Nhưng một service Signal nhỏ và có ranh giới đúng có thể đủ cho trạng thái cục bộ; không cần chọn NgRx chỉ để che `set`.

### 11.2. Không dispatch action chỉ để lưu dữ liệu dẫn xuất

Nếu Store đã lưu `lines`, tổng tiền nên là **selector dẫn xuất** hoặc `computed` từ Signal đọc Store. Không cần action `setTotalVnd` sau mỗi lần `addCourse`: nó biến số tổng tiền thành một nguồn ghi độc lập và dễ lệch.

## 12. Chọn phạm vi DI: quyền ghi đúng nhưng owner vẫn có thể sai

Service có `private _state` vẫn có thể bị dùng sai nếu sống ở phạm vi không phù hợp.

### 12.1. Singleton ở root

```ts
@Injectable({ providedIn: 'root' })
export class CartStateService { /* ... */ }
```

Phù hợp với giỏ hàng cần dùng chung giữa catalog, drawer và checkout trong **một phiên ứng dụng**. Nhưng nó có thể giữ dữ liệu qua các lần chuyển route. Khi đăng xuất hoặc đổi người dùng, cần có command/mô hình lifecycle để loại dữ liệu riêng tư; không để giỏ hàng của tài khoản A hiện cho tài khoản B.

### 12.2. Service cấp component hoặc feature

```ts
@Component({
  selector: 'app-course-editor',
  standalone: true,
  providers: [CourseEditorStateService],
  template: `<p>Editor state riêng của màn hình.</p>`
})
export class CourseEditorComponent {
  readonly editor = inject(CourseEditorStateService);
}
```

Khi cung cấp service trong `providers` của component, một instance gắn với component/injector tương ứng. Các component con có thể cùng dùng instance đó nếu resolve cùng injector, và state thường được dọn cùng scope.

### 12.3. Phân biệt share state và share code

- Hai màn hình có **dữ liệu độc lập** có thể cùng dùng **class service** nhưng khác instance.
- Nhiều component của **một feature** có thể cùng dùng một instance service theo route hoặc component cha.
- Dữ liệu toàn ứng dụng có thể do root service hoặc NgRx Store sở hữu.
- Dịch vụ HTTP chia sẻ có thể sống root, nhưng state “ID bản ghi đang chọn” có thể phải sống cục bộ.

Không có phạm vi nào luôn đúng cho mọi trạng thái. Hãy đặt câu hỏi: **ai là chủ sở hữu dữ liệu và khi nào dữ liệu phải được reset?**

### 12.4. SSR và dữ liệu theo người dùng

Trong server-side rendering, cần đặc biệt cẩn trọng với **biến module/global** hoặc singleton được chia sẻ giữa các request người dùng. Một cache hay state riêng tư đặt ngoài scope yêu cầu có thể lộ dữ liệu giữa phiên.

Đóng gói mutation không đủ để bảo đảm isolation của dữ liệu; scope injector, danh tính người dùng, xác thực và quy tắc cache đều phải được thiết kế theo runtime cụ thể.

## 13. Testing HTTP và tính đóng gói trong service async

Một kiểm thử đúng không chỉ xem “UI có đúng tên khóa học không?”; nó cần xác minh:

- Component đổi lựa chọn qua **command**, không ghi vào private state.
- URL/params đúng ID hiện tại.
- Request cũ bị hủy khi ID mới đến `switchMap`.
- Response cũ không ghi đè lựa chọn mới.
- Một request lỗi không làm chết nguồn ID.
- Destroy đúng scope hủy subscription, không gán nhầm vòng đời root service cho component.

### 13.1. Test hai ID với `HttpTestingController`

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';

describe('CourseDetailsStateService', () => {
  let details: CourseDetailsStateService;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        CourseDetailsStateService,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });

    details = TestBed.inject(CourseDetailsStateService);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify({ ignoreCancelled: true });
  });

  it('A bị thay bởi B và chỉ B trở thành kết quả hiện hành', () => {
    details.selectCourse('A');
    TestBed.tick(); // Đồng bộ bridge Signal -> Observable.

    const reqA = httpMock.expectOne('/api/courses/A');

    details.selectCourse('B');

    // view của service đã biết selection mới ngay khi command chạy.
    expect(details.selectedId()).toBe('B');
    expect(details.view()).toEqual({ kind: 'loading', id: 'B' });

    TestBed.tick();

    expect(reqA.cancelled).toBeTrue();

    const reqB = httpMock.expectOne('/api/courses/B');

    reqB.flush({ id: 'B', title: 'RxJS nâng cao' });
    TestBed.tick();

    expect(details.view()).toEqual({
      kind: 'ready',
      id: 'B',
      course: { id: 'B', title: 'RxJS nâng cao' }
    });
  });

  it('lỗi HTTP không chặn lượt chọn ID tiếp theo', () => {
    details.selectCourse('A');
    TestBed.tick();

    httpMock.expectOne('/api/courses/A').flush('Lỗi', {
      status: 503,
      statusText: 'Service Unavailable'
    });
    TestBed.tick();

    expect(details.view().kind).toBe('error');

    details.selectCourse('B');
    TestBed.tick();

    httpMock.expectOne('/api/courses/B').flush({
      id: 'B',
      title: 'Angular Signals'
    });
    TestBed.tick();

    expect(details.view().kind).toBe('ready');
  });
});
```

**Lưu ý:** `TestBed.tick()` là cách đồng bộ cơ chế hiệu ứng/tác vụ Angular trong những phiên bản có API này; khi tích hợp vào dự án thực tế, sử dụng cơ chế flush/fixture ổn định phù hợp phiên bản và runner. Test không gọi mạng thật và không cố `flush` một HTTP đã `cancelled`.

Trong test trên, service được tạo ở TestBed injector. Không nên kết luận việc destroy một component bất kỳ sẽ hủy service nếu component đó **không sở hữu instance service**.

### 13.2. Test quyền ghi theo contract public

```ts
// Những dòng sau KHÔNG được compile trên API công khai:
// details.selectedId.set('B');
// details.view.set({ kind: 'idle' });

// Cách hợp lệ:
details.selectCourse('B');
const selection = details.selectedId();
const state = details.view();
```

Trong codebase có kiểm thử type-level, có thể dùng những công cụ TypeScript phù hợp để bảo đảm API public không xuất `WritableSignal`. Kiểm thử runtime tập trung vào hành vi command và state; kiểm thử compile-time tập trung vào quyền truy cập.

### 13.3. Ma trận lỗi thường bị bỏ sót

| Trường hợp | Điều cần khẳng định |
| --- | --- |
| Component thử ghi `service.lines.set` | API public không cung cấp method này |
| Thêm trùng ID | Chỉ một dòng, số lượng tăng |
| Số lượng âm, quá 99, không nguyên | Command từ chối và state cũ không bị phá |
| Xóa dòng rồi gọi xóa lần nữa | Không phát sinh trạng thái lỗi không cần thiết |
| Cập nhật object/mảng | Tham chiếu dữ liệu mới, derived Signals được invalidated |
| Thay đổi dữ liệu nguồn | Tổng tiền và số lượng tính lại đúng |
| Hai component cùng scope | Đọc cùng một state có chủ sở hữu rõ |
| Hai feature độc lập | Không vô tình chia sẻ một “selected ID” toàn cục |
| Chọn A, rồi B khi HTTP A chưa xong | A bị hủy khi B phát vào pipeline |
| A trả sau khi đã bị hủy | Không được ghi đè B |
| HTTP B lỗi | UI biểu diễn lỗi B, nguồn ID vẫn sống |
| Đăng xuất/chuyển tài khoản | Dữ liệu riêng tư không bị giữ sai phạm vi |
| Service scope bị hủy | Subscription thuộc scope được teardown |

## 14. Các lỗi thiết kế thường gặp

### 14.1. Công khai `signal(...)` rồi đặt property `readonly`

`readonly state = signal(...)` vẫn là WritableSignal. Để component chỉ đọc, giữ private source và công khai `asReadonly()`.

### 14.2. Công khai `Subject`/`BehaviorSubject`

Consumer có thể gọi `next`, `error` và `complete` vào nguồn chung. Giữ Subject private, công khai `asObservable()`.

### 14.3. Public method `setAnything(nextState)` không có guard

Đổi cú pháp không đủ: consumer vẫn có thể đưa dữ liệu vi phạm bất biến. Command phải mang ý nghĩa nghiệp vụ và kiểm tra đầu vào.

### 14.4. Sử dụng `asReadonly` rồi tin rằng object đã immutable sâu

Đây là giao diện đọc của Signal; nội dung object/mảng vẫn là tham chiếu JS. Cần quy ước/kiểu dữ liệu immutable và cân nhắc clone/freeze ở ranh giới tin cậy phù hợp.

### 14.5. Mutate trực tiếp state rồi gọi `set` cùng reference

Một mảng/object bị sửa trong chỗ có thể không thông báo Signal change như kỳ vọng. Luôn cập nhật bằng bản sao phù hợp.

### 14.6. Dùng `effect` để copy các computed vào WritableSignal

`total = computed(...)` không cần `effect(() => totalWritable.set(...))`. Copy state làm tăng rủi ro trễ cập nhật và vòng phụ thuộc.

### 14.7. Lưu cùng một dữ liệu trong cả BehaviorSubject và Signal ghi

Nếu hai nguồn cùng được phép mutate, dễ lệch dữ liệu. Chọn một nơi sở hữu state, dùng cầu nối ở biên đọc nếu cần.

### 14.8. Gọi HTTP từ component rồi sửa state service trực tiếp

Không công khai `setLoading`, `setError`, `setCourse` như các setter tùy ý nếu service cần quản lý thứ tự request. Để service nhận lệnh `selectCourse`/`reload`, sở hữu HTTP và cập nhật state.

### 14.9. Coi `switchMap` là chính sách cho mọi mutation server

`switchMap` phù hợp với đọc dữ liệu “lựa chọn mới nhất”. Ghi bắt buộc hoàn tất cần xử lý riêng; hủy ở client không rollback server.

### 14.10. Dùng root service cho mọi state

Một lựa chọn ID cục bộ có thể bị thay bởi component khác nếu dùng singleton chung. Chọn scope DI đúng.

### 14.11. Đưa logic giá/khuyến mãi client thành “quyền kiểm soát” an toàn

Server phải xác thực quyền, tính giá thật và từ chối thao tác trái phép. Đóng gói client là tiêu chuẩn chất lượng code, không phải cơ chế bảo mật.

### 14.12. Không kiểm thử những mutation bị từ chối

Test chỉ có “thêm thành công” không đủ. Cần ca âm, không nguyên, quá giới hạn, ID không tồn tại, trùng ID và phép tính sau thay đổi.

## 15. Bài tập thực hành

Một dự án Angular có **dịch vụ trạng thái danh sách yêu thích khóa học**. Trạng thái ban đầu:

| Mã | Tên khóa học | Đơn giá VND | Có trong yêu thích? |
| --- | --- | ---: | --- |
| `C101` | Angular Signals | 250.000 | Có |
| `C202` | RxJS nâng cao | 180.000 | Có |
| `C303` | NgRx căn bản | 300.000 | Không |

Người dùng có thể thêm, bỏ yêu thích và tìm kiếm trong các khóa học đang yêu thích. Đồng thời, một component tóm tắt cần đọc số lượng và tổng giá trị tham khảo của những khóa học đang yêu thích.

### 15.1. Đề bài

1. Viết `FavoritesStateService` giữ `private readonly _favoriteCourses = signal<readonly FavoriteCourse[]>(...)` và công khai `readonly favoriteCourses = _favoriteCourses.asReadonly()`.
2. Định nghĩa `addFavorite(course)`, `removeFavorite(courseId)`, `clearFavorites()`; không có method public nào trả thẳng WritableSignal.
3. Thêm invariant: **mỗi ID có tối đa một bản ghi**, giá là số nguyên không âm, ID không rỗng; thêm trùng ID phải không tạo dòng thứ hai.
4. Viết `favoriteCount = computed(...)` và `totalReferenceVnd = computed(...)`. Không tạo state ghi cho hai kết quả này.
5. Component chỉ gọi command; không dùng `favoriteCourses.set` hoặc `Subject.next`.
6. Thêm `keyword = signal('')` cục bộ ở component, dùng `computed` để lọc favorites theo tên.
7. Viết test thêm C303, thêm trùng C101, xóa C202, xóa lần nữa và clear; kiểm tra invariant và các computed sau từng bước.
8. Nếu sau này yêu thích được đồng bộ với server, xác định service nào sở hữu HTTP và khi nào cần xử lý lỗi, retry, optimistic update/rollback hoặc cập nhật server-authoritative state.
9. Trình bày bản RxJS tương đương dùng private `BehaviorSubject` + public `asObservable`.
10. Nếu nhiều tính năng dùng NgRx, chỉ ra command method facade sẽ dispatch action nào và selector nào cung cấp dữ liệu đọc.

### 15.2. Gợi ý tự đối chiếu

Ban đầu:

```text
favorites: C101, C202
favoriteCount = 2
totalReferenceVnd = 250000 + 180000 = 430000
```

Sau khi thêm C303:

```text
favorites: C101, C202, C303
favoriteCount = 3
totalReferenceVnd = 730000
```

Thêm lại C101 không tạo dòng thứ tư; `favoriteCount` vẫn là **3** và tổng vẫn **730.000 VND**. Xóa C202: còn C101 + C303, count bằng **2**, tổng **550.000 VND**. Xóa C202 lần nữa không thay đổi kết quả. `clearFavorites()` làm count và tổng đều bằng **0**.

**Tự đánh giá:** mọi con số phải được đọc từ `computed` dựa trên cùng một nguồn favoriteCourses; các phương thức thêm/xóa phải giữ invariant; component chỉ có thể đọc bề mặt Signal public và gửi lệnh, không gọi `set`/`update` lên nguồn có quyền ghi.

## Ghi nhớ

- **Nguồn có quyền ghi thuộc service.** Dùng `private readonly _state = signal(...)` và công khai `_state.asReadonly()` cho consumer.
- **Đóng gói quyền ghi không chỉ là đặt tên private.** Thiết kế command mô tả ý định, validation và invariant ở cùng một nơi.
- **`readonly` không đồng nghĩa bất biến sâu.** Dùng kiểu dữ liệu readonly, cập nhật bất biến và kiểm soát tham chiếu object/mảng.
- **Giữ ít nguồn sự thật.** Các giá trị lọc, số lượng và tổng tiền nên dùng `computed`; không tạo Signal ghi phụ rồi dùng effect để đồng bộ.
- **RxJS và NgRx cũng có ranh giới tương tự.** Private `BehaviorSubject` + public `asObservable`, hoặc action/reducer + selector, giúp consumer không sửa nguồn chung tùy tiện.
- **Service phải có đúng scope DI.** Một instance root có thể sống lâu hơn component, còn state cục bộ nên do feature/component sở hữu khi phù hợp.
- **Bất đồng bộ cần chính sách rõ ràng.** Service có thể dùng `switchMap` cho đọc mới nhất, bắt lỗi trong inner và quản lý subscription; thao tác ghi server cần hợp đồng riêng.
- **Kiểm thử cả quyền ghi lẫn hành vi:** type-level API đọc, mutation hợp lệ/không hợp lệ, cập nhật immutable, dữ liệu dẫn xuất, HTTP lỗi thời và lifecycle.
