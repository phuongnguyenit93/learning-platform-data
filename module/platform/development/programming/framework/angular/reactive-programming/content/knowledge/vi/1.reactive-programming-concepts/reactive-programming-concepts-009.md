# Lựa chọn công cụ theo phạm vi, vòng đời và yêu cầu kiểm thử

> **Chương:** Tư duy phản ứng  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong Angular, một tính năng có thể sử dụng đồng thời **Signals**, **RxJS** và **NgRx**. Điều cần quyết định là ai sở hữu trạng thái, nó sống bao lâu, dữ liệu thay đổi theo kiểu nào và kiểm thử nào chứng minh hành vi là đúng. Không cần chọn một công cụ duy nhất cho toàn bộ ứng dụng.

Sau bài học, người học có thể:

1. Phân biệt **giá trị trạng thái hiện tại**, **chuỗi sự kiện theo thời gian** và **quy tắc chuyển trạng thái dùng chung**.
2. Chọn nơi đặt state theo component, route/feature hoặc toàn ứng dụng; xác định thời điểm khởi tạo, hủy và reset.
3. Chọn Signals, RxJS, NgRx SignalStore hoặc NgRx Store/Effects cho tình huống phù hợp và kết hợp chúng tại ranh giới đồng bộ/bất đồng bộ.
4. Thiết kế hủy đăng ký, loại bỏ phản hồi cũ và kiểm thử state transition, thời gian, vòng đời.

## 1. Ba tiêu chí lựa chọn

### 1.1. Phạm vi: ai đọc và ai thay đổi dữ liệu?

- **Trong một component:** trạng thái mở hộp thoại, tab đang chọn, lọc danh sách đã có. Bắt đầu từ `signal` và `computed`.
- **Một nhóm component của cùng route:** bộ lọc và kết quả của trang tìm kiếm, bản nháp của một quy trình. Cân nhắc service chứa Signals hoặc NgRx SignalStore, cung cấp bởi component cha/route.
- **Nhiều route hoặc feature:** giỏ hàng, phiên làm việc, quy tắc quyền, quy trình thanh toán. Cần chủ sở hữu dùng chung: service ở cấp ứng dụng, SignalStore hoặc NgRx Store tùy nghiệp vụ.

Một state được nhiều component đọc **không tự động** cần NgRx Store. Cần xem có bao nhiêu bên ghi, việc ghi có quy tắc và thứ tự phức tạp không, có cần ghi nhận các action nghiệp vụ hay không.

### 1.2. Vòng đời: state cần tồn tại đến lúc nào?

State trong component được tạo lại cùng instance component. Service ở `providers` của component/route được quản lý bởi injector tương ứng; service `providedIn: 'root'` thường sống cùng ứng dụng. Store đăng ký ở cấp ứng dụng cũng thường tồn tại sau khi người dùng rời một màn hình.

Hãy hỏi: khi rời trang tìm kiếm rồi quay lại có cần nhớ bộ lọc? Bản nháp đặt hàng tồn tại trong một route hay nhiều route? Khi logout/đổi tài khoản, dữ liệu nào bắt buộc phải xóa? State sống quá lâu có thể gây kết quả cũ hoặc trộn dữ liệu giữa các phiên.

### 1.3. Kiểm thử: cần chứng minh điều gì?

- Input A đổi, giá trị dẫn xuất B đổi đúng: kiểm thử `computed` hoặc hàm thuần, không cần đồng hồ giả.
- Hai request chạy chồng lên nhau, kết quả cũ đến sau: kiểm thử **thời gian và hủy luồng** bằng RxJS `TestScheduler` hoặc HTTP testing.
- Chuỗi hành động phải tạo state hợp lệ: kiểm thử **reducer/transition** và selector, tách khỏi HTTP.
- Có API/router/lưu trữ: kiểm thử tích hợp tại ranh giới với dependency giả, bao gồm lỗi và dọn dẹp.

Thiết kế state càng rõ nguồn dữ liệu, sự kiện và quy tắc chuyển đổi thì các tình huống biên càng dễ tái hiện bằng test.

## 2. Vai trò của Signals, RxJS và NgRx

| Công cụ | Bản chất | Chọn khi | Trách nhiệm chính |
| --- | --- | --- | --- |
| **Angular Signals** — `signal`, `computed` | Lưu **giá trị hiện tại** và tính dẫn xuất đồng bộ; Angular theo dõi nơi đọc | UI state, lọc dữ liệu có sẵn, giá trị tính toán | Chọn phạm vi instance; không tạo state dẫn xuất trùng lặp |
| **RxJS Observable** | Chuỗi giá trị/sự kiện **theo thời gian**, có toán tử biến đổi, phối hợp, hủy | HTTP, tìm kiếm gõ liên tục, debounce, retry, WebSocket | Subscription, lỗi, thứ tự, đồng thời và hủy |
| **NgRx SignalStore** | Đóng gói state, derived state và methods theo feature/service dựa trên Signals | Feature có nhiều thao tác và cần API state rõ ràng, tái sử dụng | Scope provider, bất đồng bộ, vòng đời store |
| **NgRx Store + Effects** | State cập nhật qua action/reducer/selector; Effects điều phối I/O | Nhiều feature chia sẻ state, nhiều action nghiệp vụ, cần truy vết chuyển trạng thái | Reducer thuần, effects, concurrency, reset theo phiên |

NgRx gồm nhiều công cụ; `SignalStore` không có cùng yêu cầu kiến trúc với `Store/Effects`. Một ứng dụng dùng NgRx Store vẫn nên để trạng thái trình bày tạm thời trong component. Ngược lại, một component dùng Signals vẫn có thể gọi API qua RxJS.

~~~mermaid
flowchart TD
  A["Dữ liệu cần quản lý"] --> B{"Có thời gian, I/O hoặc nhiều sự kiện?"}
  B -->|Không| C{"Phạm vi và quy tắc thay đổi?"}
  B -->|Có| D["RxJS: phối hợp, hủy, xử lý lỗi"]
  C -->|"Một component"| E["Signal + computed"]
  C -->|"Một feature có API state"| F["Service Signals / NgRx SignalStore"]
  C -->|"Xuyên feature, nhiều action"| G["Cân nhắc NgRx Store + selectors"]
  D --> H{"Kết quả thuộc phạm vi nào?"}
  H -->|"Component / route"| I["toSignal hoặc feature state"]
  H -->|"State nghiệp vụ chung"| J["Effects + Store hay methods của SignalStore"]
~~~

Đây là đường hướng ra quyết định, không phải quy tắc tuyệt đối. Công cụ phù hợp là công cụ làm rõ luồng dữ liệu và đáp ứng yêu cầu hiện tại với ít trạng thái dư thừa nhất.

## 3. Ví dụ xuyên suốt: trang tìm kiếm sản phẩm và giỏ hàng

Giả sử người dùng gõ từ khóa để gọi `GET /api/products?q=...`; thay từ khóa phải bỏ kết quả cũ. Trang có một bộ lọc danh mục áp dụng lên kết quả đã tải. Giỏ hàng còn được dùng tại trang chi tiết và thanh toán.

Ba trách nhiệm khác nhau: **Signals** cho bộ lọc đồng bộ, **RxJS** cho truy vấn theo thời gian, **service/store dùng chung** cho giỏ hàng.

### 3.1. Giá trị đồng bộ và dẫn xuất: Signals

~~~ts
import { Component, computed, signal } from '@angular/core';

interface Product {
  id: number;
  name: string;
  category: string;
}

@Component({
  selector: 'app-product-filter',
  standalone: true,
  template: `
    <button (click)="category.set('all')">Tất cả</button>
    <button (click)="category.set('book')">Sách</button>
    <p>Số sản phẩm: {{ visibleProducts().length }}</p>
    @for (product of visibleProducts(); track product.id) {
      <p>{{ product.name }}</p>
    }
  `
})
export class ProductFilterComponent {
  readonly products = signal<Product[]>([]);
  readonly category = signal<'all' | 'book'>('all');

  readonly visibleProducts = computed(() => {
    const selected = this.category();
    return selected === 'all'
      ? this.products()
      : this.products().filter(p => p.category === selected);
  });
}
~~~

`products` và `category` là nguồn trạng thái; `visibleProducts` chỉ là **phép tính dẫn xuất**. Không cần `subscribe` hay `effect` để sao chép giá trị sang một Signal khác. Lưu cả danh sách gốc và danh sách đã lọc như hai state độc lập dễ khiến chúng mất đồng bộ.

### 3.2. Yêu cầu HTTP khi người dùng gõ: Signals kết hợp RxJS

Từ khóa “an” được gửi trước “angular” nhưng response “an” có thể trả về sau. Cần ngăn response cũ hiển thị đè response mới. Ví dụ sau dùng `switchMap` để hủy request cũ và `toSignal` để template đọc state hiện tại:

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy, Component, inject, Injectable, signal
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Observable, of, timer } from 'rxjs';
import {
  catchError, distinctUntilChanged, map, startWith, switchMap
} from 'rxjs/operators';

interface Product {
  id: number;
  name: string;
}

type SearchState =
  | { kind: 'idle'; items: Product[]; error: null }
  | { kind: 'loading'; items: Product[]; error: null }
  | { kind: 'success'; items: Product[]; error: null }
  | { kind: 'error'; items: Product[]; error: string };

@Injectable({ providedIn: 'root' })
export class ProductApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<Product[]> {
    return this.http.get<Product[]>('/api/products', {
      params: { q: query }
    });
  }
}

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input #searchBox type="search" aria-label="Tìm sản phẩm"
           (input)="query.set(searchBox.value)" />
    @if (state().kind === 'loading') { <p>Đang tìm...</p> }
    @if (state().kind === 'error') {
      <p role="alert">{{ state().error }}</p>
    }
    @if (state().kind === 'success') {
      @for (product of state().items; track product.id) {
        <p>{{ product.name }}</p>
      } @empty { <p>Không có kết quả.</p> }
    }
  `
})
export class ProductSearchComponent {
  private readonly api = inject(ProductApi);
  readonly query = signal('');

  readonly state = toSignal(
    toObservable(this.query).pipe(
      map(q => q.trim()),
      distinctUntilChanged(),
      switchMap(query => {
        if (!query) {
          return of<SearchState>({ kind: 'idle', items: [], error: null });
        }

        // Gõ từ khóa mới sẽ hủy ngay timer hoặc HTTP từ khóa trước.
        return timer(250).pipe(
          switchMap(() => this.api.search(query)),
          map(items => ({
            kind: 'success', items, error: null
          }) as SearchState),
          startWith({
            kind: 'loading', items: [], error: null
          } as SearchState),
          catchError(() => of<SearchState>({
            kind: 'error', items: [],
            error: 'Không thể tải kết quả tìm kiếm.'
          }))
        );
      })
    ),
    { initialValue: { kind: 'idle', items: [], error: null } as SearchState }
  );
}
~~~

Diễn giải:

1. `query` là state của input; `toObservable` đưa các thay đổi vào RxJS.
2. `distinctUntilChanged` loại giá trị liên tiếp giống nhau sau khi `trim`.
3. `switchMap` **ngoài** hủy luồng tìm kiếm trước ngay khi từ khóa mới xuất hiện. `timer(250)` trì hoãn HTTP 250 ms; lần gõ tiếp theo hủy cả timer đang chờ.
4. `startWith` tạo state `loading`; `catchError` nằm **trong luồng con** đổi lỗi HTTP thành state `error` mà không làm luồng nhập từ khóa kết thúc.
5. `toSignal` cung cấp state mới nhất cho template và tự dọn subscription theo `DestroyRef` của component trong ngữ cảnh injection này.

**Lưu ý thời điểm hủy:** nếu đặt `debounceTime(250)` trước `switchMap` gọi HTTP, yêu cầu cũ chỉ được hủy khi giá trị mới đi qua debounce. Trong ví dụ, `switchMap` bao quanh `timer` và HTTP, nên hủy ngay khi nguồn phát giá trị mới. Cả hai cách đều có thể dùng nếu đã xác định đúng yêu cầu.

Unsubscribe `HttpClient` thường hủy yêu cầu đang chờ **ở client**; điều đó không bảo đảm server hoàn tác tác vụ đã nhận. Đặc biệt với thao tác ghi, cần cơ chế idempotency/xác nhận ở phía server nếu nghiệp vụ yêu cầu.

### 3.3. Giỏ hàng nhiều route: state dùng chung và quy tắc nghiệp vụ

Với giỏ hàng nhỏ, service chứa Signals hoặc NgRx SignalStore có thể đủ. Khi nhiều feature phát action và cần reducer thuần, selector, Effects để phối hợp API, NgRx Store trở nên phù hợp. Ví dụ phần state thuần của giỏ hàng:

~~~ts
import {
  createAction, createFeatureSelector, createReducer,
  createSelector, on, props
} from '@ngrx/store';

interface CartState {
  quantities: Record<number, number>;
}

export const initialCartState: CartState = { quantities: {} };

export const addToCart = createAction(
  '[Product Page] Add To Cart',
  props<{ productId: number }>()
);

export const cartReducer = createReducer(
  initialCartState,
  on(addToCart, (state, { productId }) => ({
    ...state,
    quantities: {
      ...state.quantities,
      [productId]: (state.quantities[productId] ?? 0) + 1
    }
  }))
);

export const selectCartState =
  createFeatureSelector<CartState>('cart');

export const selectCartCount = createSelector(
  selectCartState,
  cart => Object.values(cart.quantities)
    .reduce((count, quantity) => count + quantity, 0)
);
~~~

Reducer không gọi HTTP, không sửa state cũ và cho kết quả xác định từ state + action. Cần đăng ký feature đúng khóa `cart` (ví dụ qua `provideStore()` và `provideState('cart', cartReducer)`); component dispatch `addToCart({ productId })` và chọn `selectCartCount`. Khi đồng bộ giỏ với server, lớp side effect như NgRx Effects gọi API rồi phát action kết quả, không đưa I/O vào reducer.

Không đưa state tạm như “ô gợi ý đang mở” vào store toàn cục chỉ vì ứng dụng đã cài NgRx.

## 4. Phạm vi cấp phát và quản lý vòng đời

| Chủ sở hữu | Thời gian tồn tại | Cách dọn dẹp/điều cần xác nhận |
| --- | --- | --- |
| Signal trong component | Cùng instance component | Signal tự nó không có subscription RxJS; không giữ tham chiếu component sau khi hủy |
| Service ở component `providers` | Theo injector component/cây con | Chọn đúng nơi cung cấp service để không chia sẻ ngoài ý muốn |
| Service/SignalStore ở route `providers` | Theo injector route và cấu hình router | Xác nhận hành vi điều hướng và route reuse thực tế |
| Service `providedIn: 'root'` | Thường theo ứng dụng | Reset dữ liệu nhạy với phiên khi logout/đổi tài khoản |
| Observable qua `AsyncPipe` | Khi view đăng ký | Pipe tự hủy subscription khi view bị hủy/nguồn đổi |
| Observable chuyển bằng `toSignal` | Khi `toSignal` được tạo | Mặc định tự cleanup theo injection context; không tạo `toSignal` lặp trong template |
| `subscribe` thủ công | Từ khi đăng ký | Dùng `takeUntilDestroyed` hoặc sở hữu subscription có quy tắc |
| NgRx Store/Effects cấp ứng dụng | Thường theo ứng dụng | Unsubscribe HTTP khác với xóa state store; cần reset tường minh |

Ví dụ subscription thủ công với vòng đời rõ ràng:

~~~ts
import { Component, DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { fromEvent } from 'rxjs';

@Component({ selector: 'app-keyboard-listener', template: '' })
export class KeyboardListenerComponent {
  private readonly destroyRef = inject(DestroyRef);

  startListening(input: HTMLInputElement): void {
    fromEvent<KeyboardEvent>(input, 'keydown')
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(event => {
        if (event.key === 'Escape') input.blur();
      });
  }
}
~~~

`startListening` là phương thức bình thường, vì vậy truyền `DestroyRef` tường minh; không giả định nó đang chạy trong injection context. Nếu state dùng trực tiếp ở template, `AsyncPipe` hoặc `toSignal` thường giúp loại bỏ nhu cầu `subscribe` thủ công.

Phải phân biệt ba hành vi: **ngừng quan sát** (unsubscribe), **bỏ kết quả cũ** (switch/cancel theo ngữ nghĩa) và **xóa state đã lưu** (reset nghiệp vụ). Chúng không thay thế cho nhau.

## 5. Chọn toán tử RxJS theo ý nghĩa nghiệp vụ

`switchMap` phù hợp với “chỉ giá trị mới nhất còn có ý nghĩa”, nhưng không phải mọi yêu cầu HTTP đều có thể bị bỏ.

| Toán tử | Khi sự kiện mới đến trong lúc việc cũ chưa xong | Tình huống hợp lý | Lỗi có thể gây ra khi chọn sai |
| --- | --- | --- | --- |
| `switchMap` | Hủy subscription việc cũ, chuyển sang việc mới | Tìm kiếm, xem chi tiết theo ID đang chọn | Bỏ theo dõi một thao tác ghi vẫn cần hoàn tất |
| `concatMap` | Xếp hàng và xử lý lần lượt | Ghi thay đổi cần giữ đúng thứ tự | Hàng đợi kéo dài, phản hồi chậm |
| `mergeMap` | Chạy các việc đồng thời | Tải các tài nguyên độc lập | Phản hồi đến không đúng thứ tự, có thể xung đột state |
| `exhaustMap` | Bỏ qua sự kiện mới trong khi việc hiện tại còn chạy | Chống gửi nhiều lần một biểu mẫu thanh toán | Bỏ qua lần thao tác mới nếu sản phẩm thực sự cần nhận lần đó |

Với nút “Xác nhận thanh toán”, `switchMap` có thể hủy việc **theo dõi** lần nhấn thứ nhất khi người dùng nhấn lần hai, dù server vẫn đang xử lý. `exhaustMap` thường thích hợp để chặn submit chồng lấn, kết hợp khóa idempotency ở server để ngăn giao dịch trùng.

Trong NgRx Effects, flattening operator cũng mang ý nghĩa nghiệp vụ. Ví dụ hai action tải chi tiết cho hai sản phẩm khác nhau không nhất thiết phải triệt tiêu nhau. Nếu đặt một `switchMap` chung trên mọi action `loadDetail`, tải sản phẩm B có thể hủy tải sản phẩm A. Trước khi viết effect, cần xác định chính xác quy tắc: **mới nhất toàn bộ**, **mới nhất theo từng ID**, **xếp hàng** hay **chạy song song**.

Một số operator khác cần cân nhắc:

- `debounceTime` trì hoãn phát sự kiện đến khi nguồn yên lặng một khoảng thời gian; thường dùng khi gõ tìm kiếm.
- `distinctUntilChanged` tránh xử lý lại các giá trị liên tiếp giống nhau; với object cần hàm so sánh thích hợp.
- `catchError` chuyển lỗi thành giá trị có thể hiển thị hoặc phục hồi. Vị trí đặt operator quyết định luồng ngoài còn sống hay không.
- `shareReplay` có thể chia sẻ/cache kết quả cho nhiều subscriber, nhưng phải tính đến `refCount`, thời gian lưu và cách làm mới dữ liệu. Không mặc định mọi API đều cần cache.

## 6. Thiết kế state và kế hoạch kiểm thử

### 6.1. Biểu diễn trạng thái loại trừ nhau

Ba boolean `loading`, `hasError`, `hasData` có thể cùng mang giá trị vô lý. Hãy dùng một kiểu state phân biệt khi các trạng thái không thể đồng thời xuất hiện:

~~~ts
type LoadState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; data: T }
  | { status: 'error'; message: string };
~~~

Nếu cần giữ dữ liệu cũ trong khi làm mới, biểu diễn rõ trường hợp `refreshing` có `data`. Đừng ngầm để dữ liệu cũ trong state `loading` rồi bắt test đoán ý nghĩa của nó.

### 6.2. Kiểm thử Signals: quan sát chuyển đổi đồng bộ

Hàm dẫn xuất từ Signals có thể kiểm thử trực tiếp:

~~~ts
import { computed, signal } from '@angular/core';

it('cập nhật tổng số lượng khi giỏ hàng thay đổi', () => {
  const quantities = signal([1, 2]);
  const count = computed(() =>
    quantities().reduce((total, n) => total + n, 0)
  );

  expect(count()).toBe(3);
  quantities.set([1, 2, 4]);
  expect(count()).toBe(7);
});
~~~

Ở đây không cần HTTP giả, router hay đồng hồ mô phỏng. Khi kiểm thử component có Angular `effect`, render hoặc change detection, hãy để các tác vụ Angular chạy đến điểm ổn định trước khi assert. Không mặc định mọi side effect của `effect` chạy đồng bộ ngay sau `set`.

### 6.3. Kiểm thử RxJS: race condition bằng thời gian ảo

RxJS `TestScheduler` cho phép mô phỏng hai truy vấn cạnh tranh mà không đợi thời gian thật:

~~~ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs/operators';

it('chỉ phát kết quả của truy vấn mới nhất', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ hot, cold, expectObservable }) => {
    const queries$ = hot('a--b------|', {
      a: 'an',
      b: 'angular'
    });

    const result$ = queries$.pipe(
      switchMap(query => query === 'an'
        ? cold('-----x|', { x: 'kết quả cũ' })
        : cold('--y|', { y: 'kết quả mới' }))
    );

    expectObservable(result$).toBe('-----y----|', {
      y: 'kết quả mới'
    });
  });
});
~~~

Truy vấn thứ hai xuất hiện trước khi Observable đầu tiên kịp phát `x`; vì thế kỳ vọng chỉ có `y`. Bài test chứng minh **kết quả cũ không được phát ra**. Để kiểm tra HTTP cụ thể bị unsubscribe/hủy đúng lúc, cần thêm kiểm thử tại biên HTTP.

Trong Angular, dùng `provideHttpClient()` và `provideHttpClientTesting()` trong `TestBed`, rồi điều khiển phản hồi bằng `HttpTestingController` (`expectOne`, `flush`, `verify`). Với chức năng tìm kiếm ở mục 3, tối thiểu kiểm thử:

1. Từ khóa rỗng không gọi HTTP; state là `idle`.
2. Hai lần gõ sát nhau: HTTP/timer cũ được hủy, chỉ kết quả mới được hiển thị.
3. HTTP lỗi chuyển state sang `error`; lần nhập tiếp theo vẫn tìm kiếm được.
4. Component bị hủy khi HTTP còn chờ: subscription được dọn dẹp.

Chủ động kiểm soát thời gian ảo hoặc đồng hồ giả; không để unit test phụ thuộc server thật hay `setTimeout` thực.

### 6.4. Kiểm thử NgRx: reducer, selector và effects

Reducer thuần có thể được kiểm tra bằng action và state mẫu:

~~~ts
it('thêm sản phẩm hai lần tăng số lượng lên hai', () => {
  const once = cartReducer(
    initialCartState,
    addToCart({ productId: 42 })
  );
  const twice = cartReducer(
    once,
    addToCart({ productId: 42 })
  );

  expect(twice.quantities[42]).toBe(2);
  expect(initialCartState.quantities[42]).toBeUndefined();
});
~~~

Kiểm thử selector bằng state đầu vào mẫu và output mong đợi. Kiểm thử Effects bằng luồng action và API giả để xác nhận action thành công/thất bại, hủy/xếp hàng và retry theo yêu cầu. Nếu muốn kiểm thử component dispatch/select, có thể dùng mock store và mock selector tương thích phiên bản NgRx của dự án.

Với SignalStore, tạo instance thông qua `TestBed`, kiểm thử các public methods, computed state và giả lập dependency bất đồng bộ. Không cần đi qua template khi logic thực sự nằm trong store.

### 6.5. Bảng ghép yêu cầu với phép kiểm thử

| Yêu cầu | Điểm cần xác nhận | Mức kiểm thử phù hợp |
| --- | --- | --- |
| Tab đổi làm danh sách lọc đổi | Input state → giá trị computed | Unit test Signals |
| Gõ nhanh không thấy kết quả cũ | Trình tự phát, unsubscribe, kết quả cuối | RxJS TestScheduler + HTTP test |
| Rời trang không còn subscription | Hủy view/injector/DestroyRef | Angular component/service integration |
| Thêm hàng có quy tắc số lượng | State trước + action → state sau | Reducer/SignalStore unit test |
| API thất bại rồi thử lại | Error state không kết thúc luồng thao tác | Effect/service integration |
| Logout không giữ dữ liệu người cũ | Reset các state dài hạn | Integration theo flow phiên |

## 7. Ma trận quyết định nhanh

| Tình huống | Công cụ nên bắt đầu | Phạm vi/vòng đời |
| --- | --- | --- |
| Tab, popup, lọc mảng đã tải | `signal` + `computed` | Component |
| Gõ từ khóa rồi tìm kiếm HTTP, hủy yêu cầu cũ | Signal đầu vào + RxJS + `toSignal` | Component/route |
| Bảng dữ liệu dùng chung giữa các component một route | Service Signals hoặc SignalStore | Route/feature |
| Giỏ hàng đơn giản dùng trên nhiều route | Service root hoặc SignalStore | Ứng dụng; reset theo phiên |
| Quy trình đặt hàng nhiều bước, nhiều nguồn phát action | NgRx Store + Selectors + Effects | Feature/toàn ứng dụng |
| WebSocket, retry, buffering, kết hợp nhiều sự kiện | RxJS rồi đưa giá trị vào nơi giữ state thích hợp | Theo chủ sở hữu subscription |

“Nên bắt đầu” là lựa chọn ít cấu trúc nhất đáp ứng đúng ràng buộc. Khi tính năng lớn lên, hãy nâng cấp **ranh giới sở hữu state thực sự cần chia sẻ**, không cần chuyển toàn bộ UI state sang một store chỉ để thống nhất công nghệ.

## 8. Những lỗi thiết kế dễ gặp

1. **Đưa state tạm lên toàn cục:** dialog đóng rồi mở lại vẫn thấy dữ liệu cũ vì state sống lâu hơn ý định.
2. **Dùng `effect` để đồng bộ hai signal có thể tính từ nhau:** tạo hai nguồn sự thật. Dùng `computed` cho dữ liệu dẫn xuất thuần.
3. **`subscribe` lồng nhau hoặc đăng ký nhiều lần:** khó xử lý lỗi/hủy và có thể tạo nhiều side effect. Dùng toán tử flattening và xác định số lần gọi đăng ký.
4. **Đặt `catchError` ngoài luồng HTTP con:** observable tìm kiếm có thể kết thúc sau lỗi đầu tiên; những lần gõ sau không còn được xử lý.
5. **Nhầm unsubscribe và xóa state:** hủy request không làm trống store đã cập nhật.
6. **Cache không có chiến lược vô hiệu hóa:** `shareReplay`/service cấp ứng dụng có thể giữ dữ liệu lâu hơn yêu cầu.
7. **Dùng `switchMap` cho lệnh ghi quan trọng:** client ngừng theo dõi nhưng server có thể vẫn thực hiện; cần quy tắc đồng thời và idempotency.
8. **Chỉ test happy path:** bỏ qua loading, lỗi, response đến không đúng thứ tự, route bị hủy, logout và chuyển người dùng.

## 9. Bài tập vận dụng

**Bối cảnh:** ứng dụng bán sách có màn hình tìm sách, chi tiết sách và thanh toán. Gõ từ khóa gửi HTTP sau 300 ms; trang chi tiết hiển thị sách theo `bookId` của route. Giỏ hàng phải giữ khi chuyển giữa ba màn hình nhưng phải xóa khi logout.

**Yêu cầu:**

1. Chọn nơi đặt state cho tab đang chọn, từ khóa tìm kiếm, kết quả tìm kiếm, sách đang xem và giỏ hàng. Giải thích phạm vi và vòng đời từng loại.
2. Nêu cách ngăn phản hồi tìm kiếm cũ ghi đè kết quả mới; chọn toán tử cho nút xác nhận thanh toán và giải thích.
3. Thiết kế ít nhất bốn ca kiểm thử, gồm một ca về thời gian, một ca về vòng đời và một ca về chuyển trạng thái nghiệp vụ.

**Gợi ý tự đối chiếu:**

- Tab thuộc component và dùng Signal; từ khóa là Signal; luồng chờ/tìm kiếm dùng RxJS; kết quả có thể được đưa về `toSignal`. Chi tiết sách gắn với `bookId` và route, không mặc định đưa vào store toàn cục.
- Giỏ hàng cần một chủ sở hữu dùng chung qua các route (service/SignalStore hoặc NgRx Store), cùng thao tác reset khi logout. Chỉ nâng lên NgRx Store khi lợi ích reducer, selector và action/effect xứng đáng với độ phức tạp.
- Tìm kiếm dùng `switchMap` để bỏ yêu cầu trước; xác nhận thanh toán thường cân nhắc `exhaustMap` để tránh hai submit chồng nhau và có idempotency ở server.
- Test nên bao gồm: gõ hai từ khóa nhanh; HTTP lỗi rồi tìm tiếp; rời route khi request còn chờ; thêm cùng sách hai lần; logout xóa giỏ; nhấn thanh toán liên tục khi request chưa kết thúc.

**Nguyên tắc vận dụng:** đặt state ở phạm vi nhỏ nhất đáp ứng nhu cầu chia sẻ; dùng công cụ xử lý thời gian khi thời gian thực sự ảnh hưởng kết quả; xác định rõ sự kiện nào được hủy, xếp hàng hoặc chạy song song; rồi kiểm thử chính các quy tắc đó. Khi **phạm vi – vòng đời – kiểm thử** nhất quán, Signals, RxJS và NgRx bổ sung cho nhau mà không làm kiến trúc rối hơn cần thiết.
