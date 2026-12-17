# Sử dụng Signal hoặc BehaviorSubject theo hợp đồng cần cung cấp

Một nhóm Angular xây dịch vụ quản lý giỏ hàng: component A muốn đọc ngay số lượng sản phẩm để hiển thị; component B muốn một `Observable` để kết hợp với timer và dữ liệu từ server; component C cần phát lệnh “Thêm sản phẩm”; và một service khác cần dọn subscription khi màn hình đóng. Có nên lưu state bằng `signal()` hay `BehaviorSubject`?

Không có đáp án đúng cho mọi dự án. Hai công cụ đều có thể giữ **giá trị hiện tại** và thông báo khi giá trị thay đổi, nhưng chúng có **hợp đồng tiêu thụ, cách lập lịch, quy tắc phát giá trị và vòng đời** khác nhau. Chọn vì một công cụ “mới hơn” hay “được Angular khuyến khích” mà không xét caller cần gì sẽ khiến service có API rối, bị subscribe lặp, không rõ quyền ghi, hoặc nhầm state với event.

Bài thuộc chương **Dịch vụ trạng thái** trong mô-đun **ANGULAR_REACTIVE_PROGRAMMING**. Mô-đun hướng tới tổ chức trạng thái và luồng sự kiện trong Angular bằng **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy request cũ và kiểm thử chuyển đổi trạng thái. Chúng ta sẽ thiết kế **hợp đồng trước, chọn primitive sau**, rồi kiểm chứng bằng unit test và HTTP testing.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết hợp đồng state service mô tả rõ ai đọc, ai ghi, dữ liệu ban đầu, thao tác cập nhật, thời điểm thông báo và vòng đời.
2. Phân biệt `Signal<T>` và `BehaviorSubject<T>` về **đọc đồng bộ**, **reactive dependency tracking**, **subscription**, **phát lại giá trị**, **equality**, **error/complete** và teardown.
3. Xây hai service có cùng nghiệp vụ bằng **writable Signal private + readonly Signal** và **BehaviorSubject private + Observable public**.
4. Lựa chọn `computed` hoặc RxJS `map/distinctUntilChanged` để dẫn xuất state, giữ cập nhật bất biến và không dùng state container làm kênh command.
5. Dùng `toSignal`/`toObservable` khi cần giao tiếp giữa API Signal và Observable mà không giả định các event/timing tương đương.
6. Gắn request HTTP với command stream dùng `switchMap`, bảo vệ lỗi/hủy, không để một request cũ cập nhật state mới.
7. Quy định owner component/feature/root và kiểm thử khởi tạo, phát giá trị, cô lập instance, hủy subscription, hiển thị Angular và HTTP.

## 2. Bắt đầu từ **hợp đồng**, không từ tên thư viện

Trước khi viết service, hãy mô tả giao diện mà consumer thực sự cần. Ví dụ một `CartStateService` có thể có hợp đồng:

| Câu hỏi | Hợp đồng đề xuất |
| --- | --- |
| Dữ liệu ban đầu? | Giỏ hàng rỗng, tổng tiền bằng 0, không phải `undefined` |
| Ai là nguồn sự thật? | Một service instance; consumer không tự sửa mảng bên trong |
| Ai có quyền ghi? | `addItem`, `removeItem`, `clear` của service |
| Cách đọc? | UI Angular đọc giá trị hiện tại; adapter RxJS dùng luồng Observable nếu cần |
| Có dữ liệu cũ khi đăng ký mới? | Có: người đọc mới phải thấy giỏ hàng **hiện tại** |
| Thế nào là thay đổi hợp lệ? | State mới được tạo bất biến, cùng dữ liệu có thể bị loại bớt phát lại theo equality |
| Khi nào reset? | Khi kết thúc giỏ/mua hàng hoặc logout theo quy định nghiệp vụ |
| Khi nào dọn I/O? | Theo owner service/consumer, không gắn ngầm với thao tác đọc giá trị |
| Lỗi ở đâu? | Lỗi I/O có state `error` riêng, không làm nguồn state chính “chết” ngoài dự kiến |

Hãy xác định tiếp **các loại thông tin**. Một Signal hoặc BehaviorSubject phù hợp cho *trạng thái hiện tại* như `Cart`, `SearchState`, `selectedId`. Ngược lại, click “Lưu” hay yêu cầu “Tải lại” là **event/command**; với một hệ thống cần xử lý từng lần click, luồng `Subject`/NgRx action thường phù hợp hơn.

```text
          COMMAND / EVENT                        STATE / VIEW
button click ──> store.addItem(item) ──> private state ──> readonly view
route input ──> store.search(query)  ──> RxJS HTTP  ──> state/Signal
                                                       |
                                             template / consumer
```

**Quy tắc:** primitive lưu state không tự tạo ra một hợp đồng đồng bộ dữ liệu tốt. Hợp đồng nằm ở **public API**, phạm vi provider, các command, error semantics và kết quả kiểm thử.

## 3. Signal và BehaviorSubject: giống ở chỗ giữ giá trị, khác ở cách tiêu thụ

### 3.1. Signal là giá trị phản ứng được đọc bằng lời gọi

```ts
import { computed, signal } from '@angular/core';

const count = signal(0);
const doubled = computed(() => count() * 2);

console.log(count());   // 0
console.log(doubled()); // 0

count.set(1);
console.log(count());   // 1: đọc giá trị hiện tại ngay sau set.
console.log(doubled()); // 2: computed dẫn xuất theo dependency.
```

`signal()` tạo writable Signal. `set`/`update` thay đổi giá trị đồng bộ; `count()` đọc **ngay** giá trị hiện tại. `computed` có cache theo các Signal được đọc; không cần consumer gọi `subscribe()`.

Khi một template Angular đọc `count()`, Angular theo dõi dependency của view và sẽ xử lý cập nhật theo cơ chế synchronization/change detection. **Đọc được giá trị mới đồng bộ** không có nghĩa DOM hoặc Angular `effect()` đã chạy xong đồng bộ ngay trong lời gọi `set()`.

### 3.2. BehaviorSubject là một Observable hot có giá trị hiện tại

```ts
import { BehaviorSubject } from 'rxjs';

const countSubject = new BehaviorSubject<number>(0);

const subscriptionA = countSubject.subscribe(value => {
  console.log('A:', value);
});
// A: 0 — subscriber mới nhận giá trị hiện tại ngay khi subscribe.

countSubject.next(1);
// A: 1

console.log(countSubject.getValue()); // 1

const subscriptionB = countSubject.subscribe(value => {
  console.log('B:', value);
});
// B: 1 — BehaviorSubject replay giá trị hiện tại cho subscriber B.

subscriptionA.unsubscribe();
subscriptionB.unsubscribe();
```

`BehaviorSubject<T>` cần **giá trị khởi tạo**. Nó có `next`, `subscribe`, `getValue()` và kế thừa cơ chế `error()/complete()` của Subject/Observable. Một `next` gửi giá trị tới các subscriber đang nghe theo semantics RxJS; trong trường hợp thông thường không có operator lập lịch lại, callback của `subscribe` chạy **đồng bộ** trong lời gọi `next`.

Đọc `getValue()` và đăng ký subscriber là hai hành động riêng; `getValue()` có thể ném nếu Subject đã `error` hoặc bị unsubscribe ở mức Subject. Không nên thiết kế state service cho người ngoài trực tiếp giữ `BehaviorSubject` để gọi `next/error/complete`.

### 3.3. Bảng chọn theo hợp đồng

| Đặc tính | `Signal<T>` | `BehaviorSubject<T>` |
| --- | --- | --- |
| Có giá trị khởi tạo? | Có, từ `signal(initial)` | Có, từ `new BehaviorSubject(initial)` |
| Đọc hiện tại | `state()` | `subject.getValue()` hoặc consumer đã nhận qua subscription |
| Ghi giá trị | `set`/`update` trên writable Signal | `next` trên Subject |
| Consumer reactive chính | Angular template, `computed`, `effect`, Signal API | RxJS `subscribe`/`pipe`, `AsyncPipe`, operators |
| Người đến muộn nhận gì? | Đọc được giá trị hiện tại khi gọi Signal | Subscriber mới nhận giá trị hiện tại **nếu Subject còn hoạt động** |
| Bằng nhau theo mặc định | `Object.is` (hoặc hàm `equal` tùy chỉnh) có thể chặn thông báo | `next(x)` phát mỗi lần gọi; cần `distinctUntilChanged` để lọc trùng |
| Số lần callback chạy khi nhiều cập nhật liên tiếp | `effect`/`toObservable` chịu lịch Angular, có thể gộp cập nhật | `next` thông thường gọi subscriber đồng bộ cho từng lần phát |
| Lỗi/hoàn tất như kênh dữ liệu | Signal không có `error`/`complete`; biểu diễn bằng state | Subject có `error`/`complete`, có thể kết thúc kênh vĩnh viễn |
| Vòng đời | Giá trị sống khi còn owner/tham chiếu; `computed` không cần subscribe thủ công | Người nghe phải unsubscribe hoặc dùng `AsyncPipe`/`toSignal`/`takeUntilDestroyed` |
| Dẫn xuất | `computed`, các Signals khác | `map`, `scan`, `combineLatest`, `distinctUntilChanged` |
| Giao tiếp bất đồng bộ | `resource`/`httpResource` hoặc cầu nối RxJS | Operators `switchMap`, `mergeMap`, `retry`, `timeout`,... |

**Không suy diễn rằng Signal “luôn nhanh hơn” hoặc BehaviorSubject “đã lỗi thời”.** Với một state hiển thị trong Angular, Signal thường giảm số điểm subscribe thủ công; với một API cần Observable RxJS để hợp nhất nhiều stream, BehaviorSubject có thể đơn giản và rõ hợp đồng hơn. Cả hai đều có chỗ dùng đúng.

## 4. Equality và phát giá trị: nguồn gốc những bug khó nhìn

### 4.1. `set` cùng giá trị và `next` cùng giá trị khác nhau

```ts
import { signal } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

const signalCount = signal(1);
signalCount.set(1); // Mặc định Object.is: không thay đổi giá trị.

const subjectCount = new BehaviorSubject(1);
subjectCount.subscribe(value => console.log(value)); // 1
subjectCount.next(1);                                // 1, vẫn phát.
subjectCount.next(1);                                // 1, vẫn phát.
```

Nếu client được yêu cầu xử lý **mỗi event** (ví dụ “gửi lại báo cáo” hai lần dù payload giống nhau), không nên đổi một Signal state sang cùng giá trị để giả lập event. Hãy dùng **command có danh tính riêng**, event `Subject` hoặc NgRx action. Ngược lại, nếu client chỉ cần **state hiện tại**, loại bỏ những lần phát trùng có thể là điều mong muốn.

### 4.2. `BehaviorSubject` không tự so sánh giá trị

```ts
import { BehaviorSubject, distinctUntilChanged } from 'rxjs';

const selectedIdSubject = new BehaviorSubject('C-101');

const selectedId$ = selectedIdSubject.pipe(
  distinctUntilChanged()
);

selectedId$.subscribe(id => console.log('ID:', id)); // C-101
selectedIdSubject.next('C-101'); // Không qua distinctUntilChanged.
selectedIdSubject.next('C-202'); // ID: C-202
```

Với object, `distinctUntilChanged()` mặc định dùng so sánh tham chiếu (`===`). Một object mới nhưng cùng các field có thể vẫn được coi là khác. Nếu cần deep/shallow equality, hãy **định nghĩa có chủ đích**, cân nhắc chi phí so sánh và ý nghĩa nghiệp vụ.

### 4.3. Cả hai đều có thể gặp lỗi mutate cùng tham chiếu

```ts
import { signal } from '@angular/core';
import { BehaviorSubject } from 'rxjs';

type Item = Readonly<{ id: string; quantity: number }>;

const itemsSignal = signal<ReadonlyArray<Item>>([]);
const itemsSubject = new BehaviorSubject<ReadonlyArray<Item>>([]);

function addItem(item: Item): void {
  itemsSignal.update(items => [...items, item]);
  itemsSubject.next([...itemsSubject.getValue(), item]);
}
```

Tạo **mảng mới** đảm bảo consumer dựa trên tham chiếu thấy thay đổi; tránh `items.push(...)` trên mảng đã được phát ra. `asReadonly()` của Signal **không deep-freeze** object bên trong. `asObservable()` cũng chỉ giới hạn API Subject, **không biến một object mutable thành bất biến**.

### 4.4. Đừng thêm hàm `equal` chỉ để “giảm log”

Signal có thể được cấu hình `equal` để tránh cập nhật bị xem là không đổi:

```ts
import { signal } from '@angular/core';

type Filter = Readonly<{ query: string; includeArchived: boolean }>;

const filter = signal<Filter>(
  { query: '', includeArchived: false },
  {
    equal: (a, b) =>
      a.query === b.query &&
      a.includeArchived === b.includeArchived
  }
);
```

Comparator là một phần của **hợp đồng thay đổi state**: nếu UI còn phụ thuộc một field khác mà comparator bỏ qua, nó có thể không thấy cập nhật. Chỉ dùng khi bạn biết chính xác điều gì tạo ra một state khác biệt.

## 5. Service kiểu Signal: writable private, readonly public, command rõ nghĩa

Ví dụ dùng giỏ hàng. Yêu cầu: component chỉ đọc `items` và `total`, không được sửa array; service chịu trách nhiệm kiểm tra số lượng và các thao tác cập nhật.

### 5.1. Service hoàn chỉnh bằng Signal

Tệp `cart-signal.store.ts`:

```ts
import { Injectable, computed, signal } from '@angular/core';

export interface CartItem {
  readonly id: string;
  readonly title: string;
  readonly unitPrice: number;
  readonly quantity: number;
}

@Injectable()
export class CartSignalStore {
  private readonly itemsState = signal<ReadonlyArray<CartItem>>([]);

  // Consumer chỉ được đọc; mọi thao tác ghi đi qua phương thức.
  readonly items = this.itemsState.asReadonly();

  readonly itemCount = computed(() =>
    this.items().reduce((count, item) => count + item.quantity, 0)
  );

  readonly total = computed(() =>
    this.items().reduce(
      (sum, item) => sum + item.unitPrice * item.quantity,
      0
    )
  );

  add(item: CartItem): void {
    if (!Number.isFinite(item.unitPrice) || item.unitPrice < 0) {
      throw new Error('Đơn giá không hợp lệ');
    }
    if (!Number.isInteger(item.quantity) || item.quantity <= 0) {
      throw new Error('Số lượng phải là số nguyên dương');
    }

    this.itemsState.update(items => {
      const existing = items.find(row => row.id === item.id);
      if (!existing) {
        return [...items, { ...item }];
      }

      return items.map(row =>
        row.id === item.id
          ? { ...row, quantity: row.quantity + item.quantity }
          : row
      );
    });
  }

  remove(id: string): void {
    this.itemsState.update(items => items.filter(item => item.id !== id));
  }

  clear(): void {
    this.itemsState.set([]);
  }
}
```

Trong thiết kế này, `CartSignalStore` giữ nguồn sự thật. `items` và `itemCount` là **giá trị phản ứng**, không phải event. `computed` tự theo dõi `items` và sẽ cập nhật khi Signal thay đổi. Không có thao tác HTTP hoặc `subscribe` trong getter/computed.

**Giới hạn minh họa:** kiểm tra dữ liệu đầu vào còn phụ thuộc nghiệp vụ (tiền tệ, giá từ server, tràn số, ID, phân quyền). Ví dụ tập trung vào API state service và tính bất biến, không phải triển khai giỏ hàng sản xuất.

### 5.2. Component Angular sử dụng Signal trực tiếp

Tệp `cart-signal.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { CartSignalStore } from './cart-signal.store';

@Component({
  selector: 'app-cart-signal',
  standalone: true,
  providers: [CartSignalStore],
  template: `
    <h2>Giỏ hàng</h2>
    <p>Số lượng: {{ store.itemCount() }}</p>
    <p>Thành tiền: {{ store.total() }}</p>

    <button type="button" (click)="addCourse()">
      Thêm Angular
    </button>
    <button type="button" (click)="store.clear()">
      Xóa toàn bộ
    </button>

    @for (item of store.items(); track item.id) {
      <p>{{ item.title }} — {{ item.quantity }} × {{ item.unitPrice }}</p>
      <button type="button" (click)="store.remove(item.id)">Xóa</button>
    } @empty {
      <p>Chưa có sản phẩm.</p>
    }
  `
})
export class CartSignalComponent {
  readonly store = inject(CartSignalStore);

  addCourse(): void {
    this.store.add({
      id: 'ANG-101',
      title: 'Angular căn bản',
      unitPrice: 200_000,
      quantity: 1
    });
  }
}
```

Template chỉ **đọc Signal** hoặc **gọi command trong event handler**. Nhiều lần `store.items()` được đọc không tạo thêm HTTP/Observable subscription. Với `providers: [CartSignalStore]`, mỗi component giỏ hàng có state riêng; phần về scope ở mục 12 giải thích khi nào nên chuyển service lên root/feature.

## 6. Service kiểu BehaviorSubject: private producer, public Observable

Giữ nguyên nghiệp vụ giỏ hàng, nhưng consumer muốn nhận dữ liệu qua RxJS Observable để sử dụng `AsyncPipe`, ghép nhiều stream hoặc truyền vào thư viện chuyên RxJS.

### 6.1. Service hoàn chỉnh bằng BehaviorSubject

Tệp `cart-subject.store.ts`:

```ts
import { Injectable } from '@angular/core';
import {
  BehaviorSubject, distinctUntilChanged, map
} from 'rxjs';
import { CartItem } from './cart-signal.store';

@Injectable()
export class CartSubjectStore {
  private readonly itemsSubject =
    new BehaviorSubject<ReadonlyArray<CartItem>>([]);

  // API quan sát: subscriber không thể gọi next/error/complete qua field này.
  readonly items$ = this.itemsSubject.asObservable();

  readonly itemCount$ = this.items$.pipe(
    map(items => items.reduce(
      (count, item) => count + item.quantity, 0
    )),
    distinctUntilChanged()
  );

  readonly total$ = this.items$.pipe(
    map(items => items.reduce(
      (sum, item) => sum + item.unitPrice * item.quantity,
      0
    )),
    distinctUntilChanged()
  );

  add(item: CartItem): void {
    if (!Number.isFinite(item.unitPrice) || item.unitPrice < 0) {
      throw new Error('Đơn giá không hợp lệ');
    }
    if (!Number.isInteger(item.quantity) || item.quantity <= 0) {
      throw new Error('Số lượng phải là số nguyên dương');
    }

    const items = this.itemsSubject.getValue();
    const existing = items.find(row => row.id === item.id);
    const nextItems = existing
      ? items.map(row =>
          row.id === item.id
            ? { ...row, quantity: row.quantity + item.quantity }
            : row
        )
      : [...items, { ...item }];

    this.itemsSubject.next(nextItems);
  }

  remove(id: string): void {
    const items = this.itemsSubject.getValue();
    this.itemsSubject.next(items.filter(item => item.id !== id));
  }

  clear(): void {
    this.itemsSubject.next([]);
  }
}
```

`itemsSubject` là **producer** bên trong store. Consumer chỉ nhận `items$: Observable<ReadonlyArray<CartItem>>` nên không thể tùy ý `next`/`error`/`complete`. `add/remove/clear` là command ghi state, giống bản Signal.

**Ý nghĩa của `distinctUntilChanged` ở luồng dẫn xuất:** nếu thay mảng item nhưng tổng tiền không đổi, `total$` không cần phát lại cùng số cho consumer. Không cần thêm `shareReplay(1)` vào từng `map` chỉ vì source là `BehaviorSubject`: nguồn đã hot và phát giá trị hiện tại; mỗi subscription vào các `map` chạy phép tính riêng nhưng không tự tạo HTTP. Nếu dẫn xuất cực đắt hoặc thực hiện side effect (không khuyến nghị trong selector), cần cân nhắc chia sẻ/tối ưu ở đúng biên.

### 6.2. Component Angular dùng AsyncPipe

Tệp `cart-subject.component.ts`:

```ts
import { AsyncPipe } from '@angular/common';
import { Component, inject } from '@angular/core';
import { CartSubjectStore } from './cart-subject.store';

@Component({
  selector: 'app-cart-subject',
  standalone: true,
  imports: [AsyncPipe],
  providers: [CartSubjectStore],
  template: `
    <h2>Giỏ hàng (Observable)</h2>
    <p>Số lượng: {{ store.itemCount$ | async }}</p>
    <p>Thành tiền: {{ store.total$ | async }}</p>

    <button (click)="addCourse()" type="button">Thêm Angular</button>

    @if (store.items$ | async; as items) {
      @for (item of items; track item.id) {
        <p>{{ item.title }} — {{ item.quantity }}</p>
      } @empty {
        <p>Chưa có sản phẩm.</p>
      }
    }
  `
})
export class CartSubjectComponent {
  readonly store = inject(CartSubjectStore);

  addCourse(): void {
    this.store.add({
      id: 'ANG-101',
      title: 'Angular căn bản',
      unitPrice: 200_000,
      quantity: 1
    });
  }
}
```

`AsyncPipe` đăng ký Observable khi view sử dụng binding và tự unsubscribe khi view bị hủy. Trong template này, mỗi Observable dẫn xuất và `items$` có một subscriber; **không có HTTP**, nên đó không phải ba network requests. Với `HttpClient.get(...)` cold thì nhiều subscriber của cùng nguồn **có thể** tạo nhiều GET — hãy phân biệt **loại nguồn** chứ không chỉ đếm pipe.

### 6.3. Dùng một state object thay vì nhiều Subject có thể mất đồng bộ

Nếu app có `status`, `courses` và `error`, không nên đặt chúng vào ba `BehaviorSubject` độc lập rồi gọi `next` lần lượt trong handler, khiến consumer có thể nhận tổ hợp trung gian không hợp lệ.

```ts
import { BehaviorSubject } from 'rxjs';

interface LoadState {
  readonly status: 'idle' | 'loading' | 'success' | 'error';
  readonly courses: ReadonlyArray<{ id: string; title: string }>;
  readonly error: string | null;
}

const initial: LoadState = {
  status: 'idle',
  courses: [],
  error: null
};

const stateSubject = new BehaviorSubject<LoadState>(initial);

// Một lần phát là một snapshot nhất quán.
stateSubject.next({
  status: 'loading',
  courses: [],
  error: null
});
```

Tương tự, Signal có thể lưu một state object duy nhất khi nhiều field cần thay đổi **như một transaction**; hoặc dùng `computed` cho những field chỉ dẫn xuất. Nếu dùng nhiều writable Signal độc lập, cần thiết kế rõ bất biến của trạng thái và lúc nào consumer có thể quan sát các cập nhật.

## 7. Hợp đồng `error` và `complete`: điểm khác biệt quan trọng

### 7.1. BehaviorSubject là một stream **có thể kết thúc**

```ts
import { BehaviorSubject } from 'rxjs';

const status = new BehaviorSubject('idle');

status.subscribe({
  next: value => console.log('A:', value),
  error: error => console.error('A error:', error),
  complete: () => console.log('A complete')
});

status.next('loading');
status.complete();
// Subscriber hiện có nhận complete; các lời gọi next sau complete
// không còn phân phối giá trị tới người nghe.

status.subscribe({
  next: value => console.log('B:', value),
  complete: () => console.log('B complete')
});
// Người đến sau complete nhận complete, không được replay snapshot cũ.
```

Tương tự, gọi `status.error(reason)` kết thúc nguồn với lỗi; subscriber hiện tại nhận lỗi, subscriber đến sau cũng gặp lỗi (không phải state bình thường “loading lại”). `getValue()` của một BehaviorSubject lỗi có thể ném lỗi. Nếu bạn dùng `error` của Subject làm cách biểu diễn một lỗi HTTP **tạm thời**, cả state stream có thể chết và không hồi phục được bằng `next(...)` về sau.

**Hợp đồng khuyến nghị cho UI state dài hạn:** giữ nguồn state sống, biểu diễn lỗi I/O **trong giá trị**:

```ts
type DataState<T> =
  | { readonly status: 'idle' }
  | { readonly status: 'loading' }
  | { readonly status: 'success'; readonly data: T }
  | { readonly status: 'error'; readonly message: string };

const state = new BehaviorSubject<DataState<string>>({
  status: 'idle'
});

state.next({ status: 'loading' });
state.next({ status: 'error', message: 'Không tải được dữ liệu' });
state.next({ status: 'loading' }); // Có thể thử lại sau lỗi.
state.next({ status: 'success', data: 'OK' });
```

Signal không có `error()/complete()` ở mức primitive; bạn cũng có thể biểu diễn chính những trạng thái này bằng `signal<DataState<T>>`. Sự khác biệt của `BehaviorSubject` không có nghĩa ta **phải** dùng terminal error/complete cho các sự cố nghiệp vụ.

### 7.2. Khi nào việc complete có chủ ý?

Một stream thể hiện tiến trình hữu hạn có thể complete sau khi kết thúc công việc. Một state service dùng chung nhiều component thường muốn tiếp nhận thao tác mới và retry, nên việc complete subject vì component A bị hủy là **sai nếu component B vẫn dùng cùng root service**.

Hãy phân biệt:

- **Hoàn tất một HTTP request**: một Observable con complete; state service vẫn có thể sống.
- **Kết thúc một command**: ví dụ upload hoàn tất; state có thể chuyển `success`.
- **Kết thúc nguồn state service**: chỉ khi owner và hợp đồng consumer chủ ý yêu cầu.

`AsyncPipe` và `toSignal` có lifecycle subscription riêng; không nhất thiết cần gọi `complete()` trên state Subject để các consumer được dọn. Với một source nội bộ còn sống lâu, `takeUntilDestroyed` hoặc `AsyncPipe` đảm nhiệm phần consumer teardown.

### 7.3. Một BehaviorSubject dùng chung có thể phát đồng bộ và tái nhập

Vì `next` có thể gọi callback subscriber ngay trong call stack, một subscriber gọi lại command ghi lên cùng Subject có thể tạo **reentrancy**:

```ts
const count = new BehaviorSubject(0);
const subscription = count.subscribe(value => {
  if (value === 1) {
    count.next(2); // Phát lồng ngay trong callback nhận 1.
  }
});
count.next(1);
subscription.unsubscribe();
```

Không dựa vào các side effect ghi ngược state trong nhiều subscriber để tạo một chuỗi biến đổi phức tạp. Đặt business rule ở command/reducer; nếu cần tuần tự hóa event, thiết kế hàng đợi hoặc operator phù hợp. `computed` của Signal cũng nên **thuần**, không dùng để `set` các writable Signal khác khi có thể dẫn xuất trực tiếp.

## 8. Giao tiếp giữa Signal và Observable

Nhiều ứng dụng dùng Signals cho view nhưng vẫn có RxJS để xử lý HTTP, WebSocket, form và event. Không cần chọn một primitive duy nhất cho toàn dự án. Tuy nhiên, **cầu nối không bảo đảm hai bên có cùng scheduling**.

### 8.1. `toSignal`: Observable → Signal

```ts
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { CartSubjectStore } from './cart-subject.store';

@Component({
  selector: 'app-cart-subject-to-signal',
  standalone: true,
  providers: [CartSubjectStore],
  template: `
    <p>Giá trị: {{ count() }}</p>
    <button type="button" (click)="addCourse()">Thêm</button>
  `
})
export class CartSubjectToSignalComponent {
  readonly store = inject(CartSubjectStore);

  // items$ phát đồng bộ giá trị ban đầu nhờ BehaviorSubject.
  readonly count = toSignal(this.store.itemCount$, {
    requireSync: true
  });

  addCourse(): void {
    this.store.add({
      id: 'ANG-101',
      title: 'Angular',
      unitPrice: 100,
      quantity: 1
    });
  }
}
```

`toSignal` **subscribe ngay khi gọi**, nên đặt ở field/injection context và tái sử dụng Signal. Trong ví dụ, `itemCount$` dựa trên `BehaviorSubject` có seed và `map`/`distinctUntilChanged` đồng bộ, nên phát một giá trị ngay khi subscribe; `requireSync: true` là hợp lệ.

Nếu trong pipeline thêm `delay`, `debounceTime`, `observeOn(asyncScheduler)`, HTTP, hoặc một operator làm lần phát đầu bất đồng bộ, **không dùng `requireSync: true`**. Hãy đưa `initialValue` thích hợp vào `toSignal` hoặc xử lý trạng thái chưa có dữ liệu:

```ts
// Trong injection context của component/service:
readonly courses = toSignal(this.http.get<Course[]>('/api/courses'), {
  initialValue: [] as Course[]
});
```

Đoạn trên giả định component có `this.http: HttpClient` và type `Course`; nó chỉ minh họa timing. Trả `[]` làm giá trị ban đầu có thể **che lấp trạng thái loading/error**; với UI thực nên sử dụng union state `idle/loading/success/error` khi cần phân biệt tình huống.

**Vòng đời:** mặc định `toSignal` tự dọn subscription theo injection context tạo nó. Nếu tạo trong root service, subscription có thể sống theo root; nếu tạo trong component, nó dừng khi component bị destroy. Đừng đọc từ component rồi nghĩ subscription do root service tạo sẽ tự dừng khi view ấy biến mất.

### 8.2. `toObservable`: Signal → Observable

```ts
import { Injectable, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { distinctUntilChanged, map } from 'rxjs';

@Injectable()
export class ThemeSignalService {
  private readonly themeState = signal<'light' | 'dark'>('light');
  readonly theme = this.themeState.asReadonly();

  readonly theme$ = toObservable(this.theme).pipe(
    distinctUntilChanged(),
    map(theme => ({
      className: theme === 'dark' ? 'dark-mode' : 'light-mode'
    }))
  );

  setTheme(theme: 'light' | 'dark'): void {
    this.themeState.set(theme);
  }
}
```

`toObservable` tạo một Observable dựa trên Signal và cơ chế theo dõi của Angular. **Nó phản ánh state sau khi ổn định, không phải hàng đợi lưu mọi lời gọi `set`.** Nếu một handler thực hiện `theme.set('dark')` rồi `theme.set('light')` rất nhanh, không nên giả định `theme$` luôn phát riêng cả hai event. Lần phát đầu có thể đồng bộ khi nguồn replay đã có giá trị, các lần phát tiếp theo chịu lịch effect/Angular.

Do đó, nếu hợp đồng đòi hỏi **đếm mọi click/mọi lệnh gửi** thì dùng `Subject`/action stream, không lấy `toObservable(signal)` làm nhật ký sự kiện. Nếu hợp đồng chỉ cần **state hiện tại cho một API RxJS**, đây là cầu nối hợp lý.

### 8.3. Không tạo vòng lặp cập nhật hai nguồn sự thật

Anti-pattern:

```ts
// KHÔNG NÊN:
const selectedSignal = signal('C-101');
const selectedSubject = new BehaviorSubject('C-101');

effect(() => selectedSubject.next(selectedSignal()));
selectedSubject.subscribe(id => selectedSignal.set(id));
```

Hai hướng cập nhật có thể tạo vòng phản ứng, emission thừa hoặc thứ tự khó dự đoán. Nếu hệ thống phải hỗ trợ cả hai public API, hãy chỉ giữ **một writable source of truth** rồi tạo **adapter chỉ đọc** cho phía kia.

Ví dụ: `private stateSubject` làm nguồn → `readonly state$` và `readonly state = toSignal(state$, ...)`; hoặc `private stateSignal` làm nguồn → `readonly state` và `readonly state$ = toObservable(state)`. Đừng đồng thời cho consumer ghi vào cả hai.

## 9. Ví dụ thực tế: Signal giữ state, Subject giữ command, RxJS quản lý HTTP

Một tình huống làm rõ **hợp đồng nhiều tầng**:

1. UI tìm khóa học theo chuỗi query, với yêu cầu **giữ trạng thái mới nhất** để template đọc.
2. Mỗi query mới dài ít nhất hai ký tự cần phát `loading` và đợi 250 ms trước khi gọi HTTP.
3. Query mới tới khi HTTP cũ còn pending phải **hủy HTTP cũ**.
4. Query chỉ còn một ký tự vẫn phải **hủy request cũ** và chuyển về `idle`.
5. Nút “Thử lại/Làm mới” cần gửi **command mới dù query không đổi**.
6. Lỗi một request phải trở thành state `error` và không kết thúc luồng nhận command.
7. Component bị destroy phải dừng subscription của service nếu service này thuộc component.

Ở đây không cần buộc `Signal` xử lý mọi event; cũng không cần `BehaviorSubject` làm source of truth cho cả query và từng click. Một thiết kế minh bạch là: **`Subject` phát command, RxJS điều phối I/O, `Signal` giữ state mới nhất**.

### 9.1. Store hoàn chỉnh

Tệp `course-search.store.ts`:

```ts
import {
  DestroyRef, Injectable, computed, inject, signal
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  Subject, catchError, concat, map, of,
  switchMap, timer
} from 'rxjs';

export interface Course {
  readonly id: string;
  readonly title: string;
}

export type SearchState =
  | {
      readonly status: 'idle';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
    }
  | {
      readonly status: 'loading' | 'reloading';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
    }
  | {
      readonly status: 'empty' | 'success';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
    }
  | {
      readonly status: 'error';
      readonly query: string;
      readonly courses: ReadonlyArray<Course>;
      readonly message: string;
    };

type SearchIntent = Readonly<{
  query: string;
  cause: 'query-changed' | 'refresh';
}>;

const initialState: SearchState = {
  status: 'idle',
  query: '',
  courses: []
};

@Injectable()
export class CourseSearchStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);

  private readonly intents$ = new Subject<SearchIntent>();
  private readonly queryState = signal('');
  private readonly stateValue = signal<SearchState>(initialState);

  readonly query = this.queryState.asReadonly();
  readonly state = this.stateValue.asReadonly();
  readonly resultCount = computed(() => this.state().courses.length);

  constructor() {
    this.intents$.pipe(
      switchMap(({ query, cause }) => {
        if (query.length < 2) {
          return of<SearchState>({
            status: 'idle', query, courses: []
          });
        }

        const previous = this.stateValue();
        const keepOld =
          cause === 'refresh' &&
          previous.query === query &&
          (previous.status === 'success' ||
           previous.status === 'empty' ||
           previous.status === 'reloading');
        const cached = keepOld ? previous.courses : [];

        const request$ = timer(250).pipe(
          switchMap(() =>
            this.http.get<Course[]>('/api/courses', {
              params: { q: query }
            })
          ),
          map((courses): SearchState =>
            courses.length === 0
              ? { status: 'empty', query, courses: [] }
              : { status: 'success', query, courses }
          ),
          catchError(() => of<SearchState>({
            status: 'error',
            query,
            courses: cached,
            message: 'Không thể tải danh sách khóa học.'
          }))
        );

        return concat(
          of<SearchState>({
            status: keepOld ? 'reloading' : 'loading',
            query,
            courses: cached
          }),
          request$
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(nextState => {
      this.stateValue.set(nextState);
    });
  }

  search(rawQuery: string): void {
    const normalized = rawQuery.trim();
    if (normalized === this.queryState()) return;

    this.queryState.set(normalized);
    this.intents$.next({
      query: normalized,
      cause: 'query-changed'
    });
  }

  refresh(): void {
    this.intents$.next({
      query: this.queryState(),
      cause: 'refresh'
    });
  }
}
```

### 9.2. Lý do thiết kế

**Một writable source of truth cho state:** `stateValue` là Signal private. Component chỉ có `state` và `resultCount`; không thể `set` trạng thái trực tiếp.

**Một stream cho command:** `intents$` là `Subject` không replay. Khi người dùng yêu cầu refresh cùng chuỗi, lệnh mới vẫn được xử lý; nó không bị ngăn bởi equality của `queryState`. Vì vậy không đặt một `reloadCounter` vào Signal chỉ để khiến HTTP chạy.

**`switchMap` bao quanh cả trạng thái idle:** query ngắn cũng đi qua nhánh mới và hủy timer/HTTP cũ. Nếu đặt `filter(query.length >= 2)` trước `switchMap`, một query ngắn không đến được nơi hủy request trước.

**Loading và reloading khác nhau:** đổi query không dùng dữ liệu của query trước làm kết quả cho query mới. Refresh cùng query khi đã có dữ liệu thì có thể giữ giá trị và phát `reloading`. Khi request reload lỗi, ví dụ giữ mảng cached trong state `error`, đồng thời nêu lỗi rõ; đây là lựa chọn UX chủ động, khác với việc vô tình nuốt error thành danh sách rỗng.

**Subscription do store sở hữu:** một subscription được tạo trong constructor, nối HTTP vào state Signal. `takeUntilDestroyed(this.destroyRef)` ở **sau `switchMap`** giúp khi store bị destroy, subscription kết quả và inner HTTP pending đều được unsubscribe. Không phải mỗi lần template đọc `state()` mới subscribe HTTP.

**Không tự hoàn tất command Subject để báo HTTP lỗi:** `catchError` nằm ở inner request, chuyển lỗi thành state. Outer `intents$` vẫn nhận được command mới.

**Tính mới:** ví dụ không lưu cache theo nhiều query, không tự retry cùng query khi nhập lặp (vì `search` bỏ query không đổi). Nút `refresh()` là hợp đồng retry rõ ràng. Sản phẩm cần cache đa query, phân quyền hoặc TTL phải bổ sung policy riêng.

### 9.3. Component chỉ đọc Signal và phát command

Tệp `course-search.component.ts`:

```ts
import { Component, inject } from '@angular/core';
import { CourseSearchStore } from './course-search.store';

@Component({
  selector: 'app-course-search',
  standalone: true,
  providers: [CourseSearchStore],
  template: `
    <label>
      Tìm khóa học
      <input type="search" (input)="onInput($event)" />
    </label>

    <button type="button" (click)="store.refresh()"
            [disabled]="store.query().length < 2">
      Làm mới kết quả hiện tại
    </button>

    @if (store.state(); as current) {
      @switch (current.status) {
        @case ('idle') {
          <p>Nhập ít nhất hai ký tự để tìm kiếm.</p>
        }
        @case ('loading') {
          <p>Đang tìm "{{ current.query }}"...</p>
        }
        @case ('reloading') {
          <p>Đang cập nhật kết quả "{{ current.query }}"...</p>
        }
        @case ('empty') {
          <p>Không có khóa học phù hợp.</p>
        }
        @case ('success') {
          <p>Tìm thấy {{ store.resultCount() }} khóa học.</p>
        }
        @case ('error') {
          <p role="alert">{{ current.message }}</p>
        }
      }

      @for (course of current.courses; track course.id) {
        <p>{{ course.title }}</p>
      }
    }
  `
})
export class CourseSearchComponent {
  readonly store = inject(CourseSearchStore);

  onInput(event: Event): void {
    if (event.target instanceof HTMLInputElement) {
      this.store.search(event.target.value);
    }
  }
}
```

Do component provide `CourseSearchStore`, mỗi instance component có **một store độc lập**. Thao tác input không gửi HTTP trực tiếp từ template; nó phát command để store xử lý và đẩy state mới. Đọc `store.state()` nhiều lần không tạo thêm subscription hoặc GET.

## 10. Nếu contract bắt buộc Observable: giữ một nguồn `BehaviorSubject` cho state

Trong một dự án dùng nhiều RxJS consumer (ví dụ thư viện chỉ chấp nhận `Observable<SearchState>`), có thể giữ source state bằng BehaviorSubject **mà không đổi nghiệp vụ**.

### 10.1. Phiên bản service Observable

Đây là một bản rút gọn của cùng use case để tập trung vào hợp đồng:

```ts
import { DestroyRef, Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  BehaviorSubject, Subject, catchError, concat,
  map, of, switchMap
} from 'rxjs';
import { Course, SearchState } from './course-search.store';

@Injectable()
export class CourseSearchObservableStore {
  private readonly http = inject(HttpClient);
  private readonly destroyRef = inject(DestroyRef);
  private readonly intents$ = new Subject<string>();

  private readonly stateSubject = new BehaviorSubject<SearchState>({
    status: 'idle',
    query: '',
    courses: []
  });
  readonly state$ = this.stateSubject.asObservable();

  constructor() {
    this.intents$.pipe(
      switchMap(query => {
        if (query.trim().length < 2) {
          return of<SearchState>({
            status: 'idle', query, courses: []
          });
        }

        return concat(
          of<SearchState>({
            status: 'loading', query, courses: []
          }),
          this.http.get<Course[]>('/api/courses', {
            params: { q: query.trim() }
          }).pipe(
            map((courses): SearchState => ({
              status: courses.length ? 'success' : 'empty',
              query,
              courses
            })),
            catchError(() => of<SearchState>({
              status: 'error',
              query,
              courses: [],
              message: 'Không tải được khóa học.'
            }))
          )
        );
      }),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe(state => this.stateSubject.next(state));
  }

  search(query: string): void {
    this.intents$.next(query);
  }
}
```

Khác biệt **cố ý** với bản Signal mục 9: đây là ví dụ ngắn không có timer/debounce, không phân biệt refresh, và trả state `loading` cho mỗi query hợp lệ. Mục đích là minh họa cách chuyển **đầu ra state** từ `Signal` sang `Observable`, không phải hai implementation có tất cả tính năng giống hệt.

`stateSubject` là nguồn writable private; các consumer chỉ subscribe `state$`. `BehaviorSubject` phát state ban đầu ngay khi subscriber mới đăng ký, kể cả khi chưa có query. `catchError` ở inner giúp stream tiếp tục nhận command sau lỗi. `takeUntilDestroyed` đóng subscription từ command tới HTTP khi owner bị hủy.

### 10.2. Lưu ý subscription đến muộn

`BehaviorSubject` giữ snapshot mới nhất cho subscriber mới; ví dụ trong store này HTTP được sở hữu bởi **subscription constructor**, không phải bởi số consumer của `state$`. Việc subscribe `state$` ở ba component **không** tạo ba HTTP; HTTP xảy ra khi `store.search(...)` phát command.

Tuy nhiên, nếu bạn thay thiết kế thành:

```ts
// KHÁC: state$ là một pipeline cold do caller subscribe mới chạy.
readonly state$ = this.queryChanges$.pipe(
  switchMap(query => this.http.get<Course[]>('/api/courses', {
    params: { q: query }
  }))
);
```

thì **mỗi subscriber** của pipeline này có thể tạo một subscription riêng tới query nguồn và request HTTP riêng. Lúc đó cần cân nhắc `shareReplay` trên một Observable **ổn định** hoặc một store sở hữu I/O tập trung. **Hợp đồng chia sẻ nguồn phụ thuộc vào pipeline, không chỉ phụ thuộc tên field `state$`.**

## 11. Vòng đời owner: component, feature hay root?

Một service giữ Signal hoặc BehaviorSubject **không tự có một vòng đời cố định** chỉ vì bạn viết `@Injectable()`. Vòng đời phụ thuộc **nơi service được provide**:

| Phạm vi | Cách cấu hình | Ai dùng chung state? | Khi nào cần reset/dọn? |
| --- | --- | --- | --- |
| Component | `@Component({ providers: [MyStore] })` | Component và các child lấy từ injector tương ứng | Khi instance component/owner bị hủy |
| Parent panel/wizard | Provider tại host parent | Các bước/child trong cùng parent | Khi kết thúc quy trình hoặc host bị hủy |
| Route/feature | Route providers hoặc injector feature | Các consumer được resolve từ injector đó | Theo lifecycle **thực tế** của route injector, có thể được giữ để tái sử dụng |
| Root | `@Injectable({ providedIn: 'root' })` | Mọi consumer dùng cùng root injector | Thường sống suốt ứng dụng; reset theo nghiệp vụ |
| Global NgRx Store | `provideStore`/feature config | Các component có quyền đọc feature | Theo owner Store/feature và action reset |

### 11.1. Hai component cùng class có thể có hai state hoàn toàn độc lập

`CartSignalComponent` ở mục 5 đặt `providers: [CartSignalStore]`, nên:

```text
CartSignalComponent A  --inject--> CartSignalStore A --Signal items A
CartSignalComponent B  --inject--> CartSignalStore B --Signal items B
```

Mỗi host tạo một service instance riêng. Nếu chuyển `CartSignalStore` sang `providedIn: 'root'` và bỏ provider override, hai host dùng chung root instance; đó là **thay đổi hợp đồng chia sẻ**, không chỉ là tối ưu DI.

### 11.2. Component destroy không xóa state trong root service

Khi root service giữ `BehaviorSubject`, việc component A unsubscribe qua `AsyncPipe` không làm Subject complete; component B vẫn có thể subscribe và nhận snapshot hiện tại. Đây thường là hành vi đúng cho preference dùng chung. Nhưng với state riêng theo user/tenant hoặc bản nháp màn hình, **root lifetime có thể quá dài**.

Nếu logout cần reset:

```ts
// Ý tưởng command của session-owned store:
onLogout(): void {
  this.clearUserState();
  this.cancelPendingRequests();
}
```

Đoạn này là **phác thảo hợp đồng**, không phải một phương thức có sẵn của Angular; bạn phải tự triển khai cache invalidation/cancellation phù hợp. Tránh dùng một root cache theo URL đơn giản cho dữ liệu cá nhân của nhiều tài khoản; cần phân vùng khóa theo context và dọn khi đổi phiên.

### 11.3. `takeUntilDestroyed` chỉ hủy khi đúng owner bị destroy

Trong `CourseSearchStore` ở mục 9, `DestroyRef` thuộc instance của service được provide tại component. Khi component bị destroy, Angular destroy injector ấy, `takeUntilDestroyed(this.destroyRef)` dừng stream và HTTP con.

Nếu bạn chuyển chính store đó lên root, cùng đoạn `takeUntilDestroyed` sẽ gắn với **root injector**, không phải mỗi component. Hủy một view không làm root service dừng subscription. Điều đó có thể phù hợp khi cần background sync; nếu không, hãy thiết kế cơ chế stop theo số người nghe hoặc owner nhỏ hơn.

**Đừng đánh đồng vòng đời của giá trị với vòng đời subscription:** Signal có thể còn đọc được nếu đối tượng chứa nó vẫn được giữ tham chiếu; Observable subscription có thể bị hủy trong khi root service vẫn giữ giá trị cuối.

## 12. NgRx: hợp đồng action, reducer, selector và Signal consumer

Khi state liên quan nhiều feature hoặc cần hành vi có lịch sử action, NgRx cho phép tách rõ **ý định ghi** khỏi **state hiển thị**. Nó không buộc mọi consumer phải là Observable:

- **Reducer** là phép biến đổi thuần, đồng bộ từ `state + action` sang state mới.
- **Selector** dẫn xuất dữ liệu; consumer có thể đọc qua Observable hoặc Signal tùy API/version.
- **Effects** là ranh giới side effect và HTTP, lắng nghe action, chọn `switchMap`/`concatMap`/`exhaustMap`, phát action kết quả.

### 12.1. Ví dụ action và reducer giữ state có kiểu

```ts
import { createAction, createReducer, on, props } from '@ngrx/store';

export interface Course {
  id: string;
  title: string;
}

type CoursesState =
  | { status: 'idle'; courses: Course[] }
  | { status: 'loading'; courses: Course[] }
  | { status: 'success'; courses: Course[] }
  | { status: 'error'; courses: Course[]; message: string };

export const loadCourses = createAction('[Courses] Load');
export const loadCoursesSucceeded = createAction(
  '[Courses API] Load Succeeded',
  props<{ courses: Course[] }>()
);
export const loadCoursesFailed = createAction(
  '[Courses API] Load Failed',
  props<{ message: string }>()
);

export const coursesReducer = createReducer<CoursesState>(
  { status: 'idle', courses: [] },
  on(loadCourses, (): CoursesState => ({
    status: 'loading',
    courses: []
  })),
  on(loadCoursesSucceeded, (_state, { courses }): CoursesState => ({
    status: 'success',
    courses
  })),
  on(loadCoursesFailed, (_state, { message }): CoursesState => ({
    status: 'error',
    courses: [],
    message
  }))
);
```

Reducer không gọi `HttpClient` và không có `subscribe()`. Trong ứng dụng thật, reducer cũng cần quy định khi nào giữ kết quả cũ trong lúc refresh và cách xử lý action đến trễ; ví dụ tập trung vào nguyên tắc quản lý trạng thái.

### 12.2. Effect thực hiện I/O, không phải selector/template

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';
import {
  Course, loadCourses, loadCoursesSucceeded, loadCoursesFailed
} from './courses.state';

@Injectable()
export class CoursesEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly load$ = createEffect(() => this.actions$.pipe(
    ofType(loadCourses),
    switchMap(() =>
      this.http.get<Course[]>('/api/courses').pipe(
        map(courses => loadCoursesSucceeded({ courses })),
        catchError(() => of(loadCoursesFailed({
          message: 'Không tải được danh sách khóa học.'
        })))
      )
    )
  ));
}
```

`catchError` nằm **bên trong** request HTTP nên khi một GET lỗi, Effect vẫn còn khả năng nhận `loadCourses` tiếp theo. `switchMap` hủy request cũ khi có action load mới; nếu phải xử lý mọi lệnh ghi theo thứ tự, `concatMap` hoặc chính sách khác sẽ phù hợp hơn.

### 12.3. Cùng Store, hai cách đọc

```ts
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';
import { Store } from '@ngrx/store';
import { selectAllCourses } from './courses.selectors';

@Component({
  selector: 'app-course-summary',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Signal: {{ courses().length }} khóa học</p>
    <p>Observable: {{ (courses$ | async)?.length ?? 0 }} khóa học</p>
    <button (click)="reload()">Tải lại</button>
  `
})
export class CourseSummaryComponent {
  private readonly store = inject(Store);

  readonly courses = this.store.selectSignal(selectAllCourses);
  readonly courses$ = this.store.select(selectAllCourses);

  reload(): void {
    this.store.dispatch(loadCourses());
  }
}
```

`selectAllCourses` được giả định là một selector đã khai báo/cấu hình trên feature state; ví dụ phân biệt **contract tiêu thụ** chứ không cung cấp đủ bootstrap Store. Cả hai API đều đọc cùng dữ liệu Store nếu cùng feature; **đọc selector không tự phát action hoặc tạo HTTP**.

Nếu dự án dùng **NgRx SignalStore** thay vì classic Store, nguyên tắc vẫn vậy: API đọc Signal, phương thức ghi có ý nghĩa, side effect và owner được xác định rõ. Không có lý do đưa mọi toggle cục bộ lên global Store chỉ vì codebase có NgRx.

## 13. Kiểm thử hợp đồng state service

Một bộ test tốt không chỉ kiểm tra có dùng `signal` hay `BehaviorSubject`. Nó kiểm **dữ liệu ban đầu**, **quyền ghi**, **giá trị người tiêu thụ nhận**, **lỗi/retry**, **request bị hủy** và **vòng đời owner**.

### 13.1. Test giỏ hàng Signal: đọc đồng bộ, dẫn xuất, reset

```ts
import { TestBed } from '@angular/core/testing';
import { CartSignalStore } from './cart-signal.store';

it('Signal store có seed, computed và cập nhật bất biến', () => {
  TestBed.configureTestingModule({
    providers: [CartSignalStore]
  });
  const store = TestBed.inject(CartSignalStore);

  expect(store.items()).toEqual([]);
  expect(store.itemCount()).toBe(0);
  expect(store.total()).toBe(0);

  store.add({
    id: 'A',
    title: 'Angular',
    unitPrice: 100,
    quantity: 2
  });
  expect(store.itemCount()).toBe(2);
  expect(store.total()).toBe(200);

  const oldItems = store.items();
  store.add({
    id: 'A',
    title: 'Angular',
    unitPrice: 100,
    quantity: 1
  });

  expect(store.items()).not.toBe(oldItems);
  expect(store.items()[0].quantity).toBe(3);
  expect(oldItems[0].quantity).toBe(2);
  expect(store.total()).toBe(300);

  store.clear();
  expect(store.items()).toEqual([]);
  expect(store.total()).toBe(0);
});
```

Điểm đáng chú ý: không cần một lượt Angular change detection để đọc `store.total()` sau khi gọi `add`. Giá trị Signal và computed là **đồng bộ tại điểm đọc**. Điều đó không đồng nghĩa `effect` hoặc DOM template đã được render tại dòng `add`.

### 13.2. Test BehaviorSubject: subscriber đến muộn nhận state hiện tại

```ts
import { TestBed } from '@angular/core/testing';
import { CartSubjectStore } from './cart-subject.store';

it('BehaviorSubject replay state hiện tại cho người đến muộn', () => {
  TestBed.configureTestingModule({
    providers: [CartSubjectStore]
  });
  const store = TestBed.inject(CartSubjectStore);

  const seenA: number[] = [];
  const seenB: number[] = [];
  const a = store.itemCount$.subscribe(value => seenA.push(value));
  expect(seenA).toEqual([0]);

  store.add({
    id: 'A',
    title: 'Angular',
    unitPrice: 100,
    quantity: 2
  });
  expect(seenA).toEqual([0, 2]);

  const b = store.itemCount$.subscribe(value => seenB.push(value));
  expect(seenB).toEqual([2]); // Có giá trị hiện tại ngay khi subscribe.

  store.clear();
  expect(seenA).toEqual([0, 2, 0]);
  expect(seenB).toEqual([2, 0]);

  a.unsubscribe();
  b.unsubscribe();
});
```

Đây là kiểm thử contract `Observable`, không chỉ đọc `getValue()`. Nó còn chứng minh consumer B không phải chờ một `next` mới để nhận state đã tồn tại.

### 13.3. Test equality: Subject có thể phát trùng

```ts
import { BehaviorSubject, distinctUntilChanged } from 'rxjs';

it('next cùng giá trị vẫn phát nếu không distinctUntilChanged', () => {
  const subject = new BehaviorSubject(1);
  const all: number[] = [];
  const distinct: number[] = [];

  const a = subject.subscribe(x => all.push(x));
  const b = subject.pipe(
    distinctUntilChanged()
  ).subscribe(x => distinct.push(x));

  subject.next(1);
  subject.next(1);
  subject.next(2);

  expect(all).toEqual([1, 1, 1, 2]);
  expect(distinct).toEqual([1, 2]);

  a.unsubscribe();
  b.unsubscribe();
});
```

Nếu cùng bài toán dùng writable Signal mặc định, `state.set(1)` khi đã là `1` không thông báo thay đổi cho các reactive consumers. Vì vậy, khi chuyển từ Subject sang Signal, test cần tách **state** với **event**, không chỉ so kiểu dữ liệu đầu ra.

### 13.4. Test HTTP: query mới hủy request cũ, refresh cùng query vẫn chạy

`CourseSearchStore` ở mục 9 dùng `timer(250)`. Test bên dưới sử dụng `fakeAsync/tick(ms)` trong một bộ test **có ZoneJS testing** để điều khiển timer. Với dự án hoàn toàn zoneless, có thể đưa scheduler vào service và dùng `TestScheduler` cho phần timing, thay vì cố chạy `fakeAsync` không có môi trường Zone tương ứng.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CourseSearchStore } from './course-search.store';

it('query mới hủy HTTP cũ; refresh cùng query tạo GET mới', fakeAsync(() => {
  TestBed.configureTestingModule({
    providers: [
      CourseSearchStore,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const store = TestBed.inject(CourseSearchStore);
  const controller = TestBed.inject(HttpTestingController);

  expect(store.state().status).toBe('idle');
  store.search('angular');
  expect(store.state().status).toBe('loading');
  tick(249);
  controller.expectNone('/api/courses');

  tick(1);
  const requestA = controller.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );

  store.search('rxjs'); // switchMap unsubscribe inner của angular ngay.
  expect(requestA.cancelled).toBeTrue();
  expect(store.state().status).toBe('loading');

  tick(250);
  const requestB = controller.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'rxjs'
  );
  requestB.flush([{ id: 'R-1', title: 'RxJS' }]);

  expect(store.state().status).toBe('success');
  expect(store.state().courses[0].id).toBe('R-1');

  // Cùng query; không fake việc đổi query để refresh.
  store.search('rxjs');
  controller.expectNone('/api/courses');

  store.refresh();
  expect(store.state().status).toBe('reloading');
  expect(store.state().courses[0].id).toBe('R-1');
  tick(250);

  const requestC = controller.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'rxjs'
  );
  requestC.flush([{ id: 'R-2', title: 'RxJS nâng cao' }]);

  expect(store.state().status).toBe('success');
  expect(store.state().courses[0].id).toBe('R-2');

  // Query ngắn vẫn đi qua switchMap và hủy nhánh cũ nếu còn chạy.
  store.search('x');
  expect(store.state().status).toBe('idle');
  tick(250);
  controller.expectNone('/api/courses');

  controller.verify({ ignoreCancelled: true });
}));
```

Thử nghiệm chứng minh **hợp đồng command** và **vòng đời I/O**, không chỉ kiểm tra UI có đổi chữ. Khi query B đến, request A đã pending và `cancelled` trở thành true; refresh cùng query sau khi B thành công tạo request mới có chủ ý, còn `search('rxjs')` lặp lại bị bỏ bởi contract `search`.

### 13.5. Test owner: destroy component phải dừng HTTP pending

`CourseSearchComponent` cung cấp `CourseSearchStore` ở scope component. Vì vậy destroy fixture phải destroy store context và dừng HTTP:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { CourseSearchComponent } from './course-search.component';

it('component destroy hủy HTTP do store cấp component sở hữu', fakeAsync(() => {
  TestBed.configureTestingModule({
    imports: [CourseSearchComponent],
    providers: [provideHttpClient(), provideHttpClientTesting()]
  });
  const controller = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(CourseSearchComponent);
  fixture.detectChanges();

  fixture.componentInstance.store.search('angular');
  tick(250);

  const pending = controller.expectOne(request =>
    request.url === '/api/courses' &&
    request.params.get('q') === 'angular'
  );
  expect(pending.cancelled).toBeFalse();

  fixture.destroy();
  expect(pending.cancelled).toBeTrue();
  controller.verify({ ignoreCancelled: true });
}));
```

Nếu chính service này được provide tại root, destroy **một** component đọc state sẽ không tự destroy root instance và request do root instance sở hữu; test phải được viết đúng phạm vi provider đã chọn.

### 13.6. Test hai component có state cô lập khi provider nằm ở component

```ts
import { TestBed } from '@angular/core/testing';
import { CartSignalComponent } from './cart-signal.component';

it('hai CartSignalComponent có store instance khác nhau', () => {
  TestBed.configureTestingModule({
    imports: [CartSignalComponent]
  });

  const first = TestBed.createComponent(CartSignalComponent);
  const second = TestBed.createComponent(CartSignalComponent);

  expect(first.componentInstance.store)
    .not.toBe(second.componentInstance.store);

  first.componentInstance.addCourse();
  expect(first.componentInstance.store.itemCount()).toBe(1);
  expect(second.componentInstance.store.itemCount()).toBe(0);

  first.destroy();
  second.destroy();
});
```

Test này kiểm tra **phạm vi chia sẻ**, không chỉ một phương thức `add`. Nếu yêu cầu sản phẩm là cùng một giỏ hàng cho mọi component, test này **cố ý không phải** hợp đồng mong muốn: cần nâng owner lên root/feature và test ngược lại rằng hai consumer dùng chung instance.

### 13.7. Marble test: lọc duplicate values khi API là Observable

```ts
import { distinctUntilChanged } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('distinctUntilChanged chỉ phát khi giá trị thay đổi', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, expectObservable }) => {
    const source$ = hot('-a-b-c-|', {
      a: 1, b: 1, c: 2
    });

    expectObservable(source$.pipe(distinctUntilChanged()))
      .toBe('-a---c-|', {
        a: 1, c: 2
      });
  });
});
```

Marble test kiểm tra luồng Observable và thời gian các lần phát **một cách độc lập**. Nó không thay `HttpTestingController` khi cần chứng minh một HTTP thật bị unsubscribe, cũng không tự flush change detection Angular.

## 14. Cây quyết định chọn primitive cho hợp đồng

Khi API được thiết kế từ đầu, đi lần lượt qua các câu hỏi:

1. **Consumer chỉ cần giá trị hiện tại trong template/`computed` Angular?** Một state Signal private + readonly Signal public là lựa chọn tự nhiên.
2. **Consumer cần một Observable có subscription/`pipe`, hoặc nhiều thư viện RxJS đã phụ thuộc vào nó?** BehaviorSubject private + public Observable phù hợp nếu service phải giữ snapshot hiện tại; nguồn event thuần nên dùng `Subject` chứ không phải BehaviorSubject.
3. **Có side effect HTTP/timer?** Đừng nhét công việc vào `computed` hoặc getter template. Dùng command stream, `switchMap`, `HttpClient`, `resource` hoặc NgRx Effect theo hợp đồng.
4. **Có cả Signal lẫn Observable consumers?** Giữ một writable source of truth, tạo bridge **chỉ đọc** bằng `toSignal`/`toObservable`, xác định rõ scheduling và lifetime.
5. **State cần chia sẻ rộng?** Xác định owner component, parent, route/feature hoặc root; khi cần nhiều feature, action/reducer/audit, cân nhắc NgRx.
6. **Từng event phải được giữ lại hay chỉ cần state cuối?** Với từng event dùng `Subject`/action; với snapshot UI dùng Signal/BehaviorSubject.

### Ví dụ chọn theo nhu cầu

| Nhu cầu | Public contract nên ưu tiên | Ghi chú |
| --- | --- | --- |
| Hiển thị số lượng sản phẩm từ state local Angular | `readonly itemCount: Signal<number>` | `computed` dẫn xuất; không subscribe |
| API thư viện phụ thuộc Observable đầu ra | `readonly count$: Observable<number>` | `BehaviorSubject` nếu cần seed/replay |
| Event “Lưu” cần ghi nhận mỗi lần click | `save(command): void` hoặc `save$: Observable<Command>` | Dùng command source, không dùng same-value state update |
| Search input với yêu cầu mới nhất thắng | `search(query)` và state Signal/Observable | `switchMap` để hủy HTTP cũ |
| Nút upload không nhận click lặp khi đang gửi | Command + `exhaustMap` | Thêm idempotency phía server nếu cần |
| Nhiều child cùng wizard, state reset khi đóng | Service provider tại wizard host | Không tự đưa lên root |
| State session/auth dùng toàn ứng dụng | Root/session store có reset rõ | Không cache dữ liệu user A cho user B |
| State đa feature có action/reducer và Effect | NgRx Store/SignalStore tùy dự án | Không tạo HTTP trong reducer/selector |

### Ba điều **không thể** quyết định chỉ từ primitive

**1. Có cache HTTP không?** BehaviorSubject giữ snapshot hiện tại, Signal cũng vậy; điều đó không tự thiết lập TTL, invalidation, cache theo ID hay dedupe request nhiều owner. Một HTTP Observable cold được subscribe nhiều lần vẫn có thể gửi nhiều GET.

**2. Có hủy được công việc gốc không?** `switchMap` hủy subscription của inner Observable; `HttpClient` hợp tác với unsubscribe. Một Promise đã chạy không tự dừng vì bạn đổi Signal hoặc unsubscribe Observable bọc Promise, trừ khi nguồn gốc có cơ chế AbortSignal/cancel.

**3. Có an toàn cho mutation không?** Cả Signal và BehaviorSubject không bảo đảm POST nghiệp vụ exactly-once. Với giao dịch nhạy cảm, cần command rõ nghĩa, điều phối ở client và idempotency/ràng buộc phía server.

## 15. Những sai lầm thường gặp khi thiết kế state service

| Dấu hiệu hoặc anti-pattern | Vì sao có vấn đề | Cách sửa theo hợp đồng |
| --- | --- | --- |
| Expose `readonly count = signal(0)` rồi cho mọi consumer `set` | `readonly` của property TypeScript **không** ngăn gọi `count.set()` | Giữ writable private, public `asReadonly()` và command methods |
| Expose thẳng `BehaviorSubject` | Consumer có thể `next/error/complete` và phá stream dùng chung | Private subject, public `subject.asObservable()` |
| Dùng `Subject` thường cho state cần giá trị ban đầu | Subscriber mới không nhận snapshot quá khứ | `BehaviorSubject(seed)` hoặc Signal |
| Dùng `BehaviorSubject` cho mỗi click “Lưu” | Subscriber mới có thể nhận lại event cuối và chạy lệnh sai | `Subject<Command>` hoặc NgRx action |
| Gọi `subject.error(httpError)` khi HTTP tạm lỗi | State stream kết thúc, không thể retry qua cùng channel | Emit state `{status:'error', message}`, tiếp tục chờ command |
| Gọi `subject.complete()` khi một component rời đi nhưng root service vẫn được dùng | Các consumer còn lại mất nguồn state | Cleanup consumer subscription; complete chỉ theo hợp đồng owner |
| Coi `signal.set(x)` là một event ngay cả khi `x` không đổi | Signal có equality và scheduling, không bảo toàn mọi intent | Dùng event/command stream riêng |
| Dùng `getValue()` trong mọi component để “đọc một lần” | Mất khả năng reactivity/cleanup, consumer phải tự đồng bộ view | Public Observable + `AsyncPipe`/`toSignal` |
| Dùng `toSignal` lặp lại trong getter/template | Mỗi lần có thể tạo subscription mới, kể cả HTTP cold | Tạo một Signal tại field trong injection context |
| Bật `requireSync:true` cho HTTP Observable | HTTP thường không phát đồng bộ; có thể lỗi runtime | `initialValue` hoặc union state có loading |
| Dùng `toObservable(signal)` như nhật ký từng `set` | Các cập nhật nhanh có thể được gom khi Signal ổn định | `Subject`/action stream cho event cần đủ từng lần |
| Để `computed` gọi API hoặc `subscribe` | Phép dẫn xuất có thể tính lại, khó kiểm soát side effect | Service/facade command, RxJS/NgRx Effect cho I/O |
| Nested `subscribe` cho HTTP trong listener khác | Inner khó hủy, khó quản lý error và race | `switchMap`/`concatMap`/`mergeMap`/`exhaustMap` |
| Đặt `filter(query.length >= 2)` trước `switchMap` | Khi query ngắn, nó không hủy HTTP query cũ | Xử lý query ngắn **trong** `switchMap` |
| Catch lỗi ở ngoài `switchMap` của nguồn sự kiện lâu dài | Một lỗi có thể kết thúc cả pipeline command | Catch trong inner, emit state error rồi chờ event mới |
| Nhiều `AsyncPipe` trên cùng HTTP cold không share | Mỗi subscriber có thể tạo một GET | Một binding/template alias, hoặc share một source ổn định |
| Dùng `shareReplay` trong factory trả Observable mới mỗi lần | Mỗi factory call có cache riêng | Lưu một instance hoặc quản lý Map theo khóa |
| Bật `refCount:false` trên stream vô hạn mà không có owner | Nguồn có thể tiếp tục chạy khi không còn consumer | Dùng cleanup/refCount hợp lý và đo subscription nguồn |
| Component A và B vô tình dùng chung giỏ local | State service đặt ở root rộng hơn yêu cầu | Provide ở host component/feature phù hợp |
| Dữ liệu user A sống qua phiên user B | Root store/cache thiếu session key/invalidation | Xóa state/cache/HTTP pending khi đổi phiên |
| So sánh object bằng tham chiếu nhưng sửa object trực tiếp | Angular/`distinctUntilChanged` có thể bỏ sót thay đổi | Dùng immutable update, readonly types và selector thuần |

## 16. Bài tập thực hành

### Bài 1 — Phân tích hợp đồng trước khi chọn

Chọn giữa `Signal`, `BehaviorSubject`, `Subject`, hoặc kết hợp chúng cho từng yêu cầu:

1. Component Angular đọc màu theme hiện tại và cần cập nhật khi người dùng đổi theme.
2. Một thư viện cần `Observable<number>` đại diện cho số lượng sản phẩm, subscriber đến muộn phải có số hiện tại ngay.
3. Mỗi click “Gửi báo cáo” phải được xử lý thành một command, ngay cả khi payload giống lần trước.
4. Một component tìm kiếm cần state `loading/error/success` và hủy HTTP của query cũ.
5. Một feature lớn có nhiều route cần Store và lịch sử action.

Giải thích **tại sao** chọn primitive thay vì liệt kê tên.

### Bài 2 — Đếm lần phát

Đoạn mã:

```ts
const countSignal = signal(1);
const countSubject = new BehaviorSubject(1);

countSignal.set(1);
countSignal.set(2);

const values: number[] = [];
countSubject.subscribe(v => values.push(v));
countSubject.next(1);
countSubject.next(2);
```

Sau khi chạy, `countSignal()` bằng bao nhiêu? `values` gồm những gì? Nếu thêm `distinctUntilChanged` trước `subscribe` thì `values` thay đổi như thế nào? Vì sao không thể dùng số lần chạy của Angular `effect` để đếm mọi `set`?

### Bài 3 — Bảo vệ quyền ghi

Service đang để public:

```ts
class BadStore {
  readonly items = signal<string[]>([]);
}
```

Một component có thể gọi `store.items.set(['hacked'])` không? Hãy thiết kế lại thành writable private, readonly public, command `add/remove/clear` và cập nhật mảng bất biến. Nêu giới hạn của `asReadonly` đối với object lồng nhau.

### Bài 4 — Terminal error với BehaviorSubject

Một service gọi `stateSubject.error(httpError)` khi API 503. Sau đó người dùng nhấn Retry và service gọi `stateSubject.next({status:'loading'})`. Subscriber cũ và subscriber mới sẽ như thế nào? Sửa lại để stream state không bị kết thúc vì một request lỗi.

### Bài 5 — Giữ một source of truth khi bridge

Ứng dụng đã có `private subject = new BehaviorSubject<CartState>(initial)` nhưng template mới muốn đọc Signal. Nêu cách tạo `readonly state = toSignal(subject.asObservable(), { requireSync: true })` trong injection context và bảo đảm consumer không được ghi Signal. Nếu luồng có `debounceTime(50)` trước cầu nối, còn dùng `requireSync` được không?

### Bài 6 — Tìm và hủy HTTP cũ

Với `CourseSearchStore` mục 9, người dùng nhập `angular`, qua 250 ms HTTP A chạy; sau đó nhập `rxjs` khi A pending. Nêu từng trạng thái và thời điểm HTTP A bị unsubscribe. Nếu người dùng chỉ nhập `a` thì có hủy A không? Nếu họ gọi `refresh()` với `rxjs` khi kết quả trước đã thành công thì hiện trạng thái nào?

### Bài 7 — Scope và dữ liệu cá nhân

Hai wizard tạo đơn cùng tồn tại. Mỗi wizard cần bản nháp riêng; sau khi wizard A hoàn tất, dữ liệu A không được xuất hiện trong wizard B. Bạn sẽ đặt provider ở đâu? Nếu chuyển store lên root mà không bổ sung key/reset, điều gì xảy ra? Nêu test cần viết.

### Bài 8 — Source hot và HTTP cold

Một `BehaviorSubject<string>` giữ query. Hai component subscribe vào `query$`, sau đó mỗi component dùng `switchMap(query => http.get(...))` để tạo kết quả riêng. Có thể có bao nhiêu GET cho cùng query? Đặt `shareReplay` ở vị trí nào nếu muốn cả hai cùng sử dụng **một HTTP**? Vì sao không nên tạo Observable mới mỗi lần getter template được đọc?

### Bài 9 — Chọn toán tử cho command

Chọn operator cho: (a) autocomplete chỉ cần kết quả mới nhất; (b) POST thanh toán không nhận click thứ hai khi đang gửi; (c) hàng đợi cập nhật cần thực hiện tuần tự; (d) nhiều request độc lập có thể chạy đồng thời. Giải thích vì sao không dùng `switchMap` cho mọi thao tác ghi.

### Bài 10 — Viết kiểm thử hợp đồng đầy đủ

Thiết kế bốn test cho một state service bất kỳ:

1. Người tiêu thụ mới thấy state khởi tạo hoặc state hiện tại.
2. Chỉ API command mới có quyền sửa state; dữ liệu cũ không bị mutate.
3. Lỗi HTTP cho phép thử lại mà stream vẫn hoạt động.
4. Component destroy làm hủy HTTP pending đúng owner.

Trong trường hợp nào dùng `TestScheduler`, trong trường hợp nào cần `HttpTestingController` hoặc fixture Angular?

## 17. Đáp án tự đối chiếu

1. **Bài 1:** (a) Signal private + readonly Signal; (b) BehaviorSubject private + Observable public, hoặc Signal + `toObservable` nếu timing phù hợp; (c) Subject/NgRx action cho từng event; (d) Subject command + RxJS `switchMap` + Signal/BehaviorSubject state; (e) NgRx Store/Effects nếu hợp đồng tổ chức yêu cầu. Không có “một primitive tốt nhất” cho tất cả.
2. **Bài 2:** `countSignal() === 2`. `values` ban đầu `[1, 1, 2]` (BehaviorSubject phát seed khi subscribe, rồi từng `next`); thêm `distinctUntilChanged` thì thành `[1, 2]`. Angular effect phản ứng với state và scheduling, có thể gộp các lần cập nhật đồng bộ; không là event counter.
3. **Bài 3:** Có: property `readonly` không loại bỏ method của writable Signal. Giữ `private readonly itemsState`, đưa ra `itemsState.asReadonly()` và các command tạo mảng mới. `asReadonly` không đóng băng sâu các object; dùng readonly types và immutable updates.
4. **Bài 4:** Subject đã lỗi là kênh terminal; subscriber hiện có nhận lỗi, subscriber mới gặp lỗi, `next` không phục hồi channel. Catch HTTP inner và phát `{status:'error', message}` như một giá trị state; giữ state stream sống cho retry.
5. **Bài 5:** Tạo `toSignal` một lần trong component/service injection context; BehaviorSubject seed phát đồng bộ nên `requireSync:true` phù hợp nếu pipeline cũng đồng bộ. Có `debounceTime` thì không còn bảo đảm phát đồng bộ; dùng `initialValue` hoặc trạng thái loading/undefined.
6. **Bài 6:** `search('angular')` → loading, sau 250 ms HTTP A; `search('rxjs')` → `switchMap` hủy A ngay, state loading query mới, rồi HTTP B. `search('a')` cũng hủy nhánh cũ và đưa state idle. `refresh()` cùng query có dữ liệu → reloading giữ cached list; GET mới thay kết quả hoặc phát error.
7. **Bài 7:** Provide store tại host từng wizard (hoặc session độc lập theo wizard ID), không dùng một root singleton chung nếu muốn hai bản nháp tách biệt. Test tạo hai fixture, update A, assert B không đổi; destroy A, tạo C mới và kiểm tra seed.
8. **Bài 8:** Mỗi component tạo một pipeline HTTP riêng nên có thể có **hai GET** dù `query$` hot. Chia sẻ **pipeline sau `switchMap`** trong một service instance ổn định bằng `shareReplay({bufferSize:1,refCount:true})` nếu hợp đồng muốn dedupe/replay; không đặt một `shareReplay` riêng trong mỗi lần gọi factory. Nếu cần cache theo query, phải thiết kế invalidation và giữ ngữ cảnh query tránh hiển thị kết quả cũ như query mới.
9. **Bài 9:** (a) `switchMap`; (b) `exhaustMap` và idempotency phía server; (c) `concatMap`; (d) `mergeMap`, có thể giới hạn concurrency. `switchMap` unsubscribe công việc cũ, không đảm bảo hoàn tác mutation đã đến server.
10. **Bài 10:** Dùng unit test `TestBed` cho state/Signal/BehaviorSubject, `TestScheduler` cho timing/operator thuần RxJS; `HttpTestingController` để chứng minh request và `cancelled`; fixture/component lifecycle để chứng minh owner cleanup. Test thành công không chỉ là một log, mà phải assert trạng thái và I/O quan sát được.

## 18. Ghi nhớ

**Signal hay BehaviorSubject không phải lựa chọn theo sở thích cá nhân; đó là một quyết định về hợp đồng service.** Bắt đầu từ câu hỏi: consumer cần **đọc state hiện tại** hay **subscribe Observable**? Có cần phát lại snapshot cho người đến muộn? Các cập nhật cùng giá trị có phải là event mới không? Ai được quyền ghi? Khi nào lỗi tạm thời phải hiển thị mà không làm nguồn chết? Ai sở hữu subscription và khi nào phải dọn?

Trong Angular hiện đại, một khuôn mẫu dễ duy trì là:

- **Private writable state**: `signal<State>` hoặc `BehaviorSubject<State>` theo hợp đồng consumer.
- **Public read-only API**: `Signal<State>`/`computed` hoặc `Observable<State>`/selectors; không để component tùy ý phát `next` hay gọi `set`.
- **Command rõ nghĩa**: `search`, `refresh`, `add`, `clear`; dùng `Subject` hoặc action khi cần xử lý từng event.
- **Ranh giới bất đồng bộ**: RxJS `switchMap`/`exhaustMap`/`concatMap`, Angular HTTP/Resources hoặc NgRx Effects, với cách hủy và xử lý lỗi đã xác định.
- **Owner xác định**: component, wizard/feature hay root; có reset theo session và cleanup khi owner destroy.
- **Kiểm thử contract**: state khởi tạo, người nghe muộn, equality, race, hủy HTTP, error/retry và lifetime.

Nếu dự án cần cả Observable và Signal, **giữ một nguồn sự thật duy nhất** rồi tạo adapter chỉ đọc. Lúc chuyển đổi phải kiểm tra scheduling của `toSignal`/`toObservable`, không giả định các lần `set` tương đương một chuỗi event `next`.

## Tài liệu tham khảo

- [Angular — Signals](https://angular.dev/guide/signals): `signal`, `computed`, equality, immutable state và effect.
- [Angular — RxJS interop](https://angular.dev/ecosystem/rxjs-interop): `toSignal`, `toObservable`, `requireSync` và vòng đời subscription.
- [Angular — Dependency injection](https://angular.dev/guide/di): phạm vi service và injection context.
- [Angular — Hierarchical dependency injection](https://angular.dev/guide/di/hierarchical-dependency-injection): component provider, environment injector, root.
- [Angular — HTTP requests](https://angular.dev/guide/http/making-requests): HTTP Observable cold, unsubscribe và yêu cầu bất đồng bộ.
- [Angular — HTTP testing](https://angular.dev/guide/http/testing): `HttpTestingController`, `expectOne`, `cancelled`, `verify`.
- [Angular — AsyncPipe](https://angular.dev/api/common/AsyncPipe): subscription trong template.
- [Angular — takeUntilDestroyed](https://angular.dev/api/core/rxjs-interop/takeUntilDestroyed): dừng subscription theo owner.
- [RxJS — BehaviorSubject](https://rxjs.dev/api/index/class/BehaviorSubject): seed, giá trị hiện tại và phát lại khi subscribe.
- [RxJS — Subject](https://rxjs.dev/guide/subject): phân biệt multicast event với state.
- [RxJS — distinctUntilChanged](https://rxjs.dev/api/operators/distinctUntilChanged): lọc các phát trùng của Observable.
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap): hủy tác vụ cũ khi sự kiện mới đến.
- [RxJS — Marble testing](https://rxjs.dev/guide/testing/marble-testing): kiểm thử sự kiện, lịch phát và subscription.
- [NgRx — Store](https://ngrx.io/guide/store): action, reducer, selector, state dùng chung.
- [NgRx — Effects](https://ngrx.io/guide/effects): phối hợp HTTP, action và xử lý lỗi.





