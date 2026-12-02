# Xử lý logging, progress và thông báo đổi danh mục bằng annotation

## Bối cảnh và mục tiêu

Trong **Spring AI MCP** (`SPRING_AI_MCP`), một MCP Server không chỉ cung cấp **tools**, **resources** và **prompts** theo các hợp đồng khám phá/gọi/đọc thống nhất. Server và client còn trao đổi **notifications** để ứng dụng có thể quan sát tiến độ công việc, nhận thông điệp logging có cấu trúc và biết khi danh mục tools/resources/prompts thay đổi.

Chương **Request context và tính năng MCP tùy chọn** tập trung vào phần khó hơn một lời gọi `tools/call` thông thường: **thông tin nào thuộc request hiện tại, tính năng nào phải thương lượng, một method được khai báo bằng annotation có thể phát thông báo bằng cách nào, và phía client phải xử lý ra sao**.

Ví dụ: MCP Server cung cấp tool `build_inventory_report`. Khi MCP Client gọi tool này, server cần:

1. Xác định đúng request/client session và actor đang được cấp quyền.
2. Ghi log kỹ thuật bằng SLF4J **mà không làm hỏng transport**.
3. Nếu client có yêu cầu nhận tiến độ, gửi `notifications/progress` với **progress token** tương ứng.
4. Trả kết quả cuối cùng của `tools/call`, kể cả khi đã gửi nhiều progress notifications.
5. Khi **thực sự thêm/xóa/sửa danh mục tools**, thông báo `notifications/tools/list_changed` nếu đã quảng bá hỗ trợ, để client chủ động gọi lại `tools/list`.

Sau bài học, bạn có thể:

- Phân biệt **Spring logging** với **MCP protocol logging**.
- Hiểu `logging/setLevel`, `notifications/message`, các mức severity và capability liên quan.
- Truyền/giữ **request context**, `_meta.progressToken` và phát `notifications/progress` đúng request.
- Phân biệt **progress event**, **response kết thúc** và **cancellation**.
- Phân biệt các thông báo **tools/resources/prompts list changed** và resource content updated.
- Tổ chức annotation-driven MCP handlers với Spring AI mà **không giả định annotation tự kích hoạt tất cả notifications**.
- Kiểm thử tình huống thiếu capability, nhiều clients đồng thời, timeout, reconnect, schema thay đổi và lộ dữ liệu.

> **Lưu ý về version/API:** `@McpTool` và `@McpToolParam` thuộc mô hình annotation của **MCP Java SDK** ở các bản có hỗ trợ; khác với `@Tool`/`@ToolParam` của Spring AI Tool Calling. API lấy request context, các loại annotation dành cho event listeners, tên phương thức phát notification và registrar có thể khác giữa các phiên bản MCP Java SDK/Spring AI. Các ví dụ JSON dưới đây tập trung vào **hợp đồng giao thức**; những phần được ghi **pseudocode** là thiết kế cần ánh xạ sang SDK đã khóa phiên bản, **không phải Java có thể biên dịch nguyên xi**. Đừng tự đoán có sẵn `@McpProgress`, `@McpLogging` hoặc các annotation list-changed nếu chưa xác minh artifact/API của phiên bản đang dùng.

## 1. Bức tranh tổng thể: request, response và notification

MCP sử dụng JSON-RPC để trao đổi thông điệp. Ba dạng thường gặp:

| Dạng thông điệp | Có `id`? | Ví dụ | Ý nghĩa |
| --- | --- | --- | --- |
| **Request** | Có | `tools/call`, `logging/setLevel` | Yêu cầu xử lý và chờ response tương ứng |
| **Response** | Có cùng `id` với request | `result` hoặc `error` | Hoàn thành một request, hoặc trả lỗi của nó |
| **Notification** | **Không** có request ID | `notifications/message`, `notifications/progress` | Sự kiện một chiều; không chờ JSON-RPC response |

**Một notification không hoàn thành tool call.** Nếu server gửi `notifications/progress` ở mức 90%, client vẫn phải chờ **response cuối cùng** của `tools/call`. Tương tự, `notifications/tools/list_changed` không kèm toàn bộ danh mục; client phải đọc lại bằng `tools/list`.

~~~mermaid
sequenceDiagram
    participant Client as MCP Client
    participant Server as MCP Server
    participant Tool as Annotated tool/service
    Client->>Server: initialize
    Server-->>Client: capabilities (tools, logging...)
    Client->>Server: tools/call + _meta.progressToken
    Server->>Tool: Bind arguments + request context
    Tool-->>Server: Đã hoàn thành bước 1
    Server-->>Client: notifications/progress
    Tool-->>Server: Đã hoàn thành bước 2
    Server-->>Client: notifications/message (khi phù hợp)
    Server-->>Client: notifications/progress
    Tool-->>Server: Kết quả cuối cùng
    Server-->>Client: tools/call result
~~~

Trong sơ đồ, sự kiện được gửi từ server tới **đúng client/session** qua kênh MCP. Không nên phát một progress token thuộc request của tenant A vào kết nối tenant B.

### 1.1. Tại sao nói “tính năng tùy chọn”?

Không phải mọi MCP Server hay Client đều hỗ trợ cùng tập tính năng. Server có thể cung cấp tools nhưng không hỗ trợ protocol logging hoặc subscriptions; client có thể không yêu cầu progress; phiên bản SDK có thể có API emit nhưng không có annotation registrar cho use case đó. **Kiểm capabilities và contract thật** thay vì tự suy rằng phiên MCP có mọi chức năng.

## 2. Request context gồm những gì?

Khi tool method được đánh dấu `@McpTool` và gọi qua `tools/call`, method không chỉ nhận business arguments. Bên trong handler/adapter còn có **ngữ cảnh của lời gọi hiện tại**.

| Thành phần context | Nguồn tin cậy | Mục đích |
| --- | --- | --- |
| **MCP request ID** | Tầng JSON-RPC/session của SDK | Ghép request với response cuối cùng |
| **Progress token** | `params._meta.progressToken` do caller đề nghị | Ghép progress notifications với một operation |
| **Connection/session identity** | Transport/client manager | Chọn đúng kênh để gửi thông báo |
| **Authenticated principal/actor** | Tầng security đáng tin cậy | Authorization, tenant scoping, audit |
| **Correlation/trace ID** | Ứng dụng/gateway sinh hoặc xác minh | Theo dõi xuyên MCP Client/Server/downstream |
| **Deadline/cancellation state** | Tầng request/SDK | Ngắt công việc khi phù hợp |
| **Business arguments** | `tools/call.params.arguments` | Dữ liệu đầu vào cần validate |

**Business arguments không phải auth context.** Không gửi `isAdmin=true` hoặc `tenantId="vip"` do model tự tạo rồi dùng để xác định quyền. Request context đúng phải lấy principal từ tầng kết nối/HTTP authorization/host đáng tin cậy hoặc ngữ cảnh do SDK cung cấp theo phiên bản.

### 2.1. Context qua nhiều luồng thực thi

Với server **WebMVC**, bạn có thể thấy request được xử lý trên servlet thread. Với **WebFlux/Reactor**, handler có thể chạy qua event loop hoặc scheduler. Với **STDIO**, server là tiến trình con và thường mang quyền OS của tiến trình. Không mặc định `ThreadLocal` hay `SecurityContextHolder` được truyền chính xác qua mọi callback async.

Nếu handler annotated chạy bất đồng bộ, hãy dùng **request context propagation** được SDK/framework hỗ trợ và integration test qua transport thật. **Không lưu “current actor” hoặc “current progressToken” trong field mutable của một singleton Spring bean**: các request đồng thời sẽ giẫm dữ liệu nhau.

### 2.2. Token tiến độ khác request ID

`progressToken` là khóa do **bên gửi request** cung cấp để ghép tiến độ. Nó không phải bearer token, phiên đăng nhập hay ID của dữ liệu nghiệp vụ. JSON-RPC `id` dùng để ghép response. Không thay thế một loại bằng loại còn lại và không dùng progressToken làm chứng cứ ủy quyền.

## 3. Khai báo tool bằng annotation và ranh giới trách nhiệm

Một handler có thể khai báo bằng annotation trong lớp Spring bean:

~~~java
import org.springframework.stereotype.Component;

// Import McpTool và McpToolParam từ MCP Java SDK phù hợp.
@Component
public class ReportMcpTools {

    private final InventoryReportService reports;

    public ReportMcpTools(InventoryReportService reports) {
        this.reports = reports;
    }

    @McpTool(
        name = "build_inventory_report",
        description = "Tạo báo cáo tồn kho cho kỳ được phép; có thể mất thời gian")
    public ReportSummary buildInventoryReport(
            @McpToolParam(description = "Kỳ báo cáo dạng YYYY-MM")
            String period) {

        if (period == null ||
                !period.matches("[0-9]{4}-(0[1-9]|1[0-2])")) {
            throw new IllegalArgumentException("Kỳ báo cáo không hợp lệ");
        }

        // reports là service nghiệp vụ của dự án, không phải SDK class.
        return reports.buildForAuthorizedActor(period);
    }
}
~~~

`ReportSummary` và `InventoryReportService` là **các kiểu do dự án tự định nghĩa**. Đoạn code thể hiện **khai báo một MCP tool**, không khẳng định sẽ tự phát progress/logging/list-changed. Để tool thực sự có mặt trong `tools/list`, cần annotation scanner/registrar được SDK/starter hỗ trợ và gắn với MCP Server.

### 3.1. Annotation làm gì, không làm gì?

| Thành phần | Làm được | Không tự bảo đảm |
| --- | --- | --- |
| `@McpTool` | Cung cấp metadata để registrar tạo tool definition và handler | Tự tạo client session, gửi progress hay list-changed |
| `@McpToolParam` | Mô tả business arguments cho input schema | Kiểm mọi business constraint, phân quyền |
| `@Component` | Đưa class vào Spring context | Đăng ký tool với MCP Server |
| SDK annotation scanner/registrar | Đọc metadata và tạo tool handlers | Tự cập nhật catalog runtime khi một bean thay đổi |
| Request context của SDK | Cấp thông tin lời gọi/đường gửi notification theo contract | Tự truyền auth qua mọi thread/transport |
| SLF4J `Logger` | Ghi log cho vận hành ứng dụng | Tự phát MCP `notifications/message` |

Nếu SDK của một phiên bản cung cấp annotation để **nhận** notifications hoặc **đánh dấu** callback, hãy phân biệt nó với annotation để **phát** thông báo. “Gắn annotation” không được hiểu là có thể gọi một event bất kỳ mà không có context, capability và client/session đích.

## 4. Hai kênh logging: log ứng dụng và log MCP

Trong Spring AI MCP Server thường có hai loại logging:

**Logging vận hành:** SLF4J/Logback, stdout/stderr hoặc hệ quan sát như OpenTelemetry. Nó hỗ trợ operator xem lỗi, trace và performance.

**MCP protocol logging:** server gửi một notification `notifications/message` tới MCP Client. Client có thể dùng `logging/setLevel` để yêu cầu mức logging mong muốn nếu server hỗ trợ.

| Đặc tính | SLF4J/Logback | MCP logging |
| --- | --- | --- |
| Đối tượng nhận | Operator/log collector | MCP Client đang kết nối |
| Kênh | App logging framework | JSON-RPC notification qua transport |
| Cấu hình mức | Spring logging config | `logging/setLevel` theo contract |
| Nội dung | Lỗi hệ thống, trace, metrics | Sự kiện liên quan đến phiên MCP/operation |
| Quan hệ với annotation | Có thể log trong annotated method | Cần API/bridge phát notification phù hợp |
| Bảo mật | Phân quyền log collector | Phân quyền/giới hạn thông tin gửi client |

**Không tự chuyển tất cả SLF4J logs thành MCP notifications.** Những log như SQL, token, exception message nội bộ hoặc stack trace có thể bị lộ cho client. Chỉ phát nội dung đã được kiểm duyệt và hữu ích cho client.

### 4.1. Trường hợp STDIO

Với transport **STDIO**, stdout của tiến trình server dành cho các thông điệp MCP. Ghi log console, Spring Boot banner hoặc `System.out.println` ra stdout có thể làm hỏng JSON-RPC. Nên chuyển log vận hành sang **stderr** hoặc nơi thu log khác. Ngược lại, **MCP `notifications/message` được gửi bằng SDK qua transport hợp lệ**, không bằng cách in thủ công JSON lên stdout.

## 5. Hợp đồng protocol logging: capabilities và setLevel

Nếu server hỗ trợ MCP logging, phản hồi `initialize` có thể công bố capability:

~~~json
{
  "capabilities": {
    "logging": {}
  }
}
~~~

Đây là **trích đoạn capabilities**, không phải toàn bộ response initialize. Khi đã xác nhận server hỗ trợ, client có thể gửi:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "logging/setLevel",
  "params": {
    "level": "warning"
  }
}
~~~

`logging/setLevel` là **request**, nên có `id` và server trả response theo giao thức. Một response thành công có thể có result rỗng:

~~~json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {}
}
~~~

Không gọi `logging/setLevel` mù khi capability logging không được công bố. Thông thường mức được đặt là **ngưỡng severity** cho các thông báo protocol logging, không được suy thành hành vi chỉnh `logging.level.root` của Spring Boot.

### 5.1. Các mức severity

Các mức log chuẩn trong MCP logging được thiết kế theo các severity kiểu syslog:

| Level | Diễn giải điển hình |
| --- | --- |
| `debug` | Chi tiết chẩn đoán ít quan trọng |
| `info` | Thông tin hoạt động thông thường |
| `notice` | Sự kiện đáng chú ý nhưng không nhất thiết là lỗi |
| `warning` | Dấu hiệu rủi ro hoặc tình huống bất thường |
| `error` | Lỗi trong thao tác/luồng xử lý |
| `critical` | Lỗi nghiêm trọng ảnh hưởng tính năng |
| `alert` | Vấn đề cần chú ý xử lý khẩn |
| `emergency` | Tình trạng đặc biệt nghiêm trọng |

Hãy đối chiếu enum mức logging với protocolVersion/SDK thực tế. **Đừng thêm `trace` chỉ vì SLF4J hỗ trợ TRACE** nếu schema MCP logging của phiên bản đang dùng không có giá trị đó.

### 5.2. Notification log phía server

Server có thể gửi thông điệp:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/message",
  "params": {
    "level": "notice",
    "logger": "inventory-report",
    "data": {
      "operation": "build_inventory_report",
      "status": "started",
      "correlationId": "req-471"
    }
  }
}
~~~

Điểm quan trọng:

- Notification **không có `id`**; client không gửi JSON-RPC response riêng cho event.
- `level` là mức severity, `logger` có thể định danh nguồn phát.
- `data` có thể là object chứa thông tin đủ dùng; không phải toàn bộ application context.
- Không đưa token, tên khách, email, dữ liệu đơn hàng nhạy cảm hoặc stack trace nội bộ vào log gửi client.
- Một client có thể từ chối/không xử lý notification; server không nên phụ thuộc vào việc nhận log để hoàn thành tool call.

### 5.3. Ví dụ log ứng dụng đúng ranh giới

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class ReportAuditLogger {
    private static final Logger log =
            LoggerFactory.getLogger(ReportAuditLogger.class);

    public void recordStart(String correlationId) {
        log.info("inventory report start correlationId={}", correlationId);
    }

    public void recordFailure(String correlationId, String errorCategory) {
        log.warn("inventory report failed correlationId={} category={}",
                correlationId, errorCategory);
    }
}
~~~

Code trên là **SLF4J logging** và không tạo `notifications/message`. Để gửi MCP protocol logs, sử dụng **API phát notification** của MCP Java SDK với request/session context và capability đúng phiên bản. Không trộn logger của SLF4J với API notification bằng cách nối chuỗi ra stdout.

## 6. Progress: ai tạo token và notification gắn vào request nào?

Progress hữu ích với công cụ chạy lâu như xây báo cáo, indexing dữ liệu hoặc xử lý một tập bản ghi lớn. MCP thiết kế notification `notifications/progress` gắn với **progress token** mà bên gọi request đã cung cấp.

### 6.1. Client gửi request kèm progressToken

Một lời gọi tool minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "tools/call",
  "params": {
    "name": "build_inventory_report",
    "arguments": {
      "period": "2026-11"
    },
    "_meta": {
      "progressToken": "report-471"
    }
  }
}
~~~

`_meta.progressToken` thuộc metadata của **request**. Nó có thể là string hoặc number theo schema/phiên bản MCP tương ứng. Token phải được phân biệt giữa các lời gọi đang hoạt động; sử dụng **connection/session + token** để tránh ghép nhầm giữa clients.

**Không nhầm `progressToken` với authorization token**, không chuyển nó thành parameter nghiệp vụ của annotated tool và không dùng nó để tìm dữ liệu khách.

### 6.2. Server gửi progress notification

Khi một mốc công việc hoàn tất:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-471",
    "progress": 25,
    "total": 100,
    "message": "Đã kiểm tra dữ liệu đầu vào"
  }
}
~~~

Sau đó:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/progress",
  "params": {
    "progressToken": "report-471",
    "progress": 80,
    "total": 100,
    "message": "Đang tổng hợp kết quả"
  }
}
~~~

`progress` diễn tả lượng công việc đã hoàn thành; `total` có thể có nếu server biết tổng lượng, còn `message` giúp UI diễn giải trạng thái. Khi tổng lượng thay đổi hoặc không biết trước, **đừng hiển thị phần trăm giả**. Nếu `total` thiếu, ứng dụng có thể dùng progress không xác định (`indeterminate`) với status text.

### 6.3. Response cuối cùng vẫn bắt buộc

Sau khi hoàn thành, server trả **response có cùng JSON-RPC request ID `10`**:

~~~json
{
  "jsonrpc": "2.0",
  "id": 10,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đã xây xong báo cáo tồn kho cho kỳ 2026-11"
      }
    ],
    "isError": false
  }
}
~~~

Client không được coi progress 100/100 là response nghiệp vụ thành công. Công việc có thể thất bại khi commit, serialize, upload hoặc authorization được kiểm tra lại ở bước cuối. Kết quả cuối cùng cũng có thể là **tool-level error** (`isError: true`) hoặc lỗi giao thức, và phải được phân loại đúng.

## 7. Phát progress từ handler annotation: nguyên tắc triển khai

Gắn `@McpTool` lên `buildInventoryReport` **không tự tạo progress**. Cần một cơ chế để handler truy cập **context của đúng MCP request đang chạy** và gọi API send progress của SDK.

Quy trình đúng:

~~~mermaid
flowchart TD
    Call["tools/call có _meta.progressToken"] --> Bind["Annotation registrar bind tool arguments"]
    Bind --> Context["SDK request context của lời gọi"]
    Context --> Service["Business service xử lý nhiều bước"]
    Service --> Event["Progress callback (business layer)"]
    Event --> Test{"Request có token và client hỗ trợ?"}
    Test -->|Có| Notify["SDK gửi notifications/progress"]
    Test -->|Không| Skip["Chỉ xử lý nghiệp vụ, không phát progress"]
    Service --> Result["Trả tools/call response cuối cùng"]
~~~

### 7.1. Một interface callback không phụ thuộc SDK

Để business logic không gắn chặt vào MCP Java SDK, có thể định nghĩa interface Java:

~~~java
@FunctionalInterface
public interface ProgressReporter {
    void report(long done, long total, String message);

    static ProgressReporter noop() {
        return (done, total, message) -> { };
    }
}
~~~

Service có thể thực hiện các bước nghiệp vụ và báo tiến độ:

~~~java
public final class ReportJob {

    public String run(String period, ProgressReporter progress) {
        progress.report(0, 100, "Bắt đầu");

        // Thực hiện các bước thật tại service/repository.
        verifyPeriod(period);
        progress.report(20, 100, "Đã kiểm tra kỳ");

        loadAuthorizedData(period);
        progress.report(60, 100, "Đã tải dữ liệu được phép");

        aggregate(period);
        progress.report(90, 100, "Đã tổng hợp");

        saveReport(period);
        progress.report(100, 100, "Hoàn tất");

        return "Báo cáo hoàn tất";
    }

    // verifyPeriod, loadAuthorizedData, aggregate và saveReport là các
    // phương thức phải được dự án tự triển khai; không phải MCP SDK API.
}
~~~

Đoạn trên minh họa **ý tưởng tách tầng nghiệp vụ**, chưa phải một class hoàn chỉnh có đầy đủ methods. Adapter MCP sẽ cung cấp `ProgressReporter`:

- Có token → callback gửi `notifications/progress` qua SDK request context.
- Không có token hoặc progress không được hỗ trợ → dùng `ProgressReporter.noop()`.

Không giữ progressToken trong static field hoặc singleton bean. Mỗi lời gọi có **callback context riêng**.

### 7.2. Pseudocode cho annotated handler có request context

Vì type/method context khác giữa các bản MCP Java SDK, biểu diễn sau là **pseudocode**, không phải Java:

~~~text
@McpTool(name="build_inventory_report", description="...")
handler(period, SDK_INJECTED_REQUEST_CONTEXT):
    actor = trustedIdentity(SDK_INJECTED_REQUEST_CONTEXT)
    authorize(actor, period)
    progressToken = SDK_INJECTED_REQUEST_CONTEXT.request.progressToken

    reporter = NOOP
    if progressToken exists AND notification API is supported:
        reporter = (done, total, message) ->
            SDK_INJECTED_REQUEST_CONTEXT.sendProgress(
                token=progressToken,
                progress=done,
                total=total,
                message=message
            )

    result = reportJob.run(period, reporter)
    return result
~~~

Các tên `SDK_INJECTED_REQUEST_CONTEXT`, `sendProgress` và `trustedIdentity` ở trên **là nhãn khái niệm**, không phải tên Java API được cam kết. Khi dùng annotation MCP-native, hãy kiểm tra xem **scanner có hỗ trợ injection context dưới dạng parameter đặc biệt không**, hoặc cần handler/specification tường minh. Nếu scanner không hỗ trợ context, **không thêm một parameter “context” tùy ý vào `@McpToolParam`**; client có thể bị yêu cầu gửi nó trong JSON schema, vừa sai contract vừa nguy hiểm.

### 7.3. Quy tắc giữ progress có ý nghĩa

1. Chỉ gửi khi có token/request context phù hợp; không tự chế một progress token mới và coi client đã subscribe.
2. Với cùng một operation, giá trị `progress` nên không giảm và không vượt `total` khi `total` có ý nghĩa.
3. Không phát quá dày: có thể gộp cập nhật theo mốc hoặc khoảng thời gian hợp lý.
4. Mỗi message nên ngắn, không chứa PII, SQL, token hoặc toàn bộ dữ liệu.
5. Gửi cho **đúng session**; các request song song có token khác nhau.
6. Nếu lỗi sau mốc 90%, response cuối phải báo lỗi; không nói “đã hoàn tất” chỉ vì progress gần 100.
7. Nếu client hủy request, kiểm cancellation theo SDK; đừng tiếp tục spam progress trên session đã đóng.
8. Với async handler, giữ context và token qua scheduler theo cơ chế được framework hỗ trợ.

## 8. Phân biệt progress, cancellation và background jobs

Progress thông báo trạng thái của **một request đang xử lý**. Nó không thay thế cơ chế quản lý công việc nền hoặc hàng đợi.

| Cơ chế | Ý nghĩa | Điều không được suy |
| --- | --- | --- |
| `notifications/progress` | Cập nhật tiến độ cho operation có token | Tool đã hoàn thành, dữ liệu đã commit |
| Final `tools/call` response | Kết quả hoặc lỗi của request | Các thay đổi nghiệp vụ không thể bị rollback sau đó |
| `notifications/cancelled` (nếu hỗ trợ) | Bên gửi yêu cầu hủy theo contract | Server đã hoàn tác hoàn toàn tác dụng phụ |
| Job ID nghiệp vụ | Định danh tác vụ trong hệ thống backend | MCP progressToken là job ID bền vững |
| Reconnect | Thiết lập lại phiên MCP | Notifications cũ được giao lại chính xác một lần |

Nếu báo cáo chạy nhiều phút/giờ và có yêu cầu theo dõi sau khi ứng dụng đóng kết nối, nên thiết kế **job lifecycle** độc lập: tool tạo job có idempotency, tool đọc trạng thái job, tool lấy kết quả. MCP progress có thể bổ sung trải nghiệm khi lời gọi còn mở, **không tự cung cấp durable job queue**.

### 8.1. HTTP timeout và tác dụng phụ

Nếu client timeout sau khi nhận 80% progress, backend vẫn có thể đang lưu kết quả. Không tự retry một tool tạo giao dịch chỉ dựa vào việc không thấy response. Cần tra trạng thái theo job/business ID và idempotency key trước khi thử lại.

## 9. Thông báo đổi danh mục: ba nhóm khác nhau

MCP có ba nhóm catalog chính:

| Nhóm danh mục | Method khám phá | Server notification |
| --- | --- | --- |
| Tools | `tools/list` | `notifications/tools/list_changed` |
| Resources | `resources/list` | `notifications/resources/list_changed` |
| Prompts | `prompts/list` | `notifications/prompts/list_changed` |

Thông báo này báo **danh sách/định nghĩa công bố có thể đã thay đổi**, không phải kết quả mới của một tool, không phải nội dung resource mới và không thay thế lời gọi `list`.

### 9.1. Capability phải khớp hành vi

Server có thể công bố trong `initialize`:

~~~json
{
  "capabilities": {
    "tools": {
      "listChanged": true
    },
    "resources": {
      "listChanged": true,
      "subscribe": false
    },
    "prompts": {
      "listChanged": true
    }
  }
}
~~~

Đây là phần rút gọn; capabilities thực tế tùy server, transport, SDK và protocolVersion. **Không tự bật `listChanged: true` nếu server/registrar không có khả năng phát thông báo tương ứng**.

Một client cũng không nên giả định notifications chắc chắn tới nơi: kết nối có thể mất, phiên có thể đổi và SDK có thể chưa gắn handler. Khi cần độ chính xác cao, client nên kiểm tra lại catalog vào lúc initialize/reconnect hoặc theo một chính sách refresh riêng.

### 9.2. Notification tools changed

Sau khi server thực sự thay đổi danh sách/định nghĩa tool:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

Client nhận notification rồi gọi:

~~~json
{
  "jsonrpc": "2.0",
  "id": 20,
  "method": "tools/list",
  "params": {}
}
~~~

Client nên làm mới **definitions** và schema, không chỉ tên tool. Nếu có pagination, cần đọc các trang đến hết bằng `nextCursor` để có catalog đầy đủ trước khi cập nhật cache/ToolCallbackProvider.

### 9.3. Notification resources changed

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/resources/list_changed"
}
~~~

Client gọi lại `resources/list` và kiểm các URI/metadata. **Đây không phải `notifications/resources/updated`**, vốn liên quan **nội dung của một URI đã được subscribe** nếu server hỗ trợ subscription. Không dùng list_changed làm bằng chứng nội dung cụ thể đã đổi hoặc đã được fetch vào `ChatClient`.

### 9.4. Notification prompts changed

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/prompts/list_changed"
}
~~~

Client gọi lại `prompts/list` và làm mới name/description/arguments; nếu đã cache kết quả `prompts/get` hoặc gợi ý `completion/complete`, cân nhắc invalidation theo chính sách. Không tự cho rằng thông báo này đã gửi toàn bộ `messages[]` mới.

## 10. Annotation và catalog động: giới hạn thường bị bỏ qua

Khi phát triển MCP Server với annotation:

~~~java
@Component
public class CatalogTools {

    @McpTool(name = "search_catalog",
            description = "Tìm sản phẩm trong danh mục được phép")
    public String searchCatalog(
            @McpToolParam(description = "Từ khóa")
            String query) {
        // Service nghiệp vụ cần validate input và kiểm quyền.
        return "Kết quả minh họa cho: " + query;
    }
}
~~~

Annotation registrar thường quét methods và đăng ký tool definitions **khi ứng dụng khởi động hoặc tại lifecycle mà SDK quy định**. Việc gọi `searchCatalog` 100 lần **không làm thay đổi tools/list**, vì vậy **không cần phát `notifications/tools/list_changed` sau mỗi invocation**.

Một catalog chỉ thực sự thay đổi khi:

- Một tool mới được đăng ký hoặc tool cũ bị gỡ khỏi danh mục đang công bố.
- Tên, `description`, `inputSchema` hoặc metadata ảnh hưởng đến discovery được thay đổi ở runtime.
- Server chuyển phiên triển khai/kết nối khiến client cần lấy catalog mới.
- Chính sách hiển thị tools theo session thay đổi và server có cơ chế catalog phù hợp.

**Một chú ý quan trọng:** Nếu annotation scanner chỉ quét tại startup, việc thêm một Spring bean mới vào source code **không làm đang chạy tự có thêm tool**. Thường bạn phải deploy/restart, lúc đó client có thể cần initialize lại và tải danh mục. Nếu cần cập nhật runtime, SDK/starter phải hỗ trợ **dynamic registration/removal** hoặc một registrar có thể refresh; đừng giả định annotation tự làm điều đó.

### 10.1. Trình tự cập nhật catalog đúng

~~~mermaid
sequenceDiagram
    participant Admin as Configuration/administrator
    participant Registry as Tool registry / registrar
    participant Server as MCP Server
    participant Client as MCP Client
    Admin->>Registry: Yêu cầu cập nhật tool definition
    Registry->>Registry: Validate uniqueness/schema/permission
    Registry->>Registry: Cập nhật registry thành công
    Registry->>Server: Catalog changed event
    Server-->>Client: notifications/tools/list_changed
    Client->>Server: tools/list
    Server-->>Client: Catalog mới (+ cursor nếu có)
    Client->>Client: Kiểm schema, rebuild callback snapshot
~~~

**Cập nhật registry thành công trước, rồi mới phát notification.** Nếu phát trước khi definition được ghi nhận, client gọi `tools/list` có thể thấy dữ liệu cũ và bỏ lỡ thời điểm thay đổi. Với nhiều cập nhật liên tiếp, có thể gom notifications để tránh storm; client vẫn phải hỗ trợ tải catalog mới một cách nhất quán.

### 10.2. Pseudocode cho publisher sau khi registrar thay đổi

~~~text
onAuthorizedCatalogUpdate(change):
    validateChange(change)
    applyChangeAtomicallyToRegistry(change)
    for each activeAuthorizedSession:
        if session advertises/supports listChanged and transport is ready:
            sdkPublisher.sendToolsListChanged(session)

    // Client receiving:
    invalidateCatalogCache()
    refreshed = fetchAllToolsListPages()
    validateNamesSchemasAndPermissions(refreshed)
    publishNewToolCallbackSnapshotAtomically()
~~~

`sendToolsListChanged` là **tên khái niệm**, không phải API Java SDK được bảo đảm. Cách lấy active sessions, gửi tới clients, gắn listener qua annotation hay dùng feature specification phụ thuộc MCP Java SDK và transport. Không đưa tên pseudo method này vào source production mà chưa kiểm tài liệu phiên bản.

## 11. Client nhận notifications và cập nhật ChatClient

MCP Client có thể được cấu hình để nhận protocol logs, progress và list-changed notifications. Nhưng **Spring AI ChatClient không tự bảo đảm đổi bộ tool definitions ngay giữa một cuộc hội thoại** khi danh mục MCP đổi.

### 11.1. Trách nhiệm của các tầng

| Tầng | Nhiệm vụ |
| --- | --- |
| MCP transport/client | Nhận và giải mã notifications, gắn với đúng connection |
| Notification handlers | Phân loại logging/progress/catalog change theo protocol |
| Application registry | Giữ snapshot tools/resources/prompts và metadata theo server |
| Tool callback bridge | Công bố đúng tool definitions và route đến MCP Client tương ứng |
| `ChatClient` | Dựng request đến model bằng callbacks/current context mà app cung cấp |
| Security/policy | Quyết định tool nào được phép xem/gọi theo actor, tenant và use case |

### 11.2. Thay snapshot an toàn

Nếu đang có 10 model requests dùng alias `product_search`, trong khi catalog thay schema:

1. Nhận `notifications/tools/list_changed`.
2. Tải đủ catalog mới cho connection tương ứng.
3. Kiểm xung đột tên/alias và policy.
4. Tạo snapshot registry mới.
5. Công bố snapshot mới **một cách nguyên tử** cho các request mới.
6. Với request đang chạy, giữ mapping nhất quán hoặc fail rõ khi schema không còn tương thích.

Không âm thầm remap alias `product_search` sang tool cùng tên ở một server khác vì server gốc không còn công bố tool. Điều đó có thể là **cross-server privilege escalation**.

### 11.3. Mỗi connection có catalog riêng

Nếu client A và client B cùng có tool `search`, một list-changed notification của client A **chỉ vô hiệu hóa catalog A**, không phải toàn bộ catalog có tên `search`. Khóa nên bao gồm **connection/server identity + original tool name**. Đối với dữ liệu nhạy cảm, cache còn cần actor/tenant scope khi phù hợp.

## 12. Hỗ trợ đồng bộ/bất đồng bộ và transport

| Mô hình | Gợi ý triển khai |
| --- | --- |
| **STDIO + sync** | Client/Server làm việc trên pipes; stdout phải sạch, notifications cùng transport |
| **STDIO + async** | Cần giữ context và thứ tự/giao thức khi phản hồi và notification đan xen |
| **Streamable HTTP + WebMVC** | Xác thực request/session, dispatcher threads, timeout, đồng bộ phù hợp |
| **Streamable HTTP + WebFlux** | Chú ý Reactor context, event loop, backpressure và blocking code |
| **Nhiều MCP clients** | Ghép notifications với đúng connection và operation token; không trộn sessions |

### 12.1. Không gửi notifications tùy ý bằng HTTP response khác

Thông điệp MCP phải đi theo **transport và session semantics** được phiên bản MCP/SDK hỗ trợ. Không dùng `System.out.println` để gửi JSON-RPC logging trên STDIO, không POST một payload notification tới endpoint ngẫu nhiên nếu SDK không hỗ trợ và không mặc định server gửi được progress sau khi request/session đóng.

### 12.2. Context propagation trong WebFlux

Một handler annotated có thể thực thi bên ngoài thread nhận HTTP request. Cần bảo toàn **principal**, **correlation ID**, **progress token** và cancellation state bằng context API chính thức, không dùng field mutable của singleton. Nếu cần thực hiện JDBC blocking trên WebFlux event loop, chọn WebMVC hoặc cô lập blocking theo cơ chế scheduler/executor phù hợp.

## 13. Bảo mật và quyền riêng tư

Logging, progress và catalog notifications đều có thể vô tình rò thông tin:

- `notifications/message` có thể chứa nội dung nghiệp vụ chưa được lọc.
- Progress message có thể lộ tên khách, mã tài khoản hoặc số lượng records nhạy cảm.
- `tools/list`/`resources/list`/`prompts/list` có thể chứa metadata đủ để lộ chức năng nội bộ.
- Một notification phát nhầm session có thể tiết lộ tồn tại của tool/tenant khác.
- Server không xác minh danh tính có thể nhận request gây tải lớn từ client không được phép.

### 13.1. Nguyên tắc an toàn

1. **Least privilege:** chỉ expose catalogs và tools phù hợp với actor/use case.
2. **Per-request authorization:** server kiểm quyền tại `tools/call`/`resources/read`, không chỉ tại list.
3. **Context trust:** principal lấy từ kênh xác thực, không lấy từ tool arguments hoặc progressToken.
4. **Minimize data:** protocol log/progress chỉ chứa trạng thái cần thiết.
5. **Rate limiting:** tránh logging/progress storms gây nghẽn transport và client UI.
6. **Session isolation:** progress và notifications nhạy cảm phải tới đúng session.
7. **Secrets:** không ghi token, auth header, SQL secrets hoặc payload nguyên bản vào logs.
8. **Audit:** các sự kiện quyền, chỉnh catalog và tool side effects được audit riêng, không coi MCP logging là bản ghi bền vững duy nhất.

### 13.2. Không để model hoặc catalog metadata chỉ đạo quyền

Tool description, resource text và prompt template là dữ liệu/gợi ý từ server; chúng **không được phép ghi đè** system policy hay cấp quyền làm những hành động nhạy cảm. Ngay cả khi client nhận progress “đã hoàn tiền”, trạng thái tài chính phải được xác minh bằng nguồn nghiệp vụ tin cậy, không dựa vào một status string.

## 14. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `@McpTool` có mặt nhưng `tools/list` trống | Annotation scanner/registrar chưa được kích hoạt | Kiểm đúng SDK/starter, bean registration |
| Client gọi `logging/setLevel` bị lỗi | Server không hỗ trợ logging capability hoặc method | Kiểm initialize capabilities |
| SLF4J log không xuất hiện trong client | App logs khác MCP protocol logs | Dùng SDK notification API nếu cần |
| STDIO bị lỗi JSON parser | Banner/log ghi ra stdout | Chuyển logs sang stderr |
| Progress không hiển thị | Client không gửi progressToken | Kiểm request `params._meta` |
| Progress bị gắn vào request khác | Dùng static/current token chung giữa calls | Giữ session + token theo context |
| Progress 100% nhưng tool failed | Nhầm progress với final response | Chờ `tools/call` result; phân loại `isError` |
| Notification đến sai tenant | Broadcast thiếu session/authorization scope | Định tuyến theo context và policy |
| SDK không có `@McpProgress` | Đoán tên annotation không tồn tại | Kiểm API version; dùng handler/context được hỗ trợ |
| Bean annotated xuất hiện nhưng runtime catalog không đổi | Scanner chỉ chạy tại startup | Restart hoặc dynamic registrar được hỗ trợ |
| Catalog đã đổi mà client vẫn cũ | Không hỗ trợ listChanged, listener chưa đăng ký | Refresh/poll theo policy, xử lý reconnect |
| Nhận listChanged nhưng schema vẫn cũ | Client chưa gọi lại `tools/list` hoặc cache stale | Invalidate/refresh đầy đủ các trang |
| Resources content đổi nhưng client không biết | Nhầm `resources/list_changed` với `resources/updated` | Dùng subscription/refresh đúng |
| Có 2 servers cùng tool name `search` | Catalog merge không có namespace | Registry theo connection + tool |
| Client có notification nhưng ChatClient dùng schema cũ | Tool callback snapshot không được rebuild | Sync bridge và snapshot nhất quán |
| Progress gửi quá thường xuyên | Không throttle các milestones | Gộp event, giới hạn kích thước/tần suất |
| Server chết giữa task | Reconnect/timeout không xử lý trạng thái uncertain | Kiểm job status/idempotency trước retry |

### 14.1. Chẩn đoán theo tầng

**Transport:** STDIO EOF, HTTP session lỗi, stdout không sạch.

**Protocol:** initialize capability thiếu, method không hỗ trợ, JSON-RPC error.

**Annotation registration:** method được đánh dấu nhưng registrar không đăng ký.

**Request context:** token/principal không truyền được qua handler/scheduler.

**Business:** task lỗi, side effect không rõ, progress không tương ứng milestone thật.

**Client catalog:** notification nhận được nhưng chưa gọi lại `list`, schema/alias stale.

Tách các tầng giúp không sửa Java annotation khi sự cố thật nằm ở HTTP auth hoặc cache của phía client.

## 15. Ma trận kiểm thử logging, progress và list-changed

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| N01 | Initialize server có logging | Capability `logging` được công bố nếu server hỗ trợ |
| N02 | Client `logging/setLevel(warning)` | Server xử lý/response đúng contract |
| N03 | Server gửi `notifications/message` | Client nhận severity/logger/data được lọc |
| N04 | STDIO server ghi SLF4J log | Không phá stdout/JSON-RPC |
| N05 | `tools/call` có progressToken | Tiến độ gắn đúng token, nhiều milestones hợp lý |
| N06 | `tools/call` không có progressToken | Tool vẫn hoạt động, không gửi token tùy tạo |
| N07 | Hai clients chạy đồng thời | Không trộn progress tokens/sessions |
| N08 | Tool hoàn thành sau progress 100% | Chỉ final response quyết định thành công |
| N09 | Tool lỗi sau progress 80% | Tool-level error được báo trung thực |
| N10 | Client hủy giữa operation | Không hứa rollback; cleanup/cancel theo SDK |
| N11 | Thêm tool vào registry runtime | Nếu hỗ trợ, phát `tools/list_changed` sau cập nhật |
| N12 | Đổi inputSchema một tool | Client refresh, callback snapshot mới đúng |
| N13 | Chỉ chạy một tool không đổi catalog | **Không** phát listChanged vô cớ |
| N14 | Thêm resource descriptor | Phát `resources/list_changed` nếu hỗ trợ |
| N15 | Sửa nội dung một URI | Không nhầm catalog change với resource updated |
| N16 | Đổi prompt arguments | Phát `prompts/list_changed` nếu hỗ trợ |
| N17 | Có pagination ở `tools/list` | Client đọc hết trang trước khi thay snapshot |
| N18 | Reconnect sau mất session | Khởi tạo/refresh lại, không tin cache cũ mù |
| N19 | Client không hỗ trợ notification handler | Server vẫn xử lý request theo contract |
| N20 | Authorization khác tenant | Không lộ log/progress/catalog riêng |
| N21 | MDC/ThreadLocal qua async | Context truyền đúng, không lẫn actor |
| N22 | Tool description chứa prompt injection | Không cấp quyền/không coi là policy |

### 15.1. Test annotation registration và event wiring

Unit test Java chỉ gọi trực tiếp `buildInventoryReport("2026-11")` **không kiểm được** scanner, JSON-RPC, context injection hoặc notification routing. Cần integration test chạy MCP Server thật hoặc server fixture trong test:

~~~text
Given:
  MCP Server đăng ký @McpTool build_inventory_report
  Client đã initialize, có progress notification handler
  Client gửi tools/call với _meta.progressToken = "test-17"

Expect:
  tools/list có build_inventory_report đúng name/schema
  callback nhận notifications/progress với token "test-17"
  progress tăng theo thứ tự hợp lý
  tools/call vẫn trả final response có id tương ứng
  không có notification nào lộ PII
~~~

Khi SDK annotation registrar không hỗ trợ request context injection, test phải phát hiện **không có progress** và triển khai adapter/context API phù hợp thay vì giả định pass chỉ vì method có `@McpTool`.

### 15.2. Kiểm bằng MCP Inspector

MCP Inspector hoặc client kiểm thử tương thích giúp thử:

1. `initialize` và capabilities.
2. `tools/list` để xác nhận annotated methods đã được đăng ký.
3. `tools/call` với/không có `_meta.progressToken` tùy khả năng UI/CLI phiên bản.
4. Nếu hỗ trợ, lắng nghe `notifications/progress` và `notifications/message`.
5. Kích hoạt thay đổi catalog runtime theo cách SDK cho phép rồi quan sát listChanged.
6. Gọi lại `tools/list` để xác nhận danh mục mới.

Không phải mọi phiên bản Inspector đều có UI cho tất cả notifications hoặc giúp dễ xem raw events. Nếu không có, dùng MCP Client test fixture có notification handlers và lưu bằng chứng protocol hợp lệ, không tự kết luận server thiếu tính năng.

## 16. Bài thực hành: tool báo cáo có progress và catalog cập nhật

**Bài toán:** Tạo một Spring AI MCP Server có annotated tool `build_inventory_report(period)`. Tool xử lý ba bước: xác minh kỳ, đọc dữ liệu được phép, tổng hợp/lưu kết quả. MCP Client có thể nhận progress nếu gửi token. Server hỗ trợ protocol logging có giới hạn và có cách đăng ký thêm tool `get_report_status(reportId)` khi tính năng được triển khai.

### Bước 1. Viết hợp đồng

~~~text
Tool: build_inventory_report
Arguments: period (string, format YYYY-MM, required)
Side effect: tạo/cập nhật báo cáo theo chính sách
Authorization: actor được phép tạo báo cáo trong tenant hiện tại
Response: reportId, status, createdAt hoặc lỗi
Progress: 0/20/60/90/100 theo milestones thực
Protocol log: only operation category, correlationId, no PII
Catalog change: khi tool definition được add/remove/update thật
~~~

### Bước 2. Khai báo annotation và đăng ký

Dùng `@McpTool`, `@McpToolParam` để công bố method như mục 3; kiểm annotation scanner/registrar của MCP Java SDK đã chọn. Nếu registrar không hỗ trợ context, dùng **explicit handler/specification** theo API SDK để lấy request context; không làm một tham số context thường xuất hiện trong `inputSchema`.

### Bước 3. Thêm progress adapter

1. Viết `ProgressReporter` tách rời SDK.
2. Từ MCP request context, xác định progressToken nếu request có.
3. Với token hợp lệ, gắn adapter gọi **SDK progress notification API** đúng session.
4. Nếu token không tồn tại, dùng reporter no-op.
5. Chỉ ghi milestones đã thực hiện thật; không log dữ liệu nhạy cảm.

### Bước 4. Logging

Sử dụng SLF4J vào stderr/collector và thiết lập mức ứng dụng riêng. Nếu MCP logging được hỗ trợ, công bố capability và hiện thực `logging/setLevel` bằng API SDK, sau đó chỉ gửi những `notifications/message` đã được chọn lọc. Thử `warning`, `info` và kiểm khả năng lọc mức.

### Bước 5. Catalog changed

Với registrar/runtime registry hỗ trợ dynamic tool update:

1. Đăng ký hoặc cập nhật tool `get_report_status`.
2. Chỉ sau khi registry thay đổi thành công, phát `notifications/tools/list_changed`.
3. MCP Client gọi lại `tools/list` và dựng lại catalog callbacks an toàn.
4. Nếu SDK không hỗ trợ dynamic registration, mô phỏng nâng version/restart/reconnect và kiểm client tải catalog mới. **Không nói đã gửi notification runtime nếu không có API thực.**

### Bước 6. Thử lỗi

- Gọi tool không có token: tool vẫn trả final result.
- Hai requests có token khác: không lẫn progress hoặc quyền.
- Client hủy giữa thao tác: kiểm trạng thái job, tránh side effect lặp.
- Đổi schema tool: client phát hiện stale callback.
- Phát listChanged trước khi registry update: test phải phát hiện race và sửa thứ tự.
- Server gửi log chứa token giả lập: kiểm lớp lọc không để lộ.
- HTTP/STDIO bị ngắt: có timeout, cleanup và reconnect policy.

### Bước 7. Ghi nhận kết quả

| Tiêu chí | Bằng chứng cần thu |
| --- | --- |
| Annotation registration | `tools/list` có tên/schema chính xác |
| Handshake/capabilities | Ghi protocolVersion, logging/listChanged có hay không |
| Protocol log | `notifications/message` đúng level, không lộ bí mật |
| Progress | Token đúng, milestones đúng, response cuối độc lập |
| Catalog refresh | Nhận listChanged nếu hỗ trợ, client gọi lại `tools/list` |
| Context isolation | Không trộn actor/tenant giữa requests đồng thời |
| Exception/timeout | Lỗi tách theo transport/protocol/business |
| ChatClient | Tool callback catalog được cập nhật/route đúng |
| Shutdown | Không rò sessions, child processes hoặc background tasks |

**Tiêu chí hoàn thành:** Tool annotated thực sự đăng ký trên MCP Server; server/client trao đổi logging/progress theo protocol và context chính xác, **không giả lập notification bằng application logs**; chỉ phát listChanged khi catalog đổi; client làm mới định nghĩa an toàn; security và tool side effects được kiểm soát độc lập.

## 17. Ghi nhớ

- **Annotation tạo ra tool handler/catalog entry, không tự tạo mọi notification.** `@McpTool`/`@McpToolParam` khác với các callbacks dùng để phát/nhận sự kiện trong SDK.
- **SLF4J/Logback khác MCP logging.** `logging/setLevel` và `notifications/message` là hợp đồng giao thức; stdout STDIO phải sạch.
- **Progress token gắn với request** thông qua `params._meta.progressToken`; `notifications/progress` không thay response cuối của `tools/call`.
- **Không có token → không tự tạo progress token để gửi tùy ý.** Giữ context theo request/session và cô lập các requests đồng thời.
- **Progress 100% không chứng minh nghiệp vụ đã commit.** Đọc final response và xử lý timeout/retry/side effects theo chính sách.
- **`notifications/tools/list_changed`, `notifications/resources/list_changed` và `notifications/prompts/list_changed` là ba sự kiện khác nhau**; chúng yêu cầu client tự tải lại danh mục tương ứng.
- **Resource list changed khác resource content updated.** Thay đổi nội dung một URI không đồng nghĩa thêm/xóa URI khỏi catalog.
- Annotation scanner thường chạy ở startup; **dynamic catalog update cần API registrar/registry thực sự hỗ trợ** và chỉ thông báo sau khi cập nhật thành công.
- **Capabilities quyết định lời gọi nào nên dùng**; không giả định logging, subscription, progress event API hoặc annotation event listener có sẵn ở mọi version.
- MCP client và `ChatClient` phải quản lý snapshot tool definitions/alias nhất quán sau catalog refresh, không đổi route giữa chừng.
- **Authentication, authorization, privacy và tenant isolation** luôn được xử lý ở các lớp tin cậy; logging/progress/tool descriptions không cấp quyền.
- Kiểm thử toàn đường **initialize → annotated registration → tools/call → notifications → final response → catalog refresh**, đặc biệt thiếu token, sai context, reconnect và server lỗi.

**Tài liệu tham khảo để đối chiếu phiên bản:** MCP Specification (Logging, Utilities/Progress, Tools, Resources, Prompts, Lifecycle) — https://modelcontextprotocol.io/specification; MCP Java SDK — https://github.com/modelcontextprotocol/java-sdk; Spring AI MCP — https://docs.spring.io/spring-ai/reference/api/mcp.html; Spring AI MCP Server — https://docs.spring.io/spring-ai/reference/api/mcp/mcp-server-boot-starter-docs.html. Trước khi sao chép code dùng request context hoặc notification publishers, hãy xác minh annotation/module, API và transport của bộ phiên bản Spring AI/MCP Java SDK đang sử dụng.
