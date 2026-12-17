# Truyền abortSignal cho fetch để hủy lượt tải khi tham số thay đổi

Trong màn hình chi tiết sản phẩm, người dùng chọn sản phẩm **A**, rồi nhanh chóng chọn **B**. Yêu cầu tải A vẫn đang chờ máy chủ. Nếu ứng dụng không có chính sách hủy, response A có thể về sau response B, gây tốn băng thông hoặc — với cách cập nhật state thủ công — ghi đè dữ liệu của B. Đây là bài toán điều phối **lượt tải theo tham số phản ứng**.

Angular cung cấp `resource()` để kết hợp **Signals** và công việc bất đồng bộ theo một hợp đồng có trạng thái. Hàm `loader` của resource nhận một `abortSignal` do Angular tạo và quản lý. **Điểm mấu chốt của bài:** chuyển đúng `abortSignal` đó vào tùy chọn `signal` của `fetch`; khi `params` đổi trong lúc đang tải, Angular có thể yêu cầu hủy lượt fetch cũ.

~~~typescript
import { resource, signal } from '@angular/core';

interface Product {
  id: string;
  name: string;
}

const selectedId = signal('A');

// Đặt trong injection context hợp lệ của Angular.
const product = resource({
  params: () => selectedId(),

  loader: async ({ params: id, abortSignal }): Promise<Product> => {
    const response = await fetch(
      '/api/products/' + encodeURIComponent(id),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as Product;
  },
});

// selectedId.set('B') kích hoạt tham số mới;
// resource yêu cầu hủy lượt tải A còn pending.
~~~

Ví dụ mở đầu diễn đạt cơ chế tối thiểu, chưa xác thực cấu trúc JSON trả về. Các ví dụ tiếp theo sẽ thêm kiểm tra dữ liệu, trạng thái UI, hủy khi logout, kiểm thử và cách tránh những hiểu nhầm phổ biến.

Bài thuộc chương **Tải dữ liệu với Signals**, mô-đun **ANGULAR_REACTIVE_PROGRAMMING**, với định hướng tổ chức trạng thái và luồng sự kiện Angular bằng **Signals, RxJS và NgRx**; kết hợp dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy yêu cầu cũ và kiểm thử chuyển đổi trạng thái. Chủ đề trực tiếp là **“Truyền abortSignal cho fetch để hủy lượt tải khi tham số thay đổi”**.

Sau bài này, người học cần có khả năng:

- Giải thích mối liên hệ giữa `params` phản ứng, `loader`, `AbortSignal` và `fetch`.
- Tách bạch *hủy lượt tải cũ*, *từ chối kết quả lỗi thời*, *trạng thái UI* và *hủy nghiệp vụ trên server*.
- Xây dựng component dùng `resource` cho GET với `idle/loading/resolved/reloading/error`.
- Phân biệt `AbortError` với HTTP 4xx/5xx và lỗi parse dữ liệu.
- Dùng khóa phiên và `params: undefined` để tránh tải dữ liệu khi chưa có quyền hoặc sau logout.
- Kiểm thử A → B khi A đang pending, hủy khi component bị phá hủy và response đến muộn.
- Biết khi nào nên chọn `resource`, `httpResource`, `rxResource` hoặc RxJS `switchMap`.

> **Phiên bản API:** tài liệu dùng chữ ký `resource({ params, loader })` và tên trạng thái chuỗi theo tài liệu Angular hiện hành (ổn định từ Angular 22). Những dự án Angular cũ có thể dùng API thử nghiệm/tên tham số khác; cần đối chiếu với phiên bản Angular của dự án trước khi áp dụng, không suy ra phiên bản từ tên thư mục bài học.

## 1. Cơ chế: thay đổi tham số dẫn tới một lượt tải mới

Một resource kết nối ba yếu tố:

1. **`params`:** một phép tính phản ứng đọc Signal và trả về tham số cần tải.
2. **`loader`:** hàm bất đồng bộ thực hiện GET theo tham số của lượt tải hiện hành.
3. **`value/status/error/isLoading`:** các Signal cho phép consumer biết dữ liệu và trạng thái hiện tại.

Khi Signal được đọc trong `params` đổi làm tham số resource đổi, resource bắt đầu quy trình tải cho giá trị mới. Nếu lượt trước còn pending, Angular **abort lượt tải cũ** thông qua `AbortSignal` gắn với lượt đó. Để thao tác HTTP thực sự đáp ứng yêu cầu hủy, hàm loader phải truyền `abortSignal` đến API I/O hỗ trợ hủy, chẳng hạn `fetch(url, { signal: abortSignal })`.

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant S as selectedId Signal
  participant R as Angular resource
  participant F as fetch / browser
  participant API as HTTP API

  U->>S: Chọn A
  S->>R: params = A
  R->>F: fetch(A, signalA)
  F->>API: GET /products/A

  U->>S: Chọn B
  S->>R: params = B
  R->>F: abort signalA
  F-->>R: AbortError / ngừng chờ A
  R->>F: fetch(B, signalB)
  F->>API: GET /products/B
  API-->>F: Response B
  F-->>R: Product B
  R-->>U: state = resolved(B)
~~~

Sơ đồ biểu thị luồng logic. Thời điểm chính xác của việc chạy `params`/`loader` phụ thuộc lịch đồng bộ hóa của Angular; không nên giả định mỗi lệnh `set` liên tiếp đồng bộ đều sinh một HTTP request riêng.

### Hủy fetch không có nghĩa server bị rollback

Nếu browser đã gửi yêu cầu A, sau đó người dùng chọn B và AbortSignal A bị abort:

- Browser có thể chấm dứt phần mạng/đọc body còn chờ và `fetch` thường reject với tên lỗi `AbortError`.
- Resource không còn coi A là lượt tải hiện hành.
- **Server có thể đã nhận và xử lý A** trước khi biết client ngừng chờ; không có bảo đảm rollback, đặc biệt với thao tác ghi.
- Hủy GET là một cách giảm công việc không cần thiết và bảo vệ tính nhất quán phía consumer; **không phải** cơ chế cấp quyền hoặc transaction của server.

Đó cũng là lý do `resource` được thiết kế chủ yếu cho thao tác **đọc**; không nên dùng loader tự động bị hủy cho việc chuyển tiền, tạo đơn, xác nhận thanh toán hoặc các mutation mà việc hủy client có thể khiến kết quả nghiệp vụ không rõ ràng.

## 2. Phân biệt AbortController, AbortSignal và quyền sở hữu

Web Platform tách hai vai trò:

- **`AbortController`:** đối tượng có phương thức `abort()` để yêu cầu hủy.
- **`AbortSignal`:** đối tượng có `aborted` và sự kiện `abort`, dùng để **truyền tín hiệu hủy đến công việc**.
- **`fetch`:** nhận `AbortSignal` qua thuộc tính `signal` trong `RequestInit`.

Ví dụ thuần JavaScript:

~~~typescript
const controller = new AbortController();

const pending = fetch('/api/products/A', {
  signal: controller.signal,
});

// Consumer quyết định không còn cần yêu cầu.
controller.abort();

// pending có thể reject với AbortError nếu request còn chờ.
pending.catch((error: unknown) => {
  if (error instanceof DOMException && error.name === 'AbortError') {
    console.log('Yêu cầu đã bị hủy.');
    return;
  }

  console.error('Lỗi khác:', error);
});
~~~

Nhưng với Angular `resource`, **bạn không cần tự tạo AbortController cho mỗi lượt loader**. Angular đã tạo/quản lý tín hiệu phù hợp; loader nhận `abortSignal` và chỉ cần **chuyển tiếp**:

~~~typescript
loader: ({ params, abortSignal }) =>
  fetch(makeUrl(params), {
    signal: abortSignal,
  })
~~~

**Không có `abortSignal.abort()`:** `AbortSignal` không sở hữu phương thức này. Nếu tự dựng một `AbortController` khác rồi đưa `controller.signal` vào fetch mà bỏ qua `abortSignal` của resource, bạn đã làm mất liên hệ giữa **thay đổi params** và **hủy fetch**.

Nếu phải truyền qua nhiều hàm, hãy nhận tham số `signal: AbortSignal` và chuyển nguyên vẹn xuống lớp thực hiện fetch:

~~~typescript
interface Product {
  id: string;
  name: string;
}

async function fetchProduct(
  id: string,
  signal: AbortSignal,
): Promise<Product> {
  const response = await fetch(
    '/api/products/' + encodeURIComponent(id),
    { signal }
  );

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  return await response.json() as Product;
}

// Trong resource({ ... }):
// loader: ({params: id, abortSignal}) =>
//   fetchProduct(id, abortSignal)
~~~

Như vậy, mọi tầng đều dùng đúng tín hiệu mà resource đã cấp cho lượt tải hiện hành.

## 3. params phản ứng: undefined làm resource ở trạng thái idle

`params` là hàm đọc Signal để xác định **lượt tải hiện hành**. Khi trả `undefined`, resource không chạy loader và chuyển sang trạng thái `idle`. Điều này rất quan trọng lúc chưa chọn ID, chưa có token/phiên hợp lệ, hoặc màn hình đã đăng xuất.

~~~typescript
import { resource, signal } from '@angular/core';

interface Product {
  id: string;
  name: string;
}

const selectedId = signal<string | null>(null);

const product = resource({
  params: () => {
    const id = selectedId()?.trim();
    return id ? id : undefined;
  },

  loader: async ({ params: id, abortSignal }): Promise<Product> => {
    const response = await fetch(
      '/api/products/' + encodeURIComponent(id),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as Product;
  },
});

// Ban đầu selectedId là null: resource idle, không gọi fetch.
// selectedId.set('A'): bắt đầu tải A.
// selectedId.set('B') khi A pending: yêu cầu hủy A, tải B.
// selectedId.set(null): hủy lượt đang tải và quay về idle.
~~~

Điểm phải phân biệt:

| `params` trả về | Resource hiểu là | Loader có được gọi? |
|---|---|---|
| `undefined` | Không có tham số hợp lệ; `idle` | Không |
| `'A'` | Tải theo ID A | Có |
| `'B'` | Tải theo ID B | Có khi tham số đổi |
| `{ id: 'A' }` | Object tham số hợp lệ | Có khi tham số được nhận là thay đổi |
| `{ id: undefined }` | **Vẫn là một object** tham số | Có thể chạy với ID `undefined` |
| `''` | Một chuỗi rỗng nhưng vẫn là giá trị đã định nghĩa | Không tự có nghĩa `idle` |

Vì vậy, nếu muốn **ngừng tải**, trả `undefined` ở **toàn bộ giá trị params**, không chỉ trả một object có field rỗng.

### Chọn tham số ổn định để tránh tải lại vô nghĩa

~~~typescript
// Ưu tiên giá trị primitive khi chỉ cần một ID:
params: () => this.productId()

// Khi cần nhiều trường:
params: () => ({
  productId: this.productId(),
  locale: this.locale(),
})
~~~

Khi dùng object, cần ý thức về **identity/equality**: trả object mới có thể khiến resource nhận thấy tham số mới dù các field nhìn có vẻ giống nhau, tùy lịch cập nhật và chiến lược equality. Nên chỉ đọc đúng những Signal ảnh hưởng kết quả, tránh trả toàn bộ object route/config thay đổi ở các trường không liên quan. Không đặt `Date.now()`, giá trị ngẫu nhiên hoặc mutation không kiểm soát trong `params`.

## 4. Component Angular đầy đủ: chọn A/B và truyền abortSignal cho fetch

Giả sử backend có endpoint GET `/api/products/:id` trả JSON như:

~~~json
{
  "id": "A",
  "name": "Sản phẩm A",
  "price": 125000
}
~~~

Để tránh việc TypeScript annotation che dữ liệu không hợp lệ lúc runtime, ta xác thực tối thiểu trước khi cho kết quả vào UI:

~~~typescript
interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

function isProduct(value: unknown): value is Product {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;

  return typeof record['id'] === 'string'
    && typeof record['name'] === 'string'
    && typeof record['price'] === 'number'
    && Number.isFinite(record['price']);
}
~~~

Component hoàn chỉnh (đặt `Product` và `isProduct` cùng file hoặc import từ module riêng):

~~~typescript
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

function isProduct(value: unknown): value is Product {
  if (typeof value !== 'object' || value === null) {
    return false;
  }

  const data = value as Record<string, unknown>;

  return typeof data['id'] === 'string'
    && typeof data['name'] === 'string'
    && typeof data['price'] === 'number'
    && Number.isFinite(data['price']);
}

@Component({
  selector: 'app-product-detail',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <nav aria-label="Chọn sản phẩm">
      <button type="button" (click)="select('A')">Sản phẩm A</button>
      <button type="button" (click)="select('B')">Sản phẩm B</button>
      <button type="button" (click)="clear()">Bỏ chọn</button>
      <button type="button" (click)="refresh()">Tải lại</button>
    </nav>

    @if (product.status() === 'idle') {
      <p>Chưa chọn sản phẩm.</p>
    } @else if (product.status() === 'error') {
      <p role="alert">Không thể tải sản phẩm.</p>
    } @else {
      @if (product.isLoading()) {
        <p role="status">Đang tải dữ liệu...</p>
      }

      @if (product.hasValue()) {
        <article>
          <h2>{{ product.value().name }}</h2>
          <p>Mã: {{ product.value().id }}</p>
          <p>Giá: {{ product.value().price }} VND</p>
        </article>
      }
    }
  `,
})
export class ProductDetailComponent {
  readonly selectedId = signal<string | null>(null);

  readonly product = resource({
    params: () => {
      const id = this.selectedId()?.trim();
      return id ? id : undefined;
    },

    loader: async (
      { params: id, abortSignal }
    ): Promise<Product> => {
      const response = await fetch(
        '/api/products/' + encodeURIComponent(id),
        {
          method: 'GET',
          headers: { Accept: 'application/json' },
          signal: abortSignal, // QUAN TRỌNG.
        }
      );

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      const payload: unknown = await response.json();

      if (!isProduct(payload) || payload.id !== id) {
        throw new Error('Dữ liệu sản phẩm không đúng yêu cầu');
      }

      return payload;
    },
  });

  select(id: string): void {
    this.selectedId.set(id);
  }

  clear(): void {
    // params trở thành undefined -> idle.
    this.selectedId.set(null);
  }

  refresh(): void {
    // reload() trả false nếu không có lượt tải phù hợp.
    this.product.reload();
  }
}
~~~

**Các điểm quan trọng của ví dụ:**

1. `selectedId` là writable Signal đại diện **ý định chọn sản phẩm**; không cần một `selectedProduct` writable khác được đồng bộ thủ công.
2. `params` trả một **string nguyên thủy** hoặc `undefined`, tránh object tham số không ổn định khi chỉ cần ID.
3. `loader` nhận `abortSignal` do Angular cấp, truyền **trực tiếp** xuống `fetch`.
4. `response.ok` phân biệt HTTP 2xx với 404/500; `fetch` không tự reject chỉ vì HTTP trả lỗi.
5. `await response.json()` nằm trong đường xử lý fetch có hỗ trợ hủy cả lúc đang đọc body.
6. `isProduct` giúp kiểm tra kiểu dữ liệu thực; `payload.id === id` là kiểm tra đối chiếu ID đơn giản, **không thay thế phân quyền server**.
7. Template hiển thị `idle`, `error`, trạng thái tải và dữ liệu; chỉ đọc `product.value()` sau khi `hasValue()` bảo đảm hợp lệ.
8. Khi `reload()` đang chạy trên cùng tham số, Angular có thể giữ giá trị trước đó (`reloading`), nên UI có thể cùng lúc thấy dữ liệu và dòng “Đang tải”.
9. Resource được tạo trong ngữ cảnh component; vòng đời resource gắn với owner, tránh tồn tại không kiểm soát sau khi rời màn hình.

**Ranh giới quyền:** API server phải xác thực và phân quyền đúng người dùng; `payload.id === id` không chứng minh user có quyền xem sản phẩm. Với dữ liệu riêng tư, cần bổ sung ranh giới phiên như mục sau của bài.

## 5. Diễn tiến A → B: phân biệt hủy, tải mới và phản hồi muộn

Giả sử thời điểm minh họa:

| Thời điểm tương đối | Sự kiện | Resource / fetch |
|---|---|---|
| t = 0 ms | Chọn A | `params = 'A'`; loader tạo fetch A với signal A |
| t = 40 ms | A vẫn pending | Có thể đang ở `loading` |
| t = 70 ms | Chọn B | `params` đổi, resource abort signal A |
| t = 71 ms trở đi | Browser nhận abort | fetch A có thể reject `AbortError` |
| t = 72 ms trở đi | Loader B bắt đầu | Fetch B dùng **signal B riêng** |
| t = 120 ms | B trả thành công | Resource nhận và hiển thị B |
| t = 300 ms | Server A có thể vẫn hoàn tất công việc phía server | Không được xem đây là dữ liệu hiện hành của B |

Các con số chỉ là ví dụ giải thích **thứ tự**. Không phải cam kết Angular, browser và server sẽ xử lý chính xác theo các mốc này.

~~~text
           t0           t70                t120
User       chọn A        chọn B             xem B
             |             |                   |
params       A             B                   B
             |             |                   |
fetch A      [--- pending --X AbortSignal A]  |
fetch B                    [----- pending ------> thành công]
resource     loading A     loading B           resolved B

X: A không còn là lượt tải hợp lệ; Browser được yêu cầu abort.
~~~

Bốn phát biểu cần tách bạch:

- **Abort request A:** yêu cầu môi trường dừng I/O A khi có thể.
- **Không commit A:** resource gắn result với lượt tải hiện hành, tránh đưa A trở lại UI của B.
- **Tải B:** tạo lượt mới với tham số mới, không dùng lại AbortSignal A đã bị abort.
- **Server-side cancellation:** không được bảo đảm chỉ nhờ `AbortSignal` ở browser.

Một `AbortSignal` sau khi đã bị abort không thể “reset” để dùng cho lượt khác. Angular quản lý một tín hiệu phù hợp cho từng lượt tải; code ứng dụng chỉ chuyển tiếp tín hiệu đó.

## 6. Trạng thái của resource và cách đọc an toàn

Resource cung cấp các Signal:

| API | Ý nghĩa |
|---|---|
| `value()` | Giá trị gần nhất theo ngữ nghĩa trạng thái; mặc định có thể là `undefined` |
| `hasValue()` | Kiểm tra resource có giá trị để đọc an toàn và hỗ trợ type narrowing |
| `status()` | Trạng thái chi tiết: `idle`, `loading`, `resolved`, `reloading`, `error`, `local` |
| `isLoading()` | Có lượt tải/reload đang xử lý |
| `error()` | Lỗi của lượt tải hiện hành nếu có |
| `reload()` | Đề nghị tải lại tham số hiện hành; trả boolean cho biết có khởi động reload hay không |
| `destroy()` | Hủy thủ công resource và các lượt đang chờ, đưa về `idle` khi thực sự không còn dùng |

Các trạng thái hiện hành:

| `status()` | Tình huống | Có nên đọc `value()` trực tiếp? |
|---|---|---|
| `'idle'` | `params` không hợp lệ/`undefined`; không chạy loader | Thông thường không có dữ liệu, dùng `hasValue` |
| `'loading'` | Lần tải mới do `params` đổi | Thường chưa có dữ liệu của tham số mới |
| `'resolved'` | Loader hoàn tất | Có giá trị nếu `hasValue()` |
| `'reloading'` | Reload cùng tham số đang chạy | Có thể **giữ giá trị trước**; hiển thị cùng nhãn refreshing |
| `'error'` | Loader thất bại | **Không đọc `value()` không kiểm tra**; có thể ném lỗi |
| `'local'` | Giá trị được cập nhật tường minh bằng `set`/`update` | Chỉ dùng khi ứng dụng chủ ý có local state trong resource |

**Không viết:** `const productName = computed(() => product.value().name)` nếu chưa kiểm tra `hasValue()`. Khi `idle/loading`, giá trị có thể `undefined`; khi `error`, việc đọc `value()` có thể **ném lỗi**.

~~~typescript
import { computed } from '@angular/core';

// product là ResourceRef<Product | undefined>.
const displayName = computed(() =>
  product.hasValue()
    ? product.value().name
    : 'Chưa có dữ liệu'
);

const isRefreshing = computed(() =>
  product.status() === 'reloading'
);
~~~

Với dữ liệu nhạy cảm, trạng thái `reloading` cần chính sách cẩn thận: việc giữ lại giá trị cũ có thể phù hợp khi **refresh cùng user/cùng quyền**, nhưng không phù hợp để hiển thị dữ liệu người A trong phiên B. Khi phiên đổi, phải đổi `params` theo ranh giới phiên, vô hiệu hóa các cache riêng tư và đặt UI vào trạng thái không chứa dữ liệu A.

## 7. HTTP 404/500 khác với AbortError và lỗi JSON

`fetch` không tự reject khi server trả HTTP 404 hoặc 500; Promise vẫn resolve thành `Response`. Muốn coi đó là lỗi tải, cần kiểm tra `response.ok` rồi tự throw. Ngược lại, abort khi fetch/body còn pending thường làm Promise reject với `DOMException` tên `AbortError`.

~~~typescript
interface Product {
  id: string;
  name: string;
}

async function loadProduct(
  id: string,
  abortSignal: AbortSignal,
): Promise<Product> {
  try {
    const response = await fetch(
      '/api/products/' + encodeURIComponent(id),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    const value: unknown = await response.json();

    if (
      typeof value !== 'object'
      || value === null
      || typeof (value as Record<string, unknown>)['name'] !== 'string'
    ) {
      throw new Error('Dữ liệu sản phẩm không hợp lệ');
    }

    return value as Product;
  } catch (error: unknown) {
    if (abortSignal.aborted) {
      // Đây là lượt đã bị hủy. Không tạo "success giả".
      throw error;
    }

    // HTTP/network/parse/validation error vẫn phải được quan sát.
    throw error;
  }
}
~~~

`catch` ở ví dụ minh họa để thấy hai đường hủy/lỗi; vì cả hai đều `throw` lại, code thực có thể bỏ hẳn `try/catch` và để resource quản lý trạng thái lỗi. Nếu cần phân loại lỗi/ghi log, có thể kiểm tra `error instanceof DOMException && error.name === 'AbortError'`, đồng thời dùng `abortSignal.aborted` để biết lượt hiện hành đã bị yêu cầu hủy. Không nên coi mọi `AbortError` là một lỗi API cần hiển thị, đặc biệt khi người dùng đã chủ động chuyển sang B.

### Lỗi parse và response shape

- `response.json()` có thể throw nếu body không phải JSON hợp lệ.
- `http.get<Product>()` hoặc `as Product` là chú thích kiểu TypeScript, không tự xác thực dữ liệu JSON runtime.
- Một HTTP 204 không có body có thể làm `response.json()` không đọc được; cần xử lý theo hợp đồng API thực tế.
- Trả `null` hay mảng rỗng như fallback cho mọi lỗi có thể làm UI tưởng “không có sản phẩm” thay vì hiển thị lỗi.

**Quan trọng:** tránh pattern `catch { return defaultProduct; }` trong resource loader nếu mục đích là cho resource biết **request thất bại**, nhất là với dữ liệu người dùng. Nếu trả một object thành công giả cho lượt đã abort, người đọc có thể không thấy vì resource bỏ kết quả cũ, nhưng code bên ngoài loader vẫn có thể thực hiện side effect sai.

## 8. Truyền AbortSignal qua các tầng service

Trong dự án, code fetch thường ở API service, không nằm trực tiếp trong component. Khi đó, loader vẫn cần chuyển tiếp **cùng một tín hiệu** qua mọi hàm:

~~~typescript
import { Injectable } from '@angular/core';

interface Product {
  id: string;
  name: string;
}

@Injectable({ providedIn: 'root' })
export class ProductApi {
  loadById(
    id: string,
    signal: AbortSignal,
  ): Promise<Product> {
    return this.fetchJson(
      '/api/products/' + encodeURIComponent(id),
      signal
    );
  }

  private async fetchJson(
    url: string,
    signal: AbortSignal,
  ): Promise<Product> {
    const response = await fetch(url, { signal });

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as Product;
  }
}
~~~

~~~typescript
import { Component, inject, resource, signal } from '@angular/core';
import { ProductApi } from './product-api.service';

@Component({
  selector: 'app-product-view',
  standalone: true,
  template: `<p>{{ product.status() }}</p>`,
})
export class ProductViewComponent {
  private readonly api = inject(ProductApi);
  readonly id = signal('A');

  readonly product = resource({
    params: () => this.id(),
    loader: ({ params: id, abortSignal }) =>
      this.api.loadById(id, abortSignal),
  });
}
~~~

API service nhận `AbortSignal` **từ caller** nên không cần tạo controller khác. Nếu tầng HTTP sử dụng thư viện riêng, cần xác minh thư viện đó hỗ trợ tín hiệu hủy và sử dụng đúng tên tùy chọn; không phải mọi Promise tùy biến đều có khả năng ngừng thực thi.

**Giới hạn an toàn:** truyền `AbortSignal` giúp nguồn I/O dừng đúng lúc, nhưng không tự thay thế bảo vệ phía người nhận. Nếu API có cache dùng chung cho nhiều tài khoản, response cũ có thể bị phát lại từ cache khác. Vẫn cần cache key theo user/tenant/session và phân quyền server.

## 9. Debounce và hủy là hai vấn đề khác nhau

Trong ô tìm kiếm, người dùng có thể gõ rất nhanh. `resource` bảo đảm luồng tải đi theo `params` mà nó **nhận được**, nhưng không có nhiệm vụ đợi người dùng ngừng gõ. Nếu `params` đọc trực tiếp chuỗi query và mỗi ký tự được Angular ổn định thành một tham số mới, nhiều GET có thể khởi động và bị abort liên tiếp.

Để giảm số request, có thể kết hợp RxJS `debounceTime` với `toObservable`/`toSignal`, rồi dùng Signal đã debounce làm `params` của resource:

~~~typescript
import {
  ChangeDetectionStrategy,
  Component,
  resource,
  signal,
} from '@angular/core';
import {
  toObservable,
  toSignal,
} from '@angular/core/rxjs-interop';
import {
  debounceTime,
  distinctUntilChanged,
  map,
} from 'rxjs';

interface Product {
  id: string;
  name: string;
}

@Component({
  selector: 'app-debounced-search',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <input
      type="search"
      aria-label="Từ khóa tìm kiếm"
      [value]="query()"
      (input)="onInput($event)"
    />

    @if (results.status() === 'idle') {
      <p>Nhập từ khóa để tìm.</p>
    } @else if (results.isLoading()) {
      <p role="status">Đang tìm...</p>
    } @else if (results.hasValue()) {
      <p>Có {{ results.value().length }} kết quả.</p>
    } @else if (results.error()) {
      <p role="alert">Tìm kiếm thất bại.</p>
    }
  `,
})
export class DebouncedSearchComponent {
  readonly query = signal('');

  readonly debouncedQuery = toSignal(
    toObservable(this.query).pipe(
      map((value) => value.trim()),
      debounceTime(300),
      distinctUntilChanged()
    ),
    { initialValue: '' }
  );

  readonly results = resource({
    params: () => this.debouncedQuery() || undefined,

    loader: async (
      { params: query, abortSignal }
    ): Promise<Product[]> => {
      const response = await fetch(
        '/api/products?q=' + encodeURIComponent(query),
        { signal: abortSignal }
      );

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      return await response.json() as Product[];
    },
  });

  onInput(event: Event): void {
    this.query.set((event.target as HTMLInputElement).value);
  }
}
~~~

`initialValue: ''` ở đây phù hợp vì người dùng chưa tìm kiếm và `params` sẽ trả `undefined` để resource `idle`. Với API thật, cần kiểm tra cấu trúc JSON hoặc dùng schema validation như ví dụ trước.

**Lưu ý quan trọng về thứ tự hủy:** nếu fetch A còn pending và người dùng bắt đầu gõ B, `debouncedQuery` có thể vẫn giữ A trong 300 ms. Vì thế **request A chỉ bị abort khi giá trị B đã đi qua debounce**. Nếu sản phẩm yêu cầu ẩn kết quả A **ngay từ ký tự đầu tiên**, phải bổ sung state/điều kiện UI dựa trên `query()` thô (ví dụ không hiển thị dữ liệu khi `query().trim() !== debouncedQuery()`) hoặc điều chỉnh thiết kế trigger. Không nên nhầm “debounce input” với “cancel ngay khi bàn phím phát event”.

Sơ đồ:

~~~text
query raw:       A ---- B ---- Bo ---- Book
                      |                |
                      |                +-- dừng gõ đủ 300ms
                      v
debouncedQuery:  A ------------------- Book
                  |                     |
fetch:            A đang chờ ---------- X abort A
                                        Book bắt đầu

Trong khoảng chờ debounce, A vẫn là params hiện hành.
~~~

Cũng không có bảo đảm rằng mọi lệnh `query.set` liên tiếp đều đến `toObservable` thành từng emission riêng; cơ chế ổn định hóa Signals có thể gộp các cập nhật đồng bộ.

## 10. Nhiều request cùng liên quan một màn hình: key và identity

Một resource thường đại diện cho **một truy vấn hiện hành**. Nếu kết quả còn phụ thuộc ngôn ngữ, workspace hoặc chế độ xem, tất cả chiều ảnh hưởng response cần xuất hiện trong `params`:

~~~typescript
import { resource, signal } from '@angular/core';

const id = signal('A');
const locale = signal<'vi' | 'en'>('vi');
const workspaceId = signal('workspace-1');

const product = resource({
  params: () => ({
    id: id(),
    locale: locale(),
    workspace: workspaceId(),
  }),

  loader: async ({ params, abortSignal }) => {
    const query = new URLSearchParams({
      locale: params.locale,
      workspace: params.workspace,
    });

    const url =
      '/api/products/' + encodeURIComponent(params.id)
      + '?' + query.toString();

    const response = await fetch(url, {
      signal: abortSignal,
    });

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return await response.json() as {
      id: string;
      name: string;
    };
  },
});
~~~

Nếu chỉ đưa `id` vào params nhưng tên hiển thị khác nhau theo `locale`, đổi ngôn ngữ sẽ không kích hoạt tải lại đúng kết quả. Ngược lại, nếu `params` vô tình đọc quá nhiều Signals không liên quan, việc thay đổi một cờ UI cũng có thể tạo request thừa.

Khi tính `params` thành object, **đừng gộp mọi thứ** mà quên ranh giới phiên. Một ID sản phẩm xuất hiện ở hai workspace chưa chắc mang cùng quyền truy cập. Server phải là nơi phân quyền; khóa request phía client chỉ giúp tránh kết quả/cached state lẫn nhau.

## 11. Logout hoặc đổi tài khoản: abortSignal chỉ là một lớp phòng vệ

Hủy fetch A khi ID đổi sang B giúp ngăn công việc thừa. Nhưng dữ liệu tài khoản đòi hỏi ranh giới rộng hơn: **A logout rồi B login** không được phép tiếp tục thấy hồ sơ A từ một `resource` hoặc cache root còn sống.

Nên đưa **scope phiên** vào `params`, trả `undefined` khi không còn phiên hợp lệ và xóa dữ liệu riêng tư đang lưu ở các tầng khác.

~~~typescript
import { Injectable, resource, signal } from '@angular/core';

interface AuthScope {
  readonly userId: string;
  readonly epoch: number;
}

interface PrivateOrder {
  readonly id: string;
  readonly ownerId: string;
  readonly amount: number;
}

@Injectable({ providedIn: 'root' })
export class OrderDetailFacade {
  // Dữ liệu này chỉ là scope UI đã được auth layer xác minh;
  // không phải chỗ lưu access token.
  readonly scope = signal<AuthScope | null>(null);
  readonly orderId = signal<string | null>(null);

  readonly order = resource({
    params: () => {
      const currentScope = this.scope();
      const id = this.orderId()?.trim();

      return currentScope && id
        ? {
            userId: currentScope.userId,
            epoch: currentScope.epoch,
            id,
          }
        : undefined;
    },

    loader: async (
      { params, abortSignal }
    ): Promise<PrivateOrder> => {
      const response = await fetch(
        '/api/orders/' + encodeURIComponent(params.id),
        {
          signal: abortSignal,
          credentials: 'same-origin',
          cache: 'no-store',
        }
      );

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      const order = await response.json() as PrivateOrder;

      // Kiểm tra bổ sung để không commit nhầm khi API/cache lỗi.
      const now = this.scope();

      if (
        abortSignal.aborted
        || !now
        || now.epoch !== params.epoch
        || now.userId !== params.userId
        || order.ownerId !== params.userId
      ) {
        throw new Error('Lượt tải không còn thuộc phiên hiện hành');
      }

      return order;
    },
  });

  localLogout(): void {
    // Bước này thực hiện ngay, không chờ request logout server.
    this.scope.set(null);
    this.orderId.set(null);
    // Cần reset các Signals/Store/cache cá nhân khác.
    // Auth coordinator còn phải xóa/thu hồi credentials phù hợp.
  }
}
~~~

Ví dụ này nhấn mạnh nguyên tắc, không phải hệ thống authentication đầy đủ. `userId/epoch` chỉ hỗ trợ cô lập state client; backend vẫn phải kiểm tra session và quyền với từng order. Truyền `credentials: 'same-origin'` phù hợp cho cookie same-origin nếu auth hệ thống dùng cookie; thực tế phải chọn credential mode và các biện pháp CSRF theo kiến trúc. Tránh đưa token bí mật vào `params` hay URL.

**Ba lớp bảo vệ cùng lúc:**

1. **Resource/AbortSignal:** hủy lượt tải trước khi scope bị thay.
2. **Epoch guard:** từ chối commit của async code A nếu callback vẫn hoàn tất sau logout hoặc đổi account.
3. **Reset state/cache:** xóa dữ liệu A khỏi Signals, NgRx Store, `shareReplay`, persisted storage và các nơi khác theo chính sách.

Khi `scope.set(null)`, `params` trả `undefined` khiến resource `idle`; nhưng điều đó không **tự xóa** mọi bản sao dữ liệu A đã lưu trong một Signal/service/Store khác. Dữ liệu nhạy cảm phải có chiến lược reset rõ ràng.

Một request đã được server xử lý có thể tiếp tục dù browser abort. Client cancellation không thay thế kiểm tra phân quyền ở server hoặc cơ chế chống trùng/rollback cho nghiệp vụ.

## 12. Vòng đời component, DestroyRef và hủy thủ công

Khi `resource` được tạo trong **injection context của component**, resource gắn với vòng đời context đó. Khi component bị hủy, Angular có thể hủy lượt tải đang chờ; nếu loader đã chuyển `abortSignal` vào fetch, request được thông báo hủy.

~~~typescript
import {
  Component,
  resource,
  signal,
} from '@angular/core';

@Component({
  selector: 'app-route-product',
  standalone: true,
  template: `
    <p>Trạng thái: {{ product.status() }}</p>
  `,
})
export class RouteProductComponent {
  readonly id = signal('A');

  readonly product = resource({
    params: () => this.id(),
    loader: async ({ params: id, abortSignal }) => {
      const response = await fetch(
        '/api/products/' + encodeURIComponent(id),
        { signal: abortSignal }
      );

      if (!response.ok) {
        throw new Error('HTTP ' + response.status);
      }

      return await response.json() as { id: string };
    },
  });
}
~~~

Chuyển route khiến component này thực sự bị hủy thì resource cũng không còn owner; **không cần tự tạo một `Subject<void>` chỉ để gọi `takeUntil` cho native fetch**. Nếu resource được khai báo trong **root service**, nó có thể tiếp tục sống qua các route; khi đó phạm vi của resource không phải phạm vi của từng consumer component. Hãy chọn owner theo nhu cầu chia sẻ.

`ResourceRef.destroy()` cho phép **hủy thủ công và đưa resource về idle**. Nhưng đừng gọi `destroy()` để “hủy một request A nhưng vẫn dùng resource cũ cho B” — đó là khác với thao tác thay `params`. Để chuyển từ A sang B, chỉ thay Signal tham số; Angular sẽ quản lý lượt cũ và lượt mới. Để tạm dừng vì bỏ chọn, trả `undefined` từ `params`.

### AbortSignal với tài nguyên không phải fetch

Một loader có thể thực hiện thêm timer hoặc thao tác async khác. Khi cần hủy riêng các tài nguyên này, phải đăng ký handler với `abortSignal` hoặc dùng API hỗ trợ `signal`:

~~~typescript
function delay(
  ms: number,
  signal: AbortSignal
): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(new DOMException('Aborted', 'AbortError'));
      return;
    }

    const timer = setTimeout(() => {
      signal.removeEventListener('abort', onAbort);
      resolve();
    }, ms);

    function onAbort(): void {
      clearTimeout(timer);
      signal.removeEventListener('abort', onAbort);
      reject(new DOMException('Aborted', 'AbortError'));
    }

    signal.addEventListener('abort', onAbort, { once: true });
  });
}

// Trong resource loader:
// await delay(250, abortSignal);
// const response = await fetch(url, { signal: abortSignal });
~~~

Hàm `delay` minh họa cách một Promise tùy biến **thực sự hợp tác với hủy**: dừng timer và reject. Nếu Promise tự tạo không quan tâm `abortSignal`, resource không thể ép đoạn code ấy ngừng chạy chỉ bằng cách đổi params. Với tác vụ CPU dài, hủy còn có thể cần kiểm tra `signal.aborted` giữa các đợt xử lý hoặc dùng Web Worker theo chính sách riêng.

## 13. resource, httpResource, rxResource và switchMap: chọn đúng công cụ

Angular và RxJS cung cấp nhiều cách giải bài toán **lượt tải mới thay lượt tải cũ**. Chúng khác nhau về cách khai báo nguồn và vòng đời.

| Công cụ | Nguồn tải | Điều kiện thay công việc cũ | Khi nên dùng |
|---|---|---|---|
| `resource` trong `@angular/core` | Promise/async loader tùy biến, thường native `fetch` | Reactive `params` đổi; `abortSignal` thông báo hủy | Công việc đọc một lần, muốn state dạng Signals |
| `httpResource` trong `@angular/common/http` | Angular `HttpClient`, qua HTTP stack/interceptors | Reactive request thay đổi, hủy HTTP đang chờ | HTTP GET trong Angular đã dùng interceptors |
| `rxResource` trong `@angular/core/rxjs-interop` | Loader trả Observable | Thay params làm ngừng subscription inner cũ | Dự án đã có service/pipeline RxJS cần đưa vào Resource |
| `switchMap` của RxJS | Observable đầu vào và inner Observable | Emission mới hủy subscription inner trước | Tương tác phức tạp, debounce, retry, streaming, Effects |
| `AbortController` thủ công | API nhận AbortSignal | Code tự quyết định lúc gọi `abort()` | Mã ngoài Angular Resource hoặc điều phối tùy biến |

### Đối chiếu ba cách khai báo ngắn

~~~typescript
import { resource, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { rxResource } from '@angular/core/rxjs-interop';
import { HttpClient } from '@angular/common/http';

// Đặt trong injection context của component/service.
const id = signal('A');

// 1) Native fetch: phải chuyển abortSignal xuống RequestInit.
const viaFetch = resource({
  params: () => id(),
  loader: async ({ params, abortSignal }) => {
    const response = await fetch(
      '/api/products/' + encodeURIComponent(params),
      { signal: abortSignal }
    );

    if (!response.ok) {
      throw new Error('HTTP ' + response.status);
    }

    return response.json() as Promise<unknown>;
  },
});

// 2) Angular HttpClient: request phản ứng và tự quản lý cancellation.
const viaHttp = httpResource(
  () => '/api/products/' + encodeURIComponent(id())
);

// 3) RxJS: http là HttpClient đã được inject.
const viaRx = rxResource({
  params: () => id(),
  stream: ({ params }) =>
    http.get('/api/products/' + encodeURIComponent(params)),
});
~~~

Đoạn so sánh được viết theo hợp đồng API hiện hành; `http` trong ví dụ `rxResource` là `HttpClient` được inject từ ngữ cảnh Angular. Các resource được khai báo một lần trong injection context, không khởi tạo lại trong getter hoặc mỗi lần render.

**Khác biệt quan trọng về middleware:** native `fetch` không tự đi qua các `HttpInterceptor` đã cấu hình cho Angular `HttpClient`. Nếu auth header, CSRF, retry, telemetry hoặc base URL đang được quản lý bằng interceptors, dùng `httpResource` hoặc `HttpClient` qua RxJS thường thích hợp hơn, trừ khi bạn chủ động triển khai logic tương đương cho fetch.

Trong một pipeline RxJS, `switchMap` hủy **subscription** inner. Mức độ dừng mạng phụ thuộc vào nguồn: `HttpClient` có teardown phù hợp, còn một `Promise` bọc trong `from(...)` không tự có khả năng ngừng công việc đang chạy. Đây là điểm khác với `fetch({ signal: abortSignal })`, nơi API nhận tín hiệu hủy thực sự.

### Không dùng resource loader cho thao tác ghi dễ bị hủy

~~~typescript
// Không nên biến mutation thành resource tự reload theo params:
// resource({
//   params: () => selectedOrderId(),
//   loader: ({ params }) =>
//     fetch('/api/payments', {
//       method: 'POST',
//       body: JSON.stringify({ orderId: params }),
//     }),
// });
~~~

Thao tác POST có thể bị gọi lại hoặc bị hủy phía client khi params đổi, tạo trạng thái nghiệp vụ khó xác định. Với tạo đơn/thanh toán, dùng **command rõ ràng**, API idempotency và cơ chế xác nhận kết quả; không dựa vào cancellation của resource cho rollback.

## 14. Reload khác thay params; tránh giữ dữ liệu sai phạm vi

Gọi `resource.reload()` là yêu cầu tải lại với tham số hiện tại; khi reload, trạng thái `reloading` có thể **giữ giá trị đã resolve trước đó** để UI hiển thị trong khi đang refresh.

~~~typescript
// Trong component có product = resource(...):
refresh(): void {
  if (this.product.hasValue()) {
    this.product.reload();
  }
}
~~~

Đây là trải nghiệm hợp lý cho **cùng sản phẩm, cùng tài khoản, cùng quyền**. Nhưng khi thay người dùng hoặc workspace, **không nên dùng reload như một cách reset phiên**: nó có thể giữ giá trị trước trong giai đoạn `reloading`.

Nên coi **đổi params** là thay identity của kết quả, còn **reload** là làm mới dữ liệu của cùng identity. Với dữ liệu cá nhân, luôn đưa scope đủ phân biệt vào params và reset state/cache khi logout. Lưu ý `reload()` có thể trả `false` nếu việc reload không cần thiết hoặc không được hỗ trợ ở trạng thái hiện hành.

### Default value không phải trạng thái loading giả

API `resource` có tùy chọn `defaultValue`; nếu cấp một giá trị mặc định, consumer có thể đọc giá trị đó trước khi loader hoàn tất. Chỉ dùng khi seed mang nghĩa nghiệp vụ đúng.

~~~typescript
// Nếu endpoint thực sự đại diện cho một tập đã có seed hợp lệ:
const items = resource({
  params: () => categoryId(),
  defaultValue: [] as readonly Item[],
  loader: ({ params, abortSignal }) =>
    fetchItems(params, abortSignal),
});
~~~

Đoạn mã giả định `categoryId()`, `Item` và `fetchItems` đã được khai báo trong ứng dụng. Đừng cấp `[]` như default rồi suy ra “API đã trả về không có sản phẩm” khi thực ra đang loading. `status()` và `isLoading()` vẫn là nguồn sự thật về quy trình tải. Nếu cần tách `idle/loading/success/error` rõ ràng, nhiều khi để `value()` là `undefined` trước lượt thành công đơn giản hơn.

## 15. SSR, cache và ranh giới bảo mật

Khi sử dụng Angular SSR/hydration, resource loader có thể chạy ở server và chạy lại ở client. Một số phiên bản Angular hỗ trợ gắn `id` cho resource để tái sử dụng kết quả qua `TransferState`. **Cần đặc biệt cẩn thận với dữ liệu theo người dùng:** dữ liệu serialized vào HTML có thể trở thành nội dung được lưu/chia sẻ bởi cache trang nếu cấu hình sai.

Tài liệu Angular cảnh báo không bật cơ chế truyền cache SSR bằng `id` cho resource chứa dữ liệu riêng tư của người dùng trong những ngữ cảnh có thể cache/share HTML. Đối với dữ liệu tài khoản, ưu tiên thiết kế phạm vi và auth thật rõ, kiểm tra response headers phù hợp và không mặc nhiên công khai hóa dữ liệu qua HTML server render.

Một số lưu ý khác:

- Tùy runtime SSR, `fetch` có thể dùng triển khai khác browser; kiểm thử hành vi abort trong cả môi trường cần hỗ trợ.
- `AbortSignal` là cơ chế hủy, không phải hệ thống cache. Không trộn `reload` với cache invalidation hoặc session revocation.
- Với HTTP response nhạy cảm, backend thường cần chính sách `Cache-Control: no-store` phù hợp.
- Nếu API trả dữ liệu phụ thuộc quyền, **server phải kiểm tra quyền** ở mỗi request; thay đổi query hoặc hủy request cũ ở client không thay thế điều này.
- Đừng lưu access token vào URL query của `fetch`, khóa cache hoặc log; xác thực phải theo thiết kế của ứng dụng.
- Nếu dùng service worker, IndexedDB hay NgRx persisted store, cần quy tắc xóa/cô lập dữ liệu theo user/session riêng; việc abort fetch không xóa những bản sao đã lưu.

**Tổng kết kỹ thuật:** `resource` điều phối **một lượt đọc dữ liệu theo tham số phản ứng**; `AbortSignal` truyền quyền yêu cầu hủy xuống API; `fetch` đáp ứng tín hiệu đó khi còn có công việc hủy được. Quy trình này hỗ trợ hiệu năng và tính nhất quán, nhưng không bao trùm auth, quyền truy cập, cache, retry hoặc nghiệp vụ ghi.

## 16. Kiểm thử resource: A bị hủy khi chuyển sang B

Một bài test chỉ kiểm tra “B được hiển thị cuối cùng” là chưa đủ. Với chủ đề này, cần kiểm tra thêm **AbortSignal của lượt A đã chuyển sang `aborted = true`** khi tham số đổi. Dùng fake loader có thể điều khiển việc resolve/reject Promise giúp kiểm thử mà không cần backend thật.

### 16.1. TestBed với fake loader có hỗ trợ abort

Ví dụ Jasmine/Angular TestBed dưới đây tạo một service nhỏ làm test harness. Nó bắt đầu ở trạng thái không có ID; mỗi loader lưu tham số và AbortSignal để test có thể kiểm soát.

~~~typescript
import {
  ApplicationRef,
  Injectable,
  resource,
  signal,
} from '@angular/core';
import { TestBed } from '@angular/core/testing';

interface Product {
  id: string;
  name: string;
}

interface PendingLoad {
  id: string;
  signal: AbortSignal;
  resolve: (product: Product) => void;
}

@Injectable()
class ProductResourceHarness {
  readonly id = signal<string | undefined>(undefined);
  readonly pending: PendingLoad[] = [];

  readonly product = resource({
    params: () => this.id(),

    loader: ({ params: id, abortSignal }) =>
      new Promise<Product>((resolve, reject) => {
        const cancel = () => {
          reject(new DOMException('Aborted', 'AbortError'));
        };

        if (abortSignal.aborted) {
          cancel();
          return;
        }

        abortSignal.addEventListener('abort', cancel, {
          once: true,
        });

        this.pending.push({
          id,
          signal: abortSignal,
          resolve: (product) => {
            abortSignal.removeEventListener('abort', cancel);
            resolve(product);
          },
        });
      }),
  });
}

describe('resource cancels stale loads', () => {
  it('A -> B hủy A và chỉ nhận kết quả B', async () => {
    TestBed.configureTestingModule({
      providers: [ProductResourceHarness],
    });

    const target = TestBed.inject(ProductResourceHarness);

    // Ban đầu params = undefined: loader không chạy.
    TestBed.tick();
    expect(target.product.status()).toBe('idle');
    expect(target.pending.length).toBe(0);

    // Bắt đầu A.
    target.id.set('A');
    TestBed.tick();

    expect(target.pending.length).toBe(1);
    const loadA = target.pending[0];
    expect(loadA.id).toBe('A');
    expect(loadA.signal.aborted).toBeFalse();

    // Chuyển sang B khi A chưa resolve.
    target.id.set('B');
    TestBed.tick();

    expect(loadA.signal.aborted).toBeTrue();
    expect(target.pending.length).toBe(2);

    const loadB = target.pending[1];
    expect(loadB.id).toBe('B');
    expect(loadB.signal).not.toBe(loadA.signal);
    expect(loadB.signal.aborted).toBeFalse();

    // Hoàn tất B.
    loadB.resolve({ id: 'B', name: 'Sản phẩm B' });

    await TestBed.inject(ApplicationRef).whenStable();

    expect(target.product.hasValue()).toBeTrue();
    expect(target.product.value()).toEqual({
      id: 'B',
      name: 'Sản phẩm B',
    });

    // Bỏ chọn: resource trở lại idle.
    target.id.set(undefined);
    TestBed.tick();

    expect(target.product.status()).toBe('idle');
    expect(target.product.hasValue()).toBeFalse();
  });
});
~~~

Test sử dụng `TestBed.tick()` (API test đồng bộ hóa UI của Angular, **khác** `tick()` của `fakeAsync`) và `ApplicationRef.whenStable()` để đợi kết quả Promise được áp dụng. Tùy runner/phiên bản Angular, có thể điều chỉnh cách flush microtask và thời điểm chạy detection; mục tiêu bắt buộc vẫn là **A bị abort**, B có signal mới, B được hiển thị, và `undefined` đưa resource về idle.

Ở test này, fake loader chủ động **reject khi signal bị abort**. Nếu mock loader lờ tín hiệu và tiếp tục xử lý, không thể dùng test ấy để khẳng định browser đã hủy I/O. Bài kiểm thử nên bảo đảm cả **nguồn tôn trọng signal** và **consumer không dùng kết quả lỗi thời**.

### 16.2. Đảm bảo helper thực sự chuyển AbortSignal vào fetch

Một test unit độc lập kiểm tra adapter gọi native fetch với đúng tín hiệu:

~~~typescript
interface Product {
  id: string;
  name: string;
}

async function fetchProduct(
  id: string,
  signal: AbortSignal,
): Promise<Product> {
  const response = await fetch(
    '/api/products/' + encodeURIComponent(id),
    { signal }
  );

  if (!response.ok) {
    throw new Error('HTTP ' + response.status);
  }

  return await response.json() as Product;
}

describe('fetchProduct', () => {
  it('chuyển đúng AbortSignal tới fetch', async () => {
    const controller = new AbortController();

    const fetchSpy = spyOn(globalThis, 'fetch').and.resolveTo(
      new Response(
        JSON.stringify({ id: 'A', name: 'Sản phẩm A' }),
        {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }
      )
    );

    await fetchProduct('A', controller.signal);

    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/products/A',
      { signal: controller.signal }
    );
  });
});
~~~

Đây là test chuyển tiếp option, chưa test việc abort mạng thật. Trong test suite browser, có thể dùng mock fetch **lắng nghe `signal.addEventListener('abort', ...)`** để mô phỏng việc reject `AbortError`, hoặc dùng công cụ mock service worker/fetch phù hợp theo dự án.

### 16.3. Kiểm thử thêm khi owner bị hủy và khi có lỗi

Các ca cần bổ sung:

| Kịch bản | Điều phải xác minh |
|---|---|
| Bắt đầu A rồi đổi sang B trước khi A trả | `signalA.aborted === true`, signal B mới và chưa abort |
| B đã trả, A trả muộn từ mock không hợp tác | Không hiển thị A trong UI hiện hành |
| `params` đổi thành `undefined` | Không tạo fetch mới; resource `idle` |
| Component/owner bị hủy trong lúc A còn pending | Signal của A bị abort; không còn callback cập nhật view |
| `resource.destroy()` khi A pending | Signal A bị abort; resource không được dùng lại như một request engine mới |
| HTTP 404 hoặc 500 | Loader throw vì `!response.ok`; UI hiển thị error |
| `response.json()` trả dữ liệu không đúng schema | Lỗi validation, không giả thành success |
| A bị abort do đổi params | Không hiện thông báo “API A thất bại” cho B |
| `reload()` cùng params | Status phản ánh reloading; hiển thị old value chỉ khi được phép |
| Logout trước khi response A trả | Resource và những cache cá nhân khác đều không cho A hiện lại |
| Debounce được bật | Hủy request cũ khi **debounced params** thực sự đổi; test cả trường hợp cần ẩn UI ngay |

**Cẩn thận với “test bị treo”:** nếu fake fetch/loader tạo Promise không bao giờ settle và không lắng nghe abort, `whenStable()` hoặc các cơ chế chờ async có thể không kết thúc. Hãy cung cấp đường `resolve/reject` cho mọi Promise, bảo đảm listener được dọn và tránh đưa một request giả không bao giờ hoàn tất vào test.

## 17. Các sai lầm thường gặp khi dùng abortSignal trong Resource

| Sai lầm | Vì sao sai? | Cách sửa |
|---|---|---|
| Loader nhận `abortSignal` nhưng gọi `fetch(url)` | Fetch không nhận tín hiệu hủy | `fetch(url, { signal: abortSignal })` |
| Tự tạo `new AbortController()` trong loader và bỏ signal Angular | Resource abort signal của Angular không tác động đến controller tự tạo | Truyền nguyên `abortSignal` xuống API |
| Gọi `abortSignal.abort()` | `AbortSignal` không có `abort()` | Angular sở hữu việc abort, loader chỉ quan sát/chuyển tiếp |
| `params: () => ({ id: undefined })` để “không tải” | Object vẫn là giá trị được định nghĩa | Trả **`undefined`** cho toàn bộ `params` |
| Dùng `resource.value().name` khi status `error` | Đọc có thể ném lỗi | Guard bằng `hasValue()`, xử lý `error()` |
| Dùng `fetch` mà không kiểm tra `response.ok` | HTTP 404/500 vẫn resolve thành `Response` | Throw cho status không thành công |
| Catch mọi lỗi rồi trả object mặc định | Biến network/parse error thành “thành công giả” | Để lỗi truyền tới resource và UI error |
| Hiểu `reload()` như logout/reset | Reload có thể giữ giá trị cũ trong `reloading` | Đổi scope/params; reset private state riêng |
| Cho rằng abort dừng server transaction | Client cancellation không bảo đảm rollback backend | Dùng mutation API/idempotency và xác minh server |
| Đặt `debounceTime` trước resource rồi mong abort ngay khi gõ | Resource vẫn thấy params đã debounce cũ | Điều chỉnh trạng thái ẩn kết quả/hủy theo sự kiện sớm hơn nếu cần |
| Root resource dùng chung mọi tài khoản | Resource sống lâu hơn component; dữ liệu riêng tư có thể bị giữ | Ràng buộc user/session/epoch, reset cache |
| Dùng native fetch nhưng chờ `HttpInterceptor` chạy | Fetch không tự thuộc Angular HttpClient pipeline | Dùng `httpResource`/`HttpClient` hoặc triển khai auth rõ ràng |
| Dùng resource cho POST có side effect | Lượt tải có thể tự thay/hủy khi params đổi | Command riêng cho mutation |
| Đánh giá “không rò rỉ” chỉ vì request A canceled | Store/Signal/persist cache có thể còn A | Đánh giá toàn bộ lifecycle của dữ liệu |
| Kiểm thử chỉ nhìn thấy sản phẩm B | Chưa chứng minh signal A đã được truyền và abort | Assert `abortSignal.aborted`, spy fetch option |

## 18. Bài thực hành: A → B → bỏ chọn → đăng xuất

Một màn hình Angular đọc chi tiết đơn hàng từ server. Người dùng có thể chọn **đơn A** hoặc **đơn B**, bỏ chọn đơn và đăng xuất. Backend giả định:

- GET `/api/orders/A` và `/api/orders/B` trả JSON `{ id, ownerId, amount }`.
- `id` và `ownerId` là chuỗi; `amount` là số tiền (VND).
- Người dùng đăng nhập có `userId` và một `sessionEpoch` được tạo mới mỗi phiên.
- Đơn hàng chỉ được hiển thị nếu server xác thực, phân quyền đúng và dữ liệu trả về thuộc phiên hiện hành.

Diễn tiến yêu cầu:

| Mốc | Sự kiện |
|---|---|
| t = 0 ms | Đăng nhập phiên A, chọn đơn A; fetch A bắt đầu |
| t = 40 ms | Fetch A vẫn pending |
| t = 60 ms | Chọn đơn B; cần hủy lượt A và tải B |
| t = 100 ms | Fetch B thành công với dữ liệu đơn B |
| t = 140 ms | Bỏ chọn; resource phải về idle |
| t = 200 ms | Đăng xuất; dữ liệu riêng tư trong toàn ứng dụng phải được reset |
| t = 250 ms | Một callback cũ của phiên A hoàn tất; không được ghi lại dữ liệu A |

**Yêu cầu:**

1. Khai báo `signal<string | null>` cho order ID và `signal<AuthScope | null>` cho phiên.
2. Viết `params` trả `undefined` nếu chưa đăng nhập hoặc chưa chọn đơn; nếu hợp lệ, chứa `orderId`, `userId` và `epoch`.
3. Viết `loader({params,abortSignal})` sử dụng `fetch` với `{ signal: abortSignal }`; kiểm tra `response.ok` và validate JSON.
4. Giải thích chính xác lúc nào `AbortSignal` của request A chuyển sang `aborted === true` khi chuyển sang B.
5. Khi bỏ chọn đơn, nên gọi `resource.destroy()` hay thay `params` thành `undefined`? Giải thích.
6. Nếu bật debounce 300 ms ở trước params, yêu cầu A có bị hủy **ngay ở t=60 ms** không? Cần xử lý UI thế nào?
7. Khi fetch A trả lỗi `AbortError`, có nên hiển thị “Không tải được A” cho UI đang xem B không?
8. Nêu sự khác nhau giữa `resource` dùng native fetch và `httpResource` qua interceptor.
9. Đề xuất ít nhất năm kiểm thử để không có dữ liệu cũ xuất hiện ở sai trạng thái, đặc biệt sau logout.
10. Nếu người dùng nhấn “Thanh toán đơn B”, có nên cho mutation nằm trong loader tự chạy theo `params` không? Vì sao?

### Gợi ý tự đối chiếu

1. Dùng một `AuthScope` có `userId` và `epoch`, bắt đầu bằng `null` cho đến khi đã xác minh đăng nhập; `orderId` cũng có thể `null` trước khi chọn.
2. Trong `params` đọc cả auth scope và order ID; nếu một trong hai thiếu, trả **`undefined`**. Nếu hợp lệ, trả object gồm đầy đủ định danh ảnh hưởng quyền/truy vấn.
3. Dùng `fetch(url, { signal: abortSignal, credentials: ... })` theo kiến trúc xác thực; kiểm tra `!response.ok` để throw, parse JSON và kiểm tra ID/owner tương ứng. Backend vẫn quyết định phân quyền.
4. Khi Angular xử lý thay đổi params A → B và hủy lượt A còn pending, `signalA.aborted` chuyển sang `true`; không buộc nó xảy ra đồng bộ ngay trong câu lệnh `orderId.set('B')` trước mọi bước xử lý khác.
5. Trả `undefined` để resource `idle` và có thể dùng lại khi chọn đơn mới. `destroy()` dành cho kết thúc hẳn resource, không phải thao tác thay selection.
6. Không nhất thiết. Nếu resource chỉ nhận debounced params, request A có thể tiếp tục đến khi B qua debounce. Có thể dùng trạng thái ngay khi gõ để ẩn thông tin cũ hoặc tổ chức nguồn hủy sớm.
7. Không. Lượt A không còn hợp lệ. Resource/consumer không được chuyển `AbortError` cũ thành error của B.
8. `resource + fetch` có `AbortSignal` rõ ràng nhưng không chạy Angular `HttpInterceptor` mặc định; `httpResource` dùng HTTP stack Angular, hỗ trợ interceptors và cancellation tương ứng.
9. Ít nhất: idle không request; A pending → B abort A; B success chỉ hiện B; B bỏ chọn → idle; logout reset; late A ignored; HTTP error hiển thị đúng; resource destroy abort; refresh không tiết lộ dữ liệu phiên khác.
10. Không. Resource có thể cancel/reload khi tham số đổi; mutation cần command rõ ràng và API idempotency/kiểm soát giao dịch.

## 19. Checklist khi triển khai abortSignal với fetch

- [ ] `resource({ params, loader })` đang được tạo **một lần trong injection context hợp lệ**?
- [ ] `params` chỉ đọc Signals quyết định dữ liệu cần tải, không chứa các dependency không liên quan?
- [ ] Khi không có tham số hợp lệ, toàn bộ `params` trả **`undefined`**, không trả object có field rỗng?
- [ ] Loader nhận đúng `abortSignal` của Angular và chuyển tiếp xuống mọi tầng gọi `fetch`?
- [ ] Native fetch gọi với **`{ signal: abortSignal }`**, không dùng một controller khác bỏ quên tín hiệu resource?
- [ ] `fetch` có kiểm tra `response.ok` và hợp đồng dữ liệu runtime?
- [ ] UI dùng `status`/`isLoading`/`hasValue`/`error`, không đọc `value()` khi đang lỗi?
- [ ] Có phân biệt `reloading` giữ giá trị cũ với `loading` cho tham số mới không?
- [ ] Có hiểu AbortError là hủy lượt tải, không mặc nhiên là lỗi API cần báo người dùng?
- [ ] Có phân biệt hủy network của client và việc server đã nhận/hoàn tất nghiệp vụ không?
- [ ] Debounce có làm trì hoãn thời điểm resource thấy tham số mới? UI có chính sách dữ liệu lỗi thời tương ứng?
- [ ] Resource có vòng đời đúng với component/service owner? Có đang dùng `destroy()` sai chỗ không?
- [ ] Nếu auth/session/workspace đổi, params và cache có được cô lập theo đúng scope?
- [ ] Có tránh mutation (POST/PUT/thanh toán) trong loader tự động thay/hủy không?
- [ ] Dự án cần Angular HttpInterceptor? Nếu có, đã cân nhắc `httpResource` thay native fetch chưa?
- [ ] Test đã xác minh **A bị abort**, B có tín hiệu khác, B được commit và không lộ A khi logout?

**Tóm lại:** khi tham số phản ứng đổi từ A sang B, Angular `resource` sẽ yêu cầu hủy lượt tải A còn chờ; **fetch chỉ biết để dừng khi loader truyền `abortSignal` vào tùy chọn `signal`**. Kết hợp cách truyền tín hiệu đúng với phân biệt trạng thái, scope phiên, hủy theo vòng đời và kiểm thử thực tế sẽ giúp Angular tránh request dư và dữ liệu cũ, trong khi vẫn tôn trọng giới hạn của cancellation phía client.

### Tài liệu tham khảo

- [Angular — Async reactivity with resources](https://angular.dev/guide/signals/resource)
- [Angular — resource API](https://angular.dev/api/core/resource)
- [Angular — ResourceLoaderParams](https://angular.dev/api/core/ResourceLoaderParams)
- [Angular — ResourceRef](https://angular.dev/api/core/ResourceRef)
- [Angular — ResourceStatus](https://angular.dev/api/core/ResourceStatus)
- [Angular — Reactive data fetching with httpResource](https://angular.dev/guide/http/http-resource)
- [Angular — rxResource API](https://angular.dev/api/core/rxjs-interop/rxResource)
- [Angular — RxJS interop with Signals](https://angular.dev/ecosystem/rxjs-interop)
- [Angular — TestBed](https://angular.dev/api/core/testing/TestBed)
- [Angular — Signals](https://angular.dev/guide/signals)
- [MDN — AbortSignal](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal)
- [MDN — AbortController](https://developer.mozilla.org/en-US/docs/Web/API/AbortController)
- [MDN — Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control)
- [RxJS — switchMap](https://rxjs.dev/api/operators/switchMap)
- [NgRx — Effects](https://ngrx.io/guide/effects)



