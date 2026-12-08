# Hạn chế truy cập endpoint quản trị, debug, profiling và AI

Jaeger v2 có nhiều endpoint phục vụ các mục đích khác nhau: nhận OTLP, truy vấn trace, kiểm tra health, xuất metrics, xem trạng thái nội bộ, thu thập profile và cung cấp công cụ phân tích trace cho AI agent. Các endpoint này không có cùng mức độ nhạy cảm. Nếu chỉ công khai Jaeger UI mà vô tình mở thêm cổng health, expvar, zPages, pprof, remote sampling hoặc API MCP, người ngoài có thể đọc dữ liệu vận hành, quan sát trạng thái tiến trình, thu thập profile hoặc truy vấn trace bằng một giao diện khác.

Nguyên tắc triển khai là phân loại endpoint theo chức năng, chỉ bind và publish những listener thật sự cần thiết, giới hạn nguồn truy cập bằng mạng riêng hoặc proxy có xác thực, và bảo vệ riêng từng giao thức. HTTP reverse proxy không tự bảo vệ Query gRPC, health endpoint hoặc pprof trên cổng khác. Tương tự, bật xác thực cho Jaeger UI không có nghĩa mọi extension quản trị và debug đều được bảo vệ theo cùng cách.

Bài học này lập bản đồ các endpoint quan trọng trong Jaeger v2, phân biệt management/health, debug/profiling, Query API và AI/MCP, sau đó hướng dẫn cấu hình bind address, TLS, authentication, NetworkPolicy và reverse proxy. Bạn cũng sẽ thực hành tắt AI khi không dùng, giới hạn AI theo nhóm người dùng, và xác minh rằng endpoint nội bộ không thể truy cập từ mạng không được phép.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân loại endpoint ingest, query, health, metrics, expvar, zPages, pprof, remote sampling và AI.
- Phân biệt Query HTTP với Query gRPC và hiểu vì sao cần bảo vệ cả hai.
- Nhận biết các cổng management của Jaeger v2 và các cổng chỉ xuất hiện khi extension được bật.
- Bind endpoint nội bộ vào loopback hoặc interface riêng.
- Không publish cổng debug/profiling qua public Service, LoadBalancer hoặc Ingress.
- Bật healthcheckv2, expvar, zPages và pprof theo nhu cầu có kiểm soát.
- Bảo vệ Query bằng TLS và authentication ở Jaeger hoặc reverse proxy.
- Bật authentication riêng cho AI/MCP khi cần.
- Tắt MCP/AI Assistant nếu hệ thống không sử dụng.
- Phân biệt authentication, authorization, tenant selection và session identity.
- Hạn chế quyền của AI agent và bảo vệ trace data mà agent có thể đọc.
- Kiểm tra cấu hình Docker/Kubernetes và xác minh endpoint không bị lộ.

## 1. Xác định tài sản và ranh giới tin cậy

Jaeger v2 được xây dựng trên OpenTelemetry Collector và có thể chạy theo nhiều role: collector, query, ingester hoặc all-in-one. Mỗi role mở những listener khác nhau tùy cấu hình. Trong triển khai tách biệt, Collector nhận span, Ingester đọc Kafka và ghi storage, còn Query cung cấp UI/API để đọc trace.

Các tài sản cần bảo vệ:

- **Trace data:** span attributes, events, exception messages, URL, user identifiers và thông tin nghiệp vụ.
- **Storage credentials:** thông tin xác thực Elasticsearch/OpenSearch, Cassandra, Kafka và Prometheus.
- **Control-plane settings:** sampling policies, endpoint cấu hình và topology dịch vụ.
- **Process internals:** goroutine stacks, heap profiles, runtime variables và trạng thái pipeline.
- **Identity context:** user, tenant, session và token được proxy hoặc agent chuyển tiếp.
- **AI tool results:** nội dung trace được MCP server trả về cho agent và các skill nội bộ mà agent có thể đọc.

Một endpoint chỉ đọc vẫn có thể nhạy cảm. MCP server không ghi trace nhưng có thể tìm kiếm trace, xem cấu trúc trace, critical path, span attributes, events và errors. Người có quyền gọi endpoint đó về thực chất có quyền đọc telemetry tương ứng với quyền của Query service.

```mermaid
flowchart TB
    subgraph Public["Vùng người dùng / mạng ngoài"]
      U["Browser / MCP client"]
    end
    subgraph Edge["Ranh giới truy cập"]
      P["Ingress / identity-aware proxy"]
    end
    subgraph Private["Mạng nội bộ observability"]
      Q["Jaeger Query HTTP + gRPC"]
      C["Collector / Ingester"]
      H["Health, metrics, expvar"]
      D["zPages / pprof"]
      A["AI MCP / Assistant"]
      S["Trace storage"]
    end
    U --> P
    P --> Q
    Q --> S
    C --> S
    H -. private scrape/probe .-> C
    D -. operator-only .-> C
    A --> Q
```

Không xem tất cả endpoint trên cùng tiến trình là cùng một vùng tin cậy. Cổng Query phục vụ người dùng có thể cần truy cập qua proxy; cổng pprof và zPages chỉ nên dành cho người vận hành; health endpoint chỉ cần cho probe; metrics endpoint chỉ cần cho hệ thống giám sát.

## 2. Bản đồ endpoint trong Jaeger v2

Bảng dưới đây tập hợp các cổng thường gặp trong tài liệu Jaeger v2.23. Cổng thực tế có thể đổi theo cấu hình, role và các extension được kích hoạt. Hãy kiểm tra cấu hình của đúng binary/container đang chạy thay vì suy luận từ một bản Jaeger v1 hoặc từ một chart khác.

| Cổng mặc định | Endpoint | Chức năng | Mức độ truy cập nên áp dụng |
|---:|---|---|---|
| 4317 | OTLP gRPC | Nhận span qua OTLP | Chỉ ứng dụng/Collector được phép gửi |
| 4318 | OTLP HTTP | Nhận span qua OTLP HTTP | Chỉ ứng dụng/Collector được phép gửi |
| 16686 | Query HTTP | Jaeger UI, Query API và các AI routes khi bật | Proxy có TLS/auth; không truy cập trực tiếp từ Internet |
| 16685 | Query gRPC | QueryService và API đọc trace | Mạng riêng hoặc gRPC TLS/auth |
| 13133 | `/status` | Healthcheckv2 | Chỉ probe và monitoring nội bộ |
| 8888 | `/metrics` | Metrics của Jaeger qua Prometheus scrape | Chỉ Prometheus/monitoring |
| 8889 | metrics/management của Ingester | Endpoint vận hành cho Ingester | Chỉ monitoring nội bộ |
| 27777 | `/` | expvar, biến runtime/process | Operator-only hoặc tắt nếu không cần |
| 1777 | `/debug/pprof/` | Go CPU/heap/goroutine profiling | Operator-only, bật tạm thời khi điều tra |
| 55679 | zPages, ví dụ `/debug/tracez` | Trạng thái nội bộ Collector | Operator-only hoặc tắt |
| 5778 | Remote Sampling HTTP | Cung cấp sampling strategy | Chỉ SDK/Collector cần truy vấn |
| 5779 | Remote Sampling gRPC | Cung cấp sampling strategy | Chỉ SDK/Collector cần truy vấn |
| 17270 | `/`, `/metrics` | Admin HTTP của Remote Storage | Chỉ health probe/monitoring |
| 17271 | Remote Storage gRPC | API storage nội bộ | Chỉ Jaeger components được phép |

Một số điểm cần nhớ:

- Jaeger v2 không dùng một admin port duy nhất giống mô hình Jaeger v1. Management/health/metrics được cung cấp qua các extension và telemetry listener riêng.
- Query HTTP và Query gRPC là hai listener riêng. Bảo vệ HTTP không tự động bảo vệ gRPC.
- pprof và zPages chỉ có khi extension tương ứng được cấu hình và kích hoạt.
- Remote Storage admin port chỉ xuất hiện khi chạy thành phần Remote Storage.
- Remote Sampling là API điều khiển sampling policy; không nên mở cho mọi workload nếu chỉ một nhóm SDK/Collector cần dùng.

### Đừng nhầm cổng của Jaeger v1 với Jaeger v2

Jaeger v1 có bảng admin port theo từng binary, ví dụ collector, query và ingester có các cổng riêng. Jaeger v2 dựa trên Collector framework và cấu hình endpoint theo extension/telemetry. Một manifest Docker/Kubernetes cũ có thể mở cổng v1 không còn đúng với cấu hình v2, hoặc bỏ sót các listener v2 mới.

Trước khi tạo Service hoặc Ingress, xác minh:

1. Role của tiến trình: collector, query, ingester hay all-in-one.
2. Extension nào có trong binary và được bật trong `service.extensions`.
3. Endpoint/port thực tế trong YAML.
4. Container image có biến môi trường làm đổi bind address hay không.
5. Service, hostPort, Ingress và NetworkPolicy đang publish những cổng nào.

## 3. Bind address quyết định ai có thể kết nối

Một endpoint bind vào `127.0.0.1` chỉ nhận kết nối từ loopback trong cùng network namespace. Bind vào IP interface riêng giới hạn kết nối theo interface đó. Bind vào `0.0.0.0` lắng nghe trên mọi IPv4 interface và thường có thể được truy cập từ các network interface mà firewall cho phép.

Ví dụ:

```yaml
extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: 127.0.0.1:13133

  expvar:
    endpoint: 127.0.0.1:27777

  zpages:
    endpoint: 127.0.0.1:55679

  pprof:
    endpoint: 127.0.0.1:1777
```

Các endpoint trên chỉ lắng nghe loopback trong tiến trình. Đây là lựa chọn tốt cho công cụ vận hành chạy cùng host hoặc khi dùng port-forward vào pod. Trong Kubernetes, kubelet hoặc monitoring agent có thể cần truy cập qua pod IP; khi đó có thể bind vào interface của pod nhưng phải giới hạn đường mạng bằng Service nội bộ và NetworkPolicy.

### Bind address không thay thế network policy

Bind `0.0.0.0` không có nghĩa endpoint bắt buộc public; nhưng nếu Service, hostPort hoặc routing cho phép, các workload khác có thể kết nối. Ngược lại, bind loopback có thể khiến probe từ bên ngoài pod không hoạt động.

Hãy kết hợp ba lớp:

1. **Listener:** bind vào interface hẹp nhất có thể.
2. **Network exposure:** không tạo public Service/Ingress cho endpoint nội bộ.
3. **Source authorization:** firewall hoặc NetworkPolicy chỉ cho phép nguồn cần thiết.

### Kiểm tra biến môi trường

Jaeger v2 cho phép tham chiếu biến môi trường trong YAML. Một số cấu hình container dùng `JAEGER_LISTEN_HOST` để đổi nhiều endpoint từ localhost sang `0.0.0.0`. Không giả định biến này chỉ ảnh hưởng OTLP receiver; hãy kiểm tra các extension health, expvar, zPages và remote sampling trong cấu hình nhúng của image.

Ví dụ cấu hình receiver:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

Nếu image đặt `JAEGER_LISTEN_HOST=0.0.0.0`, listener trong ví dụ sẽ mở trên mọi interface. Đừng áp dụng biến môi trường chung cho toàn bộ tiến trình nếu chỉ muốn mở một receiver; đặt endpoint riêng cho từng component khi cần phân vùng chính xác.

## 4. Quản lý healthcheckv2

Healthcheckv2 cung cấp endpoint để readiness/liveness probe kiểm tra trạng thái tiến trình. Jaeger v2.23 liệt kê HTTP port mặc định 13133 và đường dẫn `/status`. Có thể cấu hình extension như sau:

```yaml
extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: 0.0.0.0:13133
      status:
        enabled: true
        path: /status

service:
  extensions: [healthcheckv2]
```

Trong container, bind vào `0.0.0.0` có thể cần thiết để kubelet truy cập qua pod IP. Điều đó không yêu cầu tạo một public Service cho cổng 13133. Chỉ khai báo container port cho probe và giữ listener ngoài luồng Ingress người dùng.

Health endpoint nên trả ít thông tin nhất cần cho probe. Không dùng health response để trả cấu hình backend, credentials, topology hoặc chi tiết exception. Nếu healthcheckv2 được cấu hình có status/config path bổ sung, chỉ bật endpoint config khi thực sự cần và giới hạn nguồn truy cập.

### Kubernetes probe

Ví dụ:

```yaml
containers:
  - name: jaeger
    ports:
      - name: health
        containerPort: 13133
        protocol: TCP
    readinessProbe:
      httpGet:
        path: /status
        port: health
      initialDelaySeconds: 5
      periodSeconds: 10
    livenessProbe:
      httpGet:
        path: /status
        port: health
      initialDelaySeconds: 15
      periodSeconds: 20
```

Đây là đoạn minh họa cho probe, không phải Deployment hoàn chỉnh. Xác minh status semantics của healthcheckv2 và cấu hình readiness/liveness phù hợp với startup time, storage dependency và cách cluster của bạn xử lý probe. Không để probe lặp quá nhanh khiến một backend chậm tạm thời tạo restart storm.

## 5. Giới hạn metrics và expvar

Metrics endpoint thường được scrape bởi Prometheus-compatible monitoring system. Jaeger v2.23 liệt kê cổng 8888 cho metrics và 8889 cho Ingester. Endpoint metrics có thể để lộ service names, số lượng request, lỗi, trạng thái component, queue và thông tin vận hành. Đây không phải dữ liệu trace đầy đủ nhưng vẫn có giá trị đối với người muốn dò cấu trúc hoặc tải hệ thống.

Cấu hình Prometheus pull reader có thể dùng địa chỉ loopback khi Prometheus chạy cùng network namespace, hoặc IP nội bộ nếu Prometheus scrape từ pod khác:

```yaml
service:
  telemetry:
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 127.0.0.1
                port: 8888
```

Nếu Prometheus ở pod riêng, bind host phù hợp với pod network nhưng chỉ cho phép namespace/ServiceAccount monitoring truy cập. Không đưa `/metrics` lên Ingress public chỉ để tiện kiểm tra bằng trình duyệt.

### expvar

expvar cung cấp process-level variables theo chuẩn Go, thường trên cổng 27777 và đường dẫn `/`. Nó có thể tiết lộ thông tin runtime hoặc trạng thái nội bộ mà không cần quyền đọc trace. Chỉ bật khi hệ thống giám sát thực sự dùng nó và không publish ra mạng người dùng.

```yaml
extensions:
  expvar:
    endpoint: 127.0.0.1:27777

service:
  extensions: [expvar]
```

Nếu chỉ dùng Prometheus metrics, không cần bật expvar chỉ vì endpoint có sẵn trong một cấu hình mẫu. Mỗi listener bổ sung đều tạo thêm một bề mặt truy cập cần quản lý.

## 6. Giới hạn zPages và pprof

zPages và pprof là công cụ chẩn đoán mạnh, nên được xem như endpoint đặc quyền.

### zPages

zPages phơi bày trạng thái nội bộ của OpenTelemetry Collector để hỗ trợ điều tra receiver/exporter và pipeline. Trang `/debug/tracez` có thể hiển thị hoạt động trace, span và lỗi nội bộ. Dữ liệu này có thể tiết lộ service, operation, thời điểm xử lý và thông tin vận hành.

Ví dụ:

```yaml
extensions:
  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [zpages]
```

Nếu extension được bật, chỉ truy cập từ host hoặc mạng debug nội bộ. Không thêm cổng zPages vào public Ingress. Trong production, cân nhắc tắt hẳn và chỉ bật qua một lần rollout có thời hạn khi cần điều tra.

### pprof

pprof cung cấp Go runtime profiling, thường qua `/debug/pprof/`, bao gồm CPU profile, heap profile, goroutine và các profile khác. Profile có thể tiết lộ stack, tên hàm, đường dẫn, kích thước dữ liệu, trạng thái goroutine và hành vi xử lý. Việc thu profile cũng tiêu thụ CPU, bộ nhớ hoặc I/O; một endpoint mở cho nhiều người có thể bị lạm dụng để gây tải.

Ví dụ:

```yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [pprof]
```

Không để pprof lắng nghe trên public interface nếu không có lớp bảo vệ riêng. Khi cần profile từ pod, dùng port-forward hoặc một đường truy cập operator-only, giới hạn thời gian và lưu file profile trong vùng bảo vệ vì file có thể chứa thông tin nhạy cảm.

### Tắt extension khi không cần

Chỉ khai báo component trong `extensions` chưa chắc đã bật nó; OpenTelemetry Collector yêu cầu extension xuất hiện trong `service.extensions`. Nếu không dùng zPages hoặc pprof, bỏ chúng khỏi cả cấu hình và danh sách enable. Kiểm tra component thực sự đang chạy bằng log khởi động và danh sách cổng mở.

## 7. Phân biệt Query HTTP và Query gRPC

Query HTTP mặc định dùng cổng 16686, phục vụ Jaeger UI và Query API. Query gRPC mặc định dùng cổng 16685 và cung cấp QueryService. Cả hai đều có khả năng đọc trace data.

Nếu đặt NGINX/Ingress trước cổng 16686 mà để cổng 16685 truy cập từ mạng khác, client có thể bỏ qua proxy và gọi Query gRPC trực tiếp. Vì vậy, chính sách bảo vệ phải áp dụng riêng cho từng listener.

### Bảo vệ Query HTTP

Có hai cách phổ biến:

- Reverse proxy/identity-aware proxy kết thúc TLS, xác thực người dùng và giới hạn nhóm được phép.
- Query server dùng authenticator và TLS trực tiếp.

Ví dụ dùng Basic Auth tích hợp:

```yaml
extensions:
  basicauth/query:
    htpasswd:
      file: /etc/jaeger/query.htpasswd

  jaeger_query:
    http:
      endpoint: 0.0.0.0:16686
      auth:
        authenticator: basicauth/query
      tls:
        cert_file: /etc/jaeger/tls/server.crt
        key_file: /etc/jaeger/tls/server.key
        min_version: "1.2"

service:
  extensions: [basicauth/query, jaeger_storage, jaeger_query]
```

File htpasswd và private key phải được mount từ Secret/secret provider với quyền filesystem tối thiểu. Basic Auth phải đi cùng TLS để credentials không bị gửi dạng rõ trên mạng. Trong cấu hình hoàn chỉnh, bảo vệ Query gRPC riêng nếu listener đó được mở.

### Bảo vệ Query gRPC

Có thể bind gRPC vào loopback/private interface nếu chỉ thành phần cùng host hoặc cùng pod cần truy cập. Nếu client ở pod khác, dùng TLS/mTLS và authenticator theo cấu hình Jaeger v2.23:

```yaml
extensions:
  jaeger_query:
    grpc:
      endpoint: 0.0.0.0:16685
      auth:
        authenticator: basicauth/query
      tls:
        cert_file: /etc/jaeger/tls/server.crt
        key_file: /etc/jaeger/tls/server.key
        min_version: "1.2"
```

HTTP reverse proxy không tự bảo vệ gRPC listener. Nếu không cần truy cập gRPC từ bên ngoài Jaeger Query, đừng publish cổng 16685 qua Service public hoặc LoadBalancer.

### gRPC reflection

Jaeger gRPC service có thể bật reflection để client liệt kê service và mô tả API. Reflection hữu ích cho phát triển và kiểm tra, nhưng cũng giúp người truy cập khám phá giao diện của Query. Hãy coi nó là một phần của bề mặt Query gRPC và áp dụng cùng chính sách xác thực, TLS và mạng riêng.

## 8. Đặt reverse proxy trước Jaeger UI

Reverse proxy hữu ích khi cần SSO/OIDC, group-based access, rate limiting và audit. Tuy nhiên, proxy chỉ có tác dụng khi client không thể truy cập trực tiếp Query listener để bỏ qua nó.

Mô hình:

```mermaid
flowchart LR
    B["Browser / MCP client"] --> P["Ingress / OIDC proxy"]
    P -->|TLS + identity| Q["Jaeger Query :16686"]
    G["gRPC client nội bộ"] -->|mTLS| R["Query gRPC :16685"]
    M["Prometheus"] -->|private scrape| T["Metrics :8888"]
    O["Operator"] -->|port-forward| D["pprof / zPages"]
```

Cấu hình vận hành cần:

- Terminate TLS ở proxy hoặc Query server.
- Xác thực người dùng bằng OIDC/SSO hoặc cơ chế phù hợp.
- Giới hạn nhóm được phép đọc trace.
- Chặn truy cập trực tiếp từ client đến Query pod/port.
- Forward đúng path prefix theo `jaeger_query.base_path`.
- Giữ các header xác thực/identity do proxy kiểm soát.
- Không route health, metrics, expvar, zPages hoặc pprof qua public host.
- Với MCP, forward GET/POST/DELETE, `Mcp-Session-Id`, `MCP-Protocol-Version` và SSE response không buffering.

Nếu proxy chạy cùng host và kết nối upstream qua loopback, MCP có DNS-rebinding guard. Khi proxy gửi `Host` công khai trong khi upstream connection đi đến loopback, Jaeger có thể trả `403 invalid Host header`. Ưu tiên đặt Host upstream thành `127.0.0.1` hoặc `localhost` theo hướng dẫn Jaeger; chỉ tắt localhost protection khi đã hiểu rủi ro và có kiểm soát thay thế.

## 9. AI/MCP là một bề mặt đọc trace riêng

Jaeger v2.23 có hai bề mặt AI được phục vụ bởi `jaeger_query` trên cùng Query HTTP listener:

- MCP server: `/api/ai/mcp/`, dùng Streamable HTTP để agent tìm trace, xem cấu trúc trace, critical path và chi tiết span.
- AI Assistant chat gateway: `/api/ai/chat`, nhận AG-UI request và chuyển tiếp đến agent do operator vận hành qua ACP.

Hai endpoint không có port riêng. Chúng chia sẻ cổng Query HTTP mặc định 16686 với UI và Query API. Người có thể truy cập query listener có thể tiếp cận các route AI nếu chúng được bật và không bị policy chặn.

MCP endpoint không có TLS hoặc authenticator mặc định ở cấp endpoint. Vì vậy, không publish endpoint MCP ra mạng remote agent trước khi đặt TLS/authentication và giới hạn nhóm người dùng. Một agent có thể đọc trace attributes, events và error messages; read-only vẫn là quyền nhạy cảm.

### Kiểm tra AI có đang bật hay không

Trong cấu hình tường minh, block `jaeger_query.ai` điều khiển MCP và Assistant. Có block `mcp` là bật MCP; `agent_url` trỏ đến ACP agent. Nếu chỉ muốn MCP mà không muốn chat assistant, đặt `agent_url: ""`.

Ví dụ chỉ bật MCP:

```yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp: {}
```

Nếu không dùng AI, bỏ block `ai` khỏi cấu hình tường minh. Với embedded all-in-one configuration, kiểm tra cấu hình nhúng của đúng image; tài liệu Jaeger v2.23 nêu cấu hình all-in-one có thể bật MCP. Có thể tắt bằng override:

```bash
jaeger --set extensions.jaeger_query.ai.enabled=false
```

Không suy luận rằng AI đang tắt chỉ vì không thấy nút chat trên UI. Kiểm tra endpoint thực tế: khi MCP bị tắt, yêu cầu initialize tới route MCP phải không còn được phục vụ (thường trả 404), trong khi UI/Query API vẫn hoạt động.

## 10. Bật authentication riêng cho AI/MCP

Nếu UI và Query API cần phục vụ một nhóm rộng hơn, còn AI chỉ dành cho một nhóm nhỏ, Jaeger v2.23 có `jaeger_query.ai.auth`. Cấu hình này áp dụng cho MCP endpoint, chat endpoint và trạng thái UI hiển thị chat panel, không thay thế authentication cho toàn bộ Query listener.

Ví dụ dùng Basic Auth riêng cho AI clients:

```yaml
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
```

Cấu hình này minh họa việc gate AI surfaces; nó không tự bảo vệ UI hoặc toàn bộ Query API. Basic Auth authenticator trả 401 mà không gửi `WWW-Authenticate` challenge, vì vậy browser không tự bật hộp thoại đăng nhập và panel chat có thể bị ẩn với mọi browser user. Với trải nghiệm SSO/group-based, dùng identity-aware proxy hoặc authenticator tùy chỉnh phù hợp với cách browser gửi session/header.

### Hai mức authorization cần phân biệt

- **Route authorization:** ai được gọi MCP hoặc chat endpoint. Có thể dùng `ai.auth`.
- **Data authorization:** người dùng được xem trace nào, tenant nào và attributes nào. Cần thực thi ở query interceptor hoặc lớp kiểm soát dữ liệu tương ứng.

Nếu chỉ chặn route AI mà để người dùng có quyền Query rộng, họ vẫn có thể đọc trace qua UI/API. Nếu chỉ xác thực người dùng mà không lọc dữ liệu, agent vẫn có thể nhận telemetry ngoài phạm vi người đó được phép xem.

## 11. Bảo vệ tenant, session và identity forwarding

Jaeger Query hỗ trợ multi-tenancy. Khi bật, MCP request cần gửi tenant header, mặc định là `x-tenant`. Header chọn tenant nhưng không chứng minh người gửi được quyền sử dụng tenant đó. Proxy phải xác thực caller và kiểm tra tenant allowlist/authorization trước khi chuyển request.

Các quy tắc cần giữ:

- Không tin tenant header do client tự gửi nếu proxy chưa xác thực và chuẩn hóa.
- Chỉ chấp nhận tenant trong danh sách được phép.
- Không dùng tenant header như một credential.
- Mỗi identity/tenant dùng session riêng.
- `Mcp-Session-Id` là định danh phiên, không phải token xác thực.
- Không chia sẻ session ID giữa người dùng hoặc tenant khác nhau.
- Khi identity hoặc tenant thay đổi, tạo session mới.

MCP transport mặc định stateful; session giữ tenant và identity của request tạo session. Session idle hết hạn sau một khoảng thời gian do Jaeger quy định. Nếu load balancer chạy nhiều Query replicas, cần session affinity hoặc chế độ stateless cho shared MCP endpoint theo hướng dẫn Jaeger.

### Forward identity tới AI agent

AI Assistant có thể cần chuyển identity người dùng sang agent để audit hoặc áp dụng chính sách phía agent. Jaeger có `header_forwarding` để chuyển một số request headers. Chỉ forward header mà proxy đã xác thực và tự đặt; proxy phải xóa mọi header cùng tên do client gửi lên trước khi chèn giá trị đáng tin cậy.

Ví dụ:

```yaml
extensions:
  jaeger_query:
    header_forwarding:
      - http_name: X-Identity-Token
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        X-Secret-Key: ${env:AGENT_SHARED_SECRET}
      mcp: {}
```

Hai nhóm header có hướng khác nhau:

- `agent_headers` là credential Jaeger gửi khi kết nối outbound tới ACP agent.
- `header_forwarding` là identity từ request inbound được Jaeger chuyển tiếp tới agent.

Credential cho kết nối Jaeger → agent không tự động xác thực request agent → MCP endpoint. MCP client vẫn cần credentials và CA trust của Query endpoint.

### Turn-scoped MCP endpoint

AI Assistant tạo một MCP endpoint theo từng chat turn, ví dụ `/api/ai/mcp/<id>/`, để agent gọi tool trong lượt đó. Theo tài liệu bảo mật Jaeger v2.23, endpoint theo turn này không được `ai.auth` bảo vệ. Không giả định bật `ai.auth` là mọi route MCP đã được bao phủ.

Hãy giữ Query listener trong mạng riêng, chỉ cho agent/gateway được phép kết nối và xác minh policy của toàn bộ query HTTP surface. Nếu triển khai nhiều Query replicas, endpoint theo turn còn phụ thuộc route đến đúng process sở hữu session; cần tuân theo hướng dẫn AI Assistant về base URL và routing.

## 12. Hạn chế Remote Sampling và Remote Storage

### Remote Sampling

Remote Sampling API cung cấp sampling strategies cho SDK hoặc Collector. Jaeger v2 có HTTP/gRPC endpoints mặc định thường dùng cổng 5778 và 5779 khi extension được bật. Endpoint này ảnh hưởng quyết định sampling ở ứng dụng; người có thể thay đổi hoặc đọc policy có thể tác động đến lượng telemetry được thu thập.

- Chỉ mở cho SDK/Collector cần lấy sampling policy.
- Bật TLS/mTLS nếu kết nối qua network.
- Không publish ra public Ingress nếu không cần.
- Dùng firewall/NetworkPolicy giới hạn nguồn.
- Tách credential sampling khỏi credential Query/Storage.
- Theo dõi thay đổi sampling strategy và lỗi kết nối.

### Remote Storage

Remote Storage component cung cấp gRPC API ở cổng 17271 và HTTP admin ở 17270. Admin HTTP có health check tại `/` và metrics tại `/metrics`. Đây là giao diện vận hành nội bộ, không phải endpoint người dùng.

- Cổng 17271 chỉ cho Jaeger component cần truy cập storage API.
- Cổng 17270 chỉ cho health probe và monitoring.
- Không đưa admin HTTP vào public Ingress.
- Dùng TLS/network isolation phù hợp với topology.
- Không xem tenant header là authentication cho Remote Storage.

Nếu Query/Collector dùng custom storage server, kiểm tra cả gRPC API và admin port; bảo vệ cổng HTTP health/metrics không thay thế bảo vệ gRPC storage API.

## 13. NetworkPolicy cho Kubernetes

Một cách triển khai dễ kiểm soát là tạo Service riêng cho Query HTTP, Service riêng cho OTLP và giữ management/debug listener không có Service public. Prometheus và kubelet probe cần đường truy cập phù hợp, còn browser chỉ đi qua Ingress.

Mô hình Service:

| Service | Cổng | Nguồn được phép |
|---|---:|---|
| jaeger-query | 16686 | Ingress/identity proxy |
| jaeger-otlp | 4317, 4318 | Application namespaces/OTel Collectors |
| jaeger-health | 13133 | Kubelet probe/monitoring nội bộ |
| jaeger-metrics | 8888 | Prometheus |
| jaeger-debug | 1777, 55679, 27777 | Không tạo thường trực; chỉ operator khi cần |
| jaeger-query-grpc | 16685 | Workload nội bộ được cấp quyền |

Ví dụ NetworkPolicy minh họa chỉ cho monitoring namespace truy cập metrics port:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-allow-monitoring-metrics
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
      ports:
        - protocol: TCP
          port: 8888
```

Đây là policy mẫu cho một luồng metrics; nếu namespace có default-deny, cần thêm rule riêng cho Ingress, OTLP, health probe, storage và gRPC theo kiến trúc thực tế. Không áp dụng nguyên mẫu rồi khóa nhầm đường ingest hoặc probe.

### Lưu ý về kubelet probe

NetworkPolicy xử lý traffic từ node/kubelet khác nhau tùy CNI. Khi health endpoint bind vào pod interface, kiểm tra probe thực tế sau khi bật policy. Có thể cần rule hoặc cách probe phù hợp với nền tảng. Không mở health endpoint ra toàn bộ cluster chỉ để khắc phục probe; xác định đúng nguồn và cổng trước.

### Không publish debug port

Không thêm `1777`, `55679`, `27777` hoặc `13133` vào public LoadBalancer/Ingress. Nếu operator cần debug từ máy cá nhân, dùng Kubernetes port-forward hoặc bastion đã xác thực, và chỉ mở endpoint trong thời gian xử lý.

## 14. Docker và container port publishing

Trong Docker, chỉ map các cổng thật sự cần dùng. Ví dụ triển khai chỉ cho UI và OTLP:

```bash
docker run --rm --name jaeger   -p 16686:16686   -p 4317:4317   -p 4318:4318   jaegertracing/jaeger:2.23.0
```

Đây chỉ là ví dụ minh họa; cần cấu hình TLS/auth cho Query và OTLP theo môi trường. Không thêm `-p 13133:13133`, `-p 1777:1777`, `-p 55679:55679` hoặc `-p 27777:27777` trừ khi có nhu cầu vận hành được phê duyệt.

Nếu cần truy cập local-only, bind host port vào loopback:

```bash
docker run --rm --name jaeger   -p 127.0.0.1:16686:16686   -p 127.0.0.1:4317:4317   jaegertracing/jaeger:2.23.0
```

Host port loopback không làm endpoint public trên host interface khác. Tuy nhiên, vẫn cần kiểm tra Docker network, container listener và các network route khác.

## 15. Quy trình bật profiling tạm thời

Profiling chỉ nên được bật khi có câu hỏi vận hành cụ thể, ví dụ CPU tăng, heap tăng hoặc goroutine bị kẹt.

Quy trình an toàn:

1. Mở incident/ticket và ghi lý do cần profile.
2. Chọn đúng pod/instance cần đo; không bật pprof trên toàn bộ replica nếu chưa cần.
3. Bật pprof với bind address nội bộ.
4. Dùng port-forward hoặc bastion để kết nối.
5. Thu profile trong khoảng thời gian ngắn, có giới hạn.
6. Lưu file profile trong vùng có kiểm soát quyền truy cập.
7. Xóa file sau khi phân tích theo retention policy.
8. Tắt extension hoặc đóng đường mạng debug.
9. Xác nhận cổng không còn lắng nghe hoặc không còn route đến.
10. Ghi kết quả và người thực hiện vào ticket.

Ví dụ port-forward:

```bash
kubectl -n observability port-forward pod/jaeger-query-0 1777:1777
```

Sau đó công cụ pprof có thể kết nối tới localhost của máy operator. Không publish cổng pprof bằng Ingress chỉ để một người lấy profile.

### Bảo vệ profile artifact

File CPU/heap/goroutine profile có thể cho thấy tên hàm, stack, đường dẫn và dấu vết dữ liệu runtime. Coi profile như artifact vận hành nhạy cảm: lưu ở vị trí có ACL, không upload vào issue công khai và không đính kèm vào ticket bên ngoài nếu chưa rà soát.

## 16. Xác minh cấu hình và kiểm tra endpoint

Sau khi thay đổi, cần xác minh cả cấu hình lẫn đường mạng thực tế.

### Kiểm tra component và listener

- Xác nhận extension có trong binary và được bật trong `service.extensions`.
- Đọc startup logs để biết endpoint thực tế đã bind.
- Kiểm tra port listening bên trong pod/container.
- Kiểm tra Service, Ingress, hostPort và LoadBalancer.
- Kiểm tra NetworkPolicy và firewall.
- Kiểm tra image environment variables có đổi bind address không.

### Kiểm tra từ hai vị trí

Thực hiện cùng một phép thử từ:

1. Một pod/host được phép truy cập.
2. Một pod/host không được phép truy cập.

Kết quả mong đợi:

| Endpoint | Nguồn hợp lệ | Nguồn không hợp lệ |
|---|---|---|
| Query HTTP | Auth thành công qua proxy | Bị chặn hoặc 401 |
| Query gRPC | mTLS/auth hợp lệ hoặc private network | Không thể kết nối |
| Health | Probe/monitoring truy cập | Workload ngoài policy bị chặn |
| Metrics | Prometheus scrape thành công | Không thể truy cập |
| pprof/zPages/expvar | Operator qua tunnel khi bật | Bị chặn từ user network |
| MCP/AI | Client được xác thực và được phép | 401/403 hoặc route disabled |

Không chỉ kiểm tra HTTP status. Một endpoint có thể bị proxy trả trang HTML 200 dù backend không hoạt động; hãy kiểm tra nội dung phản hồi và log backend.

### Kiểm tra AI routes

- Nếu AI tắt, MCP initialize phải không được phục vụ.
- Nếu AI bật, request không có credentials phải bị từ chối theo policy.
- Client hợp lệ phải gửi credentials trên mọi request.
- Tenant không hợp lệ phải bị từ chối.
- Session ID không được tái sử dụng giữa identity/tenant.
- Query listener không thể bị truy cập trực tiếp để bỏ qua proxy.
- Turn-scoped MCP endpoint không được coi là đã bảo vệ chỉ vì bật `ai.auth`.

## 17. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Health probe thất bại sau khi bind localhost | Kubelet truy cập qua pod IP | Bind pod interface, giới hạn bằng network policy và kiểm tra probe |
| Prometheus không scrape được | Metrics listener chỉ bind loopback hoặc policy chặn | Kiểm tra bind address, Service và nguồn monitoring |
| pprof mở được từ mạng người dùng | Debug port được publish hoặc bind all interfaces | Gỡ Service/Ingress, bind private và áp dụng NetworkPolicy |
| zPages hiển thị dữ liệu nội bộ cho mọi người | Listener debug không được giới hạn | Tắt extension hoặc chuyển sang operator-only |
| UI được bảo vệ nhưng Query gRPC vẫn mở | Proxy chỉ bảo vệ HTTP 16686 | Bảo vệ 16685 bằng mTLS/auth hoặc private network |
| MCP truy cập được dù UI không hiện chat | Route AI vẫn được bật ở backend | Kiểm tra `ai` config và gọi trực tiếp endpoint để xác minh |
| AI auth không cho browser hiện panel | Basic Auth không có WWW-Authenticate challenge | Dùng identity-aware proxy/custom authenticator phù hợp browser |
| AI agent bị 401 | MCP client thiếu credential/CA trust | Cấu hình credentials và trust CA trên client |
| Agent không kết nối được MCP khi Query dùng TLS | `mcp.base_url` sai hoặc chưa cấu hình | Đặt scheme/authority mà agent thực sự truy cập được |
| MCP trả 404 session not found sau load balancer | Stateful session sang replica khác | Bật session affinity hoặc `stateless: true` cho shared endpoint |
| Tenant header hợp lệ nhưng vẫn truy cập sai dữ liệu | Header chỉ chọn tenant, không xác thực caller | Enforce tenant authorization ở proxy/query interceptor |
| Reverse proxy trả 403 invalid Host header | Loopback upstream nhưng giữ public Host | Rewrite upstream Host hoặc đánh giá guard theo hướng dẫn Jaeger |
| Remote Storage admin port bị lộ | Port 17270 được map vào public network | Gỡ public mapping, chỉ cho health/metrics nội bộ |
| Cổng debug vẫn mở dù bỏ khỏi YAML | Config nhúng hoặc biến môi trường bật extension | Kiểm tra effective config và startup logs, restart theo rollout |

## 18. Bài thực hành: cô lập endpoint quản trị và AI

Mục tiêu: triển khai Jaeger Query sao cho người dùng chỉ truy cập UI qua proxy, monitoring đọc metrics, probe kiểm tra health và operator mới được phép profiling.

### Bước 1 — Lập danh sách endpoint

Ghi role, port, path, bind address và consumer cho từng endpoint. Đánh dấu endpoint nào cần thiết ở production và endpoint nào chỉ bật khi điều tra.

### Bước 2 — Chọn đường public

Chỉ publish Query HTTP qua Ingress/identity proxy. Cấu hình TLS và SSO. Giữ Query gRPC private nếu không có client bên ngoài cần dùng.

### Bước 3 — Cô lập management

Bind healthcheckv2 vào interface pod để probe truy cập. Chỉ cho Prometheus namespace truy cập metrics. Không tạo Service public cho expvar, zPages hoặc pprof.

### Bước 4 — Tắt AI nếu không dùng

Bỏ block `ai` khỏi cấu hình hoặc dùng `--set extensions.jaeger_query.ai.enabled=false` với embedded config. Kiểm tra MCP route không còn phục vụ.

### Bước 5 — Bật AI cho nhóm thử nghiệm

Nếu có nhu cầu, bật MCP/Assistant và cấu hình `ai.auth` hoặc identity-aware proxy. Dùng tài khoản thử nghiệm riêng, không dùng credential của Query administrator cho mọi agent.

### Bước 6 — Kiểm tra data authorization

Tạo hai user hoặc tenant với quyền khác nhau. Xác nhận query interceptor/proxy policy ngăn người dùng xem trace ngoài phạm vi được cấp. Không chỉ kiểm tra route trả 401.

### Bước 7 — Kiểm tra debug access

Từ pod operator, dùng port-forward đến pprof/zPages nếu đã bật. Từ pod ứng dụng bình thường, xác nhận kết nối bị chặn.

### Bước 8 — Kiểm tra bypass

Thử truy cập trực tiếp Query pod IP và Query gRPC từ mạng không được phép. Kết nối phải bị chặn; không được bỏ qua proxy bằng cách gọi Service nội bộ.

### Bước 9 — Thu hồi quyền tạm thời

Tắt pprof/zPages nếu chỉ bật cho bài thực hành, xóa port-forward, thu hồi token thử nghiệm và kiểm tra lại Service/NetworkPolicy.

Kết quả mong đợi: người dùng được phép truy cập UI qua proxy; Prometheus và kubelet probe chỉ dùng endpoint riêng; debug/profiling không truy cập được từ application/user network; AI chỉ hoạt động khi được bật và được xác thực.

## 19. Checklist production

- [ ] Đã lập danh sách endpoint theo role và phiên bản Jaeger.
- [ ] Không dùng bảng port Jaeger v1 để quyết định exposure cho Jaeger v2.
- [ ] Query HTTP 16686 được bảo vệ bằng TLS và authentication.
- [ ] Query gRPC 16685 được bảo vệ riêng hoặc chỉ bind private.
- [ ] gRPC reflection được xem là một phần bề mặt Query.
- [ ] Healthcheckv2 13133 chỉ cho probe/monitoring.
- [ ] Metrics 8888/8889 chỉ cho hệ thống giám sát nội bộ.
- [ ] expvar 27777 không public.
- [ ] zPages 55679 không public.
- [ ] pprof 1777 chỉ bật tạm thời và operator-only.
- [ ] Remote Sampling 5778/5779 chỉ cho client cần dùng và có TLS/mTLS phù hợp.
- [ ] Remote Storage admin 17270 chỉ cho probe/monitoring.
- [ ] Remote Storage gRPC 17271 chỉ cho Jaeger components được phép.
- [ ] Không publish debug ports qua LoadBalancer hoặc Ingress.
- [ ] Container port publishing chỉ mở cổng cần thiết.
- [ ] NetworkPolicy giới hạn source theo namespace/identity.
- [ ] AI/MCP được tắt nếu không dùng.
- [ ] Nếu bật AI, đã cấu hình authentication/TLS và group authorization.
- [ ] Không nhầm `ai.auth` với data-level authorization.
- [ ] Tenant header được xác thực ở proxy; session ID không được coi là credential.
- [ ] Turn-scoped MCP endpoint đã được tính đến trong threat model.
- [ ] Proxy chặn direct access và xử lý đúng MCP headers/SSE.
- [ ] Credential, certificate và profile artifact được quản lý như dữ liệu nhạy cảm.
- [ ] Đã kiểm tra endpoint từ cả nguồn được phép và không được phép.
- [ ] Có quy trình bật/tắt profiling tạm thời và audit.

## Kết luận

Bảo vệ Jaeger v2 cần phân vùng từng listener theo chức năng. Query HTTP và gRPC đọc trace nên có TLS/authentication; health và metrics chỉ phục vụ probe/monitoring; expvar, zPages và pprof là endpoint nội bộ đặc quyền; Remote Sampling và Remote Storage cần giới hạn theo workload. AI/MCP dùng chung Query HTTP listener và có thể đọc span attributes, events và errors, vì vậy phải được tắt khi không dùng hoặc bảo vệ bằng authentication, tenant authorization và policy dữ liệu. Bind address, Service exposure, NetworkPolicy và reverse proxy phải phối hợp để không có đường truy cập vòng qua lớp xác thực.

## Tài liệu tham khảo

- [Jaeger v2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger v2.23 — Deployment and Management Ports](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Architecture and Components](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/)
- [Jaeger v2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Remote Storage and Utilities](https://www.jaegertracing.io/docs/2.23/operations/tools/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Troubleshooting and zPages](https://opentelemetry.io/docs/collector/troubleshooting/)
