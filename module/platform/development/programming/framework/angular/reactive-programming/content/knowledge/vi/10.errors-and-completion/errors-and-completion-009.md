# Chuyển lỗi kỹ thuật thành kiểu dữ liệu lỗi theo miền nghiệp vụ

## 1. Vì sao giao diện không nên hiểu trực tiếp lỗi HTTP?

Một màn hình Angular tải chi tiết sản phẩm có thể gặp nhiều tình huống: sản phẩm không tồn tại, người dùng chưa đăng nhập, không có quyền, dịch vụ tạm gián đoạn hoặc một lỗi lập trình chưa được dự kiến. Trong tầng HTTP, các tình huống đó thường xuất hiện dưới dạng `HttpErrorResponse`, mã trạng thái hoặc ngoại lệ JavaScript. Nhưng thông điệp mà giao diện cần hiển thị lại là **ý nghĩa nghiệp vụ**:

- “Không tìm thấy sản phẩm này” khác với “Bạn cần đăng nhập”.
- “Không có quyền xem sản phẩm” khác với “Máy chủ tạm thời không khả dụng”.
- “Chưa biết yêu cầu tạo đơn đã thành công chưa” khác với “Đơn hàng chắc chắn bị từ chối”.
- “Tải thành công danh sách rỗng” hoàn toàn khác với “Không thể tải danh sách”.

Nếu để component tự kiểm tra hàng loạt mã `401`, `403`, `404`, `503`, nhiều màn hình có thể diễn giải cùng một lỗi theo những cách khác nhau. Ngược lại, nếu mọi lỗi đều bị thay bằng `[]`, `null` hoặc `false`, ứng dụng sẽ **nói dối về dữ liệu**: người dùng thấy “không có sản phẩm” dù hệ thống thực sự không tải được.

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, chúng ta tổ chức trạng thái và luồng sự kiện bằng Angular Signals, RxJS và NgRx. Bài thuộc chương **Lỗi và hoàn tất** này tập trung vào ranh giới giữa lỗi kỹ thuật của Observable/HTTP và **kiểu dữ liệu lỗi có ý nghĩa trong miền nghiệp vụ** (*domain error*). Việc tách đúng ranh giới cũng giúp kiểm soát hủy request cũ, xử lý subscription và kiểm thử các chuyển đổi trạng thái.

**Sau bài học, bạn có thể:**

1. Phân biệt kênh `next`, `error`, `complete` và `unsubscribe` trong RxJS với trạng thái `failure` được biểu diễn như dữ liệu.
2. Thiết kế một *discriminated union* TypeScript cho lỗi nghiệp vụ và hàm ánh xạ lỗi kỹ thuật tại ranh giới API.
3. Dùng `catchError` để chuyển một lỗi HTTP thành một giá trị có kiểu, **mà không làm chết luồng thao tác UI**.
4. Chọn chính sách retry, fallback, ghi log và hiển thị thông báo phù hợp với từng loại lỗi.
5. Phân biệt lỗi đọc dữ liệu với kết quả chưa xác định của lệnh ghi có thể đã được máy chủ thực hiện.
6. Kết nối trạng thái lỗi vào Angular `toSignal()` hoặc `async` pipe và kiểm thử mapper, thứ tự phát cùng hành vi hủy yêu cầu cũ.

## 2. Lỗi trong Observable là một tín hiệu kết thúc, không phải một giá trị bình thường

Hợp đồng của Observable bao gồm ba loại thông báo:

| Thông báo | Vai trò | Có thể tiếp tục `next()` sau đó không? |
| --- | --- | --- |
| `next(value)` | Gửi một giá trị hợp lệ tới subscriber. | Có, cho tới khi luồng kết thúc. |
| `error(err)` | Thông báo nguồn đã thất bại và kết thúc subscription đó. | Không. |
| `complete()` | Thông báo nguồn hoàn tất thành công. | Không. |

`unsubscribe()` là thao tác **consumer dừng theo dõi**, không phải một thông báo `complete` hay `error` được gửi cho observer.

```ts
import { concat, of, throwError } from 'rxjs';

const source$ = concat(
  of(10, 20),
  throwError(() => new Error('Không thể tiếp tục')),
  of(30),
);

source$.subscribe({
  next: value => console.log('next:', value),
  error: error => console.log('error:', error.message),
  complete: () => console.log('complete'),
});

// next: 10
// next: 20
// error: Không thể tiếp tục
// Không có next: 30, không có complete.
```

`error` là **terminal event**: nếu không được xử lý bằng một toán tử khôi phục, nó chấm dứt chuỗi Observable đang theo dõi. Điều đó khác với một **giá trị dữ liệu** như `{ kind: 'failure', reason: 'not-found' }` được gửi bằng `next`. Một luồng có thể phát giá trị failure rồi tiếp tục nhận action khác, miễn là hợp đồng ứng dụng đã định nghĩa như vậy.

### Chuyển lỗi thành dữ liệu làm thay đổi kênh thông tin

```ts
import { catchError, of, throwError } from 'rxjs';

type Result =
  | { kind: 'success'; value: number }
  | { kind: 'failure'; reason: 'service-unavailable' };

const result$ = throwError(() => new Error('Network')).pipe(
  catchError(() =>
    of<Result>({ kind: 'failure', reason: 'service-unavailable' }),
  ),
);

result$.subscribe({
  next: result => console.log('next:', result),
  error: () => console.log('error'),
  complete: () => console.log('complete'),
});

// next: { kind: 'failure', reason: 'service-unavailable' }
// complete
```

`catchError` ở đây bắt lỗi của Observable phía trên rồi **thay thế nguồn thất bại bằng một Observable mới** do `of(...)` tạo ra. Vì vậy subscriber nhận một `Result.failure` trên kênh `next`, sau đó nguồn thay thế hoàn thành. **Nguồn cũ không được tiếp tục chạy** sau lỗi; muốn nhận những sự kiện mới từ một luồng UI lâu sống, phải đặt ranh giới bắt lỗi ở vị trí thích hợp, thường bên trong mỗi yêu cầu con của `switchMap`.

### Khi nào vẫn giữ lỗi ở kênh `error`?

Không phải mọi ngoại lệ đều nên tự động biến thành failure có thể phục hồi. Lỗi lập trình như truy cập sai thuộc tính, vi phạm bất biến nội bộ hoặc hợp đồng dữ liệu hỏng cần được phát hiện, ghi nhận và sửa. `catchError` có thể bắt cả ngoại lệ do toán tử phía trên ném ra; vì vậy nên đặt nó quanh **ranh giới có chính sách xử lý lỗi rõ ràng**, không bao bọc cả hệ thống bằng một `catchError(() => of([]))` che mọi vấn đề.

## 3. Lỗi kỹ thuật khác lỗi nghiệp vụ như thế nào?

**Lỗi kỹ thuật** mô tả cơ chế thất bại: lỗi mạng, `HttpErrorResponse`, mã HTTP, timeout, payload không hợp lệ, lỗi chuyển đổi JSON, exception SDK. **Lỗi nghiệp vụ** mô tả điều người dùng hoặc quy trình có thể làm tiếp: đăng nhập, bỏ qua một mục không tồn tại, sửa dữ liệu, giải quyết xung đột phiên bản, thử lại khi dịch vụ ổn định, hoặc kiểm tra kết quả thao tác chưa xác định.

Ví dụ với endpoint `GET /api/products/{id}`:

| Quan sát ở tầng kỹ thuật | Cách diễn giải ở miền sản phẩm nếu API có hợp đồng tương ứng | Hành vi UI điển hình |
| --- | --- | --- |
| HTTP `404` | `product-not-found` | “Sản phẩm không tồn tại hoặc không còn khả dụng”. |
| HTTP `401` | `authentication-required` | Mời đăng nhập; giữ đích điều hướng nếu phù hợp. |
| HTTP `403` | `access-denied` | “Bạn không có quyền xem sản phẩm”. |
| HTTP `503` | `temporarily-unavailable` | Báo tạm gián đoạn; có thể cho thử lại. |
| `status = 0`, lỗi kết nối/truyền tải | `connection-problem` hoặc `temporarily-unavailable` | Đề nghị kiểm tra kết nối hoặc thử lại có giới hạn. |
| HTTP `200` với danh sách `[]` ở endpoint tìm kiếm | **Thành công với dữ liệu rỗng** | “Không tìm thấy kết quả phù hợp”. |
| Payload có cấu trúc không đúng hợp đồng | `unexpected` / lỗi tích hợp | Báo sự cố chung, ghi telemetry đã lọc dữ liệu. |

**Bảng này là chính sách ví dụ, không phải quy tắc phổ quát cho mọi API.** `404` của đường dẫn sản phẩm có thể là “không tìm thấy sản phẩm”, nhưng `404` của một route không tồn tại do cấu hình sai lại là lỗi tích hợp. `status = 0` trong Angular có nhiều nguyên nhân khả dĩ như kết nối, chặn CORS hoặc lỗi tầng truyền tải; không nên khẳng định chắc chắn “người dùng đang offline”. `5xx` không tự chứng minh một thao tác ghi đã bị rollback.

Trước khi viết mapper, phải có **hợp đồng endpoint**: HTTP status nào đại diện cho tình huống nào, mã lỗi có cấu trúc ra sao, retry có được phép không, và mã nào báo kết quả cuối của giao dịch.

## 4. Thiết kế kiểu lỗi nghiệp vụ tường minh

Thay vì để component giữ `HttpErrorResponse`, tạo một union mô tả những tình huống giao diện có thể xử lý:

```ts
export type CatalogProblem =
  | { kind: 'product-not-found'; productId: string }
  | { kind: 'authentication-required' }
  | { kind: 'access-denied' }
  | { kind: 'temporarily-unavailable' }
  | { kind: 'unexpected' };

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}
```

`kind` là một *discriminant*: TypeScript có thể thu hẹp kiểu ở từng nhánh `switch` hoặc `if`. Trường `productId` chỉ tồn tại khi thật sự cần diễn đạt sản phẩm không tìm thấy. Các thành phần giao diện không cần hiểu mã HTTP hoặc truy cập `error.error` thô.

### Mapper thuần từ lỗi kỹ thuật sang domain problem

```ts
import { HttpErrorResponse } from '@angular/common/http';

export function toCatalogProblem(
  error: unknown,
  productId: string,
): CatalogProblem {
  if (!(error instanceof HttpErrorResponse)) {
    return { kind: 'unexpected' };
  }

  switch (error.status) {
    case 401:
      return { kind: 'authentication-required' };
    case 403:
      return { kind: 'access-denied' };
    case 404:
      return { kind: 'product-not-found', productId };
    case 0:
    case 502:
    case 503:
    case 504:
      return { kind: 'temporarily-unavailable' };
    default:
      return { kind: 'unexpected' };
  }
}
```

Các tính chất đáng giữ:

1. **Nhận `unknown`, không giả định mọi exception là HTTP.** Nếu request hoặc toán tử tạo lỗi không mong đợi, mapper vẫn cho một kết quả có kiểu.
2. **Có ngữ cảnh nghiệp vụ.** `404` được diễn giải trong phạm vi *lấy chi tiết một sản phẩm*, dùng `productId` mà caller đã biết.
3. **Không rò thông tin nội bộ.** Không chuyển trực tiếp `HttpErrorResponse.message`, stack trace, nội dung server hoặc URL nội bộ sang UI.
4. **Dễ kiểm thử.** Mapper là hàm thuần: cùng đầu vào và hợp đồng endpoint thì cho cùng `CatalogProblem`.
5. **Dễ mở rộng có kiểm soát.** Nếu backend cung cấp mã lỗi mới, thêm nhánh rõ ràng thay vì cho mọi consumer đoán từ chuỗi thông báo.

Ví dụ giao diện quyết định thông điệp từ domain problem:

```ts
export function catalogProblemMessage(problem: CatalogProblem): string {
  switch (problem.kind) {
    case 'product-not-found':
      return 'Sản phẩm không còn tồn tại.';
    case 'authentication-required':
      return 'Vui lòng đăng nhập để xem sản phẩm.';
    case 'access-denied':
      return 'Bạn không có quyền xem sản phẩm này.';
    case 'temporarily-unavailable':
      return 'Dịch vụ tạm thời không khả dụng. Hãy thử lại.';
    case 'unexpected':
      return 'Đã xảy ra sự cố khi tải sản phẩm.';
  }
}
```

Các chuỗi trên dùng để minh họa; ứng dụng đa ngôn ngữ thường ánh xạ `kind` sang khóa dịch i18n thay vì hard-code thông báo trong service. Nếu thiết kế cần xử lý toàn diện khi bổ sung nhánh mới, có thể dùng `assertNever` trong `default` để trình biên dịch cảnh báo khi quên cập nhật.

## 5. Tách trạng thái tải và loại lỗi thành kiểu dữ liệu

`CatalogProblem` trả lời “thất bại thuộc loại gì?”. Còn **trạng thái tổng thể của màn hình** cần trả lời “chưa tải, đang tải, thành công hay thất bại?”.

```ts
export type ProductViewState =
  | { kind: 'idle' }
  | { kind: 'loading'; productId: string }
  | { kind: 'ready'; productId: string; product: Product }
  | { kind: 'failed'; productId: string; problem: CatalogProblem };
```

Nhờ union này:

- `loading` **không có `product`**: UI không thể vô tình trình bày giá bằng 0 như dữ liệu đã tải.
- `ready` mang `Product` thực tế: giá `0` có thể là dữ liệu hợp lệ nếu API xác nhận.
- `failed` mang `CatalogProblem`: UI có thể hiển thị thông báo và nút phù hợp với lỗi.
- `idle` biểu diễn trạng thái chưa có sản phẩm được chọn; không nhầm với tải thất bại.

Một cách khác là loại tổng quát `Result<T, E> = Success<T> | Failure<E>`, rồi tách `loading` sang state của request. Hai cách đều hợp lệ nếu giữ ngữ nghĩa rõ ràng. Điều không nên làm là trộn `product: Product | null` với một số cờ không đồng bộ rồi tạo ra các trạng thái mâu thuẫn như `isLoading = true` và `hasError = true` mà không biết cần ưu tiên điều gì.

### Sơ đồ chuyển trạng thái

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: Chọn sản phẩm
    Loading --> Ready: HTTP thành công
    Loading --> Failed: HTTP lỗi được phân loại
    Ready --> Loading: Chọn sản phẩm khác / tải lại
    Failed --> Loading: Thử lại / chọn sản phẩm khác
    Loading --> Idle: Bỏ chọn sản phẩm
    Ready --> Idle: Bỏ chọn sản phẩm
    Failed --> Idle: Bỏ chọn sản phẩm
```

Chuyển từ `Loading` của sản phẩm A sang `Loading` của sản phẩm B không có nghĩa request A đã bị rollback ở server; đối với yêu cầu GET, điều ta cần là kết quả A **không còn được dùng để hiển thị B**. Tính đúng đắn đó được xử lý ở tầng điều phối Observable, ví dụ `switchMap`.

## 6. Bắt lỗi ở đúng ranh giới: để luồng UI tiếp tục hoạt động

Giả sử `selectedProductId$` phát ID mỗi khi người dùng chọn một sản phẩm. Với mỗi ID, `HttpClient.get()` tạo một Observable riêng. Khi request lỗi, ta muốn **chỉ lần tải đó thất bại**; việc chọn sản phẩm khác sau này vẫn phải hoạt động.

### Cách nên dùng: `catchError` bên trong `switchMap`

```ts
import { HttpClient } from '@angular/common/http';
import {
  Observable,
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

export function loadProduct$(
  http: HttpClient,
  productId: string,
): Observable<ProductViewState> {
  const safeId = encodeURIComponent(productId);

  return http.get<Product>('/api/products/' + safeId).pipe(
    map((product): ProductViewState => ({
      kind: 'ready',
      productId,
      product,
    })),
    catchError((error: unknown) =>
      of<ProductViewState>({
        kind: 'failed',
        productId,
        problem: toCatalogProblem(error, productId),
      }),
    ),
    startWith({ kind: 'loading', productId } as ProductViewState),
  );
}

export function buildProductView$(
  selectedProductId$: Observable<string | null>,
  http: HttpClient,
): Observable<ProductViewState> {
  return selectedProductId$.pipe(
    switchMap(productId =>
      productId === null
        ? of<ProductViewState>({ kind: 'idle' })
        : loadProduct$(http, productId),
    ),
  );
}
```

Đường đi khi gặp lỗi:

```text
selectedProductId$             A                  B
                                 |                  |
switchMap                  GET /A             GET /B
                                 |                  |
                              HTTP 404           HTTP 200
                                 |                  |
catchError nội bộ         failed(not-found)   ready(product B)
                                 |                  |
ProductViewState$         vẫn hoạt động -> nhận được B
```

`catchError` của mỗi request chuyển **lỗi lần tải hiện hành** thành một state có ý nghĩa. Observable bên trong sau đó hoàn tất, nhưng `selectedProductId$` ở ngoài vẫn còn sống, nên người dùng có thể chọn B và tải tiếp.

`startWith` ở nhánh con phát `loading` **mỗi lần có request mới**, không chỉ lần đầu của ứng dụng. `switchMap` ngắt subscription nhánh A khi ID mới đến, ngăn response A đã lỗi thời cập nhật UI của B. Với GET, điều này thường phù hợp; đối với thao tác ghi, việc ngắt subscription không bảo đảm máy chủ đã hủy tác vụ.

### Sai vị trí: `catchError` chỉ ở ngoài `switchMap`

```ts
// Minh họa anti-pattern: lỗi của A kết thúc cả chuỗi chọn sản phẩm.
const broken$ = selectedProductId$.pipe(
  switchMap(productId => http.get<Product>('/api/products/' + productId)),
  catchError(() => of<Product | null>(null)),
);
```

Khi request A lỗi, `catchError` bên ngoài thay **toàn bộ chuỗi** bằng `of(null)`, phát một giá trị rồi complete. Những ID tiếp theo ở `selectedProductId$` sẽ không còn được xử lý bởi subscription này. Hơn nữa, `null` không cho biết lỗi là “không có sản phẩm”, “không có quyền” hay “dịch vụ lỗi”.

Vị trí `catchError` phải phản ánh **ranh giới lỗi mà ứng dụng muốn khôi phục**. Đặt trong `switchMap` giúp khôi phục từng request; đặt ngoài có thể phù hợp nếu một lỗi thực sự phải kết thúc toàn bộ luồng công việc nhưng không phù hợp với tương tác tìm kiếm có thể tiếp tục.

### `catchError` không có nghĩa thử lại yêu cầu

`catchError(() => of(failure))` **không thực hiện HTTP request lần thứ hai**. Nó biến lỗi thành dữ liệu. Nếu nghiệp vụ cần retry, phải chủ động dùng `retry` với giới hạn, chính sách chọn lỗi và thời gian chờ; không đánh đồng retry với xử lý lỗi thành domain state.

## 7. Tích hợp Angular: component chỉ hiểu trạng thái miền nghiệp vụ

Đoạn ví dụ sau dùng Angular standalone component và `toSignal()`. API giả định ứng dụng đã cấu hình `provideHttpClient()`, `provideRouter(...)` và route có tham số `productId`.

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { ActivatedRoute } from '@angular/router';
import { distinctUntilChanged, map } from 'rxjs';
import {
  buildProductView$,
  catalogProblemMessage,
} from './product-view-state';
import type { ProductViewState } from './product-view-state';

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (view(); as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Hãy chọn một sản phẩm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải sản phẩm {{ state.productId }}...</p>
        }
        @case ('ready') {
          <h2>{{ state.product.name }}</h2>
          <p>Giá: {{ state.product.price }} đ</p>
        }
        @case ('failed') {
          <p role="alert">{{ message(state) }}</p>
        }
      }
    }
  `,
})
export class ProductDetailComponent {
  private readonly route = inject(ActivatedRoute);
  private readonly http = inject(HttpClient);

  private readonly productId$ = this.route.paramMap.pipe(
    map(params => params.get('productId')),
    distinctUntilChanged(),
  );

  readonly view = toSignal(
    buildProductView$(this.productId$, this.http),
    { initialValue: { kind: 'idle' } as ProductViewState },
  );

  message(state: Extract<ProductViewState, { kind: 'failed' }>): string {
    return catalogProblemMessage(state.problem);
  }
}
```

Component có rất ít trách nhiệm:

1. Route cung cấp ID hiện hành.
2. Hàm xây dựng luồng thực hiện HTTP, chuyển lỗi kỹ thuật thành `ProductViewState.failed` và xử lý hủy request cũ qua `switchMap`.
3. Template render các trường hợp `idle/loading/ready/failed`. Không có `if (error.status === 404)` trong component.
4. `toSignal()` quản lý subscription theo vòng đời injection context của component. Khi component bị phá hủy, subscription và các HTTP Observable đang chạy bên dưới được hủy đăng ký.
5. `initialValue: idle` được dùng vì `route.paramMap` có thể chưa phát tại thời điểm dựng Signal; không cần `requireSync: true` nếu không có bảo đảm phát đồng bộ.

**Lưu ý thực hành:** hàm `message()` đơn giản ở ví dụ; khi xử lý thông báo phức tạp, i18n hoặc nội dung dẫn xuất, có thể chuyển việc ánh xạ thông báo sang `computed`, selector hoặc một presenter có kiểm thử riêng. Không nên ghi log raw HTTP error ngay trong template.

## 8. Không biến dữ liệu rỗng, lỗi và hủy subscription thành một trạng thái

Ba tình huống có thể khiến giao diện không hiển thị danh sách nhưng có ý nghĩa hoàn toàn khác nhau:

| Tình huống | Kênh RxJS / dữ liệu | Trạng thái nghiệp vụ phù hợp |
| --- | --- | --- |
| API tìm kiếm trả HTTP thành công với `[]` | `next([])` rồi `complete()` | `ready([])` hoặc `empty-success` theo giao diện. |
| API trả `404` hoặc `503` | `error(HttpErrorResponse)` | `failed(problem)` sau khi phân loại. |
| Người dùng đổi tìm kiếm, inner cũ bị `unsubscribe()` | Không có `next` hay `complete` bắt buộc từ inner đã hủy | Nhánh mới phát `loading`/`ready` của truy vấn mới. |
| API trả `204 No Content` theo hợp đồng | Thành công không có body nghiệp vụ | `ready(undefined)` hoặc một success state riêng nếu endpoint quy định. |
| Nguồn hoàn thành mà không phát giá trị | `complete()` không có `next` | Cần chính sách riêng; không tự giả định lỗi hoặc kết quả rỗng hợp lệ. |

`catchError(() => of([]))` có thể phù hợp với một phép tính **đã được đặc tả** là “khi nguồn phụ thất bại, bỏ qua phần đó và tiếp tục với mảng rỗng”. Tuy nhiên, với danh sách sản phẩm chính của trang, nó thường là lựa chọn sai: nó làm mất thông tin rằng dữ liệu chưa tải thành công.

### `complete()` không phải một trạng thái UI “thành công”

Một HTTP Observable thường phát dữ liệu rồi complete. Giao diện dựa vào **giá trị `ready`** để xác nhận kết quả, không dựa vào callback `complete` để tự tạo dữ liệu chưa biết. Nếu một nguồn có thể complete mà không phát, cần quyết định theo hợp đồng:

```ts
import { EMPTY, defaultIfEmpty, map } from 'rxjs';

type CountState =
  | { kind: 'ready'; count: number }
  | { kind: 'empty-source' };

const countState$ = EMPTY.pipe(
  map((count: number): CountState => ({ kind: 'ready', count })),
  defaultIfEmpty({ kind: 'empty-source' } as CountState),
);

// Nguồn hoàn thành rỗng -> phát { kind: 'empty-source' }.
```

`defaultIfEmpty` được dùng khi **sự kiện hoàn thành rỗng tự nó có ý nghĩa**. Không nên gán bừa `count = 0` nếu nguồn chưa chứng minh số đếm thật bằng 0.

### `finalize()` không phải bằng chứng thành công hay thất bại

`finalize(callback)` chạy khi Observable kết thúc vì `complete`, `error` hoặc `unsubscribe`:

```ts
import { finalize } from 'rxjs';

const subscription = request$.pipe(
  finalize(() => console.log('Đã kết thúc vòng đời subscription')),
).subscribe();

subscription.unsubscribe();
// finalize chạy dù không có thông báo thành công từ máy chủ.
```

`request$` trong ví dụ là một Observable đã được định nghĩa. `finalize` phù hợp để dọn tài nguyên hoặc theo dõi vòng đời subscription; đừng đặt `state = success` hoặc `state = rejected` vào đó nếu chưa có **kết quả nghiệp vụ xác nhận**.

## 9. Khi nào retry và khi nào nên để người dùng xử lý?

Một lợi ích của domain problem là UI không cần tự đoán từ mọi status HTTP. Hệ thống có thể gắn **khả năng thử lại** hoặc hành động đề xuất cho từng loại lỗi.

| Domain problem | Có nên retry tự động không? | Hướng xử lý thông thường |
| --- | --- | --- |
| `product-not-found` | Thường không | Trở về danh sách, đổi ID hoặc báo sản phẩm đã bị xóa. |
| `authentication-required` | Không nên lặp lại request vô hạn | Đăng nhập hoặc làm mới phiên theo quy trình xác thực rõ ràng. |
| `access-denied` | Không | Xin quyền hoặc thông báo hạn chế truy cập. |
| `temporarily-unavailable` | Có thể, **có giới hạn** với thao tác đọc an toàn | Backoff, nút thử lại, thông báo gián đoạn. |
| `unexpected` | Không mặc định | Ghi telemetry, hiển thị lỗi chung, đánh giá nguyên nhân. |

`status = 0` không chắc là lỗi tạm thời; có thể do CORS, cấu hình hoặc lỗi không thể tự hết. Vì vậy tự retry chỉ là **chính sách thử có giới hạn**, không phải khẳng định nguyên nhân lỗi.

### Retry có điều kiện cho GET an toàn

Ví dụ dưới đây thử lại tối đa hai lần khi gặp một số lỗi vận chuyển hoặc lỗi server có khả năng tạm thời:

```ts
import { HttpErrorResponse, HttpClient } from '@angular/common/http';
import {
  Observable,
  retry,
  throwError,
  timer,
} from 'rxjs';

function isPotentiallyTransient(error: unknown): boolean {
  return error instanceof HttpErrorResponse &&
    [0, 502, 503, 504].includes(error.status);
}

function getProductWithLimitedRetry(
  http: HttpClient,
  id: string,
): Observable<Product> {
  return http.get<Product>(
    '/api/products/' + encodeURIComponent(id),
  ).pipe(
    retry({
      count: 2,
      delay: (error, retryCount) => {
        if (!isPotentiallyTransient(error)) {
          return throwError(() => error);
        }

        // 250 ms cho lần retry 1, 500 ms cho lần retry 2.
        return timer(250 * 2 ** (retryCount - 1));
      },
    }),
  );
}
```

**Thứ tự quan trọng:** nếu cần kết hợp retry với chuyển thành domain state, đặt `retry(...)` **trước `catchError(...)`**. Khi hết số lần retry hoặc gặp lỗi không được retry, `catchError` mới ánh xạ lỗi cuối cùng thành `ProductViewState.failed`.

Không retry vô hạn, không gửi lại `POST` có tác dụng phụ chỉ vì kết nối bị ngắt. Ngay cả `GET` cũng cần cân nhắc tải máy chủ, hủy yêu cầu cũ và tốc độ phản hồi. Nếu ứng dụng dùng NgRx Effects hoặc một service chia sẻ, hãy xác định **một nơi sở hữu chính sách retry** để tránh nhiều tầng retry nhân số request ngoài dự kiến.

## 10. Với lệnh ghi, lỗi mạng có thể có nghĩa “chưa xác định kết quả”

Khi gửi `POST /api/orders`, client có thể mất kết nối sau khi server đã nhận yêu cầu. Trong RxJS, client quan sát thấy một `error`, nhưng server **có thể đã tạo đơn hàng**. Không được tự suy ra “đơn hàng chắc chắn thất bại” rồi tạo lệnh mới với định danh khác.

Thiết kế loại lỗi cho một lệnh có tác dụng phụ cần khác việc đọc sản phẩm:

```ts
export type SaveOrderProblem =
  | { kind: 'invalid-quantity'; minimum: number }
  | { kind: 'version-conflict' }
  | { kind: 'authentication-required' }
  | { kind: 'outcome-unknown'; operationId: string }
  | { kind: 'unexpected'; operationId: string };
```

Đây là **hợp đồng minh họa**:

- Server trả `422` với mã ứng dụng `QUANTITY_TOO_SMALL` và cam kết không áp dụng lệnh → `invalid-quantity`.
- Server trả `409` với mã `VERSION_CONFLICT`, cam kết từ chối thay đổi cũ → `version-conflict`.
- Response chưa về do mạng/timeout, hoặc server báo lỗi sau khi tác vụ có thể đã được ghi → `outcome-unknown`, cần xác minh theo `operationId`.
- Nếu server xác nhận cuối rằng thao tác không được áp dụng, có thể chuyển sang nhánh từ chối xác định; không được suy đoán điều đó chỉ từ kết nối bị mất.

### Không tin tuyệt đối phần thân lỗi từ server

`HttpErrorResponse.error` về mặt ngữ nghĩa là dữ liệu nhận được từ nguồn bên ngoài, có thể là JSON, text hoặc một đối tượng lỗi trình duyệt. Nếu API có schema như:

```json
{
  "code": "QUANTITY_TOO_SMALL",
  "details": { "minQuantity": 1 }
}
```

thì cần kiểm tra kiểu lúc chạy trước khi đọc. Ví dụ:

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' &&
    value !== null &&
    !Array.isArray(value);
}

function hasQuantityCode(body: unknown): boolean {
  return isRecord(body) &&
    body['code'] === 'QUANTITY_TOO_SMALL';
}

function mapSaveOrderProblem(
  error: unknown,
  operationId: string,
): SaveOrderProblem {
  if (!(error instanceof HttpErrorResponse)) {
    return { kind: 'outcome-unknown', operationId };
  }

  // Chỉ dùng quy tắc này nếu API cam kết 422 không ghi đơn.
  if (error.status === 422 && hasQuantityCode(error.error)) {
    return { kind: 'invalid-quantity', minimum: 1 };
  }

  // Chỉ dùng nếu server đảm bảo conflict là kết quả từ chối cuối.
  if (error.status === 409 &&
      isRecord(error.error) &&
      error.error['code'] === 'VERSION_CONFLICT') {
    return { kind: 'version-conflict' };
  }

  if (error.status === 401) {
    return { kind: 'authentication-required' };
  }

  // Không có chứng cứ kết thúc đáng tin cậy; cần kiểm tra trạng thái.
  return { kind: 'outcome-unknown', operationId };
}
```

Trong ví dụ, giá trị `minimum = 1` lấy từ **quy tắc nghiệp vụ đã biết**, không tin trực tiếp vào một số tùy ý do bên ngoài gửi. Ở ứng dụng thực, nếu ngưỡng do backend quyết định, cần schema validation tương ứng.

Để retry an toàn một lệnh ghi, backend phải hỗ trợ **idempotency key** theo cùng ý định và payload, đồng thời cung cấp cơ chế tra cứu trạng thái. RxJS, `catchError` hay `retry` không tự tạo tính idempotent ở server. Ngay cả nếu client unsubscribe hoặc HTTP bị abort, server vẫn có thể đã thực thi tác vụ; giao diện nên giữ `operationId` và xác minh kết quả trước khi cho phát lệnh mới.

## 11. Xử lý lỗi ở service, component hay NgRx Effects?

Một thiết kế dễ mở rộng có ba lớp:

```mermaid
flowchart TD
    HTTP["HTTP / SDK / Browser API"] --> MAP["Adapter: phân loại lỗi kỹ thuật"]
    MAP --> RESULT["Domain result: success / failure(problem)"]
    RESULT --> STATE["State: idle / loading / ready / failed"]
    STATE --> UI["Angular Signal / async pipe / NgRx selector"]
    UI --> ACTION["Người dùng: chọn lại / thử lại / đăng nhập"]
    ACTION --> HTTP
```

**Adapter/API layer** hiểu `HttpErrorResponse` và hợp đồng endpoint. **State layer** quyết định chuyển đổi state, ví dụ loading → failed. **UI layer** quyết định cách trình bày thông điệp hoặc điều hướng phù hợp với domain problem. Không nên cho mỗi component tự giải mã payload lỗi server.

### Nếu ứng dụng dùng NgRx

NgRx Effects thường nhận action yêu cầu tải, gọi HTTP rồi phát action thành công hoặc thất bại:

```ts
import { HttpClient } from '@angular/common/http';
import { inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { createAction, props } from '@ngrx/store';
import { catchError, map, of, switchMap } from 'rxjs';

export const loadProductRequested = createAction(
  '[Product] Load Requested',
  props<{ productId: string }>(),
);
export const loadProductSucceeded = createAction(
  '[Product] Load Succeeded',
  props<{ productId: string; product: Product }>(),
);
export const loadProductFailed = createAction(
  '[Product] Load Failed',
  props<{ productId: string; problem: CatalogProblem }>(),
);

export const loadProductEffect = createEffect(
  (
    actions$ = inject(Actions),
    http = inject(HttpClient),
  ) => actions$.pipe(
    ofType(loadProductRequested),
    switchMap(({ productId }) =>
      http.get<Product>(
        '/api/products/' + encodeURIComponent(productId),
      ).pipe(
        map(product => loadProductSucceeded({ productId, product })),
        catchError((error: unknown) =>
          of(loadProductFailed({
            productId,
            problem: toCatalogProblem(error, productId),
          })),
        ),
      ),
    ),
  ),
  { functional: true },
);
```

`loadProductFailed` là **một action chứa dữ liệu lỗi theo miền**, không phải kênh `error` chưa được xử lý từ Effect. Reducer có thể chuyển state sang `failed`, selector đưa state cho component. Nếu action tải A bị thay bởi B, reducer cũng nên bảo vệ việc kết quả thuộc đúng `productId` hiện hành khi nghiệp vụ yêu cầu; `switchMap` giải quyết việc hủy subscription cũ **trong pipeline Effect đang hoạt động**.

Đây là ví dụ NgRx theo cú pháp functional effect của các phiên bản hỗ trợ. Việc đăng ký effect, reducer và selector tùy kiến trúc dự án. NgRx không tự quyết định `404` là “sản phẩm không tồn tại”, không tự bảo đảm idempotency của lệnh ghi và không thay việc kiểm thử mapper.

## 12. Ghi log kỹ thuật nhưng không rò rỉ chi tiết cho người dùng

Một domain error đơn giản giúp UI không phụ thuộc vào chi tiết kỹ thuật, nhưng hoạt động vận hành vẫn cần biết **nguyên nhân và bối cảnh**. Có thể ghi telemetry tại biên xử lý, trước khi chuyển sang domain problem:

```ts
import { tap } from 'rxjs';

const request$ = http.get<Product>('/api/products/' + safeId).pipe(
  tap({
    error: (error: unknown) => {
      // Ví dụ: logger nội bộ được cung cấp qua DI.
      logger.recordProductLoadFailure({
        productId: safeId,
        category: error instanceof HttpErrorResponse
          ? 'http-error'
          : 'unexpected-error',
        status: error instanceof HttpErrorResponse
          ? error.status
          : undefined,
      });
    },
  }),
  map((product): ProductViewState => ({
    kind: 'ready',
    productId: safeId,
    product,
  })),
  catchError((error: unknown) => of<ProductViewState>({
    kind: 'failed',
    productId: safeId,
    problem: toCatalogProblem(error, safeId),
  })),
);
```

Mã này minh họa khi trong service đã có `http`, `safeId` và `logger`. Logger không ghi raw body, token, mật khẩu, URL có query nhạy cảm hoặc stack trace lên giao diện. Trong ứng dụng thật, sản phẩm ID cũng cần xem xét quy định dữ liệu cá nhân và chính sách telemetry; chỉ ghi những trường được phép.

Nếu logger itself ném exception bên trong `tap`, exception đó có thể trở thành lỗi của pipeline. Với telemetry không thiết yếu, nên đảm bảo cơ chế ghi log **không làm hỏng luồng nghiệp vụ chính**. Không nên coi việc biến lỗi thành domain state là lý do để bỏ giám sát hệ thống.

### Lỗi từ người dùng và lỗi hệ thống không nên trộn

Ví dụ validation khi người dùng nhập số lượng âm có thể được kiểm tra đồng bộ trong form trước khi gọi HTTP. Chỉ khi cần xác nhận quy tắc từ server mới ánh xạ `422` sang domain validation error. Không cần round-trip mạng để biết một trường bắt buộc đang trống, nhưng cũng không nên chỉ dựa vào validation của client để bảo đảm quy tắc nghiệp vụ.

## 13. Kiểm thử mapper và luồng khôi phục

Một bài kiểm thử tốt phải xác nhận **ngữ nghĩa lỗi**, không chỉ việc `catchError` đã được gọi.

### 13.1. Unit test cho mapper thuần

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { toCatalogProblem } from './product-view-state';

describe('toCatalogProblem', () => {
  it('đổi HTTP 404 thành product-not-found', () => {
    const error = new HttpErrorResponse({
      status: 404,
      statusText: 'Not Found',
    });

    expect(toCatalogProblem(error, 'P01')).toEqual({
      kind: 'product-not-found',
      productId: 'P01',
    });
  });

  it('đổi HTTP 503 thành temporarily-unavailable', () => {
    const error = new HttpErrorResponse({
      status: 503,
      statusText: 'Service Unavailable',
    });

    expect(toCatalogProblem(error, 'P01')).toEqual({
      kind: 'temporarily-unavailable',
    });
  });

  it('không để ngoại lệ bất thường lộ ra UI', () => {
    expect(toCatalogProblem(new TypeError('Internal bug'), 'P01')).toEqual({
      kind: 'unexpected',
    });
  });
});
```

Mapper phân loại `TypeError` thành `unexpected` cho **mục đích render**, nhưng lỗi lập trình như vậy vẫn cần được ghi nhận và sửa. Test này không nói rằng nên che mọi lỗi lập trình trong mọi pipeline.

### 13.2. Marble test: một request lỗi không giết luồng chọn sản phẩm

`TestScheduler` mô phỏng thời gian và thứ tự phát mà không cần HTTP thật. Ví dụ A báo lỗi, sau đó người dùng vẫn chọn được B:

```ts
import {
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

type View =
  | { kind: 'loading'; id: string }
  | { kind: 'failed'; id: string }
  | { kind: 'ready'; id: string; data: string };

describe('catchError trong switchMap', () => {
  it('vẫn nhận truy vấn B sau khi truy vấn A lỗi', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const ids$ = hot('-a---b-----|', {
        a: 'A',
        b: 'B',
      });
      const requestA$ = cold<string>(
        '--#', {}, new Error('Service failed'),
      );
      const requestB$ = cold<string>(
        '--p|', { p: 'Product B' },
      );

      const state$ = ids$.pipe(
        switchMap(id =>
          (id === 'A' ? requestA$ : requestB$).pipe(
            map((data): View => ({ kind: 'ready', id, data })),
            catchError(() => of<View>({ kind: 'failed', id })),
            startWith({ kind: 'loading', id } as View),
          ),
        ),
      );

      expectObservable(state$).toBe('-l-f-m-r---|', {
        l: { kind: 'loading', id: 'A' },
        f: { kind: 'failed', id: 'A' },
        m: { kind: 'loading', id: 'B' },
        r: { kind: 'ready', id: 'B', data: 'Product B' },
      });
    });
  });
});
```

Trong sơ đồ thời gian ảo:

- Frame 1: người dùng chọn A, nhận `loading(A)`.
- Frame 3: request A lỗi, `catchError` nội bộ phát `failed(A)`.
- Frame 5: người dùng chọn B, **outer vẫn sống**, nhận `loading(B)`.
- Frame 7: request B thành công, nhận `ready(B)`.
- Frame 11: nguồn chọn ID hoàn thành, không còn inner nên toàn chuỗi complete.

Test này bắt chính xác một lỗi thiết kế: nếu `catchError` đặt ngoài `switchMap`, sau A lỗi luồng chọn sản phẩm có thể complete sớm và không bao giờ nhận B.

### 13.3. Angular HTTP testing: trả mã lỗi theo chủ đích

Với `HttpTestingController`, có thể kiểm tra nhánh `404` mà không cần server thật:

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { loadProduct$ } from './product-view-state';
import type { ProductViewState } from './product-view-state';

describe('loadProduct$', () => {
  it('phát loading rồi failed(not-found) khi HTTP 404', () => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    const http = TestBed.inject(HttpClient);
    const backend = TestBed.inject(HttpTestingController);
    const states: ProductViewState[] = [];

    const subscription = loadProduct$(http, 'P01').subscribe(value => {
      states.push(value);
    });

    expect(states).toEqual([
      { kind: 'loading', productId: 'P01' },
    ]);

    const request = backend.expectOne('/api/products/P01');
    request.flush(
      { message: 'raw server message' },
      { status: 404, statusText: 'Not Found' },
    );

    expect(states).toEqual([
      { kind: 'loading', productId: 'P01' },
      {
        kind: 'failed',
        productId: 'P01',
        problem: { kind: 'product-not-found', productId: 'P01' },
      },
    ]);

    subscription.unsubscribe();
    backend.verify();
  });
});
```

Phần kiểm thử cho thấy raw message trong HTTP response **không bị đưa trực tiếp vào domain problem**. Khi test đồng thời nhiều request, cần dùng đúng các phương thức của `HttpTestingController` để xác minh request cũ bị hủy theo giao diện kiểm thử Angular của dự án.

### Các ca biên cần kiểm tra

| Ca | Kỳ vọng |
| --- | --- |
| `404` của endpoint sản phẩm | `product-not-found` theo hợp đồng; không tự biến thành `ready(null)`. |
| `401` và `403` | Phân biệt đăng nhập và thiếu quyền; không phát raw HTTP text. |
| `status = 0` | Phân loại bảo thủ là lỗi kết nối/dịch vụ; không khẳng định chắc offline. |
| HTTP thành công với `[]` | `ready([])`, không phải `failed`. |
| HTTP `503` | `temporarily-unavailable`; có thể retry có giới hạn với GET. |
| Request A lỗi, sau đó chọn B | Vẫn phát `loading(B)` và kết quả của B. |
| Đổi từ A sang B khi A chưa trả | Subscription A bị hủy; không cập nhật state B bằng response A. |
| Component bị hủy | Subscription `toSignal` hoặc `async` pipe được dọn. |
| `catchError` trả về fallback | Xác nhận fallback là quyết định nghiệp vụ chứ không biến lỗi thành dữ liệu thành công giả. |
| POST timeout sau khi server đã nhận | `outcome-unknown`; cần tra cứu theo operation ID. |
| Validation body sai schema | Không truy cập field mù quáng; dùng nhánh lỗi an toàn. |
| `finalize` chạy khi unsubscribe | Không tự đổi state thành success/rejected. |

## 14. Bài tập thực hành: chuẩn hóa lỗi cho trang sản phẩm

**Bối cảnh:** Một trang Angular cho phép xem sản phẩm theo mã ID và gửi yêu cầu cập nhật số lượng đặt. API đọc chi tiết trả về `Product` hoặc một trong các mã `401`, `403`, `404`, `503`. API cập nhật có thể báo `422`, `409` hoặc mất kết nối sau khi server đã nhận lệnh.

**Nhiệm vụ:**

1. Định nghĩa `CatalogProblem` bằng union có discriminator `kind`. Ít nhất phải phân biệt không tìm thấy, cần đăng nhập, không có quyền, tạm gián đoạn và lỗi ngoài dự kiến.
2. Viết hàm mapper từ `unknown`/`HttpErrorResponse` sang `CatalogProblem` theo hợp đồng endpoint. Không gửi raw message/stack trace vào template.
3. Tạo một luồng `selectedProductId$` và dùng `switchMap` để tải chi tiết, với `catchError` nằm **bên trong** request. Chuyển lỗi thành `ProductViewState.failed`.
4. Chứng minh việc chọn sản phẩm B vẫn hoạt động sau khi A trả `404`. Thêm test đảo thứ tự phản hồi để bảo đảm request A không ghi đè dữ liệu B.
5. Khi API tìm kiếm trả thành công `[]`, hiển thị “Không có kết quả”; khi API lỗi `503`, hiển thị “Dịch vụ tạm gián đoạn”.
6. Tích hợp trạng thái vào template qua `toSignal()` hoặc `async` pipe, đảm bảo teardown khi component bị hủy.
7. Chọn một chính sách retry có giới hạn cho thao tác GET. Giải thích vì sao không retry tự động mọi lỗi và không tự retry POST chỉ vì lỗi mạng.
8. Với lệnh cập nhật bị mất response, mô hình hóa `outcome-unknown` và mô tả cách sử dụng operation ID cùng API tra cứu trạng thái để xác minh kết quả.

**Tự đối chiếu:**

- `error` của Observable kết thúc subscription; `{ kind: 'failed' }` là một **giá trị** có thể được xử lý trong một luồng vẫn hoạt động.
- Khi đặt `catchError` ở đúng inner Observable, một lần tải lỗi không chấm dứt luồng lựa chọn chung.
- `404`, `403`, `503` không nên biến thành cùng một thông báo kỹ thuật; ánh xạ có ý nghĩa dựa trên hợp đồng endpoint.
- `ready([])` là thành công rỗng; `failed(problem)` là thất bại; `loading` là chưa có kết quả.
- Unsubscribe, timeout và `finalize` không phải bằng chứng máy chủ đã rollback lệnh ghi.

## 15. Tổng kết

1. **Chuyển lỗi kỹ thuật tại ranh giới hệ thống.** Adapter hiểu HTTP/SDK; domain problem diễn đạt điều ứng dụng cần biết và xử lý.
2. **Dùng kiểu lỗi có tên.** Union `product-not-found/authentication-required/access-denied/temporarily-unavailable/unexpected` tránh component phân tích mã HTTP ở khắp nơi.
3. **Phân biệt error channel và error-as-data.** `catchError` thay nguồn lỗi bằng một Observable khác; phát failure như giá trị không có nghĩa nguồn cũ tiếp tục chạy.
4. **Vị trí `catchError` quyết định phạm vi phục hồi.** Đặt bên trong `switchMap` khi muốn từng lần tải có thể lỗi mà luồng sự kiện UI tiếp tục sống.
5. **Không làm sai nghĩa dữ liệu.** Thành công rỗng, đang tải, lỗi và hủy subscription phải được biểu diễn riêng.
6. **Retry phải có chính sách.** Cân nhắc tính an toàn của thao tác, loại lỗi, số lần thử và độ trễ; không tự retry lệnh ghi có thể đã commit.
7. **Đừng suy ra kết quả nghiệp vụ từ `finalize` hoặc timeout.** Với lệnh ghi, mất response có thể đòi trạng thái `outcome-unknown` và tra cứu phía máy chủ.
8. **Giao diện chỉ nhận domain state.** Angular Signals, `async` pipe và NgRx selectors nên dựa vào trạng thái có ý nghĩa; log kỹ thuật được quản lý riêng và có giới hạn dữ liệu.
9. **Kiểm thử cả ngữ nghĩa lẫn vòng đời.** Test mapper, HTTP statuses, luồng tiếp tục sau lỗi, hủy yêu cầu cũ, teardown và giao dịch chưa xác định.
