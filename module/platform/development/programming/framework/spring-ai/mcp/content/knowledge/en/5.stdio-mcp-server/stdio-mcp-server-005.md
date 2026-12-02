# Cấu hình command, arguments, biến môi trường và thư mục làm việc

## 1. Mục tiêu: để Host khởi chạy đúng MCP Server qua STDIO

Trong phần **Xây dựng MCP Server đầu tiên qua STDIO** của module **SPRING_AI_MCP**, chúng ta cần cấu hình để một ứng dụng AI có thể khởi chạy một MCP Server cục bộ, khám phá công cụ, tài nguyên và prompt mà Server công bố, rồi sử dụng chúng qua giao thức thống nhất **Model Context Protocol (MCP)**. Spring AI hỗ trợ cả hai phía: xây dựng MCP Server cung cấp khả năng và tích hợp MCP Client vào Host, bao gồm tích hợp tool với `ChatClient`.

Với transport **STDIO**, MCP Client trong Host khởi chạy hoặc quản lý một tiến trình Server và giao tiếp với nó qua **standard input** (`stdin`) và **standard output** (`stdout`). Một kết nối tốt đòi hỏi bốn thông tin khởi chạy được xác định chính xác:

- **`command`**: chương trình thực thi, ví dụ `java`, `node` hoặc một wrapper script.
- **`arguments` / `args`**: danh sách đối số truyền riêng lẻ cho chương trình, ví dụ `-jar` và đường dẫn tệp JAR.
- **`env`**: các biến môi trường mà tiến trình Server nhận được, ví dụ endpoint dịch vụ và thông tin xác thực.
- **Thư mục làm việc (working directory, CWD)**: thư mục mà tiến trình dùng để giải quyết đường dẫn tương đối, ví dụ `./config/application.yml`.

Tên thuộc tính `args`, `env`, `cwd` hoặc `workingDirectory` trong một công cụ cấu hình **không nhất thiết giống nhau**. Khi sử dụng starter Spring AI, cần xem schema cấu hình của đúng phiên bản Spring AI và MCP Java SDK. Bài này giải thích ý nghĩa chung và chỉ ra những ví dụ có thể điều chỉnh phù hợp với môi trường cụ thể.

### Kết quả cần đạt

Sau bài học, bạn có thể tạo và chạy một MCP Server qua STDIO, cấu hình phía Host gọi đúng executable và tham số, truyền môi trường an toàn, điều khiển thư mục làm việc khi cần và kiểm thử lỗi thường gặp như sai đường dẫn, thiếu biến môi trường hay thông điệp giao thức bị lẫn log.

## 2. Ranh giới trách nhiệm trong một phiên STDIO

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant H as Host / Spring AI ChatClient
    participant C as MCP Client trong Host
    participant OS as Hệ điều hành
    participant S as MCP Server (tiến trình con)
    participant B as Dịch vụ nghiệp vụ
    U->>H: Hỏi thông tin đơn hàng
    H->>C: Yêu cầu dùng công cụ đơn hàng
    C->>OS: Spawn(command, args, env, cwd)
    OS-->>C: stdin/stdout và tiến trình Server
    C->>S: initialize qua stdin
    S-->>C: protocolVersion và capabilities qua stdout
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Danh sách tools
    C->>S: tools/call
    S->>B: Xác thực và truy vấn
    B-->>S: Kết quả
    S-->>C: Kết quả MCP
    C-->>H: Kết quả ToolCallback
    H-->>U: Câu trả lời
```

Trong thiết kế này, **Host quyết định có kết nối và công bố công cụ cho model hay không**; **MCP Client** chịu trách nhiệm khởi chạy tiến trình, giao tiếp và vòng đời kết nối; **MCP Server** đăng ký công cụ, kiểm tra tham số và quyền truy cập, thực thi nghiệp vụ.

Lưu ý quan trọng: trong STDIO, **`stdout` của Server là kênh giao thức**. Dòng log ứng dụng, banner khởi động hoặc `System.out.println` có thể làm Client không phân tích được JSON-RPC. Hãy sử dụng `stderr` cho log/diagnostic hoặc cấu hình logging phù hợp.

## 3. Chuẩn bị MCP Server Spring Boot tối thiểu

### 3.1. Dependency

Khi tạo MCP Server qua STDIO, với các release Spring AI 1.x hỗ trợ starter tương ứng, dependency Maven thường có dạng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-mcp-server</artifactId>
</dependency>
```

Quản lý phiên bản Spring AI bằng BOM tương thích với Spring Boot của dự án. Tên dependency, property và các tính năng MCP có thể thay đổi theo release; hãy đối chiếu tài liệu **đúng phiên bản** trước khi dùng trong dự án thực tế.

Server này chỉ cung cấp khả năng MCP; **không cần tích hợp model LLM vào phía Server** nếu Server chỉ xuất các tools/resources/prompts. Mô hình AI thường nằm ở Host phía Client.

### 3.2. Một công cụ ví dụ

Giả sử Server cần công bố `orders.lookup` để truy vấn trạng thái đơn hàng. Với Spring AI, công cụ có thể được đăng ký qua `@Tool` và `MethodToolCallbackProvider`.

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersMcpToolsConfiguration {

    @Bean
    OrderTools orderTools(OrderService orderService) {
        return new OrderTools(orderService);
    }

    @Bean
    ToolCallbackProvider ordersToolCallbacks(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }

    static class OrderTools {
        private final OrderService orderService;

        OrderTools(OrderService orderService) {
            this.orderService = orderService;
        }

        @Tool(description = "Tra cứu đơn hàng mà người gọi được phép xem")
        public OrderStatus lookup(String orderId) {
            return orderService.findVisibleOrderForCurrentUser(orderId);
        }
    }
}
```

Đây là mã minh họa cơ chế công bố tool. `OrderService`, `OrderStatus` và logic nhận diện caller là những thành phần ứng dụng cần triển khai. Tên công cụ thực tế do Spring AI sinh hoặc được cấu hình có thể khác `orders.lookup`; hãy xác minh bằng `tools/list`. Không mặc nhiên tin rằng tên hiển thị ở lời mô tả sẽ là tên giao thức.

Với hệ thống thực, cần **xác thực và phân quyền tại service**. Chỉ truyền một `orderId` hợp lệ theo JSON Schema không chứng minh người dùng được phép xem đơn hàng đó.

### 3.3. Cấu hình phía Server

Ví dụ `application.yml` của tiến trình MCP Server:

```yaml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        name: orders-stdio-server
        version: 1.0.0
        stdio: true
```

Cấu hình này thể hiện chủ đích chạy **không mở HTTP server** và dùng STDIO. Các thuộc tính MCP cần được đối chiếu với phiên bản starter đã chọn.

Cần kiểm soát logging độc lập: `banner-mode: "off"` chỉ tắt banner Spring Boot, **không bảo đảm** tất cả logger ghi sang `stderr`. Một Server STDIO đúng phải giữ `stdout` dành riêng cho thông điệp MCP từ thời điểm khởi động tới khi đóng. Nếu chưa cấu hình logger đẩy sang `stderr`, có thể vô hiệu hóa console logging cho bài thử và thay bằng logger/appender phù hợp khi triển khai. Không dùng `System.out.println` trong `@PostConstruct`, tool hoặc exception handler.

## 4. `command`: chọn đúng chương trình thực thi

### 4.1. `command` là executable, không phải câu lệnh shell tùy ý

Trong cấu hình MCP Client, `command` thường là tên executable trên `PATH` hoặc đường dẫn tuyệt đối đến một chương trình. Ví dụ:

| `command` | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| `java` | Tìm Java runtime trong `PATH` của **tiến trình Host**. | Đã cài JRE/JDK phù hợp và Host thấy được `PATH`. |
| `/usr/bin/java` | Dùng Java tại vị trí tuyệt đối trên Linux. | Tệp tồn tại và có quyền thực thi. |
| `C:\Program Files\Java\jdk-21\bin\java.exe` | Dùng runtime Java cụ thể trên Windows. | Đường dẫn đúng với máy đang chạy Host. |
| `node` | Khởi động Server viết bằng Node.js. | Node đã cài và nằm trên `PATH`. |
| `/opt/mcp/bin/start-orders-mcp.sh` | Chạy wrapper chuẩn bị CWD/môi trường rồi khởi động Server. | Script tồn tại, executable hoặc được gọi qua interpreter. |

Đây là mẫu triển khai theo hệ điều hành; không phải mọi đường dẫn ví dụ đều tồn tại sẵn trên máy học viên.

Cấu hình **không mặc nhiên chạy qua shell**. Vì vậy chuỗi như:

```text
java -jar /opt/mcp/orders-server.jar
```

thường **không** phải giá trị đúng của riêng trường `command`. Nó bao gồm cả chương trình và đối số. Hãy đặt chương trình trong `command`, còn từng đối số trong `args`.

### 4.2. Ưu tiên đường dẫn tuyệt đối ở môi trường ổn định

Dùng `command: java` tiện khi phát triển vì không gắn cứng đường dẫn JDK. Tuy nhiên, khi Host chạy dưới IDE, container, dịch vụ Windows hoặc tiến trình do hệ thống quản lý, `PATH` có thể khác shell tương tác. Do đó:

- Khi phát triển, kiểm tra Host thực sự nhìn thấy `java` và có phiên bản runtime phù hợp.
- Khi triển khai, cân nhắc executable path rõ ràng hoặc runtime đóng gói.
- Tránh nhận giá trị `command` từ nội dung model, input người dùng hoặc kết quả tool không đáng tin; đây là quyền thực thi tiến trình trên máy Host.

**STDIO chỉ nên kết nối những Server được phép chạy**. Một lệnh MCP Server có quyền của tiến trình hệ điều hành, không tự được sandbox chỉ vì dùng MCP.

## 5. `args`: truyền đúng từng đối số

Ví dụ cấu hình Client STDIO trong `application.yml` của Host, theo nhóm property phổ biến của Spring AI:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
```

`args` là **mảng các chuỗi**, không phải một dòng lệnh đã ghép. Với Java, ba phần chính là:

```text
executable: java
args[0]:    -jar
args[1]:    /opt/mcp/orders-server.jar
```

Hệ điều hành hoặc ProcessBuilder do Client SDK dùng sẽ tạo tiến trình tương ứng. Đừng tự thêm dấu nháy bao quanh **nội dung** từng phần tử `args` chỉ để “giữ khoảng trắng”; dấu nháy là cú pháp của shell khi nhập lệnh, còn một phần tử mảng đã là một đối số hoàn chỉnh.

### 5.1. Đối số JVM khác đối số Spring Boot

Vị trí của đối số có ý nghĩa:

```yaml
args:
  - "-Xms128m"
  - "-Xmx512m"
  - "-Dfile.encoding=UTF-8"
  - "-jar"
  - "/opt/mcp/orders-server.jar"
  - "--spring.profiles.active=local"
```

- `-Xmx512m`, `-D...` là tùy chọn JVM, đặt **trước** `-jar`.
- Tên file JAR đứng **sau** `-jar`.
- `--spring.profiles.active=local` là application argument do Spring Boot xử lý, đặt **sau** đường dẫn JAR.

Nếu đặt `-Dfile.encoding=UTF-8` sau tệp JAR, nó có thể trở thành argument của ứng dụng thay vì JVM property. Nếu cấu hình profile Spring ở vị trí sai, ứng dụng có thể không tải nguồn cấu hình như kỳ vọng.

### 5.2. Đường dẫn có khoảng trắng

Trên Windows, nếu JAR nằm tại:

```text
C:\MCP Servers\orders-server.jar
```

thì một phần tử `args` phải chứa **nguyên đường dẫn đó**:

```yaml
command: 'C:\Program Files\Java\jdk-21\bin\java.exe'
args:
  - "-jar"
  - 'C:\MCP Servers\orders-server.jar'
```

Dấu nháy đơn ở đây là cú pháp **YAML** để biểu diễn chuỗi chứa `:` và dấu gạch chéo ngược; dấu nháy không trở thành một phần của đường dẫn. Nếu dùng chuỗi YAML có dấu nháy kép, các dấu `\\` cần được escape theo đúng quy tắc YAML.

### 5.3. Khi nào mới cần shell?

Đôi khi cần đổi CWD hoặc thiết lập biến trước khi chạy Server. Khi đó có thể dùng **wrapper script**. Chỉ dùng `sh -c`, `cmd /c` hoặc `powershell -Command` nếu thực sự cần thiết, vì nó đưa vào thêm một lớp parsing/quoting và có thể tạo rủi ro command injection. Với giá trị do người dùng hoặc model kiểm soát, không ghép chuỗi đưa vào shell.

## 6. Biến môi trường: truyền cấu hình cho tiến trình con

### 6.1. Phân biệt môi trường Host và Server

`env` trong cấu hình khởi chạy cho phép đặt hoặc bổ sung các biến môi trường của tiến trình MCP Server. Ví dụ Server muốn gọi dịch vụ kho bên ngoài:

| Biến | Mục đích | Ví dụ giá trị |
| --- | --- | --- |
| `ORDERS_API_BASE_URL` | Địa chỉ dịch vụ đơn hàng. | `https://orders.internal.example` |
| `ORDERS_REGION` | Vùng nghiệp vụ. | `ap-southeast` |
| `ORDERS_API_TOKEN` | Credential truy cập API. | Giá trị bí mật từ secret manager. |
| `JAVA_TOOL_OPTIONS` | Tùy chọn JVM được runtime nhận từ environment. | Chỉ dùng khi có kiểm soát, vì có thể ảnh hưởng mọi tiến trình Java con. |

Không đặt API token thật trong tài liệu hoặc trong file cấu hình đã commit. Với cấu hình Spring AI/MCP SDK có hỗ trợ ánh xạ `env`, một ví dụ đơn giản, **không chứa secret**, là:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-jar"
                - "/opt/mcp/orders-server.jar"
              env:
                ORDERS_API_BASE_URL: "https://orders.internal.example"
                ORDERS_REGION: "ap-southeast"
```

**Lưu ý về nguồn secret:** nếu cần `ORDERS_API_TOKEN`, hãy cấp giá trị bằng nguồn bí mật được quản lý bởi môi trường triển khai của Host, rồi xác minh cách starter/SDK chuyển biến đó cho tiến trình con. Mỗi release có thể có quy tắc khác về việc **kế thừa môi trường** hoặc **chỉ nhận các biến được khai báo**. Không mặc định rằng mọi biến Host nhìn thấy đều được Server kế thừa, và cũng không mặc định rằng mọi biến đều bị chặn.

Nếu dùng cú pháp placeholder để đọc môi trường trong Spring `application.yml`, ví dụ Spring property placeholder, hãy kiểm tra cách resolve ở runtime và tránh in ra giá trị đã resolve qua debug/log. Không dùng ví dụ placeholder làm bằng chứng rằng secret đã được truyền thành công.

### 6.2. Vòng đời và độ ưu tiên của cấu hình

Khi Host tạo process, môi trường được xác định **tại thời điểm spawn**. Đổi biến môi trường của shell sau khi Server đã chạy thường không cập nhật tiến trình đang tồn tại. Nếu cần đổi endpoint hoặc credential, phải xác định cơ chế reload của ứng dụng hoặc khởi tạo tiến trình mới có kiểm soát.

Trong Server Spring Boot, biến môi trường có thể được Spring ánh xạ thành configuration property theo quy tắc relaxed binding. Tuy nhiên, độ ưu tiên giữa argument CLI, system property và environment phụ thuộc cơ chế cấu hình Spring. Không sửa logic tool để tự đọc tràn lan các biến môi trường ngoài những biến thật sự cần thiết.

### 6.3. Kiểm tra thiếu biến theo cách an toàn

Ví dụ một service cấu hình có thể yêu cầu `ORDERS_API_BASE_URL` tồn tại trước khi cung cấp tool. Khi thiếu biến, ứng dụng nên lỗi rõ ràng ở giai đoạn khởi tạo hoặc trả lỗi có kiểm soát; không tiếp tục gửi request đến URL rỗng hay mặc định sang một hệ thống ngoài ý muốn.

Trong log, chỉ cần ghi **tên biến bị thiếu**, ví dụ `Missing required environment variable: ORDERS_API_TOKEN`; không ghi nội dung credential. Nếu gửi thông tin lỗi qua MCP, hãy giảm chi tiết để không lộ secret hoặc đường dẫn nội bộ không cần thiết.

## 7. Working directory: nguồn gốc của lỗi “chạy bằng tay được nhưng Client không chạy”

### 7.1. CWD khác vị trí của file JAR

Giả sử Client khởi chạy:

```text
java -jar /opt/mcp/orders/orders-server.jar
```

Việc dùng đường dẫn tuyệt đối đến JAR **không tự đặt** CWD thành `/opt/mcp/orders`. Nếu Server đọc `./config/catalog.json`, đường dẫn đó sẽ được giải quyết theo **CWD thực tế của tiến trình**. CWD có thể là thư mục làm việc của Host, IDE, service hoặc giá trị mà API khởi chạy tiến trình quy định.

Các đường dẫn cần phân biệt:

| Khái niệm | Ví dụ | Hệ quả |
| --- | --- | --- |
| Executable path | `/usr/bin/java` | Chọn Java runtime. |
| JAR path | `/opt/mcp/orders/orders-server.jar` | Chọn bytecode ứng dụng. |
| Working directory | `/opt/mcp/orders` | Quyết định `./config/catalog.json` trỏ tới đâu. |
| Resource trong JAR | `classpath:application.yml` | Được nạp từ classpath; không đồng nghĩa tệp nằm trên filesystem cạnh JAR. |
| Đường dẫn tuyệt đối dữ liệu | `/opt/mcp/orders/config/catalog.json` | Ít phụ thuộc CWD nhưng cần bảo đảm môi trường triển khai có đúng đường dẫn. |

Đối với file dữ liệu thực sự cần tồn tại ngoài JAR, hai cách ổn định là dùng **đường dẫn tuyệt đối được cấu hình** hoặc **đặt CWD có chủ đích**.

### 7.2. Làm thế nào đặt CWD?

Trong Java, API tạo tiến trình có thể cung cấp một thuộc tính thư mục làm việc, chẳng hạn `ProcessBuilder.directory(...)`. Nhưng **không nên suy ra** rằng tất cả starter Spring AI đều có property `working-directory` trong YAML.

Cách thực hiện theo thứ tự ưu tiên:

1. Kiểm tra tài liệu phiên bản Spring AI/MCP SDK để xem cấu hình STDIO Client có hỗ trợ `workingDirectory`, `cwd` hoặc cơ chế tương đương không; sử dụng **chính xác tên property được tài liệu công bố**.
2. Nếu không có, cân nhắc dùng **đường dẫn tuyệt đối** cho tệp cấu hình và dữ liệu, tránh phụ thuộc CWD.
3. Nếu bắt buộc chạy trong một thư mục nhất định, dùng wrapper script đã được quản trị cho phép; script chuyển thư mục rồi `exec` hoặc khởi chạy Server.
4. Nếu tự tích hợp SDK ở mức thấp, cấu hình thư mục qua API tạo tiến trình thực tế do transport sử dụng; đây là phần tùy chỉnh, không phải một property mặc định đã được bảo đảm.

### 7.3. Ví dụ wrapper trên Linux/macOS

Tạo script ở vị trí do người vận hành quản lý, chẳng hạn `/opt/mcp/bin/start-orders-mcp.sh`:

```sh
#!/usr/bin/env sh
set -eu

cd /opt/mcp/orders
exec /usr/bin/java -jar ./orders-server.jar
```

Sau khi cho phép thực thi file, Host có thể sử dụng:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: /opt/mcp/bin/start-orders-mcp.sh
              args: []
```

Lợi ích của `exec` là thay tiến trình shell bằng Java, giúp tín hiệu dừng và exit code dễ quản lý hơn. Không nên in thông báo “Starting...” ra stdout từ script. Nếu cần chẩn đoán, gửi log ra **stderr**.

Script ở đây chỉ là **mẫu trong bài học**, người triển khai phải tạo ở môi trường được phép, cấp quyền thực thi và kiểm tra đường dẫn trước khi chạy.

### 7.4. Ví dụ wrapper trên Windows

Khi Host chạy Windows, có thể dùng một script `start-orders-mcp.ps1` tại đường dẫn do người quản trị đặt:

```powershell
$ErrorActionPreference = 'Stop'

Set-Location -LiteralPath 'C:\MCP\Orders'
& 'C:\Program Files\Java\jdk-21\bin\java.exe' -jar '.\orders-server.jar'
exit $LASTEXITCODE
```

Trong Host, cấu hình ví dụ:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: powershell.exe
              args:
                - "-NoProfile"
                - "-NonInteractive"
                - "-File"
                - 'C:\MCP\start-orders-mcp.ps1'
```

Cách làm này minh họa **quy trình đổi CWD trước khi chạy Java**. Chính sách thực thi PowerShell, quyền truy cập file, khả năng tìm thấy `powershell.exe` và đường dẫn JDK phải được xác minh trong môi trường Host. Không dùng `Write-Host` hay in log ra stdout trong script.

## 8. Kết nối các lựa chọn thành cấu hình đầy đủ

Giả sử Host Spring Boot dùng Spring AI `ChatClient` và cần một MCP Server STDIO truy vấn đơn hàng. Bảng quyết định thực tế có thể là:

| Quyết định | Giá trị gợi ý | Lý do |
| --- | --- | --- |
| Server transport | STDIO | Server local, do Host quản lý, không cần mở cổng HTTP. |
| Client starter | `spring-ai-starter-mcp-client` ở release hỗ trợ STDIO | Kết nối và thực thi MCP tools. |
| `command` | `java` hoặc executable tuyệt đối | Chọn runtime chính xác. |
| `args` | `["-jar", "/opt/mcp/orders-server.jar"]` | Truyền hai đối số riêng. |
| `env` | URL dịch vụ, vùng, credential được cấp an toàn | Cấu hình tích hợp backend. |
| CWD | Đường dẫn nhất quán hoặc không phụ thuộc CWD | Tránh lỗi file tương đối. |
| Log của Server | `stderr` | Giữ `stdout` đúng giao thức MCP. |
| Quyền thực thi | Tài khoản OS tối thiểu cần thiết | Giảm phạm vi truy cập file/network. |

Một cấu hình Host **mang tính minh họa**:

```yaml
spring:
  ai:
    mcp:
      client:
        stdio:
          connections:
            orders:
              command: java
              args:
                - "-Xmx256m"
                - "-jar"
                - "/opt/mcp/orders-server.jar"
                - "--spring.profiles.active=mcp"
              env:
                ORDERS_API_BASE_URL: "https://orders.internal.example"
                ORDERS_REGION: "ap-southeast"
```

Để sử dụng tool từ MCP Server trong `ChatClient`, Host cần cầu nối đưa MCP tools được khám phá thành `ToolCallback`. Tùy phiên bản starter và cách cấu hình Spring AI, việc này có thể được autoconfigure hoặc phải đăng ký provider cho `ChatClient` rõ ràng. **`ChatClient` không phải là MCP Client**: `ChatClient` làm việc với model; MCP Client nói giao thức với Server.

Với `ChatClient`, một tool gọi thành công không đồng nghĩa Host được phép tin mọi dữ liệu trả về; luôn kiểm tra quyền và xem kết quả tool là dữ liệu đầu vào có thể chứa nội dung không đáng tin.

## 9. Vòng đời tiến trình: khởi động, giám sát và đóng

Một cấu hình `command`/`args`/`env`/`cwd` đúng vẫn có thể gặp sự cố khi Server khởi động hoặc tắt. Cần hiểu các trạng thái:

```mermaid
flowchart TD
    A[Host tạo MCP Client] --> B[Spawn command + args + env + cwd]
    B --> C{Tiến trình chạy được?}
    C -->|Không| X[Báo lỗi spawn: command / path / quyền]
    C -->|Có| D[initialize qua stdin]
    D --> E{Phản hồi MCP hợp lệ?}
    E -->|Không| Y[Kiểm tra stdout, crash, version và timeout]
    E -->|Có| F[Đọc capabilities / tools/list]
    F --> G[Chạy tools/call]
    G --> H{Host đóng hoặc process lỗi?}
    H -->|Tiếp tục| G
    H -->|Kết thúc| I[Đóng streams và dừng process theo SDK]
```

Trong trạng thái bình thường, MCP Client có thể tái sử dụng một tiến trình Server cho nhiều lời gọi tool tùy vòng đời cấu hình. Không nên tự khởi chạy một process mới cho **mỗi token** hoặc mỗi lần model suy luận nếu ứng dụng không có lý do rõ ràng.

Khi Host tắt, ứng dụng cần đóng MCP Client và để SDK quản lý việc đóng stdin/stdout và dừng tiến trình; nếu tích hợp tự viết, phải có timeout và cơ chế dọn tiến trình con. Khi Server thoát bất ngờ, Client cần báo lỗi kết nối thay vì cố gắng dựng ra kết quả tool.

Với hành động có tác dụng phụ, việc mất phản hồi không chứng minh thao tác chưa xảy ra. Không retry mù một `tools/call` tạo hoặc xóa dữ liệu; cần thiết kế idempotency và cơ chế kiểm tra trạng thái.

## 10. Kiểm tra bằng MCP Client và JSON-RPC

### 10.1. Luồng kiểm tra tối thiểu

Trước khi kết nối model, hãy dùng một MCP Client hoặc công cụ kiểm thử MCP hỗ trợ **STDIO** và phiên bản giao thức phù hợp:

1. Cấp cùng `command`, `args`, môi trường và CWD mà Host thực sẽ sử dụng.
2. Xác nhận tiến trình Server khởi động, không có banner/log tự do trên stdout.
3. Gửi `initialize`; kiểm tra `protocolVersion` và `capabilities` của Server.
4. Gửi `notifications/initialized` theo giao thức, rồi `tools/list` nếu Server công bố `tools`.
5. Kiểm tra tên, mô tả và schema của `lookup` hoặc tool thực tế Server công bố.
6. Gọi `tools/call` với tham số hợp lệ, sau đó thử tham số thiếu hoặc sai kiểu.
7. Thử biến môi trường bị thiếu, JAR không tồn tại và CWD sai; quan sát chẩn đoán và khả năng dọn tiến trình.

Một yêu cầu khởi tạo JSON-RPC minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "stdio-test-client",
      "version": "1.0.0"
    }
  }
}
```

`2025-03-26` là ví dụ về phiên bản giao thức, **không phải khẳng định đó là phiên bản mới nhất**. Client và Server phải thương lượng phiên bản được cả hai phía hỗ trợ trước khi sử dụng.

Ví dụ lời gọi tool sau khi đã khởi tạo thành công (dùng tên tool **thực tế** lấy từ `tools/list`):

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {
    "name": "lookup",
    "arguments": {
      "orderId": "DH-2048"
    }
  }
}
```

Không nên tự đoán tên `orders.lookup` hay `lookup` nếu chưa đọc metadata của Server. Tool name do cơ chế đăng ký tool cung cấp, có thể có tên được tùy chỉnh theo release.

### 10.2. Tách lỗi giao thức và lỗi nghiệp vụ

- Nếu Client không đọc được JSON-RPC: kiểm tra stdout có log/banner, byte lạ hoặc encoding không đúng.
- Nếu `initialize` thất bại: kiểm tra phiên bản MCP, kết nối bị đóng, cấu hình transport hoặc tiến trình đã crash.
- Nếu `tools/list` rỗng: kiểm tra tool đã đăng ký qua `ToolCallbackProvider` và starter có nhận bean đó không.
- Nếu `tools/call` trả `isError: true`: đây có thể là lỗi thực thi tool, ví dụ thiếu quyền hoặc backend từ chối; xử lý khác lỗi process không khởi động.
- Nếu công cụ ghi dữ liệu timeout: cần kiểm tra trạng thái nghiệp vụ trước khi retry.

## 11. Bảng xử lý lỗi cấu hình thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra / khắc phục |
| --- | --- | --- |
| `Cannot run program "java"` hoặc tương tự | Host không tìm thấy executable trên PATH. | Xem môi trường **của tiến trình Host**; dùng đường dẫn Java chính xác hoặc chỉnh PATH. |
| `Unable to access jarfile` | JAR sai đường dẫn, không tồn tại hoặc không có quyền đọc. | Dùng absolute path; kiểm tra quyền và mount trên máy Host. |
| `UnsupportedClassVersionError` | JAR biên dịch bằng JDK mới hơn runtime. | Chọn phiên bản Java tương thích; kiểm tra `command` thực sự chạy Java nào. |
| Process chạy nhưng MCP Client báo parse error | Log, banner hoặc `println` trộn vào stdout. | Tắt banner, cấu hình log tới stderr và kiểm tra output của startup/tool. |
| Chạy bằng tay được nhưng khi Host spawn lại lỗi | Khác PATH, CWD, user account, profile hoặc environment. | So sánh chính xác `command`, `args`, `env`, CWD giữa hai cách chạy. |
| `FileNotFoundException: ./config/... ` | Đường dẫn tương đối được giải quyết từ CWD sai. | Đặt CWD đúng bằng SDK/wrapper hoặc dùng absolute path. |
| Server báo thiếu `ORDERS_API_TOKEN` | Không cấp env hoặc không được kế thừa theo cấu hình Client. | Kiểm tra cách truyền env của SDK; cấp secret qua cơ chế quản trị. |
| Server chết ngay khi khởi tạo | JVM option sai, thiếu config, lỗi bean, thiếu kết nối backend. | Xem stderr/exit code; sửa lỗi khởi tạo trước khi gọi tool. |
| `tools/list` không có tool mong muốn | Tool chưa đăng ký, tên khác hoặc thiếu callback bean. | Kiểm tra `@Tool`, `ToolCallbackProvider` và danh sách thực tế. |
| Host thấy tool nhưng gọi bị từ chối | Schema, quyền, credentials hoặc backend có vấn đề. | Phân tích lỗi `tools/call`; kiểm tra đầu vào và phân quyền. |
| Client hết thời gian chờ | Server treo, đường truyền stdin/stdout bị block hoặc backend chậm. | Giới hạn timeout, kiểm tra luồng I/O và thời gian xử lý tool. |
| Script trên Windows không chạy | Chính sách thực thi, quyền file, đường dẫn PowerShell/Java. | Xác minh chính sách do tổ chức quản lý và đường dẫn thực tế. |

Đừng “sửa” lỗi STDIO bằng cách thêm một HTTP endpoint tùy ý: nếu Client được cấu hình STDIO, giao thức vẫn phải đi qua stdin/stdout. Muốn đổi sang HTTP cần chọn transport và starter tương thích **ở cả hai phía**.

## 12. Bảo mật khi Host khởi chạy MCP Server

Cấu hình tiến trình là một **ranh giới thực thi mã**. Khi Host khởi chạy một MCP Server, tiến trình con có thể truy cập tài nguyên tương ứng với quyền của tài khoản hệ điều hành và credential được cấp.

Các nguyên tắc vận hành thiết yếu:

1. **Chỉ cho phép command được tin cậy.** Không đưa chuỗi do model hoặc tài liệu bên ngoài tạo ra vào `command` hay `args` để thực thi.
2. **Giới hạn quyền của tiến trình.** Chạy bằng tài khoản phù hợp, hạn chế filesystem, network và secret; sử dụng sandbox/container khi yêu cầu triển khai cần điều đó.
3. **Bảo vệ env và secret.** Tránh ghi token trong YAML version control hoặc log. Chỉ chuyển những biến cần thiết cho Server.
4. **Không để output của tool nâng quyền chỉ thị.** Host nên coi nội dung tool/resource là dữ liệu không đáng tin, đề phòng prompt injection.
5. **Kiểm tra schema và quyền tại Server.** Một tool hợp lệ vẫn phải chặn caller xem hoặc sửa dữ liệu không được phép.
6. **Giảm phụ thuộc vào CWD mơ hồ.** Dùng đường dẫn ổn định; chống đọc/ghi file ngoài phạm vi được phép.
7. **Quản lý tiến trình và giới hạn tài nguyên.** Timeout, giới hạn bộ nhớ/JVM, giám sát lỗi và dọn process khi Host kết thúc.
8. **Bảo vệ chẩn đoán.** Ghi log qua stderr hoặc sink được kiểm soát, che secret và dữ liệu cá nhân.

STDIO là transport cục bộ, **không phải** cơ chế phân quyền tự động. Việc Server dùng Java, Node hay bất kỳ runtime nào không thay đổi nguyên tắc này.

## 13. Bài tập thực hành

### Bài 1: sửa cấu hình khởi chạy sai

Cho cấu hình Client sau:

```yaml
connections:
  orders:
    command: "java -jar /opt/mcp/orders-server.jar"
    args: []
```

Hãy sửa để `command` chỉ là executable, còn `args` chứa đúng hai phần tử. Sau đó giải thích tại sao có thể hoạt động khi gõ trong shell nhưng thất bại khi một SDK trực tiếp tạo tiến trình.

**Gợi ý:** `command: java`, `args: ["-jar", "/opt/mcp/orders-server.jar"]`.

### Bài 2: phân biệt đường dẫn JAR và CWD

Host khởi động `/opt/mcp/orders-server.jar` nhưng Server cố đọc `./config/orders.json`; tệp thực nằm ở `/opt/mcp/config/orders.json`.

Hãy giải thích vì sao JAR tồn tại mà tệp vẫn có thể không được tìm thấy. Đưa ra hai phương án: thay sang absolute path hoặc đặt working directory đúng bằng tính năng SDK/wrapper.

**Gợi ý:** vị trí JAR và CWD là hai khái niệm độc lập.

### Bài 3: xử lý credential bị thiếu

Server dùng biến `ORDERS_API_TOKEN` để gọi API nhưng khi chạy bằng Host thì trả 401, trong khi chạy từ terminal cá nhân lại thành công.

Hãy chỉ ra những yếu tố cần so sánh giữa hai môi trường: PATH, process account, `env`, cơ chế kế thừa environment, profile Spring, CWD và thời điểm tiến trình được tạo. Không in token ra log để chẩn đoán.

### Bài 4: tìm nguyên nhân lỗi JSON-RPC

Server xuất dòng `Started Application in 2.1 seconds` lên stdout trước response `initialize`. Client báo lỗi phân tích thông điệp. Bạn sẽ thay đổi phần nào ở Server?

**Gợi ý:** giữ stdout chỉ cho MCP, chuyển logging và thông báo chẩn đoán sang stderr hoặc cấu hình logging không xuất console; tắt banner. Không sửa JSON-RPC thủ công để “bỏ qua” log.

### Bài 5: tổ chức kiểm thử hoàn chỉnh

Thiết kế chuỗi kiểm thử từ cấu hình Host đến kết quả tool: spawn tiến trình, handshake `initialize`, `tools/list`, gọi một tool với input hợp lệ, gọi với input thiếu, kiểm tra tình huống JAR bị thiếu, rồi đóng tiến trình. Với mỗi bước, nêu rõ lỗi thuộc tầng **khởi chạy**, **giao thức** hay **nghiệp vụ**.

## 14. Tóm tắt kiến thức cần nhớ

Trong MCP STDIO, **`command` chọn executable; `args` truyền từng đối số; `env` cấp môi trường cho tiến trình; CWD quyết định đường dẫn tương đối**. Đây là bốn yếu tố độc lập, phải được cấu hình theo đúng runtime mà Host dùng để khởi chạy Server. Ở phía Spring AI, MCP Server xuất khả năng qua hợp đồng MCP; MCP Client xử lý tiến trình và giao thức; `ChatClient` dùng kết quả thông qua cầu nối tool callback.

Một cấu hình đáng tin cậy cần: executable và JAR tồn tại, option đúng vị trí, biến môi trường được cấp an toàn, working directory có chủ đích, **stdout sạch**, handshake thành công và tool được xác thực/phân quyền. Sau khi cấu hình, luôn kiểm chứng bằng một MCP Client tương thích trước khi đưa model và hội thoại phức tạp vào quá trình gỡ lỗi.
