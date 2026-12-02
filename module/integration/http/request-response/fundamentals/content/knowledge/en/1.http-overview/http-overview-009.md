# HTTP đồng bộ ở cấp tương tác và bất đồng bộ ở cấp chương trình

## 1. Bức tranh tổng thể: có request–response, tại sao chương trình vẫn chạy bất đồng bộ?

Hãy hình dung khách hàng mở trang sản phẩm. Ứng dụng cần gọi `GET /v1/products/P-42`, nhận giá và số lượng tồn kho rồi mới hiển thị đúng thông tin. Xét về **phụ thuộc nghiệp vụ**, việc hiển thị cần kết quả của lời gọi: request được gửi đi, response được nhận, client diễn giải kết quả.

Tuy nhiên, ứng dụng không nhất thiết phải **giữ một thread đứng chờ** từ khi gửi request đến khi có kết quả. Java có thể dùng `HttpClient.sendAsync()` trả `CompletableFuture`; JavaScript có thể dùng `fetch()` trả `Promise`. Trong thời gian chờ mạng, chương trình có thể tiếp nhận sự kiện khác, thực hiện công việc khác hoặc xử lý những request khác.

Đó là hai khía cạnh khác nhau:

- **Ở cấp tương tác HTTP:** một request được ghép với response thuộc về request đó; nhiều thao tác cần response để quyết định bước nghiệp vụ kế tiếp. Ta thường mô tả đây là kiểu *hỏi–đáp* hoặc tương tác đồng bộ về mặt phụ thuộc kết quả.
- **Ở cấp chương trình:** bên gửi có thể chờ bằng lời gọi **blocking/synchronous** hoặc sử dụng **non-blocking/asynchronous API**, callback, future, promise hay event loop.

> **Không nên kết luận rằng “HTTP là giao thức blocking”.** HTTP định nghĩa ngữ nghĩa request–response, không bắt buộc thread của client phải chặn, và cũng hỗ trợ nhiều lượt tương tác đồng thời, streaming và các kiểu sử dụng bất đồng bộ. Cụm “HTTP đồng bộ ở cấp tương tác” ở đây chỉ sự phụ thuộc hỏi–đáp **trong một lời gọi thông thường**, không phải một giới hạn tuyệt đối của giao thức.

Bài thuộc chủ đề **Bức tranh tổng thể** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Ta dùng URL, method, status code, header, body, kết nối và phiên bản HTTP để giải thích hành trình request–response; sau đó liên hệ cache, redirect, content negotiation và lỗi truyền tải với cách lập trình đồng bộ/bất đồng bộ.

## 2. Tách bốn câu hỏi thường bị trộn lẫn

| Câu hỏi | Tầng xem xét | Ví dụ | Không có nghĩa là… |
|---|---|---|---|
| Client có cần kết quả của request để đi tiếp không? | **Luồng nghiệp vụ/tương tác** | Chờ kết quả kiểm tra đơn hàng trước khi hiện thông báo | Thread phải đứng chờ suốt thời gian đó |
| Lời gọi API có chặn thread hiện tại không? | **API lập trình** | Java `send()` chặn thread; `sendAsync()` trả future | Server bắt buộc xử lý đồng bộ hay bất đồng bộ |
| Server hoàn tất công việc ngay trong lượt gọi không? | **Cách xử lý nghiệp vụ phía server** | `201 Created` sau khi tạo đơn; `202 Accepted` khi đưa tác vụ vào hàng đợi | Client đã hay chưa dùng `await` |
| Có bao nhiêu request được truyền cùng lúc? | **Giao thức/kết nối** | HTTP/2 có nhiều stream trên một kết nối | Nhiều request là một giao dịch nghiệp vụ |

Những trường hợp sau đều có thể xảy ra:

1. Client gọi `send()` **blocking**, server xử lý ngay và trả `200`.
2. Client gọi `sendAsync()` **non-blocking**, server vẫn xử lý ngay và trả `200`.
3. Client gọi `send()` **blocking** để nhận `202` trong thời gian ngắn; công việc vẫn chạy nền ở server.
4. Client gọi `sendAsync()` để nhận `202`; sau đó tiếp tục hỏi trạng thái bằng các request khác.

Vì thế, **async trong mã client** và **async trong xử lý nghiệp vụ server** là hai lựa chọn **độc lập**.

## 3. Đọc một lời gọi HTTP ở cấp tương tác

Giả sử ứng dụng Java hoặc web đọc thông tin sản phẩm từ API giả định `https://api.shop.example`:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json

```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v8"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

Những thành phần này có ý nghĩa không phụ thuộc cách client chờ:

| Thành phần | Ý nghĩa |
|---|---|
| `GET` | Yêu cầu lấy representation của tài nguyên; method an toàn (*safe*) và idempotent theo ngữ nghĩa HTTP |
| `/v1/products/P-42?currency=VND` | Path xác định sản phẩm và query lựa chọn đơn vị giá theo hợp đồng |
| `Host` | Host đích ở HTTP/1.1 |
| `Accept: application/json` | Client muốn nhận representation JSON |
| `200 OK` | Server báo request đọc được xử lý thành công theo HTTP |
| `Content-Type` | Body response chứa JSON |
| `Cache-Control`/`ETag` | Chính sách tái sử dụng và validator của representation |
| JSON body | Dữ liệu nghiệp vụ mà ứng dụng phải parse/kiểm tra |

Các ví dụ văn bản HTTP/1.1 được **rút gọn**: thông điệp gửi thật phải có cách xác định độ dài và kết thúc body hợp lệ. Trên HTTP/2 và HTTP/3, các trường ngữ nghĩa tương đương được mã hóa thành frame/pseudo-header thay vì gửi request/status line dạng văn bản như trên.

**Lưu ý:** giá và tồn kho có thể thay đổi giữa hai request. Cùng URL, method và `Accept` không buộc server trả cùng JSON mọi lần. Stateless HTTP không hứa rằng server sẽ nhớ client từng nhận một mức giá cụ thể.

## 4. Hai trục thời gian: “chờ kết quả” và “chặn thread”

Xét một request mất một khoảng thời gian để mạng và server xử lý. Trên trục tương tác, cả hai cách lập trình đều có request được gửi và response quay lại:

```mermaid
sequenceDiagram
    autonumber
    participant A as Thread gọi send()
    participant H as HTTP stack
    participant S as Server
    A->>H: send(request)
    H->>S: HTTP GET
    Note over A: Thread gọi bị chặn trong lúc chờ
    S-->>H: HTTP 200 + JSON
    H-->>A: Trả HttpResponse
    Note over A: Chạy câu lệnh tiếp theo
```

Ở cách bất đồng bộ:

```mermaid
sequenceDiagram
    autonumber
    participant A as Thread khởi tạo
    participant H as HTTP stack
    participant S as Server
    participant K as Completion callback
    A->>H: sendAsync(request)
    H-->>A: Trả CompletableFuture ngay
    Note over A: Có thể làm việc khác
    H->>S: HTTP GET
    S-->>H: HTTP 200 + JSON
    H->>K: Hoàn tất future / gọi callback
    Note over K: Xử lý status và body
```

Ở cả hai sơ đồ, **server vẫn có thể thực hiện cùng một nghiệp vụ và trả cùng một response**. Khác biệt chủ yếu là cách client sử dụng tài nguyên thực thi trong lúc request đang tiến hành. Callback không nhất thiết chạy trên thread ban đầu; code phải lưu ý mô hình luồng và cập nhật UI đúng cách.

### Bảng so sánh

| Đặc điểm | Blocking | Non-blocking/asynchronous |
|---|---|---|
| Gọi HTTP từ mã Java | `client.send(request, handler)` | `client.sendAsync(request, handler)` |
| Kết quả tại thời điểm gọi | Phương thức chờ và trả `HttpResponse` hoặc ném lỗi | Trả `CompletableFuture<HttpResponse<...>>` trước khi exchange hoàn tất |
| Thread thực hiện lời gọi | Bị chặn trong thời gian chờ lời gọi | Có thể tiếp tục công việc sau khi khởi tạo |
| Cách nhận kết quả | Dòng lệnh sau `send()` | Callback/continuation hoặc chờ future sau đó |
| Dùng cho | Luồng ngắn, code tuần tự đơn giản, môi trường chấp nhận chờ | Nhiều I/O đồng thời, mô hình callback/reactive, tránh giữ thread chỉ để chờ |
| Tính đúng của HTTP | Không đổi | Không đổi |

**Async không tự làm server nhanh hơn.** Nó có thể giúp ứng dụng sử dụng thread hiệu quả hơn và tổ chức concurrency tốt hơn, nhưng độ trễ mạng, thời gian truy vấn và thời gian xử lý phía server vẫn tồn tại.

## 5. Ví dụ Java: `HttpClient.send()` chờ một response

Từ Java 11, `java.net.http.HttpClient` cho phép gửi request đồng bộ hoặc bất đồng bộ. Đoạn mã sau chỉ dùng thư viện chuẩn:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class BlockingProductRequest {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.shop.example/v1/products/P-42?currency=VND"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        System.out.println("1. Trước khi gửi");
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println("2. Đã nhận response: HTTP " + response.statusCode());

        if (response.statusCode() == 200) {
            System.out.println("Body: " + response.body());
        } else {
            System.out.println("Xử lý lỗi theo hợp đồng API");
        }
    }
}
```

Ở ví dụ này, luồng thực thi `main` chờ `send()` kết thúc trước khi in dòng thứ hai. Với `BodyHandlers.ofString()`, Java nhận và tạo body dạng chuỗi trước khi trả `HttpResponse<String>` cho lời gọi.

Phân biệt:

- Server trả `404`/`503`: thông thường `send()` **vẫn trả** `HttpResponse` có `statusCode()` tương ứng.
- DNS, TLS, ngắt kết nối, timeout hoặc hủy lời gọi: có thể **ném exception**, không có response HTTP để đọc.
- `request.timeout(...)` giới hạn thời gian thực thi lời gọi theo API, nhưng timeout **không chứng minh** server chưa xử lý request.

Đây là một đoạn mã chạy với Java 11+, nhưng tên miền `api.shop.example` là địa chỉ dành cho minh họa, **không phải một API hoạt động thật**. Khi triển khai thực tế cần cấu hình endpoint được cấp phép, xử lý ngoại lệ và parse/validate schema JSON.

## 6. Ví dụ Java: `sendAsync()` trả future, không chặn ngay thread gọi

Với cùng URL và cùng method, ta đổi cách viết mã:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class AsyncProductRequest {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        CompletableFuture<Void> completed = client
            .sendAsync(request, HttpResponse.BodyHandlers.ofString())
            .thenAccept(response -> {
                if (response.statusCode() == 200) {
                    System.out.println("JSON: " + response.body());
                } else {
                    System.out.println("HTTP " + response.statusCode());
                }
            })
            .exceptionally(error -> {
                System.err.println("Không hoàn tất request: " + error);
                return null;
            });

        System.out.println("Có thể xử lý công việc khác trong lúc chờ HTTP");
        completed.join(); // Chỉ để chương trình CLI chưa kết thúc trước callback.
    }
}
```

Phân tích:

1. `sendAsync()` bắt đầu một HTTP exchange và trả `CompletableFuture`.
2. `thenAccept(...)` chạy khi future có response thành công ở cấp lời gọi API, **kể cả status HTTP là `404`**, nên callback vẫn phải kiểm tra status.
3. `exceptionally(...)` xử lý việc future hoàn tất ngoại lệ, ví dụ mất kết nối hoặc timeout.
4. `completed.join()` ở cuối **có chặn thread `main`**; chỉ được dùng ở đây để giữ chương trình dòng lệnh đủ lâu cho ví dụ. Nếu gọi `join()` ngay sau `sendAsync()` trong một luồng yêu cầu phải non-blocking, có thể làm mất lợi ích non-blocking của thiết kế.

**Khi dùng callback, không giả định callback chạy trên thread UI hoặc trên thread đã khởi tạo request.** Với GUI, cần đưa việc cập nhật giao diện về đúng thread theo quy tắc framework; với ứng dụng server cần tránh chặn event-loop bằng I/O đồng bộ trong callback.

Một `CompletableFuture` cũng không phải “kết quả đã sẵn có”: nó đại diện cho **kết quả sẽ có hoặc lỗi sẽ được ghi nhận**. Code có thể kết hợp nhiều future hoặc đăng ký công việc tiếp nối mà chưa cần chờ ngay.

## 7. Hai request độc lập: tuần tự và song song

Một trang cần thông tin sản phẩm và phí vận chuyển. Nếu hai lời gọi **không phụ thuộc dữ liệu của nhau**, gửi tuần tự có thể kéo dài tổng thời gian chờ:

```mermaid
sequenceDiagram
    participant C as Client tuần tự
    participant P as API sản phẩm
    participant F as API phí vận chuyển
    C->>P: GET /products/P-42
    P-->>C: 200 + sản phẩm
    C->>F: GET /shipping/quote
    F-->>C: 200 + phí
    Note over C: Bây giờ mới có cả hai kết quả
```

Với cách khởi tạo song song:

```mermaid
sequenceDiagram
    participant C as Client bất đồng bộ
    participant P as API sản phẩm
    participant F as API phí vận chuyển
    C->>P: GET /products/P-42
    C->>F: GET /shipping/quote
    F-->>C: 200 + phí
    P-->>C: 200 + sản phẩm
    Note over C: Ghép cả hai response khi đã hoàn tất
```

Đối với hai I/O độc lập, tổng thời gian chờ song song có thể gần với thời gian của lời gọi chậm nhất thay vì cộng hai thời gian. Đây chỉ là **lợi ích tiềm năng**: kết nối, giới hạn server, băng thông, connection pool và tải thực tế có thể làm kết quả khác đi. Nếu lời gọi B cần ID được sinh ra từ A, không thể gửi B trước khi nhận A.

Trong Java, có thể kết hợp hai future:

```java
var productFuture = client.sendAsync(
    productRequest, HttpResponse.BodyHandlers.ofString());
var shippingFuture = client.sendAsync(
    shippingRequest, HttpResponse.BodyHandlers.ofString());

var combined = productFuture.thenCombine(shippingFuture,
    (productResponse, shippingResponse) -> {
        if (productResponse.statusCode() != 200 ||
            shippingResponse.statusCode() != 200) {
            throw new IllegalStateException("Một API trả lỗi HTTP");
        }
        return productResponse.body() + "\n" + shippingResponse.body();
    });

combined.thenAccept(System.out::println);
```

Đoạn mã là **mảnh ghép minh họa**, giả sử đã có `client`, `productRequest` và `shippingRequest`. Nó tập trung vào `thenCombine`, chưa có exception handler cuối chuỗi, giới hạn đồng thời hay parse dữ liệu. Khi một request lỗi, cần thiết kế hành vi giảm cấp, thông báo một phần kết quả hoặc thất bại toàn bộ tùy nghiệp vụ.

## 8. JavaScript `fetch()` và `async/await`: cú pháp tuần tự, thực thi không khóa giao diện

Trong browser, `fetch()` trả một `Promise<Response>`. Lời gọi sau diễn đạt dễ đọc nhờ `await`:

```javascript
async function loadProduct() {
  const response = await fetch("/api/v1/products/P-42", {
    method: "GET",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const product = await response.json();
  return product;
}

async function showProduct() {
  const label = document.querySelector("#product-state");
  label.textContent = "Đang tải...";
  try {
    const product = await loadProduct();
    label.textContent = "Giá: " + product.price + " VND";
  } catch (error) {
    label.textContent = "Không thể tải sản phẩm";
    console.error(error);
  }
}
```

Giải thích hai mức “chờ”:

- `await fetch(...)` **tạm dừng phần tiếp theo của async function đó**, không khóa toàn bộ event loop của browser. Browser vẫn có thể xử lý sự kiện và vẽ giao diện.
- Khi Promise của `fetch` hoàn tất thành công, client nhận đối tượng `Response`; body có thể vẫn cần đọc. `await response.json()` tiếp tục chờ bất đồng bộ để đọc và parse JSON.
- `fetch()` **không tự reject chỉ vì HTTP `404` hoặc `503`**; phải kiểm tra `response.ok` hoặc `status`. Mất kết nối, một số lỗi bảo mật/CORS hoặc yêu cầu bị hủy có thể khiến Promise reject.
- Cú pháp `await` trông giống mã tuần tự nhưng cơ chế chờ khác lời gọi chặn thread như Java `send()`.

Nếu hai lời gọi độc lập, browser có thể dùng `Promise.all(...)`:

```javascript
const [productResponse, shippingResponse] = await Promise.all([
  fetch("/api/v1/products/P-42"),
  fetch("/api/v1/shipping/quote?sku=P-42")
]);

if (!productResponse.ok || !shippingResponse.ok) {
  throw new Error("Ít nhất một request trả lỗi HTTP");
}
const [product, shipping] = await Promise.all([
  productResponse.json(),
  shippingResponse.json()
]);
```

Đây là ví dụ đặt trong một `async function`. `Promise.all` reject nếu một Promise reject, nhưng **không tự hủy các request khác**; đối với lỗi status HTTP, các Promise `fetch` vẫn có thể resolve và code phải kiểm tra status như trên.

## 9. Cách server xử lý: đồng bộ trong nghiệp vụ không đồng nghĩa phải chặn thread

Ở phía server, có ít nhất hai cách hoàn thành một lời gọi đọc sản phẩm:

**Xử lý trực tiếp rồi trả kết quả:**

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: GET /products/P-42
    S->>D: Đọc dữ liệu sản phẩm
    D-->>S: Trả bản ghi
    S-->>C: 200 OK + JSON
```

Server có thể viết controller với code blocking hoặc dùng các API non-blocking để chờ database. Cả hai vẫn trả `200` sau khi có dữ liệu. **API async phía server giúp tránh giữ một số thread chỉ để chờ I/O**, nhưng không thay đổi status, JSON hoặc hợp đồng API mà client nhìn thấy.

Trong ứng dụng Java, có thể gặp:

| Mô hình server | Cách thường dùng | Cần chú ý |
|---|---|---|
| Thread-per-request và I/O blocking | Servlet hoặc controller gọi JDBC blocking | Dễ theo dõi theo luồng; phải quản lý số thread và giới hạn tài nguyên |
| Xử lý request async | Servlet async, `DeferredResult`, `CompletableFuture` | Tách lifetime request khỏi việc một thread đứng chờ, nhưng vẫn phải hoàn tất response đúng lúc |
| Reactive/non-blocking | Reactor/Netty, Spring WebFlux khi dùng stack phù hợp | Tránh blocking trên event-loop; cần thiết kế backpressure và xử lý lỗi |
| Virtual threads (Java hiện đại) | Code blocking theo luồng ảo | Có thể đơn giản hóa code chờ I/O với số lượng lớn tác vụ, nhưng không làm database hay mạng nhanh hơn |

**Bất đồng bộ không phải công cụ tăng tốc công việc CPU-bound**. Một phép tính nặng vẫn tiêu tốn CPU; async chủ yếu hữu ích khi công việc phải **chờ I/O** hoặc khi cần tổ chức nhiều tác vụ độc lập. Nếu gọi JDBC blocking trên event-loop vốn kỳ vọng non-blocking, độ trễ của toàn bộ hệ thống có thể tăng dù controller khai báo kiểu reactive.

## 10. Tác vụ dài: `202 Accepted` là bất đồng bộ ở cấp nghiệp vụ

Hãy chuyển từ tra cứu sản phẩm sang **xuất báo cáo**. Báo cáo có thể mất hàng phút. Nếu client cần một HTTP response trong thời gian ngắn, server có thể nhận yêu cầu, tạo một công việc nền, rồi trả ngay:

```http
POST /v1/reports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"month":"2026-11","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/J-42
Cache-Control: no-store

{"jobId":"J-42","status":"queued"}
```

Client có thể hỏi tiếp bằng **một request mới**:

```http
GET /v1/jobs/J-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"J-42","status":"running"}
```

Sau đó, cùng endpoint có thể trả `status=completed` cùng URI kết quả. Đây là **polling**: nhiều request–response độc lập được dùng để quan sát một tác vụ kéo dài. Việc dùng `Location` và schema `jobId` ở response `202` là **hợp đồng API giả định**, không phải bảo đảm rằng mọi `202` đều phải có những trường đó.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as API báo cáo
    participant Q as Hàng đợi / worker
    C->>A: POST /reports
    A->>Q: Ghi nhận job J-42
    A-->>C: 202 Accepted + jobId
    Note over Q: Xử lý nền
    C->>A: GET /jobs/J-42
    A-->>C: 200 + running
    Q-->>A: Job hoàn tất
    C->>A: GET /jobs/J-42
    A-->>C: 200 + completed và URI kết quả
```

**`202 Accepted` chỉ cho biết request đã được chấp nhận để xử lý, chưa bảo đảm báo cáo sẽ thành công.** API cần định nghĩa các trạng thái `queued`, `running`, `completed`, `failed`; chính sách hết hạn và cách lấy kết quả. Polling phải có khoảng cách hợp lý, giới hạn thời gian và tôn trọng `Retry-After` khi server cung cấp.

### Hai loại “async” khi gặp `202`

- Client có thể **blocking** chờ response `202` bằng Java `send()`; server vẫn chạy job nền.
- Client có thể **non-blocking** dùng `sendAsync()` nhận `202`; server cũng chạy job nền.
- Sau khi nhận `202`, cả hai kiểu client cần cách theo dõi trạng thái công việc **nếu nghiệp vụ cần biết kết quả cuối**.

Nhìn riêng vào method Java hoặc riêng vào status HTTP là **không đủ** để kết luận toàn bộ quy trình đang đồng bộ hay bất đồng bộ.

## 11. Polling, webhook, SSE và WebSocket: các lựa chọn nhận kết quả sau

Không phải công việc dài nào cũng nên yêu cầu client hỏi liên tục. Một số phương án:

| Cơ chế | Ai chủ động truyền thông tin sau khi tạo job? | Phù hợp khi | Điểm cần cân nhắc |
|---|---|---|---|
| **Polling** | Client gửi `GET` định kỳ | API đơn giản, ít công việc dài | Độ trễ phát hiện kết quả và số request dư |
| **Long polling** | Client gửi request, server trì hoãn response cho tới khi có cập nhật hoặc timeout | Muốn giảm số lần hỏi khi ít sự kiện | Quản lý nhiều request tồn tại lâu, giới hạn timeout |
| **Webhook** | Server gọi HTTP endpoint do bên nhận đăng ký khi có sự kiện | Tích hợp backend-to-backend | Xác thực webhook, retry, xử lý trùng, thứ tự sự kiện |
| **Server-Sent Events (SSE)** | Server đẩy các event theo một HTTP response streaming | Cập nhật một chiều server → browser | Kết nối dài, proxy timeout, resume, buffer và hạ tầng |
| **WebSocket** | Hai phía trao đổi thông điệp trên kết nối WebSocket | Tương tác hai chiều liên tục | Kết nối dài, xác thực, heartbeats, scale và delivery semantics |

SSE dùng luồng response HTTP theo media type `text/event-stream`; có thể gửi nhiều sự kiện trong **một response streaming**. WebSocket là giao thức trao đổi riêng sau khi thiết lập qua cơ chế phù hợp, không đơn giản là một JSON HTTP response có nhiều body.

Các lựa chọn này cho thấy: **HTTP không bị giới hạn ở việc gửi một request rồi buộc thread phải chặn đến khi nhận toàn bộ JSON**. Với streaming, client có thể xử lý từng phần body trước khi response kết thúc. Với webhook, mỗi thông báo callback lại là một request–response riêng trong đó vai trò client/server có thể đảo chiều.

## 12. HTTP/1.1, HTTP/2, HTTP/3 và concurrency ở tầng truyền tải

Phiên bản HTTP thay đổi cách biểu diễn và truyền thông điệp, **không ép chương trình phải dùng blocking hoặc async**.

| Phiên bản | Cách truyền tải thường gặp | Hệ quả với request đồng thời |
|---|---|---|
| **HTTP/1.1** | Thông điệp văn bản trên TCP, HTTPS thêm TLS; kết nối có thể tái sử dụng | Nhiều client thường mở nhiều kết nối để tạo concurrency; pipelining có hạn chế và ít được dùng |
| **HTTP/2** | Frame nhị phân, các stream được multiplex trên một TCP connection | Nhiều request–response có thể đang diễn ra đồng thời, mỗi stream có ID riêng |
| **HTTP/3** | QUIC trên UDP với TLS 1.3 tích hợp, nhiều stream | Mất gói ở một stream không buộc các stream khác chờ retransmission theo cơ chế head-of-line blocking của TCP |

**Một kết nối không phải một request**. Với HTTP/2, client có thể đang đợi response A nhưng cũng đã gửi request B trên cùng kết nối; response của hai stream có thể tiến triển xen kẽ. Với HTTP/1.1, một thư viện cũng có thể đạt concurrency bằng nhiều kết nối.

Khi bạn dùng Java `sendAsync()` hoặc JavaScript `Promise.all`, HTTP client thực tế có thể tái sử dụng kết nối, tạo thêm kết nối hay multiplex tùy phiên bản và chính sách. **Không đồng nhất “async” với “HTTP/2”**: Java `sendAsync()` có thể chạy trên HTTP/1.1 và HTTP/2; HTTP/2 có thể được sử dụng bởi chương trình đang gọi `send()` blocking.

### Giới hạn thực tế của concurrency

Không gửi vô hạn request chỉ vì API cho phép async. Hạn chế có thể đến từ pool kết nối, giới hạn stream, thread/event-loop, CPU, database, rate limit và downstream. Nên có giới hạn đồng thời, hàng đợi hợp lý, backpressure hoặc semaphore tùy mô hình, đồng thời đo độ trễ và tỷ lệ lỗi dưới tải thực.

## 13. Cache và redirect: một thao tác của client không phải một lần tới origin

Khi client gọi `GET`, browser, proxy hoặc CDN có thể có bản dữ liệu sẵn. Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v8"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

Nếu bản cache còn fresh, lời gọi API ở cấp chương trình có thể hoàn tất mà không cần gửi một request mới đến origin. Khi cần xác thực lại, client/cache có thể gửi:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v8"

```

Với representation còn khớp, server có thể trả `304 Not Modified`, không có response body; cache dùng lại bản lưu. `no-cache` cho phép lưu nhưng yêu cầu xác thực lại trước khi tái sử dụng, còn `no-store` yêu cầu không lưu. Việc cache cung cấp dữ liệu không làm thay đổi tính blocking hay non-blocking của API lập trình.

Một redirect cũng có thể khiến thư viện thực hiện **hơn một HTTP request** cho một lần gọi ở cấp chương trình:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

`307` và `308` giữ method/body khi client theo chuyển hướng; `303` thường hướng client dùng `GET`; `304` không phải redirect. Khi xử lý redirect với credential hoặc `POST`, phải hiểu thư viện có tự theo `Location`, có giữ method/body, có gửi header nhạy cảm sang origin khác và có nguy cơ xử lý trùng hay không.

**Không suy ra độ trễ của một `sendAsync()` chỉ là thời gian xử lý endpoint cuối**: nó có thể gồm DNS, kết nối, TLS, gateway, redirect, cache validation và đọc response body.

## 14. Content negotiation và body: nhận response chưa chắc đã xử lý xong dữ liệu

Request có thể gửi:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

Server có thể chọn representation JSON theo ngôn ngữ, có thể nén body, rồi khai báo `Content-Type`, `Content-Language`, `Content-Encoding` và `Vary` phù hợp. Client cần phân biệt:

- **`Accept`:** media type client chấp nhận trong response.
- **`Content-Type`:** media type body của chính thông điệp được gửi.
- **`Accept-Encoding`/`Content-Encoding`:** content coding chấp nhận được/đã áp dụng, chẳng hạn nén.
- **`Vary`:** cho cache biết những request headers làm thay đổi cách chọn representation.

Khi dùng `fetch()`, nhận `Response` sau `await fetch(...)` **không có nghĩa body đã được parse**; `await response.json()` là bước tiếp theo có thể thất bại do body rỗng, không phải JSON hoặc bị ngắt trong khi đọc. Trong Java, `BodyHandlers.ofString()` tạo chuỗi body theo cơ chế đã chọn; sử dụng `BodyHandlers.ofInputStream()` hoặc handler streaming đòi ứng dụng tự quản lý việc đọc và đóng stream đúng cách.

Một response `204 No Content` không có body; `304 Not Modified` cũng không có body. Client không nên gọi parse JSON cho hai status này. Nếu media type client yêu cầu không có representation phù hợp, `406 Not Acceptable` có thể được trả; nếu request body dùng media type server không hỗ trợ, có thể nhận `415 Unsupported Media Type`.

## 15. Timeout: chờ bất đồng bộ không xóa rủi ro của mạng

Lời gọi blocking lẫn async đều có thể gặp:

| Sự cố | Có HTTP response không? | Cần xử lý |
|---|---|---|
| DNS không phân giải hoặc TLS handshake thất bại | Thường **không** | Xử lý lỗi kết nối/bảo mật; không tự gán status HTTP |
| Client hết thời gian chờ trước khi nhận response | Có thể **không** | Không biết chắc server đã xử lý đến đâu |
| Server trả `404` hoặc `409` | **Có** | Đọc status và schema lỗi nghiệp vụ |
| Server/gateway trả `503` | **Có** | Tạm không sẵn sàng; cân nhắc chính sách thử lại |
| Gateway trả `504 Gateway Timeout` | **Có** | Gateway hết thời gian chờ upstream; trạng thái nghiệp vụ upstream có thể mơ hồ |
| Body bị ngắt trong lúc đang đọc | Có thể đã nhận headers, nhưng body không hoàn chỉnh | Xử lý lỗi đọc/parse; không coi dữ liệu thiếu là kết quả hợp lệ |

**Timeout phía client không phải HTTP status code.** Java có thể nhận exception, JavaScript Promise có thể reject; trong trường hợp đó không nhất thiết tồn tại `Response`/`HttpResponse`. Một thư viện hủy request cũng không đảm bảo đã hủy được thao tác ở server.

### JavaScript hủy chờ bằng `AbortController`

```javascript
async function loadProductWithTimeout() {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch("/api/v1/products/P-42", {
      signal: controller.signal,
      headers: { Accept: "application/json" }
    });
    if (!response.ok) throw new Error("HTTP " + response.status);
    return await response.json();
  } finally {
    clearTimeout(timeoutId);
  }
}
```

Ví dụ trên dùng bộ hẹn giờ 5 giây để gọi `controller.abort()` nếu thao tác chưa hoàn tất, rồi dọn bộ hẹn giờ ở `finally`. Trong môi trường hỗ trợ, `AbortSignal.timeout(5000)` cũng là một lựa chọn ngắn gọn. Đây là giới hạn chờ phía client, **không phải status HTTP**; việc abort hoặc bỏ đợi không chứng minh server chưa thay đổi dữ liệu.

## 16. Retry và idempotency: async không làm POST an toàn hơn

Giả sử khách mua hai cuốn sổ:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-intent-501

{"sku":"P-42","quantity":2}
```

Server đã tạo đơn `O-501`, nhưng response `201 Created` bị mất:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order API
    C->>S: POST /v1/orders + Idempotency-Key
    Note over S: Đã ghi đơn O-501
    S--xC: Response 201 bị mất
    Note over C: Future thất bại / await ném lỗi / send timeout
    C->>S: Tra cứu trạng thái theo ID/khóa nếu API hỗ trợ
    S-->>C: Trả kết quả đã có
```

Điều **không thay đổi** dù client dùng blocking, future hay Promise: nó **không thể chắc chắn** request đã hay chưa được thực thi chỉ từ việc không nhận được response. Gửi lại `POST` có thể tạo hai đơn nếu server không có cơ chế khử trùng lặp.

Các nguyên tắc:

1. `GET`, `HEAD`, `PUT`, `DELETE` có ngữ nghĩa idempotent ở cấp method HTTP; `POST` và `PATCH` **không được bảo đảm idempotent mặc định**.
2. `Idempotency-Key` trong ví dụ là quy ước **theo hợp đồng API**. Chỉ có hiệu lực khi server thực sự lưu/đối chiếu khóa và payload, quy định phạm vi cũng như thời gian hiệu lực.
3. Với thao tác thay đổi trạng thái, ưu tiên **tra cứu trạng thái** hoặc dùng chính sách gửi lại an toàn đã được server công bố.
4. Khi retry, giới hạn số lần, dùng backoff/jitter và tôn trọng `Retry-After` nếu phù hợp để tránh dồn tải.
5. Không dùng lại cùng idempotency key cho **hai ý định đặt hàng khác nhau**.

Async giúp tổ chức công việc trong lúc chờ; nó **không tự cung cấp exactly-once semantics** cho đặt hàng, thanh toán hay giữ chỗ.

## 17. Lần theo hành trình với Developer Tools, curl và log

### Quan sát browser

Trong Developer Tools → **Network**, hãy mở trang sản phẩm và xem:

1. **Request URL/Method:** `GET /v1/products/P-42` hoặc `POST /v1/orders` có thực sự được gửi?
2. **Timing:** chờ kết nối, gửi request, đợi response, tải body; có cache hit hay request chậm bất thường không?
3. **Status:** `200`/`201`/`202` hay `4xx/5xx`; có mất kết nối trước khi có status?
4. **Headers:** `Accept`, `Content-Type`, `Cache-Control`, `Location`, `ETag`, `Vary`, `Retry-After`.
5. **Payload/Response:** body đã gửi và body đã nhận có đúng schema không?
6. **Waterfall:** hai request đang chờ nhau vì code tuần tự hay thực sự chạy đồng thời?

Chỉ quan sát waterfall **chưa đủ chứng minh** server dùng thread blocking hay reactive: những lựa chọn đó nằm bên trong server. Cần log/metrics/tracing phía server để phân tích.

### Quan sát bằng curl

Các lệnh chỉ minh họa; `api.shop.example` không phải API hoạt động:

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

`-i` cho thấy response status, headers và body. Muốn xem kết nối và thời gian:

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` có thể hiển thị thông tin về TLS, phiên bản HTTP và header. Khi dùng token/cookie thật, **che thông tin bí mật** trước khi chia sẻ output.

Đối với tác vụ nền:

```bash
curl -i 'https://api.shop.example/v1/jobs/J-42' \
  -H 'Accept: application/json'
```

Hãy so sánh `status` của công việc trong **JSON body** với `status code` của HTTP. Một request `GET /jobs/J-42` có thể trả HTTP `200` nhưng body nói `"status":"running"`. HTTP request đã thành công; công việc nghiệp vụ **chưa hoàn tất**.

### Log và tracing trong ứng dụng async

Một request của người dùng có thể mở ra nhiều request phụ. Sử dụng request ID/trace context (ví dụ `traceparent` theo hệ sinh thái đang dùng) để liên kết các sự kiện khởi tạo, gửi, nhận response và xử lý callback. Khi code chạy qua nhiều thread hoặc callback, ngữ cảnh log dựa vào `ThreadLocal` không phải lúc nào cũng tự đi theo: cần cơ chế truyền context phù hợp.

Không ghi nguyên Bearer token, cookie, mật khẩu hoặc dữ liệu thanh toán vào log. Khi đo độ trễ, tách thời gian queue, kết nối/TLS, chờ upstream, đọc body và xử lý ứng dụng để tìm đúng nút thắt.

## 18. Chọn mô hình theo yêu cầu, không chỉ theo từ “async”

| Nhu cầu | Cách triển khai nên cân nhắc | Giải thích |
|---|---|---|
| Công cụ CLI gọi một API rồi in kết quả | Blocking `send()` có thể đủ | Dễ đọc, ít công việc đồng thời |
| Backend cần gọi nhiều dịch vụ độc lập | `sendAsync()`, future composition hoặc mô hình non-blocking phù hợp | Có thể giảm thời gian chờ tuần tự và số thread đứng chờ |
| Frontend không được đứng giao diện khi gọi API | `fetch()` + `async/await` | Đợi bất đồng bộ trong handler, vẫn xử lý sự kiện khác |
| Server trả kết quả nhanh cho tác vụ xử lý nặng/lâu | `202 Accepted` + job ID + polling/webhook | Tách lifetime tác vụ khỏi một HTTP request |
| Cập nhật tiến độ liên tục từ server | SSE hoặc streaming; WebSocket nếu cần hai chiều | Xem xét thời gian giữ kết nối và hạ tầng |
| API có thao tác ghi không thể tạo trùng | Chống lặp và xác minh kết quả ở server | Không giải quyết được chỉ bằng cách chuyển sang async |
| Hệ thống chịu tải cao | Giới hạn concurrency, timeout, backpressure, đo tải | Async không cho phép tài nguyên vô hạn |

Một lựa chọn kỹ thuật tốt cần trả lời **ai chờ kết quả**, **thread nào đang chờ**, **server đã hoàn tất nghiệp vụ hay mới tiếp nhận** và **nếu mất response thì xử lý như thế nào**.

## 19. Bài tập tình huống có đáp án gợi ý

### Bài 1 — Java blocking hay tương tác đồng bộ?

Java gọi `HttpClient.sendAsync()` rồi đăng ký `thenAccept(...)` để cập nhật cache nội bộ khi nhận `200`. HTTP còn là request–response không?

**Gợi ý:** Có. Lượt HTTP vẫn gồm request và response; khác biệt là thread gọi không phải chờ bằng `send()`. Callback xử lý kết quả sau khi future hoàn tất.

### Bài 2 — đặt `join()` ngay sau `sendAsync()`

Một lập trình viên viết `client.sendAsync(...).join()` trong hàm cần xử lý hàng nghìn request đồng thời và nói “đã async hoàn toàn”.

**Gợi ý:** Chưa hẳn. `sendAsync()` trả future, nhưng `join()` chặn thread gọi cho tới khi future hoàn tất. Cần cân nhắc continuation/composition hoặc mô hình chờ phù hợp.

### Bài 3 — `await` có khóa browser không?

Một handler gọi `await fetch(...)` để tải sản phẩm. Browser có thể tiếp tục nhận click và render trong lúc chờ không?

**Gợi ý:** Có, miễn không có công việc CPU đồng bộ nặng chiếm event loop. `await` tạm dừng phần còn lại của async function, không khóa toàn bộ browser.

### Bài 4 — `202 Accepted`

Client dùng Java `send()` nhận `202` và `jobId=J-42`. Báo cáo đã sẵn sàng tải chưa?

**Gợi ý:** Chưa chắc. `202` chỉ nói server đã chấp nhận xử lý; cần tra cứu trạng thái hoặc nhận callback theo hợp đồng. Client dùng blocking API không làm job nền trở thành xử lý đồng bộ.

### Bài 5 — hai lời gọi chạy song song

Client cần giá sản phẩm và phí vận chuyển. Nếu phí phụ thuộc vào trọng lượng chỉ có trong response sản phẩm, có thể gửi cả hai request đồng thời không?

**Gợi ý:** Không thể gửi request tính phí **đúng dữ liệu** trước khi biết trọng lượng, trừ khi client đã có thông tin đáng tin cậy từ nguồn khác. Phải xét phụ thuộc nghiệp vụ chứ không chỉ công cụ `Promise.all`.

### Bài 6 — có HTTP response không?

Lời gọi `sendAsync()` hoàn tất ngoại lệ vì TLS certificate không hợp lệ. Chương trình có thể xử lý `statusCode()==500` không?

**Gợi ý:** Không, vì có thể chưa hình thành HTTP response. Cần xử lý exception TLS/kết nối. `500` chỉ tồn tại khi server đã gửi HTTP response có status đó.

### Bài 7 — `fetch()` và `404`

Browser dùng `fetch()` và server trả `404 Not Found`. Promise có mặc định reject vì `404` không?

**Gợi ý:** Không. `fetch()` thường resolve thành `Response` khi đã nhận HTTP response. Code phải kiểm tra `response.ok` hoặc `response.status`.

### Bài 8 — mất response khi tạo đơn

Client dùng `sendAsync()` tạo đơn, server đã ghi đơn nhưng response `201` bị mất. Có thể đổi sang `send()` để hết rủi ro tạo trùng không?

**Gợi ý:** Không. Blocking hay non-blocking không thay đổi sự mơ hồ khi mất response. Phải có cơ chế tra cứu trạng thái hoặc idempotency ở server.

### Bài 9 — multiplexing

Hai request HTTP/2 chạy đồng thời trên cùng một TCP connection. Điều đó có nghĩa hai request là một giao dịch nghiệp vụ hay cùng một response không?

**Gợi ý:** Không. Chúng là các stream/request–response riêng. HTTP/2 multiplexing thuộc tầng truyền tải thông điệp, không tự tạo transaction.

### Bài 10 — cache và `304`

Ứng dụng nhận lại dữ liệu đã cache sau một lần kiểm tra `If-None-Match`, còn origin trả `304` không body. Client có nên cố parse JSON từ body `304` không?

**Gợi ý:** Không. `304` xác thực bản cache đã có, không mang body mới. Browser/HTTP cache có thể xử lý lớp này trước khi trả representation cho ứng dụng.

## 20. Checklist trước khi chọn blocking, non-blocking hoặc job nền

1. **Xác định bước phụ thuộc kết quả:** người dùng cần response ngay hay có thể nhận mã tác vụ để kiểm tra sau?
2. **Xác định thread và event loop:** lời gọi hiện tại có chặn thread không? Có đang gọi `join()`, JDBC blocking hay code CPU nặng ở nơi phải non-blocking không?
3. **Phân tích concurrency:** những API nào độc lập để gọi song song, API nào phải thực hiện theo thứ tự?
4. **Đọc hợp đồng HTTP:** method, URL, `Accept`/`Content-Type`, status, body và mã lỗi đã được xử lý đúng chưa?
5. **Kiểm tra response dài/streaming:** body đến một lần, theo từng chunk hay là event stream? Có giới hạn bộ nhớ và thời gian không?
6. **Chọn giao thức/kết nối phù hợp:** HTTP/1.1–3 có ảnh hưởng tới multiplexing, pool và timeout nhưng không tự quyết định mô hình lập trình?
7. **Xử lý cache/redirect:** response có thể đến từ cache hoặc qua nhiều URL; credential và method/body có được bảo vệ khi redirect không?
8. **Phân biệt lỗi HTTP và lỗi truyền tải:** có status `4xx/5xx` hay hoàn toàn không có response?
9. **Thiết kế retry an toàn:** `POST` tạo đơn có khóa chống lặp, trạng thái để tra cứu và giới hạn retry không?
10. **Đảm bảo quan sát được:** có trace/request ID, timing, giới hạn concurrency và log đã che bí mật không?

**Điểm cần ghi nhớ:** request–response của HTTP mô tả **mối quan hệ giữa thông điệp yêu cầu và thông điệp phản hồi**; còn blocking/non-blocking mô tả **cách chương trình tổ chức việc chờ và xử lý kết quả**. Java `sendAsync()`, JavaScript `fetch()` hay HTTP/2 multiplexing không tự biến một nghiệp vụ thành job nền. Ngược lại, HTTP `202 Accepted` có thể tách công việc dài khỏi thời gian chờ request, bất kể client dùng `send()` hay `sendAsync()`. Hiểu rõ các lớp này giúp xây dựng tích hợp HTTP có độ trễ hợp lý, sử dụng tài nguyên hiệu quả, đọc đúng status/header/body và an toàn trước cache, redirect, timeout cùng các lần retry.
