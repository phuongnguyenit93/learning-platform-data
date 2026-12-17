# Phân biệt lập trình mệnh lệnh, hướng sự kiện và lập trình phản ứng

Trong ứng dụng Angular, một nút bấm có thể làm thay đổi số lượng sản phẩm, một ô tìm kiếm có thể phát sinh nhiều yêu cầu HTTP, và dữ liệu mới từ máy chủ có thể khiến nhiều vùng giao diện cập nhật. Cả ba tình huống đều có **sự kiện** và **thay đổi trạng thái**, nhưng cách tổ chức mã có thể rất khác nhau: lập trình mệnh lệnh, lập trình hướng sự kiện hoặc lập trình phản ứng.

Đây là ba **góc nhìn có thể phối hợp**, không phải ba lựa chọn loại trừ lẫn nhau. Một ứng dụng Angular thường dùng sự kiện để tiếp nhận thao tác, lệnh để thực hiện một hành động cụ thể, và các quan hệ phản ứng để duy trì trạng thái cùng giao diện nhất quán. Hiểu ranh giới này là nền tảng để dùng **Signals, RxJS và NgRx** đúng mục đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích thứ gì khởi phát công việc và ai chịu trách nhiệm cập nhật dữ liệu ở mỗi cách tiếp cận.
- Nhận ra mã mệnh lệnh trong hàm xử lý sự kiện và mã phản ứng trong các giá trị hoặc luồng dữ liệu phụ thuộc nhau.
- Viết trạng thái suy diễn bằng Angular Signals, xử lý dữ liệu bất đồng bộ bằng RxJS và giải thích vị trí của NgRx trong luồng trạng thái lớn hơn.
- Chọn cách xử lý phù hợp với việc đồng bộ giao diện, hủy yêu cầu cũ, quản lý vòng đời đăng ký và kiểm thử chuyển đổi trạng thái.

## 1. Ba cách nhìn vào cùng một vấn đề

Giả sử một giỏ hàng có `quantity` (số lượng), `unitPrice` (đơn giá) và `total` (thành tiền):

\[
\text{total} = \text{quantity} \times \text{unitPrice}
\]

Khi người dùng thêm một sản phẩm, hệ thống phải tăng `quantity` và hiển thị `total` mới. Có ba câu hỏi khác nhau:

1. **Mệnh lệnh:** *Phải thực hiện những câu lệnh nào, theo thứ tự nào?*
2. **Hướng sự kiện:** *Khi sự kiện nào xảy ra thì gọi phần xử lý nào?*
3. **Phản ứng:** *Giá trị hoặc luồng nào phụ thuộc vào giá trị hoặc luồng nào, và chúng tự lan truyền thay đổi ra sao?*

### 1.1. Lập trình mệnh lệnh (imperative programming)

Mã mô tả **các bước phải thực hiện**. Người viết chủ động đọc và gán giá trị, quyết định thứ tự tính toán:

```ts
let quantity = 1;
let unitPrice = 120_000;
let total = quantity * unitPrice;

function changeQuantity(nextQuantity: number): void {
  quantity = nextQuantity;
  total = quantity * unitPrice;
}

changeQuantity(2);
console.log(total); // 240000
```

Ở đây, `total` chỉ thay đổi khi một câu lệnh tính lại nó được chạy. Nếu sau này `unitPrice` đổi nhưng lập trình viên quên cập nhật `total`, hai giá trị có thể mâu thuẫn. Đây là **rủi ro đồng bộ trạng thái** khi nhiều nơi lưu và cập nhật cùng một thông tin suy diễn.

Mệnh lệnh không đồng nghĩa với mã kém chất lượng. Nó phù hợp với thao tác tuyến tính, tính toán cục bộ, xử lý tuần tự có điểm bắt đầu và kết thúc rõ ràng. Vấn đề xuất hiện khi nhiều đường thực thi phải tự nhớ cập nhật cùng các giá trị phụ thuộc.

### 1.2. Lập trình hướng sự kiện (event-driven programming)

Mã tổ chức công việc quanh **sự kiện**: nhấp chuột, nhập ký tự, nhận thông điệp, hết thời gian chờ hoặc nhận kết quả từ một nguồn ngoài. Mỗi sự kiện kích hoạt một handler hoặc một nhóm người đăng ký.

```ts
import { Component } from '@angular/core';

@Component({
  selector: 'app-cart-events',
  standalone: true,
  template: `
    <button (click)="onAdd()">Thêm một sản phẩm</button>
    <p>Số lượng: {{ quantity }}</p>
    <p>Thành tiền: {{ total }} đ</p>
  `,
})
export class CartEventsComponent {
  quantity = 1;
  unitPrice = 120_000;
  total = this.quantity * this.unitPrice;

  onAdd(): void {
    this.quantity += 1;
    this.total = this.quantity * this.unitPrice;
  }
}
```

Sự kiện `(click)` quyết định **khi nào** `onAdd()` chạy. Bên trong `onAdd()`, hai phép gán vẫn là **mệnh lệnh**. Vì vậy, *hướng sự kiện* mô tả cách kích hoạt công việc; nó không tự động bảo đảm mọi trạng thái phụ thuộc sẽ nhất quán.

Một lỗi thường gặp là sao chép phép tính `total` vào handler thêm, bớt, thay đổi giá hoặc khôi phục giỏ hàng. Khi thêm đường cập nhật mới, rất dễ bỏ sót một handler.

### 1.3. Lập trình phản ứng (reactive programming)

Mã khai báo **mối quan hệ phụ thuộc** và để cơ chế phản ứng lan truyền thay đổi. Với Angular Signals, `total` là giá trị được suy diễn từ `quantity` và `unitPrice`:

```ts
import { Component, computed, signal } from '@angular/core';

@Component({
  selector: 'app-cart-reactive',
  standalone: true,
  template: `
    <button (click)="onAdd()">Thêm một sản phẩm</button>
    <p>Số lượng: {{ quantity() }}</p>
    <p>Thành tiền: {{ total() }} đ</p>
  `,
})
export class CartReactiveComponent {
  readonly quantity = signal(1);
  readonly unitPrice = signal(120_000);
  readonly total = computed(() => this.quantity() * this.unitPrice());

  onAdd(): void {
    this.quantity.update(current => current + 1);
  }
}
```

Ở ví dụ này:

- `(click)` vẫn là **điểm khởi phát sự kiện**.
- `quantity.update(...)` vẫn là **hành động mệnh lệnh** thay đổi trạng thái gốc.
- `computed(...)` là **quan hệ phản ứng**: `total` luôn được suy ra từ các signal đầu vào, không cần viết lệnh cập nhật `total` ở từng handler.

`computed` được tính theo nhu cầu và ghi nhớ kết quả; khi dependency thay đổi, giá trị suy diễn bị đánh dấu cần tính lại. Template đọc signal bằng cú pháp gọi hàm `quantity()` và `total()`. Angular theo dõi các signal đã đọc để cập nhật phần giao diện phụ thuộc vào chúng.

> **Nguyên tắc:** Nếu một giá trị hoàn toàn tính được từ trạng thái khác, hãy cân nhắc biểu diễn nó như *derived state* (`computed`) thay vì lưu thành bản sao rồi đồng bộ thủ công.

## 2. Bảng đối chiếu

| Tiêu chí | Mệnh lệnh | Hướng sự kiện | Phản ứng |
| --- | --- | --- | --- |
| Câu hỏi chính | **Làm thế nào?** | **Khi nào xảy ra?** | **Cái gì phụ thuộc vào cái gì?** |
| Tổ chức mã | Lệnh và thứ tự thực thi | Event source, handler, listener | Nguồn dữ liệu, quan hệ suy diễn, phép biến đổi luồng |
| Điểm kích hoạt | Hàm được gọi hoặc luồng điều khiển đi tới lệnh | Sự kiện được phát ra | Giá trị/luồng nguồn phát thay đổi; người tiêu thụ nhận cập nhật |
| Cập nhật phụ thuộc | Thường gán hoặc gọi lại hàm rõ ràng | Handler quyết định cập nhật gì | Quan hệ đã khai báo truyền thay đổi xuống các phần phụ thuộc |
| Diễn đạt thời gian | Theo bước thực thi | Theo thời điểm sự kiện xảy ra | Theo chuỗi thay đổi theo thời gian, có thể đồng bộ hoặc bất đồng bộ |
| Rủi ro nổi bật | Quên đồng bộ, thứ tự gán sai | Handler phân tán, đăng ký không được dọn | Pipeline khó đọc, operator sai ngữ nghĩa, phụ thuộc vòng hoặc side effect không kiểm soát |
| Ví dụ Angular | Gán biến trong method | `(click)`, `(input)`, `@Output`, listener | `signal`/`computed`, RxJS `Observable`, selector NgRx |

Không thể suy ra rằng cứ có `subscribe()` hoặc `(click)` là toàn bộ ứng dụng đã được thiết kế phản ứng. Điều quyết định là **cách mô hình hóa dữ liệu thay đổi và sự phụ thuộc**. Ngược lại, một đoạn mã phản ứng vẫn cần những hành động cụ thể để khởi phát tải dữ liệu, gửi lệnh hoặc điều hướng.

## 3. Từ giá trị đồng bộ đến luồng bất đồng bộ trong Angular

Signals, RxJS và NgRx giải quyết các phần khác nhau của bài toán phản ứng.

| Công cụ | Trọng tâm | Ví dụ thích hợp |
| --- | --- | --- |
| **Angular Signals** | Trạng thái hiện tại và giá trị suy diễn đồng bộ, có theo dõi dependency | Số lượng, đơn giá, tổng tiền, trạng thái mở/đóng, lọc danh sách đã có trong bộ nhớ |
| **RxJS Observable** | Chuỗi giá trị/sự kiện theo thời gian, phối hợp bất đồng bộ và toán tử biến đổi | Ô tìm kiếm, HTTP, WebSocket, debounce, hủy yêu cầu cũ, kết hợp nhiều nguồn |
| **NgRx** | Quy ước luồng trạng thái ở phạm vi lớn: action, reducer, selector, effect; có thể tích hợp RxJS và Signals | Dữ liệu chia sẻ qua nhiều màn hình, nhiều nghiệp vụ cập nhật một nguồn trạng thái, cần khả năng truy vết thay đổi |

**Signal** có thể đọc ngay giá trị hiện tại bằng `count()`. **Observable** là mô tả một nguồn phát có thể gửi `next`, `error`, `complete` theo thời gian; muốn nhận dữ liệu cần có người tiêu thụ, ví dụ `subscribe`, `AsyncPipe` hoặc `toSignal`. Không phải Observable nào cũng có “giá trị hiện tại” để đọc đồng bộ. **NgRx** là cách tổ chức trạng thái và tác động phụ theo quy ước; bản thân NgRx không đồng nghĩa với một loại primitive phản ứng duy nhất.

Ví dụ dữ liệu đồng bộ:

```ts
const quantity = signal(2);
const unitPrice = signal(120_000);
const total = computed(() => quantity() * unitPrice());

console.log(total()); // 240000
quantity.set(3);
console.log(total()); // 360000
```

Đối với một luồng nhập liệu, dữ liệu có **thứ tự thời gian**, có thể phát rất nhanh và dẫn đến nhiều tác vụ bất đồng bộ. Ta cần thêm những phép biến đổi mà `computed` đơn lẻ không giải quyết hết, chẳng hạn `debounceTime`, `distinctUntilChanged` và `switchMap`.

## 4. Ví dụ thực tế: tìm kiếm sản phẩm và hủy kết quả cũ

Người dùng nhập `ang`, rồi chuyển nhanh thành `angular`. Nếu mỗi lần nhập đều gửi HTTP và xử lý phản hồi bằng callback độc lập, một phản hồi đến muộn cho `ang` có thể ghi đè danh sách kết quả của `angular`.

Mã dựa trên các handler rời rạc dễ gặp vấn đề này:

```ts
// Minh họa cách dễ xảy ra race condition; không nên dùng trực tiếp.
onQueryChanged(query: string): void {
  this.http.get<Product[]>('/api/products', { params: { q: query } })
    .subscribe(products => {
      this.products = products; // Phản hồi cũ vẫn có thể đến sau phản hồi mới.
    });
}
```

`subscribe` ở đây tạo một đăng ký mới cho mỗi lần gọi. Các HTTP request hoạt động độc lập và việc phát sinh nhiều đăng ký còn làm vòng đời khó quản lý. Với nhu cầu **chỉ quan tâm truy vấn mới nhất**, RxJS cho phép mô tả toàn bộ pipeline:

```ts
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import {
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

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="product-query">Tìm sản phẩm</label>
    <input id="product-query" [formControl]="searchControl" />
    <ul>
      @for (product of products(); track product.id) {
        <li>{{ product.name }}</li>
      } @empty {
        <li>Không có kết quả</li>
      }
    </ul>
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly searchControl = new FormControl('', { nonNullable: true });

  readonly products = toSignal(
    this.searchControl.valueChanges.pipe(
      startWith(this.searchControl.value),
      map(query => query.trim()),
      debounceTime(300),
      distinctUntilChanged(),
      switchMap(query =>
        query.length === 0
          ? of([] as Product[])
          : this.http.get<Product[]>('/api/products', { params: { q: query } }).pipe(
              // Bắt lỗi bên trong để một request lỗi không kết thúc
              // toàn bộ luồng theo dõi ô tìm kiếm.
              catchError(() => of([] as Product[])),
            ),
      ),
    ),
    { initialValue: [] as Product[] },
  );
}
```

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()` và endpoint `GET /api/products?q=...` trả về `Product[]`. Để tập trung vào cách xử lý luồng, nhánh lỗi đang hiển thị danh sách rỗng; ứng dụng thật nên biểu diễn riêng trạng thái `loading`, `success`, `empty` và `error`, tránh coi lỗi mạng là “không có kết quả”.

Đọc pipeline từ trên xuống:

1. `valueChanges` là nguồn sự kiện khi giá trị ô nhập thay đổi; `startWith` bổ sung giá trị ban đầu.
2. `map` chuẩn hóa chuỗi; `debounceTime(300)` chờ khoảng ngừng nhập; `distinctUntilChanged` bỏ giá trị trùng liên tiếp.
3. `switchMap` nhận mỗi truy vấn mới đã qua xử lý, **ngừng theo dõi Observable HTTP trước đó** và chuyển sang Observable mới. Với `HttpClient`, việc hủy đăng ký thường làm hủy yêu cầu đang tiến hành ở phía client; máy chủ vẫn có thể đã xử lý yêu cầu.
4. `catchError` được đặt **bên trong `switchMap`** để một request thất bại không chấm dứt cả luồng tìm kiếm.
5. `toSignal` tạo Signal cho template đọc; nó quản lý đăng ký theo ngữ cảnh khởi tạo của component và dọn dẹp khi component bị hủy.

```mermaid
flowchart LR
  A[Người dùng nhập] --> B[FormControl.valueChanges]
  B --> C[Chuẩn hóa, debounce, loại trùng]
  C --> D[switchMap]
  D --> E[HTTP của truy vấn mới nhất]
  E --> F[toSignal]
  F --> G[Template Angular]
```

**Giới hạn cần hiểu đúng:** Ở pipeline này, yêu cầu cũ được hủy khi **truy vấn mới đi qua `debounceTime` và đến `switchMap`**, không phải ngay tại phím gõ đầu tiên. Nếu phản hồi cũ hoàn tất trong khoảng chờ debounce, nó vẫn có thể xuất hiện tạm thời. Khi sản phẩm yêu cầu xóa kết quả cũ ngay lúc bắt đầu nhập, cần thiết kế thêm trạng thái `loading`/`pending query` hoặc tổ chức việc hủy ở thời điểm phù hợp.

### Chọn toán tử theo ý nghĩa nghiệp vụ

`switchMap` phù hợp với tìm kiếm gợi ý hoặc xem trước khi **kết quả mới nhất thay thế kết quả cũ**. Nó không phải lựa chọn mặc định cho mọi tác vụ:

| Toán tử | Ứng xử khi có tác vụ mới | Trường hợp tiêu biểu |
| --- | --- | --- |
| `switchMap` | Ngừng đăng ký tác vụ trước, theo dõi tác vụ mới | Tìm kiếm, lọc theo tiêu chí thay đổi |
| `concatMap` | Xếp hàng và xử lý lần lượt | Gửi các cập nhật cần giữ thứ tự |
| `mergeMap` | Cho phép nhiều tác vụ đồng thời | Tải dữ liệu độc lập, xử lý song song có kiểm soát |
| `exhaustMap` | Bỏ qua tác vụ mới khi tác vụ hiện tại chưa xong | Chống gửi trùng thao tác đang thực hiện, như một lần thanh toán |

Ví dụ, nếu người dùng bấm “Lưu” hai lần với hai thay đổi cần được ghi đầy đủ, `switchMap` có thể hủy thao tác đầu phía client và gây mất ý định lưu. Cần quyết định ngữ nghĩa trước khi chọn toán tử.

## 5. Dòng trạng thái trong NgRx: khi nhiều phần ứng dụng cùng tham gia

Với một component nhỏ, `signal` và `computed` có thể đủ. Khi nhiều màn hình cùng dùng danh sách sản phẩm, giỏ hàng và tình trạng đồng bộ máy chủ, việc mọi component tự gọi dịch vụ và tự gán trạng thái có thể gây khó truy vết. Một mô hình NgRx Store điển hình tổ chức như sau:

```text
Người dùng tương tác
    │
    └── dispatch(action: SearchRequested)
              │
              ├── Effect dùng RxJS gọi API
              │      ├── dispatch(SearchSucceeded)
              │      └── dispatch(SearchFailed)
              │
              └── Reducer nhận action và trả về state mới
                         │
                         └── Selector lấy phần state cần hiển thị
                                    │
                                    └── Component / Template
```

Trong sơ đồ, action yêu cầu tìm kiếm có thể được effect xử lý bất đồng bộ, rồi effect phát action kết quả để reducer cập nhật state. **Reducer** là hàm thuần: từ state và action, nó tạo state mới, không gọi HTTP. **Selector** biểu diễn dữ liệu đọc hoặc suy diễn từ store. **Effect** cô lập tác động phụ như gọi API. Nhờ đó, ta có thể hỏi “action nào đã làm trạng thái đổi?” thay vì phải lần theo nhiều handler ở các component khác nhau.

Ví dụ rút gọn một reducer với NgRx Store:

```ts
import { createAction, createReducer, on, props } from '@ngrx/store';

interface Product {
  id: number;
  name: string;
}

interface CatalogState {
  products: Product[];
  loading: boolean;
  error: string | null;
}

export const searchRequested = createAction(
  '[Catalog] Search Requested',
  props<{ query: string }>(),
);
export const searchSucceeded = createAction(
  '[Catalog] Search Succeeded',
  props<{ products: Product[] }>(),
);
export const searchFailed = createAction(
  '[Catalog] Search Failed',
  props<{ error: string }>(),
);

const initialState: CatalogState = {
  products: [],
  loading: false,
  error: null,
};

export const catalogReducer = createReducer(
  initialState,
  on(searchRequested, state => ({ ...state, loading: true, error: null })),
  on(searchSucceeded, (state, { products }) => ({
    ...state,
    products,
    loading: false,
  })),
  on(searchFailed, (state, { error }) => ({
    ...state,
    loading: false,
    error,
  })),
);
```

Ví dụ trên minh họa **chuyển đổi trạng thái** qua ba action. Một effect riêng sẽ gọi API và phát `searchSucceeded` hoặc `searchFailed`; nó có thể dùng `switchMap` để xử lý tìm kiếm mới nhất. Trong ứng dụng thật, cần quản lý thêm truy vấn hiện hành, trạng thái rỗng và quy tắc ngăn phản hồi cũ ghi đè kết quả mới tùy kiến trúc.

NgRx không bắt buộc cho mọi giao diện. Chọn nó khi lợi ích từ state tập trung, luồng cập nhật rõ ràng, tái sử dụng và công cụ kiểm thử/truy vết lớn hơn chi phí cấu hình action, reducer, selector và effect. Bản thân NgRx cũng có các lựa chọn tổ chức state gần component hơn; điều quan trọng vẫn là xác định **ai sở hữu state** và **nguồn cập nhật hợp lệ**.

## 6. Vòng đời đăng ký và tác động phụ

Lập trình phản ứng cần quản lý **ai đang tiêu thụ nguồn dữ liệu**. Một Observable có thể phát liên tục; nếu giữ đăng ký ngoài vòng đời component, callback có thể vẫn chạy khi giao diện đã biến mất.

Trong Angular, ưu tiên những cơ chế có vòng đời rõ ràng:

- `AsyncPipe` trong template khi muốn hiển thị Observable trực tiếp; Angular tự quản lý đăng ký của pipe.
- `toSignal(observable$, { initialValue: ... })` khi muốn đọc giá trị Observable như Signal trong component/template. Mặc định nó gắn dọn dẹp với injection context tạo nó; không nên gọi lặp lại `toSignal` cho cùng một nguồn trong mỗi lần render.
- `takeUntilDestroyed(destroyRef)` khi phải `subscribe()` để chạy một tác động phụ hoặc tích hợp với API cần callback.

Ví dụ đăng ký có dọn dẹp:

```ts
import { DestroyRef, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

// Bên trong một component/service có injection context:
private readonly destroyRef = inject(DestroyRef);

startListening(): void {
  this.someStream$
    .pipe(takeUntilDestroyed(this.destroyRef))
    .subscribe(value => this.logValue(value));
}
```

Đoạn trên chỉ minh họa cách dọn đăng ký; `someStream$` và `logValue` là thành viên giả định của class. Nếu `startListening()` được gọi nhiều lần, nó vẫn tạo nhiều subscription trong cùng vòng đời, nên thiết kế ứng dụng cần giới hạn việc gọi hoặc dùng một luồng duy nhất.

**Phân biệt derived state và side effect:**

- Dùng `computed` để tính dữ liệu thuần từ các Signal, như `total = quantity × unitPrice`.
- Dùng `effect` khi thật sự cần phản ứng bằng một tác động ra ngoài, ví dụ ghi log hoặc đồng bộ với API không có cơ chế khai báo phù hợp. Không dùng `effect` chỉ để chép giá trị từ Signal này sang Signal khác nếu có thể dùng `computed`.
- Dùng RxJS operator để mô tả thứ tự, kết hợp, lọc, hủy, xử lý lỗi của luồng bất đồng bộ; đặt tác động phụ tại ranh giới thích hợp.

Nếu thay đổi một Signal bên trong callback có thể khiến chính callback chạy lại qua dependency, hãy xem lại hướng dữ liệu và nguy cơ vòng lặp. Luồng dữ liệu một chiều, các giá trị suy diễn thuần và quyền sở hữu state rõ ràng thường giúp tránh lỗi này.

## 7. Kiểm thử hành vi phản ứng và chuyển trạng thái

Kiểm thử mã mệnh lệnh thường kiểm tra đầu ra sau một lời gọi hàm. Với mã phản ứng, còn cần kiểm tra **chuỗi cập nhật** và **thứ tự thời gian**.

### 7.1. Kiểm tra một giá trị suy diễn

```ts
import { computed, signal } from '@angular/core';

const quantity = signal(2);
const price = signal(120_000);
const total = computed(() => quantity() * price());

expect(total()).toBe(240_000);
quantity.set(3);
expect(total()).toBe(360_000);
price.set(100_000);
expect(total()).toBe(300_000);
```

Điểm cần kiểm tra là sau **mỗi nguồn thay đổi**, `total()` luôn phản ánh các dependency hiện tại mà không cần gọi một hàm `recalculateTotal()`.

### 7.2. Kiểm tra việc bỏ kết quả từ tác vụ cũ

Ví dụ tối giản với RxJS `Subject`, mô phỏng hai yêu cầu bất đồng bộ:

```ts
import { Subject, switchMap } from 'rxjs';

const requests = new Subject<'first' | 'second'>();
const firstResponse = new Subject<string>();
const secondResponse = new Subject<string>();
const received: string[] = [];

const subscription = requests.pipe(
  switchMap(request =>
    request === 'first' ? firstResponse : secondResponse,
  ),
).subscribe(value => received.push(value));

requests.next('first');
requests.next('second');
firstResponse.next('kết quả cũ');
secondResponse.next('kết quả mới');

expect(received).toEqual(['kết quả mới']);
subscription.unsubscribe();
```

Ở thời điểm `requests.next('second')`, `switchMap` đã hủy đăng ký với `firstResponse`. Vì thế giá trị cũ phát sau đó không đi vào `received`. Trong dự án thực tế, cũng nên kiểm tra lỗi mạng, trạng thái tải, trường hợp không có từ khóa, hủy khi component bị phá hủy và các biên thời gian bằng công cụ như `TestScheduler` hoặc bộ kiểm thử HTTP của Angular.

Với NgRx, có thể kiểm tra reducer bằng cặp `(state, action) → nextState` và kiểm tra effect bằng action đầu vào cùng response giả lập. Điều quan trọng là assert **chuyển trạng thái quan sát được**, không chỉ việc một method đã được gọi.

## 8. Chọn cách tiếp cận theo nhu cầu

| Tình huống | Hướng triển khai thường phù hợp | Lý do |
| --- | --- | --- |
| Chuyển đổi dữ liệu một lần trong hàm thuần | Mệnh lệnh hoặc biểu thức thuần | Luồng thực thi ngắn, rõ ràng |
| Bắt click, submit, thao tác bàn phím | Hướng sự kiện tại ranh giới UI | Sự kiện xác định lúc khởi phát |
| Tính tổng giá trị từ các trường đang có | `signal` + `computed` | Không phải đồng bộ derived state thủ công |
| Gợi ý tìm kiếm với nhiều request liên tiếp | RxJS `valueChanges` + `switchMap` | Điều phối thời gian và bỏ kết quả từ request cũ |
| Theo dõi nguồn dữ liệu kéo dài theo vòng đời màn hình | `AsyncPipe`, `toSignal` hoặc `takeUntilDestroyed` | Đăng ký và hủy có chủ sở hữu rõ ràng |
| Nhiều feature dùng và cập nhật chung trạng thái | Cân nhắc NgRx Store/selector/effect | Tập trung quyền sở hữu state, chuẩn hóa chuyển đổi |

Đừng chọn công cụ chỉ vì ứng dụng “có sự kiện” hay “có bất đồng bộ”. Hãy xác định **bất biến cần giữ**. Với giỏ hàng, bất biến là `total` luôn bằng `quantity × unitPrice`. Với ô tìm kiếm, bất biến có thể là “kết quả hiển thị tương ứng với truy vấn mới nhất đã được chấp nhận”. Với store dùng chung, bất biến là state chỉ được thay đổi qua các chuyển đổi hợp lệ và có thể kiểm tra.

## 9. Bài tập tự luyện

**Bài tập 1 — Nhận diện mô hình:** Xét đoạn mã sau:

```ts
onIncrease(): void {
  this.count += 1;
  this.label = `Đã chọn ${this.count} mục`;
}
```

Giả sử Angular template gọi `onIncrease()` qua `(click)`. Hãy chỉ ra phần hướng sự kiện, phần mệnh lệnh và chỗ có thể thay bằng `computed`.

**Bài tập 2 — Thiết kế luồng:** Ô tìm kiếm cho phép nhập rất nhanh. API trả kết quả không theo thứ tự gửi request. Hãy chọn giữa `switchMap`, `concatMap`, `mergeMap`, `exhaustMap` và giải thích vì sao. Nếu yêu cầu mới chỉ được phát sau `debounceTime(300)`, hãy nêu điều gì có thể xảy ra trong 300 ms chờ đó.

**Bài tập 3 — Chuyển trạng thái:** Thiết kế một state gồm `items`, `loading`, `error`. Nêu trạng thái sau các action `LoadRequested`, `LoadSucceeded`, `LoadFailed`; với mỗi action, xác định các field cần thay đổi và field cần giữ nguyên.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `(click)` phát sinh sự kiện; các phép gán `count` và `label` là mệnh lệnh. Có thể dùng `count = signal(0)` và `label = computed(() => ...)` để loại bỏ việc cập nhật `label` thủ công.
2. Tìm kiếm kết quả mới nhất thường dùng `switchMap`. Trong thời gian debounce, tác vụ cũ có thể vẫn hoàn tất; nếu phải ẩn ngay dữ liệu cũ thì bổ sung cơ chế quản lý trạng thái từ lúc người dùng bắt đầu nhập.
3. `LoadRequested` thường đặt `loading=true` và xóa lỗi cũ; `LoadSucceeded` lưu `items`, đặt `loading=false`; `LoadFailed` đặt `loading=false` và lưu lỗi. Cần quyết định rõ có giữ danh sách kết quả trước đó khi lỗi hay không, rồi giữ quy tắc đó nhất quán.

</details>

## Ghi nhớ

- **Mệnh lệnh:** nêu những bước máy tính phải làm.
- **Hướng sự kiện:** nêu phản ứng với một sự kiện xuất hiện.
- **Phản ứng:** nêu quan hệ giữa các giá trị hoặc luồng để thay đổi được lan truyền có kiểm soát.
- **Trong Angular:** sự kiện kích hoạt hành động; Signals biểu diễn trạng thái hiện tại và giá trị suy diễn; RxJS phối hợp các luồng bất đồng bộ; NgRx cung cấp kiến trúc khi trạng thái và chuyển đổi trở nên phức tạp.

Thiết kế tốt thường kết hợp cả ba: tiếp nhận sự kiện ở biên hệ thống, thực thi hành động đúng lúc và giữ dữ liệu phụ thuộc nhất quán bằng các quan hệ phản ứng có thể kiểm thử.
