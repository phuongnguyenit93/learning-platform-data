# Hủy chờ ở client và trạng thái xử lý thực tế ở server

Một người dùng nhấn **“Hủy”** sau khi ứng dụng đã gửi `POST /orders`. JavaScript gọi `AbortController.abort()`, hoặc Java client hủy một `CompletableFuture`. Giao diện ngay lập tức dừng quay vòng chờ. Nhưng ở phía server, đơn hàng có thể **vẫn đang được tạo**, thậm chí đã **ghi vào cơ sở dữ liệu** trước khi tín hiệu đóng kết nối tới nơi. Hủy việc **đợi kết quả** và hủy **công việc nghiệp vụ** là hai hành động khác nhau.

Bài **“Hủy chờ ở client và trạng thái xử lý thực tế ở server”** thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Dựa trên hành trình HTTP request–response qua URL, method, status, header, body, phiên bản giao thức, proxy và timeout, ta sẽ phân tích **cancellation ở client**, tín hiệu trên transport, cách server phát hiện/ngừng việc, những điểm có thể đã commit, cùng cách kiểm thử bằng Java, JavaScript và `curl`.

## 1. Ba cấp độ “hủy” phải được phân biệt

Trong hệ thống nhiều tầng, cụm từ **“request đã bị hủy”** có thể mang ba nghĩa:

1. **Hủy chờ ở phía gọi (*stop waiting*):** caller không muốn/không thể đợi kết quả nữa. Promise có thể reject, thread thoát khỏi một thao tác chờ hoặc UI đóng spinner.
2. **Hủy trao đổi trên mạng (*cancel exchange/stream*):** client có thể đóng socket, gửi HTTP/2 stream reset hay QUIC stream cancellation. Thư viện không nhất thiết bảo đảm tín hiệu này đến được mọi hop.
3. **Hủy tác vụ nghiệp vụ (*cancel business operation*):** server ngừng xử lý, rollback transaction chưa commit, ngừng gọi downstream hoặc thực hiện thao tác bù theo contract.

**Cấp 1 không tự bảo đảm cấp 2; cấp 2 không tự bảo đảm cấp 3.**

| Cấp độ | Ai chủ động? | Có thể quan sát gì? | Điều không được suy ra |
|---|---|---|---|
| Hủy chờ | Browser/HTTP client/caller | `AbortError`, `TimeoutError`, `CancellationException`, local deadline | Server chắc chắn dừng |
| Hủy transport/stream | HTTP library/OS/proxy | Connection close, reset, HTTP/2 `RST_STREAM`, QUIC reset/stop | Database transaction rollback |
| Hủy nghiệp vụ | Application/service/worker | `CANCELLING`, `CANCELLED`, task interrupt, DB cancel, compensation | Mọi side effect ngoài hệ thống đều đã đảo ngược |

Một server có thể **không phát hiện ngay** việc caller đã bỏ chờ nếu không đọc/ghi thêm trên connection hoặc framework không truyền tín hiệu vào handler.

## 2. Dòng thời gian: client ngừng chờ, server vẫn có thể commit

Xét việc tạo đơn:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Orders Service
    participant D as Database
    C->>G: POST /orders (operation K)
    G->>S: POST /orders (operation K)
    S->>D: INSERT order
    Note over C: Người dùng bấm Hủy
    C--xG: Abort chờ response
    D-->>S: COMMIT thành công
    Note over S: Có thể chưa biết client đã bỏ chờ
    S-->>G: 201 Created
    Note over G: Không chắc còn client nhận response
    Note over C: Trạng thái nghiệp vụ vẫn UNKNOWN nếu chưa tra cứu
```

Một mốc thời gian minh họa:

```text
t=0 ms       Client gửi POST với operation ID K
t=100 ms     Gateway chuyển request tới Orders
t=220 ms     Orders bắt đầu transaction
t=400 ms     Người dùng đóng màn hình, client abort
t=500 ms     DB COMMIT
t=700 ms     Orders tạo HTTP 201 nhưng đường trả lời đã đóng
t=750 ms     Log server có thể ghi lỗi khi write response
```

Tại thời điểm `t=400 ms`, caller chỉ biết **đã bỏ chờ**. Sau `t=500 ms`, đơn có thể được tạo hợp lệ. Lỗi `Broken pipe` khi server ghi response tại `t=750 ms` không chứng minh transaction thất bại; thậm chí nó có thể là **hậu quả** của client hủy trước đó.

### Cùng một hành động UI có nhiều kết quả

| Thời điểm hủy | Điều có thể xảy ra ở backend |
|---|---|
| Trước khi request rời client | Attempt có thể chưa tới server |
| Sau khi proxy nhận, trước khi tới backend | Proxy có thể hủy việc chuyển tiếp hoặc vẫn đã forward |
| Trong lúc upload body | Backend có thể chưa nhận đủ; có ứng dụng xử lý streaming |
| Trong lúc handler chạy | Handler có thể tiếp tục, hoặc cancellation được chuyển đến |
| Sau khi transaction commit | Tác dụng phụ đã có; hủy response không rollback |
| Trong lúc ghi response | Status/body có thể bị cắt; server có thể ghi lỗi I/O |

Vì vậy một giao diện **“Đã hủy yêu cầu”** phải được diễn giải đúng: nó có thể chỉ có nghĩa **“Đã dừng chờ kết quả”**, không phải **“Đơn hàng chắc chắn không tồn tại”**.

## 3. Hủy vì người dùng, hết deadline và mất mạng đều khác nhau

Các tín hiệu có thể cùng làm client ngừng chờ, nhưng nguyên nhân khác:

- **User cancel:** người dùng bấm nút, rời trang, đóng màn hình hoặc thao tác mới thay thế thao tác cũ.
- **Caller deadline:** hết ngân sách 3 giây của workflow, có thể do DNS/TLS, queue, server wait hoặc body read.
- **Read/idle timeout:** không có tiến triển đọc trong khoảng cho phép.
- **Network failure:** mất mạng, TCP reset, HTTP/2/QUIC stream failure.
- **App lifecycle:** tab bị điều hướng, tiến trình bị tắt, mobile app vào background hoặc process crash.
- **HTTP error response:** server/gateway đã trả status như `408`, `502`, `503`, `504`; đây **không tự là local abort**.

| Tín hiệu | Có HTTP status bắt buộc không? | Backend có thể tiếp tục? |
|---|---|---|
| `AbortController.abort()` | Không | Có |
| `AbortSignal.timeout()` | Không | Có |
| Java `HttpTimeoutException` | Không | Có |
| HTTP client bị reset kết nối | Không nhất thiết | Có |
| Nhận HTTP `504` từ gateway | Có, nếu response tới client | Có |
| Nhận HTTP `408` từ server | Có, nếu response tới client | Phụ thuộc giai đoạn và handler |
| Nhận `202 Accepted` | Có | **Thường được thiết kế để xử lý tiếp** |
| Nhận `200` rồi body bị cắt | Đã thấy status, body chưa hoàn chỉnh | Có thể đã hoàn tất nghiệp vụ |

**Không tự gán HTTP `499`/`504` cho một `AbortError`.** `499` là mã ghi log phi chuẩn phổ biến ở NGINX cho một số tình huống client đóng connection; nó không phải status HTTP được RFC 9110 định nghĩa.

## 4. Hủy ở các mốc của request–response

Một request có thể qua nhiều bước:

```text
start operation
  │
  ├─ DNS lookup / chờ connection pool
  ├─ TCP/QUIC establishment và TLS
  ├─ gửi headers
  ├─ gửi request body (có thể streaming)
  ├─ server/gateway xử lý
  ├─ nhận response status/headers
  ├─ đọc response body
  ├─ giải mã/parse/validate
  └─ dùng kết quả
```

Hủy ở mỗi mốc mang thông tin khác nhau:

**Trước khi gửi request:** có thể chỉ là hủy DNS/connect hoặc chờ pool. Tuy nhiên nếu library/gateway có retry ngầm, không suy chắc “chưa có attempt nào gửi” nếu chưa quan sát.

**Đang gửi upload:** server có thể nhận một phần body. Với API đòi hỏi toàn body và chỉ thực hiện side effect sau validation, nguy cơ thấp hơn. Nhưng với **streaming processing**, một phần body có thể đã được xử lý trước khi kết nối bị đóng.

**Đã gửi hết request, chưa có response:** đây là vùng **ambiguous outcome** điển hình. Có thể server chưa bắt đầu, đang xử lý, đã commit hoặc response bị mất.

**Đã nhận headers:** client có thể biết status, nhưng body vẫn cần tải. `201 Created` đi kèm body bị cắt không khiến một `POST` mới trở thành an toàn.

**Sau khi đọc đủ body:** client đã có response hoàn chỉnh theo HTTP framing, nhưng có thể vẫn cần parse JSON, validate schema và xác nhận trạng thái nghiệp vụ (ví dụ `202 Accepted` chưa hoàn tất tác vụ).

## 5. JavaScript: `AbortController` hủy một `fetch` như thế nào?

API Fetch dùng `AbortSignal` để truyền ý định hủy:

```javascript
const controller = new AbortController();

const request = fetch("/api/reports/42", {
  method: "GET",
  signal: controller.signal
});

// Người dùng không muốn chờ nữa:
controller.abort();

try {
  const response = await request;
  console.log(response.status);
} catch (error) {
  console.log("Request aborted or failed:", error.name);
}
```

Khi signal bị abort, Fetch có thể reject và ngừng tiếp tục tiêu thụ request/response tương ứng. Tuy nhiên **không có bảo đảm** server đã nhận và thực thi tín hiệu hủy trước khi commit.

### Hủy sau khi `fetch()` đã resolve

`fetch()` thường resolve `Response` khi response headers sẵn sàng; body có thể còn đang tải. Hủy signal sau đó có thể làm việc đọc body thất bại:

```javascript
const controller = new AbortController();

const response = await fetch("/api/export", {
  signal: controller.signal
});

console.log("Headers received:", response.status);

// Body còn đang được tải, người dùng bấm Cancel:
controller.abort(new Error("user cancelled download"));

try {
  await response.arrayBuffer();
} catch (error) {
  console.log("Response body not fully read", error);
}
```

Trong ví dụ này, status `200` có thể đã được nhìn thấy **trước** khi body bị hủy. Không được đánh dấu file tải xong chỉ vì `response.ok === true`.

### Timeout tự động bằng signal

```javascript
const signal = AbortSignal.timeout(3000);

const response = await fetch("/api/orders/42", { signal });
if (!response.ok) {
  throw new Error("HTTP " + response.status);
}
const order = await response.json();
```

Ở runtime hỗ trợ, `AbortSignal.timeout(3000)` báo abort khi hết khoảng thời gian theo semantics của nền tảng. Đây là **giới hạn phía caller**; không sinh một HTTP `408` hay `504` nếu chưa có server/gateway trả status đó.

Timer trên browser không phải bộ định thời cứng: tab bị tạm dừng, main thread bận hoặc lifecycle khác có thể khiến callback/hủy bị trì hoãn theo runtime. Abort signal cũng không tự dừng một vòng lặp JavaScript đồng bộ hoặc tác vụ CPU đã chạy ngoài Fetch.

## 6. Phân biệt user cancel với deadline trong JavaScript

Khi cùng một thao tác có cả **nút Hủy** và **deadline**, muốn hiển thị lý do chính xác thì cần phân biệt các nguồn signal. Trong môi trường hỗ trợ `AbortSignal.any()`:

```javascript
async function fetchOrderWithCancel(userSignal) {
  const deadlineSignal = AbortSignal.timeout(3000);
  const combinedSignal = AbortSignal.any([
    userSignal,
    deadlineSignal
  ]);

  try {
    const response = await fetch("/api/orders/42", {
      method: "GET",
      headers: { Accept: "application/json" },
      signal: combinedSignal
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    return response.json();
  } catch (error) {
    if (combinedSignal.aborted) {
      console.log(
        "Caller stopped waiting:",
        combinedSignal.reason
      );
    }
    throw error;
  }
}

const userController = new AbortController();
const promise = fetchOrderWithCancel(
  userController.signal
);

// Khi người dùng thực sự bấm nút:
userController.abort(new Error("user pressed cancel"));
```

**Lưu ý:** `AbortSignal.any()` được hỗ trợ trong các môi trường tương đối mới, không phải mọi browser/runtime cũ. Có thể dùng `AbortController` kết hợp listener để tương thích, nhớ gỡ listener/timer sau thao tác.

Khi signal bị abort, `combinedSignal.reason` giúp **phân biệt nguyên nhân phía caller** nếu application đặt reason rõ ràng. Nhưng một lỗi network độc lập có thể xuất hiện đồng thời; vẫn cần telemetry/trace để xác định sự kiện nào xảy ra trước.

### Trường hợp ứng dụng phải xác nhận server đã hủy

Nếu hủy một **job xử lý dài** chứ không chỉ hủy HTTP response, `controller.abort()` **không đủ**. Client cần gọi một **API cancel nghiệp vụ** riêng theo hợp đồng, ví dụ `POST /operations/op-874/cancel`, rồi theo dõi `GET /operations/op-874` để biết job đã `CANCELLED`, đang `CANCELLING` hay đã `SUCCEEDED`.

## 7. Java HttpClient: timeout và hủy future

Java `java.net.http.HttpClient` (JDK 11+) có hai lối gọi phổ biến:

- `send(request, bodyHandler)`: lời gọi đồng bộ có thể chặn thread; có thể bị `HttpTimeoutException` hoặc `InterruptedException` theo điều kiện API.
- `sendAsync(request, bodyHandler)`: trả về `CompletableFuture<HttpResponse<T>>`; caller có thể hoàn thành nhánh gọi theo cancellation/timeout.

Ví dụ Java 17:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

public final class AsyncCancellationClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/orders/42"
            ))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        CompletableFuture<HttpResponse<byte[]>> exchange =
            client.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofByteArray()
            );

        // Minh họa người dùng ngừng chờ trong khi request chạy.
        Thread.sleep(300);
        boolean cancelled = exchange.cancel(true);
        System.out.println("Future cancel requested=" + cancelled);

        try {
            exchange.join();
        } catch (CancellationException ex) {
            System.out.println(
                "Caller sees local cancellation"
            );
        } catch (CompletionException ex) {
            System.out.println(
                "Request failed: " +
                ex.getCause().getClass().getSimpleName()
            );
        }
    }
}
```

**Điểm cần phân biệt:**

- `exchange.cancel(true)` là **ý định hủy ở Java client**. Java HttpClient cố gắng cancel HTTP exchange theo semantics của JDK; việc đó có thể đóng underlying connection hoặc reset stream, **không bảo đảm** server ngừng xử lý ngay.
- `CompletableFuture.cancel(true)` nói chung không bảo đảm interrupt mọi task phía sau; bản thân tham số `mayInterruptIfRunning` không có cùng tác dụng với một `FutureTask` đang chạy thread do bạn quản lý.
- `HttpRequest.timeout` giới hạn một request theo API, không tự áp deadline end-to-end cho toàn chuỗi retry, việc parse và side effects ở backend.
- Nếu exchange đã hoàn thành trước khi gọi `cancel`, `cancel` có thể trả `false`; **kết quả sớm và hủy tạo race**.
- `BodyHandlers.ofByteArray()` thu body vào RAM; response lớn cần streaming và giới hạn byte.
- Nếu kết nối HTTP/2 được tái sử dụng, cancellation có thể tác động tới stream trong khi các request khác còn sử dụng cùng connection; đừng tự khẳng định cả connection chắc chắn bị đóng.

Hostname `api.example.test` là ví dụ, không phải endpoint thực để thử không kiểm soát.

## 8. Java `CompletableFuture.orTimeout` khác hủy công việc thật

Một lỗi thiết kế phổ biến:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> {
        // Có thể đang gọi DB/PSP hoặc xử lý chậm.
        doBusinessWork();
        return "DONE";
    });

// Hoàn tất future ngoại lệ nếu quá hạn:
result.orTimeout(3, TimeUnit.SECONDS);
```

`orTimeout` giúp caller **không tiếp tục chờ kết quả như cũ**, nhưng **không có bảo đảm** `doBusinessWork()` đã bị hủy. Nếu nó dùng blocking I/O hoặc đang commit DB, việc hoàn tất future với `TimeoutException` không tự rollback transaction.

Tương tự, với các wrapper dùng `Future.get(timeout)`, việc phương thức `get` ném `TimeoutException` **chỉ nói thread chờ đã hết hạn**. Task nền có thể vẫn chạy cho đến khi được hủy bằng cơ chế thực sự hỗ trợ.

### Hai mức cleanup

1. **Caller cleanup:** không chờ response, bỏ reference, đóng response stream nếu có và giải phóng local resources.
2. **Worker/server cleanup:** ngừng chạy tác vụ, hủy downstream call, rollback khi hợp lệ, giải phóng connection DB, queue slot và lock.

Mức thứ hai cần **mã ứng dụng, API thư viện và thiết kế transaction**. Không được xem một exception phía caller là bằng chứng cả hai mức đã diễn ra.

## 9. HTTP/1.1: hủy có thể đóng connection nhưng không hoàn lại side effect

Ở HTTP/1.1 trên TCP, client có thể đóng socket hoặc làm connection không còn dùng được. Server có thể quan sát:

- EOF khi **đọc** request body;
- `Connection reset by peer` khi đọc/ghi;
- `Broken pipe` khi **ghi** response;
- Một callback/framework event báo client disconnected, nếu stack hỗ trợ.

Nhưng khi server đã đọc đủ request và đang **chạy DB query không tương tác với socket**, client đóng connection không nhất thiết khiến handler nhận sự kiện ngay.

### Ví dụ thời điểm phát hiện muộn

```text
t=0.0s  Server nhận đủ POST body
t=0.2s  Server bắt đầu xử lý DB
t=0.3s  Client đóng connection
t=2.0s  DB commit
t=2.1s  Server thử ghi response → Broken pipe
```

`Broken pipe` tại t=2.1s có thể là **thông báo đầu tiên server thấy về việc caller đã rời đi**, dù client đã đóng từ t=0.3s.

**Không nên suy rằng `Connection: close` hay TCP FIN tự nói “hủy transaction”.** Đóng kết nối là việc ở transport; transaction ở database có lifecycle khác.

### Request/response buffering ở proxy

Nếu client gửi POST qua reverse proxy, proxy có thể đã buffer **toàn request body**. Client ngắt kết nối **sau khi proxy buffer xong** không có nghĩa upstream không nhận request; proxy có thể đã chuyển hoặc vẫn đang chuyển body tới backend.

Ngược lại, khi request streaming không buffer, việc client ngắt giữa upload có thể khiến backend chỉ nhận body một phần. Mỗi proxy có policy khác nhau về việc tiếp tục upstream sau client disconnect, nên phải xem **cấu hình thực tế**.

## 10. HTTP/2: hủy stream không đồng nghĩa hủy cả connection

HTTP/2 multiplex nhiều stream trên một TCP/TLS connection:

```text
Connection HTTP/2
  ├─ Stream 1: GET /products/42    → đang đọc
  ├─ Stream 3: POST /orders        → caller hủy
  └─ Stream 5: GET /profile        → vẫn có thể tiếp tục
```

Hủy stream có thể được biểu diễn bằng `RST_STREAM` với mã lỗi phù hợp, tùy bên gửi và nguyên nhân. Server có thể biết **stream đó** không còn cần thiết, nhưng:

- HTTP/2 stream reset **không tự là HTTP status `408`, `499` hay `504`**.
- Connection không nhất thiết bị đóng; các stream khác có thể còn dùng chung.
- Signal reset có thể đến khi handler đã commit hoặc khi downstream work vẫn đang chạy.
- HTTP library/framework có thể chuyển reset thành exception/cancellation event **nếu được hỗ trợ**; không mặc định mọi handler Java được interrupt.

Nếu response headers `201` đã tới nhưng stream bị reset giữa body, client **có status đã thấy nhưng body không hoàn chỉnh**. Tác dụng phụ cần được xác minh bằng operation ID/idempotency contract, không tự POST thêm.

## 11. HTTP/3 và QUIC: `RESET_STREAM`, `STOP_SENDING`, đóng connection

HTTP/3 chạy trên QUIC/UDP và TLS 1.3 tích hợp, không dùng TCP FIN/RST theo cách HTTP/1.1.

Tín hiệu có thể gồm:

- **QUIC `RESET_STREAM`:** chấm dứt việc gửi trên một stream.
- **QUIC `STOP_SENDING`:** yêu cầu peer ngừng gửi trên một stream.
- **Connection close/idle timeout:** có thể ảnh hưởng nhiều stream.
- **HTTP/3 stream completion:** kết thúc bình thường theo framing của HTTP/3.

Không được đồng nhất một `RESET_STREAM` với HTTP `504`. Nếu client muốn hủy response, implementation có thể dùng stream-control signals tương ứng, nhưng không có quy tắc “server bắt buộc rollback” chỉ từ những frame đó.

Cũng như HTTP/2, một HTTP/3 connection có thể chở nhiều streams. Cancel một request không nhất thiết dừng các request còn lại. Khi debug, ghi **HTTP version, stream ID nếu có, cancellation reason, connection state và deadline** theo mức telemetry sản phẩm cho phép.

## 12. Server nhận được cancellation không đồng nghĩa handler có thể dừng an toàn

Một server có thể:

1. Không nhận được/không xử lý tín hiệu hủy;
2. Biết connection đã đóng nhưng vẫn tiếp tục xử lý vì handler không kiểm tra;
3. Cố gắng interrupt task nhưng tác vụ đang chạy không phản ứng;
4. Hủy DB query chưa commit;
5. Đã commit nên không thể “hủy” bằng việc trả ngược trạng thái;
6. Đang gọi dịch vụ ngoài mà không có API cancellation;
7. Đưa job vào queue rồi trả `202`, job độc lập với request ban đầu.

Với **GET nặng chỉ đọc dữ liệu**, chủ động ngừng tác vụ có thể giúp tiết kiệm CPU/DB khi caller bỏ chờ. Với **POST/PUT có tác dụng phụ**, dừng tùy tiện giữa transaction/phân phối event có thể khiến trạng thái nửa chừng; đôi khi **nên hoàn tất một đoạn critical section ngắn và bền vững hóa kết quả** thay vì vội hủy theo socket.

### Ba câu hỏi trước khi bật “cancel on disconnect”

- Đoạn công việc đang chạy **có an toàn để dừng** không?
- Nếu dừng tại mốc đó, **transaction, lock, external provider và event** có trạng thái nhất quán không?
- Nếu đã quá điểm commit, hệ thống **tra cứu/đối soát** ra sao để caller biết kết quả?

Chính sách đúng có thể khác theo route: `GET /search` ưu tiên hủy compute vô ích; `POST /payments` ưu tiên **idempotency và outcome tracking**; `GET /events` (SSE) ưu tiên đóng luồng và giải phóng subscription.

## 13. Hủy hợp tác (*cooperative cancellation*) trong mã server

Việc một thread nhận `interrupt` hoặc một callback báo “client gone” chỉ là **tín hiệu**. Để dừng công việc an toàn, server cần kiểm tra tín hiệu tại **những điểm có thể dừng** và làm cleanup có kiểm soát.

Ví dụ một token đơn giản trong Java 17:

```java
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class WorkControl {
    private final AtomicBoolean cancelRequested =
        new AtomicBoolean(false);
    private final long started = System.nanoTime();
    private final long budgetNanos =
        Duration.ofSeconds(5).toNanos();

    void requestCancel() {
        cancelRequested.set(true);
    }

    void checkpoint() {
        long elapsed = System.nanoTime() - started;

        if (cancelRequested.get()
                || Thread.currentThread().isInterrupted()
                || elapsed >= budgetNanos) {
            throw new CancellationException(
                "Work cancelled or deadline exceeded"
            );
        }
    }
}
```

Sử dụng ở một tác vụ có thể chia nhỏ:

```java
WorkControl control = new WorkControl();

// Trong giai đoạn xử lý chưa commit:
for (var batch : batches) {
    control.checkpoint();
    calculateBatch(batch);
    control.checkpoint();
}

// Sau khi xác minh có thể commit:
// transaction và external side effects cần policy riêng.
// Không coi checkpoint sau commit là cách rollback tự động.
```

Đây là mã **minh họa cấu trúc**; `batches` và `calculateBatch` phụ thuộc ứng dụng. `AtomicBoolean` giúp một nguồn khác có thể yêu cầu hủy; nó **không tự nối với network disconnect**. Ứng dụng phải truyền tín hiệu từ framework/operation manager vào `requestCancel()`.

### Các điểm dừng phải được chọn cẩn thận

- **Trước khi lấy tài nguyên đắt:** kiểm tra deadline và cancel.
- **Giữa các batch có thể rollback:** kiểm tra và giải phóng tài nguyên.
- **Trước side effect ngoài hệ thống:** kiểm tra trạng thái/ủy quyền và idempotency.
- **Trong transaction:** nếu cần hủy, dùng transaction rollback được xác minh; không tự thả thread ngay giữa đoạn cập nhật không an toàn.
- **Sau điểm commit không thể đảo ngược:** ghi/đối soát kết quả đã commit; không đánh dấu `CANCELLED` chỉ vì token mới chuyển true.

Đoạn code **không thể ngắt ngay** một lệnh I/O chặn trong JDBC hoặc HTTP client nếu driver không hỗ trợ cancellation/deadline. Cần kết hợp timeout của thư viện, cơ chế đóng/cancel tài nguyên phù hợp và giới hạn concurrency.

### Thread interrupt không có nghĩa đã rollback

Một `InterruptedException` có thể báo tác vụ đang ngủ/chờ bị interrupt, nhưng không cho biết DB transaction hoặc external API đã rollback. Với Java, khi bắt `InterruptedException` mà không xử lý triệt để, thường khôi phục interrupt flag bằng `Thread.currentThread().interrupt()` và thực hiện cleanup đúng contract.

Đừng bắt `CancellationException` rồi luôn trả `"CANCELLED"` nếu trước đó đã ghi dữ liệu. **Trạng thái nghiệp vụ phải lấy từ hệ thống trạng thái bền vững**, không chỉ từ exception.

## 14. JDBC/Database: hủy query và hủy transaction không phải một

Ứng dụng server có thể muốn ngừng truy vấn DB khi client đã bỏ chờ. JDBC có các khả năng như:

- `Statement.setQueryTimeout(seconds)`: giới hạn thời gian thực thi statement theo semantics driver.
- `Statement.cancel()`: yêu cầu hủy statement đang chạy, nếu driver/DB hỗ trợ.
- Transaction `rollback()`: cố gắng hoàn tác các thay đổi **chưa commit** thuộc transaction, nếu trạng thái transaction cho phép.
- Driver/connection/socket timeouts: giới hạn thêm ở tầng truyền tải.

**Những cơ chế này không tương đương và không có bảo đảm universal về thời điểm hủy thực sự.** Hành vi cụ thể phụ thuộc JDBC driver, DBMS, transaction state và connection lifecycle.

### Ví dụ ranh giới transaction

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void updatePendingOrder(
        Connection connection,
        String orderId)
        throws SQLException {

    connection.setAutoCommit(false);
    boolean committed = false;

    try {
        String sql =
            "UPDATE orders SET state = ? WHERE order_id = ?";

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setQueryTimeout(2);
            statement.setString(1, "PROCESSING");
            statement.setString(2, orderId);
            statement.executeUpdate();
        }

        // Checkpoints/cancellation chỉ nên quyết định có
        // tiếp tục trước khi gọi COMMIT trong pha có thể hủy.
        connection.commit();
        committed = true;

    } catch (SQLException | RuntimeException error) {
        if (!committed) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                error.addSuppressed(rollbackError);
            }
        }
        throw error;
    } finally {
        try {
            connection.setAutoCommit(true);
        } catch (SQLException ignored) {
            // Với connection pool: đánh dấu connection không
            // an toàn nếu không thể khôi phục trạng thái.
        }
    }
}
```

Đây là **minh họa một transaction JDBC**, không phải mẫu đầy đủ để dùng nguyên xi trong production. Trên hệ thống có connection pool, phải theo policy của pool để trả connection đúng trạng thái. Đặc biệt:

- Nếu `commit()` **thực sự thành công** rồi client hủy, `rollback()` sau đó **không thể hoàn tác commit đã hoàn thành**.
- Nếu **connection đứt trong lúc `commit()`** và client không nhận được acknowledgment, **kết quả commit có thể không xác định** đối với caller. Đừng tự ghi trạng thái `FAILED` hoặc retry transaction mù quáng.
- `statement.cancel()` là yêu cầu hủy, không phải bằng chứng mọi hàng dữ liệu đã được hoàn tác.
- Driver `setQueryTimeout` thường không phải deadline end-to-end của cả HTTP request, toàn transaction và xử lý sau query.
- External side effect như PSP charge, email hoặc queue publish **không tự rollback** theo một JDBC transaction cục bộ.

Một thiết kế tốt có **operation ID, transaction reference, unique constraints, trạng thái bền vững và reconciliation** khi outcome chưa chắc chắn.

## 15. Hủy HTTP request và API hủy nghiệp vụ phải là hai giao diện riêng

Với job chạy lâu, nên phân biệt:

- **Đóng request/stream:** caller không muốn tiếp tục nhận response.
- **Gửi yêu cầu hủy job:** nghiệp vụ yêu cầu server ngừng một operation đã được chấp nhận.

Một API minh họa:

```http
POST /operations/op-874/cancel HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <token>
```

Server có thể trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /operations/op-874
Cache-Control: no-store

{
  "operationId": "op-874",
  "state": "CANCELLING"
}
```

`202` ở đây nghĩa là **yêu cầu hủy được chấp nhận để xử lý**; **không** có nghĩa công việc đã dừng hoàn toàn.

Client sau đó tra cứu:

```http
GET /operations/op-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-874",
  "state": "CANCELLED",
  "cancellationConfirmed": true
}
```

Các route, field và status là **API contract minh họa**, không phải chuẩn HTTP bắt buộc. Tùy nghiệp vụ, server có thể trả `200`, `202`, `204` hoặc `409` với semantics được định nghĩa rõ ràng.

### Cancellation có thể thất bại vì quá muộn

Đề nghị hủy có thể đến sau lúc operation chuyển `SUCCEEDED`:

```text
t=1000 ms  Operation commit thành công
t=1100 ms  Client gửi POST /operations/op-874/cancel
t=1200 ms  Server trả kết quả: đã hoàn tất, không thể hủy
```

Không được ghi operation `CANCELLED` chỉ vì client gửi lệnh cancel. Có thể trả representation `SUCCEEDED` hoặc một response conflict theo hợp đồng để caller biết kết quả thật.

### Hủy chưa chắc giống bồi hoàn

Trong thanh toán, **void authorization**, **refund**, **reversal** và **cancel một job chưa chạy** có tác dụng khác nhau. Một refund sau khi charge thành công là **một thao tác bù mới**, không phải “đi ngược thời gian” khiến charge ban đầu chưa từng có.

**Không triển khai `GET /operations/{id}/cancel` làm thao tác thay đổi trạng thái**: GET có safe semantics và có thể bị prefetch/cache. Dùng một method có side effects phù hợp như POST theo contract, kiểm tra authentication/authorization và chống người dùng hủy job của người khác.

## 16. State machine cho operation có cancellation

Thay vì một boolean `cancelled`, hệ thống cần biểu diễn các trạng thái thật:

```mermaid
stateDiagram-v2
    [*] --> ACCEPTED
    ACCEPTED --> RUNNING: worker starts
    ACCEPTED --> CANCELLED: cancelled before work
    RUNNING --> CANCELLING: cancel requested
    CANCELLING --> CANCELLED: safe stop confirmed
    CANCELLING --> SUCCEEDED: already committed
    RUNNING --> SUCCEEDED: completed
    RUNNING --> FAILED: definitive failure
    RUNNING --> UNKNOWN: external outcome uncertain
    CANCELLING --> UNKNOWN: external outcome uncertain
    UNKNOWN --> SUCCEEDED: reconcile confirms
    UNKNOWN --> FAILED: reconcile confirms no effect
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    FAILED --> [*]
```

**Cách hiểu các trạng thái:**

| State | Ý nghĩa | Client nên hiển thị |
|---|---|---|
| `ACCEPTED` | Hệ thống đã nhận operation; chưa chắc chạy | “Đã tiếp nhận” |
| `RUNNING` | Đang xử lý | “Đang xử lý” |
| `CANCELLING` | Đã nhận ý định hủy, đang kiểm tra/dừng | “Đang yêu cầu hủy” |
| `CANCELLED` | Đã xác nhận hủy theo contract | “Đã hủy” |
| `SUCCEEDED` | Tác dụng nghiệp vụ được xác nhận thành công | “Đã hoàn tất” |
| `FAILED` | Lỗi chắc chắn theo business contract | “Thất bại” |
| `UNKNOWN` | Chưa xác định side effect bên ngoài | “Đang đối soát” |

Không có yêu cầu rằng mọi hệ thống phải có đúng các tên state này. Điều quan trọng là **không gộp `CANCELLING` và `CANCELLED`**, cũng không gộp **`UNKNOWN` với `FAILED`**.

### Race giữa hủy và commit

```text
Worker A: kiểm tra cancelRequested == false
Client:  gửi yêu cầu cancel
Worker A: commit vào DB
Cancel handler: nhận thấy commit đã hoàn thành
```

Nếu hủy đến sau **điểm không thể đảo ngược**, state phải phản ánh kết quả thật. Để tránh race logic, server cần **atomic state transitions**, transaction/lock hoặc compare-and-swap với điều kiện tương ứng.

Ví dụ pseudo-SQL:

```sql
UPDATE operations
SET state = 'CANCELLED'
WHERE operation_id = ?
  AND state = 'ACCEPTED';
```

Lệnh này có thể hủy một operation **chưa được worker nhận** nếu cập nhật có hiệu lực và worker chỉ claim khi state còn ACCEPTED. Nhưng **không đủ** để hủy operation đã RUNNING hoặc side effect bên ngoài. Cần state machine và điều phối worker đúng; không chỉ một câu UPDATE.

### Chống hủy nhầm operation của người khác

API cancel/status phải xác minh chủ thể sở hữu operation. `operationId` khó đoán **không thay thế authorization**. Kiểm tra tenant/user scope và không để client tùy ý hủy job backend chỉ bằng việc biết ID.

## 17. Reverse proxy/API gateway: client ngắt nhưng upstream có thể chạy

Một đường đi:

```text
Browser --HTTPS--> CDN --HTTPS--> Reverse Proxy --HTTP--> Orders
```

Mỗi hop có thể có connection/stream riêng. Khi browser hủy:

1. CDN có thể nhận tín hiệu đóng/downstream reset.
2. CDN **có thể** hủy hop tới reverse proxy; hoặc đã buffer request/response.
3. Reverse proxy **có thể** hủy hop tới Orders; hoặc tiếp tục chờ upstream theo policy.
4. Orders có thể nhận signal hủy, hoặc chỉ phát hiện khi ghi response.
5. DB/PSP có thể tiếp tục dù Orders đã biết caller bỏ chờ.

### Ví dụ NGINX: `proxy_ignore_client_abort`

NGINX có directive `proxy_ignore_client_abort` trong HTTP proxy module. Nó điều khiển việc kết nối upstream được xử lý thế nào khi client đóng connection mà không đợi response, theo semantics NGINX.

Ví dụ minh họa, **không phải khuyến nghị áp nguyên xi lên production**:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8080;

    proxy_ignore_client_abort off;
    proxy_connect_timeout 1s;
    proxy_read_timeout 5s;
}
```

Với `proxy_ignore_client_abort off` (thường là mặc định trong NGINX HTTP proxy module), proxy không chủ động giữ upstream connection chỉ vì cần tiếp tục mặc dù client đã bỏ chờ. Với `on`, proxy có thể tiếp tục upstream exchange sau khi client đóng. **Không có cấu hình nào trong hai giá trị này bảo đảm Orders handler hoặc DB tự rollback**.

Cần kiểm tra phiên bản, ingress controller, upstream connection reuse, buffering, streaming và error log của sản phẩm thực. Một ingress do platform quản lý có thể không cho phép cấu hình directive trực tiếp.

### Các timeout khác không giải quyết riêng cancellation

- `proxy_read_timeout` thường đo **khoảng giữa các lần đọc upstream**, không phải toàn deadline nghiệp vụ.
- `proxy_request_buffering` ảnh hưởng việc proxy nhận đủ request body trước khi gửi tới upstream.
- `proxy_buffering` ảnh hưởng việc giữ/chuyển response body.
- `send_timeout` điều khiển chiều gửi response downstream theo semantics NGINX.
- `keepalive_timeout` thường quản lý connection nhàn rỗi giữa các request, không phải giới hạn handler đang chạy.

Nếu proxy đã chuyển status `201`/`200` xuống client rồi upstream bị lỗi, proxy **không thể hồi tố thay status** thành `502`/`504` trong cùng response; nó có thể ngắt stream.

## 18. Streaming, SSE, upload và backpressure khi caller ngừng chờ

Không phải mọi request đều là JSON nhỏ.

### SSE/Event stream

Một endpoint `text/event-stream` có thể được thiết kế giữ kết nối hàng phút hoặc hàng giờ:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

: heartbeat

event: update
data: {"id":42,"state":"RUNNING"}

```

Nếu browser đóng `EventSource` hoặc hủy stream, server nên giải phóng **subscription, producer và tài nguyên stream** theo framework. Tuy nhiên nếu một event đã kích hoạt task ghi dữ liệu, hủy stream SSE **không tự hủy task ấy**.

Phân biệt:

- **Connection liveness:** heartbeat giúp kênh không bị xem là im lặng.
- **Application progress:** có event hữu ích hay không.
- **Operation cancellation:** yêu cầu tác vụ nền ngừng theo contract.
- **Stream cancellation:** ngừng gửi thêm event cho subscriber này.

### Upload request body bị hủy

Khi người dùng hủy upload giữa chừng:

- Server có thể đã lưu file tạm.
- Server có thể nhận một số chunk và phải **xóa/quarantine partial upload** theo policy.
- Ứng dụng không nên tự “publish” file khi body chưa hoàn chỉnh theo framing.
- Multipart/form-data có boundary; không nhận đủ phần cuối chưa phải upload hoàn chỉnh.
- Nếu API hỗ trợ resumable upload, cần **upload session ID, offset, validator và expiry** riêng; không ghép byte tùy tiện.

### Download file bị hủy

Với `GET /files/42`, client có thể đóng stream sau khi nhận 40% body. Backend có thể ngừng đọc file và giải phóng stream. Nhưng điều này **không có nghĩa file trên server bị xóa**.

Nếu muốn tải tiếp, dùng contract Range/`206 Partial Content`, `ETag`/`If-Range` và kiểm tra representation. File client đã nhận nửa chừng phải ở trạng thái **`.part`/incomplete**, không coi `200 OK` là tải xong.

### Backpressure và stream lifetime

Một client đọc response chậm có thể khiến flow control tạm ngừng server gửi, nhất là HTTP/2/3. Một server thấy “không ghi được byte mới” chưa chắc do client đã cancel; có thể chỉ là backpressure. Chỉ giải phóng nguồn lực theo **signal và timeout được định nghĩa rõ**, không dựa vào suy đoán “không thấy byte = client hủy”.

## 19. Thực hành localhost: Java client hủy, counter của server vẫn tăng

Bài thử này chứng minh điều rất cụ thể: **một HTTP client có thể cancel lời gọi sau khi server đã thực hiện side effect đơn giản**, còn side effect vẫn tồn tại. Đây không phải một demo database transaction hay thanh toán thật.

Chỉ chạy trên **`127.0.0.1`** và môi trường phát triển.

### Phần A: server Java mô phỏng công việc đã xảy ra

Lưu vào `CancellationServerDemo.java` (JDK 17+):

```java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public final class CancellationServerDemo {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8099), 0
        );
        AtomicInteger created = new AtomicInteger();

        server.createContext("/work", exchange -> {
            try {
                if (!"POST".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }

                // Side effect DEMO xảy ra trước khi response được ghi.
                int value = created.incrementAndGet();
                System.out.println(
                    "Server applied side effect, count=" + value
                );

                // Giả lập công việc chậm sau side effect.
                Thread.sleep(2500);

                byte[] body =
                    ("{\"created\":" + value + "}")
                    .getBytes(StandardCharsets.UTF_8);

                exchange.getResponseHeaders().set(
                    "Content-Type", "application/json"
                );
                exchange.sendResponseHeaders(201, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }

            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                // Client có thể đã đóng connection.
                System.out.println(
                    "Response delivery failed: " +
                    e.getClass().getSimpleName()
                );
            } finally {
                exchange.close();
            }
        });

        server.createContext("/count", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                byte[] body = Integer.toString(created.get())
                    .getBytes(StandardCharsets.US_ASCII);

                exchange.getResponseHeaders().set(
                    "Content-Type",
                    "text/plain; charset=us-ascii"
                );
                exchange.sendResponseHeaders(200, body.length);
                try (var out = exchange.getResponseBody()) {
                    out.write(body);
                }
            } finally {
                exchange.close();
            }
        });

        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println(
            "Demo on http://127.0.0.1:8099"
        );
        // Dừng thủ công bằng Ctrl+C sau khi thử.
    }
}
```

Chạy ở terminal A:

```bash
java --add-modules jdk.httpserver CancellationServerDemo.java
```

Counter `created` được giữ **trong RAM** và cố ý tăng **trước** khi server ngủ 2,5 giây rồi gửi response. Đây chỉ là một side effect minh họa; không dùng counter RAM như hệ thống chống trùng/transaction production.

### Phần B: Java client hủy sau khi server đã nhận request

Lưu vào `CancellationClientDemo.java` (JDK 17+):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class CancellationClientDemo {
    private static final String BASE =
        "http://127.0.0.1:8099";

    private static int count(HttpClient client)
            throws Exception {
        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/count"))
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req, HttpResponse.BodyHandlers.ofString()
        );
        if (res.statusCode() != 200) {
            throw new IllegalStateException(
                "GET /count status " + res.statusCode()
            );
        }
        return Integer.parseInt(res.body().trim());
    }

    public static void main(String[] args)
            throws Exception {

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        int before = count(client);

        HttpRequest create = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/work"))
            .timeout(Duration.ofSeconds(8))
            .POST(HttpRequest.BodyPublishers.noBody())
            .build();

        CompletableFuture<HttpResponse<String>> pending =
            client.sendAsync(
                create,
                HttpResponse.BodyHandlers.ofString()
            );

        // Đợi có bằng chứng server đã tăng counter,
        // không chỉ dựa vào Thread.sleep(100).
        int observed = before;
        for (int i = 0; i < 40; i++) {
            observed = count(client);
            if (observed > before) break;
            Thread.sleep(50);
        }

        if (observed <= before) {
            System.out.println(
                "Server action not observed; result uncertain"
            );
            pending.cancel(true);
            return;
        }

        System.out.println(
            "Server side effect already happened"
        );

        boolean cancelled = pending.cancel(true);
        System.out.println(
            "Caller future cancellation requested=" +
            cancelled
        );

        Thread.sleep(3000);
        System.out.println(
            "Count after caller cancellation=" +
            count(client)
        );
    }
}
```

Chạy ở terminal B:

```bash
java CancellationClientDemo.java
```

**Điều cần quan sát:**

1. Client `GET /count` trước để lấy baseline.
2. Client gửi `POST /work` bằng `sendAsync()`.
3. Client polling `/count` tới khi thấy server **đã tăng counter**.
4. Client gọi `pending.cancel(true)` khi response của `/work` còn đang chậm.
5. Client kiểm tra lại `/count`. Counter **không tự giảm** chỉ vì client hủy HTTP exchange.
6. Server **có thể** ghi lỗi khi gửi response nếu client đã đóng connection; log này không xóa side effect.

Hành vi cụ thể của `cancel(true)` đối với connection/stream và việc log lỗi ở server có thể khác giữa JDK/OS/lần chạy. Nếu không quan sát side effect trước khi timeout polling, chương trình in **uncertain**, không tự khẳng định commit.

### Demo này chứng minh gì và không chứng minh gì?

- **Chứng minh được:** client ngừng chờ/cancel future không phải cơ chế rollback một side effect server đã thực hiện.
- **Không chứng minh:** mọi `POST` đều commit trước hủy, mọi DB transaction không bao giờ có thể cancel, hoặc giao thức HTTP không hỗ trợ reset stream.
- **Không triển khai:** persistence, idempotency, authorization, retry production, timeout hard real-time hoặc backpressure phức tạp.

Vì thế phải giữ mô hình **caller wait state khác business operation state** khi xây API thật.

## 20. `curl`: timeout của công cụ và dữ liệu có thể đã được ghi

Với server localhost demo đang chạy, có thể thử:

```bash
curl --silent --show-error \
  --max-time 0.3 \
  --request POST \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode} total=%{time_total}s\n' \
  'http://127.0.0.1:8099/work'
```

Sau đó kiểm tra:

```bash
curl --silent --show-error \
  'http://127.0.0.1:8099/count'
```

**Kỳ vọng minh họa:** curl có thể báo exit code **28** vì local transfer timeout trước response, nhưng counter vẫn tăng **nếu POST đã được server nhận**. Đây là ví dụ rõ ràng cho tình huống “caller timeout, server đã thực hiện một thao tác”.

### Exit code không phải HTTP status

| `curl` kết quả | Diễn giải |
|---|---|
| `exit=28 http=000` | Curl timeout trước khi có HTTP status phù hợp; `000` không phải HTTP status |
| `exit=0 http=201` | Có response `201` đầy đủ theo curl; chưa nói gì về side effect ngoài contract |
| `exit=0 http=504` | Gateway trả HTTP `504`; chưa chứng minh upstream chưa làm việc |
| `exit=18 http=201` | Có thể status `201` đã tới nhưng body bị cắt |
| `exit=56` | Có thể lỗi nhận dữ liệu network |
| `exit=22 http=503` | Dùng fail-on-HTTP-status thích hợp như `--fail-with-body` và nhận `503` |

Nếu `curl` bị kill hoặc tiến trình client bị đóng, cũng không được tự coi server chưa xử lý. Đây là cùng vấn đề **tín hiệu dừng ở caller khác trạng thái backend**.

**Không dùng demo này để kích hoạt giao dịch thanh toán thật**. Chỉ gửi POST tới localhost hoặc API sandbox có quyền kiểm thử.

## 21. Retry và idempotency sau cancellation

Một caller có thể hủy vì người dùng bấm Cancel hoặc hết deadline, sau đó người dùng bấm **Thử lại**. Cần tách:

- **Retry một attempt** thuộc **cùng operation**;
- **Tạo operation mới** với ý định nghiệp vụ độc lập;
- **Yêu cầu cancel operation cũ** trước khi tạo operation khác.

Theo RFC 9110, `GET` và `HEAD` là safe và idempotent; `PUT`, `DELETE` có idempotent semantics; `POST` không được bảo đảm idempotent. Thực tế còn phụ thuộc hợp đồng và implementation.

### Với POST tạo đơn/thanh toán

Một cơ chế hợp đồng phổ biến là stable `Idempotency-Key`:

```http
POST /payments HTTP/1.1
Host: api.example.test
Idempotency-Key: op-874
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999}
```

Sau khi client hủy chờ, nếu cần phát lại cùng **ý định thanh toán**, **không sinh key mới**. Chỉ retry **cùng key** khi server **thực sự hỗ trợ idempotency**, scope/retention còn hiệu lực, payload không đổi, có quota/deadline và đối soát hợp lệ.

Header tự nó **không** buộc server chống trùng. Backend cần atomic claim/unique constraint, payload fingerprint, trạng thái `PENDING/UNKNOWN/SUCCEEDED/FAILED` và cơ chế xử lý crash giữa external side effect và lưu kết quả.

### Hủy trước rồi thử lại ngay có đủ không?

Không. Với nghiệp vụ có tác dụng phụ:

```text
Client: hủy chờ POST A
Client: gửi POST B với key mới
Server: A vẫn đang chạy hoặc đã commit
Server: B cũng được nhận
```

Dù client đã thấy cả hai lời gọi “không còn chạy” ở giao diện, server có thể thực hiện **hai operation**. Nếu người dùng muốn bỏ thao tác cũ, cần **API cancel nghiệp vụ + xác nhận trạng thái**, hoặc thiết kế nghiệp vụ xử lý các operation xung đột trong cùng resource.

### Một deadline chung

```text
Total interaction budget: 3000 ms
Attempt 1: 1500 ms rồi hủy do timeout
Status query: 300 ms
Backoff: 200 ms
Remaining: 1000 ms trước margin
```

Không cấp thêm 3 giây mới cho một attempt nếu mục tiêu là hoàn thành cùng tương tác trong deadline tổng. Với operation phải đối soát nhiều phút, chuyển sang **workflow async riêng** có TTL/cadence rõ ràng, không giữ HTTP request đồng bộ vô hạn.

## 22. Logging, tracing và biết “bên nào đã hủy”

Một hệ thống nhiều hop nên ghi **một timeline chung** có operation ID và request/trace ID:

```text
client:
  operation_id=op-874
  attempt=1
  method=POST
  route=/orders
  cancel_initiator=user
  caller_result=aborted
  http_status=none
  elapsed_ms=420

gateway:
  trace_id=tr-874
  client_disconnected=true
  upstream_cancel_requested=true
  upstream_response_complete=false

orders:
  operation_id=op-874
  request_received=true
  business_state=SUCCEEDED
  db_commit_confirmed=true
  response_delivery_to_client=unknown
```

Đây là **schema log minh họa**, không phải headers chuẩn. Nếu chỉ nhìn một dòng `client_result=aborted`, không thể kết luận `business_state=CANCELLED`.

### Các trường cần phân biệt

| Trường | Dùng để biết |
|---|---|
| `cancel_initiator` | User, deadline, caller shutdown, proxy, server |
| `cancel_requested_at` | Ý định hủy xuất hiện khi nào? |
| `cancel_observed_at` | Hop/server quan sát tín hiệu khi nào? |
| `cancel_effective_at` | Có lúc nào nghiệp vụ thực sự dừng không? |
| `operation_id` / idempotency reference | Một ý định qua nhiều attempts |
| `trace_id` / `request_id` | Kết nối client–gateway–server |
| `request_body_complete` | Server nhận đủ request chưa? |
| `response_headers_sent` / `http_status` | Status đã được gửi/nhận hay chưa? |
| `response_body_complete` | Response truyền xong hay bị cắt? |
| `db_commit_confirmed` | Có bằng chứng commit hay vẫn UNKNOWN? |
| `business_state` | RUNNING/CANCELLING/CANCELLED/SUCCEEDED/FAILED/UNKNOWN |
| `upstream_cancel_requested` | Proxy có thử cancel upstream không? |
| `resource_release_ms` | Bao lâu để giải phóng thread/DB/stream sau cancel? |

**Một log “response sent” không phải bằng chứng client đã đọc đủ body.** Tương tự, client log “cancelled” không phải bằng chứng backend đã rollback. Hãy dùng **waterfall tracing**, nối sự kiện theo timestamp với clock skew được xét, không cộng duration của các span lồng nhau.

### Đừng log bí mật

Tránh log raw `Authorization`, cookie, card data, full query chứa token, payload thanh toán hoặc key có thể đóng vai trò secret. Lưu route template, operation reference đã được bảo vệ, exception type và trạng thái nghiệp vụ đủ cho chẩn đoán.

## 23. Bảng kiểm thử cancellation nhiều tầng

Các bài thử nên chạy trong **localhost/staging hoặc môi trường được phép**, không cố tình ngắt kết nối, bắn slow requests hay phá giao dịch thật.

| Kịch bản | Khi hủy | Điều cần xác minh |
|---|---|---|
| **A. Trước DNS/connect** | Caller abort rất sớm | Không tự tạo HTTP status |
| **B. Trong TCP/TLS handshake** | Local timeout/cancel | Không gán `408`/`504` nếu chưa có response |
| **C. Đang upload body** | Đóng client giữa request | Backend nhận đủ hay partial? Có file tạm cần cleanup? |
| **D. Sau khi server nhận body** | Hủy trước xử lý | Server có cooperative cancellation không? |
| **E. Trong DB query read-only** | Client rời đi | JDBC cancel/timeout có giải phóng query không? |
| **F. Sau DB commit** | Client abort trước response | Business state vẫn SUCCEEDED |
| **G. Trong external PSP call** | Server nhận cancel | Outcome UNKNOWN và reconciliation thay vì rollback giả |
| **H. Response headers đã tới** | Hủy giữa body | Status đã biết, body incomplete |
| **I. HTTP/2 stream reset** | Hủy một stream | Stream khác trên connection vẫn có thể tiếp tục |
| **J. HTTP/3 stream cancel** | QUIC stream bị dừng | Không tự sinh HTTP `504` |
| **K. Gateway buffering** | Client đóng sau upload | Upstream có thể vẫn nhận request đã buffer |
| **L. Gateway cancel propagation** | Client disconnect | Kiểm tra upstream task/DB có thực dừng không |
| **M. SSE subscriber hủy** | EventSource/stream đóng | Subscription được giải phóng, job nền không mặc định hủy |
| **N. Client timeout rồi retry POST** | Retry giữ hay đổi key? | Không tạo duplicate operation |
| **O. Cancel API race với commit** | Cancel đến ngay trước/sau commit | Terminal state đúng, không báo CANCELLED sai |
| **P. Server restart sau cancel** | Operation PENDING/UNKNOWN | Recovery và reconciliation |
| **Q. Cancel không được phép** | User A hủy job user B | Authorization chặn |
| **R. Deadline nhiều hop** | Caller đã hết budget | Các downstream không giữ việc vô ích quá policy |

### Cách kết luận từ test

Không chỉ kiểm tra `future.isCancelled()` hoặc UI không còn spinner. Với mỗi ca, hãy đối chiếu:

1. Caller đã **ngừng chờ** lúc nào?
2. Có HTTP response status nào thật sự tới không?
3. Gateway có **gửi/nhận cancel upstream** không?
4. Backend có thấy tín hiệu và **dừng một phần công việc** không?
5. DB/PSP có **commit hoặc side effect** gì chưa?
6. Worker/connection/stream/lock có được **giải phóng** không?
7. Client có thể **tra cứu trạng thái cuối cùng** bằng ID ổn định không?

## 24. Những sai lầm phổ biến

| Sai lầm | Vì sao sai | Cách đúng |
|---|---|---|
| `AbortController.abort()` = “server hủy đơn” | Chỉ là hủy phía caller/HTTP exchange | API cancellation + status tracking |
| Java `future.cancel(true)` luôn interrupt server | Remote server không dùng thread của client | Cooperative cancellation + transport signaling |
| `orTimeout()` tự dừng task nền | Future timeout không bảo đảm dừng side effect | Token/deadline/driver cancellation |
| HTTP/2 `RST_STREAM` = HTTP 504 | Stream reset khác status response | Ghi đúng protocol signal |
| NGINX `proxy_ignore_client_abort off` bảo đảm DB rollback | Proxy chỉ điều khiển upstream exchange | Server/DB cancellation policy riêng |
| Client đã đóng nên không cần kiểm tra commit | Side effect có thể đã xảy ra | Idempotency/reconciliation |
| `Broken pipe` là nguyên nhân nghiệp vụ thất bại | Có thể là hậu quả client hủy trước | Đối chiếu timeline/cause |
| Ghi `CANCELLED` ngay khi nhận nút Hủy | Commit có thể đã hoàn thành | `CANCELLING` rồi xác nhận state |
| `202` từ cancel endpoint nghĩa chắc đã ngừng | 202 chỉ xác nhận tiếp nhận xử lý | GET status tới terminal state |
| Hủy sau commit coi như rollback | Commit là mốc bền vững | Compensation/refund nếu contract hỗ trợ |
| Mỗi retry POST tạo key mới | Có thể tạo hai operation | Stable operation/idempotency key |
| Hủy request SSE đồng nghĩa hủy job nền | Stream là subscription, không phải job | Cancel job riêng theo contract |
| Không đóng body stream khi bỏ đọc | Lãng phí connection/resource | Close/cancel stream theo library |
| Cancel DB query nhưng quên transaction cleanup | Lock/connection có thể vẫn giữ | Rollback khi hợp lệ, giải phóng resources |
| Đặt deadline client 3s rồi để DB chạy 30s | Lãng phí và cascade failure | Remaining budget + local caps |
| Chỉ tin client error log | Không thấy commit phía server | Trace + operation status |
| Cho user hủy operation của tenant khác | Lỗi quyền nghiêm trọng | Authenticate + authorize cancel/status |

## 25. Bài tập tự kiểm tra

**Câu 1.** Người dùng bấm Hủy, JavaScript gọi `controller.abort()`. Có chắc server chưa tạo đơn không?

**Đáp án:** Không. Abort signal ở phía gọi không tự xác nhận backend chưa nhận hoặc chưa commit.

**Câu 2.** Java `CompletableFuture.orTimeout(3, SECONDS)` ném timeout. Có chắc tác vụ `supplyAsync` đã dừng không?

**Đáp án:** Không. Future có thể hoàn tất ngoại lệ trong khi task nền vẫn chạy.

**Câu 3.** Client đã nhận `201 Created` nhưng body JSON bị cắt sau khi hủy. Có nên POST lại đơn với key mới không?

**Đáp án:** Không tự động. Nên tra cứu bằng operation/resource ID hoặc idempotency contract để tránh trùng.

**Câu 4.** Server nhận `POST` đủ body, bắt đầu query DB, caller đóng TCP connection. Server có luôn nhận ngay `InterruptedException` không?

**Đáp án:** Không. Handler có thể chỉ biết lúc đọc/ghi network, hoặc khi framework truyền cancellation; JDBC query có thể tiếp tục.

**Câu 5.** HTTP/2 hủy một stream bằng `RST_STREAM`. Có bắt buộc đóng các stream khác cùng connection không?

**Đáp án:** Không. Một stream có thể hủy độc lập với các stream còn lại.

**Câu 6.** QUIC `STOP_SENDING` có phải HTTP `504 Gateway Timeout` không?

**Đáp án:** Không. Đây là tín hiệu của QUIC stream, không phải HTTP status.

**Câu 7.** Vì sao `Statement.cancel()` không bảo đảm transaction đã rollback?

**Đáp án:** Nó yêu cầu hủy statement theo driver/DB; transaction có lifecycle/commit riêng, kết quả hủy có thể không chắc chắn.

**Câu 8.** Payment đã commit ở t=1.0s. Cancel request tới ở t=1.2s. Server có nên báo payment `CANCELLED` không?

**Đáp án:** Không nếu cancellation không thể hoàn tác commit. Cần báo trạng thái thật `SUCCEEDED` hoặc quy trình refund/compensation riêng.

**Câu 9.** `POST /operations/op-1/cancel` trả `202 Accepted`. Có thể hiển thị “Đã hủy hoàn toàn” ngay không?

**Đáp án:** Không. `202` chỉ biểu thị đã chấp nhận yêu cầu xử lý; cần GET operation status hoặc xác nhận theo contract.

**Câu 10.** `GET /operations/op-1/cancel` có phù hợp safe semantics của GET nếu nó thực sự dừng job không?

**Đáp án:** Không. GET không nên có tác dụng thay đổi trạng thái do client chủ định. Dùng method có side effects phù hợp như POST theo contract.

**Câu 11.** Client hủy một subscription SSE. Job tạo event có nhất thiết bị hủy không?

**Đáp án:** Không. Đóng stream/subscriber khác với hủy job nghiệp vụ nền.

**Câu 12.** Proxy đã buffer toàn bộ POST body rồi browser ngắt kết nối. Backend có thể vẫn nhận request không?

**Đáp án:** Có. Proxy có thể đã forward hoặc tiếp tục upstream tùy cấu hình và thời điểm.

**Câu 13.** NGINX có `proxy_ignore_client_abort`. Giá trị `off` có tự rollback database của upstream không?

**Đáp án:** Không. Directive chỉ ảnh hưởng upstream exchange/connection theo NGINX; server/DB phải tự quản lý cancellation.

**Câu 14.** Java HttpClient `sendAsync` đã hoàn tất response trước khi caller gọi `cancel(true)`. Lệnh cancel có chắc thành công không?

**Đáp án:** Không. Completion và cancellation có race; cancel có thể trả `false` nếu future đã hoàn tất.

**Câu 15.** Tại sao không tạo UUID mới cho mỗi lần thử lại của một payment?

**Đáp án:** Một operation ID/idempotency key ổn định giúp server phát hiện các attempts của cùng ý định và ngăn side effect trùng theo hợp đồng.

**Câu 16.** Client bị timeout sau khi backend nhận request nhưng trước khi response. Có thể ghi `http_status=504` trong log client không?

**Đáp án:** Chỉ nếu thật sự nhận response 504 từ gateway/proxy. Local timeout không tự tạo HTTP status.

**Câu 17.** Một download bị cancel khi đã nhận 40% file. Có được rename `.part` thành file hoàn chỉnh không?

**Đáp án:** Không. Phải giữ incomplete state, có thể resume bằng Range/validator nếu contract hỗ trợ.

**Câu 18.** Server nhận cancel sau khi đã gọi PSP nhưng chưa có xác nhận. Nên đánh dấu `FAILED` ngay không?

**Đáp án:** Không. Outcome có thể `UNKNOWN`; cần query provider/reference, idempotency và reconciliation trước khi chốt.

**Câu 19.** Vì sao không chỉ đo latency của client mà bỏ log trạng thái DB/worker?

**Đáp án:** Caller ngừng chờ có thể xảy ra rất sớm so với commit. Không có server evidence sẽ không biết operation đã dừng hay tiếp tục.

**Câu 20.** Khác biệt giữa `CANCELLING` và `CANCELLED` là gì?

**Đáp án:** `CANCELLING` cho biết đã nhận ý định hủy nhưng chưa xác nhận kết quả. `CANCELLED` là trạng thái hủy đã được xác nhận theo contract.

## Ghi nhớ

- **Hủy chờ, hủy HTTP stream và hủy tác vụ nghiệp vụ là ba cấp độ khác nhau.** Client abort hoặc future cancellation không chứng minh server dừng.
- Server có thể **nhận đủ request, commit rồi mới phát hiện client đã rời đi** khi ghi response; `Broken pipe` có thể là hậu quả, không phải nguyên nhân.
- HTTP/1.1 connection close, HTTP/2 `RST_STREAM` và QUIC `RESET_STREAM`/`STOP_SENDING` là tín hiệu transport/stream, **không phải lệnh rollback** hay status `504`.
- Java `CompletableFuture.orTimeout` chỉ đổi kết quả chờ theo API; hủy thật cần **cooperative checkpoints, driver cancellation, deadline và cleanup**.
- Với tác vụ có side effects, cần **operation ID ổn định, idempotency, transaction boundary, state machine và reconciliation**. `UNKNOWN` và `CANCELLING` phải được giữ cho tới khi có bằng chứng trạng thái cuối.
- **API cancel nghiệp vụ** (ví dụ POST `/operations/{id}/cancel`) là một hợp đồng riêng; HTTP `202` cho cancel **không có nghĩa hủy đã hoàn tất**.
- Kết hợp **tracing client–proxy–server–DB**, log ai phát tín hiệu hủy, ai quan sát, side effect đã commit chưa và tài nguyên được giải phóng lúc nào.
- Với streaming/upload/download, hủy phải làm sạch **partial resources/subscriptions** và không biến dữ liệu chưa hoàn chỉnh thành kết quả thành công.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: safe/idempotent methods, 202, 408, 504](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing và connection lifecycle](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: RST_STREAM, GOAWAY, multiplexing](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9000 — QUIC Transport: RESET_STREAM, STOP_SENDING](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — AbortController.abort()](https://developer.mozilla.org/en-US/docs/Web/API/AbortController/abort)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [MDN — AbortSignal.any()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/any_static)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — Statement.cancel()](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html#cancel())
- [NGINX — proxy_ignore_client_abort](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_client_abort)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
