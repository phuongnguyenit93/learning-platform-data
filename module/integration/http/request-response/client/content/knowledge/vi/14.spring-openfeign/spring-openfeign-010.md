# LoadBalancer, service discovery và lựa chọn endpoint

## 1. Mục tiêu và bối cảnh

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy không chỉ xây dựng URI, header, HTTP method và đọc phản hồi. Nó còn phải quyết định **gửi request đến địa chỉ nào**, áp dụng xác thực, timeout, retry có điều kiện, quản lý kết nối, quan sát và kiểm thử tình huống mạng bất thường.

Bài thuộc chương **Spring Cloud OpenFeign**, tập trung vào ba tầng dễ bị nhầm lẫn:

1. **OpenFeign** mô tả API HTTP qua một Java interface và thực hiện lời gọi khi ứng dụng gọi method.
2. **Service discovery** cung cấp danh sách instance đang được đăng ký cho một tên dịch vụ logic.
3. **Spring Cloud LoadBalancer** chọn một instance từ danh sách đó để biến tên dịch vụ thành một endpoint vật lý cho request.

Ví dụ một ứng dụng đặt hàng gọi dịch vụ `inventory-service` có ba instance đang hoạt động ở các host/port khác nhau. Code Java không nên hard-code địa chỉ của từng instance. Thay vào đó, Feign client có thể gọi theo tên logic `inventory-service`; tầng khám phá và cân bằng tải đảm nhận việc định tuyến.

Sau bài học, bạn có thể:

- Phân biệt **tên dịch vụ** (`serviceId`), **instance**, **base URL** và **endpoint path**.
- Cấu hình `@FeignClient(name = "...")` kết hợp Spring Cloud LoadBalancer và discovery.
- Nhận biết khi `url` cố định **bỏ qua lựa chọn instance ở Spring Cloud LoadBalancer**.
- Giải thích đường đi của một request, cache discovery, thuật toán lựa chọn và giới hạn của failover.
- Cấu hình timeout, connection pooling, retry, bảo mật và observability ở ranh giới Feign/LoadBalancer.
- Kiểm thử định tuyến tới nhiều instance, không có instance, instance lỗi, thay đổi membership và request có tác dụng phụ.

**Phiên bản tham chiếu:** Java 17+, Spring Boot 3.x và dòng Spring Cloud OpenFeign/LoadBalancer **tương thích với phiên bản Boot của dự án**. Tên property/lớp và cách tích hợp client nền có thể thay đổi giữa các release train; dùng Spring Cloud BOM tương ứng và kiểm tra Javadoc/tài liệu của bản đã khóa. Mã dưới đây minh họa nguyên tắc, chưa thay thế kiểm thử tích hợp của dự án.

## 2. Phân biệt OpenFeign, discovery và LoadBalancer

```mermaid
flowchart LR
    A[OrderService] --> B[InventoryFeignClient]
    B --> C[Feign HTTP request]
    C --> D[Spring Cloud LoadBalancer]
    D --> E[ServiceInstanceListSupplier]
    E --> F[DiscoveryClient / Registry]
    F --> G[Instance A]
    F --> H[Instance B]
    F --> I[Instance C]
    D --> J[Chọn một instance]
    J --> K[HTTP transport]
    K --> L[Host:port của instance]
```

**Feign không phải service registry.** OpenFeign tạo request, encode tham số/body, gửi qua HTTP client được cấu hình, decode phản hồi và ánh xạ lỗi. Nó không tự biết tất cả instance `inventory-service` đang chạy ở đâu.

**Service discovery không tự gửi HTTP request.** Nó trả danh sách metadata của các `ServiceInstance`, ví dụ service ID, host, port, scheme/secure, URI và đôi khi zone/metadata. Nguồn discovery có thể là Eureka, Consul, Kubernetes hoặc `SimpleDiscoveryClient` dùng cho dev/test.

**LoadBalancer không phải HTTP proxy trung tâm.** Spring Cloud LoadBalancer là cơ chế lựa chọn instance **ở phía client**. Thông thường ứng dụng nhận danh sách instance, chọn một instance rồi dùng HTTP transport để kết nối trực tiếp đến địa chỉ được chọn. Vẫn có thể tồn tại load balancer mạng/ingress ở bên ngoài; đó là một lớp khác.

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Service ID logic | `inventory-service` | Khóa tra cứu danh sách instance; không nhất thiết là hostname DNS thật. |
| Service instance | `10.4.2.15:8080` | Một đích cụ thể tại thời điểm discovery. |
| Endpoint path | `/api/v1/stock/SKU-42` | Tài nguyên/phương thức trên instance đã chọn. |
| Logical URL | `http://inventory-service/api/v1/stock/SKU-42` | Mô hình dùng service ID trước bước resolve, không phải đảm bảo có DNS tương ứng. |
| Physical URL | `http://10.4.2.15:8080/api/v1/stock/SKU-42` | Địa chỉ HTTP thực tế sau khi chọn instance. |
| HTTP transport | JDK, Apache HttpClient 5, OkHttp nếu được tích hợp | Thực hiện DNS/TCP/TLS, gửi request, quản lý socket/pool. |

**Câu hỏi thiết kế quan trọng:** “Feign gọi tên nào?” khác với “OpenFeign sẽ kết nối tới host/port nào?”. Câu thứ hai chỉ trả lời được sau khi xét **`url`, discovery, LoadBalancer, request factory/client nền và cấu hình môi trường**.

## 3. Tạo một Feign client gọi theo tên dịch vụ

### 3.1. Dependency cần thiết

Với ứng dụng Spring Boot dùng Spring Cloud BOM tương thích, các starter thường gặp:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-openfeign</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
</dependencies>
```

Nếu dự án dùng registry ngoài, thêm **discovery client starter** của nền tảng tương ứng, ví dụ Eureka hoặc Consul. Với Kubernetes, mô hình khám phá có thể dựa trên Kubernetes DiscoveryClient hoặc DNS/Service theo kiến trúc; **không mặc định phải dùng Eureka**.

Đoạn Maven trên giả định Spring Cloud BOM đã khai báo phiên bản. Nếu không quản lý dependency qua BOM/phiên bản cụ thể, Maven không có đủ thông tin để resolve. Không trộn các dòng Spring Boot/Spring Cloud không tương thích chỉ vì hai starter được import thành công.

**Vì sao thêm LoadBalancer?** Spring Cloud OpenFeign có thể tích hợp Spring Cloud LoadBalancer khi thư viện phù hợp có mặt. Một Feign client chỉ khai báo `name` nhưng thiếu cơ chế tìm instance/LoadBalancer có thể không hoạt động như kỳ vọng. Đừng coi `name` mặc nhiên là một URL tự động phân giải trong mọi môi trường.

### 3.2. Bật Feign và khai báo interface

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(basePackages = "com.example.integration.inventory")
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

Trong package được scan, định nghĩa Feign client:

```java
package com.example.integration.inventory;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(name = "inventory-service", path = "/api/v1")
public interface InventoryFeignClient {

    @GetMapping("/stock/{sku}")
    StockDto getStock(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Correlation-ID") String correlationId
    );

    record StockDto(String sku, long available) {}
}
```

Gọi qua service:

```java
import org.springframework.stereotype.Service;

@Service
public class OrderInventoryService {
    private final InventoryFeignClient inventory;

    public OrderInventoryService(InventoryFeignClient inventory) {
        this.inventory = inventory;
    }

    public boolean hasStock(String sku, String correlationId) {
        var result = inventory.getStock(sku, correlationId);
        return result != null && result.available() > 0;
    }
}
```

Một lần gọi `inventory.getStock(...)` thực hiện HTTP **đồng bộ** theo mô hình OpenFeign thông thường; thread gọi có thể bị chặn cho đến khi transport hoàn tất, timeout hoặc lỗi. `path = "/api/v1"` là đường dẫn chung; `@GetMapping("/stock/{sku}")` là endpoint riêng. Tên `inventory-service` dùng để tìm instance khi không có URL cố định.

### 3.3. Feign interface không tự định nghĩa DNS hay thuật toán chọn instance

Một lần gọi API trên có thể đi theo chuỗi:

```mermaid
sequenceDiagram
    participant A as OrderService
    participant F as InventoryFeignClient
    participant L as Spring Cloud LoadBalancer
    participant D as DiscoveryClient
    participant H as HTTP transport
    participant S as inventory instance
    A->>F: getStock("SKU-42")
    F->>L: Chọn instance cho inventory-service
    L->>D: Lấy danh sách instance khả dụng
    D-->>L: A, B, C (có thể qua cache)
    L-->>F: Chọn B: 10.4.2.16:8080
    F->>H: GET /api/v1/stock/SKU-42
    H->>S: HTTP request đến B
    S-->>H: HTTP response
    H-->>F: Status, headers, body
    F-->>A: StockDto hoặc exception
```

Thực tế Spring Cloud có thể dùng `ServiceInstanceListSupplier` để cung cấp instance cho LoadBalancer, có thể qua cache hoặc lớp lọc. Vì vậy không nên hiểu sơ đồ là **mỗi request luôn truy vấn registry trực tiếp**. Dữ liệu discovery có thể được đồng bộ/đệm trước, và một instance vừa dừng vẫn có thể xuất hiện ngắn hạn.

## 4. Dùng SimpleDiscoveryClient để minh họa hai instance

Ở môi trường local hoặc integration test, không nhất thiết dựng hạ tầng Eureka/Consul. Spring Cloud có cơ chế đơn giản đọc danh sách instance từ configuration.

Ví dụ `application.yml`:

```yaml
spring:
  cloud:
    discovery:
      client:
        simple:
          instances:
            inventory-service:
              - uri: http://127.0.0.1:18081
              - uri: http://127.0.0.1:18082
```

Ứng dụng giả định có hai HTTP server local:

- Server A tại `http://127.0.0.1:18081`.
- Server B tại `http://127.0.0.1:18082`.
- Cả hai có endpoint `GET /api/v1/stock/{sku}`.

Nếu `@FeignClient(name = "inventory-service")` được cấu hình dùng LoadBalancer, mỗi request có thể được gửi tới một trong hai instance. **Không ghi cứng giả định request thứ nhất luôn tới A, thứ hai luôn tới B** trong mọi hệ thống: kết quả phụ thuộc thuật toán, cache, filter/zone, concurrent load, kết nối và chính sách retry đã cấu hình.

`SimpleDiscoveryClient` thích hợp để trình bày hoặc test vì không cần registry thật, nhưng không có cơ chế phát hiện health/membership động giống hệ thống discovery đầy đủ. Nó không tự chứng minh rằng production với Eureka/Kubernetes sẽ hoạt động giống hệt khi instance xuất hiện/biến mất.

### 4.1. Service ID là khóa, không phải domain cần DNS resolve

Đoạn cấu hình trên **không yêu cầu DNS có bản ghi `inventory-service`**. Spring Cloud LoadBalancer giải quyết tên logic sang instance URI nếu được tích hợp đúng. Nhưng nếu bạn đổi sang một Feign client dùng URL trực tiếp hoặc thiếu adapter LoadBalancer, hành vi có thể khác. Vì thế cần kiểm tra HTTP transport và destination thực tế bằng network test.

## 5. Quy tắc quan trọng nhất: `name` khác `url`

Trong OpenFeign, cách khai báo client quyết định **có dùng Spring Cloud LoadBalancer để chọn instance hay không**.

### 5.1. Chỉ có `name`: lựa chọn qua discovery/LoadBalancer

```java
@FeignClient(name = "inventory-service", path = "/api/v1")
public interface InventoryFeignClient {
    @GetMapping("/stock/{sku}")
    InventoryFeignClient.StockDto getStock(
            @PathVariable("sku") String sku
    );

    record StockDto(String sku, long available) {}
}
```

Với LoadBalancer và discovery đã cấu hình phù hợp, tên `inventory-service` được dùng để lấy danh sách instance và chọn endpoint. Đây là trường hợp người học cần nắm khi thiết kế client-side load balancing.

### 5.2. Có `url` trên annotation: gọi địa chỉ trực tiếp

```java
@FeignClient(
        name = "inventory-service",
        url = "https://inventory.partner.example.com",
        path = "/api/v1"
)
public interface ExternalInventoryClient {
    @GetMapping("/stock/{sku}")
    String getStock(@PathVariable("sku") String sku);
}
```

Trường hợp này Feign sử dụng **URL chỉ định trực tiếp**, không nhờ Spring Cloud LoadBalancer chọn instance từ registry cho `inventory-service`. Điều đó **không có nghĩa không có load balancing nào**: hostname `inventory.partner.example.com` vẫn có thể đứng sau DNS round-robin, ingress hoặc external load balancer. Chỉ là **không dùng cơ chế chọn `ServiceInstance` của Spring Cloud** tại Feign client này.

### 5.3. Cấu hình URL bằng property cũng là địa chỉ trực tiếp

Khi annotation không chỉ định URL, có thể đặt URL trong cấu hình Feign client:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            url: https://inventory.partner.example.com
            connectTimeout: 2000
            readTimeout: 5000
```

Trong các dòng Spring Cloud OpenFeign hỗ trợ property này, cấu hình `url` khiến client sử dụng địa chỉ trực tiếp thay vì hỏi LoadBalancer cho tên `inventory-service`. `connectTimeout` và `readTimeout` ở ví dụ dùng **mili giây** theo cấu hình Feign. Các timeout này không tự tạo deadline toàn tác vụ gồm retry/backoff.

**Không đưa `url` vào cấu hình vì tiện tay nếu mục tiêu là khám phá instance động.** Một property URL ở môi trường production có thể vô tình làm cả client bỏ qua discovery dù annotation chỉ khai báo `name`. Cần kiểm tra **cả annotation và cấu hình ngoài** khi điều tra lỗi định tuyến.

### 5.4. Bảng hành vi cần nhớ

| Cấu hình Feign | Chọn instance bằng Spring Cloud LoadBalancer? | Khi dùng |
|---|---|---|
| `@FeignClient(name="inventory-service")`, không có URL cố định | **Có**, khi có tích hợp LB và nguồn instance khả dụng | Gọi dịch vụ nội bộ theo service ID. |
| `@FeignClient(name="inventory-service", url="https://...")` | **Không** cho định tuyến đó | Gọi một base URL cụ thể, ví dụ đối tác có DNS/load balancer riêng. |
| Không có annotation URL, nhưng cấu hình `spring.cloud.openfeign.client.config.inventory-service.url` | **Không** cho định tuyến đó | Đặt URL theo môi trường mà không sửa Java code. |
| Không có URL và không có instance/discovery phù hợp | Không có điểm đích hợp lệ để định tuyến | Phải sửa cấu hình registry/discovery/LB; không đoán fallback sang localhost. |

**Nguyên tắc:** `name` vẫn hữu ích để đặt tên client, tạo configuration context và metrics; **sự hiện diện của một URL cố định mới là điều kiện khiến lựa chọn endpoint thay đổi**.

### 5.5. `contextId` dùng làm gì?

Nếu cần hai Feign interfaces cùng gọi một service ID nhưng có cấu hình khác nhau, có thể dùng `contextId` để tránh trùng tên các cấu hình/bean Feign client:

```java
@FeignClient(
        name = "inventory-service",
        contextId = "inventoryReadClient",
        path = "/api/v1")
public interface InventoryReadClient {
    @GetMapping("/stock/{sku}")
    String getStock(@PathVariable("sku") String sku);
}
```

`contextId` phân biệt **context/configuration của Feign client**; nó **không tự biến thành host hoặc service ID mới**. Việc chọn instance vẫn dựa trên `name` và cấu hình URL/LoadBalancer phù hợp.

## 6. Từ discovery đến lựa chọn instance: chuyện gì xảy ra khi một node chết?

Discovery cung cấp danh sách các `ServiceInstance` cho một service ID. LoadBalancer sử dụng danh sách đó để chọn một đích. Khả năng sử dụng instance “healthy” và tốc độ cập nhật danh sách phụ thuộc **registry, health checks, heartbeat, cache và các supplier/filters** đã bật.

Một vòng đời thường gặp:

```mermaid
flowchart TD
    A[Instance đăng ký với registry] --> B[Discovery trả danh sách]
    B --> C[Cache / filter / Supplier]
    C --> D[LoadBalancer chọn instance]
    D --> E[HTTP client gửi request]
    E --> F{Kết quả}
    F -->|2xx| G[Trả dữ liệu]
    F -->|4xx/5xx| H[Ánh xạ lỗi HTTP]
    F -->|I/O error| I[Ánh xạ lỗi transport]
    I --> J{Retry có điều kiện?}
    J -->|Có, policy cho phép| B
    J -->|Không| K[Trả lỗi]
```

**Các nhầm lẫn thường gặp:**

- Một instance bị crash **không tự biến tất cả request đang chờ trên socket đó thành thành công ở instance khác**. Chuyển sang instance khác chỉ có thể xảy ra khi có retry/failover policy phù hợp.
- `ServiceInstanceListSupplier` có thể vẫn trả danh sách cũ trong một thời gian; xóa instance khỏi registry không đồng nghĩa tất cả client lập tức biết.
- HTTP 503 là **response từ một server hoặc tầng HTTP trung gian**; lỗi “không có instance” hoặc connection refused là những tình huống khác, dù một số triển khai có thể trả một response mã 503 cho trạng thái không chọn được instance.
- LoadBalancer chọn endpoint không tự xác minh logic nghiệp vụ, không thực hiện idempotency và không đảm bảo mỗi request được phân phối bằng nhau.
- Client-side load balancing khác với cơ chế “client tự động gọi lại node khỏe” trừ khi retry policy thật sự được cấu hình.

### 6.1. Điều gì khi không có instance?

Nếu discovery trả danh sách rỗng, LoadBalancer không có địa chỉ hợp lệ để gửi request. Tùy adapter và phiên bản, ứng dụng có thể thấy lỗi không có instance, một response tương ứng mã `503 Service Unavailable`, hoặc một exception được Feign/Spring bọc thêm. Không nên viết logic chỉ dựa trên **duy nhất một kiểu exception cụ thể** khi chưa kiểm tra bản dependency đang dùng.

Về vận hành, cần ghi rõ nhãn `no_instance` hoặc `service_discovery_empty` trong metrics/log an toàn nếu có thể phân biệt. Đừng liên tục retry không giới hạn vì registry đang rỗng; theo dõi thời gian chờ có hạn, deadline tổng và cảnh báo hạ tầng.

### 6.2. Bảo đảm service name khớp ở mọi phía

Nếu Feign khai báo `name="inventory-service"` nhưng registry đăng ký là `inventory` hoặc `INVENTORY_API`, lựa chọn có thể thất bại, tùy chuẩn hóa tên của nền tảng. Hãy xác nhận:

1. Tên trong `@FeignClient`.
2. `spring.application.name` hoặc định danh đăng ký thực tế của dịch vụ upstream.
3. Danh sách instance mà `DiscoveryClient`/supplier trả về cho chính service ID đó.
4. URI/port/scheme mà HTTP transport thực sự đang kết nối.

Không suy đoán service ID từ tên class/interface hay tên namespace Kubernetes nếu chưa xác minh cấu hình triển khai.

## 7. Thuật toán LoadBalancer và chính sách lựa chọn endpoint

Spring Cloud LoadBalancer có thể áp dụng thuật toán **Round Robin**, **Random** hoặc chính sách/`ServiceInstanceListSupplier` tùy biến, tùy bản và cấu hình. Trong một cấu hình phổ biến, vòng quay Round Robin được dùng để phân phối yêu cầu giữa các instance có trong danh sách, nhưng **đừng coi đó là hợp đồng bất biến của mọi ứng dụng Spring Cloud**.

| Chính sách / yếu tố | Tác động | Cần kiểm tra |
|---|---|---|
| Round Robin | Luân phiên chọn instance từ danh sách | Danh sách đầu vào ổn định hay thay đổi? |
| Random | Chọn ngẫu nhiên trong danh sách khả dụng | Tải dài hạn có thể phân phối gần đều, không bảo đảm từng chuỗi request cân đối. |
| Zone preference | Ưu tiên instance cùng zone/khu vực khi cấu hình | Zone metadata có đúng, có fallback khi zone rỗng? |
| Health filtering | Loại hoặc giảm dùng instance không khỏe khi có health-check supplier | Có thực sự bật health check? Dữ liệu health có trễ không? |
| Cache instance list | Giảm truy vấn discovery, cải thiện hiệu năng | TTL, đồng bộ membership và xử lý stale instance. |
| Sticky/session affinity | Giữ các request gắn instance theo policy tùy biến | Có thật sự cần stateful affinity? Hệ thống xử lý node chết thế nào? |
| Retry-aware selection | Có thể chọn instance khác cho attempt kế tiếp nếu chính sách hỗ trợ | Không giả định tự hoạt động hoặc luôn khác instance cũ. |

**Load balancing không phải flow control.** Khi có 50 instance nhưng đối tác chỉ chịu tối đa 200 concurrent requests, một client có thể vẫn làm quá tải toàn hệ thống nếu không có concurrency limit, rate limit và timeout. Ngược lại, Round Robin không bảo đảm mọi instance có cùng dung lượng CPU/memory; nếu instance chênh lệch cấu hình, cần cân nhắc policy dựa trên capacity/health.

### 7.1. Khi instance mới xuất hiện

Instance mới đăng ký có thể chưa lập tức được chọn vì cache, health probes và thời gian đăng ký. Đo:

- Registry cập nhật vào lúc nào.
- Supplier trả instance mới vào lúc nào.
- Lần đầu LoadBalancer chọn instance mới.
- HTTP client mở hoặc tái sử dụng kết nối thế nào.
- Tỷ lệ lỗi ở giai đoạn rollout/scale-up.

Khi instance bị xóa, phải có graceful shutdown/draining và readiness phù hợp để giảm request đi vào node đang dừng. Việc chỉ xóa registry entry chưa chắc dừng toàn bộ request đang bay.

### 7.2. Các chính sách đặc biệt phải được test bằng cấu hình thực

Spring Cloud LoadBalancer cung cấp các lớp supplier/filter và khả năng cấu hình; **không giả định “thêm dependency là tự bật zone, health check hoặc retry khác instance”**. Nếu cần tùy chỉnh supplier cho một service ID, hãy cấu hình theo tài liệu release train của dự án và test danh sách instance thực sự được trả ra.

Đặc biệt, test zone preference không chỉ kiểm tra request thành công; phải chứng minh request ưu tiên đúng zone khi có instance và fallback ra sao khi zone rỗng.

## 8. Timeout, connection pooling và retry có liên quan đến định tuyến

Một request có thể chờ nhiều giai đoạn: lấy danh sách instance, chọn instance, mượn connection, kết nối TCP/TLS, gửi body, nhận response và (nếu có) retry.

```mermaid
sequenceDiagram
    participant C as Caller
    participant L as LoadBalancer
    participant P as Connection pool
    participant S as Upstream instance
    C->>L: resolve inventory-service
    L-->>C: host và port được chọn
    C->>P: xin connection
    Note over C,P: Có thể chờ pool lease
    P->>S: TCP/TLS (nếu kết nối mới)
    C->>S: HTTP request
    S-->>C: Headers và body
    Note over C,S: Retry/deadline cần tính toàn bộ đường đi
```

Spring Cloud OpenFeign hỗ trợ cấu hình timeout theo client, ví dụ:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventory-service:
            connectTimeout: 2000
            readTimeout: 5000
```

Trong dòng cấu hình này, thời gian tính bằng **mili giây**. `connectTimeout` giới hạn pha kết nối của Feign/transport tương ứng; `readTimeout` giới hạn chờ đọc/nhận phản hồi theo semantics transport. Hai con số **không tự tạo deadline cho toàn bộ nghiệp vụ**, cũng không thay thế timeout khi chờ connection trong pool nếu transport có khái niệm đó.

Nếu hệ thống có request queue, registry chậm, TLS handshake chậm hoặc retry nhiều lần, tổng thời gian có thể lớn hơn một trong hai giá trị trên. Tầng nghiệp vụ nên có deadline xuyên suốt và giới hạn số attempt, đồng thời ngừng retry khi người dùng đã hủy/tác vụ hết ngân sách.

### 8.1. Feign thực sự dùng transport nào?

OpenFeign thông thường dùng HTTP client được cấu hình qua Feign/Spring Cloud, **không dùng Spring `RestTemplate`, `RestClient.Builder` hay `ClientHttpRequestFactory`** chỉ vì chúng cũng tồn tại trong application context.

Các lựa chọn transport có thể bao gồm Feign client mặc định của JDK, Apache HttpClient 5 hoặc OkHttp khi có dependency và cấu hình phù hợp. Lựa chọn transport ảnh hưởng:

- Connection reuse, keep-alive, pool và giới hạn per-route.
- TLS, proxy, hostname verification và mTLS.
- Connect/read/pool timeout.
- Cách response body được tiêu thụ và socket được trả lại pool.
- Quan sát lỗi mạng, connection reset và shutdown.

**Không kết luận từ việc có `httpclient5` trên classpath rằng Feign instance của bạn chắc chắn đã dùng Apache**, nhất là khi có nhiều dependency/custom bean. Xác minh `feign.Client` thực tế và đo connection reuse/pool dưới network test. Không tạo một HTTP transport/pool mới cho mỗi lời gọi Feign.

### 8.2. Retry của Feign khác retry của LoadBalancer

Có thể có nhiều tầng retry:

1. **Feign Retryer:** quy tắc thử lại khi Feign nhận `RetryableException`.
2. **Spring Cloud LoadBalancer retry:** có thể áp dụng ở lớp chọn instance tùy adapter, classpath và cấu hình.
3. **Spring Retry / Resilience4j / gateway tự viết:** retry ở tầng service hoặc circuit breaker.

Trong các dòng Spring Cloud OpenFeign thông dụng, framework đăng ký `Retryer.NEVER_RETRY` làm mặc định cho Feign, khác một số mặc định của Feign Core. **Không vì vậy suy ra toàn ứng dụng không có retry**: LoadBalancer, Resilience4j hoặc config tùy biến có thể thay đổi hành vi.

**Đặt chủ sở hữu retry rõ ràng.** Nếu hai tầng đều có ba attempt, số HTTP call thực có thể vượt giới hạn kỳ vọng và gây retry storm. Hãy đếm thực tế số lần upstream nhận request, không chỉ số lần code gateway được gọi.

### 8.3. Retry trên instance khác không phải thành công chắc chắn

Một GET idempotent gặp connection reset có thể được thử lại trên instance khác **nếu** chính sách retry và lựa chọn instance cho phép. Nhưng:

- Danh sách discovery có thể vẫn chứa instance chết.
- Retry có thể chọn lại cùng instance nếu không có policy tránh nó.
- Retry có thể vượt deadline khi có backoff.
- Server đã nhận request có thể đã thực hiện side effect trước khi client mất response.
- POST tạo đơn **không được retry mù quáng**; nếu cần, dùng idempotency key do server thực thi và cơ chế đối soát.

Bảo đảm **idempotency nghiệp vụ** quan trọng hơn việc chọn instance khác. Chuyển một POST sang server B không làm an toàn nếu POST trên server A đã ghi transaction.

## 9. HTTP status, lỗi discovery và transport error

Ở tầng Feign, các response HTTP không thành công thường được chuyển qua `ErrorDecoder` thành `FeignException` hoặc loại lỗi ứng dụng đã cấu hình. Lỗi I/O có thể được Feign wrap thành `RetryableException`/`FeignException` tùy đường đi và client nền. Tránh phụ thuộc vào một subclass duy nhất khi chưa xem chính sách ErrorDecoder/Retryer thực tế.

| Tình huống | Tín hiệu | Hướng xử lý |
|---|---|---|
| HTTP 200 JSON | Feign decoder tạo DTO | Validate body/contract; chú ý nullable/empty body. |
| HTTP 204 | Không có body | Không giả định DTO bắt buộc hiện diện. |
| HTTP 400/404 | Response HTTP, có status | Theo hợp đồng nghiệp vụ, thường không retry. |
| HTTP 401/403 | Response HTTP | Kiểm tra token/scope; không gửi credential sang host khác. |
| HTTP 429/503 | Response HTTP và có thể `Retry-After` | Retry có giới hạn nếu an toàn, còn deadline. |
| Không có instance trong discovery | Không tìm được đích | Phân loại no-instance; kiểm tra registry, tên service và cache. |
| Connection refused/reset, DNS/TLS error | Lỗi transport | Giữ cause, đo lỗi kết nối; retry có điều kiện. |
| Instance trả 200 nhưng body hỏng | Decoder/validation error | Không coi là lỗi load balancing; xác định instance/contract bị lỗi. |
| Socket chậm và read timeout | Transport/Feign error | Đo timeout theo instance; không khẳng định request chưa được xử lý. |

Một ví dụ gateway tách mã HTTP lỗi:

```java
import feign.FeignException;
import org.springframework.stereotype.Service;

@Service
public class SafeInventoryGateway {
    private final InventoryFeignClient inventory;

    public SafeInventoryGateway(InventoryFeignClient inventory) {
        this.inventory = inventory;
    }

    public long available(String sku, String correlationId) {
        try {
            return inventory.getStock(sku, correlationId).available();
        } catch (FeignException.NotFound e) {
            return 0L; // Chỉ đúng nếu contract nói 404 = không có SKU.
        } catch (FeignException e) {
            throw new InventoryDependencyException(
                    "Inventory HTTP call failed", e);
        }
    }

    static final class InventoryDependencyException
            extends RuntimeException {
        InventoryDependencyException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
```

`FeignException.NotFound` chỉ nên chuyển thành 0 nếu **hợp đồng upstream xác định** như vậy; nếu 404 nghĩa endpoint sai, việc trả 0 sẽ che lỗi triển khai. Đoạn mã không ghi raw token, request URL chứa secret hoặc response body nhạy cảm vào log.

### 9.1. Một quy tắc cho lựa chọn endpoint và exception

Có HTTP response 503 từ instance A không đồng nghĩa instance A “không tồn tại” trong registry. Ngược lại, danh sách discovery rỗng không nhất thiết là upstream thực sự đã nhận và trả HTTP 503. Hãy ghi nhận nguồn kết quả (**registry/LB**, **transport**, **HTTP status**) để dễ xử lý sự cố.

Trong production, đo cụ thể bao nhiêu request thất bại vì danh sách instance rỗng, bao nhiêu vì connect refused và bao nhiêu vì upstream trả response 503. Ba tình huống này yêu cầu cách khắc phục khác nhau.

## 10. Bảo mật trong khám phá dịch vụ và định tuyến

Client-side LoadBalancer mở rộng tập địa chỉ mà một HTTP request có thể được gửi đến. Vì thế, danh sách instance và metadata của registry phải được xem là **đầu vào có ảnh hưởng bảo mật**, không chỉ là cơ chế tiện lợi.

### 10.1. Bảo vệ thông tin xác thực

- Không để input người dùng tùy ý điều khiển `@FeignClient.url` hoặc hostname rồi gắn bearer token. Đây là nguy cơ SSRF và rò credentials.
- Chỉ truyền Authorization/Api-Key đến service ID/host được cho phép theo chính sách và phạm vi token.
- Nếu dùng Feign `RequestInterceptor` để thêm token, xác định scope cấu hình: interceptor dùng chung có thể vô tình áp dụng cho nhiều Feign clients nếu được đăng ký toàn cục.
- Không in nguyên header Authorization, cookie, request body chứa PII hoặc raw URL chứa secret vào log/metric.
- Kiểm soát redirect tại HTTP transport; việc chuyển hướng sang host ngoài danh sách tin cậy cần policy rõ ràng.
- Kiểm soát ai có quyền đăng ký instance vào registry và metadata nào được dùng để tạo URL đích.

### 10.2. TLS và mTLS với instance do discovery trả ra

Gọi theo `inventory-service` không tự biến mọi instance thành HTTPS/mTLS an toàn. Cần xác minh scheme/secure metadata và TLS config của transport. Host trong chứng chỉ phải tương thích hostname thực sự được dùng trong TLS handshake, bao gồm tình huống load balancer chọn IP hoặc tên nội bộ.

Nếu gặp lỗi hostname verification, **không tắt kiểm tra chứng chỉ hoặc dùng trust-all** để làm request “chạy được”. Thiết kế service DNS/certificate SAN/truststore/mTLS phù hợp với kiến trúc nội bộ hoặc thay cơ chế định tuyến cho đúng danh tính TLS.

### 10.3. Một tên logic không phải ranh giới bảo mật

Chỉ vì registry trả một instance cho service ID `billing-service` không có nghĩa instance đó được phép nhận access token của mọi tenant. Phải có quyền truy cập registry, xác thực giữa dịch vụ, chính sách mạng, certificate identity, hạn mức và audit. Metadata zone/weight/health có thể giúp chọn đích nhưng không thay thế authentication/authorization.

## 11. Quan sát: đo cả logical service và physical instance

Chỉ ghi “inventory-service lỗi” chưa đủ để phân biệt lỗi của mọi instance hay chỉ một node. Nhưng ghi mọi raw URI làm metric label có thể tạo cardinality quá lớn và lộ thông tin. Cần kết hợp:

| Trường thông tin | Vì sao hữu ích | Cách lưu an toàn |
|---|---|---|
| Service ID logic | Tổng hợp tình trạng `inventory-service` | Tag có giới hạn tên. |
| HTTP method và route template | Phân loại API gây lỗi | Dùng `/stock/{sku}`, không gắn SKU thật vào metric. |
| HTTP status hoặc loại exception | Phân biệt 404/503/timeout/no-instance | Nhóm error cố định. |
| Địa chỉ/ID instance đã chọn | Xác định node lỗi cục bộ | Ghi trong trace/log có giới hạn cardinality, tránh tag metric không giới hạn. |
| Thời gian discovery/LB/HTTP tổng | Phân biệt chậm ở registry, pool hay upstream | Đo ở tầng tương ứng, không suy diễn từ tổng latency. |
| Pool leased/available/pending | Phát hiện bão hòa connection pool | Metric transport. |
| Số attempt và instance mỗi attempt | Phát hiện retry loop hoặc retry cùng instance | Trace có giới hạn thông tin. |
| Correlation ID/trace ID | Nối request xuyên dịch vụ | Không chứa token/PII. |

Micrometer Observation/Tracing có thể tích hợp với Spring Cloud OpenFeign khi các thư viện/capability và cấu hình phù hợp. **Không giả định cứ thêm `spring-cloud-starter-openfeign` là tự có tracing hoàn chỉnh.** Kiểm tra outgoing trace headers, span/metric và instrumentation thực tế của đúng Feign client; không tự log toàn bộ headers/body để debug.

### 11.1. Kiểm tra instance thật sự đã nhận request

Khi định tuyến sai, cách nhanh nhất là để hai test server trả một response header hoặc payload khác nhau, ví dụ `X-Test-Node: A` và `X-Test-Node: B`. Gửi nhiều request qua Feign, so sánh log/trace từ phía server và thời gian nhận. Chỉ nhìn annotation `@FeignClient(name=...)` không chứng minh request được phân phối đúng.

Trong production, có thể dùng header trace/correlation hợp lệ và log server-side để định vị instance; không yêu cầu upstream để lộ IP hoặc metadata nhạy cảm trong response public.

## 12. Kiểm thử: từ HTTP mock đến service discovery thật

**Đơn vị kiểm thử cần tách rõ:**

1. **Unit test gateway:** Mock interface Feign, kiểm tra business mapping và lỗi theo hợp đồng. Loại này không thử network, discovery hay LoadBalancer.
2. **Feign/HTTP integration test:** Dùng WireMock/MockWebServer làm một server, kiểm tra URI, HTTP method, header, decode body và timeout.
3. **LoadBalancer integration test:** Dùng hai hoặc nhiều server local và `SimpleDiscoveryClient`/discovery test để xác minh request được gửi tới instance đã đăng ký.
4. **Environment test:** Registry thật (Eureka/Consul/Kubernetes theo hệ thống), health checks, cache, autoscaling, TLS/mTLS, restart node và chính sách mạng.

### 12.1. Test chọn hai instance qua SimpleDiscoveryClient

Đặt hai server HTTP ở cổng đã biết; trả payload có dấu hiệu phân biệt:

- A: `{"sku":"SKU-42","available":10}`.
- B: `{"sku":"SKU-42","available":20}`.

Đăng ký hai URI ở `spring.cloud.discovery.client.simple.instances.inventory-service` như mục 4. Gọi method `InventoryFeignClient.getStock` nhiều lần và ghi nhận cả hai giá trị trong điều kiện thuật toán/supplier test chủ động được cấu hình để sử dụng cả hai instance.

**Không biến phép thử thành giả định “mỗi request sẽ luân phiên chắc chắn”** nếu test chưa khóa policy Round Robin, cache, thứ tự danh sách và không có retry. Thứ tự instance sau startup có thể khác; test tốt phải đo đúng hành vi bạn **đã cấu hình**, không đo một đặc tính ngẫu nhiên.

Thử **bỏ property URL cố định** và chạy lại: nếu URL property vẫn tồn tại, tất cả request có thể đi tới đích trực tiếp và bài test về discovery sẽ không còn kiểm chứng đúng điều cần kiểm chứng.

### 12.2. Test định tuyến cố định không dùng LoadBalancer

Tạo một Feign client khác với:

```java
@FeignClient(
        name = "external-inventory",
        url = "http://127.0.0.1:18081",
        path = "/api/v1")
public interface FixedInventoryClient {
    @GetMapping("/stock/{sku}")
    String getStock(@PathVariable("sku") String sku);
}
```

Dù bạn đăng ký các instance `external-inventory` trong SimpleDiscoveryClient, client này vẫn đi tới URL đã cấu hình trực tiếp. Test chứng minh **khác biệt giữa client-side load balancing và một URL cố định**, không chỉ chứng minh server trả HTTP 200.

Không đưa `http://127.0.0.1` vào production. Đây là địa chỉ dành cho integration test ở local; production dùng URL HTTPS thuộc host tin cậy hoặc service discovery được bảo vệ.

### 12.3. Ma trận lỗi mạng và membership

| Tình huống | Kỳ vọng kiểm chứng |
|---|---|
| Hai instance khỏe | Request tới instance có trong danh sách theo policy được cấu hình. |
| Danh sách discovery rỗng | Có lỗi no-instance/không có đích; không tự phát sinh request tới localhost. |
| Một instance đóng port | Lỗi connect được phân loại; không mặc định thành công/failover nếu chưa bật retry. |
| Một instance trả HTTP 503 | Có HTTP status; chính sách retry quyết định có thử lại hay không. |
| Một instance trả JSON sai schema | Decoder/validation error được ghi nhận theo instance. |
| Instance biến mất khi cache còn cũ | Có giai đoạn stale; đo thời gian hội tụ và retry/deadline. |
| Instance mới đăng ký | Sau cập nhật/TTL, có thể được chọn; đo lần đầu nhận request. |
| Zone chính không có instance | Policy fallback theo zone được kiểm thử, không giả định tự có. |
| 200 request đồng thời với pool có giới hạn | Quan sát pool pending/timeout, giới hạn concurrency và p95/p99. |
| Mất response sau POST đã commit | Không retry gây trùng dữ liệu; dùng idempotency/reconciliation. |
| Certificate server không hợp lệ | TLS thất bại, không tắt hostname verification. |
| URL property cố định được bật | Không đi qua Spring Cloud LoadBalancer cho service này. |
| Tắt discovery/LoadBalancer | Không còn định tuyến logic như trước; phải phát hiện bằng test startup/call. |

### 12.4. Phân biệt retry theo chính sách với failover thực tế

Để kiểm tra retry chọn instance khác:

1. Cấu hình retry **tường minh** ở tầng đã chọn.
2. Dùng hai HTTP server, trong đó A trả lỗi tạm thời và B trả thành công.
3. Ghi lại **số lần request thực nhận** bởi mỗi server.
4. Xác minh tổng attempts, backoff, deadline và kết quả; trường hợp không còn instance hợp lệ cũng phải kết thúc.
5. Lặp lại với POST có tác dụng phụ: bảo đảm không retry nếu không có cơ chế idempotency được server hỗ trợ.

Nếu chỉ assert rằng client cuối cùng nhận 200, test chưa chứng minh đã dùng failover đúng cách; kết quả 200 có thể đến ngay từ B ở attempt đầu.

## 13. Khi nào nên dùng OpenFeign + discovery, khi nào dùng URL cố định?

| Bối cảnh | Hướng tiếp cận | Lý do |
|---|---|---|
| Microservices nội bộ có registry được quản lý | `@FeignClient(name=...)` + LoadBalancer + discovery | Instance co giãn/đổi địa chỉ mà code không cần hard-code. |
| Đối tác công khai có một hostname HTTPS ổn định | `@FeignClient(url=...)` hoặc property URL | Đối tác tự vận hành DNS/external load balancer, ứng dụng không cần registry nội bộ. |
| Kubernetes Service có DNS/ClusterIP ổn định | Có thể dùng URL tới Service DNS hoặc discovery/LB tùy kiến trúc | Tránh chồng nhiều lớp cân bằng tải không cần thiết, kiểm chứng TLS và traffic policy. |
| Nhiều vùng/zone có chính sách dữ liệu | Discovery/LB tùy biến, metadata và test failover | Cần đặt chính sách vùng, health và data residency rõ. |
| API nhận request từ một host do người dùng nhập | Không cho Feign trực tiếp gọi host bất kỳ | Ngăn SSRF, lộ token; dùng allowlist và kiểm soát routing. |
| Service cần API client reactive | Xem xét WebClient/HTTP Service Client phù hợp | OpenFeign đồng bộ không tự tạo reactive backpressure và cancellation end-to-end. |

**OpenFeign không phải giải pháp bắt buộc cho mọi HTTP call.** Khi muốn HTTP client đồng bộ với interface khai báo, nó giúp giảm boilerplate. Nếu cần xử lý stream dữ liệu lớn, non-blocking I/O hoặc cancellation Reactive Streams xuyên suốt, đánh giá Spring `WebClient` hoặc công cụ phù hợp hơn thay vì mong Feign interface giải quyết mọi bài toán.

## 14. Bài thực hành: Gateway inventory có service discovery và failover

**Bối cảnh:** Dịch vụ Orders có một Feign client gọi `inventory-service`. Hệ thống gồm ba instance Inventory chạy tại các host/port khác nhau; chúng có thể scale lên/xuống. Yêu cầu p95 dưới 800 ms, tối đa 40 outbound calls đồng thời, có correlation ID và Bearer token theo phạm vi nội bộ.

**Nhiệm vụ:**

1. Thêm dependency Spring Cloud OpenFeign và LoadBalancer với BOM tương thích; bật `@EnableFeignClients` đúng package.
2. Viết `@FeignClient(name = "inventory-service", path = "/api/v1")` cho `GET /stock/{sku}`. Không khai báo `url` cố định khi muốn dùng discovery.
3. Cấu hình hai instance local bằng `SimpleDiscoveryClient`; chạy hai mock HTTP servers để xem instance nào nhận request.
4. Đặt connect/read timeout Feign và xác định deadline nghiệp vụ 800 ms; ghi nhận kết nối/pool, số request đang chờ và số attempt.
5. Thử instance A trả 503, B trả 200; chứng minh trạng thái **không tự failover** khi chưa bật retry policy, sau đó bật một retry policy an toàn và đếm số request thật.
6. Thêm `X-Correlation-ID` cho từng request, giới hạn log header, giữ token khỏi host không được phép.
7. Thử thêm `spring.cloud.openfeign.client.config.inventory-service.url`; xác nhận route chuyển từ discovery sang URL trực tiếp. Sau test bỏ property và kiểm tra định tuyến discovery hoạt động lại.
8. Test danh sách discovery rỗng, instance stale, thay đổi port/scale-up, body lỗi lớn, connect timeout và TLS certificate không hợp lệ.
9. Với `POST /reservations`, giải thích vì sao chỉ thử lại khi có idempotency key do server thực thi; việc đổi instance không loại bỏ nguy cơ tạo đơn trùng.
10. Thiết kế metrics cho service ID, status, no-instance, transport error, retry attempts, deadline và p95; trace nên cho biết instance nhận request mà không làm metric cardinality tăng vô hạn.

**Tiêu chí hoàn thành:** Feign dùng đúng tên logic; LoadBalancer/discovery có thể được kiểm chứng bằng hai server thật; URL cố định không bị nhầm với discovery; lỗi no-instance/HTTP/I/O được phân biệt; retry có ngân sách và idempotency; bảo mật token và vòng đời kết nối được kiểm soát.

## 15. Sai lầm phổ biến và tổng kết

- **Nhầm `name` với hostname DNS:** Service ID là khóa logic trong discovery/LB; DNS có thể là một cơ chế khác.
- **Chỉ thêm `@FeignClient(name=...)` rồi nghĩ discovery tự có:** Phải có LoadBalancer và nguồn instance đúng với môi trường.
- **Đặt `url` trong property mà vẫn chờ LB chọn instance:** URL cố định thường bỏ qua Spring Cloud LoadBalancer cho client đó.
- **Coi Round Robin luôn chia đều tuyệt đối:** Kết quả chịu ảnh hưởng concurrency, filter, cache và policy.
- **Coi LoadBalancer tự chuyển sang node khỏe sau mọi lỗi:** Failover cần retry policy cụ thể; không được bảo đảm tự động.
- **Bật retry ở nhiều tầng:** Feign, LoadBalancer và Resilience4j có thể nhân số attempt và vượt deadline.
- **Retry POST chỉ vì chọn instance khác:** Side effect có thể đã xảy ra; cần idempotency/reconciliation.
- **Không tính thời gian chờ pool/discovery vào latency:** Connect/read timeout không thay thế deadline toàn tác vụ.
- **Cấu hình Apache pool cho RestTemplate rồi nghĩ Feign tự dùng:** Feign có HTTP client/transport riêng; phải kiểm tra client thực tế.
- **Không kiểm tra certificate SAN/hostname khi gọi instance qua discovery:** Dễ phát sinh lỗi TLS hoặc vô tình tắt kiểm tra bảo mật.
- **Ghi raw instance IP, URL hoặc SKU vào mọi metric tag:** Tạo cardinality quá cao và có thể rò dữ liệu nhạy cảm.
- **Chỉ mock Feign interface để kết luận routing đúng:** Phải test qua HTTP thật và danh sách instance thật của môi trường test.
- **Nhầm “không có instance” với “server đã trả 503”:** Nguồn lỗi khác nhau cần metric và chính sách xử lý riêng.

**Ghi nhớ:** Spring Cloud OpenFeign định nghĩa **cách gọi HTTP qua interface**; service discovery cung cấp **các instance** của một tên dịch vụ; Spring Cloud LoadBalancer **chọn instance** trước khi transport gửi request. `@FeignClient(name=...)` với cơ chế discovery/LB phù hợp cho routing động; `url` cố định chuyển client sang đích trực tiếp. Timeout, retry, idempotency, TLS, quản lý kết nối và kiểm thử mạng mới quyết định lời gọi có thật sự tin cậy.

**Tự kiểm tra:** Nếu Feign có `name="inventory-service"` nhưng YAML lại cấu hình `url`, request có dùng Spring Cloud LoadBalancer không? Khi một instance chết, điều gì khiến request có thể thử sang instance khác? Vì sao không có instance trong registry khác với HTTP 503 từ upstream? Nếu POST mất response sau khi server đã ghi dữ liệu, đổi sang instance mới có an toàn không? Làm sao kiểm chứng load balancing qua hai server local mà không phụ thuộc giả định về thứ tự Round Robin?
