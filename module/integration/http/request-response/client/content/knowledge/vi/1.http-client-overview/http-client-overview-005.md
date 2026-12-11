# Phân biệt lời gọi thành công ở tầng mạng, HTTP và nghiệp vụ

## 1. Vì sao một lời gọi HTTP có thể “thành công” mà công việc vẫn thất bại?

Khi xây dựng HTTP client cho ứng dụng tích hợp dịch vụ, câu “API gọi thành công” chưa đủ chính xác. Một request có thể đến được máy chủ, nhận HTTP `200 OK` nhưng giao dịch bị từ chối; ngược lại, nhận `409 Conflict` vẫn có nghĩa là client đã giao tiếp với máy chủ và nhận được một quyết định rõ ràng. Nếu chỉ kiểm tra “có exception hay không” hoặc “status code có phải 200 không”, hệ thống dễ ghi nhận sai kết quả, retry nhầm và tạo giao dịch trùng.

Trong phạm vi **Tổng quan HTTP client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, bài này đặt nền tảng cho việc thiết kế HTTP client tin cậy: đọc đúng tín hiệu từ kết nối, URI/header, phản hồi, xác thực, timeout, retry và kết quả nghiệp vụ. Cùng một request cần được đánh giá qua **ba lớp riêng biệt**.

| Lớp đánh giá | Câu hỏi cần trả lời | Bằng chứng điển hình | Điều lớp này **không** bảo đảm |
| --- | --- | --- | --- |
| **Truyền thông/mạng** | Client có gửi/nhận và đọc được phản hồi HTTP cần thiết không? | Có HTTP response hợp lệ, body được đọc hết theo cách xử lý đang dùng; hoặc có lỗi DNS, kết nối, TLS, timeout, I/O | Status là `2xx`; nghiệp vụ được xử lý thành công |
| **HTTP** | Máy chủ trả mã trạng thái mang ý nghĩa gì theo giao thức và hợp đồng API? | `2xx` thành công về xử lý HTTP; `3xx` chuyển hướng/điều kiện; `4xx` vấn đề phía yêu cầu; `5xx` phía máy chủ/hạ tầng | Mục tiêu nghiệp vụ cuối cùng đã hoàn thành |
| **Nghiệp vụ** | Kết quả có đáp ứng mục tiêu và quy tắc của thao tác không? | Nội dung JSON, trạng thái tài nguyên, mã lỗi miền, hợp đồng API, kết quả xử lý bất đồng bộ | Luôn trùng với mã HTTP hoặc với việc client không ném exception |

**Quy tắc cốt lõi:** nhận được một HTTP response là tín hiệu truyền thông đã diễn ra; `2xx` cho biết xử lý HTTP thành công theo ngữ nghĩa của mã đó; **chỉ hợp đồng nghiệp vụ** mới xác định công việc đã đạt mục tiêu, đang chờ hay bị từ chối.

### Ba kết quả cần phân biệt

Giả sử ứng dụng gọi dịch vụ thanh toán để xác nhận một giao dịch:

1. **Mạng thành công, HTTP không phải 2xx:** client nhận `HTTP 422` với JSON `{"code":"INVALID_AMOUNT"}`. Máy chủ đã trả lời đầy đủ; yêu cầu không hợp lệ.
2. **Mạng và HTTP thành công, nghiệp vụ thất bại:** client nhận `HTTP 200` với `{"decision":"DECLINED","reason":"INSUFFICIENT_FUNDS"}`. API xử lý yêu cầu hợp lệ, nhưng khoản thanh toán không được chấp thuận.
3. **Mạng và HTTP thành công, nghiệp vụ chưa kết thúc:** client nhận `HTTP 202 Accepted` với đường dẫn kiểm tra tiến độ. Máy chủ đã chấp nhận công việc; chưa thể nói thanh toán hoàn tất.
4. **Mạng lỗi, nghiệp vụ chưa biết:** client gửi request tạo thanh toán rồi timeout lúc chờ response. Máy chủ **có thể đã xử lý** trước khi kết nối đứt; không được suy luận thanh toán chắc chắn thất bại.

Ở ví dụ (2), “bị từ chối” có thể là **kết quả nghiệp vụ hợp lệ** của chức năng xét duyệt. Cần phân biệt *API thực thi việc xét duyệt thành công* với *mong muốn của người dùng là thanh toán được duyệt*.

## 2. Vòng đời một request và điểm có thể kết luận

```mermaid
flowchart TD
    A["Tạo request: URI, method, header, body"] --> B["DNS / kết nối / TLS / gửi request"]
    B --> C{"Nhận và đọc được response?"}
    C -- "Không" --> N["Lỗi truyền thông; trạng thái xử lý phía server có thể chưa biết"]
    C -- "Có" --> D["Xem status, header và body theo hợp đồng"]
    D --> E{"Status HTTP?"}
    E -- "2xx" --> F{"Nghiệp vụ đã hoàn thành?"}
    E -- "3xx / 4xx / 5xx" --> G["Xử lý redirect, cache, lỗi hoặc retry có điều kiện"]
    F -- "Có" --> H["Hoàn thành nghiệp vụ"]
    F -- "Đang xử lý" --> I["Pending: kiểm tra trạng thái / webhook"]
    F -- "Bị từ chối" --> J["Kết quả nghiệp vụ âm tính"]
    F -- "Không đọc/hiểu được body" --> K["Lỗi hợp đồng phản hồi"]
```

Đường đi thường gặp gồm phân giải tên miền, thiết lập kết nối (và TLS nếu dùng HTTPS), gửi request, nhận status/header rồi nhận/giải mã body. Lỗi có thể xảy ra ở **bất kỳ** điểm nào. Một kết nối TCP/TLS mở được **chưa** chứng minh request đã gửi xong. Nhận được status line cũng **chưa** chứng minh body đã đọc đủ, nhất là với response dạng stream.

Trong ứng dụng dùng JDK `HttpClient.send(..., BodyHandlers.ofString(...))`, việc hàm trả về `HttpResponse<String>` cho biết body đã được thu thành chuỗi. Với `WebClient` hoặc streaming API, việc có status trước khi subscribe/consume hết body không đồng nghĩa quá trình đọc stream đã hoàn tất. Với HTTP/2, các stream có thể chia sẻ một kết nối; “kết nối còn sống” và “request cụ thể thành công” là hai tín hiệu khác nhau.

Cũng cần tách hai loại *không biết*:

- **Không có phản hồi hoàn chỉnh:** client thiếu bằng chứng để xác định máy chủ đã nhận/xử lý đến đâu, đặc biệt khi lỗi xảy ra sau khi gửi body.
- **Có phản hồi nhưng không đủ dữ liệu nghiệp vụ:** status `200` nhưng JSON thiếu field bắt buộc, sai schema hoặc chứa trạng thái không được định nghĩa; phải coi là **vi phạm hợp đồng**, không tự gán thành công.

## 3. Đọc mã HTTP đúng ngữ nghĩa

### 3.1. Nhóm 2xx: request được xử lý ở mức HTTP

| Status | Ý nghĩa thông dụng | Có thể kết luận về nghiệp vụ? |
| --- | --- | --- |
| `200 OK` | Request được xử lý; body biểu diễn kết quả theo API | Chỉ sau khi kiểm tra body và điều kiện nghiệp vụ |
| `201 Created` | Tài nguyên đã được tạo; có thể có `Location` | Xác nhận tạo tài nguyên nếu API dùng đúng hợp đồng; vẫn kiểm tra ID và trạng thái cần thiết |
| `202 Accepted` | Đã chấp nhận yêu cầu để xử lý, có thể chưa bắt đầu | **Chưa kết luận hoàn thành**; cần theo dõi job/tài nguyên |
| `204 No Content` | Request được xử lý, phản hồi không có body | Hợp lệ với thao tác như DELETE nếu hợp đồng nói vậy; không cố parse JSON |
| `206 Partial Content` | Trả một phần representation theo yêu cầu phạm vi | Không đồng nghĩa đã tải đủ toàn bộ nội dung |

`2xx` không đồng nghĩa “mọi thao tác nghiệp vụ đều thành công hoàn toàn”. Ví dụ, hệ thống tạo bản ghi với `201` nhưng bản ghi ở trạng thái `PENDING_REVIEW`, trong khi mục tiêu của workflow là `ACTIVE`. Kết quả request tạo bản ghi và kết quả workflow phải được theo dõi riêng.

### 3.2. Nhóm 3xx, 4xx, 5xx: đã có phản hồi HTTP

- **3xx:** `301/302/307/308` chỉ định chuyển hướng trong những điều kiện nhất định. Client có thể tự đi theo redirect, khiến ứng dụng chỉ nhìn thấy status cuối. Với lệnh có body hoặc token, cần xem chính sách redirect và host đích; không mặc định chuyển header nhạy cảm sang origin khác. `304 Not Modified` là phản hồi hợp lệ cho conditional request và chỉ hữu ích khi có bản cache tương ứng; không coi đơn giản là lỗi vì “không phải 2xx”.
- **4xx:** `400` request sai; `401` cần xác thực hợp lệ; `403` thiếu quyền; `404` không tìm thấy; `409` xung đột trạng thái; `422` nội dung hợp lệ về cú pháp nhưng không thể xử lý theo quy tắc đã xác định; `429` bị giới hạn tốc độ. Đây là **HTTP response hợp lệ**, không phải lỗi DNS/TCP.
- **5xx:** `500` lỗi xử lý phía máy chủ; `502` gateway nhận phản hồi upstream không hợp lệ; `503` tạm không sẵn sàng; `504` gateway hết thời gian chờ upstream. Client nhận được status từ một thành phần HTTP, nhưng không thể mặc định biết service cuối có tạo side effect hay chưa.

Một `400` hay `409` đôi khi là **kết quả có thể xử lý bình thường** trong logic ứng dụng: hiển thị lỗi nhập liệu, thông báo resource đã tồn tại, hay thực hiện bước giải quyết xung đột. Nó vẫn là kết quả HTTP không thành công theo tiêu chí `2xx`, nhưng không phải sự cố mạng.

Các status như `429` hoặc `503` có thể mang header `Retry-After`. Chỉ retry khi phương thức, hợp đồng API, chính sách giới hạn và khả năng lặp lại thao tác cho phép. Các error response có thể dùng cấu trúc *Problem Details* (ví dụ `type`, `title`, `status`, `detail`); dù hình dạng thế nào, đọc error body theo hợp đồng thay vì chỉ in một dòng “HTTP error”.

## 4. Xác định thành công nghiệp vụ từ hợp đồng API

HTTP status là tín hiệu đầu tiên, nhưng quyết định nghiệp vụ thường còn phụ thuộc vào:

- **Trạng thái domain:** `APPROVED`, `DECLINED`, `PENDING`, `CANCELLED`; cần hiểu ý nghĩa của từng trạng thái.
- **Dữ liệu bắt buộc:** `paymentId`, `orderId`, phiên bản tài nguyên, số tiền và loại tiền; kiểm tra field thiếu/rỗng/sai kiểu.
- **Điều kiện kết thúc workflow:** một tác vụ background được nhận nhưng chưa hoàn tất; một bản ghi được tạo nhưng chờ phê duyệt.
- **Mã lỗi nghiệp vụ và quy tắc riêng:** ví dụ hệ thống cũ trả `200` cùng `{"success":false,"errorCode":"LIMIT_EXCEEDED"}`. Đây không nên bị hiểu là thành công nghiệp vụ.
- **Sự nhất quán sau ghi:** nếu yêu cầu tính chắc chắn cao, cần kiểm tra trạng thái resource hoặc nhận webhook đáng tin cậy; không mặc định mọi hệ thống hoàn tất đồng bộ.

Ví dụ ba response đều thuộc HTTP `2xx` nhưng đưa đến những hành động khác nhau:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"pay_123","decision":"APPROVED"}
```

→ **Hoàn thành** nếu hợp đồng nói `APPROVED` là trạng thái cuối và các trường bắt buộc hợp lệ.

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"paymentId":"pay_124","decision":"DECLINED","reason":"INSUFFICIENT_FUNDS"}
```

→ **Bị từ chối theo nghiệp vụ**; không retry tự động như lỗi mạng.

```http
HTTP/1.1 202 Accepted
Location: /operations/op_125
Retry-After: 5
```

→ **Đang xử lý**. Sau đó gọi tài nguyên theo dõi theo hướng dẫn API hoặc chờ webhook. Không thông báo “thanh toán thành công” chỉ vì đã nhận `202`. `Location` và `Retry-After` ở đây là ví dụ của một API có hỗ trợ theo dõi; không phải mọi response `202` đều bắt buộc có hai header này.

**Lưu ý thiết kế API:** nên dùng status HTTP đúng ngữ nghĩa và error body nhất quán. Tuy nhiên HTTP client tích hợp hệ thống thực tế phải làm việc với hợp đồng hiện có, kể cả khi API dùng `200` để bao bọc lỗi nghiệp vụ. Việc chuẩn hóa lỗi nên đặt ở adapter của dịch vụ đó để phần còn lại của ứng dụng nhận được một mô hình kết quả rõ ràng.

## 5. Mô hình hóa kết quả: đừng gom mọi thứ vào boolean

Một phương thức trả `boolean success` làm mất thông tin quan trọng. Tối thiểu nên tách các nhánh:

| Kết quả ứng dụng | Có response HTTP hoàn chỉnh? | Trạng thái HTTP | Trạng thái nghiệp vụ | Hướng xử lý |
| --- | --- | --- | --- | --- |
| `TRANSPORT_FAILURE` | Không | Không có hoặc chưa đủ để dùng | **UNKNOWN** nếu request có thể đã đến server | Ghi nguyên nhân; xem tính idempotent trước khi retry |
| `HTTP_NOT_SUCCESS` | Có | Ngoài tiêu chí HTTP chấp nhận của thao tác | Chưa xác nhận / theo error contract | Xử lý 401, 409, 429, 5xx theo chính sách |
| `BUSINESS_REJECTED` | Có | Thường là `2xx` trong ví dụ API bao lỗi | Bị từ chối | Trả lý do cho caller, không retry mù |
| `BUSINESS_PENDING` | Có | Thường `202`, đôi khi `200` | Chưa hoàn tất | Theo dõi job/trạng thái |
| `BUSINESS_COMPLETED` | Có | Status hợp lệ theo hợp đồng | Hoàn tất và dữ liệu hợp lệ | Chuyển tiếp kết quả |
| `CONTRACT_ERROR` | Có thể có status hợp lệ | Bất kỳ | Không thể kết luận vì response sai định dạng/ngữ nghĩa | Báo lỗi tích hợp, giữ thông tin chẩn đoán an toàn |

Chữ **UNKNOWN** rất quan trọng trong hệ phân tán. Ví dụ gửi `POST /payments`, service tạo thanh toán, sau đó proxy làm rớt kết nối trước khi client nhận response. Nếu retry ngay bằng request mới, hệ thống có thể thu tiền hai lần. Cần dùng **idempotency key** do service hỗ trợ hoặc truy vấn theo mã yêu cầu/giao dịch để đối soát; chỉ gọi lại khi biết cơ chế chống trùng.

Một API có thể biểu diễn nghiệp vụ bị từ chối bằng status `4xx` và error body thay vì `200`. Khi đó kết quả kỹ thuật là `HTTP_NOT_SUCCESS`, còn adapter có thể ánh xạ nó thành *business rejection* để caller xử lý theo domain. Hai góc nhìn vẫn cần giữ riêng trong log/metrics.

## 6. Ví dụ Java với JDK HttpClient: phân loại đủ ba lớp

Đoạn mã minh họa Java 17+ với `java.net.http.HttpClient` và thư viện **Jackson** (`jackson-databind`) để parse JSON. Hợp đồng giả định của endpoint `POST /api/authorizations` là:

- `200` + `decision=APPROVED` và `paymentId` hợp lệ: nghiệp vụ hoàn tất; `decision=DECLINED`: bị từ chối.
- `202`: yêu cầu đang được xử lý, có thể tra cứu tiến độ.
- Status khác `200/202`: xử lý theo nhóm HTTP; `2xx` bất ngờ cũng là lỗi hợp đồng cho endpoint cụ thể này.
- Service chấp nhận `Idempotency-Key` để chống tạo trùng khi caller thử lại cùng một thao tác.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public final class PaymentClient {
    enum Outcome {
        TRANSPORT_FAILURE, HTTP_NOT_SUCCESS, CONTRACT_ERROR,
        BUSINESS_PENDING, BUSINESS_REJECTED, BUSINESS_COMPLETED
    }

    record Evaluation(Outcome outcome, Integer httpStatus, String detail) {}

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    private final ObjectMapper mapper = new ObjectMapper();

    public Evaluation authorize(String orderId, String idempotencyKey) {
        final String body;
        try {
            body = mapper.writeValueAsString(Map.of("orderId", orderId));
        } catch (JsonProcessingException e) {
            throw new IllegalArgumentException("Cannot serialize request", e);
        }

        HttpRequest request = HttpRequest.newBuilder(
                    URI.create("https://payments.example/api/authorizations"))
                .timeout(Duration.ofSeconds(6))
                .header("Accept", "application/json")
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", idempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(body, StandardCharsets.UTF_8))
                .build();

        final HttpResponse<String> response;
        try {
            response = client.send(request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt(); // Giữ tín hiệu hủy
            return new Evaluation(Outcome.TRANSPORT_FAILURE, null,
                    "Interrupted; server outcome may be unknown");
        } catch (IOException e) { // DNS, connect, TLS, timeout, read...
            return new Evaluation(Outcome.TRANSPORT_FAILURE, null,
                    e.getClass().getSimpleName());
        }

        int status = response.statusCode();
        if (status == 202) {
            String location = response.headers().firstValue("Location")
                    .orElse("Use API contract to query operation status");
            return new Evaluation(Outcome.BUSINESS_PENDING, status, location);
        }
        if (status < 200 || status >= 300) {
            return new Evaluation(Outcome.HTTP_NOT_SUCCESS, status,
                    "Inspect status, safe error fields and Retry-After");
        }
        if (status != 200) {
            return new Evaluation(Outcome.CONTRACT_ERROR, status,
                    "Unexpected 2xx for this endpoint");
        }

        try {
            JsonNode payload = mapper.readTree(response.body());
            if (payload == null || !payload.hasNonNull("decision")) {
                return new Evaluation(Outcome.CONTRACT_ERROR, status,
                        "Missing decision");
            }
            String decision = payload.path("decision").asText();
            return switch (decision) {
                case "DECLINED" ->
                    new Evaluation(Outcome.BUSINESS_REJECTED, status,
                            payload.path("reason").asText("Not specified"));
                case "APPROVED" -> {
                    String paymentId = payload.path("paymentId").asText("");
                    yield paymentId.isBlank()
                        ? new Evaluation(Outcome.CONTRACT_ERROR, status,
                                "Missing paymentId")
                        : new Evaluation(Outcome.BUSINESS_COMPLETED, status,
                                paymentId);
                }
                default ->
                    new Evaluation(Outcome.CONTRACT_ERROR, status,
                            "Unknown decision: " + decision);
            };
        } catch (JsonProcessingException e) {
            return new Evaluation(Outcome.CONTRACT_ERROR, status,
                    "Invalid JSON response");
        }
    }
}
```

**Cách đọc code:**

1. `IOException` hoặc `InterruptedException` trong lúc gửi/đọc → lỗi truyền thông; không có kết luận an toàn về side effect phía server. `HttpTimeoutException`, lỗi DNS, TLS là các trường hợp cụ thể cần ghi nhận riêng trong quan sát.
2. Có `HttpResponse<String>` → đọc status trước; không parse JSON thành công từ error page HTML hoặc response không có body. Với `202`, trả về **pending**.
3. Với status `200`, kiểm tra JSON và trạng thái nghiệp vụ. JSON không đúng hợp đồng được phân loại là **CONTRACT_ERROR** thay vì “success”.
4. `Idempotency-Key` chỉ có tác dụng khi phía server **thật sự hỗ trợ và định nghĩa phạm vi hiệu lực**; header tự thêm ở client không bảo đảm chống trùng.

Trong mã thực tế, truyền `HttpClient`, `ObjectMapper`, base URI và cấu hình timeout vào constructor để dễ kiểm thử. Cần giới hạn kích thước body, làm sạch thông tin lỗi và xác định chính sách retry/observability ở lớp client chung. Ví dụ trên tập trung vào **phân loại kết quả**, chưa phải một client sản xuất đầy đủ.

### So sánh hành vi mặc định của các HTTP client

| API Java | Khi nhận HTTP 404/500 | Điều cần làm để đánh giá nghiệp vụ |
| --- | --- | --- |
| JDK `HttpClient.send(...)` | Thường trả `HttpResponse` với `statusCode()`; bản thân status 4xx/5xx không tự ném HTTP-status exception | Kiểm tra mã, header, body rồi ánh xạ contract |
| Spring `RestClient.retrieve()` | Mặc định xem 4xx/5xx là lỗi và ném exception tương ứng; có thể tùy biến `onStatus(...)` | Bắt/ánh xạ lỗi status và kiểm tra nội dung khi 2xx |
| Spring `WebClient.retrieve()` | Mặc định biến 4xx/5xx thành luồng lỗi khi thực thi reactive pipeline; có thể tùy biến `onStatus(...)` | Xử lý cả error signal, status và JSON domain; `exchangeToMono(...)` cho phép tự quyết định theo response |

Chỉ một API framework ném exception **không** làm cho nó thành lỗi mạng. Ví dụ `WebClientResponseException.NotFound` thể hiện đã có HTTP `404`, trong khi lỗi kết nối thường mang kiểu exception khác. Với `RestClient.exchange(...)` hoặc `WebClient.exchangeToMono(...)`, người viết callback chịu trách nhiệm kiểm tra status theo nhánh tương ứng. Với reactive/streaming client, kết quả có thể phát sinh lỗi trong lúc **consume body**, kể cả sau khi nhận header.

## 7. Timeout, retry và tính bất định của kết quả

Khi client không có phản hồi hoàn chỉnh, đừng lập tức đồng nhất với “server không nhận request”:

| Thời điểm lỗi | Client biết chắc điều gì? | Retry thế nào? |
| --- | --- | --- |
| DNS không phân giải được / không mở được kết nối | Chưa tạo được kết nối đến đích; request này chưa đến endpoint qua kết nối đó | Có thể retry giới hạn sau khi kiểm tra cấu hình, DNS, mạng |
| TLS handshake thất bại | Chưa thiết lập kênh HTTPS hợp lệ | Sửa trust/certificate/protocol; retry mù thường không giúp |
| Timeout khi chờ response **sau khi đã gửi request** | Không biết server đã commit thay đổi hay chưa | Dùng idempotency key, tra cứu trạng thái, hoặc cơ chế đối soát |
| Kết nối đứt khi đang đọc body | Có thể đã biết status nhưng không có response hoàn chỉnh | Không coi dữ liệu thiếu là thành công; cân nhắc retry theo đặc tính thao tác |
| HTTP `429/503` | Có response rõ ràng, nhưng request chưa đạt tiêu chí thành công HTTP | Xét `Retry-After`, exponential backoff và jitter; giới hạn số lần |
| HTTP `400/401/403/422` | Request bị từ chối theo HTTP; nguyên nhân có thể được mô tả trong body | Sửa request, token/quyền; không retry nguyên xi vô hạn |
| `200` + `DECLINED` | Máy chủ đã đưa ra quyết định nghiệp vụ | Đưa quyết định cho caller; không retry như lỗi hạ tầng |

**Idempotent** nghĩa là gửi lại cùng yêu cầu có cùng hiệu ứng mong muốn lên trạng thái server (ví dụ GET, PUT/DELETE nếu server tuân thủ ngữ nghĩa tương ứng). Điều đó không có nghĩa mọi lần gọi đều trả cùng status hay không có chi phí. `POST` tạo/thanh toán thường **không mặc nhiên idempotent**; cần cơ chế riêng do API cung cấp. Việc retry an toàn còn phụ thuộc mã lỗi, lỗi xảy ra ở giai đoạn nào và ngân sách retry của toàn luồng.

Phân biệt các timeout: *connection timeout* giới hạn giai đoạn thiết lập kết nối; *request/response timeout* giới hạn thời gian chờ một request/response theo API client; *read/stream timeout* có thể cần cấu hình riêng khi đọc lâu hoặc streaming. Một `connectTimeout` được thiết lập **không** thay thế tất cả timeout còn lại. Theo dõi thời lượng tổng của request, số lần retry và deadline của caller để tránh nhiều lớp retry nhân số request lên ngoài dự kiến.

## 8. Quan sát và kiểm thử theo ba lớp

Không đủ nếu dashboard chỉ đếm “success khi không exception” hoặc chỉ dựa vào `status < 400`. Nên thu thập những khía cạnh độc lập:

- **Transport:** lỗi DNS, connect, TLS, timeout, lỗi đọc body, cancel, tổng thời gian; phân biệt request có response và không có response.
- **HTTP:** phương thức, tên endpoint đã chuẩn hóa, mã status, nhóm `2xx/3xx/4xx/5xx`, `Retry-After` khi liên quan; lưu ý 304 và redirect.
- **Business:** `completed`, `pending`, `rejected`, `unknown`, `contract_error`; tỷ lệ chuyển từ pending sang kết thúc.
- **Tương quan:** request ID, trace ID, operation/idempotency ID, số lần retry. Không ghi access token, secret, thông tin thẻ hay toàn bộ dữ liệu cá nhân vào log; tránh dùng URL chứa ID biến thiên làm nhãn metrics.

Ví dụ log có cấu trúc (dữ liệu minh họa):

```json
{
  "service": "payment-provider",
  "operation": "authorize",
  "transport": "response_received",
  "httpStatus": 200,
  "businessOutcome": "rejected",
  "reasonCode": "INSUFFICIENT_FUNDS",
  "attempt": 1,
  "latencyMs": 187,
  "correlationId": "req-7f2a"
}
```

Các trường này cho phép trả lời: *HTTP provider có sẵn sàng không?* và *tỷ lệ giao dịch được duyệt bao nhiêu?* Hai chỉ số khác nhau, không nên gộp. Có thể nhận nhiều `200` nhưng tỷ lệ duyệt giảm do quy tắc nghiệp vụ hoặc đối tác.

### Ma trận tình huống cần mô phỏng

Dùng fake HTTP server hoặc công cụ như WireMock/MockWebServer (phù hợp stack đang sử dụng) để chủ động tạo response và lỗi mạng:

| Tình huống | Kỳ vọng của adapter |
| --- | --- |
| HTTP `200` + `APPROVED`, đủ field | `BUSINESS_COMPLETED` |
| HTTP `200` + `DECLINED` | `BUSINESS_REJECTED`, không retry tự động |
| HTTP `200` + JSON sai/thiếu `decision` | `CONTRACT_ERROR` |
| HTTP `202` + operation ID/Location theo contract | `BUSINESS_PENDING`, có cách kiểm tra tiếp |
| HTTP `204` với endpoint cho phép no-body | Thành công theo contract, không parse body |
| HTTP `204` với endpoint bắt buộc JSON | `CONTRACT_ERROR` |
| HTTP `400/401/403/409/422` | Nhận diện HTTP response, ánh xạ mã lỗi/việc cần xử lý |
| HTTP `429` kèm `Retry-After` | Retry có điều kiện và giới hạn |
| HTTP `503/504` | Ghi nhận lỗi HTTP; không kết luận side effect bằng status đơn lẻ |
| DNS/TLS/connect fail | Lỗi transport; có chẩn đoán riêng |
| Server nhận `POST` rồi làm đứt kết nối trước response | Outcome phía server **UNKNOWN**; đối soát/idempotency trước khi thử lại |
| Body bị cắt giữa chừng, header/status đã nhận | Không đánh dấu thành công khi chưa đọc đủ |
| Redirect sang host khác | Kiểm tra chính sách redirect và bảo vệ credential |
| `202` rồi job kết thúc thành `FAILED` | Ghi nhận request được chấp nhận lúc đầu, nhưng nghiệp vụ cuối thất bại |

Trong các test retry, hãy khẳng định **số request gửi đi** và **số side effect** ở fake server, không chỉ assert exception hoặc status cuối. Điều này đặc biệt quan trọng với POST tạo giao dịch.

## 9. Quy trình ra quyết định cho HTTP client

Khi hoàn thiện adapter gọi dịch vụ ngoài, có thể rà soát theo thứ tự:

1. **Có nhận và đọc được response cần thiết không?** Nếu không: ghi loại lỗi transport, đánh dấu kết quả từ xa là *unknown* khi phù hợp và xét chính sách retry an toàn.
2. **Status/header HTTP nói gì?** Phân biệt `2xx`, `3xx`, `4xx`, `5xx`; xử lý redirect, auth, rate limit và error body theo hợp đồng.
3. **Response có đúng định dạng mà endpoint hứa hẹn?** Kiểm tra content type khi cần, schema, field bắt buộc, enum trạng thái và cả trường hợp không có body.
4. **Mục tiêu nghiệp vụ đã xong, bị từ chối hay còn chờ?** Trả về kết quả có cấu trúc thay vì boolean. Với `202`, quy định cách theo dõi kết thúc.
5. **Nếu phải thử lại, thao tác có an toàn để lặp không?** Kiểm tra method, idempotency key, mã giao dịch, giới hạn retry và deadline.
6. **Có đủ tín hiệu chẩn đoán?** Ghi status, loại lỗi, thời gian, correlation ID, attempt và business outcome; loại bỏ dữ liệu nhạy cảm.

### Bài tập tình huống ngắn

Một ứng dụng đặt vé gửi `POST /bookings`, nhận `HTTP 201` với `{"bookingId":"b17","state":"PENDING_PAYMENT"}`. UI phải hiển thị **đã giữ chỗ, chờ thanh toán** nếu hợp đồng định nghĩa như vậy, không hiển thị “đặt vé hoàn tất” khi workflow yêu cầu đã thanh toán. Nếu ngay sau đó client retry do timeout trong lần gọi khác, cần truy vấn booking qua mã yêu cầu/idempotency key trước khi tạo vé lần nữa.

**Điểm cần nhớ:** *thành công truyền thông*, *thành công theo HTTP* và *hoàn thành mục tiêu nghiệp vụ* là ba kết luận độc lập. Một HTTP client đáng tin cậy giữ được cả ba tín hiệu để caller quyết định đúng khi gặp từ chối nghiệp vụ, xử lý bất đồng bộ, lỗi mạng và kết quả không chắc chắn.

