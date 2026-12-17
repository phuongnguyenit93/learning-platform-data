# Bọc nguồn Observable bằng rxResource và kiểm tra lúc luồng cũ bị hủy đăng ký

Khi xây dựng màn hình Angular, chúng ta thường có một **Signal chứa tham số hiện tại** (mã sản phẩm, từ khóa, bộ lọc) và một **Observable chứa kết quả bất đồng bộ** (HTTP response, dữ liệu SDK hoặc luồng cập nhật). Nếu chỉ dùng `subscribe()` rồi `set()` thủ công, developer phải giải quyết nhiều việc: request nào còn hợp lệ, trạng thái loading/error ra sao, khi đổi tham số có hủy request cũ không và ai dọn subscription khi màn hình biến mất.

**`rxResource`** của Angular kết nối hai mô hình: khai báo **tham số phản ứng** bằng Signals và cung cấp **Observable cho từng lượt tải** qua hàm `stream`. Resource quản lý subscription vào luồng tương ứng với lượt tải hiện hành. Khi tham số đổi và lượt tải mới thay thế lượt cũ, luồng cũ được **unsubscribe**, cho phép Observable thực hiện teardown.

Bài thuộc chương **Tải dữ liệu với Signals** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện bằng Angular Signals, RxJS và NgRx; xử lý dữ liệu đồng bộ/bất đồng bộ, hủy yêu cầu lỗi thời, quản lý đăng ký và kiểm thử các chuyển trạng thái. Trọng tâm không chỉ là cú pháp `rxResource`, mà là **chứng minh đúng thời điểm inner Observable được đăng ký và hủy đăng ký**.

> **Lưu ý phiên bản:** API resource và `rxResource` đã phát triển qua các phiên bản Angular, trong đó tên cấu hình tham số có thể khác (ví dụ tài liệu cũ dùng `request`, phiên bản mới dùng `params`). Bài sử dụng cú pháp `params`/`stream` của API Angular hiện đại. Khi áp dụng, đối chiếu version Angular của dự án và trạng thái ổn định/experimental của API phiên bản ấy; không sao chép máy móc ví dụ giữa các major version.

## Mục tiêu học tập

Hoàn thành bài, bạn có thể:

- Mô tả `rxResource` nhận **tham số qua Signal**, tạo Observable qua `stream` và cung cấp các Signal biểu diễn `value`, `status`, `isLoading`, `error`.
- Phân biệt **Observable cold được subscribe**, **hủy đăng ký qua teardown** và **request thật sự bị máy chủ hủy**.
- Dự đoán khi nào luồng cũ bị unsubscribe: **tham số đổi**, **reload**, **chuyển về trạng thái không có params**, **resource/owner bị hủy**.
- Viết component đọc HTTP bằng `rxResource`, xử lý tình huống chưa có tham số, dữ liệu rỗng, loading và error.
- Dùng `finalize`, teardown của `new Observable` và `HttpTestingController` để kiểm tra chính xác **subscription đã được giải phóng**.
- Tránh làm mất cơ chế hủy bằng việc chia sẻ hoặc cache Observable không phù hợp, tạo side effect ngoài subscription hay lưu tham số sai phạm vi.
- Phân biệt `rxResource` với `toSignal` + `switchMap`, `AsyncPipe` và xử lý **command ghi** bằng event stream/NgRx Effects.
- Viết kiểm thử nhiều lượt tải, hủy khi đổi tham số, không chạy khi params là `undefined`, reload cùng tham số và cleanup khi component destroy.

## 1. Bài toán: response cũ về sau response mới

Giả sử trang chi tiết sản phẩm đang chọn ID `A`. Người dùng bấm sang `B` trước khi HTTP cho `A` hoàn tất.

~~~text
Thời điểm:    t0          t1                t2             t3
Người dùng:   chọn A      chọn B
HTTP A:       bắt đầu ------------------------------- trả về chậm
HTTP B:                   bắt đầu --------- trả về sớm

Nếu subscribe độc lập:
  t2: UI hiển thị B
  t3: UI bị ghi đè bởi A  <-- lỗi dữ liệu lỗi thời

Với chính sách latest-only:
  t1: subscription A được hủy khi B thay A
  t2: UI nhận B
  t3: response của A không cập nhật UI
~~~

Đối với **GET chỉ cần dữ liệu mới nhất**, chúng ta muốn một chính sách tương đương `switchMap`: khi tham số thay đổi, subscription vào công việc cũ không còn được sử dụng.

`rxResource` cung cấp mô hình khai báo để thể hiện ý định ấy: **Signal quyết định tham số hiện hành**, còn **stream Observable** cung cấp dữ liệu cho request tương ứng. Nhưng phải phân biệt hai tầng:

- **Hủy đăng ký (unsubscribe):** observer của resource không nhận emission từ inner cũ; teardown của Observable cũ được gọi.
- **Hủy công việc thực tế:** phụ thuộc vào nguồn. `HttpClient` thường hủy request phía client khi unsubscribe, nhưng server có thể đã nhận và xử lý. Một Promise đã chạy hoặc một SDK không có API hủy có thể tiếp tục hoạt động dù subscriber không còn nhận kết quả.

## 2. Giải phẫu một `rxResource`

Mẫu cơ bản:

~~~ts
import { signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

const productId = signal('p-1');

// Trong injection context Angular có service productApi:
const product = rxResource({
  params: () => productId(),
  stream: ({ params }) => productApi.getById(params),
});
~~~

Giải thích:

1. `productId` là state đầu vào, được cập nhật qua `set`/`update`.
2. `params` là một phép tính phản ứng đọc Signal; nó định nghĩa tham số của **lượt tải được yêu cầu**.
3. `stream` được Angular sử dụng để tạo một **Observable** ứng với lượt tải và tham số ấy.
4. Khi resource thực hiện lượt tải, nó subscribe vào Observable từ `stream`; khi lượt tải bị thay thế/hủy, subscription cũ được giải phóng.
5. `product` là một resource có API đọc state, không phải `Observable<Product>` thuần.

### 2.1. Ba đối tượng không nên nhầm

| Đối tượng | Ví dụ | Vai trò |
| --- | --- | --- |
| **Signal tham số** | `productId()` | Giá trị ID hiện hành |
| **Observable của một lượt tải** | `http.get('/api/...')` | Công việc bất đồng bộ và teardown |
| **Resource** | `product.value()`, `product.isLoading()` | Trạng thái phản ứng của công việc đang được quản lý |

Một resource có thể trải qua **nhiều lượt tải** trong cùng vòng đời: ID A → ID B → reload B → ID C. Vì thế, **một resource không đồng nghĩa một HTTP request**. Mỗi lượt có thể tạo một Observable/HTTP subscription mới.

### 2.2. Tên cấu hình quan trọng

Trong cú pháp minh họa ở bài:

~~~ts
rxResource({
  params: () => selectedId(),
  stream: ({ params }) => api.load(params),
});
~~~

- `params()` **không phải lệnh gọi HTTP**; đây là cách mô tả input phản ứng.
- `stream({ params, ... })` **không nên tự subscribe**. Nó **trả về Observable** để resource quyết định lúc đăng ký và hủy.
- Không gọi `stream(...).subscribe(...)` rồi trả Observable khác: làm vậy tạo subscription nằm ngoài quyền kiểm soát của resource.

### 2.3. Nguồn `HttpClient` là cold

~~~ts
// Lời gọi get tạo một Observable mô tả request.
const request$ = http.get<Product>('/api/products/p-1');

// Thông thường request được khởi phát khi có subscribe.
const subscription = request$.subscribe(...);

// Nếu còn chạy và không cần nữa:
subscription.unsubscribe();
~~~

`HttpClient` thông thường thực thi một request theo mỗi subscription. Với `rxResource`, chính resource là consumer subscribe. Không cần thêm một subscriber thủ công chỉ để resource có dữ liệu.

## 3. Trạng thái resource: không phải chỉ có data hoặc lỗi

Một HTTP response chưa đến không đồng nghĩa danh sách kết quả rỗng. Cần biểu diễn tình huống **chưa có tham số**, **đang tải**, **đã có dữ liệu**, **dữ liệu rỗng** và **lỗi**.

Các API quan trọng thường dùng:

| API | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `resource.value()` | Giá trị mới nhất resource đang cung cấp | Cần guard trạng thái; đọc khi error có thể ném lỗi |
| `resource.hasValue()` | Resource hiện có giá trị có thể đọc an toàn | Hữu ích để thu hẹp kiểu khi render |
| `resource.isLoading()` | Đang có công việc tải | Có thể dùng cho tải đầu và reload |
| `resource.error()` | Thông tin lỗi khi có lỗi | Tránh đưa lỗi kỹ thuật thô trực tiếp ra UI |
| `resource.status()` | Trạng thái resource ở mức chi tiết hơn | Có thể phân biệt idle/loading/reloading/resolved/error theo phiên bản |
| `resource.reload()` | Yêu cầu tải lại cùng tham số hiện hành | Không cần thay Signal sang giá trị khác để kích hoạt |
| `params: () => undefined` | Không có yêu cầu cần tải | Resource có thể vào trạng thái idle và không gọi `stream` |

### 3.1. Dùng guard khi đọc value

Tránh:

~~~html
<!-- Không an toàn khi resource chưa có value hoặc gặp error -->
<p>{{ products.value().length }}</p>
~~~

Cách an toàn hơn:

~~~html
@if (products.error()) {
  <p role="alert">Không thể tải sản phẩm.</p>
}

@if (products.isLoading()) {
  <p role="status">Đang tải...</p>
}

@if (products.hasValue()) {
  <p>Số sản phẩm: {{ products.value().length }}</p>
}
~~~

Mẫu này có thể hiển thị dữ liệu còn được resource giữ trong lúc reload, tùy ngữ nghĩa version/nguồn. **Đừng tự suy ra dữ liệu cũ luôn được giữ** khi tham số đổi: nếu UX cần stale-while-revalidate, phải xác định và kiểm thử chính sách dữ liệu cũ một cách tường minh.

### 3.2. Mảng rỗng là thành công, không phải lỗi

Nếu HTTP trả `[]` và Observable phát thành công, `resource.hasValue()` vẫn có thể là true vì `[]` là một **giá trị hợp lệ**. Template nên dùng `@empty` để trình bày “không có sản phẩm”, thay vì suy từ `!resource.value()`.

Nếu HTTP thất bại, resource nên đi vào nhánh lỗi, không được đổi tất cả lỗi thành `[]` rồi thông báo “không có kết quả”.

## 4. `params` có thể bỏ qua lượt tải bằng `undefined`

Một số màn hình chỉ nên gọi API **khi người dùng chọn đối tượng hợp lệ**. Khi chưa chọn, `params` có thể trả `undefined`:

~~~ts
import { signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

const selectedId = signal<string | null>(null);

const detail = rxResource({
  params: () => selectedId() ?? undefined,
  stream: ({ params }) =>
    http.get<Product>(
      '/api/products/' + encodeURIComponent(params),
    ),
});
~~~

Giả định code đang chạy trong Angular injection context và đã có `http`, `Product`. Khi `selectedId` là null, `params` trả `undefined`, tương ứng **không có lượt tải**. Khi chọn `p-1`, resource có tham số và thực hiện stream tương ứng.

Đổi:

~~~ts
selectedId.set('p-1'); // Tải p-1.
selectedId.set('p-2'); // Lượt p-1 trở nên lỗi thời.
selectedId.set(null);  // Không còn request cần tải.
~~~

Trong chuỗi này, chỉ những lượt tải **đã được resource thực sự khởi chạy** mới có subscription để teardown. Nếu hai lần `set` diễn ra liên tiếp trước khi Angular xử lý một chu kỳ phản ứng, không nhất thiết sẽ tồn tại request riêng cho mọi giá trị trung gian. Không nên dùng resource để ghi audit log “mọi lần set đã xảy ra”.

### 4.1. Cẩn thận với tham số object

~~~ts
// Có thể có ích nếu cần nhiều field:
params: () => ({
  category: selectedCategory(),
  page: currentPage(),
}),
~~~

Với object, identity và cách tính tham số ảnh hưởng đến việc một giá trị được coi là thay đổi. Nếu nguồn khác kích hoạt tính lại và bạn luôn tạo object mới, có thể phát sinh lượt tải lại ngoài ý định; cần chọn mô hình `computed`/equality và snapshot phù hợp.

Trong ví dụ kiểm thử hủy ở bài này, ta dùng `string` đơn giản làm params để tách **quy luật hủy** khỏi những vấn đề equality phức tạp.

## 5. Vòng đời của một inner Observable

Một resource có thể trải qua các giai đoạn:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as params Signal
    participant R as rxResource
    participant A as Observable A
    participant B as Observable B
    U->>P: set(A)
    P->>R: params hiệu lực = A
    R->>A: subscribe
    U->>P: set(B)
    P->>R: params hiệu lực = B
    R->>A: unsubscribe
    Note over A: Gọi teardown, nếu có
    R->>B: subscribe
    B-->>R: next(data B)
    R-->>U: value B
    B-->>R: complete
~~~

Các mốc cần kiểm soát:

1. **Tạo resource:** Angular thiết lập cơ chế theo dõi params trong injection context.
2. **Lượt tải bắt đầu:** Resource gọi `stream` và subscribe vào Observable mà hàm trả về.
3. **Inner phát `next`:** Giá trị có thể cập nhật resource; với stream nhiều emission, có thể có nhiều lần cập nhật trong một lượt tải.
4. **Inner complete:** Lượt tải kết thúc bình thường, không cần chờ hủy.
5. **Inner error:** Resource nhận lỗi; cần biểu diễn error state cho UI.
6. **Params mới thay thế lượt cũ:** Subscription cũ bị hủy; Observable teardown chạy.
7. **Owner bị destroy:** Resource và subscription còn sống được dọn theo vòng đời tương ứng.

Không phải mọi lần đổi một Signal đều tạo request: resource tham gia cơ chế scheduling/stabilization của Angular. Test phải chờ tới **mốc luồng A đã được subscribe** rồi mới phát B nếu muốn assert hủy A.

### 5.1. Lúc nào `finalize` chạy?

~~~ts
stream: ({ params }) =>
  http.get<Product>('/api/products/' + params).pipe(
    finalize(() => {
      console.log('Lượt ' + params + ' đã kết thúc subscription');
    }),
  ),
~~~

`finalize` chạy khi Observable **complete**, **error** hoặc **unsubscribe**. Nếu log xuất hiện, bạn chỉ biết subscription đã kết thúc, **chưa biết kết thúc vì lý do nào**.

Để test chuyên biệt hủy luồng cũ, cần tạo kịch bản **A chưa complete/error** rồi đổi sang B, sau đó kiểm tra teardown của A đã chạy. Chỉ đếm `finalize` ở request đã thành công sẽ không chứng minh cancellation.

## 6. Bọc HTTP Observable bằng `rxResource` trong component Angular

Tạo màn hình tra cứu sản phẩm theo từ khóa. Các yêu cầu:

- Từ khóa nằm trong **Signal**.
- Chỉ tìm khi từ khóa đã trim có ít nhất **2 ký tự**.
- Từ khóa mới thay thế request đọc cũ.
- Có trạng thái **chưa nhập / loading / lỗi / danh sách rỗng / có kết quả**.
- Nút **Thử lại** gọi lại API khi từ khóa không đổi.
- Khi component bị hủy, request đang chạy phải được unsubscribe.
- Chỉ một resource thuộc component được tạo, không khởi tạo lại mỗi lần render.

### 6.1. Code hoàn chỉnh

~~~ts
import { HttpClient } from '@angular/common/http';
import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  signal,
} from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-resource-catalog',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="product-query">Tìm sản phẩm</label>
    <input
      id="product-query"
      [value]="query()"
      (input)="onInput($event)"
    />

    <button
      type="button"
      (click)="reload()"
      [disabled]="!canSearch()"
    >
      Tải lại
    </button>

    @if (!canSearch()) {
      <p>Nhập ít nhất hai ký tự để tìm kiếm.</p>
    } @else {
      @if (products.error()) {
        <p role="alert">
          Không tải được sản phẩm. Bạn có thể thử lại.
        </p>
      }

      @if (products.isLoading()) {
        <p role="status">Đang tải dữ liệu...</p>
      }

      @if (products.hasValue()) {
        <p>Có {{ products.value().length }} kết quả</p>

        <ul>
          @for (product of products.value(); track product.id) {
            <li>{{ product.name }}</li>
          } @empty {
            <li>Không có sản phẩm phù hợp.</li>
          }
        </ul>
      }
    }
  `,
})
export class ResourceCatalogComponent {
  private readonly http = inject(HttpClient);

  readonly query = signal('');
  readonly normalizedQuery = computed(() =>
    this.query().trim(),
  );

  readonly canSearch = computed(
    () => this.normalizedQuery().length >= 2,
  );

  readonly products = rxResource({
    params: () => {
      const query = this.normalizedQuery();
      return query.length >= 2 ? query : undefined;
    },
    stream: ({ params }) =>
      this.http.get<Product[]>('/api/products', {
        params: { q: params },
      }),
  });

  onInput(event: Event): void {
    const element = event.target as HTMLInputElement | null;

    if (element) {
      this.query.set(element.value);
    }
  }

  reload(): void {
    if (this.canSearch()) {
      this.products.reload();
    }
  }
}
~~~

Giả định ứng dụng đã cấu hình `provideHttpClient()` và API `GET /api/products?q=...` trả `Product[]`. Resource ở đây được khởi tạo trong component injection context. Template Angular hiện đại dùng cú pháp `@if` và `@for`.

### 6.2. Vì sao component này không cần `subscribe()`?

`rxResource` là consumer của HTTP Observable trả về từ `stream`. Resource quản lý việc subscribe/teardown theo tham số và vòng đời chủ sở hữu, đồng thời cung cấp Signal trạng thái cho template:

~~~text
query Signal
    |
    v
normalizedQuery computed
    |
    v
params: query hợp lệ hoặc undefined
    |
    v
rxResource -----> stream(params) -----> HttpClient Observable
    |                                      |
    |                               subscribe / unsubscribe
    v
products.value/error/isLoading
    |
    v
Angular template (OnPush)
~~~

Không cần làm thêm:

~~~ts
// Sai hướng thiết kế: tự subscribe bên trong stream.
stream: ({ params }) => {
  http.get('/api/products').subscribe(value => {
    console.log(value);
  });

  return of([]);
},
~~~

Đoạn anti-pattern tạo một HTTP subscription **nằm ngoài resource** và trả một Observable không đại diện cho request thật. Khi params đổi, resource chỉ hủy subscription của `of([])`; HTTP đã subscribe thủ công có thể vẫn chạy. Hãy **trả HTTP Observable trực tiếp**.

### 6.3. Dùng reload đúng ngữ nghĩa

`reload()` yêu cầu resource tải lại **tham số hiệu lực hiện tại**. Không cần viết:

~~~ts
query.set(query()); // Cùng giá trị có thể không tạo thay đổi Signal.
~~~

Nếu người dùng bấm Thử lại mà query không đổi, `reload()` thể hiện intent rõ hơn. Khi test, nên gọi reload **sau một lượt tải đã hoàn tất** để phân biệt logic reload với việc yêu cầu thêm trong lúc request đang hoạt động.

### 6.4. Không tự kết luận về việc giữ dữ liệu cũ

Khi query thay đổi, resource có thể reset/đổi trạng thái dữ liệu theo ngữ nghĩa API của phiên bản Angular. Khi `reload()`, một số trạng thái có thể giữ giá trị trước trong lúc reloading. Nếu cần UX kiểu **“giữ kết quả trước kèm nhãn dữ liệu cũ”**, hãy kiểm tra `status/isLoading/hasValue` và xác định chính sách UI, thay vì giả định `value()` luôn an toàn hoặc luôn được giữ ở mọi chuyển trạng thái.

## 7. Bổ sung debounce bằng RxJS nhưng vẫn để resource sở hữu subscription

Khi tìm kiếm theo ô nhập, mỗi thay đổi hợp lệ có thể lập tức tạo một lượt tải. Muốn giảm số request khi gõ nhanh, có thể trì hoãn **bên trong chính Observable do `stream` trả về**:

~~~ts
import { timer, switchMap } from 'rxjs';

readonly products = rxResource({
  params: () => {
    const query = this.normalizedQuery();
    return query.length >= 2 ? query : undefined;
  },

  stream: ({ params }) =>
    timer(250).pipe(
      switchMap(() =>
        this.http.get<Product[]>('/api/products', {
          params: { q: params },
        }),
      ),
    ),
});
~~~

Cách này hoạt động như sau:

1. Params mới hợp lệ → resource tạo Observable và subscribe.
2. Timer 250 ms bắt đầu; **HTTP chưa khởi chạy** khi timer chưa phát.
3. Nếu params đổi trước 250 ms và resource thay thế lượt tải cũ, unsubscribe dọn timer cũ.
4. Nếu timer phát, `switchMap` bên trong subscribe HTTP.
5. Nếu params đổi khi HTTP đang chạy, resource unsubscribe toàn inner pipeline, bao gồm HTTP hiện hành.

**Đây là trì hoãn ở từng lượt tải**, không phải debounce một Observable sự kiện truyền thống. Khi nguồn params cập nhật liên tục, lịch scheduling của Angular có thể gộp một số lần cập nhật; với nhu cầu điều khiển debounce phức tạp, một event stream RxJS riêng vẫn có thể rõ hơn.

### 7.1. Timer và HTTP đều phải có teardown đúng

Trong mã trên, `timer` và `HttpClient` là những nguồn RxJS có cleanup thích hợp. Nếu thay HTTP bằng một Promise đã khởi chạy không có cơ chế hủy, unsubscribe có thể chỉ ngừng nhận giá trị, **không dừng công việc đã khởi chạy**. Đó là lý do `stream` nên trả về một Observable mà teardown phản ánh được việc hủy thực tế khi có thể.

## 8. `new Observable` và teardown: chứng minh thời điểm unsubscribe

Để hiểu chính xác cơ chế, ta viết một nguồn Observable thủ công. Nó ghi lại mỗi lần subscription được tạo và teardown được gọi.

~~~ts
import { Observable, Subscriber } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

interface Trace {
  started: string[];
  stopped: string[];
  listeners: Map<string, Subscriber<Product[]>>;
}

function createTrackedSource(trace: Trace, query: string) {
  return new Observable<Product[]>(subscriber => {
    trace.started.push(query);
    trace.listeners.set(query, subscriber);

    return () => {
      trace.stopped.push(query);
      trace.listeners.delete(query);
    };
  });
}
~~~

Nguồn này **không tự complete**. Mỗi subscriber được giữ trong `listeners` cho đến khi test chủ động phát kết quả hoặc subscription bị hủy. Vì thế, việc `stopped.push(query)` xuất hiện trước khi phát `complete/error` là bằng chứng rõ ràng về **unsubscribe**.

### 8.1. Phân biệt teardown vì hoàn tất và vì hủy

~~~ts
const trace: Trace = {
  started: [],
  stopped: [],
  listeners: new Map(),
};

const subscription = createTrackedSource(trace, 'A').subscribe();

expect(trace.started).toEqual(['A']);
expect(trace.stopped).toEqual([]);

subscription.unsubscribe();

expect(trace.stopped).toEqual(['A']);
~~~

Trong ví dụ này, `stopped` chỉ có thể tăng nhờ unsubscribe, vì nguồn chưa phát complete/error. Đó là điểm mạnh của nguồn probe trong unit test hủy.

Nếu nguồn phát:

~~~ts
trace.listeners.get('A')?.next([{ id: '1', name: 'A' }]);
trace.listeners.get('A')?.complete();
~~~

Hàm teardown cũng chạy vì complete, không phải vì bị thay thế bởi tham số mới. Khi xây test resource, phải phân biệt hai trường hợp bằng cách kiểm soát lịch phát.

## 9. Khi params đổi: resource nào bị dọn, giá trị nào được nhận?

Xét sequence:

~~~text
Bước 0: params = undefined
  -> không gọi stream, không có subscription HTTP.

Bước 1: params = "A"
  -> stream(A) trả Observable A.
  -> Resource subscribe A; ghi started=["A"].

Bước 2: params = "B" khi A chưa complete
  -> A không còn là lượt tải hiện hành.
  -> unsubscribe A, gọi teardown A.
  -> subscribe B, ghi started=["A","B"].

Bước 3: A cố phát dữ liệu sau khi bị hủy
  -> resource không nhận next từ subscriber đã đóng.

Bước 4: B phát dữ liệu rồi complete
  -> resource nhận dữ liệu B.
  -> teardown B chạy vì complete.

Bước 5: params trở về undefined
  -> không có công việc mới cần tải.
~~~

**Không được đồng nhất:** `started.length === 2` chỉ chứng minh hai lượt subscribe. Muốn chứng minh A đã bị hủy, kiểm tra `stopped.includes('A')` **trước khi A complete**.

### 9.1. Scheduler và stabilization

Nếu gọi:

~~~ts
selectedId.set('A');
selectedId.set('B');
selectedId.set('C');
~~~

liên tiếp trước khi Angular có cơ hội xử lý các thay đổi, resource có thể chỉ khởi tạo lượt tải cho giá trị hiệu lực cuối. Vì thế, test “A bị hủy khi B đến” cần:

1. Đặt A.
2. Cho Angular chạy phần công việc cần thiết để **A thật sự được subscribe**.
3. Giữ A pending.
4. Đặt B.
5. Cho Angular chạy công việc cập nhật resource.
6. Assert teardown của A và subscription của B.

Không kiểm tra một subscription A **chưa hề được tạo** rồi kết luận cơ chế hủy hoạt động sai.

## 10. Test Angular với nguồn probe: hủy khi tham số đổi

Ta tạo API giả lưu các subscription để quan sát trực tiếp. Đây là kiểm thử **hợp đồng resource**, không cần mạng.

### 10.1. Fake API

~~~ts
import { Injectable } from '@angular/core';
import { Observable, Subscriber } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Injectable()
class ProbeCatalogApi {
  readonly started: string[] = [];
  readonly stopped: string[] = [];
  readonly observers = new Map<string, Subscriber<Product[]>>();

  list(query: string): Observable<Product[]> {
    return new Observable<Product[]>(subscriber => {
      this.started.push(query);
      this.observers.set(query, subscriber);

      return () => {
        this.stopped.push(query);
        this.observers.delete(query);
      };
    });
  }

  succeed(query: string, items: Product[]): void {
    const subscriber = this.observers.get(query);

    if (!subscriber) {
      throw new Error('Không có subscription cho ' + query);
    }

    subscriber.next(items);
    subscriber.complete();
  }
}
~~~

### 10.2. Host component

~~~ts
import { Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  providers: [ProbeCatalogApi],
  template: `
    @if (products.hasValue()) {
      <p>{{ products.value().length }}</p>
    }
  `,
})
class ProbeHostComponent {
  readonly api = inject(ProbeCatalogApi);
  readonly query = signal('A');

  readonly products = rxResource({
    params: () => this.query(),
    stream: ({ params }) => this.api.list(params),
  });
}
~~~

### 10.3. Test chuỗi A → B → hoàn tất B

~~~ts
import { TestBed } from '@angular/core/testing';

it('unsubscribe A trước khi subscribe B', () => {
  TestBed.configureTestingModule({
    imports: [ProbeHostComponent],
  });

  const fixture = TestBed.createComponent(ProbeHostComponent);
  const component = fixture.componentInstance;
  const api = component.api;

  fixture.detectChanges();
  TestBed.tick(); // Đẩy các tác vụ phản ứng đang chờ ở TestBed.

  expect(api.started).toEqual(['A']);
  expect(api.stopped).toEqual([]);

  const oldSubscriber = api.observers.get('A');
  expect(oldSubscriber).toBeDefined();

  component.query.set('B');
  fixture.detectChanges();
  TestBed.tick();

  expect(api.stopped).toContain('A');
  expect(oldSubscriber?.closed).toBe(true);
  expect(api.started).toEqual(['A', 'B']);

  // Sau khi A đã unsubscribe, emission cũ không thể ghi vào resource.
  oldSubscriber?.next([{ id: 'old', name: 'Dữ liệu cũ' }]);

  api.succeed('B', [{ id: 'new', name: 'Dữ liệu mới' }]);

  TestBed.tick();
  expect(component.products.hasValue()).toBe(true);
  expect(component.products.value()[0].id).toBe('new');

  fixture.destroy();
});
~~~

**Lưu ý kiểm thử:** `rxResource` tham gia hệ thống lên lịch/stabilization của Angular. Ví dụ sử dụng `TestBed.tick()` trong Angular hiện đại để đẩy các tác vụ đồng bộ cần thiết. Tùy version, zone/zoneless và môi trường test, có thể cần `fakeAsync`/`flushMicrotasks` hoặc API ổn định tương đương. Không thay thế bằng `setTimeout(1000)` tùy ý; hãy xác nhận API test tương ứng với version của dự án.

### 10.4. Vì sao không chỉ xem `products.value()`?

Nếu test chỉ assert cuối cùng value là B, nó **không** chứng minh A đã được unsubscribe: có thể có hai HTTP request vẫn chạy song song nhưng code bỏ kết quả cũ theo request ID.

Bài học đang hỏi cụ thể **“lúc nào luồng cũ bị hủy đăng ký”**, nên test dùng `oldSubscriber.closed` và log `stopped` là phù hợp. Đây là phép đo trực tiếp subscription, không phải chỉ kết quả UI.

## 11. Kiểm tra hủy HTTP thật với `HttpTestingController`

Nguồn probe cho ta quyền kiểm tra teardown, nhưng nên thêm test tích hợp với `HttpClient`. Angular HTTP testing có thể quan sát request cũ bị cancel khi resource thay tham số.

### 11.1. Component nhỏ phục vụ test

~~~ts
import { HttpClient } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';

@Component({
  standalone: true,
  template: `<p>Tải sản phẩm</p>`,
})
class HttpResourceHost {
  private readonly http = inject(HttpClient);

  readonly id = signal('A');

  readonly item = rxResource({
    params: () => this.id(),
    stream: ({ params }) =>
      this.http.get<{ id: string }>(
        '/api/items/' + encodeURIComponent(params),
      ),
  });
}
~~~

### 11.2. Test A bị hủy, B được nhận

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

it('đổi params hủy HTTP A và giữ kết quả B', () => {
  TestBed.configureTestingModule({
    imports: [HttpResourceHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(HttpResourceHost);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  TestBed.tick();

  const requestA = http.expectOne('/api/items/A');

  // Không flush A: bảo đảm A vẫn pending khi B xuất hiện.
  component.id.set('B');
  fixture.detectChanges();
  TestBed.tick();

  expect(requestA.cancelled).toBe(true);

  const requestB = http.expectOne('/api/items/B');
  requestB.flush({ id: 'B' });

  TestBed.tick();
  expect(component.item.hasValue()).toBe(true);
  expect(component.item.value().id).toBe('B');

  http.verify({ ignoreCancelled: true });
  fixture.destroy();
});
~~~

**Ý nghĩa của `cancelled`:** HTTP subscription ở Angular testing đã bị hủy. Điều này **không chứng minh server production ngừng xử lý** request A; nó chỉ xác minh contract teardown phía client.

### 11.3. Vì sao không nên flush request A sau khi cancel?

`HttpTestingController` mô phỏng request đã bị unsubscribe và có thể ngăn thao tác flush một request đã cancel. Để kiểm tra “kết quả A không ghi đè B”, chỉ cần xác nhận `requestA.cancelled` và giá trị cuối đến từ B. Nếu muốn mô phỏng một nguồn tùy biến vẫn cố phát sau khi bị unsubscribe, dùng `Subscriber` probe như mục 10.

### 11.4. Chờ đúng thời điểm tạo HTTP

Với resource, request thường được schedule qua hệ thống phản ứng; không nên gọi `http.expectOne('/api/items/A')` ngay sau `TestBed.createComponent` mà bỏ qua việc cho Angular xử lý lượt tải. Mẫu test trên gọi `fixture.detectChanges()` và `TestBed.tick()` trước khi expect request.

## 12. Kiểm thử khi params không hợp lệ và khi trở lại hợp lệ

Với component `ResourceCatalogComponent` ở mục 6, query ngắn hơn hai ký tự phải **không khởi động HTTP**.

Các mốc quan trọng:

~~~text
query=""      -> params undefined -> không request
query="a"     -> params undefined -> không request
query="an"    -> params "an"      -> bắt đầu GET ?q=an
query=""      -> params undefined -> hủy GET nếu còn pending
query="ngrx"  -> params "ngrx"    -> GET mới
~~~

### 12.1. Test khi chưa đủ ký tự

~~~ts
it('không gọi stream nếu params undefined', () => {
  TestBed.configureTestingModule({
    imports: [ResourceCatalogComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(ResourceCatalogComponent);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  TestBed.tick();

  http.expectNone('/api/products');

  component.query.set('a');
  fixture.detectChanges();
  TestBed.tick();

  http.expectNone('/api/products');

  component.query.set('an');
  fixture.detectChanges();
  TestBed.tick();

  const request = http.expectOne(req =>
    req.url === '/api/products' &&
    req.params.get('q') === 'an',
  );

  expect(request.request.method).toBe('GET');

  fixture.destroy();
  expect(request.cancelled).toBe(true);

  http.verify({ ignoreCancelled: true });
});
~~~

### 12.2. Nếu params quay về undefined giữa lúc đang tải

Một test khác nên bắt đầu từ query hợp lệ, giữ HTTP pending, rồi đổi query thành chuỗi rỗng. Kỳ vọng: request cũ không còn được resource theo dõi và bị unsubscribe. **Không** kiểm tra value theo giả định dữ liệu đã resolve khi request vẫn pending.

~~~ts
component.query.set('ab');
fixture.detectChanges();
TestBed.tick();

const pending = http.expectOne(req =>
  req.params.get('q') === 'ab',
);

component.query.set('');
fixture.detectChanges();
TestBed.tick();

expect(pending.cancelled).toBe(true);
~~~

Đây là đoạn **dành cho test case riêng** với `component`, `fixture`, `http` đã được tạo như trên. Sau cùng cần `fixture.destroy()` và `http.verify({ ignoreCancelled: true })`.

## 13. `reload()`: cùng params nhưng tạo lượt tải mới

Một số trường hợp params **không đổi** nhưng dữ liệu server có thể đã đổi:

- Người dùng bấm **Thử lại** sau lỗi.
- Người dùng bấm **Làm mới** sau khi danh sách có kết quả.
- Ứng dụng nhận thông báo dữ liệu nền đã cập nhật và cần đọc lại.

Đó là lúc dùng `resource.reload()` thay vì ép đổi Signal bằng cùng giá trị.

### 13.1. Test reload sau lượt tải đã hoàn tất

~~~ts
it('reload cùng tham số thực hiện lượt HTTP mới', () => {
  TestBed.configureTestingModule({
    imports: [HttpResourceHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(HttpResourceHost);
  const component = fixture.componentInstance;
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  TestBed.tick();

  const first = http.expectOne('/api/items/A');
  first.flush({ id: 'A' });

  TestBed.tick();
  expect(component.item.hasValue()).toBe(true);

  component.item.reload();
  fixture.detectChanges();
  TestBed.tick();

  const second = http.expectOne('/api/items/A');
  second.flush({ id: 'A' });

  TestBed.tick();
  expect(component.item.hasValue()).toBe(true);
  expect(component.item.value().id).toBe('A');

  http.verify();
  fixture.destroy();
});
~~~

Ở đây, query/ID không đổi nhưng có **hai lượt request theo hai thời điểm khác nhau**. `reload()` không có nghĩa tự động lưu event history, và không nên bị gọi liên tục từ getter/template: nó là một ý định tải lại có chủ đích.

### 13.2. Reload đang chạy và policy chống lặp

Nếu người dùng nhấn reload rất nhanh trong lúc request trước còn đang tải, đừng tự suy ra Angular sẽ tạo chính xác N HTTP request cho N lần nhấn. Resource có trạng thái và lịch xử lý riêng; ứng dụng nên xác định chính sách nút:

~~~html
<button
  type="button"
  [disabled]="products.isLoading()"
  (click)="products.reload()"
>
  Làm mới
</button>
~~~

Với nghiệp vụ bắt buộc ghi nhận **mọi click**, kể cả khi request đang chạy, một `Subject`/action và toán tử `concatMap`/`exhaustMap` có thể phù hợp hơn resource dành cho state dữ liệu mới nhất.

## 14. Hủy khi component bị destroy

Resource được tạo trong injection context của component có vòng đời tương ứng. Nếu component bị destroy khi HTTP còn pending, subscription nguồn phải được dọn.

~~~ts
it('destroy component hủy HTTP resource đang chạy', () => {
  TestBed.configureTestingModule({
    imports: [HttpResourceHost],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
    ],
  });

  const fixture = TestBed.createComponent(HttpResourceHost);
  const http = TestBed.inject(HttpTestingController);

  fixture.detectChanges();
  TestBed.tick();

  const pending = http.expectOne('/api/items/A');

  fixture.destroy();

  expect(pending.cancelled).toBe(true);

  http.verify({ ignoreCancelled: true });
});
~~~

Đây là test **lifecycle theo owner**, khác test “params A đổi thành B”:

- **Đổi params:** resource vẫn sống, nhưng đổi inner subscription.
- **Destroy component:** cả resource không còn thuộc màn hình và inner subscription đang hoạt động được dọn.

Nếu resource tạo trong **root service**, việc destroy một component đang đọc resource **không đồng nghĩa root service bị destroy**. Cần xác định DI scope trước khi viết kỳ vọng hủy.

### 14.1. Mỗi owner có thể có vòng đời khác nhau

| Nơi tạo `rxResource` | Vòng đời dự kiến | Hệ quả |
| --- | --- | --- |
| Component | Từ khi instance được tạo tới khi destroy | Rời màn hình dọn resource nếu đúng scope |
| Service ở `providers` của feature component | Theo feature instance/injector | Nhiều child có thể đọc cùng resource |
| Service ở route provider | Theo route environment injector | Có thể sống qua nhiều child view trong route |
| Service `providedIn:'root'` | Theo root injector | Đóng một màn hình không hủy resource toàn ứng dụng |

Nếu muốn nhiều component con chia sẻ dữ liệu và chỉ tạo **một** request, provide một feature store ở component cha. Nếu mỗi con tự inject service được provide riêng, mỗi instance có một resource và có thể có nhiều HTTP subscriptions độc lập.

## 15. Dùng `finalize` để quan sát hủy nhưng không nhầm với thành công

Trong source thực, ta có thể quan sát teardown bằng `finalize`:

~~~ts
import { finalize } from 'rxjs';

readonly product = rxResource({
  params: () => this.productId(),
  stream: ({ params }) =>
    this.http.get<Product>(
      '/api/products/' + encodeURIComponent(params),
    ).pipe(
      finalize(() => {
        console.log('Kết thúc lượt: ' + params);
      }),
    ),
});
~~~

Log sẽ xuất hiện trong ba tình huống:

1. HTTP phát response rồi complete bình thường.
2. HTTP báo error.
3. Resource unsubscribe do params đổi, reload hoặc owner destroy.

Vì vậy, đừng viết:

~~~ts
// Sai: finalize không chứng minh request đã thành công.
finalize(() => this.saveSucceeded.set(true))
~~~

Nếu muốn phân biệt, ghi nhận **thời điểm complete**, **error** và **teardown khi pending** trong test, hoặc mô hình hóa state kết quả bằng Observable và resource status.

### 15.1. Kiểm thử teardown riêng với `new Observable`

Một wrapper có thể thu thập số lượt:

~~~ts
import { Observable } from 'rxjs';

let subscribed = 0;
let unsubscribed = 0;

function tracked<T>(source$: Observable<T>): Observable<T> {
  return new Observable<T>(subscriber => {
    subscribed += 1;

    const sourceSubscription = source$.subscribe(subscriber);

    return () => {
      sourceSubscription.unsubscribe();
      unsubscribed += 1;
    };
  });
}
~~~

Hàm `tracked` chỉ là công cụ đo. Khi nguồn complete, teardown cũng chạy; để chứng minh hủy, giữ inner nguồn **chưa complete** như trong Probe API. Không nên đưa bộ đếm này vào production như cơ chế chống rò rỉ.

## 16. Cache, `shareReplay` và khả năng hủy thật sự

Một cạm bẫy tinh vi: Observable trông như thuộc resource nhưng có thể chia sẻ upstream sao cho **unsubscribe của resource không dừng request gốc**.

### 16.1. Cache không có refCount có thể giữ HTTP chạy

~~~ts
import { shareReplay } from 'rxjs';

const cached$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: false,
  }),
);
~~~

Nếu một resource subscribe `cached$` rồi bị hủy trong lúc HTTP đang chạy, `shareReplay` với `refCount: false` có thể giữ upstream subscription tới HTTP cho tới khi nguồn tự complete. **Downstream của resource đã unsubscribe**, nhưng **HTTP upstream vẫn có thể tiếp tục**.

Đây không nhất thiết là lỗi nếu mục tiêu là cache/tiền tải dữ liệu tới cùng, nhưng sẽ sai nếu yêu cầu là “đổi query phải dừng request HTTP cũ”.

### 16.2. Khi muốn dừng upstream nếu không ai còn nghe

~~~ts
const shared$ = http.get<Product[]>('/api/products').pipe(
  shareReplay({
    bufferSize: 1,
    refCount: true,
  }),
);
~~~

Với `refCount: true`, khi không còn downstream subscriber, upstream có thể bị unsubscribe khi vẫn hoạt động. Nhưng nếu còn consumer khác đang nghe, request **nên tiếp tục** để phục vụ consumer đó; resource không sở hữu độc quyền upstream.

Ngoài ra, sau khi HTTP đã complete, cache có thể tiếp tục replay giá trị cũ. Nếu muốn **reload dữ liệu thật**, cần chính sách invalidation/recreate source chứ không chỉ gọi `reload()` vào một Observable cache đã complete và cứ phát lại cùng một response.

### 16.3. Phân biệt hai câu hỏi khác nhau

| Câu hỏi | Kiểm thử |
| --- | --- |
| Resource đã hủy **subscription vào Observable được trả về** chưa? | Probe teardown của inner hoặc `Subscriber.closed` |
| HTTP/network **upstream** đã bị hủy chưa? | `HttpTestingController.cancelled` khi không có share giữ nguồn, hoặc spy ở upstream |
| Có consumer khác vẫn cần nguồn không? | Kiểm tra số subscriber còn lại khi dùng multicast |
| Reload có thực sự gọi lại server không? | Assert request HTTP mới, không chỉ assert value giống trước |

Khi dùng cache và share, việc **một downstream unsubscribe** không còn đồng nghĩa **mọi tài nguyên upstream dừng**. Test cần xác định đúng phạm vi mà mình muốn bảo đảm.

## 17. Nguồn SDK, Promise và teardown không tự nhiên

Không phải mọi nguồn Observable được tạo từ API có khả năng hủy thực tế.

### 17.1. `from(Promise)` không tự dừng công việc Promise

~~~ts
import { from } from 'rxjs';

const requestPromise = expensiveAsyncJob(); // Công việc đã bắt đầu.
const result$ = from(requestPromise);
~~~

Khi resource unsubscribe `result$`, RxJS ngừng gửi kết quả vào subscriber đã hủy. Nhưng `expensiveAsyncJob()` có thể vẫn chạy vì Promise không có cơ chế cancellation mặc định.

Nếu nghiệp vụ cần hủy, dùng API hỗ trợ `AbortSignal` hoặc hàm dispose; bọc công việc trong `new Observable` trả về teardown tương ứng.

### 17.2. Ví dụ dùng `AbortController`

~~~ts
import { Observable } from 'rxjs';

interface Product {
  id: string;
  name: string;
}

function fetchProducts$(query: string): Observable<Product[]> {
  return new Observable<Product[]>(subscriber => {
    const controller = new AbortController();

    fetch('/api/products?q=' + encodeURIComponent(query), {
      signal: controller.signal,
    })
      .then(response => {
        if (!response.ok) {
          throw new Error('HTTP ' + response.status);
        }

        return response.json() as Promise<Product[]>;
      })
      .then(items => {
        if (subscriber.closed) return;

        subscriber.next(items);
        subscriber.complete();
      })
      .catch(error => {
        if (!subscriber.closed) {
          subscriber.error(error);
        }
      });

    return () => controller.abort();
  });
}
~~~

Nếu `rxResource` unsubscribe inner, teardown gọi `controller.abort()`. Khi Promise từ fetch đã settle, gọi abort không làm hại logic đã hoàn tất nhưng **không hoàn tác công việc đã xử lý** ở server.

Với Angular `HttpClient` bình thường, ưu tiên trả thẳng HTTP Observable vì framework đã tích hợp cơ chế hủy phía client. Ví dụ fetch ở đây nhằm nhấn mạnh cách làm cho một Observable **có teardown thực tế**, thay vì chỉ bọc Promise rồi tưởng request được hủy.

### 17.3. SDK callback phải có cặp đăng ký/dọn

~~~ts
function updatesFromSdk$(sdk: ExternalSdk): Observable<Product[]> {
  return new Observable<Product[]>(subscriber => {
    const handler = (items: Product[]) => subscriber.next(items);

    sdk.onUpdate(handler);

    return () => {
      sdk.offUpdate(handler);
    };
  });
}
~~~

`ExternalSdk` là interface giả định có `onUpdate/offUpdate` tương ứng. Nếu SDK không cung cấp cách hủy listener, kiểm tra `subscriber.closed` chỉ ngăn emission vào subscriber đã đóng, **không** bảo đảm SDK đã giải phóng callback.

## 18. Lỗi stream và trạng thái resource

Một lỗi HTTP không phải một “danh sách rỗng”. Cần để UI phân biệt:

~~~text
HTTP GET thành công và trả []  -> value = [], hiển thị "không có kết quả"
HTTP GET gặp 503              -> error state, hiển thị "không tải được"
Chưa có params                -> idle/chưa yêu cầu tải
HTTP đang chạy                -> loading
~~~

### 18.1. Không bắt mọi lỗi thành `of([])`

~~~ts
// Dễ gây hiểu sai:
stream: ({ params }) =>
  this.http.get<Product[]>('/api/products', {
    params: { q: params },
  }).pipe(
    catchError(() => of([])),
  ),
~~~

Resource nhận `[]` như emission thành công; người dùng thấy “không có sản phẩm” thay vì “máy chủ đang lỗi”.

Đối với một màn hình chủ yếu dùng resource, có thể để HTTP error đi qua để `resource.error()` biểu diễn lỗi, rồi ánh xạ lỗi thành thông điệp an toàn ở tầng UI.

### 18.2. Không hiển thị raw error trực tiếp

~~~html
@if (products.error()) {
  <p role="alert">
    Không tải được dữ liệu. Kiểm tra kết nối hoặc thử lại.
  </p>
}
~~~

Không nên công khai nguyên stack trace, URL nội bộ, thông tin nhạy cảm hoặc thông điệp kỹ thuật chưa được kiểm soát cho người dùng. Muốn phân loại `401/403/429/5xx`, thực hiện ánh xạ `HttpErrorResponse` sang lỗi UI có mã/chính sách retry rõ ràng.

### 18.3. Retry và hủy

Nếu thêm `retry` trong `stream`:

~~~ts
stream: ({ params }) =>
  this.http.get<Product[]>('/api/products', {
    params: { q: params },
  }).pipe(
    retry({
      count: 2,
      delay: 500,
    }),
  ),
~~~

`retry` có thể tạo nhiều lượt HTTP cho **một lượt tải resource**. Nếu resource unsubscribe trước khi retry tiếp, chuỗi retry cũng phải được dọn theo subscription. Tuy nhiên:

- Không retry không giới hạn.
- Không retry vô điều kiện lỗi auth/validation.
- Với `429`, phải tôn trọng rate limit/`Retry-After` theo hợp đồng.
- Với POST/PUT quan trọng, việc retry có thể tạo ghi trùng nếu response thất lạc; cần idempotency.

Trong ví dụ trên giả định import `retry` từ RxJS, và đây chỉ là mẫu thời gian retry cố định cho một GET an toàn, chưa phải chính sách lỗi hoàn chỉnh của sản phẩm.

## 19. `rxResource` khác `toSignal` + `switchMap` như thế nào?

Cùng một bài toán tải dữ liệu theo Signal có thể viết thủ công:

~~~ts
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { catchError, map, of, startWith, switchMap } from 'rxjs';

type LoadState<T> =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'ready'; data: T }
  | { kind: 'error' };

const state = toSignal(
  toObservable(selectedId).pipe(
    switchMap(id => {
      if (!id) {
        return of<LoadState<Product>>({ kind: 'idle' });
      }

      return http.get<Product>(
        '/api/products/' + encodeURIComponent(id),
      ).pipe(
        map((data): LoadState<Product> => ({
          kind: 'ready',
          data,
        })),
        catchError(() => of<LoadState<Product>>({
          kind: 'error',
        })),
        startWith({ kind: 'loading' as const }),
      );
    }),
  ),
  { initialValue: { kind: 'idle' } as LoadState<Product> },
);
~~~

`toObservable(selectedId)` chuyển Signal tham số thành Observable; `switchMap` quản lý công việc inner; `toSignal` giữ state mới nhất để template đọc. Mẫu này cho phép kiểm soát **state machine**, retry, debounce và concurrency tùy ý.

`rxResource` gom cấu trúc đọc dữ liệu và trạng thái thành API resource, giảm boilerplate cho bài toán **đọc dữ liệu gắn với params hiện hành**.

| Tiêu chí | `rxResource` | `toObservable` + `switchMap` + `toSignal` |
| --- | --- | --- |
| State loading/error/value | API resource tích hợp | Tự định nghĩa view-model |
| Params phản ứng | `params` | Signal/Observable tham số |
| Observable nguồn | `stream` | Observable bên trong `switchMap` |
| Hủy công việc cũ | Resource quản lý lượt tải | `switchMap` hủy inner cũ |
| Reload cùng params | API `reload()` | Event refresh riêng |
| Cần state machine tùy biến nhiều trạng thái | Có thể nhưng phải xét API resource | Linh hoạt hơn ở pipeline tự viết |
| Command ghi phải xử lý mọi lần | Không phải lựa chọn mặc định | Event/NgRx Effect với flattening thích hợp |

Chọn `rxResource` khi cấu trúc bài toán thực sự là **“tham số hiện tại quyết định dữ liệu cần đọc”**. Chọn một pipeline RxJS/NgRx nếu cần điều phối nhiều loại event, command ghi, queue hoặc chính sách concurrency khác với latest-only.

### 19.1. Không dùng resource thay cho hàng đợi giao dịch

Một `rxResource` mà params là số lần nhấn nút Save vẫn không biến nó thành hàng đợi bền để bảo đảm tất cả lệnh save. Với thao tác tạo đơn hàng/thanh toán, hủy request cũ có thể **không** hủy hành động server. Dùng command handler/effect có version/idempotency và quy tắc xử lý phù hợp.

## 20. Resource có Observable phát nhiều giá trị

`stream` không chỉ giới hạn ở HTTP GET phát một response. Một Observable có thể phát nhiều dữ liệu trong cùng lượt:

~~~ts
stream: ({ params }) =>
  sdk.watchProduct(params),
~~~

Ví dụ SDK trả Observable cập nhật sản phẩm theo thời gian. Trong lượt tham số A, resource có thể nhận A1, A2, A3; khi tham số chuyển sang B, **subscription A phải được dọn** và stream B được mở.

Để an toàn, `sdk.watchProduct` phải có teardown thực sự (remove listener, disconnect, unsubscribe SDK handle). Nếu nó giữ WebSocket/SDK listener sau khi RxJS unsubscribe, resource không thể tự đoán hàm giải phóng tài nguyên ngoài hệ thống Observable.

### 20.1. Kịch bản kiểm thử stream dài hạn

1. Chọn A, resource subscribe nguồn A.
2. A phát A1 → value tương ứng A1.
3. A phát A2 → value tương ứng A2.
4. Chọn B → teardown nguồn A.
5. SDK cố phát A3 → không còn được resource nhận.
6. B phát B1 → value tương ứng B1.
7. Destroy component → teardown B.

Dùng một nguồn probe không tự complete như mục 10 để test. Với WebSocket thật, cần mock/spy `close` hoặc hàm dispose, không chỉ assert UI hiện đúng giá trị cuối.

### 20.2. Khi connection cần sống lâu hơn một resource

Nếu nhiều màn hình cùng dùng một WebSocket connection toàn ứng dụng, không nên đóng connection gốc chỉ vì một resource unsubscribe. Có thể chia sẻ connection do root service sở hữu và chỉ tháo **listener theo sản phẩm** của mỗi resource. Lúc ấy test phân biệt:

- Listener A đã được tháo.
- Listener B đang hoạt động.
- Connection root vẫn còn để phục vụ consumer khác.

Điều này không trái với nguyên tắc cleanup; nó là **phân chia ownership đúng cấp**.

## 21. NgRx, Signals và quyền sở hữu công việc bất đồng bộ

Trong ứng dụng dùng NgRx Store, component có thể nhận trạng thái chọn sản phẩm từ selector/Signal. Nhưng thao tác đọc dữ liệu có thể được giao cho một feature state service dùng `rxResource`, hoặc cho NgRx Effect rồi reducer cập nhật Store.

Một kiến trúc ví dụ:

~~~text
Component
  |
  +--> selectedId Signal
  |       |
  |       +--> rxResource(params/stream) --> GET latest-only
  |                    |
  |                    +--> value/error/isLoading Signals
  |
  +--> saveRequested action
          |
          +--> NgRx Effect / command handler
                    |
                    +--> API ghi có idempotency, version
~~~

Phân biệt hợp đồng:

- **Đọc dữ liệu của đối tượng đang chọn:** phù hợp resource; có thể bỏ kết quả của ID cũ.
- **Mọi lệnh lưu đã được chấp nhận:** không được tự bỏ chỉ vì state chọn ID đổi; cần chính sách command.
- **State kết quả dùng chung qua nhiều feature:** có thể thuộc Store hoặc service scope rộng hơn; resource chỉ nên đặt ở nơi thực sự sở hữu dữ liệu.
- **Template:** dùng resource Signals trực tiếp hoặc selector Signal, tránh vừa subscribe thủ công vừa tạo bridge khác cho cùng cold source.

## 22. Lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tự `subscribe()` HTTP trong `stream` | HTTP nằm ngoài quyền hủy của resource | Trả trực tiếp Observable |
| Nghĩ `set` nhiều lần luôn tạo đủ request trung gian | Signal có stabilization/scheduling | Test mốc đã subscribe; dùng event stream nếu phải giữ từng thao tác |
| Chỉ assert value B rồi nói A đã bị hủy | Không chứng minh teardown | Assert `Subscriber.closed` hoặc `HttpTestingController.cancelled` |
| Dùng `finalize` như bằng chứng thành công | Nó chạy cả khi error/unsubscribe | Tách nguyên nhân kết thúc, kiểm tra lúc nguồn pending |
| Đổi params nhưng không kiểm tra params undefined | Gửi request thiếu tham số hoặc không có idle | Return `undefined` khi chưa hợp lệ |
| Gọi `reload()` trong getter/template | Có thể tạo hành vi tải lại vô ý | Reload từ sự kiện có chủ đích |
| Đọc `value()` khi chưa có hoặc đang error | Có thể đọc undefined hoặc ném lỗi | Guard bằng `hasValue()`/trạng thái |
| `catchError(() => of([]))` cho mọi lỗi | UI coi lỗi mạng là danh sách rỗng | Giữ error state và thông điệp riêng |
| `shareReplay(refCount:false)` giữ HTTP chạy | Resource unsubscribed nhưng upstream không dừng | Xác định cache policy; dùng refCount khi cần cancel |
| Dùng `from(Promise)` và giả định hủy công việc | Promise có thể vẫn chạy | Observable có teardown/AbortController |
| Cung cấp resource root cho màn hình ngắn hạn | Rời màn hình không destroy resource | Dùng provider theo component/feature đúng scope |
| Dùng resource cho POST thanh toán | Hủy client không bảo đảm server rollback | Action/Effect, idempotency, xác nhận giao dịch |
| Test gọi `expectOne` trước khi resource subscribe | Test fail do scheduling, không phải do logic | Flush công việc Angular/test scheduler đúng mốc |
| Test dùng `whenStable` sai với công việc đang chờ | Test có thể chờ vô hạn nếu pending task cần response | Điều khiển request/clock trực tiếp, dùng TestBed API phù hợp |
| Không kiểm tra lúc component destroy | Dễ sót subscription dài hạn | Test teardown/`cancelled` khi destroy |

## 23. Checklist kiểm thử tính đúng đắn và lifecycle của `rxResource`

Trước khi xem feature hoàn tất, kiểm tra:

1. **Params được khai báo từ Signal nào?** Có trim/validation và trường hợp `undefined` rõ không?
2. **`stream` trả Observable thực sự chứ không tự subscribe?** Teardown có gắn với công việc thật không?
3. **Đã xác minh một lượt tải A được subscribe chưa?** Không bắt đầu test hủy trước khi A tồn tại.
4. **Khi params đổi sang B, A có bị unsubscribe trong lúc còn pending?** Assert trực tiếp.
5. **Sau khi A hủy, B có được subscribe và phát giá trị đúng?** Kiểm tra cả hai.
6. **Response A cố đến muộn có bị bỏ qua?** Dùng nguồn probe hoặc xác nhận HTTP canceled.
7. **Khi params thành undefined, có bỏ lượt tải và dọn luồng cũ?** Test cụ thể.
8. **Reload cùng params có thực hiện lượt tải mới?** Test sau request đã complete.
9. **Khi resource owner bị destroy, inner pending có teardown?** Kiểm tra subscription/cancel.
10. **Nguồn đã complete/error có bị hiểu nhầm với cancel?** `finalize` chạy cho cả ba nguyên nhân.
11. **Nếu có cache/share, upstream có được hủy theo chính sách mong muốn?** Phân biệt downstream và upstream.
12. **Error có được hiển thị riêng empty?** Không biến lỗi thành mảng rỗng thành công.
13. **Có bất kỳ Promise/SDK callback ngoài subscription không?** Kiểm tra AbortController/dispose.
14. **Có đúng một resource instance ở scope mong muốn?** Cẩn thận feature service và root service.
15. **Test có điều khiển effect scheduler và HTTP clock?** Không dựa vào sleep ngẫu nhiên.
16. **Nghiệp vụ có phải là latest-only read hay command cần mọi lần?** Chọn công cụ thích hợp.

### 23.1. Bảng tóm tắt theo sự kiện

| Sự kiện | Kỳ vọng đối với inner Observable |
| --- | --- |
| Params hiệu lực A được xử lý | Subscribe A |
| Params đổi A → B khi A còn active | Unsubscribe A, subscribe B |
| Params đổi A → undefined | Unsubscribe A, không tạo stream mới |
| `reload()` sau lượt tải A hoàn tất | Thực hiện lượt tải mới cho A |
| Observable A complete | Subscription A kết thúc bình thường |
| Observable A error | Resource nhận error, subscription A kết thúc |
| Component owner bị destroy | Dọn subscription của resource còn active |
| `shareReplay` có upstream subscriber khác | Downstream resource dừng, upstream có thể tiếp tục theo ownership |
| Một Promise không hỗ trợ hủy | Subscriber dừng nhưng Promise có thể tiếp tục |
| SDK có teardown đúng | Gọi dispose/unlisten khi subscription kết thúc |

## 24. Bài tập tự luyện

**Bài 1 — Khởi tạo Resource.** Có `selectedId = signal<string | null>(null)` và `api.getById(id)` trả HTTP Observable. Viết `rxResource` sao cho khi ID null thì không tải. Khi user chọn A rồi chọn B, xác định subscription nào phải kết thúc.

**Bài 2 — Thử nghiệm hủy A.** Tạo nguồn `new Observable` ghi vào mảng `started` khi subscribe và `stopped` trong teardown. Thiết kế test: chọn A, bảo đảm A đã subscribe, đổi B trong lúc A pending. Assert tối thiểu điều gì để chứng minh A thật sự bị hủy chứ không chỉ bị bỏ kết quả?

**Bài 3 — HTTP Testing.** Với `HttpResourceHost` ở mục 11, viết test kiểm tra `requestA.cancelled === true` sau khi params chuyển sang B. Vì sao không nên flush A trước khi đổi params?

**Bài 4 — Reload.** HTTP của ID A đã hoàn tất. Người dùng bấm “Thử lại” nhưng ID vẫn là A. Vì sao `id.set(id())` có thể không tạo request mới? Dùng API nào và test số request thế nào?

**Bài 5 — Params không hợp lệ.** Một ô tìm kiếm chỉ gọi API khi query dài ít nhất 3 ký tự. Viết `params` trả `undefined` khi chưa đạt, rồi kiểm thử chuỗi `'' → 'a' → 'ang' → ''`. Khi chuyển về chuỗi rỗng lúc HTTP `ang` pending, điều gì xảy ra?

**Bài 6 — Cache làm sai kỳ vọng hủy.** Một resource trả Observable `http.get(...).pipe(shareReplay({bufferSize:1,refCount:false}))`. Khi resource unsubscribe, request HTTP phía client chắc chắn bị hủy không? Đề xuất chính sách khác nếu cần dừng upstream khi không có consumer.

**Bài 7 — Observable từ SDK.** Một SDK cung cấp `onUpdate(handler)` và `offUpdate(handler)`. Viết `stream` trả Observable có teardown. Kiểm thử chuyển từ ID A sang B làm callback A bị tháo nhưng B vẫn hoạt động.

**Bài 8 — Error và empty.** Một HTTP GET trả `[]` và một HTTP GET trả `503`. UI phải hiển thị điều gì khác nhau? Vì sao `catchError(() => of([]))` có thể là sai ở màn hình này?

**Bài 9 — Destroy trong lúc tải.** Một component đang chờ HTTP thì bị tháo do điều hướng. Viết test `HttpTestingController` assert request bị cancel. Kết luận gì có thể và không thể rút ra về server?

**Bài 10 — Chọn cơ chế.** So sánh hai yêu cầu: (a) xem chi tiết sản phẩm đang chọn, (b) gửi từng giao dịch thanh toán đã được người dùng xác nhận. Yêu cầu nào phù hợp `rxResource`, yêu cầu nào nên dùng event/Effect với cơ chế idempotency? Giải thích theo chính sách hủy.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. `params: () => selectedId() ?? undefined`, `stream: ({params}) => api.getById(params)`. Khi B thay A lúc A active, resource unsubscribe A và subscribe B.
2. Sau khi A đã subscribe, đổi B rồi kiểm tra `stopped.includes('A')` và `oldSubscriber.closed === true` **trước khi A complete**; đồng thời B được subscribe.
3. Giữ A pending, nếu flush trước thì A complete bình thường, không còn subscription active để chứng minh bị hủy.
4. Cùng giá trị có thể không tạo thay đổi Signal. Dùng `resource.reload()` sau lượt đã hoàn tất, kiểm tra HTTP request A lần thứ hai xuất hiện.
5. `params` trả `query.length >= 3 ? query : undefined`. Lúc sang `ang` tạo request; khi về rỗng, lượt `ang` pending bị unsubscribe.
6. Không chắc chắn; `shareReplay` không refCount có thể giữ upstream. Cân nhắc `refCount:true` khi phù hợp và test số consumer còn lại.
7. Trả `new Observable(sub => { const handler = ...; sdk.onUpdate(handler); return () => sdk.offUpdate(handler); })`. Khi A bị thay, teardown của A được gọi.
8. `[]` là dữ liệu thành công rỗng; `503` là lỗi cần thông báo và retry nếu phù hợp. Trả `[]` cho error làm mất phân biệt.
9. Test chứng minh hủy subscription HTTP phía client; không chứng minh backend chưa nhận/đã ngừng xử lý request.
10. (a) Phù hợp resource latest-only read. (b) Phải bảo toàn giao dịch được chấp nhận; dùng handler/Effect, operation ID/idempotency và xác nhận server.

</details>

## Ghi nhớ

- **`rxResource` dùng Signal params để quản lý các lượt tải Observable**, phù hợp với dữ liệu đọc phụ thuộc trạng thái hiện hành.
- **`stream` phải trả về Observable, không tự subscribe.** Chỉ như vậy resource mới thực sự sở hữu subscription và gọi teardown đúng lúc.
- **Khi params đổi và lượt tải mới thay thế lượt cũ, inner Observable cũ được unsubscribe.** Khi params không có giá trị hợp lệ hoặc component owner bị destroy, subscription active cũng cần được dọn.
- **Teardown và `finalize` không đồng nghĩa request thành công**; complete/error/unsubscribe đều có thể khiến teardown chạy. Kiểm thử hủy bằng cách giữ source pending rồi đổi params.
- **`HttpTestingController.cancelled` chứng minh cancellation ở client**, không chứng minh server đã hoàn tác công việc.
- **`shareReplay`, Promise và SDK có thể thay đổi khả năng hủy upstream.** Cần kiểm tra ownership và teardown thực tế, không chỉ kết quả UI.
- **Resource state cần phân biệt loading, dữ liệu rỗng và error.** Dùng `hasValue`, `isLoading`, `error` và `reload` đúng ngữ nghĩa.
- **Latest-only read khác command ghi.** Với lưu/thanh toán, hủy ở client có thể không dừng xử lý phía server; chọn cơ chế event/effect và idempotency phù hợp.
- **Viết test cho nhiều mốc:** bắt đầu A, A pending, đổi B, A bị hủy, B phát dữ liệu, reload, params undefined và destroy.

Khi sử dụng `rxResource`, câu hỏi quan trọng không chỉ là **“dữ liệu nào được hiển thị?”**, mà còn là **“Observable nào đang thật sự được subscribe, lúc nào nó bị thay thế và teardown có dọn đúng tài nguyên không?”** Trả lời được ba điều đó bằng những kiểm thử rõ ràng sẽ giúp ứng dụng Angular kết hợp Signals và RxJS tránh kết quả lỗi thời, hủy công việc đúng lúc và quản lý vòng đời dễ dự đoán hơn.
