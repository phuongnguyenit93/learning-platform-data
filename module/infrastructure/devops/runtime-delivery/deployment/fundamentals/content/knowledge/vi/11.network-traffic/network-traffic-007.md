# TLS, chứng chỉ, tên máy chủ và tính tương thích khi chuyển đích

Khi chuyển lưu lượng sang một endpoint mới, nhóm triển khai thường tập trung vào DNS, địa chỉ IP, cổng và khả năng kết nối. Tuy nhiên, kết nối TCP thành công chưa chứng minh ứng dụng có thể giao tiếp an toàn với đích mới. Nếu tên máy chủ không khớp chứng chỉ, chuỗi chứng chỉ không được tin cậy, SNI gửi sai hoặc hai phía không có phiên bản TLS chung, quá trình bắt tay TLS sẽ thất bại trước khi request nghiệp vụ được xử lý.

TLS bảo vệ dữ liệu trên đường truyền bằng mã hóa và kiểm tra tính toàn vẹn, đồng thời xác thực danh tính máy chủ bằng chứng chỉ. Vì vậy, thay đổi đích lưu lượng có thể kéo theo thay đổi về hostname, certificate, trust store, chính sách TLS và cấu hình xác thực hai chiều.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nhóm cần xem TLS và chứng chỉ như một phần của hợp đồng kết nối giữa client và destination. Trước khi chuyển endpoint, phải xác minh tên máy chủ, chuỗi tin cậy, thời hạn chứng chỉ, SNI, giao thức và các yêu cầu xác thực từ chính môi trường chạy. Việc này giúp tránh tình trạng endpoint mới truy cập được ở tầng mạng nhưng ứng dụng production lại từ chối kết nối.

## 1. TLS bảo vệ kết nối như thế nào?

TLS (Transport Layer Security) là giao thức bảo vệ dữ liệu trao đổi giữa hai đầu kết nối. Trong một kết nối HTTPS thông thường, client và server thực hiện TLS handshake trước khi trao đổi HTTP được mã hóa.

TLS cung cấp ba thuộc tính chính:

- **Bảo mật (confidentiality):** dữ liệu được mã hóa để bên trung gian không thể đọc nội dung nếu không có khóa phiên.
- **Toàn vẹn (integrity):** dữ liệu bị sửa đổi trên đường truyền có thể được phát hiện.
- **Xác thực (authentication):** client xác minh danh tính server dựa trên chứng chỉ và chuỗi CA được tin cậy.

Trong TLS thông thường, server trình chứng chỉ để client xác minh. Với mutual TLS (mTLS), client cũng trình chứng chỉ để server xác minh danh tính client.

### Các bước chính của TLS handshake

Ở mức khái quát, một handshake TLS thường diễn ra như sau:

1. Client gửi thông tin bắt đầu kết nối, gồm phiên bản TLS có thể hỗ trợ, bộ thuật toán mật mã và các phần mở rộng như SNI.
2. Server chọn tham số phù hợp và gửi chứng chỉ của nó.
3. Client kiểm tra chữ ký, chuỗi CA, thời hạn và danh tính hostname trong chứng chỉ.
4. Hai phía thiết lập bí mật phiên và hoàn tất xác thực handshake.
5. Sau khi handshake thành công, dữ liệu ứng dụng được truyền qua kênh đã mã hóa.

TLS 1.2 và TLS 1.3 có khác biệt về chi tiết handshake và thuật toán được hỗ trợ. Nhóm không cần tự triển khai handshake, nhưng cần bảo đảm thư viện TLS, runtime và server có cấu hình tương thích.

Một lỗi ở bước xác minh chứng chỉ hoặc thương lượng giao thức có thể khiến kết nối thất bại dù DNS đã phân giải đúng và cổng TCP đang mở.

## 2. Chứng chỉ số và chuỗi tin cậy

Chứng chỉ máy chủ thường theo định dạng X.509. Nó liên kết một danh tính, chẳng hạn tên DNS, với public key và được một CA (Certificate Authority) ký.

Thông tin thường có trong chứng chỉ:

- Subject và Subject Alternative Name (SAN).
- Public key và thuật toán khóa.
- Issuer, tức CA đã ký chứng chỉ.
- Thời điểm bắt đầu và kết thúc hiệu lực.
- Key Usage và Extended Key Usage.
- Chữ ký số của issuer.

### Certificate chain

Một chứng chỉ máy chủ thường được xác minh thông qua chuỗi:

1. Chứng chỉ máy chủ (leaf certificate).
2. Một hoặc nhiều chứng chỉ CA trung gian (intermediate CA).
3. Root CA đã có trong trust store của client.

Server thường cần gửi chứng chỉ máy chủ cùng các intermediate certificate cần thiết. Client dùng trust store để tìm một đường dẫn chữ ký hợp lệ tới CA gốc mà nó tin cậy.

Nếu server không gửi intermediate certificate cần thiết, một số client có thể không xây dựng được chuỗi tin cậy dù chứng chỉ leaf được cấp bởi CA hợp lệ. Kết quả thường là lỗi dạng unable to get local issuer certificate hoặc certificate chain incomplete.

Không nên yêu cầu người dùng bỏ qua kiểm tra chứng chỉ để khắc phục lỗi chain. Cần cài đúng intermediate certificate ở phía server hoặc cập nhật trust store theo chính sách.

### Trust store

Trust store là tập CA hoặc chứng chỉ được client tin cậy. Nó có thể đến từ hệ điều hành, runtime, container image, Java truststore, thư viện ứng dụng hoặc cấu hình riêng.

Hai ứng dụng chạy trên cùng máy có thể có trust store khác nhau. Một kết nối hoạt động trên máy phát triển không bảo đảm container production cũng tin cậy CA đó. Khi dùng private CA, nhóm cần phân phối CA certificate tới đúng runtime hoặc workload cần xác minh.

Chỉ đưa public certificate của CA vào trust store; không phân phối private key của CA. Private key ký chứng chỉ phải được bảo vệ trong hệ thống quản lý khóa phù hợp.

## 3. Hostname verification và Subject Alternative Name

Client cần xác minh chứng chỉ được cấp cho đúng hostname mà nó định kết nối. Chữ ký hợp lệ và chuỗi CA đáng tin cậy vẫn chưa đủ nếu tên trong chứng chỉ không khớp destination.

Tên DNS hiện đại được kiểm tra chủ yếu qua trường **Subject Alternative Name (SAN)**. Ví dụ, client kết nối tới:

~~~text
api.example.com
~~~

Chứng chỉ cần có DNS SAN phù hợp:

~~~text
DNS:api.example.com
~~~

Nếu ứng dụng kết nối bằng địa chỉ IP, chứng chỉ cần có SAN kiểu IP tương ứng. Một DNS SAN chứa chuỗi giống địa chỉ IP không thay thế IP SAN.

### Wildcard certificate

Chứng chỉ wildcard như:

~~~text
DNS:*.example.com
~~~

thường khớp một nhãn con, ví dụ api.example.com hoặc auth.example.com. Nó không mặc nhiên khớp api.internal.example.com vì tên này có thêm một cấp. Wildcard cũng không thay thế việc xác định đúng hostname cần bảo vệ.

### Common Name và SAN

Các hệ thống cũ có thể dựa vào Common Name (CN), nhưng hostname verification hiện đại dựa trên SAN. Khi phát hành hoặc gia hạn chứng chỉ, cần đưa mọi DNS name hoặc IP name thực sự được client sử dụng vào SAN.

Nếu client truy cập bằng alias, CNAME hoặc tên nội bộ khác, chứng chỉ phải bao phủ hostname mà client xác minh. Việc DNS alias trỏ tới một máy chủ có chứng chỉ cho tên khác không làm hai tên tự động tương thích.

## 4. SNI, hostname và HTTP Host là ba thông tin khác nhau

Khi nhiều website hoặc dịch vụ cùng dùng một IP và cổng TLS, server cần biết client muốn kết nối tới tên nào để chọn chứng chỉ phù hợp. Client gửi **Server Name Indication (SNI)** trong TLS ClientHello.

Ba thông tin thường bị nhầm lẫn:

- **Destination address:** IP hoặc địa chỉ mạng mà client mở kết nối TCP tới.
- **SNI:** hostname client gửi trong TLS handshake để server chọn virtual host và chứng chỉ.
- **HTTP Host hoặc :authority:** hostname trong request HTTP sau khi TLS handshake hoàn tất.

Ví dụ, client có thể kết nối tới IP của load balancer nhưng gửi SNI là api.example.com. Load balancer chọn chứng chỉ có SAN phù hợp với api.example.com rồi chuyển request tới backend.

Nếu client kết nối tới IP mới nhưng không gửi SNI hoặc gửi hostname cũ, server có thể trả chứng chỉ mặc định hoặc chứng chỉ của virtual host khác. Kết nối TCP vẫn thành công nhưng hostname verification thất bại.

HTTP Host không thể sửa lỗi chứng chỉ đã xảy ra trong TLS handshake vì request HTTP chỉ được gửi sau khi TLS hoàn tất. Do đó, phải kiểm tra SNI và hostname verification ở đúng tầng.

## 5. Phiên bản TLS, cipher suite và ALPN

Client và server cần có ít nhất một bộ tham số bảo mật chung. Các yếu tố thường liên quan:

- Phiên bản TLS được bật ở client và server.
- Cipher suite và thuật toán chữ ký được hỗ trợ.
- Loại khóa và kích thước khóa của chứng chỉ.
- Chính sách đường cong elliptic hoặc nhóm trao đổi khóa.
- Application-Layer Protocol Negotiation (ALPN), chẳng hạn HTTP/1.1 hoặc HTTP/2.

Nếu destination mới chỉ cho phép TLS 1.3 nhưng một client cũ chỉ hỗ trợ TLS 1.2, handshake có thể thất bại. Ngược lại, nếu destination mới cho phép giao thức quá cũ để tương thích với client không còn được hỗ trợ, chính sách bảo mật có thể bị hạ thấp.

Không nên bật các phiên bản TLS yếu hoặc cipher lỗi thời chỉ để làm cho một client cũ kết nối được. Cần xác định client nào còn phải hỗ trợ, nâng cấp runtime hoặc thư viện của client, rồi thống nhất một chính sách TLS an toàn.

ALPN cũng có thể ảnh hưởng tới tương thích. Ví dụ, proxy mới có thể hỗ trợ HTTP/2 trong khi backend hoặc client được cấu hình khác. TLS handshake có thể thành công nhưng giao thức ứng dụng được thương lượng không như mong đợi. Khi chuyển destination, cần kiểm tra cả giao thức sau TLS chứ không chỉ trạng thái handshake.

## 6. Mutual TLS (mTLS)

Trong kết nối TLS thông thường, client xác minh chứng chỉ server. Với mTLS, server yêu cầu client trình chứng chỉ để xác minh danh tính client.

mTLS thường được dùng giữa:

- Các dịch vụ nội bộ trong kiến trúc microservices.
- Workload và service mesh.
- Client doanh nghiệp và API gateway.
- Agent, worker hoặc thiết bị kết nối tới nền tảng quản lý.

Khi chuyển destination, cần kiểm tra cả hai chiều:

- Client có tin cậy certificate chain của server mới không?
- Server mới có tin cậy CA cấp chứng chỉ client hiện tại không?
- Client certificate còn hiệu lực và có đúng mục đích sử dụng không?
- SAN hoặc danh tính trong client certificate có đáp ứng policy của server không?
- Có yêu cầu mapping certificate identity sang service account, role hoặc workload identity không?

Một destination mới có thể dùng private CA khác. Khi đó client cần tin cậy CA server mới; đồng thời server mới cần tin cậy CA client nếu mTLS được bật. Chỉ cập nhật server certificate mà quên trust bundle cho client certificate sẽ làm kết nối hai chiều thất bại.

Không dùng chung một chứng chỉ client cho mọi workload nếu chính sách yêu cầu định danh riêng. Cần quản lý vòng đời, quyền cấp phát, gia hạn và thu hồi certificate client.

## 7. TLS termination và nơi cần cài chứng chỉ

TLS có thể kết thúc ở nhiều vị trí trong đường đi của request:

- Load balancer hoặc ingress.
- API gateway hoặc reverse proxy.
- Service mesh sidecar.
- Web server của ứng dụng.
- Chính ứng dụng hoặc database listener.

Ví dụ, client thiết lập TLS tới load balancer. Load balancer giải mã request rồi chuyển tiếp HTTP tới backend. Trong mô hình khác, load balancer tiếp tục thiết lập TLS tới backend, tạo thành hai kết nối TLS riêng biệt.

Cần xác định rõ nơi TLS kết thúc vì chứng chỉ và hostname cần xác minh phụ thuộc từng đoạn kết nối.

### TLS termination ở load balancer

Client xác minh chứng chỉ của load balancer. Backend có thể nhận HTTP nội bộ hoặc một kết nối TLS riêng. Nếu backend dùng TLS, certificate backend phải được load balancer xác minh theo hostname hoặc policy tương ứng.

### TLS passthrough

Proxy chuyển tiếp luồng TLS mà không giải mã. Khi đó destination cuối cùng thực hiện handshake và cần chứng chỉ phù hợp với SNI mà client gửi. Proxy vẫn cần cấu hình routing phù hợp với SNI nếu nó định tuyến dựa trên tên.

### TLS re-encryption

Proxy giải mã kết nối phía client rồi thiết lập kết nối TLS mới tới backend. Hai kết nối có thể có hostname, certificate chain, trust store và policy TLS khác nhau. Việc client xác minh chứng chỉ frontend thành công không chứng minh proxy cũng tin cậy chứng chỉ backend.

Trước khi chuyển đích, cần lập bản đồ các đoạn TLS và xác định ai cấp, ai cài, ai gia hạn và ai xác minh chứng chỉ ở mỗi đoạn.

## 8. Điều gì thay đổi khi chuyển destination?

Destination có thể là hostname mới, IP mới, load balancer mới, ingress mới, API gateway mới, database endpoint mới hoặc một cụm dịch vụ ở vùng khác.

Một thay đổi như vậy có thể ảnh hưởng tới:

- DNS record và thời gian cache DNS.
- Hostname mà client dùng để kết nối.
- SNI gửi trong TLS handshake.
- SAN của certificate server.
- Certificate chain và CA trust.
- TLS version, cipher suite và ALPN.
- Yêu cầu mTLS và trust bundle hai chiều.
- TLS termination point và backend routing.
- Firewall, egress policy và proxy.
- Connection pool hoặc kết nối dài hạn đang giữ destination cũ.

Cần phân biệt hostname công khai với hostname nội bộ. Ví dụ, người dùng kết nối tới api.example.com nhưng load balancer gọi backend bằng payments-api.service.internal. Nếu đoạn kết nối backend dùng TLS, proxy phải xác minh chứng chỉ theo hostname mà nó thực sự dùng cho đoạn đó. Việc certificate frontend hợp lệ không đảm bảo certificate backend cũng hợp lệ.

### CNAME không thay thế hostname verification

Giả sử api.example.com là CNAME trỏ tới lb-new.provider.example.net. Client vẫn kết nối bằng api.example.com, do đó certificate cần phù hợp với api.example.com theo hostname verification. DNS đích cuối cùng không tự thay hostname mà client dùng để xác minh.

Nếu ứng dụng được đổi cấu hình để gọi trực tiếp lb-new.provider.example.net, hostname được xác minh sẽ khác và chứng chỉ phải đáp ứng tên mới đó. Thay đổi DNS và thay đổi URL ứng dụng là hai hành động khác nhau.

## 9. Chuẩn bị chứng chỉ cho destination mới

Trước khi chuyển traffic, cần xác minh certificate của destination mới từ đúng góc nhìn của client production.

Checklist chứng chỉ:

1. Chứng chỉ được cấp cho đúng hostname hoặc IP mà client sẽ xác minh.
2. SAN có chứa đầy đủ tên cần dùng, bao gồm alias nếu client kết nối bằng alias.
3. Chứng chỉ còn trong thời hạn hiệu lực.
4. Server gửi đủ intermediate certificate.
5. Chuỗi chữ ký kết thúc ở CA mà runtime client tin cậy.
6. Key Usage và Extended Key Usage phù hợp với vai trò server hoặc client.
7. Private key tương ứng có sẵn tại TLS termination point và được bảo vệ.
8. Phiên bản TLS và cipher suite tương thích với các client cần hỗ trợ.
9. Nếu dùng mTLS, CA và danh tính client được hai phía tin cậy.
10. Cơ chế gia hạn và cảnh báo hết hạn đã được xác nhận.

Cần kiểm tra thời gian hệ thống của client và server. Đồng hồ sai có thể khiến chứng chỉ bị xem là chưa có hiệu lực hoặc đã hết hạn dù ngày trên chứng chỉ có vẻ đúng.

### Kiểm tra từ môi trường triển khai

Có thể dùng OpenSSL để xem chứng chỉ server, chain và kết quả xác minh hostname. Ví dụ:

~~~bash
openssl s_client \
  -connect api-new.example.com:443 \
  -servername api-new.example.com \
  -verify_hostname api-new.example.com \
  -showcerts \
  -verify_return_error
~~~

Các tùy chọn có thể khác nhau tùy phiên bản OpenSSL. Cần chạy từ môi trường có network path và trust store tương tự workload production. Kết quả thành công từ laptop không thay thế việc kiểm tra từ container hoặc cluster đích.

Để xem thông tin một file certificate:

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Có thể dùng curl để xác minh kết nối HTTPS và xem chi tiết handshake:

~~~bash
curl --verbose https://api-new.example.com/health
~~~

Không thêm tùy chọn bỏ qua xác minh chứng chỉ như --insecure để làm cho kiểm tra thành công. Nếu cần chẩn đoán private CA, hãy cung cấp đúng CA bundle cho công cụ kiểm tra theo chính sách thay vì tắt kiểm tra danh tính.

## 10. Chuyển endpoint mà không làm gián đoạn TLS

Một lần chuyển đích an toàn cần phối hợp DNS, certificate, routing và client configuration. Một quy trình điển hình:

### Giai đoạn 1: Chuẩn bị đích mới

- Cấp certificate có SAN phù hợp với hostname dự kiến.
- Cài certificate chain và private key tại TLS termination point.
- Cấu hình SNI routing, listener, TLS version và ALPN.
- Chuẩn bị CA trust bundle nếu dùng private CA hoặc mTLS.
- Xác minh backend, firewall, DNS và capacity.

### Giai đoạn 2: Kiểm tra tương thích

- Kiểm tra handshake và hostname verification từ từng loại client.
- Kiểm tra trust store trong container, runtime hoặc workload.
- Kiểm tra mTLS theo cả hai chiều nếu có.
- Chạy smoke test và kiểm thử nghiệp vụ không gây side effect.
- Kiểm tra chứng chỉ qua toàn bộ chuỗi proxy tới backend.

### Giai đoạn 3: Chuyển một phần traffic

- Dùng canary, weighted routing hoặc một nhóm client thử nghiệm.
- Giữ nguyên hostname nếu kiến trúc cho phép để tránh phải đổi SAN trên toàn bộ client.
- Theo dõi handshake error, certificate validation error, TLS alert và tỷ lệ request thành công.
- Xác minh connection mới thực sự đi tới destination mới.

### Giai đoạn 4: Mở rộng và hoàn tất

- Tăng traffic theo từng bước khi các chỉ số đạt ngưỡng.
- Theo dõi client cũ, client mới và kết nối dài hạn.
- Xác nhận không còn consumer cần destination cũ.
- Chỉ sau đó mới thu hồi certificate, CA trust hoặc hạ tầng cũ theo kế hoạch.

~~~mermaid
flowchart TD
    A["Xác định hostname và destination mới"] --> B["Cấp và cài certificate"]
    B --> C["Cấu hình SNI, TLS và trust"]
    C --> D["Kiểm tra chain, SAN và handshake từ client"]
    D --> E{"Tương thích?"}
    E -->|Không| F["Sửa certificate, trust hoặc TLS policy"]
    F --> D
    E -->|Có| G["Mở canary traffic"]
    G --> H["Theo dõi TLS error và request metrics"]
    H --> I{"Các ngưỡng đạt?"}
    I -->|Không| J["Dừng chuyển và quay về đích ổn định"]
    I -->|Có| K["Tăng dần traffic"]
    K --> L["Xác nhận mọi client đã chuyển"]
    L --> M["Ngừng destination cũ theo kế hoạch"]
~~~

Nếu giữ nguyên hostname và chỉ thay IP phía sau DNS hoặc load balancer, client có thể tiếp tục xác minh cùng SAN và SNI. Tuy nhiên, đích mới vẫn phải trình chứng chỉ hợp lệ cho hostname đó. Cách này thường giảm số thay đổi cần thực hiện trên client.

## 11. DNS, TTL và kết nối đang mở

DNS thay đổi không đồng nghĩa mọi client lập tức kết nối tới IP mới. Resolver, runtime và thư viện có thể cache kết quả theo TTL hoặc có chính sách cache riêng. Một số connection pool giữ kết nối TCP/TLS hiện tại lâu hơn thời gian DNS TTL.

Khi chuyển đích, cần xét:

- TTL của DNS record trước và trong quá trình chuyển.
- DNS cache trong hệ điều hành, runtime và thư viện.
- Connection pool và keep-alive.
- HTTP/2 connection hoặc WebSocket đang tồn tại.
- Retry và reconnect behavior của client.
- Thời gian drain kết nối tới đích cũ.

Một client có thể tiếp tục dùng kết nối TLS đã thiết lập tới server cũ sau khi DNS đã đổi. Ngược lại, client mới có thể tới server mới trong khi client khác vẫn dùng server cũ. Vì vậy, giai đoạn chuyển tiếp cần giữ tương thích giữa hai đích trong khoảng thời gian cần thiết.

Nếu đổi hostname trong cấu hình ứng dụng, cần xác định connection pool có được tạo lại không. Thay URL trong file không tự làm các connection TLS hiện hữu chuyển sang destination mới.

## 12. Gia hạn và xoay vòng chứng chỉ

Chứng chỉ có thời hạn. Gia hạn cần được thực hiện trước ngày hết hạn và phải bảo đảm các client tin cậy issuer mới.

Một quy trình rotation thường gồm:

1. Cấp certificate mới với SAN và mục đích sử dụng phù hợp.
2. Xác minh chain, hostname, thời hạn và private key.
3. Cài certificate mới ở TLS termination point.
4. Nếu dùng CA mới, phân phối trust bundle mới tới client trước khi chuyển server certificate.
5. Chuyển server sang certificate mới theo cơ chế reload hoặc rolling update.
6. Kiểm tra handshake từ các nhóm client.
7. Theo dõi lỗi xác minh và thời gian còn hiệu lực.
8. Chỉ loại bỏ CA hoặc certificate cũ khi không còn client cần nó.

Nếu server chuyển sang CA mới trước khi client trust store được cập nhật, client sẽ từ chối kết nối. Nếu client xóa CA cũ trước khi tất cả server đã chuyển, các server còn dùng certificate cũ sẽ bị từ chối.

Với private CA, việc phân phối trust bundle và xoay vòng CA cần có kế hoạch riêng. Không nên gộp thay đổi CA root, hostname, endpoint và TLS policy vào một lần nếu không cần thiết vì sẽ khó xác định nguyên nhân khi kết nối thất bại.

## 13. Certificate pinning và giới hạn tương thích

Một số client dùng certificate pinning hoặc public-key pinning: chúng chỉ chấp nhận chứng chỉ hoặc public key đã được cấu hình trước. Pinning có thể giảm một số rủi ro giả mạo CA, nhưng làm thay đổi certificate phức tạp hơn.

Khi chuyển destination hoặc gia hạn certificate, cần kiểm tra:

- Pin đang áp dụng cho leaf certificate, public key hay CA.
- Certificate mới có giữ public key hay dùng key mới.
- Có pin dự phòng (backup pin) hợp lệ không.
- Client có cơ chế cập nhật pin an toàn không.
- Có thể phát hành client update trước khi server thay certificate không.

Nếu pin chỉ chấp nhận một leaf certificate cũ, certificate mới có thể bị từ chối dù được CA hợp lệ ký và hostname khớp. Không nên vô hiệu hóa pinning tùy tiện; cần theo đúng quy trình cập nhật pin và phát hành client.

## 14. Những lỗi TLS thường gặp khi chuyển đích

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Certificate name mismatch | SAN không chứa hostname client sử dụng | Kiểm tra URL, SNI và SAN |
| Unknown CA hoặc unable to get local issuer | Thiếu intermediate hoặc CA chưa có trong trust store | Kiểm tra chain server gửi và trust bundle của client |
| Certificate expired/not yet valid | Chứng chỉ hết hạn hoặc đồng hồ sai | Kiểm tra dates và đồng hồ hệ thống |
| TLS handshake failure | Không có phiên bản TLS/cipher chung hoặc lỗi cấu hình handshake | So sánh TLS policy, cipher, key type và runtime |
| Server trả certificate mặc định | SNI thiếu hoặc sai; virtual host routing chưa đúng | Kiểm tra ClientHello SNI và cấu hình listener |
| mTLS bad certificate | Client certificate không hợp lệ hoặc server không tin cậy issuer | Kiểm tra client chain, EKU, expiry và trust của server |
| Hoạt động trên máy cá nhân nhưng lỗi trong Pod | Trust store, DNS, proxy hoặc runtime khác nhau | Kiểm tra từ container và network path production |
| Chỉ một số request còn đi tới đích cũ | DNS cache hoặc connection pool chưa được làm mới | Kiểm tra resolver, keep-alive và connection draining |
| TLS thành công nhưng HTTP/2 không hoạt động | ALPN hoặc cấu hình proxy/backend không tương thích | Kiểm tra protocol negotiation và route |
| Client có pinning từ chối certificate mới | Pin không được cập nhật | Kiểm tra pin policy và kế hoạch client release |

Lỗi TLS nên được chẩn đoán theo tầng. Bắt đầu bằng DNS và TCP, sau đó kiểm tra TLS handshake, certificate chain, hostname, mTLS và cuối cùng là giao thức ứng dụng. Cách này giúp tránh nhầm lỗi HTTP hoặc routing với lỗi xác minh chứng chỉ.

## 15. Không tắt xác minh TLS để xử lý sự cố

Khi chuyển destination, cách xử lý nguy hiểm là tắt certificate verification hoặc hostname verification để request tiếp tục chạy. Việc này loại bỏ khả năng client xác minh danh tính server, tạo điều kiện cho kết nối bị chuyển hướng tới endpoint giả mạo hoặc bị can thiệp.

Không nên dùng các cách sau trong production:

- Tắt kiểm tra chứng chỉ hoặc hostname.
- Tin cậy mọi certificate bất kể issuer.
- Đưa certificate leaf không được kiểm soát vào trust store như một cách chữa cháy.
- Dùng chung private key giữa nhiều môi trường mà không có lý do và kiểm soát.
- Bỏ qua cảnh báo hết hạn hoặc sai SAN.
- Hạ TLS policy xuống phiên bản yếu chỉ để tương thích với client chưa được cập nhật.

Cách xử lý đúng là sửa certificate, chain, SAN, trust store, SNI hoặc TLS policy theo yêu cầu thực tế. Nếu cần chuyển về destination cũ để khôi phục dịch vụ, hãy dùng endpoint và certificate đã được xác minh trước đó.

## 16. Checklist trước khi chuyển destination

Trước khi thay đổi endpoint, nhóm nên xác nhận:

- Hostname mà client sẽ sử dụng đã được xác định chính xác chưa?
- Destination mới có certificate chứa SAN phù hợp không?
- Nếu dùng IP trực tiếp, certificate có IP SAN tương ứng không?
- SNI có được gửi và route đúng virtual host không?
- Server có gửi đủ certificate chain không?
- CA gốc có trong trust store của mọi runtime client không?
- Certificate còn hiệu lực và có Key Usage/EKU phù hợp không?
- TLS version, cipher suite và ALPN có tương thích không?
- Nếu dùng mTLS, hai phía có trust đúng CA và client identity không?
- TLS termination point và từng đoạn re-encryption đã được xác định chưa?
- DNS TTL, cache và connection pool đã được tính tới chưa?
- Certificate pinning hoặc custom trust policy có được dùng không?
- Kiểm thử đã chạy từ đúng môi trường production-like chưa?
- Có metric và log để nhận biết handshake failure không?
- Có thể chuyển lại destination cũ trong khi certificate cũ còn hợp lệ không?

Sau khi chuyển:

- Xác nhận client mới kết nối đúng destination và hostname.
- Theo dõi TLS handshake error, certificate validation error và HTTP error.
- Kiểm tra cả client cũ, client mới và kết nối dài hạn.
- Xác nhận mTLS và quyền truy cập vẫn đúng.
- Xác nhận traffic đã rời destination cũ trước khi thu hồi chứng chỉ hoặc hạ hạ tầng.
- Ghi nhận certificate serial/fingerprint, endpoint, cấu hình TLS và thời điểm chuyển đổi mà không lưu private key hoặc secret vào log.

## 17. Ví dụ: chuyển API sang load balancer mới

Một dịch vụ đang phục vụ tại api.example.com qua load balancer cũ. Nhóm muốn chuyển traffic sang load balancer mới để thay đổi vùng triển khai.

Client tiếp tục gọi api.example.com. DNS được cập nhật để một phần truy vấn trả về địa chỉ load balancer mới. Vì hostname client sử dụng vẫn là api.example.com, load balancer mới phải trình certificate có SAN chứa api.example.com. Nó cũng cần gửi đủ intermediate certificate và hỗ trợ TLS policy mà các client đang dùng.

Trước khi chuyển traffic, nhóm kiểm tra handshake từ một Pod staging có cùng runtime và trust store với production. Sau đó, nhóm dùng một tỷ lệ traffic nhỏ để xác minh:

- SNI là api.example.com.
- Certificate chain được xác minh thành công.
- Hostname verification đạt.
- TLS version và ALPN phù hợp.
- Request tới backend thành công.
- Metric TLS error và HTTP error không tăng.
- Client mTLS, nếu có, vẫn được xác thực.

Khi các chỉ số ổn định, nhóm tăng tỷ lệ traffic. Trong thời gian chuyển tiếp, load balancer cũ vẫn hoạt động để phục vụ client còn cache DNS hoặc giữ kết nối cũ. Chỉ sau khi xác nhận không còn traffic cần thiết tới đích cũ, nhóm mới ngừng nó và thu hồi certificate theo chính sách.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant DNS as DNS
    participant Old as Load Balancer cũ
    participant New as Load Balancer mới
    participant B as Backend
    C->>DNS: Resolve api.example.com
    DNS-->>C: IP của đích mới theo tỷ lệ chuyển
    C->>New: TLS ClientHello với SNI api.example.com
    New-->>C: Certificate có SAN api.example.com
    C->>C: Xác minh chain và hostname
    C->>New: HTTPS request
    New->>B: Chuyển request tới backend
    B-->>New: Response
    New-->>C: HTTPS response
    Note over Old,New: Đích cũ tiếp tục phục vụ client còn cache hoặc connection đang mở
~~~

Ví dụ này cho thấy giữ nguyên hostname có thể giảm thay đổi phía client, nhưng destination mới vẫn phải đáp ứng đầy đủ hợp đồng TLS. DNS, SNI, SAN, certificate chain và cấu hình backend cần được xác minh như một chuỗi thống nhất.

## 18. Kết nối TLS với quyết định triển khai

TLS và chứng chỉ không phải chi tiết phụ của cấu hình mạng. Chúng là điều kiện để client xác minh đúng đích và trao đổi dữ liệu an toàn. Khi chuyển destination, một thay đổi nhỏ ở DNS hoặc URL có thể làm thay đổi hostname verification, SNI, certificate chain, trust store hoặc chính sách mTLS.

Nhóm cần xác định hostname thực tế mà mỗi client sử dụng, nơi TLS kết thúc, certificate được trình ở từng đoạn và CA mà từng phía tin cậy. Sau đó kiểm tra tương thích từ môi trường triển khai, chuyển traffic theo từng bước, theo dõi lỗi handshake và giữ đích cũ cho tới khi client đã chuyển hoàn toàn.

Khi certificate, hostname và TLS policy được quản lý cùng kế hoạch rollout, nhóm có thể thay load balancer, gateway, API endpoint hoặc vùng triển khai mà vẫn duy trì xác thực danh tính, bảo mật đường truyền và khả năng khôi phục khi đích mới không tương thích.

