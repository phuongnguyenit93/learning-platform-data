# Nhận diện phụ thuộc ngầm và vòng phản hồi giữa các nguồn dữ liệu

Trong ứng dụng Angular, một màn hình thường nhận dữ liệu từ nhiều nơi: ô tìm kiếm, query parameter trên URL, Signal trong component, Observable từ HTTP, trạng thái NgRx, bộ nhớ trình duyệt hoặc sự kiện WebSocket. Khi một giá trị thay đổi, ứng dụng có thể tính lại giá trị khác, gửi yêu cầu mới và cập nhật giao diện. Mô hình này dễ hiểu khi luồng dữ liệu có một chiều; nó trở nên khó kiểm soát khi một nguồn **vừa đọc từ nguồn khác, vừa ghi ngược trở lại** mà quan hệ đó không được thể hiện rõ.

Bài học thuộc chương **Tư duy phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện trong Angular với **Signals, RxJS và NgRx**, kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái. Trọng tâm ở đây là biết cách tìm các cạnh phụ thuộc bị che khuất, phân biệt vòng phản hồi hữu ích với vòng gây lỗi và thiết kế lại quyền ghi dữ liệu để trạng thái có thể dự đoán được.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

- Vẽ được đồ thị **nguồn dữ liệu → phép biến đổi → trạng thái dẫn xuất → tác dụng phụ** cho một tính năng Angular.
- Chỉ ra sự khác nhau giữa **phụ thuộc khi đọc** và **phụ thuộc khi ghi**, bao gồm các phụ thuộc nằm trong callback, service, effect và thao tác bất đồng bộ.
- Nhận diện vòng phản hồi trực tiếp, vòng gián tiếp, vòng đồng bộ và vòng chỉ xuất hiện khi các sự kiện bất đồng bộ đến lệch thứ tự.
- Chọn một nguồn có thẩm quyền cho mỗi phần trạng thái, tổ chức luồng cập nhật một chiều và chỉ dùng tác dụng phụ tại ranh giới cần thiết.
- Dùng `computed`, `toObservable`, `switchMap` và cách tổ chức action/reducer/effect trong NgRx để kiểm soát các mối quan hệ.
- Viết kiểm thử chứng minh yêu cầu cũ không ghi đè kết quả mới và một thao tác của người dùng không kích hoạt chu trình cập nhật ngoài ý muốn.

## 2. Một tình huống thực tế: danh sách sản phẩm có nhiều nguồn

Xét màn hình tìm sản phẩm:

1. Người dùng nhập từ khóa vào ô tìm kiếm.
2. URL có tham số `?q=...` để có thể chia sẻ và dùng nút Back.
3. Danh sách sản phẩm được tải từ API theo từ khóa và danh mục.
4. Người dùng chọn một sản phẩm; khu vực chi tiết hiển thị sản phẩm đang chọn.
5. Ứng dụng có thể khôi phục bộ lọc gần đây từ `localStorage`.
6. WebSocket có thể báo giá hoặc số lượng tồn kho mới.

Mỗi thành phần hoạt động riêng có vẻ đúng. Lỗi xuất hiện khi chúng cùng được phép quyết định một giá trị. Ví dụ, ô nhập thay đổi Signal `query`, effect ghi Signal sang URL, subscription theo dõi URL lại cập nhật `query`. Nếu bộ lọc được khôi phục từ `localStorage` cũng ghi vào `query`, ta có ba nguồn cùng tranh quyền cập nhật.

Không phải cứ có nhiều nguồn là sai. Điều cần xác định là **nguồn nào đưa ra sự thật cuối cùng cho từng giá trị, nguồn nào chỉ phát ra ý định thay đổi, và nguồn nào chỉ hiển thị giá trị đã được suy ra**.

| Giá trị | Các nơi có thể chứa giá trị | Câu hỏi cần trả lời |
| --- | --- | --- |
| Từ khóa tìm kiếm | Input, URL, Signal, NgRx store | Khi Back/Forward xảy ra, URL hay input quyết định từ khóa? |
| Danh sách sản phẩm | HTTP response, Signal, selector, cache | Kết quả thuộc bộ lọc nào? Một phản hồi cũ còn hợp lệ không? |
| Sản phẩm đang chọn | ID lựa chọn, URL chi tiết, danh sách mới | Nếu sản phẩm không còn trong kết quả thì giữ ID hay bỏ lựa chọn? |
| Số lượng tồn kho | HTTP snapshot, WebSocket event | Sự kiện có phiên bản mới hơn dữ liệu đang hiển thị không? |
| Bộ lọc đã lưu | `localStorage`, URL, state trong bộ nhớ | Giá trị đã lưu chỉ là mặc định ban đầu hay liên tục được đồng bộ? |

Một quyết định hợp lý cho ví dụ này là: **URL làm nguồn có thẩm quyền cho từ khóa khi cần lịch sử điều hướng; hành động người dùng yêu cầu cập nhật URL; Signal hoặc selector chỉ dẫn xuất giá trị từ URL**. `localStorage` chỉ dùng làm giá trị khởi tạo khi URL chưa chứa bộ lọc. Phần danh sách là kết quả của một truy vấn cụ thể, còn chi tiết sản phẩm được suy ra từ danh sách và ID lựa chọn.

## 3. Phụ thuộc là gì, và khi nào nó bị “ngầm”?

Có hai loại cạnh cần ghi lại trong đồ thị:

- **Cạnh đọc**: B đọc A để tính một giá trị, ví dụ `filteredProducts = computed(() => products().filter(...))`.
- **Cạnh ghi hoặc tác dụng phụ**: B làm A thay đổi, ví dụ callback từ API gọi `query.set(...)`, `subject.next(...)`, `store.dispatch(...)` hoặc `router.navigate(...)`.

Một phụ thuộc là *ngầm* khi người đọc đoạn mã không thấy ngay một cạnh quan trọng: giá trị được đọc bên trong hàm tiện ích, giá trị được lấy từ biến mutable, một subscription tự cập nhật nguồn của nó, hoặc callback bất đồng bộ tiếp tục dùng trạng thái đã cũ.

### 3.1. Đọc trạng thái từ bên ngoài chuỗi biến đổi

```ts
// KHÓ THEO DÕI: phép biến đổi phụ thuộc vào giá trị mutable nằm ngoài luồng.
let currentCategory = 'all';

const products$ = query$.pipe(
  switchMap(query => api.search({ query, category: currentCategory }))
);
```

Nhìn vào `products$`, ta dễ tưởng rằng mỗi lần `query$` đổi, API được gọi với toàn bộ đầu vào mới. Thực tế, thay đổi `currentCategory` **không tự phát sinh lần tìm kiếm mới**. Tệ hơn, khi từ khóa thay đổi sau đó, kết quả lại phụ thuộc vào danh mục ở thời điểm khác.

Đưa danh mục vào đồ thị một cách tường minh:

```ts
const products$ = combineLatest([query$, category$]).pipe(
  switchMap(([query, category]) => api.search({ query, category }))
);
```

`combineLatest` phát ra cặp mới khi **một trong hai nguồn** thay đổi, sau khi cả hai đã có ít nhất một giá trị. Có thể dùng `startWith` cho nguồn chưa có giá trị ban đầu. Nếu một thao tác chỉ cần “chụp” giá trị phụ lúc sự kiện chính đến, `withLatestFrom` phù hợp hơn; lựa chọn này thể hiện rõ lúc nào phụ thuộc được đánh giá.

### 3.2. Phụ thuộc bị che trong hàm hoặc service

```ts
readonly total = computed(() => calculateTotal(this.cartItems()));

private calculateTotal(items: readonly CartItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.price * item.quantity * this.exchangeRate(),
    0
  );
}
```

Phép tính còn đọc `exchangeRate()` dù lời gọi `calculateTotal(...)` chỉ truyền `cartItems()`. Với Angular Signals, việc đọc Signal đồng bộ bên trong hàm được gọi từ `computed` vẫn được theo dõi tại runtime. Tuy vậy, phụ thuộc đó **không hiện trên giao diện hàm**, khiến việc review hoặc tách logic khó hơn. Hướng rõ ràng hơn là truyền tỷ giá thành tham số:

```ts
readonly total = computed(() =>
  calculateTotal(this.cartItems(), this.exchangeRate())
);
```

Đặc biệt cẩn thận với `untracked(...)`: Signal được đọc bên trong `untracked` **không trở thành phụ thuộc phản ứng**. Chỉ dùng nó khi bạn thực sự không muốn thay đổi của giá trị đó kích hoạt tính toán lại.

### 3.3. Phụ thuộc nằm trong callback bất đồng bộ

```ts
// Có thể sai: phản hồi của từ khóa cũ cập nhật danh sách của từ khóa mới.
onSearch(query: string): void {
  this.api.search(query).subscribe(items => this.products.set(items));
}
```

Nếu gọi `onSearch('an')` rồi `onSearch('angular')`, hai yêu cầu có thể hoàn tất theo thứ tự ngược lại. Kết quả của `an` sẽ ghi đè danh sách của `angular`. Đây là phụ thuộc thời gian: tính đúng đắn không chỉ dựa trên đầu vào, mà còn dựa trên **phản hồi nào còn được phép ghi**.

Một lỗi tương tự có thể xuất hiện trong `Promise.then`, `setTimeout`, callback WebSocket hoặc một subscription được tạo lồng trong subscription khác. Khi phân tích, luôn hỏi: *callback này dùng phiên bản trạng thái nào và quyền cập nhật còn hiệu lực không?*

### 3.4. Phụ thuộc động trong Angular Signals

`computed` chỉ theo dõi các Signal thực sự được **đọc trong lần tính đồng bộ gần nhất**:

```ts
readonly showDetails = signal(false);
readonly selectedId = signal<string | null>(null);

readonly detailTitle = computed(() => {
  if (!this.showDetails()) return 'Đang ẩn chi tiết';
  return this.selectedId() ?? 'Chưa chọn sản phẩm';
});
```

Khi `showDetails()` là `false`, `selectedId()` chưa được đọc nên chưa phải phụ thuộc hiện hành của `detailTitle`. Đây là cơ chế đúng của phụ thuộc động, không phải lỗi. Nhưng nếu nhóm phát triển giả định mọi Signal được nhắc tới trong mã đều luôn kích hoạt `computed`, họ có thể hiểu sai chuỗi cập nhật.

Tương tự, đọc Signal sau `await` hoặc trong một callback được lên lịch từ `effect` không mặc nhiên được theo dõi như những lần đọc đồng bộ trong lúc effect chạy. Với dữ liệu bất đồng bộ, hãy biểu diễn quan hệ qua Observable hoặc trạng thái đầu vào rõ ràng.

## 4. Nhận diện vòng phản hồi

Vòng phản hồi hình thành khi theo các cạnh cập nhật, ta có thể đi từ một nguồn và **quay trở lại chính nguồn đó**:

```mermaid
flowchart LR
    A["query Signal"] -->|"effect ghi"| B["URL q"]
    B -->|"route subscription ghi"| A
```

Không phải mọi đồ thị có chu trình đều lập tức treo ứng dụng. Có chu trình tự ổn định nhờ so sánh giá trị, có chu trình phát sinh thêm một lần cập nhật, có chu trình chỉ bùng phát khi dữ liệu thay đổi nhanh, và có chu trình vô hạn. Tuy nhiên, **chu trình có ghi dữ liệu vào nguồn khởi phát** là nơi cần kiểm tra đầu tiên.

### 4.1. Chu trình đồng bộ gây đệ quy

```ts
// PHẢN VÍ DỤ — không dùng trong ứng dụng.
const query$ = new BehaviorSubject('');

query$
  .pipe(
    tap(query => query$.next(query.trim()))
  )
  .subscribe();
```

`BehaviorSubject` phát ra giá trị hiện tại ngay khi subscribe. `tap` lại gọi `next` vào **cùng Subject**, tạo một phát xạ mới trước khi lần xử lý trước kết thúc. Ngay cả khi chuỗi đã được `trim()` và không thay đổi, `next` vẫn có thể phát ra; kết quả là đệ quy không giới hạn.

Bản sửa chuyển chuẩn hóa về biên nhận đầu vào:

```ts
const query$ = new BehaviorSubject('');

function setQuery(raw: string): void {
  const normalized = raw.trim();
  if (normalized !== query$.value) {
    query$.next(normalized);
  }
}

const normalizedQuery$ = query$.asObservable();
```

Giờ nguồn có một lối ghi được kiểm soát; phép đọc và phép biến đổi không tự gọi lại lối ghi đó. Điều kiện so sánh giúp tránh phát xạ thừa, nhưng điều quan trọng hơn là **loại bỏ cạnh “kết quả → nguồn tạo kết quả”**.

### 4.2. Chu trình gián tiếp qua UI, URL và store

Ví dụ một tính năng có ba bước:

```text
Người dùng nhập từ khóa
    → component cập nhật query Signal
    → effect gọi router.navigate để ghi URL
    → subscription theo dõi route.queryParamMap
    → subscription cập nhật query Signal
    → effect có thể lại điều hướng
```

Nếu một effect thứ hai đồng bộ `localStorage` và một thủ tục khôi phục dữ liệu cũng ghi `query`, biểu đồ khó hiểu hơn. Thay đổi từng mắt xích có thể tạo ra điều hướng lặp, thứ tự hiển thị bất ngờ hoặc hai bản ghi cạnh tranh. Việc Router bỏ qua điều hướng cùng URL trong một số cấu hình không biến kiến trúc này thành an toàn; mã vẫn có hai đường ghi cạnh tranh.

Một thiết kế dễ theo dõi hơn khi URL là nguồn chính:

```mermaid
flowchart LR
    U["Người dùng nhập"] -->|"yêu cầu điều hướng"| URL["URL / ?q=..."]
    BACK["Back / Forward"] --> URL
    URL -->|"queryParamMap"| Q["query Signal"]
    Q -->|"dẫn xuất"| HTTP["HTTP search"]
    HTTP --> ITEMS["Danh sách hiển thị"]
    Q --> VIEW["Giá trị ô tìm kiếm"]
```

Trong đồ thị này, UI phát ra *ý định thay đổi URL*. UI lấy từ khóa hiện tại bằng cách đọc URL đã được chuyển thành Signal. Không cần effect “Signal → URL” chạy ngược với subscription “URL → Signal”.

### 4.3. Chu trình giữa lựa chọn và bộ lọc

Một lỗi khác tinh vi hơn:

```text
filters → loadResults → danh sách mới
   ↑                         ↓
   └── cập nhật filter ← tự chọn sản phẩm đầu tiên
```

Khi danh sách mới đến, code tự chọn phần tử đầu. Nếu chọn phần tử lại sửa bộ lọc, ứng dụng gửi yêu cầu mới. Lần tải sau có thể đổi thứ tự phần tử, dẫn đến lựa chọn khác, rồi gửi tiếp yêu cầu. Vì đây là chu trình qua HTTP, nó thường biểu hiện dưới dạng **nhiều request liên tiếp** thay vì stack overflow.

Cách sửa là phân biệt:

- `filters`: trạng thái điều khiển truy vấn.
- `items`: dữ liệu nhận theo filters.
- `selectedId`: lựa chọn tường minh của người dùng, hoặc giá trị được tính từ `items` nếu nghiệp vụ thật sự yêu cầu chọn mặc định.
- `selectedProduct`: giá trị dẫn xuất, có thể là `null` nếu ID không còn nằm trong kết quả.

Đừng để việc tính `selectedProduct` âm thầm sửa ngược `filters`. Nếu nghiệp vụ yêu cầu tự thay bộ lọc sau khi chọn sản phẩm, hãy mô hình hóa đó thành **một hành động riêng**, với điều kiện kích hoạt và ý nghĩa rõ ràng.

## 5. Cách vẽ đồ thị để tìm cạnh ngầm

Lấy một tương tác cụ thể, chẳng hạn “người dùng đổi danh mục trong khi request cũ chưa xong”, rồi thực hiện quy trình sau.

**Bước 1 — Liệt kê nút.** Ghi mọi nguồn có trạng thái: `FormControl`, Signal, Subject, NgRx store, URL, HTTP response, WebSocket, cache. Không gộp hai nguồn chỉ vì chúng đang có cùng giá trị.

**Bước 2 — Đánh dấu mọi điểm đọc và ghi.** Tìm `signal()`, `set/update`, `subject.next`, `subscribe`, `dispatch`, `router.navigate`, hàm lưu cache và callback xử lý HTTP. Với mỗi phép biến đổi, rà cả hàm được gọi gián tiếp.

**Bước 3 — Gắn điều kiện và thời điểm vào cạnh.** Cạnh được kích hoạt khi người dùng nhập, khi Observable phát xạ, khi HTTP hoàn tất hay khi WebSocket nhận thông báo? Có `debounceTime`, `switchMap`, `mergeMap`, `distinctUntilChanged` hoặc một thao tác ghi ngầm nào không?

**Bước 4 — Tìm đường quay lại.** Đi theo cạnh ghi. Nếu từ nguồn A có đường tới một phép biến đổi cuối cùng ghi lại A, đánh dấu vòng phản hồi. Với dữ liệu bất đồng bộ, đánh dấu cả đường “response của phiên bản cũ → trạng thái hiện tại”.

**Bước 5 — Xác định quyền ghi.** Với từng trạng thái, chỉ rõ ai được phép cập nhật, qua hành động nào, với điều kiện nào. Nếu một giá trị chỉ có thể tính từ nguồn khác, cân nhắc biến nó thành `computed` hoặc selector thay vì lưu bản sao cần đồng bộ.

Bảng điều tra nhanh:

| Triệu chứng | Cạnh cần tìm | Bằng chứng nên thu thập |
| --- | --- | --- |
| Gõ một ký tự nhưng nhiều request giống nhau | Nhiều subscription hoặc effect cùng gọi API | Số lần subscribe, số lần dispatch, payload request |
| Thay đổi bộ lọc rồi giao diện nhảy về giá trị cũ | Phản hồi cũ hoặc cache cũ được quyền ghi | ID truy vấn, thời điểm bắt đầu/hoàn tất, bộ lọc tại thời điểm trả về |
| Back/Forward đổi URL nhưng ô nhập không cập nhật | UI giữ bản sao riêng thiếu liên kết đọc | URL hiện tại, Signal, FormControl sau navigation |
| Back/Forward gây điều hướng tiếp | Hai chiều URL ↔ state | Log sự kiện router và nơi gọi `navigate` |
| Đổi lựa chọn tạo thêm request | Lựa chọn ghi ngược bộ lọc | Chuỗi action → state → effect → action |
| Đóng component mà API vẫn phát dữ liệu | Subscription chưa được hủy | Thời điểm destroy, subscriber còn tồn tại, số lần callback chạy |

Một log chẩn đoán nên chứa `eventType`, `source`, `queryId`/`requestId`, `previousValue`, `nextValue` và thời điểm tương ứng. Đặt `tap` để **quan sát** ở biên luồng được phép, không dùng `tap` để sửa chính nguồn vừa phát giá trị.

## 6. Kiến trúc một chiều với Signals và RxJS

Ví dụ sau minh họa một store nhỏ cho danh sách sản phẩm. `query` và `category` chỉ được đổi từ các phương thức xử lý ý định người dùng; `filters` và `selectedProduct` là trạng thái dẫn xuất; HTTP response chỉ cập nhật **trạng thái kết quả tìm kiếm**. Mã giả định ứng dụng đã cấu hình `provideHttpClient()` và có endpoint `/api/products`.

```ts
import { computed, inject, Injectable, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';
import {
  catchError,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap,
  timer
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

interface Filters {
  q: string;
  category: string;
}

type SearchState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; items: readonly Product[] }
  | { status: 'error'; message: string };

@Injectable({ providedIn: 'root' })
export class ProductSearchStore {
  private readonly http = inject(HttpClient);

  readonly query = signal('');
  readonly category = signal('all');
  readonly selectedId = signal<string | null>(null);

  readonly filters = computed<Filters>(() => ({
    q: this.query().trim(),
    category: this.category()
  }));

  private readonly filters$ = toObservable(this.filters).pipe(
    distinctUntilChanged(
      (a, b) => a.q === b.q && a.category === b.category
    )
  );

  readonly loadState = toSignal(
    this.filters$.pipe(
      switchMap(({ q, category }) => {
        if (!q) {
          return of<SearchState>({ status: 'idle' });
        }

        // Khi filters$ phát giá trị mới, switchMap hủy luồng cũ,
        // kể cả timer chờ hoặc HTTP request đang được subscribe.
        return timer(250).pipe(
          switchMap(() =>
            this.http.get<Product[]>('/api/products', {
              params: { q, category }
            })
          ),
          map(items => ({ status: 'success', items } as const)),
          startWith({ status: 'loading' } as const),
          catchError(() =>
            of<SearchState>({
              status: 'error',
              message: 'Không thể tải sản phẩm'
            })
          )
        );
      })
    ),
    { initialValue: { status: 'idle' } as SearchState }
  );

  readonly products = computed<readonly Product[]>(() => {
    const state = this.loadState();
    return state.status === 'success' ? state.items : [];
  });

  readonly selectedProduct = computed(() => {
    const id = this.selectedId();
    return this.products().find(product => product.id === id) ?? null;
  });

  setQuery(raw: string): void {
    this.query.set(raw);
    this.selectedId.set(null);
  }

  setCategory(category: string): void {
    this.category.set(category);
    this.selectedId.set(null);
  }

  selectProduct(id: string | null): void {
    this.selectedId.set(id);
  }
}
```

Phân tích các cạnh của thiết kế:

| Nguồn | Dẫn đến | Kiểu quan hệ |
| --- | --- | --- |
| `query` + `category` | `filters` | Đọc đồng bộ qua `computed` |
| `filters` | `filters$` | Chuyển Signal thành Observable |
| `filters$` | HTTP request | Tác dụng phụ bất đồng bộ, `switchMap` thay luồng cũ |
| HTTP response | `loadState` | Kết quả hoặc lỗi của truy vấn hiện hành |
| `loadState` | `products` | Giá trị dẫn xuất |
| `products` + `selectedId` | `selectedProduct` | Giá trị dẫn xuất, không ghi nguồn |

Ở đây `switchMap` có vai trò đặc biệt: mỗi khi bộ lọc phát giá trị mới, subscription vào luồng tìm kiếm trước đó bị hủy. Với `HttpClient`, unsubscribe thông thường khiến yêu cầu mạng phía client bị hủy; **không thể suy ra server đã hoàn tác công việc**. Dù server tiếp tục xử lý, kết quả từ subscription cũ sẽ không được chuyển tiếp trong chuỗi này. `timer(250)` nằm **bên trong** `switchMap` để khi bộ lọc đổi, việc chờ và request trước đó bị hủy ngay theo phát xạ mới, thay vì giữ request cũ trong khoảng chờ debounce đặt bên ngoài.

`toSignal` quản lý subscription theo vòng đời injection context chứa nó. Nếu thay bằng `subscribe` thủ công trong component, nên dùng `takeUntilDestroyed()` (hoặc cơ chế quản lý vòng đời tương đương) để tránh callback tiếp tục chạy sau khi component bị hủy. Không tạo subscription mới bên trong mỗi lần `computed` hay getter được gọi.

**Giới hạn có chủ ý của ví dụ:** kết quả chưa được lưu cache; khi bộ lọc đổi, trạng thái chuyển sang `loading` và danh sách hiển thị tạm rỗng. Đối với UX muốn giữ kết quả cũ trong lúc tải, có thể thêm `previousItems` trong state, nhưng phải ghi rõ chúng là kết quả của truy vấn trước và không được diễn giải như kết quả mới.

### 6.1. Nếu URL là nguồn chính

Ví dụ store trên là nguồn trạng thái cục bộ, phù hợp khi không cần lịch sử trên URL. Nếu yêu cầu nghiệp vụ xác định **URL là nguồn có thẩm quyền**, không thêm một effect hai chiều vào store. Thay bằng một đường đi:

```ts
// Đặt trong component có route/router được inject.
readonly route = inject(ActivatedRoute);
readonly router = inject(Router);

readonly queryFromUrl = toSignal(
  this.route.queryParamMap.pipe(
    map(params => params.get('q') ?? ''),
    distinctUntilChanged()
  ),
  {
    initialValue: this.route.snapshot.queryParamMap.get('q') ?? ''
  }
);

onQueryInput(value: string): void {
  void this.router.navigate([], {
    relativeTo: this.route,
    queryParams: { q: value || null },
    queryParamsHandling: 'merge'
  });
}
```

Input hiển thị `queryFromUrl()`, còn yêu cầu tìm kiếm lấy từ `queryFromUrl`. Nút Back/Forward thay URL rồi đồng bộ vào UI qua **một cạnh đọc**. Trong ứng dụng thật, cân nhắc chính sách debounce điều hướng và cách xử lý lỗi từ `navigate`; việc đó không làm thay đổi nguyên tắc về nguồn có thẩm quyền.

### 6.2. Khi nào dùng `effect`?

Trong Angular, `computed` phù hợp để **tính dữ liệu từ Signal khác**; `effect` phù hợp với một tác dụng phụ bắt buộc như gửi telemetry, đồng bộ đến API bên ngoài hoặc tích hợp thư viện không phản ứng. Cố dùng effect để chép giá trị giữa hai Signal:

```ts
// PHẢN VÍ DỤ: bản sao trạng thái làm tăng đường ghi.
effect(() => {
  this.filteredCount.set(this.products().length);
});

// Nên dẫn xuất trực tiếp:
readonly filteredCount = computed(() => this.products().length);
```

Nếu vẫn cần ghi ra hệ thống ngoài (ví dụ lưu tùy chọn vào `localStorage`), hãy giữ chiều “state chính → nơi lưu trữ”, tránh một cơ chế khác liên tục đọc lại nơi lưu trữ rồi tự ghi vào state chính. Quy trình khôi phục giá trị ban đầu là một giai đoạn riêng, không phải subscription hai chiều kéo dài vô hạn.

## 7. NgRx: lần theo chu trình action → reducer → effect → action

Trong ứng dụng lớn, NgRx giúp các cạnh ghi rõ hơn: UI dispatch action; reducer nhận action và tạo state mới; selector đọc state; effect xử lý IO rồi dispatch action kết quả. Vòng phản hồi vẫn có thể xảy ra nếu effect phát ra action khiến chính effect được kích hoạt lại.

Ví dụ lỗi ý tưởng:

```text
searchRequested
  → effect gọi API
  → searchSucceeded
  → effect khác tự dispatch searchRequested
  → effect gọi API lần nữa
  → ...
```

Một effect “tự làm mới khi thành công” cần điều kiện nghiệp vụ rất rõ, chẳng hạn người dùng bật chế độ polling hoặc đến hạn refresh; không thể chỉ dựa vào action thành công để phát lại action yêu cầu vô điều kiện.

Mẫu effect tìm kiếm thể hiện quan hệ sự kiện một chiều:

```ts
import { inject, Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { createAction, props } from '@ngrx/store';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

export const searchRequested = createAction(
  '[Products] Search Requested',
  props<{ q: string; category: string }>()
);

export const searchSucceeded = createAction(
  '[Products] Search Succeeded',
  props<{ q: string; category: string; items: readonly Product[] }>()
);

export const searchFailed = createAction(
  '[Products] Search Failed',
  props<{ q: string; category: string; message: string }>()
);

@Injectable()
export class ProductsEffects {
  private readonly actions$ = inject(Actions);
  private readonly http = inject(HttpClient);

  readonly search$ = createEffect(() =>
    this.actions$.pipe(
      ofType(searchRequested),
      switchMap(({ q, category }) =>
        this.http
          .get<Product[]>('/api/products', {
            params: { q, category }
          })
          .pipe(
            map(items => searchSucceeded({ q, category, items })),
            catchError(() =>
              of(
                searchFailed({
                  q,
                  category,
                  message: 'Không thể tải sản phẩm'
                })
              )
            )
          )
      )
    )
  );
}
```

Reducer tương ứng sẽ chuyển `idle/success/error → loading` khi nhận `searchRequested` và chuyển `loading → success/error` khi nhận action kết quả. Selector chỉ đọc state để dẫn xuất dữ liệu; selector không dispatch action hoặc gọi API.

Cần lựa chọn toán tử theo **ngữ nghĩa nghiệp vụ**, không theo thói quen:

| Toán tử trong effect | Khi nhiều action đến liên tiếp | Ví dụ phù hợp |
| --- | --- | --- |
| `switchMap` | Bỏ theo dõi tác vụ trước, dùng tác vụ mới nhất | Tìm kiếm khi người dùng đổi bộ lọc |
| `concatMap` | Xếp hàng tác vụ, giữ thứ tự | Ghi nhiều bước phải thực hiện lần lượt |
| `exhaustMap` | Bỏ qua action mới khi tác vụ đang chạy | Ngăn gửi trùng form khi đang submit |
| `mergeMap` | Cho phép nhiều tác vụ chạy đồng thời | Gọi độc lập, kết quả không tranh ghi cùng state |

Không dùng `switchMap` để hủy một thao tác ghi dữ liệu mà nghiệp vụ đòi hỏi **mọi lệnh phải được hoàn thành**. Ngược lại, nếu dùng `mergeMap` cho tìm kiếm rồi cho mọi response ghi cùng danh sách, một response cũ có thể ghi đè kết quả mới.

Với nhiều bộ lọc hoặc nhiều request độc lập chạy song song, action kết quả nên mang **khóa truy vấn** hoặc **requestId**. Reducer chỉ nhận kết quả phù hợp request đang có hiệu lực. Cách kiểm tra này đặc biệt cần thiết khi nguồn bất đồng bộ không thể hủy thật sự, hoặc có nhiều đường cập nhật cùng đi vào store.

## 8. Kiểm soát vòng phản hồi qua ranh giới đồng bộ và bất đồng bộ

### 8.1. Tách ý định, trạng thái và kết quả

Nên đặt tên và phân biệt ba điều:

- **Ý định**: `QueryChanged`, `ProductSelected`, `RefreshClicked`; mô tả điều người dùng/hệ thống yêu cầu.
- **Trạng thái chính**: bộ lọc hiện tại, ID lựa chọn, ID request đang hiệu lực; chỉ sửa qua đường ghi đã xác định.
- **Kết quả dẫn xuất**: danh sách được lọc, nút có bật không, tổng tiền; tính từ trạng thái chính bằng `computed` hoặc selector.

Trạng thái kết quả tải API cần các trạng thái tường minh như `idle`, `loading`, `success` và `error`. Nhờ đó, một vòng phản hồi không còn bị che dưới dạng “mỗi lần danh sách rỗng thì tự yêu cầu tải lại”. *Danh sách rỗng thành công* và *chưa tải* là hai trạng thái khác nhau.

### 8.2. So sánh giá trị chỉ là lớp bảo vệ bổ sung

`distinctUntilChanged` giảm phát xạ lặp khi so sánh xác định hai giá trị bằng nhau. Nhưng với object:

```ts
const filters$ = source$.pipe(
  distinctUntilChanged((a, b) =>
    a.q === b.q && a.category === b.category
  )
);
```

Nếu bỏ comparator, RxJS mặc định so sánh tham chiếu: hai object mới có nội dung giống nhau vẫn có thể được xem là khác nhau. Ngược lại, nếu cùng một object mutable bị sửa rồi phát lại, so sánh tham chiếu có thể **bỏ sót thay đổi**. Vì vậy, ưu tiên dữ liệu bất biến và comparator tường minh cho các trường có ý nghĩa.

Đừng coi `distinctUntilChanged`, cờ `isUpdating` hoặc `setTimeout` là giải pháp chính cho một vòng phản hồi. Chúng có thể giảm triệu chứng nhưng vẫn để hai nguồn tranh quyền ghi.

### 8.3. Cùng một trạng thái chịu ảnh hưởng của WebSocket và HTTP

Giả sử HTTP trả tồn kho phiên bản 17, sau đó WebSocket báo phiên bản 18, rồi response HTTP cũ của phiên bản 16 đến muộn. Nếu mọi callback đều gọi `setStock` không điều kiện, giá trị hiển thị có thể đi lùi.

Một chính sách đơn giản là mỗi cập nhật chứa `version` do server xác định:

```ts
interface Stock {
  version: number;
  quantity: number;
}

const stock = signal<Stock>({ version: 0, quantity: 0 });

function applyStock(incoming: Stock): void {
  stock.update(current =>
    incoming.version > current.version ? incoming : current
  );
}
```

Chính sách này **chỉ hợp lệ nếu** server cấp version có thứ tự đáng tin cậy cho cùng một sản phẩm. Nếu version chỉ tăng riêng theo từng nguồn, phải dùng quy tắc hợp nhất hoặc giao thức đồng bộ khác. Điểm mấu chốt là quyền ghi của callback bất đồng bộ được kiểm tra bằng **dữ kiện nghiệp vụ**, không chỉ bằng thời điểm callback chạy.

## 9. Kiểm thử các chuyển đổi trạng thái và phát hiện chu trình

Kiểm thử cần chứng minh hành vi phản ứng khi **trình tự sự kiện bất lợi** xảy ra. Chỉ kiểm tra trạng thái cuối của một luồng chạy thuận lợi thường không phát hiện được vấn đề.

### 9.1. Request cũ không thể ghi đè kết quả mới

Ví dụ kiểm thử mức RxJS, không phụ thuộc HTTP thực:

```ts
import { Subject, switchMap } from 'rxjs';

it('chỉ nhận kết quả từ truy vấn còn hiệu lực', () => {
  const query$ = new Subject<'old' | 'new'>();
  const oldResponse$ = new Subject<string>();
  const newResponse$ = new Subject<string>();
  const received: string[] = [];

  const subscription = query$
    .pipe(
      switchMap(query =>
        query === 'old' ? oldResponse$ : newResponse$
      )
    )
    .subscribe(value => received.push(value));

  query$.next('old');
  query$.next('new');

  oldResponse$.next('stale');
  newResponse$.next('fresh');

  expect(received).toEqual(['fresh']);
  subscription.unsubscribe();
});
```

Kiểm thử này xác nhận khi truy vấn mới đến, chuỗi đã unsubscribe khỏi Observable cũ. Với Angular, có thể kiểm tra thêm request bị hủy bằng công cụ HTTP testing phù hợp với phiên bản đang dùng, đồng thời xác minh màn hình không hiển thị response cũ.

### 9.2. Chuyển đổi trạng thái phải có tính xác định

Một bảng chuyển đổi giúp tránh logic “thấy danh sách rỗng thì gọi lại API”:

| Trạng thái trước | Sự kiện | Trạng thái sau | Điều không được xảy ra |
| --- | --- | --- | --- |
| `idle` | Người dùng gửi từ khóa hợp lệ | `loading(queryId)` | Không tự phát lại action yêu cầu liên tục |
| `loading(A)` | Người dùng đổi sang B | `loading(B)` | Không cho response A cập nhật danh sách B |
| `loading(B)` | Response B thành công với 0 phần tử | `success([])` | Không coi danh sách rỗng là “chưa tải” |
| `loading(B)` | Response B lỗi | `error(message)` | Không retry vô hạn nếu không có chính sách retry |
| `success(items)` | Người dùng chọn ID không có trong items | `selectedProduct = null` | Không tự thay đổi bộ lọc một cách ngầm định |

Khi dùng NgRx, kiểm thử reducer như **hàm thuần** bằng cặp `(state, action)` và xác minh kết quả; kiểm thử effect bằng `TestScheduler`/marble hoặc Observable giả có khả năng kiểm soát thời điểm. Với Signals, kiểm tra `computed` khi từng nguồn thay đổi và xác nhận một thao tác không phát sinh các lần ghi ngược ngoài dự kiến.

### 9.3. Các ca quan trọng nên có

1. **Hai cập nhật đồng bộ liên tiếp:** một thay đổi bộ lọc chỉ tạo một ý định tìm kiếm tương ứng với trạng thái ổn định; không dispatch thêm vì selector/effect tự phản hồi.
2. **Response đảo thứ tự:** yêu cầu A bắt đầu trước B nhưng hoàn tất sau B; kết quả hiển thị thuộc B.
3. **Điều hướng Back/Forward:** UI và truy vấn phản ánh URL mới mà không có chu trình điều hướng.
4. **Kết quả rỗng:** trạng thái là `success([])`, không phát yêu cầu vô hạn.
5. **Lỗi rồi đổi bộ lọc:** lỗi của yêu cầu cũ không ghi đè trạng thái đang tải yêu cầu mới.
6. **Hủy component:** callback từ subscription thủ công không còn tác động sau khi destroy.
7. **WebSocket cập nhật trễ:** bản cập nhật có version cũ không ghi đè version mới.

Khi nghi ngờ một vòng phản hồi, bổ sung phép đếm số lần callback, số action và số request trong một kịch bản hữu hạn. Kiểm thử nên kiểm tra cả **kết quả** lẫn **số lần tác dụng phụ**; một màn hình hiển thị đúng sau ba request thừa vẫn có lỗi luồng dữ liệu.

## 10. Bài thực hành: truy tìm và sửa một vòng phản hồi

Cho ứng dụng Angular có danh sách khóa học. `query$` là `BehaviorSubject<string>` lưu từ khóa; `courses$` gọi API. Mỗi khi API trả danh sách rỗng, hệ thống tự thay từ khóa thành chuỗi rỗng để “hiện tất cả”. Component cũng lấy từ khóa mới và đồng bộ ngược lên URL.

```ts
const query$ = new BehaviorSubject('angular');

const courses$ = query$.pipe(
  switchMap(q => api.searchCourses(q)),
  tap(courses => {
    if (courses.length === 0) {
      query$.next('');
    }
  })
);
```

Giả định:

- `api.searchCourses('angular')` trả `[]`.
- `api.searchCourses('')` cũng trả `[]`.
- Có một subscription đang duy trì `courses$`.
- URL cũng được cập nhật mỗi khi `query$` phát giá trị.

**Yêu cầu:** (a) vẽ các cạnh đọc/ghi từ `query$` qua HTTP và trở lại `query$`; (b) xác định vì sao code có thể liên tục gửi request khi chuỗi đã rỗng; (c) đề xuất một trạng thái thể hiện “không có kết quả” mà không tự sửa từ khóa; (d) chọn một nguồn có thẩm quyền nếu cần hỗ trợ Back/Forward; (e) mô tả một kiểm thử chứng minh request và điều hướng không lặp.

<details>
<summary>Tự đối chiếu sau khi làm</summary>

- Cạnh vòng là `query$ → switchMap → api.searchCourses → tap → query$.next`. Khi kết quả rỗng và `query$.next('')` chạy, `BehaviorSubject` tiếp tục phát cả khi giá trị vẫn là `''`; vì thế API có thể bị gọi lặp theo mỗi response. Việc URL nghe `query$` tạo thêm tác dụng phụ và có thể hình thành đường quay lại khác nếu route cũng ghi vào `query$`.
- Dùng trạng thái tường minh `{status: 'success', items: []}` để biểu diễn “đã tìm nhưng không có kết quả”. UI hiển thị thông báo phù hợp; **không sửa truy vấn** chỉ vì danh sách rỗng.
- Nếu URL là nguồn có thẩm quyền, nhập liệu phát ý định điều hướng và query phản ứng được đọc từ route. Loại bỏ đường đồng bộ hai chiều giữa Subject và URL.
- Kiểm thử cho API trả `[]` xác nhận đúng **một** lần tìm kiếm cho mỗi truy vấn đã phát, không có chuỗi request tiếp diễn; điều hướng Back/Forward không tự kích hoạt điều hướng mới.

</details>

## 11. Checklist khi review code phản ứng

Trước khi chấp nhận một thay đổi dùng Signals, RxJS hoặc NgRx, rà các câu hỏi sau:

- Giá trị nào là **nguồn chính**, giá trị nào chỉ nên `computed`/select? Có hai nơi cùng ghi một giá trị không?
- Mỗi `effect`, `tap`, `subscribe` và NgRx effect có đang ghi vào nguồn đã kích hoạt chính nó không?
- Tất cả đầu vào ảnh hưởng đến request đã nằm rõ trong Observable/Signal hay còn ẩn trong biến mutable và service?
- Request cũ có bị hủy hoặc bị từ chối ghi khi bộ lọc đổi? Đối với lệnh ghi, toán tử xử lý đồng thời có phù hợp nghiệp vụ không?
- Subscription có vòng đời rõ ràng không? Có chỗ tạo subscription lồng nhau hoặc tạo mới mỗi lần render không?
- Trạng thái `idle/loading/success/error` và **success với danh sách rỗng** đã phân biệt chưa?
- Test đã mô phỏng đảo thứ tự response, Back/Forward, kết quả rỗng, component destroy và số lần tác dụng phụ chưa?

**Nguyên tắc ghi nhớ:** mỗi phép tính nên thể hiện rõ nó *đọc những nguồn nào*; mỗi tác dụng phụ nên thể hiện rõ nó *được phép ghi vào đâu và khi nào*. Khi có thể truy ngược một thay đổi từ ý định đến trạng thái rồi đến giao diện mà không gặp cạnh ghi vòng lại nguồn, luồng phản ứng trong Angular sẽ dễ hiểu, dễ hủy, dễ kiểm thử và dễ mở rộng hơn.
