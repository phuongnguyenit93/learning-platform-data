# Tránh dùng Subject cho giá trị có thể dẫn xuất trực tiếp

## Mục tiêu học tập

Trong **ANGULAR_REACTIVE_PROGRAMMING**, việc tổ chức trạng thái và luồng sự kiện bằng **Signals, RxJS và NgRx** quan trọng hơn việc chọn một API có thể “phát giá trị”. `Subject` của RxJS rất tiện để chủ động phát sự kiện bằng `next()`, nhưng nếu biến nó thành nơi lưu mọi giá trị trung gian, ứng dụng sẽ có nhiều bản sao trạng thái phải đồng bộ thủ công. Điều đó dễ gây dữ liệu lỗi thời, vòng lặp cập nhật, đăng ký thừa và kiểm thử khó hiểu.

Bài học thuộc chương **Subject và multicast**, tập trung vào nguyên tắc:

> **Nếu một giá trị có thể tính được từ các nguồn đã có, hãy mô tả phép tính từ những nguồn đó. Không tạo một `Subject` khác chỉ để giữ bản sao của kết quả.**

Sau bài này, bạn có thể:

1. Phân biệt **trạng thái gốc**, **giá trị dẫn xuất** và **sự kiện**.
2. Nhận ra dấu hiệu lạm dụng `Subject` hoặc `BehaviorSubject` để lưu một giá trị có thể tính trực tiếp.
3. Thay một luồng `subject.next(derivedValue)` bằng `map`, `combineLatest`, `withLatestFrom`, Angular `computed` hoặc NgRx selector.
4. Chỉ ra trường hợp `Subject` có vai trò chính đáng, như cầu nối cho thao tác “Tải lại” có tính chất sự kiện.
5. Kiểm thử các chuyển đổi trạng thái và việc hủy HTTP mà không phải tự đồng bộ nhiều bản sao dữ liệu.

## 1. Phân biệt dữ liệu gốc, dữ liệu dẫn xuất và sự kiện

Xét trang quản lý sản phẩm. Ứng dụng có:

- Danh sách sản phẩm tải từ HTTP: `products`.
- Từ khóa tìm kiếm do người dùng nhập: `keyword`.
- Danh mục đang chọn: `category`.
- Danh sách sản phẩm hiển thị: `visibleProducts`.
- Số lượng sản phẩm đang hiển thị: `visibleCount`.
- Sự kiện bấm nút **Tải lại**.

Có thể mô hình hóa:

```text
products        ─────┐
keyword         ─────┼──> visibleProducts = filter(products, keyword, category)
category        ─────┘                     │
                                         └──> visibleCount = visibleProducts.length

click "Tải lại" ──> yêu cầu tải mới ──> products
```

`products`, `keyword` và `category` là những **nguồn sự thật** trong phạm vi ví dụ. `visibleProducts` và `visibleCount` là **dữ liệu dẫn xuất** vì luôn có thể tính lại từ nguồn. Click **Tải lại** là một **sự kiện**: nó thông báo một hành động đã xảy ra, nhưng bản thân nó không phải danh sách sản phẩm hay trạng thái hiện tại.

Đặt công thức rõ ràng:

```text
visibleProducts = f(products, keyword, category)
visibleCount    = visibleProducts.length
```

Nếu đã biết đủ đối số của `f`, không cần lưu riêng `visibleProducts` dưới dạng trạng thái có thể ghi. Lưu riêng thêm một bản sao buộc mọi nơi sửa `products`, `keyword` hoặc `category` đều phải nhớ cập nhật bản sao đó.

### 1.1. Bảng nhận diện nhanh

| Loại | Ví dụ | Có cần quyền chủ động ghi? | Công cụ thường phù hợp |
| --- | --- | --- | --- |
| Trạng thái gốc cục bộ | Từ khóa hiện tại, lựa chọn tab | Có; cập nhật do thao tác người dùng hoặc logic sở hữu dữ liệu | `signal`, `FormControl`, đôi khi `BehaviorSubject` |
| Trạng thái gốc chia sẻ | Giỏ hàng, quyền truy cập, danh sách ID yêu thích toàn ứng dụng | Có; cập nhật qua quy tắc sở hữu rõ ràng | NgRx Store/Signal Store hoặc service quản lý trạng thái |
| Dữ liệu dẫn xuất | Sản phẩm đã lọc, tổng giá, cờ `isEmpty`, nhãn nút | **Không cần ghi riêng** | `computed`, `map`, `combineLatest`, NgRx selector |
| Sự kiện | Click “Tải lại”, đóng hộp thoại, gửi yêu cầu | Phát khi hành động xảy ra; không cần “giá trị hiện tại” | Template event, `Subject<void>`, `fromEvent` hoặc action |
| Kết quả bất đồng bộ | HTTP trả dữ liệu hoặc lỗi | Được tạo từ request, không tự “next” theo ý muốn | `HttpClient` kết hợp các toán tử RxJS, trạng thái load được ánh xạ từ kết quả |

**Dấu hiệu thiết kế cần xem lại:** một thuộc tính chỉ được gán bằng công thức từ hai hoặc nhiều thuộc tính khác, nhưng vẫn có `set()` hoặc `next()` riêng trong nhiều handler. Rất có thể nó nên là dữ liệu dẫn xuất.

## 2. `Subject` giải quyết bài toán gì?

`Subject<T>` vừa là **Observable** để nhiều subscriber lắng nghe, vừa là **Observer** để mã bên ngoài chủ động gọi `next(value)`, `error(error)` hoặc `complete()`.

```ts
import { Subject } from 'rxjs';

const refreshRequested = new Subject<void>();

const first = refreshRequested.subscribe(() => console.log('Đã yêu cầu tải lại'));
const second = refreshRequested.subscribe(() => console.log('Ghi nhận một lần bấm'));

refreshRequested.next();  // Cả hai subscriber đều nhận sự kiện.
first.unsubscribe();
refreshRequested.next();  // Chỉ subscriber thứ hai nhận.

second.unsubscribe();
```

Ở đây `Subject<void>` phù hợp: ta muốn thông báo **một sự kiện vừa xảy ra**; không cần ghi nhớ “giá trị hiện tại của lượt click”. `Subject` không phát lại các giá trị cũ cho subscriber mới và không tự có giá trị ban đầu.

Các biến thể cũng có mục đích riêng:

| Cơ chế | Hành vi cốt lõi | Có tự tính giá trị từ nguồn khác không? |
| --- | --- | --- |
| `Subject<T>` | Phát cho subscriber hiện tại khi gọi `next` | Không |
| `BehaviorSubject<T>` | Giữ một giá trị hiện tại, phát ngay giá trị đó cho subscriber mới khi còn hoạt động | Không; vẫn phải có nơi cập nhật |
| `ReplaySubject<T>(n)` | Phát lại tối đa `n` giá trị đã ghi cho subscriber đến sau | Không |
| `share()` | Chia sẻ subscription đến **một nguồn Observable có sẵn** giữa nhiều subscriber | Không cần tạo API `next` mới |
| `shareReplay({ bufferSize: 1, refCount: true })` | Chia sẻ nguồn và lưu giá trị đã phát gần nhất cho subscriber đến sau theo cấu hình | Không cần cập nhật bằng tay |

**Multicast** là việc nhiều subscriber cùng quan sát một luồng nguồn. Nó khác việc tạo thêm một trạng thái có thể ghi. Ví dụ, `share()` giải quyết vấn đề các subscriber dùng chung một subscription nguồn; nó không yêu cầu sao chép dữ liệu vào `Subject` và gọi `next()` trong một subscription phụ.

### 2.1. Vì sao thêm `Subject` “cho tiện” lại gây hại?

Giả sử cửa hàng giữ `products$` và `keyword$`, nhưng tự đẩy danh sách lọc vào `visibleProductsSubject`:

```ts
import { BehaviorSubject, Subject } from 'rxjs';

interface Product {
  id: string;
  name: string;
  category: string;
  price: number;
}

const products$ = new BehaviorSubject<readonly Product[]>([
  { id: 'p1', name: 'Angular cơ bản', category: 'course', price: 500 },
  { id: 'p2', name: 'RxJS nâng cao', category: 'course', price: 700 }
]);

const keyword$ = new BehaviorSubject('');
const visibleProductsSubject = new Subject<readonly Product[]>();

// Sai thiết kế: tự đồng bộ dữ liệu dẫn xuất bằng hai subscription riêng.
products$.subscribe(products => {
  visibleProductsSubject.next(
    products.filter(p => p.name.includes(keyword$.value))
  );
});

keyword$.subscribe(keyword => {
  visibleProductsSubject.next(
    products$.value.filter(p => p.name.includes(keyword))
  );
});
```

Những vấn đề cụ thể:

1. **Bỏ lỡ giá trị đầu.** Hai `BehaviorSubject` phát đồng bộ ngay khi subscribe, nhưng nếu người dùng đăng ký `visibleProductsSubject` sau đó, `Subject` không phát lại danh sách đã được tính.
2. **Cập nhật phân tán.** Mỗi khi thêm bộ lọc `category` hoặc cách sắp xếp, phải sửa tất cả handler cập nhật bản sao.
3. **Có thể phát trùng hoặc sai thời điểm.** Hai nguồn thay đổi gần nhau có thể tạo nhiều bản tính trung gian, không có một công thức duy nhất bảo đảm cách kết hợp.
4. **Dễ rò rỉ subscription.** Các `subscribe` trung gian phải có vòng đời, xử lý lỗi và quy tắc kết thúc riêng.
5. **Không có lợi ích từ multicast tự thân.** Dù `visibleProductsSubject` có nhiều subscriber, kiến trúc vẫn phải đẩy kết quả bằng tay; một Observable dẫn xuất cũng có thể được chia sẻ.

Nếu thay bằng `BehaviorSubject` cho `visibleProductsSubject`, người đăng ký mới có thể nhận giá trị gần nhất, nhưng **nó vẫn chỉ là bản sao cần đồng bộ**. Lưu lại giá trị cuối không giải quyết sự phụ thuộc sai giữa các nguồn.

## 3. Cách đúng với RxJS: dẫn xuất bằng `map` và `combineLatest`

### 3.1. Một nguồn là đủ: `map`

Nếu `visibleCount` chỉ phụ thuộc danh sách sản phẩm đang hiển thị, đừng tạo một `Subject<number>` rồi cập nhật bằng tay:

```ts
import { map, distinctUntilChanged } from 'rxjs';

// visibleProducts$ là Observable<readonly Product[]> đã có sẵn.
const visibleCount$ = visibleProducts$.pipe(
  map(products => products.length),
  distinctUntilChanged()
);
```

Mỗi lần `visibleProducts$` phát, số lượng được tính theo **giá trị cùng thời điểm**. `distinctUntilChanged` là tùy chọn để không phát số lượng lặp liên tiếp.

Với trạng thái boolean, công thức cũng đơn giản:

```ts
const isEmpty$ = visibleProducts$.pipe(
  map(products => products.length === 0),
  distinctUntilChanged()
);
```

Không cần `emptySubject.next(...)` hay `countSubject.next(...)` trong từng lần tải dữ liệu.

### 3.2. Nhiều nguồn cùng quyết định kết quả: `combineLatest`

`combineLatest` lấy **giá trị mới nhất** của từng Observable và phát lại khi bất kỳ nguồn nào thay đổi, nhưng phải đợi **mỗi nguồn đã phát ít nhất một lần**.

```ts
import { BehaviorSubject, combineLatest, map, distinctUntilChanged } from 'rxjs';

const products$ = new BehaviorSubject<readonly Product[]>([
  { id: 'p1', name: 'Angular cơ bản', category: 'course', price: 500 },
  { id: 'p2', name: 'RxJS nâng cao', category: 'course', price: 700 },
  { id: 'p3', name: 'Angular nâng cao', category: 'course', price: 900 }
]);

const keyword$ = new BehaviorSubject('');
const category$ = new BehaviorSubject('all');

const visibleProducts$ = combineLatest([
  products$,
  keyword$,
  category$
]).pipe(
  map(([products, rawKeyword, category]) => {
    const keyword = rawKeyword.trim().toLocaleLowerCase('vi');

    return products.filter(product =>
      product.name.toLocaleLowerCase('vi').includes(keyword) &&
      (category === 'all' || product.category === category)
    );
  })
);

// Có một pipeline tính kết quả; không có visibleProductsSubject.
const subscription = visibleProducts$.subscribe(items => {
  console.log(items.map(item => item.name));
});

keyword$.next('angular'); // Chỉ còn các sản phẩm có tên "Angular".
category$.next('course'); // Tính lại bằng category mới nhất.
subscription.unsubscribe();
```

Trong ví dụ, `products$`, `keyword$` và `category$` đóng vai trò **nguồn**. `visibleProducts$` đóng vai trò **công thức**. Việc dùng `BehaviorSubject` cho nguồn chỉ nhằm giúp ví dụ tự chạy và có giá trị ban đầu; trong ứng dụng Angular, nguồn từ khóa thường là `FormControl.valueChanges` hoặc `signal`, còn danh sách sản phẩm có thể do HTTP/service/store sở hữu.

### 3.3. Tránh đợi mãi giá trị đầu

`FormControl.valueChanges` không tự phát giá trị đang có cho subscriber mới. Nếu kết hợp nó với dữ liệu HTTP, hãy cấp giá trị đầu khi nghiệp vụ yêu cầu:

```ts
import { combineLatest, map, startWith, distinctUntilChanged } from 'rxjs';

const term$ = keywordControl.valueChanges.pipe(
  startWith(keywordControl.value),
  map(value => value.trim().toLocaleLowerCase('vi')),
  distinctUntilChanged()
);

const category$ = route.queryParamMap.pipe(
  map(params => params.get('category') ?? 'all'),
  distinctUntilChanged()
);

const filtered$ = combineLatest([products$, term$, category$]).pipe(
  map(([products, term, category]) =>
    products.filter(item =>
      item.name.toLocaleLowerCase('vi').includes(term) &&
      (category === 'all' || item.category === category)
    )
  )
);
```

Ở đây, `keywordControl` được giả định là `FormControl<string>` không nullable, `route` là `ActivatedRoute` và `products$` là luồng danh sách do service cung cấp. Nếu `products$` là HTTP cold Observable, `filtered$` chỉ phát sau khi HTTP đã trả dữ liệu; cần mô hình hóa riêng `loading` và `error` nếu giao diện yêu cầu.

**Phân biệt `combineLatest` với `withLatestFrom`:** `combineLatest` tính lại khi **bất kỳ** bộ phận nào đổi. `withLatestFrom` chỉ phát khi **nguồn chính** phát và lấy kèm giá trị mới nhất của nguồn phụ. Ví dụ, với nút “Xuất CSV”, một luồng click có thể dùng `withLatestFrom(visibleProducts$)` để xuất danh sách đang hiển thị tại thời điểm bấm; danh sách đổi một mình không nên tự kích hoạt xuất CSV.

```ts
import { withLatestFrom, map } from 'rxjs';

// exportClick$: Observable<MouseEvent> hoặc Observable<void>
const exportPayload$ = exportClick$.pipe(
  withLatestFrom(visibleProducts$),
  map(([, products]) => products)
);
```

Điều này cũng **không** đòi thêm một `Subject` để giữ “danh sách chuẩn bị xuất”. Lưu ý `withLatestFrom` vẫn cần nguồn phụ phát ít nhất một lần trước khi có dữ liệu kết hợp.

## 4. Cách đúng với Angular Signals: `signal` cho nguồn, `computed` cho dẫn xuất

Signals đặc biệt phù hợp với trạng thái cần đọc đồng bộ trong template Angular. `signal()` biểu diễn giá trị hiện tại có thể thay đổi; `computed()` biểu diễn một phép tính từ những Signal mà nó đọc.

```ts
import { computed, signal } from '@angular/core';

interface CartLine {
  id: string;
  quantity: number;
  unitPrice: number;
}

const lines = signal<readonly CartLine[]>([
  { id: 'a', quantity: 2, unitPrice: 100 },
  { id: 'b', quantity: 1, unitPrice: 80 }
]);

const total = computed(() =>
  lines().reduce((sum, line) => sum + line.quantity * line.unitPrice, 0)
);

const hasItems = computed(() => lines().length > 0);

console.log(total());    // 280
console.log(hasItems()); // true

lines.set([{ id: 'b', quantity: 3, unitPrice: 80 }]);
console.log(total());    // 240
```

Không cần tạo `totalSubject`, không cần `lines.subscribe(... totalSubject.next(...))`, cũng không cần `effect(() => total.set(...))` để chép dữ liệu. `computed` tự theo dõi những Signal được đọc, tính toán lại khi phụ thuộc thay đổi và kết quả được đọc; Angular ghi nhớ kết quả giữa các lần đọc khi phụ thuộc không đổi.

**Hãy cập nhật dữ liệu gốc theo cách bất biến.** Nếu chỉ sửa trực tiếp một phần tử bên trong mảng Signal mà không tạo giá trị mới, việc nhận biết thay đổi có thể không diễn ra như mong đợi:

```ts
// Không nên: sửa trực tiếp mảng hiện có trong Signal.
lines()[0].quantity = 5;

// Nên: tạo đối tượng/mảng mới để thể hiện chuyển đổi trạng thái.
lines.update(current =>
  current.map(line =>
    line.id === 'b' ? { ...line, quantity: 4 } : line
  )
);
```

### 4.1. Ví dụ Angular đầy đủ: HTTP là nguồn, bộ lọc là nguồn, view là dẫn xuất

Giả định backend có `GET /api/products` trả danh sách sản phẩm. Giao diện cho phép tìm theo tên, chọn danh mục và sắp xếp. Danh sách hiển thị **không** có `Subject` hay Signal được gán bằng tay: nó là một `computed`.

Ví dụ dùng Angular 17+ (standalone component, control flow `@if`/`@for`), `HttpClient` và RxJS interop `toSignal`. Ứng dụng cần cấu hình `provideHttpClient()` ở bootstrap. API và sản phẩm là dữ liệu minh họa.

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of } from 'rxjs';

interface Product {
  id: string;
  name: string;
  category: string;
  price: number;
}

type LoadState =
  | { kind: 'loading'; products: readonly Product[]; message: null }
  | { kind: 'ready'; products: readonly Product[]; message: null }
  | { kind: 'error'; products: readonly Product[]; message: string };

@Component({
  selector: 'app-product-catalog',
  standalone: true,
  template: `
    <label>
      Từ khóa
      <input #searchInput
             (input)="keyword.set(searchInput.value)"
             placeholder="Nhập tên sản phẩm" />
    </label>

    <label>
      Danh mục
      <select #categoryInput
              (change)="category.set(categoryInput.value)">
        <option value="all">Tất cả</option>
        <option value="course">Khóa học</option>
        <option value="book">Sách</option>
      </select>
    </label>

    <label>
      Sắp xếp
      <select #sortInput
              (change)="sortBy.set(sortInput.value === 'price' ? 'price' : 'name')">
        <option value="name">Theo tên</option>
        <option value="price">Theo giá</option>
      </select>
    </label>

    @if (load().kind === 'loading') {
      <p>Đang tải sản phẩm...</p>
    }
    @if (load().kind === 'error') {
      <p role="alert">{{ load().message }}</p>
    }
    @if (load().kind === 'ready') {
      <p>Đang hiển thị {{ visibleCount() }} sản phẩm.</p>
      <ul>
        @for (product of visibleProducts(); track product.id) {
          <li>{{ product.name }} — {{ product.price }}</li>
        } @empty {
          <li>Không có sản phẩm phù hợp.</li>
        }
      </ul>
    }
  `
})
export class ProductCatalogComponent {
  private readonly http = inject(HttpClient);

  // Những giá trị gốc do giao diện sở hữu.
  readonly keyword = signal('');
  readonly category = signal('all');
  readonly sortBy = signal<'name' | 'price'>('name');

  // HTTP là nguồn dữ liệu bất đồng bộ; không tự tạo productsSubject.
  readonly load = toSignal(
    this.http.get<readonly Product[]>('/api/products').pipe(
      map((products): LoadState => ({
        kind: 'ready',
        products,
        message: null
      })),
      catchError(() => of<LoadState>({
        kind: 'error',
        products: [],
        message: 'Không thể tải sản phẩm.'
      }))
    ),
    {
      initialValue: {
        kind: 'loading',
        products: [],
        message: null
      } as LoadState
    }
  );

  // Kết quả luôn được tính từ đúng các nguồn đang có.
  readonly visibleProducts = computed(() => {
    const state = this.load();
    const term = this.keyword().trim().toLocaleLowerCase('vi');
    const category = this.category();
    const sortBy = this.sortBy();

    if (state.kind !== 'ready') {
      return [] as Product[];
    }

    const filtered = state.products.filter(product =>
      product.name.toLocaleLowerCase('vi').includes(term) &&
      (category === 'all' || product.category === category)
    );

    return [...filtered].sort((a, b) =>
      sortBy === 'price'
        ? a.price - b.price
        : a.name.localeCompare(b.name, 'vi')
    );
  });

  // Dẫn xuất tiếp từ kết quả đã lọc.
  readonly visibleCount = computed(() => this.visibleProducts().length);
}
```

**Phân tích:** có bốn nguồn dữ liệu độc lập về trách nhiệm: phản hồi HTTP, từ khóa, danh mục và lựa chọn sắp xếp. `visibleProducts` phụ thuộc trực tiếp bốn nguồn đó; `visibleCount` phụ thuộc `visibleProducts`. Không handler nào phải gọi `visibleProductsSubject.next(...)` sau khi đổi một bộ lọc.

`toSignal` được tạo trong injection context của component nên đăng ký HTTP và dọn subscription theo vòng đời component. HTTP thông thường phát phản hồi rồi hoàn tất, nhưng việc bao bọc kết quả thành `LoadState` giúp template phân biệt `loading / ready / error` mà không cần ba Subject riêng.

**Giới hạn ví dụ:** danh sách được tải một lần rồi lọc ở client. Nếu tập dữ liệu rất lớn, backend mới là nơi lọc/sắp xếp hoặc phân trang, ta phải xem từ khóa/bộ lọc là **tham số của request**. Công thức dẫn xuất vẫn đúng ở tầng trình bày; phần HTTP được điều phối bằng `switchMap` (xem mục 6).

### 4.2. Tại sao không dùng `effect` để đồng bộ hai Signal?

Mẫu dễ gặp:

```ts
const products = signal<readonly Product[]>([]);
const keyword = signal('');
const visibleProducts = signal<readonly Product[]>([]);

// Không nên: bản sao thứ hai chỉ được cập nhật nhờ một side effect.
effect(() => {
  const term = keyword().toLowerCase();
  visibleProducts.set(
    products().filter(p => p.name.toLowerCase().includes(term))
  );
});
```

Cách này biến một phép tính thành **tác dụng phụ có quyền ghi**, gây thêm trạng thái phải kiểm soát. Thay bằng:

```ts
const visibleProducts = computed(() => {
  const term = keyword().toLowerCase();
  return products().filter(p => p.name.toLowerCase().includes(term));
});
```

`effect` hữu ích cho việc đồng bộ với hệ thống không phản ứng như API analytics, nhưng không nên dùng nó chỉ để truyền giá trị từ nguồn này sang một trạng thái dẫn xuất khác.

## 5. Cách đúng với NgRx: selector là công thức, reducer giữ trạng thái gốc

NgRx Store giải quyết bài toán trạng thái chia sẻ ở phạm vi rộng. Nếu store có `products`, `filter` và `sortOrder`, một selector có thể dẫn xuất danh sách hiển thị.

```ts
import { createSelector } from '@ngrx/store';

// Giả định các selector gốc đã được khai báo ở feature tương ứng:
// selectAllProducts, selectCurrentKeyword, selectSelectedCategory.

export const selectVisibleProducts = createSelector(
  selectAllProducts,
  selectCurrentKeyword,
  selectSelectedCategory,
  (products, rawKeyword, category) => {
    const keyword = rawKeyword.trim().toLocaleLowerCase('vi');
    return products.filter(product =>
      product.name.toLocaleLowerCase('vi').includes(keyword) &&
      (category === 'all' || product.category === category)
    );
  }
);

export const selectVisibleCount = createSelector(
  selectVisibleProducts,
  products => products.length
);
```

Với NgRx, **action** diễn tả sự kiện (ví dụ `keywordChanged`), **reducer** cập nhật trạng thái gốc, **selector** tính giá trị đọc, còn **Effect** xử lý side effect bất đồng bộ như HTTP. Không cần một service riêng nhận `store.select(...)` rồi gọi `next()` vào `visibleProductsSubject` để các component sử dụng.

Selector được memoize theo các đầu vào của nó; vì vậy reducer cần giữ tính bất biến. Nếu sửa trực tiếp mảng trong store, tham chiếu có thể không thay đổi và selector không tính lại như mong đợi.

Trong ứng dụng dùng **NgRx Signal Store**, nguyên tắc tương tự: giữ state gốc trong store và dùng giá trị dẫn xuất bằng `computed`/computed state; không tạo Subject chỉ để phản chiếu selector sang một biến khác.

## 6. Trường hợp bất đồng bộ: dẫn xuất tham số, dùng `switchMap` cho HTTP

Có một khác biệt quan trọng:

- **Lọc ở client:** server đã trả toàn bộ danh sách; `computed` hoặc `map` tính kết quả từ dữ liệu hiện có.
- **Lọc ở server:** mỗi lần đổi bộ lọc cần yêu cầu HTTP mới. Kết quả không thể tự suy ra từ danh sách cũ vì dữ liệu còn nằm ở server.

Dù phải gọi HTTP, ta vẫn **không cần Subject cho kết quả dẫn xuất**. Có thể dùng Signal từ khóa làm nguồn và chuyển sang Observable để điều phối request:

```ts
import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type SearchState =
  | { kind: 'loading'; items: readonly Course[] }
  | { kind: 'loaded'; items: readonly Course[] }
  | { kind: 'error'; items: readonly Course[] };

@Component({
  standalone: true,
  selector: 'app-course-search',
  template: `
    <input #termInput (input)="term.set(termInput.value)" />
    @if (state().kind === 'loading') { <p>Đang tải...</p> }
    @if (state().kind === 'error') { <p>Lỗi tải khóa học.</p> }
    @if (state().kind === 'loaded') {
      <ul>
        @for (course of state().items; track course.id) {
          <li>{{ course.title }}</li>
        }
      </ul>
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly term = signal('');

  readonly state = toSignal(
    toObservable(this.term).pipe(
      map(value => value.trim()),
      switchMap(term =>
        this.http.get<readonly Course[]>('/api/courses', {
          params: { q: term }
        }).pipe(
          map((items): SearchState => ({ kind: 'loaded', items })),
          startWith({ kind: 'loading', items: [] } as SearchState),
          catchError(() =>
            of<SearchState>({ kind: 'error', items: [] })
          )
        )
      )
    ),
    { initialValue: { kind: 'loading', items: [] } as SearchState }
  );
}
```

Mỗi lần giá trị `term` mới **được luồng `toObservable` phát ra**, `switchMap` hủy đăng ký HTTP trước và chỉ nhận kết quả từ request đang được quan tâm. Vì `toObservable` phản ánh Signal sau quá trình ổn định của Angular, không nên kỳ vọng mọi thay đổi Signal đồng bộ liên tiếp đều thành một lần phát Observable riêng. Nếu cần giảm tần suất request khi gõ, thêm `debounceTime(300)` và `distinctUntilChanged()` giữa `map` và `switchMap`.

**Đặt `catchError` bên trong `switchMap`** để một lần HTTP lỗi biến thành trạng thái lỗi và luồng từ khóa vẫn nhận được lần nhập tiếp theo. `startWith` biến đổi trạng thái thành loading cho mỗi request. `toSignal` quản lý đăng ký theo vòng đời component, không phải tự tạo một `searchResultSubject` rồi gọi `next()` trong `subscribe`.

Việc hủy một HTTP Observable phía trình duyệt không bảo đảm máy chủ hoàn tác việc ghi đã bắt đầu. Với lệnh ghi cần thực hiện đầy đủ hoặc tuần tự, chọn chính sách như `concatMap` hoặc cơ chế nghiệp vụ phù hợp thay cho việc mặc định hủy bằng `switchMap`.

## 7. Khi nào `Subject` thực sự có ích?

Nguyên tắc “không dùng Subject cho dẫn xuất” không đồng nghĩa “cấm dùng Subject”. Nó có chỗ đứng khi cần **cầu nối từ thao tác chủ động sang luồng RxJS** hoặc khi xây dựng một nguồn có chủ sở hữu rõ ràng.

### 7.1. Tín hiệu “Tải lại” là một sự kiện chính đáng

Một người dùng có thể muốn tải lại cùng danh sách mà không đổi từ khóa. Bản thân việc click không dẫn xuất được từ từ khóa hay danh mục:

```ts
import {
  Subject,
  startWith,
  switchMap,
  catchError,
  map,
  of,
  shareReplay
} from 'rxjs';

type ReloadState =
  | { kind: 'loading'; items: readonly Product[] }
  | { kind: 'loaded'; items: readonly Product[] }
  | { kind: 'error'; items: readonly Product[] };

class ProductFacade {
  private readonly refreshRequested = new Subject<void>();

  constructor(private readonly http: HttpClient) {}

  readonly state$ = this.refreshRequested.pipe(
    startWith(undefined), // Tải lần đầu khi có subscription.
    switchMap(() =>
      this.http.get<readonly Product[]>('/api/products').pipe(
        map((items): ReloadState => ({ kind: 'loaded', items })),
        startWith({ kind: 'loading', items: [] } as ReloadState),
        catchError(() =>
          of<ReloadState>({ kind: 'error', items: [] })
        )
      )
    ),
    shareReplay({ bufferSize: 1, refCount: true })
  );

  refresh(): void {
    this.refreshRequested.next();
  }
}
```

`refreshRequested` là một **lệnh/sự kiện**. `state$` là dữ liệu được tính từ lệnh và HTTP, nên vẫn là Observable dẫn xuất; không cần `stateSubject.next(result)`. Với `shareReplay`, những subscriber cùng quan sát một vòng đời subscription có thể chia sẻ request và kết quả cuối; nó cần được cấu hình dựa trên chính sách cache và thời gian sống mong muốn.

**Chi tiết vòng đời:** `Subject` không tự lưu sự kiện “Tải lại” cho subscriber đến sau. Nếu `refresh()` được gọi trước khi `state$` có subscription, sự kiện đó sẽ không được ghi nhớ. `startWith(undefined)` bảo đảm có lần tải đầu khi subscription bắt đầu, không phải cơ chế ghi nhớ các click đã qua. Trong ứng dụng thật, có thể dùng trực tiếp template event `(click)` hoặc `fromEvent` thay cho một `Subject` khi thuận tiện hơn.

### 7.2. `BehaviorSubject` có thể giữ trạng thái gốc do service sở hữu

Trong một ứng dụng RxJS không dùng Signal/NgRx cho một trạng thái cụ thể, `BehaviorSubject` có thể làm nguồn sự thật. Ví dụ service quản lý giỏ hàng:

```ts
import { BehaviorSubject, map, distinctUntilChanged } from 'rxjs';

interface CartLine {
  productId: string;
  quantity: number;
  unitPrice: number;
}

class CartStore {
  private readonly linesSubject =
    new BehaviorSubject<readonly CartLine[]>([]);

  readonly lines$ = this.linesSubject.asObservable();

  // Chỉ dẫn xuất, không có totalSubject.
  readonly total$ = this.lines$.pipe(
    map(lines => lines.reduce(
      (sum, line) => sum + line.quantity * line.unitPrice,
      0
    )),
    distinctUntilChanged()
  );

  add(line: CartLine): void {
    this.linesSubject.next([...this.linesSubject.value, line]);
  }
}
```

Ở đây có **một nguồn có quyền ghi**: `linesSubject`. `total$` có thể tính chính xác từ `lines$` nên chỉ là pipeline `map`. Trong ứng dụng thực tế, `add()` cần xử lý nếu sản phẩm đã có trong giỏ và các ràng buộc nghiệp vụ khác; ví dụ tập trung vào phân biệt gốc và dẫn xuất.

Nếu nhiều màn hình cùng quản lý giỏ hàng, NgRx Store hoặc Signal Store có thể thích hợp hơn. Dù chọn công nghệ nào, **nguồn ghi phải có chủ sở hữu**, còn số lượng, tổng tiền, cờ giảm giá và các nhãn UI nên được tính từ state đó.

### 7.3. Lựa chọn công cụ theo câu hỏi

| Câu hỏi | Lựa chọn nên thử trước |
| --- | --- |
| Giá trị hiện tại đã có trong Signal, cần tính giá trị mới? | `computed` |
| Có một Observable, cần đổi cấu trúc/kiểu giá trị? | `map` |
| Có nhiều Observable, kết quả phải đổi khi bất kỳ đầu vào nào đổi? | `combineLatest` |
| Chỉ khi nút được bấm mới dùng bộ lọc hiện tại? | Nguồn click kết hợp `withLatestFrom` |
| Có nhiều subscriber tới một nguồn cold tốn kém? | `share` hoặc `shareReplay` sau khi xác định vòng đời/cache |
| Trạng thái được lưu chung trong NgRx? | Selector hoặc computed state |
| Có một sự kiện bên ngoài phải chủ động đẩy vào RxJS? | `Subject`, `fromEvent` hoặc cơ chế event binding |
| Cần giữ giá trị gốc hiện tại trong một service RxJS? | Có thể dùng `BehaviorSubject`, chỉ lộ `asObservable()` cho bên đọc |
| Bộ lọc mới phải gọi HTTP server và bỏ kết quả lỗi thời? | Nguồn bộ lọc + `switchMap`; biểu diễn `loading/error/loaded` |

## 8. Những bẫy thiết kế và cách nhận biết

### 8.1. Gọi `next` cho cùng giá trị ở nhiều nơi

```ts
// Dấu hiệu rủi ro:
onKeywordChange(term: string) {
  keywordSubject.next(term);
  visibleProductsSubject.next(filter(currentProducts, term));
}

onProductsLoaded(items: Product[]) {
  productsSubject.next(items);
  visibleProductsSubject.next(filter(items, currentKeyword));
}
```

Khi thêm category hoặc route param, mọi handler phải cập nhật đúng toàn bộ kết quả dẫn xuất. Nếu một handler bị quên, giao diện hiển thị trạng thái sai dù dữ liệu gốc đúng. Dẫn xuất tập trung bằng `combineLatest`/`computed` giải quyết tận gốc sự phụ thuộc này.

### 8.2. Dùng `tap` để chép vào Subject khác

```ts
// Không nên dùng để tạo trạng thái dẫn xuất thứ hai:
const countSubject = new BehaviorSubject(0);
visibleProducts$.pipe(
  tap(items => countSubject.next(items.length))
).subscribe();

// Nên:
const count$ = visibleProducts$.pipe(
  map(items => items.length),
  distinctUntilChanged()
);
```

`tap` dành cho side effect có chủ đích, như logging hoặc telemetry. Chép kết quả thuần từ Observable sang một state khác làm tăng subscription phải quản lý và có thể tạo vòng cập nhật. Nếu cần kết quả hiển thị trong template Angular, `async` pipe hoặc `toSignal` thường trực tiếp hơn.

### 8.3. Dùng `Subject` để “khắc phục” nhiều HTTP subscription

```ts
// Không nên tạo cầu nối thủ công chỉ để chia sẻ kết quả:
const productsSubject = new Subject<Product[]>();
http.get<Product[]>('/api/products')
  .subscribe(items => productsSubject.next(items));
```

Cách này dễ bỏ lỡ lần phát HTTP nếu subscriber đến sau, mất xử lý lỗi/hoàn tất và khiến subscription HTTP phải dọn riêng. Nếu nhiều subscriber cần chia sẻ **cùng một yêu cầu**, có thể chọn:

```ts
const products$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
```

`shareReplay` giúp chia sẻ và phát lại kết quả theo chính sách cấu hình; không có nghĩa dữ liệu luôn mới. Một cache HTTP cần quy tắc hết hạn, làm mới và xử lý lỗi phù hợp. Với Observable dài hạn như event/timer, hãy kiểm tra kỹ `refCount` và vòng đời để tránh giữ nguồn chạy vô hạn.

### 8.4. Cố giữ mọi giá trị trong một `Subject` toàn cục

Một event bus tổng quát với nhiều chủ đề khiến người đọc khó biết ai phát, ai nhận, chuỗi cập nhật diễn ra theo thứ tự nào. Nếu một giá trị là trạng thái ứng dụng lâu dài, dùng store có cấu trúc sẽ minh bạch hơn. Nếu là một sự kiện cục bộ, giữ nó sát nơi sở hữu và chỉ expose Observable cho nơi cần đọc.

### 8.5. Nghĩ rằng `distinctUntilChanged` sẽ tự sửa mọi trùng lặp

`distinctUntilChanged` mặc định so sánh hai giá trị liên tiếp bằng `===`. Với object hoặc array được tạo mới mỗi lần, hai giá trị chứa cùng nội dung vẫn có thể bị coi là khác. Nó giúp giảm lần phát, nhưng không thay thế việc thiết kế một nguồn sự thật hay phép tính thuần. Với state phức tạp, cân nhắc memoization, selector, so sánh phù hợp và cập nhật bất biến.

### 8.6. Không quản lý vòng đời của subscription trung gian

Một kiến trúc gồm nhiều `subject.next` trong `subscribe` lồng nhau thường kéo theo nhiều subscription cần tự hủy. Trong Angular, ưu tiên `async` pipe, `toSignal` (trong injection context thích hợp) hoặc `takeUntilDestroyed` khi buộc phải subscribe để thực hiện side effect. Một phép dẫn xuất bằng `computed` không đòi thêm subscription RxJS.

## 9. Kiểm thử: thay đổi nguồn thì kết quả tự cập nhật

Tiêu chí kiểm thử quan trọng: **chỉ tác động lên nguồn gốc**, rồi khẳng định dữ liệu dẫn xuất thay đổi đúng. Test không được phải gọi `visibleSubject.next(...)` để giúp hệ thống “theo kịp”.

### 9.1. Kiểm thử `computed` với Angular Signals

```ts
import { computed, signal } from '@angular/core';

describe('derived products', () => {
  it('lọc lại khi từ khóa hoặc nguồn sản phẩm thay đổi', () => {
    const products = signal<readonly Product[]>([
      { id: 'a', name: 'Angular', category: 'course', price: 300 },
      { id: 'r', name: 'RxJS', category: 'course', price: 200 }
    ]);
    const keyword = signal('');

    const visible = computed(() => {
      const term = keyword().trim().toLowerCase();
      return products().filter(item =>
        item.name.toLowerCase().includes(term)
      );
    });

    expect(visible().map(item => item.id)).toEqual(['a', 'r']);

    keyword.set('angular');
    expect(visible().map(item => item.id)).toEqual(['a']);

    products.set([
      ...products(),
      { id: 'a2', name: 'Angular Signals', category: 'course', price: 400 }
    ]);
    expect(visible().map(item => item.id)).toEqual(['a', 'a2']);
  });
});
```

Test không sử dụng `effect` để set giá trị dẫn xuất. Hai thao tác `keyword.set` và `products.set` là đủ để làm kết quả thay đổi.

### 9.2. Kiểm thử `combineLatest` với nguồn có giá trị ban đầu

```ts
import { BehaviorSubject, combineLatest, map } from 'rxjs';

describe('derived RxJS state', () => {
  it('dùng giá trị mới nhất của các nguồn mà không cần Subject trung gian', () => {
    const products$ = new BehaviorSubject<readonly Product[]>([
      { id: 'a', name: 'Angular', category: 'course', price: 300 },
      { id: 'r', name: 'RxJS', category: 'course', price: 200 }
    ]);
    const keyword$ = new BehaviorSubject('');
    const emissions: string[][] = [];

    const visible$ = combineLatest([products$, keyword$]).pipe(
      map(([products, keyword]) =>
        products.filter(p =>
          p.name.toLowerCase().includes(keyword.toLowerCase())
        )
      )
    );

    const sub = visible$.subscribe(items =>
      emissions.push(items.map(p => p.id))
    );

    keyword$.next('angular');
    products$.next([
      { id: 'a', name: 'Angular', category: 'course', price: 300 },
      { id: 'a2', name: 'Angular Signals', category: 'course', price: 400 }
    ]);

    expect(emissions).toEqual([
      ['a', 'r'], // Giá trị ban đầu của hai nguồn.
      ['a'],      // Chỉ keyword thay đổi.
      ['a', 'a2']  // Chỉ products thay đổi.
    ]);

    sub.unsubscribe();
  });
});
```

Nếu thay `visible$` bằng một Subject cập nhật ở hai callback khác nhau, rất dễ có lỗi quên phát lại trong một nhánh. Test này giúp xác nhận tính **tự động dẫn xuất từ nguồn**, không xác nhận chi tiết nội bộ của operator.

### 9.3. Ma trận chuyển đổi trạng thái cần kiểm tra trong màn hình Angular

| Tình huống | Đầu vào thay đổi | Kết quả cần khẳng định |
| --- | --- | --- |
| Màn hình tải xong | HTTP chuyển `loading → ready` | Danh sách và số lượng dẫn xuất từ dữ liệu vừa tải |
| Sửa từ khóa | Chỉ Signal hoặc FormControl của từ khóa thay đổi | Danh sách và số lượng đổi cùng nhau, không gọi `next` cho bản sao |
| Đổi category | Chỉ category thay đổi | Các mục hiển thị đúng bộ lọc kết hợp |
| Không có kết quả | Nguồn vẫn hợp lệ, bộ lọc quá chặt | Danh sách rỗng, `count = 0`, UI hiển thị empty state |
| Gọi HTTP theo bộ lọc server | Từ khóa mới phát khi request cũ chưa xong | `switchMap` ngừng quan tâm kết quả cũ, request mới phát trạng thái phù hợp |
| HTTP lỗi | Request trả lỗi | UI có error; luồng sự kiện/bộ lọc vẫn hoạt động về sau |
| Nhiều subscriber cùng xem HTTP | Hai view cùng cần dữ liệu | Không gửi HTTP trùng ngoài chủ ý, nếu có cơ chế chia sẻ nguồn |
| Component bị hủy | Vòng đời Angular kết thúc | Subscription do component sở hữu được dọn, không tiếp tục cập nhật màn hình cũ |

Để kiểm thử HTTP trong Angular, có thể dùng `HttpTestingController` kiểm tra tham số và các yêu cầu đang chờ; khi có debounce/timer, dùng đồng hồ giả hoặc `TestScheduler`. Test hành vi hủy yêu cầu cần phân biệt “đã unsubscribe ở client” với việc máy chủ có thực sự dừng xử lý hay không.

## 10. Bài tập tự thực hành

Một trang quản lý khóa học có:

- Nguồn `courses` nhận từ HTTP, gồm `id`, `title`, `level`, `price`.
- `keyword` và `level` là lựa chọn của người dùng.
- `visibleCourses` là danh sách lọc theo cả hai lựa chọn.
- `visibleCount` và `totalPrice` được tính từ `visibleCourses`.
- Nút **Tải lại** yêu cầu HTTP mới, kể cả khi bộ lọc không đổi.
- Danh sách ID khóa học yêu thích được chia sẻ giữa các màn hình bằng NgRx Store hoặc Signal Store.

Hãy thực hiện:

1. Phân loại từng giá trị thành **nguồn gốc**, **dẫn xuất** hoặc **sự kiện**.
2. Viết phiên bản dùng Signals với `computed` cho `visibleCourses`, `visibleCount` và `totalPrice`; không tạo Signal/Subject cho bản sao dẫn xuất.
3. Viết phiên bản RxJS dùng `combineLatest` hoặc `map` với các nguồn có giá trị ban đầu; chỉ rõ vòng đời đăng ký.
4. Cho biết khi nào dùng `Subject<void>` cho sự kiện **Tải lại**, khi nào có thể dùng trực tiếp `(click)` hoặc `fromEvent`.
5. Thiết kế test đổi từng nguồn, test dữ liệu rỗng và test request lỗi/cũ bị thay thế mà không ảnh hưởng kết quả đang hiển thị.

**Gợi ý tự đối chiếu:** `courses`, `keyword`, `level` và tập ID yêu thích là những nguồn trạng thái thuộc các chủ sở hữu khác nhau. `visibleCourses = f(courses, keyword, level)`, `visibleCount = visibleCourses.length`, `totalPrice = sum(visibleCourses.price)` là dẫn xuất. “Tải lại” là một sự kiện nên có thể dùng `Subject<void>` ở ranh giới phù hợp. Nếu lọc trên server, từ khóa mới tham gia pipeline HTTP `switchMap`; nếu lọc trên client, `computed` hoặc `combineLatest` đủ để cập nhật UI. Không tạo thêm `visibleCoursesSubject` chỉ để chuyển cùng kết quả sang nơi khác.

## Ghi nhớ

- **Một giá trị có thể tính từ nguồn thì nên được mô tả bằng công thức.** Với Signal dùng `computed`; với RxJS dùng `map`/`combineLatest`; với NgRx dùng selector hoặc computed state.
- **`Subject` là công cụ phát sự kiện và multicast chủ động, không phải lựa chọn mặc định cho mọi trạng thái.** `BehaviorSubject` có thể sở hữu trạng thái gốc, nhưng không cần nhân bản cả kết quả dẫn xuất.
- **Giá trị gốc có một chủ sở hữu rõ ràng.** Nếu có hai bản sao độc lập cùng có quyền ghi, ứng dụng phải giải quyết việc đồng bộ và rủi ro dữ liệu lỗi thời.
- **HTTP là nguồn bất đồng bộ riêng.** Khi tham số thay đổi, chọn toán tử như `switchMap` theo nghiệp vụ và biểu diễn trạng thái `loading/error/loaded` rõ ràng.
- **Kiểm thử bắt đầu từ nguồn.** Khi nguồn đổi, giá trị dẫn xuất phải tự đúng; không cần gọi `next`/`set` thủ công cho bản sao trung gian.
