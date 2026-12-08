# Điều kiện phiên bản và cấu hình bật các bề mặt AI

Bài học này thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: tìm hiểu Jaeger v2 như backend truy vết phân tán, tiếp nhận trace qua OpenTelemetry/OTLP, quản lý pipeline xử lý, lưu trữ và truy vấn. Jaeger v2 có thể cung cấp dữ liệu trace cho AI client qua Model Context Protocol (MCP), đồng thời có thể hiển thị AI Assistant trong giao diện Jaeger. Các bề mặt này dùng chung query service nhưng có điều kiện phiên bản, cấu hình và yêu cầu bảo mật khác nhau.

Mục tiêu của bài là xác định đúng phiên bản Jaeger, chọn bề mặt cần bật, cấu hình MCP hoặc AI Assistant, thêm playbook nếu cần và xác minh endpoint hoạt động mà không vô tình mở dữ liệu trace cho người dùng hoặc agent không được phép.

## 1. Phân biệt các bề mặt AI trong Jaeger

Jaeger không nhúng sẵn một mô hình ngôn ngữ hoặc một AI agent. Jaeger cung cấp query tools và gateway để kết nối với agent do người vận hành chọn. Có ba thành phần liên quan:

| Bề mặt | Vai trò | Thành phần cần có |
|---|---|---|
| MCP Server | Cung cấp công cụ tìm trace, xem cấu trúc trace, critical path và chi tiết span cho MCP client | Jaeger Query extension và MCP client hỗ trợ Streamable HTTP |
| AI Assistant | Cho phép người dùng hỏi về trace từ UI hoặc AG-UI client khác; Jaeger chuyển yêu cầu đến agent bên ngoài | MCP tools, AI gateway của Jaeger và agent hỗ trợ Agent Client Protocol (ACP) qua WebSocket |
| Custom Skills | Cung cấp playbook Markdown hướng dẫn agent phân tích một tình huống cụ thể | MCP Server, công cụ read_skill và thư mục skills được cấu hình |

MCP Server có thể hoạt động độc lập mà không cần AI Assistant. Assistant cần agent bên ngoài; agent đó có model provider và quyền gọi tool. Custom Skills là phần bổ sung cho agent, không phải một model hoặc một dịch vụ AI riêng.

~~~mermaid
flowchart TD
    USER["Người dùng / MCP client"]
    UI["Jaeger UI: Ask Jaeger"]
    MCPCLIENT["MCP client: IDE hoặc coding agent"]
    QUERY["jaeger_query extension"]
    MCP["MCP endpoint<br/>/api/ai/mcp/"]
    CHAT["AI gateway<br/>/api/ai/chat"]
    AGENT["ACP agent do operator vận hành"]
    SKILL["Custom Skills<br/>read_skill"]
    STORAGE[("Trace storage")]

    USER --> UI
    UI --> CHAT
    MCPCLIENT --> MCP
    CHAT -->|"ACP qua WebSocket"| AGENT
    AGENT -->|"MCP tool calls"| MCP
    MCP --> QUERY
    QUERY --> STORAGE
    MCP --> SKILL
~~~

Cả MCP và Assistant đều truy vấn cùng dữ liệu mà Jaeger UI và Query API sử dụng. Công cụ được thiết kế để agent đi từ tổng quan đến chi tiết: tìm trace phù hợp, xem cấu trúc và critical path, rồi mới đọc attributes, events hoặc lỗi của một số span đáng chú ý. Cách này giảm lượng dữ liệu không cần thiết đưa vào context của mô hình.

## 2. Điều kiện phiên bản và thay đổi cấu hình

Cần pin phiên bản image Jaeger trước khi dùng các trường cấu hình AI. Các bản phát hành đã thay đổi cách khai báo MCP và bổ sung dần tùy chọn transport, authentication.

| Phiên bản | Thay đổi liên quan | Ý nghĩa khi triển khai |
|---|---|---|
| Jaeger v2.20 | Extension jaeger_mcp được hợp nhất vào jaeger_query; AI gateway và endpoint MCP theo phiên được phát triển ở trạng thái experimental | MCP được phục vụ cùng query service; không dựa vào mô hình extension/port riêng cũ |
| Jaeger v2.21 | Cấu hình boolean ai.enable_mcp được thay bằng block tùy chọn ai.mcp | Dùng cấu hình block ai.mcp cho schema mới; kiểm tra và chuyển đổi file cấu hình cũ |
| Jaeger v2.23 | Bổ sung tùy chọn ai.mcp.streamable_http và cơ chế ai.auth | Dùng v2.23+ nếu cần các tùy chọn transport mới hoặc giới hạn riêng người dùng AI |

Trong Jaeger v2.20, release notes ghi nhận việc hợp nhất MCP extension vào Query extension và các phần tích hợp AI vẫn được liệt kê là experimental. Từ v2.21, cấu hình ai.enable_mcp không còn là dạng hiện hành; block ai.mcp biểu đạt việc bật MCP. Tài liệu v2.23 quy định các tùy chọn streamable_http và ai.auth cần Jaeger 2.23 trở lên.

Đối với triển khai mới, nên dùng tài liệu khớp chính xác với tag image đang chạy. Không lấy ví dụ từ nhánh 2.dev hoặc tài liệu phiên bản mới hơn rồi chép vào image cũ. Nếu dùng Helm Chart hoặc manifest Kubernetes, hãy pin cả Jaeger image và chart version, sau đó kiểm tra config được mount vào đúng container.

### 2.1. Điều kiện nền tảng

Trước khi bật AI/MCP, xác nhận:

- Jaeger chạy phiên bản v2 có tích hợp MCP trong jaeger_query; ví dụ cấu hình trong bài dùng schema Jaeger 2.23.
- Query HTTP listener được bật và có thể truy cập từ MCP client hoặc agent.
- Query service kết nối được với storage và có quyền đọc trace.
- MCP client hỗ trợ Streamable HTTP.
- Nếu bật AI Assistant, agent bên ngoài phải hỗ trợ ACP qua WebSocket và có model provider hỗ trợ tool calling.
- Nếu dùng custom skills, thư mục skills phải được mount vào query server và có file SKILL.md đọc được.

MCP endpoint dùng chung query HTTP listener, mặc định là cổng 16686. Nó không mở một cổng MCP riêng. Nếu Jaeger được triển khai sau reverse proxy hoặc có base_path, URL MCP phải chứa base_path tương ứng.

## 3. Bật MCP Server mà không bật AI Assistant

Đây là cấu hình phù hợp khi muốn kết nối IDE, coding agent hoặc MCP client khác trực tiếp đến dữ liệu trace. MCP client có thể gọi các công cụ Jaeger để tìm service, span name, trace, dependency, topology và critical path.

Cấu hình trong file Jaeger:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp: {}
~~~

Block mcp rỗng đã đủ để bật MCP endpoint. Trường agent_url được đặt thành chuỗi rỗng để tắt AI Assistant. Điều này quan trọng vì ai block có thể kế thừa giá trị agent_url mặc định của Jaeger; nếu chỉ thêm mcp mà không đặt agent_url rỗng, query service có thể đăng ký chat gateway và thử health check đến địa chỉ agent mặc định.

Endpoint MCP có dạng:

~~~text
http://<jaeger-host>:16686/api/ai/mcp/
~~~

Nếu cấu hình base_path là /jaeger, URL sẽ là:

~~~text
http://<jaeger-host>:16686/jaeger/api/ai/mcp/
~~~

MCP dùng Streamable HTTP trên query listener. Client cần chấp nhận các kiểu phản hồi transport được Jaeger hỗ trợ và gửi credential cần thiết trong request header nếu deployment được bảo vệ bởi proxy hoặc authenticator.

### 3.1. Tắt các bề mặt AI

Với file cấu hình riêng, bỏ block mcp để tắt MCP. Nếu không còn MCP hoặc Assistant, bỏ toàn bộ block ai. Một ai block phải có ít nhất một trong hai bề mặt: MCP hoặc AI Assistant.

Với cấu hình all-in-one nhúng trong binary, Jaeger đã bật MCP trong cấu hình mặc định. Có thể tắt cả AI surfaces bằng command-line override:

~~~bash
jaeger --set extensions.jaeger_query.ai.enabled=false
~~~

Không nhầm trạng thái mặc định của embedded all-in-one với một file cấu hình tự viết. Tài liệu Jaeger mô tả các AI surfaces là tắt cho đến khi ai block được cấu hình; embedded all-in-one là trường hợp đã khai báo MCP sẵn.

## 4. Bật AI Assistant bằng agent bên ngoài

AI Assistant là mô hình bring-your-own-agent. Jaeger nhận chat request qua AG-UI, mở kết nối ACP WebSocket đến agent do operator vận hành và cung cấp Jaeger MCP tools cho agent trong lượt chat đó.

Jaeger không đóng gói model, không chọn model provider và không lưu model API key. Operator phải triển khai agent, cấu hình model provider, bảo vệ credential và bảo đảm model hỗ trợ tool calling. Nếu model không hỗ trợ tool calling, agent có thể trả lời từ kiến thức sẵn có mà không truy vấn trace.

Ví dụ cấu hình Jaeger trỏ đến ACP agent:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        Authorization: Bearer ${env:MY_AGENT_TOKEN}
      mcp: {}
~~~

Giải thích các trường:

- **agent_url** là WebSocket URL mà Jaeger dùng để kết nối agent. Path và port phải khớp với ACP server thực tế.
- **agent_headers** gửi header trong mỗi lần Jaeger mở kết nối đến agent. Dùng biến môi trường để cung cấp token, tránh ghi credential trực tiếp vào file.
- **mcp: {}** bật Jaeger tools mà agent sẽ gọi. Nếu thiếu block này, agent có thể chạy nhưng không được cung cấp telemetry tools của Jaeger.
- Agent cần trả lời ACP initialize để health check thành công. Jaeger UI chỉ hiển thị panel chat khi health probe của agent thành công.

Địa chỉ mặc định của agent là ws://localhost:16688. Khi thêm ai block mà không đặt agent_url, Jaeger có thể dùng giá trị mặc định này. Trong môi trường MCP-only, đặt agent_url rỗng như phần trước để không tạo phụ thuộc vào agent.

### 4.1. Agent chạy ở host hoặc network khác

Khi agent và Jaeger không cùng network namespace, agent cần biết URL MCP mà nó có thể truy cập. Cấu hình ai.mcp.base_url bằng scheme và authority của query listener:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://ai-agent.observability.svc.cluster.local:17000/acp
      agent_headers:
        Authorization: Bearer ${env:MY_AGENT_TOKEN}
      mcp:
        base_url: https://jaeger.example.com:16686
~~~

base_url chỉ chứa scheme, hostname và port. Jaeger tự nối base_path và đường dẫn MCP; không thêm /api/ai/mcp/ vào giá trị này. Cần đặt base_url khi Jaeger có TLS, đứng sau proxy, agent chạy trong container khác hoặc ở mạng khác mà Jaeger không thể tự suy ra địa chỉ MCP.

agent_headers xác thực kết nối outbound từ Jaeger đến agent. Nó không tự xác thực các request inbound của agent đến MCP endpoint. Hãy cấu hình credential và CA trust riêng ở MCP client của agent.

### 4.2. Health check và trạng thái panel chat

Jaeger định kỳ gửi ACP initialize đến agent để kiểm tra khả năng phục vụ. Hai tham số liên quan:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ws://ai-agent.observability.svc.cluster.local:17000/acp
      health_check_interval: 30s
      health_check_timeout: 2s
      mcp: {}
~~~

Giá trị mặc định của health_check_interval là 30 giây và health_check_timeout là 2 giây. Đặt interval bằng 0 sẽ tắt probe; khi đó panel chat không được hiển thị. Nếu panel Ask Jaeger biến mất, hãy kiểm tra trạng thái health probe, log jaeger-query, DNS, WebSocket path, token và phản hồi ACP initialize trước khi sửa cấu hình UI.

## 5. Bật Custom Skills

Custom Skills là các playbook Markdown mà agent đọc qua công cụ read_skill trước khi phân tích một tình huống. Jaeger đã tích hợp một số skill; operator có thể bổ sung skill theo quy trình điều tra của tổ chức.

Khai báo thư mục trên filesystem của query server:

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp:
        skills_dir: /etc/jaeger/skills
~~~

Thư mục phải có file SKILL.md ở gốc, đóng vai trò mục lục. Ví dụ:

~~~text
/etc/jaeger/skills/
  SKILL.md
  slow-checkout/
    SKILL.md
  database-retry/
    SKILL.md
~~~

Jaeger phục vụ nội dung tùy chỉnh dưới prefix custom/. Agent đọc custom/SKILL.md trước, sau đó đi theo link đến skill phù hợp. Thư mục được đọc trực tiếp khi agent gọi read_skill, vì vậy thay đổi file có hiệu lực ở lần đọc tiếp theo. Jaeger kiểm tra thư mục khi khởi động và từ chối khởi động nếu path không tồn tại hoặc không có SKILL.md đọc được.

Thư mục skills là một phần của bề mặt cấu hình đáng tin cậy. Người có quyền ghi vào thư mục này có thể ảnh hưởng đến cách agent điều tra trace. Chỉ cấp quyền ghi cho nhóm quản trị Jaeger hoặc tài khoản dịch vụ được kiểm soát; không mount từ thư mục mà workload ứng dụng có thể tùy ý sửa.

Một skill tốt nên mô tả tình huống áp dụng, quy trình đo/đối chiếu và các trường hợp dễ kết luận sai. Skill không phải policy enforcement và không phải sandbox. Front matter như allowed-tools chỉ là thông tin mô tả; Jaeger phục vụ Markdown và không thực thi trường đó như cơ chế giới hạn quyền tool.

## 6. Tùy chọn Streamable HTTP và điều kiện v2.23+

Các tùy chọn transport nằm dưới ai.mcp.streamable_http. Theo tài liệu Jaeger, nhóm cấu hình này yêu cầu phiên bản 2.23 trở lên.

~~~yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp:
        streamable_http:
          stateless: true
          json_response: true
          disable_localhost_protection: false
~~~

Các trường:

- **stateless:** xử lý mỗi request độc lập, không giữ session trong bộ nhớ của một replica. Dùng khi có nhiều jaeger-query replica sau load balancer nhưng không có session affinity. Nếu để mặc định stateful, các request tiếp theo phải quay lại replica đã tạo session.
- **json_response:** trả response POST dưới dạng application/json thay vì text/event-stream. MCP client phải hỗ trợ các dạng phản hồi mà endpoint cung cấp.
- **disable_localhost_protection:** tắt guard chống DNS rebinding trong tình huống proxy hoặc sidecar buộc phải gọi upstream qua loopback nhưng không thể sửa Host header. Chỉ bật khi đã hiểu luồng proxy và có biện pháp bảo vệ tương ứng.

Khi chạy nhiều replica, endpoint MCP mặc định giữ session trong bộ nhớ của tiến trình xử lý initialize. Load balancer không có sticky session có thể chuyển request tiếp theo sang replica khác và nhận lỗi session not found. Nếu chọn stateless, từng request không phụ thuộc session trước; công cụ Jaeger vốn không giữ state giữa các lần gọi nên phù hợp với chế độ này.

Không bật disable_localhost_protection chỉ để xử lý lỗi 403 một cách máy móc. Trước tiên kiểm tra reverse proxy có đang gọi upstream bằng 127.0.0.1 và giữ Host công khai hay không. Nếu có thể, cấu hình proxy ghi đè Host thành địa chỉ upstream. Chỉ tắt guard khi proxy không thể sửa header và đường truy cập đã được giới hạn an toàn.

## 7. Bảo vệ AI endpoints và dữ liệu trace

MCP tools chủ yếu là công cụ đọc, nhưng đọc trace cũng có thể tiết lộ thông tin nhạy cảm. Span có thể chứa user ID, URL, query, exception, thông tin giao dịch hoặc dữ liệu được ứng dụng ghi nhầm vào attributes. Vì vậy, không xem read-only là đồng nghĩa với an toàn khi công bố endpoint.

Query HTTP listener mặc định có thể lắng nghe trên mọi interface mà không có TLS hoặc authenticator. MCP endpoint và AI chat endpoint dùng chung query HTTP listener. Trước khi cho agent từ xa truy cập:

- Bật TLS ở query server hoặc reverse proxy.
- Yêu cầu authentication; giới hạn mạng để client không thể bỏ qua proxy.
- Chỉ cấp quyền đến dữ liệu trace mà agent và người dùng cần.
- Quản lý token bằng secret store hoặc biến môi trường, luân chuyển credential và không ghi token vào log.
- Nếu dùng multi-tenancy, yêu cầu tenant header đúng và xác thực quyền tenant ở proxy hoặc query authorization layer.
- Giới hạn quyền đọc và quyền sửa thư mục custom skills.
- Kiểm tra query gRPC listener riêng; bảo vệ bằng TLS/auth hoặc chỉ bind vào mạng riêng.

### 7.1. Dùng ai.auth để giới hạn riêng bề mặt AI

Jaeger 2.23 trở lên hỗ trợ ai.auth để áp dụng authenticator riêng cho MCP endpoint, chat endpoint và cờ hiển thị panel chat. Cơ chế này hữu ích khi người dùng có thể xem Jaeger UI thông thường nhưng chỉ một nhóm được phép dùng AI tools.

Ví dụ với basic auth authenticator:

~~~yaml
extensions:
  basicauth/ai:
    htpasswd:
      file: /etc/jaeger/ai.htpasswd

  jaeger_query:
    ai:
      mcp: {}
      auth:
        authenticator: basicauth/ai

service:
  extensions: [basicauth/ai, jaeger_storage, jaeger_query]
~~~

ai.auth chỉ bảo vệ các AI surfaces được tài liệu mô tả. Nếu dùng http.auth ở query listener, toàn bộ query HTTP surface như UI, API và MCP sẽ bị bảo vệ cùng nhau. Basic authentication phải đi qua TLS để không truyền mật khẩu dạng rõ trên mạng.

Lưu ý: endpoint MCP theo phiên mà AI Assistant tạo cho một lượt chat có quy tắc định tuyến và truyền danh tính riêng. Không giả định ai.auth tự động bảo vệ mọi endpoint theo phiên. Hãy cấu hình proxy, identity forwarding và query authorization theo tài liệu bảo mật của phiên bản đang chạy.

### 7.2. Phân biệt xác thực và phân quyền dữ liệu

Authentication trả lời ai đang gọi endpoint. Authorization quyết định caller được đọc trace nào. Tenant header chỉ chọn tenant; bản thân header không chứng minh người gửi được quyền truy cập tenant đó. Khi cần cách ly dữ liệu theo nhóm, hãy áp dụng query interceptor hoặc authorization layer kiểm tra danh tính và tenant trên từng truy vấn.

Với AI Assistant, agent có thể gọi nhiều tool trong một lượt chat. Cần biết credential nào được gửi đến agent, agent có giữ lại lịch sử hoặc telemetry ngoài Jaeger không, và model provider xử lý dữ liệu ở đâu. Đưa agent vào cùng vùng tin cậy với dữ liệu trace hoặc áp dụng chính sách bảo vệ dữ liệu tương đương.

## 8. Xác minh MCP endpoint

Sau khi triển khai cấu hình, xác nhận MCP endpoint hoạt động qua query listener. Ví dụ initialize request theo tài liệu Jaeger 2.23:

~~~bash
curl --include \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"deployment-check","version":"1.0"}}}' \
  http://localhost:16686/api/ai/mcp/
~~~

Một endpoint hoạt động trả HTTP 200 và header Mcp-Session-Id trong chế độ stateful. Nếu đã tắt MCP, cùng request sẽ trả HTTP 404 trong khi UI và Query API vẫn có thể hoạt động.

Tiếp theo, kết nối MCP client và gọi tools/list. Đây là danh mục chính thức các tool mà server đang cung cấp; không nên hard-code tool list dựa trên một phiên bản tài liệu cũ. Thử một luồng điều tra nhỏ:

1. Liệt kê service và span name.
2. Tìm trace theo service, thời gian hoặc điều kiện lỗi.
3. Lấy cấu trúc trace và critical path.
4. Đọc chi tiết một số span có dấu hiệu bất thường.
5. Nếu có custom skills, gọi read_skill với custom/SKILL.md để xác nhận thư mục đã mount.

Khi dùng TLS hoặc basic auth, thêm CA certificate và credential theo cấu hình của deployment. MCP endpoint không gửi challenge để client tự khám phá OAuth flow; MCP client phải được cấu hình header xác thực trước.

## 9. Xác minh AI Assistant

Với Assistant, xác minh theo thứ tự từ agent đến UI:

1. Khởi động ACP agent và xác nhận nó lắng nghe đúng WebSocket path.
2. Kiểm tra model provider và API credential nằm trong môi trường của agent.
3. Kiểm tra model có khả năng tool calling.
4. Khởi động Jaeger với agent_url, agent_headers và mcp block.
5. Xác nhận ACP initialize health check thành công.
6. Mở Jaeger UI và kiểm tra panel Ask Jaeger xuất hiện.
7. Gửi câu hỏi cần truy vấn telemetry, ví dụ yêu cầu liệt kê service đang có trace.
8. Xác nhận agent gọi Jaeger MCP tools và trả kết quả dựa trên dữ liệu thực.

Nếu agent chạy ngoài host Jaeger hoặc Jaeger dùng TLS, cấu hình ai.mcp.base_url đúng scheme/authority mà agent truy cập được. Nếu agent không gọi Jaeger tools, kiểm tra mcp block và base_url. Nếu panel chat không xuất hiện, xem log jaeger-query và trạng thái health probe thay vì chỉ kiểm tra frontend.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Cấu hình từ chối ai.enable_mcp | Đang dùng schema mới sau khi config được thay bằng block ai.mcp | Dùng optional ai.mcp block theo phiên bản Jaeger |
| MCP endpoint trả 404 | MCP block chưa được bật hoặc query route không được đăng ký | Kiểm tra ai.mcp, query listener và base_path |
| MCP client nhận 404 session not found | Session stateful được tạo ở replica khác | Bật stateless hoặc cấu hình sticky session |
| MCP client bị 403 invalid Host header | Proxy gọi upstream qua loopback nhưng giữ Host công khai | Sửa Host ở proxy; chỉ tắt guard khi không thể sửa và đã giới hạn truy cập |
| Assistant panel không xuất hiện | ACP agent không reachable hoặc health probe thất bại | Kiểm tra agent_url, WebSocket path, agent_headers và ACP initialize |
| Agent trả lời nhưng không dùng trace | Thiếu mcp block hoặc model không hỗ trợ tool calling | Kiểm tra mcp, agent capabilities và model provider |
| Agent không kết nối được MCP khi chạy ở container khác | Jaeger không suy ra đúng URL hoặc base_path | Cấu hình ai.mcp.base_url bằng scheme và authority mà agent truy cập |
| Jaeger không khởi động khi thêm skills_dir | Thư mục không tồn tại hoặc thiếu SKILL.md | Kiểm tra volume mount, quyền đọc và file index |
| Người dùng ngoài nhóm vẫn gọi AI endpoint | Chỉ ẩn panel UI mà không bảo vệ API | Cấu hình ai.auth hoặc proxy authentication cho request endpoint |
| MCP đọc được dữ liệu ngoài tenant dự kiến | Tenant header bị coi nhầm là authorization | Kiểm tra identity, tenant allowlist và query authorization |

## 11. Ma trận lựa chọn cấu hình

| Nhu cầu | Cấu hình |
|---|---|
| Chỉ cho MCP client truy vấn trace | ai.agent_url: "" và ai.mcp: {} |
| MCP cùng AI Assistant | ai.agent_url trỏ ACP agent và ai.mcp: {} |
| Assistant dùng agent ở host/container khác | Thêm ai.mcp.base_url |
| Thêm playbook phân tích nội bộ | Thêm ai.mcp.skills_dir |
| Nhiều query replica, không có sticky session cho MCP | Jaeger 2.23+ và ai.mcp.streamable_http.stateless: true |
| Proxy cần JSON response thay SSE | Jaeger 2.23+ và ai.mcp.streamable_http.json_response: true |
| Proxy loopback không thể sửa Host header | Jaeger 2.23+ và cân nhắc disable_localhost_protection sau khi kiểm tra ranh giới tin cậy |
| Chỉ nhóm người dùng được dùng AI tools | Jaeger 2.23+ và ai.auth với authenticator phù hợp |
| Tắt cả MCP và Assistant | Bỏ ai block; với embedded all-in-one dùng command-line override |

## 12. Checklist triển khai

- [ ] Đã xác nhận Jaeger image version và dùng tài liệu đúng phiên bản.
- [ ] Đã chuyển config cũ ai.enable_mcp sang ai.mcp khi cần.
- [ ] Đã chọn rõ MCP-only hay cả AI Assistant.
- [ ] Nếu chỉ bật MCP, agent_url được đặt thành chuỗi rỗng.
- [ ] Nếu bật Assistant, ACP agent, model provider, tool calling và agent_headers đã sẵn sàng.
- [ ] Query listener và base_path được cấu hình đúng.
- [ ] Nếu dùng agent ở mạng khác hoặc TLS, ai.mcp.base_url có scheme/authority phù hợp.
- [ ] Custom skills có SKILL.md, được mount và chỉ nhóm tin cậy có quyền ghi.
- [ ] Tùy chọn streamable_http và ai.auth chỉ được dùng trên Jaeger 2.23+.
- [ ] TLS, authentication, tenant enforcement và authorization đã được kiểm tra.
- [ ] MCP tools/list trả danh mục công cụ mong đợi.
- [ ] AI Assistant health check thành công và panel chỉ hiển thị cho người dùng được phép.
- [ ] Đã thử truy vấn trace bằng MCP client và Assistant trên dữ liệu kiểm thử.
- [ ] Có kế hoạch tắt endpoint, thu hồi token và xử lý khi agent hoặc model provider ngừng hoạt động.

## Tài liệu tham khảo

- [Jaeger 2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/)
- [Jaeger 2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/)
- [Jaeger 2.23 — AI Assistant](https://www.jaegertracing.io/docs/2.23/ai/assistant/)
- [Jaeger 2.23 — Custom Skills](https://www.jaegertracing.io/docs/2.23/ai/skills/)
- [Jaeger 2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger — Release v2.21.0](https://github.com/jaegertracing/jaeger/releases/tag/v2.21.0)
- [Jaeger — Release v2.20.0](https://github.com/jaegertracing/jaeger/releases/tag/v2.20.0)
- [Jaeger — Release v2.23.0](https://github.com/jaegertracing/jaeger/releases/tag/v2.23.0)