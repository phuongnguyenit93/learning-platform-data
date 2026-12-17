# Mô hình hóa giao diện như kết quả của trạng thái và luồng dữ liệu

## 1. Tư duy cốt lõi: giao diện là kết quả, trạng thái là đầu vào

Trong lập trình giao diện theo kiểu mệnh lệnh, mỗi sự kiện thường kéo theo nhiều thao tác riêng lẻ: đọc ô tìm kiếm, lọc danh sách, thay nội dung HTML, cập nhật số lượng kết quả rồi bật hoặc tắt thông báo. Khi dữ liệu đến từ máy chủ và người dùng thao tác liên tục, các đoạn mã cập nhật này dễ bị phân tán; một thay đổi trạng thái có thể khiến các vùng trên màn hình không còn nhất quán.

**Tư duy phản ứng (reactive thinking)** bắt đầu từ câu hỏi khác: *Với trạng thái hiện tại, giao diện phải trông như thế nào?* Ứng dụng khai báo quan hệ giữa dữ liệu và phần hiển thị; cơ chế phản ứng sẽ tính lại những phần phụ thuộc khi dữ liệu thay đổi.

Có thể hình dung bằng hai công thức khái niệm:

```text
UI(t)       = render(State(t))
State(t+1) = transition(State(t), Event(t))
```

- `State(t)` là ảnh chụp trạng thái hợp lệ tại thời điểm `t`.
- `Event(t)` là sự kiện có ý nghĩa đối với ứng dụng, chẳng hạn đổi từ khóa, chọn sản phẩm hoặc nhận phản hồi API.
- `transition` xác định trạng thái kế tiếp. Với một sự kiện và trạng thái đã biết, quy tắc chuyển đổi cần rõ ràng và có thể kiểm thử.
- `render` mô tả nội dung cần hiển thị từ trạng thái đó. Trong Angular, template đọc Signals, Observable thông qua `async` pipe hoặc giá trị đã chuyển đổi để cập nhật phần giao diện phụ thuộc.

Hai công thức là **mô hình tư duy**, không phải yêu cầu mỗi dự án phải tự viết hàm `render` hoặc `transition`. Angular, RxJS và NgRx cung cấp những cơ chế khác nhau để hiện thực các quan hệ này.

Sau bài học, bạn cần có thể:

1. Xác định đâu là trạng thái nguồn, đâu là dữ liệu có thể suy ra, đâu là sự kiện và tác dụng phụ.
2. Vẽ được đường đi từ thao tác người dùng đến dữ liệu và giao diện.
3. Dùng Angular Signals cho quan hệ đồng bộ, RxJS cho chuỗi sự kiện và yêu cầu bất đồng bộ; nhận biết khi nào cần tổ chức trạng thái chung bằng NgRx.
4. Mô tả và kiểm thử các chuyển đổi `loading`, `success`, `empty`, `error`, cũng như tình huống phản hồi HTTP về không đúng thứ tự.

## 2. Ví dụ xuyên suốt: trang tìm kiếm sản phẩm

Giả sử có trang danh mục sản phẩm với các thao tác sau:

- Người dùng nhập từ khóa `bàn phím` vào ô tìm kiếm.
- Ứng dụng gửi yêu cầu lấy sản phẩm phù hợp từ API.
- Người dùng đổi cách sắp xếp theo tên hoặc giá.
- Giao diện hiển thị danh sách, số kết quả, sản phẩm được chọn và trạng thái tải dữ liệu.
- Nếu người dùng sửa từ khóa rất nhanh, phản hồi của truy vấn cũ không được làm ghi đè kết quả của truy vấn mới.

Đầu tiên cần **mô hình hóa thông tin**, chưa cần quyết định dùng thư viện nào.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Trạng thái nguồn trong giao diện | `query = 'bàn phím'`, `sort = 'price'`, `selectedId = 'P02'` | Dữ liệu do tương tác người dùng quyết định. |
| Trạng thái từ bên ngoài | Danh sách API trả về, tình trạng tải và lỗi | Kết quả của tác vụ bất đồng bộ. |
| Giá trị suy ra | Danh sách đã sắp xếp, số kết quả, thông báo danh sách rỗng | Tính được từ các trạng thái nguồn, thường không cần lưu độc lập. |
| Sự kiện | `QueryChanged`, `SortChanged`, `SearchSucceeded`, `SearchFailed` | Diễn tả **điều vừa xảy ra**. |
| Tác dụng phụ (side effect) | Gọi HTTP, điều hướng, ghi log | Tương tác với hệ thống bên ngoài phép tính trạng thái thuần túy. |

Ví dụ, nếu `items` là danh sách kết quả thì `resultCount = items.length` là giá trị suy ra. Lưu cả `items` và một biến `resultCount` rồi cập nhật thủ công hai biến tạo thêm khả năng lệch nhau. Tương tự, khi trạng thái tải đã được biểu diễn bằng một kiểu rõ ràng, không nên duy trì ba cờ độc lập `isLoading`, `hasError`, `isEmpty` nếu chúng có thể tạo ra tổ hợp vô lý.

### Biểu diễn trạng thái bất đồng bộ bằng các trường hợp hợp lệ

Trong TypeScript, một *discriminated union* giúp khai báo các trạng thái có thể xảy ra:

```ts
interface Product {
  id: string;
  name: string;
  price: number;
}

type RemoteState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'success'; data: T }
  | { kind: 'error'; message: string };

interface CatalogState {
  query: string;
  sort: 'name' | 'price';
  selectedId: string | null;
  products: RemoteState<readonly Product[]>;
}
```

Khi `products.kind === 'loading'`, ứng dụng không phải đoán `data` có hợp lệ hay không. Khi `kind === 'success'`, `data` chắc chắn tồn tại về mặt kiểu dữ liệu. `success` với mảng rỗng (`data: []`) là **tìm kiếm thành công nhưng không có kết quả**, khác với `error` hoặc `loading`.

Không phải mọi ứng dụng đều cần `idle`: nếu trang luôn tải ngay khi mở, trạng thái khởi đầu có thể là `loading`. Điều quan trọng là mỗi trạng thái được đặt tên theo ý nghĩa nghiệp vụ và giao diện xử lý được từng trường hợp.

## 3. Từ sự kiện đến một đồ thị phụ thuộc

Thay vì hỏi “sự kiện click phải sửa những phần tử DOM nào?”, hãy vẽ **dữ liệu nào ảnh hưởng tới dữ liệu nào**:

```mermaid
flowchart LR
    A["Người dùng nhập hoặc chọn"] --> B["query, sort, selectedId"]
    B --> C["Tính giá trị suy ra"]
    B --> D["Luồng truy vấn RxJS"]
    D --> E["HTTP API"]
    E --> F["Trạng thái kết quả"]
    F --> C
    C --> G["Angular template"]
```

Đồ thị cho thấy hai con đường khác nhau:

**Đường đồng bộ:** đổi `sort` → tính lại thứ tự từ danh sách hiện có → template hiển thị thứ tự mới. Không cần gọi HTTP nếu dữ liệu đã được tải đầy đủ và API không quyết định việc sắp xếp.

**Đường bất đồng bộ:** đổi `query` → xử lý chuỗi thay đổi từ khóa → gọi API → nhận thành công hoặc lỗi → cập nhật trạng thái kết quả → template hiển thị nội dung tương ứng.

Một chuyển đổi trạng thái nên được mô tả trước khi viết code:

| Tình huống | Trạng thái/thao tác kế tiếp | Kết quả giao diện |
| --- | --- | --- |
| Trang vừa mở | Khởi tạo truy vấn; bắt đầu lấy dữ liệu | Hiển thị `loading`. |
| Người dùng sửa từ khóa | Cập nhật `query`; phát truy vấn mới theo chính sách tìm kiếm | Hiển thị từ khóa mới, chờ kết quả phù hợp. |
| API trả về danh sách | Chấp nhận kết quả của truy vấn còn hiệu lực; lưu `success` | Hiện sản phẩm và số lượng. |
| API trả về `[]` | Lưu `success` với mảng rỗng | Hiện “Không tìm thấy sản phẩm”. |
| API thất bại | Lưu `error` và thông điệp | Hiện lỗi, có thể kèm nút thử lại. |
| Người dùng đổi sắp xếp | Cập nhật `sort` | Danh sách được tính lại; không phát sinh tải dữ liệu nếu không cần. |
| Người dùng chọn sản phẩm | Cập nhật `selectedId` | Dòng được chọn thay đổi. |

Cần thống nhất quy tắc cho kết quả đến trễ: một phản hồi thuộc về từ khóa cũ **không được thay thế** kết quả của từ khóa mới. Quy tắc này thuộc thiết kế luồng dữ liệu, không nên phụ thuộc vào tốc độ mạng may rủi.

## 4. Signals: mô tả quan hệ trạng thái đồng bộ trong Angular

Angular **Signal** giữ một giá trị hiện tại và cho phép nơi sử dụng theo dõi thay đổi của nó. `signal()` phù hợp với trạng thái nguồn; `computed()` phù hợp với giá trị suy ra từ một hoặc nhiều Signal.

Ví dụ sau cố ý dùng dữ liệu cục bộ để tập trung vào quan hệ giữa *từ khóa + cách sắp xếp → danh sách hiển thị*:

```ts
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  signal,
} from '@angular/core';

interface Product {
  id: string;
  name: string;
  price: number;
}

type SortOrder = 'name' | 'price';

@Component({
  selector: 'app-local-product-list',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="keyword">Tìm sản phẩm</label>
    <input
      id="keyword"
      type="search"
      [value]="query()"
      (input)="onQueryInput($event)"
    />

    <label for="sort">Sắp xếp</label>
    <select id="sort" [value]="sort()" (change)="onSortChange($event)">
      <option value="name">Theo tên</option>
      <option value="price">Theo giá tăng dần</option>
    </select>

    <p>{{ resultCount() }} sản phẩm</p>
    <ul>
      @for (product of visibleProducts(); track product.id) {
        <li>{{ product.name }} — {{ product.price }} đ</li>
      } @empty {
        <li>Không có sản phẩm phù hợp.</li>
      }
    </ul>
  `,
})
export class LocalProductListComponent {
  readonly query = signal('');
  readonly sort = signal<SortOrder>('name');
  readonly products = signal<readonly Product[]>([
    { id: 'P01', name: 'Bàn phím cơ', price: 990_000 },
    { id: 'P02', name: 'Chuột không dây', price: 450_000 },
    { id: 'P03', name: 'Bàn phím văn phòng', price: 350_000 },
  ]);

  readonly visibleProducts = computed(() => {
    const keyword = this.query().trim().toLocaleLowerCase('vi');
    const order = this.sort();

    const matched = this.products().filter(product =>
      product.name.toLocaleLowerCase('vi').includes(keyword),
    );

    return [...matched].sort((a, b) =>
      order === 'name'
        ? a.name.localeCompare(b.name, 'vi')
        : a.price - b.price,
    );
  });

  readonly resultCount = computed(() => this.visibleProducts().length);

  onQueryInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }

  onSortChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    if (value === 'name' || value === 'price') {
      this.sort.set(value);
    }
  }
}
```

Đọc ví dụ theo luồng dữ liệu:

1. `(input)` chỉ cập nhật **nguồn** `query`, còn `(change)` chỉ cập nhật **nguồn** `sort`.
2. `visibleProducts` đọc `query`, `sort` và `products`, nên trở nên cần tính lại khi một trong các phụ thuộc thay đổi. `computed()` ghi nhớ kết quả giữa những lần thay đổi phụ thuộc.
3. `resultCount` phụ thuộc vào `visibleProducts`; không cần biến đếm hoặc lệnh cập nhật riêng.
4. Template đọc các Signal bằng cú pháp `query()`, `visibleProducts()` và `resultCount()`. Với `OnPush`, Angular theo dõi Signal được đọc trong template và đánh dấu phần hiển thị liên quan để cập nhật.

Điểm đáng chú ý là phép sắp xếp tạo một mảng mới bằng `[...matched]` trước khi gọi `sort()`. Tránh sửa trực tiếp dữ liệu đang được Signal quản lý; khi cần thay cả danh sách, dùng `products.set(newProducts)` hoặc `products.update(old => [...old, item])` để phát thay đổi qua API của Signal.

**Không dùng `effect()` chỉ để sao chép giá trị có thể suy ra** (ví dụ: đặt `resultCount` mỗi khi `visibleProducts` đổi). `computed()` biểu diễn phụ thuộc rõ ràng hơn. `effect()` phù hợp hơn với các tác dụng phụ thực sự cần phản ứng theo Signal, chẳng hạn đồng bộ với một API ngoài cơ chế template; khi dùng, cần chú ý vòng lặp cập nhật và vòng đời.

## 5. RxJS: mô hình hóa chuỗi sự kiện và kết quả bất đồng bộ

Một Signal biểu diễn **giá trị hiện tại**. Một RxJS `Observable` biểu diễn **chuỗi giá trị phát ra theo thời gian**, có thể hoàn thành hoặc báo lỗi. Ví dụ mỗi lần đổi từ khóa tạo một sự kiện mới; thao tác gọi HTTP có thời gian chờ và có thể bị hủy đăng ký.

Thử tưởng tượng người dùng gõ liên tiếp:

```text
Thời điểm       0 ms        100 ms        220 ms
Từ khóa         "b"          "bà"          "bàn"
Yêu cầu HTTP    A -----------?             
                             B ----------?
                                           C ------> kết quả mới nhất
```

Nếu tự gọi `subscribe()` cho A, B, C trong mỗi sự kiện nhập liệu mà không điều phối, có thể xảy ra thứ tự hoàn thành `C → B → A`. Khi đó phản hồi A về cuối cùng lại ghi đè kết quả của C, dù ô tìm kiếm đang chứa `bàn`.

Với truy vấn tìm kiếm mà **chỉ giá trị mới nhất còn quan trọng**, `switchMap` là một lựa chọn phù hợp: mỗi khi luồng đầu vào phát giá trị mới, nó hủy đăng ký Observable bên trong trước đó và chuyển sang Observable mới.

### Ví dụ: kết hợp Signal, RxJS và HttpClient

Ví dụ sau giả định endpoint minh họa `GET /api/products?q=...` trả về `Product[]`. Ứng dụng phải cấu hình `HttpClient`, chẳng hạn qua `provideHttpClient()` trong `app.config.ts`. Đây là ví dụ cho **tìm kiếm từ máy chủ**; API thực tế có thể cần phân trang, xác thực hoặc định dạng phản hồi khác.

```ts
import {
  ChangeDetectionStrategy,
  Component,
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

type SearchState =
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; products: readonly Product[] }
  | { kind: 'error'; query: string; message: string };

@Component({
  selector: 'app-remote-product-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="remote-query">Tìm sản phẩm</label>
    <input
      id="remote-query"
      type="search"
      [value]="query()"
      (input)="onQueryInput($event)"
    />

    @if (searchState(); as state) {
      @if (state.kind === 'loading') {
        <p role="status">Đang tìm kiếm...</p>
      } @else if (state.kind === 'error') {
        <p role="alert">{{ state.message }}</p>
      } @else {
        <p>{{ state.products.length }} kết quả cho "{{ state.query }}"</p>
        <ul>
          @for (product of state.products; track product.id) {
            <li>{{ product.name }} — {{ product.price }} đ</li>
          } @empty {
            <li>Không tìm thấy sản phẩm phù hợp.</li>
          }
        </ul>
      }
    }
  `,
})
export class RemoteProductSearchComponent {
  private readonly http = inject(HttpClient);
  readonly query = signal('');

  private readonly query$ = toObservable(this.query).pipe(
    map(value => value.trim()),
    distinctUntilChanged(),
  );

  readonly searchState = toSignal(
    this.query$.pipe(
      switchMap(query =>
        timer(300).pipe(
          switchMap(() =>
            this.http.get<readonly Product[]>('/api/products', {
              params: { q: query },
            }),
          ),
          map((products): SearchState => ({
            kind: 'success',
            query,
            products,
          })),
          catchError(() =>
            of<SearchState>({
              kind: 'error',
              query,
              message: 'Không thể tải sản phẩm. Vui lòng thử lại.',
            }),
          ),
          startWith({ kind: 'loading', query } as SearchState),
        ),
      ),
    ),
    { initialValue: { kind: 'loading', query: '' } as SearchState },
  );

  onQueryInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
```

Điểm cần hiểu trong pipeline:

- `toObservable(this.query)` đưa những thay đổi của Signal sang luồng Observable; `trim()` và `distinctUntilChanged()` loại những truy vấn tương đương sau khi bỏ khoảng trắng ở đầu/cuối.
- `switchMap(query => ...)` là **biên quyết định yêu cầu nào còn hiệu lực**. Giá trị truy vấn mới làm hủy đăng ký chuỗi tìm kiếm cũ.
- `timer(300)` đặt khoảng chờ 300 ms trước khi gọi API. Đặt thời gian chờ **bên trong** `switchMap` khiến truy vấn mới có thể hủy chuỗi cũ ngay khi nó phát ra, bao gồm cả giai đoạn chờ hoặc đang HTTP. Cách đặt này tránh tiếp tục hiển thị kết quả cũ trong lúc chờ debounce của truy vấn mới.
- `startWith({ kind: 'loading', query })` phát trạng thái tải cho mỗi truy vấn đang có hiệu lực. Thành công chuyển thành `success`; lỗi được `catchError()` chuyển thành `error`, để luồng tìm kiếm vẫn hoạt động cho lần nhập tiếp theo.
- `toSignal(...)` chuyển Observable thành Signal dùng trong template và quản lý việc hủy đăng ký khi component bị hủy trong ngữ cảnh Angular thông thường. Nhờ vậy template dùng `searchState()` mà không cần một lời gọi `subscribe()` thủ công.

**Giới hạn của việc hủy:** `switchMap` đảm bảo luồng cũ không tiếp tục phát kết quả vào subscriber hiện tại sau khi bị hủy đăng ký. Với `HttpClient`, hủy đăng ký thường cũng hủy yêu cầu phía client; điều đó không có nghĩa máy chủ chắc chắn dừng toàn bộ công việc đã nhận. Không nên dùng cơ chế này để giả định một thao tác ghi dữ liệu trên máy chủ đã được hoàn tác.

Trong ví dụ, endpoint trả về dữ liệu đã được lọc theo từ khóa. Nếu API trả về toàn bộ dữ liệu một lần, có thể giữ kết quả từ API trong Signal rồi sử dụng `computed()` để lọc/sắp xếp cục bộ như phần trước. Cách thiết kế phụ thuộc vào khối lượng dữ liệu và hợp đồng API; quan trọng nhất là **một nhiệm vụ có một nơi chịu trách nhiệm quyết định kết quả**.

### Chọn toán tử theo ý nghĩa nghiệp vụ

| Toán tử RxJS | Khi có sự kiện đầu vào mới | Ví dụ phù hợp |
| --- | --- | --- |
| `switchMap` | Chuyển sang việc mới nhất, hủy đăng ký việc trước | Tìm kiếm, gợi ý từ khóa, tải chi tiết theo mục đang chọn. |
| `concatMap` | Xếp hàng, thực hiện lần lượt | Lưu các thao tác cần đúng thứ tự. |
| `mergeMap` | Cho các tác vụ chạy đồng thời | Lấy dữ liệu độc lập mà mọi kết quả đều cần thiết. |
| `exhaustMap` | Bỏ qua sự kiện mới khi tác vụ hiện tại chưa xong | Chống gửi trùng khi đang xử lý một lần nhấn nút. |

Không có toán tử “đúng cho mọi HTTP”. Với tìm kiếm đọc dữ liệu, `switchMap` thường hợp lý. Với ghi dữ liệu quan trọng (tạo đơn hàng, thanh toán), việc đơn thuần hủy đăng ký không bảo đảm hủy được tác dụng phụ phía máy chủ; cần chọn chiến lược dựa trên yêu cầu nghiệp vụ và cơ chế chống trùng/idempotency của API.

## 6. NgRx: khi nhiều thành phần cần cùng một nguồn trạng thái

Khi ứng dụng mở rộng, nhiều màn hình có thể cùng dùng bộ lọc, giỏ hàng, thông tin người dùng hoặc dữ liệu từ API. Một số vấn đề khi đó không còn thuộc riêng một component: ai có quyền cập nhật trạng thái, thay đổi này bắt nguồn từ sự kiện nào, khi nào phải tải lại, và cách truy vết chuỗi thay đổi ra sao?

Với **NgRx Store**, một cách tổ chức phổ biến là:

```mermaid
flowchart LR
    A["Component"] -->|"dispatch action"| B["Actions"]
    B --> C["Reducer"]
    C --> D["Store: state mới"]
    D -->|"selector"| A
    B --> E["Effect"]
    E --> F["HTTP / dịch vụ ngoài"]
    F --> E
    E -->|"success / failure action"| B
```

- **Action** gọi tên sự kiện như `searchQueryChanged`, `searchSucceeded`, `searchFailed`.
- **Reducer** là phép biến đổi thuần túy từ trạng thái cũ và action sang trạng thái mới; không gọi HTTP hoặc trực tiếp sửa DOM.
- **Selector** lấy hoặc suy ra dữ liệu mà component cần hiển thị, ví dụ danh sách hiển thị và tổng số lượng.
- **Effect** phản ứng với action để làm công việc bất đồng bộ rồi phát action kết quả; các toán tử RxJS quyết định cách phối hợp yêu cầu.

Chẳng hạn, khi API thành công với 5 sản phẩm, reducer có thể lưu `products: { kind: 'success', data: [...] }`. Selector suy ra `resultCount = 5`, các component đọc cùng nguồn dữ liệu và hiển thị nhất quán. Nếu tác vụ thất bại, effect phát `searchFailed`, reducer chuyển sang `error`, và tất cả vùng giao diện phụ thuộc được cập nhật.

**Không cần NgRx cho mọi form hoặc danh sách.** Trạng thái chỉ dùng trong một component thường đơn giản hơn với Signals. Observable/Service có thể đủ cho dữ liệu chia sẻ mức vừa. NgRx hữu ích khi ứng dụng có nhiều tác nhân cùng thay đổi dữ liệu, quy tắc chuyển đổi phức tạp, nhu cầu truy vết hoặc trạng thái chung tồn tại qua nhiều màn hình. Dù dùng công cụ nào, nguyên tắc vẫn giống nhau: sự kiện đi vào, trạng thái thay đổi có kiểm soát, phần hiển thị được suy ra từ trạng thái.

## 7. Chuyển đổi trạng thái phải giữ được những bất biến nào?

Một *bất biến* là điều luôn đúng với mọi trạng thái được cho là hợp lệ. Viết rõ bất biến giúp phát hiện thiết kế có lỗi trước khi giao diện thể hiện lỗi đó.

### Bất biến về dữ liệu

- Số kết quả được lấy từ danh sách đang hiển thị; không được là một biến đếm tự cập nhật lệch với danh sách.
- `success` với danh sách rỗng hiển thị trạng thái không có kết quả, không bị coi là lỗi mạng.
- Danh sách dùng để sắp xếp không bị sửa trực tiếp ngoài cơ chế cập nhật trạng thái.
- Nếu chọn sản phẩm theo `id`, cần có quy tắc khi sản phẩm đó không còn nằm trong kết quả: giữ lựa chọn, xóa lựa chọn hoặc hiển thị rõ rằng lựa chọn nằm ngoài bộ lọc. Quy tắc phải nhất quán.

### Bất biến về thời gian

- Kết quả tìm kiếm chỉ được nhận nếu còn thuộc về truy vấn hợp lệ theo chính sách tìm kiếm hiện tại.
- `loading` phải tương ứng với công việc đang thực hiện; không thể dựa vào cờ cũ sau khi thành công hoặc thất bại.
- Component bị hủy không tiếp tục cập nhật giao diện từ một subscription còn sống ngoài ý muốn.

Một nguồn lỗi điển hình là viết các lời gọi HTTP lồng nhau:

```ts
// Minh họa cách làm dễ gặp vấn đề, không khuyến khích.
function searchEveryTime(queryChanges$: Observable<string>, http: HttpClient) {
  queryChanges$.subscribe(query => {
    http.get<Product[]>('/api/products', { params: { q: query } })
      .subscribe(products => {
        // Kết quả của truy vấn cũ có thể đến sau truy vấn mới.
        console.log(products);
      });
  });
}
```

Ví dụ này tạo subscription mới cho mỗi truy vấn, không nêu cách hủy vòng ngoài và không kiểm soát thứ tự phản hồi. Thường nên mô tả toàn bộ chuỗi bằng `pipe()` và toán tử phù hợp, sau đó để `async` pipe, `toSignal()` hoặc `takeUntilDestroyed()` quản lý vòng đời ở ranh giới component. `takeUntilDestroyed()` đặc biệt hữu ích khi thực sự phải gọi `subscribe()` để thực hiện tác dụng phụ; nó không tự giải quyết thứ tự phản hồi cũ và mới, nên vẫn cần chọn đúng toán tử.

## 8. Kiểm thử hành vi, không chỉ kiểm thử một ảnh chụp giao diện

Khi quan hệ giữa sự kiện, trạng thái và phần hiển thị được khai báo rõ, có thể kiểm thử từng lớp:

| Điều cần kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Lọc và sắp xếp đồng bộ | Có 3 sản phẩm; nhập `bàn phím`; chọn sắp theo giá | Còn 2 sản phẩm; giá 350.000 đ đứng trước 990.000 đ. |
| Trạng thái rỗng | API trả về `[]` | Hiển thị “Không tìm thấy”, không hiển thị lỗi. |
| Trạng thái thất bại | API trả lỗi cho truy vấn hiện tại | `kind` là `error`; người dùng vẫn có thể nhập truy vấn tiếp. |
| Phản hồi sai thứ tự | Yêu cầu A đang chờ; phát truy vấn B; sau đó A hoàn thành | Kết quả A không được ghi đè trạng thái của B. |
| Thay đổi sắp xếp | Đã có danh sách trong bộ nhớ; đổi `sort` | Thứ tự đổi theo quy tắc; không phát sinh HTTP ngoài dự kiến. |
| Vòng đời component | Hủy component khi đang có yêu cầu/subscription | Không còn cập nhật vào component đã bị hủy. |

Với logic đồng bộ, có thể kiểm thử hàm thuần hoặc `computed()` bằng cách thay Signal nguồn rồi đọc lại kết quả. Với luồng bất đồng bộ, sử dụng HTTP mock và điều khiển thứ tự phản hồi, hoặc `TestScheduler` của RxJS để kiểm tra luồng theo thời gian ảo. Tình huống A hoàn thành **sau** B là bài kiểm tra quan trọng vì mạng thực tế không bảo đảm thứ tự hoàn thành.

Khi kiểm thử `switchMap`, cần kiểm tra rằng việc hủy đăng ký có xảy ra tại thời điểm luồng đầu vào phát truy vấn mới, và kết quả cũ không thể cập nhật trạng thái hiện tại. Không nên chỉ thử trường hợp mọi yêu cầu đều hoàn thành theo đúng thứ tự người dùng nhập.

## 9. Bài tập ứng dụng

Xây dựng một màn hình tìm kiếm danh mục đơn giản. Có thể bắt đầu bằng dữ liệu mảng trong bộ nhớ rồi thay bằng API giả lập có độ trễ khác nhau.

**Yêu cầu chức năng:**

1. Từ khóa và cách sắp xếp là trạng thái nguồn; danh sách hiển thị và số lượng là giá trị suy ra, không lưu đếm thủ công.
2. Template hiển thị rõ các trường hợp `loading`, `success` có dữ liệu, `success` rỗng và `error`.
3. Khi nhập hai từ khóa liên tiếp A rồi B, không để phản hồi đến trễ của A ghi đè kết quả của B.
4. Khi component bị hủy, các đăng ký còn hoạt động phải được dọn đúng vòng đời.
5. Viết hoặc mô tả kịch bản kiểm thử cho lọc/sắp xếp, lỗi API và phản hồi sai thứ tự.

**Gợi ý thiết kế:** dùng `signal()` cho `query` và `sort`; `computed()` cho dữ liệu đã sắp xếp; dùng `toObservable()`, `switchMap()` và `toSignal()` cho tìm kiếm máy chủ. Khi chuyển sang trạng thái chung giữa nhiều màn hình, thử mô tả cùng luồng bằng action, reducer, selector và effect của NgRx.

**Tự đối chiếu:** nếu muốn thêm nhãn “Có 3 sản phẩm” hoặc màn hình “Không tìm thấy”, bạn có cần thêm một nơi cập nhật thủ công không? Nếu có, xem lại liệu thông tin đó đã suy ra được từ một nguồn trạng thái hay chưa. Nếu người dùng gõ nhanh và API phản hồi sai thứ tự, hãy xác định chính xác toán tử hoặc cơ chế nào bảo đảm kết quả được hiển thị vẫn thuộc về truy vấn hiện hành.

## 10. Những nguyên tắc cần ghi nhớ

1. **Trạng thái chứa sự thật tối thiểu.** Những gì suy ra được từ trạng thái nên dùng `computed()` hoặc selector, tránh lưu trùng rồi đồng bộ thủ công.
2. **Sự kiện mô tả điều xảy ra; chuyển đổi trạng thái xác định điều sẽ thay đổi.** Giao diện được cập nhật vì dữ liệu phụ thuộc thay đổi, không vì có mã đi sửa từng phần tử HTML.
3. **Thời gian là một phần của mô hình.** Với tìm kiếm bất đồng bộ, phải xử lý lỗi, trạng thái tải, việc hủy đăng ký và kết quả đến không đúng thứ tự.
4. **Chọn công cụ theo phạm vi.** Signals giúp tổ chức trạng thái và giá trị suy ra đồng bộ; RxJS điều phối các luồng sự kiện và bất đồng bộ; NgRx hệ thống hóa trạng thái dùng chung và chuyển đổi phức tạp.
5. **Kiểm thử các chuyển đổi.** Một giao diện đúng khi mọi trạng thái và thứ tự sự kiện quan trọng đều cho kết quả nhất quán, kể cả khi dữ liệu rỗng, API lỗi hoặc người dùng thao tác rất nhanh.
