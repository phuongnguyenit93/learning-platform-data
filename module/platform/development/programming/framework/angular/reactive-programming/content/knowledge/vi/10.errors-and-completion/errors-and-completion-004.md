# retry với giới hạn, độ trễ và phân loại lỗi có thể thử lại

## Mục tiêu học tập

Trong module **ANGULAR_REACTIVE_PROGRAMMING**, luồng Angular thường kết hợp sự kiện người dùng, HTTP, router, timer và trạng thái được biểu diễn bằng **Signals, RxJS hoặc NgRx**. Mạng có thể gián đoạn, máy chủ quá tải hoặc dịch vụ tạm thời chưa sẵn sàng. Thử lại đúng cách giúp trải nghiệm ổn định hơn; thử lại sai cách có thể tạo bão request, gửi trùng giao dịch hoặc che giấu lỗi thực sự.

Bài học thuộc chương **Lỗi và hoàn tất**, tập trung vào ba quyết định gắn liền nhau:

1. **Có được thử lại không?** Phân loại lỗi *tạm thời* và lỗi *không có khả năng tự khắc phục chỉ bằng lặp lại*.
2. **Thử lại bao nhiêu lần?** Có ngân sách retry hữu hạn, tính cả lần gửi đầu.
3. **Chờ bao lâu?** Dùng độ trễ, exponential backoff, jitter và tôn trọng tín hiệu từ server khi phù hợp.

Sau bài này, bạn có thể dùng `retry({ count, delay })`, giải thích chính xác hành vi `error/complete/unsubscribe`, tổ chức xử lý lỗi theo từng yêu cầu HTTP trong `switchMap`, cập nhật trạng thái qua Angular Signal và kiểm thử bằng `HttpTestingController` hoặc `TestScheduler`.

> **Nguyên tắc:** Retry là một **chính sách phục hồi có giới hạn**, không phải lệnh “gặp lỗi nào cũng gửi lại vô thời hạn”.

## 1. Mô hình lỗi và hoàn tất của Observable

Observable có ba loại thông báo:

- `next(value)`: phát dữ liệu; một luồng có thể phát nhiều lần.
- `error(err)`: kết thúc subscription bằng lỗi.
- `complete()`: kết thúc bình thường, không có lỗi.

Một subscription đã nhận `error` hoặc `complete` sẽ không tiếp tục nhận `next` từ nguồn đó. `retry` xử lý tình huống nguồn phát lỗi bằng cách **đăng ký lại nguồn Observable upstream** nếu chính sách cho phép.

```text
Một lần thử:
HTTP request #1 ──────── error(503)

Có retry:
HTTP request #1 ── error(503)
                       │
                    chờ 400 ms
                       │
HTTP request #2 ───── error(503)
                       │
                    chờ 800 ms
                       │
HTTP request #3 ───── next(data) ─ complete
                       │
                       ▼
               downstream nhận data, complete
```

Chú ý: `retry` không sửa lỗi của cùng một request đang chạy; với HTTP cold Observable, mỗi lần đăng ký lại thường tạo **một yêu cầu HTTP mới**.

### 1.1. `retry` không giống `catchError`

```ts
import { retry, catchError, of } from 'rxjs';

// Retry: khi upstream lỗi, có thể đăng ký lại upstream.
const retried$ = source$.pipe(
  retry(2)
);

// Catch: thay lỗi bằng một Observable khác, không tự retry.
const recovered$ = source$.pipe(
  catchError(() => of('fallback'))
);
```

`retry(2)` cho tối đa **hai lần thử lại sau lần đầu**. Nếu lỗi vẫn tồn tại sau ba lần thử tổng cộng, nó chuyển tiếp lỗi downstream.

`catchError` không tự gửi lại request; nó có thể biến lỗi thành giá trị như `{ kind: 'error' }` để giao diện hiển thị, hoặc trả lại lỗi bằng `throwError`.

### 1.2. Các nhánh kết thúc khác nhau

| Điều kiện | `retry` làm gì? | Điều downstream nhận |
| --- | --- | --- |
| Upstream phát dữ liệu rồi `complete` | Không retry | Giá trị và `complete` |
| Upstream phát `error` và còn lượt retry | Đăng ký lại upstream (theo delay) | Chưa nhận lỗi cuối, có thể nhận giá trị từ lần thử mới |
| Upstream tiếp tục lỗi sau khi hết lượt | Dừng retry | `error` cuối cùng |
| Subscriber `unsubscribe()` trong lúc chờ | Hủy lịch chờ và subscription được quản lý | Không có lần thử kế tiếp chỉ vì hủy |
| Upstream không phát, không hoàn tất, không lỗi | Không có tín hiệu để retry | Tiếp tục đợi hoặc được hủy từ ngoài |

**Không dùng `retry` để xử lý nguồn hoàn tất nhưng rỗng.** Một HTTP GET thành công trả `[]` là một kết quả, không phải lỗi; nếu nghiệp vụ muốn tải tiếp khi không có dữ liệu thì phải thiết kế chính sách riêng, không trộn với lỗi mạng.

## 2. Giới hạn số lần thử lại

RxJS hỗ trợ cú pháp ngắn và cấu hình:

```ts
import { retry } from 'rxjs';

const a$ = source$.pipe(retry(2));

const b$ = source$.pipe(
  retry({ count: 2 })
);
```

Cả hai cho phép tối đa:

```text
1 lần ban đầu + 2 lần thử lại = 3 lượt đăng ký nguồn.
```

Trong RxJS, `count` là **số lần retry**, **không** phải tổng số attempt. Hàm `delay` nhận `retryCount` bắt đầu từ **1** ở lượt retry đầu, rồi 2, 3, ...

| Cấu hình | Attempt tối đa | Trình tự nếu mọi attempt đều lỗi |
| --- | --- | --- |
| `retry(0)` | 1 | Lần đầu lỗi → báo lỗi |
| `retry(1)` | 2 | Lần đầu lỗi → retry #1 → báo lỗi |
| `retry(2)` | 3 | Lần đầu lỗi → retry #1 → retry #2 → báo lỗi |
| `retry({ count: 3 })` | 4 | Tối đa ba lần thử lại |

**Tránh `retry()` không tham số cho yêu cầu mạng dài hạn:** mặc định nó có thể thử lại không giới hạn. Một sự cố kéo dài sẽ tạo nhiều lượt gọi nếu subscription vẫn tồn tại. Tùy nghiệp vụ, còn cần giới hạn **tổng thời gian chờ**, tỷ lệ retry hoặc ngân sách request ở cấp ứng dụng, không chỉ giới hạn `count`.

### 2.1. Retry đăng ký lại toàn bộ đoạn upstream

```ts
import { defer, of, retry, throwError } from 'rxjs';

let attempts = 0;

const unstable$ = defer(() => {
  attempts++;

  return attempts < 3
    ? throwError(() => new Error('Tạm thời không khả dụng'))
    : of('Đã tải');
});

unstable$.pipe(
  retry(2)
).subscribe(console.log);
// In: "Đã tải"
// attempts === 3
```

`defer` tạo nguồn mới cho từng subscription, minh họa vì sao mỗi lượt retry có thể tạo side effect mới.

Với một Observable có **nhiều giá trị trước khi lỗi**, retry có thể phát lại những giá trị cũ:

```ts
import { concat, of, retry, throwError } from 'rxjs';

const source$ = concat(
  of('A'),
  throwError(() => Error('Lỗi sau A'))
);

source$.pipe(retry(1)).subscribe({
  next: value => console.log(value),
  error: error => console.error(error.message)
});
// In: A, A; sau đó error.
```

Vì vậy `retry` không bảo đảm downstream chỉ nhìn thấy mỗi giá trị đúng một lần. Với `HttpClient.get()` thông thường, mỗi attempt thành công thường phát một phản hồi rồi hoàn tất, nhưng một luồng dài hạn hoặc luồng có side effect ở upstream cần xem xét kỹ **tính lặp lại và idempotency**.

## 3. Phân loại lỗi HTTP: lỗi nào có thể retry?

Angular `HttpClient` thường chuyển thất bại HTTP thành `HttpErrorResponse`. Hãy kiểm tra **loại lỗi**, **mã trạng thái** và **ngữ nghĩa của yêu cầu** trước khi cho retry.

| Lỗi hoặc HTTP status | Khuyến nghị mặc định | Giải thích |
| --- | --- | --- |
| `0` | Có thể retry hữu hạn khi phù hợp | Có thể là mất mạng, lỗi kết nối hoặc CORS; không suy ra chắc chắn nguyên nhân từ `status === 0` |
| `408 Request Timeout` | Thường có thể retry | Server/client trung gian không hoàn thành trong thời hạn; phải cân nhắc yêu cầu có an toàn để gửi lại không |
| `429 Too Many Requests` | Có thể retry **sau khi chờ** | Server yêu cầu giảm tần suất; ưu tiên `Retry-After` nếu có |
| `502 Bad Gateway` | Thường có thể retry | Lỗi gateway có thể thoáng qua |
| `503 Service Unavailable` | Thường có thể retry | Dịch vụ tạm thời không sẵn sàng; có thể kèm `Retry-After` |
| `504 Gateway Timeout` | Thường có thể retry | Hết thời gian chờ giữa các dịch vụ |
| `500 Internal Server Error` | Không mặc định retry mọi trường hợp | Một số lỗi tạm thời, nhưng cũng có thể là lỗi mã nguồn ổn định; cần hợp đồng backend |
| `400 / 422` | Không retry tự động | Dữ liệu yêu cầu không hợp lệ; gửi lại y nguyên thường vô ích |
| `401` | Không retry mù quáng | Có thể cần luồng làm mới xác thực riêng; không lặp request khi chưa sửa thông tin đăng nhập |
| `403` | Không retry tự động | Thiếu quyền thường không tự hết khi gửi lại |
| `404` | Không retry mặc định | Tài nguyên không tồn tại; chỉ retry nếu domain có eventual consistency và hợp đồng rõ |
| `409` | Không retry mù quáng | Xung đột trạng thái cần giải quyết phiên bản hoặc nghiệp vụ |
| `Abort/unsubscribe` | Không tự coi là lỗi để retry | Người dùng đổi màn hình/truy vấn có thể chủ động hủy công việc cũ |

Đây là **chính sách ví dụ**, không phải quy tắc phổ quát. API cụ thể có thể dùng mã lỗi khác hoặc ghi đè ngữ nghĩa HTTP tiêu chuẩn. Quan trọng nhất là hợp đồng phục hồi có chủ đích.

### 3.1. Tính an toàn của hành động quan trọng hơn chỉ status

`GET` dùng để đọc và thường có ngữ nghĩa an toàn, phù hợp với retry khi kết nối tạm thời lỗi. Nhưng **không phải mọi GET đều được triển khai đúng chuẩn**, và các phương thức ghi dữ liệu cần thận trọng hơn:

- **Tạo đơn hàng/thanh toán:** nếu client bị timeout, server có thể đã ghi nhận giao dịch. Gửi lại không có idempotency key có thể tạo bản ghi hoặc giao dịch trùng.
- **POST tạo tài nguyên:** chỉ retry tự động khi backend hỗ trợ cách chống trùng, ví dụ idempotency key ổn định cho cùng một ý định nghiệp vụ.
- **PUT cập nhật trạng thái:** HTTP định nghĩa ngữ nghĩa idempotent, nhưng ứng dụng vẫn phải kiểm soát cạnh tranh cập nhật và phiên bản dữ liệu.
- **DELETE:** cần xem backend có bảo đảm hành vi khi gửi lại và cách xử lý tài nguyên đã bị xóa.

Không dùng `retry` để “bảo đảm lệnh ghi luôn thành công”; hệ thống thực tế có thể cần hàng đợi bền vững, xác nhận từ server, idempotency và giám sát lỗi.

### 3.2. Hàm phân loại lỗi trong Angular

```ts
import { HttpErrorResponse } from '@angular/common/http';

const RETRYABLE_STATUS = new Set([408, 429, 502, 503, 504]);

export function isRetryableHttpError(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse)) {
    return false;
  }

  return error.status === 0 || RETRYABLE_STATUS.has(error.status);
}
```

Hàm này chỉ quyết định **mã lỗi có phù hợp với một retry có giới hạn trong luồng GET minh họa**. Nó không đánh giá trạng thái kết nối internet, quyền ghi hay tác động lên server. Việc `status: 0` có thể bao gồm vấn đề CORS khó phục hồi chỉ bằng retry là lý do luôn phải có giới hạn.

Nếu ứng dụng sử dụng `timeout(...)` của RxJS, lỗi timeout có thể là `TimeoutError` chứ không phải `HttpErrorResponse`. Muốn retry trường hợp này, phải **chủ động đưa `TimeoutError` vào chính sách** và bảo đảm giới hạn tổng thời gian; không dùng `error.status` một cách vô điều kiện.

## 4. Độ trễ và exponential backoff

Retry ngay lập tức có thể làm tình trạng quá tải tệ hơn. Một chiến lược phổ biến là **exponential backoff**: thời gian chờ tăng theo mỗi lần thử lại.

Công thức giới hạn:

\[
d(n)=\min(d_{\max},\ d_{\mathrm{base}}\times 2^{n-1})
\]

Trong đó `n` là số thứ tự retry (bắt đầu từ 1).

Giả sử `base = 400 ms`, `max = 3.000 ms`:

| Retry thứ | Công thức | Delay |
| --- | --- | --- |
| 1 | `400 × 2⁰` | 400 ms |
| 2 | `400 × 2¹` | 800 ms |
| 3 | `400 × 2²` | 1.600 ms |
| 4 | `min(3.000, 3.200)` | 3.000 ms |

Với `count: 2`, chỉ có các delay **400 ms** và **800 ms**. Nếu cả ba attempt đều lỗi, tổng thời gian đợi giữa các lần thử là **1.200 ms**, *chưa cộng thời gian mạng của từng attempt*.

### 4.1. Cấu hình `retry({ count, delay })`

```ts
import { retry, throwError, timer } from 'rxjs';

const MAX_RETRIES = 2;
const BASE_DELAY_MS = 400;
const MAX_DELAY_MS = 3_000;

function retryDelay(error: unknown, retryCount: number) {
  if (!isRetryableHttpError(error)) {
    // Trả lỗi ngay; không tạo một lượt retry mới.
    return throwError(() => error);
  }

  const delayMs = Math.min(
    MAX_DELAY_MS,
    BASE_DELAY_MS * 2 ** (retryCount - 1)
  );

  return timer(delayMs);
}

// Giả định http đã được inject.
const courses$ = http.get<Course[]>('/api/courses').pipe(
  retry({
    count: MAX_RETRIES,
    delay: retryDelay
  })
);
```

Hàm `delay(error, retryCount)` quyết định hành vi trước một lượt retry. Ở đây:

- Nếu lỗi **không** thuộc diện được thử lại, `throwError(() => error)` phát lỗi ngay.
- Nếu lỗi có thể thử lại, `timer(delayMs)` phát một thông báo sau thời gian chờ; `retry` dùng tín hiệu đó để đăng ký lại upstream.
- Khi đã dùng hết `count`, lỗi được phát xuống downstream; `retry` không tiếp tục thử vô hạn.

**Đừng trả `EMPTY` trong hàm `delay` nếu mục tiêu là báo lỗi.** Một notifier hoàn tất không phát có thể khiến chuỗi hoàn tất thay vì chuyển lỗi mong đợi, làm UI nhầm thất bại thành kết thúc bình thường. Hãy dùng `throwError` để bảo toàn nhánh lỗi.

### 4.2. Jitter: tránh nhiều client retry cùng lúc

Khi một dịch vụ gặp sự cố, rất nhiều trình duyệt có thể nhận lỗi cùng thời điểm. Nếu tất cả retry chính xác sau 400 ms, rồi 800 ms, chúng sẽ tạo những đợt request đồng loạt.

**Jitter** thêm tính ngẫu nhiên để phân tán các lần thử. Một công thức full jitter:

\[
d_{\mathrm{jitter}}(n)=U(0,\ \min(d_{\max},d_{\mathrm{base}}2^{n-1}))
\]

Trong đó `U(0, x)` là số ngẫu nhiên trong khoảng từ 0 tới `x`.

```ts
function jitteredDelayMs(retryCount: number): number {
  const cap = Math.min(
    MAX_DELAY_MS,
    BASE_DELAY_MS * 2 ** (retryCount - 1)
  );

  return Math.floor(Math.random() * cap);
}
```

Có thể dùng `timer(jitteredDelayMs(retryCount))` trong chính sách retry. Khi kiểm thử, **đưa hàm random hoặc hàm tính delay vào thành phần có thể tiêm/thay thế**, tránh unit test phụ thuộc vào số ngẫu nhiên thật. Nếu một lỗi `429` có `Retry-After` thì không nên cho jitter tạo lượt retry **sớm hơn thời gian server yêu cầu chờ**.

### 4.3. Tôn trọng `Retry-After` từ server

Server có thể trả header `Retry-After`, thường trong phản hồi `429` hoặc `503`. Header có thể là:

- Số giây cần chờ, ví dụ `Retry-After: 5`.
- Ngày/giờ HTTP, ví dụ một mốc GMT.

Hàm parse minh họa:

```ts
export function retryAfterMs(
  rawHeader: string | null,
  nowMs = Date.now()
): number | null {
  if (rawHeader === null) return null;

  const value = rawHeader.trim();

  if (/^\d+$/.test(value)) {
    const seconds = Number(value);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }

  const timestamp = Date.parse(value);
  return Number.isFinite(timestamp)
    ? Math.max(0, timestamp - nowMs)
    : null;
}
```

Ví dụ sử dụng:

```ts
if (
  error instanceof HttpErrorResponse &&
  (error.status === 429 || error.status === 503)
) {
  const waitMs = retryAfterMs(error.headers.get('Retry-After'));
  // Nếu waitMs !== null, ưu tiên chờ đủ lâu theo server.
}
```

**Giới hạn sản phẩm:** nếu server yêu cầu chờ 2 phút nhưng ứng dụng chỉ cho phép tác vụ tìm kiếm chờ tối đa 10 giây, **đừng âm thầm rút ngắn xuống 10 giây rồi retry sớm hơn chỉ dẫn server**. Hãy dừng retry và hiển thị trạng thái phù hợp, hoặc điều phối lại yêu cầu sau thời gian được phép khi đó là quyết định nghiệp vụ. Đối với API khác origin, trình duyệt chỉ cho JavaScript đọc một số header theo quy tắc CORS; server có thể cần expose `Retry-After`.

### 4.4. Retry budget không chỉ là số lượt

Trong ứng dụng lớn còn cần:

- **Giới hạn thời gian** để một thao tác không chờ quá lâu.
- **Giới hạn số lần** bằng `count`.
- **Giới hạn lưu lượng** ở cấp client/service, đặc biệt khi nhiều component cùng gọi một endpoint.
- **Theo dõi metrics**: số lượt thành công ngay, thành công sau retry, thất bại sau cùng, số lượt bị hủy.
- **Chính sách ưu tiên server**: tôn trọng rate limit, `Retry-After` và các quy tắc từ backend.

Backoff chỉ làm thưa các lần thử; nó không thay thế một cơ chế bảo vệ dịch vụ bị quá tải ở cấp hệ thống.

## 5. Đặt `retry`, `catchError` và `finalize` ở đâu?

Vị trí toán tử là một phần của hợp đồng lỗi.

### 5.1. Retry trước khi chuyển lỗi thành trạng thái

```ts
const load$ = http.get<Course[]>('/api/courses').pipe(
  retry({ count: MAX_RETRIES, delay: retryDelay }),
  map(courses => ({ kind: 'loaded' as const, courses })),
  catchError(error => of({
    kind: 'error' as const,
    courses: [] as Course[],
    message: 'Không thể tải khóa học'
  }))
);
```

`retry` quan sát lỗi HTTP trực tiếp và có cơ hội đăng ký lại. Nếu hết lượt retry hoặc lỗi không được phép retry, `catchError` chuyển lỗi thành một giá trị trạng thái để giao diện xử lý.

Phản ví dụ:

```ts
const wrong$ = http.get<Course[]>('/api/courses').pipe(
  catchError(() => of<Course[]>([])),
  retry(2)
);
```

`catchError` đã thay lỗi thành một mảng `[]` rồi hoàn tất bình thường, nên `retry` phía sau **không nhìn thấy lỗi nào** để thử lại. Nó còn khiến giao diện không phân biệt được dữ liệu rỗng hợp lệ với lỗi mạng.

### 5.2. Đặt xử lý lỗi **trong** mỗi inner của `switchMap`

```ts
const result$ = keyword$.pipe(
  switchMap(term =>
    http.get<Course[]>('/api/courses', {
      params: { q: term }
    }).pipe(
      retry({ count: MAX_RETRIES, delay: retryDelay }),
      catchError(() => of<Course[]>([]))
    )
  )
);
```

Trong ví dụ rút gọn này, nhánh lỗi được chuyển thành `[]` (chỉ dùng khi nghiệp vụ chủ ý chấp nhận). Quan trọng là `catchError` nằm **bên trong request**, để một lần HTTP thất bại không làm chấm dứt luồng từ khóa.

Nếu chuyển `catchError` ra ngoài cùng và trả `of([])`, luồng `keyword$` có thể kết thúc sau lỗi đầu tiên. Các lần nhập sau sẽ không tạo request nữa.

### 5.3. Retry chỉ phần thực sự được phép chạy lại

`retry` đăng ký lại **toàn bộ upstream phía trước nó**. Nếu upstream có side effect như tạo giao dịch, ghi local state hoặc gửi metric, side effect đó có thể lặp lại.

```ts
// Không tốt khi side effect này không được phép lặp:
const unsafe$ = defer(() => {
  analytics.track('checkout_requested');
  return http.post('/api/checkout', order);
}).pipe(
  retry(2)
);
```

Không được tự động retry lệnh checkout chỉ vì một mã 503 mà chưa có hợp đồng chống ghi trùng. Nếu cần thống kê mỗi **ý định người dùng**, ghi sự kiện ở ranh giới hành động trước pipeline request; nếu cần thống kê **mỗi attempt HTTP**, đặt telemetry bên trong phần có thể retry và đặt tên metric rõ nghĩa.

### 5.4. `finalize` theo từng attempt hay toàn request có retry?

Xem hai vị trí:

```ts
import { finalize, retry } from 'rxjs';

// A: finalize ở upstream retry -> có thể chạy mỗi attempt.
const perAttempt$ = http.get<Course[]>('/api/courses').pipe(
  finalize(() => console.log('Kết thúc một subscription HTTP')),
  retry({ count: 2, delay: retryDelay })
);

// B: finalize ở downstream retry -> chạy khi toàn pipeline kết thúc/hủy.
const perOperation$ = http.get<Course[]>('/api/courses').pipe(
  retry({ count: 2, delay: retryDelay }),
  finalize(() => console.log('Kết thúc cả chuỗi tải có retry'))
);
```

`finalize` chạy khi subscription phạm vi của nó **complete, error hoặc unsubscribe**. Với A, callback thuộc về mỗi lượt đăng ký upstream; với B, callback thuộc toàn thao tác gồm các lượt retry và khoảng chờ. Đặt đúng phạm vi khi quản lý spinner, bộ đếm request hoặc tài nguyên ngoài.

**Không coi `tap({ complete })` là thay thế `finalize`**: unsubscribe do đổi route/từ khóa không phải thông báo complete. Nếu cần biểu diễn lý do kết thúc, hãy thiết kế trạng thái hoặc metric riêng, vì `finalize` không tự nói được “thành công/lỗi/hủy”.

## 6. Ví dụ Angular hoàn chỉnh: tìm kiếm với retry có giới hạn

Giả định backend cung cấp `GET /api/courses?q=<term>` trả danh sách `Course[]`. Khi người dùng nhập từ khóa:

- Chờ 300 ms để giảm request không cần thiết.
- Chỉ quan tâm kết quả của truy vấn mới nhất bằng `switchMap`.
- Retry tối đa **hai lần** nếu HTTP gặp `0`, `408`, `429`, `502`, `503` hoặc `504`.
- Chờ **400 ms** rồi **800 ms** giữa các lần retry; không retry lỗi 4xx như 400/401/403/404 (trừ 408/429 theo chính sách).
- Biểu diễn `loading / loaded / error` thành **giá trị** thay vì tự đẩy vào nhiều Subject.
- Dùng `toSignal` để template Angular đọc trạng thái; subscription được quản lý theo vòng đời component.

Ví dụ dùng Angular 17+ với standalone component, Reactive Forms, `HttpClient`, Signals và RxJS. Cần cấu hình `provideHttpClient()` khi bootstrap. API và chính sách mã lỗi là giả định minh họa; trường hợp server có `Retry-After` phải nâng cấp hàm delay theo mục 4.3.

### 6.1. Sơ đồ pipeline

```mermaid
flowchart LR
    U["FormControl.valueChanges"] --> D["trim + debounceTime + distinctUntilChanged"]
    D --> S["switchMap: từ khóa mới nhất"]
    S --> H["HttpClient GET: attempt #1"]
    H --> Q{"Thành công?"}
    Q -- "Có" --> L["loaded(courses)"]
    Q -- "Không" --> E{"Lỗi được retry?"}
    E -- "Có, còn lượt" --> W["chờ backoff"]
    W --> H
    E -- "Không / hết lượt" --> R["error(message)"]
    S --> I["loading"]
    I --> V["toSignal"]
    L --> V
    R --> V
```

### 6.2. Mã component

```ts
import { Component, inject } from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError,
  debounceTime,
  distinctUntilChanged,
  map,
  of,
  retry,
  startWith,
  switchMap,
  throwError,
  timer
} from 'rxjs';

interface Course {
  id: string;
  title: string;
}

type LoadState =
  | { kind: 'loading'; courses: Course[]; message: null }
  | { kind: 'loaded'; courses: Course[]; message: null }
  | { kind: 'error'; courses: Course[]; message: string };

const INITIAL_STATE: LoadState = {
  kind: 'loading',
  courses: [],
  message: null
};

const RETRYABLE_STATUS = new Set([408, 429, 502, 503, 504]);

function isRetryableHttpError(error: unknown): boolean {
  return error instanceof HttpErrorResponse &&
    (error.status === 0 || RETRYABLE_STATUS.has(error.status));
}

function retryDelay(error: unknown, retryCount: number) {
  if (!isRetryableHttpError(error)) {
    return throwError(() => error);
  }
  const delayMs = Math.min(3_000, 400 * 2 ** (retryCount - 1));
  return timer(delayMs);
}

@Component({
  selector: 'app-course-search',
  standalone: true,
  imports: [ReactiveFormsModule],
  template: `
    <label>
      Tìm khóa học
      <input [formControl]="keyword" placeholder="Nhập từ khóa" />
    </label>

    @if (state().kind === 'loading') {
      <p>Đang tải khóa học (có thể đang thử lại)...</p>
    }

    @if (state().kind === 'error') {
      <p role="alert">{{ state().message }}</p>
    }

    @if (state().kind === 'loaded') {
      <ul>
        @for (course of state().courses; track course.id) {
          <li>{{ course.title }}</li>
        } @empty {
          <li>Không tìm thấy khóa học.</li>
        }
      </ul>
    }
  `
})
export class CourseSearchComponent {
  private readonly http = inject(HttpClient);

  readonly keyword = new FormControl('', { nonNullable: true });

  private readonly loadState$ = this.keyword.valueChanges.pipe(
    startWith(this.keyword.value),
    map(value => value.trim()),
    debounceTime(300),
    distinctUntilChanged(),
    switchMap(term =>
      this.http.get<Course[]>('/api/courses', {
        params: { q: term }
      }).pipe(
        retry({
          count: 2,
          delay: retryDelay
        }),
        map((courses): LoadState => ({
          kind: 'loaded',
          courses,
          message: null
        })),
        startWith({
          kind: 'loading',
          courses: [],
          message: null
        } as LoadState),
        catchError(() => of<LoadState>({
          kind: 'error',
          courses: [],
          message: 'Không tải được khóa học. Vui lòng thử lại.'
        }))
      )
    )
  );

  readonly state = toSignal(this.loadState$, {
    initialValue: INITIAL_STATE
  });
}
```

### 6.3. Phân tích từng vị trí quan trọng

1. **`startWith(keyword.value)`** cấp từ khóa ban đầu; vì nằm trước `debounceTime(300)`, request đầu tiên cũng chờ khoảng 300 ms.
2. **`switchMap`** quản lý một chu kỳ HTTP/retry cho mỗi từ khóa. Khi từ khóa mới thực sự phát sau debounce, chu kỳ cũ bị hủy, kể cả khi nó đang đợi timer retry.
3. **`retry`** đặt trực tiếp trên HTTP GET; mỗi lượt retry chỉ tạo lại request đọc, không chạy lại luồng `FormControl.valueChanges`.
4. **`map`** đổi kết quả thành trạng thái `loaded` khi HTTP thành công, kể cả khi server trả `[]`. Mảng rỗng **không** phải lỗi.
5. **`startWith(loading)`** đặt **sau `retry`** nhưng **trong `switchMap`**, nên mỗi từ khóa mới phát một `loading`. Nó không phát lại `loading` ở mỗi attempt retry; điều này được chọn có chủ đích để UI không nhấp nháy.
6. **`catchError`** biến lỗi đã hết ngân sách retry hoặc lỗi không retryable thành `error`, giữ cho luồng input còn sống ở lần nhập tiếp theo.
7. **`toSignal`** subscribe trong injection context của component và dọn subscription khi component bị hủy; không cần `subscribe` thủ công hoặc một `BehaviorSubject` sao chép trạng thái.

**Giới hạn quan trọng của debounce:** nếu người dùng gõ ký tự mới ở thời điểm t, request cũ **chỉ bị hủy khi từ khóa mới đi qua debounce**. Trong khoảng chờ, kết quả cũ vẫn có thể tới. Nếu UI phải vô hiệu hóa kết quả cũ ngay khi bắt đầu gõ, cần một tín hiệu hủy hoặc trạng thái đánh dấu truy vấn đã lỗi thời ở lớp sự kiện thô.

**Giới hạn HTTP:** hủy subscription khi `switchMap` thay từ khóa hoặc component bị hủy giúp dừng việc nhận kết quả cũ và thường hủy HTTP phía client, nhưng không bảo đảm server đã ngừng xử lý. Với lệnh ghi, cần hợp đồng idempotency và ngữ nghĩa nghiệp vụ riêng.

### 6.4. Mô phỏng một chuỗi sự kiện

| Thời điểm | Sự kiện | Kết quả UI / network |
| --- | --- | --- |
| t = 0 | Từ khóa ban đầu `angular`, chờ debounce | `loading` từ `initialValue` |
| t ≈ 300 ms | `switchMap` khởi động GET | Request #1 |
| GET #1 trả `503` | Chính sách cho retry | Chờ 400 ms, UI vẫn `loading` |
| Hết 400 ms | Retry #1 | Request #2 |
| GET #2 trả `503` | Còn một lượt retry | Chờ 800 ms, UI vẫn `loading` |
| Hết 800 ms | Retry #2 | Request #3 |
| GET #3 trả dữ liệu | Thành công | `loaded(courses)` |
| Nếu GET #3 vẫn lỗi | Hết ngân sách | `error(message)` |
| Nếu người dùng đổi từ khóa trong lúc chờ | `switchMap` nhận từ khóa mới sau debounce | Hủy timer/request cũ, bắt đầu chu kỳ mới |

Nếu request #1 trả `404`, `retryDelay` chuyển lỗi ngay. UI sang `error` mà không chờ 400 ms hoặc gửi request #2.

### 6.5. Có nên hiển thị số lần thử lại?

Ví dụ ở trên chỉ hiển thị một trạng thái `loading`, đủ cho màn hình đơn giản. Nếu cần hiển thị “Đang thử lần 2/3”, nên đưa **tiến trình retry** vào một mô hình trạng thái có chủ sở hữu rõ ràng (ví dụ `{ kind: 'retrying', attempt, nextDelayMs }`), bảo đảm những sự kiện này xuất phát từ cùng chu kỳ HTTP còn hiệu lực. Không gọi `stateSignal.set(...)` tùy tiện ở nhiều nơi chỉ để cập nhật một bản sao không đồng bộ.

Ở hệ thống nhiều màn hình, NgRx Effect có thể điều phối HTTP và phát các action `loadSucceeded`, `loadFailed`, `loadRetryScheduled`; reducer giữ trạng thái, selector dẫn xuất nhãn UI. Nguyên tắc về giới hạn và phân loại lỗi vẫn giống pipeline trên.

## 7. Hủy retry: người dùng đổi truy vấn hoặc component bị hủy

### 7.1. Timer chờ retry thuộc subscription

`retry({ count, delay: () => timer(ms) })` tạo một khoảng chờ nằm trong cây subscription. Khi downstream `unsubscribe()`, khoảng chờ đó được dọn và không tự khởi tạo request tiếp theo.

```ts
import { Subject, retry, switchMap, timer } from 'rxjs';

const keyword$ = new Subject<string>();

const subscription = keyword$.pipe(
  switchMap(term =>
    http.get('/api/search', {
      params: { q: term }
    }).pipe(
      retry({
        count: 2,
        delay: () => timer(1_000)
      })
    )
  )
).subscribe();

keyword$.next('angular');
// Giả sử GET angular đã lỗi và đang chờ 1 giây để retry.

keyword$.next('rxjs');
// switchMap hủy cả timer của angular, bắt đầu GET rxjs.

subscription.unsubscribe();
// Dừng theo dõi luôn cả chu kỳ mới nhất.
```

Đoạn này chỉ minh họa **quan hệ vòng đời**; cần bảo đảm HTTP Observable có xử lý lỗi ở ranh giới nghiệp vụ (ví dụ `catchError` trong inner) để một lỗi sau cùng không làm subscription ngoài chấm dứt ngoài ý muốn.

### 7.2. `takeUntilDestroyed` và `toSignal`

Trong Angular, `toSignal(observable$, { initialValue })` đăng ký luồng trong injection context thích hợp và dọn khi component bị destroy (nếu không bật quản lý thủ công). Nếu phải `subscribe` vì cần side effect, dùng `takeUntilDestroyed(inject(DestroyRef))` hoặc truyền `DestroyRef` một cách rõ ràng.

Không cần dùng cả `toSignal` lẫn một subscription thủ công chỉ để sao chép cùng trạng thái; điều đó có thể tạo **hai HTTP request khác nhau**, mỗi request lại tự retry theo số lượt riêng.

### 7.3. Phân biệt cancel với lỗi retryable

- Người dùng đổi route hoặc đóng dialog: kết quả cũ không còn giá trị, nên unsubscribe là hành vi bình thường.
- Mạng chập chờn: một HTTP request báo lỗi và có thể retry theo chính sách.
- Máy chủ trả 429: cần giảm tốc độ/đợi, không phải hủy mọi logic vô điều kiện.
- Máy chủ nhận lệnh ghi rồi client timeout: phải kiểm tra giao thức tránh ghi trùng, không coi việc gửi lại luôn an toàn.

**Đừng viết logic “mọi lỗi đều retry” rồi vô tình phục hồi một tác vụ mà người dùng đã từ bỏ.** Nếu subscription đã bị hủy, các lần thử lại của chính subscription đó phải dừng.

## 8. Kiểm thử retry không cần chờ thời gian thực

### 8.1. TestScheduler: kiểm tra giới hạn và khoảng chờ

`TestScheduler` giúp giả lập một nguồn lần đầu/lần thứ hai lỗi và lần thứ ba thành công. Khi dùng `timer(delay, scheduler)`, test không cần đợi timer thật.

```ts
import { defer, retry, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

describe('retry backoff', () => {
  it('thử lại hai lần và chờ theo thời gian ảo', () => {
    const scheduler = new TestScheduler((actual, expected) => {
      expect(actual).toEqual(expected);
    });

    let attempts = 0;

    scheduler.run(({ cold, expectObservable }) => {
      const request$ = defer(() => {
        attempts++;
        return attempts < 3
          ? cold('--#', undefined, Error('temporary'))
          : cold('--x|', { x: 'OK' });
      });

      const result$ = request$.pipe(
        retry({
          count: 2,
          delay: (_error, n) => timer(n * 3, scheduler)
        })
      );

      // Attempt 1 lỗi frame 2.
      // Chờ 3 frame: attempt 2 bắt đầu frame 5, lỗi frame 7.
      // Chờ 6 frame: attempt 3 bắt đầu frame 13, phát OK frame 15.
      expectObservable(result$).toBe('---------------x|', { x: 'OK' });
    });

    expect(attempts).toBe(3);
  });
});
```

Với test riêng, cũng cần xác nhận nguồn **luôn lỗi** chỉ được đăng ký tối đa `count + 1` lần và chuyển tiếp lỗi sau cùng. Nếu code production dùng jitter, thay nguồn ngẫu nhiên bằng hàm tạo thời gian có thể kiểm soát để test không phụ thuộc xác suất.

### 8.2. Angular `HttpTestingController`: lỗi 503, retry và thành công

Đây là ví dụ test pipeline HTTP độc lập để chứng minh **retry tạo request mới** sau đúng delay. Trong test project, có thể dùng chung `retryDelay` và `isRetryableHttpError` từ service chứa chính sách đã định nghĩa ở mục 3–4.

```ts
import { fakeAsync, TestBed, tick } from '@angular/core/testing';
import { HttpClient, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting
} from '@angular/common/http/testing';
import { retry } from 'rxjs';

describe('HTTP GET retry policy', () => {
  let http: HttpClient;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()]
    });
    http = TestBed.inject(HttpClient);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => httpMock.verify());

  it('thử lại 503 hai lần rồi trả kết quả', fakeAsync(() => {
    const results: Course[][] = [];

    http.get<Course[]>('/api/courses').pipe(
      retry({ count: 2, delay: retryDelay })
    ).subscribe(courses => results.push(courses));

    httpMock.expectOne('/api/courses').flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    // Chưa đủ 400 ms, không có request tiếp theo.
    tick(399);
    httpMock.expectNone('/api/courses');

    tick(1);
    httpMock.expectOne('/api/courses').flush('Unavailable', {
      status: 503,
      statusText: 'Service Unavailable'
    });

    tick(800);
    httpMock.expectOne('/api/courses').flush([
      { id: 'c1', title: 'Angular Reactive Programming' }
    ]);

    expect(results).toEqual([
      [{ id: 'c1', title: 'Angular Reactive Programming' }]
    ]);
  }));

  it('không retry 404', fakeAsync(() => {
    const errors: number[] = [];

    http.get<Course[]>('/api/courses').pipe(
      retry({ count: 2, delay: retryDelay })
    ).subscribe({
      error: (error: HttpErrorResponse) => errors.push(error.status)
    });

    httpMock.expectOne('/api/courses').flush('Not found', {
      status: 404,
      statusText: 'Not Found'
    });

    tick(2_000);
    httpMock.expectNone('/api/courses');
    expect(errors).toEqual([404]);
  }));
});
```

**Phạm vi mã test:** `Course`, `retryDelay` và `HttpErrorResponse` là các kiểu/hàm đã định nghĩa ở phần ví dụ và cần được import từ mã ứng dụng trong test thực tế. Thêm import `HttpErrorResponse` từ `@angular/common/http` khi đặt test thành một file độc lập. Đây là kiểm thử hành vi HTTP giả, không gửi mạng thật và không thay thế cho QA chính sách backend.

### 8.3. Kiểm thử dừng retry sau `unsubscribe`

```ts
it('không tạo request mới nếu đã hủy trong lúc chờ retry', fakeAsync(() => {
  const subscription = http.get<Course[]>('/api/courses').pipe(
    retry({ count: 2, delay: retryDelay })
  ).subscribe({ error: () => {} });

  httpMock.expectOne('/api/courses').flush('Unavailable', {
    status: 503,
    statusText: 'Service Unavailable'
  });

  subscription.unsubscribe();

  tick(2_000);
  httpMock.expectNone('/api/courses');
}));
```

Trong test này, `http` và `httpMock` được thiết lập như `describe` ở mục 8.2, cùng `fakeAsync`/`tick` và `retryDelay`. Test xác nhận **sau unsubscribe, timer retry không tạo HTTP request mới**. Tương tự, có thể test `switchMap` bằng một `Subject<string>`: phát từ khóa mới khi timer của từ khóa cũ đang chờ rồi khẳng định không có request cũ được tạo lại.

### 8.4. Ma trận kiểm thử cần có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| GET thành công ngay | Một request, `loaded`, không có retry |
| GET trả `[]` | `loaded([])`, không retry |
| GET lỗi `503` một lần rồi thành công | Một lần chờ, request mới, cuối cùng `loaded` |
| GET lỗi `503` cả ba attempt với `count: 2` | Đúng ba request tổng, cuối cùng `error` |
| GET trả `404` | Không chờ, không retry, `error` |
| GET trả `401` | Không lặp lại xác thực vô hạn; luồng xử lý xác thực riêng |
| GET trả `429` với `Retry-After` | Chờ theo tín hiệu server hoặc dừng retry nếu vượt ngân sách |
| Nhập từ khóa mới khi đang chờ retry | Hủy lịch retry cũ khi `switchMap` nhận giá trị mới |
| Component bị hủy | Dọn request và timer thuộc subscription |
| Có hai subscriber độc lập vào nguồn cold | Mỗi subscription có thể tạo chuỗi retry riêng; tránh gọi HTTP trùng không chủ đích |
| Luồng upstream đã phát dữ liệu rồi mới lỗi | Có thể phát lặp dữ liệu khi retry; không giả định exactly once |

Ở test component, cần kiểm tra thêm `loading → loaded`, `loading → error` và khả năng người dùng nhập tiếp sau lỗi. Nếu dùng NgRx Effect, kiểm tra những action phát ra và state qua reducer/selector.

## 9. Những anti-pattern cần tránh

### 9.1. Retry không giới hạn

`retry()` hoặc một vòng retry tự viết không có ngân sách có thể khiến UI treo và gây áp lực lên server. Dùng `count` hữu hạn, backoff và giới hạn tổng thời gian.

### 9.2. Retry mọi lỗi 4xx

`400`, `401`, `403`, `404` hoặc `422` thường không tự khỏi khi lặp lại request không thay đổi. Ngoại lệ phải dựa trên hợp đồng nghiệp vụ, không phải thói quen.

### 9.3. Retry ngay lập tức khi server trả 429

`429` có thể đi kèm `Retry-After`. Retry liên tục trước thời điểm được phép có thể làm rate limit nặng hơn. Tôn trọng hướng dẫn của server hoặc dừng thao tác.

### 9.4. Đặt `catchError` trước `retry`

Khi `catchError` đã thay lỗi bằng giá trị bình thường, `retry` sau đó không còn nhận lỗi để quyết định. Với HTTP, thường đặt `retry` trước, `catchError` sau.

### 9.5. Thử lại toàn bộ pipeline chứa side effect không idempotent

Nếu upstream `retry` gồm gửi analytics, thay đổi kho trạng thái hoặc tạo bản ghi, chúng có thể xảy ra nhiều lần. Giới hạn phạm vi retry vào phần thực sự được phép lặp, nhất là HTTP GET.

### 9.6. Đặt `retry` phía ngoài chuỗi sự kiện dài hạn

```ts
// Nguy hiểm về nghĩa: retry có thể đăng ký lại toàn bộ luồng tìm kiếm.
const questionable$ = keyword$.pipe(
  switchMap(term => http.get<Course[]>('/api/courses', {
    params: { q: term }
  })),
  retry(2)
);
```

Với mã này, một lỗi HTTP thoát ra ngoài có thể khiến **toàn bộ luồng `keyword$`** được đăng ký lại. Nếu đó là nguồn hot như `valueChanges`, hành vi không còn tương đương “thử lại request hiện tại với cùng từ khóa”; dễ bỏ lỡ sự kiện, lặp side effect và khó quản lý vòng đời. Thường nên đặt `retry` **bên trong `switchMap`**, ngay trên HTTP.

### 9.7. Coi hủy request như thất bại cần retry

Khi người dùng chuyển trang, hủy subscription là bình thường. Không tạo subscription thủ công ngoài `switchMap` chỉ để “cứ hủy là retry”, vì có thể làm sống lại công việc không còn hợp lệ.

### 9.8. Dùng `finalize` để set `loading = false` ở mọi attempt

Nếu `finalize` nằm upstream `retry`, nó có thể chạy sau mỗi attempt thất bại, trong khi timer còn chờ và thao tác tổng vẫn đang loading. Mô hình hóa `loading / loaded / error` ở phạm vi **toàn chu kỳ yêu cầu** sẽ chính xác hơn.

### 9.9. Ẩn lỗi bằng dữ liệu giả

`catchError(() => of([]))` có thể hợp lệ khi UI thực sự cho phép chế độ degraded/fallback, nhưng không nên âm thầm biến lỗi mạng thành “không có kết quả” nếu người dùng cần biết tác vụ thất bại.

### 9.10. Không kiểm thử số attempt và thời gian chờ

Một ứng dụng có thể “trông như hoạt động” nhưng gửi quá nhiều request. Hãy test **số attempt tối đa**, **lỗi không retryable**, **delay**, **unsubscribe** và **thao tác mới thay thế thao tác cũ** bằng đồng hồ ảo.

## 10. Bài tập thực hành

Một ứng dụng Angular có trang danh sách sách, sử dụng endpoint giả định `GET /api/books?category=<id>`. Người dùng đổi category qua `FormControl`; UI hiển thị trạng thái `loading / loaded / error` bằng Signal.

Chính sách cần thiết:

- Retry tối đa **3 lần sau lượt đầu** khi gặp `408`, `429`, `502`, `503`, `504` và `status = 0`.
- Backoff cơ sở **500 ms**, nhân đôi mỗi lượt và giới hạn **4.000 ms**: 500 ms, 1.000 ms, 2.000 ms cho ba lượt retry trong ví dụ.
- Không retry `400`, `401`, `403`, `404`, `409`, `422`.
- Với `429` có `Retry-After`, tôn trọng thời gian server chỉ định. Nếu vượt ngân sách chờ của ứng dụng, hiển thị trạng thái phù hợp thay vì retry sớm hơn.
- Khi category mới được phát, ngừng quan tâm kết quả và lịch retry của category cũ.
- Nếu backend trả `[]` thành công, đó là danh sách rỗng hợp lệ, **không phải lỗi**.

**Yêu cầu:**

1. Vẽ sơ đồ `category.valueChanges → distinctUntilChanged → switchMap → http.get → retry → LoadState → toSignal`.
2. Viết `isRetryableHttpError` và `retry({ count: 3, delay })` với công thức tính thời gian; chỉ rõ `retryCount` bắt đầu ở 1.
3. Đặt `catchError` sao cho sau một category bị lỗi, category khác vẫn tải được.
4. Viết test HTTP trả `503` hai lần rồi trả dữ liệu, kiểm tra tổng ba request và hai delay; thêm test `404` không retry.
5. Viết test category đổi trong lúc một timer retry đang chờ: request cũ không được tạo lại.
6. Giải thích vì sao không được bê chính sách GET này sang `POST /api/payments` nếu backend chưa có idempotency key.
7. Nêu vị trí phù hợp của trạng thái trong Signals/NgRx nếu trang cần chia sẻ dữ liệu giữa nhiều màn hình.

**Gợi ý tự đối chiếu:** Với `count: 3` có tối đa bốn attempt, không phải ba. `retry` đặt trên HTTP bên trong `switchMap`; `catchError` bên trong từng request; trạng thái UI là union `loading / loaded / error`. `switchMap` hủy lịch retry của request cũ khi category mới có hiệu lực. `Retry-After` và ngân sách chờ được xem xét trước khi lập lịch. `finalize` downstream `retry` theo vòng đời toàn request, còn upstream `retry` theo từng attempt.

## Ghi nhớ

- **Retry đúng** cần đủ ba phần: *giới hạn số lượt*, *độ trễ phù hợp* và *phân loại lỗi có thể thử lại*.
- **`retry({ count: N })` cho tối đa N lần thử lại sau lượt đầu**, không phải N attempt tổng. Không retry vô hạn nếu không có chủ đích.
- **Exponential backoff và jitter** giảm nguy cơ gửi dồn vào server; với `429/503` cần cân nhắc `Retry-After` và ngân sách chờ.
- **Không retry lỗi không thể tự phục hồi hoặc tác vụ ghi thiếu idempotency.** Hủy subscription không đồng nghĩa máy chủ rollback.
- **Đặt `retry` trên HTTP bên trong `switchMap`, rồi `catchError` trong inner** khi cần giữ luồng tương tác sống sau lỗi. `toSignal`/`takeUntilDestroyed` quản lý vòng đời Angular; NgRx Effects quản lý tác dụng phụ ở phạm vi store.
- **Kiểm thử thời gian và số lần đăng ký lại**, không chỉ giá trị thành công cuối; xác nhận cả lỗi không retryable, hủy timer và yêu cầu lỗi thời.
