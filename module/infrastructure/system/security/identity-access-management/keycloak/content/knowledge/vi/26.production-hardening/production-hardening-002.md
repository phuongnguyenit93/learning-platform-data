# TLS đầu vào cùng TLS cho kết nối đi ra

## Mục tiêu và phạm vi

Một trình duyệt hiển thị kết nối HTTPS tới trang đăng nhập chưa chứng minh toàn bộ hệ thống Keycloak đã được bảo vệ bằng TLS. Lưu lượng có thể bị giải mã tại reverse proxy rồi đi tiếp bằng HTTP. Keycloak cũng có thể gọi LDAP, SMTP, IdP hoặc database qua kết nối không xác minh đúng máy chủ.

Trong chương **Bảo vệ sản xuất**, bài học này giúp bạn:

- Vẽ được từng chặng TLS khi truy cập Keycloak trực tiếp, qua proxy hoặc qua service mesh.
- Phân biệt chứng thư máy chủ, khóa riêng, kho tin cậy và khóa ký token của realm.
- Bảo vệ cả kết nối đến Keycloak và kết nối do Keycloak chủ động tạo ra.
- Kiểm tra chuỗi chứng thư, hostname, SNI, giao thức, thay chứng thư và thay CA.
- Chẩn đoán lỗi mà không tắt kiểm tra chứng thư trong production.

Ví dụ dùng realm `learning`, hostname công khai `sso.example.org` và các dịch vụ nội bộ của một nền tảng học tập. Kiến thức áp dụng cho hạ tầng bảo mật chung, không phụ thuộc ngôn ngữ hay framework của ứng dụng sử dụng Keycloak. Các domain, IP và đường dẫn đều là minh họa.

## 1. Liệt kê từng chặng thay vì nói chung “đã bật HTTPS”

### 1.1. TLS đầu vào

Kết nối đầu vào là kết nối mà Keycloak hoặc một proxy phía trước đóng vai trò máy chủ:

- Trình duyệt mở trang đăng nhập và Account Console.
- Ứng dụng gọi token endpoint, discovery, JWKS hoặc endpoint giao thức khác.
- Công cụ quản trị gọi Admin Console và Admin API.
- Proxy hoặc load balancer kết nối tới node Keycloak.
- Hệ thống giám sát gọi giao diện quản lý được cho phép.

Chủ thể trình bày chứng thư và nơi kết thúc TLS có thể khác nhau tùy kiến trúc. Cần biết chính xác điểm giải mã và ai nhìn thấy mật khẩu, authorization code, token hoặc cookie sau khi giải mã.

### 1.2. TLS cho kết nối đi ra

Keycloak có thể đóng vai trò client khi:

| Đích kết nối | Dữ liệu hoặc chức năng nhạy cảm |
|---|---|
| IdP OIDC ngoài | Discovery, JWKS, client authentication, trao đổi token |
| IdP/tích hợp SAML | Metadata, artifact resolution hoặc giao tiếp backchannel theo cấu hình |
| LDAP/AD | Bind credential, truy vấn người dùng, xác thực hoặc đồng bộ |
| SMTP | Credential gửi thư, thông tin người nhận, nội dung thông báo |
| Database | Người dùng, client, cấu hình realm và dữ liệu vận hành |
| Ứng dụng tích hợp | Backchannel logout hoặc các callback phù hợp giao thức |
| Dịch vụ mở rộng | Phụ thuộc do provider hoặc extension được triển khai bổ sung |

Không phải tất cả giao thức này dùng chung một cấu hình TLS. Cần kiểm tra từng client giao thức, phiên bản và cách triển khai. Nếu có lưu lượng giữa các node hoặc tới hệ thống cache bên ngoài, đưa nó vào sơ đồ riêng và bảo vệ theo kiến trúc cụm; HTTPS ở cổng công khai không tự bảo vệ chặng đó.

```mermaid
flowchart LR
    B[Trình duyệt / Ứng dụng] -->|TLS A| P[Reverse proxy]
    P -->|TLS B hoặc HTTP có rủi ro được đánh giá| K[Keycloak]
    K -->|TLS C| I[IdP ngoài]
    K -->|LDAPS / STARTTLS| L[LDAP]
    K -->|SMTP qua TLS| M[Mail server]
    K -->|TLS database| D[Database]
```

TLS A, B và C là các phiên riêng. Thành công của A không chứng minh B hoặc C đã được mã hóa và xác minh.

## 2. Bốn thành phần cần phân biệt

### 2.1. Chứng thư máy chủ và khóa riêng

Máy chủ trình bày chứng thư để bên kết nối kiểm tra danh tính. Chứng thư thường chứa khóa công khai, danh tính được cấp, thời hạn và thông tin phục vụ xây dựng chuỗi tin cậy. Khóa riêng tương ứng phải được bảo vệ và chỉ cấp cho thành phần thực sự kết thúc TLS.

Nếu proxy kết thúc TLS công khai, private key của chứng thư công khai nằm ở proxy hoặc hệ thống TLS của nó. Nếu proxy thiết lập TLS mới tới Keycloak, Keycloak cần chứng thư và khóa cho chặng backend riêng. Hai chứng thư có thể khác nhau, miễn mỗi bên kiểm tra đúng danh tính đã thiết kế.

Không gửi private key cho bên cần xác minh máy chủ. Bên xác minh chỉ cần nguồn tin cậy công khai phù hợp.

### 2.2. Kho tin cậy

Kho tin cậy xác định những CA hoặc chứng thư mà client/server được phép dùng để xác minh đối tác. Thêm một CA không tạo private key cho máy chủ và không sửa tên máy chủ trong chứng thư.

Với TLS một chiều, Keycloak gọi IdP ngoài cần tin chứng thư máy chủ của IdP. Với mTLS, máy chủ còn xác minh chứng thư client. Hai chiều tin cậy phải được xác định riêng.

CA certificate không cần bí mật như private key, nhưng phải bảo vệ **tính toàn vẹn** của nó. Người có thể thay kho tin cậy có thể khiến hệ thống chấp nhận máy chủ hoặc client không được phép.

### 2.3. Hostname và SNI

Một phiên TLS an toàn cần kiểm tra ít nhất:

1. Chứng thư xây dựng được chuỗi tới nguồn tin cậy được chấp nhận.
2. Chứng thư còn trong thời gian hiệu lực và đáp ứng chính sách sử dụng.
3. Danh tính trong chứng thư phù hợp hostname hoặc IP đang kết nối theo quy tắc xác minh.
4. Đối tác chứng minh có private key tương ứng trong quá trình bắt tay.

SNI giúp máy chủ chọn chứng thư khi có nhiều tên trên cùng điểm kết nối. SNI không thay thế kiểm tra hostname. Một công cụ có thể gửi SNI đúng nhưng vẫn bỏ qua xác minh tên nếu được cấu hình không an toàn.

Không đổi URL từ hostname sang IP để “sửa DNS” rồi tắt kiểm tra tên. Nếu bắt buộc kết nối bằng IP, chứng thư và chính sách phải hỗ trợ danh tính IP đó. Với thử nghiệm định tuyến, dùng cách giữ nguyên hostname/SNI nhưng chọn IP đích có kiểm soát.

### 2.4. Khóa TLS khác khóa ký realm

| Vật liệu | Mục đích | Bên dùng để xác minh |
|---|---|---|
| Chứng thư/khóa HTTPS | Bảo vệ kết nối tới listener hoặc proxy | Trình duyệt, ứng dụng hoặc proxy kết nối |
| CA trong kho tin cậy | Xác định đối tác TLS được tin | Thành phần thực hiện xác minh TLS |
| Khóa ký realm | Ký token và các hiện vật giao thức liên quan | Bên xác minh token/chữ ký |
| Client credential | Xác thực ứng dụng hoặc kết nối theo giao thức | Máy chủ tài nguyên/danh tính tương ứng |

Thay chứng thư HTTPS không tự xoay khóa ký realm. Một access token không hết hạn chỉ vì chứng thư HTTPS cũ vừa hết hạn; nhưng các kết nối mới để lấy token, tải JWKS hoặc refresh có thể thất bại. Ngược lại, JWT có chữ ký hợp lệ không được dùng làm lý do gửi bearer token qua đường truyền không an toàn.

## 3. Chọn cách kết thúc TLS đầu vào

### 3.1. Truy cập HTTPS trực tiếp hoặc TLS passthrough

Trong mô hình trực tiếp, Keycloak kết thúc TLS. Với passthrough, proxy chuyển luồng TLS tới Keycloak mà không giải mã HTTP.

```text
Client ===== phiên TLS =====> Keycloak
                 đi qua proxy TCP nếu có
```

Keycloak phải trình bày chứng thư bao phủ hostname mà client thấy. Proxy không giải mã nên không thể thêm `Forwarded`/`X-Forwarded-*` vào HTTP hoặc lọc đường dẫn HTTP theo cách thông thường. Nếu cần truyền địa chỉ client thật, cơ chế đó phải được thiết kế riêng, chẳng hạn PROXY protocol khi hai phía hỗ trợ và được cấu hình tin cậy.

Không bật chấp nhận forwarded header chỉ vì có một thiết bị được gọi là proxy trong sơ đồ. Cần biết nó thực sự có thể và có nhiệm vụ tạo header nào.

### 3.2. Edge termination với backend HTTP

```text
Client ===== TLS =====> Proxy ----- HTTP -----> Keycloak
```

Mật khẩu và token được bảo vệ trên chặng công khai, nhưng ở chặng backend vẫn có thể là HTTP. Mô hình này cần ranh giới mạng được đánh giá rõ, giới hạn truy cập backend chỉ từ proxy và kiểm soát nơi có thể đọc lưu lượng sau giải mã.

Nếu yêu cầu tổ chức là mã hóa mọi chặng mạng, mô hình backend HTTP không đáp ứng chỉ bằng cách bật HTTPS ở bên ngoài. Có thể cần re-encryption hoặc một lớp mã hóa tương đương được chứng minh trên chặng đó.

HTTP redirect sang HTTPS cũng không làm một request đã chứa credential trở nên an toàn hồi tố. Client phải gửi dữ liệu nhạy cảm tới HTTPS ngay từ đầu.

### 3.3. Re-encryption

```text
Client ===== TLS A =====> Proxy ===== TLS B =====> Keycloak
```

Proxy xác minh chứng thư Keycloak trên chặng B. Bật TLS B nhưng cấu hình proxy `verify off` chỉ tạo mã hóa mà thiếu xác minh danh tính máy chủ theo yêu cầu. Một máy chủ giả có thể được chấp nhận nếu chặng mạng bị chuyển hướng.

Nếu proxy dùng tên backend `keycloak.internal.example.org`, chứng thư backend cần phù hợp tên đó và proxy phải gửi SNI/xác minh tên tương ứng. Chứng thư công khai `sso.example.org` được kiểm tra ở chặng A là một vấn đề riêng.

Các mô hình proxy và lưu ý tin cậy được mô tả trong [Keycloak: Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy). Với service mesh, cũng phải vẽ rõ TLS kết thúc ở sidecar hay trong Keycloak và đoạn nào còn plaintext trong cùng workload; không suy từ nhãn mTLS của mesh rằng mọi socket của ứng dụng đều có cùng tính chất.

## 4. Cấu hình đầu vào: tách listener khỏi URL công bố

### 4.1. Cấu hình PEM minh họa

Ví dụ phần cấu hình TLS của một node Keycloak tự kết thúc HTTPS:

```ini
# Chỉ là phần cấu hình liên quan TLS, không phải cấu hình production đầy đủ.
KC_HOSTNAME=https://sso.example.org
KC_HTTP_ENABLED=false
KC_HTTPS_CERTIFICATE_FILE=/run/keycloak-tls/server-fullchain.pem
KC_HTTPS_CERTIFICATE_KEY_FILE=/run/keycloak-tls/server-key.pem
KC_HTTPS_PROTOCOLS=TLSv1.3,TLSv1.2
```

Đây là tên biến môi trường của Keycloak, được nền tảng triển khai cấp vào tiến trình. Với file `keycloak.conf` hoặc CLI, dùng tên tùy chọn và cú pháp tương ứng, không sao chép nguyên phần biến môi trường sang mọi định dạng.

`KC_HOSTNAME=https://...` mô tả URL công bố; nó không tự tạo chứng thư hoặc bật một listener TLS. Chứng thư và private key phải tồn tại ở đường dẫn đúng, có quyền truy cập phù hợp và cặp khóa phải khớp. Các tùy chọn PEM, giao thức và tải lại chứng thư được mô tả trong [Keycloak: Configuring TLS](https://www.keycloak.org/server/enabletls).

Tập giao thức nêu trên là ví dụ chính sách tương thích phổ biến, không thay thế việc đối chiếu yêu cầu của tổ chức và client thực tế. Không bật lại giao thức lỗi thời chỉ để một client cũ tiếp tục hoạt động mà không có kế hoạch xử lý client đó.

### 4.2. Phần cấu hình khi proxy re-encrypt và tạo X-Forwarded headers

Ngoài HTTPS backend, ví dụ có thể cần:

```ini
KC_PROXY_HEADERS=xforwarded
KC_PROXY_TRUSTED_ADDRESSES=192.0.2.10/32
```

IP trên là địa chỉ minh họa của proxy. Chỉ dùng tùy chọn được phiên bản triển khai hỗ trợ và dùng dải nguồn thật đủ hẹp. Cần đồng thời:

- Proxy ghi đè các header được nó chịu trách nhiệm xác lập, không giữ nguyên giá trị client tùy ý gửi lên.
- Backend chỉ cho phép nguồn kết nối đã thiết kế; không để client đi vòng trực tiếp tới listener.
- Chọn đúng kiểu `forwarded` hoặc `xforwarded` theo proxy, không bật theo phỏng đoán.
- Kiểm tra scheme, host và port mà Keycloak sử dụng để tạo URL.

Những header này ảnh hưởng nhận diện request gốc. Mã hóa TLS giữa proxy và Keycloak không tự làm nội dung một forwarded header do client giả mạo trở nên đáng tin.

### 4.3. Các endpoint quản trị và giám sát

Đăng nhập công khai, quản trị và giám sát có đối tượng truy cập khác nhau. Cần giới hạn network/path cho Admin API, Admin Console và management interface theo thiết kế. Một hostname quản trị riêng không tự tạo ACL chặn mọi đường truy cập khác.

Health check và metrics không nên bị công bố rộng chỉ vì cần load balancer kiểm tra tình trạng. Kiểm tra TLS và client authentication của health checker nếu cấu hình listener quản lý kế thừa thay đổi. Một thay đổi mTLS có thể làm probe mất kết nối dù người dùng thông thường vẫn được phục vụ.

## 5. Outbound TLS: kho tin cậy và xác minh hostname

### 5.1. Cấp CA cần thiết cho Keycloak

Khi gọi một máy chủ dùng CA nội bộ, Keycloak cần nguồn tin cậy phù hợp. Ví dụ cấp thêm file PEM của CA đã được kiểm soát:

```ini
KC_TRUSTSTORE_PATHS=/run/keycloak-trust/corporate-ca.pem
KC_TLS_HOSTNAME_VERIFIER=DEFAULT
```

Đường dẫn là ví dụ; chỉ mount các nguồn tin cậy cần thiết. Nếu cấu hình một thư mục, hiểu rõ provider xử lý những file nào và có quét đệ quy hay không để tránh vô tình đưa thêm CA không liên quan.

Theo hướng dẫn hiện hành, `tls-hostname-verifier` điều khiển xác minh tên cho HTTPS/SMTP đi ra; lựa chọn `ANY` không phù hợp production. Cấu hình này không áp dụng theo cùng cách cho LDAP secure connections, vốn yêu cầu kiểm tra hostname nghiêm ngặt. Xem [Keycloak: Configuring trusted certificates](https://www.keycloak.org/server/keycloak-truststore).

Không coi `KC_TRUSTSTORE_PATHS` là nút bật TLS cho mọi kết nối. Nó cung cấp nguồn tin cậy; mỗi giao thức vẫn cần được cấu hình sử dụng bảo vệ đường truyền và xác minh đúng.

### 5.2. Không tắt trust manager để sửa lỗi tạm thời

Nếu thiếu CA hoặc chuỗi trung gian, hướng sửa là cung cấp chuỗi/chính sách tin cậy đúng. Nếu hostname sai, sửa URL, chứng thư hoặc ánh xạ mạng. Nếu chứng thư hết hạn, thay chứng thư.

Không sửa bằng cách chấp nhận mọi chứng thư hoặc tắt xác minh tên. Hướng dẫn outbound HTTP của Keycloak nêu rõ tùy chọn `disable-trust-manager` không được dùng trong production. Tham khảo [Keycloak: Configuring outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp).

Một kết nối bắt tay thành công khi đã bỏ kiểm tra không chứng minh máy chủ thật đang ở phía bên kia. Đó là phép thử đã bỏ đi chính thuộc tính cần xác minh.

### 5.3. TLS không thay thế kiểm soát endpoint

Một máy chủ không được phép vẫn có thể có chứng thư hợp lệ cho domain của nó. Vì vậy, cần kiểm soát ai được sửa URL IdP, SMTP, LDAP hoặc callback, đồng thời dùng egress policy và danh sách đích phù hợp.

Nếu có proxy outbound làm TLS inspection, cần xác định CA của proxy, phạm vi giải mã và quyền truy cập log của nó. Keycloak có thể đang xác minh chứng thư do proxy inspection cấp lại, không phải trực tiếp chứng thư của IdP ngoài. Đó là thay đổi chuỗi tin cậy cần được đánh giá, không phải chi tiết mạng vô hại.

## 6. Áp dụng cho từng phụ thuộc

### 6.1. OIDC, SAML và HTTPS backchannel

Với IdP ngoài, kiểm tra các endpoint thực sự được gọi: discovery, JWKS, token endpoint, userinfo nếu dùng, metadata hoặc artifact endpoint theo flow. Một URL đầu tiên là HTTPS không bảo đảm mọi URL lấy được từ metadata đều đáp ứng chính sách mong muốn.

Thử một đăng nhập mới tới bước giao tiếp backchannel. Người dùng còn phiên SSO trong Keycloak có thể truy cập ứng dụng mà không chạm IdP ngoài; việc đó không kiểm chứng outbound TLS.

TLS bảo vệ giao tiếp với endpoint. Xác minh chữ ký ID token/SAML, issuer, audience, state, nonce và các điều kiện giao thức vẫn cần được thực hiện đúng. Không bỏ kiểm tra token vì kết nối token endpoint đã dùng HTTPS.

### 6.2. LDAP và STARTTLS

Chọn một phương thức phù hợp máy chủ LDAP:

- LDAPS thiết lập TLS trước các thao tác LDAP trên kết nối.
- STARTTLS nâng cấp kết nối LDAP sang TLS trước khi gửi thông tin nhạy cảm theo chính sách đã cấu hình.

Cần chứng minh rằng khi không thiết lập được TLS, luồng không tiếp tục gửi bind credential bằng plaintext. Không mặc định STARTTLS luôn bắt buộc chỉ vì một nút trong giao diện đã bật; thử tình huống lỗi ở môi trường kiểm soát.

Kiểm tra tên LDAP server, CA tin cậy và chuỗi của từng endpoint/failover replica. Nếu cấu hình nhiều máy chủ, một node đúng chứng thư không đại diện cho tất cả node còn lại.

Tạo kết nối bind mới khi xác minh. Connection pool đã xác thực trước thay đổi có thể che lỗi chứng thư hoặc credential trên các kết nối mới.

### 6.3. SMTP

Cấu hình TLS ngay khi kết nối hoặc STARTTLS theo mail server. Không bật cả hai tùy chọn một cách máy móc. Xác minh hostname của máy chủ mail và chuỗi CA, rồi tạo phiên SMTP mới, xác thực và gửi thư thử tới hộp thư được kiểm soát.

Nếu dùng OAuth token để xác thực gửi thư, có thêm chặng HTTPS tới token endpoint. SMTP TLS thành công không chứng minh chặng lấy token cũng được xác minh đúng.

Không nhầm SMTP TLS với mã hóa nội dung email từ đầu đến cuối. Nó bảo vệ những chặng truyền được thiết lập, còn mail server vẫn có thể đọc nội dung theo thiết kế dịch vụ.

### 6.4. Database

Database chứa dữ liệu nhạy cảm của Keycloak. Bảo vệ kết nối cần **mã hóa và xác minh danh tính máy chủ**, không chỉ chọn một chế độ có chữ `ssl` nhưng chấp nhận mọi chứng thư.

Các phiên bản Keycloak hỗ trợ cấu hình thống nhất có thể dùng các tùy chọn như sau cho PostgreSQL:

```ini
# Phần TLS minh họa, chỉ áp dụng khi phiên bản đang chạy hỗ trợ các tùy chọn này.
KC_DB_TLS_MODE=verify-server
KC_DB_TLS_TRUST_STORE_FILE=/run/keycloak-trust/database-ca.pem
```

Cần đối chiếu định dạng file và khả năng theo nhà cung cấp database/phiên bản. Hướng dẫn chính thức nêu chế độ `verify-server` bảo vệ đường truyền và xác minh máy chủ; xem [Keycloak: Configuring the database](https://www.keycloak.org/server/db).

Không mặc định truststore cho HTTP sẽ tự áp dụng đúng mọi chế độ database. Nếu phiên bản cũ dùng cấu hình riêng của nhà cung cấp, thực hiện theo tài liệu tương ứng và kiểm thử âm tính. Tránh ghi nhiều lớp tùy chọn mâu thuẫn rồi không biết lớp nào có hiệu lực.

### 6.5. mTLS

mTLS thêm xác minh chứng thư client. Cần xác định chứng thư đại diện cho ai, CA nào được tin và quyền nào được cấp sau xác thực. Một client có chứng thư được CA ký không tự động có mọi quyền quản trị hoặc mọi scope.

Khi Keycloak nhận mTLS, việc yêu cầu chứng thư là cấu hình listener/triển khai, không phải một nút cách ly riêng cho từng realm. Với proxy kết thúc mTLS, nếu chuyển thông tin chứng thư qua header, phải dùng cơ chế được hỗ trợ, tin proxy xác minh đúng và chặn client giả mạo header hoặc đi vòng backend.

Các chế độ yêu cầu chứng thư và ảnh hưởng tới management interface cần theo [Keycloak: Configuring trusted certificates for mTLS](https://www.keycloak.org/server/mutual-tls). Thử cả client hợp lệ, không có chứng thư và có chứng thư không được tin.

## 7. Kiểm chứng bằng công cụ và luồng thực tế

### 7.1. Kiểm tra HTTPS không mang credential

Ví dụ Bash dùng `curl` để đọc discovery công khai:

```bash
curl --fail --silent --show-error \
  --cacert /path/to/approved-ca-bundle.pem \
  'https://sso.example.org/realms/learning/.well-known/openid-configuration'
```

Không thêm `--insecure` hoặc `-k`. Nếu dùng CA công khai đã có trong nguồn tin cậy của công cụ, có thể không cần `--cacert`. Nguồn tin cậy của `curl` có thể khác của Keycloak, nên kết quả công cụ không thay thế phép thử từ chính workload.

Để chọn một IP đích trong kiểm thử mà vẫn giữ hostname và SNI:

```bash
curl --fail --silent --show-error \
  --resolve sso.example.org:443:192.0.2.40 \
  --cacert /path/to/approved-ca-bundle.pem \
  'https://sso.example.org/realms/learning/.well-known/openid-configuration'
```

IP trên là minh họa. Không dùng kết quả với một node để kết luận mọi IP sau load balancer đều có cấu hình giống nhau.

### 7.2. Kiểm tra bắt tay và hostname

Ví dụ với OpenSSL trong môi trường có công cụ tương ứng:

```bash
openssl s_client \
  -connect sso.example.org:443 \
  -servername sso.example.org \
  -verify_hostname sso.example.org \
  -verify_return_error \
  -CAfile /path/to/approved-ca-bundle.pem \
  </dev/null
```

`-servername` gửi SNI; `-verify_hostname` yêu cầu kiểm tra tên; `-verify_return_error` khiến lỗi xác minh không chỉ bị hiển thị rồi tiếp tục như thể phép thử đã đạt. Đọc cả kết quả xác minh và exit code theo phiên bản công cụ.

Công cụ này kiểm tra bắt tay TLS. Nó không thử client authentication OIDC, bind LDAP hoặc quyền gửi email. Cần tiếp tục bằng luồng nghiệp vụ tương ứng.

### 7.3. Ma trận kiểm thử âm tính

Thực hiện các trường hợp lỗi bằng endpoint/chứng thư thử trong môi trường kiểm soát; không làm hỏng chứng thư production để chứng minh thiết kế.

| Tình huống | Kết quả mong đợi |
|---|---|
| Chứng thư đúng CA, đúng tên, còn hạn | Bắt tay và luồng hợp lệ thành công |
| Chứng thư ký bởi CA không được tin | Kết nối thất bại; không gửi tiếp dữ liệu nhạy cảm |
| Chứng thư đúng CA nhưng sai hostname | Bị từ chối |
| Chứng thư hết hạn hoặc chưa có hiệu lực | Bị từ chối theo chính sách xác minh |
| Thiếu intermediate cần thiết | Không dựa vào may mắn từ cache của một client; sửa chuỗi máy chủ |
| STARTTLS không thiết lập được | Không tiếp tục bằng plaintext với credential |
| Proxy backend không xác minh chứng thư | Bài kiểm tra phải phát hiện cấu hình không đạt |
| Client gửi forwarded header giả | Không chi phối scheme/host/IP vượt chính sách tin proxy |
| mTLS không có hoặc có chứng thư không được tin | Kết quả đúng chế độ bắt buộc đã thiết kế |
| Endpoint failover dùng chứng thư khác | Vẫn phải được xác minh đầy đủ |
| Thay chứng thư rồi tạo kết nối mới | Quan sát chứng thư mới và luồng vẫn hoạt động |

Cần thử từ vị trí mạng tương ứng: trình duyệt/ứng dụng, proxy và workload Keycloak. Cùng một hostname có thể đi qua đường mạng hoặc nguồn tin cậy khác nhau ở từng vị trí.

## 8. Thay chứng thư và thay CA không gây gián đoạn bất ngờ

### 8.1. Thay leaf certificate cùng CA

Quy trình cơ bản:

1. Cấp chứng thư mới với SAN và mục đích sử dụng đúng, kiểm tra thời hạn và chuỗi.
2. Bảo vệ private key mới bằng cơ chế cấp bí mật phù hợp; không đưa vào image hoặc Git.
3. Triển khai cặp chứng thư/khóa nhất quán, tránh trạng thái một file mới và một file cũ.
4. Áp dụng cơ chế reload hoặc restart được phiên bản và nền tảng hỗ trợ.
5. Tạo bắt tay mới qua các đường truy cập, kiểm tra chứng thư đang được phục vụ và chạy luồng nghiệp vụ.
6. Theo dõi lỗi, rồi xử lý bản cũ và bản sao lưu theo chính sách.

Keycloak có cơ chế tải lại các file TLS thuộc nhóm cấu hình HTTPS theo chu kỳ cấu hình được. Không suy rằng thay file có hiệu lực ngay hoặc chu kỳ đó cũng tải lại mọi nguồn tin cậy outbound. Đối chiếu [hướng dẫn TLS](https://www.keycloak.org/server/enabletls) và quy trình của proxy/secret distributor đang dùng.

Kết nối keep-alive hoặc TLS session đã tồn tại có thể che việc một listener vẫn dùng chứng thư cũ. Phải có phép thử tạo kết nối mới; một request đi trên socket cũ không đủ.

### 8.2. Thay CA cần cửa sổ tin cậy chuyển tiếp

Khi thay CA nội bộ:

```text
Bổ sung tin cậy CA mới tại các client
    -> xác minh CA mới đã tới mọi node
    -> thay chứng thư máy chủ sang chuỗi mới
    -> thử kết nối mới và các đường failover
    -> xác nhận không còn phụ thuộc chuỗi cũ
    -> loại CA cũ theo phạm vi và chính sách
```

Nếu đổi chứng thư máy chủ trước khi client tin CA mới, có thể làm mọi kết nối mới thất bại. Nếu giữ CA cũ vô hạn, bạn duy trì một nguồn tin cậy không còn cần thiết. Danh sách client bao gồm proxy, Keycloak, ứng dụng, health checker và công cụ vận hành liên quan.

Chú ý chuỗi trung gian, cross-signing và những nguồn tin cậy mặc định khác. Xóa một file CA không nhất thiết loại mọi đường xây dựng chuỗi tới cùng danh tính. Nếu CA bị xâm phạm, cần ứng cứu và rút tin cậy có kiểm chứng, thay vì chỉ chờ hết cửa sổ thông thường.

### 8.3. Thu hồi và chính sách chứng thư

Không mặc định mọi client, mọi giao thức đều tự kiểm tra OCSP/CRL với cùng hành vi khi dịch vụ thu hồi không truy cập được. Cần biết khả năng và chính sách của từng thành phần nếu tổ chức yêu cầu kiểm tra thu hồi.

Đồng hồ hệ thống, nguồn CA, đường mạng tới dịch vụ phụ trợ và nguồn phân phối chứng thư đều là phụ thuộc vận hành. Theo dõi chúng bên cạnh ngày hết hạn của leaf certificate.

## 9. Chẩn đoán lỗi theo từng lớp

| Triệu chứng | Câu hỏi cần kiểm tra | Hướng xử lý |
|---|---|---|
| Trình duyệt đúng, Keycloak gọi IdP lỗi | Hai bên có cùng nguồn CA và đường mạng không? | Kiểm tra truststore của workload và endpoint outbound |
| Chỉ một số request lỗi sau thay cert | Có node/proxy hoặc kết nối cũ chưa cập nhật không? | Thử từng đường/node bằng kết nối mới |
| Chuỗi không được tin | Thiếu CA, intermediate hay dùng sai file? | Sửa chuỗi trình bày và nguồn tin cậy đã duyệt |
| Hostname mismatch | URL, SNI và SAN có khớp không? | Sửa danh tính/endpoint, giữ xác minh tên |
| TLS thành công nhưng 401/403 | Credential/giao thức/quyền có đúng không? | Chẩn đoán lớp xác thực và phân quyền riêng |
| LDAP/SMTP TCP kết nối được nhưng luồng lỗi | Có bind/authentication mới và TLS bắt buộc không? | Thử các bước giao thức sau kết nối |
| URL callback thành HTTP hoặc host nội bộ | Hostname và forwarded headers có đúng không? | Sửa URL công bố và chuỗi tin proxy |
| Health check mất sau bật mTLS | Probe có chứng thư và tin cậy đúng không? | Cập nhật cấu hình giao diện quản lý/probe theo thiết kế |
| API/JWKS lỗi dù chứng thư công khai còn hạn | Chặng backend hoặc CA nội bộ có hết hạn không? | Kiểm kê toàn bộ chặng, không chỉ chứng thư bên ngoài |

Log nên ghi endpoint được phép, loại lỗi, node, thời điểm và mã tương quan. Không ghi mật khẩu, cookie, authorization code hay token đầy đủ. Khi tăng mức debug TLS, đánh giá lượng thông tin được ghi và giới hạn thời gian/người truy cập.

Không dùng việc tắt TLS verification làm cách phân loại lỗi rồi để nguyên trong cấu hình. Có thể xác định nguyên nhân bằng chứng thư, truststore và công cụ chẩn đoán mà vẫn giữ yêu cầu an ninh.

## 10. Bài tập áp dụng

Hệ thống có cấu trúc:

- Người dùng truy cập `https://sso.example.org` qua reverse proxy.
- Proxy chuyển tiếp HTTP tới Keycloak trong một subnet dùng chung.
- Keycloak kết nối LDAP qua LDAPS nhưng IdP thử nghiệm được cấu hình bỏ xác minh chứng thư.
- Database bật mã hóa nhưng client chưa xác minh đầy đủ danh tính máy chủ.
- Chứng thư proxy sắp hết hạn trong khi chứng thư LDAP sẽ hết hạn vào tuần sau.

**Yêu cầu:** xác định các khoảng trống và lập thứ tự sửa có thể kiểm chứng.

**Hướng phân tích:**

1. Vẽ riêng chặng người dùng→proxy và proxy→Keycloak. Đánh giá backend HTTP theo yêu cầu mã hóa, quyền subnet và nguy cơ đi vòng; chuyển re-encryption hoặc cơ chế bảo vệ phù hợp nếu cần.
2. Bỏ cấu hình không xác minh IdP bằng cách cấp CA/chuỗi đúng và sửa hostname, rồi thử đăng nhập broker mới. Không dùng phiên SSO cũ làm bằng chứng.
3. Cấu hình database để xác minh máy chủ, dùng đúng nguồn tin cậy và thử kết nối mới, bao gồm failover.
4. Thay chứng thư proxy và LDAP theo các lịch riêng; kiểm tra SAN, chuỗi, triển khai/reload và phép thử sau thay.
5. Kiểm tra forwarded headers, nguồn proxy được tin và chặn truy cập trực tiếp backend.
6. Bổ sung theo dõi thời hạn cho mọi chứng thư trong sơ đồ, không chỉ chứng thư trình duyệt nhìn thấy.

Mẫu kiểm kê tối thiểu cho mỗi chặng:

```text
Nguồn -> đích:
Giao thức và hostname đích:
TLS kết thúc ở đâu:
Danh tính chứng thư/SAN và CA:
Ai xác minh chuỗi và hostname:
Kho tin cậy thực tế:
Có mTLS không, danh tính client là gì:
Phương thức reload và kiểm thử kết nối mới:
Ngày hết hạn và chủ sở hữu:
Bằng chứng kiểm thử hợp lệ/sai CA/sai hostname:
Ngoại lệ còn lại và người chịu trách nhiệm:
```

Một cấu hình TLS production đạt yêu cầu cần có bằng chứng cho **từng chặng**, **từng bên xác minh** và **từng vòng đời chứng thư**. Trang đăng nhập mở được qua HTTPS là điểm khởi đầu; việc bảo vệ phải kéo dài tới các kết nối backend và những hệ thống mà Keycloak tin cậy khi quản lý danh tính.