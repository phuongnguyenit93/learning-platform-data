# Load balancer

Load balancer là thành phần phân phối kết nối hoặc request đến nhiều backend để duy trì khả năng sẵn sàng, mở rộng năng lực và kiểm soát lưu lượng. Nó có thể hoạt động ở tầng mạng (Layer 4), tầng ứng dụng (Layer 7), hoặc kết hợp nhiều lớp. Trong kiến trúc hiện đại, load balancer thường là điểm tiếp xúc Internet, điểm kết thúc TLS, reverse proxy, cổng định tuyến dịch vụ hoặc thành phần quản lý traffic giữa các vùng mạng.

Trong quản lý network attack surface, load balancer là một ranh giới tin cậy quan trọng. Cấu hình listener, routing rule, TLS, header forwarding, health check, access control và control plane có thể quyết định request nào được nhận, backend nào được tiếp cận và danh tính client được truyền đến ứng dụng ra sao. Sai cấu hình có thể làm lộ backend nội bộ, bỏ qua kiểm soát ở gateway, tạo request smuggling/desynchronization, làm sai lệch IP nguồn, cho phép truy cập management interface hoặc khiến lưu lượng nhạy cảm đi qua đường không được bảo vệ.

Mục tiêu là kiểm kê mọi load balancer và listener, xác định luồng request cùng trust boundary, quản lý cấu hình theo nguyên tắc least privilege, bảo vệ control plane, xác minh TLS và proxy behavior, giới hạn backend exposure, giám sát thay đổi và kiểm thử có phạm vi. Inventory cần gắn từng listener/rule với hostname, protocol, certificate, backend, owner, môi trường, network policy, health check và bằng chứng xác minh.

## 1. Load balancer là gì?

Load balancer nhận kết nối hoặc request ở một địa chỉ đại diện rồi phân phối đến một hoặc nhiều backend. Backend có thể là web server, API service, container, VM, database proxy, ingress controller hoặc dịch vụ trong mạng nội bộ.

Các mục tiêu phổ biến:

- **Availability:** chuyển traffic khỏi backend không khỏe và hỗ trợ nhiều instance.
- **Scalability:** phân phối tải đến nhiều backend hoặc nhiều vùng.
- **Traffic management:** định tuyến theo host, path, header, protocol, weight hoặc rule.
- **TLS termination:** giải mã TLS ở edge hoặc tại proxy để xử lý request.
- **Policy enforcement:** áp dụng access control, rate limit, WAF, logging hoặc mTLS.
- **Service abstraction:** cung cấp một endpoint ổn định dù backend thay đổi.

Load balancer có thể là thiết bị vật lý, appliance ảo, dịch vụ cloud, reverse proxy phần mềm, Kubernetes ingress/gateway hoặc service mesh gateway. Tên sản phẩm khác nhau nhưng các câu hỏi bảo mật cốt lõi vẫn là: ai có thể gửi traffic, traffic được phân phối đến đâu, proxy tin dữ liệu nào, ai được sửa cấu hình và backend có thể bị truy cập theo đường khác hay không.

## 2. Load balancer nằm ở đâu trong network attack surface?

Load balancer thường nằm giữa các vùng tin cậy và có thể trở thành điểm vào chung của nhiều ứng dụng.

| Vị trí | Ví dụ | Nội dung cần rà soát |
|---|---|---|
| Internet edge | Public application load balancer | Listener, TLS, WAF, host/path rules, backend exposure |
| Internal application tier | Internal load balancer giữa các service | Network reachability, identity, mTLS, authorization |
| API gateway tier | Reverse proxy trước API services | Header normalization, auth policy, routing và rate limit |
| Kubernetes ingress | Ingress controller hoặc Gateway API | Class/controller, annotations, namespace isolation, service exposure |
| Service mesh gateway | East-west hoặc north-south traffic | Workload identity, mTLS, authorization policy |
| Database/protocol proxy | TCP proxy trước database hoặc message broker | Source restrictions, protocol handling, authentication |
| Global traffic manager | DNS-based hoặc anycast traffic distribution | Health policy, failover, geo rules và control plane |
| Management plane | Admin API, console, metrics và stats endpoint | Authentication, network isolation và privileged access |

Một ứng dụng có thể đi qua DNS/global traffic manager, CDN, edge load balancer, WAF, internal load balancer và ingress controller trước khi đến backend. Mỗi hop có thể sửa header, kết thúc TLS hoặc thay đổi cách request được phân tích. Cần lập bản đồ toàn tuyến thay vì chỉ kiểm tra thiết bị đầu tiên nhìn thấy từ Internet.

## 3. Các loại load balancer: Layer 4 và Layer 7

### Layer 4

Layer 4 load balancer phân phối kết nối dựa trên thông tin tầng transport như địa chỉ IP, port và protocol TCP/UDP. Nó thường không cần hiểu nội dung HTTP. Một số giải pháp thực hiện NAT hoặc proxy TCP; cách giữ kết nối client và backend khác nhau theo chế độ triển khai.

Đặc điểm bảo mật:

- Có thể chuyển tiếp nhiều giao thức ngoài HTTP.
- Không nhất thiết nhìn thấy URL, cookie hoặc header ứng dụng.
- Chính sách HTTP như path routing, header validation hoặc WAF thường phải thực hiện ở lớp khác.
- Cần kiểm tra source IP preservation, SNAT, connection tracking và network ACL.
- Có thể làm lộ TCP service hoặc port backend nếu listener và target group quá rộng.

### Layer 7

Layer 7 load balancer hiểu giao thức ứng dụng như HTTP/HTTPS và có thể định tuyến theo host, path, header, method hoặc cookie. Nó thường có thể kết thúc TLS, thêm header, kiểm tra request và áp dụng policy.

Đặc điểm bảo mật:

- Có khả năng kiểm soát routing và HTTP metadata chi tiết hơn.
- Có thể trở thành điểm xử lý request parsing, normalization và protocol translation.
- Cần quản lý rủi ro request smuggling/desynchronization giữa các proxy/backend.
- Có thể ghi log URL/header; cần tránh lưu credential và dữ liệu nhạy cảm.
- Nếu backend tin header do load balancer thêm, phải xác minh chỉ traffic từ proxy đáng tin mới được phép đến backend.

| Tiêu chí | Layer 4 | Layer 7 |
|---|---|---|
| Thông tin định tuyến | IP, port, protocol, connection | Host, path, method, header, cookie và HTTP metadata |
| HTTP inspection | Thường không | Có |
| TLS termination | Có thể tùy sản phẩm/chế độ | Thường có ở reverse proxy |
| WAF/rule ứng dụng | Cần lớp bổ sung | Có thể tích hợp hoặc phối hợp |
| Rủi ro đặc thù | Port exposure, source IP/NAT, connection state | Header trust, parser discrepancy, routing bypass, request desync |

Không có loại nào tự động an toàn hơn. Chọn theo nhu cầu giao thức và threat model; sau đó giới hạn listener, backend và quyền quản trị tương ứng.

## 4. Luồng traffic và trust boundary

Khi phân tích load balancer, hãy theo dõi request từ client đến backend và cả luồng quản trị cấu hình.

```mermaid
flowchart LR
    C[Client / Internet] --> D[DNS / Global Traffic Manager]
    D --> E[CDN / WAF]
    E --> L[Edge Load Balancer]
    L --> I[Internal Load Balancer / Ingress]
    I --> B[Application Backend]
    B --> S[(Data Services)]
    A[Admin / CI-CD Identity] --> M[Load Balancer Control Plane]
    M --> L
    L -. health checks .-> H[Backend Health Endpoint]
```

Các ranh giới cần ghi nhận:

- **Client-to-edge:** client kiểm soát request, TLS negotiation, host và một số header.
- **Edge-to-proxy:** CDN/WAF có thể terminate TLS, chuẩn hóa request hoặc thêm header.
- **Proxy-to-backend:** proxy có thể dùng kết nối TLS riêng, identity riêng hoặc mạng nội bộ.
- **Health-check-to-backend:** health checker gửi request định kỳ và có thể truy cập endpoint đặc biệt.
- **Control-plane-to-data-plane:** cấu hình được đẩy xuống listener, target group và routing rule.
- **Operator/CI-to-control-plane:** danh tính có quyền thay đổi traffic hoặc certificate.

Không mặc định mạng nội bộ là đáng tin. Nếu backend nhận request trực tiếp từ client hoặc từ một workload không được phép, các kiểm soát tại load balancer có thể bị bỏ qua.

## 5. Listener, protocol và port exposure

Listener xác định địa chỉ, port và protocol mà load balancer nhận kết nối. Một listener không cần thiết có thể mở rộng attack surface, nhất là khi listener nội bộ vô tình gắn vào interface public hoặc chấp nhận protocol không được quản lý.

Rà soát:

- Có listener nào đang lắng nghe port hoặc protocol không cần thiết không?
- Listener có bind đúng public/internal address và subnet không?
- Có listener TCP/UDP wildcard được mở rộng quá mức không?
- Có HTTP listener chỉ để redirect sang HTTPS hay vẫn phục vụ nội dung?
- Có listener admin, stats, metrics hoặc debug trên interface public không?
- Có port cũ hoặc listener không còn backend/owner không?
- Security group, firewall hoặc network ACL có giới hạn nguồn phù hợp không?
- IPv4 và IPv6 có cùng policy hay một phía bị bỏ sót?

Tạo inventory theo listener, không chỉ theo tên load balancer. Một load balancer duy nhất có thể có nhiều listener với mức độ phơi lộ và chính sách khác nhau.

## 6. Routing rule và nguy cơ backend exposure

Routing rule có thể phân phối request theo hostname, path, method, header, query, cookie hoặc trọng số. Rule quá rộng hoặc thứ tự ưu tiên không rõ có thể đưa request đến backend sai, bỏ qua policy hoặc vô tình công khai service nội bộ.

Các điểm cần kiểm tra:

- Hostname và path pattern có cụ thể theo nhu cầu không?
- Có wildcard host/path rộng hơn dự kiến không?
- Rule có thứ tự ưu tiên rõ và không bị rule tổng quát che khuất không?
- Default action khi không match có từ chối an toàn không?
- Route admin/internal có yêu cầu source network hoặc identity phù hợp không?
- Backend target có thuộc đúng service, environment và tenant không?
- Có route cũ, test, debug hoặc staging còn hoạt động không?
- Có thể truy cập backend trực tiếp ngoài load balancer không?
- Path normalization giữa proxy và backend có thống nhất không?

Không dùng việc route chỉ có tên khó đoán làm biện pháp bảo vệ. Các route nhạy cảm cần authentication, authorization và network control ở backend phù hợp. Nếu load balancer áp dụng WAF hoặc access policy, hãy kiểm tra đường truy cập trực tiếp đến backend không thể bỏ qua lớp đó.

## 7. TLS termination và mã hóa giữa các hop

TLS có thể kết thúc tại load balancer rồi traffic đi đến backend bằng HTTP hoặc TLS riêng. Cấu hình này ảnh hưởng đến tính bảo mật và tính toàn vẹn của dữ liệu trên từng đoạn đường.

Các mô hình:

- **TLS passthrough:** load balancer chuyển tiếp kết nối mã hóa; backend xử lý TLS.
- **TLS termination:** load balancer giải mã TLS và xử lý HTTP.
- **TLS re-encryption:** load balancer giải mã ở edge rồi tạo kết nối TLS mới đến backend.
- **mTLS:** client và/hoặc proxy/backend xác minh certificate của cả hai phía theo thiết kế.

Rà soát:

- TLS version và cipher suite có đáp ứng baseline hiện hành không?
- Certificate đúng hostname, còn hạn và được quản lý rotation không?
- Private key có được lưu trong secret/certificate manager phù hợp không?
- Backend hop có chứa dữ liệu nhạy cảm không và có cần TLS/mTLS không?
- Load balancer có xác minh certificate backend thay vì bỏ qua validation không?
- Có listener HTTP phục vụ nội dung nhạy cảm hoặc nhận credential không?
- SNI và Host có được kiểm tra nhất quán không?
- TLS policy có đồng bộ giữa IPv4/IPv6, listener và vùng triển khai không?

Không mặc định rằng traffic giữa các subnet riêng tư có thể đi plaintext. Xác định threat model, quyền truy cập mạng và mức nhạy cảm; với traffic cần bảo mật end-to-end, dùng TLS đến backend và xác minh certificate đúng cách.

## 8. Certificate và private key lifecycle

Load balancer có thể giữ certificate cho nhiều hostname hoặc ứng dụng. Quản lý certificate yếu có thể dẫn đến outage, sử dụng certificate sai host hoặc lộ private key.

Biện pháp:

- Dùng certificate từ CA và quy trình cấp phát được phê duyệt.
- Gắn certificate với hostname/listener cụ thể; tránh wildcard rộng nếu không cần.
- Lưu private key trong hệ thống quản lý key/certificate được bảo vệ.
- Giới hạn ai có quyền đọc, thay thế hoặc export private key.
- Tự động gia hạn và giám sát ngày hết hạn.
- Thu hồi và thay certificate khi có dấu hiệu lộ key.
- Ghi audit event khi certificate hoặc TLS policy thay đổi.
- Kiểm tra SNI/default certificate để tránh trả nhầm certificate.
- Xóa certificate không còn được listener sử dụng theo quy trình.

Certificate rotation cần được kiểm thử trước khi triển khai diện rộng. Một certificate hết hạn hoặc binding sai có thể gây outage; một certificate dùng sai hostname có thể làm lộ thông tin hoặc làm yếu xác thực server.

## 9. Proxy headers và source IP trust

Reverse proxy thường thêm hoặc chuyển tiếp header để backend biết địa chỉ client, protocol, host và thông tin request ban đầu. Các header phổ biến có thể gồm Forwarded, X-Forwarded-For, X-Forwarded-Proto và X-Forwarded-Host.

Những header này là dữ liệu có thể bị client giả mạo nếu proxy không loại bỏ giá trị do client gửi và tự ghi lại theo cấu hình tin cậy. Nếu backend tin một header không được xác thực, attacker có thể làm sai lệch log, vượt qua IP allowlist, tạo URL/redirect sai hoặc tác động đến logic bảo mật.

Nguyên tắc:

- Chỉ tin proxy header từ các proxy hop được định danh và giới hạn bằng network policy.
- Edge proxy loại bỏ hoặc chuẩn hóa giá trị header do client tự gửi trước khi thêm thông tin đáng tin cậy.
- Xác định rõ chuỗi proxy và số hop; parse header theo chuẩn thay vì lấy giá trị đầu/cuối tùy tiện.
- Backend không được tin X-Forwarded-* từ kết nối trực tiếp không qua proxy được phép.
- Không dùng forwarded IP làm yếu tố duy nhất cho authentication hoặc authorization.
- Ghi lại client IP theo logic đã xác minh, giữ thông tin proxy hop để điều tra.
- Chuẩn hóa Host và scheme từ nguồn tin cậy; không tạo password reset link hoặc absolute URL từ header tùy ý.

Nếu có nhiều CDN/proxy, hãy xác định hop nào được phép thêm header và hop nào có trách nhiệm xóa giá trị không đáng tin. Một danh sách proxy tin cậy quá rộng có thể làm hỏng toàn bộ giả định.

## 10. Host header, SNI và routing consistency

HTTP Host (hoặc :authority trong HTTP/2) và TLS SNI có thể ảnh hưởng đến virtual host, certificate và routing. Nếu các lớp không xác minh nhất quán, request có thể được xử lý theo hostname khác với hostname đã xác thực ở TLS.

Rà soát:

- Listener có allowlist hostname được phục vụ không?
- SNI có tương thích với certificate được chọn không?
- Host/:authority có được kiểm tra và normalize không?
- Default virtual host có từ chối host không nhận diện không?
- Backend có tin Host/X-Forwarded-Host để tạo absolute URL không?
- Có route dựa trên wildcard host đưa traffic sang backend nhạy cảm không?
- Redirect, canonical URL và password reset link có dùng hostname cấu hình cố định không?
- Có sự khác biệt giữa HTTP/1.1 Host, HTTP/2 :authority và proxy metadata không?

Không dùng Host header tùy ý để quyết định origin tin cậy hoặc tạo liên kết bảo mật. Dùng danh sách domain được cấu hình và kiểm tra ở edge lẫn ứng dụng.

## 11. Request smuggling và HTTP desynchronization

Request smuggling/desynchronization có thể xảy ra khi hai thành phần trên cùng đường truyền diễn giải ranh giới request khác nhau. Ví dụ, proxy và backend không thống nhất cách xử lý Content-Length, Transfer-Encoding, header trùng lặp hoặc protocol translation. Trong một số kiến trúc, điều này có thể làm request bị ghép, tách hoặc định tuyến sai.

Load balancer/reverse proxy có vai trò quan trọng vì nó thường parse HTTP ở một phía rồi tạo request mới hoặc chuyển tiếp bytes đến backend.

Các điểm cần rà soát:

- Proxy và backend có phiên bản được hỗ trợ và bản vá phù hợp không?
- Duplicate/conflicting framing header được từ chối hoặc chuẩn hóa nhất quán không?
- Parser có xử lý bất thường với whitespace, casing, line ending hoặc header folding không?
- HTTP/2-to-HTTP/1.1 translation có được cập nhật và kiểm thử không?
- Proxy có tái sử dụng connection đến backend theo cách an toàn không?
- Backend có thể nhận bytes không được proxy hiểu giống nhau không?
- Error handling có đóng connection khi framing không hợp lệ không?

Biện pháp:

- Dùng proxy và backend được cập nhật, cấu hình theo khuyến nghị của nhà cung cấp.
- Từ chối request có framing mâu thuẫn hoặc header không hợp lệ.
- Chuẩn hóa request tại một điểm tin cậy và tránh chuyển tiếp raw ambiguity.
- Đồng bộ protocol policy giữa edge và backend.
- Kiểm thử bằng test suite chuyên dụng trong staging/lab được phê duyệt.
- Theo dõi bất thường về response queue, request timeout và backend connection reuse.

Không thực hiện payload desync trên hệ thống production hoặc dịch vụ không thuộc phạm vi. Các kiểm tra parser discrepancy cần môi trường thử nghiệm và backend có thể quan sát, khôi phục.

## 12. Health check và failover behavior

Health check xác định backend có đủ điều kiện nhận traffic hay không. Nếu health check quá yếu, sai endpoint hoặc không đại diện cho khả năng phục vụ thực tế, load balancer có thể gửi traffic đến backend lỗi hoặc loại bỏ backend tốt.

Rà soát:

- Health endpoint có chỉ kiểm tra trạng thái cần thiết, không lộ thông tin nhạy cảm không?
- Endpoint có thể truy cập công khai ngoài load balancer không?
- Health check dùng HTTP, HTTPS hay TCP; có xác minh certificate khi dùng TLS không?
- Interval, timeout, threshold và unhealthy recovery có phù hợp không?
- Health checker có gửi header hoặc credential nào không?
- Backend có thể bị đánh dấu healthy do chỉ trả mã thành công dù dependency quan trọng đang lỗi không?
- Có nguy cơ health check tạo tải hoặc bị lạm dụng không?
- Failover có đưa traffic đến vùng hoặc backend không được phê duyệt không?

Health check nên kiểm tra đủ để đánh giá readiness nhưng không trở thành endpoint debug. Không trả version, environment variables, database details hoặc thông tin nội bộ không cần thiết. Nếu endpoint cần authentication, dùng cơ chế phù hợp với sản phẩm và không nhúng secret dễ lộ vào cấu hình/log.

## 13. Session affinity và state management

Session affinity (sticky session) cố gắng gửi các request của cùng client đến cùng backend trong một khoảng thời gian. Nó có thể cần cho ứng dụng lưu session ở local memory, nhưng cũng tạo phụ thuộc vào backend cụ thể.

Rủi ro và câu hỏi:

- Cookie affinity có được ký hoặc bảo vệ tính toàn vẹn không?
- Client có thể sửa cookie để tác động lựa chọn backend không?
- Affinity có làm giảm khả năng phân phối tải hoặc tạo hotspot không?
- Khi backend unhealthy, session có được chuyển an toàn không?
- Session state có nằm ở shared store thay vì local process không?
- Cookie affinity có thuộc tính Secure, HttpOnly và SameSite phù hợp không?
- Có thể lộ định danh backend hoặc topology qua cookie không?

Không dùng affinity như cơ chế authorization. Backend phải xác minh session/token và quyền trên mỗi request. Nếu có thể, dùng shared session store hoặc stateless session design được kiểm soát để giảm phụ thuộc vào một backend.

## 14. WAF, rate limiting và traffic policy

Một số load balancer tích hợp WAF hoặc policy traffic. Đây là lớp bảo vệ bổ sung, không thay thế kiểm tra đầu vào và authorization trong ứng dụng.

Rà soát:

- WAF có gắn với đúng listener, hostname và route không?
- Có route hoặc listener bypass WAF không?
- Rule exception có quá rộng hoặc không còn owner không?
- Rate limit có theo client identity, account, route hoặc resource phù hợp không?
- Khi xác định client IP, proxy chain có được tin cậy không?
- Policy có khác nhau giữa IPv4 và IPv6 hoặc các vùng không?
- Logging có đủ để điều tra mà không lưu credential hoặc body nhạy cảm không?
- Chế độ fail-open/fail-closed khi WAF lỗi có được phê duyệt không?

Rate limit chỉ theo IP có thể ảnh hưởng người dùng sau NAT hoặc bị né qua nhiều địa chỉ. Chọn dimension phù hợp với rủi ro nghiệp vụ, kết hợp giới hạn account/session/API key khi có thể và bảo đảm backend cũng có giới hạn bảo vệ.

## 15. Backend exposure và network segmentation

Một load balancer không tạo ra ranh giới bảo mật nếu backend vẫn có thể được truy cập trực tiếp từ Internet hoặc từ các subnet không liên quan.

Kiểm tra:

- Backend chỉ nhận traffic từ load balancer/proxy được phép hay không?
- Security group/firewall/network policy có giới hạn source và port không?
- Có public IP hoặc public listener trên backend không cần thiết không?
- Có route từ mạng người dùng, build agent hoặc workload không tin cậy đến backend không?
- Backend có xác thực và authorization riêng hay chỉ tin rằng request đã qua load balancer?
- Health check, admin port và debug port có bị mở rộng không?
- Network segmentation có được duy trì giữa production, staging và development không?
- Có đường IPv6 hoặc alternate DNS làm lộ backend không?

Áp dụng defense in depth: load balancer kiểm soát ingress, network policy giới hạn kết nối backend và ứng dụng vẫn thực hiện authentication/authorization. Không dùng source IP từ proxy làm bằng chứng duy nhất về danh tính người dùng hoặc workload.

## 16. Control plane và quyền quản trị

Control plane cho phép tạo listener, thay routing rule, đổi certificate, cập nhật backend, thay health check và điều chỉnh network policy. Ai kiểm soát control plane có thể thay đổi đường đi của traffic và có khả năng chặn, chuyển hướng hoặc quan sát dữ liệu.

Kiểm soát:

- Chỉ cho phép quản trị qua identity provider và MFA theo policy.
- Dùng role tách biệt cho read-only, operator, network admin và security admin.
- Giới hạn quyền theo account, project, subscription, region hoặc resource.
- Không dùng shared admin account hoặc access key dài hạn nếu có lựa chọn identity ngắn hạn.
- Bảo vệ API/console quản trị bằng private access, VPN, bastion hoặc privileged access workflow.
- Ghi audit event cho thay đổi listener, route, target, certificate, policy và logging.
- Review định kỳ quyền IAM và service principal.
- Dùng approval/change management cho thay đổi production nhạy cảm.
- Theo dõi drift giữa cấu hình khai báo và runtime.

Không nhầm data plane public với control plane. Một load balancer cần nhận traffic Internet không có nghĩa console/API quản trị của nó cũng cần public.

## 17. Management, metrics và debug interface

Một số proxy cung cấp stats page, admin socket, metrics endpoint, health dashboard hoặc debug interface. Các interface này có thể tiết lộ hostname, backend, request rate, error, version, connection state hoặc cấu hình.

Rà soát:

- Interface quản trị có bind vào loopback/private interface không?
- Có authentication và authorization hay chỉ dựa vào mạng nội bộ?
- Có thể truy cập qua listener public hoặc route wildcard không?
- Metrics có chứa label nhạy cảm như URL đầy đủ, user ID hoặc tenant không?
- Debug mode có bị bật ở production không?
- Admin socket hoặc API có quyền sửa config không?
- Phiên bản và banner sản phẩm có bị lộ không cần thiết không?
- Có audit log cho truy cập và thay đổi không?

Chỉ expose metrics qua collector được xác thực và mạng được giới hạn. Không đặt stats endpoint sau một route public chỉ vì URL khó đoán.

## 18. Logging, observability và bảo vệ dữ liệu

Load balancer có thể nhìn thấy địa chỉ IP, host, path, header, thời gian, mã trạng thái và thông tin TLS. Log rất hữu ích cho điều tra nhưng có thể trở thành nơi lưu credential hoặc dữ liệu cá nhân.

Các sự kiện nên ghi:

- Listener và routing rule được thay đổi.
- Backend được thêm, loại bỏ hoặc đánh dấu unhealthy.
- TLS handshake, certificate selection và lỗi xác minh backend.
- Request accepted/rejected, status code, route ID và backend target.
- WAF/rate limit action và policy version.
- Health check result, failover và zone/region change.
- Admin API/console access và privileged change.
- Config drift, deployment và rollback.
- Protocol error hoặc parser anomaly.

Không ghi Authorization header, cookie, session token, API key hoặc body nhạy cảm. URL query có thể chứa token; cần redact hoặc chỉ log path template theo policy. Giới hạn quyền truy cập log, retention và export sang SIEM; bảo vệ log khỏi sửa đổi trái phép.

Metrics hữu ích:

- Request/connection rate và backend distribution.
- TLS handshake failure, certificate expiry và protocol version.
- Healthy/unhealthy target count.
- 4xx/5xx, timeout, reset và connection queue.
- WAF/rate-limit action.
- Control-plane change count và config drift.
- Backend direct-access attempt.
- Health check latency/failure.

## 19. Cloud load balancer và cấu hình theo môi trường

Cloud provider có thể cung cấp application/network/classic load balancer, gateway, global accelerator hoặc managed ingress. Dù nhà cung cấp quản lý hạ tầng vật lý, trách nhiệm cấu hình listener, certificate, backend, IAM, logging và network exposure vẫn thuộc tổ chức theo mô hình shared responsibility.

Các điểm cần rà soát:

- Load balancer được tạo ở account/project/subscription nào?
- Scheme là internet-facing hay internal?
- Subnet, security group, firewall và route table có đúng không?
- Listener, target group, backend port và health check có phù hợp không?
- Cross-zone load balancing và failover có thể đưa traffic đến vùng nào?
- Access log, connection log và audit log có được bật và lưu an toàn không?
- Certificate được lấy từ đâu và ai có quyền gắn certificate?
- Resource policy, IAM role và service-linked role có quyền tối thiểu không?
- Có load balancer orphan, test hoặc public exposure không owner không?
- Cấu hình có được quản lý bằng IaC và drift detection không?

Không suy ra bảo mật chỉ từ việc dịch vụ là managed. Cần kiểm tra cấu hình runtime và tài liệu của đúng sản phẩm/version đang dùng.

## 20. Kubernetes ingress và gateway controller

Trong Kubernetes, Ingress hoặc Gateway API thường cấu hình controller đứng trước Service và Pod. Controller có thể có quyền đọc nhiều namespace, tạo cloud load balancer hoặc sửa routing tùy implementation.

Rà soát:

- Controller nào xử lý Ingress/GatewayClass và đang chạy phiên bản nào?
- Ai có quyền tạo hoặc sửa Ingress, Gateway, HTTPRoute và annotations?
- Namespace/team có thể tạo route trỏ đến service nhạy cảm của namespace khác không?
- Có annotation cho snippet, rewrite, auth bypass hoặc custom config nào được cho phép không?
- Controller có quyền cloud/IAM rộng hơn nhu cầu không?
- Admin/metrics port của controller có bị expose không?
- TLS secret có được giới hạn namespace và quyền đọc không?
- Default backend và wildcard host có cấu hình an toàn không?
- NetworkPolicy có giới hạn Pod backend chỉ nhận traffic từ controller phù hợp không?

Annotations và custom resource có thể thay đổi hành vi proxy đáng kể. Hãy kiểm soát admission policy, RBAC và review cấu hình thay vì cho mọi team tự đặt các option tùy ý.

## 21. Cấu hình bằng mã, thay đổi và drift

Load balancer là hạ tầng có thể thay đổi nhanh qua console, API, IaC hoặc controller. Cấu hình thủ công ngoài quy trình có thể tạo drift, làm listener public hoặc thay đổi backend mà code review không phát hiện.

Biện pháp:

- Quản lý listener, rule, certificate binding, target group và security policy bằng IaC khi phù hợp.
- Review thay đổi như code; yêu cầu owner, lý do, scope và kế hoạch rollback.
- CI kiểm tra listener public, wildcard route, weak TLS, backend public và admin exposure.
- Dùng policy-as-code để từ chối cấu hình không đạt baseline.
- Phát hiện drift giữa desired state và runtime.
- Giới hạn console mutation trực tiếp; ghi nhận ngoại lệ khẩn cấp.
- Gắn tag/label owner, application, environment, data classification và expiry.
- Kiểm tra orphan resource và rule không còn được sử dụng.
- Sau deploy, xác minh listener và backend thực tế chứ không chỉ kiểm tra file IaC.

IaC giúp tái lập và review cấu hình nhưng không tự bảo đảm nội dung an toàn. Cần kiểm tra module dùng chung, provider version, state access và quyền pipeline.

## 22. Thiết kế inventory cho load balancer

Inventory cần ghi cả resource và listener/rule vì một load balancer có thể phục vụ nhiều ứng dụng và vùng tin cậy.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | LB ID, provider/resource ID, application ID | Liên kết tài sản |
| Ownership | Business owner, technical owner, platform team | Giao trách nhiệm |
| Exposure | Internet-facing/internal, IP family, region/zone | Đánh giá khả năng tiếp cận |
| Listener | Address, port, protocol, TLS policy | Xác định điểm nhận |
| Routing | Host/path/method rules, default action, priority | Xác định backend được chọn |
| Backend | Target group, service, port, subnet, direct exposure | Theo dõi đường đến ứng dụng |
| TLS | Certificate ID, expiry, SNI, backend TLS/mTLS | Quản lý mã hóa |
| Proxy trust | Forwarded header policy, trusted hops, normalization | Xác minh source metadata |
| Health | Protocol, path, interval, timeout, threshold | Đánh giá failover |
| Security | WAF, rate limit, ACL, security group, network policy | Ghi nhận kiểm soát |
| Control plane | IAM roles, admin endpoint, CI/CD identity | Bảo vệ quản trị |
| Logging | Access log, audit log, metrics, retention | Giám sát |
| Lifecycle | Active, deprecated, orphan, exception, review date | Theo dõi thay đổi |
| Evidence | Config source, scan/test date, observed_at | Truy vết và độ mới |

Ví dụ bản ghi:

```yaml
load_balancer_id: customer-edge-prod
application: customer-portal
exposure: internet_facing
region: primary-region
listeners:
  - port: 443
    protocol: HTTPS
    hostnames:
      - portal.example.test
    tls_policy: approved-modern-policy
    certificate_ref: cert-customer-portal
    routing:
      default_action: deny
      backend: customer-portal-service
    waf_policy: customer-edge-baseline
  - port: 80
    protocol: HTTP
    action: redirect_to_https
backend:
  network_scope: private
  direct_public_access: denied
  tls_to_backend: enabled
proxy_trust:
  trusted_proxy_hops: 1
  client_supplied_forwarded_headers: stripped
health_check:
  protocol: HTTPS
  path: /health/ready
  response_detail: minimal
control_plane:
  admin_access: private
  privileged_change_audit: enabled
owner: customer-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa. Không lưu private key, credential, cookie hoặc token vào inventory. Dùng reference đến certificate manager, secret manager và hệ thống IAM.

## 23. Kiểm thử load balancer có phạm vi

Kiểm thử cần xác định rõ resource, listener, hostname, backend, vùng mạng và quyền thay đổi. Ưu tiên kiểm tra cấu hình và luồng quan sát được; chỉ gửi traffic chủ động trong giới hạn đã được phê duyệt.

Kế hoạch nên ghi:

- Load balancer ID, account/project, region và environment.
- Hostname, listener, port, protocol và route nằm trong phạm vi.
- Backend target và service owner.
- IP range/source được phép và tài sản loại trừ.
- Tài khoản thử nghiệm, role và phương thức xác thực.
- Giới hạn request rate, connection count, duration và thời gian kiểm thử.
- TLS, header, health check, WAF và routing behavior cần xác minh.
- Điều kiện dừng, người liên hệ và kế hoạch rollback.
- Nơi lưu bằng chứng, log reference và config snapshot.

Các bước xác minh an toàn:

1. Đối chiếu resource inventory với cấu hình runtime và IaC.
2. Xác minh public/internal exposure, IPv4/IPv6 và listener không cần thiết.
3. Kiểm tra TLS version, certificate binding, SNI và backend TLS theo policy.
4. Gửi request hợp lệ với hostname/path trong scope để xác minh routing và default action.
5. Xác minh backend không thể truy cập trực tiếp từ nguồn ngoài phạm vi.
6. Kiểm tra proxy headers được strip/overwrite và backend chỉ tin proxy được phép.
7. Xác minh health check không lộ thông tin và failover theo thiết kế.
8. Kiểm tra admin/metrics interface chỉ có thể truy cập từ mạng và identity được phép.
9. Đối chiếu access/audit log, rate limit, WAF và alert.
10. Kiểm tra config drift và quyền IAM có thể thay đổi load balancer.
11. Sau khắc phục, lặp lại kiểm tra và cập nhật inventory.

Không thực hiện stress test, flood, protocol desynchronization payload hoặc thay đổi listener/route trên production nếu không có phê duyệt riêng và kế hoạch kiểm soát tác động. Dùng staging/lab và test harness cho request parsing, TLS downgrade hoặc failover edge case.

## 24. Khắc phục và ứng phó khi phát hiện rủi ro

Khi phát hiện listener, route hoặc control plane có cấu hình nguy hiểm, cần xác định resource, traffic path, backend và người chịu trách nhiệm trước khi thay đổi.

Quy trình xử lý:

1. Ghi nhận load balancer ID, listener, rule, backend, thời điểm và nguồn phát hiện.
2. Xác định traffic và ứng dụng bị ảnh hưởng; kiểm tra dependency và cửa sổ thay đổi.
3. Nếu exposure nghiêm trọng, áp dụng biện pháp giảm thiểu theo quy trình khẩn cấp như giới hạn source, đóng listener hoặc chặn route.
4. Xác minh backend không còn đường truy cập trực tiếp ngoài policy.
5. Sửa TLS, certificate, proxy header, routing, health check hoặc control-plane IAM theo nguyên nhân.
6. Kiểm tra log, certificate/key event, config change và network flow để đánh giá dấu hiệu lạm dụng.
7. Thu hồi credential/certificate nếu có bằng chứng bị lộ.
8. Triển khai thay đổi có rollback và xác minh data plane sau deploy.
9. Cập nhật inventory, owner, exception, alert và bằng chứng.

Không chỉ sửa edge listener nếu backend vẫn public hoặc một load balancer khác có cùng rule. Tìm cấu hình dùng chung, module IaC và các môi trường có cùng mẫu triển khai.

## 25. Sai lầm thường gặp

- **Coi load balancer là thiết bị mạng đơn giản:** bỏ qua TLS, HTTP parsing, header trust và control plane.
- **Cho rằng backend private là đủ an toàn:** bỏ qua truy cập trực tiếp từ subnet hoặc workload khác.
- **Tin X-Forwarded-For từ mọi nguồn:** cho phép client giả mạo IP hoặc vượt policy dựa trên IP.
- **Chỉ kiểm tra IPv4:** bỏ sót listener hoặc backend exposure qua IPv6.
- **Dùng wildcard host/path quá rộng:** vô tình đưa service nội bộ vào public route.
- **Default action cho phép forward:** request không match vẫn đến backend không dự kiến.
- **TLS chỉ bảo vệ edge:** dữ liệu nhạy cảm đi plaintext giữa proxy và backend mà không có đánh giá.
- **Bỏ qua certificate validation ở backend:** mã hóa có nhưng không xác minh đúng server.
- **Health check trả quá nhiều thông tin:** lộ topology, version hoặc dependency.
- **Mở stats/admin endpoint trên public interface:** lộ dữ liệu hoặc quyền quản trị.
- **WAF có mặt nhưng route bypass:** tạo cảm giác bảo vệ trong khi backend vẫn có đường trực tiếp.
- **Không kiểm tra request parsing giữa các hop:** bỏ sót request smuggling/desync.
- **Chỉ quản lý bằng console:** tạo config drift và thay đổi không được review.
- **Không ghi audit event:** khó xác định ai đã thay đổi traffic hoặc certificate.
- **Dùng sticky session như authorization:** backend vẫn cần xác minh danh tính và quyền.

## 26. Ví dụ thực hành: rà soát public application load balancer

Một portal khách hàng dùng public application load balancer ở edge, sau đó chuyển traffic đến internal service. Nhóm bảo mật rà soát listener, routing, TLS, header và backend network policy.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Listener HTTP vẫn forward request | Credential hoặc dữ liệu có thể đi qua HTTP | Chỉ redirect sang HTTPS hoặc từ chối |
| Default rule forward đến service tổng quát | Host/path không nhận diện có thể vào backend ngoài dự kiến | Dùng default deny và rule cụ thể |
| Backend public IP còn mở | Có thể bỏ qua WAF/load balancer | Gỡ public exposure, chỉ cho phép proxy source |
| Backend tin X-Forwarded-For từ client | IP log và policy có thể bị giả mạo | Edge strip header client và ghi giá trị đáng tin |
| Admin metrics cùng interface public | Lộ topology và thông tin vận hành | Chuyển sang private endpoint, yêu cầu identity |
| Log ghi toàn bộ query string | Có thể lưu token hoặc dữ liệu cá nhân | Redact và chỉ ghi path template |

Owner triển khai default deny, giới hạn listener HTTP, cấu hình TLS re-encryption, giới hạn backend security group, chuẩn hóa forwarded headers và chuyển metrics sang mạng quản trị. Nhóm xác minh từ nguồn thử nghiệm rằng backend không truy cập trực tiếp được, request host không hợp lệ bị từ chối và log không còn chứa token. Inventory được cập nhật với listener, certificate, backend, owner và policy.

Ví dụ cho thấy bảo vệ load balancer phải bao gồm cả edge, backend và control plane. Một listener có TLS không đủ nếu backend public, header trust sai hoặc admin interface bị phơi lộ.

## 27. Checklist quản lý load balancer

- [ ] Đã kiểm kê mọi load balancer, listener, hostname, port và protocol.
- [ ] Đã phân biệt internet-facing và internal exposure, gồm cả IPv4/IPv6.
- [ ] Listener không cần thiết, debug, admin và metrics đã được gỡ hoặc giới hạn.
- [ ] Routing rule cụ thể; default action từ chối request không nhận diện.
- [ ] Backend chỉ nhận traffic từ proxy/load balancer được phép.
- [ ] TLS policy, certificate, SNI và private key lifecycle được quản lý.
- [ ] Backend hop dùng TLS/mTLS khi yêu cầu bảo mật cần thiết.
- [ ] Forwarded headers được strip/overwrite tại trust boundary và backend chỉ tin proxy đã xác minh.
- [ ] Host và authority được kiểm tra nhất quán với SNI và hostname được phép.
- [ ] Request parser/proxy/backend được cập nhật và kiểm tra framing discrepancy.
- [ ] Health check tối thiểu, không lộ thông tin và failover theo policy.
- [ ] Session affinity không được dùng thay authorization.
- [ ] WAF/rate limit áp dụng đúng listener/route và có owner cho exception.
- [ ] Control plane yêu cầu MFA, least privilege và audit.
- [ ] Metrics/admin endpoint nằm trong mạng quản trị và có authentication.
- [ ] Access log không lưu token, cookie hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Cloud/Kubernetes controller, IAM và network policy được rà soát.
- [ ] IaC, policy-as-code và drift detection bao phủ cấu hình quan trọng.
- [ ] Kiểm thử có scope, rate limit, điều kiện dừng và rollback.
- [ ] Thay đổi listener, route, certificate và backend có owner cùng bằng chứng xác minh.

Load balancer là điểm kiểm soát traffic và cũng là một phần của attack surface. Khi từng listener, routing rule, trust header, TLS hop, backend, health check và control plane được kiểm kê; đồng thời cấu hình được review, giám sát và kiểm thử theo phạm vi, tổ chức có thể giảm nguy cơ lộ dịch vụ, giả mạo metadata, sai lệch request parsing và thay đổi traffic trái phép.
