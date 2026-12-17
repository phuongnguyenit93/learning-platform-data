# Giữ hàm tính thuần và tránh thực hiện I/O trong `computed`

Trong **ANGULAR_REACTIVE_PROGRAMMING**, một giao diện Angular thường hiển thị giá trị được *suy ra* từ dữ liệu khác: tổng tiền của giỏ hàng, số bản ghi phù hợp bộ lọc, trạng thái có được phép bấm nút hay tên hiển thị của người dùng. Angular Signals cung cấp `computed()` để mô tả những giá trị này. Tuy nhiên, hàm tính của `computed` cần **thuần**, nghĩa là chỉ suy ra kết quả từ đầu vào đang đọc và **không thực hiện I/O** như gọi HTTP, ghi `localStorage`, điều hướng, sửa DOM hoặc tạo subscription.

Bài thuộc chương **Giá trị dẫn xuất**. Nó giải thích tại sao tính thuần là điều kiện để `computed` hoạt động ổn định, cách phát hiện side effect bị giấu trong một phép dẫn xuất, và cách tách công việc bất đồng bộ sang RxJS/Angular Effects hoặc NgRx Effects. Mục tiêu của module là phối hợp trạng thái đồng bộ và bất đồng bộ **có quyền sở hữu, có thể hủy request cũ và kiểm thử được các chuyển đổi trạng thái**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu được hợp đồng của `computed(() => result)`: đọc các Signal phụ thuộc, trả kết quả đồng bộ, lazy và memoized.
2. Giải thích vì sao projection cần thuần, không mutate dữ liệu, không gọi API, không điều hướng và không lén subscribe.
3. Phân biệt **giá trị hiện tại**, **dữ liệu dẫn xuất**, **sự kiện** và **tác vụ I/O** để chọn đúng `signal`, `computed`, `effect`, RxJS hoặc NgRx Effect.
4. Chuyển một anti-pattern “gọi HTTP trong computed” thành pipeline có `switchMap`, `catchError`, `toSignal` và một `computed` chỉ trình bày dữ liệu.
5. Dự đoán cách dependency động, equality và cache ảnh hưởng số lần hàm tính được gọi.
6. Viết kiểm thử chứng minh kết quả dẫn xuất đúng, input không bị sửa và không có tác dụng phụ không mong muốn.

## 2. Hợp đồng của `computed`: giá trị dẫn xuất, không phải lệnh

Ví dụ một hóa đơn có số lượng và đơn giá:

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const unitPriceVnd = signal(150_000);

const subtotalVnd = computed(() => quantity() * unitPriceVnd());

console.log(subtotalVnd()); // 300000

quantity.set(3);
console.log(subtotalVnd()); // 450000
```

`quantity` và `unitPriceVnd` là **writable signals** giữ trạng thái nguồn. `subtotalVnd` là **read-only Signal<number>**: không có `subtotalVnd.set(...)`. Nó mô tả quan hệ:

```text
quantity() ─────────┐
                    ├── computed: quantity * unitPriceVnd ──> subtotalVnd()
unitPriceVnd() ─────┘

Đổi quantity ──> giá trị tính toán trở nên cần cập nhật
Đọc subtotalVnd() ──> nhận kết quả hiện hành, có thể dùng cache
```

Hàm truyền cho `computed` nên là **một biểu thức tính giá trị**:

```ts
const eligible = computed(() =>
  quantity() > 0 && unitPriceVnd() >= 0
);
```

Không dùng nó như một callback sự kiện để “mỗi khi thay đổi thì chạy một lệnh”. `computed` **được đánh giá khi giá trị của nó cần được đọc**; framework có thể cache kết quả và bỏ qua những lần tính không cần thiết. Vì vậy **số lần hàm tính chạy không phải số lần người dùng thao tác**.

### 2.1. “Thuần” có nghĩa cụ thể là gì?

Một hàm tính dẫn xuất nên thỏa các điều kiện:

| Tiêu chí | Hàm tính thuần | Vi phạm thường gặp |
| --- | --- | --- |
| **Đầu vào xác định** | Đọc Signal cần thiết và các tham số bất biến. | Phụ thuộc biến toàn cục có thể thay đổi nhưng không phải Signal. |
| **Đầu ra xác định** | Cùng giá trị đầu vào cho cùng kết quả theo quy tắc nghiệp vụ. | Gọi `Date.now()` hoặc `Math.random()` để tạo nội dung mỗi lần tính. |
| **Không làm đổi bên ngoài** | Trả số, chuỗi, object hoặc mảng mới. | Ghi Signal khác, mutate object nguồn, sửa DOM. |
| **Không I/O** | Chỉ tính toán trong bộ nhớ. | HTTP, `fetch`, `localStorage.setItem`, router navigation. |
| **Không tạo vòng đời phụ** | Không tự đăng ký stream, không tạo timer. | `subscribe()`, `setInterval`, WebSocket trong `computed`. |
| **Đồng bộ và có kiểu rõ** | Trả `T`, để `computed` trở thành `Signal<T>`. | Trả Promise/Observable rồi tưởng `computed` sẽ tự await/subscribe. |

“Thuần” **không có nghĩa** không được đọc Signal: đọc `quantity()` là cách `computed` biết dependency. “Thuần” cũng không bắt buộc kết quả phải là primitive; tạo object hoặc array mới là hợp lệ, miễn không mutate đầu vào hay gây side effect.

### 2.2. Phân biệt ba cấp trách nhiệm

| Trách nhiệm | Công cụ ưu tiên | Ví dụ |
| --- | --- | --- |
| **Lưu giá trị được phép thay đổi** | `signal`, NgRx state | `selectedCategory`, danh sách sản phẩm đã tải. |
| **Suy ra giá trị từ trạng thái có sẵn** | `computed`, NgRx selector | Tổng tiền, tập kết quả đã lọc, nút có thể bấm. |
| **Phản ứng tới thế giới bên ngoài** | Event handler, RxJS/NgRx Effect; `effect` cho tích hợp imperative phù hợp | Tải HTTP, lưu thiết lập, ghi telemetry, điều hướng. |

Đừng biến một phép suy ra dữ liệu thành nơi sở hữu cả việc tải dữ liệu, lưu cache và điều khiển subscription. Tách ba cấp này giúp nhìn rõ **nơi nào được phép gây tác dụng phụ**.

## 3. Lazy, memoized và dependency động

`computed` không chạy liên tục mỗi khi có một `set()`. Nó đánh dấu phép tính là cần cập nhật khi phụ thuộc thay đổi, và **tính lại khi có người đọc giá trị** nếu cần.

```ts
import { computed, signal } from '@angular/core';

const amount = signal(10);
let calculations = 0;

const doubled = computed(() => {
  calculations++;
  return amount() * 2;
});

console.log(calculations); // 0: chưa đọc.
console.log(doubled());    // 20
console.log(calculations); // 1
console.log(doubled());    // 20: dùng cache.
console.log(calculations); // 1

amount.set(12);
console.log(calculations); // Vẫn 1 nếu chưa có lần đọc mới.
console.log(doubled());    // 24
console.log(calculations); // 2
```

Sự lazy/memoized này là lý do **I/O trong `computed` không có thời điểm thực thi đáng tin cậy**. Một lần cập nhật source có thể không làm hàm tính chạy nếu không ai đọc; nhiều lần đọc có thể dùng lại cache; thời điểm đầu tiên đọc có thể phụ thuộc đường đi của giao diện.

**Lưu ý:** Biến `calculations` và phép `calculations++` ở ví dụ trên chỉ là **instrumentation phục vụ học và kiểm thử** để thấy số lần callback được đánh giá. Đây là ngoại lệ minh họa có chủ đích, **không phải mẫu thiết kế hàm tính trong production**; trong ứng dụng thực, callback `computed` nên tránh thay đổi cả biến đếm ngoài hàm.

### 3.1. Dependency được ghi nhận khi đọc

```ts
const showDetails = signal(false);
const details = signal('A');

const label = computed(() =>
  showDetails() ? details() : 'Đang ẩn'
);

console.log(label()); // Đang ẩn
details.set('B');
console.log(label()); // Vẫn Đang ẩn

showDetails.set(true);
console.log(label()); // B
```

Khi `showDetails()` bằng `false`, callback không đọc `details()` nên `details` chưa phải dependency của lần tính hiện tại. Đây là cơ chế **phụ thuộc động**, không phải lỗi. Nó càng cho thấy không được lén dùng `computed` để ghi log hay gọi API: việc nhánh nào được đọc có thể thay đổi số lần side effect xảy ra.

### 3.2. Equality và giá trị được cache

Angular Signals mặc định so sánh giá trị bằng cơ chế dựa trên `Object.is`. Với object và array, hai tham chiếu khác nhau thường được coi là hai giá trị khác nhau. Có thể dùng `equal` nếu cần điều chỉnh chính sách so sánh, nhưng không nên đặt equality tùy ý để che lỗi mutate.

```ts
interface Selection {
  category: string;
  page: number;
}

const selection = signal<Selection>(
  { category: 'books', page: 1 },
  {
    equal: (a, b) =>
      a.category === b.category && a.page === b.page
  }
);

const summary = computed(() =>
  selection().category + ' / trang ' + selection().page
);
```

Phép so sánh được định nghĩa theo **giá trị nghiệp vụ**, không có I/O. Nếu bỏ qua một field thực ra quan trọng, dependent có thể không được cập nhật khi field ấy đổi. Việc tối ưu chỉ nên thực hiện khi quy tắc equality rõ ràng và có test.

## 4. Anti-pattern 1: gọi HTTP ngay trong `computed`

Giả sử component cần dữ liệu sản phẩm khi `productId` thay đổi. Đoạn sau trông có vẻ hợp lý nhưng sai vai trò:

```ts
import { computed, signal } from '@angular/core';

const productId = signal(10);

// KHÔNG NÊN:
const product = computed(async () => {
  const response = await fetch('/api/products/' + productId());
  return response.json();
});

// product() có kiểu Promise<any>, KHÔNG phải sản phẩm đã tải.
```

Có ít nhất bốn vấn đề:

1. Callback của `computed` **trả về Promise**, nên Signal nhận **Promise**, không tự đợi để biến thành `ProductDto`.
2. Khi một consumer đọc `product()`, lời gọi `fetch` có thể được khởi động như **side effect trong quá trình tính**. Khi nào callback được đánh giá phụ thuộc vào ai đọc Signal.
3. Nếu `productId` đổi nhanh, Promise cũ không tự bị hủy. Response cũ có thể về muộn, còn callback của `computed` không phải bộ điều phối “chỉ giữ yêu cầu mới nhất”.
4. Trạng thái `loading`, `error`, `success` và teardown bị giấu trong một phép dẫn xuất tưởng như đồng bộ, khiến test và UI khó dự đoán.

Một cách viết khác cũng không giải quyết được vấn đề:

```ts
import { HttpClient } from '@angular/common/http';

// KHÔNG NÊN: giả định đã có biến http kiểu HttpClient.
const productRequest = computed(() =>
  http.get<ProductDto>('/api/products/' + productId())
);

// productRequest() là Observable<ProductDto>, không phải ProductDto.
```

`HttpClient.get()` thường trả **cold Observable**, nên chỉ tạo Observable trong `computed` chưa chắc đã gửi HTTP. Nhưng vẫn sai mô hình: `computed` tạo **một đối tượng stream mới** mỗi lần tính lại, không quản lý subscription, cancellation, cache hoặc giá trị kết quả. Đừng dùng `computed` để làm factory của HTTP Observable nếu mục tiêu là *dữ liệu đang được hiển thị*.

**Không gọi `toSignal(http.get(...))` bên trong `computed`.** `toSignal` subscribe ngay khi được tạo, cần injection context phù hợp và có vòng đời subscription riêng. Đặt nó trong callback tính toán dễ tạo subscription lặp lại, có thể lỗi injection context khi tính lại và khiến quyền sở hữu công việc bất đồng bộ rất khó kiểm soát.

## 5. Anti-pattern 2: ghi Signal khác để “đồng bộ” trạng thái

Ví dụ có signal `quantity` và `unitPrice`. Đoạn dưới dùng `computed` như lệnh ghi:

```ts
const quantity = signal(2);
const unitPrice = signal(50);
const total = signal(0);

// KHÔNG NÊN:
const syncTotal = computed(() => {
  total.set(quantity() * unitPrice());
  return total();
});
```

Vấn đề không chỉ là cú pháp. Đoạn mã tạo **hai nguồn sự thật** cho cùng tổng tiền: `total` và kết quả tính `syncTotal`. Đồng thời callback của `computed` sinh side effect viết Signal khác; Angular có thể ngăn kiểu ghi này trong ngữ cảnh dẫn xuất, hoặc cấu trúc có thể gây vòng lặp phụ thuộc và khó dự đoán thời điểm cập nhật.

Sửa bằng một Signal dẫn xuất duy nhất:

```ts
const quantity = signal(2);
const unitPrice = signal(50);

const total = computed(() => quantity() * unitPrice());

console.log(total()); // 100
quantity.set(3);
console.log(total()); // 150
```

Đừng tự copy `total()` sang một writable Signal khác chỉ để template có nơi đọc. Template có thể gọi `total()` trực tiếp. Nếu nghiệp vụ cần một trạng thái **người dùng được quyền sửa** nhưng phải tự điều chỉnh khi đầu vào thay đổi, cân nhắc `linkedSignal` với computation thuần, không phải ghi side effect từ một `computed`.

## 6. Anti-pattern 3: mutate dữ liệu trong hàm tính

Tính toán dẫn xuất thường cần lọc hoặc sắp xếp mảng. Phương thức `sort()` sửa mảng tại chỗ, vì vậy đoạn này nguy hiểm:

```ts
interface Product {
  id: number;
  title: string;
  priceVnd: number;
}

const products = signal<readonly Product[]>([
  { id: 1, title: 'B', priceVnd: 200_000 },
  { id: 2, title: 'A', priceVnd: 100_000 }
]);

// KHÔNG NÊN: sửa mảng nguồn bên trong computed.
const unsafeSorted = computed(() =>
  (products() as Product[]).sort((a, b) => a.priceVnd - b.priceVnd)
);
```

Ở đây cast chỉ nhằm minh họa một anti-pattern, **không nên áp dụng trong mã thật**. Nó bỏ qua bảo vệ `readonly`, sửa dữ liệu nguồn mà không qua `set`/`update`, khiến component khác có thể quan sát thấy thứ tự đã đổi dù Signal không phát thay đổi tương ứng.

Giữ đầu vào bất biến:

```ts
const sortedProducts = computed<readonly Product[]>(() =>
  [...products()].sort((a, b) => a.priceVnd - b.priceVnd)
);

const productCount = computed(() => products().length);
const totalPriceVnd = computed(() =>
  products().reduce((total, item) => total + item.priceVnd, 0)
);
```

Mảng kết quả của `sortedProducts` là mảng **mới**, không sửa `products()`. `computed` cache nó đến khi phụ thuộc cần tính lại, nên không cần tự tạo một mảng mới ở mỗi lần template đọc khi đầu vào chưa đổi.

Các thao tác thường phù hợp bên trong `computed`: `map`, `filter`, `reduce`, `find`, `some`, `every`, `slice`, toán tử số học, ghép chuỗi, tạo object mới và định dạng theo cấu hình cố định.

Các thao tác cần cảnh giác: `push`, `splice`, `sort` trên mảng nguồn, sửa object lồng nhau, gọi setter của service và thay đổi biến toàn cục.

## 7. Anti-pattern 4: đọc/ghi ngoại cảnh như I/O

Không nên coi `computed` là nơi cập nhật browser API:

```ts
const theme = signal<'light' | 'dark'>('light');

// KHÔNG NÊN:
const themeLabel = computed(() => {
  localStorage.setItem('theme', theme()); // I/O.
  document.body.dataset['theme'] = theme(); // Thay đổi DOM.
  return theme() === 'dark' ? 'Chế độ tối' : 'Chế độ sáng';
});
```

Phép dẫn xuất hợp lý chỉ tính nhãn:

```ts
const themeLabel = computed(() =>
  theme() === 'dark' ? 'Chế độ tối' : 'Chế độ sáng'
);
```

Việc **ghi `localStorage`** hoặc **đổi DOM** nên thuộc một lớp tích hợp imperative được thực thi khi phù hợp (event handler, service hoặc `effect` có vòng đời rõ) thay vì bị gắn với việc một consumer có đọc `themeLabel()` hay không.

Các nguồn không được Angular theo dõi cũng nguy hiểm khi dùng để tính dữ liệu:

```ts
const deadline = signal(Date.now() + 60_000);

// KHÔNG ĐÚNG cho đồng hồ đếm ngược đang chạy:
const remainingMs = computed(() =>
  Math.max(0, deadline() - Date.now())
);
```

`Date.now()` không phải Signal. Nếu `deadline` không đổi, `remainingMs` có thể tiếp tục trả **kết quả cache**, dù thời gian thực đã trôi qua. Sửa bằng nguồn thời gian **tường minh** cập nhật một Signal:

```ts
import { computed, signal } from '@angular/core';

const nowMs = signal(Date.now());
const deadlineMs = signal(Date.now() + 60_000);

const remainingMs = computed(() =>
  Math.max(0, deadlineMs() - nowMs())
);

// Khi nguồn thời gian ở ngoài cập nhật nowMs:
nowMs.set(Date.now());
console.log(remainingMs());
```

Nguồn thời gian có thể được tạo bằng RxJS `timer`/`interval` hoặc một service có vòng đời rõ. `computed` chỉ thực hiện phép trừ từ **hai giá trị hiện tại**. Với thời hạn nghiệp vụ, thời gian client không phải nguồn sự thật tuyệt đối; cần quy tắc thời gian đáng tin cậy từ backend khi cần.

**`Math.random()` cũng không phải nguồn Signal**. Nếu cần một mã ngẫu nhiên khi người dùng nhấn nút, hãy sinh mã trong event handler rồi lưu vào writable Signal; `computed` chỉ dẫn xuất cách hiển thị từ giá trị đó.

## 8. Dời tác vụ bất đồng bộ sang RxJS và đưa kết quả về Signals

Hãy xây dựng ví dụ **tìm kiếm sản phẩm** đúng ranh giới. Yêu cầu: người dùng nhập truy vấn, đợi ngừng gõ, bỏ request cũ khi có từ khóa mới, phân biệt loading/success/error, rồi tính số kết quả và nhãn tóm tắt **thuần**.

### 8.1. Kiểu dữ liệu và state

```ts
interface ProductDto {
  id: number;
  title: string;
  priceVnd: number;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly ProductDto[] }
  | { status: 'error'; query: string; message: string };
```

Union `SearchState` làm rõ kết quả của yêu cầu, khác với giá trị dẫn xuất hiển thị. Một mảng rỗng thành công không đồng nghĩa lỗi HTTP; vì vậy không tự động biến mọi lỗi thành `[]` rồi coi như thành công.

### 8.2. Service: RxJS sở hữu I/O, `computed` chỉ diễn giải state

```ts
// product-search.state.ts
import { Injectable, computed, inject, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError, debounceTime, distinctUntilChanged,
  map, of, startWith, switchMap
} from 'rxjs';

interface ProductDto {
  id: number;
  title: string;
  priceVnd: number;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading'; query: string }
  | { status: 'success'; query: string; items: readonly ProductDto[] }
  | { status: 'error'; query: string; message: string };

@Injectable()
export class ProductSearchState {
  private readonly http = inject(HttpClient);

  readonly query = signal('');

  private readonly normalizedQuery$ = toObservable(this.query).pipe(
    map(text => text.trim()),
    debounceTime(300),
    distinctUntilChanged()
  );

  private readonly state$ = this.normalizedQuery$.pipe(
    switchMap(query => {
      if (query.length < 2) {
        return of<SearchState>({ status: 'idle' });
      }

      return this.http.get<readonly ProductDto[]>('/api/products', {
        params: { q: query }
      }).pipe(
        map((items): SearchState => ({
          status: 'success', query, items
        })),
        catchError(() => of<SearchState>({
          status: 'error',
          query,
          message: 'Không thể tìm sản phẩm'
        })),
        startWith({ status: 'loading', query } as SearchState)
      );
    })
  );

  // Một consumer subscription do toSignal sở hữu.
  readonly state = toSignal(this.state$, {
    initialValue: { status: 'idle' } as SearchState
  });

  // Các hàm tính thuần: KHÔNG HttpClient, KHÔNG subscribe.
  readonly resultCount = computed(() => {
    const current = this.state();
    return current.status === 'success' ? current.items.length : 0;
  });

  readonly statusLabel = computed(() => {
    const current = this.state();
    switch (current.status) {
      case 'idle': return 'Nhập ít nhất hai ký tự';
      case 'loading': return 'Đang tìm sản phẩm';
      case 'error': return current.message;
      case 'success': return 'Tìm thấy ' + current.items.length + ' sản phẩm';
    }
  });

  setQuery(value: string): void {
    this.query.set(value);
  }
}
```

Từng phần có trách nhiệm rõ:

1. `query` là writable signal giữ trạng thái nhập **đồng bộ**.
2. `toObservable(this.query)` đưa trạng thái sang RxJS; nhiều `set()` đồng bộ rất gần nhau có thể được **gộp theo cơ chế ổn định của Signals**, không phải log mọi phím bấm.
3. `debounceTime(300)` hạn chế yêu cầu khi người dùng nhập liên tục.
4. `switchMap` chuyển subscription sang request mới khi truy vấn đổi; request cũ chưa hoàn thành thường bị hủy ở phía HTTP client.
5. `catchError` nằm **bên trong** request để một lỗi không kết thúc toàn bộ luồng tìm kiếm.
6. `startWith` trong inner cho trạng thái `loading` mỗi lần gửi một yêu cầu hợp lệ.
7. `toSignal` **subscribe ngay khi được tạo** trong injection context và mặc định dọn theo vòng đời context.
8. `resultCount` và `statusLabel` chỉ **đọc `state()` và tính giá trị**; không gọi HTTP hay quản lý subscription.

`ProductSearchState` cần được cung cấp ở scope phù hợp, chẳng hạn `providers` của component/route. Nếu service ở root, `toSignal` có thể giữ subscription lâu hơn vòng đời màn hình; khi đó phải quyết định chủ đích ownership của nguồn và chính sách dừng. Một lần hủy HTTP ở client cũng **không bảo đảm backend chưa nhận/xử lý** request.

### 8.3. Component dùng state dẫn xuất

```ts
// product-search.component.ts
import { Component, inject } from '@angular/core';
import { ProductSearchState } from './product-search.state';

@Component({
  selector: 'app-product-search',
  standalone: true,
  providers: [ProductSearchState],
  template: `
    <label>
      Từ khóa
      <input
        [value]="search.query()"
        (input)="onInput($event)"
      />
    </label>

    <p>{{ search.statusLabel() }}</p>
    <p>Số kết quả thành công: {{ search.resultCount() }}</p>
  `
})
export class ProductSearchComponent {
  readonly search = inject(ProductSearchState);

  onInput(event: Event): void {
    this.search.setQuery((event.target as HTMLInputElement).value);
  }
}
```

Template đọc Signal bằng `()`. Nó không phải nơi gọi API. Khi người dùng thay đổi input, event handler cập nhật `query`; luồng RxJS chịu trách nhiệm bất đồng bộ; `computed` chỉ tính nhãn và số lượng. Điều này giúp phân biệt **trạng thái nhận được từ bên ngoài** với **trạng thái dẫn xuất để hiển thị**.

### 8.4. Vì sao không đặt `toSignal` trong callback của `computed`?

Nếu đặt `toSignal(http.get(...))` trong `computed`, mỗi lần tính lại có thể sinh một consumer subscription mới. Ngược lại, trong ví dụ tốt, `toSignal` được tạo **một lần** ở scope service, và RxJS `switchMap` quản lý **các inner HTTP thay đổi theo query**. Ranh giới này có thể kiểm thử bằng số request thực sự và trạng thái teardown.

## 9. Khi nào dùng `effect` cho side effect?

`effect` là cơ chế dành cho việc **phản ứng theo Signal và tích hợp với thế giới imperative** trong những trường hợp phù hợp. Nó không phải cách thay `computed` bằng một nơi copy state thủ công, và không tự giải quyết concurrency/cancel của HTTP.

Ví dụ lưu tùy chọn giao diện vào `localStorage` ở phía browser:

```ts
import {
  Injectable, PLATFORM_ID, computed, effect, inject, signal
} from '@angular/core';
import { isPlatformBrowser } from '@angular/common';

@Injectable()
export class ThemePreferences {
  private readonly platformId = inject(PLATFORM_ID);

  readonly theme = signal<'light' | 'dark'>('light');
  readonly themeLabel = computed(() =>
    this.theme() === 'dark' ? 'Chế độ tối' : 'Chế độ sáng'
  );

  constructor() {
    effect(() => {
      const current = this.theme();
      if (isPlatformBrowser(this.platformId)) {
        localStorage.setItem('theme', current);
      }
    });
  }
}
```

`themeLabel` vẫn là phép tính thuần. `effect` biểu diễn một side effect có chủ đích, được tạo trong injection context và được Angular quản lý theo vòng đời thích hợp. `isPlatformBrowser` ngăn giả định browser API luôn tồn tại khi server-side rendering.

Với những thao tác **do một click cụ thể kích hoạt** (nhấn Lưu, Xóa, Điều hướng), event handler hoặc command của service thường diễn đạt ý định rõ hơn một effect tự theo dõi state. Với HTTP phụ thuộc query thay đổi nhanh, RxJS `switchMap` phù hợp hơn vì chính sách hủy request cũ được thể hiện trực tiếp.

**Không dùng `effect` để sao chép một state dẫn xuất khác nếu có thể dùng `computed`.** Ví dụ `effect(() => total.set(quantity() * price()))` tạo vòng cập nhật thứ hai; `computed(() => quantity() * price())` đơn giản và không có side effect.

## 10. `linkedSignal` cũng cần computation thuần

Trong cùng chương **Giá trị dẫn xuất**, `linkedSignal` hữu ích cho trạng thái **vừa có giá trị mặc định dẫn xuất từ một nguồn, vừa cho phép người dùng sửa lựa chọn**. Đây là khác biệt với `computed` chỉ đọc.

```ts
import { linkedSignal, signal } from '@angular/core';

const availableIds = signal<readonly number[]>([10, 20, 30]);

const selectedId = linkedSignal<number | null>(
  () => availableIds()[0] ?? null
);

console.log(selectedId()); // 10
selectedId.set(20);        // Người dùng có thể tự chọn 20.
console.log(selectedId()); // 20

availableIds.set([40, 50]);
console.log(selectedId()); // 40: tính lại theo nguồn mới.
```

Hàm computation của `linkedSignal` vẫn nên chỉ **suy ra giá trị** từ Signal nguồn. Nó **không** phải nơi tải danh sách từ API, ghi lựa chọn lên server hoặc điều hướng. Khi dữ liệu nguồn đổi, cơ chế linked computation có thể đặt lại giá trị dựa trên nguồn mới; nếu cần chính sách bảo toàn selection phức tạp hơn, hãy mô hình hóa rõ điều kiện và kiểm thử.

| Nhu cầu | `computed` | `linkedSignal` |
| --- | --- | --- |
| Chỉ suy ra giá trị, consumer không được sửa | Phù hợp. | Thường không cần. |
| Có giá trị mặc định phụ thuộc nguồn và người dùng có thể ghi đè | Không có `set`. | Phù hợp. |
| Gọi API, cập nhật DOM, lưu dữ liệu | **Không phù hợp trong callback.** | **Không phù hợp trong computation.** |
| Kiểm soát subscription HTTP, hủy yêu cầu cũ | Dùng RxJS/Effect ở tầng I/O. | Tương tự; không tự quản lý I/O. |

## 11. NgRx selector và `computed` cùng chia sẻ nguyên tắc thuần

NgRx Store là nguồn trạng thái tập trung. Selector dựa trên trạng thái Store có vai trò tương tự hàm dẫn xuất: **từ input state tạo output state**, không gọi API hay viết lại Store trong projection.

```ts
import { createSelector } from '@ngrx/store';

interface CartLine {
  id: number;
  quantity: number;
  unitPriceVnd: number;
}

interface CartState {
  lines: readonly CartLine[];
}

interface AppState {
  cart: CartState;
}

const selectCart = (state: AppState) => state.cart;

export const selectSubtotalVnd = createSelector(
  selectCart,
  cart => cart.lines.reduce(
    (sum, item) => sum + item.quantity * item.unitPriceVnd,
    0
  )
);
```

Selector ở đây tính tổng bằng `reduce`, không mutate Store và không gọi I/O. Các request HTTP do **NgRx Effects** hoặc service khác sở hữu. Trong component có thể đọc selector qua Observable hoặc API Signal của Store, rồi tạo thêm `computed` cho dữ liệu thuần thuộc view nếu cần. Tránh duy trì **hai nguồn sự thật ghi được** cho cùng dữ liệu (ví dụ Store và một writable Signal luôn phải tự copy lẫn nhau).

Sơ đồ trách nhiệm:

```text
Action / tương tác ──> Effect hoặc service ── HTTP / I/O ──> kết quả
                              │                             │
                              └── cập nhật Store/Signal <────┘
                                           │
                                           ▼
                               selector / computed (thuần)
                                           │
                                           ▼
                                     Angular template
```

NgRx Effect có scope riêng và có thể tiếp tục chạy khi một component đã rời màn hình; component hủy subscription vào Store không tự động hủy công việc của Effect. Chính sách dừng/cancel phải được thiết kế tại chủ sở hữu request, không đặt trong selector hoặc `computed`.

## 12. Kiểm thử tính thuần, lazy và dữ liệu bất biến

Test của `computed` nên chứng minh **giá trị đúng**, **số lần tính tuân theo cache**, **không sửa đầu vào** và **không gọi một dependency gây side effect**. Đây là những điều không thể xác nhận chỉ bằng nhìn thấy UI đúng một lần.

### 12.1. Kiểm tra lazy và memoization

```ts
import { computed, signal } from '@angular/core';

describe('computed thuần', () => {
  it('chỉ tính khi đọc và dùng cache khi input chưa đổi', () => {
    const quantity = signal(2);
    let computations = 0;

    const total = computed(() => {
      computations++;
      return quantity() * 100;
    });

    expect(computations).toBe(0);
    expect(total()).toBe(200);
    expect(total()).toBe(200);
    expect(computations).toBe(1);

    quantity.set(3);
    expect(computations).toBe(1); // Chưa đọc lại.
    expect(total()).toBe(300);
    expect(computations).toBe(2);
  });
});
```

Nếu callback chứa HTTP hay analytics, số lần I/O sẽ bị gắn vào **số lần thực sự tính**, không phải vào một business event có nghĩa. Test memoization giúp thấy vì sao đây là kiến trúc sai.

### 12.2. Kiểm tra không mutate input

```ts
import { computed, signal } from '@angular/core';

interface Item {
  id: number;
  price: number;
}

it('sắp xếp dẫn xuất không sửa mảng nguồn', () => {
  const input: readonly Item[] = [
    { id: 1, price: 50 },
    { id: 2, price: 20 }
  ];

  const products = signal(input);
  const sorted = computed(() =>
    [...products()].sort((a, b) => a.price - b.price)
  );

  expect(sorted().map(item => item.id)).toEqual([2, 1]);
  expect(products().map(item => item.id)).toEqual([1, 2]);
  expect(sorted()).not.toBe(products());
});
```

Test kiểm tra cả **kết quả dẫn xuất** lẫn việc dữ liệu nguồn giữ nguyên thứ tự. Một phép sort tại chỗ vẫn có thể cho kết quả `[2,1]` đúng trên UI, nhưng phá tính thuần và các consumer khác.

### 12.3. Kiểm tra dependency động

```ts
import { computed, signal } from '@angular/core';

it('nhánh không đọc dependency không bị tính lại vì dependency đó', () => {
  const show = signal(false);
  const detail = signal('A');
  let calls = 0;

  const result = computed(() => {
    calls++;
    return show() ? detail() : 'Ẩn';
  });

  expect(result()).toBe('Ẩn');
  expect(calls).toBe(1);

  detail.set('B');
  expect(result()).toBe('Ẩn');
  expect(calls).toBe(1);

  show.set(true);
  expect(result()).toBe('B');
  expect(calls).toBe(2);
});
```

### 12.4. Kiểm thử ranh giới HTTP riêng

Đối với `ProductSearchState` ở mục 8, hãy dùng `TestBed` với `provideHttpClient()` và `provideHttpClientTesting()`, rồi kiểm tra bằng `HttpTestingController`:

1. Tạo service trong injection context phù hợp; subscription của `toSignal` được tạo ở thời điểm service được khởi tạo.
2. Thay đổi `query`, điều khiển độ trễ `debounceTime(300)` bằng đồng hồ ảo hoặc `fakeAsync`/`tick` trong môi trường test phù hợp.
3. Với query A, xác nhận có một HTTP request; đổi sang query B và xác nhận request cũ bị hủy ở phía client khi `switchMap` chuyển inner.
4. `flush` response B và xác nhận `state().status === 'success'`, `resultCount()` và `statusLabel()` có giá trị đúng.
5. `flush` lỗi cho một query, xác nhận nhánh `error` được biểu diễn và tìm kiếm lần sau vẫn hoạt động.
6. Hủy injector/component khi request còn chạy và xác nhận cleanup; request đã được hủy có thể cần `verify({ ignoreCancelled: true })`.

Test I/O thuộc tầng dịch vụ/HTTP; test `computed` thuộc tầng tính toán thuần. Phân lớp test như vậy giúp biết rõ lỗi là **sai công thức**, **sai vòng đời subscription** hay **sai chính sách hủy request**.

## 13. Dấu hiệu `computed` đang làm quá nhiều việc

| Triệu chứng | Nguyên nhân có thể | Hướng chỉnh sửa |
| --- | --- | --- |
| API chỉ được gọi sau khi một component tình cờ đọc Signal. | `fetch` nằm trong callback lazy của `computed`. | Di chuyển fetch sang RxJS, resource/service hoặc Effect có trigger rõ. |
| `computed` trả `Promise<T>` hoặc `Observable<T>` thay vì `T`. | Dùng async callback hoặc tạo stream trong projection. | Điều phối I/O bên ngoài; `toSignal` hoặc Store đưa kết quả vào state. |
| Dữ liệu cũ ghi đè dữ liệu mới. | Không có chính sách hủy/loại request theo khóa. | Dùng `switchMap` cho latest-only, gắn kết quả với query/ID. |
| Đọc hai lần mà log/analytics không chạy hai lần. | `computed` dùng cache. | Ghi analytics tại event handler/Effect có nghĩa, không trong phép dẫn xuất. |
| Đồng hồ không giảm dù `Date.now()` tăng. | `Date.now()` không phải dependency Signal. | Biểu diễn thời gian bằng Signal được cập nhật từ nguồn timer. |
| Một component thấy thứ tự mảng bị đổi mà không có `set`. | Hàm tính gọi `sort()`/`push()` trên mảng nguồn. | Sao chép mảng và xử lý bất biến. |
| Có vòng cập nhật giữa các Signal. | `computed`/`effect` chép state qua lại. | Chọn source of truth, dùng `computed` cho dẫn xuất. |
| Gọi `toSignal` trong computed gây lỗi hoặc tạo nhiều subscription. | Khởi tạo consumer ở sai scope. | Tạo `toSignal` một lần trong injection context phù hợp. |
| Dữ liệu tải xong nhưng UI vẫn hiển thị loading. | State HTTP và state dẫn xuất bị trộn, hoặc quên phát success/error. | Tách union trạng thái và pipeline event/I/O. |
| View cập nhật nhưng side effect chạy theo số lần render. | Gọi imperative function trong template hoặc projection. | Chuyển side effect sang event handler, service hoặc effect. |
| Thấy nhiều request HTTP cho cùng dữ liệu. | Mỗi consumer tạo cold stream riêng, cache sai scope. | Xác định ownership, dùng stream dùng chung khi có nhiều consumer hợp lệ. |

## 14. Bài tập thực hành

### Bài 1 — Nhận diện side effect

Xem bốn biểu thức:

```ts
const a = computed(() => quantity() * unitPrice());
const b = computed(() => { console.log('calculate'); return quantity(); });
const c = computed(() => items().filter(item => item.enabled));
const d = computed(() => fetch('/api/items'));
```

Biểu thức nào là hàm tính thuần? Với những biểu thức còn lại, nêu side effect hoặc kiểu kết quả không phù hợp và đề xuất nơi xử lý tốt hơn. Giả định `quantity`, `unitPrice`, `items` đã được khai báo với kiểu đúng.

### Bài 2 — Sửa lỗi sắp xếp

Cho `products = signal<Product[]>(...)`. Một `computed` đang gọi `products().sort((a,b) => a.price-b.price)`. Hãy sửa để tạo danh sách theo giá tăng dần mà **không sửa mảng nguồn**. Viết test xác nhận mảng gốc và kết quả có thứ tự khác nhau.

### Bài 3 — Đồng hồ với dependency tường minh

Ứng dụng cần hiển thị số giây còn lại đến một `deadlineMs`. Vì sao `computed(() => deadlineMs() - Date.now())` có thể bị cache không như mong đợi? Hãy đề xuất `nowMs` cập nhật từ RxJS `timer`/`interval`, và một `computed` chỉ tính `Math.max(0, ...)`.

### Bài 4 — HTTP và request lỗi thời

Người dùng chọn sản phẩm số 10, rồi nhanh chóng chọn số 20. Yêu cầu cho phép hủy kết quả số 10 khi chọn số 20; UI cần loading/success/error và một nhãn dẫn xuất. Hãy phác thảo các tầng `selectedId` (writable Signal), `toObservable`, `switchMap`, `HttpClient`, `toSignal`, `computed` và xác định rõ **tầng nào được phép gọi HTTP**.

### Bài 5 — `linkedSignal` có được gọi API không?

Danh sách ID hợp lệ được tải ở một nơi khác và lưu trong Signal `availableIds`. Người dùng có thể ghi đè `selectedId`, nhưng khi danh sách thay đổi thì lựa chọn mặc định phải quay về ID đầu tiên. Dùng `linkedSignal` để biểu diễn. Vì sao không đưa `http.get()` trực tiếp vào computation của `linkedSignal`?

### Bài 6 — Phân loại phép tính/side effect

Một tính năng NgRx lưu `CartState`; component cần tổng tiền, gửi action `Checkout` khi bấm nút và lưu số lần checkout đã thành công vào server. Hãy phân biệt phần nào thuộc selector/`computed`, phần nào thuộc event handler/dispatch, và phần nào thuộc Effect/service. Giải thích vì sao không đặt POST API trong selector.

<details>
<summary>Gợi ý đáp án tự đối chiếu</summary>

1. `a` và `c` thuần nếu callback `filter` không mutate hay có side effect. `b` gọi `console.log` nên không thuần; chuyển logging sang điểm quan sát phù hợp. `d` gọi `fetch` và tạo `Signal<Promise<Response>>`, không phải dữ liệu đã tải; dùng pipeline HTTP/service rồi để `computed` chỉ định dạng state.
2. `computed(() => [...products()].sort((a, b) => a.price - b.price))`. Test so sánh `sorted().map(x => x.id)` với `products().map(x => x.id)` và xác nhận mảng gốc không bị sửa.
3. `Date.now()` không phải Signal nên không invalidates cache. Tạo `nowMs` được cập nhật từ nguồn timer/clock; `computed(() => Math.max(0, Math.ceil((deadlineMs() - nowMs()) / 1000)))` chỉ làm tính toán đồng bộ.
4. Event handler ghi `selectedId.set(20)`; `toObservable` đưa ID sang RxJS; `switchMap` gọi HTTP và hủy subscription inner cũ; một union state lưu loading/success/error; `toSignal` đọc stream trong component/service scope; `computed` chỉ định dạng nhãn/số lượng. Không HTTP trong `computed`.
5. `linkedSignal<number | null>(() => availableIds()[0] ?? null)`. Computation chỉ đọc danh sách đã có; tải danh sách thuộc service/HTTP bên ngoài, có ownership và error/teardown riêng.
6. Tổng tiền là công thức thuần ở selector/`computed`; bấm Checkout dispatch action; NgRx Effect/service xử lý POST, bắt lỗi, gửi action success/failure. Selector không có khái niệm xác nhận server, retry hay hủy và có thể được đánh giá lại theo việc consumer đọc state.

</details>

## 15. Checklist giữ `computed` thuần

Trước khi viết `computed`, hãy tự hỏi: **Đầu ra có chỉ phụ thuộc những Signal đang được đọc không? Cùng input có tạo cùng output không? Hàm có mutate object/mảng, ghi Signal khác, gọi API, đụng DOM, router hoặc browser storage không? Có tạo Promise/Observable/subscription/timer không? Nếu chưa ai đọc Signal thì tác vụ có còn phải xảy ra không? Nếu dependency thay đổi nhiều lần, có cần hủy công việc cũ hoặc lưu lịch sử sự kiện không?**

Nếu công việc **phải xảy ra vì một sự kiện nghiệp vụ**, hãy đặt nó ở **event handler hoặc tầng điều phối tác vụ**. Nếu công việc **có I/O bất đồng bộ**, hãy dùng RxJS/NgRx Effects hoặc một service với vòng đời và xử lý lỗi rõ ràng. Nếu chỉ cần **giá trị hiện hành suy ra từ state**, `computed` chính là công cụ phù hợp: **đồng bộ, lazy, memoized, phụ thuộc rõ và không có side effect**. Giữ nguyên ranh giới này giúp Angular Signals, RxJS và NgRx phối hợp chính xác, tránh yêu cầu lỗi thời và tạo ra những chuyển đổi trạng thái có thể kiểm thử.
