# Status, header, content type và response body

> **Chương:** HTTP và Spring MVC  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế integration test để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm giúp bộ kiểm thử ổn định trong CI.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **status, header, content type và response body** là bốn khía cạnh của cùng một hợp đồng HTTP.
2. Chọn và kiểm tra status code cụ thể theo ý nghĩa nghiệp vụ, không đánh đồng tất cả mã 2xx hoặc 4xx.
3. Kiểm chứng header như `Location`, `Cache-Control`, `ETag`, `WWW-Authenticate`, `Retry-After` và correlation ID khi thuộc hợp đồng API.
4. Phân biệt `Content-Type` của request với `Accept`, biết khi nào kiểm tra `application/json` và `application/problem+json`.
5. Assert body JSON theo schema, kiểu dữ liệu, giá trị, danh sách và quan hệ giữa các field; tránh phụ thuộc thứ tự JSON hoặc ID sinh động.
6. Viết kiểm thử Spring MVC/JUnit qua `MockMvc` và kiểm thử HTTP thực bằng `@SpringBootTest(RANDOM_PORT)`, đối chiếu dữ liệu đã commit trên PostgreSQL Testcontainers.
7. Thiết kế các tình huống lỗi, fixture và cleanup đủ ổn định khi CI chạy lại hoặc chạy song song.

## 1. Một response HTTP gồm nhiều lời hứa với client

Giả sử hệ thống bán hàng có endpoint:

```http
POST /orders HTTP/1.1
Host: localhost
Content-Type: application/json
Accept: application/json
Idempotency-Key: 4e4ca4dc-a679-42de-a8ab-a76a91c6c8f6
X-Correlation-Id: it-order-001

{"sku":"BOOK-1","quantity":2}
```

Ứng dụng tạo một đơn hàng và trả:

```http
HTTP/1.1 201 Created
Location: /orders/64a36d4a-b701-47cd-9021-c922ecddfd25
Content-Type: application/json
Cache-Control: no-store
X-Correlation-Id: it-order-001

{
  "orderId": "64a36d4a-b701-47cd-9021-c922ecddfd25",
  "sku": "BOOK-1",
  "quantity": 2,
  "status": "CREATED"
}
```

Đây là **hợp đồng minh họa** của ứng dụng trong bài, không phải định dạng mặc định mọi Spring MVC controller đều trả. Có bốn nhóm kiểm tra:

| Phần | Câu hỏi mà test cần trả lời | Ví dụ |
| --- | --- | --- |
| **Status** | Kết quả được phân loại thế nào ở tầng HTTP? | `201 Created` |
| **Header** | Client cần metadata gì để truy vết, cache hoặc truy cập tài nguyên? | `Location`, `Cache-Control`, `X-Correlation-Id` |
| **Content type** | Body được biểu diễn theo media type nào? | `application/json` |
| **Body** | Những trường và giá trị nghiệp vụ có đúng không? | `orderId`, `sku`, `quantity`, `status` |

Một response có HTTP 201 nhưng `Location` trỏ đến sai ID vẫn vi phạm hợp đồng. Một response có JSON đúng nhưng trả status 202 thay vì 201 có thể khiến client hiểu rằng thao tác chưa hoàn tất. Một response có đủ cả bốn phần nhưng database không commit được đơn hàng cũng **không chứng minh được hành vi tích hợp**.

**Quy tắc:** Assert bốn mặt của hợp đồng HTTP, rồi kiểm tra thêm trạng thái sau ranh giới DB, broker hoặc provider nếu kịch bản yêu cầu.

## 2. Status code: chính xác hơn “thành công hay thất bại”

### 2.1. Ma trận status thường gặp

| Status | Ý nghĩa thường dùng | Điều nên kiểm chứng |
| --- | --- | --- |
| `200 OK` | Yêu cầu hoàn tất; có thể trả representation | `GET` trả JSON có dữ liệu đúng |
| `201 Created` | Tài nguyên được tạo | `Location` khớp ID; dữ liệu thực sự được lưu |
| `202 Accepted` | Công việc được nhận, có thể chưa hoàn tất | Tracking/operation ID; trạng thái hội tụ theo hợp đồng |
| `204 No Content` | Thành công, không có body | Body rỗng; không mong JSON |
| `304 Not Modified` | Representation không thay đổi so với validator | `ETag`/`If-None-Match`; body rỗng |
| `400 Bad Request` | Request sai cú pháp hoặc input không hợp lệ theo hợp đồng | Response lỗi an toàn; không tạo tác dụng phụ |
| `401 Unauthorized` | Thiếu xác thực hợp lệ | Security chain; `WWW-Authenticate` khi áp dụng |
| `403 Forbidden` | Từ chối quyền thực hiện | Phản hồi đúng policy; không lộ dữ liệu |
| `404 Not Found` | Không tìm thấy tài nguyên hoặc không công khai tồn tại | Không lộ thông tin người dùng khác |
| `409 Conflict` | Xung đột với trạng thái hiện tại | Version, business uniqueness hoặc idempotency conflict |
| `415 Unsupported Media Type` | Request media type không được hỗ trợ | Payload `text/plain` gửi vào JSON-only API |
| `422 Unprocessable Content` | Nội dung hiểu được nhưng không xử lý được theo quy tắc | Chỉ dùng khi contract chọn 422 |
| `429 Too Many Requests` | Quá giới hạn | `Retry-After` nếu chính sách công bố |
| `500 Internal Server Error` | Lỗi server chưa được biểu diễn chuyên biệt | Không lộ stack trace/secret |
| `503 Service Unavailable` | Dịch vụ tạm thời không thể phục vụ | Response an toàn, chính sách retry nếu có |

Mã 400, 409 và 422 rất dễ bị dùng lẫn. Ví dụ API đặt hàng có thể chọn:

- `400` khi `quantity=0` vi phạm validation.
- `409` khi đặt quá lượng tồn hoặc dùng lại idempotency key với payload khác.
- `422` khi cú pháp JSON hợp lệ nhưng quy tắc nghiệp vụ không cho phép xử lý, nếu đó là hợp đồng công bố.

Không có quy tắc áp đặt rằng **mọi** lỗi thiếu hàng bắt buộc là 409. Điều cần giữ nhất quán là mapping từ **tình huống nghiệp vụ** sang **response đã công bố**.

### 2.2. `201` khác `202`

`201 Created` chỉ nên dùng khi đã tạo tài nguyên theo semantics của API. Ngược lại, `202 Accepted` không khẳng định công việc bất đồng bộ đã hoàn tất:

```http
HTTP/1.1 202 Accepted
Location: /operations/op-8f1a
Content-Type: application/json

{"operationId":"op-8f1a","state":"PENDING"}
```

Với 202, test nên:

1. Assert 202 và thông tin theo dõi, nếu API cung cấp.
2. Sau đó kiểm chứng trạng thái operation hoặc tác dụng phụ downstream bằng polling có deadline.
3. Phân biệt trạng thái PENDING hợp lệ với trạng thái cuối FAILED.

HTTP 202 **không chứng minh** Kafka consumer đã xử lý xong hoặc payment provider đã xác nhận. Tương tự, nhận 201 không miễn trách nhiệm kiểm tra transaction/DB nếu đó là mục tiêu test.

### 2.3. Status không có body

Với 204 và 304, không viết assertion mong chờ `{}` hay một DTO JSON. Ví dụ:

```java
mvc.perform(delete("/orders/{id}", orderId))
    .andExpect(status().isNoContent())
    .andExpect(content().string(""));
```

Đoạn code chỉ đúng khi hợp đồng `DELETE` trả 204 và test đã chuẩn bị auth/fixture. Không nên yêu cầu `Content-Type: application/json` cho phản hồi không có representation body.

## 3. Header: metadata có thể là phần bắt buộc của contract

Tên HTTP header **không phân biệt hoa/thường**. Test nên sử dụng API `HttpHeaders`, `MockMvcResultMatchers.header()` hoặc response object, thay vì so chuỗi raw HTTP có thứ tự dòng cố định.

### 3.1. Header nào đáng assert?

| Header | Vai trò | Assertion phù hợp |
| --- | --- | --- |
| `Location` | URI của resource mới hoặc trạng thái công việc | Trùng ID thực trong body và resource |
| `Content-Type` | Media type của body | Phù hợp contract |
| `Cache-Control` | Hướng dẫn cache | `no-store` khi response nhạy cảm có yêu cầu |
| `ETag` | Validator của representation | Conditional request dẫn đến 304 khi phù hợp |
| `Retry-After` | Hướng dẫn retry, thường gặp 429/503 | Format hợp lệ và giá trị theo chính sách |
| `WWW-Authenticate` | HTTP auth challenge | Scheme/challenge đúng với policy ở 401 |
| `Vary` | Chỉ ra request headers ảnh hưởng representation | `Accept` khi content negotiation/cache cần |
| `X-Correlation-Id` / `traceparent` | Theo dõi request qua service | Giá trị/định dạng đúng quy ước |

Đừng assert `Date`, `Server`, `Connection` hay `Content-Length` chính xác chỉ vì chúng xuất hiện khi chạy local. Chúng có thể thay đổi theo web server, proxy, compression, streaming và CI. Chỉ ràng buộc những header mà **client hoặc policy** thực sự dựa vào.

### 3.2. `Location` cần nhất quán với body

Một test không nên hardcode UUID nhận từ server. Từ `MvcResult`, parse JSON rồi so header:

```java
MvcResult result = mvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"))
    .andReturn();

String orderId = objectMapper.readTree(
        result.getResponse().getContentAsString())
        .path("orderId").asText();

assertThat(result.getResponse().getHeader("Location"))
        .isEqualTo("/orders/" + orderId);
```

Đoạn code giả định controller trả **relative Location**. URI tuyệt đối cũng có thể hợp lệ. Nếu API trả absolute URI, hãy parse bằng `URI` và so path/host theo contract, không dùng so sánh relative sai.

### 3.3. Header nhiều giá trị

`Set-Cookie` hoặc một số header khác có thể có nhiều giá trị. `getFirst("Set-Cookie")` chỉ đọc giá trị đầu tiên, không đủ nếu test cần kiểm chứng hai cookie. Dùng API đọc danh sách hoặc cookie matcher thích hợp; đừng giả định thứ tự tất cả header ổn định.

### 3.4. Không làm lộ thông tin nội bộ

Với lỗi 4xx/5xx, đừng phản chiếu `Authorization`, private key, password hoặc stack trace vào header/body. Khi debug test, chỉ log correlation ID, loại dependency, status và thông tin đã che secret.

## 4. Content-Type và Accept: hai hướng khác nhau

- **`Content-Type` trong request:** media type của nội dung client **gửi** lên server.
- **`Accept` trong request:** media type mà client muốn **nhận** về.
- **`Content-Type` trong response:** media type của nội dung mà server thực sự **trả**.

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-1","quantity":2}
```

Nếu endpoint chỉ nhận JSON nhưng client gửi text, Spring MVC có thể trả 415:

```java
mvc.perform(post("/orders")
        .contentType(MediaType.TEXT_PLAIN)
        .content("sku=BOOK-1&quantity=2"))
    .andExpect(status().isUnsupportedMediaType());
```

Điều này giả định controller có mapping `consumes` hoặc converter tương ứng; security và header bắt buộc phải được chuẩn bị để request thực sự đi đến khâu xét media type.

Nếu endpoint chỉ trả JSON, request `Accept: application/xml` có thể dẫn tới 406:

```java
mvc.perform(get("/orders/{id}", orderId)
        .accept(MediaType.APPLICATION_XML))
    .andExpect(status().isNotAcceptable());
```

Đây **không phải** kết quả bắt buộc cho mọi Spring MVC endpoint. Nó phụ thuộc `produces`, message converters và negotiation policy. Nếu API hỗ trợ XML, expected phải khác.

### 4.1. `application/json` hay `application/problem+json`?

Một response thành công có thể là `application/json`. Một response lỗi theo Problem Details có thể là `application/problem+json`. Cả hai chứa dữ liệu dạng JSON nhưng **media type khác nhau**.

```java
// Khi chỉ cần một media type tương thích với JSON:
.andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON))

// Khi contract lỗi yêu cầu rõ Problem Details:
.andExpect(content().contentType(
        MediaType.APPLICATION_PROBLEM_JSON))
```

`contentTypeCompatibleWith` thường giúp tránh lỗi giòn do tham số charset/media type khi được phép. Nhưng nếu hợp đồng yêu cầu chính xác media type có version, vendor subtype hoặc Problem JSON, hãy assert đúng thay vì nới lỏng.

### 4.2. Không tự suy ra media type từ đuôi URL

Endpoint `/orders/123` không mặc nhiên là JSON. Spring có thể dùng `produces`, converters và `Accept`. Một body JSON đúng nhưng header `text/html` vẫn có thể khiến client đọc sai; test nên kiểm tra cùng lúc cả Content-Type và cấu trúc body.

## 5. Response body: assert ý nghĩa, không so chuỗi JSON nguyên vẹn

Một body JSON có thể chứa:

- **Trường bắt buộc:** `orderId`, `status`.
- **Trường có điều kiện:** `trackingUrl` khi order là PENDING.
- **Trường tùy chọn:** `description`, `metadata`.
- **Collection:** `items` có thứ tự hay không.
- **Số:** quantity nguyên, tiền tệ thập phân, aggregate version.
- **Timestamp:** ISO-8601, timezone và precision theo contract.
- **Null/missing:** `"trackingUrl":null` không đồng nghĩa không có `trackingUrl`.

### 5.1. JsonPath cho trường quan trọng

```java
mvc.perform(get("/orders/{id}", orderId)
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.orderId").value(orderId.toString()))
    .andExpect(jsonPath("$.status").value("CREATED"))
    .andExpect(jsonPath("$.quantity").value(2))
    .andExpect(jsonPath("$.items").isArray());
```

Đây là mẫu cho endpoint có mảng `items`. Nếu contract không có field này, test thực tế phải bỏ assertion đó. Không nên tạo thêm yêu cầu giả trong test chỉ để tận dụng một matcher.

### 5.2. Null và field vắng mặt

```json
{"status":"CREATED"}
```

khác:

```json
{"status":"CREATED","trackingUrl":null}
```

Nếu contract yêu cầu field **không xuất hiện**, `jsonPath("$.trackingUrl").doesNotExist()` là một lựa chọn trong các trường hợp phù hợp. Nếu yêu cầu field **có mặt và giá trị null**, đọc `JsonNode` để kiểm tra chính xác:

```java
JsonNode json = objectMapper.readTree(responseJson);
assertThat(json.has("trackingUrl")).isTrue();
assertThat(json.get("trackingUrl").isNull()).isTrue();
```

Không mặc định một matcher `exists()` sẽ phân biệt null với missing theo mọi semantics/version.

### 5.3. ID và timestamp sinh động

Không so `orderId` với UUID cố định nếu server sinh ID mới. Hãy:

```java
UUID id = UUID.fromString(body.path("orderId").asText());
assertThat(location).isEqualTo("/orders/" + id);
// Sau đó đọc trạng thái DB theo id/requestKey.
```

Với timestamp, kiểm tra định dạng và quan hệ thời gian phù hợp với nghiệp vụ; tránh so chính xác nanosecond hoặc lệ thuộc múi giờ máy CI. Với tiền tệ, ưu tiên `BigDecimal`/quy tắc rounding được công bố hơn so số thực `double` trực tiếp.

### 5.4. Mảng và thứ tự

Nếu `items` được sắp theo `position`, assert thứ tự. Nếu một tập nhãn không quy định thứ tự, assert nội dung như tập hợp thay vì thứ tự tự nhiên từ database. Response body test phải xác minh **hợp đồng**, không kiểm tra tình cờ cách serialization của một phiên bản thư viện.

## 6. Chuyển hợp đồng thành ma trận test

Giả sử Order API quy định:

- `POST /orders` với `Idempotency-Key`; thành công trả 201, Location và JSON.
- Input không hợp lệ trả 400 cùng `application/problem+json`.
- Dùng lại key với payload khác trả 409.
- `GET /orders/{id}` trả 200 nếu tồn tại, 404 nếu không tồn tại.
- `DELETE` thành công trả 204.
- Workflow nền có thể trả 202 nếu chưa hoàn tất.

| Case | Đầu vào | Status | Header và type | Body, tác dụng phụ |
| --- | --- | --- | --- | --- |
| H01 | POST hợp lệ, key mới | 201 | Location đúng ID, JSON | CREATED, đúng một row order |
| H02 | POST quantity bằng 0 | 400 | Problem JSON theo config | Lỗi trường, không tạo row |
| H03 | Replay key và payload giống hệt | Ví dụ 200 theo contract | JSON | ID cũ, không ghi trùng |
| H04 | Key cũ nhưng payload khác | 409 | Problem JSON | Không thay đổi order cũ |
| H05 | GET ID tồn tại | 200 | JSON | Representation khớp database |
| H06 | GET ID không tồn tại | 404 | Format lỗi theo contract | Không lộ chi tiết nội bộ |
| H07 | DELETE thành công | 204 | Không đòi JSON type | Body rỗng; DB theo contract |
| H08 | POST text/plain vào JSON-only API | 415 | Format lỗi theo config | Không ghi dữ liệu |
| H09 | GET Accept không hỗ trợ | Có thể 406 | Negotiation policy | Không tự trả loại không chấp nhận |
| H10 | Payment service tạm thời lỗi | Theo hợp đồng, ví dụ 503 | Retry-After nếu có | Không giả vờ đã thanh toán |
| H11 | Xử lý bất đồng bộ được nhận | 202 | Tracking URI nếu có | operationId, cuối cùng hội tụ |

Các status ở H03 và H09 **là giả định của ví dụ**, không phải mặc định cho mọi API. Test nên xuất phát từ hợp đồng đã thống nhất.

## 7. JUnit + MockMvc + PostgreSQL Testcontainers: kiểm tra bốn phần và DB

### 7.1. Giả định để ví dụ có nghĩa

Ứng dụng Spring Boot 3.1+/Spring MVC có:

- `POST /orders` nhận JSON `sku` và `quantity`, header `Idempotency-Key` và `X-Correlation-Id`.
- Khi thành công trả 201, `Location: /orders/{orderId}`, `Content-Type: application/json`, echo correlation header, body `orderId/sku/quantity/status`.
- PostgreSQL lưu `orders(id UUID, request_key UUID, sku VARCHAR, quantity INT, status VARCHAR)`.
- Schema đã được migration; controller/service/repository thật; không có dependency ngoài bắt buộc trong kịch bản này.
- Nếu security bật, test chuẩn bị authentication/CSRF theo policy.

Đây là **schema/hợp đồng giả định để minh họa**, không phải code có thể dán vào bất kỳ repository và chạy ngay.

### 7.2. Lớp test kiểm tra response và trạng thái sau xử lý

```java
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderHttpContractIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper objectMapper;

    @Test
    void createOrderReturnsConsistentStatusHeadersAndBody()
            throws Exception {
        UUID requestKey = UUID.randomUUID();
        String correlationId = "it-" + UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID();

        try {
            MvcResult result = mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .header("Idempotency-Key", requestKey.toString())
                    .header("X-Correlation-Id", correlationId)
                    .content("""
                            {"sku":"%s","quantity":2}
                            """.formatted(sku)))
                .andExpect(status().isCreated())
                .andExpect(header().exists("Location"))
                .andExpect(header().string(
                        "X-Correlation-Id", correlationId))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.sku").value(sku))
                .andExpect(jsonPath("$.quantity").value(2))
                .andExpect(jsonPath("$.status").value("CREATED"))
                .andExpect(jsonPath("$.orderId").isString())
                .andReturn();

            JsonNode body = objectMapper.readTree(
                    result.getResponse().getContentAsString());
            UUID orderId = UUID.fromString(
                    body.path("orderId").asText());

            assertThat(result.getResponse().getHeader("Location"))
                    .isEqualTo("/orders/" + orderId);

            Integer rows = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM orders
                    WHERE id = ? AND request_key = ?
                      AND sku = ? AND quantity = 2
                      AND status = 'CREATED'
                    """, Integer.class, orderId, requestKey, sku);
            assertThat(rows).isEqualTo(1);
        } finally {
            // Dọn dữ liệu đúng request; mở rộng nếu schema có FK/outbox.
            jdbc.update(
                    "DELETE FROM orders WHERE request_key = ?",
                    requestKey);
        }
    }
}
```

### 7.3. Test trên đã chứng minh gì?

1. Request đi qua Spring MVC handler mapping, JSON binding, controller và các bean thật được nạp.
2. Response status, Location, correlation header, Content-Type và body khớp hợp đồng.
3. Location trỏ đến chính ID trong body, không phải ID cố định.
4. PostgreSQL Testcontainers chứa row ứng với ID/request key/SKU đã trả.

**Ranh giới chưa được kiểm tra:** MockMvc không mở HTTP listening socket. Bài test này cũng chưa chứng minh Kafka đã nhận event, payment provider ngoài đã xử lý, TLS/gateway hoặc browser thực thi CORS.

### 7.4. Cẩn thận với transaction

Đoạn code cố ý **không** gắn `@Transactional` lên method JUnit. Trong MockMvc đồng bộ, một transaction của test có thể bao trùm thao tác service và rollback ở cuối method, khiến test đọc được dữ liệu chưa commit. Điều đó hữu ích cho một số mục tiêu nhưng không chứng minh hành vi sau commit. Khi cần ranh giới HTTP/commit thật, bổ sung bài `RANDOM_PORT` với cleanup riêng.

## 8. Kiểm tra cùng hợp đồng qua server HTTP thật

`@SpringBootTest(webEnvironment = RANDOM_PORT)` khởi động server trên một cổng ngẫu nhiên. `TestRestTemplate` gửi request HTTP thật; code dưới là **thân một phương thức test**, giả định lớp đã khai báo PostgreSQL container qua `@ServiceConnection` và đã inject `http`/`jdbc`:

```java
String sku = "SKU-" + UUID.randomUUID();
UUID requestKey = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.set("Idempotency-Key", requestKey.toString());
headers.set("X-Correlation-Id", correlationId);

HttpEntity<Map<String, Object>> request = new HttpEntity<>(
        Map.of("sku", sku, "quantity", 2), headers);

try {
    ResponseEntity<Map> response = http.postForEntity(
            "/orders", request, Map.class);

    assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
    assertThat(response.getHeaders().getContentType())
            .isNotNull();
    assertThat(response.getHeaders().getContentType()
            .isCompatibleWith(MediaType.APPLICATION_JSON)).isTrue();
    assertThat(response.getHeaders().getFirst("X-Correlation-Id"))
            .isEqualTo(correlationId);

    assertThat(response.getBody()).isNotNull();
    UUID id = UUID.fromString(
            (String) response.getBody().get("orderId"));

    URI location = response.getHeaders().getLocation();
    assertThat(location).isNotNull();
    assertThat(location.getPath()).isEqualTo("/orders/" + id);

    Integer rows = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE id = ? AND request_key = ? AND sku = ?
            """, Integer.class, id, requestKey, sku);
    assertThat(rows).isEqualTo(1);
} finally {
    jdbc.update("DELETE FROM orders WHERE request_key = ?",
            requestKey);
}
```

Imports cần trong lớp: `Map`, `UUID`, `URI`, `HttpHeaders`, `MediaType`, `HttpEntity`, `HttpStatus`, `ResponseEntity` và AssertJ. Dữ liệu, endpoint, schema và security contract phải khớp ứng dụng.

### 8.1. MockMvc và RANDOM_PORT khác nhau ở đâu?

| Tiêu chí | MockMvc | RANDOM_PORT với HTTP client |
| --- | --- | --- |
| Spring MVC binding/validation | Có | Có |
| Controller/service/repository thật | Có, khi context có bean thật | Có, khi context có bean thật |
| Kiểm tra status/header/type/body | Có | Có |
| HTTP socket/server connector | Không | **Có** |
| Test transaction có thể bao trùm request đồng bộ | Có thể | Không tự bao trùm server thread |
| PostgreSQL Testcontainers | Có | Có |
| Browser, gateway, TLS production | Không tự chứng minh | Không tự chứng minh |

### 8.2. Cleanup sau HTTP thật

Với `RANDOM_PORT`, transaction của server chạy ở thread khác. `@Transactional` trên JUnit method **không rollback** dữ liệu mà HTTP request đã commit. Seed fixture cần commit trước khi request thực đọc nó; sau response, đối chiếu DB và cleanup theo khóa đã tạo. Với outbox/worker bất đồng bộ, đợi worker hoàn tất hoặc cô lập resource để tránh race khi cleanup.

## 9. Response lỗi: ProblemDetail và bảo mật dữ liệu

Một hợp đồng lỗi hữu ích cần đồng thời:

- Status chính xác và ổn định.
- Media type đã công bố, ví dụ `application/problem+json`.
- Cấu trúc lỗi như `type`, `title`, `status`, `detail`, `instance` khi dùng Problem Details.
- Correlation ID hoặc error code mà client có thể tra cứu.
- Không chứa stack trace, query SQL, token, password hoặc thông tin người dùng khác.
- Không sinh tác dụng phụ thành công sau lỗi validation/auth.

Ví dụ minh họa:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
X-Correlation-Id: it-invalid-001

{
  "type": "https://errors.example.test/invalid-order",
  "title": "Invalid order",
  "status": 400,
  "detail": "quantity must be positive",
  "instance": "/orders"
}
```

Spring Framework cung cấp `ProblemDetail`, nhưng controller advice và cách cấu hình của từng dự án quyết định field/media type cụ thể. Đừng giả định mọi exception của Spring Boot mặc định trả đúng JSON ở trên.

Test minh họa khi ứng dụng **chủ đích** trả Problem Details cho validation:

```java
mvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_PROBLEM_JSON)
        .header("Idempotency-Key", UUID.randomUUID().toString())
        .content("""
                {"sku":"BOOK-1","quantity":0}
                """))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentType(
            MediaType.APPLICATION_PROBLEM_JSON))
    .andExpect(jsonPath("$.status").value(400))
    .andExpect(jsonPath("$.title").isString())
    .andExpect(jsonPath("$.detail").isString());
```

Nếu ứng dụng có Spring Security/CSRF, cần cấp authentication/CSRF phù hợp để request đi đến validation, không bị filter chặn `403` trước đó. Với bài integration test đầy đủ, kiểm tra thêm không có row mới được lưu vào DB.

### 9.1. Đừng sao chép status của dependency ngoài một cách mù quáng

Provider thanh toán trả HTTP 503 không bắt buộc Order API cũng trả 503. Theo contract, ứng dụng có thể:

- Trả 503 vì không thể xử lý request và việc retry an toàn.
- Trả 202 nếu đã nhận yêu cầu và workflow còn tiếp tục.
- Trả trạng thái nghiệp vụ PENDING/UNKNOWN để thực hiện reconciliation.

Test phải assert **điều ứng dụng hứa với client**, đồng thời xác minh DB/compensation/idempotency theo rủi ro. HTTP stub có thể ép lỗi provider; sandbox test riêng cần chứng minh hợp đồng thật khi cần.

## 10. Conditional HTTP, cache và header phát sinh

### 10.1. ETag và 304

Nếu API có `ETag`:

1. Gọi GET lần đầu, assert 200 và ETag.
2. Gửi lại `If-None-Match` với giá trị ETag nhận được.
3. Nếu representation không đổi, assert 304 và body rỗng.
4. Thay đổi order rồi gọi GET lại, assert representation/ETag theo quy tắc version.

Không yêu cầu ETag cho mọi endpoint. Khi có, test nên kiểm tra **quan hệ giữa hai request**, không chỉ header tồn tại.

### 10.2. Cache-Control cho dữ liệu nhạy cảm

Nếu response chứa thông tin nhạy cảm và contract yêu cầu `Cache-Control: no-store`, assert trực tiếp header. Không gắn “mọi JSON API phải no-store” thành quy luật; dữ liệu public có thể cache hợp lệ.

### 10.3. Retry-After

`Retry-After` có thể chứa số giây hoặc HTTP-date theo quy tắc của header. Nếu service phát 429/503 có hướng dẫn retry, test nên parse được giá trị theo format được hỗ trợ và không hardcode một thời điểm tuyệt đối dễ lỗi khi CI clock chênh lệch.

### 10.4. Date/Content-Length và chi tiết transport

Không assert byte-length cố định nếu server có nén, chunked transfer hoặc proxy. Không assert thứ tự header vì nó không phải hợp đồng ổn định cho hầu hết API. Với nội dung truyền thực, nếu muốn kiểm tra compression/TLS/connector, thiết kế bài `RANDOM_PORT` riêng có cấu hình đúng ranh giới.

## 11. Từ response đến dữ liệu sau commit và messaging

Một kịch bản tích hợp có thể có luồng:

```mermaid
flowchart LR
    Client["JUnit HTTP client / MockMvc"] --> API["Order API"]
    API --> Service["OrderService"]
    Service --> DB[("PostgreSQL Testcontainers")]
    Service --> Outbox["Outbox writer"]
    Outbox --> DB
    DB --> Relay["Outbox relay"]
    Relay --> Kafka["Kafka"]
    Kafka --> Consumer["Consumer"]
    Consumer --> Projection[("Read model")]
    API --> Response["Status / headers / type / body"]
    Response --> HTTPAssert["HTTP assertions"]
    DB --> DBAssert["Post-commit assertions"]
    Projection --> AsyncAssert["Eventually-consistent assertions"]
```

Ba mức bằng chứng phải được phân biệt:

1. **Response đúng:** client nhận đúng status/header/type/body.
2. **Transaction đúng:** database thực có dữ liệu/quan hệ đúng sau commit.
3. **Bất đồng bộ đúng:** broker/consumer và read model có tác dụng phụ đúng sau khi hệ thống hội tụ.

Một outbox row **không** chứng minh Kafka đã nhận event. HTTP 201 **không** chứng minh consumer xử lý xong. Nếu một test thực sự bao gồm projection bất đồng bộ, dùng polling có deadline:

```java
// Minh họa khi Awaitility, jdbc và orderId đã có trong test.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    String state = jdbc.queryForObject("""
            SELECT status FROM order_read_model
            WHERE order_id = ?
            """, String.class, orderId);
    assertThat(state).isEqualTo("CREATED");
});
```

Nếu read model chưa có row, thiết kế query trả Optional/list rỗng rồi assert bên trong polling để phân biệt “chưa hội tụ” với lỗi truy vấn. Đừng thay bằng `Thread.sleep(...)` cố định.

## 12. Độ ổn định trên CI và những bẫy assertion

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Chỉ assert `is2xxSuccessful()` | 200, 201, 202 và 204 bị đánh đồng | Assert mã status cụ thể |
| Không assert Content-Type | Có thể vô tình trả HTML/text | Assert media type theo contract |
| Hardcode ID trong Location | Flaky hoặc không bắt quan hệ ID | Parse body ID và so với header |
| So raw JSON string | Fail vì whitespace/thứ tự field | `jsonPath` hoặc Jackson |
| Mong body `{}` khi 204 | Sai hợp đồng HTTP | Assert body rỗng |
| Kiểm tra field null như field absent | Không bắt bug serialization | Phân biệt bằng `JsonNode` |
| Mọi lỗi đều map 500 | Client không phân biệt validation/auth/retry | Mapping rõ từng nhóm lỗi |
| Trả stack trace/secret ra body | Rò rỉ thông tin | Response lỗi an toàn |
| Assert 201 rồi kết luận DB commit | Có thể có lỗi persistence | Truy vấn PostgreSQL thật |
| Outbox có row nên coi Kafka đã nhận | Bỏ qua relay/consumer | Broker/consumer test riêng |
| Dùng rollback JUnit cho live HTTP | DB server đã commit | Cleanup explicit/DB riêng |
| Không chuẩn bị security/CSRF | Test 400 có thể nhận 403 | Cấu hình đúng nhánh test |
| So Date/Content-Length cố định | Flaky theo server/proxy | Chỉ assert phần contract |
| Dùng sleep để đợi async | Thất bại ngẫu nhiên | Polling có deadline |

### 12.1. Fixture và định danh riêng

Sinh `Idempotency-Key`, `requestId`, `sku` hoặc `eventId` riêng cho từng test. Nếu nhiều runner dùng chung PostgreSQL/Redis/Kafka, cần namespace/key/correlation ID riêng, không dùng một mã cố định cho mọi invocation.

### 12.2. Cleanup theo quyền sở hữu

Dọn dữ liệu test theo request key và thứ tự foreign key; không `TRUNCATE` bảng chung. Với HTTP server thật, server transaction được commit độc lập với test method. Nếu worker bất đồng bộ có thể ghi thêm dữ liệu, cần phối hợp completion/cleanup hoặc cô lập database/schema.

### 12.3. Chẩn đoán khi response sai

Khi mong 400 nhưng nhận 403, kiểm tra security filter và CSRF trước khi kết luận controller validation lỗi. Khi mong Problem JSON nhưng nhận HTML, kiểm tra endpoint mapping, error handler hoặc proxy. Báo cáo CI nên chỉ ra actual status, media type, correlation ID và phần body **đã che dữ liệu nhạy cảm**.

## 13. Bài tập: thiết kế hợp đồng của Enrollment API

Giả sử `POST /enrollments` tạo enrollment và outbox trong PostgreSQL. Khi thành công, API trả `201`, `Location: /enrollments/{id}`, `Content-Type: application/json` và body:

```json
{
  "enrollmentId": "e1c9222c-214f-4a84-80e7-68049b09805d",
  "courseId": "course-42",
  "state": "ENROLLED"
}
```

Các nhánh cần kiểm thử: thiếu `courseId`, đăng ký trùng, chưa xác thực, không đủ quyền, và một API nhận xử lý bất đồng bộ trả 202.

| Case | Status | Headers / type | Body | Bằng chứng ngoài response |
| --- | --- | --- | --- | --- |
| Thành công | 201 | Location đúng ID, JSON | enrollmentId, courseId, ENROLLED | 1 enrollment và 1 outbox row |
| Thiếu courseId | 400 | Problem JSON theo contract | Mã lỗi field courseId | Không ghi DB |
| Đăng ký trùng | 409 | Problem JSON | Mã conflict | Không sinh row thứ hai |
| Chưa xác thực | 401 | WWW-Authenticate nếu scheme yêu cầu | Body an toàn | Không ghi DB |
| Không đủ quyền | 403 | Theo security policy | Không lộ dữ liệu khác | Không ghi DB |
| Đã nhận để xử lý async | 202 | Tracking/Location nếu có | operationId và PENDING | Kiểm tra hội tụ khi thuộc phạm vi |

**Thực hành:**

1. Viết MockMvc test cho validation và 409, bảo đảm security config không che nhánh lỗi cần kiểm tra.
2. Viết `RANDOM_PORT` + PostgreSQL Testcontainers test cho case tạo thành công; parse `enrollmentId`, so với Location và truy vấn DB sau commit.
3. Với case 202, xác định bằng chứng nào chứng minh operation hoàn tất; dùng polling có deadline, không suy từ HTTP status.
4. Kiểm tra response lỗi không chứa token/password/stack trace.
5. Cô lập dữ liệu bằng `requestId`/UUID và cleanup đúng những row test sở hữu.

### Câu hỏi tự đánh giá

1. **HTTP 201 có tự chứng minh DB đã commit không?** Không; cần bằng chứng từ trạng thái persistence thực.
2. **Vì sao Location phải nhất quán với ID trong body?** Vì client dùng Location để truy cập đúng tài nguyên vừa được tạo.
3. **Vì sao text/html là lỗi nếu contract bắt buộc Problem JSON?** Vì media type thuộc response contract và client có thể parse theo nó.
4. **Vì sao không trả JSON body trong 204?** Vì đó là status không có representation body.
5. **HTTP 202 có bảo đảm Kafka consumer đã xử lý không?** Không; cần xác minh workflow riêng.
6. **Vì sao không so timestamp tuyệt đối chính xác đến millisecond?** Vì latency, clock và precision thay đổi; nên assert định dạng/khoảng hợp đồng.

## 14. Checklist trước khi hoàn tất HTTP integration test

- [ ] Tôi biết status cụ thể cho từng outcome, không gom tất cả 2xx/4xx.
- [ ] Header Location, correlation ID, caching, ETag, Retry-After chỉ được assert khi là một phần của contract.
- [ ] Request có Content-Type/Accept đúng; response media type được kiểm tra.
- [ ] JSON body được kiểm tra theo schema/kiểu/giá trị, không dựa vào thứ tự field.
- [ ] Null/missing, thứ tự mảng và dynamic ID được xác minh theo semantics công bố.
- [ ] Trường hợp 204/304 không bị ép có JSON body.
- [ ] Response lỗi đúng status/type/body, không lộ nội dung nhạy cảm.
- [ ] Tôi phân biệt MockMvc (không socket) và HTTP client tới server RANDOM_PORT (có socket).
- [ ] Nếu cần chứng minh persistence, có truy vấn PostgreSQL thật sau commit.
- [ ] Nếu cần chứng minh messaging, có test broker/consumer và polling riêng.
- [ ] Fixture, request key và correlation ID riêng; cleanup chỉ xóa dữ liệu do test sở hữu.
- [ ] Security/CSRF, Spring context và Testcontainers lifecycle được chuẩn bị đúng.
- [ ] CI báo lỗi có actual status, content type, header/body liên quan nhưng không in secret.

## Ghi nhớ

Một response HTTP có **bốn phần khác nhau nhưng cùng tạo thành hợp đồng**: **status** phân loại kết quả; **headers** mang metadata cho client; **Content-Type** chỉ định representation; và **response body** chứa dữ liệu hoặc lỗi. Trong Spring MVC, JUnit với MockMvc cho phép kiểm tra nhanh từng phần, còn `@SpringBootTest(RANDOM_PORT)` bổ sung ranh giới HTTP thực. Khi kết hợp PostgreSQL Testcontainers, fixture và assertion sau commit, bài integration test còn xác minh điều hệ thống thật sự đã làm phía sau response — nền tảng để bộ kiểm thử chính xác và tái lập được trong CI.
