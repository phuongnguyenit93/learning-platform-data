# Writable signal và thao tác đọc giá trị hiện tại

Trong **ANGULAR_REACTIVE_PROGRAMMING**, Angular cần tổ chức **trạng thái hiện tại** (bộ đếm, bộ lọc, dữ liệu hiển thị) đồng thời xử lý các **luồng sự kiện bất đồng bộ** (biểu mẫu, HTTP, RxJS và NgRx). **Angular Signals** cung cấp một mô hình trạng thái đồng bộ có thể theo dõi phụ thuộc. Nền tảng của mô hình đó là **writable signal**: một nơi lưu giá trị có kiểu, đọc bằng lời gọi hàm, ghi bằng `set` và thay đổi dựa trên giá trị cũ bằng `update`.

Bài thuộc chương **Signals**, tập trung vào câu hỏi: *Làm thế nào tạo, đọc và cập nhật giá trị hiện tại của một writable signal đúng cách?* Những ví dụ tiếp theo phân biệt snapshot với dependency phản ứng, cập nhật bất biến, quyền sở hữu trạng thái và cách kết hợp với RxJS/NgRx để tránh trạng thái lỗi thời hoặc request không được hủy.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tạo `WritableSignal<T>` bằng `signal(initialValue)` và đọc giá trị hiện tại bằng `mySignal()`.
2. Phân biệt **đối tượng Signal** với **giá trị Signal đang lưu**, tránh đọc một lần rồi tưởng giá trị snapshot sẽ tự cập nhật.
3. Sử dụng `set(newValue)` và `update(current => newValue)` đúng vai trò, đặc biệt với object và array.
4. Hiểu so sánh `Object.is`, theo dõi phụ thuộc của `computed` và template Angular.
5. Kiểm soát quyền ghi bằng `asReadonly()` và thiết kế state có owner rõ ràng trong component/service.
6. Phân biệt state đồng bộ của Signals với sự kiện RxJS, HTTP và NgRx Store/Effects; viết unit test cho chuyển đổi trạng thái.

## 2. Writable signal là gì?

Một writable signal luôn có một **giá trị hiện tại**. Nó không phải một hàng đợi sự kiện hay một Promise chờ kết quả: bạn có thể đọc giá trị nó đang giữ ngay tại thời điểm gọi.

```ts
import { signal } from '@angular/core';

const count = signal(0);

console.log(count()); // 0: đọc giá trị hiện tại.

count.set(5);
console.log(count()); // 5.

count.update(previous => previous + 1);
console.log(count()); // 6.
```

`signal(0)` **không trả về số 0**; nó trả về một **WritableSignal<number>**, tức một đối tượng callable có thêm phương thức ghi. `count()` đọc số hiện tại, `count.set(...)` ghi đè và `count.update(...)` tính giá trị mới từ giá trị cũ.

```text
                         WritableSignal<number>
                              giá trị = 0
count()          ── đọc ─────────────────────> 0
count.set(5)     ── ghi ───> giá trị = 5
count()          ── đọc ─────────────────────> 5
count.update(...)── ghi ───> giá trị = 6
count()          ── đọc ─────────────────────> 6
```

Nếu gọi `set(1)` rồi `set(2)` liên tiếp, trạng thái hiện tại cuối cùng là `2`. Consumer dựa trên tính toán phản ứng không nhất thiết xử lý từng lệnh ghi như hai event độc lập. Khi nghiệp vụ cần ghi nhận **mọi thao tác**, hãy mô hình hóa chúng bằng event stream hoặc command riêng; signal phản ánh **giá trị hiện hành**.

### 2.1. Khác biến JavaScript thông thường ở đâu?

```ts
let plainCount = 0;
const reactiveCount = signal(0);

plainCount = 3;
reactiveCount.set(3);

console.log(plainCount);       // 3.
console.log(reactiveCount());  // 3.
```

Cả hai đều đọc được đồng bộ. Khác biệt là Angular có thể **ghi nhận việc đọc Signal trong ngữ cảnh phản ứng**, ví dụ một `computed` hoặc template, và cập nhật các phụ thuộc khi signal thay đổi. Việc đọc biến JavaScript thông thường không tạo cơ chế phụ thuộc này.

## 3. Khai báo kiểu rõ ràng với TypeScript

TypeScript thường suy luận kiểu từ giá trị khởi tạo:

```ts
import { WritableSignal, signal } from '@angular/core';

const quantity = signal(1);
// Kiểu suy ra: WritableSignal<number>.

const title: WritableSignal<string> = signal('Angular');
title.set('Signals');

const selectedId = signal<number | null>(null);
selectedId.set(42);
selectedId.set(null);
```

`signal(null)` thường chỉ suy luận kiểu `WritableSignal<null>`; vì vậy `set(42)` không hợp lệ. Nếu có trạng thái **chưa chọn** và **đã chọn**, phải khai báo union `number | null` từ đầu.

Một union trạng thái nghiệp vụ còn giúp ngăn giá trị sai:

```ts
type RequestStatus = 'idle' | 'loading' | 'success' | 'error';

const requestStatus = signal<RequestStatus>('idle');
requestStatus.set('loading');
requestStatus.set('success');

// requestStatus.set('done'); // Lỗi TypeScript: không thuộc union.
```

### 3.1. Mảng rỗng và object

```ts
interface Todo {
  id: number;
  title: string;
  done: boolean;
}

const todos = signal<readonly Todo[]>([]);
const selectedTodo = signal<Todo | null>(null);
```

Khai báo `readonly Todo[]` giúp nơi sử dụng biết rằng **không nên sửa mảng trực tiếp**. Tuy nhiên đây là kiểm tra kiểu lúc biên dịch, không tự làm mảng/object bị đóng băng khi JavaScript chạy. Với dữ liệu lấy từ HTTP, generic TypeScript cũng không thay thế bước xác thực runtime khi API có thể trả dữ liệu sai hợp đồng.

## 4. Đọc giá trị hiện tại: `state()`

Một signal được đọc bằng cách **gọi nó như hàm không tham số**:

```ts
const priceVnd = signal(120_000);
const capturedPrice = priceVnd();

console.log(capturedPrice); // 120000.

priceVnd.set(150_000);
console.log(capturedPrice); // 120000: snapshot cũ.
console.log(priceVnd());    // 150000: đọc lại state hiện tại.
```

**Snapshot không phải Signal.** Biến `capturedPrice` chỉ chứa một con số được lấy tại thời điểm gọi `priceVnd()`. Giá trị đó không tự được ghi lại khi signal đổi.

Khi cần giá trị suy ra **được cập nhật theo dependency**, sử dụng `computed`:

```ts
import { computed, signal } from '@angular/core';

const price = signal(120_000);
const quantity = signal(2);
const totalVnd = computed(() => price() * quantity());

console.log(totalVnd()); // 240000.
quantity.set(3);
console.log(totalVnd()); // 360000.
```

`computed` là **read-only signal**: nó có thể được đọc bằng `totalVnd()` nhưng không có `totalVnd.set(...)`. Phép tính được Angular cache và đánh dấu cần tính lại khi các dependency đã đọc thay đổi.

### 4.1. Các cú pháp dễ nhầm

| Biểu thức | Ý nghĩa | Nhận xét |
| --- | --- | --- |
| `count` | Tham chiếu đến đối tượng Signal. | Dùng khi truyền Signal cho nơi khác. |
| `count()` | Giá trị hiện tại. | **Đúng** khi cần đọc dữ liệu. |
| `count.set(10)` | Thay giá trị. | Chỉ có trên writable signal. |
| `count.update(n => n + 1)` | Tính giá trị mới dựa trên giá trị hiện tại. | Chỉ có trên writable signal. |
| `count.value` | Giả định Signal có thuộc tính `value`. | **Sai** với API Signals của Angular. |
| `count.subscribe(...)` | Giả định Signal là Observable. | **Sai**; phải dùng mô hình phản ứng/bridge phù hợp. |
| `const snapshot = count()` | Chụp một giá trị tại thời điểm đọc. | Snapshot không tự đổi. |

Theo quy ước phổ biến, tên kết thúc bằng `$` như `query$` thường dành cho Observable; `query` có thể là Signal. Phân biệt tên và **kiểu thực tế** giúp tránh nhầm thao tác gọi `()` và `subscribe()`.

## 5. `set` và `update`: dùng đúng mục tiêu

**`set(value)`** ghi giá trị đã biết:

```ts
const searchText = signal('');
searchText.set('Angular Signals');

const isOpen = signal(false);
isOpen.set(true);
```

**`update(updater)`** tính giá trị mới từ giá trị hiện tại:

```ts
const clicks = signal(0);
clicks.update(n => n + 1);
clicks.update(n => n + 1);

console.log(clicks()); // 2.

const enabled = signal(false);
enabled.update(previous => !previous);
console.log(enabled()); // true.
```

Hàm updater cần **trả về giá trị mới**. Nên giữ callback này thuần, tránh gọi HTTP, thay đổi một signal khác hoặc tạo side effect không cần thiết trong lúc tính state. `update` không phải transaction trên backend và không tự xử lý các response bất đồng bộ đến sai thứ tự.

### 5.1. Vì sao nên dùng `update` khi cần cộng dồn?

```ts
const counter = signal(0);

function increment(): void {
  counter.update(current => current + 1);
}
```

Đoạn này đọc **giá trị hiện hành khi hàm chạy**. Cách viết `const initial = counter()` một lần rồi về sau liên tục gọi `counter.set(initial + 1)` luôn dựa vào snapshot cũ, khiến lần nhấn sau có thể không cộng dồn.

## 6. Object và array: cập nhật bất biến

Mặc định Angular Signals xét thay đổi theo cơ chế so sánh dựa trên `Object.is`. Với object và array, hai tham chiếu đến **cùng object** được coi là tương đương. Do đó việc mutate một object đã lưu có thể làm nội dung thay đổi trong bộ nhớ nhưng **không kích hoạt sự cập nhật phụ thuộc như mong đợi**.

### 6.1. Tránh mutate object hiện tại

```ts
interface Settings {
  theme: 'light' | 'dark';
  fontSize: number;
}

const settings = signal<Settings>({
  theme: 'light',
  fontSize: 14
});

// KHÔNG NÊN: sửa cùng tham chiếu cũ.
const current = settings();
current.theme = 'dark';
settings.set(current);
// Mặc dù settings().theme lúc này là 'dark', cùng tham chiếu
// có thể không làm consumer phản ứng được cập nhật.
```

Thay vào đó, tạo **object mới**:

```ts
settings.update(previous => ({
  ...previous,
  theme: 'light'
}));

settings.update(previous => ({
  ...previous,
  fontSize: previous.fontSize + 1
}));
```

Với cấu trúc lồng nhau, cần sao chép các object trên **đường dẫn thay đổi**:

```ts
interface Profile {
  name: string;
  address: { city: string; district: string };
}

const profile = signal<Profile>({
  name: 'Lan',
  address: { city: 'Hà Nội', district: 'Ba Đình' }
});

profile.update(previous => ({
  ...previous,
  address: {
    ...previous.address,
    district: 'Cầu Giấy'
  }
}));
```

Phép spread chỉ sao chép **nông**. Đừng spread object ngoài rồi sửa trực tiếp object con cũ: điều đó có thể khiến consumer khác còn giữ tham chiếu tới nested object bị thay đổi ngoài ý muốn.

### 6.2. Thêm, xóa và cập nhật phần tử mảng

```ts
interface Todo {
  id: number;
  title: string;
  done: boolean;
}

const todos = signal<readonly Todo[]>([]);

function addTodo(item: Todo): void {
  todos.update(current => [...current, item]);
}

function toggleTodo(id: number): void {
  todos.update(current =>
    current.map(item =>
      item.id === id ? { ...item, done: !item.done } : item
    )
  );
}

function removeTodo(id: number): void {
  todos.update(current => current.filter(item => item.id !== id));
}
```

Không dùng `todos().push(...)` để cập nhật Signal: `push` sửa trực tiếp mảng hiện có và không truyền tham chiếu mảng mới cho Signal. Nếu cần sắp xếp, nhớ `Array.sort` cũng sửa mảng:

```ts
todos.update(current =>
  [...current].sort((a, b) => a.id - b.id)
);
```

Khi dùng `readonly` trong kiểu và tạo giá trị mới theo cập nhật, trạng thái sẽ dễ dự đoán và kiểm thử hơn.

## 7. So sánh giá trị và `computed`

Theo cơ chế mặc định của Signal:

```ts
const count = signal(5);
count.set(5); // Cùng giá trị number.

const user = signal({ id: 1, name: 'Mai' });
user.set({ id: 1, name: 'Mai' });
// Object mới có tham chiếu khác dù nội dung trông giống.
```

Có thể cung cấp một phép so sánh `equal` nếu cần thay đổi chính sách:

```ts
interface Coordinates { x: number; y: number }

const position = signal<Coordinates>({ x: 0, y: 0 }, {
  equal: (a, b) => a.x === b.x && a.y === b.y
});

position.set({ x: 0, y: 0 }); // Hai tọa độ được coi là bằng nhau.
position.set({ x: 1, y: 0 }); // Khác nhau theo equal.
```

**Không thêm custom equality chỉ để “tối ưu” khi chưa kiểm tra.** So sánh thiếu trường có thể vô tình bỏ qua thay đổi nghiệp vụ quan trọng; tạo object mới và kiểm thử đúng dữ liệu thường là điểm khởi đầu an toàn hơn.

### 7.1. Phụ thuộc của `computed` được ghi nhận khi đọc

```ts
import { computed, signal } from '@angular/core';

const firstName = signal('Anh');
const lastName = signal('Nguyễn');

const fullName = computed(() => lastName() + ' ' + firstName());

console.log(fullName()); // Nguyễn Anh.
firstName.set('Linh');
console.log(fullName()); // Nguyễn Linh.
```

Trong lúc `computed` chạy, các Signal **thực sự được đọc** trở thành dependency. Đây cũng là cơ chế **động**: khi nhánh điều kiện không đọc một Signal, nó không phải dependency ở lần tính đó.

```ts
const showDetails = signal(false);
const details = signal('A');
const label = computed(() =>
  showDetails() ? details() : 'Đang ẩn'
);

console.log(label()); // Đang ẩn.
details.set('B');
console.log(label()); // Vẫn 'Đang ẩn'.

showDetails.set(true);
console.log(label()); // 'B'.
```

Khi `showDetails()` bằng `false`, lần tính hiện tại không đọc `details()`. Sau khi bật, `computed` đọc `details()` và cập nhật dependency tương ứng.

### 7.2. Snapshot không tạo công thức tự cập nhật

```ts
class PricingExample {
  readonly quantity = signal(2);
  readonly snapshotTotal = this.quantity() * 100;
  readonly total = computed(() => this.quantity() * 100);
}

const example = new PricingExample();
example.quantity.set(5);

console.log(example.snapshotTotal); // 200.
console.log(example.total());        // 500.
```

`snapshotTotal` là `number` được tính một lần. `total` là `Signal<number>` biểu diễn phép tính phụ thuộc. Đây là khác biệt thiết yếu khi tổ chức luồng dữ liệu trong Angular.

## 8. Đọc Writable Signal trong Angular template

Template đọc Signal bằng lời gọi hàm:

```ts
// counter.component.ts
import {
  ChangeDetectionStrategy, Component, computed, signal
} from '@angular/core';

@Component({
  selector: 'app-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <h2>Bộ đếm</h2>
    <p>Hiện tại: {{ count() }}</p>
    <p>Gấp đôi: {{ doubled() }}</p>

    <button type="button" (click)="decrement()">Giảm</button>
    <button type="button" (click)="increment()">Tăng</button>
    <button type="button" (click)="reset()">Đặt lại</button>
  `
})
export class CounterComponent {
  readonly count = signal(0);
  readonly doubled = computed(() => this.count() * 2);

  increment(): void {
    this.count.update(value => value + 1);
  }

  decrement(): void {
    this.count.update(value => value - 1);
  }

  reset(): void {
    this.count.set(0);
  }
}
```

Khi Angular render template và đọc `count()` hoặc `doubled()`, framework có thể ghi nhận dependency của view. Khi Signal thay đổi, Angular đánh dấu view liên quan để được cập nhật, kể cả khi component dùng `OnPush`. **Signal thay đổi đồng bộ khi `set`/`update` chạy**, nhưng DOM được cập nhật theo chu kỳ rendering/change detection; không nên giả định DOM đã đổi ngay trong cùng lời gọi `set()`.

**Không tạo side effect khi đọc trong template.** Một getter dùng trong template vừa đọc Signal vừa gọi HTTP/ghi state có thể được thực thi nhiều lần theo quá trình render. Hãy đọc trạng thái trong template; xử lý thao tác ghi trong event handler/service.

## 9. Giới hạn quyền ghi bằng `asReadonly()`

Một thiết kế tốt là giữ `WritableSignal` ở nơi sở hữu state, chỉ trả về một `Signal<T>` **đọc được** cho các consumer:

```ts
// cart-state.service.ts
import { Injectable, Signal, signal } from '@angular/core';

export interface CartLine {
  productId: number;
  quantity: number;
}

@Injectable({ providedIn: 'root' })
export class CartState {
  private readonly _lines = signal<readonly CartLine[]>([]);

  readonly lines: Signal<readonly CartLine[]> = this._lines.asReadonly();

  add(productId: number): void {
    this._lines.update(current => {
      const existing = current.find(line => line.productId === productId);
      if (!existing) {
        return [...current, { productId, quantity: 1 }];
      }
      return current.map(line =>
        line.productId === productId
          ? { ...line, quantity: line.quantity + 1 }
          : line
      );
    });
  }

  clear(): void {
    this._lines.set([]);
  }
}
```

Consumer chỉ có API đọc và các method nghiệp vụ:

```ts
// Trong component/service Angular có injection context:
const cart = inject(CartState);

console.log(cart.lines()); // Đọc giỏ hàng hiện tại.
cart.add(42);              // Cập nhật theo quy tắc của service.

// cart.lines.set([]);     // Lỗi TypeScript: Signal<T> không có set.
```

`asReadonly()` ngăn ghi **thông qua API Signal** nhưng **không deep-freeze** object hoặc mảng đang được lưu. Vì vậy vẫn phải dùng kiểu `readonly`, cập nhật bất biến và quy ước ownership. Một component không nên được phép ghi trực tiếp một Signal root service nếu yêu cầu nghiệp vụ cần kiểm tra/giới hạn.

### 9.1. Scope ảnh hưởng vòng đời và mức dùng chung

| Nơi giữ Signal | Phù hợp với | Lưu ý |
| --- | --- | --- |
| Field của component | Tab chọn, dialog, state UI cục bộ. | Mỗi component instance có state riêng. |
| Service theo route/feature | Dữ liệu dùng chung trong một khu vực. | Vòng đời theo injector/feature scope. |
| Service `providedIn: 'root'` | State toàn ứng dụng. | Có thể tồn tại sau khi view đóng; reset khi logout/đổi phiên. |
| NgRx Store | Trạng thái tập trung có reducer/action/selector. | Không tạo hai nguồn sự thật cho cùng dữ liệu. |

## 10. Signals khác RxJS và NgRx thế nào?

| Câu hỏi | Cơ chế phù hợp |
| --- | --- |
| Giá trị hiện tại là bao nhiêu? | `signal` hoặc `computed`; đọc đồng bộ bằng `()`. |
| Có những sự kiện nào xảy ra theo thời gian? | RxJS Observable với `next`/`error`/`complete`. |
| Tải HTTP, debounce input, hủy request cũ? | `HttpClient` + RxJS `debounceTime`/`switchMap`. |
| State tập trung theo action? | NgRx Store, selectors và Effects. |
| Cần hiển thị Observable như một Signal? | `toSignal`. |
| Cần đưa thay đổi Signal vào RxJS? | `toObservable`. |

Signal **không có** `next`, `error`, `complete` hay `subscribe()` giống Observable/BehaviorSubject. Việc `count.set(5)` không tự biến thành một HTTP request hay hủy request trước đó.

### 10.1. `toSignal` tạo một consumer của Observable

```ts
import { Component, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';

interface ProductDto {
  id: number;
  title: string;
}

@Component({
  selector: 'app-product-title',
  standalone: true,
  template: `<p>{{ product()?.title ?? 'Đang tải...' }}</p>`
})
export class ProductTitleComponent {
  private readonly http = inject(HttpClient);

  readonly product = toSignal(
    this.http.get<ProductDto>('/api/products/42'),
    { initialValue: null as ProductDto | null }
  );

  readonly isExpanded = signal(false);

  toggle(): void {
    this.isExpanded.update(value => !value);
  }
}
```

`isExpanded` là writable signal và có phương thức `set`/`update`. `product` là Signal đọc từ Observable HTTP, **không phải writable signal**: dữ liệu của nó đến từ subscription. `toSignal` đăng ký vào Observable **ngay khi được tạo** trong injection context, không chờ template đọc, và mặc định dọn subscription theo vòng đời context. Hai component tạo hai `toSignal(http.get(...))` trên hai Observable cold riêng có thể tạo hai request; muốn dùng chung resource phải thiết kế chia sẻ đúng scope.

### 10.2. `toObservable` không phải lịch sử của từng lần `set`

```ts
import { Injectable, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';

@Injectable()
export class FilterState {
  readonly query = signal('');
  readonly query$ = toObservable(this.query);

  change(value: string): void {
    this.query.set(value);
  }
}
```

`toObservable` chuyển thay đổi trạng thái Signal thành Observable theo cơ chế scheduling/stabilization của Angular. Nhiều `set()` đồng bộ liên tiếp **có thể được gộp**, nên không dùng nó làm nhật ký đảm bảo phát đủ từng thao tác người dùng. Khi phải xử lý mọi event, dùng event stream/command riêng.

### 10.3. Ví dụ tìm kiếm: Signal giữ query, RxJS hủy yêu cầu cũ

```ts
import { Injectable, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, switchMap
} from 'rxjs';

interface SearchResponse {
  items: readonly string[];
}

@Injectable()
export class SearchState {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  private readonly results$ = toObservable(this.query).pipe(
    map(text => text.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(text =>
      text.length < 2
        ? of([] as readonly string[])
        : this.http.get<SearchResponse>('/api/search', {
            params: { q: text }
          }).pipe(
            map(response => response.items),
            catchError(() => of([] as readonly string[]))
          )
    )
  );

  readonly results = toSignal(this.results$, {
    initialValue: [] as readonly string[]
  });

  changeQuery(text: string): void {
    this.query.set(text);
  }
}
```

Ở đây `query()` đọc giá trị hiện tại đồng bộ; `toObservable` nối state sang RxJS; `debounceTime` chờ thay đổi ngừng; `switchMap` hủy subscription inner cũ khi query mới đến; `toSignal` đưa kết quả về giá trị đọc đồng bộ. `SearchState` cần được cung cấp ở scope phù hợp (chẳng hạn component/route). Ví dụ dùng mảng rỗng khi lỗi để tập trung vào cơ chế; ứng dụng thực tế nên tách `loading`, `success`, `empty` và `error`.

Với HTTP, hủy subscription client không bảo đảm backend chưa nhận/xử lý yêu cầu; với API ghi dữ liệu cần thêm quy tắc nghiệp vụ và idempotency.

## 11. `effect` và `untracked`: đọc Signal có chủ đích

Trong `computed` hoặc `effect`, lời gọi Signal thường được theo dõi như dependency. Đôi khi cần đọc một Signal phụ để log mà **không muốn việc đổi nó kích hoạt lại effect**. `untracked` giúp ngăn ghi nhận phụ thuộc trong phạm vi đọc:

```ts
import {
  Injectable, effect, signal, untracked
} from '@angular/core';

@Injectable()
export class SessionDebug {
  readonly activeUserId = signal<number | null>(null);
  readonly debugLabel = signal('Debug');

  constructor() {
    effect(() => {
      const id = this.activeUserId();            // Dependency.
      const label = untracked(() => this.debugLabel()); // Chỉ đọc phụ.
      console.log(label, 'userId:', id);
    });
  }
}
```

`effect` cần injection context hoặc `Injector` phù hợp. Nó chạy theo scheduling của Angular, **không phải callback đồng bộ cho từng `set()`**. Tránh dùng `effect` để sao chép từ Signal A sang writable Signal B khi B có thể là `computed`: dễ gây vòng phụ thuộc, dư update hoặc lỗi timing. `untracked` không làm giá trị immutable; nó chỉ thay đổi cách phụ thuộc được ghi nhận.

## 12. Kiểm thử thao tác đọc và cập nhật

Signals có thể kiểm thử trực tiếp bằng Jasmine, không cần DOM:

```ts
import { computed, signal } from '@angular/core';

describe('Writable signal', () => {
  it('set và update thay giá trị hiện tại', () => {
    const count = signal(0);
    expect(count()).toBe(0);

    count.set(5);
    expect(count()).toBe(5);

    count.update(n => n + 2);
    expect(count()).toBe(7);
  });

  it('snapshot không đổi, computed lấy giá trị mới', () => {
    const quantity = signal(2);
    const unitPrice = signal(50);
    const snapshot = quantity();
    const total = computed(() => quantity() * unitPrice());

    expect(total()).toBe(100);
    quantity.set(3);
    expect(snapshot).toBe(2);
    expect(total()).toBe(150);
  });

  it('tạo mảng mới thay vì mutate', () => {
    const items = signal<readonly number[]>([1, 2]);
    const previous = items();

    items.update(values => [...values, 3]);

    expect(previous).toEqual([1, 2]);
    expect(items()).toEqual([1, 2, 3]);
    expect(items()).not.toBe(previous);
  });
});
```

### 12.1. Kiểm thử dependency động

```ts
import { computed, signal } from '@angular/core';

it('computed chỉ phụ thuộc những signal đã đọc', () => {
  const enabled = signal(false);
  const detail = signal('A');
  let computations = 0;

  const result = computed(() => {
    computations++;
    return enabled() ? detail() : 'OFF';
  });

  expect(result()).toBe('OFF');
  expect(computations).toBe(1);

  detail.set('B');
  expect(result()).toBe('OFF');
  expect(computations).toBe(1);

  enabled.set(true);
  expect(result()).toBe('B');
  expect(computations).toBe(2);

  detail.set('C');
  expect(result()).toBe('C');
  expect(computations).toBe(3);
});
```

### 12.2. Kiểm thử component phản ánh Signal trong template

```ts
import { TestBed } from '@angular/core/testing';
import { CounterComponent } from './counter.component';

it('hiển thị giá trị sau cập nhật và change detection', () => {
  TestBed.configureTestingModule({
    imports: [CounterComponent]
  });

  const fixture = TestBed.createComponent(CounterComponent);
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent).toContain('Hiện tại: 0');

  fixture.componentInstance.increment();
  fixture.detectChanges();

  expect(fixture.nativeElement.textContent).toContain('Hiện tại: 1');
  expect(fixture.nativeElement.textContent).toContain('Gấp đôi: 2');
});
```

Test này xác nhận cả state và **kết quả render sau change detection**; không giả định DOM cập nhật ngay trong cùng lệnh `signal.set()`.

| Trường hợp nên thêm vào bộ test | Điều cần xác minh |
| --- | --- |
| `signal<T | null>(null)` | Đọc `null` ban đầu; nhận `T` sau `set`; reset được về `null`. |
| Object/array bất biến | Snapshot cũ không bị mutate, tham chiếu mới khác trước. |
| `equal` tùy chỉnh | Chỉ bỏ qua thay đổi thực sự được định nghĩa là tương đương. |
| `asReadonly` | Consumer không có `set/update` trong kiểu; service vẫn ghi được. |
| `toSignal` với HTTP | Ban đầu là `initialValue`, sau response là dữ liệu mới; dọn subscription khi component hủy. |
| `switchMap` theo query | Response của từ khóa cũ không ghi đè trạng thái mới. |

## 13. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| `count.value` báo lỗi. | Angular Signal đọc bằng lời gọi hàm. | Dùng `count()`. |
| `count.subscribe` không tồn tại. | Signal không phải Observable. | Dùng `computed`, template hoặc bridge RxJS. |
| UI không đổi sau khi sửa `user().name`. | Mutate object trực tiếp, tham chiếu không thay đổi. | Tạo object mới qua `update`. |
| `const current = count()` luôn giữ số cũ. | Đây là snapshot, không phải dependency. | Đọc lại `count()` hoặc dùng `computed`. |
| `signal(null)` không cho `set(user)`. | Kiểu suy luận chỉ là `null`. | Khai báo `signal<User | null>(null)`. |
| `asReadonly` nhưng object vẫn bị sửa. | Không có deep-freeze. | Dùng kiểu readonly, cập nhật bất biến, kiểm soát ownership. |
| `computed.set` không tồn tại. | Computed chỉ đọc. | Ghi vào signal nguồn. |
| `effect` không chạy đúng số lần `set`. | Scheduling/stabilization, không phải event log. | Dùng event stream nếu cần từng lần thao tác. |
| HTTP trả kết quả từ khóa cũ. | `signal.set` không tự hủy request. | Dùng `switchMap`, tách state lỗi/loading. |
| Hai component gọi HTTP hai lần. | Hai nguồn `toSignal(http.get(...))` cold riêng. | Dùng chung resource Observable/state đúng scope. |
| Hai nguồn sự thật cho cùng dữ liệu. | Copy NgRx Store sang writable signal rồi ghi cả hai. | Chọn owner rõ, dùng selector/`computed` để suy ra. |

## 14. Bài tập tự luyện

### Bài 1 — Snapshot và giá trị hiện tại

```ts
const counter = signal(3);
const captured = counter();
counter.set(10);
counter.update(x => x - 4);
```

Hãy xác định `captured`, `counter()` và giải thích vì sao khác nhau.

### Bài 2 — Cập nhật array bất biến

Một signal `tasks` giữ mảng `Task[]` với `Task = { id: number; title: string; done: boolean }`. Viết `addTask(task)` thêm phần tử và `markDone(id)` đặt `done: true` cho task tương ứng, không mutate mảng/object gốc. Vì sao `tasks().push(task)` không phải cách cập nhật đúng?

### Bài 3 — Service với quyền ghi được kiểm soát

Service giữ số lượng món trong giỏ. Component chỉ được đọc và gọi `increment()`/`decrement()`; không được tự `set(-1)`. Hãy tạo private writable signal, public read-only Signal và hai method bảo đảm số lượng không âm.

### Bài 4 — Chọn Signal hay Observable

Xác định công cụ cho (a) đọc tab hiện tại trong template; (b) xử lý **mọi** sự kiện click để gửi analytics; (c) tìm kiếm HTTP bỏ response cũ; (d) tính tổng giá theo số lượng và đơn giá hiện tại.

### Bài 5 — Dependency theo nhánh

```ts
const show = signal(false);
const details = signal('A');
const text = computed(() => show() ? details() : 'Ẩn');
```

Sau lần `text()` đầu, gọi `details.set('B')` rồi `text()` sẽ trả gì? Sau `show.set(true)` thì kết quả nào được trả? Khi nào `details` thực sự là dependency?

### Bài 6 — Unit test bất biến

Signal chứa `{ name: 'Mai', age: 20 }`. Viết test gọi `update` để tăng tuổi, xác nhận snapshot cũ vẫn `age: 20`, state mới có `age: 21` và tham chiếu khác trước.

<details>
<summary>Gợi ý đáp án để tự đối chiếu</summary>

1. `captured = 3`; `counter() = 6` sau `set(10)` và `update(x => x - 4)`. Snapshot không tự thay đổi.
2. `tasks.update(items => [...items, task])`; `tasks.update(items => items.map(item => item.id === id ? { ...item, done: true } : item))`. `push` mutate mảng cũ nên không tạo một thay đổi tham chiếu cho Signal.
3. Ví dụ: `private readonly _count = signal(0); readonly count = this._count.asReadonly(); increment() { this._count.update(n => n + 1); } decrement() { this._count.update(n => Math.max(0, n - 1)); }`.
4. (a) `signal`; (b) event handler hoặc RxJS event stream; (c) `debounceTime` và `switchMap`, có thể đưa kết quả về `toSignal`; (d) `computed(() => quantity() * unitPrice())`.
5. Khi `show()` bằng `false`, `text()` trả `'Ẩn'` và không đọc `details`; sau `show.set(true)`, `text()` trả `'B'` và bắt đầu theo dõi `details`.
6. `const previous = state(); state.update(v => ({ ...v, age: v.age + 1 })); expect(previous.age).toBe(20); expect(state().age).toBe(21); expect(state()).not.toBe(previous);`. Test kiểm tra reference phát hiện mutate tại chỗ.

</details>

## 15. Checklist khi tạo và đọc Writable Signal

Trước khi dùng `signal`, hãy xác định: **Bạn cần giá trị hiện tại hay chuỗi sự kiện? Kiểu ban đầu có cho phép chưa có dữ liệu không? Ai được phép gọi `set/update`? Mọi cập nhật object/array có tạo tham chiếu mới không? Nơi cần phản ứng có đọc trong `computed`/template không? Dữ liệu bất đồng bộ đã có chính sách hủy request và xử lý lỗi chưa? State có bị trùng với NgRx Store hoặc nguồn khác không?**

**Writable signal** là nền tảng trực tiếp của trạng thái Angular: `signal(initialValue)` tạo state, `mySignal()` đọc **đồng bộ** giá trị hiện tại, `set`/`update` thay đổi rõ ràng. Kết hợp **`computed` cho giá trị suy ra**, **`asReadonly` cho quyền sở hữu**, **RxJS cho luồng sự kiện và tác vụ bất đồng bộ**, cùng **NgRx cho state tập trung khi cần**, giúp ứng dụng dễ đọc, dễ kiểm soát và dễ kiểm thử mà không nhầm snapshot với luồng phản ứng.
