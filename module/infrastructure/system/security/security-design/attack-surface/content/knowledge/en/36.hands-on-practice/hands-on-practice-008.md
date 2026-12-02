# Đánh giá SSRF surface

## Mục tiêu thực hành

Sau bài thực hành này, người học có thể:

- Giải thích Server-Side Request Forgery (SSRF) và vì sao chức năng gửi request từ server tạo thêm attack surface.
- Tìm các điểm nhận URL hoặc tham số có thể điều khiển đích kết nối trong ứng dụng và dịch vụ nền.
- Lập bản đồ source, sink, trust boundary, network egress và tài nguyên có thể tiếp cận.
- Đánh giá rủi ro từ redirect, DNS resolution, IPv4/IPv6, parser khác biệt, giao thức và xử lý response.
- Xác minh SSRF an toàn bằng mock endpoint và hệ thống thử nghiệm được cấp phép.
- Đề xuất kiểm soát ở ứng dụng, network, cloud metadata, identity và monitoring.

## 1. Tình huống thực hành

Một nền tảng thương mại điện tử cho phép người dùng nhập URL ảnh sản phẩm để backend tải ảnh, chuẩn hóa kích thước rồi lưu vào object storage. Một chức năng khác tạo PDF từ URL, còn dịch vụ hỗ trợ có tính năng xem trước liên kết. Nhóm phát triển cho rằng các chức năng này chỉ tải nội dung web công khai.

Trong review kiến trúc, nhóm an ninh phát hiện backend chạy trong private subnet, có quyền truy cập database, object storage, secret manager và cloud metadata endpoint. Bộ tải URL tự động theo redirect, chấp nhận nhiều scheme và không giới hạn địa chỉ đích. Dịch vụ preview còn có thể truy cập từ worker nội bộ.

Nhóm cần xác định các chức năng nào tạo SSRF surface, tài nguyên nào có thể bị tiếp cận từ tiến trình tải URL, và những kiểm soát nào cần được kiểm chứng. Bài thực hành tập trung vào lập bản đồ và đánh giá phòng thủ, sử dụng mock endpoint và môi trường thử nghiệm.

## 2. SSRF là gì?

Server-Side Request Forgery (SSRF) là tình huống ứng dụng bị khiến gửi request từ phía server tới một đích do người gọi tác động hoặc lựa chọn. Request có thể đi qua mạng, danh tính và quyền của server đang thực hiện nó.

SSRF xuất hiện khi ứng dụng nhận URL, hostname, địa chỉ IP hoặc tham số định tuyến từ nguồn không đáng tin rồi dùng chúng để kết nối mà không kiểm soát đầy đủ đích đến. Kẻ tấn công có thể lợi dụng vị trí mạng của server để tiếp cận dịch vụ mà máy khách bên ngoài không thể kết nối trực tiếp.

SSRF không chỉ là việc đọc URL. Một request có thể:

- Gửi dữ liệu tới một endpoint bên ngoài.
- Gọi dịch vụ nội bộ hoặc management API.
- Tiếp cận metadata service của cloud.
- Kích hoạt hành động qua webhook hoặc API có quyền của workload.
- Tạo request tới một dịch vụ khác với phương thức, header hoặc body do ứng dụng kiểm soát.
- Làm lộ trạng thái, nội dung response, thời gian phản hồi hoặc tín hiệu kết nối.

Mức độ tác động phụ thuộc vào nguồn điều khiển URL, khả năng kết nối của server, danh tính mà server sử dụng, quyền của dịch vụ đích và dữ liệu được trả về hoặc gửi đi.

## 3. SSRF surface: tìm source và sink

Để đánh giá SSRF, xác định **source** (dữ liệu có thể ảnh hưởng tới đích request) và **sink** (thành phần thực hiện kết nối). Sau đó lần theo dữ liệu qua parser, queue, worker, proxy và thư viện HTTP.

### 3.1. Source thường gặp

- URL ảnh, avatar, logo hoặc tài liệu do người dùng nhập.
- Chức năng import dữ liệu từ URL hoặc tải file từ nguồn bên ngoài.
- Trình tạo PDF, screenshot, thumbnail, video preview hoặc tài liệu.
- Link unfurl, rich preview, metadata extraction hoặc crawler.
- Webhook tester, URL health check, integration setup hoặc callback validation.
- Chức năng proxy, fetch, mirror, translation hoặc download service.
- Tham số redirect, callback URL, image URL hoặc feed URL.
- URL nằm trong file cấu hình, manifest, message queue hoặc job do người dùng khởi tạo.
- Nội dung được lưu trước đó rồi worker xử lý sau (second-order SSRF).

### 3.2. Sink thường gặp

- HTTP client, URL fetcher, browser automation hoặc headless browser.
- Image/PDF/media processing library có khả năng tải remote resource.
- XML parser, document converter hoặc package manager có thể tải external entity/resource.
- Webhook dispatcher, health checker, integration connector hoặc proxy service.
- Worker, scheduled job hoặc serverless function thực hiện outbound request.
- SDK của cloud hoặc dịch vụ bên thứ ba sử dụng endpoint do cấu hình ảnh hưởng.

### 3.3. Các đường dữ liệu cần vẽ

Ví dụ một luồng tải ảnh:

```mermaid
flowchart LR
    U[Người dùng] -->|imageUrl| API[API tiếp nhận ảnh]
    API --> V[Kiểm tra URL và policy]
    V --> Q[Queue xử lý ảnh]
    Q --> W[Worker tải ảnh]
    W --> E[DNS / Network egress]
    E --> D[Đích HTTP/HTTPS]
    W --> P[Image processor]
    P --> S[(Object storage)]
    W --> L[Audit log]
```

Sơ đồ thực tế cần bổ sung DNS resolver, proxy, firewall, route, workload identity, secret, redirect handler, nơi lưu response và hệ thống quan sát. Nếu URL được xử lý qua queue, source và sink có thể nằm ở hai service khác nhau; cần truy vết correlation ID để không bỏ sót.

## 4. Chức năng nào cần được kiểm kê?

| Chức năng | Dữ liệu điều khiển đích | Thành phần cần kiểm tra |
|---|---|---|
| Tải ảnh từ URL | URL ảnh, hostname, port | HTTP client, image decoder, redirect handler |
| Tạo PDF từ URL | URL trang hoặc resource nhúng | Headless browser, renderer, CSS/image/font fetcher |
| Preview liên kết | URL bài viết hoặc trang web | Link unfurl service, metadata extractor |
| Import từ URL | URL file, feed hoặc manifest | Downloader, archive processor, parser |
| Webhook | Callback URL hoặc endpoint đối tác | Dispatcher, retry worker, signing/authentication |
| Health check | Hostname/URL kiểm tra | Scheduler, probe service, monitoring agent |
| Proxy/fetch API | URL và một số header/method | Proxy handler, URL parser, network policy |
| Document conversion | External resource trong tài liệu | XML/HTML parser, converter, font/image loader |
| Integration setup | Base URL hoặc endpoint tùy chỉnh | Connector, OAuth callback, service SDK |
| Scheduled job | URL được lưu trong cấu hình hoặc record | Job scheduler, worker, secret và egress policy |

Không chỉ kiểm tra endpoint công khai. Một request có thể được tạo từ tác vụ nền, event consumer, plugin hoặc thao tác quản trị. Tìm mọi nơi server chủ động kết nối tới địa chỉ do người dùng, đối tác hoặc dữ liệu nhập vào ảnh hưởng.

## 5. Xác định tài nguyên có thể tiếp cận

SSRF trở nên nghiêm trọng khi tiến trình tải URL có thể kết nối tới vùng mạng hoặc dịch vụ có quyền cao. Lập danh sách đích theo từng môi trường:

- Internet công cộng và domain của đối tác.
- Private subnet, service nội bộ, database, cache và message broker.
- VPN, peering, transit gateway, service mesh và Kubernetes service network.
- Loopback, localhost, link-local và địa chỉ gắn với host/container.
- Cloud metadata service và API điều khiển tài nguyên.
- Management plane như Kubernetes API, CI/CD, secret manager và dashboard vận hành.
- Dịch vụ nội bộ chỉ có thể truy cập từ một workload hoặc security group cụ thể.

Vẽ đường đi từ worker tới từng vùng, ghi DNS resolver, route, proxy, egress firewall, security group, NetworkPolicy và danh tính được dùng. Một private IP không nhất thiết có thể truy cập từ mọi worker; ngược lại, một worker có quyền rộng có thể đi qua nhiều trust boundary.

### 5.1. Cloud metadata và workload identity

Một số nền tảng cloud cung cấp metadata endpoint để workload lấy thông tin môi trường hoặc credential gắn với instance. Nếu một SSRF có thể gọi metadata endpoint và đọc response, tác động phụ thuộc cấu hình metadata, cơ chế token, quyền IAM và phạm vi credential được cấp.

Đánh giá cần xác minh:

- Workload có cần truy cập metadata service không?
- Có thể tắt hoặc giới hạn metadata access cho workload không cần dùng không?
- Cơ chế bắt buộc token hoặc phiên metadata có được bật không?
- Credential được cấp có scope tối thiểu, audience và thời hạn phù hợp không?
- Có giới hạn hop, network namespace hoặc đường truy cập từ container không?
- Audit log có ghi nhận việc sử dụng danh tính và API cloud sau đó không?

Không kiểm thử bằng cách đọc credential thật từ metadata service. Dùng mock metadata endpoint hoặc môi trường kiểm thử với danh tính không có quyền nhạy cảm; xác minh cấu hình bằng cloud policy và log được cấp phép.

### 5.2. IPv4, IPv6 và địa chỉ đặc biệt

Policy đích phải xét cả IPv4 và IPv6. Một bộ lọc chỉ kiểm tra IPv4 có thể bỏ qua IPv6, IPv4-mapped IPv6 hoặc cách biểu diễn địa chỉ không chuẩn. Cần dùng thư viện IP chuẩn để parse và phân loại địa chỉ; tránh tự viết regex để nhận diện private address.

Đánh giá các nhóm địa chỉ không nên được truy cập từ một URL do người dùng điều khiển, tùy kiến trúc:

- Loopback và localhost.
- Private IPv4 ranges.
- Link-local IPv4/IPv6.
- Unique local IPv6 và địa chỉ nội bộ tương đương.
- Multicast, unspecified, reserved và broadcast.
- IPv4-mapped IPv6 và các dạng biểu diễn địa chỉ tương đương.
- Dải mạng metadata hoặc control plane do nền tảng sử dụng.

Danh sách dải địa chỉ cần được quản lý bằng thư viện và policy cập nhật. Không dựa vào một danh sách tĩnh thiếu IPv6 hoặc dải đặc thù của nền tảng.

## 6. Các biến thể SSRF và đường vòng phổ biến

### 6.1. Direct SSRF và blind SSRF

**Direct SSRF** xảy ra khi ứng dụng trả nội dung response hoặc thông tin đích về cho người gọi. **Blind SSRF** xảy ra khi ứng dụng gửi request nhưng không trả nội dung response trực tiếp; tín hiệu có thể chỉ xuất hiện qua thời gian, log, callback hoặc side effect.

Không có response body không đồng nghĩa không có SSRF. Với blind SSRF, cần kiểm tra log outbound, DNS query, callback từ hệ thống thử nghiệm do tổ chức kiểm soát và trạng thái xử lý của worker.

### 6.2. Redirect

Một URL public có thể trả redirect tới một địa chỉ khác. Nếu ứng dụng chỉ kiểm tra URL ban đầu rồi tự động theo redirect, request tiếp theo có thể vượt qua policy.

Kiểm soát cần xem xét:

- Tắt tự động follow redirect khi không cần.
- Nếu cho phép redirect, kiểm tra lại từng đích sau mỗi bước.
- Giới hạn số lần redirect và số lần đổi scheme/host/port.
- Không chuyển tiếp Authorization, Cookie hoặc header nhạy cảm sang host khác.
- Kiểm tra lại DNS và IP của mỗi đích mới.

### 6.3. DNS rebinding và thay đổi kết quả phân giải

Hostname có thể phân giải thành một IP khi validation diễn ra rồi trả về IP khác khi client kết nối. Nếu ứng dụng kiểm tra DNS một lần nhưng thư viện HTTP tự phân giải lại, policy có thể bị vượt qua.

Thiết kế cần kiểm tra kết quả phân giải ngay trước khi kết nối và bảo đảm kết nối thực tế tới địa chỉ đã được kiểm tra. Khi có nhiều A/AAAA record, đánh giá tất cả theo policy; từ chối nếu có địa chỉ không được phép. Cần giữ đúng hostname cho TLS certificate validation và SNI trong khi kiểm soát địa chỉ kết nối, theo cơ chế được thư viện HTTP hỗ trợ.

### 6.4. Parser và canonicalization khác biệt

Các thư viện có thể hiểu URL khác nhau về userinfo, port, dấu chấm, encoding, IPv6 literal, scheme hoặc ký tự phân cách. Một lớp validation và một HTTP client khác parser có thể tạo ra kết quả không nhất quán.

Biện pháp:

- Dùng một URL parser chuẩn và một policy module thống nhất.
- Chỉ chấp nhận scheme cần thiết, thường là HTTP/HTTPS.
- Chuẩn hóa hostname bằng thư viện phù hợp và so sánh chính xác theo policy.
- Parse port rõ ràng; chỉ cho phép port cần thiết.
- Từ chối userinfo, control character, hostname mơ hồ và định dạng không hỗ trợ.
- Không tự giải mã/encode nhiều lần hoặc dùng regex đơn giản để quyết định host.

### 6.5. Scheme và giao thức ngoài HTTP

Một số thư viện hỗ trợ scheme hoặc protocol handler ngoài HTTP/HTTPS. Nếu chức năng chỉ cần tải trang web, không nên cho phép các scheme không cần thiết như file, FTP, gopher hoặc handler đặc thù khác. Tắt protocol không sử dụng ở thư viện và runtime.

### 6.6. Second-order SSRF

URL có thể được lưu trong database, message, ticket hoặc cấu hình rồi được worker xử lý sau. Endpoint tiếp nhận ban đầu có thể không thực hiện request nên kiểm tra tại API layer chưa đủ.

Theo dõi provenance của URL qua queue và storage. Worker phải áp dụng lại policy trước khi kết nối, kể cả khi dữ liệu đã được ghi bởi một chức năng khác hoặc do quản trị viên tạo.

## 7. Đánh giá URL validation và allowlist

### 7.1. Ưu tiên allowlist đích

Nếu chức năng chỉ cần tải từ một số host đối tác, dùng allowlist hostname chính xác và port cần thiết. Allowlist nên gắn với tenant hoặc integration cụ thể nếu mỗi khách hàng có endpoint riêng.

Không dùng kiểm tra chuỗi kiểu “URL chứa `trusted.example`” vì hostname khác có thể chứa chuỗi đó. Không chấp nhận wildcard rộng nếu nghiệp vụ không cần. Với subdomain được phép, xác định ranh giới domain bằng parser và quy tắc DNS rõ ràng.

### 7.2. Kiểm tra trước khi kết nối

Một policy kiểm tra đích nên thực hiện:

1. Parse URL bằng thư viện chuẩn.
2. Xác nhận scheme thuộc allowlist.
3. Xác nhận hostname hợp lệ và không có userinfo hoặc phần mơ hồ.
4. Xác nhận port thuộc danh sách cho phép.
5. Kiểm tra hostname theo allowlist hoặc chính sách tên miền.
6. Resolve toàn bộ A/AAAA record và phân loại từng IP.
7. Từ chối địa chỉ loopback, private, link-local, metadata, multicast, reserved hoặc dải bị cấm theo policy.
8. Kết nối tới địa chỉ đã xác minh; kiểm tra địa chỉ peer thực tế nếu thư viện hỗ trợ.
9. Giữ TLS certificate validation và hostname verification.
10. Kiểm tra lại từng redirect và giới hạn số lần chuyển hướng.

Đây là các bước logic. Cách triển khai phụ thuộc HTTP client và network stack. Không tách validation khỏi kết nối nếu không thể bảo đảm đích được kiểm tra chính là đích được kết nối.

### 7.3. Pseudocode kiểm soát

```text
function fetchExternalResource(rawUrl, actor):
    parsed = strictUrlParser(rawUrl)
    require(parsed.scheme in ["https"])
    require(parsed.userInfo is empty)
    require(parsed.port in approvedPorts)
    require(hostAllowedForFeature(parsed.host, actor))

    addresses = resolveAllAAndAAAA(parsed.host)
    require(addresses is not empty)
    require(all(addresses, isAllowedPublicDestination))

    response = httpClient.request(
        url = parsed,
        connectTo = validatedAddresses(addresses),
        redirects = disabled,
        timeout = boundedTimeout,
        maxBytes = responseSizeLimit,
        forwardCredentials = false
    )

    require(response.peerAddress in addresses)
    require(response.contentType in allowedContentTypes)
    return storeValidatedContent(response.body)
```

Pseudocode chỉ mô tả nguyên tắc. `validatedAddresses`, peer verification, TLS hostname verification và xử lý redirect cần được hiện thực bằng API được thư viện hỗ trợ. Nếu không thể ràng buộc kết nối với địa chỉ đã kiểm tra, hãy dùng egress proxy có policy và không dựa vào validation ở ứng dụng đơn lẻ.

### 7.4. Kiểm soát response

Ngay cả khi đích được phép, response vẫn có thể gây rủi ro. Giới hạn:

- Kích thước response và kích thước sau giải nén.
- Thời gian kết nối, thời gian đọc và tổng thời gian xử lý.
- Số redirect, số lần retry và số request đồng thời.
- Content type và định dạng thực tế của file.
- Số pixel, số trang, độ sâu archive và tài nguyên phụ được renderer tải.
- Header và cookie được giữ lại; không chuyển credential từ request gốc sang đích khác.
- Nội dung trả về cho người dùng; không tiết lộ response nội bộ hoặc header hạ tầng.

## 8. Kiểm soát ở network và cloud

Kiểm soát ứng dụng cần được hỗ trợ bởi network egress policy. Đặt worker tải URL trong subnet hoặc workload zone riêng, không có đường trực tiếp tới management plane, database hoặc metadata nếu chức năng không cần.

Các biện pháp cần xem xét:

- Egress proxy bắt buộc, có allowlist host/port và logging.
- Firewall/security group chỉ cho phép đích cần thiết.
- NetworkPolicy hoặc service mesh egress policy cho workload.
- Chặn truy cập tới loopback, link-local, private network và metadata theo kiến trúc.
- Tách worker xử lý URL khỏi workload có quyền cao.
- Dùng workload identity có scope tối thiểu và không gắn secret không cần thiết.
- Giới hạn metadata access và yêu cầu cơ chế token của nền tảng.
- Tách môi trường production, staging và sandbox.
- Bảo đảm DNS resolver và proxy không thể bị client tùy ý thay đổi.

Không cho rằng chặn một IP metadata là đủ. Có thể tồn tại nhiều địa chỉ, endpoint, IPv6 path hoặc proxy route. Dùng tài liệu nền tảng và policy tập trung để xác định toàn bộ đường metadata/control plane.

## 9. Kiểm thử SSRF an toàn

### 9.1. Chuẩn bị môi trường

Kiểm thử trong môi trường staging hoặc lab được cấp phép, với:

- Một mock HTTP endpoint do nhóm kiểm soát để ghi nhận request đến.
- Một mock endpoint đại diện cho vùng bị cấm, không kết nối tới dịch vụ nội bộ thật.
- DNS zone thử nghiệm có thể thay đổi A/AAAA record có kiểm soát.
- Tài khoản kiểm thử không có quyền production.
- Log của ứng dụng, DNS, proxy và firewall.
- Giới hạn thời gian, số request và điều kiện dừng.

Không dùng cloud metadata endpoint thật, database production, Kubernetes API production hoặc IP nội bộ không thuộc phạm vi để xác minh SSRF.

### 9.2. Ma trận kiểm thử

| Ca kiểm thử | Đầu vào trong lab | Kết quả mong đợi |
|---|---|---|
| Host allowlisted | URL tới mock host hợp lệ | Request thành công theo giới hạn |
| Host không allowlisted | URL tới mock host ngoài allowlist | Bị từ chối trước khi kết nối |
| Scheme không hỗ trợ | Scheme ngoài HTTP/HTTPS | Bị từ chối ở bước parse |
| Port không cho phép | Port không nằm trong policy | Bị từ chối |
| Private destination giả lập | DNS lab trả địa chỉ thuộc dải bị cấm trong môi trường cô lập | Không có kết nối tới địa chỉ bị cấm |
| IPv6 | AAAA record trong lab | Áp dụng cùng policy như IPv4 |
| Nhiều DNS record | Một record được phép, một record bị cấm | Từ chối theo policy toàn bộ kết quả |
| Redirect | Mock host redirect sang mock destination bị cấm | Redirect bị chặn sau khi kiểm tra lại đích |
| DNS thay đổi | Record đổi giữa thời điểm validation và kết nối trong lab | Kết nối vẫn bị ràng buộc với địa chỉ đã xác minh hoặc bị từ chối |
| Response lớn | Mock endpoint trả body vượt giới hạn | Dừng tải, giải phóng tài nguyên và ghi log |
| Timeout | Mock endpoint phản hồi chậm | Hết thời gian theo cấu hình, không giữ worker vô hạn |
| Second-order | URL lưu trong job rồi worker xử lý | Worker thực hiện cùng policy trước khi kết nối |
| Header/cookie | Request có thông tin xác thực giả lập | Không chuyển credential sang host khác |

### 9.3. Bằng chứng cần thu thập

- Request ID, actor, feature và worker xử lý.
- URL đã chuẩn hóa ở dạng đã che dữ liệu nhạy cảm.
- Kết quả policy: allow/deny và lý do tổng quát.
- DNS answer đã kiểm tra, loại địa chỉ và thời điểm.
- Địa chỉ peer thực tế hoặc log của egress proxy.
- Redirect count, scheme, port, timeout và byte count.
- Kết quả mock endpoint và trạng thái side effect.
- Không ghi token, cookie, secret hoặc response body nhạy cảm.

## 10. Giám sát và phát hiện SSRF

Theo dõi request outbound từ worker và service có chức năng fetch. Cảnh báo khi:

- Một workload bắt đầu kết nối tới private, loopback, link-local hoặc metadata range.
- Egress tới port hoặc protocol không nằm trong baseline.
- Hostname đích mới xuất hiện hoặc tần suất request tăng đột biến.
- Một worker tạo nhiều DNS query, redirect hoặc lỗi kết nối bất thường.
- Có request từ dịch vụ xử lý URL tới management plane hoặc data plane không liên quan.
- Response size, timeout, retry hoặc concurrency tăng bất thường.
- Một tenant liên tục yêu cầu fetch tới nhiều hostname khác nhau.

Log nên có actor, tenant, feature, destination hostname đã chuẩn hóa, resolved IP đã được phân loại, policy decision, request ID và thời gian. Giảm thiểu dữ liệu URL nếu query string có thể chứa token hoặc thông tin cá nhân.

Kết hợp log ứng dụng với DNS, proxy, firewall, cloud flow log và audit log. Một request có thể bị chặn ở network trước khi ứng dụng nhận được response; chỉ nhìn HTTP error có thể không giải thích được nguyên nhân.

## 11. Đánh giá rủi ro và ưu tiên

| Mức độ | Điều kiện tham khảo | Hướng xử lý |
|---|---|---|
| Nghiêm trọng | SSRF có thể tiếp cận metadata/management plane và có bằng chứng lấy được credential hoặc thực hiện hành động đặc quyền | Kích hoạt ứng phó sự cố, cô lập worker, thu hồi credential và truy vết quyền/dữ liệu |
| Cao | URL do người dùng điều khiển có thể tới private service, database, admin API hoặc endpoint chứa dữ liệu nhạy cảm | Chặn đường egress, sửa validation và network policy, retest toàn bộ source/sink |
| Trung bình | Có thể gọi đích public tùy ý, theo redirect hoặc tải response không giới hạn | Dùng allowlist, giới hạn scheme/port/redirect/size/timeout và monitoring |
| Thấp | Chức năng fetch bị giới hạn nhưng inventory, logging hoặc owner chưa đầy đủ | Hoàn thiện tài liệu, log, owner và kiểm thử hồi quy |

Đánh giá theo khả năng tiếp cận thực tế, quyền của worker, độ nhạy cảm của đích, khả năng đọc response hoặc tạo side effect và độ tin cậy của bằng chứng. Không kết luận tác động chỉ từ việc URL được chấp nhận nếu chưa xác minh kết nối và quyền.

## 12. Ví dụ review kiến trúc

Nhóm rà soát ba chức năng:

| Chức năng | Hiện trạng | Phát hiện | Hướng khắc phục |
|---|---|---|---|
| Tải ảnh | Chấp nhận URL bất kỳ, tự theo redirect, worker cùng subnet với API | SSRF surface rộng; redirect và egress chưa giới hạn | Tách worker, allowlist theo nhu cầu, kiểm tra DNS/IP/redirect, egress proxy và giới hạn response |
| Tạo PDF | Headless browser tải CSS, font và ảnh từ URL trong HTML | Resource phụ có thể tạo request ngoài URL gốc | Chạy browser sandbox, chặn network mặc định, proxy có policy và giới hạn resource phụ |
| Preview liên kết | Chỉ trả title/description, không trả body nhưng worker có outbound rộng | Blind SSRF vẫn có thể tạo kết nối tới vùng nội bộ | Egress deny-by-default, mock-based test, log DNS/proxy và chặn private/metadata |

Sau khi sửa, nhóm cần kiểm tra cả API tiếp nhận, worker, browser renderer, retry job và các đường gọi nội bộ. Nếu chỉ thêm validation ở controller nhưng worker vẫn nhận URL từ queue mà không kiểm tra, second-order SSRF vẫn còn.

## 13. Checklist đánh giá SSRF surface

- [ ] Inventory mọi chức năng nhận URL, hostname, IP hoặc tham số định tuyến.
- [ ] Tìm cả source đồng bộ, queue, scheduled job và second-order input.
- [ ] Xác định HTTP client, browser, parser, converter và worker thực hiện kết nối.
- [ ] Vẽ đường mạng tới Internet, private subnet, metadata, management plane và data plane.
- [ ] Ghi workload identity, secret, role và quyền cloud của tiến trình.
- [ ] Dùng URL parser chuẩn; giới hạn scheme, hostname và port.
- [ ] Ưu tiên allowlist hostname chính xác khi nghiệp vụ cho phép.
- [ ] Kiểm tra tất cả A/AAAA record và địa chỉ peer thực tế.
- [ ] Kiểm tra lại từng redirect; không chuyển credential sang host khác.
- [ ] Xử lý DNS rebinding và parser/canonicalization khác biệt.
- [ ] Giới hạn response size, content type, timeout, retry và concurrency.
- [ ] Chặn egress tới vùng nội bộ/metadata không cần thiết bằng network policy.
- [ ] Tách worker fetch khỏi workload có quyền cao.
- [ ] Kiểm thử bằng mock endpoint và danh tính lab không có quyền nhạy cảm.
- [ ] Thu thập log ứng dụng, DNS, proxy, firewall và cloud flow.
- [ ] Retest cả source, sink, worker, redirect và second-order path.

## 14. Những sai lầm cần tránh

**Chỉ kiểm tra URL ban đầu.** Redirect hoặc DNS thay đổi có thể đưa request tới đích khác. Kiểm tra từng bước và ràng buộc kết nối với IP đã xác minh.

**Chỉ chặn một vài chuỗi IP bằng regex.** IPv6, biểu diễn IP khác nhau và parser khác biệt có thể tạo đường vòng. Dùng parser chuẩn và thư viện phân loại địa chỉ.

**Cho rằng blind SSRF không nguy hiểm.** Request vẫn có thể chạm dịch vụ nội bộ hoặc tạo side effect dù response không trả về người dùng.

**Chỉ bảo vệ API đầu vào.** Worker, queue, browser renderer hoặc job định kỳ có thể thực hiện request sau đó. Policy phải được áp dụng tại sink.

**Dựa hoàn toàn vào allowlist ở ứng dụng.** Network egress rộng vẫn làm tăng tác động khi validation bị lỗi. Kết hợp application policy với egress control.

**Dùng worker có quyền cloud quá rộng.** SSRF có thể tận dụng quyền của workload. Tách worker và giảm quyền IAM/secret xuống mức cần thiết.

**Kiểm thử trên metadata hoặc production thật.** Việc đó có thể làm lộ credential hoặc tác động hệ thống. Dùng mock endpoint, lab và danh tính không có quyền nhạy cảm.

## 15. Tự kiểm tra

1. Source và sink trong một SSRF flow là gì? Vì sao cần truy vết qua queue?
2. Vì sao một dịch vụ internal có thể trở thành đích của request từ Internet thông qua SSRF?
3. Blind SSRF khác direct SSRF như thế nào và cần loại bằng chứng nào để xác minh?
4. Vì sao cần kiểm tra cả A và AAAA record cũng như từng redirect?
5. DNS rebinding có thể làm validation và kết nối thực tế khác nhau ra sao?
6. Những kiểm soát nào cần áp dụng cho worker tải URL ngoài URL validation?
7. Làm thế nào để kiểm thử SSRF mà không truy cập metadata hoặc dịch vụ production thật?

## Kết luận

Đánh giá SSRF surface bắt đầu bằng việc tìm mọi chức năng khiến server tạo request từ URL hoặc dữ liệu định tuyến có thể bị điều khiển. Cần lần theo source tới sink, xác định mạng và danh tính của worker, kiểm tra redirect, DNS, IPv4/IPv6, parser, response và tác vụ bất đồng bộ. Allowlist, validation nhất quán, egress control, worker ít quyền, giới hạn response và kiểm thử bằng mock endpoint giúp giảm khả năng một chức năng fetch trở thành đường vào private network hoặc cloud management plane.
