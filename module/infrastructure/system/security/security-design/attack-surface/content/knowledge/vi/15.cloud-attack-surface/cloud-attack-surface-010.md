# Load balancer rule

Load balancer phân phối lưu lượng tới một hoặc nhiều backend theo cấu hình listener, frontend, target group, health check và các rule định tuyến. Trong môi trường cloud, một rule có thể quyết định request nào được chuyển tới ứng dụng, cổng nào được mở, hostname nào được chấp nhận, đường dẫn nào đi tới dịch vụ nào và TLS được kết thúc ở đâu. Một thay đổi nhỏ về thứ tự rule, điều kiện match hoặc backend target có thể làm lộ dịch vụ nội bộ, bỏ qua lớp kiểm soát, định tuyến nhầm tenant hoặc khiến lưu lượng nhạy cảm đi tới một backend không phù hợp.

**Load balancer rule** là cấu hình xác định cách load balancer xử lý kết nối hoặc request dựa trên listener, protocol, port, hostname, path, header, query, source range hoặc các điều kiện khác. Rule có thể chọn backend, thay đổi header, redirect, rewrite, từ chối request hoặc chuyển tiếp tới một dịch vụ khác. Bề mặt tấn công gồm cả data plane xử lý lưu lượng và control plane nơi người dùng hoặc automation tạo, sửa, xóa rule.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê load balancer rule giúp xác định rule nào đang công khai dịch vụ, điều kiện nào kích hoạt rule, backend nào nhận request, ai có quyền thay đổi cấu hình và log nào chứng minh hành vi thực tế. Mục tiêu là giữ routing đúng phạm vi, bảo vệ backend, giới hạn quyền cấu hình, tránh rule shadowing hoặc bypass và phát hiện thay đổi ngoài dự kiến.

## 1. Load balancer và các thành phần cấu hình

Load balancer có thể hoạt động ở layer 4 hoặc layer 7. Layer 4 thường phân phối kết nối dựa trên địa chỉ IP, protocol và port. Layer 7 hiểu HTTP hoặc giao thức ứng dụng để định tuyến theo hostname, path, header hoặc thuộc tính request.

Các thành phần thường gặp:

- **Frontend address:** địa chỉ IP hoặc hostname mà client kết nối tới.
- **Listener:** cổng và protocol mà load balancer nhận kết nối, ví dụ HTTP, HTTPS hoặc TCP.
- **TLS policy/certificate:** cấu hình mã hóa, cipher, certificate và SNI.
- **Rule:** điều kiện match và hành động được thực hiện khi request phù hợp.
- **Default action:** hành động áp dụng khi không rule nào match.
- **Backend pool/target group:** tập hợp máy chủ, pod, instance hoặc endpoint đích.
- **Health check:** phép kiểm tra xác định backend có đủ điều kiện nhận traffic hay không.
- **Routing policy:** thuật toán phân phối, session affinity, failover và vùng triển khai.
- **Network policy:** security group, firewall, subnet, route và access control quanh load balancer.
- **Logging/metrics:** access log, connection log, health status, request metric và audit cấu hình.

Tên gọi khác nhau giữa các cloud provider và sản phẩm. Khi kiểm kê, cần ánh xạ khái niệm theo nền tảng đang dùng thay vì giả định mọi load balancer có cùng cấu trúc.

## 2. Load balancer rule thuộc attack surface như thế nào?

Một rule có thể tạo ra hoặc thay đổi đường truy cập tới backend. Ví dụ, listener HTTPS public có thể route một hostname tới API production; một rule path có thể chuyển đường dẫn quản trị tới service quản trị; một rule mặc định có thể gửi request không khớp tới backend nội bộ; hoặc một rule tạm thời có thể mở một port debug.

Các rủi ro chính:

- Dịch vụ nội bộ bị expose qua listener hoặc rule mới.
- Rule có điều kiện quá rộng và chuyển request tới backend nhạy cảm.
- Rule ưu tiên cao hơn chặn hoặc ghi đè rule bảo vệ.
- Default action vô tình chuyển tiếp request không mong muốn.
- Host/path/header condition có thể bị giả mạo hoặc chuẩn hóa không nhất quán.
- TLS kết thúc ở sai lớp hoặc backend nhận dữ liệu qua kênh không được bảo vệ.
- Backend pool chứa target cũ, không đúng môi trường hoặc không còn owner.
- Health check đánh dấu backend chưa sẵn sàng là healthy.
- Source IP restriction dựa vào header do client có thể điều khiển.
- Rule redirect tạo URL không tin cậy hoặc làm lộ thông tin.
- Quyền control plane quá rộng cho phép sửa routing và mở dịch vụ.
- Cấu hình log không đủ để truy nguyên request hoặc thay đổi rule.

Load balancer thường là điểm hội tụ của nhiều ứng dụng. Một lỗi cấu hình có thể ảnh hưởng nhiều hostname, service hoặc tenant, vì vậy cần đánh giá cả tác động trực tiếp và blast radius.

## 3. Phân loại load balancer và phạm vi áp dụng

| Loại | Đặc điểm | Điểm cần kiểm tra |
|---|---|---|
| Network load balancer | Phân phối TCP/UDP hoặc kết nối ở layer 4 | Listener, port, source range, target và health check |
| Application load balancer | Hiểu HTTP/HTTPS và định tuyến layer 7 | Host/path/header rule, TLS, redirect và default action |
| Internal load balancer | Chỉ dành cho mạng hoặc workload nội bộ theo thiết kế | Private subnet, route, identity và segmentation |
| External/public load balancer | Nhận traffic từ Internet hoặc mạng ngoài | Public IP/DNS, TLS, WAF, exposure và backend isolation |
| Gateway/API load balancer | Định tuyến API hoặc traffic qua gateway | Authentication, policy, header, quota và route |
| Global load balancer | Điều phối traffic giữa vùng hoặc site | Failover, geo policy, DNS, health và data residency |
| Kubernetes ingress/gateway | Ánh xạ host/path tới service trong cluster | IngressClass/Gateway, controller, namespace và RBAC |
| Service mesh gateway | Điều phối traffic vào/ra mesh | mTLS, service identity, virtual service và egress |

Một hệ thống có thể kết hợp nhiều lớp, ví dụ DNS/global routing, public load balancer, WAF, ingress controller và internal service mesh. Inventory cần ghi toàn bộ chuỗi để xác định nơi TLS kết thúc, nơi policy được thực thi và nơi request có thể bị thay đổi.

## 4. Listener, frontend và phạm vi tiếp cận

Listener xác định cổng và protocol mà load balancer nhận. Frontend có thể là public IP, private IP, hostname hoặc endpoint được cung cấp bởi cloud platform.

Các câu hỏi cần trả lời:

- Listener có public hay internal?
- Có IPv4, IPv6 hoặc cả hai?
- Port và protocol có đúng nhu cầu không?
- Có listener cũ hoặc listener không còn owner không?
- Có HTTP listener chỉ để redirect sang HTTPS không?
- Listener có cho phép protocol hoặc cipher không còn được hỗ trợ không?
- Frontend có gắn vào subnet, zone hoặc network segment phù hợp không?
- Có firewall/security group kiểm soát nguồn tới listener không?
- Listener có được chia sẻ giữa nhiều ứng dụng hoặc tenant không?

### Nguyên tắc

- Chỉ mở listener và port cần thiết.
- Tách public và internal frontend khi mức tin cậy hoặc mục đích khác nhau.
- Ưu tiên HTTPS cho traffic HTTP và cấu hình TLS hiện hành.
- Không dùng listener public để phục vụ backend quản trị chỉ vì tiện vận hành.
- Xóa listener và frontend không còn sử dụng sau khi xác minh dependency.
- Kiểm tra cả DNS, IPv6 và endpoint thay thế.

Việc listener được đánh dấu internal không thay thế xác thực ở ứng dụng. Một workload hoặc user trong mạng nội bộ vẫn cần quyền phù hợp để gọi backend.

## 5. Hostname, SNI và điều kiện định tuyến

Layer 7 load balancer thường dùng hostname để chọn backend. Hostname có thể đến từ HTTP Host hoặc pseudo-header authority; SNI được dùng trong quá trình TLS handshake để chọn certificate hoặc cấu hình TLS phù hợp.

Rủi ro thường gặp:

- Hostname không nằm trong danh sách được phép vẫn được route.
- Default virtual host trả về ứng dụng hoặc backend không dự kiến.
- Host header được dùng để tạo URL hoặc quyết định tenant mà không xác minh.
- SNI và Host không nhất quán nhưng được xử lý thiếu rõ ràng.
- Wildcard hostname quá rộng bao phủ subdomain không được quản lý.
- DNS cũ vẫn trỏ tới load balancer hoặc frontend đã thay đổi.

Kiểm soát:

- Duy trì danh sách hostname được phép cho từng listener.
- Cấu hình default action an toàn cho hostname không hợp lệ hoặc không được quản lý.
- Xác định rõ cách xử lý khi SNI và Host không khớp.
- Không dùng Host header làm bằng chứng xác thực hoặc phân quyền tenant.
- Dùng canonical base URL từ cấu hình đáng tin cậy khi tạo redirect hoặc link.
- Theo dõi DNS record, certificate và listener theo cùng một owner.
- Rà soát wildcard và subdomain sau thay đổi tổ chức hoặc ứng dụng.

SNI giúp chọn certificate trong TLS handshake; nó không thay thế xác minh Host hoặc authorization ở lớp ứng dụng. Một kết nối TLS hợp lệ vẫn có thể gửi request tới hostname không được phép nếu routing policy không kiểm tra.

## 6. Path, method, header và query rule

Rule layer 7 có thể match theo path, method, header, query hoặc kết hợp nhiều điều kiện. Cấu hình cần phản ánh đúng hợp đồng API và tránh điều kiện rộng ngoài ý muốn.

### Path rule

- Xác định path prefix hoặc pattern được phép.
- Chuẩn hóa URL và percent-encoding nhất quán giữa edge và backend.
- Xem xét trailing slash, repeated separator, case sensitivity và encoded path.
- Tránh wildcard bao phủ route quản trị hoặc API nhạy cảm.
- Đảm bảo rule cụ thể hơn được ưu tiên đúng.
- Không để path traversal hoặc rewrite làm backend nhận route khác với policy đã kiểm tra.

### Method rule

- Chỉ cho phép method cần thiết cho từng route.
- Không để GET/HEAD vô tình kích hoạt hành động thay đổi trạng thái.
- Giới hạn PUT, PATCH, POST, DELETE hoặc method mở rộng theo API contract.
- Kiểm tra preflight và OPTIONS nếu có CORS.
- Đồng bộ method policy giữa load balancer, gateway và backend.

### Header và query rule

- Chỉ dùng header đã được chuẩn hóa và có nguồn đáng tin.
- Không dùng X-Forwarded-For do client tự gửi làm bằng chứng duy nhất về nguồn.
- Tránh route theo header tùy ý nếu không có mục đích và allowlist.
- Xác định cách xử lý header trùng lặp hoặc giá trị nhiều phần.
- Không để query parameter do client kiểm soát làm bypass authorization.
- Tránh đưa secret vào query string hoặc log.

Load balancer có thể lọc hoặc định tuyến dựa trên điều kiện, nhưng authorization cho user, tenant và object vẫn cần được thực hiện tại ứng dụng hoặc API gateway có policy phù hợp.

## 7. Rule priority, thứ tự và shadowing

Nhiều load balancer đánh giá rule theo priority hoặc thứ tự cấu hình. Rule cụ thể có thể đứng trước rule tổng quát; nếu thứ tự sai, một rule rộng có thể nhận request trước và làm rule bảo vệ không bao giờ được thực thi.

Ví dụ khái niệm:

| Thứ tự | Điều kiện | Hành động | Nhận xét |
|---:|---|---|---|
| 10 | Host = api.example.test và path bắt đầu bằng đường dẫn quản trị | Chuyển tới admin pool | Cần xác thực và nguồn truy cập phù hợp |
| 20 | Host = api.example.test | Chuyển tới API pool | Route tổng quát hơn |
| Default | Không khớp | Fixed response hoặc reject | Không nên trỏ tới backend nhạy cảm |

Nếu rule tổng quát được đặt trước rule quản trị, request có thể đi sai backend. Cách đánh giá priority cần theo semantics của provider cụ thể; không giả định tất cả nền tảng dùng cùng quy tắc.

### Kiểm soát

- Review thứ tự rule và điều kiện overlap trước khi triển khai.
- Phát hiện rule không bao giờ match hoặc bị rule khác che khuất.
- Kiểm tra rule mới có làm thay đổi request được route bởi rule hiện tại không.
- Dùng test case cho match, non-match và overlap.
- Ghi lý do và owner cho rule có điều kiện rộng.
- Tránh nhiều rule trùng chức năng hoặc ngoại lệ tích lũy.
- Dùng default action từ chối hoặc fixed response khi phù hợp.

Rule shadowing có thể là lỗi logic chứ không phải lỗ hổng có thể khai thác. Cần chứng minh request nào bị route sai và tác động của backend đích trước khi xếp mức độ rủi ro.

## 8. Default action và xử lý request không khớp

Default action xử lý mọi request không khớp rule rõ ràng. Đây là một phần quan trọng của attack surface vì hostname lạ, path không dự kiến hoặc request thiếu header có thể rơi vào nhánh mặc định.

Các lựa chọn có thể gồm:

- Fixed response hoặc reject.
- Redirect tới endpoint được cấu hình cố định.
- Forward tới backend mặc định.
- Hành động tùy nền tảng.

Nguyên tắc:

- Ưu tiên fixed response hoặc reject khi không có route hợp lệ.
- Không dùng backend production nhạy cảm làm default target chỉ để tránh lỗi 404.
- Nếu cần default site, dùng nội dung tối thiểu và không tiết lộ thông tin nội bộ.
- Không tạo redirect từ Host hoặc scheme không được xác minh.
- Theo dõi tỷ lệ request rơi vào default action.
- Kiểm tra hành vi với hostname, path và protocol không hợp lệ.

## 9. Backend pool và target registration

Backend pool xác định nơi request được chuyển tới. Một rule đúng vẫn có thể gây rủi ro nếu target group chứa máy chủ, pod hoặc IP không phù hợp.

Kiểm tra:

- Backend có đúng service, environment và owner không?
- Có target cũ, IP tái sử dụng hoặc instance đã decommission không?
- Có target thuộc subnet hoặc account khác ngoài dự kiến không?
- Port và protocol backend có đúng không?
- Backend có yêu cầu authentication hoặc mTLS từ load balancer không?
- Backend có thể được truy cập trực tiếp từ Internet hoặc mạng người dùng không?
- Target registration có tự động thêm mọi instance theo tag rộng không?
- Có cơ chế xác minh artifact/version của workload đích không?

### Backend isolation

- Chỉ cho phép traffic từ load balancer hoặc proxy được xác định tới backend port.
- Dùng security group/firewall hoặc network policy theo source identity/network.
- Không expose backend public nếu traffic phải đi qua load balancer.
- Với HTTP, xác minh forwarded header do load balancer tạo và backend chỉ tin proxy đã xác định.
- Dùng TLS hoặc mTLS tới backend khi yêu cầu bảo mật và kiến trúc phù hợp.
- Tách target group theo môi trường, ứng dụng và mức nhạy cảm.

Ẩn backend IP không phải biện pháp bảo mật đủ mạnh. Cần network policy và authorization để ngăn truy cập trực tiếp hoặc truy cập từ workload không được phép.

## 10. Health check và trạng thái backend

Health check giúp load balancer quyết định target có thể nhận traffic hay không. Cấu hình sai có thể gửi request tới backend chưa sẵn sàng, loại bỏ nhầm backend tốt hoặc tạo endpoint chẩn đoán có thể truy cập từ nguồn không mong muốn.

Các thuộc tính:

- Protocol và port.
- Path hoặc probe operation.
- Expected status code/response.
- Interval, timeout và threshold.
- Host header hoặc SNI được sử dụng.
- Nguồn mạng của health checker.
- Quyền truy cập tới endpoint health.

### Kiểm soát

- Dùng endpoint health tối thiểu, không trả cấu hình hoặc dữ liệu nhạy cảm.
- Tách liveness và readiness nếu nền tảng hỗ trợ.
- Không để health endpoint thực hiện hành động thay đổi trạng thái.
- Giới hạn nguồn health check tới backend.
- Đặt timeout và threshold phù hợp với khả năng ứng dụng.
- Không dùng một endpoint phụ thuộc quá nhiều dịch vụ khiến lỗi lan truyền.
- Theo dõi target flapping và thay đổi health bất thường.

Health check thành công chỉ cho biết endpoint trả kết quả mong đợi; nó không chứng minh backend đã được vá, có authorization đúng hoặc chỉ phục vụ đúng dữ liệu.

## 11. TLS termination, certificate và mã hóa backend

TLS có thể kết thúc tại load balancer, được chuyển tiếp nguyên trạng hoặc được tái mã hóa tới backend. Mỗi lựa chọn tạo trust boundary khác nhau.

### TLS termination tại load balancer

Load balancer giải mã kết nối client rồi chuyển traffic tới backend. Cần xác định:

- Client-to-load-balancer có TLS hiện hành không?
- Certificate đúng hostname và có vòng đời quản lý không?
- Backend có nhận dữ liệu qua mạng riêng được kiểm soát không?
- Dữ liệu nhạy cảm có cần TLS tiếp tục tới backend không?
- Header chỉ ra scheme gốc có được load balancer ghi đè không?

### TLS re-encryption hoặc end-to-end TLS

Nếu load balancer thiết lập TLS mới tới backend:

- Xác minh certificate backend và hostname/SAN.
- Bật kiểm tra certificate chain theo policy.
- Quản lý rotation và expiry.
- Dùng mTLS nếu cần xác thực hai chiều.
- Không bỏ qua certificate validation chỉ để xử lý lỗi kết nối.

### Certificate lifecycle

- Inventory certificate theo listener, hostname và owner.
- Theo dõi ngày hết hạn và quy trình gia hạn.
- Thu hồi certificate khi private key có thể bị lộ.
- Giới hạn quyền đọc và sử dụng private key.
- Không dùng chung certificate/private key rộng hơn mức cần thiết.

## 12. Forwarded header và nguồn client

Load balancer thường thêm hoặc cập nhật header như X-Forwarded-For, X-Forwarded-Proto, X-Forwarded-Host hoặc Forwarded để backend biết thông tin request gốc.

Rủi ro xuất hiện nếu backend tin header do client gửi trước khi load balancer làm sạch, hoặc nếu nhiều proxy diễn giải chuỗi header khác nhau.

Biện pháp:

- Tại edge, xóa hoặc ghi đè header forwarded từ client theo policy.
- Backend chỉ tin proxy/load balancer có danh tính hoặc network source đã xác định.
- Thống nhất cách xử lý nhiều hop và vị trí địa chỉ client.
- Không dùng forwarded header chưa xác minh làm yếu tố duy nhất cho authorization hoặc rate limit.
- Dùng source IP thực tế ở lớp mạng khi phù hợp.
- Ghi rõ proxy chain trong inventory và sơ đồ luồng.

## 13. Redirect, rewrite và response header

Load balancer có thể redirect HTTP sang HTTPS, redirect hostname cũ sang hostname mới hoặc rewrite path trước khi chuyển tới backend.

Các rủi ro:

- Redirect target được tạo từ Host header hoặc dữ liệu không tin cậy.
- Rewrite làm thay đổi path theo cách backend hiểu khác policy.
- Header response bị thêm, xóa hoặc ghi đè không nhất quán.
- Header bảo mật bị mất khi response đi qua nhiều lớp.
- Redirect loop hoặc chain qua host ngoài dự kiến.
- Rule chuyển hướng có thể làm lộ query hoặc token.

Kiểm soát:

- Dùng redirect destination cố định hoặc allowlist host/scheme.
- Không phản chiếu URL tùy ý từ request vào Location.
- Review rewrite rule cùng API route ở backend.
- Xác minh path normalization trước và sau rewrite.
- Xác định lớp chịu trách nhiệm cho HSTS, CSP, nosniff và cache header.
- Không ghi token hoặc signed URL vào redirect/query nếu không cần.
- Kiểm tra redirect loop, protocol downgrade và hostname không hợp lệ.

## 14. WAF, rate limiting và các lớp bảo vệ bổ sung

Load balancer có thể tích hợp hoặc đứng cạnh WAF, DDoS protection, bot control và rate limiting. Các lớp này bổ sung kiểm soát nhưng không thay thế authorization và validation tại ứng dụng.

Đánh giá:

- WAF có gắn với đúng listener và hostname không?
- Có listener hoặc alternate path nào bypass WAF không?
- Rule exclusion có owner và expiry không?
- Rate limit được áp dụng theo IP, identity, route hay tenant?
- Có xử lý NAT, proxy và IPv6 đúng không?
- DDoS protection có bao phủ frontend và origin không?
- Request body/header size có giới hạn không?
- WAF log và load balancer log có correlation ID chung không?

Không nên cho rằng mọi request qua load balancer đều đã được WAF kiểm tra. Kiểm tra cấu hình association, thứ tự xử lý và đường truy cập trực tiếp tới origin.

## 15. Session affinity và phân phối traffic

Session affinity (sticky session) giữ một client hoặc session ở cùng backend trong một khoảng thời gian. Nó có thể cần cho ứng dụng stateful cũ nhưng tạo một số điểm cần quản lý:

- Cookie affinity có thuộc tính Secure, HttpOnly và SameSite phù hợp không?
- Thời hạn affinity có phù hợp với session application không?
- Cookie có bị dùng chung giữa ứng dụng hoặc hostname không?
- Backend bị lỗi thì session được xử lý ra sao?
- Dữ liệu session có được lưu ở backend chung hay chỉ trong memory?
- Affinity có làm lệch tải hoặc giữ client ở backend cũ sau deploy không?

Ưu tiên session store dùng chung hoặc thiết kế stateless khi phù hợp. Nếu sticky session cần thiết, xác định rõ cookie, TTL, failover và cách thu hồi.

## 16. HTTP/2, HTTP/3, WebSocket và gRPC

Load balancer có thể nhận nhiều giao thức hoặc chuyển đổi protocol giữa client và backend. Cần xác định cách listener, proxy và ứng dụng diễn giải request.

- **HTTP/2:** kiểm tra TLS/ALPN, pseudo-header, stream limit và behavior khi chuyển tiếp tới HTTP/1.
- **HTTP/3/QUIC:** kiểm tra UDP listener, certificate, policy và đường fallback.
- **WebSocket:** giới hạn upgrade route, origin, idle timeout và connection lifetime.
- **gRPC:** kiểm tra method/service routing, TLS, metadata/header và message size.
- **TCP pass-through:** hiểu rằng load balancer có thể không kiểm tra ngữ nghĩa ứng dụng; policy cần đặt ở backend hoặc lớp phù hợp.

Không giả định rule HTTP layer 7 áp dụng giống nhau cho TCP pass-through hoặc mọi protocol. Inventory cần ghi protocol thực tế ở cả frontend và backend.

## 17. Quyền control plane và thay đổi rule

Load balancer rule có thể được tạo hoặc sửa qua cloud console, API, CLI, IaC, Kubernetes controller hoặc deployment pipeline. Người có quyền thay đổi rule có thể mở dịch vụ, đổi backend, bỏ qua WAF hoặc điều hướng traffic tới một target khác.

### Quyền cần kiểm kê

- Ai có thể tạo/xóa listener?
- Ai có thể thêm, sửa, xóa hoặc đổi priority rule?
- Ai có thể thay certificate hoặc TLS policy?
- Ai có thể chỉnh target group và health check?
- Ai có thể sửa security group, route hoặc frontend exposure?
- Ai có thể thay đổi WAF association và logging?
- Service principal hoặc pipeline nào có quyền deploy cấu hình?
- Có quyền quản trị chéo account/project hoặc subscription không?

### Kiểm soát

- Dùng role riêng cho read-only, rule management và network administration.
- Áp dụng least privilege và JIT cho thay đổi nhạy cảm.
- Tách người tạo, review và phê duyệt khi tác động lớn.
- Dùng IaC có review, plan và policy check.
- Ghi audit cho mọi thay đổi control plane.
- Bảo vệ pipeline và state file chứa thông tin nhạy cảm.
- Có rollback và quy trình khôi phục cấu hình đã biết an toàn.

Không cấp quyền sửa toàn bộ network chỉ để một nhóm ứng dụng thay đổi path rule. Phân tách quyền theo resource và thao tác nếu nền tảng hỗ trợ.

## 18. Infrastructure as Code và config drift

Load balancer rule thường được quản lý bằng Terraform, CloudFormation, ARM/Bicep, Pulumi, Kubernetes manifest hoặc công cụ tương đương. IaC giúp review và tái tạo cấu hình nhưng không tự bảo đảm cấu hình runtime luôn khớp source.

Các tình huống cần lưu ý:

- Thay đổi thủ công trên console không được đưa về repository.
- Controller ghi đè cấu hình do người vận hành sửa.
- State file không đồng bộ hoặc có quyền truy cập quá rộng.
- Module dùng wildcard hoặc default rule quá rộng.
- Secret/certificate reference bị hardcode.
- Rule mới được tạo nhưng không có owner hoặc expiry.
- Rollback không khôi phục đúng priority, target hoặc policy association.

Biện pháp:

- Dùng một nguồn quản lý cấu hình có thẩm quyền.
- Review plan/diff trước khi apply.
- Kiểm tra policy cho public listener, broad source, default forward và backend exposure.
- So sánh desired state với actual state định kỳ.
- Phát hiện drift và yêu cầu owner xử lý.
- Version hóa rule, certificate reference và backend mapping.
- Lưu bằng chứng phê duyệt và kết quả deploy.

## 19. Logging, monitoring và phát hiện thay đổi

Load balancer cần log cả traffic và thay đổi cấu hình. Access log cho biết request đã được xử lý ra sao; audit log cho biết ai đã thay đổi rule hoặc listener.

### Traffic log

Các trường hữu ích:

- Timestamp, request/connection ID và listener.
- Frontend hostname, protocol và port.
- Method, path đã chuẩn hóa và status code nếu layer 7.
- Rule ID hoặc action được chọn nếu provider cung cấp.
- Backend target/pool và trạng thái upstream.
- Source address và thông tin forwarded đã xác minh.
- TLS version, cipher hoặc certificate metadata khi cần.
- Bytes sent/received, latency và cache/WAF result.
- Health status và retry/failover.

### Control-plane audit

- Principal thực hiện thay đổi.
- Resource và rule ID bị thay đổi.
- Giá trị trước/sau hoặc cấu hình diff.
- Thời gian, source IP/session và change ticket.
- Kết quả apply, lỗi và rollback.

Không ghi Authorization, cookie, token hoặc query chứa secret vào access log. Giới hạn quyền đọc log và retention theo mức nhạy cảm.

### Cảnh báo

- Listener public mới hoặc port mới xuất hiện.
- Rule mới có wildcard hoặc điều kiện rộng hơn baseline.
- Default action thay đổi sang forward.
- Backend target mới nằm ngoài account/subnet/service catalog.
- Rule priority thay đổi hoặc rule bảo vệ bị shadow.
- WAF association, TLS policy hoặc logging bị tắt.
- Security group mở nguồn rộng tới listener/backend.
- Health check flapping hoặc traffic tới target không mong muốn.
- Số request rơi vào default action tăng đột biến.
- Cấu hình runtime khác IaC baseline.

## 20. Inventory cho load balancer rule

Mỗi rule cần được liên kết với listener, backend, owner và nguồn quản lý.

| Trường | Nội dung cần ghi |
|---|---|
| Rule ID/name | Định danh duy nhất và tên dễ nhận biết |
| Load balancer | Tên, loại, region/zone và account/project |
| Frontend/listener | Hostname/IP, protocol, port và exposure |
| Match conditions | Host, path, method, header, query, source hoặc protocol |
| Priority/order | Thứ tự đánh giá và rule có thể overlap |
| Action | Forward, redirect, rewrite, fixed response hoặc reject |
| Backend pool | Target group, service, port và environment |
| Health check | Protocol, path, threshold và nguồn probe |
| TLS/certificate | Policy, certificate ID, expiry và owner |
| WAF/rate limit | Association, policy và exclusion |
| Network policy | Security group, firewall, route và source scope |
| Identity | Principal có quyền thay đổi rule |
| IaC source | Repository, module, version và deployment pipeline |
| Logging | Access log, audit log, metrics và alert |
| Business purpose | Lý do tồn tại và service owner |
| Lifecycle | Created date, review date, expiry và trạng thái |
| Evidence | Config snapshot, diff, test và thời điểm xác minh |

### Nguồn khám phá

- Cloud load balancer inventory và API.
- Listener, rule, target group và health check configuration.
- DNS, certificate inventory và TLS policy.
- Security group, firewall, route và subnet.
- WAF, DDoS, rate limit và CDN configuration.
- IaC repository, state và deployment log.
- Kubernetes Ingress/Gateway và controller.
- Access log, flow log, health event và cloud audit trail.
- CMDB/service catalog và owner mapping.

Đối chiếu desired configuration, actual configuration và runtime traffic. Một rule có thể tồn tại nhưng không nhận traffic; một route có thể nhận traffic qua listener khác; một backend có thể bị truy cập trực tiếp ngoài load balancer.

## 21. Kiểm thử load balancer rule có kiểm soát

Kiểm thử chỉ thực hiện trên frontend, hostname, backend, account và môi trường đã được phê duyệt. Ưu tiên staging hoặc test listener; không thay đổi production rule hoặc tạo tải lớn nếu chưa có phê duyệt cụ thể.

Các bước xác minh:

1. Đối chiếu listener, frontend và rule với inventory.
2. Kiểm tra request hợp lệ match đúng rule và backend.
3. Kiểm tra hostname/path/method không hợp lệ rơi vào default action an toàn.
4. Xác minh thứ tự rule, overlap và rule shadowing.
5. Kiểm tra Host/SNI và forwarded header được xử lý nhất quán.
6. Xác minh HTTP redirect dùng đích cố định và HTTPS policy đúng.
7. Kiểm tra TLS certificate, protocol và backend encryption theo policy.
8. Xác minh backend chỉ nhận traffic từ nguồn được phép.
9. Kiểm tra health check không lộ dữ liệu và target unhealthy không nhận traffic.
10. Kiểm tra WAF, rate limit và logging association trên mọi listener liên quan.
11. Đối chiếu actual config với IaC baseline.
12. Xác minh thay đổi thử nghiệm có thể rollback và audit đầy đủ.

### Tiêu chí hoàn tất

- Mỗi listener và rule có owner, purpose và backend đã xác minh.
- Rule conditions và priority không tạo route ngoài dự kiến.
- Default action không forward tới backend nhạy cảm ngoài policy.
- Backend không thể bị truy cập trực tiếp ngoài thiết kế.
- TLS, certificate, WAF và network policy được áp dụng đúng.
- Control-plane permission có scope phù hợp.
- Log đủ để xác định rule/action/backend và người thay đổi cấu hình.
- Desired state và actual state được đối chiếu.

## 22. Lỗi cấu hình thường gặp

| Lỗi | Rủi ro | Biện pháp |
|---|---|---|
| Public listener mở port không cần thiết | Tăng điểm tiếp cận dịch vụ | Chỉ giữ listener cần thiết và giới hạn nguồn |
| Default action forward tới backend production | Host/path lạ vẫn tới ứng dụng | Fixed response hoặc reject |
| Rule rộng đứng trước rule cụ thể | Rule bảo vệ bị shadow | Review priority và test overlap |
| Host rule dùng wildcard quá rộng | Subdomain chưa quản lý được route | Allowlist hostname và default host an toàn |
| Forwarded header do client gửi được tin | Giả mạo IP/scheme/host | Edge ghi đè và backend chỉ tin proxy |
| Backend nhận kết nối trực tiếp | Bypass WAF/load balancer | Network isolation và source restriction |
| Health endpoint lộ thông tin | Tiết lộ trạng thái hoặc dependency | Response tối thiểu và giới hạn nguồn |
| TLS backend validation bị bỏ qua | Kết nối tới target không xác minh | Bật certificate validation |
| WAF chỉ gắn một listener | Listener khác bypass policy | Inventory và kiểm tra association toàn bộ |
| Control-plane role quá rộng | Có thể thay đổi routing và exposure | Least privilege, JIT và approval |
| Console change không cập nhật IaC | Config drift và rollback sai | Drift detection và source of truth |
| Access/audit log bị tắt | Không truy nguyên request hoặc thay đổi | Bật log và cảnh báo khi bị tắt |

## 23. Ưu tiên rủi ro

Đánh giá dựa trên khả năng tiếp cận, điều kiện match, backend, dữ liệu và quyền thay đổi cấu hình.

| Tình huống | Tác động tiềm tàng | Ưu tiên |
|---|---|---|
| Public listener route tới admin/debug backend | Expose giao diện đặc quyền | Rất cao |
| Default action forward tới backend nhạy cảm | Request không được phân loại vẫn tới service | Cao |
| Backend cho phép truy cập trực tiếp từ Internet | Bỏ qua policy ở load balancer/WAF | Cao |
| Rule priority làm shadow deny/admin rule | Request đi tới backend sai | Cao |
| Control-plane role có quyền sửa listener và target | Có thể thay đổi đường truy cập diện rộng | Cao |
| WAF không gắn với listener public | Thiếu lớp kiểm tra dự kiến | Cao tùy dịch vụ |
| Health check trả thông tin nội bộ | Lộ metadata hoặc topology | Trung bình tùy dữ liệu |
| Rule cũ không có traffic nhưng còn tồn tại | Tăng cấu hình và nguy cơ thay đổi nhầm | Theo dõi và thu hồi |

Không kết luận một rule nguy hiểm chỉ vì nó có wildcard hoặc public listener. Cần xét backend, điều kiện thực tế, authorization, WAF, network policy và mục đích nghiệp vụ.

## 24. Quản lý vòng đời và thay đổi rule

Rule nên có vòng đời rõ từ yêu cầu tới thu hồi.

| Giai đoạn | Việc cần làm |
|---|---|
| Yêu cầu | Ghi hostname, path, method, backend, owner và lý do |
| Thiết kế | Xác định listener, condition, priority, TLS, WAF và default action |
| Review | Kiểm tra overlap, backend exposure, identity và log |
| Phê duyệt | Owner và người quản trị xác nhận mức tác động |
| Triển khai | Apply qua pipeline/IaC hoặc quy trình được audit |
| Xác minh | Test match/non-match, backend, TLS và policy |
| Giám sát | Theo dõi traffic, health, drift và thay đổi |
| Thu hồi | Xóa rule/listener/backend binding và cập nhật DNS/certificate nếu cần |

Rule tạm thời cần expiry và cơ chế tự thu hồi hoặc nhắc owner. Không để ngoại lệ mở port, source range rộng hoặc backend test tồn tại sau khi dự án kết thúc.

## 25. Ví dụ áp dụng: phân tách API public và admin backend

Một hệ thống SaaS có public API và giao diện quản trị nội bộ. Cả hai cùng dùng một application load balancer với listener HTTPS. Ban đầu, một rule wildcard host/path chuyển request tới cùng backend pool; ứng dụng tự quyết định route sau đó.

Nhóm rà soát phát hiện rằng admin route có thể được truy cập qua hostname phụ chưa nằm trong danh sách DNS chính thức và default action chuyển request không khớp tới backend API. Nhóm thiết kế lại:

| Thành phần | Thiết kế | Kiểm soát |
|---|---|---|
| Public listener | Chỉ nhận hostname API đã duyệt | Certificate đúng host, WAF và rate limit |
| Admin frontend | Internal listener riêng | Private subnet, VPN/ZTNA và identity policy |
| Host/path rules | Rule cụ thể theo host và route | Priority review, allowlist và test overlap |
| Default action | Fixed response | Không forward request không khớp |
| API backend | Target group riêng | Chỉ nhận traffic từ load balancer |
| Admin backend | Target group và network zone riêng | Chỉ nhận traffic từ internal listener |
| Control plane | IaC pipeline với approval | Role tách biệt, audit và drift detection |

Nhóm bổ sung kiểm tra SNI/Host, ghi đè forwarded header ở edge, xác minh TLS tới backend và gắn WAF cho toàn bộ public listener. Các rule cũ được đối chiếu access log trước khi thu hồi; nhóm giữ lại change record và rollback plan.

Kiểm thử staging xác minh hostname API đi tới đúng pool, hostname lạ nhận fixed response, admin backend không truy cập từ public listener và backend không nhận kết nối trực tiếp từ mạng người dùng. Nhóm cũng kiểm tra thay đổi priority được ghi audit và actual configuration khớp IaC.

Ví dụ cho thấy phân tách route bằng hostname/path cần đi cùng frontend, backend, network và identity boundary. Một rule riêng lẻ không thể thay thế các lớp kiểm soát còn lại.

## 26. Chỉ số theo dõi

Các chỉ số hữu ích:

- Số load balancer, listener và rule theo environment/account/region.
- Tỷ lệ rule có owner, purpose và backend được xác minh.
- Số public listener và port không có ngoại lệ được duyệt.
- Số rule default forward, wildcard hoặc điều kiện rộng.
- Số rule overlap/shadowing được phát hiện.
- Số backend cho phép truy cập trực tiếp ngoài load balancer.
- Tỷ lệ listener có TLS, WAF và logging theo policy.
- Số certificate sắp hết hạn hoặc không có owner.
- Số control-plane change ngoài IaC pipeline.
- Số rule tạm thời quá hạn.
- Thời gian từ khi thay đổi tới khi phát hiện drift.
- Số request rơi vào default action và backend health bất thường.

Định nghĩa rõ mẫu số và nguồn dữ liệu. Ví dụ, tỷ lệ rule có owner chỉ có ý nghĩa nếu inventory bao phủ cả rule do console, API, IaC và controller tạo.

## 27. Danh sách tự kiểm tra

Trước khi coi load balancer rule đã được quản lý, hãy kiểm tra:

1. Đã kiểm kê load balancer, frontend, listener, protocol và exposure chưa?
2. Mỗi rule có owner, purpose, condition, priority, action và backend không?
3. Hostname, SNI và default virtual host có được xác minh không?
4. Path, method, header và query condition có scope hẹp và chuẩn hóa nhất quán không?
5. Rule priority và overlap có được kiểm tra để phát hiện shadowing không?
6. Default action có từ chối hoặc fixed response khi không có route hợp lệ không?
7. Backend pool có đúng service, environment, port và owner không?
8. Backend có bị chặn truy cập trực tiếp ngoài thiết kế không?
9. Health check có tối thiểu, không lộ dữ liệu và chỉ nhận nguồn hợp lệ không?
10. TLS, certificate lifecycle và mã hóa backend có đúng policy không?
11. Forwarded header có được load balancer làm sạch và backend chỉ tin proxy đã xác định không?
12. Redirect, rewrite, WAF và rate limit có bao phủ mọi listener cần thiết không?
13. HTTP/2, HTTP/3, WebSocket, gRPC và TCP pass-through có được đánh giá theo protocol thực tế không?
14. Control-plane role, IaC pipeline, approval và drift detection có được quản lý không?
15. Access log, audit log, alert và rollback có thể truy nguyên không?

Nếu chưa thể trả lời, hãy ghi rõ listener, rule, backend, control-plane identity và người chịu trách nhiệm xác minh. Một load-balancer-rule inventory hữu ích phải cho biết request nào được nhận, điều kiện nào chọn backend, ai có thể thay đổi đường đi và những kiểm soát nào ngăn một rule sai làm lộ hoặc định tuyến nhầm dịch vụ.
