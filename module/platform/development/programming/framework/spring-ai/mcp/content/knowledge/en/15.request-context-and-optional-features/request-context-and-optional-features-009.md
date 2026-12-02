# Đánh giá Tasks và extensions theo ma trận hỗ trợ thực tế của SDK

Trong chương **Request context và tính năng MCP tùy chọn**, bài này hướng dẫn cách **đánh giá khả năng hỗ trợ Tasks và các MCP extensions bằng chứng cứ kỹ thuật** trước khi đưa vào ứng dụng Spring AI. Module **SPRING_AI_MCP** giới thiệu cách Spring AI triển khai **Model Context Protocol** để host AI truy cập **tools, resources và prompts** qua hợp đồng thống nhất, tạo MCP Server/Client, dùng `ChatClient`, chọn transport, kiểm soát quyền và thử nghiệm lỗi. Khi ứng dụng tiến tới tác vụ chạy dài hoặc tính năng giao thức mở rộng, nguyên tắc này càng quan trọng: **có tên tính năng trong specification không đồng nghĩa toàn bộ chuỗi Spring AI → MCP Java SDK → transport → server → host đã triển khai được**.

Ví dụ xuyên suốt là một trợ lý vận hành muốn gọi công cụ tạo **báo cáo đối soát đơn hàng**. Công việc này có thể hoàn thành nhanh hoặc kéo dài vài phút. Nhóm phát triển cân nhắc sử dụng **MCP Tasks** để bắt đầu công việc, theo dõi trạng thái, lấy kết quả và hủy khi phù hợp. Nhưng trước khi triển khai, cần xác minh từng bên thực sự hỗ trợ các thao tác cần thiết; nếu không, phải chọn thiết kế thay thế an toàn thay vì giả định cứ bật `ASYNC` hoặc `WebFlux` là có Tasks.

> **Ranh giới phiên bản và mức độ chắc chắn:** Tasks và nhiều extensions là các khả năng **tùy chọn, có thể mang tính thử nghiệm hoặc thay đổi giữa các bản giao thức**. Một số thế hệ MCP có hệ thống handshake `initialize`, một số thế hệ khác có cơ chế discovery/metadata khác; một vài bản MCP Java SDK có thể hỗ trợ một phần tính năng trước khi Spring AI Boot starter hoặc `ChatClient` có adapter tương đương. Bài **không khẳng định phiên bản hiện tại của một artifact cụ thể đã hỗ trợ Tasks end-to-end khi chưa có manifest dependency và phép thử**. Các ví dụ tên thao tác như `tasks/get`, `tasks/result`, `tasks/cancel` là **mốc cần kiểm tra theo bản đặc tả/SDK đang khóa**, không phải lời bảo đảm có API tương ứng ở mọi phiên bản.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **MCP Task** khác với một lời gọi tool thông thường, Java `Future`, Reactor `Mono` và cấu hình MCP Client `ASYNC`.
2. Mô tả vòng đời logic **bắt đầu → theo dõi → nhận kết quả → hủy/hết hạn**, và những chỗ có thể thất bại.
3. Tách **tính năng cốt lõi** (tools/resources/prompts) khỏi **tính năng tùy chọn** (Tasks, progress, cancellation, sampling, elicitation, roots, completion và extensions).
4. Lập ma trận đánh giá theo **phiên bản giao thức, SDK client/server, Spring AI adapter, transport, capability, request context và kiểm thử thực tế**.
5. Xác định một tính năng là `SUPPORTED`, `PARTIAL`, `UNVERIFIED`, `NOT_SUPPORTED` hoặc `BLOCKED` dựa trên bằng chứng, không chỉ tài liệu quảng bá.
6. Thiết kế **feature gate** và fallback theo từng connection mà không tự chạy lại thao tác có tác dụng phụ.
7. Xây một adapter ứng dụng để sử dụng Tasks qua SDK khi được hỗ trợ, không ép `ToolCallback`/`ChatClient` phải cung cấp những tính năng chưa có.
8. Kiểm tra quyền sở hữu task, metadata request, giới hạn polling, token, TTL, idempotency và khả năng lộ dữ liệu.
9. Tạo test contract, test lỗi và test tương thích khi nâng cấp Spring AI/MCP Java SDK.
10. Đưa ra quyết định kiến trúc **bật, giới hạn thử nghiệm, làm adapter hoặc không sử dụng** dựa trên ma trận thực tế.

## 2. Tại sao cần ma trận hỗ trợ?

Một tính năng MCP phải đi qua nhiều lớp:

```mermaid
flowchart LR
    SPEC[Phiên bản MCP specification] --> SDKA[MCP Java SDK client API]
    SPEC --> SDKS[MCP Java SDK server API]
    SDKA --> ADAPT[Spring AI client integration]
    SDKS --> SERVER[Spring AI MCP Server integration]
    ADAPT --> HOST[Host / ChatClient]
    SERVER --> SRV[MCP Server]
    HOST <-->|transport + protocol| SRV
    HOST --> POL[Auth, context, observability, policy]
```

Chỉ cần một khâu thiếu là quy trình đầu cuối có thể không hoạt động.

Ví dụ:

- Đặc tả giao thức có cơ chế Tasks, **nhưng MCP Java SDK bản cài không có kiểu request/response tương ứng**.
- SDK có API Tasks, **nhưng Spring AI MCP Client starter không tự tạo Task-aware callback**.
- Client có phương thức hỏi trạng thái, **nhưng server không công bố hoặc không xử lý thao tác đó**.
- Hai phía hỗ trợ Tasks, **nhưng proxy/transport cắt kết nối, làm mất session hoặc trả response không tương thích**.
- Server chạy được, **nhưng host chưa quản lý task ID, quyền người dùng, timeout và trạng thái sau restart**.
- ChatModel gọi tool được, **nhưng `ChatClient` chỉ nhìn thấy tool result thông thường, không biết phải poll Task**.

Do đó câu hỏi đúng không phải là “Spring AI có Tasks không?” mà là:

> “Với **đúng bộ dependency, protocol version, transport, client, server và workflow** này, các thao tác Tasks nào chạy được, bằng API nào, đã có test và điều kiện bảo mật nào?”

## 3. Đặt đúng thuật ngữ trước khi đánh giá

| Thuật ngữ | Ý nghĩa | Không đồng nghĩa với |
|---|---|---|
| **MCP Tool** | Chức năng được công bố qua `tools/list` và gọi bằng `tools/call` | Một Task luôn chạy nền |
| **MCP Task** | Cách mô hình hóa thao tác có vòng đời riêng để theo dõi kết quả theo khả năng giao thức | Java thread, `CompletableFuture` hoặc `Mono` |
| **Progress notification** | Thông báo tiến độ của một request đang được xử lý theo giao thức hỗ trợ | Task đã có định danh và có thể lấy kết quả sau reconnect |
| **Cancellation** | Yêu cầu hủy hoặc thông báo hủy ở lớp giao thức/tác vụ | Bằng chứng backend đã rollback hoàn toàn |
| **Async MCP Client** | SDK cung cấp API gọi bất đồng bộ | Server có Tasks hoặc bền vững qua restart |
| **Streamable HTTP** | Transport MCP qua HTTP, có thể bao gồm streaming | Task storage, task status hoặc durable queue |
| **Reactive/WebFlux** | Mô hình I/O và xử lý non-blocking | Cơ chế Task của MCP |
| **Extension** | Khả năng mở rộng ngoài luồng cốt lõi, có thể vendor-specific hoặc experimental | Capability bắt buộc cho mọi server |
| **Request context** | Metadata, principal, trace, deadline trong phạm vi request | Thông tin luôn tự đi qua từng Task và connection |

Một `tools/call` có thể mất vài giây rồi trả kết quả bình thường. Một SDK async có thể cho caller một `Mono<CallToolResult>` để không chặn thread. **Đó vẫn chưa chứng minh server có Task ID, trạng thái độc lập và API truy xuất lại kết quả sau khi client mất kết nối.**

### 3.1. Ba thời gian sống

Cần tách ba loại vòng đời:

1. **RPC lifetime:** bắt đầu khi client gửi một phương thức MCP và kết thúc khi nhận kết quả/lỗi hoặc timeout.
2. **Connection/session lifetime:** transport `stdio`/HTTP và phiên giao thức được duy trì theo SDK.
3. **Task lifetime:** nếu extension Tasks thực sự được hỗ trợ, công việc có thể tiếp tục hoặc giữ trạng thái ngoài thời gian của một RPC; mức độ bền vững phụ thuộc contract/server.

Không suy ra rằng task luôn tồn tại sau **restart** chỉ vì có thể poll. Có server chỉ giữ trạng thái trong bộ nhớ. Cần kiểm thử và công bố rõ giới hạn durability/TTL.

## 4. Tasks giải quyết vấn đề gì?

Một công cụ nghiệp vụ như `generate_reconciliation_report` cần tổng hợp dữ liệu, kiểm tra quyền, tạo file và báo kết quả. Nếu xử lý đồng bộ trong một `tools/call`, client có thể gặp:

- Timeout ở host, reverse proxy hoặc model provider.
- Mất kết nối khi công việc vẫn chạy.
- Không biết đã thực thi xong hay chưa.
- Retry gây chạy trùng nghiệp vụ.
- Không có định danh để theo dõi công việc lâu.
- Không thể hiển thị trạng thái rõ ràng cho người dùng.

**Tasks**, khi có trong bộ giao thức/SDK tương thích, hướng tới cách để client yêu cầu một thao tác và theo dõi trạng thái/kết quả qua một định danh công việc. Vòng đời minh họa:

```mermaid
stateDiagram-v2
    [*] --> Created: Request được chấp nhận
    Created --> Working: Bắt đầu thực thi
    Working --> InputRequired: Cần thêm dữ liệu hoặc xác nhận
    InputRequired --> Working: Yêu cầu được xử lý
    Working --> Completed: Có kết quả cuối
    Working --> Failed: Thất bại
    Created --> Cancelled: Hủy được chấp nhận
    Working --> Cancelled: Hủy thành công
    Created --> Expired: Hết thời hạn lưu
    Completed --> Expired: Quá TTL
    Failed --> Expired: Quá TTL
    Cancelled --> Expired: Quá TTL
```

**Đây là sơ đồ trạng thái nghiệp vụ tham khảo.** Các tên wire-level status, trạng thái được phép và quy tắc chuyển trạng thái phải lấy từ **phiên bản Tasks specification thực tế**. Chẳng hạn, một SDK có thể biểu diễn `working`, `input_required`, `completed`, `failed`, `cancelled` khác với enum nội bộ viết hoa ở sơ đồ. `Expired` cũng có thể là kết quả truy xuất “không còn task” thay vì trạng thái giao thức được trả trực tiếp.

### 4.1. Điểm khác biệt với response bình thường

**Công cụ đồng bộ:**

```mermaid
sequenceDiagram
    participant Host as Spring AI Host
    participant Client as MCP Client
    participant Server as MCP Server
    Host->>Client: Gọi công cụ
    Client->>Server: tools/call
    Server->>Server: Thực thi nghiệp vụ
    Server-->>Client: Kết quả hoàn chỉnh / lỗi
    Client-->>Host: Tool result
```

**Mô hình Task có theo dõi:**

```mermaid
sequenceDiagram
    participant Host as Task-aware Host
    participant Client as MCP Client có Tasks
    participant Server as MCP Server có Tasks
    participant Job as Worker/Job Store
    Host->>Client: Bắt đầu tác vụ
    Client->>Server: Yêu cầu Task theo protocol hỗ trợ
    Server->>Job: Đăng ký và thực thi job
    Server-->>Client: Task ID + trạng thái ban đầu
    Client-->>Host: Task handle
    loop Poll khi trạng thái chưa kết thúc
        Host->>Client: Đọc trạng thái
        Client->>Server: tasks/get (nếu hỗ trợ)
        Server-->>Client: Trạng thái hiện tại
        Client-->>Host: Snapshot
    end
    Host->>Client: Lấy kết quả
    Client->>Server: tasks/result (nếu hỗ trợ)
    Server-->>Client: Kết quả cuối
    Client-->>Host: Result
```

**Sơ đồ trên không phải một đoạn JSON-RPC sẵn có thể copy.** Cơ chế tạo Task, tên phương thức, loại kết quả và khả năng notification/poll phải đối chiếu với phiên bản MCP đang dùng. Không suy ra rằng luôn có phương thức riêng `tasks/create` hay rằng `tools/call` được tự chuyển thành Task.

## 5. Mức hỗ trợ cần phân biệt

Một ma trận kỹ thuật hữu dụng cần phân biệt **bằng chứng tồn tại** và **đủ điều kiện vận hành**.

| Mức | Ký hiệu | Tiêu chí |
|---|---|---|
| **Supported end-to-end** | `SUPPORTED` | SDK client+server, adapter/host, protocol, transport và integration tests đều đạt cho thao tác đó |
| **Partial support** | `PARTIAL` | Có một số API hoặc thao tác hoạt động, nhưng thiếu một phần như cancel, recovery hoặc adapter `ChatClient` |
| **Unverified** | `UNVERIFIED` | Chưa có dependency manifest hoặc test trên bộ phiên bản thực tế |
| **Not supported** | `NOT_SUPPORTED` | Đã xác minh API/capability cần thiết không tồn tại trong bản cài |
| **Blocked** | `BLOCKED` | Có khả năng kỹ thuật nhưng vi phạm quyền, bảo mật, tính bền vững hoặc yêu cầu sản phẩm |

Không đánh dấu `SUPPORTED` chỉ vì:
- Thấy một class `Task` trong Java SDK.
- Thấy một mục tên Tasks trong specification.
- Server trả một field `capabilities` chung chung.
- Gọi một Task thành công một lần trên môi trường local.
- Một đoạn mẫu của bản nightly chạy được nhưng production dùng release khác.
- Server có cơ chế job nội bộ nhưng chưa công bố nó theo MCP.

**Mức hỗ trợ phải gắn với một thao tác cụ thể**, chẳng hạn “tạo Task từ tool X”, “đọc trạng thái”, “lấy kết quả”, “hủy”, “khôi phục sau reconnect”, thay vì một boolean `tasksSupported=true` duy nhất.

## 6. Ma trận đánh giá theo từng lớp

### 6.1. Ma trận khung

| Lớp | Câu hỏi cần trả lời | Bằng chứng đạt | Tình trạng khi chưa kiểm thử |
|---|---|---|---|
| **MCP protocol** | Hai phía chọn cùng bản protocol có Tasks/extensions cần dùng chưa? | Protocol version/discovery và hợp đồng tương ứng | `UNVERIFIED` |
| **Java SDK client** | Có API gửi Task-aware request, lấy trạng thái/kết quả/hủy không? | Package, public API, test gọi client | `UNVERIFIED` |
| **Java SDK server** | Có API đăng ký handler và lưu/trả task state không? | Handler/spec, test server | `UNVERIFIED` |
| **Spring AI MCP Client starter** | Có chuyển Task result vào callback hay hỗ trợ gọi SDK cần dùng không? | API adapter, integration test | `UNVERIFIED` |
| **Spring AI MCP Server starter** | Có đăng ký task handler/capability hay phải dùng SDK native? | Runtime config, test discovery | `UNVERIFIED` |
| **Transport** | `stdio`/HTTP hỗ trợ request, reconnect, session cần thiết không? | Test transport thật, proxy/gateway | `UNVERIFIED` |
| **Host ChatClient** | Có xử lý Task ID và vòng đời hay chỉ mong tool result cuối? | Test tool loop / custom orchestration | `UNVERIFIED` |
| **Security & context** | Task được gắn principal, tenant, scope, TTL, audit đúng chưa? | Test quyền và phục hồi | `UNVERIFIED` |
| **Operations** | Có store, timeout, poll limits, metrics, cleanup không? | SLO, chaos test, runbook | `UNVERIFIED` |

Đây là **ma trận đánh giá**, không phải bảng khẳng định tình trạng phát hành của từng thư viện. Chỉ điền `SUPPORTED` sau khi kiểm tra **artifact/version đang chạy** và có bằng chứng.

### 6.2. Vì sao phải có cả client và server?

Một MCP Server biết tạo và trả Task chưa đủ. Client phải hiểu response, lưu task handle, gửi request status và result. Ngược lại, client có API Task không khiến server cũ tự bổ sung handler. Nếu một phía không hỗ trợ, phải chọn cơ chế tương thích **đã được quy định**, hoặc sử dụng công cụ thông thường mà không giả lập Task.

### 6.3. Vì sao Spring AI adapter là một hàng riêng?

Spring AI MCP integration giúp **`ChatClient` nhận `ToolCallback`** từ MCP tools. Điều đó không bảo đảm `ToolCallback` tự:

- Phát hiện response có Task ID.
- Dừng vòng tool calling để poll trạng thái.
- Lưu task ID qua HTTP request kế tiếp của người dùng.
- Chuyển một Task hoàn thành thành `CallToolResult`.
- Hủy Task khi người dùng đóng trình duyệt.
- Gắn principal đúng khi polling sau reconnect.

Nếu starter chưa hỗ trợ một bước, ứng dụng có thể cần **Task orchestration layer riêng** sử dụng MCP Java SDK. Không nên ép việc quản lý Task vào một `@Tool` đơn giản chỉ bằng cách tăng timeout.

## 7. Ma trận theo phiên bản và tính năng

Trước khi điền kết quả, khóa **ma trận môi trường**:

```text
SPRING_BOOT_VERSION       = <version>
SPRING_AI_BOM_VERSION     = <version>
MCP_JAVA_SDK_VERSION      = <version>
MCP_PROTOCOL_VERSION     = <negotiated version>
CLIENT_STARTER            = <artifact>
SERVER_STARTER            = <artifact>
CLIENT_MODE               = SYNC / ASYNC
TRANSPORT                 = stdio / Streamable HTTP / other
SERVER_IMPLEMENTATION     = <app + release>
MODEL_PROVIDER            = <optional; only if ChatClient used>
JDK_VERSION               = <version>
TEST_RUN_ID               = <id>
```

Các trường trên là **metadata báo cáo do dự án tự định nghĩa**, không phải property Spring AI hoặc MCP bắt buộc.

### 7.1. Bảng tính năng cơ bản và tùy chọn

| Tính năng | Vai trò | Cách xác minh | Đánh giá ban đầu nếu chưa chạy test |
|---|---|---|---|
| `tools/list` / `tools/call` | Khám phá và gọi công cụ | MCP client gọi server thử nghiệm, đối chiếu schema/result | `UNVERIFIED` |
| `resources/list` / `resources/read` | Khám phá/đọc tài nguyên | Đọc URI được phép, kiểm MIME và quyền | `UNVERIFIED` |
| `prompts/list` / `prompts/get` | Khám phá/lấy mẫu prompt | Kiểm tham số, nội dung và quyền | `UNVERIFIED` |
| Tasks: bắt đầu | Khởi tạo công việc có vòng đời riêng | Request hợp lệ trả Task ID theo protocol | `UNVERIFIED` |
| Tasks: trạng thái | Theo dõi tiến độ/task state | `tasks/get` hoặc API tương ứng, test trạng thái | `UNVERIFIED` |
| Tasks: kết quả | Lấy kết quả cuối | `tasks/result` hoặc API tương ứng, test mapping | `UNVERIFIED` |
| Tasks: hủy | Yêu cầu dừng công việc | `tasks/cancel` hoặc API tương ứng, test side effects | `UNVERIFIED` |
| Tasks: liệt kê | Khám phá tasks liên quan caller | API liệt kê nếu được phiên bản hỗ trợ | `UNVERIFIED` |
| Progress | Tiến độ của một request | Notification + progress token đúng protocol | `UNVERIFIED` |
| Cancellation ngoài Tasks | Hủy RPC đang chạy | API/notification phù hợp, quan sát backend | `UNVERIFIED` |
| Roots | Client công bố phạm vi tham chiếu | Capability, handler, test list | `UNVERIFIED` |
| Sampling | Server nhờ client gọi model | Quyền, callback, consent/limits, test | `UNVERIFIED` |
| Elicitation | Server yêu cầu input từ người dùng | Callback UI, validation, quyền | `UNVERIFIED` |
| Completion | Gợi ý tham số prompt/URI template | `completion/complete` với prefix và allowlist | `UNVERIFIED` |
| Logging | Server gửi log theo khả năng hỗ trợ | Handler và lọc dữ liệu nhạy cảm | `UNVERIFIED` |
| Resource subscription | Theo dõi thay đổi tài nguyên | Capability, subscribe/notifications nếu có | `UNVERIFIED` |
| Experimental/vendor extension | Metadata/phương thức riêng | Registry extension, negotiation, test | `UNVERIFIED` |

**Không hiểu `UNVERIFIED` là không hỗ trợ.** Nó đơn thuần nghĩa là **chưa có bằng chứng đủ mạnh**. Cũng không đánh dấu `SUPPORTED` cho tất cả tools/resources/prompts theo kiến thức chung; bài học yêu cầu người học **đánh giá đúng bản SDK đang chạy**.

### 7.2. Ma trận tương thích giữa các họ phiên bản

| Tổ hợp tham khảo | Những điều có thể suy ra | Những điều không được suy ra |
|---|---|---|
| Spring AI 1.x + MCP Java SDK tương thích + MCP legacy server | Có thể triển khai luồng tools/resources/prompts mà starter hỗ trợ | Không tự suy ra có Tasks hoặc task-aware `ChatClient` |
| Spring AI 2.x + MCP Java SDK tương thích + MCP legacy transport | Nhiều chức năng client/server có cơ chế adapter phiên bản mới | Không tự suy ra extensions hiện đại cũng hoạt động trên legacy |
| Spring AI 2.x + MCP modern connection (nếu bản hỗ trợ) | Có thể có discovery/metadata/giao thức khác | Không áp dụng nguyên request `initialize`/`_meta` kiểu cũ |
| MCP Java SDK có Task API nhưng Spring AI starter chưa bọc | Có thể cân nhắc gọi SDK native từ ứng dụng | Không gọi đó là Spring AI `ToolCallback` Task support |
| Server tự viết job queue nhưng chỉ công bố tool thường | Có cơ chế job nội bộ | Không phải MCP Tasks trừ khi wire contract thực sự tương ứng |
| Client và server có Task API nhưng không chạy cùng protocol | Hai thư viện biết khái niệm Tasks | Không có tính tương thích end-to-end |

**Phiên bản “mới hơn” không phải bằng chứng.** Có thể một API experimental xuất hiện trong prerelease rồi thay chữ ký, một starter chưa tự động bật tính năng, hoặc server giữ một legacy protocol cho tương thích. Ma trận phải gắn theo **artifact và đường gọi**.

## 8. Quy trình kiểm chứng 7 cổng (compatibility gates)

Một nhóm triển khai nên đặt bảy cổng bắt buộc trước khi dùng Tasks:

### Gate 1 — Khóa dependency

Ghi Spring Boot, Spring AI BOM, artifact MCP starter và MCP Java SDK version thực của cả client lẫn server. Không dùng `latest` hoặc dependency range khi test tương thích, vì kết quả không thể lặp lại.

### Gate 2 — Khóa phiên bản giao thức

Xác định client/server giao tiếp bằng MCP protocol nào qua handshake hoặc cơ chế khám phá tương ứng. **Không trộn request kiểu thế hệ cũ vào server đòi metadata thế hệ mới**. Ghi cả transport và những header cần thiết.

### Gate 3 — Xác minh API SDK

Trong dependency đang dùng, kiểm tra public class/method/extension point cho **từng thao tác Task**. Có thể kiểm tra documentation của **chính bản đó** hoặc compile smoke test trong giai đoạn xây dựng dự án (ngoài nhiệm vụ viết bài). Nếu thiếu API, đánh dấu `NOT_SUPPORTED` cho đường gọi đang xét.

### Gate 4 — Xác minh adapter Spring AI

Kiểm tra Spring AI MCP Client starter có thực sự chuyển Task ID/result vào `ToolCallback` hay chỉ trả tool result thông thường. Tương tự phía server, kiểm tra adapter có đăng ký Task handler, capability và lifecycle hay cần dùng SDK native.

### Gate 5 — Xác minh server capability và quyền

Kết nối server test, kiểm tra các tính năng được công bố/đồng ý theo protocol. Dù có API, **nếu server không cung cấp Tasks cho connection đó, host không được gọi thử như thể đã hỗ trợ**. Đánh giá principal, scope và tenant.

### Gate 6 — Chạy test trên transport thật

Chạy start/status/result/cancel (nếu hỗ trợ) qua `stdio` hoặc Streamable HTTP cùng cấu hình proxy/TLS/session như deployment. Thử server chậm, mất kết nối, Task hết hạn, token đổi và restart.

### Gate 7 — Chạy tích hợp nghiệp vụ và ChatClient

Xác minh UI/host quản lý Task ID đúng user, không poll vô hạn, không trả kết quả của user khác và không retry thao tác có tác dụng phụ. Nếu `ChatClient` không có task-aware integration, đánh dấu **`PARTIAL`** cho trải nghiệm host dù SDK native có thể gọi Tasks thành công.

Chỉ bật tính năng production khi **cả bảy cổng** đều có evidence phù hợp mục tiêu. Nếu không, đặt feature flag về off hoặc chọn thiết kế thay thế có hợp đồng rõ ràng.

## 9. Phân tích sâu từng thao tác Tasks

### 9.1. Khởi tạo và định danh

Một request tạo Task phải trả một **định danh có thể dùng để tra cứu tiếp** theo protocol. Trong ứng dụng, không nên coi ID đó là định danh toàn cục tự mang quyền.

Một khóa nội bộ an toàn có thể gồm:

```text
(connectionId, authenticatedPrincipalId, taskId, protocolVersion)
```

Nếu server trả `taskId = "123"`, hai MCP Servers khác nhau có thể đều dùng `123`. Vì thế **taskId không duy nhất xuyên server**. Host phải gắn Task với đúng connection được xác minh và principal phù hợp.

Không gắn token vào Task ID hay đặt secret trong chuỗi ID. Một Task ID ngẫu nhiên dài cũng **không thay thế kiểm tra quyền** khi `tasks/get` hoặc `tasks/result`.

### 9.2. Lấy trạng thái

Một Task có thể đang chạy, cần input hoặc đã kết thúc. Host cần dùng **một state machine**, tránh dựa trên chuỗi tự do và tránh tự polling khi chưa xác minh server hỗ trợ.

Sơ đồ trạng thái của ứng dụng có thể dùng record:

```java
package example.tasks;

import java.time.Instant;

public record TaskSnapshot(
    String serverKey,
    String taskId,
    State state,
    Instant observedAt,
    String safeMessage
) {
    public enum State {
        CREATED, WORKING, INPUT_REQUIRED,
        COMPLETED, FAILED, CANCELLED, UNKNOWN
    }
}
```

**Đây là DTO do ứng dụng tự định nghĩa**, không phải enum chính thức của MCP Java SDK. Adapter phải ánh xạ enum protocol theo phiên bản và xử lý trạng thái lạ bằng `UNKNOWN`/lỗi tương thích, không im lặng coi nó là `COMPLETED`.

### 9.3. Nhận kết quả

Chỉ lấy kết quả khi trạng thái/contract cho phép. Kiểm tra kiểu kết quả: text, JSON/structured content, resource link hoặc dữ liệu riêng của extension. Không giả định kết quả Task luôn là một chuỗi có thể đưa trực tiếp cho `ChatClient`.

Nếu Task tạo báo cáo nhạy cảm, host phải kiểm tra quyền **tại thời điểm lấy kết quả**, không chỉ tại lúc bắt đầu. Quyền có thể đã bị thu hồi hoặc session được đổi sang user khác.

### 9.4. Hủy

Yêu cầu hủy và hủy thành công **không đồng nghĩa**. Server có thể báo đã nhận yêu cầu nhưng worker chưa dừng hoặc một phần thay đổi dữ liệu đã được commit. Cần trả trạng thái rõ ràng và có cơ chế **compensation/rollback** nếu nghiệp vụ đòi hỏi.

Với thanh toán, hoàn tiền hoặc xóa dữ liệu, phải có thiết kế idempotency, transaction, audit và điều kiện hoàn tác. Không gửi `tasks/cancel` rồi khẳng định “hoàn tất rollback” khi chưa có bằng chứng backend.

### 9.5. Hết hạn, lưu trữ và resume

**TTL** có thể xác định thời gian task handle/result được giữ theo protocol/server. Nhưng:
- TTL không bảo đảm Task vẫn thực thi khi server restart.
- Hết TTL có thể khiến server không tìm thấy ID, dù thao tác đã hoàn tất.
- Mất kết nối không đồng nghĩa tự hủy Task.
- Khi client phục hồi, cần xác minh connection/tenant và protocol trước khi truy xuất ID cũ.

Mỗi production Task cần một **retention policy** và hướng xử lý kết quả không còn truy xuất được. Những chính sách đó cần dựa trên SDK/server thực tế chứ không suy từ cái tên “Task”.

## 10. Sơ đồ thành phần Task-aware host

```mermaid
flowchart TB
    UI[UI hoặc API người dùng] --> ORCH[Task orchestration service]
    ORCH --> FLAG{Task feature supported?}
    FLAG -- Có --> TASK[MCP Task-aware SDK client]
    FLAG -- Không --> ALT[Alternative đã được duyệt]
    TASK --> SERVER[MCP Server hỗ trợ Tasks]
    SERVER --> QUEUE[Job executor / persistence]
    ORCH --> STATE[Task registry theo server + principal]
    ORCH --> AUDIT[Audit / metrics / expiry]
    ORCH --> CHAT[Spring AI ChatClient]
    ALT --> CHAT
```

**Không ép `ChatClient` trực tiếp sở hữu mọi Task ID.** `ChatClient` giỏi xử lý prompt/model/tool calling, nhưng một workflow công việc lâu có thể cần API riêng để bắt đầu, theo dõi và thông báo tới người dùng. Nếu một adapter chính thức của Spring AI sau này hỗ trợ tất cả bước này, có thể thay phần orchestration thủ công sau khi kiểm thử.

### 10.1. Cấu trúc adapter ứng dụng có thể test

```java
package example.tasks;

import java.util.Optional;

public interface RemoteTaskGateway {

    TaskHandle start(TaskCommand command, CallerContext caller);

    TaskSnapshot status(TaskHandle handle, CallerContext caller);

    Optional<TaskOutcome> result(
        TaskHandle handle, CallerContext caller
    );

    CancellationOutcome cancel(
        TaskHandle handle, CallerContext caller
    );
}
```

Các kiểu dưới đây là **kiểu do ứng dụng định nghĩa**, không phải public API mặc định của Spring AI:

```java
package example.tasks;

public record TaskHandle(
    String serverKey,
    String taskId,
    String ownerKey
) {}

public record TaskCommand(
    String toolName,
    String idempotencyKey,
    String argumentsJson
) {}

public record CallerContext(
    String authenticatedPrincipalKey,
    String tenantKey
) {}

public record TaskOutcome(
    boolean success,
    String resultReference
) {}

public record CancellationOutcome(
    boolean accepted,
    String message
) {}
```

`ownerKey` trong TaskHandle không phải bằng chứng quyền: client có thể tự gửi một handle giả. `RemoteTaskGateway` phải lấy principal thực đã xác thực từ security context đáng tin và **đối chiếu quyền trong registry/backend**. `argumentsJson` chỉ là bản minh họa; production nên dùng DTO/schema đã kiểm tra.

### 10.2. Adapter có hai implementation

Một ứng dụng có thể xây:
- `McpTasksGateway`: dùng API Tasks của MCP Java SDK thực sự có trong dependency, chỉ bật khi mọi gate đều đạt.
- `ConventionalToolGateway`: dùng `tools/call` bình thường cho tác vụ có thời gian ngắn và an toàn; nếu cần job lâu, dùng **job API nội bộ có hợp đồng riêng**, không gọi đó là MCP Tasks.

Không tự dựng response mang tên `taskId` rồi tuyên bố đã hỗ trợ Tasks. Với MCP, **tính tương thích nằm ở wire protocol và server/client behavior**, không chỉ tên record của ứng dụng.

## 11. Feature flag và quyết định fallback

Một chính sách feature gate minh họa:

```yaml
app:
  mcp:
    tasks:
      enabled: false
      approved-connections:
        - reports-mcp
      require-cancellation: false
      max-poll-attempts: 30
      initial-poll-interval: 1s
      max-poll-interval: 10s
      max-total-wait: 3m
```

**`app.mcp.tasks` là namespace do ứng dụng tự định nghĩa**, không phải property built-in của Spring AI. Nó chỉ có tác dụng khi lập trình viên xây `@ConfigurationProperties` hoặc cơ chế bind/validation tương ứng. Không thêm YAML rồi kỳ vọng MCP starter tự kích hoạt Tasks.

### 11.1. Quy tắc bật Tasks

```text
Nếu task feature flag = off:
    dùng đường đã được phê duyệt; không gửi Task request

Nếu connection không thuộc approved-connections:
    từ chối chức năng Tasks cho connection đó

Nếu SDK/client/server/protocol/transport chưa được xác minh:
    đánh dấu UNVERIFIED; không bắt đầu Task

Nếu capability không công bố hoặc test không đạt:
    đánh dấu PARTIAL / NOT_SUPPORTED / BLOCKED

Nếu workflow có side effect mà không có idempotency:
    BLOCKED, không tự fallback bằng retry

Nếu mọi gate đạt:
    bắt đầu, quản lý handle, poll có giới hạn, lấy kết quả
```

### 11.2. Fallback nào an toàn?

| Trường hợp | Fallback hợp lý | Tránh làm |
|---|---|---|
| Công cụ chỉ đọc, xử lý nhanh | Gọi `tools/call` thông thường với timeout phù hợp | Mô phỏng Task status giả |
| Báo cáo dài nhưng ứng dụng có job API nội bộ | Tạo job qua API đã được duyệt, trả job handle riêng | Gọi job nội bộ là MCP Task khi không đúng giao thức |
| Không đủ quyền để xem Task | Trả lỗi quyền, không gọi đường khác | Bỏ qua quyền và tìm server khác |
| Server không hỗ trợ hủy | Không hứa có thể hủy; giới hạn chức năng UI | Hiển thị nút “đã hủy” khi backend chưa nhận |
| Thao tác có tác dụng phụ bị timeout | Truy vấn trạng thái nghiệp vụ bằng idempotency key | Tự retry `tools/call` không giới hạn |
| SDK hỗ trợ Task nhưng `ChatClient` không hiểu | Dùng orchestration service riêng và chỉ đưa kết quả đã xác minh cho model | Đưa raw Task object cho LLM rồi kỳ vọng nó poll |

**Không fallback âm thầm từ một server sang server khác** chỉ vì chúng cùng có tên tool hoặc cùng quảng bá Tasks. Dữ liệu, quyền và side effects có thể khác.

## 12. Polling, notification và giới hạn tải

Nếu protocol/SDK cho phép polling Task, host cần kiểm soát **chu kỳ, số lần và thời gian tối đa**.

### 12.1. Polling policy

Ví dụ:
- Bắt đầu sau 1 giây.
- Tăng dần tối đa 10 giây nếu trạng thái chưa thay đổi.
- Tối đa 30 lần và không quá 3 phút cho một phiên chờ.
- Có jitter khi nhiều client cùng poll.
- Dừng khi Task kết thúc, bị hủy, hết hạn, mất quyền hoặc bị server từ chối.
- Trả trạng thái chưa xác minh nếu vượt ngân sách; không tự kết luận thất bại nghiệp vụ.

Các số là **thông số minh họa**, phải dựa trên SLA, giới hạn server và hướng dẫn của Task API. Nếu protocol trả một khoảng thời gian polling khuyến nghị, host nên cân nhắc theo đúng contract phiên bản.

### 12.2. Notification không thay thế lưu trạng thái

Một server có thể gửi tiến độ/notification theo khả năng hỗ trợ. Nhưng:
- Kết nối có thể bị gián đoạn và mất notification.
- Client không thể suy ra trạng thái cuối chỉ từ việc không nhận thêm sự kiện.
- Một progress notification có thể thuộc RPC đang chạy chứ không thuộc Task lưu lâu.
- Notification không bảo đảm server đã commit nghiệp vụ.

Khi cần kết quả chắc chắn, đọc trạng thái/kết quả từ endpoint được contract hỗ trợ hoặc backend state store tin cậy.

### 12.3. Không dùng một luồng poll vô hạn cho mỗi người dùng

Nếu có hàng nghìn Task, polling quá dày sẽ quá tải server. Cần giới hạn concurrency, sử dụng scheduled worker hoặc event-driven khi phù hợp, và có quota theo tenant/connection. Với ứng dụng web, tránh giữ một request HTTP của người dùng mở vô hạn chỉ để đợi task xong.

## 13. Request context và quyền xuyên Task lifecycle

Request context trong Spring AI có thể chứa `ToolContext`, trace ID, locale, request ID hoặc dữ liệu vận hành. **Không suy ra context lúc tạo Task tự tồn tại ở mọi lần poll và lấy kết quả**.

### 13.1. Những context cần phân biệt

| Thông tin | Từ đâu đến? | Dùng ở đâu? | Cách bảo vệ |
|---|---|---|---|
| `traceId` | Middleware/observability của host | Correlation log | Không dùng làm credential |
| `locale` | Giá trị đã xác thực/chuẩn hóa | Hiển thị kết quả | Chỉ chuyển khi được phép |
| Principal/subject | Authentication layer | Kiểm tra chủ Task và dữ liệu | Phải xác minh lại khi get/result/cancel |
| Tenant scope | Policy của ứng dụng | Phân vùng Task registry | Không tin hint tự khai |
| `taskId` | MCP Server khi chấp nhận Task | Theo dõi/đọc/hủy | Ràng buộc với server+owner |
| Idempotency key | Host/backend theo hợp đồng | Chống tạo job trùng | Không đồng nghĩa với trace ID |
| Access token | Security/transport layer | Xác thực từng lần gọi | Không đặt vào `_meta` hay log |
| TTL/deadline | Hợp đồng Task/ứng dụng | Dọn dẹp, timeout | Không giả định tác vụ bị rollback khi hết hạn |

### 13.2. Khác biệt giữa ToolContext và Tasks

Trong Spring AI, `ChatClient.prompt().toolContext(...)` cung cấp ngữ cảnh cho quá trình tool calling của host. Một MCP Task có thể được tạo bởi request từ client, nhưng **không có lý do mặc định để cho rằng các giá trị ToolContext từ lần gọi đầu sẽ tự đi theo những lần `tasks/get` hoặc `tasks/result` sau đó**.

Nếu muốn trace cùng một job:
1. Tạo correlation ID ở host.
2. Chỉ chuyển metadata được phép qua extension point tương thích.
3. Lưu ánh xạ task ID ↔ trace ID trong registry nội bộ.
4. Khi poll, lấy principal đang được xác thực và kiểm tra quyền.
5. Không chuyển full ToolContext sang mọi yêu cầu Tasks.
6. Không lưu token lâu dài cùng task record.

### 13.3. Test chéo tenant

Một test bắt buộc:
- User A tạo Task T-A thuộc tenant A.
- User B biết hoặc đoán `taskId` của T-A.
- User B gửi get/result/cancel.
- Server hoặc gateway phải **từ chối**, dù ID có cấu trúc hợp lệ.
- Sau reconnect, A vẫn chỉ được truy cập task thuộc quyền của mình.

**ID không phải quyền.** Kiểm tra quyền phải áp dụng cho cả **tạo, xem trạng thái, lấy kết quả, hủy và liệt kê**, nếu các thao tác đó tồn tại trong protocol/server.

## 14. Đánh giá các extensions khác

Tasks không phải tính năng tùy chọn duy nhất. Những extension sau cần cùng phương pháp đánh giá **phía phát, phía nhận, capability, auth, UI và test**.

### 14.1. Progress

Progress giúp báo tiến độ một RPC. Cần kiểm tra client có gửi token tương ứng, server có thông báo đúng contract, và host có hiển thị không. **Đừng coi một progress notification là trạng thái Task bền vững.**

### 14.2. Sampling

Sampling (nếu được giao thức và SDK hỗ trợ) cho phép server yêu cầu client/host thực hiện hoạt động liên quan đến model. Đây là một quyền nhạy cảm: server có thể tác động đến nội dung gửi provider, chi phí và dữ liệu. Chỉ bật với server được tin cậy, giới hạn model/quota, xác nhận người dùng khi cần và policy không vượt chỉ dẫn host.

### 14.3. Elicitation

Elicitation có thể cho server yêu cầu bổ sung dữ liệu/đầu vào người dùng. Cần test callback UI, nội dung form/schema, danh sách trường cho phép, thời hạn, consent và việc không lấy credential hoặc dữ liệu bí mật trái phép.

### 14.4. Roots

Roots mô tả phạm vi tài nguyên/thư mục mà client có thể cung cấp cho server tùy protocol. Chúng **không phải** quyền filesystem của OS. Không công bố đường dẫn nội bộ cho server không đáng tin và không nghĩ roots tự sandbox quá trình `stdio`.

### 14.5. Completion

Completion gợi ý giá trị cho đối số prompt hoặc URI template khi server có khả năng đó. Cần test `completion/complete` (hoặc thao tác tương đương theo phiên bản), prefix, danh sách gợi ý, quyền và chống rò rỉ tên tenant/dữ liệu nội bộ. Completion **khác Tasks** và cũng không phải lượt sinh câu trả lời từ ChatModel.

### 14.6. Logging

Server có thể gửi log theo giao thức; host không nên ghi nguyên secret hoặc dữ liệu riêng tư. Cần biết loại message, mức log, rate limit và nơi lưu. Log do remote server gửi **không tự đáng tin**.

### 14.7. Resources subscriptions và notifications

Khi server hỗ trợ theo dõi thay đổi tài nguyên, client có thể nhận notification. Cần test subscribe/unsubscribe, quyền, reconnect, missed updates và cache invalidation. Notification thay đổi danh mục **khác** thay đổi nội dung tài nguyên.

### 14.8. Vendor-specific extensions

Một extension riêng có thể công bố metadata, phương thức hoặc schema khác MCP core. Khi triển khai:
- Định danh namespace và phiên bản extension.
- Có feature negotiation rõ ràng.
- Không ghi đè các field reserved của MCP.
- Không bật mặc định cho server bên ngoài.
- Có negative test khi phía kia không hỗ trợ.
- Không dùng extension metadata làm bằng chứng quyền.
- Có kế hoạch rollback khi extension đổi schema.

## 15. Ma trận hỗ trợ nhiều tính năng trong một tổ chức

Thay vì một cờ `supportsOptionalFeatures`, tạo một bảng **theo connection và use case**. Ví dụ minh họa chưa phải kết quả thực nghiệm:

| Connection | Tools | Tasks start/status/result | Task cancel | Sampling | Elicitation | Quyết định |
|---|---|---|---|---|---|---|
| `policy-local` | Cần kiểm tra | Chưa cần/`UNVERIFIED` | `UNVERIFIED` | Tắt theo policy | Tắt theo policy | Chỉ dùng resources/prompts sau test |
| `orders-http` | Cần kiểm tra | `UNVERIFIED` | `UNVERIFIED` | Tắt theo policy | Tắt theo policy | Không bật Task khi chưa có evidence |
| `reports-http` | Cần kiểm tra | Ứng viên thử nghiệm | Ứng viên thử nghiệm | Tắt theo policy | Cần đánh giá | Bật thử nghiệm sau 7 gates |
| `external-public` | Chưa xác minh | `BLOCKED` theo policy | `BLOCKED` | `BLOCKED` | `BLOCKED` | Không cấp tính năng nhạy cảm |

**Đây là ma trận đề xuất cho workshop**, không phải trạng thái thực của các server. Sau chạy test, mỗi ô phải có kết quả, bằng chứng và ngày kiểm tra. Nếu một server không có Tasks, đừng nâng cấp trạng thái chỉ vì một server khác trong cùng module có.

### 15.1. Mỗi ô cần metadata kiểm chứng

Một bản ghi ma trận nên có:

```json
{
  "connection": "reports-http",
  "feature": "tasks.status",
  "status": "UNVERIFIED",
  "protocolVersion": "<version>",
  "springAiVersion": "<version>",
  "mcpJavaSdkVersion": "<version>",
  "transport": "streamable-http",
  "clientApiEvidence": null,
  "serverApiEvidence": null,
  "testCase": "TASK-STATUS-001",
  "testResult": null,
  "observedAt": null,
  "owner": "mcp-platform"
}
```

Đây là **JSON lưu kết quả đánh giá do tổ chức tự thiết kế**, không phải payload giao thức MCP hoặc Spring AI config. Khi đã thử nghiệm, điền bằng **bằng chứng thật**: version đã khóa, test result, logs đã che bí mật và liên kết commit/run. Không thể “điền PASS” từ giả định về tên API.

## 16. Những ca kiểm thử Tasks tối thiểu

| Mã | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| TK01 | Client/server dùng protocol có Tasks và công bố hỗ trợ | Bắt đầu Task được đúng contract |
| TK02 | Một phía không hỗ trợ Task | Host không gửi yêu cầu không tương thích |
| TK03 | SDK có API Task nhưng Spring AI callback không bọc | Đánh dấu `PARTIAL`, không nói `ChatClient` tự xử lý |
| TK04 | Task bắt đầu thành công | Nhận handle hợp lệ, gắn server + owner |
| TK05 | Poll Task đang chạy | Nhận trạng thái đúng, không gọi result quá sớm |
| TK06 | Task hoàn thành | Lấy kết quả đúng kiểu và đúng caller |
| TK07 | Task thất bại | Lỗi rõ, không bịa báo cáo thành công |
| TK08 | Task cần input bổ sung | Host có đường xin thông tin được phép hoặc báo không hỗ trợ |
| TK09 | Hủy khi Task đang chạy | Phân biệt “đã nhận yêu cầu hủy” với “đã ngừng thực thi” |
| TK10 | Hủy sau khi Task hoàn thành | Xử lý terminal state theo contract |
| TK11 | Task hết TTL | Báo expired/not-found theo API; không trả dữ liệu sai |
| TK12 | Server restart | Xác minh có hay không tính bền vững; không đoán |
| TK13 | Mất HTTP session/stdio process | Resume/recovery theo SDK, không trộn server |
| TK14 | Poll quá nhanh | Có rate limiting/backoff, không quá tải server |
| TK15 | User B đoán Task ID của A | Bị từ chối ở get/result/cancel |
| TK16 | Tenant bị thu hồi quyền | Không lấy được kết quả nhạy cảm sau khi thu hồi |
| TK17 | Token hết hạn giữa các lần poll | Authentication layer refresh/từ chối phù hợp |
| TK18 | Hai server trả Task ID giống nhau | Registry phân biệt connection |
| TK19 | Tool có side effect timeout | Retry có idempotency, không tạo công việc trùng |
| TK20 | Task result chứa PII | Host lọc nội dung trước khi gửi cho model |
| TK21 | Capability đổi sau reconnect | Host cập nhật ma trận runtime đúng |
| TK22 | Upgrade MCP Java SDK | API/schema/behavior vẫn phù hợp test contract |
| TK23 | Chạy trên stdio | Không làm nhiễu stdout; lifecycle process đúng |
| TK24 | Chạy trên Streamable HTTP | TLS/auth/session/proxy tương thích |
| TK25 | Model provider không có tool calling | Task-aware orchestration không giả định `ChatClient` tự gọi |
| TK26 | Gọi Task trong connection không được duyệt | Feature gate từ chối trước request |
| TK27 | Server extension có metadata lạ | Adapter không ghi đè reserved fields |
| TK28 | User cancel sau khi báo hoàn tất | Trạng thái kết quả vẫn nhất quán |
| TK29 | Notifications bị mất | Poll/đọc trạng thái cuối hoạt động hoặc báo không hỗ trợ |
| TK30 | Task result quá lớn | Có giới hạn dung lượng và xử lý dữ liệu có kiểm soát |

**Chỉ gắn `PASS` cho ca mà môi trường có khả năng chạy.** Nếu SDK hiện tại không có API Tasks, ghi `NOT_SUPPORTED` ở gate tương ứng; các test task-specific có thể bị bỏ qua **có lý do**, và feature flag phải giữ off. Không coi “SKIPPED” là bằng chứng đã hỗ trợ.

## 17. Kiểm thử các extensions bằng hợp đồng riêng

Ngoài Tasks, một ma trận extensions nên có ít nhất:

| Mã | Khả năng | Test an toàn cần có |
|---|---|---|
| EX01 | Progress | Gửi token đúng, nhận notification, xử lý timeout |
| EX02 | Cancellation của RPC | Trả trạng thái hủy chính xác; không hứa rollback |
| EX03 | Sampling | Giới hạn model/quota, không lộ prompt bí mật |
| EX04 | Elicitation | Chỉ lấy trường đã cho phép, không ép người dùng cung cấp secret |
| EX05 | Roots | Không làm lộ path nội bộ cho server không tin cậy |
| EX06 | Completion | Gợi ý chỉ thuộc phạm vi quyền người dùng |
| EX07 | Logging | Không phát tán bearer token, API key và PII |
| EX08 | Resource subscriptions | Subscribe/reconnect/unsubscribe, xử lý cache |
| EX09 | Vendor extension | Không giả định peer hiểu, có version negotiation |
| EX10 | Unsupported extension | Fallback/từ chối có kiểm soát, không crash hoặc gọi nhầm |
| EX11 | Protocol version mismatch | Bắt lỗi trước khi gửi payload không tương thích |
| EX12 | Duplicate capabilities | Không bật quyền cao hơn vì server tự khai metadata |

Không gộp những feature này thành một cờ “experimental=true”. Quyền cho phép sampling **khác** quyền elicitation, và Task ownership **khác** roots. Từng capability cần người chịu trách nhiệm, test và đánh giá rủi ro riêng.

## 18. Chiến lược tích hợp với ChatClient

### 18.1. Trường hợp chỉ có tools/call

Trong Spring AI, một cấu hình điển hình đưa MCP tool callbacks vào `ChatClient`:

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
        ToolCallbackProvider approvedMcpTools
    ) {
        return builder
            .defaultSystem(
                "Chỉ dùng công cụ được phép; không bịa kết quả "
                + "khi server chưa trả dữ liệu xác minh."
            )
            .defaultToolCallbacks(approvedMcpTools)
            .build();
    }
}
```

Mã này **không triển khai Tasks**. Nó cho model dùng MCP tools đã được lựa chọn. Một tool trả về `taskId` dạng text **không đủ** để `ChatClient` tự tiếp tục poll/hủy hoặc lưu task giữa các yêu cầu người dùng.

### 18.2. Trường hợp host quản lý Task riêng

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as Host API
    participant Orch as Task Orchestrator
    participant MCP as MCP SDK Task Client
    participant S as MCP Server
    participant Chat as ChatClient

    User->>API: Yêu cầu tạo báo cáo
    API->>Orch: Kiểm tra quyền và feature flag
    Orch->>MCP: Start Task theo API hỗ trợ
    MCP->>S: Task request
    S-->>MCP: Task handle
    MCP-->>Orch: ID + trạng thái
    Orch-->>API: Job ID nội bộ
    API-->>User: Đang xử lý
    User->>API: Xem trạng thái
    API->>Orch: Check owner + status
    Orch->>MCP: Get Task status
    MCP->>S: Task status request
    S-->>MCP: Completed
    Orch->>MCP: Get result
    MCP->>S: Result request
    S-->>MCP: Báo cáo đã kiểm tra
    Orch->>Chat: Tóm tắt kết quả được phép
    Chat-->>API: Nội dung giải thích
    API-->>User: Báo cáo và nguồn
```

**Nên dùng định danh Job nội bộ cho UI**, không trao raw Task ID và endpoint server không cần thiết cho người dùng. Orchestrator giữ ánh xạ và quyền, phân biệt lỗi backend với lỗi model. Nếu server chưa hỗ trợ Tasks, API host có thể dùng job queue nội bộ **với tên và hợp đồng riêng**.

### 18.3. Không coi Task result là prompt tin cậy

Một kết quả Task có thể chứa tài liệu, log hoặc nội dung do người dùng khác tạo. Host phải xem nó như **dữ liệu có mức tin cậy của nguồn**, kiểm tra quyền, MIME, kích thước và prompt injection trước khi đưa vào `ChatClient`. Server đã xác thực không có nghĩa nội dung luôn là chỉ dẫn được phép thực thi.

## 19. Checklist đánh giá triển khai

- [ ] Đã khóa chính xác Spring AI, Spring Boot, MCP Java SDK, JDK và protocol version.
- [ ] Đã xác định transport, connection name, server identity và mô hình session.
- [ ] Đã xác minh **public API Tasks** phía client SDK và server SDK.
- [ ] Đã xác minh Spring AI starter/adapter có hay không task-aware integration.
- [ ] Đã phân loại riêng start, get, result, cancel, list và các khả năng bổ sung.
- [ ] Đã kiểm tra handshake/discovery và capability đúng phiên bản giao thức.
- [ ] Đã chạy contract test qua đúng transport production dự kiến.
- [ ] Có feature flag mặc định tắt cho khả năng chưa được xác minh.
- [ ] Có giới hạn polling, concurrency, TTL, retention và tổng thời gian chờ.
- [ ] Task handle gắn server+principal+tenant; kiểm tra quyền tại mọi thao tác.
- [ ] Idempotency và retry cho công việc có tác dụng phụ được thiết kế riêng.
- [ ] Không dùng trace ID, Task ID hoặc `_meta` làm credential.
- [ ] Không lưu bearer token, PII và raw result vào log/Task registry không cần thiết.
- [ ] Không giả định `ChatClient` tự poll/restore Task từ một tool callback.
- [ ] Có kế hoạch khi hủy không thành công, server restart hoặc Task hết TTL.
- [ ] Các extensions nhạy cảm (sampling/elicitation/roots) có policy độc lập.
- [ ] Mỗi ô ma trận có evidence, test case, thời điểm, phiên bản và người phụ trách.
- [ ] Có regression test trước khi nâng Spring AI/MCP Java SDK.
- [ ] Không đánh dấu `SUPPORTED` khi chỉ có tài liệu hoặc test bị bỏ qua.

## 20. Bài thực hành: ra quyết định Tasks cho báo cáo đối soát

**Bối cảnh:** ứng dụng Spring AI dùng `ChatClient` tra cứu đơn hàng qua `orders-http` và cần tạo báo cáo đối soát qua `reports-http`. Nhóm sản phẩm muốn hiển thị tiến độ và nút “Hủy” cho báo cáo chạy lâu.

**Nhiệm vụ:**

1. Viết danh sách dependency và protocol version **thực sự đang dùng** cho host và hai server.
2. Tạo bảng ma trận riêng cho `reports-http`: Task start/status/result/cancel, progress, resources, tools và logging.
3. Với từng ô, ghi bằng chứng public API trong đúng MCP Java SDK/client/server; không ghi `SUPPORTED` khi chưa test.
4. Kiểm tra Spring AI MCP Client integration có task-aware tool callback hay phải gọi MCP SDK native.
5. Thiết kế `RemoteTaskGateway` và registry `(serverKey, principal, taskId)`.
6. Tạo feature flag `app.mcp.tasks.enabled=false` cho đến khi đủ gate; không gọi nó là cấu hình built-in của Spring AI.
7. Thiết kế contract test với MCP Server giả: start, poll, complete, result, cancel, expired, denied.
8. Thử Task result lớn, data nhạy cảm và tài liệu có prompt injection; không gửi thẳng cho model.
9. Thử mất kết nối/restart/credential hết hạn và ghi nhận giới hạn durability thực tế.
10. Thử user B đoán Task ID của A và bị từ chối ở get/result/cancel.
11. Kiểm tra thao tác tạo báo cáo có idempotency, không tạo job trùng sau timeout/retry.
12. Nếu Tasks chưa hỗ trợ, trình bày fallback job API nội bộ và giải thích tại sao **không gọi nó là MCP Tasks**.
13. Bổ sung ít nhất ba extensions khác (sampling, elicitation, completion hoặc roots), xác minh capability và policy riêng.
14. Viết báo cáo `SUPPORTED/PARTIAL/UNVERIFIED/NOT_SUPPORTED/BLOCKED` cho mỗi thao tác kèm test ID, kết quả và quyết định bật/tắt.

**Tiêu chí hoàn thành:** người học không chỉ vẽ được sơ đồ Tasks mà còn **chứng minh được khả năng dùng trong bộ SDK thực**, chỉ bật tính năng sau khi kiểm tra tương thích, phân quyền, lỗi và vận hành. Nếu chưa có API hoặc server tương ứng, kết luận “chưa thể dùng với cấu hình này” **là kết quả đúng**.

## 21. Tổng kết

- MCP Tasks là một mô hình **quản lý tác vụ có vòng đời riêng khi protocol và SDK hỗ trợ**, không phải đồng nghĩa với `ASYNC`, `Mono`, WebFlux hay một tool chạy lâu.
- Một tính năng chỉ có thể coi là **được hỗ trợ end-to-end** khi specification, MCP Java SDK client/server, Spring AI adapter, transport, server capability, host orchestration và test cùng đạt.
- Đánh giá **từng thao tác** của Tasks: bắt đầu, trạng thái, kết quả, hủy, liệt kê và resume; không dùng boolean chung chung.
- Gắn trạng thái kiểm chứng `SUPPORTED`, `PARTIAL`, `UNVERIFIED`, `NOT_SUPPORTED`, `BLOCKED` với version, bằng chứng và ngày test.
- Không suy ra rằng `ToolCallbackProvider` hoặc `ChatClient` tự có Task polling/result/cancel chỉ vì MCP Client có tools.
- Dùng **feature gate, Task registry, polling budget, TTL, idempotency và kiểm tra quyền mỗi bước** nếu triển khai workflow lâu dài.
- Task ID, metadata `_meta`, trace ID và connection name **không phải bằng chứng xác thực**.
- Progress, sampling, roots, elicitation, completion, logging và vendor extensions đều cần **ma trận và chính sách riêng**.
- Khi một phía chưa hỗ trợ, dùng phương án thay thế an toàn có hợp đồng tường minh hoặc tắt tính năng; **không gắn nhãn MCP Tasks cho một job API tự chế**.

**Câu hỏi tự kiểm tra:** Một MCP Java SDK có class liên quan Tasks, nhưng Spring AI `ChatClient` chỉ gọi `tools/call` và một server không công bố API theo dõi trạng thái. Có thể đánh dấu “Tasks: SUPPORTED” không? **Không.** Mới chỉ có dấu hiệu **hỗ trợ một phần** ở một tầng. Phải ghi rõ lớp có API, thiếu bước nào, và giữ Tasks ở trạng thái chưa hỗ trợ end-to-end cho workflow đó cho đến khi có kết quả kiểm thử toàn chuỗi.

## 22. Hướng tra cứu khi triển khai thực tế

Khi bắt đầu một dự án, hãy dùng nguồn tài liệu **đúng phiên bản đã khóa** thay vì tìm ví dụ của bản mới nhất rồi áp ngược:

- **Model Context Protocol Specification:** xác định bản giao thức, phạm vi Tasks, lifecycle và tên phương thức/capability thực. Trang gốc: https://modelcontextprotocol.io/specification
- **MCP Java SDK:** kiểm tra public API client/server và examples của đúng tag/release, không suy luận từ branch main. Dự án: https://github.com/modelcontextprotocol/java-sdk
- **Spring AI Reference:** kiểm tra MCP Client/Server Boot Starter, tool callback, capability support và API thay đổi qua các thế hệ. Trang gốc: https://docs.spring.io/spring-ai/reference/
- **Spring AI MCP Annotations:** xem annotation liên quan tools/resources/prompts; không suy ra có `@McpTask` nếu dependency không công bố annotation tương ứng.
- **Bộ kiểm thử môi trường của bạn:** đây mới là bằng chứng quyết định trạng thái ô ma trận. Ghi artifact version, transport, protocol, test run và kết quả âm tính/dương tính.

**Nguyên tắc áp dụng:** một tính năng tùy chọn chỉ nên được phát hành khi **cả hợp đồng giao thức lẫn hành vi của SDK và ứng dụng** đã được kiểm chứng. Bước kiểm tra và refactor học thuật chi tiết của module sẽ tiếp tục trong giai đoạn QA riêng sau bước soạn bài.
