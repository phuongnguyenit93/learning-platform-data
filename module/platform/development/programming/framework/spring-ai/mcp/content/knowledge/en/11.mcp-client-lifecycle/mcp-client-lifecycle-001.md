# Cấu hình client starter và các kết nối có tên

## 1. Bài toán và mục tiêu

Trong ứng dụng **Spring AI MCP** (Model Context Protocol), một trợ lý Spring Boot có thể cần giao tiếp với nhiều MCP Server: máy chủ đơn hàng cho công cụ tra cứu, máy chủ tài liệu cho tài nguyên tri thức và một máy chủ cục bộ dành cho tác vụ phát triển. Spring AI cung cấp **MCP Client starter** để ứng dụng khai báo những kết nối này bằng cấu hình thay vì phải tự viết toàn bộ phần khởi tạo transport, giao thức và vòng đời client.

Một thiết kế thường gặp:

| Kết nối do host đặt tên | Nơi chạy server | Transport | Khả năng minh họa |
|---|---|---|---|
| `orders-local` | JAR được host khởi chạy | STDIO | `get_order_status` |
| `knowledge-http` | Dịch vụ nội bộ | Streamable HTTP | `search_policies` và resources |
| `legacy-catalog` | Dịch vụ cũ | HTTP+SSE đời trước nếu còn hỗ trợ | Tool tra cứu sản phẩm |

Mỗi tên như `orders-local` là **khóa cấu hình do ứng dụng client đặt**, không phải tên MCP tool, danh tính người dùng, thông tin xác thực hay nhất thiết là tên MCP Server tự khai báo.

Bài học nằm trong chương **Xây dựng MCP Client và quản lý vòng đời**, với đề tài **Cấu hình client starter và các kết nối có tên**. Sau khi học, bạn sẽ:

1. Chọn đúng starter MCP Client và bộ phiên bản Java/Spring Boot/Spring AI tương thích.
2. Khai báo một hoặc nhiều kết nối STDIO, Streamable HTTP và nhận diện cấu hình SSE cũ.
3. Hiểu quá trình tạo client, initialize, khám phá capabilities, gọi tool và đóng kết nối.
4. Tích hợp các MCP tool callbacks vào `ChatClient` mà không nhầm tools với resources/prompts.
5. Quản lý quyền, cấu hình môi trường, lỗi kết nối và tên tool trùng nhau.
6. Kiểm thử hai named connections thực tế và xác định bằng chứng kết nối hoạt động.

```mermaid
flowchart LR
    U[Người dùng] --> H[Spring Boot MCP Host<br/>ChatClient]
    H <--> L[LLM]
    H --> C[Spring AI MCP Client starter]
    C -->|orders-local / STDIO| S1[MCP Server đơn hàng]
    C -->|knowledge-http / HTTP| S2[MCP Server tri thức]
    S1 --> O[OrderService]
    S2 --> K[KnowledgeService]
```

**Nguyên tắc:** mỗi MCP Server là một nguồn khả năng có phạm vi tin cậy riêng. Việc ứng dụng kết nối được đến server không có nghĩa toàn bộ tools hoặc dữ liệu của nó đều phù hợp để cấp cho LLM trong mọi cuộc hội thoại.

## 2. Starter, named connection và MCP Server khác nhau thế nào?

### 2.1. Nhiệm vụ của MCP Client starter

Với các nhánh Spring AI có MCP Client auto-configuration, starter giúp:

- Đọc thuộc tính dưới `spring.ai.mcp.client` từ Spring Environment.
- Tạo transport theo từng cấu hình: tiến trình con qua STDIO hoặc HTTP tới server từ xa.
- Khởi tạo MCP Client đồng bộ/bất đồng bộ theo SDK và cấu hình hỗ trợ.
- Thực hiện trao đổi `initialize`, thương lượng protocol version, capabilities và thông báo initialized.
- Cung cấp đối tượng client để khám phá tools, resources, prompts và gọi các phương thức MCP tương ứng.
- Trong trường hợp được hỗ trợ, cung cấp `ToolCallbackProvider` để tích hợp tools vào `ChatClient`.

Starter **không tự sinh dữ liệu nghiệp vụ**, không cấp quyền đọc dữ liệu nhạy cảm và không bảo đảm mọi server đều hỗ trợ tất cả capabilities. Nó cũng không biến resource hoặc prompt thành tool chỉ vì chúng đến từ cùng một MCP Server.

### 2.2. Phân biệt những định danh

| Khái niệm | Ví dụ | Ai quyết định? |
|---|---|---|
| Tên ứng dụng host | `support-assistant` | Đội phát triển ứng dụng |
| Tên kết nối | `orders-local` | Ứng dụng host, trong YAML/properties |
| Tên MCP Server | `orders-mcp` | Server công bố khi initialize |
| Tên MCP tool | `get_order_status` | Server công bố qua `tools/list` |
| URI resource | `orders://A123/status` | Server công bố hoặc quy định theo tài nguyên |
| Tên prompt | `summarize_order` | Server công bố qua `prompts/list` |
| Session ID nếu có | Header `Mcp-Session-Id` ở HTTP | MCP Server quản lý phiên |

Nếu đổi tên kết nối `orders-local` thành `orders-dev`, tên tool `get_order_status` không tự thay đổi. Ngược lại, đổi tên tool phía server có thể làm hỏng client ngay cả khi tên connection giữ nguyên.

### 2.3. Tên connection giúp vận hành nhưng không phải biện pháp bảo mật

Tên kết nối cần rõ nghĩa để đọc log và cấu hình, ví dụ `catalog-staging` hoặc `knowledge-prod`. Nhưng tên “prod” không xác nhận URL thật là production, và tên “trusted” không chứng minh server đã xác thực. Hãy xác minh endpoint, certificate, quyền, và server identity bằng những cơ chế phù hợp.

## 3. Chuẩn bị dependency Spring AI MCP Client

### 3.1. Chọn phiên bản có căn cứ

Một ví dụ cấu hình cố định dùng cho mục đích học là **Java 17, Spring Boot 3.4.5 và Spring AI 1.0.0**. Đây là bộ minh họa cho cách quản lý dependency ở nhánh Spring AI 1.0, **không phải khuyến nghị về phiên bản mới nhất hay bản vá production năm 2026**.

Trong dự án thật:

1. Chọn bản Spring AI được phát hành ổn định có MCP Client và transport bạn cần.
2. Tra ma trận hỗ trợ để chọn đúng nhánh Spring Boot và JDK.
3. Sử dụng một BOM Spring AI cho các module, tránh trộn starter/SDK từ nhiều nhánh.
4. Xác minh tên artifact và property của **đúng phiên bản** đó bằng tài liệu chính thức.
5. Kiểm thử cả build và kết nối thực; một tổ hợp tải được dependency chưa chắc tương thích runtime.

Tham khảo: [Spring AI Reference](https://docs.spring.io/spring-ai/reference/), [Spring AI Releases](https://github.com/spring-projects/spring-ai/releases), [Spring Boot System Requirements](https://docs.spring.io/spring-boot/system-requirements.html) và [MCP Specification](https://modelcontextprotocol.io/specification/).

### 3.2. Mẫu Maven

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
  <artifactId>support-assistant</artifactId>
  <version>0.0.1-SNAPSHOT</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>1.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>

    <!-- Chỉ thêm nếu host sẽ gọi LLM qua OpenAI. -->
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-model-openai</artifactId>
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

**Giải thích:** `spring-ai-starter-mcp-client` tạo phía client, không phải server. `spring-ai-bom` khóa các phiên bản module Spring AI. Model starter là một thành phần khác; nếu chỉ dùng MCP Client để đọc resource/gọi tool mà không cần LLM, có thể không cần model starter. Khi dùng OpenAI thật, phải cấu hình API key và model bằng cơ chế an toàn riêng.

Kiểm tra trong thư mục **dự án thực hành**:

```bash
java -version
mvn -version
mvn dependency:tree
mvn -DskipTests package
```

`mvn -version` cho biết JDK Maven đang dùng; nó có thể khác với JDK của IDE hoặc runtime container. Các lệnh này là hướng dẫn cho người học, không được coi là đã chạy trong quá trình viết bài.

## 4. Cấu hình kết nối STDIO có tên

### 4.1. Nguyên lý STDIO

Với `stdio`, host thường **khởi chạy tiến trình con** bằng `command` và `args` rồi trao đổi JSON-RPC qua stdin/stdout. Server qua STDIO không cần mở một cổng HTTP MCP. Khi host khởi động server, phải giữ stdout **sạch thông điệp giao thức**; log và Spring Boot banner xuất ra stdout có thể khiến client lỗi parse JSON.

Ví dụ một server Spring Boot đã được build thành `orders-mcp-server.jar`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
```

| Thành phần | Vai trò |
|---|---|
| `client.type: SYNC` | Chọn mô hình MCP Client đồng bộ theo nhánh starter hỗ trợ |
| `stdio.connections` | Map chứa các kết nối tiến trình con |
| `orders-local` | Tên kết nối do host chọn, không phải tên tool |
| `command: java` | Chương trình cần chạy trong môi trường host |
| `args` | Danh sách tham số truyền theo thứ tự, không phải một chuỗi shell duy nhất |

Đường dẫn `/opt/mcp/orders-mcp-server.jar` chỉ là ví dụ cho Linux/container. Trên Windows, sử dụng đường dẫn JAR đúng kiểu và `java.exe` nếu cần; khi host không tìm thấy `java` trong `PATH`, truyền đường dẫn tuyệt đối đến executable.

### 4.2. Nhiều STDIO server

Một host có thể khai báo nhiều kết nối trong cùng map:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
            developer-tools:
              command: java
              args:
                - -jar
                - /opt/mcp/dev-mcp-server.jar
```

Hai entry tạo hai kết nối logic và có thể khởi chạy **hai process riêng**. Không dùng lại cùng một key `orders-local` trong map. Không giả định process tồn tại vĩnh viễn: nó có thể thoát vì lỗi JDK, bị dừng bởi host hoặc đóng khi stdin kết thúc.

### 4.3. Những rủi ro cần xử lý với STDIO

- Chỉ khởi chạy JAR/binary đã được xác minh, không biến `command` thành input do LLM hoặc người dùng cung cấp.
- Kiểm tra executable, working directory, quyền đọc JAR và JDK của môi trường host.
- Đưa log server sang stderr hoặc hệ thống log riêng; tránh `System.out.println` trong server.
- Không đưa token hoặc secret vào `args`, vì chúng có thể xuất hiện trong process listing.
- Nếu server cần credential, dùng secret store/biến môi trường được kiểm soát theo cơ chế của host và bản starter.
- Khi dừng ứng dụng, phải giải phóng client/transport và tiến trình do host quản lý.

## 5. Cấu hình kết nối Streamable HTTP có tên

### 5.1. Khác biệt với STDIO

**Streamable HTTP** phù hợp khi server chạy như một dịch vụ độc lập trong mạng. Client gửi JSON-RPC qua HTTP POST; server có thể trả JSON hoặc SSE. GET SSE là khả năng tùy chọn để nhận thông điệp chủ động/khôi phục luồng khi server hỗ trợ. Nó khác với transport HTTP+SSE đời trước vốn dùng kiểu endpoint khác.

Một ví dụ với named connection `knowledge-http`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            knowledge-http:
              url: http://localhost:8081
```

Cấu hình này minh họa nhóm property `streamable-http.connections` ở các nhánh Spring AI hỗ trợ nó. `url` là địa chỉ mà client dùng theo quy tắc của starter/SDK. Một số phiên bản có property thêm cho endpoint path như `/mcp`. **Phải xác minh path hiệu lực** của cả hai phía, không mặc định `http://localhost:8081` hay `http://localhost:8081/mcp` phù hợp với mọi phiên bản.

### 5.2. Nhiều kết nối HTTP

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            knowledge-http:
              url: https://knowledge.internal.example
            catalog-http:
              url: https://catalog.internal.example
```

Các địa chỉ `*.internal.example` chỉ dùng để minh họa cấu hình. Mỗi kết nối cần chính sách DNS/TLS/authorization và giới hạn quyền riêng. Không nên sao chép một access token quản trị sang toàn bộ server chỉ vì chúng cùng nằm dưới `streamable-http.connections`.

### 5.3. Server HTTP+SSE cũ

Nếu MCP Server chỉ hỗ trợ HTTP+SSE đời trước và phiên bản Spring AI Client còn cung cấp transport tương ứng, mẫu cấu hình có thể có nhóm `sse.connections`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        sse:
          connections:
            legacy-catalog:
              url: http://localhost:8090
```

Không thay `sse` bằng `streamable-http` một cách máy móc. Hai transport có mô hình HTTP endpoint khác nhau. Hãy xác nhận server hỗ trợ loại nào và tài liệu starter đang dùng có property nào; nếu không thể cấu hình tương thích, cần nâng cấp/migrate một đầu giao tiếp.

## 6. Kết hợp named connections và tổ chức cấu hình

### 6.1. Ví dụ một host có cả STDIO lẫn HTTP

```yaml
spring:
  application:
    name: support-assistant
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - /opt/mcp/orders-mcp-server.jar
        streamable-http:
          connections:
            knowledge-http:
              url: http://localhost:8081
```

Tùy phiên bản Spring AI, auto-configuration có thể hỗ trợ đồng thời nhiều transport trong một ứng dụng hoặc yêu cầu điều kiện cấu hình khác nhau. Cần xác minh danh sách client bean và transport thực tế được tạo. Không tự suy ra mỗi YAML entry chắc chắn đã kết nối thành công chỉ vì file có thể parse.

### 6.2. Tên kết nối không tự giải quyết xung đột tên tool

Giả sử hai MCP Server đều công bố tool `search`. Chúng thuộc hai connection khác nhau, nhưng nếu host gom chúng thành một tập tool callbacks cho `ChatClient` thì có thể nảy sinh xung đột tên, thông báo lỗi hoặc lựa chọn sai tool.

**Không giả định** framework tự thêm tiền tố `orders-local.search` hay tự chọn server chính xác. Trước khi cấp tool cho LLM, hãy kiểm tra tập callback thực tế, sử dụng tên nghiệp vụ dễ phân biệt như `search_orders` và `search_policies`, hoặc áp dụng cơ chế alias/namespacing mà phiên bản framework cho phép.

### 6.3. Phân tách môi trường và cấu hình bí mật

| Môi trường | Kết nối đề xuất | Điều cần xác minh |
|---|---|---|
| Development | STDIO JAR và HTTP localhost | JDK, đường dẫn, port, dữ liệu mẫu |
| CI/test | Server thử nghiệm cố định | Không gọi production, dọn process sau test |
| Staging | HTTP TLS đến staging | Token test, cert, timeout và quyền |
| Production | HTTPS/STDIO đã kiểm soát | IAM, network policy, giới hạn tool, audit |

Có thể dùng Spring profiles, biến môi trường và hệ thống quản lý secrets của tổ chức. Đừng commit API key vào `application.yml`. Các thuộc tính HTTP headers/timeout/retry thay đổi theo SDK; chỉ sử dụng những extension point và property có tài liệu của phiên bản đã khóa.

## 7. Vòng đời MCP Client và các lựa chọn thực thi

### 7.1. Những giai đoạn chính

```mermaid
sequenceDiagram
    autonumber
    participant H as Spring Boot Host
    participant C as MCP Client
    participant S as MCP Server
    H->>C: Tạo từ cấu hình named connection
    C->>S: Mở transport / khởi chạy process
    C->>S: initialize
    S-->>C: protocol version và capabilities
    C->>S: notifications/initialized
    C->>S: tools/list hoặc resources/list / prompts/list
    S-->>C: Các khả năng được công bố
    H->>C: Gọi tool hoặc đọc dữ liệu
    C->>S: tools/call hoặc resources/read
    S-->>C: Kết quả hoặc lỗi
    H->>C: Dừng ứng dụng
    C->>S: Đóng transport / process
```

Sơ đồ là **luồng khái niệm**, không phải cam kết starter luôn khởi tạo mọi capability ngay từ startup. Một số API discovery có thể thực hiện theo nhu cầu. Việc initialization thành công chưa bảo đảm server công bố tool mong muốn: cần kiểm tra `tools/list` thực tế.

### 7.2. SYNC và ASYNC

| Cấu hình | Phù hợp | Cần quan tâm |
|---|---|---|
| `SYNC` | Ứng dụng bắt đầu từ lời gọi blocking, đơn giản để debug | Timeout rõ ràng, tránh giữ thread vô hạn |
| `ASYNC` | Ứng dụng reactive hoặc orchestration bất đồng bộ được SDK hỗ trợ | Cancellation, backpressure, lifecycle và kiểm soát concurrency |

`SYNC`/`ASYNC` là **mô hình sử dụng client API**, không đồng nghĩa server trả JSON hay SSE. Một kết nối Streamable HTTP vẫn có thể dùng SSE trong giao thức khi client thuộc mô hình đồng bộ. Khi chuyển giữa hai mô hình, cần kiểm tra bean type và cách gọi API tương ứng.

### 7.3. Fail-fast và degraded mode

Một host có server đơn hàng bắt buộc và server tri thức bổ sung nên xác định rõ:

- **Server bắt buộc:** nếu không initialize được, ứng dụng có thể chọn fail-fast hoặc đánh dấu health không sẵn sàng.
- **Server tùy chọn:** ứng dụng có thể báo phần tri thức tạm không có và giữ các chức năng khác, nếu architecture/starter cho phép.
- **Server có quyền cao:** khi auth hoặc policy lỗi, từ chối truy cập thay vì tự chuyển sang connection khác có quyền lớn hơn.

Đừng khẳng định “một connection hỏng sẽ không ảnh hưởng startup” cho mọi phiên bản; auto-configuration, điều kiện bean và chính sách initialize có thể khác. Phải kiểm thử đúng bản SDK mà dự án sử dụng.

### 7.4. Reconnect, session và shutdown

Với HTTP, server có thể cấp `Mcp-Session-Id` hoặc không, tùy transport/SDK; reconnect có thể yêu cầu initialize lại. SSE resumption chỉ hoạt động nếu server có event ID, event store và API hỗ trợ. Với STDIO, khi process server kết thúc, client cần nhận ra trạng thái đó; việc restart process không tự khôi phục tool call chưa biết kết quả.

Khi Spring context đóng, để cơ chế lifecycle giải phóng transport và process. Nếu tạo MCP Client thủ công ngoài starter, chính ứng dụng phải chịu trách nhiệm đóng nó. Với tool ghi, timeout không chứng minh server chưa thực thi: cần đối soát transaction/idempotency trước khi retry.

## 8. Tích hợp ChatClient với MCP tool callbacks

### 8.1. Cấu hình bean ChatClient

Nếu host đã có model starter, Spring AI có thể cấp `ChatClient.Builder`. MCP Client auto-configuration có thể cung cấp `ToolCallbackProvider` để expose các tool MCP; mẫu đơn giản:

```java
package dev.example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
                .defaultSystem("""
                    Bạn là trợ lý hỗ trợ khách hàng.
                    Chỉ dùng trạng thái đơn hàng từ kết quả công cụ thật.
                    Nếu công cụ lỗi hoặc không có quyền, nói rõ chưa xác minh được.
                    """)
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

Mẫu này giả định context có **đúng một provider phù hợp**. Nếu có nhiều providers, phải chọn rõ bean hoặc danh sách callbacks theo API của phiên bản đang dùng; không để dependency injection tự chọn ngẫu nhiên. Một số nhánh auto-configuration cung cấp hoặc tự đăng ký tool callback theo cách khác, vì vậy cần kiểm tra bean thực tế và tài liệu phiên bản.

### 8.2. Gọi một câu hỏi có dùng tool

```java
// supportChatClient được inject từ Spring context.
String answer = supportChatClient.prompt()
        .user("Đơn A123 hiện đang ở trạng thái nào?")
        .call()
        .content();
```

**Điều cần kiểm chứng:** LLM thực sự đề xuất gọi `get_order_status`, tool được gửi đến đúng MCP Server và câu trả lời cuối dựa trên kết quả. Chỉ thấy câu trả lời có vẻ đúng chưa chứng minh tool đã chạy.

Tool callbacks được đưa vào `ChatClient` không có nghĩa mọi resource hay prompt cũng được tự nạp. Resources phải được host đọc qua `resources/read` và chọn nội dung đưa vào prompt; MCP prompts được lấy qua `prompts/get` rồi ánh xạ messages theo chính sách ứng dụng.

### 8.3. Tool ghi cần chính sách riêng

Không cấp tool như `refund_order` hoặc `delete_document` cho mọi cuộc hội thoại chỉ vì connection khai báo nó. Ứng dụng nên lọc tool theo người dùng/nghiệp vụ và yêu cầu phê duyệt thích hợp, còn backend phải kiểm tra quyền/tenant và chống thực thi lặp. Mô hình ngôn ngữ chỉ đề xuất lời gọi; không có quyền tự vượt các kiểm tra đó.

## 9. Bảo mật khi có nhiều MCP Server

### 9.1. Ranh giới tin cậy của từng connection

- **STDIO:** chỉ khởi chạy binary tin cậy, giới hạn quyền OS, filesystem và môi trường; không đưa log tùy ý lên stdout.
- **HTTP:** dùng HTTPS khi qua mạng, kiểm tra endpoint/host, chứng chỉ, authentication và authorization.
- **Token:** mỗi server nên có phạm vi quyền phù hợp, tránh chia sẻ token quản trị giữa những connection khác nhau.
- **User/tenant:** kết nối server không tự chứng minh người dùng cuối có quyền trên dữ liệu; backend service phải kiểm tra ở mỗi tool/resource.
- **Config:** không tạo command/URL từ nội dung do LLM tự đề xuất; hạn chế SSRF và lệnh thực thi không mong muốn.
- **Nội dung ngoài:** kết quả tools/resources có thể chứa prompt injection; không nâng dữ liệu thành chỉ thị hệ thống hoặc cho phép nó kích hoạt tool nguy hiểm.

### 9.2. Giới hạn thời gian và tài nguyên

Khi một server chậm, host cần kiểm soát timeout kết nối, timeout lời gọi tool và ngân sách xử lý tổng. Với nhiều STDIO server, số process cần được giới hạn. Với HTTP SSE, cần kiểm tra proxy timeout, reconnect và số stream mở. Cấu hình cụ thể phải dựa trên extension point mà phiên bản Spring AI/MCP SDK hỗ trợ; không tự bịa property chưa được tài liệu xác nhận.

## 10. Quan sát và xử lý lỗi theo connection

### 10.1. Theo dõi riêng từng kết nối

Nên có log/metric cho các thông tin: tên connection, transport, trạng thái initialize, server name và protocol version, danh mục tool phát hiện, số lần gọi, độ trễ, số lỗi HTTP/STDIO, reconnect và kết quả shutdown.

Không ghi bearer token, nội dung nhạy cảm của tool hoặc toàn bộ resource vào log mặc định. Tên metric cụ thể phụ thuộc hệ thống observability của ứng dụng, không mặc định Spring AI phát sẵn tất cả các chỉ số đó.

### 10.2. Bảng chẩn đoán

| Triệu chứng | Tầng lỗi có thể gặp | Hướng kiểm tra |
|---|---|---|
| `java` không tìm thấy | STDIO process | PATH của host và đường dẫn executable |
| `Unable to access jarfile` | STDIO command/args | Đường dẫn JAR và quyền đọc |
| Parse JSON-RPC lỗi | STDIO transport | Banner/log in stdout của server |
| HTTP 404 | HTTP endpoint | Đường dẫn MCP và transport thực tế |
| HTTP 401/403 | HTTP security | Token, user scope và ACL |
| GET SSE trả 405 | Streamable HTTP | GET là tùy chọn; kiểm tra POST vẫn hoạt động |
| Không thấy tool | MCP discovery | `initialize`, `tools/list` và server capability |
| Tool trùng tên | Tool aggregation | Lọc callbacks hoặc dùng tên/alias riêng |
| App không khởi động khi một server lỗi | Auto-configuration/lifecycle | Xem chính sách fail-fast và bean initialization |
| Model không gọi tool | ChatClient integration | Provider bean, tool definitions và trace thực tế |
| Tool trả sai kết quả | Business/contract | Kiểm tra schema, service và phân quyền |
| Timeout sau tool ghi | Transport + business state | Query trạng thái, dùng idempotency; không retry mù quáng |

### 10.3. Thứ tự điều tra

1. Kiểm tra version JDK/Spring Boot/Spring AI và dependency tree.
2. Kiểm tra named connection đã được Spring bind đúng property chưa.
3. Với STDIO, xác minh command/args và stdout sạch. Với HTTP, kiểm tra DNS/TLS/URL/authorization.
4. Thử initialize và `tools/list` riêng từng server.
5. Thử `tools/call` bằng MCP Client độc lập với LLM.
6. Kiểm tra provider injection và trùng tên callbacks trước khi nối `ChatClient`.
7. Chạy các tình huống lỗi, ngắt kết nối và shutdown; xác nhận chính sách xử lý.

## 11. Bài thực hành: hai named connections trong một host

### 11.1. Yêu cầu

Tạo ứng dụng `support-assistant` có hai kết nối:

1. `orders-local`: dùng STDIO đến MCP Server cung cấp tool chỉ đọc `get_order_status(orderId)`.
2. `knowledge-http`: dùng Streamable HTTP đến MCP Server cung cấp `search_policies(query)` hoặc tài liệu resource theo khả năng server bạn chuẩn bị.

Mỗi server có thể là chương trình thực hành riêng với dữ liệu mẫu; không yêu cầu dùng dịch vụ production. Nếu chỉ thử MCP, không bắt buộc phải cấu hình một model provider.

### 11.2. Các bước thực hiện

1. Chọn bộ phiên bản tương thích và tạo project có `spring-ai-starter-mcp-client`.
2. Khai báo hai entry `orders-local` và `knowledge-http`, đúng nhóm transport.
3. Build server STDIO, dùng đường dẫn JAR tuyệt đối và đảm bảo không có log trên stdout.
4. Chạy server HTTP và xác minh endpoint/path được SDK hỗ trợ.
5. Khởi động host; quan sát hai client được initialize và thông tin capability.
6. Gọi `tools/list` trên mỗi server, xác minh tool thuộc đúng kết nối.
7. Gọi `tools/call` với tham số đúng, tham số sai, và một ID không có dữ liệu.
8. Nếu có model starter, cấu hình `ChatClient` dùng tool chỉ đọc và kiểm tra trace gọi tool.
9. Dừng server HTTP và process STDIO trong những lần thử riêng; ghi lại cách host phản ứng.
10. Tạo tình huống trùng tên tool `search` và đề xuất cách lọc/đổi tên phù hợp.
11. Kiểm tra shutdown không để process STDIO thừa và không dùng lại session đã hết hạn.

### 11.3. Tiêu chí đạt

| Tiêu chí | Bằng chứng |
|---|---|
| Starter và BOM được chọn đúng | Build thành công theo ma trận hỗ trợ của phiên bản |
| Tên connection rõ ràng | Cấu hình chứa `orders-local` và `knowledge-http` |
| Kết nối khởi tạo được | Initialize thành công trên từng server |
| Discovery đúng | `tools/list` cho đúng danh sách của mỗi server |
| Invocation đúng | `tools/call` trả kết quả theo dữ liệu mẫu |
| Phân quyền rõ | Không lộ dữ liệu/secret từ connection này sang connection khác |
| Lỗi được phân loại | Phân biệt lỗi transport, tool schema và business |
| ChatClient không bịa dữ liệu | Khi tool lỗi, thông báo chưa xác minh thay vì đoán |
| Vòng đời được quản lý | Transport/process được giải phóng khi host dừng |

## 12. Những nhầm lẫn phổ biến

- **“Tên connection là tên server.”** Không: host đặt tên connection, server công bố tên của chính nó.
- **“Cài MCP Client starter là tự có ChatClient.”** Không: ChatClient cần model starter và cấu hình provider phù hợp.
- **“Hai server cùng có tool `search` thì starter tự thêm namespace.”** Không nên giả định: phải kiểm tra callback thực tế.
- **“`type: SYNC` nghĩa là không thể dùng SSE.”** Không: execution model và transport response là hai vấn đề khác nhau.
- **“HTTP+SSE cũ và Streamable HTTP có cấu hình như nhau.”** Không: cần kiểm tra transport và endpoint tương ứng.
- **“Cứ kết nối là tự có quyền truy cập toàn bộ resource.”** Không: authentication và authorization là bắt buộc theo ngữ cảnh.
- **“Đã có callback tool thì mọi MCP resource/prompt cũng vào system message.”** Không: host phải xử lý từng capability riêng.
- **“Client timeout chứng minh tool chưa chạy.”** Sai: cần đối soát trước khi thử lại tool có tác dụng phụ.
- **“MCP Client qua STDIO luôn chạy trong cùng JVM.”** Không: `command`/`args` thường chạy process con.
- **“Startup thành công nghĩa là mọi kết nối và tool đã khỏe.”** Không: phải kiểm tra initialize, discovery và lời gọi thực tế.

**Ghi nhớ:** cấu hình MCP Client của Spring AI gồm **starter tương thích**, **transport đúng** và **named connections rõ ràng**. Mỗi connection có vòng đời, giới hạn quyền và tình huống lỗi riêng. Khi đưa công cụ vào `ChatClient`, ứng dụng phải lựa chọn tool phù hợp, kiểm tra discovery và bảo đảm mọi dữ liệu được xác minh ở backend. Đó là nền tảng để mở rộng từ một MCP Server sang nhiều server mà vẫn giữ được tính ổn định và an toàn.
