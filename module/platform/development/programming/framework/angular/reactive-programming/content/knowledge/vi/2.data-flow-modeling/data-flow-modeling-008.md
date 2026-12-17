# Xác định quan hệ phụ thuộc giữa dữ liệu đồng bộ và bất đồng bộ

## 1. Vì sao phải vẽ quan hệ phụ thuộc trước khi viết code?

Trong Angular, một màn hình thường hiển thị kết quả của nhiều dữ liệu có tốc độ thay đổi khác nhau:

- Người dùng gõ từ khóa hoặc đổi cách sắp xếp: giá trị có ngay trong bộ nhớ.
- Danh sách sản phẩm nhận từ API: cần thời gian chờ, có thể lỗi hoặc trả về sau một yêu cầu mới hơn.
- Số kết quả, thứ tự hiển thị, nút có được phép nhấn: thường được **suy ra** từ những dữ liệu đã có.
- Thông tin chi tiết của một sản phẩm: chỉ cần tải khi sản phẩm đó được chọn.

Nếu xử lý mỗi sự kiện bằng một tập lệnh cập nhật riêng, mã rất dễ gọi HTTP thừa, lưu thông tin trùng lặp hoặc hiển thị dữ liệu không thuộc về lựa chọn mới nhất. Cách giải quyết là **mô hình hóa luồng dữ liệu thành một đồ thị phụ thuộc** trước khi quyết định triển khai với Angular Signals, RxJS hay NgRx.

Một cạnh `A → B` có nghĩa: **B sử dụng giá trị của A; khi A thay đổi theo một cách có liên quan, B cần được tính lại hoặc đánh giá lại**. Cạnh đó chưa nói B chạy ngay hay phải đợi, có cần HTTP hay không, và dữ liệu cũ còn hợp lệ hay không. Những thuộc tính này cần được mô tả thêm.

Sau bài học, bạn có thể:

1. Phân loại dữ liệu nguồn, dữ liệu suy ra, trạng thái của yêu cầu bất đồng bộ và tác dụng phụ.
2. Vẽ được đồ thị từ thao tác người dùng qua API đến thông tin hiển thị, kể cả khi một nút phụ thuộc vào nhiều nguồn.
3. Xác định khi nào thay đổi chỉ cần tính toán đồng bộ và khi nào phải phát sinh một yêu cầu bất đồng bộ mới.
4. Chọn `computed()`, `switchMap`, `combineLatest`, `forkJoin`, hoặc selector/effect của NgRx theo **quan hệ phụ thuộc thực tế**.
5. Thiết kế quy tắc hủy yêu cầu cũ, phản hồi đến sai thứ tự và kiểm thử các chuyển đổi trạng thái.

> **Lưu ý về thuật ngữ:** “Đồng bộ” mô tả một phép tính có kết quả ngay từ dữ liệu đang có; “bất đồng bộ” mô tả một kết quả phải chờ hoặc đến theo thời gian. `Observable` là cơ chế biểu diễn luồng, **không đồng nghĩa mọi Observable đều bất đồng bộ**: chẳng hạn `of(1, 2)` có thể phát đồng bộ, còn `HttpClient.get()` trả về Observable mà phản hồi đến bất đồng bộ. Signal có thể giữ cả giá trị được cập nhật từ một nguồn bất đồng bộ.

## 2. Bài toán xuyên suốt: danh mục sản phẩm có tìm kiếm và sắp xếp

Xét một trang danh mục có các chức năng:

- Người dùng nhập `query` để tìm sản phẩm trên máy chủ.
- Người dùng đổi `sort` giữa tên và giá; ứng dụng sắp xếp **các kết quả đã tải** ngay trên client.
- Giao diện hiển thị trạng thái đang tải, kết quả, danh sách rỗng hoặc lỗi.
- Người dùng chọn một sản phẩm qua `selectedId` để xem chi tiết từ endpoint khác.
- Khi đổi từ khóa hoặc sản phẩm đã chọn, phản hồi từ yêu cầu cũ không được làm sai nội dung màn hình.

Ta phân loại những nút dữ liệu trước khi viết Angular component:

| Nút dữ liệu | Loại | Phụ thuộc vào | Khi nào đổi? |
| --- | --- | --- | --- |
| `query` | Trạng thái nguồn đồng bộ | Thao tác nhập liệu | Người dùng đổi từ khóa. |
| `sort` | Trạng thái nguồn đồng bộ | Thao tác chọn cách sắp xếp | Người dùng đổi tùy chọn. |
| `searchState` | Trạng thái bất đồng bộ | `query` và phản hồi tìm kiếm | Bắt đầu, thành công hoặc lỗi của truy vấn hiện hành. |
| `visibleProducts` | Giá trị suy ra đồng bộ | Dữ liệu thành công trong `searchState` và `sort` | Có kết quả mới hoặc đổi `sort`. |
| `resultCount` | Giá trị suy ra đồng bộ | `visibleProducts` | Danh sách hiển thị thay đổi. |
| `selectedId` | Trạng thái nguồn đồng bộ | Thao tác chọn sản phẩm | Người dùng chọn hoặc bỏ chọn. |
| `detailState` | Trạng thái bất đồng bộ | `selectedId` và phản hồi lấy chi tiết | Bắt đầu, thành công hoặc lỗi khi tải chi tiết. |
| Nội dung template | Giá trị hiển thị | Các trạng thái và giá trị suy ra ở trên | Khi nút mà template đọc thay đổi. |

Ở đây, **nguồn** là dữ liệu cần có một nơi sở hữu và cập nhật có chủ đích. **Suy ra** là dữ liệu có thể tính lại một cách xác định từ nguồn hiện tại. **Tác dụng phụ** là việc đi ra ngoài phép tính thuần túy, ví dụ gửi HTTP, ghi storage hoặc điều hướng.

Nếu đã có danh sách `visibleProducts`, biểu thức `resultCount = visibleProducts.length` đủ để tạo số lượng. Lưu thêm một biến đếm và tự tăng giảm nó trong từng sự kiện sẽ tạo ra một nguồn sự thật thứ hai, dễ mất đồng bộ.

### Đồ thị phụ thuộc

```mermaid
flowchart LR
    Q["query: Signal"] --> S["Luồng tìm kiếm: RxJS"]
    S --> H["HTTP /api/products"]
    H --> R["searchState"]
    R --> V["visibleProducts: computed"]
    O["sort: Signal"] --> V
    V --> C["Danh sách và số lượng"]
    R --> X["Loading / lỗi / rỗng"]
    ID["selectedId: Signal"] --> D["HTTP chi tiết"]
    D --> DS["detailState"]
    DS --> T["Vùng chi tiết"]
```

Không phải mọi cạnh đều có cùng giá:

- `sort → visibleProducts` là **phụ thuộc tính toán đồng bộ**. Nếu kết quả API không đổi, đổi `sort` không nên gọi lại HTTP.
- `query → tìm kiếm → searchState` là **phụ thuộc bất đồng bộ**. Một thay đổi có thể sinh yêu cầu mới; phản hồi cần được gắn với từ khóa tương ứng.
- `searchState + sort → visibleProducts` là **phụ thuộc nhiều đầu vào**: kết quả chỉ có ý nghĩa khi dữ liệu đã tải thành công; thứ tự phụ thuộc vào lựa chọn người dùng.
- `selectedId → detailState` là **phụ thuộc bất đồng bộ có điều kiện**: không có `selectedId` thì không có yêu cầu chi tiết.

Đồ thị cho phép trả lời một câu hỏi rất thực tế: **đổi một đầu vào thì chính xác những phần nào phải cập nhật?** Ví dụ, đổi `sort` chỉ ảnh hưởng nhánh danh sách; nó không cần làm lại tìm kiếm hay tải chi tiết nếu API và nghiệp vụ không yêu cầu.

## 3. Đọc đúng một cạnh phụ thuộc: giá trị, điều kiện, thời gian

Khi thấy một cạnh `A → B`, hãy ghi rõ bốn yếu tố:

1. **Đầu vào:** B đọc toàn bộ A hay chỉ một phần của A? Ví dụ, lọc dùng `query.trim()` chứ không dùng khoảng trắng thừa.
2. **Điều kiện hợp lệ:** B có dùng được A ở trạng thái `loading`, `error` hoặc `success` rỗng không?
3. **Chính sách thời gian:** B cập nhật ngay, đợi nhiều nguồn, chờ người dùng ngừng gõ, hay chỉ nhận kết quả của yêu cầu mới nhất?
4. **Vòng đời:** Khi đầu vào đổi hoặc component bị hủy, yêu cầu và subscription nào cần dừng?

Một bảng chuyển đổi giúp làm rõ các quyết định này:

| Sự kiện | Nút thay đổi trước | Nút thay đổi tiếp theo | Có HTTP mới? |
| --- | --- | --- | --- |
| Gõ từ khóa mới | `query` | `searchState = loading`, sau đó `success/error` | Có, sau khoảng chờ nhập liệu. |
| Đổi cách sắp xếp | `sort` | `visibleProducts`, `resultCount` | Không, nếu chỉ sắp xếp tập đã tải. |
| API trả về 5 sản phẩm | `searchState = success` | `visibleProducts` và số lượng | Không phát sinh thêm vì sự kiện này. |
| API trả về `[]` | `searchState = success` với dữ liệu rỗng | Hiển thị “Không tìm thấy” | Không. |
| API gặp lỗi | `searchState = error` | Hiển thị lỗi, cho phép thử lại | Không tự coi lỗi là danh sách rỗng. |
| Chọn sản phẩm khác | `selectedId` | `detailState = loading` rồi `success/error` | Có, cho sản phẩm mới. |

Phân biệt **“không có kết quả”** và **“chưa biết kết quả”**. Một mảng rỗng ở nhánh `success` thể hiện máy chủ đã trả lời rằng không có sản phẩm phù hợp. Khi `loading`, không thể suy ra có 0 sản phẩm chỉ vì chưa có dữ liệu. Nếu giao diện giữ dữ liệu cũ trong lúc tải lại (*stale while revalidate*), cần biểu diễn rõ dữ liệu đang hiển thị thuộc truy vấn nào.

### Trạng thái bất đồng bộ nên là một tập trường hợp rõ ràng

```ts
interface Product {
  id: string;
  name: string;
  price: number;
}

type SearchState =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; data: readonly Product[] }
  | { kind: 'error'; query: string; message: string };
```

Kiểu `SearchState` không cho phép có đồng thời “đang tải” và “đã lỗi” bằng hai cờ tùy ý. Nó cũng **gắn phản hồi với `query`** để dễ quan sát tính đúng đắn: danh sách của “bàn phím” không được lặng lẽ xuất hiện như kết quả của “chuột”. Đây là hợp đồng dữ liệu có thể kiểm thử được.

## 4. Signals cho nhánh đồng bộ, RxJS cho nhánh bất đồng bộ

Trong Angular, `signal()` giữ trạng thái nguồn đồng bộ; `computed()` tạo dữ liệu suy ra và tự ghi nhận những Signal được đọc trong lần tính. `toObservable()` và `toSignal()` giúp kết nối đồ thị Signals với các luồng RxJS khi cần xử lý HTTP.

Đoạn mã sau là một component độc lập minh họa đúng đồ thị ở phần tìm kiếm/sắp xếp. Giả định endpoint `GET /api/products?q=...` trả về `Product[]` đã lọc theo từ khóa và ứng dụng đã cấu hình `provideHttpClient()`. Ví dụ dùng Angular có cú pháp control flow `@if`/`@for`.

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';

interface Product {
  id: string;
  name: string;
  price: number;
}

type SortOrder = 'name' | 'price';

type SearchState =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; data: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

type SearchView =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; products: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Từ khóa</label>
    <input
      id="query"
      type="search"
      [value]="query()"
      (input)="onQueryInput($event)"
    />

    <label for="sort">Sắp xếp</label>
    <select id="sort" [value]="sort()" (change)="onSortChange($event)">
      <option value="name">Theo tên</option>
      <option value="price">Giá tăng dần</option>
    </select>

    @if (view(); as state) {
      @if (state.kind === 'loading') {
        <p role="status">Đang tìm "{{ state.query }}"...</p>
      } @else if (state.kind === 'error') {
        <p role="alert">{{ state.message }}</p>
      } @else {
        <p>{{ state.products.length }} kết quả cho "{{ state.query }}"</p>
        <ul>
          @for (item of state.products; track item.id) {
            <li>{{ item.name }} — {{ item.price }} đ</li>
          } @empty {
            <li>Không tìm thấy sản phẩm.</li>
          }
        </ul>
      }
    }
  `,
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  // Hai trạng thái nguồn đồng bộ.
  readonly query = signal('');
  readonly sort = signal<SortOrder>('name');

  // Chỉ phát HTTP cho truy vấn đang còn hiệu lực.
  readonly searchState = toSignal(
    toObservable(this.query).pipe(
      map(value => value.trim()),
      distinctUntilChanged(),
      switchMap(query =>
        timer(300).pipe(
          switchMap(() =>
            this.http.get<readonly Product[]>('/api/products', {
              params: { q: query },
            }),
          ),
          map((data): SearchState => ({
            kind: 'success',
            query,
            data,
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              message: 'Không tải được sản phẩm. Hãy thử lại.',
            }),
          ),
          startWith({ kind: 'loading', query } as SearchState),
        ),
      ),
    ),
    { initialValue: { kind: 'loading', query: '' } as SearchState },
  );

  // View là kết quả đồng bộ của response hiện tại và sort.
  readonly view = computed<SearchView>(() => {
    const state = this.searchState();

    if (state.kind !== 'success') {
      return state;
    }

    const order = this.sort();
    const products = [...state.data].sort((a, b) =>
      order === 'price'
        ? a.price - b.price
        : a.name.localeCompare(b.name, 'vi'),
    );

    return { kind: 'success', query: state.query, products };
  });

  onQueryInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  onSortChange(event: Event): void {
    const next = (event.target as HTMLSelectElement).value;
    if (next === 'name' || next === 'price') {
      this.sort.set(next);
    }
  }
}
```

### Phân tích đường đi của dữ liệu

1. Khi người dùng gõ, handler chỉ gọi `query.set(...)`. Nó không sửa danh sách hay can thiệp vào DOM bằng tay.
2. `toObservable(this.query)` chuyển giá trị Signal thành một luồng. `map(trim)` chuẩn hóa đầu vào; `distinctUntilChanged()` không tạo truy vấn mới nếu chuỗi đã chuẩn hóa không đổi.
3. `switchMap(query => ...)` định nghĩa **quy tắc lấy kết quả mới nhất**: mỗi khi đầu vào phát truy vấn mới, nó hủy đăng ký chuỗi tìm kiếm trước đó. `timer(300)` nằm bên trong nhánh bị hủy nên có thể loại truy vấn cũ ngay khi người dùng đổi từ khóa, kể cả nếu đang đợi 300 ms.
4. `startWith({ kind: 'loading', query })` phát trạng thái tải ngay cho truy vấn được chấp nhận. Thành công phát `success`; `catchError()` nằm trong từng nhánh HTTP để biến lỗi thành `error` mà không chấm dứt toàn bộ luồng nhập liệu.
5. `toSignal(...)` cung cấp trạng thái hiện tại cho template và mặc định dọn subscription theo vòng đời injection context của component.
6. `view = computed(...)` chỉ tính danh sách đã sắp xếp từ **kết quả hiện hành** và `sort`. Đổi `sort` không đi ngược lên nhánh HTTP.

`computed()` theo dõi các Signal thực sự được đọc trong lần chạy. Trong ví dụ, khi `searchState` đang `loading` hoặc `error`, `view` trả về sớm và chưa đọc `sort()`. Khi trạng thái chuyển thành `success`, nó đọc `sort()` và từ đó theo dõi phụ thuộc này. Đó là **phụ thuộc động có điều kiện**, không phải lỗi; khi nhận `success` mới, `view` vẫn tính theo cách sắp xếp hiện tại.

Chỉ số “3 kết quả” được lấy trực tiếp từ `state.products.length` trong nhánh `success`. Không cần `resultCount.set(...)` ở mọi điểm gọi HTTP. Thao tác `[...state.data].sort(...)` tạo mảng mới để tránh sửa trực tiếp dữ liệu nguồn.

**Giới hạn cần nhớ:** `toObservable()` phát theo quá trình ổn định Signal và có thể gộp nhiều lần `set()` đồng bộ thành lần phát cuối. Điều này thường phù hợp với tìm kiếm nhưng nếu nghiệp vụ phải xử lý **mọi sự kiện thô** theo đúng số lần phát sinh (ví dụ ghi lịch sử mọi phím), hãy mô hình hóa từ nguồn sự kiện thích hợp thay vì giả định mỗi lần `signal.set()` luôn tạo một emission.

## 5. Phân biệt phụ thuộc nối tiếp, độc lập và kết hợp

Không phải mọi dữ liệu bất đồng bộ đều phụ thuộc lẫn nhau. Trước khi chọn toán tử, cần xác định **yêu cầu nào thực sự cần đầu ra của yêu cầu nào**.

### 5.1. Phụ thuộc nối tiếp: yêu cầu B cần dữ liệu từ A

Ví dụ, chỉ khi người dùng chọn `selectedId` mới biết cần tải chi tiết sản phẩm nào:

```text
selectedId = "P02"
       |
       v
GET /api/products/P02
       |
       v
detailState(P02) -> khung thông tin chi tiết
```

Trong ngữ cảnh một component đã có `selectedId = signal<string | null>(null)` và `http = inject(HttpClient)`, ý tưởng luồng là:

```ts
// ProductDetail là kiểu phản hồi của API chi tiết.
const detail$ = toObservable(selectedId).pipe(
  switchMap(id =>
    id === null
      ? of(null)
      : http.get<ProductDetail>(
          '/api/products/' + encodeURIComponent(id),
        ),
  ),
);
```

Đoạn rút gọn này minh họa mối quan hệ `selectedId → detail$`; khi triển khai đầy đủ cần thêm `loading/success/error` và xử lý lỗi ở nhánh bên trong như ví dụ tìm kiếm. Nếu chọn `P02` rồi lập tức chọn `P03`, `switchMap` hủy đăng ký yêu cầu chi tiết `P02`; giao diện không nhận kết quả cũ rồi nhầm là chi tiết `P03`.

Với **hai HTTP thực sự phụ thuộc nối tiếp**, chẳng hạn tải đơn hàng rồi dùng `customerId` trong phản hồi để tải khách hàng, trình tự là:

```ts
const orderWithCustomer$ = http.get<Order>('/api/orders/42').pipe(
  switchMap(order =>
    http.get<Customer>(
      '/api/customers/' + encodeURIComponent(order.customerId),
    ).pipe(
      map(customer => ({ order, customer })),
    ),
  ),
);
```

Ở đây yêu cầu khách hàng không thể bắt đầu trước khi biết `order.customerId`. `Order` và `Customer` là các interface ứng với API thực tế. Khi áp dụng vào luồng route hoặc bộ lọc có thể phát nhiều lần, cần đặt chuỗi trên dưới `switchMap` của luồng nguồn và xử lý hủy/lỗi phù hợp.

### 5.2. Phụ thuộc độc lập: có thể tải song song

Giả sử màn hình cần cả danh mục nhóm hàng và thông tin cấu hình giới hạn giao dịch. Hai endpoint không cần dữ liệu của nhau. Nếu đều là HTTP hoàn thành sau một phản hồi, có thể dùng:

```ts
const pageSetup$ = forkJoin({
  categories: http.get<Category[]>('/api/categories'),
  limits: http.get<Limits>('/api/limits'),
});
```

`forkJoin` đợi **tất cả nguồn hoàn thành** rồi phát một kết quả chứa giá trị cuối cùng của mỗi nguồn. Nó hợp lý khi chỉ cần một bộ dữ liệu nhất quán để khởi tạo màn hình. Nếu một HTTP lỗi và chưa được xử lý riêng, cả phép kết hợp báo lỗi. Nếu một nguồn không bao giờ hoàn thành, `forkJoin` cũng không phát kết quả như mong đợi.

Không nên tạo một chuỗi `GET categories → GET limits` nếu chúng độc lập: làm như vậy tăng thời gian chờ và tạo phụ thuộc giả.

### 5.3. Phụ thuộc vào **giá trị mới nhất của nhiều nguồn**

Giả sử tổng tiền hiển thị phụ thuộc vào danh sách sản phẩm từ máy chủ và tỷ giá được cập nhật liên tục:

```text
products$ ----+
              +--> combineLatest --> tổng tiền theo tỷ giá mới nhất
rate$ --------+
```

`combineLatest([products$, rate$])` phát sau khi **mỗi nguồn đã phát ít nhất một giá trị**, rồi phát lại khi một trong các nguồn phát tiếp. Cách này phù hợp cho phép tính cần trạng thái mới nhất của nhiều nguồn có thể thay đổi theo thời gian. Nếu một nguồn chưa phát, kết quả kết hợp chưa có; có thể cần `startWith` cho giá trị khởi tạo có ý nghĩa, **không tự bịa mặc định** như tỷ giá bằng 0 chỉ để ép luồng chạy.

### So sánh nhanh các quan hệ và toán tử

| Quan hệ nghiệp vụ | Cơ chế thường dùng | Quy tắc phát/hủy |
| --- | --- | --- |
| Giá trị suy ra đồng bộ từ các Signal | `computed()` | Tính lại khi phụ thuộc được đọc thay đổi; không tạo HTTP. |
| Một đầu vào mới thay thế tác vụ cũ | `switchMap` | Hủy đăng ký tác vụ cũ, theo tác vụ mới nhất. |
| Nhiều HTTP độc lập, chỉ cần một bộ kết quả cuối | `forkJoin` | Đợi các nguồn hoàn thành. |
| Nhiều nguồn cập nhật liên tục, cần kết quả từ giá trị mới nhất | `combineLatest` | Sau khi mọi nguồn có giá trị, phát lại khi nguồn bất kỳ đổi. |
| Một sự kiện là nhịp chính, cần đọc trạng thái phụ tại thời điểm đó | `withLatestFrom` | Chỉ phát khi luồng chính phát và nguồn phụ đã có giá trị. |
| Mọi tác vụ phải chạy theo thứ tự | `concatMap` | Xếp hàng và xử lý lần lượt. |
| Mọi tác vụ độc lập đều có thể xử lý đồng thời | `mergeMap` | Có thể phát kết quả theo thứ tự hoàn thành khác nhau. |
| Đang xử lý một tác vụ thì bỏ qua kích hoạt trùng | `exhaustMap` | Bỏ qua đầu vào mới cho đến khi tác vụ hiện tại hoàn thành. |

Chọn toán tử từ ý nghĩa dữ liệu trước. Ví dụ, `switchMap` phù hợp với **tìm kiếm đọc dữ liệu** mà chỉ quan tâm kết quả mới nhất, nhưng với thao tác ghi đơn hàng, hủy đăng ký ở client **không đồng nghĩa** máy chủ đã hủy việc ghi. Nghiệp vụ ghi có thể cần xếp hàng, giới hạn gửi trùng hoặc khóa định danh yêu cầu để đảm bảo không nhân đôi thao tác.

## 6. Phụ thuộc bất đồng bộ còn có chiều thời gian

Một hệ thống đúng không chỉ nhận được dữ liệu đúng loại mà còn phải nhận **đúng dữ liệu cho đầu vào hiện hành**.

Ví dụ người dùng đổi từ khóa khi yêu cầu trước đã chạy:

```text
T = 0 ms     query = "bàn"   -> loading("bàn")
T = 300 ms                   -> bắt đầu HTTP A
T = 350 ms   query = "chuột" -> hủy subscription A; loading("chuột")
T = 650 ms                   -> bắt đầu HTTP B
T = 720 ms                   -> B trả về: success("chuột")
T = 900 ms                   -> A có thể kết thúc ở máy chủ,
                               nhưng không được ghi đè kết quả B
```

Ví dụ thời gian dùng `timer(300)` như component ở phần 4. Thời điểm thực tế phụ thuộc lịch phát của luồng và độ trễ mạng; điều cần kiểm tra là **quan hệ thứ tự**, không phải số mili giây tuyệt đối.

`switchMap` chặn việc Observable cũ tiếp tục đẩy kết quả tới subscriber của chuỗi hiện hành sau khi bị hủy đăng ký. `HttpClient` thường cũng ngừng yêu cầu ở phía client khi unsubscribed. Tuy vậy, máy chủ có thể đã bắt đầu xử lý và vẫn tiếp tục chạy. Với các thao tác có tác dụng phụ trên máy chủ, cần thêm hợp đồng API và cơ chế nghiệp vụ phù hợp.

Trong thực tế có hai chính sách hiển thị hợp lý, nhưng phải chọn rõ:

1. **Xóa dữ liệu cũ khi tải lại:** chuyển sang `loading(query mới)`, ẩn danh sách cũ; thành công mới hiển thị danh sách. Component ví dụ đang dùng chính sách này.
2. **Giữ dữ liệu cũ có chú thích:** trong lúc tải lại, tiếp tục hiển thị kết quả trước nhưng đánh dấu “đang cập nhật” và lưu cả `requestedQuery` lẫn `dataQuery`. Không được ghi nhãn “kết quả cho query mới” lên dữ liệu của query cũ.

Một trạng thái đầy đủ cho chính sách thứ hai có thể có các trường:

```ts
type RefreshingState<T> = {
  kind: 'refreshing';
  requestedQuery: string;
  previousQuery: string;
  previousData: T;
};
```

Từ đây, giao diện biết rõ nội dung nào là mới, nội dung nào đang được giữ tạm; không phải dựa vào một biến cờ mơ hồ.

### Khi nào đổi một đầu vào cũng phải gọi lại API?

Trong ví dụ chính, `sort` là phép tính đồng bộ vì **API trả toàn bộ tập kết quả cần sắp xếp**. Nếu API phân trang và máy chủ chịu trách nhiệm sắp xếp toàn bộ dữ liệu, thứ tự phải đi vào tham số truy vấn:

```text
query -----+
sort ------+--> GET /api/products?q=...&sort=...&page=...
page ------+
```

Khi đó `sort` không còn chỉ là phụ thuộc của `computed()`; nó là **một phần định danh yêu cầu bất đồng bộ**. Nếu chỉ sắp xếp 20 bản ghi đã tải trong một trang, bạn không thể kết luận đó là thứ tự giá của toàn bộ hàng nghìn sản phẩm trên máy chủ.

Đây là lý do cần mô hình hóa dựa trên **hợp đồng dữ liệu của API và yêu cầu nghiệp vụ**, không dựa trên tên trường hoặc thói quen dùng toán tử.

## 7. Ranh giới trách nhiệm giữa Signals, RxJS và NgRx

Các công cụ cùng hiện thực một đồ thị nhưng giải quyết những mối quan tâm khác nhau:

| Công cụ | Phần của đồ thị phù hợp | Ví dụ trong bài |
| --- | --- | --- |
| Angular `signal()` | Giá trị hiện tại, có thể được cập nhật có chủ đích | `query`, `sort`, `selectedId`. |
| Angular `computed()` | Phép biến đổi đồng bộ, khai báo phụ thuộc | Sắp xếp sản phẩm, tính số kết quả, xác định khả năng nhấn nút. |
| RxJS Observable/toán tử | Chuỗi giá trị qua thời gian, kết nối nguồn bất đồng bộ, điều phối thứ tự và hủy | `query → HTTP → searchState`; lấy chi tiết khi chọn sản phẩm. |
| `toObservable()` / `toSignal()` | Điểm nối giữa trạng thái Signal và chuỗi RxJS | Đưa từ khóa vào luồng tìm kiếm rồi đưa kết quả về template. |
| NgRx action/reducer/selector/effect | Tổ chức trạng thái dùng chung, quy tắc chuyển đổi và tác dụng phụ cho ứng dụng lớn | Kết quả tìm kiếm dùng qua nhiều màn hình, truy vết thao tác và bộ lọc. |

### Nếu dùng NgRx thì đồ thị có thay đổi không?

Quan hệ dữ liệu về bản chất **không đổi**. NgRx đưa trách nhiệm cập nhật vào những nơi rõ ràng:

```mermaid
flowchart LR
    UI["Người dùng"] --> A["queryChanged action"]
    A --> RE["Reducer: lưu query/loading"]
    RE --> ST["Store"]
    A --> EF["Effect: switchMap HTTP"]
    EF --> OK["searchSucceeded / searchFailed"]
    OK --> RE
    ST --> SE["Selector: kết quả + sort"]
    SE --> V["Template"]
    UI --> SO["sortChanged action"]
    SO --> RE
```

Trong luồng này:

- **Action** nói điều gì đã xảy ra, chẳng hạn đổi từ khóa hoặc nhận phản hồi.
- **Reducer** chuyển trạng thái một cách thuần túy; không gọi HTTP.
- **Effect** điều phối tác dụng phụ, xử lý kết quả mới/cũ bằng RxJS, phát action thành công hoặc thất bại.
- **Selector** khai báo dữ liệu mà giao diện cần; sắp xếp hoặc tính số lượng có thể nằm ở selector nếu được dùng chung.

Nếu effect nhận nhiều `queryChanged`, vẫn phải chọn đúng chiến lược xử lý các yêu cầu đang chạy và đảm bảo action kết quả gắn với truy vấn phù hợp. NgRx không tự động làm biến mất các vấn đề thời gian chỉ vì dữ liệu được đưa vào Store.

Với trạng thái chỉ phục vụ một component, Signals kết hợp RxJS thường gọn hơn. NgRx có giá trị khi nhiều nơi cùng đọc/ghi trạng thái, nhiều chuyển đổi phụ thuộc lẫn nhau, cần truy vết sự kiện hoặc chuẩn hóa quy trình cập nhật trên nhiều màn hình.

## 8. Các sai lầm thường gặp khi nối dữ liệu đồng bộ và bất đồng bộ

### Sai lầm 1: Lưu dữ liệu suy ra thành trạng thái độc lập

Nếu lưu đồng thời `products`, `visibleProducts` và `resultCount` rồi sửa cả ba trong mỗi sự kiện, việc thiếu một cập nhật sẽ khiến giao diện mâu thuẫn. Giữ `products` và `sort` làm nguồn; suy ra danh sách và số lượng bằng `computed()` hoặc selector.

### Sai lầm 2: Dùng `effect()` để lan truyền dữ liệu có thể tính trực tiếp

Ví dụ, `effect(() => resultCount.set(visibleProducts().length))` tạo thêm bước đồng bộ và có thể tạo vòng cập nhật. Nếu giá trị là hàm thuần của các Signal khác, dùng `computed()`. Chỉ dùng effect cho tác dụng phụ thực sự và hiểu rõ vòng đời.

### Sai lầm 3: Gọi HTTP lồng `subscribe()` cho từng lần nhập

```ts
// Minh họa cách tổ chức dễ sinh lỗi.
queryChanges$.subscribe(query => {
  http.get<Product[]>('/api/products', { params: { q: query } })
    .subscribe(products => {
      // Phản hồi của truy vấn cũ có thể đến sau.
      console.log(products);
    });
});
```

Đoạn trên không tự có chính sách ưu tiên yêu cầu mới, cũng không quản lý rõ vòng đời subscription ngoài và trong. Thường nên diễn đạt quan hệ bằng `pipe()` với toán tử như `switchMap`, rồi tiêu thụ qua `toSignal()` hoặc `async` pipe. Khi buộc phải `subscribe()` để thực hiện tác dụng phụ, có thể dùng `takeUntilDestroyed()` để quản lý vòng đời component; **chỉ dọn subscription vẫn chưa thay thế được chính sách xử lý kết quả đến trễ**.

### Sai lầm 4: Nối mọi Observable bằng cùng một toán tử

`forkJoin` không phù hợp nếu cần mỗi lần tỷ giá cập nhật đều tính lại tổng tiền từ một luồng không hoàn thành. Ngược lại, `combineLatest` có thể phát nhiều lần không mong đợi khi bạn chỉ muốn bộ dữ liệu khởi tạo một lần. Hãy đọc yêu cầu phát và hoàn thành của từng nguồn rồi chọn toán tử.

### Sai lầm 5: Không mô hình hóa lỗi và trạng thái chưa có dữ liệu

Phản hồi API lỗi là một kết quả của quá trình bất đồng bộ, **không phải** mảng rỗng. Việc dùng `catchError(() => of([]))` mà không lưu thông tin lỗi có thể khiến giao diện hiển thị “Không tìm thấy” dù máy chủ đang hỏng. Trường hợp nào có thể chấp nhận fallback cần được nghiệp vụ quyết định rõ.

## 9. Cách kiểm thử một đồ thị phụ thuộc

Thay vì chỉ kiểm tra một ảnh chụp màn hình cuối, hãy kiểm tra **những cạnh quan trọng và các chuyển đổi theo thời gian**.

| Ca kiểm thử | Dữ liệu / thao tác | Kỳ vọng |
| --- | --- | --- |
| Chỉ đổi sắp xếp | API đã trả sản phẩm giá 900.000 đ và 300.000 đ; đổi `sort = price` | Danh sách đổi sang 300.000 đ trước 900.000 đ; không có HTTP mới. |
| Kết quả thành công rỗng | API trả `[]` cho từ khóa hiện hành | `success` với danh sách rỗng; hiện “Không tìm thấy”, không hiện lỗi. |
| Lỗi tải | HTTP trả lỗi | `error` có thông báo; nhập từ khóa tiếp theo vẫn khởi động lần tìm kiếm mới. |
| Yêu cầu cũ đến trễ | A đã bắt đầu; đổi từ khóa thành B; thử cho A phản hồi sau khi B phát kết quả | Màn hình chỉ được hiển thị kết quả của B. |
| Đổi sort trong lúc tải | B đang `loading`; đổi `sort` nhiều lần; B thành công | Danh sách áp dụng giá trị `sort` cuối cùng, không gọi lại API vì đổi sort. |
| Đổi lựa chọn chi tiết | Chọn `P01`, sau đó `P02` trước khi P01 trả về | Chi tiết P01 không được thay thế chi tiết P02. |
| Hủy component | Có yêu cầu đang chạy khi chuyển trang | Subscription theo vòng đời component được giải phóng; không cập nhật component đã hủy. |
| Hai nguồn kết hợp | Một luồng dữ liệu chưa phát giá trị; luồng kia đã phát | `combineLatest` chưa phát kết quả cho đến khi cả hai có giá trị đầu tiên. |

Với tính toán đồng bộ, có thể kiểm thử thay `query` hoặc `sort` rồi đọc lại `computed()` và đối chiếu danh sách. Với luồng bất đồng bộ, dùng HTTP mock để kiểm soát khi nào yêu cầu hoàn thành hoặc dùng `TestScheduler` của RxJS để mô phỏng thứ tự emission và unsubscribe.

Đặc biệt, khi kiểm thử hủy yêu cầu cũ, đừng chỉ chạy ca A hoàn thành trước B. Phải kiểm tra cả thứ tự **A khởi động trước nhưng B trở thành truy vấn hiện hành khi A chưa xong**. Đó là trường hợp làm lộ lỗi thiết kế luồng.

## 10. Bài tập thực hành: tự dựng đồ thị trước khi code

**Đề bài.** Xây dựng trang sản phẩm có `query`, `sort` và `selectedId`. Máy chủ hỗ trợ tìm kiếm theo từ khóa và endpoint chi tiết theo mã sản phẩm. Khi chỉ sắp xếp các kết quả đã tải, phép sắp xếp thực hiện trên client.

**Các việc cần làm:**

1. Vẽ đồ thị có đủ các nút `query`, `sort`, `searchState`, `visibleProducts`, `resultCount`, `selectedId`, `detailState` và template. Trên mỗi cạnh, ghi rõ phụ thuộc đồng bộ hay bất đồng bộ.
2. Dùng một union có các trường hợp `loading`, `success` và `error` để biểu diễn tìm kiếm. Phân biệt `success([])` với lỗi.
3. Sử dụng `signal()` cho đầu vào, `computed()` cho việc sắp xếp và số lượng, RxJS cho tìm kiếm. Đảm bảo phản hồi cũ không ghi đè truy vấn mới.
4. Đổi `sort` giữa lúc API đang tải; xác nhận kết quả cuối áp dụng thứ tự mới mà không làm phát sinh một HTTP tìm kiếm khác.
5. Thêm luồng chi tiết theo `selectedId`. Khi xóa lựa chọn, giao diện cần thể hiện trạng thái “chưa chọn”, không tiếp tục cho rằng chi tiết cũ thuộc lựa chọn mới.
6. Mô tả cách chuyển đồ thị này sang NgRx nếu nhiều màn hình cùng dùng bộ lọc và danh mục.

**Tự đối chiếu sau khi làm:** Với mỗi đầu vào thay đổi, hãy lần theo mọi cạnh đi ra và hỏi: (a) nút nào phải tính lại; (b) nút nào phải chờ; (c) yêu cầu cũ nào mất hiệu lực; (d) template nào đổi; (e) dữ liệu nào vẫn giữ nguyên. Nếu không trả lời được một trong các câu hỏi này, đồ thị còn thiếu hợp đồng phụ thuộc.

## 11. Ghi nhớ

- **Quan hệ phụ thuộc là nền tảng**: mô tả ai đọc dữ liệu của ai trước khi chọn Signal, Observable hoặc Store.
- **Phép tính đồng bộ nên là giá trị suy ra**: giữ ít nguồn sự thật, dùng `computed()`/selector để tránh cập nhật thủ công nhiều nơi.
- **Một phụ thuộc bất đồng bộ phải có chính sách thời gian**: bắt đầu, chờ, thành công, rỗng, lỗi, hủy đăng ký và bảo vệ khỏi kết quả cũ.
- **Chọn cách kết hợp đúng quan hệ**: `switchMap` cho đầu vào mới thay thế yêu cầu cũ; `forkJoin` cho nhóm nguồn hoàn thành độc lập; `combineLatest` cho dữ liệu cập nhật liên tục và phụ thuộc vào các giá trị mới nhất.
- **Hợp đồng API có thể thay đổi đồ thị**: sắp xếp toàn bộ danh mục ở máy chủ khác với sắp xếp các bản ghi đã tải tại client.
- **Kiểm thử cạnh và thứ tự sự kiện**: cùng dữ liệu đầu vào nhưng thứ tự phản hồi khác nhau vẫn phải giữ được những bất biến của giao diện.
