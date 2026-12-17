# Thiết kế giá trị khởi tạo mà không tạo trạng thái giả

## 1. Vấn đề: “chưa có dữ liệu” không có nghĩa là “dữ liệu bằng 0”

Khi kết hợp nhiều luồng trong Angular với RxJS, một lỗi thường gặp là thêm giá trị mặc định vào mọi nguồn để giao diện hiển thị ngay. Chẳng hạn, màn hình chi tiết sản phẩm cần **giá bán** và **số lượng tồn kho** từ hai API độc lập. API giá trả về trước, API tồn kho trả về sau. Nếu tự phát `stock = 0` lúc khởi tạo, màn hình có thể hiển thị “Hết hàng” dù hệ thống **chưa biết** còn hàng hay không. Tương tự, mặc định `price = 0` có thể khiến giao diện hiển thị “Miễn phí” sai sự thật.

Điều cần mô hình hóa không phải chỉ là giá trị, mà còn là **trạng thái hiểu biết về giá trị ấy**:

- **Chưa biết / đang tải:** nguồn chưa trả lời; chưa được kết luận giá bằng 0 hoặc tồn kho bằng 0.
- **Đã có dữ liệu:** nguồn đã trả lời thành công; `0`, `false` hoặc `[]` lúc này có thể là kết quả hợp lệ.
- **Thất bại:** nguồn không trả được dữ liệu; khác với thành công có dữ liệu rỗng.
- **Không áp dụng / chưa chọn:** nghiệp vụ chưa yêu cầu tải dữ liệu; khác với đang chờ một yêu cầu đã gửi.

Trong chương **Kết hợp luồng** của module **ANGULAR_REACTIVE_PROGRAMMING**, bài này hướng dẫn cách giữ ý nghĩa đó khi dùng `combineLatest`, `withLatestFrom`, `forkJoin`, `startWith`, `BehaviorSubject`, Angular Signals và `toSignal()`. Điều này cũng giúp kiểm soát yêu cầu bất đồng bộ bị hủy và kiểm thử chuyển đổi trạng thái khi các nguồn đến theo thứ tự khác nhau.

Sau bài học, bạn cần có thể:

1. Giải thích vì sao `combineLatest` chưa phát khi một nguồn chưa có emission đầu tiên và vì sao điều này thường là hành vi đúng.
2. Phân biệt **giá trị khởi tạo có thật** với **giá trị giả được thêm chỉ để luồng chạy**.
3. Biểu diễn `loading`, `ready`, `empty`, `error` bằng kiểu TypeScript rõ ràng, tránh nhập nhằng `null`, `0` và `[]`.
4. Thiết kế một luồng tổng hợp có đầu ra hợp lệ ngay từ đầu mà vẫn không tuyên bố sai về dữ liệu API chưa đến.
5. Dùng Angular `toSignal()`/`async` pipe đúng vòng đời, kết hợp `switchMap` để tránh hiển thị phản hồi của yêu cầu cũ.
6. Viết kiểm thử thời gian ảo cho trường hợp chưa phát, phát sai thứ tự, thành công rỗng và thất bại.

## 2. Cơ chế phát giá trị đầu tiên của các toán tử kết hợp

Một luồng dữ liệu có thể phát ngay khi được đăng ký hoặc sau một khoảng thời gian. **Không có emission** chưa chắc là lỗi; đó có thể là một thông tin chính xác: nguồn chưa trả lời.

### `combineLatest` chờ tất cả nguồn có giá trị đầu tiên

`combineLatest([a$, b$])` sẽ không phát kết quả kết hợp cho tới khi **cả `a$` và `b$` đều phát ít nhất một giá trị**. Sau mốc đó, mỗi lần một nguồn phát tiếp, nó tạo kết quả mới bằng giá trị mới nhất của mọi nguồn.

```ts
import { combineLatest, Subject } from 'rxjs';

const price$ = new Subject<number>();
const stock$ = new Subject<number>();

combineLatest([price$, stock$]).subscribe(([price, stock]) => {
  console.log({ price, stock });
});

price$.next(120_000); // Chưa in: stock$ chưa phát.
stock$.next(3);       // In: { price: 120000, stock: 3 }
stock$.next(0);       // In: { price: 120000, stock: 0 }
price$.next(110_000); // In: { price: 110000, stock: 0 }
```

Mốc đầu tiên mà `combineLatest` phát chứa **hai giá trị đã thực sự được cung cấp**. Nếu muốn hiển thị trước mốc đó, giao diện có thể thể hiện `loading` hoặc `partial` thay vì tạo dữ liệu giả cho nguồn chưa phát.

```text
Thời gian         t0         t1         t2         t3
price$                       120000                110000
stock$                                  3
combineLatest$                          [120000, 3] [110000, 3]
UI                "Đang tải..."         "Có dữ liệu để hiển thị"
```

> **Phân biệt quan trọng:** Tại `t1`, ứng dụng biết giá nhưng chưa biết tồn kho; việc `combineLatest` chưa phát là tín hiệu để **chờ dữ liệu còn thiếu**, không phải lời mời mặc định tồn kho bằng 0.

### `withLatestFrom` cũng cần nguồn phụ có giá trị

`withLatestFrom(other$)` có một **luồng chính**. Nó chỉ phát khi luồng chính phát và nguồn phụ đã có giá trị mới nhất:

```ts
import { Subject, withLatestFrom } from 'rxjs';

const submit$ = new Subject<void>();
const selectedProductId$ = new Subject<string>();

submit$.pipe(withLatestFrom(selectedProductId$)).subscribe(([, id]) => {
  console.log('Gửi yêu cầu cho sản phẩm:', id);
});

submit$.next();                  // Không in: chưa có ID.
selectedProductId$.next('P02');  // Không in: submit$ chưa phát lần mới.
submit$.next();                  // In: Gửi yêu cầu cho sản phẩm: P02
```

Nếu chưa chọn sản phẩm, không nên tạo ID giả chỉ để phản ứng với click. Có thể vô hiệu hóa nút gửi dựa trên trạng thái lựa chọn hoặc bỏ qua sự kiện cho tới khi ID hợp lệ.

### `forkJoin` chờ **hoàn thành**, khác với chờ emission đầu tiên

Với hai HTTP trả một kết quả rồi hoàn thành, `forkJoin({ a: requestA$, b: requestB$ })` phù hợp khi chỉ cần **một bộ kết quả cuối cùng**. Khác với `combineLatest`, nó không phát lại khi từng nguồn cập nhật, mà đợi tất cả nguồn hoàn thành.

| Toán tử | Khi nào phát đầu ra? | Khi nguồn chưa có giá trị |
| --- | --- | --- |
| `combineLatest` | Sau khi mọi nguồn đã phát ít nhất một lần; sau đó khi bất kỳ nguồn nào phát tiếp. | Chưa phát kết quả ghép; vẫn đang đợi. |
| `withLatestFrom` | Khi luồng chính phát **và** các nguồn phụ đã có giá trị. | Một emission của luồng chính có thể bị bỏ qua nếu nguồn phụ chưa sẵn sàng. |
| `forkJoin` | Khi tất cả nguồn hoàn thành, nếu mỗi nguồn đã phát ít nhất một giá trị. | Chưa phát; nếu một nguồn hoàn thành mà chưa phát gì, không thể tạo bộ kết quả đầy đủ. |
| `combineLatest` với trạng thái `loading` tường minh | Có thể phát trạng thái tổng hợp ngay nếu từng nguồn phát `loading` ban đầu. | Không bịa giá trị nghiệp vụ; đang kết hợp các trạng thái thật. |

Với `combineLatest`, một nguồn có thể **hoàn thành sau khi đã phát giá trị**; kết quả kết hợp vẫn dùng được giá trị cuối của nó trong lúc các nguồn còn lại phát. Nếu một nguồn **hoàn thành mà chưa từng phát**, không thể tạo đủ bộ giá trị và kết quả kết hợp sẽ kết thúc không có `next`. Nếu một nguồn không phát cũng không hoàn thành, quá trình chờ có thể kéo dài vô hạn nếu thiếu chính sách timeout/lỗi.

## 3. Vì sao `startWith(0)`, `startWith(false)` và `startWith([])` dễ gây lỗi?

`startWith(value)` phát `value` ngay lúc subscribe, rồi mới chuyển tiếp các giá trị thực từ nguồn. Đây là toán tử hữu ích, **nhưng nó không biết `value` có đúng ý nghĩa nghiệp vụ hay không**.

### Ví dụ sai: biến “chưa biết tồn kho” thành “hết hàng”

```ts
import { combineLatest, startWith } from 'rxjs';

const stockView$ = combineLatest([
  priceFromApi$.pipe(startWith(0)),
  stockFromApi$.pipe(startWith(0)),
]);

// Lần phát đầu: [0, 0] mặc dù cả hai HTTP chưa phản hồi.
// Nếu template đọc stock === 0, sẽ hiển thị "Hết hàng" sai.
```

Ở đây `priceFromApi$` và `stockFromApi$` là các Observable HTTP đã được định nghĩa trong ứng dụng. Đoạn code chỉ minh họa lỗi khởi tạo, không phải cấu hình đầy đủ.

Đặt `0` làm giá trị khởi tạo chỉ hợp lệ khi **0 thật sự là giá trị ban đầu được nghiệp vụ cam kết**, chẳng hạn bộ đếm số lần nhấn trong một phiên mới. Với dữ liệu tồn kho từ máy chủ, `0` là **kết quả có ý nghĩa** nên không thể đại diện cho “chưa tải”.

### Các trường hợp dễ nhập nhằng

| Giá trị khởi tạo | Có thể là sự thật hợp lệ khi nào? | Sai khi dùng để thay thế điều gì? |
| --- | --- | --- |
| `0` | Tổng số lần nhấn khởi tạo bằng 0; API xác nhận tồn kho bằng 0. | Giá, số lượng hoặc doanh thu chưa biết. |
| `false` | Người dùng chưa bật một tùy chọn mặc định là tắt; quyền truy cập đã được xác định là không có. | Kết quả kiểm tra quyền hoặc xác thực chưa hoàn tất. |
| `[]` | Giỏ hàng mới thực sự rỗng; API trả thành công với danh sách rỗng. | Danh sách sản phẩm chưa tải hoặc API lỗi. |
| `''` | Người dùng chưa nhập từ khóa; form bắt đầu bằng chuỗi rỗng theo thiết kế. | Tên hoặc nội dung lấy từ API chưa trả lời. |
| `null` | Chưa chọn mục nào và việc không chọn là trạng thái hợp lệ, được mô hình hóa rõ. | Biến dùng chung cho đang tải, lỗi và thành công rỗng mà không có quy tắc phân biệt. |
| `{ kind: 'loading' }` | Một tác vụ đang bắt đầu và chưa có dữ liệu. | Không thay dữ liệu nghiệp vụ; mô tả quá trình đang diễn ra. |

Kết luận là **đúng hay sai phụ thuộc nguồn sự thật và hợp đồng nghiệp vụ**, không phụ thuộc kiểu TypeScript. Một mảng rỗng có thể hoàn toàn đúng cho `cartItems` tại thời điểm tạo giỏ mới, nhưng hoàn toàn sai khi đóng vai kết quả đầu tiên của `GET /api/products` chưa thực hiện xong.

## 4. Mô hình trạng thái khởi tạo bằng discriminated union

Thay vì dùng giá trị giả, hãy đưa trạng thái “chưa có dữ liệu” thành một trường hợp **có tên và có kiểu rõ ràng**:

```ts
type LoadState<T> =
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'error'; message: string };

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

interface Inventory {
  readonly available: number;
}
```

Khi có `{ kind: 'loading' }`, **không hề tồn tại** trường `data`. Khi có `{ kind: 'ready', data: { available: 0 } }`, ứng dụng biết chắc API đã báo hết hàng. Khi `{ kind: 'error', message: '...' }`, giao diện cần báo lỗi hoặc thử lại, không chuyển lỗi thành hết hàng.

### Bọc một yêu cầu trong trạng thái có ý nghĩa

```ts
import { Observable, catchError, map, of, startWith } from 'rxjs';

function toLoadState<T>(
  source$: Observable<T>,
  errorMessage: string,
): Observable<LoadState<T>> {
  return source$.pipe(
    map((data): LoadState<T> => ({ kind: 'ready', data })),
    catchError(() =>
      of<LoadState<T>>({
        kind: 'error',
        message: errorMessage,
      }),
    ),
    startWith({ kind: 'loading' } as LoadState<T>),
  );
}
```

Giờ đây `startWith` vẫn được sử dụng, nhưng giá trị phát trước **là trạng thái tải thực sự**, không phải một số hoặc mảng giả. Khi HTTP hoàn thành, luồng phát `ready`. Nếu lỗi, `catchError` đổi lỗi thành `error` để component hiển thị thích hợp.

Ở ví dụ này, `catchError` nằm trong **từng** luồng tải. Nếu đặt `catchError` chỉ ở phía ngoài toàn bộ `combineLatest` mà luôn thay bằng `[]`, giao diện rất dễ nhầm lỗi với kết quả hợp lệ rỗng và có thể chấm dứt cập nhật ngoài ý muốn.

### Xử lý riêng trường hợp “chưa khởi động”

Một nguồn **chưa có yêu cầu** không giống nguồn **đang chờ API**. Nếu dữ liệu chỉ tải sau khi người dùng chọn một mục, có thể dùng thêm:

```ts
type DeferredLoadState<T> =
  | { kind: 'idle' }                 // Chưa yêu cầu tải.
  | { kind: 'loading' }              // Đã khởi động yêu cầu.
  | { kind: 'ready'; data: T }       // Đã có kết quả.
  | { kind: 'error'; message: string };
```

Nhờ vậy UI có thể hiển thị “Hãy chọn một sản phẩm” khi `idle`, “Đang tải” khi `loading`, “Hết hàng” khi `ready.available === 0`, và một thông báo khác khi `error`. Không cần một giá trị giả để phân biệt các trường hợp này.

## 5. Thiết kế kết quả tổng hợp từ nhiều trạng thái

Giả sử trang chi tiết cần dữ liệu `product` và `inventory`. Ta chỉ kết luận trang **ready** khi **cả hai** đã sẵn sàng. Mỗi nguồn có thể phát trạng thái `loading` hoặc `error` trước khi có dữ liệu, nên đầu ra tổng hợp có thể được xác định ngay mà không bịa giá bán/tồn kho.

```ts
type DetailState =
  | { kind: 'loading' }
  | { kind: 'ready'; product: Product; inventory: Inventory }
  | { kind: 'error'; message: string };

function combineDetail(
  product: LoadState<Product>,
  inventory: LoadState<Inventory>,
): DetailState {
  if (product.kind === 'error') {
    return { kind: 'error', message: product.message };
  }
  if (inventory.kind === 'error') {
    return { kind: 'error', message: inventory.message };
  }
  if (product.kind === 'loading' || inventory.kind === 'loading') {
    return { kind: 'loading' };
  }
  return { kind: 'ready', product: product.data, inventory: inventory.data };
}
```

Thứ tự ưu tiên **error trước loading** là một **quyết định thiết kế**: nếu một API đã thất bại và một API còn đang chạy, trang báo lỗi ngay. Ứng dụng khác có thể chọn chờ cả hai hoàn thành để tổng hợp tất cả lỗi, hoặc hiển thị nội dung thành công từng phần; khi đó hãy định nghĩa kiểu trạng thái và quy tắc ưu tiên khác.

### Khi nào đầu ra được coi là ready?

| Product | Inventory | Đầu ra ví dụ | Có được hiện “Hết hàng” không? |
| --- | --- | --- | --- |
| `loading` | `loading` | `loading` | Không. |
| `ready(price = 120_000)` | `loading` | `loading` | Không. |
| `loading` | `ready(available = 0)` | `loading` | Chưa hiện kết luận của toàn trang. |
| `ready(price = 120_000)` | `ready(available = 0)` | `ready` | Có, vì API tồn kho trả về 0. |
| `ready(price = 120_000)` | `ready(available = 5)` | `ready` | Không; có 5 đơn vị. |
| `error` | `loading` | `error` | Không; đang báo lỗi. |
| `ready` | `error` | `error` | Không; chưa xác nhận đầy đủ. |

Trong trường hợp nghiệp vụ cho phép hiển thị **một phần trang** khi có dữ liệu giá mà chưa có tồn kho, nên tạo trạng thái riêng như `{ kind: 'partial', product }` hoặc giữ riêng hai `LoadState` cho template. Dù chọn cách nào, “chưa biết” vẫn phải được thể hiện chính xác.

## 6. Ví dụ Angular hoàn chỉnh: kết hợp HTTP mà không hiển thị số giả

Ví dụ dùng một màn hình chi tiết sản phẩm theo tham số route `id`. Hai API trả về giá và tồn kho độc lập:

- `GET /api/products/{id}` trả về `Product`.
- `GET /api/inventory/{id}` trả về `Inventory`.

Component kết hợp hai `LoadState` bằng `combineLatest`, rồi chuyển sang Angular Signal để template đọc. Khi `id` thay đổi trước khi HTTP cũ trả về, `switchMap` hủy đăng ký nhánh cũ và bắt đầu nhánh mới.

Đoạn mã giả định đã cấu hình `provideHttpClient()` và `provideRouter(...)` trong ứng dụng, cùng route chứa tham số `id`.

```ts
import { HttpClient } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import {
  Observable,
  catchError,
  combineLatest,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

interface Inventory {
  readonly available: number;
}

type LoadState<T> =
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'error'; message: string };

type DetailView =
  | { kind: 'idle' }
  | { kind: 'no-selection' }
  | { kind: 'loading'; productId: string }
  | { kind: 'ready'; productId: string; product: Product; inventory: Inventory }
  | { kind: 'error'; productId: string; message: string };

function toLoadState<T>(
  request$: Observable<T>,
  errorMessage: string,
): Observable<LoadState<T>> {
  return request$.pipe(
    map((data): LoadState<T> => ({ kind: 'ready', data })),
    catchError(() => of<LoadState<T>>({
      kind: 'error',
      message: errorMessage,
    })),
    startWith({ kind: 'loading' } as LoadState<T>),
  );
}

@Component({
  selector: 'app-product-availability',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (view(); as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p role="status">Đang xác định sản phẩm...</p>
        }
        @case ('no-selection') {
          <p>Hãy chọn sản phẩm để xem thông tin.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải sản phẩm {{ state.productId }}...</p>
        }
        @case ('error') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('ready') {
          <h2>{{ state.product.name }}</h2>
          <p>Giá: {{ state.product.price }} đ</p>
          @if (state.inventory.available === 0) {
            <p>Hết hàng.</p>
          } @else {
            <p>Còn {{ state.inventory.available }} sản phẩm.</p>
          }
        }
      }
    }
  `,
})
export class ProductAvailabilityComponent {
  private readonly http = inject(HttpClient);
  private readonly route = inject(ActivatedRoute);

  readonly view = toSignal(
    this.route.paramMap.pipe(
      map(params => params.get('id')),
      distinctUntilChanged(),
      switchMap(id => {
        if (id === null) {
          return of<DetailView>({ kind: 'no-selection' });
        }

        const safeId = encodeURIComponent(id);
        const productState$ = toLoadState(
          this.http.get<Product>('/api/products/' + safeId),
          'Không thể tải thông tin sản phẩm.',
        );
        const inventoryState$ = toLoadState(
          this.http.get<Inventory>('/api/inventory/' + safeId),
          'Không thể tải dữ liệu tồn kho.',
        );

        return combineLatest([productState$, inventoryState$]).pipe(
          map(([product, inventory]): DetailView => {
            if (product.kind === 'error') {
              return { kind: 'error', productId: id, message: product.message };
            }
            if (inventory.kind === 'error') {
              return { kind: 'error', productId: id, message: inventory.message };
            }
            if (product.kind === 'loading' || inventory.kind === 'loading') {
              return { kind: 'loading', productId: id };
            }

            return {
              kind: 'ready',
              productId: id,
              product: product.data,
              inventory: inventory.data,
            };
          }),
        );
      }),
    ),
    { initialValue: { kind: 'idle' } as DetailView },
  );
}
```

### Đọc đường đi dữ liệu theo thời gian

1. Trước khi route phát dữ liệu, `toSignal(..., { initialValue: { kind: 'idle' } })` cho template một trạng thái khởi tạo **có ý nghĩa**. Không cần bịa `id = 'P00'` hoặc giá bằng 0.
2. Khi route phát một ID hợp lệ, `switchMap` tạo hai Observable HTTP. Mỗi nguồn phát ngay `{ kind: 'loading' }` bằng `startWith`.
3. Vì cả hai nguồn đều đã phát **trạng thái tải**, `combineLatest` có thể phát ngay cặp `[loading, loading]`. Hàm `map` tạo `DetailView.loading`, hoàn toàn khác với tạo một cặp dữ liệu giả.
4. Khi product trả về trước, `combineLatest` phát `[ready(product), loading]`. Template tiếp tục hiển thị trạng thái đang tải, chưa kết luận tồn kho.
5. Khi inventory trả về, cặp `[ready(product), ready(inventory)]` được ánh xạ thành `DetailView.ready`. Lúc này số lượng tồn kho `0` có nghĩa thật là hết hàng.
6. Nếu một nguồn lỗi, `catchError` chuyển lỗi HTTP thành trạng thái lỗi của riêng nguồn ấy. Hàm kết hợp hiển thị lỗi tường minh, không giả vờ là danh sách rỗng hoặc số 0.
7. Khi người dùng điều hướng sang một ID khác, `switchMap` hủy đăng ký nhánh cũ. Phản hồi đến muộn của nhánh cũ không được phát vào luồng hiện hành. Nhánh mới phát `loading` ngay; không gắn dữ liệu cũ với ID mới.
8. `toSignal` mặc định quản lý subscription theo vòng đời injection context của component. Khi component bị hủy, nó hủy subscription, bao gồm những Observable HTTP đang chờ ở phía dưới.

Không cần dùng `requireSync: true` ở ví dụ này vì `route.paramMap` là một nguồn bên ngoài và hợp đồng của component không nên phụ thuộc việc nó có phát đồng bộ khi subscribe hay không. `initialValue: { kind: 'idle' }` bảo đảm Signal có kiểu/giá trị khởi tạo trung thực.

Trong ứng dụng thực, có thể bổ sung retry, cache hoặc hiển thị dữ liệu thành công từng phần. Khi đó mỗi hành vi vẫn phải được mô tả bằng trạng thái rõ ràng; không nên dùng `0`, `false` hoặc `[]` để che trường hợp chưa có dữ liệu.

## 7. Khi nào dùng `startWith`, `BehaviorSubject`, `ReplaySubject` hoặc `toSignal`?

Các cơ chế này có thể tạo “giá trị đầu tiên” cho consumer, nhưng ý nghĩa và vòng đời khác nhau.

### `startWith`: phát trước một giá trị **đã có nghĩa**

```ts
import { fromEvent, map, scan, startWith } from 'rxjs';

// Minh họa chạy ở trình duyệt, nơi nút này đã có trong DOM.
const button = document.querySelector<HTMLButtonElement>('#increment-button');
if (!button) throw new Error('Thiếu nút tăng số lần nhấn');

const clickCount$ = fromEvent(button, 'click').pipe(
  map(() => 1),
  scan((count, delta) => count + delta, 0),
  startWith(0),
);
```

`0` là sự thật lúc khởi tạo số lần nhấn, nên `startWith(0)` hợp lệ. Giá trị được đặt **sau** `scan` để phát trạng thái đầu ra ban đầu; nếu đặt vào đầu vào của reducer, bạn sẽ tạo thêm một sự kiện cần được xử lý.

### `BehaviorSubject`: state có giá trị hiện hành ngay từ đầu

```ts
import { BehaviorSubject } from 'rxjs';

type Selection =
  | { kind: 'none' }
  | { kind: 'selected'; productId: string };

const selectionState = new BehaviorSubject<Selection>({ kind: 'none' });
```

Trạng thái “chưa chọn sản phẩm” là một sự thật, nên làm giá trị ban đầu của `BehaviorSubject` là hợp lý. `BehaviorSubject` yêu cầu một giá trị khởi tạo và phát giá trị hiện hành cho subscriber mới trong khi Subject còn hoạt động. Nó không nên được tạo bằng `new BehaviorSubject<Product>({ id: '', price: 0, ... })` nếu object ấy chỉ là sản phẩm giả.

### `ReplaySubject(1)`: nhớ emission gần nhất, có thể chưa có emission nào

```ts
import { ReplaySubject } from 'rxjs';

const lastProduct$ = new ReplaySubject<Product>(1);
// Chưa gọi next(): subscriber mới không nhận sản phẩm nào.
```

`ReplaySubject(1)` không buộc có giá trị ban đầu. Nó phù hợp khi muốn phát lại **dữ liệu thực từng xuất hiện**, nhưng **không tự bảo đảm** một emission đầu tiên. Nếu đưa thẳng vào `combineLatest` và chưa có `next()`, kết quả kết hợp có thể tiếp tục chờ. Đừng chọn ReplaySubject chỉ để tránh mô hình hóa trạng thái khởi tạo.

### `toSignal`: Signal cần biết xử lý trước emission đầu tiên

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context của Angular:
const loadingState = toSignal(someHttpState$, {
  initialValue: { kind: 'loading' } as LoadState<Product>,
});
```

Với `initialValue`, template có thể đọc ngay trạng thái ý nghĩa. Nếu không truyền `initialValue`, `toSignal` có thể trả `undefined` trước khi nguồn phát; nếu lựa chọn này phù hợp, template phải xử lý `undefined` rõ ràng. Chỉ dùng `requireSync: true` khi **có bảo đảm nguồn phát đồng bộ ngay khi subscribe**, như nguồn đã được thiết kế có `startWith` phù hợp; nếu không, yêu cầu này có thể gây lỗi lúc chạy.

### Quy tắc chọn giá trị khởi tạo

| Câu hỏi | Cách xử lý |
| --- | --- |
| Đã biết sự thật ban đầu từ nghiệp vụ? | Khởi tạo bằng giá trị thật: `0` cho số lần click, `[]` cho giỏ hàng mới thật sự rỗng. |
| API chưa trả lời? | Dùng `loading`/`pending` thay cho dữ liệu giả. |
| Chưa yêu cầu API vì người dùng chưa chọn mục? | Dùng `idle`/`no-selection`. |
| API đã trả lời nhưng dữ liệu không có? | Dùng `ready([])` hoặc `ready(null)` nếu hợp đồng API quy định như vậy. |
| API lỗi? | Dùng `error`, có thể kèm thông tin thử lại. |
| Muốn lưu dữ liệu thực gần nhất cho consumer đến sau? | Cân nhắc `ReplaySubject(1)` hoặc `shareReplay` với chính sách cache/vòng đời rõ ràng. |
| Cần tạo state khởi tạo cho Signal trước khi Observable phát? | `initialValue` có ý nghĩa hoặc xử lý `undefined`; `requireSync` chỉ khi bảo đảm đồng bộ. |

## 8. Giá trị mặc định không giải quyết được mọi vấn đề về vòng đời

### `startWith` không tự hủy yêu cầu cũ

Giả sử người dùng tìm sản phẩm theo từ khóa. Nếu luồng từ khóa phát A rồi B, mỗi truy vấn có thể khởi động HTTP. Thêm `startWith({ kind: 'loading' })` giúp UI hiển thị đúng lúc bắt đầu, **nhưng không quyết định** kết quả A có còn hiệu lực khi người dùng đã chuyển sang B hay không.

```ts
const searchState$ = query$.pipe(
  distinctUntilChanged(),
  switchMap(query =>
    http.get<Product[]>('/api/products', {
      params: { q: query },
    }).pipe(
      map((products): LoadState<Product[]> => ({
        kind: 'ready',
        data: products,
      })),
      catchError(() => of<LoadState<Product[]>>({
        kind: 'error',
        message: 'Không tải được kết quả tìm kiếm.',
      })),
      startWith({ kind: 'loading' } as LoadState<Product[]>),
    ),
  ),
);
```

Đây là đoạn minh họa đặt trong một ngữ cảnh đã có `query$: Observable<string>` và `http: HttpClient`, cùng các toán tử RxJS từ những phần trên. `switchMap` làm nhiệm vụ **hủy đăng ký HTTP cũ khi đầu vào mới đến**; `startWith` chỉ tạo một trạng thái tải đúng ngữ nghĩa cho yêu cầu mới. Với `HttpClient`, việc hủy subscription thường dừng request ở phía client, nhưng không bảo đảm công việc đã bắt đầu ở máy chủ được hoàn tác.

### Một nguồn lỗi hoặc không bao giờ phát

Nếu một nguồn lỗi trước khi tạo trạng thái phù hợp, `combineLatest` mặc định chuyển lỗi của nguồn đó ra ngoài và kết thúc kết hợp. Có thể bắt lỗi từng nguồn để tạo một trạng thái lỗi có tên, như trong ví dụ `toLoadState()`.

Nếu nguồn **không bao giờ phát**, `combineLatest` không tự nhận biết lý do. Cần cân nhắc có phải nguồn đang chờ hợp lệ, thiếu cấu hình, mất kết nối hay một subscription không được khởi động. Nghiệp vụ có thể yêu cầu `timeout`, cơ chế retry, thông báo “Đang kết nối” hoặc nút thử lại. Không nên phát `0` chỉ để che việc một nguồn không bao giờ hoạt động.

### Dữ liệu cũ trong lúc tải lại phải được gắn nhãn đúng

Một số ứng dụng muốn giữ sản phẩm trước đó trong lúc chuyển sang mã sản phẩm mới hoặc refresh. Khi đó có thể mô hình hóa:

```ts
type Refreshing<T> =
  | { kind: 'loading'; requestedId: string }
  | {
      kind: 'refreshing';
      requestedId: string;
      previousId: string;
      previousData: T;
    }
  | { kind: 'ready'; requestedId: string; data: T }
  | { kind: 'error'; requestedId: string; message: string };
```

Khi `kind === 'refreshing'`, template có thể ghi “Đang cập nhật, tạm hiển thị dữ liệu của sản phẩm cũ”. Không được gắn giá của `previousId` với `requestedId` mới mà không có chỉ dẫn. **Dữ liệu cũ có thật** nhưng **không chắc còn đúng cho yêu cầu hiện hành**; đây là một trường hợp khác của nhu cầu tách trạng thái và giá trị.

## 9. Kiểm thử: đảm bảo không hiển thị dữ liệu giả

Muốn xác minh thiết kế, cần kiểm tra cả **giá trị** lẫn **thời điểm phát**. Dùng `TestScheduler` của RxJS để tạo các luồng giả theo thời gian ảo; không cần chờ `setTimeout` hoặc HTTP thật.

### Test 1: combineLatest đợi cả hai nguồn có giá trị thật

```ts
import { combineLatest } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('khởi tạo khi kết hợp luồng', () => {
  it('không phát cặp dữ liệu trước khi cả hai nguồn sẵn sàng', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const price$ = cold('--p|', { p: 120_000 });
      const stock$ = cold('----s|', { s: 3 });

      const result$ = combineLatest([price$, stock$]);

      expectObservable(result$).toBe('----r|', {
        r: [120_000, 3],
      });
    });
  });
});
```

Ở đây giá phát ở khung thời gian 2, tồn kho phát ở khung 4. `combineLatest` không tạo cặp dữ liệu ở khung 0 hoặc 2; nó phát tại khung 4 khi đã có cả hai. Luồng hoàn thành sau khi cả hai nguồn hoàn thành ở khung 5.

### Test 2: phát `loading` tường minh ngay, phát `ready` khi đủ nguồn

```ts
import { combineLatest, distinctUntilChanged, map, startWith } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('trạng thái tổng hợp', () => {
  it('phát loading trước, ready sau khi có đủ hai kết quả', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable }) => {
      const product$ = cold('--p|', { p: 'PRODUCT' }).pipe(
        startWith('PENDING'),
      );
      const inventory$ = cold('----i|', { i: 'INVENTORY' }).pipe(
        startWith('PENDING'),
      );

      const view$ = combineLatest([product$, inventory$]).pipe(
        map(([product, inventory]) =>
          product === 'PENDING' || inventory === 'PENDING'
            ? 'loading'
            : 'ready',
        ),
        distinctUntilChanged(),
      );

      expectObservable(view$).toBe('l---r|', {
        l: 'loading',
        r: 'ready',
      });
    });
  });
});
```

Ở khung 0, hai nguồn phát trạng thái `PENDING` nên đầu ra là `loading`. Ở khung 2, sản phẩm đã về nhưng tồn kho chưa đến, đầu ra vẫn `loading`; `distinctUntilChanged()` bỏ emission trùng. Đến khung 4, có đủ hai giá trị và mới được phát `ready`. Ví dụ test dùng chuỗi `PENDING` cho ngắn gọn; trong code ứng dụng nên dùng union `{ kind: 'loading' } | { kind: 'ready', data }` để tránh chuỗi trạng thái va chạm với dữ liệu thật.

### Danh sách ca biên cần kiểm tra

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cả hai nguồn chưa phát | UI ở `loading` hoặc `idle` thích hợp, không hiển thị giá 0/tồn kho 0. |
| Chỉ một nguồn đã sẵn sàng | Giữ `loading` hoặc `partial` có nhãn; chưa kết luận dữ liệu nguồn còn lại. |
| API trả thành công số 0 | Hiển thị 0 đúng ngữ nghĩa, ví dụ “Hết hàng”. |
| API trả danh sách rỗng có xác nhận | Hiển thị “Không có kết quả”, không tự coi là lỗi. |
| Một nguồn trả lỗi | Hiển thị `error`; không biến lỗi thành giá trị rỗng giả. |
| Một nguồn complete mà chưa phát | Không thể tạo tuple đầy đủ; kiểm tra chính sách fallback thay vì chờ `ready`. |
| Một nguồn không phát, không hoàn thành | Trạng thái chờ có thể kéo dài; kiểm tra timeout và thông báo phù hợp. |
| Chuyển từ sản phẩm A sang B khi A còn đang tải | HTTP A bị hủy đăng ký; kết quả A không gắn với B. |
| Component bị hủy | Subscription `toSignal`/`async` pipe được dọn theo vòng đời. |
| `toSignal(requireSync: true)` dùng trên HTTP chưa phát | Đây là cách dùng không đúng hợp đồng; test cần tránh hoặc xác minh bảo đảm đồng bộ thật. |

Với Angular, có thể dùng HTTP test backend để chủ động trả tồn kho sau giá, chuyển route khi request cũ đang chờ, rồi xác nhận giao diện chỉ hiển thị sản phẩm hiện hành. Với các nguồn thời gian, `TestScheduler` giúp làm rõ hành vi trước emission đầu tiên mà các test chỉ kiểm tra snapshot cuối có thể bỏ sót.

## 10. Bài tập thực hành: khởi tạo màn hình dashboard

**Bối cảnh.** Một dashboard hiển thị thông tin sản phẩm được chọn và tồn kho tương ứng. Khi mở trang, không có sản phẩm nào được chọn. Sau khi người dùng chọn sản phẩm, hệ thống tải tên/giá từ API thứ nhất và số lượng còn trong kho từ API thứ hai. Hai API độc lập, có thể phản hồi theo thứ tự bất kỳ và có thể lỗi.

**Yêu cầu:**

1. Khai báo kiểu trạng thái cho “chưa chọn”, “đang tải”, “có dữ liệu”, “lỗi”, bảo đảm không có nhánh nào phải dùng `price = 0` hoặc `available = 0` để đại diện cho dữ liệu chưa biết.
2. Tạo hai Observable HTTP, bọc mỗi nguồn bằng trạng thái `loading/ready/error`. Dùng `combineLatest` để xác định khi nào trang được phép hiển thị kết quả đầy đủ.
3. Giả lập API giá trả về trước API tồn kho. Kiểm tra rằng giao diện không kết luận hết hàng khi tồn kho chưa được xác nhận.
4. Khi API tồn kho thực sự trả `available = 0`, hiển thị “Hết hàng”. Khi API tồn kho lỗi, phải hiển thị lỗi thay vì “Hết hàng”.
5. Đổi mã sản phẩm khi yêu cầu trước chưa hoàn thành; dùng `switchMap` để đảm bảo kết quả cũ không được xem là dữ liệu của mã mới.
6. Đưa kết quả tổng hợp vào Angular template bằng `toSignal()` hoặc `async` pipe; xác định trạng thái khởi tạo có nghĩa và cách dọn subscription khi component bị hủy.
7. Viết ít nhất một marble test cho tình huống một nguồn về sớm, một nguồn về muộn và một test cho phản hồi của truy vấn cũ.

**Tự đối chiếu:** trước khi đưa một `startWith(x)` vào pipeline, hãy hỏi: “Nếu `x` xuất hiện trên giao diện lúc này, người dùng có hiểu đó là dữ liệu đã được xác nhận không?” Nếu câu trả lời là có nhưng thực tế chưa có dữ liệu, hãy thay `x` bằng một trạng thái tường minh như `loading` hoặc `idle`.

## 11. Ghi nhớ

1. **Không phát dữ liệu giả để ép `combineLatest` chạy.** Nếu nguồn chưa biết giá trị, trạng thái ban đầu phải diễn đạt đúng sự thiếu thông tin đó.
2. **`combineLatest` đợi emission đầu tiên của mỗi nguồn.** `withLatestFrom` chờ giá trị nguồn phụ tại lần phát của luồng chính; `forkJoin` đợi các nguồn hoàn thành.
3. **`startWith` chỉ nên phát giá trị có nghĩa.** Số 0, `false` hay mảng rỗng chỉ đúng khi chúng là sự thật ban đầu của nghiệp vụ.
4. **Union có tên loại bỏ sự nhập nhằng.** `idle`, `loading`, `ready`, `error` giúp template chỉ đọc dữ liệu khi đã có kết quả xác nhận.
5. **Angular Signals cũng cần hợp đồng khởi tạo.** Dùng `initialValue` đúng ngữ nghĩa, xử lý `undefined` nếu cần, và chỉ dùng `requireSync` khi nguồn bảo đảm emission đồng bộ.
6. **Khởi tạo đúng không thay thế điều phối bất đồng bộ.** `switchMap` quản lý hiệu lực yêu cầu cũ; `catchError` xử lý lỗi; `toSignal` hoặc `async` pipe quản lý vòng đời ở component.
7. **Kiểm thử cả trước và sau emission đầu tiên.** Test nguồn chậm, nguồn rỗng, lỗi, giá trị hợp lệ bằng 0 và phản hồi cũ đến muộn để bảo vệ tính đúng đắn của giao diện.
