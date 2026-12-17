# Phân biệt dữ liệu hữu hạn với luồng tồn tại lâu dài

Trong Angular, cùng là `Observable` nhưng một lời gọi HTTP và một nguồn sự kiện từ biểu mẫu có cách hoạt động rất khác nhau. `HttpClient.get()` thông thường phát phản hồi rồi hoàn tất; `FormControl.valueChanges` có thể tiếp tục phát mỗi khi người dùng nhập; `Router.events` tiếp tục phát sự kiện qua nhiều lần chuyển trang. Nếu coi tất cả Observable như các “giá trị trả về một lần”, ứng dụng dễ bị treo khi chờ completion, giữ subscription không cần thiết hoặc để kết quả của request cũ ghi đè kết quả mới.

Bài học thuộc chủ đề **Mô hình luồng dữ liệu** của mô-đun **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và sự kiện trong Angular bằng **Signals, RxJS và NgRx**, phối hợp xử lý đồng bộ/bất đồng bộ, quản lý đăng ký, hủy request và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là nhận diện **nguồn hữu hạn** và **luồng tồn tại lâu dài**, rồi chọn vòng đời tiêu thụ phù hợp.

Sau bài này, bạn cần giải thích được vì sao:

- Một Observable có thể phát nhiều giá trị mà vẫn **hữu hạn**, hoặc chỉ phát rất ít nhưng vẫn **chưa hoàn tất**.
- `complete`, `error` và `unsubscribe` là ba cơ chế kết thúc/thu hồi khác nhau.
- Nguồn lâu dài như `valueChanges` có thể kích hoạt **nhiều request hữu hạn**, khiến toàn bộ pipeline vẫn lâu dài.
- `Signals` lưu **giá trị hiện tại**, còn RxJS duy trì **quan hệ với các sự kiện theo thời gian**; NgRx giúp quy định nơi sở hữu trạng thái và cách cập nhật.
- Việc chọn `AsyncPipe`, `toSignal`, `takeUntilDestroyed` hay toán tử hủy request phải dựa trên vòng đời thật của nguồn và nơi tiêu thụ.

## 1. Hai khái niệm cốt lõi: emission và completion

Trong RxJS, một `Observable<T>` có thể gửi cho từng subscriber ba loại thông báo:

1. `next(value)`: phát một giá trị; có thể xảy ra không lần nào, một lần hoặc nhiều lần.
2. `complete()`: báo nguồn **hoàn tất bình thường**; sau đó không còn `next` hoặc `error` cho subscription ấy.
3. `error(reason)`: báo nguồn **thất bại**; sau đó subscription ấy cũng không nhận thêm giá trị.

`complete` và `error` là hai tín hiệu kết thúc loại trừ nhau. Một luồng cũng có thể không phát tín hiệu kết thúc nào nếu nguồn được thiết kế để lắng nghe sự kiện liên tục. **Không nhận sự kiện một thời gian dài không có nghĩa là nguồn đã hoàn tất.**

### Dòng thời gian minh họa

~~~text
Thời gian ---------------------------------------------------------->

of('A', 'B')       (AB|)
HTTP GET               ----response|
valueChanges      ---a------b-------------c-----------...
interval(1000)    -0---1---2---3---4---5---6--------...
interval + take(3)
                  -0---1---2|
Nguồn bị lỗi      ----a-------#
~~~

Trong sơ đồ: mỗi chữ hoặc số là một lần `next`, dấu `|` chỉ `complete`, dấu `#` chỉ `error` và dấu `...` nghĩa là có thể tiếp tục phát. Các khoảng cách chỉ mang ý nghĩa minh họa, không đại diện cho thời gian chính xác của RxJS.

**Luồng hữu hạn** (*finite stream*) là luồng có kết thúc theo hợp đồng xử lý, thường bằng `complete` sau một số sự kiện, nhưng cũng có thể kết thúc bằng `error`. Một nguồn “hữu hạn” không có nghĩa chắc chắn thành công; một HTTP request vẫn có thể thất bại hoặc bị hủy.

**Luồng tồn tại lâu dài** (*long-lived stream*) là luồng được thiết kế để tiếp tục quan sát sự kiện trong một khoảng sống rộng, chẳng hạn suốt vòng đời component, route, service hoặc ứng dụng. Nó thường **không có thời điểm `complete` tự nhiên** trong lúc consumer đang hoạt động, dù về thực tế kết nối có thể bị đóng, báo lỗi hoặc bị chủ động dừng.

Cần tách ba câu hỏi:

| Câu hỏi | Ví dụ | Ý nghĩa |
|---|---|---|
| Có bao nhiêu lần `next`? | `of(1, 2, 3)` phát ba lần | **Số lượng giá trị**, không tự quyết định nguồn còn sống hay không |
| Nguồn có tự `complete` không? | `interval(1000)` mặc định không tự hoàn tất | **Hợp đồng kết thúc** của nguồn |
| Subscriber sẽ nghe đến khi nào? | Component bị hủy trước khi request trả về | **Vòng đời đăng ký** do consumer hoặc toán tử quyết định |

Đó là lý do không nên đồng nhất “dữ liệu hữu hạn” với “một giá trị”, hoặc “luồng lâu dài” với “vô hạn số sự kiện”. Một nguồn sự kiện có thể chỉ phát đúng một lần trong cả phiên nhưng vẫn luôn mở để chờ lần tiếp theo.

## 2. Quan sát bằng các ví dụ RxJS nhỏ

~~~typescript
import { EMPTY, interval, of, take } from 'rxjs';

// Hữu hạn: phát 3 giá trị rồi complete.
of('A', 'B', 'C').subscribe({
  next: value => console.log('value', value),
  complete: () => console.log('done'),
});

// Hữu hạn: không phát giá trị nhưng complete ngay.
EMPTY.subscribe({
  complete: () => console.log('empty completed'),
});

// interval gốc tồn tại lâu dài.
// take(3) biến pipeline quan sát thành luồng hữu hạn.
interval(1_000).pipe(take(3)).subscribe({
  next: value => console.log(value), // 0, 1, 2
  complete: () => console.log('3 values received'),
});
~~~

`interval(1_000)` nguyên bản được thiết kế để tiếp tục tạo giá trị. Toán tử `take(3)` giới hạn **subscription ở phía sau**: sau giá trị thứ ba, nó phát `complete` và unsubscribe phía nguồn. Như vậy, đặc tính “hữu hạn” còn phụ thuộc vào **pipeline cụ thể**, không chỉ vào API tạo Observable.

Ngược lại, `Subject` có thể tồn tại lâu dài nhưng chủ sở hữu vẫn gọi `complete()` khi công việc kết thúc:

~~~typescript
import { Subject } from 'rxjs';

const status$ = new Subject<string>();

status$.subscribe({
  next: status => console.log(status),
  complete: () => console.log('Không còn trạng thái mới'),
});

status$.next('started');
status$.next('finished');
status$.complete();
~~~

Đừng suy từ tên loại nguồn rằng nó chắc chắn sống mãi hoặc chắc chắn hoàn tất. Điều cần tìm là **hợp đồng phát và kết thúc** của nguồn cùng điều kiện teardown của consumer.

### Synchronous và asynchronous không phải tiêu chí phân biệt

`of(1, 2, 3)` thường phát và hoàn tất **đồng bộ** ngay khi subscribe. `HttpClient.get()` bình thường phát **bất đồng bộ** sau khi mạng trả lời rồi hoàn tất. Cả hai đều hữu hạn. `signal()` là cách đọc giá trị hiện tại đồng bộ, nhưng nó không phát một chuỗi sự kiện kết thúc bằng `complete` giống Observable.

Do đó, “đồng bộ/bất đồng bộ” và “hữu hạn/lâu dài” là các trục độc lập.

## 3. Nhận diện nguồn trong ứng dụng Angular

| Nguồn dữ liệu | Số giá trị thường gặp | Completion và vòng đời | Cách tiêu thụ phổ biến |
|---|---|---|---|
| `HttpClient.get<T>()` với chế độ response mặc định | Thường một phản hồi | Hoàn tất sau phản hồi; có thể lỗi hoặc bị unsubscribe trước | `AsyncPipe`, `toSignal`, `switchMap`, effect |
| `HttpClient` với `observe: 'events'` | Có thể nhiều sự kiện tiến độ và phản hồi | Thông thường vẫn hoàn tất khi request kết thúc | Lọc/map sự kiện, hiển thị tiến độ, xử lý lỗi |
| `of(...)`, `from(array)`, `EMPTY` | Hữu hạn, có thể 0–n | Hoàn tất theo dữ liệu đầu vào | Biến đổi đồng bộ, dữ liệu giả kiểm thử |
| `interval(1000)` | Tăng dần theo thời gian | Không tự hoàn tất nếu không thêm giới hạn | `take`, `takeUntilDestroyed`, `AsyncPipe` |
| `FormControl.valueChanges` | 0–n, tùy thao tác | Không có completion tự nhiên mà component nên trông chờ | `AsyncPipe`, `toSignal`, `takeUntilDestroyed` |
| `Router.events` | Nhiều sự kiện qua nhiều lần điều hướng | Thường sống trong vòng đời router | Lọc `NavigationEnd`, tiêu thụ theo vòng đời |
| DOM `fromEvent(element, 'click')` | 0–n, không biết trước | Sống khi còn lắng nghe; tháo listener khi unsubscribe | `AsyncPipe`, `takeUntilDestroyed` |
| WebSocket | Có thể liên tục; cũng có thể đóng/lỗi | Phụ thuộc kết nối và giao thức | Quản lý reconnect, retry/backoff, teardown |
| NgRx `Actions`, `store.select(...)` | Liên tục theo action/state mới | Thường sống cùng phạm vi Store/Effect | Effect, selector, `AsyncPipe` hoặc `selectSignal` |

**Lưu ý về HTTP:** ở chế độ trả về body/response bình thường, Observable từ Angular `HttpClient` thường là một lần phát dữ liệu rồi complete. Tuy nhiên, điều này không có nghĩa **mọi giao thức dùng HTTP** đều có cùng vòng đời: streaming, SSE hoặc một lớp chuyển đổi đặc biệt có thể đại diện cho một nguồn lâu dài. Hãy dựa trên API và cách nguồn được triển khai.

### Một lần điều hướng là hữu hạn, nhưng `Router.events` là lâu dài

Một lần chuyển trang thường tạo một chuỗi sự kiện có điểm bắt đầu và kết thúc về mặt nghiệp vụ. Tuy vậy, `Router.events` tiếp tục quan sát **những lần điều hướng sau**. Việc đạt đến `NavigationEnd` của lần điều hướng hiện tại **không khiến toàn bộ `Router.events` complete**.

Tương tự, mỗi lần thay đổi ô input là một sự kiện hữu hạn, nhưng `valueChanges` vẫn tiếp tục lắng nghe các thay đổi tiếp theo.

## 4. Completion, unsubscribe và hủy công việc: ba việc khác nhau

### Completion: nguồn tuyên bố kết thúc bình thường

Sau `complete`, RxJS đóng subscription và thực hiện teardown của nguồn. Không phải gọi `unsubscribe()` thủ công thêm cho subscription đã hoàn tất. Với `HttpClient.get()`, điều này thường xảy ra khi phản hồi thành công đã được phát.

### Error: nguồn kết thúc do lỗi

Sau `error`, subscription cũng kết thúc. Error không phải một giá trị `next` thông thường, trừ khi bạn chủ động **chuyển lỗi thành dữ liệu trạng thái** bằng `catchError`, chẳng hạn `{ status: 'error', message: '...' }`. Nếu xử lý lỗi ở cấp độ không phù hợp, cả pipeline lắng nghe sự kiện có thể kết thúc và bỏ qua các thao tác tiếp theo.

### Unsubscribe: consumer ngừng quan sát

`unsubscribe()` giải phóng quan hệ đăng ký và chạy teardown đã đăng ký. Nó **không gọi `complete()` cho observer của subscriber** theo cùng cách nguồn hoàn tất tự nhiên. Với stream từ DOM, teardown có thể tháo event listener; với `interval`, teardown dừng timer; với `HttpClient`, teardown có thể hủy request đang chờ ở client.

Một HTTP request đã gửi có thể vẫn được server xử lý sau khi phía client hủy subscription. **Hủy quan sát không đồng nghĩa hoàn tác thay đổi ở backend**. Đối với thao tác ghi dữ liệu quan trọng, cần dựa vào cơ chế nghiệp vụ như idempotency hoặc kiểm soát phiên bản dữ liệu ở server.

### `finalize` chạy trong cả ba trường hợp

~~~typescript
import { finalize, interval, take } from 'rxjs';

const subscription = interval(1_000).pipe(
  take(5),
  finalize(() => console.log('teardown'))
).subscribe(value => console.log(value));

// Nếu unsubscribe trước lần phát thứ 5:
// subscription.unsubscribe();
// finalize vẫn chạy, dù nguồn không complete bình thường.
~~~

`finalize` hữu ích để dọn tài nguyên, tắt chỉ báo loading hoặc ghi nhận kết thúc subscription; không được xem việc nó chạy là bằng chứng request thành công. Tương tự, UI không nên phân biệt thành công/thất bại chỉ bằng một cờ boolean `loading`: hãy biểu diễn `idle`, `loading`, `success` và `error` nếu nghiệp vụ cần.

## 5. Ví dụ A: HTTP hữu hạn dùng cùng vòng đời Angular view

Ví dụ component hiển thị một khách hàng theo API giả định `GET /api/customers/42`. Endpoint được giả định trả về JSON có `id` và `name`.

~~~typescript
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';

interface Customer {
  id: number;
  name: string;
}

@Component({
  selector: 'app-customer-card',
  standalone: true,
  imports: [AsyncPipe],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (customer$ | async; as customer) {
      <p>Khách hàng #{{ customer.id }}: {{ customer.name }}</p>
    } @else {
      <p>Đang tải khách hàng...</p>
    }
  `,
})
export class CustomerCardComponent {
  private readonly http = inject(HttpClient);

  readonly customer$ = this.http.get<Customer>('/api/customers/42');
}
~~~

Ứng dụng cần cấu hình `provideHttpClient()` trong providers để dùng `HttpClient`. `AsyncPipe` subscribe khi view sử dụng Observable, cập nhật template khi có dữ liệu và tự unsubscribe khi view bị hủy hoặc biểu thức Observable tham chiếu sang nguồn khác.

Vì đây là request hữu hạn, subscription bình thường sẽ complete khi phản hồi đến. Dù vậy, `AsyncPipe` vẫn hữu ích nếu người dùng rời màn hình **trước khi request kết thúc**: việc unsubscribe có thể hủy request còn chờ. Nếu API lỗi, template ví dụ chưa có giao diện báo lỗi; ứng dụng thực nên map lỗi sang trạng thái rõ ràng.

**Một điểm về số request:** Observable của `HttpClient` thường là **cold**: mỗi subscription độc lập có thể khởi tạo một request mới. Vì vậy, nếu nhiều đoạn template cùng dùng `customer$ | async`, có thể tạo nhiều subscription/request. Nên có một điểm tiêu thụ hoặc sử dụng chiến lược chia sẻ/cache có chủ đích.

## 6. Ví dụ B: `valueChanges` lâu dài, Signal giữ giá trị hiện tại

Một `FormControl` có thể thay đổi bất kỳ lúc nào trong vòng đời component. Nếu mục tiêu là hiển thị giá trị mới nhất, Angular có thể chuyển Observable này thành Signal:

~~~typescript
import { ChangeDetectionStrategy, Component, computed } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';

@Component({
  selector: 'app-filter-box',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="filter">Từ khóa lọc</label>
    <input id="filter" [formControl]="filter" />
    <p>Đang lọc: {{ keyword() || '(trống)' }}</p>
    <p>Có bộ lọc: {{ hasFilter() ? 'Có' : 'Không' }}</p>
  `,
})
export class FilterBoxComponent {
  readonly filter = new FormControl('', { nonNullable: true });

  // valueChanges có thể chưa phát lần nào ngay sau khi tạo component.
  readonly keyword = toSignal(this.filter.valueChanges, {
    initialValue: this.filter.value,
  });

  readonly hasFilter = computed(() => this.keyword().trim().length > 0);
}
~~~

Diễn tiến ở đây:

1. `FormControl` giữ giá trị và phát sự kiện qua `valueChanges` khi thay đổi.
2. `toSignal` subscribe vào luồng và cập nhật `keyword()` với giá trị mới nhất.
3. `computed` tính `hasFilter()` từ `keyword()`; template đọc trực tiếp hai Signal.
4. Khi component bị hủy, subscription do `toSignal` tạo trong injection context được Angular dọn theo vòng đời tương ứng.

Giá trị `initialValue` rất quan trọng: trước lần `next` đầu tiên, `valueChanges` chưa phát gì; nếu không cung cấp `initialValue`, `toSignal` thông thường có thể trả `undefined`. Chỉ dùng `requireSync: true` nếu nguồn **được bảo đảm phát đồng bộ trong lúc subscribe**. `FormControl.valueChanges` đơn thuần không nên được giả định có hành vi đó.

Signal chỉ giữ giá trị gần nhất. Nó không biểu diễn rõ trạng thái `complete` và `error` của Observable dưới dạng sự kiện. Nếu giao diện cần các trạng thái tải, lỗi hoặc đóng kết nối, hãy **mô hình hóa chúng thành dữ liệu trạng thái**; đừng coi một Signal đơn lẻ như nhật ký mọi sự kiện.

## 7. Ví dụ C: một luồng dài hạn chứa nhiều request hữu hạn

Đây là mô hình rất phổ biến trong Angular: người dùng nhập liên tục vào form, mỗi từ khóa kích hoạt request mới. **Nguồn ngoài** là `valueChanges` lâu dài; mỗi **nguồn bên trong** do `HttpClient.get()` tạo ra là hữu hạn.

~~~mermaid
flowchart LR
    A["FormControl.valueChanges
    luồng lâu dài"] --> B["debounceTime + distinctUntilChanged"]
    B --> C["switchMap"]
    C --> D["HTTP request A
    hữu hạn"]
    C --> E["HTTP request B
    hữu hạn"]
    C --> F["HTTP request C
    hữu hạn"]
    D -. "unsubscribe khi có query mới" .-> C
    E -. "unsubscribe khi có query mới" .-> C
    F --> G["Kết quả hoặc lỗi thành trạng thái"]
    G --> H["toSignal: trạng thái mới nhất cho UI"]
~~~

Ví dụ hoàn chỉnh dưới đây dùng API giả định `GET /api/products?q=...` trả về mảng sản phẩm:

~~~typescript
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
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
}

type SearchStatus = 'idle' | 'loading' | 'success' | 'error';

interface SearchState {
  status: SearchStatus;
  products: Product[];
  error: string | null;
}

const idleState: SearchState = {
  status: 'idle',
  products: [],
  error: null,
};

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input id="query" [formControl]="query" />

    @if (state().status === 'loading') {
      <p role="status">Đang tìm kiếm...</p>
    }
    @if (state().status === 'error') {
      <p role="alert">{{ state().error }}</p>
    }
    @if (state().status === 'success') {
      <p>{{ state().products.length }} kết quả</p>
      <ul>
        @for (product of state().products; track product.id) {
          <li>{{ product.name }}</li>
        } @empty {
          <li>Không tìm thấy sản phẩm.</li>
        }
      </ul>
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly query = new FormControl('', { nonNullable: true });

  readonly state = toSignal(
    this.query.valueChanges.pipe(
      startWith(this.query.value),
      map((value) => value.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap((value): Observable<SearchState> => {
        if (value.length === 0) {
          return of(idleState);
        }

        return this.http.get<Product[]>('/api/products', {
          params: { q: value },
        }).pipe(
          map((products): SearchState => ({
            status: 'success',
            products,
            error: null,
          })),
          startWith<SearchState>({
            status: 'loading',
            products: [],
            error: null,
          }),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              products: [],
              error: 'Không thể tải kết quả tìm kiếm.',
            })
          )
        );
      })
    ),
    { initialValue: idleState }
  );
}
~~~

Cách đọc vòng đời của đoạn code:

- `valueChanges` giữ vai trò **nguồn kích hoạt lâu dài**; `debounceTime(300)` đợi 300 ms từ lần nhập gần nhất, còn `distinctUntilChanged()` tránh gửi lại từ khóa giống hệt nhau liên tiếp sau bước chuẩn hóa.
- `switchMap` chuyển mỗi từ khóa thành **một Observable HTTP hữu hạn**. Khi từ khóa mới đi tới `switchMap`, subscription của request cũ được hủy, giúp tránh kết quả quá hạn ghi đè kết quả mới.
- `startWith` bên trong request phát trạng thái `loading`; `map` phát `success` khi có kết quả; `catchError` chuyển lỗi HTTP thành `error`. Vì lỗi được xử lý **trong luồng con**, pipeline `valueChanges` phía ngoài còn có thể xử lý lần tìm kiếm tiếp theo.
- Khi từng HTTP Observable hoàn tất, `switchMap` vẫn tiếp tục lắng nghe `valueChanges`. Vì vậy **toàn bộ pipeline vẫn sống lâu**, dù mỗi request riêng lẻ đã kết thúc.
- `toSignal` giữ trạng thái cuối để template sử dụng và tự tháo subscription khi component bị hủy.

**Chi tiết về thời điểm hủy:** `switchMap` chỉ hủy request cũ khi một giá trị mới **đi tới nó**. Trong ví dụ, từ khóa mới còn phải đi qua `debounceTime(300)`. Nếu request cũ hoàn tất trong 300 ms ấy, kết quả cũ có thể xuất hiện ngắn hạn. Nếu yêu cầu sản phẩm đòi **ẩn kết quả cũ ngay khi người dùng bắt đầu gõ**, cần thêm trạng thái “đang chỉnh sửa” ngay tại nguồn sự kiện hoặc thiết kế lại vị trí debounce/hủy.

`switchMap` thích hợp cho truy vấn **chỉ quan tâm kết quả mới nhất**. Với lệnh ghi dữ liệu như thanh toán hoặc lưu đơn hàng, việc unsubscribe request trước có thể không ngăn server xử lý lệnh ấy; cần chọn chiến lược nghiệp vụ thích hợp, chẳng hạn `exhaustMap` để tránh gửi chồng, `concatMap` để xếp hàng, cùng cơ chế chống trùng ở backend.

## 8. Ví dụ D: lắng nghe Router lâu dài với teardown tường minh

Không phải lúc nào cũng cần chuyển Observable thành Signal. Nếu subscription tạo tác động phụ bắt buộc phải thực hiện, Angular cung cấp `takeUntilDestroyed` để tự thu hồi khi ngữ cảnh bị hủy:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  OnInit,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router } from '@angular/router';
import { filter, map } from 'rxjs';

@Component({
  selector: 'app-route-tracker',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `<p>URL gần nhất: {{ latestUrl() }}</p>`,
})
export class RouteTrackerComponent implements OnInit {
  private readonly router = inject(Router);
  private readonly destroyRef = inject(DestroyRef);

  readonly latestUrl = signal('(chưa điều hướng)');

  ngOnInit(): void {
    this.router.events.pipe(
      filter(
        (event): event is NavigationEnd =>
          event instanceof NavigationEnd
      ),
      map((event) => event.urlAfterRedirects),
      takeUntilDestroyed(this.destroyRef)
    ).subscribe((url) => {
      this.latestUrl.set(url);
    });
  }
}
~~~

`Router.events` tồn tại qua nhiều lần điều hướng; `NavigationEnd` chỉ là một sự kiện trong đó. `takeUntilDestroyed(this.destroyRef)` khiến subscription **của component này** ngừng lắng nghe khi component bị hủy. Truyền `DestroyRef` tường minh giúp đoạn code dùng được cả trong `ngOnInit()`, nơi không nên giả định luôn có injection context hiện hành.

Nếu mục đích duy nhất là lấy URL mới nhất cho template, có thể viết gọn bằng `toSignal(this.router.events.pipe(...), { initialValue: ... })` ngay trong lúc khởi tạo component. Ví dụ trên chủ ý minh họa trường hợp dùng `subscribe()` và teardown tường minh.

Tránh gọi `subscribe()` mỗi lần Angular chạy change detection hoặc mỗi lần một hàm trong template được gọi. Mỗi lời gọi đó có thể mở **thêm một subscription** vào nguồn lâu dài, tạo sự kiện lặp và tăng bộ nhớ sử dụng.

## 9. Cold và hot là một trục khác với hữu hạn và lâu dài

“Cold” và “hot” mô tả **cách sản sinh/chia sẻ dữ liệu đối với nhiều subscriber**, không mô tả nguồn có tự complete hay không.

| | Có thể hữu hạn | Có thể lâu dài |
|---|---|---|
| **Cold:** mỗi lần subscribe có quá trình phát riêng | `of(...)`, một Observable `HttpClient.get()` | `interval(...)` thông thường, mỗi subscriber có timer riêng |
| **Hot:** nhiều subscriber quan sát cùng một nguồn đang hoạt động | `Subject` mà chủ sở hữu phát vài giá trị rồi complete | DOM events, WebSocket được chia sẻ, `Subject` dùng như event bus lâu dài |

Với cold HTTP, hai subscriber có thể tạo **hai request**. Với một hot `Subject`, subscriber đến muộn có thể bỏ lỡ các sự kiện đã phát. Dùng `share` hoặc `shareReplay` có thể biến việc tiêu thụ một nguồn cold thành **một nguồn chia sẻ** cho các subscriber, nhưng cần hiểu cấu hình và phạm vi sống.

~~~typescript
import { shareReplay } from 'rxjs';

// Ví dụ dùng trong service có phạm vi phù hợp:
readonly profile$ = this.http.get<Profile>('/api/profile').pipe(
  shareReplay({ bufferSize: 1, refCount: true })
);
~~~

Ở đây giả định `Profile` được khai báo trong ứng dụng và `http` đã được inject. `bufferSize: 1` giữ giá trị gần nhất cho subscriber sau; `refCount: true` cho phép nguồn được tháo khi không còn subscriber trong những trường hợp cần teardown. Với HTTP đã hoàn tất và đã cache giá trị, cơ chế giữ cache còn phụ thuộc cấu hình `shareReplay` và tuổi thọ instance của service; **cache dữ liệu lâu hay ngắn là quyết định kiến trúc**.

Với một nguồn sống lâu không có completion tự nhiên, áp dụng `shareReplay` mà không xem xét `refCount` có thể giữ subscription đến nguồn ngay cả khi view không còn ai cần. Không nên thêm `shareReplay(1)` theo thói quen cho mọi Observable.

## 10. Toán tử kết hợp có thể chờ mãi nếu hiểu nhầm vòng đời

Sự khác biệt giữa hữu hạn và lâu dài đặc biệt rõ khi kết hợp luồng.

### `forkJoin` cần mọi nguồn hoàn tất

~~~typescript
import { forkJoin } from 'rxjs';

// api.loadProfile() và api.loadPermissions():
// đều là HTTP hữu hạn, trả ít nhất một giá trị.
const initialData$ = forkJoin({
  profile: api.loadProfile(),
  permissions: api.loadPermissions(),
});
~~~

`forkJoin` chỉ phát một đối tượng kết quả sau khi **mọi nguồn thành viên đều complete**, lấy giá trị cuối của mỗi nguồn. Nó phù hợp khi cùng cần nhiều kết quả hữu hạn trước khi tiếp tục. Nếu một nguồn không bao giờ complete, `forkJoin` cũng **không phát kết quả bình thường**. Nếu một nguồn complete mà chưa từng phát giá trị, `forkJoin` cũng có thể complete mà không phát kết quả tổng hợp.

Vì vậy, không dùng trực tiếp `forkJoin([http$, router.events])` với kỳ vọng nhận kết quả sau lần điều hướng kế tiếp: `router.events` thường không complete.

### `combineLatest` quan tâm giá trị mới nhất, không đợi completion để phát

~~~typescript
import { combineLatest, map } from 'rxjs';

// filter$: luồng bộ lọc đang thay đổi.
// items$: luồng danh sách sản phẩm đang thay đổi.
const visibleItems$ = combineLatest([items$, filter$]).pipe(
  map(([items, filter]) =>
    items.filter((item) => item.name.includes(filter))
  )
);
~~~

`combineLatest` phát mỗi khi một nguồn thay đổi **sau khi tất cả nguồn đã phát ít nhất một giá trị**. Nếu một nguồn như `FormControl.valueChanges` chưa phát lần nào, kết quả có thể không xuất hiện lúc đầu; `startWith(control.value)` là một cách cung cấp giá trị ban đầu. Khi kết hợp dữ liệu thật, chọn chuỗi `startWith`/`toSignal` dựa trên giá trị ban đầu hợp lệ của domain.

### Chuyển lâu dài thành Promise có thể khiến lời gọi chờ vô hạn

- `firstValueFrom(stream$)` chờ **giá trị đầu tiên**, sau đó unsubscribe. Nếu nguồn không phát và cũng không complete, Promise có thể chờ mãi; nếu nguồn complete mà không phát, Promise mặc định reject.
- `lastValueFrom(stream$)` chờ **completion** rồi lấy giá trị cuối. Dùng trực tiếp trên nguồn lâu dài không hoàn tất có thể khiến Promise không bao giờ settle.

Khi buộc phải chuyển Observable thành Promise, hãy quy định rõ điều kiện phát, giới hạn thời gian (`timeout`) hoặc điều kiện kết thúc (`take`). Tuy nhiên, với luồng dữ liệu UI liên tục, thường nên giữ Observable/Signal thay vì cố ép nó thành Promise.

## 11. NgRx: phân biệt vòng đời event bus, selector và I/O

Trong một hệ thống có NgRx Store, một **action** là sự kiện hữu hạn tại một thời điểm; nhưng **luồng action** của Effect thường được quan sát liên tục trong suốt vòng đời Effect. Một **selector Observable** phát khi phần state được chọn thay đổi và thường sống theo Store; còn một request HTTP bên trong Effect vẫn là công việc hữu hạn.

~~~mermaid
flowchart TD
    A["Actions$
    lắng nghe lâu dài"] --> B["ofType(loadRequested)"]
    B --> C["switchMap / exhaustMap / concatMap"]
    C --> D["HTTP hữu hạn"]
    D --> E["Action: succeeded / failed"]
    E --> F["Reducer cập nhật state"]
    F --> G["selectSignal / store.select
    đọc trạng thái"]
    G --> H["Angular template"]
~~~

Trong mô hình này:

- **RxJS** điều phối action và I/O theo thời gian, quyết định có hủy request cũ, chờ theo hàng đợi hay cho phép song song.
- **NgRx Store** đặt quy tắc thay đổi state trong reducer; reducer là hàm đồng bộ và không trực tiếp quản lý vòng đời HTTP.
- **Selector** hoặc `Store.selectSignal()` giúp component lấy state hiện tại mà không tự tạo bản sao mutable.
- **NgRx SignalStore** cũng có thể lưu trạng thái bằng Signals và dùng method/RxJS để xử lý công việc bất đồng bộ. Vòng đời của một SignalStore phụ thuộc phạm vi cung cấp instance: component, route hoặc root.

Một Effect không trở thành “hữu hạn” chỉ vì mỗi action dẫn đến một request hữu hạn. Ngược lại, không cần đưa mọi trường `FormControl` thoáng qua vào global Store chỉ vì chúng phát sự kiện liên tục. Trạng thái thuộc component và nghiệp vụ dùng chung có thể có **vòng đời khác nhau**.

## 12. Những lỗi kiến trúc thường gặp

| Hiện tượng | Chẩn đoán theo vòng đời | Cách xử lý |
|---|---|---|
| Bộ đếm chạy hai lần nhanh hơn dự kiến | Mở hai subscription vào nguồn cold `interval` | Chỉ subscribe tại một nơi hoặc chia sẻ nguồn có chủ đích |
| Chuyển trang rồi vẫn nhận sự kiện từ component cũ | Subscription dài hạn không teardown | Dùng `AsyncPipe`, `toSignal`, `takeUntilDestroyed` |
| `forkJoin` với router hoặc WebSocket không có kết quả | Nguồn thành viên không complete | Dùng toán tử lấy một sự kiện có ý nghĩa rồi complete, hoặc chọn `combineLatest`/cách phối hợp phù hợp |
| UI tìm kiếm đứng hẳn sau lỗi mạng | `catchError` ngoài pipeline chính kết thúc nguồn lắng nghe | Đặt xử lý lỗi trong Observable HTTP bên trong `switchMap` |
| Kết quả tìm kiếm cũ đè kết quả mới | Request cũ chưa bị bỏ theo dõi, ví dụ `mergeMap` khi chỉ cần giá trị mới nhất | Dùng `switchMap` và xác định đúng thời điểm hủy |
| Đọc `toSignal(valueChanges)()` ra `undefined` lúc đầu | Observable chưa từng phát | Cung cấp `initialValue` hợp lệ hoặc bảo đảm phát đồng bộ |
| Promise chờ vô hạn | `lastValueFrom` chờ complete trên nguồn lâu dài | Không dùng `lastValueFrom` cho nguồn không có completion; thêm điều kiện dừng nếu thực sự cần |
| Dữ liệu bị request lại sau nhiều lần render | Tạo Observable HTTP mới hoặc nhiều `AsyncPipe` độc lập | Ổn định tham chiếu Observable, xác định điểm tiêu thụ/cache |
| Nút loading tắt nhưng không biết thành công hay lỗi | Chỉ dùng `finalize` để xác định kết quả | Mô hình hóa `loading/success/error` tường minh |

Một nguồn lâu dài **không tự nó là memory leak**. Rò rỉ xuất hiện khi subscription tiếp tục chiếm listener, timer, kết nối hoặc tham chiếu mà ứng dụng không còn cần. Ngược lại, một request hữu hạn nhưng bị treo bởi mạng hoặc thực thi bất thường vẫn có thể giữ tài nguyên lâu hơn mong muốn; cần cân nhắc timeout và hủy theo phạm vi sử dụng.

## 13. Kiểm thử vòng đời, thứ tự và teardown

Kiểm thử tốt cần xác minh cả **giá trị nhận được** và **điều kiện kết thúc**. Với RxJS, `TestScheduler` cho phép kiểm tra thời gian ảo của một luồng hữu hạn:

~~~typescript
import { TestScheduler } from 'rxjs/testing';
import { take } from 'rxjs';

describe('finite stream', () => {
  it('hoàn tất sau 2 giá trị với take(2)', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const source$ = cold('-a-b-c|');

      // Bất kể nguồn có c hay không, pipeline kết thúc ở b.
      expectObservable(source$.pipe(take(2))).toBe('-a-(b|)');
    });
  });
});
~~~

Đối với Angular, các kịch bản quan trọng cần bao phủ gồm:

| Thao tác kiểm thử | Điều cần xác nhận |
|---|---|
| Subscribe HTTP và trả response | Nhận giá trị, subscription hoàn tất |
| Component bị hủy khi HTTP đang chờ | Consumer không nhận thêm giá trị; request có thể được đánh dấu đã hủy ở client |
| `valueChanges` phát nhiều lần | State/Signal nhận giá trị gần nhất, không cần chờ `complete` |
| Component bị hủy rồi nguồn ngoài phát tiếp | Không chạy side effect của component đã hủy |
| Query A đang chờ, query B đến `switchMap` | Request A bị unsubscribe; kết quả cũ không ghi đè B |
| Request tìm kiếm báo lỗi, rồi nhập query C | Pipeline ngoài vẫn tiếp tục nhận C |
| Kết hợp `combineLatest` với input chưa phát | Chưa có kết quả trước khi đủ giá trị đầu; `startWith` xử lý được nếu cần |
| Ghép `forkJoin` với một nguồn không complete | Không kỳ vọng có tổng hợp thành công khi thiếu completion |

Trong test Angular với `HttpTestingController`, có thể chủ động kiểm soát thứ tự các request và phản hồi để xác minh hành vi khi thay đổi từ khóa. Khi kiểm thử debounce và race condition, điều khiển thời gian bằng `fakeAsync`/`tick` hoặc `TestScheduler` thay vì phụ thuộc thời gian thực. Với NgRx, kiểm thử Effect theo chuỗi action đầu vào/đầu ra và kiểm tra reducer không làm đột biến state cũ.

**Tiêu chí chấp nhận cần nói rõ:** “Chỉ hiển thị kết quả của từ khóa mới nhất” khác với “Ngừng hiển thị dữ liệu cũ ngay khi người dùng gõ”. Hai yêu cầu này cần thiết kế và kiểm thử khác nhau vì `debounceTime` có thể trì hoãn thời điểm `switchMap` hủy request trước đó.

## 14. Bài thực hành tự đối chiếu

Một trang quản lý đơn hàng có các nguồn sau:

- `loadOrders()` gọi `GET /api/orders` theo thao tác người dùng.
- `statusFilter.valueChanges` phát mỗi khi người dùng đổi trạng thái lọc.
- `router.events` phát qua nhiều lần điều hướng.
- `notificationSocket.messages$` nhận thông báo khi có đơn hàng mới.
- `store.select(selectOpenOrderCount)` phát khi số đơn đang mở thay đổi.
- `interval(1000).pipe(take(5))` dùng làm đồng hồ đếm tạm thời.

**Yêu cầu:**

1. Phân loại mỗi nguồn thành *hữu hạn* hay *lâu dài*, nêu khi nào có `complete`.
2. Chỉ ra nguồn nào cần gắn teardown với component nếu subscribe thủ công, và vì sao.
3. Nếu đổi bộ lọc sẽ gọi `loadOrders()`, toán tử nào phù hợp khi chỉ cần danh sách của bộ lọc mới nhất?
4. Có nên dùng `forkJoin([loadOrders(), notificationSocket.messages$])` để lấy “danh sách đơn cùng thông báo mới nhất” không?
5. Trạng thái nào phù hợp với Signal, trạng thái nào cần cân nhắc NgRx Store/SignalStore?
6. Viết ba kiểm thử cho các trường hợp: hủy khi rời màn hình, kết quả cũ đến muộn và stream bị lỗi.

### Gợi ý tự đối chiếu

`loadOrders()` và `interval(...).pipe(take(5))` là các pipeline hữu hạn theo thiết kế bình thường; những nguồn còn lại thường lâu dài trong phạm vi hoạt động của ứng dụng. Nếu subscribe trực tiếp vào `statusFilter.valueChanges`, `router.events` hoặc WebSocket trong component, nên gắn teardown theo vòng đời component hoặc dùng `AsyncPipe`/`toSignal`. Khi chỉ dùng kết quả mới nhất của API theo bộ lọc, `switchMap` thường phù hợp.

`forkJoin` không thích hợp để chờ một WebSocket không có thời điểm complete xác định. Có thể phối hợp kết quả hữu hạn với trạng thái thông báo mới nhất qua nguồn có giá trị ban đầu hoặc một mô hình kết hợp phù hợp nghiệp vụ. Signal thích hợp cho bộ lọc và UI state cục bộ; thông tin đơn hàng dùng chung nhiều màn hình có thể thuộc service/store có phạm vi rộng hơn, cân nhắc NgRx nếu cần điều phối nhiều nguồn cập nhật.

Ba kiểm thử trọng tâm có thể là: hủy component trước khi HTTP phản hồi; phát truy vấn B khi request A còn chạy rồi xác nhận A không cập nhật UI; giả lập HTTP thất bại rồi thử lại và xác nhận nguồn nhập liệu vẫn còn hoạt động.

## 15. Nguyên tắc ghi nhớ

Khi gặp một Observable trong Angular, hãy trả lời lần lượt:

1. **Nguồn này phát gì và có tự kết thúc không?** Một phản hồi HTTP khác với subscription lắng nghe router, form hoặc WebSocket.
2. **Ai cần dữ liệu và trong bao lâu?** Component, route, một request hay toàn ứng dụng có phạm vi sống khác nhau.
3. **Ai có quyền dừng việc lắng nghe hoặc hủy công việc cũ?** `AsyncPipe`, `toSignal`, `takeUntilDestroyed`, `take` và `switchMap` xử lý các nhu cầu khác nhau.
4. **Cần lưu giá trị hiện tại hay quan sát toàn bộ diễn tiến?** Signals biểu diễn giá trị hiện tại; RxJS điều phối sự kiện; NgRx quy định quyền sở hữu và thay đổi trạng thái chia sẻ.

Mô hình luồng dữ liệu đúng giúp một ứng dụng Angular xử lý được cả **dữ liệu hữu hạn** lẫn **sự kiện tồn tại lâu dài** mà không bỏ lỡ cập nhật, treo chờ completion hoặc giữ tài nguyên vượt quá vòng đời sử dụng.

### Tài liệu tham khảo

- [Angular — HttpClient](https://angular.dev/guide/http/making-requests)
- [Angular — RxJS interop với Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — Unsubscribing with takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop/take-until-destroyed)
- [Angular — Reactive Forms](https://angular.dev/guide/forms/reactive-forms)
- [RxJS — Observable](https://rxjs.dev/guide/observable)
- [RxJS — Subscription](https://rxjs.dev/guide/subscription)
- [NgRx — Effects](https://ngrx.io/guide/effects)

