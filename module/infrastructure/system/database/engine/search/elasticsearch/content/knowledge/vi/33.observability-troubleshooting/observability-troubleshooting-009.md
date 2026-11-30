# Phân biệt lỗi xác thực, phân quyền, chứng chỉ và kết nối

Khi một ứng dụng không gọi được Elasticsearch, thông báo “connection failed” hoặc “security exception” chưa đủ để xác định nguyên nhân. Sự cố có thể nằm ở DNS/firewall, cổng HTTP hoặc transport, TLS certificate, thông tin đăng nhập hay quyền truy cập index/API. Mỗi lớp có dấu hiệu và cách kiểm tra khác nhau; xử lý nhầm lớp thường khiến sự cố kéo dài, ví dụ đổi password khi vấn đề thực tế là certificate hostname mismatch.

Quy trình hiệu quả là kiểm tra từ ngoài vào trong: **kết nối TCP → TLS handshake → HTTP request → authentication → authorization → quyền trên tài nguyên cụ thể**. Khi từng lớp đã được xác nhận, có thể khoanh vùng chính xác lỗi và chỉ thay đổi cấu hình cần thiết.

## 1. Phân biệt bốn nhóm lỗi

| Nhóm | Câu hỏi cần trả lời | Dấu hiệu thường gặp | Lớp cần kiểm tra |
|---|---|---|---|
| Connectivity | Client có mở được kết nối đến đúng host và port không? | DNS lookup thất bại, connection refused, timeout, no route | DNS, route, firewall, listener, port, proxy/load balancer |
| TLS/certificate | Hai đầu có thiết lập được kênh mã hóa và tin cậy certificate không? | Certificate verify failed, hostname mismatch, expired certificate, TLS handshake failure | CA chain, SAN, thời hạn, SNI, protocol/cipher, client certificate |
| Authentication | Elasticsearch có xác định được danh tính của client không? | HTTP `401`, `missing authentication credentials`, `security_exception` liên quan credential | Username/password, API key, token, realm, credential hết hạn hoặc bị thu hồi |
| Authorization | Danh tính đã xác thực có đủ quyền thực hiện hành động không? | HTTP `403`, `security_exception`, `unauthorized` trên index/API | Role, role mapping, API key privileges, index/cluster privileges |

Các lớp này có thứ tự phụ thuộc. Nếu DNS không phân giải hoặc TCP không kết nối được, request chưa đến bước xác thực. Nếu TLS handshake thất bại, client chưa nhận được HTTP response hợp lệ. Nếu Elasticsearch trả `401`, kết nối TCP/TLS và HTTP đã hoạt động đủ để server trả lời; lúc này cần kiểm tra authentication trước. Nếu trả `403`, danh tính thường đã được xác định nhưng không có quyền cần thiết.

```mermaid
flowchart TD
    A[Client gọi Elasticsearch] --> B{DNS và TCP kết nối được?}
    B -->|Không| N[Kiểm tra DNS, route, firewall, host và port]
    B -->|Có| C{TLS handshake thành công?}
    C -->|Không| T[Kiểm tra CA, SAN, expiry, SNI và client certificate]
    C -->|Có| D{HTTP response là gì?}
    D -->|401| U[Authentication: credential, token, realm]
    D -->|403| P[Authorization: role và privilege]
    D -->|2xx| O[Kiểm tra kết quả nghiệp vụ và shard/index]
    D -->|502/503/504| G[Kiểm tra proxy, load balancer và upstream]
    D -->|Khác| X[Đọc response body, headers và Elasticsearch logs]
```

## 2. Bước đầu: xác định đúng endpoint và giao thức

Elasticsearch có hai kênh mạng chính:

| Kênh | Port mặc định thường gặp | Dùng cho |
|---|---:|---|
| HTTP | `9200` | REST API từ ứng dụng, Kibana, curl và công cụ quản trị |
| Transport | `9300` | Giao tiếp node-to-node, cluster coordination và một số kết nối liên cluster |

Port có thể được thay đổi trong cấu hình hoặc bởi container/orchestration. Không mặc định mọi môi trường đều dùng port mặc định. HTTP client phải gọi HTTP endpoint; không dùng transport port như một REST endpoint. Ngược lại, node Elasticsearch cần kết nối transport đến các node khác, không phải HTTP port.

Kiểm tra địa chỉ mà ứng dụng thực sự sử dụng: hostname, port, scheme (`http` hay `https`), path prefix, proxy và DNS view trong môi trường chạy ứng dụng. Một địa chỉ hoạt động từ laptop chưa chắc hoạt động từ container hoặc máy chủ ứng dụng do network namespace, DNS hoặc firewall khác nhau.

Kiểm tra HTTP listener và transport publish address từ Elasticsearch:

```http
GET _nodes/http,transport?filter_path=nodes.*.name,nodes.*.http,nodes.*.transport
```

Thông tin này giúp xác định địa chỉ node công bố cho các kết nối HTTP và transport. Trong môi trường NAT/container, cần bảo đảm publish address có thể được client hoặc node đích truy cập theo đúng luồng mạng.

## 3. Chẩn đoán connectivity: DNS, TCP và firewall

### DNS

Kiểm tra hostname có phân giải thành địa chỉ IP phù hợp từ chính máy/container chạy ứng dụng:

```bash
nslookup es-prod.internal
```

Nếu có nhiều IP, kiểm tra tất cả địa chỉ có thuộc đúng load balancer hoặc node pool. DNS stale, split-horizon DNS hoặc record cũ có thể khiến chỉ một phần request thất bại.

### TCP port

Trên Windows PowerShell:

```powershell
Test-NetConnection es-prod.internal -Port 9200
```

Trên Linux:

```bash
nc -vz es-prod.internal 9200
```

Diễn giải nhanh:

- **Connection refused:** hostname đã phân giải và máy đích có thể trả lời, nhưng không có listener trên port đó hoặc firewall/reverse proxy chủ động từ chối.
- **Connection timed out:** gói tin có thể bị drop bởi firewall, route, security group hoặc endpoint không phản hồi.
- **Name resolution failure:** DNS hoặc hostname cấu hình sai.
- **No route to host:** kiểm tra route, network policy, subnet và trạng thái máy đích.

Nếu TCP port mở nhưng ứng dụng vẫn lỗi, tiếp tục kiểm tra TLS và HTTP. TCP thành công chỉ chứng minh có thể mở socket, chưa chứng minh endpoint đúng là Elasticsearch hoặc client được phép truy cập.

### Phân biệt lỗi proxy/load balancer

Nếu ứng dụng đi qua reverse proxy hoặc load balancer, thử so sánh endpoint qua proxy và endpoint nội bộ được phép truy cập. Response `502`, `503` hoặc `504` thường gợi ý upstream/proxy không sẵn sàng hoặc timeout, nhưng cần xem response body, headers và log để xác định thành phần phát sinh lỗi.

Kiểm tra proxy có:

- Chuyển tiếp đúng `Host` và `Authorization` header.
- Hỗ trợ HTTPS/TLS đến upstream theo đúng cấu hình trust.
- Giữ nguyên path hoặc path prefix của Elasticsearch API.
- Đặt timeout phù hợp với truy vấn dài và snapshot/restore khi đi qua endpoint quản trị.
- Không gửi HTTP request đến transport port hoặc transport traffic đến HTTP port.

Không đưa transport port `9300` ra Internet công khai. Đây là kênh giao tiếp nội bộ giữa các node/cluster và cần được giới hạn trong network tin cậy.

## 4. Chẩn đoán TLS và certificate

Khi Elasticsearch dùng HTTPS, client phải xác minh certificate của server. Lỗi TLS xảy ra trước khi HTTP authentication/authorization được xử lý. Các nguyên nhân thường gặp:

- CA certificate không được client tin cậy hoặc thiếu intermediate CA.
- Certificate hết hạn hoặc chưa có hiệu lực do thời gian hệ thống sai.
- Hostname client dùng không có trong Subject Alternative Name (SAN) của certificate.
- Client kết nối bằng IP nhưng certificate chỉ có DNS SAN, hoặc ngược lại.
- SNI/hostname gửi đến proxy hoặc server không khớp virtual host/certificate.
- Protocol/cipher không tương thích hoặc TLS bị terminate ở proxy với cấu hình upstream sai.
- Server yêu cầu client certificate (mTLS) nhưng client không gửi certificate hợp lệ hoặc certificate không được CA tin cậy.

### Gọi HTTPS với CA đúng

Ví dụ dùng `curl` và CA bundle nội bộ:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  --connect-timeout 5 --max-time 15 \
  https://es-prod.internal:9200/
```

Nếu CA chain, hostname và TLS hợp lệ, client sẽ tiếp tục nhận HTTP response. Nếu Elasticsearch yêu cầu authentication, response có thể là `401`; điều này vẫn chứng minh TLS đã qua được bước kiểm tra của client.

Không dùng `-k` hoặc `--insecure` như giải pháp production. Tùy chọn này bỏ qua xác minh certificate, che giấu lỗi trust/hostname và khiến client dễ bị tấn công trung gian. Chỉ có thể dùng trong một phép thử cô lập để xác nhận lỗi có liên quan đến certificate validation, sau đó phải sửa CA/SAN đúng cách.

### Kiểm tra certificate chain và hostname

Có thể dùng OpenSSL để xem certificate server trình bày và kiểm tra CA:

```bash
openssl s_client -connect es-prod.internal:9200 \
  -servername es-prod.internal \
  -CAfile /etc/company-ca/elastic-http-ca.crt \
  -verify_return_error -showcerts
```

Kiểm tra các thông tin:

- `Verify return code: 0 (ok)` cho biết kiểm tra chain theo CA được chỉ định thành công.
- Subject/SAN có chứa hostname mà client sử dụng.
- `notBefore` và `notAfter` bao phủ thời điểm hiện tại.
- Server gửi đầy đủ intermediate certificate cần thiết.
- TLS handshake hoàn tất và server chọn protocol/cipher mà client hỗ trợ.

Lệnh OpenSSL trên kiểm tra chain và handshake; vẫn cần xác minh hostname theo chính sách client. `curl --cacert` là phép thử hữu ích hơn cho hành vi xác minh HTTPS thực tế của curl.

### Phân biệt HTTP TLS và transport TLS

Elasticsearch có cấu hình TLS riêng cho HTTP và transport. Ví dụ các setting thường gặp:

```yaml
# HTTP layer: client REST kết nối đến node
xpack.security.http.ssl.enabled: true
xpack.security.http.ssl.keystore.path: certs/http.p12

# Transport layer: node kết nối với node
xpack.security.transport.ssl.enabled: true
xpack.security.transport.ssl.verification_mode: certificate
xpack.security.transport.ssl.keystore.path: certs/transport.p12
xpack.security.transport.ssl.certificate_authorities: ["certs/transport-ca.crt"]
```

Đây là cấu hình minh họa; lựa chọn `verification_mode`, certificate/key và CA phụ thuộc topology, cách cấp certificate và phiên bản. Trong production, dùng verification phù hợp, ưu tiên xác minh đầy đủ danh tính node theo thiết kế PKI. Không đặt `verification_mode: none` để né lỗi certificate.

HTTP TLS bảo vệ kết nối từ REST client đến node/proxy. Transport TLS bảo vệ kết nối node-to-node và remote-cluster transport. Một lớp hoạt động không chứng minh lớp còn lại được cấu hình đúng.

### Mutual TLS (mTLS)

Nếu HTTP endpoint yêu cầu client certificate, client phải gửi certificate và private key tương ứng:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  --cert /etc/app-certs/client.crt \
  --key /etc/app-certs/client.key \
  https://es-prod.internal:9200/
```

Server cần trust CA cấp client certificate và cấu hình client authentication phù hợp. TLS client certificate có thể chỉ dùng để thiết lập kênh TLS hoặc được ánh xạ thành danh tính thông qua PKI realm tùy cấu hình. Vì vậy, mTLS thành công không tự động có nghĩa client có quyền đọc/ghi index; vẫn phải kiểm tra authentication mapping và authorization.

## 5. Authentication: xác định danh tính client

Authentication trả lời câu hỏi “client là ai?”. Elasticsearch có thể xác thực qua native realm, LDAP/Active Directory, SAML/OIDC, Kerberos, PKI hoặc API key tùy cấu hình và license/version.

Các lỗi authentication thường gặp:

- Không gửi credential trong khi endpoint yêu cầu xác thực.
- Username/password sai hoặc user bị thay đổi/disable.
- API key bị hết hạn, invalidated hoặc dùng sai encoded value.
- Token hết hạn hoặc issuer/audience không đúng.
- Realm không hoạt động, không tìm thấy user hoặc role mapping identity provider bị lỗi.
- Reverse proxy xóa hoặc không chuyển tiếp `Authorization` header.

### Nhận biết HTTP 401

Ví dụ response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="security" charset="UTF-8"
Content-Type: application/json
```

```json
{
  "error": {
    "type": "security_exception",
    "reason": "missing authentication credentials for REST request [/orders/_search]"
  },
  "status": 401
}
```

`401` thường cho biết request chưa xác thực thành công. Đọc `WWW-Authenticate`, response body và log để biết server đang yêu cầu cơ chế nào. Không kết luận mọi `401` đều là password sai; có thể request không gửi header, proxy đã loại header hoặc token/API key không còn hiệu lực.

### Kiểm tra identity đã được Elasticsearch nhận diện

Sau khi gửi credential, gọi:

```http
GET _security/_authenticate
```

Response có thể cho biết username, roles, authentication type, realm và metadata của identity hiện tại. Dùng API này qua đúng endpoint và cùng cơ chế credential mà ứng dụng đang sử dụng. Nếu API trả `401`, xác thực vẫn chưa thành công.

### Basic authentication

Ví dụ gọi API bằng username/password:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  -u "$ES_USER:$ES_PASSWORD" \
  https://es-prod.internal:9200/_security/_authenticate
```

Biến môi trường chỉ là ví dụ minh họa cách truyền từ runtime; không đặt password trực tiếp trong script, command history, CI log hoặc file cấu hình công khai. Trong production, lấy credential từ secret manager hoặc cơ chế secret injection của nền tảng.

### API key authentication

Ứng dụng có thể dùng API key thay vì mật khẩu người dùng. API key được tạo trên Elasticsearch và giá trị `encoded` được dùng trong header:

```bash
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  -H "Authorization: ApiKey $ES_API_KEY" \
  https://es-prod.internal:9200/_security/_authenticate
```

`$ES_API_KEY` cần chứa đúng giá trị encoded do API tạo key trả về. Lưu key trong secret manager, đặt expiration khi phù hợp, giới hạn quyền theo index/action và có quy trình rotation/revocation. Không nhầm API key encoded với ID hoặc tên key.

## 6. Authorization: kiểm tra role và privilege

Authorization trả lời câu hỏi “identity này được phép làm gì?”. Một user có thể xác thực thành công nhưng không được đọc index, ghi document, xem cluster health hoặc gọi một API quản trị. Trường hợp này thường trả HTTP `403 Forbidden` cùng `security_exception`.

Ví dụ:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
```

```json
{
  "error": {
    "type": "security_exception",
    "reason": "action [indices:data/read/search] is unauthorized for user [orders-reader]"
  },
  "status": 403
}
```

Trong ví dụ, danh tính `orders-reader` đã được nhận diện nhưng thiếu quyền thực hiện search trên index đích.

### Xác định quyền cần thiết

Không cấp quyền `superuser` để sửa nhanh lỗi 403. Xác định API/action và tài nguyên mà ứng dụng cần truy cập, sau đó cấp privilege tối thiểu:

| Nhu cầu | Quyền thường cần xem xét |
|---|---|
| Search document | `read` trên index phù hợp |
| Xem mapping/metadata index | `view_index_metadata` khi API yêu cầu |
| Index/update document | `index` hoặc quyền ghi tương ứng với API/action |
| Chỉ tạo document mới | `create_doc` hoặc quyền phù hợp với thao tác create |
| Xóa document | `delete` hoặc quyền ghi bao gồm hành động cần thiết |
| Xem cluster health/monitoring | `monitor` ở cluster scope hoặc quyền cụ thể của API |
| Quản trị index | Các quyền quản lý index cần thiết, giới hạn theo index pattern |

Tên privilege và yêu cầu cụ thể phụ thuộc API được gọi. Hãy đối chiếu security privilege reference cho endpoint đang sử dụng thay vì thêm quyền rộng theo phỏng đoán.

### Kiểm tra quyền hiệu lực

API `_has_privileges` giúp kiểm tra identity hiện tại có các quyền được yêu cầu hay không:

```http
POST _security/user/_has_privileges
{
  "cluster": ["monitor"],
  "index": [
    {
      "names": ["orders-*"],
      "privileges": ["read", "view_index_metadata"]
    }
  ]
}
```

Response trả về kết quả boolean theo cluster và index privilege. Gọi API bằng đúng identity của ứng dụng để kiểm tra quyền thực tế; kiểm tra bằng tài khoản admin khác có thể cho kết quả khác và không chứng minh ứng dụng đã có quyền.

### Kiểm tra role mapping

Với LDAP, Active Directory, SAML hoặc OIDC, user có thể xác thực thành công nhưng không được ánh xạ vào role mong muốn. Khi đó cần kiểm tra:

- Identity provider trả đúng username, group hoặc claim chưa.
- Role mapping rule có khớp group/claim thực tế không.
- Realm có thứ tự và cấu hình đúng không.
- Role đã gán có index pattern và privilege phù hợp không.
- Thay đổi role mapping đã được áp dụng trên cluster chưa.

Với native realm, kiểm tra user và role assignment qua Security API hoặc Kibana Security UI bằng tài khoản có quyền quản trị phù hợp. Không yêu cầu ứng dụng production dùng tài khoản quản trị để vượt qua role mapping lỗi.

### API key và quyền hiệu lực

API key có thể mang role descriptor riêng. Quyền thực tế của key bị giới hạn bởi quyền của user tạo key và các privilege được khai báo cho key; không thể dùng API key để nâng quyền vượt quá quyền của chủ thể tạo key. Khi API key xác thực được nhưng request trả 403, kiểm tra role descriptor, index names, privilege và trạng thái key.

## 7. Phân biệt lỗi trong Elasticsearch logs và client

HTTP response là góc nhìn của client; Elasticsearch server log giúp xác định realm, certificate hoặc authorization decision. Khi điều tra, ghi lại:

- Timestamp và timezone của request.
- Host/port và endpoint được gọi.
- HTTP status, response body và headers (loại bỏ credential/token).
- Request ID hoặc correlation ID nếu có.
- Username/API key name hoặc identity đã được che thông tin nhạy cảm.
- Node nhận request, proxy/load balancer và nguồn IP.
- Log tương ứng ở Elasticsearch, proxy, identity provider và client.

Không bật logging request body hoặc header theo cách làm lộ password, API key, bearer token hay document nhạy cảm. Khi chia sẻ log trong ticket, hãy redact `Authorization`, cookie, token và các trường nhạy cảm.

Một số dấu hiệu:

| Log/client message | Hướng điều tra |
|---|---|
| `UnknownHostException`, DNS lookup failed | DNS, search domain, resolver và hostname |
| `Connection refused` | Listener, port, service health, firewall reject |
| `Connect timed out`, `No route to host` | Firewall drop, route, security group, network policy |
| `PKIX path building failed`, `unable to find valid certification path` | CA trust, chain và truststore/CA bundle của client |
| `No subject alternative DNS name matching` | SAN của certificate và hostname client dùng |
| `certificate has expired` | Thời hạn certificate, rotation và clock sync |
| `Received fatal alert: bad_certificate` | mTLS, client certificate, CA trust và certificate usage |
| HTTP `401` / `missing authentication credentials` | Authorization header, credential, token và realm |
| HTTP `403` / `action ... is unauthorized` | Role, role mapping và privilege trên index/API |
| HTTP `502/503/504` | Proxy/upstream health, timeout và routing |

## 8. Quy trình khoanh vùng theo từng lớp

Khi ứng dụng báo không kết nối hoặc không truy cập được index, đi theo trình tự sau:

1. **Xác nhận endpoint:** kiểm tra scheme, hostname, port, path prefix và môi trường thực thi client.
2. **Kiểm tra DNS:** phân giải hostname từ chính host/container của ứng dụng.
3. **Kiểm tra TCP:** xác nhận có thể mở kết nối đến HTTP port; nếu lỗi, xem route/firewall/listener.
4. **Kiểm tra TLS:** gọi HTTPS với CA bundle, kiểm tra SAN, thời hạn, SNI và client certificate nếu có.
5. **Kiểm tra HTTP:** gọi root endpoint hoặc API đơn giản; ghi lại status, headers và body.
6. **Kiểm tra authentication:** gọi `/_security/_authenticate` bằng credential thực tế của ứng dụng.
7. **Kiểm tra authorization:** gọi `/_security/user/_has_privileges` với index và privilege mà ứng dụng cần.
8. **Kiểm tra tài nguyên:** xác nhận index tồn tại, không bị đóng, alias/data stream trỏ đúng và API đang được gọi đúng endpoint.
9. **Đối chiếu logs:** nối timestamp/request ID với Elasticsearch, proxy và identity provider.
10. **Sửa một lớp mỗi lần:** thay CA, credential, role hoặc network rule đúng nguyên nhân; chạy lại cùng phép thử sau thay đổi.

Một chuỗi phép thử mẫu:

```bash
# 1. Kiểm tra DNS
nslookup es-prod.internal

# 2. Kiểm tra TCP port
nc -vz es-prod.internal 9200

# 3. Kiểm tra TLS và HTTP; response 401 vẫn cho biết server đã trả lời
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  --connect-timeout 5 --max-time 15 \
  -i https://es-prod.internal:9200/

# 4. Kiểm tra identity với credential ứng dụng
curl --cacert /etc/company-ca/elastic-http-ca.crt \
  -u "$ES_USER:$ES_PASSWORD" \
  https://es-prod.internal:9200/_security/_authenticate
```

Thực hiện từng lệnh từ môi trường chạy ứng dụng hoặc một container chẩn đoán có cùng network policy. Không copy password thật vào tài liệu, shell history hoặc đầu ra chia sẻ.

## 9. Tình huống thực tế

### Tình huống A: curl trả 401 nhưng trình duyệt truy cập được

Trình duyệt có thể đang giữ session cookie hoặc dùng SSO, trong khi curl không gửi cookie/token tương ứng. Kiểm tra `WWW-Authenticate`, gọi `/_security/_authenticate` bằng cơ chế credential mà ứng dụng dùng và xác nhận proxy có chuyển tiếp `Authorization` header. Không lấy việc trình duyệt truy cập được làm bằng chứng password/API key của service hợp lệ.

### Tình huống B: xác thực thành công nhưng search trả 403

`/_security/_authenticate` trả về username và roles đúng, nhưng search vào `orders-*` bị từ chối. Dùng `_has_privileges` với `read` và `view_index_metadata`, kiểm tra role descriptor hoặc role mapping. Cấp đúng quyền trên index pattern cần thiết thay vì cấp `superuser`.

### Tình huống C: curl báo certificate verify failed

TCP port mở nhưng HTTPS thất bại với lỗi trust chain. Dùng `openssl s_client` xem certificate chain, xác định CA cấp certificate và dùng CA bundle đúng qua `--cacert`. Nếu hostname mismatch, cấp certificate có SAN phù hợp hoặc gọi đúng DNS name; không dùng `--insecure` làm cấu hình lâu dài.

### Tình huống D: chỉ một số node/instance ứng dụng kết nối được

Có thể DNS trả nhiều địa chỉ, load balancer route đến node có certificate khác, hoặc network policy của một subnet không mở port. Kiểm tra endpoint từ từng instance, so sánh IP đích, certificate fingerprint/SAN và log proxy. Nếu một số node Elasticsearch có certificate cũ, cần hoàn tất rotation đồng bộ.

### Tình huống E: node không join cluster dù HTTP API vẫn truy cập được

HTTP listener có thể hoạt động trong khi transport connection bị lỗi. Kiểm tra transport port, certificate transport, CA, node roles, publish address và firewall giữa các node. Không dùng thành công của REST API trên port `9200` để kết luận transport layer trên port `9300` đã khỏe.

## 10. Những cách xử lý không nên dùng

| Cách xử lý | Rủi ro | Cách thay thế |
|---|---|---|
| Dùng `curl -k` lâu dài | Bỏ qua xác minh danh tính server, dễ bị MITM | Cài CA đúng và sửa SAN/hostname |
| Đặt TLS verification mode thành `none` | Mất kiểm tra certificate trên transport | Sửa CA chain, SAN và trust configuration |
| Cấp role `superuser` để hết 403 | Tạo quyền vượt nhu cầu, tăng tác động khi credential lộ | Cấp privilege tối thiểu theo API và index |
| Dùng user admin chung cho mọi ứng dụng | Khó audit, rotation và giới hạn quyền | Tạo service identity/API key riêng cho từng workload |
| Ghi password/API key vào YAML hoặc Git | Secret có thể tồn tại trong history và artifact | Dùng secret manager và keystore/runtime secret injection |
| Mở transport port ra Internet | Tăng bề mặt tấn công cluster | Chỉ cho phép node/cluster cần thiết qua private network |
| Retry vô hạn khi 401/403 | Tạo tải và log noise nhưng không sửa được quyền | Dừng retry credential lỗi; sửa identity/privilege rồi thử lại |

## 11. Checklist vận hành production

- [ ] Xác định đúng HTTP endpoint và transport endpoint; kiểm tra scheme/port.
- [ ] DNS phân giải đúng từ môi trường chạy ứng dụng.
- [ ] TCP connect thành công và firewall/security group chỉ mở nguồn cần thiết.
- [ ] HTTPS certificate còn hạn, chain được tin cậy và SAN khớp hostname.
- [ ] mTLS được cấu hình đúng nếu endpoint yêu cầu client certificate.
- [ ] Transport TLS được kiểm tra riêng với HTTP TLS.
- [ ] `/_security/_authenticate` xác nhận đúng identity và realm.
- [ ] `_has_privileges` xác nhận đủ quyền cho API/index thực tế.
- [ ] API key/token có thời hạn và quyền tối thiểu, có kế hoạch rotation.
- [ ] Proxy chuyển tiếp đúng Authorization header và trả lỗi từ upstream rõ ràng.
- [ ] Logs được đối chiếu theo timestamp/request ID và đã redact secret.
- [ ] Có runbook riêng cho DNS/TCP, TLS, authentication và authorization.

Phân biệt đúng connectivity, TLS, authentication và authorization giúp xử lý sự cố theo từng lớp. Khi DNS/TCP đã thông, certificate được xác minh, identity được nhận diện và privilege được kiểm tra bằng chính credential của ứng dụng, lỗi truy cập Elasticsearch sẽ có phạm vi rõ ràng và có thể sửa bằng thay đổi nhỏ, an toàn, dễ kiểm chứng.
