# Proxy, reverse proxy và các bước trung gian trên đường truyền HTTP

Trong HTTP request–response, client gửi yêu cầu đến một tài nguyên, còn **origin server** là bên có thẩm quyền tạo phản hồi cho tài nguyên đó. Tuy nhiên, trên hệ thống thực tế, client thường **không kết nối trực tiếp với origin**. Request có thể đi qua forward proxy của doanh nghiệp, CDN, reverse proxy, API gateway, load balancer hoặc các tầng mạng khác trước khi đến ứng dụng.

Hiểu các thành phần trung gian giúp trả lời những câu hỏi quan trọng: *Ai nhận request trước? Ai thực sự xử lý nghiệp vụ? Vì sao client nhận `200 OK` dù origin không thấy request? `502` và `504` sinh ra ở đâu? HTTPS được giải mã ở chặng nào?* Đây là nền tảng để đọc đúng URL, method, status code, header, body, kết nối và phiên bản HTTP trong toàn bộ hành trình client–server.

## 1. Trước tiên: proxy là gì?

**HTTP proxy** là một thành phần trung gian tham gia vào việc nhận request từ một phía và giao tiếp với phía tiếp theo để phục vụ yêu cầu. Proxy có thể chuyển tiếp thông điệp, chọn upstream, kiểm tra chính sách, sử dụng cache, tạo redirect hoặc trả lỗi ngay tại tầng trung gian.

Hai cách triển khai thường gặp nhất:

- **Forward proxy** (proxy phía client): được client hoặc mạng của client sử dụng để đi đến các server đích. Nó đại diện cho phía đang **muốn truy cập tài nguyên**.
- **Reverse proxy** (proxy phía server): đứng trước một hay nhiều origin/backend và nhận request từ Internet hoặc mạng nội bộ. Nó đại diện cho phía đang **cung cấp tài nguyên**.

Cả hai đều có thể nhận và gửi HTTP request; tên gọi thể hiện **vị trí, cách sử dụng và phía được đại diện**, không phải hai giao thức HTTP khác nhau.

### So sánh nhanh

| Tiêu chí | Forward proxy | Reverse proxy |
| --- | --- | --- |
| Thường do bên nào triển khai? | Doanh nghiệp, tổ chức hoặc người sử dụng client | Chủ hệ thống website/API |
| Mục đích điển hình | Điều khiển kết nối ra ngoài, chính sách truy cập, ghi nhận truy cập, cache | Phân phối tải, kết thúc TLS, bảo vệ backend, định tuyến, cache |
| Client có biết proxy không? | Với *explicit proxy*, client biết và được cấu hình dùng proxy | Client thường gọi hostname public như bình thường, không cần biết backend phía sau |
| Server đích có thấy client trực tiếp không? | Thường chỉ thấy địa chỉ mạng của proxy, trừ khi có cơ chế truyền thông tin phù hợp | Origin thường thấy kết nối từ reverse proxy |
| Ai chọn server đích? | Client đưa ra đích; proxy áp dụng chính sách và kết nối tới đích đó | Proxy chọn backend dựa trên host, path, cấu hình và trạng thái hệ thống |
| Ví dụ | Proxy truy cập Internet của công ty | Nginx/Envoy/HAProxy trước cụm ứng dụng; CDN edge trước origin |

> **Lưu ý:** “Client nhìn thấy proxy” và “server biết proxy” là hai vấn đề độc lập. Một reverse proxy vẫn có thể thêm header thông báo đã qua proxy; một forward proxy cũng có thể bị ẩn ở tầng mạng, dù client không chủ động cấu hình.

## 2. Ba hành trình request thường gặp

### 2.1. Không có HTTP proxy

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as Origin server
    C->>O: GET /v1/products/42
    O-->>C: 200 OK + JSON
```

Client kết nối tới endpoint mà nó phân giải từ hostname trong URL. Nếu server đó có thẩm quyền đối với tài nguyên đích, nó xử lý và tạo response. Vẫn có các thành phần **tầng mạng** như router, switch hoặc NAT trên đường đi, nhưng chúng **không mặc nhiên là HTTP proxy**: thường không đọc và xử lý thông điệp HTTP như một bên tham gia giao thức.

### 2.2. Đi qua forward proxy

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant P as Forward proxy
    participant O as Origin server
    C->>P: Request tới origin
    P->>O: Chuyển tiếp request
    O-->>P: HTTP response
    P-->>C: Response hoặc phản hồi do proxy tạo
```

Client được cấu hình dùng proxy để truy cập ra ngoài. Proxy có thể kiểm soát đích được phép truy cập, yêu cầu xác thực proxy, tạo log hoặc áp dụng chính sách mạng. Nếu proxy không chuyển tiếp được, **nó có thể tự trả một HTTP response lỗi** cho client mà origin không nhận được request.

### 2.3. Đi qua reverse proxy

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant R as Reverse proxy
    participant O as Origin backend
    C->>R: GET https://api.example.test/v1/products/42
    Note over R: Chọn upstream theo cấu hình
    R->>O: GET /v1/products/42
    O-->>R: 200 OK + JSON
    R-->>C: 200 OK + JSON
```

Client chỉ cần biết URL public. Reverse proxy tiếp nhận request, quyết định backend đích rồi trả response. Origin có thể lắng nghe trên mạng nội bộ và không được công bố trực tiếp ra Internet.

### 2.4. Forward proxy và reverse proxy có thể cùng xuất hiện

```mermaid
flowchart LR
    C["Ứng dụng trong công ty"] --> F["Forward proxy của công ty"]
    F --> E["CDN / Reverse proxy public"]
    E --> G["API gateway / Load balancer"]
    G --> O["Origin server"]
    O --> DB[("Database")]
```

Ở từng chặng, thành phần trung gian có thể vừa **nhận request với vai trò server đối với chặng trước**, vừa **khởi tạo request với vai trò client đối với chặng sau**. Database trong sơ đồ không phải một HTTP intermediary chỉ vì origin truy vấn nó; database là phụ thuộc phục vụ nghiệp vụ.

## 3. “Bước trung gian trên đường truyền” gồm những gì?

Các thành phần dưới đây có thể cùng tham gia nhưng **không đồng nghĩa**:

| Thành phần | Công việc chủ yếu | Là HTTP intermediary trong mọi trường hợp? |
| --- | --- | --- |
| DNS resolver | Phân giải tên miền thành thông tin định tuyến đến địa chỉ mạng | **Không**; DNS hoạt động trước hoặc ngoài trao đổi HTTP |
| Router/switch/NAT | Chuyển gói tin, chuyển tiếp hoặc dịch địa chỉ mạng | **Không**; thường không xử lý HTTP request/response |
| Firewall mạng | Áp dụng luật lọc lưu lượng | Không nhất thiết; tùy tầng kiểm tra |
| Forward proxy | Chuyển tiếp truy cập từ phía client, áp dụng chính sách | **Có**, nếu đang hoạt động như HTTP proxy |
| CDN edge | Đưa nội dung gần client, có cache, đôi khi có logic edge | Thường **có** khi phục vụ HTTP |
| Reverse proxy | Nhận request trước origin và định tuyến tới upstream | **Có** |
| API gateway | Quản lý các API: route, auth, rate limit, quota, chuyển đổi | Thường **có**, có thể tự tạo response |
| Load balancer | Phân phối lưu lượng tới nhiều backend | **Tùy loại**: L4 cân bằng TCP/UDP; L7 có thể hiểu HTTP |
| Origin server | Tạo response có thẩm quyền cho tài nguyên đích | Là phía cuối có thẩm quyền; không gọi là intermediary của chính tài nguyên đó |

**Đừng đếm số “hop HTTP” chỉ bằng số router mạng.** Một request có thể đi qua nhiều router IP nhưng chỉ qua một kết nối HTTP từ client đến origin. Ngược lại, reverse proxy có thể tạo hai kết nối HTTP riêng biệt, dù client và origin ở gần nhau.

### “Server trả dữ liệu” không luôn là “origin đã xử lý”

CDN/reverse proxy có thể hoàn thành request bằng cache HIT. API gateway có thể trả `401 Unauthorized`, `403 Forbidden` hoặc `429 Too Many Requests` trước khi backend chạy. Load balancer hoặc proxy có thể trả `502 Bad Gateway` khi upstream lỗi. Để biết request thực sự đi tới đâu, cần quan sát **log/tracing của từng chặng**, không thể chỉ nhìn status response.

## 4. Đọc thông điệp HTTP khi qua forward proxy

### 4.1. HTTP không mã hóa qua explicit forward proxy

Khi client được cấu hình sử dụng explicit proxy cho URL `http://shop.example.test/products/42`, request gửi **đến proxy** có thể dùng dạng *absolute-form* của request target trong HTTP/1.1:

```http
GET http://shop.example.test/products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Proxy kiểm tra URL và gửi yêu cầu đến server đích. Một request do proxy tạo trên chặng tới origin thường có dạng *origin-form*:

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Via: 1.1 company-proxy.example.test

```

Ở ví dụ này, `Via` là header tiêu chuẩn cho biết thông điệp đã được chuyển qua proxy. Trong thực tế, nhiều trung gian hoặc chính sách riêng tư có thể ảnh hưởng đến thông tin được thể hiện; **không được coi `Via` là nhật ký đầy đủ, đáng tin cậy của mọi chặng**.

Cả hai đoạn đều minh họa cùng method, host và tài nguyên đích, nhưng khác cách ghi request target trong HTTP/1.1. Proxy có thể sửa một số header hoặc chặn request theo chính sách; client không nên giả định hai bản thông điệp phải giống nhau từng byte.

### 4.2. HTTPS qua explicit forward proxy và phương thức CONNECT

Với URL `https://api.example.test/v1/products/42`, HTTP proxy thông thường không đọc request HTTPS bên trong. Trước hết, client yêu cầu proxy mở một **đường hầm (tunnel)** đến host và port đích:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Proxy cho phép kết nối và trả, ví dụ:

```http
HTTP/1.1 200 Connection Established

```

Sau đó, client thiết lập **TLS qua tunnel** với đích HTTPS và truyền dữ liệu HTTP bên trong kênh TLS. Với CONNECT tunneling thông thường **không có TLS interception**, forward proxy có thể biết đích kết nối và metadata của phiên, nhưng không giải mã được method, path, header và body của HTTP bên trong tunnel.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Explicit proxy
    participant O as HTTPS origin / entrypoint
    C->>P: CONNECT api.example.test:443
    P->>O: Mở kết nối TCP đến đích
    P-->>C: 200 Connection Established
    Note over C,O: TLS handshake qua tunnel
    C->>O: GET /v1/products/42 bên trong TLS
    O-->>C: HTTP response bên trong TLS
    Note over P: Chuyển tiếp byte; không giải mã HTTP trong tunnel thông thường
```

**Ngoại lệ cần phân biệt:** nếu tổ chức dùng giải pháp TLS inspection và thiết bị được client tin cậy như một điểm kết thúc TLS, thiết bị có thể giải mã, kiểm tra rồi mã hóa lại lưu lượng. Đây là mô hình vận hành khác với tunnel CONNECT thuần túy, cần chính sách, cấu hình tin cậy và quản trị chứng chỉ phù hợp.

Một số dạng proxy hiện đại sử dụng cơ chế tunnel khác hoặc biến thể của CONNECT trên HTTP/2/HTTP/3; ví dụ trên tập trung vào **CONNECT của HTTP/1.1** để học cấu trúc request–response dễ quan sát.

### 4.3. Proxy authentication khác origin authentication

- `407 Proxy Authentication Required`: **proxy** yêu cầu client xác thực với proxy; header liên quan là `Proxy-Authenticate` và `Proxy-Authorization`.
- `401 Unauthorized`: **server phục vụ tài nguyên đích** yêu cầu xác thực với tài nguyên, thường dùng `WWW-Authenticate` và `Authorization`.

Không được trộn hai loại credentials. Khi proxy thực hiện chuyển tiếp request, nó phải tuân thủ phạm vi áp dụng của header xác thực; **`Proxy-Authorization` dành cho proxy, không phải secret để chuyển đến origin**.

## 5. Reverse proxy tiếp nhận URL và chọn upstream như thế nào?

Giả sử người dùng gọi:

```text
https://api.example.test/v1/orders/123?include=items
└https┘ └────host─────┘└────path──────┘└─query───┘
```

Trình duyệt phân giải hostname và kết nối đến địa chỉ được DNS công bố. Địa chỉ đó có thể trỏ tới CDN hoặc reverse proxy, **không nhất thiết tới máy chạy ứng dụng Order Service**.

Sau khi nhận request, reverse proxy có thể định tuyến theo host, path, method và cấu hình. Ví dụ minh họa:

| Request public | Upstream được chọn | Trách nhiệm ở backend |
| --- | --- | --- |
| `GET /v1/products/42` | `product-service:8080` | Đọc dữ liệu sản phẩm |
| `POST /v1/orders` | `order-service:8080` | Tạo đơn hàng |
| `GET /v1/orders/123` | `order-service:8080` | Đọc đơn hàng |
| `GET /health` | Reverse proxy trả tại chỗ, nếu được cấu hình | Không cần ứng dụng origin |
| `GET /unknown` | Có thể trả `404` tại gateway | Không tới backend nếu không có route |

Đây là **quy tắc giả định** cho một hệ thống minh họa, không phải luật cố định của HTTP. Tùy cấu hình, proxy có thể **giữ nguyên path/query**, **viết lại path**, thay `Host` hoặc thêm header. Backend phải biết URL nào được công bố và cách ứng dụng được mount phía sau proxy.

### Host, authority và SNI có vai trò khác nhau

- Trong HTTP/1.1, trường `Host` giúp xác định authority của request để định tuyến đúng virtual host.
- Trong HTTP/2 và HTTP/3, thông tin đích thường nằm ở pseudo-header `:authority` cùng `:scheme` và `:path`.
- Với HTTPS, TLS thường dùng **SNI** khi thiết lập kết nối để chọn chứng chỉ hoặc cấu hình TLS. Nó hoạt động ở lớp TLS, không phải header HTTP.

Cấu hình phải xử lý trường hợp các thông tin định tuyến không nhất quán theo quy tắc của giao thức và chính sách máy chủ. Không nên tự động tin mọi `Host` hoặc header được client đưa vào khi tạo absolute URL trong response, xử lý redirect hay xác thực liên kết.

### Reverse proxy không thay thế origin về mặt nghiệp vụ

Reverse proxy có thể kết thúc TLS, chọn backend, lọc request và áp dụng chính sách. Nhưng khi `Order Service` chịu trách nhiệm tạo đơn hàng, **service đó vẫn cần kiểm tra nghiệp vụ và quyền thao tác**. Không được suy rằng request đã đi qua gateway thì chắc chắn hợp lệ, trừ khi kiến trúc có hợp đồng tin cậy rõ ràng và đảm bảo các đường truy cập không thể đi vòng chính sách.

## 6. HTTPS kết thúc ở đâu khi có reverse proxy?

Một cấu hình phổ biến:

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS/TLS #1"| E["CDN / Reverse proxy\nTLS termination"]
    E -->|"HTTPS/TLS #2 hoặc HTTP nội bộ"| O["Origin"]
```

Khi reverse proxy **TLS terminate**, nó nhận và giải mã request HTTP của client, có thể kiểm tra method/header/body rồi tạo kết nối mới tới upstream. Vì thế:

1. **TLS #1** bảo vệ chặng client → reverse proxy.
2. **Chặng reverse proxy → origin** cần được xem xét riêng. Nó có thể dùng HTTPS với phiên TLS mới, hoặc HTTP trên mạng nội bộ nếu kiến trúc cho phép.
3. Kết nối được mã hóa từ client tới edge **không tự chứng minh** kết nối edge → origin cũng được mã hóa.
4. Nếu client cần xác thực server và bảo mật dữ liệu toàn hành trình, phải thiết kế niềm tin và bảo vệ ở từng điểm kết thúc TLS phù hợp.

Một load balancer L4 có thể **không giải mã TLS** mà chỉ chuyển luồng byte tới backend. Đây là khác biệt căn bản so với reverse proxy L7 đọc và xử lý HTTP.

## 7. HTTP request/response thay đổi gì sau mỗi chặng?

Giả sử client gọi:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Connection: keep-alive

```

Reverse proxy chuyển đến origin qua một kết nối khác. Request ở chặng sau **vẫn cần giữ ngữ nghĩa tài nguyên và method**, nhưng không nhất thiết giữ nguyên tất cả các byte và header của request ban đầu.

| Thành phần | Khi đi qua reverse proxy |
| --- | --- |
| URL đích / `Host` | Có thể giữ nguyên authority public hoặc được cấu hình dùng hostname upstream; origin cần hiểu route phù hợp |
| Method, path, query | Thường chuyển tiếp theo cùng ngữ nghĩa; có thể viết lại path theo cấu hình |
| Header ứng dụng như `Accept`, `Content-Type` | Thường được chuyển tiếp; có thể được kiểm tra/chỉnh sửa có chủ đích |
| `Authorization` / `Cookie` | Chứa dữ liệu nhạy cảm; phải được chuyển tiếp hoặc thay thế theo phạm vi xác thực và thiết kế tin cậy |
| `Connection` và các trường hop-by-hop | Chỉ liên quan kết nối hiện tại; intermediary phải xử lý, không chuyển tiếp nguyên xi |
| `Content-Length`, `Transfer-Encoding` | Liên quan cách đóng khung thông điệp; có thể thay đổi khi proxy nhận/đọc/gửi lại body |
| `Content-Encoding` | Mô tả mã hóa nội dung (ví dụ `gzip`), khác với mã hóa truyền tải TLS; proxy có thể nén/giải nén và điều chỉnh metadata phù hợp |
| Phiên bản HTTP | Có thể thay đổi theo từng chặng |
| Địa chỉ IP peer | Origin thường nhìn thấy proxy là peer mạng trực tiếp, không phải IP của client |

### Hop-by-hop và end-to-end

**Hop-by-hop** là thông tin chỉ có ý nghĩa trên một kết nối giữa hai bên kề nhau. Trong HTTP/1.1, `Connection` và những field được liệt kê trong `Connection` liên quan tới kết nối hiện tại và phải được xử lý khi chuyển tiếp. `Transfer-Encoding` cũng là phần đóng khung/truyền thông điệp theo các quy tắc tương ứng, không phải định dạng nghiệp vụ của JSON.

**End-to-end** là ngữ nghĩa dành cho client và thành phần phục vụ tài nguyên, chẳng hạn `Accept`, `Content-Type` và ý nghĩa của status. Điều đó không có nghĩa mọi intermediary đều bị cấm thay đổi chúng: một reverse proxy được cấu hình chuyển đổi biểu diễn có thể chỉnh sửa response, nhưng phải bảo đảm tính nhất quán giữa body, `Content-Type`, `Content-Encoding`, độ dài, cache và validator.

HTTP/2, HTTP/3 có các quy tắc riêng về field kết nối; ví dụ, không thể tùy tiện mang header `Connection` của HTTP/1.1 sang HTTP/2. Khi proxy chuyển đổi phiên bản giao thức, nó phải tái tạo thông điệp hợp lệ cho chặng tiếp theo.

### Thông tin nguồn client qua proxy

Origin thường chỉ thấy địa chỉ của proxy. Hệ thống có thể truyền thêm thông tin:

- `Forwarded`: header tiêu chuẩn mô tả các thông tin như địa chỉ peer phía trước, host và scheme trong chuỗi proxy.
- `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`: các header phổ biến, không cùng mức chuẩn hóa như `Forwarded`.
- Header request ID / trace context, ví dụ `X-Request-ID` hoặc các trường `traceparent` theo chuẩn tracing nếu hệ thống có triển khai.

**Các header này không tự đáng tin**. Client Internet có thể cố tình gửi giá trị giả mạo. Proxy tại ranh giới tin cậy cần xóa hoặc chuẩn hóa giá trị đầu vào theo chính sách; ứng dụng origin chỉ nên suy ra client IP/scheme thật từ **danh sách proxy đáng tin cậy và quy tắc phân tích chuỗi proxy rõ ràng**.

Sai cấu hình có thể dẫn tới kiểm soát tốc độ sai IP, log sai nguồn, lừa tạo link `http` thay cho `https`, hoặc tin nhầm header host do kẻ khác cung cấp.

## 8. Cache tại CDN/reverse proxy: request có thể dừng ở edge

CDN hoặc caching reverse proxy có thể lưu response theo chính sách HTTP. Cùng một URL không đảm bảo mọi lần đều tới origin.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge/cache
    participant O as Origin
    C->>E: GET /v1/products/42
    alt Cache HIT còn fresh
        E-->>C: 200 OK + body từ cache
        Note over O: Không nhận request này
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 OK + Cache-Control + ETag
        E-->>C: 200 OK + body
    else Cache cần revalidate
        E->>O: GET + If-None-Match
        O-->>E: 304 Not Modified
        E-->>C: 200 OK + body đã lưu
    end
```

Ví dụ origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

Các header quan trọng:

| Header | Vai trò đối với proxy cache |
| --- | --- |
| `Cache-Control: public, max-age=60` | Cho phép shared cache sử dụng biểu diễn theo quy tắc thời gian đã nêu, nếu đáp ứng điều kiện cache |
| `Cache-Control: private` | Shared cache không được lưu response; private cache có thể lưu nếu phù hợp |
| `Cache-Control: no-store` | Chỉ thị cache không lưu response hoặc request tương ứng |
| `ETag` / `If-None-Match` | Cho phép kiểm tra lại biểu diễn có thay đổi không |
| `Last-Modified` / `If-Modified-Since` | Cơ chế revalidation dựa vào mốc thay đổi |
| `Vary: Accept-Language` | Cache phải phân biệt các biến thể theo header `Accept-Language` |
| `Age` | Cho biết tuổi của response theo mô hình cache khi response có qua cache |

Nếu biểu diễn không đổi, origin có thể trả `304 Not Modified` **không có body**. Edge sử dụng body đã lưu để tạo response phù hợp cho client, có thể là `200 OK`. Vì thế một lần **client nhìn thấy `200`** không chứng minh origin vừa tạo `200` trên chặng nội bộ.

**Lưu ý bảo mật:** nội dung cá nhân hóa hoặc có token/cookie cần chính sách cache thích hợp. `public` trong ví dụ chỉ phù hợp dữ liệu sản phẩm thực sự công khai. Những response chứa thông tin cá nhân không được đưa vào shared cache chỉ vì người triển khai muốn tăng tốc.

### GET, POST và cache

HTTP cache thường tập trung vào các response `GET`; khả năng cache một response còn tùy ngữ nghĩa method và metadata cho phép. `POST` không tự nhiên là thao tác có thể phục vụ bằng bản sao cũ như `GET`. Proxy không được “cache mọi request” hoặc tự động phát lại các thao tác thay đổi dữ liệu mà không hiểu hợp đồng API.

## 9. Proxy có thể tạo redirect và thương lượng nội dung

### Redirect

Reverse proxy có thể được cấu hình trả `301 Moved Permanently` hoặc `308 Permanent Redirect` để chuyển hostname/path; origin cũng có thể tạo redirect nghiệp vụ. Ví dụ:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

Client nhận `3xx` và có thể gửi **request mới** đến URL trong `Location`. Nếu hostname thay đổi, request mới có thể đi qua một proxy/CDN khác. Với `307` và `308`, khi tự động theo redirect, client phải giữ method và body; `303` thường hướng client truy xuất tài nguyên khác bằng `GET` (trừ `HEAD`). `301`/`302` có hành vi tương thích lịch sử đối với `POST`, cần kiểm tra cách thư viện xử lý.

**Redirect khác với proxy forwarding:** forwarding xảy ra khi proxy tự kết nối tới upstream để thực hiện request; redirect là một **HTTP response** yêu cầu client xem xét thực hiện request mới.

### Content negotiation

Client có thể gửi:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Accept-Encoding: gzip, br

```

Origin quyết định biểu diễn phù hợp hoặc trả `406 Not Acceptable` nếu không thể đáp ứng các ràng buộc thương lượng được hỗ trợ. CDN có thể giữ **nhiều biến thể** theo các header ảnh hưởng tới biểu diễn, được công bố bằng `Vary`. Proxy có thể nén response theo cấu hình, nhưng nếu thay đổi body đã mã hóa phải đồng bộ `Content-Encoding`, validator và metadata cache liên quan.

Không nhầm:
- `Accept` = media type client muốn nhận.
- `Content-Type` = media type của body được gửi trong thông điệp này.
- `Accept-Encoding` = cách mã hóa nội dung mà client có thể nhận.
- `Content-Encoding` = cách body đã được mã hóa ở mức biểu diễn.
- TLS = mã hóa và xác thực **kết nối bảo mật giữa các đầu mút TLS**, không phải `Content-Encoding`.

## 10. Mã lỗi nào phát sinh ở proxy?

| Tình huống | Response client có thể thấy | Điều cần hiểu |
| --- | --- | --- |
| Explicit forward proxy yêu cầu xác thực | `407 Proxy Authentication Required` | Xác thực **với proxy**, khác `401` của origin |
| Reverse proxy/gateway từ chối truy cập | `403 Forbidden` | Có thể origin chưa nhận request |
| Gateway áp dụng quota/rate limit | `429 Too Many Requests` | Có thể kèm `Retry-After`; cần giảm tốc độ theo chính sách |
| Proxy không có upstream khả dụng | `503 Service Unavailable` | Có thể do gateway/load balancer trả |
| Proxy nhận response không hợp lệ từ upstream hoặc gặp lỗi upstream phù hợp | `502 Bad Gateway` | Proxy đang làm gateway; lỗi không nhất thiết nằm trong handler của origin |
| Gateway chờ upstream không kịp | `504 Gateway Timeout` | Đã có HTTP response từ gateway, có thể origin chưa kịp phản hồi |
| Origin lỗi xử lý nghiệp vụ không dự kiến | `500 Internal Server Error` | Có thể được origin tạo rồi proxy chuyển tiếp |
| DNS, TCP hoặc TLS lỗi trước khi nhận HTTP response | Không có HTTP status đáng tin để đọc | Client quan sát lỗi kết nối hoặc timeout |

**`502`, `503`, `504` là các tín hiệu để điều tra**, không phải bằng chứng tuyệt đối về thiết bị gây lỗi. Cùng một status có thể do nhiều thành phần tạo ra hoặc chuyển tiếp.

### Timeout của từng chặng

```text
Client ─────── Reverse proxy ─────── Origin ─────── Database
  8s timeout       5s upstream timeout    10s query
```

Nếu truy vấn database kéo dài, proxy có thể trả `504` sau khoảng chờ cấu hình trong khi origin vẫn còn đang xử lý (tùy server/framework và cách hủy tác vụ). Nếu client tự timeout trước, **client có thể không nhận được HTTP response**, dù proxy hoặc origin tiếp tục công việc.

Với `POST` tạo đơn hàng hoặc thanh toán, client không nhận response **không có nghĩa thao tác chưa xảy ra**. Retry cần giới hạn và thường cần **idempotency key** hoặc cơ chế đối soát để tránh xử lý trùng.

## 11. Phiên bản giao thức và connection là chuyện của từng chặng

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/3 trên QUIC"| E["CDN edge"]
    E -->|"HTTP/2 trên TLS"| P["Reverse proxy nội bộ"]
    P -->|"HTTP/1.1"| O["Origin application"]
```

Trong cùng một request logic:

- Client có thể thương lượng HTTP/3 với CDN.
- CDN có thể dùng HTTP/2 tới reverse proxy.
- Reverse proxy có thể dùng HTTP/1.1 tới origin.
- Mỗi chặng có **kết nối, thời gian chờ, cơ chế tái sử dụng kết nối và quy tắc framing riêng**.
- HTTP/2 có multiplexing trên kết nối và HTTP/3 sử dụng QUIC; cả hai vẫn bảo toàn các ngữ nghĩa chính của HTTP method, status và field.

Do đó, khi quan sát trình duyệt dùng HTTP/3, **không thể kết luận origin server cũng đang dùng HTTP/3**. Connection pooling của proxy, idle timeout và giới hạn số kết nối upstream đều có thể gây lỗi hoặc nghẽn dù client chỉ thấy một API call.

Không nên suy ra sơ đồ hop thực tế từ một giá trị `HTTP/2` mà công cụ client in ra: giá trị đó thường chỉ phản ánh **chặng mà công cụ đang giao tiếp**.

## 12. Minh họa cấu hình reverse proxy với Nginx

Ví dụ sau dành cho mục đích học tập, giả sử Nginx có certificate/key hợp lệ và một ứng dụng nội bộ nghe ở `127.0.0.1:8080`. Cấu hình chuyển tiếp các request `/api/` tới backend và **giữ nguyên path**.

```nginx
upstream application_backend {
    server 127.0.0.1:8080;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;

    location /api/ {
        proxy_pass http://application_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Đọc cấu hình theo hành trình:

1. Client gửi HTTPS tới `api.example.test`; **Nginx kết thúc TLS** tại port `443`.
2. Request có path `/api/products/42` được khớp với `location /api/`.
3. `proxy_pass http://application_backend` không có phần URI bổ sung nên request được chuyển tới backend với path tương ứng, thay vì tự động xóa `/api/`.
4. `Host` được đặt theo host đã nhận. `X-Forwarded-Proto` cho backend biết scheme ở chặng public.
5. Ví dụ đặt `X-Forwarded-For` bằng `$remote_addr` để chuyển địa chỉ **peer trực tiếp của Nginx**; nếu có CDN hoặc proxy khác đứng trước, đó có thể là IP của CDN, **không phải IP cuối cùng của người dùng**.
6. `proxy_connect_timeout` và `proxy_read_timeout` áp dụng cho các giai đoạn kết nối/đọc upstream theo cơ chế của Nginx; chúng không có nghĩa tổng request bắt buộc xong trong đúng 3 hoặc 10 giây.

Trong triển khai thật, cần hoàn thiện chính sách mạng/tin cậy, xử lý các header từ proxy trước đó, TLS từ proxy tới upstream nếu cần, xác thực và phân quyền, size limit, logging và quan sát sức khỏe upstream. Không lấy các header `X-Forwarded-*` từ Internet làm nguồn tin cậy khi không có bước chuẩn hóa. Cấu hình trên chỉ minh họa vai trò reverse proxy và các hop.

## 13. Thực hành quan sát bằng curl

Các hostname `*.example.test` là tên minh họa; muốn chạy thực tế cần thay bằng endpoint của môi trường học tập và một forward proxy đang hoạt động.

### 13.1. Quan sát response public

```bash
# Hiển thị status, response headers và body
curl --include https://api.example.test/v1/products/42

# Xem thương lượng kết nối, request/response
curl --verbose https://api.example.test/v1/products/42

# Thấy chuỗi redirect khi có response 3xx
curl --include --location https://api.example.test/old-path
```

`--verbose` cho biết nhiều thông tin về chặng kết nối mà curl nhìn thấy. Nó **không tự cung cấp log mọi proxy nội bộ**. Không chia sẻ output chứa `Authorization`, cookies hoặc dữ liệu người dùng.

### 13.2. Đi qua explicit forward proxy

```bash
# Proxy 127.0.0.1:3128 chỉ là địa chỉ ví dụ, phải có proxy chạy thật
curl --verbose \
  --proxy http://127.0.0.1:3128 \
  http://shop.example.test/products/42

# Với HTTPS, curl thông thường yêu cầu CONNECT để tạo tunnel
curl --verbose \
  --proxy http://127.0.0.1:3128 \
  https://api.example.test/v1/products/42
```

Quan sát sự khác biệt: với HTTP thông thường, proxy có thể nhận absolute-form target; với HTTPS, client thường gửi `CONNECT` tới proxy rồi thực hiện TLS qua tunnel. Nếu proxy yêu cầu xác thực, có thể nhận `407` trước khi tunnel được thiết lập.

### 13.3. Kiểm tra cache/revalidation

```bash
# Yêu cầu bình thường: chú ý Cache-Control, ETag, Age, Vary
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Giả sử response trước có ETag "product-42-v7"
curl --include \
  --header 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

Response `304` cho conditional `GET` nghĩa là có thể tái sử dụng một biểu diễn đã lưu; không phải “trả JSON rỗng”. Một số CDN có header `X-Cache`, `CF-Cache-Status` hay tên riêng để báo cache HIT/MISS; chúng **không phải header tiêu chuẩn chung của mọi proxy**, nên cần đọc tài liệu hoặc cấu hình của nhà cung cấp.

### 13.4. Chẩn đoán theo từng chặng

Khi client thấy response chậm hoặc `502`/`504`, có thể đối chiếu theo trình tự:

1. **Client → edge:** DNS, IP đích, TLS, HTTP version, request ID, thời gian kết nối và thời gian chờ.
2. **Edge/gateway:** request có được nhận, cache HIT/MISS, route nào được chọn, upstream được gọi hay không, status do edge tạo hay nhận từ upstream.
3. **Gateway → origin:** DNS/địa chỉ nội bộ, TLS nếu dùng, kết nối, upstream timeout, số kết nối bận, health check.
4. **Origin:** log và trace của handler, xác thực, truy vấn dữ liệu, thời gian xử lý, lỗi downstream.
5. **Chiều response:** status/header do origin phát ra, proxy có biến đổi gì, có áp dụng cache, compression hoặc redirect không.

Dùng **request ID/trace ID nhất quán** qua các hệ thống và log từ **các thành phần đáng tin** giúp lần theo chính xác một yêu cầu. Chỉ dựa vào header response công khai hoặc một dòng log trình duyệt thường chưa đủ để xác định bên gây lỗi.

## 14. Những nhầm lẫn thường gặp

- **“Proxy và reverse proxy là hai HTTP protocol khác nhau.”** Không. Cả hai là vai trò triển khai thành phần trung gian; HTTP còn có các method, phiên bản và quy tắc áp dụng theo mỗi chặng.
- **“Có status `200` thì chắc origin vừa chạy.”** Không. CDN có thể trả `200` từ cache mà không gọi origin.
- **“HTTPS đảm bảo từng chặng tới database được mã hóa.”** Không. HTTPS bảo vệ các đầu mút TLS tương ứng; phải xem TLS terminate ở đâu và các chặng tiếp theo được bảo vệ thế nào.
- **“Proxy luôn xem được nội dung HTTPS.”** Không. Forward proxy dùng CONNECT tunnel thông thường không giải mã HTTP bên trong TLS; TLS inspection là mô hình khác.
- **“`X-Forwarded-For` luôn là IP thật của người dùng.”** Không. Nó có thể là giá trị giả mạo hoặc một chuỗi qua nhiều proxy; cần kiểm tra nguồn tin cậy.
- **“`502` chắc chắn là bug ở origin.”** Không. Lỗi có thể nằm ở kết nối, TLS, định tuyến, phản hồi không hợp lệ hoặc thành phần upstream.
- **“`504` là client không nhận được HTTP response.”** Không. `504` chính là một **HTTP response do gateway tạo**; client timeout trước khi có response lại là trường hợp khác.
- **“Redirect và proxy forward là cùng thao tác.”** Không. Redirect phản hồi cho client địa chỉ mới; proxy forwarding tự liên lạc upstream.
- **“HTTP/3 ở trình duyệt đồng nghĩa HTTP/3 tới origin.”** Không. Mỗi chặng có thể dùng phiên bản HTTP khác nhau.
- **“Mọi thiết bị đi qua mạng đều là HTTP proxy.”** Không. DNS resolver, router, switch hay NAT thông thường không chuyển tiếp ở tầng ngữ nghĩa HTTP.

## 15. Câu hỏi tự kiểm tra

**Tình huống 1.** Trình duyệt nhận `200 OK` từ CDN, nhưng đội backend không thấy request nào trong log của origin. Đây có chắc là mất log không? Kể một lời giải thích hợp lý.

**Tình huống 2.** Một ứng dụng dùng forward proxy để gọi `https://api.example.test/v1/orders`. Khi proxy thiết lập tunnel CONNECT thông thường, nó có đọc được JSON trong `POST` không? Điều kiện nào khiến câu trả lời thay đổi?

**Tình huống 3.** Client nhận `407 Proxy Authentication Required`; cần xử lý khác gì với `401 Unauthorized`?

**Tình huống 4.** Gateway trả `504 Gateway Timeout`. Vì sao không thể khẳng định chắc rằng origin chưa thực hiện thay đổi dữ liệu? Cần lưu ý gì nếu retry `POST`?

**Tình huống 5.** Trình duyệt dùng HTTP/3 và API backend chỉ hỗ trợ HTTP/1.1. Điều đó có bắt buộc lỗi không? Một reverse proxy có thể giải quyết thế nào?

**Tình huống 6.** Origin ghi địa chỉ client bằng giá trị `X-Forwarded-For` bất kỳ từ request. Tại sao đây có thể là vấn đề bảo mật?

### Gợi ý đối chiếu

1. Không chắc mất log. CDN có thể phục vụ **cache HIT**, nên origin không nhận request mới.
2. Với CONNECT tunnel và TLS end-to-end thông thường, proxy không đọc được JSON bên trong. Nếu triển khai **TLS inspection/termination** với trust phù hợp, thiết bị trung gian có thể đọc/kiểm tra nội dung.
3. `407` là xác thực đối với **proxy** bằng cơ chế proxy auth; `401` thuộc tài nguyên/origin, thường dùng cơ chế xác thực của API.
4. `504` cho biết gateway đợi upstream quá lâu; origin có thể đang hoặc đã thực hiện thao tác. `POST` có thể tạo trùng; cần timeout/retry có kiểm soát và **idempotency key** hoặc đối soát.
5. Không nhất thiết lỗi. Reverse proxy có thể giao tiếp HTTP/3 với browser và HTTP/1.1 với backend; các chặng có kết nối/phiên bản riêng.
6. Client có thể tự đặt header đó để **giả mạo IP**, gây sai log, vượt rate limit hoặc làm sai chính sách. Chỉ tin thông tin do proxy được tin cậy đưa vào sau khi chuẩn hóa.

---

**Ghi nhớ:** Forward proxy chủ yếu đại diện phía client; reverse proxy đứng trước hệ thống phục vụ tài nguyên. Một request HTTP có thể qua nhiều chặng, bị chặn, cache hoặc redirect trước khi đến origin. Ở mỗi chặng, phiên bản HTTP, kết nối và TLS có thể khác nhau; request/response cũng có thể được trung gian biến đổi theo các quy tắc giao thức. Khi đọc URL, method, status code, header và body, luôn xác định **thành phần nào đã nhận yêu cầu, thành phần nào tạo response, và có hay không một response HTTP thực sự**.
