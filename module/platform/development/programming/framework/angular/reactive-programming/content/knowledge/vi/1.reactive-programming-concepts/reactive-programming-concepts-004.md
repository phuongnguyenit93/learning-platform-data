# Vai trò của Signals, RxJS và NgRx trong ứng dụng Angular

Trong một ứng dụng Angular, thay đổi thường bắt đầu từ thao tác người dùng hoặc một sự kiện bên ngoài: gõ từ khóa, đổi bộ lọc, nhận dữ liệu HTTP, đăng nhập, thêm sản phẩm vào giỏ hàng. Vấn đề không chỉ là “nhận sự kiện” mà còn là xác định **trạng thái nào cần lưu**, **dữ liệu nào cần tính lại** và **tác vụ bất đồng bộ nào phải được phối hợp hoặc hủy**.

Ba công cụ thường xuất hiện trong kiến trúc phản ứng của Angular là **Signals**, **RxJS** và **NgRx**. Chúng có vùng trách nhiệm khác nhau và có thể phối hợp trong cùng một luồng dữ liệu:

- **Angular Signals** biểu diễn **giá trị trạng thái hiện tại** và các giá trị suy ra từ trạng thái đó. Tín hiệu phù hợp để đọc trực tiếp trong template hoặc lớp component.
- **RxJS** biểu diễn **chuỗi giá trị/sự kiện theo thời gian**. Các toán tử xử lý debounce, kết hợp nguồn, hủy luồng cũ, xử lý lỗi và điều khiển subscription.
- **NgRx** cung cấp **quy ước tổ chức trạng thái và cập nhật trạng thái** cho hệ thống lớn hơn. NgRx Store dùng action, reducer, selector và effect; NgRx SignalStore cung cấp cách xây store dựa trên Signals. NgRx không thay thế RxJS hay Signals: chính các công cụ này thường là nền tảng để nó vận hành.

## 1. Nhìn từ mô hình dữ liệu phản ứng

Giả sử xây dựng màn hình tìm sản phẩm cho một ứng dụng bán hàng:

1. Người dùng gõ từ khóa vào ô tìm kiếm.
2. Giao diện đợi một khoảng ngắn để tránh gửi request cho từng phím.
3. Khi người dùng nhập từ khóa mới, kết quả của request cũ không được ghi đè kết quả mới.
4. Giao diện thể hiện trạng thái đang tải, danh sách sản phẩm hoặc lỗi.
5. Khi người dùng thêm sản phẩm vào giỏ hàng, biểu tượng giỏ hàng ở nhiều khu vực giao diện phải cùng cập nhật.

Có ba loại câu hỏi khác nhau:

| Câu hỏi | Công cụ thường phù hợp | Ví dụ |
|---|---|---|
| “Giá trị hiện tại là gì?” | Signals | Từ khóa hiện tại, bộ lọc đang bật, số kết quả hiển thị |
| “Những sự kiện nào diễn ra, với nhịp độ và thứ tự nào?” | RxJS | Nhập liên tục, gọi HTTP, hủy request cũ, nhận thông báo qua WebSocket |
| “Ai sở hữu trạng thái chia sẻ và trạng thái được thay đổi theo quy tắc nào?” | NgRx hoặc một store/service được thiết kế rõ ràng | Giỏ hàng dùng chung, phiên người dùng, dữ liệu nghiệp vụ nhiều màn hình |

Có thể hình dung hai đường xử lý thường gặp:

~~~mermaid
flowchart TD
    A["Sự kiện người dùng"] --> B["Signal: từ khóa / bộ lọc"]
    B --> C["toObservable"]
    C --> D["RxJS: debounceTime, switchMap"]
    D --> E["API bất đồng bộ"]
    E --> F["toSignal: trạng thái kết quả"]
    F --> G["Angular template"]

    A --> H["NgRx: dispatch action"]
    H --> I["Reducer cập nhật Store"]
    I --> J["Selector / selectSignal"]
    J --> G
    H --> K["Effect xử lý I/O"]
    K --> L["API / dịch vụ ngoài"]
    L --> M["Action thành công hoặc thất bại"]
    M --> I
~~~

Sơ đồ là hai **lựa chọn tổ chức dữ liệu cho từng nhu cầu**, không có nghĩa tất cả màn hình đều phải đi qua cả hai đường. Với chức năng nhỏ, Signals kết hợp RxJS thường đủ. Khi trạng thái được nhiều tính năng cùng dùng và cần quy tắc cập nhật tập trung, NgRx trở nên hữu ích.

## 2. Signals: giữ và suy ra trạng thái đồng bộ

Một Signal là một giá trị có thể đọc ngay bằng cách gọi hàm: `count()`, `query()`. Angular theo dõi Signal được đọc trong ngữ cảnh phản ứng để biết phần dữ liệu nào cần tính lại hoặc làm mới trên giao diện.

~~~typescript
import { computed, signal } from '@angular/core';

const quantity = signal(1);       // WritableSignal<number>
const unitPrice = signal(120_000); // Đơn vị: VND

const totalPrice = computed(() => quantity() * unitPrice());

console.log(totalPrice()); // 120000
quantity.set(3);
console.log(totalPrice()); // 360000

quantity.update((current) => current + 1);
console.log(totalPrice()); // 480000
~~~

`signal()` tạo trạng thái có thể ghi bằng `set()` hoặc `update()`. `computed()` tạo giá trị suy ra, chỉ đọc, được Angular ghi nhớ kết quả và tính lại khi phụ thuộc thay đổi. Vì vậy **tổng tiền nên là một computed Signal**, thay vì tạo thêm một biến tổng tiền và tự đồng bộ nó mỗi lần số lượng thay đổi.

Trong component, việc đọc Signal trong template cho phép Angular theo dõi phụ thuộc, kể cả với chiến lược `OnPush`:

~~~typescript
import { ChangeDetectionStrategy, Component, computed, signal } from '@angular/core';

@Component({
  selector: 'app-counter',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="decrement()">−</button>
    <span>{{ count() }}</span>
    <button type="button" (click)="increment()">+</button>
    <p>Giá trị gấp đôi: {{ doubleCount() }}</p>
  `,
})
export class CounterComponent {
  readonly count = signal(0);
  readonly doubleCount = computed(() => this.count() * 2);

  increment(): void {
    this.count.update((n) => n + 1);
  }

  decrement(): void {
    this.count.update((n) => n - 1);
  }
}
~~~

### Dùng Signals đúng chỗ

Signals phù hợp cho trạng thái form cục bộ đơn giản, tab đang chọn, menu đang mở, bộ lọc giao diện và giá trị tính toán từ trạng thái có sẵn. Tuy nhiên, Signals **không tự cung cấp các toán tử thời gian** như debounce hay chuyển đổi một request mới thành thao tác hủy request cũ. Chúng cũng không tự quy định action, reducer hoặc quyền sở hữu trạng thái liên tính năng.

Một nguyên tắc quan trọng là **không đột biến mảng hoặc object tại chỗ** rồi kỳ vọng mọi phụ thuộc phản ứng nhận ra thay đổi:

~~~typescript
interface Item {
  id: number;
  name: string;
}

const items = signal<Item[]>([]);

// Tốt: trả về tham chiếu mảng mới.
items.update((oldItems) => [...oldItems, { id: 1, name: 'Angular' }]);

// Tránh: items().push(...), vì đột biến mảng cũ mà không gọi set/update.
~~~

`computed()` nên được dùng cho dữ liệu suy ra; `effect()` chủ yếu phục vụ các tác động phụ có lý do cụ thể, chẳng hạn đồng bộ trạng thái với API không phản ứng, ghi log hoặc làm việc với thư viện vẽ. Truyền dữ liệu liên tục từ Signal này sang Signal khác bằng `effect()` dễ tạo vòng lặp hoặc trạng thái lặp lại; hãy ưu tiên nguồn dữ liệu duy nhất và `computed()`.

## 3. RxJS: xử lý dòng sự kiện và công việc bất đồng bộ

`Observable<T>` mô tả một nguồn có thể phát ra **0, 1 hoặc nhiều giá trị** theo thời gian, sau đó có thể hoàn tất hoặc báo lỗi. So với Signal, Observable có thêm khái niệm subscription, completion, error và các toán tử điều phối luồng.

Ví dụ với ô tìm kiếm, người dùng có thể gõ “an”, “angu”, “angular” trong thời gian ngắn. Điều ta cần là biến chuỗi lần nhập thành một tập request có kiểm soát:

~~~typescript
import { catchError, debounceTime, distinctUntilChanged, of, switchMap } from 'rxjs';

// query$: Observable<string>
// api.search(query): Observable<Product[]>

const results$ = query$.pipe(
  debounceTime(300),          // Chờ 300 ms không có giá trị mới.
  distinctUntilChanged(),    // Bỏ các từ khóa giống nhau liên tiếp.
  switchMap((query) =>
    api.search(query).pipe(
      catchError(() => of([])) // Xử lý lỗi bên trong request.
    )
  )
);
~~~

Ví dụ trên minh họa toán tử; để đưa vào component cần xác định nguồn `query$` và cách tiêu thụ `results$`. Khi một từ khóa mới **đi qua `switchMap`**, RxJS hủy subscription của request trước đó và chỉ theo dõi request mới. Với `HttpClient` thông thường, việc unsubscribe khiến Angular cố gắng hủy yêu cầu HTTP ở phía client. Điều đó **không bảo đảm máy chủ dừng xử lý** một request đã nhận.

Các toán tử chuyển đổi luồng cấp cao không thể dùng thay nhau:

| Toán tử | Khi nguồn phát sự kiện mới mà công việc cũ chưa xong | Tình huống phù hợp |
|---|---|---|
| `switchMap` | Bỏ theo dõi luồng cũ, chuyển sang luồng mới | Tìm kiếm, lọc danh sách theo từ khóa mới nhất |
| `concatMap` | Xếp hàng, thực hiện lần lượt | Các thao tác ghi cần giữ thứ tự |
| `mergeMap` | Có thể chạy song song | Công việc độc lập, không yêu cầu thứ tự hoàn tất |
| `exhaustMap` | Bỏ qua sự kiện mới trong khi công việc hiện tại còn chạy | Chống gửi biểu mẫu hai lần liên tiếp |

**Chọn toán tử theo ngữ nghĩa nghiệp vụ.** Chẳng hạn, dùng `switchMap` cho một thao tác lưu đơn hàng có thể khiến subscription của lệnh trước bị hủy dù server vẫn ghi dữ liệu. Với công việc ghi quan trọng, cần cân nhắc tính tuần tự, chống trùng và idempotency tại API.

### Vòng đời subscription

Observable dài hạn (như `interval`, sự kiện DOM, WebSocket) cần quản lý thời điểm ngừng lắng nghe. Trong Angular, các cách phổ biến là:

- `AsyncPipe` trong template: Angular tự subscribe, cập nhật view và unsubscribe khi view bị hủy.
- `toSignal(observable$, { initialValue: ... })`: đăng ký một lần trong injection context, giữ giá trị phát ra gần nhất và tự dọn subscription khi ngữ cảnh tạo nó bị hủy.
- `takeUntilDestroyed()`: hữu ích khi thật sự cần `subscribe()` cho một tác động phụ trong component hoặc directive.

Một Observable từ `HttpClient.get()` thường tự hoàn tất sau một phản hồi, nhưng hủy subscription vẫn quan trọng với request đang chạy và các luồng không tự hoàn tất. Tránh tạo `subscribe()` mới ở mỗi lần change detection hoặc mỗi lần gọi hàm từ template.

## 4. Phối hợp Signals và RxJS trong một màn hình Angular

Ví dụ dưới đây thể hiện luồng hoàn chỉnh: **Signal giữ từ khóa**, **RxJS điều phối request**, **Signal thứ hai cung cấp trạng thái kết quả cho template**. API `GET /api/products?q=...` được giả định trả về JSON dạng `Product[]`; khi tích hợp dự án thật, thay endpoint và kiểu dữ liệu theo hợp đồng API.

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  Injectable,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  Observable,
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
  price: number;
}

interface SearchState {
  status: 'idle' | 'loading' | 'success' | 'error';
  items: Product[];
  error: string | null;
}

const initialState: SearchState = {
  status: 'idle',
  items: [],
  error: null,
};

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query },
    });
  }
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="search">Tìm sản phẩm</label>
    <input
      id="search"
      type="search"
      [value]="query()"
      (input)="onQueryInput($event)"
    />

    @if (state().status === 'loading') {
      <p role="status">Đang tìm kiếm...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().error }}</p>
    }
    @if (state().status === 'success') {
      <p>Tìm thấy {{ resultCount() }} sản phẩm.</p>
      <ul>
        @for (product of state().items; track product.id) {
          <li>{{ product.name }} — {{ product.price }} VND</li>
        } @empty {
          <li>Không có sản phẩm phù hợp.</li>
        }
      </ul>
    }
  `,
})
export class ProductSearchComponent {
  private readonly api = inject(ProductApi);

  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      map((query) => query.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((query): Observable<SearchState> => {
        if (query.length === 0) {
          return of(initialState);
        }

        return this.api.search(query).pipe(
          map((items): SearchState => ({
            status: 'success',
            items,
            error: null,
          })),
          startWith({
            status: 'loading',
            items: [],
            error: null,
          } as SearchState),
          // Bắt lỗi trong inner stream để lần nhập tiếp theo vẫn hoạt động.
          catchError(() =>
            of<SearchState>({
              status: 'error',
              items: [],
              error: 'Không thể tải sản phẩm. Hãy thử lại.',
            })
          )
        );
      })
    ),
    { initialValue: initialState }
  );

  readonly resultCount = computed(() => this.state().items.length);

  onQueryInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

Để chạy ví dụ, ứng dụng cần đăng ký `provideHttpClient()` trong cấu hình providers ở bootstrap. Đoạn code dùng cú pháp điều khiển luồng template mới của Angular (`@if`, `@for`); dữ liệu và endpoint chỉ minh họa.

Điều gì xảy ra theo thời gian?

1. Ban đầu `query() === ''`, `state()` có trạng thái `idle`.
2. Người dùng nhập một từ khóa; `toObservable(query)` chuyển trạng thái hiện tại thành Observable để áp dụng các toán tử RxJS.
3. Sau 300 ms không có giá trị mới, `switchMap` tạo request. `startWith` phát trạng thái `loading` để giao diện phản hồi ngay.
4. Nếu có một từ khóa mới đi qua chuỗi debounce và distinct, `switchMap` unsubscribe request trước rồi bắt đầu request mới.
5. Nếu API trả về dữ liệu, `map` tạo trạng thái `success`; nếu request lỗi, `catchError` tạo `error` ngay trong luồng con. Những lần tìm kiếm sau vẫn tiếp tục được.
6. `toSignal` giữ trạng thái mới nhất để template đọc bằng `state()`; `resultCount` là dữ liệu suy ra từ chính trạng thái này.

**Hai chi tiết cần lưu ý:** thứ nhất, `switchMap` chỉ hủy request cũ khi giá trị mới đi đến toán tử, tức **sau khoảng debounce** trong ví dụ. Trước thời điểm đó, request cũ vẫn có thể hoàn tất và hiển thị kết quả ngắn hạn; nếu yêu cầu nghiệp vụ là ẩn kết quả cũ ngay khi gõ, cần chủ động cập nhật UI/điều chỉnh luồng. Thứ hai, `toObservable` được xây trên cơ chế effect của Signals nên các thay đổi Signal liên tiếp trong cùng một lượt ổn định hóa có thể được gộp thành giá trị cuối; nó không phải nhật ký ghi lại từng phép `set()`.

Ví dụ giữ **một nguồn sự thật** cho trạng thái tìm kiếm tại `state` và một nguồn sự thật cho từ khóa tại `query`. Không đồng thời gán kết quả API vào nhiều biến, Subject và Store khác nhau khi không có lý do về quyền sở hữu dữ liệu.

## 5. NgRx: quy tắc cập nhật trạng thái được chia sẻ

Khi nhiều màn hình cùng đọc và sửa một trạng thái, vấn đề thường không còn là cách render mà là **kiểm soát thay đổi**: ai được sửa, sự kiện nào gây ra thay đổi, kết quả có thể kiểm thử độc lập hay không và khi lỗi mạng xảy ra thì trạng thái được phục hồi như thế nào.

**NgRx Store** dùng mô hình luồng dữ liệu một chiều:

1. **Action** mô tả sự kiện đã xảy ra, ví dụ `[Cart] Added Item`.
2. **Reducer** là hàm thuần nhận state và action để trả về state mới, không gọi HTTP.
3. **Selector** đọc hoặc suy ra một phần state cho component.
4. **Effect** nghe action, thực hiện tác động phụ như HTTP, sau đó thường phát action thành công/thất bại để reducer xử lý.

Ví dụ một tính năng giỏ hàng tối giản, tránh thêm trùng sản phẩm theo `id`:

~~~typescript
import {
  createActionGroup,
  createFeature,
  createReducer,
  on,
  props,
} from '@ngrx/store';

interface CartItem {
  id: number;
  name: string;
}

interface CartState {
  items: CartItem[];
}

export const CartActions = createActionGroup({
  source: 'Cart',
  events: {
    'Added Item': props<{ item: CartItem }>(),
    'Removed Item': props<{ id: number }>(),
  },
});

const initialCartState: CartState = { items: [] };

export const cartFeature = createFeature({
  name: 'cart',
  reducer: createReducer(
    initialCartState,
    on(CartActions.addedItem, (state, { item }) => ({
      ...state,
      items: state.items.some((existing) => existing.id === item.id)
        ? state.items
        : [...state.items, item],
    })),
    on(CartActions.removedItem, (state, { id }) => ({
      ...state,
      items: state.items.filter((item) => item.id !== id),
    }))
  ),
});
~~~

Đăng ký reducer, chẳng hạn `provideStore({ cart: cartFeature.reducer })` tại application providers. Một component có thể đọc selector dưới dạng Signal và gửi action:

~~~typescript
import { Component, inject } from '@angular/core';
import { Store } from '@ngrx/store';
import { CartActions, cartFeature } from './cart.state';

@Component({
  selector: 'app-cart-count',
  standalone: true,
  template: `
    <span>Giỏ hàng: {{ items().length }}</span>
  `,
})
export class CartCountComponent {
  private readonly store = inject(Store);

  readonly items = this.store.selectSignal(cartFeature.selectItems);

  add(item: { id: number; name: string }): void {
    this.store.dispatch(CartActions.addedItem({ item }));
  }
}
~~~

`Store.selectSignal()` cho thấy Signals và NgRx Store có thể **tương tác trực tiếp**: Store vẫn là nơi sở hữu trạng thái, Signal chỉ là cách thuận tiện để đọc giá trị chọn lọc trong Angular. Không cần sao chép selector vào một writable Signal khác rồi tự đồng bộ.

Nếu hành động “tìm kiếm” được chuyển thành một quy trình dùng chung, **NgRx Effect** có thể tiếp nhận action tìm kiếm, gọi API bằng RxJS và phát action kết quả. Những nguyên tắc `switchMap`, `catchError`, kiểm soát thứ tự và hủy request vẫn áp dụng như khi viết trong component; NgRx giúp đặt chúng ở một vị trí có trách nhiệm rõ ràng.

### NgRx SignalStore cũng là NgRx

Không nên đồng nhất **NgRx** với chỉ `@ngrx/store`. Thư viện `@ngrx/signals` có **SignalStore**, tổ chức state, computed và method theo một cấu trúc có thể cung cấp ở phạm vi component, route hoặc toàn ứng dụng.

~~~typescript
import { computed } from '@angular/core';
import {
  patchState,
  signalStore,
  withComputed,
  withMethods,
  withState,
} from '@ngrx/signals';

export const FilterStore = signalStore(
  withState({ query: '', onlyAvailable: false }),
  withComputed(({ query, onlyAvailable }) => ({
    hasFilter: computed(
      () => query().trim().length > 0 || onlyAvailable()
    ),
  })),
  withMethods((store) => ({
    setQuery(query: string): void {
      patchState(store, { query });
    },
    toggleAvailability(): void {
      patchState(store, {
        onlyAvailable: !store.onlyAvailable(),
      });
    },
  }))
);
~~~

Nếu cung cấp `FilterStore` trong `providers` của component, mỗi instance component sở hữu một store cục bộ; nếu cung cấp tại root, nhiều nơi dùng chung instance. Khi cần điều phối một loạt sự kiện bất đồng bộ, SignalStore có thể tích hợp RxJS thông qua các method phản ứng như `rxMethod`.

**Sự khác nhau cốt lõi:** `@ngrx/store` nhấn mạnh action/reducer/selector và nhật ký sự kiện có quy ước; `@ngrx/signals` nhấn mạnh cấu trúc state và method dựa trên Signals. Cả hai là lựa chọn kiến trúc, không phải bước bắt buộc với mọi form hoặc component.

## 6. Chọn công cụ theo phạm vi và vòng đời trạng thái

| Nhu cầu thực tế | Gợi ý | Lý do |
|---|---|---|
| Đếm số lượng, mở/đóng popup, lọc danh sách đã có trên client | `signal` + `computed` | Dữ liệu nhỏ, đồng bộ, thuộc một component |
| Ô tìm kiếm gọi API, debounce và bỏ request cũ | Signals cho input/view + RxJS cho request | Phân biệt giá trị hiện tại với diễn tiến theo thời gian |
| Nguồn sự kiện WebSocket, polling, hợp nhất nhiều luồng | RxJS | Có toán tử xử lý luồng, thời điểm, lỗi và subscription |
| Trạng thái cục bộ có nhiều thao tác và computed phức tạp | Service dùng Signals hoặc NgRx SignalStore | Gom state và các thao tác thành một đơn vị có trách nhiệm |
| Giỏ hàng, quyền truy cập, entity cache được nhiều tính năng dùng | NgRx Store khi độ phức tạp xứng đáng | Quy tắc cập nhật tập trung, selector, effect và kiểm thử reducer |
| Dữ liệu một API được hiển thị trong một màn hình đơn giản | RxJS với `AsyncPipe` hoặc `toSignal` | Không cần đưa mọi response vào global Store |

Bắt đầu bằng câu hỏi **“dữ liệu này thuộc về ai và sống bao lâu?”**. Một bộ lọc chỉ tồn tại trong màn hình tìm kiếm thường thuộc component hoặc route. Một giỏ hàng tồn tại xuyên qua nhiều màn hình thường thuộc service/store có phạm vi rộng hơn. Chỉ thêm NgRx Store khi lợi ích về quản trị trạng thái vượt chi phí cấu hình action, reducer, selector và effect.

Việc kết hợp cả ba không nhất thiết tăng độ phức tạp nếu ranh giới rõ ràng:

- Signals là giao diện đọc/ghi **trạng thái đồng bộ tại lớp UI**.
- RxJS là nơi xử lý **dòng thời gian và tác vụ bất đồng bộ**.
- NgRx chịu trách nhiệm **quy tắc thay đổi và sở hữu state** khi ứng dụng cần mô hình đó.

## 7. Lỗi thiết kế thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thường gặp | Hướng sửa |
|---|---|---|
| Gõ nhanh khiến kết quả cũ ghi đè kết quả mới | Nhiều HTTP subscription độc lập hoặc dùng `mergeMap` cho tìm kiếm mới nhất | Dùng một pipeline với `switchMap`, xác định rõ thời điểm hủy |
| Bị rò rỉ subscription khi chuyển route | `subscribe()` vào luồng dài hạn mà không teardown | Ưu tiên `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed()` |
| UI hiển thị giá trị cũ sau khi sửa mảng | Đột biến object/mảng mà không tạo tham chiếu mới | Dùng `signal.update()`, reducer hoặc `patchState` bất biến |
| Hai màn hình có số lượng giỏ hàng khác nhau | Duy trì hai bản sao mutable của cùng dữ liệu | Chọn một chủ sở hữu state, dùng selector hoặc Signal chỉ đọc |
| Sau một lỗi HTTP, ô tìm kiếm không phản hồi nữa | `catchError` đặt ở ngoài pipeline khiến luồng sự kiện kết thúc | Bắt lỗi trong request con thuộc `switchMap` |
| Gây cập nhật liên hoàn, khó dò vòng lặp | Dùng `effect()` để sao chép state sang state khác | Chuyển dữ liệu suy ra sang `computed()`; làm rõ source of truth |
| Từng component nhỏ đều phải tạo nhiều action/reducer | Áp đặt global Store lên mọi trạng thái thoáng qua | Dùng Signal cục bộ hoặc SignalStore phù hợp phạm vi |

Phân biệt thêm giữa **hủy subscription** và **hoàn tác nghiệp vụ**: unsubscribe HTTP không đảm bảo database transaction ở server bị hủy. Hãy xử lý yêu cầu chống trùng, kiểm tra phiên bản dữ liệu hoặc idempotency ở backend khi nghiệp vụ đòi hỏi.

## 8. Kiểm thử luồng dữ liệu

Kiểm thử nên bám vào **hành vi quan sát được**, thay vì kiểm tra một toán tử có được gọi hay không.

| Kịch bản | Kết quả cần kiểm chứng |
|---|---|
| Mở màn hình trước khi nhập | Trạng thái `idle`, chưa hiển thị lỗi |
| Nhập “angu” rồi nhập “angular” trước khi hết debounce | Chỉ từ khóa cuối đi đến HTTP |
| Request A đang chạy, từ khóa B đi qua `switchMap` | Subscription A bị hủy; kết quả từ A không được ghi đè kết quả B |
| API của B trả lỗi | Hiển thị `error`; nhập tiếp vẫn có thể thành công |
| Query chuyển thành chuỗi trắng | Trạng thái quay lại `idle`; request đang theo dõi bị hủy khi giá trị trắng tới `switchMap` |
| Dispatch `Added Item` hai lần với cùng `id` | Reducer vẫn trả danh sách không trùng; state cũ không bị đột biến |
| Component bị hủy | Subscription do `toSignal` tạo được dọn cùng injection context |

Với Signals, có thể kiểm tra trực tiếp giá trị của `signal()` và `computed()` sau `set()/update()`. Với RxJS, dùng kiểm thử theo thời gian ảo (TestScheduler/marble tests) cho debounce và các trường hợp cạnh tranh. Với API Angular, `HttpTestingController` cho phép kiểm tra request, flush dữ liệu hoặc lỗi và xác nhận request bị hủy. Với NgRx, reducer được kiểm thử như hàm thuần; effect được kiểm tra theo chuỗi action đầu vào/đầu ra và tác động lên service giả lập.

Không nhất thiết viết end-to-end test cho mọi toán tử. Trường hợp có nguy cơ sai cao nhất là **đổi từ khóa khi request cũ chưa hoàn tất**, vì đây là nơi phát sinh race condition mà kiểm thử luồng phải phát hiện.

## 9. Bài luyện tập tự đối chiếu

**Đề bài.** Một trang quản trị có ô tìm khách hàng, nút “Chỉ khách đang hoạt động” và bộ đếm số khách phù hợp. Dữ liệu được tải từ API khi đổi từ khóa; người dùng có thể gõ liên tục. Một badge ở thanh điều hướng lại hiển thị tổng số yêu cầu hỗ trợ đang mở, được nhiều màn hình dùng chung.

Hãy xác định:

1. Phần dữ liệu nào dùng `signal` hoặc `computed`?
2. Toán tử nào phù hợp để giảm số request và tránh kết quả tìm kiếm cũ thay thế kết quả mới?
3. Có cần đưa từ khóa tìm kiếm vào NgRx Store toàn ứng dụng không?
4. Khi badge số yêu cầu hỗ trợ thay đổi từ nhiều tính năng, nơi nào nên sở hữu giá trị đó?
5. Những tình huống nào phải đưa vào kiểm thử?

**Gợi ý tự đối chiếu.** Từ khóa, bộ lọc cục bộ và bộ đếm từ danh sách hiện tại có thể dùng Signals; `computed` thích hợp cho giá trị suy ra. Dòng request dùng `debounceTime`, `distinctUntilChanged` và `switchMap`, có xử lý lỗi ở request con. Từ khóa thường chỉ cần tồn tại trong màn hình; badge chia sẻ có thể đọc từ service/store ở phạm vi ứng dụng, cân nhắc NgRx khi nhiều luồng cùng sửa dữ liệu và cần quy tắc chặt chẽ. Cần kiểm thử nhập nhanh, hủy request, lỗi rồi thử lại, hủy component và các cập nhật đến từ nhiều màn hình.

## 10. Ghi nhớ và tài liệu tham khảo

Đừng chọn công cụ chỉ vì nó có thể giữ được một giá trị. Hãy chọn theo **bản chất của dữ liệu** và **quy mô phối hợp**: Signal trả lời “giá trị bây giờ là gì?”, RxJS trả lời “điều gì diễn ra theo thời gian?”, NgRx trả lời “thay đổi trạng thái được tổ chức và kiểm soát thế nào?”. Một ứng dụng Angular có thể dùng cả ba mà vẫn dễ hiểu nếu duy trì ranh giới trách nhiệm và một nguồn sự thật cho mỗi loại state.

Tài liệu chính thức để đọc sâu:

- [Angular — Signals](https://angular.dev/guide/signals)
- [Angular — Signals và RxJS interop](https://angular.dev/guide/signals/rxjs-interop)
- [Angular — Khi nào dùng effect](https://angular.dev/guide/signals/effect)
- [NgRx — Store](https://ngrx.io/guide/store)
- [NgRx — Effects](https://ngrx.io/guide/effects)
- [NgRx — SignalStore](https://ngrx.io/guide/signals/signal-store)

