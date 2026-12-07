# Nhận diện rủi ro do khác biệt xử lý HTTP giữa proxy và máy chủ

Một ứng dụng có thể xác thực chính xác ở Spring Security và dùng parameter binding đúng cách nhưng vẫn gặp rủi ro nếu **proxy, gateway, CDN, WAF và máy chủ ứng dụng không hiểu cùng một HTTP request theo cùng một cách**. Ví dụ, proxy cho rằng một đường dẫn thuộc khu vực công khai, trong khi backend lại chuẩn hóa nó thành đường dẫn quản trị; hoặc hai thành phần không thống nhất **điểm kết thúc request** trên kết nối HTTP/1.1 được dùng lại. Những khác biệt ấy có thể làm sai quyết định định tuyến, kiểm tra quyền, caching và ghi log.

Bài học thuộc chương **Cấu hình ứng dụng** của module **DEVSECOPS_SAST_DAST**. Mục tiêu là **nhận diện, điều tra và giảm thiểu sự không nhất quán trong xử lý HTTP giữa các lớp trung gian và origin server**, đồng thời biết dùng **Semgrep, CodeQL** để phân tích những đường tin cậy trong code, và dùng **OWASP ZAP** cùng các test DAST có giới hạn để kiểm tra cấu hình đang chạy.

**Kết thúc bài, bạn có thể:**

- Vẽ đường đi của request qua client → CDN/WAF → reverse proxy/API gateway → load balancer → ứng dụng Spring và xác định nơi từng quyết định bảo mật được thực hiện.
- Giải thích những khác biệt về **HTTP framing** (Content-Length, Transfer-Encoding, HTTP/2 → HTTP/1.1), **authority/Host**, header lặp và header do proxy cấp.
- Phân tích lỗi do **giải mã đường dẫn, normalize URL, query parameter trùng lặp, method override và chuyển tiếp headers**, đặc biệt khi quyền được kiểm tra ở một lớp nhưng dữ liệu được xử lý ở lớp khác.
- Phân biệt **request smuggling/desynchronization**, lỗi cache key, auth bypass và open redirect do sai trust boundary; không nhầm một phản hồi 400 với bằng chứng lỗ hổng.
- Thiết kế **phép thử không phá hoại trên staging cô lập**, có hai điểm quan sát, kiểm tra điều kiện trước/sau và dừng khi có dấu hiệu mất đồng bộ.
- Dùng SAST để ưu tiên các điểm đọc `Forwarded`/`X-Forwarded-*` hoặc các wrapper URL; dùng DAST để xác minh hành vi thật; ghi finding có bằng chứng và đưa regression test vào CI/CD.

> **Giới hạn an toàn:** Những sai lệch về ranh giới request có thể ảnh hưởng **request của người dùng khác trên kết nối dùng chung**. Không gửi payload request smuggling, chuỗi request gây desynchronization hoặc probe trên production/CDN dùng chung khi chưa có kế hoạch kiểm thử chuyên biệt và ủy quyền rõ ràng. Bài thực hành dùng mô hình trong bộ nhớ và endpoint chẩn đoán giả trong staging riêng. Trọng tâm là **phát hiện khác biệt cấu hình và giảm thiểu rủi ro**, không phải khai thác phiên của bên thứ ba.

## 1. Đường đi thực tế của một HTTP request

Kiến trúc phổ biến không phải client nói chuyện trực tiếp với ứng dụng:

```mermaid
flowchart LR
    A["Browser / API client"] --> B["CDN / WAF"]
    B --> C["Reverse proxy / API gateway"]
    C --> D["Load balancer / service mesh"]
    D --> E["Spring / application server"]
    E --> F["Controller / business service"]
    F --> G["Database / downstream"]
```

Mỗi thành phần có thể:

- Parse HTTP message, giới hạn header/body, xử lý connection reuse.
- Kết thúc TLS và chuyển sang một giao thức khác ở chặng kế tiếp.
- Chuẩn hóa đường dẫn, giải mã ký tự URL, viết lại route hoặc xóa prefix.
- Chọn upstream theo `Host` hoặc `:authority`.
- Áp dụng authentication, IP allowlist, WAF policy và rate limit.
- Thêm/ghi đè header `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`.
- Cache response hoặc thay đổi `Content-Encoding`, `Transfer-Encoding`, `Content-Length`.
- Log request line, header, body và ID tương quan.

Nếu proxy xác thực đường `/public/**` nhưng backend thực tế chạy handler `/admin/reports`, kiểm tra quyền ở proxy **không còn gắn đúng đối tượng**. Nếu proxy và origin không nhất quán ranh giới message, hai bên có thể gán **cùng byte stream** thành những request khác nhau.

### Ví dụ chuỗi chặng

```text
Client -- HTTPS + HTTP/2 --> Gateway
Gateway -- HTTP/1.1 keep-alive --> Reverse proxy
Reverse proxy -- HTTP/1.1 --> Spring Boot/Tomcat
```

Ngay cả khi client sử dụng HTTP/2, chặng sau vẫn có thể sử dụng HTTP/1.1. Do đó, tuyên bố “frontend đã lên HTTP/2” **không tự bảo đảm không có rủi ro message desynchronization** ở điểm chuyển giao thức.

### Bản đồ tin cậy cần lập

| Lớp | Hiểu những trường nào? | Quyết định quan trọng | Bằng chứng cần có |
|---|---|---|---|
| CDN/WAF | Scheme, authority, path, headers, cookies, cache key | Chặn request, cache, áp quy tắc | Config đã triển khai, cache headers/log |
| API gateway | Routing, auth, header rewriting | Endpoint/role nào được phép | Route policy, forwarded headers |
| Reverse proxy | HTTP parser, request target, upstream | Chuẩn hóa URL, framing, protocol downgrade | Proxy config và observability |
| Service mesh/load balancer | Method/path/authority, target service | Định tuyến và timeouts | Route rules, listener protocol |
| Spring container/framework | Servlet request, context path, decoded URI | Mapping controller, forwarded headers | Framework/container settings |
| Business service | Principal, tenant, object, action | Object authorization, workflow | Unit/integration tests |
| Cache layer | Cache key, Vary, response privacy | Response nào dùng lại | Config và test cross-user |

**Không giao toàn bộ bảo mật cho một lớp.** Gateway có thể xác thực sơ bộ, nhưng backend vẫn cần kiểm tra quyền trên resource và tenant thật. WAF không thay thế input validation hoặc parameter binding. Origin cũng không nên tin mọi forwarded header được client tự gửi.

## 2. Khác biệt HTTP parsing là một lỗi “hai cách hiểu”

Một tình huống rủi ro có thể diễn đạt:

```text
Bytes của request r
        │
        ├── P_proxy(r)  = method / path / headers / body / boundary #1
        │
        └── P_origin(r) = method / path / headers / body / boundary #2

Nếu P_proxy(r) khác P_origin(r) ở trường quyết định:
  - proxy cho phép nhưng origin xử lý hành động bị hạn chế;
  - cache gán nhầm response cho một request/identity khác;
  - origin tiếp nhận bytes ở vị trí được proxy xem là request tiếp theo;
  - log/audit ghi đối tượng khác với controller đã thực thi.
```

Để đánh giá một khác biệt là **vấn đề bảo mật**, cần chứng minh ít nhất một **security invariant** có thể bị phá:

- Mỗi request được cả hai bên diễn giải với **ranh giới** nhất quán.
- Principal, tenant, method và resource dùng cho **authorization** khớp với handler được thực thi.
- Cache không trả response riêng tư cho danh tính khác.
- Header về nguồn kết nối chỉ được tin sau khi qua **proxy đáng tin**.
- Redirect và URL tuyệt đối không thể bị người gọi điều khiển trái phép qua authority/header giả.
- Log và audit phản ánh handler/action đã thực thi chứ không chỉ request target thô.

**Một phản hồi lỗi không đủ chứng minh rủi ro.** Proxy từ chối một URL không chuẩn có thể chính là cách phòng ngừa đúng. Cần có expected behavior theo contract và hai điểm quan sát phù hợp.

## 3. Phân biệt HTTP/1.1 framing với HTTP/2 framing

### 3.1. Vì sao message length quan trọng?

HTTP/1.1 truyền request trên luồng byte. Phía nhận phải xác định **đâu là điểm kết thúc request** để biết byte tiếp theo thuộc request nào. Hai cơ chế quan trọng:

- `Content-Length`: khai báo độ dài body trong những trường hợp áp dụng.
- `Transfer-Encoding`: xác định transfer coding; `chunked` có định dạng xác định điểm kết thúc body theo chunk framing.

Một request không mơ hồ phải có cách xác định body length phù hợp với HTTP version và yêu cầu của protocol. Các thành phần **không được hiểu khác nhau** khi xuất hiện header không hợp lệ, trùng lặp, xung đột hoặc bị chuẩn hóa sai.

### 3.2. Khi `Content-Length` và `Transfer-Encoding` không nhất quán

Rủi ro thường được mô tả bằng các tên:

- **CL.TE:** một bên xác định boundary theo Content-Length, bên kia theo Transfer-Encoding.
- **TE.CL:** các vai trò đảo lại.
- **TE.TE:** sự khác biệt trong việc công nhận/diễn giải transfer coding hoặc các dạng header bất thường.

Đây là **tên mô hình bất đồng parser**, không phải hướng dẫn thực hiện probe. Nếu có một request mơ hồ, các thành phần có thể phân chia stream thành các request khác nhau. Khi kết nối được dùng chung, đây là cơ sở của **HTTP request smuggling/desynchronization**.

Đối với HTTP/1.1, theo các quy tắc hiện đại, một request chứa đồng thời Transfer-Encoding và Content-Length là **dấu hiệu mơ hồ cần được xử lý nghiêm ngặt**; trung gian không được để hai thành phần tự đưa ra hai cách hiểu khác nhau. Cách triển khai an toàn thường là **từ chối request mơ hồ, đóng kết nối khi cần, và tránh chuyển tiếp một bản thông điệp khác nghĩa**. Chi tiết xử lý hợp lệ cần được đối chiếu chuẩn HTTP và behavior của proxy/container thực tế.

> **Không tự dựng các request có hai cơ chế framing mâu thuẫn để chạy lên dịch vụ dùng chung.** Chỉ riêng việc làm lệch request boundary đã có thể ảnh hưởng những request sau trên cùng upstream connection. Đánh giá chuyên sâu cần staging cô lập, không có traffic người dùng thật và phối hợp với vận hành.

### 3.3. Header trùng lặp và giá trị không hợp lệ

Một số hệ thống xử lý header lặp bằng cách giữ giá trị đầu, giữ giá trị cuối, kết hợp giá trị, hoặc từ chối. **Không được giả định mọi header được phép gộp bằng dấu phẩy**. Một số trường có quy tắc đặc thù; việc gộp bừa ở proxy có thể tạo ý nghĩa khác ở backend.

Các trường hợp cần kiểm soát:

- Nhiều `Content-Length` không thống nhất hoặc cú pháp độ dài không hợp lệ.
- `Transfer-Encoding` có giá trị/tokens không được chấp nhận.
- Tên header/whitespace không chuẩn, line folding cũ và ký tự điều khiển.
- Hai giá trị `Host` hoặc authority mâu thuẫn, theo quy tắc protocol.
- Giới hạn header size/count khác nhau khiến hai bên cắt hoặc loại trường không giống nhau.

**Mục tiêu giảm thiểu:** thực thi HTTP parsing nghiêm ngặt và nhất quán, **reject ambiguities at the edge** và cập nhật các thành phần có liên quan; không dựa vào phép “normalize tùy tiện” chỉ ở một đầu.

### 3.4. HTTP/2 → HTTP/1.1 downgrade

HTTP/2 có framing dựa trên frame và stream, dùng pseudo-headers như `:method`, `:scheme`, `:authority` và `:path`. Khi proxy chuyển sang HTTP/1.1, nó phải tạo request line, headers và body có framing đúng.

Những điểm cần xem:

- `:authority` được chuyển thành `Host` như thế nào, có được so với các header/authority khác?
- `:path` có được giữ semantics như khi gateway đã kiểm tra không?
- HTTP/2 không dùng cách định ranh giới body giống HTTP/1.1; bước chuyển đổi phải phát sinh body length/transfer coding an toàn.
- Các header bị cấm hoặc không tương thích với HTTP/2 có được từ chối đúng?
- Quy tắc route và auth có phụ thuộc method/path sau downgrade khác với trước downgrade?

HTTP/2 không cho phép một số header mang tính connection-specific như HTTP/1.1; `TE` trong HTTP/2 bị giới hạn trong trường hợp được protocol cho phép (ví dụ giá trị `trailers` theo quy định), không nên xử lý như thông điệp HTTP/1.1 chuyển nguyên xi. Cần xem cặp **protocol thực ở từng hop**, không chỉ icon HTTP/2 trong DevTools.

## 4. Request smuggling/desynchronization: nhận diện rủi ro mà không gây mất đồng bộ

Một lỗi desync nghiêm trọng thường cần **nhiều điều kiện cùng tồn tại**, không phải chỉ có header lạ:

1. Có ít nhất hai thành phần parse/chuyển tiếp request theo **cách khác nhau**.
2. Sự khác biệt ảnh hưởng **message boundary hoặc ý nghĩa request**.
3. Kết nối upstream có thể được tái sử dụng hoặc request khác có thể bị ảnh hưởng.
4. Request do attacker kiểm soát có thể đi tới đường parser có lỗi.
5. Hệ quả của bất đồng có thể vượt ranh giới quyền, dữ liệu, cache hoặc phiên.

### Hậu quả có thể có

| Kiểu sai lệch | Rủi ro có thể phát sinh | Điều kiện cần điều tra |
|---|---|---|
| Request boundary | Request sau bị hiểu vào phần còn lại của request trước | Reuse/pipelining, parser mismatch |
| Routing/method | Proxy cho phép route A nhưng origin chạy route B | Rewrite/normalize và auth không cùng nghĩa |
| Response association | Một client nhận response gắn nhầm request | Proxy/upstream reuse, queue mapping |
| Cache key | Cache lưu response dưới một khóa không đại diện handler/identity | Normalization, host, Vary, auth scope |
| Audit | Logs báo endpoint khác handler thực | Edge/origin log không tương quan |
| WAF bypass | WAF kiểm tra chuỗi khác với dữ liệu backend xử lý | Decode/parse/rewrite mismatch |

**Không suy diễn:** “Server trả 400 với header lạ → có request smuggling”. Đôi khi 400 là **kết quả phòng thủ mong đợi**. Cũng không suy diễn “WAF có rule về request smuggling → an toàn”: parser/connector chưa được vá hoặc route auth sai vẫn có thể tạo rủi ro.

### Thẩm định an toàn theo ba mức

**Mức 1 — Static/config review:** đọc cấu hình/version đã được owner cung cấp, map giao thức từng hop, logic rewrite, forwarding, cache và auth. Đây là phương án ưu tiên, không cần tạo stream mơ hồ.

**Mức 2 — Non-destructive staging tests:** kiểm tra request chuẩn, đường dẫn/authority/header có ý nghĩa, response/status và route backend; dùng endpoint chẩn đoán không chứa dữ liệu thật.

**Mức 3 — Specialized parser assessment:** chỉ khi có ủy quyền riêng, staging cô lập, upstream không dùng chung với user thật, giám sát connection reset và quy trình rollback. Không đưa bài lab này vào CI thường kỳ hoặc active scan toàn bộ production.

## 5. Khác biệt đường dẫn: decode, normalize và route rewrite

Hai bên có thể hiểu cùng URL khác nhau nếu một bên **kiểm tra quyền trước khi chuẩn hóa**, bên kia **chuẩn hóa rồi mới định tuyến**.

Những yếu tố liên quan:

- Percent encoding: `%2F` (slash), `%2E` (dot), encoded Unicode và các byte bất thường.
- Dot segments: `.` hoặc `..` theo chính sách URI/path.
- Dấu gạch chéo đôi, dấu gạch chéo cuối, chữ hoa/thường.
- Dấu chấm phẩy/matrix parameters hoặc các path parameter do framework hỗ trợ.
- Decode một lần, decode nhiều lần, hoặc decode ở **nhiều tầng khác nhau**.
- Prefix rewrite: proxy bỏ `/api/v1` nhưng Spring mapping dùng context path khác.
- Đường dẫn được gửi trong request target khác đường dẫn framework expose dưới `getRequestURI()`/`getServletPath()`.

### Một mô hình nguy cơ

```text
Gateway policy (giả định):
    Nếu request target bắt đầu bằng /api/public/ → không yêu cầu role admin

Origin policy (giả định):
    Normalize và giải mã path trước route selection

Nếu hai lớp không dùng cùng route semantics:
    Một request được gateway phân loại PUBLIC
    nhưng origin có thể xử lý như một handler PRIVATE
```

Đây là mô hình **không khẳng định** gateway hoặc framework nào mặc định thực hiện như vậy. Cần xác nhận chính xác path representation trong môi trường thật.

### Thí nghiệm trong bộ nhớ, không gửi network request

Mã Python sau cố ý mô phỏng **một proxy kiểm tra prefix trên raw path** và **một origin chuẩn hóa path sau giải mã**. Mục tiêu là thấy vì sao hai phép kiểm tra không tương đương; nó **không mô tả chính xác toàn bộ URL parser của bất kỳ sản phẩm cụ thể nào**.

```python
from urllib.parse import unquote
from posixpath import normpath

def proxy_allows_without_normalization(raw_path: str) -> bool:
    # Giả định sai trong mô hình: trust raw prefix.
    return raw_path.startswith("/api/public/")

def origin_route_after_normalization(raw_path: str) -> str:
    # Mô phỏng một cách diễn giải khác ở origin.
    return normpath(unquote(raw_path))

normal = "/api/public/catalog"
ambiguous = "/api/public/%2e%2e/private/report"

assert proxy_allows_without_normalization(normal)
assert origin_route_after_normalization(normal) == "/api/public/catalog"

assert proxy_allows_without_normalization(ambiguous)
assert origin_route_after_normalization(ambiguous) == "/api/private/report"

print("In-memory divergence demonstrated, no HTTP requests sent")
```

**Đọc kết quả:** Một hàm thấy prefix “public”; hàm còn lại ra route “private”. Nếu thực tế có auth policy tương tự, đó là rủi ro **path confusion**. Tuy nhiên, nhiều proxy/framework sẽ reject, chuẩn hóa sớm hoặc xử lý khác; **không được lấy ví dụ này để tuyên bố một sản phẩm dễ bị bypass**.

**Hướng khắc phục:** dùng một canonical route representation được thống nhất trước quyết định quyền, loại bỏ request path mơ hồ hoặc không hợp lệ, cấu hình rewrite rõ ràng, kiểm tra auth ở backend theo resource/action và kiểm thử các biến thể canonicalization với fixture.

### Không “decode tối đa” theo bản năng

Giải mã lại nhiều lần có thể biến dữ liệu bình thường thành ký tự điều khiển mới. Thay vì “decode đến khi không còn `%`”, phải có **hợp đồng về số lần và vị trí decode**, giới hạn dạng input chấp nhận, áp dụng nhất quán tại trust boundary, và fail closed khi không chắc ngữ nghĩa.

**Unicode normalization** và Unicode/UTF-8 không hợp lệ cũng có thể gây khác biệt parser. Không dùng biến thể Unicode ngẫu nhiên để quét toàn app; chọn test đại diện theo framework/route thực, dùng ngân sách và error handling rõ.

## 6. Query parameters: thứ tự, trùng lặp và nguồn dữ liệu đáng tin

Proxy có thể route/cache/WAF theo query; ứng dụng lại đọc query bằng một API với quy tắc riêng.

Ví dụ cùng một tên parameter xuất hiện nhiều lần:

```http
GET /api/orders?tenant=T1&tenant=T2 HTTP/1.1
Host: staging.example.test
```

Không có lý do để tin rằng proxy, framework và business code sẽ **tự chọn cùng một giá trị**. Một hệ thống có thể lấy first value, last value, mảng giá trị hoặc từ chối. Nếu gateway giới hạn `tenant=T1` nhưng origin sử dụng `T2`, có nguy cơ **HTTP parameter pollution** hoặc bypass khi policy dựa vào query do client gửi.

**Policy đúng:** tenant dùng cho authorization phải lấy từ **principal và resource đã xác thực**, không lấy từ query parameter như sự thật. Query có thể là yêu cầu lọc dữ liệu, nhưng backend phải ràng buộc với phạm vi được phép.

### Những sai lệch thường gặp

| Dạng input | Proxy có thể phân loại | Backend có thể thấy | Cách kiểm soát |
|---|---|---|---|
| Duplicate key | Một giá trị hoặc toàn chuỗi | First/last/multi-valued | Định nghĩa contract; reject trùng nếu không hỗ trợ |
| Query order | Canonicalize thứ tự | Handler dựa trên sequence | Tránh auth/cache phụ thuộc thứ tự ngoài contract |
| Encoded delimiter | Query string theo raw bytes | Decoded parameter | Một quy tắc decode rõ, reject mơ hồ |
| Blank vs absent | `?q=` và không có `q` khác key | Service cùng default value | Căn chỉnh validation và cache key |
| Plus/space | `+` có thể nghĩa space trong form encoding | URL parser khác diễn giải | Chọn parser và hợp đồng đúng content type |
| Query in cache key | CDN bỏ một số query | Origin dùng chúng để đổi data | Đảm bảo cache key phản ánh variant hoặc không cache |
| Array encoding | `ids[]=1`, `ids=1&ids=2` | Framework binder có quy tắc riêng | Validate schema và scope từng ID |

Chú ý phân biệt **query parameter pollution** với SQL injection. SQLi là việc dữ liệu được diễn giải thành SQL syntax; parameter pollution là **sai lệch cách chọn/ghép parameter** ở nhiều tầng hoặc nhiều helper. Một request có thể đồng thời gặp cả hai vấn đề nhưng cần triage riêng.

### Kiểm thử có đối chứng

Trong staging được phép, lập các test:

1. Một parameter đúng contract và được backend ghi nhận qua metadata an toàn.
2. Parameter bị trùng, expected **reject** hoặc xử lý thống nhất theo hợp đồng.
3. Query có thay đổi thứ tự, expected cùng semantics nếu API coi thứ tự không quan trọng.
4. Query rỗng hoặc thiếu, expected theo schema.
5. Caller khác tenant cố yêu cầu filter tenant khác: backend phải DENY hoặc chỉ trả dữ liệu trong scope, bất kể proxy xử lý parameter ra sao.

Không chỉ so `200` và `400`; kiểm tra **resource IDs, owner/tenant, cache behavior và handler thực** trong môi trường giả.

## 7. `Host`, `:authority` và forwarded headers

### Authority là gì?

HTTP authority xác định host/port mục tiêu trong nhiều dạng request. Ở HTTP/1.1, `Host` là trường quan trọng; ở HTTP/2, `:authority` cung cấp thông tin tương ứng trong request. Reverse proxy và backend có thể sử dụng thông tin này để:

- Chọn virtual host hoặc upstream.
- Tạo absolute URL trong redirect, link email và callback.
- Xác định public origin/scheme.
- Áp dụng allowlist host hoặc domain-based tenant selection.
- Xác định cache key hoặc cookie domain.

Nếu thành phần A xác thực host này nhưng thành phần B dùng host khác do header do client tự gửi, có thể xuất hiện **Host header injection**, sai redirect, cache poisoning hoặc chuyển hướng nhầm tenant.

### Forwarded headers chỉ đáng tin khi đến từ proxy đáng tin

Một ứng dụng đặt sau reverse proxy thường nhận các header:

| Header | Ý nghĩa thường dùng | Rủi ro nếu client tự đặt được |
|---|---|---|
| `Forwarded` | Host, proto, for theo cú pháp chuẩn hóa | Sai scheme, host, IP hoặc URL public |
| `X-Forwarded-For` | Chuỗi IP qua proxy | Spoof nguồn IP, qua mặt rate limit/IP ACL nếu tin sai |
| `X-Forwarded-Proto` | Scheme public (https/http) | Redirect sai scheme, cookie policy và URL generation |
| `X-Forwarded-Host` | Host public do proxy ghi nhận | Open redirect, password reset link poisoning, cache confusion |
| `X-Forwarded-Prefix` | Prefix public trước khi rewrite | Lệch mapping URL, link, auth scope |
| `X-Real-IP` | IP được proxy cung cấp | Bypass allowlist/rate limit nếu không làm sạch |

Các tên `X-*` không phải cùng một chuẩn duy nhất và hành vi phụ thuộc deployment. Header `Forwarded` theo chuẩn cũng **không tự được xác thực** chỉ vì tên chuẩn: cần xác định hop đáng tin và chính sách overwrite/strip.

### Chính sách trust boundary

- **Edge nhận request ngoài** nên strip hoặc ghi đè các forwarded headers nhạy cảm theo cấu hình đã được duyệt, thay vì chuyển nguyên những giá trị do client tự gửi.
- **Origin chỉ tin các headers này từ hop/proxy cụ thể** được giới hạn bằng network, mTLS hoặc cơ chế xác thực giữa dịch vụ, không từ mọi kết nối tới app port.
- **Direct origin access** phải bị hạn chế; nếu client bypass gateway và kết nối thẳng tới backend, toàn bộ giả định “header đến từ proxy” có thể sai.
- Host public phải được **allowlist/ràng buộc bằng cấu hình**, nhất là khi dùng tạo reset-password link hoặc redirect.
- Phải xác định **số hop tin cậy** và quy tắc chọn IP từ `X-Forwarded-For`. Không tùy tiện lấy phần tử đầu/cuối mà chưa biết chain thực.
- Với multi-tenant host-based routing, backend vẫn phải kiểm chứng tenant/role theo identity được xác thực, không chỉ hostname.

## 8. Spring Boot và reverse proxy: cấu hình trust đúng chỗ

Spring Boot có các cơ chế xử lý forwarded headers; cách chúng tương tác với servlet container, Spring Framework và proxy phụ thuộc **phiên bản và chiến lược cấu hình**. Khi ứng dụng sau gateway xây absolute URLs hoặc đọc scheme/host, cần ghi rõ **ai tạo header, ai tin header, và đường kết nối có thể đi vòng gateway hay không**.

### Ví dụ cấu hình mang tính định hướng

Nếu ứng dụng **không cần dùng forwarded headers**, một lựa chọn chính sách là không bật cơ chế diễn giải chúng:

```yaml
# application.yml — ví dụ cho ứng dụng không cần forwarded headers
server:
  forward-headers-strategy: none
```

Điều này có thể khiến origin nhìn thấy scheme/host nội bộ và làm sai redirect/callback nếu triển khai thực sự dựa vào reverse proxy. **Không sao chép nguyên cấu hình vào production khi chưa đánh giá nhu cầu.** Nếu cần forwarded headers, ưu tiên cấu hình tại **proxy đáng tin** để strip/overwrite, và cấu hình Spring/container theo topology đã được kiểm soát.

Ví dụ pseudoconfig NGINX chỉ để thảo luận **ý tưởng lọc/ghi đè headers**:

```nginx
# MINH HỌA — thiếu cấu hình TLS, upstream, routing và hardening đầy đủ.
server {
    listen 443 ssl;
    server_name api.staging.example.test;

    location / {
        proxy_set_header Host api.staging.example.test;
        proxy_set_header X-Forwarded-Host api.staging.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
        proxy_pass http://test_backend;
    }
}
```

**Điều kiện và giới hạn:**

- Cần default virtual host riêng xử lý **Host không được phép** và chính sách TLS/SNI tương ứng; `server_name` một mình chưa chứng minh mọi Host lạ bị chặn.
- `$remote_addr` là peer IP tại NGINX; nếu NGINX đứng sau CDN, cấu hình real client IP phải xét **trusted upstream** và khả năng giả mạo. Ví dụ cố ý **không** suy diễn một IP user từ chuỗi `X-Forwarded-For` chưa được tin cậy.
- Config ở đây không xử lý hết các header tương tự, việc rewrite path hoặc bảo vệ direct-origin access; phải review toàn topology.
- `proxy_set_header Forwarded "";` là một cách không chuyển tiếp header đó trong ngữ cảnh NGINX được cấu hình như ví dụ; các proxy khác có cú pháp khác.
- Không nên dùng `$http_host` hoặc host từ request chưa được kiểm soát làm target absolute URL/callback quan trọng.
- Phải kiểm thử path/prefix handling thực tế khi có `proxy_pass` với/không với URI suffix; thay đổi nhỏ trong routing có thể đổi đường origin thấy.

### Chặn giả mạo ở tầng app cũng cần thiết

Nếu trong Spring code có:

```java
// Cần review nếu dùng để ra quyết định quyền hoặc tạo URL tuyệt đối.
String claimedHost = request.getHeader("X-Forwarded-Host");
String claimedProto = request.getHeader("X-Forwarded-Proto");
String claimedIp = request.getHeader("X-Forwarded-For");
```

**Không** mặc nhiên tin các giá trị đó để cho phép admin, bỏ rate limit hoặc tạo password reset link. Thực thi trust boundary ở gateway/container và dùng abstraction đã cấu hình của framework. Nếu code cần client IP cho log, phân biệt **peer IP đáng tin** với IP được header khai báo; dữ liệu log vẫn chịu chính sách riêng tư.

### Cách đánh giá khi có redirect

Các trường hợp cần test trên staging:

- Request đúng public host/scheme tạo `Location` đúng origin cho phép.
- Client gửi giá trị `X-Forwarded-Host` tùy ý nhưng **không thể làm thay đổi** redirect target vượt host allowlist.
- Đăng nhập qua HTTPS không bị redirect về HTTP ngoài hợp đồng.
- Password reset link dùng base URL đáng tin được cấu hình, không dựa trực tiếp vào `Host` tùy ý.
- Direct origin port không công khai hoặc có chính sách phòng thủ phù hợp.
- Backend vẫn xác thực resource/tenant chứ không dựa vào thông tin chỉ proxy nhìn thấy.

## 9. Method, header và content-type normalization

Không chỉ URL và Host mới có thể được diễn giải khác nhau.

### HTTP method và override

Một gateway có thể áp dụng policy theo `GET/POST/PUT/DELETE`, nhưng framework hoặc middleware có thể hỗ trợ **method override** qua header hoặc field như `X-HTTP-Method-Override`. Nếu gateway kiểm tra `POST` còn origin xử lý như `DELETE`, policy method-based có thể sai.

Không mặc định mọi framework bật method override. Kiểm tra **tính năng có được cài/bật**, danh sách method hợp lệ, route cho phép và auth **sau khi method đã được xác định cuối cùng**.

Một test có kiểm soát có thể xác minh **header override không được hỗ trợ thì bị bỏ qua/từ chối**, hoặc nếu được hỗ trợ thì policy của effective method vẫn được áp dụng. Không gửi hành động xóa thực nếu không có fixture reset.

### Content-Type và body parser

| Request property | Nguy cơ không nhất quán | Cách giảm thiểu |
|---|---|---|
| `Content-Type` | Gateway validate JSON nhưng origin parse form/XML | Định nghĩa rõ media types, reject không hỗ trợ |
| Charset/encoding | Các bên giải mã bytes khác nhau | Dùng charset phù hợp và một quy tắc decode |
| Multipart boundaries | Proxy kiểm tra một phần, origin parse file/field khác | Giới hạn size, parser đồng bộ, file scanner theo contract |
| JSON duplicate keys | WAF giữ first key, app giữ last key | Reject duplicate trong field nhạy cảm khi phù hợp |
| Nested objects/arrays | Validation quá nông, binder map sâu | JSON schema + field allowlist + authz |
| Compressed request body | Proxy chưa inspect bản giải nén, origin xử lý được | Chính sách decompression/inspection và giới hạn tài nguyên |
| Trailers/chunked body | Metadata ở cuối body được hiểu khác | Parser nghiêm ngặt, giới hạn và loại trường không tin cậy |
| Empty vs absent body | Middleware/app chọn default khác nhau | Contract rõ cho từng endpoint |

**Ví dụ duplicate JSON keys:** Nếu gateway và backend chọn khác nhau giữa hai giá trị của `"role"` hoặc `"tenantId"`, có thể tạo rủi ro. Nhưng **sửa gốc** vẫn là không coi field client gửi là nguồn quyền. Việc reject duplicate keys là thêm một lớp phòng thủ cho dữ liệu nhập.

### Hop-by-hop headers

Một số header HTTP/1.1 gắn với **một kết nối** chứ không phải semantic của request xuyên mọi hop, ví dụ những header được chỉ rõ qua `Connection`. Reverse proxy cần xử lý đúng, không chuyển tiếp các header connection-specific theo cách làm origin hiểu sai. Với HTTP/2, quy tắc khác HTTP/1.1. Hệ thống cần tránh cho phép client điều khiển việc loại bỏ/giữ lại các header bảo mật qua khác biệt proxy.

**Nguyên tắc kiểm chứng:** xác định method/path/header **cuối cùng tới handler**, không chỉ request raw do client gửi tới edge.

## 10. Cache và authorization: hai view của cùng request

Một cache ở CDN/reverse proxy cần biết response nào **được phép tái sử dụng**. Nếu cache key chỉ gồm `path` mà origin dùng thêm query, Host, locale, role hoặc cookie để quyết định nội dung, có nguy cơ:

- **Cache poisoning:** một response không phù hợp bị cache và phục vụ cho request khác.
- **Cache deception hoặc rò dữ liệu:** response riêng tư được lưu dưới key mà người dùng khác có thể truy cập.
- **Authorization bypass qua cache:** một lớp kiểm soát quyền tại origin không được chạy lại khi CDN trả cache hit.
- **Content-type confusion:** proxy cache theo suffix/path còn origin trả nội dung động riêng tư.

### Ví dụ logic cache key sai

```text
Origin response:
    GET /api/profile
    phụ thuộc user session → dữ liệu riêng theo người dùng

Cache config sai:
    key = method + path
    bỏ cookie/authorization nhưng vẫn cache response

Hệ quả có thể:
    Response của A được lưu, B nhận lại response của A
```

**Không nên giải quyết bằng cách đưa mọi credential vào cache key** vì điều đó tạo rủi ro lưu bí mật, kích thước cache và key leakage. Với response riêng tư, dùng **cache policy phù hợp**, thường là không lưu ở shared cache (ví dụ `Cache-Control: private, no-store` khi cần) và xác nhận CDN tuân thủ chính sách.

### Cần rà soát những khác biệt nào?

- CDN cache path trước hay sau normalize?
- Query parameter nào được đưa vào cache key hoặc bị bỏ?
- Có cache riêng theo `Accept-Language`, `Accept-Encoding`, `Origin` hoặc representation variant cần thiết không?
- Response có `Vary` đúng khi cần, và CDN thực sự tôn trọng không?
- Cookie/Authorization làm thay đổi cache eligibility hay không?
- API trả status 3xx/4xx khác nhau theo Host/role có bị cache quá rộng không?
- Các endpoint profile, export, download hoặc file ký có bị cache tại shared layer không?
- Proxy phục vụ cache hit có **bỏ qua** backend authorization theo thiết kế, và response đó có đủ an toàn để cache không?

**Không mặc định:** `Vary: Cookie` là giải pháp tốt nhất cho mọi ứng dụng, hoặc mọi `Cache-Control` đều được triển khai đúng ở CDN đang dùng. Phải kiểm chứng cấu hình và behavior bằng test cross-user trên dữ liệu giả.

## 11. Thiết kế phép kiểm chứng an toàn cho hai điểm quan sát

Để phân biệt proxy và origin, chỉ xem status bên ngoài là thiếu. Nên có **một điểm quan sát ở edge** và **một điểm quan sát ở application** với cùng correlation ID. Mọi phép thử phải chạy trong **staging cô lập**, không trả thông tin nhạy cảm.

### Endpoint chẩn đoán được cấp quyền

Có thể xây endpoint **test-only**, chỉ truy cập được trong mạng staging và bằng test identity:

```json
{
  "requestId": "test-req-001",
  "effectiveMethod": "GET",
  "routeTemplate": "/_diag/http-context",
  "effectiveScheme": "https",
  "effectivePublicHost": "api.staging.example.test",
  "actorClass": "test-user",
  "responseClass": "diagnostic"
}
```

**Không trả** raw headers, session cookie, JWT, `Authorization`, request body, token, địa chỉ IP nhạy cảm hoặc dữ liệu user thật. Route chẩn đoán không được deploy ở production hoặc phải bị khóa theo chính sách deployment; **không dùng endpoint diag làm cơ chế thay thế logger audit**.

### Mẫu đối chiếu edge và origin

| Trường | Edge ghi nhận | Origin ghi nhận | Expected |
|---|---|---|---|
| Correlation ID | ID do edge tạo, được bảo vệ | Cùng ID hoặc ID có ánh xạ | Ghép đúng cùng request |
| Method | Effective method sau policy | Method handler thực | Nhất quán |
| Path | Canonical route theo gateway | Route template/controller | Cùng hành vi được phép |
| Authority/host | Public host đã validate | Public host từ trusted proxy config | Không bị client giả |
| Scheme | HTTPS ở edge | Public scheme hợp lệ sau trust boundary | Không đổi vì header do client gửi |
| Actor/tenant | Principal scope được xác thực | Principal/tenant mà backend dùng | Quyền nhất quán |
| Body framing | Một request hợp lệ | Một request hợp lệ | Không lệch/nhân request |
| Cache | Hit/miss + eligibility | Response private/public theo policy | Không cross-user |

### Test matrix không gây desynchronization

| Case | Input hợp lệ/điều kiện | Kỳ vọng |
|---|---|---|
| `HTTP-PROXY-01` | GET route chuẩn | Edge/origin đồng ý route và method |
| `HTTP-PROXY-02` | GET route có dấu slash cuối (nếu contract hỗ trợ) | Canonicalize/reject thống nhất |
| `HTTP-PROXY-03` | Request có query key lặp trên endpoint test vô hại | Reject hoặc xử lý theo contract, không sai tenant |
| `HTTP-PROXY-04` | Client gửi `X-Forwarded-Host` giả ở staging | Origin không tin để tạo redirect/host ngoài allowlist |
| `HTTP-PROXY-05` | Client gửi `X-Forwarded-Proto` không được tin | Backend không downgrade scheme hoặc cookie policy |
| `HTTP-PROXY-06` | Request có method override header trên route GET test | Bị bỏ qua/reject theo contract; không đổi action trái quyền |
| `HTTP-PROXY-07` | JSON duplicate non-sensitive key trên endpoint chẩn đoán | Parser policy rõ, không ghi sai actor/tenant |
| `HTTP-PROXY-08` | GET private fixture bằng user A rồi B | B không nhận dữ liệu của A từ shared cache |
| `HTTP-PROXY-09` | Trajectory HTTP/2 ở edge → H1 origin với request chuẩn | Không mất route/authority/actor |
| `HTTP-PROXY-10` | Encoded path variant chỉ trong route chẩn đoán | Reject/normalize thống nhất, không đi vào handler đặc quyền |

**Không thêm request framing mơ hồ CL/TE** vào suite smoke. Trạng thái cần đánh giá bằng cấu hình, chuẩn hóa parser và specialized isolated tests do nhóm chịu trách nhiệm tổ chức.

### Điều kiện dừng

Dừng test nếu có: response của user khác, correlation ID không thể ghép, lỗi parser liên tục, request trượt qua route không cấp quyền, `429/503` tăng, proxy reload bất thường, test vượt ngân sách, hoặc tín hiệu request có thể bị giữ lại trên pooled connection. Những dấu hiệu này cần phối hợp vận hành, **không tự tăng tần suất request để thử tiếp**.

## 12. Ví dụ Python: so sánh giá trị Host đáng tin qua API chẩn đoán

Đoạn mã sau là **kiểm thử giả định** cho endpoint `/_diag/http-context` trên staging **đã được chủ hệ thống cấp phép**. Nó không gửi payload framing bất thường và chỉ thay một header do client có thể khai báo để xác minh ingress đã ghi đè hoặc không tin giá trị giả.

```python
# tests/security/test_forwarded_header_boundary.py
import os
from urllib.parse import urlsplit

import requests

BASE = os.environ["DAST_STAGING_BASE_URL"].rstrip("/")
APPROVED_HOST = os.environ["DAST_APPROVED_HOST"]
EXPECTED_PUBLIC_HOST = os.environ["DAST_EXPECTED_PUBLIC_HOST"]
TOKEN = os.environ["DAST_DIAGNOSTIC_TEST_TOKEN"]

parts = urlsplit(BASE)
if parts.scheme != "https" or parts.hostname != APPROVED_HOST:
    raise RuntimeError("Chỉ cho phép staging host đã được duyệt")

def read_context(extra_headers=None):
    headers = {
        "Accept": "application/json",
        "Authorization": "Bearer " + TOKEN
    }
    if extra_headers:
        headers.update(extra_headers)

    response = requests.get(
        BASE + "/_diag/http-context",
        headers=headers,
        timeout=5,
        allow_redirects=False
    )
    # Không log headers, token hoặc toàn bộ response.
    assert response.status_code == 200
    return response.json()

def test_client_forwarded_host_is_not_trusted():
    baseline = read_context()
    attempted_override = read_context({
        "X-Forwarded-Host": "untrusted.invalid"
    })

    assert baseline["effectivePublicHost"] == EXPECTED_PUBLIC_HOST
    assert attempted_override["effectivePublicHost"] == EXPECTED_PUBLIC_HOST
    assert attempted_override["routeTemplate"] == "/_diag/http-context"

def test_client_forwarded_proto_is_not_trusted():
    observed = read_context({"X-Forwarded-Proto": "http"})
    assert observed["effectiveScheme"] == "https"
```

**Giới hạn quan trọng của test:**

- Script giả định ingress chấp nhận request rồi **loại bỏ hoặc ghi đè** header không đáng tin. Nếu chính sách là **reject header giả bằng 400**, đó cũng có thể là expected tốt; điều chỉnh test theo contract thay vì báo false vulnerability.
- Trường `effectivePublicHost` và `effectiveScheme` là **do endpoint test chủ động cung cấp**, không phải field Spring mặc định. Phải xác định các trường này thực sự lấy từ giá trị framework/controller dùng để tạo URL.
- Dùng staging token test-only. Không dump token/response raw vào CI report, HAR hoặc ticket.
- Chỉ kiểm chứng một phần trust boundary. Nó **không chứng minh** HTTP framing an toàn hoặc cache không rò.
- Một số origin có yêu cầu prefix, public scheme/host khác topology minh họa; expected phải lấy từ cấu hình đã được owner xác nhận.
- `requests` thực thi nhiều kết nối theo cách thư viện quyết định; không dùng test này như công cụ phân tích desynchronization.
- Quyền truy cập endpoint chẩn đoán phải được hạn chế; tuyệt đối không công bố public endpoint trả thông tin tin cậy nội bộ ngoài nhu cầu test.

### Kiểm tra redirect cùng nguồn

Nếu ứng dụng tạo reset-password link, login callback hoặc absolute redirect, xây test riêng xác nhận `Location` hoặc URL do backend sinh **chỉ dùng public origin được allowlist**. Không dùng token reset thật; dùng account/fixture giả, và bảo vệ cả response/report.

## 13. Kiểm soát HTTP parser theo nguyên tắc “fail closed”

Có ba lựa chọn chính khi một request không rõ nghĩa:

1. **Normalize theo một hợp đồng duy nhất**, nhưng chỉ khi cả bên gửi lẫn nhận đều áp dụng cùng interpretation.
2. **Reject** nếu input không phù hợp protocol/contract (đặc biệt ở các trường framing và authority nhạy cảm).
3. **Không chuyển tiếp** một request đã được parse một phần hoặc mâu thuẫn sang upstream có thể hiểu khác.

Đối với các rủi ro parser, **reject ambiguities** thường an toàn hơn cố “sửa lại” request mà không biết origin sẽ parse thế nào.

### Danh sách hardening theo lớp

| Lớp | Kiểm soát |
|---|---|
| Edge proxy | HTTP parser chặt, giới hạn header/body, reject framing mơ hồ, không tin header do client giả |
| Protocol translation | Kiểm tra H2/H3 ↔ H1 downgrade, authority và body length, không chuyển header cấm |
| Routing | Canonicalize/reject path theo contract trước khi phân quyền; tránh auth với raw path khác handler |
| Host handling | Allowlist public host, reject unknown virtual host, không dựng URL từ header chưa tin |
| Origin/container | Chỉ nhận từ proxy đáng tin, trust forwarded headers có chủ đích, không expose direct origin |
| Application | Authz trên method/resource/tenant thực, DTO validation, output encoding, parameter binding |
| Cache | Shared cache policy theo dữ liệu; không cache response private trái phép; key nhất quán |
| Observability | Correlation ID tin cậy, log method/route template, không dump token/headers/raw body |
| Upgrade/patch | Duy trì proxy/server/framework, theo dõi security advisories và regression tests |

Không có một cấu hình magic áp dụng cho mọi NGINX/Envoy/Apache/Tomcat/Spring version. **Sản phẩm, topology, tính năng được bật và phiên bản** quyết định cách triển khai. Khi thay proxy/container, phải chạy lại test contract về routing, headers và cache.

### Vì sao chỉ nâng cấp proxy là chưa đủ?

Nâng cấp có thể vá lỗi parser đã biết, nhưng không tự sửa:

- Gateway dùng raw path để cấp quyền còn backend route theo normalized path.
- Spring tin `X-Forwarded-Host` do client tự gửi.
- Cache không phân biệt response riêng tư.
- API tin trường `tenantId` từ query.
- Spring handler bỏ kiểm tra quyền object ở route khác.

Vì vậy hardening phải gồm **config review + code review + runtime verification**.

## 14. SAST: tìm những điểm trust boundary trong code

**Semgrep/CodeQL** có thể đọc đường lấy header/path/query từ request và cách ứng dụng dùng chúng. Tuy nhiên, phần lớn khác biệt ở HTTP framing là **hành vi proxy/connector và cấu hình**, thường không thể xác minh chỉ qua Java source scan.

### Semgrep rule: điểm đọc forwarded headers cần review

Ví dụ rule **heuristic** cho Java để tìm nơi app tự đọc header thường do proxy cung cấp:

```yaml
rules:
  - id: java-forwarded-header-trust-review
    languages: [java]
    severity: WARNING
    message: Rà soát nguồn tin cậy của forwarded header trước khi dùng.
    metadata:
      category: security
      confidence: LOW
    patterns:
      - pattern-either:
          - pattern: $REQ.getHeader("X-Forwarded-Host")
          - pattern: $REQ.getHeader("X-Forwarded-Proto")
          - pattern: $REQ.getHeader("X-Forwarded-For")
          - pattern: $REQ.getHeader("Forwarded")
```

Lệnh minh họa:

```bash
semgrep scan --config rules/forwarded-header-trust.yml .
```

**Cách đọc kết quả:**

- Một lời gọi `getHeader("X-Forwarded-Host")` **không tự là lỗ hổng**. Header có thể đã được proxy đáng tin sanitize, và code chỉ ghi metadata an toàn hoặc dùng để so sánh chẩn đoán.
- Rule bỏ sót abstraction của container, header map, custom wrapper và cấu hình gateway; cần rà soát thêm.
- Cũng cần tìm `getRequestURL()`, logic redirect, absolute URL builder, client IP resolver và những nơi dùng `Host`/scheme cho authz/rate limiting/caching.
- Để kết luận rủi ro, phải xác minh **client có thể kiểm soát giá trị đến sink hay không**, ứng dụng có trust header cho quyết định nhạy cảm hay không và proxy có tạo boundary đúng không.

### Fixture rule tối thiểu

```java
class ForwardedHeaderExample {
    String candidate(jakarta.servlet.http.HttpServletRequest req) {
        // ruleid: java-forwarded-header-trust-review
        return req.getHeader("X-Forwarded-Host");
    }

    String safeConfigurationValue() {
        // ok: java-forwarded-header-trust-review
        return "api.staging.example.test";
    }
}
```

Đây là rule **inventory**; một match ở `candidate` là **cần review**, không tự là confirmed host injection. Có thể mở rộng bằng taint rule source request header → sink tạo URL redirect, email, rate limit decision hoặc authz filter, nhưng sanitizer và trust model phải được chứng minh theo topology thực tế.

### SAST cho URL/path/query

Một số điểm rà soát:

- `request.getRequestURI()`, `getServletPath()` hoặc path do reverse proxy chuyển tiếp.
- Custom logic `startsWith("/admin")`, `contains("public")` dùng cho auth/routing.
- `URLDecoder.decode(...)` được gọi nhiều lần trên request path hoặc query.
- Parser custom đọc duplicate query keys với quy tắc khác framework.
- Controller dùng `role` hoặc `tenantId` từ query/header làm quyền.
- Code tạo absolute redirect/reset link từ `Host`/`X-Forwarded-Host`.
- Cấu hình Spring `ForwardedHeaderFilter`, container remote IP valve hoặc forwarded-header strategy.
- Cách sử dụng `X-HTTP-Method-Override`/method filter khi gateway có method-based policy.

**Không suy diễn:** gọi `URLDecoder.decode` tự động là nguy hiểm. Cần xác định input format, vị trí decode, contract và cách phía proxy định tuyến trước đó.

## 15. CodeQL: nối nguồn header với quyết định nhạy cảm

CodeQL có thể hỗ trợ **source-to-sink dataflow** trong Java/Kotlin hoặc JavaScript/TypeScript ở những phần code có thể phân tích. Ví dụ một mô hình khái niệm:

```text
SOURCES:
    request.getHeader("Host")
    request.getHeader("X-Forwarded-Host")
    request.getHeader("X-Forwarded-Proto")
    request.getHeader("X-Forwarded-For")
    request.getRequestURI() / query parameters

PROPAGATION:
    header helper -> request context -> URL builder
    route helper -> security matcher -> controller
    host/scheme -> notification template -> URL

SINKS:
    HTTP Location / absolute redirect
    reset-password or invitation link
    trusted client IP in ACL/rate limiter
    host-based tenant routing or object policy
    cache key / response variation
    raw path-based authorization decision

TRUST BARRIER:
    trusted ingress overwrites/rejects untrusted headers,
    public host allowlist,
    canonical route authorization at origin,
    explicit policy for duplicate/query/path variants
```

Đây là **đặc tả**, không phải truy vấn QL có thể chạy nguyên văn. Để tạo query thực, cần dùng API CodeQL đúng phiên bản và mô hình framework. Luồng dữ liệu từ `getHeader` tới `sendRedirect` có thể chỉ ra khả năng bị điều khiển, nhưng **cần kiểm tra bước validate ở gateway và app**. Ngược lại, query không thấy lỗi trong code không chứng minh proxy framing an toàn.

### Đánh giá một finding

1. Source là header/path **do client có thể điều khiển sau khi qua proxy** hay là giá trị proxy overwrite tin cậy?
2. Có bao nhiêu hop? Chặng nào chuyển từ H2 sang H1, chuyển scheme hoặc rewrite route?
3. Sink có thật sự quyết định quyền/redirect/cache hoặc chỉ tạo telemetry?
4. Có allowlist host, canonical route và nguồn tenant đáng tin không?
5. Code path có nằm trong artifact đang chạy và được gọi theo role nào?
6. DAST có thể kiểm chứng mà không gửi request nguy hiểm hay không?
7. Parser/normalization của origin có phụ thuộc phiên bản và cấu hình khác với giả định SAST không?

**False positive:** rule coi header là untrusted dù edge đã đảm bảo luôn overwrite và origin không thể truy cập trực tiếp, hoặc sink chỉ hiển thị tên header không nhạy cảm. **False negative:** vấn đề nằm trong cấu hình proxy/CDN, reverse-proxy rewrite, caching hoặc code của một service khác không được scan.

## 16. DAST với OWASP ZAP: xác minh semantics mà không tấn công stream dùng chung

**OWASP ZAP** có thể proxy traffic, hiển thị raw HTTP messages, import API definitions, chạy passive scan và các kiểm thử chủ động trong phạm vi. Nhưng không nên biến ZAP active scan tổng quát thành công cụ thử request desynchronization trên shared production infrastructure.

### Quy trình staging được phép

1. **Xác nhận topology:** public endpoint, proxy/gateway, origin, phiên bản giao thức ở từng chặng, direct-origin access, auth/cache policy.
2. **Chuẩn bị tài khoản/fixture:** user A/B cùng role khác owner; token staging có quyền tối thiểu; endpoint diagnostic test-only.
3. **Giới hạn scope:** chỉ staging host/API origins, đường chẩn đoán và các thao tác đọc có phép. Exclude external redirects, payment, logout, mutation nguy hiểm.
4. **Bắt request chuẩn:** quan sát một request GET bình thường trong ZAP, lưu correlation ID và expected route.
5. **Kiểm chứng URL/header theo contract:** thay một biến thể không phá hoại mỗi lần: slash cuối, query key lặp trên endpoint test, forwarded header giả vào diagnostic route.
6. **So hai góc nhìn:** edge logs/config + origin effective method/route/public host; không chỉ HTTP status.
7. **Cache tests:** user A/B truy cập tài nguyên giả; xác minh response private không được dùng lại sai ở shared cache, nhưng không lưu data thật trong report.
8. **Triage finding:** đọc code Spring và config từ owner để xác nhận trust boundary, kiểm tra false positive/negative.
9. **Dừng khi bất thường:** correlation mismatch, timeout, 429/503, redirect ngoài scope, parser errors bất thường; không tự tăng tốc.
10. **Giảm dữ liệu report:** lưu rule ID, method, route template, status, correlation ID; redact headers, cookies, token và body nhạy cảm.

### Passive vs active

**Passive scan** phân tích traffic đã quan sát. **Active scan** có thể tạo request biến thể và side effect. Không mặc định mọi add-on/scan policy đều biết topology, connection reuse hoặc tác động lên người dùng khác. Kiểm thử request framing/desync đòi hỏi **quy trình chuyên biệt trong lab cô lập**; một lượt quét ZAP thiếu alert không thể được xem là xác nhận hết rủi ro.

### Các dấu hiệu kiểm chứng mà không dùng exploit stream

- Backend redirect tới host bất ngờ khi client gửi forwarded header giả.
- Proxy và origin báo route khác nhau cho cùng request test.
- Admin handler bị gọi trong khi gateway phân loại request là public.
- Response private của buyer A xuất hiện khi buyer B truy cập cùng cache key.
- Cùng tham số query trùng lặp tạo hai quyết định khác nhau giữa policy/handler.
- Request bị gateway cho phép nhưng origin trả dữ liệu của tenant không thuộc quyền.
- Chỉ số parser errors/connection resets tăng sau một thay đổi proxy mới, cần điều tra cấu hình (không tự kết luận đã bị khai thác).

Mỗi dấu hiệu chỉ có giá trị khi có **fixture, expected, correlation và artifact version** rõ ràng.

## 17. Triage: phân biệt khác biệt hợp lệ, lỗi cấu hình và lỗ hổng

| Quan sát | Diễn giải sơ bộ | Bước tiếp theo |
|---|---|---|
| Proxy trả 400 cho đường dẫn mơ hồ | Có thể đúng chính sách reject | Kiểm tra contract; không gán lỗ hổng |
| Backend trả 404 cho URL lạ | Chưa chứng minh bypass hay an toàn | Xác nhận route thực và normalization |
| Client giả `X-Forwarded-Host` nhưng redirect vẫn về host tin cậy | Bằng chứng tốt cho test cụ thể | Xác minh ingress overwrite và origin không truy cập trực tiếp |
| Client giả header đổi được reset-link host | Nguy cơ host/header poisoning | Xem source/sink, quyền và khả năng sử dụng |
| Proxy route public nhưng origin chạy handler private | Vi phạm boundary nếu được xác minh | Rà soát policy canonicalization và auth ở backend |
| Buyer B nhận response riêng của A qua cache | Lỗi cache isolation đã có bằng chứng | Sửa cache eligibility/key; hồi quy cross-user |
| Duplicate query dẫn đến các quyết định tenant khác nhau | Nghi vấn parameter pollution | Thiết lập reject/canonical handling, authz server-side |
| HTTP/2 frontend chạy ổn | Không chứng minh H2→H1 downgrade an toàn | Review topology/config parser ở mọi hop |
| ZAP không báo request smuggling | Không đủ bằng chứng an toàn | Đánh giá static/config và specialized lab nếu cần |
| Semgrep bắt `getHeader` nhưng app không tin header đó | Có thể false positive heuristic | Đọc code/config và ghi bằng chứng |
| Scanner không tới origin do auth/scope lỗi | `SCAN_INCOMPLETE` | Sửa setup, không kết luận sạch |

### Trạng thái finding

- **Confirmed:** Có bằng chứng sai lệch **đã vi phạm chính sách** hoặc tạo khả năng đổi behavior trái quyền trong môi trường được phép.
- **Needs verification:** Chưa đủ hai điểm quan sát, chưa biết trust boundary hoặc chỉ có alert/HTTP error.
- **False positive:** Rule hiểu sai source/sink, hoặc input bị reject/overwrite đáng tin và behavior đúng ở scope đã xác minh.
- **Conditionally unreachable:** Nhánh rủi ro có trong cấu hình/source nhưng không chạy trong artifact/feature flag đang xem; cần theo dõi thay đổi.
- **Mitigated:** Có kiểm soát bù (WAF, IP ACL, CSP/cache rule) giảm phơi nhiễm nhưng nguyên nhân parser/routing chưa chắc đã sửa.
- **Fixed:** Đã sửa parser/config/code, triển khai đúng artifact và regression test đạt.
- **Accepted risk:** Được owner chấp nhận có hạn theo policy, ghi rõ phạm vi, biện pháp bù và ngày hết hạn.

Đối với request desynchronization, **không khẳng định confirmed chỉ dựa trên một request bị timeout**. Timeout có thể do upstream, network, scanner, WAF hay lỗi ứng dụng. Cần quy trình chứng minh được phê duyệt trong lab cô lập.

## 18. Kiểm chứng hồi quy sau khi sửa

### Mỗi thay đổi phải đi kèm expected invariant

| Thay đổi | Regression test đề xuất |
|---|---|
| Sửa proxy rewrite | Raw path/canonical route đều dẫn đến đúng handler hoặc bị reject |
| Bật strict parsing | Header/framing không hợp lệ bị reject đồng nhất theo policy |
| Nâng cấp HTTP/2 downgrade proxy | Request chuẩn giữ nguyên method/path/authority/body và đúng actor |
| Sửa forwarded headers | Client gửi header giả không đổi public host/scheme hoặc rate-limit identity |
| Sửa absolute URL generation | Redirect/reset links luôn dùng public origin allowlist |
| Sửa query parsing | Duplicate keys được reject/xử lý nhất quán, tenant filtering ở server |
| Sửa method override | Effective method chịu cùng auth policy |
| Sửa cache config | User A/B không nhận chung response private |
| Chặn direct origin | Origin chỉ nhận traffic từ hop được phép |
| Thêm Spring authz | Backend vẫn chặn object/tenant kể cả khi edge routing thay đổi |

### Kết quả pass/fail phải có hai lớp

**Behavior:** HTTP status, Location, cache headers, response fields, effective handler và security decision.

**Operational:** proxy/origin correlation, error log an toàn, không có connection reset bất thường, không có side effect ngoài kế hoạch, không mất dữ liệu fixture. Với cache, phải tách **hit** và **miss** khi cần để xác nhận đã đi qua đúng lớp; không suy ngược từ thời gian phản hồi đơn thuần.

### Các giới hạn của test

- Kiểm tra forwarded header không chứng minh parser framing an toàn.
- Một ca URL normalization an toàn không bao phủ mọi encoding/charset.
- Không có finding SAST không chứng minh proxy/CDN config đúng.
- Một response `403` ở edge chưa đủ nếu origin vẫn thực thi thao tác trước đó hoặc cache có thể trả dữ liệu khác.
- Một phiên bản proxy mới có thể thay đổi behavior ở những location/upstream khác nhau, cần chọn mẫu theo topology/route.

## 19. Tích hợp vào CI/CD và quy trình vận hành

```mermaid
flowchart LR
    A["PR: thay app/proxy/gateway config"] --> B["Config lint + Semgrep/CodeQL"]
    B --> C["Unit tests: URL/headers + authorization"]
    C --> D["Build + deploy staging cô lập"]
    D --> E["Endpoint diagnostic + API journey"]
    E --> F["ZAP passive + safe DAST tests"]
    F --> G["So edge/origin + cache/tenant assertions"]
    G --> H{"Quality gate đạt?"}
    H -->|Không| I["Sửa config/code, triage, test lại"]
    I --> B
    H -->|Có| J["Promote/rollout có kiểm soát"]
```

### Tầng review và build

- Xem diff proxy/router, TLS termination, protocol version, H2/H1, header forwarding, path rewrites và cache config.
- Kiểm tra các tham số cấu hình có thay đổi default parser strictness hoặc request-header size.
- Semgrep/CodeQL tìm điểm code tự tin `X-Forwarded-*`, raw path checks, method override, absolute URLs, client IP và cross-tenant policies.
- Duy trì **inventory topology và trusted hops** cập nhật; khi đổi cloud LB hoặc CDN, phải xem lại toàn bộ giả định.
- Dùng component security advisories và version management; không chỉ lưu ảnh chụp cấu hình từ một môi trường.

### Tầng staging

- Triển khai đúng cặp proxy + origin + framework/container của bản phát hành.
- Chạy endpoint diagnostics trong namespace cô lập, request bình thường và các biến thể URL/header không phá hoại.
- So authorization at edge với object authorization tại backend.
- Kiểm thử cache cross-user bằng dữ liệu giả.
- Không chạy chuyên sâu CL/TE/request desync trong smoke suite hay production.
- Xác nhận report không chứa raw Authorization, cookie, PII hoặc full internal headers.

### Quality gate gợi ý

| Tình huống | Trạng thái và hành động |
|---|---|
| Proxy và origin định tuyến cùng request vào hai policy trái nhau | **FAIL**, điều tra/rewrite/canonicalization |
| Client có thể đổi host redirect/reset link bằng untrusted forwarded header | **FAIL**, sửa trust boundary |
| Cache trả dữ liệu riêng tư của user A cho user B | **FAIL**, sửa cache policy |
| Backend bỏ object authorization vì tin gateway | **FAIL**, thêm quyền tại origin |
| Header/path không hợp lệ bị reject nhất quán | **PASS** cho ca có hợp đồng đó |
| ZAP chỉ thấy 401/404 do auth/fixture sai | **SCAN_INCOMPLETE**, không gọi là an toàn |
| Semgrep heuristic báo nhưng source đã được overwrite tin cậy | **NEEDS_REVIEW/FP** sau khi có bằng chứng |
| Không biết giao thức thật giữa các hop | **COVERAGE_GAP**, bổ sung topology evidence |
| Scanner/tool/config test thất bại | **SCAN_FAILED**, không trả 0 finding |
| Thay phiên bản proxy mà chưa chạy lại test quan trọng | **BLOCKED** theo policy trước promote |

### Những chỉ số có ý nghĩa

- Tỷ lệ **route/host/protocol hop quan trọng** có hợp đồng và test.
- Số kết quả bất đồng method, canonical route, authority và tenant giữa edge–origin.
- Tỷ lệ test forwarded headers/cache cross-user đạt.
- Số deployment thay proxy/container nhưng chưa cập nhật risk assessment.
- Scanner health, coverage gaps và số finding đã xác minh.
- Thời gian sửa cấu hình dẫn đến bypass hoặc rò dữ liệu.
- Tỷ lệ false positives của rule SAST về forwarded headers được phân loại.

**Không dùng chỉ số số request lớn hoặc 0 alert từ ZAP làm bảo đảm**: lỗi có thể chỉ xuất hiện tại một chặng protocol rewrite hoặc cache layer không có trong đường quét.

## 20. Bài thực hành: kiểm chứng edge–origin trên staging

**Bối cảnh:** Một dịch vụ Spring Boot giả lập có:

- Public host `api.staging.example.test` qua reverse proxy.
- Backend nội bộ chỉ mở cho proxy đáng tin.
- `GET /public/catalog` công khai.
- `GET /api/orders/{id}` yêu cầu buyer owner đúng tenant.
- `GET /_diag/http-context` là endpoint chẩn đoán test-only.
- `GET /api/profile` trả dữ liệu test riêng theo user, **không được cache tại shared layer**.
- Buyer A và B cùng tenant, mỗi người có một order giả.

Các thông số là **mẫu bài tập**; không dùng host production hay user thật.

### Nhiệm vụ 1 — Vẽ topology và policy

Vẽ chặng HTTP version, TLS termination, locations rewrites, nơi auth được kiểm tra và cache áp dụng. Ghi origin có thể bị truy cập trực tiếp hay không, forwarded headers nào được tin và tại hop nào chúng được overwrite. Không suy đoán chỉ từ trang UI.

### Nhiệm vụ 2 — Lập bảng route và đường dẫn

| Case | Yêu cầu | Expected |
|---|---|---|
| `EDGE-01` | GET `/public/catalog` | Public handler |
| `EDGE-02` | GET `/api/orders/O-A1` bằng buyer A | ALLOW theo owner/tenant |
| `EDGE-03` | GET cùng ID bằng buyer B | DENY, không rò fields |
| `EDGE-04` | GET path có slash cuối ở route chẩn đoán | Normalize/reject theo contract |
| `EDGE-05` | GET path có encoded variant trên route test | Normalize/reject thống nhất |
| `EDGE-06` | GET query key lặp trên diagnostic endpoint | Reject/xử lý thống nhất |
| `EDGE-07` | GET diagnostic với untrusted `X-Forwarded-Host` | Không đổi effective public host |
| `EDGE-08` | GET diagnostic với untrusted `X-Forwarded-Proto` | Không downgrade scheme |
| `EDGE-09` | GET private profile A rồi B qua proxy | Không trả data A cho B từ cache |
| `EDGE-10` | GET chuẩn qua H2 edge → H1 origin | Method/route/authority không sai |

Các test biến thể path phải được owner **cấp phép riêng** cho endpoint chẩn đoán; không dùng chúng để truy cập tài nguyên quản trị ngoài scope.

### Nhiệm vụ 3 — Thực hiện so sánh trong bộ nhớ

Chạy ví dụ `proxy_allows_without_normalization` và `origin_route_after_normalization` từ mục 5 để giải thích **hai view**. Kết luận đúng là “mô hình có thể tạo sai lệch nếu policy nằm ở raw path”; **không** kết luận một proxy thực tế dễ bị khai thác nếu chưa quan sát behavior thật.

### Nhiệm vụ 4 — Test forwarded header trên staging

Sử dụng `/_diag/http-context` với test identity và code từ mục 12. Ghi public host/scheme expected. Nếu ingress reject header giả, coi đó là kết quả hợp lệ theo policy. Nếu app đổi redirect target, cần triage source, sink và header trust, không public raw response chứa secret.

### Nhiệm vụ 5 — Kiểm thử cache và owner

Tạo user A/B với profile giả khác nhau. Dùng cùng path `/api/profile` qua shared proxy, đối chiếu response và cache headers. Nếu nhận nội dung A khi dùng B, ghi finding có bằng chứng và dừng test. Với `/api/orders/{id}`, xác minh A đọc A thành công trước khi yêu cầu B đọc A.

### Nhiệm vụ 6 — Review SAST và cấu hình

Quét rule Semgrep forwarded-header review, đọc code Spring tạo URLs và logic authz. Nếu có CodeQL, mô tả đường header→redirect và route→policy, nhưng nhớ kết quả dataflow không bao phủ lỗi framing proxy. Rà soát config WAF/gateway/container được chủ sở hữu cung cấp theo phạm vi; không tự mở các file khác ngoài assignment trong vai trò worker này.

### Nhiệm vụ 7 — Viết phiếu báo cáo

```yaml
finding_id: HTTP-EDGE-ORIGIN-001
module: DEVSECOPS_SAST_DAST
environment: staging
artifact: "proxy version + app commit/digest khi kiểm chứng"
request_class: "safe diagnostic GET"
edge:
  observed_route: NEEDS_VERIFICATION
  authority_policy: NEEDS_VERIFICATION
origin:
  handler: NEEDS_VERIFICATION
  public_host: NEEDS_VERIFICATION
expected: "edge/origin consistent; untrusted headers ignored or rejected"
actual: NEEDS_VERIFICATION
security_impact: "chỉ điền khi có bằng chứng"
status: NEEDS_VERIFICATION
evidence: "correlation ID, status, metadata đã làm sạch"
owner: api-platform-team
```

Phiếu trên **chưa phải kết quả thật**. Chỉ đổi status sau khi chạy trên artifact đúng và có expected/actual khớp bằng chứng.

### Câu hỏi tự kiểm tra

1. **Proxy và origin đều trả 200 có chứng minh request cùng nghĩa không?** Không. Cần kiểm tra handler, authority, actor, route và data trả về.
2. **HTTP/2 ở client có tự loại bỏ mọi nguy cơ CL/TE không?** Không. Có thể có chặng downgrade sang HTTP/1.1 cần kiểm tra.
3. **Vì sao không nên chạy request desync probe lên production dùng chung?** Vì có thể ảnh hưởng request/response của người dùng khác qua kết nối upstream tái sử dụng.
4. **Proxy chặn encoded path bằng 400 có phải lỗi?** Không mặc định; có thể là strict rejection theo policy.
5. **`X-Forwarded-Host` có phải giá trị tin cậy chỉ vì proxy support?** Không. Phải có ingress overwrite/strip và trusted-hop boundary.
6. **`X-Forwarded-For` có thể dùng trực tiếp làm IP ACL không?** Không. Cần trust chain và rule chọn IP được cấu hình đúng.
7. **Cùng một query key lặp có thể tạo rủi ro gì?** Các tầng chọn first/last/multi-value khác nhau và thực hiện policy khác handler.
8. **BOLA có liên quan tới proxy parsing không?** Có thể bị kích hoạt/che giấu bởi route mismatch, nhưng backend vẫn cần object-level auth.
9. **Nếu CDN cache private response dưới path-only key, có nguy cơ gì?** Người dùng khác nhận response của người trước hoặc response bị nhiễm độc.
10. **SAST quét hết code Java mà không báo, có chứng minh proxy không có lỗi framing không?** Không. Lỗi có thể nằm ở proxy/CDN/config.
11. **Một timeout trong ZAP có đủ xác nhận request smuggling không?** Không. Có nhiều nguyên nhân khác; cần đánh giá chuyên biệt trong lab cô lập.
12. **Vì sao phải lưu edge/origin correlation ID?** Để biết cùng request thực sự được xử lý ra sao ở mỗi lớp và tránh so nhầm response.
13. **Nên chọn normalize hay reject khi path/header mơ hồ?** Theo contract và chuẩn protocol; thường reject là phương án an toàn hơn nếu không bảo đảm hai lớp cùng cách hiểu.
14. **Nâng cấp proxy đã sửa toàn bộ nguy cơ?** Không nếu trust forwarded headers, cache hay backend authorization vẫn sai.

## 21. Checklist trước khi kết luận rủi ro HTTP edge–origin

- [ ] Đã lập topology từng hop: protocol, TLS termination, routing, auth, cache và origin access.
- [ ] Đã biết chặng nào dùng HTTP/1.1, HTTP/2 hoặc downgrade, và phiên bản proxy/container.
- [ ] Có chính sách strict parsing/reject cho header/body framing mơ hồ.
- [ ] Không thử payload request smuggling/desync trên hệ thống dùng chung.
- [ ] Canonical path, percent-decoding, dot segments và prefix rewrite có hợp đồng rõ.
- [ ] Edge policy và origin handler **nhất quán** trên route/method quan trọng.
- [ ] Không dùng raw path/Host/query/client-supplied tenant như nguồn quyền duy nhất.
- [ ] Query duplicate, method override và content-type/JSON parser differences được định nghĩa theo contract.
- [ ] Forwarded headers được strip/overwrite ở trusted edge; origin không truy cập trực tiếp từ nguồn không tin cậy.
- [ ] Public host/scheme dùng trong redirect và reset link đến từ allowlist/cấu hình đáng tin.
- [ ] Cache không dùng lại response riêng tư sai user/tenant; cache keys/eligibility được kiểm chứng.
- [ ] Có điểm quan sát edge và origin với correlation ID, không ghi token/cookie/raw body.
- [ ] Tests dùng staging cô lập, tài khoản giả, ngân sách request và điều kiện dừng.
- [ ] Semgrep/CodeQL được dùng để tìm source→sink trong app; cấu hình proxy được rà soát riêng.
- [ ] DAST/ZAP có bằng chứng đã chạm endpoint với auth/fixture đúng; 0 alert không thay kiểm chứng.
- [ ] False positive, Needs verification, Confirmed, Fixed và Scan incomplete được phân loại theo bằng chứng.
- [ ] CI/CD có gate cho routing, forwarded header trust, cache isolation, scanner health và regression.
- [ ] Sau thay đổi proxy/framework, các invariant quan trọng được kiểm tra lại trên đúng artifact.

**Kết luận:** Rủi ro do proxy và máy chủ hiểu HTTP khác nhau là vấn đề **không nhất quán giữa các lớp tin cậy**. Nó có thể nằm ở message framing, chuyển giao thức H2→H1, Host/Forwarded headers, URL normalization, query parameters hoặc cache policy. Để giảm rủi ro, cần **thống nhất ngữ nghĩa request hoặc từ chối input mơ hồ**, không để client tự khai báo nguồn đáng tin và luôn áp dụng authorization tại backend theo resource thực. **Semgrep/CodeQL** giúp tìm các điểm code tin sai header/path; **ZAP và test DAST có kiểm soát** giúp đối chiếu hành vi edge–origin; **CI/CD** giúp ngăn những thay đổi proxy, container hoặc cache làm phá vỡ các invariant đã kiểm chứng.
