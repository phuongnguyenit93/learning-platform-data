# Kiểm thử proxy và giới hạn so với client sinh từ OpenAPI

> **Chương:** HTTP Interface  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức, phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Java 17+, Spring Framework 6.1+ với `@HttpExchange`, `HttpServiceProxyFactory`, `RestClientAdapter` hoặc `WebClientAdapter`. Đối chiếu với client được tạo từ OpenAPI bằng công cụ code generation, không ràng buộc vào một generator hoặc template cụ thể.

## 1. Vấn đề: một interface trông đúng chưa chắc gửi request đúng

Giả sử ứng dụng có một HTTP Interface:

```java
@HttpExchange(url = "/v1/items", accept = "application/json")
interface InventoryApi {
    @GetExchange("/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
```

Chỉ nhìn chữ ký trên, chúng ta **chưa xác minh** được:

- Proxy Java được tạo từ interface có thật sự phát `GET /v1/items/{sku}` hay không.
- URI template có được encode đúng khi `sku` chứa dấu cách, `+`, `/` hoặc Unicode không.
- Base URL được dùng có đúng máy chủ đối tác, đúng môi trường và đúng scheme HTTPS không.
- Bearer token, correlation ID, tenant header có được gửi đúng scope không.
- HTTP `404`, `429`, `503`, body rỗng `204` và lỗi TCP/TLS được xử lý ra sao.
- `ItemDto` có khớp JSON thực tế, required fields và schema version mà nhà cung cấp công bố không.
- Retry, redirect, proxy mạng, timeout và connection pool có hoạt động như kỳ vọng không.

Ngược lại, giả sử nhóm sử dụng **client Java sinh từ OpenAPI**. Dù máy sinh code có thể tạo method, DTO, enum, đường dẫn và mã xử lý serialization, vẫn phải xác minh code được sinh **đúng với server và môi trường mạng đang chạy**. OpenAPI có thể không đầy đủ, bị trễ so với implementation, hoặc có nhiều trường hợp đặc biệt mà generator chưa xử lý đúng.

**Thông điệp chính:** Cả proxy HTTP Interface và client sinh từ OpenAPI đều là các cách xây **lớp client**; không cách nào thay thế kiểm thử HTTP contract thật, bảo mật, resilience và vòng đời tài nguyên.

### Mục tiêu học tập

Sau bài này bạn có thể:

1. Phân biệt **Java dynamic proxy của HTTP Interface** với **forward proxy của mạng**; kiểm thử đúng hai cấp.
2. Tạo proxy bằng `HttpServiceProxyFactory`; không nhầm việc mock Java interface với việc kiểm thử HTTP mapping.
3. Viết contract tests cho method, raw URI/query, headers, JSON, status, authentication và response types.
4. Kiểm thử cả proxy `RestClientAdapter` (blocking) lẫn `WebClientAdapter` (reactive/subscription).
5. Phân tích sự khác nhau về nguồn hợp đồng, sinh DTO, schema validation, nullable/polymorphism, error handling giữa HTTP Interface thủ công và OpenAPI codegen.
6. Tổ chức test parity, kiểm soát drift và pin generator/version trong CI.
7. Quyết định nên dùng HTTP Interface, OpenAPI-generated client hay kết hợp hai cách dựa trên độ ổn định và chất lượng contract của provider.

## 2. Hai nghĩa của từ “proxy” cần tách rõ

Trong module HTTP client, từ **proxy** có thể chỉ hai thành phần hoàn toàn khác nhau:

| Thành phần | Nó làm gì? | Ví dụ | Kiểm thử cần thiết |
| --- | --- | --- | --- |
| **Java proxy / HTTP service proxy** | Chuyển lời gọi phương thức trên interface thành HTTP exchange | `HttpServiceProxyFactory.createClient(InventoryApi.class)` | Mapping method, URL, headers, body, return types và lỗi |
| **Forward proxy / egress proxy** | Máy chủ trung gian trong đường mạng giữa client và origin | `proxy.corp.example:3128`, HTTP CONNECT | Định tuyến, authentication `407`, TLS tunnel, timeout, bypass và credential boundary |

HTTP Interface không tự triển khai một forward proxy. Nó chỉ tạo Java object thực thi lời gọi bằng `RestClient` hoặc `WebClient`, và **HTTP transport phía dưới** mới quyết định đi trực tiếp hay qua proxy mạng.

```mermaid
flowchart LR
    S["InventoryService"] --> I["InventoryApi interface<br/>@HttpExchange"]
    I --> P["Java HTTP service proxy<br/>HttpServiceProxyFactory"]
    P --> A["RestClientAdapter<br/>hoặc WebClientAdapter"]
    A --> T["HTTP transport<br/>TLS, timeout, pooling"]
    T --> N{"Network route"}
    N -- "Direct" --> O["Origin API"]
    N -- "Forward proxy" --> F["Egress proxy<br/>có thể trả 407"]
    F --> O
```

Một test chỉ mock method `inventoryApi.find("P-42")` **không đi qua Java HTTP proxy** và cũng **không đi qua mạng**. Nó có thể kiểm tra service gọi đúng interface, nhưng không kiểm tra annotation có hoạt động.

## 3. HTTP Interface proxy và OpenAPI-generated client không phải hai lựa chọn loại trừ tuyệt đối

### 3.1. Hai nguồn xây hợp đồng

**HTTP Interface khai báo thủ công:** người phát triển viết interface Java và annotation như `@GetExchange`, `@RequestParam`, `@RequestBody`. Spring đọc metadata runtime và tạo proxy gọi HTTP.

**Client sinh từ OpenAPI:** một bản mô tả OpenAPI (YAML/JSON) được đưa vào generator để tạo code: API classes/interfaces, DTO models, serializers, cấu hình auth và/hoặc client wrappers, tùy ngôn ngữ, generator, library option và template.

```mermaid
flowchart TD
    H["Hướng A: HTTP Interface"] --> J["Java interface<br/>@HttpExchange + DTO thủ công"]
    J --> K["HttpServiceProxyFactory"]
    K --> T["HTTP transport"]

    O["Hướng B: OpenAPI codegen"] --> Y["OpenAPI YAML/JSON<br/>paths + schemas + security"]
    Y --> G["Generator + version + templates"]
    G --> C["Generated client + models"]
    C --> T
    T --> U["Actual upstream HTTP API"]
    U --> V["Contract + integration tests"]
```

**Lưu ý:** một số generator/template có thể tạo **Spring HTTP Interface** hoặc code dựa trên các thư viện HTTP phổ biến. Vì vậy, cần tách hai câu hỏi: “**Hợp đồng đến từ đâu?**” và “**Client thực thi HTTP bằng gì?**”. Không giả định cứ client sinh từ OpenAPI là dùng transport khác với HTTP Interface viết tay.

### 3.2. So sánh trách nhiệm

| Tiêu chí | Spring HTTP Interface tự viết | Client sinh từ OpenAPI |
| --- | --- | --- |
| Nguồn contract ban đầu | Java source + tài liệu/contract của provider | OpenAPI specification |
| Khai báo method và path | Annotation trong interface | Từ `paths` + HTTP operations |
| DTO/schema | Tự tạo hoặc dùng thư viện DTO riêng | Thường sinh models/enum từ `components.schemas` |
| Required/nullable/format | Chủ yếu do DTO, converter, validation tự viết | Có thể thể hiện trong schema và ảnh hưởng code sinh, nhưng mức thực thi phụ thuộc generator |
| Status/headers | Chọn return type và error mapping thủ công | Có thể sinh typed response hoặc exception wrappers, khác nhau theo template |
| Security schemes | Interceptor/filter/token provider tự cấu hình | Có thể sinh cấu hình từ OpenAPI security, vẫn phải cấp secret, quản lý refresh |
| Dễ tùy biến Java contract | Dễ khi số endpoint vừa phải | Sửa template/customizer hơn là sửa trực tiếp generated source |
| Drift khi upstream đổi | Thường phát hiện qua contract test / review | Có thể phát hiện qua diff spec, regeneration, compile/test |
| Cập nhật hàng trăm endpoints | Tốn công thủ công | Có lợi thế tự động hóa nếu spec tốt |
| Timeout/proxy/TLS/retry | Vẫn cần cấu hình | Vẫn cần cấu hình, không bảo đảm tự có |
| Rủi ro | Sai annotation, DTO thiếu field, encoding, không đồng nhất giữa adapters | Spec sai, template bug, generator upgrade, breaking code changes |

**Không đánh đồng generated code với kiểm chứng runtime.** Generator có thể tạo kiểu Java sát `required` hay enum, nhưng nó thường không thể bảo đảm server thật trả dữ liệu như schema, không bị lỗi giữa đường hoặc cung cấp đúng tính idempotent đã ghi trong tài liệu.

## 4. Dùng một API làm chuẩn để thiết kế kiểm thử

Giả sử provider có hợp đồng:

```http
GET /v1/items/P-42?warehouse=HCM HTTP/1.1
Host: inventory.example.test
Accept: application/json
X-Correlation-ID: req-42
Authorization: Bearer <access-token>
```

Các response có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "item-v7"

{"sku":"P-42","warehouse":"HCM","available":12}
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://inventory.example.test/problems/item-missing",
  "title": "Item not found",
  "status": 404,
  "detail": "No stock record for P-42"
}
```

Và endpoint tạo giữ hàng:

```http
POST /v1/reservations HTTP/1.1
Host: inventory.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-op-42

{"sku":"P-42","quantity":2}
```

Response `201 Created` có thể kèm `Location` hoặc `202 Accepted` với operation ID, tùy nghiệp vụ. HTTP `429` có thể có `Retry-After`. Các transport failures (DNS, TLS, TCP reset) **không phải** các response HTTP.

### 4.1. Bản mô tả OpenAPI tối thiểu để tham chiếu

Đây là trích đoạn minh họa **một phần** hợp đồng OpenAPI 3.0.3, không phải tệp spec đầy đủ của đối tác:

```yaml
openapi: 3.0.3
info:
  title: Inventory API
  version: 1.0.0
servers:
  - url: https://inventory.example.test
paths:
  /v1/items/{sku}:
    get:
      operationId: getItem
      parameters:
        - name: sku
          in: path
          required: true
          schema: { type: string }
        - name: warehouse
          in: query
          required: true
          schema: { type: string }
      responses:
        "200":
          description: Inventory item
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Item"
        "404":
          description: Item missing
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: { type: string, format: uri }
                  title: { type: string }
                  status: { type: integer }
  /v1/reservations:
    post:
      operationId: reserveItem
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/ReserveRequest"
      responses:
        "201":
          description: Reservation created
        "202":
          description: Reservation accepted for processing
components:
  schemas:
    Item:
      type: object
      required: [sku, warehouse, available]
      properties:
        sku: { type: string }
        warehouse: { type: string }
        available: { type: integer, format: int32 }
    ReserveRequest:
      type: object
      required: [sku, quantity]
      properties:
        sku: { type: string }
        quantity: { type: integer, minimum: 1 }
```

Spec trên giúp mô tả đường dẫn, query, kiểu dữ liệu và response codes; nhưng chưa bao gồm mọi quy tắc auth, timeouts, idempotency retention, retry, redirects và workflow outcome unknown. **OpenAPI không tự là một phép thử chứng minh server chạy đúng spec.**

## 5. Khai báo HTTP Interface cho API mẫu

### 5.1. Interface và DTO

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(
        url = "/v1",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface InventoryHttpApi {

    @GetExchange("/items/{sku}")
    ResponseEntity<ItemDto> getItem(
            @PathVariable("sku") String sku,
            @RequestParam("warehouse") String warehouse,
            @RequestHeader("X-Correlation-ID") String correlationId);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ReservationDto> reserve(
            @RequestBody ReserveRequest input,
            @RequestHeader("Idempotency-Key") String key);
}
```

DTO minh họa:

```java
// Đặt mỗi public top-level record ở file Java riêng.
public record ItemDto(
        String sku,
        String warehouse,
        int available) {}

public record ReserveRequest(String sku, int quantity) {}

public record ReservationDto(
        String reservationId,
        String state) {}
```

**Chú ý:** `record` là tiện cho ví dụ Java 17+, nhưng **không tự bảo đảm** body tuân thủ mọi ràng buộc OpenAPI. `int` không phân biệt một field `available` bị thiếu trong JSON với một giá trị 0 trong một số cấu hình deserialization; `quantity >= 1` chưa tự được thực thi chỉ vì kiểu là `int`. Cần validation/schema checks theo hợp đồng.

### 5.2. Tạo proxy từ RestClientAdapter

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .build();

InventoryHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(InventoryHttpApi.class);
```

Lời gọi `api.getItem(...)` thực hiện HTTP đồng bộ qua `RestClient`. URI, request factory, timeout, retry và credential phải được cấu hình ở client/adapter; annotation không tự cài chúng.

### 5.3. Phân biệt test proxy với test Java service

```java
// Đây là test business logic, KHÔNG PHẢI test HTTP Interface:
InventoryHttpApi api = org.mockito.Mockito.mock(InventoryHttpApi.class);
// when(api.getItem(...)).thenReturn(...);
```

Mockito mock hoàn toàn **bỏ qua `HttpServiceProxyFactory`**. Nó có ích khi kiểm tra rằng một service gọi đúng gateway contract, nhưng không phát hiện lỗi annotation `@GetExchange("/item/{sku}")` (thiếu chữ `s`) hoặc thiếu `@RequestHeader`.

Muốn kiểm tra HTTP Interface, test phải tạo proxy **thật** và cho nó gọi một HTTP client được gắn mock request factory hoặc HTTP server.

## 6. Kim tự tháp kiểm thử: từ proxy đến đường mạng thật

| Lớp test | Ví dụ công cụ | Bằng chứng nhận được | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **Domain unit test** | Mockito trên `InventoryHttpApi`/gateway | Service xử lý result/error đúng | Annotation, serialization và network path |
| **HTTP proxy mapping test** | `HttpServiceProxyFactory` + `MockRestServiceServer` | Method, URI, headers, body, converter, status | DNS, proxy, TLS, pool, socket errors |
| **HTTP wire integration test** | JDK `HttpServer`, MockWebServer, WireMock | Request thực sự phát và phản hồi qua TCP loopback | Toàn bộ hạ tầng production |
| **Reactive subscription test** | `WebClientAdapter` + `StepVerifier` + server | Request phát khi subscribe; số attempts/side effects | QoS khi tải thật |
| **Network/proxy/fault test** | Forward proxy test, TLS server, fault injection | CONNECT, 407, timeout, reset, redirects | Mọi lỗi ngẫu nhiên trên Internet |
| **Provider contract/environment test** | Sandbox đối tác, staging, canary production | Tương thích triển khai provider thực tế | Tất cả trường hợp tương lai |

**Một kiểm thử có giá trị khi biết chính xác nó chứng minh gì và không chứng minh gì.** Proxy mapping test chạy bằng Spring mock request factory có thể qua mà production vẫn lỗi do proxy egress, certificate, pool chờ lease hoặc HTTP version.

### 6.1. Mô hình test theo chứng cứ

```mermaid
flowchart TD
    A["Interface Java + DTO / OpenAPI spec"] --> B["Proxy mapping tests<br/>method, URL, headers, body"]
    B --> C["HTTP server tests<br/>thực sự có requests trên wire"]
    C --> D["Fault / security tests<br/>timeout, TLS, proxy 407, redirect"]
    D --> E["Provider sandbox<br/>real schemas and behavior"]
    E --> F["Production canary<br/>metrics + rollback"]
```

Không cần chạy test chậm ở mọi lần save code. Nhưng trước khi publish/giao dịch thật, phải có đủ các lớp tương ứng với rủi ro của tích hợp.

## 7. Test RestClientAdapter: method, path, query, header và JSON body

### 7.1. Kiểm thử bằng MockRestServiceServer

Ví dụ JUnit Jupiter với `spring-test` và Spring Framework 6.1+; tạo RestClient từ **cùng builder đã bind mock server**, sau đó tạo **proxy thật**:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response
        .MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryHttpProxyContractTest {

    @Test
    void getMapsMethodPathQueryHeaderAndResponse() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder.build();
        InventoryHttpApi proxy = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(client))
                .build()
                .createClient(InventoryHttpApi.class);

        server.expect(requestTo(
                    "https://inventory.example.test"
                    + "/v1/items/P-42?warehouse=HCM"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        "X-Correlation-ID", "req-42"))
                .andExpect(header(
                        HttpHeaders.ACCEPT, "application/json"))
                .andRespond(withSuccess(
                        "{\"sku\":\"P-42\","
                        + "\"warehouse\":\"HCM\","
                        + "\"available\":12}",
                        MediaType.APPLICATION_JSON)
                        .header(HttpHeaders.ETAG, "\"item-v7\""));

        ResponseEntity<ItemDto> response =
                proxy.getItem("P-42", "HCM", "req-42");

        assertEquals(200, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertEquals("P-42", response.getBody().sku());
        assertEquals(12, response.getBody().available());
        assertEquals("\"item-v7\"",
                response.getHeaders().getETag());
        server.verify();
    }
}
```

**Test này phát hiện được:** đổi nhầm GET thành POST, thiếu đoạn `/v1/items`, bind sai `{sku}`, quên warehouse, thiếu correlation header, Accept không phù hợp hoặc body decode sai.

**Test này không phát hiện được:** DNS, TLS certificate, CONNECT qua proxy, max connections, socket reuse và behavior của provider thật. `MockRestServiceServer` can thiệp tầng Spring request factory thay vì gửi qua mạng.

### 7.2. POST và Idempotency-Key

Test POST nên xác minh ít nhất:

```java
// Mẫu assertions dùng với MockRestServiceServer
// (đặt trong test đã tạo builder, server, proxy như ở trên).
server.expect(requestTo(
        "https://inventory.example.test/v1/reservations"))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header("Idempotency-Key", "reserve-op-42"))
    .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.sku").value("P-42"))
    .andExpect(jsonPath("$.quantity").value(2))
    .andRespond(withStatus(org.springframework.http.HttpStatus.CREATED)
            .contentType(MediaType.APPLICATION_JSON)
            .header("Location",
                    "https://inventory.example.test/v1/reservations/R-42")
            .body("{\"reservationId\":\"R-42\","
                    + "\"state\":\"CONFIRMED\"}"));

ResponseEntity<ReservationDto> created =
        proxy.reserve(new ReserveRequest("P-42", 2),
                "reserve-op-42");
assertEquals(201, created.getStatusCode().value());
assertNotNull(created.getHeaders().getLocation());
server.verify();
```

Đây là **đoạn nối tiếp** với các biến `server`, `proxy` đã được tạo trong test, không phải một class Java độc lập. Nó kiểm tra **JSON wire contract**, không chỉ so sánh DTO truyền vào một mock method.

`Idempotency-Key` chỉ có tác dụng nếu upstream công bố quy tắc lưu/so khớp key. Test sự hiện diện của header không chứng minh server sẽ không tạo giao dịch trùng sau timeout.

### 7.3. Không để test chỉ bám implementation

Nếu test tạo proxy **cùng annotation** rồi chỉ xác nhận “không có exception”, nó có thể bỏ sót sai lệch contract. Để test thật sự hữu ích:

- Expected URL phải đến từ **contract đã thống nhất**, không được xây bằng chính method tạo URL của implementation.
- Với response, dùng JSON/headers có giá trị cụ thể; không trả về một object mock mà không qua converter.
- Với endpoint dynamic, kiểm tra raw method/path/query/content type, không chỉ body DTO sau decode.
- Với API có nhiều operations, mỗi phép HTTP method cần ít nhất một test đặc trưng.
- Các trường bắt buộc trong DTO phải được kiểm tra cả khi thiếu và khi sai kiểu.

## 8. Test raw URI và encoding: trường hợp một ký tự làm lệch contract

Một lỗi phổ biến ở HTTP Interface thủ công là route và query trông đúng với `"P-42"` nhưng sai khi có:

```text
sku = "team/a"
search = "c++ & java"
customer = "Nguyễn Văn A"
```

Khi encode:

- Trong **path segment**, dấu `/` mang nghĩa phân cách; `%2F` là byte encoding có thể bị proxy/server decode hoặc từ chối.
- Trong **query**, dấu `&` tách tham số, `=` ngăn key/value, `+` đôi khi bị giải là dấu cách theo form-style decoder.
- Dấu cách có thể xuất hiện dưới dạng `%20` hoặc `+` tùy kiểu encoding/hợp đồng.
- Unicode cần percent encoding UTF-8 nhất quán.
- Nếu đầu vào đã encode, encode lần nữa có thể làm `%2B` thành `%252B`.

### 8.1. Ma trận kiểm thử URI

| Giá trị test | Nguy cơ | Cần xác nhận ở phía server |
| --- | --- | --- |
| `P-42` | Baseline | Route và query đúng |
| `team/a` | Slash trong ID | Có bị tách thành hai path segments không |
| `c++ & java` | Plus, dấu cách, ampersand | Raw query và giá trị decode đúng hợp đồng |
| `Nguyễn Văn A` | Unicode/dấu cách | Byte UTF-8 percent-encoded hợp lệ |
| `50%off` | Dấu `%` | Không double encode hoặc giữ percent sequence không hợp lệ |
| `tag=a&tag=b` | Query lặp | Số tham số và thứ tự nếu upstream yêu cầu |
| `?x=1#frag` | Reserved characters | Không trở thành query/fragment ngoài ý muốn |
| Chuỗi dài bất thường | URI length | Giới hạn/báo lỗi theo hợp đồng, không log dữ liệu nhạy cảm |

### 8.2. Kiểm tra raw request bằng HttpServer

Ví dụ Java 17+ dùng `com.sun.net.httpserver.HttpServer` trên loopback để nhìn thấy request thực, không phụ thuộc Internet:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class WireUriContractTest {

    @Test
    void capturesRealPathAndQueryOnWire() throws Exception {
        AtomicReference<String> rawPath = new AtomicReference<>();
        AtomicReference<String> rawQuery = new AtomicReference<>();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items", exchange -> {
            rawPath.set(exchange.getRequestURI().getRawPath());
            rawQuery.set(exchange.getRequestURI().getRawQuery());
            byte[] payload =
                    "{\"sku\":\"P-42\",\"warehouse\":\"HCM\","
                    + "\"available\":12}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, payload.length);
            try (var out = exchange.getResponseBody()) {
                out.write(payload);
            }
        });
        server.start();

        try {
            String base = "http://127.0.0.1:"
                    + server.getAddress().getPort();
            RestClient rest = RestClient.builder()
                    .baseUrl(base)
                    .build();
            InventoryHttpApi proxy = HttpServiceProxyFactory
                    .builderFor(RestClientAdapter.create(rest))
                    .build()
                    .createClient(InventoryHttpApi.class);

            var result = proxy.getItem("P-42", "HCM", "req-42");
            assertEquals(200, result.getStatusCode().value());
            assertEquals("/v1/items/P-42", rawPath.get());
            assertEquals("warehouse=HCM", rawQuery.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Test đơn giản chỉ dùng ký tự an toàn để cho thấy cách **thu raw path/query**. Hãy mở rộng fixture `c++ & java`, Unicode và dấu `/` với **expected raw URI được xác nhận từ API spec/provider**. Không tự viết test mong `%20` chỉ vì quen một thư viện, nếu server thực sự quy định kiểu khác.

Test HTTP plaintext tại `127.0.0.1` **chỉ dành cho integration test local**, không phải hướng dẫn chạy production không TLS.

## 9. Test response semantics: 200, 201, 202, 204 và lỗi HTTP

Nếu interface trả `ItemDto`, nó thường làm mất thông tin status/headers mà caller có thể cần. Với API có `Location`, `ETag`, `Retry-After` hoặc asynchronous operations, hãy xem xét `ResponseEntity<T>` hoặc domain result rõ ràng.

### 9.1. Vì sao chỉ test 200 là chưa đủ?

| Trường hợp | Response HTTP | Điều cần chứng minh |
| --- | --- | --- |
| GET thành công | `200` + JSON + `ETag` | DTO và ETag đúng |
| POST tạo resource | `201` + `Location` | Trả đúng status/Location; không bỏ mất URI resource |
| POST chấp nhận tác vụ | `202` + operation ID | Không báo job nghiệp vụ đã hoàn tất |
| DELETE thành công | `204 No Content` | Không parse JSON body; trả kết quả rỗng hợp lệ |
| Điều kiện cache | `304 Not Modified` | Đọc validator/cache contract, không coi 304 như 200 body |
| Không tìm thấy | `404` + Problem Details | Mapping đúng domain, không trả DTO null bất ngờ |
| Token không hợp lệ | `401` | Không refresh vô hạn hoặc gửi token nhầm audience |
| Thiếu quyền | `403` | Không retry 403 giống 503 |
| Xung đột | `409` hoặc `412` | Trả lỗi conflict/precondition có ý nghĩa |
| Rate limit | `429` + `Retry-After` | Có giới hạn backoff; không retry POST mù |
| Gateway lỗi | `502`/`503`/`504` | Có status thật, phân biệt transport exception |

### 9.2. Test 404 với RestClientAdapter

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match
        .MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response
        .MockRestResponseCreators.withStatus;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.client.HttpClientErrorException;

// Đặt trong test đã cấu hình server + proxy như mục 7.
server.expect(requestTo(
        "https://inventory.example.test/v1/items/missing"
        + "?warehouse=HCM"))
    .andRespond(withStatus(HttpStatus.NOT_FOUND)
        .contentType(MediaType.valueOf("application/problem+json"))
        .body("{\"type\":\"about:blank\","
                + "\"title\":\"Not Found\","
                + "\"status\":404}"));

assertThrows(HttpClientErrorException.NotFound.class,
        () -> proxy.getItem("missing", "HCM", "req-42"));
server.verify();
```

Đoạn nối tiếp giả định không có custom status handler thay đổi hành vi mặc định của RestClient. Với `RestClientAdapter`, lỗi HTTP do client phía dưới ánh xạ, **không phải chỉ vì `@GetExchange` tự sinh domain exception**. Nếu ứng dụng muốn 404 → `Optional.empty()`, hãy map ở adapter/domain gateway và viết test cùng một hợp đồng.

### 9.3. HTTP status thực là nguồn sự thật

Problem Details có body field `status`, nhưng nếu HTTP response thực tế là 503 mà body ghi 400, client phải coi **HTTP status trên response** là nguồn đáng tin hơn để phân loại transport/HTTP. Không biến `type` URL trong body thành địa chỉ tự động fetch về: có nguy cơ SSRF và rò rỉ thông tin.

Vendor có thể trả lỗi JSON khác schema RFC 9457; generated client và HTTP Interface viết tay đều phải xử lý dựa trên **media type, status và mã lỗi ổn định**, không so sánh chuỗi `message` tự nhiên.

### 9.4. Xử lý lỗi body lớn và không đúng Content-Type

Một gateway đôi khi trả:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad gateway</body></html>
```

Nếu code cố parse mọi error body thành DTO JSON, lỗi parse có thể che HTTP 502 thật. Đặt giới hạn kích thước error body, xác định media type trước khi deserialize, có fallback an toàn và không log HTML/JSON chưa được kiểm soát.

## 10. Test proxy reactive: WebClientAdapter chỉ gửi request khi có subscription

Ở `RestClientAdapter`, lời gọi method đồng bộ thường thực hiện HTTP exchange ngay. Nhưng với interface trả `Mono<T>` hoặc `Flux<T>` và `WebClientAdapter`, **tạo publisher chưa đồng nghĩa gửi request**.

### 10.1. Interface reactive riêng

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1/items", accept = "application/json")
public interface ReactiveInventoryApi {
    @GetExchange("/{sku}")
    Mono<ItemDto> find(@PathVariable("sku") String sku);
}
```

### 10.2. Kiểm thử subscription bằng server thật và StepVerifier

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveProxySubscriptionTest {
    @Test
    void twoSubscriptionsCanProduceTwoHttpRequests() throws Exception {
        AtomicInteger received = new AtomicInteger();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items/P-42", exchange -> {
            received.incrementAndGet();
            byte[] body =
                    "{\"sku\":\"P-42\",\"warehouse\":\"HCM\","
                    + "\"available\":12}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);
            try (var stream = exchange.getResponseBody()) {
                stream.write(body);
            }
        });

        server.start();
        try {
            WebClient web = WebClient.builder()
                    .baseUrl("http://127.0.0.1:"
                            + server.getAddress().getPort())
                    .build();
            ReactiveInventoryApi proxy = HttpServiceProxyFactory
                    .builderFor(WebClientAdapter.create(web))
                    .build()
                    .createClient(ReactiveInventoryApi.class);

            Mono<ItemDto> cold = proxy.find("P-42");
            assertEquals(0, received.get());

            StepVerifier.create(cold)
                    .assertNext(item ->
                            assertEquals("P-42", item.sku()))
                    .verifyComplete();
            assertEquals(1, received.get());

            StepVerifier.create(cold)
                    .assertNext(item ->
                            assertEquals(12, item.available()))
                    .verifyComplete();
            assertEquals(2, received.get());
        } finally {
            server.stop(0);
        }
    }
}
```

Một interface Java trông “giống method getter” nhưng `Mono` nhận từ nó vẫn có thể là **cold publisher**. Với POST tạo giao dịch, hai subscriptions hoặc `retry` có thể tạo nhiều side effects. Không dùng `subscribe()` trong service rồi lại trả chính Mono đó cho WebFlux controller, vì framework sẽ subscribe thêm lần nữa.

### 10.3. Những điều cần test thêm với reactive

1. Không subscription → **0 HTTP request** trong kịch bản thông thường.
2. Một subscription → **1 request** khi không có retry/redirect/auth follow-up.
3. `retryWhen` → số attempts đúng policy; không retry 400/401/403 vô hạn.
4. `Mono.defer` hoặc token publisher → bearer token lấy ở đúng subscription, không giữ token cũ quá lâu.
5. `Flux` streaming → cancellation giải phóng tài nguyên phía client; không cho rằng cancel rollback server side effects.
6. `flatMap` nhiều item → giới hạn concurrent HTTP exchanges.
7. Lỗi `WebClientResponseException` vs `WebClientRequestException` hoặc timeout operator → phân loại HTTP response và transport chính xác.

## 11. Test forward proxy, 407 và HTTPS CONNECT

Java HTTP service proxy hoạt động qua Spring adapter; việc ứng dụng có đi qua **forward proxy mạng** hay không phụ thuộc HTTP connector/request factory.

### 11.1. Ba test cần phân biệt

| Test | Network fixture | Kỳ vọng |
| --- | --- | --- |
| HTTP qua forward proxy | Mock HTTP proxy lắng nghe ở loopback, origin URL giả | Proxy nhìn thấy request-target phù hợp, method/header đúng |
| HTTPS qua HTTP proxy | Proxy hỗ trợ CONNECT, TLS server test | Client gửi CONNECT tới đúng host:port, sau đó TLS theo trust policy |
| Proxy yêu cầu auth | Mock proxy trả `407 Proxy Authentication Required` | Dùng credential **proxy**, không gửi bearer token origin làm proxy secret |

Với HTTPS, chỉ đọc một HTTP request ở socket proxy không đủ. CONNECT có thể trả 200 rồi tunnel TLS; request thực được mã hóa bên trong tunnel. Để test đầy đủ cần server TLS có chứng chỉ test và proxy/tunnel có kiểm soát. **Không tắt certificate/hostname verification trong production** để vượt lỗi test.

### 11.2. Cấu hình proxy thuộc transport, không thuộc @GetExchange

Một HTTP Interface:

```java
@GetExchange("/v1/items/{sku}")
ItemDto get(@PathVariable("sku") String sku);
```

...không có annotation mặc định nào bảo đảm dùng forward proxy `proxy.corp.example:3128`. Hãy cấu hình proxy theo transport:

- Với `RestClient` có Apache HttpClient 5: cấu hình HTTP route planner/proxy, pool, TLS và request factory phù hợp.
- Với `RestClient` dùng JDK HttpClient request factory: cấu hình `java.net.http.HttpClient` và `ProxySelector` tương ứng.
- Với `WebClient` dùng Reactor Netty: cấu hình connector/reactor-netty HTTP client với proxy và các timeout theo API phù hợp phiên bản.

Sau đó kiểm tra từ **môi trường có cùng egress policy**, vì phát request từ laptop không dùng proxy mà thành công chưa chứng minh staging/production sẽ thành công.

### 11.3. Ranh giới origin credential và proxy credential

| HTTP response | Header challenge | Header xác thực tương ứng |
| --- | --- | --- |
| `401 Unauthorized` từ origin | `WWW-Authenticate` | `Authorization` dành cho origin |
| `407 Proxy Authentication Required` từ forward proxy | `Proxy-Authenticate` | `Proxy-Authorization` dành cho proxy |

Đừng đổi OAuth bearer token của API để xử lý lỗi 407. Một proxy server và một origin API có thể có vòng đời credential, realm, chính sách auth và logging hoàn toàn khác nhau.

### 11.4. Bypass proxy không phải thủ thuật ngẫu nhiên

Nếu localhost cần đi direct trong test nhưng production yêu cầu egress proxy, cần selector/route policy được công bố rõ. Không tạo một cấu hình “bỏ qua mọi host nội bộ” tùy tiện; nó có thể vô hiệu hóa kiểm soát SSRF và audit network. Kiểm thử hostname, IP loopback, IPv6 và DNS resolution theo yêu cầu hạ tầng.

## 12. Kiểm thử transport và resource: điều mà cả hai dạng client đều phải làm

HTTP Interface proxy và client sinh từ OpenAPI có thể cùng sử dụng Apache HC5, JDK HttpClient, OkHttp hoặc Reactor Netty. Các hành vi network phụ thuộc transport và cấu hình, **không phải việc source code được viết tay hay codegen**.

### 12.1. Timeout và pool

| Thiết lập | Câu hỏi cần đặt |
| --- | --- |
| Pool lease timeout | Khi pool hết connections, caller chờ bao lâu và nhận loại lỗi gì? |
| Connect timeout | Khi proxy/origin không nhận TCP kết nối, có deadline không? |
| TLS/CONNECT handshake | Có trust store, hostname và deadline phù hợp không? |
| Response/read timeout | Khi upstream nhận request nhưng chậm trả headers/body, xử lý thế nào? |
| Workflow deadline | Khi có retry, refresh token và polling, tổng thời gian tối đa là bao nhiêu? |
| Idle/expired eviction | Connection rảnh bị gateway/LB đóng sẽ được xử lý ra sao? |
| Shutdown | Ai đóng client, connection manager, event-loop resources? |

Một `RestClientAdapter` không tự tạo connection pool được cấu hình tối ưu; một generated client cũng không bảo đảm pooling nếu generator mặc định tạo HTTP client theo cách khác hoặc dự án tạo client mới từng request.

### 12.2. Ma trận fault injection

| Lỗi giả lập | Cách thử | Kỳ vọng |
| --- | --- | --- |
| DNS không phân giải | Host test được kiểm soát | Transport error, không giả lập `500` |
| Connect timeout | Endpoint giả không phản hồi kết nối trong ngân sách test | Exception có giới hạn thời gian |
| Server chậm trước headers | Delay phản hồi | Response/deadline timeout theo policy |
| Slow body | Gửi body thành chunks theo khoảng cách xác định | Không treo vô hạn, biết giới hạn đọc |
| Reset giữa body | Socket đóng sau vài bytes | Lỗi transport/body incomplete, không trả DTO thành công |
| `429` + `Retry-After` | Stub rate limit | Backoff/rate limit rõ, không khuếch đại retry |
| `503` có Problem Details | Stub error JSON | Không che status do lỗi parse body |
| `401` nhiều lần | Challenge theo chuỗi | Token refresh hữu hạn; không lặp vô hạn |
| `407` từ forward proxy | Mock proxy | Phân biệt proxy auth với origin auth |
| Redirect sang host khác | `302`/`307` cross-origin | Không rò Bearer/Cookie/custom secret |
| POST xử lý rồi mất response | Server ghi request, cắt socket | Outcome unknown, không retry mù |
| Body hàng trăm MB | Stream hoặc content-length lớn | Giới hạn buffer/disk/memory; giải phóng resource |
| Pool cạn | Nhiều calls đồng thời, ít connections | Pending/lease timeout hữu hạn, không leak |

### 12.3. Một nguyên tắc quan trọng với POST

Nếu server tạo reservation thành công rồi socket bị reset **trước khi response tới client**, cả HTTP Interface và generated client đều có thể ném transport exception. **Không thể kết luận reservation chưa tạo**. Retry an toàn đòi hỏi idempotency key được server hỗ trợ, tra cứu operation reference hoặc đối soát. Không đặt `retry(3)` lên mọi method vì code được sinh ra trông giống một Java method bình thường.

## 13. Giới hạn của HTTP Interface so với OpenAPI schema

Một Java interface có thể mô tả **cách gọi**, nhưng thường không bao quát được toàn bộ **schema và semantic contract**.

### 13.1. Những gì annotation thể hiện tốt

`@HttpExchange` cùng các annotation theo method và argument biểu diễn rõ:

- HTTP method và URI template.
- Header và tham số được truyền vào request.
- Media type `Accept` và `Content-Type` của request.
- Request body từ một đối tượng Java.
- Loại kết quả Java mong muốn.

Những điểm đó đủ để triển khai nhiều API nhỏ và vừa, đặc biệt khi contract ổn định và nhóm có test tốt.

### 13.2. Những gì annotation không tự chứng minh

| Chi tiết hợp đồng | Chỉ nhìn @HttpExchange có biết chắc không? | Cần bổ sung |
| --- | --- | --- |
| JSON `required` fields | Không | DTO validation + schema/contract tests |
| `nullable`, absent field, default | Không đủ | Cách map Jackson và schema-specific tests |
| Enum values được phép | Không đủ | Enum/schema validators, unknown enum strategy |
| `oneOf`/`anyOf`, discriminator | Không | Model polymorphism và tests theo từng subtype |
| Query serialization `style`/`explode` | Không luôn rõ | Test wire với list/map/object params |
| Response code 201/202/204/409/422 | Không đầy đủ | Status matrix và typed domain result |
| Error schema và Problem Details | Không | Error decoder theo content type và status |
| Auth schemes, scopes, audience | Không | Security contract và token provider |
| Rate limit/Retry-After | Không | Resilience policy có giới hạn |
| Pagination/link/cursor semantics | Không | Adapter nghiệp vụ và tests nhiều trang |
| Header `ETag`/`If-Match` | Chỉ nếu đã khai báo | Conflict/precondition contract |
| Idempotency retention | Không | Provider documentation và integration tests |

Một generated client từ OpenAPI **có thể** tạo models và serialization sát hơn với schema ở một số trường hợp, nhưng cũng có rủi ro riêng: generator khác nhau xử lý `nullable`/`required`, kiểu ngày giờ, số lớn và polymorphism không giống nhau. Cần xem **generated artifacts cụ thể**, không giả định codegen luôn đúng.

### 13.3. Ví dụ: required và nullable

OpenAPI 3.0 có thể viết:

```yaml
type: object
required: [id, state]
properties:
  id:
    type: string
  state:
    type: string
    enum: [NEW, CONFIRMED, CANCELLED]
  note:
    type: string
    nullable: true
```

Các trường hợp cần kiểm thử:

1. JSON thiếu `id`: client có ném lỗi hay sinh DTO với `id == null`?
2. JSON có `"id": null`: có khác với **field vắng mặt** không?
3. `state` bằng `ARCHIVED` (enum mới): client có thất bại hoàn toàn không?
4. `note` vắng mặt và `note: null`: cùng hay khác về mặt nghiệp vụ?
5. Response thêm field mới: converter bỏ qua, giữ lại hay báo lỗi?

Chỉ vì Java record khai báo `String id` không có nghĩa field `id` được validate non-null ở mọi đường deserialize. Cả code thủ công và generated client phải có test dữ liệu thực tế.

### 13.4. Số lớn, ngày giờ và định dạng

OpenAPI có `integer` với `format: int64`, `number` với `double`, `string` với `date-time`. Khi sinh Java, generator có thể dùng `Long`, `BigDecimal`, `OffsetDateTime`, `Instant`, `LocalDateTime`... tùy schema và option. HTTP Interface thủ công có thể chọn kiểu khác.

Sai khác đáng chú ý:

- Giá trị tiền không nên mặc định chuyển về `double` nếu cần độ chính xác thập phân.
- `date-time` có offset khác với chuỗi ngày/giờ local không timezone.
- JSON số vượt phạm vi `int` có thể bị overflow hoặc lỗi decode.
- UTC offset, phần micro/nanoseconds và timestamp null cần contract tests.

Không để generator quyết định ngầm định toàn bộ quy tắc domain; dùng các model/adapter phù hợp ở ranh giới nghiệp vụ.

### 13.5. oneOf, anyOf và discriminator

Một API có response:

```json
{"kind":"PHYSICAL","weightGrams":500}
```

hoặc:

```json
{"kind":"DIGITAL","downloadUrl":"https://files.example.test/f/42"}
```

...có thể được mô tả bằng `oneOf` và `discriminator` trong OpenAPI. Java interface chỉ trả `ItemDto` không tự nói được phải decode theo subtype nào. Generated client có thể sinh class hierarchy/visitor/variant model tùy generator; cũng có thể sinh kiểu không thuận lợi hoặc cần custom deserializer.

**Kiểm thử mỗi variant**, subtype không nhận diện và trường hợp trường mới để biết client có forward-compatible hay không.

## 14. Giới hạn và rủi ro riêng của OpenAPI code generation

### 14.1. Generator nào, library option nào?

Một câu “client được sinh từ OpenAPI” **chưa đủ** để biết behavior runtime. Cần ghi lại:

| Tham số | Ví dụ thông tin cần khóa |
| --- | --- |
| Công cụ | OpenAPI Generator hoặc một công cụ codegen khác |
| Phiên bản | Exact generator version; không dùng `latest` trôi nổi |
| Input | Đường dẫn và checksum/commit của OpenAPI spec |
| Language | Java/Kotlin/... |
| Library option | RestClient, WebClient, OkHttp, Apache, Feign hoặc variant được generator phiên bản đó hỗ trợ |
| Templates | Template mặc định hay template đã tùy biến |
| Naming/config | Package, enum naming, date library, nullable options, API suffix |
| Serialization | Jackson, Gson, JSON-B hoặc codec khác |
| Generation mode | Generated source commit vào repo hay sinh lúc build |
| Post-processing | Adapter/wrapper, formatters, patch/transform code sinh |

**Không tự suy đoán** một generator/version có library option nhất định mà chưa xác minh cấu hình cụ thể. Các lựa chọn được hỗ trợ có thể thay đổi qua các bản phát hành và khác nhau theo generator target.

### 14.2. Spec đúng cú pháp không bảo đảm spec đúng thực tế

Một file OpenAPI có thể được lint sạch nhưng provider:

- Trả `application/json` trong thực tế dù spec ghi `application/problem+json`.
- Thêm `null` vào field mà spec đánh dấu required non-null.
- Dùng `202` cho một flow mà spec chỉ mô tả `201`.
- Có header auth undocumented hoặc proxy/gateway trả HTML error page.
- Thay đổi kiểu enum hoặc date formatting mà chưa cập nhật spec.

Generated code vẫn compile nhưng gọi thật thất bại. Vì thế cần **provider contract testing**, không chỉ validate YAML.

### 14.3. Regeneration làm thay đổi Java API

Khi cập nhật spec hoặc nâng generator:

- Tên method có thể đổi theo `operationId`.
- Package/class/model name có thể đổi vì xử lý trùng tên hoặc reserved keywords.
- Optional/null representation có thể đổi.
- Header/default params và codec có thể thay đổi.
- Exception mapping hoặc returned wrapper có thể khác.
- Dependency và phiên bản HTTP transport có thể được nâng theo generated artifact.

**Không sửa trực tiếp generated source để vá lỗi lâu dài**, vì lần regenerate có thể ghi đè. Nếu cần tùy biến, dùng template/config/adapter được quản lý version và regression tests.

### 14.4. Generated clients có thể buộc coupling vào provider

Nếu business service gọi trực tiếp generated method và truyền generated DTO qua tất cả layers, mỗi thay đổi model upstream có thể kéo theo thay đổi ở domain, persistence và public API nội bộ.

Một cách cách ly:

```text
Business Service
    |
    v
InventoryGateway (domain interface)
    |
    v
InventoryAdapter
    |
    +---- Spring HTTP Interface proxy
    |
    +---- OpenAPI-generated client
```

Chỉ **một implementation** được chọn ở runtime cho một call bình thường. Adapter ánh xạ response và errors từ upstream sang domain. Cách này giúp chuyển chiến lược client mà không bắt business code biết loại `RestClientResponseException` hay generated `ApiException` cụ thể.

## 15. Bản kiểm thử parity: cùng một contract cho hai implementation

Nếu nhóm đang chọn hoặc migrate giữa HTTP Interface proxy và generated client, hãy xác định một **test suite độc lập với implementation**:

| Case | HTTP Interface proxy | Generated client | Điều so sánh |
| --- | --- | --- | --- |
| GET một item | Có test | Có test | Method, path, query, Accept, DTO |
| Search query đặc biệt | Có test | Có test | Raw URI và encoding |
| POST JSON | Có test | Có test | Content-Type, body, Idempotency-Key |
| POST 201 | Có test | Có test | Status, Location, DTO |
| POST 202 | Có test | Có test | Operation ID, accepted vs completed |
| DELETE 204 | Có test | Có test | Không parse body |
| 400/422 Problem Details | Có test | Có test | Error code, status, error body limit |
| 401/403 | Có test | Có test | Auth, credential scope, retry budget |
| 409/412 | Có test | Có test | Conflict/precondition semantics |
| 429/503 | Có test | Có test | Retry-After, backoff, idempotency |
| Timeout/TLS/reset | Có test | Có test | Transport vs HTTP error |
| Forward proxy 407 | Có test | Có test | Proxy auth, CONNECT và route |
| Redirect cross-origin | Có test | Có test | Không leak Authorization |
| Response lớn/stream | Có test | Có test | Memory, close/cancellation |
| Concurrency 50 calls | Có test | Có test | Pool saturation, latency, connection reuse |
| Shutdown | Có test | Có test | Owner đóng tài nguyên đúng |

### 15.1. So sánh kết quả miền thay vì so tên exception thư viện

HTTP Interface dùng RestClient có thể phát sinh `RestClientResponseException`; một generated client dựa trên OkHttp có thể ném một `ApiException` riêng. Không nên bắt chúng phải có **cùng Java exception class**. Nên kiểm tra:

```text
HTTP 404 -> DomainItemNotFound(sku)
HTTP 409 -> DomainConflict(resource, code)
HTTP 429 -> DomainRateLimited(retryAfter)
HTTP 503 -> DomainUpstreamUnavailable(retryable = ...)
Transport timeout -> DomainTransportFailure(cause)
POST outcome unknown -> DomainOutcomeUnknown(operationKey)
```

Lớp adapter kiểm soát mapping; test chung có thể assert **semantics**, đồng thời test transport riêng assert error class kỹ thuật khi cần debug.

### 15.2. Không “shadow” side-effecting requests

Khi đánh giá hai client, không gửi **hai POST thật** tới cùng endpoint tạo đơn chỉ để so kết quả. Điều đó có thể tạo giao dịch trùng. So sánh bằng:

- HTTP mock/sandbox hỗ trợ replay dữ liệu test.
- GET/HEAD an toàn với permission và rate limit phù hợp.
- Captured request fixtures trong môi trường kiểm thử.
- Canary traffic cho một implementation tại một thời điểm, có rollback.

`Idempotency-Key` cũng không phải giấy phép gửi trùng vô hạn; chỉ có tác dụng theo hợp đồng provider.

## 16. CI: ngăn contract drift thay vì chỉ chạy test sau khi lỗi

### 16.1. Với HTTP Interface viết tay

Quy trình đề xuất:

1. Xác định bản spec/API guide chính thức của provider được phê duyệt.
2. Viết contract tests cho method/path/query/headers/body/status và security.
3. Khi code thay annotation hoặc DTO, chạy test proxy mapping + HTTP wire.
4. Khi provider nâng API version, đánh giá breaking changes rồi cập nhật interface/DTO/test cùng lúc.
5. Có test fault injection cho những endpoint critical, đặc biệt POST có side effect.

Nếu spec OpenAPI có sẵn nhưng không muốn dùng generated client, vẫn có thể dùng spec để **kiểm tra drift** hoặc tạo contract fixtures thay vì chỉ review thủ công.

### 16.2. Với OpenAPI-generated client

Một pipeline có thể gồm:

```text
Checkout spec + generator config (pin versions)
  -> Validate/lint OpenAPI
  -> Generate Java sources
  -> Check generated diff is expected
  -> Compile with locked dependencies
  -> Unit tests for DTO/date/nullable/oneOf
  -> HTTP wire contract tests
  -> Network/auth/fault tests where necessary
  -> Package / publish versioned client artifact
```

Hai cách quản lý code sinh phổ biến:

| Cách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Commit generated source | Review diff dễ, build không phụ thuộc generator tại runtime build | Repo nhiều code, dễ sửa tay nhầm, cần kiểm tra regenerate sạch |
| Generate tại build | Không lưu nhiều source sinh ra; spec là đầu vào rõ | Cần pin generator/version/templates, build có thể trôi nếu dependency không cố định |

Nếu dùng codegen trong CI, nên có cơ chế **reproducibility**: cùng spec, cùng generator, cùng options/templates phải sinh artifact có thể dự đoán. Đừng sửa generated code bằng script hậu xử lý không được version và test vì sẽ khó xác định nguồn lỗi.

### 16.3. Kiểm thử contract phải độc lập với bản code sinh

Một anti-pattern là lấy chính generated schema/classes làm expected cho mọi test, rồi thấy chúng nhất quán với nhau và tuyên bố “đã đúng provider”. Test cần expected samples/behavior từ spec được phê duyệt, documentation hoặc server contract độc lập; đồng thời cần một số test thật với provider sandbox.

**Một source-of-truth tốt vẫn cần kiểm tra chất lượng source-of-truth đó.** Nếu provider spec thiếu response `202`, codegen và generated tests đều có thể bỏ sót luồng accepted → polling.

## 17. Security và observability trong cả hai chiến lược

### 17.1. Credential scope và redirect

Một API client dùng Bearer token cho `inventory.example.test` không được tự gửi credential sang `other.example.test` chỉ vì server trả:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
```

Giới hạn scheme HTTPS, host/port, allowed redirects, token audience và custom header propagation ở client/transport. Nếu caller được phép cung cấp URI động, kiểm tra SSRF, địa chỉ IP nội bộ và redirect; một annotation `@GetExchange` hoặc generated method không phải bộ lọc SSRF.

### 17.2. Không log bí mật trong generated code hoặc proxy filter

Các vị trí dễ rò secret:

- Generated `ApiClient` debug logging.
- RestClient `ClientHttpRequestInterceptor`.
- WebClient `ExchangeFilterFunction`.
- Reactor Netty wiretap hoặc logger HTTP raw.
- Proxy access logs, tracing spans, exception messages.

Phải che `Authorization`, `Proxy-Authorization`, `Cookie`, refresh token, client secret và data nhạy cảm trong body/query. Không dùng user ID, raw URL có query hoặc token làm metric labels có cardinality cao.

### 17.3. Những số liệu nên quan sát

| Metric / event | Tác dụng |
| --- | --- |
| HTTP status 2xx/3xx/4xx/5xx | Phân tích lỗi hợp đồng/API |
| Request latency p50/p95/p99 | Quan sát độ trễ tổng và suy giảm performance |
| Connect/TLS/proxy failures | Tách lỗi network khỏi 4xx/5xx |
| Pool leased/available/pending | Phát hiện pool saturation và response leak |
| Retry attempts và backoff | Phát hiện amplification |
| Redirect count | Điều tra routing và credential scope |
| Authentication refresh attempts | Xác định 401 loop hoặc refresh storm |
| Correlation/trace ID | Nối logs giữa ứng dụng, proxy và upstream |
| Final business outcome | Phân biệt HTTP `202` với job hoàn tất |

Đừng đo “generated client nhanh hơn HTTP Interface” chỉ dựa vào một microbenchmark khởi tạo object. Cần đo **cùng HTTP transport, cùng pool, timeout, endpoint, payload và concurrency**, nếu mục tiêu là so sánh overhead API proxy/codegen.

## 18. Chọn cách triển khai theo đặc điểm dự án

### 18.1. Khi HTTP Interface là lựa chọn tốt

- API nhỏ hoặc vừa, số endpoint không quá lớn.
- Hợp đồng Java đã rõ, DTO thuộc hệ thống và cần thay đổi linh hoạt.
- Ứng dụng đang sử dụng Spring RestClient/WebClient, muốn giữ transport/configuration chung.
- Nhà cung cấp không có OpenAPI đáng tin, hoặc spec thiếu nhiều chi tiết.
- Nhóm có năng lực viết/duy trì contract tests cho các annotation.

### 18.2. Khi generated client đáng cân nhắc

- OpenAPI của nhà cung cấp có chất lượng cao và được version chặt.
- Nhiều endpoints/models phức tạp, cần giảm công viết DTO/URI mapping thủ công.
- Có nhiều service hoặc nhiều ngôn ngữ cùng dùng API.
- Muốn tự động phát hiện thay đổi operation/schema bằng spec diff và regenerate.
- Nhóm chấp nhận chi phí quản lý generator, templates, nullable/polymorphism và generated artifacts.

### 18.3. Khi nên kết hợp

Một chiến lược hữu ích là dùng **OpenAPI làm nguồn contract**, nhưng tiếp tục dùng Spring HTTP Interface cho Java HTTP calls và dùng generator để sinh **models/schema tests** nếu công cụ/phiên bản cho phép. Hoặc dùng generated client ở tầng tích hợp nhưng bọc phía ngoài bằng **domain gateway interface** để giữ business model ổn định.

Không nên tồn tại hai bộ client cùng có retry/auth policies khác nhau cho cùng upstream mà không có nguyên tắc điều phối; rất dễ tạo double retry, mất token hoặc pool quá lớn.

### 18.4. Ma trận quyết định ngắn

| Câu hỏi | Nếu “Có” | Gợi ý |
| --- | --- | --- |
| Có OpenAPI chuẩn, cập nhật theo mỗi release không? | Có | Đánh giá codegen và contract drift automation |
| API có nhiều endpoint/DTO polymorphic không? | Có | Codegen có thể giảm công nhưng phải test oneOf/nullable |
| Đã có Spring RestClient/WebClient cấu hình vận hành tốt? | Có | HTTP Interface dễ tận dụng adapter/transport |
| API thay đổi nhanh nhưng không cập nhật spec? | Có | Không đặt niềm tin tuyệt đối vào generated client |
| Có nhiều tenant hoặc auth scopes? | Có | Tách credential/clients theo security boundary dù dùng cách nào |
| Có POST thanh toán/đặt hàng quan trọng? | Có | Idempotency/timeout/retry và fault test ưu tiên trước đổi API |
| Cần stream lớn hoặc custom transport? | Có | Kiểm tra khả năng streaming/resource của từng client cụ thể |

**Kết quả quyết định phải dựa trên rủi ro và mục tiêu đo được**, không chỉ sở thích “ít annotation hơn” hoặc “không muốn lưu generated source”.

## 19. Bài tập thực hành có đáp án định hướng

### Bài A — Proxy đã được mock nhưng production 404

Nhóm có test:

```java
InventoryHttpApi api = Mockito.mock(InventoryHttpApi.class);
when(api.getItem("P-42", "HCM", "req-42"))
        .thenReturn(ResponseEntity.ok(
                new ItemDto("P-42", "HCM", 12)));
```

Nhưng production gửi `/v1/item/P-42` (thiếu `s`), upstream trả 404.

**Hỏi:** Test thiếu tầng nào?

**Đáp án định hướng:** Test trên chỉ mock interface; nó không tạo Java HTTP proxy thật. Cần `HttpServiceProxyFactory` + `MockRestServiceServer` hoặc HTTP server cục bộ để assert method/path/query/header. Expected path phải lấy từ hợp đồng provider, không lấy từ annotation đang test.

### Bài B — Generated client compile, server trả enum mới

OpenAPI mô tả `state` là `NEW|DONE`. Provider triển khai thêm `PAUSED` mà chưa cập nhật spec. Generated model dùng enum đóng; response `PAUSED` gây lỗi decode.

**Hỏi:** Codegen có sai không? Cách xử lý?

**Đáp án định hướng:** Chưa chắc generator sai; spec bị **drift** so với provider. Kiểm tra chiến lược xử lý unknown enum, cập nhật spec/model, bổ sung contract test và thống nhất versioning với provider. Nếu trường này phải forward-compatible, thiết kế representation/adapter phù hợp, không nuốt mọi lỗi decode.

### Bài C — URL chứa ký tự đặc biệt

Item ID là `team/a`; API yêu cầu coi toàn bộ là một path segment. HTTP Interface và generated client gửi hai URI khác nhau.

**Hỏi:** Nên so sánh gì?

**Đáp án định hướng:** Raw path/query, percent-encoding `/`, URI template expansion, behavior gateway/server khi nhận `%2F`. Không chỉ so sánh decoded URI trong Java. Nếu proxy/server không hỗ trợ encoded slash như hợp đồng, cần thống nhất lại thiết kế endpoint hoặc cách truyền ID.

### Bài D — Forward proxy trả 407

Client chạy trên laptop thành công nhưng staging bắt buộc proxy egress. Staging trả `407`, nhóm thử đổi `Authorization: Bearer ...` thành token khác.

**Hỏi:** Sửa đúng nằm ở đâu?

**Đáp án định hướng:** `407` là proxy auth, cần xem `Proxy-Authenticate`, proxy route và `Proxy-Authorization` theo hạ tầng. Cấu hình nằm trong transport/request factory, **không phải `@GetExchange` hoặc Bearer token origin**. Kiểm thử mock forward proxy, CONNECT và TLS.

### Bài E — Hai clients benchmark chênh lệch p99

HTTP Interface dùng một Apache HC5 pool 50 connections; generated client tạo mới OkHttpClient mỗi request. Nhóm kết luận “OpenAPI codegen chậm”.

**Hỏi:** Kết luận có đáng tin không?

**Đáp án định hướng:** Không. Benchmark thay **transport, pooling và lifecycle**, không chỉ thay codegen/proxy. Chuẩn hóa transport/pool/concurrency/timeout/payload trước khi đo overhead của hai API approaches. Quan sát số socket tạo mới, TLS handshake và pending pool.

### Bài F — POST 202 bị coi là thành công hoàn tất

Generated method hoặc HTTP Interface trả DTO không giữ status. API mới trả `202 Accepted` và operation ID; service báo “reservation đã giữ thành công” ngay.

**Hỏi:** Hợp đồng cần thay đổi gì?

**Đáp án định hướng:** Giữ status/headers/body hoặc trả domain result phân biệt `Created` và `Accepted(operationId)`, rồi theo dõi operation state. Một response 202 chỉ nói tác vụ được tiếp nhận.

### Bài G — Migrate client và tạo hai reservations

Ứng dụng gửi POST qua HTTP Interface và một generated client cùng lúc để so sánh migration. Mỗi client có idempotency key khác nhau.

**Hỏi:** Test này có an toàn không?

**Đáp án định hướng:** Không. Hai POST là hai thao tác logic khác nhau đối với server nếu khóa khác; có thể tạo hai reservations. So sánh bằng mock/sandbox fixture hoặc chỉ một implementation cho traffic thật; không shadow side-effecting calls khi chưa có cơ chế test an toàn.

### Bài H — Schema nullable không khớp Java record

OpenAPI ghi field `quantity` required với minimum 1. HTTP Interface dùng `record ReserveRequest(String sku, int quantity)`, nhưng caller truyền 0 và request vẫn được gửi.

**Hỏi:** Tại sao annotation không chặn? Generated client có chắc chắn chặn không?

**Đáp án định hướng:** `@RequestBody` chỉ ràng buộc body, không tự kiểm tra mọi ràng buộc schema. Cần validation và tests. Generated client có thể sinh validation annotations hoặc kiểm tra tham số tùy tool/options, nhưng **không nên giả định** tất cả constraints được enforce runtime. Provider vẫn phải validate phía server.

## 20. Checklist kiểm thử proxy và đánh giá OpenAPI codegen

### Trước khi viết hoặc sinh client

- [ ] Biết phiên bản Spring Framework/Boot, JDK và adapter nào thực sự được dùng.
- [ ] Phân biệt Java HTTP service proxy với forward proxy mạng.
- [ ] Có nguồn hợp đồng provider đáng tin, biết API version và environment base URL.
- [ ] Nếu dùng OpenAPI codegen: pin generator/version/options/templates/spec và dependency.
- [ ] Nếu viết HTTP Interface: review annotation path/method/headers/body/return types và DTO.
- [ ] Đặt một domain gateway/adapter khi cần cách ly business khỏi implementation HTTP.

### Kiểm thử chính xác request và response

- [ ] Test tạo **proxy thật** qua `HttpServiceProxyFactory`; không chỉ mock interface Java.
- [ ] Test GET/POST/PUT/PATCH/DELETE theo contract, gồm method/path/query/header/body.
- [ ] Test raw URI với dấu cách, `+`, `/`, `%`, Unicode, query lặp, double encoding.
- [ ] Test body JSON, multipart, form, Content-Type/Accept, charset và serializer thực.
- [ ] Test 200/201/202/204, `Location`, `ETag`, body vắng và status khác dự kiến.
- [ ] Test 400/401/403/404/409/412/422/429/503 và Problem Details/vendor error bodies.
- [ ] Test required/nullable/enum/unknown fields/date-time/oneOf nếu schema dùng.
- [ ] Với WebClientAdapter, dùng `StepVerifier` chứng minh subscription và số network attempts.
- [ ] Nếu có hai implementations, chạy **cùng contract suite độc lập**; so domain semantics.

### Kiểm thử vận hành và bảo mật

- [ ] Test kết nối trực tiếp và qua forward proxy, 407, CONNECT/TLS nếu môi trường yêu cầu.
- [ ] Test certificate/trust, redirect cross-origin và không rò credential.
- [ ] Test connect/read/response/pool lease timeout, DNS/TCP reset, slow body, body lớn.
- [ ] Đảm bảo response entity/stream được giải phóng; pool không giữ lease sau call lỗi.
- [ ] Không retry POST/PUT/PATCH/DELETE có side effect khi chưa có idempotency/đối soát.
- [ ] Có retry/backoff/deadline giới hạn; đếm attempts qua app/gateway/mesh.
- [ ] Không log Authorization, Cookie, Proxy-Authorization, token hoặc PII.
- [ ] Quan sát status, latency, network errors, pool, retry, 202 accepted vs business completion.
- [ ] Lifecycle của client/connection manager/connector rõ ràng; không tạo mới mỗi request.

### CI và quản trị thay đổi

- [ ] OpenAPI spec được lint và kiểm soát version; detect breaking changes.
- [ ] Generated sources reproducible; regeneration không có diff không giải thích được.
- [ ] Không vá trực tiếp generated code mà không có template/config/test tương ứng.
- [ ] Contract fixtures được xác minh độc lập với code đang test.
- [ ] Có test provider sandbox/canary theo rủi ro và đường rollback.
- [ ] Không shadow gửi hai giao dịch có side effect để so client cũ/mới.
- [ ] Thay đổi generator/client không âm thầm đổi proxy, pool, TLS, timeout, auth hoặc URI encoding.

**Kết luận:** Spring HTTP Interface cung cấp một cách **khai báo HTTP calls bằng Java annotation và tạo proxy runtime**; OpenAPI codegen dùng **machine-readable API specification để sinh client và thường cả models**. HTTP Interface ngắn gọn và linh hoạt khi API vừa phải; codegen mạnh khi spec chất lượng cao và số lượng endpoint/schema lớn. Nhưng cả hai đều có thể sai URI, làm rò credential, xử lý 202/204/4xx không đúng hoặc retry gây side effect trùng. **Chỉ kiểm thử proxy thật trên contract/wire, kết hợp fault injection, quản lý version và quan sát production mới chứng minh client tin cậy.**
