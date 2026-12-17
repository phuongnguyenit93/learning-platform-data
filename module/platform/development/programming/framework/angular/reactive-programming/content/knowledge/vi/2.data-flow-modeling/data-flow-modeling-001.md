# Xác định nguồn từ người dùng, HTTP, router, timer và kho trạng thái

## Mục tiêu học tập

Trong **Angular Reactive Programming**, dữ liệu có thể thay đổi vì người dùng nhập liệu, máy chủ trả kết quả, URL chuyển sang trang khác, đồng hồ đến kỳ làm mới hoặc một phần của ứng dụng cập nhật trạng thái. Trước khi chọn **Signals**, **RxJS** hay **NgRx**, cần trả lời câu hỏi nền tảng: *điều gì tạo ra giá trị mới, ai sở hữu giá trị đó và điều gì phải xảy ra khi nó thay đổi?*

Sau bài này, bạn có thể:

- Nhận diện năm nhóm nguồn: **người dùng**, **HTTP**, **router**, **timer** và **kho trạng thái**; phân biệt nguồn phát sự kiện với nguồn biểu diễn trạng thái hiện tại.
- Mô tả thời điểm phát giá trị, giá trị khởi đầu, thời gian tồn tại và cách dừng lắng nghe của từng nguồn.
- Thiết kế một luồng kết hợp dữ liệu đồng bộ và bất đồng bộ, giữ rõ nguồn sự thật cho từng giá trị.
- Dùng `switchMap` để loại bỏ kết quả HTTP đã lỗi thời, đưa trạng thái tải vào Signal, và kiểm tra các chuyển đổi trạng thái quan trọng.

## 1. Nguồn dữ liệu là gì?

Trong lập trình phản ứng, **nguồn (source)** là đối tượng cung cấp những giá trị mà ứng dụng cần theo dõi. Giá trị có thể đến một lần hoặc nhiều lần, và có thể sẵn ngay lúc đọc hoặc chỉ xuất hiện trong tương lai.

Ví dụ, trên trang `/products?category=books`:

- Người dùng nhập `angular` vào ô tìm kiếm: phát sinh một **sự kiện thay đổi đầu vào**.
- Router cung cấp `category=books`: đó là **ngữ cảnh điều hướng hiện tại**.
- Ứng dụng gửi `GET /api/products?term=angular&category=books`: **HTTP** trả danh sách hoặc lỗi.
- Cứ 60 giây, **timer** yêu cầu làm mới dữ liệu.
- Người dùng đánh dấu một sản phẩm là yêu thích: **kho trạng thái** ghi nhận lựa chọn mới.

Năm nguồn này khác nhau về ý nghĩa. Việc gộp chúng vào một luồng chỉ đúng khi ta xác định rõ đâu là **tham số truy vấn**, đâu là **tín hiệu kích hoạt tải lại**, đâu là **kết quả tải**, và đâu là **trạng thái dùng để hiển thị**.

Một mô hình hữu ích là:

```text
Nguồn → chuẩn hóa/biến đổi → kết hợp → xử lý bất đồng bộ → trạng thái hiển thị
          (map, debounce)  (combineLatest)   (switchMap)       (Signal)
```

**Sự kiện** trả lời “điều gì vừa xảy ra?” (ví dụ bấm nút tải lại). **Trạng thái** trả lời “giá trị hiện tại là gì?” (ví dụ bộ lọc, danh sách, tập ID yêu thích). Không nên lưu mỗi lần bấm “Tải lại” thành một thuộc tính trạng thái chỉ để kích hoạt HTTP; dùng một nguồn sự kiện sẽ diễn đạt đúng ý định hơn.

## 2. Bản đồ năm nhóm nguồn

| Nguồn | API Angular/RxJS thường gặp | Đặc điểm phát giá trị | Điều cần chú ý |
| --- | --- | --- | --- |
| **Người dùng** | `FormControl.valueChanges`, sự kiện `(click)`, `fromEvent` | Phát khi có tương tác; `valueChanges` thường không tự phát giá trị hiện tại khi đăng ký | Cần `startWith(control.value)` nếu phải đọc giá trị ban đầu; có thể `debounceTime` khi nhập tìm kiếm |
| **HTTP** | `HttpClient.get/post/...` | Observable HTTP thông thường là **cold**: mỗi lần đăng ký bắt đầu một yêu cầu; thường phát phản hồi một lần rồi hoàn tất | Xử lý `loading/error/success`, tránh yêu cầu trùng; hủy đăng ký khi kết quả cũ không còn cần |
| **Router** | `ActivatedRoute.paramMap`, `queryParamMap`, `data`, `Router.events` | Phát theo thay đổi điều hướng hoặc dữ liệu tuyến; `snapshot` chỉ là ảnh chụp tại thời điểm đọc | Phân biệt tham số đường dẫn với query string; đăng ký luồng khi component có thể được tái sử dụng |
| **Timer** | `timer(0, period)`, `interval(period)` | Phát theo lịch do ứng dụng tạo; thường chạy lặp đến khi hủy đăng ký | Timer chỉ là tín hiệu cần kiểm tra/làm mới, không tự có dữ liệu server; tránh timer tồn tại sau khi màn hình bị hủy |
| **Kho trạng thái** | `signal()`, `computed()`, NgRx `store.select(...)`, NgRx Signal Store | Biểu diễn trạng thái hiện tại, có thể phát thay đổi nhiều lần và được nhiều nơi cùng đọc | Chọn nơi sở hữu trạng thái, cập nhật theo cách bất biến; không tạo hai nguồn sự thật độc lập |

### 2.1. Người dùng: sự kiện và giá trị biểu mẫu

`valueChanges` phát sau khi giá trị `FormControl` thay đổi, nhưng **không tự phát ngay giá trị đang có** cho người mới đăng ký. Nếu giao diện phải tải kết quả ngay cả khi người dùng chưa gõ, bổ sung giá trị đầu:

```ts
const term$ = keywordControl.valueChanges.pipe(
  startWith(keywordControl.value),
  map(value => value.trim()),
  debounceTime(300),
  distinctUntilChanged()
);
```

`debounceTime(300)` chỉ phát sau 300 ms không có giá trị mới, phù hợp ô tìm kiếm. Không tự động áp dụng debounce cho mọi sự kiện: nút xác nhận, chọn mục hoặc hành động khẩn cần chính sách riêng.

Một sự kiện `(click)` có thể gọi hàm cập nhật Signal hoặc đẩy vào `Subject<void>`. Dùng Signal khi cần **lưu giá trị hiện tại**; dùng `Subject` khi chỉ cần **thông báo đã có một hành động**.

### 2.2. HTTP: phản hồi là dữ liệu đến sau một yêu cầu

`HttpClient.get<Product[]>('/api/products')` **mô tả** một yêu cầu. Với Observable HTTP thông thường, khi có người đăng ký, yêu cầu mới thực sự được thực hiện; hai đăng ký độc lập có thể tạo hai yêu cầu.

```ts
const products$ = http.get<Product[]>('/api/products');
```

Phản hồi HTTP là nguồn dữ liệu **bất đồng bộ có điểm kết thúc**. Nguồn kích hoạt HTTP có thể đến từ thay đổi bộ lọc, router, timer hoặc nút tải lại. Vì vậy cần phân biệt:

1. **Nguồn điều kiện**: `term`, `category`.
2. **Nguồn kích hoạt**: bắt đầu tải, làm mới định kỳ, bấm “Tải lại”.
3. **Nguồn kết quả**: danh sách sản phẩm hoặc lỗi từ HTTP.

Khi truy vấn mới khiến kết quả cũ không còn hợp lệ, `switchMap` hủy đăng ký HTTP đang chạy trước đó và chỉ giữ kết quả của yêu cầu đang được quan tâm. Việc hủy đăng ký thường cho phép Angular hủy yêu cầu mạng đang chờ; tuy nhiên **không đảm bảo máy chủ đã hoàn tác công việc**. Không dùng `switchMap` để xử lý những thao tác ghi bắt buộc thực hiện đầy đủ theo thứ tự.

### 2.3. Router: URL mang ngữ cảnh có thể chia sẻ

Hai dạng tham số thường gặp:

```text
/products/42                  → paramMap.get('id') === '42'
/products?category=books     → queryParamMap.get('category') === 'books'
```

Ví dụ lắng nghe query string:

```ts
const category$ = route.queryParamMap.pipe(
  map(params => params.get('category') ?? 'all'),
  distinctUntilChanged()
);
```

Dùng `route.snapshot.queryParamMap.get('category')` nếu chỉ cần một lần đọc tại thời điểm hiện tại. Dùng `queryParamMap` khi điều hướng trong lúc component vẫn tồn tại phải kéo theo dữ liệu mới. Với bộ lọc cần lưu trên URL để có thể chia sẻ liên kết, router nên là **nguồn sự thật** của bộ lọc đó; tránh giữ một bản sao độc lập không được đồng bộ.

### 2.4. Timer: phát nhịp, không phát dữ liệu nghiệp vụ

`timer(0, 60_000)` phát lần đầu gần như ngay lập tức, sau đó mỗi khoảng 60 giây; `interval(60_000)` chờ một chu kỳ mới phát lần đầu. Cả hai đều phù hợp với việc thông báo “đã đến lúc thử tải lại”.

```ts
const refreshTick$ = timer(0, 60_000);
```

Timer không thay thế cơ chế đồng bộ dữ liệu thời gian thực như WebSocket hoặc server-sent events. Lịch của timer cũng có thể bị trì hoãn khi trình duyệt tiết kiệm tài nguyên; không nên dùng nó làm đồng hồ bảo đảm chính xác tuyệt đối.

### 2.5. Kho trạng thái: nơi lưu giá trị hiện tại

Một Signal có thể giữ trạng thái cục bộ:

```ts
const favoriteIds = signal<ReadonlySet<string>>(new Set());

favoriteIds.update(previous => {
  const next = new Set(previous);
  next.add('p-42');
  return next;
});
```

Tạo `Set` mới để tham chiếu thay đổi và các `computed` phụ thuộc có thể cập nhật. `computed()` tạo **giá trị suy ra** và không nên phát sinh HTTP hoặc các tác dụng phụ trong hàm tính toán.

Khi trạng thái được chia sẻ giữa nhiều màn hình, có thể sử dụng **NgRx Store** hoặc **NgRx Signal Store**. Với NgRx Store, `store.select(selectFavoriteIds)` cung cấp luồng giá trị được chọn từ kho; một `action` biểu diễn sự kiện đã xảy ra, trong khi selector biểu diễn **trạng thái hiện tại**. Lựa chọn thư viện phụ thuộc phạm vi chia sẻ, độ phức tạp cập nhật và yêu cầu kiểm thử; không cần tạo global store cho mọi biến nhập liệu ngắn hạn.

## 3. Phân loại trước khi ghép luồng

Trước khi viết `combineLatest`, `switchMap` hoặc `effect`, hãy ghi cho mỗi nguồn sáu thuộc tính:

| Câu hỏi | Ví dụ cần trả lời |
| --- | --- |
| **Ai tạo giá trị?** | Người dùng nhập, router điều hướng, server trả HTTP, timer phát nhịp, store nhận cập nhật |
| **Giá trị đại diện điều gì?** | Tham số tìm kiếm, yêu cầu tải lại, dữ liệu trả về, hay trạng thái yêu thích |
| **Có giá trị khởi đầu không?** | `FormControl.value`, tham số URL hiện tại, Signal hiện tại; HTTP thì chờ phản hồi |
| **Có thể phát lại không?** | `valueChanges` nhiều lần; HTTP thông thường một lần; timer vô hạn |
| **Ai sở hữu và dừng việc theo dõi?** | Component, service, router, hoặc store toàn ứng dụng; hủy đăng ký khi hết vòng đời |
| **Giá trị mới ảnh hưởng yêu cầu cũ thế nào?** | Hủy kết quả tìm kiếm cũ, xếp hàng ghi dữ liệu, bỏ lần bấm lặp, hay xử lý song song |

**Quy tắc chọn toán tử theo ý nghĩa hành động:**

| Toán tử | Khi nào phù hợp | Ví dụ |
| --- | --- | --- |
| `switchMap` | Chỉ kết quả của điều kiện **mới nhất** còn giá trị | Tìm kiếm, đổi danh mục, tải lại danh sách |
| `concatMap` | Phải xử lý **lần lượt, đúng thứ tự** | Gửi các thay đổi cần ghi tuần tự |
| `exhaustMap` | Bỏ yêu cầu mới khi một yêu cầu đang xử lý | Chặn bấm gửi biểu mẫu liên tục |
| `mergeMap` | Cho phép xử lý **đồng thời** | Tải nhiều tài nguyên độc lập |

`combineLatest` phù hợp khi phải tính lại **trạng thái đầu vào** từ những giá trị mới nhất của nhiều nguồn. Nó chỉ bắt đầu phát khi *mọi* nguồn thành phần đã có ít nhất một giá trị; bởi vậy `startWith` thường cần cho `valueChanges`. Với sự kiện “Tải lại”, `merge` các trigger và khởi động HTTP phù hợp hơn việc coi số lần bấm là một bộ lọc.

## 4. Ví dụ xuyên suốt: trang tìm kiếm sản phẩm

Yêu cầu của màn hình:

- Lọc theo **từ khóa nhập** và **danh mục trên URL**.
- Tải từ HTTP ngay khi có đủ điều kiện, làm mới mỗi 60 giây và cho phép bấm “Tải lại”.
- Khi truy vấn hoặc lần làm mới mới xuất hiện, không hiển thị phản hồi lỗi thời.
- Lưu **ID yêu thích** ở trạng thái cục bộ; việc chọn yêu thích chỉ cập nhật cách hiển thị, không tự gửi lại yêu cầu tìm kiếm.
- Hiển thị rõ `loading`, `loaded` và `error`.

```mermaid
flowchart LR
    U["Người dùng: FormControl.valueChanges"] --> Q["query$: từ khóa + danh mục"]
    R["Router: queryParamMap"] --> Q
    Q --> C["Chu kỳ tải theo truy vấn"]
    T["timer(0, 60_000)"] --> C
    B["Người dùng: nút Tải lại"] --> C
    C --> H["switchMap: HTTP GET"]
    H --> L["LoadState: loading / loaded / error"]
    L --> S["toSignal"]
    K["Kho trạng thái: favoriteIds Signal"] --> V["computed: sản phẩm hiển thị"]
    S --> V
    V --> UI["Template"]
```

### 4.1. Mã component minh họa

Ví dụ dùng **Angular 17+**, Reactive Forms, `HttpClient`, Signals và RxJS. Giả định backend có endpoint `GET /api/products` nhận hai query parameter `term` và `category`, trả về mảng sản phẩm. Ứng dụng cần cấu hình `provideHttpClient()` và router ở tầng bootstrap. Đây là API minh họa, cần điều chỉnh đường dẫn và kiểu dữ liệu cho backend thực tế.

```ts
import { Component, computed, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  combineLatest,
  debounceTime,
  distinctUntilChanged,
  map,
  merge,
  of,
  startWith,
  Subject,
  switchMap,
  timer
} from 'rxjs';

interface Product {
  id: string;
  name: string;
  category: string;
}

type LoadState =
  | { kind: 'loading'; products: Product[]; error: null }
  | { kind: 'loaded'; products: Product[]; error: null }
  | { kind: 'error'; products: Product[]; error: string };

@Component({
  selector: 'app-product-browser',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm sản phẩm
      <input [formControl]="keyword" placeholder="Nhập từ khóa" />
    </label>
    <button type="button" (click)="refresh()">Tải lại</button>

    @if (load().kind === 'loading') {
      <p>Đang tải sản phẩm...</p>
    }
    @if (load().kind === 'error') {
      <p role="alert">{{ load().error }}</p>
    }

    <ul>
      @for (product of visibleProducts(); track product.id) {
        <li>
          {{ product.name }} ({{ product.category }})
          <button type="button" (click)="toggleFavorite(product.id)">
            {{ product.isFavorite ? 'Bỏ yêu thích' : 'Yêu thích' }}
          </button>
        </li>
      } @empty {
        @if (load().kind === 'loaded') {
          <li>Không tìm thấy sản phẩm.</li>
        }
      }
    </ul>
  `
})
export class ProductBrowserComponent {
  private readonly http = inject(HttpClient);
  private readonly route = inject(ActivatedRoute);

  readonly keyword = new FormControl('', { nonNullable: true });
  private readonly refreshClicks = new Subject<void>();

  // Kho trạng thái cục bộ: thay bằng NgRx selector nếu cần chia sẻ toàn app.
  readonly favoriteIds = signal<ReadonlySet<string>>(new Set());

  // Nguồn giá trị: từ khóa do người dùng nhập + category do URL sở hữu.
  private readonly query$ = combineLatest([
    this.keyword.valueChanges.pipe(
      startWith(this.keyword.value),
      map(value => value.trim()),
      debounceTime(300),
      distinctUntilChanged()
    ),
    this.route.queryParamMap.pipe(
      map(params => params.get('category') ?? 'all'),
      distinctUntilChanged()
    )
  ]).pipe(
    map(([term, category]) => ({ term, category })),
    distinctUntilChanged(
      (a, b) => a.term === b.term && a.category === b.category
    )
  );

  // Mỗi query mở một chu kỳ làm mới riêng. Query mới dừng chu kỳ cũ.
  private readonly load$ = this.query$.pipe(
    switchMap(query =>
      merge(timer(0, 60_000), this.refreshClicks).pipe(
        // Nhịp mới hoặc click mới thay thế lần HTTP còn chờ.
        switchMap(() =>
          this.http.get<Product[]>('/api/products', { params: query }).pipe(
            map((products): LoadState => ({
              kind: 'loaded',
              products,
              error: null
            })),
            startWith({
              kind: 'loading',
              products: [],
              error: null
            } as LoadState),
            // Bắt lỗi bên trong: timer và các lần tải tiếp theo vẫn hoạt động.
            catchError(() => of({
              kind: 'error',
              products: [],
              error: 'Không thể tải sản phẩm. Hãy thử lại.'
            } as LoadState))
          )
        )
      )
    )
  );

  // toSignal đăng ký Observable trong injection context của component
  // và tự dọn đăng ký khi component bị hủy.
  readonly load = toSignal(this.load$, {
    initialValue: {
      kind: 'loading',
      products: [],
      error: null
    } as LoadState
  });

  // Dữ liệu HTTP và trạng thái yêu thích gặp nhau ở lớp hiển thị.
  readonly visibleProducts = computed(() => {
    const ids = this.favoriteIds();
    return this.load().products.map(product => ({
      ...product,
      isFavorite: ids.has(product.id)
    }));
  });

  refresh(): void {
    this.refreshClicks.next();
  }

  toggleFavorite(id: string): void {
    this.favoriteIds.update(previous => {
      const next = new Set(previous);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }
}
```

Điểm cần quan sát trong ví dụ:

1. **Từ khóa** và **category** là những giá trị phải kết hợp. `startWith` cho từ khóa mặc định; `queryParamMap` đưa category hiện tại vào luồng. `distinctUntilChanged` loại phát lại khi hai tham số không đổi.
2. **Timer** và **nút Tải lại** là các sự kiện làm mới. `timer(0, 60_000)` phát ngay một nhịp khi truy vấn mới được thiết lập. `merge` cho phép một trong hai nguồn yêu cầu tải HTTP.
3. **`switchMap` ngoài** hủy chu kỳ timer và yêu cầu còn chờ khi truy vấn đổi. **`switchMap` trong** thay thế yêu cầu còn chờ khi có nhịp làm mới hoặc click mới.
4. **HTTP** được ánh xạ thành `LoadState`; `startWith` báo đang tải và `catchError` biến lỗi thành trạng thái để luồng làm mới vẫn tiếp tục.
5. **`toSignal`** đưa trạng thái bất đồng bộ vào template. **`favoriteIds`** được đọc trực tiếp trong `computed` để thay đổi nút yêu thích mà không phát thêm HTTP.

Trong ví dụ, khi bắt đầu tải mới danh sách cũ được xóa. Với ứng dụng muốn giữ dữ liệu cũ trong lúc tải, có thể thiết kế `LoadState` có thêm `refreshing` và giữ `products` trước đó; đó là quyết định trải nghiệm người dùng, không phải đặc tính bắt buộc của HTTP.

### 4.2. Trình tự sự kiện cần hiểu

Giả sử đang mở `/products?category=books`:

| Thời điểm | Nguồn phát | Hành vi mong đợi |
| --- | --- | --- |
| Mở màn hình | Router + giá trị đầu của FormControl + nhịp timer đầu tiên | Gửi HTTP cho `category=books`, `term=''` |
| Gõ `ang` rồi nhanh chóng gõ `angular` | Người dùng | Sau thời gian debounce, chỉ truy vấn cuối phát; lần tải cũ bị thay thế |
| Bấm “Tải lại” khi HTTP chưa trả | Người dùng | Hủy đăng ký yêu cầu đang chờ; bắt đầu một lần tải mới cho cùng bộ lọc |
| Chọn “Yêu thích” | Kho trạng thái Signal | `visibleProducts` tính lại; không gửi HTTP |
| Chuyển sang `?category=tools` | Router | Ngừng chu kỳ tải danh mục cũ, chạy chu kỳ mới cho `tools` |
| Đến nhịp 60 giây | Timer | Tải lại với bộ lọc hiện tại; nếu yêu cầu trước còn chờ, nó bị thay thế |
| Server trả lỗi | HTTP | Chuyển sang `error`; lần bấm hoặc timer sau vẫn có thể tải lại |

Lưu ý: debounce có nghĩa là truy vấn mới chỉ được phát **sau khi hết khoảng chờ**. Trong khoảng đó, yêu cầu cũ có thể vẫn chạy; khi truy vấn mới phát, `switchMap` mới thay thế nó. Nếu yêu cầu sản phẩm cần hủy *ngay khi gõ phím*, phải thiết kế thêm luồng hủy theo sự kiện nhập thô, thay vì mặc định debounce đã hủy ngay.

## 5. Vòng đời, chia sẻ kết quả và ranh giới đồng bộ/bất đồng bộ

**Vòng đời đăng ký.** `HttpClient` thường tự hoàn tất sau một phản hồi, nhưng `valueChanges`, `queryParamMap`, `timer` và selector của store có thể tiếp tục phát. Trong ví dụ, `toSignal` quản lý đăng ký của toàn chuỗi theo vòng đời component. Nếu phải tự `subscribe` cho tác dụng phụ, dùng `takeUntilDestroyed()` trong injection context thích hợp hoặc chiến lược hủy tương đương; không tạo các `subscribe` lồng nhau trong handler.

**Chia sẻ HTTP.** Vì Observable HTTP thường cold, hai nơi cùng `subscribe` có thể gửi hai yêu cầu. Nếu thật sự có nhiều người tiêu thụ cùng một luồng, cân nhắc `shareReplay({ bufferSize: 1, refCount: true })` và xác định rõ thời điểm dữ liệu cần hết hiệu lực. Không mặc định cache vô hạn một dữ liệu thường xuyên thay đổi.

**Chuyển giữa RxJS và Signals.** Observable phù hợp với sự kiện nhiều thời điểm, debounce, kết hợp và hủy tác vụ bất đồng bộ. Signal phù hợp với trạng thái hiện tại và phép tính đồng bộ cho template. `toSignal(observable$, { initialValue })` tạo cầu nối từ luồng bất đồng bộ sang trạng thái đọc đồng bộ; `toObservable(mySignal)` dùng khi thay đổi Signal cần tham gia các toán tử RxJS. Không tạo chuyển đổi hai chiều giữa hai nguồn độc lập mà không có quy tắc sở hữu giá trị.

**Kết hợp với NgRx.** Khi thay `favoriteIds` bằng trạng thái dùng chung, một component có thể chọn `store.select(selectFavoriteIds)` và đưa nó vào `toSignal`, hoặc đọc state từ NgRx Signal Store. HTTP có thể được quản lý tại facade/effect thay vì ngay component khi nhiều màn hình cần cùng cơ chế tải. Dù dùng cách nào, giữ rõ: **router sở hữu category trong URL, form sở hữu từ khóa tạm thời, HTTP sở hữu phản hồi, store sở hữu yêu thích**.

## 6. Kiểm thử luồng và chuyển đổi trạng thái

Các tình huống tối thiểu cần kiểm tra:

| Kịch bản | Đầu vào giả lập | Điều cần xác nhận |
| --- | --- | --- |
| Giá trị đầu | FormControl rỗng; URL có `category=books` | Có một lần tải sau khi hai nguồn điều kiện đã có giá trị |
| Nhập nhanh | `a` → `an` → `angular` trong khoảng dưới 300 ms | Không tạo yêu cầu cho từng phím; dùng từ khóa cuối sau debounce |
| Thay truy vấn | HTTP A chậm; router hoặc từ khóa chuyển sang B | Kết quả A không ghi đè dữ liệu B |
| Tải lại | Click hoặc nhịp timer trong lúc request còn chạy | Chỉ kết quả của lần tải đang được quan tâm hiển thị |
| HTTP lỗi rồi phục hồi | Lần đầu lỗi; lần sau thành công | Có `error` rõ ràng, rồi chuyển sang `loaded`; luồng ngoài không chết |
| Đổi yêu thích | Toggle một ID | View cập nhật mà số lần gọi HTTP không đổi |
| Hủy component | Điều hướng ra khỏi màn hình | Không còn đăng ký timer/HTTP từ component |

Có thể dùng **RxJS TestScheduler** để kiểm chứng chính sách “chỉ giữ kết quả mới nhất” bằng thời gian ảo. Ví dụ độc lập sau thể hiện `switchMap` hủy yêu cầu `a` trước khi nó có cơ hội trả dữ liệu:

```ts
import { TestScheduler } from 'rxjs/testing';
import { switchMap } from 'rxjs';

const scheduler = new TestScheduler((actual, expected) => {
  expect(actual).toEqual(expected);
});

scheduler.run(({ hot, cold, expectObservable }) => {
  const query$ = hot('a--b----|', { a: 'a', b: 'ab' });
  const request = (query: string) => cold('----r|', { r: query });

  const result$ = query$.pipe(switchMap(request));

  // Yêu cầu 'a' bị hủy trước lúc trả; chỉ 'ab' được phát.
  expectObservable(result$).toBe('-------r|', { r: 'ab' });
});
```

Với Angular, có thể dùng `HttpTestingController` hoặc phương tiện kiểm thử HTTP tương ứng để xác nhận đúng tham số `term/category`, trạng thái `loading/error/loaded` và hành vi hủy các yêu cầu còn chờ. Giả lập thời gian khi kiểm tra debounce/timer, tránh để test thật chờ 60 giây.

## 7. Lỗi thiết kế thường gặp

- **Đọc `route.snapshot` một lần nhưng mong dữ liệu đổi khi URL đổi:** chuyển sang `paramMap` hoặc `queryParamMap` nếu component tiếp tục tồn tại.
- **Không có giá trị ban đầu cho form:** `combineLatest` đợi mãi cho đến khi người dùng nhập; thêm `startWith` khi cần phát lúc khởi tạo.
- **`subscribe` lồng nhau:** mỗi thay đổi có thể tạo đăng ký HTTP tồn tại riêng, dẫn đến kết quả cũ ghi đè; mô hình hóa bằng toán tử ánh xạ phù hợp.
- **Bắt lỗi ở ngoài cùng của luồng dài hạn:** một HTTP lỗi có thể kết thúc toàn chuỗi timer và nhập liệu; bắt lỗi bên trong yêu cầu nếu muốn lần tải tiếp theo vẫn hoạt động.
- **Dùng cùng một trạng thái làm cả dữ liệu và lệnh:** ví dụ tăng `refreshCount` trong store chỉ để tải lại; hãy cân nhắc nguồn sự kiện làm mới riêng.
- **Biến một giá trị thành nhiều nguồn sự thật:** vừa giữ category ở URL, vừa ở Signal không đồng bộ; xác định nơi sở hữu và cách suy ra nơi còn lại.
- **Quên vòng đời timer hoặc phát HTTP từ `computed`:** timer phải được dọn đăng ký; `computed` chỉ thực hiện tính toán không có tác dụng phụ.

## 8. Bài tập tự áp dụng

Xây dựng trang quản lý công việc với năm nguồn: ô tìm theo tên, `?status=open` trên URL, `GET /api/tasks`, một timer làm mới mỗi 30 giây và Signal hoặc NgRx lưu các ID đã ghim.

1. Viết bảng phân loại cho từng nguồn: giá trị hay sự kiện, có giá trị ban đầu hay không, phạm vi sở hữu, khi nào kết thúc.
2. Vẽ sơ đồ cho thấy luồng nào tạo tham số HTTP, luồng nào chỉ kích hoạt tải lại và luồng nào chỉ ảnh hưởng việc hiển thị ghim.
3. Chọn toán tử khi đổi `status` trong lúc HTTP còn chờ, và nêu lý do không nên dùng cùng chính sách đó cho mọi thao tác ghi dữ liệu.
4. Đề xuất bốn test: nhập nhanh, đổi URL, HTTP lỗi rồi tải lại, và đổi trạng thái ghim không phát thêm HTTP.

**Gợi ý tự đối chiếu:** tên tìm kiếm và `status` là hai giá trị đầu vào; `timer` là trigger; HTTP trả dữ liệu hoặc lỗi; kho trạng thái giữ ID ghim. `combineLatest` tính tham số truy vấn mới nhất, `switchMap` thích hợp cho danh sách tìm kiếm cần loại kết quả cũ. Đổi ID ghim chỉ làm thay đổi phép tính hiển thị. Nếu một thao tác ghi phải hoàn thành theo thứ tự, hãy cân nhắc `concatMap` hoặc chính sách nghiệp vụ tương ứng.

## Ghi nhớ

Khi nhìn vào một luồng dữ liệu Angular, trước tiên hãy hỏi **nguồn nào phát giá trị**, **giá trị đó có ý nghĩa gì**, **ai sở hữu nó**, **nó sống bao lâu** và **giá trị mới phải xử lý tác vụ cũ ra sao**. Trả lời được năm câu hỏi này sẽ giúp chọn đúng Signals, RxJS và NgRx, đồng thời tránh lỗi trạng thái lệch nhau, request trùng, phản hồi lỗi thời và đăng ký không được hủy.
