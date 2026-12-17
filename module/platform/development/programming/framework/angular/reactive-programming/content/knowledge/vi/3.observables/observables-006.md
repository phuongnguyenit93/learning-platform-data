# Phân biệt operator thuần với side effect trong `tap`

## Mục tiêu

Trong **Angular Reactive Programming**, Observable không chỉ dùng để lấy dữ liệu bất đồng bộ mà còn để xử lý sự kiện, phối hợp HTTP, cập nhật Signals/NgRx và kiểm soát vòng đời đăng ký. Một lỗi thường gặp là trộn **biến đổi dữ liệu** với **tác dụng phụ** (side effect): vừa tính kết quả vừa ghi log, sửa đối tượng, điều hướng hoặc cập nhật trạng thái ở những vị trí khó theo dõi.

Sau bài này, bạn có thể:

1. Phân biệt phép biến đổi *thuần* với tác dụng phụ; hiểu vì sao `map`, `filter`, `scan` chỉ thuần khi callback được viết thuần.
2. Giải thích chính xác `tap` làm gì với các thông báo `next`, `error`, `complete`, và điều gì xảy ra khi luồng bị hủy.
3. Chọn vị trí thích hợp cho logging, metrics, cập nhật trạng thái UI; tránh `tap` biến đổi ngầm hoặc tạo đăng ký lồng nhau.
4. Kết hợp RxJS với Signals hoặc NgRx theo ranh giới rõ ràng; xử lý HTTP cũ bằng `switchMap` và kiểm thử cả dữ liệu lẫn side effect.

## 1. Hai trách nhiệm khác nhau trong một pipeline

Xét yêu cầu: người dùng nhập mã sản phẩm, API trả một danh sách; giao diện chỉ hiển thị sản phẩm còn hàng và đồng thời ghi số lượng kết quả vào công cụ theo dõi.

Có **hai loại công việc**:

- **Biến đổi dữ liệu:** chuẩn hóa chuỗi nhập, lọc sản phẩm hết hàng, tính số lượng, sắp xếp danh sách để hiển thị.
- **Tác dụng phụ:** ghi log, gửi số liệu thống kê, cập nhật một hệ thống bên ngoài, điều hướng, ghi vào kho trạng thái hoặc thay đổi DOM.

Một hàm biến đổi thuần có tính chất: **cùng đầu vào → cùng đầu ra**, không thay đổi đầu vào và không ảnh hưởng trạng thái quan sát được ở nơi khác. Ví dụ:

```ts
type Product = { id: string; name: string; stock: number };

// Hàm thuần: không sửa products hoặc phần tử trong mảng.
function availableProducts(products: readonly Product[]): Product[] {
  return products
    .filter(product => product.stock > 0)
    .map(product => ({ ...product, name: product.name.trim() }));
}
```

Hàm sau **không thuần** vì ghi ra môi trường bên ngoài:

```ts
function reportCount(products: readonly Product[]): void {
  console.info('Số sản phẩm:', products.length);
}
```

Một pipeline rõ trách nhiệm:

```ts
import { of, map, tap } from 'rxjs';

const source$ = of(
  { id: 'p1', name: ' Bàn phím ', stock: 3 },
  { id: 'p2', name: 'Chuột', stock: 0 }
);

const names$ = source$.pipe(
  map(product => ({ ...product, name: product.name.trim() })), // biến đổi
  tap(product => console.debug('Đã chuẩn hóa:', product.id)),  // quan sát
  map(product => product.name)                                  // biến đổi
);

names$.subscribe(name => console.log('Hiển thị:', name));
```

`tap` nhận giá trị đang chạy qua pipeline và trả tiếp **chính giá trị đó**. Giá trị trả về từ callback `tap` bị bỏ qua; muốn thay đổi giá trị truyền tới bước sau, sử dụng `map` hoặc toán tử thích hợp.

> **Điểm mấu chốt:** Tên operator không tự bảo đảm hàm thuần. `map` vẫn có thể gây side effect nếu callback gọi API, sửa biến ngoài hoặc mutate dữ liệu. `tap` là toán tử được thiết kế để quan sát và thực hiện side effect trong luồng, chứ không phải “lá chắn” khiến mọi side effect an toàn.

## 2. So sánh operator biến đổi và `tap`

| Operator | Giá trị đi tiếp trong luồng | Cách dùng điển hình | Điều có thể làm mất tính thuần |
| --- | --- | --- | --- |
| `map(project)` | Giá trị **mới** do `project` trả về | Chuẩn hóa DTO, tính trường hiển thị | Callback ghi log, sửa object gốc, cập nhật Signal |
| `filter(predicate)` | Giữ **nguyên giá trị** hoặc bỏ qua | Lọc các sự kiện hợp lệ | Predicate mutate giá trị hoặc tác động hệ thống ngoài |
| `scan(accumulator, seed)` | Giá trị tích lũy sau từng lần phát | Tính tổng, tạo state từ event | Reducer sửa trực tiếp accumulator/đối tượng chia sẻ |
| `distinctUntilChanged(compare?)` | Bỏ các giá trị liên tiếp được xem là bằng nhau | Tránh xử lý lại bộ lọc không đổi | Comparator cập nhật biến ngoài hoặc phụ thuộc thời gian |
| `tap(observer)` | Vẫn chuyển tiếp **giá trị đầu vào** của nó | Logging, metrics, debug, side effect có chủ đích | Mutate object đang phát; throw lỗi; gây đăng ký lồng nhau |
| `finalize(callback)` | Không biến đổi giá trị | Dọn tài nguyên khi hoàn tất, lỗi hoặc hủy đăng ký | Callback có thể throw hoặc tạo tác vụ mới ngoài ý muốn |

### 2.1. `map` để tính kết quả; `tap` để quan sát

```ts
import { of, map, tap } from 'rxjs';

const observed: number[] = [];

const output$ = of(1, 2, 3).pipe(
  map(value => value * 10),
  tap(value => {
    observed.push(value);
    return 999; // bị bỏ qua; không đổi giá trị downstream
  })
);

output$.subscribe(value => console.log(value)); // 10, 20, 30
console.log(observed);                          // [10, 20, 30]
```

Ở đây `tap` *có side effect* vì thêm phần tử vào mảng `observed` bên ngoài. Phần `return 999` không có ý nghĩa đối với dữ liệu Observable. Nếu mục đích là thêm 999 vào mỗi số, cần viết `map(value => value + 999)`.

### 2.2. `tap` không ngăn mutation

Đây là lỗi khó phát hiện: `tap` giữ tham chiếu object, nhưng có thể thay đổi nội dung object đó.

```ts
// Sai: mutate dữ liệu đầu vào, downstream nhìn thấy giá trị đã bị sửa.
const bad$ = source$.pipe(
  tap(product => { product.name = product.name.trim(); })
);

// Đúng: tạo giá trị mới bằng phép biến đổi rõ ràng.
const good$ = source$.pipe(
  map(product => ({ ...product, name: product.name.trim() }))
);
```

Với mảng, `Array.sort()` và `Array.reverse()` sửa mảng gốc. Nếu phải sắp xếp trong `map`, tạo bản sao:

```ts
map((items: readonly Product[]) =>
  [...items].sort((a, b) => a.name.localeCompare(b.name))
)
```

Điều này đặc biệt quan trọng khi Observable chia sẻ object với **Signal**, **NgRx Store** hoặc cache: mutation ngầm có thể khiến tham chiếu không thay đổi, giao diện không cập nhật như mong đợi hoặc giá trị trong store bị sửa ngoài reducer.

### 2.3. Không dùng `map` làm chỗ chứa side effect

```ts
// Khó hiểu: kết quả trả về và tác dụng phụ bị trộn vào cùng hàm.
const mixed$ = products$.pipe(
  map(products => {
    analytics.track('products_loaded', products.length);
    return products.filter(product => product.stock > 0);
  })
);

// Rõ hơn: thuần trước, quan sát sau.
const separated$ = products$.pipe(
  map(products => products.filter(product => product.stock > 0)),
  tap(available => analytics.track('products_loaded', available.length))
);
```

Hai đoạn có thể cho ra cùng danh sách, nhưng đoạn thứ hai cho người đọc biết **bước nào tính dữ liệu** và **bước nào tương tác bên ngoài**. Việc theo dõi bằng `tap` vẫn có thể lỗi hoặc bị lặp khi đăng ký nhiều lần; phần tiếp theo giải thích giới hạn này.

## 3. Side effect trong `tap` chạy lúc nào?

### 3.1. Phải có đăng ký

Việc tạo pipeline bằng `pipe(...)` **không tự chạy callback `tap`**. Callback chỉ được gọi khi luồng có subscription và nhận thông báo tương ứng. Với Observable *cold* như `of(...)` hoặc HTTP Observable thông thường của `HttpClient`, mỗi subscription thường thực thi nguồn lại từ đầu:

```ts
import { of, tap } from 'rxjs';

let calls = 0;
const values$ = of('A', 'B').pipe(
  tap(() => calls++)
);

console.log(calls); // 0: mới định nghĩa pipeline
values$.subscribe();
console.log(calls); // 2
values$.subscribe();
console.log(calls); // 4
```

Đối với nguồn *hot* như sự kiện hoặc `Subject`, nguồn có thể phát độc lập với thời điểm subscriber đến; `tap` chỉ quan sát những thông báo **mà subscription đó nhận được**. Không hiểu `tap` như một bộ đếm sự kiện toàn hệ thống.

### 3.2. Vị trí trong pipeline quyết định dữ liệu được quan sát

```ts
const result$ = http.get<Product[]>('/api/products').pipe(
  tap(raw => console.debug('Số dòng từ API:', raw.length)),
  map(rows => rows.filter(row => row.stock > 0)),
  tap(filtered => console.debug('Số dòng còn hàng:', filtered.length))
);
```

`tap` đầu thấy dữ liệu thô từ API; `tap` sau thấy dữ liệu đã lọc. Khi thêm `catchError`, `retry`, `shareReplay`, việc đặt `tap` trước hay sau cũng ảnh hưởng số lần hoặc loại thông báo quan sát được.

Ví dụ chia sẻ một nguồn cho nhiều subscriber:

```ts
import { shareReplay } from 'rxjs';

const shared$ = http.get<Product[]>('/api/products').pipe(
  tap(() => metrics.increment('http_result')), // một lần cho mỗi kết quả upstream
  shareReplay({ bufferSize: 1, refCount: true })
);

const consumer$ = shared$.pipe(
  tap(() => metrics.increment('consumer_received')) // một lần mỗi subscriber nhận
);
```

Trong lúc cùng chia sẻ một subscription nguồn, hai subscriber của `consumer$` có thể khiến `consumer_received` tăng hai lần nhưng `http_result` chỉ tăng một lần. Nếu nguồn được đăng ký lại sau đó, nó vẫn có thể tạo yêu cầu HTTP mới. Vì vậy, **không dùng `tap` như bảo đảm exactly once** cho thanh toán, ghi dữ liệu quan trọng hoặc gửi analytics bắt buộc không trùng.

### 3.3. Các thông báo `next`, `error`, `complete`

`tap` có thể nhận một observer:

```ts
const traced$ = source$.pipe(
  tap({
    next: value => console.debug('next:', value),
    error: error => console.error('error:', error),
    complete: () => console.debug('completed')
  })
);
```

| Tình huống | Callback `next` | Callback `error` | Callback `complete` |
| --- | --- | --- | --- |
| Phát giá trị thông thường | Có, mỗi lần phát | Không | Chưa |
| Nguồn phát lỗi | Chỉ với giá trị trước lỗi | Có | Không |
| Nguồn hoàn tất bình thường | Với các giá trị đã phát | Không | Có |
| Subscription bị hủy giữa chừng | Chỉ với giá trị trước khi hủy | Không | **Không** |

Nếu callback của `tap` tự throw exception, lỗi đó thường được phát xuống kênh `error` của chuỗi Observable. Vì vậy telemetry/logging có khả năng lỗi không nên được viết tùy tiện để làm hỏng luồng nghiệp vụ.

`tap({ complete })` **không** phải nơi dọn tài nguyên dùng chung cho mọi cách kết thúc. Khi cần xử lý cả hoàn tất, lỗi và hủy đăng ký, dùng `finalize`:

```ts
import { finalize, interval, take, tap } from 'rxjs';

const subscription = interval(1000).pipe(
  tap({ complete: () => console.log('Luồng hoàn tất') }),
  finalize(() => console.log('Đóng subscription'))
).subscribe();

subscription.unsubscribe();
// In: "Đóng subscription".
// Không in: "Luồng hoàn tất".
```

`finalize` cũng là side effect. Đặt nó đúng phạm vi: trong luồng HTTP riêng để theo dõi kết thúc **một request**, hoặc ngoài cùng để dọn vòng đời của **toàn pipeline**. Nó không cho biết request kết thúc vì thành công, lỗi hay bị hủy nếu không có thêm trạng thái phân biệt.

## 4. Những anti-pattern cần tránh

### 4.1. `tap` tạo `subscribe` lồng nhau

```ts
// Sai: mỗi ID tạo một đăng ký riêng, không được quản lý bởi pipeline cha.
const unsafe$ = productId$.pipe(
  tap(id => http.get<Product>('/api/products/' + id)
    .subscribe(product => cache.set(id, product)))
);
```

Hậu quả: request cũ có thể tiếp tục chạy sau khi ID mới đến, lỗi trong subscription con khó xử lý, và hủy chuỗi cha chưa chắc hủy subscription con.

Muốn chỉ giữ kết quả của ID mới nhất, đưa HTTP vào **luồng chính**:

```ts
import { switchMap } from 'rxjs';

const product$ = productId$.pipe(
  switchMap(id => http.get<Product>('/api/products/' + id)),
  tap(product => console.debug('ID đã tải:', product.id))
);
```

`switchMap` hủy đăng ký của inner Observable cũ khi ID mới phát, phù hợp tìm kiếm và chuyển trang. Hủy HTTP client không đồng nghĩa máy chủ đã hoàn tác một tác vụ ghi đang thực hiện. Nếu cần bảo đảm thứ tự gửi lệnh ghi, có thể cần `concatMap` và quy tắc nghiệp vụ khác.

### 4.2. `tap` đẩy trạng thái dẫn đến vòng lặp

```ts
// Rủi ro: theo dõi store A rồi lại sửa A trong chính luồng đó.
store.select(selectFilters).pipe(
  tap(filters => store.dispatch(filtersChanged({ filters })))
);
```

Nếu action làm selector phát lại, có thể tạo vòng phát sự kiện hoặc xử lý thừa. Thay vào đó, xác định nguồn sự thật: action do **người dùng** khởi phát dẫn tới reducer cập nhật store; selector để **đọc** trạng thái. Khi cần tác dụng phụ bất đồng bộ, dùng NgRx Effects hoặc luồng service có phạm vi rõ ràng.

Với Angular Signals, `computed()` nên chỉ tính giá trị mới; `effect()` dành cho đồng bộ/tác dụng phụ cần thiết ở ranh giới phù hợp. Không lạm dụng `effect` hoặc `tap` để chép cùng giá trị qua lại giữa hai nguồn trạng thái độc lập.

### 4.3. Lấy giá trị bằng `tap` rồi trả kết quả khác

```ts
// Sai mục đích: sẽ tiếp tục phát original DTO, không phát tên đã trim.
const wrong$ = dto$.pipe(
  tap(dto => dto.name.trim())
);

// Đúng: kết quả là tên đã trim.
const correct$ = dto$.pipe(
  map(dto => dto.name.trim())
);
```

### 4.4. Dựa vào `tap({ complete })` để tắt loading

`switchMap` có thể hủy request khi người dùng nhập mới; trong trường hợp bị hủy, callback `complete` không chạy. Tốt hơn là mô hình hóa `loading/success/error` thành **giá trị trạng thái của từng request**, rồi đưa vào Signal/Store. Nếu cần dọn tài nguyên vật lý như kết thúc một bộ đo thời gian, hãy cân nhắc `finalize`.

## 5. Ví dụ Angular: tìm kiếm sản phẩm, log bằng `tap`, render bằng Signal

Giả định ứng dụng có endpoint `GET /api/products?q=<term>` trả JSON `Product[]`. Ví dụ dùng Angular 17+ với Reactive Forms, `HttpClient`, RxJS và Signals. Trong cấu hình ứng dụng cần có router nếu sử dụng đường dẫn điều hướng khác và `provideHttpClient()` để cung cấp HTTP.

**Thiết kế trách nhiệm:**

- `FormControl.valueChanges` phát điều kiện tìm kiếm; `startWith` cấp giá trị ban đầu, `debounceTime` giảm số request, `distinctUntilChanged` bỏ truy vấn trùng liên tiếp.
- `switchMap` thay thế request cũ khi điều kiện mới xuất hiện.
- `map` và `catchError` biến phản hồi/lỗi HTTP thành **giá trị LoadState** mà template có thể đọc; `startWith` thông báo đang tải.
- `tap` chỉ ghi nhận trạng thái ra console (có thể thay bằng một telemetry service). Việc bỏ dòng `tap` không làm thay đổi dữ liệu cho template.
- `toSignal` đăng ký luồng theo vòng đời component và cung cấp giá trị hiện tại cho giao diện; `computed` chỉ tính số kết quả từ Signal.

```ts
import { Component, computed, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  tap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type LoadState =
  | { status: 'loading'; products: Product[]; message: null }
  | { status: 'success'; products: Product[]; message: null }
  | { status: 'error'; products: Product[]; message: string };

const INITIAL_STATE: LoadState = {
  status: 'loading',
  products: [],
  message: null
};

@Component({
  standalone: true,
  selector: 'app-product-search',
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm sản phẩm
      <input [formControl]="keyword" placeholder="Tên sản phẩm" />
    </label>

    @if (result().status === 'loading') {
      <p>Đang tải...</p>
    }
    @if (result().status === 'error') {
      <p role="alert">{{ result().message }}</p>
    }
    @if (result().status === 'success') {
      <p>Số kết quả: {{ resultCount() }}</p>
      <ul>
        @for (item of result().products; track item.id) {
          <li>{{ item.name }}</li>
        } @empty {
          <li>Không tìm thấy sản phẩm.</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly keyword = new FormControl('', { nonNullable: true });

  private readonly searchState$ = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(value => value.trim()),
    debounceTime(250),
    distinctUntilChanged(),
    switchMap(term =>
      this.http.get<Product[]>('/api/products', {
        params: { q: term }
      }).pipe(
        map((products): LoadState => ({
          status: 'success',
          products,
          message: null
        })),
        startWith({
          status: 'loading',
          products: [],
          message: null
        } as LoadState),
        catchError(() => of({
          status: 'error',
          products: [],
          message: 'Tải sản phẩm thất bại. Vui lòng thử lại.'
        } as LoadState))
      )
    ),
    tap(state => console.debug('Search state:', state.status))
  );

  // toSignal tự dọn subscription khi component bị destroy.
  readonly result = toSignal(this.searchState$, {
    initialValue: INITIAL_STATE
  });

  readonly resultCount = computed(() => this.result().products.length);
}
```

Với truy vấn `"ang"` còn đang chờ, người dùng đổi sang `"angular"`: sau 250 ms debounce, `switchMap` hủy đăng ký request `"ang"` và chỉ chuyển tiếp trạng thái của truy vấn mới. `tap` sẽ thấy `loading`, rồi `success` hoặc `error` của yêu cầu vẫn còn hiệu lực. Việc hủy subscription HTTP thường cho phép trình duyệt hủy yêu cầu đang chờ; không mặc định rằng công việc phía server đã bị hoàn tác.

**Chú ý về thời điểm hủy:** vì có `debounceTime(250)`, request cũ chỉ bị thay thế khi thuật ngữ mới thực sự phát ra khỏi bước debounce. Nếu cần ngăn hiển thị kết quả cũ ngay từ phím gõ đầu tiên, cần thêm cơ chế đánh dấu kết quả hết hiệu lực hoặc tín hiệu hủy từ nguồn nhập thô; không coi debounce là hủy tức thì.

**Không bắt lỗi ở ngoài cùng để tiếp tục tìm kiếm.** Trong ví dụ, `catchError` nằm **bên trong** `switchMap`, nên một lần HTTP lỗi chỉ tạo trạng thái `error` cho lần đó; FormControl tiếp tục phát thay đổi và có thể tải lần tiếp theo. Nếu `catchError` thay thế toàn bộ `searchState$` bằng `of(errorState)` ở ngoài cùng, luồng tìm kiếm thường kết thúc sau lỗi.

## 6. Khi nào nên ghi vào Signal hoặc NgRx từ `tap`?

Có những tình huống hợp lý khi một luồng Observable phải cập nhật hệ thống ngoài, nhưng cần làm rõ ai sở hữu trạng thái và vòng đời side effect.

| Tình huống | Cách tiếp cận nên cân nhắc | Lý do |
| --- | --- | --- |
| Chuẩn hóa sản phẩm trước hiển thị | `map` với hàm thuần | Kết quả nằm trong chính pipeline, dễ kiểm thử |
| Hiển thị state HTTP trong component | `map` ra `LoadState` rồi `toSignal` | Chỉ một nguồn sự thật cho dữ liệu hiển thị |
| Tính tổng/giá trị suy ra từ Signals | `computed` | Phép tính đồng bộ, không cần side effect |
| Log để chẩn đoán một subscription | `tap` | Quan sát đúng đoạn pipeline được đặt |
| Theo dõi request hoàn tất/lỗi/hủy | `tap({ error, complete })` kết hợp `finalize` | Phân biệt đúng tín hiệu và vòng đời |
| Ghi dữ liệu vào backend | Observable HTTP được kích hoạt bởi sự kiện/Effect phù hợp | Tác vụ ghi cần chính sách thứ tự, retry, hủy riêng |
| Cập nhật trạng thái chia sẻ toàn ứng dụng | NgRx actions/reducers/effects hoặc Signal Store | Có quy tắc sở hữu và kiểm soát thay đổi |
| Đồng bộ với API ngoài như analytics | `tap`/Effect ở một ranh giới được quản lý | Chủ động xử lý khả năng lặp, lỗi và unsubscribe |

Ví dụ dùng NgRx, phép biến đổi dữ liệu để trình bày có thể nằm trong selector thuần; action tạo sự kiện, reducer cập nhật state; Effects điều phối side effect như HTTP. `tap` vẫn hữu ích để ghi log ở một Effect hoặc facade, nhưng không thay thế giao thức action → reducer → selector.

Nếu một component đã dùng `toSignal(observable$)` để nhận trạng thái, thường không cần thêm `tap(value => stateSignal.set(value))` chỉ để sao chép cùng giá trị đó sang một Signal thứ hai. Sao chép trạng thái có thể tạo nguồn sự thật kép và khiến việc kiểm tra lỗi/hủy khó hơn.

## 7. Kiểm thử phép biến đổi và side effect

### 7.1. Kiểm tra `tap` không sửa kết quả, nhưng phụ thuộc subscription

Ví dụ Jasmine với Observable đồng bộ:

```ts
import { map, of, tap, toArray } from 'rxjs';

describe('pure map vs tap', () => {
  it('tap không thay đổi giá trị phát ra', () => {
    const observed: number[] = [];
    const output: number[][] = [];

    of(1, 2).pipe(
      map(value => value * 2),
      tap(value => {
        observed.push(value);
        return 1000; // giá trị này bị bỏ qua
      }),
      toArray()
    ).subscribe(values => output.push(values));

    expect(output).toEqual([[2, 4]]);
    expect(observed).toEqual([2, 4]);
  });

  it('tap chạy lại với từng subscription cold', () => {
    const trace: string[] = [];
    const events$ = of('x', 'y').pipe(
      tap(value => trace.push(value))
    );

    expect(trace).toEqual([]); // chưa subscribe
    events$.subscribe();
    events$.subscribe();

    expect(trace).toEqual(['x', 'y', 'x', 'y']);
  });
});
```

Các test này kiểm tra điều gì có thể quan sát: giá trị downstream và các lệnh ghi vào mảng bên ngoài. Test tốt không cần kiểm tra cách cài đặt operator; nó kiểm tra **hợp đồng hành vi**.

### 7.2. Kiểm thử yêu cầu cũ bị loại bằng thời gian ảo

`TestScheduler` của RxJS cho phép kiểm tra điều kiện quan trọng: khi nguồn phát truy vấn mới trước khi HTTP cũ trả, chỉ kết quả mới được chuyển tiếp.

```ts
import { switchMap, tap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('search cancellation', () => {
  it('không chuyển tiếp phản hồi của truy vấn cũ', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const logged: string[] = [];
      const query$ = hot('a--b----|', { a: 'a', b: 'ab' });
      const request = (query: string) =>
        cold('----r|', { r: query });

      const result$ = query$.pipe(
        switchMap(request),
        tap(result => logged.push(result))
      );

      // a bị hủy trước khi phát, chỉ b lúc t=7 được ghi nhận.
      expectObservable(result$).toBe('-------r|', { r: 'ab' });
    });
  });
});
```

Đoạn test trên xác nhận đầu ra bằng marble. Để kiểm tra thêm mảng `logged` sau khi scheduler flush, có thể gọi `scheduler.flush()` bên trong `run` rồi xác nhận nó bằng `expect(logged).toEqual(['ab'])`; tránh đặt phép kiểm tra sớm trước khi thời gian ảo chạy.

### 7.3. Bảng tình huống kiểm thử trạng thái

| Đầu vào/điều kiện | Dữ liệu mong đợi | Side effect mong đợi |
| --- | --- | --- |
| Observable chưa có subscription | Không có giá trị downstream | `tap` chưa chạy |
| Nguồn phát hai số; `map` nhân đôi | Giá trị mới sau biến đổi | `tap` thấy đúng giá trị tại vị trí đặt |
| Hai subscription vào nguồn cold | Mỗi subscriber nhận dữ liệu theo nguồn | `tap` thường chạy cho cả hai lượt |
| HTTP thành công | `loading` → `success` | Logger nhận trạng thái tương ứng |
| HTTP lỗi | `loading` → `error` | Logger nhận `error` dạng trạng thái; luồng vẫn nhận lần nhập sau |
| Truy vấn mới đến trước kết quả cũ | Chỉ kết quả truy vấn đang có hiệu lực | Không log `success` từ kết quả bị loại |
| Hủy subscription giữa chừng | Không phát thêm giá trị cho subscriber đó | `tap.complete` không chạy; `finalize` chạy |
| Đổi chỉ dữ liệu hiển thị trong Signal | `computed` tính lại | Không tự thực hiện HTTP hoặc analytics từ `computed` |

Trong test Angular đầy đủ, có thể phối hợp `HttpTestingController` để kiểm tra URL, query params, phản hồi thành công/lỗi, và trạng thái hiển thị. Dùng thời gian giả khi kiểm tra `debounceTime`; không để test ngủ thật.

## 8. Bài tập thực hành

Bạn xây dựng trang tìm kiếm khóa học:

- `FormControl` phát từ khóa; chuẩn hóa bằng `trim()` rồi viết thường.
- `HttpClient` gọi `GET /api/courses?q=<term>` và nhận `Course[]` với `id`, `title`, `isPublished`.
- Chỉ hiện khóa học đã xuất bản; sắp xếp theo tên tăng dần.
- Khi có danh sách hợp lệ, gửi metric `visible_count`; khi một lần tải lỗi, hiển thị lỗi và cho phép lần tìm kiếm tiếp theo.
- Dữ liệu hiển thị được đọc từ Signal; một kho NgRx (nếu có) giữ danh sách ID khóa học yêu thích.

**Yêu cầu:**

1. Đánh dấu phần nào là biến đổi thuần, phần nào là side effect.
2. Viết pipeline dùng `map` để lọc/sắp xếp mà không mutate mảng đầu vào, `tap` để ghi metric, `switchMap` để hủy tìm kiếm cũ.
3. Giải thích vì sao gọi `http.get(...).subscribe()` trong `tap` là không phù hợp.
4. Đề xuất test chứng minh metric chạy theo subscription, lỗi HTTP không làm chết chuỗi tìm kiếm và yêu cầu cũ không ghi đè kết quả mới.
5. Chỉ rõ khi nào nên để ID yêu thích trong Signal cục bộ, khi nào nên chuyển sang NgRx Store.

**Gợi ý tự đối chiếu:** `map(term => term.trim().toLowerCase())` là biến đổi nếu callback chỉ tính giá trị; `map(courses => courses.filter(...).toSorted(...))` hoặc lọc rồi `[...items].sort(...)` không mutate mảng nguồn; `tap(courses => metrics.track('visible_count', courses.length))` là side effect; `switchMap` điều phối yêu cầu mới nhất; `catchError` nằm bên trong yêu cầu khi muốn luồng nhập liệu tiếp tục hoạt động. NgRx phù hợp khi ID yêu thích cần chia sẻ bền vững và được nhiều phần của ứng dụng sử dụng; Signal cục bộ phù hợp trạng thái chỉ thuộc màn hình.

## Ghi nhớ

- **`map` tạo giá trị mới, `tap` quan sát giá trị đang đi qua.** Tác dụng phụ trong callback của `map` vẫn là tác dụng phụ dù operator mang tên `map`.
- **Không mutate dữ liệu trong `tap`.** Giữ phép biến đổi tường minh, có thể kiểm thử và tương thích cơ chế nhận biết thay đổi của Angular.
- **`tap` chạy theo subscription và vị trí trong pipeline.** Nhiều subscriber, retry hoặc chia sẻ nguồn có thể thay đổi số lần side effect được gọi.
- **`tap.complete` khác `finalize`.** Hủy luồng không tạo tín hiệu complete; dùng `finalize` khi phải xử lý unsubscribe.
- **Kết hợp RxJS, Signals và NgRx theo quyền sở hữu trạng thái.** Luồng xử lý bất đồng bộ được điều phối bằng toán tử; trạng thái hiện tại được biểu diễn bằng Signal/store; side effect có vị trí và vòng đời rõ ràng.
