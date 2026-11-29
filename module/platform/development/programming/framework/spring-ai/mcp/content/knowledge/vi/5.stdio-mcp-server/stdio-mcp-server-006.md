# Tách log khỏi stdout để giữ nguyên luồng thông điệp STDIO

> **Chương:** Xây dựng MCP Server đầu tiên qua STDIO  
> **Module:** SPRING_AI_MCP  
> **Bối cảnh:** Spring AI giúp xây dựng MCP Server và MCP Client để ứng dụng AI sử dụng tools, resources và prompts qua hợp đồng MCP. Với transport STDIO, một cấu hình logging sai có thể làm hỏng trao đổi JSON-RPC ngay cả khi công cụ Java và `ChatClient` đã được viết đúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò riêng của `stdin`, `stdout` và `stderr` trong một MCP Server dùng transport STDIO.
2. Nhận diện các nguồn phát sinh dữ liệu ngoài giao thức: `System.out.println`, Spring Boot banner, console logger, thư viện thứ ba và script khởi chạy.
3. Cấu hình Spring Boot/Logback để **log ứng dụng đi vào `stderr`**, còn **`stdout` chỉ mang thông điệp MCP**.
4. Kiểm chứng tính sạch của stdout khi server khởi động, gọi công cụ, gặp lỗi và dừng.
5. Phân biệt lỗi JSON-RPC, lỗi thực thi tool và log chẩn đoán để không phá vỡ hợp đồng client/server.

## 1. Vì sao stdout là đường truyền giao thức, không phải màn hình log?

Khi dùng MCP qua **STDIO**, MCP Client thường khởi chạy MCP Server như một tiến trình con rồi trao đổi qua các luồng tiêu chuẩn của hệ điều hành:

| Luồng | Hướng nhìn từ MCP Server | Mục đích |
| --- | --- | --- |
| `stdin` (standard input) | **Nhận vào** | Nhận request và notification JSON-RPC từ client |
| `stdout` (standard output) | **Gửi ra** | Gửi response, request hoặc notification JSON-RPC hợp lệ tới client |
| `stderr` (standard error) | **Gửi ra** | Ghi log, thông báo chẩn đoán và lỗi tiến trình; client có thể thu thập riêng |

~~~mermaid
flowchart LR
    C["MCP Client<br/>ví dụ ứng dụng Spring AI"] -->|"stdin của server<br/>JSON-RPC"| S["MCP Server<br/>Spring Boot"]
    S -->|"stdout của server<br/>JSON-RPC"| C
    S -->|"stderr của server<br/>log chẩn đoán"| L["Console hoặc hệ thống log"]
~~~

Trong transport STDIO của MCP, mỗi thông điệp được mã hóa bằng **UTF-8 JSON-RPC**, thường là **một đối tượng JSON trên một dòng**. Dấu xuống dòng phân cách thông điệp; ký tự xuống dòng nằm trong giá trị JSON phải được escape cho đúng định dạng.

Client đọc stdout với kỳ vọng mọi dòng ở đó là bản tin MCP mà nó có thể phân tích. Nếu server ghi thêm văn bản bất kỳ vào stdout, client có thể hiểu nhầm dòng đó là thông điệp giao thức và báo lỗi.

Ví dụ **luồng stdout không hợp lệ**:

~~~text
Starting Spring Boot application...
2026-11-28 08:10:12 INFO  com.example.Server - Server started
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"demo","version":"1.0.0"}}}
~~~

Hai dòng đầu là log/banner, **không phải thông điệp JSON-RPC**. Một client nghiêm ngặt có thể báo parse error, từ chối khởi tạo hoặc đóng tiến trình. Việc dòng JSON cuối cùng đúng **không khắc phục** hai dòng gây nhiễu phía trước.

Ngược lại, log trên **stderr** có thể xuất hiện trong lúc trao đổi bình thường mà không làm sai dữ liệu mà client nhận trên stdout:

~~~text
stdout:
{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

stderr:
2026-11-28 08:10:12 INFO  c.e.mcp.ToolRegistry - Đã công bố 0 công cụ
~~~

Hai phần trên minh họa **hai luồng khác nhau**, không phải nội dung cần nối vào cùng một file hoặc pipe.

## 2. Quy tắc bất biến của MCP Server qua STDIO

**Quy tắc:** Trong toàn bộ vòng đời của tiến trình MCP Server, **stdout dành riêng cho JSON-RPC của transport**.

Để bảo vệ quy tắc này:

- Không dùng `System.out.print/println/printf` để ghi thông tin khởi động, debug, trạng thái tool hoặc stack trace.
- Không để console logger mặc định ghi log lên stdout.
- Tắt Spring Boot startup banner hoặc đảm bảo nó không xuất hiện trên stdout.
- Không để shell script, wrapper, bộ khởi chạy hoặc thư viện phụ in chú thích, progress bar và banner vào stdout.
- Không gộp stderr vào stdout bằng `2>&1` khi stdout đang được MCP Client dùng làm kênh giao thức.
- Không tự ghi JSON-RPC vào stdout từ tool Java nếu transport/SDK đã sở hữu luồng này; để MCP SDK quản lý encoding, phân tách dòng và phản hồi.
- Nếu cần truy vết, ghi vào stderr hoặc hệ thống log phù hợp, và che dữ liệu nhạy cảm.

**Điểm dễ nhầm:** `System.err.println` và logger cấu hình ra stderr **được phép** dùng cho chẩn đoán, nhưng chúng không phải cơ chế trả kết quả tool cho client. Kết quả và lỗi nghiệp vụ vẫn phải đi qua API MCP/Spring AI để được đóng gói đúng hợp đồng.

## 3. Các nguồn thường làm bẩn stdout

| Nguồn | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Mã ứng dụng | `System.out.println("Tool đã chạy")` | Dùng `Logger` được cấu hình ghi stderr |
| Spring Boot banner | Banner ASCII hoặc dòng giới thiệu lúc khởi động | Tắt banner trong cấu hình STDIO |
| Logback console appender | `ConsoleAppender` mặc định thường dùng `System.out` | Cấu hình `target` là `System.err` |
| Thư viện bên thứ ba | In banner/diagnostic trực tiếp lên stdout | Điều chỉnh cấu hình thư viện hoặc loại bỏ đường in không phù hợp |
| Lỗi chưa bắt | Stack trace in ra stdout bởi mã riêng | Log lỗi lên stderr và xử lý lỗi qua giao thức |
| Shell script khởi động | `echo "Starting..."` trước lệnh chạy Java | Bỏ dòng `echo` ra stdout hoặc chuyển sang stderr |
| Công cụ theo dõi | Progress bar, debug agent, wrapper | Tắt output gây nhiễu hoặc chuyển luồng |
| Redirect sai | `2>&1` | Giữ stdout/stderr độc lập khi MCP Client nối pipe |

Lỗi thường gây nhầm lẫn là: chạy server trực tiếp trong terminal thấy dòng log và JSON trộn lẫn. Terminal có thể **hiển thị cả stdout lẫn stderr trên cùng một màn hình**, ngay cả khi chúng thực tế là hai luồng riêng biệt. Vì vậy **nhìn màn hình không đủ kết luận** stdout đã bị nhiễu; hãy kiểm tra hai luồng bằng redirect độc lập.

## 4. Cấu hình Spring Boot dành cho MCP STDIO

Giả sử ứng dụng Spring Boot sử dụng MCP Server starter phù hợp với phiên bản Spring AI của dự án. Với các dòng Spring AI có thuộc tính `spring.ai.mcp.server.stdio`, cấu hình minh họa:

~~~yaml
# application.yml
spring:
  main:
    web-application-type: none
    banner-mode: "off"
  ai:
    mcp:
      server:
        enabled: true
        stdio: true
        name: orders-stdio-server
        version: 1.0.0
~~~

Ý nghĩa:

- `web-application-type: none` tránh khởi động web server khi ứng dụng chỉ cần tiến trình MCP STDIO.
- `banner-mode: "off"` tắt Spring Boot startup banner, ngăn văn bản không thuộc giao thức lọt vào stdout.
- `stdio: true` chọn chế độ MCP Server dùng STDIO trong dòng starter có hỗ trợ thuộc tính này.
- `enabled`, `name` và `version` thiết lập trạng thái/bản định danh server theo cấu hình được phiên bản Spring AI hỗ trợ.

**Lưu ý phiên bản:** các tên starter và thuộc tính server/transport có thể được điều chỉnh giữa các bản Spring AI. Xác nhận cấu hình từ tài liệu và metadata của **đúng phiên bản dependency** trong dự án. Bài học tập trung vào nguyên tắc bất biến: dù cấu hình transport theo cách nào, khi dùng STDIO thì stdout vẫn phải dành riêng cho thông điệp giao thức.

Chỉ tắt banner **chưa đủ**. Spring Boot và thư viện ứng dụng có thể vẫn dùng console logging ghi ra stdout.

## 5. Chuyển Logback console logging sang stderr

Spring Boot thường dùng Logback khi đi với cấu hình logging mặc định. Đặt file `src/main/resources/logback-spring.xml` (hoặc dùng cơ chế logging tương đương của ứng dụng) để console logger ghi vào `System.err`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
    <appender name="STDERR"
              class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>
                %d{yyyy-MM-dd HH:mm:ss.SSS} %-5level [%thread] %logger{36} - %msg%n
            </pattern>
            <charset>UTF-8</charset>
        </encoder>
    </appender>

    <root level="INFO">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
~~~

Một cấu hình tương tự có thể chọn `WARN` hoặc `ERROR` cho môi trường chạy sản phẩm nếu mức `INFO` tạo nhiều dữ liệu. Hãy dùng mức log phù hợp yêu cầu vận hành và nhu cầu chẩn đoán.

### 5.1. Tại sao cấu hình này an toàn hơn console mặc định?

`ConsoleAppender` hỗ trợ `target` tới `System.out` hoặc `System.err`; nếu không chỉ định, console output có thể ghi vào stdout. Bằng cách cấu hình `target=System.err`, các lời gọi Logback như `logger.info(...)` và `logger.error(...)` được đưa sang luồng stderr.

Cần kiểm tra **mọi appender đang hoạt động**, đặc biệt khi ứng dụng đã có file cấu hình logging khác, profile theo môi trường hoặc dependency khởi tạo logger riêng. Chỉ cần một appender còn trỏ tới stdout là có thể làm hỏng MCP transport.

Nếu dự án dùng Log4j2 hoặc thư viện logging khác, cấu hình đích stderr theo cơ chế tương ứng. File `logback-spring.xml` chỉ có tác dụng khi Logback thật sự là backend được ứng dụng dùng.

### 5.2. Một số lựa chọn khác

Có thể gửi log vào file hoặc dịch vụ giám sát khi cần lưu lâu dài. Tuy nhiên, log file không phải là giải pháp tự động nếu **vẫn còn appender stdout**. Hãy đảm bảo mọi appender đồng thời hoạt động đều không phát thông điệp chẩn đoán ra stdout.

Ngoài ra, đừng ẩn toàn bộ lỗi bằng cách giảm mức log đến mức không thể chẩn đoán. Đích log phải đúng, sau đó mới cân nhắc mức độ chi tiết và khả năng quan sát.

## 6. Mã Java: dùng Logger, không in ra System.out

Một ví dụ tool Java xử lý thông tin đơn hàng:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;

public class OrderTools {

    private static final Logger log =
            LoggerFactory.getLogger(OrderTools.class);

    @Tool(
        name = "get_order_status",
        description = "Tra cứu trạng thái đơn hàng bằng mã."
    )
    public String getOrderStatus(
            @ToolParam(description = "Mã đơn hàng") String orderId) {

        log.info("Tra cứu trạng thái đơn hàng {}", orderId);

        // Ví dụ minh họa; hệ thống thật sẽ gọi dịch vụ nghiệp vụ.
        return "Đơn " + orderId + " đang được giao.";
    }
}
~~~

Tool này cần được đăng ký với MCP Server theo API/cấu hình phù hợp phiên bản Spring AI đang sử dụng. Khi client gọi `tools/call`, giá trị `return` là **kết quả nghiệp vụ** mà thư viện MCP có thể đưa vào response; `log.info(...)` đi qua Logback và được đưa ra stderr theo cấu hình ở mục trước.

Không dùng:

~~~java
// SAI với MCP STDIO:
System.out.println("Đang tra cứu đơn " + orderId);
System.out.println("Đã tìm thấy trạng thái đơn");
~~~

Hai dòng trên sẽ xen vào các bản tin JSON-RPC mà client đang đọc.

Nếu cần ghi một lỗi để chẩn đoán:

~~~java
try {
    // Gọi dịch vụ nghiệp vụ thật.
} catch (RuntimeException ex) {
    log.error("Không truy vấn được trạng thái đơn hàng", ex);
    // Sau khi log, xử lý/trả lỗi theo hợp đồng tool của ứng dụng.
    throw ex;
}
~~~

Ví dụ thứ hai nhấn mạnh **cách ghi log**, không đưa ra chính sách bắt buộc phải ném lại mọi exception. Tùy nghiệp vụ và cách tích hợp Spring AI, bạn có thể cần chuyển lỗi thành kết quả công cụ phù hợp và tránh lộ stack trace cho mô hình. Dù chọn cách nào, tuyệt đối không `printStackTrace(System.out)`.

### 6.1. Đừng nhầm phản hồi JSON-RPC với log

Khi một lời gọi tool thành công, client có thể nhận:

~~~json
{
  "jsonrpc": "2.0",
  "id": 8,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn DH-108 đang được giao."
      }
    ],
    "isError": false
  }
}
~~~

Khi request không hợp lệ ở tầng giao thức, kết quả có thể là response chứa `error`. Khi công cụ thực thi thất bại, hợp đồng tool có thể biểu diễn lỗi bằng `result.isError: true` và nội dung phù hợp.

Cả hai loại dữ liệu này thuộc **luồng JSON-RPC trên stdout** do MCP SDK quản lý. Log chẩn đoán chi tiết về exception thuộc **stderr**. Không thay một response MCP bằng vài dòng văn bản thường trên stdout vì client không có cách ghép chúng với `id` của request.

## 7. Khởi chạy tiến trình STDIO đúng cách

MCP Client thường gọi chương trình server như một child process, ví dụ về ý tưởng cấu hình:

~~~json
{
  "mcpServers": {
    "orders": {
      "command": "java",
      "args": [
        "-jar",
        "/opt/apps/orders-mcp-server.jar"
      ]
    }
  }
}
~~~

Đây là **ví dụ định dạng cấu hình của một ứng dụng MCP Client**, không phải schema chung bắt buộc của đặc tả MCP. Tên key và cách cung cấp biến môi trường tùy MCP Client đang dùng.

Trong mô hình này:

1. Client khởi chạy tiến trình `java`.
2. Client ghi JSON-RPC vào **stdin** của server.
3. Client đọc JSON-RPC từ **stdout** của server.
4. Client có thể đọc/log **stderr** hoặc để hệ điều hành thu thập riêng.
5. Khi client dừng hoặc đóng kết nối, server nên kết thúc đúng vòng đời transport được triển khai.

Nếu chạy từ shell script, tránh in trạng thái khởi động lên stdout:

~~~sh
#!/bin/sh
# Nếu cần, thông báo này đi ra stderr.
printf '%s\n' 'Launching MCP server' >&2

# exec để process Java thay thế shell wrapper.
exec java -jar /opt/apps/orders-mcp-server.jar
~~~

Một script sai:

~~~sh
#!/bin/sh
echo "Starting MCP server..."   # làm bẩn stdout
java -jar /opt/apps/orders-mcp-server.jar
~~~

**Tuyệt đối tránh `2>&1` trong đường chạy client/server STDIO.** Cách redirect này gộp stderr vào stdout, khiến ngay cả logger đã được cấu hình đúng cũng làm nhiễu kênh giao thức.

### 7.1. Trường hợp chạy trong container

Với container, stdout và stderr vẫn là hai luồng được hệ thống runtime thu thập. Nhưng nếu MCP Client giao tiếp qua STDIO với tiến trình server trong container, đầu ra giao thức cần được chuyển nguyên vẹn tới client, còn log nằm trên kênh stderr hoặc kênh logging độc lập.

Không giả định rằng `docker logs` là “stdout thuần”: nhiều công cụ xem log sẽ tổng hợp cả stdout và stderr khi hiển thị. Cần đo đúng đường truyền mà client thực sự đang đọc.

## 8. Kiểm chứng log không xâm nhập stdout

### 8.1. Đo riêng từng luồng

Khi chẩn đoán, có thể redirect hai luồng vào hai file **chỉ trong một phiên thử nghiệm riêng**.

Linux/macOS:

~~~bash
java -jar orders-mcp-server.jar 1>protocol.stdout 2>diagnostics.stderr
~~~

Windows Command Prompt:

~~~bat
java -jar orders-mcp-server.jar 1>protocol.stdout 2>diagnostics.stderr
~~~

`1>` là stdout, `2>` là stderr. Trên Windows, `cmd.exe` hữu ích cho phép quan sát redirect của tiến trình native; một số lệnh redirection trong Windows PowerShell 5.1 có thể xử lý encoding của native output khác mong đợi.

**Giới hạn của phép thử này:** nếu không có MCP Client gửi request vào stdin, server có thể chỉ chờ hoặc kết thúc khi nhận EOF. Vì vậy một file `protocol.stdout` rỗng trong lần chạy này chưa chứng minh server đã trả response đúng. Cần thêm một bài kiểm tra dùng MCP Client thực tế để thực hiện `initialize` và gọi tool.

Tuy nhiên, phép thử này rất hữu ích để phát hiện **banner/log xuất hiện khi khởi động**, trước khi có request.

### 8.2. Kiểm thử end-to-end với MCP Client

Hãy dùng một client STDIO thực tế để:

1. Khởi chạy MCP Server bằng lệnh `java -jar ...` với logging chuyển sang stderr.
2. Gửi request `initialize` với `protocolVersion` phù hợp, xác nhận response cùng `id` và thương lượng capability thành công.
3. Gửi `notifications/initialized` theo vòng đời MCP.
4. Gửi `tools/list` và kiểm tra danh sách công cụ được công bố.
5. Gửi `tools/call` với tham số hợp lệ, sau đó tham số không hợp lệ và trường hợp nghiệp vụ lỗi.
6. Khi các request đang chạy, bật log mức phù hợp để xác nhận thông điệp chẩn đoán xuất hiện **chỉ trong stderr**.
7. Dừng tiến trình và kiểm tra log shutdown/stack trace nếu có vẫn không ghi ra stdout.

### 8.3. Tiêu chí kiểm tra dữ liệu stdout

Đối với mỗi dòng dữ liệu thực sự nhận được trên stdout:

- Có thể giải mã UTF-8 và parse như **một** thông điệp JSON.
- Nội dung là một bản tin JSON-RPC hợp lệ của phiên bản MCP/transport đang dùng: có `jsonrpc: "2.0"` và hình dạng request, response hoặc notification phù hợp.
- Response có `id` khớp request; không xuất hiện dòng banner, `INFO`, `WARN`, stack trace hoặc văn bản debug.
- Không có escape sequence tạo màu terminal, progress bar hoặc ký tự điều khiển bất thường ở giữa thông điệp.
- Một lời gọi tool phát sinh log trên stderr **không thêm bất kỳ dòng văn bản thường nào** vào stdout.

Trong các ví dụ tài liệu, JSON được trình bày nhiều dòng để dễ đọc. Trên kênh STDIO thực tế, thông điệp được mã hóa thành **một dòng JSON**, không gửi pretty-printed JSON nhiều dòng để client hiểu nhầm mỗi dòng là một message.

### 8.4. Kiểm thử hồi quy nên có

| Tình huống | Điều cần quan sát |
| --- | --- |
| Khởi động thông thường | stdout không có Spring Boot banner hoặc log khởi động |
| Công cụ gọi thành công | Kết quả hợp đồng MCP đúng, log nếu có chỉ ở stderr |
| Công cụ báo lỗi nghiệp vụ | Client nhận kết quả/lỗi theo contract; stack trace không lọt stdout |
| Tham số tool không hợp lệ | Client nhận lỗi có cấu trúc, không có text chẩn đoán chen ngang |
| Nhiều lời gọi song song | Mỗi response ghép đúng `id`; log xen kẽ chỉ ở stderr |
| Server bị lỗi khởi tạo | stderr có thông tin chẩn đoán; stdout không chứa stack trace thô |
| Dừng ứng dụng | Thông điệp shutdown, nếu có, không vào stdout |
| Chạy qua wrapper/container | Wrapper không thêm `echo` hoặc gộp stderr vào stdout |

Đừng chỉ kiểm tra rằng “không thấy log” trong một lần chạy khi log level quá cao; cần phát sinh **ít nhất một log có chủ đích** và xác nhận nó được chuyển đúng luồng.

## 9. Xử lý khi client báo không đọc được JSON-RPC

Một quy trình chẩn đoán hợp lý:

~~~mermaid
flowchart TD
    A["Client STDIO báo lỗi parse / handshake"] --> B["Thu riêng stdout và stderr"]
    B --> C{"stdout có banner hoặc log?"}
    C -- "Có" --> D["Sửa println, banner, appender, wrapper"]
    D --> E["Chạy lại initialize / tools/list"]
    C -- "Không" --> F{"JSON-RPC đúng encoding và format dòng?"}
    F -- "Không" --> G["Kiểm tra BOM/SDK/transport và nguồn ghi stdout"]
    G --> E
    F -- "Có" --> H["Kiểm tra protocolVersion, capability và vòng đời MCP"]
    H --> E
    E --> I{"Client trao đổi thành công?"}
    I -- "Chưa" --> B
    I -- "Rồi" --> J["Bổ sung kiểm thử hồi quy"]
~~~

Các câu hỏi cụ thể:

**1. Client báo “Unexpected token S in JSON”.**  
Kiểm tra stdout có bắt đầu bằng `Starting...` hoặc `Spring Boot...` không. Nếu có, tắt banner và chuyển logger/wrapper ra stderr.

**2. Logback đã trỏ stderr nhưng client vẫn lỗi.**  
Tìm `System.out.println` trong code và các thư viện/agent/wrapper khác. Logback không thể tự chặn mọi output được viết trực tiếp lên `System.out`.

**3. Có log WARN/ERROR khi gọi tool, nhưng JSON-RPC vẫn hợp lệ.**  
Đó có thể là tình huống đúng: log trên stderr không làm hỏng stdout. Hãy xem lỗi nghiệp vụ trong JSON-RPC response và phân loại kết quả theo hợp đồng tool.

**4. Terminal cho thấy log và JSON xen kẽ, nhưng client chạy bình thường.**  
Chưa đủ cơ sở kết luận lỗi. Terminal thường hiển thị hai stream cùng lúc; dùng redirect riêng để xác minh.

**5. Đã redirect stderr nhưng ứng dụng không phản hồi.**  
Kiểm tra `stdin` còn được nối với client không, phiên bản MCP được thương lượng, timeout, cấu hình transport và việc server có thực sự khởi động. Không phải mọi lỗi không phản hồi đều do log.

**6. Đổi logging rồi vẫn không khởi tạo được client.**  
Tách vấn đề version Spring AI BOM, dependency, quyền truy cập, giao thức MCP và transport. Không tự suy từ lỗi handshake rằng logger còn sai nếu stdout đã sạch.

## 10. Bảo mật và quan sát hệ thống

Log có thể chứa dữ liệu nhạy cảm. Dù stderr tách khỏi stdout, bạn vẫn cần:

- Không log access token, API key, chuỗi xác thực hoặc dữ liệu cá nhân toàn phần.
- Chỉ ghi những trường cần thiết để chẩn đoán: method MCP, tên tool, `request id` (nếu có), thời gian xử lý và mã lỗi; che giá trị `arguments` nhạy cảm.
- Chọn nơi lưu stderr phù hợp với môi trường, thiết lập quyền truy cập và chính sách lưu trữ.
- Giữ kết quả tool ở API MCP hợp lệ để `ChatClient` và model có thể sử dụng; log không phải kênh phản hồi cho model.
- Với tool có tác dụng phụ, lưu dấu vết nghiệp vụ phục vụ audit bằng cơ chế phù hợp. Log stderr chỉ hỗ trợ chẩn đoán, không thay thế kiểm soát quyền hoặc cơ chế chống thực thi trùng.

Lưu ý: Spring AI BOM quản lý phiên bản thư viện. Nó không bảo đảm Logback đã trỏ `System.err` và không thể ngăn code bên ngoài gọi `System.out.println`. Nguyên tắc “stdout dành riêng cho giao thức” cần được kiểm tra mỗi khi đổi starter, logging backend, phiên bản Java, wrapper hoặc môi trường triển khai.

## 11. Thực hành: sửa một MCP Server đang làm bẩn stdout

**Bối cảnh:** Một MCP Server dùng `get_order_status` đang chạy qua STDIO. MCP Client khởi tạo thất bại khi ứng dụng in startup banner và dòng log INFO ra stdout. Sau khi sửa logger, tool vẫn chứa một lệnh `System.out.println`.

### Yêu cầu thực hiện

1. Kiểm tra ứng dụng dùng đúng Spring AI MCP Server starter và cấu hình STDIO theo phiên bản đã chọn.
2. Thiết lập `spring.main.banner-mode: "off"`; cân nhắc `web-application-type: none` với tiến trình chỉ dùng STDIO.
3. Cấu hình Logback `ConsoleAppender` trỏ `System.err`, kiểm tra mọi appender khác.
4. Thay `System.out.println` trong công cụ bằng SLF4J Logger; giữ nội dung trả về của tool qua `return` hoặc API phản hồi MCP.
5. Chạy thử với stdout và stderr được redirect vào hai file riêng, xác nhận log khởi động nằm đúng luồng.
6. Dùng MCP Client thực gửi `initialize`, `tools/list`, `tools/call`; cố tình phát sinh một log INFO và một lỗi nghiệp vụ.
7. Kiểm chứng stdout chỉ chứa JSON-RPC hợp lệ; stderr chứa log dự kiến; sau đó kiểm tra thêm tình huống dừng server và chạy qua launcher thực tế.

**Tiêu chí đạt:** Client hoàn thành khởi tạo và gọi tool; mỗi thông điệp stdout có thể phân tích theo hợp đồng MCP; log chẩn đoán không xuất hiện trong stdout; tool lỗi vẫn được trả qua cơ chế giao thức thay vì in text ra stdout.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Với MCP STDIO, `stdout` dùng để làm gì?  
**Đáp án:** Mang các thông điệp JSON-RPC của MCP Server tới MCP Client. Không dùng để in log hoặc banner.

**Câu 2.** Vì sao `logging.level.root=ERROR` chưa đủ giải quyết?  
**Đáp án:** Nó chỉ giảm log qua logger; banner, `System.out.println` và output từ thư viện/wrapper vẫn có thể làm bẩn stdout.

**Câu 3.** Logback console appender phải cấu hình `target` nào?  
**Đáp án:** `System.err` để chuyển log console ra stderr.

**Câu 4.** Vì sao không dùng `2>&1` khi MCP Client đọc stdout?  
**Đáp án:** Vì nó gộp stderr vào stdout, khiến log trở thành dữ liệu mà client cố parse thành JSON-RPC.

**Câu 5.** Terminal hiển thị log lẫn JSON-RPC có chắc stdout bị bẩn không?  
**Đáp án:** Chưa chắc. Terminal thường hiển thị cả stdout lẫn stderr; cần tách luồng để kết luận.

**Câu 6.** Tool bị lỗi nên trả stack trace lên stdout cho dễ debug không?  
**Đáp án:** Không. Log stack trace (đã kiểm soát dữ liệu nhạy cảm) lên stderr; trả lỗi qua hợp đồng MCP/tool có cấu trúc.

**Câu 7.** Chỉ kiểm tra stdout lúc khởi động đã đủ chưa?  
**Đáp án:** Chưa. Cần thử khi gọi tool thành công, lỗi, nhiều request đồng thời và shutdown để bắt output phát sinh muộn.

## Ghi nhớ

Với **MCP STDIO**, `stdin` nhận thông điệp từ client, **`stdout` chỉ phát thông điệp JSON-RPC**, còn **`stderr` dành cho log chẩn đoán**. Khi xây dựng MCP Server bằng Spring AI, hãy tắt Spring Boot banner, đưa ConsoleAppender của logging backend sang `System.err`, loại bỏ mọi `System.out.println` và tránh wrapper hoặc redirect gộp hai luồng. Kiểm tra bằng MCP Client thật, từ khởi tạo đến gọi tool và xử lý lỗi, để bảo đảm stdout không bị nhiễu trong toàn bộ vòng đời tiến trình.
