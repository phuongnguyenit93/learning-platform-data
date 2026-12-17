# Xử lý retry, timeout, lỗi xác thực và thao tác thử lại

## 1. Tại sao một lời gọi HTTP cần nhiều hơn `catchError`?

Một trang quản lý sản phẩm Angular gọi `GET /api/products?q=angular`. Bình thường API trả kết quả trong vài trăm mili giây. Nhưng trong thực tế, request có thể:

- Thất bại do mất mạng, đứt kết nối hoặc lỗi CORS mà trình duyệt không cho biết nguyên nhân chi tiết.
- Trả `503 Service Unavailable` trong một khoảng ngắn rồi phục hồi.
- Trả `429 Too Many Requests` với thời gian chờ từ server.
- Chờ quá lâu so với thời gian người dùng có thể chấp nhận.
- Trả `401 Unauthorized` vì phiên đăng nhập đã hết hiệu lực.
- Trả `403 Forbidden` vì tài khoản không được phép truy cập.
- Bị hủy khi người dùng thay từ khóa hoặc rời khỏi trang.

Nếu đặt `retry(5)` lên **mọi** lỗi, ứng dụng có thể gửi cùng yêu cầu không có quyền sáu lần hoặc lặp lại một thao tác ghi đã thực hiện thành công ở máy chủ. Nếu đặt `catchError(() => of([]))` lên mọi request, trang có thể báo “Không có sản phẩm” dù API đang lỗi. Nếu dùng `timeout` mà không xác định nó bao phủ từng lần thử hay toàn bộ chuỗi, giao diện có thể chờ lâu hơn nhiều so với dự kiến.

Bài này thuộc chương **HTTP phản ứng** của module **ANGULAR_REACTIVE_PROGRAMMING**: tổ chức trạng thái và luồng sự kiện Angular bằng Signals, RxJS và NgRx; kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát subscription, hủy yêu cầu cũ, kiểm thử chuyển đổi trạng thái. Ta sẽ xây **một hợp đồng HTTP rõ ràng** rồi chứng minh các chuyển đổi bằng kiểm thử có kiểm soát.

**Kết quả cần đạt:**

1. Phân loại lỗi `HttpErrorResponse` và `TimeoutError` mà không suy luận quá mức từ `status === 0`.
2. Chỉ tự động retry những lỗi **tạm thời, với thao tác có thể retry an toàn**; giới hạn số lần và thời gian chờ.
3. Biết `timeout` đặt **trước hay sau `retry`** tạo ra hai chính sách khác nhau.
4. Không tự động retry `401`/`403`; tách xử lý phiên đăng nhập khỏi chiến lược retry mạng.
5. Dùng một luồng **refresh token single-flight** cho nhiều request đồng thời, tránh vòng lặp interceptor.
6. Tạo nút **“Thử lại”** hoạt động khi bộ lọc không đổi, đồng thời hủy request GET lỗi thời.
7. Kiểm thử timeout/backoff với thời gian ảo, HTTP testing và việc dọn subscription khi màn hình bị hủy.

## 2. Xác định hợp đồng lỗi và retry theo nghiệp vụ

Trước khi viết toán tử RxJS, cần trả lời: **request này có thể chạy lại mà không gây tác dụng phụ ngoài ý muốn không?**

| HTTP / sự kiện | Ý nghĩa thường gặp | Có nên retry tự động? |
| --- | --- | --- |
| `200` với danh sách `[]` | Thành công, nhưng không có mục phù hợp. | Không; đây không phải lỗi. |
| `400` / `422` | Request sai hoặc dữ liệu không hợp lệ. | Thường không; sửa đầu vào. |
| `401` | Chưa xác thực/phiên hoặc token không hợp lệ. | **Không retry mạng trực tiếp**; có thể đi qua quy trình refresh phiên *một lần* nếu hợp đồng cho phép. |
| `403` | Đã xác định không có quyền thực hiện thao tác. | Không; refresh vô điều kiện không giải quyết quyền. |
| `404` | Tài nguyên không tồn tại theo URL hoặc contract. | Thường không; tùy nghiệp vụ. |
| `408` | Server báo request timeout. | Có thể retry **GET** với giới hạn. |
| `429` | Bị giới hạn tốc độ. | Có thể retry theo `Retry-After` và ngân sách retry, không gửi liên tục. |
| `500`, `502`, `503`, `504` | Lỗi máy chủ/gateway, có thể thoáng qua. | Có thể retry request đọc/idempotent với số lần hữu hạn. |
| `status === 0` ở `HttpErrorResponse` | Lỗi ở tầng client/network/CORS hoặc lỗi không nhận được HTTP response hợp lệ. | Chỉ cân nhắc khi có chính sách; không chắc nguyên nhân là “offline”. |
| `TimeoutError` từ RxJS | Không có emission trong thời gian được cấu hình. | Có thể retry GET nếu phù hợp; timeout không xác nhận server đã dừng xử lý. |
| Unsubscribe do `switchMap` | Consumer chủ động ngừng theo dõi lượt đọc cũ. | Không biến thành lỗi để hiển thị hay tự retry lượt cũ. |

**Phạm vi mặc định của bài:** auto retry chỉ áp dụng cho **GET đọc dữ liệu**, tối đa hai lượt thử lại sau lượt gốc. Với `POST` tạo đơn, thanh toán, gửi email, upload, một kết quả mạng không rõ có thể xảy ra **sau khi máy chủ đã commit**. Không suy ra được phép retry chỉ vì method là `POST` hay vì network báo timeout; cần hợp đồng idempotency key, operation ID và tra cứu kết quả tại server.

### Retry là một chính sách, không phải danh sách mã HTTP cứng cho mọi API

Một API có thể quy định `409 Conflict` là xung đột lâu dài cần sửa dữ liệu, trong khi API khác dùng `409` báo tiến trình đang chạy và có cơ chế polling. Một endpoint có thể trả `404` tạm thời ngay sau khi tạo resource do nhất quán cuối cùng (*eventual consistency*). **Không tự mở rộng retry** nếu hợp đồng endpoint không cho phép; chính sách ví dụ ở đây là mặc định an toàn cho GET danh mục.

Khi `Retry-After` có mặt ở response `429`/`503`, hãy tôn trọng giới hạn của server và **giới hạn tổng thời gian chờ**. Header này có thể là số giây hoặc HTTP-date; một implementation chỉ nhận giây phải ghi rõ giới hạn của nó.

## 3. Nền tảng `HttpClient`: Observable lạnh và vòng đời request

`HttpClient.get<T>()` trả về một Observable thường **lạnh** (*cold*): request được bắt đầu khi có subscription. Mỗi subscription độc lập vào nguồn chưa chia sẻ có thể tạo một request mạng khác.

```ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface Product {
  readonly id: string;
  readonly name: string;
  readonly price: number;
}

@Injectable({ providedIn: 'root' })
export class ProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: query },
    });
  }
}
```

`GET` qua `HttpClient` thường phát một giá trị response rồi `complete()`, hoặc báo `error`. Khi unsubscribe khỏi một HTTP request **chưa hoàn tất**, Angular có thể hủy transport phía client; tuy vậy server có thể đã nhận và xử lý request. **Hủy subscription không đồng nghĩa rollback**.

Không nên viết:

```ts
// Trong component: tạo hai subscription riêng từ một HTTP Observable lạnh.
const products$ = this.api.search('angular');
products$.subscribe(value => console.log('A', value));
products$.subscribe(value => console.log('B', value));
// Có thể sinh hai request GET.
```

Trong component, ưu tiên một `async` pipe, một `toSignal`, hoặc chia sẻ nguồn có **owner và chính sách cache rõ ràng**. Đừng thêm `shareReplay` không suy nghĩ vào mọi tầng service chỉ để “chắc chắn nhanh hơn”.

### `HttpErrorResponse` không phải response thành công

Angular phát các lỗi HTTP qua kênh `error` của Observable:

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { catchError, throwError } from 'rxjs';

const products$ = this.api.search('angular').pipe(
  catchError((error: unknown) => {
    if (error instanceof HttpErrorResponse) {
      console.warn('HTTP status:', error.status);
    }
    return throwError(() => error);
  }),
);
```

Đoạn này minh họa trong component/service đã có `api`. Không log token, header `Authorization`, dữ liệu cá nhân hay raw body nhạy cảm. Với `HttpErrorResponse.status === 0`, trình duyệt thường không cho ứng dụng phân biệt chắc chắn lỗi DNS, offline, CORS hay transport. Khi định nghĩa message UI, dùng thông báo trung tính thay vì khẳng định “bạn đã mất mạng”.

## 4. Tạo loại lỗi có nghĩa cho UI, không hiển thị raw exception

Một UI tốt cần trạng thái và thông báo hành động được, không cần biết mọi chi tiết kỹ thuật trong exception. Tách **phân loại lỗi** khỏi **quyết định retry**:

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { TimeoutError } from 'rxjs';

export type LoadProblem =
  | { kind: 'authentication-required' }
  | { kind: 'permission-denied' }
  | { kind: 'not-found' }
  | { kind: 'rate-limited' }
  | { kind: 'timed-out' }
  | { kind: 'connection-unavailable' }
  | { kind: 'server-unavailable' }
  | { kind: 'unexpected' };

export function classifyLoadError(error: unknown): LoadProblem {
  if (error instanceof TimeoutError) {
    return { kind: 'timed-out' };
  }
  if (!(error instanceof HttpErrorResponse)) {
    return { kind: 'unexpected' };
  }

  switch (error.status) {
    case 0:
      return { kind: 'connection-unavailable' };
    case 401:
      return { kind: 'authentication-required' };
    case 403:
      return { kind: 'permission-denied' };
    case 404:
      return { kind: 'not-found' };
    case 429:
      return { kind: 'rate-limited' };
    default:
      return error.status >= 500
        ? { kind: 'server-unavailable' }
        : { kind: 'unexpected' };
  }
}

export function messageFor(problem: LoadProblem): string {
  switch (problem.kind) {
    case 'authentication-required':
      return 'Phiên đăng nhập không còn hợp lệ. Hãy đăng nhập lại.';
    case 'permission-denied':
      return 'Bạn không có quyền xem dữ liệu này.';
    case 'not-found':
      return 'Không tìm thấy dữ liệu yêu cầu.';
    case 'rate-limited':
      return 'Hệ thống đang giới hạn yêu cầu. Hãy thử lại sau.';
    case 'timed-out':
      return 'Yêu cầu mất quá nhiều thời gian. Hãy thử lại.';
    case 'connection-unavailable':
      return 'Không thể kết nối tới dịch vụ. Kiểm tra kết nối và thử lại.';
    case 'server-unavailable':
      return 'Dịch vụ đang tạm gián đoạn. Hãy thử lại.';
    case 'unexpected':
      return 'Đã xảy ra lỗi không mong muốn. Hãy thử lại.';
  }
}
```

Đây là các hàm **thuần túy**, có thể test riêng mà không cần Angular `TestBed`. Nếu `401` cần điều hướng tới trang đăng nhập, việc điều hướng là **side effect có owner rõ ràng** (auth/session layer hoặc handler của UI), không nằm trong phép phân loại lỗi.

## 5. Retry có điều kiện và backoff hữu hạn

RxJS `retry({ count, delay })` cho phép quyết định **khi nào** một lượt thất bại được thử lại. Với `count: 2`, tổng số lần subscribe vào HTTP Observable lạnh tối đa là **3**: lần gốc và hai lần thử lại.

### Viết chính sách thuần dễ kiểm thử

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { TimeoutError } from 'rxjs';

const TEMPORARY_STATUSES = new Set([408, 429, 500, 502, 503, 504]);

export function isTransientGetFailure(error: unknown): boolean {
  if (error instanceof TimeoutError) return true;

  return error instanceof HttpErrorResponse &&
    (error.status === 0 || TEMPORARY_STATUSES.has(error.status));
}

export function exponentialBackoffMs(retryIndex: number): number {
  // RxJS retry delay nhận retryIndex bắt đầu từ 1.
  const safeIndex = Math.max(1, Math.floor(retryIndex));
  return Math.min(500 * 2 ** (safeIndex - 1), 4_000);
}
```

Với hai lượt retry, thời gian chờ lần lượt là **500 ms** và **1.000 ms**, chưa tính thời gian thực thi từng request. `retryIndex` bắt đầu từ 1; nếu nhầm thành 0, chuỗi backoff có thể không đúng như test mong đợi.

`HttpErrorResponse.status === 0` được liệt kê **có điều kiện**: không thể biết chắc có phải lỗi tạm thời hay do CORS cấu hình sai. Ứng dụng nên giới hạn lần retry, xem trạng thái online/offline nếu phù hợp và hiển thị nút thử lại thay vì lặp vô hạn. Khi người dùng đang offline, việc tự động gửi dồn dập có thể làm trải nghiệm tệ hơn.

### Áp dụng `retry` cho GET

```ts
import { retry, throwError, timer } from 'rxjs';

function withTransientRetry<T>() {
  return retry<T>({
    count: 2,
    resetOnSuccess: false,
    delay: (error: unknown, retryIndex: number) => {
      if (!isTransientGetFailure(error)) {
        return throwError(() => error); // Lỗi vĩnh viễn: dừng ngay.
      }
      return timer(exponentialBackoffMs(retryIndex));
    },
  });
}

const products$ = this.http.get<readonly Product[]>('/api/products').pipe(
  withTransientRetry<readonly Product[]>(),
);
```

Đây là mẫu dùng trong service đã có `http` và `Product`. `delay` trả một Observable. Khi `timer` phát, `retry` **resubscribe** vào nguồn HTTP lạnh để tạo request mới. Nếu `delay` trả `throwError`, retry dừng và chuyển lỗi về consumer.

**Không cho `401` hoặc `403` vào nhóm retry tạm thời.** Lỗi xác thực thuộc một luồng riêng (xem phần 10); gửi lại cùng token hết hạn sau 500 ms thường không giúp gì.

### Khi cần xử lý `Retry-After`

Server có thể trả `Retry-After: 3` (ba giây). Đoạn dưới chỉ hỗ trợ **dạng số giây nguyên không âm**; nó giữ nguyên thời gian server yêu cầu, còn adapter quyết định dừng nếu vượt ngân sách UX:

```ts
import { HttpErrorResponse } from '@angular/common/http';

export function retryAfterMs(error: unknown): number | null {
  if (!(error instanceof HttpErrorResponse)) return null;
  if (error.status !== 429 && error.status !== 503) return null;

  const value = error.headers.get('Retry-After');
  if (value === null || !/^\d+$/.test(value.trim())) return null;

  const seconds = Number(value.trim());
  if (!Number.isSafeInteger(seconds)) return null;

  // Giữ thời gian server yêu cầu; không cắt ngắn rồi retry sớm.
  return seconds * 1_000;
}

export function retryDelayMs(error: unknown, attempt: number): number {
  return retryAfterMs(error) ?? exponentialBackoffMs(attempt);
}
```

Trong bản thực tế phải đối chiếu **hợp đồng API và giới hạn chờ chấp nhận được**. Header cũng có thể là HTTP-date; nếu hỗ trợ dạng ngày, cần xử lý chênh lệch thời gian máy khách và giới hạn thời gian tối đa. Khi server yêu cầu chờ 120 giây nhưng ngân sách UX tối đa 30 giây, **không cắt ngắn thành 30 giây rồi gửi lại**: nên dừng auto retry và hiển thị cho người dùng thời gian chờ phù hợp.

### Có nên thêm jitter?

Khi nhiều client lỗi `503` cùng lúc, cùng backoff cố định có thể khiến chúng thử lại đồng loạt. Production có thể thêm **jitter** (độ lệch ngẫu nhiên có giới hạn) để phân tán tải. Trong test, hãy truyền hàm sinh số ngẫu nhiên có seed hoặc fake clock, **không dùng `Math.random()` trực tiếp** rồi viết assertion thời gian tuyệt đối dễ bị flaky.

## 6. Timeout từng lần thử và timeout của toàn hành trình

`timeout` của RxJS tạo lỗi `TimeoutError` nếu Observable không phát đúng hạn. Với HTTP GET thường chỉ có một response, `timeout({ first: 2_000 })` có nghĩa: **tối đa 2 giây để nhận emission đầu của một lần subscribe**.

### Đặt timeout **trước** retry: áp dụng theo từng attempt

```ts
import { timeout, retry, throwError, timer } from 'rxjs';

const products$ = this.http.get<readonly Product[]>('/api/products').pipe(
  timeout({ first: 2_000 }),
  retry({
    count: 2,
    delay: (error, attempt) => isTransientGetFailure(error)
      ? timer(exponentialBackoffMs(attempt))
      : throwError(() => error),
  }),
);
```

Khi attempt đầu vượt 2 giây, `timeout` unsubscribe nguồn gốc và phát `TimeoutError`. `retry` nhận lỗi ấy, đợi backoff rồi **resubscribe**: lượt mới có một ngưỡng 2 giây riêng.

```text
Attempt 1    2.000 ms tối đa ──timeout──┐
Backoff 1                         500 ms│
Attempt 2    2.000 ms tối đa ──timeout──┤
Backoff 2                       1.000 ms│
Attempt 3    2.000 ms tối đa ──timeout──┘

Tổng thời gian xấu nhất gần 7.500 ms
(3 × 2.000 + 500 + 1.000), chưa tính scheduling/overhead.
```

**Quan trọng:** cấu hình “mỗi attempt tối đa 2 giây” **không có nghĩa người dùng chờ tối đa 2 giây**. Retry làm tổng thời gian dài hơn. Nếu UX yêu cầu giới hạn toàn bộ thời gian, cần **ngân sách tổng** tách biệt.

### Đặt timeout **sau** retry: bao gồm cả thời gian retry/backoff

```ts
const totalBudget$ = this.http.get<readonly Product[]>('/api/products').pipe(
  retry({
    count: 2,
    delay: (error, attempt) => isTransientGetFailure(error)
      ? timer(exponentialBackoffMs(attempt))
      : throwError(() => error),
  }),
  timeout({ first: 5_000 }),
);
```

Với HTTP GET chỉ phát một response, `timeout` ở ngoài sẽ chờ **emission đầu của cả chuỗi retry**, bao gồm các khoảng backoff. Nếu hết 5 giây trước khi thành công, outer timeout lỗi và unsubscribe toàn chuỗi. Hai cách đặt toán tử **không tương đương**.

### Có thể kết hợp hai giới hạn

```ts
const bounded$ = this.http.get<readonly Product[]>('/api/products').pipe(
  timeout({ first: 2_000 }), // Mỗi lượt HTTP.
  retry({
    count: 2,
    delay: (error, attempt) => isTransientGetFailure(error)
      ? timer(exponentialBackoffMs(attempt))
      : throwError(() => error),
  }),
  timeout({ first: 5_000 }), // Toàn hành trình đến response đầu.
);
```

**Đây là một quyết định sản phẩm:** nếu tổng thời gian 5 giây hết trước khi ba attempt dùng hết thời gian riêng, UI nhận một timeout toàn hành trình. `catchError` phải nằm **sau** giới hạn cần chuyển thành trạng thái lỗi. Đừng tuyên bố có “ba lượt retry” nếu ngân sách tổng có thể dừng chuỗi sớm.

### Tránh dùng timeout làm tín hiệu đã hủy giao dịch

Khi client timeout, server vẫn có thể đang xử lý. Với GET, việc từ bỏ kết quả cũ tương đối đơn giản. Với `POST` tạo giao dịch, **timeout chỉ mô tả điều client quan sát được**, không chứng minh server thất bại; bài toán cần operation ID, idempotency và trạng thái “chưa rõ kết quả” nếu hợp đồng yêu cầu.

## 7. Một adapter GET có chính sách timeout và retry tập trung

Để component không phải tự đặt toán tử ở nhiều nơi, gom chính sách vào adapter HTTP có trách nhiệm rõ ràng:

```ts
// resilient-products-api.ts
import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  Observable,
  retry,
  throwError,
  timeout,
  timer,
} from 'rxjs';

import type { Product } from './products-api';
import { isTransientGetFailure, retryDelayMs } from './retry-policy';

@Injectable({ providedIn: 'root' })
export class ResilientProductsApi {
  private readonly http = inject(HttpClient);

  search(query: string): Observable<readonly Product[]> {
    return this.http.get<readonly Product[]>('/api/products', {
      params: { q: query },
    }).pipe(
      timeout({ first: 2_000 }), // Giới hạn một lượt GET.
      retry({
        count: 2,
        delay: (error, attempt) => {
          if (!isTransientGetFailure(error)) {
            return throwError(() => error);
          }
          const waitMs = retryDelayMs(error, attempt);
          // Retry-After vượt toàn bộ ngân sách UX: dừng, không retry sớm.
          if (waitMs >= 5_000) {
            return throwError(() => error);
          }
          return timer(waitMs);
        },
      }),
      timeout({ first: 5_000 }), // Giới hạn tổng kể cả backoff.
    );
  }
}
```

`ResilientProductsApi.search` **không bắt lỗi thành dữ liệu giả**. Nó trả Observable có thể thành công hoặc lỗi; tầng xây ViewModel sẽ quyết định UI nên thể hiện `ready/empty/failed`. Điều này tránh adapter ngầm biến mọi lỗi mạng thành `[]` và khiến ứng dụng hiểu sai dữ liệu.

Nếu `Retry-After` vượt ngân sách tổng 5 giây, adapter dừng auto retry với **lỗi gốc** thay vì cắt ngắn khoảng chờ rồi gửi request quá sớm. Trong một trường hợp khác, backoff ngắn nhưng **thời gian còn lại** của ngân sách đã ít, timeout tổng có thể xảy ra giữa lúc đang chờ; muốn luôn giữ mã lỗi gốc trong tình huống này, cần theo dõi deadline còn lại và quyết định dừng sớm theo policy. Ví dụ giữ cấu hình dễ hiểu để tập trung vào semantics của RxJS.

Nếu một API có policy riêng hoặc muốn retry chỉ trên các status cụ thể, inject một cấu hình hoặc tạo adapter riêng, thay vì dùng cùng policy cho mọi endpoint. Đặc biệt, không thêm một tầng `retry` ở interceptor rồi thêm tiếp ở component: **số lần thử có thể nhân lên** ngoài dự kiến.

## 8. Đặt `catchError` đúng chỗ để luồng màn hình còn sống

Một trang có bộ lọc cần xử lý nhiều lượt GET trong cùng vòng đời. Nếu API A lỗi, người dùng vẫn phải chọn B và thử lại. Vì vậy, nếu `switchMap` tạo một GET cho mỗi bộ lọc, thường đặt `catchError` **bên trong inner Observable**:

```ts
import {
  Observable,
  catchError,
  map,
  of,
  startWith,
  switchMap,
} from 'rxjs';

type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'empty'; query: string }
  | { kind: 'failed'; query: string; problem: LoadProblem; message: string };

function buildSearchVm(
  queries$: Observable<string>,
  load: (query: string) => Observable<readonly Product[]>,
): Observable<SearchVm> {
  return queries$.pipe(
    switchMap(query => {
      if (!query) return of<SearchVm>({ kind: 'idle' });
      return load(query).pipe(
        map((products): SearchVm => products.length
          ? { kind: 'ready', query, products }
          : { kind: 'empty', query }),
        catchError((error: unknown) => {
          const problem = classifyLoadError(error);
          return of<SearchVm>({
            kind: 'failed',
            query,
            problem,
            message: messageFor(problem),
          });
        }),
        startWith({ kind: 'loading', query } as SearchVm),
      );
    }),
  );
}
```

Ví dụ dùng `Product` và `LoadProblem`/`classifyLoadError`/`messageFor` đã định nghĩa ở các phần trước. Một lỗi HTTP trong `load(query)` được chuyển thành `failed(query)` của đúng lượt đó, rồi inner kết thúc; **outer queries$ vẫn được subscribe** và có thể phát query kế tiếp.

Đặt `catchError(() => of(failed))` bên **ngoài** `switchMap` thường làm **toàn bộ outer pipeline bị thay bằng một Observable phát giá trị rồi hoàn tất**, nên người dùng không thể tiếp tục tìm kiếm sau lần lỗi đầu. Nếu cố ý muốn đóng luồng vĩnh viễn sau lỗi, đó là một chính sách khác; không dùng nó cho ô tìm kiếm tương tác.

### Sơ đồ thứ tự giá trị

```text
query "ang"   -> loading(ang) -> failed(ang, server-unavailable)
query "rx"    -> loading(rx)  -> ready(rx, [P02])
query "none"  -> loading(none)-> empty(none)
query ""      -> idle
```

**`empty` là GET thành công trả mảng rỗng, không phải `failed`.** `loading` cũng không phải dữ liệu giả `[]`. Một VM có kiểu giúp template tránh những tổ hợp như `isLoading=true` và `hasError=true` cùng lúc.

## 9. Phân biệt timeout, retry và hủy khi bộ lọc đổi

Khi người dùng nhập query A rồi chuyển sang B, `switchMap` sẽ **unsubscribe inner GET A khi nhận emission B**. Toán tử `timeout` và `retry` trong inner A cũng bị dừng theo subscription; **timer backoff đang chờ của A không được tiếp tục tạo request mới** sau khi inner bị hủy.

```mermaid
sequenceDiagram
    participant UI as Người dùng
    participant Q as query$
    participant S as switchMap
    participant H as HttpClient
    participant V as VM
    UI->>Q: A
    Q->>S: A
    S-->>V: loading(A)
    S->>H: GET A
    H-->>S: 503
    Note over S: Chờ 500 ms để retry A
    UI->>Q: B
    Q->>S: B
    Note over S: Hủy timer retry A
    S-->>V: loading(B)
    S->>H: GET B
    H-->>S: products B
    S-->>V: ready(B)
```

**Giới hạn thời điểm:** nếu query đi qua `debounceTime(300)` hoặc `toObservable(signal)`, B không nhất thiết đến `switchMap` ngay trong lời gọi thay đổi input. Khi đó request/timer A có thể vẫn hoạt động **cho đến lúc B thực sự phát**. Nếu UX cần ẩn dữ liệu A ngay khi input đổi, dùng state trình bày đối chiếu query hiện hành với query của response, hoặc tách luồng ý định tức thời khỏi luồng kích hoạt GET.

Chính sách **mới nhất thắng** hợp lý với GET tìm kiếm; với thao tác gửi đơn hàng có tác dụng phụ, việc unsubscribe không đủ làm kết quả nghiệp vụ bị hủy.

## 10. Lỗi `401`, `403` và refresh token không thuộc retry mạng

Hai mã thường bị nhầm:

**`401 Unauthorized`:** request không có thông tin xác thực hợp lệ. Nếu access token hết hạn và server cho phép dùng refresh token, client có thể thực hiện **một quy trình làm mới phiên** rồi thử lại một **GET được phép replay**. Nếu làm mới thất bại vì phiên không còn hợp lệ, UI cần chuyển sang trạng thái yêu cầu xác thực.

**`403 Forbidden`:** server từ chối quyền truy cập cho request. Không nên mặc định refresh token rồi gửi lại nhiều lần vì việc cấp quyền thuộc chính sách phía server. Nếu ứng dụng có flow quyền đặc biệt, phải dựa trên **hợp đồng auth cụ thể**, không suy ra từ status đơn thuần.

```text
GET /api/products
    │
    ├── 2xx: chuyển dữ liệu vào VM
    │
    ├── 503 / 429 / timeout: retry giới hạn theo chính sách GET
    │
    ├── 401: xác định session hợp lệ?
    │          ├── có refresh hợp lệ: làm mới một lần -> phát lại GET
    │          └── không/refresh thất bại: yêu cầu đăng nhập
    │
    └── 403: hiển thị không đủ quyền, không retry vô hạn
```

**Không dùng `retry(3)` để “sửa” lỗi `401`.** Nó chỉ gửi cùng request/token cũ nhiều lần và có thể gây tăng tải cho hạ tầng xác thực.

### Vì sao nhiều request đồng thời cần single-flight?

Giả sử một dashboard gửi ba GET cùng token hết hạn. Cả ba nhận `401` gần như đồng thời. Nếu mỗi request gọi `POST /auth/refresh` riêng:

- Ba refresh request có thể tranh chấp một **refresh token rotation**.
- Một request refresh thành công, các request khác có thể thất bại do token đã đổi.
- Giao diện có thể bị logout sai lúc một request còn có thể phục hồi.
- Backend phải xử lý nhiều refresh không cần thiết.

**Single-flight** nghĩa là khi một refresh đang chạy, những request khác **chia sẻ kết quả cùng một lượt**. Sau khi refresh kết thúc/lỗi, reference in-flight được dọn để những lần cần thiết trong tương lai tạo lượt mới.

### Quy tắc an toàn của ví dụ

1. Chỉ refresh khi API trả **401** và request ban đầu có access token.
2. Chỉ tự động replay **GET**; với thao tác ghi cần hợp đồng idempotency/authorization riêng.
3. Request tới endpoint refresh phải **bỏ qua interceptor refresh**, tránh vòng lặp 401 → refresh → 401 → refresh.
4. Lượt replay thứ hai nếu còn 401 thì **trả lỗi**, không lặp refresh vô hạn.
5. Không đưa access token/refresh token vào log, message hoặc `HttpErrorResponse` hiển thị trên UI.
6. Thay tài khoản/đăng xuất trong lúc refresh đang chờ phải **vô hiệu hóa kết quả của phiên cũ**.

## 11. Ví dụ triển khai refresh single-flight bằng interceptor (Angular hiện đại)

Đoạn sau là một mẫu **tối thiểu để học về concurrency và cancellation**, không phải một giải pháp bảo mật hoàn chỉnh. Backend cần cung cấp endpoint refresh, quy tắc rotation/cookie phù hợp và hợp đồng xác thực chính thức. Ví dụ giả định access token được quản lý trong bộ nhớ của `AuthSession`; cách cấp/lưu refresh credential phụ thuộc backend và cần bảo vệ CSRF/XSS tương ứng.

### 11.1. Service sở hữu token và lượt refresh hiện hành

```ts
// auth-session.ts
import {
  HttpClient,
  HttpContext,
  HttpContextToken,
  HttpErrorResponse,
} from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import {
  Observable,
  catchError,
  finalize,
  map,
  shareReplay,
  tap,
  throwError,
} from 'rxjs';

export const SKIP_AUTH = new HttpContextToken<boolean>(() => false);

interface RefreshResponse {
  readonly accessToken: string;
}

@Injectable({ providedIn: 'root' })
export class AuthSession {
  private readonly http = inject(HttpClient);
  private currentToken: string | null = null;
  private refreshInFlight$: Observable<string> | null = null;
  private epoch = 0;

  accessToken(): string | null {
    return this.currentToken;
  }

  generation(): number {
    return this.epoch;
  }

  setTokenFromLogin(token: string): void {
    this.epoch++; // Phiên mới: invalidate kết quả refresh của phiên trước.
    this.currentToken = token;
  }

  clearSession(): void {
    this.epoch++;
    this.currentToken = null;
  }

  refreshAccessToken(): Observable<string> {
    if (this.refreshInFlight$ !== null) {
      return this.refreshInFlight$;
    }

    const startedAtEpoch = this.epoch;
    const refresh$ = this.http.post<RefreshResponse>(
      '/api/auth/refresh',
      {},
      {
        context: new HttpContext().set(SKIP_AUTH, true),
      },
    ).pipe(
      map(response => {
        if (startedAtEpoch !== this.epoch) {
          throw new Error('Phiên đã thay đổi khi đang refresh');
        }
        return response.accessToken;
      }),
      tap(token => { this.currentToken = token; }),
      catchError((error: unknown) => {
        // Chỉ lỗi xác thực của chính endpoint refresh mới xóa phiên.
        if (startedAtEpoch === this.epoch &&
            error instanceof HttpErrorResponse &&
            (error.status === 401 || error.status === 403)) {
          this.clearSession();
        }
        return throwError(() => error);
      }),
      finalize(() => {
        this.refreshInFlight$ = null;
      }),
      shareReplay({ bufferSize: 1, refCount: false }),
    );

    this.refreshInFlight$ = refresh$;
    return refresh$;
  }
}
```

**Phân tích ownership:**

- `refreshInFlight$` là reference tới **cùng một Observable chia sẻ** trong lúc refresh chưa hoàn tất. Subscriber thứ hai dùng chung lượt này.
- `shareReplay({ bufferSize: 1, refCount: false })` được chọn **có chủ đích cho request refresh hữu hạn**: nếu một GET bị hủy trong lúc refresh vẫn cần cho GET khác, refresh không bị dừng chỉ vì refCount về 0. Không áp dụng cấu hình này mặc định cho Observable vô hạn.
- `finalize` của upstream dọn reference in-flight khi refresh hoàn thành hoặc lỗi; lượt tương lai có thể tạo request mới.
- `epoch` giúp bỏ kết quả của refresh bắt đầu **trước khi logout hoặc đăng nhập phiên khác**. Khi logout, code sản xuất cũng cần hủy/từ chối những **request protected** còn tồn tại theo chính sách của session và tránh phát lại bằng token cũ.
- `catchError` chỉ xóa session khi **chính refresh endpoint** trả 401/403. Lỗi mạng tạm thời của refresh không chứng minh người dùng đã bị thu hồi phiên; UI có thể báo “không thể xác minh phiên”.

**Giới hạn của mẫu:** single-flight ở đây chỉ trong **một instance service**, thường một tab. Nó không đồng bộ hóa các tab trình duyệt và không giải quyết toàn bộ refresh-token rotation, logout đa thiết bị, token theft hay chiến lược lưu secret. Những phần đó thuộc thiết kế hệ thống xác thực.

### 11.2. Functional interceptor replay một GET sau 401

```ts
// auth-interceptor.ts
import {
  HttpErrorResponse,
  HttpInterceptorFn,
} from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, of, switchMap, throwError } from 'rxjs';
import { AuthSession, SKIP_AUTH } from './auth-session';

export const authInterceptor: HttpInterceptorFn = (request, next) => {
  const session = inject(AuthSession);

  // Chỉ cho phép gắn bearer vào API nội bộ với URL tương đối /api/.
  // Hệ thống thật cần allow-list origin/route đúng hợp đồng.
  if (request.context.get(SKIP_AUTH) ||
      !request.url.startsWith('/api/')) {
    return next(request);
  }

  const usedToken = session.accessToken();
  const generationAtStart = session.generation();
  const outgoing = usedToken === null
    ? request
    : request.clone({
        setHeaders: { Authorization: 'Bearer ' + usedToken },
      });

  return next(outgoing).pipe(
    catchError((error: unknown) => {
      const canRefresh =
        error instanceof HttpErrorResponse &&
        error.status === 401 &&
        request.method === 'GET' &&
        usedToken !== null &&
        generationAtStart === session.generation();

      if (!canRefresh) {
        return throwError(() => error);
      }

      const latestToken = session.accessToken();
      const token$ = latestToken !== null &&
        latestToken !== usedToken
        ? of(latestToken)        // Một GET khác đã refresh thành công.
        : session.refreshAccessToken();

      return token$.pipe(
        switchMap(freshToken =>
          generationAtStart === session.generation()
            ? next(request.clone({
                setHeaders: { Authorization: 'Bearer ' + freshToken },
              }))
            : throwError(() => new Error('Phiên đã đổi trong lúc chờ')),
        ),
      );
    }),
  );
};
```

**Tại sao không có vòng lặp?** Request refresh được gắn `SKIP_AUTH`; interceptor bỏ qua xử lý auth với nó. Request GET phát lại được tạo **trong Observable thay thế của `catchError`**, không tự quay lại vô hạn qua cùng nhánh bắt lỗi. Nếu response GET phát lại vẫn là 401, lỗi sẽ đến subscriber; UI/session layer phải có quy tắc xử lý rõ ràng thay vì lập tức refresh lần hai. Kiểm tra `generationAtStart` trước khi replay còn giúp ngăn request của **phiên cũ** tự chạy lại bằng token của tài khoản mới khi người dùng logout/login giữa chừng.

**Vì sao chỉ replay GET?** Khi server trả 401, thông thường yêu cầu không được phép thực thi, nhưng mẫu học tập chọn giới hạn an toàn rõ ràng. Với POST/PUT, phải xác minh hợp đồng máy chủ, token rotation và idempotency; không “replay mọi method” chỉ để giảm số dòng code.

### 11.3. Đăng ký interceptor

```ts
// app.config.ts
import { ApplicationConfig } from '@angular/core';
import {
  provideHttpClient,
  withInterceptors,
} from '@angular/common/http';
import { authInterceptor } from './auth-interceptor';

export const appConfig: ApplicationConfig = {
  providers: [
    provideHttpClient(withInterceptors([authInterceptor])),
  ],
};
```

Đây là ví dụ cho Angular dùng functional interceptors. Nếu ứng dụng đã cấu hình nhiều interceptor, thứ tự của chúng và cách catch/refresh phải được kiểm thử chung: một tầng retry toàn cục có thể làm tăng số request bất ngờ. Đừng đưa raw token vào console để gỡ lỗi.

## 12. Không biến lỗi xác thực thành retry storm

Một trường hợp sai thường gặp:

```ts
// Không nên: retry một lỗi 401 mà không thay đổi credential.
http.get('/api/profile').pipe(
  retry(5),
);
```

Nếu server luôn trả 401, một subscription có thể gửi tới **sáu request**, tất cả với token không hợp lệ. Khi ba component cùng subscribe, tổng request có thể tăng lên nhiều lần mà vẫn không giúp người dùng đăng nhập được.

Ngược lại, một flow auth có kiểm soát cần xác nhận những tình huống sau:

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Một GET trả 401 vì token hết hạn | Refresh một lần, replay GET nếu refresh thành công. |
| Hai GET đồng thời cùng trả 401 | Cùng chờ **một** refresh in-flight. |
| Một GET nhận 403 | Không gọi refresh; báo không đủ quyền. |
| Refresh endpoint trả 401 | Không refresh lặp; phiên bị coi là không hợp lệ. |
| Refresh endpoint trả 0/503 | Không tự quy lỗi thành “người dùng sai mật khẩu”; hiển thị lỗi tạm thời, có chính sách thử lại riêng. |
| Người dùng logout trong lúc refresh | Kết quả refresh của phiên cũ không được hồi sinh session. |
| GET đã replay tiếp tục trả 401 | Trả lỗi; không tạo vòng lặp refresh. |
| Một POST nhận 401 | Không tự replay bằng ví dụ interceptor ở trên; nghiệp vụ quyết định xử lý tiếp. |

Nếu nhiều lớp cùng thực hiện retry (interceptor mạng, adapter HTTP, ViewModel), có thể xảy ra **nhân số attempt**. Ví dụ hai tầng đều `retry({ count: 2 })` trên cùng GET, số lượt HTTP có thể lên tới **3 × 3 = 9** khi mọi request đều thất bại. Nên có **một owner chính sách auto retry** cho endpoint, trừ khi có lý do kiểm soát và test cụ thể.

### Refresh token cũng là một tác vụ ghi

`POST /auth/refresh` có thể xoay vòng credential ở server, nên **không được auto retry vô điều kiện** nếu response bị mất mà rotation đã xảy ra. Chỉ replay khi backend có hợp đồng idempotency hoặc xử lý refresh retry an toàn. Ví dụ ở phần 11 không gắn retry tự động lên refresh endpoint.

## 13. “Thử lại” bằng nút bấm khác retry tự động

**Auto retry** diễn ra trong một lượt tải sau lỗi có thể phục hồi, không cần người dùng can thiệp. **Manual retry** bắt đầu **một lượt tải mới** khi người dùng chọn thử lại, ngay cả khi bộ lọc không thay đổi.

Sự khác biệt quan trọng:

```text
Lượt tải A với query "angular":
  GET lần 1 -> 503 -> đợi -> GET lần 2 -> timeout -> đợi -> GET lần 3 -> failed

Người dùng bấm "Thử lại":
  Lượt tải B, vẫn query "angular":
  loading -> GET mới (và retry tối đa theo policy nếu lỗi)
```

Nút retry không thể chỉ gọi `queryControl.setValue(queryControl.value)` rồi hy vọng luồng phát lại: `distinctUntilChanged` có thể bỏ cùng giá trị. Cần **sự kiện retry riêng**.

### Luồng query + số phiên thử lại

```ts
// search-vm.ts
import {
  Observable,
  catchError,
  combineLatest,
  distinctUntilChanged,
  map,
  of,
  scan,
  startWith,
  switchMap,
} from 'rxjs';
import type { Product } from './products-api';
import {
  classifyLoadError,
  messageFor,
} from './load-problem';
import type { LoadProblem } from './load-problem';

export type SearchVm =
  | { kind: 'idle' }
  | { kind: 'loading'; query: string }
  | { kind: 'ready'; query: string; products: readonly Product[] }
  | { kind: 'empty'; query: string }
  | { kind: 'failed'; query: string; problem: LoadProblem; message: string };

export function createSearchVm(
  query$: Observable<string>,
  retry$: Observable<void>,
  load: (query: string) => Observable<readonly Product[]>,
): Observable<SearchVm> {
  const normalizedQuery$ = query$.pipe(
    map(value => value.trim()),
    distinctUntilChanged(),
  );

  const retryVersion$ = retry$.pipe(
    scan(version => version + 1, 0),
    startWith(0),
  );

  return combineLatest([normalizedQuery$, retryVersion$]).pipe(
    switchMap(([query]) => {
      if (query === '') return of<SearchVm>({ kind: 'idle' });

      return load(query).pipe(
        map((products): SearchVm => products.length
          ? { kind: 'ready', query, products }
          : { kind: 'empty', query }),
        catchError((error: unknown) => {
          const problem = classifyLoadError(error);
          return of<SearchVm>({
            kind: 'failed',
            query,
            problem,
            message: messageFor(problem),
          });
        }),
        startWith({ kind: 'loading', query } as SearchVm),
      );
    }),
  );
}
```

**Luồng điều phối:**

1. `normalizedQuery$` phát khi query có giá trị mới thực sự khác sau trim.
2. `retryVersion$` bắt đầu với 0 và tăng sau mỗi lần bấm. Nó **không phải giá trị dữ liệu giả**; đó là số lượt kích hoạt tải có ý nghĩa.
3. `combineLatest` phát khi **query đổi hoặc version đổi**.
4. `switchMap` thay GET cũ (hoặc timer backoff cũ) bằng GET của lượt mới.
5. `catchError` nằm trong inner, nên người dùng vẫn thử lại sau một lượt thất bại.
6. Một GET thành công trả `[]` tạo `empty`, không tạo `failed`.

**Lưu ý:** `Subject<void>` dành cho sự kiện “người dùng muốn tải lại”, không phải nơi lưu dữ liệu API. Không đặt `distinctUntilChanged((a,b) => a.query === b.query)` **sau** khi đã ghép retry version; bộ so sánh ấy sẽ vô tình nuốt hết các lần retry cùng query.

### Nên hiện nút “Thử lại” khi nào?

- Khi VM đang `failed`: hiển thị nút rõ ràng kèm thông báo.
- Khi `loading`: ẩn/disable nút để tránh spam. Nếu cần một nút “Hủy”, mô hình hóa ý định hủy riêng.
- Khi `401`: ưu tiên hướng dẫn đăng nhập/khôi phục phiên, không chỉ cho nhấn thử lại vô hạn.
- Khi `403`: hiển thị không có quyền; “Thử lại” có thể không có ý nghĩa cho tới khi quyền thay đổi.
- Khi `429`: tôn trọng `Retry-After`, hạn chế tần suất retry manual nếu backend yêu cầu.
- Sau khi hết retry tự động do `503`/timeout: nút manual retry là một lựa chọn hợp lý, nhưng phải áp dụng cùng chính sách chống spam/ngân sách.

## 14. Component Angular: Reactive Forms + RxJS + `toSignal`

Ví dụ này dùng:

- `FormControl` lưu từ khóa đồng bộ với giá trị khởi tạo **thật** là `''`.
- `ResilientProductsApi` chịu trách nhiệm GET, timeout và auto retry giới hạn.
- `createSearchVm` kết hợp query và thao tác manual retry.
- `toSignal` cung cấp **một ViewModel** cho template và dọn subscription khi component bị hủy.

```ts
// products-search.component.ts
import {
  ChangeDetectionStrategy,
  Component,
  inject,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Subject, startWith } from 'rxjs';
import { ResilientProductsApi } from './resilient-products-api';
import { createSearchVm } from './search-vm';
import type { SearchVm } from './search-vm';

@Component({
  selector: 'app-products-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <label for="query">Tìm sản phẩm</label>
    <input id="query" type="search" [formControl]="queryControl" />

    @if (vm(); as state) {
      @switch (state.kind) {
        @case ('idle') {
          <p>Nhập từ khóa để bắt đầu tìm kiếm.</p>
        }
        @case ('loading') {
          <p role="status">Đang tải "{{ state.query }}"...</p>
        }
        @case ('ready') {
          <p>Có {{ state.products.length }} sản phẩm.</p>
          <ul>
            @for (product of state.products; track product.id) {
              <li>{{ product.name }} – {{ product.price }} đ</li>
            }
          </ul>
        }
        @case ('empty') {
          <p>Không có sản phẩm phù hợp với "{{ state.query }}".</p>
        }
        @case ('failed') {
          <p role="alert">{{ state.message }}</p>
          @if (state.problem.kind === 'authentication-required') {
            <p>Hãy đăng nhập lại để tiếp tục.</p>
          } @else if (state.problem.kind === 'permission-denied') {
            <p>Liên hệ quản trị viên nếu bạn cần quyền truy cập.</p>
          } @else if (state.problem.kind === 'rate-limited') {
            <p>Chờ hết thời gian giới hạn yêu cầu trước khi thử lại.</p>
          } @else {
            <button type="button" (click)="retry()">Thử lại</button>
          }
        }
      }
    }
  `,
})
export class ProductsSearchComponent {
  private readonly api = inject(ResilientProductsApi);
  private readonly retryClick$ = new Subject<void>();

  readonly queryControl = new FormControl('', { nonNullable: true });

  readonly vm = toSignal(
    createSearchVm(
      this.queryControl.valueChanges.pipe(
        startWith(this.queryControl.value),
      ),
      this.retryClick$,
      query => this.api.search(query),
    ),
    { initialValue: { kind: 'idle' } as SearchVm },
  );

  retry(): void {
    this.retryClick$.next();
  }
}
```

### Diễn giải hành vi

1. Khi component xuất hiện, `queryControl.value` thực sự là `''`. `startWith('')` cung cấp giá trị **thật của form**, không phải mảng dữ liệu giả; VM là `idle`, không gửi GET.
2. Người dùng nhập `'angular'`, `valueChanges` phát; VM chuyển `loading(angular)`, adapter gửi GET.
3. Nếu GET bị `503`, adapter có thể auto retry tối đa hai lần theo backoff, còn màn hình vẫn ở `loading` trong cùng lượt. Đây là **chính sách UX** của ví dụ; một thiết kế khác có thể biểu diễn `retrying(attempt, delay)` nếu người dùng cần biết.
4. Nếu tất cả attempt thất bại, `createSearchVm` chuyển lỗi thành `failed` với message an toàn.
5. Nhấn “Thử lại” phát một event vào `retryClick$`, làm version đổi dù query giữ nguyên; VM quay về `loading` và tạo **một lượt GET mới**.
6. Người dùng thay query trong lúc retry hoặc trong lúc backoff: `switchMap` ngừng theo dõi lượt cũ khi query mới phát; kết quả cũ không được render thành dữ liệu mới.
7. `toSignal` tạo một subscription cho VM và mặc định dọn theo injection context. Không có `subscribe()` thủ công trong component.

**Không hiểu sai số lượt HTTP:** nếu người dùng bấm “Thử lại” sau khi adapter đã tự thử ba attempt, lần bấm mới có thể khởi động **tối đa ba attempt nữa**. Đây là lý do UI nên disable thao tác trong lúc loading và server nên có chính sách giới hạn tốc độ.

### Nếu dùng Signal cho query thay vì Reactive Forms

Có thể dùng `query = signal('')`, chuyển thành Observable bằng `toObservable(query)` rồi đưa vào `createSearchVm`. Nhưng `toObservable` được đồng bộ hóa qua Angular effect: nhiều lần `set()` đồng bộ có thể được ổn định trước khi phát tới RxJS. Nếu nghiệp vụ cần giữ **mọi sự kiện riêng biệt**, dùng luồng action thay vì chỉ đọc state mới nhất.

### Có cần `shareReplay` không?

Với **một `toSignal`** và một template, thường không cần thêm `shareReplay` cho VM này. Nếu dữ liệu cần chia sẻ giữa nhiều màn hình, xác định **cache owner**, invalidation, khóa theo user/tenant và lifecycle ở service/Store. `shareReplay({bufferSize:1,refCount:false})` trên một nguồn vô hạn có thể giữ upstream sống dù không còn người dùng; không copy cấu hình single-flight refresh vào mọi Observable.

## 15. NgRx: xử lý lỗi HTTP ở Effect, không phá luồng action

Nếu ứng dụng đã dùng NgRx Store, trạng thái màn hình có thể được dẫn xuất từ selector, còn GET/timeout/retry thực hiện trong NgRx Effect thay vì component.

```ts
// Ý tưởng NgRx, giả định actions/adapter đã được định nghĩa:
loadProducts$ = createEffect(() =>
  this.actions$.pipe(
    ofType(CatalogActions.queryChanged),
    switchMap(({ query }) =>
      this.api.search(query).pipe(
        map(products => CatalogActions.loadSucceeded({ query, products })),
        catchError(error =>
          of(CatalogActions.loadFailed({
            query,
            problem: classifyLoadError(error),
          })),
        ),
      ),
    ),
  ),
);
```

**Điều cần hiểu:** `switchMap` ở đây phù hợp khi chỉ cần **kết quả GET mới nhất** theo query. Nếu có action “Thử lại” với query không đổi, NgRx cần một action riêng hoặc luồng ý định tải thống nhất; không chỉ dựa trên `distinctUntilChanged` của query.

Đối với ghi dữ liệu có tác dụng phụ (đặt hàng, thanh toán), cần chọn `concatMap`, `exhaustMap` hoặc `mergeMap` theo hợp đồng nghiệp vụ. Không dùng `switchMap` theo phản xạ rồi khẳng định đã hủy giao dịch server khi action mới đến.

**Lỗi cần được bắt bên trong inner của Effect** nếu muốn Effect tiếp tục lắng nghe action kế tiếp. Một Effect chết vì HTTP `503` ở lần đầu sẽ khiến giao diện không phản ứng với những action tương lai.

## 16. Kiểm thử policy thuần: không gọi HTTP cũng phát hiện lỗi lớn

Trước khi kiểm thử interceptor hay component, ta có thể chứng minh **mã nào có thể retry** và backoff được tính ra sao bằng test cho các hàm thuần.

```ts
// retry-policy.spec.ts
import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { TimeoutError } from 'rxjs';
import {
  exponentialBackoffMs,
  isTransientGetFailure,
  retryAfterMs,
  retryDelayMs,
} from './retry-policy';

function httpError(status: number, headers?: HttpHeaders) {
  return new HttpErrorResponse({
    status,
    statusText: 'Test response',
    headers,
    url: '/api/products',
  });
}

describe('retry policy', () => {
  it('chỉ đánh dấu các lỗi tạm thời đã định nghĩa', () => {
    for (const status of [0, 408, 429, 500, 502, 503, 504]) {
      expect(isTransientGetFailure(httpError(status)))
        .withContext('status=' + status).toBeTrue();
    }

    for (const status of [400, 401, 403, 404, 422]) {
      expect(isTransientGetFailure(httpError(status)))
        .withContext('status=' + status).toBeFalse();
    }

    expect(isTransientGetFailure(new TimeoutError())).toBeTrue();
    expect(isTransientGetFailure(new Error('lỗi lập trình'))).toBeFalse();
  });

  it('tính hai lượt backoff 500ms rồi 1000ms', () => {
    expect(exponentialBackoffMs(1)).toBe(500);
    expect(exponentialBackoffMs(2)).toBe(1_000);
    expect(exponentialBackoffMs(3)).toBe(2_000);
    expect(exponentialBackoffMs(10)).toBe(4_000); // Capped.
  });

  it('đọc Retry-After dạng giây mà không cắt ngắn thời gian server', () => {
    const headers = new HttpHeaders({ 'Retry-After': '3' });
    expect(retryAfterMs(httpError(429, headers))).toBe(3_000);
    expect(retryDelayMs(httpError(429, headers), 1)).toBe(3_000);
    expect(retryAfterMs(httpError(401, headers))).toBeNull();
    expect(retryAfterMs(httpError(
      429,
      new HttpHeaders({ 'Retry-After': 'tomorrow' }),
    ))).toBeNull();
  });
});
```

Test đầu không chứng minh một status **luôn nên retry ở mọi endpoint**. Nó kiểm tra đúng *policy mặc định của bài* cho GET đọc dữ liệu. Tầng gọi phải biết khi nào chính sách này được phép áp dụng.

### Các ca phân loại nên được test riêng

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { TimeoutError } from 'rxjs';
import { classifyLoadError } from './load-problem';

describe('phân loại lỗi cho UI', () => {
  it('401 không phải 403', () => {
    const unauthenticated = new HttpErrorResponse({ status: 401 });
    const forbidden = new HttpErrorResponse({ status: 403 });

    expect(classifyLoadError(unauthenticated)).toEqual({
      kind: 'authentication-required',
    });
    expect(classifyLoadError(forbidden)).toEqual({
      kind: 'permission-denied',
    });
  });

  it('timeout và lỗi không rõ mạng không bị nhầm với kết quả rỗng', () => {
    expect(classifyLoadError(new TimeoutError())).toEqual({
      kind: 'timed-out',
    });
    expect(classifyLoadError(
      new HttpErrorResponse({ status: 0 }),
    )).toEqual({
      kind: 'connection-unavailable',
    });
  });
});
```

Không mock `Date.now()` hay mạng thật cho các hàm thuần. Nếu có jitter, truyền nguồn số ngẫu nhiên có seed để test không phụ thuộc thời gian hoặc vận may.

## 17. `TestScheduler`: kiểm soát retry và timeout bằng thời gian ảo

Marble test cho phép viết ra chính xác **khi nào subscription thứ hai và thứ ba bắt đầu**. Không cần `await sleep(1500)` hoặc timer thật.

### Test 503: hai retry sau 2 và 4 frame ảo

Để dễ kiểm chứng, test dưới đây dùng backoff **2 frame rồi 4 frame**, thay vì 500/1000 ms production; đó là một chính sách test tách biệt nhưng giữ nguyên cấu trúc `retry({ count, delay })`.

```ts
// retry-marble.spec.ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  catchError,
  of,
  retry,
  throwError,
  timer,
} from 'rxjs';
import { TestScheduler } from 'rxjs/testing';
import { isTransientGetFailure } from './retry-policy';

describe('retry time by TestScheduler', () => {
  it('resubscribe hai lần với backoff rồi báo failed', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
      const unavailable = new HttpErrorResponse({
        status: 503,
        statusText: 'Service Unavailable',
      });

      // Mỗi subscription lỗi sau đúng 1 frame.
      const request$ = cold('-#', undefined, unavailable);

      const result$ = request$.pipe(
        retry({
          count: 2,
          delay: (error, attempt) => isTransientGetFailure(error)
            ? timer(attempt * 2, scheduler)
            : throwError(() => error),
        }),
        catchError(() => of('failed')),
      );

      expectObservable(result$).toBe('---------(f|)', {
        f: 'failed',
      });

      expectSubscriptions(request$.subscriptions).toBe([
        '^!',          // Request 1: frame 0 → 1.
        '---^!',       // Request 2: frame 3 → 4.
        '--------^!',  // Request 3: frame 8 → 9.
      ]);
    });
  });
});
```

**Tự tính thời gian:**

```text
Frame 0: subscribe GET #1
Frame 1: GET #1 phát 503
         backoff lần 1 = 2 frame
Frame 3: subscribe GET #2
Frame 4: GET #2 phát 503
         backoff lần 2 = 4 frame
Frame 8: subscribe GET #3
Frame 9: GET #3 phát 503
         hết ngân sách retry -> catchError phát 'failed' và complete
```

Assertion cả **emission** và **subscription timeline** mới chứng minh số attempt đúng. Một test chỉ thấy `'failed'` có thể vẫn pass dù implementation đã gửi request 10 lần trước đó.

### Test 401: không thử lại dù cấu hình có `count: 2`

```ts
it('401 dừng ngay, không resubscribe theo retry mạng', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ cold, expectObservable, expectSubscriptions }) => {
    const unauthorized = new HttpErrorResponse({
      status: 401,
      statusText: 'Unauthorized',
    });
    const request$ = cold('-#', undefined, unauthorized);

    const result$ = request$.pipe(
      retry({
        count: 2,
        delay: (error, attempt) => isTransientGetFailure(error)
          ? timer(attempt * 2, scheduler)
          : throwError(() => error),
      }),
      catchError(() => of('auth-required')),
    );

    expectObservable(result$).toBe('-(a|)', {
      a: 'auth-required',
    });
    expectSubscriptions(request$.subscriptions).toBe('^!');
  });
});
```

Nếu test xuất hiện subscription thứ hai cho 401, policy đã sai. Lưu ý: test này chỉ kiểm tra **auto retry mạng**, không kiểm tra auth interceptor riêng; auth flow được test bằng `HttpTestingController` ở phần 19.

### Test timeout mà không đợi thời gian thật

```ts
import { NEVER, catchError, of, timeout } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('báo timeout sau 3 frame ảo nếu chưa có emission', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  scheduler.run(({ expectObservable }) => {
    const result$ = NEVER.pipe(
      timeout({ first: 3, scheduler }),
      catchError(() => of('timed-out')),
    );

    expectObservable(result$).toBe('---(t|)', {
      t: 'timed-out',
    });
  });
});
```

Ở đây `NEVER` không phát và không complete. `timeout` phát lỗi ở frame 3, rồi `catchError` biến lỗi thành giá trị test. Không cần chạy `setTimeout` thật và không cần dự đoán tốc độ CI.

## 18. Kiểm thử GET auto retry thực bằng `HttpTestingController` và `fakeAsync`

Unit test với `TestScheduler` chứng minh toán tử RxJS. Tầng integration cần xác minh một lần subscribe lại vào `HttpClient.get()` thực sự tạo **HTTP request mới**, và adapter không gửi request thứ tư.

Ví dụ dành cho Angular test environment hỗ trợ **Zone.js `fakeAsync`**:

```ts
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { ResilientProductsApi } from './resilient-products-api';
import type { Product } from './products-api';

describe('ResilientProductsApi', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
  });

  it('503 -> chờ 500ms -> 503 -> chờ 1000ms -> thành công',
    fakeAsync(() => {
      const backend = TestBed.inject(HttpTestingController);
      const api = TestBed.inject(ResilientProductsApi);

      const results: string[][] = [];
      const subscription = api.search('angular').subscribe(
        products => results.push(products.map(item => item.id)),
      );

      const request1 = backend.expectOne(req =>
        req.url === '/api/products' &&
        req.params.get('q') === 'angular',
      );
      request1.flush('unavailable', {
        status: 503,
        statusText: 'Service Unavailable',
      });

      tick(499);
      backend.expectNone(req =>
        req.url === '/api/products' &&
        req.params.get('q') === 'angular',
      );
      tick(1);

      const request2 = backend.expectOne(req =>
        req.url === '/api/products' &&
        req.params.get('q') === 'angular',
      );
      request2.flush('unavailable', {
        status: 503,
        statusText: 'Service Unavailable',
      });

      tick(999);
      backend.expectNone(req =>
        req.url === '/api/products' &&
        req.params.get('q') === 'angular',
      );
      tick(1);

      const request3 = backend.expectOne(req =>
        req.url === '/api/products' &&
        req.params.get('q') === 'angular',
      );
      request3.flush([
        { id: 'P01', name: 'Sách Angular', price: 150_000 },
      ]);

      expect(results).toEqual([['P01']]);
      backend.expectNone(req => req.url === '/api/products');

      subscription.unsubscribe();
      backend.verify();
    }),
  );
});
```

Trong một dự án, việc `backend.expectNone('/api/products?q=angular')` yêu cầu URL có thứ tự/tham số như test backend nhìn thấy. Khi muốn giảm phụ thuộc vào URL serialization, có thể dùng predicate:

```ts
backend.expectNone(req =>
  req.url === '/api/products' &&
  req.params.get('q') === 'angular',
);
```

Test đang dùng hai lớp kiểm soát:

- `HttpTestingController` quyết định chính xác khi nào response 503/thành công xuất hiện.
- `fakeAsync/tick` tiến thời gian ảo của `timer` trong chính sách backoff, không cần chờ 1,5 giây thật.

**Lưu ý môi trường:** `fakeAsync/tick` phụ thuộc cấu hình Angular testing/Zone.js. Với test runner zoneless hoặc fake timers của một framework khác, dùng scheduler/clock tương ứng; không trộn Jest/Vitest timers, Zone fakeAsync và RxJS `TestScheduler` như thể chúng tự chia sẻ một đồng hồ.

### Test timeout và ngân sách tổng

Với adapter trong phần 7 (timeout 2 giây mỗi attempt, 5 giây toàn bộ), một GET **không trả lời** có thể diễn biến như sau:

```text
t=0       request #1 bắt đầu
t=2000    #1 timeout; backoff 500 ms
t=2500    request #2 bắt đầu
t=4500    #2 timeout; backoff 1000 ms
t=5000    hết ngân sách toàn bộ, dừng chuỗi
t=5500    request #3 KHÔNG được tạo vì subscription đã dừng
```

Test cần assert rằng request #1/#2 bị hủy ở tầng HTTP testing khi timeout và **không xuất hiện request #3** sau khi tổng thời gian đã hết. Đừng chỉ assert `TimeoutError`: một implementation thiếu teardown vẫn có thể để timer retry tiếp tục chạy sau lỗi ở UI.

## 19. Kiểm thử interceptor: hai `401` chỉ tạo một refresh

Đây là test tích hợp quan trọng nhất của phần auth: hai GET đồng thời với token cũ đều nhận 401, nhưng endpoint refresh chỉ được gọi **một lần**, rồi cả hai GET được replay bằng token mới.

```ts
// auth-interceptor.spec.ts
import {
  HttpClient,
  provideHttpClient,
  withInterceptors,
} from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { AuthSession } from './auth-session';
import { authInterceptor } from './auth-interceptor';

interface Item { id: string }

describe('refresh single-flight', () => {
  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
      ],
    });
  });

  it('hai GET nhận 401 cùng dùng một refresh', () => {
    const backend = TestBed.inject(HttpTestingController);
    const http = TestBed.inject(HttpClient);
    const session = TestBed.inject(AuthSession);
    session.setTokenFromLogin('expired');

    const received: string[] = [];
    http.get<Item>('/api/products/P01').subscribe(
      item => received.push(item.id),
    );
    http.get<Item>('/api/products/P02').subscribe(
      item => received.push(item.id),
    );

    const reqA = backend.expectOne('/api/products/P01');
    const reqB = backend.expectOne('/api/products/P02');
    expect(reqA.request.headers.get('Authorization'))
      .toBe('Bearer expired');
    expect(reqB.request.headers.get('Authorization'))
      .toBe('Bearer expired');

    reqA.flush({}, { status: 401, statusText: 'Unauthorized' });
    reqB.flush({}, { status: 401, statusText: 'Unauthorized' });

    const refresh = backend.expectOne('/api/auth/refresh');
    expect(refresh.request.method).toBe('POST');
    expect(refresh.request.headers.has('Authorization')).toBeFalse();
    backend.expectNone('/api/auth/refresh'); // Không có refresh thứ hai.

    refresh.flush({ accessToken: 'fresh' });

    const retriedA = backend.expectOne('/api/products/P01');
    const retriedB = backend.expectOne('/api/products/P02');
    expect(retriedA.request.headers.get('Authorization'))
      .toBe('Bearer fresh');
    expect(retriedB.request.headers.get('Authorization'))
      .toBe('Bearer fresh');

    retriedA.flush({ id: 'P01' });
    retriedB.flush({ id: 'P02' });

    expect(received).toEqual(['P01', 'P02']);
    expect(session.accessToken()).toBe('fresh');
    backend.verify();
  });

  it('403 không khởi động refresh', () => {
    const backend = TestBed.inject(HttpTestingController);
    const http = TestBed.inject(HttpClient);
    TestBed.inject(AuthSession).setTokenFromLogin('token');

    let status = -1;
    http.get('/api/secret').subscribe({
      error: error => { status = error.status; },
    });

    const req = backend.expectOne('/api/secret');
    req.flush({}, { status: 403, statusText: 'Forbidden' });
    expect(status).toBe(403);
    backend.expectNone('/api/auth/refresh');
    backend.verify();
  });
});
```

**Tự đối chiếu logic:**

1. Cả hai GET dùng token `expired`.
2. Lỗi 401 của request A tạo `refreshInFlight$` và subscribe; lỗi B đăng ký cùng Observable đang chạy.
3. `HttpTestingController` chỉ quan sát **một** `POST /api/auth/refresh`.
4. Refresh thành công thay token thành `fresh`, hai GET được phát lại một lần với header đúng.
5. `403` không sinh refresh.

Khi mở rộng test, phải thêm trường hợp refresh trả 401/403 và xác nhận **không có vòng lặp**, token phiên bị vô hiệu hóa; trường hợp logout giữa refresh thì **kết quả token cũ không được phục hồi**. Không lưu token thật vào snapshot/test logs.

### Test refresh thất bại do mạng không đồng nghĩa sai mật khẩu

Nếu `POST /api/auth/refresh` trả `status 0` hoặc 503, adapter không thể kết luận refresh token đã hết hạn: có thể backend đang gián đoạn hoặc kết nối thất bại. Đoạn service ví dụ chỉ xóa session khi refresh endpoint trả 401/403; UI nên phân loại lỗi xác thực **thật** với lỗi liên lạc tạm thời và giữ thông báo phù hợp.

## 20. Marble test: lỗi, tải lại cùng query và chuyển query

Một test cho phép nhìn thấy **hành vi người dùng** hơn là chỉ kiểm tra một HTTP response. Dùng một nguồn query và một nguồn click retry riêng, có thể xác minh lượt retry mới khởi động ngay cả khi query không đổi.

```ts
import { HttpErrorResponse } from '@angular/common/http';
import { TestScheduler } from 'rxjs/testing';
import { createSearchVm } from './search-vm';

describe('manual retry', () => {
  it('sau failed, click retry cho cùng query vẫn tải lại', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    scheduler.run(({ hot, cold, expectObservable }) => {
      const query$ = hot('-a----------|', { a: 'angular' });
      const retryClick$ = hot('------r-----|', { r: undefined });
      const product = { id: 'P01', name: 'Sách Angular', price: 150_000 };
      let calls = 0;

      const vm$ = createSearchVm(query$, retryClick$, () => {
        calls++;
        return calls === 1
          ? cold('--#', undefined, new HttpErrorResponse({ status: 503 }))
          : cold('--p|', { p: [product] });
      });

      expectObservable(vm$).toBe('-l-f--m-r---|', {
        l: { kind: 'loading', query: 'angular' },
        f: {
          kind: 'failed',
          query: 'angular',
          problem: { kind: 'server-unavailable' },
          message: 'Dịch vụ đang tạm gián đoạn. Hãy thử lại.',
        },
        m: { kind: 'loading', query: 'angular' },
        r: {
          kind: 'ready',
          query: 'angular',
          products: [product],
        },
      });
    });
  });
});
```

Sơ đồ thời gian ảo:

```text
Frame 1: query angular -> loading
Frame 3: request đầu lỗi 503 -> failed
Frame 6: người dùng bấm "Thử lại" -> loading dù query vẫn angular
Frame 8: request tiếp theo thành công -> ready(P01)
Frame 12: các nguồn điều khiển complete
```

Nếu `distinctUntilChanged` được đặt sai **sau** kết hợp query và retry version, test sẽ thiếu emission `loading`/`ready` lần thứ hai. Đây là lỗi phối hợp dữ liệu và sự kiện, không phải lỗi thuộc tính `query`.

### Test dọn retry khi component bị hủy

Khi GET đã nhận 503 và đang chờ timer backoff, destroy component có `toSignal` hoặc `async` pipe sẽ unsubscribe cả pipeline thuộc component. Test có thể:

1. Bắt đầu GET A, cho trả lỗi 503; xác nhận có retry timer đang được lên lịch.
2. Destroy fixture **trước hạn backoff**.
3. Tiến đồng hồ ảo quá thời gian dự kiến.
4. Xác nhận `HttpTestingController` không nhận request retry mới và số subscription được quản lý đã đóng.

Đừng kiểm thử teardown bằng `await sleep(2000)`. Dùng `fakeAsync/tick` hoặc `TestScheduler`, với điều kiện xác định **scheduler nào sở hữu timer**.

## 21. Các bẫy triển khai thường gặp

### Bẫy 1: `retry(3)` cho mọi HTTP request

Một lỗi 401 sẽ tiếp tục 401 nếu token không đổi; một request POST có thể đã commit trên server. Auto retry phải có **chính sách theo endpoint và tính an toàn nghiệp vụ**, không phải toán tử mặc định toàn ứng dụng.

### Bẫy 2: Hiểu `count: 2` thành hai attempt tổng cộng

`retry({ count: 2 })` cho phép **hai lần resubscribe sau lượt đầu**, tối đa **ba attempt**. Test phải đếm request thật để phát hiện sai.

### Bẫy 3: Đặt `timeout` trước retry nhưng hứa tổng thời gian bằng một attempt

`timeout({ first: 2000 })` trước retry cấp lại ngân sách cho mỗi attempt; backoff cũng tốn thời gian. Nếu UX đòi trần 5 giây, thêm timeout tổng **sau retry** hoặc cơ chế deadline tương đương.

### Bẫy 4: `catchError(() => of([]))` sau lỗi 503/401

`[]` là dữ liệu rỗng khi API trả thành công. Dùng nó làm fallback cho lỗi biến “dịch vụ đang hỏng” thành “không có kết quả”, khiến người dùng không biết cần thử lại hoặc đăng nhập.

### Bẫy 5: Đặt `catchError` ngoài `switchMap` rồi để luồng filter chết

Một lượt GET lỗi có thể khiến toàn bộ nguồn query không còn được lắng nghe. Bắt lỗi **trong mỗi inner request** và phát VM `failed(query)` nếu yêu cầu là màn hình vẫn tương tác được.

### Bẫy 6: Tự retry `429` mà bỏ qua giới hạn server

Khi server báo `Retry-After`, không spam request nhanh hơn yêu cầu. Nếu khoảng chờ vượt ngân sách UX, **dừng retry và hiển thị rate-limited**, thay vì cắt ngắn thời gian server yêu cầu rồi gửi lại.

### Bẫy 7: Nhầm `status === 0` với “chắc chắn offline”

Status 0 không cho biết chắc DNS, CORS, offline, abort hay các vấn đề transport khác. UI dùng thông báo trung tính, telemetry không ghi lộ credential, và retry hữu hạn.

### Bẫy 8: Ba GET 401 tạo ba refresh token request

Nếu mỗi interceptor branch khởi động refresh mới, có thể tranh chấp refresh-token rotation. Dùng **single-flight** cho refresh in-flight và test bằng hai request 401 đồng thời.

### Bẫy 9: Refresh endpoint đi qua chính interceptor và tự refresh nó

Một 401 từ `POST /auth/refresh` có thể tạo vòng lặp nếu không có quy tắc bỏ qua. Dùng `HttpContextToken` hoặc allow-list theo API, đồng thời chặn retry vô hạn.

### Bẫy 10: Coi `403` là token hết hạn

`403` thường là không đủ quyền. Không mặc định refresh/đăng xuất; hiển thị lời nhắn đúng và để backend quyết định quyền. Chỉ làm khác nếu hợp đồng xác thực ghi rõ.

### Bẫy 11: Không kiểm tra phiên đã thay đổi trong lúc refresh

Người dùng có thể logout hoặc login tài khoản khác trước khi refresh cũ hoàn tất. Nếu kết quả refresh cũ được ghi vào service, token cũ có thể **hồi sinh session**. Dùng generation/epoch và bảo đảm replay không diễn ra dưới danh tính mới.

### Bẫy 12: Thử lại bằng cách set cùng query khi có `distinctUntilChanged`

Phát lại cùng query có thể bị lọc bỏ. Dùng nút retry phát **sự kiện riêng** hoặc tăng request version; kiểm thử cả query không đổi và query thay đổi.

### Bẫy 13: Cho phép nút retry vô hạn khi đang loading

Mỗi click có thể hủy và tạo request mới, hoặc tạo nhiều attempt sau retry tự động. Cần disable/cooldown, phân loại 401/403/429 và tôn trọng ngân sách request của backend.

### Bẫy 14: Một request bị hủy nhưng timer backoff vẫn gửi request mới

Nếu tự dùng `setTimeout` mà không cleanup, request GET A có thể bị retry sau khi người dùng đã xem B. Dùng pipeline RxJS có teardown hoặc hủy timer theo lifecycle và viết test hủy giữa backoff.

### Bẫy 15: Đọc kết quả lỗi đã hết hạn dưới nhãn query mới

Nếu dùng `toObservable(signal)`/debounce, có thể tồn tại khoảng thời gian query input đã đổi nhưng HTTP state còn của query cũ. Mỗi response/VM nên gắn **query hoặc request ID**, và phần trình bày phải đối chiếu ngữ cảnh hiện hành.

### Bẫy 16: Đếm số request bằng số emission VM

Một lượt VM có thể phát `loading` và `ready/failed`; một lượt auto retry có thể tạo **ba request HTTP** nhưng chỉ một `loading` và một `failed`. Test phải kiểm tra cả **subscription HTTP** lẫn **emission trạng thái**.

### Bẫy 17: Dùng `finalize` để khẳng định request thành công

`finalize` chạy khi complete, error **và unsubscribe**. Không set `ready` từ finalize hoặc ghi “đã lưu” khi request chỉ mới bị hủy. Các trạng thái phải dựa trên sự kiện kết quả thực.

### Bẫy 18: Trộn nhiều đồng hồ giả

`TestScheduler` điều khiển Observable nằm trong phạm vi test; `fakeAsync/tick` điều khiển task được Zone fakeAsync theo dõi; fake timer của runner là cơ chế khác. Không giả định tiến một clock sẽ làm mọi loại callback đều chạy.

## 22. Bài tập thực hành: tìm kiếm sản phẩm khi API không ổn định

**Bối cảnh độc lập:** ứng dụng Angular có ô tìm kiếm sản phẩm theo từ khóa. API `GET /api/products?q=...` có thể trả 503, mất kết nối, timeout hoặc 401. Người dùng được bấm “Thử lại” sau lỗi; thay từ khóa phải bỏ kết quả cũ.

**Thông số cố định cho bài tập:**

- Query ban đầu: chuỗi rỗng `''`, chưa gọi API.
- Mỗi GET có timeout **2.000 ms**.
- Auto retry tối đa **2 lần sau request đầu**, chỉ với lỗi được xem là tạm thời.
- Backoff: **500 ms**, sau đó **1.000 ms**.
- Toàn bộ chuỗi một lượt tải có ngân sách tối đa **5.000 ms**.
- GET trả `[]` nghĩa là **thành công rỗng**.
- `401` cho phép thử refresh một lần nếu access token cũ tồn tại; refresh thất bại 401 thì yêu cầu đăng nhập.
- `403` không refresh hay auto retry.
- `429` phải tôn trọng thời gian chờ từ server hoặc dừng retry, không gửi lại sớm.

### Kịch bản A — 503 rồi phục hồi

1. Người dùng nhập `angular`.
2. GET #1 lập tức trả 503.
3. Sau 500 ms ảo, GET #2 trả 503.
4. Sau 1.000 ms ảo tiếp theo, GET #3 trả một sản phẩm P01.

**Câu hỏi:**

- Có bao nhiêu GET được gửi? Thời điểm tối thiểu của GET #2 và #3?
- VM phát những trạng thái nào trước khi `ready(P01)`?
- Nếu chỉ kiểm tra `result.length === 1`, test còn bỏ sót điều gì?
- Nếu #3 cũng 503, UI cần hiển thị gì? Khi bấm retry manual, có phải là GET #4 **thuộc lượt tải mới** không?

### Kịch bản B — Không response và hết ngân sách tổng

1. GET #1 không phát dữ liệu, hết timeout ở mốc 2.000 ms.
2. Backoff 500 ms; GET #2 bắt đầu ở mốc 2.500 ms.
3. GET #2 tiếp tục không phát; timeout ở mốc 4.500 ms.
4. Backoff thứ hai dự kiến 1.000 ms, nhưng ngân sách tổng hết ở mốc 5.000 ms.

**Câu hỏi:** Có được phép gửi GET #3 ở mốc 5.500 ms không? Khi timeout tổng, phải dọn subscription/timer nào? Có thể khẳng định server đã không nhận request #1 không?

### Kịch bản C — Hai GET bị 401 đồng thời

1. Client có access token `expired`.
2. GET P01 và GET P02 đều nhận `401`.
3. Auth service đang refresh phiên và endpoint trả token `fresh`.
4. Hai GET được replay một lần.

**Câu hỏi:** Nên có bao nhiêu `POST /auth/refresh`? Token nào phải có trong request replay? Nếu refresh trả 401 thì có được tạo refresh thứ hai không? Nếu một GET là thao tác ghi có tác dụng phụ, vì sao phải quyết định replay riêng?

### Kịch bản D — Retry thủ công và query đổi trong lúc backoff

1. Query là `'angular'`. Lượt đầu đã tự retry hết ngân sách và VM thành `failed('angular')`.
2. Người dùng bấm “Thử lại” khi query vẫn là `'angular'`.
3. Request mới trả 503 và đang chờ backoff.
4. Người dùng đổi query sang `'rxjs'` trước khi timer cũ phát.
5. GET của `'rxjs'` trả thành công `[]`.

**Câu hỏi:** Làm sao bảo đảm nút retry không bị `distinctUntilChanged` chặn? Timer backoff của `'angular'` có được gửi tiếp GET không? VM cuối cùng phải là `empty('rxjs')` hay `failed('angular')`?

### Nhiệm vụ triển khai và kiểm thử

1. Viết `classifyLoadError(error)` và `isTransientGetFailure(error)`; test cho ít nhất các status `0, 401, 403, 408, 429, 503` và `TimeoutError`.
2. Tạo adapter `HttpClient.get` với `timeout` từng attempt và tổng, `retry` có giới hạn, backoff xác định.
3. Dựng ViewModel union `idle/loading/ready/empty/failed`; không dùng mảng rỗng giả cho loading/lỗi.
4. Thêm retry trigger riêng cho query không đổi.
5. Dùng `toSignal` hoặc `async` pipe để hiển thị state, dọn subscription khi component bị destroy.
6. Dùng `TestScheduler` kiểm tra subscription timelines: auto retry 503, 401 dừng ngay, timeout và manual retry.
7. Dùng `HttpTestingController` và `fakeAsync/tick` (nếu test runner hỗ trợ) để kiểm tra GET được gửi đúng số lần.
8. Tạo hai GET nhận 401, kiểm tra chỉ một refresh, replay bằng token mới và 403 không refresh.
9. Kiểm tra logout khi refresh đang chờ, bảo đảm kết quả refresh cũ không thay đổi phiên mới.
10. Giả định một POST tạo đơn bị timeout sau khi gửi. Giải thích trạng thái `outcome-unknown`, idempotency key và vì sao không thể kết luận rollback chỉ từ unsubscribe.

### Đáp án tự đối chiếu

| Kịch bản | Kết quả đúng |
| --- | --- |
| A — 503, 503, thành công | **3 GET**, request #2 ở 500 ms, request #3 ở 1.500 ms nếu lỗi được trả tức thời; VM `loading → ready(P01)`. |
| A — GET #3 cũng lỗi | Hết **hai lần retry tự động**, VM `failed`; một lần nhấn manual retry tạo **lượt tải mới**. |
| B — liên tiếp timeout | GET #1 ở 0, #2 ở 2.500 ms; timeout tổng ở **5.000 ms**, **không có GET #3** lúc 5.500 ms. |
| C — hai GET 401 | **Một refresh in-flight**, mỗi GET được replay một lần với token mới nếu phiên còn hợp lệ. |
| C — 403 | **Không auto retry/refresh**; thông báo không đủ quyền. |
| D — query đổi trong backoff | Hủy timer/request cũ khi query mới tới `switchMap`; VM cuối là **`empty('rxjs')`**. |

Lưu ý: bảng dựa trên **các kịch bản độc lập**. Không cộng số request giữa A, B, C, D hoặc suy thời điểm của trường hợp này từ trường hợp khác.

## 23. Checklist thiết kế retry/timeout/auth trước khi phát hành

1. **Phân loại endpoint:** GET đọc/idempotent hay thao tác ghi có tác dụng phụ? Có được phép tự động chạy lại không?
2. **Phân loại lỗi:** 401, 403, 404, 429, 5xx, status 0 và `TimeoutError` có ý nghĩa riêng; không coi tất cả như nhau.
3. **Số attempt hữu hạn:** hiểu `count: 2` nghĩa là tối đa ba subscription; kiểm tra cả số HTTP request thật.
4. **Backoff có giới hạn:** tôn trọng `Retry-After`; nếu vượt ngân sách, dừng và hiển thị phù hợp, không retry sớm hơn server yêu cầu.
5. **Timeout rõ phạm vi:** từng request, toàn chuỗi, hay cả hai? Đặt toán tử đúng để phản ánh chính sách.
6. **Kết quả có kiểu:** `idle/loading/ready/empty/failed`; không biến lỗi thành `ready([])`.
7. **`catchError` đúng ranh giới:** inner HTTP/`switchMap` để lỗi một lượt không hủy khả năng tương tác tiếp.
8. **Auth không bị retry storm:** 401 có một flow refresh được kiểm soát; 403 không refresh mặc định; refresh endpoint bỏ qua interceptor.
9. **Single-flight refresh:** nhiều GET 401 chia sẻ một refresh, giới hạn replay một lần; token của phiên cũ không hồi sinh khi user logout/login.
10. **Không lộ secret:** token/header, response nhạy cảm, stack trace không đi vào template/log thông thường.
11. **Manual retry độc lập:** phát một event/version mới dù query không đổi; có disable/cooldown và chính sách cho 429.
12. **Request hiện hành:** response luôn gắn query/request ID; không dùng kết quả A cho UI đang hiển thị B.
13. **Vòng đời subscription:** `async`/`toSignal`/`takeUntilDestroyed` được dùng đúng owner; timer backoff cũ dừng khi bị unsubscribe.
14. **Cache có phạm vi:** dữ liệu phụ thuộc account/tenant không được phát lại sang phiên khác; không áp dụng `shareReplay` của refresh cho mọi stream.
15. **Kiểm thử có điều khiển:** policy unit test, marble/time virtual, HTTP testing và kiểm thử race/logout; không dựa vào sleep thật.
16. **Phân biệt client/server:** abort hoặc timeout không tự hủy transaction đã commit; cần idempotency và xác nhận kết quả nếu là mutation.

## 24. Tổng kết

Một chiến lược **HTTP phản ứng** tốt không chỉ biết “gọi API rồi bắt lỗi”, mà phải đưa ra câu trả lời xác định cho ba câu hỏi: **lỗi nào có thể phục hồi, được phép thử lại bao nhiêu lần và ai đang sở hữu lượt request hiện hành?**

- **Retry tự động** chỉ áp dụng khi endpoint và lỗi cho phép, có số attempt và backoff hữu hạn; không retry vô hạn `401`/`403` hoặc POST có tác dụng phụ.
- **Timeout** trước retry bảo vệ từng attempt; timeout sau retry giới hạn tổng thời gian, bao gồm các khoảng chờ.
- **401 và 403** không cùng ngữ nghĩa. Refresh access token là một workflow xác thực riêng, cần single-flight, chống vòng lặp và vô hiệu hóa kết quả của phiên đã thay đổi.
- **Nút “Thử lại”** tạo một ý định mới dù query không đổi; một retry trigger riêng tránh bị `distinctUntilChanged` nuốt và giữ ViewModel phản ứng với người dùng.
- **`switchMap`** phù hợp với GET mới nhất thắng: khi input mới tới, inner cũ và cả timer backoff liên quan đều được unsubscribe.
- **ViewModel có kiểu** giúp phân biệt chưa tải, đang tải, thành công rỗng, thành công có dữ liệu và lỗi; không che vấn đề backend bằng giá trị giả.
- **Kiểm thử với `TestScheduler` và `HttpTestingController`** chứng minh được số request, thời điểm retry, timeout, refresh dùng chung và teardown mà không phải chờ thời gian thực.

**Nguyên tắc cuối:** hãy coi retry, timeout, xác thực và thao tác thử lại là **những chuyển trạng thái có chính sách rõ**, không phải vài toán tử được thêm tùy ý vào mọi HTTP Observable. Khi mỗi lượt tải có owner, ngân sách và kết quả xác định, Angular Signals/RxJS/NgRx có thể phối hợp nhất quán và kiểm thử được.
