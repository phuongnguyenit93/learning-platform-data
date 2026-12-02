# Kết nối TLS, chuỗi chứng chỉ và lỗi xác thực registry

Khi chạy `docker pull`, `docker push` hoặc `docker login` với một registry riêng, bạn có thể gặp những lỗi nhìn khá giống nhau nhưng thực chất xảy ra ở các giai đoạn khác nhau: `x509: certificate signed by unknown authority`, `certificate is valid for ..., not ...`, `unauthorized: authentication required` hoặc `denied: requested access to the resource is denied`. Nếu nhầm lỗi **tin cậy chứng chỉ TLS** với lỗi **đăng nhập hoặc phân quyền image**, việc đổi mật khẩu, thêm chứng chỉ hoặc tắt xác minh TLS đều có thể không giải quyết đúng nguyên nhân.

Bài này thuộc chương **Registry** trong module Docker. Nó nối kiến thức Docker Engine, image và layer, mạng, Dockerfile, BuildKit/Buildx, Compose và bảo mật chuỗi cung ứng thành một quy trình vận hành: **xác minh danh tính máy chủ, bảo vệ kết nối, xác thực danh tính người dùng và kiểm tra quyền truy cập repository**.

Sau bài này, bạn có thể:

- Mô tả thứ tự DNS/TCP, TLS handshake, kiểm tra certificate chain, rồi HTTP registry API và authentication challenge.
- Phân biệt chứng chỉ **server**, **intermediate CA**, **root CA** và **client certificate** khi registry dùng mutual TLS.
- Kiểm tra SAN, ngày hiệu lực, tên host, chuỗi chứng chỉ, SNI và CA trust store.
- Hiểu vì sao `HTTP 401` tại `/v2/` đôi khi là **bước bình thường** của Bearer token authentication, không phải lỗi TLS.
- Xác định nơi phải cấu hình CA cho Docker Engine, Docker Desktop, BuildKit builder và ứng dụng bên trong container.
- Phân loại các lỗi `x509`, HTTP `401/403/404`, timeout, DNS và proxy; không dùng `insecure-registries` hoặc `curl -k` như cách sửa mặc định.
- Lập checklist cấu hình và xoay vòng chứng chỉ, xử lý sự cố an toàn và bảo vệ credential trong CI/CD.

## 1. Một lần docker pull diễn ra qua những giai đoạn nào?

Giả sử ứng dụng cần image:

~~~text
registry.example.com:5000/team/api:1.4
~~~

Đây là **tên minh họa**: `registry.example.com` là host registry, `5000` là cổng, `team/api` là tên repository và `1.4` là tag. Khi pull, Docker Engine hoặc thành phần builder thực hiện các bước mạng và bảo mật trước khi lấy manifest và layers.

~~~mermaid
sequenceDiagram
    participant C as Docker Engine / BuildKit
    participant R as Registry HTTPS
    participant A as Auth service (nếu có)
    C->>R: TCP + TLS ClientHello (SNI)
    R-->>C: Server certificate + intermediate chain
    Note over C: Xác minh CA, hostname/SAN, hiệu lực, key usage
    alt TLS không hợp lệ
        C--xR: X509/TLS error, chưa có HTTP response hợp lệ
    else TLS hợp lệ
        C->>R: GET /v2/
        R-->>C: 200 hoặc 401 + WWW-Authenticate
        opt Cần Bearer token
            C->>A: Yêu cầu token theo realm/service/scope
            A-->>C: Token theo danh tính và quyền
            C->>R: GET manifest/layer với Bearer token
        end
        R-->>C: Manifest, blobs hoặc 401/403/404
    end
~~~

Trong thực tế có thể có load balancer, reverse proxy, proxy doanh nghiệp, DNS nhiều IP, token service ở domain khác và các bước tải nhiều blobs song song. Mỗi đầu mối HTTPS lại cần certificate hợp lệ theo **hostname mà client thực sự kết nối**.

| Giai đoạn | Câu hỏi cần trả lời | Dấu hiệu khi lỗi |
| --- | --- | --- |
| DNS | Tên registry giải được ra địa chỉ đúng không? | `no such host`, lỗi DNS |
| TCP/network | Có kết nối được host:port và đi qua firewall/proxy không? | `connection refused`, timeout, reset |
| TLS handshake | Server trình chứng chỉ hợp lệ, client tin cậy CA và tên máy chủ? | `x509`, handshake failure |
| Registry API | HTTP `/v2/` phản hồi đúng giao thức không? | 200, 401 challenge, 404 hoặc HTML từ proxy sai |
| Authentication | Client có credential/token hợp lệ? | 401, token service lỗi |
| Authorization | Danh tính có `pull` hoặc `push` trên repository? | `denied`, 403 hoặc lỗi token scope |
| Artifact | Manifest/tag/platform và layer có tồn tại, hợp lệ? | `manifest unknown`, lỗi digest, platform |

**Nguyên tắc chẩn đoán:** nếu TLS handshake chưa qua thì đổi mật khẩu registry **không giúp**. Nếu đã nhận HTTP `401` hoặc `403` từ registry qua kênh HTTPS được xác minh, bạn đã đi qua phần lớn lớp TLS và cần kiểm tra authentication/authorization.

## 2. TLS cung cấp điều gì cho kết nối registry?

TLS (Transport Layer Security) tạo kênh truyền mã hóa và cho phép client **xác minh danh tính máy chủ** bằng certificate được ký bởi chuỗi CA đáng tin cậy. Với registry, TLS quan trọng vì manifest, image blobs, token/credential và thông tin về repository đi qua mạng. TLS ngăn nhiều loại nghe lén/chèn sửa trên đường truyền, nhưng **không thay thế** kiểm tra image provenance, chữ ký artifact, quét lỗ hổng và phân quyền.

Một kết nối HTTPS thường cần:

1. Client kết nối đến hostname/port, gửi thông tin TLS ClientHello, thường gồm **SNI** cho hostname mong muốn.
2. Server trả về certificate dùng cho hostname đó cùng các intermediate certificates cần thiết.
3. Client kiểm tra certificate có phù hợp tên host, thời gian, mục đích sử dụng và chuỗi CA mà nó tin cậy không.
4. Nếu thành công, client và server hoàn tất TLS handshake để trao đổi HTTP được mã hóa.
5. Ở **lớp HTTP** phía trên, registry mới kiểm tra credential, token và quyền.

### 2.1. Chuỗi chứng chỉ: leaf, intermediate, root

~~~mermaid
flowchart TB
    R["Root CA (trust anchor, ở client trust store)"] --> I["Intermediate CA (ký certificate cấp dưới)"]
    I --> L["Leaf / server certificate (registry.example.com)"]
    L --> H["TLS connection tới registry.example.com"]
    T["Client trust store"] -.->|"Tin cậy root CA"| R
~~~

**Leaf/server certificate** là chứng chỉ registry hoặc reverse proxy thực sự trình ra khi bắt tay TLS. **Intermediate CA** ký leaf hoặc các intermediate phía dưới. **Root CA** thường được cài ở trust store của client; server thường không cần gửi root vì client đã phải biết nó từ trước.

Để xác minh chain, client cần xây được đường ký số từ leaf tới một trust anchor phù hợp. Nếu server **quên gửi intermediate**, client có thể báo lỗi chain dù root CA đã được tin cậy. Một số máy có thể tự tìm/tải intermediate hoặc đã cache được chứng chỉ này, dẫn tới hiện tượng “máy A chạy, máy B lỗi”; không nên coi đó là cấu hình server đúng.

Để sửa lỗi thiếu intermediate, cấu hình registry/reverse proxy gửi **full chain** đúng thứ tự theo yêu cầu của server phần mềm (thường leaf rồi intermediate), không gửi private key và không tráo chứng chỉ của domain khác. Cách đặt tên file `fullchain.pem` chỉ là quy ước; nội dung phải được kiểm tra.

### 2.2. SAN và tên host phải khớp

Khi gọi:

~~~text
https://registry.example.com:5000/v2/
~~~

TLS client so tên **`registry.example.com`** với **Subject Alternative Name (SAN)** trên server certificate. Cổng `5000` không phải một phần của SAN. Ví dụ certificate có:

~~~text
X509v3 Subject Alternative Name:
    DNS:registry.example.com
~~~

Nếu truy cập registry bằng `registry-internal.example.com` hoặc trực tiếp IP `10.0.0.20` nhưng certificate chỉ có `DNS:registry.example.com`, quá trình kiểm tra hostname có thể thất bại. Với kết nối bằng IP, certificate thường cần `IP Address` SAN đúng địa chỉ; thêm `CN=10.0.0.20` không thay thế một IP SAN hợp lệ.

**Đừng chữa lỗi hostname bằng cách tắt verify.** Chọn một hostname chính thức cho registry, đảm bảo DNS/reverse proxy khớp và cấp certificate có SAN cho những tên thực sự được sử dụng. Tránh tạo quá nhiều alias khi không cần.

### 2.3. Thời hạn, key usage và đồng hồ

Certificate có mốc `Not Before` và `Not After`. Client từ chối certificate chưa có hiệu lực hoặc đã hết hạn; đồng hồ hệ thống sai cũng có thể tạo biểu hiện tương tự.

Các thông tin khác cần kiểm tra gồm chữ ký, chain, **Extended Key Usage (serverAuth)** khi áp dụng, basic constraints của CA, chính sách cryptography và trạng thái thu hồi theo cấu hình của hệ thống. Không kết luận rằng một certificate an toàn chỉ vì SAN và ngày hết hạn trông hợp lệ.

## 3. Phân biệt TLS xác thực server với docker login

Hai chữ “xác thực” ở đây mang nghĩa khác nhau:

| Cơ chế | Client xác minh ai? | Dữ liệu sử dụng | Lỗi điển hình |
| --- | --- | --- | --- |
| **Server authentication qua TLS** | Registry/reverse proxy là máy chủ đúng | Certificate, SAN, CA chain | `x509: certificate signed by unknown authority` |
| **Registry HTTP authentication** | Registry/token service xác minh user/robot/CI | Basic auth, Bearer token, credential helper | `unauthorized: authentication required` |
| **Repository authorization** | Danh tính có quyền với repository/tag? | Token scope, role, ACL, policy | `denied`, `403 Forbidden` |
| **Mutual TLS (mTLS), nếu triển khai** | Server cũng xác minh **client certificate** | Client cert + private key, CA tin cậy của server | TLS `bad certificate` hoặc thiếu client cert |

Một hệ thống có thể sử dụng TLS server authentication **và** Bearer token, hoặc thêm mTLS, hoặc cho phép pull public mà không cần login. Các cơ chế độc lập theo từng lớp, không thay thế cho nhau.

### 3.1. Vì sao GET /v2/ trả 401 vẫn có thể bình thường?

Docker Registry HTTP API V2 cho phép server trả một **authentication challenge**. Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.com/token",service="registry.example.com"
Docker-Distribution-Api-Version: registry/2.0
~~~

Đây là **ví dụ dạng phản hồi**, không phải header được bảo đảm xuất hiện nguyên văn ở mọi registry. Một registry công khai/không yêu cầu đăng nhập có thể trả `200 OK` tại `/v2/`. Nếu có challenge, Docker client lấy credential phù hợp và thực hiện bước xin token trước khi tiếp tục.

Với một image `team/api:1.4`, token có thể cần quyền như `repository:team/api:pull` khi pull, và thêm `push` khi đẩy artifact. Dấu `401` trong một lệnh kiểm tra HTTP chưa đủ kết luận người dùng đã nhập sai mật khẩu; cần xem header `WWW-Authenticate` và bước token tiếp theo.

### 3.2. 401 và 403 nói gì?

- **401 Unauthorized:** thiếu hoặc không hợp lệ credential/token ở một thời điểm của luồng, hoặc registry đang phát challenge hợp lệ. Xác minh user/token, thời hạn, auth realm, service URL và redirect/proxy.
- **403 Forbidden:** yêu cầu đã tới tầng HTTP nhưng chính sách không cho phép, ví dụ tài khoản không có quyền với repository/namespace, token scope thiếu hoặc proxy/WAF từ chối. Không mặc định mọi 403 là do Docker Engine.
- **404 / manifest unknown:** có thể sai đường dẫn repository, tag hoặc digest, hoặc registry cố tình che giấu sự tồn tại của tài nguyên chưa được cấp quyền.

Để phân loại chính xác, lấy thêm logs của registry/auth service, request ID và trạng thái quyền người dùng **mà không tiết lộ token**.

## 4. Các lỗi x509/TLS thường gặp

| Thông báo / dấu hiệu | Nguyên nhân thường gặp | Hướng xác minh |
| --- | --- | --- |
| `x509: certificate signed by unknown authority` | CA nội bộ chưa được tin cậy; thiếu intermediate; TLS inspection proxy ký lại | Xem chain server, CA trust của đúng client/daemon |
| `x509: certificate is valid for X, not Y` | SAN không khớp hostname dùng kết nối | Xem SAN; thống nhất DNS và tên trong image reference |
| `certificate has expired or is not yet valid` | Certificate hết hạn/chưa có hiệu lực hoặc đồng hồ sai | Kiểm tra ngày UTC, đồng hồ client/server, automation cấp lại |
| `tls: failed to verify certificate` | Nhóm lỗi xác minh certificate tổng quát | Xem phần lỗi x509 cụ thể và chain |
| `remote error: tls: bad certificate` | Server từ chối certificate của client hoặc chính sách TLS | Kiểm tra mTLS, client cert/key và CA trust của server |
| `tls: handshake failure` | Không đồng thuận TLS protocol/cipher, mTLS hoặc cấu hình proxy | Xem logs ở hai đầu, TLS versions, client-auth policy |
| `http: server gave HTTP response to HTTPS client` | Cổng đang phục vụ HTTP trong khi client mong HTTPS | Xác minh reverse proxy, port và HTTP/TLS listener |
| `connection reset by peer` | Proxy/LB/firewall/server đóng kết nối | Kiểm tra network path, logs, request timing |
| `i/o timeout` | DNS/TCP/proxy/TLS bị chặn hoặc chậm | Kiểm tra kết nối, định tuyến, proxy và thời gian |
| `no such host` | DNS không giải được hostname | Kiểm tra resolver của máy chạy Engine/BuildKit |

Đây là các **giả thuyết khởi đầu**, không phải công thức kết luận tuyệt đối. Chẳng hạn, thông báo certificate “unknown authority” còn có thể do **proxy doanh nghiệp** thay certificate server bằng CA riêng mà client chưa tin cậy; lỗi xảy ra trước khi token registry được trao đổi.

### 4.1. Proxy TLS inspection và SNI

Trong mạng doanh nghiệp, một HTTPS proxy có thể chấm dứt TLS rồi tạo kết nối TLS mới ra registry. Client nhìn thấy certificate của **proxy**, không nhất thiết certificate gốc của registry. Nếu có chính sách inspection được cấp phép, đội vận hành phải phân phối CA của proxy một cách có kiểm soát tới **đúng thành phần thực hiện HTTPS**, không cài CA từ email/chat không xác thực.

SNI giúp server hoặc reverse proxy chọn certificate theo hostname khi nhiều site dùng chung IP. Khi kiểm tra bằng OpenSSL, phải truyền ` -servername registry.example.com ` để tái hiện hostname SNI; nếu thiếu, bạn có thể thấy certificate mặc định của reverse proxy và kết luận sai.

## 5. Kiểm tra TLS với curl và OpenSSL

Chỉ kiểm tra registry bạn được phép truy cập. Các lệnh dưới đây dùng hostname **minh họa** `registry.example.com`; hãy thay bằng registry thật và đúng cổng. Trên Windows PowerShell 5.1, dùng `curl.exe` thay `curl` nếu cần cú pháp curl chuẩn.

### 5.1. Kiểm tra kết nối và HTTP challenge

~~~bash
curl -v -i https://registry.example.com/v2/
~~~

Lệnh có thể in các thông tin như DNS, địa chỉ kết nối, TLS certificate verification, HTTP status và header `WWW-Authenticate`. Không thêm username/password vào command line chỉ để xem response đầu tiên.

Nếu bạn nhận `401` với header Bearer challenge, đây là tín hiệu registry đã **phản hồi HTTP qua TLS**. Nếu nhận x509 error, hãy chẩn đoán chain/trust trước khi điều tra tài khoản. Nếu response là HTML của reverse proxy hoặc `404` khác thường, kiểm tra route `/v2/` và cổng được publish.

Một số công cụ `curl` dùng CA trust riêng hoặc TLS backend khác Docker Engine; **curl thành công không tự chứng minh docker pull sẽ thành công**, và ngược lại. Cần xác định đúng tiến trình/client đang xác minh TLS.

### 5.2. Xem server certificate và chuỗi chứng chỉ

Trong Bash/zsh hoặc môi trường Unix có OpenSSL:

~~~bash
openssl s_client -connect registry.example.com:443 \
  -servername registry.example.com \
  -showcerts \
  -verify_return_error \
  -verify_hostname registry.example.com </dev/null
~~~

Ở PowerShell, gộp các tham số thành một dòng và bỏ phần chuyển hướng đầu vào kiểu POSIX nếu không cần. Nếu registry dùng cổng `5000`, thay `:443` bằng `:5000`, vẫn giữ hostname phù hợp với URL.

Điểm cần quan sát:

- Certificate nào được server trả cho đúng SNI?
- SAN có chứa hostname registry?
- Ai là `Issuer` của leaf; có đủ intermediate CA?
- Verify return code và lỗi cụ thể là gì?
- Có certificate bất ngờ do reverse proxy/TLS inspection thay thế không?

Nếu có file certificate PEM được phép kiểm tra (ví dụ `server.crt`):

~~~bash
openssl x509 -in server.crt -noout -subject -issuer -dates -ext subjectAltName
~~~

Certificate là dữ liệu công khai theo thiết kế, nhưng không chia sẻ **private key** hoặc file bundle chứa cả key. Một file `server.key` không được đưa vào Docker image, Git repository hoặc log. Không chuyển thông báo lỗi kèm token từ công cụ chẩn đoán ra nơi công khai.

### 5.3. Xác minh với một CA cụ thể

Với registry dùng CA nội bộ được tổ chức cấp phát, bạn có thể thử:

~~~bash
curl --cacert corp-registry-ca.crt -v -i https://registry.example.com/v2/
~~~

File `corp-registry-ca.crt` chỉ là tên ví dụ cho một **CA certificate được nhận từ nguồn tin cậy**. Tùy tình huống, có thể cần chain CA/intermediate theo yêu cầu TLS backend. Nếu lệnh thành công khi truyền CA, nhưng không truyền CA thì lỗi `unknown authority`, vấn đề có thể nằm ở **trust store của công cụ đang gọi**.

Không coi `curl -k` hoặc `--insecure` là giải pháp. Các tùy chọn này làm mất xác minh danh tính server trong phiên kết nối và có thể che giấu tấn công man-in-the-middle hoặc sai cấu hình proxy. Chỉ dùng kiểm thử bất thường khi có hướng dẫn và kiểm soát rõ ràng; đối với Docker registry production, giải quyết CA và chain đúng cách.

## 6. Docker Engine cần tin cậy CA ở đâu?

Lệnh `docker pull registry.example.com/team/api:1.4` được xử lý bởi **Docker Engine/daemon** và các thành phần nội bộ liên quan, không phải đơn giản bởi phiên `curl` của terminal. Vì vậy việc shell có thể tin cậy một CA chưa đủ để daemon chắc chắn tin cậy nó.

### 6.1. Linux Docker Engine: thư mục per-registry

Với Docker Engine trên Linux thông dụng, một CA riêng cho registry có thể đặt trong thư mục:

~~~text
/etc/docker/certs.d/<hostname>[:port]/ca.crt
~~~

Ví dụ registry `registry.example.com:5000`:

~~~text
/etc/docker/certs.d/
└── registry.example.com:5000/
    └── ca.crt
~~~

Nếu endpoint dùng đúng cổng `443` mặc định với tham chiếu `registry.example.com` (không có `:443` trong image name), tên thư mục thường là `registry.example.com`. **Tên thư mục phải khớp chính xác registry endpoint Docker sử dụng**, bao gồm cổng phi mặc định.

Trên một host Linux mà bạn được phép quản trị, lệnh mẫu có dạng:

~~~bash
sudo mkdir -p /etc/docker/certs.d/registry.example.com:5000
sudo install -m 0644 corp-registry-ca.crt /etc/docker/certs.d/registry.example.com:5000/ca.crt
~~~

Chỉ chạy sau khi xác minh fingerprint/nguồn gốc CA và có quyền quản trị; **không** lấy certificate bất kỳ từ endpoint không đáng tin rồi đưa vào trust store mà chưa kiểm chứng. Việc Engine có cần restart sau thay đổi cấu hình phụ thuộc phiên bản và cách triển khai; khi khắc phục lỗi phải kiểm tra hướng dẫn phiên bản đang vận hành và xác minh bằng một lần pull thực tế.

**Đừng thay thế** CA trust bằng việc đưa registry vào `insecure-registries` trong daemon config. Tùy phiên bản/cấu hình, chế độ này có thể cho phép HTTP hoặc bỏ qua một số kiểm tra TLS; làm giảm bảo đảm danh tính server và chỉ phù hợp môi trường cô lập được đánh giá rủi ro rõ ràng, không phải mặc định cho production.

### 6.2. .crt, .cert và .key không giống nhau

Trong thư mục `certs.d` của Docker Engine:

| Tên/đuôi thường gặp | Mục đích | Cần bảo vệ? |
| --- | --- | --- |
| `ca.crt` hoặc file `.crt` | CA certificate được Docker dùng để tin cậy server | Xác minh nguồn và nội dung; không chứa private key |
| `client.cert` | Public certificate của client khi dùng mTLS | Có thể công khai về mặt mật mã, vẫn theo chính sách hệ thống |
| `client.key` | Private key tương ứng với client certificate | **Bí mật**, hạn chế quyền đọc nghiêm ngặt |

Docker có quy ước phân biệt `.crt` dùng cho CA certificates và `.cert` đi kèm `.key` cho client authentication. Đặt nhầm đuôi có thể khiến Docker không hiểu đúng mục đích hoặc báo thiếu private key. Không copy `client.key` vào image ứng dụng chỉ để Docker daemon truy cập registry.

### 6.3. Docker Desktop trên Windows/macOS

Docker Desktop sử dụng backend Linux và có cơ chế tích hợp trust store theo hệ điều hành/ứng dụng. Cách đưa CA vào trust của Docker Desktop có thể khác Linux Engine trực tiếp, tùy phiên bản, chính sách thiết bị và việc công ty quản lý chứng chỉ.

Các điểm cần xác minh:

- CA đã được cài từ nguồn đáng tin vào **trust store thích hợp** của hệ điều hành hoặc vị trí Docker Desktop hỗ trợ hay chưa.
- Docker Desktop/backend đã nhận cập nhật trust store theo hướng dẫn chính thức chưa.
- Docker context có đang trỏ tới daemon **cục bộ** hay **remote Linux host**? Nếu remote, phải cấu hình trust ở daemon/builder remote, không chỉ trên laptop.
- Proxy và custom registry domain có thay đổi certificate được nhìn thấy từ Docker Desktop không.

Không nên tự sao chép đường dẫn `/etc/docker/certs.d` của máy Linux sang một thư mục tùy ý trên Windows/macOS rồi cho rằng Docker Desktop sẽ đọc. Tham khảo hướng dẫn Docker Desktop đang dùng và quy định quản lý chứng chỉ của tổ chức.

## 7. Trust store của BuildKit, Buildx và ứng dụng container

Một nguyên nhân thường gặp của lỗi “`docker pull` chạy được nhưng `docker buildx build` thất bại” là **hai thao tác dùng những thành phần thực hiện HTTPS khác nhau**.

~~~mermaid
flowchart TD
    A["Docker CLI / Compose"] --> B["Docker Engine daemon"]
    B --> C["Registry HTTPS"]
    D["docker buildx build"] --> E["BuildKit builder / buildkitd"]
    E --> C
    F["Ứng dụng HTTP bên trong container"] --> G["Trust store của image runtime"]
    G --> C
    H["Host curl / OpenSSL"] --> I["CA store / TLS backend của host tool"]
    I --> C
~~~

Các lớp cần xét:

| Hoạt động | Thành phần xác minh TLS | Hệ quả |
| --- | --- | --- |
| `docker pull`, `docker push` thông thường | Docker Engine/registry client | Cần CA của daemon đúng host/context |
| `docker buildx build` với builder riêng | BuildKit builder và/hoặc daemon tùy driver và thao tác | Builder từ xa hoặc `docker-container` có thể cần cấu hình CA riêng |
| `RUN curl https://...` trong Dockerfile | Chương trình curl chạy **bên trong build container** | Trust store của filesystem stage build |
| Ứng dụng production gọi HTTPS registry/API | Chương trình chạy trong **runtime image** | CA bundle của runtime image |
| `curl https://...` trên laptop | curl/TLS backend trên laptop | Thành công tại host không chứng minh các lớp khác thành công |

### 7.1. Buildx driver và CA của builder

Với driver `docker-container`, BuildKit thường chạy trong một container/service riêng. Chứng chỉ CA mà daemon Docker dùng khi pull image không nhất thiết được tự động áp dụng đầy đủ cho **mọi yêu cầu HTTPS** do buildkitd phát ra, đặc biệt khi kết nối tới registry có CA riêng hoặc token service riêng.

BuildKit hỗ trợ cấu hình registry trong `buildkitd.toml`. Mẫu minh họa:

~~~toml
[registry."registry.example.com:5000"]
  ca = ["/etc/buildkit/certs/corp-registry-ca.crt"]
~~~

Trong thiết lập thực tế, đường dẫn `/etc/buildkit/certs/corp-registry-ca.crt` phải là đường dẫn **hợp lệ theo cơ chế phân phối certificate cho builder**. Với `docker buildx create --buildkitd-config ...` hoặc `--config ...`, Buildx có thể xử lý/copy certificate files được khai báo cho builder container, nhưng cách mount/ánh xạ cần kiểm tra theo driver, phiên bản và hướng dẫn chính thức. Đây là mẫu cấu hình, **không chạy nguyên xi** nếu file CA chưa được cung cấp.

Kiểm tra builder đang dùng:

~~~bash
docker context ls
docker buildx ls
docker buildx inspect --bootstrap
~~~

Sau khi cấu hình lại, thực hiện build/pull phù hợp để xác minh. Không coi việc tạo file `buildkitd.toml` trên laptop là đủ nếu build đang chạy ở node từ xa có network/trust store khác.

### 7.2. CA cho ứng dụng trong image runtime

Nếu ứng dụng trong container gọi API HTTPS dùng private CA, đó là **kết nối outbound của ứng dụng**, không phải bước `docker pull`. Ví dụ image `scratch` không có trust store mặc định; có thể cần copy CA bundle phù hợp, hoặc cấu hình runtime trust theo ngôn ngữ.

Ví dụ multi-stage Go:

~~~dockerfile
FROM alpine:3.21 AS certs
RUN apk add --no-cache ca-certificates

FROM scratch AS runtime
COPY --from=certs /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/server /server
USER 10001:10001
ENTRYPOINT ["/server"]
~~~

Đây là **đoạn Dockerfile minh họa** đòi hỏi stage `build` tạo `/out/server` và những stage phù hợp khác; không phải file hoàn chỉnh độc lập. Với private CA, có thể cần đưa CA đáng tin cậy vào bundle/runtime theo cơ chế được duyệt. Không nhúng **client private key** hoặc thông tin đăng nhập registry vào image runtime chỉ để sửa lỗi TLS.

### 7.3. Token service có hostname khác registry

Registry có thể challenge một token realm như:

~~~text
https://auth.example.com/token
~~~

Client lúc này cần kết nối HTTPS tới **auth.example.com**. CA chain hoặc DNS của token service có thể khác registry. Vì vậy `docker login`/pull có thể thất bại ở bước xin token dù `curl https://registry.example.com/v2/` đã xác minh TLS thành công. Cần đọc toàn bộ lỗi để xác định endpoint thực sự bị từ chối.

## 8. Mutual TLS (mTLS): khi registry yêu cầu certificate từ client

Trong **TLS thông thường**, client xác minh server certificate. Với **mTLS**, server còn yêu cầu client trình certificate và chứng minh có private key tương ứng. Cơ chế này đôi khi dùng tại reverse proxy, registry nội bộ hoặc môi trường có yêu cầu định danh máy/CI nghiêm ngặt.

~~~mermaid
sequenceDiagram
    participant D as Docker Engine / client
    participant R as TLS endpoint của Registry
    R-->>D: Server cert + chain
    Note over D: Verify SAN và CA server
    R->>D: Yêu cầu client certificate
    D-->>R: Client cert + chứng minh sở hữu private key
    Note over R: Kiểm tra CA, chính sách client identity
    D->>R: HTTP /v2/ sau TLS
    R-->>D: 200 hoặc 401 authentication challenge
~~~

**mTLS không tự cấp quyền push mọi repository**. Sau khi mTLS thành công, hệ thống vẫn có thể yêu cầu `docker login`/Bearer token và áp dụng ACL. Ngược lại, nhập đúng username/password cũng không giải quyết lỗi TLS khi server bắt buộc client certificate.

Quản lý mTLS cần:

- Cấp certificate từ CA được server tin cậy, đúng client-auth usage và thời hạn phù hợp.
- Lưu **private key** ở nơi được bảo vệ, cấp đúng quyền đọc cho tiến trình cần dùng; tuyệt đối không commit Git hoặc bake vào image.
- Kiểm soát vòng đời, thu hồi, rotation và inventory các CI runner/daemon được cấp key.
- Phân biệt certificate **ký cho server** với certificate **dùng xác thực client**.

Nếu lỗi dạng `tls: bad certificate` hoặc `certificate required`, kiểm tra chính sách mTLS ở registry/reverse proxy trước khi thay token HTTP.

## 9. Xác thực registry an toàn bằng Docker CLI

Sau khi xác minh TLS, hãy kiểm tra identity và quyền repository. Lệnh:

~~~bash
docker login registry.example.com
~~~

thường yêu cầu username và password/token theo cơ chế registry. Một số registry tích hợp SSO, robot account hoặc access token thay vì mật khẩu tài khoản. Cách đăng nhập và quyền có thể thay đổi theo nhà cung cấp.

Với CI, ưu tiên **token ngắn hạn và giới hạn quyền**, cấp qua secret manager, truyền vào Docker CLI qua standard input thay vì ghi trực tiếp trong tham số:

~~~bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" --password-stdin
~~~

Khối lệnh này dành cho Bash/zsh/runner có biến môi trường được cấp an toàn. Trên PowerShell, cần dùng cú pháp pipe phù hợp; không coi biến `REGISTRY_TOKEN` tự động là an toàn nếu đã được in vào log hoặc lưu trong cấu hình CI không được bảo vệ. Không dùng tài khoản có quyền quản trị registry cho một job chỉ cần `pull`.

Docker có thể dùng **credential helper** hoặc cấu hình trong `~/.docker/config.json` để lưu thông tin đăng nhập. Nếu không có helper phù hợp, credential có thể được lưu ở dạng không mã hóa mạnh (ví dụ base64 trong auth config) nên phải bảo vệ file và tài khoản hệ điều hành. Không đưa `config.json` chứa credential vào Docker image, build context hoặc artifact CI.

### 9.1. Kiểm tra đúng repository và quyền

Ví dụ minh họa:

~~~bash
docker pull registry.example.com/team/api:1.4
docker tag team-api:local registry.example.com/team/api:1.4
docker push registry.example.com/team/api:1.4
~~~

Những lệnh này **không chạy được** nếu image `team-api:local` chưa tồn tại hoặc registry/repository không được phép. Chỉ push tới namespace bạn kiểm soát; không thử nâng quyền hoặc ghi đè tag của dự án khác để kiểm tra.

Điều cần xác minh khi pull thành công nhưng push thất bại:

- Token có quyền `push` tại **đúng** `team/api` không?
- Repository/namespace có được tạo hoặc cho phép tự tạo không?
- Chính sách tag immutability hoặc protected tag có cấm ghi đè `1.4` không?
- Registry quota, size limit và policy scan/signature có chặn push không?
- CLI/CI đang dùng đúng credential helper, Docker context và user hay không?

`docker logout registry.example.com` có thể xóa credential lưu tại client cho endpoint đó, nhưng không mặc nhiên vô hiệu hóa token đã phát hành ở máy chủ; việc thu hồi token cần thực hiện tại hệ thống quản lý danh tính/registry.

## 10. Bài thực hành TLS registry trên máy cá nhân (tùy chọn)

Thực hành dưới đây tạo một **CA và server certificate tự ký chỉ cho mục đích học tập**, dựng registry không có HTTP authentication, rồi thử TLS verification. Nó **không phải cấu hình production**. Thực hiện trong môi trường thử nghiệm do bạn quản lý; không đem CA/private key của lab dùng cho hệ thống thật và không sửa trust store máy công ty khi chưa có quyền.

### 10.1. Tạo CA và server certificate cho localhost

Ví dụ dành cho Bash/zsh/WSL có OpenSSL:

~~~bash
mkdir -p certs
openssl req -x509 -newkey rsa:3072 -nodes -sha256 \
  -keyout certs/lab-ca.key -out certs/lab-ca.crt -days 2 \
  -subj "/CN=Local Registry Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl req -new -newkey rsa:3072 -nodes -sha256 \
  -keyout certs/registry.key -out certs/registry.csr \
  -subj "/CN=localhost"

printf 'subjectAltName=DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n' > certs/server.ext
openssl x509 -req -in certs/registry.csr \
  -CA certs/lab-ca.crt -CAkey certs/lab-ca.key -CAcreateserial \
  -out certs/registry.crt -days 2 -sha256 -extfile certs/server.ext
~~~

Hai private keys `lab-ca.key` và `registry.key` được tạo **không mã hóa** cho lab trong thư mục cô lập. Chỉ làm với khóa giả, hạn chế quyền đọc thư mục, không commit/push/upload. Với production cần quy trình PKI, key protection và rotation riêng; **không dùng tùy chọn ` -nodes ` với khóa production mà không có biện pháp bảo vệ tương đương**.

Kiểm tra certificate:

~~~bash
openssl x509 -in certs/registry.crt -noout -subject -issuer -dates -ext subjectAltName
openssl verify -CAfile certs/lab-ca.crt certs/registry.crt
~~~

Kết quả xác minh chain dự kiến thành công nếu bạn đã tạo các file đúng. `localhost` và `127.0.0.1` đều có SAN tương ứng; certificate có thời hạn ngắn hai ngày để tránh người học tiếp tục dùng nhầm trong hệ thống lâu dài.

### 10.2. Chạy registry hỗ trợ HTTPS

Registry chỉ cần certificate server và **private key server**, không cần private key của CA dùng để ký. Tách hai file runtime khỏi thư mục chứa `lab-ca.key` để không mount nhầm khóa CA vào registry container:

~~~bash
mkdir -p certs/registry-endpoint
cp certs/registry.crt certs/registry.key certs/registry-endpoint/
~~~

Với Bash/zsh tại thư mục lab:

~~~bash
docker run -d --name tls-registry-lab \
  -p 127.0.0.1:5005:5000 \
  -v "$PWD/certs/registry-endpoint:/certs:ro" \
  -e REGISTRY_HTTP_TLS_CERTIFICATE=/certs/registry.crt \
  -e REGISTRY_HTTP_TLS_KEY=/certs/registry.key \
  registry:2
~~~

Đây là image Docker Distribution registry dùng cho lab, **không có authentication** nên cổng host chỉ publish ở loopback. Trên Docker Desktop Windows, cú pháp bind mount/đường dẫn host khác Bash Linux; dùng đường dẫn chia sẻ được Docker Desktop chấp nhận và lệnh một dòng PowerShell tương ứng. Không mở registry lab ra Internet.

Thử:

~~~bash
curl --cacert certs/lab-ca.crt -i https://localhost:5005/v2/
~~~

Vì registry lab không bật HTTP auth, phản hồi dự kiến là `200 OK`. Nếu bỏ `--cacert`, curl trên máy chưa tin CA lab thường báo lỗi certificate authority; đó là kết quả **đúng** vì đây là CA tự tạo.

### 10.3. Thử với Docker Engine

Docker Engine cần tin cậy riêng CA của registry endpoint `localhost:5005`. Trên host Linux mà bạn quản trị và được phép cấu hình trust:

~~~bash
sudo mkdir -p /etc/docker/certs.d/localhost:5005
sudo install -m 0644 certs/lab-ca.crt /etc/docker/certs.d/localhost:5005/ca.crt
~~~

Sau khi xác minh Engine đã nhận CA theo hướng dẫn của phiên bản đang chạy, chỉ thử với image không nhạy cảm:

~~~bash
docker pull alpine:3.21
docker tag alpine:3.21 localhost:5005/lab/alpine:demo
docker push localhost:5005/lab/alpine:demo
docker pull localhost:5005/lab/alpine:demo
~~~

**Lưu ý Docker Desktop và remote daemon:** cách cài CA có thể khác, và `localhost` nhìn từ backend/daemon có thể được xử lý khác môi trường Linux host. Nếu Docker push không tới được registry lab, cần kiểm tra endpoint thực mà daemon truy cập, port forwarding, trust store và Docker context; không dùng `--insecure-registry` chỉ để làm bài hoàn tất.

Sau lab, dừng và xóa đúng container thử nghiệm:

~~~bash
docker stop tls-registry-lab
docker rm tls-registry-lab
~~~

Đối với CA lab đã được cài vào Docker daemon trust store, cần **gỡ đúng mục CA lab** theo quy trình quản trị của máy khi kết thúc thực hành. Các file có private key ở thư mục `certs` cũng cần dọn an toàn theo quyền bạn có; không sử dụng chúng cho mục đích ngoài lab. Không xóa toàn bộ thư mục `/etc/docker/certs.d` vì có thể có chứng chỉ của registry thật.

## 11. Quy trình điều tra sự cố thực tế

Giả sử CI báo:

~~~text
failed to do request: Head "https://registry.example.com/v2/...":
x509: certificate signed by unknown authority
~~~

Làm theo chuỗi câu hỏi để khoanh vùng:

~~~mermaid
flowchart TD
    A["docker login/pull/push/build lỗi"] --> B{"Đã có HTTP response hợp lệ?"}
    B -->|Không| C["DNS + TCP + proxy + TLS"]
    C --> D{"Có x509/certificate error?"}
    D -->|Có| E["SAN, chain, time, CA trust, SNI"]
    D -->|Không| F["Network/firewall/port/proxy"]
    B -->|Có| G{"Status là 401/403?"}
    G -->|401| H["WWW-Authenticate + credential/token realm"]
    G -->|403| I["Repository scope/role/policy"]
    G -->|Khác| J["Route /v2/, tag/manifest và registry log"]
    E --> K["Sửa đúng trust store của Engine/BuildKit"]
    F --> L["Kiểm tra hạ tầng mạng"]
    H --> M["Sửa auth flow và token"]
    I --> N["Sửa quyền hợp lệ"]
    J --> O["Xác minh artifact/endpoint"]
~~~

### 11.1. Checklist theo thứ tự

1. **Lấy nguyên văn lỗi và endpoint thật**: registry host, cổng, đường dẫn API và lệnh nào gọi; che credential/token trước khi gửi ticket.
2. **Xác định client thực sự**: Docker Engine cục bộ, remote daemon, Buildx builder, một bước `RUN curl` hay ứng dụng trong container.
3. **Kiểm tra DNS/TCP/proxy** từ đúng môi trường có lỗi, không chỉ laptop của người điều tra.
4. **Kiểm tra TLS server** với SNI, SAN, thời gian, chain và CA do tổ chức cấp; nếu có proxy inspection, kiểm tra certificate client thực sự nhìn thấy.
5. **Chỉ sau khi TLS pass**, xem HTTP `/v2/` và `WWW-Authenticate`, token realm, user, token expiry và repository scope.
6. **Kiểm tra quyền artifact**: repository/tag có tồn tại, policy pull/push, tag immutability và tenant/namespace.
7. **Khắc phục có kiểm soát**: cập nhật server chain hoặc CA đúng client, sửa trust/auth/ACL; tránh bỏ qua TLS verify.
8. **Kiểm thử end-to-end** bằng pull/push/build thực tế trên đúng builder/runner và ghi lại kết quả không chứa bí mật.

### 11.2. Bảng tình huống: thông báo, dữ liệu và hành động

| Tình huống | Dữ liệu cần lấy | Hành động phù hợp |
| --- | --- | --- |
| Laptop pull được, CI runner báo unknown authority | Docker context, builder, CA chain, proxy CA trên runner | Phân phối CA đúng hệ thống theo chính sách |
| `curl` pass, `docker pull` x509 lỗi | TLS backend của curl và daemon trust store | Cấu hình CA cho daemon đúng host/port |
| `docker pull` pass, `buildx build` x509 lỗi | Buildx driver, buildkitd config, token service URL | Cấu hình trust cho builder hoặc endpoint auth |
| `x509` sau khi registry đổi ingress | SAN/chain của certificate mới, SNI và hostname routing | Sửa ingress/full chain, rollback cert lỗi |
| HTTP 401 dù `docker login` từng thành công | Expired token, auth realm, credential helper, CI identity | Refresh credential, kiểm tra service/scope |
| HTTP 403 chỉ khi push | Role `push`, namespace, policy tag bất biến | Yêu cầu quyền hợp lệ hoặc chọn tag/repository được phép |
| Pull tag không tồn tại | Repository/path/tag/digest, manifest API | Sửa image reference hoặc publish tag đúng |
| TLS báo certificate hết hạn | `notAfter`, hệ thống phát hành, đồng hồ | Gia hạn/rotation và triển khai full chain |
| Dùng IP báo hostname mismatch | IP SAN và tên image reference | Dùng hostname có SAN hoặc cấp cert chứa IP SAN phù hợp |
| Proxy trả HTML/404 ở `/v2/` | Host header, route, HTTPS listener và reverse proxy logs | Sửa routing/port và cấu hình proxy |
| mTLS báo certificate required | Client cert/key, CA trust server, EKU và policy | Cấp cert đúng identity, không thay bằng password |
| Sau thêm CA vẫn lỗi | CA sai, path sai `host:port`, daemon chưa nhận, endpoint khác | Kiểm tra fingerprint/chain, context và restart theo hướng dẫn |

### 11.3. Những cách “sửa nhanh” không nên dùng

- Đặt registry production vào `insecure-registries` mà không đánh giá rủi ro.
- Thêm `curl -k`, `wget --no-check-certificate` hoặc tắt verify trong ứng dụng để che lỗi CA.
- Tải một CA từ nguồn không được xác minh rồi thêm vào trust store hệ thống.
- Copy private key/server certificate của registry vào image client không cần thiết.
- In password/token đầy đủ bằng `docker login -p ...`, logging verbose hoặc commit `~/.docker/config.json`.
- Cấp quyền `push` rộng cho toàn bộ CI khi job chỉ cần `pull`.

Những việc này làm giảm khả năng xác minh danh tính hoặc mở rộng phạm vi credential; không phải giải pháp bền vững cho registry vận hành.

## 12. Vận hành registry: rotation, giám sát và chuỗi cung ứng

Một registry hoạt động ổn định cần kế hoạch TLS certificate và identity lifecycle, không chỉ sửa khi hết hạn.

### 12.1. Quy trình luân chuyển chứng chỉ

1. Quản lý inventory các hostname/port, reverse proxies, auth endpoints và certificate SAN tương ứng.
2. Theo dõi `notAfter`, cấu hình cảnh báo hết hạn sớm và chu kỳ cấp lại certificate.
3. Nếu đổi CA/intermediate, triển khai **trust chain mới** tới các client/daemon/builder phù hợp trước khi thay server certificate theo kế hoạch tương thích.
4. Thay certificate trên TLS endpoint đúng cách, kiểm tra SNI/full chain và reload/restart dịch vụ theo hướng dẫn.
5. Kiểm thử lại `curl`, `docker login`, `docker pull`, `docker push` và build từ CI runner đại diện.
6. Thu hồi certificate/key cũ khi cần, bảo vệ private key mới và kiểm soát quyền truy cập.

**Tránh “đổi CA trong một lần rồi hy vọng tất cả client hoạt động”.** Những daemon/builders chạy xa và image runtime tối giản có thể có trust store được cập nhật ở thời điểm khác nhau. Cần kế hoạch tương thích và kiểm tra các luồng traffic quan trọng.

### 12.2. Kiểm tra bảo mật artifact ngoài TLS

TLS bảo vệ **đường truyền** tới registry và xác minh TLS server; nó không tự chứng minh image an toàn hoặc do đúng pipeline tạo. Với supply chain, cần kết hợp:

- Quản lý image bằng **digest** để tránh tag bị trỏ lại ngoài dự kiến.
- Kiểm soát `push` vào repository/namespace và tag immutable nếu phù hợp.
- Kiểm tra chữ ký, provenance/SBOM và kết quả scan theo công cụ/chính sách tổ chức.
- Không đưa secret vào Dockerfile `ARG`/`ENV` hay layer image; dùng BuildKit secret/SSH mount.
- Bảo vệ credential helpers, token trong CI, build cache và các nhân sự có quyền Docker Engine.
- Giới hạn network/egress, CPU/RAM và policies trong môi trường vận hành registry/builder; kiểm tra log không chứa secrets.

Một kết nối HTTPS đã xác minh danh tính registry là điều kiện quan trọng, nhưng artifact vẫn cần được kiểm chứng trước khi triển khai container.

## 13. Bài thực hành và tiêu chí hoàn thành

### Bài A — Phân biệt TLS và HTTP authentication

1. Vẽ lại thứ tự DNS/TCP → TLS → `GET /v2/` → `401 WWW-Authenticate` → token → manifest/layer.
2. Giải thích vì sao `x509: unknown authority` xảy ra trước khi có thể kiểm tra password.
3. Nếu `GET /v2/` trả `401` với header Bearer, nêu vì sao đây có thể là hành vi bình thường.
4. Với tình huống pull được nhưng push bị `403`, chỉ ra những quyền repository cần kiểm tra.
5. Giải thích vì sao mTLS không tự thay thế Bearer token authorization.

### Bài B — Đọc certificate và xác định chuỗi tin cậy

1. Trên registry được phép kiểm tra, dùng `openssl s_client` với đúng ` -servername ` và cổng.
2. Đọc SAN, Issuer, Not Before/Not After; xác định root CA và intermediate CA nào cần thiết.
3. Giả sử certificate chỉ có `DNS:registry.example.com` nhưng CLI kết nối bằng `10.0.0.20`: đề xuất hai cách sửa **an toàn**.
4. Giả sử một máy báo `unknown authority` do thiếu intermediate; nêu vì sao chỉ import root vào client chưa chắc đủ.
5. Mô tả sự khác nhau giữa trust store của `curl`, Docker daemon, BuildKit builder và ứng dụng trong container.

### Bài C — Registry TLS cục bộ

1. Nếu được phép, dựng registry HTTPS `localhost:5005` với chứng chỉ lab ngắn hạn như phần 10.
2. Kiểm tra bằng `curl --cacert` và xác minh `/v2/` trả về 200 khi registry không bật authentication.
3. Cấu hình per-registry CA ở Docker daemon đúng môi trường, rồi thử pull/push một image thí nghiệm.
4. Gỡ CA lab và dữ liệu khóa **đúng phạm vi** sau khi học, không xóa hoặc chỉnh trust store của hệ thống khác.
5. Giải thích vì sao bài lab không nên dùng `insecure-registries` như cách rút ngắn các bước.

### Bài D — Chẩn đoán CI lỗi trong khi laptop hoạt động

Giả sử developer có thể `docker pull` từ registry nội bộ, nhưng một CI job dùng Buildx báo `x509` khi truy cập token service:

1. Ghi lại **hostname thực sự lỗi**, Docker context, Buildx driver và builder node.
2. Phân biệt nơi phải cài CA: daemon trên laptop, BuildKit builder và endpoint `auth.example.com`.
3. Mô tả cách kiểm tra certificate chain mà không tắt TLS verify.
4. Sau khi TLS thành công, đề xuất cách xác minh token scope, quyền `pull`/`push` và credential helper.
5. Nêu biện pháp bảo vệ token khi truyền bằng `docker login --password-stdin` và khi lưu trong CI.

### Tiêu chí hoàn thành

Bạn đạt mục tiêu khi có thể phân tách **TLS server trust**, **mTLS client authentication**, **registry user/token authentication** và **repository authorization**; kiểm tra chứng chỉ đúng hostname/SNI/chain; xác định đúng trust store của Docker Engine hoặc BuildKit; xử lý x509/401/403 có bằng chứng; và thiết kế quy trình registry/CI không phải tắt kiểm tra TLS để hoạt động.

Đây là nền tảng vận hành registry an toàn cho vòng đời Docker image: build bằng Dockerfile/BuildKit, xác minh artifact, push lên registry, pull theo digest và triển khai container bằng Docker Engine hoặc Compose.

### Tài liệu tham khảo

- [Docker Engine: Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/)
- [Docker Engine: Configure daemon with proxy](https://docs.docker.com/engine/daemon/proxy/)
- [Docker Desktop: Networking và cấu hình proxy](https://docs.docker.com/desktop/features/networking/)
- [Docker: BuildKit registry configuration](https://docs.docker.com/build/buildkit/configure/)
- [Docker: Buildx create](https://docs.docker.com/reference/cli/docker/buildx/create/)
- [Docker CLI: docker login](https://docs.docker.com/reference/cli/docker/login/)
- [Docker CLI: docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/)
- [Docker CLI: docker image push](https://docs.docker.com/reference/cli/docker/image/push/)
- [Docker Distribution: Registry authentication](https://distribution.github.io/distribution/spec/auth/token/)
- [Docker Distribution: HTTP API V2](https://distribution.github.io/distribution/spec/api/)
- [RFC 5280: Internet X.509 Public Key Infrastructure Certificate Profile](https://www.rfc-editor.org/rfc/rfc5280)
