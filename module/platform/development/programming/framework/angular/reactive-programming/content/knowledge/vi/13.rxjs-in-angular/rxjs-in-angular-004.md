# Tạo view model stream kết hợp dữ liệu và trạng thái màn hình

## 1. Vì sao Angular cần một view model stream?

Một trang danh mục sản phẩm thường phụ thuộc vào nhiều thông tin cùng lúc: từ khóa tìm kiếm, danh mục đang chọn, kết quả trả về từ API, trạng thái tải, lỗi và danh sách rỗng. Nếu component tự quản lý nhiều biến như `products`, `isLoading`, `hasError`, `selectedCategory` rồi cập nhật từng biến trong những callback khác nhau, rất dễ tạo ra trạng thái mâu thuẫn:

- `isLoading = false` nhưng request chưa hoàn tất.
- `hasError = true` đồng thời giao diện lại báo “Không có sản phẩm”.
- Danh sách của từ khóa **A** xuất hiện dưới nhãn từ khóa **B** vì response đến ngược thứ tự.
- Component bị hủy mà subscription thủ công vẫn nhận dữ liệu.
- Một template đăng ký nhiều nơi vào cùng HTTP Observable lạnh và gây request trùng.

**View model (VM) stream** là một Observable phát ra những **ảnh chụp trạng thái đủ để render màn hình**, thường có kiểu `Observable<ViewModel>`. Thay vì template tự ghép nhiều Observable rời rạc rồi suy đoán ý nghĩa, pipeline tạo ra một giá trị nhất quán sau mỗi sự kiện có liên quan.

```text
Form/query/category ----┐
                        ├── RxJS pipeline ──> ViewModel$ ──> async pipe / toSignal ──> Template
HTTP success/error ------┘

Một ViewModel = bộ lọc hiện hành + trạng thái tải + dữ liệu đã xác nhận (nếu có)
```

Trong chương **RxJS trong Angular** thuộc module **ANGULAR_REACTIVE_PROGRAMMING**, kỹ thuật này kết hợp dữ liệu đồng bộ (form, Signal, lựa chọn người dùng) với dữ liệu bất đồng bộ (HTTP), đồng thời làm rõ trách nhiệm của `combineLatest`, `switchMap`, `catchError`, `startWith` và vòng đời subscription. Tư duy đó cũng áp dụng khi nguồn trạng thái do NgRx Store quản lý.

Sau bài học, bạn có thể:

1. Thiết kế ViewModel có kiểu tường minh, không dùng giá trị dữ liệu giả để biểu thị trạng thái tải.
2. Kết hợp các nguồn đầu vào đồng bộ bằng `combineLatest` và yêu cầu API bằng `switchMap`.
3. Phát `loading` theo từng lượt tải, phân biệt `empty` với `failed` và giữ kết quả gắn với đúng bộ lọc.
4. Đưa VM stream vào Angular template bằng `async` pipe hoặc `toSignal()` mà không tạo subscription thừa.
5. Xác định khi nào cần `shareReplay`, cache service, Signals hoặc NgRx selectors.
6. Kiểm thử dữ liệu đến sai thứ tự, lỗi HTTP, chuyển bộ lọc nhanh và việc hủy subscription.

## 2. ViewModel không chỉ là một object chứa dữ liệu

Xét trang danh mục có hai điều khiển:

- Từ khóa `query`, ban đầu là chuỗi rỗng `''` vì người dùng **thực sự chưa nhập gì**.
- Danh mục `category`, ban đầu là `'all'` theo lựa chọn mặc định của giao diện.

API trả về một mảng sản phẩm. Mảng `[]` **chỉ có nghĩa “không có kết quả” khi API đã trả thành công**, không phải giá trị mặc định lúc request đang chạy.

Một kiểu ViewModel nên chỉ cho phép những tổ hợp dữ liệu hợp lệ:

```ts
export type Category = 'all' | 'books' | 'tech';

export interface CatalogFilters {
  readonly query: string;
  readonly category: Category;
}

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

export type CatalogVm =
  | { kind: 'loading'; filters: CatalogFilters }
  | { kind: 'ready'; filters: CatalogFilters; products: readonly Product[] }
  | { kind: 'empty'; filters: CatalogFilters }
  | { kind: 'failed'; filters: CatalogFilters; message: string };
```

Các nhánh trên là một *discriminated union* theo `kind`:

| `kind` | Ý nghĩa | Dữ liệu template được phép đọc |
| --- | --- | --- |
| `loading` | Bộ lọc hiện hành đã tạo yêu cầu, chưa có kết quả cuối. | `filters`; không có `products` giả. |
| `ready` | API trả thành công một danh sách có sản phẩm. | `filters` và `products` được xác nhận. |
| `empty` | API trả thành công danh sách rỗng. | `filters`, lời nhắn “Không có kết quả”. |
| `failed` | Lượt tải thất bại và được xử lý thành dữ liệu lỗi cho UI. | `filters`, thông báo phù hợp. |

Có thể gộp `empty` vào `ready(products: [])` nếu template thích kiểm tra `products.length`. Tách `empty` thành một nhánh riêng có lợi khi giao diện cho trạng thái rỗng một hành động hay bố cục độc lập. **Cả hai thiết kế đều đúng nếu không nhầm “rỗng” với “chưa tải” hay “lỗi”.**

### Vì sao không dùng nhiều cờ Boolean?

Ví dụ dễ gây vấn đề:

```ts
interface FragileVm {
  products: Product[];
  isLoading: boolean;
  hasError: boolean;
  isEmpty: boolean;
}
```

Kiểu này cho phép cả `isLoading = true`, `hasError = true` và `isEmpty = true` cùng lúc. Nếu không có bộ quy tắc duy trì bất biến, template phải tự chọn ưu tiên giữa những cờ mâu thuẫn. Một union chỉ cho phép **một trạng thái cấp cao** tại mỗi thời điểm giúp tránh tổ hợp không hợp lệ ngay từ tầng kiểu dữ liệu.

### Quy tắc bất biến của VM

Với mô hình ví dụ:

1. Mỗi emission có `filters`: dữ liệu luôn đi cùng ngữ cảnh bộ lọc mà nó thuộc về.
2. Chỉ `ready` có danh sách có phần tử; `empty` là thành công với số phần tử bằng 0.
3. Không phát `ready` trước khi API có kết quả.
4. Khi bộ lọc đổi, emission đầu của lượt mới phải phản ánh `loading` của **bộ lọc mới**.
5. Nếu lượt tải A đã bị thay bằng B, kết quả của A không được đi vào VM hiện hành.
6. Component không tự sửa `products` và `isLoading` theo từng callback; nó tiêu thụ **một VM** được pipeline tạo ra.

## 3. Xây hàm ánh xạ kết quả có thể kiểm thử độc lập

Đầu tiên, tách phép tính đồng bộ khỏi điều phối HTTP. Hàm dưới đây biến một kết quả **đã tải thành công** thành VM. Nó không gọi API và không sinh tác dụng phụ:

```ts
export function toCatalogSuccess(
  filters: CatalogFilters,
  products: readonly Product[],
): CatalogVm {
  return products.length === 0
    ? { kind: 'empty', filters }
    : { kind: 'ready', filters, products };
}
```

Nếu API trả về `[]`, kết quả là `{ kind: 'empty', filters }`. Nếu API trả về danh sách, kết quả là `ready`. Cả hai đều là kết quả từ kênh `next` của HTTP Observable, khác với lỗi kỹ thuật truyền qua kênh `error`.

Việc giữ hàm thuần túy này mang lại ba lợi ích: có thể test không cần Angular `TestBed`, logic render không bị lẫn với thời điểm hoàn tất request, và có thể tái sử dụng khi nguồn sản phẩm đến từ cache hoặc một lớp quản lý dữ liệu khác.

## 4. Kết hợp các bộ lọc đồng bộ bằng `combineLatest`

Trong Angular Reactive Forms, `FormControl.valueChanges` phát mỗi khi giá trị thay đổi, nhưng không tự phát giá trị hiện hành ngay trong mọi lần subscribe. Nếu muốn xây một bộ lọc đầy đủ khi màn hình bắt đầu hoạt động, có thể dùng `startWith(control.value)` cho mỗi nguồn:

```ts
import { FormControl } from '@angular/forms';
import { combineLatest, distinctUntilChanged, map, startWith } from 'rxjs';

const queryControl = new FormControl('', { nonNullable: true });
const categoryControl = new FormControl<Category>('all', {
  nonNullable: true,
});

const filters$ = combineLatest([
  queryControl.valueChanges.pipe(startWith(queryControl.value)),
  categoryControl.valueChanges.pipe(startWith(categoryControl.value)),
]).pipe(
  map(([query, category]): CatalogFilters => ({
    query: query.trim(),
    category,
  })),
  distinctUntilChanged(
    (a, b) => a.query === b.query && a.category === b.category,
  ),
);
```

**Vì sao đây không phải giá trị khởi tạo giả?** `''` và `'all'` là **giá trị thật của FormControl ngay khi tạo**. Trái lại, nếu một nguồn là `GET /api/products` chưa phản hồi thì `startWith([])` trên nguồn đó sẽ khiến giao diện tưởng rằng API đã xác nhận danh sách rỗng.

`combineLatest` chỉ phát sau khi **mỗi nguồn đã phát ít nhất một giá trị**. Bằng cách đặt `startWith` ở các điều khiển có giá trị khởi tạo thực, ta có ngay bộ lọc hợp lệ:

```text
queryControl$      "" ------- "ang" ----- "angular"
categoryControl$   "all" ------------------- "tech"
filters$           ("","all") ("ang","all") ("angular","all")
                                            ("angular","tech")
```

Mỗi lần một trường đổi, `combineLatest` dùng giá trị gần nhất của trường còn lại. `distinctUntilChanged` với bộ so sánh nội dung loại những emission tạo ra cùng một bộ lọc, chẳng hạn khi người dùng thêm khoảng trắng rồi `trim()` cho kết quả không đổi.

### Không nên gom dữ liệu giả chỉ để `combineLatest` phát

```ts
// Không nên: API chưa trả lời mà lại phát [] như kết quả thành công.
const wrongVm$ = combineLatest([
  filters$,
  productsFromApi$.pipe(startWith([] as Product[])),
]);
```

Ở đây `productsFromApi$` là một nguồn HTTP đã được định nghĩa trong ứng dụng. Trường hợp sai nằm ở **ngữ nghĩa của mảng rỗng**, không nằm ở `combineLatest`. Khi dữ liệu có trạng thái tải, hãy kết hợp **trạng thái có kiểu** hoặc đặt phép tải trong `switchMap` như phần tiếp theo.

## 5. Một pipeline tạo VM cho mỗi bộ lọc

Ta xây hàm `buildCatalogVm` nhận Observable bộ lọc và hàm tải dữ liệu. Việc truyền hàm tải vào giúp tách quy tắc trạng thái ra khỏi `HttpClient` và thuận tiện kiểm thử bằng Observable giả.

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

export function buildCatalogVm(
  filters$: Observable<CatalogFilters>,
  loadProducts: (
    filters: CatalogFilters,
  ) => Observable<readonly Product[]>,
): Observable<CatalogVm> {
  return filters$.pipe(
    distinctUntilChanged(
      (a, b) => a.query === b.query && a.category === b.category,
    ),
    switchMap(filters =>
      loadProducts(filters).pipe(
        map(products => toCatalogSuccess(filters, products)),
        catchError(() =>
          of<CatalogVm>({
            kind: 'failed',
            filters,
            message: 'Không thể tải sản phẩm. Hãy thử lại.',
          }),
        ),
        startWith({ kind: 'loading', filters } as CatalogVm),
      ),
    ),
  );
}
```

**Đây là phần cốt lõi của bài:**

1. Mỗi `filters` mới là một **ý định xem danh sách** theo tiêu chí mới.
2. `switchMap` hủy đăng ký vào inner Observable của bộ lọc cũ và theo dõi inner mới.
3. `startWith({ kind: 'loading', filters })` phát trạng thái tải cho **mỗi lượt**, trước khi HTTP trả kết quả.
4. `map` gọi `toCatalogSuccess` để biến thành `ready` hoặc `empty`; những trạng thái này chỉ xuất hiện **sau khi nguồn trả dữ liệu thật**.
5. `catchError` nằm **bên trong** `switchMap`, chuyển lỗi của một lần tải thành `failed` mà không làm chết `filters$`. Lần thay đổi bộ lọc kế tiếp vẫn có thể tải tiếp.
6. Mọi VM đều giữ `filters` của chính request tạo ra nó; nhờ vậy UI không gắn sản phẩm A với nhãn bộ lọc B.

### Diễn biến khi người dùng đổi bộ lọc

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant F as filters$
    participant S as switchMap
    participant H as HttpClient
    participant V as VM / UI
    U->>F: query = "A"
    F->>S: filters A
    S-->>V: loading(A)
    S->>H: GET A
    U->>F: query = "B"
    F->>S: filters B
    Note over S: Unsubscribe GET A
    S-->>V: loading(B)
    S->>H: GET B
    H-->>S: products B
    S-->>V: ready(B) / empty(B)
    Note over H: Request A có thể đã xử lý ở server
    Note over V: Response cũ của A không được dùng cho B
```

Nếu A đã bắt đầu xử lý ở máy chủ, hủy `HttpClient` ở phía client **không nhất thiết ngừng mọi công việc ở máy chủ**. Với truy vấn `GET` chỉ dùng kết quả mới nhất, điều quan trọng là **UI không bị phản hồi cũ ghi đè**. Không áp dụng `switchMap` theo cách này một cách máy móc cho `POST` tạo giao dịch có tác dụng phụ.

### Nếu lỗi xảy ra thì sao?

Giả sử request A lỗi `503`. `catchError` phát `{ kind: 'failed', filters: A, message: ... }` rồi inner của A kết thúc. `filters$` vẫn tiếp tục phát; khi người dùng chọn B, `switchMap` tạo một inner mới. Đây là khác biệt với cách đặt `catchError` ngoài `switchMap`: bắt lỗi ở ngoài rồi trả `of(failed)` thường làm **toàn bộ chuỗi lựa chọn bộ lọc** kết thúc sau lần lỗi đầu tiên.

## 6. Ví dụ Angular hoàn chỉnh: màn hình danh mục có tìm kiếm và lọc

Ví dụ sau sử dụng:

- Angular **standalone component** và Reactive Forms.
- `HttpClient` để gọi `GET /api/products?q=...&category=...`.
- `combineLatest` kết hợp bộ lọc.
- `buildCatalogVm` tạo trạng thái tải, thành công, rỗng, lỗi.
- `toSignal()` đưa một VM stream duy nhất vào template.

Giả định ứng dụng đã cấu hình `provideHttpClient()` và backend trả về `Product[]` theo bộ lọc.

```ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { combineLatest, distinctUntilChanged, map, startWith } from 'rxjs';
import { buildCatalogVm } from './catalog-vm';
import type {
  Category,
  CatalogFilters,
  CatalogVm,
  Product,
} from './catalog-vm';

const INITIAL_FILTERS: CatalogFilters = {
  query: '',
  category: 'all',
};

@Component({
  selector: 'app-product-catalog',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input id="query" type="search" [formControl]="queryControl" />

    <label for="category">Danh mục</label>
    <select id="category" [formControl]="categoryControl">
      <option value="all">Tất cả</option>
      <option value="books">Sách</option>
      <option value="tech">Công nghệ</option>
    </select>

    @if (vm(); as state) {
      <p>
        Bộ lọc: "{{ state.filters.query || 'Tất cả từ khóa' }}"
        / {{ state.filters.category }}
      </p>

      @switch (state.kind) {
        @case ('loading') {
          <p role="status">Đang tải sản phẩm...</p>
        }
        @case ('failed') {
          <p role="alert">{{ state.message }}</p>
        }
        @case ('empty') {
          <p>Không có sản phẩm phù hợp.</p>
        }
        @case ('ready') {
          <p>Tìm thấy {{ state.products.length }} sản phẩm.</p>
          <ul>
            @for (product of state.products; track product.id) {
              <li>{{ product.name }} – {{ product.price }} đ</li>
            }
          </ul>
        }
      }
    }
  `,
})
export class ProductCatalogComponent {
  private readonly http = inject(HttpClient);

  readonly queryControl = new FormControl('', { nonNullable: true });
  readonly categoryControl = new FormControl<Category>('all', {
    nonNullable: true,
  });

  private readonly filters$ = combineLatest([
    this.queryControl.valueChanges.pipe(
      startWith(this.queryControl.value),
    ),
    this.categoryControl.valueChanges.pipe(
      startWith(this.categoryControl.value),
    ),
  ]).pipe(
    map(([query, category]): CatalogFilters => ({
      query: query.trim(),
      category,
    })),
    distinctUntilChanged(
      (a, b) => a.query === b.query && a.category === b.category,
    ),
  );

  readonly vm = toSignal(
    buildCatalogVm(
      this.filters$,
      filters => this.http.get<readonly Product[]>(
        '/api/products',
        {
          params: {
            q: filters.query,
            category: filters.category,
          },
        },
      ),
    ),
    {
      initialValue: {
        kind: 'loading',
        filters: INITIAL_FILTERS,
      } as CatalogVm,
    },
  );
}
```

**Đọc từ đầu đến cuối:**

1. Khi component được tạo, form thật sự có `query = ''` và `category = 'all'`.
2. `startWith` trên mỗi `valueChanges` cung cấp hai giá trị khởi tạo **đúng với form**; `combineLatest` phát bộ lọc ban đầu.
3. `buildCatalogVm` phát `loading`, rồi khởi động GET tương ứng; **không phát danh sách giả** trước response.
4. Khi HTTP trả mảng có phần tử, VM chuyển sang `ready`; mảng rỗng chuyển sang `empty`; lỗi chuyển sang `failed`.
5. Khi query hoặc category đổi, `switchMap` ngừng theo dõi request cũ và bắt đầu lượt mới. Lượt mới phát `loading` cho chính bộ lọc mới.
6. Template chỉ dùng **một Signal VM**. Nó không phải tự phối hợp một `isLoading$` riêng, một `products$` riêng và một `error$` riêng để suy ra trạng thái.
7. `toSignal` tạo subscription và mặc định hủy khi injection context của component bị destroy. Không có `subscribe()` thủ công cần quản lý trong component này.

### Vì sao dùng `initialValue` thay cho `requireSync: true`?

Ở pipeline cụ thể trên, hai `FormControl.valueChanges` đã được seed và `startWith(loading)` ở inner thường làm VM phát đồng bộ. Tuy nhiên, `toSignal(..., { initialValue })` nói rõ **ý nghĩa giao diện trước emission đầu**, đồng thời giữ component an toàn khi nguồn bộ lọc sau này được thay bằng router, HTTP hoặc một Observable không bảo đảm phát ngay.

Chỉ sử dụng `requireSync: true` nếu **hợp đồng nguồn luôn có emission đồng bộ khi subscribe**, kể cả sau mọi toán tử scheduling. Với nguồn HTTP hoặc nguồn có thể chưa phát, `requireSync` không phải cách tạo giá trị khởi tạo.

### Lưu ý về request khi gõ nhanh

Ví dụ ưu tiên minh họa đúng quan hệ trạng thái nên mỗi bộ lọc mới được xử lý ngay. Khi người dùng gõ liên tục, số GET có thể tăng dù `switchMap` hủy các request cũ. Có thể thêm `debounceTime` **theo nhu cầu**, nhưng cần nhận rõ hệ quả về thời điểm hủy:

```ts
import { debounceTime, distinctUntilChanged } from 'rxjs';

const debouncedQuery$ = queryControl.valueChanges.pipe(
  debounceTime(250),
  distinctUntilChanged(),
);
```

Đây là đoạn minh họa trong ngữ cảnh đã có `queryControl`. Nếu `debounceTime(250)` được đặt **trước `switchMap`**, bộ lọc mới chỉ đến `switchMap` sau 250 ms im lặng; trong khoảng này request cũ vẫn có thể hoàn thành và phát kết quả. Với giao diện cần ẩn hoặc vô hiệu hóa kết quả cũ **ngay khi người dùng gõ**, hãy thiết kế luồng ý định tức thời tách khỏi luồng kích hoạt HTTP, hoặc áp dụng cơ chế hủy/trạng thái mới tại thời điểm nhập liệu. Không tuyên bố “đã hủy request A ngay lúc gõ B” nếu chính pipeline đang trì hoãn emission B.

## 7. Đầu ra VM là trạng thái của một thời điểm, không phải nhật ký thao tác

Một VM stream thường có tính chất:

```text
filters A   -> loading(A) -> ready(A, products)
filters B   -> loading(B) -> empty(B)
filters C   -> loading(C) -> failed(C)
filters D   -> loading(D) -> ready(D, products)
```

Nó có thể phát **nhiều lần** trong cùng một lượt tải, vì `loading` và `ready` là hai ảnh chụp trạng thái khác nhau. Một consumer được phép render mỗi emission, nhưng **không nên coi mọi emission là lệnh cần thực thi một lần**.

Ví dụ, không nên đặt `router.navigate(...)` hoặc `submitOrder()` trong callback của một VM đã được `shareReplay`, bởi subscriber mới có thể nhận lại VM cũ và vô tình thực thi tác dụng phụ. Dữ liệu để render có thể được phát lại; **command tạo giao dịch** cần luồng xử lý và cơ chế chống thực hiện trùng riêng.

### Loading không nhất thiết phải xóa dữ liệu trước

Mô hình union ở trên cố ý **không giữ danh sách cũ trong trạng thái loading**; giao diện chỉ hiển thị “Đang tải”. Có những màn hình muốn *stale-while-revalidate*: giữ dữ liệu A khi đang tải lại A hoặc khi tìm kiếm B.

Khi đó cần **diễn đạt tính cũ của dữ liệu bằng kiểu**, không âm thầm gắn dữ liệu A dưới nhãn B:

```ts
type RefreshingVm =
  | { kind: 'loading'; filters: CatalogFilters }
  | {
      kind: 'refreshing';
      requestedFilters: CatalogFilters;
      previousFilters: CatalogFilters;
      previousProducts: readonly Product[];
    }
  | { kind: 'ready'; filters: CatalogFilters; products: readonly Product[] }
  | { kind: 'failed'; filters: CatalogFilters; message: string };
```

`previousFilters` giải thích sản phẩm đang hiển thị thuộc truy vấn nào. Nếu nghiệp vụ không chấp nhận hiển thị dữ liệu cũ, mô hình `loading/ready/empty/failed` đơn giản ở phần trước dễ kiểm chứng hơn.

## 8. Khi nhiều nguồn bất đồng bộ độc lập cùng tạo một màn hình

Trang dashboard có thể cần:

- Kết quả sản phẩm.
- Quyền của người dùng để biết nút “Chỉnh sửa” có được hiển thị hay không.
- Lựa chọn lọc hiện hành.

Nếu quyền và sản phẩm đều đến từ API riêng, **đừng dùng `startWith(false)` cho quyền chưa xác định** rồi khẳng định người dùng “không có quyền”. Thay vào đó, mỗi nguồn phát **một trạng thái có tên**:

```ts
type LoadState<T> =
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'failed'; message: string };

type Permission = 'read-only' | 'can-edit';

function asLoadState<T>(
  request$: Observable<T>,
): Observable<LoadState<T>> {
  return request$.pipe(
    map((data): LoadState<T> => ({ kind: 'ready', data })),
    catchError(() =>
      of<LoadState<T>>({
        kind: 'failed',
        message: 'Không thể tải dữ liệu.',
      }),
    ),
    startWith({ kind: 'loading' } as LoadState<T>),
  );
}

const combined$ = combineLatest([
  asLoadState(productsRequest$),
  asLoadState(permissionRequest$),
]);
```

Ở ví dụ này `productsRequest$` và `permissionRequest$` là hai Observable API đã được định nghĩa, còn các toán tử RxJS được import như phần trước. `combineLatest` có thể phát cặp `[loading, loading]` ngay vì đó là **trạng thái tải thật**, không phải dữ liệu giả. Khi một nguồn đã `ready` và nguồn còn lại `loading`, VM tổng hợp phải phản ánh **sự thiếu dữ liệu**, không được suy ra toàn trang đã `ready`.

Có thể viết một hàm kết hợp thuần:

```ts
type CombinedVm =
  | { kind: 'loading' }
  | { kind: 'failed'; message: string }
  | {
      kind: 'ready';
      products: readonly Product[];
      permission: Permission;
    };

function toCombinedVm(
  products: LoadState<readonly Product[]>,
  permission: LoadState<Permission>,
): CombinedVm {
  if (products.kind === 'failed') {
    return { kind: 'failed', message: products.message };
  }
  if (permission.kind === 'failed') {
    return { kind: 'failed', message: permission.message };
  }
  if (products.kind === 'loading' || permission.kind === 'loading') {
    return { kind: 'loading' };
  }

  return {
    kind: 'ready',
    products: products.data,
    permission: permission.data,
  };
}
```

Thứ tự ưu tiên **failed trước loading** là quyết định của ví dụ: một API lỗi thì toàn trang hiện lỗi ngay. Ứng dụng khác có thể cần hiển thị một phần, thử lại riêng từng nguồn hoặc giữ dữ liệu cũ. Khi đó dùng union có thêm `partial`/`refreshing` và quy tắc rõ ràng; không tự trộn các cờ `isLoading`, `isError` rồi để template đoán.

### Khi nào dùng `forkJoin` thay vì `combineLatest`?

Nếu chỉ cần một bộ dữ liệu cuối cùng từ nhiều HTTP Observable hữu hạn, `forkJoin` có thể đơn giản: đợi mọi nguồn hoàn thành rồi phát một lần. Nếu màn hình phải cập nhật theo nguồn thay đổi (bộ lọc, lựa chọn, permissions trong store), `combineLatest` phù hợp để phản ứng sau mỗi emission, với điều kiện đã hiểu quy tắc **mọi nguồn phải có emission đầu tiên**.

Đừng dùng `forkJoin` cho nguồn sống lâu không bao giờ `complete` như `Subject` của state UI hoặc `valueChanges`; kết quả có thể không bao giờ phát. Ngược lại, đừng mặc định `combineLatest` tự phát loading nếu một nguồn chưa từng phát; muốn UI có loading trước dữ liệu, phải mô hình hóa trạng thái ấy rõ ràng.

## 9. Nơi sở hữu state, subscription và cache

Để xây một màn hình, ta cần phân biệt **VM của component**, **nguồn dữ liệu dùng chung** và **trạng thái nghiệp vụ sống lâu**:

| Phạm vi | Đối tượng điển hình | Nên sở hữu gì? |
| --- | --- | --- |
| Component | FormControl, bộ lọc cục bộ, `CatalogVm` render | Subscription của chính màn hình; trạng thái chỉ cần khi view tồn tại. |
| Service chia sẻ | HTTP API adapter, cache GET, nguồn sự kiện từ server | Truy cập dữ liệu và vòng đời cache/nguồn chung, không phụ thuộc một template. |
| NgRx Store / state service | Giỏ hàng, phiên đăng nhập, dữ liệu nhiều màn hình cùng sửa | State nghiệp vụ lâu sống và reducer/chính sách cập nhật. |

Không nhất thiết đẩy mọi VM vào store toàn cục. Một `CatalogVm` hình thành từ filter của component và HTTP GET có thể chỉ cần tồn tại trong component. Ngược lại, không nên để mỗi component sở hữu riêng một bản sao trạng thái giỏ hàng dùng cho toàn ứng dụng.

### `async` pipe và `toSignal()`: chọn một owner của subscription

Hai cách phổ biến:

**Cách A: Observable trong template**

```ts
import { AsyncPipe } from '@angular/common';

// Trong component standalone, thêm AsyncPipe vào imports.
readonly vm$ = buildCatalogVm(this.filters$, loadProducts);

// Template ví dụ:
// @if (vm$ | async; as state) { ... }
```

`AsyncPipe` đăng ký và tự hủy subscription của nó khi view bị hủy. Nếu cùng một Observable lạnh được dùng bởi nhiều `async` pipe độc lập, có thể tạo nhiều subscription. Cách giảm lặp là **một lần bind trong template** hoặc chủ động chia sẻ nguồn khi thực sự cần.

**Cách B: Observable chuyển thành Signal**

```ts
import { toSignal } from '@angular/core/rxjs-interop';

// Trong injection context của component:
readonly vm = toSignal(this.vm$, {
  initialValue: {
    kind: 'loading',
    filters: INITIAL_FILTERS,
  } as CatalogVm,
});

// Template: @if (vm(); as state) { ... }
```

`toSignal()` tạo một subscription ngay khi được gọi và mặc định dọn nó theo injection context. Tạo **một Signal** rồi dùng nhiều lần trong template/computed, thay vì gọi `toSignal(this.vm$)` ở từng method. Khi source có thể lỗi, nên chuyển lỗi thành `failed` trong pipeline trước khi đưa vào Signal, vì lỗi chưa xử lý có thể được ném khi đọc Signal.

### Có cần `shareReplay` không?

Nếu VM Observable được nhiều consumer **thực sự cùng subscribe**, có thể cân nhắc:

```ts
import { shareReplay } from 'rxjs';

const sharedVm$ = buildCatalogVm(filters$, loadProducts).pipe(
  shareReplay({ bufferSize: 1, refCount: true }),
);
```

`shareReplay` giúp nhiều subscriber đồng thời dùng chung một pipeline và nhận lại VM cuối. Nhưng cần hiểu giới hạn:

- Với `refCount: true` và nguồn ngoài sống lâu như form `valueChanges`, khi mọi consumer unsubscribe, kết nối tới nguồn có thể được dọn; subscriber mới sau đó có thể khởi động lại pipeline từ trạng thái đầu. Không xem cache này là **nguồn sự thật bền vững**.
- Nếu component đã dùng một `toSignal()` duy nhất, thêm `shareReplay` cho riêng VM đó thường **không cần thiết**.
- Nếu cache chứa dữ liệu theo tài khoản, cần chính sách vô hiệu hóa khi đổi người dùng; `shareReplay(1)` không tự biết ranh giới phiên.
- `shareReplay({ bufferSize: 1, refCount: false })` trên nguồn vô hạn có thể giữ upstream tiếp tục hoạt động sau khi không còn consumer. Cần chọn cấu hình theo vòng đời và đo thực tế.

Nếu muốn cache HTTP dùng chung giữa các màn hình, nên xác định chính sách cache ở service hoặc lớp dữ liệu có quyền sở hữu rõ, không thêm `shareReplay` rải rác vào từng component.

## 10. Signals, RxJS và NgRx có trách nhiệm khác nhau

Một cách tư duy nhất quán:

```text
Angular Signal/FormControl  -> giá trị người dùng đang chọn
RxJS                        -> điều phối thay đổi, HTTP, hủy yêu cầu cũ
Reducer / Store             -> chuyển action thành state nghiệp vụ lâu sống
ViewModel                   -> state đủ để render một màn hình
Template                    -> hiển thị theo nhánh VM, phát ý định tương tác
```

Với một form đơn giản, Signals có thể đủ để lưu bộ lọc; sử dụng `toObservable(signal)` nếu cần chuyển bộ lọc vào pipeline HTTP. `toObservable` phản ánh các thay đổi Signal thông qua cơ chế effect; không nên mặc định mọi thay đổi trung gian của Signal đều trở thành từng emission đồng bộ độc lập. Nếu muốn xử lý mọi event riêng lẻ, hãy chọn nguồn sự kiện có hợp đồng phù hợp.

Khi dùng NgRx, có thể tạo VM từ các selector:

```ts
// Giả định selectors được định nghĩa và Store được inject sẵn:
const catalogVm$ = combineLatest([
  store.select(selectCatalogLoadState),
  store.select(selectCurrentFilters),
]).pipe(
  map(([loadState, filters]) =>
    presentCatalog(loadState, filters),
  ),
);
```

Đây là **sơ đồ ý tưởng**, trong đó `selectCatalogLoadState` mang state có kiểu, `selectCurrentFilters` là bộ lọc của store và `presentCatalog` là hàm thuần ánh xạ sang VM. Nếu cả hai selector thuộc cùng feature state, một selector NgRx kết hợp trực tiếp có thể gọn hơn. Quan trọng hơn, bộ dữ liệu trong `loadState` phải gắn với **request/filter mà nó thực sự thuộc về**; chỉ ghép “filter mới” với “kết quả cũ” có thể tạo VM sai nghĩa khi đang tải.

Với NgRx Effects, `switchMap` thường hợp lý cho GET chỉ cần kết quả mới nhất; `concatMap`, `exhaustMap` hoặc `mergeMap` có ngữ nghĩa khác nhau với tác vụ ghi. **Việc ngắt subscription client không chứng minh giao dịch server bị rollback**, và một VM stream không nên tự đảm nhận tính duy nhất của thao tác ghi.

## 11. Phân biệt lỗi, complete, unsubscribe và trạng thái màn hình

Một HTTP Observable thường phát dữ liệu rồi `complete()`, hoặc phát `error(err)`. Khi `catchError` chuyển lỗi thành `{ kind: 'failed' }`, đó là **một giá trị** đi qua kênh `next` để template render; không phải nguồn HTTP lỗi đã “chạy tiếp”.

```ts
const requestState$ = http.get<readonly Product[]>('/api/products').pipe(
  map(products => toCatalogSuccess(INITIAL_FILTERS, products)),
  catchError(() =>
    of<CatalogVm>({
      kind: 'failed',
      filters: INITIAL_FILTERS,
      message: 'Không thể tải sản phẩm.',
    }),
  ),
  startWith({ kind: 'loading', filters: INITIAL_FILTERS } as CatalogVm),
);
```

Code minh họa này giả định `http`, `INITIAL_FILTERS` và các kiểu/hàm đã được định nghĩa như trước. `complete()` không phải một VM “thành công” tự động; giá trị `ready/empty` phải đến từ response đã được xác nhận.

`finalize()` của RxJS chạy khi luồng hoàn thành, lỗi **hoặc bị unsubscribe**. Không nên dùng:

```ts
// Không nên dùng finalize để khẳng định request thành công:
finalize(() => uiState.set({ kind: 'ready', products: [] }));
```

Lý do: chuyển bộ lọc bằng `switchMap` cũng có thể unsubscribe request cũ và kích hoạt `finalize`, khiến UI bị ghi dữ liệu giả hoặc state sai lượt. Trong thiết kế VM, luồng kết quả có kiểu và khóa bộ lọc rõ ràng nên là **nguồn quyết định trạng thái hiển thị**.

### Nút “Thử lại” là một ý định mới

Nếu bộ lọc không đổi mà người dùng muốn thử lại sau lỗi, `distinctUntilChanged` có thể bỏ cùng bộ lọc. Cách đúng là mô hình hóa **reload trigger** riêng, thay vì tự sửa VM thành `loading` mà không tạo request:

```ts
import { combineLatest, map, scan, startWith, Subject } from 'rxjs';

const retryClick$ = new Subject<void>();

const retryVersion$ = retryClick$.pipe(
  // Mỗi lần click tạo một tín hiệu mới.
  scan(version => version + 1, 0),
  startWith(0),
);

const requests$ = combineLatest([filters$, retryVersion$]).pipe(
  map(([filters, version]) => ({ filters, version })),
);
```

Ở đây `filters$` đã được định nghĩa từ trước. Điểm thiết kế là **version đổi dù filters không đổi**, tạo ý định tải mới. Hãy đặt `switchMap` theo `requests$` và chỉ loại trùng bộ lọc ở luồng `filters$` trước khi kết hợp; nếu `distinctUntilChanged` chỉ so sánh filters *sau* khi ghép version, nó có thể nuốt mất yêu cầu thử lại.

Nếu cần hủy một lần retry cũ khi người dùng nhấn tiếp, `switchMap` thích hợp cho GET. Với POST có tác dụng phụ, phải chọn chính sách điều phối và xử lý kết quả chưa xác định theo hợp đồng backend, không mặc định retry an toàn.

## 12. Hiệu năng và tính ổn định của VM stream

Tạo một VM không có nghĩa phải phát lại toàn bộ object trong mọi lần change detection. Cần chú ý:

| Vấn đề | Hướng xử lý |
| --- | --- |
| Gõ một ký tự tạo một request ngay | Cân nhắc `debounceTime` với lưu ý thời điểm hủy, hoặc cache/hủy theo yêu cầu. |
| Bộ lọc không thực sự đổi | `distinctUntilChanged` với comparator cho giá trị có kiểu. |
| Cùng HTTP Observable bị subscribe nhiều lần | Một `async` binding, một `toSignal` hoặc chia sẻ đúng phạm vi bằng `shareReplay`. |
| VM chứa object/mảng rất lớn | Giữ dữ liệu cần render, phân trang/virtual scroll, hạn chế copy và cache không giới hạn. |
| Lặp lại object state mới dù dữ liệu không đổi | Có thể thêm phép so sánh theo ngữ nghĩa, nhưng tránh deep equality nặng trên mọi emission. |
| Màn hình rời đi nhưng nguồn vẫn chạy | `async`/`toSignal`/`takeUntilDestroyed` và teardown nguồn tùy biến. |
| Trang cần tổng hợp nguồn mới chưa có emission | Mô hình `loading/idle` hoặc seed giá trị **thực** của nguồn, không dùng dữ liệu giả. |
| Hai request trả về ngược thứ tự | `switchMap` cho yêu cầu đọc “mới nhất thắng”; giữ filter/request ID trong VM. |

Một số thao tác biến đổi/format có thể nên đặt trong `computed`, selector hoặc mapper thuần, miễn là không làm cho dữ liệu hiện hành mất liên hệ với nguồn. Nếu VM stream được chia sẻ cho nhiều component, cần xác định **ai sở hữu VM và khi nào cache hết hạn**, không chỉ tập trung vào số toán tử.

### Khi nào không cần một VM stream phức tạp?

Nếu component chỉ hiển thị một Signal số lượng, dùng `signal()` và `computed()` có thể rõ ràng hơn pipeline RxJS dài. Nếu store đã trả một selector VM hoàn chỉnh, component không nhất thiết phải bọc thêm nhiều `combineLatest`. View model stream hữu ích khi thực sự có **nhiều nguồn cần điều phối theo thời gian** và giao diện cần một hợp đồng trạng thái duy nhất.

## 13. Kiểm thử ViewModel không phụ thuộc HTTP thật

Vì `buildCatalogVm` nhận một hàm `loadProducts`, có thể kiểm thử logic điều phối bằng Observable giả. Nên tách ba lớp:

1. **Unit test thuần** cho `toCatalogSuccess` và bất biến `empty/ready`.
2. **RxJS TestScheduler** cho thứ tự phát, hủy yêu cầu cũ và khả năng tiếp tục sau lỗi.
3. **Angular HTTP testing** cho integration giữa `HttpClient`, bộ lọc và hủy request.

### 13.1. Unit test phép ánh xạ

```ts
describe('toCatalogSuccess', () => {
  const filters: CatalogFilters = {
    query: 'angular',
    category: 'books',
  };

  it('phân biệt kết quả rỗng với trạng thái chưa tải', () => {
    expect(toCatalogSuccess(filters, [])).toEqual({
      kind: 'empty',
      filters,
    });
  });

  it('trả ready khi API đã có sản phẩm', () => {
    const product: Product = {
      id: 'B01',
      name: 'Sách Angular',
      price: 120_000,
    };

    expect(toCatalogSuccess(filters, [product])).toEqual({
      kind: 'ready',
      filters,
      products: [product],
    });
  });
});
```

### 13.2. Marble test: phản hồi của A không ghi đè B

Giả sử người dùng chọn bộ lọc A tại frame 1 rồi đổi sang B ở frame 6. Response A sẽ đến muộn hơn, response B đến sớm:

```ts
import { TestScheduler } from 'rxjs/testing';

describe('buildCatalogVm', () => {
  it('hủy A khi có B và chỉ render dữ liệu của B', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable, expectSubscriptions }) => {
      const A: CatalogFilters = { query: 'A', category: 'all' };
      const B: CatalogFilters = { query: 'B', category: 'all' };
      const productB: Product = {
        id: 'P-B',
        name: 'Sản phẩm B',
        price: 50_000,
      };

      const filters$ = hot('-a----b------|', { a: A, b: B });
      const requestA$ = cold('--------x|', {
        x: [{ id: 'P-A', name: 'Sản phẩm A', price: 100_000 }],
      });
      const requestB$ = cold('--y|', { y: [productB] });

      const vm$ = buildCatalogVm(
        filters$,
        filters => filters.query === 'A' ? requestA$ : requestB$,
      );

      expectObservable(vm$).toBe('-l----m-r----|', {
        l: { kind: 'loading', filters: A },
        m: { kind: 'loading', filters: B },
        r: { kind: 'ready', filters: B, products: [productB] },
      });

      expectSubscriptions(requestA$.subscriptions).toBe('-^----!');
      expectSubscriptions(requestB$.subscriptions).toBe('------^--!');
    });
  });
});
```

Kết quả quan trọng không chỉ là mảng sản phẩm cuối. Test còn chứng minh:

- Mỗi ý định A/B tạo `loading` theo bộ lọc tương ứng.
- Inner A bị unsubscribe ở frame 6, trước khi giá trị A xuất hiện.
- Chỉ `ready(B)` được phát ở frame 8; VM không tự ghép data của A với filter B.
- Outer filter hoàn thành ở frame 13, sau khi inner B đã hoàn tất.

Đây là kiểm chứng **subscription phía client**. Không kết luận rằng request A chắc chắn dừng mọi phần xử lý ở máy chủ.

### 13.3. Kiểm thử hủy HTTP khi bộ lọc thay đổi

Khi muốn xác nhận `HttpClient` tích hợp đúng, dùng `provideHttpClientTesting()`:

```ts
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject } from 'rxjs';

describe('Catalog VM HTTP integration', () => {
  it('ngừng theo dõi request A khi query chuyển sang B', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });

    const http = TestBed.inject(HttpClient);
    const backend = TestBed.inject(HttpTestingController);
    const filters$ = new Subject<CatalogFilters>();
    const seen: CatalogVm[] = [];

    const subscription = buildCatalogVm(
      filters$,
      filters => http.get<readonly Product[]>('/api/products', {
        params: { q: filters.query, category: filters.category },
      }),
    ).subscribe(value => seen.push(value));

    filters$.next({ query: 'A', category: 'all' });
    const requestA = backend.expectOne(
      req => req.url === '/api/products' && req.params.get('q') === 'A',
    );

    filters$.next({ query: 'B', category: 'all' });
    expect(requestA.cancelled).toBeTrue();

    const requestB = backend.expectOne(
      req => req.url === '/api/products' && req.params.get('q') === 'B',
    );
    requestB.flush([
      { id: 'P-B', name: 'Sản phẩm B', price: 50_000 },
    ]);

    expect(seen.map(value => value.kind)).toEqual([
      'loading', 'loading', 'ready',
    ]);
    expect(seen[2]).toEqual({
      kind: 'ready',
      filters: { query: 'B', category: 'all' },
      products: [{ id: 'P-B', name: 'Sản phẩm B', price: 50_000 }],
    });

    subscription.unsubscribe();
    backend.verify({ ignoreCancelled: true });
  });
});
```

Kiểm thử trên xác minh request A đã **bị hủy ở tầng HTTP testing client** và VM chỉ nhận dữ liệu B. Trong môi trường thật, server có thể đã xử lý A; đây không phải bài kiểm thử rollback.

### 13.4. Trường hợp lỗi cần thử

Với request A trả lỗi và người dùng sau đó đổi B, kỳ vọng chuỗi phát:

```text
loading(A) -> failed(A) -> loading(B) -> ready(B) / empty(B)
```

Nếu `catchError` nằm sai vị trí ở ngoài `switchMap`, chuỗi có thể bị thay bằng một Observable kết thúc sau `failed(A)`, không còn phản ứng với B. Test nên kiểm tra cả **việc phục hồi sau lỗi** lẫn ngữ nghĩa thông báo.

## 14. Các lỗi triển khai thường gặp

### Lỗi 1: Ghép `products$`, `isLoading$` và `error$` không có nguồn sự thật thống nhất

Nếu ba luồng được cập nhật trong những callback khác nhau, `combineLatest` có thể tạo tổ hợp trung gian mâu thuẫn. Nên mô hình hóa một **request state** có kiểu, rồi kết hợp với dữ liệu khác theo quy tắc rõ. Đối với luồng yêu cầu ở bài này, `switchMap` phát một union VM là cách đơn giản để đảm bảo nhất quán.

### Lỗi 2: Dùng `startWith([])` trên HTTP rồi hiển thị “Không có sản phẩm”

Danh sách rỗng chỉ là kết quả hợp lệ sau khi API trả `[]`. Trước response, hãy dùng `loading`. Không tạo dữ liệu giả để ép `combineLatest` phát.

### Lỗi 3: Đặt `catchError` ngoài `switchMap`

Một request lỗi có thể làm toàn chuỗi phản ứng với bộ lọc kết thúc. Hãy bắt lỗi **trong mỗi request** khi mục tiêu là cho người dùng thử truy vấn khác.

### Lỗi 4: Đặt `debounceTime` rồi tuyên bố HTTP cũ bị hủy ngay khi gõ

Khi bộ lọc mới chưa đi qua debounce, `switchMap` chưa nhận tín hiệu chuyển nhánh. Cần phân biệt **thời điểm ý định thay đổi**, **thời điểm request mới bắt đầu**, và **thời điểm request cũ bị unsubscribe**.

### Lỗi 5: Gọi `toSignal()` nhiều lần với cùng VM Observable

Mỗi lần gọi có thể tạo một subscription riêng và một HTTP request mới nếu nguồn lạnh. Tạo một Signal VM ở component rồi tái sử dụng trong template và `computed`.

### Lỗi 6: Bỏ vòng đời subscriber và nguồn chia sẻ

`async` pipe, `toSignal` hoặc `takeUntilDestroyed` quản lý subscription consumer theo vòng đời Angular. Nhưng cache trong service, Subject lâu sống và `shareReplay(refCount: false)` có thể có vòng đời khác; cần xác định quyền sở hữu và teardown riêng.

### Lỗi 7: Dùng `finalize` để đưa VM sang `ready` hoặc `failed`

`finalize` cũng chạy khi hủy subscription. Không có bằng chứng API đã trả thành công hay thất bại chỉ từ việc callback finalize chạy.

### Lỗi 8: VM báo kết quả B nhưng vẫn giữ danh sách A như dữ liệu hiện hành

Nếu cố ý giữ dữ liệu cũ, hãy dùng `refreshing` cùng `previousFilters` để giao diện ghi nhãn rõ. Nếu không, reset phần trình bày về `loading(B)` và chờ kết quả B thật.

### Lỗi 9: Lưu tất cả dữ liệu lâu dài chỉ trong ViewModel

Một VM cho một màn hình không phải hệ thống lưu trữ lịch sử hoặc nguồn sự thật toàn ứng dụng. Khi cần phân trang, cache theo tài khoản, chia sẻ kết quả hoặc cập nhật nhiều component, chọn service/store phù hợp và vẫn cung cấp VM nhỏ gọn cho template.

## 15. Bài tập thực hành: trang tìm kiếm có danh mục và nút thử lại

**Bối cảnh:** Một màn hình Angular hiển thị sản phẩm theo từ khóa và loại sản phẩm. Người dùng có thể nhập từ khóa, chọn `'all'`/`'books'`/`'tech'`, bấm “Thử lại” khi tải lỗi và rời trang khi request còn đang chạy.

**Yêu cầu:**

1. Định nghĩa `CatalogFilters`, `Product` và `CatalogVm` với ít nhất các nhánh `loading`, `ready`, `empty`, `failed`.
2. Tạo hai `FormControl` có giá trị khởi tạo **thật** và kết hợp chúng bằng `combineLatest`. Chỉ dùng `startWith` trên những nguồn thực sự có giá trị ban đầu được xác định.
3. Với mỗi bộ lọc, phát `loading` trước khi gọi GET; sau response, phát `ready` hoặc `empty` theo số phần tử; sau lỗi, phát `failed`.
4. Đổi từ khóa A sang B khi request A đang chờ. Kiểm tra request A bị unsubscribe và không có `ready(A)` xuất hiện sau `loading(B)`.
5. Thêm nút “Thử lại” để gọi lại GET **cùng bộ lọc** dù `distinctUntilChanged` đã loại bộ lọc trùng. Mô hình hóa một reload trigger/version riêng.
6. Hiển thị VM bằng `async` pipe hoặc `toSignal()`; giải thích cách teardown khi component bị hủy và vì sao không nên subscribe thủ công ở nhiều chỗ.
7. Giả lập API trả `[]`, HTTP `503` và response trả về sai thứ tự. Đảm bảo ba tình huống được thể hiện đúng ngữ nghĩa.
8. Nếu muốn giữ danh sách cũ khi refresh, thêm `refreshing` và trường gắn bộ lọc gốc; không giả vờ sản phẩm cũ là kết quả của bộ lọc mới.
9. Viết unit test mapper và marble/HTTP test xác nhận cả thứ tự phát lẫn việc hủy request.

**Tự đối chiếu:**

- Khi bộ lọc có giá trị thực ban đầu, `combineLatest` có thể phát bộ lọc ngay; nhưng dữ liệu HTTP **chưa sẵn sàng** vẫn phải được đánh dấu `loading`.
- `switchMap` giúp kết quả của GET cũ không ghi đè trạng thái mới; `catchError` nội bộ giữ luồng bộ lọc hoạt động sau một lần lỗi.
- `ready([])` hoặc `empty` là thành công rỗng, khác `failed`.
- `toSignal` hoặc `async` pipe quản lý subscription ở màn hình, còn cache/service có thể có vòng đời riêng.
- Một VM tốt là **hợp đồng render có thể kiểm thử**, không chỉ là object gom mọi biến UI vào cùng một chỗ.

## 16. Checklist thiết kế và kết luận

Trước khi đưa một ViewModel stream vào Angular, hãy kiểm tra:

1. **Nguồn dữ liệu:** biết rõ đâu là giá trị đồng bộ thực (FormControl, Signal), đâu là dữ liệu phải chờ API.
2. **Kiểu VM:** `loading/ready/empty/failed` loại trừ nhau hoặc có quy tắc chuyển trạng thái rõ, không có giá trị giả làm dữ liệu thành công.
3. **Ngữ cảnh kết quả:** mỗi dữ liệu gắn với đúng bộ lọc hoặc request ID đã tạo ra nó.
4. **Điều phối yêu cầu:** `switchMap` phù hợp cho GET chỉ cần kết quả mới nhất; không dùng bừa cho lệnh ghi có tác dụng phụ.
5. **Phục hồi lỗi:** `catchError` ở ranh giới inner request để một lần lỗi không làm chết luồng UI; retry có chính sách riêng.
6. **Khởi tạo:** `startWith` phát giá trị thật hoặc trạng thái tải có ý nghĩa, không phát dữ liệu giả.
7. **Owner subscription:** dùng `async` pipe hoặc một `toSignal` duy nhất cho màn hình; xác định vòng đời nguồn/service/cache dùng chung.
8. **Trải nghiệm:** phân biệt thành công rỗng, lỗi, đang tải, tải lại có dữ liệu cũ và dữ liệu chưa đủ từ các nguồn độc lập.
9. **Kiểm thử:** test hàm thuần, thứ tự loading/result, hủy request cũ, lỗi rồi tiếp tục, destroy component và số subscription khi chia sẻ.

**Nguyên tắc cốt lõi:** ViewModel stream chuyển nhiều luồng và trạng thái màn hình thành **một hợp đồng dữ liệu nhất quán, đúng thời điểm, đúng ngữ nghĩa và có vòng đời rõ ràng**. Khi Angular template chỉ render từ hợp đồng đó, việc kiểm soát trạng thái, tìm lỗi và mở rộng chức năng trở nên dễ dự đoán hơn.
