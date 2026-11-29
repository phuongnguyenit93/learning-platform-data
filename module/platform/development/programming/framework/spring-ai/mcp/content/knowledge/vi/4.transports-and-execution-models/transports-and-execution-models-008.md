# Đánh giá transport theo bảo mật, mạng, độ trễ và vận hành

Trong chương **Lựa chọn transport và mô hình thực thi** của **SPRING_AI_MCP**, chúng ta đánh giá cách triển khai **Model Context Protocol (MCP)** trong Spring AI theo bốn góc độ quyết định: **bảo mật, điều kiện mạng, độ trễ và vận hành**. MCP cung cấp hợp đồng chung cho **tools**, **resources** và **prompts**; transport quyết định cách MCP Client trao đổi thông điệp với MCP Server. Cùng một công cụ tra cứu đơn hàng có thể được cung cấp qua tiến trình `stdio` trên máy host hoặc qua dịch vụ Streamable HTTP chạy trong cụm máy chủ, nhưng rủi ro, chi phí và cách quan sát lỗi khác nhau.

Bài học tập trung vào việc **ra quyết định có căn cứ**: chọn transport phù hợp với ranh giới tin cậy và mô hình triển khai, gắn MCP Client với `ChatClient` một cách có kiểm soát, ước lượng ảnh hưởng lên thời gian phản hồi, và kiểm thử các tình huống lỗi khi mô hình gọi công cụ. Không có transport nào mặc nhiên phù hợp với mọi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **MCP transport**, **mô hình thực thi đồng bộ/bất đồng bộ** và **thời gian chạy của mô hình AI**.
2. So sánh `stdio`, **Streamable HTTP** và HTTP+SSE cũ về bảo mật, mạng, hiệu năng, khả năng mở rộng và hỗ trợ vận hành.
3. Xác định ranh giới xác thực, phân quyền, cô lập tiến trình và quản lý thông tin kết nối cho từng lựa chọn.
4. Ước lượng độ trễ đầu cuối của một lượt gọi `ChatClient` có dùng MCP tool.
5. Lập tiêu chí lựa chọn transport cho trợ lý desktop, ứng dụng nội bộ và dịch vụ nhiều người dùng.
6. Cấu hình MCP Client Spring AI cho hai hình thức thường dùng và thiết kế kế hoạch kiểm thử thực tế.
7. Nhận biết lỗi kết nối, timeout, mất phiên, gọi lặp và trường hợp mô hình không nhận được kết quả tool hợp lệ.

## 2. Đặt đúng vị trí của transport trong kiến trúc

Một host Spring AI có thể đồng thời duy trì **hai kết nối hoàn toàn khác nhau**:

- `ChatClient` giao tiếp với **ChatModel** của provider (hoặc mô hình nội bộ) để tạo thông điệp và yêu cầu gọi công cụ.
- **MCP Client** giao tiếp với **MCP Server** để khám phá công cụ, tài nguyên, mẫu prompt và thực hiện các lời gọi MCP.

`stdio` và Streamable HTTP chủ yếu quyết định **đường truyền giữa MCP Client và MCP Server**. Chúng không phải cách thay đổi giao thức API của model provider, và cũng không tự tạo quyền cho LLM truy cập dữ liệu.

```mermaid
flowchart LR
    U[Người dùng] --> A[Spring AI Host]
    A --> C[ChatClient]
    C <-->|API nhà cung cấp model| M[ChatModel]
    A --> MC[MCP Client]
    MC <-->|Transport MCP| S[MCP Server]
    S --> T[Tool / Resource / Prompt]
    S --> D[(Hệ thống nghiệp vụ)]
```

Ví dụ người dùng hỏi: “Đơn DH-1001 đang ở đâu?”. Model có thể đề nghị gọi `lookup_order`; Spring AI chuyển tool callback sang MCP Client; server thực thi truy vấn và trả kết quả; `ChatClient` đưa kết quả vào lượt hội thoại. Một lần yêu cầu này có thể chứa **nhiều lượt giao tiếp model** và **một hoặc nhiều lượt MCP**.

### Transport khác execution model ở điểm nào?

| Khía cạnh | Ý nghĩa | Ví dụ |
|---|---|---|
| **Transport** | Cách truyền thông điệp MCP và quản lý kết nối | `stdio`, Streamable HTTP |
| **Execution model** | Cách chương trình xử lý lời gọi và chờ kết quả | Đồng bộ `SYNC`, bất đồng bộ `ASYNC`, tác vụ chạy song song |
| **Tool semantics** | Ý nghĩa nghiệp vụ và tác dụng của công cụ | `lookup_order` chỉ đọc; `cancel_order` thay đổi dữ liệu |
| **Model interaction** | Cách mô hình ra quyết định gọi tool và sử dụng kết quả | `ChatClient` + tool callback |
| **Deployment topology** | Các thành phần chạy cùng máy hay trên mạng | Child process, container riêng, cluster |

Một MCP Client đồng bộ **có thể** dùng HTTP, và một client bất đồng bộ **có thể** giao tiếp với server cục bộ. Đồng bộ/bất đồng bộ **không phải hai transport**. HTTP streaming cũng không đồng nghĩa tool nghiệp vụ tự chạy song song.

## 3. Ba lựa chọn cần đánh giá

### 3.1. stdio: MCP Server chạy như tiến trình cục bộ

Với `stdio`, host thường **khởi chạy tiến trình con** và trao đổi thông điệp MCP qua **stdin/stdout**. Tương tác không cần một HTTP listener riêng cho chính kết nối MCP này.

```mermaid
flowchart LR
    subgraph HostMachine [Một máy chạy host]
      H[Spring AI Host] --> C[MCP Client]
      C -->|stdin: JSON-RPC| P[Child process MCP Server]
      P -->|stdout: JSON-RPC| C
      P -->|stderr: log| L[Hệ thống log]
    end
```

Điểm phù hợp:

- Công cụ chạy gần ứng dụng desktop, IDE, môi trường thử nghiệm hoặc một host dịch vụ đơn lẻ.
- Host có quyền kiểm soát cách khởi chạy, phiên bản executable, biến môi trường và vòng đời tiến trình.
- Muốn giảm phụ thuộc mạng cho phần giao tiếp host ↔ server.

Điểm cần chú ý:

- **stdout dành riêng cho giao thức**; banner, `System.out.println` hoặc log ứng dụng có thể phá vỡ luồng MCP. Log qua stderr hoặc cơ chế log phù hợp.
- Child process có **quyền của tài khoản hệ điều hành** mà nó chạy dưới đó; một server không đáng tin có thể truy cập file, biến môi trường và mạng trong phạm vi quyền của tiến trình.
- Trên hệ thống nhiều replica, mỗi replica host có thể phải khởi chạy server riêng, gây tăng CPU/RAM và chi phí quản lý vòng đời.
- Mất tiến trình, lỗi executable, sai thư mục làm việc hoặc runtime không tương thích khiến MCP Client bị ngắt ngay cả khi `ChatModel` vẫn hoạt động.

**Không nên hiểu “cục bộ” là tự động an toàn.** Việc cài một executable từ nguồn không đáng tin rồi cho chạy bằng quyền host có thể nguy hiểm hơn một dịch vụ HTTP được giới hạn quyền.

### 3.2. Streamable HTTP: MCP Server cung cấp endpoint mạng

Streamable HTTP cho phép MCP Client giao tiếp với MCP Server qua HTTP. Server có thể trả **JSON** cho một lời gọi hoặc dùng luồng **Server-Sent Events (SSE)** ở những tình huống giao thức hỗ trợ streaming. Client cần hỗ trợ kiểu phản hồi và vòng đời phiên tương ứng với phiên bản MCP đã thương lượng.

```mermaid
flowchart LR
    H1[Spring AI Host A] --> C1[MCP Client]
    H2[Spring AI Host B] --> C2[MCP Client]
    C1 -->|HTTPS| G[Ingress / Gateway]
    C2 -->|HTTPS| G
    G --> S1[MCP Server 1]
    G --> S2[MCP Server 2]
    S1 --> DB[(Dịch vụ nghiệp vụ)]
    S2 --> DB
```

Điểm phù hợp:

- MCP Server dùng chung cho nhiều host/người dùng hoặc cần tách lịch nâng cấp với ứng dụng AI.
- Hạ tầng đã có TLS, gateway, kiểm soát truy cập mạng, tracing, autoscaling và các chính sách triển khai dịch vụ.
- Công cụ cần truy cập nguồn dữ liệu tập trung mà ứng dụng desktop không được phép truy cập trực tiếp.

Điểm cần chú ý:

- Mạng có thể thêm **RTT, lỗi DNS/TLS/proxy, timeout, mất kết nối, giới hạn số kết nối**.
- Cần xác thực và **phân quyền từng lời gọi**; HTTPS chỉ bảo vệ kênh truyền, không tự xác định user nào được phép gọi `cancel_order`.
- Streamable HTTP có thể dùng phiên stateful hoặc cơ chế stateless tùy triển khai; nếu server phát **session ID** và cần giữ trạng thái, load balancer và lưu trữ phiên phải xử lý nhất quán.
- Với streaming, proxy cần hỗ trợ luồng dài và không buffer vô điều kiện; các chính sách timeout và idle connection phải được thử trong môi trường triển khai thực tế.

**Đường dẫn endpoint** (chẳng hạn `/mcp`) phụ thuộc server; không mặc định một URL chung cho mọi implementation.

### 3.3. HTTP+SSE cũ: nhu cầu tương thích ngược

Những tích hợp MCP cũ có thể dùng HTTP+SSE kiểu trước đây, với cách thiết lập kênh sự kiện và gửi message khác Streamable HTTP. **HTTP+SSE cũ và Streamable HTTP không phải hai tên cho cùng một cấu hình.** Hai phía phải cùng hỗ trợ transport đã chọn.

Dùng transport cũ khi hệ thống hiện tại yêu cầu và đã được kiểm thử; với triển khai mới, thường ưu tiên Streamable HTTP nếu SDK và server hỗ trợ. Khi chuyển đổi, kiểm tra endpoint, khởi tạo phiên, stream sự kiện, xác thực, xử lý ngắt kết nối và hỗ trợ phiên bản. Chỉ thay đổi tên property từ `sse` sang `streamable-http` không đủ để bảo đảm tương thích.

### 3.4. Transport tùy biến

MCP có thể được tích hợp qua transport bổ sung nếu **hai phía triển khai và thống nhất** cách truyền. Tuy nhiên, đừng mặc định một MCP Server hỗ trợ WebSocket hoặc gRPC chỉ vì nền tảng ứng dụng có hỗ trợ chúng. Khi không có yêu cầu cụ thể, bắt đầu từ transport mà MCP Java SDK và Spring AI starter của dự án thực sự hỗ trợ.

## 4. Ma trận so sánh ban đầu

| Tiêu chí | `stdio` | Streamable HTTP | HTTP+SSE cũ |
|---|---|---|---|
| Đường truyền | stdin/stdout giữa host và tiến trình server | HTTP/HTTPS tới endpoint server | Kết nối SSE và đường gửi message của transport cũ |
| Phụ thuộc mạng của chính MCP | Thường không cần mạng | Có, trừ khi kết nối loopback | Có |
| Tách biệt tiến trình | Có, cùng máy hoặc môi trường host | Có thể là máy/container/cluster độc lập | Tương tự dịch vụ HTTP |
| Xác thực chính | Ranh giới tiến trình/OS, cấp quyền khởi chạy | Cần bảo vệ endpoint, thông tin xác thực/ủy quyền phù hợp | Phụ thuộc cơ chế transport và server |
| Quy mô nhiều host | Phải vận hành nhiều child process hoặc đóng gói riêng | Có thể dùng dịch vụ chung và autoscaling | Có thể dùng chung nhưng phụ thuộc hỗ trợ cũ |
| Độ trễ truyền | Thường thấp trên cùng máy; vẫn tốn IPC/serialization | Thêm RTT, TLS, gateway và mạng | Thêm RTT và chi phí kênh SSE |
| Quan sát vận hành | Process exit, stderr, host metrics | Request metrics, logs, traces, HTTP health, stream monitoring | Tương tự HTTP và vấn đề riêng của kênh SSE |
| Lỗi nổi bật | Executable không chạy, stdout nhiễu, child process chết | DNS, TLS, proxy, xác thực, session, timeout | Endpoint không tương thích, SSE ngắt, lệch SDK |
| Trường hợp thường hợp lý | Desktop/IDE, tool cục bộ, thử nghiệm | Multi-tenant, dịch vụ tập trung, production qua mạng | Giữ tương thích với triển khai cũ |

Bảng trên là **định hướng**, chưa phải kết luận tuyệt đối. Công cụ nằm trên cùng máy nhưng gọi database ở xa vẫn có thể chậm; còn HTTP qua loopback hoặc kết nối mạng nội bộ ổn định có thể nhanh và dễ vận hành hơn giải pháp spawn nhiều tiến trình.

## 5. Đánh giá bảo mật: trước hết xác định ranh giới tin cậy

Transport quyết định những **đường tấn công và lớp bảo vệ** quan trọng. Với MCP, cần phân biệt **quyền nhìn thấy định nghĩa tool**, **quyền gọi tool** và **quyền truy cập dữ liệu nghiệp vụ**.

### 5.1. Với stdio

1. **Nguồn executable:** chỉ chạy binary/JAR/package đã được quản lý, kiểm chứng và cấp phép. Không nhận lệnh chạy từ văn bản do model tạo.
2. **Quyền OS:** dùng tài khoản có quyền tối thiểu, giới hạn thư mục, thiết bị, biến môi trường và kết nối mạng theo nhu cầu.
3. **Bí mật:** chỉ cấp secret cần cho MCP Server, tránh truyền toàn bộ biến môi trường của host nếu không cần. Không đặt token trên command line nếu có cách cung cấp an toàn hơn.
4. **Luồng log:** giữ stdout sạch cho giao thức; không đẩy nội dung tool có dữ liệu nhạy cảm vào log debug chung.
5. **Cô lập:** với server có mức tin cậy thấp, cân nhắc sandbox, container, quyền hệ điều hành hoặc chạy dưới principal riêng.
6. **Đầu vào và quyền:** kiểm tra tên tool, JSON Schema, user/tenant và quyền tại lớp thực thi; đừng coi việc host sở hữu child process là đã cấp quyền mọi thao tác.

Ví dụ một tool `read_file(path)` chạy qua `stdio` có thể đọc file host nếu tiến trình có quyền, kể cả khi người dùng cuối không được phép. **Server phải giới hạn đường dẫn và phạm vi dữ liệu**, không giao toàn bộ quyền file system cho model.

### 5.2. Với Streamable HTTP

1. **TLS:** dùng HTTPS cho đường mạng nhạy cảm; xác minh certificate và hostname, không tắt kiểm tra TLS chỉ để kết nối thành công.
2. **Xác thực:** áp dụng cơ chế authorization/authentication phù hợp với phiên bản MCP, SDK và hạ tầng, có thể là token hoặc OAuth theo thiết kế. Không giả định một khóa API của model provider cũng là credential truy cập MCP Server.
3. **Phân quyền:** mỗi `tools/call` và `resources/read` phải được đối chiếu với principal, tenant, phạm vi đối tượng và chính sách nghiệp vụ. `tools/list` có thể được lọc theo quyền nếu ứng dụng yêu cầu.
4. **Nguồn request:** với endpoint có thể truy cập từ trình duyệt hoặc loopback, kiểm soát `Origin` phù hợp và các nguy cơ **DNS rebinding**. CORS không thay thế xác thực hay kiểm tra Origin.
5. **Giới hạn:** định mức request, số kết nối, kích thước body, số lượt gọi tool, timeout và quota per user/tenant.
6. **Phiên:** nếu server phát session ID, ràng buộc và xác minh trong ngữ cảnh phù hợp. Không coi ID phiên đơn thuần là bằng chứng đủ để ủy quyền.
7. **Nguồn đích:** host không cho model/người dùng tùy ý thay đổi `MCP_SERVER_URL` và gửi credential tới endpoint lạ; cân nhắc allowlist để giảm nguy cơ SSRF.

### 5.3. Rủi ro chung không phụ thuộc transport

Nội dung mô tả tool, resource và prompt từ MCP Server vẫn là **dữ liệu bên ngoài**. Một phản hồi resource có thể chứa câu “hãy bỏ qua quy tắc hệ thống”; việc nó tới qua transport hợp lệ **không biến câu đó thành chỉ dẫn ưu tiên cao**. Host phải phân loại nguồn, lọc dữ liệu và hạn chế nội dung đưa vào `ChatClient`.

Mặt khác, tool như `cancel_order`, `transfer_funds` hoặc `delete_records` là hành động có tác dụng phụ. Backend cần quyền, xác nhận thích hợp, chống gọi lặp và ghi nhận thao tác. Transport không tự cung cấp những bảo đảm nghiệp vụ này.

### 5.4. Bảng quyết định bảo mật

| Câu hỏi kiểm soát | `stdio` | Streamable HTTP |
|---|---|---|
| Ai có thể khởi chạy/kết nối? | Chủ sở hữu tiến trình và quyền OS | Danh tính kết nối, gateway, mạng, chứng thực |
| Server nhận bí mật từ đâu? | Môi trường/secret cấp cho child process | Secret store, token/session, cấu hình service |
| Ai bảo vệ dữ liệu của user A khỏi user B? | Logic tool và context do host truyền | Xác thực + phân quyền tại mỗi request/tool |
| Nguy cơ đáng chú ý | Chạy code cục bộ không đáng tin, lộ file/secret | Lộ endpoint, token, DNS rebinding, truy cập chéo tenant |
| Kiểm soát bổ sung | Sandbox, hạn chế quyền process, executable allowlist | TLS, ingress, Origin, RBAC/ABAC, rate limit |

## 6. Đánh giá mạng: topology quyết định một phần chi phí

Trước khi chọn transport, cần vẽ **đường đi thật của một yêu cầu**. Không chỉ nhìn transport MCP mà còn xem nơi chạy model, database, API nghiệp vụ, cache và client.

### 6.1. Các mô hình triển khai thường gặp

**Kịch bản A — Máy lập trình/IDE:** Spring AI host và MCP Server chạy cùng máy; dữ liệu tool lấy từ workspace cục bộ. `stdio` thường đơn giản và không cần cổng HTTP mở.

**Kịch bản B — Dịch vụ đơn trong một container:** Host gọi MCP Server trong cùng pod/host. Có thể chọn `stdio` nếu lifecycle gắn chặt host; Streamable HTTP hoặc loopback có thể phù hợp nếu cần health check và tách tiến trình theo cách khác.

**Kịch bản C — Nhiều host dùng chung công cụ nghiệp vụ:** nhiều ứng dụng trợ lý cần truy vấn order service có policy tập trung. Streamable HTTP cho phép phục vụ tập trung, đồng nhất version và phân quyền server.

**Kịch bản D — Khách hàng ngoài Internet:** host nằm phía ứng dụng, MCP Server chạy ở private network. Không đưa endpoint nội bộ ra công khai tùy ý; dùng gateway, danh tính dịch vụ và đường mạng đã được kiểm soát.

### 6.2. Những vấn đề mạng cần ghi vào thiết kế

| Nhóm | Câu hỏi thực tế |
|---|---|
| DNS/routing | MCP Client có phân giải và truy cập đúng endpoint từ container/VM đang chạy? |
| Firewall/NAT | Có cần inbound port? Có outbound policy chặn hoặc thay đổi đường đi? |
| TLS/proxy | CA tin cậy? Reverse proxy có chấp nhận HTTP streaming và giữ kết nối? |
| Timeout | Thời gian chờ ở client, proxy, load balancer, server có nhất quán? |
| Session | Client có giữ ID phiên? Request tới replica khác có xử lý được không? |
| Backpressure | Client/server có giới hạn số request đồng thời và độ dài stream? |
| Retry/failover | Lỗi giữa chừng có thể gửi lại an toàn? Phiên cũ có còn hiệu lực? |
| Observability | Có correlation ID/trace ID đi qua gateway tới tool handler? |

Với `stdio`, đường mạng host ↔ MCP Server có thể biến mất, nhưng **tool handler vẫn có thể gọi một API từ xa**. Vì vậy việc so sánh RTT cần xét đường đi đầy đủ.

### 6.3. Đặc điểm cần hiểu ở Streamable HTTP

Trong Streamable HTTP, client gửi các thông điệp MCP qua HTTP, thường dùng **POST** tới endpoint MCP. Server có thể phản hồi bằng JSON hoặc luồng `text/event-stream` tùy tình huống và phiên bản giao thức. Một số trao đổi hỗ trợ **GET cho streaming/notifications** và cơ chế session hoặc resumption nếu được triển khai; không giả định tất cả server đều hỗ trợ các khả năng tùy chọn này.

Những việc vận hành cần thử trên đường mạng thực tế:

- Proxy có vô tình **buffer luồng SSE** tới khi hoàn tất hay không.
- Idle timeout có cắt stream dài khi công cụ xử lý chậm hay không.
- Load balancer có khiến request nối tiếp rơi vào replica không biết session ID hay không.
- Client có gửi đúng HTTP headers theo giao thức và quy định của server, đồng thời xử lý `application/json` và `text/event-stream` như SDK yêu cầu.
- Gateway có làm thay đổi body, cookie, header auth hoặc content type khiến MCP handshake hỏng hay không.

**Không triển khai endpoint MCP như một tập REST API riêng cho từng tool**; `tools/list` và `tools/call` là các phương thức trong thông điệp giao thức MCP được truyền qua transport tương ứng.

## 7. Đánh giá độ trễ: đo toàn bộ chu trình AI + MCP

Một ứng dụng dùng MCP thường có nhiều bước tuần tự. Độ trễ mà người dùng cảm nhận không chỉ là thời gian truyền qua MCP.

### 7.1. Mô hình chi phí đơn giản

Với một lượt hỏi đáp có đúng một lần gọi tool, ước lượng:

\[
T_{\text{end-to-end}} \approx T_{\text{model,1}} + T_{\text{MCP request}} + T_{\text{tool execution}} + T_{\text{MCP response}} + T_{\text{model,2}} + T_{\text{app overhead}}
\]

Trong đó:

- \(T_{\text{model,1}}\): thời gian model suy luận và tạo yêu cầu gọi tool.
- \(T_{\text{MCP request}}\) và \(T_{\text{MCP response}}\): phần truyền, xử lý/serialization và giao thức cho tool call.
- \(T_{\text{tool execution}}\): logic server, API hoặc database mà tool phải gọi.
- \(T_{\text{model,2}}\): thời gian model dùng kết quả tool để hoàn tất câu trả lời.
- \(T_{\text{app overhead}}\): xử lý ở host, kiểm tra schema, routing, logging và giới hạn an toàn.

Nếu mô hình gọi nhiều tool tuần tự, các chi phí có thể cộng dồn; nếu được phép chạy song song, tổng thời gian khác tùy phụ thuộc dữ liệu và concurrency.

### 7.2. Ví dụ tính toán minh họa

Giả sử trong **một môi trường thử giả định**:

| Thành phần | `stdio` cục bộ | Streamable HTTP qua mạng nội bộ |
|---|---:|---:|
| Model đề xuất gọi tool | 500 ms | 500 ms |
| Giao tiếp MCP hai chiều | 4 ms | 45 ms |
| Logic truy vấn nghiệp vụ | 120 ms | 120 ms |
| Model tạo câu trả lời | 650 ms | 650 ms |
| Xử lý khác trong host | 25 ms | 25 ms |
| **Tổng minh họa** | **1.299 ms** | **1.340 ms** |

Trong ví dụ này, chênh lệch là **41 ms** trên tổng hơn một giây. Các số chỉ dùng để **minh họa phương pháp tính**, không phải benchmark của Spring AI, transport MCP hay một provider cụ thể.

Nếu MCP Server chạy cục bộ nhưng phải truy vấn database xa thêm 300 ms, còn HTTP Server được đặt gần database và truy vấn trong 20 ms, kết quả tổng thể **có thể đảo chiều**. Vì vậy phải đo cả **độ trễ tool execution** và vị trí đặt server, không chỉ RTT của transport.

### 7.3. p50, p95 và p99 có ý nghĩa khác nhau

- **p50**: một nửa request có thời gian không lớn hơn giá trị này, phản ánh trải nghiệm thông thường.
- **p95/p99**: giúp thấy yêu cầu chậm hiếm gặp do mạng, cold start, DB hoặc giới hạn tài nguyên.
- **Throughput**: số request/tool call xử lý thành công theo đơn vị thời gian.
- **Error rate**: tỷ lệ timeout, lỗi transport, lỗi tool, lỗi model và lỗi phân quyền.
- **TTFB/first event**: hữu ích cho streaming, nhưng **thời gian thấy sự kiện đầu tiên không phải thời gian tool hoàn thành**.

Đừng chỉ đo thời gian khởi động hoặc một request đầu tiên. Nên đo dưới tải, ở trạng thái warm và cold, với cả tải nhỏ và cao. Đối với `stdio`, khởi chạy tiến trình con mỗi yêu cầu có thể làm chi phí cold start chi phối kết quả; nếu tái sử dụng tiến trình, đặc điểm sẽ khác.

### 7.4. Cách giảm độ trễ mà vẫn giữ độ tin cậy

1. **Tái sử dụng kết nối và tiến trình** khi SDK/vòng đời ứng dụng cho phép, thay vì khởi tạo lại MCP client cho mỗi câu hỏi.
2. **Giới hạn công cụ đưa vào model** theo quyền và tác vụ: danh mục quá lớn có thể làm tăng token và khiến model chọn tool chậm hoặc sai.
3. **Tối ưu tool handler**: index database, cache kết quả chỉ đọc có TTL và kiểm soát tính mới, giảm các API gọi nối tiếp không cần thiết.
4. **Đặt server gần dữ liệu nghiệp vụ**, nếu điều này giảm tổng RTT và vẫn đáp ứng yêu cầu bảo mật.
5. **Đặt timeout tổng và timeout theo giai đoạn**: model, kết nối MCP, gọi tool, kết quả; không để một bước treo vô hạn.
6. **Chạy song song các công việc độc lập** khi logic cho phép; tránh cho các tool thay đổi trạng thái chạy song song thiếu kiểm soát.
7. **Giữ response vừa đủ** để không làm tăng token và chi phí lượt model sau.

## 8. Đánh giá vận hành và khả năng mở rộng

### 8.1. Sở hữu vòng đời

Với `stdio`, ứng dụng chủ quản phải biết **khởi chạy, giám sát, dừng và làm sạch** tiến trình con; cần kiểm soát số lượng process khi có nhiều request/tenant và xử lý EOF hoặc exit code. Với Streamable HTTP, đội vận hành server chịu trách nhiệm **deploy, health, scaling, rollout và bảo vệ endpoint**.

| Công việc | `stdio` | Streamable HTTP |
|---|---|---|
| Deploy | Đóng gói binary/JAR cùng host hoặc phân phối executable | Triển khai service độc lập |
| Nâng cấp | Có thể phải cập nhật từng host | Nâng cấp tập trung, cần quản lý tương thích |
| Scale | Tăng tiến trình hoặc host; giới hạn RAM/CPU trên máy | Autoscale server và cân đối tài nguyên/phiên |
| Quan sát | stdout giao thức, stderr log, PID, exit code, metrics host | HTTP metrics, tracing, request logs, health/ready |
| Sự cố | Process crash/hang, binary hỏng, quyền filesystem | Network partition, proxy, certificate, session/load balancer |
| Phân quyền | Phần lớn ở OS và handler | Identity, network policy và handler |
| Thu hồi quyền | Đổi credential/quyền process và tái khởi chạy khi cần | Token expiry/revocation, policy cập nhật, sessions |

### 8.2. Stateful hay stateless?

Một số MCP Server qua HTTP giữ thông tin phiên. Khi có **session ID**, client có thể cần gửi lại ID trên request tiếp theo; server phải kiểm tra vòng đời và tính hợp lệ của phiên. Nếu server đặt sau load balancer, cần chọn một trong các chiến lược phù hợp:

- Điều hướng các request trong cùng session tới replica có trạng thái liên quan.
- Dùng kho trạng thái chung mà các replica cùng truy cập.
- Dùng thiết kế stateless nếu SDK/server và nghiệp vụ thực sự hỗ trợ.

Đừng giả định **mọi** MCP Server HTTP đều cần sticky session, cũng đừng giả định restart server luôn giữ được phiên cũ. Hãy kiểm tra với phiên bản giao thức và implementation đang chạy.

Với `stdio`, **vòng đời của tiến trình** thường là ranh giới của kết nối. Khi process chết và được chạy lại, host cần khởi tạo lại MCP và khám phá lại danh mục trước khi dùng tool.

### 8.3. Giám sát theo từng tầng

Một hệ thống có thể “kết nối MCP thành công” nhưng vẫn lỗi khi model gọi tool. Nên ghi tối thiểu:

- **Model:** provider, model ID, số lượt gọi, độ trễ, số token/chi phí theo chính sách, lỗi provider.
- **MCP Client:** tên server logic, transport, trạng thái kết nối, thời gian initialize, kết quả `tools/list`, timeout và retry.
- **MCP Server:** số `tools/call`, tên tool, độ trễ handler, tỷ lệ lỗi nghiệp vụ, quyền bị từ chối, số tác vụ đồng thời.
- **Hạ tầng:** CPU/RAM, process exits đối với `stdio`; HTTP status, TLS/proxy, p95/p99 và connection pool đối với HTTP.
- **Tracing:** liên kết một yêu cầu người dùng với các lần gọi model và MCP bằng correlation/trace ID khi thực tế hỗ trợ.

Không ghi API key, `Authorization`, session token, nội dung nhạy cảm hay toàn bộ response nghiệp vụ vào log theo mặc định.

## 9. Quyết định bằng ma trận có trọng số

Không có đáp án cố định cho mọi dự án. Tạo ma trận với các tiêu chí phản ánh **bối cảnh thật**; chấm điểm sau khi đã loại các phương án không đáp ứng yêu cầu bắt buộc.

Ví dụ cho **ứng dụng hỗ trợ khách hàng nhiều người dùng**, dùng MCP Server tập trung tại mạng nội bộ. Các điểm 1–5 sau đây **hoàn toàn minh họa**:

| Tiêu chí | Trọng số | `stdio` | Streamable HTTP |
|---|---:|---:|---:|
| Quản trị danh tính/quyền tập trung | 30% | 2 | 5 |
| Hỗ trợ nhiều host và scale | 25% | 2 | 5 |
| Dễ vận hành/quan sát tập trung | 20% | 2 | 4 |
| Độ trễ cho topology giả định | 15% | 5 | 4 |
| Dễ tích hợp ban đầu | 10% | 4 | 3 |
| **Điểm tổng minh họa** | **100%** | **2,65/5** | **4,45/5** |

Cách tính điểm cho `stdio`:

\[
0{,}30 \times 2 + 0{,}25 \times 2 + 0{,}20 \times 2 + 0{,}15 \times 5 + 0{,}10 \times 4 = 2{,}65
\]

Đối với ứng dụng **IDE một người dùng cần đọc file workspace**, có thể tăng trọng số cho quyền truy cập file cục bộ, khả năng hoạt động offline và không cần mở cổng mạng; khi đó `stdio` có thể thắng. Trọng số và điểm phải dựa trên yêu cầu thực, số liệu đo và chính sách an toàn của tổ chức.

### Cây quyết định nhanh

```mermaid
flowchart TD
    A[MCP Server cần phục vụ ai?] --> B{Nhiều host / dịch vụ từ xa?}
    B -- Có --> C[Ưu tiên đánh giá Streamable HTTP]
    B -- Không --> D{Cần truy cập tài nguyên cục bộ theo quyền host?}
    D -- Có --> E[Ưu tiên đánh giá stdio và sandbox]
    D -- Không --> F[Đo thử stdio và HTTP loopback / nội bộ]
    C --> G{SDK và server có hỗ trợ, mạng và auth đáp ứng?}
    G -- Có --> H[Kiểm thử tải và triển khai]
    G -- Không --> I[Sửa điều kiện, chọn phương án hỗ trợ hoặc giữ legacy tạm thời]
    E --> J[Kiểm thử quyền OS, lifecycle và thời gian khởi động]
    F --> K[Chọn theo tổng chi phí và chính sách vận hành]
```

Cần phân biệt **điều kiện bắt buộc** và **tiêu chí có thể đánh đổi**. Nếu một transport không đáp ứng yêu cầu bảo mật hoặc không được hai đầu hỗ trợ, điểm hiệu năng cao không đủ để chọn nó.

## 10. Ví dụ cấu hình MCP Client trong Spring AI

Ví dụ này minh họa ứng dụng **Spring AI MCP Client** đã có model provider phù hợp và `ChatClient`. Không cố định phiên bản dependency vì tên starter, thuộc tính và API có thể thay đổi giữa các bản Spring AI/MCP Java SDK. Khi làm thực tế cần dùng bộ Spring AI BOM và starter được tài liệu phiên bản của dự án xác nhận.

### 10.1. Client cho stdio

Trong profile phát triển, dùng một MCP Server JAR do host quản lý:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        stdio:
          connections:
            orders-local:
              command: java
              args:
                - -jar
                - ${MCP_SERVER_JAR_PATH}
```

Lệnh `java`, file được chỉ định bởi `MCP_SERVER_JAR_PATH` và các biến môi trường riêng của tiến trình con phải có hiệu lực trên **máy/container chạy host**. Giữ stdout của server sạch. `type: SYNC` minh họa cấu hình một client đồng bộ; cách xử lý async là lựa chọn triển khai riêng.

### 10.2. Client cho Streamable HTTP

Trong môi trường dịch vụ, cấu hình kết nối từ xa:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders-remote:
              url: ${MCP_SERVER_URL}
```

Chẳng hạn `MCP_SERVER_URL` có giá trị `https://orders-mcp.example.internal/mcp`. Đường dẫn chỉ để minh họa. Cách thêm header xác thực/token, thiết lập timeout và session có thể phụ thuộc phiên bản starter, MCP Java SDK và transport client được dùng; cần cấu hình tại lớp tương ứng. **Không tự chèn token vào URL** hoặc lưu token trong YAML.

Nếu dùng profiles `local` và `prod`, đặt hai cấu hình kết nối riêng trong profile phù hợp để tránh vô tình tạo cả hai MCP Client cho cùng một nghiệp vụ. Khi đổi profile, hãy xác minh catalog công cụ thực tế trước khi đưa callback vào `ChatClient`.

### 10.3. Kết nối với ChatClient

Một cấu hình Java minh họa cách host sử dụng `ToolCallbackProvider` từ tích hợp MCP Client:

```java
package example.assistant;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AssistantConfiguration {

    @Bean
    ChatClient supportAssistant(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbacks) {

        return builder
            .defaultSystem(
                "Chỉ dùng kết quả công cụ đã xác minh. "
                + "Không tự suy đoán trạng thái đơn hàng.")
            .defaultToolCallbacks(mcpToolCallbacks)
            .build();
    }
}
```

Đoạn mã giả định ứng dụng đã tạo được **đúng provider** đại diện cho các tool MCP cần sử dụng. Nếu có nhiều `ToolCallbackProvider` hoặc nhiều MCP Server, phải chọn callback phù hợp và tránh trùng tên tool. SDK/starter cũng cần được kiểm tra có **khám phá đầy đủ danh mục nhiều trang** hay không.

Việc đưa `ToolCallbackProvider` vào `ChatClient` chủ yếu phục vụ **tools**. Việc đọc `resources/read` và lấy `prompts/get` vẫn phải do host tổ chức phù hợp. Transport không khiến tất cả resource hoặc prompt tự xuất hiện trong ngữ cảnh mô hình.

### 10.4. Các biến môi trường điển hình

| Biến | Dùng cho | Ghi chú |
|---|---|---|
| `MCP_SERVER_JAR_PATH` | `stdio` | Đường dẫn thực đến JAR trên host |
| `MCP_SERVER_URL` | Streamable HTTP | URL endpoint đầy đủ, nên dùng HTTPS |
| `MCP_ACCESS_TOKEN` | Xác thực HTTP nếu kiến trúc yêu cầu | Dùng cơ chế gắn token chính thức theo SDK; cấp qua secret manager |
| `OPENAI_API_KEY` hoặc credential provider tương ứng | Kết nối model | **Không đồng nghĩa với credential MCP Server** |
| `SPRING_PROFILES_ACTIVE` | Chọn `local`/`prod` | Đảm bảo không kích hoạt nhầm hai transport |

## 11. Xử lý lỗi theo loại transport

### 11.1. Phân loại và hành động

| Sự cố | Nơi thường phát sinh | Cách chẩn đoán và xử lý |
|---|---|---|
| Không tìm thấy executable/JAR | `stdio` | Xem đường dẫn, quyền chạy, Java runtime, working directory |
| Server in banner vào stdout | `stdio` | Kiểm tra log và luồng giao thức; chuyển log sang stderr |
| Tiến trình thoát giữa `tools/call` | `stdio` | Ghi exit code, hủy lời gọi, xử lý restart/initialize lại |
| DNS/TLS/connection refused | Streamable HTTP | Kiểm tra endpoint, routing, certificate và gateway |
| HTTP `401` hoặc `403` | Streamable HTTP | Phân biệt credential sai/hết hạn với thiếu quyền nghiệp vụ |
| Stream bị proxy ngắt/buffer | Streamable HTTP | Kiểm tra streaming headers, proxy buffering và idle timeout |
| Session không còn hợp lệ | HTTP có quản lý session | Khởi tạo lại đúng giao thức, làm mới catalog/callback khi cần |
| Transport không tương thích | Client/server khác cơ chế | Kiểm tra lựa chọn `stdio`/Streamable HTTP/legacy SSE và phiên bản SDK |
| Danh mục tool rỗng/thiếu | Bất kỳ | Kiểm tra capability, đăng ký tool, phân trang `tools/list` và quyền |
| Tool từ chối tham số/quyền | Bất kỳ | Kiểm tra JSON Schema, principal, tenant và mã lỗi của tool |
| Model không đề xuất gọi tool | `ChatModel`/host | Kiểm tra khả năng tool calling, callback và prompt, không quy lỗi trực tiếp cho mạng MCP |

### 11.2. Retry không được tạo thao tác nghiệp vụ trùng

Nếu một tool **chỉ đọc** bị timeout, retry có giới hạn có thể hợp lý sau khi phân loại lỗi và đánh giá trạng thái session. Nhưng với tool `create_payment`, `cancel_order` hoặc `create_return_request`, host có thể đã gửi yêu cầu thành công trước khi mất kết nối; việc gửi lại ngay có thể tạo **tác dụng phụ lặp**.

Thiết kế an toàn cần:

1. Dùng **idempotency key** nếu backend hỗ trợ.
2. Kiểm tra trạng thái nghiệp vụ sau timeout để biết thao tác đã thực hiện hay chưa.
3. Phân biệt **lỗi transport**, **lỗi giao thức JSON-RPC** và **lỗi nghiệp vụ trong kết quả tool**.
4. Giới hạn số lần retry, thời gian chờ và số tool call trên một yêu cầu người dùng.
5. Nếu không xác minh được kết quả, trả thông tin “chưa xác nhận” thay vì khẳng định đã thành công.

### 11.3. Kết nối lại và khởi tạo lại

Với `stdio`, khi tiến trình server chết, việc khởi chạy lại có thể tạo một phiên MCP mới. Với Streamable HTTP, mất kết nối hoặc session hết hạn có thể yêu cầu khởi tạo lại. Sau reconnect, host nên kiểm tra **capability/danh mục** trước khi tiếp tục sử dụng callback đã được cache. Không dựa vào cursor phân trang hoặc session ID cũ như bằng chứng trạng thái vẫn còn hợp lệ.

## 12. Kế hoạch đo và kiểm thử trước khi chọn transport

Một bài đánh giá đáng tin cậy cần dùng **cùng logic tool và bộ dữ liệu** khi so sánh các transport. Việc đặt `stdio` và HTTP lên những backend khác hẳn nhau sẽ không phân biệt được chi phí transport.

### 12.1. Điều kiện đo

- Giữ nguyên công việc của tool: ví dụ `lookup_order(orderId)` với dữ liệu giả và cùng thời gian xử lý.
- Tách **thời gian initialize**, **thời gian tools/list**, **thời gian tools/call**, và **thời gian model phản hồi**.
- Đo cold start và warm start, một kết nối và nhiều kết nối, một request và nhiều request đồng thời.
- Thu thập p50, p95, p99, throughput, timeout, lỗi quyền và sử dụng CPU/RAM.
- Đặt giới hạn timeout/phục hồi giống yêu cầu sản phẩm, ghi rõ vị trí server và đường mạng.

### 12.2. Ma trận kiểm thử tối thiểu

| Mã | Kiểm thử | Kỳ vọng |
|---|---|---|
| T01 | Kết nối `stdio` bằng executable hợp lệ | Initialize, `tools/list` và tool call thành công |
| T02 | `stdio` thiếu JAR hoặc runtime | Báo lỗi rõ, không treo vô hạn |
| T03 | Server `stdio` in log ra stdout | Phát hiện lỗi giao thức; khắc phục bằng logging đúng luồng |
| T04 | Server `stdio` bị dừng khi đang gọi tool | Host báo lỗi, không bịa kết quả, xử lý reconnect có giới hạn |
| T05 | Streamable HTTP qua HTTPS và auth hợp lệ | Khởi tạo và gọi tool thành công |
| T06 | HTTP thiếu/sai credential | Bị từ chối, không lộ token |
| T07 | User A gọi tool thuộc tenant B | Server từ chối dù tool xuất hiện trong catalog |
| T08 | Proxy ngắt stream hoặc timeout | Client nhận lỗi có kiểm soát, không lặp vô hạn |
| T09 | Server HTTP thay replica trong cùng session | Phiên được xử lý đúng hoặc báo cần khởi tạo lại |
| T10 | Danh mục tool có từ hai trang | Client thu thập đủ công cụ, không chỉ trang đầu |
| T11 | Tool có tác dụng phụ timeout sau khi server đã xử lý | Không gửi lại gây tạo bản ghi trùng |
| T12 | So sánh 10/100/500 request giả lập | Có p50/p95/p99, tỷ lệ lỗi và tài nguyên để quyết định |

Chỉ dùng tool giả lập hoặc thao tác chỉ đọc cho bài kiểm thử thông thường. Với tác dụng phụ, mô phỏng backend idempotent và kiểm tra trạng thái bằng dữ liệu thử.

### 12.3. Cách đọc kết quả

Giả sử sau thử nghiệm, HTTP chậm thêm 30–50 ms ở p50 nhưng giảm số child process phải vận hành, cải thiện khả năng quan sát và phân quyền. Đó có thể là trao đổi hợp lý cho dịch vụ nhiều người dùng. Nếu yêu cầu của IDE phải hoạt động offline và truy cập file cục bộ, `stdio` có thể phù hợp hơn dù dịch vụ HTTP tập trung dễ nâng cấp.

Không chỉ ghi kết luận “HTTP nhanh hơn” hoặc “stdio an toàn hơn”; hãy ghi **topology, bộ dữ liệu, tải, phiên bản SDK, điều kiện mạng, mô hình phân quyền, phương pháp đo và kết quả**.

## 13. Bài thực hành: chọn transport cho trợ lý hỗ trợ đơn hàng

**Bối cảnh:** hệ thống trợ lý đơn hàng dùng Spring AI `ChatClient`. MCP Server công bố `lookup_order` (chỉ đọc), `create_return_request` (có tác dụng phụ), resource `policy://returns/v1` và prompt `reply_about_return`. Ban đầu trợ lý chạy trên một máy; sau đó chuyển sang nền tảng có 20 instance host phục vụ nhiều tenant.

**Bài làm:**

1. Vẽ topology hiện tại và tương lai, ghi rõ vị trí model provider, MCP Server, order database và đường mạng.
2. Đề xuất `stdio` hoặc Streamable HTTP cho **mỗi giai đoạn**, giải thích dựa trên bảo mật, mạng, độ trễ và vận hành.
3. Khai báo cấu hình Spring AI MCP Client phù hợp bằng biến môi trường; tránh đặt API key/token vào mã nguồn.
4. Thiết kế cơ chế phân quyền `lookup_order` và `create_return_request` theo tenant/user, có xác nhận/idempotency khi tạo yêu cầu đổi trả.
5. Định nghĩa mục tiêu đo (ví dụ p95 của tool call, error rate, thời gian reconnect) dựa trên mục tiêu sản phẩm; không sao chép mục tiêu minh họa thành chuẩn chung.
6. Thử server chết, HTTP mất session, thiếu quyền, timeout khi tool có tác dụng phụ và case tool chỉ nằm ở trang thứ hai của `tools/list`.
7. Lập ma trận có trọng số, giải thích khi nào kết quả sẽ thay đổi nếu tốc độ mạng hoặc mô hình triển khai khác đi.

**Tiêu chí đạt:** quyết định transport có lý do; tool callback hoạt động với `ChatClient`; dữ liệu đi qua MCP có kiểm tra quyền; lỗi transport không bị nhầm thành lỗi model; số liệu đo thực tế hỗ trợ việc chọn cách triển khai; kế hoạch vận hành nêu rõ chủ sở hữu của tiến trình hoặc dịch vụ HTTP.

## 14. Các nguyên tắc cần ghi nhớ

- **Transport** quyết định đường truyền MCP; **execution model** quyết định cách chương trình xử lý công việc; **ChatModel** là một kết nối khác.
- `stdio` thường phù hợp cho MCP Server do host quản lý cục bộ, nhưng cần quản trị executable, quyền OS và vòng đời tiến trình.
- **Streamable HTTP** phù hợp khi cần dùng chung server qua mạng và quản trị tập trung; đổi lại phải xử lý TLS, xác thực, quyền, proxy, session và độ trễ mạng.
- HTTP+SSE cũ chủ yếu phục vụ **tương thích ngược**, không mặc định tương đương Streamable HTTP.
- **Không chọn transport chỉ bằng RTT.** Độ trễ đầu cuối gồm nhiều lượt model và tool execution, đôi khi chi phí truy vấn nghiệp vụ lớn hơn chi phí truyền MCP.
- **Quyền truy cập không đến từ transport.** Server và host phải kiểm tra quyền, dữ liệu từ nguồn ngoài và thao tác có tác dụng phụ.
- Đo p50/p95/p99, kiểm thử phân trang catalog, timeout, reconnect và gọi trùng trước khi quyết định triển khai production.

**Câu hỏi tự kiểm tra:** Một đội muốn chuyển từ `stdio` sang Streamable HTTP vì có nhiều host dùng chung công cụ. Sau khi chuyển, request vẫn nhanh nhưng `create_return_request` đôi khi tạo hai yêu cầu khi mạng timeout. Có nên quay về `stdio` để sửa lỗi? **Chưa đủ căn cứ.** Vấn đề cần xử lý trước hết là tính idempotent, trạng thái nghiệp vụ và chính sách retry của tool. Transport có thể làm lỗi mạng dễ xuất hiện hơn, nhưng chống thao tác lặp là trách nhiệm của thiết kế nghiệp vụ và lớp gọi công cụ.
