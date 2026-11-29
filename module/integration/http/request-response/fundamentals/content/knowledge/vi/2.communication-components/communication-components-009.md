# Vẽ sơ đồ đường đi của yêu cầu và đường về của phản hồi HTTP

Khi học HTTP, ta thường nhớ một câu ngắn: **client gửi request, server trả response**. Câu đó đúng về mô hình cơ bản, nhưng chưa đủ để giải thích hệ thống có CDN, proxy, API gateway, load balancer, nhiều backend hoặc cache. Một request có thể **dừng tại CDN** mà không đến ứng dụng; một redirect có thể khiến client **phát sinh request mới**; một gateway có thể tạo `504 Gateway Timeout` dù origin không hề gửi `504`.

Cách hiểu chính xác nhất là **vẽ sơ đồ hai chiều**: yêu cầu đi qua những thành phần nào, mỗi thành phần làm gì và phản hồi quay lại qua những đâu. Bài học trong chương **Thành phần giao tiếp** hướng dẫn cách vẽ và đọc sơ đồ request–response một cách có hệ thống, dựa trên URL, method, status, header, body, cache, redirect, content negotiation, phiên bản HTTP, kết nối và lỗi truyền tải.

Sau bài này, bạn có thể:

1. Vẽ **đường đi của một request logic** từ client đến thành phần trả lời và **đường về của response**.
2. Phân biệt **origin**, proxy/CDN/gateway/LB, HTTP runtime, business service và database.
3. Ghi lên các mũi tên các thông tin HTTP cần thiết mà không nhầm với **DNS/TCP/TLS**.
4. Vẽ nhánh thay đổi luồng như **cache HIT/MISS**, `304`, `3xx` redirect, `401` từ gateway, `502`/`504` và lỗi chưa có HTTP response.
5. Dùng log, trace ID, header và công cụ thực hành để xác định **mũi tên nào thực sự đã xảy ra**, thay vì vẽ kiến trúc bằng suy đoán.

## 1. Bắt đầu bằng hai bức tranh: logic và triển khai

Một sơ đồ HTTP hữu ích phải nói rõ **mình đang vẽ gì**.

### 1.1. Sơ đồ logic đơn giản

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin server
    C->>O: HTTP request
    O-->>C: HTTP response
```

Sơ đồ logic nêu **quan hệ yêu cầu–phản hồi**. Đây là điểm bắt đầu tốt để giải thích ngữ nghĩa `GET`, `POST`, `200`, `404` và body. Tuy nhiên, nó lược bỏ các thành phần mạng và lớp trung gian.

### 1.2. Sơ đồ triển khai có trung gian

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Reverse proxy
    participant G as API gateway
    participant O as Origin application
    C->>E: Request public
    E->>G: Request upstream
    G->>O: Request tới origin
    O-->>G: Response từ origin
    G-->>E: Response upstream
    E-->>C: Response client nhận
```

Sơ đồ này cho thấy **cùng một request logic** được chuyển qua nhiều chặng giao tiếp. Mỗi chặng có thể có kết nối, header và phiên bản HTTP riêng. Response thông thường quay ngược qua các trung gian đã tham gia chuỗi request, nhưng **không được kết luận mọi chặng chắc chắn tồn tại**: chúng còn phụ thuộc cấu hình và các nhánh dừng sớm.

> **Quy tắc khi vẽ:** Ghi rõ sơ đồ đang mô tả **kiến trúc dự kiến**, **luồng minh họa**, hay **đường đi thực tế đã xác minh từ log/trace**. Ba loại sơ đồ này không nên bị hiểu là cùng một bằng chứng.

## 2. Bộ ký hiệu đơn giản để đọc sơ đồ

Với một chuỗi HTTP, dùng **sequence diagram** để thể hiện thứ tự theo thời gian; với route và nhiều nhánh, dùng **flowchart** để thể hiện quyết định.

| Ký hiệu | Cách hiểu | Ví dụ |
| --- | --- | --- |
| Một cột/lane | Thành phần tham gia lượt trao đổi | Client, CDN, gateway, origin |
| Mũi tên `A ->> B` | A gửi thông điệp hoặc gọi B | Client → Gateway |
| Mũi tên `B -->> A` | B trả response hoặc kết quả | Origin → Gateway |
| Nhãn trên mũi tên | Loại request/response hoặc thông tin đáng chú ý | `GET /v1/products/42`, `200 OK` |
| `alt / else` | Các khả năng **loại trừ nhau** trong ví dụ | Cache HIT hoặc MISS |
| `opt` | Một bước tùy chọn | Ghi trace nếu được bật |
| Ghi chú | Điều kiện, trách nhiệm, giao thức chặng | “HTTP/2 + TLS”, “Origin không nhận request” |
| Node quyết định ở flowchart | Điều kiện khiến đường đi rẽ nhánh | “Cache còn fresh?” |

**Không dùng độ dài mũi tên làm thước đo thời gian.** Nếu cần vẽ latency, ghi số đo thực được lấy từ công cụ/tracing, kèm định nghĩa và vị trí đo; đừng suy diễn từ khoảng cách trên sơ đồ.

### 2.1. Quy ước đặt tên lane

Nên đặt tên theo **vai trò ở request đang xét**, không chỉ theo công nghệ:

- `Browser / Mobile / Service client`: bên phát request.
- `DNS resolver`: thành phần tra tên, **không phải HTTP intermediary**.
- `CDN / Reverse proxy`: có thể phục vụ từ cache hoặc chuyển tiếp.
- `API gateway`: có thể route, auth, rate limit và tạo response sớm.
- `Load balancer`: chọn instance; L4 có thể không xử lý HTTP message.
- `Origin HTTP server`: có thẩm quyền tạo phản hồi cho tài nguyên đích.
- `Business service`: xử lý quy tắc, có thể nằm **bên trong cùng tiến trình origin**.
- `Database / Redis`: phụ thuộc dữ liệu, **không mặc định là một HTTP hop**.

Một chương trình có thể đảm nhiệm nhiều vai trò. Ví dụ, Nginx vừa là reverse proxy vừa làm load balancing; không cần vẽ hai hộp nếu thực tế chỉ có một thành phần. Ngược lại, nếu một CDN và một gateway độc lập có hai bộ log/timeout thì nên vẽ hai lane.

## 3. Phương pháp sáu bước để vẽ đúng đường đi và đường về

Cho bất kỳ API call nào, làm tuần tự:

**Bước 1 — Viết URL và một request cụ thể.** Chẳng hạn:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

URL đầy đủ là `https://api.example.test/v1/products/42?locale=vi`. Ở HTTP/1.1 ví dụ này, request target là path/query, `Host` mang authority; HTTP/2/3 dùng cách biểu diễn khác trên đường truyền.

**Bước 2 — Xác định client và điểm vào công khai.** Client kết nối đến đâu? DNS có thể trỏ tới CDN, gateway hay trực tiếp origin. Không gọi IP từ DNS là “origin IP” khi chưa xác minh.

**Bước 3 — Liệt kê các thành phần thực sự tham gia.** Ví dụ: browser → CDN → gateway → Product Service. Nếu Product Service truy vấn database thì vẽ thêm lane DB, nhưng gắn nhãn **truy vấn nội bộ**, không gọi đó là HTTP request nếu nó dùng protocol database.

**Bước 4 — Vẽ đường đi của request trước.** Mỗi mũi tên cho biết ai tạo/chuyển request tới ai, method/path còn giữ hay bị rewrite, và chặng đó dùng giao thức nào nếu cần.

**Bước 5 — Vẽ quyết định và đường về của response.** Hỏi thành phần nào **tạo status/body**; từ đó vẽ response quay lại. Nếu gateway trả `401` hoặc CDN trả từ cache, **không vẽ thêm mũi tên đến origin** trong nhánh ấy.

**Bước 6 — Chú thích bằng chứng và điểm chưa biết.** Dùng request ID, cache HIT/MISS, upstream status, thời gian chặng và log để xác minh. Nếu không có log upstream, ghi “chưa xác minh” thay vì suy đoán rằng một dịch vụ chắc chắn đã chạy.

Checklist nhanh:

| Câu hỏi | Nếu thiếu sẽ sai ở đâu? |
| --- | --- |
| Client gửi **request nào**, đến URL nào? | Nhầm tài nguyên/method |
| DNS trỏ tới điểm vào nào? | Nhầm CDN/gateway thành origin |
| **Ai có thể dừng request sớm?** | Vẽ thừa mũi tên tới backend |
| **Ai tạo response?** | Gán nhầm status cho origin |
| Có **request mới do redirect** hay **internal forwarding**? | Nhầm hai lượt request thành một |
| Mỗi chặng có connection/TLS/version riêng không? | Cho rằng browser và origin luôn dùng cùng HTTP version |
| Request có body hoặc dữ liệu nhạy cảm không? | Vẽ thiếu side effect hoặc lộ token |
| Có bằng chứng log/trace hay chỉ giả định? | Sơ đồ không đáng tin để debug |

## 4. Ví dụ nền tảng: GET đi thẳng tới origin

Client yêu cầu dữ liệu sản phẩm qua HTTP/1.1; giả sử không có HTTP intermediary:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin HTTP server

    C->>O: GET /v1/products/42
    Note over O: Route + kiểm tra dữ liệu
    O-->>C: 200 OK + Content-Type: application/json + body
```

Một request minh họa:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Cách đọc:

1. **Request line** mang method `GET`, path và HTTP version (trong dạng HTTP/1.1 minh họa).
2. `Host` liên kết request với authority đích; `Accept` cho biết client muốn JSON.
3. Origin xử lý tài nguyên hoặc gọi một tầng nghiệp vụ bên trong.
4. `200 OK` cùng `Content-Type` và body là **response**, đi về client qua chặng kết nối.
5. `Cache-Control` có thể cho phép cache giữ representation; không làm `GET` trở thành thao tác ghi.

Đừng vẽ riêng mũi tên “JSON response” trước rồi mũi tên “200 response” sau; **status, header, body thuộc cùng một HTTP response**, dù bytes được truyền theo nhiều chunk/frame và thời điểm.

### 4.1. Không phải mọi GET đều tới database

Nếu origin có application cache (ví dụ Redis), có thể vẽ:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin HTTP handler
    participant R as Redis application cache
    participant D as Database
    C->>O: GET /v1/products/42
    O->>R: Lookup product:42
    alt Cache app HIT
        R-->>O: Object đã lưu
    else Cache app MISS
        R-->>O: Không có giá trị
        O->>D: Đọc sản phẩm
        D-->>O: Product object
        O->>R: Lưu object với TTL
    end
    O-->>C: 200 OK + JSON
```

Hãy ghi rõ **cache ở đâu**. Cache ứng dụng trong Redis không đồng nghĩa HTTP cache của browser/CDN; origin vẫn đã nhận request dù dữ liệu được lấy từ Redis.

## 5. Thêm DNS, kết nối và TLS vào sơ đồ đúng cách

Trước khi gửi HTTP request qua HTTPS, client cần biết đích kết nối và thiết lập kênh bảo mật theo loại giao thức.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant D as DNS resolver
    participant E as Edge / HTTPS endpoint
    participant O as Origin

    C->>D: Tra tên api.example.test nếu cần
    D-->>C: Địa chỉ điểm vào
    Note over C,E: Thiết lập transport và TLS nếu chưa có connection phù hợp
    C->>E: HTTPS request
    E->>O: HTTP request upstream
    O-->>E: HTTP response
    E-->>C: HTTPS response
```

Các ranh giới cần diễn giải:

- **DNS lookup không phải HTTP request** tới API; DNS có thể được bỏ qua ở lượt gọi khi đã có thông tin/kết nối phù hợp.
- **TCP handshake/TLS handshake** không phải `GET`/`POST`; chúng là các bước transport/bảo mật trước khi gửi yêu cầu trên chặng tương ứng.
- Với HTTP/1.1 hoặc HTTP/2 qua HTTPS, thường là **TCP + TLS**. Với HTTP/3, request truyền qua **QUIC trên UDP**, tích hợp cơ chế bảo mật TLS 1.3.
- Nếu edge kết thúc TLS rồi gọi origin qua TLS mới, có **hai phiên TLS riêng**. Nếu chặng nội bộ chạy HTTP không mã hóa, phải đánh giá bảo mật chặng đó độc lập.
- Một kết nối HTTP/1.1 có thể tái sử dụng cho nhiều request; HTTP/2/3 có thể multiplex nhiều request/stream. Vì vậy **không mặc định vẽ một TCP/TLS handshake trước mọi request**.

**Chỉ đưa DNS và handshake vào sơ đồ khi chúng phục vụ câu hỏi.** Với bài toán route nghiệp vụ, có thể ghi chú “kết nối đã sẵn sàng”. Với lỗi DNS/TLS, phải vẽ hoặc chú thích chúng để không đánh đồng lỗi transport với HTTP status.

## 6. Hệ thống nhiều trung gian: route, load balance, origin và database

Giả sử một hệ thống bán hàng có:

- Hostname public `api.example.test` được phục vụ qua CDN.
- API gateway kiểm tra chính sách và route.
- Load balancer/chức năng chọn replica đưa request tới một trong các Order Service instance.
- Order Service truy cập database để lấy dữ liệu.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as CDN / Reverse proxy
    participant G as API gateway
    participant L as Load balancer / chọn replica
    participant O as Order Service (origin)
    participant D as Database

    C->>E: GET /v1/orders/123
    E->>G: Forward GET
    Note over G: Auth + route /v1/orders
    G->>L: Forward request tới Order Service
    L->>O: Chọn instance khả dụng
    O->>D: Truy vấn đơn 123
    D-->>O: Order data
    O-->>L: 200 OK + JSON
    L-->>G: HTTP response
    G-->>E: HTTP response
    E-->>C: 200 OK + JSON
```

Sơ đồ diễn giải **một lượt thành công**. Để không lẫn trách nhiệm, ghi đúng trên từng đoạn:

| Đoạn | Ý nghĩa của mũi tên | Quan sát hữu ích |
| --- | --- | --- |
| Client → CDN | Request từ bên ngoài | URL public, method, request headers, thời gian chặng |
| CDN → Gateway | Upstream request khi CDN chuyển tiếp | Cache MISS hay bypass, route, upstream hostname |
| Gateway → LB | Request đã qua chính sách cần chuyển đến nhóm dịch vụ | Auth result, rate limit, service name |
| LB → Order Service | Chọn replica cụ thể | Instance ID, health, connect/reuse |
| Order Service → Database | Truy vấn dữ liệu | Đây có thể là SQL/protocol DB, **không tự coi là HTTP** |
| Order Service → LB | HTTP response từ origin | Upstream status, body/metadata |
| LB → Gateway → CDN → Client | Đường về của response | Header có thể được thêm/chỉnh, cache, compression, timeout |

**Đặc biệt:** API gateway và load balancer có thể là cùng một tiến trình. Trong kiến trúc khác, LB có thể đứng trước gateway để chia lưu lượng tới nhiều gateway instance. Sơ đồ phải phản ánh **vị trí thực tế của thành phần** chứ không gán một thứ tự cố định cho mọi hệ thống.

### 6.1. Nếu backend tự gọi dịch vụ khác, hãy vẽ request lồng nhau

Order Service có thể gọi Inventory Service để lấy tồn kho:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service (origin của /orders)
    participant I as Inventory Service (origin của /stock)
    C->>O: GET /v1/orders/123
    O->>I: GET /v1/stock/42
    I-->>O: 200 OK + stock
    O-->>C: 200 OK + order representation
```

Có **hai HTTP request logic**: client → Order Service, rồi Order Service (đóng vai **HTTP client** trong lượt gọi mới) → Inventory Service. Response từ Inventory **không tự động là response gửi cho client ban đầu**; Order Service còn phải xử lý/biên soạn response của chính nó.

Không dùng một mũi tên “client → inventory” nếu client thực tế không gọi Inventory Service.

## 7. Cách ghi thông tin lên mũi tên: đủ ý mà không rối

Một mũi tên request nên có **tối thiểu method và target path**; nếu quan trọng, ghi thêm header/body, nhãn chặng và quyền.

### 7.1. Request GET

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
X-Request-ID: req-001

```

Nhãn tối giản trên sơ đồ: `GET /v1/products/42?locale=vi`.

Ghi chú cạnh lane gateway/origin: `Accept: application/json`, `Accept-Language: vi` khi cần phân tích **content negotiation**; `X-Request-ID` khi cần đối chiếu log.

### 7.2. Request POST có body và side effect

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: demo-order-001

{"productId":42,"quantity":1}
```

Nhãn sơ đồ: `POST /v1/orders (JSON, Idempotency-Key)`. Ghi lại **tác dụng phụ** “commit đơn #123” tại lane origin/database nếu nó đã thực sự xảy ra. Không đặt `Idempotency-Key` vào sơ đồ nếu hệ thống không hỗ trợ cơ chế đó; đây là chính sách API, không phải HTTP tự chống tạo trùng.

### 7.3. Response gồm status, header và body

```http
HTTP/1.1 201 Created
Location: /v1/orders/123
Content-Type: application/json

{"id":123,"status":"created"}
```

Nhãn sơ đồ: `201 Created + Location: /v1/orders/123`, thêm “JSON body” nếu cần. `Content-Type` cho biết kiểu response body, còn `Location` trong trường hợp `201` thường trỏ tài nguyên chính mới tạo.

### 7.4. Bảng nhãn theo mục tiêu vẽ

| Mục tiêu | Request label nên ghi | Response label nên ghi |
| --- | --- | --- |
| Định tuyến | Method + path/query + host khi cần | Status + upstream đích |
| Xác thực | Credential **có/không**, không ghi secret | `401`/`403` và nơi tạo |
| Phân tích JSON | `Content-Type` + body schema/fields chính | `Content-Type`, status, body shape |
| Cache | `Cache-Control` request, `If-None-Match` nếu có | `Cache-Control`, `ETag`, `Vary`, `Age`, `200`/`304` |
| Redirect | Method + URL ban đầu | `3xx` + `Location`, request mới sau đó |
| Chẩn đoán lỗi | Request ID, route, chặng, deadline | Status **do ai tạo**, transport failure, timeout |
| Chẩn đoán kết nối | HTTP version, TLS endpoint, port | Có/không response HTTP; connection reset/close |

**Không ghi bearer token, cookie session ID, mật khẩu hoặc raw PII** lên sơ đồ công khai. Dùng ký hiệu `<redacted>` hoặc “auth header present” là đủ cho mục đích kỹ thuật.

## 8. Nhánh thứ nhất: cache HIT, MISS và revalidation

Nếu sơ đồ chỉ vẽ đường đi tới origin, nó sẽ sai khi **HTTP cache trả lời trước**.

### 8.1. Browser cache HIT: không có request mạng

```mermaid
sequenceDiagram
    participant C as Browser + private HTTP cache
    participant E as CDN / Edge
    participant O as Origin
    Note over C: Có representation fresh trong HTTP cache
    Note over C: Ứng dụng nhận lại dữ liệu từ browser cache
    Note over E,O: Không có request mạng mới ở nhánh này
```

Browser vẫn có thao tác ứng dụng muốn lấy tài nguyên, nhưng có thể dùng HTTP cache nội bộ theo chính sách thay vì gửi network request. Khi vẽ, **đừng dựng mũi tên đến CDN chỉ để sơ đồ trông cân đối**.

### 8.2. CDN cache HIT và MISS

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN shared cache
    participant O as Origin
    C->>E: GET /v1/products/42
    alt Cache HIT còn fresh
        E-->>C: 200 OK + body từ cache
        Note over O: Không nhận GET này
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 OK + ETag + Cache-Control + body
        E-->>C: 200 OK + body
    end
```

Ở nhánh HIT, mũi tên response **bắt đầu từ CDN**, không phải origin. Dữ liệu có thể có nguồn gốc từ một response origin trước đó, nhưng origin **không xử lý request hiện tại**.

### 8.3. Revalidation: origin trả 304, client có thể nhận 200

Lượt đầu, origin cho phép cache:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"

{"id":42,"name":"Bình giữ nhiệt"}
```

Khi bản lưu đã stale và cần kiểm tra, cache có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-v7"

```

Nếu biểu diễn chưa đổi, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-v7"
Cache-Control: public, max-age=60

```

`304` **không có body**. Vẽ thành hai loại status ở hai chặng:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Cache trung gian
    participant O as Origin
    C->>E: GET /v1/products/42
    Note over E: Bản lưu stale, có ETag
    E->>O: GET + If-None-Match: "product-42-v7"
    O-->>E: 304 Not Modified (không body)
    Note over E: Dùng body trước đó + metadata cập nhật
    E-->>C: 200 OK + body từ cache
```

Với conditional GET trực tiếp từ client, chính client có thể nhận `304`. Không khẳng định mọi cache luôn chuyển `304` thành `200`; sơ đồ trên giả định **client không gửi điều kiện**, còn cache tự revalidate một bản lưu.

### 8.4. Những ghi chú cache bắt buộc khi vẽ

- **Cache key:** URI, method và các biến thể liên quan; `Vary` có thể phân biệt theo `Accept-Language`, `Accept-Encoding`...
- **Freshness:** `Cache-Control: max-age`/`s-maxage` và `Age` giúp đánh giá dùng lại bản lưu; chỉ thị `no-cache` nghĩa là cần revalidate, không phải cấm lưu.
- **Dữ liệu riêng tư:** `private` ngăn shared cache lưu; `no-store` yêu cầu cache không lưu theo chính sách HTTP. Không dùng `public` cho response theo user/tenant nếu gây lộ dữ liệu.
- **Application cache:** Redis phía origin là một tầng khác; CDN MISS có thể vẫn là Redis HIT.

Nếu không biết cache HIT/MISS, hãy vẽ **hai nhánh giả định** thay vì khẳng định request đã tới database.

## 9. Nhánh thứ hai: redirect là một request mới

Một lỗi phổ biến là vẽ `301` hoặc `308` thành mũi tên “gateway tự chuyển request tới URL mới”. **HTTP redirect** là response cho client, rồi client **có thể phát sinh request tiếp theo**.

Giả sử endpoint cũ `/v1/products/42` chuyển sang `/v2/products/42`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge / Gateway
    participant O as Product origin

    C->>E: GET /v1/products/42
    E-->>C: 308 Permanent Redirect + Location: /v2/products/42
    Note over C: Client cân nhắc và theo redirect
    C->>E: GET /v2/products/42 (request mới)
    E->>O: GET /v2/products/42
    O-->>E: 200 OK + JSON
    E-->>C: 200 OK + JSON
```

Response đầu tiên là **`308`**, response của request thứ hai là **`200`**. Khi debug, cần có hai mốc request và có thể hai request ID; không gộp chúng thành một response `200` nếu muốn hiểu hành trình.

### Redirect so với internal forwarding

```text
Forward nội bộ:
Client -> Gateway -> Origin
Client <- Gateway <- Origin
    Client không cần gọi URL mới.

Redirect:
Client -> Gateway
Client <- Gateway : 3xx + Location
Client -> đích trong Location (request mới, có thể qua gateway khác)
Client <- đích mới : response kế tiếp
```

Các chi tiết cần ghi trên sơ đồ:

- `307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu giữ method/body khi client tự động theo redirect.
- `303 See Other` thường làm client truy cập URI khác bằng `GET`, ngoại trừ `HEAD`.
- `301` và `302` có hành vi tương thích lịch sử, đặc biệt khả năng `POST` trở thành `GET` ở một số client.
- `Location` có thể chỉ tới hostname khác; lúc đó **cookie, Authorization và TLS trust** cần được đánh giá cho request mới. Không giả định secret sẽ hoặc nên được gửi tới host mới.
- Redirect có thể do CDN, reverse proxy hoặc origin tạo. Chỉ log/tracing mới cho biết tầng thực tế trong một request cụ thể.

## 10. Nhánh thứ ba: gateway từ chối trước khi tới origin

Gateway có thể xác thực token, giới hạn tốc độ hoặc kiểm tra route trước khi forward:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    C->>G: GET /v1/orders/123
    alt Thiếu credential hợp lệ
        G-->>C: 401 Unauthorized + WWW-Authenticate
        Note over O: Không nhận request
    else Vượt rate limit
        G-->>C: 429 Too Many Requests
        Note over O: Không nhận request
    else Được phép và route hợp lệ
        G->>O: Forward GET /v1/orders/123
        O-->>G: 200 OK + JSON hoặc lỗi ứng dụng
        G-->>C: Response tương ứng
    end
```

Ở hai nhánh đầu, **không có mũi tên gateway → origin**. Trong các hệ thống có security middleware ở origin, request có thể đi đến server rồi mới bị từ chối; khi đó hãy đưa tầng middleware vào sơ đồ cho đúng.

Phân biệt status theo ý nghĩa:

| Status | Có thể được tạo ở đâu? | Khi vẽ cần chú thích |
| --- | --- | --- |
| `401 Unauthorized` | Gateway, security middleware hoặc origin | Bên yêu cầu credential; thông tin `WWW-Authenticate` phù hợp |
| `403 Forbidden` | Gateway hoặc logic phân quyền của origin | Đã hiểu nhưng không cho phép |
| `404 Not Found` | Gateway không có route hoặc origin không thấy tài nguyên | Bước nào xác định “không thấy”? |
| `405 Method Not Allowed` | Router/gateway/framework | Resource/route cho phép method nào; `Allow` |
| `429 Too Many Requests` | Gateway/rate limiter hoặc origin | Ai áp quota, có `Retry-After` không? |
| `500 Internal Server Error` | Thành phần HTTP gặp lỗi xử lý | Chưa đủ để quy cho một class Java |
| `503 Service Unavailable` | Gateway/LB hoặc origin | Có backend healthy, có bảo trì/quá tải không? |

Đừng đặt nhãn “origin trả `401`” nếu log xác nhận gateway tự chặn. Ngược lại, cũng không được gán mọi `403` cho gateway chỉ vì gateway có mặt.

## 11. Nhánh thứ tư: lỗi ở đường truyền và gateway timeout

Có ba loại tình huống cần vẽ khác nhau:

### 11.1. DNS/TCP/TLS lỗi trước HTTP

```mermaid
sequenceDiagram
    participant C as Client
    participant D as DNS resolver
    participant E as HTTPS endpoint
    C->>D: Tra api.example.test
    D-->>C: DNS lookup thất bại
    Note over C: Không có HTTP response để đọc
    Note over E: Không nhận HTTP request
```

Lỗi DNS, lỗi certificate hoặc không kết nối được có thể khiến client nhận **exception/transport error mà không có status code HTTP**. Không vẽ `HTTP 500` hoặc `HTTP 504` nếu không thành phần HTTP nào thực sự gửi response.

Nếu DNS thành công nhưng TLS handshake lỗi, thay nhãn trên mũi tên bằng **TLS failure** và giữ nguyên kết luận: chưa có HTTP response thành công để đọc.

### 11.2. Proxy tạo 502 hoặc 504

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: GET /v1/orders/123
    G->>O: Forward GET
    Note over G,O: Không nhận upstream response hợp lệ hoặc kịp thời
    alt Upstream response không hợp lệ / lỗi gateway phù hợp
        G-->>C: 502 Bad Gateway
    else Hết thời gian chờ upstream
        G-->>C: 504 Gateway Timeout
    end
```

Mũi tên `502`/`504` **bắt đầu ở gateway**. Có thể origin chưa nhận request, đã nhận nhưng xử lý chậm, hoặc đã hoàn tất nhưng response không đến gateway. Muốn xác định, cần log mỗi chặng và thời điểm thực tế.

### 11.3. Response bị mất sau khi origin đã ghi dữ liệu

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database
    C->>G: POST /v1/orders (Idempotency-Key nếu API hỗ trợ)
    G->>O: Forward POST
    O->>D: COMMIT tạo đơn #123
    D-->>O: Thành công
    Note over C,G: Client mất kết nối / hết timeout
    O-->>G: 201 Created + Location: /v1/orders/123
    Note over C: Không chắc đã nhận được HTTP response
```

Đây là phần **đường về bị đứt**. Sơ đồ cần phân biệt rõ:

- **Business side effect đã xảy ra** tại database (nếu log xác nhận).
- Origin có thể đã tạo `201`.
- Client có thể **không nhận `201`**, nên không có bằng chứng từ góc nhìn client rằng đơn hàng đã được tạo.
- Nếu retry `POST` tùy tiện, có thể tạo dữ liệu trùng. Cần idempotency key/đối soát trạng thái theo hợp đồng API.

Trong hình, không vẽ mũi tên `G -->> C: 201` vì đang xét kịch bản **response không tới client**.

### 11.4. Lỗi giữa chừng khi streaming

Với response tải file hoặc stream dài, origin có thể đã gửi status `200` và một phần body trước khi xảy ra lỗi. Sau khi header đã được gửi, thành phần server thường **không thể đổi ngược status thành `500`** cho những byte đã tới client. Khi vẽ, hãy chú thích:

```text
Origin -> Client: 200 OK + bắt đầu stream
Origin -X-> Client: lỗi giữa body / kết nối đóng
Client: đã nhận một phần body, có thể thấy truncated transfer
```

Một response HTTP có thể bắt đầu rồi bị truyền **không hoàn chỉnh**. Không gom trường hợp này vào “origin trả `500`” nếu thực tế status trên wire vẫn là `200`.

## 12. Content negotiation: response nào được chọn, cache giữ biến thể nào?

Khi client gửi `Accept` và `Accept-Language`, một origin có thể chọn nhiều dạng biểu diễn cho cùng URI. Đây là lý do sơ đồ cần ghi **header quyết định representation**, không chỉ path.

Ví dụ:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept, Accept-Language

<binary PDF body>
```

Ở đây `<binary PDF body>` là **ký hiệu minh họa**, không phải bytes của PDF thật. Sơ đồ:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Cache
    participant O as Report Origin
    C->>E: GET /v1/reports/7, Accept: application/pdf
    E->>O: Forward GET (nếu không có bản cache hợp lệ)
    Note over O: Chọn PDF tiếng Việt theo Accept / Accept-Language
    O-->>E: 200 + application/pdf + Vary
    E-->>C: Response phù hợp theo chính sách cache
```

Với dữ liệu báo cáo riêng tư, `private` ngăn shared cache lưu; browser private cache có thể lưu trong giới hạn chính sách. Nếu dữ liệu nhạy cảm và không muốn HTTP cache lưu, cần cân nhắc `no-store`.

Các quyết định cần chú thích:

- `Accept`: kiểu biểu diễn client muốn nhận; khi không có biểu diễn phù hợp có thể gặp `406 Not Acceptable`.
- `Content-Type`: kiểu body thực tế đang truyền; nếu request body có media type không được hỗ trợ, có thể gặp `415 Unsupported Media Type`.
- `Accept-Encoding` / `Content-Encoding`: thương lượng/công bố encoding của representation (ví dụ nén), **khác với TLS**.
- `Vary`: cache phải chọn đúng biến thể theo header request ảnh hưởng representation.
- Nếu CDN nén hoặc biến đổi representation, metadata như `Content-Encoding`, `Content-Length` và validators phải phản ánh body phù hợp.

Không vẽ “CDN trả PDF” từ cache khi chỉ biết CDN có một bản JSON cho cùng URI; cache key/`Vary` có thể yêu cầu bản lưu khác.

## 13. HTTP version và kết nối: vẽ trên chặng, không vẽ lên người dùng

Một request logic có thể dùng các protocol khác nhau giữa từng cặp thành phần:

```mermaid
flowchart LR
    C["Browser"] -->|"HTTP/3 trên QUIC"| E["CDN edge"]
    E -->|"HTTP/2 + TLS"| G["Gateway"]
    G -->|"HTTP/1.1 trên mạng nội bộ"| O["Origin"]
```

**Không suy từ HTTP/3 ở browser rằng ứng dụng origin chạy QUIC.** Cũng không suy từ `Connection: keep-alive` của một chặng rằng mọi chặng khác dùng chung socket.

### 13.1. Phân biệt ba số lượng

| Đối tượng | Ví dụ | Không được suy ra |
| --- | --- | --- |
| **HTTP request logic** | Một `GET /v1/products/42` từ browser | Không mặc nhiên bằng số kết nối TCP |
| **Kết nối/stream mỗi chặng** | Browser ↔ CDN có một QUIC connection nhiều stream | Không mặc nhiên bằng một người dùng |
| **Phiên người dùng** | Cookie/session hoặc bearer token xuyên nhiều request | Không mặc nhiên gắn với một socket |

Ở HTTP/1.1, một connection có thể chở nhiều request nối tiếp. HTTP/2 và HTTP/3 có khả năng multiplex nhiều request/stream. Nếu proxy tái sử dụng connection đến origin cho request của nhiều user, origin **không được dùng địa chỉ peer/connection ID như user identity**.

### 13.2. Vị trí của TLS termination

Nếu CDN nhận HTTPS rồi gửi HTTP đến origin:

```text
Browser == HTTPS/TLS ==> CDN
CDN     == HTTP nội bộ ==> Origin
```

Sơ đồ chỉ ra chặng đầu có bảo vệ TLS, còn chặng thứ hai phải được xem xét bảo mật riêng. Nếu CDN kết nối HTTPS tới origin, ghi thêm một TLS session mới. Nếu load balancer L4 dùng TLS passthrough, nó có thể không đọc HTTP path/header/body để route theo API.

## 14. Mẫu sơ đồ để dùng trong thiết kế hoặc điều tra sự cố

### 14.1. Mẫu kiến trúc tổng quan

Dùng khi cần giải thích đường đi **có thể có**:

```mermaid
flowchart LR
    C["Client"] --> E["CDN / Reverse proxy"]
    E --> G["Gateway"]
    G --> L["Load balancer / service discovery"]
    L --> O["Origin application"]
    O --> D[("Database / downstream")]
```

Nhược điểm: chưa thể hiện status và chiều response. **Đừng dùng riêng sơ đồ này** để kết luận thành phần nào tạo `504` hoặc request nào bị chặn.

### 14.2. Mẫu sequence cho một request thành công

Dùng khi cần thể hiện **thứ tự và đường về**:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as Edge
    participant O as Origin
    C->>E: GET /resource
    E->>O: Forward GET /resource
    O-->>E: 200 OK + representation
    E-->>C: 200 OK + representation
```

Mỗi mũi tên response về đúng lane ở chặng ngay trước. Nếu intermediary biến đổi response, ghi rõ vị trí và metadata thay đổi.

### 14.3. Mẫu decision flow cho các nhánh

Dùng khi cần phân biệt **có tới origin hay không**:

```mermaid
flowchart TD
    A["Client yêu cầu GET"] --> B{"Browser HTTP cache fresh?"}
    B -->|"Có"| BC["Browser trả bản lưu"]
    B -->|"Không"| E["Request tới CDN"]
    E --> F{"CDN cache fresh?"}
    F -->|"Có"| EC["CDN trả 200 từ cache"]
    F -->|"Không"| G{"Gateway policy cho phép?"}
    G -->|"Không"| ERR["Gateway tạo 4xx"]
    G -->|"Có"| O["Origin xử lý"]
    O --> RES["Origin tạo HTTP response"]
    RES --> BACK["Response quay về qua gateway/CDN"]
    BACK --> CLIENT["Client nhận response"]
    BC --> DONE["Hoàn tất ở client"]
    EC --> DONE
    ERR --> DONE
    CLIENT --> DONE
```

Đây là mô hình giản lược, chưa thể hiện revalidation/redirect. Khi bổ sung, đừng “nối” `304` và `3xx` sai ý nghĩa: `304` dùng bản lưu theo điều kiện, còn `3xx` có thể phát sinh request mới từ client.

### 14.4. Mẫu ghi chú nguồn bằng chứng

Khi diagram được dùng để điều tra production, chú thích:

| Mũi tên / sự kiện | Bằng chứng cần có |
| --- | --- |
| Client gửi request | Client log/DevTools/curl trace, thời điểm, request ID |
| Gateway nhận request | Gateway access log, route, upstream |
| Cache HIT/MISS | Cache metrics/log hoặc header nhà cung cấp đã được xác minh |
| Origin handler chạy | Application request/span log |
| Database đã commit | Transaction log/audit record phù hợp |
| Origin tạo response | Application/runtime log, upstream status |
| Client nhận đủ body | Client completion event, response status/length/checksum nếu phù hợp |
| Timeout tại chặng nào | Timeout config + timestamp + upstream timing |

Ký hiệu rõ “**observed**” so với “**assumed**” giúp người đọc biết mũi tên nào đã được chứng minh. Một header như `Via` hoặc `Server` không phải bằng chứng đầy đủ của mọi hop; HTTP intermediary có thể ẩn hoặc sửa metadata theo chính sách.

## 15. Thực hành lập sơ đồ từ một trace HTTP

### 15.1. Thu thập những gì client có thể thấy

Giả sử có API thử nghiệm thực sự đang chạy; các hostname `*.example.test` ở bài này chỉ là ví dụ và cần thay bằng host phù hợp:

```bash
# Hiển thị status, response headers và body
curl --include \
  -H 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Quan sát request, kết nối và các bước client nhìn thấy
curl --verbose \
  https://api.example.test/v1/products/42

# Theo chuỗi redirect nếu chủ động muốn thực hiện request tiếp theo
curl --include --location \
  https://api.example.test/old-path

# Thực hiện conditional GET theo ETag minh họa
curl --include \
  -H 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

`curl --verbose` có thể in credentials, cookie hoặc thông tin nhạy cảm; chỉ lưu/chia sẻ đầu ra đã che dữ liệu. Curl chủ yếu nhìn thấy **chặng client ↔ điểm vào**, không tự liệt kê các kết nối gateway → origin.

### 15.2. Vẽ dựa trên dữ liệu từng chặng

Giả sử log một request cho biết:

| Vị trí | Sự kiện đã ghi | Kết luận có thể vẽ |
| --- | --- | --- |
| Client | `GET /v1/products/42` → `200` | Client có HTTP response |
| CDN | `MISS`, upstream gateway được gọi | Có mũi tên CDN → gateway |
| Gateway | Route tới Product Service, upstream status `200` | Có mũi tên gateway → Product Service |
| Product Service | Handler xử lý, Redis HIT | Origin nhận request, không truy vấn DB lần này |
| Redis | Có object `product:42` | Vẽ mũi tên app → Redis, **không vẽ** app → DB ở lần này |

Từ đó vẽ:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN (MISS)
    participant G as Gateway
    participant O as Product Service
    participant R as Redis

    C->>E: GET /v1/products/42
    E->>G: Forward GET
    G->>O: Forward GET
    O->>R: Lookup product:42
    R-->>O: HIT + object
    O-->>G: 200 OK + JSON
    G-->>E: 200 OK + JSON
    E-->>C: 200 OK + JSON
```

Nếu Product Service không có log và CDN ghi HIT, **bỏ những mũi tên sau CDN** đối với request ấy. Đừng chỉnh sự thật để khớp một sơ đồ kiến trúc “chuẩn”.

### 15.3. Phân tích thời gian

Nếu cần thêm timing, có thể ghi:

- Thời gian **client quan sát** từ lúc gọi đến lúc nhận đủ response.
- Thời gian **gateway chờ upstream** từ log của gateway.
- Thời gian **origin xử lý handler** từ span của ứng dụng.
- Thời gian **truy vấn database** nếu có.

Các mốc này có thể chồng lấp hoặc không cùng định nghĩa; **không tự cộng chúng thành tổng latency** nếu thiếu cách đo và đồng hồ tham chiếu. Không ghi số mili giây không có nguồn đo vào sơ đồ production.

## 16. Ví dụ tổng hợp: đặt hàng qua nhiều chặng

Một người dùng xem sản phẩm và tạo đơn. Có **hai HTTP request độc lập**, mỗi request có đường đi và đường về riêng:

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as CDN / Edge
    participant G as API gateway
    participant P as Product Service
    participant O as Order Service
    participant D as Database

    C->>E: GET /v1/products/42
    alt CDN có bản fresh
        E-->>C: 200 OK + sản phẩm từ cache
    else CDN MISS
        E->>G: Forward GET
        G->>P: Route tới Product Service
        P->>D: Đọc sản phẩm
        D-->>P: Product data
        P-->>G: 200 OK + JSON
        G-->>E: 200 OK + JSON
        E-->>C: 200 OK + JSON
    end

    C->>E: POST /v1/orders + JSON
    E->>G: Forward POST theo policy
    G->>O: Route tới Order Service
    O->>D: Kiểm tra quy tắc và ghi đơn
    D-->>O: COMMIT order #123
    O-->>G: 201 Created + Location
    G-->>E: 201 Created + Location
    E-->>C: 201 Created + Location
```

Cách đọc chính xác:

1. `GET /v1/products/42` có thể **dừng tại CDN** nếu bản lưu còn fresh. Trong trường hợp MISS minh họa, nó tiếp tục đến Product Service và database.
2. `POST /v1/orders` là request **khác**, có body và tác dụng phụ. Sơ đồ minh họa không dùng cache để phát lại POST.
3. Gateway có thể áp auth/rate limit với cả hai; ở luồng thành công, gateway cho qua theo cấu hình.
4. `201 Created` do Order Service tạo, `Location` chỉ tới tài nguyên đơn đã tạo. Các trung gian chuyển response về client.
5. Nếu mũi tên response bị đứt sau commit, client phải dùng cơ chế kiểm tra kết quả/idempotency thay vì khẳng định POST chưa thành công.
6. Một kết nối client–CDN có thể mang cả hai request hoặc không, tùy HTTP version và chính sách kết nối. Sơ đồ sequence trên **không cam kết** số socket.

## 17. Những lỗi thường gặp khi vẽ

- **Chỉ vẽ client → server, quên đường về.** Mỗi request cần chỉ ra ai tạo response và nó tới client thế nào, trừ trường hợp transport failure được đánh dấu rõ.
- **Vẽ origin tham gia mọi request.** Browser cache HIT hoặc CDN cache HIT có thể hoàn thành trước origin.
- **Vẽ DNS là một HTTP proxy.** DNS lookup là hoạt động tra tên, không phải chặng forward HTTP request.
- **Đồng nhất một request với một TCP connection.** Keep-alive, HTTP/2 và HTTP/3 cho phép tái sử dụng/multiplexing.
- **Cho rằng browser và origin dùng cùng HTTP version.** Mỗi chặng proxy có thể dùng version và TLS khác.
- **Đánh đồng redirect với forwarding.** Redirect trả `3xx` rồi client phát request mới; forwarding là proxy gửi upstream.
- **Vẽ `304` có JSON body.** `304 Not Modified` không có body; cache dùng representation đã lưu.
- **Vẽ `504` là response từ origin.** Với gateway timeout, gateway thường tạo `504`; nguyên nhân gốc có thể nằm ở bất kỳ chặng upstream nào.
- **Vẽ `201` đã tới client dù kết nối ngắt.** Origin tạo response không bảo đảm client nhận nó.
- **Cho rằng DB tự trả status `404`.** Business code/HTTP adapter mới quyết định HTTP response; DB thường giao tiếp bằng giao thức riêng.
- **Không ghi nơi cache nằm.** Cache Redis trong origin khác HTTP cache của CDN/browser.
- **Dựa vào header public để khẳng định mọi hop.** Cần log/trace từ các thành phần; header có thể bị sửa hoặc không được thêm.
- **Đưa token/cookie thật vào sơ đồ.** Dùng nhãn trừu tượng và bảo vệ credential.
- **Vẽ một đường đi “chắc chắn” từ thông tin không đủ.** Phải nêu giả định hoặc nhánh chưa xác minh.

## 18. Bài tập tự kiểm tra

**Tình huống A.** Client gửi `GET /v1/products/42`. CDN cho biết cache HIT còn fresh và trả `200 OK`. Hãy mô tả những lane và mũi tên **phải có**; origin có nhận request lần này không?

**Tình huống B.** Gateway nhận `GET /v1/orders/123` rồi trả `401 Unauthorized` vì không có token. Trên sơ đồ nên đặt mũi tên response từ đâu? Có nên vẽ request sang Order Service?

**Tình huống C.** Client gọi `GET /old`, nhận `308 Location: /new` rồi theo redirect; endpoint `/new` trả `200`. Hãy cho biết có bao nhiêu request và hai response status lần lượt là gì.

**Tình huống D.** CDN revalidate bằng `If-None-Match`, origin trả `304` không body. Client không gửi conditional request nhưng nhận `200` có body. Hãy giải thích mũi tên response ở từng chặng.

**Tình huống E.** Browser dùng HTTP/3 tới CDN, CDN dùng HTTP/2 tới gateway, gateway dùng HTTP/1.1 tới origin. Nếu vẽ một mũi tên request từ browser tới origin và ghi duy nhất “HTTP/3”, sơ đồ sai ở điểm nào?

**Tình huống F.** Client gửi `POST /v1/orders`; database commit thành công nhưng kết nối tới client bị reset trước khi nhận response. Hãy vẽ trạng thái request, commit, response và cho biết có nên retry không điều kiện.

**Tình huống G.** Một response trả sai ngôn ngữ khi đi qua CDN. Origin sinh tiếng Việt cho `Accept-Language: vi` và tiếng Anh cho `en`. Nên chú thích những header/cache rule nào trên sơ đồ để điều tra?

**Tình huống H.** Client không phân giải được DNS. Có nên vẽ mũi tên “origin → client: `500`” không? Vì sao?

**Tình huống I.** Product Service có Redis HIT khi phục vụ request CDN MISS. Hãy vẽ những mũi tên nào giữa CDN, origin, Redis và database.

**Tình huống J.** Một request bị `504`. Bạn chỉ có client status và không có log gateway/upstream. Có thể khẳng định origin đã xử lý hay chưa? Trên sơ đồ cần ghi điều gì?

### Gợi ý đáp án

1. **A:** Client → CDN với `GET` và CDN → Client với `200` từ cache. Không cần vẽ request tới origin; origin không nhận request mới trong nhánh HIT.
2. **B:** Mũi tên `401` bắt đầu tại gateway rồi trở về client. Không vẽ Gateway → Order Service khi chính gateway chặn trước.
3. **C:** Có **hai request**: `GET /old` nhận `308`, sau đó `GET /new` nhận `200`. `308` là response của request thứ nhất, không phải forwarding.
4. **D:** CDN → origin là conditional GET; origin → CDN là `304` không body. CDN dùng body đã lưu, rồi CDN → client có thể là `200` với representation hoàn chỉnh.
5. **E:** Đã bỏ qua các proxy và các chặng có phiên bản riêng. Cần ít nhất chú thích HTTP/3, HTTP/2, HTTP/1.1 tại từng kết nối tương ứng.
6. **F:** Vẽ POST đến origin, COMMIT tại database, rồi đường response bị đứt trước client. Không retry POST tùy tiện; cần idempotency key hoặc đối soát kết quả theo hợp đồng.
7. **G:** Ghi `Accept-Language` trên request, `Content-Language` và `Vary: Accept-Language` trên response, cache key/variant và HIT/MISS tại CDN.
8. **H:** Không. DNS thất bại thường xảy ra trước HTTP; client không có HTTP status `500` để đọc.
9. **I:** CDN → origin vì CDN MISS; origin → Redis và Redis → origin vì app cache HIT; origin → CDN → client với response. **Không vẽ** origin → database cho lượt request đó nếu Redis đã đáp ứng.
10. **J:** Không thể khẳng định. `504` là HTTP response gateway timeout, nhưng tình trạng xử lý ở origin chưa rõ. Ghi “upstream outcome unknown”, bổ sung nhánh giả định hoặc chờ bằng chứng log/trace.

---

**Ghi nhớ:** Một sơ đồ HTTP đúng phải thể hiện **đường request đi tới đâu, ai quyết định tiếp tục hay dừng, ai tạo response, và response quay lại theo những chặng nào**. Hãy bắt đầu với client, điểm vào và origin; thêm gateway, load balancer, cache và phụ thuộc theo kiến trúc thực; gắn method/path/header/body lên request, status/header/body lên response; dùng nhánh cho cache, redirect và lỗi. Khi không có HTTP response do lỗi mạng, hoặc khi request đã commit nhưng response thất lạc, **đừng vẽ một kết quả mà client chưa nhận**. Phân biệt rõ sự kiện quan sát được với giả định chính là giá trị lớn nhất của sơ đồ request–response trong thiết kế và vận hành.
