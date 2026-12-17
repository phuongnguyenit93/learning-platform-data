# Tránh retry thao tác ghi có thể tạo tác dụng phụ trùng lặp

> **Chương:** Lỗi và hoàn tất  
> **Module:** ANGULAR_REACTIVE_PROGRAMMING — Tổ chức trạng thái và luồng sự kiện trong Angular với Signals, RxJS và NgRx. Kết hợp dữ liệu đồng bộ và bất đồng bộ, kiểm soát đăng ký, hủy yêu cầu cũ và kiểm thử các chuyển đổi trạng thái.

Trong ứng dụng Angular, khi một request HTTP báo lỗi, nhiều lập trình viên có phản xạ thêm `retry(2)` để “tăng độ ổn định”. Với thao tác **đọc**, thử lại có thể là một lựa chọn hợp lý. Nhưng với thao tác **ghi** — tạo đơn hàng, thanh toán, chuyển tiền, gửi email, đặt chỗ, phát hành hóa đơn hoặc tăng số lượng — **gửi lại cùng một request có thể tạo side effect lần thứ hai**.

Tình huống nguy hiểm nhất là: **server đã thực hiện ghi thành công nhưng phản hồi về client bị mất**. Client thấy timeout hoặc lỗi kết nối và **không thể suy ra** server chưa ghi. Nếu client tự động `retry`, một hành động người dùng có thể tạo **hai giao dịch**.

Bài học này phân tích ranh giới giữa **thử lại việc quan sát kết quả** và **thực thi lại thao tác ghi**, cách RxJS `retry` thực sự vận hành, thiết kế khóa idempotency và vị trí quản lý lỗi phù hợp trong Angular, Signals và NgRx.

Sau bài học, người học có thể:

1. Giải thích vì sao `retry` là **đăng ký lại nguồn Observable**, không phải “xin lại cùng một phản hồi”.
2. Phân biệt thao tác đọc, ghi idempotent, ghi không idempotent, cũng như trường hợp kết quả server **chưa xác định**.
3. Quyết định khi nào **không được retry tự động**, khi nào có thể retry dưới **hợp đồng idempotency được server thực thi**.
4. Thiết kế khóa idempotency ổn định trong một logical operation; tránh tái sử dụng sai hoặc sinh khóa mới mỗi lần retry.
5. Bố trí `retry`, `catchError`, `finalize` và các higher-order operator trong Angular/NgRx, quản lý trạng thái `pending/unknown/success/error`.
6. Kiểm thử số lần gửi HTTP, sự ổn định của khóa, trạng thái bất định và việc không tạo side effect trùng lặp.

## 1. Vấn đề: một sự kiện người dùng, nhiều lần thực hiện ghi

Giả sử người dùng bấm **Tạo đơn hàng** đúng một lần. Client gửi `POST /api/orders` và nhận được HTTP 201 nếu tạo thành công. Luồng sự kiện có thể xảy ra như sau:

| Thời điểm | Client | Server |
| --- | --- | --- |
| T0 | Gửi POST với giỏ hàng | Nhận request |
| T1 | Đang chờ phản hồi | Tạo đơn hàng `#501`, commit transaction |
| T2 | Mất kết nối trước khi nhận HTTP 201 | Đơn `#501` **đã tồn tại** |
| T3 | RxJS thấy lỗi mạng hoặc timeout | Server không biết client đã mất phản hồi |
| T4 | `retry(1)` gửi POST lần hai | Có thể tạo đơn `#502` |
| T5 | Client nhận HTTP 201 của lần hai | Có **hai** đơn từ **một** thao tác |

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Angular / RxJS
    participant S as API Server
    U->>C: Nhấn "Tạo đơn" 1 lần
    C->>S: POST /orders lần 1
    S->>S: Commit đơn #501
    S--xC: HTTP 201 bị mất
    Note over C: Không biết server đã commit
    C->>S: POST /orders lần 2 do retry
    S->>S: Commit đơn #502 nếu không chống trùng
    S-->>C: HTTP 201 cho #502
    Note over S: Hai side effect từ một thao tác
~~~

**Điểm quan trọng:** lỗi client **không đồng nghĩa** với việc ghi chưa diễn ra. Một HTTP 500 cũng không tuyệt đối chứng minh thao tác chưa commit: server có thể đã commit rồi gặp lỗi khi tạo phản hồi hoặc gọi dịch vụ tiếp theo.

Chính sách xử lý đúng phải phân biệt:

- **Chắc chắn thất bại trước khi thực thi:** server xác nhận điều kiện chưa hợp lệ và không tạo side effect, chẳng hạn lỗi validation có hợp đồng rõ ràng.
- **Chắc chắn thành công:** nhận kết quả xác nhận hợp lệ, có mã nghiệp vụ và trạng thái ghi được.
- **Chưa biết kết quả:** timeout, mất kết nối, hủy request sau khi đã gửi, lỗi gateway hoặc phản hồi không rõ ngữ nghĩa. Khi này **không được tự suy ra “thất bại”**.

Đối với lệnh quan trọng, trạng thái **unknown/pending verification** cần tồn tại trong thiết kế UI. Người dùng có thể phải tra cứu trạng thái theo mã thao tác trước khi thử tạo lệnh mới.

## 2. `retry` trong RxJS thực sự làm gì?

`retry` đăng ký lại **Observable nguồn** khi nguồn báo `error` và chưa vượt quá số lần thử lại cấu hình. Với Observable cold của Angular `HttpClient`, **mỗi lần subscription mới thường tương ứng một HTTP request mới**.

~~~ts
import { defer, retry, throwError } from 'rxjs';

let attempts = 0;
const operation$ = defer(() => {
  attempts += 1;
  console.log('Lần thực hiện:', attempts);
  return attempts < 3
    ? throwError(() => new Error('Lỗi tạm thời'))
    : defer(() => Promise.resolve('Đã xong'));
});

operation$.pipe(retry(2)).subscribe({
  next: value => console.log('Kết quả:', value),
  error: error => console.error(error)
});

// Lần thực hiện: 1
// Lần thực hiện: 2
// Lần thực hiện: 3
// Kết quả: Đã xong
~~~

Ở đây `retry(2)` có nghĩa **tối đa hai lần thử lại** sau lần đầu, tổng cộng **tối đa ba lần thực thi nguồn**. Với `retry({ count: 2, delay: ... })`, `count` cũng là số lần retry thêm, **không phải tổng số lần request**.

### 2.1. Hợp đồng thông báo `next/error/complete`

| Trường hợp | Cách `retry` phản ứng |
| --- | --- |
| Nguồn phát giá trị rồi `complete` thành công | Không retry |
| Nguồn `error` và còn lượt retry | Đăng ký lại nguồn sau độ trễ cấu hình (nếu có) |
| Nguồn `error` và hết lượt retry | Chuyển `error` xuống downstream |
| Nguồn chưa phát, chưa complete, chưa error | Không tự retry nếu không có timeout hoặc nguồn tự báo lỗi |
| Downstream unsubscribe | Dừng việc theo dõi; hủy tác vụ retry đang được lên lịch và subscription hiện tại khi có thể |

Một Observable có thể phát **một hoặc nhiều `next` trước khi `error`**. Nếu retry, các `next` trước lỗi **không bị thu hồi**; nguồn mới có thể phát trùng những giá trị đó. Với HTTP đọc một phản hồi, thường mỗi subscription chỉ phát một response rồi complete; với luồng có side effect trong `tap`, điều này đặc biệt dễ tạo duplicate.

### 2.2. Hai đoạn code ngắn nhưng khác hậu quả

~~~ts
import { retry } from 'rxjs';

// Có thể chấp nhận nếu GET là đọc an toàn theo hợp đồng API.
const list$ = http.get<Product[]>('/api/products').pipe(
  retry({ count: 2 })
);

// Nguy hiểm nếu POST tạo một đơn mới mỗi khi server nhận request.
const create$ = http.post<Order>('/api/orders', command).pipe(
  retry({ count: 2 })
);
~~~

Về cơ học RxJS, hai đoạn đều đúng cú pháp. Nhưng `retry` **không hiểu HTTP method, nghiệp vụ hay side effect của server**. Nó không thể biết POST lần đầu đã được xử lý chưa và cũng không thể tự loại bỏ giao dịch trùng lặp.

### 2.3. Thêm delay không tự biến retry thành an toàn

~~~ts
import { retry, timer } from 'rxjs';

const operation$ = api.createOrder(command).pipe(
  retry({
    count: 2,
    delay: (_error, retryCount) => timer(retryCount * 500)
  })
);
~~~

Độ trễ ở đây là khoảng 500 ms trước lần retry thứ nhất và 1000 ms trước lần retry thứ hai. Backoff giúp giảm tải và tránh retry dồn dập, nhưng **không ngăn tạo hai đơn**. Nếu thao tác ghi không có cơ chế chống trùng, điều quan trọng là **không retry tự động**, chứ không phải chọn độ trễ dài hơn.

## 3. Idempotency là hợp đồng nghiệp vụ, không phải một operator

Một thao tác được gọi là **idempotent** khi thực hiện lại cùng thao tác (với cùng điều kiện/định danh) không tạo thêm sự thay đổi nghiệp vụ so với một lần thực hiện. Khái niệm này phụ thuộc **hợp đồng API và cách server thực thi**, không được suy ra chỉ từ tên phương thức TypeScript.

| Thao tác ví dụ | Rủi ro khi gửi lặp | Nhận xét |
| --- | --- | --- |
| `GET /products/12` | Thường không tạo dữ liệu mới | Theo quy ước HTTP là đọc an toàn; cần kiểm tra API thực tế |
| `PUT /users/12/profile` thay bằng **cùng một nội dung** | Có thể cho cùng trạng thái cuối | PUT được định nghĩa là idempotent theo ngữ nghĩa HTTP, nhưng audit/email/version side effect triển khai riêng vẫn phải xét |
| `DELETE /products/12` | Tài nguyên có thể đã bị xóa | Kết quả lần hai có thể khác status, nhưng trạng thái mục tiêu vẫn là “đã xóa” nếu server tuân thủ hợp đồng |
| `POST /orders` tạo đơn mới | Có thể tạo nhiều đơn | Không mặc định idempotent |
| `POST /payments` tạo lần thanh toán | Có thể thu tiền nhiều lần | Cần cơ chế idempotency nghiêm ngặt |
| `PATCH /inventory/12` tăng thêm 1 | Có thể tăng nhiều lần | Không idempotent với ý nghĩa “cộng thêm” |
| `POST /notifications/send` | Có thể gửi nhiều email/tin nhắn | Thường không thể hoàn tác side effect đã phát |

**Cần phân biệt “trạng thái cuối giống nhau” với “toàn bộ side effect không trùng”.** Gửi lại một request PUT có thể vẫn làm tăng số bản ghi audit hoặc gửi hai email nếu server triển khai không đúng. Với hệ thống có nhiều dịch vụ, idempotency của endpoint ghi cần được bảo vệ đến mức các side effect liên quan.

### 3.1. Vì sao chỉ tắt nút không đủ?

Vô hiệu hóa nút **Gửi** hoặc dùng `exhaustMap` có thể chống hai click gửi **đồng thời ở một component**. Nhưng vẫn còn các nguồn gửi lặp:

- Người dùng tải lại trang sau timeout.
- Một interceptor hoặc effect có chính sách retry chung.
- Reverse proxy/gateway/client khác gửi lại request.
- Một component khác thực hiện cùng lệnh.
- Ứng dụng đang chạy trên hai thiết bị hoặc có nhiều tab.

Do đó **kiểm soát đồng thời ở client** và **idempotency phía server** có vai trò bổ sung nhau, không thay thế nhau.

### 3.2. Quy tắc quyết định trước khi thêm retry

1. **Có side effect không?** Phân loại đọc/ghi; xác định thao tác có thể lặp lại hay không.
2. **Biết chắc kết quả lần đầu không?** Nếu mất phản hồi, kết quả phải được xem là chưa xác định trừ khi có hợp đồng xác minh.
3. **Có server-side idempotency không?** Có khóa và bảo đảm cùng khóa không thực thi nghiệp vụ lần thứ hai?
4. **Thao tác có thể hết thời gian/tắc nghẽn không?** Nếu được phép retry, đặt giới hạn lần thử, backoff, timeout hợp lý.
5. **Có cách tra cứu trạng thái không?** Với giao dịch quan trọng, theo dõi bằng operation ID và cho phép hòa giải trạng thái.
6. **Khi hết retry, UI phải nói gì?** “Không xác nhận được kết quả, đang kiểm tra” có thể đúng hơn “Tạo đơn thất bại”.

Không có idempotency hoặc bảo đảm retry-safe từ API thì lựa chọn an toàn mặc định là **không tự động retry thao tác ghi**.

## 4. Khóa idempotency: một lệnh nghiệp vụ, một định danh ổn định

Giải pháp phổ biến khi cần chịu được việc gửi lại request là **idempotency key**. Client tạo một khóa cho **một logical operation** (một ý định tạo đơn hoặc một lần xác nhận thanh toán) rồi gửi khóa đó cùng các request thử lại của chính thao tác ấy. Server nhận diện những lần lặp cùng khóa và **không thực hiện side effect lần nữa**.

Ví dụ một endpoint hỗ trợ header `Idempotency-Key`:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: 5b1ef0dc-2cd9-4245-9317-bd65df47aa72

{"cartId":"cart-72","delivery":"standard"}
~~~

Đây là **hợp đồng ví dụ**; header, cách tạo khóa, phạm vi khóa, thời hạn lưu và hành vi replay phải được thống nhất với server. Việc client tự thêm header **không khiến một API vốn không hỗ trợ idempotency trở nên an toàn**.

### 4.1. Các yêu cầu tối thiểu của hợp đồng

| Điều kiện | Ý nghĩa |
| --- | --- |
| Khóa gắn với một logical operation | Cùng thao tác thử lại phải gửi **cùng khóa** |
| Khóa mới cho thao tác mới | Hai lần đặt hàng có chủ đích khác nhau **không** dùng chung khóa |
| Server kiểm tra cả khóa và payload | Cùng khóa nhưng payload khác cần bị từ chối theo hợp đồng, không âm thầm nhận |
| Phạm vi khóa rõ ràng | Có thể bao gồm tenant, user, endpoint và loại operation để tránh va chạm |
| Kiểm tra và ghi nhận **nguyên tử** | Hai request đồng thời cùng khóa không được cùng tạo side effect |
| Lưu trạng thái và kết quả nhất quán | Request lặp có thể nhận kết quả đã ghi hoặc trạng thái “đang xử lý” |
| Chính sách hết hạn | Khóa được giữ đủ lâu để bao phủ khoảng thời gian có thể retry; hết hạn thì cần cơ chế đối soát |
| Side effect phụ có bảo vệ | Email, outbox, event hoặc thanh toán bên thứ ba cũng phải có chiến lược chống trùng phù hợp |

### 4.2. Vòng đời một khóa

~~~mermaid
flowchart TD
    A["Người dùng xác nhận tạo đơn"] --> B["Tạo operationId/key K"]
    B --> C["Gửi POST payload P + khóa K"]
    C --> D{"Server đã thấy khóa K?"}
    D -->|Chưa| E["Tạo dấu vết xử lý nguyên tử"]
    E --> F["Commit nghiệp vụ một lần"]
    F --> G["Ghi kết quả cho K"]
    G --> H["Trả kết quả"]
    D -->|Đã xử lý xong| I{"Payload có khớp?"}
    I -->|Có| J["Trả lại kết quả của K"]
    I -->|Không| K["Từ chối xung đột"]
    D -->|Đang xử lý| L["Chờ hoặc báo trạng thái pending"]
    J --> H
~~~

Đây là **mô hình hợp đồng**, không phải triển khai server có thể copy chạy ngay. Một hệ thống thực cần ràng buộc duy nhất trong cơ sở dữ liệu, transaction/locking thích hợp, kiểm tra quyền, chiến lược ghi nhận lỗi và xử lý sự cố giữa lúc commit nghiệp vụ với ghi kết quả idempotency.

Ví dụ: server đã tạo đơn nhưng chết trước khi ghi trạng thái idempotency thì request tiếp theo có thể tạo đơn lần hai. Vì vậy phải có **liên kết transaction hoặc cơ chế khôi phục đáng tin cậy** giữa bản ghi nghiệp vụ và bản ghi idempotency. Chỉ dùng một cache Map trong bộ nhớ của một instance server sẽ không đủ cho nhiều replica hoặc sau restart.

### 4.3. Khóa ổn định quan trọng hơn số lần retry

Ví dụ **sai**: tạo khóa mỗi lần Observable nguồn được đăng ký lại.

~~~ts
import { defer, retry } from 'rxjs';

const wrong$ = defer(() =>
  http.post<Order>('/api/orders', command, {
    headers: {
      // Đổi khóa mỗi lần retry: server tưởng là lệnh mới!
      'Idempotency-Key': crypto.randomUUID()
    }
  })
).pipe(retry({ count: 2 }));
~~~

Khi `retry` resubscribe vào `defer`, `crypto.randomUUID()` chạy lại. Request thứ hai dùng khóa mới nên **không còn là thử lại cùng một thao tác** trong mắt server.

Ví dụ đúng với **khóa được tạo một lần trước toàn bộ lần thử**:

~~~ts
import { retry } from 'rxjs';

// Chỉ khi backend có hợp đồng idempotency như đã phân tích.
const operationId = crypto.randomUUID();

const safeUnderContract$ = http.post<Order>(
  '/api/orders',
  command,
  { headers: { 'Idempotency-Key': operationId } }
).pipe(
  retry({ count: 2 })
);
~~~

`http.post(...)` tạo Observable cold, mỗi lần retry có thể gửi lại request nhưng **header không đổi**. Dù vậy, đây chỉ là retry-safe **nếu server thực thi idempotency chính xác**; không đủ để kết luận an toàn nếu chỉ nhìn code client.

### 4.4. Tạo khóa ở đâu trong luồng click?

Trong ứng dụng có nhiều sự kiện, mỗi click **hợp lệ được chấp nhận** phải có một khóa mới, nhưng mọi lần thử lại của click đó phải dùng cùng khóa:

~~~ts
import { exhaustMap, retry } from 'rxjs';

const createOrders$ = confirmClicks$.pipe(
  exhaustMap(command => {
    // Một khóa mới cho một lệnh được exhaustMap chấp nhận.
    const key = crypto.randomUUID();

    return http.post<Order>(
      '/api/orders',
      command,
      { headers: { 'Idempotency-Key': key } }
    ).pipe(
      // Chỉ cho phép nếu API có idempotency server-side.
      retry({ count: 2 })
    );
  })
);
~~~

`exhaustMap` chặn các click mới trong khi inner còn hoạt động; `retry` nằm **trong inner**, giữ đúng khóa của một logical operation. Khi inner hoàn tất, lần click hợp lệ tiếp theo tạo khóa khác. Đây là cách kết hợp hai lớp bảo vệ: **chính sách click ở client** và **chống thực thi lặp ở server**.

Nếu lệnh cần được khôi phục sau khi ứng dụng restart hoặc người dùng mất kết nối giữa chừng, hệ thống cần lưu **định danh thao tác đang chờ** theo chính sách bảo mật/phục hồi thích hợp. Không tạo operation ID mới rồi gửi lại cùng một lệnh chưa biết kết quả khi chưa đối soát được trạng thái cũ.

## 5. Không có idempotency: xử lý kết quả chưa rõ thay vì retry mù

Một lỗi network của thao tác ghi nên được nhìn như **không xác định kết quả** nếu không có bằng chứng chắc chắn server chưa thực hiện. Khi đó:

1. **Ngừng retry tự động.**
2. Giữ lại mã thao tác hoặc khóa nghiệp vụ liên quan nếu có.
3. Thử **tra cứu trạng thái bằng một thao tác đọc an toàn**, ví dụ `GET /api/operations/{id}` nếu API hỗ trợ.
4. Nếu server chưa thể xác nhận, hiển thị trạng thái `unknown` / “Đang xác minh”, không báo “Thất bại, hãy tạo mới” một cách tuyệt đối.
5. Chỉ cho phép gửi lại hoặc tạo lệnh mới khi có quy tắc đối soát rõ ràng.

### 5.1. Mô hình state tránh lời khẳng định sai

~~~ts
type SubmitState<T> =
  | { status: 'idle' }
  | { status: 'submitting'; operationId: string }
  | { status: 'success'; operationId: string; data: T }
  | { status: 'rejected'; operationId: string; reason: string }
  | { status: 'unknown'; operationId: string; message: string };
~~~

Sự phân biệt có chủ ý:

- `rejected`: đã có kết quả **khẳng định** thao tác không được chấp nhận hoặc không commit, theo hợp đồng API. Ví dụ một validation response có cam kết không tạo dữ liệu.
- `unknown`: lỗi transport, timeout, kết nối ngắt hoặc lỗi khác **không đủ chứng cứ về kết quả server**.
- `success`: đã có xác nhận kết quả nghiệp vụ và định danh có thể đối chiếu.

Không dùng `catchError(() => of({ status: 'rejected' }))` cho **mọi** lỗi rồi hiển thị nút “Gửi lại” như thể server chắc chắn chưa tạo bản ghi.

### 5.2. Timeout không phải bằng chứng không có side effect

~~~ts
import { timeout } from 'rxjs';

const submit$ = api.submitPayment(command).pipe(
  timeout({ first: 8000 })
);
~~~

`timeout` báo lỗi nếu không có phản hồi đúng hạn và có thể unsubscribe nguồn HTTP. Nhưng một thanh toán có thể đã được xử lý trước khi timeout bắn ra. Nếu thêm `retry(2)` vào cuối pipeline, request có thể được thực hiện lại nhiều lần.

**Giới hạn thời gian chờ** là cần thiết để UI không treo vô hạn, nhưng hậu quả đúng phải là **xác minh trạng thái hoặc retry với cùng idempotency key đã được server hỗ trợ**, không tự động gửi một thao tác ghi mới.

### 5.3. Tình huống khác nhau, quyết định khác nhau

| Tín hiệu nhận được | Ta thật sự biết gì? | Cách xử lý thận trọng |
| --- | --- | --- |
| HTTP 201/200 có mã giao dịch hợp lệ | Server xác nhận thành công theo hợp đồng | Hiển thị thành công, lưu mã đối chiếu |
| HTTP 400 do validation và server cam kết không ghi | Request bị từ chối trước side effect | Hiển thị lỗi nhập liệu, cho sửa rồi gửi thao tác mới |
| HTTP 409 duplicate theo khóa idempotency | Khóa đã có thao tác liên quan | Đọc/cập nhật trạng thái theo hợp đồng server; không tạo khóa mới vội |
| HTTP 429/503 | Bị giới hạn/tạm thời không sẵn sàng | Không tự kết luận an toàn retry POST; cần hợp đồng idempotency |
| HTTP 500 | Server gặp lỗi | Có thể đã commit; kiểm tra hợp đồng và đối soát |
| Lỗi kết nối, timeout hoặc status 0 | Client không nhận được kết quả đầy đủ | Xem là **unknown** cho đến khi xác minh |
| Người dùng chuyển trang và unsubscribe | Client ngừng quan sát | Không chứng minh server đã hủy tác vụ |

Tùy backend, cùng một HTTP status có thể mang thông tin nghiệp vụ khác nhau. Bảng trên là **nguyên tắc phân tích**, không phải phép ánh xạ máy móc từ mọi status sang một kết luận. Ưu tiên hợp đồng API và mã lỗi nghiệp vụ có thể kiểm chứng.

## 6. Thiết kế retry có giới hạn khi API thực sự hỗ trợ idempotency

Khi server đã bảo đảm xử lý lặp theo khóa ổn định, client **có thể** retry một số lỗi tạm thời để tăng khả năng nhận được phản hồi. Khi ấy cần chính sách gồm: **điều kiện được retry, số lần tối đa, khoảng chờ, thời gian mỗi lần thử, khả năng hủy và trạng thái khi hết lượt**.

### 6.1. Hàm retry theo lỗi và backoff

~~~ts
import { HttpErrorResponse } from '@angular/common/http';
import {
  MonoTypeOperatorFunction, TimeoutError,
  retry, throwError, timer
} from 'rxjs';

function transientResponse(error: unknown): boolean {
  if (error instanceof TimeoutError) return true;
  if (!(error instanceof HttpErrorResponse)) return false;

  // Chỉ là tập trạng thái được cân nhắc theo hợp đồng API cụ thể.
  return [0, 429, 502, 503, 504].includes(error.status);
}

function idempotentWriteRetry<T>(): MonoTypeOperatorFunction<T> {
  return retry({
    count: 2, // Tối đa 3 lần thực hiện: lần đầu + 2 lần thử lại.
    delay: (error, retryCount) => {
      if (!transientResponse(error)) {
        // Dừng retry và chuyển lỗi tới downstream.
        return throwError(() => error);
      }

      // Backoff: 400 ms, rồi 800 ms.
      return timer(400 * 2 ** (retryCount - 1));
    }
  });
}
~~~

**Không áp dụng hàm này cho mọi POST.** Tên `idempotentWriteRetry` nhắc rằng chỉ gọi nó trên endpoint có **hợp đồng server-side idempotency**. Một `HTTP 503` hoặc `status 0` **không tự chứng minh** thao tác chưa thực hiện; chúng được phép retry ở đây vì giả định server chống trùng đáng tin cậy.

Trong hệ thống chịu tải lớn, cân nhắc **jitter** để các client không đồng loạt thử lại đúng một thời điểm, và tôn trọng hướng dẫn `Retry-After` nếu backend cung cấp và hợp đồng cho phép. Không tăng số lần retry vô hạn hoặc đặt delay cố định quá ngắn. Với tác vụ cần xác nhận lâu, chuyển sang mô hình tra cứu trạng thái operation có thể phù hợp hơn việc giữ HTTP retry kéo dài.

### 6.2. Đặt `timeout` và `retry` đúng phạm vi

~~~ts
import { timeout } from 'rxjs';

const request$ = api.submitWithKey(command, key).pipe(
  // Mỗi subscription/attempt được giới hạn thời gian phản hồi.
  timeout({ first: 5000 }),
  idempotentWriteRetry()
);
~~~

`timeout` nằm **bên trong nguồn được `retry` đăng ký lại**, nên mỗi lần thử có giới hạn 5 giây riêng. Nếu đặt `timeout` **sau** `retry`, timeout có thể áp dụng cho dòng thông báo đầu ra ở phạm vi khác và kết thúc cả quá trình trước khi đủ lượt retry, tùy cấu hình.

Đây không phải giấy phép thử lại mọi timeout: giới hạn 5 giây không cho biết request lần trước đã được commit hay chưa. Hợp đồng idempotency và operation ID là điều kiện tiên quyết.

### 6.3. Thứ tự `retry`, `catchError` và `finalize`

~~~ts
import { catchError, finalize, of } from 'rxjs';

const result$ = api.submitWithKey(command, key).pipe(
  idempotentWriteRetry(),
  catchError(error => of({
    status: 'unknown' as const,
    error
  })),
  finalize(() => console.log('Đã kết thúc subscription'))
);
~~~

- `retry` được phép nhận `error` từ HTTP và quyết định có thử lại không.
- `catchError` **sau retry** xử lý lỗi cuối cùng hoặc lỗi không được retry.
- `finalize` **sau retry** chạy khi cả subscription kết thúc hoặc bị hủy, không tự chạy một lần cho mỗi attempt.

Ngược lại, đặt `catchError(() => of(fallback))` trước `retry` sẽ chuyển lỗi thành một luồng thành công rồi complete; lúc đó `retry` không còn nhìn thấy lỗi để kích hoạt. Đặt `finalize` trong Observable phía **trước** `retry` có thể làm cleanup chạy theo **mỗi lần đăng ký/attempt**. Vị trí operator là một phần của hợp đồng hành vi.

### 6.4. `tap` và side effect có thể bị lặp cùng retry

~~~ts
import { tap, retry } from 'rxjs';

const misleading$ = api.submitWithKey(command, key).pipe(
  tap(() => analytics.track('payment_confirmed')),
  retry({ count: 2 })
);
~~~

Với HTTP phát một response rồi complete, callback `tap(next)` chỉ chạy nếu có phản hồi `next`, nhưng có thể chạy nhiều lần nếu nguồn phát trước khi lỗi hoặc khi toàn bộ pipeline có nhiều subscriber. Đặc biệt tránh đặt các tác vụ **ghi nghiệp vụ thứ hai** (gửi email, tạo hóa đơn, gọi API ghi khác) trong `tap`: những side effect này không tự có idempotency cùng với POST ban đầu.

Thay vào đó, ghi nhận kết quả bằng một luồng state/action rõ ràng và cho server hoặc quy trình nghiệp vụ có quyền sở hữu thực hiện chính xác những side effect bắt buộc. Nếu analytics được chấp nhận theo kiểu “at least once”, hãy ghi rõ đặc tính ấy thay vì giả định mỗi sự kiện chỉ phát một lần.

### 6.5. Retry trong inner, không retry lại toàn bộ chuỗi event

~~~ts
import { concatMap } from 'rxjs';

// saveCommands$: Observable<SaveCommand>
const outcomes$ = saveCommands$.pipe(
  concatMap(command => {
    const key = crypto.randomUUID();

    return api.saveWithKey(command, key).pipe(
      idempotentWriteRetry()
    );
  })
);
~~~

Trong pipeline này, retry chỉ đăng ký lại **tác vụ lưu của một command** với một khóa đã chọn. Không có ý định đăng ký lại toàn bộ `saveCommands$` hoặc phát lại hàng loạt command trước đó.

Một mẫu dễ gây hiểu nhầm là đặt `retry` ở ngoài higher-order pipeline:

~~~ts
// Không dùng mẫu này làm chính sách retry cho thao tác ghi theo từng command.
const unsafeScope$ = saveCommands$.pipe(
  concatMap(command => api.saveWithoutIdempotency(command)),
  retry({ count: 2 })
);
~~~

Khi xảy ra lỗi, `retry` resubscribe **cả nguồn sự kiện ngoài**. Với nguồn có khả năng phát lại như `of(commands)` hoặc một nguồn replay, các command trước đó có thể được đưa qua pipeline một lần nữa. Với `Subject` nóng thì những sự kiện cũ thường không được phát lại, nhưng lỗi có thể khiến việc đăng ký lại nguồn sự kiện trở nên khó kiểm soát. Quy tắc ổn định là **xác định một logical operation rồi áp dụng chính sách retry trong phạm vi chính operation đó**.

## 7. Angular: state rõ ràng, không tự gửi lệnh mới sau kết quả bất định

Ví dụ sau minh họa một thao tác xác nhận đơn hàng có **hợp đồng idempotency server-side**. Thành phần cần hiển thị tiến trình, mã thao tác và phân biệt một lỗi validation chắc chắn với lỗi transport chưa rõ kết quả.

Để tập trung vào nguyên tắc, endpoint mẫu giả định:

- `POST /api/orders` nhận header `Idempotency-Key` và bảo đảm chống trùng khi cùng khóa/payload được gửi lại.
- HTTP 400 theo mã lỗi nghiệp vụ của API này đồng nghĩa request **chưa ghi** và được phép hiển thị là `rejected`. Với API khác, không được tự suy ra điều đó.
- Nếu client mất phản hồi sau các lượt retry, kết quả là `unknown`; phải đối soát theo operation ID thay vì tạo lệnh mới.

### 7.1. Model và service API

~~~ts
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

interface CreateOrderCommand {
  cartId: string;
  shippingMethod: 'standard' | 'express';
}

interface CreatedOrder {
  id: string;
  status: 'created';
}

type CreateState =
  | { status: 'idle' }
  | { status: 'submitting'; operationId: string }
  | { status: 'success'; operationId: string; order: CreatedOrder }
  | { status: 'rejected'; reason: string }
  | { status: 'unknown'; operationId: string; message: string };

@Injectable({ providedIn: 'root' })
export class OrdersApi {
  private readonly http = inject(HttpClient);

  create(command: CreateOrderCommand, key: string): Observable<CreatedOrder> {
    return this.http.post<CreatedOrder>('/api/orders', command, {
      headers: { 'Idempotency-Key': key }
    });
  }
}

function toCreateFailure(
  error: unknown,
  operationId: string
): CreateState {
  // Chỉ vì hợp đồng của endpoint mẫu cam kết validation này không commit.
  if (error instanceof HttpErrorResponse && error.status === 400) {
    return {
      status: 'rejected',
      reason: 'Dữ liệu đơn hàng không hợp lệ.'
    };
  }

  return {
    status: 'unknown',
    operationId,
    message: 'Chưa xác minh được đơn hàng. Không gửi lệnh mới.'
  };
}
~~~

### 7.2. Component điều phối đúng một logical operation

~~~ts
import {
  ChangeDetectionStrategy, Component, computed, inject
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  catchError, exhaustMap, map, of,
  startWith, Subject, timeout
} from 'rxjs';

@Component({
  selector: 'app-create-order',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button type="button"
            [disabled]="!canSubmit()"
            (click)="submit()">
      Tạo đơn hàng
    </button>

    @let view = state();
    @switch (view.status) {
      @case ('idle') {
        <p>Chưa gửi yêu cầu.</p>
      }
      @case ('submitting') {
        <p>Đang xử lý mã {{ view.operationId }}...</p>
      }
      @case ('rejected') {
        <p role="alert">{{ view.reason }}</p>
      }
      @case ('unknown') {
        <p role="alert">{{ view.message }}</p>
        <p>Mã đối soát: {{ view.operationId }}</p>
      }
      @case ('success') {
        <p>Đơn hàng đã tạo: {{ view.order.id }}</p>
      }
    }
  `
})
export class CreateOrderComponent {
  private readonly api = inject(OrdersApi);
  private readonly confirm$ = new Subject<CreateOrderCommand>();

  readonly state = toSignal(
    this.confirm$.pipe(
      exhaustMap(command => {
        // Chỉ tạo một lần cho command đã được nhận.
        const operationId = crypto.randomUUID();

        return this.api.create(command, operationId).pipe(
          timeout({ first: 5000 }),
          idempotentWriteRetry(),
          map(order => ({
            status: 'success',
            operationId,
            order
          } as CreateState)),
          startWith({
            status: 'submitting',
            operationId
          } as CreateState),
          catchError(error =>
            of(toCreateFailure(error, operationId))
          )
        );
      })
    ),
    { initialValue: { status: 'idle' } as CreateState }
  );

  // Không cho khởi tạo thêm đơn khi đã thành công/chưa xác định kết quả.
  readonly canSubmit = computed(() =>
    this.state().status === 'idle' ||
    this.state().status === 'rejected'
  );

  submit(): void {
    if (!this.canSubmit()) return;

    this.confirm$.next({
      cartId: 'cart-72',
      shippingMethod: 'standard'
    });
  }
}
~~~

Để chạy ví dụ, ứng dụng cần cấu hình `provideHttpClient()` và server thực thi hợp đồng idempotency đã nêu. ID/cart và endpoint trong ví dụ là dữ liệu giả lập; trong sản phẩm thật, command phải đến từ form/state được kiểm tra hợp lệ.

**Diễn giải vòng đời:**

1. `confirm$` chỉ phát khi có click được chấp nhận, không tự tạo đơn lúc component khởi tạo.
2. `exhaustMap` chỉ giữ một request đang thực thi, bỏ click liên tiếp trong khi request còn chạy.
3. `operationId` được tạo **bên ngoài** phạm vi resubscription của `retry`, nên không thay đổi qua các lần HTTP retry.
4. `startWith(submitting)` chỉ phát state UI, không tạo thêm một request.
5. HTTP success chuyển sang `success`; HTTP 400 được hợp đồng đảm bảo không commit nên có thể chuyển `rejected`.
6. Lỗi còn lại sau retry chuyển `unknown`. `canSubmit` vẫn **false** để tránh người dùng gửi một thao tác mới với khóa khác khi thao tác cũ chưa được xác minh.
7. `toSignal` sở hữu subscription theo vòng đời component; destroy sẽ hủy request/timer ở client nhưng **không đồng nghĩa** server hoàn tác tác vụ.

**Giới hạn quan trọng của ví dụ:** state `unknown` chỉ được giữ **trong component**. Nếu người dùng reload trang, state mất; một hệ thống đơn hàng/thanh toán thực cần lưu operation ID và khả năng tra cứu/khôi phục theo hợp đồng backend. Đồng thời `canSubmit` chưa kiểm tra các điều kiện giỏ hàng, quyền, chống submit từ tab khác hoặc việc người dùng cố ý tạo đơn mới — các phần ấy cần bổ sung theo nghiệp vụ.

### 7.3. Cách hiển thị thông báo lỗi quyết định hành động người dùng

Không nên hiển thị “Tạo đơn thất bại, nhấn thử lại” khi thực chất client chỉ mất phản hồi. Một cách viết rõ hơn:

> Chúng tôi chưa xác nhận được kết quả tạo đơn. Vui lòng kiểm tra trạng thái bằng mã thao tác trước khi gửi yêu cầu mới.

Nếu backend có endpoint theo dõi operation ID, UI có thể có nút **Kiểm tra trạng thái**. Nút này gọi **GET tra cứu**, không gọi POST tạo lại. Khi trạng thái đã được xác nhận, cập nhật state `success` hoặc `rejected` theo hợp đồng, từ đó mới quyết định có cho phép tạo thao tác mới hay không.

## 8. NgRx Effects: retry trong phạm vi một action, giữ nguyên operation ID

NgRx Effects điều phối action và I/O bất đồng bộ. Đây là nơi thích hợp để triển khai một chính sách retry **đã được phê duyệt về mặt nghiệp vụ**; reducer chỉ xử lý kết quả và cập nhật state, không trực tiếp gửi HTTP hoặc tự sinh side effect.

### 8.1. Action phải mang định danh logical operation

~~~ts
import { createAction, props } from '@ngrx/store';

export const createOrderRequested = createAction(
  '[Checkout] Create Order Requested',
  props<{
    command: CreateOrderCommand;
    operationId: string;
  }>()
);

export const createOrderSucceeded = createAction(
  '[Orders API] Create Succeeded',
  props<{
    operationId: string;
    order: CreatedOrder;
  }>()
);

export const createOrderRejected = createAction(
  '[Orders API] Create Rejected',
  props<{
    operationId: string;
    reason: string;
  }>()
);

export const createOrderUnconfirmed = createAction(
  '[Orders API] Create Unconfirmed',
  props<{
    operationId: string;
  }>()
);
~~~

**Định danh được tạo tại thời điểm ứng dụng chấp nhận một thao tác nghiệp vụ**, trước khi dispatch `createOrderRequested`. Không sinh lại ID trong mỗi lần retry hoặc mỗi lần Effect được đăng ký lại. Điều này còn giúp log và quy trình đối soát ghép đúng các lần thử với một yêu cầu của người dùng.

### 8.2. Effect có chính sách đồng thời và lỗi rõ ràng

~~~ts
import { inject, Injectable } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Actions, createEffect, ofType } from '@ngrx/effects';
import {
  catchError, exhaustMap, map, of, timeout
} from 'rxjs';

@Injectable()
export class CheckoutEffects {
  private readonly actions$ = inject(Actions);
  private readonly api = inject(OrdersApi);

  readonly create$ = createEffect(() =>
    this.actions$.pipe(
      ofType(createOrderRequested),
      exhaustMap(({ command, operationId }) =>
        this.api.create(command, operationId).pipe(
          timeout({ first: 5000 }),
          idempotentWriteRetry(),
          map(order => createOrderSucceeded({
            operationId,
            order
          })),
          catchError((error: unknown) => {
            // Chỉ vì endpoint mẫu bảo đảm HTTP 400 chưa commit.
            if (
              error instanceof HttpErrorResponse &&
              error.status === 400
            ) {
              return of(createOrderRejected({
                operationId,
                reason: 'Dữ liệu không hợp lệ.'
              }));
            }

            return of(createOrderUnconfirmed({ operationId }));
          })
        )
      )
    )
  );
}
~~~

`exhaustMap` phù hợp khi đây là **một checkout chỉ cho phép một thao tác tạo đơn đang hoạt động**. Nó bỏ qua các action khác trong thời gian request của action trước còn chạy. Nhưng khi Effect hoàn tất, một action mới vẫn có thể được xử lý; vì vậy **luồng tạo action và state của checkout cũng phải chặn thao tác mới sau kết quả `unconfirmed`**, không chỉ dựa vào `exhaustMap`.

Nếu nghiệp vụ cho phép tạo nhiều đơn độc lập song song, `exhaustMap` toàn cục có thể **bỏ sai những thao tác hợp lệ**. Khi đó phải xác định phạm vi đồng thời theo giỏ hàng/operation ID, hoặc dùng `concatMap`/`mergeMap` có quản lý khóa thích hợp; server vẫn là nơi bảo vệ thực thi một lần.

### 8.3. Reducer giữ trạng thái kiểm chứng, không làm side effect

~~~ts
import { createReducer, on } from '@ngrx/store';

type CheckoutState =
  | { status: 'idle' }
  | { status: 'submitting'; operationId: string }
  | { status: 'success'; operationId: string; order: CreatedOrder }
  | { status: 'rejected'; operationId: string; reason: string }
  | { status: 'unknown'; operationId: string };

const initialCheckoutState: CheckoutState = { status: 'idle' };

export const checkoutReducer = createReducer(
  initialCheckoutState,
  on(createOrderRequested, (_state, { operationId }) => ({
    status: 'submitting' as const,
    operationId
  })),
  on(createOrderSucceeded, (_state, { operationId, order }) => ({
    status: 'success' as const,
    operationId,
    order
  })),
  on(createOrderRejected, (_state, { operationId, reason }) => ({
    status: 'rejected' as const,
    operationId,
    reason
  })),
  on(createOrderUnconfirmed, (_state, { operationId }) => ({
    status: 'unknown' as const,
    operationId
  }))
);
~~~

Reducer ở trên là mô hình tối giản cho **một checkout**. Trong ứng dụng thật, cần đối chiếu `operationId` của action kết quả với operation hiện hành (hoặc lưu state theo từng ID) để một phản hồi đến muộn không ghi đè sai. Nếu có nhiều checkout hoặc action ngoài ý muốn, chính sách từ chối action khi trạng thái đang `submitting/unknown/success` phải được thực thi ở tầng điều phối nghiệp vụ, không chỉ ẩn nút trong template.

**Không dispatch lệnh tạo đơn từ selector, reducer hoặc `computed`.** Selector và reducer phải thuần, trong khi Effect phát action kết quả của Observable. Cách phân tầng này làm cho mỗi chuyển trạng thái kiểm thử được mà không cần side effect ẩn trong phép tính.

## 9. Retry interceptor: tránh mặc định áp dụng cho mọi HTTP method

Một interceptor chung như đoạn dưới có thể làm sai nghiệp vụ trên diện rộng:

~~~ts
import { HttpInterceptorFn } from '@angular/common/http';
import { retry } from 'rxjs';

// Anti-pattern: mọi GET/POST/PATCH/DELETE đều tự động bị retry.
export const unsafeRetryInterceptor: HttpInterceptorFn =
  (request, next) => next(request).pipe(
    retry({ count: 2 })
  );
~~~

Đoạn trên không phân biệt đọc hay ghi, không biết endpoint có idempotency, không giữ operation ID theo yêu cầu, và có thể khiến **một lỗi phía server kích hoạt nhiều request ghi** chỉ vì policy của framework.

Một hướng tiếp cận thận trọng là **không retry mặc định cho thao tác ghi**:

~~~ts
import { HttpInterceptorFn } from '@angular/common/http';
import { retry } from 'rxjs';

export const readOnlyRetryInterceptor: HttpInterceptorFn =
  (request, next) => {
    if (request.method !== 'GET') {
      return next(request); // Không retry các method khác.
    }

    // Chỉ phù hợp khi GET thực sự là thao tác đọc an toàn.
    return next(request).pipe(
      retry({ count: 2 })
    );
  };
~~~

Ngay cả GET cũng cần kiểm tra hợp đồng: endpoint đọc có thể bị thiết kế sai và làm thay đổi dữ liệu, hoặc cần giới hạn tải. Trong hệ thống phức tạp, chính sách **opt-in theo endpoint và operation** rõ ràng hơn một quy tắc chung dựa trên HTTP method. Với thao tác ghi được xác nhận idempotent, đặt retry ở service/Effect sở hữu command có lợi vì dễ giữ nguyên key và kiểm thử phạm vi.

### 9.1. Một interceptor không thay thế xác nhận kết quả

Interceptor chỉ thấy request/response ở mức HTTP. Nó thường không biết giao dịch đã commit hay chưa, người dùng có cố ý tạo đơn thứ hai không, và liệu server có lưu idempotency ledger đầy đủ không.

Phân công trách nhiệm phù hợp:

| Thành phần | Chịu trách nhiệm |
| --- | --- |
| UI / component | Trạng thái thao tác, vô hiệu hóa hành động không hợp lệ, hiển thị mã đối soát |
| Service API | Tạo Observable HTTP và gắn key đã được cung cấp |
| NgRx Effect hoặc pipeline điều phối | Chính sách đồng thời, timeout, retry đã được cho phép, mapping kết quả |
| Reducer / Signal state | Lưu kết quả và trạng thái thuần, không tự gọi API |
| Backend | Idempotency nguyên tử, không double-commit, lưu kết quả, kiểm tra payload/khóa |
| Hệ thống đối soát | Tra cứu trạng thái cho operation chưa xác nhận hoặc phục hồi sau mất kết nối |

## 10. Hoàn tất, hủy và “at least once” trong hệ thống phân tán

**Hoàn tất của Observable** chỉ cho biết luồng kết quả đã `complete()`; nó không tự chứng minh mọi side effect bên ngoài đã được xác nhận vĩnh viễn. Ngược lại, **unsubscribe** không hủy được một giao dịch đã commit. Ba cơ chế cần phân biệt:

- **At-most-once attempt:** client không retry, giảm nguy cơ gửi lặp nhưng nếu mất phản hồi thì không biết có hoàn tất hay chưa.
- **At-least-once delivery/attempt:** client/broker có thể thử lại để tăng xác suất lệnh đến nơi, nhưng có khả năng gửi trùng.
- **Effectively-once business effect:** triển khai bằng định danh nghiệp vụ, kiểm tra/tránh xử lý lặp nguyên tử, lưu kết quả và đối soát. Không thể có được chỉ bằng một toán tử RxJS.

### 10.1. Không đánh đồng retry với repeat hoặc resubscribe thủ công

`retry` chỉ hoạt động khi nguồn **error**. Nhưng tạo request ghi lặp còn có thể đến từ:

~~~ts
import { repeat } from 'rxjs';

// Với nguồn complete thành công, repeat vẫn đăng ký lại
// -> có thể tạo nhiều side effect nếu nguồn là POST ghi.
const repeatedWrite$ = api.createOrder(command).pipe(
  repeat({ count: 3 })
);
~~~

`repeat({ count: 3 })` có thể đăng ký nguồn ba lần **dù không lỗi**. Tương tự, hai lần `subscribe()` vào một HTTP Observable cold cũng có thể tạo hai HTTP request. `shareReplay` có thể chia sẻ/replay kết quả của một subscription trong một phạm vi, nhưng **không phải cơ chế chống trùng đáng tin cậy giữa các tab, phiên ứng dụng hoặc máy chủ**.

### 10.2. Hủy request chậm không bảo đảm thao tác bị hủy trên server

~~~ts
import { switchMap } from 'rxjs';

const saved$ = commands$.pipe(
  switchMap(command => api.createOrder(command))
);
~~~

Nếu command B đến khi request tạo đơn A còn xử lý, `switchMap` hủy **subscription A** và chuyển sang B. **A vẫn có thể đã commit**, trong khi B lại tạo đơn khác. Với thao tác ghi quan trọng, việc “chỉ quan tâm lệnh mới nhất” thường không đủ an toàn.

Chọn `concatMap` khi phải xếp hàng các lệnh độc lập theo thứ tự, `exhaustMap` khi không nhận lệnh mới trong lúc đang submit, hoặc giải pháp quản lý concurrency theo khóa nghiệp vụ. Nhưng **dù chọn operator nào**, bảo đảm không double-commit giữa các lần gửi vẫn thuộc hợp đồng backend.

### 10.3. Outbox và side effect lan sang hệ thống khác

Giả sử tạo đơn thành công còn phải gửi email và xuất một event cho hệ thống kho. Ngay cả khi endpoint đơn hàng có idempotency, một worker email retry có thể gửi trùng nếu thiếu cơ chế của nó.

Một kiến trúc thường dùng là ghi trạng thái nghiệp vụ và **outbox event** trong cùng transaction, sau đó worker phát event và consumer xử lý idempotent theo event ID. Điều này giảm rủi ro **mất event** khi server lỗi giữa lúc commit đơn và gửi thông báo. Tuy nhiên hệ thống vẫn có thể giao event nhiều lần; consumer phải deduplicate theo ID hoặc làm side effect an toàn khi lặp.

Không cần triển khai outbox trong component Angular. Điểm người học cần hiểu là **chống trùng tại một request HTTP chưa chắc bao phủ toàn bộ chuỗi side effect**; tính nhất quán phải được thiết kế từ client tới server và các consumer liên quan.

## 11. Kiểm thử retry an toàn: số request, khóa ổn định và side effect

Kiểm thử tốt không chỉ xác nhận “lần hai thành công”. Nó phải kiểm tra:

1. **Đúng số attempt:** `retry({ count: 2 })` không vượt quá ba lần thực hiện.
2. **Không tự retry endpoint không cho phép:** lỗi POST không có hợp đồng idempotency không được tạo HTTP thứ hai.
3. **Khóa không đổi:** tất cả attempt của một logical operation mang cùng `Idempotency-Key` và payload.
4. **Khóa đổi giữa hai operation thật:** hai đơn hàng có chủ đích khác nhau phải dùng hai định danh riêng.
5. **Kết quả chưa xác định:** sau timeout/lỗi bất định, UI không nói chắc “đơn thất bại” và không tự gửi lệnh mới.
6. **Backend không double-commit:** hai request cùng khóa, kể cả gửi đồng thời, không tạo hai đơn hoặc hai side effect.
7. **Cleanup:** destroy/unsubscribe ngừng các lần retry được lên lịch ở client, nhưng test không được suy diễn server đã rollback.

### 11.1. Test Angular `HttpTestingController`: retry gửi lại cùng khóa

Đoạn test sau giả định `OrdersApi` ở mục 7 và cho phép retry **vì endpoint mẫu đã có hợp đồng idempotency**:

~~~ts
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController, provideHttpClientTesting
} from '@angular/common/http/testing';
import { retry } from 'rxjs';

it('retry POST đúng một lần với cùng khóa idempotency', () => {
  TestBed.configureTestingModule({
    providers: [
      OrdersApi,
      provideHttpClient(),
      provideHttpClientTesting()
    ]
  });

  const api = TestBed.inject(OrdersApi);
  const httpMock = TestBed.inject(HttpTestingController);
  const key = 'op-checkout-123';
  const command: CreateOrderCommand = {
    cartId: 'cart-72',
    shippingMethod: 'standard'
  };
  const received: CreatedOrder[] = [];

  api.create(command, key).pipe(
    retry({ count: 1 })
  ).subscribe({
    next: order => received.push(order),
    error: error => fail(error)
  });

  const first = httpMock.expectOne('/api/orders');
  expect(first.request.method).toBe('POST');
  expect(first.request.headers.get('Idempotency-Key')).toBe(key);
  expect(first.request.body).toEqual(command);

  first.flush(
    { message: 'Temporarily unavailable' },
    { status: 503, statusText: 'Service Unavailable' }
  );

  // retry() đăng ký HTTP source lần thứ hai.
  const second = httpMock.expectOne('/api/orders');
  expect(second.request.method).toBe('POST');
  expect(second.request.headers.get('Idempotency-Key')).toBe(key);
  expect(second.request.body).toEqual(command);

  second.flush({ id: 'order-501', status: 'created' });

  expect(received).toEqual([
    { id: 'order-501', status: 'created' }
  ]);
  httpMock.verify();
});
~~~

Test này chứng minh **hai HTTP attempt cùng key/payload**. Nó **không** chứng minh server xử lý idempotent vì `HttpTestingController` chỉ mô phỏng client HTTP. Bảo đảm không double-commit cần kiểm thử backend thật hoặc một integration environment có cơ sở dữ liệu/ràng buộc duy nhất.

### 11.2. Test: POST không được retry nếu chưa có hợp đồng an toàn

~~~ts
import { defer, throwError } from 'rxjs';

it('không tự thực hiện lại thao tác ghi không idempotent', () => {
  let sends = 0;

  const unsafeWrite$ = defer(() => {
    sends++;
    return throwError(() => new Error('Mất phản hồi'));
  });

  // Không có retry() ở đây.
  unsafeWrite$.subscribe({ error: () => {} });

  expect(sends).toBe(1);
});
~~~

Kiểm thử này đơn giản nhưng đặt một ràng buộc rõ ràng: **một lần đăng ký trong tình huống lỗi không được vô tình tạo attempt thứ hai**. Với app có HTTP interceptor chung, cần thêm integration test kiểm tra thực tế có đúng một request POST được gửi.

### 11.3. Marble test: số lần retry và khoảng chờ xác định

`TestScheduler` dùng thời gian ảo thay vì chờ timer thật:

~~~ts
import { defer, retry, timer } from 'rxjs';
import { TestScheduler } from 'rxjs/testing';

it('chờ trước khi retry và không vượt số lần cho phép', () => {
  const scheduler = new TestScheduler((actual, expected) => {
    expect(actual).toEqual(expected);
  });

  let attempts = 0;

  scheduler.run(({ cold, expectObservable }) => {
    const source$ = defer(() => {
      attempts++;
      return attempts === 1
        ? cold('--#')
        : cold('--s|', { s: 'ok' });
    });

    const result$ = source$.pipe(
      retry({
        count: 1,
        delay: () => timer(3)
      })
    );

    // Mốc 2: lỗi; chờ 3 frame, resubscribe ở 5;
    // nhận s ở mốc 7, complete ở 8.
    expectObservable(result$).toBe('-------s|', {
      s: 'ok'
    });
  });

  expect(attempts).toBe(2);
});
~~~

Test phản ánh cơ chế resubscription và delay, nhưng **không nói gì về tính idempotent của API**. Muốn chứng minh nghiệp vụ không trùng side effect, phải có thêm kiểm thử ledger/transaction của server.

### 11.4. Mô phỏng hợp đồng server chỉ commit một lần

Ví dụ logic rút gọn này dùng Map chỉ để mô phỏng kết quả của idempotency ledger. **Không sử dụng Map trong bộ nhớ làm implementation server production**, vì nó không có transaction nguyên tử hay tính bền vững:

~~~ts
import { defer, of, retry, throwError } from 'rxjs';

it('cùng key không tạo hai side effect trong mô hình giả lập', () => {
  const key = 'op-77';
  const ledger = new Map<string, { orderId: string }>();
  let commits = 0;
  let attempts = 0;

  const simulatedServer$ = defer(() => {
    attempts++;
    let stored = ledger.get(key);

    if (!stored) {
      // Mô phỏng commit và lưu idempotency result.
      commits++;
      stored = { orderId: 'order-501' };
      ledger.set(key, stored);
    }

    if (attempts === 1) {
      // Server đã commit nhưng phản hồi bị mất.
      return throwError(() => new Error('Response lost'));
    }

    return of(stored);
  });

  const received: Array<{ orderId: string }> = [];
  simulatedServer$.pipe(retry({ count: 1 }))
    .subscribe(value => received.push(value));

  expect(attempts).toBe(2);
  expect(commits).toBe(1);
  expect(received).toEqual([{ orderId: 'order-501' }]);
});
~~~

Nếu bỏ phần tra cứu `ledger.get(key)` và mỗi lần đăng ký đều tạo một đơn mới, `commits` sẽ thành 2. Mô phỏng giúp học viên nhìn ra **khóa idempotency là trách nhiệm backend**. Test production cần chứng minh cả **hai request đồng thời cùng key**, payload xung đột, restart server, lưu trữ phân tán và side effect phát sinh ra ngoài transaction.

### 11.5. Test component khi kết quả là `unknown`

Với `CreateOrderComponent` ở mục 7, một ca integration nên thực hiện các bước:

1. Tạo component: state `idle`, chưa có POST.
2. Bấm **Tạo đơn**: state `submitting`, có operation ID và một POST.
3. Giả lập tất cả các HTTP attempt được phép đều không nhận phản hồi hợp lệ; dùng thời gian giả cho backoff và timeout.
4. Khi hết lượt retry, state chuyển `unknown`, giữ **operation ID ban đầu**.
5. Bấm nút lần nữa hoặc gọi `submit()`: không có một POST mới với key khác vì `canSubmit()` là false.
6. Đối soát bằng một GET tra cứu (nếu có) để chuyển sang kết quả xác nhận, thay vì gửi POST tạo đơn lại.

Trong test, nếu dùng `fakeAsync/tick` hoặc TestScheduler, nên kiểm soát đúng thứ tự timer và HTTP flush. Tránh dùng `setTimeout` thật để “đợi đủ lâu” vì test sẽ phụ thuộc tốc độ máy và dễ chập chờn.

### 11.6. Ma trận kiểm thử nên áp dụng

| Tình huống | Kỳ vọng đúng |
| --- | --- |
| Một POST không có key và lỗi mạng | Không có retry tự động |
| POST có idempotency, lỗi tạm thời | Retry theo count/delay, **cùng key và payload** |
| Hai thao tác mới được chấp nhận khác nhau | Hai key khác nhau |
| Timeout sau khi server đã commit | Không tạo side effect thứ hai; trạng thái có thể đối soát |
| Cùng key nhưng payload khác | Server từ chối xung đột |
| Hai request cùng key đến đồng thời | Chỉ một execution nghiệp vụ, request còn lại chờ/nhận kết quả theo hợp đồng |
| Hết số lần retry | State không tự coi là thất bại chắc chắn nếu kết quả chưa rõ |
| HTTP validation từ chối trước ghi | Trạng thái `rejected`, không retry vô nghĩa |
| HTTP complete thành công | Không retry |
| Unsubscribe khi đang chờ backoff | Không gửi thêm attempt sau hủy client |
| Hai subscriber vào HTTP cold | Không vô tình nhân đôi lệnh ghi |
| NgRx action mới đến khi checkout chưa xong | Chính sách đồng thời và định danh thao tác được tuân thủ |

## 12. Các anti-pattern cần nhận diện khi review code

1. **Gắn `retry(3)` vào mọi HTTP request.** `retry` không hiểu thao tác GET/POST hay hợp đồng side effect; retry POST có thể tạo giao dịch mới.
2. **Cho rằng HTTP 500 hoặc timeout nghĩa là server chưa ghi.** Có thể đã commit nhưng mất phản hồi; phải đối soát trạng thái.
3. **Tạo `crypto.randomUUID()` bên trong `defer` sẽ bị retry.** Mỗi lần resubscription sinh một khóa mới, vô hiệu hóa chống trùng phía server.
4. **Tái sử dụng một khóa cho nhiều thao tác thật.** Server có thể phát lại kết quả của đơn trước hoặc từ chối payload mới, làm người dùng không tạo được đơn hợp lệ.
5. **Coi `Idempotency-Key` chỉ là header trang trí.** Backend phải thực thi atomic deduplication, kiểm tra payload và ghi kết quả nhất quán.
6. **Dựa vào nút disabled hoặc `exhaustMap` làm bảo đảm duy nhất.** Điều đó không chống request trùng từ reload, nhiều tab, gateway hoặc client khác.
7. **Đặt `retry` ngoài luồng actions/commands.** Có thể đăng ký lại cả nguồn sự kiện và phát lại nhiều lệnh ghi, tùy đặc tính replay/cold của nguồn.
8. **Đặt `catchError(() => of(fallback))` trước `retry`.** Lỗi bị chuyển thành kết quả thành công, nên retry không còn hoạt động như dự kiến.
9. **Dùng `finalize` để báo “Tạo đơn thành công”.** `finalize` chạy cả khi error và unsubscribe; chỉ thích hợp cho dọn dẹp/vòng đời.
10. **Nghĩ `switchMap` hủy HTTP là chắc chắn hủy ghi trên server.** Unsubscribe chỉ dừng quan sát và có thể abort client, không hoàn tác transaction đã commit.
11. **Cứ không có response thì cho phép người dùng tạo lệnh mới.** Sau kết quả `unknown`, hành vi đúng thường là xác minh operation cũ trước.
12. **Retry vô hạn hoặc đồng loạt.** Làm tăng tải hệ thống trong lúc sự cố; cần giới hạn, backoff, jitter và timeout có chủ đích.
13. **Chia sẻ HTTP cold bằng `shareReplay` và gọi đó là exactly-once.** Cache trong một phiên không thay thế deduplication nguyên tử phía server.
14. **Chống trùng tạo đơn nhưng bỏ quên email/outbox.** Side effect từ worker hoặc consumer có thể vẫn bị phát nhiều lần.
15. **Test chỉ dựa vào response thành công lần hai.** Cần kiểm tra số request, khóa, cùng payload, tính nguyên tử phía server, lỗi/chờ và trạng thái đối soát.

## 13. Bài tập vận dụng

### 13.1. Case study: một đơn hàng và ba sự cố

Một ứng dụng Angular quản lý đơn hàng có endpoint:

~~~text
POST /api/orders
Body: { "cartId": "cart-72", "shippingMethod": "standard" }
Response thành công: { "id": "order-501", "status": "created" }
~~~

Giả sử backend hỗ trợ khóa `Idempotency-Key`, lưu kết quả cùng khóa trong 24 giờ và bảo đảm **một khóa + một payload chỉ commit một lần**. Nếu hai request cùng khóa đến đồng thời, backend phối hợp để không double-commit; cùng khóa nhưng payload khác sẽ bị từ chối. Có API đọc trạng thái theo operation ID.

Các sự cố độc lập, **không cộng dồn**:

- **Tình huống A:** Request đầu tiên tạo đơn `order-501`, nhưng HTTP 201 bị mất. Client thấy timeout sau 5 giây.
- **Tình huống B:** Server trả HTTP 400 có mã lỗi validation và hợp đồng bảo đảm chưa ghi dữ liệu.
- **Tình huống C:** Server trả HTTP 503 sau 200 ms; không biết nghiệp vụ đã commit hay chưa.

**Yêu cầu:**

1. Với A, nếu client gửi lại cùng payload **và cùng khóa** còn hiệu lực, backend phải trả về kết quả nào theo hợp đồng giả định? Điều gì xảy ra nếu client dùng khóa mới?
2. Với B, có nên retry tự động nguyên payload không? Nên hiển thị state gì?
3. Với C, có thể retry không? Nếu được, điều kiện nào bắt buộc và số lần/độ trễ nên được giới hạn ra sao?
4. Nếu người dùng đóng tab sau A và mở lại, UI nên thực hiện hành động đọc/ghi nào để xác minh kết quả?
5. Nêu ba phép kiểm thử phân biệt “ngừng gửi request trùng ở client” và “server không double-commit”.

### 13.2. Đọc code và tìm lỗi về khóa

~~~ts
import { defer, retry } from 'rxjs';

const create$ = defer(() =>
  http.post('/api/orders', command, {
    headers: {
      'Idempotency-Key': crypto.randomUUID()
    }
  })
).pipe(
  retry({ count: 2 })
);
~~~

**Câu hỏi:** Trong trường hợp ba HTTP attempt đều đến server, có bao nhiêu key khác nhau? Hãy sửa code để các attempt là thử lại của **một** logical operation.

### 13.3. Đọc code và tìm lỗi về phạm vi retry

~~~ts
import { concatMap, retry } from 'rxjs';

const commands$ = of(
  { action: 'increase', amount: 1 },
  { action: 'increase', amount: 2 }
);

const writes$ = commands$.pipe(
  concatMap(command => api.incrementBalance(command.amount)),
  retry({ count: 1 })
);
~~~

**Câu hỏi:** Nếu lệnh thứ nhất thành công còn lệnh thứ hai báo lỗi, `retry` có thể ảnh hưởng lệnh thứ nhất như thế nào? Vì sao chuyển `retry` vào inner vẫn chưa đủ để thao tác tăng số dư trở nên an toàn?

### 13.4. Thiết kế state và retry policy

Yêu cầu cho màn hình **Tạo đơn hàng**:

- Một click tạo tối đa một logical operation với một operation ID.
- Không mở lệnh mới khi lệnh hiện tại đang xử lý.
- Retry tối đa hai lần nếu gặp lỗi transport/tạm thời và server đã hỗ trợ idempotency.
- Khi không xác minh được kết quả sau retry, hiển thị mã đối soát và chặn tạo lệnh mới.
- Khi backend xác nhận đơn đã tạo, hiển thị mã đơn; khi validation bị từ chối trước commit, cho phép chỉnh sửa.

**Yêu cầu:** đề xuất kiểu state, lựa chọn flattening operator, nơi sinh key, vị trí `retry/catchError` và cách sử dụng Angular Signal hoặc NgRx Store để hiển thị. Nêu ít nhất bốn test.

## 14. Tự đối chiếu và lời giải

### 14.1. Đáp án case study

**A:** Vì server đã commit `order-501` và lưu kết quả theo khóa, gửi lại **cùng khóa + cùng payload** còn hiệu lực phải được xử lý như cùng operation; backend trả/cho truy xuất kết quả của `order-501`, không tạo đơn mới. Nếu đổi khóa, backend có thể coi là **yêu cầu mới** và tạo đơn thứ hai. Client phải giữ operation ID hoặc đối soát trước khi tạo một khóa mới.

**B:** HTTP 400 có hợp đồng validation **không commit**: retry y nguyên dữ liệu không mang lại lợi ích. Chuyển sang `rejected`, nêu lỗi để người dùng sửa input; khi gửi lại sau khi sửa, đó có thể là **một logical operation mới** theo hợp đồng.

**C:** 503 không chứng minh server chưa commit. Với **idempotency server-side được kiểm chứng và khóa ổn định**, có thể retry có giới hạn (chẳng hạn tối đa hai lần bổ sung với backoff). Nếu không có hợp đồng đó, không retry tự động; đánh dấu unknown và kiểm tra trạng thái. Việc chọn đúng khoảng chờ phụ thuộc tải hệ thống, SLA và chính sách `Retry-After` của backend.

**Đóng/mở tab:** phục hồi mã operation đã lưu theo chính sách ứng dụng rồi **GET trạng thái** để đối soát. Không tạo một POST mới với khóa mới chỉ vì trang đã reload. Nếu trạng thái vẫn đang xử lý, tiếp tục hiển thị pending hoặc kiểm tra lại theo chính sách; nếu kết quả đã xác nhận, cập nhật state.

**Ba kiểm thử phân biệt các lớp:** một lần click chỉ tạo một logical command trong component; các retry HTTP cùng key/payload; nhiều request đồng thời cùng key ở integration/backend test chỉ tạo **một bản ghi đơn** và một chuỗi side effect đã được deduplicate.

### 14.2. Sửa lỗi key thay đổi

Trong code ở bài 13.2, `defer` chạy khi mỗi subscription mới bắt đầu; `retry({ count: 2 })` có thể gây tổng cộng ba subscription, tức **ba khóa khác nhau**.

Một sửa đổi:

~~~ts
const operationId = crypto.randomUUID();

const create$ = http.post('/api/orders', command, {
  headers: { 'Idempotency-Key': operationId }
}).pipe(
  retry({ count: 2 })
);
~~~

Khóa sinh một lần cho operation, được gắn vào HTTP Observable mà `retry` sẽ đăng ký lại. Nhưng cần nhớ **vẫn phải có server-side idempotency**; sửa client không đủ nếu backend chưa chống trùng.

### 14.3. Sửa lỗi retry toàn bộ luồng

Với `commands$ = of(commandA, commandB)` là Observable cold **phát lại toàn bộ danh sách khi subscribe**, `retry` đặt sau `concatMap` sẽ đăng ký lại cả nguồn. Nếu A đã thành công còn B lỗi, nguồn có thể phát lại **A**, rồi mới thử B — khiến phép tăng số dư của A bị áp dụng hai lần.

Chuyển `retry` vào inner chỉ giới hạn phạm vi thử lại của từng command:

~~~ts
const writes$ = commands$.pipe(
  concatMap(command => {
    const key = crypto.randomUUID();

    return api.incrementBalanceWithKey(command.amount, key).pipe(
      idempotentWriteRetry()
    );
  })
);
~~~

Tuy vậy, **tăng số dư là thao tác không idempotent theo bản chất**. Mẫu trên chỉ an toàn nếu API `incrementBalanceWithKey` có hợp đồng idempotency được server thực thi với key/payload và side effect liên quan. Nếu API chưa có bảo đảm ấy, cần **bỏ retry** và dùng cơ chế xác minh/cập nhật theo version/giao dịch phù hợp.

### 14.4. Một thiết kế cho màn hình tạo đơn

Sử dụng `idle → submitting → success/rejected/unknown` và một operation ID ổn định. Dùng `exhaustMap` nếu chỉ cho một thao tác checkout đang chạy; tạo khóa trong callback outer khi thao tác được chấp nhận; đặt `retry` bên trong inner HTTP với bộ lọc lỗi và delay hữu hạn; `catchError` bên trong để nguồn click vẫn sống khi có lỗi. Chỉ hiện trạng thái thành công khi nhận kết quả nghiệp vụ hợp lệ, không trong `finalize`.

Angular `toSignal` có thể cung cấp state cho template; nếu dùng NgRx, dispatch một action chứa operation ID và để Effects điều phối request, reducers xử lý action kết quả. Ở state `unknown`, nút tạo lệnh mới phải bị khóa và luồng đối soát phải ưu tiên **GET theo operation ID**.

Bốn nhóm test tối thiểu: đúng một logical operation cho một click; mọi retry cùng khóa; timeout/503 cuối cùng thành unknown và không tạo key mới; server cùng-key không double-commit. Nên thêm lỗi validation → rejected, thành công → success, destroy trong lúc chờ retry → không có attempt client mới và kiểm tra việc phục hồi khi reload.

## 15. Checklist trước khi thêm `retry` vào thao tác ghi

| Câu hỏi cần trả lời | Tiêu chí đạt |
| --- | --- |
| Đây là thao tác đọc hay ghi? | Hiểu rõ side effect; không chỉ nhìn tên hàm TypeScript |
| Thao tác có idempotent theo hợp đồng API không? | Có bằng chứng backend chống trùng, không chỉ có header |
| Nếu mất phản hồi sau commit thì sao? | Có trạng thái unknown và khả năng tra cứu/đối soát |
| Một logical operation dùng khóa nào? | Khóa tạo một lần, ổn định xuyên retry và reload nếu cần |
| Server kiểm tra payload/khóa như thế nào? | Ràng buộc nguyên tử, kiểm tra xung đột, lưu kết quả |
| Những lỗi nào được thử lại? | Danh sách lỗi tạm thời được phê duyệt; không retry validation vô ích |
| Retry bao nhiêu lần, chờ bao lâu? | Hữu hạn; backoff và giới hạn thời gian theo SLA |
| Retry đặt ở đâu trong RxJS? | Trong inner của đúng command, không resubscribe cả nguồn event |
| `catchError` và `finalize` có đúng phạm vi không? | Lỗi được phân loại; cleanup không báo thành công giả |
| NgRx/Angular có chống lệnh trùng ở client không? | Rõ concurrency policy; không phụ thuộc duy nhất vào disabled button |
| Sau logout/reload/destroy có thể phục hồi không? | Operation ID và dữ liệu đối soát theo chính sách bảo mật |
| Đã test HTTP và side effect server chưa? | Test số request/khóa ở client; transaction/dedup ở server |

**Nguyên tắc cốt lõi:** `retry` không làm request ghi an toàn; nó chỉ **thực hiện lại subscription** sau lỗi. Đối với thao tác có thể tạo side effect trùng lặp, an toàn chỉ đến từ **hợp đồng nghiệp vụ rõ ràng, idempotency nguyên tử phía server, cùng operation ID xuyên các lần thử, xử lý kết quả chưa xác định và kiểm thử cả hai phía client/server**. Khi chưa có bảo đảm đó, hãy ưu tiên **dừng retry tự động và đối soát trạng thái** thay vì nhân đôi tác vụ đang không rõ kết quả.
