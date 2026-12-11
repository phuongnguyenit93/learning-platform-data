# @EnableFeignClients, @FeignClient, name, contextId và URL đích

## 1. Vì sao phải phân biệt tên client, ngữ cảnh cấu hình và địa chỉ thật?

Trong chương **Spring Cloud OpenFeign** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là xây dựng một HTTP client tin cậy để tích hợp các dịch vụ ngoài: khai báo URI, method và headers nhất quán; định tuyến đến đúng hệ thống đích; quản lý xác thực, timeout, retry và connection; phân loại lỗi; quan sát và kiểm thử những tình huống mạng bất thường.

Spring Cloud OpenFeign cho phép khai báo lời gọi HTTP bằng **Java interface**. Thay vì viết mã gửi request ở mọi nơi, ứng dụng định nghĩa giao diện, đánh dấu `@FeignClient` và để Spring tạo một proxy thực hiện request khi phương thức được gọi.

Cách khai báo ngắn này rất dễ dẫn đến một số hiểu lầm:

1. Coi `name` là hostname thật, dù nó có thể chỉ là **service ID** cho load balancing hoặc tên logic của client.
2. Coi `contextId` là URL đích, dù nó chủ yếu **định danh ngữ cảnh cấu hình riêng** của Feign client.
3. Cho rằng đặt `url` trong cả annotation và YAML thì YAML luôn thắng; thực tế **URL của annotation có ưu tiên** trong trường hợp đó.
4. Cho rằng thêm `@FeignClient` là đủ để Spring quét ra bean, trong khi chưa bật `@EnableFeignClients` hoặc quét sai package.
5. Cho rằng client không ghi URL thì Spring sẽ tự biết IP server; thực tế cần cơ chế load balancing/service discovery hoặc danh sách instance đã cấu hình.
6. Tạo hai interface cùng `name` nhưng không có `contextId` riêng, gây xung đột cấu hình hoặc bean.
7. Dùng một cấu hình xác thực chung cho nhiều upstream, vô tình gửi token nhầm đích.

Một ví dụ thực tế: ứng dụng gọi Catalog và Billing. Catalog có URL môi trường staging/production khác nhau; Billing cần token audience riêng và timeout ngắn. Đặt đúng `name`, `contextId`, `url` và ranh giới quét bean giúp không gửi nhầm request, đồng thời giữ cho những chính sách kết nối và lỗi được tách biệt.

**Phạm vi phiên bản:** mã minh họa theo Java 17+, Spring Boot 3.x với Spring Cloud OpenFeign 4.x và mô hình tương ứng ở các phiên bản được tài liệu hóa mới hơn. Tên property trong ví dụ dùng namespace `spring.cloud.openfeign.*`, **không** dùng namespace `feign.client.*` của các release cũ. Trước khi thêm dependency, hãy dùng bảng tương thích Spring Boot/Spring Cloud BOM của chính dự án; không ghép các phiên bản tùy ý.

## 2. Mô hình hoạt động: annotation, Feign proxy và transport

~~~mermaid
flowchart TD
    A["Spring Boot khởi động"] --> B["@EnableFeignClients quét interface"]
    B --> C["@FeignClient name / contextId / url"]
    C --> D["Feign client bean và named child context"]
    D --> E["Encoder, Decoder, Contract, Interceptor, Client"]
    E --> F["Ứng dụng inject interface và gọi method"]
    F --> G["Tạo RequestTemplate: method, path, query, headers, body"]
    G --> H{"Có URL đích trực tiếp?"}
    H -- "Có" --> I["Đi trực tiếp URL từ annotation/config"]
    H -- "Không" --> J["Dùng service ID name"]
    J --> K["LoadBalancer và danh sách instances"]
    K --> L["Host/IP:port được chọn"]
    I --> M["HTTP transport: DNS, TCP, TLS, pool"]
    L --> M
    M --> N["HTTP response hoặc lỗi network"]
    N --> O["Decode T/ResponseEntity hoặc ném exception"]
~~~

Cần phân biệt ba tầng:

| Tầng | Cấu phần | Trách nhiệm |
| --- | --- | --- |
| Khai báo | `@FeignClient`, `@GetMapping`, `@PostMapping`, `@PathVariable` | HTTP method, path, dữ liệu đầu vào và hợp đồng Java |
| Tổ chức client | `@EnableFeignClients`, `name`, `contextId`, cấu hình Feign | Đăng ký proxy, tạo context/beans và xác định target |
| Truyền thông | Feign `Client`, Apache HttpClient 5 hoặc transport khác, LoadBalancer | Kết nối, TLS/proxy, socket, request, response, retry ở các tầng phù hợp |

Feign interface là **client-side contract**, không phải Spring MVC controller nhận request từ bên ngoài. Một `@GetMapping` trên Feign interface mô tả lời gọi outbound.

### 2.1. Named client và child context

Với mỗi Feign client, Spring Cloud cung cấp một tập thành phần (thường gọi là *ensemble*), có thể gồm:

- `Encoder` để biến request body thành bytes.
- `Decoder` để chuyển response body thành Java object.
- `Contract` để hiểu annotation như `@GetMapping` và `@RequestParam`.
- `RequestInterceptor` để thêm headers được phép.
- `Client` bên dưới để thực hiện HTTP request.
- Các bean bổ sung cho retry, logging, observation và circuit breaker khi được cấu hình.

Nhiều cấu hình được tạo dựa trên `FeignClientsConfiguration`. `contextId` giúp đặt định danh riêng cho tập cấu hình này, đặc biệt khi **hai interface cùng một service ID** nhưng cần encoder, timeout hoặc interceptor khác nhau.

## 3. Phụ thuộc Maven/Gradle và bật Feign clients

### 3.1. Starter OpenFeign

Với Spring Cloud BOM phù hợp với Spring Boot đang dùng, dependency cơ bản:

~~~xml
<!-- Bản cụ thể được quản lý bởi Spring Cloud BOM của dự án. -->
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
</dependency>
~~~

Hoặc với Gradle:

~~~groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
}
~~~

**Không cố định version dependency ngẫu nhiên trong snippet.** Ví dụ này giả định dự án đã dùng dependency management Spring Cloud theo release train phù hợp. Khi muốn dùng service ID + load balancing, `spring-cloud-starter-loadbalancer` có thể cần được bổ sung rõ ràng vì là dependency tùy chọn.

~~~groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
    implementation 'org.springframework.cloud:spring-cloud-starter-loadbalancer'
}
~~~

Dependency LoadBalancer **không tự sinh danh sách máy chủ**. Bạn còn cần discovery client, cấu hình static instances hoặc một `ServiceInstanceListSupplier`/cơ chế tương ứng.

### 3.2. @EnableFeignClients đăng ký các proxy

Ví dụ một ứng dụng có client interface `CatalogFeignClient`:

~~~java
package com.example.integration;

import com.example.integration.client.CatalogFeignClient;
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

`@EnableFeignClients` kích hoạt việc tìm và đăng ký các interface Feign. Đặt `clients = ...` khi muốn chỉ định rõ interface, đặc biệt trong project nhiều module hoặc có các package không cùng nhánh với application class.

Một cách khác:

~~~java
@SpringBootApplication
@EnableFeignClients(
        basePackages = "com.example.integration.client")
public class IntegrationApplication {
    // main(...) giống như ví dụ trước.
}
~~~

Không sao chép cả hai class `IntegrationApplication` vào cùng một project; đây là hai **phương án thay thế**.

### 3.3. Khi nào dùng clients, basePackages, basePackageClasses?

| Cách chỉ định | Điểm mạnh | Rủi ro khi dùng không đúng |
| --- | --- | --- |
| `@EnableFeignClients` không tham số | Gọn, quét từ package liên quan đến class cấu hình | Có thể bỏ sót Feign interface ở package/module khác |
| `basePackages = "..."` | Quét một hoặc nhiều package rõ ràng | Sai chuỗi tên package khiến không có client bean |
| `basePackageClasses = ...` | Dùng class/interface làm mốc package, thuận tiện khi refactor | Quét cả package chứa class mốc, không chỉ một client |
| `clients = ...` | Danh sách interface chính xác, dễ kiểm soát | Phải bổ sung interface mới vào danh sách |

Trong cấu trúc nhiều module, cấu hình scanner là nguyên nhân phổ biến của lỗi *No qualifying bean of type ...*. Không chữa bằng cách đặt `@Component` lên Feign interface; hãy sửa cách đăng ký client.

### 3.4. Không khởi tạo Feign client quá sớm

Tránh gọi Feign client khi Spring context còn trong giai đoạn xử lý cấu hình ban đầu, đặc biệt từ `FactoryBean` hoặc logic tạo bean có vòng phụ thuộc. Việc tạo Feign client có thể kích hoạt khởi tạo child context. Nếu có nhu cầu lấy bean trễ, Spring khuyến nghị cân nhắc `ObjectProvider<T>` hoặc tổ chức lại lifecycle, chứ không gọi API ngoài trong constructor cấu hình.

## 4. @FeignClient: các thuộc tính liên quan đến định tuyến

Một interface tối giản:

~~~java
package com.example.integration.client;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

record ItemDto(String sku, String name) {}

@FeignClient(name = "catalog-provider")
public interface CatalogFeignClient {

    @GetMapping("/v1/items/{sku}")
    ItemDto findBySku(@PathVariable("sku") String sku);
}
~~~

Đoạn trên chỉ có `name`, không có `url`. Nó **không chỉ định một host tĩnh**; khi gọi, hệ thống cần giải quyết service ID theo cơ chế load balancing/instance selection được cấu hình.

### 4.1. Bảng các thuộc tính quan trọng

| Thuộc tính | Chức năng | Câu hỏi cần hỏi |
| --- | --- | --- |
| `name` | Tên logic/named client; có thể là service ID dùng cho LoadBalancer | Đây là service được discover hay chỉ là tên client direct URL? |
| `value` | Alias của `name` | Có dùng nhất quán không? |
| `contextId` | Phân biệt ngữ cảnh cấu hình/bean alias cho từng client | Có nhiều interface chung `name` nhưng khác cấu hình không? |
| `url` | URL đích được chỉ định trực tiếp | Có đang bỏ qua service discovery/load balancing không? |
| `path` | Prefix path bổ sung cho các method request | Prefix và path có lặp `/v1` không? |
| `configuration` | Cấu hình riêng cho Feign client | Bean này có bị component scan thành global default không? |
| `qualifiers` | Alias hỗ trợ inject client bean theo qualifier | Có cần phân biệt beans theo tên không? |
| `dismiss404` | Chọn xử lý đặc biệt với HTTP 404 theo decoder | Có thật sự muốn 404 không đi qua lỗi mặc định không? |
| `fallback`/`fallbackFactory` | Định nghĩa fallback khi tích hợp circuit breaker phù hợp | Có đang che giấu sự cố hoặc trả dữ liệu sai không? |

Trong Spring Cloud OpenFeign hiện đại, **không dựa vào `url` đơn độc**: `name` vẫn cần được đặt. `contextId` không thay thế `url`; và `name` không bảo đảm một DNS hostname cùng tên tồn tại.

### 4.2. Ví dụ đầy đủ với URL trực tiếp

~~~java
package com.example.integration.client;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient",
        url = "${partners.catalog.base-url}")
public interface CatalogReadClient {

    @GetMapping(
            value = "/v1/items/{sku}",
            produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ItemDto> findItem(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Correlation-ID") String correlationId);
}
~~~

Property ứng dụng:

~~~yaml
partners:
  catalog:
    base-url: https://catalog.partner.example
~~~

Khi caller gọi:

~~~java
ResponseEntity<ItemDto> response =
        catalogReadClient.findItem("SKU-17", "corr-7f8a");

int httpStatus = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
ItemDto item = response.getBody();
~~~

`catalogReadClient` ở đoạn cuối là bean được inject vào service. Khi Spring tạo client, placeholder `${partners.catalog.base-url}` được resolve từ Environment.

**Điều quan trọng:** với `url` trong annotation, Feign target là URL được cung cấp. LoadBalancer không được dùng để chọn instance theo `name` cho request này. `name` vẫn giữ vai trò định danh client và cấu hình liên quan, nhưng **không ép đi qua discovery**.

## 5. Phân biệt name, contextId, URL và Java interface name

Một interface có thể chứa bốn tên khác nhau:

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient",
        url = "${partners.catalog.base-url}")
public interface CatalogReadClient {
    // Các method HTTP...
}
~~~

| Thành phần | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Java interface | `CatalogReadClient` | Kiểu mà service inject vào |
| `name` | `catalog-provider` | Tên logic hoặc service ID nếu dùng discovery |
| `contextId` | `catalogReadClient` | Định danh bộ cấu hình Feign client trong context |
| `url` | `https://catalog.partner.example` sau resolve | Đích HTTP cụ thể để kết nối |

### 5.1. name không phải URL và cũng không phải bean name theo nghĩa đơn giản

Tài liệu Spring mô tả `name` là tên của **named client**. Nếu không có URL trực tiếp, nó thường tương ứng **service ID** mà LoadBalancer dùng để tìm danh sách server.

Feign bean mà ứng dụng inject thường được định danh theo **tên đầy đủ của Java interface**; `qualifiers` có thể cung cấp alias. Vì vậy, đổi `name` từ `catalog-provider` sang `catalog-read` không tương đương đổi Java type `CatalogReadClient`, và đổi `contextId` không tự đổi đích server.

### 5.2. contextId có thực sự cần cho mỗi client?

Nếu ứng dụng có một client duy nhất cho service `catalog-provider`, có thể không cần đặt `contextId`. Nhưng nếu có nhiều interface cùng `name`, mỗi interface cần policy riêng, việc đặt `contextId` rõ ràng giúp tránh xung đột các tên configuration bean và ngữ cảnh cấu hình.

Khuyến nghị mang tính quy ước:

- `name`: dùng tên dependency/service ID ổn định, ví dụ `inventory-provider`.
- `contextId`: dùng tên cho **vai trò/đối tượng client** riêng, ví dụ `inventoryReadClient` và `inventoryWriteClient`.
- `url`: chọn nguồn cấu hình theo môi trường, không hardcode secret hoặc URL staging vào code production.
- `qualifiers`: chỉ dùng khi cách inject đòi hỏi alias cụ thể.

Không đặt một URL khác nhau vào `contextId` rồi kỳ vọng Spring chuyển traffic; contextId không phải tham số định tuyến.

## 6. Bốn trường hợp xác định URL đích

Đây là bảng quan trọng nhất khi chẩn đoán “vì sao request đi nhầm máy chủ”.

| URL tại `@FeignClient` | URL tại `spring.cloud.openfeign.client.config.<clientId>.url` | Đích được chọn | Load balancing theo name? |
| --- | --- | --- | --- |
| Có | Không | URL của annotation | Không |
| Có | Có | **URL của annotation thắng**; URL property không được dùng cho target này | Không |
| Không | Có | URL từ configuration property | Không |
| Không | Không | Dùng `name` để resolve service instances | Có, khi tích hợp LoadBalancer và nguồn instances phù hợp |

### 6.1. Trường hợp A: URL trong annotation

~~~java
@FeignClient(
        name = "catalog-provider",
        url = "https://catalog.partner.example")
public interface CatalogClient {
    @GetMapping("/health")
    String health();
}
~~~

Cách này đơn giản cho một host tĩnh, nhưng gây khó khi mỗi môi trường dùng địa chỉ khác. Thường nên chọn **placeholder**:

~~~java
@FeignClient(
        name = "catalog-provider",
        url = "${partners.catalog.base-url}")
public interface CatalogClient {
    @GetMapping("/health")
    String health();
}
~~~

Khi cả annotation và property cấu hình Feign URL đều được đặt, **annotation có ưu tiên**. Đừng cố thay endpoint bằng `spring.cloud.openfeign.client.config.catalog-provider.url` nếu annotation vẫn khai báo URL khác.

### 6.2. Trường hợp B: URL chỉ ở cấu hình

Đây là lựa chọn thuận tiện khi muốn đổi URL theo môi trường mà không thay annotation:

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient")
public interface CatalogReadClient {
    @GetMapping("/v1/items/{sku}")
    ItemDto findItem(@PathVariable("sku") String sku);
}
~~~

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            url: https://catalog.partner.example
            connectTimeout: 3000
            readTimeout: 8000
            loggerLevel: basic
~~~

Ở ví dụ này, property key dùng `catalogReadClient`, tức định danh client đã chọn bằng `contextId`. Với những client không có contextId riêng, thường dùng tên client cho key. **Hãy kiểm chứng key thực tế**, đặc biệt khi nhiều interface cùng `name`: đặt toàn bộ URL dưới service name chung có thể không cấu hình được từng proxy như mong muốn.

Các số `connectTimeout` và `readTimeout` trong ví dụ là **mili giây** theo property Feign; không phải tổng deadline của toàn bộ nghiệp vụ, retry hay body parse.

### 6.3. Trường hợp C: không khai báo URL, dùng service discovery

~~~java
@FeignClient(name = "inventory-service")
public interface InventoryClient {
    @GetMapping("/v1/stock/{sku}")
    StockDto stock(@PathVariable("sku") String sku);
}
~~~

Khi không có URL trực tiếp, Spring Cloud LoadBalancer sử dụng `inventory-service` làm service ID để chọn một instance từ nguồn đã cấu hình.

Ví dụ một danh sách instances cố định dành cho môi trường lab:

~~~yaml
spring:
  cloud:
    discovery:
      client:
        simple:
          instances:
            inventory-service:
              - uri: http://inventory-a.internal:8080
              - uri: http://inventory-b.internal:8080
~~~

Ví dụ trên còn giả định ứng dụng đã có `spring-cloud-starter-loadbalancer` và các hostname có thể kết nối từ môi trường chạy. Dùng service registry (Eureka, Consul...) hoặc supplier khác thì cấu hình nguồn instances theo hệ thống đó, không phải theo cùng một YAML lab.

**Không có discovery hay static instances không phải là “Spring tự gọi DNS inventory-service thành công”.** Nếu thiếu LoadBalancer hoặc không có instance cho service ID, gọi request có thể thất bại thay vì tự tạo host phù hợp.

### 6.4. Trường hợp D: annotation và property cùng có URL

~~~java
@FeignClient(
        name = "inventory-service",
        url = "https://fixed.example.net")
public interface InventoryClient {
    @GetMapping("/health")
    String health();
}
~~~

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            url: https://other.example.net
~~~

Đích được chọn theo **annotation** trong trường hợp này. Cấu hình URL property không phải override mặc định cho `url` tại annotation. Khi cần một nguồn chân lý có thể thay đổi theo profile, hãy chọn URL property **hoặc** annotation placeholder trỏ tới một property và tránh cấu hình hai nơi với ý nghĩa khác nhau.

## 7. path, URI variables và cách tránh sai địa chỉ

`@FeignClient(path = "/v1")` thêm một prefix path cho các mapping trong interface.

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogV1Client",
        url = "${partners.catalog.base-url}",
        path = "/v1")
public interface CatalogV1Client {

    @GetMapping("/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);

    @GetMapping("/items")
    java.util.List<ItemDto> search(
            @RequestParam("q") String keyword);
}
~~~

Với URL origin `https://catalog.partner.example`, method `find("SKU-17")` hướng tới đường dẫn `/v1/items/SKU-17`. Không đặt lặp `/v1` ở cả URL có path prefix, thuộc tính `path` và `@GetMapping` nếu không chủ định.

### 7.1. URI variable không giống raw path

Một SKU như `A/B` là ví dụ dễ lỗi:

~~~java
catalog.find("A/B");
~~~

Trong HTTP URL, dấu `/` là ký tự phân tách path. Spring Cloud OpenFeign có cấu hình liên quan việc encode slash, ví dụ `spring.cloud.openfeign.client.decode-slash` với semantics đặc thù; không giả định Feign có cùng encoding mode như Spring `RestClient`/`WebClient`.

Đối với identifier có ký tự reserved:

1. Kiểm tra hợp đồng upstream có cho `/`, `%`, `?` trong ID không.
2. Viết test với một HTTP test server để kiểm tra **request target thực** trước và sau decode.
3. Tránh tự encode hai lần, ví dụ `%2F` bị gửi thành `%252F`.
4. Không dùng URL được tạo bằng nối raw input thành host/path/query không giới hạn.

Với query string, dùng `@RequestParam` và contract Spring MVC thay vì tự ghép `?q=...&page=...`:

~~~java
@GetMapping("/items")
java.util.List<ItemDto> search(
        @RequestParam("q") String keyword,
        @RequestParam("page") int page);
~~~

Khi endpoint nhận nhiều giá trị cùng tên, hãy kiểm tra representation phía server mong muốn (ví dụ nhiều `tag` hay `tag=a,b`) và cấu hình encoder thích hợp.

## 8. Hai Feign clients cùng name nhưng contextId khác nhau

Một service `inventory-service` có thể dùng chung phía server nhưng có hai trách nhiệm:

- Client đọc dữ liệu, timeout ngắn và chỉ cần GET.
- Client ghi số lượng tồn kho, có xác thực đặc biệt, idempotency key và timeout dài hơn.

Nếu cả hai interface chỉ ghi:

~~~java
@FeignClient(name = "inventory-service")
public interface InventoryReadClient { /* ... */ }

@FeignClient(name = "inventory-service")
public interface InventoryWriteClient { /* ... */ }
~~~

thì có nguy cơ xung đột named configuration context/beans. Cách phân biệt chuẩn là thêm `contextId`:

~~~java
@FeignClient(
        name = "inventory-service",
        contextId = "inventoryReadClient",
        configuration = InventoryReadFeignConfig.class)
public interface InventoryReadClient {

    @GetMapping("/v1/stock/{sku}")
    StockDto stock(@PathVariable("sku") String sku);
}

@FeignClient(
        name = "inventory-service",
        contextId = "inventoryWriteClient",
        configuration = InventoryWriteFeignConfig.class)
public interface InventoryWriteClient {

    @PostMapping("/v1/adjustments")
    AdjustmentDto adjust(
            @RequestBody AdjustmentCommand command,
            @RequestHeader("Idempotency-Key") String key);
}
~~~

`InventoryReadFeignConfig` và `InventoryWriteFeignConfig` là các class cấu hình riêng do ứng dụng định nghĩa. Nếu để chúng được scan thành global `@Configuration` trong parent context, bean encoder/interceptor/decoder có thể trở thành mặc định cho nhiều Feign clients khác. Nên đặt class cấu hình client ở package ngoài phạm vi component scan mặc định, hoặc quản lý bằng exclude phù hợp.

### 8.1. Hai URL property riêng dù cùng service name

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryReadClient:
            url: https://inventory.partner.example
            connectTimeout: 2000
            readTimeout: 4000
          inventoryWriteClient:
            url: https://inventory.partner.example
            connectTimeout: 3000
            readTimeout: 12000
~~~

Cả hai cùng đi một origin, nhưng **mỗi contextId có cấu hình riêng**. Ví dụ này dùng direct URL từ properties, nên **không đi qua service-instance load balancing** mặc dù `name` giống nhau.

Nếu muốn dùng LoadBalancer với service ID `inventory-service`, bỏ `url` tại annotation và properties của cả hai client, rồi cấu hình nguồn instances cho `inventory-service`. Phân biệt contextId **không** làm thay đổi service ID.

### 8.2. contextId không tạo cách ly bảo mật tuyệt đối

Hai contextId khác nhau phân biệt cấu hình Feign, nhưng các bean của parent Spring context có thể vẫn được thừa hưởng. Nếu ứng dụng khai báo `RequestInterceptor` gắn bearer token toàn cục, hai Feign clients khác nhau vẫn có thể cùng dùng nó.

Để tách xác thực theo đích:

- Cấu hình interceptor theo từng Feign client.
- Giới hạn token theo audience/host và scope thích hợp.
- Không đặt interceptor riêng trong vùng component scan toàn cục ngoài ý muốn.
- Test rằng client A **không** gửi `Authorization` của client B.
- Xem xét quyền thừa hưởng bean của parent context nếu cần cấu hình isolation sâu hơn.

## 9. @FeignClient.configuration và defaultConfiguration: chính sách ở đâu?

Có ba nguồn cấu hình thường gặp:

| Nguồn | Phạm vi | Ví dụ |
| --- | --- | --- |
| `@FeignClient(configuration = ...)` | Một client hoặc một named context | Encoder, ErrorDecoder, Retryer riêng |
| `@EnableFeignClients(defaultConfiguration = ...)` | Chính sách mặc định cho mọi client do cơ chế đó tạo | Default interceptor/tracing được kiểm soát |
| `spring.cloud.openfeign.client.config.<id>.*` | Cấu hình theo client từ Environment | URL, timeout, logger level, encoder/decoder được khai báo phù hợp |

Nếu properties và class cấu hình Feign cùng đặt một giá trị, **properties thường có ưu tiên** theo mặc định. Có thể thay đổi thứ tự ưu tiên qua `spring.cloud.openfeign.client.default-to-properties=false` trong các phiên bản hỗ trợ; không điều chỉnh nếu chưa hiểu hệ quả đối với toàn bộ clients.

### 9.1. Ví dụ class cấu hình riêng cho một client

~~~java
package com.example.integration.feignconfig;

// Đặt package này ngoài component scan toàn cục khi muốn cấu hình riêng.
import feign.Logger;
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class InventoryReadFeignConfig {

    @Bean
    public Retryer readRetryer() {
        return Retryer.NEVER_RETRY;
    }

    @Bean
    public Logger.Level readLogLevel() {
        return Logger.Level.BASIC;
    }
}
~~~

Một lớp này được đưa vào `@FeignClient(configuration = InventoryReadFeignConfig.class)`. Không cần `@Configuration` bắt buộc ở mọi trường hợp; mục tiêu là tránh tạo bean configuration phạm vi toàn ứng dụng do scan nhầm. Hãy xác minh sự tương tác với bean cùng kiểu ở parent context.

**Chính sách logging:** `Logger.Level.BASIC` của Feign có thể ghi method/URL/status/thời gian. Ngay cả URL có thể chứa query token hoặc dữ liệu nhạy cảm; không bật `HEADERS` hoặc `FULL` trên production một cách tùy tiện, và không coi BASIC mặc nhiên an toàn nếu URI có PII. Spring Cloud OpenFeign logger thường chỉ phát khi logger của interface được bật DEBUG.

### 9.2. Default headers có thể sai với multi-tenant

Spring Cloud OpenFeign có cấu hình default headers và default query parameters theo client. Điều đó phù hợp cho giá trị **ổn định của cả client** như API version hoặc tên ứng dụng, nhưng không phù hợp cho:

- Bearer token có vòng đời riêng.
- User/tenant ID thay đổi theo từng request.
- Idempotency key của một thao tác logic.
- Request/correlation ID mới ở mỗi call.

Các giá trị động cần truyền bằng `@RequestHeader` hoặc `RequestInterceptor` có scope và token provider rõ ràng.

## 10. Bảo vệ Authorization và header khi chọn URL đích

Ví dụ một Feign interface Billing:

~~~java
@FeignClient(
        name = "billing-provider",
        contextId = "billingClient",
        url = "${partners.billing.base-url}")
public interface BillingClient {

    @PostMapping(
            value = "/v1/invoices",
            consumes = "application/json")
    InvoiceDto createInvoice(
            @RequestBody CreateInvoice command,
            @RequestHeader("Authorization") String bearer,
            @RequestHeader("Idempotency-Key") String key);
}
~~~

Ở ví dụ, `InvoiceDto` và `CreateInvoice` là DTO do ứng dụng định nghĩa theo hợp đồng upstream. Tầng adapter phải đảm bảo `bearer` lấy từ token provider hợp lệ cho **Billing**, không được truyền một token của Catalog vào.

Một policy an toàn:

1. Mỗi client gắn với một origin/audience được phép.
2. URL production chỉ nhận từ cấu hình đã kiểm soát, không từ user input tùy ý.
3. Cơ chế redirect phải được giới hạn để token không đi sang host/scheme không tin cậy.
4. Không viết `RequestInterceptor` tự động thêm secret cho mọi Feign client toàn ứng dụng.
5. Không log raw Authorization/Cookie/API key, query token hoặc response body nhạy cảm.
6. Với mTLS, truststore, hostname verification và proxy phải cấu hình trên HTTP transport thật; không tắt TLS verification để “chữa” lỗi kết nối.

**Bảo mật quan trọng:** một `@FeignClient(name = "billing-provider")` vẫn có thể gọi **URL khác** nếu property URL bị cấu hình sai. Tên logic không phải rào chắn bảo mật và không kiểm tra hostname. Hãy validate scheme/host/port cho các URL theo môi trường, đồng thời áp egress policy ở mạng.

## 11. Cấu hình URL theo môi trường mà không đổi mã Java

Một cách tổ chức cho môi trường development, staging và production là đặt URL trong **Spring configuration properties**, không đóng đinh địa chỉ vào annotation.

Interface:

~~~java
@FeignClient(
        name = "catalog-provider",
        contextId = "catalogReadClient")
public interface CatalogReadClient {
    @GetMapping("/v1/items/{sku}")
    ItemDto find(@PathVariable("sku") String sku);
}
~~~

Cấu hình chung và production:

~~~yaml
# application.yml (giá trị có thể được override bởi profile/environment)
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            connectTimeout: 3000
            readTimeout: 8000
            loggerLevel: basic
~~~

~~~yaml
# application-prod.yml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            url: https://catalog.partner.example
~~~

Với staging, cùng key có thể trỏ tới `https://catalog-staging.partner.example`. Cách này giữ Java contract không đổi nhưng target thay theo môi trường.

**Không tự đoán profile đang active:** test xác minh Environment thực sự chọn URL cuối. Nếu không đặt URL trong annotation **và** config, client có thể chuyển qua nhánh service ID + LoadBalancer. Với một đối tác internet không có discovery, đây thường là lỗi cấu hình nghiêm trọng, không phải fallback có ích.

### 11.1. Placeholder và vòng đời resolve

Có thể dùng placeholder trực tiếp trong annotation:

~~~java
@FeignClient(
        name = "catalog-provider",
        url = "${partners.catalog.base-url}")
public interface CatalogClient {
    // ...
}
~~~

Từ Spring Cloud OpenFeign **4.x**, giá trị attribute của `@FeignClient` thường được resolve **eagerly** lúc tạo bean để hỗ trợ AOT. Nếu placeholder bị thiếu hoặc URL không hợp lệ, ứng dụng có thể lỗi sớm khi startup — điều này tốt hơn phát hiện lúc nhận request production.

Property `spring.cloud.openfeign.lazy-attributes-resolution=true` có thể thay đổi chế độ resolve khi có nhu cầu đặc biệt, ví dụ Spring Cloud Contract test. Không bật lazy chỉ để che lỗi cấu hình. Với ứng dụng AOT/native image, cần kiểm tra những ràng buộc của eager/lazy/refresh theo phiên bản.

### 11.2. Thay URL runtime có tự động không?

Không giả định một property source được cập nhật thì tất cả Feign clients tự đổi URL ngay lập tức.

Spring Cloud OpenFeign có cơ chế refresh URL **từ configuration properties** khi cấu hình `spring.cloud.openfeign.client.refresh-enabled=true` và tích hợp refresh phù hợp, nhưng tính năng này **mặc định tắt**. Refresh có ràng buộc với AOT/native; không đánh đồng với việc sửa URL trong annotation.

Nếu cần thay target theo từng request, đó là một yêu cầu thiết kế khác, có rủi ro SSRF, credential leakage và sai kết nối. Không dùng `contextId` như một tham số chọn host runtime.

## 12. Dùng name với service discovery và Spring Cloud LoadBalancer

### 12.1. Trường hợp name là service ID

~~~java
@FeignClient(name = "shipping-service")
public interface ShippingClient {
    @GetMapping("/v1/shipments/{id}")
    ShipmentDto find(@PathVariable("id") String id);
}
~~~

Tại runtime, tên `shipping-service` là khóa để LoadBalancer lấy một instance, ví dụ:

~~~text
shipping-service
  ├── http://shipping-a.internal:8080
  ├── http://shipping-b.internal:8080
  └── http://shipping-c.internal:8080
~~~

Khi có load balancing và nguồn instances, request có thể được phân phối theo policy được cấu hình. Nếu thiếu LoadBalancer hoặc danh sách instances trống, lời gọi có thể thất bại; **không có guarantee** hostname `shipping-service` tự resolve theo DNS ở mọi môi trường.

### 12.2. So sánh trực tiếp và service ID

| Tiêu chí | URL trực tiếp | name/service ID + LoadBalancer |
| --- | --- | --- |
| Nơi chọn host | Annotation/property URL | Danh sách instances và chính sách LB |
| Dễ dùng với đối tác internet | Có, khi endpoint cố định | Thường không cần discovery |
| Phù hợp nhiều replica nội bộ | Có thể đi qua gateway của đối tác | Có, nếu discovery/source instances quản lý replica |
| Load balancing ở Feign client | Không theo `name` | Có khi integration được thiết lập |
| Thay đổi hostname | Sửa cấu hình URL/deploy hoặc refresh có điều kiện | Discovery/LB có thể cập nhật instances |
| Failure mode chính | URL sai, DNS/TLS/proxy, host không cho phép | Không có instance, discovery lỗi, LB chọn route không tốt |
| Security | Host allowlist và TLS theo target | Trust boundary và TLS cho từng service instance |

Sự khác biệt này có ảnh hưởng trực tiếp đến timeout và retry: một `GET` có thể chọn host mới ở attempt sau, nhưng một `POST` không idempotent không được phép tự nhân đôi giao dịch chỉ vì LB có nhiều replica.

## 13. Transport, timeout, retry và connection pooling

Feign là lớp declarative. Timeout, TLS, proxy, connection pool và HTTP version phụ thuộc **Feign Client implementation** bên dưới.

Trong các phiên bản Spring Cloud OpenFeign 4.x/5.x được tài liệu hóa:

- Nếu `Spring Cloud LoadBalancer` hiện diện, Feign có thể dùng `FeignBlockingLoadBalancerClient` để chọn instance.
- Apache **HttpClient 5** có thể được dùng làm transport khi dependency phù hợp nằm trên classpath và tính năng không bị tắt.
- Apache HttpClient **4** không còn được Spring Cloud OpenFeign 4 hỗ trợ trong cơ chế tích hợp tương ứng.
- Có các property cho timeout và pool; tên và giá trị mặc định phải kiểm tra theo đúng release train.

### 13.1. Timeout trong YAML

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogReadClient:
            connectTimeout: 3000
            readTimeout: 8000
            loggerLevel: basic
~~~

Diễn giải:

| Property | Mục đích | Không phải |
| --- | --- | --- |
| `connectTimeout` | Giới hạn thời gian tạo connection theo transport | Deadline của toàn bộ request + retry |
| `readTimeout` | Giới hạn khi chờ dữ liệu phản hồi theo transport | Giới hạn toàn bộ quy trình nghiệp vụ |
| `loggerLevel` | Điều khiển chi tiết logging của Feign khi bật logger phù hợp | Cơ chế thay thế tracing/metrics |
| Các property pool HC5 | Giới hạn kết nối total/per-route, TTL... theo backend | Tự bảo đảm không còn socket stale |

Đặt timeout theo **SLO của upstream và deadline caller**. Nếu request lỗi sau khi đã gửi `POST`, server có thể đã nhận dữ liệu và commit; timeout không có nghĩa server chắc chắn chưa xử lý.

### 13.2. Spring Cloud OpenFeign mặc định không retry như Feign core

Trong Spring Cloud OpenFeign, một `Retryer.NEVER_RETRY` được cung cấp mặc định. Điều này **khác Feign core** vốn có hành vi retry một số lỗi I/O. Do đó, không suy luận chỉ từ tên thư viện “Feign tự retry mọi network failure”.

Nếu muốn retry, phải có chính sách rõ:

1. Phân loại HTTP status và lỗi mạng.
2. Quy định số lần tối đa, backoff, jitter và deadline tổng.
3. Kiểm tra request body có thể phát lại an toàn.
4. Với thao tác có side effect, dùng idempotency key hoặc đối soát.
5. Nhận diện retry bên trong transport/load balancer có thể làm số attempt thực cao hơn số lần gọi method.
6. Không retry tự động `401/403/404/422` trừ khi hợp đồng có quy tắc đặc biệt.

### 13.3. Response body và tài nguyên

Với Feign method trả `ItemDto` hay `ResponseEntity<ItemDto>`, decoder thường tiêu thụ response body theo cơ chế thư viện. Nếu code dùng low-level `feign.Response`, raw stream hoặc decoder tùy biến, nó phải quản lý đóng body và giới hạn dữ liệu. Không đọc vô hạn một error body HTML chỉ để tạo log.

Một HTTP client dùng chung nên có connection pool hợp lý và được đóng cùng lifecycle của ứng dụng. Đừng tạo Feign builder/transport/client mới cho mỗi request để sửa lỗi mạng tạm thời.

## 14. Xử lý lỗi: status HTTP, transport và nghiệp vụ

Một method Feign có thể:

- Trả DTO sau khi nhận status 2xx và decode thành công.
- Trả `ResponseEntity<T>` khi cần status, headers và body thành công.
- Ném `FeignException` hoặc exception được `ErrorDecoder` ánh xạ nếu upstream trả status lỗi theo policy.
- Ném exception transport/retryable khi DNS, TCP, TLS, timeout hoặc socket lỗi.
- Trả DTO HTTP thành công nhưng nội dung nghiệp vụ là `REJECTED`, `PENDING` hoặc thiếu trường bắt buộc.

### 14.1. Bảng phân loại

| Tình huống | Nhóm | Ví dụ ứng xử |
| --- | --- | --- |
| HTTP 404 không tồn tại | HTTP_STATUS | Ánh xạ thành not found nếu domain cho phép |
| HTTP 429 có Retry-After | HTTP_STATUS / RATE_LIMIT | Retry có giới hạn nếu thao tác an toàn và còn deadline |
| HTTP 503 | HTTP_STATUS | Quan sát upstream, circuit breaker/retry theo policy |
| DNS lỗi hoặc connection refused | TRANSPORT | Không gán HTTP 500 giả; ghi cause được kiểm soát |
| TLS certificate không hợp lệ | TLS | Sửa truststore/host config, không tắt verification |
| HTTP 200 nhưng JSON sai schema | DECODE / CONTRACT | Không coi là thành công nghiệp vụ |
| HTTP 202 kèm operation ID | PENDING | Theo dõi operation, không tự gán completed |
| Timeout sau POST tạo thanh toán | UNKNOWN REMOTE OUTCOME | Đối soát hoặc idempotency trước khi retry |

### 14.2. Giữ metadata có giới hạn

Ví dụ một adapter ứng dụng bọc ngoại lệ Feign:

~~~java
import feign.FeignException;

public final class CatalogGateway {
    private final CatalogReadClient client;

    public CatalogGateway(CatalogReadClient client) {
        this.client = client;
    }

    public ItemDto find(String sku) {
        try {
            return client.find(sku);
        } catch (FeignException.NotFound e) {
            throw new ItemNotFoundException();
        } catch (FeignException e) {
            int status = e.status(); // Có thể không có HTTP status cho transport.
            throw new UpstreamCatalogException(status, e);
        }
    }
}
~~~

`ItemNotFoundException` và `UpstreamCatalogException` là exception domain **do ứng dụng định nghĩa**, có message an toàn và giữ cause nội bộ. Đừng in `e.contentUTF8()`, raw URL hoặc toàn bộ headers mặc định vào log vì có thể chứa token và dữ liệu cá nhân. Với lỗi không có HTTP response, status có thể là giá trị sentinel theo Feign/version; không đưa nó thành HTTP 500 giả.

### 14.3. ErrorDecoder theo một upstream

Một `ErrorDecoder` có thể chuyển status 422 thành exception nghiệp vụ, nhưng cần kiểm soát body lỗi:

~~~java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class CatalogErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder defaultDecoder =
            new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 422) {
            return new CatalogRejectedException(
                    "Catalog rejected request");
        }
        return defaultDecoder.decode(methodKey, response);
    }
}
~~~

`CatalogRejectedException` là custom exception. Ví dụ chỉ dùng status, không nạp body. Nếu cần mã lỗi JSON trong body, phải parse với ngân sách byte/schema, làm rõ ai đóng stream và không giữ raw message từ server như dữ liệu an toàn.

Đặt decoder vào cấu hình riêng của Catalog; không áp chung mọi `422` ở Billing hoặc Shipping nếu hợp đồng nghiệp vụ khác.

## 15. Bảo mật URL đích và tránh cấu hình sai môi trường

### 15.1. URL phải là cấu hình đáng tin cậy

Ví dụ:

~~~yaml
partners:
  billing:
    base-url: https://billing.partner.example
~~~

Các biện pháp cần có:

- Production nên dùng HTTPS, xác minh chứng chỉ và hostname.
- Validate scheme/host/port, không cho user input tùy ý tạo URL absolute ngoài allowlist.
- Kiểm soát proxy, redirect, DNS và egress policy để giảm SSRF/DNS rebinding.
- Tách credential/token audience theo client; không gửi token Billing tới Catalog.
- Không lưu secret trực tiếp trong YAML đã commit vào repository.
- Khi kiểm thử, dùng mock server ở localhost và credential giả.
- Khi chuyển profile staging/prod, assert URL target cuối thay vì chỉ nhìn annotation `name`.

### 15.2. name và contextId không phải hàng rào bảo mật

`name = "billing-provider"` chỉ là tên logic; nó không ngăn một URL bị cấu hình sang `http://untrusted.example`. `contextId = "billingClient"` cũng không kiểm tra host. Nếu credential được gắn bởi RequestInterceptor cho client đó, URL đích sai vẫn có thể nhận credential.

Do đó, chọn URL đúng phải đi kèm **validation và network policy**, không chỉ dùng naming convention.

## 16. Quan sát và chẩn đoán client thực sự gọi đâu

Khi “Feign gọi nhầm service”, cần kiểm tra cả **cấu hình** và **network exchange**.

### 16.1. Thông tin quan sát có ích

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| `dependency` | `catalog-provider` | Tên dependency ổn định |
| `clientContextId` | `catalogReadClient` | Xác định bộ cấu hình Feign |
| `operation` | `findItem` | Tên nghiệp vụ hoặc interface method |
| `routeTemplate` | `/v1/items/{sku}` | Tránh raw path chứa identifier |
| `targetMode` | `DIRECT_URL` hoặc `LOAD_BALANCED` | Phân biệt cách chọn endpoint |
| `targetHost` | Host được phép đã kiểm tra | Không log userinfo/secret/query |
| `httpStatus` | `200`, `404`, `429` | Chỉ có khi response HTTP thật sự tới |
| `failureKind` | `HTTP_STATUS`, `CONNECT`, `TLS`, `TIMEOUT` | Phân loại đúng tầng |
| `attempt` | 1, 2... | Tách retry ở ứng dụng và network |
| `elapsedMillis` | Thời gian monotonic | Đo SLO và timeout |

Không dùng request ID, raw URL, token hoặc user/customer ID làm metric label có cardinality lớn. Với Spring Cloud OpenFeign, Micrometer observation có thể được bật khi dependency và `ObservationRegistry` sẵn có; nhưng vẫn cần kiểm tra cấu hình và nhãn thực tế trước khi kết luận hệ thống đã đo đủ các bước DNS/connect/TLS.

### 16.2. Feign logging không phải chỗ ghi mọi body

Feign có các mức log `NONE`, `BASIC`, `HEADERS`, `FULL`. `HEADERS` và `FULL` có nguy cơ ghi `Authorization`, cookie, file và PII. Ngay cả `BASIC` có thể in raw URL/query nếu endpoint chứa dữ liệu nhạy cảm.

Trong production, ưu tiên structured application logs theo allowlist thay vì bật FULL để truy lỗi. Với sự cố cụ thể, có thể dùng logging có kiểm soát, giới hạn thời gian và dữ liệu test đã ẩn danh.

## 17. Kiểm thử @EnableFeignClients và URL routing

Chỉ dùng mock Java interface (ví dụ Mockito) không chứng minh `@FeignClient` được quét, URL property hoạt động, hay request thật đi đúng host. Cần thêm test qua Spring context và một HTTP test server có thể ghi nhận đường đi.

### 17.1. Các lớp kiểm thử

| Lớp | Điều kiểm tra | Công cụ có thể dùng |
| --- | --- | --- |
| Unit | Adapter xử lý DTO/exceptions theo domain | JUnit 5, Mockito |
| Spring context | `@EnableFeignClients` đăng ký đúng Feign bean | `@SpringBootTest` hoặc context test |
| HTTP integration | URI, method, query, headers, body và target URL | MockWebServer, WireMock, HTTP test server |
| Load balancing | `name` chọn đúng instance khi không có URL | Static instances/Test LoadBalancer supplier |
| Security | Không rò Authorization qua sai host/redirect | Hai fake servers và interceptor test |
| Reliability | Timeout, response chậm, lỗi kết nối, retry | HTTP server kiểm soát socket/trễ/response |
| Configuration | Profile, contextId, property precedence | Test cases khởi động với các cấu hình khác nhau |

### 17.2. Minh họa test URL bằng server giả

Một test có thể khởi chạy một HTTP server trên cổng ngẫu nhiên và dùng `@DynamicPropertySource` để đưa URL vào:

~~~java
// Ví dụ cấu trúc test, cần fixture MockWebServer phù hợp
// với phiên bản dependency của project.
@SpringBootTest
class CatalogClientIntegrationTest {

    static final MockWebServer upstream = startTestServer();

    @DynamicPropertySource
    static void feignUrl(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.cloud.openfeign.client.config.catalogReadClient.url",
                () -> upstream.url("/").toString());
    }

    @Autowired
    CatalogReadClient catalogClient;

    @Test
    void callsConfiguredTarget() throws Exception {
        upstream.enqueue(
                new MockResponse()
                        .setResponseCode(200)
                        .addHeader("Content-Type", "application/json")
                        .setBody("{\"sku\":\"SKU-17\",\"name\":\"Demo\"}"));

        ItemDto item = catalogClient.find("SKU-17");

        assertEquals("SKU-17", item.sku());
        RecordedRequest sent = upstream.takeRequest();
        assertEquals("/v1/items/SKU-17", sent.getPath());
    }
}
~~~

Đây là **sơ đồ test mang tính minh họa**: cần import JUnit/Spring/MockWebServer, dựng `startTestServer()` với shutdown ở cuối suite, và dùng interface từ ví dụ có `contextId = "catalogReadClient"` **không có URL tại annotation**. Tên package MockWebServer khác nhau giữa các release, nên phải chọn dependency/import đúng phiên bản.

Nếu interface vẫn có `url = "${partners.catalog.base-url}"`, property `spring.cloud.openfeign.client.config.catalogReadClient.url` của test **không thắng annotation**; test sẽ gọi sang đích trong annotation. Đây là phép kiểm thử giá trị để phát hiện nhầm ưu tiên URL.

### 17.3. Ma trận test nên có

| Tình huống | Kết quả cần assert |
| --- | --- |
| Không bật `@EnableFeignClients` | Feign proxy không tự được đăng ký bằng scan của annotation đó |
| Bật scan đúng package | Inject interface thành công, proxy gọi server giả |
| Sai package trong `basePackages` | Fail context hoặc thiếu bean rõ ràng |
| Explicit `clients = ...` | Chỉ các interface được liệt kê được đăng ký theo phạm vi đó |
| URL chỉ annotation | Request đi đến URL annotation |
| URL chỉ config property | Request đi đến URL của đúng client ID |
| URL cả annotation và property | URL annotation có ưu tiên |
| Không có cả hai URL | Resolver theo service ID khi có LoadBalancer + instances |
| Không có instance cho service ID | Request thất bại có kiểm soát, không đi host ngẫu nhiên |
| Hai interface cùng name khác contextId | Cả hai bean tồn tại, config/timeouts/headers riêng |
| Hai clients trỏ cùng upstream | Không bị đè cấu hình của nhau |
| URL chứa path prefix và `@FeignClient(path)` | Không tạo đường dẫn lặp/thiếu slash |
| SKU chứa `/` hoặc dấu `%` | Đúng encoded path theo contract của upstream |
| Token cho Billing | Không xuất hiện trên request tới Catalog |
| Slow response quá read timeout | Exception được phân loại, không giả HTTP 500 |
| HTTP 404/422/429/503 | ErrorDecoder/status mapping phù hợp |
| POST có response bị mất | Không retry mù, giữ idempotency key qua attempt phù hợp |
| Profile prod/staging | Host/URL thực tế đúng với môi trường |
| Feign logging | Không lộ secret/PII trong log |

**Khi kiểm thử retry**, đếm request thực mà server nhận; một lời gọi Java tới proxy không đảm bảo đúng một network exchange nếu có HTTP transport, LoadBalancer hoặc retry strategy ở nhiều tầng.

## 18. Các lỗi cấu hình phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| `No qualifying bean of type CatalogClient` | Quên `@EnableFeignClients` hoặc scan sai package | Kiểm tra `clients/basePackages`, vị trí interface |
| Hai clients cùng service ID xung đột | Thiếu `contextId` riêng khi cấu hình khác nhau | Đặt contextId duy nhất và tách configs |
| Đã sửa URL YAML nhưng vẫn gọi host cũ | `url` đã được đặt trong annotation | Xem bảng ưu tiên URL; chọn một nguồn chân lý |
| Property URL không tác dụng với hai clients | Dùng key name chung thay vì contextId riêng | So client ID và property key của từng context |
| Client không tìm thấy instance | Không có URL và thiếu LB/discovery | Kiểm tra starter loadbalancer và nguồn instances |
| Đổi `name` mà tưởng đổi hostname cố định | URL direct vẫn được dùng | Phân biệt name và url |
| Path bị lặp `/v1/v1` | Prefix trong URL, path và mapping cộng dồn | Test request target cuối |
| URL chứa raw identifier/query sai encode | Nối chuỗi hoặc cấu hình slash khác dự kiến | Test URI với reserved characters |
| Billing gửi token Catalog | Interceptor bị scan global hoặc bean thừa hưởng | Tách client config, test headers theo host |
| Timeout còn vượt deadline nghiệp vụ | Connect/read timeout không phải total deadline | Thêm budget ở orchestration và kiểm tra retry |
| Feign logging không hiển thị | Logger interface chưa bật DEBUG hoặc level NONE | Kiểm tra logger/Feign log level |
| HTTP 404 không như mong đợi | Decoder/dismiss404 hoặc ErrorDecoder custom | Xem status policy tại đúng client |
| 503 nhưng ứng dụng trả “thành công” | Fallback nuốt lỗi hoặc response mapping sai | Test outcome domain và cảnh báo |
| Cấu hình sửa ở runtime không phản ánh | Chưa bật/cấu hình refresh, attrs eager | Kiểm tra profile, refresh policy và lifecycle |

### 18.1. Quy trình debug 7 bước

1. Xác định **Java interface** và method được gọi.
2. Đọc `@FeignClient(name, contextId, url, path)` của chính interface đó.
3. Kiểm tra `@EnableFeignClients` có quét đúng interface không.
4. Kiểm tra các properties theo **client ID** thực tế và active profile.
5. Áp bảng ưu tiên để biết đi **DIRECT_URL** hay **LOAD_BALANCED**.
6. Xác minh host/path/headers thực qua HTTP test server hoặc instrumentation an toàn.
7. Phân loại timeout, TLS, HTTP status và lỗi contract riêng, trước khi đổi cấu hình retry.

Đừng chữa mọi lỗi bằng cách thêm `url="http://localhost:..."` vào annotation: điều đó có thể che việc thiếu discovery và khiến production gửi nhầm host.

## 19. Bài tập áp dụng: Catalog, Billing và Inventory

Một ứng dụng tích hợp cần kết nối:

- **Catalog**: API internet có staging/production URL khác nhau; GET item theo SKU.
- **Billing**: API HTTPS với token audience riêng; POST tạo invoice có idempotency key.
- **Inventory**: service nội bộ có nhiều replicas; read/write qua hai interface cùng service ID nhưng timeout và decoder khác nhau.

Nhiệm vụ triển khai:

1. Bật `@EnableFeignClients` chỉ quét các interface cần thiết, kể cả khi nằm ở module khác package ứng dụng.
2. Dùng `@FeignClient(name="catalog-provider", contextId="catalogReadClient")` và cấu hình URL bằng YAML theo profile.
3. Dùng `@FeignClient(name="billing-provider", url="${partners.billing.base-url}")` với host HTTPS được allowlist.
4. Định nghĩa `InventoryReadClient` và `InventoryWriteClient` có **cùng `name="inventory-service"` nhưng khác `contextId`**. Không khai báo URL để dùng LoadBalancer với source instances đã cấu hình.
5. Kiểm tra `@PathVariable`, `@RequestParam`, `@RequestHeader`, response mapping và header idempotency.
6. Đặt connect/read timeouts theo SLO riêng từng upstream, có budget tổng khi retry.
7. Cấu hình interceptor token cho Billing mà Catalog và Inventory không nhận được.
8. Test cả bốn trường hợp ưu tiên URL, test proxy bean registration và load-balanced instance selection.
9. Mô phỏng 503, 429, DNS failure, TLS error, slow response và mất response sau POST.
10. Thu thập metrics theo dependency/contextId/method/routeTemplate/status/failureKind, không log Authorization/body nhạy cảm.

**Tiêu chí hoàn thành:** không nhầm service ID với URL, mỗi interface có bean/context phù hợp, URL thực đúng môi trường, không trộn token giữa upstream và retry không tạo side effect trùng.

## 20. Checklist trước khi đưa vào production

1. Spring Boot và Spring Cloud OpenFeign có nằm trong release train tương thích không?
2. `spring-cloud-starter-openfeign` đã được thêm và BOM quản lý phiên bản đúng chưa?
3. `@EnableFeignClients` có quét chính xác các interface, đặc biệt ở multi-module không?
4. Mỗi `@FeignClient` có `name` rõ và ổn định không?
5. Nếu nhiều clients cùng name, có `contextId` riêng để tránh xung đột không?
6. Đã thống nhất nguồn URL giữa annotation, properties và service discovery chưa?
7. Nếu dùng direct URL, có chủ ý bỏ load balancing tại Feign client không?
8. Nếu dùng name-based LB, có starter và nguồn service instances đang hoạt động không?
9. URL/path/query có được kiểm thử với dấu slash, Unicode, ký tự reserved không?
10. Các cấu hình auth, encoder, decoder, timeout có bị scan/thừa hưởng toàn cục ngoài ý muốn không?
11. TLS/proxy/connection pool có được cấu hình và quản lý ở transport thật không?
12. Có retry policy với số attempt, backoff, deadline và idempotency rõ không?
13. HTTP 404/429/503, transport/TLS và lỗi hợp đồng có được phân loại khác nhau không?
14. Feign logging/observability có loại bỏ credential và dữ liệu nhạy cảm không?
15. Với staging/prod, test có chứng minh **đích thực tế** đúng thay vì chỉ assert cấu hình không?
16. Có biết rằng Spring Cloud OpenFeign là lựa chọn client **đồng bộ** và không phải WebClient reactive không?

## 21. Tài liệu tham khảo và bối cảnh phát triển

- [Spring Cloud OpenFeign — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): `@EnableFeignClients`, `@FeignClient`, named contexts, client properties, URL resolution, LoadBalancer và logging.
- [Spring Cloud OpenFeign 4.x — Reference](https://docs.spring.io/spring-cloud-openfeign/reference/4.3/spring-cloud-openfeign.html): kiểm tra hành vi theo dòng 4.x khi ứng dụng chạy Boot 3 và Spring Cloud tương ứng.
- [Spring Cloud Commons — Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html): cách chọn instances theo service ID.
- [Spring Framework — HTTP Interface Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface): lựa chọn khác khi cần declarative HTTP interface với RestClient/WebClient.
- [OpenFeign — Project](https://github.com/OpenFeign/feign): library Feign core và các transport/integration modules.

**Ghi chú định hướng:** tài liệu Spring mô tả Spring Cloud OpenFeign là dự án **feature-complete** và gợi ý HTTP Service Clients cho các dự án mới cần cả blocking/reactive. Bài này vẫn cần thiết để hiểu, vận hành và cấu hình đúng các hệ thống đang sử dụng Spring Cloud OpenFeign. Đừng giả định Spring Cloud OpenFeign hỗ trợ Reactor `Mono/Flux` chỉ vì những API khác của Spring hỗ trợ.

## 22. Ghi nhớ

1. **`@EnableFeignClients` đăng ký proxy:** phải quét được package/interface, đặc biệt trong multi-module.
2. **`@FeignClient` khai báo named client:** method mapping mô tả request, còn HTTP transport/adapter thực hiện network.
3. **`name` là tên logic/service ID khi dùng LoadBalancer**, không nhất thiết là hostname.
4. **`contextId` phân biệt các bộ cấu hình/bean của Feign clients**, nhất là hai interface cùng `name`. Nó không phải URL đích.
5. **`url` xác định target trực tiếp và bỏ load balancing theo name.** Annotation URL có ưu tiên nếu YAML cũng đặt URL.
6. **Không có URL tại annotation/properties** thì dùng name-based service resolution, đòi hỏi LoadBalancer và nguồn instances phù hợp.
7. **Properties theo client ID** cần khớp với `contextId` khi bạn chủ động tách client; cấu hình sai key có thể không có tác dụng.
8. **Mỗi upstream cần một policy rõ** cho authentication, header, timeout, retry, encoder/decoder, error mapping và pool.
9. **Timeout và lỗi mạng không chứng minh server chưa xử lý POST**; dùng idempotency hoặc tra cứu trạng thái để tránh giao dịch trùng.
10. **Kiểm thử đích thật và quan sát an toàn** giúp phát hiện lỗi URL, scan, context, proxy/LB và token leakage trước production.

Phân biệt chính xác `@EnableFeignClients`, `@FeignClient`, `name`, `contextId` và `url` giúp ứng dụng tích hợp định tuyến yêu cầu HTTP đúng dịch vụ, cô lập cấu hình giữa các đối tác và duy trì khả năng chẩn đoán, phục hồi, bảo mật trong những điều kiện mạng bất thường.

