# Chuẩn bị mô hình AI và quản lý thông tin kết nối ngoài mã nguồn

Trong chương **Chuẩn bị môi trường và cấu hình dự án** của module **SPRING_AI_MCP**, chúng ta thiết lập nền tảng để ứng dụng Spring AI sử dụng **Model Context Protocol (MCP)**: một mô hình hội thoại có khả năng gọi công cụ, MCP Client kết nối tới MCP Server và cách cung cấp **API key, URL, đường dẫn chương trình, token** mà không ghi bí mật vào mã nguồn.

Mục tiêu của bài là xây dựng một ứng dụng có thể thay đổi môi trường chạy và nhà cung cấp mô hình thông qua cấu hình. Khi cần kết nối MCP Server cục bộ bằng `stdio` hoặc server từ xa bằng Streamable HTTP, người vận hành chỉ cần cấp đúng cấu hình và quyền truy cập. Ứng dụng vẫn có thể dùng `ChatClient` để điều phối yêu cầu, nhưng phải phân biệt lỗi mô hình với lỗi kết nối MCP và phải kiểm soát công cụ nào được phép gọi.

> Các ví dụ dùng phong cách cấu hình **Spring AI 1.x** với Spring Boot. Artifact, property và API cụ thể có thể thay đổi giữa các bản Spring AI/MCP Java SDK. Luôn đối chiếu hướng dẫn đúng phiên bản trước khi áp dụng vào dự án đang chạy. Tên model, địa chỉ và đường dẫn dưới đây là **giá trị minh họa**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Chọn mô hình chat phù hợp để Spring AI gọi công cụ qua MCP.
2. Giải thích trách nhiệm riêng của model provider, `ChatClient`, MCP Client và MCP Server.
3. Khai báo dependency và cấu hình tối thiểu để một ứng dụng Spring AI có model và MCP Client.
4. Đưa API key, endpoint, lệnh chạy server, đường dẫn JAR và thông tin xác thực ra ngoài mã nguồn.
5. Dùng biến môi trường, Spring profiles và hệ thống quản lý bí mật theo môi trường.
6. Chọn `stdio` hoặc Streamable HTTP dựa trên cách triển khai server; hiểu ranh giới xác thực và phân quyền.
7. Kiểm tra nhanh cấu hình bằng tình huống thành công, thiếu bí mật, lỗi kết nối, model không hỗ trợ tool calling và quyền truy cập bị từ chối.

## 2. Kiến trúc cần chuẩn bị

Ứng dụng Spring AI thường phối hợp hai loại kết nối **độc lập**:

- **Kết nối tới model provider**: `ChatClient` làm việc với một `ChatModel` để gửi hội thoại và nhận câu trả lời hoặc yêu cầu gọi công cụ.
- **Kết nối tới MCP Server**: MCP Client khám phá tools, resources, prompts và thực hiện các phương thức MCP tương ứng qua transport đã chọn.

`ChatClient` không thay thế MCP Client. MCP Client cũng không phải nhà cung cấp mô hình AI. MCP Server có thể hoạt động hoàn toàn không cần API key của model provider.

```mermaid
flowchart LR
    U[Người dùng] --> A[Ứng dụng Spring Boot]
    A --> CC[Spring AI ChatClient]
    CC <-->|API model + credentials| L[ChatModel / Nhà cung cấp AI]
    A --> C[MCP Client]
    C <-->|stdio hoặc Streamable HTTP| S[MCP Server]
    S --> T[Tools]
    S --> R[Resources]
    S --> P[Prompts]
    CC <-->|Tool callback khi được cấu hình| A
```

**Luồng tiêu biểu:** người dùng hỏi trạng thái một đơn hàng; mô hình nhận danh mục công cụ được ứng dụng cho phép; mô hình đề xuất gọi `lookup_order`; Spring AI chuyển lời gọi qua MCP Client đến MCP Server; kết quả trở về hội thoại để mô hình soạn câu trả lời. Kết quả này đòi hỏi **cả model hỗ trợ tool calling** lẫn **kết nối MCP hoạt động**.

| Thành phần | Thứ cần chuẩn bị | Lỗi điển hình |
|---|---|---|
| `ChatModel` | Provider, model ID, credential, endpoint, hạn mức | `401`, model không tồn tại, hết quota, model không hỗ trợ công cụ |
| Spring AI `ChatClient` | Bean model, tool callback, hướng dẫn hệ thống | Không thấy tool, đăng ký nhầm tool, xung đột bean |
| MCP Client | Transport, tên connection, URL hoặc command, lifecycle | Không kết nối được, timeout, sai protocol/transport |
| MCP Server | Công cụ được đăng ký, cấu hình đọc dữ liệu, xác thực và quyền | `tools/list` rỗng, `tools/call` thất bại, `403` |
| Hạ tầng cấu hình | Biến môi trường, profile, secret store, quyền file | Thiếu biến, lộ khóa, dùng nhầm endpoint production |

## 3. Chọn mô hình AI có thể gọi công cụ

Trong bài học MCP, **không phải chat model nào cũng phù hợp**. Nếu ứng dụng muốn để mô hình quyết định gọi MCP tool, model và tích hợp provider cần hỗ trợ **tool/function calling**. Một model chỉ sinh văn bản nhưng không hỗ trợ lệnh gọi công cụ có thể vẫn trả lời hội thoại thông thường nhưng không thực hiện được quy trình gọi `tools/call`.

### 3.1. Tiêu chí lựa chọn

| Tiêu chí | Câu hỏi đánh giá | Tác động đến dự án MCP |
|---|---|---|
| Tool calling | Model và API provider có hỗ trợ gọi tool không? | Bắt buộc cho luồng mô hình chủ động gọi MCP tool |
| Độ chính xác khi chọn tool | Model có lựa chọn đúng công cụ, điền tham số đúng schema? | Giảm gọi nhầm và lỗi tham số |
| Cửa sổ ngữ cảnh | Có đủ chứa câu hỏi, tool descriptions và kết quả? | Danh mục công cụ lớn làm tăng số token |
| Chi phí/độ trễ | Thời gian và ngân sách cho nhiều lượt gọi là bao nhiêu? | Một yêu cầu có thể gồm gọi model, gọi tool, rồi gọi model lần nữa |
| Dữ liệu và lưu trú | Thông tin nào được gửi tới provider, lưu ở đâu? | Quyết định dữ liệu nào được phép đưa vào prompt/tool response |
| Hạn mức | Có rate limit/quota và cơ chế retry phù hợp không? | Tránh lỗi khi tải cao hoặc nhiều request song song |
| Tương thích SDK | Spring AI starter của provider có hỗ trợ model/feature cần dùng? | Ảnh hưởng đến triển khai `ChatClient` và tool callback |

Có thể dùng provider thương mại hoặc model chạy trong hạ tầng riêng, miễn tích hợp chat của Spring AI và khả năng gọi tool đáp ứng yêu cầu. **MCP không bắt buộc một provider hay model ID cụ thể.** Việc chọn nhà cung cấp mô hình tách biệt với việc MCP Server chạy qua `stdio` hoặc HTTP.

### 3.2. Dùng một model phù hợp với giai đoạn phát triển

Ở môi trường phát triển, nên bắt đầu bằng model có khả năng gọi công cụ được provider công bố, có quyền truy cập hợp lệ và chi phí thử nghiệm kiểm soát được. Ví dụ cấu hình dùng model `gpt-4o-mini` minh họa API OpenAI; khi triển khai phải kiểm tra model ID này còn khả dụng trong tài khoản và phiên bản API đang sử dụng hay không. Model ID có thể được đổi bằng biến môi trường, giúp kiểm thử và nâng cấp mà không sửa Java.

Đặt giới hạn thực tế cho **thời gian phản hồi, số lần gọi tool và số token đầu ra** ở lớp ứng dụng/provider khi SDK hỗ trợ. Với tool thay đổi dữ liệu, dù model chọn đúng công cụ, backend vẫn phải kiểm tra quyền, tham số và yêu cầu xác nhận của người dùng.

## 4. Tạo dự án và dependency tối thiểu

Một ứng dụng Spring Boot cần ít nhất các mảnh ghép:

- Spring AI starter cho **model provider** được chọn.
- Spring AI **MCP client starter** khi ứng dụng đóng vai trò client gọi server.
- Web starter chỉ khi ứng dụng có REST API hoặc giao diện HTTP; **ứng dụng MCP Client dùng stdio không tự động cần Web starter**.
- Driver và thư viện nghiệp vụ chỉ khi tool/server thực tế cần truy cập dữ liệu.

Ví dụ Maven sau minh họa Spring AI BOM cùng hai starter, không ghim một phiên bản tùy ý:

```xml
<properties>
    <!-- Chọn phiên bản Spring AI tương thích với Spring Boot đang dùng. -->
    <spring-ai.version>REPLACE_WITH_TESTED_VERSION</spring-ai.version>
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
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
</dependencies>
```

**Ghi nhớ vai trò:** `spring-ai-starter-model-openai` cấu hình kết nối tới một nhà cung cấp mô hình ví dụ; `spring-ai-starter-mcp-client` giúp kết nối MCP Server. Nếu dùng provider khác, cần starter model khác và bộ thuộc tính riêng của provider đó. Không thêm MCP server starter vào ứng dụng client chỉ vì muốn gọi tool. Một ứng dụng đóng vai trò **MCP Server** sẽ có dependency và cấu hình server riêng.

Nên dùng bộ phiên bản Spring Boot, Spring AI và MCP Java SDK đã được kiểm thử cùng nhau. Khi nâng cấp, đặc biệt kiểm tra tên property, cách tạo tool callbacks, transport và cách xử lý danh mục công cụ nhiều trang.

## 5. Quản lý cấu hình và bí mật ngoài mã nguồn

### 5.1. Phân loại thông tin

Không phải mọi giá trị cấu hình đều là bí mật, nhưng tất cả nên tách khỏi phần xử lý nghiệp vụ khi cần thay đổi theo môi trường:

| Giá trị | Ví dụ | Có phải bí mật? | Nơi cấp phù hợp |
|---|---|---|---|
| Model API key | `OPENAI_API_KEY` | **Có** | Secret manager hoặc biến môi trường được bảo vệ |
| MCP HTTP access token | `MCP_ACCESS_TOKEN` | **Có** | Secret manager, token động hoặc cơ chế xác thực được tích hợp |
| Endpoint của provider | `AI_PROVIDER_BASE_URL` | Thường không, nhưng có thể là nội bộ | Cấu hình từng môi trường |
| MCP Server URL | `MCP_SERVER_URL` | Thường không; tránh lộ địa chỉ nội bộ | Profile/biến môi trường |
| Đường dẫn JAR cục bộ | `MCP_SERVER_JAR_PATH` | Thường không | Biến môi trường hoặc launch config |
| Model ID | `AI_CHAT_MODEL` | Không | Cấu hình theo môi trường |
| Tenant/namespace | `MCP_TENANT` | Có thể nhạy cảm theo ngữ cảnh | Cấu hình được quản lý; quyền cần kiểm tra ở backend |

API key và token **không được** đặt trực tiếp trong Java, commit lên Git, ghi vào sơ đồ URL hoặc đưa vào prompt cho mô hình. Tách cấu hình cũng làm cho việc đổi thông tin xác thực, chuyển môi trường và thay provider dễ quản lý hơn.

### 5.2. Cấu hình model qua biến môi trường

Ví dụ `src/main/resources/application.yml` của ứng dụng **client**:

```yaml
spring:
  application:
    name: commerce-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL:gpt-4o-mini}
```

Ý nghĩa:

- `${OPENAI_API_KEY}`: yêu cầu biến môi trường có tên `OPENAI_API_KEY`. Ứng dụng không cần lưu giá trị khóa vào mã nguồn.
- `${AI_CHAT_MODEL:gpt-4o-mini}`: nếu chưa có biến, dùng model ID mặc định để tiện phát triển. **Không đặt giá trị mặc định cho API key bí mật**.
- Khi dùng endpoint tương thích với API của provider khác hoặc hạ tầng riêng, khai báo thuộc tính base URL phù hợp theo starter/version và cấu hình xác thực tương ứng. Không cho rằng đổi URL là đủ để mọi API tương thích nhau.

Spring Boot có thể lấy cấu hình từ nhiều property sources như file YAML, biến môi trường, command-line arguments và các nguồn cấu hình tích hợp khác. Giá trị có thể được ghi đè tùy mức ưu tiên và cách khởi chạy. Dùng cú pháp placeholder giúp thể hiện rõ cấu hình bên ngoài nào là bắt buộc.

### 5.3. Cách cấp biến môi trường

Khi chạy từ **IDE**, cấu hình biến môi trường tại Run/Debug Configuration. Trong **container**, dùng secret injection hoặc môi trường được orchestrator cấp; trong **CI/CD**, dùng kho secret của hệ thống thay vì ghi literal key trong pipeline. Trên máy phát triển, dùng cơ chế quản lý secret hoặc biến môi trường phiên chạy với quyền truy cập giới hạn.

Ví dụ cách chạy ứng dụng khi biến đã được cấp bởi môi trường:

```text
OPENAI_API_KEY       = <được secret store cấp khi chạy>
AI_CHAT_MODEL        = gpt-4o-mini
MCP_SERVER_URL       = https://mcp.example.internal/mcp
```

Các giá trị trong dấu ngoặc nhọn chỉ minh họa; **không sao chép khóa thật vào tài liệu, commit hoặc log**.

**Lưu ý về file `.env`:** Spring Boot không tự động nạp mọi file `.env` chỉ vì file đó nằm cạnh `application.yml`. Nếu dùng `.env` cho phát triển, cần cơ chế nạp riêng của IDE, launcher hoặc thư viện tích hợp. File chứa secret phải được loại khỏi Git, hạn chế quyền đọc và có kế hoạch thay thế/thu hồi nếu vô tình lộ. Không nên dựa vào `.gitignore` như biện pháp duy nhất vì file đã được Git theo dõi sẽ không tự ngừng theo dõi.

### 5.4. Spring profiles: local và production

Có thể cấu hình phần chung trong `application.yml`, phần riêng theo môi trường trong `application-local.yml` và `application-prod.yml`. Ví dụ tách model ID khỏi thông tin xác thực:

```yaml
# application-local.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${AI_CHAT_MODEL:gpt-4o-mini}
```

```yaml
# application-prod.yml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${AI_CHAT_MODEL}
```

Kích hoạt một profile qua `SPRING_PROFILES_ACTIVE` hoặc cơ chế khởi chạy Spring Boot. **Không hardcode `spring.profiles.active` trong file profile riêng**. Ở production, yêu cầu cấp rõ model ID, credential và endpoint để giảm nguy cơ chạy nhầm giá trị minh họa.

Profile giúp **chọn cấu hình**, không phải lớp bảo mật. Mọi bí mật thực vẫn nên do biến môi trường hoặc hệ thống quản lý bí mật an toàn cung cấp.

## 6. Chuẩn bị kết nối MCP Server chạy cục bộ qua stdio

Với `stdio`, MCP Client khởi chạy một tiến trình server và trao đổi giao thức qua stdin/stdout của tiến trình đó. Đây là lựa chọn phù hợp khi tool chạy tại máy của ứng dụng và host có thể quản lý vòng đời tiến trình con.

Ví dụ bổ sung vào YAML **của ứng dụng client**:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            commerce-local:
              command: java
              args:
                - -jar
                - ${MCP_SERVER_JAR_PATH}
```

Lưu ý:

1. `MCP_SERVER_JAR_PATH` là đường dẫn **tới JAR server đã được build trước**, được cấp ở máy chạy ứng dụng.
2. Lệnh `java` cần có trong `PATH` của tiến trình host, hoặc cần khai báo đường dẫn executable hợp lệ.
3. `type: SYNC` minh họa mô hình client đồng bộ ở một dòng Spring AI hỗ trợ thuộc tính này; nếu dùng client bất đồng bộ, chọn API, callback và cấu hình tương ứng.
4. MCP Server chạy stdio cần dành **stdout cho thông điệp MCP**. Banner, debug print hoặc log ứng dụng ghi ra stdout có thể làm hỏng JSON-RPC; chuyển log sang stderr hoặc đích được hỗ trợ.
5. Không truyền API key qua tham số command line nếu có cơ chế an toàn hơn, vì command line đôi khi xuất hiện trong lịch sử, công cụ quan sát tiến trình hoặc log khởi động.

Ở triển khai thực tế, có thể chạy MCP Server bằng một executable khác, chẳng hạn Node.js, Python hoặc lệnh do vendor cung cấp. Client chỉ cần đúng command, args và môi trường được cấp cho tiến trình. **Chú ý không tự cho phép chạy lệnh do người dùng hoặc mô hình tự tạo**; command và executable phải được quản trị viên ứng dụng chỉ định.

### 6.1. Điều gì phải sẵn sàng trước khi host khởi động?

- Đã cài runtime chạy server (ví dụ Java phù hợp) và có quyền thực thi file.
- Đã cung cấp đường dẫn server hợp lệ trên **đúng máy/container** chạy MCP Client.
- Đã cấp các biến môi trường mà MCP Server cần (ví dụ credential truy cập database) cho tiến trình server theo nguyên tắc quyền tối thiểu.
- MCP Server đã đăng ký ít nhất năng lực cần dùng (ví dụ `tools`), và code xử lý lời gọi có thể truy cập dữ liệu nghiệp vụ.
- Host có chính sách timeout, dừng tiến trình con và khởi động lại khi mất kết nối.

MCP Server không nhất thiết phải kết nối đến provider AI. Nếu server chỉ cung cấp `lookup_order` để đọc dữ liệu đơn hàng, credential của provider nên nằm ở ứng dụng **host/chat**, còn credential database (nếu có) thuộc server theo quyền riêng.

## 7. Chuẩn bị kết nối MCP Server từ xa qua HTTP

Khi MCP Server được triển khai như dịch vụ dùng chung qua mạng, có thể dùng **Streamable HTTP**, nếu cả MCP Java SDK và Spring AI starter đang dùng đều hỗ trợ transport này.

Ví dụ cấu hình client ở nhánh Spring AI hỗ trợ tên property `streamable-http`:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            commerce-remote:
              url: ${MCP_SERVER_URL}
```

Biến môi trường minh họa:

```text
MCP_SERVER_URL = https://mcp.example.internal/mcp
```

**Phải kiểm tra đường dẫn endpoint thực tế của MCP Server.** URL chính xác có thể bao gồm đường dẫn định tuyến như `/mcp` và khác giữa các triển khai; không lấy mặc định tên đường dẫn từ ví dụ để suy ra mọi server đều giống nhau.

### 7.1. Bảo mật kết nối HTTP

Ngoài URL, một MCP Server từ xa có thể yêu cầu OAuth/access token hoặc cơ chế xác thực khác được server công bố và hạ tầng hỗ trợ. **Không giả định** starter nào cũng có thuộc tính YAML để truyền arbitrary Authorization headers cho mọi transport. Cách gắn token/header, cơ chế cấp lại token và OAuth phụ thuộc phiên bản MCP Java SDK/Spring AI và chính sách server; cấu hình tại transport hoặc lớp bảo mật phù hợp khi SDK hỗ trợ.

Với kết nối từ xa, cần:

- Ưu tiên **HTTPS**, kiểm tra chứng chỉ và host thực, không vô hiệu hóa TLS verification để sửa lỗi kết nối.
- Cấp credential qua secret manager hoặc token động; bảo vệ token khỏi log và nội dung gửi mô hình.
- Kiểm tra danh tính client, quyền user/tenant và phạm vi thao tác tại MCP Server; xác thực kết nối **không tự thay thế phân quyền từng tool**.
- Thiết lập timeout, giới hạn retry, quản lý session khi protocol/transport yêu cầu và xử lý ngắt kết nối.
- Không cho phép URL MCP được nhập tùy ý rồi tự động kết nối từ server-side nếu thiếu allowlist và kiểm soát truy cập mạng, để tránh SSRF hoặc truy cập hệ thống nội bộ trái phép.

### 7.2. So sánh cách vận hành

| Tiêu chí | `stdio` | Streamable HTTP |
|---|---|---|
| MCP Server chạy ở đâu? | Thường là tiến trình con do host khởi động | Dịch vụ tại một địa chỉ mạng |
| Cấu hình cốt lõi | `command`, `args`, environment | `url`, transport, security context |
| Quyền truy cập | Quyền OS của tiến trình, biến môi trường | TLS, xác thực client, quyền tenant/user |
| Cách phát hiện sự cố | Tiến trình chết, stdout lỗi, runtime thiếu | DNS/TLS/HTTP status, timeout, session |
| Phù hợp | Local tools, IDE/desktop, tích hợp đơn lẻ | Hạ tầng dịch vụ dùng chung, nhiều host |

Chọn transport dựa trên nơi chạy server và cách quản trị. **Hợp đồng tools/resources/prompts của MCP giữ nguyên về ý nghĩa**, còn cách truyền thông điệp và quản lý kết nối khác nhau.

## 8. Ghép cấu hình model và MCP Client trong cùng ứng dụng

Ví dụ sau là cấu hình **ứng dụng client dùng OpenAI model + MCP stdio** ở môi trường phát triển. Giá trị bí mật và đường dẫn thực tế đều được đưa ra ngoài:

```yaml
# application.yml — phần cấu hình dùng chung cho ứng dụng demo
spring:
  application:
    name: commerce-assistant
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${AI_CHAT_MODEL:gpt-4o-mini}
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            commerce-local:
              command: java
              args:
                - -jar
                - ${MCP_SERVER_JAR_PATH}
```

Một bean `ChatClient` có thể nhận tool callbacks từ MCP client integration. Ví dụ Java:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatClient assistant(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {

        return builder
                .defaultSystem(
                    "Trả lời dựa trên dữ liệu đã xác minh. "
                    + "Không tự bịa kết quả công cụ."
                )
                .defaultToolCallbacks(mcpToolCallbacks)
                .build();
    }
}
```

Đoạn ví dụ giả định Spring AI đã tạo đúng `ToolCallbackProvider` từ MCP Client. Nếu trong ứng dụng có nhiều provider, phải chọn đúng bean bằng qualifier/cấu hình tường minh để tránh gọi nhầm công cụ. Khi có thay đổi phiên bản SDK, phải kiểm tra API callback và hành vi nạp danh mục lại.

**Điểm cần phân biệt:** thêm `defaultToolCallbacks(...)` giúp cung cấp **tools** cho vòng gọi công cụ của mô hình. Nó **không tự đọc** mọi MCP resource hay **tự áp dụng** mọi MCP prompt. Host phải quyết định khi nào dùng `resources/read` hoặc `prompts/get` và đưa nội dung qua lớp kiểm tra tin cậy phù hợp.

### 8.1. Luồng thành công

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Spring AI Host
    participant M as ChatModel Provider
    participant C as MCP Client
    participant S as MCP Server
    A->>C: Khởi tạo kết nối
    C->>S: initialize + tools/list
    S-->>C: Capability + tool definitions
    U->>A: Kiểm tra đơn hàng DH-1001
    A->>M: Câu hỏi + định nghĩa tool được phép
    M-->>A: Tool call lookup_order(DH-1001)
    A->>C: Gọi tool callback
    C->>S: tools/call
    S-->>C: Thông tin đơn hàng
    A->>M: Tool result
    M-->>A: Câu trả lời
    A-->>U: Trả lời có căn cứ
```

Ở đây model provider chỉ nhận những thông tin được host gửi trong prompt và lời gọi tool; MCP Server có thể lưu dữ liệu nghiệp vụ mà model không biết cho tới khi tool được gọi và kết quả được chia sẻ. Vì vậy, hệ thống phải xác định dữ liệu nào được phép đi ra provider.

## 9. Quản trị bí mật theo vòng đời

Việc đưa key ra biến môi trường mới giải quyết nơi **khai báo**. Để an toàn khi vận hành, cần quản lý toàn bộ vòng đời:

1. **Tạo và cấp phát:** cấp API key/token ở hệ thống được phép, đúng mục đích và hạn mức; ưu tiên tài khoản dịch vụ hoặc danh tính có thể kiểm soát riêng từng môi trường.
2. **Phân phối:** dùng secret manager, runtime injection, hoặc kênh cấu hình đã được bảo vệ; không gửi qua chat, issue, tài liệu học tập hay commit.
3. **Sử dụng:** chương trình đọc key từ môi trường, sử dụng đúng provider/endpoint; không in giá trị khi khởi động hoặc trong exception.
4. **Theo dõi:** quan sát số lần gọi, quota, lỗi `401`/`403`, thời hạn token, chi phí và truy cập bất thường; loại bỏ trường bí mật khỏi trace.
5. **Xoay vòng/thu hồi:** thay key mà không cần sửa mã nguồn; triển khai quy trình cập nhật và thu hồi key cũ, kiểm tra hệ thống phục hồi sau khi cập nhật.

### 9.1. Secret trong Kubernetes hoặc môi trường điều phối

Container thường nhận cấu hình qua secret/environment injection hoặc secret volume. Chẳng hạn Kubernetes có thể ánh xạ một khóa vào biến `OPENAI_API_KEY` của pod. Tuy nhiên, **Kubernetes Secret không tự bảo đảm bí mật được mã hóa an toàn tại mọi nơi**; cần thiết lập quyền RBAC, bảo vệ etcd, encryption-at-rest và kiểm soát quyền truy cập tùy môi trường.

Trong CI/CD, chỉ cho job thật sự cần thiết đọc credential, tránh chạy step không đáng tin với quyền đọc secret. **Không đưa token vào artifact build hoặc image container.** Image được build một lần; các môi trường có thể dùng cùng image với cấu hình và secret riêng.

### 9.2. Kiểm soát log và quan sát hệ thống

Nên ghi:

- Tên cấu hình/connection logic, môi trường, transport, model ID và thời gian khởi động.
- Trạng thái có/không có credential, nhưng **không ghi giá trị credential**.
- Số lần gọi tool, loại lỗi, độ trễ và tỷ lệ thất bại, với dữ liệu đầu vào nhạy cảm đã được ẩn.
- Các thay đổi cấu hình có liên quan đến hành vi hệ thống khi sự cố phát sinh.

Không ghi nguyên văn `Authorization`, cookies, API key, token trong URI, toàn bộ MCP request chứa dữ liệu cá nhân hoặc tool response nhạy cảm. Ngoài log ứng dụng, cần kiểm tra access log của reverse proxy, APM và hệ thống tracing.

## 10. Kiểm tra cấu hình trước khi gọi công cụ

Bắt đầu bằng **kiểm tra nhanh có kiểm soát**, vì lỗi có thể xuất hiện ở nhiều tầng:

| Bước | Điều cần xác minh | Cách nhận biết kết quả |
|---|---|---|
| 1. Cấu hình | Profile đúng, các biến bắt buộc đã được cấp | Ứng dụng đọc được placeholder mà không cần key trong file |
| 2. Model | Bean `ChatModel` khởi tạo, provider chấp nhận key/model ID | Yêu cầu chat không dùng tool thành công |
| 3. MCP transport | Server local khởi chạy được hoặc server HTTP truy cập được | Kết nối và khởi tạo MCP thành công |
| 4. Khám phá | `tools/list` có đúng các tool dự kiến | Tên/schema tool hiện diện; không bỏ sót trang phân trang |
| 5. Đăng ký | `ChatClient` được gắn tool callback đúng | Tool được đưa cho model ở đúng phiên |
| 6. Thực thi | `tools/call` với tham số hợp lệ | Server trả kết quả được ứng dụng kiểm tra |
| 7. Phân quyền | User không có quyền không thao tác được | Backend từ chối theo chính sách |
| 8. Hoạt động lỗi | Timeout, server tắt, key sai | Ứng dụng báo lỗi đúng tầng, không tự bịa dữ liệu |

Đầu tiên thử chat đơn giản **không dùng tool** để xác minh model provider. Sau đó thử `tools/list` và gọi một tool **chỉ đọc** bằng dữ liệu giả lập. Cuối cùng kết hợp trong `ChatClient`. Cách làm này giúp xác định điểm lỗi mà không thực hiện thao tác nghiệp vụ có tác dụng phụ.

### 10.1. Mẫu phản hồi lỗi và cách chẩn đoán

**Tình huống A: chưa có API key mô hình.** Placeholder `${OPENAI_API_KEY}` không được giải quyết hoặc provider từ chối xác thực. Kiểm tra biến đã được cấp cho **tiến trình Java đang chạy**, chứ không chỉ tồn tại trong một terminal khác. Không sửa lỗi bằng cách ghi khóa vào Git.

**Tình huống B: model không hỗ trợ tool calling.** Chat cơ bản hoạt động nhưng mô hình không tạo được tool call hoặc provider từ chối schema. Đổi sang model/API tương thích và kiểm tra starter/provider. Không coi vấn đề này là do MCP Server nếu `tools/list` vẫn hợp lệ.

**Tình huống C: sai đường dẫn stdio.** Client không khởi chạy được `MCP_SERVER_JAR_PATH` hoặc thiếu executable `java`. Kiểm tra đường dẫn **trên máy host**, quyền chạy và runtime. Nếu server in banner vào stdout, cần sửa server logging.

**Tình huống D: HTTP endpoint sai hoặc không thể truy cập.** DNS, kết nối TCP, TLS, reverse proxy, path endpoint hoặc transport không khớp. Kiểm tra URL cấu hình, trạng thái server và loại transport. `401` thường liên quan xác thực, `403` thường liên quan quyền, trong khi `404` có thể là đường dẫn không đúng; ý nghĩa thực tế phụ thuộc server/proxy.

**Tình huống E: `ChatClient` không thấy tool.** Model và MCP Server đều hoạt động, nhưng không có callback đúng, server chưa công bố tool hoặc danh mục chỉ được tải một phần. Kiểm tra bean `ToolCallbackProvider`, kết quả `tools/list`, capability và khả năng phân trang của đúng phiên bản SDK.

**Tình huống F: tool chạy nhưng trả lỗi.** Phân biệt lỗi JSON-RPC/transport với lỗi nghiệp vụ thể hiện qua kết quả `tools/call`. Không đưa câu trả lời khẳng định cho người dùng khi chưa xác minh được kết quả thực.

### 10.2. Quản lý timeout và retry

Tối thiểu nên có giới hạn thời gian cho gọi model, khởi tạo/đọc danh mục MCP và thực thi tool. Giới hạn này có thể cần cấu hình riêng tại HTTP client, transport hoặc SDK tùy phiên bản.

- Với yêu cầu **chỉ đọc** và an toàn, retry có giới hạn kèm backoff có thể hữu ích.
- Với tool **có tác dụng phụ** như tạo đơn, thanh toán hoặc hủy yêu cầu, không retry mù quáng sau timeout. Cần kiểm tra idempotency và trạng thái nghiệp vụ trước.
- Khi provider model lỗi, MCP Server vẫn có thể hoạt động bình thường. Khi MCP Server lỗi, model vẫn có thể trả lời chung, nhưng không được bịa dữ liệu chỉ có thể lấy qua tool.

## 11. Thực hành: đưa cấu hình ra ngoài mã nguồn

**Bối cảnh:** xây dựng trợ lý tra cứu đơn hàng bằng Spring AI, kết nối model provider và MCP Server có tool `lookup_order(orderId)`. Chạy thử với MCP Server cục bộ; sau đó chuyển sang server HTTP mà không sửa logic Java.

### Phần A — Chuẩn bị ứng dụng

1. Tạo ứng dụng Spring Boot với dependency model provider và MCP Client tương thích.
2. Cấu hình `OPENAI_API_KEY` và `AI_CHAT_MODEL` từ môi trường; không ghi giá trị key trong file repository.
3. Tạo cấu hình `stdio` cho `commerce-local` với `MCP_SERVER_JAR_PATH` được cấp riêng.
4. Xây dựng `ChatClient` với bộ tool callbacks có nguồn gốc rõ ràng.
5. Xác nhận chat thường hoạt động, sau đó xác nhận công cụ `lookup_order` được phát hiện và gọi bằng dữ liệu giả.

### Phần B — Chuyển môi trường

1. Chọn profile riêng cho môi trường dùng Streamable HTTP và khai báo `MCP_SERVER_URL` qua môi trường.
2. Cấu hình cơ chế xác thực remote MCP theo SDK/transport và chính sách của server đang dùng; không đưa access token vào URL.
3. Không thay đổi nghiệp vụ gọi `ChatClient` nếu hợp đồng tool giữ nguyên.
4. Kiểm tra tính tương thích giữa client và server: handshake, capability, catalog, schema tool và kết quả.
5. Xác nhận server vẫn kiểm tra quyền khi tool được thực thi, kể cả model đã nhìn thấy tool.

### Phần C — Thử lỗi và tình huống bảo mật

| Tình huống thử | Kết quả mong đợi |
|---|---|
| Bỏ `OPENAI_API_KEY` | Khởi động hoặc gọi model thất bại rõ ràng; không tự dùng khóa cứng |
| Đặt `MCP_SERVER_JAR_PATH` sai | Client báo lỗi khởi chạy/kết nối server, không nói tool không tồn tại |
| Trỏ `MCP_SERVER_URL` sang endpoint không đúng | Báo lỗi kết nối/transport/path có thể chẩn đoán |
| Sử dụng model thiếu tool calling | Phát hiện giới hạn model, không đổ lỗi sai cho MCP |
| Dùng token MCP không có quyền | Thao tác bị từ chối; không nâng quyền qua `ChatClient` |
| Tắt MCP Server trong lúc gọi | Timeout hoặc lỗi kết nối được phản ánh trung thực |
| Bật logging debug | API key/token không xuất hiện trong log hoặc trace |
| Hai môi trường dùng cùng code/image | Chúng nhận model ID, endpoint và secret độc lập |

**Tiêu chí hoàn thành:** có thể thay model ID, credential và MCP endpoint bằng cấu hình ngoài mã nguồn; ứng dụng khám phá và sử dụng tool đã được phép; các lỗi được phân biệt theo đúng tầng; không có bí mật nào xuất hiện trong mã nguồn, commit, log hoặc prompt.

## 12. Checklist chuẩn bị trước khi chạy

- [ ] Chọn model và provider có hỗ trợ tool calling, đủ hạn mức thử nghiệm.
- [ ] Đồng bộ phiên bản Spring Boot, Spring AI và MCP Java SDK.
- [ ] Dùng đúng starter model provider và MCP client cho từng vai trò.
- [ ] API key/token được cấp từ môi trường hoặc secret manager, không lưu trong repository.
- [ ] Model ID, endpoint, đường dẫn command/JAR được cấu hình theo từng môi trường.
- [ ] `stdio` được cấp runtime, đường dẫn và quyền thực thi; stdout dành cho giao thức.
- [ ] Streamable HTTP được cấu hình URL/transport đúng và bảo vệ bằng HTTPS cùng cơ chế xác thực phù hợp.
- [ ] Tool callback gắn cho đúng `ChatClient`; resources và prompts được tải theo nhu cầu.
- [ ] Có timeout, xử lý lỗi, quyền truy cập và giới hạn retry thích hợp.
- [ ] Có bài thử thiếu secret, mất kết nối, sai model, lỗi quyền và tool gọi thất bại.

## 13. Điểm cần ghi nhớ

Trong module **SPRING_AI_MCP**, việc chọn model và việc kết nối MCP Server là **hai phần cấu hình độc lập nhưng phải cùng hoạt động** mới tạo ra trợ lý biết gọi công cụ. `ChatClient` sử dụng `ChatModel`; MCP Client kết nối tới server để khám phá và thực thi khả năng MCP. Mô hình có thể đề xuất gọi tool, nhưng quyền truy cập dữ liệu và thao tác thực tế luôn cần được kiểm tra tại ứng dụng và server.

Dùng **Spring Boot externalized configuration**, biến môi trường, profiles và secret manager giúp ứng dụng chuyển môi trường mà không sửa mã nguồn. Mỗi transport có cách cấu hình và vận hành riêng; mọi kết nối từ xa cần quan tâm xác thực, TLS, thời gian chờ và phạm vi quyền. Một thiết lập đáng tin cậy phải được kiểm tra từ model provider đến MCP Server, không chỉ dựa trên việc ứng dụng khởi động thành công.

**Câu hỏi tự kiểm tra:** Một ứng dụng đã kết nối MCP Server và nhận đủ `tools/list`, nhưng provider AI từ chối yêu cầu tool calling. Cần sửa gì trước? **Trả lời:** xác minh model ID, hỗ trợ tool calling và cấu hình provider/Spring AI; kết nối MCP thành công không tự bảo đảm mô hình có thể gọi tool.
