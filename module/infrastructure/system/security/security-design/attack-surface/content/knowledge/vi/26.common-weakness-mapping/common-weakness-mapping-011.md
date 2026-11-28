# SSRF: Server-Side Request Forgery và rủi ro truy cập mạng từ phía máy chủ

**Server-Side Request Forgery (SSRF)** là lỗi cho phép người dùng hoặc dữ liệu không đáng tin khiến máy chủ thực hiện một request đến đích do attacker tác động. Thay vì kết nối trực tiếp từ máy của attacker, request được phát ra từ server, worker, renderer, webhook processor hoặc thành phần backend có quyền truy cập mạng khác. Vì server thường nằm trong network zone tin cậy và có credential riêng, SSRF có thể biến một chức năng tưởng như vô hại thành cầu nối đến tài nguyên nội bộ, control plane hoặc dịch vụ metadata.

SSRF thường xuất hiện ở chức năng tải ảnh từ URL, tạo PDF từ trang web, import dữ liệu, preview link, webhook, fetch avatar, kiểm tra URL, proxy, crawler, tích hợp bên thứ ba và xử lý file. Lỗi có thể xảy ra khi backend nhận URL hoặc hostname từ client rồi gọi HTTP client mà không kiểm soát đích, giao thức, DNS, redirect và network egress.

Trong quản lý attack surface, SSRF cần được xem là rủi ro tại ranh giới giữa dữ liệu đầu vào không tin cậy và khả năng kết nối mạng của workload. Tác động phụ thuộc vào vị trí chạy request, quyền của service identity, tài nguyên reachable, giao thức được hỗ trợ và khả năng đọc hoặc quan sát response. Biện pháp bảo vệ hiệu quả kết hợp allowlist destination, kiểm tra URL/IP sau phân giải DNS, chống DNS rebinding, kiểm soát redirect, giới hạn egress, bảo vệ metadata service, giảm quyền workload và giám sát request outbound.

## SSRF hoạt động như thế nào?

Một ứng dụng nhận URL từ người dùng để lấy nội dung. Backend dùng HTTP client để tải URL đó. Nếu ứng dụng không xác minh đích đến, attacker có thể khiến request đi đến một hệ thống mà người dùng không thể truy cập trực tiếp nhưng server lại truy cập được.

~~~mermaid
flowchart LR
    U[Untrusted user input] --> API[Application endpoint]
    API --> FETCH[Server-side URL fetcher]
    FETCH --> DNS[DNS resolution]
    DNS --> DEST{Resolved destination}
    DEST -->|Allowed public service| WEB[Approved external service]
    DEST -->|Internal or link-local| INTERNAL[Internal service / metadata]
    DEST -->|Unexpected protocol or port| OTHER[Unexpected network target]
    FETCH --> RESP[Response handling]
    INTERNAL --> RESP
    OTHER --> RESP
    RESP --> APP[Application processing]
    APP --> OUT[Response or stored result]
~~~

Rủi ro nằm ở việc server thực hiện request với network position và identity của chính nó. Một endpoint fetch URL có thể chạy trong container, worker hoặc cloud function có route đến database, service discovery, metadata endpoint hay control plane. Vì vậy, việc URL có thể truy cập từ browser của người dùng không phản ánh được phạm vi mà server có thể truy cập.

### Các điều kiện thường cần có

- Ứng dụng nhận URL, hostname, IP, redirect target hoặc dữ liệu điều khiển đích request.
- Backend thực hiện kết nối thay cho người dùng.
- Destination chưa được giới hạn đầy đủ.
- Workload có route hoặc quyền đến tài nguyên nhạy cảm.
- Response hoặc side effect có thể được attacker quan sát, trực tiếp hoặc gián tiếp.

Không phải mọi chức năng tải URL đều có SSRF. Nếu đích được cố định trong cấu hình, request chỉ đến một endpoint được kiểm soát và network egress được giới hạn, nguy cơ giảm đáng kể.

## Các dạng SSRF

### SSRF có thể đọc response

Backend tải tài nguyên và trả nội dung hoặc một phần response cho caller. Attacker có thể quan sát response body, status, header, kích thước hoặc thời gian xử lý. Tác động có thể gồm đọc nội dung nội bộ hoặc lấy dữ liệu từ dịch vụ mà server truy cập được.

### Blind SSRF

Backend thực hiện request nhưng không trả response body cho caller. Attacker có thể chỉ quan sát dấu hiệu gián tiếp như thời gian xử lý, trạng thái job, log được phép xem hoặc callback đến một endpoint do họ kiểm soát. Blind SSRF vẫn có thể tạo rủi ro vì request có thể kích hoạt hành động, thay đổi trạng thái hoặc gây truy cập mạng ngoài dự kiến.

### Stored hoặc second-order SSRF

URL không được fetch ngay khi nhập. Ứng dụng lưu URL trong database, message hoặc cấu hình; một worker khác sử dụng nó sau đó. Ví dụ, một profile lưu URL avatar rồi image worker tải ảnh theo lịch. Điểm nhập và điểm phát request nằm ở hai thành phần khác nhau, khiến việc truy vết khó hơn.

### SSRF qua redirect

Ứng dụng kiểm tra URL ban đầu nhưng HTTP client tự động theo redirect đến đích khác. Nếu không xác minh từng redirect, một URL public có thể chuyển request đến private, loopback hoặc link-local address.

### SSRF qua parser hoặc DNS

Các parser URL khác nhau có thể diễn giải hostname, user information, port, encoding hoặc địa chỉ IP theo cách khác nhau. DNS có thể trả nhiều địa chỉ hoặc thay đổi kết quả theo thời gian. Nếu validator kiểm tra một địa chỉ nhưng HTTP client kết nối địa chỉ khác, attacker có thể vượt qua kiểm soát.

### SSRF qua giao thức ngoài HTTP

Một số thư viện hoặc wrapper hỗ trợ nhiều scheme hoặc protocol handler. Nếu ứng dụng cho phép scheme tùy ý, backend có thể thực hiện hành vi ngoài dự kiến như đọc file cục bộ hoặc mở kết nối qua protocol khác. Chức năng fetch URL nên giới hạn rõ scheme cần thiết và không kế thừa handler không cần dùng.

## Vì sao SSRF thuộc attack surface?

SSRF có thể mở rộng phạm vi kết nối của attacker từ public application sang mạng và tài nguyên mà server được phép tiếp cận.

Các mục tiêu có thể bị ảnh hưởng:

- Internal API và service discovery.
- Control plane của cloud, container platform hoặc orchestration.
- Metadata service cấp thông tin identity hoặc credential cho workload.
- Database, cache, message broker và admin interface.
- Endpoint monitoring, backup, registry hoặc management.
- Dịch vụ nội bộ không có authentication vì giả định chỉ mạng tin cậy mới truy cập được.
- External service có thể tạo side effect khi nhận request.

### Đường tấn công điển hình

~~~mermaid
flowchart TD
    A[Attacker controls URL input] --> B[Public application accepts request]
    B --> C[Backend fetcher sends outbound request]
    C --> D[Destination is not adequately restricted]
    D --> E[Internal service or metadata endpoint]
    E --> F[Information or credential exposure]
    F --> G[Additional access using workload identity]
    G --> H[Data access or control-plane action]
    D --> I[Outbound egress policy]
    I --> J[Connection denied and logged]
~~~

Sơ đồ minh họa một chuỗi có thể xảy ra, không có nghĩa mọi SSRF đều dẫn đến credential theft hoặc compromise toàn bộ cloud account. Cần xác minh destination, response, identity và quyền thực tế trước khi kết luận tác động.

## Nguồn đầu vào thường gây SSRF

Tìm SSRF không chỉ bằng cách tìm một tham số tên url. Bất kỳ dữ liệu nào ảnh hưởng đến destination hoặc request options đều có thể liên quan:

- URL, hostname, IP address hoặc port.
- Image, avatar, document, video hoặc font URL.
- Webhook endpoint và callback URL.
- Link preview, unfurl, crawler hoặc page screenshot.
- Import từ remote file, feed, XML, JSON hoặc CSV.
- PDF renderer, HTML-to-image hoặc document converter.
- Proxy endpoint, fetch API hoặc URL validator.
- OAuth discovery, metadata URL hoặc JWKS endpoint nếu cho phép cấu hình tùy ý.
- Integration endpoint do tenant/admin nhập.
- Message/job lưu URL và worker xử lý sau.
- Redirect location hoặc URL được lấy từ response của một hệ thống khác.

Đặc biệt xem xét đường đi qua nhiều lớp: frontend gửi URL, API lưu URL, queue chuyển message, worker tải nội dung và storage ghi file. Validator ở API không đủ nếu worker có thể nhận message từ nguồn khác hoặc xử lý dữ liệu cũ.

## Đánh giá URL an toàn

Không nên chỉ kiểm tra chuỗi URL bằng regex. URL cần được parse bằng thư viện chuẩn, chuẩn hóa theo một quy tắc duy nhất và kiểm tra trên chính địa chỉ mà HTTP client sẽ kết nối.

### 1. Giới hạn scheme

Chỉ cho phép các scheme thực sự cần thiết, thường là HTTPS và đôi khi HTTP cho một use case có lý do rõ. Từ chối scheme khác như file, ftp, gopher hoặc custom protocol nếu chức năng không cần. Không để HTTP client tự chọn handler theo scheme không được phê duyệt.

### 2. Xác minh hostname và port

- Ưu tiên allowlist hostname chính xác hoặc domain suffix được quản lý.
- So sánh hostname sau khi parse và canonicalize theo một quy tắc.
- Không chấp nhận user information trong authority nếu không cần.
- Chỉ cho phép port được phê duyệt.
- Từ chối hostname rỗng, dạng không hợp lệ hoặc có ký tự điều khiển.
- Không dựa vào substring match như kiểm tra URL có chứa tên miền tin cậy.
- Không tin header Host do caller cung cấp.

Nếu use case cần truy cập nhiều domain bên ngoài, quản lý allowlist bằng cấu hình có owner, review và version. Không cho client tự mở rộng allowlist.

### 3. Phân giải DNS và kiểm tra IP

Hostname có thể phân giải thành IPv4, IPv6, nhiều địa chỉ hoặc chuỗi CNAME. Cần kiểm tra tất cả địa chỉ có thể được sử dụng:

- Loopback và unspecified.
- Private IPv4.
- Link-local IPv4 và IPv6.
- IPv6 unique-local.
- Multicast, reserved và các range không phù hợp.
- IPv4-mapped IPv6 và các biểu diễn địa chỉ đặc biệt.
- Địa chỉ metadata hoặc management theo môi trường.

Nếu hostname phân giải ra cả địa chỉ public và private, chính sách an toàn thường là từ chối toàn bộ thay vì chọn một địa chỉ thuận tiện. Phải xét kết quả cuối cùng sau CNAME và kiểm tra cả A lẫn AAAA record.

### 4. Chống DNS rebinding và time-of-check/time-of-use

Một lỗi phổ biến là validator phân giải hostname, kiểm tra IP public rồi HTTP client phân giải lại hostname khi kết nối. Kết quả DNS có thể thay đổi giữa hai thời điểm, khiến client kết nối đến IP khác.

Biện pháp:

- Phân giải DNS một lần trong bước kiểm soát.
- Kiểm tra toàn bộ kết quả và chính sách địa chỉ.
- Kết nối đến địa chỉ IP đã xác minh hoặc pin kết quả resolution theo cơ chế HTTP client hỗ trợ.
- Giữ TLS SNI và hostname verification theo hostname đã được phê duyệt.
- Kiểm tra peer IP thực tế sau khi kết nối nếu stack cho phép.
- Không cho proxy hoặc resolver khác âm thầm thay đổi đích sau validation.
- Xử lý lại toàn bộ kiểm tra khi retry hoặc resolve lại.

Không được tắt certificate validation chỉ để kết nối trực tiếp đến IP đã pin. TLS vẫn cần xác minh certificate theo hostname dự kiến.

### 5. Kiểm soát redirect

Tắt automatic redirect nếu không cần. Nếu use case cần redirect:

1. Đọc Location từ response.
2. Parse URL mới bằng cùng parser.
3. Kiểm tra scheme, hostname và port.
4. Phân giải DNS và kiểm tra mọi IP.
5. Áp dụng egress policy và giới hạn số hop.
6. Không chuyển credential hoặc header nhạy cảm sang origin khác.
7. Dừng khi redirect vượt policy hoặc tạo vòng lặp.

Không coi redirect đến một URL public là an toàn nếu chưa kiểm tra destination cuối cùng. Redirect có thể thay đổi scheme, host, port và network zone.

## Mẫu thiết kế URL fetcher an toàn

Fetcher nên là một thành phần dùng chung, được review và kiểm thử, thay vì để từng feature tự gọi HTTP client. Mọi chức năng tải URL cần dùng cùng policy.

~~~text
function fetchApprovedResource(inputUrl, flowContext):
    parsed = strictParse(inputUrl)
    require(parsed.scheme in allowedSchemes)
    require(parsed.hostname is present)
    require(parsed.port in allowedPorts)
    require(parsed.userInfo is absent)
    require(hostMatchesApprovedPolicy(parsed.hostname, flowContext))

    addresses = resolveAllAAndAAAA(parsed.hostname)
    require(addresses is not empty)
    require(all(address is allowedPublicAddress(address) for address in addresses))

    connectionTarget = pinVerifiedAddress(addresses, policy)
    response = httpClient.request(
        url = parsed,
        connectTo = connectionTarget,
        followRedirects = false,
        timeout = boundedTimeout,
        maxResponseBytes = boundedSize,
        tlsHostnameVerification = parsed.hostname
    )

    require(peerAddress(response) matches connectionTarget)
    require(response.status is allowedStatus)
    return validateAndStoreResponse(response, flowContext)
~~~

Đây là pseudocode mô tả các thuộc tính cần có, không phải implementation dùng trực tiếp. Cách pin IP, giữ SNI, xác minh peer và xử lý proxy phụ thuộc HTTP client/runtime. Cần dùng thư viện có hỗ trợ rõ ràng và kiểm thử hành vi thực tế.

### Kiểm soát bổ sung trong fetcher

- Timeout riêng cho DNS, connect, TLS, header và body.
- Giới hạn response bytes, decompression ratio và thời gian xử lý.
- Giới hạn số redirect, retry và concurrent fetch.
- Từ chối response có content type hoặc file type ngoài allowlist.
- Không forward cookie, bearer token hoặc client authorization header.
- Không tự động dùng proxy environment nếu chưa kiểm soát policy.
- Không cho caller chọn method tùy ý nếu chỉ cần GET.
- Không cho caller sửa Host, Authorization hoặc proxy header.
- Ghi destination logical name, resolved IP, policy decision và result.
- Xử lý an toàn response lỗi, compression bomb và nội dung parser độc hại.

## Network egress là lớp phòng thủ quan trọng

Application validation có thể có lỗi hoặc bị bypass. Network egress control tạo thêm một boundary độc lập để giới hạn nơi workload có thể kết nối.

Các biện pháp:

- Mặc định deny outbound và chỉ mở destination cần thiết.
- Dùng egress proxy hoặc gateway có policy tập trung.
- Chặn truy cập từ workload thông thường đến metadata, control plane và management network nếu không cần.
- Tách network zone cho worker tải URL khỏi service có quyền dữ liệu nhạy cảm.
- Dùng DNS resolver được quản lý và logging.
- Giới hạn destination theo FQDN/IP/port phù hợp với platform.
- Theo dõi flow log, DNS query, proxy decision và TLS peer.
- Không dùng một egress allowlist rộng cho mọi workload.

Egress policy cần xét CNAME, CDN, IP thay đổi và yêu cầu availability. Allowlist chỉ theo IP có thể dễ lỗi khi vendor thay đổi hạ tầng; allowlist chỉ theo domain có thể không đủ nếu resolver hoặc proxy không được kiểm soát. Kết hợp application policy, DNS control và network enforcement.

## Bảo vệ cloud metadata và workload identity

Cloud metadata service có thể cung cấp thông tin instance hoặc credential cho workload. Nếu SSRF cho phép truy cập metadata endpoint, tác động phụ thuộc provider, cấu hình metadata service, loại token và quyền gắn với workload.

Kiểm soát:

- Tắt metadata access nếu workload không cần.
- Bắt buộc phiên bản metadata có session/token protection khi nền tảng hỗ trợ.
- Từ chối metadata request từ workload không cần quyền.
- Dùng network policy, host firewall hoặc proxy để giới hạn link-local access.
- Giảm quyền IAM của instance/workload xuống đúng resource và action.
- Ưu tiên workload identity ngắn hạn, scope hẹp và có thể revoke.
- Không gắn quyền quản trị rộng vào instance profile hoặc service account dùng chung.
- Theo dõi metadata access bất thường và API call sau khi credential được cấp.
- Tách workload xử lý URL không tin cậy khỏi workload có quyền dữ liệu hoặc control plane.

Metadata token protection không phải giải pháp duy nhất. Nếu attacker điều khiển được request từ process có quyền lấy token, hoặc ứng dụng có thể chuyển tiếp header cần thiết, path vẫn cần được xem xét. Defense in depth gồm SSRF-safe fetcher, egress isolation, metadata hardening và least privilege.

## Blind SSRF và out-of-band evidence

Blind SSRF không trả response trực tiếp, nên việc xác minh cần nguồn telemetry khác. Không nên dựa duy nhất vào thời gian phản hồi vì latency có thể thay đổi do DNS, retry, queue hoặc tải hệ thống.

Evidence có thể gồm:

- Egress proxy log và network flow.
- DNS resolver log.
- Service mesh outbound telemetry.
- Job status, retry event và worker trace.
- Destination test endpoint do đội kiểm thử kiểm soát.
- Cloud audit event hoặc metadata access event.

Khi kiểm thử, dùng endpoint do tổ chức sở hữu hoặc môi trường sandbox. Gắn correlation ID riêng cho request thử nghiệm và chỉ quan sát metadata cần thiết. Không dùng callback đến hệ thống của bên thứ ba không được phê duyệt hoặc thử truy cập metadata production.

## SSRF qua file, document và parser

Một số chức năng không có tham số URL trực tiếp nhưng vẫn có thể tạo outbound request:

- HTML renderer tải ảnh, CSS, font hoặc script tham chiếu ngoài.
- PDF generator truy xuất URL được nhúng trong HTML.
- XML parser tải external entity hoặc schema.
- Image processor đọc remote resource.
- Office/document converter xử lý liên kết ngoài.
- Markdown renderer tải remote image.
- Archive hoặc package processor truy cập external reference.

Kiểm soát:

- Tắt external resource loading mặc định.
- Tắt XML external entity và remote schema resolution nếu không cần.
- Dùng sandbox riêng cho renderer/converter.
- Chặn network egress của parser/worker.
- Giới hạn file size, recursion, decompression và execution time.
- Không chạy plugin hoặc script không tin cậy trong cùng process có quyền mạng.
- Kiểm tra cả URL trong metadata, CSS, document relationship và embedded content.

## Xử lý response và side effect

SSRF không chỉ là đọc nội dung. Request đến dịch vụ nội bộ có thể kích hoạt hành động nếu endpoint đó tin tưởng network location hoặc cho phép method không phù hợp.

Biện pháp:

- Chỉ dùng method cần thiết, thường là GET cho fetch nội dung.
- Không cho caller tự chọn method hoặc header nhạy cảm.
- Không chuyển tiếp cookie, authorization header hoặc client certificate.
- Không cho phép body tùy ý nếu chức năng không cần.
- Giới hạn response size, content type và parser.
- Không hiển thị raw internal response cho người dùng.
- Không lưu response vào nơi public hoặc chia sẻ cross-tenant.
- Xử lý status code và error message mà không tiết lộ topology nội bộ.
- Dùng idempotency và side-effect protection cho workflow có thể retry.

Một endpoint nội bộ có thể được thiết kế để chỉ cho phép GET nhưng vẫn trả dữ liệu nhạy cảm. Vì vậy, phương pháp chính vẫn là ngăn workload không cần thiết kết nối đến endpoint đó và giảm quyền của service identity.

## Logging, detection và response

Fetcher cần log đủ để điều tra destination mà không ghi payload hoặc secret.

Metadata hữu ích:

- Actor/service identity khởi tạo fetch.
- Flow ID, request ID, job ID và correlation ID.
- URL đã canonicalize hoặc logical destination reference.
- Hostname, resolved IP và port sau khi redaction phù hợp.
- Scheme, redirect count và policy version.
- DNS result, TLS peer identity và connection outcome.
- Egress decision, HTTP status, response bytes và duration.
- Retry attempt, timeout, validation failure và worker version.

Không log credential trong URL, query parameter nhạy cảm, authorization header, cookie hoặc body. Với URL có token trong query, cần redact trước khi ghi.

### Tín hiệu đáng chú ý

- Workload bất ngờ truy cập loopback, private, link-local hoặc management range.
- DNS query mới từ worker vốn chỉ cần gọi một số domain cố định.
- Redirect đến hostname hoặc IP không nằm trong allowlist.
- Một service tạo nhiều kết nối đến nhiều port hoặc scheme lạ.
- Request đến metadata service từ workload không cần metadata.
- Response lớn hoặc timeout lặp lại từ destination nội bộ.
- Egress tăng đột biến sau khi một endpoint nhận URL mới.
- Worker retry liên tục với destination không hợp lệ.
- Service identity gọi API nhạy cảm ngay sau hoạt động fetch bất thường.

### Xử lý sự cố

1. Xác định endpoint, actor, workload, thời gian và flow liên quan.
2. Lưu application log, DNS, proxy, network và cloud audit evidence.
3. Xác định destination, resolved IP, redirect chain và peer identity.
4. Kiểm tra metadata access, token issuance và API call sau request.
5. Xác định dữ liệu/credential có thể bị đọc hoặc hành động có thể đã được kích hoạt.
6. Chặn destination hoặc tạm dừng fetcher theo incident process.
7. Revoke credential hoặc giảm quyền workload nếu có dấu hiệu lộ.
8. Xác định các bản sao, job retry và side effect đã xảy ra.
9. Vá validation, egress và workload isolation.
10. Kiểm thử lại bằng destination sandbox và lưu evidence sau khắc phục.

Không xóa log hoặc rotate mọi secret một cách mù quáng trước khi xác định scope; bảo toàn evidence và phối hợp với incident owner để thu hồi đúng credential bị ảnh hưởng.

## Thiết kế SSRF inventory

Mỗi chức năng có khả năng tạo outbound request từ dữ liệu không tin cậy cần được ghi nhận.

| Trường | Nội dung |
|---|---|
| Fetcher ID | Định danh chức năng/client |
| Owner | Team chịu trách nhiệm |
| Entry point | API, upload, webhook, queue, renderer hoặc job |
| Input source | URL, hostname, file reference hoặc redirect |
| Caller types | User, tenant admin, partner hoặc service |
| Allowed schemes | Scheme được cho phép |
| Allowed hosts | Exact host/domain allowlist và owner |
| Allowed ports | Port được phê duyệt |
| DNS policy | Resolver, A/AAAA/CNAME validation và pinning |
| Redirect policy | Disabled hoặc số hop và revalidation |
| Network zone | Vị trí workload và egress path |
| Identity | Service account, role và credential scope |
| Metadata protection | Metadata access policy và workload isolation |
| Response handling | Size, type, timeout, parser và storage |
| Logging | Correlation, destination, policy decision và redaction |
| Tests | Parser, DNS rebinding, redirect, IPv4/IPv6 và egress tests |
| Owner/review | Last verified, change trigger và exception |

Không lưu URL chứa token hoặc secret nguyên văn trong inventory. Dùng logical destination reference và giữ allowlist có version, owner, approval và expiry.

## Quy trình khám phá và đánh giá SSRF

### 1. Tìm mọi nơi backend tạo request

Liệt kê URL fetcher, webhook, preview, crawler, PDF/image renderer, import, XML parser, remote schema, worker và integration. Tìm cả request phát sinh từ dữ liệu được lưu hoặc xử lý bất đồng bộ.

### 2. Truy vết nguồn dữ liệu không tin cậy

Xác định field, file, message, redirect hoặc config nào có thể ảnh hưởng destination, scheme, port, method, header và body. Ghi rõ dữ liệu có thể được thay đổi bởi user, tenant admin, partner hoặc upstream service.

### 3. Xác minh URL parser và destination policy

Kiểm tra scheme, hostname, user info, port, canonicalization, IP literal, IPv4/IPv6, CNAME, A/AAAA, private/link-local và metadata ranges. Xác minh parser của validator giống parser/connection behavior của client.

### 4. Kiểm tra DNS, redirect và proxy

Xác định resolver, DNS pinning, peer IP verification, automatic redirect, proxy environment và retry. Kiểm tra mỗi redirect có được validate lại và proxy có thể thay đổi destination hay không.

### 5. Đánh giá network và identity impact

Xác minh workload route, egress rule, metadata access, service identity, IAM permission, internal service reachability và quyền của endpoint đích. Không suy luận tác động chỉ từ việc server có thể mở TCP connection.

### 6. Đánh giá response và side effect

Kiểm tra response visibility, parser, file storage, request method, header forwarding, body, timeout, response size và retry. Xác định liệu request có thể kích hoạt thay đổi trạng thái ở destination hay không.

### 7. Kiểm thử có phạm vi

Dùng DNS/HTTP endpoint sandbox do tổ chức kiểm soát. Kiểm tra scheme ngoài allowlist, hostname không được phép, địa chỉ private/link-local, IPv6, nhiều DNS answer, DNS rebinding simulation, redirect, proxy, timeout, response lớn và worker retry. Không truy cập metadata hoặc service production ngoài scope.

### 8. Ghi nhận, khắc phục và xác minh

Ghi fetcher, source, destination policy, DNS, redirect, egress, identity, evidence và owner. Sửa validation, network boundary và privilege; xác minh lại bằng test và runtime telemetry. Review khi thêm host, partner, parser, worker hoặc cloud identity.

## Ví dụ: chức năng tạo preview cho URL

Một ứng dụng cho phép người dùng dán URL để tạo preview. Backend tải HTML, lấy title và ảnh đại diện. Ban đầu, HTTP client tự theo redirect và chạy trong subnet có route đến nhiều service nội bộ.

Rủi ro:

- URL do user điều khiển.
- Redirect tự động có thể đổi destination.
- DNS có thể thay đổi giữa lúc kiểm tra và kết nối.
- Worker có route đến internal service.
- HTTP client có thể dùng proxy environment ngoài dự kiến.
- Parser HTML có thể tiếp tục tải image, CSS hoặc resource khác.

Thiết kế khắc phục:

1. Chỉ cho phép HTTPS và destination nằm trong allowlist phù hợp với chức năng.
2. Parse URL bằng thư viện chuẩn, canonicalize hostname và từ chối user info.
3. Resolve A/AAAA/CNAME, kiểm tra mọi IP và pin địa chỉ đã xác minh.
4. Tắt redirect hoặc validate từng hop với cùng policy.
5. Tách preview worker khỏi subnet và identity có quyền dữ liệu.
6. Chặn egress đến private, link-local, metadata và management range.
7. Tắt external resource loading trong HTML parser.
8. Giới hạn timeout, response size, content type và concurrency.
9. Không forward cookie/token hoặc header từ người dùng.
10. Log logical destination, peer IP, policy decision và correlation ID.

Kiểm thử bằng domain sandbox và redirect chain giả lập. Xác minh DNS rebinding không thể khiến kết nối dùng IP chưa được kiểm tra, đồng thời bảo đảm TLS hostname verification vẫn bật.

## Ưu tiên rủi ro SSRF

| Mức | Dấu hiệu | Hành động |
|---|---|---|
| Khẩn cấp | Có bằng chứng fetcher truy cập metadata/internal admin hoặc credential bị lộ và dùng được | Cô lập fetcher, chặn egress, điều tra identity và revoke credential liên quan |
| Cao | URL user-controlled, redirect/DNS không được kiểm soát, workload có quyền hoặc route rộng | Giới hạn destination, sửa resolver/redirect policy, tách workload và giảm quyền |
| Trung bình | Allowlist có nhưng parser, IPv6, proxy hoặc async worker chưa được xác minh | Bổ sung test, peer verification và inventory |
| Thấp | Destination cố định, egress hẹp, parser an toàn và control được kiểm thử | Duy trì review và theo dõi thay đổi |

Ưu tiên còn phụ thuộc dữ liệu mà workload có thể truy cập, khả năng quan sát response, quyền service identity và tác động của request đến destination. Một blind SSRF vẫn có thể quan trọng nếu nó kích hoạt side effect hoặc chạm tới endpoint nhạy cảm.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử cần chứng minh cả validation ở ứng dụng và network boundary:

- Scheme ngoài allowlist bị từ chối.
- Hostname ngoài allowlist bị từ chối.
- User information và URL format mơ hồ bị từ chối.
- IPv4, IPv6, IPv4-mapped IPv6 và IP literal được xử lý nhất quán.
- DNS trả nhiều địa chỉ có một địa chỉ không được phép thì request bị chặn.
- CNAME chain được kiểm tra đến địa chỉ cuối.
- DNS rebinding không đổi peer IP sau validation.
- Redirect bị tắt hoặc mỗi hop được xác minh lại.
- TLS certificate vẫn được xác minh theo hostname.
- Proxy environment không thể thay đổi destination ngoài policy.
- Metadata, loopback, private, link-local và management range không reachable từ fetcher.
- HTTP method, header và body bị giới hạn theo chức năng.
- Response size, timeout, redirect count và retry được giới hạn.
- Parser không tự tải external resource.
- Async worker dùng cùng policy và identity hẹp.
- Log ghi destination/policy decision nhưng không chứa secret hoặc payload nhạy cảm.
- Alert được tạo khi có outbound request bất thường.

Thực hiện trong sandbox hoặc theo phạm vi kiểm thử được phê duyệt. Không dùng URL thử nghiệm để truy cập metadata service, internal admin endpoint hoặc dữ liệu production.

## Duy trì kiểm soát SSRF theo vòng đời

Review lại khi:

- Thêm chức năng URL preview, import, webhook hoặc remote fetch.
- Thêm hostname, vendor, partner hoặc region vào allowlist.
- Thay HTTP client, DNS resolver, proxy hoặc TLS stack.
- Thay redirect, retry, cache hoặc connection pooling behavior.
- Thêm IPv6 hoặc thay network routing.
- Thay worker, container, serverless function hoặc subnet.
- Thay workload identity, IAM role hoặc metadata policy.
- Thêm HTML/XML/document/image parser.
- Thay response storage, retention hoặc sharing.
- Có alert egress bất thường hoặc incident liên quan SSRF.

Theo dõi số fetcher có owner, tỷ lệ destination allowlisted, số lần policy deny, DNS/redirect validation failure, metadata access attempt, egress anomaly và thời gian xử lý finding. Không mở rộng allowlist chỉ để dập alert; cần xác minh business purpose và owner.

## Những nhầm lẫn thường gặp

- **Chỉ cần chặn địa chỉ metadata nổi tiếng.** SSRF có thể nhắm đến internal service, IPv6, proxy hoặc endpoint khác.
- **Regex URL là đủ.** Parser khác nhau, encoding và DNS có thể tạo chênh lệch giữa validation và connection.
- **Hostname thuộc domain tin cậy nên mọi IP đều an toàn.** DNS có thể trả private/link-local address hoặc thay đổi theo thời gian.
- **Kiểm tra DNS một lần nhưng HTTP client resolve lại là an toàn.** Đây là khoảng trống TOCTOU có thể dẫn đến DNS rebinding.
- **URL ban đầu public thì redirect cũng an toàn.** Mỗi redirect phải được kiểm tra lại.
- **HTTPS ngăn SSRF.** TLS bảo vệ kết nối; nó không xác minh destination có được phép truy cập hay không.
- **Blind SSRF không có tác động.** Request vẫn có thể tạo side effect hoặc truy cập tài nguyên nội bộ.
- **Chặn response body là đủ.** Timing, status, callback và side effect vẫn có thể tiết lộ hoặc gây ảnh hưởng.
- **MFA bảo vệ được metadata service.** Workload identity và network path cần control riêng.
- **WAF sửa được SSRF gốc.** WAF hỗ trợ lọc request nhưng không thay thế URL validation và egress control.
- **Allowlist domain là đủ nếu workload có quyền rộng.** Cần giảm network reachability và service privilege.
- **Một validator dùng ở API là đủ cho worker.** Mọi entry point và asynchronous consumer phải áp dụng cùng policy.

## Tự kiểm tra

1. SSRF là gì và vì sao request từ server có thể nguy hiểm hơn request từ browser?
2. Phân biệt SSRF có response, blind SSRF, stored và second-order SSRF.
3. Vì sao phải kiểm tra cả A, AAAA và CNAME?
4. DNS rebinding tạo ra khoảng trống nào giữa validation và connection?
5. Tại sao phải validate từng redirect?
6. URL fetcher cần giới hạn scheme, host, port, method và response như thế nào?
7. Network egress và workload identity bổ sung cho URL validation ra sao?
8. Vì sao blind SSRF vẫn có thể gây side effect?
9. Những nguồn evidence nào giúp xác minh một SSRF attempt?
10. Làm thế nào kiểm thử SSRF an toàn trong sandbox?

## Kết luận

SSRF xảy ra khi dữ liệu không tin cậy khiến backend tạo request đến destination ngoài phạm vi dự kiến. Tác động phụ thuộc vào network reachability, identity của workload, response và side effect tại đích. Bảo vệ cần kiểm soát URL bằng parser chuẩn, allowlist scheme/host/port, xác minh toàn bộ DNS answer, pin địa chỉ kết nối, kiểm tra redirect, giới hạn HTTP behavior và bảo vệ response. Kết hợp egress deny-by-default, workload isolation, metadata hardening, least privilege, logging và kiểm thử sandbox giúp ngăn một chức năng fetch URL trở thành cầu nối vào mạng nội bộ.
