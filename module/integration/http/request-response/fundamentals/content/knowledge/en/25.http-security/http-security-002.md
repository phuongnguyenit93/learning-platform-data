# Chuỗi chứng chỉ, tên máy chủ và kiểm tra danh tính điểm kết nối

## Mục tiêu bài học

Sau khi hoàn thành, bạn có thể:

1. Giải thích vì sao **HTTPS có mã hóa nhưng thiếu xác thực đúng server** vẫn có thể bị tấn công giả mạo điểm kết nối.
2. Phân biệt **certificate**, **public/private key**, **certificate authority (CA)**, **trust anchor**, **leaf certificate**, **intermediate CA** và **certificate chain**.
3. Mô tả cách client xây đường dẫn chứng chỉ đến một **trust anchor được cho phép**, kiểm tra chữ ký, thời hạn, ràng buộc CA, mục đích sử dụng và danh tính dịch vụ.
4. Kiểm tra **hostname** theo tên trong URL và **Subject Alternative Name (SAN)**; phân biệt DNS name với IP literal, wildcard và Common Name.
5. Phân biệt các vai trò của **DNS resolution**, **TLS SNI**, **certificate hostname validation**, **HTTP Host / :authority** và **service routing**.
6. Hiểu vì sao server có chứng chỉ hợp lệ cho **một tên miền khác** không phải là server mà client đang muốn gọi.
7. Chẩn đoán các lỗi thường gặp: certificate hết hạn, thiếu intermediate, untrusted root, hostname mismatch, cấu hình proxy/CDN sai, đồng hồ lệch, key/certificate không khớp hoặc certificate policy không đạt.
8. Hiểu ranh giới xác thực peer khi có **TLS termination**, proxy inspection, private CA, service mesh và **mTLS**.
9. Dùng Java `HttpClient`, `curl` và OpenSSL để kiểm tra kết nối HTTPS **mà không vô hiệu hóa xác minh chứng chỉ**.
10. Thiết kế checklist phát hành/rotation chứng chỉ và ma trận kiểm thử cho các HTTP API có thông tin nhạy cảm.

Bài thuộc chương **Bảo mật HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module học về toàn bộ đường đi HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; đồng thời thực hành cache, redirect, content negotiation và lỗi truyền tải đúng ngữ nghĩa. Ở bài này, đối tượng nghiên cứu chính là **danh tính của TLS endpoint mà một HTTP client đang kết nối**, đặc biệt qua **chuỗi chứng chỉ và tên host**.

> **Nguyên tắc:** Mã hóa giúp ngăn người ngoài đọc/sửa payload trên chặng TLS; **xác thực danh tính** giúp client biết kênh mã hóa ấy kết thúc ở **đúng dịch vụ mong muốn**. Không kiểm tra đúng certificate chain **và** tên host thì không thể coi kết nối là xác thực server đầy đủ.

---

## 1. Tình huống mở đầu: mã hóa với nhầm người

Một ứng dụng muốn gửi token đến:

```text
https://api.learning.example.test/users/me
```

Kẻ tấn công chiếm quyền điều khiển DNS hoặc đường mạng và dẫn client tới một máy khác. Máy này cũng hỗ trợ TLS và gửi một chứng chỉ được cấp cho:

```text
malicious.example.test
```

Nếu client **chấp nhận mọi chứng chỉ** hoặc **bỏ kiểm tra tên host**, quá trình trao đổi có thể diễn ra như sau:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Máy giả mạo
    participant S as API thật
    Note over C: Muốn gọi api.learning.example.test
    C->>A: Kết nối theo địa chỉ bị chuyển hướng
    A-->>C: Certificate cho malicious.example.test
    Note over C: Nếu bỏ hostname verification...
    C->>A: Gửi Authorization qua TLS tới A
    Note over A: Kẻ giả mạo đọc được token sau giải mã
    Note over S: API thật không hề nhận request
```

**Mã hóa không cứu được tình huống này** nếu client đã chọn nhầm peer và không xác minh peer đó có quyền đại diện cho hostname đích.

### Hai phép kiểm tra khác nhau

- **Certificate path validation:** Chứng chỉ server có được cấp và ràng buộc hợp lệ theo một trust anchor được phép không?
- **Service identity / hostname validation:** Chứng chỉ ấy có xác nhận **đúng tên dịch vụ mà client muốn truy cập** không?

Một chứng chỉ CA hợp lệ cho `malicious.example.test` vẫn **không hợp lệ** làm bằng chứng danh tính của `api.learning.example.test`.

## 2. Phân biệt bốn khái niệm: địa chỉ, danh tính, kết nối và quyền

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Địa chỉ mạng** | Gửi packet tới đâu? | IP `192.0.2.10` |
| **Danh tính dịch vụ** | Tôi thật sự muốn nói chuyện với ai? | `api.learning.example.test` |
| **TLS peer authentication** | Peer có chứng minh được quyền dùng danh tính kỳ vọng không? | Certificate chain + SAN + handshake |
| **HTTP/application authorization** | Caller được phép làm gì sau khi kết nối? | GET bài học, cập nhật tài khoản |

### Không dùng một lớp để thay thế lớp khác

- DNS trả một IP **không chứng minh** máy tại IP đó là API mong muốn.
- Server trả TLS certificate hợp lệ cho **tên khác** không chứng minh danh tính đúng.
- Certificate đúng **không chứng minh** người dùng được phép đọc mọi tài nguyên.
- HTTP status `200` **không chứng minh** ứng dụng an toàn nếu client đã kết nối với peer giả.
- TLS bảo vệ body **không làm `POST` trở nên lũy đẳng** nếu retry sau timeout.

Đây là những ranh giới độc lập cần được hiểu đúng trong giao tiếp HTTP.

## 3. Từ URL đến TLS endpoint: từng tên xuất hiện ở đâu?

Với URI:

```text
https://api.learning.example.test:8443/lessons/42?lang=vi
```

client xử lý nhiều thông tin khác nhau:

```text
Scheme:          https
URL host:        api.learning.example.test
Port:            8443
Path:            /lessons/42
Query:           lang=vi

DNS resolution:  api.learning.example.test -> IP đích
TLS SNI:         thường nêu api.learning.example.test
Cert SAN:        phải phù hợp danh tính mong đợi
HTTP authority:  api.learning.example.test:8443
```

### Một sơ đồ về ranh giới

```mermaid
flowchart TD
    A[URI người dùng/ứng dụng định gọi] --> B[Tách scheme host port]
    B --> C[DNS hoặc cơ chế phân giải địa chỉ]
    C --> D[Thiết lập TCP/TLS hoặc QUIC/TLS]
    B --> E[Tên dịch vụ kỳ vọng]
    D --> F[Nhận certificate và handshake]
    F --> G[Kiểm tra chain/chính sách]
    E --> H[Kiểm tra SAN/hostname]
    G --> I{Cả hai đạt?}
    H --> I
    I -- Không --> J[FAIL CLOSED, không gửi secret]
    I -- Có --> K[Gửi HTTP request qua kênh TLS đã xác thực]
```

**Nguồn chân lý cho tên host cần xác minh thường là tên đích trong URI được ứng dụng lựa chọn**, không phải một tên do server/proxy tự trả về sau khi bị chuyển hướng ở tầng mạng.

## 4. Chứng chỉ X.509 chứa những gì?

Một certificate X.509 dùng cho TLS server chứa dữ liệu được CA ký, gồm các thông tin quan trọng:

| Trường/extension | Ý nghĩa |
| --- | --- |
| **Subject** | Thông tin chủ thể theo cấu trúc certificate |
| **Issuer** | Tên thực thể phát hành chứng chỉ |
| **Serial number** | Số sê-ri trong phạm vi issuer |
| **Validity** | `notBefore` / `notAfter` |
| **Subject Public Key Info** | Public key của chủ thể và thuật toán |
| **Signature Algorithm/Value** | Chữ ký chứng chỉ của issuer |
| **Subject Alternative Name (SAN)** | Các danh tính như DNS name hoặc IP address |
| **Basic Constraints** | Certificate có phải CA không, ràng buộc độ sâu |
| **Key Usage** | Các thao tác mật mã phù hợp với key |
| **Extended Key Usage (EKU)** | Mục đích mở rộng, ví dụ `serverAuth` |
| **Name Constraints** | Ràng buộc không gian tên có thể áp trên CA |
| **Authority/Subject Key Identifier** | Hỗ trợ nhận diện khóa và xây chain |
| **AIA / CRL Distribution Points** | Metadata có thể dùng cho tìm intermediate/trạng thái thu hồi |

Không phải mọi trường/extension đều có mặt trong mọi certificate, và cách client áp chính sách phụ thuộc TLS stack/trust policy.

### Chứng chỉ là bằng chứng có chữ ký, không phải secret

**Public certificate** thường có thể được gửi công khai cho client. **Private key tương ứng phải được giữ bí mật** tại endpoint được ủy quyền.

Nếu bạn tải một file `.crt` hoặc `.pem` chứa public certificate, việc đó không đồng nghĩa bạn có private key.

## 5. Private key, public key và chứng minh sở hữu

Chứng chỉ server chứa **public key**. TLS endpoint phải chứng minh có quyền sử dụng **private key tương ứng** trong quá trình xác thực handshake.

Trong TLS 1.3, bản tin `CertificateVerify` là một phần của việc server ký transcript handshake bằng key phù hợp; các phiên bản/cơ chế TLS khác có quy trình khác nhau.

### Vì sao cần cả certificate và proof of possession?

Một attacker có thể tải certificate công khai của `api.learning.example.test` từ Internet. Nếu chỉ cần gửi lại certificate ấy để được tin, attacker đã dễ dàng giả mạo server.

TLS không dừng ở việc xem file chứng chỉ; handshake còn phải xác lập khóa và xác thực theo các thuật toán của giao thức. Attacker chỉ có certificate công khai **không tự có private key hợp lệ** để hoàn thành xác thực.

### Private key bị lộ thì sao?

Khi một private key server thực sự bị lộ, mức độ rủi ro phụ thuộc khóa, giao thức và khả năng attacker, nhưng cần quy trình sự cố:

1. Ngừng sử dụng/rotate key bị lộ.
2. Cấp chứng chỉ và key mới.
3. Triển khai an toàn tới các TLS endpoints.
4. Thực hiện thu hồi/chính sách thông báo theo hệ sinh thái áp dụng.
5. Kiểm tra logs và phạm vi compromise.
6. Xem lại cách lưu trữ/secrets và quyền truy cập key.

**Chỉ gia hạn ngày hết hạn nhưng giữ nguyên private key bị lộ không giải quyết được vấn đề chính.**

## 6. Leaf, intermediate và root: các vai trò khác nhau

Một chain thường được hình dung như sau:

```text
Root CA — trust anchor đã có trong client
      |
      | cấp / ký chứng chỉ CA con
      v
Intermediate CA
      |
      | ký certificate của server
      v
Leaf certificate
      |
      v
api.learning.example.test
```

### Leaf certificate

- Đại diện cho server/TLS endpoint.
- Chứa public key của server.
- Chứa tên host/IP được phép theo SAN.
- Có validity và constraints phù hợp.
- Thông thường **không có quyền cấp chứng chỉ CA**.

### Intermediate CA

- Là CA cấp dưới root hoặc CA khác.
- Được một CA có thẩm quyền ký.
- Có `BasicConstraints: CA:TRUE` và các ràng buộc thích hợp.
- Có thể cấp certificate cho server trong phạm vi policy cho phép.

### Root CA / trust anchor

- Là mốc tin cậy đã được client cho phép trong trust store.
- Có thể là root self-signed được cài đặt trước.
- Root **không nhất thiết phải được server gửi** trong TLS handshake.
- Trust anchor là quyết định của client/tổ chức, không phải “bất kỳ root nào trên Internet”.

**Trust không bắt đầu từ certificate leaf gửi qua mạng.** Nó bắt đầu từ tập trust anchors client chủ động chấp nhận.

## 7. Cách kiểm tra chuỗi chữ ký

Ví dụ:

```text
Leaf L được Intermediate I ký.
Intermediate I được Root R ký.
Client đã tin Root R.
```

Một quá trình validation khái niệm:

1. Đọc leaf do TLS server gửi.
2. Xây đường dẫn từ leaf qua một hoặc nhiều CA certificates.
3. Xác minh các chữ ký và thuật toán trên đường dẫn.
4. Xác minh CA certificates có quyền ký CA/leaf theo policy.
5. Kiểm tra validity và các ràng buộc có liên quan.
6. Đưa đường dẫn đến trust anchor được phép.
7. Kiểm tra leaf phù hợp mục đích **TLS server authentication**.
8. **Riêng biệt:** kiểm tra danh tính host mà application yêu cầu.

```mermaid
flowchart TD
    L[Leaf certificate] --> I{Chữ ký và issuer hợp lệ?}
    I -- Không --> F[FAIL]
    I -- Có --> C[Intermediate CA]
    C --> B{BasicConstraints KeyUsage và policy đạt?}
    B -- Không --> F
    B -- Có --> R{Xây tới trust anchor được cho phép?}
    R -- Không --> F
    R -- Có --> V{Validity/chính sách đạt?}
    V -- Không --> F
    V -- Có --> H{Tên host khớp SAN?}
    H -- Không --> F
    H -- Có --> OK[Peer identity validated]
```

Sơ đồ là **mô hình khái niệm**, không phải định nghĩa đầy đủ tất cả bước thuật toán PKIX của RFC 5280.

## 8. Không phải cứ Issuer và Subject giống nhau là đủ

Một kiểm tra đơn giản hóa sai:

```text
if leaf.issuer == intermediate.subject:
    trust leaf
```

Tên issuer/subject chỉ là dữ liệu định danh trong chứng chỉ. Client còn phải xác minh **chữ ký bằng public key đúng** và toàn bộ constraints.

Tương tự:

```text
if root.subject == "Trusted Root":
    trust it
```

là sai. Attacker có thể tạo một certificate tự ký và đặt Subject giống tên root nổi tiếng. Trust anchor phải được xác định bằng **khóa/chứng chỉ thực sự được client quản trị**, không chỉ chuỗi tên.

### Một ví dụ dễ nhớ

**Tên CA không phải mật khẩu**, và **tên host trong Subject không phải bằng chứng tự thân**. Giá trị bảo mật đến từ **chữ ký và chuỗi trust** cộng với **kiểm tra đúng danh tính đích**.

## 9. Vì sao server thường gửi intermediate nhưng không cần gửi root?

Một TLS server thường gửi:

```text
Leaf certificate
Intermediate certificate(s)
```

Client đã có **root trust anchor** trong trust store. Gửi root tự ký không làm nó đáng tin hơn; client vẫn phải dựa vào trust store của chính mình.

### Khi thiếu intermediate

Client có thể báo lỗi:

```text
unable to get local issuer certificate
certificate path building failed
unknown_ca
```

Một số client có thể tìm intermediate theo cơ chế bổ sung như AIA fetching; client khác không thực hiện hoặc bị chính sách mạng cấm.

**Đừng dựa vào việc browser tự tìm intermediate để kết luận server cấu hình chain đúng cho tất cả clients.** Nên cấu hình server trình bày chain phù hợp.

### Khi server gửi root

Không nhất thiết là lỗi bảo mật nghiêm trọng trong mọi ngữ cảnh, nhưng thường **không cần thiết**. Quan trọng là server gửi đúng leaf/intermediate, còn client xây được path hợp lệ tới trust anchor.

## 10. Certificate path có thể không duy nhất

Một CA có thể có intermediate được **cross-sign**, tạo nhiều đường dẫn hợp lệ hoặc gần hợp lệ. Client có thể chọn đường dẫn phù hợp với trust anchors và policy của nó.

```text
             Root A
                |
              Inter X
                |
               Leaf

             Root B
                |
          Inter X (cross-signed)
                |
               Leaf
```

Một client cũ tin Root A nhưng không tin Root B có thể có kết quả khác client mới, ngay cả khi kết nối tới cùng một hostname.

### Điều cần hiểu khi chẩn đoán

- Không nhất thiết phải dùng đúng chuỗi mà browser khác đã chọn.
- Root store của JVM/container và OS có thể khác.
- Chính sách SHA/signature algorithm có thể khác theo phiên bản.
- Intermediate được trình bày không đúng có thể tạo đường dẫn khó xây.
- Path building có thể chịu ảnh hưởng của available intermediates hoặc constraints.

**Không giải quyết bằng cách chấp nhận mọi certificate.** Phải xem trust anchors, chain và policy của client thật.

## 11. Basic Constraints và Key Usage ngăn certificate “leo quyền”

Một leaf certificate được cấp để làm TLS server không được mặc định có quyền phát hành chứng chỉ cho hostname khác.

Các extension giúp ràng buộc:

| Extension | Ví dụ ý nghĩa |
| --- | --- |
| `BasicConstraints CA:TRUE` | Certificate có thể hoạt động như CA, khi các điều kiện khác đạt |
| `BasicConstraints CA:FALSE` | Leaf không được dùng như CA |
| `pathLenConstraint` | Giới hạn số cấp CA trung gian theo quy tắc PKIX |
| `KeyUsage keyCertSign` | Khóa được phép ký certificates khi certificate là CA |
| `KeyUsage digitalSignature` | Hỗ trợ mục đích chữ ký trong các trường hợp TLS phù hợp |
| `ExtendedKeyUsage serverAuth` | Certificate phù hợp cho xác thực server theo policy |
| `NameConstraints` | Giới hạn không gian tên CA có thể cấp |

### Sai lầm

```text
Intermediate certificate có chữ ký hợp lệ
=> chắc chắn được phép ký mọi DNS hostname.
```

Chưa đủ. Nó có thể bị ràng buộc bởi name constraints, policy và quyền sử dụng key.

### Lưu ý về EKU

Không phải mọi certificate đều có cách trình bày EKU giống nhau; TLS stack áp các quy tắc phù hợp với profile và policy của nó. Không chỉ grep chữ `serverAuth` rồi bỏ qua các bước PKIX khác.

## 12. SAN là nơi client kiểm tra tên server

**Subject Alternative Name (SAN)** là extension chứa các danh tính được certificate xác nhận.

Một certificate có thể có:

```text
X509v3 Subject Alternative Name:
    DNS:api.learning.example.test
    DNS:api-backup.learning.example.test
```

Khi client muốn gọi:

```text
https://api.learning.example.test
```

nó kiểm tra hostname đích so với các tên được certificate cho phép theo profile HTTPS/thuật toán đối sánh thích hợp.

### SAN hỗ trợ nhiều loại tên

| SAN name type | Ví dụ | Mục đích |
| --- | --- | --- |
| `dNSName` | `api.learning.example.test` | Tên DNS |
| `iPAddress` | `192.0.2.10` | Địa chỉ IP |
| `uniformResourceIdentifier` | Một URI phù hợp profile | Dùng trong những ứng dụng/profile cụ thể |
| `rfc822Name` | Email address | Không tự là hostname HTTPS |

**Với HTTPS tới một DNS hostname, trọng tâm là tên DNS được chứng nhận.** Không dùng email/URI tùy ý làm thay thế cho SAN DNS-ID khi client cần xác thực DNS hostname.

## 13. Common Name (CN) không còn là cách đặt tên HTTPS đáng tin cậy

Chứng chỉ cũ có thể có:

```text
Subject: CN=api.learning.example.test
```

Trong các triển khai hiện đại, **không nên trông chờ CN fallback** khi certificate thiếu SAN. Các đặc tả xác minh danh tính dịch vụ hiện đại nhấn mạnh danh tính được khai báo qua **SAN** phù hợp.

### Một tình huống

```text
URL host:
  api.learning.example.test

Certificate:
  Subject CN = api.learning.example.test
  SAN: không có
```

Một số client/phiên bản cũ có thể từng chấp nhận cách này; client hiện đại hoặc policy nghiêm ngặt có thể từ chối.

**Giải pháp đúng:** cấp một certificate có `subjectAltName = DNS:api.learning.example.test`. Không tắt hostname verification hoặc ép client dùng CN fallback để né cấu hình sai.

## 14. DNS hostname khác IP literal

Hai URI này không có cùng danh tính đích:

```text
https://api.learning.example.test/status
https://192.0.2.10/status
```

URI thứ nhất có **DNS hostname**; URI thứ hai có **IP literal**.

### Khi gọi bằng DNS hostname

Client cần certificate có SAN DNS name phù hợp:

```text
DNS:api.learning.example.test
```

### Khi gọi bằng IP literal

Client cần certificate chứa IP address SAN phù hợp:

```text
IP Address:192.0.2.10
```

Một SAN:

```text
DNS:192.0.2.10
```

không phải cách tương đương bảo đảm xác thực IP literal theo profile hiện đại.

### Địa chỉ IP ở ví dụ

`192.0.2.10` thuộc dải dành cho tài liệu minh họa. Không suy endpoint này có server HTTPS thật.

### Nếu service chỉ có chứng chỉ DNS nhưng bạn cần kết nối một IP test?

Một cách kiểm thử là **giữ tên DNS trong URL** và override địa chỉ kết nối bằng công cụ như `curl --resolve`. Khi đó TLS SNI và hostname verification tiếp tục dùng tên DNS có ý nghĩa của URL.

## 15. Bảng đối chiếu hostname và certificate

| URL client muốn truy cập | SAN trên leaf | Đánh giá hostname |
| --- | --- | --- |
| `https://api.learning.example.test` | `DNS:api.learning.example.test` | Khớp |
| `https://api.learning.example.test` | `DNS:other.example.test` | Không khớp |
| `https://api.learning.example.test` | `DNS:learning.example.test` | Không khớp |
| `https://learning.example.test` | `DNS:*.learning.example.test` | Wildcard không khớp apex |
| `https://api.learning.example.test` | `DNS:*.learning.example.test` | Có thể khớp theo quy tắc wildcard áp dụng |
| `https://a.b.learning.example.test` | `DNS:*.learning.example.test` | Không khớp hai cấp label |
| `https://192.0.2.10` | `IP:192.0.2.10` | Khớp IP SAN |
| `https://192.0.2.10` | `DNS:api.learning.example.test` | Không khớp IP literal |
| `https://api.learning.example.test` | CN đúng, SAN DNS khác | Không lấy CN để ghi đè SAN |
| `https://api.learning.example.test:8443` | `DNS:api.learning.example.test` | Tên có thể khớp; port kiểm tra riêng |

Các ví dụ giả định chain và các kiểm tra certificate khác đều đạt. **Hostname match chỉ là một điều kiện**, không phải kết luận trust hoàn chỉnh.

## 16. Wildcard certificate: khớp đúng phạm vi, không khớp vô hạn

Certificate có SAN:

```text
DNS:*.learning.example.test
```

thường dùng để phục vụ một cấp subdomain như:

```text
api.learning.example.test
media.learning.example.test
```

Nhưng không mặc định khớp:

```text
learning.example.test
v2.api.learning.example.test
```

### Những lưu ý

- Wildcard không phải quyền đại diện cho mọi tên trong cả cây DNS.
- Cách đối sánh chính xác phụ thuộc profile, TLS client và các quy tắc hiện đại.
- Không dựa vào wildcard nhúng nhiều vị trí như `a*.example.test` hoặc `*.*.example.test` như thể được mọi client hỗ trợ.
- Wildcard certificate có thể được nhiều service sử dụng, làm tăng rủi ro nếu **private key chung** bị lộ.
- Phân phối private key wildcard tới nhiều máy/dịch vụ cần quản lý key nghiêm ngặt.

### Thiết kế thực tế

Nếu các service có trust boundary khác nhau, nên cân nhắc **certificate/key riêng cho từng service** thay vì chia sẻ một wildcard key qua toàn bộ môi trường.

## 17. Chữ hoa/thường, IDNA và tên Unicode

Tên DNS có những quy tắc chuẩn hóa trước khi so certificate.

### Không phân biệt chữ hoa trong DNS thông thường

`API.LEARNING.EXAMPLE.TEST` và `api.learning.example.test` biểu diễn tên DNS tương đương theo quy tắc DNS. Client HTTPS phải dùng thuật toán đối sánh được định nghĩa cho tên DNS, không so byte thô của chuỗi do người dùng nhập.

### Tên miền quốc tế hóa

Một tên miền có ký tự Unicode có thể được biểu diễn dưới dạng **A-label (Punycode)** như `xn--...` sau xử lý IDNA phù hợp.

Không tự viết:

```text
urlHost.toLowerCase() == certificateSan.toLowerCase()
```

rồi kết luận đã xác thực host đầy đủ, vì còn IDNA, wildcard và các quy tắc canonicalization.

### Unicode confusables và phishing

Hai tên miền nhìn gần giống nhau có thể là hai DNS identities khác nhau. Một attacker có thể đăng ký tên miền trông giống tên thương hiệu, được CA cấp certificate hợp lệ cho **tên miền giả**.

TLS xác thực **tên được truy cập**, không đánh giá tên ấy có đánh lừa người dùng bằng chữ giống nhau không. Cần thêm bảo vệ ở UX và kiểm soát domain.

## 18. Trailing dot, CNAME và cách tên được phân giải

### Trailing dot

Tên DNS đầy đủ có thể được viết với dấu chấm cuối:

```text
api.learning.example.test.
```

Các client có thể chuẩn hóa/đối chiếu theo các quy tắc áp dụng; không tự giả định mọi thư viện xử lý trailing dot giống nhau. Khi vận hành nên dùng hostname thống nhất và kiểm thử các client cần hỗ trợ.

### CNAME

DNS có thể trả:

```text
api.learning.example.test
    CNAME edge.vendor-cdn.example.test
    A     192.0.2.10
```

Điều đó **không tự thay đổi** tên mà client muốn xác thực.

Nếu người dùng gọi `https://api.learning.example.test`, certificate được trình bày ở TLS endpoint phải hợp lệ cho **api.learning.example.test** theo policy. Chỉ có SAN cho `edge.vendor-cdn.example.test` thường **không đủ**.

### Lý do

DNS routing và TLS service identity giải quyết hai câu hỏi khác nhau:

- CNAME/địa chỉ: tìm đường tới endpoint.
- SAN và trust: endpoint có quyền đại diện cho tên service mong muốn không?

Đừng coi kết quả DNS đã được phân giải là một “quyền đổi tên” certificate không cần kiểm tra.

## 19. SNI giúp server chọn certificate, nhưng không phải bằng chứng danh tính

**Server Name Indication (SNI)** là phần mở rộng TLS thường giúp client báo tên DNS mong muốn để server/CDN chọn đúng certificate khi một IP phục vụ nhiều host.

```text
Client connects to 192.0.2.10:443
  TLS ClientHello SNI = api.learning.example.test
  Server chooses certificate for api.learning.example.test
```

### Hai bước không được nhầm

1. **SNI:** client cho server biết tên nó muốn phục vụ.
2. **Certificate/hostname validation:** client kiểm tra server **thực sự** chứng minh được danh tính đó.

Nếu client gửi SNI đúng nhưng server trả certificate sai, **phải từ chối**.

### SNI có thể không được mã hóa hoàn toàn

Trong nhiều triển khai TLS không có ECH, thông tin SNI có thể quan sát được trên mạng. ECH được thiết kế để bảo vệ một phần ClientHello khi được hỗ trợ, nhưng **không thay đổi yêu cầu xác minh certificate đúng service identity**.

### Khi không có SNI

Server có thể chọn default certificate, dẫn đến hostname mismatch. Nguyên nhân có thể là client quá cũ, kết nối IP literal, cấu hình TLS hoặc proxy. Không sửa bằng cách tắt hostname verification.

## 20. `Host`, `:authority` và SNI: ba chỗ ghi tên, ba vai trò

Với HTTP/1.1, request có thể chứa:

```http
GET /lessons/42 HTTP/1.1
Host: api.learning.example.test
Accept: application/json
```

Với HTTP/2 hoặc HTTP/3, authority thường được biểu diễn qua pseudo-header `:authority` theo quy tắc protocol.

TLS SNI lại thuộc **handshake**, trước khi HTTP payload được gửi.

| Tên | Tầng giao thức | Vai trò |
| --- | --- | --- |
| URL host | URI do client gọi | Danh tính đích/authority kỳ vọng |
| SNI | TLS ClientHello | Hỗ trợ server chọn certificate/virtual host |
| Cert SAN | X.509 | Những danh tính certificate xác nhận |
| `Host` / `:authority` | HTTP | Định danh authority/routing của request |
| DNS IP | Networking | Địa chỉ để gửi packet |
| Proxy upstream target | Hạ tầng | Backend tiếp theo được proxy chọn |

### Nguy cơ khi chúng không nhất quán

- Server chọn certificate của host A nhưng HTTP router xử lý host B.
- Gateway route sang tenant khác.
- Host-header injection tạo absolute URL giả.
- Redirect hoặc password reset link chỉ tới domain không mong muốn.
- Cache key phân vùng không đúng theo authority.
- Client gửi credential tới endpoint ngoài trust boundary.

### Quy tắc thực hành

Không coi một header `Host` tùy ý do client đặt là **bằng chứng** certificate đó đúng tên trong URL. Dịch vụ và reverse proxy cần validate authority/routing theo chính sách của chính mình.

## 21. DNS bị can thiệp nhưng hostname verification vẫn hoạt động thế nào?

Giả sử:

```text
Client muốn:
  https://api.learning.example.test

DNS độc hại trả:
  203.0.113.20 (server của attacker)
```

Nếu attacker chỉ có certificate cho `attacker.example.test`, TLS client đúng sẽ phát hiện mismatch và từ chối.

### Nhưng đây không phải miễn nhiễm tuyệt đối với mọi tấn công

Một hệ thống vẫn gặp rủi ro nếu:

- Một CA/trust anchor bị lạm dụng để cấp certificate cho tên thật.
- Private key của certificate thật bị lộ.
- Client đã bị cài một root CA không được mong muốn.
- Người dùng bị dẫn sang **tên miền khác** có certificate hợp lệ của attacker.
- Client bỏ qua lỗi certificate vì muốn request “chạy được”.
- DNS/IP đổi tới TLS proxy được tổ chức tin cậy và có quyền terminate.

**Hostname validation là rào cản quan trọng**, nhưng cần kết hợp quản trị CA, khóa, DNS, endpoint và anti-phishing theo threat model.

## 22. Validity: `notBefore` và `notAfter`

Mỗi certificate thường có khoảng thời gian hiệu lực:

```text
Not Before: một thời điểm bắt đầu
Not After:  một thời điểm kết thúc
```

Client kiểm tra theo clock và policy.

### Các lỗi thường gặp

- Certificate đã hết hạn.
- Certificate chưa đến `notBefore` (triển khai sớm hoặc đồng hồ sai).
- Container/VM bị lệch thời gian.
- Certificate mới được cấp nhưng edge vẫn dùng certificate cũ.
- Intermediate certificate trong chain hết hạn dù leaf còn hạn.

### Vì sao không dùng retry ngắn hạn để “chữa” certificate expired?

Nếu certificate thực sự hết hạn, thử lại sau 200ms, 400ms, 800ms có thể tiếp tục thất bại và làm tăng lưu lượng lỗi. Đó là **lỗi cấu hình/tin cậy**, không phải loại lỗi transient nên retry mặc định.

### Khi rotation đang diễn ra

Một số backend có certificate mới, một số vẫn dùng certificate cũ. Retry tới một node khác có thể tình cờ thành công, nhưng điều đó **không biện minh cho việc giữ node sai cấu hình** hoặc bỏ xác minh chứng chỉ. Cần sửa deployment và health checks.

## 23. Clock skew: thời gian ở đâu được dùng?

Trong HTTP security, có ít nhất ba loại thời gian:

| Thời gian | Mục đích | Ví dụ |
| --- | --- | --- |
| Certificate validity | Xác nhận certificate đang trong thời gian được cấp | `notBefore`/`notAfter` |
| Token/session validity | Xác định credential còn hiệu lực | JWT `exp` hoặc session TTL |
| HTTP retry timing | Xác định deadline/`Retry-After` | Monotonic elapsed, wall-clock HTTP-date |

### Không trộn clock

Trong Java:

- `Instant.now()` là wall clock hữu ích cho ngày giờ thực.
- `System.nanoTime()` là monotonic-style elapsed clock cho deadline trong cùng process.

Không dùng `System.nanoTime()` so trực tiếp với `notAfter` vì đó không phải timestamp lịch.

### Đừng “sửa” bằng việc bỏ kiểm tra ngày

Nếu certificate validation thất bại do đồng hồ máy sai, xử lý **đồng hồ hệ thống**. Không tắt validity checks hoặc đẩy certificate giả vào trust store.

## 24. Revocation: chứng chỉ chưa hết hạn vẫn có thể bị thu hồi

Một CA có thể thu hồi certificate trước `notAfter`, ví dụ vì private key lộ hoặc cấp nhầm.

Các cơ chế liên quan có thể gồm:

- **CRL — Certificate Revocation List**.
- **OCSP — Online Certificate Status Protocol**.
- **OCSP stapling** khi server cung cấp trạng thái phù hợp.
- Các cơ chế/chính sách revocation riêng của browser/nền tảng.

### Những giới hạn thực tế

- Không phải mọi client hoặc mọi trust profile đều bắt buộc kiểm tra trạng thái thu hồi online cho mọi certificate.
- Trạng thái có thể bị cache, thiếu hoặc không truy cập được endpoint OCSP/CRL.
- Chính sách **soft fail** hay **hard fail** ảnh hưởng tới kết quả khi kiểm tra không sẵn sàng.
- CA revocation và browser CT/infrastructure policy không phải cùng một cơ chế.

**Một certificate chưa hết hạn không tự bảo đảm chưa bị thu hồi.** Đồng thời cũng **không nên hứa mọi TLS client đều chặn lập tức certificate bị thu hồi**, vì behavior phụ thuộc chính sách/triển khai.

## 25. Certificate Transparency (CT) giúp gì?

Trong hệ sinh thái chứng chỉ công khai cho web, **Certificate Transparency** hỗ trợ cơ chế ghi nhận/giám sát certificate được phát hành.

Các mục đích:

- Giúp phát hiện certificate được cấp ngoài dự kiến cho một domain.
- Hỗ trợ giám sát hoạt động CA.
- Tăng tính minh bạch của việc cấp phát.

### CT không tự thay thế

- Chữ ký/chains của certificate.
- Hostname validation.
- Private-key security.
- Revocation policy.
- Authorization của ứng dụng.

Một certificate được log vào CT **không có nghĩa** application được phép truy cập tài nguyên riêng tư hay server không bị xâm nhập.

### Gợi ý vận hành

Với tên miền quan trọng, tổ chức có thể thiết lập cảnh báo certificate issuance bất thường. Nhưng việc có CT monitoring **không cho phép** tin mọi certificate mà server gửi.

## 26. Trust store: ai quyết định root nào được tin?

Một client cần một tập trust anchors. Tập đó có thể đến từ:

- Kho chứng chỉ hệ điều hành.
- Kho chứng chỉ của browser.
- Java Runtime `cacerts` hoặc trust store do JVM cấu hình.
- Trust store riêng của ứng dụng.
- Private CA được tổ chức phân phối có kiểm soát.

### Vì sao browser thành công nhưng Java báo lỗi?

Một số khả năng:

1. Browser và JVM dùng trust store khác nhau.
2. Java runtime quá cũ hoặc policy không chấp nhận thuật toán/CA.
3. Server không gửi intermediate và browser có cơ chế bổ sung đường dẫn.
4. Java bị định tuyến qua một proxy khác.
5. Client Java dùng URL hostname khác browser.
6. Container không có cấu hình CA cần thiết.
7. DNS/network policy dẫn các client tới TLS endpoints khác nhau.

**Đừng kết luận “Java bị bug SSL” chỉ từ sự khác biệt.** Phải so tên URL, certificate chain được nhìn thấy, proxy path và trust config.

## 27. Thêm private CA đúng cách

Một service nội bộ có thể có certificate do **CA riêng** phát hành.

Ví dụ:

```text
Internal Root CA (được quản trị)
      |
      v
Internal Intermediate CA
      |
      v
service-a.internal.example.test
```

Client cần tin đúng CA theo chính sách và vẫn kiểm tra SAN của leaf.

### Quy trình

1. Xác nhận identity/fingerprint của root hoặc intermediate đáng tin từ nguồn quản trị chính thức.
2. Chọn trust store đúng phạm vi ứng dụng.
3. Thêm certificate CA với quyền hạn tối thiểu cần thiết.
4. Không chấp nhận CA nhận từ URL/email lạ mà chưa xác minh.
5. Kiểm tra hostname và EKU của leaf sau khi import.
6. Định nghĩa lifecycle rotation/revocation.
7. Ghi lại ownership và môi trường test/production.

### Không thêm leaf tùy tiện thay cho CA nếu không hiểu trust semantics

Việc pin/đưa leaf vào trust store có thể khiến kết nối hoạt động trong một số cấu hình, nhưng có những tác dụng khác đối với rotation và policy; phải thiết kế có chủ ý, không dùng như “chữa cháy” thiếu intermediate.

### Không bật trust-all

Một trust manager chấp nhận mọi chain có thể che hoàn toàn lỗi CA, expired certificate và giả mạo peer. Đó không phải cách sửa hợp lệ cho môi trường production.

## 28. TLS termination: khi client xác thực đúng gateway nhưng không phải origin

Kiến trúc phổ biến:

```mermaid
flowchart LR
    C[Browser/Mobile] -- "TLS 1: xác thực edge.example.test" --> E[Edge/CDN]
    E -- "TLS 2: xác thực origin service" --> G[Gateway]
    G -- "TLS 3 / mTLS" --> S[Ứng dụng]
```

Client bên ngoài có thể xác thực **certificate của edge/CDN** đang phục vụ domain công khai. Điều đó không đồng nghĩa client tự xác thực certificate của origin backend.

### Các câu hỏi cần trả lời

- **TLS 1** kết thúc tại đâu?
- Edge có được phép giải mã request body/token không?
- **TLS 2** có thật sự kiểm tra SAN/chain của origin, hay chỉ “bật HTTPS” mà bỏ verify?
- Gateway gọi service nội bộ bằng tên DNS/IP nào?
- Có dùng mTLS cho workload identity không?
- Secret và access log tại mỗi endpoint được bảo vệ ra sao?

### Một kết nối upstream dùng HTTPS nhưng không verify

```text
Edge -- HTTPS với verify disabled --> Origin
```

có thể mã hóa nhưng **không xác thực đúng origin**, dễ bị MITM trong ranh giới đó. TLS tới origin cần cả **encryption** và **peer identity validation** theo chính sách.

## 29. Proxy CONNECT và TLS inspection

Hai chế độ proxy khác biệt:

### Proxy tunnel

```text
Client -- CONNECT tunnel --> Proxy --> TLS handshake tới Origin
```

Proxy chủ yếu chuyển byte TLS, không mặc định có thể đọc HTTP body bên trong nếu không terminate TLS.

### Proxy kiểm tra TLS

```text
Client -- TLS A --> Inspection Proxy -- TLS B --> Origin
```

Proxy có thể trình bày một certificate được ký bởi CA của tổ chức mà client được cấu hình tin cậy. Nó có thể đọc và kiểm tra HTTP payload.

### Tác động tới chẩn đoán hostname

- Một client có thể nhìn thấy issuer của enterprise CA thay vì public CA.
- Người khác ngoài mạng công ty có thể thấy chain khác.
- App dùng certificate pinning có thể thất bại trước TLS inspection.
- Một trust store không có corporate CA có thể từ chối kết nối theo policy.
- Việc có certificate đúng tên host không chứng minh **không có trung gian** khi trung gian được client tin CA và có quyền terminate.

### Bảo vệ

Hiểu và quản trị **rõ ràng** TLS interception nếu có; không tự cài root CA không rõ nguồn để một ứng dụng kết nối được.

## 30. mTLS: cả hai đầu đều phải xác thực certificate

HTTPS client → server thông thường:

```text
Client xác thực certificate của server.
Server xác thực người dùng qua token/cookie hoặc cách khác.
```

**Mutual TLS (mTLS)**:

```text
Client xác thực server certificate.
Server yêu cầu và xác thực client certificate.
```

### Cả hai phía có trust anchors riêng

- Client cần trust chain và hostname của server.
- Server cần trust chain và **client identity** theo policy.
- Client certificate cần EKU/constraints phù hợp với `clientAuth` nếu policy yêu cầu.
- Server cần map certificate identity sang một workload/device được phép.
- Chỉ sở hữu client certificate hợp lệ không có nghĩa được phép mọi API endpoint.

### Phân biệt mTLS service identity và user authorization

Một service `orders-service` có certificate hợp lệ để kết nối `payments-service` nhưng vẫn có thể **không được phép** sửa khoản thanh toán của tenant khác.

**mTLS bảo vệ và xác thực kết nối**, còn authorization kiểm tra **hành động/tài nguyên/tenant**.

## 31. Redirect có thể đổi danh tính đích

Một API trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-alt.learning.example.test/lessons/42
```

Nếu client theo redirect, nó đang kết nối một **hostname mới**. Nó cần:

1. Xác thực certificate/hostname của target mới.
2. Kiểm tra target có nằm trong danh sách được phép không.
3. Kiểm tra method/body có thể được gửi lại theo quy tắc status.
4. Không forward `Authorization`, cookie hoặc secret sang một host không được tin cậy.
5. Không cho HTTPS → HTTP downgrade với dữ liệu nhạy cảm.
6. Áp deadline và redirect limit để tránh vòng lặp.

### Sai lầm

```text
Certificate ban đầu hợp lệ
=> mọi Location mà server trả đều là đích an toàn.
```

Chứng chỉ ban đầu xác thực **server ban đầu**, không cấp quyền tùy ý cho mọi hostname trong `Location`.

### `307`/`308` đặc biệt quan trọng

Chúng giữ method và body khi client follow. Với `POST` ghi dữ liệu hoặc body stream chỉ đọc một lần, cần kiểm tra replayability và an toàn nghiệp vụ; certificate đúng ở target **không giải quyết idempotency**.

## 32. Kết nối TLS được tái sử dụng và HTTP/2 connection coalescing

Một HTTP client có thể tái sử dụng kết nối TCP/TLS cho nhiều HTTP requests đến cùng origin khi policy cho phép.

Với HTTP/2, một số client có thể áp dụng **connection coalescing** để dùng một kết nối cho nhiều origin trong các điều kiện bảo mật/routing thích hợp.

### Điểm không được suy đơn giản

```text
Certificate có SAN cho host A và host B
=> một kết nối tới A luôn có thể gửi request B.
```

Điều đó **chưa đủ**. Client còn phải áp dụng quy tắc origin authority, kết nối, IP/routing, server support và chính sách bảo mật của protocol/implementation.

### Vì sao quan trọng?

- Một certificate wildcard/multi-SAN có thể bao phủ nhiều host.
- Một kết nối HTTP/2 có thể có nhiều streams cùng lúc.
- HTTP `:authority` vẫn định danh target của từng request.
- Proxy/server phải tránh route nhầm tenant/origin.
- Một misconfiguration có thể dẫn đến lỗi `421 Misdirected Request` khi server không authoritative cho target.

### `421` không phải “bỏ kiểm tra cert rồi thử lại”

Nếu server trả `421 Misdirected Request`, client có thể cần kết nối đúng origin và thử lại theo quy tắc HTTP, **không được vô hiệu hóa hostname validation** để ép request đi qua connection sai.

## 33. Certificate cho một IP không đồng nghĩa được dùng trên mọi host cùng IP

Một IP có thể phục vụ nhiều virtual hosts:

```text
192.0.2.10
  - api.learning.example.test
  - files.learning.example.test
  - public.learning.example.test
```

Nếu bạn kết nối bằng URL `https://files.learning.example.test`, certificate phải phù hợp với **files.learning.example.test** (hoặc wildcard hợp lệ), không phải chỉ có certificate đúng cho `api.learning.example.test`.

### Tại sao?

IP là **địa chỉ mạng**, không phải bằng chứng rằng server được phép phục vụ mọi hostname đang resolve tới nó.

Một CDN có thể dùng hàng ngàn IP chia sẻ; mỗi domain vẫn cần service identity đúng theo trust policy.

### Dùng IP để test nhưng giữ hostname

Công cụ `curl --resolve` giúp kiểm tra một IP cụ thể trong khi URL vẫn là hostname:

```bash
curl -v \
  --resolve api.learning.example.test:443:192.0.2.10 \
  https://api.learning.example.test/health
```

- URL host vẫn là `api.learning.example.test`.
- HTTP authority/SNI/hostname verification dùng host phù hợp với request.
- TCP kết nối tới IP được chỉ định trong công cụ.
- IP/hostname ở đây chỉ là **dữ liệu minh họa**; sẽ không bảo đảm có server hoạt động.

**Không** dùng `https://192.0.2.10` rồi đặt `Host` thủ công để né SAN IP mismatch. HTTP Host không tự biến certificate có DNS SAN thành hợp lệ cho IP literal.

## 34. Certificate pinning: có ích trong một số tình huống nhưng khó vận hành

Một ứng dụng có thể muốn gắn trust chặt hơn với một certificate/public key cụ thể theo threat model.

### Lợi ích có thể có

- Giảm phạm vi CA/trust anchors được chấp nhận cho một endpoint.
- Hạn chế một số trường hợp CA khác cấp nhầm certificate.
- Tạo chính sách tin cậy đặc biệt cho ứng dụng được quản lý.

### Rủi ro

- Khi certificate/key đổi mà ứng dụng chưa cập nhật, kết nối bị chặn.
- Cần backup pins/rotation/recovery phù hợp.
- CDN có thể rotate key/certificate ngoài dự đoán.
- TLS inspection hợp lệ của tổ chức có thể xung đột.
- Pinning tự viết sai có thể yếu hơn xác minh PKIX chuẩn.

### Phân biệt pinning với trust store

- **Trust store:** Chọn những CA/trust anchors được phép.
- **Pinning:** Có thể ràng buộc thêm certificate/key đích, tùy thiết kế.
- **Hostname verification:** Kiểm tra danh tính kỳ vọng.
- **mTLS:** Xác thực hai bên bằng certificate.

Các cơ chế **không nên thay thế lẫn nhau một cách ngẫu nhiên**.

**Lưu ý:** Cơ chế `Public-Key-Pins` (HPKP) qua HTTP header trong lịch sử không còn là giải pháp triển khai được khuyến nghị cho web hiện đại; không đưa HPKP vào checklist mặc định.

## 35. Quy trình certificate rotation không gián đoạn

Một vòng đời an toàn:

1. Kiểm kê domain/service, certificate, private key, issuer, nơi TLS terminate.
2. Theo dõi `notAfter`, chain và chính sách cipher/TLS.
3. Tạo key mới đúng chính sách và bảo vệ private key.
4. Cấp certificate mới có SAN/EKU/constraints thích hợp.
5. Triển khai thử ở staging/test với **cùng kiểu client** production.
6. Đảm bảo intermediates và root path được client tin.
7. Cập nhật các edge/regions/instances theo kế hoạch.
8. Kiểm tra endpoint từ các mạng/clients thực tế.
9. Theo dõi lỗi TLS/hostname/CA sau rollout.
10. Loại certificate/key cũ khi đủ an toàn; đáp ứng incident/revocation policy.

### Vì sao cần overlap có kiểm soát?

Trong một đợt rollout phân tán, edge A có thể đang dùng certificate mới trong khi edge B vẫn dùng certificate cũ. Nếu cả hai đều hợp lệ và tên đúng, quá trình chuyển đổi ít rủi ro hơn.

Nhưng **không nên để certificate hết hạn** trên một nhóm instance rồi mong retries tự né sang nhóm khỏe. Cần health checks và rollout validation.

### Sự cố “sáng thứ Hai browser được, mobile lỗi”

Có thể do:

- Trust stores/OS versions khác nhau.
- Intermediate cross-sign path khác.
- Một số CDN POPs chưa cập nhật.
- Client truy cập hostname alias chưa có SAN.
- App dùng pin cũ.
- Proxy corporate inject certificate riêng.

Rà soát đúng **path client đi qua**, không chỉ chạy một lệnh từ laptop của developer.

## 36. Lỗi TLS điển hình và phương án khắc phục

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| Hostname mismatch | SAN không có tên trong URL | Sửa SAN/URL/SNI/routing |
| Certificate expired | `notAfter` đã qua | Renew và triển khai certificate hợp lệ |
| Certificate not yet valid | `notBefore` chưa đến, clock sai | Kiểm tra thời gian/triển khai |
| Unknown CA | Root không nằm trong trust store | Cấp chain từ CA được phép hoặc thêm private CA đúng cách |
| Path building failed | Thiếu intermediate/cross-sign/policy | Xem chain được trình bày và trust anchors |
| Invalid CA | Intermediate không có constraints/quyền ký | Sửa CA issuance/deployment |
| Unsupported signature algorithm | Policy client không cho thuật toán đó | Dùng certificate/algorithm được chấp nhận |
| Wrong EKU | Certificate không phù hợp `serverAuth` | Cấp cert theo profile server |
| Revoked | Certificate bị thu hồi theo policy | Thay certificate/key, điều tra sự cố |
| Key mismatch | Private key không tương ứng certificate | Sửa keypair deployment |
| SNI/default cert issue | Client chọn nhầm vhost/cert | Kiểm tra SNI và TLS virtual host |
| Proxy interception | Enterprise CA được client nhìn thấy | Xác minh policy/proxy/trust có chủ đích |
| HTTP 401 | Ứng dụng yêu cầu auth | Không nhầm với TLS certificate validation |
| HTTP 403 | Ứng dụng từ chối quyền | Không “sửa” bằng import CA |
| HTTP 421 | Request tới origin không phù hợp | Kiểm tra coalescing/authority/connection |

### Cẩn trọng khi phân loại

Một TLS handshake có thể fail **trước khi có bất kỳ HTTP response nào**, nên không có `HTTP/1.1 4xx` cho lỗi đó.

Ngược lại, `HTTP 401/403` là response HTTP do server/gateway phát ra sau khi giao tiếp đã đủ để có response; không phải tên khác của “certificate untrusted”.

## 37. Không retry vô hạn lỗi certificate

Một anti-pattern:

```text
catch any SSL exception:
    sleep(100ms)
    retry()
```

Nếu lỗi do hostname mismatch, chain không tin cậy hoặc certificate expired, việc retry có thể:

- Lặp mãi không thành công.
- Khuếch đại tải mạng và log.
- Che giấu misconfiguration.
- Khuyến khích developer bật chế độ `trustAll` để “cho chạy”.

### Chính sách phòng thủ

```text
on TLS peer validation failure:
    fail closed
    record sanitized diagnostic
    do not send credentials/body to unverified peer
    trigger configuration/rotation investigation
```

Lỗi mạng như connect timeout có thể được retry có giới hạn theo policy; nhưng **không gộp toàn bộ `IOException` hoặc `SSLException` thành transient**.

### Đừng “fallback” sang HTTP cleartext

```text
HTTPS handshake failed
    -> retry via http://
```

là hành vi downgrade nguy hiểm nếu request chứa token, cookie hoặc dữ liệu nhạy cảm.

## 38. Thực hành `curl`: xác minh certificate và tên host

Các lệnh dùng `api.learning.example.test` và địa chỉ tài liệu làm ví dụ. **Cần thay bằng endpoint test có thật và được phép truy cập** trước khi chạy.

### 38.1. Kiểm tra HTTPS thông thường

```bash
curl -v \
  --connect-timeout 3 \
  --max-time 10 \
  https://api.learning.example.test/health
```

Quan sát:

- URI scheme `https`.
- Host đang xác thực.
- Thông tin certificate và verify result mà phiên bản curl/TLS backend in ra.
- TLS/ALPN version được thương lượng nếu output có.
- HTTP status nếu kết nối và TLS handshake thành công.

**Không** kết luận chứng chỉ hợp lệ chỉ vì thấy `Connected`; cần xem quá trình certificate/hostname verification.

### 38.2. Test kết nối tới một IP nhưng giữ hostname

```bash
curl -v \
  --resolve api.learning.example.test:443:192.0.2.10 \
  https://api.learning.example.test/health
```

`--resolve` chỉ định IP cho hostname/port trong thử nghiệm, nhưng vẫn để curl dùng **hostname của URL** cho xác minh TLS và request.

### 38.3. Dùng CA đã được quản trị

```bash
curl -v \
  --cacert /secure/config/approved-root.pem \
  https://internal-api.learning.example.test/health
```

Đường dẫn chỉ minh họa. Chỉ tin CA sau khi xác minh nguồn và scope. Tùy TLS backend, các tùy chọn trust có thể có hành vi khác nhau; kiểm tra documentation của công cụ đang chạy.

### 38.4. Kiểm tra redirect không downgrade

```bash
curl -v \
  --location \
  --proto '=https' \
  --proto-redir '=https' \
  --max-redirs 3 \
  https://api.learning.example.test/health
```

Đây là cách giới hạn **protocol**, không phải allowlist mọi hostname. Nếu gửi credentials, vẫn cần chính sách **host/redirect destination** và kiểm soát forwarding của client.

### 38.5. Tuyệt đối tránh dùng `--insecure` như giải pháp

```bash
# Không dùng để "sửa" lỗi chứng chỉ:
# curl --insecure https://api.learning.example.test/health
```

`--insecure` bỏ các kiểm tra bảo mật peer quan trọng. Nếu dùng để debug một môi trường cách ly, không coi output thành bằng chứng peer được xác thực và không gửi secrets; trong bài học, nên ưu tiên cấu hình CA/hostname đúng.

## 39. Thực hành OpenSSL: xem chain và SAN

### 39.1. Quan sát TLS server gửi những certificate nào

```bash
openssl s_client \
  -connect api.learning.example.test:443 \
  -servername api.learning.example.test \
  -verify_hostname api.learning.example.test \
  -verify_return_error \
  -showcerts
```

Trong một phiên bản OpenSSL hỗ trợ các options này, bạn có thể xem:

- Server certificate chain được trình bày.
- Subject/Issuer và validity.
- Verification result.
- Cipher/protocol được thương lượng.
- Có đang dùng certificate cho đúng hostname không.

**Đừng nhầm `-servername` và `-verify_hostname`:**

- `-servername` gửi **SNI** để server chọn certificate.
- `-verify_hostname` yêu cầu kiểm tra **đúng tên host** theo chức năng OpenSSL được hỗ trợ.

### 39.2. Xem thông tin SAN của certificate trong file

```bash
openssl x509 \
  -in leaf.pem \
  -noout \
  -text
```

Tìm các mục:

```text
Subject Alternative Name
Basic Constraints
Key Usage
Extended Key Usage
Validity
Issuer
Subject
```

### 39.3. Kiểm tra một chain offline

Giả sử đã có các file test:

```text
approved-root.pem
intermediates.pem
leaf.pem
```

Có thể dùng:

```bash
openssl verify \
  -CAfile approved-root.pem \
  -untrusted intermediates.pem \
  -purpose sslserver \
  -verify_hostname api.learning.example.test \
  leaf.pem
```

Lệnh minh họa kiểm tra chain với **một trust anchor được chỉ định** và hostname. Kết quả phụ thuộc policy/phiên bản OpenSSL và dữ liệu chứng chỉ thật.

### Giới hạn của việc dùng OpenSSL tool

- Tool test có thể dùng trust/config khác browser hoặc Java runtime.
- Thành công với một host/POP không chứng minh mọi vùng CDN đều đúng.
- Chỉ xem `CONNECTED` không có nghĩa xác minh chain/hostname thành công.
- Kiểm tra offline không tái tạo mọi yếu tố của handshake và policy ứng dụng.
- Không đọc raw private key hoặc copy secrets vào logs/chat.

## 40. Java `HttpClient`: giữ hostname verification mặc định

Đoạn mã Java 11+ minh họa GET chỉ tới một HTTPS endpoint, không tự follow redirect và không tắt TLS verification.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class VerifiedHttpsGet {
    static HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "HTTPS is required");
        }
        if (uri.getHost() == null) {
            throw new IllegalArgumentException(
                "Missing URL host");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Do not put credentials in URI");
        }

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_2)
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        return client.send(
            request, HttpResponse.BodyHandlers.ofString());
    }

    public static void main(String[] args) throws Exception {
        URI endpoint = URI.create(
            "https://api.learning.example.test/health");

        HttpResponse<String> response = get(endpoint);

        System.out.println(
            "HTTP status: " + response.statusCode());

        // Không in body/token nhạy cảm vào log.
    }
}
```

### Quan sát

- Java `HttpClient` thực hiện TLS server authentication theo trust configuration của JVM.
- Không đưa vào code một `TrustManager` chấp nhận mọi chain.
- Không đặt flag nội bộ để tắt hostname verification.
- `HTTP_2` là version ưu tiên; server có thể thương lượng HTTP/1.1.
- TLS handshake/certificate errors có thể xuất hiện trước bất kỳ HTTP status nào.
- `Redirect.NEVER` yêu cầu ứng dụng đánh giá target mới trước khi follow.
- Đây là mã minh họa; host `example.test` không giả định có server thật.

## 41. Java: tạo `SSLContext` từ trust store được phê duyệt

Với private CA nội bộ, có thể dùng trust store `PKCS12` do tổ chức cấp. Mẫu Java 11+:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

import java.net.http.HttpClient;
import java.time.Duration;

public class ApprovedTrustStoreClient {
    static SSLContext fromPkcs12(
            Path trustStorePath, char[] password)
            throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(trustStorePath)) {
            store.load(in, password);
        }

        TrustManagerFactory factory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());

        factory.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            null,
            factory.getTrustManagers(),
            new SecureRandom());

        return context;
    }

    public static void main(String[] args) throws Exception {
        // File do quản trị cung cấp/kiểm tra, không tải CA bất kỳ.
        Path path = Path.of(
            "/secure/config/approved-truststore.p12");

        String secret = System.getenv("TRUSTSTORE_PASSWORD");
        if (secret == null) {
            throw new IllegalStateException(
                "Missing managed truststore password");
        }

        char[] password = secret.toCharArray();
        SSLContext context;
        try {
            context = fromPkcs12(path, password);
        } finally {
            Arrays.fill(password, '\0');
        }

        HttpClient client = HttpClient.newBuilder()
            .sslContext(context)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        // Dùng client với URI HTTPS có tên trong SAN.
        // Không tạo kết nối thật trong ví dụ này.
        System.out.println("Client ready: " + client.version());
    }
}
```

### Những cảnh báo cần biết

1. Trust store riêng có thể **thay thế** tập CA mặc định với `TrustManagerFactory` được khởi tạo theo cách này. Nếu cần cả public và private CAs, phải thiết kế chính sách trust hợp nhất đúng cách.
2. Java `HttpClient` vẫn cần kiểm tra **hostname** ngoài chain trust. Không cấu hình tùy chọn vô hiệu hóa endpoint identification.
3. Đưa password qua environment variable chỉ là **ví dụ tích hợp**; tổ chức có thể yêu cầu secret manager/hardware-backed key store và kiểm soát exposure tốt hơn.
4. Một `String secret` từ environment vẫn tồn tại trong bộ nhớ theo vòng đời JVM; `Arrays.fill(password)` chỉ xóa bản char array, không xóa String ban đầu.
5. File trust store phải được xác minh nguồn và giới hạn quyền đọc.
6. **Không chạy đoạn code trên ở đây**; đây là ví dụ học tập, cần build/test theo runtime cụ thể.

### Không cấu hình “trust all” để dùng private CA

Nếu load trust store không thành công, cần sửa file/path/password/CA/chain, **không** fallback sang trust manager bỏ qua validation.

## 42. Một quy trình chẩn đoán thực tế

Giả sử Java gọi:

```text
https://api.learning.example.test
```

và báo lỗi TLS.

### Bước 1 — Xác nhận URL và expected hostname

- Scheme có phải `https` không?
- Host có bị đổi thành IP literal không?
- Có dấu chấm, IDNA, typo hoặc alias khác không?
- Request có qua proxy không?

### Bước 2 — Xác nhận nơi TLS kết thúc

- Direct origin hay CDN/gateway?
- Có corporate TLS inspection không?
- SNI gửi tên nào?
- Có nhiều edge POPs/backend TLS endpoints không?

### Bước 3 — Xem leaf và chain server gửi

- Leaf SAN chứa tên trong URL không?
- Validity đã đạt chưa?
- Intermediate có đủ không?
- Issuer/Basic Constraints/EKU có phù hợp không?

### Bước 4 — Xem client trust policy

- JVM/browser/curl dùng store nào?
- Root CA có được phê duyệt không?
- Có algorithm constraints hoặc revocation policy không?
- Private CA có được triển khai đúng phạm vi không?

### Bước 5 — Kiểm tra hành vi sau khi khắc phục

- Client đúng tên host có kết nối thành công không?
- Client **sai hostname** vẫn bị từ chối không?
- Client **untrusted CA** vẫn bị từ chối không?
- Redirect tới domain khác có bị kiểm soát không?
- Không có đường fallback về HTTP hoặc trust-all chứ?

### Bước 6 — Quan sát production có kiểm soát

- TLS handshake failure theo region/instance.
- Certificate expiration warnings.
- Nhiều certificate chains khác nhau theo POP.
- Lỗi tăng sau rotation.
- Không log credentials/URL query secrets khi debug.

**Đây là thứ tự kiểm tra dựa trên trust model**, không phải quy trình duy nhất cho mọi TLS implementation.

## 43. Bài tập phân tích bốn tình huống

### Tình huống A — Root tin cậy, sai hostname

```text
URL:  https://orders.learning.example.test
Leaf SAN: DNS:catalog.learning.example.test
Chain: hợp lệ tới một trusted root
```

**Kết luận:** Chứng chỉ không xác thực được hostname `orders.learning.example.test`. Không kết nối bằng cách tắt verification.

### Tình huống B — Host đúng, untrusted CA

```text
URL:  https://api.internal.example.test
Leaf SAN: DNS:api.internal.example.test
Issuer: Internal-CA
Java trust store: không có Internal-CA
```

**Kết luận:** Tên đúng nhưng chain không tới trust anchor được phép. Cần xác minh và cấu hình CA nội bộ đúng cách.

### Tình huống C — CNAME tới CDN

```text
Client URL: https://media.learning.example.test
DNS: media.learning.example.test
     CNAME cdn.vendor.example.test
CDN leaf SAN: DNS:cdn.vendor.example.test
```

**Kết luận:** Chỉ SAN cho canonical CDN hostname không đủ để xác thực custom domain của khách hàng. Cần certificate hợp lệ cho `media.learning.example.test` tại TLS endpoint.

### Tình huống D — Proxy terminate TLS

```text
Client -- TLS A --> Enterprise Proxy -- TLS B --> API
```

**Kết luận:** Client xác thực certificate do proxy trình bày theo trust store/policy. API thật là peer của TLS B, do proxy xác thực. Phải quản trị cả hai ranh giới và dữ liệu plaintext tại proxy.

## 44. Ma trận kiểm thử 40 tình huống

| Ca | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | Certificate leaf có SAN DNS đúng, chain đúng | TLS client chấp nhận theo policy |
| T2 | Leaf SAN khác URL host | Client từ chối hostname mismatch |
| T3 | Chỉ CN đúng, không có SAN | Không phụ thuộc CN fallback cũ |
| T4 | SAN đúng nhưng issuer untrusted | Client từ chối chain |
| T5 | Intermediate bị thiếu | Phát hiện path build lỗi trên client không tự tìm intermediate |
| T6 | Intermediate ký không hợp lệ | Client từ chối |
| T7 | CA certificate `CA:FALSE` dùng ký leaf | Client từ chối đường dẫn CA không hợp lệ |
| T8 | CA thiếu `keyCertSign` theo policy | Client từ chối |
| T9 | Leaf không phù hợp `serverAuth` | Client từ chối theo EKU/purpose policy |
| T10 | Leaf hết hạn | Client từ chối |
| T11 | Intermediate hết hạn | Path validation thất bại nếu không có path khác hợp lệ |
| T12 | Leaf chưa tới `notBefore` | Client từ chối |
| T13 | Đồng hồ client sai | Phát hiện clock/validity problem |
| T14 | Wildcard `*.learning.example.test` cho `api.learning.example.test` | Có thể khớp theo chính sách |
| T15 | Wildcard cho apex `learning.example.test` | Không khớp |
| T16 | Wildcard cho `a.b.learning.example.test` | Không khớp hai cấp |
| T17 | URL IP literal, SAN chỉ DNS | Từ chối nếu không có IP SAN phù hợp |
| T18 | URL IP literal, SAN iPAddress đúng | Có thể khớp identity |
| T19 | HTTP hostname ở CNAME khác cert | Xác thực theo hostname URL |
| T20 | `curl --resolve` tới IP test | Giữ SNI/URL hostname verification |
| T21 | SNI đúng nhưng cert sai SAN | Không chấp nhận |
| T22 | Server default cert do SNI thiếu | Phát hiện mismatch, sửa client/server |
| T23 | HTTP Host khác TLS identity | Không dùng Host tự khai thay chứng chỉ |
| T24 | Proxy tunnel CONNECT | Xác thực TLS origin qua tunnel |
| T25 | TLS interception proxy có CA quản trị | Nhận diện nơi terminate và quản trị trust |
| T26 | Gateway → origin dùng TLS nhưng không verify | Bị đánh giá sai policy; phải bật peer verification |
| T27 | Client trust store khác browser | Chẩn đoán CA/chain/path riêng |
| T28 | Private CA được cài đúng | Chain đúng và hostname vẫn phải khớp |
| T29 | Client nhận private CA giả từ link lạ | Không thêm trust anchor không xác minh |
| T30 | Redirect HTTPS tới hostname khác | Xác minh peer mới và credential policy |
| T31 | Redirect HTTPS → HTTP | Không gửi secret qua kết nối cleartext |
| T32 | `307` với body one-shot | Không tự replay body thiếu hoặc sai |
| T33 | HTTP/2 connection coalescing | Kiểm tra origin authority/policy, không chỉ SAN |
| T34 | `421 Misdirected Request` | Không bỏ hostname validation để retry |
| T35 | mTLS thiếu client certificate | Server từ chối theo policy |
| T36 | mTLS client cert đúng nhưng thiếu quyền tenant | Application authorization vẫn chặn |
| T37 | Key/certificate của server không khớp | Handshake không xác thực thành công |
| T38 | Certificate revoked theo policy | Client phản ứng phù hợp cơ chế revocation |
| T39 | Rotation trên nhiều CDN POPs | Mọi POP gửi chain/hostname hợp lệ |
| T40 | TLS certificate validation error | Không retry vô hạn hoặc fallback trust-all |

### Các assert nên bổ sung

```text
failsWhenCertificateHostnameMismatches()
failsWhenChainDoesNotReachApprovedTrustAnchor()
failsWhenServerCertificateExpired()
doesNotAcceptIpAsDnsSan()
doesNotTreatSniAsProofOfIdentity()
doesNotForwardTokensToUnapprovedRedirects()
doesNotDisableVerificationAfterSslFailure()
validatesEveryUpstreamTlsHop()
rejectsUnauthorizedUserDespiteValidMtls()
```

Đây là các **mô tả test behavior**, không phải tên hàm của thư viện có sẵn.

## 45. Checklist review cấu hình HTTPS endpoint

### Certificate và key

- [ ] Certificate leaf có SAN cho **mọi hostname thực sự được dùng**.
- [ ] Không dựa vào CN fallback.
- [ ] Wildcard được dùng trong phạm vi đúng và có kiểm soát private key.
- [ ] Issuer/chain hợp lệ tới trust anchor dự kiến.
- [ ] Intermediate certificates được trình bày đủ cho client cần hỗ trợ.
- [ ] Basic Constraints/Key Usage/EKU đúng profile.
- [ ] `notBefore`/`notAfter` và clock chính xác.
- [ ] Private key không xuất hiện trong repository/log.
- [ ] Certificate và private key tương ứng.
- [ ] Có monitoring expiry và quy trình rotation.

### Client

- [ ] URL bắt đầu bằng `https://` cho endpoint nhạy cảm.
- [ ] Hostname verification đang hoạt động.
- [ ] Certificate path validation đang hoạt động.
- [ ] Trust store đúng phạm vi và có nguồn quản trị.
- [ ] Không dùng `--insecure`, trust-all hoặc skip verification.
- [ ] Không tự hạ cấp xuống HTTP khi TLS handshake lỗi.
- [ ] Redirect/hostname mới được kiểm soát.
- [ ] SNI/authority đúng với tên dịch vụ đích.
- [ ] DNS CNAME không bị coi là quyền đổi certificate identity.
- [ ] TLS errors khác HTTP status được phân loại riêng.

### Proxy/Gateway/Service

- [ ] Xác định rõ mọi TLS termination point.
- [ ] Mỗi upstream TLS hop đều xác thực đúng peer.
- [ ] Có mTLS/service identity nếu threat model cần.
- [ ] Không tin Host/forwarded headers không được kiểm soát.
- [ ] Certificate ở từng CDN POP/region hợp lệ.
- [ ] Log và cache bảo vệ credential/body đã giải mã.
- [ ] HTTP/2 coalescing và route authority được kiểm tra.
- [ ] Certificate rotation có thể rollback an toàn.
- [ ] Có phương án điều tra revoked/compromised key.

## 46. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Kết nối mã hóa là đã đúng server.” | Phải xác thực certificate chain và service identity |
| “Certificate của CA tin cậy khớp mọi hostname.” | CA tin cậy không thay hostname validation |
| “Subject/CN có tên đúng là đủ.” | Dùng SAN/profile hiện đại; không trông chờ CN fallback |
| “DNS trả IP nào thì cert ở IP đó mặc nhiên đúng.” | IP routing không chứng minh quyền với hostname |
| “CNAME sang CDN cho phép dùng cert chỉ có tên CDN.” | Custom hostname vẫn cần SAN phù hợp |
| “SNI tự xác minh server.” | SNI chỉ hỗ trợ chọn virtual host/cert |
| “Host header chứng minh certificate có quyền phục vụ host.” | Host là HTTP routing input; không thay TLS verification |
| “Đặt DNS:192.0.2.10 là đủ cho IP literal.” | IP literal cần iPAddress SAN theo profile |
| “Wildcard khớp mọi cấp con và root.” | Thường chỉ một cấp, không khớp apex |
| “Server phải gửi root certificate thì mới tin được.” | Root thường nằm trong client trust store |
| “Issuer name trùng root nghĩa chữ ký hợp lệ.” | Phải xác minh key/signature/path constraints |
| “Chứng chỉ chưa hết hạn thì chắc không revoked.” | Revocation độc lập validity |
| “Mọi client đều kiểm revocation online ngay.” | Phụ thuộc platform/policy/caching |
| “Certificate Transparency thay thế hostname verification.” | CT hỗ trợ minh bạch cấp phát, không thay PKIX |
| “Browser được thì Java chắc cũng được.” | Trust store, policy và proxy path khác |
| “Thêm CA bất kỳ là cách sửa SSL an toàn.” | Chỉ thêm trust anchor đã được xác minh/phê duyệt |
| “Root CA public nào cũng có thể import tùy ý.” | Trust anchor làm mở rộng quyền tin cậy của client |
| “TLS proxy không nhìn thấy body.” | Nếu proxy terminate TLS, nó có thể đọc plaintext |
| “Gateway dùng HTTPS tới origin nên không cần verify.” | Upstream peer identity vẫn phải được xác thực |
| “mTLS xác thực user được phép mọi thao tác.” | mTLS workload identity không thay authorization |
| “Certificate pinning không cần rotation plan.” | Pinning có thể gây outage khi key/cert đổi |
| “SSL handshake lỗi thì retry nhiều sẽ tự hết.” | Nhiều lỗi là cấu hình/trust cố định |
| “Bỏ certificate verification là cách debug vô hại.” | Có thể che MITM và rò rỉ secret |
| “Redirect an toàn nếu bắt đầu bằng HTTPS.” | Đích mới có hostname/scheme/trust riêng |
| “HTTP/2 coalescing chỉ cần SAN bao phủ mọi host.” | Còn origin authority/routing/client policy |
| “`421` giải quyết bằng cách tắt kiểm tra host.” | Phải dùng kết nối đúng origin |
| “Chứng chỉ hợp lệ nghĩa website không phishing.” | Chứng chỉ xác thực đúng domain, không xác minh uy tín |
| “TLS xác thực server đồng nghĩa API được phân quyền.” | Authorization là lớp ứng dụng |
| “TLS timeout chứng minh POST chưa commit.” | Timeout có thể xảy ra sau xử lý nghiệp vụ |

## 47. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Vì sao TLS mã hóa nhưng thiếu hostname verification vẫn có thể bị MITM?

**Câu 2.** Leaf, intermediate và trust anchor khác nhau ở vai trò nào?

**Câu 3.** Server có cần gửi root certificate tự ký trong mọi handshake không?

**Câu 4.** Vì sao kiểm tra chuỗi `Issuer == Subject` không đủ để xác minh chữ ký?

**Câu 5.** Client tin CA của certificate nhưng SAN chứa host khác URL. Kết quả đúng là gì?

**Câu 6.** Vì sao SAN DNS được ưu tiên hơn CN khi xác minh một hostname HTTPS?

**Câu 7.** `*.learning.example.test` có khớp `learning.example.test` hay `a.b.learning.example.test` không?

**Câu 8.** Một URL HTTPS gọi bằng IP literal nên có loại SAN nào?

**Câu 9.** SNI khác `Host` / `:authority` và certificate SAN thế nào?

**Câu 10.** Tại sao kết quả DNS CNAME không tự đổi expected certificate hostname?

**Câu 11.** `curl --resolve` có ích gì khi cần test một IP mà vẫn xác thực bằng tên DNS?

**Câu 12.** Vì sao certificate hết hạn thường không nên retry liên tục?

**Câu 13.** Thiếu intermediate có thể khiến Java và browser cho kết quả khác nhau như thế nào?

**Câu 14.** Revocation khác validity time ở điểm nào?

**Câu 15.** CT monitoring giúp gì và không thay thế bước nào?

**Câu 16.** Một enterprise TLS inspection proxy thay đổi trust boundary ra sao?

**Câu 17.** mTLS xác thực ai? Nó có tự cho phép service đọc mọi tenant không?

**Câu 18.** Khi redirect sang hostname khác, client phải làm gì với TLS validation và Authorization token?

**Câu 19.** Chỉ có một certificate chứa SAN của hai host, có đủ để HTTP/2 luôn coalesce kết nối không?

**Câu 20.** Vì sao một ứng dụng Java không nên dùng trust-all `X509TrustManager` khi gặp `PKIX path building failed`?

**Câu 21.** Khi IP của CDN đúng nhưng leaf SAN chỉ chứa domain mặc định của CDN, custom domain hoạt động không?

**Câu 22.** Tại sao private key server cần được bảo vệ dù certificate được công bố công khai?

**Câu 23.** Kể ít nhất sáu điều kiện cần kiểm tra trước khi gọi một HTTPS endpoint là “đúng danh tính”.

**Câu 24.** Nếu TLS đã xác thực API server, tại sao vẫn có thể cần HTTP authorization cho `GET /users/42`?

### Gợi ý trả lời

1. Client có thể thiết lập kênh mã hóa với **máy giả**; identity phải được chứng minh đúng hostname kỳ vọng.
2. Leaf đại diện endpoint; intermediate có quyền cấp trong phạm vi; trust anchor là mốc tin cậy đã được client cho phép.
3. Không. Root thường đã nằm trong trust store client; gửi root không khiến root tự đáng tin.
4. Tên là dữ liệu khai báo; phải xác minh chữ ký mật mã và đường dẫn hợp lệ.
5. Từ chối hostname mismatch dù CA trusted.
6. SAN là cơ chế nhận diện danh tính dịch vụ trong profile hiện đại; CN fallback không đáng tin cậy.
7. Không khớp apex hay hai cấp sâu; wildcard thường khớp một label tương ứng.
8. SAN kiểu `iPAddress` khớp IP URL.
9. SNI giúp server chọn certificate; Host/:authority định danh HTTP target; SAN được client dùng xác thực peer identity.
10. CNAME giải quyết routing/địa chỉ, không cấp quyền đại diện cho tên original.
11. Override IP kết nối nhưng URL/SNI/hostname verification vẫn dùng tên dịch vụ kỳ vọng.
12. Lỗi trust/validity cố định không được chữa bằng chờ ngắn, cần renew/deploy đúng.
13. Browser có thể tìm/cache intermediate bổ sung, JVM có thể không; trust policies cũng khác.
14. Certificate còn thời hạn vẫn có thể bị thu hồi sớm, và clients áp revocation policy khác nhau.
15. CT giúp phát hiện issuance bất thường; không thay chữ ký, chain, hostname hoặc key security.
16. Client xác thực certificate do proxy trình bày; proxy giải mã HTTP rồi mở TLS session mới tới origin.
17. Server xác thực client workload/device certificate; quyền tenant vẫn cần application authorization.
18. Xác minh peer của target mới, kiểm tra scheme/host allowlist và không gửi token tới đích không đáng tin.
19. Không; còn origin authority, client policy, routing và server support.
20. Trust-all làm mất peer authentication và che lỗi cấu hình, có thể dẫn tới MITM.
21. Không theo kỳ vọng; CDN cần trình bày certificate hợp lệ cho custom hostname được client truy cập.
22. Private key được dùng chứng minh quyền dùng certificate; lộ key tạo rủi ro giả mạo và cần rotate.
23. Ví dụ: scheme HTTPS, expected hostname, chain/trust anchor, SAN khớp, validity, CA/KeyUsage/EKU, algorithm policy, revocation policy, proof of private key, proxy boundary.
24. TLS xác thực endpoint server, còn authorization xác định **người gọi** được phép truy cập tài nguyên nào.

## Ghi nhớ

- **Xác thực HTTPS server gồm cả trust chain và danh tính hostname.** Một certificate được CA tin cậy ký **không tự hợp lệ** cho mọi DNS name.
- **Leaf → intermediate → trust anchor** là mô hình đường dẫn PKI; server thường gửi leaf/intermediates, còn trust anchor nằm trong client.
- **SAN là nguồn chính cho DNS/IP identities**; không dựa vào CN fallback hay tự so chuỗi hostname kiểu đơn giản.
- **DNS/IP giúp tìm đường; SNI giúp chọn certificate; `Host`/`:authority` dùng cho HTTP routing; SAN/PKIX giúp xác thực peer.** Không đánh đồng các lớp.
- **Wildcard có phạm vi giới hạn**; certificate cho `*.example.test` không tự khớp root `example.test` hoặc nhiều label sâu hơn.
- **Đúng tên host vẫn cần certificate path hợp lệ**: chữ ký, CA constraints, key usage, EKU, thuật toán, validity, trust anchor và policy thu hồi.
- **TLS termination tạo ranh giới xác thực mới.** CDN/gateway/proxy có thể giải mã HTTP; kết nối upstream cần TLS peer verification riêng khi được yêu cầu.
- **mTLS xác thực thêm client workload**, không thay authorization của người dùng/tài nguyên.
- **Lỗi certificate cần được sửa ở trust/chain/hostname/config**, không bật trust-all, không dùng `curl --insecure` và không fallback HTTP.
- **Rotation, monitoring và kiểm thử từng hostname/region/client** là một phần của vận hành certificate, không phải việc chỉ làm ngày triển khai đầu tiên.

Khi gặp một kết nối HTTPS, hãy đi theo chuỗi: **Tên dịch vụ cần gọi là gì? → IP/SNI dẫn tới endpoint nào? → Certificate leaf khai báo danh tính nào trong SAN? → Chuỗi CA có dẫn tới trust anchor được phép không? → TLS endpoint nào thực sự được xác thực? → Tầng ứng dụng còn phải phân quyền gì?**. Trả lời đầy đủ chuỗi này giúp bạn phân biệt **kết nối mã hóa** với **kết nối đúng đối tượng**.
