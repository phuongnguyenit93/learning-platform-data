# Observable bậc cao và lý do cần flattening operator

## Mục tiêu học tập

Trong **Angular Reactive Programming**, một thao tác của người dùng thường không chỉ tạo ra một giá trị. Nó có thể khởi động một **luồng công việc mới**: nhập từ khóa tạo yêu cầu HTTP, thay đổi route tạo một đợt tải dữ liệu, bấm Lưu tạo giao dịch ghi, còn timer tạo lần làm mới. Khi mỗi giá trị của một Observable tạo ra **một Observable khác**, chúng ta có **Observable bậc cao (higher-order Observable)**.

Bài này thuộc chương **Luồng bậc cao** của module `ANGULAR_REACTIVE_PROGRAMMING`: tổ chức trạng thái và luồng sự kiện với **Signals, RxJS và NgRx**, kết hợp nguồn đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái.

Sau bài học, bạn có thể:

1. Nhận diện kiểu `Observable<Observable<T>>` và giải thích vì sao `map` tạo luồng lồng nhau khi hàm ánh xạ trả về Observable.
2. Giải thích **flattening** là gì: đăng ký các Observable bên trong, chuyển tiếp giá trị và quản lý vòng đời của chúng.
3. Chọn giữa `switchMap`, `concatMap`, `mergeMap` và `exhaustMap` theo ý nghĩa nghiệp vụ thay vì theo thói quen.
4. Điều phối HTTP trong Angular, thể hiện `loading / loaded / error` bằng Signal, hiểu giới hạn của việc hủy yêu cầu.
5. Đặt `catchError`, `finalize` và cơ chế hủy subscription đúng vị trí; kiểm thử trường hợp yêu cầu chồng lấn.

## 1. Từ Observable thông thường đến Observable bậc cao

Giả sử trang tìm kiếm sản phẩm có luồng từ khóa:

```ts
import { of, map } from 'rxjs';

const keyword$ = of('angular', 'rxjs');

const lengths$ = keyword$.pipe(
  map(keyword => keyword.length)
);
// Observable<number>: lần lượt phát 7, 4.
```

`map` ở đây nhận một chuỗi và trả **một số**. Vì mỗi giá trị ngoài được đổi thành một giá trị mới, kết quả vẫn là luồng phẳng: `Observable<number>`.

Bây giờ mỗi từ khóa phải gọi API:

```ts
import { Observable, of, map } from 'rxjs';
import { HttpClient } from '@angular/common/http';

interface Product {
  id: string;
  name: string;
}

// Giả định http là HttpClient đã được inject trong component/service.
const keyword$ = of('angular', 'rxjs');

const requests$$: Observable<Observable<Product[]>> = keyword$.pipe(
  map(keyword =>
    http.get<Product[]>('/api/products', {
      params: { q: keyword }
    })
  )
);
```

`HttpClient.get<Product[]>()` trả về **Observable<Product[]>**. Vì thế `map` không biến luồng từ khóa trực tiếp thành `Product[]`; nó biến mỗi từ khóa thành **một Observable mô tả yêu cầu HTTP**.

Kết quả có dạng:

```text
keyword$:     'angular' ────── 'rxjs' ────── |
                  │              │
                  ▼              ▼
requests$$:   [HTTP angular]   [HTTP rxjs]   |
                  │              │
                  ▼              ▼
inner:        Product[]       Product[]
```

Nếu chỉ đăng ký `requests$$`, callback nhận **các Observable con**, chưa nhận danh sách sản phẩm:

```ts
requests$$.subscribe(request$ => {
  // request$ có kiểu Observable<Product[]>, không phải Product[].
  console.log('Đã nhận mô tả một request', request$);
});
```

Với `HttpClient` thông thường, yêu cầu HTTP là *cold*: việc tạo `request$` chưa nhất thiết gửi request; cần có subscription để bắt đầu. Đây là lý do một phép `map` trả về `http.get(...)` nhưng không đăng ký các inner Observable sẽ không tự động tải dữ liệu.

**Định nghĩa:** Observable bậc cao là Observable phát ra các Observable khác làm giá trị. Viết gọn:

```ts
type HigherOrder<T> = Observable<Observable<T>>;
```

Đôi khi ta ký hiệu `source$$` cho luồng bên ngoài, `inner$` cho một Observable bên trong. Ký hiệu có hai dấu `$` chỉ là quy ước đặt tên để người đọc dễ nhận ra cấu trúc lồng nhau, không phải cú pháp đặc biệt của RxJS.

## 2. Flattening giải quyết vấn đề nào?

**Flattening** là quá trình biến một luồng phát ra các Observable con thành một luồng phát **giá trị từ các Observable con**:

```text
Observable<Observable<Product[]>>  ── flatten ──>  Observable<Product[]>
```

Công việc không chỉ đơn giản là “bóc một lớp kiểu”. Một flattening operator còn quyết định:

- Khi Observable bên ngoài phát giá trị mới, **có đăng ký inner Observable mới không?**
- Nếu inner Observable cũ vẫn chạy, **giữ, hủy, xếp hàng hay bỏ qua cái mới?**
- Có bao nhiêu inner Observable được chạy **đồng thời**?
- Khi nguồn ngoài hoàn tất, có cần **chờ inner còn hoạt động** trước khi hoàn tất kết quả?
- Nếu inner phát lỗi, lỗi có làm kết thúc pipeline lớn hơn không?

Ví dụ, `switchAll` chuyển một `Observable<Observable<Product[]>>` thành `Observable<Product[]>` và chỉ giữ subscription tới inner mới nhất:

```ts
import { switchAll } from 'rxjs';

const latestProducts$ = requests$$.pipe(
  switchAll()
);
```

RxJS cung cấp các cặp tiện lợi tương ứng:

```text
map(project) + switchAll()   ≈ switchMap(project)
map(project) + concatAll()   ≈ concatMap(project)
map(project) + mergeAll()    ≈ mergeMap(project)
map(project) + exhaustAll()  ≈ exhaustMap(project)
```

Ký hiệu `≈` diễn đạt **chính sách flattening tương ứng**, không khẳng định hai cách viết giống nhau trong mọi trường hợp. Chẳng hạn, `map(project)` có thể gọi `project` sớm cho cả sự kiện sẽ bị `exhaustAll` bỏ qua hoặc đang chờ `concatAll`; còn `exhaustMap` chỉ gọi `project` khi nhận một sự kiện được xử lý, và `concatMap` gọi khi đến lượt xử lý. Vì vậy, giữ hàm tạo inner không có side effect nóng và ưu tiên toán tử `*Map` để biểu diễn đúng chính sách đăng ký.

Ví dụ tìm kiếm:

```ts
import { switchMap } from 'rxjs';

const latestProducts$ = keyword$.pipe(
  switchMap(keyword =>
    http.get<Product[]>('/api/products', {
      params: { q: keyword }
    })
  )
);
// Observable<Product[]>: downstream nhận dữ liệu, không phải Observable con.
```

### 2.1. Vì sao không lồng `subscribe`?

Một cách làm hay gặp:

```ts
// Không nên: mỗi từ khóa tạo một subscription HTTP riêng.
const outerSubscription = keyword$.subscribe(keyword => {
  http.get<Product[]>('/api/products', {
    params: { q: keyword }
  }).subscribe(products => {
    viewProducts.set(products);
  });
});
```

Đoạn này có các vấn đề:

1. **Không có chính sách yêu cầu cũ.** Nếu request của `angular` chậm hơn `rxjs`, kết quả cũ có thể đến sau và ghi đè giao diện mới.
2. **Vòng đời bị tách rời.** `outerSubscription.unsubscribe()` chỉ hủy subscription ngoài do nó sở hữu; các inner subscription được tạo thủ công vẫn có thể tiếp tục chạy.
3. **Khó thống nhất lỗi và trạng thái tải.** Lỗi ở inner subscribe được xử lý riêng; không dễ tạo pipeline `loading / loaded / error` tổng quát.
4. **Dễ tạo rò rỉ hoặc tác dụng phụ trùng.** Mỗi lần outer phát tạo thêm một subscription độc lập mà người viết phải tự lưu và dọn.

Dùng flattening operator đưa mối quan hệ giữa **nguồn kích hoạt** và **công việc bất đồng bộ** vào cùng một cây subscription:

```ts
const products$ = keyword$.pipe(
  switchMap(keyword =>
    http.get<Product[]>('/api/products', {
      params: { q: keyword }
    })
  )
);
```

Khi downstream unsubscribe, RxJS có thể hủy các inner subscription mà operator đang quản lý. Các toán tử khác nhau ở chính sách với **inner cũ khi outer phát thêm**, được so sánh ở phần tiếp theo.

## 3. Bốn flattening operator chính

Giả sử nguồn ngoài phát hai sự kiện **A rồi B** khi công việc của A chưa kết thúc. Mỗi sự kiện tạo một Observable con mô tả một tác vụ bất đồng bộ.

| Operator | Khi B đến lúc A đang chạy | Chính sách | Tình huống điển hình |
| --- | --- | --- | --- |
| `switchMap` | **Hủy đăng ký** inner A, chuyển sang B | Chỉ theo dõi tác vụ mới nhất | Tìm kiếm, bộ lọc, đổi route |
| `concatMap` | **Đưa B vào hàng đợi**, chờ A hoàn tất | Xử lý lần lượt theo thứ tự nhận | Ghi thay đổi cần giữ thứ tự |
| `mergeMap` | **Đăng ký thêm B** trong khi A còn chạy | Cho phép tác vụ đồng thời | Tải các tài nguyên độc lập |
| `exhaustMap` | **Bỏ qua B** trong lúc A còn chạy | Chỉ nhận tác vụ đầu tiên cho đến khi hoàn tất | Chặn gửi form lặp khi đang xử lý |

### 3.1. `switchMap`: truy vấn mới thay thế truy vấn cũ

```ts
import { switchMap } from 'rxjs';

const searchResults$ = keyword$.pipe(
  switchMap(term =>
    http.get<Product[]>('/api/products', {
      params: { q: term }
    })
  )
);
```

Khi `keyword$` phát từ khóa mới, `switchMap` unsubscribe inner trước (nếu còn) và subscribe inner mới. Do đó, sau lúc chuyển sang B, kết quả A đến muộn **không được chuyển tiếp** qua subscription đã hủy.

```text
outer:        A ───── B ────────── |
inner A:       ├──────── x (bị hủy trước khi phát)
inner B:             ├────── b ── |
output:                    b ───── |
```

**Cần hiểu chính xác:** nếu inner A đã kịp phát giá trị **trước khi B xuất hiện**, giá trị A đó vẫn có thể được downstream nhận; `switchMap` không thu hồi kết quả đã phát. Nếu nguồn ngoài phát rất liên tục, một inner chậm có thể bị hủy mãi và không kịp phát kết quả.

Với Angular `HttpClient`, unsubscribe thường yêu cầu phía client hủy request HTTP đang chờ. Nhưng hủy subscription **không bảo đảm server đã dừng xử lý hoặc hoàn tác thao tác ghi**. Vì vậy, `switchMap` hợp lý khi kết quả **chỉ còn có ý nghĩa nếu nó thuộc điều kiện mới nhất**; không mặc định dùng nó cho thanh toán hoặc lệnh ghi bắt buộc hoàn tất.

### 3.2. `concatMap`: giữ thứ tự thao tác

```ts
import { concatMap } from 'rxjs';

// edit$ phát các thay đổi cần lưu theo đúng thứ tự.
const saved$ = edit$.pipe(
  concatMap(edit =>
    http.post('/api/edits', edit)
  )
);
```

Nếu người dùng tạo thay đổi A rồi B trong lúc A chưa lưu xong, `concatMap` đăng ký inner của A trước, **chờ A hoàn tất**, sau đó mới đăng ký inner của B.

```text
outer:         A ─ B ───────────── |
inner A:        ├────── a ─|
inner B:                  ├────── b ─|
output:              a            b ─|
```

Phù hợp khi thứ tự yêu cầu ảnh hưởng kết quả: lưu lịch sử chỉnh sửa, cập nhật tuần tự hoặc các lệnh phải được gửi theo trình tự.

**Giới hạn:** nếu inner A bị treo/không hoàn tất, B sẽ không được xử lý; nếu sự kiện đến nhanh hơn tốc độ xử lý, hàng đợi có thể lớn lên. `concatMap` không tự giới hạn số yêu cầu chờ hay giải quyết vấn đề retry/idempotency.

### 3.3. `mergeMap`: cho phép nhiều việc chạy đồng thời

```ts
import { mergeMap, from } from 'rxjs';

const ids = ['p1', 'p2', 'p3'];

const product$ = from(ids).pipe(
  mergeMap(
    id => http.get<Product>('/api/products/' + id),
    2 // Tối đa hai inner subscription hoạt động đồng thời.
  )
);
```

`mergeMap` có thể subscribe inner mới ngay cả khi inner cũ còn chạy, tối đa theo giới hạn concurrency cấu hình. Nó chuyển tiếp kết quả theo **thứ tự thực tế inner phát**, không bảo đảm trùng thứ tự sự kiện đầu vào.

```text
outer:         A ─ B ───────────── |
inner A:        ├────────── a ─|
inner B:            ├── b ─|
output:                 b     a ─── |
```

Dùng `mergeMap` cho những công việc độc lập có thể chạy song song, chẳng hạn lấy thông tin sản phẩm theo các ID khác nhau. Nếu phía tiêu thụ cần thứ tự gốc, phải thêm cơ chế gắn vị trí và sắp xếp hoặc chọn `concatMap`. Đặt giới hạn đồng thời khi số tác vụ có thể lớn để tránh tạo quá nhiều request hoặc dùng hết tài nguyên.

### 3.4. `exhaustMap`: bỏ sự kiện mới trong lúc đang bận

```ts
import { exhaustMap } from 'rxjs';

const submitResult$ = submitClick$.pipe(
  exhaustMap(() =>
    http.post('/api/order/submit', formValue)
  )
);
```

Sau khi nhận A, `exhaustMap` subscribe inner A. Trong lúc A chưa hoàn tất, B bị **bỏ qua** và **không được xếp hàng**. Khi inner A kết thúc, sự kiện mới tiếp theo mới có thể bắt đầu một inner khác.

```text
outer:         A ─ B ─────── C ────── |
inner A:        ├──────── a ─|
B:                (bị bỏ qua)
inner C:                       ├── c ─|
output:                  a         c ─|
```

Hữu ích khi nhiều lần bấm liên tiếp đều thể hiện *cùng một ý định gửi*, và trong lúc request đang chạy chỉ cần một request. Tuy nhiên, `exhaustMap` không thay thế cơ chế chống gửi trùng ở server, idempotency key hoặc disable nút dựa trên trạng thái UI khi nghiệp vụ yêu cầu. Nếu B mang dữ liệu mới mà phải được lưu, bỏ qua B có thể làm mất cập nhật quan trọng.

### 3.5. Cùng một chuỗi đầu vào, bốn kết quả khác nhau

Giả sử sự kiện A bắt đầu ở thời điểm 0, B ở thời điểm 1, mỗi công việc mất 3 đơn vị thời gian nếu không bị hủy.

| Operator | Công việc được đăng ký | Có xử lý B không? | Thứ tự hoàn tất quan sát được |
| --- | --- | --- | --- |
| `switchMap` | A, rồi thay bằng B | Có; hủy A còn chờ | B |
| `concatMap` | A, rồi B sau khi A xong | Có; chờ | A rồi B |
| `mergeMap` | A và B chồng thời gian | Có; song song | Theo thực tế hoàn tất, có thể khác thứ tự đầu vào |
| `exhaustMap` | Chỉ A trong lần chồng lấn này | Không | A |

Đây là **bốn chính sách nghiệp vụ khác nhau**, dù tất cả đều biến luồng bậc cao thành luồng phẳng.

## 4. Chọn operator bằng câu hỏi nghiệp vụ

Trước khi chọn toán tử, hãy trả lời:

1. **Kết quả của tác vụ cũ còn giá trị khi có yêu cầu mới không?** Nếu không, xem `switchMap`.
2. **Có phải thực hiện mọi tác vụ theo đúng thứ tự không?** Nếu có, xem `concatMap`.
3. **Các tác vụ có độc lập và được phép chạy đồng thời không?** Nếu có, xem `mergeMap` và giới hạn concurrency.
4. **Khi đang bận, sự kiện đến thêm có thể bỏ qua được không?** Nếu có, xem `exhaustMap`.

Áp dụng cho Angular:

| Bài toán | Operator thường phù hợp | Lý do |
| --- | --- | --- |
| Ô tìm kiếm sản phẩm theo từ khóa | `switchMap` | Từ khóa mới làm kết quả cũ không còn liên quan |
| Đổi `route.paramMap` để mở một bản ghi | `switchMap` | Màn hình cần dữ liệu của route hiện tại |
| Gửi nhiều thay đổi cần giữ thứ tự | `concatMap` | Không bỏ thay đổi, không đổi thứ tự gửi |
| Tải thumbnail cho nhiều sản phẩm độc lập | `mergeMap` | Cho phép chạy song song; cân nhắc giới hạn đồng thời |
| Bấm gửi form nhiều lần trong một lần đang gửi | `exhaustMap` | Tránh khởi động tác vụ trùng đang xử lý |
| Nhấn tải lại danh sách với mục tiêu chỉ nhận lần mới nhất | `switchMap` | Không dùng kết quả từ lần làm mới cũ còn chờ |
| Upload nhiều file độc lập | `mergeMap` hoặc `concatMap` | Chọn theo giới hạn băng thông và yêu cầu thứ tự |

Không có toán tử nào luôn đúng. Ví dụ hai thao tác ghi độc lập có thể chạy song song bằng `mergeMap`; nhưng nếu thao tác thứ hai phải nhìn thấy kết quả thao tác thứ nhất, `concatMap` hoặc một giao thức giao dịch rõ ràng sẽ phù hợp hơn.

## 5. Ví dụ Angular hoàn chỉnh: tìm kiếm bằng `switchMap` và Signals

Giả sử backend hỗ trợ `GET /api/products?q=<term>` và trả danh sách `Product[]`. Màn hình có một ô tìm kiếm; người dùng gõ nhanh thì không được để phản hồi cũ ghi đè dữ liệu của từ khóa mới. UI phải phân biệt **đang tải**, **tải thành công** và **lỗi**.

Ví dụ dùng Angular 17+ với standalone component, Reactive Forms, `HttpClient` và `@angular/core/rxjs-interop`. Ứng dụng cần có `provideHttpClient()` ở tầng cấu hình. Đường dẫn API là giả định minh họa.

```mermaid
flowchart LR
    U["FormControl.valueChanges"] --> D["startWith + trim + debounce + distinct"]
    D --> Q["Observable<string>"]
    Q --> S["switchMap"]
    S --> A["HTTP A"]
    S --> B["HTTP B"]
    A -. "hủy khi query mới đến" .-> X["unsubscribe"]
    B --> M["map: loaded"]
    M --> L["LoadState"]
    S --> L
    L --> G["toSignal"]
    G --> T["Template Angular"]
```

### 5.1. Component minh họa

```ts
import { Component, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  startWith,
  switchMap
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

type LoadState =
  | { kind: 'loading'; products: Product[]; message: null }
  | { kind: 'loaded'; products: Product[]; message: null }
  | { kind: 'error'; products: Product[]; message: string };

const INITIAL_STATE: LoadState = {
  kind: 'loading',
  products: [],
  message: null
};

@Component({
  selector: 'app-product-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm sản phẩm
      <input [formControl]="keyword" placeholder="Nhập từ khóa" />
    </label>

    @if (state().kind === 'loading') {
      <p>Đang tìm sản phẩm...</p>
    }

    @if (state().kind === 'error') {
      <p role="alert">{{ state().message }}</p>
    }

    @if (state().kind === 'loaded') {
      <ul>
        @for (product of state().products; track product.id) {
          <li>{{ product.name }}</li>
        } @empty {
          <li>Không có sản phẩm phù hợp.</li>
        }
      </ul>
    }
  `
})
export class ProductSearchComponent {
  private readonly http = inject(HttpClient);

  readonly keyword = new FormControl('', { nonNullable: true });

  private readonly keyword$ = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(value => value.trim()),
    debounceTime(300),
    distinctUntilChanged()
  );

  // Mỗi từ khóa mới tạo một HTTP Observable con.
  // switchMap quản lý các inner subscription.
  private readonly loadState$ = this.keyword$.pipe(
    switchMap(term =>
      this.http.get<Product[]>('/api/products', {
        params: { q: term }
      }).pipe(
        map((products): LoadState => ({
          kind: 'loaded',
          products,
          message: null
        })),
        // Mỗi request bắt đầu bằng một trạng thái loading.
        startWith({
          kind: 'loading',
          products: [],
          message: null
        } as LoadState),
        // Lỗi của một HTTP request được chuyển thành state,
        // nên luồng từ khóa vẫn tiếp tục hoạt động.
        catchError(() => of<LoadState>({
          kind: 'error',
          products: [],
          message: 'Không thể tải sản phẩm. Hãy thử lại.'
        }))
      )
    )
  );

  // toSignal được tạo trong injection context của component.
  // Angular quản lý subscription và dọn khi component bị hủy.
  readonly state = toSignal(this.loadState$, {
    initialValue: INITIAL_STATE
  });
}
```

### 5.2. Phân tích từng lớp

- **Nguồn ngoài:** `keyword.valueChanges` cung cấp từ khóa từ FormControl. `startWith` bổ sung giá trị hiện có; `debounceTime(300)` giảm request khi gõ nhanh; `distinctUntilChanged` bỏ chuỗi trùng liên tiếp.
- **Hàm project:** `term => this.http.get(...)` trả `Observable<Product[]>`, tức **inner Observable**.
- **Flattening:** `switchMap` subscribe inner mới, unsubscribe inner cũ khi từ khóa mới phát.
- **Trạng thái:** `map` biến phản hồi thành `loaded`; `startWith` tạo `loading` cho mỗi lần tải; `catchError` chuyển lỗi request thành `error`.
- **Hiển thị:** `toSignal` cho template đọc trạng thái đồng bộ bằng `state()` và tự xử lý vòng đời subscription theo component.

Bộ lọc `debounceTime(300)` nằm **trước `switchMap`**. Nếu người dùng bắt đầu gõ trong khi HTTP cũ còn chờ, request cũ chỉ bị thay thế **khi giá trị mới vượt qua debounce và thực sự phát ra**. Trong khoảng đợi, kết quả cũ vẫn có thể đến. Khi sản phẩm yêu cầu không bao giờ hiển thị kết quả cũ ngay từ lần gõ đầu, cần thêm cơ chế đánh dấu truy vấn hiện tại không còn hợp lệ hoặc phát tín hiệu hủy từ luồng nhập thô.

**Lưu ý:** mỗi lần đổi từ khóa đều có thể phát trạng thái `loading`, kể cả khi API phản hồi rất nhanh. Nếu muốn giữ danh sách cũ trong lúc làm mới, thiết kế `LoadState` có `refreshing` và giữ dữ liệu đã tải trước đó, thay vì mặc định xóa mảng sản phẩm.

### 5.3. Router và timer cũng tạo luồng bậc cao

Nguyên tắc tương tự áp dụng với route parameter:

```ts
const productDetails$ = route.paramMap.pipe(
  map(params => params.get('id')),
  distinctUntilChanged(),
  switchMap(id =>
    id === null
      ? of(null)
      : http.get<Product>('/api/products/' + encodeURIComponent(id))
  )
);
```

Khi URL thay đổi từ `/products/1` sang `/products/2` trong lúc yêu cầu thứ nhất còn chờ, `switchMap` không chuyển kết quả cũ về màn hình chi tiết hiện tại. Nhánh `id === null` phát giá trị `null` để biểu diễn route không có ID; đây là quyết định hợp đồng hiển thị trong ví dụ.

Với tự động làm mới, timer thường là **nguồn kích hoạt**, không phải nguồn dữ liệu nghiệp vụ:

```ts
import { timer, switchMap } from 'rxjs';

const refreshedProducts$ = timer(0, 60_000).pipe(
  switchMap(() => http.get<Product[]>('/api/products'))
);
```

Mỗi nhịp tạo một inner HTTP mới. Nếu lần tải trước kéo dài quá một phút, `switchMap` thay thế lần cũ. Cần lựa chọn khác nếu muốn không hủy request đang chạy (`exhaustMap`), hoặc phải thực hiện mọi lần tải theo thứ tự (`concatMap`). Timer lặp dài hạn phải được hủy theo vòng đời màn hình/service sở hữu nó.

## 6. Flattening khác với kết hợp giá trị thông thường

Không phải mọi bài toán nhiều Observable đều cần flattening.

Nếu bạn có **hai giá trị hiện tại** và muốn tính kết quả mỗi khi một giá trị đổi, `combineLatest` thích hợp:

```ts
import { combineLatest, map } from 'rxjs';

const query$ = combineLatest([keyword$, category$]).pipe(
  map(([keyword, category]) => ({
    keyword,
    category
  }))
);
// Observable<{ keyword: string; category: string }>
```

Nếu **mỗi tổ hợp điều kiện** phải gọi HTTP, chính yêu cầu đó tạo inner Observable, nên cần flatten:

```ts
const products$ = query$.pipe(
  switchMap(({ keyword, category }) =>
    http.get<Product[]>('/api/products', {
      params: { q: keyword, category }
    })
  )
);
```

Nếu dữ liệu đã có trong **Angular Signals** và chỉ cần tính kết quả đồng bộ, dùng `computed`:

```ts
import { computed, signal } from '@angular/core';

const products = signal<readonly Product[]>([]);
const term = signal('');

const visibleProducts = computed(() => {
  const normalized = term().trim().toLowerCase();
  return products().filter(product =>
    product.name.toLowerCase().includes(normalized)
  );
});
```

`computed` biểu diễn **giá trị dẫn xuất đồng bộ**, không nên tự gọi HTTP trong hàm tính. Khi thay đổi Signal làm phát sinh HTTP, dùng luồng RxJS với `toObservable` và một flattening operator, sau đó dùng `toSignal` nếu template cần trạng thái hiện tại. Trong NgRx Store, selector cũng phù hợp cho dữ liệu dẫn xuất; **NgRx Effects** thường là nơi điều phối luồng action → HTTP bằng một trong các flattening operator.

## 7. Lỗi, hoàn tất và hủy subscription trong luồng bậc cao

### 7.1. Bắt lỗi bên trong hay bên ngoài `switchMap`

Đặt `catchError` bên trong inner:

```ts
const results$ = keyword$.pipe(
  switchMap(term =>
    http.get<Product[]>('/api/products', {
      params: { q: term }
    }).pipe(
      catchError(() => of<Product[]>([]))
    )
  )
);
```

Nếu một request lỗi, inner đó được thay bằng `of([])`, nhưng **nguồn từ khóa ngoài vẫn tiếp tục** và từ khóa sau có thể kích hoạt request mới. Đoạn mã trên có chủ ý coi lỗi như danh sách rỗng; ứng dụng cần hiển thị lỗi nên dùng union `loading / loaded / error` như ví dụ Angular ở trên.

Ngược lại:

```ts
const stoppedAfterError$ = keyword$.pipe(
  switchMap(term =>
    http.get<Product[]>('/api/products', {
      params: { q: term }
    })
  ),
  catchError(() => of<Product[]>([]))
);
```

`catchError` nằm ngoài `switchMap`. Khi inner báo lỗi, lỗi đi ra pipeline ngoài và được thay bằng Observable `of([])`. Sau giá trị dự phòng, chuỗi này **hoàn tất**; nó không tự đăng ký lại `keyword$`, nên người dùng nhập tiếp không còn kích hoạt request. Vị trí đặt xử lý lỗi quyết định vòng đời của cả pipeline.

### 7.2. `finalize` chạy cả khi inner bị hủy

`tap({ complete })` chỉ quan sát thông báo complete thực sự. Unsubscribe do `switchMap` **không phải** thông báo complete của inner, nên muốn dọn tài nguyên hoặc theo dõi kết thúc một request trong mọi trường hợp, dùng `finalize`:

```ts
import { finalize, switchMap } from 'rxjs';

const results$ = keyword$.pipe(
  switchMap(term =>
    http.get<Product[]>('/api/products', {
      params: { q: term }
    }).pipe(
      finalize(() => console.debug('Đã kết thúc subscription của', term))
    )
  )
);
```

Callback `finalize` chạy khi inner **hoàn tất, lỗi hoặc bị unsubscribe**. Nó không tự cho biết vì sao subscription kết thúc; nếu cần metrics riêng cho thành công, lỗi và hủy, thiết kế trạng thái/đánh dấu nguyên nhân rõ ràng.

**Đặt đúng phạm vi:** `finalize` ở bên trong `switchMap` gắn với từng request. Nếu đặt `finalize` bên ngoài `switchMap`, callback chỉ theo vòng đời của toàn pipeline, không chạy cho từng lần thay từ khóa.

### 7.3. Khi outer hoàn tất, inner đang chạy có thể vẫn còn

Các flattening operator thông thường quản lý cả outer và inner. Khi nguồn ngoài phát `complete`:

- `switchMap` vẫn có thể chờ **inner mới nhất** hoàn tất trước khi kết quả hoàn tất.
- `mergeMap` chờ các inner đang hoạt động (và phần đang chờ nếu có giới hạn concurrency).
- `concatMap` xử lý các inner đã được xếp hàng rồi mới hoàn tất.
- `exhaustMap` chờ inner đang chạy hoàn tất; các sự kiện bị bỏ qua không được xử lý lại.

Vì thế **outer complete không nhất thiết nghĩa là output complete ngay**. Nếu một inner không bao giờ hoàn tất, toàn pipeline có thể không hoàn tất. Hãy đặt timeout/chính sách hủy phù hợp khi nguồn bất đồng bộ có khả năng treo.

Khi downstream unsubscribe toàn pipeline (ví dụ component bị hủy), operator hủy các subscription đang được nó quản lý. Hành động đó không bảo đảm hoàn tác side effect đã diễn ra ở server.

### 7.4. Phân biệt `switchMap` với khả năng chống dữ liệu lỗi thời tuyệt đối

`switchMap` đảm bảo subscription cũ không tiếp tục chuyển phát sau lúc nó bị hủy. Nó **không** bảo đảm mọi kết quả quan sát được luôn phản ánh nội dung mới nhất tại chính thời điểm người dùng gõ, nếu còn một lớp debounce trước `switchMap`. Nó cũng không thể “rút lại” một giá trị A đã phát ra trước khi B tới.

Đối với lệnh ghi, nếu request A đã được server nhận nhưng client hủy subscription vì B xuất hiện, server có thể vẫn xử lý A. Việc bảo đảm idempotency, thứ tự ghi và tính nhất quán của dữ liệu là trách nhiệm của thiết kế nghiệp vụ cùng backend.

## 8. Higher-order Observable trong NgRx và kiến trúc trạng thái

Ở một ứng dụng nhiều màn hình, hành động người dùng có thể được biểu diễn bằng **NgRx actions**. Một Effect lắng nghe action có thể trả về một Observable HTTP, rồi ánh xạ phản hồi thành action thành công/thất bại. Lúc đó Effect cũng phải chọn flattening operator có chủ đích.

Ví dụ ý tưởng:

```text
searchChanged ── switchMap ── HTTP search ── searchSucceeded/searchFailed
saveRequested ─ concatMap ─── HTTP save ─── saveSucceeded/saveFailed
loadCards ───── mergeMap ──── HTTP cards ─── cardsLoaded/cardsFailed
submitClicked ─ exhaustMap ── HTTP submit ── submitSucceeded/submitFailed
```

Một Effect tìm kiếm cần kết quả mới nhất có thể dùng `switchMap`; Effect ghi tuần tự có thể dùng `concatMap`. Reducer nhận action kết quả để cập nhật state; selector hoặc Signal Store computed state dẫn xuất dữ liệu hiển thị. Đừng dùng `Subject` trung gian để sao chép selector rồi gọi `subscribe` lồng nhau.

Trong **Signal Store**, các phương thức phản ứng/interop có thể chuyển nguồn Signal thành Observable và áp dụng cùng nguyên tắc chọn operator. Chú ý ranh giới:

- **Signal hoặc Store:** giữ giá trị trạng thái hiện tại, quy tắc cập nhật, các giá trị dẫn xuất.
- **RxJS:** biểu diễn luồng thay đổi theo thời gian, phối hợp các công việc bất đồng bộ và quản lý vòng đời của từng inner.
- **HTTP và tác dụng phụ:** nằm ở lớp service/facade/Effect thích hợp, có hợp đồng lỗi và hủy rõ ràng.

Không cần chuyển mọi giá trị thành Observable bậc cao. Nếu chỉ tính số lượng phần tử từ danh sách đã có, `computed(() => products().length)` hoặc selector thuần rõ nghĩa hơn việc tạo thêm Subject và flattening.

## 9. Kiểm thử chính sách flattening

### 9.1. Kiểm thử `switchMap` bằng thời gian ảo

`TestScheduler` của RxJS cho phép xác định chính xác khi outer phát A/B và khi inner trả kết quả. Ví dụ dưới đây khẳng định A bị hủy trước khi phát dữ liệu, chỉ B còn hiệu lực:

```ts
import { switchMap } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('higher-order search', () => {
  it('chỉ chuyển tiếp kết quả của truy vấn còn hiệu lực', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      // a tại frame 1, b tại frame 4; nguồn ngoài hoàn tất frame 11.
      const keyword$ = hot('-a--b------|', {
        a: 'a',
        b: 'ab'
      });

      // Mỗi HTTP giả mất 4 frame mới phát kết quả.
      const request = (term: string) =>
        cold('----r|', { r: term });

      const results$ = keyword$.pipe(
        switchMap(request)
      );

      // a sẽ phát ở frame 5 nhưng bị hủy ở frame 4.
      // b phát ở frame 8; output hoàn tất cùng outer tại frame 11.
      expectObservable(results$).toBe('--------r--|', {
        r: 'ab'
      });
    });
  });
});
```

Test này giúp xác nhận điều quan trọng nhất: **khi inner A chưa kịp phát trước lúc B đến, downstream không nhìn thấy A**. Nó không cần mock browser hoặc chờ thời gian thực.

### 9.2. Kiểm thử request cũ bị hủy bằng Angular HTTP testing

Ví dụ cho một pipeline tìm kiếm độc lập. Dùng `HttpTestingController` để xem có request nào được tạo và request cũ có bị đánh dấu hủy sau khi từ khóa mới đến.

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { Subject, switchMap } from 'rxjs';

describe('HTTP search switchMap', () => {
  it('hủy subscription request cũ khi từ khóa mới đến', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });

    const http = TestBed.inject(HttpClient);
    const httpMock = TestBed.inject(HttpTestingController);
    const term$ = new Subject<string>();
    const seen: string[] = [];

    const sub = term$.pipe(
      switchMap(term =>
        http.get<{ name: string }>('/api/products', {
          params: { q: term }
        })
      )
    ).subscribe(product => seen.push(product.name));

    term$.next('angular');

    const oldRequest = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'angular'
    );

    term$.next('rxjs');

    expect(oldRequest.cancelled).toBeTrue();

    const newRequest = httpMock.expectOne(request =>
      request.url === '/api/products' &&
      request.params.get('q') === 'rxjs'
    );

    newRequest.flush({ name: 'Sách RxJS' });

    expect(seen).toEqual(['Sách RxJS']);

    sub.unsubscribe();
    httpMock.verify({ ignoreCancelled: true });
  });
});
```

`oldRequest.cancelled` kiểm tra **client đã hủy subscription/request**. Test không chứng minh backend ngoài đời đã dừng xử lý. Để test debounce trong component thật, dùng `fakeAsync`/`tick` hoặc đồng hồ ảo tương đương trước khi khẳng định request mới.

### 9.3. Những tình huống cần kiểm tra cho cả bốn operator

| Kịch bản | `switchMap` | `concatMap` | `mergeMap` | `exhaustMap` |
| --- | --- | --- | --- | --- |
| B đến khi A đang chạy | A bị hủy, xử lý B | B chờ A | A và B có thể cùng chạy | B bị bỏ qua |
| B đến sau khi A hoàn tất | Xử lý B | Xử lý B | Xử lý B | Xử lý B |
| A lỗi, không có `catchError` bên trong | Pipeline lỗi | Pipeline lỗi | Pipeline lỗi | Pipeline lỗi |
| Downstream unsubscribe | Hủy inner hiện tại | Hủy inner hiện tại và bỏ hàng đợi | Hủy inner đang chạy | Hủy inner hiện tại |
| B phát chậm hơn A | Không bảo đảm điều gì khi A đã hoàn tất trước B | Vẫn giữ thứ tự xử lý | Thứ tự kết quả theo thời gian thực | Nếu A đã xong, B được nhận |

Với kiểm thử tích hợp Angular, nên xác nhận **state transition** rõ ràng: `loading → loaded`, `loading → error`, yêu cầu cũ bị hủy/không ghi đè state, và không còn request khi component bị hủy. Nếu dùng NgRx Effect, kiểm tra những action được phát theo từng tình huống thay vì phụ thuộc vào chi tiết nội bộ của operator.

## 10. Lỗi thiết kế thường gặp

1. **Dùng `map` trả HTTP rồi tưởng downstream nhận JSON.** Thực tế nhận `Observable<Observable<T>>`; cần flattening operator thích hợp.
2. **Tạo `subscribe` lồng nhau.** Dễ mất quyền kiểm soát lỗi, vòng đời và kết quả yêu cầu cũ.
3. **Dùng `switchMap` cho mọi tác vụ.** Hợp với kết quả mới nhất, nhưng có thể bỏ dở/làm mất theo dõi các lệnh ghi cần hoàn tất.
4. **Dùng `mergeMap` không giới hạn cho luồng phát nhanh.** Có thể tạo quá nhiều request đồng thời; cân nhắc giới hạn concurrency và chính sách tải.
5. **Dùng `concatMap` với inner không hoàn tất.** Hàng đợi phía sau không có cơ hội được xử lý.
6. **Dùng `exhaustMap` khi sự kiện mới mang thay đổi phải lưu.** Sự kiện trong lúc inner bận bị bỏ qua, không chờ xử lý lại.
7. **Đặt `catchError` ngoài cùng mà vẫn mong input tiếp tục sau lỗi.** Pipeline có thể kết thúc sau fallback; đặt xử lý lỗi trong inner nếu nghiệp vụ muốn tiếp tục nghe.
8. **Nhầm `unsubscribe` với rollback HTTP.** Client ngừng nhận kết quả không có nghĩa server hoàn tác cập nhật.
9. **Quên hủy nguồn ngoài dài hạn.** `valueChanges`, router, timer hoặc DOM event có thể không tự hoàn tất. Dùng `async` pipe, `toSignal` hoặc `takeUntilDestroyed` theo phạm vi sở hữu.
10. **Trộn tác dụng phụ vào `map`/`computed`.** Phép dẫn xuất nên thuần; HTTP và ghi trạng thái có ranh giới rõ, logging chủ đích có thể đặt ở `tap` nhưng không tạo `subscribe` lồng nhau.

## 11. Bài tập tự thực hành

Một ứng dụng Angular quản lý khóa học có bốn thao tác độc lập:

- Ô tìm kiếm: người dùng nhập từ khóa, `GET /api/courses?q=<term>` trả danh sách sau thời gian mạng không biết trước.
- Nút **Lưu bản nháp**: mỗi lần nhấn gửi một thay đổi nội dung; các thay đổi cần được xử lý đúng thứ tự.
- Trang danh mục: cần tải mô tả cho nhiều khóa học độc lập, nhưng chỉ cho phép tối đa 3 request đồng thời.
- Nút **Gửi đăng ký**: trong lúc một request gửi đang xử lý, những lần nhấn lặp không được tạo thêm request.

Yêu cầu thực hiện:

1. Xác định nguồn outer Observable, hàm tạo inner Observable và kiểu dữ liệu mà `map` đơn thuần sẽ sinh ra cho từng thao tác.
2. Chọn **`switchMap`, `concatMap`, `mergeMap` hay `exhaustMap`** cho bốn hành vi. Giải thích điều gì xảy ra nếu một sự kiện B xuất hiện trong lúc inner A vẫn chạy.
3. Viết pipeline tìm kiếm với `debounceTime(250)`, `distinctUntilChanged`, `switchMap` và `catchError` đặt trong request; biểu diễn `loading / loaded / error` để `toSignal` cấp state cho template.
4. Viết pipeline lưu bản nháp tuần tự. Giải thích rủi ro nếu một request không hoàn tất hoặc nếu server đã xử lý nhưng client mất kết nối.
5. Viết test bằng `TestScheduler` cho tìm kiếm A → B, test HTTP cũ bị hủy, và test các lần nhấn gửi trùng bị bỏ qua khi request đầu tiên còn chạy.
6. Nêu trường hợp nào chỉ cần `computed` hoặc NgRx selector vì kết quả đã có thể tính đồng bộ từ state.

**Gợi ý tự đối chiếu:** tìm kiếm chọn `switchMap` vì chỉ kết quả theo từ khóa mới còn giá trị; lưu nháp chọn `concatMap` để giữ thứ tự; tải dữ liệu độc lập chọn `mergeMap(project, 3)` để giới hạn song song; gửi đăng ký chọn `exhaustMap` để bỏ click trong lúc đang bận. Khi một HTTP lỗi, `catchError` trong inner có thể tạo trạng thái lỗi mà không kết thúc luồng sự kiện ngoài. `toSignal` quản lý vòng đời subscription của component; test phải phân biệt yêu cầu cũ bị hủy với việc server thực sự rollback.

## Ghi nhớ

- **Observable bậc cao** phát các Observable khác: `Observable<Observable<T>>`.
- **Flattening** vừa chuyển inner values thành output, vừa quyết định cách đăng ký, giữ, hủy hoặc bỏ qua các inner Observable.
- **`switchMap`** theo tác vụ mới nhất; **`concatMap`** xếp hàng đúng thứ tự; **`mergeMap`** chạy song song; **`exhaustMap`** bỏ sự kiện mới khi đang bận.
- Trong Angular, **Signals/NgRx** giữ trạng thái và giá trị dẫn xuất; **RxJS** xử lý luồng bất đồng bộ; `toSignal` hoặc các cơ chế quản lý vòng đời giúp dọn subscription.
- Đặt xử lý lỗi, cancellation và test theo **ngữ nghĩa nghiệp vụ** của từng tác vụ. Đây là yếu tố quyết định một hệ thống Reactive Programming có nhất quán và dễ kiểm soát hay không.
