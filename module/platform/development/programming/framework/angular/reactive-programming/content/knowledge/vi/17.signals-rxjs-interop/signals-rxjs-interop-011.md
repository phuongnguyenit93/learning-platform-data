# Chọn resource, rxResource hoặc pipeline RxJS theo nguồn dữ liệu và phiên bản Angular

## 1. Bài toán: cùng là tải dữ liệu, nhưng không phải lúc nào cũng cùng công cụ

Một màn hình Angular hiển thị chi tiết sản phẩm theo ID được chọn. Người dùng đổi từ sản phẩm **P01** sang **P02** khi request P01 còn chờ. Màn hình cần:

- Hiển thị trạng thái `idle` khi chưa chọn ID, `loading` khi đang tải, dữ liệu sau khi API thành công và thông báo thích hợp nếu lỗi.
- Không để response P01 đến muộn ghi đè P02.
- Có nút tải lại khi vẫn đang xem cùng ID.
- Hủy subscription hoặc request cũ theo vòng đời consumer, nhưng không nhầm việc hủy ở client với rollback tác vụ server.
- Phù hợp với **phiên bản Angular thực tế**, không sao chép ví dụ từ tài liệu của phiên bản khác rồi giả định API ổn định giống nhau.

Ba cách thường được cân nhắc:

1. `resource` của `@angular/core`: tham số được dẫn xuất từ Signal, **loader trả về Promise** hoặc giá trị bất đồng bộ thích hợp; hữu ích khi tích hợp `fetch`/Promise và muốn có resource status dưới dạng Signal.
2. `rxResource` của `@angular/core/rxjs-interop`: cùng ý tưởng resource, nhưng nguồn dữ liệu do **Observable** của một `stream` cung cấp, ví dụ `HttpClient.get()`.
3. **Pipeline RxJS** với `toObservable`, `switchMap`, `catchError`, `startWith`, `toSignal` hoặc `async` pipe: chủ động thiết kế chuỗi sự kiện, thời điểm bắt đầu, trạng thái và cách kết hợp nhiều nguồn.

Không có công cụ “tốt nhất cho mọi trường hợp”. Việc chọn đúng bắt đầu bằng **nguồn dữ liệu**, **hợp đồng trạng thái**, **độ phức tạp của chuỗi sự kiện**, **vòng đời** và **Angular đang được cài đặt**.

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, ta tổ chức trạng thái và luồng sự kiện bằng Signals, RxJS và NgRx, phối hợp dữ liệu đồng bộ/bất đồng bộ, hủy yêu cầu lỗi thời và kiểm thử chuyển đổi trạng thái. Bài thuộc chương **Signals và RxJS** này đặt ba cách tiếp cận trong cùng một kịch bản để bạn có thể so sánh chính xác mà không đồng nhất các API.

**Kết quả học tập:**

1. Biết các mốc ổn định/experimental của `resource` và `rxResource`, không giả định dự án đã nâng phiên bản.
2. Chọn `resource` cho nguồn Promise/`fetch`, `rxResource` cho Observable tải dữ liệu, và pipeline RxJS cho bài toán điều phối sự kiện phức tạp.
3. Hiểu `params`, `loader`/`stream`, `abortSignal`, `status`, `hasValue`, `reload` và khác biệt với `toSignal()`.
4. Phân biệt `idle/loading/reloading/resolved/error/local` và tránh dữ liệu rỗng/giá trị mặc định giả.
5. Kiểm thử khi ID đổi, request bị hủy, lỗi tải, retry và teardown.
6. Nhận diện tình huống không nên dùng resource: lệnh ghi có tác dụng phụ, stream cần xử lý mọi sự kiện, workflow nhiều bước hoặc tương thích phiên bản cũ.

## 2. Kiểm tra phiên bản Angular **trước** khi chọn API

**Mốc thông tin: 16/12/2026.** Tài liệu chính thức Angular v22 ghi `resource` và `rxResource` là **stable since v22.0**. Tài liệu cho Angular v20 và v21 vẫn đánh dấu những API này **experimental**; do đó cần phân biệt “có API để dùng thử” với “API ổn định cho dự án sản xuất”.

| Phiên bản đang dùng | Trạng thái các API trong tài liệu phiên bản tương ứng | Cách quyết định thực tế |
| --- | --- | --- |
| Angular 22.x | `resource`, `rxResource` và `httpResource` được tài liệu hiện hành ghi nhận ổn định từ v22. | Có thể chọn theo nguồn và hợp đồng nếu codebase đã lên v22; vẫn cần kiểm tra kiểu/signature thực tế. |
| Angular 21.x | `resource` và `rxResource` được tài liệu v21 ghi là experimental. | Chỉ dùng sau khi dự án chấp thuận API thử nghiệm; nếu ưu tiên ổn định, dùng `HttpClient` + RxJS/`toSignal`. |
| Angular 20.x | Tài liệu v20 ghi `resource` experimental; interop mới cần kiểm tra phiên bản cụ thể. | Không áp dụng nguyên xi mẫu v22; phương án RxJS là lựa chọn dễ kiểm soát và giảm lệ thuộc API thử nghiệm. |
| Angular cũ hơn hoặc phiên bản chưa xác định | Không suy diễn API/sigature chỉ từ tên thư viện. | Kiểm tra phiên bản `@angular/core`/`@angular/common`/`@angular/core/rxjs-interop` và tài liệu cùng phiên bản trước khi đưa code vào dự án. |

**Phân biệt:** Angular v22 là mốc API `resource`/`rxResource` trở nên stable, **không có nghĩa mọi sản phẩm đã nâng lên v22**. Bài không mở `package.json` hay bất kỳ file dự án nào khác để tự đoán phiên bản; những đoạn `resource`/`rxResource` bên dưới được ghi rõ **mẫu Angular v22**. Mã RxJS cũng cần phù hợp phiên bản Angular, TypeScript và RxJS mà dự án hỗ trợ.

Nguồn tham khảo chính thức:

- [Angular v22 — resource](https://angular.dev/api/core/resource) và [rxResource](https://angular.dev/api/core/rxjs-interop/rxResource).
- [Angular v21 — resource (experimental)](https://v21.angular.dev/guide/signals/resource) và [rxResource (experimental)](https://v21.angular.dev/api/core/rxjs-interop/rxResource).
- [Angular — bảng tương thích phiên bản](https://angular.dev/reference/versions).

### Hai điều không được làm khi đọc ví dụ online

**Không trộn các phiên bản API.** Nếu bài viết hoặc snippet ghi `request` nhưng API thực tế của phiên bản bạn dùng khai báo `params`, hãy đối chiếu **reference đúng version** thay vì chỉ đổi tên theo suy đoán. Các tùy chọn `stream`, `loader`, `defaultValue` và cấu trúc status cũng phải được kiểm tra với bộ package đang cài.

**Không gọi một API experimental là ổn định chỉ vì TypeScript compile.** Một API có thể hoạt động nhưng chưa cam kết mức tương thích/ổn định giống API chính thức đã stable. Đánh giá khả năng cập nhật framework, test và chi phí migration trước khi chọn.

## 3. Ma trận quyết định theo nguồn và ý định

| Tình huống | Lựa chọn nên cân nhắc | Lý do |
| --- | --- | --- |
| Đọc dữ liệu một lần theo ID Signal, adapter trả Promise/`fetch` | `resource` (v22+) | Có `params`, Promise loader và các Signal trạng thái tích hợp. |
| Đọc qua `HttpClient.get()`/Observable, màn hình chủ yếu cần loading/error/reload | `rxResource` (v22+) | Dùng `stream` Observable, hưởng cơ chế subscription và status resource. |
| GET HTTP đơn giản, muốn đi qua Angular HTTP/interceptor và nhận resource Signal | `httpResource` (v22+), một lựa chọn khác cần biết | Thường ngắn gọn hơn tự bọc `HttpClient.get` bằng `rxResource`; vẫn chỉ nên dùng cho đọc. |
| Nhiều input stream, debounce, retry, combine, pagination, polling, điều phối thao tác người dùng | Pipeline RxJS | Thể hiện chính xác ngữ nghĩa thời gian và toán tử; có thể đổi sang Signal ở biên UI. |
| Cần tiếp tục sử dụng phiên bản Angular không cho phép API experimental | `HttpClient` + RxJS + `async`/`toSignal` | Không phụ thuộc API resource đang thử nghiệm. |
| WebSocket/SSE/luồng vô hạn cần xử lý **mọi sự kiện** | Pipeline RxJS/Store; đôi khi resource streaming theo hợp đồng API | Một “giá trị cuối” của resource không thay thế lịch sử action, buffering, backpressure hoặc quản lý event. |
| `POST` tạo đơn, thanh toán, gửi email, upload có tác dụng phụ | Handler/effect có chính sách điều phối và xác nhận kết quả | Resource được thiết kế cho đọc; việc hủy tải không bảo đảm hủy giao dịch server. |
| State nghiệp vụ toàn ứng dụng chia sẻ, nhiều feature sửa cùng dữ liệu | Service/NgRx Store + selectors/effects | Resource của một màn hình không tự thay thế nguồn sự thật, reducer và quy tắc cập nhật. |

**Thuật toán hỏi nhanh:**

```mermaid
flowchart TD
    A["Bạn đang làm gì?"] --> B{"Lệnh ghi có tác dụng phụ?"}
    B -->|Có| C["Action/handler/Effect + xác nhận server"]
    B -->|Không, đọc dữ liệu| D{"Phiên bản và chính sách cho phép resource ổn định?"}
    D -->|Không| E["HttpClient/Observable + RxJS"]
    D -->|Có, Angular 22+| F{"Nguồn dữ liệu?"}
    F -->|Promise/fetch| G["resource"]
    F -->|Observable/HttpClient| H{"Chỉ cần quản lý request đơn giản?"}
    H -->|Có| I["rxResource hoặc httpResource"]
    H -->|Không| E
    E --> J["async pipe hoặc toSignal tại biên UI"]
```

Ma trận này là **hướng dẫn chọn kiến trúc**, không phải quy tắc cứng: một ứng dụng dùng NgRx có thể tiếp tục dispatch action GET qua Effects; một API wrapper đã có cache/retry có thể vẫn phù hợp với resource. Quan trọng nhất là không tạo **hai nguồn sự thật** hoặc hai tầng retry/hủy độc lập không có chủ sở hữu rõ ràng.

## 4. Một kịch bản và hợp đồng dữ liệu cho ba cách tiếp cận

Để so sánh công bằng, cả ba cách đều dùng cùng một miền dữ liệu:

```ts
export interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

// ID do người dùng chọn hoặc null nếu chưa chọn.
type ProductId = string | null;

// Ví dụ response hợp lệ:
const p01: Product = {
  id: 'P01',
  name: 'Bàn phím cơ',
  price: 790_000,
};
```

Hợp đồng đọc:

1. Khi `productId === null`, **không gọi API**; UI ở trạng thái `idle`.
2. Khi chọn P01, phát hoặc hiển thị `loading`, sau đó `ready(P01)` nếu thành công.
3. Khi đổi P01 → P02, response P01 đã lỗi thời không được làm UI hiển thị P01 như kết quả của P02.
4. Nếu request trả lỗi, UI hiển thị trạng thái thất bại với thông báo **an toàn**, không render stack trace hay lỗi HTTP thô.
5. Khi người dùng bấm “Tải lại”, xử lý một lượt tải mới cho **chính ID hiện hành**.
6. Khi component rời đi, consumer dừng theo dõi nguồn và dọn các công việc đã được owner sở hữu.

Tất cả ví dụ request ở đây là **GET đọc dữ liệu**. Mã lỗi `404` có thể được ánh xạ thành “không tìm thấy” nếu hợp đồng API quy định như vậy; không tự áp dụng quy tắc ấy cho mọi route. Một response HTTP `200` có danh sách rỗng hoặc dữ liệu hợp lệ khác không phải là lỗi chỉ vì nó trông “thiếu thông tin”.

## 5. `resource`: dùng Signal + Promise loader (Angular v22+)

`resource` định nghĩa một **tham số phản ứng** qua `params`, rồi giao công việc bất đồng bộ cho `loader`. Khi các Signal được đọc trong `params` thay đổi, resource tạo một lượt tải tương ứng; nếu tham số trả `undefined`, resource trở về trạng thái `idle` và **không gọi loader**.

### Ví dụ Angular standalone với `fetch`

```ts
import {
  ChangeDetectionStrategy,
  Component,
  resource,
  signal,
} from '@angular/core';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

@Component({
  selector: 'app-promise-product',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="select('P01')">P01</button>
    <button type="button" (click)="select('P02')">P02</button>
    <button type="button" (click)="select(null)">Bỏ chọn</button>
    <button
      type="button"
      (click)="product.reload()"
      [disabled]="selectedId() === null"
    >
      Tải lại
    </button>

    @if (product.status() === 'idle') {
      <p>Hãy chọn một sản phẩm.</p>
    } @else if (product.status() === 'error') {
      <p role="alert">Không tải được sản phẩm.</p>
    } @else if (product.isLoading()) {
      <p role="status">Đang tải...</p>
    } @else if (product.hasValue()) {
      <h2>{{ product.value().name }}</h2>
      <p>Giá: {{ product.value().price }} đ</p>
    }
  `,
})
export class PromiseProductComponent {
  readonly selectedId = signal<string | null>(null);

  readonly product = resource<Product, { id: string }>({
    params: () => {
      const id = this.selectedId();
      return id === null ? undefined : { id };
    },
    loader: async ({ params, abortSignal }) => {
      const response = await fetch(
        '/api/products/' + encodeURIComponent(params.id),
        { signal: abortSignal },
      );
      if (!response.ok) {
        throw new Error('Không thể tải sản phẩm');
      }
      return await response.json() as Product;
    },
  });

  select(id: string | null): void {
    this.selectedId.set(id);
  }
}
```

Giải thích:

- `params` chạy như computation: phụ thuộc `selectedId()`. Với `null`, trả `undefined` để không gọi HTTP.
- `loader` nhận `params.id` và `abortSignal`; `fetch` có thể phản ứng với abort. Không tự tạo `AbortController` mới không gắn với resource.
- `fetch` **không ném chỉ vì status HTTP là 404 hoặc 500**; phải kiểm tra `response.ok`, rồi chủ động phát lỗi.
- `resource.reload()` cho phép kích hoạt tải lại cùng tham số khi resource đã có request hợp lệ.
- `value()` ở trạng thái `error` **có thể ném exception**. Template chủ động kiểm tra `status`/`hasValue` trước khi đọc.
- Mẫu này dùng `fetch` trực tiếp; nó **không mặc nhiên đi qua Angular `HttpClient` interceptors** (ví dụ interceptor gắn auth token). Nếu ứng dụng cần stack HTTP Angular, cân nhắc `rxResource`/`httpResource` hoặc dùng adapter phù hợp.

### `params` không phải `Observable`

`params` phản ứng với các **Signal được đọc đồng bộ**. Nó không phải nơi viết `subscribe()` hoặc gọi request rồi trả về kết quả bất đồng bộ. Giá trị trả về mô tả **ý định tải**; `loader` mới thực thi công việc.

Đừng viết:

```ts
// Sai ý tưởng: thực thi HTTP bên trong params.
params: () => {
  void fetch('/api/products/' + selectedId());
  return { id: selectedId() };
},
```

Đoạn trên là anti-pattern minh họa, không phải một object `resource` độc lập có thể compile. Nó có thể gửi request thừa mỗi lần dependency đổi và bỏ qua ownership/cancellation của `loader`.

### Khi nào không nên chọn `resource`?

Nếu dữ liệu đã được cung cấp bởi một Observable phong phú (NgRx selector, HTTP client đã có logic retry, stream có nhiều emission theo thời gian), không cần chuyển toàn bộ sang Promise chỉ để dùng `resource`. Với công việc có tác dụng phụ như tạo đơn hàng, việc resource tự hủy một lượt tải khi params đổi làm cho semantics của lệnh ghi trở nên nguy hiểm.

## 6. Hiểu status resource trước khi render dữ liệu

Mục tiêu của resource là cung cấp **giá trị lẫn trạng thái** qua Signals. Angular v22 định nghĩa những status sau:

| `status()` | Ý nghĩa điển hình | Đọc `value()` cần chú ý |
| --- | --- | --- |
| `'idle'` | Chưa có params hợp lệ; loader không chạy. | Không có giá trị tải; có thể là `undefined`/`defaultValue`. |
| `'loading'` | Đang tải do params đổi. | Không xem giá trị cũ là dữ liệu hiện hành; theo docs, giá trị có thể là mặc định/`undefined`. |
| `'reloading'` | Đang tải lại cùng params bằng `reload()`. | Resource có thể giữ **giá trị của lần tải trước** trong lúc reloading. |
| `'resolved'` | Lượt tải đã có dữ liệu và hoàn tất. | Có thể dùng `hasValue()` để thu hẹp kiểu. |
| `'error'` | Loader thất bại. | **Tránh đọc `value()` trực tiếp** vì có thể ném; đọc `error()` để biết có lỗi. |
| `'local'` | Giá trị được ghi cục bộ qua API của resource. | Là giá trị đã được đặt cục bộ, không tự chứng minh đã được server lưu. |

`isLoading()` là Signal Boolean cho nhu cầu hiển thị “đang tải”; `status()` chi tiết hơn khi phải phân biệt `loading` với `reloading`. `error()` là thông tin lỗi cho logic xử lý; không nên hiển thị trực tiếp `error().message` nếu nó có thể chứa nội dung kỹ thuật hay nhạy cảm.

### Thứ tự kiểm tra tránh ném lỗi

```ts
// Trong component đã có resource tên product:
const heading = computed(() => {
  if (this.product.status() === 'error') {
    return 'Không thể tải sản phẩm';
  }
  if (this.product.hasValue()) {
    return this.product.value().name;
  }
  return this.product.isLoading() ? 'Đang tải' : 'Chưa chọn';
});
```

Nếu `error()` tồn tại, không đồng nghĩa UI được quyền gọi `value()` để “đọc lại giá trị gần nhất”. Dùng `hasValue()` hoặc `snapshot()` (v22) theo loại trạng thái cần quan sát.

### “Không có dữ liệu” khác “danh sách rỗng”

Với resource tải `Product[]`, **`undefined` trước response** khác với **`[]` do server trả thành công**. Vì vậy đừng đặt `defaultValue: []` rồi kết luận danh sách rỗng từ giá trị mặc định, trừ khi UI chủ động diễn đạt rõ đó chỉ là placeholder chứ không phải kết quả tải.

`defaultValue` phù hợp khi thật sự có một giá trị fallback hợp lệ trong hợp đồng. Nếu đang cần phân biệt `idle/loading/resolved/error`, giữ status tường minh thường tránh hiểu nhầm tốt hơn.

## 7. `rxResource`: dùng Observable của `HttpClient` (Angular v22+)

`rxResource` có hình dạng trạng thái tương tự `resource` nhưng dùng **`stream` trả Observable**, không dùng `loader` Promise. Đó là lựa chọn tự nhiên nếu tầng API của ứng dụng đã dùng Angular `HttpClient` và bạn muốn trình bày kết quả như resource Signals.

### Ví dụ đọc chi tiết sản phẩm qua HTTP stack Angular

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
  signal,
} from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

@Component({
  selector: 'app-rx-product',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="selectedId.set('P01')">P01</button>
    <button type="button" (click)="selectedId.set('P02')">P02</button>
    <button type="button" (click)="selectedId.set(null)">Bỏ chọn</button>
    <button
      type="button"
      (click)="product.reload()"
      [disabled]="selectedId() === null"
    >
      Tải lại
    </button>

    @if (product.status() === 'idle') {
      <p>Chưa chọn sản phẩm.</p>
    } @else if (product.status() === 'error') {
      <p role="alert">Không tải được sản phẩm.</p>
    } @else if (product.isLoading()) {
      <p role="status">Đang tải sản phẩm...</p>
    } @else if (product.hasValue()) {
      <h2>{{ product.value().name }}</h2>
      <p>{{ product.value().price }} đ</p>
    }
  `,
})
export class RxProductComponent {
  private readonly http = inject(HttpClient);
  readonly selectedId = signal<string | null>(null);

  readonly product = rxResource<Product, { id: string }>({
    params: () => {
      const id = this.selectedId();
      return id === null ? undefined : { id };
    },
    stream: ({ params }) =>
      this.http.get<Product>(
        '/api/products/' + encodeURIComponent(params.id),
      ),
  });
}
```

Điểm khác với `resource`:

- Không cần `firstValueFrom(http.get(...))` chỉ để ép Observable thành Promise. `stream` dùng chính Observable.
- Khi ID đổi, resource quản lý việc thay nguồn; với `HttpClient.get()`, **unsubscribe** request đang chờ ở client thường dẫn tới abort phía transport. Nhưng server có thể đã nhận và xử lý yêu cầu trước đó.
- `HttpClient` vẫn đi qua HTTP backend/interceptors được cấu hình của Angular, phù hợp với ứng dụng có auth, headers, logging và testing stack.
- `rxResource` trả một `ResourceRef`, do đó UI có thể đọc `status()/isLoading()/hasValue()/error()/value()` thay vì tự tạo union cho trường hợp tải đơn giản.

### Tránh nhầm `stream` với một Observable không bao giờ phát

Với mẫu Angular v22, Observable do `stream` trả về **phải phát ít nhất một giá trị hoặc phát lỗi trước khi complete**. Nếu bạn viết `catchError(() => EMPTY)` hoặc có nguồn `EMPTY` hoàn tất không emission, resource có thể báo `RESOURCE_COMPLETED_BEFORE_PRODUCING_VALUE` (`NG0991`) vì không có giá trị nào cho resource.

```ts
// Sai khi dùng làm stream hoàn thành rỗng:
stream: ({ params }) =>
  this.http.get<Product>('/api/products/' + params.id).pipe(
    catchError(() => EMPTY),
  ),
```

Đoạn trên minh họa anti-pattern trong cấu hình `rxResource`; các import/hàm khác ở cùng ngữ cảnh. **Để lỗi được phản ánh qua `status() === 'error'`**, thường nên cho lỗi từ nguồn request đi tới resource thay vì nuốt bằng `EMPTY`. Nếu muốn một fallback, phải định nghĩa **giá trị hợp lệ có kiểu** tương ứng với nghiệp vụ, không trả dữ liệu giả.

### Khi stream phát nhiều lần

`rxResource` có thể nhận Observable với nhiều emission, nhưng điều đó **không thay thế mọi bài toán xử lý sự kiện**. Một luồng WebSocket gồm các lệnh `added/updated/removed` cần tích lũy state, chống trùng ID và xử lý reconnect có thể phù hợp với `scan` và một Store hơn là đưa từng event thô vào `rxResource` như một “giá trị hiện hành”.

## 8. `httpResource` là một lựa chọn phụ đáng biết (Angular v22+)

Khi nhu cầu chỉ là **GET qua Angular HTTP stack**, API `httpResource` trong `@angular/common/http` có thể ngắn hơn việc tự dựng `rxResource`. Nó nhận một hàm request phản ứng và cung cấp resource state:

```ts
import { httpResource } from '@angular/common/http';
import { signal } from '@angular/core';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

// Trong injection context:
const selectedId = signal<string | null>(null);

const product = httpResource<Product>(() => {
  const id = selectedId();
  return id === null
    ? undefined
    : '/api/products/' + encodeURIComponent(id);
});
```

`httpResource` dùng Angular HTTP stack (interceptors/backend) và là cách truy cập **eager/reactive** khi request Signal thay đổi; trong khi `HttpClient.get()` trả về **Observable lạnh** chỉ bắt đầu request sau khi có subscription.

Vì sao bài vẫn so sánh `resource`, `rxResource` và pipeline RxJS? Vì đây là **ba cách tổ chức bất đồng bộ và trạng thái**: Promise vs Observable resource vs điều phối Observable tùy biến. `httpResource` là một đường đi chuyên dụng cho HTTP, không phải lý do để bỏ qua `rxResource` khi nguồn Observable đến từ một adapter khác hoặc đã có logic riêng.

Không dùng `httpResource` cho `POST` hoặc `PUT` chỉ vì tên API có chữ “resource”: phương pháp đọc reactive có thể thay/hủy request khi tham số đổi, không cung cấp hợp đồng transaction cho lệnh ghi.

## 9. Pipeline RxJS: khi thời gian và sự kiện là phần của nghiệp vụ

Pipeline RxJS được ưu tiên nếu:

- Có **debounce/throttle**, nhiều filter, giá trị đến với tốc độ khác nhau.
- Cần phối hợp từ nhiều Observable bằng `combineLatest`/`withLatestFrom`/`forkJoin`.
- Có retry có điều kiện, cache, polling, timeout hoặc kiểm soát backpressure.
- Người dùng có thể phát **nhiều action cùng bộ lọc**, ví dụ tải lại liên tiếp, next page, cancel, refresh.
- Cần chọn rõ `switchMap`/`concatMap`/`exhaustMap`/`mergeMap` theo ngữ nghĩa nghiệp vụ.
- Nguồn là stream nóng hoặc NgRx action selector với chính sách sống/hủy khác một request tải đơn giản.

### Mô hình hóa request state dưới dạng dữ liệu có kiểu

```ts
export type ProductVm =
  | { kind: 'idle' }
  | { kind: 'loading'; id: string }
  | { kind: 'ready'; id: string; product: Product }
  | { kind: 'failed'; id: string; message: string };
```

`ProductVm` tách rõ “chưa chọn” với “đang chờ” và “lỗi”, không tạo một `Product` giả chỉ để UI có giá trị ban đầu. Không cần một cặp cờ `isLoading`/`hasError` rời rạc dễ rơi vào tổ hợp mâu thuẫn.

### Hàm xây dựng VM thuần ở mức Observable

```ts
import {
  Observable,
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

export function buildProductVm(
  ids$: Observable<string | null>,
  load: (id: string) => Observable<Product>,
): Observable<ProductVm> {
  return ids$.pipe(
    distinctUntilChanged(),
    switchMap(id => {
      if (id === null) {
        return of<ProductVm>({ kind: 'idle' });
      }

      return load(id).pipe(
        map((product): ProductVm => ({ kind: 'ready', id, product })),
        catchError(() =>
          of<ProductVm>({
            kind: 'failed',
            id,
            message: 'Không thể tải sản phẩm.',
          }),
        ),
        startWith({ kind: 'loading', id } as ProductVm),
      );
    }),
  );
}
```

Ở đây:

1. `ids$` là **luồng ý định chọn ID**.
2. `distinctUntilChanged` bỏ những ID liên tiếp giống nhau. Khi cần tải lại **cùng ID**, phải có trigger riêng, không giả định gọi `next('P01')` lần nữa luôn làm request mới.
3. `switchMap` unsubscribe inner cũ khi ID mới thực sự đến; phù hợp chính sách **GET mới nhất thắng**.
4. `startWith(loading)` phát loading của **mỗi request**; không dùng `startWith({ kind:'ready', product: fake })`.
5. `catchError` ở **inner request** chuyển lỗi thành VM failure mà không làm ngừng luồng ID bên ngoài.
6. Pipeline là Observable: component có thể dùng `async` pipe hoặc `toSignal`; không cần viết code trình bày vào tầng API.

Đối với một nguồn ID bắt nguồn từ Signal qua `toObservable`, thay đổi Signal có thể được ổn định trước khi thành emission của Observable. **Không nên tuyên bố mọi lần `signal.set()` liên tiếp đều tạo một request**. Nếu cần giữ từng sự kiện như nhật ký lệnh, hãy dùng luồng action/Subject phù hợp.

## 10. Ví dụ Angular hoàn chỉnh với RxJS + `toSignal`

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { buildProductVm } from './product-vm';
import type { ProductVm } from './product-vm';

@Component({
  selector: 'app-pipeline-product',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button" (click)="choose('P01')">P01</button>
    <button type="button" (click)="choose('P02')">P02</button>
    <button type="button" (click)="choose(null)">Bỏ chọn</button>

    @if (vm(); as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Chưa chọn sản phẩm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải {{ state.id }}...</p>
        }
        @case ('failed') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('ready') {
          <h2>{{ state.product.name }}</h2>
          <p>{{ state.product.price }} đ</p>
        }
      }
    }
  `,
})
export class PipelineProductComponent {
  private readonly http = inject(HttpClient);
  readonly selectedId = signal<string | null>(null);

  private readonly requestState = toSignal(
    buildProductVm(
      toObservable(this.selectedId),
      id => this.http.get<Product>(
        '/api/products/' + encodeURIComponent(id),
      ),
    ),
    { initialValue: { kind: 'idle' } as ProductVm },
  );

  // Trong khoảng toObservable chưa phát ID mới, tránh hiện
  // dữ liệu P01 dưới lựa chọn P02.
  readonly vm = computed<ProductVm>(() => {
    const id = this.selectedId();
    const current = this.requestState();
    if (id === null) return { kind: 'idle' };
    return current.kind !== 'idle' && current.id === id
      ? current
      : { kind: 'loading', id };
  });

  choose(id: string | null): void {
    this.selectedId.set(id);
  }
}
```

**Lưu ý về ví dụ:** `Product` và `ProductVm`/`buildProductVm` được import từ file model/helper mà ứng dụng tự tổ chức; khi triển khai thực tế, dùng `import type` cho các kiểu chỉ tồn tại ở compile time. `toSignal` tạo subscription trong injection context component và tự dọn theo vòng đời mặc định. Chỉ dùng một Signal kết quả, không gọi `toSignal` nhiều lần cho cùng một HTTP Observable.

Hàm `vm` là bước **bảo vệ giao diện trước sự lệch tạm thời** giữa Signal được chỉnh trực tiếp và emission từ `toObservable` có thể được lên lịch sau đó. Nó không thay đổi thời điểm `switchMap` hủy request: việc hủy chỉ xảy ra khi ID mới đến Observable pipeline. Nếu cần **hủy transport ngay khi handler đổi ID**, phải thiết kế một cơ chế cancel/chuyển request đồng bộ phù hợp hơn.

`toSignal(..., { initialValue })` dùng `idle` hợp lệ cho giai đoạn chưa chọn. `requireSync: true` chỉ được dùng khi pipeline bảo đảm phát một giá trị **ngay trong `subscribe()`**; `toObservable`/HTTP không phải cơ sở để mặc định điều đó.

## 11. Tải lại cùng tham số: `reload()` và reload trigger khác nhau

Với `resource` hoặc `rxResource`, khi muốn lấy dữ liệu mới cho cùng ID hiện hành, gọi `product.reload()` là cách thể hiện trực tiếp ý định đó. `reloading` khác `loading` ở chỗ resource có thể giữ giá trị cũ trong khi đang tải lại:

```ts
// Trong component đã định nghĩa:
reload(): void {
  if (this.selectedId() !== null) {
    this.product.reload();
  }
}
```

Khi trình bày trong template, có thể chủ động chọn chính sách:

```html
@if (product.status() === 'error') {
  <p role="alert">Không thể tải dữ liệu mới.</p>
} @else if (product.status() === 'idle') {
  <p>Chưa có yêu cầu.</p>
} @else if (product.status() === 'reloading' && product.hasValue()) {
  <p role="status">Đang tải lại; hiển thị dữ liệu trước đó.</p>
  <h2>{{ product.value().name }}</h2>
} @else if (product.isLoading()) {
  <p role="status">Đang tải...</p>
} @else if (product.hasValue()) {
  <h2>{{ product.value().name }}</h2>
}
```

Đây là một **lựa chọn UI có chủ đích**: hiển thị dữ liệu cũ trong `reloading` nhưng ghi rõ “đang tải lại”. Không nhầm dữ liệu cũ với kết quả đã được xác nhận ở thời điểm hiện tại. Khi params đổi từ P01 sang P02, resource ở `loading` và không được gắn dữ liệu P01 dưới nhãn P02.

### Nếu dùng RxJS pipeline: reload trigger là một input riêng

Trong `buildProductVm` ở phần 9 có `distinctUntilChanged()` trên ID, nên việc chọn lại cùng ID liên tiếp sẽ bị bỏ. Để nút “Thử lại” làm việc đúng, tạo một luồng yêu cầu gồm **ID và version tải lại**:

```ts
import {
  Observable,
  Subject,
  combineLatest,
  distinctUntilChanged,
  map,
  scan,
  startWith,
} from 'rxjs';

const ids$: Observable<string | null> = getSelectedId$();
const retryClick$ = new Subject<void>();

const retryVersion$ = retryClick$.pipe(
  scan(version => version + 1, 0),
  startWith(0),
);

const requests$ = combineLatest([
  ids$.pipe(distinctUntilChanged()),
  retryVersion$,
]).pipe(
  map(([id, version]) => ({ id, version })),
);

// Cần một builder nhận request object thay cho chỉ ID.
// Bất kỳ version mới nào cũng được phép kích hoạt lại cùng ID.
```

`getSelectedId$` ở đây đại diện nguồn ID đã tồn tại trong ứng dụng, không phải API RxJS có sẵn. Nếu triển khai trong component chỉ cần `this.selectedId`, có thể xây `ids$ = toObservable(this.selectedId)` trong injection context rồi kết hợp với `retryVersion$`. **Không** đặt `distinctUntilChanged((a,b) => a.id === b.id)` *sau* khi đã tạo object `{id, version}`: nó sẽ nuốt cả những lần retry hợp lệ vì ID không đổi.

### Điều gì xảy ra nếu nút retry được bấm khi request còn chờ?

- Với đọc GET “mới nhất thắng”, `switchMap` hủy inner cũ và tạo inner mới.
- Với resource, `reload()` điều phối một lượt mới theo API resource; việc có giá trị trước đó và cách báo trạng thái phụ thuộc `reloading`.
- Khi API tạm lỗi, đừng tự retry vô hạn. Retry có giới hạn theo chính sách server và trải nghiệm.
- Với lệnh ghi `POST`, một lần bấm lặp có thể gây tác dụng phụ trùng. Cần idempotency key/operation ID và cơ chế xác nhận server, không suy ra an toàn chỉ từ `reload` hay `switchMap`.

## 12. Hủy request cũ: ba cơ chế khác nhau, cùng một giới hạn

```mermaid
sequenceDiagram
    participant UI as UI/Signal
    participant R as Resource hoặc RxJS
    participant H as Fetch/HttpClient
    participant S as Server
    UI->>R: chọn P01
    R->>H: bắt đầu GET P01
    H->>S: request P01
    UI->>R: chọn P02
    R->>H: abortSignal hoặc unsubscribe P01
    R->>H: bắt đầu GET P02
    H->>S: request P02
    S-->>H: response P02
    H-->>R: P02
    R-->>UI: hiển thị P02
    Note over S: P01 có thể đã được server xử lý trước khi hủy
```

| Công cụ | Cơ chế đối với lượt đọc cũ | Điều **không** được bảo đảm |
| --- | --- | --- |
| `resource` + Promise/`fetch` | Resource cung cấp `abortSignal`; loader truyền vào `fetch` hoặc adapter hỗ trợ abort. | Không hủy được Promise tùy ý không hỗ trợ signal; không rollback server. |
| `rxResource` + `HttpClient` | Resource thay/hủy subscription Observable cũ; HttpClient thường abort request pending khi unsubscribe. | Transport có thể đã gửi dữ liệu lên server; không chứng minh tác vụ server đã dừng. |
| `switchMap` + `HttpClient` | Khi **source mới thực sự emit**, `switchMap` unsubscribe inner trước rồi subscribe inner mới. | Nếu có `debounceTime` trước switchMap, hủy **không xảy ra ngay khi gõ**; không rollback server. |

Với các request **đọc** dữ liệu, mục tiêu chủ yếu là tránh cập nhật UI bằng kết quả lỗi thời. Với request **ghi**, trạng thái mạng không đủ để kết luận kết quả nghiệp vụ:

```ts
type SaveState =
  | { kind: 'saving'; operationId: string }
  | { kind: 'confirmed'; operationId: string }
  | { kind: 'rejected'; operationId: string; reason: string }
  | { kind: 'outcome-unknown'; operationId: string };
```

Nếu mất response sau khi server nhận thao tác ghi, client có thể chỉ biết `outcome-unknown`. Cần API tra cứu theo `operationId` hoặc lệnh ghi idempotent được server hỗ trợ. Đây là vấn đề **ngoài phạm vi** mà resource/Observable cancellation có thể tự giải quyết.

### Khi `toObservable` làm thời điểm hủy đến sau một lần `set()`

`toObservable(signal)` theo dõi Signal thông qua cơ chế effect của Angular. Nhiều thay đổi Signal đồng bộ có thể được **ổn định/gộp**; không có hợp đồng “mỗi lần `set()` là một emission lập tức”. Nếu UI cần làm mất hiệu lực màn hình ngay khi người dùng đổi ID, có thể thêm `computed` đối chiếu ID hiện hành với request ID trong VM (như ví dụ phần 10), hoặc dùng một nguồn action đồng bộ chuyên biệt nếu mọi sự kiện cần được xử lý riêng.

## 13. Lỗi tải và trạng thái UI: resource không giống RxJS `catchError`

Với resource, loader hoặc stream báo lỗi có thể đưa resource sang `status() === 'error'` và giữ lỗi trong `error()`. **Không nên đọc `value()` khi đang lỗi**: tài liệu Angular v22 nêu rõ thao tác ấy có thể ném exception.

```ts
// Trong computed của component v22:
const display = computed(() => {
  if (product.status() === 'idle') {
    return 'Chưa chọn sản phẩm';
  }
  if (product.status() === 'error') {
    return 'Không thể tải. Hãy thử lại.';
  }
  if (product.hasValue()) {
    return product.value().name;
  }
  return 'Đang tải';
});
```

Trong RxJS pipeline, ta thường **chuyển lỗi kỹ thuật thành giá trị**:

```ts
return http.get<Product>('/api/products/' + id).pipe(
  map((product): ProductVm => ({
    kind: 'ready',
    id,
    product,
  })),
  catchError(() =>
    of<ProductVm>({
      kind: 'failed',
      id,
      message: 'Không thể tải sản phẩm.',
    }),
  ),
  startWith({ kind: 'loading', id } as ProductVm),
);
```

Đoạn code RxJS được đặt bên trong handler trả Observable, với các import/kiểu như phần trước. `catchError` trả một Observable thay thế phát `failed` trên kênh `next` rồi hoàn thành. Lỗi HTTP đã được xử lý **trong inner**; nó không kết thúc luồng lựa chọn ở ngoài.

### Khi cần mã lỗi nghiệp vụ chi tiết

Một ứng dụng có thể cần phân biệt:

```ts
type ProductProblem =
  | { kind: 'not-found'; id: string }
  | { kind: 'authentication-required' }
  | { kind: 'access-denied' }
  | { kind: 'temporarily-unavailable' }
  | { kind: 'unexpected' };
```

Với pipeline RxJS, API adapter có thể chuyển `HttpErrorResponse` thành kiểu này trước khi VM đi vào template. Với resource, logic hiển thị có thể đọc `error()`, phân loại tại adapter hoặc dùng wrapper/state mapper nhưng **không tự kết luận HTTP status nào cũng đồng nghĩa một lỗi nghiệp vụ cụ thể**.

Nếu màn hình có logic lỗi phức tạp, nhiều nhánh retry/validation và yêu cầu logging riêng, **sự tiện lợi của status resource không tự thay thế thiết kế domain error**. Đôi khi một pipeline `Result<T, DomainError>` có kiểu sẽ dễ kiểm thử hơn.

## 14. Cache, chia sẻ subscription và state dài sống

Không nên mặc định `resource`, `rxResource` hay một `toSignal` tạo ra **cache toàn ứng dụng** chỉ vì chúng giữ giá trị hiện hành.

| Cơ chế | Giữ cái gì? | Những câu hỏi cần đặt |
| --- | --- | --- |
| Một resource trên component | Giá trị/status của request thuộc component, vòng đời gắn với resource owner. | Rời component rồi quay lại có được phép tải lại không? |
| `rxResource` trên root service | Giá trị/status có thể được dùng qua nhiều consumer trong vòng đời service. | Dữ liệu thuộc phiên/tenant nào, khi nào invalidation? |
| `shareReplay({ bufferSize: 1, refCount: true })` | Chia sẻ emission cho subscriber cùng pipeline, replay kết quả gần nhất. | Upstream có dừng khi không còn subscriber? Cache nguồn hoàn tất có hành vi gì? |
| NgRx Store | Trạng thái nghiệp vụ chia sẻ, thay đổi bởi action/reducer/effect. | Ai sở hữu dữ liệu, tính nhất quán khi cập nhật nhiều màn hình? |
| Cache adapter HTTP | Response theo khóa truy vấn và TTL/invalidation. | Bảo mật, phân quyền, cache stale, invalidation sau mutation? |

`shareReplay` có thể tránh subscribe lặp vào một Observable lạnh nhưng không giải quyết mọi yêu cầu cache. Đặc biệt với nguồn vô hạn như WebSocket/`interval` và `refCount: false`, upstream có thể tiếp tục chạy khi không còn consumer. Với `refCount: true`, ngắt kết nối/upstream có thể khởi động lại khi có consumer mới. Vì vậy cần đo đúng **vòng đời nguồn**.

### SSR và TransferState: không dùng mặc định cho dữ liệu nhạy cảm

Tài liệu Angular v22 cho phép cung cấp `id` cho resource để dùng lại kết quả render phía server khi hydrate client qua `TransferState`. Nhưng kết quả có thể được **serialize vào HTML**. Không tự bật cache/`id` cho dữ liệu mang tính cá nhân hay dữ liệu tenant mà chưa đánh giá tính riêng tư, khả năng HTML được cache chia sẻ và chính sách xác thực.

Đây là ranh giới **bảo mật và ownership**, không chỉ là tối ưu tốc độ. Một resource giữ dữ liệu của tài khoản A cũng không được tiếp tục hiển thị cho tài khoản B chỉ vì ID trùng nhau.

### Có cần `shareReplay` sau `toSignal`?

Nếu đã tạo **một `toSignal`** cho một pipeline ở component và template chỉ đọc Signal ấy, thêm `shareReplay` lên pipeline đó thường không mang lợi ích rõ ràng. Nếu nhiều consumer độc lập cần cùng nguồn HTTP, hãy chia sẻ ở lớp có ownership phù hợp (service/store), không tạo một cache mới không kiểm soát cho mỗi màn hình.

## 15. Kiểm thử resource: dùng fake Promise và quan sát `AbortSignal`

Không cần mạng thật để kiểm tra ranh giới hủy của `resource`. Dùng adapter trả Promise **do test chủ động resolve/reject**, và lưu `AbortSignal` được resource truyền xuống.

```ts
import { Injectable } from '@angular/core';

interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

interface PendingLoad {
  readonly id: string;
  readonly signal: AbortSignal;
  readonly resolve: (product: Product) => void;
  readonly reject: (error: unknown) => void;
}

@Injectable()
export class ManualProductsApi {
  readonly pending: PendingLoad[] = [];

  load(id: string, signal: AbortSignal): Promise<Product> {
    return new Promise<Product>((resolve, reject) => {
      this.pending.push({ id, signal, resolve, reject });
    });
  }
}
```

Mẫu component test:

```ts
import { Component, inject, resource, signal } from '@angular/core';
import { ManualProductsApi } from './manual-products-api';

@Component({
  selector: 'app-resource-host',
  standalone: true,
  template: `<p>{{ id() }}</p>`,
})
export class ResourceHostComponent {
  private readonly api = inject(ManualProductsApi);
  readonly id = signal<string | null>(null);

  readonly product = resource<Product, { id: string }>({
    params: () => {
      const id = this.id();
      return id === null ? undefined : { id };
    },
    loader: ({ params, abortSignal }) =>
      this.api.load(params.id, abortSignal),
  });
}
```

### Những assertion cần thiết

Trong Angular v22, test có thể tạo fixture rồi đồng bộ hóa bằng API testing phù hợp với phiên bản (ví dụ `TestBed.tick()`), **không chờ Promise chưa được resolve**:

```ts
import { TestBed } from '@angular/core/testing';
import { ManualProductsApi } from './manual-products-api';
import { ResourceHostComponent } from './resource-host.component';

describe('resource cancellation', () => {
  it('abort lượt A khi tham số chuyển sang B', () => {
    TestBed.configureTestingModule({
      imports: [ResourceHostComponent],
      providers: [ManualProductsApi],
    });

    const api = TestBed.inject(ManualProductsApi);
    const fixture = TestBed.createComponent(ResourceHostComponent);
    fixture.detectChanges();

    expect(fixture.componentInstance.product.status()).toBe('idle');

    fixture.componentInstance.id.set('P01');
    TestBed.tick(); // Angular v22: đồng bộ hóa việc tạo loader.
    expect(api.pending.map(request => request.id)).toEqual(['P01']);

    const requestA = api.pending[0];
    expect(requestA.signal.aborted).toBeFalse();

    fixture.componentInstance.id.set('P02');
    TestBed.tick();
    expect(requestA.signal.aborted).toBeTrue();
    expect(api.pending[1].id).toBe('P02');

    // Xử lý các Promise do fake sở hữu để không để pending task.
    api.pending[0].resolve({
      id: 'P01', name: 'Cũ', price: 100,
    });
    api.pending[1].resolve({
      id: 'P02', name: 'Mới', price: 200,
    });

    fixture.destroy();
  });
});
```

Test minh họa **hợp đồng tín hiệu abort** và thứ tự lượt tải; nó không khẳng định một Promise giả tự dừng khi signal bị abort. Fake này ghi nhận `signal.aborted` và cho test quyền quyết định resolution. Trong môi trường kiểm thử bất đồng bộ đầy đủ, để xác nhận resource nhận P02 sau khi Promise resolve, cần tiếp tục **flush microtask/Angular synchronization theo môi trường** rồi assert trạng thái `resolved` và `value().id === 'P02'`. Không gọi `whenStable()` khi fake cố ý giữ Promise pending mà chưa có cơ chế kết thúc.

Nếu loader thực tế dùng `fetch`, truyền `abortSignal` vào request và dùng adapter có thể kiểm thử hành vi abort. Đừng chỉ assert rằng `abortSignal` tồn tại; hãy assert **lượt A thực sự được signal là đã hủy** khi params B thay thế.

## 16. Kiểm thử `rxResource` qua `HttpTestingController`

Với `rxResource` và `HttpClient`, `HttpTestingController` cho phép kiểm soát request theo URL và xác minh subscription A đã bị hủy khi params chuyển sang B.

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { RxProductComponent } from './rx-product.component';

describe('rxResource + HttpClient', () => {
  it('hủy GET P01 khi chuyển sang P02', () => {
    TestBed.configureTestingModule({
      imports: [RxProductComponent],
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });

    const backend = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(RxProductComponent);
    fixture.detectChanges();

    fixture.componentInstance.selectedId.set('P01');
    TestBed.tick();
    const reqA = backend.expectOne('/api/products/P01');

    fixture.componentInstance.selectedId.set('P02');
    TestBed.tick();
    expect(reqA.cancelled).toBeTrue();

    const reqB = backend.expectOne('/api/products/P02');
    reqB.flush({ id: 'P02', name: 'Chuột', price: 180_000 });
    TestBed.tick();

    expect(fixture.componentInstance.product.hasValue()).toBeTrue();
    expect(fixture.componentInstance.product.value().id).toBe('P02');

    fixture.destroy();
    backend.verify({ ignoreCancelled: true });
  });
});
```

**Giới hạn phiên bản/test runner:** ví dụ minh họa Angular v22 có `TestBed.tick()` để đồng bộ hóa model/UI. Cần dùng cơ chế tương ứng với test runner/configuration thực tế, vì các phiên bản Angular cũ và môi trường Zone/Vitest có thể khác nhau. Không dùng `setTimeout(100)` rồi hy vọng một resource đã kịp tạo request.

Test chứng minh **cancellation ở tầng client HTTP testing**. Nó không chứng minh server đã hủy thao tác đã nhận.

### Test lỗi và nút tải lại

Có thể thêm một ca:

1. Chọn P01, lấy `TestRequest` tương ứng.
2. Flush lỗi `503`, ví dụ `req.flush({ message:'unavailable' }, { status:503, statusText:'Service Unavailable' })`.
3. Đồng bộ hóa Angular; kiểm tra `product.status() === 'error'`. **Không gọi `product.value()` ở bước này.**
4. Gọi `product.reload()`; đồng bộ hóa để có request mới.
5. Flush response thành công, kiểm tra `hasValue()` và `value().id`.

Test này không cần giả định lỗi HTTP `503` được Angular tự ánh xạ thành thông báo cụ thể cho người dùng. Việc trình bày lỗi theo miền nghiệp vụ vẫn thuộc adapter/VM.

## 17. Marble test cho pipeline RxJS: kết quả A không được ghi đè B

Lợi thế của pipeline RxJS là có thể kiểm thử logic điều phối **không cần Angular TestBed** thông qua `TestScheduler`.

```ts
import { TestScheduler } from 'rxjs/testing';
import { buildProductVm } from './product-vm';

describe('buildProductVm', () => {
  it('hủy A, nhận B và tiếp tục sống tới khi nguồn ID complete', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const ids$ = hot('-a---b-------|', { a: 'P01', b: 'P02' });
      const requestA$ = cold('--------x|', {
        x: { id: 'P01', name: 'Bàn phím', price: 100 },
      });
      const productB = { id: 'P02', name: 'Chuột', price: 200 };
      const requestB$ = cold('--y|', { y: productB });

      const vm$ = buildProductVm(
        ids$,
        id => id === 'P01' ? requestA$ : requestB$,
      );

      expectObservable(vm$).toBe('-l---m-y-----|', {
        l: { kind: 'loading', id: 'P01' },
        m: { kind: 'loading', id: 'P02' },
        y: { kind: 'ready', id: 'P02', product: productB },
      });

      expectSubscriptions(requestA$.subscriptions).toBe('-^---!');
      expectSubscriptions(requestB$.subscriptions).toBe('-----^--!');
    });
  });
});
```

Sơ đồ thời gian:

```text
Frame 1:  ID = P01 -> loading(P01), subscribe GET P01
Frame 5:  ID = P02 -> unsubscribe P01, loading(P02), subscribe GET P02
Frame 7:  GET P02 -> ready(P02)
Frame 9:  P01 đáng lẽ phát, nhưng subscription cũ đã bị đóng
Frame 13: nguồn ID complete -> toàn chuỗi kết thúc (inner B đã complete)
```

Nếu `catchError` nằm ngoài `switchMap`, một lỗi của request A có thể kết thúc toàn bộ pipeline lựa chọn. Hãy thêm test A trả lỗi ở frame 3, B được chọn frame 5, rồi xác minh vẫn có `loading(B)` và `ready(B)`. Lỗi của một lượt đọc không nên chặn người dùng chọn sản phẩm khác.

## 18. Bẫy thường gặp khi chọn giữa ba cách

### Bẫy 1: “Angular mới nhất nên mọi dự án đều dùng `rxResource` được”

Không đúng. Dự án có thể ở v20/v21 và chưa chấp nhận experimental APIs. Version của tài liệu truy cập từ trình duyệt **không phải version của ứng dụng**. Cần kiểm tra cùng bộ package trước khi chọn.

### Bẫy 2: “`resource` và `rxResource` đều nhận `loader` Promise”

Không đúng trong mẫu v22: `resource` dùng `loader` bất đồng bộ, `rxResource` dùng `stream` trả `Observable`. Đổi sang `firstValueFrom` một cách tùy tiện có thể mất sự rõ ràng về cancellation/stream semantics.

### Bẫy 3: “`params: () => ({id: undefined})` nghĩa là idle”

Không đúng. Object vẫn là một giá trị params **đã được định nghĩa**; loader có thể chạy với `id` bằng `undefined`. Muốn không tải, trả trực tiếp `undefined` từ hàm `params`.

### Bẫy 4: “Đọc `value()` trong mọi status đều an toàn”

Sai. Khi status resource là `error`, `value()` có thể ném. Guard bằng `hasValue()` hoặc kiểm tra status trước khi truy cập; không hiển thị raw error ra template.

### Bẫy 5: “Gán `defaultValue: []` nghĩa là API trả rỗng”

Sai. Giá trị mặc định chỉ là fallback trong giai đoạn không có kết quả. Phải phân biệt `resolved([])` với `loading` hoặc `idle`.

### Bẫy 6: “`reload()` luôn xóa dữ liệu đang hiển thị”

Không nhất thiết. Status `reloading` có thể giữ dữ liệu trước đó; UI phải quyết định có trình bày *stale-while-revalidate* hay chỉ spinner, và cần nhãn rõ.

### Bẫy 7: “`rxResource` dùng Observable nên có thể `catchError(() => EMPTY)`”

Observable hoàn tất mà chưa từng phát là trường hợp không có giá trị cho resource; Angular v22 có thể phát lỗi `NG0991`. Không nuốt lỗi thành “rỗng” không emission.

### Bẫy 8: “`switchMap` hủy request ngay khi `signal.set()`”

Khi ID đến từ `toObservable` hoặc có debounce, việc hủy diễn ra khi **emission mới tới `switchMap`**, không phải nhất thiết ngay tại câu lệnh `set()`. Nếu UI phải ẩn dữ liệu cũ ngay, quản lý nhãn truy vấn và state trong một Signal đồng bộ.

### Bẫy 9: “Mọi Observable đều nên chuyển thành resource”

Không đúng. Stream action cần giữ từng sự kiện, batch, window, scan, retry, backpressure hoặc nhiều consumer có lifecycle khác nhau thường phù hợp với RxJS pipeline/Store. Resource chỉ là một abstraction cho **dữ liệu bất đồng bộ được truy cập như state**.

### Bẫy 10: “`toSignal` không tạo subscription”

`toSignal` **subscribe ngay khi được gọi**, có thể khởi động nguồn lạnh và tác dụng phụ. Không gọi `toSignal(same$)` nhiều lần để đọc một kết quả; tái sử dụng Signal, để Angular dọn subscription theo injection context.

### Bẫy 11: “Unsubscribe GET là rollback mọi thao tác HTTP”

Không. Cancellation của transport và transaction tại server là hai tầng khác nhau. Càng không nên dùng resource cho lệnh ghi có khả năng đã commit.

### Bẫy 12: “Status resource thay thế hoàn toàn domain error”

Không. `error` nói rằng loader lỗi, nhưng UI có thể vẫn cần phân biệt không có quyền, không tìm thấy, validation, tạm gián đoạn và kết quả chưa xác định. Adapter/VM có kiểu vẫn cần thiết cho ứng dụng lớn.

### Bẫy 13: “Tự thêm `shareReplay` luôn tốt”

Không. Caching có ownership, quyền truy cập và invalidation. `shareReplay` trên nguồn vô hạn có thể giữ upstream sống lâu hơn dự định; resource/Store cũng cần xem xét scope khi chuyển tài khoản.

### Bẫy 14: “`fetch` trong resource giống hệt `HttpClient`”

Không. `fetch` trực tiếp không chạy qua Angular HTTP interceptors. Nếu authentication/telemetry nằm trong interceptor, phải chủ động chọn HTTP stack thích hợp.

## 19. Bài tập thực hành: chọn kiến trúc cho ba màn hình

**Đề bài gồm ba kịch bản độc lập; không cộng dữ kiện giữa các kịch bản.**

### Tình huống A — Chi tiết sản phẩm, nguồn Promise

Ứng dụng Angular 22; adapter trả Promise từ `fetch`. Người dùng chọn P01/P02; khi bỏ chọn phải không gọi API. Có nút tải lại; UI phải phân biệt idle, loading, resolved, error.

**Nhiệm vụ:**

1. Tạo `selectedId = signal<string | null>(null)`.
2. Dùng `resource` với `params` trả `undefined` khi chưa chọn.
3. Truyền `abortSignal` tới `fetch` và kiểm tra `response.ok` trước khi parse.
4. Chỉ render `value()` sau khi guard `hasValue()` hoặc kiểm tra status an toàn.
5. Dùng `reload()` để tải lại cùng ID; phân biệt `reloading` và `loading`.
6. Test giả lập chuyển ID P01 → P02 trước khi P01 hoàn tất; kiểm tra signal abort của P01.

### Tình huống B — Chi tiết sản phẩm, nguồn `HttpClient`

Ứng dụng Angular 22, mọi request phải đi qua interceptor xác thực; adapter trả `Observable<Product>` của `HttpClient.get`. Một request có thể trả lỗi `404` hoặc `503`.

**Nhiệm vụ:**

1. Chọn `rxResource` hoặc `httpResource`, giải thích vì sao không dùng `fetch` trực tiếp nếu muốn tái sử dụng interceptor.
2. Với `rxResource`, viết `stream` trả Observable, không dùng Promise loader.
3. Kiểm tra `status()/isLoading()/hasValue()/error()` ở UI.
4. Test bằng `HttpTestingController`: khi ID đổi, xác minh request client cũ bị hủy, request mới được flush và kết quả mới được hiển thị.
5. Flush lỗi 503, xác nhận không truy cập `value()` khi status lỗi; cho phép người dùng tải lại.
6. Giải thích tại sao `catchError(() => EMPTY)` không phải cách phù hợp để “giấu” lỗi trong `rxResource`.

### Tình huống C — Tìm kiếm sản phẩm trên Angular 21

Ứng dụng **Angular 21** không chấp nhận API experimental. Có bộ lọc từ khóa và danh mục, cần debounce 250 ms, hủy GET cũ, có nút “Thử lại” dù bộ lọc không thay đổi, trạng thái `loading/ready/empty/failed` và màn hình OnPush.

**Nhiệm vụ:**

1. Xây luồng bộ lọc từ Reactive Forms hoặc Signals. Ghi rõ thời điểm có dữ liệu khởi tạo **thực**.
2. Dùng `combineLatest` và `distinctUntilChanged` để tránh bộ lọc trùng; thêm reload trigger riêng.
3. Dùng `switchMap` ở ranh giới GET “mới nhất thắng”. `catchError` phải nằm bên trong inner request nếu muốn luồng bộ lọc tiếp tục sau lỗi.
4. Xử lý `[]` do API trả thành `empty`; không dùng `startWith([])` để giả làm kết quả thành công.
5. Dùng `async` pipe hoặc `toSignal(initialValue phù hợp)`, tránh subscription thủ công thừa.
6. Phân tích hệ quả của `debounceTime(250)`: request cũ bị hủy **khi bộ lọc mới đi tới `switchMap`**, không nhất thiết ngay khi gõ ký tự.
7. Viết marble test xác minh thứ tự loading/error/ready và việc hủy request cũ; viết HTTP test cho một ca 503.

### Tự đối chiếu đáp án theo nguyên tắc

| Câu hỏi | A | B | C |
| --- | --- | --- | --- |
| Nguồn dữ liệu | Promise/`fetch` | Observable/`HttpClient` | Nhiều stream + HTTP |
| Phiên bản/chính sách | v22, resource stable | v22, rxResource/httpResource stable | v21, không dùng experimental |
| Hướng chọn chính | `resource` | `rxResource` hoặc `httpResource` | RxJS pipeline |
| Hủy lượt cũ | `abortSignal` được adapter hỗ trợ | Unsubscribe HTTP pending | `switchMap` khi emission mới tới |
| State UI | Resource status | Resource status | VM union với catchError inner |
| Test trọng tâm | Fake Promise + AbortSignal | HttpTestingController | TestScheduler + HTTP testing |

Không cần biến các kịch bản độc lập thành cùng một kiến trúc. Một đội ngũ có thể dùng `resource` cho phần đọc Promise đơn giản và RxJS/NgRx cho workflow sự kiện phức tạp trong cùng ứng dụng.

## 20. Checklist ra quyết định trước khi viết code

1. **Xác minh phiên bản:** tài liệu, chữ ký API, trạng thái experimental/stable **cùng phiên bản package**. Angular v22 mới là mốc stable của `resource`/`rxResource` theo tài liệu hiện hành.
2. **Xác định ý định:** đọc dữ liệu hay thực hiện mutation có tác dụng phụ? Không lấy resource làm công cụ mặc định cho transaction.
3. **Xác định nguồn:** Promise/`fetch`, Observable/`HttpClient`, stream vô hạn, action NgRx hay nhiều nguồn phối hợp?
4. **Định nghĩa tham số hợp lệ:** có `params === undefined` khi chưa đủ dữ liệu không? Đừng biến `{id:undefined}` thành request hợp lệ.
5. **Định nghĩa trạng thái:** idle, loading, reloading, resolved, error và local (khi áp dụng); phân biệt dữ liệu rỗng đã xác nhận với chưa tải.
6. **Quy tắc đọc an toàn:** chỉ đọc `resource.value()` khi không rơi vào lỗi; ưu tiên `hasValue()`/status guard.
7. **Hủy request cũ:** dùng `abortSignal` với Promise hỗ trợ abort hoặc unsubscribe inner Observable; xác định khi nào event mới thực sự được nhận.
8. **Khôi phục lỗi và retry:** resource `reload()` hoặc reload trigger trong RxJS; có điều kiện và giới hạn theo nghiệp vụ.
9. **Owner subscription/cache:** biết resource nằm ở component hay service root; không để cache tài khoản cũ rò sang tài khoản mới.
10. **Angular HTTP stack:** nếu cần interceptor, không tự thay `HttpClient` bằng `fetch` mà quên auth/logging.
11. **SSR/data privacy:** cân nhắc serialization vào HTML trước khi sử dụng TransferState resource ID.
12. **Kiểm thử:** kiểm tra cả thành công, lỗi, idle, hủy A khi B đến, reload cùng params và teardown khi owner bị destroy.
13. **Độ phức tạp tương xứng:** không dùng cả resource, manual `subscribe()`, `shareReplay` và một Store cho cùng dữ liệu nếu không có lý do ownership rõ.

## 21. Ghi nhớ và tham khảo

**Tóm tắt:**

- **`resource`** phù hợp để biến một lượt tải Promise/`fetch` theo Signal params thành state đọc được đồng bộ qua resource Signals.
- **`rxResource`** dùng Observable `stream`, phù hợp với `HttpClient` và các nguồn Observable cần UI kiểu resource, nhưng không thay thế mọi phép biến đổi sự kiện RxJS.
- **Pipeline RxJS** phù hợp khi nghiệp vụ nằm ở **chuỗi sự kiện theo thời gian**: debounce, combine, retry có điều kiện, hủy yêu cầu, scan, multi-source và tương thích dự án cũ.
- **Angular v22** đánh dấu các API resource chính là stable; Angular v20/v21 tài liệu của phiên bản đó ghi experimental. Đừng áp dụng chữ ký của phiên bản mới cho repo chưa nâng.
- **Chính sách hủy là chính sách client:** `abortSignal`, unsubscribe và `switchMap` không bảo đảm server rollback công việc đã nhận.
- **Tách status khỏi dữ liệu giả:** `loading` và `reloading` khác nhau; `resolved([])` là rỗng thành công; `error` cần guard trước khi đọc `value()`.

**Các trang tài liệu chính thức để đối chiếu API theo version:**

- [Angular v22 — Async reactivity with resources](https://angular.dev/guide/signals/resource).
- [Angular v22 — resource API](https://angular.dev/api/core/resource).
- [Angular v22 — rxResource API](https://angular.dev/api/core/rxjs-interop/rxResource) và [RxResourceOptions/stream](https://angular.dev/api/core/rxjs-interop/RxResourceOptions).
- [Angular v22 — httpResource](https://angular.dev/guide/http/http-resource).
- [Angular — RxJS interop với Signals](https://angular.dev/guide/signals/rxjs-interop).
- [Angular v21 — resource experimental](https://v21.angular.dev/guide/signals/resource) và [rxResource experimental](https://v21.angular.dev/api/core/rxjs-interop/rxResource).
- [Angular — version compatibility](https://angular.dev/reference/versions).

**Nguyên tắc cuối:** hãy chọn abstraction theo **nguồn dữ liệu và vòng đời nghiệp vụ hiện có**, sau đó mới chuyển kết quả sang kiểu trình bày phù hợp. Một công cụ ngắn gọn không tự bảo đảm việc hủy đúng, cache đúng, thông báo lỗi đúng hoặc giao dịch server an toàn; những điều đó phải được thiết kế và kiểm thử tường minh.
