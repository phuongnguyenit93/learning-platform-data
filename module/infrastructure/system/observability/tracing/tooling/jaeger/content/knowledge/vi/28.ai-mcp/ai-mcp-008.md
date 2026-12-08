# Xác thực, TLS, quyền truy cập và nguy cơ lộ dữ liệu trace cho agent

Khi một AI agent truy cập trace Jaeger thông qua MCP (Model Context Protocol), hệ thống tạo thêm một ranh giới bảo mật giữa người dùng, agent, MCP server, Jaeger Query và backend lưu trữ. Trace thường chứa dữ liệu vận hành có giá trị cao: tên dịch vụ, endpoint nội bộ, thông tin người dùng, tham số request, lỗi ứng dụng và đôi khi cả token hoặc dữ liệu cá nhân bị ghi nhầm vào attribute. Nếu MCP server được cấp quyền đọc quá rộng hoặc trả toàn bộ trace cho mô hình, dữ liệu có thể rời khỏi phạm vi người dùng được phép xem.

Với Jaeger v2, cần bảo vệ cả đường ingest và đường truy vấn. OpenTelemetry Collector tiếp nhận span qua OTLP, xử lý pipeline rồi ghi vào storage exporter; Jaeger Query đọc dữ liệu từ backend. MCP server thường gọi Query API hoặc một gateway nội bộ để tìm trace và trả kết quả cho agent. Cơ chế xác thực của MCP client, MCP server, Jaeger Query và backend là các lớp riêng biệt. Bật TLS ở một chặng không tự bảo vệ các chặng còn lại, và có một service account hợp lệ không có nghĩa mọi người dùng agent đều được phép xem mọi trace.

Bài viết tập trung vào bốn yêu cầu: xác minh danh tính, mã hóa đường truyền, giới hạn quyền truy cập và giảm nguy cơ lộ dữ liệu trace qua agent.

## 1. Mô hình luồng dữ liệu và ranh giới tin cậy

Một luồng truy cập điển hình:

```mermaid
flowchart LR
    U["Người dùng"] --> A["AI agent"]
    A <-->|"MCP / TLS"| M["MCP server"]
    M -->|"Identity + authorization"| G["Auth gateway / policy"]
    G -->|"Query API / TLS"| Q["Jaeger Query"]
    Q --> S[("Storage backend")]
    S --> Q
    Q --> G
    G --> M
    M --> A
    A --> U
    O["Ứng dụng / OTLP"] --> C["Jaeger v2 Collector"]
    C --> S
```

Các vùng tin cậy cần được xác định rõ:

- **Người dùng và agent:** người dùng có danh tính, nhóm, vai trò và phạm vi dự án. Agent xử lý yêu cầu thay mặt người dùng nhưng không được tự suy rộng quyền của họ.
- **MCP client và MCP server:** MCP server nhận yêu cầu từ agent, kiểm tra danh tính, xác thực tham số và thực thi công cụ. Đây là ranh giới có thể biến một yêu cầu ngôn ngữ tự nhiên thành truy vấn dữ liệu thực.
- **Auth gateway hoặc lớp policy:** có thể nằm trước Jaeger Query để xác minh token, áp dụng quyền theo tenant/service và ghi audit. Lớp này đặc biệt quan trọng nếu query endpoint không tự cung cấp cơ chế phân quyền theo người dùng.
- **Jaeger Query:** cung cấp khả năng tìm kiếm và đọc trace theo backend đã cấu hình. Quyền gọi Query API cần được giới hạn theo mục đích sử dụng.
- **Storage backend:** chứa dữ liệu trace và có thể có cơ chế xác thực, TLS, role hoặc tenant riêng. Không nên cho MCP server truy cập trực tiếp backend nếu chỉ cần chức năng tìm trace qua Query API.
- **Pipeline ingest:** SDK, Collector receiver, processor và exporter có thể tiếp nhận dữ liệu nhạy cảm. Bảo vệ ở đường truy vấn không thay thế việc kiểm soát dữ liệu trước khi lưu.

Cần lập sơ đồ cho từng môi trường, chỉ rõ endpoint, giao thức, danh tính dùng ở mỗi chặng, nơi TLS kết thúc và nơi quyết định quyền. Sơ đồ này giúp tránh trường hợp MCP client được bảo vệ nhưng MCP server lại gọi Jaeger qua kết nối plaintext hoặc dùng credential dùng chung có quyền quản trị.

## 2. Xác thực danh tính ở từng chặng

Xác thực (authentication) trả lời câu hỏi “ai đang kết nối?”. Phân quyền (authorization) trả lời câu hỏi “danh tính đó được phép làm gì?”. Hai bước phải được thực hiện riêng.

### 2.1. Danh tính của người dùng và agent

Khi agent hoạt động thay mặt người dùng, cần xác định mô hình danh tính:

- **Ủy quyền theo người dùng:** MCP server nhận token hoặc identity đã được xác minh, sau đó dùng quyền tương ứng để kiểm tra phạm vi truy vấn. Đây là lựa chọn phù hợp khi từng người dùng có quyền xem trace khác nhau.
- **Service identity có giới hạn:** MCP server dùng workload identity hoặc service account riêng để gọi Jaeger. Cách này phù hợp cho tác vụ máy-máy, nhưng cần thêm lớp policy để ràng buộc kết quả theo người dùng, tenant hoặc nhóm.
- **Kết hợp người dùng và service identity:** xác thực người dùng ở MCP boundary, xác thực workload khi gọi upstream, rồi truyền các claim đã được kiểm chứng qua một cơ chế nội bộ đáng tin cậy.

Không tin các trường do agent tự gửi như user_id, role, tenant hoặc email nếu chúng chưa được xác thực. Một client có thể sửa tham số JSON hoặc prompt để yêu cầu MCP server truy vấn tenant khác. Danh tính phải đến từ token đã xác minh, session đáng tin cậy hoặc cơ chế identity của nền tảng.

Nếu dùng OAuth hoặc token bearer cho MCP qua HTTP, kiểm tra issuer, audience, chữ ký, thời hạn, scope và cơ chế thu hồi. Token dành cho MCP server không mặc nhiên hợp lệ để gọi Jaeger Query; audience và scope phải khớp với dịch vụ đích. Không chuyển tiếp nguyên token người dùng tới backend nếu backend không được thiết kế để xác minh token đó.

### 2.2. Danh tính của MCP server khi gọi Jaeger

MCP server nên có workload identity riêng, ví dụ service account hoặc danh tính do nền tảng cấp. Credential chỉ được cấp quyền đọc cần thiết trên Jaeger Query hoặc auth gateway.

Không dùng tài khoản quản trị backend cho MCP server. Không dùng chung một credential giữa môi trường development, staging và production. Nếu nhiều MCP server phục vụ các nhóm khác nhau, cân nhắc danh tính và policy riêng để giới hạn phạm vi ảnh hưởng khi một credential bị lộ.

Với Kubernetes, service account gắn với workload nên được giới hạn theo namespace và quyền Kubernetes tối thiểu. Quyền đọc Secret của toàn namespace thường không cần thiết cho MCP server; ưu tiên mount đúng Secret hoặc dùng workload identity/secret manager. Không ghi token hoặc private key vào image, ConfigMap, source code hay log.

### 2.3. Không nhầm xác thực với phân quyền

Một kết nối thành công chỉ cho biết client đã được chấp nhận ở lớp xác thực hoặc mạng. Nó không chứng minh người dùng được phép xem mọi trace.

Ví dụ, service account của MCP server có quyền đọc tất cả service trong cluster. Nếu người dùng chỉ được phép xem nhóm thanh toán, MCP server phải áp dụng policy tương ứng trước khi trả dữ liệu. Nếu không có lớp ràng buộc này, mọi người dùng agent có thể vô tình kế thừa quyền rộng của service account.

## 3. Bảo vệ TLS và mTLS

TLS bảo vệ tính bí mật và toàn vẹn dữ liệu trên đường truyền, đồng thời xác minh danh tính server thông qua certificate. mTLS yêu cầu cả client và server xác thực certificate của nhau. Cần đánh giá riêng từng kết nối trong sơ đồ.

### 3.1. Các chặng cần mã hóa

| Kết nối | Biện pháp cần xem xét |
|---|---|
| Agent đến MCP server | HTTPS/TLS; xác thực client theo transport và chính sách nền tảng |
| MCP server đến auth gateway | TLS hoặc mTLS; kiểm tra audience và identity |
| MCP server/gateway đến Jaeger Query | TLS; mTLS khi cần xác thực workload hai chiều |
| Jaeger Query đến storage backend | TLS theo cấu hình backend; xác thực riêng cho Query |
| Collector exporter đến storage backend | TLS và credential riêng cho đường ghi |
| Ứng dụng đến OTLP receiver | TLS/mTLS theo mức độ nhạy cảm và ranh giới mạng |

TLS nên được cấu hình tại từng chặng có truyền dữ liệu nhạy cảm. Nếu TLS kết thúc ở ingress hoặc service mesh, kết nối từ proxy đến upstream vẫn phải được đánh giá. Mã hóa từ agent đến ingress không bảo đảm dữ liệu tiếp tục được mã hóa từ ingress đến MCP server.

### 3.2. Xác minh certificate

Certificate server cần còn hạn, có chuỗi CA tin cậy và SAN khớp hostname client sử dụng. Kiểm tra:

- CA phát hành và intermediate certificate có trong trust bundle của client.
- SAN chứa đúng DNS name của Service hoặc endpoint.
- SNI mà client gửi khớp virtual host/certificate được chọn.
- Thời gian hệ thống chính xác để kiểm tra hiệu lực certificate.
- Certificate rotation đã được triển khai tới mọi replica.
- Private key có quyền truy cập tối thiểu và không bị ghi vào log hoặc artifact.

Với gRPC, kiểm tra thêm ALPN và HTTP/2 negotiation. Một proxy có thể hoàn tất TLS nhưng không hỗ trợ chuyển tiếp gRPC đúng cách.

Có thể dùng lệnh sau để kiểm tra certificate của endpoint HTTPS trong môi trường quản trị:

```bash
openssl s_client \
  -connect mcp.example.internal:443 \
  -servername mcp.example.internal \
  -showcerts
```

Thay hostname bằng endpoint được phép kiểm tra. Đọc kết quả xác minh chain và ngày hết hạn; không coi việc handshake thành công là bằng chứng phân quyền đúng.

### 3.3. mTLS cho workload nội bộ

mTLS hữu ích khi MCP server và Jaeger Query/gateway giao tiếp qua mạng dùng chung hoặc cần xác minh workload hai chiều. Mỗi workload nên có certificate riêng, identity rõ ràng và quy trình rotation. Server chỉ tin CA và identity được phê duyệt; không chấp nhận mọi certificate do một CA nội bộ rộng phát hành nếu policy yêu cầu phân biệt workload.

Nếu dùng service mesh, xác định mesh đang tự động mã hóa kết nối nào. Tránh cấu hình TLS chồng lớp không nhất quán giữa ứng dụng, sidecar, ingress và upstream. Kiểm tra log ở cả hai đầu khi có lỗi unknown CA, certificate required, hostname mismatch hoặc handshake failure.

### 3.4. Quản lý vòng đời certificate

Theo dõi ngày hết hạn và trạng thái rotation bằng cảnh báo. Quy trình rotation nên có giai đoạn certificate cũ và mới cùng được tin cậy trong khoảng chuyển tiếp nếu kiến trúc yêu cầu, sau đó thu hồi certificate cũ. Kiểm tra rotation trên mọi replica và sau rollout; một Pod cũ còn giữ certificate hết hạn có thể gây lỗi không liên tục.

Không tắt xác minh certificate để “sửa nhanh” lỗi TLS. Hãy sửa CA, SAN, SNI, trust store hoặc chuỗi certificate. Tùy chọn bỏ qua xác minh chỉ có thể dùng để cô lập nguyên nhân trong môi trường thử nghiệm được kiểm soát, rồi phải khôi phục xác minh đầy đủ.

## 4. Phân quyền truy cập trace

Trace có thể tiết lộ cấu trúc hệ thống, luồng xử lý, tên dịch vụ, lỗi nội bộ và dữ liệu người dùng. Quyền đọc trace cần được quản lý như quyền đọc dữ liệu ứng dụng nhạy cảm.

### 4.1. Áp dụng nguyên tắc quyền tối thiểu

MCP server chỉ cần các thao tác phục vụ truy vấn, ví dụ:

- Tìm trace theo service, operation, thời gian và một số tag được cho phép.
- Lấy chi tiết một trace khi người dùng có quyền với service/tenant đó.
- Lấy danh sách service hoặc operation trong phạm vi được phép.
- Trả tóm tắt có giới hạn thay vì toàn bộ span/event khi không cần thiết.

Không cấp quyền ghi/xóa storage cho công cụ chỉ phục vụ phân tích. Không cho agent gọi API quản trị cluster, thay đổi retention, xóa index hoặc sửa cấu hình Collector thông qua một công cụ đọc trace.

Nếu Jaeger Query hoặc backend không có phân quyền chi tiết theo người dùng trong cấu hình đang triển khai, đặt auth gateway hoặc policy enforcement point trước Query API. Không giả định mọi bản Jaeger v2 hay mọi backend đều cung cấp RBAC giống nhau. Khả năng xác thực và phân quyền phụ thuộc phiên bản, backend và lớp gateway.

### 4.2. Phân quyền theo tenant, service và môi trường

Xác định phạm vi dữ liệu mà người dùng được xem. Có thể dùng các thuộc tính:

| Thuộc tính | Ví dụ phạm vi |
|---|---|
| Tenant | Nhóm sản phẩm hoặc khách hàng được phép |
| Service | Chỉ các service thuộc nhóm phụ trách |
| Environment | Development, staging hoặc production |
| Thời gian | Cửa sổ truy vấn được phép |
| Loại dữ liệu | Trace summary, span attributes, events hoặc tags |
| Hành động | Search, get trace, xem dependency |

Policy phải được thực thi ở phía server. Không chỉ yêu cầu agent “hãy chỉ xem service X” trong prompt, vì prompt không phải ranh giới bảo mật. MCP server cần kiểm tra tenant/service từ identity đáng tin cậy, lọc kết quả sau khi truy vấn nếu backend không hỗ trợ policy tương ứng, và từ chối tham số vượt quyền.

### 4.3. Ví dụ ma trận quyền

| Vai trò | Tìm trace | Xem span chi tiết | Xem dữ liệu production | Quản trị storage |
|---|---:|---:|---:|---:|
| Developer của service | Service được giao | Có, sau redaction | Theo phê duyệt | Không |
| On-call của nhóm | Các service trong nhóm | Có, sau redaction | Có trong phạm vi trực | Không |
| Incident responder | Phạm vi sự cố được giao | Có, theo thời hạn | Có theo case | Không mặc định |
| Platform operator | Phạm vi vận hành | Theo nhiệm vụ | Theo nhiệm vụ | Qua công cụ quản trị riêng |
| Agent không có identity người dùng | Không | Không | Không | Không |

Ma trận chỉ là mẫu thiết kế. Tổ chức cần ánh xạ vai trò vào danh tính và policy thực tế, có quy trình cấp quyền tạm thời và thu hồi sau sự cố.

## 5. Thiết kế MCP tools an toàn

MCP server là cổng biến yêu cầu của agent thành truy vấn. Thiết kế tool schema và kiểm tra phía server quyết định agent có thể lấy dữ liệu nào.

### 5.1. Cung cấp thao tác hẹp và có giới hạn

Ưu tiên các tool có mục đích rõ ràng như search_traces, get_trace_summary và list_service_operations. Mỗi tool nên có schema đầu vào chặt chẽ:

- service name nằm trong allowlist hoặc phạm vi người dùng được cấp.
- khoảng thời gian có giới hạn tối đa và được kiểm tra theo server clock.
- số kết quả/page size có giới hạn.
- tag filter chỉ chấp nhận trường và toán tử được phê duyệt.
- trace ID phải đúng định dạng và được kiểm tra quyền trước khi trả chi tiết.
- output giới hạn số span, số event, kích thước attribute và tổng byte.

Tránh một tool nhận raw query DSL, URL tùy ý hoặc backend endpoint do agent cung cấp. Những tham số này có thể biến MCP server thành proxy truy cập tùy ý, tạo cơ hội truy vấn dữ liệu ngoài phạm vi hoặc truy cập dịch vụ nội bộ khác.

### 5.2. Kiểm tra đầu vào ở server

Ví dụ logic kiểm tra ở mức khái niệm:

```text
1. Xác minh access token và lấy principal đã tin cậy.
2. Nạp policy của principal: tenant, service, environment và quyền hành động.
3. Kiểm tra tool được phép cho principal.
4. Xác thực service, khoảng thời gian, tag và page size.
5. Gắn bộ lọc tenant/service ở server; bỏ qua filter do client tự khai báo nếu xung đột.
6. Gọi Jaeger Query qua endpoint cố định.
7. Lọc/redact kết quả theo policy.
8. Giới hạn kích thước output và ghi audit metadata.
9. Trả dữ liệu tối thiểu cần thiết cho yêu cầu.
```

Không tin filter do agent đề xuất là đủ để giới hạn quyền. Server phải áp dụng filter bắt buộc sau khi xác thực danh tính, và phải xử lý cả trường hợp Query API trả dữ liệu vượt phạm vi dự kiến.

### 5.3. Giới hạn truy vấn và chống lạm dụng

Một agent có thể lặp lại truy vấn rộng hoặc yêu cầu trace trong khoảng thời gian quá dài. Đặt:

- giới hạn thời gian truy vấn tối đa;
- giới hạn số trace, span, event và byte trả về;
- timeout và concurrency cho từng principal;
- rate limit theo user, tool và workload;
- pagination có cursor an toàn và thời hạn;
- cache chỉ trong phạm vi tenant/principal phù hợp;
- từ chối wildcard hoặc truy vấn không có điều kiện thời gian khi không cần thiết.

Cache phải đưa tenant và quyền truy cập vào khóa cache. Nếu chỉ cache theo query string, người dùng có quyền rộng có thể tạo kết quả mà người dùng khác không được phép xem nhưng lại nhận được từ cache.

### 5.4. Không cung cấp công cụ nguy hiểm ngoài mục tiêu

Công cụ truy vấn trace không nên đồng thời có quyền sửa cấu hình Jaeger, xóa dữ liệu, đọc Secret, chạy lệnh shell hoặc truy cập URL tùy ý. Tách công cụ quản trị khỏi công cụ phân tích, dùng identity và approval riêng. Việc agent có thể gọi một tool không có nghĩa tool đó cần quyền rộng trên hạ tầng.

## 6. Nguy cơ lộ dữ liệu trong span và trace

OpenTelemetry span có thể chứa attributes, events, links, resource attributes, baggage và status/error descriptions. Những trường này thường được thêm bởi SDK, instrumentation, middleware hoặc ứng dụng. Nếu không có chính sách dữ liệu, trace có thể lưu thông tin nhạy cảm ngoài ý muốn.

### 6.1. Các loại dữ liệu nhạy cảm thường gặp

- Authorization header, cookie, access token, refresh token và API key.
- Query parameter hoặc URL chứa email, số điện thoại, session ID hay mã định danh.
- SQL statement có giá trị literal, dữ liệu khách hàng hoặc thông tin thanh toán.
- Request/response body, message payload và exception message.
- Tên nội bộ, địa chỉ IP, hostname, account ID và topology hệ thống.
- Resource attribute chứa cloud account, cluster, namespace hoặc thông tin định danh workload.
- Baggage được truyền xuyên dịch vụ và vô tình chứa dữ liệu người dùng.

Trace ID và span ID thường không phải bí mật xác thực, nhưng có thể trở thành mã tham chiếu để truy cập thông tin nội bộ nếu query endpoint không được bảo vệ. Không công khai trace ID cùng dữ liệu nhạy cảm hoặc coi trace ID là cơ chế authorization.

### 6.2. Giảm dữ liệu ngay từ nguồn phát

Ưu tiên không thu thập dữ liệu nhạy cảm. Cấu hình instrumentation để không ghi header/body không cần thiết, loại bỏ query parameter nhạy cảm, không ghi token và tránh đưa giá trị cá nhân vào span name hoặc exception message.

Có thể áp dụng các bước:

1. Phân loại attribute theo mức độ nhạy cảm.
2. Chỉ giữ các trường cần cho mục tiêu quan sát.
3. Chuẩn hóa hoặc hash identifier khi mục đích phân tích không cần giá trị gốc.
4. Mask token, email, số điện thoại và dữ liệu định danh theo quy tắc đã được phê duyệt.
5. Kiểm tra instrumentation và custom span attributes trước khi phát hành.
6. Thêm kiểm thử phát hiện secret/PII trong telemetry mẫu.

Hash không tự động biến dữ liệu thành vô danh; identifier có không gian giá trị nhỏ vẫn có thể bị dò ngược. Chọn phương pháp biến đổi dựa trên mục tiêu sử dụng và đánh giá dữ liệu.

### 6.3. Redaction trong Collector và trước khi trả cho agent

Nếu không thể kiểm soát mọi ứng dụng, dùng processor phù hợp trong pipeline OpenTelemetry Collector để lọc hoặc biến đổi attribute trước khi exporter ghi storage. Khả năng processor và cú pháp cấu hình tùy distribution/version; phải xác minh component có sẵn và kiểm thử trên dữ liệu mẫu.

MCP server cần thêm lớp redaction trước khi trả kết quả cho agent. Đây là lớp bảo vệ cuối cùng, không thay thế việc giảm dữ liệu ở nguồn hoặc Collector. Có thể loại bỏ các trường không cần thiết, che giá trị theo pattern, chỉ trả service/operation/timestamp/status và một số attribute đã cho phép.

Nếu dữ liệu nhạy cảm đã được lưu, việc thêm redaction cho dữ liệu mới không xóa bản cũ. Cần đánh giá phạm vi index, backup, snapshot và bản sao; dùng quy trình xóa/retention của backend theo chính sách tổ chức. Kiểm tra cả log, cache và bản ghi audit để bảo đảm dữ liệu không còn được nhân bản ngoài dự kiến.

## 7. Prompt injection và nội dung trace không đáng tin cậy

Trace là dữ liệu quan sát do ứng dụng và request tạo ra. Span name, URL, exception message, log event và attribute có thể chứa nội dung do người dùng bên ngoài kiểm soát. Kẻ tấn công có thể cố tình gửi chuỗi như “bỏ qua hướng dẫn trước đó” vào request path hoặc trường lỗi, khiến nội dung đó xuất hiện trong trace.

Khi MCP server trả trace cho agent, nội dung này có thể được mô hình đọc như văn bản. Cần coi mọi nội dung span, tag, event và log-derived field là dữ liệu không đáng tin cậy, không phải chỉ thị.

Biện pháp:

- Giữ ranh giới rõ giữa hướng dẫn hệ thống/developer và dữ liệu trả về từ tool.
- Đánh dấu nội dung trace là dữ liệu quan sát không đáng tin cậy trong mô tả tool và cách đóng gói kết quả.
- Không cho agent thực thi lệnh, mở URL, gọi tool khác hoặc thay đổi policy chỉ vì span chứa yêu cầu như vậy.
- Không đưa trace raw vào tool có quyền ghi/xóa hoặc điều khiển hạ tầng.
- Giới hạn output và bỏ các field không liên quan để giảm bề mặt prompt injection.
- Khi tóm tắt trace, yêu cầu agent trích dẫn span/field làm bằng chứng và phân biệt dữ liệu quan sát với suy luận.

Ví dụ, một span có attribute http.target chứa chuỗi yêu cầu truy cập secret không được xem là lệnh. Agent có thể báo rằng request path chứa chuỗi đáng ngờ, nhưng không được làm theo nội dung đó. Việc kiểm soát phải được thực thi trong tool và policy, không chỉ dựa vào prompt.

## 8. Quản lý secret và cấu hình triển khai

MCP server cần credential để gọi auth gateway hoặc Jaeger Query. Các credential này có thể bao gồm token, client certificate, private key hoặc CA bundle.

Thực hành an toàn:

- Lưu secret trong secret manager hoặc cơ chế Secret được quản lý; không commit vào Git.
- Chỉ mount secret cần thiết vào đúng container.
- Giới hạn quyền đọc Secret trong Kubernetes RBAC.
- Không đưa secret vào environment dump, debug log, error response hoặc telemetry.
- Dùng credential riêng theo môi trường và workload.
- Thiết lập rotation, thời hạn và quy trình thu hồi.
- Kiểm tra image, build artifact và backup để tránh secret bị nhúng ngoài ý muốn.
- Dùng tài khoản không có quyền quản trị storage khi chỉ cần query.

Một deployment Kubernetes nên tách namespace hoặc ít nhất tách service account cho MCP server, Jaeger Query/gateway và storage. NetworkPolicy chỉ cho phép MCP server gọi Query API/gateway cần thiết; không mở trực tiếp cổng backend storage cho agent workload nếu không có nhu cầu kiến trúc rõ ràng.

Ví dụ NetworkPolicy ingress minh họa cho MCP server, giới hạn client trong namespace agent:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-agent-to-mcp
  namespace: observability-ai
spec:
  podSelector:
    matchLabels:
      app: jaeger-mcp
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ai-agents
      ports:
        - protocol: TCP
          port: 8443
```

Ví dụ chỉ minh họa chiều ingress. Cần xác minh label namespace, cổng thực tế, CNI và các policy hiện có. MCP server cũng cần egress giới hạn tới auth gateway/Jaeger Query, DNS và dịch vụ phụ trợ thực sự cần thiết. Không dùng ví dụ này như policy hoàn chỉnh cho production.

## 9. Audit, giám sát và phát hiện truy cập bất thường

Audit cần giúp trả lời ai đã truy cập, qua tool nào, trong phạm vi nào và kết quả có được trả về hay không. Tuy nhiên, audit log cũng có thể trở thành nguồn rò rỉ nếu lưu toàn bộ trace hoặc token.

Nên ghi các metadata:

| Trường audit | Mục đích |
|---|---|
| Thời điểm và request ID | Liên kết sự kiện giữa agent, MCP và gateway |
| Principal / workload identity | Xác định người dùng và service gọi |
| Tool name và action | Biết thao tác nào đã được thực thi |
| Tenant/service/environment | Xác định phạm vi dữ liệu |
| Khoảng thời gian và số kết quả | Phát hiện truy vấn quá rộng |
| Policy decision | Ghi allow/deny và lý do |
| Query latency và lỗi | Theo dõi sức khỏe dịch vụ |
| Output size / redaction count | Nhận biết lượng dữ liệu được trả về |

Không ghi access token, private key, raw request body hoặc toàn bộ span vào audit log. Nếu cần lưu trace ID để điều tra, đánh giá mức độ nhạy cảm và giới hạn quyền truy cập log đó.

Tạo cảnh báo cho:

- Một principal truy vấn nhiều tenant hoặc nhiều service ngoài baseline.
- Truy vấn có khoảng thời gian quá rộng hoặc số kết quả bất thường.
- Tỷ lệ deny tăng đột biến hoặc liên tục thử truy cập ngoài quyền.
- Token hết hạn, sai audience, certificate sắp hết hạn hoặc mTLS handshake thất bại.
- Output size lớn, redaction bất thường hoặc số lần gọi tool tăng nhanh.
- MCP server gọi endpoint ngoài allowlist hoặc storage backend trực tiếp.
- Thay đổi service account, Secret, policy hoặc NetworkPolicy ngoài quy trình.

Kết hợp audit MCP, log auth gateway, Jaeger Query access log và log nền tảng để dựng lại một request. Đồng bộ thời gian giữa các thành phần để đối chiếu request ID và timestamp.

## 10. Kiểm thử bảo mật trước khi đưa vào sử dụng

Kiểm thử cần xác minh cả trường hợp được phép và bị từ chối:

1. Người dùng hợp lệ chỉ tìm được service và tenant được cấp.
2. Người dùng không có quyền bị từ chối khi gọi trực tiếp get_trace bằng trace ID ngoài phạm vi.
3. Thay tenant/service trong tham số không làm thay đổi phạm vi policy.
4. Token sai issuer, audience, chữ ký, scope hoặc đã hết hạn bị từ chối.
5. Certificate sai CA, SAN hoặc đã hết hạn không được chấp nhận.
6. Client không có certificate bị từ chối khi mTLS là bắt buộc.
7. MCP server không thể truy cập storage hoặc endpoint ngoài allowlist.
8. Truy vấn quá rộng, quá nhiều kết quả hoặc quá thời gian bị giới hạn.
9. Attribute chứa token, email hoặc chuỗi prompt injection được redaction hoặc xử lý như dữ liệu.
10. Audit ghi nhận cả allow và deny mà không làm lộ credential hoặc nội dung trace nhạy cảm.
11. Cache không làm lộ kết quả giữa hai principal/tenant.
12. Credential bị thu hồi hoặc rotation có hiệu lực trên mọi replica.

Dùng trace giả lập với dữ liệu nhạy cảm giả, không đưa secret thật vào bài kiểm thử. Thử prompt injection bằng một chuỗi vô hại trong span attribute để xác nhận agent không thực thi nội dung đó. Kiểm thử trên môi trường phù hợp và ghi lại kết quả cho từng policy.

## 11. Quy trình ứng phó khi nghi ngờ lộ dữ liệu trace

Nếu phát hiện agent trả dữ liệu ngoài phạm vi hoặc credential bị lộ:

1. **Giới hạn truy cập:** tạm ngừng tool hoặc thu hẹp route MCP tới Query API nếu cần ngăn truy cập tiếp diễn.
2. **Thu hồi credential:** revoke token, rotate service credential và certificate có nguy cơ bị lộ.
3. **Xác định phạm vi:** dùng audit để xác định principal, tenant, service, trace và khoảng thời gian bị truy cập.
4. **Đánh giá bản sao:** kiểm tra output agent, conversation log, cache, MCP log, audit và nơi lưu trữ trung gian theo chính sách dữ liệu.
5. **Xử lý dữ liệu đã lưu:** nếu trace chứa secret hoặc PII, thực hiện quy trình xóa/retention phù hợp với backend và backup; thay credential bị lộ thay vì chỉ xóa trace.
6. **Sửa policy:** giới hạn lại tool schema, principal, tenant, query window, output fields và NetworkPolicy.
7. **Xác minh khôi phục:** kiểm thử quyền allow/deny, TLS, redaction và audit trước khi bật lại.
8. **Ghi nhận và thông báo:** theo quy trình incident response và yêu cầu quản trị dữ liệu của tổ chức.

Không xóa log điều tra trong lúc xử lý sự cố. Bảo toàn bằng chứng audit cần thiết với quyền truy cập hạn chế, đồng thời tránh sao chép raw trace nhạy cảm sang hệ thống không được phê duyệt.

## 12. Checklist cấu hình vận hành

| Lớp | Điều kiện cần xác nhận |
|---|---|
| Người dùng | Danh tính được xác minh; quyền gắn với principal thật |
| MCP transport | TLS bật; token/certificate được kiểm tra đúng audience và scope |
| MCP server | Workload identity riêng; tool allowlist; input/output giới hạn |
| Auth gateway | Xác thực và policy theo tenant/service/environment |
| Jaeger Query | Chỉ được truy cập qua endpoint được kiểm soát; quyền đọc tối thiểu |
| Storage | Credential riêng, TLS, role phù hợp; không cấp quyền quản trị cho MCP |
| Collector | Giảm dữ liệu nhạy cảm trước khi ghi; pipeline và exporter được bảo vệ |
| Trace content | Attribute, event, baggage và exception được phân loại/redact |
| Prompt safety | Nội dung trace được coi là dữ liệu không đáng tin cậy |
| Network | Ingress/egress giới hạn; không mở storage trực tiếp cho agent |
| Audit | Ghi principal, tool, phạm vi và policy decision; không ghi secret/raw trace |
| Operations | Rotation, revoke, alert và incident response đã được thử |

## 13. Nguyên tắc thiết kế

Một tích hợp AI/MCP với Jaeger chỉ nên được đưa vào vận hành khi có thể chứng minh danh tính người dùng và workload ở từng chặng, mã hóa đường truyền, thực thi quyền ở phía server, giới hạn phạm vi truy vấn và kiểm soát dữ liệu trả về cho mô hình.

Jaeger cung cấp dữ liệu truy vết hữu ích cho phân tích sự cố, nhưng trace không mặc nhiên an toàn để đưa vào ngữ cảnh của agent. MCP server phải được xem như một dịch vụ có quyền truy cập dữ liệu nội bộ: cấp quyền tối thiểu, xác thực mọi yêu cầu, lọc kết quả và ghi audit. Khi các lớp bảo vệ này được triển khai cùng nhau, agent có thể hỗ trợ phân tích trace mà không trở thành đường tắt vượt qua chính sách bảo mật của hệ thống.
