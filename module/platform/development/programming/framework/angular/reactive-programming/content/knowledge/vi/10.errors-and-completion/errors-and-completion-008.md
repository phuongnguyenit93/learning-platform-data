# Thiết kế trạng thái lỗi có thể hiển thị và thao tác thử lại

Một màn hình Angular gọi API có thể gặp mất kết nối, hết phiên đăng nhập, yêu cầu không hợp lệ, máy chủ quá tải hoặc thời gian chờ quá lâu. Nếu chỉ ghi lỗi ra console, người dùng không biết ứng dụng đang xảy ra chuyện gì. Nếu chỉ trả về danh sách rỗng khi lỗi, người dùng lại tưởng hệ thống **không có dữ liệu**, dù thực tế **chưa thể lấy dữ liệu**.

Bài toán đúng không chỉ là “bắt exception”. Ta cần thiết kế **trạng thái giao diện rõ ràng**, phân loại lỗi có thể khắc phục, quyết định **khi nào cho phép thử lại**, giữ đúng ngữ cảnh request và bảo đảm một lần thất bại không làm ngừng mọi thao tác về sau.

Bài học thuộc chương **Lỗi và hoàn tất** của module **ANGULAR_REACTIVE_PROGRAMMING**. Chúng ta dùng **RxJS**, **Angular Signals** và liên hệ **NgRx** để tổ chức dữ liệu đồng bộ/bất đồng bộ, quản lý subscription, hủy request lỗi thời và kiểm thử các chuyển trạng thái.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **thông báo lỗi terminal của Observable** với **trạng thái lỗi của giao diện**, và với **complete** hoặc **unsubscribe**.
- Thiết kế state `idle/loading/success/empty/error` có dữ liệu đủ để hiển thị và cho người dùng tiếp tục thao tác.
- Ánh xạ lỗi HTTP thành thông báo an toàn, xác định lỗi **có thể retry** hay **cần hành động khác**.
- Viết nút **“Thử lại”** phát một yêu cầu mới bằng **đúng snapshot tham số thất bại**, không vô tình đổi ý nghĩa request.
- Đặt `catchError`, `retry`, `finalize` và `switchMap` vào vị trí đúng trong luồng RxJS.
- Giải thích giới hạn của tự động retry, backoff, hủy request, idempotency và vòng đời Angular.
- Kiểm thử trạng thái lỗi, retry thành công, retry không được phép, cùng việc luồng vẫn hoạt động sau một lần lỗi.

## 1. Lỗi Observable không giống state lỗi giao diện

RxJS Observable có ba loại thông báo chủ đạo:

- **`next(value)`:** phát một giá trị. Một Observable có thể phát nhiều `next`.
- **`error(reason)`:** kết thúc subscription bằng lỗi; sau đó nguồn không còn gửi các thông báo `next` hay `complete` cho subscriber đó.
- **`complete()`:** kết thúc bình thường; không có emission tiếp theo trong subscription đó.

**`unsubscribe()`** là hành động bên tiêu thụ chấm dứt đăng ký, **không phải** một thông báo `complete` được nguồn phát.

Với Angular `HttpClient`, một request thông thường phát response rồi complete, hoặc phát error. Nhưng người dùng vẫn cần nhấn Tải lại nhiều lần. Vì thế, không nên biến **một lần HTTP lỗi** thành **cái chết của toàn bộ luồng lắng nghe nút bấm**.

### 1.1. Một ví dụ về luồng “chết” sau lỗi

~~~ts
import { Subject, catchError, of, switchMap, throwError } from 'rxjs';

const clicks = new Subject<void>();
const received: string[] = [];

const subscription = clicks.pipe(
  switchMap(() =>
    throwError(() => new Error('HTTP lỗi')),
  ),
  catchError(() => of('Đã hiển thị lỗi')),
).subscribe(value => received.push(value));

clicks.next();
clicks.next();

expect(received).toEqual(['Đã hiển thị lỗi']);

subscription.unsubscribe();
~~~

`catchError` ở **ngoài `switchMap`** đã thay *toàn bộ stream* bằng `of('Đã hiển thị lỗi')`. Sau khi phát giá trị này, `of` complete; subscription không còn theo dõi `clicks`. Click thứ hai không có tác dụng.

Đây là lựa chọn có thể đúng khi muốn **kết thúc hẳn một quy trình** sau lỗi. Nhưng sai nếu màn hình cần nhận yêu cầu mới hoặc “Thử lại”.

### 1.2. Chuyển lỗi của mỗi request thành một giá trị state

~~~ts
import { Subject, catchError, of, switchMap, throwError } from 'rxjs';

const clicks = new Subject<void>();
const states: string[] = [];

const subscription = clicks.pipe(
  switchMap(() =>
    throwError(() => new Error('HTTP lỗi')).pipe(
      catchError(() => of('error-state')),
    ),
  ),
).subscribe(state => states.push(state));

clicks.next();
clicks.next();

expect(states).toEqual(['error-state', 'error-state']);

subscription.unsubscribe();
~~~

`catchError` nằm **bên trong inner**: chỉ yêu cầu hiện tại được chuyển thành state lỗi. Inner hoàn tất, còn outer `clicks` vẫn sống để nhận lần bấm tiếp theo. Đây là nền tảng quan trọng cho giao diện **có thể thử lại**.

> **Quy tắc thiết kế:** Đối với stream UI sống lâu, thường phải **xử lý lỗi ở cấp công việc bất đồng bộ**, chuyển chúng thành dữ liệu trạng thái, rồi cho phép sự kiện mới bắt đầu một công việc mới.

## 2. Tại sao cần phân biệt nhiều trạng thái?

Một boolean `isLoading` và một mảng `items` thường không đủ để giải thích chuyện đã xảy ra.

Ví dụ, `items.length === 0` có thể nghĩa là:

1. Người dùng chưa yêu cầu tìm kiếm.
2. Đang tải lần đầu.
3. API trả thành công, nhưng danh sách hợp lệ không có phần tử.
4. API thất bại nên ứng dụng chưa biết có dữ liệu hay không.

Bốn trường hợp dẫn đến **bốn trải nghiệm khác nhau**. Nếu dùng chung một “mảng rỗng”, người dùng khó quyết định phải làm gì tiếp.

| Trạng thái | Ý nghĩa | Nội dung nên hiển thị | Hành động hợp lý |
| --- | --- | --- | --- |
| **idle** | Chưa yêu cầu dữ liệu | Hướng dẫn bắt đầu | “Tìm” hoặc “Tải” |
| **loading** | Một request đang được xử lý | Chỉ báo tải, ngữ cảnh query | Có thể chờ/hủy hoặc yêu cầu mới tùy hợp đồng |
| **success** | Nhận dữ liệu hợp lệ, có kết quả | Danh sách hoặc chi tiết | Tiếp tục thao tác |
| **empty** | Request thành công nhưng kết quả hợp lệ là rỗng | “Không có kết quả” | Đổi bộ lọc/tìm kiếm khác |
| **error** | Không lấy được dữ liệu theo request | Thông báo an toàn, hành động tiếp theo | Thử lại nếu phù hợp, hoặc đăng nhập/sửa dữ liệu |

### 2.1. State nên có cấu trúc để tránh tổ hợp vô nghĩa

Tránh một object chứa nhiều cờ rời rạc:

~~~ts
interface WeakLoadState {
  loading: boolean;
  success: boolean;
  hasError: boolean;
  items: Product[];
  errorMessage?: string;
}
~~~

Một object như vậy cho phép tổ hợp mâu thuẫn: `loading: true`, `success: true` và `hasError: true` cùng lúc. Mỗi đường xử lý phải tự giữ các cờ đồng bộ.

Thay vào đó, dùng **discriminated union**:

~~~ts
interface Product {
  id: number;
  name: string;
}

interface DisplayIssue {
  code:
    | 'transport'
    | 'authentication'
    | 'permission'
    | 'not-found'
    | 'rate-limit'
    | 'server'
    | 'request'
    | 'unknown';
  title: string;
  message: string;
  retryable: boolean;
}

type CatalogState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; products: Product[] }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; issue: DisplayIssue };
~~~

Các biến thể được phân biệt bằng `kind`:

- Chỉ **success** có `products`.
- Chỉ **error** có `issue` và chính sách `retryable`.
- Các trạng thái gắn với request có `query`: **snapshot truy vấn thực sự đã gửi**, không phải chuỗi người dùng có thể đang chỉnh trong input.
- **empty** tách biệt **error**, nên không biến lỗi mạng thành câu “không có sản phẩm”.

Khi TypeScript nhìn thấy điều kiện `state.kind === 'error'`, nó có thể thu hẹp kiểu để truy cập `state.issue`. Angular template với cú pháp điều khiển luồng hiện đại cũng có thể biểu diễn giao diện theo từng trạng thái.

### 2.2. State machine của màn hình tải dữ liệu

~~~mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Loading: Người dùng bấm Tìm
  Loading --> Success: HTTP 2xx, có dữ liệu
  Loading --> Empty: HTTP 2xx, danh sách rỗng
  Loading --> Error: HTTP thất bại
  Loading --> Loading: Yêu cầu mới thay yêu cầu cũ
  Success --> Loading: Tìm lần nữa
  Empty --> Loading: Tìm lần nữa
  Error --> Loading: Thử lại / Tìm mới
~~~

Sơ đồ này chỉ mô tả màn hình **đọc dữ liệu mà request cũ có thể bị thay thế**. Với thao tác **ghi**, việc bỏ request cũ có thể không an toàn; khi ấy chính sách chuyển trạng thái và toán tử phải thay đổi.

## 3. Phân loại lỗi để hiển thị thông báo có ích

`HttpErrorResponse` của Angular mang thông tin như `status`, `statusText` và dữ liệu lỗi. Không nên hiển thị nguyên object lỗi từ server trực tiếp cho người dùng: thông tin có thể khó hiểu, chứa chi tiết nội bộ hoặc không phù hợp để hiển thị.

Hãy chuyển lỗi kỹ thuật thành **một kiểu lỗi UI có ngữ nghĩa**, đồng thời giữ log kỹ thuật ở kênh quan sát được kiểm soát.

| Tình huống | Dấu hiệu thường gặp | Thông báo gợi ý | Nút thử lại? |
| --- | --- | --- | --- |
| Mất kết nối / transport / CORS | `status === 0` | “Không kết nối được máy chủ. Kiểm tra kết nối rồi thử lại.” | Có thể |
| Phiên đăng nhập hết hạn | `401` | “Phiên đăng nhập không còn hợp lệ. Vui lòng đăng nhập lại.” | Không chỉ retry; cần xác thực |
| Không có quyền | `403` | “Bạn không có quyền xem dữ liệu này.” | Không, trừ khi quyền thay đổi |
| Không tìm thấy tài nguyên | `404` | “Nội dung cần tìm không tồn tại hoặc đã bị chuyển.” | Thường không |
| Request sai hoặc validation lỗi | `400`/`422` | Hướng dẫn sửa thông tin gửi | Không cho tới khi dữ liệu được sửa |
| Quá nhiều yêu cầu | `429` | “Hệ thống đang giới hạn yêu cầu. Hãy thử lại sau.” | Có, theo thời gian phù hợp |
| Máy chủ gặp sự cố | `5xx` | “Dịch vụ tạm thời không khả dụng.” | Có thể |
| Lỗi không xác định | Không có HTTP status đáng tin cậy | “Đã xảy ra sự cố. Vui lòng thử thao tác khác hoặc liên hệ hỗ trợ.” | Tùy ngữ cảnh |

**Không được suy diễn** `status === 0` chắc chắn là mất mạng. Nó có thể liên quan CORS, lỗi kết nối hoặc một số lỗi ở lớp trình duyệt. Tương tự, `5xx` không tự bảo đảm retry sẽ thành công.

Ví dụ hàm ánh xạ lỗi:

~~~ts
import { HttpErrorResponse } from '@angular/common/http';

function toDisplayIssue(error: unknown): DisplayIssue {
  if (!(error instanceof HttpErrorResponse)) {
    return {
      code: 'unknown',
      title: 'Có lỗi không mong đợi',
      message: 'Không thể hoàn tất thao tác này.',
      retryable: false,
    };
  }

  if (error.status === 0) {
    return {
      code: 'transport',
      title: 'Không kết nối được',
      message: 'Kiểm tra kết nối rồi thử lại.',
      retryable: true,
    };
  }

  if (error.status === 401) {
    return {
      code: 'authentication',
      title: 'Cần đăng nhập lại',
      message: 'Phiên đăng nhập có thể đã hết hạn.',
      retryable: false,
    };
  }

  if (error.status === 403) {
    return {
      code: 'permission',
      title: 'Không có quyền truy cập',
      message: 'Tài khoản hiện tại không thể xem nội dung này.',
      retryable: false,
    };
  }

  if (error.status === 404) {
    return {
      code: 'not-found',
      title: 'Không tìm thấy dữ liệu',
      message: 'Nội dung có thể đã bị xóa hoặc chuyển đi.',
      retryable: false,
    };
  }

  if (error.status === 429) {
    return {
      code: 'rate-limit',
      title: 'Có quá nhiều yêu cầu',
      message: 'Hãy đợi một lúc rồi thử lại.',
      retryable: true,
    };
  }

  if (error.status >= 500) {
    return {
      code: 'server',
      title: 'Máy chủ tạm thời gặp sự cố',
      message: 'Bạn có thể thử lại sau ít phút.',
      retryable: true,
    };
  }

  return {
    code: 'request',
    title: 'Yêu cầu chưa được chấp nhận',
    message: 'Kiểm tra dữ liệu đã nhập trước khi gửi lại.',
    retryable: false,
  };
}
~~~

Hàm trên **minh họa chính sách mặc định**, không thay hợp đồng lỗi của API. Một backend có thể định nghĩa lỗi domain riêng (mã nghiệp vụ, danh sách field bị validation lỗi, phiên xác thực đang được làm mới). Khi đó, nên ánh xạ từ **mã lỗi được tài liệu hóa** sang thông báo và hành động thích hợp.

### 3.1. Không đưa thông điệp kỹ thuật thô vào template

Tránh:

~~~ts
// Không nên coi mọi error.message là văn bản an toàn, hữu ích:
message: error.message
~~~

Thay vào đó, dùng nội dung chủ động soạn cho người dùng và đưa các thông tin như URL, request ID, mã HTTP, stack trace vào **logging có kiểm soát**. Nếu có mã tham chiếu hỗ trợ, chỉ hiển thị phần được thiết kế để công khai. Angular tự escape interpolation thông thường, nhưng điều đó không có nghĩa nội dung lỗi kỹ thuật là thông tin nên hiển thị.

## 4. Ví dụ Angular hoàn chỉnh: lỗi hiển thị được và nút “Thử lại”

### 4.1. Yêu cầu hành vi

Một màn hình tra cứu sản phẩm có ô từ khóa và nút **Tìm**:

1. Khi chưa bấm Tìm, hiển thị **idle**.
2. Mỗi lần bấm, chụp **từ khóa tại thời điểm bấm** rồi phát sự kiện request.
3. Trong lúc HTTP chạy, hiển thị **loading**.
4. HTTP thành công có dữ liệu → **success**; thành công nhưng mảng rỗng → **empty**.
5. HTTP lỗi → **error** với lời giải thích có ích và cờ `retryable`.
6. Nếu lỗi có thể retry, nút **Thử lại** gửi lại **chính từ khóa của request thất bại**, ngay cả khi người dùng đã sửa input nhưng chưa bấm Tìm mới.
7. Nếu người dùng bấm Tìm mới, request đọc cũ có thể bị thay bằng `switchMap`.

### 4.2. Code component

~~~ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, inject } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { catchError, map, of, startWith, Subject, switchMap } from 'rxjs';

interface Product {
  id: number;
  name: string;
}

interface DisplayIssue {
  code:
    | 'transport'
    | 'authentication'
    | 'permission'
    | 'not-found'
    | 'rate-limit'
    | 'server'
    | 'request'
    | 'unknown';
  title: string;
  message: string;
  retryable: boolean;
}

type CatalogState =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'success'; query: string; products: Product[] }
  | { kind: 'empty'; query: string }
  | { kind: 'error'; query: string; issue: DisplayIssue };

// Đặt hàm toDisplayIssue(error) ở mục 3 trong cùng file/module;
// phần import và kiểu dữ liệu bên trên dùng chung cho ví dụ này.

@Component({
  selector: 'app-catalog-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label for="product-query">Từ khóa</label>
    <input
      id="product-query"
      [formControl]="queryControl"
    />
    <button type="button" (click)="load()">Tìm</button>

    @if (state(); as vm) {
      @switch (vm.kind) {
        @case ('idle') {
          <p>Nhập từ khóa và bấm Tìm để bắt đầu.</p>
        }
        @case ('loading') {
          <p role="status" aria-live="polite">
            Đang tải kết quả cho "{{ vm.query }}"...
          </p>
        }
        @case ('success') {
          <p>Đã tìm thấy {{ vm.products.length }} sản phẩm cho "{{ vm.query }}".</p>
          <ul>
            @for (product of vm.products; track product.id) {
              <li>{{ product.name }}</li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có sản phẩm nào phù hợp với "{{ vm.query }}".</p>
        }
        @case ('error') {
          <section aria-label="Thông báo lỗi">
            <p role="alert">
              <strong>{{ vm.issue.title }}</strong>
              {{ vm.issue.message }}
            </p>
            @if (vm.issue.retryable) {
              <button type="button" (click)="retry()">
                Thử lại truy vấn "{{ vm.query }}"
              </button>
            }
          </section>
        }
      }
    }
  `,
})
export class CatalogSearchComponent {
  private readonly http = inject(HttpClient);
  private readonly requests = new Subject<string>();

  readonly queryControl = new FormControl('angular', {
    nonNullable: true,
  });

  readonly state = toSignal(
    this.requests.pipe(
      switchMap(query =>
        this.http.get<Product[]>('/api/products', {
          params: { q: query },
        }).pipe(
          map((products): CatalogState =>
            products.length > 0
              ? { kind: 'success', query, products }
              : { kind: 'empty', query },
          ),
          catchError((error: unknown) =>
            of<CatalogState>({
              kind: 'error',
              query,
              issue: toDisplayIssue(error),
            }),
          ),
          startWith({ kind: 'loading' as const, query }),
        ),
      ),
    ),
    { initialValue: { kind: 'idle' } as CatalogState },
  );

  load(): void {
    const query = this.queryControl.value.trim();
    this.requests.next(query);
  }

  retry(): void {
    const current = this.state();

    if (current.kind === 'error' && current.issue.retryable) {
      this.requests.next(current.query);
    }
  }
}
~~~

Ví dụ giả định ứng dụng đã cấu hình `provideHttpClient()`, API `GET /api/products?q=...` trả về `Product[]`, và **hàm `toDisplayIssue` của mục 3 đã được khai báo/import**. Trong code thực tế, có thể đặt kiểu state và hàm ánh xạ lỗi vào một module riêng để tái sử dụng; bài học chỉ tạo **một luồng hoàn chỉnh** chứ không phát sinh thêm file.

### 4.3. Vì sao ví dụ này có thể thử lại?

- **`requests`** là một `Subject<string>` mang ý định tải với snapshot query. Nó **không phải** state kết quả; đây là luồng các lần yêu cầu.
- **`toSignal`** subscribe vào pipeline ngay khi component được khởi tạo; vì vậy các lần gọi `requests.next(...)` từ handler sau đó có người nhận.
- **`switchMap`** chụp chính chuỗi `query` tại emission và tạo HTTP request. Với thao tác đọc, request cũ có thể được hủy khi người dùng gửi một yêu cầu mới.
- **`startWith` trong inner** chuyển state sang `loading` **cho mỗi request**.
- **`map`** biến response thành `success` hoặc `empty`; **`catchError` trong inner** biến lỗi thành state `error`. Lỗi một request không kết thúc luồng `requests`.
- **`retry()`** không lấy `queryControl.value`. Nó lấy `current.query` từ **state lỗi**, bảo đảm “Thử lại” đúng request thất bại. Nếu muốn tìm theo chuỗi đang nhập, người dùng bấm **Tìm**.
- Nếu `issue.retryable` là `false`, không hiện nút Thử lại; method cũng kiểm tra lại điều kiện này.

Một ví dụ diễn tiến:

~~~text
Người dùng nhập "rxjs" và bấm Tìm
  -> loading(query="rxjs")
  -> HTTP 503
  -> error(query="rxjs", retryable=true)

Người dùng sửa input thành "ngrx" nhưng chưa bấm Tìm
  -> state vẫn là error(query="rxjs")

Người dùng bấm "Thử lại truy vấn rxjs"
  -> loading(query="rxjs")
  -> HTTP thành công với 2 phần tử
  -> success(query="rxjs", products.length=2)

Người dùng bấm Tìm
  -> loading(query="ngrx")
  -> kết quả cho "ngrx"
~~~

Đây là khác biệt quan trọng giữa **giá trị đang được chỉnh sửa trong form** và **ngữ cảnh của request đã thất bại**.

### 4.4. Vì sao không tự động retry vô hạn?

Nếu request lỗi do `401` hoặc dữ liệu không hợp lệ, thử lại y nguyên thường không giải quyết được nguyên nhân. Nếu máy chủ trả `429` hoặc `503`, gửi lại liên tục có thể làm tăng tải.

Ví dụ chỉ tạo **manual retry có điều kiện**. Chính sách retry tự động cần giới hạn số lần, thời gian chờ và các loại lỗi được phép thử.

## 5. Khi nào được tự động retry? Giới hạn lần thử và backoff

RxJS `retry` đăng ký lại nguồn Observable nếu nguồn báo error. Với Angular `HttpClient`, đăng ký lại một HTTP Observable thường tạo **một request mới**. Chỉ dùng retry khi thao tác an toàn để thực hiện lại theo hợp đồng.

### 5.1. Hàm xác định lỗi tạm thời

~~~ts
import { HttpErrorResponse } from '@angular/common/http';

function isTransientHttpError(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse)) return false;

  return (
    error.status === 0 ||
    error.status === 408 ||
    error.status === 429 ||
    error.status >= 500
  );
}
~~~

Đây là chính sách minh họa. `status === 0` có thể là vấn đề CORS/cấu hình mà retry không giúp ích. Tùy hệ thống, một số lỗi `5xx` cũng không có lợi khi thử lại ngay. Đối với `429`, cần tôn trọng hướng dẫn rate limit, đặc biệt header `Retry-After` nếu server cung cấp.

### 5.2. `retry` có backoff và giới hạn số lần

~~~ts
import { retry, throwError, timer } from 'rxjs';

const products$ = http.get<Product[]>('/api/products', {
  params: { q: 'angular' },
}).pipe(
  retry({
    count: 2,
    delay: (error, retryIndex) => {
      if (!isTransientHttpError(error)) {
        return throwError(() => error);
      }

      const delayMs = Math.min(
        500 * 2 ** (retryIndex - 1),
        2_000,
      );

      return timer(delayMs);
    },
  }),
);
~~~

- Lần đầu gửi request không được tính là lần retry; `count: 2` cho phép **tối đa hai lần đăng ký lại**, nên nhiều nhất **ba lượt thử**.
- `retryIndex` ở callback delay bắt đầu từ **1** cho lần retry thứ nhất.
- `timer(delayMs)` tạo khoảng chờ trước khi subscribe lại; ở trên là 500 ms rồi 1.000 ms.
- Với lỗi không được phép retry, `throwError` cho lỗi đi tiếp ra ngoài.
- Nếu hết số lần thử, lỗi cuối cùng đi tới `catchError` phía sau để chuyển thành **error state** cho UI.

Để ghép vào ví dụ component:

~~~ts
this.http.get<Product[]>('/api/products', {
  params: { q: query },
}).pipe(
  retry({
    count: 2,
    delay: (error, index) =>
      isTransientHttpError(error)
        ? timer(Math.min(500 * 2 ** (index - 1), 2_000))
        : throwError(() => error),
  }),
  map((products): CatalogState =>
    products.length
      ? { kind: 'success', query, products }
      : { kind: 'empty', query },
  ),
  catchError((error: unknown) => of<CatalogState>({
    kind: 'error',
    query,
    issue: toDisplayIssue(error),
  })),
  startWith({ kind: 'loading' as const, query }),
);
~~~

Đoạn này **thay thế phần inner HTTP** trong mục 4; cần thêm import `retry`, `timer`, `throwError` và hàm `isTransientHttpError`. `retry` đứng **trước `catchError`** để nhìn thấy lỗi HTTP thực sự; nếu chuyển lỗi thành giá trị state trước rồi mới gọi `retry`, sẽ không còn lỗi terminal để retry.

### 5.3. Tự động retry hay để người dùng chủ động?

| Tiêu chí | Auto retry | Manual retry |
| --- | --- | --- |
| Ai khởi phát? | Pipeline theo chính sách lỗi | Người dùng bấm Thử lại |
| Phù hợp | Lỗi tạm thời, request an toàn, giới hạn thời gian | Khi muốn người dùng quyết định sau lỗi |
| Rủi ro | Tăng tải server, người dùng không biết ứng dụng đang đợi | Người dùng có thể bấm nhiều lần liên tiếp |
| Cần thiết kế | Số lần, backoff, timeout, rate limit, hủy khi rời trang | Thông báo rõ, disabled/guard, snapshot request |
| Khi không nên dùng | Lỗi validation, auth, thao tác ghi không idempotent | Khi không có điều kiện để request có thể thành công |

Với request ghi như **đặt hàng, thanh toán, tạo phiếu**, việc retry có thể lặp thao tác trên server nếu response thất lạc. Chỉ retry theo cơ chế đã được thiết kế với **idempotency key/operation ID**, xác nhận trạng thái và quy tắc chống trùng phía backend. **Không thể dùng toán tử RxJS để bảo đảm “thực hiện đúng một lần” trên toàn hệ thống.**

## 6. Phạm vi xử lý lỗi trong higher-order Observable

Việc đặt `catchError` ở đâu có ảnh hưởng trực tiếp đến khả năng **tiếp tục dùng màn hình**.

### 6.1. Bên trong `switchMap`: một lỗi là một kết quả request

~~~ts
const state$ = reload$.pipe(
  switchMap(query =>
    api.search(query).pipe(
      map(items => ({ kind: 'success' as const, items })),
      catchError(() => of({ kind: 'error' as const })),
    ),
  ),
);
~~~

Outer `reload$` vẫn sống. Sau một lỗi, event reload tiếp theo vẫn tạo request mới.

### 6.2. Bên ngoài `switchMap`: có thể kết thúc cả luồng

~~~ts
const state$ = reload$.pipe(
  switchMap(query => api.search(query)),
  catchError(() => of({ kind: 'error' as const })),
);
~~~

Khi request lỗi, `catchError` thay **luồng tổng** bằng `of(...)`. Sau khi `of` hoàn tất, pipeline không còn theo dõi `reload$`. Muốn thiết kế khả năng khôi phục khác, cần chủ ý dùng cơ chế resubscribe hoặc đặt catch ở đúng ranh giới công việc.

### 6.3. Vì sao `catchError(() => EMPTY)` có thể làm spinner bị treo?

~~~ts
import { EMPTY, catchError, startWith } from 'rxjs';

const state$ = api.search('angular').pipe(
  catchError(() => EMPTY),
  startWith({ kind: 'loading' as const }),
);
~~~

Nếu HTTP lỗi, `EMPTY` kết thúc inner mà **không phát một state lỗi**. Giao diện đã nhận `loading` nhưng không nhận thông điệp chuyển sang `error` hay state kết thúc khác, nên có thể **kẹt ở loading**.

Nếu yêu cầu là hiển thị lỗi, hãy trả một giá trị có kiểu:

~~~ts
catchError((error: unknown) => of({
  kind: 'error' as const,
  issue: toDisplayIssue(error),
}))
~~~

`EMPTY` vẫn có chỗ dùng khi **cố ý bỏ qua** một tác vụ không cần biểu diễn, nhưng không phải lựa chọn mặc định cho UX cần giải thích thất bại.

## 7. Complete, error, unsubscribe và `finalize`

Ba dạng kết thúc thường bị nhầm lẫn:

| Diễn biến | Subscriber có nhận `complete` callback? | `finalize` có chạy? |
| --- | --- | --- |
| Observable hoàn tất bình thường | Có | Có |
| Observable báo `error` mà không được phục hồi | Không; nhận `error` callback | Có |
| Bên tiêu thụ gọi `unsubscribe` | Không tự nhận `complete` callback | Có |

`finalize(callback)` chạy khi subscription tương ứng chấm dứt vì **complete, error hoặc unsubscribe**. Nó thích hợp để **dọn tài nguyên**, báo metric hoặc hoàn tất side effect cleanup. Nhưng không nên mặc định xem việc `finalize` chạy là “request thành công”.

Ví dụ:

~~~ts
import { NEVER, Subject, finalize, switchMap } from 'rxjs';

const requests = new Subject<string>();
const cleanedUp: string[] = [];

const subscription = requests.pipe(
  switchMap(name =>
    NEVER.pipe(
      finalize(() => cleanedUp.push(name)),
    ),
  ),
).subscribe();

requests.next('A'); // Inner A đang chạy.
requests.next('B'); // switchMap hủy A, finalize(A).

expect(cleanedUp).toEqual(['A']);

subscription.unsubscribe(); // Inner B bị hủy, finalize(B).
expect(cleanedUp).toEqual(['A', 'B']);
~~~

`finalize` có thể chạy **do request lỗi thời bị hủy**, chứ không phải vì request hoàn tất thành công. Vì vậy, tránh một handler như “cứ finalize là gán state về success” hoặc “cứ finalize là tắt loading toàn cục”.

### 7.1. Tránh race khi dùng boolean loading toàn cục

Xét hai request đọc A và B:

1. Bắt đầu A → `loading = true`.
2. Người dùng chọn B; `switchMap` hủy A rồi subscribe B.
3. `finalize` của A chạy và gán `loading = false`.
4. B thực tế vẫn đang tải, nhưng UI lại hiện “không đang tải”.

Nếu dùng một boolean chung và gán trong các callback không có ngữ cảnh, có thể gặp race. Một giải pháp là dùng **state gắn với request** như mục 4: `loading(query: B)` do inner B phát, `success/error(query: B)` là kết quả của B. Nếu cần xử lý side effect cleanup, phải kiểm tra **request ID** hoặc snapshot tương ứng trước khi cập nhật state toàn cục.

## 8. Hủy request cũ và ngữ nghĩa “Thử lại”

Nút “Thử lại” cần dựa trên **hợp đồng công việc**, không chỉ vào một nhãn UI.

### 8.1. Dữ liệu đọc có thể thay thế: `switchMap`

Tìm kiếm sản phẩm chỉ quan tâm kết quả request mới nhất được chấp nhận. Khi người dùng bấm Tìm hoặc Thử lại, `switchMap` hủy đăng ký HTTP trước rồi bắt đầu request tiếp theo. HTTP ở client thường bị hủy, nhưng backend có thể đã nhận request. Với GET đọc dữ liệu, điều này thông thường chấp nhận được.

Một lần thử lại **không nhất thiết** phải dùng input hiện tại. Nếu đang hiển thị lỗi cho truy vấn `rxjs` mà người dùng đã sửa input thành `ngrx`, nút “Thử lại truy vấn rxjs” phải gửi `rxjs`; nút “Tìm” mới gửi `ngrx`. Đặt tên button rõ ràng giúp tránh bất ngờ.

### 8.2. Ghi dữ liệu không được tự ý hủy

Nếu user bấm “Lưu” hai lần khi request đầu chưa xong:

- **`exhaustMap`** phù hợp khi hợp đồng là **đang lưu thì không nhận lần bấm mới**.
- **`concatMap`** phù hợp khi **từng lệnh lưu được chấp nhận phải xử lý theo thứ tự**.
- **`mergeMap`** có thể dùng cho các lệnh độc lập được phép song song.
- **`switchMap`** hiếm khi là lựa chọn an toàn để bỏ request ghi, vì không thể kết luận server đã hủy thao tác.

Nếu request ghi gặp lỗi mạng, UI **không luôn biết** server đã ghi thành công hay chưa. Thử lại y nguyên có thể tạo bản ghi trùng. Thiết kế cần một operation ID, API truy vấn trạng thái, retry có idempotency hoặc cơ chế hòa giải kết quả.

### 8.3. Thử lại khi ứng dụng còn hoạt động hay qua reload?

Một `Subject` trong component chỉ giữ event trong vòng đời component đang có subscription. Khi trang bị reload hoặc component bị hủy, các request đang chờ/đang chạy theo pipeline có thể bị hủy; event chưa xử lý trong bộ nhớ không tự được phục hồi.

Nếu nghiệp vụ cần **offline queue, tải tệp có thể tiếp tục, lưu giao dịch không thất lạc**, phải bổ sung lưu bền, theo dõi trạng thái server và cơ chế khôi phục. Một nút “Thử lại” trong UI chỉ giải quyết **một phần nhỏ** của bài toán độ tin cậy.

## 9. Hiển thị trạng thái lỗi sao cho người dùng hành động được

Một thông báo lỗi tốt cần trả lời:

1. **Điều gì không hoàn tất?** Ví dụ: “Không tải được sản phẩm cho ‘rxjs’”.
2. **Người dùng có thể làm gì tiếp?** Ví dụ: “Kiểm tra kết nối và thử lại”, “Đăng nhập lại”, “Sửa thông tin đã nhập”.
3. **Thông tin nào đã được giữ lại?** Ví dụ: truy vấn thất bại, dữ liệu trước đó còn hiển thị hay không.
4. **Một lần nhấn thử lại có thể tạo điều gì?** Một request mới hay cùng một giao dịch có thể bị lặp.

Đối với khả năng truy cập:

- Dùng `role="alert"` cho lỗi cần thông báo ngay và `role="status"` cho trạng thái tiến trình không khẩn cấp.
- Nút có nhãn hành động cụ thể như “Thử lại truy vấn rxjs”, không chỉ icon vô nghĩa.
- Đừng chỉ dùng màu sắc để phân biệt lỗi và thành công.
- Không đưa người dùng vào vòng “thử lại mãi” nếu điều kiện lỗi không thay đổi; với `401` cần hành động đăng nhập phù hợp, với validation cần hướng dẫn sửa trường.
- Nếu hiển thị dữ liệu cũ khi làm mới thất bại, **gắn nhãn rõ đó là dữ liệu cũ**. Đừng cho người dùng tưởng dữ liệu đã được cập nhật.

### 9.1. Biến thể giữ dữ liệu thành công gần nhất

Đôi khi ứng dụng đã có danh sách sản phẩm rồi mới gặp lỗi khi refresh. Xóa hết danh sách sẽ làm mất ngữ cảnh. Có thể thiết kế state:

~~~ts
type RefreshState<T> =
  | { kind: 'idle' }
  | { kind: 'loading'; previous: T | null }
  | { kind: 'ready'; value: T; refreshing: boolean }
  | {
      kind: 'refresh-error';
      previous: T | null;
      issue: DisplayIssue;
    };
~~~

Với `refresh-error`, template có thể hiển thị `previous` nếu có, đồng thời đưa cảnh báo “Dữ liệu có thể đã cũ” và nút thử lại. Nhưng điều đó chỉ đúng nếu nghiệp vụ cho phép sử dụng dữ liệu cũ. Trong lĩnh vực yêu cầu tính mới rất cao, không nên giữ thông tin stale mà không có cảnh báo.

### 9.2. Trạng thái lỗi có thể hiển thị khác lỗi kỹ thuật

Đừng bắt component biết chi tiết `HttpErrorResponse.statusText` hay cấu trúc stack trace. Tách:

~~~text
Lớp HTTP / API
      |
      v
HttpErrorResponse / domain error
      |
      v
toDisplayIssue(error) + chính sách retry
      |
      v
CatalogState { kind: 'error', query, issue }
      |
      v
Angular template + nút hành động phù hợp
~~~

Cách này giúp kiểm thử mapping lỗi một lần và tái sử dụng ở nhiều màn hình, nhưng tránh ép mọi lỗi domain vào một thông điệp chung vô nghĩa.

## 10. NgRx: action kết quả lỗi và reducer chuyển state

Khi state dùng chung giữa nhiều component/feature, có thể dùng **NgRx Store** thay vì một Signal tại component. Cấu trúc vẫn giữ nguyên:

- **Action yêu cầu:** `loadRequested({ query })` mang snapshot truy vấn.
- **Effect:** nhận action và gọi HTTP; `switchMap` hoặc toán tử khác theo nghiệp vụ.
- **Action kết quả:** `loadSucceeded`, `loadEmpty` hoặc `loadFailed`.
- **Reducer:** chuyển state sang loading/success/empty/error.
- **Selector:** cung cấp state hiện tại cho template.
- **Retry:** dispatch một action mới chứa **query của lần lỗi**, không phải tùy ý lấy giá trị vừa sửa trong form.

Ví dụ effect:

~~~ts
import { Injectable, inject } from '@angular/core';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import { catchError, map, of, switchMap } from 'rxjs';

@Injectable()
export class CatalogEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(CatalogApi);

  readonly load$ = createEffect(() =>
    this.actions$.pipe(
      ofType(CatalogActions.loadRequested),
      switchMap(({ query }) =>
        this.api.search(query).pipe(
          map(products =>
            products.length > 0
              ? CatalogActions.loadSucceeded({ query, products })
              : CatalogActions.loadEmpty({ query }),
          ),
          catchError((error: unknown) =>
            of(CatalogActions.loadFailed({
              query,
              issue: toDisplayIssue(error),
            })),
          ),
        ),
      ),
    ),
  );
}
~~~

Đây là ví dụ cấu trúc, giả định `CatalogApi`, `CatalogActions` cùng kiểu dữ liệu đã được định nghĩa ở feature và effect được đăng ký. `catchError` nằm trong HTTP inner để một request lỗi **không làm effect ngừng nhận action tiếp theo**.

Reducer có thể dùng các nhánh:

~~~ts
import { createReducer, on } from '@ngrx/store';

const initialState: CatalogState = { kind: 'idle' };

export const catalogReducer = createReducer(
  initialState,
  on(CatalogActions.loadRequested, (_state, { query }) => ({
    kind: 'loading' as const,
    query,
  })),
  on(CatalogActions.loadSucceeded, (_state, { query, products }) => ({
    kind: 'success' as const,
    query,
    products,
  })),
  on(CatalogActions.loadEmpty, (_state, { query }) => ({
    kind: 'empty' as const,
    query,
  })),
  on(CatalogActions.loadFailed, (_state, { query, issue }) => ({
    kind: 'error' as const,
    query,
    issue,
  })),
);
~~~

Trong mô hình này, **error cũng là dữ liệu của state**. Nó không phải “lỗi của store” và không được làm ngừng luồng action. Nếu cần giữ danh sách cũ khi refresh lỗi, mở rộng state và logic reducer tương ứng thay vì luôn thay bằng error toàn màn hình.

## 11. Kiểm thử chuyển trạng thái và thao tác Thử lại

### 11.1. Unit test ánh xạ lỗi

~~~ts
import { HttpErrorResponse } from '@angular/common/http';

const network = new HttpErrorResponse({
  status: 0,
  statusText: 'Unknown Error',
});

const forbidden = new HttpErrorResponse({
  status: 403,
  statusText: 'Forbidden',
});

const overloaded = new HttpErrorResponse({
  status: 503,
  statusText: 'Service Unavailable',
});

expect(toDisplayIssue(network).retryable).toBe(true);
expect(toDisplayIssue(forbidden).retryable).toBe(false);
expect(toDisplayIssue(overloaded).code).toBe('server');
~~~

Test không phụ thuộc thông điệp kỹ thuật thô. Nếu nội dung thông báo phải đúng nguyên văn theo thiết kế sản phẩm, thêm assertion cho `title`, `message` với ngôn ngữ giao diện.

### 11.2. Test Angular: retry dùng đúng query thất bại

~~~ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

TestBed.configureTestingModule({
  imports: [CatalogSearchComponent],
  providers: [
    provideHttpClient(),
    provideHttpClientTesting(),
  ],
});

const fixture = TestBed.createComponent(CatalogSearchComponent);
const component = fixture.componentInstance;
const httpMock = TestBed.inject(HttpTestingController);

expect(component.state().kind).toBe('idle');

component.queryControl.setValue('rxjs');
component.load();
expect(component.state().kind).toBe('loading');

const first = httpMock.expectOne(req =>
  req.url === '/api/products' &&
  req.params.get('q') === 'rxjs',
);

first.flush('Dịch vụ tạm ngừng', {
  status: 503,
  statusText: 'Service Unavailable',
});

const failedState = component.state();
expect(failedState.kind).toBe('error');

component.queryControl.setValue('ngrx');
component.retry();

const repeated = httpMock.expectOne(req =>
  req.url === '/api/products' &&
  req.params.get('q') === 'rxjs',
);

repeated.flush([{ id: 1, name: 'RxJS cơ bản' }]);

expect(component.state().kind).toBe('success');

httpMock.verify();
fixture.destroy();
~~~

Điểm kiểm thử chính: người dùng đã sửa input thành `ngrx` nhưng **retry gửi `rxjs`**, tức dùng snapshot của request lỗi. Vì test dùng component thật và provider HTTP testing, nó kiểm tra cả điểm phát event, state loading và mapping response.

Có thể bổ sung assert chi tiết bằng cách thu hẹp kiểu `CatalogState` sau khi đọc, nhưng không nên dựa vào ép kiểu `any` để bỏ qua hợp đồng state.

### 11.3. Test lỗi không được retry

~~~ts
component.queryControl.setValue('private');
component.load();

const request = httpMock.expectOne(req =>
  req.params.get('q') === 'private',
);

request.flush('Forbidden', {
  status: 403,
  statusText: 'Forbidden',
});

const current = component.state();

if (current.kind !== 'error') {
  throw new Error('Expected error state');
}

expect(current.issue.retryable).toBe(false);

component.retry();
httpMock.expectNone('/api/products');
~~~

Đây là **test case độc lập**: cần setup `TestBed`/component mới như mục 11.2, không chạy nối tiếp nguyên xi sau một fixture đã destroy. Kỳ vọng là method `retry()` không tạo request khi lỗi `403`.

### 11.4. Test thành công rỗng khác error

~~~ts
component.queryControl.setValue('khong-co-san-pham');
component.load();

const request = httpMock.expectOne(req =>
  req.params.get('q') === 'khong-co-san-pham',
);

request.flush([]);

expect(component.state().kind).toBe('empty');
~~~

Cũng là test case độc lập với setup tương tự. Một response thành công trả `[]` phải đưa UI tới **empty**, không phải lỗi và không phải loading.

### 11.5. Test luồng vẫn sống sau một request lỗi

Ở bài test HTTP, sau khi request đầu trả `503`, gọi `component.load()` hoặc `component.retry()` phải tạo được request thứ hai. Nếu `catchError` nằm nhầm ở ngoài `switchMap`, test sẽ phát hiện **không có request mới**.

Ngoài ra, cần kiểm thử:

| Tình huống | Kỳ vọng |
| --- | --- |
| Request A đang chạy, người dùng bấm Tìm B | A bị unsubscribe theo `switchMap`; response cũ không cập nhật UI sau đó |
| Component bị hủy khi HTTP còn chạy | Subscription từ `toSignal` được dọn; không cập nhật component đã hủy |
| Request trả `[]` | State **empty** |
| Request trả `503` | State **error** có retry khả dụng |
| Request trả `401`/`403` | State **error**, không hiện nút retry vô ích |
| Bấm retry sau khi sửa input nhưng chưa tìm mới | Gửi đúng query thất bại |
| Auto retry với `count: 2` | Tối đa ba lượt thử, tôn trọng thời gian chờ |
| Retry của thao tác ghi | Phải có idempotency hoặc hợp đồng backend trước khi khẳng định an toàn |

Có thể dùng **RxJS TestScheduler** để kiểm tra retry/backoff trong virtual time thay vì chờ thời gian thực, và `HttpTestingController` để chủ động phát response/error theo thứ tự mong muốn.

## 12. Các lỗi thiết kế phổ biến

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Bắt lỗi rồi trả `[]` | Không phân biệt “không có dữ liệu” và “không lấy được dữ liệu” | State `empty` khác `error` |
| Chỉ ghi `console.error` | Người dùng không có thông tin/hành động | Ánh xạ sang `DisplayIssue` và hiển thị rõ |
| `catchError` ở cuối stream nghe click | Một lỗi có thể làm cả luồng click kết thúc | Bắt lỗi trong từng inner HTTP |
| `catchError(() => EMPTY)` khi đang loading | Không phát state kết thúc, spinner có thể treo | Phát error state có kiểu |
| Retry mọi lỗi không giới hạn | Tăng tải, lặp request không thể thành công | Phân loại lỗi, giới hạn, backoff |
| Retry POST không có idempotency | Có thể tạo giao dịch/bản ghi trùng | Operation ID, xác nhận, backend idempotent |
| Nút Thử lại đọc form hiện tại | Có thể đổi ý nghĩa request thất bại | Giữ snapshot request trong error state |
| Dùng `finalize` như tín hiệu thành công | Nó chạy cả khi error/unsubscribe | Tách xử lý success/error, chỉ cleanup ở finalize |
| Dùng boolean loading không gắn request | Callback request cũ có thể tắt loading của request mới | State theo request ID/query, flatten phù hợp |
| Không dọn subscription dài hạn | Component bị hủy nhưng callback vẫn tiếp tục | `toSignal`, `AsyncPipe`, `takeUntilDestroyed` |
| Luôn xóa dữ liệu thành công cũ khi refresh lỗi | Người dùng mất ngữ cảnh | Nếu được phép, giữ `previous` và gắn nhãn stale |
| Cho người dùng nhấn retry khi chưa sẵn sàng | Request bị lặp hoặc không an toàn | Guard dựa trên state và chính sách nghiệp vụ |

## 13. Bài tập tự luyện

**Bài 1 — Thiết kế state.** Một màn hình danh sách đơn hàng có các tình huống: chưa tải, đang tải, có 12 đơn, tải thành công nhưng không có đơn, và lỗi mạng. Hãy thiết kế discriminated union để không thể đồng thời là success và error. Chỉ ra state nào có nút Thử lại.

**Bài 2 — Chẩn đoán stream chết.** Một component có `reload$.pipe(switchMap(() => http.get(...)), catchError(() => of([])))`. Sau request lỗi, người dùng bấm Tải lại nhưng không có request mới. Giải thích cơ chế completion và viết lại để một request lỗi không kết thúc outer stream.

**Bài 3 — Snapshot của retry.** Người dùng tải từ khóa `angular`, gặp HTTP `503`, sửa input thành `signals` nhưng chưa bấm Tìm. Hỏi khi bấm “Thử lại lần tải thất bại”, request cần dùng từ khóa nào? Nếu người dùng muốn tìm `signals` thì thao tác nào phải phát event?

**Bài 4 — Tự động retry.** Một GET bị lỗi tạm thời. Chính sách `retry({count: 2, delay: ...})` cho tối đa bao nhiêu lượt thử? Phân biệt lỗi `503` và lỗi `403`. Vì sao cần quan tâm `Retry-After` với `429`?

**Bài 5 — `finalize` và hủy.** Request A bắt đầu, sau đó `switchMap` nhận event B và unsubscribe A. Nếu A có `finalize(() => loading.set(false))`, trong lúc B chạy có nguy cơ gì? Đề xuất cách lưu state để tránh việc A ghi đè trạng thái của B.

**Bài 6 — Ghi dữ liệu.** Một request tạo thanh toán trả lỗi mạng, nhưng server có thể đã hoàn tất thanh toán. Có nên tự động gửi lại POST bằng `retry` không? Cần hợp đồng idempotency và xác nhận nào để không tạo giao dịch trùng?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Tách `idle`, `loading`, `success`, `empty`, `error` bằng field `kind`. Nút Thử lại chỉ nên có với `error` được đánh giá là `retryable`.
2. `catchError` ngoài `switchMap` thay cả luồng bằng `of([])` rồi complete. Đặt `catchError` bên trong inner HTTP, trả state lỗi có kiểu, để outer `reload$` tiếp tục sống.
3. Dùng `angular`, tức snapshot của request lỗi. Bấm **Tìm** mới phải dùng `signals` từ input hiện tại.
4. Tối đa **ba lượt thử** (ban đầu + 2 retry). `503` thường có thể retry có giới hạn; `403` thường phải thay quyền/đăng nhập. `429` cần tránh gửi dồn và tôn trọng thời gian chờ do server yêu cầu.
5. `finalize` chạy cả khi hủy; callback A có thể tắt loading trong lúc B đang chạy. Dùng state gắn với request ID/query hoặc chỉ cập nhật khi request còn là request hiện hành.
6. Không retry POST một cách mù quáng; cần **idempotency key/operation ID**, API xác nhận trạng thái và cơ chế hòa giải kết quả khi response bị thất lạc.

</details>

## Ghi nhớ

- **Lỗi HTTP là sự kiện kỹ thuật; “error” trên UI là một state có cấu trúc.** Hãy chuyển lỗi thành dữ liệu hiển thị được và có hành động tiếp theo.
- **`empty` khác `error`**: API trả danh sách rỗng thành công không giống không lấy được dữ liệu.
- **`catchError` đặt trong inner** giúp một request thất bại không kết thúc luồng sự kiện dài hạn.
- **Manual retry phải giữ snapshot request lỗi**; **auto retry** cần số lần giới hạn, backoff, phân loại lỗi và tuân thủ hợp đồng API.
- **`finalize` chạy khi complete, error hoặc unsubscribe**. Nó phù hợp cho cleanup, không phải bằng chứng công việc thành công.
- **`switchMap` hủy request cũ trên client**, không hoàn tác công việc server đã xử lý; giao dịch ghi cần cơ chế xác nhận/idempotency.
- **Signals và NgRx đều có thể biểu diễn state UI**. RxJS xử lý nguồn event, concurrency và lifecycle; kiểm thử phải bao phủ mọi chuyển trạng thái.

Khi thiết kế thao tác Thử lại, hãy trả lời đầy đủ: **lỗi này là gì, người dùng có thể làm gì, yêu cầu nào sẽ được gửi lại, công việc đó có an toàn để lặp và luồng có còn hoạt động sau lỗi hay không?** Một trạng thái lỗi tốt không chỉ giải thích thất bại mà còn giúp người dùng tiếp tục quy trình đúng cách.
