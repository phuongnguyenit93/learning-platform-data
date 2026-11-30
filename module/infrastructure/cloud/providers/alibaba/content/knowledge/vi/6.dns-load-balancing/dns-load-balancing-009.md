# Kết thúc TLS và quản lý chứng chỉ trên load balancer

Khi người dùng truy cập `https://api.example.com`, trình duyệt cần xác nhận danh tính máy chủ và thiết lập phiên TLS trước khi gửi HTTP request. Trong kiến trúc Alibaba Cloud, điểm kết thúc TLS có thể là **Application Load Balancer (ALB)**, **Network Load Balancer (NLB)** với listener TCPSSL, **Classic Load Balancer (CLB)** với HTTPS listener, hoặc chính **backend ECS/ACK** nếu chọn truyền TLS xuyên qua load balancer. Vị trí kết thúc TLS quyết định nơi đặt chứng chỉ, ai quản lý khóa riêng, mức bảo vệ giữa các chặng mạng và cách kiểm tra sự cố.

Bài học này thuộc chương **DNS và cân bằng tải** của module **CLOUD_PROVIDERS_ALIBABA**. Module hướng dẫn xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ account/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, giám sát và kiểm soát chi phí. Tình huống xuyên suốt là một ứng dụng API chạy trên ECS hoặc ACK, phục vụ tên miền `api.example.com` qua ALB với HTTPS, có hai backend và quy trình thay chứng chỉ không làm gián đoạn người dùng.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Diễn giải **TLS handshake**, quan hệ giữa tên miền DNS, **SNI**, chứng chỉ X.509, chuỗi CA và **HTTP Host**.
2. So sánh **TLS termination**, **TLS passthrough** và **TLS re-encryption** ở các load balancer Alibaba Cloud.
3. Chọn đúng sản phẩm/listener: **ALB HTTPS**, **NLB TCPSSL** hoặc **CLB HTTPS**; hiểu giới hạn của backend protocol và loại instance.
4. Chuẩn bị, cấp phát hoặc tải chứng chỉ lên **Certificate Management Service**, gắn chứng chỉ mặc định và chứng chỉ bổ sung cho listener, kiểm tra TLS security policy.
5. Triển khai HTTPS từ client đến load balancer, bật HTTPS đến backend khi cần và bảo vệ metadata của request khi chuyển tiếp.
6. Thiết kế **đổi chứng chỉ, giám sát hạn sử dụng, rollback và kiểm thử không gián đoạn**; phân biệt gia hạn gói dịch vụ với cấp/triển khai chứng chỉ mới.
7. Dùng `openssl`, `curl`, Log Service và CloudMonitor để chẩn đoán lỗi hostname, chain, TLS protocol, handshake, 502 và backend health check.
8. Xây dựng checklist least privilege, phân quyền khóa riêng, ghi log và đánh giá chi phí triển khai.

## 2. TLS bảo vệ điều gì?

**Transport Layer Security (TLS)** bảo vệ dữ liệu đang truyền trên một kết nối mạng. Khi client kết nối HTTPS, các bước chính là:

1. Client gửi **ClientHello**, thông báo các phiên bản TLS/cipher được hỗ trợ và tên máy chủ qua **SNI** (nếu client hỗ trợ).
2. Điểm kết thúc TLS chọn giao thức/cipher đáp ứng **TLS security policy**, rồi trình bày **server certificate** và bằng chứng sở hữu private key.
3. Client kiểm tra **chuỗi tin cậy**, thời hạn, tên miền trong Subject Alternative Name (**SAN**) và các điều kiện xác thực liên quan.
4. Hai phía hoàn thành trao đổi khóa, tạo session keys và gửi HTTP được mã hóa qua kết nối TLS.

Trong mô hình TLS một chiều, **client xác thực server**. Với **mutual TLS (mTLS)**, server còn yêu cầu client trình bày **client certificate** do CA được tin cậy cấp. mTLS là kiểm soát danh tính lớp transport; ứng dụng vẫn cần kiểm tra authorization của user/API.

**TLS termination** là điểm mà bản mã TLS từ client được giải mã và trở thành HTTP request hoặc dữ liệu TCP rõ trong nội bộ sản phẩm. Nó giúp load balancer kiểm tra host/path/header, áp dụng forwarding rule và phân phối backend; mặt khác tạo **ranh giới tin cậy** mới giữa load balancer và backend.

### Chứng chỉ, khóa và hostname

| Thành phần | Vai trò | Kiểm tra quan trọng |
|---|---|---|
| **Server certificate** | Chứng minh tên miền/danh tính dịch vụ | SAN chứa hostname truy cập; chưa hết hạn |
| **Private key** | Chứng minh load balancer sở hữu khóa tương ứng | Lưu an toàn trong dịch vụ quản lý chứng chỉ; không đưa vào Git |
| **Certificate chain** | Liên kết chứng chỉ server qua intermediate CA đến trust anchor của client | Chain đúng, client tin cậy CA |
| **SNI** | Tên host client gửi trong TLS ClientHello | Chọn chứng chỉ phù hợp trên listener có nhiều domain |
| **HTTP Host / :authority** | Host của HTTP request sau TLS handshake | Dùng để định tuyến Layer 7, có thể khác SNI nếu client gửi không nhất quán |
| **TLS security policy** | Danh sách version/cipher mà listener chấp nhận | Không bật giao thức yếu ngoài yêu cầu thực tế |

**Lưu ý:** tạo bản ghi DNS **không** đồng nghĩa tạo SSL certificate. DNS dẫn client tới load balancer; certificate xác minh hostname mà client muốn truy cập. Cả hai phải phù hợp nhưng là hai hệ thống độc lập.

## 3. Ba cách đặt điểm kết thúc TLS

~~~mermaid
flowchart TB
  subgraph T1["A. Termination tại load balancer"]
    C1["Client HTTPS"] -->|TLS| LB1["ALB: giải mã TLS"]
    LB1 -->|HTTP| B1["ECS / ACK backend"]
  end
  subgraph T2["B. Re-encryption qua hai chặng"]
    C2["Client HTTPS"] -->|TLS phiên 1| LB2["ALB: kết thúc TLS"]
    LB2 -->|TLS phiên 2| B2["HTTPS backend"]
  end
  subgraph T3["C. Passthrough"]
    C3["Client HTTPS"] -->|TCP chứa TLS| LB3["NLB/CLB TCP listener"]
    LB3 -->|TCP chứa TLS| B3["Backend: kết thúc TLS"]
  end
~~~

| Mô hình | Điểm có private key của domain public | Chặng LB → backend | Khi nên dùng | Đánh đổi |
|---|---|---|---|---|
| **TLS termination** | Load balancer | HTTP/TCP rõ | App Layer 7 cần rule host/path, vận hành đơn giản trong mạng đã kiểm soát | Mã hóa chỉ đến LB; mạng sau LB cần bảo vệ riêng |
| **TLS re-encryption** | LB và backend có chứng chỉ riêng | HTTPS/TLS phiên thứ hai | Dữ liệu nhạy cảm, yêu cầu mã hóa đến backend | Backend phải hỗ trợ HTTPS, phải quản lý/kiểm tra thêm chứng chỉ |
| **TLS passthrough** | Backend (LB không giải mã) | TLS gốc đi qua TCP | Cần TLS end-to-end ở backend, ứng dụng/protocol đặc biệt | L4 không đọc được HTTP Host/path; certificate phân tán ở backend |

**Đừng nhầm re-encryption với passthrough.** Ở re-encryption, **client ↔ ALB** và **ALB ↔ backend** là **hai phiên TLS khác nhau**; ALB có quyền nhìn và sửa HTTP request theo các rule cấu hình. Với passthrough, TCP listener chỉ chuyển tiếp dòng byte mã hóa đến backend, không biết URL/path.

### Ví dụ khi chọn mô hình

Một website thương mại điện tử có routing `/api/*` sang backend A và `/admin/*` sang backend B nên dùng **ALB HTTPS** vì cần tính năng Layer 7. Khi chính sách an ninh yêu cầu mã hóa nội bộ, cấu hình backend server group là **HTTPS** nếu edition và server group hỗ trợ.

Một hệ thống TCP không dùng HTTP nhưng cần offload TLS tập trung có thể dùng **NLB TCPSSL**; NLB kết thúc TLS rồi chuyển **TCP không mã hóa** đến TCP backend. Nếu yêu cầu private key chỉ nằm tại backend, cân nhắc **NLB TCP listener passthrough** và cấu hình TLS trên từng backend.

## 4. Chọn ALB, NLB hay CLB

Alibaba Cloud có nhiều sản phẩm Server Load Balancer. Tính năng TLS phụ thuộc **sản phẩm, listener protocol, edition và region**.

| Sản phẩm và listener | Vị trí TLS termination | Định tuyến và backend | Ghi chú |
|---|---|---|---|
| **ALB HTTPS** | ALB giải mã HTTPS của client | Layer 7: host/path/header, HTTP backend; có thể chọn **HTTPS backend** ở edition hỗ trợ | Phù hợp web/API, chứng chỉ mặc định/bổ sung, SNI, TLS policy |
| **ALB QUIC** | ALB với QUIC/TLS theo tính năng hỗ trợ | Layer 7, backend protocol theo khả năng QUIC listener | Hạn chế mTLS và loại backend có thể khác HTTPS |
| **NLB TCPSSL** | NLB offload TLS của TCP | Layer 4, thường chuyển TCP rõ đến TCP server group | Không dùng để quyết định routing theo HTTP path |
| **NLB TCP** | Không kết thúc TLS nếu client gửi TLS | Chuyển byte TCP tới backend, backend quản lý TLS | Hợp cho passthrough; không có SNI routing Layer 7 |
| **CLB HTTPS** | CLB kết thúc TLS client | Cân bằng tải HTTP/HTTPS theo khả năng của CLB | SNI qua additional domain names; nên kiểm tra giới hạn backend |
| **CLB TCP** | Không kết thúc TLS | Chuyển TCP sang backend | Có thể dùng passthrough khi backend tự phục vụ HTTPS |

**Thông tin phiên bản cần chú ý:** theo tài liệu ALB năm 2026, **Basic ALB không hỗ trợ HTTPS backend protocol**, còn một số edition khác hỗ trợ. Việc kiểm tra loại edition và server group là bước bắt buộc trước khi chọn end-to-end HTTPS. Theo tài liệu NLB, listener **TCPSSL** thực hiện SSL offloading và server group backend cần dùng TCP.

Không mặc định rằng listener ghi “HTTPS” tức toàn bộ đường **client → backend** đã mã hóa. Phải kiểm tra cả **frontend protocol** và **backend protocol**.

## 5. Từ DNS đến HTTPS listener

Giả sử ta sở hữu domain lab `example.com` và muốn phục vụ `api.example.com`:

~~~mermaid
sequenceDiagram
  participant User as Trình duyệt
  participant DNS as DNS resolver
  participant ALB as ALB HTTPS listener :443
  participant APP as ECS/ACK backend :8080
  User->>DNS: Tra api.example.com
  DNS-->>User: ALB DNS name / địa chỉ đích
  User->>ALB: TLS ClientHello (SNI=api.example.com)
  ALB-->>User: Certificate có SAN=api.example.com
  User->>ALB: GET /orders (Host=api.example.com)
  ALB->>APP: HTTP GET /orders theo forwarding rule
  APP-->>ALB: HTTP 200 + JSON
  ALB-->>User: HTTPS 200 + JSON
~~~

**Tài nguyên cần chuẩn bị:**

- Domain và zone DNS được quản lý hợp pháp; record được trỏ tới **ALB DNS name** bằng loại record theo hướng dẫn của Alibaba Cloud DNS hoặc dịch vụ DNS đang dùng.
- ALB internet-facing (nếu người dùng bên ngoài truy cập), đúng region/VPC, các zone cần thiết và security group/network ACL phù hợp.
- Một **HTTPS listener** tại port 443; có server certificate đúng tên miền và TLS policy phù hợp.
- **Server group** có backend ECS/ACK, port HTTP/HTTPS tương ứng, health check đạt.
- Quyền RAM của operator để thao tác ALB/chứng chỉ/DNS, nhưng workload backend không cần có quyền quản lý private key của listener.

**DNS record và HTTP/TLS khác nhau:** `api.example.com` được client giải ra điểm truy cập LB; khi kết nối, client vẫn phải gửi SNI/Host phù hợp. Vì vậy record DNS đúng nhưng certificate sai hostname vẫn gây cảnh báo TLS. Ngược lại certificate hợp lệ nhưng DNS chưa trỏ về ALB thì user không đến được listener mong muốn.

### CNAME và TTL

Với ALB, thông thường đặt CNAME tới **DNS name do ALB cung cấp**, hoặc dùng alias/record tương thích theo sản phẩm DNS được chọn. **Không cố định IP của ALB vào file cấu hình ứng dụng** nếu IP không được sản phẩm cam kết ổn định. Khi cutover, giảm TTL trước thời gian chuyển đổi theo chính sách DNS, sau đó tăng lại khi ổn định.

**TTL không bảo đảm mọi client cập nhật ngay lập tức** vì cache ở resolver/OS và cơ chế của các nhà mạng có thể khác nhau. Để kiểm thử ALB mới trước khi đổi DNS đại trà, dùng `curl --resolve` để chỉ định IP đích nhưng giữ nguyên hostname/SNI.

## 6. Certificate Management Service: nơi quản lý chứng chỉ

**Certificate Management Service (CMS)** của Alibaba Cloud cung cấp quy trình mua, xin cấp, tải chứng chỉ bên ngoài lên và triển khai chúng tới các sản phẩm cloud. ALB/NLB chọn chứng chỉ **đang được quản lý trong Certificate Management Service** khi cấu hình listener; certificate được tham chiếu từ listener, còn lifecycle được quản lý tại CMS.

### 6.1. Các bước chuẩn bị certificate

1. Xác nhận quyền sở hữu tên miền `api.example.com` hoặc wildcard `*.example.com`. Kiểm tra hostname nào phải được bảo vệ, gồm root domain hoặc subdomain.
2. Chọn loại chứng chỉ và CA phù hợp với yêu cầu tổ chức (DV/OV/EV, RSA/ECC, commercial hoặc uploaded), theo sản phẩm/edition hỗ trợ.
3. Xin phát hành chứng chỉ bằng Certificate Management Service, hoàn thành **domain control validation** bằng DNS/HTTP theo phương thức CA đưa ra.
4. Đợi trạng thái **Issued**, kiểm tra thời hạn, **Subject Alternative Name** (SAN), issuer, certificate chain và mục tiêu triển khai.
5. Với chứng chỉ từ CA ngoài Alibaba Cloud, tải lên **certificate, private key và intermediate chain** đúng định dạng được yêu cầu.
6. Đặt owner, ngày dự kiến thay chứng chỉ, lịch cảnh báo và nơi đang gắn certificate ID.

**Không tải private key lên kho mã nguồn hoặc chia sẻ qua chat.** Nếu phải upload chứng chỉ bên ngoài, chỉ thực hiện qua kênh được tổ chức cho phép và cấp quyền CMS phù hợp.

### 6.2. Wildcard, SAN và trường hợp nhiều tên miền

| Certificate | Tên miền phù hợp | Lưu ý |
|---|---|---|
| `api.example.com` | Chỉ `api.example.com` | Không bao phủ `www.example.com` |
| `*.example.com` | Một cấp dưới `example.com`, ví dụ `api.example.com` | Thường **không** bao phủ apex `example.com` hoặc `v2.api.example.com` |
| SAN: `api.example.com`, `admin.example.com` | Hai hostname trong SAN | Thuận tiện cho một listener, phải quản lý quyền private key cẩn thận |
| `example.com` | Root domain | Không mặc định bao phủ mọi subdomain |

Wildcard và SAN cần phù hợp chính sách CA; không mặc định một certificate có CN đúng nhưng SAN sai vẫn được browser chấp nhận. Các client hiện đại dựa vào SAN để kiểm tra hostname.

### 6.3. Chứng chỉ public và private CA

Client Internet thông thường tin certificate do **publicly trusted CA** cấp. Backend nội bộ hoặc mTLS có thể dùng **private CA**, nhưng mọi client xác thực endpoint đó phải được cấu hình để tin CA tương ứng.

**Server certificate** dùng để xác thực load balancer với client. **CA certificate** gắn với listener mTLS dùng để xác minh client certificate. Không gắn root CA làm server certificate hoặc kỳ vọng client certificate thay cho server certificate.

## 7. Cấu hình ALB HTTPS listener: từng bước

**Kịch bản lab:** ALB công khai, domain `api.example.com`, hai backend ECS cung cấp HTTP `:8080`; health check tại `/health`. Nếu môi trường sử dụng ACK, có thể dùng ingress controller tích hợp ALB nhưng logic certificate/listener vẫn cần kiểm tra thực tế.

### Bước 1 — Tạo/kiểm tra server group

Từ **ALB → Server Groups**, chọn VPC của backend, tạo server group có backend protocol **HTTP**, chọn thuật toán điều phối và đăng ký backend IP/instance + port `8080`. Đảm bảo:

- ALB có đường mạng và policy để truy cập backend.
- Security group phía backend cho phép traffic của ALB theo hướng dẫn triển khai; không mở backend trực tiếp Internet chỉ để vượt qua lỗi health check.
- Health check dùng HTTP GET hoặc HEAD tới `/health`, mã `2xx` hoặc `3xx` theo cấu hình.
- Backend phục vụ đúng protocol mà server group đã chọn.

### Bước 2 — Tạo listener HTTPS

Trong **ALB → Instances → chọn instance → Listeners → Create Listener**:

1. Chọn **HTTPS**, port `443`.
2. Chọn **server certificate** đã phát hành/upload trong Certificate Management Service, có SAN cho `api.example.com`.
3. Chọn **TLS security policy** được tổ chức chấp thuận. Với client hiện đại, nên ưu tiên TLS 1.2/1.3 theo khả năng và yêu cầu tương thích; không giữ TLS 1.0/1.1 nếu không có lý do nghiệp vụ được phê duyệt.
4. Nếu cần **mTLS**, bật tùy chọn theo edition HTTPS listener hỗ trợ, chọn CA certificate phù hợp và kiểm tra client certificates.
5. Liên kết server group HTTP `:8080`; xem lại forwarding rules và health checks.
6. Xác nhận tạo listener, đợi trạng thái cập nhật, kiểm tra DNS và kết nối từ bên ngoài.

**Thay đổi certificate có thể có độ trễ hiệu lực ngắn.** Với các bước xoay vòng production, kiểm thử nhiều kết nối mới sau khi listener cập nhật, theo dõi lỗi handshake và không coi một browser cache là bằng chứng duy nhất.

### Bước 3 — Thêm HTTP listener và chuyển hướng

Tạo **HTTP listener port 80** và dùng **redirect rule sang HTTPS listener 443** nếu tất cả nội dung cần HTTPS. Redirect là **HTTP response 3xx** yêu cầu client truy cập lại bằng HTTPS; nó **không mã hóa request HTTP đầu tiên**. Khi đã kiểm thử, cân nhắc **HSTS** theo chính sách web và ảnh hưởng đến subdomain/rollback.

Tránh tạo vòng lặp redirect, nhất là khi backend ứng dụng tự redirect HTTP→HTTPS nhưng không nhận đúng header scheme từ ALB.

### Bước 4 — Kiểm tra HTTPS và backend

Thử:

~~~bash
# Phân tích TLS/HTTP; -I để chỉ lấy header, không in dữ liệu nhạy cảm.
curl -Iv https://api.example.com/health

# Phát sinh một request GET có giới hạn thời gian và hiện mã trạng thái.
curl --connect-timeout 5 --max-time 15 -sS \
  -o /dev/null -w '%{http_code}\n' \
  https://api.example.com/health

# Xem HTTP -> HTTPS redirect
curl -I http://api.example.com/health
~~~

Lưu ý `-I` gửi HEAD, nên backend/health endpoint phải hỗ trợ HEAD hoặc trả lời đúng. Với endpoint chỉ nhận GET, dùng lệnh `curl` thứ hai.

**Kết quả đúng:** client xác minh certificate và hostname, yêu cầu đi qua listener 443, backend hoạt động, health check Healthy. HTTP listener có redirect về HTTPS; backend không lộ IP/port công khai nếu không cần.

## 8. Multi-domain HTTPS: chứng chỉ mặc định, SNI và forwarding rules

Một ALB có thể phục vụ cùng lúc:

- `api.example.com` → API service.
- `admin.example.com` → Admin service.
- `www.example.com` → Frontend service.

**SNI** cho ALB biết hostname để chọn **certificate** trong quá trình TLS handshake, trước khi có HTTP request. Sau đó **HTTP Host/route rule** quyết định backend server group. Hai cơ chế này độc lập về thời điểm và trách nhiệm.

Ví dụ cấu hình logic:

| Hostname | Chứng chỉ có SAN tương ứng | Forwarding rule | Backend |
|---|---|---|---|
| `api.example.com` | cert-api | Host = API, path = `/api/*` nếu cần | API server group |
| `admin.example.com` | cert-admin | Host = admin | Admin server group |
| `www.example.com` | cert-www | Host = www | Web server group |

### 8.1. Certificate mặc định và certificate bổ sung

- HTTPS listener có **default server certificate**.
- Có thể gắn **additional certificates** cho nhiều hostname.
- Khi client gửi SNI khớp certificate, ALB chọn certificate theo logic matching của sản phẩm; **exact hostname match** ưu tiên hơn wildcard trong điều kiện tương ứng.
- Nếu không có chứng chỉ phù hợp hoặc client không gửi SNI, ALB có thể trả **default certificate**, khiến client báo **hostname mismatch**.

Với ALB, quản lý tại **Listener → Manage Certificates** hoặc các API như `AssociateAdditionalCertificatesWithListener`, `DissociateAdditionalCertificatesFromListener`, `ListListenerCertificates`. **Không xóa certificate của một hostname khi DNS vẫn dẫn traffic tới listener đó**, vì các kết nối mới có thể rơi về default cert và lỗi xác minh domain.

### 8.2. SNI không phải HTTP Host

Đây là lỗi tư duy phổ biến: “đã có Host rule thì certificate tự đúng”. Trình duyệt kiểm tra certificate **trước** khi gửi HTTP Host. Nếu cert không khớp, request có thể bị chặn tại TLS handshake; forwarding rule chưa có cơ hội xử lý.

Với cùng IP của ALB, có thể dùng `openssl s_client -servername api.example.com` để kiểm tra certificate dành cho API; lặp với `admin.example.com` để xác định SNI mapping.

## 9. TLS security policy, phiên bản giao thức và cipher

**TLS policy** xác định các phiên bản TLS và cipher suites mà listener có thể thương lượng với client. Nó là một phần của **định mức bảo mật và tính tương thích**, không chỉ là tùy chọn hiệu năng.

### 9.1. Chọn policy có căn cứ

| Mục tiêu | Khuyến nghị thực hiện |
|---|---|
| Client hiện đại | Bật TLS 1.2/1.3 theo hỗ trợ của edition/listener |
| Chứng chỉ với thuật toán hiện đại | Dùng RSA/ECDSA theo CA, client và khả năng chọn cert của ALB |
| Tránh bộ mã yếu | Kiểm tra policy của listener, bỏ cipher/protocol yếu khi có thể |
| Môi trường đặc thù có client cũ | Kiểm kê client thật trước khi thắt chặt policy; chuẩn bị kế hoạch chuyển đổi |
| Môi trường compliance | Đối chiếu tiêu chuẩn nội bộ/khách hàng, chọn policy predefined hoặc custom nếu edition hỗ trợ |

Ví dụ: nếu nâng từ policy chấp nhận TLS 1.0/1.1 lên chỉ TLS 1.2+, một client rất cũ có thể báo handshake failure, dù certificate vẫn còn hạn. Vì vậy cần thử nghiệm từ **các loại client đại diện**, không chỉ một phiên bản Chrome.

**Edition ảnh hưởng tính năng:** tài liệu ALB 2026 mô tả ALB Extensible Edition có giới hạn với custom TLS policy; hãy kiểm tra chính sách thực tế được phép chọn, không mặc định mọi edition đều có cùng bộ custom policy.

### 9.2. TLS handshake và HTTP lỗi khác nhau

- **Handshake failure:** Client và listener không thỏa thuận được version/cipher, hostname/cert chain lỗi hoặc yêu cầu mTLS chưa thỏa; thường **không có HTTP status code**.
- **HTTP 404/403:** TLS đã thành công đủ để gửi HTTP; kiểm tra routing, WAF, application authorization và rule.
- **HTTP 502:** ALB không giao tiếp thành công với backend hoặc backend trả phản hồi không hợp lệ; nếu server group chọn HTTPS nhưng backend thực tế phục vụ HTTP, ALB có thể gặp **TLS handshake failure ở chặng backend**.
- **HTTP 504:** Timeout ở chặng upstream/response; kiểm tra backend health, route, protocol và timeout.

Để chẩn đoán đúng, phải biết lỗi xảy ra ở **client ↔ ALB** hay **ALB ↔ backend**.

## 10. End-to-end HTTPS: mã hóa lại đến ECS/ACK

Với ứng dụng chứa dữ liệu nhạy cảm, có thể cấu hình **ALB HTTPS listener → HTTPS backend server group** ở edition hỗ trợ. Backend ECS/Pod phải tự phục vụ HTTPS trên port phù hợp, có certificate và private key riêng theo cách tổ chức quản lý.

~~~mermaid
flowchart LR
  C["Client"] -->|"TLS A: cert api.example.com"| LB["ALB HTTPS listener :443"]
  LB -->|"TLS B: backend HTTPS"| BE["ECS / ACK :8443"]
  LB --> HC["Health check HTTPS hoặc TCP"]
~~~

### 10.1. Chuẩn bị server group HTTPS

1. Backend thật sự lắng nghe HTTPS trên port `8443` hoặc `443` và hoàn tất TLS handshake.
2. Tạo **ALB Server Group**, chọn **Backend Protocol: HTTPS**; xác nhận edition hỗ trợ.
3. Gắn ECS/backend IP vào nhóm, đặt đúng port TLS.
4. Cấu hình health check phù hợp, ví dụ HTTPS GET `/health` nếu edition hỗ trợ; nếu không, dùng loại health check được phép và hiểu giới hạn kiểm tra.
5. Gắn server group vào HTTPS listener của ALB và kiểm tra cả hai chặng.

**Không tự giả định ALB xác thực backend certificate giống trình duyệt.** Bảo mật “có mã hóa đường truyền” và “xác minh danh tính backend” là hai yêu cầu khác nhau; phải tra cứu chính xác hành vi xác thực server certificate, SNI, CA trust và hostname của phiên bản ALB đang dùng. Khi chính sách bắt buộc mutual authentication hoặc xác thực backend ở lớp ứng dụng, cần thiết kế thêm kiểm soát phù hợp với nền tảng.

### 10.2. Xử lý header nguyên gốc của client

Khi backend nhận HTTP/HTTPS request qua ALB, backend có thể cần thông tin scheme/IP/host ban đầu để tạo callback URL, cookie và redirect. Các header thường gặp:

- `X-Forwarded-For` hoặc header client IP tương ứng.
- `X-Forwarded-Proto` (HTTPS ở phía client).
- `Host` hoặc `X-Forwarded-Host` tùy routing.
- Các header tracing/request ID nếu được cấu hình.

Backend **chỉ nên tin forwarded headers do proxy tin cậy ghi/chuẩn hóa**, vì client có thể tự gửi header giả nếu đường vào backend không bị giới hạn. Cấu hình trusted proxy trên framework Spring Boot, Nginx, Envoy... theo thực tế.

Với cookie phiên đăng nhập, kiểm tra thuộc tính `Secure`, `HttpOnly` và `SameSite` thích hợp. Không tự bỏ `Secure` chỉ vì backend nhận HTTP từ ALB ở mô hình termination.

### 10.3. Health check là kênh độc lập

Health check không đồng nhất với HTTP request người dùng và có thể dùng **HTTP, HTTPS hoặc TCP** tùy server group/edition. Cấu hình sai path, method hoặc Host header có thể khiến backend healthy ở ứng dụng nhưng bị ALB đánh dấu unhealthy. ALB có behavior **fail-open khi toàn bộ backend unhealthy** theo tài liệu; vì vậy cần kiểm tra thực tế cách traffic được gửi thay vì mặc định toàn bộ request sẽ bị từ chối.

Chỉ chọn health check response code đại diện tình trạng sẵn sàng; không dùng `4xx`/`5xx` làm mã healthy chỉ để làm hết cảnh báo.

## 11. NLB TCPSSL và TLS passthrough

### 11.1. NLB TCPSSL offloading

**NLB TCPSSL listener** nhận kết nối TCP được mã hóa TLS, thực hiện TLS handshake và giải mã, sau đó chuyển tiếp **plain TCP** đến **TCP server group**. Điều này phù hợp khi giao thức ứng dụng dùng TCP/TLS nhưng không cần định tuyến theo HTTP Host/path.

Các bước logic:

1. Tạo NLB trong VPC/region phù hợp và TCP server group trỏ đúng backend.
2. Tạo listener **TCPSSL** tại port mong muốn.
3. Chọn server certificate từ Certificate Management Service.
4. Chọn TLS security policy; thêm CA certificate nếu bật mTLS và sản phẩm/edition hỗ trợ.
5. Liên kết listener đến TCP server group, cấu hình health check và kiểm thử protocol thực tế.

**Backend của TCPSSL nhận traffic không mã hóa từ NLB** theo mô hình offload. Không gắn TCPSSL vào một backend chỉ nói TLS trên cùng port rồi kỳ vọng nó nhận mã hóa đúng; hai phía phải thống nhất protocol.

### 11.2. Khi cần giữ TLS đến backend

Nếu phải để backend trực tiếp xử lý certificate/khóa riêng, có thể chọn **NLB TCP listener** và để backend terminate TLS (passthrough), tùy giao thức và kiến trúc. NLB khi đó không offload TLS, không thể áp dụng chính sách TLS/certificate từ listener TCP theo cách TCPSSL làm.

### 11.3. CLB HTTPS và giới hạn

CLB có **HTTPS listener** với server certificate, có thể quản lý additional domains để hỗ trợ SNI; hỗ trợ các tính năng khác nhau tùy thế hệ và loại listener. Khi cần **end-to-end HTTPS**, tài liệu CLB hướng dẫn cân nhắc **ALB HTTPS + HTTPS backend**, hoặc dùng **CLB TCP listener** để backend tự kết thúc TLS.

Trước khi mở rộng hệ thống đang dùng CLB, hãy đánh giá nhu cầu host/path routing, mTLS, log, quota và khả năng nâng cấp/migrate sang ALB; tránh sao chép tham số cấu hình ALB vào CLB vì các API không giống nhau.

## 12. Mutual TLS (mTLS) cho client tin cậy

mTLS phù hợp cho **API B2B, hệ thống đối tác, backend nội bộ** yêu cầu xác thực thêm danh tính client tại listener. Luồng diễn ra như sau:

1. ALB/NLB gửi **server certificate** cho client.
2. Listener yêu cầu **client certificate**.
3. Client chứng minh sở hữu private key của mình và gửi chứng chỉ do CA đã được listener chấp nhận.
4. Listener kiểm tra chuỗi CA, thời hạn/chính sách xác thực; nếu không đạt, handshake bị từ chối.
5. Sau khi mTLS thành công, ứng dụng tiếp tục kiểm tra quyền truy cập nghiệp vụ.

**ALB mTLS** theo tài liệu 2026 áp dụng cho **HTTPS listener** của các edition hỗ trợ, chẳng hạn Standard/WAF-enabled; QUIC listener không hỗ trợ mTLS theo tài liệu hiện hành. **NLB TCPSSL** cũng có tùy chọn mTLS bằng CA certificate theo cấu hình listener.

Ví dụ kiểm thử từ client được cấp quyền (chỉ dùng certificate/key do lab quản lý):

~~~bash
curl --cert ./client-cert.pem \
     --key ./client-key.pem \
     --cacert ./trusted-server-ca.pem \
     -I https://api.example.com/health
~~~

**Không commit client-key.pem vào Git** và không chuyển tệp khóa cho người khác. Nếu dùng private CA, client cần trust CA server; bên listener cần trust CA phát hành client certificate. mTLS không thay thế RBAC của ứng dụng, token OAuth, rate limiting hay audit.

## 13. Quy trình thay chứng chỉ trước khi hết hạn

Certificate có ngày hết hạn và có thể bị thay đổi, thu hồi hoặc phát hiện vấn đề bảo mật. Phải coi **certificate rotation** là vận hành định kỳ, không đợi browser cảnh báo.

### 13.1. Phân biệt ba thao tác

| Thao tác | Kết quả | Điều **chưa** được bảo đảm |
|---|---|---|
| **Gia hạn subscription/dịch vụ** | Gia hạn quyền sử dụng gói/dịch vụ chứng chỉ theo chính sách | Không đồng nghĩa cert cũ có ngày `NotAfter` mới |
| **Đăng ký/cấp chứng chỉ mới** | CA phát hành certificate mới với thời hạn mới | Chưa chắc listener đang phục vụ cert mới |
| **Deploy/replace trên listener** | ALB/NLB/CLB tham chiếu certificate mới | Cần kiểm tra từ client mọi hostname, region, listener thực tế |

Tài liệu Certificate Management Service V2.0 năm 2026 phân biệt **auto-renewal** của subscription với **certificate hosting/auto-management**. Hosting có thể tự xin cấp và triển khai certificate mới khi đáp ứng điều kiện; còn **uploaded third-party certificates** không được mặc định quản lý tự động tương tự commercial certificate.

### 13.2. Quy trình rotation thủ công an toàn

1. Kiểm kê tất cả domain, listener, certificate ID, account/region và ngày hết hạn.
2. Xin cấp/nhận certificate mới **trước** ngày hết hạn, xác minh SAN, intermediate chain, algorithm và trạng thái Issued.
3. Gắn certificate mới vào ALB listener bằng **replace default** hoặc additional certificate tương ứng, tùy domain; giữ certificate cũ trong giai đoạn chuyển đổi nếu sản phẩm hỗ trợ và vẫn hợp lệ.
4. Kiểm thử handshake mới từ nhiều client/region với đúng hostname/SNI, kiểm tra certificate fingerprint và `NotAfter`, protocol/cipher và HTTP path.
5. Theo dõi TLS handshake failures, request errors, backend health và cả hostname ít traffic.
6. Chỉ gỡ certificate cũ sau khi xác định không còn được dùng; cập nhật inventory, thời gian hết hạn mới và lịch review.

**NLB khác ALB ở một số hành vi cập nhật.** Theo tài liệu NLB 2026, thay default TCPSSL certificate có thể ảnh hưởng một số kết nối mới, trong khi kết nối đang tồn tại không bị tác động. Với hệ thống nhạy cảm, nên thực hiện off-peak và kiểm tra sau đổi.

### 13.3. Tự động hóa không đồng nghĩa quên giám sát

Dù bật hosting và auto-deployment, vẫn cần:

- Cảnh báo certificate sắp hết hạn và domain validation thất bại.
- Theo dõi trạng thái task deploy, quyền RAM, chứng chỉ mới được gắn với đúng listener.
- Xác minh certificate **được client ngoài Internet nhìn thấy**, vì cert trong CMS có thể đã Issued nhưng listener/DNS vẫn trỏ vào cert khác.
- Kịch bản rollback khi cert mới sai SAN, chain, thuật toán hoặc tương thích client.

**Ví dụ lập lịch:** trước khi hết hạn 30/14/7 ngày có thể tạo các mức nhắc theo chính sách tổ chức; ngưỡng thực tế cần phù hợp với quy trình CA, thời gian cấp cert và mức quan trọng của dịch vụ.

## 14. Kiểm tra TLS từ máy khách

### 14.1. Kiểm tra DNS trước khi xem certificate

~~~bash
# Tên miền phải trỏ tới ALB đúng môi trường
nslookup api.example.com

# Quan sát toàn bộ TLS handshake/HTTP response ở mức client
curl -Iv https://api.example.com/health
~~~

Nếu DNS trỏ nhầm ALB hoặc region, certificate listener đúng trong Console vẫn không giúp client đang truy cập một endpoint khác.

### 14.2. Dùng openssl xem certificate đang được trình bày

~~~bash
# SNI quyết định lựa chọn certificate trên multi-domain listener
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -showcerts < /dev/null

# Lọc các trường hữu ích của leaf certificate
openssl s_client -connect api.example.com:443 \
  -servername api.example.com < /dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -dates -ext subjectAltName
~~~

Đầu ra cần xác nhận **subject/SAN**, **issuer**, thời hạn `NotBefore/NotAfter` và các cảnh báo chain. Dùng hostname thật trong `-servername`; nếu bỏ SNI, ALB có thể trả default cert của listener khác mục tiêu.

**Lưu ý công cụ:** `openssl s_client` có thể vẫn in dữ liệu handshake dù chain không được trust như mong đợi. Cần đọc **Verify return code** và kết quả xác minh của client; đừng kết luận “an toàn” chỉ vì lệnh in được certificate.

### 14.3. Kiểm thử listener mới trước DNS cutover

Khi có IP đích public ALB do cấu hình hiện tại trả về, có thể buộc `curl` kết nối IP đó mà **vẫn giữ Host và SNI**:

~~~bash
# Thay 203.0.113.10 bằng IP public thực tế của endpoint lab.
curl --resolve api.example.com:443:203.0.113.10 \
  -Iv https://api.example.com/health
~~~

`203.0.113.10` là IP dành cho tài liệu. **Không dùng IP này trong mạng thật**. Với ALB có nhiều địa chỉ/AZ, cần kiểm tra các điểm truy cập được hỗ trợ, không cố định một IP như chiến lược vận hành dài hạn.

### 14.4. Kiểm thử TLS version khi thắt chặt policy

~~~bash
# Ví dụ kiểm tra client có thương lượng được TLS 1.2 không
openssl s_client -tls1_2 \
  -connect api.example.com:443 \
  -servername api.example.com < /dev/null

# Nếu môi trường OpenSSL hỗ trợ TLS 1.3
openssl s_client -tls1_3 \
  -connect api.example.com:443 \
  -servername api.example.com < /dev/null
~~~

Trong môi trường production, không nên lặp các phép thử quá nhiều lần trên nhiều client có thể tạo tải bất thường. Các kiểm tra này thuộc loại **read-only** đối với cấu hình dịch vụ; không cần cấp quyền sửa listener.

## 15. Quan sát lỗi TLS, HTTP và backend trong ALB

**ALB access logs** có thể được chuyển tới **Simple Log Service (SLS)** để truy vấn status code, path, latency, IP và nhiều trường liên quan TLS như `ssl_protocol`, `ssl_cipher`, `upstream_addr`, `upstream_status`. **CloudMonitor** cung cấp metric về kết nối, request và **listener TLS handshake failures**.

**Điểm giới hạn:** access logs ALB chủ yếu chứa những HTTP/HTTPS requests đã đi qua đủ để xử lý; **TLS handshake failure trước khi có HTTP request thường không có access log tương ứng**. Muốn điều tra cần dùng metric, client TLS diagnostics và công cụ mạng phù hợp.

### Bảng triệu chứng → nguồn bằng chứng

| Triệu chứng | Lớp nghi ngờ | Nơi kiểm tra |
|---|---|---|
| Browser báo `NET::ERR_CERT_COMMON_NAME_INVALID` | SAN/hostname không khớp, SNI/default cert sai | DNS, `openssl s_client -servername`, listener certificates |
| Browser báo certificate expired | Cert `NotAfter` đã qua | Certificate Management Service, certificate đang phục vụ, hosting/deploy task |
| TLS handshake failure không có HTTP status | TLS policy, version/cipher, chain hoặc client certificate mTLS | Listener metrics, `curl -v`, `openssl`, CMS, mTLS CA |
| HTTPS client thành công nhưng backend 502 | Server group backend protocol/port sai, health check, backend TLS | ALB server group, backend logs, metrics, route/SG |
| Redirect loop HTTP↔HTTPS | Proxy scheme không được truyền/đọc đúng, nhiều rule redirect | ALB forwarding rules, forwarded headers, app reverse-proxy config |
| Một hostname đúng, hostname khác sai cert | Additional certificate/SNI mapping lỗi | Listener certificate list, SAN, test từng `-servername` |
| `/health` unhealthy | Health check path/method/Host/protocol lỗi | ALB Health Check logs/status, backend endpoint |
| API 403 sau TLS | Rule/WAF/RAM/app authorization | Access logs, WAF logs, app audit, request ID |
| 504/latency tăng | Backend hoặc mạng | Upstream latency, CloudMonitor, ECS VPC Flow Log, app tracing |

### Truy vấn SLS tham khảo

Trong Logstore đã bật ALB access log, tìm HTTP 502:

~~~sql
status:502
~~~

Tổng hợp TLS version **từ các request có access log** (giả định field `ssl_protocol` đã được tạo index):

~~~sql
*
| SELECT ssl_protocol, count(*) AS requests
  FROM log
  GROUP BY ssl_protocol
  ORDER BY requests DESC
~~~

Nếu không thấy `ssl_protocol`, kiểm tra Logstore/index và loại record. **Không dùng access log để đếm mọi handshake thất bại**, vì phần handshake bị lỗi trước HTTP sẽ không tạo request log.

### Tách riêng hai chặng kết nối

Khi nhận 502, thử gọi trực tiếp backend **từ mạng lab được phép** và dùng đúng protocol:

~~~bash
# Backend HTTP theo thiết kế termination
curl --connect-timeout 3 --max-time 10 -I http://10.60.1.20:8080/health

# Nếu server group là HTTPS, kiểm tra đúng port TLS
curl --connect-timeout 3 --max-time 10 -Iv https://10.60.1.20:8443/health
~~~

Với HTTPS backend có certificate cấp cho hostname thay vì IP, kiểm thử bằng DNS/`--resolve` và CA phù hợp để tách lỗi hostname khỏi lỗi network. Không dùng tùy chọn bỏ kiểm tra certificate làm bằng chứng backend production đã an toàn.

## 16. Bảo mật và phân quyền khi quản lý certificate

### 16.1. Private key là bí mật cấp dịch vụ

Nếu kẻ tấn công lấy được private key của certificate đang dùng, có thể tạo nguy cơ giả mạo endpoint trong điều kiện mạng phù hợp. Vì vậy:

- Chỉ cấp quyền mua/upload/deploy/xóa certificate cho nhóm phụ trách.
- Bảo vệ private key bằng kho bí mật/cơ chế nhập của CMS; không copy key vào repo, ConfigMap, ticket, screenshot, output CI hoặc log ứng dụng.
- Xóa file tạm chứa key khỏi máy theo chính sách sau khi import an toàn, hạn chế lưu bản sao không kiểm soát.
- Khi nghi ngờ lộ private key, cần thay bằng **key mới, certificate mới**, đánh giá việc thu hồi certificate cũ và rà soát log.
- Phân biệt quyền **quản trị certificate/listener** của operator với quyền **chạy ứng dụng** trên ECS/ACK; backend dùng HTTP sau ALB không cần nhận private key public của listener.

### 16.2. RAM và audit

Sử dụng **RAM role** cho automation khi khả thi, quyền hạn đúng dịch vụ và resource; áp dụng **least privilege** với chứng chỉ và listener. Ghi nhận thay đổi qua **ActionTrail** và review lịch triển khai. Đảm bảo tài khoản workload không tự thay certificate của domain khác.

Với hệ thống nhiều account, quyết định rõ account chủ sở hữu certificate, account quản lý ALB và cơ chế sharing/deploy được hỗ trợ. **Không giả định certificate ở account A tự hiện trong Console account B**; cần cấu hình chia sẻ/quyền theo tính năng CMS phù hợp.

### 16.3. Lớp bảo vệ bổ sung

- **HTTPS everywhere:** redirect từ HTTP sang HTTPS; HSTS khi đã kiểm thử toàn bộ domain/subdomain có liên quan.
- **mTLS** cho client B2B hoặc API nội bộ có danh tính máy yêu cầu xác thực.
- **WAF** cho web app nếu cần phòng chống tấn công Layer 7, tùy edition/sản phẩm.
- **Security group** chỉ cho phép ALB → backend theo hướng dẫn; tránh public ingress backend không cần thiết.
- **TLS policy hiện đại** và kiểm tra cipher, certificate expiry, mTLS CA rotation.
- **Quan sát truy cập:** TLS handshake metrics, access logs, health check và backend application logs.

## 17. Kiểm soát hiệu năng, độ tin cậy và chi phí

TLS termination có thể giảm CPU mã hóa trên backend nếu LB xử lý phần handshake/encryption phía client. Nhưng điều đó **không có nghĩa miễn phí**: LB cần năng lực xử lý kết nối, chứng chỉ, rule và có thể phát sinh phí theo số kết nối/capacity. Nếu chọn HTTPS backend, có thêm TLS handshake/CPU và quản lý certificate ở backend.

| Thành phần | Tác động vận hành/chi phí | Cách kiểm soát |
|---|---|---|
| **ALB/NLB/CLB instance** | Phí sử dụng sản phẩm, năng lực xử lý hoặc các đơn vị tính phí theo loại | Chọn product/edition/region và capacity phù hợp, đo số kết nối |
| **Listener TLS** | Handshake, cipher, certificate, SNI và rule làm tăng công việc xử lý | Tối ưu keep-alive, TLS policy, theo dõi handshake failures |
| **Internet EIP/public traffic** | Phí public data transfer theo cấu hình | Phân biệt internal/public LB, dự toán theo egress thực |
| **Certificate Management Service** | Chứng chỉ thương mại, hosting, triển khai, private CA hoặc dịch vụ liên quan | Chọn loại cần thiết, tránh certificate dư và theo dõi subscription |
| **End-to-end HTTPS** | Quản lý cert backend, CPU/mạng và health check khác | Chuẩn hóa automation, credential/certificate lifecycle |
| **SLS/CloudMonitor** | Lưu trữ/truy vấn access logs và metric | Retention, index, alert theo nhu cầu |
| **WAF/DNS** | Có thể có phí riêng nếu bật tính năng | Kiểm tra bảng giá và scope sử dụng |

Với deployment có hai AZ, cần xác minh cấu hình zone của ALB, health checks, scaling và khả năng backend phân phối đều. **Certificate rotation** cũng là một tình huống HA: nếu rollback sang cert cũ, đảm bảo cert cũ còn hợp lệ và chưa bị thu hồi.

### Kế hoạch kiểm thử trước production

1. Kiểm tra certificate đúng SAN, chain và hết hạn sau khoảng an toàn.
2. Kiểm tra DNS/cấu hình alias và ít nhất hai vantage point client.
3. Chạy HTTPS health check, API path, authentication và redirect tests.
4. Thử không có SNI, SNI sai, TLS version không hỗ trợ và client certificate không hợp lệ nếu dùng mTLS.
5. Thay certificate trong staging, đo handshake failures và bảo đảm không phải restart toàn bộ backend.
6. Xác nhận alerts/owner và chi phí log/certificate đã được dự toán.

## 18. Lab tổng hợp: từ DNS đến xoay vòng certificate

**Bối cảnh:** nhóm phát triển quản lý `api.example.com` trên ALB, backend ECS hoặc ACK phục vụ HTTP `:8080`. Mục tiêu là có endpoint HTTPS hợp lệ, bắt buộc HTTP redirect, chứng minh đúng certificate theo SNI và lập quy trình thay cert.

**Điều kiện:** account lab được phép thao tác ALB/DNS/CMS; domain thật mà nhóm kiểm soát hoặc domain lab do tổ chức cấp. Nếu chưa có quyền tạo LB/certificate (vì có thể phát sinh phí), có thể thực hành phần **thiết kế**, soạn cấu hình đề xuất và **phân tích kết quả lệnh mô phỏng** mà không tạo tài nguyên.

### Phần A — Thiết kế

Vẽ sơ đồ:

~~~mermaid
flowchart LR
  DNS["DNS: api.example.com"] --> ALB["ALB HTTPS :443"]
  ALB --> SG["Server group HTTP :8080"]
  SG --> E1["ECS/Pod A"]
  SG --> E2["ECS/Pod B"]
  CMS["Certificate Management Service"] -. "Certificate ARN/ID" .-> ALB
  ALB --> SLS["SLS access logs"]
~~~

Ghi bảng thiết kế:

| Hạng mục | Cấu hình đề xuất |
|---|---|
| Domain | `api.example.com` |
| Certificate | Issued, SAN bao gồm hostname, có chain |
| Listener | HTTPS `:443` |
| TLS policy | TLS 1.2/1.3 theo edition/client support |
| HTTP redirect | Port 80 → HTTPS 443 |
| Backend | HTTP `:8080`, hai instance/Pod |
| Health check | HTTP GET/HEAD `/health`, trạng thái `2xx` |
| Log | ALB access logs → SLS, retention theo ngân sách |
| Owner rotation | Nhóm platform/cloud security |
| Kiểm tra expiry | Cảnh báo trước hạn và xác minh trực tiếp từ client |

### Phần B — Cấu hình (chỉ khi được phép)

1. Tạo hoặc dùng ALB hiện có, đặt server group có hai backend.
2. Đưa certificate hợp lệ vào CMS, chọn nó làm default cert cho HTTPS listener.
3. Đặt TLS security policy, gắn server group; tạo HTTP redirect.
4. Tạo CNAME trỏ domain đến ALB DNS name theo hướng dẫn của DNS provider.
5. Bật ALB access logs nếu cần và phù hợp ngân sách.
6. Đợi cấu hình có hiệu lực; chạy `curl -Iv` và `openssl s_client -servername` để kiểm tra.

### Phần C — Kiểm tra lỗi có kiểm soát

Không cần cố ý phá production. Hãy phân tích các tình huống giả định:

| Hiện tượng | Bằng chứng cần thu | Kết luận sơ bộ |
|---|---|---|
| `api.example.com` trả cert cho `www.example.com` | DNS, SNI, SAN, default/additional certificates | Có thể sai SNI mapping hoặc DNS đang đến listener khác |
| HTTPS 502, backend trực tiếp trả HTTP 200 | Backend protocol, server group, health checks | Kiểm tra ALB đang cấu hình HTTPS backend dù server chỉ hỗ trợ HTTP |
| TLS 1.0 client không vào được, TLS 1.2 vào được | Kết quả `openssl -tls1_2`, TLS policy | Có thể là policy cố ý loại protocol yếu |
| HTTPS được, HTTP bị vòng lặp redirect | Host/scheme headers, ALB redirect, app proxy config | Kiểm tra nhiều lớp redirect cùng hoạt động |
| Certificate CMS còn hạn nhưng client báo expired | Cert ID trên listener, SNI/hostname, cache, endpoint thực | Có thể listener chưa được deploy cert mới |

### Phần D — Lập kế hoạch certificate rotation

Soạn change record gồm: certificate cũ/mới (ID, SAN, hạn sử dụng; không chứa private key), account/region/ALB listener, người phê duyệt, mốc triển khai, test `openssl`, metric TLS handshake failure, rollback sang cert cũ còn hiệu lực và thời điểm gỡ cert cũ.

**Tiêu chí đạt:** người học mô tả được **DNS → ALB → backend**; giải thích vì sao chứng chỉ phải đúng SAN/SNI trước khi định tuyến HTTP; phân biệt client-side HTTPS với backend HTTPS; chứng minh được certificate đang phục vụ đã đổi sau rotation và biết xem metric/log đúng khi handshake lỗi.

## 19. Câu hỏi tự đánh giá và ngộ nhận phổ biến

### Câu hỏi

1. Vì sao CNAME trỏ đúng ALB nhưng browser vẫn báo certificate mismatch?
2. SNI và HTTP Host khác nhau ở thời điểm nào của quá trình xử lý?
3. Tại sao ALB HTTPS listener không tự bảo đảm kết nối ALB → ECS được mã hóa?
4. Khi nào nên dùng ALB HTTPS + HTTPS backend, khi nào dùng NLB TCP passthrough?
5. NLB TCPSSL offloading gửi dữ liệu gì về TCP server group?
6. Wildcard `*.example.com` có bao phủ `example.com` và `a.b.example.com` không?
7. Vì sao **gia hạn subscription** chứng chỉ chưa chắc xử lý được cảnh báo expired của browser?
8. Vì sao ALB access logs không phải nguồn tốt nhất để đếm mọi TLS handshake failures?
9. Một request trả 502 khi backend protocol đặt HTTPS nhưng server chỉ nghe HTTP: cần sửa ở lớp nào?
10. Khi bật mTLS trên listener, tại sao ứng dụng vẫn cần token/authorization riêng?

### Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “DNS có HTTPS record thì chứng chỉ tự hợp lệ.” | DNS và xác thực TLS độc lập, phải có SAN/chain/cert đúng listener. |
| “Có HTTPS ở ALB nghĩa là mã hóa end-to-end.” | Phải kiểm tra backend server group protocol và certificate backend. |
| “Thêm Host rule là đủ cho multi-domain TLS.” | Chọn certificate xảy ra trong TLS handshake nhờ SNI, trước HTTP Host. |
| “Private network luôn đủ để gửi dữ liệu nhạy cảm không mã hóa.” | Cần đánh giá phân vùng tin cậy và yêu cầu mã hóa nội bộ. |
| “NLB TCPSSL là passthrough.” | TCPSSL offloads TLS; TCP listener mới phù hợp truyền TLS gốc tới backend. |
| “Mọi loại ALB đều hỗ trợ HTTPS backend và mTLS giống nhau.” | Khả năng phụ thuộc edition, listener và phiên bản sản phẩm. |
| “Renew chứng chỉ nghĩa là đã deploy cert mới.” | Cấp/renew subscription và deploy là các bước khác nhau; phải kiểm tra client. |
| “Không có access log nghĩa là không có lỗi TLS.” | Handshake failures trước HTTP có thể không được ghi thành access logs. |
| “Certificate chưa hết hạn thì client chắc sẽ tin.” | Còn hostname, chain, CA trust, thuật toán, revocation và chính sách client. |
| “Dùng curl -k thành công nghĩa là TLS an toàn.” | `-k` bỏ xác thực chứng chỉ, không chứng minh danh tính endpoint. |

## 20. Tài liệu Alibaba Cloud chính thức và hướng mở rộng

Các tài liệu dưới đây được dùng để đối chiếu tính năng và quy trình ALB/NLB/CLB, Certificate Management Service theo phiên bản công bố trong năm 2026:

- [ALB — Manage certificates](https://www.alibabacloud.com/help/en/slb/application-load-balancer/manage-certificates): default/additional cert, SNI, mTLS, certificate replacement.
- [ALB — Create and manage listeners](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-listeners): cấu hình listener, chứng chỉ, TLS policy và forwarding.
- [ALB — TLS security policies](https://www.alibabacloud.com/help/en/slb/application-load-balancer/tls-security-policies): TLS versions/ciphers và predefined/custom policies.
- [ALB — Server groups](https://www.alibabacloud.com/help/en/slb/application-load-balancer/create-and-manage-a-server-group): quan hệ listener/backend protocols, health check và giới hạn edition.
- [ALB — End-to-end HTTPS encryption](https://www.alibabacloud.com/help/en/slb/application-load-balancer/end-to-end-data-transfer-over-https): HTTPS frontend và HTTPS backend.
- [ALB — Health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): phương thức, mã trả về, Host và health check protocol.
- [ALB — Access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs): log trên SLS, SSL fields và giới hạn handshake visibility.
- [NLB — Create a TCPSSL listener](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/create-a-listener-that-uses-ssl-over-tcp): TLS offloading, certificate và backend TCP.
- [NLB — Manage certificates](https://www.alibabacloud.com/help/en/slb/network-load-balancer/user-guide/management-certificate): cập nhật chứng chỉ và mTLS.
- [CLB — Create HTTPS listener](https://www.alibabacloud.com/help/en/slb/classic-load-balancer/user-guide/add-an-https-listener-1): HTTPS/multi-domain/CLB và lựa chọn end-to-end.
- [Certificate Management Service — SSL certificate renewal and expiration](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-official-certificate-renewal): phân biệt subscription renewal với cấp/triển khai cert mới.
- [Certificate Management Service — Enable certificate hosting](https://www.alibabacloud.com/help/en/ssl-certificate/enable-certificate-hosting): tự động xin cấp/deploy theo loại certificate.
- [Certificate Management Service V2.0](https://www.alibabacloud.com/help/en/ssl-certificate/ssl-certificate-management-v2-operation-guide): quy trình xin cấp, xác minh domain, triển khai và hosting.

**Hướng áp dụng:** từ một API nhỏ trên ECS, mô hình TLS này có thể mở rộng tới ALB trước nhiều server group, **ACK với Ingress** và các ứng dụng serverless/dịch vụ backend theo khả năng hỗ trợ của từng sản phẩm. Khi xây dựng môi trường thực tế, hãy xác định ranh giới mã hóa, domain/SAN, certificate owner, chính sách TLS, nguồn traffic, backend protocol, khả năng phục hồi, bảo mật IAM, logging và chi phí. Những tính năng như mTLS, HTTPS backend, custom TLS policy và triển khai tự động có thể khác nhau theo edition/region/tình trạng sản phẩm, nên phải đối chiếu với Console và tài liệu hiện hành trước production.
