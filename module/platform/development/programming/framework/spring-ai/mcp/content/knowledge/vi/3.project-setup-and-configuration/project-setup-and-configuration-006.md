# Tách profile phát triển, kiểm thử và triển khai

> **Chương:** Chuẩn bị môi trường và cấu hình dự án  
> **Module:** `SPRING_AI_MCP`  
> **Bối cảnh:** Spring AI triển khai Model Context Protocol (MCP) để ứng dụng AI truy cập công cụ, tài nguyên và prompt theo một hợp đồng chung. Bài học tập trung vào việc tách cấu hình **development**, **test** và **deployment/production** khi xây MCP Server, MCP Client và tích hợp `ChatClient`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Spring profile** với **MCP protocol profile/mode**, transport và các môi trường triển khai.
2. Tách những cấu hình dùng chung khỏi cấu hình `dev`, `test`, `prod` trong một dự án Spring Boot sử dụng Spring AI MCP.
3. Kết nối MCP Client tới MCP Server khác nhau theo môi trường mà không phải sửa mã Java mỗi lần triển khai.
4. Thiết lập cấu hình an toàn cho endpoint, model provider, API key, token và quyền gọi tool; giữ bí mật bên ngoài repository.
5. Thiết kế kiểm thử đơn vị và tích hợp không phụ thuộc vô tình vào dịch vụ MCP hoặc mô hình AI thật.
6. Phát hiện cấu hình nhầm profile, sai transport, thiếu bí mật, tool không xuất hiện và lỗi kết nối trước khi đưa ứng dụng vào môi trường thật.

## 1. Vì sao cần tách profile khi dùng Spring AI MCP?

Xét một trợ lý nội bộ tên `support-assistant`. Khi người dùng hỏi “Đơn hàng DH-42 đang ở đâu?”, ứng dụng dùng `ChatClient` để điều phối mô hình và một MCP Client gọi tool `get_order_status` do `orders-mcp-server` cung cấp.

Trong từng môi trường, đường đi của request có thể khác nhau:

| Đặc điểm | Phát triển (`dev`) | Kiểm thử (`test`) | Triển khai (`prod`) |
|---|---|---|---|
| MCP Server | Local process hoặc HTTP trên `localhost` | Stub/in-process, fixture server trong test | Endpoint riêng qua HTTPS, được quản trị |
| Dữ liệu | Dữ liệu giả hoặc môi trường sandbox | Fixture dự đoán được | Dữ liệu thật, giới hạn theo quyền |
| Model | Model thử nghiệm hoặc cấu hình hạn chế | Stub `ChatModel`/mock phản hồi | Model/endpoint được cấp phép |
| API key/token | Biến môi trường hoặc kho bí mật dành cho dev | Giá trị giả nếu không gọi mạng; secret test riêng khi cần | Secret manager/workload identity |
| Logging | DEBUG có chọn lọc | Log đủ phục vụ assert và chẩn đoán | INFO/WARN, mask bí mật và dữ liệu nhạy cảm |
| Tool được phép | Chủ yếu tool đọc, thao tác ghi được cô lập | Tool giả hoặc danh sách cho phép rõ ràng | Theo vai trò và ngữ cảnh người dùng |
| Mục tiêu | Vòng phản hồi nhanh | Lặp lại được, có kiểm soát lỗi | An toàn, ổn định, quan sát được |

Nếu hard-code `http://localhost:8081/mcp` trong mã nguồn, application có thể build thành công nhưng không kết nối được khi chạy trong container hoặc Kubernetes. Nếu test sử dụng `application-prod.yml`, bài kiểm thử có thể vô tình gọi API thật. Nếu dev dùng token production, một thao tác từ chatbot có thể ảnh hưởng dữ liệu thật.

**Spring Profiles** giải quyết phần cấu hình theo môi trường. Tầng profile không tự xử lý phân quyền hay chất lượng tool calling; nó giúp đưa ra cấu hình đúng cho mã ứng dụng và các thành phần MCP.

## 2. Phân biệt profile ứng dụng với protocol và transport

Ba khái niệm trùng tên gần nhau nhưng khác cấp độ:

- **Spring profile** — nhãn kích hoạt cấu hình và bean Spring, ví dụ `dev`, `test`, `prod`. Được Spring Boot xác định qua `spring.profiles.active`, biến môi trường hoặc công cụ khởi chạy.
- **MCP protocol mode** — chế độ giao thức mà client/server cần thống nhất, chẳng hạn `LEGACY` hay `MODERN` trong những phiên bản Spring AI có hỗ trợ cấu hình này.
- **MCP transport** — kênh truyền thông như `stdio` hoặc Streamable HTTP. Cùng một Spring profile có thể kết nối nhiều server qua nhiều transport.

Ví dụ, `prod` không mang ý nghĩa “MCP modern” và `dev` không mặc định đồng nghĩa “MCP stdio”. Chọn chế độ giao thức theo **khả năng thực tế của hai phía**, còn chọn profile theo **môi trường chạy**.

```mermaid
flowchart LR
    P["Spring profile<br/>dev / test / prod"] --> C["Cấu hình được nạp<br/>URL, mode, secret, logging"]
    C --> A["Ứng dụng Spring AI<br/>ChatClient + MCP Client"]
    A -->|"Transport đã chọn"| S["MCP Server"]
    S -->|"Quyền truy cập nghiệp vụ"| B["Backend"]
```

## 3. Nguyên tắc cấu trúc cấu hình

Một cấu trúc đơn giản cho **ứng dụng MCP Client**:

```text
support-assistant/
  src/
    main/
      java/.../SupportAssistantApplication.java
      resources/
        application.yml
        application-dev.yml
        application-prod.yml
    test/
      java/.../McpProfileTest.java
      resources/
        application-test.yml
```

Cấu trúc tương tự áp dụng cho **ứng dụng MCP Server**, nhưng server có cấu hình riêng để chọn transport và endpoint mà nó công bố. Client và server có thể cùng repository hoặc tách triển khai; mỗi ứng dụng nạp **profile riêng của chính nó**.

Cách phân chia:

- `application.yml` chứa những giá trị dùng chung, không phụ thuộc môi trường và không chứa bí mật.
- `application-dev.yml` xác định các dịch vụ ở máy lập trình hoặc sandbox, logging có kiểm soát và công cụ phục vụ phát triển.
- `application-test.yml` dùng fixture/mock, cấu hình độc lập với mạng thật, tốc độ và tính lặp lại được ưu tiên.
- `application-prod.yml` đặt giá trị lấy từ hệ thống triển khai: endpoint, timeout, giới hạn tài nguyên và vị trí secret; không chứa token thật trong file.
- Có thể bổ sung `application-staging.yml` nếu staging là môi trường thật sự khác biệt; tránh biến mỗi biến thể triển khai thành một profile vô nghĩa.

**Quy tắc đặt cấu hình:** điều gì luôn đúng thì ở common; điều gì thay đổi theo nơi chạy thì đặt vào profile tương ứng; điều gì là bí mật thì nạp từ nguồn bí mật bên ngoài.

## 4. Nạp cấu hình theo Spring Boot

### 4.1. Cấu hình chung ở `application.yml`

Ví dụ tối thiểu cho ứng dụng trợ lý:

```yaml
spring:
  application:
    name: support-assistant

management:
  endpoints:
    web:
      exposure:
        include: health,info

app:
  features:
    allow-write-tools: false
```

`app.features.allow-write-tools` là **cấu hình do ứng dụng tự định nghĩa**. Nếu muốn nó thực sự chặn thao tác ghi, mã Java/phân quyền ở MCP Server phải đọc và thi hành giá trị ấy. Việc thêm khóa YAML không tự sinh một cơ chế bảo mật.

Trong các ví dụ tiếp theo, giả sử ứng dụng đã khai báo **Spring AI MCP Client starter** tương ứng với transport và dùng Spring AI BOM để quản lý dependency. Khi dùng một dòng Spring AI khác, cần đối chiếu lại prefix thuộc tính, tên starter và khả năng `MODERN` với tài liệu của phiên bản đang chạy.

### 4.2. Cấu hình `dev` — kết nối MCP cục bộ

Giả sử có một MCP Server HTTP chạy tại cổng 8081 và nói giao thức modern. Tệp `application-dev.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
              protocol: MODERN

logging:
  level:
    org.springframework.ai.mcp: DEBUG

app:
  features:
    allow-write-tools: false
```

Đây là ví dụ cho các dòng Spring AI hỗ trợ `spring.ai.mcp.client.streamable-http.connections.<name>.protocol`. Với một số cấu hình modern, endpoint mặc định là `/mcp`; vì vậy `url` chỉ là base URL. Trước khi thử, cần kiểm tra server thực sự phục vụ `http://localhost:8081/mcp` hoặc endpoint tùy chỉnh được khai báo, tránh ghép thành `/mcp/mcp`.

Nếu server cục bộ dùng **legacy** hoặc **stdio**, phải chọn đúng transport và mode của server. Không thể chỉ sửa `protocol: MODERN` rồi kỳ vọng một server legacy tự hiểu giao thức modern.

Cho phép DEBUG trong dev không đồng nghĩa được ghi toàn bộ prompt, token, thông tin khách hàng hoặc kết quả tool nhạy cảm ra log. Hãy chọn logger, mức độ và bộ lọc dữ liệu có chủ đích.

### 4.3. Cấu hình `test` — không kết nối ngoài ý muốn

Tệp `src/test/resources/application-test.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        enabled: false

app:
  features:
    allow-write-tools: false
```

Cấu hình trên minh họa **bài kiểm thử logic không cần MCP thật**. Khi đó, test có thể cung cấp `ToolCallback` giả hoặc fake service để kiểm tra quy tắc ứng dụng. Nếu ứng dụng tạo `ChatClient` yêu cầu `ChatModel` hoặc provider bean, test cũng phải cấu hình hoặc thay thế những phụ thuộc này; tắt MCP Client không tự tạo model giả.

Đối với **integration test MCP**, không nên dùng profile này rồi cố gọi remote server. Hãy có một profile thử nghiệm riêng (ví dụ `mcp-it`) hoặc ghi đè cấu hình test để trỏ đến server fixture/testcontainer với port động. Đảm bảo môi trường CI cấp một endpoint test xác định và chặn truy cập production.

### 4.4. Cấu hình `prod` — endpoint và bí mật từ hạ tầng

Tệp `application-prod.yml`:

```yaml
spring:
  ai:
    mcp:
      client:
        streamable-http:
          connections:
            orders:
              url: ${MCP_ORDERS_BASE_URL}
              protocol: MODERN

logging:
  level:
    root: INFO

app:
  features:
    allow-write-tools: false
```

Biến `MCP_ORDERS_BASE_URL` phải được môi trường triển khai cung cấp, ví dụ `https://orders-mcp.internal.example`; không đặt fallback thành `localhost` trong production. Trong thực tế, kết nối còn cần cấu hình xác thực HTTPS/OAuth2 hoặc chính sách gateway phù hợp; thuộc tính và bean customizer phụ thuộc bản Spring AI/MCP SDK đang sử dụng.

**Cần lưu ý:** HTTP endpoint được bảo vệ không có nghĩa `url` trong YAML tự mang chứng thực. Token, client credentials hoặc workload identity phải được cấu hình ở lớp client transport và được kiểm tra ở MCP Server. API key model cũng là bí mật riêng, không được trộn với token gọi MCP.

## 5. Thứ tự ưu tiên: vì sao cùng tệp YAML vẫn chạy khác nhau?

Spring Boot tổng hợp nhiều nguồn `PropertySource`. Trong tình huống thông thường, hãy nghĩ theo lớp:

1. `application.yml` định nghĩa mặc định.
2. `application-<profile>.yml` ghi đè những khóa tương ứng khi profile được bật.
3. Biến môi trường, system properties và command-line arguments có thể tiếp tục ghi đè theo thứ tự ưu tiên của Spring Boot.

Các nguồn thực tế còn có import từ config server, test properties và command-line; muốn debug một khóa cụ thể phải xem **giá trị sau cùng đã resolve** cùng nguồn gốc của nó. Không ghi giá trị bí mật ra log để tìm nguồn.

Ví dụ kích hoạt profile:

```bash
# Chạy bản đóng gói trong môi trường dev
java -jar support-assistant.jar --spring.profiles.active=dev

# Chạy trong production (ví dụ trên Linux/container)
SPRING_PROFILES_ACTIVE=prod java -jar support-assistant.jar
```

Trên Windows PowerShell có thể đặt:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar support-assistant.jar
```

Trong CI, có thể cấu hình environment `SPRING_PROFILES_ACTIVE=test` hoặc sử dụng `@ActiveProfiles("test")` khi chạy Spring tests.

**Không đặt `spring.profiles.active` trong tài liệu chỉ được kích hoạt theo profile** (như `application-prod.yml` hoặc khối YAML có `spring.config.activate.on-profile`). Spring Boot giới hạn vị trí khai báo thuộc tính kích hoạt profile để tránh cấu hình tự tham chiếu. Hãy chọn profile từ bên ngoài hoặc trong phần cấu hình chung thích hợp.

### 5.1. Nhiều profile cùng bật

Spring Boot cho phép `spring.profiles.active=prod,observability`. Điều này hữu ích nếu `observability` chỉ thêm cấu hình tracing/metrics. Tuy nhiên, bật `dev,prod` đồng thời dễ gây lỗi do thứ tự ghi đè. Để dễ kiểm soát, nên có **một profile môi trường chính** (`dev`, `test`, `prod`) và các profile bổ sung độc lập chức năng chỉ khi có quy ước rõ ràng.

Đừng dựa vào một giá trị trong `application.yml` để bảo vệ production nếu một `PropertySource` bên ngoài có thể ghi đè nó.

## 6. Profile cho MCP Server: tách server cục bộ và server triển khai

Khi ứng dụng là **MCP Server**, nó công bố tools/resources/prompts cho client khác; config của server có lifecycle riêng.

### 6.1. MCP Server HTTP

Ví dụ cấu hình chung cho service `orders-mcp-server`:

```yaml
spring:
  application:
    name: orders-mcp-server
  ai:
    mcp:
      server:
        name: orders-mcp-server
        version: 1.0.0
```

Tại dev, nếu server dùng WebMVC/WebFlux starter hỗ trợ modern:

```yaml
# application-dev.yml của orders-mcp-server
server:
  port: 8081

spring:
  ai:
    mcp:
      server:
        protocol: MODERN
```

Tại production:

```yaml
# application-prod.yml của orders-mcp-server
server:
  port: ${SERVER_PORT:8080}

spring:
  ai:
    mcp:
      server:
        protocol: MODERN
```

Những ví dụ này **không tự công bố tool nghiệp vụ**. MCP Server cần triển khai tool provider/resource/prompt và cấu hình starter HTTP tương ứng. Với deployment ở phía sau gateway, cấu hình route, TLS và xác thực phải khớp endpoint thực tế; `server.port` chỉ là cổng listener của ứng dụng.

### 6.2. MCP Server stdio cho phát triển

Một MCP Server hoạt động qua stdio được MCP Client khởi chạy như một process. Trong cấu hình có hỗ trợ server stdio, có thể dùng:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        stdio: true

logging:
  file:
    name: logs/orders-mcp-dev.log
```

Với stdio, **stdout được dành cho thông điệp giao thức**. Không `System.out.println`, in Spring banner hay bật console log tùy tiện; log nên hướng sang file/stderr theo cơ chế đã kiểm thử. Cấu hình tệp trên chỉ minh họa hướng log ra file, không bảo đảm mọi thư viện đều im lặng trên stdout.

Nếu dùng stdio, client cần cấu hình lệnh khởi chạy process, đối số và môi trường theo hướng dẫn SDK/starter. Không dùng YAML của HTTP client để cố nối vào một server stdio.

### 6.3. Tránh dùng đồng thời hai vai trò ngoài ý muốn

Một dự án Spring Boot có thể nạp cả client và server starters nếu có chủ đích, nhưng rất dễ kéo thêm auto-configuration và endpoint không mong muốn. Hãy ghi rõ ứng dụng nào có vai trò **MCP Client**, ứng dụng nào **MCP Server**, cấu hình starter và profiles tương ứng. Tại production, chỉ công bố những endpoint và tools thực sự cần.

## 7. Profile và việc tích hợp `ChatClient`

MCP Client tìm được tool chưa chắc tool đã sẵn cho mô hình. `ChatClient` cần được cung cấp các `ToolCallback`/`ToolCallbackProvider` phù hợp với ứng dụng và phiên bản Spring AI.

Ví dụ minh họa ý tưởng gắn MCP tools:

```java
@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient assistant(ChatClient.Builder builder,
                         ToolCallbackProvider mcpToolProvider) {
        return builder
                .defaultToolCallbacks(mcpToolProvider)
                .build();
    }
}
```

Trên từng profile, provider có thể mang một tập tool khác nhau:

| Profile | Nguồn `ToolCallbackProvider` | Mục đích |
|---|---|---|
| `dev` | MCP Client kết nối sandbox/local | Thử luồng mô hình → tool → backend giả |
| `test` | Fake provider/mocks với kết quả cố định | Kiểm thử logic chọn tool và xử lý phản hồi |
| `prod` | MCP Client remote đã xác thực | Gọi tool thật theo quyền người dùng |

Có thể tạo bean profile riêng với `@Profile("test")`, `@Profile("!test")` hoặc điều kiện theo thuộc tính. Tuy nhiên, cần tránh khai báo **hai bean cùng loại** khi nhiều profile đồng thời được bật. Nếu tích hợp MCP Client qua starter, cách nó sinh provider, cách quản lý đồng bộ/bất đồng bộ và tên bean có thể khác giữa các release; hãy kiểm tra API và danh sách beans thực tế.

Ví dụ provider giả chỉ dùng khi test:

```java
@TestConfiguration
@Profile("test")
class TestToolsConfiguration {

    @Bean
    ToolCallbackProvider fakeOrderToolProvider() {
        return MethodToolCallbackProvider.builder()
                .toolObjects(new FakeOrderTools())
                .build();
    }
}
```

`FakeOrderTools` là lớp fixture do bài kiểm thử cung cấp. Tên/constructor của các adapter được minh họa theo API phổ biến của Spring AI; trong dự án cụ thể cần dùng đúng package và bản đã khóa. Một test `@SpringBootTest` có thể cần `@Import(TestToolsConfiguration.class)` vì `@TestConfiguration` không tự được quét như component thông thường.

**Ranh giới an toàn:** Profile có thể giới hạn loại tool được công bố, nhưng server/backend phải phân quyền thật. Kể cả khi ứng dụng bật `prod`, model chỉ nên nhận những tool cần thiết cho request và dữ liệu đầu ra phải được kiểm tra theo người dùng.

## 8. Quản lý bí mật và thông tin cấu hình nhạy cảm

Ứng dụng Spring AI MCP có thể dùng nhiều loại credential:

| Bí mật | Dùng ở đâu | Vị trí lưu phù hợp |
|---|---|---|
| API key của nhà cung cấp model | `ChatModel` client | Secret manager, workload identity hoặc environment injection |
| Access token tới MCP Server remote | MCP HTTP transport | Secret manager/token provider; gắn vào kết nối bằng cơ chế xác thực của client |
| Credential backend | MCP Server gọi đơn hàng, kho, database | Secret riêng của MCP Server, quyền tối thiểu |
| Chứng chỉ TLS/mTLS | HTTP client/server/gateway | Secret mount hoặc hạ tầng quản lý certificate |
| Khóa ký/giải mã | Xác thực và dữ liệu nhạy cảm | Secret manager, rotate theo quy trình |

Không ghi token thật vào `application-prod.yml`, test fixture, stack trace, screenshot hoặc log. Trong Kubernetes, ConfigMap phù hợp cho cấu hình **không bí mật** còn Secret/external secret manager là nơi nạp credential; Kubernetes Secret cũng cần cấu hình RBAC và mã hóa lưu trữ phù hợp, không nên coi việc dùng Secret là đã hoàn tất bảo vệ.

Ví dụ một property bắt buộc có giá trị ngoài repo:

```yaml
app:
  downstream:
    base-url: ${ORDERS_API_BASE_URL}
```

Khi thiếu biến, startup hoặc lúc bind property nên fail rõ ràng. Tùy cách sử dụng `@ConfigurationProperties` và validation, một placeholder có thể chưa được resolve cho đến khi bean được tạo; muốn fail fast thì cần kiểm tra bắt buộc ngay lúc khởi động.

**Không nhầm cơ chế auth MCP với `spring.profiles.active`.** Profile chỉ quyết định giá trị cấu hình; không xác thực người gửi tool call và không tự chuyển danh tính người dùng cuối sang backend. Authorization phải được thực hiện trong MCP Server/backend, kể cả khi tài khoản service có thể gọi endpoint.

## 9. Kiểm thử theo từng tầng và profile

### 9.1. Unit test — không cần model hoặc MCP Server thật

Với hàm chuyển đổi dữ liệu `get_order_status`, kiểm thử parser, validation, policy và xử lý lỗi bằng dữ liệu cố định. Không gọi model hoặc hệ thống thật. Với các class chỉ là Java thường, unit test thậm chí không cần Spring context.

### 9.2. Spring context test — xác minh profile test đang được dùng

Ví dụ:

```java
@SpringBootTest
@ActiveProfiles("test")
class ProfileIsolationTest {

    @Autowired
    Environment environment;

    @Test
    void doesNotEnableRemoteMcpClient() {
        assertThat(environment.getProperty("spring.ai.mcp.client.enabled"))
                .isEqualTo("false");
    }
}
```

Bài test cần có JUnit, AssertJ và các dependency test thích hợp. Nếu context của ứng dụng yêu cầu `ChatModel`, database hoặc `ToolCallbackProvider`, hãy thay bằng fake/mocks tương ứng để bài test chỉ kiểm chứng profile. Mục tiêu của test này là **chặn kết nối ngoài ý muốn**, không chứng minh giao thức MCP hoạt động.

### 9.3. Integration test — kiểm tra giao thức MCP thật trên môi trường cô lập

Một bài integration test đúng nghĩa cần một MCP Server test thực sự được chạy (process/container hoặc ứng dụng fixture), client tương thích với transport và thông số kết nối riêng. Có thể dùng port động và cấp URL qua `@DynamicPropertySource` hoặc dynamic properties khác phù hợp với Spring Boot đang dùng.

Bộ ca thử nên gồm:

1. MCP Client kết nối/khởi tạo thành công theo revision đã chọn.
2. `tools/list` công bố đúng tên và schema của `get_order_status`.
3. `tools/call` trả dữ liệu cố định với tham số hợp lệ.
4. Sai tham số bị từ chối có thông báo có thể chẩn đoán.
5. Không có quyền truy cập đơn hàng thì server từ chối ngay cả khi tool được công bố.
6. Server đóng kết nối, trả lỗi hoặc quá timeout: ứng dụng không bịa kết quả.
7. Nếu cần, kiểm tra `resources/read` và `prompts/get` vì resources/prompts không tự thành tool calling.
8. Xác nhận runtime `ChatClient` chuyển yêu cầu tool qua MCP Client và đưa kết quả về model, bằng mô hình giả có thể điều khiển.

Không dùng API model trả phí hay thông tin sản xuất trong bộ kiểm thử mặc định. Nếu cần test end-to-end với model thật, dùng profile và credential test riêng, hạn chế chi phí, thời gian và quyền dữ liệu.

### 9.4. Kiểm tra deployment và smoke test

Ở môi trường staging/production, một smoke test nên tối thiểu kiểm tra:

- Ứng dụng chọn đúng Spring profile và endpoint; endpoint không chứa `localhost` nếu server nằm ở nơi khác.
- MCP transport, revision/mode và capability phù hợp server đối tác.
- Health endpoint phản ánh ứng dụng đang sống; thêm kiểm tra readiness cho dependency thiết yếu theo yêu cầu hệ thống.
- Credential được cấp đúng scope; một yêu cầu không đủ quyền không đọc được dữ liệu.
- Tool gọi được qua `ChatClient`; khi backend lỗi, bot trả lỗi hợp lý.
- Các log/traces không chứa token, dữ liệu cá nhân, nội dung prompt nhạy cảm.

## 10. Giới hạn các thao tác có tác dụng phụ theo môi trường

MCP tools có thể đọc dữ liệu, nhưng cũng có thể tạo đơn, hoàn tiền hoặc gửi thông báo. Cách công bố và thực thi tool nên tùy mức độ rủi ro:

```mermaid
flowchart TD
    U["Yêu cầu từ người dùng"] --> A["ChatClient chọn tool"]
    A --> G{"Tool được phép<br/>theo policy?"}
    G -->|"Không"| X["Từ chối và giải thích"]
    G -->|"Có"| H{"Thao tác ghi?<br/>Cần xác nhận?"}
    H -->|"Có"| C["Xin xác nhận hợp lệ"]
    H -->|"Không"| M["MCP Client gọi server"]
    C --> M
    M --> S["MCP Server kiểm tra quyền + dữ liệu"]
    S --> B["Backend thực thi"]
```

Ví dụ có thể dùng feature flag cấu hình theo profile để **ẩn tool ghi khỏi mô hình** khi dev/test. Tuy nhiên:

- Feature flag phải được mã kiểm tra; khai báo YAML là chưa đủ.
- Bảo vệ ở tầng `ChatClient` chưa đủ nếu client khác có thể gọi MCP Server trực tiếp.
- Phân quyền và kiểm tra tác động phải ở MCP Server/backend.
- Với thao tác ghi, cần đánh giá cơ chế chống gọi trùng khi retry/timeout, ví dụ idempotency key.
- Tránh đưa policy “production cho phép tất cả” vào profile; production thường yêu cầu kiểm soát chặt hơn.

## 11. Các lỗi cấu hình thường gặp và cách chẩn đoán

| Dấu hiệu | Khả năng nguyên nhân | Kiểm tra/xử lý |
|---|---|---|
| Test chạy nhưng gọi sang MCP production | `prod` vô tình đang active, config từ environment ghi đè `test` | In profile **không bí mật**, kiểm tra `@ActiveProfiles` và resolved URL; chặn mạng production ở CI |
| Client connect thất bại dù URL đúng | Protocol revision, transport hoặc endpoint sai | So sánh cấu hình hai phía; kiểm tra `/mcp`, mode legacy/modern và server logs |
| Dev hoạt động nhưng container không kết nối | Dùng `localhost` trong container, DNS/service khác nhau | Cấp hostname service bằng env/config của deployment |
| `ChatClient` không có tool | Provider chưa được đăng ký, tool bị lọc, client chưa discovery | Kiểm tra `tools/list` rồi xem `ToolCallbackProvider` và tool definitions cho model |
| Test báo lỗi thiếu model bean | Tắt MCP Client nhưng vẫn khởi động `ChatClient` cần `ChatModel` | Khai báo fake model/test configuration tương thích |
| Startup thất bại vì thiếu secret | Biến môi trường chưa được cấp hoặc binding yêu cầu | Cấp secret qua hạ tầng; không thêm token thật vào YAML |
| Stdio server hỏng JSON-RPC | Banner/log in ra stdout hoặc process command sai | Redirect logging, tắt banner, kiểm tra command/args/env |
| Production ghi thông tin nhạy cảm | Sao chép mức DEBUG hoặc HTTP dump từ dev | Giới hạn log, mask token/prompt/results, rà soát sink |
| Một profile bật nhưng cấu hình khác được dùng | Nhiều profile active, property source ưu tiên cao hơn | Kiểm tra environment/CLI/config import và thứ tự nguồn |
| Tool trả `403` | Token thiếu, scope sai hoặc bản ghi không thuộc user | Phân biệt lỗi kết nối với authorization tại MCP Server/backend |

### Chẩn đoán có trình tự

Khi sự cố xảy ra, kiểm tra theo thứ tự: **profile đang active → giá trị config đã resolve → dependency/transport → endpoint/network/auth → MCP discovery → tool callback và `ChatClient` → nghiệp vụ**. Cách đi theo ranh giới này tránh nhầm lỗi kết nối thành lỗi mô hình.

## 12. Thực hành: ba cấu hình cho một trợ lý đơn hàng

**Bối cảnh:** `support-assistant` có MCP Client và `orders-mcp-server` công bố `get_order_status(orderId)`.

### Bước 1 — Tạo cấu hình chung

Trong `application.yml`, đặt tên ứng dụng, cấu hình quan sát tối thiểu và khóa chức năng `allow-write-tools=false`. Cố gắng để common không chứa hostname riêng môi trường hoặc credential.

### Bước 2 — Thiết lập dev

- Chạy `orders-mcp-server` cục bộ bằng transport đã thống nhất.
- Trỏ `application-dev.yml` đến địa chỉ local; xác nhận mode tương thích.
- Gửi yêu cầu “Kiểm tra đơn DH-42” và xác thực trace thấy `tools/list`, `tools/call`, kết quả nghiệp vụ.
- Cố tình tắt MCP Server và quan sát lỗi; chatbot phải thông báo không truy xuất được trạng thái thay vì đoán.

### Bước 3 — Thiết lập test

- Dùng `@ActiveProfiles("test")` cho context tests.
- Tắt remote MCP Client nếu test không cần giao thức; dùng fake tool provider/model.
- Với integration test, chạy fixture MCP Server và inject URL động.
- Kiểm tra một ca không đủ quyền, một ca sai tham số, một ca timeout.

### Bước 4 — Thiết lập production

- Cấp `MCP_ORDERS_BASE_URL` từ cấu hình triển khai và cấp token bằng hệ thống secret.
- Xác thực transport HTTP/TLS; áp dụng quyền theo người dùng và giới hạn quyền backend.
- Đảm bảo `prod` là profile môi trường chính; không bật `dev` đồng thời.
- Smoke test chỉ dùng đơn hàng test hoặc dữ liệu được cấp phép; xác minh quan sát và quy tắc lỗi.

### Bước 5 — So sánh hành vi

| Kiểm tra | Dev | Test | Production |
|---|---|---|---|
| MCP endpoint phù hợp | `localhost`/sandbox | Fixture hoặc không kết nối | Internal DNS/HTTPS |
| Dữ liệu/secret đúng loại | Giả/sandbox | Fake/test secret | Secret triển khai |
| Tool discovery | PASS | PASS với integration test | PASS với smoke test |
| Thử timeout | Thủ công hoặc fault injection | Tự động, lặp lại | Theo kế hoạch và cảnh báo |
| Quyền truy cập | Cố định theo sandbox | Ca cho phép và từ chối | Kiểm tra theo danh tính, vai trò, tài nguyên |
| Việc gọi tool qua `ChatClient` | Quan sát log dev | Assert với fake model | Tracing/metrics đã làm sạch dữ liệu |

Kết quả mong muốn: **cùng một mã ứng dụng** có thể chạy đúng theo môi trường, trong khi từng profile kiểm soát endpoint, thành phần kết nối và chế độ bảo vệ phù hợp.

## 13. Checklist trước khi merge hoặc triển khai

- [ ] Tệp `application.yml` chỉ chứa cấu hình dùng chung, không chứa bí mật.
- [ ] `dev`, `test` và `prod` có mục tiêu rõ ràng; môi trường build/test không nạp endpoint production.
- [ ] `application-prod.yml` dùng biến môi trường/secret manager; biến bắt buộc thiếu sẽ được phát hiện.
- [ ] Cả client và server đều dùng đúng MCP protocol mode và transport; URL/endpoint đã được kiểm tra thực tế.
- [ ] `ChatClient` có tool callbacks phù hợp, không vô tình expose tool vượt quyền.
- [ ] MCP Server kiểm tra quyền theo người dùng và tài nguyên; feature flag không bị coi là authorization.
- [ ] Stdio không in log lên stdout; HTTP production dùng kết nối và cơ chế xác thực được bảo vệ.
- [ ] Unit test không lệ thuộc model/MCP thật; integration test có fixture và timeout rõ ràng.
- [ ] Smoke test đã kiểm tra discovery, tool call, lỗi sai tham số, thiếu quyền và kết nối thất bại.
- [ ] Log, metrics và traces không chứa secret hay dữ liệu khách hàng nhạy cảm.
- [ ] Version Spring Boot, Spring AI BOM, MCP Java SDK, protocol revision và config properties được ghi nhận cho bản triển khai.

## Kết luận

Trong `SPRING_AI_MCP`, tách Spring profiles là cách quản trị **nơi ứng dụng chạy và những phụ thuộc nó được phép sử dụng**. Cấu hình chung giữ logic ổn định; `dev` phục vụ phát triển với sandbox, `test` tạo thử nghiệm lặp lại được, và `prod` nạp endpoint cùng quyền truy cập thật qua hạ tầng triển khai. MCP Server/Client vẫn phải tương thích về **protocol và transport**; `ChatClient` vẫn cần wiring tool callbacks; MCP Server và backend vẫn phải kiểm soát quyền độc lập với profile.

Tài liệu tham khảo để đối chiếu với **đúng phiên bản trong dự án**:

- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): cách kích hoạt profile, tệp theo profile và ràng buộc cấu hình.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): ưu tiên property sources và cấu hình bên ngoài ứng dụng.
- [Spring AI — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html): thuộc tính kết nối MCP Client và transports.
- [Spring AI — MCP Server Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html): starter server và thuộc tính công bố transport.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallback`, `ToolCallbackProvider` và tích hợp model.
- [Model Context Protocol Specification](https://modelcontextprotocol.io/specification/): hợp đồng MCP và thay đổi theo protocol revision.
