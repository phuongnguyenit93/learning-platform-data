# Kết hợp nhiều endpoint theo phụ thuộc dữ liệu

> **Chương:** HTTP phản ứng  
> **Module:** `ANGULAR_REACTIVE_PROGRAMMING` — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Một màn hình chi tiết đơn hàng cần hiển thị thông tin đơn, tên khách hàng và sản phẩm. Nhưng endpoint khách hàng chỉ gọi được sau khi biết `customerId` từ đơn hàng; các endpoint sản phẩm chỉ gọi được sau khi biết `productId` trong từng dòng hàng. Nếu gọi mọi endpoint cùng lúc từ đầu, ứng dụng chưa đủ tham số. Nếu lồng nhiều `subscribe()`, việc hủy khi người dùng đổi đơn, bắt lỗi và kiểm thử sẽ trở nên khó khăn.

Bài này xây dựng **đồ thị phụ thuộc request** và chọn đúng toán tử RxJS: `switchMap()` để đi từ dữ liệu bước trước sang bước sau, `forkJoin()` để tải song song các GET độc lập, `catchError()` để phân biệt lỗi và `toSignal()` để cho Angular component đọc trạng thái. Ta sẽ kiểm tra request cũ bị hủy, dữ liệu không bị trộn giữa hai đơn và mỗi endpoint được gọi đúng khi đủ tham số.

## 1. Vẽ đồ thị phụ thuộc trước khi chọn toán tử

Giả sử API cung cấp:

| Endpoint | Dữ liệu trả về | Cần biết gì trước? |
| --- | --- | --- |
| `GET /api/orders/:orderId` | Đơn hàng có `customerId` và `lines[]` | `orderId` từ route/người dùng |
| `GET /api/customers/:customerId` | Khách hàng | `customerId` trong đơn |
| `GET /api/products/:productId` | Sản phẩm | `productId` trong từng dòng đơn |

Mối quan hệ:

```mermaid
flowchart LR
    A[Signal orderId] --> B[GET đơn hàng]
    B --> C[GET khách hàng]
    B --> D[GET sản phẩm A]
    B --> E[GET sản phẩm B]
    C --> F[Gộp view model]
    D --> F
    E --> F
    F --> G[Signal state]
    G --> H[Angular template]
```

Đây là **đồ thị có hướng không chu trình (DAG)**: bước sau chỉ có thể chạy khi bước trước đã trả về các khóa cần thiết. Có hai loại quan hệ:

1. **Phụ thuộc tuần tự:** lấy đơn trước rồi mới biết ID khách hàng và sản phẩm. Không thể chạy các request chi tiết trước khi có `order`.
2. **Độc lập sau một điểm chung:** khi đã có đơn, request khách hàng và các request sản phẩm không phụ thuộc lẫn nhau. Có thể chạy song song để giảm thời gian chờ.

Nếu thời gian minh họa để tải đơn là 120 ms, khách hàng 200 ms và hai sản phẩm lần lượt 90 ms, 150 ms, thì gọi tuần tự tất cả có tổng thời gian xấp xỉ `120 + 200 + 90 + 150 = 560 ms`. Sau khi tải đơn, chạy ba request còn lại song song có thời gian xấp xỉ `120 + max(200, 90, 150) = 320 ms`, chưa kể độ trễ mạng, giới hạn kết nối và xử lý của backend. **Tính đúng của phụ thuộc quyết định thứ tự; sự độc lập quyết định khả năng song song.**

## 2. Chọn toán tử theo loại quan hệ

| Toán tử | Cơ chế | Phù hợp | Cần lưu ý |
| --- | --- | --- | --- |
| `switchMap(project)` | Chuyển emission nguồn thành inner Observable; khi có emission mới, unsubscribe inner cũ | Tìm kiếm/đổi đơn: **chỉ kết quả mới nhất** | Request cũ trên client bị hủy; tác dụng phụ server chưa chắc bị đảo ngược |
| `concatMap(project)` | Xếp hàng inner Observable, thực hiện tuần tự theo thứ tự nguồn | Tác vụ cần giữ thứ tự | Có thể tạo hàng đợi dài khi người dùng phát nhanh |
| `mergeMap(project)` | Cho phép nhiều inner Observable chạy đồng thời | Các tác vụ độc lập cần giữ mọi kết quả | Kết quả có thể về không theo thứ tự, cần khóa định danh |
| `exhaustMap(project)` | Bỏ emission mới trong lúc inner trước chưa xong | Chặn bấm gửi lặp trong khi xử lý một tác vụ | Có thể bỏ ý định mới nếu nghiệp vụ thực sự cần nó |
| `forkJoin({...})` | Subscribe các nguồn cùng lúc, phát **một lần** sau khi tất cả đã phát giá trị và hoàn tất | Gộp nhiều HTTP GET một lần | Chờ tất cả complete; một lỗi có thể làm hỏng toàn nhóm |
| `combineLatest([...])` | Phát khi mỗi nguồn đã phát ít nhất một lần; sau đó phát khi bất kỳ nguồn nào đổi | Kết hợp các luồng **liên tục** | Không nên dùng chỉ vì muốn chờ các HTTP GET một lần |
| `zip([...])` | Ghép emission thứ n của từng nguồn | Các luồng cần ghép theo vị trí emission | Không mô tả tự nhiên quan hệ ID phụ thuộc giữa endpoint |

Nhớ hai câu: **“Cần dữ liệu từ request trước để tạo request sau?” → `switchMap` (hoặc toán tử flattening tương ứng semantics). “Đã đủ khóa và cần chờ nhiều GET độc lập?” → `forkJoin`.**

### Tại sao không lồng `subscribe()`?

```ts
// Anti-pattern: việc hủy, lỗi và chuyển đơn mới khó kiểm soát.
api.getOrder(orderId).subscribe(order => {
  api.getCustomer(order.customerId).subscribe(customer => {
    api.getProduct(order.lines[0].productId).subscribe(product => {
      console.log(order, customer, product);
    });
  });
});
```

Ba subscription được tạo ở các mức khác nhau, nên unsubscribe của subscription ngoài không tự bảo đảm dọn các subscription con đã được tạo thủ công bên trong. Trường hợp đơn không có dòng hàng còn gây lỗi truy cập `order.lines[0]`. Dùng một chuỗi Observable và một nơi subscribe ở rìa Angular giúp quản lý cả vòng đời, lỗi và hủy request.

## 3. Thiết kế mô hình dữ liệu và trạng thái

Ví dụ dùng các kiểu sau:

```ts
export interface OrderLine {
  readonly lineId: string;
  readonly productId: string;
  readonly quantity: number;
}

export interface Order {
  readonly id: string;
  readonly customerId: string;
  readonly lines: readonly OrderLine[];
}

export interface Customer {
  readonly id: string;
  readonly displayName: string;
}

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly priceCents: number;
}

export interface EnrichedOrderLine {
  readonly lineId: string;
  readonly quantity: number;
  readonly product: Product;
}

export type OrderPageState =
  | { readonly status: 'idle' }
  | { readonly status: 'loading-order'; readonly orderId: string }
  | { readonly status: 'loading-details'; readonly orderId: string }
  | {
      readonly status: 'success';
      readonly orderId: string;
      readonly order: Order;
      readonly customer: Customer;
      readonly lines: readonly EnrichedOrderLine[];
    }
  | {
      readonly status: 'error';
      readonly orderId: string;
      readonly message: string;
    };
```

Phân biệt `loading-order` và `loading-details` để cho biết ứng dụng đang chờ **phụ thuộc đầu tiên** hay **các request độc lập tiếp theo**. Khi màn hình không cần chi tiết giai đoạn, có thể gom chúng thành `loading`. Điểm quan trọng là không coi `[]` hoặc `null` như một kết quả thành công khi request vẫn đang chạy.

Kiểu `OrderLine` chứa `lineId` để bảo đảm mỗi dòng có identity riêng trong giao diện, kể cả khi cùng `productId` xuất hiện hai lần. Một đơn có thể không có dòng hàng; khi đó nhóm product GET cần được xử lý như kết quả rỗng hợp lệ, thay vì khiến toàn bộ chuỗi không phát.

## 4. Lớp API: một nhiệm vụ cho mỗi endpoint

```ts
import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  getOrder(orderId: string): Observable<Order> {
    return this.http.get<Order>(
      '/api/orders/' + encodeURIComponent(orderId)
    );
  }

  getCustomer(customerId: string): Observable<Customer> {
    return this.http.get<Customer>(
      '/api/customers/' + encodeURIComponent(customerId)
    );
  }

  getProduct(productId: string): Observable<Product> {
    return this.http.get<Product>(
      '/api/products/' + encodeURIComponent(productId)
    );
  }
}
```

`OrdersApi` chỉ cung cấp những Observable **cold** cho từng GET, chưa subscribe và chưa chứa UI state. Các đường dẫn có ID phải được mã hóa để không làm hỏng URL. Trong ứng dụng thật, generic của `HttpClient.get<T>` **chỉ là giả định kiểu TypeScript**, không xác minh cấu trúc JSON ở runtime; cần validate ở ranh giới nếu dữ liệu ngoài có thể không đáng tin cậy.

Mối quan hệ giữa các endpoint thuộc về lớp điều phối (facade/store), không phải buộc component tự phối hợp request.

## 5. Facade: tuần tự theo phụ thuộc, song song các nhánh độc lập

Sử dụng một Signal giữ `orderId` đang chọn, `toObservable()` chuyển thay đổi thành luồng RxJS, `switchMap()` xử lý vòng đời truy vấn và `toSignal()` công bố một trạng thái đọc được trong template.

```ts
import {
  Injectable, Signal, inject, signal
} from '@angular/core';
import {
  toObservable, toSignal
} from '@angular/core/rxjs-interop';
import {
  Observable, catchError, distinctUntilChanged,
  forkJoin, map, of, startWith, switchMap
} from 'rxjs';
import { OrdersApi } from './orders.api';

@Injectable({ providedIn: 'root' })
export class OrderDetailsFacade {
  private readonly api = inject(OrdersApi);
  private readonly _selectedOrderId = signal<string | null>(null);

  readonly selectedOrderId = this._selectedOrderId.asReadonly();

  private readonly orderId$ = toObservable(this._selectedOrderId);

  private readonly state$ = this.orderId$.pipe(
    distinctUntilChanged(),
    switchMap(orderId => {
      if (orderId === null) {
        return of({ status: 'idle' } as OrderPageState);
      }

      return this.api.getOrder(orderId).pipe(
        // Chỉ khi GET đơn phát Order mới biết được các ID còn lại.
        switchMap(order => {
          // Một sản phẩm có thể xuất hiện ở nhiều dòng.
          // Chỉ tải mỗi productId một lần cho đơn hiện tại.
          const productIds = Array.from(
            new Set(order.lines.map(line => line.productId))
          );

          // forkJoin([]) sẽ complete mà không phát kết quả;
          // cần một emission [] khi đơn không có sản phẩm.
          const products$: Observable<readonly Product[]> =
            productIds.length > 0
              ? forkJoin(productIds.map(id => this.api.getProduct(id)))
              : of([]);

          // Customer và các Product không phụ thuộc lẫn nhau.
          return forkJoin({
            customer: this.api.getCustomer(order.customerId),
            products: products$
          }).pipe(
            map(({ customer, products }) => {
              const productById = new Map(
                products.map(product => [product.id, product] as const)
              );

              const lines: readonly EnrichedOrderLine[] =
                order.lines.map(line => {
                  const product = productById.get(line.productId);
                  if (!product) {
                    throw new Error('Thiếu sản phẩm cho dòng đơn hàng.');
                  }
                  return {
                    lineId: line.lineId,
                    quantity: line.quantity,
                    product
                  };
                });

              return {
                status: 'success',
                orderId,
                order,
                customer,
                lines
              } as OrderPageState;
            }),
            startWith({
              status: 'loading-details',
              orderId
            } as OrderPageState)
          );
        }),
        startWith({
          status: 'loading-order',
          orderId
        } as OrderPageState),
        // Bắt lỗi trong từng request được chọn:
        // một lỗi không làm chấm dứt luồng orderId$ của các lần chọn sau.
        catchError(() => of({
          status: 'error',
          orderId,
          message: 'Không tải được chi tiết đơn hàng.'
        } as OrderPageState))
      );
    })
  );

  // Chỉ một subscription vào toàn bộ đồ thị endpoint.
  readonly state: Signal<OrderPageState> = toSignal(this.state$, {
    initialValue: { status: 'idle' } as OrderPageState
  });

  selectOrder(id: string | null): void {
    const normalized = id?.trim() || null;
    this._selectedOrderId.set(normalized);
  }
}
```

Hàm này có thể đọc theo từng tầng:

1. `selectOrder('O-101')` cập nhật Signal ID. `toObservable` phát ID sau khi Angular đồng bộ giá trị; `distinctUntilChanged` bỏ một ID lặp.
2. `switchMap` ngoài **hủy toàn bộ nhánh của đơn cũ** khi có ID mới.
3. `getOrder(id)` chạy trước vì là nơi cung cấp `customerId` và `productId`.
4. `switchMap(order => ...)` trong nhánh thứ hai chỉ được gọi sau khi đơn phát dữ liệu. Nó tạo `forkJoin({ customer, products })` để chạy các GET độc lập song song.
5. `map` gắn sản phẩm vào từng dòng theo ID; không ghép theo **vị trí không có hợp đồng** giữa response và dòng đơn.
6. `startWith` đưa UI qua hai giai đoạn tải; `catchError` gói lỗi vào state để template không phải tự throw.
7. `toSignal` subscribe một lần trong facade, công bố state dưới dạng Signal chỉ đọc cho mọi component cần nó.

**Chính sách all-or-nothing:** Ở ví dụ trên, không thể hiện một chi tiết đơn hoàn chỉnh nếu thiếu dữ liệu khách hàng hoặc có lỗi tải một sản phẩm bắt buộc. Vì vậy lỗi của bất kỳ GET chi tiết nào làm nhánh chung thành `error`. Nếu sản phẩm là dữ liệu tùy chọn, nên thiết kế một chính sách **partial success** rõ ràng thay vì giấu lỗi bằng một object giả.

**Giới hạn của ví dụ:** Không có phương thức `reload()`; chọn lại đúng ID không tạo request mới do `distinctUntilChanged` và equality của Signal. Nếu cần refresh cùng ID, thêm một request key có `revision` hoặc một trigger refresh có chủ đích; đừng dựa vào việc tự `set` lại cùng chuỗi ID.

## 6. Component Angular chỉ đọc một kết quả nhất quán

```ts
import { Component, inject } from '@angular/core';
import { OrderDetailsFacade } from './order-details.facade';

@Component({
  selector: 'app-order-details',
  standalone: true,
  template: `
    <label for="order-id">Mã đơn hàng</label>
    <input id="order-id" #orderId />
    <button type="button"
            (click)="facade.selectOrder(orderId.value)">
      Xem đơn
    </button>

    @let vm = facade.state();
    @switch (vm.status) {
      @case ('idle') {
        <p>Chọn đơn hàng để xem chi tiết.</p>
      }
      @case ('loading-order') {
        <p role="status">Đang tải đơn hàng...</p>
      }
      @case ('loading-details') {
        <p role="status">Đang tải khách hàng và sản phẩm...</p>
      }
      @case ('error') {
        <p role="alert">{{ vm.message }}</p>
      }
      @case ('success') {
        <h2>Đơn {{ vm.order.id }}</h2>
        <p>Khách hàng: {{ vm.customer.displayName }}</p>

        @for (line of vm.lines; track line.lineId) {
          <p>
            {{ line.product.name }} × {{ line.quantity }}
            — {{ line.product.priceCents }} xu / sản phẩm
          </p>
        } @empty {
          <p>Đơn hàng chưa có sản phẩm.</p>
        }
      }
    }
  `
})
export class OrderDetailsComponent {
  readonly facade = inject(OrderDetailsFacade);
}
```

Template chỉ nhìn một `OrderPageState`, nên không có tình huống “order mới nhưng customer cũ” do nhiều biến riêng lẻ chưa được đồng bộ. Trong nhánh `success`, TypeScript thu hẹp kiểu và biết `order`, `customer`, `lines` đã có. Nếu nhiều component cùng hiển thị một đơn, đặt facade ở phạm vi DI chung; không tạo một `toSignal(api.getOrder(...))` riêng trong mỗi component nếu mục tiêu là chia sẻ request.

Với dữ liệu liên quan tài khoản và quyền truy cập, đừng giữ `OrderDetailsFacade` của người dùng cũ trong một root singleton mà không reset khi đăng xuất hoặc đổi tài khoản. Phạm vi route/feature hoặc chính sách xóa state có thể phù hợp hơn.

## 7. Những trường hợp biên của `forkJoin()`

`forkJoin()` rất phù hợp với **HTTP GET hoàn tất sau một phản hồi**. Nó không chỉ chờ các nguồn phát lần đầu; nó chờ **tất cả hoàn tất** và phát giá trị cuối từ mỗi nguồn.

### 7.1. Danh sách rỗng

```ts
const productIds: readonly string[] = [];

// Không dùng forkJoin([]) khi đang mong đợi emission []:
// nó complete mà không phát giá trị kết quả.
const productDetails$ = productIds.length > 0
  ? forkJoin(productIds.map(id => api.getProduct(id)))
  : of([] as readonly Product[]);
```

Nếu inner Observable không phát lần nào rồi complete (ví dụ `EMPTY`), `forkJoin` của nhóm cũng có thể complete mà không phát một kết quả tổng hợp. Vì thế **không** coi `EMPTY` là “mảng rỗng”. Nếu mảng rỗng là kết quả hợp lệ, phải phát `[]` thực sự bằng `of([])`.

### 7.2. Một nguồn không complete

```ts
import { interval, take } from 'rxjs';

// Không phù hợp: interval() không complete nên forkJoin chờ mãi.
// forkJoin({ detail: api.getOrder('O-1'), live: interval(1000) });

// Khi nghiệp vụ cần đúng một snapshot, giới hạn nguồn liên tục.
const snapshot$ = interval(1000).pipe(take(1));
```

Khi thực sự muốn màn hình phản ứng liên tục với dữ liệu sống từ WebSocket/stream, `combineLatest` có thể phù hợp hơn, sau khi mọi nguồn đã phát ít nhất một giá trị. Nhưng thay `forkJoin` bằng `combineLatest` vô điều kiện có thể làm nhiều lần phát state mới, và các snapshot giữa các luồng có thể khác phiên bản nếu backend không cung cấp cơ chế đồng bộ.

### 7.3. Một endpoint bị lỗi

Mặc định, một lỗi trong `forkJoin` làm Observable tổng lỗi và unsubscribe các nguồn còn lại. Quy tắc này tốt cho dữ liệu **bắt buộc đầy đủ**. Với nguồn **tùy chọn**, có thể bắt lỗi tại từng nhánh:

```ts
interface Promotion {
  readonly code: string;
  readonly description: string;
}

const page$ = forkJoin({
  order: api.getOrder('O-101'),
  promotion: api.getPromotion('O-101').pipe(
    catchError(() => of(null as Promotion | null))
  )
});
```

Ví dụ `getPromotion()` là một phương thức API **giả định bổ sung**, không thuộc ba endpoint bắt buộc ở phần 4. Ở đây mất promotion không làm mất đơn chính, nhưng UI cần thể hiện `promotion === null` là “không có thông tin khuyến mãi đáng tin cậy”, không tùy tiện tuyên bố chắc chắn “đơn không có khuyến mãi”.

Nếu cần phân biệt **không có dữ liệu thật** và **tải lỗi**, dùng một union:

```ts
type OptionalResult<T> =
  | { readonly status: 'success'; readonly data: T }
  | { readonly status: 'error'; readonly message: string };

const optionalPromotion$ = api.getPromotion('O-101').pipe(
  map(data => ({
    status: 'success',
    data
  } as OptionalResult<Promotion>)),
  catchError(() => of({
    status: 'error',
    message: 'Không tải được khuyến mãi.'
  } as OptionalResult<Promotion>))
);
```

Như vậy một nhánh phụ không làm hỏng toàn bộ trang, nhưng lỗi vẫn được biểu diễn trung thực và kiểm thử được.

## 8. Ngăn kết quả lỗi thời khi người dùng đổi ID nhanh

Đây là lỗi phổ biến khi phối hợp nhiều endpoint. Giả sử:

```text
t0: Người dùng chọn O-101
t1: GET /orders/O-101 bắt đầu
t2: O-101 trả về customerId=C-1; GET /customers/C-1 đang chờ
t3: Người dùng chọn O-202
t4: Nhánh O-101 bị unsubscribe; request C-1 đang chờ bị hủy
t5: GET /orders/O-202 rồi các endpoint phụ thuộc chạy
t6: UI chỉ nhận success có orderId=O-202
```

`switchMap` **ngoài cùng theo ID** là ranh giới hủy quan trọng. Nó hủy cả nhóm request đang chạy của ID cũ, không chỉ endpoint đầu. Nếu chỉ dùng `switchMap` cho request order nhưng tạo các `subscribe()` con thủ công, hủy nhánh ngoài không quản lý được vòng đời những subscription đã tách ra.

Một lưu ý về Signal ↔ RxJS: `toObservable(signal)` phát theo lịch đồng bộ Signals của Angular, vì vậy nếu `selectOrder('O-101')` và `selectOrder('O-202')` được gọi liên tục trước khi nguồn ổn định, Observable có thể chỉ phát ID cuối. Đây là hành vi phù hợp cho “đơn hiện tại”, nhưng **không phải** cơ chế ghi lại mọi thao tác mà người dùng đã thực hiện.

**Hủy trên client không đảo ngược tác dụng phụ server.** Trong ví dụ này chỉ dùng HTTP GET đọc dữ liệu. Nếu xử lý POST thanh toán hoặc thay đổi đơn, cần action nghiệp vụ riêng và idempotency để bảo đảm không gửi trùng. Không thay `switchMap` vào mọi mutation chỉ để “lấy mới nhất” vì các request đã gửi có thể vẫn được xử lý ở server.

## 9. Chiến lược song song, N+1 và giới hạn đồng thời

Sau khi có một đơn chứa 200 dòng sản phẩm, cách gọi `forkJoin(order.lines.map(getProduct))` có thể tạo số request quá lớn. Ví dụ facade đã dùng `Set` để loại ID trùng, nhưng nếu có 150 sản phẩm **khác nhau** thì vẫn tạo 150 GET.

Các hướng cải thiện theo yêu cầu thực tế:

- **Bulk endpoint:** Nếu backend hỗ trợ `POST /api/products/batch` hoặc `GET /api/products?ids=...` với giới hạn phù hợp, một request gộp có thể tốt hơn N GET. Chỉ dùng POST batch như một lệnh đọc khi hợp đồng API nói rõ, không tự mặc định request đó là mutation.
- **Giới hạn concurrency:** Dùng RxJS `from(ids)` + `mergeMap(id => api.getProduct(id), concurrency)` + `toArray()` để giới hạn số GET đồng thời; kết quả cần gắn theo ID để tránh dựa vào thứ tự hoàn tất.
- **Chia sẻ/cache theo khóa:** Nếu nhiều đơn cần cùng một sản phẩm, dùng cache với key đầy đủ và chính sách TTL/invalidation; đừng cache dữ liệu nhạy cảm chung giữa tài khoản.
- **Thay đổi hợp đồng API:** Endpoint `GET /orders/:id/details` có thể trả sẵn dữ liệu khách hàng/sản phẩm cần hiển thị, giúp tránh chuỗi nhiều round-trip.

Ví dụ tải product theo ID với giới hạn tối đa bốn request cùng lúc:

```ts
import { from, mergeMap, toArray } from 'rxjs';

const products$ = from(productIds).pipe(
  mergeMap(id => api.getProduct(id), 4),
  toArray()
);
```

`toArray()` phát mảng sau khi tất cả inner Observable hoàn tất. **Thứ tự mảng có thể phụ thuộc thời điểm phản hồi**, nên luôn kết hợp sản phẩm bằng `product.id`, không giả định item thứ n khớp `productIds[n]`. Nếu `productIds` rỗng, `from([]).pipe(toArray())` vẫn phát `[]` và complete; khác với `forkJoin([])`.

Tối ưu sau khi đã đo số request, latency và tải API thực tế. Không phải số lượng lớn hơn một là lý do bắt buộc phải tạo cache phức tạp.

## 10. Tích hợp với httpResource, Signals và NgRx

Trong Angular hiện đại, `httpResource()` cho phép request GET phụ thuộc Signal và cung cấp trạng thái loading/error/value. Có thể tạo các resource phụ thuộc theo chuỗi: resource đầu tải order, resource sau chỉ tạo request khi `order.hasValue()` và khóa phụ thuộc đã hợp lệ. Nhưng cách này cần thiết kế trạng thái nhất quán giữa các resource và kiểm tra rõ dữ liệu cũ khi ID đổi.

Với một trang cần **một snapshot tổng hợp nhất quán** từ nhiều HTTP GET, một pipeline RxJS dùng `switchMap` và `forkJoin` thường dễ thể hiện thứ tự, cancellation và lỗi hơn. `httpResource` phù hợp khi các resource có vòng đời/khả năng refresh độc lập và từng resource là một phần state có ý nghĩa riêng.

Trong NgRx, có thể điều phối chuỗi phụ thuộc từ một action như `orderSelected({ id })`:

```ts
// Phác thảo trong NgRx Effect: api và actions$ được inject phù hợp.
loadOrderDetails$ = createEffect(() =>
  this.actions$.pipe(
    ofType(orderSelected),
    switchMap(({ id }) =>
      this.api.getOrder(id).pipe(
        switchMap(order =>
          forkJoin({
            customer: this.api.getCustomer(order.customerId),
            products: order.lines.length
              ? forkJoin(
                  Array.from(new Set(order.lines.map(l => l.productId)))
                    .map(productId => this.api.getProduct(productId))
                )
              : of([])
          }).pipe(
            map(data => orderDetailsLoaded({ order, ...data }))
          )
        ),
        catchError(() => of(orderDetailsFailed({ id })))
      )
    )
  )
);
```

Đoạn NgRx trên là **phác thảo**, giả định đã khai báo/import `createEffect`, `ofType`, `orderSelected`, `orderDetailsLoaded`, `orderDetailsFailed` và các dependency. Nó minh họa việc dùng **cùng đồ thị dependency trong NgRx Effects**; phần tổ chức action/reducer/selector cụ thể thuộc cấu trúc feature của ứng dụng. Đừng dispatch cùng action load ở mọi component nếu muốn tránh request trùng; route/facade nên sở hữu điểm kích hoạt và Store nên giữ kết quả tập trung.

## 11. Kiểm thử với HttpTestingController: chứng minh thứ tự và cancellation

Một bài test quan trọng là bảo đảm **GET khách hàng/sản phẩm không chạy trước GET đơn hàng**. Test thứ hai bảo đảm **đổi orderId hủy cả nhánh cũ**. Vì ví dụ dùng `toObservable(signal)`, sau khi thay ID ta cho Angular đồng bộ công việc effect trước khi kiểm tra request.

### 11.1. Setup

```ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';

describe('OrderDetailsFacade', () => {
  let facade: OrderDetailsFacade;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        OrderDetailsFacade,
        OrdersApi,
        provideHttpClient(),
        provideHttpClientTesting()
      ]
    });
    facade = TestBed.inject(OrderDetailsFacade);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('chỉ gọi nhánh phụ thuộc sau khi có order', () => {
    facade.selectOrder('O-101');
    TestBed.tick();

    const orderReq = httpMock.expectOne('/api/orders/O-101');
    expect(facade.state().status).toBe('loading-order');

    // Chưa có ID khách hàng/sản phẩm trước response order.
    httpMock.expectNone('/api/customers/C-1');
    httpMock.expectNone('/api/products/P-1');

    orderReq.flush({
      id: 'O-101',
      customerId: 'C-1',
      lines: [
        { lineId: 'L-1', productId: 'P-1', quantity: 2 },
        { lineId: 'L-2', productId: 'P-2', quantity: 1 }
      ]
    });

    expect(facade.state().status).toBe('loading-details');

    // Các GET sau có thể cùng hoạt động.
    const customerReq = httpMock.expectOne('/api/customers/C-1');
    const p1 = httpMock.expectOne('/api/products/P-1');
    const p2 = httpMock.expectOne('/api/products/P-2');

    p1.flush({ id: 'P-1', name: 'Sách Signals', priceCents: 100000 });
    p2.flush({ id: 'P-2', name: 'Sách RxJS', priceCents: 80000 });
    // Chưa đủ response nên vẫn phải chờ customer.
    expect(facade.state().status).toBe('loading-details');

    customerReq.flush({ id: 'C-1', displayName: 'Lan' });
    const state = facade.state();
    expect(state.status).toBe('success');
    if (state.status !== 'success') return;

    expect(state.orderId).toBe('O-101');
    expect(state.customer.displayName).toBe('Lan');
    expect(state.lines.map(line => line.product.id))
      .toEqual(['P-1', 'P-2']);
  });
});
```

`TestBed.tick()` đồng bộ các tác vụ phản ứng còn chờ của Angular; nó không phải `tick()` của `fakeAsync` dùng tiến đồng hồ ảo. Tùy phiên bản Angular, có thể cần dùng API đồng bộ test phù hợp hoặc `whenStable()` nếu quá trình tạo resource/request được lên lịch theo chu kỳ riêng.

### 11.2. Test hủy request cũ và không trộn kết quả

```ts
it('hủy order cũ khi người dùng chọn order mới', () => {
  facade.selectOrder('O-old');
  TestBed.tick();
  const oldRequest = httpMock.expectOne('/api/orders/O-old');

  facade.selectOrder('O-new');
  TestBed.tick();
  expect(oldRequest.cancelled).toBe(true);

  const newRequest = httpMock.expectOne('/api/orders/O-new');
  newRequest.flush({
    id: 'O-new',
    customerId: 'C-new',
    lines: [] // Đảm bảo nhánh không có product vẫn phát kết quả.
  });

  const customerReq = httpMock.expectOne('/api/customers/C-new');
  customerReq.flush({ id: 'C-new', displayName: 'Minh' });

  const state = facade.state();
  expect(state.status).toBe('success');
  if (state.status !== 'success') return;
  expect(state.orderId).toBe('O-new');
  expect(state.lines).toEqual([]);
  httpMock.expectNone('/api/products/P-old');
});
```

Đây là test thay ID **trước khi response đơn cũ hoàn thành**, nên chứng minh hủy GET order cũ. Muốn chứng minh hủy cả request phụ thuộc sâu, test thêm tình huống `O-old` đã flush và `C-old/P-old` đang chờ, sau đó chọn `O-new` và assert `cancelled === true` trên từng `TestRequest` cũ. Đừng chỉ assert cuối cùng có đúng ID: test đó có thể bỏ lọt request thừa.

### 11.3. Test lỗi và khả năng phục hồi khi chọn đơn mới

```ts
it('chuyển lỗi thành state nhưng vẫn tải được ID tiếp theo', () => {
  facade.selectOrder('O-error');
  TestBed.tick();
  const request = httpMock.expectOne('/api/orders/O-error');
  request.flush('Server unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });
  expect(facade.state().status).toBe('error');

  facade.selectOrder('O-retry');
  TestBed.tick();
  const next = httpMock.expectOne('/api/orders/O-retry');
  next.flush({
    id: 'O-retry',
    customerId: 'C-retry',
    lines: []
  });
  httpMock.expectOne('/api/customers/C-retry')
    .flush({ id: 'C-retry', displayName: 'Hà' });
  expect(facade.state().status).toBe('success');
});
```

Vì `catchError` nằm **bên trong** nhánh của `switchMap` theo ID, lỗi của một lần chọn không kết thúc nguồn `orderId$`. Nếu đặt `catchError` sai vị trí và trả `of(errorState)` sau khi stream ngoài đã lỗi/complete, những lần chọn tiếp theo có thể không còn làm mới UI.

### 11.4. Những trường hợp biên nên thêm

| Dữ kiện/biến cố | Kỳ vọng |
| --- | --- |
| Chưa chọn ID | `idle`, không GET |
| Order không có dòng sản phẩm | Chỉ GET order và customer, `success.lines = []` |
| Hai dòng cùng `productId` | Một GET product cho ID đó, hai dòng vẫn được hiển thị |
| Một GET product lỗi | Trạng thái `error` theo chính sách all-or-nothing |
| Customer trả về chậm hơn product | Chưa success khi customer chưa complete |
| Thay ID trong khi các GET phụ thuộc đang chạy | Hủy các request cũ, không trộn dữ liệu |
| Thay ID liên tục trước khi Signal ổn định | Chỉ query cuối cùng có thể được phát ra |
| Response JSON sai định dạng | Bị chặn bởi validation nếu adapter đã triển khai |
| Component/facade bị hủy | Subscription do `toSignal` quản lý được dọn theo owner |

Không dùng HTTP server thật trong unit test. `HttpTestingController` cung cấp request giả, cho phép xác định chính xác endpoint nào được gọi, khi nào và được hủy ra sao. Với các phép tính thuần (như ghép `OrderLine` với `Product`), có thể tách thành hàm riêng và test trực tiếp không cần TestBed.

## 12. Bài thực hành: kết hợp đơn hàng, kho và vận chuyển

Một trang chi tiết đơn hàng cho phép chọn `orderId`. API có hợp đồng sau:

- `GET /api/orders/:id` trả `{ id, warehouseId, shippingAddressId, lines: [{ productId, quantity }] }`.
- `GET /api/warehouses/:warehouseId` trả kho xử lý đơn.
- `GET /api/addresses/:shippingAddressId` trả địa chỉ giao.
- `GET /api/inventory?warehouseId=...&productId=...` trả số lượng tồn của một sản phẩm tại kho.

**Yêu cầu thiết kế:** Chỉ được gọi kho/địa chỉ sau khi lấy đơn; tồn kho cần đồng thời biết `warehouseId` và từng `productId`. Hãy vẽ DAG, dùng `switchMap` để tải theo phụ thuộc và `forkJoin` cho các nhánh độc lập. Tránh gọi lặp inventory cho `productId` trùng; định nghĩa state `idle/loading-order/loading-details/success/error`. Khi người dùng đổi đơn, toàn bộ request của đơn cũ phải bị unsubscribe; không cho hiển thị kho mới với tồn kho của đơn cũ.

**Dữ kiện kiểm thử:** đơn `O-10` có kho `W-1`, địa chỉ `A-1` và ba dòng hàng gồm `P-1` số lượng 2, `P-2` số lượng 1 và `P-1` số lượng 3. Sau GET order, cần một GET kho, một GET địa chỉ và **hai** GET tồn kho cho `P-1`, `P-2` (không phải ba vì `P-1` lặp). Nếu tồn `P-1 = 4`, tổng nhu cầu của `P-1` là 5 nên thiếu 1; nếu tồn `P-2 = 2`, nhu cầu 1 nên không thiếu. Đừng tính tồn kho riêng rẽ cho mỗi dòng P-1 mà bỏ qua việc hai dòng cùng dùng một nguồn hàng.

**Tự đối chiếu:** Kiểm tra khi không có dòng hàng, luồng vẫn có thể phát success phù hợp mà không cần inventory GET. Khi GET tồn kho lỗi, hãy quyết định rõ cả trang báo lỗi hay chỉ cảnh báo tồn kho chưa xác định; không mặc định tồn kho 0 vì điều đó làm sai kết luận “thiếu hàng”. Khi đổi từ `O-10` sang `O-11`, những request W-1/A-1/inventory cũ còn chờ phải bị hủy hoặc không còn ảnh hưởng đến view model của O-11.

## 13. Checklist phối hợp endpoint phản ứng

1. **Đã xác định DAG chưa?** Ghi rõ khóa đầu vào của mỗi endpoint và bước nào có thể chạy song song.
2. **Đã chọn semantics khi nguồn đổi?** `switchMap` cho dữ liệu màn hình mới nhất; không áp dụng bừa cho mutation.
3. **Đã xử lý danh sách rỗng?** Tránh `forkJoin([])` hoặc Observable `EMPTY` khiến bước tổng hợp không phát giá trị.
4. **Có nguồn không complete?** `forkJoin` cần completion; dữ liệu sống có thể cần `combineLatest` hoặc snapshot giới hạn.
5. **Có nhiều request cho cùng ID không?** Dedup key, cache theo phạm vi hoặc cân nhắc bulk API.
6. **Có giới hạn số request đồng thời?** Với danh sách lớn, cân nhắc batch hoặc `mergeMap` với concurrency.
7. **Lỗi bắt ở đúng ranh giới?** Phân biệt endpoint bắt buộc và tùy chọn; cho phép nguồn ngoài phục vụ query kế tiếp.
8. **Trạng thái UI có nhất quán?** Một view model biểu diễn idle/loading/success/error, không trộn dữ liệu của hai ID.
9. **Có xác thực dữ liệu và quyền?** Kiểm tra JSON ngoài, xử lý ID đúng phạm vi tài khoản và không bỏ qua phân quyền backend.
10. **Vòng đời subscription đã rõ?** `toSignal` một lần trong owner phù hợp, `AsyncPipe` hoặc `takeUntilDestroyed` ở consumer RxJS.
11. **Có kiểm thử thứ tự request?** Không gọi nhánh phụ trước khi có khóa; xác nhận `expectOne()` cho từng endpoint.
12. **Có kiểm thử cancellation và lỗi?** Đổi ID khi request sâu còn chờ, lỗi một nhánh, chọn ID tiếp theo và trường hợp mảng rỗng.

## Kết luận

Kết hợp nhiều endpoint theo phụ thuộc dữ liệu không phải là lồng nhiều `subscribe()`. Hãy **mô hình hóa đồ thị request**, dùng `switchMap()` để đi từ kết quả trước tới request sau và hủy nhánh cũ khi dữ liệu đầu vào đổi; dùng `forkJoin()` khi cần gộp nhiều HTTP GET độc lập hoàn tất, cùng chính sách lỗi/rỗng rõ ràng. Trong Angular, công bố kết quả bằng một state Signal hoặc selector để template chỉ nhìn một snapshot nhất quán. Khi số lượng endpoint lớn, cân nhắc dedup, batch, giới hạn concurrency và cache có ranh giới quyền truy cập. Cuối cùng, dùng `HttpTestingController` kiểm chứng **đúng thứ tự phụ thuộc, đúng số request và đúng hành vi hủy/lỗi** — đây là nền tảng của HTTP phản ứng đáng tin cậy trong `ANGULAR_REACTIVE_PROGRAMMING`.
