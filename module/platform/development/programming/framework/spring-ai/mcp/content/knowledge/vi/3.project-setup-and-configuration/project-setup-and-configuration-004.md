# Chọn starter cho STDIO, WebMVC và WebFlux

## 1. Mục tiêu và bối cảnh

Khi bắt đầu dự án **SPRING_AI_MCP**, lựa chọn starter quyết định ứng dụng sẽ đóng vai **MCP Server** hay **MCP Client**, chạy cục bộ qua **STDIO** hay cung cấp/gọi MCP qua **HTTP**, và dùng nền tảng web **Spring MVC** hay **Spring WebFlux**. Lựa chọn này ảnh hưởng trực tiếp đến dependency, vòng đời tiến trình, cách triển khai, bảo mật và cách kiểm thử.

Model Context Protocol (MCP) giúp ứng dụng AI truy cập **tools** (công cụ), **resources** (tài nguyên) và **prompts** (mẫu lời nhắc) thông qua hợp đồng chung. Spring AI cung cấp các starter và cầu nối để xây dựng Server, kết nối Client và đưa các MCP tools vào `ChatClient`. Trước khi viết mã, cần phân biệt ba khái niệm:

- **Vai trò**: ứng dụng **cung cấp** công cụ/tài nguyên/prompt (Server) hay **sử dụng** chúng (Client, nằm trong Host)?
- **Transport**: thông điệp MCP được gửi bằng `stdio` của tiến trình cục bộ hay qua HTTP?
- **Web stack**: nếu triển khai HTTP Server, ứng dụng dùng servlet **Spring MVC (WebMVC)** hay reactive **Spring WebFlux**?

Ba khái niệm này liên quan nhưng không đồng nghĩa. **WebMVC và WebFlux là lựa chọn nền tảng HTTP phía Spring**, còn **STDIO là lựa chọn transport**. Một MCP Server dùng WebMVC vẫn nói giao thức MCP giống Server dùng WebFlux; khác biệt chính nằm ở runtime, tích hợp HTTP và đặc điểm vận hành.

Sau bài này, bạn có thể chọn starter theo yêu cầu triển khai, nhận diện starter tương ứng cho Server và Client, cấu hình tối thiểu, đăng ký một công cụ minh họa, và kiểm thử luồng gọi công cụ với các lỗi cấu hình phổ biến.

## 2. Bảng lựa chọn starter theo mục đích

Với các bản **Spring AI 1.x** có nhóm starter MCP theo cách tổ chức phổ biến, tên artifact thường gặp là:

| Vai trò | Cách kết nối / nền tảng | Starter cần cân nhắc | Khi nào nên chọn |
| --- | --- | --- | --- |
| **MCP Server** | **STDIO** | `spring-ai-starter-mcp-server` | Tool chạy trong tiến trình được Host khởi động, ví dụ công cụ máy cá nhân hoặc CLI. |
| **MCP Server** | **WebMVC** (Servlet HTTP) | `spring-ai-starter-mcp-server-webmvc` | Dịch vụ Spring Boot đã dùng Spring MVC hoặc tích hợp thư viện, security, servlet filter và hạ tầng web kiểu blocking. |
| **MCP Server** | **WebFlux** (Reactive HTTP) | `spring-ai-starter-mcp-server-webflux` | Dịch vụ dựa trên WebFlux, có pipeline reactive/streaming và muốn duy trì cùng web stack. |
| **MCP Client** | **STDIO**, hoặc các transport mà starter của release hỗ trợ | `spring-ai-starter-mcp-client` | Host kết nối đến MCP Server cục bộ theo cấu hình tiến trình. |
| **MCP Client** | **HTTP qua WebFlux/WebClient** | `spring-ai-starter-mcp-client-webflux` | Host cần kết nối MCP Server từ xa qua HTTP với transport được release hỗ trợ. |

Tên và tính năng transport của từng starter có thể thay đổi giữa các bản Spring AI hoặc SDK MCP. Trước khi thêm dependency, cần đối chiếu **tài liệu đúng phiên bản Spring AI** với bộ Spring Boot đã chọn, đặc biệt đối với **Streamable HTTP** và **SSE đời cũ**. Bảng này là điểm xuất phát để chọn vai trò và loại starter; nó không có nghĩa mọi release đều có cùng tập property hoặc cùng hành vi mặc định.

**Không nên thêm cả ba starter MCP Server vào một ứng dụng chỉ để “hỗ trợ hết”.** Trước hết chọn một mô hình chạy và một web stack rõ ràng; chỉ triển khai đa transport nếu có yêu cầu và phiên bản thư viện hỗ trợ cấu hình đó một cách tường minh.

### Sơ đồ ra quyết định

```mermaid
flowchart TD
    A[Bạn đang xây dựng gì?] --> B{Ứng dụng cung cấp hay sử dụng MCP?}
    B -->|Cung cấp khả năng| C{Server chạy ở đâu?}
    B -->|Sử dụng khả năng| D{Kết nối tới đâu?}
    C -->|Tiến trình local do Host mở| E[Server starter: mcp-server - STDIO]
    C -->|Dịch vụ HTTP| F{Ứng dụng dùng web stack nào?}
    F -->|Spring MVC / Servlet| G[Server starter: mcp-server-webmvc]
    F -->|Spring WebFlux| H[Server starter: mcp-server-webflux]
    D -->|Server local qua stdio| I[Client starter: mcp-client]
    D -->|Server từ xa qua HTTP| J[Client starter phù hợp HTTP, thường là mcp-client-webflux]
```

Ví dụ: một IDE muốn khởi chạy công cụ đọc repository cục bộ sẽ ưu tiên **STDIO Server**. Một hệ thống chatbot nội bộ cần truy vấn dịch vụ danh mục hàng hóa qua HTTP và dịch vụ đó đã viết bằng `spring-boot-starter-web` sẽ ưu tiên **WebMVC Server**. Nếu dịch vụ dùng `spring-boot-starter-webflux` và pipeline `Mono`/`Flux`, hãy cân nhắc **WebFlux Server**.

## 3. Chuẩn bị dependency và phiên bản

### 3.1. Đồng bộ phiên bản Spring AI qua BOM

Với Maven, nên quản lý các dependency Spring AI bằng BOM của **cùng một release**. Ví dụ cấu trúc rút gọn của `pom.xml`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

Giá trị `REPLACE_WITH_COMPATIBLE_SPRING_AI_VERSION` là **placeholder**: phải thay bằng một phiên bản Spring AI có thật, tương thích với phiên bản Spring Boot của dự án. Khi dùng Spring Boot parent hoặc BOM khác, cần giữ một hệ thống quản lý version nhất quán. Không lấy ví dụ này làm bản `pom.xml` hoàn chỉnh vì nó không chứa các phần cơ bản của một dự án Maven.

Sau khi thiết lập BOM, chọn **một** trong ba dependency MCP Server sau theo đúng kịch bản:

**STDIO Server**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

**WebMVC Server**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webmvc</artifactId>
</dependency>
```

**WebFlux Server**

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server-webflux</artifactId>
</dependency>
```

Đối với ứng dụng **Host** kết nối đến MCP Server, chọn dependency theo transport phía Client:

```xml
<!-- Host kết nối server cục bộ qua STDIO -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client</artifactId>
</dependency>
```

Hoặc, nếu release đang dùng cung cấp HTTP transport qua WebFlux starter:

```xml
<!-- Host kết nối MCP Server HTTP -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-client-webflux</artifactId>
</dependency>
```

Các dependency cho model (`spring-ai-starter-model-...`), bảo mật, persistence, logging hay web API của Host là lựa chọn **riêng**; MCP starter tự nó không cung cấp một LLM để `ChatClient` suy luận. Những starter web có thể mang theo dependency transitively: phải xem dependency tree và kiểm tra runtime thực tế, thay vì tự thêm `spring-boot-starter-web` và `spring-boot-starter-webflux` một cách tùy tiện.

### 3.2. Vì sao phải cẩn trọng khi trộn WebMVC và WebFlux?

Spring MVC sử dụng hạ tầng servlet; Spring WebFlux dùng mô hình reactive. Spring Boot có cơ chế tự xác định kiểu ứng dụng web dựa trên classpath và cấu hình. Khi cả Spring MVC và WebFlux cùng hiện diện, **không thể chỉ nhìn tên MCP starter rồi kết luận ứng dụng sẽ chạy reactive**. Cần xác nhận application type, transport bean thực sự được tạo và các endpoint được công bố.

Nguyên tắc chọn:

- **Ứng dụng hiện có dùng Spring MVC**: ưu tiên MCP Server **WebMVC**, nhất là khi business layer dùng JDBC/JPA và API blocking.
- **Ứng dụng hiện có dùng Spring WebFlux**: ưu tiên MCP Server **WebFlux**, nhất là khi business layer và I/O cũng reactive.
- **Không cần HTTP, công cụ chạy cùng máy Host**: ưu tiên MCP Server **STDIO**.

WebFlux không tự biến một lời gọi database blocking thành non-blocking. Nếu tool chặn luồng quá lâu, phải thiết kế cách thực thi phù hợp, thay vì giả định chỉ đổi starter là giải quyết được vấn đề hiệu năng.

## 4. Kịch bản A: MCP Server chạy qua STDIO

### 4.1. Mô hình chạy

Với STDIO, Host tạo hoặc quản lý một **tiến trình MCP Server cục bộ** rồi trao đổi thông điệp giao thức qua `stdin` và `stdout`. Trường hợp này không cần mở cổng HTTP.

```mermaid
sequenceDiagram
    participant H as Host / MCP Client
    participant P as Tiến trình Spring Boot MCP Server
    participant T as Tool nghiệp vụ
    H->>P: Khởi chạy java -jar ...
    H->>P: initialize qua stdin
    P-->>H: initialize result qua stdout
    H->>P: notifications/initialized
    H->>P: tools/list
    P-->>H: Danh sách công cụ
    H->>P: tools/call
    P->>T: Thực thi logic
    T-->>P: Kết quả
    P-->>H: tools/call result
```

Lưu ý: STDIO MCP truyền **thông điệp giao thức qua stdout**. Những dòng log tự do, banner khởi động hoặc `System.out.println` từ mã ứng dụng có thể phá hỏng luồng thông điệp. Vì thế, cấu hình log và banner là phần bắt buộc của thiết kế.

### 4.2. Cấu hình minh họa

Với Server dùng `spring-ai-starter-mcp-server`, cấu hình YAML có thể trông như sau trong phiên bản Spring AI hỗ trợ các khóa tương ứng:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: local-catalog-mcp
        version: 1.0.0
        stdio: true
```

Cấu hình `web-application-type: none` ngăn việc mở một HTTP server không cần thiết. `banner-mode: "off"` giảm đầu ra phụ trên console. **Chừng đó chưa bảo đảm stdout sạch**: cần chuyển console logging sang `stderr` bằng cấu hình logging thích hợp, hoặc vô hiệu hóa đầu ra console khi chạy trong môi trường yêu cầu STDIO thuần. Tránh mọi `print` vào stdout từ tool, thư viện và startup hook.

Một Host kết nối đến Server cục bộ có thể cấu hình MCP Client theo tên lệnh và đối số:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            localCatalog:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/local-catalog-server.jar"
```

Đường dẫn JAR chỉ là ví dụ. Host phải có quyền thực thi và tìm được file ở **máy đang chạy Host**. Nếu `command` không được tìm thấy, JAR không tồn tại hoặc tiến trình thoát khi khởi tạo, MCP Client không thể hoàn tất handshake.

### 4.3. Khi nào STDIO là lựa chọn kém phù hợp?

STDIO phù hợp cho công cụ local, nhưng không thuận tiện nếu cần một MCP Server dùng chung qua mạng, autoscale độc lập hoặc phục vụ đồng thời nhiều Host ở các máy khác nhau. Khi đó nên đánh giá HTTP Server và cấu hình xác thực/ủy quyền phù hợp.

Với STDIO, quyền của tiến trình Server thường dựa vào tài khoản hệ điều hành và môi trường mà Host cấp. Vì vậy cần giới hạn phạm vi filesystem, credential, network và quyền truy cập dữ liệu mà tiến trình được phép sử dụng.

## 5. Kịch bản B: MCP Server WebMVC

### 5.1. Khi nào chọn WebMVC?

`spring-ai-starter-mcp-server-webmvc` dành cho ứng dụng MCP Server chạy trên nền **Spring MVC/Servlet**. Đây thường là lựa chọn trực tiếp khi dịch vụ đã sử dụng MVC controller, Spring Security filter chain, các integration với JDBC/JPA hoặc thư viện blocking.

Sơ đồ triển khai:

```text
Host / MCP Client --HTTP--> reverse proxy (tùy chọn)
                            |
                            v
                   Spring Boot WebMVC
                            |
                     MCP HTTP endpoint
                            |
                   ToolCallback / Service
                            |
                      Database / API
```

MCP endpoint do starter cung cấp có thể hỗ trợ transport HTTP tương ứng với release, chẳng hạn **Streamable HTTP** hoặc **SSE kiểu cũ**. Tên đường dẫn endpoint và cơ chế session phụ thuộc phiên bản/cấu hình Server; **không suy luận endpoint bằng cách lấy tên tool ghép vào URL**. Các lời gọi như `tools/list` hay `tools/call` vẫn là phương thức MCP bên trong hợp đồng giao thức.

### 5.2. Cấu hình WebMVC minh họa

```yaml
server:
  port: 8080

spring:
  ai:
    mcp:
      server:
        name: catalog-webmvc-mcp
        version: 1.0.0
        protocol: STREAMABLE
```

Giá trị `protocol: STREAMABLE` là ví dụ cho **những release có thuộc tính chọn HTTP protocol như vậy**. Nếu release đang dùng có thuộc tính khác hoặc mặc định khác, điều chỉnh theo reference của release. Không sao chép cấu hình này sang các bản SDK cũ mà chưa kiểm tra; một số bản chỉ hỗ trợ SSE hoặc có cấu hình endpoint khác.

Dịch vụ thực tế cần bổ sung xác thực, HTTPS, phân quyền tool và các giới hạn lưu lượng phù hợp. Với proxy/load balancer, kiểm tra buffering, timeout và header liên quan đến streaming/session để kết nối MCP không bị ngắt bất ngờ.

### 5.3. Lỗi dễ gặp với WebMVC

- Thêm MCP Server starter đúng nhưng ứng dụng không chạy dưới servlet web stack mong đợi.
- Nhầm cổng của ứng dụng với URL MCP endpoint thực tế.
- Client và Server dùng transport HTTP không tương thích (ví dụ một bên chỉ cấu hình SSE cũ, bên kia chỉ Streamable HTTP).
- Spring Security hoặc proxy chặn request khởi tạo nhưng log chỉ cho thấy HTTP 401/403/404.
- Tool đã được đăng ký nhưng danh sách `tools/list` bị rỗng do bean cung cấp callback chưa được tạo hoặc chưa được starter nhận diện.

Khi gặp lỗi, hãy kiểm tra **transport và khởi tạo MCP trước**, sau đó mới kiểm tra tool nghiệp vụ.

## 6. Kịch bản C: MCP Server WebFlux

### 6.1. Khi nào chọn WebFlux?

`spring-ai-starter-mcp-server-webflux` dành cho MCP Server sử dụng **Spring WebFlux**. Nó phù hợp khi dự án có web stack reactive, nhiều lời gọi I/O bất đồng bộ hoặc nhu cầu streaming phù hợp với mô hình WebFlux.

Mô hình này **không bắt buộc** chỉ vì giao thức MCP có thể truyền nội dung theo luồng. WebMVC vẫn có thể cung cấp các hình thức streaming HTTP mà starter và phiên bản hỗ trợ. Chọn WebFlux vì kiến trúc ứng dụng, tài nguyên vận hành và các thư viện nghiệp vụ phù hợp reactive.

### 6.2. Cấu hình WebFlux minh họa

Với dependency `spring-ai-starter-mcp-server-webflux`, một cấu hình Server cùng ý tưởng như WebMVC là:

```yaml
server:
  port: 8081

spring:
  ai:
    mcp:
      server:
        name: catalog-webflux-mcp
        version: 1.0.0
        protocol: STREAMABLE
```

Cũng như WebMVC, tên thuộc tính protocol và hình dạng endpoint phải được đối chiếu với phiên bản Spring AI đang dùng.

Nếu code nghiệp vụ dựa vào `Mono`/`Flux`, cần tuân thủ hợp đồng loại callback và dạng **SYNC/ASYNC** mà phiên bản MCP Server hỗ trợ. **Transport WebFlux** và **kiểu Server SYNC/ASYNC** là hai chiều cấu hình khác nhau: đừng giả định chúng luôn đồng nhất. Không gọi blocking JPA/JDBC trực tiếp trên event loop; nếu buộc phải dùng, cần tổ chức việc thực thi để tránh chặn luồng xử lý reactive.

### 6.3. WebMVC hay WebFlux khi cả hai đều chạy HTTP?

| Tiêu chí | WebMVC | WebFlux |
| --- | --- | --- |
| Mô hình ứng dụng | Servlet, thường phù hợp xử lý blocking. | Reactive, event-loop/nonblocking I/O. |
| Hệ sinh thái hiện có | Tích hợp MVC controller, servlet filter, thư viện blocking. | Tích hợp WebFlux handler/filter và reactive pipeline. |
| Kết nối MCP | HTTP transport do starter của release cung cấp. | HTTP transport do starter của release cung cấp. |
| Triển khai | JAR/container dịch vụ HTTP, cổng mạng. | JAR/container dịch vụ HTTP, cổng mạng. |
| Phân quyền | Cần cấu hình Spring Security và kiểm tra quyền tại tool/service. | Cần cấu hình reactive security và kiểm tra quyền tại tool/service. |
| Tình huống ưu tiên | Ứng dụng sẵn có đang chạy Spring MVC. | Ứng dụng sẵn có đang chạy Spring WebFlux. |

Hiệu năng thực tế phụ thuộc số kết nối, loại I/O, tải, cách dùng thread và logic công cụ. Đừng kết luận WebFlux luôn nhanh hơn WebMVC nếu chưa đo theo workload của ứng dụng.

## 7. Đăng ký một MCP tool: phần dùng chung cho các starter Server

Sau khi chọn transport, Server vẫn cần công bố khả năng thực tế. Một cách quen thuộc trong Spring AI là viết phương thức nghiệp vụ với `@Tool`, rồi cung cấp `ToolCallbackProvider` cho cơ chế MCP Server của starter.

Ví dụ Java minh họa:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogMcpToolsConfiguration {

    @Bean
    ToolCallbackProvider catalogToolCallbacks() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new CatalogTools())
                .build();
    }

    static class CatalogTools {

        @Tool(description = "Tra cứu trạng thái sẵn có của một mã sản phẩm")
        public String checkAvailability(String sku) {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku không được rỗng");
            }
            // Minh họa: thay bằng truy vấn nghiệp vụ có phân quyền.
            return "Mã " + sku + " cần được tra cứu ở dịch vụ kho";
        }
    }
}
```

Đoạn mã minh họa **cơ chế đăng ký**, không phải dịch vụ kho hoàn chỉnh: phương thức trả về chuỗi mô phỏng, không truy cập kho thật. Trong hệ thống thực, service phải validate dữ liệu, xác thực quyền caller và trả kết quả chính xác; lỗi phải được chuyển thành kết quả/thông báo phù hợp.

Điểm quan trọng là: `@Tool` và `ToolCallbackProvider` thể hiện **công cụ mà Server có thể công bố**; starter chịu trách nhiệm kết nối phần công cụ này với transport/giao thức MCP. Các class, method và chiến lược auto-configuration phụ thuộc release; kiểm tra cách khai báo bean được tài liệu release đó hỗ trợ.

### Từ tool công bố đến Host ChatClient

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client
    participant S as MCP Server
    participant T as CatalogTools
    U->>H: Mã SP-01 còn hàng không?
    H->>C: ToolCallback gọi checkAvailability
    C->>S: MCP tools/call
    S->>T: checkAvailability("SP-01")
    T-->>S: Kết quả nghiệp vụ
    S-->>C: Kết quả MCP
    C-->>H: Kết quả ToolCallback
    H-->>U: Câu trả lời dựa trên kết quả tool
```

Đối với Host dùng Spring AI `ChatClient`, MCP Client có thể được tích hợp để chuyển những tool đã khám phá thành `ToolCallback` và đăng ký cho `ChatClient`. Model đề xuất lời gọi, còn Host điều phối và MCP Client truyền thông điệp. `ChatClient` của Spring AI và **MCP Client** là hai thành phần khác nhau.

## 8. Cấu hình MCP Client tương ứng với Server HTTP

Một Host kết nối MCP Server ở mạng nội bộ cần chọn starter Client có hỗ trợ transport HTTP mà Server cung cấp. Với các release hỗ trợ **Streamable HTTP** qua `spring-ai-starter-mcp-client-webflux`, cấu hình có thể được tổ chức theo dạng:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            catalog:
              url: "https://mcp.example.internal/mcp"
```

Đây là cấu hình mẫu minh họa, không khẳng định `/mcp` là URL mặc định cho mọi MCP Server. Endpoint đúng phải lấy từ cấu hình hoặc tài liệu Server. Ở các release khác, tên nhóm property hoặc giá trị URL có thể khác; không dùng cấu hình này cho SSE cũ nếu Client yêu cầu cách khai báo riêng.

Với HTTP Client, cần kiểm tra:

1. **Kết nối**: DNS, proxy, TLS, URL/endpoint và transport của Server/Client có tương thích không?
2. **Khởi tạo**: `initialize` có hoàn tất; `protocolVersion` trả về có được hỗ trợ không?
3. **Khám phá khả năng**: Server có công bố `tools`; `tools/list` có trả tool mong đợi không?
4. **Phân quyền**: credential của Host có đủ quyền gọi tool và đọc dữ liệu không?
5. **Vòng đời**: timeout, retry, giới hạn song song, quản lý phiên và ngắt kết nối có hợp lý không?

Không nên chép token truy cập, API key hoặc mật khẩu trực tiếp vào `application.yml` được commit. Sử dụng cơ chế quản lý secret và truyền credential theo mô hình xác thực của transport/Server đang triển khai.

## 9. Cấu hình theo môi trường: local, test và production

| Bối cảnh | Lựa chọn thường hợp lý | Việc cần xác nhận |
| --- | --- | --- |
| Phát triển một công cụ cho desktop agent | STDIO Server, cấu hình command cho Host. | Tiến trình khởi động được, stdout sạch, đường dẫn và quyền OS đúng. |
| Ứng dụng nghiệp vụ Spring MVC có sẵn | WebMVC Server; Host kết nối HTTP. | Spring Boot web stack, HTTP endpoint, Spring Security, proxy, timeout. |
| Dịch vụ reactive có sẵn | WebFlux Server; Host kết nối HTTP. | Pipeline reactive, blocking code, quản lý session/streaming. |
| Kiểm thử tích hợp | Khởi động Server test đúng transport đã chọn. | Handshake, `tools/list`, `tools/call`, lỗi phân quyền. |
| Production chia sẻ Server cho nhiều Host | HTTP Server với bảo mật vận hành phù hợp. | TLS, chính sách auth, phân quyền, quan sát, scaling và bảo vệ endpoint. |

Với STDIO, file và secret của Server nằm trong môi trường **máy Host**. Với HTTP, Server có thể hoạt động như dịch vụ độc lập; vì vậy cần xác định định danh người gọi, giới hạn quyền theo tool, bảo mật giữa các dịch vụ và chính sách giữ session. Không tự suy ra rằng mọi Server trên mạng đều tin cậy chỉ vì nói MCP.

## 10. Kiểm thử lựa chọn starter và xử lý lỗi

Để biết starter đã được chọn đúng, không chỉ kiểm tra rằng ứng dụng Spring Boot “start thành công”. Một MCP Server đúng phải hoàn tất khởi tạo với Client tương thích và cung cấp capability mong đợi.

**Luồng smoke test đề xuất**:

1. Xây dựng ứng dụng với starter đã chọn và cấu hình transport tương ứng.
2. Dùng một MCP Client/Inspector tương thích để kết nối. Đối với STDIO, cho Client khởi chạy tiến trình; đối với HTTP, dùng đúng endpoint và transport.
3. Quan sát trao đổi `initialize` → response có `protocolVersion` và `capabilities` → `notifications/initialized`.
4. Gọi `tools/list`; xác nhận `checkAvailability` xuất hiện với mô tả và schema đầu vào đúng.
5. Gọi `tools/call` với `sku` hợp lệ, rồi thử `sku` rỗng hoặc kiểu dữ liệu sai.
6. Nếu kết nối từ `ChatClient`, kiểm tra model có thể đề xuất tool và nhận kết quả trả về để tổng hợp phản hồi.
7. Kiểm tra tình huống Server không chạy, Client timeout và caller thiếu quyền.

| Hiện tượng | Nguyên nhân cần xem xét | Hướng xác minh |
| --- | --- | --- |
| STDIO Client báo JSON parse error ngay khi khởi chạy | Banner, log hoặc `println` trộn vào stdout. | Kiểm tra stdout chỉ chứa thông điệp MCP; chuyển log sang stderr. |
| Client báo không tìm thấy process/JAR | `command`, `args`, đường dẫn, quyền thực thi sai. | Kiểm tra môi trường và quyền của tiến trình Host. |
| HTTP trả 404 | Sai endpoint hoặc transport chưa được bật. | Đối chiếu route thực tế từ cấu hình Server và tài liệu release. |
| HTTP trả 401/403 | Chưa xác thực hoặc không đủ quyền. | Kiểm tra credential, security chain và quyền của caller. |
| HTTP kết nối nhưng MCP initialize lỗi | Client/Server không tương thích phiên bản, header hoặc transport. | Kiểm tra protocol version và transport được hai phía hỗ trợ. |
| Client thấy tool list trống | Chưa đăng ký tool/provider hoặc capability chưa được công bố. | Kiểm tra bean `ToolCallbackProvider`, cấu hình starter và kết quả `tools/list`. |
| Tool chạy nhưng thao tác không trả kết quả | Tool blocking, timeout, lỗi backend hoặc xử lý exception sai. | Kiểm tra log nghiệp vụ, thời gian thực thi, kết quả `tools/call`. |
| Server WebFlux hoạt động chậm bất thường | Logic blocking chạy trên event loop. | Kiểm tra cách gọi DB/API và scheduler/async boundary. |
| Service chạy servlet dù tưởng là reactive | Dependency WebMVC và WebFlux trộn lẫn. | Kiểm tra classpath, `web-application-type` và bean transport thực tế. |

Lỗi **JSON-RPC** hoặc không tương thích transport cần được phân biệt với lỗi **nghiệp vụ của tool**. Tool có thể trả lỗi thực thi thông qua kết quả `tools/call` có `isError: true`; Server không nên gửi một kết quả thành công giả để che lỗi backend. Đối với thao tác có tác dụng phụ, phải cân nhắc tính **idempotent** trước khi retry.

### Checklist trước khi hoàn thành cấu hình

- [ ] Xác định rõ vai trò **Server** hay **Client**.
- [ ] Chọn **STDIO**, **WebMVC HTTP** hoặc **WebFlux HTTP** theo môi trường vận hành.
- [ ] Xác minh tên starter và property đúng **release Spring AI / MCP SDK** đang dùng.
- [ ] Đồng bộ BOM, kiểm tra classpath và tránh trộn MVC/WebFlux không chủ đích.
- [ ] Kiểm tra `initialize`, `protocolVersion`, `capabilities` và `tools/list`.
- [ ] Đăng ký `ToolCallbackProvider` (khi công bố tools) và kiểm tra input schema.
- [ ] Kiểm tra quyền truy cập, secret, TLS/OS permission tùy transport.
- [ ] Thử ít nhất một lần gọi tool thành công và một trường hợp lỗi có kiểm soát.

## 11. Bài tập lựa chọn starter

**Tình huống 1:** Bạn viết công cụ quản lý ghi chú cho một desktop assistant. Assistant có thể chạy một lệnh `java -jar` và giao tiếp với tiến trình đó qua pipe. Nên chọn starter nào? Vì sao không cần HTTP?

**Tình huống 2:** Doanh nghiệp đã có dịch vụ quản lý đơn hàng dùng Spring Boot MVC, Spring Security và JPA. Muốn chia sẻ công cụ `orders.lookup` cho nhiều Host qua mạng nội bộ. Chọn starter nào và cần chú ý bảo mật gì?

**Tình huống 3:** Nhóm có dịch vụ WebFlux tích hợp API upstream reactive. Muốn mở thêm MCP endpoint qua HTTP. Chọn starter nào, và vì sao phải kiểm tra xem tool có thực sự non-blocking?

**Tình huống 4:** Host đã kết nối được URL MCP nhưng `tools/list` không thấy `orders.lookup`. Đây đã là bằng chứng chắc chắn rằng “chọn sai starter” chưa? Bạn sẽ kiểm tra các bước nào?

**Định hướng trả lời:** (1) `spring-ai-starter-mcp-server` với STDIO, không cần mở cổng; (2) `spring-ai-starter-mcp-server-webmvc` và bảo vệ transport lẫn quyền nghiệp vụ; (3) `spring-ai-starter-mcp-server-webflux`, vì code blocking vẫn có thể làm nghẽn event loop; (4) chưa, phải kiểm tra handshake, capabilities, `ToolCallbackProvider`, bean registration, filter tool và quyền.

## 12. Ghi nhớ

**Chọn starter trước hết theo vai trò và kiến trúc vận hành**: `spring-ai-starter-mcp-server` cho Server STDIO; `spring-ai-starter-mcp-server-webmvc` cho HTTP Server dựa trên MVC; `spring-ai-starter-mcp-server-webflux` cho HTTP Server dựa trên WebFlux. Ở phía Host, chọn MCP Client starter theo transport Server thực sự hỗ trợ và tích hợp công cụ đã khám phá vào `ChatClient`.

Một dự án Spring AI MCP được cấu hình đúng cần có **dependency tương thích phiên bản, transport khớp hai phía, tools/resources/prompts được đăng ký rõ ràng, handshake MCP thành công, và quyền truy cập được kiểm soát**. Starter đơn thuần không bảo đảm những điều đó; hãy xác minh bằng kết nối và lời gọi MCP thực tế.
