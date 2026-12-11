# Vị trí của proxy, load balancer và service mesh trên đường đi

## 1. Mục tiêu và bối cảnh

Khi viết `inventoryClient.getStock("SKU-42")`, lập trình viên thường hình dung ứng dụng gửi HTTP request trực tiếp đến dịch vụ Tồn kho. Trên hệ thống thật, request có thể đi qua **forward proxy**, **reverse proxy/API gateway**, **load balancer**, **service mesh proxy** và nhiều lớp mạng trước khi tới tiến trình xử lý nghiệp vụ. Response phải đi ngược qua những thành phần tương ứng.

Điều này ảnh hưởng trực tiếp đến thiết kế HTTP client: hostname được kết nối chưa chắc là hostname của tiến trình cuối; một mã `503` có thể xuất phát từ gateway hoặc sidecar thay vì ứng dụng đích; TLS có thể kết thúc và thiết lập lại ở nhiều chặng; một chính sách retry tại proxy có thể cộng dồn với retry tại ứng dụng.

Bài học thuộc chương **Vòng đời lời gọi** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, hướng đến thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method và phản hồi; xác thực; timeout; retry; quản lý kết nối; quan sát và kiểm thử lỗi mạng. Trọng tâm ở đây là **vị trí và trách nhiệm của các thành phần trung gian trên đường request–response**, không phải hướng dẫn triển khai đầy đủ một nền tảng proxy hay Kubernetes.

Sau khi học, bạn có thể:

- Phân biệt forward proxy, reverse proxy/API gateway, load balancer L4/L7 và service mesh.
- Vẽ được đường request–response và xác định ranh giới kết nối/TLS trên từng chặng.
- Hiểu tác động của proxy/gateway/mesh đối với URL, header, HTTP version, routing, status, timeout và retry.
- Cấu hình hướng đi qua proxy tường minh với JDK `HttpClient` và các client Spring trong tình huống phù hợp.
- Phân loại sự cố từ client, proxy, load balancer, mesh và service; xây kịch bản kiểm thử không làm phát sinh request ghi trùng lặp.

## 2. Vẽ đường đi trước khi chẩn đoán sự cố

Ví dụ ứng dụng Đặt hàng gọi API Tồn kho:

```mermaid
flowchart LR
    A["Dịch vụ Đặt hàng\nHTTP client"]
    F["Egress / forward proxy\n(nếu chính sách mạng yêu cầu)"]
    G["API Gateway / Reverse proxy"]
    L["Load balancer"]
    M["Mesh proxy phía Tồn kho"]
    S["Ứng dụng Tồn kho"]
    A --> F --> G --> L --> M --> S
    S -.->|Response đi ngược qua các hop| M
```

Đây là **sơ đồ khái niệm**: không phải hệ thống nào cũng có tất cả các hộp, và thứ tự một số thành phần có thể khác. Load balancer có thể **nằm ngay trước gateway**, tích hợp **bên trong gateway**, hoặc phân phối lưu lượng cho các instance backend. Với service mesh sidecar, ứng dụng Đặt hàng thường có **outbound sidecar riêng**; ở mô hình mesh khác, proxy có thể đặt tại node hoặc đường truyền. Sơ đồ chi tiết hơn:

```mermaid
flowchart LR
    A["Order app"] --> O["Outbound mesh sidecar"]
    O --> E["Egress gateway (nếu có)"]
    E --> G["API Gateway"]
    G --> L["L4/L7 balancer"]
    L --> I["Inbound mesh proxy"]
    I --> S["Inventory app"]
```

Khi đọc hai sơ đồ, cần phân biệt:

1. **Đường đi logic**: ứng dụng muốn gọi `https://inventory.example.com/v1/stocks/SKU-42`.
2. **Đường đi mạng thực tế**: socket có thể nối đến proxy, gateway hoặc địa chỉ ảo; HTTP request sau đó được chuyển đến một hoặc nhiều upstream.
3. **Chặng HTTP/TLS**: mỗi thành phần có thể pass-through ở mức kết nối hoặc kết thúc một giao thức rồi tạo request/kết nối mới đến chặng sau.
4. **Điểm thực hiện chính sách**: xác thực, giới hạn lưu lượng, timeout, retry hoặc circuit breaker có thể nằm tại client, gateway, mesh hoặc nhiều nơi.

**Quy tắc chẩn đoán:** luôn hỏi *request đi qua những chặng nào và thành phần nào phát sinh phản hồi/lỗi?* trước khi quy một status HTTP cho ứng dụng đích.

## 3. Bốn thành phần trung gian khác nhau ở đâu?

| Thành phần | Vị trí điển hình | Nhiệm vụ chính | Điều HTTP client thường quan sát |
| --- | --- | --- | --- |
| **Forward proxy** | Phía đường **đi ra** từ mạng của client | Điều khiển kết nối outbound, lọc đích, ghi nhật ký, chính sách doanh nghiệp | Có thể cần cấu hình proxy và `Proxy-Authorization`; gặp `407` hoặc lỗi `CONNECT` |
| **Reverse proxy/API gateway** | Phía **trước dịch vụ nhận request** | Định tuyến theo host/path, xác thực, chuyển đổi URL/header, rate limit, TLS termination | Gọi một tên miền công khai/đối tác; nhận response do gateway hoặc backend tạo |
| **Load balancer (L4/L7)** | Trước một nhóm endpoint cùng phục vụ | Phân phối lưu lượng và loại bỏ backend không khỏe | Có thể gặp reset, timeout, `502`/`503`/`504` nếu thành phần hoạt động ở L7 |
| **Service mesh** | Trên đường **giao tiếp giữa workload/service** | Service discovery/routing, mTLS, policy, telemetry, retry/circuit breaking theo cấu hình | Ứng dụng đôi khi không cần thay code nhưng hành vi mạng/latency/retry thay đổi |

Tên gọi không luôn quyết định sản phẩm: một API gateway có thể **đồng thời là reverse proxy và load balancer L7**; mesh ingress/egress gateway là các proxy được đưa vào kiến trúc mesh. Cần phân tích **chức năng thực tế và vị trí của instance đang chạy**, không mặc định có bốn thiết bị tách biệt.

### 3.1. Proxy là một vai trò, không nhất thiết là một máy chuyên dụng

Proxy có thể là tiến trình trên server, container cùng Pod, dịch vụ mạng dùng chung, appliance hoặc thành phần của platform. Nó nhận/chuyển tiếp lưu lượng thay mặt một phía. Khác biệt quan trọng nhất là proxy **đứng thay mặt client đi ra ngoài** hay **đứng trước server để nhận yêu cầu đi vào**.

### 3.2. Load balancer không nhất thiết đọc HTTP

Một **load balancer L4** có thể chọn backend theo địa chỉ IP, cổng, TCP/UDP và trạng thái kết nối mà không cần parse HTTP method/path. Một **load balancer L7** hiểu HTTP đủ để định tuyến theo host/path/header, đặt policy và đôi khi sửa request/response. Do đó, khả năng sinh một status HTTP cụ thể phụ thuộc lớp và cấu hình: một bộ cân bằng tải thuần TCP có thể chỉ làm rớt/reset kết nối, còn proxy L7 có thể trả `502 Bad Gateway` hoặc `503 Service Unavailable`.

## 4. Forward proxy: chặng outbound do phía client hoặc mạng quản lý

Forward proxy thường xuất hiện khi ứng dụng trong mạng doanh nghiệp, data center hoặc môi trường có chính sách egress phải đi qua một điểm kiểm soát trước khi truy cập Internet/API đối tác.

Ví dụ đường đi:

```text
Order app -> proxy.corp.example:3128 -> api.partner.example:443
```

Với HTTP plaintext, client có thể gửi request tới proxy với request target ở **absolute-form** (ví dụ `GET http://api.partner.example/v1/stocks HTTP/1.1`). Với HTTPS, mô hình HTTP forward proxy phổ biến dùng **CONNECT** để tạo đường hầm:

```http
CONNECT api.partner.example:443 HTTP/1.1
Host: api.partner.example:443
```

Khi proxy chấp nhận tunnel (thường trả `200 Connection Established`), client bắt tay TLS qua đường hầm đến endpoint đích. Trong mô hình **CONNECT không giải mã TLS**, forward proxy thấy đích kết nối và metadata mạng nhưng không đọc được body HTTP bên trong TLS. **Không đồng nhất CONNECT proxy với TLS interception**: một thiết bị TLS inspection có thể chủ động kết thúc và tái thiết lập TLS nếu tổ chức cấu hình và tin cậy chứng chỉ phù hợp; đây là mô hình bảo mật khác.

Các vấn đề cần thiết kế:

- **Có phải cấu hình proxy tường minh?** JDK/Spring connector có thể cần host/port proxy. Một số mạng dùng transparent proxy/mesh routing, ứng dụng không biết và không cấu hình forward proxy.
- **Đích nào bypass proxy?** Quy tắc no-proxy/bypass cho dịch vụ nội bộ phải được hiểu theo từng runtime; `NO_PROXY` không phải chuẩn được mọi client Java tự động diễn giải giống nhau.
- **Proxy yêu cầu xác thực?** `407 Proxy Authentication Required` cùng `Proxy-Authenticate` liên quan proxy; **`401 Unauthorized`** thường liên quan server/resource đích. `Proxy-Authorization` không được trộn với `Authorization` của API.
- **DNS được phân giải ở đâu?** Tùy proxy protocol và implementation, client có thể gửi hostname để proxy giải quyết hoặc giải DNS cục bộ. Thay đổi này ảnh hưởng routing và việc truy cập địa chỉ private.
- **Chính sách bảo mật:** chỉ cho phép đích phù hợp, kiểm tra chứng chỉ TLS của API, không tự hạ xuống HTTP và không gửi token dịch vụ đến proxy như credential proxy.

## 5. Reverse proxy và API gateway: ranh giới trước hệ thống đích

Reverse proxy nhận request trên một địa chỉ mà client coi là **API endpoint**. Nó có thể kiểm tra TLS, định tuyến đến backend, biến đổi path/header, áp dụng rate limit hoặc xác thực rồi chuyển tiếp request.

Ví dụ:

```text
Client gọi:
  GET https://api.shop.example/inventory/v1/stocks/SKU-42

Gateway định tuyến:
  /inventory/* -> Inventory Service
  path upstream có thể thành /v1/stocks/SKU-42
```

**Client thường không nên tự ghép URL backend nội bộ** nếu contract công bố endpoint gateway. Contract của client là public/gateway URI; gateway chịu trách nhiệm route và upstream. Nếu gateway rewrite path, lỗi `404` có thể xuất hiện do **quy tắc route** trước khi request tới service.

Các chức năng thường nằm tại gateway:

| Chức năng | Tác động đến client |
| --- | --- |
| TLS termination và có thể TLS re-encryption tới upstream | Client xác thực TLS của gateway; TLS ở chặng backend được quản lý riêng |
| Route theo host/path/method/header | Path, `Host`/authority hoặc header sai có thể đi nhầm backend |
| Xác thực/ủy quyền | `401`/`403` có thể phát sinh tại gateway khi service chưa nhận request |
| Rate limit/quota | `429` có thể được sinh tại gateway, có thể kèm `Retry-After` |
| Header/path rewrite | Đích service thấy method/path/header đã chuyển đổi; cần contract giữa các tầng |
| Timeout, retry, circuit breaker | Gateway có thể kết thúc request sớm hoặc tạo thêm attempt đến upstream |
| Logging/tracing | Gateway là một span/hop riêng, có thể gắn request ID phục vụ điều tra |

Đừng mặc định một lỗi `502`/`503`/`504` đến từ service logic. Với gateway/proxy L7, những mã này có thể do **không kết nối được upstream**, **không tìm thấy backend khỏe**, **upstream hết thời gian chờ** hoặc chính sách tại proxy. Phải dựa vào log, trace và cấu hình gateway để xác định nguồn lỗi.

## 6. Load balancer: chọn một backend trong nhóm

Load balancer chia tải giữa các instance, ví dụ `inventory-1`, `inventory-2`, `inventory-3`. Việc lựa chọn backend có thể dựa trên round-robin, least-connections, hash hoặc nhiều thuật toán khác; thuật toán và khả năng sticky session phụ thuộc sản phẩm/cấu hình.

```mermaid
flowchart LR
    C["HTTP client"] --> L["Load balancer"]
    L --> A["Inventory pod A"]
    L --> B["Inventory pod B"]
    L --> D["Inventory pod C"]
```

**L4** xử lý luồng TCP/UDP; nó có thể chọn backend ngay khi tạo kết nối và **giữ một kết nối lâu dài trên backend đã chọn**. Nếu HTTP client tái sử dụng một TCP connection, nhiều request liên tiếp có thể cùng đi đến một backend dù load balancer có thuật toán phân phối kết nối tốt.

**L7** có thể định tuyến theo HTTP request hoặc stream tùy transport, kể cả lựa chọn upstream khác nhau khi xử lý nhiều request. Khả năng này phụ thuộc cách proxy kết nối đến backend; không nên giả định mỗi request luôn phân phối lại. Với HTTP/2, nhiều stream có thể dùng chung một kết nối và vẫn chịu giới hạn stream/concurrency của chặng đó.

Các điểm vận hành:

- **Health check/readiness:** backend không khỏe cần được loại khỏi nhóm chọn; lúc rollout, trạng thái readiness thay đổi có thể làm số backend khả dụng giảm tạm thời.
- **Connection draining:** trước khi bỏ một instance, hệ thống nên có thời gian hoàn tất request đang xử lý nếu chính sách cho phép.
- **Session affinity:** một vài API có trạng thái phiên cần sticky routing; ứng dụng tích hợp lý tưởng nên không phụ thuộc state cục bộ của một instance nếu có thể.
- **Keep-alive và connection pool:** client tái sử dụng kết nối tốt, nhưng phải chịu được kết nối cũ bị load balancer/sidecar đóng sau idle timeout hoặc thay đổi cấu hình.
- **Cân bằng tải không bảo đảm service mạnh lên:** nếu mọi instance quá tải hoặc DB chung bị nghẽn, tăng phân phối request có thể chỉ khuếch đại lỗi.

### 6.1. DNS round-robin không thay thế toàn bộ load balancing

DNS có thể trả nhiều IP, nhưng resolver cache, TTL, cách chọn địa chỉ và **connection pooling của HTTP client** quyết định request thực sự đi đâu. Không nên kỳ vọng mỗi `GET` sẽ phân phối đều chỉ vì hostname có nhiều bản ghi A/AAAA. Cần quan sát kết nối và backend selection thực tế.

## 7. Service mesh: chính sách giao tiếp giữa workload

**Service mesh** đưa những mối quan tâm giao tiếp service-to-service như discovery, định tuyến, bảo mật mTLS, telemetry và resilience vào một lớp hạ tầng thống nhất. Khái niệm thường có **data plane** (proxy hoặc thành phần thực hiện chuyển tiếp) và **control plane** (cung cấp cấu hình/chính sách). Tùy nền tảng, topology có thể là:

- **Sidecar mesh:** có proxy cạnh mỗi workload/pod. Outbound request từ ứng dụng được chuyển qua sidecar nguồn; inbound request đến đích qua sidecar đích.
- **Ambient/node-level mesh hoặc mô hình không có sidecar riêng cho từng pod:** chức năng chuyển tiếp/bảo mật có thể do thành phần chia sẻ ở node và các proxy gateway thực hiện, tùy khả năng và cấu hình.
- **Ingress/egress gateway:** điểm vào/ra có kiểm soát đối với lưu lượng từ ngoài mesh hoặc ra hệ thống ngoài mesh.

Sơ đồ sidecar thường gặp:

```mermaid
sequenceDiagram
    participant A as Order application
    participant O as Outbound mesh proxy
    participant I as Inbound mesh proxy
    participant B as Inventory application
    A->>O: HTTP request tới inventory service
    Note over O,I: Mesh policy, định tuyến, có thể mTLS
    O->>I: Kết nối/stream giữa workload
    I->>B: HTTP request đến service
    B-->>I: HTTP response
    I-->>O: Response qua mesh
    O-->>A: Response về HTTP client
```

Với một mesh trong suốt (*transparent interception*), ứng dụng có thể vẫn gọi DNS/service URL thông thường; redirect ở tầng mạng chuyển lưu lượng vào proxy. Tuy nhiên, không phải mọi mesh đều trong suốt hoặc hỗ trợ mọi kiểu protocol giống nhau. **Không mặc định phải cài đặt HTTP forward proxy trong ứng dụng khi đã có sidecar**; cần xem mô hình egress của nền tảng.

### 7.1. mTLS của mesh và TLS của ứng dụng là hai ranh giới khác nhau

Mesh có thể xác thực danh tính workload và mã hóa **chặng proxy-to-proxy** bằng mTLS. Điều này **không tự đảm bảo TLS end-to-end từ mã ứng dụng nguồn tới mã ứng dụng đích** nếu những chặng local app-to-sidecar và sidecar-to-app dùng plaintext. Ngược lại, ứng dụng có thể dùng HTTPS đến API bên ngoài trong khi mesh còn áp dụng tunnel/mTLS riêng.

Vì thế khi đánh giá bảo mật, hãy vẽ **mỗi chặng riêng**: ai sở hữu khóa/chứng chỉ, ai xác thực server, dữ liệu plaintext có thể tồn tại ở đâu, và chính sách xác thực danh tính nào được thực thi.

### 7.2. Service mesh không thay thế API contract

Mesh có thể giúp định tuyến, quan sát và điều tiết lỗi, nhưng không biết `POST /payments` có được retry một cách nghiệp vụ an toàn hay không nếu chưa có chính sách đúng. Mesh cũng không tự xác thực rằng JSON response đáp ứng schema hay rằng `200` có dữ liệu tồn kho hợp lệ. Client vẫn cần xử lý URI, header, body, timeout, idempotency và phân loại lỗi.

## 8. Ranh giới TLS và phiên bản HTTP trên từng chặng

Một tuyến có thể có:

```text
App --(HTTP/1.1)--> local sidecar
    --(mTLS, HTTP/2)--> gateway
    --(HTTPS, HTTP/1.1)--> partner API
```

Đây là ví dụ minh họa cấu hình có thể tồn tại, **không phải mặc định của mọi mesh**. Tùy chính sách, phía application có thể giao tiếp HTTPS trực tiếp hoặc để proxy thiết lập TLS ở chặng sau.

| Khía cạnh | Câu hỏi cần trả lời |
| --- | --- |
| TLS termination | Chứng chỉ đích được xác minh bởi client, gateway, sidecar hay nhiều thành phần? |
| TLS re-encryption | Có tạo một phiên TLS mới sau khi một proxy kết thúc TLS trước đó không? |
| ALPN/HTTP version | Chặng nào dùng HTTP/1.1, HTTP/2 hoặc HTTP/3? |
| HTTP CONNECT | HTTPS có được truyền trong tunnel qua forward proxy hay proxy đọc được nội dung sau khi giải mã? |
| mTLS | Danh tính workload nào được xác thực trên chặng mesh, và ứng dụng có dựa vào đó để phân quyền không? |

**Quan sát `HttpResponse.version()` của JDK client chỉ cho biết giao thức của response mà client trực tiếp trao đổi**, không chứng minh backend ở mọi chặng đều dùng cùng HTTP version. HTTP/2 ở phía client và HTTP/1.1 ở phía upstream là chuyện bình thường nếu gateway chuyển đổi giao thức.

### 8.1. Địa chỉ URL, socket destination và tên host trong TLS

Ứng dụng có thể gọi `https://api.partner.example` nhưng **socket kết nối đến proxy.corp.example:3128**. Khi dùng CONNECT không giải mã TLS, TLS handshake của API vẫn nhằm xác thực tên `api.partner.example`. Nếu có gateway TLS termination, client xác thực **certificate của gateway ứng với hostname trong URI**; gateway xác thực upstream theo chính sách riêng.

Không thay hostname trong URI bằng IP backend để “né gateway” nếu contract và chứng chỉ được thiết kế theo tên miền công bố. Việc này dễ phá host-based routing, SNI, HTTP authority và cơ chế cấp quyền.

## 9. Headers và danh tính đi qua các trung gian

Nhiều trung gian có thể thêm, bỏ hoặc sửa header. Những field thường có vai trò trên đường đi:

| Field | Mục đích | Lưu ý bảo mật |
| --- | --- | --- |
| `Host` (HTTP/1.1), `:authority` (HTTP/2/3) | Đích logical của request và lựa chọn virtual host/route | Do URI/transport quyết định; không tùy tiện giả mạo |
| `Forwarded` | Metadata về các proxy (ví dụ `for`, `proto`, `host`) theo cú pháp chuẩn | Chỉ tin sau khi kiểm tra các proxy trong trust boundary |
| `X-Forwarded-For` | Thường mô tả chuỗi địa chỉ client/proxy | Có thể bị client ngoài tự đặt; không dùng làm danh tính đáng tin mặc định |
| `X-Forwarded-Proto` | Scheme phía trước một proxy | Nếu tin sai có thể gây redirect hoặc URL tuyệt đối sai |
| `X-Request-ID`, `traceparent` | Liên hệ log/trace qua các hop | Cần chính sách tạo/kiểm tra/truyền tiếp; không chứa token |
| `Authorization` | Credential đến API theo contract | Không tự chuyển credential API sang đích redirect không tin cậy |
| `Proxy-Authorization` | Credential của forward proxy | Tách khỏi credential đích, tránh đưa vào backend |
| `Via` | Có thể ghi nhận intermediary đã chuyển tiếp message | Không phải mọi proxy đều công bố topology đầy đủ |

**Trust boundary cực kỳ quan trọng:** nếu một client bên ngoài gửi `X-Forwarded-For: 127.0.0.1`, ứng dụng không được lập tức coi đó là địa chỉ nguồn đáng tin. Gateway nên có chính sách xử lý/ghi đè/kiểm soát chuỗi forwarding, và backend chỉ tin header chuyển tiếp từ **các proxy được cấu hình tin cậy**. Tương tự, `X-Forwarded-Proto` không thể dùng để quyết định quyền hạn nếu request có thể tự cung cấp giá trị giả.

Một proxy có thể thay đổi path từ `/inventory/v1/stocks` thành `/v1/stocks`, hoặc đổi `Host` khi kết nối upstream theo contract. Nếu ký request bằng canonical URI/headers, việc rewrite này có thể làm **chữ ký không còn hợp lệ**; client, gateway và backend cần thống nhất chính xác thành phần nào được ký, ở chặng nào xác thực.

## 10. HTTP status và lỗi: ai thực sự phát sinh phản hồi?

Một ứng dụng quan sát `503` không tự biết service cuối có chạy hay không. Lỗi có thể do:

- **Gateway/API proxy:** không tìm được upstream, giới hạn tài nguyên hoặc policy làm yêu cầu bị từ chối.
- **Load balancer L7:** backend pool không có endpoint khỏe hoặc timeout khi chuyển tiếp.
- **Mesh proxy:** route không có endpoint, kết nối upstream hỏng, circuit breaker hay policy khác.
- **Ứng dụng đích:** chủ động trả `503` do quá tải, bảo trì hoặc lỗi phụ thuộc.

| Quan sát ở HTTP client | Nguyên nhân có thể | Bước chẩn đoán |
| --- | --- | --- |
| `407 Proxy Authentication Required` | Forward proxy yêu cầu xác thực | Kiểm tra cấu hình/credential proxy, không sửa token API |
| `401` hoặc `403` | Gateway hoặc backend từ chối xác thực/quyền | Dựa vào trace/log và nguồn response để tìm nơi phát sinh |
| `404` | Gateway route sai hoặc ứng dụng không có tài nguyên | Kiểm tra host/path rewrite và request thực nhận tại backend |
| `429` | Gateway, mesh hoặc service giới hạn tần suất | Đọc `Retry-After` nếu có; xem quota/rate limit của từng tầng |
| `502 Bad Gateway` | Proxy L7 nhận phản hồi không hợp lệ hoặc không giao tiếp đúng với upstream | Kiểm tra lỗi upstream, TLS, connection reset, log proxy |
| `503 Service Unavailable` | Không có backend sẵn sàng, circuit open, gateway policy, service quá tải | Kiểm tra endpoint health, traffic policy và log/trace |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn | Tìm hop áp dụng timeout; không chỉ tăng timeout client |
| DNS/TCP/TLS timeout, reset trước response | Kết nối/hạ tầng thất bại, không có status HTTP hoàn chỉnh | Phân loại transport, không tạo status giả `500` |

Thông tin trong bảng là **nguyên nhân có thể**, không phải cách chẩn đoán dựa vào status một cách chắc chắn. Response cũng có thể được cache hoặc tạo bởi một thiết bị trung gian. Khi cần xác minh, dùng request ID, trace ID, log ở mỗi hop và backend access log để biết request đã đến đâu.

## 11. Timeout: nhiều bộ đếm thời gian cùng tồn tại

Mỗi chặng có thể đặt timeout riêng:

```text
Client request deadline:      2500 ms
  Forward proxy timeout:      2200 ms
  Gateway upstream timeout:   1800 ms
  Mesh per-try timeout:        700 ms
  Service xử lý thông thường:  120 ms
```

Các con số chỉ minh họa. Một request có thể kết thúc tại **bất kỳ tầng nào vượt ngưỡng trước**, tạo kết quả khác nhau: `504` từ gateway, `503` từ mesh, hoặc timeout exception do HTTP client phát hiện. Do đó:

1. **Xác định deadline tổng thể của nghiệp vụ**, ví dụ từ lúc nhận request đặt hàng đến lúc phải trả kết quả.
2. Dự trù thời gian cho **DNS, kết nối, TLS, queue, server processing, đọc body** và các attempt nếu có retry.
3. Đặt các timeout trên proxy/gateway/mesh/client có quan hệ hợp lý; không giả định request timeout ở client sẽ tự động được truyền làm deadline tới mọi tầng.
4. Khi phát sinh timeout, ghi **tầng áp dụng và thời điểm**, phân biệt connect timeout, upstream timeout, response timeout và idle timeout.
5. Không tăng toàn bộ timeout để che một backend không khỏe hoặc một đường route sai.

Một HTTP client có request timeout 5 giây vẫn có thể nhận `504` chỉ sau 2 giây nếu gateway có upstream timeout 2 giây. Đây không phải mâu thuẫn: **hai timeout áp dụng ở hai chặng khác nhau**.

## 12. Retry chồng nhiều tầng và rủi ro gửi trùng

Một trong những nguy cơ lớn nhất khi có trung gian là **retry amplification**: cả application, gateway và mesh đều có cơ chế gửi lại request.

Giả sử:

- Ứng dụng thử tối đa **3 lần**.
- Gateway thử mỗi request tối đa **2 lần** đến upstream.
- Mesh outbound thử mỗi attempt của gateway tối đa **2 lần**.

Trong cấu hình xấu nhất, một thao tác logic có thể tạo **3 × 2 × 2 = 12 lần gửi tới backend** (giả định các tầng thực sự áp dụng đầy đủ retry và request được chuyển đến backend). Mười hai là minh họa về mức khuếch đại có thể xảy ra, không phải công thức chung cho mọi mesh/transport.

```mermaid
flowchart TD
    A["Một thao tác nghiệp vụ"] --> B["Client: tối đa 3 attempts"]
    B --> C["Gateway: tối đa 2 attempts/attempt"]
    C --> D["Mesh: tối đa 2 attempts/attempt"]
    D --> E["Backend: có thể thấy nhiều lần cùng thao tác"]
```

**Đặc biệt nguy hiểm với `POST /payments`, `POST /orders` hoặc thao tác ghi:** server có thể đã thực hiện side effect trước khi reset kết nối hoặc response biến mất. Gửi lại qua proxy khác hoặc backend khác không bảo đảm an toàn.

Thiết kế đúng cần:

- **Một chính sách retry được phối hợp** giữa client và hạ tầng. Xác định tầng nào được retry, trên những mã lỗi/loại exception nào, tối đa bao nhiêu lần và trong deadline nào.
- **Idempotency theo hợp đồng API**, ví dụ `Idempotency-Key` do server thực sự hỗ trợ cho cùng một hành động; tránh tạo key mới ở mỗi attempt của một giao dịch.
- **Backoff + jitter**, tôn trọng `Retry-After` khi có ý nghĩa, không retry vô hạn gây thêm tải cho hệ thống đang lỗi.
- **Số attempt tổng hợp và observability**, để biết một giao dịch logical trở thành bao nhiêu upstream request.
- **Chính sách khác nhau theo method/endpoint**: `GET` thường phù hợp hơn để thử lại; `POST` nói chung cần ràng buộc rõ. Tính idempotent theo ngữ nghĩa HTTP không loại bỏ nhu cầu tuân thủ contract thực tế.

Không suy luận rằng proxy/mesh tự biết chính sách an toàn của nghiệp vụ. Nếu một hạ tầng bắt buộc phải retry, ứng dụng cần có hợp đồng idempotency đủ mạnh và kiểm thử với failure xảy ra **sau khi backend đã nhận request**.

## 13. Kết nối, pooling, DNS và trạng thái endpoint

HTTP client thường tái sử dụng connection để giảm DNS/TCP/TLS handshake. Nhưng **connection pool tồn tại theo từng hop**: application → forward proxy, proxy → gateway, gateway → backend, mesh → workload có thể có các pool và idle timeout độc lập.

Những hệ quả đáng lưu ý:

- **Đổi DNS không đảm bảo chuyển tất cả request ngay lập tức:** kết nối đang mở vẫn có thể trỏ tới endpoint đã chọn; cache DNS và connection lifetime phụ thuộc runtime.
- **Backend bị loại khỏi pool** không có nghĩa mọi kết nối đang hoạt động bị cắt ngay; cần connection draining và cách phục hồi khi peer đóng kết nối.
- **Idle timeout không thống nhất:** LB đóng kết nối sau thời gian rảnh nhưng client nghĩ còn dùng được; request kế tiếp có thể gặp reset. Chỉ retry nếu thao tác an toàn.
- **HTTP/2 multiplexing:** nhiều stream có thể đi chung một kết nối, bị giới hạn bởi proxy/endpoint và flow control; không mặc nhiên tỷ lệ đều tới mọi backend.
- **Proxy limits:** giới hạn số connection, pending request, max streams và buffer có thể tạo bottleneck dù ứng dụng đích còn tài nguyên.

Để chẩn đoán, đo connection establishment, active/idle connections, queueing, stream resets và latency theo hop khi hạ tầng hỗ trợ. Đừng chỉ nhìn CPU của ứng dụng.

## 14. Cấu hình forward proxy trong JDK `HttpClient`

Java 11+ có `HttpClient.Builder.proxy(ProxySelector)` cho proxy được chọn theo URI. Ví dụ giả định mạng yêu cầu outbound HTTPS đi qua `proxy.corp.example:3128`:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

public final class InventoryRequest {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .proxy(ProxySelector.of(
                    new InetSocketAddress("proxy.corp.example", 3128)))
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static HttpRequest buildRequest(String requestId) {
        return HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .header("X-Request-ID", requestId)
                .GET()
                .build();
    }

    public static void main(String[] args) {
        HttpRequest request = buildRequest("req-42");
        System.out.println(request.uri());
        // Endpoint logic: inventory.example.com;
        // kết nối thực tế có thể đi qua proxy.corp.example.
    }
}
```

Ví dụ **chỉ dựng client và request**, không gửi request thật; cả hai tên miền đều là tên minh họa. `ProxySelector.of(...)` phù hợp cấu hình proxy đơn giản; khi có chính sách bypass/đa proxy, cần `ProxySelector` phù hợp hoặc cấu hình theo nền tảng, **không mặc định `NO_PROXY` tự hoạt động trong mọi thư viện**.

Lưu ý:

- `URI` vẫn là **địa chỉ API đích**. Không thay URI thành `http://proxy.corp.example:3128` để “gửi đến proxy”.
- Với HTTPS qua HTTP proxy, transport có thể dùng `CONNECT`. Nếu proxy yêu cầu xác thực, phải cấu hình cơ chế proxy authentication phù hợp và bảo vệ credential; không đưa tài khoản proxy vào `Authorization` của API.
- JDK có thể dùng cấu hình khác cho từng version/runtime; cần kiểm tra khả năng proxy và HTTP/2 thực tế qua test server/proxy, không suy luận từ `HttpClient.Version.HTTP_2`.
- Client nên được **tái sử dụng**, còn header theo request như token, idempotency key hoặc trace ID phải có phạm vi phù hợp cho mỗi lời gọi.
- Lỗi proxy handshake, `407` hoặc timeout tunnel cần được phân loại đúng; không tự biến thành lỗi nghiệp vụ “hết hàng”.

## 15. Spring `RestClient` và `WebClient`: cấu hình ở transport

### 15.1. Spring `RestClient` và request factory

`RestClient` (Spring Framework 6.1+) cung cấp API fluent đồng bộ. **Forward proxy thuộc phần transport/request factory**, không được khai báo bằng cách đổi base URL hoặc gắn header tùy tiện.

Ví dụ dùng `JdkClientHttpRequestFactory`:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.corp.example", 3128)))
        .build();

RestClient inventoryApi = RestClient.builder()
        .requestFactory(new JdkClientHttpRequestFactory(jdkClient))
        .baseUrl("https://inventory.example.com")
        .build();

String stockJson = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

Lời gọi cuối sẽ thực hiện network I/O **nếu chạy trong môi trường có endpoint/proxy tương ứng**; ví dụ phục vụ cú pháp, không phải API thật. Có thể dùng request factory dựa trên HTTP stack khác, nhưng chính sách proxy, connection pool, timeout và TLS cần cấu hình **theo stack đã chọn**. `RestClient` tự nó không đảm bảo cấu hình proxy giống các triển khai khác.

### 15.2. Spring `WebClient` và client connector

`WebClient` cung cấp API reactive, còn chính sách proxy phụ thuộc `ClientHttpConnector`. Với Reactor Netty, cấu hình một HTTP proxy tường minh có thể viết:

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.transport.ProxyProvider;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .proxy(proxy -> proxy
                .type(ProxyProvider.Proxy.HTTP)
                .host("proxy.corp.example")
                .port(3128));

WebClient inventoryApi = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://inventory.example.com")
        .build();

Mono<String> result = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(String.class);
```

Với URI HTTPS, Reactor Netty dùng transport TLS tương ứng; khi đi qua HTTP forward proxy thường cần CONNECT. Cấu hình thực tế phải được kiểm tra trên phiên bản Reactor Netty và proxy đang dùng, đặc biệt nếu có xác thực, bypass hoặc mTLS. `Mono<String>` biểu diễn kết quả reactive; **không xác nhận request thực tế đã được gửi trước khi có subscription**. Trong WebFlux, hãy trả `Mono` cho framework thay vì tự gọi `block()` trên event loop.

**Mesh khác explicit proxy:** nếu service mesh trong suốt đã thực hiện routing/mTLS ở data plane, việc thêm cấu hình forward proxy ở ứng dụng có thể khiến tuyến thành hai tầng proxy ngoài ý muốn. Hãy dựa vào sơ đồ egress của hệ thống để quyết định có cần cấu hình HTTP proxy hay không.

## 16. Ví dụ phân tích lỗi từ request đến response

Một hệ thống đặt hàng gọi `GET /v1/stocks/SKU-42` qua Gateway và Mesh. Client nhận `504 Gateway Timeout` sau khoảng 1,8 giây, trong khi request timeout của JDK được đặt 5 giây.

Cách điều tra:

1. **Ghi nhận điều đã biết:** client nhận một HTTP response `504`, tức có một thành phần đã trả status; đây không phải chính exception `HttpTimeoutException` từ client.
2. **Tra trace/request ID:** xác nhận gateway nào tạo `504`. Kiểm tra span gửi từ gateway đến mesh và span backend nếu có.
3. **Xác định request có đến backend không:** backend access log/trace có thấy request không? Nếu không, xem gateway routing, discovery, health và mesh policy.
4. **Đọc timeout theo hop:** có thể gateway chờ upstream tối đa 1,8 giây; client 5 giây chỉ là giới hạn phía ứng dụng, không ngăn gateway trả `504` sớm.
5. **Kiểm tra attempt và tải:** mesh/gateway có retry không? Mỗi attempt có thể đã đẩy thêm tải lên backend; không thêm retry client khi chưa biết chính sách hiện hữu.
6. **Chọn hành động:** với `GET` thường có thể cân nhắc retry giới hạn theo contract và deadline; với `POST` ghi dữ liệu phải xét idempotency/trạng thái trước.

Một kịch bản khác: client nhận `404` nhưng backend không có log. Khi đó có thể gateway route/path rewrite sai hoặc một chính sách ở proxy từ chối trước khi đến service. Tăng thời gian chờ hay retry thêm không giải quyết việc **request đi sai route**.

## 17. Ma trận kiểm thử nhiều hop

Thiết kế test server/gateway/proxy có thể điều khiển hành vi từng chặng và đếm số request thực đến backend. Không cần mọi kiểm thử đều chạy trên cluster thật; test tích hợp với hạ tầng thật dùng để xác nhận cấu hình và quy tắc routing khi cần.

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Trực tiếp không proxy | Client → test server | Method, URI, headers/body được giữ đúng; status được ánh xạ phù hợp |
| Forward proxy HTTP | Client → proxy → test server | Proxy nhận đúng đích; backend thấy request hợp lệ |
| HTTPS qua CONNECT | Client → HTTP proxy → HTTPS test server | TLS của API vẫn được xác thực; proxy tunnel hoạt động |
| Proxy yêu cầu auth | Proxy trả `407` | Phân loại lỗi proxy; không gửi nhầm API token vào proxy |
| Gateway rewrite path | `/inventory/*` → `/*` | Backend nhận đúng path sau rewrite; URI công bố không bị tự thay tại client |
| Load balancer loại một backend | Một endpoint mất readiness | Không định tuyến request mới đến endpoint không khỏe theo chính sách; lỗi/drain được ghi nhận |
| Gateway không có upstream | Pool trống hoặc route sai | Chẩn đoán status hoặc lỗi transport do gateway thực sự trả; không quy cho backend |
| Gateway timeout ngắn hơn client | Gateway 1,5 s; client 4 s | Quan sát status `504` (nếu gateway thực hiện như vậy) trước timeout client |
| Mesh mTLS policy lỗi | Chặn kết nối workload không có quyền | Lỗi được phân loại tại mesh/policy; không bỏ qua kiểm tra TLS |
| Retry nhiều tầng | Client/gateway/mesh mỗi tầng retry | Đếm attempt backend; xác nhận giới hạn và deadline tổng thể |
| `POST` mất response sau xử lý | Backend ghi thành công rồi đóng kết nối | Không tạo bản ghi trùng; idempotency key/truy vấn trạng thái hoạt động |
| Stale keep-alive | LB đóng kết nối idle | Client xử lý reset; chỉ retry thao tác an toàn |
| Tracing qua các hop | Truyền `traceparent` hoặc request ID | Có thể tìm chain các spans/log, không lộ credential |
| Forwarded headers giả | Caller tự gửi `X-Forwarded-For` | Backend chỉ tin metadata từ proxy được cấu hình tin cậy |
| Redirect sang host khác | Gateway trả `Location` đến đích khác | Chính sách redirect không phát tán token ngoài phạm vi cho phép |

Một kiểm thử chỉ kiểm tra `response.statusCode() == 200` là chưa đủ. Cần đo **backend nhận bao nhiêu request**, gateway đã đổi header/path ra sao, TLS áp dụng ở chặng nào và tài nguyên kết nối có được giải phóng sau lỗi không.

## 18. Checklist thiết kế và vận hành

Trước khi vận hành một HTTP client trên mạng nhiều hop, trả lời:

1. **Topo đường đi:** request thực sự qua forward proxy, gateway, load balancer, sidecar/mesh ở những vị trí nào?
2. **Danh tính URL:** host/path mà ứng dụng gọi là contract công bố hay địa chỉ backend nội bộ? Có rewrite nào không?
3. **TLS và mTLS:** ai xác minh chứng chỉ/danh tính tại từng hop, có TLS termination hoặc re-encryption không?
4. **Cơ chế outbound:** explicit proxy, CONNECT, transparent interception hay egress gateway? Có policy bypass và proxy authentication không?
5. **Header đáng tin:** ai đặt/ghi đè `Forwarded`, `X-Forwarded-For`, correlation ID và `Authorization`? Trust boundary ở đâu?
6. **Routing/balancing:** backend health/readiness, service discovery, connection draining và quy tắc affinity có phù hợp không?
7. **Thời gian:** deadline nghiệp vụ, connect/read/response/upstream timeout của client, gateway và mesh có nhất quán không?
8. **Retry:** tầng nào chịu trách nhiệm, tổng attempt tối đa là bao nhiêu, thao tác ghi có idempotency hay không?
9. **Quan sát:** có trace qua các hop, log định tuyến và số attempt không? Có phân biệt `504` từ gateway với timeout exception ở client không?
10. **Kiểm thử bất thường:** đã thử proxy 407, backend mất readiness, reset kết nối, timeout, retry trùng và redirect sang host khác chưa?

Nếu một yêu cầu chưa có câu trả lời, bổ sung sơ đồ và đo đạc cho đường đi thực tế trước khi tối ưu hóa. Cấu hình HTTP client đúng ở chặng đầu chưa đủ nếu gateway hoặc mesh đang áp dụng chính sách khác với hợp đồng nghiệp vụ.

## 19. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Một request HTTP luôn đi thẳng từ client đến service.” | Có thể qua nhiều proxy/gateway/LB/mesh và nhiều kết nối riêng. |
| “Forward proxy và reverse proxy chỉ khác tên.” | Forward proxy đứng về phía egress client; reverse proxy đứng trước hệ thống đích. |
| “Load balancer nào cũng đọc URI và sinh HTTP 503.” | L4 có thể chỉ thấy TCP/UDP; L7 mới có đầy đủ ngữ cảnh HTTP tương ứng. |
| “Service mesh tự làm mọi lời gọi HTTP tin cậy.” | Mesh giúp transport/policy; client vẫn phải tuân thủ API contract, body, idempotency. |
| “mTLS của mesh nghĩa là mọi chặng app-to-app đều mã hóa.” | Phải kiểm tra từng hop, nhất là app ↔ local proxy và proxy ↔ proxy. |
| “Gateway trả 504 thì timeout của client đã xảy ra.” | Gateway có timeout riêng và có thể trả HTTP `504` trước client deadline. |
| “Có 503 thì chắc chắn service đích tạo ra.” | Gateway, LB L7, mesh hoặc service đều có thể phát sinh lỗi. |
| “Retry ở nhiều tầng luôn làm hệ thống mạnh hơn.” | Retry chồng nhau có thể khuếch đại request và tạo tác dụng phụ trùng. |
| “Đổi DNS là mọi request tới backend mới.” | Kết nối tồn tại/pool và DNS cache có thể giữ đường đi cũ một thời gian. |
| “`X-Forwarded-For` luôn cho biết IP thật của người gọi.” | Client có thể giả header; chỉ tin chuỗi được xử lý bởi proxy đáng tin. |

## 20. Tổng kết

**Forward proxy** thường điều khiển lưu lượng đi ra từ client; **reverse proxy/API gateway** nhận lưu lượng ở ranh giới dịch vụ đích; **load balancer** chọn backend và quản lý khả dụng; **service mesh** đặt chính sách giao tiếp giữa workload ở data plane. Các chức năng có thể kết hợp trong cùng một thành phần, và mỗi hop có thể dùng kết nối, TLS, HTTP version, timeout và retry riêng.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, thiết kế client đáng tin cậy đòi hỏi hiểu **toàn bộ đường request–response** chứ không chỉ một lời gọi Java. Dù dùng JDK `HttpClient`, Spring `RestClient` hay `WebClient`, hãy cấu hình explicit proxy đúng ở transport khi cần, giữ URI/hợp đồng API, phân loại status theo nơi phát sinh, phối hợp timeout/retry với hạ tầng, bảo vệ credential và kiểm thử cả trường hợp request đã đến backend nhưng response bị mất. Khi vẽ được từng chặng, việc chẩn đoán lỗi và giới hạn ảnh hưởng của sự cố sẽ chính xác hơn.
