# Vai trò của AG-UI, ACP và cổng trung gian của Jaeger

Jaeger v2 kết nối giao diện người dùng, một AI agent do người vận hành lựa chọn và các công cụ truy vấn trace bằng ba giao thức có vai trò khác nhau. **AG-UI** mang lượt chat và sự kiện streaming giữa frontend với Jaeger. **ACP (Agent Client Protocol)** nối gateway của Jaeger với agent bên ngoài. **MCP (Model Context Protocol)** cung cấp các công cụ để agent tìm kiếm và phân tích telemetry. Gateway nằm trong phần mở rộng `jaeger_query`, điều phối các giao thức này và chuyển các thao tác giao diện về trình duyệt.

Ba giao thức không thay thế lẫn nhau. AG-UI không phải giao thức truy vấn trace; ACP không phải kho công cụ telemetry; MCP không phải giao thức streaming chat tới giao diện. Khi hiểu đúng ranh giới, có thể tích hợp Jaeger UI hoặc một AG-UI client khác với agent của tổ chức mà vẫn dùng các công cụ trace do Jaeger cung cấp.

Trong Jaeger 2.23, các endpoint AI được phục vụ trên query HTTP listener và tắt nếu không cấu hình khối `ai`. Jaeger cung cấp gateway và MCP tools, nhưng không đóng gói sẵn agent, không chọn model provider và không giữ API key của nhà cung cấp mô hình. Người vận hành tự chạy agent, cấu hình model/tool calling và trỏ Jaeger tới agent đó.

## 1. Bức tranh tổng thể

Có ba lớp giao tiếp chính:

| Lớp | Giao thức | Bên gửi → bên nhận | Nhiệm vụ |
| --- | --- | --- | --- |
| Giao diện | AG-UI | Jaeger UI hoặc AG-UI client → AI gateway trong `jaeger_query` | Gửi chat turn, nhận text/tool-call events theo luồng |
| Agent | ACP | AI gateway → agent do operator chạy | Khởi tạo session, gửi prompt và nhận tiến độ/kết quả từ agent |
| Công cụ | MCP | Agent → MCP endpoint do Jaeger phục vụ | Gọi công cụ tìm trace, xem cấu trúc trace, critical path và chi tiết span |

Sơ đồ:

~~~mermaid
flowchart LR
    U[Jaeger UI hoặc AG-UI client]
    G[Jaeger AI gateway<br/>jaeger_query]
    A[ACP agent<br/>do operator vận hành]
    M[MCP tools của Jaeger]
    Q[Jaeger Query service]
    S[(Trace storage)]

    U -->|AG-UI request / SSE events| G
    G <-->|ACP qua WebSocket| A
    A -->|MCP tool calls| M
    M --> Q
    Q --> S
    G -->|UI tool event| U
~~~

Jaeger UI là một AG-UI client. Một frontend khác cũng có thể gửi AG-UI request trực tiếp tới gateway mà không cần dùng Jaeger UI. Agent có thể gọi MCP tools để đọc telemetry, đồng thời yêu cầu thực hiện thao tác UI như mở trace hoặc đánh dấu span; gateway chuyển thao tác UI thành event để trình duyệt thực hiện.

## 2. AG-UI: giao tiếp giữa giao diện và gateway

AG-UI (Agent-User Interaction Protocol) định nghĩa cách frontend trao đổi với backend agent theo mô hình event-driven. Trong tích hợp Jaeger, AG-UI là giao thức ở phía giao diện:

- Frontend gửi một chat turn tới `POST /api/ai/chat`.
- Request mang nội dung hội thoại và các UI tools mà frontend có thể thực hiện trong turn đó.
- Gateway trả về luồng server-sent events (SSE).
- Frontend hiển thị nội dung trả lời, tiến độ và các tool call event khi chúng đến.
- Khi agent đề nghị một thao tác giao diện, browser nhận event và thực hiện thao tác tương ứng.

Jaeger UI có hộp chat “Ask Jaeger”. Người dùng có thể hỏi, ví dụ: “Trace nào có lỗi trong checkout service?” hoặc “Span nào đóng góp nhiều nhất vào critical path?”. UI gửi câu hỏi qua AG-UI; gateway xử lý phần kết nối tới agent và stream kết quả trở lại.

Một phản hồi AG-UI có thể gồm các event như:

~~~text
RUN_STARTED
TEXT_MESSAGE_START
TEXT_MESSAGE_CONTENT
TOOL_CALL_START / TOOL_CALL_ARGS / TOOL_CALL_END
TEXT_MESSAGE_END
RUN_FINISHED
~~~

Tên event và thứ tự chi tiết tuân theo phiên bản AG-UI mà endpoint hỗ trợ. Frontend nên dùng client/SDK AG-UI tương thích thay vì tự giả định mọi phiên bản event schema giống nhau.

### 2.1. AG-UI không trực tiếp truy vấn storage

Frontend không cần biết Elasticsearch, OpenSearch, Cassandra hoặc schema lưu trace. Nó gửi yêu cầu ngôn ngữ tự nhiên và nhận event. Agent sử dụng công cụ MCP; các công cụ này gọi Query service của Jaeger. Cách phân lớp này giữ UI ít phụ thuộc vào storage backend và cho phép thay agent mà không phải viết lại frontend.

### 2.2. Thao tác UI được thực hiện tại browser

Một UI tool call không trả dữ liệu giao diện về cho agent. Gateway xác nhận đã nhận yêu cầu rồi phát event để browser thực hiện hành động, ví dụ mở trace hoặc làm nổi bật một span. Browser là nơi có trạng thái giao diện thực tế nên nó mới có thể thao tác trên tab, route và lựa chọn đang hiển thị.

Vì vậy, agent có thể yêu cầu “mở trace vừa tìm thấy”, nhưng không trực tiếp điều khiển DOM hay đọc trạng thái browser tùy ý. Nếu frontend không cung cấp một UI tool, agent không thể tự giả định thao tác đó tồn tại.

## 3. ACP: giao tiếp giữa gateway và agent bên ngoài

ACP (Agent Client Protocol) là giao thức kết nối gateway Jaeger với agent mà operator lựa chọn. Trong tích hợp Jaeger 2.23, agent phục vụ ACP qua WebSocket; gateway mở kết nối tới `agent_url`, khởi tạo session và gửi prompt.

Agent có thể là một agent runtime hỗ trợ ACP và có model provider riêng. Jaeger không cần biết agent dùng model nào; nó chỉ cần giao tiếp theo hợp đồng ACP và cung cấp địa chỉ MCP tools để agent gọi.

Vai trò của ACP trong luồng:

1. Gateway mở WebSocket tới ACP agent.
2. Gateway gửi yêu cầu `initialize` để kiểm tra khả năng và tình trạng agent.
3. Với một chat turn, gateway tạo session mới và gửi prompt.
4. Agent báo tiến độ, nội dung và tool calls qua ACP notifications.
5. Gateway chuyển tiến độ thành AG-UI events cho frontend.

Mỗi chat turn được xử lý như một phiên agent riêng theo hợp đồng tích hợp. Điều này giúp tách trạng thái từng lượt và cho phép gateway cung cấp danh sách UI tools phù hợp với trang mà người dùng đang mở.

### 3.1. Agent phải đáp ứng hợp đồng kết nối

Một ACP agent dùng với gateway cần:

- Phục vụ ACP JSON-RPC qua WebSocket tại URL đã cấu hình.
- Chấp nhận các header xác thực mà Jaeger gửi khi mở kết nối.
- Trả lời `initialize` trên kết nối mới để health probe xác định agent sẵn sàng.
- Quảng bá khả năng MCP qua HTTP mà gateway cần để cung cấp tool endpoint cho session.
- Hỗ trợ session và prompt theo phiên bản ACP tương thích.
- Gọi MCP endpoint được công bố cho turn hiện tại, không tái sử dụng URL/session-scoped tools của một turn cũ.

Agent cũng cần một model provider và model có khả năng tool calling. Nếu model chỉ tạo văn bản mà không gọi tool, agent có thể trả lời dựa trên kiến thức sẵn có mà không truy vấn trace. Khi đó, câu trả lời có thể không phản ánh dữ liệu đang lưu trong Jaeger.

### 3.2. Health probe và trạng thái giao diện

Gateway định kỳ gửi ACP `initialize` để kiểm tra agent. Nếu probe thành công, backend quảng bá khả năng AI cho Jaeger UI và hộp “Ask Jaeger” xuất hiện. Nếu agent không phản hồi, giao diện có thể ẩn hộp chat như thể assistant chưa được bật.

Khi hộp chat biến mất, cần kiểm tra trạng thái health probe và log của `jaeger-query`, không chỉ kiểm tra JavaScript hoặc cấu hình frontend. Khoảng probe và timeout có thể được điều chỉnh bằng các trường cấu hình của `jaeger_query.ai`.

## 4. MCP: công cụ truy vấn telemetry dành cho agent

MCP (Model Context Protocol) cung cấp giao diện có cấu trúc để agent khám phá và gọi tools. Jaeger phục vụ các telemetry tools thông qua `jaeger_query`, dùng cùng Query service với UI và query API.

MCP tools được tổ chức để agent điều tra theo từng mức, tránh tải toàn bộ trace vào ngữ cảnh model ngay từ đầu:

| Nhóm | Dữ liệu trả về | Mục đích |
| --- | --- | --- |
| Discovery | Danh sách service/span name, trace summaries, service dependency | Tìm ứng viên cần điều tra |
| Structure | Cấu trúc trace, ancestry của span, critical path và self time | Hiểu quan hệ và xác định vùng nghi vấn |
| Detail | Attributes, events, links và dữ liệu đầy đủ của span được chọn | Kiểm tra nguyên nhân tại một số span cụ thể |
| Skills | Markdown playbook qua `read_skill` | Hướng dẫn agent áp dụng quy trình phân tích thống nhất |

Một trace có thể chứa hàng nghìn span. Nếu gửi toàn bộ payload vào model ngay từ đầu, context window bị tiêu tốn và các tín hiệu quan trọng khó được nhận diện. Progressive disclosure cho phép agent tìm trace trước, đọc cấu trúc sau, rồi chỉ lấy chi tiết những span đáng nghi.

Các tên tool cụ thể và JSON schema do endpoint `tools/list` công bố. Agent client nên coi danh mục này là nguồn có thẩm quyền thay vì hard-code một catalog có thể thay đổi theo Jaeger release.

### 4.1. MCP endpoint dùng chung

MCP endpoint dùng chung được phục vụ trên query HTTP listener, mặc định là port `16686`, tại:

~~~text
<base_path>/api/ai/mcp/
~~~

Endpoint dùng Streamable HTTP. Một MCP client độc lập như IDE hoặc coding agent có thể kết nối trực tiếp để tìm trace mà không cần mở chat panel hoặc chạy ACP agent.

Khối `mcp` trong `jaeger_query.ai` bật endpoint này. Có thể chỉ dùng MCP mà không bật AI Assistant bằng cách đặt `agent_url` thành chuỗi rỗng. Cấu hình chính xác cần được kiểm tra theo Jaeger release đang chạy.

### 4.2. MCP endpoint theo từng chat turn

Trong luồng AI Assistant, gateway công bố một MCP endpoint riêng cho turn hiện tại:

~~~text
/api/ai/mcp/<turn-id>/
~~~

Endpoint này cung cấp telemetry tools của Jaeger và các UI tools mà frontend đã gửi cho turn đó. Agent gọi endpoint này trong khi xử lý prompt; danh sách UI tools có thể khác ở turn tiếp theo.

Cần phân biệt endpoint MCP dùng chung với endpoint theo turn. Endpoint dùng chung dành cho MCP client bên ngoài. Endpoint theo turn là một phần của phiên chat, gắn với gateway đang stream turn đó và có quy tắc định tuyến riêng khi Jaeger Query chạy nhiều replica.

Với nhiều Query replicas, endpoint theo turn có trạng thái trong bộ nhớ của tiến trình đang giữ chat. `mcp.base_url` và load balancer phải bảo đảm agent quay lại đúng tiến trình sở hữu turn, hoặc định tuyến theo turn ID. Không áp dụng quy tắc này một cách máy móc cho endpoint MCP dùng chung.

## 5. Gateway trung gian của Jaeger làm gì?

Gateway trong `jaeger_query` là lớp điều phối giữa AG-UI, ACP và MCP. Nó không phải model, không tự suy luận nguyên nhân lỗi và không thay thế storage. Các trách nhiệm chính:

1. Nhận AG-UI chat request từ frontend.
2. Tạo kết nối ACP tới agent đã cấu hình.
3. Tạo session và công bố MCP endpoint theo turn.
4. Cho agent dùng telemetry tools của Jaeger.
5. Nhận progress, message và tool-call updates từ agent.
6. Chuyển các cập nhật đó thành AG-UI SSE events.
7. Chuyển UI tool calls về browser để browser thực hiện.
8. Theo dõi health của agent và quảng bá khả năng assistant cho UI.

Gateway cũng giúp tách agent runtime khỏi Jaeger. Operator có thể đổi agent hoặc model provider miễn agent mới đáp ứng ACP contract và có thể gọi MCP endpoint. Frontend không cần tích hợp riêng với từng nhà cung cấp model.

~~~mermaid
sequenceDiagram
    participant B as Browser / AG-UI client
    participant G as Jaeger AI gateway
    participant A as ACP agent
    participant M as Jaeger MCP
    participant Q as Query service
    participant S as Storage

    B->>G: POST /api/ai/chat
    G->>A: WebSocket ACP initialize / session
    G->>A: session prompt
    A->>M: MCP tools/list
    M-->>A: Telemetry tools + UI tools của turn
    A->>M: search_traces / get_trace_topology
    M->>Q: Query request
    Q->>S: Read traces
    S-->>Q: Trace data
    Q-->>M: Query result
    M-->>A: Tool result
    A-->>G: ACP progress / message
    G-->>B: AG-UI SSE events
    A->>M: UI tool call
    M-->>G: Acknowledgement
    G-->>B: UI tool event
    B->>B: Mở trace hoặc highlight span
~~~

Gateway không nên được xem là một proxy HTTP thuần túy. Nó chuyển đổi mô hình sự kiện, quản lý session theo turn và phối hợp tool calls giữa agent với browser.

## 6. Cấu hình AG-UI, ACP và MCP trong Jaeger

Khối AI nằm trong extension `jaeger_query`. Ví dụ dưới đây minh họa cách khai báo agent WebSocket, header xác thực cho kết nối outbound và MCP endpoint:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://jaeger-agent.observability.svc:17000/acp
      agent_headers:
        Authorization: "Bearer ${env:MY_AGENT_TOKEN}"
      mcp:
        base_url: http://jaeger-query.observability.svc:16686

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Đây là cấu hình khái niệm. Hãy ghép nó vào cấu hình Jaeger v2 thực tế và kiểm tra đúng schema/component của image đang chạy.

### 6.1. `agent_url`

`agent_url` là WebSocket URL mà Jaeger dùng để kết nối ACP agent. Path và port phải khớp endpoint agent thực sự phục vụ. Không chỉ kiểm tra hostname; một path sai có thể trả `404` dù host và port truy cập được.

Trong Jaeger 2.23, địa chỉ mặc định là `ws://localhost:16688`. Nếu agent chạy trong container hoặc Pod khác, `localhost` thường trỏ về chính Jaeger container, vì vậy cần thay bằng DNS/service name có thể truy cập từ Query Pod.

### 6.2. `agent_headers`

`agent_headers` là các header Jaeger gửi khi mở kết nối WebSocket tới agent. Dùng chúng để xác thực Jaeger với agent nếu agent yêu cầu token hoặc secret.

Đây là xác thực cho kết nối **Jaeger → agent**. Nó không tự bảo vệ các request **MCP client/agent → Jaeger**. Không đặt secret trực tiếp trong file cấu hình được commit; dùng environment variable hoặc secret manager và bảo vệ log/config dump.

### 6.3. `mcp: {}` và `mcp.base_url`

Khối `mcp: {}` bật Jaeger telemetry tools cho agent. Nếu agent chạy ở máy khác, trong container/network namespace khác hoặc Jaeger query listener dùng TLS/proxy, đặt `mcp.base_url` thành scheme và authority mà agent có thể truy cập. Jaeger tự nối `base_path` và đường dẫn MCP; không thêm `/api/ai/mcp/` vào `base_url`.

Nếu chỉ cần MCP server cho client độc lập, không cần assistant, đặt `agent_url: ""` cùng `mcp: {}`. Cách này tránh health probe assistant tới địa chỉ agent mặc định.

### 6.4. Các giới hạn cấu hình khác

- `health_check_interval` và `health_check_timeout` điều khiển tần suất và thời gian chờ probe ACP.
- `max_request_body_size` giới hạn kích thước chat request.
- `mcp.skills_dir` chỉ định thư mục chứa custom skills khi được cấu hình.
- `mcp.streamable_http` chứa tùy chọn transport MCP như response JSON, proxy và cách phục vụ nhiều replica.
- `ai.auth` có thể giới hạn truy cập các bề mặt AI nếu authenticator được nạp trong `service.extensions`.

Tên trường và các lựa chọn phụ thuộc phiên bản. Kiểm tra tài liệu cấu hình Jaeger cùng release trước khi áp dụng.

## 7. Luồng xử lý một câu hỏi từ người dùng

Giả sử người dùng hỏi: “Vì sao request checkout này mất hơn hai giây?”

1. Jaeger UI gửi AG-UI request tới `/api/ai/chat`.
2. Gateway nhận prompt và mở ACP session với agent.
3. Gateway công bố MCP endpoint của turn, gồm telemetry tools và UI tools hiện có.
4. Agent dùng discovery tool để tìm trace phù hợp theo service, thời gian và lỗi.
5. Agent lấy cấu trúc trace, xác định critical path và các span có thời lượng bất thường.
6. Agent gọi detail tool cho những span nghi vấn để đọc attributes, events và lỗi.
7. Agent tổng hợp bằng chứng và gửi progress/message qua ACP.
8. Gateway chuyển nội dung thành AG-UI events để UI stream câu trả lời.
9. Nếu cần mở trace hoặc highlight span, agent gọi UI tool; gateway gửi event cho browser.
10. Browser thực hiện hành động, người dùng tiếp tục xem trace trong Jaeger.

Cách làm này giúp câu trả lời dựa trên trace đang lưu thay vì chỉ dựa vào kiến thức chung của model. Dù vậy, agent vẫn có thể diễn giải sai dữ liệu hoặc bỏ sót một nguyên nhân. Người vận hành nên kiểm tra Trace ID, span, timestamps và attributes được trích dẫn trước khi hành động.

## 8. Skills: hướng dẫn cách agent điều tra trace

Jaeger có thể cung cấp skills dưới dạng Markdown playbooks. Agent gọi `read_skill` để đọc quy trình phù hợp trước khi thực hiện một nhiệm vụ, chẳng hạn tìm trace lỗi, xác định span đầu tiên phát sinh error hoặc phân tích critical path.

Skills có thể chứa:

- Câu hỏi cần đặt ra khi điều tra một trace.
- Cách chọn trace theo service, operation và time range.
- Cách phân biệt latency ở ứng dụng với latency downstream.
- Cách đọc span events, status và exception.
- Cách trình bày kết luận kèm Trace ID và bằng chứng.
- Quy tắc không đưa dữ liệu nhạy cảm vào phản hồi.

Jaeger có thể cung cấp skills tích hợp sẵn và cho operator đặt thư mục skills riêng. Skill là hướng dẫn cho agent, không phải policy engine. Nó không thay thế authentication, authorization, query filtering hoặc kiểm soát hành động của agent.

## 9. Bảo mật gateway và dữ liệu trace

MCP tools và AI Assistant có thể đọc span attributes, events và errors. Quyền truy cập các endpoint AI vì vậy tương đương quyền truy cập dữ liệu trace. Trace có thể chứa URL, user identifier, exception message, thông tin nghiệp vụ hoặc dữ liệu nhạy cảm.

Các điểm cần bảo vệ:

- Query HTTP listener mặc định không tự có TLS/authenticator; không công khai trực tiếp ra Internet.
- Đặt TLS và authentication tại reverse proxy hoặc query server authenticator.
- Nếu dùng proxy, chặn truy cập trực tiếp tới Query listener để client không bypass proxy.
- Bảo vệ cả query HTTP và query gRPC; proxy HTTP không tự bảo vệ gRPC listener.
- Nếu chỉ muốn giới hạn AI surfaces, dùng `ai.auth` với authenticator được nạp đúng cách.
- Cấp credential cho MCP client trên từng request theo cơ chế của deployment; đừng trông chờ endpoint tự phát hiện OAuth challenge.
- `agent_headers` bảo vệ kết nối outbound tới agent, không phải credential inbound cho MCP.
- Hạn chế network egress và quyền của agent runtime; agent có thể có thêm công cụ riêng ngoài Jaeger.
- Không đưa token, mật khẩu hoặc dữ liệu cá nhân vào prompt, baggage hoặc custom skill.
- Áp dụng query interceptor hoặc data policy để giới hạn người dùng chỉ đọc trace thuộc phạm vi được phép.

Đặc biệt, endpoint MCP theo turn có quy tắc xác thực và định tuyến riêng với endpoint dùng chung. Không giả định `ai.auth` hoặc identity của browser tự động bảo vệ mọi lời gọi tool theo turn. Đối chiếu security documentation của Jaeger release đang dùng và kiểm thử caller identity ở query interceptor trước khi bật cho dữ liệu nhiều tenant.

## 10. Triển khai nhiều Query replicas và định tuyến

Query service có thể chạy nhiều replica sau load balancer. Tuy nhiên, cần phân biệt hai loại MCP endpoint:

| Endpoint | Dùng cho | Yêu cầu định tuyến |
| --- | --- | --- |
| `/api/ai/mcp/` | MCP client độc lập | Theo transport và cấu hình shared endpoint của release |
| `/api/ai/mcp/<turn-id>/` | Agent trong một chat turn | Phải quay lại Query process sở hữu turn hoặc dùng routing theo turn ID |

Turn-scoped endpoint gắn với tiến trình Query đang giữ luồng chat tới browser. Nếu load balancer gửi tool call tới replica khác, replica đó có thể không có state của turn và không xử lý được request. Cấu hình `mcp.base_url`, ingress và routing phải phản ánh topology thực tế.

Khi có nhiều replica, kiểm thử cả:

- Chat request vào một replica và ACP agent nhận được MCP URL có thể truy cập.
- MCP tool calls quay lại đúng turn owner.
- Browser nhận SSE stream liên tục.
- Query replica restart giữa turn được xử lý có kiểm soát.
- Shared MCP clients không bị áp nhầm quy tắc affinity của turn-scoped endpoint.

## 11. Kiểm chứng tích hợp

Thực hiện trên staging trước khi bật cho người dùng:

### 11.1. Kiểm tra agent

- Agent phục vụ ACP WebSocket tại đúng host, port và path.
- Agent chấp nhận `agent_headers`.
- `initialize` thành công trên kết nối mới.
- Agent có model provider và model hỗ trợ tool calling.
- Agent quảng bá MCP capability phù hợp.

### 11.2. Kiểm tra MCP tools

- `mcp: {}` đã bật endpoint.
- Agent có thể truy cập `mcp.base_url` từ network namespace của nó.
- `tools/list` trả về catalog và JSON schema hợp lệ.
- Một discovery tool tìm được service hoặc trace thử nghiệm.
- Structure/detail tools trả đúng trace/span đã chọn.
- Nếu dùng custom skills, `read_skill` đọc được skill mong muốn.

### 11.3. Kiểm tra AG-UI

- `POST /api/ai/chat` nhận request theo schema AG-UI.
- Health probe thành công và UI hiển thị “Ask Jaeger”.
- SSE stream có các event bắt đầu, nội dung, tool call và kết thúc.
- Câu hỏi cần telemetry thực sự tạo MCP tool calls.
- UI tool call mở đúng trace hoặc highlight đúng span trên browser.

Ví dụ gửi chat request không qua browser, theo tài liệu Jaeger 2.23:

~~~bash
curl -N -X POST http://127.0.0.1:16686/api/ai/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "threadId": "test-thread",
    "runId": "test-run",
    "messages": [
      {"role": "user", "content": "List the services visible in Jaeger"}
    ],
    "tools": []
  }'
~~~

Lệnh minh họa endpoint HTTP nội bộ không bật auth. Với deployment bảo vệ bằng TLS/authentication, thêm CA trust và credential theo cấu hình. Không chạy ví dụ không xác thực trên endpoint production công khai.

## 12. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| “Ask Jaeger” không xuất hiện | ACP health probe không tới agent hoặc agent không trả `initialize` | Kiểm tra `agent_url`, path, DNS, port, TLS và `agent_headers`; xem log AI health state |
| ACP dial trả 401 | Thiếu/sai header hoặc biến môi trường chưa có trong Jaeger process | So khớp tên header, secret reference và environment của Jaeger |
| ACP dial trả 404 | URL path không đúng endpoint agent | Xác nhận agent phục vụ `/acp` hay path khác |
| Agent trả lời nhưng không gọi Jaeger tools | Thiếu `mcp: {}` hoặc agent không nhận được MCP endpoint | Kiểm tra AI config, `mcp.base_url` và capability MCP |
| Agent không truy cập được MCP | Sai DNS/TLS/base path hoặc network policy | Kiểm tra scheme/authority mà agent thực sự truy cập |
| MCP client nhận 401 | Credential hoặc tenant header không đúng | Kiểm tra auth, tenant policy và headers trên mọi request |
| UI chat stream bị ngắt | Proxy buffer SSE, timeout hoặc kết nối Query bị reset | Cho phép SSE streaming, kiểm tra timeout và proxy buffering |
| UI tool call không có tác dụng | Frontend không cung cấp tool tương ứng hoặc browser không nhận event | Kiểm tra AG-UI tool list và browser event handling |
| Tool call hoạt động ở một replica nhưng lỗi ở replica khác | Turn-scoped MCP request bị route sai Query process | Kiểm tra `mcp.base_url` và load-balancer routing theo turn ID |
| Câu trả lời không có bằng chứng trace | Agent không gọi MCP hoặc model không hỗ trợ tool calling | Kiểm tra tool-call events và agent model capability |

Khi điều tra, phân biệt lỗi AG-UI, ACP và MCP. Ví dụ, hộp chat không hiện thường liên quan health probe ACP; chat có text nhưng không có trace evidence thường liên quan MCP tools hoặc agent tool calling; SSE bị ngắt có thể nằm ở reverse proxy chứ không phải agent.

## 13. Checklist thiết kế và vận hành

- [ ] AG-UI được dùng cho frontend-to-gateway chat và event streaming.
- [ ] ACP agent chạy độc lập, phục vụ WebSocket và đáp ứng `initialize`/session contract.
- [ ] MCP được bật để agent có telemetry tools của Jaeger.
- [ ] Operator hiểu Jaeger không ship agent, model provider hoặc model API key.
- [ ] `agent_url` có đúng scheme, DNS, port và path.
- [ ] `agent_headers` lấy secret từ nguồn bảo mật và chỉ dùng cho kết nối Jaeger → agent.
- [ ] `mcp.base_url` là scheme/authority agent có thể truy cập; không lặp path mà Jaeger tự nối.
- [ ] Health probe, timeout và request body limit phù hợp tải.
- [ ] Shared MCP endpoint và turn-scoped MCP endpoint được phân biệt.
- [ ] Multi-replica routing giữ turn-scoped request ở đúng Query process.
- [ ] TLS, authentication, authorization và network policy bảo vệ cả query HTTP/gRPC.
- [ ] AI endpoint chỉ được cấp cho nhóm người dùng có quyền đọc trace.
- [ ] Query interceptor và tenant policy được kiểm thử với agent tool calls.
- [ ] Agent runtime chỉ có quyền và network egress cần thiết.
- [ ] Custom skills được review như code/config có thể ảnh hưởng hành vi agent.
- [ ] Có smoke test cho AG-UI stream, ACP health, MCP tools và UI actions.

## 14. Tài liệu tham khảo

- [Jaeger 2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/) — tổng quan hai bề mặt AI và cấu hình trong `jaeger_query`.
- [Jaeger 2.23 — AI Assistant](https://www.jaegertracing.io/docs/2.23/ai/assistant/) — luồng AG-UI → gateway → ACP agent, session, health probe và cấu hình agent.
- [Jaeger 2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/) — endpoint Streamable HTTP, tools và transport options.
- [Jaeger 2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS, authentication, query access và bảo vệ AI endpoints.
- [AG-UI Protocol](https://docs.ag-ui.com/) — hợp đồng event-driven giữa agent backend và giao diện người dùng.
- [Agent Client Protocol](https://agentclientprotocol.com/) — giao thức kết nối client với agent runtime.
- [Model Context Protocol](https://modelcontextprotocol.io/) — giao thức khám phá và gọi tools.

Khi tích hợp AI vào Jaeger, hãy giữ rõ ba ranh giới: AG-UI phục vụ tương tác người dùng, ACP kết nối gateway với agent runtime, còn MCP cấp các thao tác telemetry. Gateway của `jaeger_query` điều phối ba lớp đó, nhưng operator vẫn chịu trách nhiệm vận hành agent, cấp quyền truy cập trace, bảo vệ kết nối và xác minh mọi tool call trước khi đưa tích hợp vào production.
