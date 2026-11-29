# Xử lý kiểu trả về đồng bộ và bất đồng bộ phù hợp server

Khi hiện thực tool cho **Spring AI MCP** (Spring AI tích hợp **Model Context Protocol**), việc chọn kiểu trả về của một Java method ảnh hưởng trực tiếp đến cách MCP Server thực thi công cụ, xử lý thời gian chờ và tạo **CallToolResult** cho MCP Client. Một phương thức trả ngay **StockResult** có đường xử lý khác với phương thức trả **CompletableFuture<StockResult>**, **Mono<StockResult>** hoặc một luồng **Flux<StockResult>**.

Bài học thuộc chương **Hiện thực và đăng ký công cụ phía server**. Nội dung giải thích cách phân biệt mô hình **SYNC/ASYNC** của MCP Server, kiểu trả về của service/tool, cách đăng ký handler phù hợp và cách đưa một kết quả hợp lệ từ dịch vụ nghiệp vụ qua MCP Client đến **ChatClient**. Đây là một phần quan trọng khi xây dựng MCP Server qua STDIO hay Streamable HTTP, cung cấp tools/resources/prompts theo hợp đồng thống nhất và kiểm soát các tình huống lỗi khi gọi tool.

**Điểm mấu chốt:** MCP Client nhận một kết quả theo hợp đồng **tools/call**; backend thực thi đồng bộ hay bất đồng bộ là quyết định của chương trình server. Một Java method trả **Mono** hoặc **CompletableFuture** không tự động khiến MCP Server hiểu, chờ và tuần tự hóa giá trị bên trong nếu adapter/SDK đang sử dụng không hỗ trợ kiểu đó.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **mô hình server SYNC/ASYNC**, **kiểu trả về Java**, **transport STDIO/HTTP** và **streaming của ChatClient**.
2. Thiết kế tool đồng bộ trả về giá trị rõ ràng hoặc kết quả không có dữ liệu mà vẫn biểu diễn trạng thái thành công/lỗi chính xác.
3. Chuyển các kết quả từ **CompletionStage/CompletableFuture** và **Reactor Mono** thành một **CallToolResult** đúng vòng đời.
4. Biết khi nào **Flux** phù hợp với dữ liệu nghiệp vụ và vì sao Flux không tự tạo nhiều kết quả tools/call độc lập.
5. Phân loại lỗi nghiệp vụ, exception, timeout và cancellation; bảo vệ thao tác có tác dụng phụ bằng idempotency.
6. Đăng ký Java tool trong Spring AI và nhận diện những giới hạn của provider khi gặp kiểu reactive/future.
7. Kiểm tra khả năng thực tế của Spring AI/MCP Java SDK, cấu hình server và những kết quả client nhìn thấy trên wire.
8. Lập kiểm thử cho SYNC/ASYNC, dữ liệu có cấu trúc, lỗi phân quyền, mất kết nối và giới hạn tài nguyên.

## 2. Tình huống: hai tool kho hàng với thời gian xử lý khác nhau

Hãy xây một **inventory-mcp-server** công bố:

- **get_stock(sku, warehouseCode)**: đọc tồn kho ở một nguồn dữ liệu cục bộ hoặc truy vấn rất ngắn.
- **estimate_restock(sku, warehouseCode)**: tổng hợp dự báo từ một HTTP API chậm hoặc dịch vụ phân tích ngoài hệ thống.

Câu hỏi của người dùng:

> Kho HCM còn bao nhiêu SKU-18, và nếu nhập bổ sung thì khi nào hàng đến?

Ứng dụng trợ lý có **ChatClient**, **MCP Client** và một **MCP Server** chứa **InventoryTools**. Mô hình có thể đề nghị gọi cả hai tool. Tool đầu tiên có thể được triển khai đồng bộ vì backend trả kết quả nhanh. Tool thứ hai thích hợp với bất đồng bộ nếu cần chờ mạng trong khi xử lý nhiều request đồng thời.

Hai kết quả nghiệp vụ mẫu:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "available": 42,
  "asOf": "2026-11-28T08:30:00Z"
}
~~~

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "estimatedDays": 5,
  "confidence": "MEDIUM"
}
~~~

Đây là dữ liệu giả để học. Đường đi thực tế cần xác thực người gọi, kiểm tra quyền trên kho, xử lý nguồn dữ liệu lỗi và trả kết quả có giới hạn. **Việc dùng phương thức bất đồng bộ không làm dữ liệu hay lời gọi tự nhiên trở nên có thẩm quyền hơn.**

## 3. Phân biệt bốn chiều thường bị nhầm

| Chiều | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| **MCP transport** | Thông điệp truyền giữa client và server qua đâu? | STDIO, Streamable HTTP hoặc transport tương thích cũ. |
| **Mô hình thực thi MCP Server** | Server SDK điều phối handler và kết quả theo cách nào? | SYNC hoặc ASYNC/reactive, tùy starter và API. |
| **Kiểu trả về Java** | Java method đưa kết quả cho caller theo hình thức nào? | StockResult, String, Mono<StockResult>, CompletionStage<StockResult>. |
| **Kết quả trên giao thức MCP** | MCP Client nhận gì từ tools/call? | JSON-RPC response chứa CallToolResult hoặc một lỗi được biểu diễn đúng hợp đồng. |

Một ví dụ quan trọng: MCP Server chạy trên **Streamable HTTP** có thể vẫn xử lý một tool bằng Java method đồng bộ. Một MCP Server qua **STDIO** có thể có adapter bất đồng bộ nếu SDK hỗ trợ. Lựa chọn transport không chứng minh kiểu method được chấp nhận.

Tương tự, **streaming câu trả lời LLM qua ChatClient** khác với việc MCP tool dùng **Flux**. Streaming của LLM phục vụ giao diện hội thoại; Flux trong ứng dụng Java là loại publisher có thể phát nhiều phần tử. MCP tools/call thường có **một kết quả logic cho một request**; việc truyền tiến độ hoặc nhiều thông điệp phải dùng đúng cơ chế giao thức mà client/server hỗ trợ.

### 3.1. Đường thực thi đến người dùng

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Spring AI ChatClient
    participant L as LLM
    participant T as ToolCallback / MCP Client
    participant S as MCP Server
    participant B as Business Service
    U->>C: Hỏi tồn kho và dự báo
    C->>L: Prompt + định nghĩa tools
    L-->>C: tool_call estimate_restock(...)
    C->>T: Thực thi callback
    T->>S: MCP tools/call
    S->>B: Bắt đầu tác vụ nghiệp vụ
    Note over S,B: SYNC: trả trực tiếp hoặc ASYNC: hoàn tất sau
    B-->>S: Giá trị thành công hoặc lỗi
    S-->>T: CallToolResult trên JSON-RPC
    T-->>C: Tool result
    C->>L: Đưa kết quả vào lượt mô hình tiếp
    L-->>C: Câu trả lời cho người dùng
    C-->>U: Văn bản đã tổng hợp
~~~

**SYNC/ASYNC thay đổi cách chờ ở giữa**, không thay đổi yêu cầu kiểm tra đầu vào, xác thực người dùng, quyền thao tác hoặc cấu trúc hợp đồng MCP.

## 4. Những kiểu trả về phổ biến của Java method

| Kiểu trả về | Bản chất | Cách dùng hợp lý | Điều phải kiểm tra với MCP Server |
|---|---|---|---|
| **String** | Giá trị đồng bộ dạng văn bản. | Tool trả mô tả ngắn, không cần ứng dụng trích trường. | Chuyển thành content text đúng, không chứa dữ liệu nhạy cảm. |
| **record/POJO/Map** | Giá trị đồng bộ có cấu trúc. | Tool trả DTO nghiệp vụ. | SDK serialize ra content/structuredContent như mong muốn; schema đúng. |
| **List/array** | Giá trị đồng bộ nhiều phần tử. | Trả danh sách nhỏ, phân trang rõ. | Kết quả JSON/cấu trúc không vượt giới hạn kích thước. |
| **void/Void** | Không có payload nghiệp vụ rõ ràng. | Thao tác chỉ tạo tác dụng phụ, nhưng cần hợp đồng xác nhận. | Xác định cách SDK biểu diễn thành công, tránh lẫn với lỗi/null. |
| **Optional<T>** | Giá trị có thể vắng mặt. | Nội bộ service biểu diễn kết quả tìm kiếm. | Chuyển thành DTO trạng thái hoặc tool error trước khi xuất bản. |
| **CompletableFuture<T> / CompletionStage<T>** | Giá trị sẽ hoàn tất trong tương lai. | Tích hợp API bất đồng bộ, kết hợp nhiều thao tác. | Provider/handler có chờ completion hay chỉ serialize đối tượng Future? |
| **Mono<T>** | Publisher Reactor phát 0 hoặc 1 phần tử. | Handler reactive hoặc adapter ASYNC. | Server có subscribe/await đúng thời điểm và map terminal signal không? |
| **Flux<T>** | Publisher Reactor phát 0 đến nhiều phần tử. | Streaming/đọc nhiều bản ghi trong nội bộ, hoặc gom trang có giới hạn. | Không mặc định mỗi onNext là một CallToolResult; cần adapter/giao thức phù hợp. |

**Kiểu method không phải cam kết wire format.** Với Spring AI, provider dựa trên reflection có thể dùng JSON conversion để biến return value thành text. Với một SDK khác, handler có thể cần tự trả **CallToolResult**. Vì vậy, sau khi đăng ký tool cần đọc **tools/list** và gọi **tools/call** thực sự để xem client nhận được gì.

### 4.1. Đồng bộ không có nghĩa luôn nhanh

Một method trả trực tiếp **StockResult** có thể chờ API 60 giây, khóa một worker thread và gây cạn pool. Ngược lại, một method trả **Mono<StockResult>** vẫn có thể chứa một đoạn truy vấn JDBC blocking. Đánh giá thực tế phải xem **bản chất I/O, timeout, pool thread và cách SDK gọi handler**, không chỉ nhìn tên kiểu trả về.

## 5. Tool đồng bộ: trả DTO và ánh xạ lỗi rõ ràng

Một tool đọc kho đơn giản có thể dùng Java record cho dữ liệu:

~~~java
// DTO công bố cho bên ngoài; không dùng entity chứa trường bí mật.
public record StockResult(
    String sku,
    String warehouseCode,
    int available,
    String asOf
) {}
~~~

Dịch vụ nghiệp vụ xử lý trực tiếp và kiểm tra quyền:

~~~java
@Service
public class InventoryService {
    private final InventoryRepository repository;
    private final StockAccessPolicy accessPolicy;

    public InventoryService(
        InventoryRepository repository,
        StockAccessPolicy accessPolicy
    ) {
        this.repository = repository;
        this.accessPolicy = accessPolicy;
    }

    public StockResult getStock(
        String sku, String warehouseCode, AuthenticatedCaller caller
    ) {
        accessPolicy.requireRead(caller, warehouseCode);

        InventorySnapshot snapshot =
            repository.findCurrent(sku, warehouseCode)
                .orElseThrow(() -> new StockNotFoundException(sku));

        if (snapshot.available() < 0) {
            throw new InvalidStockStateException("Số lượng âm");
        }

        return new StockResult(
            sku, warehouseCode,
            snapshot.available(),
            snapshot.asOf().toString()
        );
    }
}
~~~

Các kiểu **InventoryRepository**, **StockAccessPolicy**, **AuthenticatedCaller** và các exception riêng là abstraction miền nghiệp vụ cần được hiện thực trong dự án; đoạn này tập trung vào contract của tool, chưa phải chương trình Java độc lập có thể biên dịch ngay.

Tool Spring AI có thể được khai báo:

~~~java
@Component
public class InventoryTools {
    private final InventoryService service;
    private final CurrentCallerProvider callerProvider;

    public InventoryTools(
        InventoryService service, CurrentCallerProvider callerProvider
    ) {
        this.service = service;
        this.callerProvider = callerProvider;
    }

    @Tool(
        name = "get_stock",
        description = "Tra cứu tồn kho của SKU tại kho được phép xem"
    )
    public StockResult getStock(
        @ToolParam(description = "Mã SKU") String sku,
        @ToolParam(description = "Mã kho") String warehouseCode
    ) {
        return service.getStock(
            sku, warehouseCode,
            callerProvider.requireAuthenticated()
        );
    }
}
~~~

Trong kiểu triển khai Spring AI dựa trên annotation, **@Tool** và **@ToolParam** cung cấp mô tả/đầu vào cho callback. Một cách đăng ký thường gặp:

~~~java
@Configuration
public class ToolRegistration {
    @Bean
    ToolCallbackProvider inventoryToolCallbacks(InventoryTools tools) {
        return MethodToolCallbackProvider.builder()
            .toolObjects(tools)
            .build();
    }
}
~~~

**Quan trọng:** callback trên xử lý method **trả DTO đồng bộ**. Có thể dùng provider này với MCP Server starter phù hợp khi nó hỗ trợ xuất bản Spring AI ToolCallback. Cách chuyển DTO thành **CallToolResult**, có phát structuredContent hay outputSchema không và tên package/import chính xác phụ thuộc phiên bản Spring AI/MCP Java SDK. Không nên cho rằng record trả về luôn được publish dưới structuredContent chỉ nhờ khai báo @Tool.

### 5.1. Đường lỗi đồng bộ

Khi SKU không tồn tại, **StockNotFoundException** là kết quả nghiệp vụ khác với **available = 0**:

- **0** nghĩa SKU có thật nhưng tồn kho khả dụng bằng không.
- **Không tìm thấy** nghĩa không có SKU trong phạm vi được phép tra cứu.
- **Không có quyền** nghĩa người gọi không được xem thông tin.

Tại ranh giới MCP, adapter phải quyết định cách ánh xạ exception thành **tool result báo lỗi** hoặc lỗi thích hợp theo SDK. Không để exception tùy ý lộ stack trace, SQL hoặc token qua content. Một kết quả lỗi tool minh họa:

~~~json
{
  "jsonrpc": "2.0",
  "id": 11,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Không thể tra cứu SKU trong phạm vi được phép"
      }
    ],
    "isError": true
  }
}
~~~

**isError: true** có nghĩa lời gọi tool được thực thi nhưng thất bại theo hợp đồng tool. Lỗi JSON-RPC và lỗi transport có thể được biểu diễn khác; không ép mọi lỗi vào một DTO thành công.

## 6. Kiểu server SYNC và ASYNC trong Spring AI/MCP SDK

Nhiều phiên bản tích hợp Spring AI MCP Server phân biệt **SYNC** và **ASYNC** trong cấu hình hoặc loại server được khởi tạo. Ở mức MCP Java SDK, có hướng API tương ứng với **McpSyncServer** và **McpAsyncServer**; tùy phiên bản, builder, danh sách feature và handler đăng ký có kiểu chữ ký khác nhau.

| Khía cạnh | SYNC | ASYNC |
|---|---|---|
| **Kiểu điều phối** | Handler hoàn tất trước khi lời gọi đồng bộ trả về. | Handler có thể trả publisher/future được server theo dõi để hoàn tất. |
| **Phù hợp** | Xử lý ngắn, đồng bộ, nghiệp vụ blocking được quản lý đúng. | I/O không blocking, workflow kết hợp nhiều request hoặc tải đồng thời cao. |
| **Tool Java điển hình** | Giá trị DTO/String hoặc callback đồng bộ. | Handler trả Mono<CallToolResult> hoặc abstraction async của SDK tương ứng. |
| **Rủi ro chính** | Chặn thread, gây timeout và cạn worker pool. | Không subscribe đúng, lỗi không được map, quá tải, cancellation, context thất lạc. |
| **Điều không tự thay đổi** | MCP tools/call, xác thực, quyền, schema, transport. | MCP tools/call, xác thực, quyền, schema, transport. |

**Không đồng nhất ASYNC server với method @Tool trả Mono.** Đây là hai lớp khác nhau. Một số phiên bản provider chỉ gọi method bằng reflection và chuyển ngay return value thành chuỗi; nếu method trả Mono/CompletableFuture mà adapter không unwrap đúng, client có thể nhận chuỗi biểu diễn publisher/future hoặc lỗi serialization. Việc chọn **type: ASYNC** cũng không tự thêm logic unwrap mọi return type của tool.

### 6.1. Cấu hình tham khảo

Một số Spring AI MCP Server starter hỗ trợ thiết lập kiểu server tương tự:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: inventory-mcp
        version: 1.0.0
        type: SYNC
~~~

Trong biến thể khác, triển khai có thể dùng:

~~~yaml
spring:
  ai:
    mcp:
      server:
        name: inventory-mcp
        version: 1.0.0
        type: ASYNC
~~~

Đây là **ví dụ định hướng cấu hình**, không phải bảo đảm rằng chỉ thay giá trị type thì toàn bộ ứng dụng đã chuyển sang xử lý không blocking. Cần xác định **starter WebMVC/WebFlux hoặc STDIO**, **phiên bản Spring AI**, **MCP Java SDK**, mô hình callback/handler và giới hạn transport tương thích. Các property và giá trị mặc định có thể thay đổi theo phiên bản. Trên các hệ thống cũ, có thể cần đăng ký server bằng API thay vì cấu hình starter.

### 6.2. Không lựa chọn theo tiêu chí “async luôn tốt hơn”

Nếu backend dùng JDBC blocking, chuyển outer handler thành Mono mà vẫn gọi JDBC trên event-loop có thể làm tình hình xấu hơn. Nếu nghiệp vụ chỉ trả một DTO từ bộ nhớ và có độ trễ nhỏ, SYNC đơn giản, dễ theo dõi và phù hợp. Nếu có hàng nghìn I/O bất đồng bộ chờ HTTP, ASYNC có thể giảm thời gian các worker bị chiếm, nhưng cần timeout, giới hạn đồng thời và kiểm soát tài nguyên thích hợp.

## 7. CompletionStage và CompletableFuture: kết quả đến sau

**CompletionStage<T>** mô tả một phép tính sẽ hoàn tất trong tương lai. **CompletableFuture<T>** là một implementation phổ biến, có thể được trả bởi HTTP client bất đồng bộ hoặc một tác vụ chạy trên executor.

Ví dụ service:

~~~java
public CompletionStage<RestockEstimate> estimateRestockAsync(
    String sku, String warehouseCode, AuthenticatedCaller caller
) {
    accessPolicy.requireRead(caller, warehouseCode);

    return asyncForecastGateway
        .getEstimate(sku, warehouseCode)
        .thenApply(dto -> new RestockEstimate(
            sku, warehouseCode, dto.estimatedDays(), dto.confidence()
        ));
}
~~~

Không nên đăng ký thẳng method trả **CompletionStage<RestockEstimate>** như một Spring AI @Tool nếu chưa biết provider có **await/unwrap** đúng. Cần dùng adapter phù hợp với kiểu server:

~~~text
Business service:
    CompletionStage<RestockEstimate>

Async MCP handler adapter:
    CompletionStage<RestockEstimate>
        → đợi hoàn tất theo phương thức bất đồng bộ
        → validate dữ liệu và quyền
        → dựng CallToolResult
        → hoàn tất kết quả của tools/call

Client:
    nhận 1 CallToolResult hoặc lỗi cho request
~~~

Nếu MCP SDK chọn **Reactor Mono** làm kiểu trả về handler, có thể chuyển future thành Mono:

~~~java
// Đoạn mô tả phép chuyển kiểu trong Reactor.
Mono<RestockEstimate> mono =
    Mono.fromCompletionStage(() ->
        service.estimateRestockAsync(sku, warehouseCode, caller)
    );
~~~

Điều này chỉ tạo publisher được dùng **bên trong adapter**. Để hoàn thành công việc, adapter phải trả publisher đó cho API handler của SDK và ánh xạ **RestockEstimate → CallToolResult**. Việc bọc một Future bằng Mono không tự đăng ký MCP tool.

### 7.1. Chọn nguồn thực thi hợp lý

Đừng tạo vô số **CompletableFuture.supplyAsync** với common pool cho mỗi request chậm, rồi bỏ qua giới hạn tài nguyên. Cần một executor/HTTP client phù hợp, giới hạn số tác vụ, timeout và chính sách từ chối khi quá tải. Với hệ thống phụ thuộc network, dùng API client bất đồng bộ thật có thể tiết kiệm thread hơn so với chỉ đẩy thao tác blocking sang một thread pool khác.

## 8. Reactor Mono: biểu diễn một kết quả bất đồng bộ

Trong kiến trúc reactive, **Mono<T>** phát tối đa một giá trị thành công, hoặc kết thúc rỗng, hoặc phát tín hiệu lỗi. Vì vậy nó thường phù hợp với một lời gọi nghiệp vụ có **một kết quả cuối**.

Ví dụ service dùng repository/HTTP client reactive:

~~~java
public Mono<RestockEstimate> estimateRestockReactive(
    String sku, String warehouseCode, AuthenticatedCaller caller
) {
    return accessPolicy.requireReadReactive(caller, warehouseCode)
        .then(forecastWebClient.getEstimate(sku, warehouseCode))
        .map(dto -> new RestockEstimate(
            sku, warehouseCode, dto.estimatedDays(), dto.confidence()
        ))
        .switchIfEmpty(Mono.error(
            new ForecastUnavailableException("Không có dữ liệu dự báo")
        ));
}
~~~

Ví dụ trên là lớp service minh họa; **requireReadReactive**, **getEstimate** và exception là API do dự án tự hiện thực. Giá trị được bọc bởi Mono sẽ chỉ được tính khi có subscription phù hợp với pipeline.

### 8.1. Tạo CallToolResult từ Mono

MCP Server cần chuyển giá trị miền nghiệp vụ thành cấu trúc kết quả MCP. Các tên **resultMapper**, **exceptionMapper**, **schemaValidator** dưới đây là abstraction minh họa:

~~~java
// Pseudocode cho handler bất đồng bộ của MCP Server.
// Tên kiểu/cách đăng ký API server cần lấy từ đúng MCP Java SDK.
Mono<CallToolResult> executeEstimate(
    EstimateArgs args, AuthenticatedCaller caller
) {
    return estimateService
        .estimateRestockReactive(
            args.sku(), args.warehouseCode(), caller
        )
        .timeout(Duration.ofSeconds(4))
        .map(dto -> {
            schemaValidator.requireValid(dto);
            return resultMapper.toSuccessfulCallToolResult(dto);
        })
        .onErrorResume(error ->
            Mono.just(exceptionMapper.toSafeToolError(error))
        );
}
~~~

Kết quả chính xác phụ thuộc contract của phiên bản SDK: handler async thường cần trả một abstraction như **Mono<CallToolResult>** để SDK giữ kết nối request và đưa kết quả lên JSON-RPC. **Không gọi subscribe() thủ công trong handler rồi trả về trước khi có kết quả**: làm vậy SDK có thể coi lời gọi đã hoàn tất, còn công việc chạy rời rạc và không có response chính xác.

### 8.2. Mono.empty() không phải một kết quả thành công mặc định

Nếu service trả **Mono.empty()**, handler cần quyết định ý nghĩa nghiệp vụ:

- Nếu không có dữ liệu, chuyển thành **tool error** hoặc kết quả miền nghiệp vụ như **found: false**, theo contract.
- Nếu thao tác có tác dụng phụ và thành công mà không có payload, trả một **CallToolResult** xác nhận hành động và mã tham chiếu.
- Không để pipeline hoàn tất rỗng khi SDK đang chờ **CallToolResult**, trừ khi API của SDK định nghĩa rõ cách xử lý trường hợp đó.

Một mẫu chuyển đổi:

~~~java
return estimateService.estimateRestockReactive(sku, warehouseCode, caller)
    .map(resultMapper::toSuccessfulCallToolResult)
    .switchIfEmpty(Mono.just(
        resultMapper.toSafeNotFoundToolResult()
    ));
~~~

Nếu không phân biệt **rỗng**, **null**, **không tìm thấy** và **lỗi**, ChatClient có thể suy ra nhầm rằng dự báo bằng 0 ngày.

### 8.3. Không chặn event-loop để lấy kết quả

Tránh:

~~~java
// Sai trong reactive request handler nếu chạy trên event-loop.
RestockEstimate estimate =
    estimateService.estimateRestockReactive(sku, warehouseCode, caller)
        .block();
return resultMapper.toSuccessfulCallToolResult(estimate);
~~~

**block()** chiếm thread cho tới khi publisher hoàn tất; trong một event-loop không được phép blocking, điều này có thể gây lỗi hoặc làm suy giảm nghiêm trọng khả năng phục vụ đồng thời. Cách làm đúng là **trả pipeline** cho adapter async có khả năng xử lý nó.

Nếu bắt buộc gọi một API blocking trong pipeline reactive, cần đưa nó lên scheduler/pool phù hợp và giới hạn tải:

~~~java
// Chỉ là chiến lược chuyển tiếp cho API blocking.
Mono<StockResult> stockMono =
    Mono.fromCallable(() -> blockingInventoryService.getStock(
        sku, warehouseCode, caller
    )).subscribeOn(Schedulers.boundedElastic());
~~~

Điều này **không biến backend blocking thành non-blocking**; nó chỉ chuyển thao tác sang nhóm thread quản lý cho tác vụ blocking. Cần cân nhắc điều chỉnh pool, hạn mức đồng thời và cuối cùng thay bằng driver/client async nếu lợi ích thực tế đủ lớn.

## 9. Reactor Flux: nhiều giá trị nghiệp vụ không đồng nghĩa nhiều tool results

**Flux<T>** phát nhiều phần tử. Ví dụ tìm tất cả SKU sắp hết hàng:

~~~java
Flux<LowStockItem> findLowStock(String warehouseCode) {
    return repository.findLowStockReactive(warehouseCode);
}
~~~

Nếu đăng ký phương thức này thành MCP tool rồi mong mỗi **onNext** trở thành một **tools/call response** độc lập, bạn đã trộn lẫn giao thức với kiểu reactive.

Một lời gọi tools/call có **request ID** và thường cần **một kết quả kết thúc**. Có một số phương án có chủ đích:

1. **Gom có giới hạn** số phần tử, sau đó tạo **một CallToolResult** chứa danh sách.
2. **Phân trang bằng cursor**, trả một trang trên mỗi lời gọi và cho host tiếp tục yêu cầu trang kế.
3. **Thiết kế cơ chế progress/notification riêng** nếu giao thức/SDK hỗ trợ và ứng dụng cần báo tiến độ, nhưng không coi mỗi notification là tool result.
4. **Dùng tài nguyên hoặc một API streaming khác** khi sản phẩm thật sự cần cung cấp hàng triệu bản ghi theo luồng dài.

Ví dụ gom tối đa 100 sản phẩm:

~~~java
Mono<LowStockPage> page =
    repository.findLowStockReactive(warehouseCode)
        .take(101)
        .collectList()
        .map(items -> {
            boolean hasMore = items.size() > 100;
            List<LowStockItem> firstPage =
                items.subList(0, Math.min(100, items.size()));
            return new LowStockPage(firstPage, hasMore);
        });
~~~

Đây là ví dụ giới hạn kích thước đơn giản; hệ thống có dữ liệu lớn nên ưu tiên phân trang tại repository thay vì lấy nhiều record rồi cắt ở ứng dụng. Sau đó adapter vẫn phải chuyển **LowStockPage** thành **một CallToolResult**.

### 9.1. Flux có backpressure, nhưng cần giới hạn payload thực

Backpressure của reactive streams giúp điều phối tốc độ giữa producer và consumer hỗ trợ cơ chế này. Tuy nhiên, **collectList()** cuối cùng vẫn giữ dữ liệu trong bộ nhớ cho tới khi gom xong. Một Flux hàng triệu phần tử có thể gây hết bộ nhớ nếu không giới hạn hoặc phân trang.

Với MCP tool, nên đặt **maxItems**, **maxBytes**, **deadline**, **pagination cursor** và giới hạn số lần tool call của host. Tránh đưa hàng megabyte dữ liệu thô vào ngữ cảnh ChatClient.

## 10. Đăng ký handler phù hợp với loại MCP Server

Có hai hướng triển khai cần phân biệt.

### 10.1. Hướng A — Spring AI @Tool với callback đồng bộ

Dùng khi tool method trả giá trị ngay và starter/SDK hỗ trợ biến Spring AI **ToolCallbackProvider** thành MCP tool:

~~~text
@Tool Java method → MethodToolCallbackProvider
                  → MCP Server tool registration
                  → tools/list
                  → tools/call
                  → DTO hoặc text result
~~~

Kiểu trả về thường là DTO/String/Map hợp lệ. **Đăng ký một bean không phải bằng chứng tool đã được công bố:** phải kiểm tra **initialize capabilities**, **tools/list** và **tools/call** thực tế.

### 10.2. Hướng B — MCP handler ASYNC bằng API SDK

Dùng khi server cần xử lý **Mono/CompletionStage** thật sự theo cơ chế async của MCP Java SDK:

~~~text
MCP Async Tool Specification (API tương ứng với version)
      ↓
Handler: arguments → Mono<CallToolResult>
      ↓
Async MCP Server
      ↓
tools/call → một result hoặc error đúng JSON-RPC
~~~

Mã giả:

~~~java
// PSEUDOCODE: registerAsyncTool, AsyncToolSpec và các kiểu View
// chỉ biểu diễn ý tưởng, không phải API bảo đảm compile.
AsyncToolSpec spec = new AsyncToolSpec(
    toolName,
    inputJsonSchema,
    (exchange, arguments) ->
        estimateService
            .estimateRestockReactive(
                arguments.sku(),
                arguments.warehouseCode(),
                trustedCallerFromExchange(exchange)
            )
            .map(resultMapper::toSuccessfulCallToolResult)
            .onErrorResume(error ->
                Mono.just(exceptionMapper.toSafeToolError(error))
            )
);

asyncMcpServer.registerAsyncTool(spec);
~~~

Tên class, method đăng ký, cách lấy **exchange** và cách xây **CallToolResult** phải lấy từ **MCP Java SDK tương ứng với phiên bản Spring AI trong dự án**. Một số SDK có API kiểu **McpServerFeatures.AsyncToolSpecification** hoặc abstraction tương đương; không tự suy ra API chỉ từ đoạn mã trên.

**Quy tắc lựa chọn:** nếu framework có adapter đã hỗ trợ kiểu async, sử dụng adapter đó; nếu không, cần hiện thực handler SDK đúng chữ ký hoặc giữ callback đồng bộ với giới hạn thread/timeout được kiểm soát. Không đăng ký Mono/CompletableFuture như DTO thông thường rồi hy vọng serializer tự nhận giá trị cuối.

### 10.3. Kiểm tra đúng khả năng trước khi thay đổi code

| Câu hỏi | Cách xác minh |
|---|---|
| MCP Server chạy **SYNC** hay **ASYNC**? | Đọc cấu hình starter và loại server thực sự được khởi tạo. |
| Method @Tool trả Mono có được unwrap không? | Gọi tool với kết quả xác định và xem JSON-RPC response thực tế. |
| Provider có tạo inputSchema đúng không? | Gọi **tools/list** sau initialize. |
| SDK hỗ trợ async handler kiểu nào? | Kiểm tra API và tài liệu đúng phiên bản dependency của dự án. |
| Tool trả DTO có structuredContent/outputSchema không? | Kiểm tra **tools/list** và **tools/call** trên wire; không đoán từ kiểu record. |
| Lỗi service được chuyển sang gì? | Chạy negative test, xem **isError**, JSON-RPC error, HTTP status/STDIO exception. |
| Context bảo mật có đi tới async callback không? | Tạo test qua danh tính và scheduler/transport thực tế. |

## 11. Không trả về object đại diện cho quá trình đang chạy

Một lỗi triển khai có thể có dạng:

~~~java
@Tool(name = "estimate_restock")
public CompletableFuture<RestockEstimate> estimate(String sku) {
    return forecastClient.estimateAsync(sku);
}
~~~

Nếu phiên bản callback provider đang dùng **không** hỗ trợ unwrap Future, tool có thể xuất bản cấu trúc không có ý nghĩa như object CompletableFuture, trạng thái chưa hoàn tất hoặc gây exception khi serialize. Điều này **không** phải là kết quả dự báo.

Với **Mono**, lỗi tương tự có thể xuất hiện khi serialize tên class/publisher thay vì giá trị **RestockEstimate**. Cần kiểm tra trong response đúng nội dung nghiệp vụ:

~~~json
{
  "sku": "SKU-18",
  "warehouseCode": "HCM",
  "estimatedDays": 5,
  "confidence": "MEDIUM"
}
~~~

Không chấp nhận chuỗi kiểu **MonoFlatMap**, **CompletableFuture[Not completed]** hoặc tên class Java như một kết quả tool hợp lệ. Nếu muốn một tool chỉ khởi tạo job dài, hãy trả một DTO **jobId/status** rõ nghĩa và có tool truy vấn trạng thái, thay vì để client giữ một Java Future qua ranh giới MCP.

## 12. Timeout, cancellation và giới hạn đồng thời

Async không loại bỏ yêu cầu giới hạn thời gian. Một tác vụ chờ mãi sẽ giữ resource, ngữ cảnh request hoặc subscriber, dù không chiếm một thread blocking.

### 12.1. Ba lớp deadline

~~~mermaid
flowchart TD
    A["ChatClient / Host: ngân sách tool-call"] --> B["MCP Client: request timeout"]
    B --> C["MCP Server: handler deadline"]
    C --> D["Business Service: backend deadline"]
    D --> E["API / CSDL bên ngoài"]
~~~

Mỗi lớp cần biết **mức thời gian tối đa** theo chính sách. Timeout ở phía host trước khi server hoàn tất không có nghĩa backend đã hủy công việc. Trong Spring AI/MCP Server, cần xác định cách timeout được truyền/ánh xạ và liệu API downstream có hỗ trợ cancellation hay không.

Ví dụ:

~~~java
Mono<CallToolResult> result =
    estimateService.estimateRestockReactive(sku, warehouseCode, caller)
        .timeout(Duration.ofSeconds(4))
        .map(resultMapper::toSuccessfulCallToolResult)
        .onErrorResume(TimeoutException.class, error ->
            Mono.just(resultMapper.toSafeTimeoutToolError())
        );
~~~

Đoạn trên minh họa deadline tại handler; exception thực tế và cách map phụ thuộc pipeline. Đừng xóa dấu vết timeout trong monitoring hoặc thay bằng một giá trị nghiệp vụ giả như **estimatedDays = 0**.

### 12.2. Cancellation không phải rollback

Nếu client hủy một request hoặc ngắt kết nối:

- Publisher reactive có thể nhận cancellation, nhưng không phải backend nào cũng dừng công việc đã bắt đầu.
- Một **CompletableFuture.cancel** không bảo đảm giao dịch trong CSDL đã rollback.
- Một request HTTP khác có thể đã được phát tới dịch vụ ngoài trước khi host ngừng chờ.
- Tool ghi dữ liệu cần **idempotency key**, transaction và kiểm toán; không phụ thuộc cancellation để đảm bảo “chưa làm gì”.

Ví dụ **reserve_stock** gửi request thành công tới service nhưng HTTP response bị mất. Client retry có thể làm trừ kho hai lần nếu service thiếu cơ chế chống trùng. Hãy đặt idempotency ở tầng nghiệp vụ, không dựa vào JSON-RPC **id** vốn chủ yếu dùng ghép request/response.

### 12.3. Giới hạn đồng thời và backpressure

Với tool chậm, ứng dụng nên có:

- **Semaphore/concurrency limit** cho số lời gọi đang chạy.
- **Timeout** và queue size hữu hạn.
- **Rate limit** theo người dùng, tenant hoặc nguồn dữ liệu.
- **Circuit breaker** khi backend mất khả dụng.
- **Giới hạn payload** của arguments, dữ liệu trả về và số tool calls mỗi lượt ChatClient.
- **Metrics** cho tác vụ bắt đầu, thành công, timeout, hủy và lỗi.

Một ASYNC Server có thể tiếp nhận nhiều request, nhưng nếu không giới hạn, nó vẫn có thể làm quá tải database hoặc gọi hàng nghìn API cùng lúc.

## 13. Lỗi: kết quả nghiệp vụ và lỗi kỹ thuật cần tách biệt

| Tình huống | Phân loại | Cách xử lý thích hợp |
|---|---|---|
| SKU không tồn tại | Lỗi nghiệp vụ | Trả tool error hoặc DTO trạng thái được định nghĩa rõ, không gán tồn kho bằng 0. |
| Người gọi không có quyền | Authorization | Từ chối và che thông tin về dữ liệu không được phép. |
| Mono.empty() do không tìm thấy | Kết quả rỗng cần diễn giải | Chuyển sang not-found/empty result hợp đồng, không kết thúc rỗng mơ hồ. |
| Mono.error / Future hoàn tất exceptional | Lỗi handler/service | Map vào tool error an toàn, giữ trace nội bộ. |
| DTO serialize sai hoặc không khớp outputSchema | Vi phạm hợp đồng | Không phát thành công giả; log và cảnh báo theo chính sách. |
| MCP Client/transport timeout | Lỗi truyền thông hoặc xử lý chậm | Phân biệt request có thể đã chạy, retry giới hạn nếu an toàn. |
| SDK không hỗ trợ kiểu async | Lỗi tích hợp | Chọn adapter tương ứng hoặc thay mô hình handler. |
| Flux quá lớn khi collect | Quá tải resource | Phân trang/giới hạn số phần tử, kích thước và deadline. |
| Mất principal khi chuyển scheduler | Lỗi ngữ cảnh bảo mật | Truyền danh tính đã xác minh đúng cách, không tin arguments từ LLM. |
| Tool kết thúc thành công nhưng không có payload | Hợp đồng chưa rõ | Trả xác nhận thành công, ID hoặc trạng thái được định nghĩa. |

### 13.1. Ba lớp lỗi của MCP

**Tool error:** một **CallToolResult** hợp lệ có **isError: true** và thông báo được kiểm soát, khi tool gặp lỗi nghiệp vụ hoặc lỗi thực thi được ánh xạ theo chính sách.

**JSON-RPC error:** phản ánh vấn đề ở mức phương thức, thông điệp hoặc điều kiện xử lý giao thức. Không nên trộn cùng một cấu trúc với tool error nghiệp vụ.

**Transport error:** kết nối STDIO bị EOF, HTTP 401/403/404/5xx, timeout hoặc network failure. Một số lỗi có thể xuất hiện trước khi handler được gọi.

Ở host, ChatClient không nên tự tạo câu trả lời “Dự báo là 5 ngày” khi MCP Client chưa nhận được kết quả được xác nhận. Câu trả lời an toàn có thể là: “Hiện chưa lấy được dự báo nhập hàng; vui lòng thử lại sau.”

### 13.2. Cẩn thận với onErrorResume

Một đường xử lý:

~~~java
.onErrorResume(error ->
    Mono.just(resultMapper.toSafeToolError(error))
)
~~~

có thể hữu ích để chuyển exception nghiệp vụ thành tool error. Tuy nhiên, **không nên tự động nuốt mọi lỗi hệ thống**, biến lỗi xác thực, bug serialization hoặc lỗi protocol thành một thông báo chung mà không ghi lại loại lỗi và trace ID. Cần phân loại bằng exception type/handler ở ranh giới phù hợp.

## 14. Bảo mật qua ranh giới async

Ở SYNC, có những ứng dụng lấy principal từ request-scoped context hoặc **SecurityContextHolder** theo thread. Khi chuyển qua scheduler, future hoặc reactive pipeline, **thread có thể thay đổi**. Nếu logic bảo mật phụ thuộc thread-local không được truyền đúng, quyền có thể bị mất, lấy sai hoặc bị thay bằng tài khoản mặc định quá rộng.

Một thiết kế rõ ràng:

~~~text
HTTP/MCP boundary:
    xác thực request
    → tạo AuthenticatedCaller đáng tin
    → gắn caller vào context/arguments nội bộ của handler
    → async service kiểm tra quyền với caller này
    → chỉ trả DTO thuộc phạm vi quyền
~~~

Ở reactive stack, dùng cơ chế **Reactor Context / reactive security context** phù hợp thay vì dựa vào thread-local thông thường. Với CompletionStage, truyền principal đã xác minh qua tham số của service hoặc một cơ chế context propagation được kiểm tra. Tránh giữ principal người dùng trong mutable singleton field.

Quan trọng hơn, **không lấy userId/tenantId/role từ JSON arguments do mô hình tự sinh** rồi coi là bằng chứng quyền. Tool có thể nhận warehouseCode để xác định đối tượng nghiệp vụ; service vẫn phải so quyền người gọi với mã kho đó.

Kết quả tool, kể cả khi đúng schema, có thể chứa chuỗi do người dùng khác nhập. Nó vẫn là **dữ liệu không đáng tin ở cấp chỉ dẫn**; không nâng thành system prompt hoặc cho phép nó tự chọn tool có quyền cao.

## 15. Kiểm thử thực tế cho hai loại return type

Chọn các kiểm thử có đầu vào và kết quả xác định để tách lỗi server khỏi hành vi mô hình chọn tool.

### 15.1. Ma trận kiểm thử

| ID | Thiết lập | Kỳ vọng |
|---|---|---|
| **R01** | @Tool đồng bộ trả StockResult. | tools/list có get_stock, tools/call trả dữ liệu đúng; không lộ object Java nội bộ. |
| **R02** | Service đồng bộ ném StockNotFoundException. | Tool error an toàn; không trả available = 0. |
| **R03** | Handler async trả Mono với RestockEstimate. | Client nhận **một** CallToolResult sau khi pipeline hoàn tất. |
| **R04** | Future hoàn tất thành công. | Adapter unwrap giá trị cuối; không serialize Future object. |
| **R05** | Future hoàn tất exceptional. | Exception được ánh xạ và có trace nội bộ; không treo request. |
| **R06** | Mono.empty(). | Adapter trả kết quả rỗng/không tìm thấy theo hợp đồng đã xác định. |
| **R07** | Mono.error(TimeoutException). | Lỗi timeout được phân loại; host không suy đoán kết quả. |
| **R08** | Reactor pipeline gọi JDBC blocking trên event-loop. | Kiểm thử tải/cấu hình phát hiện blocking; chuyển sang pool phù hợp hoặc driver reactive. |
| **R09** | Flux có 101 phần tử, max page 100. | Kết quả giới hạn 100 và có hasMore/cursor theo hợp đồng. |
| **R10** | Công cụ ghi dữ liệu bị timeout rồi retry. | Idempotency đảm bảo không thực hiện hai giao dịch. |
| **R11** | User A gọi kho chỉ user B được xem. | Bị chặn ở server/service cả SYNC và ASYNC. |
| **R12** | Request context chuyển qua scheduler. | Danh tính người gọi vẫn đúng, không rò context giữa các request. |
| **R13** | Client ngắt kết nối khi tool chạy. | Server xử lý cancellation/timeout có kiểm soát; không tự giả định rollback. |
| **R14** | Provider không hỗ trợ Mono/CompletableFuture. | Contract test phát hiện kết quả không phải DTO; thay adapter hoặc loại server. |
| **R15** | DTO có thêm trường nhạy cảm. | Dữ liệu bị chặn/lọc trước khi ra CallToolResult. |
| **R16** | ASYNC server chạy qua STDIO hoặc Streamable HTTP theo khả năng SDK. | Initialize/tools/list/tools/call hoạt động trên transport được cấu hình, không phụ thuộc giả định tên transport. |

### 15.2. Unit test ở lớp nghiệp vụ

Kiểm tra **InventoryService** với SKU có tồn kho, hết hàng, không tồn tại và dữ liệu không hợp lệ. Với ForecastGateway, giả lập **hoàn tất bình thường**, **completion rỗng**, **exception** và **timeout**. Ở pipeline reactive, dùng công cụ kiểm thử reactive phù hợp như StepVerifier nếu dự án đã sử dụng Reactor Test; ở CompletionStage, kiểm tra completion/exception trực tiếp và tránh sleep dài.

Unit test giúp xác nhận đúng logic, nhưng không kiểm tra được cách MCP SDK serialize và công bố tool.

### 15.3. Integration test qua MCP Client

Khởi chạy server ở mode đã chọn; dùng MCP Client tương thích để:

1. Thực hiện **initialize**, xác nhận phiên bản giao thức và capability **tools**.
2. Gọi **tools/list**, kiểm tra tool name/schema.
3. Gọi **tools/call** cho get_stock và estimate_restock.
4. Xác minh nội dung CallToolResult thực tế, kể cả **content**, **structuredContent** nếu server hỗ trợ, và **isError**.
5. Gửi input sai hoặc backend lỗi, kiểm tra exception mapping và timeout.
6. Ngắt kết nối rồi tái khởi tạo; không tái dùng callback/session cũ nếu không hợp lệ.

Bài kiểm thử quan trọng nhất cho async là **một giá trị cuối được trả về chính xác**, thay vì object future/publisher hoặc một response kết thúc sớm.

### 15.4. End-to-end với ChatClient

Dùng một model giả có tool call xác định để kiểm tra đường:

~~~text
ChatClient → MCP ToolCallback → MCP Client
           → MCP Server → Inventory/Forecast service
           → CallToolResult → ChatClient → model response
~~~

Sau đó có thể kiểm tra với mô hình thật. Vì model có thể quyết định gọi hay không gọi tool tùy prompt, **không nên lấy hành vi model làm bằng chứng duy nhất về sự tương thích return type của MCP Server**.

### 15.5. Dấu hiệu cần quan sát trong log/metric

Các thông tin nên có: correlation ID, tên tool, kiểu handler, thời gian bắt đầu/kết thúc, latency backend, số request đang chạy, timeout, cancellation, lỗi mapping, trạng thái isError và kích thước kết quả. Che token, nội dung riêng tư và giá trị tool nhạy cảm trước khi ghi log. Với STDIO, log chẩn đoán phải nằm trên **stderr**, không trộn vào **stdout** giao thức.

## 16. Bài thực hành: xây hai biến thể get_stock và estimate_restock

Xây dựng một MCP Server với tool **get_stock** đồng bộ và **estimate_restock** bất đồng bộ. Dùng cùng DTO, contract và quy tắc quyền cho các biến thể tương ứng; chọn cấu hình server/starter phù hợp với phiên bản Spring AI thực tế.

### 16.1. Công việc cần thực hiện

1. Viết **get_stock** trả StockResult trực tiếp và xử lý trường hợp SKU không có bằng một lỗi có phân loại.
2. Viết **estimate_restock** ở lớp service trả **CompletionStage<RestockEstimate>** hoặc **Mono<RestockEstimate>** bằng một async client thật hoặc fake gateway có completion xác định.
3. Quyết định **SYNC callback** hay **ASYNC MCP handler** sẽ gọi service. Nếu SDK không tự unwrap Future/Mono, viết adapter theo API được hỗ trợ.
4. Thiết lập timeout, giới hạn đồng thời và mapping lỗi nghiệp vụ.
5. Trả dữ liệu dự báo như một **CallToolResult** hoàn chỉnh, có kết quả 5 ngày chỉ khi backend xác nhận.
6. Gọi trực tiếp qua MCP Client để kiểm chứng dữ liệu thực, bao gồm lỗi timeout và thiếu quyền.
7. Kiểm tra lần lượt với STDIO hoặc Streamable HTTP trong môi trường hỗ trợ, không đổi ngữ nghĩa tool khi đổi transport.
8. Gắn tool callbacks vào ChatClient và kiểm tra người dùng không bị nhận kết quả tự suy đoán khi forecast lỗi.

### 16.2. Bảng quyết định

~~~text
Tình huống                                        | Thiết kế hợp lý
--------------------------------------------------+-------------------------------------
Service trả DTO ngay, I/O ngắn                     | Tool SYNC trả DTO rõ ràng
Service đã có CompletionStage                      | Async handler/adaptor await completion
Reactive HTTP client trả Mono                      | Async handler trả pipeline phù hợp SDK
Service trả Flux rất nhiều phần tử                 | Phân trang/gom có giới hạn trước CallToolResult
Tool chỉ ghi dữ liệu, không trả payload            | DTO xác nhận/action ID và trạng thái rõ ràng
Mono hoàn tất rỗng                                 | Chuyển thành not-found/empty contract tường minh
SDK không unwrap Mono từ @Tool                     | Adapter async của SDK hoặc thay kiểu method
Backend chậm/không phản hồi                         | Timeout và tool error có phân loại
Thao tác ghi bị retry sau ngắt kết nối             | Idempotency/transaction ở service
~~~

### 16.3. Câu hỏi tự kiểm tra

**Câu 1.** Server cấu hình ASYNC, nhưng method @Tool trả CompletableFuture. Có chắc client nhận kết quả bên trong Future không?

**Gợi ý:** không. Phải xem adapter/provider có hỗ trợ unwrap hay không; kiểm tra tools/call trên wire. Server mode và return type của Java method là hai lớp.

**Câu 2.** Trả Flux<StockResult> từ tool có làm MCP Client nhận mỗi SKU thành một response độc lập không?

**Gợi ý:** không tự động. Cần gom có giới hạn, phân trang hoặc dùng cơ chế notification/streaming đã được SDK và giao thức hỗ trợ.

**Câu 3.** Tại sao Mono.empty() không nên mặc định có nghĩa tồn kho bằng 0?

**Gợi ý:** Mono.empty() chỉ nói publisher không phát giá trị; nguyên nhân nghiệp vụ có thể là không tìm thấy, bị lọc hoặc không có dữ liệu. Phải chuyển sang kết quả/lỗi tường minh.

**Câu 4.** Dùng Mono.fromCallable để gọi JDBC có phải đã chuyển JDBC thành non-blocking?

**Gợi ý:** không. Nó chỉ cho phép bao bọc và điều phối thao tác blocking; phải đặt lên scheduler/pool phù hợp, giới hạn tải và xem xét driver reactive nếu cần.

**Câu 5.** Nếu client timeout khi gọi reserve_stock, có thể retry ngay vì server ASYNC không?

**Gợi ý:** không. Async không chứng minh công việc chưa hoàn tất. Kiểm tra trạng thái giao dịch hoặc dùng idempotency key để chống trùng.

## 17. Ghi nhớ khi hiện thực tool phía server

1. **Chọn kiểu trả về dựa trên bản chất backend** và mức độ đồng thời, không chỉ dựa vào tên transport.
2. **SYNC/ASYNC MCP Server khác với Java return type**. Hãy xác minh adapter được dùng có unwrap Future/Mono và chuyển đúng thành CallToolResult.
3. **Một tools/call thường có một kết quả logic**. Flux cần gom hoặc phân trang có giới hạn, không tự biến thành nhiều MCP responses.
4. **Không serialize Future/Mono như DTO nghiệp vụ** và không dùng block() tùy tiện trên reactive event-loop.
5. **Mono.empty, null, exception, timeout và cancellation có ý nghĩa khác nhau**; ánh xạ chúng thành kết quả/lỗi rõ ràng.
6. **Output DTO, content và structuredContent** cần phù hợp hợp đồng; không giả định outputSchema/structuredContent tự xuất hiện chỉ vì method trả record Java.
7. **Phân quyền phải được thực thi trong server/service**, với danh tính được truyền đúng qua ranh giới thread/reactive context; không tin role/userId do mô hình sinh.
8. **Async không bảo đảm exactly-once**. Thao tác ghi cần idempotency và transaction, bất kể transport.
9. **Kiểm tra qua MCP Client thật** giúp tách lỗi handler/serialization khỏi hành vi model khi tích hợp ChatClient.
10. **SDK và starter có thể thay đổi theo phiên bản**; dùng chữ ký handler/cấu hình thực tế và kiểm thử âm trước khi mở rộng sang production.

Khi xử lý đúng kiểu trả về và vòng đời thực thi, **SPRING_AI_MCP** có thể tích hợp dịch vụ nghiệp vụ chậm hoặc nhanh qua cùng hợp đồng MCP, giúp ChatClient truy cập tools, resources và prompts theo khả năng được công bố mà vẫn kiểm soát được lỗi, quyền và hiệu năng.
