# AI Assistant theo mô hình tự cung cấp agent và nhà cung cấp mô hình

Jaeger v2 cung cấp AI Assistant theo mô hình tự cung cấp agent (bring-your-own-agent). Jaeger đảm nhiệm vai trò gateway: nhận câu hỏi từ Jaeger UI hoặc một AG-UI client, mở phiên với agent do operator vận hành, rồi cung cấp cho agent các công cụ MCP để tìm kiếm và phân tích trace. Jaeger không đóng gói agent, không chọn nhà cung cấp mô hình và không giữ model API key. Operator tự triển khai agent, chọn model provider, cấu hình credentials và chịu trách nhiệm vận hành vòng lặp agent.

Cách phân chia này giúp tổ chức chọn runtime và nhà cung cấp mô hình theo chính sách riêng. Có thể dùng agent tự triển khai trong mạng nội bộ, agent tích hợp với một model API bên ngoài, hoặc một agent đã có sẵn trong nền tảng AI của tổ chức. Điều kiện quan trọng là agent phải giao tiếp với Jaeger qua Agent Client Protocol (ACP), còn Jaeger cung cấp telemetry tools qua Model Context Protocol (MCP). Model được chọn phải hỗ trợ tool calling để agent thực sự truy vấn trace thay vì chỉ trả lời dựa trên kiến thức sẵn có.

Bài học này giải thích kiến trúc AG-UI → Jaeger gateway → ACP agent → model provider và MCP tools, cách cấu hình Jaeger cùng agent, cách đưa API key vào đúng runtime, các yêu cầu cho agent tự xây dựng, triển khai local/remote, bảo mật, kiểm thử và xử lý lỗi. Sau bài học, bạn có thể lựa chọn mô hình triển khai, xác định ranh giới trách nhiệm giữa Jaeger và agent, và chứng minh agent đã dùng dữ liệu trace để trả lời.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao Jaeger AI Assistant là mô hình tự cung cấp agent và model provider.
- Phân biệt AG-UI, ACP và MCP trong một lượt chat.
- Mô tả vai trò của Query gateway, agent runtime, model provider và Jaeger telemetry tools.
- Cấu hình agent_url, agent_headers, mcp và mcp.base_url.
- Đặt provider, model và API key trong runtime của agent.
- Chọn model có khả năng tool calling và kiểm tra agent thực sự gọi Jaeger tools.
- Chạy một agent có sẵn như Goose hoặc tích hợp agent ACP tự xây dựng.
- Hiểu health probe, session theo từng turn và endpoint MCP tạm thời.
- Triển khai agent cùng host, khác container hoặc trên mạng riêng.
- Bảo vệ kết nối Jaeger–agent, agent–provider và agent–MCP.
- Truyền trace context để quan sát hoạt động của agent trong Jaeger.
- Chẩn đoán lỗi health probe, WebSocket, MCP, provider credentials và tool calling.

## 1. Mô hình tự cung cấp agent có nghĩa là gì?

Trong mô hình này, Jaeger không tự gọi model provider để tạo câu trả lời. Jaeger Query extension cung cấp một gateway để nối giao diện chat với một agent do operator chọn và vận hành.

Operator chịu trách nhiệm ba lựa chọn độc lập:

1. **Agent runtime:** tiến trình thực hiện agent loop, quản lý hội thoại, gọi model và sử dụng tools.
2. **Model provider:** dịch vụ hoặc runtime cung cấp model inference, ví dụ một API hosted hoặc model self-hosted.
3. **Model:** model cụ thể được agent runtime cấu hình; model cần hỗ trợ tool/function calling nếu agent phải truy vấn telemetry.

Jaeger chịu trách nhiệm:

- Nhận chat request theo AG-UI.
- Kết nối tới agent bằng ACP qua WebSocket.
- Cấp cho agent MCP endpoint theo từng lượt chat.
- Cung cấp telemetry tools dựa trên Query service hiện tại.
- Chuyển tiến trình và nội dung agent thành stream sự kiện cho client.
- Cung cấp cấu hình gateway, health probe và các tùy chọn xác thực liên quan.

Jaeger không chịu trách nhiệm:

- Chọn model hoặc provider cho operator.
- Cấp model API key.
- Chạy agent loop hoặc quản lý agent memory.
- Tự cài đặt agent runtime.
- Bảo đảm model provider có khả năng tool calling.
- Thay thế chính sách truy cập dữ liệu, quota hoặc kiểm soát chi phí của agent.

Đây là điểm cần nắm rõ khi thiết kế: đổi model provider thường là thay đổi ở cấu hình agent, còn đổi địa chỉ agent hoặc headers kết nối là thay đổi ở Jaeger gateway.

## 2. Các giao thức trong kiến trúc

Jaeger AI Assistant kết hợp ba giao thức, mỗi giao thức có một ranh giới riêng:

| Giao thức | Kết nối | Vai trò |
|---|---|---|
| AG-UI | Browser/AG-UI client ↔ Jaeger Query gateway | Gửi chat turn và nhận sự kiện stream |
| ACP | Jaeger Query gateway ↔ agent runtime | Tạo session, gửi prompt, nhận nội dung và tiến trình tool |
| MCP | Agent runtime ↔ Jaeger MCP endpoint | Liệt kê và gọi công cụ truy vấn trace |

Luồng tổng quát:

~~~mermaid
flowchart LR
    U["Jaeger UI / AG-UI client"] -->|"AG-UI: POST /api/ai/chat"| G["Jaeger Query AI gateway"]
    G <-->|"ACP over WebSocket"| A["Operator-managed agent"]
    A <-->|"Provider API / local inference"| M["Model provider"]
    A -->|"MCP Streamable HTTP"| T["Jaeger MCP tools"]
    T --> Q["Jaeger Query service"]
    Q --> S[("Trace storage")]
    G -->|"AG-UI event stream"| U
~~~

Một agent có thể có tools riêng, memory hoặc policy engine. Tuy nhiên, các công cụ truy vấn Jaeger được cung cấp qua MCP endpoint của Jaeger. Agent cần kết hợp model reasoning với kết quả tools để phân tích dữ liệu hiện có.

### Vì sao không chỉ kết nối Jaeger thẳng đến model API?

Model provider chỉ cung cấp inference. Một agent runtime còn phải:

- Duy trì state của lượt chat.
- Xây dựng prompt và quản lý context.
- Chọn tool khi model yêu cầu.
- Gọi tool và đưa kết quả trở lại model.
- Giới hạn số vòng tool call.
- Chuyển nội dung và tiến trình theo ACP.
- Xử lý timeout, lỗi provider và cancellation.

Jaeger gateway không thay thế agent loop. Nó tạo hợp đồng kết nối ổn định giữa Jaeger UI và agent do operator chọn.

## 3. Vòng đời của một lượt chat

Khi người dùng nhập câu hỏi trong Jaeger UI, gateway xử lý một lượt chat theo trình tự:

1. Browser gửi request AG-UI tới endpoint chat.
2. Jaeger Query mở WebSocket tới agent theo agent_url.
3. Gateway khởi tạo ACP session mới.
4. Gateway cung cấp MCP server URL dành riêng cho turn đó.
5. Agent liệt kê tools và nhận prompt.
6. Model provider trả lời hoặc yêu cầu agent gọi tool.
7. Agent gọi Jaeger MCP tools để tìm trace, đọc cấu trúc và xem span cần thiết.
8. Agent gửi nội dung và trạng thái tool qua ACP.
9. Gateway chuyển thành AG-UI events cho browser.
10. UI hiển thị câu trả lời và tiến trình phân tích.

~~~mermaid
sequenceDiagram
    participant UI as Jaeger UI
    participant GW as Jaeger AI gateway
    participant AG as ACP agent
    participant LLM as Model provider
    participant MCP as Jaeger MCP
    participant Q as Query service
    UI->>GW: POST /api/ai/chat
    GW->>AG: WebSocket connect + initialize
    GW->>AG: session/new + turn-scoped MCP URL
    AG->>MCP: tools/list
    UI->>GW: User prompt
    GW->>AG: session/prompt
    AG->>LLM: Prompt + available tools
    LLM-->>AG: Tool call request
    AG->>MCP: tools/call
    MCP->>Q: Query traces/spans
    Q-->>MCP: Telemetry result
    MCP-->>AG: Tool result
    AG->>LLM: Tool result
    LLM-->>AG: Answer text
    AG-->>GW: ACP message chunks
    GW-->>UI: AG-UI streamed events
~~~

Gateway cũng có thể chuyển các tool phục vụ UI. Những tool này cho phép agent yêu cầu browser mở trace hoặc thực hiện hành động giao diện. Tool UI trả acknowledgement cho agent; browser mới thực hiện hành động. Agent không nhận dữ liệu trả về từ UI action như một telemetry tool thông thường.

Mỗi turn có session mới. Agent không nên lưu cache danh sách tools của turn trước vì UI tools có thể thay đổi theo trang hoặc request hiện tại.

## 4. Jaeger không cung cấp model provider

Jaeger không tự chọn OpenAI, Anthropic, Google, OpenRouter hay một model server nội bộ. Đây là quyết định của operator ở agent runtime.

Ví dụ một kiến trúc có thể dùng:

- Jaeger Query chạy trong namespace observability.
- Agent runtime chạy như một Deployment riêng.
- Agent gọi model provider qua HTTPS.
- Agent gọi Jaeger MCP endpoint qua mạng nội bộ.
- Jaeger Query chỉ cần biết địa chỉ ACP agent và header để kết nối.

Provider API key nằm trong môi trường hoặc secret store của agent. Không đặt model API key trong Jaeger Query config trừ khi một integration cụ thể yêu cầu Jaeger trực tiếp dùng credential đó; AI Assistant chuẩn không cần provider key.

### Phân biệt hai loại credentials

| Credential | Dùng cho kết nối | Nơi cấu hình |
|---|---|---|
| Model provider API key | Agent → model provider | Secret/environment của agent runtime |
| Agent access token/secret | Jaeger gateway → ACP agent | Jaeger agent_headers và agent server |
| MCP/Query credentials | Agent → Jaeger MCP endpoint | Agent MCP client và Jaeger auth/proxy |
| Browser user identity | User → Jaeger gateway | SSO/authenticator/reverse proxy |

Không dùng một API key cho tất cả các đường kết nối. Việc tách credentials giúp thu hồi hoặc xoay vòng một credential mà không làm gián đoạn các lớp khác.

## 5. Chọn model có khả năng tool calling

Model provider và model cần hỗ trợ tool/function calling theo cách agent runtime yêu cầu. Nếu model không hỗ trợ tools, agent có thể trả lời bằng kiến thức nền mà không truy vấn telemetry.

Đây là lỗi nguy hiểm vì câu trả lời có thể nghe hợp lý nhưng không dựa trên trace thực tế.

Khi chọn model, kiểm tra:

- Provider có hỗ trợ tool calling cho model đó không?
- Agent runtime có adapter tương thích không?
- Model có thể phát ra tool call theo schema mà runtime hỗ trợ không?
- Provider có giới hạn số tool definitions hoặc kích thước context không?
- Model có hỗ trợ streaming nếu agent cần stream câu trả lời không?
- Có giới hạn rate, token, concurrency hoặc request timeout không?
- Provider có cho phép gửi dữ liệu telemetry theo chính sách tổ chức không?
- Model có hỗ trợ ngôn ngữ và thuật ngữ kỹ thuật cần dùng không?

Không suy luận rằng mọi model trong cùng một provider đều hỗ trợ cùng tính năng. Kiểm tra model ID và capability của đúng provider endpoint.

### Cách xác nhận agent đã dùng tools

Một câu trả lời tốt chưa đủ để chứng minh model đã truy vấn Jaeger. Hãy xác minh ít nhất một trong các bằng chứng:

- ACP/agent log ghi nhận tool call.
- Jaeger gateway stream có sự kiện tool call.
- MCP server log ghi nhận request tools/call.
- Câu trả lời dẫn đúng service, Trace ID, span hoặc timestamp có trong storage.
- Thử một câu hỏi về dữ liệu mới được ingest sau khi model knowledge cutoff; agent phải dùng tools để tìm thấy dữ liệu.

Trong bài kiểm thử, yêu cầu agent liệt kê services đang có trong storage rồi đối chiếu với Jaeger Search. Nếu agent trả lời chỉ từ kiến thức sẵn có, hãy kiểm tra MCP tools có được cung cấp và model có tool calling hay không.

## 6. Cấu hình Jaeger Query gateway

AI Assistant được cấu hình dưới extension jaeger_query. Ví dụ:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        Authorization: Bearer ${env:MY_AGENT_TOKEN}
      mcp: {}
      health_check_interval: 30s
      health_check_timeout: 2s
      max_request_body_size: 1MiB

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Các trường:

- agent_url: WebSocket URL của ACP agent, gồm scheme, host, port và path mà agent thực sự phục vụ.
- agent_headers: headers Jaeger gửi khi mở WebSocket tới agent; dùng cho agent yêu cầu authentication.
- mcp: bật Jaeger telemetry tools để agent gọi.
- health_check_interval: chu kỳ probe agent.
- health_check_timeout: thời gian tối đa cho một lần probe.
- max_request_body_size: giới hạn kích thước request chat.

Giá trị mặc định của health probe trong tài liệu Jaeger v2.23 là khoảng 30 giây và timeout 2 giây. Có thể đặt interval bằng 0 để tắt probe, nhưng UI sẽ không hiển thị trạng thái assistant theo kết quả health check. Giữ probe bật thường hữu ích khi panel chỉ nên xuất hiện lúc agent sẵn sàng.

### MCP server và AI Assistant có thể tách riêng

Nếu chỉ muốn cung cấp MCP cho một client bên ngoài mà không dùng chat assistant, cấu hình:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp: {}
~~~

Nếu không dùng cả MCP lẫn assistant, bỏ block ai. Với embedded all-in-one config, có thể cần override cấu hình mặc định để tắt AI surfaces:

~~~bash
jaeger --set extensions.jaeger_query.ai.enabled=false
~~~

Không chỉ dựa vào việc panel không xuất hiện để kết luận MCP đã tắt. Kiểm tra route thực tế và effective config.

## 7. Cấu hình agent và model provider

Agent runtime có cấu hình riêng. Nó phải biết:

- Provider name hoặc adapter.
- Model identifier.
- API endpoint nếu dùng provider tương thích OpenAI API hoặc gateway nội bộ.
- API key hoặc workload identity.
- Tool calling settings.
- Timeout, retry và concurrency.
- ACP listener address/path.
- Authentication cho WebSocket upgrade.
- Chính sách tool và giới hạn quyền truy cập.

Ví dụ với Goose làm ACP agent:

~~~bash
export GOOSE_PROVIDER=openrouter
export GOOSE_MODEL=<model-id-supports-tool-calling>
export OPENROUTER_API_KEY=<secret-from-secret-store>
export GOOSE_SERVER__SECRET_KEY=<random-agent-secret>
goose serve --host 127.0.0.1 --port 17000
~~~

Đây là ví dụ minh họa provider settings của Goose; model ID và provider phải được chọn theo tài khoản, capability và chính sách của tổ chức. Tài liệu Jaeger v2.23 dùng Goose v1.55.0 trở lên trong ví dụ agent và yêu cầu model hỗ trợ tool calling.

Agent server có thể yêu cầu header secret khi WebSocket upgrade. Jaeger gửi cùng secret qua agent_headers:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        X-Secret-Key: ${env:GOOSE_SERVER__SECRET_KEY}
      mcp: {}
~~~

Agent phải đọc secret trong environment/secret store. Không ghi API key hoặc agent secret trực tiếp vào file config được commit vào Git, container image hoặc log.

### Tự cung cấp agent khác Goose

Bất kỳ agent runtime nào đáp ứng ACP contract đều có thể dùng. Operator cần kiểm tra agent:

- Phục vụ ACP JSON-RPC qua WebSocket.
- Nhận agent_headers trong WebSocket upgrade.
- Trả lời initialize để health probe xác nhận.
- Quảng bá HTTP MCP capability.
- Dùng MCP URL mà Jaeger cung cấp cho turn hiện tại.
- Hỗ trợ streaming nội dung và tool progress theo ACP.
- Không phụ thuộc filesystem hoặc terminal capability mà gateway không quảng bá.
- Có giới hạn tool loop, timeout và token usage.

Không cần viết Jaeger-specific plugin nếu agent đã hỗ trợ ACP đúng hợp đồng.

## 8. Agent contract và yêu cầu tương thích

Một custom agent cần tuân theo hợp đồng ACP mà Jaeger gateway sử dụng.

### Transport

Agent phục vụ ACP JSON-RPC trên WebSocket tại URL cấu hình trong agent_url. Mỗi JSON-RPC object được truyền trong một WebSocket message. Agent cần chấp nhận agent_headers và các identity headers được Jaeger forward khi mở connection.

### Health

Jaeger probe agent bằng một initialize request trên connection mới. Probe gửi agent_headers nhưng không có request-specific identity headers. Vì vậy, agent không được bắt buộc một user identity header cho health initialize; có thể dùng agent-level secret để xác thực server.

### Capabilities

Initialize response cần quảng bá agentCapabilities.mcpCapabilities.http. Nếu agent không khai báo capability HTTP MCP, gateway sẽ không công bố MCP server cho agent.

Gateway không quảng bá filesystem hoặc terminal client capability. Agent không nên giả định có thể đọc file local, chạy shell hay sử dụng terminal thông qua gateway.

### Sessions và tools

Mỗi turn gồm một initialize, một session/new và một session/prompt trên connection mới. session/new mang theo một Streamable HTTP MCP server dành cho turn hiện tại. Agent phải dùng URL này trong turn đó và không cache tools list sang turn khác.

Telemetry tools và UI tools được trả trong cùng tools/list. UI tools được namespace bằng ui__ để không đè tên telemetry tools. Khi gọi UI tool, agent nhận acknowledgement; browser mới thực hiện hành động.

### Streaming và tracing

Gateway chuyển agent_message_chunk thành text stream và tool_call/tool_call_update thành tiến trình tool. Thought chunks và plans bị loại khỏi stream hiển thị. Agent có thể yêu cầu permission nhưng không được phụ thuộc vào việc có người dùng trả lời permission request trong mọi trường hợp.

ACP session/prompt mang traceparent và tracestate trong _meta theo SEP-414. Agent có thể đưa lại hai giá trị này vào _meta của MCP tools/call để spans của agent nối vào trace chat request. Đây là tùy chọn nhưng hữu ích khi điều tra latency và lỗi của agent.

## 9. MCP tools giúp agent phân tích trace như thế nào?

Jaeger MCP tools được thiết kế theo kiểu progressive disclosure để tránh đưa toàn bộ trace vào model context ngay từ đầu.

Ba nhóm chính:

1. **Discovery:** liệt kê services/span names, tìm trace summaries theo điều kiện và lấy service dependency graph.
2. **Structure:** mô tả các span của một trace dưới dạng danh sách phẳng, ancestry path và critical path.
3. **Detail:** lấy attributes, events và links của một số span được xác định là đáng nghi.

Quy trình phân tích phù hợp:

- Tìm một nhóm trace phù hợp với câu hỏi.
- Chọn trace có error hoặc latency bất thường.
- Xem cấu trúc và critical path.
- Chỉ đọc chi tiết những span đáng nghi.
- Đối chiếu kết quả với service dependencies và timestamp.
- Trả lời kèm Trace ID hoặc thông tin truy vấn để người dùng xác minh.

Không yêu cầu agent đọc mọi span attributes của hàng nghìn span trong một lần. Điều đó làm context tăng nhanh, tốn token và có thể đưa dữ liệu không liên quan vào model.

### Ví dụ câu hỏi

- “Liệt kê các service hiện có trong storage.”
- “Tìm trace lỗi của checkout trong 15 phút gần nhất.”
- “Trace nào có critical path dài nhất trong nhóm kết quả này?”
- “Span nào gây ra phần lớn thời gian chờ?”
- “Các service nào nằm trên đường gọi tới payment?”
- “Tóm tắt lỗi xuất hiện trong các span của trace này.”

Kết quả cần gắn với dữ liệu cụ thể. Nếu không có trace phù hợp trong storage hoặc MCP tool trả lỗi, agent nên nói rõ không tìm thấy bằng chứng thay vì tự tạo Trace ID hoặc số liệu.

## 10. Chạy agent cùng host hoặc trong container khác

Khi agent và Jaeger chạy cùng host, không có TLS và gateway có thể suy ra địa chỉ MCP phù hợp, cấu hình mặc định thường đủ cho local lab.

Khi agent chạy ở container khác, pod khác, host khác hoặc Query dùng TLS, agent cần biết địa chỉ mà chính nó có thể truy cập. Đặt mcp.base_url thành scheme và authority của Query listener:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://goose-agent:17000/acp
      agent_headers:
        X-Secret-Key: ${env:GOOSE_SERVER__SECRET_KEY}
      mcp:
        base_url: https://jaeger-query.observability.svc:16686
~~~

Jaeger sẽ nối base_path và MCP route vào địa chỉ này. Chỉ khai báo scheme, hostname và port; không thêm /api/ai/mcp hoặc base path vào base_url.

Nếu dùng TLS, agent cần trust CA của Query endpoint. Nếu dùng reverse proxy, base_url phải là địa chỉ agent thực sự truy cập được qua proxy. Kiểm tra DNS, NetworkPolicy, certificate SAN, SNI và route path.

### Kubernetes topology

Một topology thường gặp:

~~~mermaid
flowchart TB
    subgraph OBS["Namespace observability"]
      Q["Jaeger Query Service"]
      A["ACP agent Deployment"]
      S[("Trace storage")]
      Q --> S
      A -->|"MCP HTTPS"| Q
      Q <-->|"ACP WebSocket"| A
    end
    subgraph EXT["External provider network"]
      P["Model provider API"]
    end
    A -->|"HTTPS inference"| P
    B["Browser / SSO proxy"] --> Q
~~~

Khi agent và Query chạy trong Kubernetes:

- Dùng Service DNS ổn định cho agent_url.
- Chỉ cho Query pod kết nối tới ACP agent port.
- Chỉ cho agent kết nối tới Query MCP endpoint.
- Chỉ cho agent egress tới model provider được phê duyệt.
- Đặt provider key và agent secret trong Kubernetes Secret hoặc secret manager.
- Cấu hình mcp.base_url theo địa chỉ Query mà agent có thể phân giải và truy cập.
- Nếu có nhiều Query replicas, xử lý routing cho turn-scoped MCP endpoint theo phần tiếp theo.

## 11. Turn-scoped MCP endpoint và nhiều Query replicas

Với mỗi chat turn, gateway tạo một MCP endpoint dạng /api/ai/mcp/<id>/. Endpoint này nằm trong memory của tiến trình jaeger-query đang stream chat cho browser.

Khi chỉ có một Query replica, agent thường có thể gọi endpoint qua Query Service. Khi có nhiều replica, request MCP phải đến đúng process sở hữu turn đó. Nếu load balancer gửi request sang replica khác, replica kia không có state của turn và có thể trả lỗi session/route không tồn tại.

Có hai cách xử lý theo kiến trúc:

- Đặt mcp.base_url trỏ tới địa chỉ của đúng Query process/pod sở hữu turn.
- Cấu hình load balancer/proxy route theo path segment turn ID để request quay lại đúng replica.

Tùy chọn stateless của shared MCP endpoint không giải quyết turn-scoped endpoint vì turn route có state riêng. Hãy kiểm tra hướng dẫn của Jaeger release đang dùng trước khi scale Query replicas.

## 12. Health probe và trạng thái panel trong UI

Gateway định kỳ mở connection mới tới agent và gửi initialize. Nếu agent trả lời thành công, Jaeger UI có thể đánh dấu assistant capability sẵn sàng và hiển thị chat panel.

Các tham số:

| Cấu hình | Vai trò |
|---|---|
| health_check_interval | Khoảng thời gian giữa hai lần probe |
| health_check_timeout | Thời gian tối đa cho một probe |
| agent_url | Đích WebSocket agent |
| agent_headers | Header gửi trong probe và các lần dial |

Nếu health probe không thành công, panel Ask Jaeger có thể không xuất hiện. Điều này không nhất thiết có nghĩa Query service hỏng; có thể agent chưa chạy, URL sai hoặc header không hợp lệ.

Probe không có user-specific identity header. Agent cần cho phép initialize health bằng agent-level authentication.

### Kiểm tra trạng thái

Jaeger Query đưa capability của backend vào trang UI. Có thể kiểm tra flag assistant bằng cách đọc cấu hình capability mà trang trả về, nhưng cần tránh ghi response có token hoặc dữ liệu nhạy cảm vào log chia sẻ.

Khi debug, đối chiếu:

- Jaeger Query log về AI health state.
- Agent log nhận initialize.
- HTTP/WebSocket status.
- Header name và secret value được inject.
- DNS và network connectivity.
- Agent process readiness.

## 13. Bảo vệ model provider và agent runtime

Agent thường giữ provider API key và có quyền gọi Jaeger MCP tools. Nếu agent runtime còn có shell, filesystem hoặc các extensions khác, phạm vi ảnh hưởng có thể rộng hơn nhiều so với quyền đọc trace.

Áp dụng least privilege:

- Chạy agent bằng service account riêng.
- Không mount Docker socket hoặc host filesystem nếu không cần.
- Không cấp shell/tool extensions không cần thiết.
- Giới hạn network egress tới provider và Query endpoint.
- Lưu provider key trong secret store, không ghi vào command history hoặc log.
- Xoay vòng API key và agent secret định kỳ.
- Đặt timeout, concurrency và rate limit.
- Giới hạn kích thước prompt và tool result.
- Ghi audit cho người dùng, agent, provider model và tool calls.
- Coi trace attributes/events là dữ liệu không tin cậy; chúng có thể chứa nội dung do người dùng kiểm soát.

### Dữ liệu gửi tới model provider

Khi agent gọi MCP, tool result có thể chứa service name, operation, attributes, events, exception messages và các thông tin nghiệp vụ. Những dữ liệu này có thể được đưa vào prompt gửi tới model provider.

Trước khi chọn provider, xác định:

- Provider có được phép xử lý dữ liệu telemetry của môi trường đó không?
- Dữ liệu có rời khỏi network boundary không?
- Provider lưu prompt/tool output trong bao lâu?
- Có tùy chọn retention/training/data residency phù hợp không?
- Có cần redact attributes nhạy cảm trước khi agent nhận kết quả không?
- Có cần model self-hosted hoặc private endpoint không?

Jaeger không tự quyết định các chính sách này thay cho agent/operator.

## 14. Bảo vệ kết nối giữa các thành phần

Có ba kết nối độc lập cần bảo vệ:

| Đường kết nối | Bảo vệ |
|---|---|
| Browser → Jaeger Query | TLS, SSO/authenticator, authorization và rate limiting |
| Jaeger Query → ACP agent | WSS/TLS khi qua mạng, agent_headers, network restriction |
| Agent → Jaeger MCP | HTTPS/TLS, auth/proxy và mcp.base_url đúng |
| Agent → model provider | HTTPS, provider credential, egress allowlist |
| Agent → tool/runtime khác | Least privilege, tool policy, sandbox và audit |

agent_headers là header Jaeger gửi tới ACP agent. Nó không phải provider API key. Ngược lại, OPENAI_API_KEY hoặc OPENROUTER_API_KEY được agent dùng khi gọi provider, không được tự động chuyển sang Jaeger.

Nếu dùng proxy, proxy phải xóa header identity do client tự gửi rồi chèn header đã xác thực. Không tin X-User, X-Tenant hoặc identity header nếu request chưa đi qua một lớp xác thực đáng tin cậy.

## 15. Truyền identity và tenant context

Một agent có thể cần biết ai là người đặt câu hỏi để áp dụng policy hoặc ghi nhận chi phí. Jaeger Query có thể forward các header được cấu hình qua header_forwarding tới ACP agent.

Ví dụ:

~~~yaml
extensions:
  jaeger_query:
    header_forwarding:
      - http_name: X-Identity-Token
    ai:
      agent_url: ws://goose-agent:17000/acp
      agent_headers:
        X-Secret-Key: ${env:GOOSE_SERVER__SECRET_KEY}
      mcp: {}
~~~

Chỉ forward header mà reverse proxy đã xác thực và tự đặt. Nếu proxy không xóa header cùng tên do client gửi, caller có thể giả mạo identity.

Phân biệt:

- agent_headers: credential tĩnh cho Jaeger → agent.
- header_forwarding: identity header từ request người dùng được chuyển tới agent.
- tenant header: chọn phạm vi tenant nếu multi-tenancy được bật; bản thân header không chứng minh người dùng được phép truy cập tenant đó.
- Mcp-Session-Id: định danh session, không phải credential.

MCP turn-scoped endpoint có thể có giới hạn bảo vệ khác với shared endpoint. Kiểm tra security documentation của đúng Jaeger release và không giả định ai.auth bảo vệ mọi turn-scoped tool request theo cùng cách.

## 16. Quản lý skills và hướng dẫn phân tích

Jaeger có thể cung cấp skills dạng Markdown để hướng dẫn agent cách phân tích trace. Skills giúp chuẩn hóa playbook, ví dụ:

- Cách tìm trace lỗi.
- Cách đọc critical path.
- Cách so sánh span client/server.
- Cách điều tra latency tăng.
- Cách phân tích dependency graph.
- Cách nhận diện retry hoặc timeout.

Skills không thay thế model hoặc agent runtime. Chúng là hướng dẫn mà agent có thể đọc và áp dụng khi sử dụng tools. Operator cần review nội dung skills như code/config: không đưa secret, không thêm lệnh tùy tiện và không cho skill yêu cầu agent vượt quyền.

Nếu dùng custom skills directory, mount read-only và giới hạn nguồn file. Theo dõi phiên bản skill cùng phiên bản agent để giải thích thay đổi hành vi giữa các lần triển khai.

## 17. Kiểm chứng integration end-to-end

Một integration chỉ được xem là hoạt động khi Jaeger gateway kết nối được agent, agent dùng được model provider và gọi được MCP tools.

### Bước 1 — Khởi chạy agent

Cấu hình provider, model hỗ trợ tools, API key và agent authentication. Khởi động ACP server tại endpoint đã chọn. Kiểm tra agent process và log initialize.

### Bước 2 — Cấu hình Jaeger

Đặt agent_url, agent_headers và mcp. Nếu agent chạy ở network namespace khác hoặc Query dùng TLS, cấu hình mcp.base_url.

### Bước 3 — Kiểm tra health probe

Chờ một chu kỳ health check hoặc gọi endpoint kiểm tra theo hướng dẫn. Xác nhận agent trả initialize thành công và UI capability được bật.

### Bước 4 — Gửi câu hỏi yêu cầu telemetry

Ví dụ: “Liệt kê các service đang có trong storage và nêu trace mới nhất của từng service.” Câu hỏi này buộc agent phải dùng discovery/search tools.

### Bước 5 — Xác nhận tool call

Kiểm tra agent log, gateway stream và MCP server log. Phải thấy tools/list và ít nhất một tools/call tương ứng.

### Bước 6 — Đối chiếu kết quả

Lấy một service hoặc Trace ID từ câu trả lời và kiểm tra trực tiếp trong Jaeger Search. Nếu model trả tên service không tồn tại, hãy kiểm tra xem nó có thực sự gọi MCP hay không.

### Bước 7 — Kiểm tra streaming

Xác nhận browser nhận text chunks và tool progress. Một câu trả lời cuối cùng không có stream vẫn có thể hoạt động, nhưng cần kiểm tra timeout và response buffering của proxy.

### Bước 8 — Kiểm tra trace context

Nếu agent hỗ trợ, truyền traceparent/tracestate từ ACP prompt vào MCP calls. Tìm trace chat request trong Jaeger để xác nhận spans của agent được nối vào trace đó.

## 18. Ví dụ request chat không cần browser

Có thể kiểm tra AG-UI gateway trực tiếp bằng HTTP client trong lab:

~~~bash
curl -N -X POST http://127.0.0.1:16686/api/ai/chat \
  -H 'Content-Type: application/json' \
  -d '{
    "threadId": "lab-thread-1",
    "runId": "lab-run-1",
    "messages": [
      {
        "role": "user",
        "content": "List the services available in Jaeger storage."
      }
    ],
    "tools": []
  }'
~~~

Gateway trả stream AG-UI events. Các event có thể gồm RUN_STARTED, TEXT_MESSAGE_START, TEXT_MESSAGE_CONTENT, TOOL_CALL_* frames, TEXT_MESSAGE_END và RUN_FINISHED.

Ví dụ trên chỉ phù hợp endpoint lab không yêu cầu auth. Nếu Query được bảo vệ, gửi credentials/TLS đúng policy. Không chạy curl với token thật trong shell history hoặc paste output chứa secret vào ticket.

## 19. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ask Jaeger panel không xuất hiện | Agent health probe thất bại | Query log, agent initialize, agent_url và agent_headers |
| WebSocket trả 401 | Header thiếu/sai hoặc secret khác nhau | Kiểm tra Jaeger env và agent server secret |
| WebSocket trả 404 | Sai ACP path | Xác minh path agent phục vụ, ví dụ /acp |
| Panel lúc có lúc không | Agent restart hoặc probe timeout | Health interval, timeout và agent readiness |
| Agent trả lời nhưng không có tool call | Thiếu mcp block hoặc model không hỗ trợ tools | tools/list, provider/model capability |
| Agent nói không tìm thấy telemetry dù có trace | MCP endpoint URL sai hoặc agent không gọi tool | mcp.base_url, network và MCP logs |
| Agent cùng host chạy được nhưng container khác lỗi | Dùng localhost sai network namespace | Dùng service DNS và mcp.base_url |
| TLS MCP handshake lỗi | Agent không trust CA hoặc hostname không khớp | CA bundle, SAN, SNI và certificate chain |
| Tool calls trả 404/session not found | Request đi đến Query replica không sở hữu turn | base_url hoặc sticky routing theo turn ID |
| Provider trả 401 | API key không có trong environment của agent | Secret injection và provider config |
| Provider trả model/tool error | Model không hỗ trợ tool calling hoặc adapter sai | Model capability và agent runtime logs |
| Agent dùng tool riêng thay vì Jaeger | MCP server không được quảng bá hoặc tools bị cache | mcp block, initialize capability và tools/list |
| Chat panel ẩn sau khi bật Basic Auth | Authenticator không phù hợp browser flow | Dùng proxy/SSO hoặc authenticator hỗ trợ browser |
| Agent không thấy tenant | Tenant header không được forward hoặc session sai | Proxy header, tenant policy và session lifecycle |
| Chat response bị treo | Provider chậm, tool timeout hoặc proxy buffering | ACP logs, MCP timeout, SSE proxy settings |

### Phân biệt lỗi provider và lỗi Jaeger

- Nếu Jaeger không kết nối được agent, kiểm tra ACP WebSocket và health probe.
- Nếu agent kết nối được nhưng model trả lỗi, kiểm tra provider credentials, quota, model ID và rate limits.
- Nếu model trả lời nhưng không gọi tools, kiểm tra tool calling capability và MCP tools/list.
- Nếu tool call có nhưng không có trace result, kiểm tra MCP URL, Query storage và quyền truy cập.
- Nếu có tool result nhưng browser không hiển thị, kiểm tra AG-UI stream và reverse proxy.

Không đổi provider khi lỗi thực tế là agent_url hoặc MCP routing. Chẩn đoán theo từng đường kết nối sẽ rút ngắn thời gian xử lý.

## 20. Bài thực hành: tự cung cấp agent và model provider

Mục tiêu: chạy một agent ACP riêng, kết nối model provider và cho agent phân tích trace trong Jaeger.

### Giai đoạn A — Chuẩn bị

1. Chọn Jaeger v2 release có AI Assistant.
2. Chọn agent runtime hỗ trợ ACP WebSocket.
3. Chọn provider và model hỗ trợ tool calling.
4. Tạo provider API key trong secret store.
5. Tạo agent access secret riêng.
6. Chuẩn bị một trace synthetic có service name và Trace ID biết trước.

### Giai đoạn B — Chạy agent

1. Cấu hình provider name và model ID trong agent runtime.
2. Inject provider key bằng environment/secret manager.
3. Bật authentication cho ACP server.
4. Bind ACP listener vào loopback hoặc private interface.
5. Khởi động agent và xác nhận initialize hoạt động.

### Giai đoạn C — Kết nối Jaeger

1. Cấu hình agent_url trỏ đến ACP WebSocket.
2. Đặt agent_headers chứa agent secret.
3. Bật mcp block.
4. Nếu agent ở network khác, đặt mcp.base_url.
5. Restart/reload theo cơ chế deployment.
6. Chờ health probe chuyển healthy.

### Giai đoạn D — Truy vấn trace

1. Mở Ask Jaeger.
2. Hỏi service list hoặc tìm trace synthetic.
3. Xác nhận agent gọi MCP tools.
4. Yêu cầu agent mô tả critical path.
5. Đối chiếu Trace ID và span details trong UI.
6. Kiểm tra agent không bịa service hoặc trace không có trong storage.

### Giai đoạn E — Kiểm tra failure

1. Dừng agent và xác nhận panel biến mất hoặc health state unhealthy.
2. Khôi phục agent và xác nhận panel trở lại.
3. Thử agent secret sai và quan sát 401.
4. Thử model không có tool calling trong lab và nhận diện việc agent không gọi MCP.
5. Thử MCP base URL sai và quan sát lỗi tool connection.
6. Xoay provider key và agent secret theo quy trình secret management.

Kết quả mong đợi: agent dùng provider đã chọn, nhận tools từ Jaeger, tìm trace thật và trả lời dựa trên dữ liệu đã truy vấn.

## 21. Checklist production

- [ ] Jaeger Query gateway và ACP agent có ownership vận hành rõ ràng.
- [ ] Agent runtime được chọn và có hỗ trợ ACP WebSocket.
- [ ] Model provider và model ID được xác minh hỗ trợ tool calling.
- [ ] Provider API key chỉ nằm trong secret store/environment của agent.
- [ ] Agent access secret tách biệt với provider key.
- [ ] Jaeger agent_url trỏ đúng ACP path.
- [ ] agent_headers được cấu hình và redacted trong log.
- [ ] mcp block được bật nếu agent cần Jaeger tools.
- [ ] mcp.base_url được cấu hình cho agent remote/TLS/proxy.
- [ ] Health probe interval/timeout phù hợp startup và latency.
- [ ] Turn-scoped MCP routing hoạt động với số Query replicas hiện tại.
- [ ] Agent không phụ thuộc filesystem/terminal capability mà gateway không quảng bá.
- [ ] Agent tool loop, concurrency, timeout và token usage có giới hạn.
- [ ] Provider network egress và data processing policy đã được duyệt.
- [ ] Query, MCP và ACP được bảo vệ bằng TLS/auth phù hợp.
- [ ] Agent chạy với quyền hệ điều hành tối thiểu.
- [ ] Trace attributes/events nhạy cảm được lọc hoặc redact theo policy.
- [ ] Identity và tenant headers chỉ được forward từ proxy đáng tin cậy.
- [ ] Session không được chia sẻ giữa user/tenant.
- [ ] Có log/metric cho health probe, ACP, MCP và provider errors.
- [ ] Có test chứng minh agent gọi Jaeger tools và kết quả khớp trace thật.
- [ ] Có quy trình xoay vòng provider key và agent secret.
- [ ] Có fallback vận hành khi agent hoặc provider unavailable.

## Kết luận

AI Assistant của Jaeger v2 là gateway cho agent do operator tự cung cấp. Jaeger nhận chat qua AG-UI, kết nối agent qua ACP và cấp telemetry tools qua MCP; agent mới là thành phần gọi model provider và quản lý tool loop. Vì vậy, provider, model và API key được cấu hình trong agent runtime, còn Jaeger chỉ cần địa chỉ ACP, headers kết nối và MCP settings. Muốn triển khai đáng tin cậy, hãy xác minh model hỗ trợ tool calling, kiểm tra health probe và turn-scoped MCP routing, bảo vệ riêng từng đường kết nối, rồi đối chiếu câu trả lời với Trace ID và span thực tế trong storage.

## Tài liệu tham khảo

- [Jaeger v2.23 — AI Assistant](https://www.jaegertracing.io/docs/2.23/ai/assistant/)
- [Jaeger v2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/)
- [Jaeger v2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/)
- [Jaeger v2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Agent Client Protocol — Specification](https://agentclientprotocol.com/)
- [AG-UI — Agent User Interaction Protocol](https://docs.ag-ui.com/)
- [Model Context Protocol — Specification](https://modelcontextprotocol.io/specification)
- [Goose — ACP Agent](https://block.github.io/goose/)
