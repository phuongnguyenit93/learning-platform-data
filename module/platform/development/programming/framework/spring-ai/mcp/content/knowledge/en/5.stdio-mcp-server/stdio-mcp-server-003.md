# Tạo công cụ tra cứu dữ liệu mẫu từ Spring service

## 1. Mục tiêu và bài toán thực hành

Trong chương **Xây dựng MCP Server đầu tiên qua STDIO**, chúng ta sẽ triển khai một chức năng nhỏ nhưng hoàn chỉnh: **tra cứu thông tin sản phẩm bằng mã SKU**. Dữ liệu mẫu được lưu trong một Spring service, còn chức năng tra cứu được công bố thành một **MCP tool** để ứng dụng AI có thể phát hiện và gọi thông qua Model Context Protocol (MCP).

Đây là một trường hợp sử dụng điển hình của **Spring AI MCP**: ứng dụng AI cần đọc dữ liệu mà mô hình ngôn ngữ không tự biết; một MCP Server đưa chức năng Spring hiện có ra ngoài bằng hợp đồng thống nhất. Sau này, cùng cách thiết kế có thể áp dụng cho tra cứu đơn hàng, tài liệu nội bộ, tồn kho hoặc phiếu hỗ trợ, rồi kết nối với MCP Client và `ChatClient`.

Trong bài này, server chạy như **tiến trình cục bộ** và trao đổi thông điệp MCP qua **stdin/stdout**, không mở cổng HTTP.

Kết quả học tập mong đợi:

1. Tạo một Spring Boot application có MCP Server sử dụng transport `stdio`.
2. Viết Spring service quản lý dữ liệu mẫu và xử lý tra cứu, kiểm tra đầu vào.
3. Dùng `@Tool` và `ToolCallbackProvider` để công bố method của Java thành MCP tool.
4. Kết nối MCP Client, khám phá tool và gọi thành công một SKU hợp lệ.
5. Phân biệt trường hợp tìm thấy, không tìm thấy, đầu vào sai và tiến trình server lỗi.
6. Hiểu cách bảo vệ dữ liệu, giữ `stdout` sạch và mở rộng công cụ cho `ChatClient`.

### 1.1. Yêu cầu đầu ra

MCP Server sẽ cung cấp tool tên `lookup_product`, nhận đầu vào:

```json
{
  "sku": "SKU-101"
}
```

Khi tìm thấy sản phẩm, dữ liệu nghiệp vụ mong đợi có dạng:

```json
{
  "sku": "SKU-101",
  "found": true,
  "name": "Bàn phím cơ",
  "priceVnd": 1290000,
  "availableQuantity": 12,
  "message": "Tìm thấy sản phẩm"
}
```

Đây là **đối tượng kết quả nghiệp vụ**. MCP SDK có thể đóng gói đối tượng đó vào trường `result.content` của phản hồi `tools/call` theo định dạng hỗ trợ; không nên nhầm JSON nghiệp vụ trên với toàn bộ JSON-RPC frame truyền qua `stdio`.

## 2. Thiết kế luồng Spring service → MCP tool → MCP Client

```mermaid
flowchart LR
    H[MCP Host / Ứng dụng AI] --> C[MCP Client]
    C -->|stdin: JSON-RPC| P[Tiến trình Java<br/>Spring AI MCP Server]
    P -->|ToolCallbackProvider| T[CatalogTools<br/>lookup_product]
    T --> S[ProductCatalogService]
    S --> D[(Map dữ liệu mẫu)]
    D --> S
    S --> T
    T --> P
    P -->|stdout: JSON-RPC| C
    C --> H
```

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm | Không nên chứa |
|---|---|---|
| `ProductCatalogService` | Chứa dữ liệu mẫu, chuẩn hóa SKU, kiểm tra đầu vào và trả kết quả | Logic của giao thức MCP hoặc chi tiết prompt |
| `CatalogTools` | Định nghĩa tên/mô tả tool, nhận tham số và gọi service | Truy cập dữ liệu vượt qua service, tự quyết định quyền người dùng |
| `ToolCallbackProvider` | Cho Spring AI MCP Server biết những method nào được công bố thành tool | Dữ liệu sản phẩm và logic truy vấn |
| MCP Server qua `stdio` | Trao đổi JSON-RPC, quảng bá danh sách tools, điều phối lời gọi | Nội dung log/debug in bừa ra stdout |
| MCP Client/Host | Khởi chạy server, khởi tạo phiên, khám phá và gọi tool; có thể tích hợp `ChatClient` | Giả định kết quả chưa xác minh là dữ liệu thật |

### 2.1. Vì sao dùng dữ liệu mẫu trong service?

Trong lần thực hành đầu tiên, sử dụng một `Map` bất biến trong bộ nhớ giúp kiểm tra **hợp đồng tool** mà chưa cần kết nối database, REST API hay credentials. Khi thay sang Spring Data, repository hoặc `WebClient`, method `lookup_product` vẫn có thể giữ nguyên tên, tham số và kiểu kết quả.

### 2.2. STDIO là kênh giao thức, không phải console tùy ý

- **stdin:** MCP Client ghi các thông điệp JSON-RPC đến tiến trình Java.
- **stdout:** tiến trình Java chỉ được ghi thông điệp JSON-RPC hợp lệ trở lại client.
- **stderr:** dành cho log vận hành, lỗi và thông tin debug nếu được cấu hình.

Banner Spring Boot, dòng `System.out.println`, stack trace hay log ghi lên stdout có thể làm client không giải mã được thông điệp MCP. Vì vậy bài thực hành sẽ tắt banner và log console ở cấu hình tối thiểu. Trong dự án thật, nên cấu hình logging về **stderr** hoặc một kênh log riêng, thay vì vô hiệu hóa hoàn toàn khả năng quan sát.

## 3. Chuẩn bị dự án Spring Boot

### 3.1. Chọn bộ phiên bản tương thích

Cần một JDK được nhánh Spring Boot hỗ trợ, Maven hoặc Gradle tương ứng và **một phiên bản Spring AI có starter MCP Server qua STDIO**. Bộ ví dụ dưới đây dùng **Java 17, Spring Boot 3.4.5 và Spring AI 1.0.0** để minh họa một cấu trúc dự án theo nhánh Spring AI 1.0. Đây không phải tuyên bố về bộ phiên bản mới nhất hoặc bản vá được duy trì tại thời điểm bạn học; trước khi áp dụng vào dự án thật, hãy đối chiếu tài liệu và ma trận tương thích của bản Spring AI đang chọn.

Tham khảo:

- [Spring AI Reference](https://docs.spring.io/spring-ai/reference/) — starter MCP, `@Tool`, `ToolCallbackProvider` và cấu hình server.
- [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases) — thay đổi giữa các phiên bản.
- [Spring Boot Reference](https://docs.spring.io/spring-boot/) — yêu cầu JDK, Maven và auto-configuration.

### 3.2. Cấu trúc thư mục ứng dụng

Một dự án Maven đơn giản:

```text
product-catalog-mcp/
├── pom.xml
└── src/
    └── main/
        ├── java/dev/example/catalog/
        │   ├── CatalogMcpApplication.java
        │   ├── ProductSnapshot.java
        │   ├── ProductLookupResult.java
        │   ├── ProductCatalogService.java
        │   ├── CatalogTools.java
        │   └── McpToolConfiguration.java
        └── resources/
            └── application.yml
```

Tất cả class nằm trong package `dev.example.catalog`, được quét tự động từ `@SpringBootApplication`.

### 3.3. Cấu hình Maven

Tạo `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.5</version>
        <relativePath/>
    </parent>

    <groupId>dev.example</groupId>
    <artifactId>product-catalog-mcp</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-ai.version>1.0.0</spring-ai.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.ai</groupId>
                <artifactId>spring-ai-bom</artifactId>
                <version>${spring-ai.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-starter-mcp-server</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

**Giải thích:** `spring-ai-starter-mcp-server` là starter server nền tảng dùng cho bài thực hành STDIO trong nhánh tương ứng. Không cần bổ sung một web starter chỉ để MCP Server giao tiếp qua stdin/stdout. `spring-ai-bom` giữ các module Spring AI nhất quán; khi đổi nhánh phát hành, hãy xác nhận lại **tên starter, hỗ trợ STDIO và property** trong reference docs.

## 4. Viết Spring service trả dữ liệu mẫu

### 4.1. Mô hình sản phẩm

Tạo `ProductSnapshot.java`:

```java
package dev.example.catalog;

public record ProductSnapshot(
        String sku,
        String name,
        long priceVnd,
        int availableQuantity
) {}
```

`ProductSnapshot` là dữ liệu đầu vào tĩnh. Dùng `long` để biểu diễn giá nguyên bằng VND trong ví dụ, tránh số thực làm tròn không cần thiết. Với sản phẩm thực tế, cần thêm quy tắc về loại tiền, thuế, thời điểm hiệu lực của giá và định danh hàng hóa.

Tạo `ProductLookupResult.java`:

```java
package dev.example.catalog;

public record ProductLookupResult(
        String sku,
        boolean found,
        String name,
        Long priceVnd,
        Integer availableQuantity,
        String message
) {}
```

`found` phân biệt rõ “không tìm thấy” với “tìm thấy nhưng số lượng tồn bằng 0”. Các trường `Long` và `Integer` cho phép kết quả không tìm thấy biểu diễn dữ liệu không tồn tại bằng `null`, thay vì đưa về số `0` dễ gây hiểu nhầm.

### 4.2. Service chứa dữ liệu và quy tắc tra cứu

Tạo `ProductCatalogService.java`:

```java
package dev.example.catalog;

import java.util.Locale;
import java.util.Map;

import org.springframework.stereotype.Service;

@Service
public class ProductCatalogService {

    private final Map<String, ProductSnapshot> products = Map.of(
            "SKU-101", new ProductSnapshot(
                    "SKU-101", "Bàn phím cơ", 1_290_000L, 12),
            "SKU-102", new ProductSnapshot(
                    "SKU-102", "Chuột không dây", 450_000L, 0),
            "SKU-103", new ProductSnapshot(
                    "SKU-103", "Tai nghe USB", 790_000L, 5)
    );

    public ProductLookupResult findBySku(String rawSku) {
        String sku = rawSku == null
                ? ""
                : rawSku.trim().toUpperCase(Locale.ROOT);

        if (!sku.matches("SKU-[0-9]{3}")) {
            throw new IllegalArgumentException(
                    "SKU phải có định dạng SKU-xxx, ví dụ SKU-101");
        }

        ProductSnapshot product = products.get(sku);
        if (product == null) {
            return new ProductLookupResult(
                    sku, false, null, null, null,
                    "Không tìm thấy sản phẩm trong dữ liệu mẫu");
        }

        return new ProductLookupResult(
                product.sku(), true, product.name(),
                product.priceVnd(), product.availableQuantity(),
                "Tìm thấy sản phẩm");
    }
}
```

Vài lựa chọn thiết kế đáng chú ý:

- `Map.of(...)` tạo bộ dữ liệu minh họa bất biến, đủ cho tra cứu mà không phụ thuộc database.
- `trim()` và `toUpperCase(Locale.ROOT)` chuẩn hóa đầu vào, giúp `sku-101` và `SKU-101` cùng tìm đúng sản phẩm.
- Biểu thức `SKU-[0-9]{3}` ràng buộc định dạng để từ chối tham số không hợp lệ ngay ở service. Đây là quy tắc **chỉ dành cho dữ liệu mẫu**, không phải chuẩn SKU phổ quát.
- SKU hợp lệ nhưng không có dữ liệu trả `found=false`, thể hiện một kết quả nghiệp vụ bình thường.
- SKU không đúng định dạng gây `IllegalArgumentException`, để lớp tích hợp có thể xử lý riêng như lỗi đầu vào.
- SKU-102 tồn kho bằng 0 nhưng vẫn trả `found=true`; điều này giúp trợ lý không nhầm “hết hàng” thành “không có sản phẩm”.

**Không đặt logic tra cứu trực tiếp vào lớp MCP.** Nhờ giữ nghiệp vụ trong `ProductCatalogService`, cùng chức năng có thể được gọi từ REST controller, batch job hoặc MCP tool mà vẫn thống nhất quy tắc đầu vào.

## 5. Công bố service thành MCP tool

### 5.1. Định nghĩa tool với `@Tool`

Tạo `CatalogTools.java`:

```java
package dev.example.catalog;

import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class CatalogTools {

    private final ProductCatalogService catalogService;

    public CatalogTools(ProductCatalogService catalogService) {
        this.catalogService = catalogService;
    }

    @Tool(
            name = "lookup_product",
            description = "Tra cứu tên, giá VND và số lượng tồn kho "
                    + "của một sản phẩm mẫu theo mã SKU")
    public ProductLookupResult lookupProduct(
            @ToolParam(
                    description = "Mã sản phẩm dạng SKU-xxx, ví dụ SKU-101")
            String sku) {
        return catalogService.findBySku(sku);
    }
}
```

Trong ví dụ này:

| Thành phần | Ý nghĩa |
|---|---|
| `name = "lookup_product"` | Tên MCP tool mà client khám phá và gọi; nên ổn định giữa các phiên bản |
| `description` của `@Tool` | Giúp ứng dụng AI hiểu công dụng và phạm vi tool |
| `@ToolParam` | Mô tả ý nghĩa tham số, hỗ trợ tạo schema công cụ |
| `String sku` | Dữ liệu người gọi cung cấp, phải được xác minh ở service |
| `ProductLookupResult` | Kết quả nghiệp vụ có cấu trúc, dễ kiểm tra và diễn giải |

Mô tả tool nên đủ cụ thể để mô hình chọn đúng chức năng. Một mô tả mơ hồ như “Lấy dữ liệu” không cho biết tham số hay trường hợp sử dụng. Mô tả rõ cũng **không thay thế xác thực hoặc kiểm tra dữ liệu ở server**.

### 5.2. Đăng ký `ToolCallbackProvider`

Tạo `McpToolConfiguration.java`:

```java
package dev.example.catalog;

import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class McpToolConfiguration {

    @Bean
    ToolCallbackProvider catalogToolCallbacks(CatalogTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

Chỉ thêm `@Tool` vào method Java chưa đủ để bảo đảm starter MCP Server nhìn thấy nó. **`ToolCallbackProvider`** là cầu nối công bố các method được đánh dấu `@Tool` cho cơ chế tool callback và MCP Server theo quy ước tích hợp của Spring AI.

Ứng dụng này chỉ công bố một `lookup_product`. Khi cần thêm tool, hãy đánh giá kỹ công cụ nào nên được công bố; không tự động đưa toàn bộ service, repository và method nội bộ lên MCP.

### 5.3. Khởi động Spring Boot application

Tạo `CatalogMcpApplication.java`:

```java
package dev.example.catalog;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogMcpApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogMcpApplication.class, args);
    }
}
```

Không cần tự viết vòng lặp đọc stdin hoặc `ObjectMapper` để parse JSON-RPC. Khi dependency và cấu hình được chọn đúng phiên bản, MCP Server starter cùng MCP SDK chịu trách nhiệm transport, initialize, khám phá tool và điều phối lời gọi từ MCP Client.

## 6. Bật STDIO và giữ stdout sạch

### 6.1. Cấu hình `application.yml`

Tạo `src/main/resources/application.yml`:

```yaml
spring:
  application:
    name: product-catalog-mcp
  main:
    web-application-type: none
    banner-mode: off
    log-startup-info: false
  ai:
    mcp:
      server:
        name: product-catalog
        version: 1.0.0
        type: SYNC
        stdio: true

# Cấu hình tối thiểu để log mặc định không làm bẩn stdout.
# Ở ứng dụng thực tế, chuyển log sang stderr hoặc hệ thống log riêng.
logging:
  level:
    root: OFF
```

Giải thích:

- `web-application-type: none` tránh khởi tạo web server không cần thiết.
- `banner-mode: off` và `log-startup-info: false` tránh các dòng startup thông thường chen vào luồng JSON-RPC.
- `spring.ai.mcp.server.stdio: true` chọn transport dùng stdin/stdout trên nhánh Spring AI hỗ trợ property này.
- `type: SYNC` phù hợp với phương thức `findBySku` trả kết quả ngay; không phải khai báo SSE hay HTTP.
- `logging.level.root: OFF` chỉ là cách **đơn giản hóa demo** để tránh log console ghi stdout. Production nên cấu hình Logback/Log4j ghi stderr hoặc file riêng và giữ đủ log để điều tra lỗi.

**Kiểm tra tài liệu đúng phiên bản**: tên property `stdio`, `type`, starter và hành vi ghi log có thể thay đổi khi nâng cấp Spring AI. Nếu dự án đang dùng nhánh khác, xác nhận những thuộc tính đó từ tài liệu của nhánh đang khóa trước khi chạy.

### 6.2. Build và chạy đúng chế độ tiến trình

Tại thư mục dự án thực hành, có thể dùng:

```bash
java -version
mvn -version
mvn -DskipTests package
java -jar target/product-catalog-mcp-0.0.1-SNAPSHOT.jar
```

Với transport `stdio`, thao tác `java -jar` sẽ đưa tiến trình vào trạng thái chờ nhận thông điệp trên stdin. **Không kỳ vọng trang web xuất hiện ở `localhost:8080`**, vì server không dùng HTTP. Nếu chạy trực tiếp từ terminal mà không có MCP Client cấp dữ liệu đầu vào, ứng dụng có thể chờ hoặc kết thúc khi stdin đóng, tùy implementation của SDK và môi trường terminal.

Nên để MCP Host hoặc MCP Client **khởi chạy và quản lý tiến trình server** thông qua `command` và `args`. Bằng cách đó, host sở hữu stdin/stdout và có thể dừng server khi không dùng nữa.

### 6.3. Những thứ không được ghi vào stdout

Ví dụ dưới đây là **mã sai cần tránh** trong server STDIO:

```java
// Tránh: làm bẩn luồng giao thức
System.out.println("ProductCatalogService started!");
```

Nếu phải in log thủ công cho bài thử, có thể dùng `System.err.println(...)` hoặc tốt hơn là cấu hình framework logging ghi stderr. Tránh in bí mật, toàn bộ tham số người dùng và nội dung nghiệp vụ nhạy cảm vào log.

## 7. Khám phá và gọi tool từ MCP Client

### 7.1. Khởi chạy server bằng một MCP Host

Phần lớn MCP Host hỗ trợ khai báo lệnh chạy server STDIO. Một cấu hình minh họa ở dạng JSON:

```json
{
  "mcpServers": {
    "product-catalog": {
      "command": "java",
      "args": [
        "-jar",
        "/absolute/path/product-catalog-mcp-0.0.1-SNAPSHOT.jar"
      ]
    }
  }
}
```

Tên key cấu hình có thể khác theo MCP Host; kiểm tra tài liệu của host đang dùng. Đường dẫn trên là **placeholder**, phải thay bằng đường dẫn tuyệt đối của file JAR đã build. Trên Windows, sử dụng đường dẫn đúng kiểu của máy hoặc dấu `/` theo quy tắc phần mềm host; nếu `java` không có trong `PATH`, cung cấp đường dẫn đầy đủ tới `java.exe`.

Sau khi host khởi chạy process, luồng trao đổi diễn ra theo thứ tự:

1. Client gửi `initialize` và kiểm tra capability server.
2. Client gửi `notifications/initialized` để hoàn thành giai đoạn khởi tạo.
3. Client gọi `tools/list` để đọc tên, mô tả và input schema của `lookup_product`.
4. Client gọi `tools/call` với `name = "lookup_product"` và `arguments.sku = "SKU-101"`.
5. Server chuyển dữ liệu vào method Java; service tra cứu và trả `ProductLookupResult`.
6. Client nhận JSON-RPC response chứa kết quả tool rồi chuyển cho host hoặc `ChatClient` khi cần.

```mermaid
sequenceDiagram
    autonumber
    participant H as MCP Client/Host
    participant P as Java MCP Server (stdio)
    participant T as CatalogTools
    participant S as ProductCatalogService
    H->>P: initialize (JSON-RPC qua stdin)
    P-->>H: capabilities (JSON-RPC qua stdout)
    H->>P: notifications/initialized
    H->>P: tools/list
    P-->>H: lookup_product + input schema
    H->>P: tools/call lookup_product(SKU-101)
    P->>T: lookupProduct("SKU-101")
    T->>S: findBySku("SKU-101")
    S-->>T: found=true, priceVnd, quantity
    T-->>P: ProductLookupResult
    P-->>H: JSON-RPC result
```

### 7.2. Gọi tool qua MCP protocol

Một thông điệp JSON-RPC yêu cầu gọi công cụ có dạng:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_product",
    "arguments": {
      "sku": "SKU-101"
    }
  }
}
```

Đây chỉ là **body thông điệp**. Khi dùng STDIO, SDK MCP xử lý việc gửi/nhận theo định dạng transport; client phải initialize trước và phân biệt `id` của request với kết quả. Không cần tự viết HTTP POST và không có endpoint `/mcp` ở ví dụ này.

Phản hồi MCP điển hình có `id` tương ứng và kết quả `tools/call` nằm trong `result.content`, có thể được biểu diễn thành text JSON tùy SDK:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "{\"sku\":\"SKU-101\",\"found\":true,\"name\":\"Bàn phím cơ\",\"priceVnd\":1290000,\"availableQuantity\":12,\"message\":\"Tìm thấy sản phẩm\"}"
      }
    ],
    "isError": false
  }
}
```

Đây là **kết quả minh họa**, không phải cam kết byte-for-byte của mọi phiên bản Spring AI MCP. Trường hợp dùng structured content hoặc một phương thức serialize khác sẽ tạo cách biểu diễn khác; hãy xác minh bằng MCP Client thực tế.

### 7.3. Kết nối từ ứng dụng Spring AI MCP Client

Nếu muốn thử server bằng một Spring Boot host riêng, dùng starter MCP Client của nhánh Spring AI tương ứng, ví dụ `org.springframework.ai:spring-ai-starter-mcp-client`, và cấu hình kết nối STDIO:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            product-catalog:
              command: java
              args:
                - -jar
                - /absolute/path/product-catalog-mcp-0.0.1-SNAPSHOT.jar
```

Ví dụ YAML trên thể hiện **cách host khởi chạy process**, không phải cấu hình đặt trong ứng dụng MCP Server. Đảm bảo client và server dùng cùng kiểu transport STDIO, JDK chạy được JAR, working directory và quyền đọc file phù hợp. Nếu phiên bản Spring AI có cách khai báo khác, hãy dùng reference docs của phiên bản đó.

Khi MCP Client đăng ký tool callback với `ChatClient`, mô hình có thể chọn `lookup_product` để trả lời “Giá và tồn kho SKU-101 là bao nhiêu?”. Ứng dụng vẫn cần cấu hình model starter, credentials, quyền truy cập và cách xử lý lỗi. Tool được tìm thấy qua MCP **không tự động có quyền truy cập mọi dữ liệu**.

## 8. Kiểm thử các tình huống dữ liệu và giao thức

### 8.1. Kết quả nghiệp vụ mong đợi

| Tham số `sku` | Kết quả từ service | Ý nghĩa |
|---|---|---|
| `SKU-101` | `found=true`, giá `1290000`, tồn `12` | Sản phẩm tồn tại và còn hàng |
| `sku-102` | `found=true`, giá `450000`, tồn `0` | Được chuẩn hóa thành `SKU-102`; sản phẩm có tồn kho bằng 0 |
| `SKU-999` | `found=false`, thông báo không tìm thấy | SKU đúng định dạng nhưng không có trong dữ liệu mẫu |
| `ABC` | `IllegalArgumentException` | Sai định dạng; đầu vào cần được từ chối |
| `""` hoặc thiếu `sku` | Lỗi tham số hoặc lỗi validate | Không gọi tra cứu như một SKU hợp lệ |

**Phân biệt hai loại lỗi:** `found=false` là **kết quả tra cứu hợp lệ**; lỗi schema hoặc `IllegalArgumentException` là **lỗi đầu vào/thực thi tool**. SDK có thể chuyển lỗi thành JSON-RPC error hoặc kết quả tool mang `isError=true`, tùy nơi lỗi xảy ra và cách xử lý. Client cần dựa vào kết quả thực nhận được, không đoán cấu trúc lỗi.

### 8.2. Kiểm tra khám phá tool

Sau khi MCP Host kết nối:

1. Xác minh `tools/list` chứa đúng `lookup_product` với một tham số chuỗi `sku`.
2. Xác minh mô tả tool giúp phân biệt tra cứu sản phẩm với các tool khác.
3. Gọi thử SKU tồn tại, SKU không tồn tại và SKU sai định dạng.
4. Kiểm tra số lần `ProductCatalogService.findBySku` thực sự được gọi để bảo đảm luồng đi qua service.
5. Kiểm tra output chuẩn của process không chứa banner hay dòng log lẫn vào JSON-RPC.

Có thể dùng MCP Inspector hoặc một MCP Host đã hỗ trợ STDIO để kiểm tra các bước này. Tránh kết luận rằng tool hoạt động chỉ vì tiến trình Java đã khởi động; phải xác minh cả **discovery** và **tool invocation**.

### 8.3. Kiểm tra lỗi tiến trình và runtime

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `java: command not found` | Host không tìm được JDK/JRE trong PATH | Dùng đường dẫn Java đầy đủ hoặc điều chỉnh môi trường host |
| `Unable to access jarfile` | `args` dùng đường dẫn tương đối/sai file | Dùng đường dẫn tuyệt đối tới JAR đã build |
| `UnsupportedClassVersionError` | JDK chạy server cũ hơn bytecode build | Kiểm tra target Java, JDK build và runtime |
| Client báo lỗi parse JSON | Spring Boot banner, log hoặc `println` trên stdout | Chuyển log sang stderr và giữ stdout dành riêng cho MCP |
| `tools/list` không có `lookup_product` | Chưa đăng ký `ToolCallbackProvider`, scan package sai hoặc starter không phù hợp | Kiểm tra bean, package và cấu hình Spring AI MCP Server |
| `tools/call` trả lỗi tham số | Tên tool sai, thiếu `sku` hoặc input schema không đúng | Đối chiếu `tools/list` và dữ liệu gọi |
| Client đóng kết nối | Process crash, stdin bị đóng hoặc host dừng server | Kiểm tra stderr, exit code, quy trình lifecycle và retry có giới hạn |
| Tool trả kết quả khác dữ liệu mong đợi | Service đổi dữ liệu hoặc logic chuẩn hóa sai | Kiểm tra service độc lập trước, rồi kiểm tra tool mapping |

Nếu luồng giao thức bị mất sau khi gọi tool ghi, **không tự retry bừa** vì thao tác phía server có thể đã thực hiện. Trong bài này, `lookup_product` chỉ đọc nên dễ kiểm thử hơn; với tool ghi, cần kiểm soát idempotency và trạng thái giao dịch.

## 9. Bảo mật và mở rộng từ dữ liệu mẫu sang dữ liệu thật

### 9.1. STDIO không tự cấp quyền truy cập dữ liệu

Vì server là tiến trình cục bộ do host khởi chạy, nó thường chạy với quyền của tài khoản hệ điều hành đó và có thể thừa hưởng các biến môi trường. Điều này có ba hệ quả:

- Không lưu token, khóa API hoặc mật khẩu trực tiếp vào mô tả tool hay mã nguồn.
- Không cấp cho tiến trình quyền đọc toàn bộ thư mục hoặc cơ sở dữ liệu khi chỉ cần tra cứu danh mục sản phẩm.
- Nếu cùng một host phục vụ nhiều người dùng, service phải kiểm tra rõ **dữ liệu của ai được phép trả về**; một tham số như `userId` do LLM tự đưa vào không phải bằng chứng xác thực.

Dữ liệu mẫu trong `Map` không có thông tin nhạy cảm. Khi đổi sang đơn hàng hoặc hồ sơ khách hàng, cần thêm lớp xác thực/phân quyền tại service và truyền ngữ cảnh danh tính theo cơ chế đáng tin cậy. Đừng dựa vào việc tiến trình “đã chạy cục bộ” để bỏ qua kiểm tra quyền.

### 9.2. Khi chuyển sang cơ sở dữ liệu thật

Có thể thay `Map` trong `ProductCatalogService` bằng Spring Data Repository mà giữ nguyên hợp đồng MCP bên ngoài:

```java
// Minh họa định hướng; ProductRepository và ProductEntity do dự án định nghĩa.
public ProductLookupResult findBySku(String rawSku) {
    String sku = normalizeAndValidate(rawSku);
    return productRepository.findBySku(sku)
            .map(this::toLookupResult)
            .orElseGet(() -> new ProductLookupResult(
                    sku, false, null, null, null, "Không tìm thấy sản phẩm"));
}
```

Ở đoạn minh họa trên, `normalizeAndValidate`, `productRepository` và `toLookupResult` là các thành phần cần được triển khai thêm; không thể dán riêng đoạn này thay cho service đầy đủ ở mục 4 rồi kỳ vọng biên dịch ngay. Mục đích là cho thấy **lớp tool không cần thay đổi** nếu hợp đồng tra cứu giữ ổn định.

Với API hoặc database thật, bổ sung timeout, giới hạn lượng dữ liệu trả về, bộ lọc trường nhạy cảm, kiểm soát truy cập, xử lý lỗi và quan sát theo tool. Kết quả từ resource hoặc tool có thể chứa nội dung không đáng tin; host không được coi dữ liệu trả về là chỉ thị có quyền cao hơn quy tắc hệ thống.

## 10. Bài tập tự thực hiện và tiêu chí đạt

Thực hiện từng yêu cầu theo thứ tự:

1. Tạo dự án `product-catalog-mcp` theo cấu trúc đã nêu; cấu hình STDIO và không sử dụng web server.
2. Tạo ba sản phẩm mẫu trong `ProductCatalogService`, với ít nhất một sản phẩm tồn kho `0`.
3. Tạo `lookup_product` bằng `@Tool`, đăng ký `MethodToolCallbackProvider`.
4. Build JAR và cho MCP Host hoặc Spring AI MCP Client khởi chạy qua `java -jar`.
5. Gọi `tools/list` và xác nhận tool có mô tả, schema đầu vào đúng.
6. Gọi `lookup_product` với `SKU-101`, `SKU-999`, `ABC`; ghi lại kết quả hoặc lỗi thực nhận được.
7. Thêm tạm một log bằng `System.out.println`, quan sát lỗi protocol, sau đó bỏ log và đặt kênh logging thích hợp.
8. Nếu có ứng dụng `ChatClient`, thử câu hỏi “Sản phẩm SKU-102 còn hàng không?”; xác minh trợ lý trả lời dựa trên `availableQuantity=0`, không suy đoán.

| Tiêu chí | Đạt khi… |
|---|---|
| Spring service hoạt động | SKU hợp lệ tìm được dữ liệu chính xác; đầu vào sai bị từ chối |
| MCP tool đăng ký đúng | `tools/list` hiển thị `lookup_product` và schema có `sku` |
| STDIO hoạt động | Client initialize, gọi tool và nhận JSON-RPC response mà không lỗi parse |
| Tách lớp rõ ràng | Method `@Tool` chỉ điều phối đến service, không tự giữ toàn bộ dữ liệu |
| Xử lý kết quả đúng | Phân biệt `found=false`, tồn kho `0` và lỗi tham số |
| Bảo vệ transport | Không có banner/log/`println` chen vào stdout |
| Có thể mở rộng | Thay kho dữ liệu không buộc đổi tên tool và đầu ra công khai |

**Kết luận thực hành:** Tạo được một MCP Server qua STDIO không chỉ là bật `spring.ai.mcp.server.stdio`. Phần cốt lõi là thiết kế một Spring service có nghiệp vụ rõ ràng, công bố một tool với schema dễ hiểu, đăng ký `ToolCallbackProvider`, rồi xác minh thông điệp qua MCP Client. Khi các bước đó hoạt động, ứng dụng AI có thể truy cập cùng chức năng qua hợp đồng MCP thống nhất, và bạn đã có nền tảng để tích hợp `ChatClient`, chọn transport phù hợp, kiểm soát quyền cũng như kiểm thử các tình huống lỗi khi gọi công cụ.
