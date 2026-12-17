# Sử dụng AsyncPipe trong template và tránh subscribe lặp ngoài ý muốn

Trong Angular, một Observable có thể cung cấp dữ liệu cho giao diện: danh sách sản phẩm từ HTTP, trạng thái tìm kiếm, kết quả tính toán hoặc các lần cập nhật từ service. Cách nhanh nhất để hiển thị thường là `observable$.subscribe(...)` rồi gán vào một field của component. Tuy nhiên, khi phần lớn công việc chỉ là **đưa giá trị ra template**, tự subscribe khiến ta phải quản lý vòng đời, xử lý trạng thái trung gian và tránh các subscription được tạo lặp.

**`AsyncPipe`** cho phép template đăng ký vào một Observable hoặc Promise, nhận giá trị gần nhất, thông báo Angular kiểm tra lại giao diện khi giá trị mới đến và tự hủy đăng ký khi view không còn sử dụng nó. Nhưng điều đó **không có nghĩa rằng mọi lần viết `| async` đều dùng chung một subscription**: hai vị trí pipe khác nhau có thể đăng ký cùng một Observable hai lần, gây hai HTTP request nếu nguồn là *cold*, hoặc lặp một tác động phụ.

Bài thuộc chương **RxJS trong Angular** của module **ANGULAR_REACTIVE_PROGRAMMING**. Ta sẽ gắn `AsyncPipe` với việc tổ chức trạng thái và luồng sự kiện bằng **RxJS, Angular Signals và NgRx**, kiểm soát nguồn bất đồng bộ, xử lý lỗi, tránh hủy/yêu cầu lại ngoài ý muốn, đồng thời kiểm thử các chuyển trạng thái.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `AsyncPipe` subscribe khi nào, trả giá trị gì và unsubscribe khi nào.
- Nhận diện hiện tượng **một Observable được dùng ở nhiều vị trí `| async`** dẫn đến nhiều subscriber và, với nguồn *cold*, có thể tạo nhiều request hoặc chạy lại logic nguồn.
- Dùng `@if (vm$ | async; as vm)` để **subscribe một lần trong phần template đó** và sử dụng `vm` nhiều nơi.
- Tránh tạo Observable mới trong **getter hoặc lời gọi hàm từ template** khi không có chủ đích.
- Chọn khi nào cần `shareReplay`/`share`, khi nào nên chuyển sang `toSignal`, và khi nào phải subscribe thủ công với `takeUntilDestroyed`.
- Thiết kế một view-model có trạng thái **loading/success/empty/error**, xử lý refresh và hủy request cũ.
- Kiểm thử số lượng HTTP request, việc hủy subscription khi view bị tháo và sự khác biệt giữa subscription lặp với render lặp.

## 1. `AsyncPipe` làm những gì?

Đối với một biểu thức như:

~~~html
<p>{{ userName$ | async }}</p>
~~~

Angular tạo một instance `AsyncPipe` cho vị trí sử dụng đó trong view. Khi view được kiểm tra và pipe nhận Observable, nó đăng ký vào Observable đó, giữ **giá trị mới nhất đã phát** và trả giá trị ấy cho template. Khi nguồn phát tiếp, pipe yêu cầu Angular kiểm tra lại view phù hợp.

Vòng đời khái quát:

~~~mermaid
flowchart LR
  A[View được tạo] --> B[AsyncPipe nhận Observable]
  B --> C[Subscribe vào nguồn]
  C --> D[Nhận giá trị mới nhất]
  D --> E[Đánh dấu view cần kiểm tra]
  E --> F[Template đọc giá trị]
  F -->|Emission tiếp theo| D
  F -->|View bị hủy| G[Unsubscribe]
  B -->|Đổi sang Observable khác| H[Unsubscribe nguồn cũ]
  H --> C
~~~

`AsyncPipe` có những đặc tính quan trọng:

1. **Không cần `subscribe()` trong component** chỉ để hiển thị giá trị.
2. **Tự hủy đăng ký** khi view chứa pipe bị destroy.
3. Nếu **tham chiếu Observable thay đổi**, pipe hủy subscription cũ rồi subscribe vào nguồn mới.
4. Dùng được trong component `ChangeDetectionStrategy.OnPush`: khi nhận emission, pipe đánh dấu view để Angular cập nhật.
5. Trước emission đầu tiên, pipe thường trả **`null`**. Vì thế template phải có cách hiển thị trạng thái chưa có dữ liệu.
6. `AsyncPipe` **không biến một Observable cold thành shared Observable** và không tự cache kết quả HTTP cho những pipe khác.

Mô tả chính xác là **“một pipe quản lý subscription của chính nó”**, không phải **“Angular tự gom mọi `| async` trong ứng dụng thành một subscription”**.

### 1.1. `AsyncPipe` không phải nút bấm để chủ động chạy HTTP

Đối với HTTP Observable cold, subscription có thể kích hoạt request. Khi đặt `http.get(... ) | async` trong template, request gắn với thời điểm view hiển thị và subscribe. Nếu cần người dùng chủ động nhấn Tải lại, hãy thiết kế một **luồng event refresh** rõ ràng; đừng phụ thuộc vào việc template bị tạo/hủy để giả lập nút tải lại.

### 1.2. Ngữ nghĩa complete, error và unsubscribe

- Một HTTP Observable bình thường thường phát response rồi **complete**; `AsyncPipe` giữ giá trị cuối để hiển thị.
- Khi view bị hủy trong lúc HTTP đang chạy, `AsyncPipe` **unsubscribe**; Angular `HttpClient` thường hủy request ở phía client. Request có thể đã đến server, nên không đồng nghĩa đã hoàn tác nghiệp vụ.
- Nếu nguồn báo **error** mà không được xử lý, lỗi có thể đi vào cơ chế xử lý lỗi của Angular và giao diện không nhận được một state hữu ích. Khi muốn hiển thị thông báo thất bại, chuyển lỗi thành **view-model error** bằng `catchError` trong pipeline.

Để giao diện đáng tin cậy, phải coi **trạng thái lỗi là dữ liệu hiển thị**, không mặc định coi callback error là cách giao tiếp với người dùng.

## 2. Phân biệt một lần render với một lần subscribe

Một luồng *cold* thường chạy logic tạo nguồn cho **mỗi subscription độc lập**. Ví dụ `HttpClient.get()` là cold: mỗi subscription thông thường tạo một HTTP request mới. Một Observable từ `defer` hoặc `interval` cũng có logic riêng khi subscribe.

~~~ts
import { defer, of } from 'rxjs';

let created = 0;

const source$ = defer(() => {
  created += 1;
  return of('value');
});

source$.subscribe();
source$.subscribe();

expect(created).toBe(2);
~~~

Hai subscription đã làm factory chạy hai lần, dù chúng cùng dùng biến `source$`. Không có cơ chế chia sẻ tự động.

### 2.1. Cùng một HTTP Observable, hai `AsyncPipe` có thể gửi hai request

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { AsyncPipe } from '@angular/common';

interface Product {
  id: number;
  name: string;
}

@Component({
  selector: 'app-duplicate-fetch',
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <p>Tổng số sản phẩm: {{ (products$ | async)?.length ?? '...' }}</p>

    @for (item of (products$ | async) ?? []; track item.id) {
      <p>{{ item.name }}</p>
    }
  `,
})
export class DuplicateFetchComponent {
  private readonly http = inject(HttpClient);

  // Đây là MỘT Observable object, nhưng vẫn là nguồn cold.
  readonly products$ = this.http.get<Product[]>('/api/products');
}
~~~

**Hai vị trí `| async` thường tạo hai subscription độc lập** vào `products$`. Với HTTP, đó có thể là **hai request giống nhau**. Nếu thay nguồn HTTP bằng một Observable có `tap` gọi side effect, `tap` cũng có thể chạy riêng ở mỗi subscription.

Điều cần chú ý: **đây không nhất thiết là “memory leak”**. HTTP thường complete và giải phóng subscription sau response, nhưng vẫn gây request lặp, tiêu tốn tài nguyên và khả năng kết quả không đồng nhất nếu dữ liệu thay đổi giữa hai lần gọi.

### 2.2. Một Observable hot cũng có thể gây side effect lặp

~~~ts
import { Subject, tap } from 'rxjs';

const events = new Subject<string>();
let handled = 0;

const observed$ = events.pipe(
  tap(() => {
    handled += 1;
  }),
);

const first = observed$.subscribe();
const second = observed$.subscribe();

events.next('one');

expect(handled).toBe(2);

first.unsubscribe();
second.unsubscribe();
~~~

`Subject` là nguồn multicast, nhưng `tap` nằm trong pipeline **sau Subject và trước mỗi subscription** vẫn chạy riêng cho từng subscriber. Do đó **“nguồn hot” không đồng nghĩa “mọi side effect của các operator chỉ chạy một lần”**.

Với logic nghiệp vụ quan trọng (ghi log, lưu dữ liệu, analytics cần không trùng), nên xác định rõ **một chủ sở hữu thực thi** thay vì đặt tác động phụ trong một pipeline chỉ để render rồi cho template đăng ký nhiều lần.

## 3. Giải pháp đầu tiên: một `AsyncPipe` và alias trong template

Khi một view cần sử dụng cùng một kết quả nhiều lần, hãy **subscribe một lần và đặt tên kết quả**:

~~~html
@if (products$ | async; as products) {
  <p>Tổng sản phẩm: {{ products.length }}</p>

  <ul>
    @for (product of products; track product.id) {
      <li>{{ product.name }}</li>
    } @empty {
      <li>Không có sản phẩm</li>
    }
  </ul>
}
~~~

Một biểu thức `products$ | async` trong khối `@if` tạo **một subscription** cho khối đó. Biến `products` chỉ là **giá trị đã được pipe phát ra**, có thể tái sử dụng ở nhiều binding/đoạn template mà không tạo thêm AsyncPipe mới.

Ưu điểm:

- Tránh request lặp do hai `| async` ở các vị trí khác nhau.
- Giữ giao diện nhất quán: tiêu đề, số lượng và danh sách đọc **cùng một snapshot**.
- Giảm khai báo và lỗi trạng thái khi cần thêm nhiều vị trí hiển thị.
- Không cần tự chuyển kết quả vào một field trong `subscribe`.

### 3.1. Cẩn thận với dữ liệu falsy

`@if` kiểm tra truthiness. Nếu Observable phát `false`, `0` hoặc chuỗi rỗng `''`, nội dung của khối có thể **không render**, dù giá trị đó là dữ liệu hợp lệ.

Ngược lại, mảng rỗng `[]` và object `{}` là truthy trong JavaScript. Vì vậy `@if (products$ | async; as products)` vẫn có thể hiển thị phần `@empty` khi API trả `[]`; nhưng cách viết này **không biểu diễn lỗi** nếu HTTP thất bại.

Khi nguồn có kiểu primitive có thể falsy hoặc cần phân biệt loading/empty/error, nên tạo **object view-model**:

~~~ts
type CounterVm = {
  value: number; // Có thể là 0.
  label: string;
};
~~~

Template:

~~~html
@if (counterVm$ | async; as vm) {
  <p>{{ vm.label }}: {{ vm.value }}</p>
}
~~~

Object `vm` là truthy dù `vm.value === 0`, nên không làm biến mất giao diện một cách ngoài ý muốn.

### 3.2. Khi có nhiều khối khác nhau

Nếu cùng một Observable xuất hiện trong **hai khối `@if` riêng**, mỗi khối có thể có pipe/subscription của riêng nó. Nếu cần cùng snapshot ở cả hai vị trí, cân nhắc đưa **một `@if` alias** ra lớp cha chung hoặc tạo một view-model tại component cha truyền xuống các component con qua input.

Nếu các component con cần nguồn chung và phải subscribe riêng, việc chia sẻ subscription có thể được xử lý có chủ đích bằng `shareReplay` ở tầng service/feature. Không nên bắt mọi template lồng sâu vào một `@if` khổng lồ chỉ để tránh request lặp.

## 4. Sai lầm thứ hai: tạo Observable mới trong getter hoặc hàm gọi từ template

Không chỉ số lần `| async`, **sự ổn định của tham chiếu Observable** cũng rất quan trọng.

### 4.1. Getter tạo lại HTTP Observable

~~~ts
// Không nên dùng nếu template gọi getter mỗi lần change detection.
get products$() {
  return this.http.get<Product[]>('/api/products');
}
~~~

Template:

~~~html
<p>{{ (products$ | async)?.length }}</p>
~~~

Mỗi lần getter chạy có thể trả một **Observable object mới**. `AsyncPipe` nhận thấy nguồn khác tham chiếu, nên unsubscribe nguồn cũ rồi subscribe vào nguồn mới. Điều này có thể:

- Gửi HTTP request lặp lại qua các lượt change detection.
- Hủy request chưa xong rồi gửi request mới.
- Gây thay đổi trạng thái liên tục và khó hiểu vì sao giao diện chưa ổn định.

Đặc biệt, Angular có thể kiểm tra template nhiều lần vì nhiều nguyên nhân (event, timer, emission, change detection). Đừng giả định getter chỉ chạy một lần.

### 4.2. Tạo một Observable ổn định tại component/service

~~~ts
readonly products$ = this.http.get<Product[]>('/api/products');
~~~

Đây là **một tham chiếu Observable ổn định**. Một vị trí AsyncPipe thông thường sẽ không unsubscribe/resubscribe chỉ vì template được kiểm tra lại; nhưng **hai vị trí AsyncPipe vẫn có thể tạo hai subscription** vào nguồn cold này. Cần giải quyết **cả hai** vấn đề: tham chiếu ổn định và chiến lược tiêu thụ/chia sẻ hợp lý.

Đối với nguồn phụ thuộc một tham số thay đổi, thay vì viết getter `get products$()` đọc tham số, tạo **luồng tham số** rồi dùng `switchMap` hoặc tạo nguồn mới ở một sự kiện có chủ đích.

### 4.3. Không gọi hàm tạo Observable từ template

~~~html
<!-- Tránh nếu loadProducts() tạo một Observable HTTP mới mỗi lần gọi -->
<p>{{ (loadProducts() | async)?.length }}</p>
~~~

Một method có tên hay trông “thuần” vẫn có thể tạo Observable mới mỗi lần Angular đánh giá biểu thức. Nếu cần yêu cầu tải khi người dùng bấm nút, handler nên phát event vào Subject hoặc cập nhật state kích hoạt luồng đã được tổ chức sẵn.

## 5. Ví dụ hoàn chỉnh: một view-model, một AsyncPipe, refresh có chủ đích

Yêu cầu cho một màn hình danh sách sản phẩm:

1. Mỗi lần màn hình xuất hiện, tải danh sách theo từ khóa ban đầu.
2. Người dùng sửa ô tìm kiếm nhưng **chưa gửi HTTP** cho tới khi bấm **Tải lại**.
3. Nếu đang tải mà người dùng bấm lại, kết quả của request cũ không còn giá trị.
4. UI hiển thị rõ **loading, ready, empty, error**.
5. Cùng một view-model được đọc ở nhiều vị trí mà **không tạo thêm AsyncPipe**.

### 5.1. Component Angular standalone

~~~ts
import { AsyncPipe } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import {
  catchError,
  map,
  Observable,
  of,
  shareReplay,
  startWith,
  Subject,
  switchMap,
} from 'rxjs';

interface Product {
  id: number;
  name: string;
}

type CatalogVm =
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: Product[] }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-product-catalog',
  standalone: true,
  imports: [AsyncPipe, ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Từ khóa sản phẩm</label>
    <input id="query" [formControl]="queryControl" />
    <button type="button" (click)="refresh()">
      Tải lại
    </button>

    @if (vm$ | async; as vm) {
      <p>Đang áp dụng bộ lọc: "{{ vm.query }}"</p>

      @switch (vm.kind) {
        @case ('loading') {
          <p role="status">Đang tải dữ liệu...</p>
        }
        @case ('ready') {
          <p>Có {{ vm.products.length }} sản phẩm</p>
          <ul>
            @for (product of vm.products; track product.id) {
              <li>{{ product.name }}</li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có sản phẩm phù hợp.</p>
        }
        @case ('error') {
          <p role="alert">{{ vm.message }}</p>
          <button type="button" (click)="refresh()">Thử lại</button>
        }
      }
    }
  `,
})
export class ProductCatalogComponent {
  private readonly http = inject(HttpClient);
  private readonly refreshClicks = new Subject<void>();

  readonly queryControl = new FormControl('', {
    nonNullable: true,
  });

  readonly vm$: Observable<CatalogVm> = this.refreshClicks.pipe(
    // Lần đăng ký đầu tiên chủ động tải dữ liệu.
    startWith(void 0),
    switchMap(() => {
      // Chụp query tại thời điểm BẮT ĐẦU mỗi request.
      const query = this.queryControl.value.trim();

      return this.http.get<Product[]>('/api/products', {
        params: { q: query },
      }).pipe(
        map((products): CatalogVm =>
          products.length > 0
            ? { kind: 'ready', query, products }
            : { kind: 'empty', query },
        ),
        catchError(() => of<CatalogVm>({
          kind: 'error',
          query,
          message: 'Không tải được sản phẩm. Hãy thử lại.',
        })),
        startWith({ kind: 'loading' as const, query }),
      );
    }),
    // Chia sẻ upstream giữa các subscriber của vm$ nếu cần.
    shareReplay({ bufferSize: 1, refCount: true }),
  );

  refresh(): void {
    this.refreshClicks.next();
  }
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()`; API `GET /api/products?q=...` trả về `Product[]`. Mẫu sử dụng cú pháp `@if`, `@switch` và `@for` của Angular hiện đại.

### 5.2. Tại sao cách viết này tránh request lặp?

**Ở template:** chỉ có **một `vm$ | async`**. Toàn bộ tiêu đề, trạng thái và danh sách dùng alias `vm`, không có pipe khác vô tình tạo subscriber thứ hai.

**Ở component:** `vm$` là một **property ổn định**, không phải getter tạo lại HTTP Observable trong mỗi lần render.

**Ở luồng:** một `Subject<void>` đóng vai trò event Tải lại. Chỉ sự kiện refresh (và `startWith` lúc đăng ký ban đầu) mới kích hoạt `switchMap` tạo request.

**Ở ranh giới chia sẻ:** `shareReplay({ bufferSize: 1, refCount: true })` đặt sau pipeline tạo view-model; nếu sau này cần một subscriber thứ hai trong cùng thời gian hoạt động, cả hai có thể dùng **một upstream subscription đang được chia sẻ**. Việc này không thay thế lợi ích alias trong template: alias vẫn làm số subscription và luồng render dễ hiểu nhất.

### 5.3. Diễn tiến ví dụ

~~~text
Component được tạo
  |
  v
AsyncPipe subscribe vm$
  |
  v
startWith phát trigger ban đầu
  |
  v
loading(query="")
  |
  v
HTTP GET /api/products?q=
  |
  +---- response có items ---> ready(query="", products)
  +---- response [] ---------> empty(query="")
  +---- HTTP error ----------> error(query="", message)

Người dùng gõ "angular"
  |
  v
FormControl thay đổi, CHƯA có HTTP

Người dùng bấm "Tải lại"
  |
  v
refreshClicks.next()
  |
  v
switchMap đọc query="angular", bắt đầu HTTP mới
~~~

Sau mỗi request, state `vm$` được ánh xạ thành **giá trị dữ liệu** cho giao diện. `catchError` nằm **trong inner HTTP**, nên một lần tải lỗi không làm luồng nhận nút Tải lại chết. `switchMap` hủy đăng ký HTTP cũ khi request mới được khởi phát.

Với một GET đọc dữ liệu, hủy request cũ ở client thường đúng nghiệp vụ. Nếu nút là **Lưu đơn hàng** hay **Thanh toán**, phải chọn toán tử theo chính sách command (ví dụ `exhaustMap` hoặc `concatMap`), vì unsubscribe phía client không bảo đảm server chưa xử lý.

### 5.4. Vì sao có `shareReplay` trong mẫu chỉ một AsyncPipe?

Một alias trong template **đã đủ** để tránh hai pipe trùng tại đây. `shareReplay` được đưa vào như một **điểm mở rộng có chủ đích** nếu thêm nhiều consumer vào `vm$`; không phải toán tử bắt buộc cho mọi component.

`refCount: true` giúp upstream được unsubscribe khi không còn subscriber, điều có ý nghĩa với nguồn `refreshClicks` **không tự complete**. Khi view bị hủy và không còn subscriber, source refresh được dọn, inner HTTP đang chạy cũng bị unsubscribe. Khi view được tạo lại, subscription mới sẽ kích hoạt `startWith(void 0)` và có thể tải lại dữ liệu.

Không nên mặc định đặt `shareReplay` ở mọi nơi chỉ vì “cache tốt”. Chính sách cache còn phải xét nguồn hoàn tất hay không, dữ liệu có đổi không, quyền người dùng và thời điểm refresh.

## 6. `shareReplay` và `share`: chia sẻ khác với cache

Bên cạnh alias template, đôi khi hai component độc lập cùng cần một nguồn.

### 6.1. Nguồn HTTP cold không chia sẻ

~~~ts
// Trong một service có HttpClient:
readonly categories$ = this.http.get<Category[]>('/api/categories');
~~~

Nếu hai component khác nhau subscribe `categories$`, thường có **hai HTTP request**, dù tham chiếu Observable cùng được lấy từ một service.

### 6.2. Chia sẻ kết quả với `shareReplay`

~~~ts
import { shareReplay } from 'rxjs';

readonly categories$ = this.http.get<Category[]>('/api/categories').pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
~~~

Giờ nhiều subscriber có thể dùng chung một lượt subscribe upstream và nhận lại giá trị mới nhất đã được lưu trong bộ đệm.

Nhưng cần phân biệt:

- **Share đang chạy:** hai subscriber hiện diện khi HTTP đang chạy có thể cùng nhận một response từ một request.
- **Replay/cache:** subscriber đến sau có thể nhận **giá trị đã lưu** thay vì gửi request mới.
- **Vòng đời:** `refCount` giúp quản lý upstream khi số subscriber giảm về 0, nhưng với một HTTP Observable đã complete, giá trị cache có thể tiếp tục được replay. **Không** suy ra rằng subscribe mới luôn đồng nghĩa “gọi API mới”.
- **Độ mới:** cached data có thể cũ. Thêm policy làm mới/invalidate hoặc một luồng refresh riêng nếu yêu cầu.
- **Nguồn vô hạn:** `shareReplay` không có refCount phù hợp có thể giữ upstream hoạt động dù view đã biến mất.

Nếu dữ liệu phụ thuộc vào tài khoản đăng nhập, filter hoặc phân quyền, phải định nghĩa phạm vi cache và cơ chế xóa cache khi ngữ cảnh thay đổi, tránh để một kết quả cũ bị hiển thị cho một ngữ cảnh khác.

### 6.3. `share` khi chỉ cần multicast trong lúc hoạt động

`share()` tạo cơ chế chia sẻ một subscription upstream cho nhiều subscriber đồng thời, nhưng không nhằm cung cấp cache giá trị cuối cho subscriber đến sau như `shareReplay(1)`.

| Nhu cầu | Hướng chọn |
| --- | --- |
| Cùng một template sử dụng dữ liệu nhiều nơi | Một `AsyncPipe` với alias |
| Hai consumer đồng thời dùng một nguồn có side effect | Cân nhắc `share()` hoặc `shareReplay()` |
| Subscriber đến sau cần kết quả HTTP gần nhất | `shareReplay({ bufferSize: 1, refCount: true })` và chính sách làm mới |
| Mỗi subscription phải đọc dữ liệu mới độc lập | Không share, hoặc dùng factory tạo nguồn theo yêu cầu |
| Nguồn vô hạn phải dừng khi không ai nghe | Dùng lifecycle/refCount thích hợp và kiểm thử unsubscribe |

Một số ứng dụng cần cả **state hiện tại** và **event riêng từng lần xảy ra**. Không dùng cache replay event (như toast “Đã lưu”) tùy tiện, vì subscriber mới có thể thấy sự kiện cũ và thực hiện lại side effect. Chia sẻ dữ liệu không có nghĩa mọi sự kiện đều nên replay.

## 7. Dùng AsyncPipe với điều kiện hiển thị và component con

`AsyncPipe` gắn với **vòng đời view chứa pipe**. Ví dụ:

~~~html
<button (click)="showDetails = !showDetails">
  Hiện/ẩn chi tiết
</button>

@if (showDetails) {
  <app-details />
}
~~~

Nếu component `app-details` chứa `details$ | async`, khi view đó bị hủy, pipe trong component con unsubscribe. Khi tạo lại, pipe subscribe lại và **nguồn cold có thể bắt đầu một lượt công việc mới**.

Điều này thường là chính xác, nhưng cần lưu ý:

1. **Ẩn bằng CSS** (chẳng hạn `display: none`) vẫn giữ component/view tồn tại; AsyncPipe có thể vẫn subscribe.
2. **Tháo bằng `@if`** có thể destroy view/component và dọn subscription.
3. Khi view được dựng lại, nguồn cold có thể gửi request mới; nếu không muốn, dùng state/caching ở scope cao hơn.
4. Nếu pipe giữ subscription tới nguồn nóng dùng chung, việc tháo một subscriber **không** làm dừng các subscriber khác.
5. Với thao tác ghi đang chạy, việc destroy view có thể unsubscribe request ở client; công việc cần sống lâu hơn view nên có chủ sở hữu phù hợp.

### 7.1. OnPush và AsyncPipe

Trong component `ChangeDetectionStrategy.OnPush`, không cần tự gọi `markForCheck()` cho mỗi emission mà `AsyncPipe` đang nhận. Pipe thực hiện đánh dấu cần kiểm tra khi nguồn phát. Điều này giúp template đi theo mô hình dữ liệu phản ứng mà không cần gán biến rồi ép cập nhật thủ công.

Điều đó không có nghĩa **mọi mutation object** đều được phát hiện. Nếu một Observable phát **cùng object đã bị thay đổi trực tiếp**, các thành phần con nhận object qua input và các cơ chế so sánh tham chiếu khác có thể không cập nhật như mong đợi. Hãy duy trì cập nhật state rõ ràng, ưu tiên object bất biến khi tạo snapshot mới.

### 7.2. Không dùng AsyncPipe để quản lý nghiệp vụ cần chạy mỗi event

`AsyncPipe` phục vụ **đọc giá trị hiển thị**. Nếu một luồng chứa click “Ghi giao dịch” cần xử lý **mọi lần** kể cả payload giống nhau, không nên chỉ chuyển click thành state cuối cùng rồi dựa vào template thay đổi để thực hiện việc ghi. Nghiệp vụ cần một handler/effect/service rõ ràng; AsyncPipe có thể hiển thị kết quả của nghiệp vụ đó.

## 8. AsyncPipe, `toSignal` và subscribe thủ công: chọn thế nào?

Angular hỗ trợ nhiều cách tiêu thụ Observable. Chọn theo **nơi dùng giá trị** và **ai cần sở hữu tác động phụ**.

| Cơ chế | Đăng ký khi nào? | Hủy khi nào? | Phù hợp |
| --- | --- | --- | --- |
| **`AsyncPipe`** | Khi pipe được tạo/đánh giá trong view | Khi view/pipe destroy hoặc chuyển nguồn | Hiển thị Observable trực tiếp trong template |
| **`toSignal(observable$)`** | **Ngay khi `toSignal` được gọi** trong injection context | Mặc định theo `DestroyRef` của injection context | Dùng giá trị Observable như Signal trong code/template |
| **`subscribe()` + `takeUntilDestroyed`** | Khi code gọi `subscribe` | Theo `DestroyRef` hoặc khi nguồn kết thúc | Tác động phụ chủ động, event không chỉ để hiển thị |
| **`subscribe()` thủ công** | Khi code gọi `subscribe` | Do lập trình viên unsubscribe hoặc nguồn kết thúc | Trường hợp cần kiểm soát vòng đời đặc thù |

### 8.1. `toSignal` cũng có thể tạo subscription lặp nếu gọi nhiều lần

~~~ts
// Tránh tạo hai toSignal độc lập từ cùng một HTTP source:
readonly first = toSignal(this.api.loadProducts(), {
  initialValue: [] as Product[],
});
readonly second = toSignal(this.api.loadProducts(), {
  initialValue: [] as Product[],
});
~~~

Nếu `loadProducts()` trả HTTP Observable cold mỗi lần, hai `toSignal` có thể tạo **hai subscription/HTTP request**. Cách tốt hơn là tạo **một nguồn hoặc một Signal chung** rồi dùng nhiều lần:

~~~ts
readonly products = toSignal(this.api.loadProducts(), {
  initialValue: [] as Product[],
});

// Trong template: products().length và @for(product of products(); ...)
~~~

`toSignal` thường có side effect subscribe **ngay lúc được gọi**, không đợi lần đầu template đọc `products()`. Với các nguồn cold có side effect, hiểu thời điểm này giúp tránh request bắt đầu sớm hơn dự kiến.

### 8.2. Khi một tác động phụ không thể được thay bằng AsyncPipe

Ví dụ callback cần đồng bộ hóa một SDK hoặc ghi một event đã được chấp nhận:

~~~ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

private readonly destroyRef = inject(DestroyRef);

startListening(): void {
  this.events$.pipe(
    takeUntilDestroyed(this.destroyRef),
  ).subscribe(event => {
    this.handleAcceptedEvent(event);
  });
}
~~~

Mã minh họa các thành viên trong một component/service đã có `events$` và `handleAcceptedEvent`. Nó cần được gọi **một lần theo vòng đời chủ sở hữu**. Gọi `startListening()` từ nhiều event handler hoặc từ các hook lặp có thể tạo **nhiều subscription**; `takeUntilDestroyed` chỉ dọn khi owner bị destroy, không tự ngăn việc đăng ký trùng trong lúc owner còn sống.

Nếu chỉ cần hiển thị event mới nhất, dùng AsyncPipe/`toSignal`. Nếu cần thực hiện **mỗi event nghiệp vụ** hoặc cập nhật hệ thống bên ngoài, tạo một chủ sở hữu side effect rõ ràng, kiểm thử số lần chạy và bảo đảm hủy đúng.

## 9. Hiển thị loading, empty, error mà không tạo nhiều AsyncPipe

Một mẫu dễ bị lặp subscription:

~~~html
@if (loading$ | async) {
  <p>Đang tải...</p>
}

@if (error$ | async; as message) {
  <p role="alert">{{ message }}</p>
}

@for (item of (products$ | async) ?? []; track item.id) {
  <p>{{ item.name }}</p>
}
~~~

Đây **không nhất thiết** là ba subscription cùng một nguồn. Nếu `loading$`, `error$` và `products$` là ba state stream riêng, mỗi pipe nghe một stream riêng. Nhưng nếu chúng đều tạo từ **một HTTP cold pipeline độc lập** hoặc mỗi getter lại khởi tạo request, màn hình có thể tạo request trùng hoặc các trạng thái không cùng snapshot.

Thay vì chia nhỏ state mà không quản lý chung, tạo một **view-model stream**:

~~~ts
type LoadVm<T> =
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'empty' }
  | { kind: 'error'; message: string };
~~~

Sau đó hiển thị qua **một** AsyncPipe và `@switch`. Mẫu ở mục 5 đã hiện thực hóa chính ý tưởng này.

Nếu sản phẩm cần giữ danh sách cũ khi refresh thất bại, mở rộng VM bằng field `previous` hoặc `stale` có ngữ nghĩa. Không mặc định trả `[]` ở `catchError`, vì như vậy UI có thể nhầm lỗi mạng là “không có dữ liệu”.

### 9.1. Lỗi nên được bắt ở ranh giới công việc

~~~ts
const viewModel$ = refreshClicks.pipe(
  startWith(void 0),
  switchMap(() =>
    api.loadProducts().pipe(
      map(products => ({ kind: 'ready' as const, products })),
      catchError(() => of({
        kind: 'error' as const,
        message: 'Không tải được dữ liệu.',
      })),
      startWith({ kind: 'loading' as const }),
    ),
  ),
);
~~~

`catchError` ở **bên trong `switchMap`** khiến lỗi của một HTTP request trở thành state error, còn `refreshClicks` vẫn tiếp tục có thể kích hoạt request mới. Nếu đặt `catchError` ở ngoài cùng và trả một Observable hoàn tất như `of(errorVm)`, toàn bộ stream theo dõi refresh có thể dừng sau lỗi đầu.

## 10. Kiểm thử số request và vòng đời AsyncPipe

Mỗi bài test nên kiểm tra **hành vi được quan sát**, không chỉ “component tồn tại”. Với AsyncPipe, các trường hợp quan trọng là:

- Ban đầu render tạo đúng số HTTP request được dự kiến.
- Giao diện đổi nhiều lần nhưng không tạo request vô ý.
- Nút refresh tạo **một** request mới theo đúng query.
- Hai vị trí pipe không được chia sẻ có thể tạo **hai subscription**; alias hoặc `shareReplay` sửa được vấn đề.
- Khi view bị hủy, subscription dài hạn được dọn.
- Một HTTP lỗi tạo error state và lần refresh sau vẫn chạy được.

### 10.1. Test HTTP: cùng VM hiển thị nhiều nơi nhưng chỉ một request

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

TestBed.configureTestingModule({
  imports: [ProductCatalogComponent],
  providers: [
    provideHttpClient(),
    provideHttpClientTesting(),
  ],
});

const fixture = TestBed.createComponent(ProductCatalogComponent);
const component = fixture.componentInstance;
const httpMock = TestBed.inject(HttpTestingController);

// AsyncPipe subscribe khi view được kiểm tra lần đầu.
fixture.detectChanges();

const initial = httpMock.expectOne(req =>
  req.url === '/api/products' &&
  req.params.get('q') === '',
);

initial.flush([{ id: 1, name: 'Sản phẩm A' }]);
fixture.detectChanges();

expect(fixture.nativeElement.textContent).toContain('Sản phẩm A');

// Gõ thay đổi FormControl, chưa bấm Tải lại: không có request mới.
component.queryControl.setValue('angular');
fixture.detectChanges();
httpMock.expectNone('/api/products');

component.refresh();

const refreshed = httpMock.expectOne(req =>
  req.url === '/api/products' &&
  req.params.get('q') === 'angular',
);

refreshed.flush([]);
fixture.detectChanges();

expect(fixture.nativeElement.textContent)
  .toContain('Không có sản phẩm phù hợp.');

httpMock.verify();
fixture.destroy();
~~~

`HttpTestingController.expectOne` bảo đảm đúng **một** request khớp tiêu chí tại thời điểm đó; nếu có hai request trùng, test sẽ báo lỗi. Đây là cách xác nhận mẫu một `AsyncPipe` không vô tình tạo request gấp đôi.

Ví dụ test giả định `ProductCatalogComponent` và các import cần thiết đã được khai báo như mục 5. Trong một bộ test đầy đủ, thêm test HTTP lỗi rồi nhấn lại để bảo đảm stream không bị chấm dứt.

### 10.2. Test khác biệt giữa hai subscription và một subscription

~~~ts
import { defer, of } from 'rxjs';

let subscriptions = 0;

const cold$ = defer(() => {
  subscriptions += 1;
  return of(123);
});

cold$.subscribe();
cold$.subscribe();
expect(subscriptions).toBe(2);
~~~

Test này chứng minh **tính cold theo subscription**, nhưng chưa trực tiếp kiểm tra template. Có thể bổ sung một host component:

~~~ts
import { AsyncPipe } from '@angular/common';
import { Component } from '@angular/core';
import { defer, of } from 'rxjs';

let created = 0;

@Component({
  standalone: true,
  imports: [AsyncPipe],
  template: `
    <span>{{ source$ | async }}</span>
    <span>{{ source$ | async }}</span>
  `,
})
class TwoPipesComponent {
  readonly source$ = defer(() => {
    created += 1;
    return of('ready');
  });
}

created = 0;

const fixture = TestBed.createComponent(TwoPipesComponent);
fixture.detectChanges();

expect(created).toBe(2);

fixture.destroy();
~~~

Đây là **đoạn kiểm thử rút gọn**: giả định `TestBed` đã có trong môi trường test Angular, và class host được cấu hình đúng trong test suite. Hai `AsyncPipe` khác nhau khiến factory chạy hai lần. Nếu thay template bằng một alias `@if (source$ | async; as value)` rồi dùng `value` hai lần, số subscription được kỳ vọng là **một**.

### 10.3. Test view bị hủy thì unsubscribe

Tạo một Observable vô hạn có hàm teardown đếm số subscriber:

~~~ts
import { Observable, Subject } from 'rxjs';

const events = new Subject<number>();
let activeSubscriptions = 0;

const stream$ = new Observable<number>(subscriber => {
  activeSubscriptions += 1;
  const subscription = events.subscribe(subscriber);

  return () => {
    subscription.unsubscribe();
    activeSubscriptions -= 1;
  };
});
~~~

Cho một component dùng `stream$ | async` trong khối `@if (visible())`:

~~~html
@if (visible()) {
  <span>{{ stream$ | async }}</span>
}
~~~

Các bước test:

1. `visible() === true`; chạy `fixture.detectChanges()` → kỳ vọng `activeSubscriptions === 1`.
2. Gọi `visible.set(false)` rồi `fixture.detectChanges()` → pipe/view bị destroy, kỳ vọng `activeSubscriptions === 0`.
3. Gọi `visible.set(true)` rồi detect changes → subscriber được tạo mới, `activeSubscriptions === 1`.
4. `fixture.destroy()` → `activeSubscriptions === 0`.

Đây là khác biệt giữa **view bị hủy** và **chỉ ẩn bằng CSS**. Nếu chỉ đặt `display:none` trên phần tử, subscription có thể vẫn hoạt động vì view chưa bị destroy.

### 10.4. Đừng quên lỗi và thứ tự request

Với pipeline `switchMap`, tạo request A rồi trigger request B trước khi A hoàn tất; xác minh A bị hủy theo chính sách HTTP client và response A không ghi đè B. Với pipeline có `catchError` bên trong inner, cho request lỗi rồi trigger lại: test phải thấy request tiếp theo được tạo và UI trở về loading trước khi nhận kết quả mới.

Đối với command lưu/thanh toán, **không thể mặc định áp dụng cùng chính sách hủy A khi B đến**; chọn operator theo nghiệp vụ, kiểm thử số lần request được chấp nhận và xử lý.

## 11. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân | Hướng khắc phục |
| --- | --- | --- |
| Mở màn hình gửi hai HTTP GET giống nhau | Hai `AsyncPipe` trên cùng HTTP cold | Một alias `@if (vm$ | async; as vm)` hoặc chia sẻ nguồn chủ đích |
| HTTP request lặp theo mỗi lượt render | Getter/hàm trong template tạo Observable mới | Tạo property Observable ổn định, chuyển đổi qua event stream |
| Nhiều nơi cùng dùng `Subject` mà side effect chạy hai lần | Pipeline `tap` có nhiều subscriber | Tách side effect về một owner hoặc dùng chia sẻ có kiểm soát |
| Component ẩn nhưng vẫn nhận emission | Chỉ ẩn bằng CSS, view vẫn tồn tại | Dùng điều kiện tháo view hoặc chủ động quản lý subscription |
| Hiện lại component gây gọi API mới | AsyncPipe subscribe lại nguồn cold | Quy định cache/refresh và lifetime ở service/feature |
| Biến số `0` không được hiển thị trong `@if` | `@if` kiểm tra falsy | Dùng object VM, hoặc cấu trúc template không dựa truthiness của số |
| Spinner mãi không tắt sau lỗi | Lỗi không được chuyển thành state | `catchError` trả VM error, không chỉ `EMPTY` |
| Sau lỗi không nhấn Tải lại được | `catchError` ở ngoài pipeline refresh làm outer complete | Bắt lỗi trong từng inner HTTP |
| View đã hủy nhưng HTTP vẫn chạy | Có subscription thủ công khác ngoài AsyncPipe | Kiểm tra owner và `takeUntilDestroyed`/teardown |
| Dữ liệu không đổi sau khi server cập nhật | `shareReplay` giữ cache cũ | Thêm refresh/invalidation và xác định lifetime |
| Dùng `toSignal` nhiều lần làm tăng request | Mỗi lời gọi subscribe riêng | Tạo một Signal chung hoặc chia sẻ nguồn có chủ ý |
| Lưu dữ liệu được gắn vào thao tác render | Side effect đặt ở template/view pipeline | Chuyển về command handler/service/effect rõ ràng |

## 12. Checklist thiết kế một màn hình dùng AsyncPipe

Trước khi hoàn thành màn hình, trả lời lần lượt:

1. **Nguồn là cold hay hot?** HTTP được subscribe bao nhiêu lần sẽ tạo bao nhiêu request?
2. **Có bao nhiêu `| async` cho cùng dữ liệu?** Có thể dùng một alias và chia sẻ snapshot không?
3. **Observable có tham chiếu ổn định không?** Getter/method có đang trả về nguồn mới mỗi lượt kiểm tra template?
4. **Người dùng muốn khi nào tải lại?** Khi view hiển thị, khi filter đổi, hay chỉ khi có event refresh?
5. **Ai quản lý vòng đời?** AsyncPipe, `toSignal`, hay một subscriber có `takeUntilDestroyed`?
6. **Nếu view bị ẩn hoặc tạo lại?** Có nên dừng/restart HTTP? Có cần cache không?
7. **Khi lỗi, UI có biết đó là lỗi?** Có phân biệt loading/empty/error và cho thử lại?
8. **Có side effect trong pipeline render không?** Nếu một người nghe khác xuất hiện, có lặp nghiệp vụ không?
9. **`shareReplay` có chính sách refCount và độ mới phù hợp không?** Cache có gắn với tài khoản, route hoặc filter không?
10. **Đã test số request và unsubscribe chưa?** Đừng chỉ kiểm tra HTML cuối cùng.

Quy tắc thực hành ngắn: **“Một nguồn ổn định, một owner cho side effect, một view-model được template đọc qua một AsyncPipe khi có thể.”** Nếu nhiều component phải quan sát chung, chia sẻ nguồn ở đúng scope thay vì thêm nhiều subscription một cách vô tình.

## 13. Bài tập tự luyện

**Bài 1 — Nhận diện duplicate subscribe.** Một component có `readonly users$ = http.get<User[]>('/api/users')`. Template dùng `(users$ | async)?.length` để hiển thị số lượng và dùng `@for (user of (users$ | async) ?? []; track user.id)` để hiển thị danh sách. Vì sao có thể tạo hai request? Viết lại template bằng một alias.

**Bài 2 — Getter tạo nguồn.** Template dùng `{{ (getUsers() | async)?.length }}`; method `getUsers()` gọi `http.get('/api/users')`. Hãy giải thích điều gì xảy ra khi Angular kiểm tra template nhiều lần, và sửa bằng property stream ổn định hoặc event reload rõ ràng.

**Bài 3 — Falsy.** Một Observable phát số `0` và template dùng `@if (count$ | async; as count)`. Vì sao đoạn nội dung có thể không xuất hiện? Đề xuất dùng một view-model object để hiển thị `0` mà vẫn dùng alias.

**Bài 4 — Hành vi cache.** Hai component cùng dùng một HTTP Observable cold ở service. Khi nào nên dùng `shareReplay({bufferSize: 1, refCount: true})`? Vì sao dù đã chia sẻ, một user có thể thấy dữ liệu cũ sau khi server thay đổi? Đề xuất cơ chế refresh.

**Bài 5 — AsyncPipe và toSignal.** So sánh thời điểm subscribe của `AsyncPipe` và `toSignal`. Nếu gọi `toSignal(api.load())` hai lần, có nguy cơ gì? Nếu một component dùng cả hai cách từ cùng nguồn cold, cần quyết định gì?

**Bài 6 — Kiểm thử.** Với component ở mục 5, viết test kiểm tra: (a) khởi tạo render chỉ gửi một HTTP request; (b) gõ từ khóa chưa có request mới; (c) bấm Tải lại gửi request với query mới; (d) response rỗng hiển thị trạng thái empty; (e) destroy view dọn subscriber.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Hai vị trí `| async` thường tạo hai subscription vào HTTP cold, nên có thể gửi hai request. Dùng `@if (users$ | async; as users) { ... users.length ... @for (user of users; track user.id) { ... } }`.
2. Method được gọi mỗi lần biểu thức template được đánh giá; Observable mới làm AsyncPipe unsubscribe nguồn cũ và subscribe nguồn mới. Sửa bằng `readonly users$ = http.get(...)`, hoặc dùng Subject refresh và `switchMap` cho yêu cầu theo event.
3. `0` là falsy nên nhánh `@if` không hiện. Trả object `{ value: 0 }`; object truthy, hiển thị `vm.value`.
4. Chia sẻ nếu nhiều subscriber cần cùng dữ liệu/request đang chạy và chấp nhận cache. `shareReplay` có thể giữ giá trị cũ; tạo refresh action hoặc invalidation theo vòng đời/ngữ cảnh.
5. AsyncPipe subscribe khi view có pipe và được đánh giá; `toSignal` subscribe ngay lúc gọi. Hai `toSignal` từ HTTP cold có thể gửi hai request. Chọn một owner hoặc chia sẻ upstream và quy định thời điểm khởi chạy.
6. Dùng `HttpTestingController.expectOne`, `fixture.detectChanges` và assert DOM/VM theo từng bước. Đối với nguồn vô hạn, spy teardown hoặc đếm subscription khi view bị tháo.

</details>

## Ghi nhớ

- **AsyncPipe quản lý subscription theo vòng đời view**, thông báo Angular cập nhật khi Observable phát và tự unsubscribe khi nguồn/view không còn được sử dụng.
- **Hai vị trí `| async` có thể tạo hai subscription**, kể cả dùng cùng một biến Observable. Với HTTP cold, có thể gây hai request.
- **Alias `@if (vm$ | async; as vm)`** giúp dùng chung một giá trị đã subscribe trong nhiều binding của một khối template.
- **Tránh getter/method tạo Observable mới trong template**: thay đổi tham chiếu có thể khiến AsyncPipe hủy và subscribe lại liên tục.
- **`shareReplay` và `share` chỉ nên dùng khi có chính sách chia sẻ/cache rõ**; với nguồn dài hạn, cần quan tâm `refCount` và lifecycle.
- **AsyncPipe khác `toSignal` ở thời điểm subscribe**; cả hai đều không tự gom mọi Observable cold thành một request duy nhất.
- **Bắt lỗi thành view-model và kiểm thử số request** giúp tránh giao diện sai trạng thái và lãng phí tài nguyên.

Thiết kế tốt không phải cố gắng không bao giờ có nhiều subscription, mà là **biết chính xác mỗi subscription phục vụ mục đích gì, ai sở hữu nó và liệu nó có làm nguồn chạy thêm lần không**. Dùng AsyncPipe với một view-model rõ ràng, nguồn ổn định và chính sách chia sẻ phù hợp sẽ giúp Angular UI dễ theo dõi, ít side effect bất ngờ và dễ kiểm thử hơn.
