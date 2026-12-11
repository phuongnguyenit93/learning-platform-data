# Ánh xạ phương thức HTTP, đường dẫn, tham số, header và body bằng Spring MVC contract

**Spring Cloud OpenFeign** cho phép mô tả một HTTP client bằng **Java interface** và các annotation quen thuộc của Spring MVC. Thay vì tự xây `HttpRequest`, đặt URI, truyền headers và giải mã response ở mỗi nơi gọi, ứng dụng định nghĩa hợp đồng qua `@FeignClient`, `@GetMapping`, `@PostMapping`, `@PathVariable`, `@RequestParam`, `@RequestHeader` và `@RequestBody`. Spring Cloud OpenFeign sử dụng **SpringMvcContract** để chuyển các annotation đó thành thông tin request cho Feign.

Bài thuộc chương **Spring Cloud OpenFeign** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trọng tâm là **ánh xạ đúng một method Java thành một request HTTP**: đúng HTTP verb, URI, query parameter, header, body và định dạng dữ liệu. Đó là nền tảng để áp dụng các chính sách tin cậy như timeout, xác thực, retry, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường.

> **Phạm vi phiên bản:** Các ví dụ mô tả Spring Cloud OpenFeign hiện đại dùng Spring MVC contract mặc định. Cấu hình chính xác phụ thuộc Spring Boot, Spring Cloud release train và HTTP transport được chọn. Ví dụ dùng Java 17+ ở những chỗ có `record`. Không sao chép một cấu hình từ release train khác khi chưa kiểm tra tương thích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `SpringMvcContract` trong luồng thực thi Feign.
2. Tạo Feign interface với `@FeignClient` và thiết lập đúng base URL hoặc tên dịch vụ.
3. Ánh xạ GET, POST, PUT, PATCH, DELETE bằng annotation tương ứng.
4. Phân biệt path variable, query parameter và request header, gồm dữ liệu tùy chọn và danh sách.
5. Gửi JSON body bằng `@RequestBody` và chỉ định `consumes`/`produces` chính xác.
6. Sử dụng `@SpringQueryMap`, `@CollectionFormat` và `@RequestPart` ở các tình huống thích hợp.
7. Phân loại lỗi do sai contract, lỗi HTTP status, lỗi mạng và lỗi giải mã.
8. Viết kiểm thử xác minh request thực tế được gửi ra ngoài thay vì chỉ kiểm tra Java interface.

## 2. SpringMvcContract biến annotation thành request như thế nào?

Một Feign client có hai phần:

- **Phần khai báo:** interface với các annotation Spring MVC mô tả HTTP endpoint.
- **Phần thực thi:** proxy do Spring Cloud OpenFeign tạo, sử dụng `Contract`, `Encoder`, `Decoder`, `Client` và các thành phần cấu hình khác.

~~~text
@FeignClient(name, url, path)
        |
        v
Java interface + method annotations
        |
        v
SpringMvcContract
  - HTTP method (GET/POST/...)
  - path template
  - path/query/header variables
  - consumes / produces
  - body parameter
        |
        v
Feign method metadata + request template
        |
        v
Áp đối số khi gọi method, encode body/parameters
        |
        v
RequestInterceptor / HTTP Client transport
        |
        v
Server -> HTTP response -> Decoder hoặc ErrorDecoder
        |
        v
Giá trị trả về hoặc exception cho caller
~~~

**SpringMvcContract không phải Spring MVC server runtime.** Nó đọc annotation trên **client interface** để tạo request **đi ra ngoài**; nó không đăng ký route inbound, không biến interface thành controller và không tự cung cấp mọi tính năng đặc thù của server như argument resolver của `@AuthenticationPrincipal` hoặc validation nghiệp vụ phía server.

Spring Cloud OpenFeign mặc định cung cấp `SpringMvcContract` cùng `SpringEncoder` và `SpringDecoder` (thường qua `ResponseEntityDecoder`). Nếu tự thay contract thành `feign.Contract.Default`, các annotation `@GetMapping`/`@RequestParam` sẽ không còn được diễn giải theo hợp đồng Spring MVC như trước. Không trộn tùy tiện annotation Feign native như `@RequestLine`/`@Param` với contract Spring MVC.

### Năm thành phần cần phân biệt

| Thành phần HTTP | Được khai báo ở đâu? | Ví dụ |
| --- | --- | --- |
| Method | `@GetMapping`, `@PostMapping`, `@RequestMapping(method = ...)` | `GET /products/42` |
| Path | `@FeignClient(path = ...)` và `@GetMapping("/products/{id}")` | `/api/v1/products/42` |
| Query | `@RequestParam`, `@SpringQueryMap`, thuộc tính `params` | `?locale=vi&page=0` |
| Header | `@RequestHeader`, thuộc tính `headers`, `consumes`/`produces` | `Accept: application/json` |
| Body | `@RequestBody`, `@RequestPart` và encoder | JSON hoặc multipart |

Đây là năm kênh khác nhau. Một id đặt trong path không tự trở thành query parameter; `Accept` không thay thế `Content-Type`; và DTO không được biến thành JSON chỉ nhờ có `@PostMapping` nếu encoder hoặc media type không phù hợp.

## 3. Khởi tạo Spring Cloud OpenFeign đúng phạm vi

Trong ứng dụng Spring Boot, thêm dependency:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
</dependency>
~~~

Ví dụ chỉ thể hiện starter. Phiên bản Spring Cloud nên được quản lý bằng BOM/release train **tương thích với Spring Boot của dự án**, không tự gắn một số phiên bản bất kỳ vào dependency.

Kích hoạt quét Feign clients:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = CatalogFeignClient.class)
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(IntegrationApplication.class, args);
    }
}
~~~

`@EnableFeignClients(clients = ...)` liệt kê client cần đăng ký. Trong dự án nhiều module, cũng có thể dùng `basePackages` để quét package của client; đừng mặc định một interface ở module khác sẽ tự được tìm thấy.

### name, url và path khác nhau ra sao?

~~~java
import org.springframework.cloud.openfeign.FeignClient;

@FeignClient(
        name = "catalog-api",
        url = "${integration.catalog.base-url}",
        path = "/api/v1")
public interface CatalogFeignClient {
    // Các endpoint đặt ở method-level.
}
~~~

~~~yaml
integration:
  catalog:
    base-url: https://catalog.example.com
~~~

Trong ví dụ:

- **name = "catalog-api"**: định danh named Feign client, dùng cho cấu hình riêng và việc tạo bean. `name` vẫn là thuộc tính cần có trong cấu hình OpenFeign hiện đại, kể cả khi sử dụng `url`.
- **url**: địa chỉ đích được cấu hình bên ngoài; ở đây dùng trực tiếp một endpoint xác định thay vì khám phá instance theo tên dịch vụ.
- **path = "/api/v1"**: tiền tố path gắn cho những method trong interface.
- **@GetMapping("/products/{id}")** ở một method sẽ tạo path `/api/v1/products/{id}` trước khi thay biến.

Nếu **không** khai báo URL cố định, `name` có thể dùng trong quá trình tìm dịch vụ qua Spring Cloud LoadBalancer/service discovery khi các thành phần tương ứng hiện diện. Đừng giả định chỉ thêm `@FeignClient(name = ...)` là đã có discovery và load balancing: còn phụ thuộc dependency và môi trường triển khai.

**Lưu ý quan trọng:** Không đặt `@RequestMapping` ở **class/interface level** của interface `@FeignClient` để khai báo base path. Kiểu khai báo này **không còn được hỗ trợ** trong Spring Cloud OpenFeign hiện đại. Hãy dùng `path` của `@FeignClient` và `@GetMapping`/`@PostMapping` trên từng method.

## 4. Ví dụ hoàn chỉnh: một Feign interface cho Catalog API

Đây là một ví dụ Java 17+ tập hợp method, path, query, header và JSON body trong cùng interface:

~~~java
import java.util.List;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
        name = "catalog-api",
        url = "${integration.catalog.base-url}",
        path = "/api/v1")
public interface CatalogFeignClient {

    @GetMapping(
            value = "/products/{id}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    ProductDto getById(
            @PathVariable("id") long id,
            @RequestHeader("X-Request-ID") String requestId);

    @GetMapping(
            value = "/products",
            produces = MediaType.APPLICATION_JSON_VALUE)
    List<ProductDto> search(
            @RequestParam("q") String keyword,
            @RequestParam(value = "category", required = false)
            String category,
            @RequestParam("page") int page);

    @PostMapping(
            value = "/products",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    ProductDto create(
            @RequestBody CreateProductRequest body,
            @RequestHeader("Idempotency-Key") String idempotencyKey);

    @PutMapping(
            value = "/products/{id}",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    ProductDto replace(
            @PathVariable("id") long id,
            @RequestBody CreateProductRequest body);

    @DeleteMapping("/products/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") long id);

    record ProductDto(long id, String name, String category) {}
    record CreateProductRequest(String name, String category) {}
}
~~~

Các `record` là DTO minh họa đặt ngay trong interface để đoạn code tự chứa. Trong dự án thật, nên tách DTO vào package phù hợp, có schema và validation riêng. Nếu ứng dụng không dùng Java 17, thay chúng bằng Java class có constructor/getter tương thích với JSON mapper được chọn.

Với cấu hình base URL `https://catalog.example.com`, các lời gọi sẽ tạo request có dạng:

| Lời gọi Java | HTTP request dự kiến |
| --- | --- |
| `getById(42, "req-42")` | GET `/api/v1/products/42`, header `X-Request-ID: req-42` |
| `search("usb", "accessories", 0)` | GET `/api/v1/products?q=usb&category=accessories&page=0` |
| `create(dto, "order-123")` | POST `/api/v1/products`, JSON body, header `Idempotency-Key` |
| `replace(42, dto)` | PUT `/api/v1/products/42`, JSON body |
| `delete(42)` | DELETE `/api/v1/products/42`, trả status và headers qua ResponseEntity |

Không có request mạng nào được gửi chỉ vì Spring tạo proxy. Giao tiếp HTTP xảy ra khi ứng dụng **gọi method** trên Feign client. Interface xác định hợp đồng; transport thực hiện HTTP, encoder/decoder xử lý representation và caller chịu trách nhiệm quyết định ý nghĩa nghiệp vụ của status.

## 5. Ánh xạ HTTP method

Spring MVC cung cấp shortcut annotation cho HTTP method:

| Annotation | HTTP method | Tình huống điển hình |
| --- | --- | --- |
| `@GetMapping` | GET | Lấy representation hoặc truy vấn |
| `@PostMapping` | POST | Tạo tài nguyên, gửi lệnh hoặc xử lý biểu mẫu |
| `@PutMapping` | PUT | Thay thế representation theo hợp đồng API |
| `@PatchMapping` | PATCH | Cập nhật một phần theo patch format |
| `@DeleteMapping` | DELETE | Xóa hoặc vô hiệu hóa tài nguyên |
| `@RequestMapping(method = RequestMethod.HEAD)` | HEAD | Lấy metadata nhưng không cần body |

Ví dụ annotation đầy đủ tương đương shortcut:

~~~java
@RequestMapping(
        method = RequestMethod.GET,
        value = "/products/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
ProductDto get(@PathVariable("id") long id);
~~~

Ở đây cần thêm import `org.springframework.web.bind.annotation.RequestMapping` và `RequestMethod` trong class thực tế. `SpringMvcContract` đọc các thuộc tính của `@RequestMapping`, bao gồm `method`, `value`/`path`, `params`, `headers`, `consumes` và `produces`.

### PATCH và điều kiện transport

~~~java
@PatchMapping(
        value = "/products/{id}",
        consumes = "application/merge-patch+json")
ProductDto patch(
        @PathVariable("id") long id,
        @RequestBody String mergePatch);
~~~

HTTP PATCH mang ngữ nghĩa cập nhật một phần; media type **application/merge-patch+json** khác JSON Patch **application/json-patch+json**. Hai format có quy tắc áp dụng hoàn toàn khác nhau. Khi dùng PATCH, kiểm tra HTTP transport đã chọn thực sự hỗ trợ method đó. Ví dụ một số transport dựa trên implementation Java cũ không hỗ trợ PATCH như mong muốn; cấu hình Apache HttpClient 5 hoặc transport thích hợp nếu cần.

**Method không quyết định retry an toàn một cách độc lập.** GET thường an toàn/idempotent theo HTTP semantics; PUT và DELETE idempotent về mặt ngữ nghĩa khi server thực hiện đúng hợp đồng; POST thường không idempotent. PATCH có thể có hoặc không. Việc retry sau lỗi mạng còn phụ thuộc side effect, idempotency key, khả năng phát lại request body và deadline tổng.

## 6. Ánh xạ đường dẫn bằng @PathVariable

Path variable thay chỗ giữ vị trí trong URI template:

~~~java
@GetMapping("/warehouses/{warehouseId}/items/{sku}")
StockDto getStock(
        @PathVariable("warehouseId") String warehouseId,
        @PathVariable("sku") String sku);
~~~

Gọi `getStock("hcm-01", "KB-42")` tạo path dự kiến `/warehouses/hcm-01/items/KB-42`, có thêm prefix của client nếu đã cấu hình.

### Quy tắc cần nhớ

1. Tên trong `{...}` phải khớp với tên trong `@PathVariable("...")`. Đặt tên **rõ ràng** thay vì phụ thuộc Java parameter name metadata.
2. Một segment path khác **toàn bộ path**. Đầu vào `a/b` không nên được hiểu là một ID bình thường nếu slash có thể thay đổi cấu trúc đường dẫn.
3. Không chèn chuỗi người dùng trực tiếp vào annotation path hoặc tự nối URI ở nhiều tầng.
4. Cần kiểm thử percent-encoding cho space, dấu `/`, `?`, `#`, `%` và Unicode, nhất là khi định danh tài nguyên được phép chứa ký tự đặc biệt.
5. Path variable, query parameter và body có vai trò khác nhau; đưa bí mật vào path hoặc query có thể làm lộ dữ liệu trong log, gateway hay monitoring.

Đặc biệt, các phiên bản Spring Cloud OpenFeign có tùy chọn liên quan đến cách encode slash. Nếu API dùng slash như một phần của ID, không suy ra hành vi từ annotation; hãy kiểm tra cấu hình/version và kiểm thử request thực tế. Thông thường nên chọn ID không chứa slash hoặc mã hóa theo quy ước được backend hỗ trợ.

### Base path: sử dụng @FeignClient(path), không dùng class-level @RequestMapping

~~~java
@FeignClient(name = "inventory", path = "/v2")
public interface InventoryClient {
    @GetMapping("/warehouses/{id}")
    WarehouseDto getWarehouse(@PathVariable("id") String id);
}
~~~

Đường dẫn request là `/v2/warehouses/{id}`. Ví dụ `name` ở đây là tên dịch vụ, nên cần URL được cấu hình hoặc cơ chế service discovery/load balancing đã được thiết lập. Không thêm `@RequestMapping("/v2")` trên interface để thay thế path.

## 7. Query parameter bằng @RequestParam

Query parameter được dùng cho lọc, phân trang, sắp xếp và tham số truy vấn:

~~~java
@GetMapping("/products")
List<ProductDto> findProducts(
        @RequestParam("category") String category,
        @RequestParam("page") int page,
        @RequestParam("size") int size);
~~~

Lời gọi:

~~~java
client.findProducts("accessories", 1, 20);
~~~

Tạo request dự kiến:

~~~http
GET /api/v1/products?category=accessories&page=1&size=20 HTTP/1.1
Host: catalog.example.com
~~~

### Required, optional và giá trị vắng mặt

~~~java
@GetMapping("/products")
List<ProductDto> find(
        @RequestParam("q") String query,
        @RequestParam(value = "category", required = false)
        String category);
~~~

Annotation mô tả `category` là không bắt buộc. Caller vẫn nên quyết định rõ cách truyền null hoặc giá trị rỗng và kiểm thử **query thực tế** theo phiên bản OpenFeign/encoder. Đừng mặc định null, chuỗi rỗng và thiếu tham số sẽ được server diễn giải giống nhau:

- **Thiếu key:** `/products?q=usb`.
- **Có key nhưng không có giá trị:** `/products?q=usb&category`.
- **Có chuỗi rỗng:** `/products?q=usb&category=`.
- **Có giá trị:** `/products?q=usb&category=accessories`.

Đây là bốn request có thể mang ý nghĩa khác nhau tùy API server. Nếu server cần giá trị mặc định, cân nhắc xây mặc định trong lớp gọi hoặc quy định trong hợp đồng API, thay vì dựa vào suy đoán của client.

### Date và kiểu dữ liệu có định dạng

~~~java
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;

@GetMapping("/reports")
ReportDto getReport(
        @RequestParam("from")
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
        @RequestParam("to")
        @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to);
~~~

Mục tiêu là biểu diễn ngày như `2026-12-11` thay vì chuỗi theo locale của máy. Việc hỗ trợ annotation định dạng và conversion service phụ thuộc version/cấu hình; kiểm thử request thực tế cho date, enum, decimal, zone và những kiểu tùy chỉnh. Với tham số là timestamp, phân biệt rõ UTC instant với local date/time.

### Query chứa nhiều giá trị và CollectionFormat

Một API có thể chấp nhận nhiều lần cùng key:

~~~http
GET /products?tag=java&tag=spring HTTP/1.1
~~~

Hoặc một key với danh sách ngăn dấu phẩy:

~~~http
GET /products?tag=java,spring HTTP/1.1
~~~

Spring Cloud OpenFeign hỗ trợ `@CollectionFormat` để điều khiển cách biểu diễn collection:

Vì `feign.CollectionFormat` là enum và `org.springframework.cloud.openfeign.CollectionFormat` là annotation có tên giống nhau, hãy import annotation Spring và dùng tên đầy đủ cho enum:

~~~java
import java.util.List;
import org.springframework.cloud.openfeign.CollectionFormat;

@CollectionFormat(feign.CollectionFormat.CSV)
@GetMapping("/products")
List<ProductDto> findByTags(@RequestParam("tag") List<String> tags);
~~~

Với format CSV, client dự kiến gửi `tag=java,spring` thay vì dạng mặc định **EXPLODED** cho nhiều giá trị. Cần khớp chính xác kiểu collection mà server chấp nhận. Với giá trị có dấu phẩy hoặc ký tự đặc biệt, kiểm thử encoding và decoding để tránh hiểu nhầm một phần tử thành nhiều phần tử.

## 8. Nhiều query field: @SpringQueryMap

Khi một endpoint có nhiều tham số tìm kiếm, khai báo từng `@RequestParam` trong mọi method có thể dài và khó bảo trì. **@SpringQueryMap** cho phép truyền một object hoặc Map có các thuộc tính cần chuyển thành query string.

~~~java
import org.springframework.cloud.openfeign.SpringQueryMap;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping("/products")
List<ProductDto> search(@SpringQueryMap ProductSearchCriteria criteria);
~~~

Ví dụ DTO:

~~~java
public final class ProductSearchCriteria {
    private String keyword;
    private String category;
    private Integer page;

    public ProductSearchCriteria(
            String keyword, String category, Integer page) {
        this.keyword = keyword;
        this.category = category;
        this.page = page;
    }

    public String getKeyword() { return keyword; }
    public String getCategory() { return category; }
    public Integer getPage() { return page; }
}
~~~

Một lời gọi với keyword `usb`, category `accessories` và page `1` dự kiến tạo `?keyword=usb&category=accessories&page=1`. Thứ tự các query parameter thường **không có ý nghĩa**; test nên so sánh theo key/value chứ không khẳng định đúng thứ tự trong raw string.

**Lưu ý quan trọng:** `@SpringQueryMap` là annotation riêng của Spring Cloud OpenFeign, không phải `@RequestBody`. Nó dùng cho query string, thường phù hợp với GET/search. Tránh truyền một DTO lọc tìm kiếm không có annotation lên GET vì SpringMvcContract có thể không phân loại tham số theo ý định và dẫn đến request body ngoài dự kiến.

Nếu tên field, định dạng date hoặc danh sách không khớp API, có thể viết custom `QueryMapEncoder`. Nhưng trước khi tùy chỉnh encoder cho tất cả client, nên cân nhắc một DTO riêng cho hợp đồng external API và giới hạn cấu hình theo đúng Feign client.

## 9. Header bằng @RequestHeader và thuộc tính headers

Header biểu diễn metadata cho request: loại dữ liệu, xác thực, tenant, correlation ID, điều kiện cập nhật và các yêu cầu trung gian.

### Header động của từng lời gọi

~~~java
@GetMapping("/products/{id}")
ProductDto getProduct(
        @PathVariable("id") long id,
        @RequestHeader("X-Request-ID") String requestId,
        @RequestHeader("X-Tenant-ID") String tenantId);
~~~

Mỗi lần gọi method cung cấp header tương ứng. Cách này hữu ích khi giá trị thuộc riêng một request hoặc tenant và caller cần thể hiện phụ thuộc đó rõ ràng.

### Header cố định theo contract

`@RequestMapping` và các shortcut hỗ trợ thuộc tính `headers`:

~~~java
@GetMapping(
        value = "/products",
        headers = "X-Api-Version=2",
        produces = MediaType.APPLICATION_JSON_VALUE)
List<ProductDto> listV2();
~~~

Theo SpringMvcContract, thuộc tính `headers` được phân tích để tạo metadata request. Dùng với header cố định được hợp đồng API yêu cầu; nếu phải đưa token/secret theo phiên hoặc theo tenant, ưu tiên header động hoặc interceptor có phạm vi an toàn.

### Interceptor cho header áp dụng chung

Khi mọi endpoint của một Feign client cần cùng một header, sử dụng `RequestInterceptor` thay vì lặp lại `@RequestHeader`:

~~~java
import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

public class CatalogFeignConfiguration {
    @Bean
    RequestInterceptor clientIdentityHeader() {
        return template ->
                template.header("X-Calling-Service", "integration-api");
    }
}
~~~

~~~java
@FeignClient(
        name = "catalog-api",
        configuration = CatalogFeignConfiguration.class)
public interface CatalogFeignClient {
    // Mapping methods...
}
~~~

`CatalogFeignConfiguration` ở ví dụ là cấu hình dành riêng cho client. Để tránh bean bị áp dụng ngoài ý muốn cho các Feign client khác, đặt class cấu hình trong package không nằm trong component scan chung (hoặc tổ chức scope rõ ràng). Với bearer token, interceptor phải lấy token hợp lệ từ lớp xác thực và không chia sẻ token giữa tenant; không hard-code credentials.

**Header nhạy cảm:** Không log `Authorization`, `Cookie`, `Proxy-Authorization`, `Set-Cookie` hoặc dữ liệu cá nhân. Nếu client theo redirect đến host khác, cần kiểm tra chính sách chuyển tiếp credential của HTTP transport.

## 10. Body JSON bằng @RequestBody, consumes và produces

`@RequestBody` xác định đối số được chuyển thành payload của HTTP request:

~~~java
@PostMapping(
        value = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
OrderDto createOrder(
        @RequestBody CreateOrderRequest body,
        @RequestHeader("Idempotency-Key") String key);
~~~

SpringEncoder thường sử dụng hệ thống `HttpMessageConverter` của Spring để serialize DTO phù hợp với Content-Type. Với Jackson được cấu hình, một DTO như:

~~~java
public record CreateOrderRequest(String sku, int quantity) {}
~~~

Có thể được gửi thành:

~~~http
POST /api/v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: 65f4c0b4-1

{"sku":"KB-42","quantity":2}
~~~

Đây là biểu diễn minh họa; các header bổ sung như Content-Length do HTTP transport có thể tự quyết định. Không tự đặt Content-Length nếu thư viện đang quản lý phần đóng khung request.

### consumes khác produces

| Thuộc tính | Thường tác động đến | Ý nghĩa |
| --- | --- | --- |
| `consumes = application/json` | **Content-Type** của request | Body gửi đi có định dạng JSON |
| `produces = application/json` | **Accept** của request | Client mong muốn representation JSON từ server |
| `@RequestBody` | Request body | Chọn đối tượng/body để encoder xử lý |
| Kiểu trả về `OrderDto` | Response decoder | Chuyển dữ liệu nhận về thành DTO |

`Accept` chỉ là thông tin thương lượng định dạng; server hoặc gateway vẫn có thể trả body khác, ví dụ HTML khi lỗi. Khi parse thất bại, phân biệt lỗi giải mã với HTTP status và lỗi mạng.

### Không tùy tiện truyền nhiều request body

Một method Feign thường chỉ có **một body được encode**. Nếu API cần truyền nhiều trường trong JSON, hãy gộp chúng vào **một DTO**:

~~~java
public record CreateOrderRequest(
        String sku,
        int quantity,
        String sourceSystem) {}

@PostMapping(value = "/orders",
             consumes = MediaType.APPLICATION_JSON_VALUE)
OrderDto create(@RequestBody CreateOrderRequest body);
~~~

Không nên đặt hai tham số `@RequestBody` riêng biệt với kỳ vọng chúng sẽ tự ghép thành một JSON object. Với multipart, cách tổ chức là nhiều `@RequestPart`, không phải nhiều JSON body độc lập.

### Dùng body trên GET có rủi ro

Đặc biệt tránh:

~~~java
// Không nên: một đối số phức tạp không ghi rõ nguồn dữ liệu.
@GetMapping("/products")
List<ProductDto> search(ProductSearchCriteria criteria);
~~~

Việc thiếu annotation có thể dẫn đến SpringMvcContract/encoder coi object là body, thậm chí gây hành vi method ngoài dự kiến ở một số tổ hợp Feign và HTTP transport. Với tìm kiếm, hãy viết `@SpringQueryMap` hoặc các `@RequestParam` rõ ràng. GET body không có ngữ nghĩa tương tác phổ quát và không được tất cả proxy/server hỗ trợ nhất quán.

## 11. Multipart và form data với @RequestPart

Nếu API nhận file, JSON body thông thường không đủ. Multipart chia request body thành các phần với tên và media type riêng.

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.multipart.MultipartFile;

@PostMapping(
        value = "/documents",
        consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
UploadReceipt upload(
        @RequestPart("file") MultipartFile file,
        @RequestPart("category") String category);
~~~

Với cấu hình Spring Cloud OpenFeign và encoder hỗ trợ multipart, client tạo các part tương ứng `file` và `category`. Cần kiểm thử byte file, filename, Content-Type của part, boundary, giới hạn dung lượng và cách encoder thực tế xử lý MultipartFile hoặc Resource.

**Phân biệt:**

- `@RequestBody`: thường dành cho toàn bộ body JSON/XML hoặc một payload duy nhất.
- `@RequestPart`: xác định **một phần** trong multipart request.
- `@RequestParam`: thường dành cho query parameter; đừng đánh đồng nó với multipart field chỉ vì ở server Spring MVC có thể binding theo nhiều nguồn dữ liệu.

Với file lớn, tránh giữ toàn bộ nội dung trong heap nếu có thể; chọn encoder/transport hỗ trợ streaming hoặc giới hạn kích thước phù hợp. Không dùng filename do người dùng cung cấp làm đường dẫn trực tiếp trên server.

### application/x-www-form-urlencoded

Một số API legacy nhận form-encoded body:

~~~http
POST /token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=catalog.read
~~~

Đây là body form, **không** phải query string. Nếu cần tích hợp, dùng encoder/form support phù hợp với phiên bản Spring Cloud OpenFeign và kiểm thử request thực tế. Không mặc định một DTO có `@RequestBody` với Content-Type form sẽ luôn được chuyển đúng như JSON.

## 12. @RequestMapping với params và headers

Ngoài annotation trên tham số, SpringMvcContract còn đọc **thuộc tính** của mapping annotation.

~~~java
@PostMapping(
        value = "/inventory/{sku}/reservations",
        params = "mode=preview",
        headers = "X-Api-Version=2",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
ReservationPreview preview(
        @PathVariable("sku") String sku,
        @RequestBody ReservationRequest request);
~~~

Trong một Feign client, `params = "mode=preview"` mô tả query parameter được thêm vào request. `headers = "X-Api-Version=2"` mô tả request header. Hai thuộc tính này vốn cũng có vai trò trong lựa chọn handler ở **Spring MVC server**, nhưng ở đây chúng được **SpringMvcContract** xử lý để tạo request của client.

Ví dụ request dự kiến:

~~~http
POST /api/v1/inventory/KB-42/reservations?mode=preview HTTP/1.1
X-Api-Version: 2
Content-Type: application/json
Accept: application/json

{"quantity":1}
~~~

Nếu server cần tham số `mode` được tính động, sử dụng `@RequestParam("mode")` thay vì hard-code trong annotation. Tương tự, nếu `X-Api-Version` thay đổi theo từng request, dùng `@RequestHeader` hoặc interceptor có chính sách phù hợp.

## 13. Mapping danh sách, Map và matrix variable

Không phải mọi API đều chỉ có scalar parameter.

### Danh sách và Map

- Với danh sách query, chọn `EXPLODED`, `CSV` hoặc format do API server yêu cầu.
- Với nhiều tên query có sẵn, `@SpringQueryMap` hỗ trợ POJO hoặc Map.
- Tránh dựa vào `Map.toString()` hay Java default `toString()` để serialize query.
- Với query có một phần giá trị null, cần kiểm thử key nào được giữ hoặc bỏ.
- Không đặt dữ liệu nhạy cảm trong query: URI thường bị ghi nhận ở nhiều lớp mạng và monitoring.

### @MatrixVariable

Spring Cloud OpenFeign cũng hỗ trợ matrix variable đặt trong path segment, ví dụ:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.MatrixVariable;

@GetMapping("/objects/links/{matrixVars}")
Map<String, String> links(
        @MatrixVariable Map<String, String> matrixVars);
~~~

Ví dụ matrix variable có dạng `/objects/links/type=primary;lang=vi`. Với OpenFeign, tên path placeholder **phải khớp tên matrix variable** theo quy tắc của Spring Cloud OpenFeign, khác với một số trường hợp binding phía Spring MVC server. Chỉ dùng matrix variable nếu API và proxy trên đường truyền hỗ trợ dấu chấm phẩy trong path.

## 14. Response mapping, status code và lỗi có khác request mapping không?

SpringMvcContract xác định request **được gửi như thế nào**. Khi nhận response, Feign và Spring Decoder/ErrorDecoder quyết định cách trả dữ liệu cho caller.

| Kiểu trả về | Điều nhận được | Khi phù hợp |
| --- | --- | --- |
| `ProductDto` | Đã giải mã response body thành DTO | Cần dữ liệu chính |
| `List<ProductDto>` | Danh sách DTO | API trả JSON array |
| `ResponseEntity<ProductDto>` | Status, headers và body DTO | Cần metadata/ETag/Location |
| `ResponseEntity<Void>` | Status và headers không cần DTO body | DELETE, 202 hoặc 204 |
| `void` | Caller không lấy body | Endpoint chỉ cần biết gọi thành công |
| `feign.Response` | Response cấp thấp, có thể mang body stream | Chỉ dùng khi cần kiểm soát body và phải đóng tài nguyên |

Ví dụ muốn lấy ETag:

~~~java
@GetMapping("/products/{id}")
ResponseEntity<ProductDto> getWithMetadata(
        @PathVariable("id") long id);
~~~

Caller có thể đọc:

~~~java
ResponseEntity<ProductDto> response =
        catalogClient.getWithMetadata(42);

String etag = response.getHeaders().getETag();
ProductDto product = response.getBody();
~~~

### FeignException khác lỗi transport

Với cấu hình mặc định, HTTP 4xx/5xx thường được đưa qua cơ chế lỗi của Feign và có thể tạo `FeignException` phù hợp. Nhưng:

- HTTP **404** không có nghĩa đối tượng Java sẽ mặc định trả null; thường là lỗi trừ khi đã cấu hình xử lý 404 khác.
- `ErrorDecoder` có thể chuyển status và error body thành lỗi ứng dụng.
- Kết nối bị từ chối, DNS/TLS failure hoặc read timeout không giống một response HTTP 500.
- Nếu server trả 200 nhưng body không decode thành DTO, đó là lỗi biểu diễn/giải mã; không nên ghi nó thành status 500 mà server chưa từng trả.
- Không ghi raw error body, token hoặc cookie vào log; lưu status, request ID và thông tin đã được che.

Ví dụ phân loại status trong caller:

~~~java
import feign.FeignException;

try {
    ProductDto product = catalogClient.getById(42, requestId);
    // Xử lý product...
} catch (FeignException.NotFound error) {
    // API trả 404; chọn xử lý nghiệp vụ "không tìm thấy".
} catch (FeignException error) {
    // Lưu error.status(), request ID và phân loại lỗi.
    // Không đưa error body chưa kiểm soát vào log.
}
~~~

`FeignException` có thể mang status và dữ liệu response tùy nguyên nhân. Với lỗi mạng chưa nhận response, phải kiểm tra cause và các subtype tương ứng thay vì mặc định status có giá trị. Nếu tùy chỉnh `ErrorDecoder`, nhớ kiểm soát giới hạn kích thước body và vòng đời stream.

## 15. Mapping đúng nhưng timeout và retry vẫn có thể sai

Annotation đúng chỉ đảm bảo HTTP request được mô tả chính xác. Nó **không tự** đảm bảo client gọi thành công khi mạng chậm, upstream lỗi hoặc lượng request tăng cao.

Ví dụ cấu hình theo named client:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalog-api:
            connectTimeout: 3000
            readTimeout: 8000
~~~

Các timeout này dùng đơn vị **milli giây** theo cấu hình Spring Cloud OpenFeign tương ứng. `connectTimeout` điều chỉnh thời gian chờ thiết lập kết nối; `readTimeout` liên quan việc đọc response. Đây không phải deadline tổng cho nhiều lượt retry, parse body và các bước nghiệp vụ sau lời gọi.

Trong Spring Cloud OpenFeign hiện đại, **`Retryer.NEVER_RETRY` được cấu hình mặc định bởi Spring Cloud**, khác với retryer mặc định của Feign thuần. Đừng viết bài giảng hoặc code mặc định rằng mọi IOException đều sẽ được thử lại tự động.

Với POST tạo đơn hàng:

~~~java
@PostMapping(
        value = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE)
OrderDto createOrder(
        @RequestBody CreateOrderRequest request,
        @RequestHeader("Idempotency-Key") String idempotencyKey);
~~~

Nếu timeout sau khi server đã nhận body, client không thể biết chắc đơn hàng chưa được tạo. Khi retry, cần cơ chế idempotency key/đối soát server, giới hạn số lần thử và tổng deadline. Không dùng annotation `@PostMapping` như căn cứ để quyết định retry an toàn hay không.

### OpenFeign khác WebClient

Spring Cloud OpenFeign là **declarative client theo mô hình blocking** trong cách dùng thông thường. Interface trông rất ngắn gọn nhưng mỗi lần gọi đồng bộ vẫn có thể giữ thread trong lúc chờ HTTP. Nếu cần luồng reactive với backpressure và cancellation, Spring WebClient hoặc Spring HTTP Service Clients trên reactive stack là lựa chọn kiến trúc khác; không giả định chỉ đổi kiểu trả về Feign thành `Mono<T>` là có reactive transport đúng nghĩa.

## 16. Các lỗi phổ biến về Spring MVC contract

| Sai lầm | Triệu chứng | Cách sửa |
| --- | --- | --- |
| Dùng `@RequestMapping` trên interface `@FeignClient` | Contract không hỗ trợ class-level mapping | Dùng `@FeignClient(path=...)` và method-level mapping |
| Không ghi tên rõ trong `@PathVariable` | Không khớp template hoặc phụ thuộc metadata compiler | Dùng `@PathVariable("id")` trùng với `{id}` |
| Nhầm path variable và query | URI không khớp endpoint | Path dùng `@PathVariable`; query dùng `@RequestParam` |
| GET có DTO phức tạp không annotation | Query không được gửi như mong đợi; có thể thành body | Dùng `@SpringQueryMap` hoặc `@RequestParam` |
| Trộn `@RequestLine` Feign native với Spring MVC contract | Runtime contract không nhận annotation | Giữ một contract nhất quán |
| Gửi JSON nhưng thiếu media type/encoder | Server trả 415 hoặc body sai định dạng | `consumes=application/json`, DTO và encoder đúng |
| Coi `produces` là Content-Type request | Gửi/đọc sai media type | `produces` đặt Accept, `consumes` đặt Content-Type |
| Gắn Authorization cố định cho client đa host/tenant | Có thể lộ token sai authority | Scoped client/interceptor, kiểm soát host và redirect |
| Không xử lý query list format | Server nhận thiếu/sai bộ lọc | Chỉ rõ CollectionFormat và test serialization |
| Dùng `@RequestBody` nhiều lần | Mapping body không rõ hoặc lỗi contract | Gộp thành một DTO hoặc dùng multipart |
| Đọc body từ `feign.Response` rồi bỏ không đóng | Rò rỉ connection/resource | Đóng response/body theo hợp đồng |
| Mong 404 tự trả null | Lỗi FeignException không được xử lý | Xử lý lỗi 404 có chủ đích |
| Tự retry POST khi mất response | Có thể tạo trùng giao dịch | Idempotency key, đối soát, retry budget |
| Dùng config Feign đặt trong component scan toàn cục | Một số interceptor/encoder có thể ảnh hưởng nhiều client | Giới hạn package/scope cấu hình |

## 17. Kiểm thử chính xác hợp đồng HTTP đã khai báo

Kiểm tra rằng Java method có annotation đúng **chưa đủ**. Cần quan sát request trên wire mà Feign thực sự gửi. Một mock HTTP server như WireMock hoặc MockWebServer giúp kiểm soát response và ghi lại method, path, query, headers và body.

### Tình huống mẫu

Giả sử gọi:

~~~java
catalogClient.search("bàn phím & chuột", null, 1);
~~~

Mock server cần xác minh:

1. Method đúng **GET**, không bất ngờ thành POST.
2. Path đúng `/api/v1/products`.
3. Query `q` có giá trị được encode/decode chính xác là `bàn phím & chuột`.
4. Query `page=1` hiện diện.
5. Tham số `category` được xử lý theo hợp đồng vắng mặt/null, không thành chuỗi `null`.
6. Không vô tình gửi body hoặc header nhạy cảm.

Với POST:

~~~java
catalogClient.create(
        new CatalogFeignClient.CreateProductRequest(
                "USB-C adapter", "accessories"),
        "order-123");
~~~

Mock server cần thấy:

~~~http
POST /api/v1/products HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-123

{"name":"USB-C adapter","category":"accessories"}
~~~

Thứ tự JSON properties và một số header cấp transport không nhất thiết ổn định giữa các encoder. Thay vì so sánh nguyên chuỗi request, kiểm tra **JSON structure** và header quan trọng. Nếu dùng `@SpringQueryMap`, kiểm tra tên field, null handling, list và date. Nếu dùng multipart, kiểm tra part name, MIME type, filename và bytes thực tế.

### Ma trận kiểm thử đề xuất

| Tình huống | Điều phải xác minh |
| --- | --- |
| GET với `@PathVariable` | Thay đúng path segment, encode ký tự đặc biệt |
| GET với `@RequestParam` | Query đúng key/value, optional và nhiều giá trị |
| `@SpringQueryMap` | Object trở thành query, không thành request body |
| `@CollectionFormat(CSV)` | Danh sách xuất theo format API yêu cầu |
| `@RequestHeader` | Header đúng giá trị, không trùng ngoài ý muốn |
| POST/PUT JSON | Body encode đúng và Content-Type/Accept đúng |
| PATCH | Transport hỗ trợ method và media type patch đúng |
| Multipart | Đúng từng part, filename và content bytes |
| 201 + Location | Có thể lấy metadata khi trả ResponseEntity |
| 204/HEAD | Không cố parse response body không tồn tại |
| 400/404/422 | Status lỗi được phân loại đúng, không mất mã lỗi |
| 429/503 | Không retry ngoài chính sách, có xử lý Retry-After khi cần |
| DNS/TLS/connection reset | Phân biệt lỗi transport với HTTP status |
| Server đóng body giữa chừng | Không trả DTO chưa hoàn chỉnh, đóng tài nguyên |
| Nhiều request đồng thời | Không trộn tenant token/correlation ID |
| GET URI có dấu `/` và Unicode | Đúng encoding của path/query theo hợp đồng |

Một số test cần chạy với HTTP transport thực vì contract test đơn thuần không phát hiện lỗi TLS, proxy, connection pooling và ngắt stream. Khi tích hợp Spring Cloud Contract, xem tài liệu về lazy attribute resolution nếu phải tạo Feign client trong ngữ cảnh test đặc thù.

## 18. Checklist trước khi đưa Feign contract vào production

- [ ] Client được đăng ký qua `@EnableFeignClients` đúng package/module.
- [ ] `name`, `url` và `path` được chọn đúng mục đích; không dùng class-level `@RequestMapping`.
- [ ] Mỗi method có mapping HTTP verb rõ ràng và chính xác với server contract.
- [ ] Tên `@PathVariable` trùng placeholder và có test ký tự đặc biệt.
- [ ] Query dùng `@RequestParam` hoặc `@SpringQueryMap` đúng nghĩa; null và collection format được kiểm thử.
- [ ] Header động dùng `@RequestHeader`; header chung dùng interceptor có phạm vi phù hợp.
- [ ] `consumes` và `produces` đúng loại body request/response.
- [ ] JSON body có đúng một `@RequestBody` với DTO và encoder thích hợp.
- [ ] Multipart dùng `@RequestPart` và encoder hỗ trợ đúng từng part.
- [ ] Kiểu trả về DTO/ResponseEntity/void phù hợp status, body và metadata cần lấy.
- [ ] Đã phân biệt FeignException do HTTP lỗi với lỗi mạng, timeout và decode.
- [ ] Có connect/read timeout, retry policy, idempotency và deadline tổng.
- [ ] Không log Authorization, cookie, query bí mật hoặc body nhạy cảm.
- [ ] Có contract test HTTP thực với mock server cho method/path/query/header/body và các status lỗi.

## 19. Tự kiểm tra

1. `SpringMvcContract` có vai trò gì? Nó có tạo route inbound như `@RestController` không?
2. Vì sao nên dùng `@FeignClient(path="/api/v1")` thay vì đặt `@RequestMapping("/api/v1")` trên interface?
3. `@PathVariable("sku")` và `@RequestParam("sku")` đưa cùng chuỗi SKU vào vị trí nào của HTTP request?
4. Với DTO tìm kiếm nhiều field, tại sao dùng `@SpringQueryMap` thay vì `@RequestBody` trên GET?
5. Khác nhau giữa `consumes` và `produces` ở request đi ra?
6. Khi nào nên dùng `@RequestHeader` trên method, khi nào dùng RequestInterceptor?
7. Client gửi tag theo `tag=a&tag=b`, nhưng server muốn `tag=a,b`. Cần xem annotation/cấu hình nào?
8. Vì sao request tạo đơn sau khi timeout không được retry vô điều kiện?
9. Trả `ResponseEntity<Void>` khác gì trả `void` khi endpoint trả 204 hoặc 202?
10. Một test chỉ gọi Java method stub và khẳng định DTO đúng có chứng minh URI/query/body Feign gửi chính xác chưa?

**Gợi ý đáp án:** (1) Đọc annotation và chuyển thành Feign request metadata; không đăng ký endpoint inbound. (2) Class-level `@RequestMapping` trên Feign client không được hỗ trợ; `path` là base path thích hợp. (3) Path segment và query string. (4) DTO tìm kiếm phải được encode thành query, không phải GET body. (5) Content-Type request và Accept request. (6) Header thay đổi từng lời gọi so với chính sách chung của client. (7) `@CollectionFormat(feign.CollectionFormat.CSV)`. (8) Server có thể đã xử lý request, cần idempotency/đối soát. (9) ResponseEntity giữ status/headers, void bỏ các metadata đó ở tầng gọi. (10) Chưa; cần mock HTTP server hoặc test contract/transport xác minh wire request.

## Tài liệu tham khảo

- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): `@FeignClient`, SpringMvcContract, `@SpringQueryMap`, `@CollectionFormat`, mapping annotation và cấu hình named client.
- [Spring Framework — Annotated Controllers](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller.html): ý nghĩa của `@RequestMapping`, `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody` trên Spring MVC; phân biệt vai trò server với Feign client.
- [Spring Framework — HTTP Message Conversion](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html): media type và converter sử dụng để chuyển object thành representation.
- [OpenFeign — Core Repository](https://github.com/OpenFeign/feign): kiến trúc Feign, Contract, Encoder, Decoder, RequestInterceptor, ErrorDecoder.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa HTTP method, request target, status và headers.

**Kết luận:** Spring MVC contract làm cho lời gọi HTTP trong Spring Cloud OpenFeign dễ đọc bằng Java interface, nhưng tính đúng đắn vẫn nằm ở việc ánh xạ **đúng method, path, query, headers và body**. Kết hợp contract rõ ràng với kiểm thử request thực tế, xử lý lỗi có phân loại và chính sách timeout/retry phù hợp sẽ tạo HTTP client đáng tin cậy trong hệ thống tích hợp dịch vụ.
