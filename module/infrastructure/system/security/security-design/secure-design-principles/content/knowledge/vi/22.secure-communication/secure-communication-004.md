# Certificate và trust anchor

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **certificate**, **public/private key**, **certificate authority (CA)**, **certificate chain**, **trust anchor** và vai trò của chúng trong **secure communication**.
2. Phân biệt **mã hóa đường truyền**, **xác thực danh tính peer** và **phân quyền truy cập tài nguyên**; không coi TLS/mTLS thành một quyền quản trị mặc định.
3. Mô tả cách client kiểm tra **chuỗi X.509**, chữ ký, hostname/SAN, thời hạn, key usage, CA constraints và chính sách tin cậy trước khi gửi dữ liệu nhạy cảm.
4. Xác định ranh giới tin cậy khi TLS kết thúc ở load balancer, gateway, service mesh hoặc sidecar rồi tiếp tục đến backend.
5. Thiết kế trust store/anchor cho public API và private workload, giảm phạm vi CA/key được tin; không để một endpoint chưa tin cậy tự đưa root cho chính nó.
6. Vận hành cấp phát, lưu khóa riêng, gia hạn, xoay CA, thu hồi chứng chỉ và khôi phục khi mất hoặc lộ trust anchor theo hướng **fail secure**.
7. Kiểm thử sai chứng chỉ, chain, SAN, môi trường, quyền service, reverse proxy và lỗi revocation bằng Python, cấu hình minh họa và ma trận kịch bản bảo mật.

## 1. Vì sao phải học certificate và trust anchor?

Một API thanh toán trao đổi dữ liệu qua HTTPS. Kẻ tấn công có thể điều khiển một mạng Wi-Fi, một proxy hoặc một máy trung gian trên đường truyền. Nếu client chỉ **mã hóa tới bất kỳ máy chủ nào gửi chứng chỉ**, attacker có thể dựng máy chủ của mình, nhận thông tin đăng nhập và phản hồi như dịch vụ thật.

Kết nối chỉ an toàn khi client có thể trả lời **đồng thời**:

- **Tôi đang nói chuyện với ai?** Endpoint có danh tính đã được kiểm tra đúng tên/identity dự kiến không?
- **Vì sao tôi tin điều đó?** Chứng chỉ có thể được xác minh theo một chuỗi kết thúc tại **trust anchor được cài và bảo vệ từ trước** không?
- **Kênh này bảo vệ dữ liệu đến đâu?** TLS kết thúc ở đâu? Từ điểm kết thúc đến backend có dùng kênh bảo vệ và xác thực riêng không?
- **Peer có được làm thao tác này không?** Một kết nối TLS hợp lệ vẫn cần authentication/authorization nghiệp vụ.
- **Nếu xác minh thất bại thì sao?** Client từ chối hay âm thầm đặt `verify=False` để cho kết nối tiếp tục?

**Certificate và trust anchor** chính là phần lõi để một kết nối an toàn có thể xác lập danh tính ở ranh giới phù hợp.

> **Bất biến thiết kế:** Không gửi credential, bí mật hoặc dữ liệu nhạy cảm tới peer chỉ vì kết nối được mã hóa. Trước tiên phải xác minh danh tính **đúng đích**, dựa trên một trust anchor được cấp qua nguồn tin cậy, rồi áp dụng phân quyền thích hợp.

Chủ đề này thuộc **Secure communication**: việc bảo vệ giao tiếp phải kết hợp **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **giảm bề mặt tấn công**, **xác định trust boundary** và **xử lý lỗi theo hướng bảo vệ hệ thống**.

## 2. Những khái niệm cần phân biệt

| Thành phần | Công dụng | Ngộ nhận cần tránh |
|---|---|---|
| **Public key** | Khóa công khai xác minh chữ ký hoặc dùng trong cơ chế khóa công khai | Chỉ có public key bất kỳ là đã biết chủ sở hữu |
| **Private key** | Khóa riêng phục vụ ký hoặc thỏa thuận khóa theo thuật toán | Private key phải được gửi cho client để xác minh |
| **X.509 certificate** | Ràng buộc public key với danh tính/tên và metadata được issuer ký | Certificate tự ký mặc nhiên đáng tin |
| **Leaf/end-entity certificate** | Chứng chỉ của server/client/workload cụ thể | Leaf có quyền phát hành chứng chỉ khác |
| **Intermediate CA** | CA phát hành chứng chỉ trong phạm vi được cấp | Intermediate ký hợp lệ có thể phát cho mọi tên/tenant |
| **Root CA** | CA ở đỉnh một hệ phân cấp PKI | Một root CA luôn được mọi client trên Internet tin |
| **Trust anchor** | Public key/certificate và metadata được verifier tin làm điểm bắt đầu path validation | Root được peer gửi tới tự động thành anchor |
| **Trust store** | Tập anchor và policy mà verifier dùng | Một danh sách PEM nào cũng là nguồn tin cậy |
| **Certificate chain** | Chuỗi leaf → issuer → issuer... kết thúc ở anchor được chấp nhận | Cứ thấy một chuỗi ký hợp lệ là đủ |
| **TLS** | Giao thức bảo vệ kết nối về confidentiality, integrity và xác thực peer theo cấu hình | TLS thay luôn phân quyền theo action/resource |
| **mTLS** | TLS với **cả hai phía** trình diện/xác minh danh tính bằng certificate khi cấu hình đúng | Bất kỳ client cert hợp lệ đều được quyền gọi mọi API |
| **CSR** | Yêu cầu phát hành chứng chỉ có public key và thông tin đề nghị | Tự khai SAN trong CSR làm cho tên đó được cấp có thẩm quyền |
| **SAN** | Subject Alternative Name: danh tính DNS/IP/URI... mà certificate ràng buộc | Trường `Common Name` luôn đủ để xác thực hostname |
| **EKU/Key Usage** | Giới hạn mục đích sử dụng khóa/chứng chỉ | Một cert cho clientAuth luôn dùng được làm serverAuth |
| **Revocation** | Thông tin vô hiệu hóa certificate trước khi hết hạn | Hết hạn là cơ chế thu hồi duy nhất cần có |

### 2.1. Trust anchor không phải secret

Trong PKI, trust anchor thường gồm **public key hoặc certificate công khai** cùng policy tin cậy. Bí mật cần bảo vệ là **private key của CA** và quyền phát hành/điều chỉnh anchor. Public key không cần giữ bí mật, nhưng **danh sách public key được tin** phải chống bị thêm/sửa trái phép.

Một certificate root có thể là self-signed, nhưng tính tự ký không tạo ra niềm tin. Client tin root vì được **đưa vào trust store qua một quy trình đáng tin cậy trước đó**.

### 2.2. Encryption, authentication và authorization là ba lớp

**Encryption** bảo vệ dữ liệu khỏi đọc lén trên một đoạn đường truyền. **Authentication** giúp xác định peer hoặc chủ thể, ví dụ một tên dịch vụ trong certificate. **Authorization** quyết định chủ thể được thực hiện hành động nào trên đối tượng nào.

Ví dụ: `report-worker` đã hoàn thành mTLS với `invoice-data-api` và được xác minh đúng danh tính. Điều đó **không** cấp quyền đọc hóa đơn của tenant B. Data API còn phải kiểm tra grant/job scope, action và resource hiện tại.

## 3. Trust bootstrap: trust anchor đến từ đâu?

Giả sử một client tải certificate chain từ `api.example.test`. Nếu client nhận luôn `root.pem` do **chính server đó cung cấp** làm trust anchor, kẻ tấn công có thể:

1. Dựng server giả.
2. Tạo CA và leaf certificate giả rồi tự ký.
3. Gửi cả leaf và root giả.
4. Được client tin vì client vừa chấp nhận root do peer tự chọn.

**Quy tắc bootstrap:** trust anchor được chọn từ một nguồn **đã được tin trước hoặc đã được xác minh độc lập với kết nối hiện tại**.

```mermaid
flowchart LR
    TS["Trust store do OS/ứng dụng cấp qua kênh tin cậy"] --> V["TLS verifier"]
    PEER["Peer từ mạng chưa tin cậy"] -->|"Certificate chain"| V
    V --> C{"Chain + tên đích + usage + policy hợp lệ?"}
    C -- "Không" --> D["Từ chối kết nối"]
    C -- "Có" --> E["Peer identity đã xác minh"]
    E --> A["Authorization theo action và resource"]
    A -->|"PERMIT"| X["Xử lý dữ liệu trong scope"]
    A -->|"DENY/UNKNOWN"| D
```

### 3.1. Ba kiểu trust store thực tế

**Kho CA công khai của OS/browser.** Phù hợp với HTTPS công khai theo chính sách nền tảng. Client cần bảo vệ quyền sửa trust store, cập nhật hệ điều hành và áp dụng hostname verification.

**Kho CA riêng của một ứng dụng.** Phù hợp với dịch vụ nội bộ, thiết bị hoặc partner có trust domain giới hạn. Chỉ thêm CA/anchor đã được tổ chức phê duyệt; không tự tải root từ endpoint cần xác minh.

**Trust bundle cho workload identity.** Một service mesh hoặc workload identity system có thể phân phối bundle được xác minh. Nó vẫn phải có bootstrap, danh tính control plane, điều kiện phát hành, quản lý rotation và quyền cập nhật trust bundle.

Một hệ thống có thể kết hợp nhiều kho (ví dụ API public dùng OS store, control-plane mTLS dùng internal CA). Tránh dùng **một trust bundle quá rộng cho mọi mục đích** chỉ vì thuận tiện.

### 3.2. Public key pinning và trust anchor

**Pinning** giới hạn peer được chấp nhận theo một khóa hoặc tập khóa xác định, thay vì tin mọi chuỗi hợp lệ từ các CA chung. Nó có thể giảm một số rủi ro phát hành cert sai, nhưng gây **rủi ro mất kết nối khi khóa đổi**.

Nếu dùng pinning, cần:

- Phạm vi rõ: pin theo public key/cert của endpoint nào.
- Có **pin dự phòng và quy trình rotation** được xác minh.
- Không lấy pin mới từ một response của peer chưa được tin.
- Có recovery khi private key bị lộ hoặc thiết bị offline lâu.
- Đánh giá hiệu quả thực so với chi phí vận hành và cơ chế PKI sẵn có.

Không nên xem pinning là lựa chọn mặc định cho mọi ứng dụng web; cập nhật certificate và key thường xuyên là yêu cầu vận hành bình thường.

## 4. Cấu trúc chứng chỉ X.509 và những trường quan trọng

Một certificate không chỉ là “file `.crt`”. Nó gồm public key và metadata, được issuer ký theo định dạng quy định. Với TLS, verifier phải xem **ý nghĩa** các trường, không chỉ kiểm tra chữ ký.

| Trường / extension | Ý nghĩa bảo mật | Sai lầm thường gặp |
|---|---|---|
| `Subject` | Thông tin về chủ thể được phát hành | Tin mọi chuỗi Common Name như tên server |
| `Subject Alternative Name (SAN)` | Danh tính DNS/IP/URI... được certificate ràng buộc | Không so khớp hostname/identity mong đợi |
| `Issuer` | Tên issuer được khai báo | Tin issuer chỉ vì tên hiển thị “Company Root CA” |
| `Validity` | `notBefore`, `notAfter` | Chấp nhận cert hết hạn hoặc đồng hồ sai |
| `Subject Public Key Info` | Thuật toán và public key | Không có policy cho loại/độ mạnh khóa |
| `Signature Algorithm / Signature` | Cơ chế issuer ký nội dung cert | Cho phép thuật toán không phù hợp policy |
| `Basic Constraints` | Phân biệt CA và end-entity; giới hạn path length | Cho leaf làm CA hoặc bỏ qua giới hạn CA |
| `Key Usage` | Cho phép các kiểu sử dụng khóa | Dùng key cho mục đích không được phép |
| `Extended Key Usage` | Mục đích như `serverAuth`, `clientAuth` | Dùng cert clientAuth như server cert mà không kiểm tra |
| `Name Constraints` | Giới hạn tên mà CA cấp dưới được phép phát hành | Cho intermediate cấp identity ngoài domain được phê duyệt |
| `Authority Key Identifier` / `Subject Key Identifier` | Hỗ trợ tìm và nhận diện khóa liên quan | Coi key identifier là bằng chứng tin cậy tự thân |
| `Serial Number` | Định danh cert theo issuer, phục vụ quản lý/thu hồi | Coi serial number bí mật hoặc ngăn giả mạo |
| `CRL Distribution Points` / AIA | Thông tin hỗ trợ thu hồi/lấy issuer tùy mô hình | Coi có URL OCSP/CRL là đã kiểm tra revocation |

### 4.1. SAN quan trọng hơn Common Name

Với xác thực HTTPS hiện đại, **tên DNS/IP cần được đối chiếu với SAN** theo chính sách thư viện/nền tảng. Không nên dựa vào Common Name như cách thay thế tổng quát. Nếu client kết nối tới `billing.internal.example`, một cert chỉ cho `orders.internal.example` **không hợp lệ cho đích Billing**, kể cả khi cùng CA ký.

**Hostname được xác minh phải lấy từ endpoint mà client dự định gọi**, không phải một hostname attacker đưa vào certificate hoặc header.

Một SAN có thể chứa nhiều tên; chính sách tổ chức nên hạn chế tên phát hành và tránh wildcard hoặc cert dùng chung quá rộng giữa các miền có mức tin cậy khác nhau.

### 4.2. DNS, IP và URI identity khác nhau

- **DNS SAN:** tên máy như `api.example.test`, thường cho HTTPS.
- **IP SAN:** địa chỉ IP nếu kết nối và xác thực trực tiếp bằng IP theo quy tắc nền tảng; một DNS SAN không nhất thiết hợp lệ cho địa chỉ IP.
- **URI SAN:** có thể dùng trong workload identity, chẳng hạn `spiffe://prod.example.test/ns/payments/sa/billing`, cần verifier hiểu đúng cấu trúc/trust domain.

Không tự chuyển `spiffe://...` thành quyền `admin`. Identity là một **thuộc tính đã xác minh**, authorization phải kiểm tra quyền đối với action/resource.

### 4.3. Root/intermediate không phải cùng vai trò với leaf

Ví dụ:

```text
[Anchor] Organization Root CA
    |
    +-- Intermediate CA: service-prod
           |
           +-- Leaf: SAN DNS=payments.internal.example
```

Verifier phải xây một **certification path hợp lệ** từ leaf qua intermediate đến anchor đã tin. Ở mỗi bước phải kiểm tra khả năng CA, chữ ký, key usage, constraints và các chính sách liên quan. Việc một leaf được ký trực tiếp bằng private key bất kỳ không tạo niềm tin nếu issuer không thể nối về anchor được phép.

Một số root cert chứa trường thời gian hoặc extension riêng; cách trust anchor được biểu diễn và kiểm tra có thể khác với certificate trung gian. **Không viết logic chain validation giản lược tự chế** để thay một TLS/X.509 implementation được duy trì.

## 5. TLS handshake làm được gì?

TLS phiên bản hiện đại cung cấp kênh có khả năng bảo vệ nội dung và chống sửa đổi, với xác thực server theo cấu hình. Trong TLS 1.3, quy trình ở mức khái niệm:

1. Client khởi tạo kết nối tới tên server dự kiến, đề xuất các khả năng TLS và key share.
2. Hai bên chọn thông số handshake phù hợp và tạo bí mật phiên qua cơ chế thỏa thuận khóa.
3. Server gửi certificate chain và **chứng minh sở hữu private key** tương ứng thông qua thông điệp handshake được bảo vệ theo giao thức.
4. Client xác minh chain tới **trust anchor**, danh tính hostname/SAN, hạn và policy.
5. Hai phía hoàn tất bước xác nhận tính toàn vẹn handshake, rồi trao đổi application data trong kênh bảo vệ.
6. Với **mTLS**, phía client còn trình diện certificate và chứng minh private key, nếu server yêu cầu và cấu hình đúng.
7. Ứng dụng xử lý authorization theo user/service, action, tenant và object; TLS không tự thay bước này.

Đây là **mô tả khái niệm**, không phải bản sao byte-level của mọi luồng TLS hoặc mô tả đầy đủ các lựa chọn protocol.

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as TLS server
    participant T as Trust store cục bộ
    participant A as Application authorization
    C->>S: ClientHello + SNI/tùy chọn
    S-->>C: Handshake, certificate chain, proof
    C->>T: Xác minh chain đến anchor tin cậy
    T-->>C: Kết quả xác minh chain/policy
    C->>C: So khớp SAN/hostname và điều kiện
    alt Chain/tên đích hợp lệ
        C->>S: Hoàn tất TLS, gửi request có bảo vệ
        S->>A: Principal + action + resource
        A-->>S: PERMIT hoặc DENY
        S-->>C: Response theo quyền
    else Cert/hostname không hợp lệ
        C--xS: Ngắt handshake, không gửi secret
    end
```

### 5.1. TLS 1.2 và TLS 1.3

TLS 1.3 thường được ưu tiên khi hai phía hỗ trợ; TLS 1.2 còn có thể được cho phép theo chính sách, thuật toán và cấu hình phù hợp. Không dùng giao thức cũ đã lỗi thời để giải quyết kết nối legacy. Kiểm tra phiên bản và cipher suites theo baseline tổ chức và client/server compatibility.

Không nên chọn những cấu hình khiến thư viện **chấp nhận certificate không hợp lệ** chỉ để kết nối thành công. Chẩn đoán lỗi chứng chỉ cần sửa đúng: tên, trust store, chain, thời gian, issuer hoặc policy.

### 5.2. TLS có giới hạn ở điểm kết thúc

TLS bảo vệ dữ liệu **trên từng đoạn kết nối TLS**. Nếu HTTPS kết thúc ở gateway rồi gateway gửi HTTP plaintext tới backend, dữ liệu không còn được TLS bảo vệ trên đoạn sau. Cần đưa đoạn này vào threat model.

Có thể chấp nhận một số đoạn được bảo vệ bằng biện pháp khác trong môi trường đặc thù nếu đã phân tích và phê duyệt; nhưng **không được tự coi “client dùng HTTPS” là bằng chứng toàn tuyến được mã hóa**.

### 5.3. TLS 1.3 0-RTT và replay

Khi bật **early data/0-RTT**, dữ liệu ứng dụng có thể được gửi sớm trong các điều kiện protocol nhất định, nhưng 0-RTT có **rủi ro replay**. Đừng đưa lệnh chuyển tiền, sửa quyền hoặc hành động có side effect không idempotent vào đường 0-RTT nếu không có biện pháp chống replay và chính sách được thiết kế. TLS 1.3 không tự giải quyết tất cả replay ở tầng ứng dụng.

## 6. Checklist logic xác minh certificate ở client

Một client HTTPS cần thực hiện, thông qua TLS stack đáng tin và policy của ứng dụng, ít nhất các bước về mặt ý nghĩa:

| Bước | Điều kiện | Khi lỗi |
|---|---|---|
| 1. Xác định endpoint đích | URL/hostname do config/policy đáng tin lựa chọn | Không tin endpoint tự khai từ input không kiểm soát |
| 2. Chọn trust store | Anchor từ OS/ứng dụng đã phê duyệt | Không import root từ response chưa tin |
| 3. Xây chain | Path nối từ leaf qua issuer hợp lệ tới anchor | Từ chối chain thiếu hoặc không hợp lệ |
| 4. Kiểm tra chữ ký/thuật toán | Chữ ký, loại/độ mạnh khóa theo chính sách | Từ chối nếu không đạt |
| 5. Kiểm tra CA constraints | Basic constraints, key usage, name/path limits | Không chấp nhận issuer không đủ thẩm quyền |
| 6. Kiểm tra thời hạn | `notBefore/notAfter`, thời gian hệ thống tin cậy | Từ chối cert không hợp lệ theo policy |
| 7. Kiểm tra đúng peer | DNS/IP SAN, hoặc identity URI đã định | Từ chối name mismatch |
| 8. Kiểm tra mục đích | `serverAuth`/`clientAuth` và policy ứng dụng | Từ chối cert sai mục đích |
| 9. Kiểm tra thu hồi | Theo cơ chế revocation/lifetime của trust domain | Xử lý theo risk policy, không fail open tùy ý |
| 10. Áp dụng authorization | Principal/actor/action/resource/tenant hiện tại | DENY/UNKNOWN không tạo side effect |

**Không tự kết luận một chuỗi hợp lệ “được quyền kết nối tới bất kỳ đâu”**. Có thể một CA đáng tin phát chứng chỉ hợp lệ cho `example-a.test`, nhưng client đang cần `example-b.test`. Hostname validation chính là cơ chế ngăn nhầm danh tính trong trường hợp này.

### 6.1. SNI và hostname validation không giống nhau

**SNI** giúp server biết client muốn kết nối tới hostname nào để chọn certificate phù hợp. Việc **client gửi SNI** không thay thế kiểm tra certificate của server. Nếu server trả certificate khác, client vẫn cần so SAN/hostname.

### 6.2. Redirect và proxy là ranh giới bổ sung

Một HTTP client tự động đi theo redirect có thể được đưa tới hostname khác. Credential không được tự chuyển sang domain mới ngoài policy; TLS hợp lệ ở domain mới chỉ chứng minh **domain mới**, không chứng minh nó được phép nhận token của domain cũ. Kiểm tra allowlist redirect, header forwarding và khả năng SSRF.

Một proxy môi trường (`HTTP_PROXY`, `HTTPS_PROXY`) hoặc trust store bị thay có thể đổi nơi lưu lượng đi qua. Cần kiểm soát cấu hình runtime và certificate authority cài thêm, đặc biệt với service chứa credential nhạy cảm.

## 7. mTLS: bảo vệ giao tiếp service-to-service

**Mutual TLS** có thể giúp server xác minh identity của client workload, trong khi client xác minh server. Nó hữu ích ở ranh giới service mesh, control/data plane, microservices, CI/CD agents và API đối tác có yêu cầu cao.

```mermaid
flowchart LR
    W["Report worker, workload identity W"] -->|"mTLS client cert"| D["Report-data API"]
    CA["Workload CA / trust bundle"] -. "Cấp và xác minh danh tính" .-> W
    CA -. "Cấp và xác minh danh tính" .-> D
    D --> P{"Identity + action + tenant/resource?"}
    P -- "PERMIT" --> S[("Scoped report data")]
    P -- "DENY/UNKNOWN" --> X["Không trả dữ liệu"]
```

### 7.1. Điều mTLS chứng minh và không chứng minh

Khi xác minh đúng, mTLS có thể chứng minh peer sở hữu private key gắn với certificate được cấp bởi trust chain phù hợp và mang identity phù hợp. Nó **không tự chứng minh**:

- Client được phép đọc mọi object trong data service.
- Actor gốc đã đồng ý một giao dịch.
- Service có quyền Admin vì nó ở namespace `platform`.
- Workload không bị chiếm sau khi nhận certificate.
- Cert được phát theo một quy trình identity không bị cấu hình sai.
- Message bên trong request có tenant ID thật.

Cần tách **authentication của workload** khỏi **authorization theo hành động/tài nguyên**.

### 7.2. Khi xác minh client cert ở API server

Một API nhận client certificate không nên cho phép mọi cert thuộc cùng root CA thực hiện mọi hành động. Policy cần ràng buộc:

- Trust domain hoặc issuer được phép.
- Danh tính cụ thể từ SAN URI/DNS theo quy tắc hệ thống.
- Tên service/workload, namespace, môi trường.
- Operation như `report:read`, `payment:initiate`, `config:publish`.
- Tenant/job/resource và thời hạn của delegation.
- Thao tác nhạy cảm cần thêm policy hoặc user context đã xác minh.

### 7.3. Certificate riêng theo workload

Nếu `report-worker` và `billing-api` cùng dùng một client certificate/private key để tiết kiệm triển khai, một service bị chiếm có thể mạo danh service kia. Thiết kế nên cấp identity riêng, rotation riêng, key storage riêng và policy cấp phát không cho workload ít quyền tự lấy certificate của workload quyền cao.

### 7.4. CA chung cho nhiều trust domain

Một root CA chung cho staging, production, admin và user-facing services có thể làm tăng blast radius nếu issuer hoặc trust store bị cấu hình sai. Có thể dùng CA/intermediate/trust domain riêng theo môi trường và chức năng, đồng thời định nghĩa federation nếu cần liên thông. **Số lượng CA không phải KPI duy nhất**; quan trọng là phạm vi authority được ủy quyền và khả năng kiểm soát truy cập thực tế.

## 8. Ranh giới TLS termination và các hop nội bộ

Giả sử client truy cập SaaS qua CDN, ingress và backend:

```mermaid
flowchart LR
    C["Browser / mobile"] -->|"TLS #1: HTTPS public"| E["CDN / ingress TLS terminator"]
    E -->|"TLS #2: mTLS hoặc HTTPS nội bộ"| G["API gateway"]
    G -->|"TLS #3: mTLS"| B["Billing API"]
    B -->|"TLS #4 + DB auth"| D[("Database")]
    ID["Identity control plane"] -. "Phát identity có scope" .-> G
    ID -. "Phát identity có scope" .-> B
```

Tại mỗi lần TLS kết thúc:

1. **Ai thấy plaintext?** Một gateway terminate TLS có thể truy cập dữ liệu request; phải đánh giá IAM, audit, retention, plugin và log.
2. **Ai khởi tạo TLS hop tiếp theo?** Gateway cần xác minh SAN và trust anchor của backend; không chỉ bật mã hóa outbound.
3. **Danh tính nào được forward?** Header `X-User`, `X-Forwarded-*` hoặc client cert info có thể bị spoof nếu backend chấp nhận dữ liệu từ bất kỳ nguồn.
4. **Backend có được gọi trực tiếp không?** Nếu được, các kiểm tra chỉ có ở ingress sẽ bị bỏ qua.
5. **Có authz theo object không?** Một gateway đã kiểm tra TLS không chứng minh quyền đọc invoice cụ thể.
6. **Đường admin/health/metrics có khác thường không?** Đừng vô tình mở listener plaintext hoặc endpoint quản trị không xác thực.
7. **Đường fallback khi certificate lỗi là gì?** Không hạ cấp sang HTTP để hệ thống “tiếp tục chạy”.

### 8.1. TLS passthrough và TLS re-encryption

- **Passthrough:** lớp trung gian không terminate TLS ứng dụng, nhưng cần kiểm tra định tuyến, SNI, ACL và endpoint đích; không tự nhận có thể làm authorization application-level nếu không nhìn plaintext.
- **Termination + re-encryption:** từng hop tạo kênh TLS riêng, mỗi hop phải xác minh peer và quản lý credential riêng.
- **Termination + plaintext backend:** chỉ được cân nhắc theo threat model/kiểm soát bổ sung được phê duyệt; không coi là “end-to-end TLS” nếu nội dung đã đi qua plaintext.

### 8.2. Service mesh không thay policy ứng dụng

Service mesh có thể tự động cấp cert, mTLS, rotate và kiểm soát network identity. Nhưng **sidecar bị bypass**, route đến backend ngoài mesh, service account bị cấp sai hoặc policy quá rộng vẫn có thể gây rủi ro. Backend cần kiểm tra quyền dữ liệu theo thiết kế; mesh policy phải được thử bằng identity thật và trên mọi entrypoint.

## 9. Thiết kế PKI nội bộ cho giao tiếp bảo mật

Một hệ thống nội bộ có thể dùng root CA được bảo vệ kỹ, intermediate phục vụ cấp phát thường xuyên và leaf certificate ngắn hạn cho workload.

```text
Trust root: prod workload trust domain
        |
        +-- Issuing CA: payments-prod
        |       +-- Leaf: billing-api
        |       +-- Leaf: payments-gateway
        |
        +-- Issuing CA: reporting-prod
                +-- Leaf: report-worker
                +-- Leaf: report-data-api
```

**Không nhất thiết mỗi nhóm phải có root riêng**. Mô hình cụ thể phụ thuộc phạm vi tin cậy, quyền quản trị, yêu cầu chính sách, offline recovery và khả năng của nền tảng.

### 9.1. Tách quyền phát hành khỏi quyền sử dụng

Quyền của **issuer** khác quyền của **workload**. Nếu worker xử lý file không tin cậy có khả năng tạo certificate cho `admin-api`, nó có thể biến compromise cục bộ thành mạo danh dịch vụ quản trị.

Giới hạn:

- Ai được gửi CSR, với identity nào?
- Ai xác minh chủ thể của CSR (service account, node, namespace, attestation)?
- Ai được duyệt và ký SAN/EKU nào?
- Workload có thể tự khai SAN của service khác không?
- Private key của leaf được tạo và lưu ở đâu?
- Có thể phát certificate vượt environment hoặc tenant không?
- Cert nào được phép làm CA, cert nào chỉ dùng ở endpoint?
- Issuance/revocation/rotation được audit thế nào?

CSR là **yêu cầu**, không phải quyết định thẩm quyền. Hệ thống cấp phát không nên ký mọi SAN do caller tự ghi.

### 9.2. Private key và secret exposure

Đối với private key:

- Chỉ cấp cho workload thực sự dùng key, quyền file/volume và identity phù hợp.
- Tránh copy private key vào image, Git, ticket, log, tracing hoặc email.
- Ưu tiên cơ chế workload identity và khóa ngắn hạn khi nền tảng hỗ trợ.
- Với khóa CA/signing có blast radius lớn, cân nhắc bảo vệ bằng HSM/KMS và quy trình phê duyệt tách nhiệm vụ.
- Mất quyền export key không đồng nghĩa không thể lạm dụng API ký; phải giới hạn quyền dùng `Sign`.
- Khi nghi ngờ key bị lộ, thu hồi/rotate theo runbook và kiểm tra các bản sao trong logs/backups.

### 9.3. Workload certificate không thể sống mãi

Cert ngắn hạn giới hạn thời gian attacker có thể dùng private key bị lộ, nhưng tăng yêu cầu về automation và reliability. Cần:

- Gia hạn **trước** thời điểm hết hạn với khoảng đệm.
- Cập nhật cert/key an toàn, hạn chế downtime.
- Hỗ trợ server/sidecar **reload** certificate khi nền tảng cho phép.
- Xử lý clock skew và trường hợp CA/issuer tạm thời không sẵn sàng.
- Giám sát expiry, tỷ lệ lỗi TLS handshake, issuer và trust store drift.
- Không tự gia hạn bằng cách tắt verification hoặc dùng shared fallback key.

## 10. Python client HTTPS: bật xác minh, không viết lại TLS

**Ví dụ an toàn về ý định**, sử dụng TLS stack của Python. Đây là mã hướng dẫn, không phải lời khuyên chạy lên production mà không có kiểm thử/cấu hình cụ thể.

```python
import http.client
import ssl


def fetch_health(
    hostname: str,
    *,
    ca_bundle_path: str,
    client_cert_path: str | None = None,
    client_key_path: str | None = None,
) -> tuple[int, bytes]:
    # hostname và CA bundle phải được chọn từ cấu hình tin cậy,
    # không nhận tuỳ ý từ query param của user.
    context = ssl.create_default_context(
        purpose=ssl.Purpose.SERVER_AUTH,
        cafile=ca_bundle_path,
    )
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True

    # Chỉ tải client credential nếu endpoint yêu cầu mTLS.
    if (client_cert_path is None) != (client_key_path is None):
        raise ValueError("Both client cert and key are required")
    if client_cert_path is not None:
        context.load_cert_chain(
            certfile=client_cert_path,
            keyfile=client_key_path,
        )

    connection = http.client.HTTPSConnection(
        host=hostname,
        port=443,
        context=context,
        timeout=5,
    )
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        return response.status, response.read(65536)
    finally:
        connection.close()


# Minh họa interface, không tự gọi mạng:
# fetch_health(
#     "billing.internal.example",
#     ca_bundle_path="/etc/app/trust/billing-ca.pem",
#     client_cert_path="/etc/app/tls/client.crt",
#     client_key_path="/etc/app/tls/client.key",
# )
```

### 10.1. Vì sao ví dụ này không dùng `verify=False`?

- `ssl.create_default_context()` dùng thiết lập xác minh hợp lý do TLS stack cung cấp.
- `cafile` là trust bundle **đã được cấp qua kênh tin cậy**, không tải từ response đang cần xác minh.
- `check_hostname=True` đối chiếu tên đích với certificate của server.
- `CERT_REQUIRED` yêu cầu certificate hợp lệ ở client server-auth context.
- `minimum_version` đặt mức tối thiểu theo chính sách; cấu hình sản xuất nên cân nhắc TLS 1.3 khi tương thích và được phê duyệt.
- Với mTLS, `load_cert_chain` cho phép client trình diện danh tính của mình **tới đích yêu cầu**; không gửi private key qua HTTP.
- `hostname` đến từ cấu hình đáng tin; nếu lấy từ user tùy ý, còn có rủi ro SSRF/redirect và gửi credential tới sai service.
- Client TLS vẫn phải có **HTTP-level authentication/authorization** và xử lý response/status phù hợp.

**Giới hạn:** Code này không tự ràng buộc `hostname` vào allowlist, không xử lý retry/idempotency, không thực thi policy nghiệp vụ, không đo lường revocation, không xác minh một identity URI tùy biến hay triển khai certificate reload. Các trách nhiệm đó thuộc thiết kế hệ thống cụ thể.

### 10.2. Phản ví dụ: TLS được bật nhưng không xác thực peer

```python
# PHẢN VÍ DỤ — KHÔNG dùng cho giao tiếp có credential.
import ssl

bad_context = ssl._create_unverified_context()
# Hoặc tùy thư viện: verify=False, check_hostname=False.
```

Một kênh có thể **được mã hóa tới máy do attacker kiểm soát** nếu việc kiểm tra certificate bị bỏ qua. “Chỉ trong mạng nội bộ” hoặc “chỉ để debug” không làm kiểu fallback này trở nên an toàn trong production.

### 10.3. Khi thiết bị dùng cert tự ký

Đúng hướng: cài **trust anchor hoặc public key tương ứng** qua quy trình bootstrap bảo vệ và xác minh đúng identity. Không dùng `CERT_NONE` để “chấp nhận self-signed”, bởi như vậy client cũng chấp nhận certificate giả từ attacker.

## 11. Python server mTLS: certificate hợp lệ còn phải đúng workload

Ví dụ cấu hình TLS server yêu cầu client certificate:

```python
import ssl


def make_mtls_server_context(
    server_cert: str,
    server_key: str,
    client_ca_bundle: str,
) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(
        certfile=server_cert, keyfile=server_key
    )
    context.load_verify_locations(cafile=client_ca_bundle)
    context.verify_mode = ssl.CERT_REQUIRED
    return context
```

Server còn cần **sử dụng context đó trong TLS listener** và xác minh danh tính client sau handshake thành công, trước khi xử lý request có dữ liệu nhạy cảm. Chỉ tạo object `SSLContext` không chứng minh mọi listener đều yêu cầu mTLS.

### 11.1. Kiểm tra identity từ SAN đã được TLS xác minh

Ví dụ giả định certificate workload dùng **một URI SAN được cấp có thẩm quyền**. Hàm dưới đây là **authorization bổ sung sau khi TLS stack đã xác minh chain, usage và certificate**:

```python
def authorize_verified_workload(
    verified_peer_cert: dict,
    *,
    allowed_uris: frozenset[str],
) -> str:
    # verified_peer_cert phải lấy từ phiên TLS đã xác thực,
    # KHÔNG được deserialize từ JSON/header do client gửi.
    entries = verified_peer_cert.get("subjectAltName", ())
    uris = [
        value
        for san_type, value in entries
        if san_type == "URI"
    ]
    if len(uris) != 1:
        raise PermissionError("Missing or ambiguous workload identity")
    identity = uris[0]
    if identity not in allowed_uris:
        raise PermissionError("Workload is not authorized")
    return identity
```

**Vì sao kiểm tra chính xác URI SAN?** Một workload `report-worker` không được mạo danh `admin-api` chỉ vì cùng CA phát hành. Tuy nhiên, mô hình production còn cần xác định **trust domain**, issuer, SAN rules và liên hệ workload–certificate. Ở một số deployment, identity không chỉ dựa vào URI SAN hoặc dùng framework đã chuẩn hóa SPIFFE; phải dùng policy tương ứng chứ không sao chép hàm này mù quáng.

**Quan trọng:** `verified_peer_cert` là dữ liệu lấy từ **kết quả handshake đã được TLS stack xác minh**. Nếu caller có thể tự truyền một dict chứa URI `admin`, hàm này không phải cơ chế authentication. Không thay xác minh chain bằng so chuỗi SAN.

### 11.2. Unit test âm cho policy identity, không phải test mật mã

```python
def test_authorized_workload_identity():
    peer = {
        "subjectAltName": (
            ("URI", "spiffe://prod.example/ns/reporting/sa/report-worker"),
        )
    }
    allowed = frozenset({
        "spiffe://prod.example/ns/reporting/sa/report-worker",
    })
    assert authorize_verified_workload(
        peer, allowed_uris=allowed
    ) == "spiffe://prod.example/ns/reporting/sa/report-worker"


def test_wrong_workload_cannot_reuse_same_ca():
    peer = {
        "subjectAltName": (
            ("URI", "spiffe://prod.example/ns/admin/sa/admin-api"),
        )
    }
    allowed = frozenset({
        "spiffe://prod.example/ns/reporting/sa/report-worker",
    })
    try:
        authorize_verified_workload(peer, allowed_uris=allowed)
        assert False, "Unauthorized identity was accepted"
    except PermissionError:
        pass


def test_missing_or_multiple_uri_sans_are_rejected():
    allowed = frozenset({
        "spiffe://prod.example/ns/reporting/sa/report-worker",
    })
    for peer in (
        {"subjectAltName": ()},
        {
            "subjectAltName": (
                ("URI", "spiffe://prod.example/ns/reporting/sa/report-worker"),
                ("URI", "spiffe://prod.example/ns/admin/sa/admin-api"),
            )
        },
    ):
        try:
            authorize_verified_workload(peer, allowed_uris=allowed)
            assert False, "Ambiguous identity was accepted"
        except PermissionError:
            pass
```

Các test trên chỉ minh họa policy so **identity đã xác minh**. Chúng không chứng minh TLS thực tế đã xác minh trust anchor, SAN/EKU, certificate expiration hay bảo vệ private key. Muốn kiểm chứng điều đó cần **integration tests với server/client certificate thật trong môi trường kiểm soát**.

### 11.3. Phân quyền theo hành động vẫn phải riêng

Ngay cả khi `authorize_verified_workload` cho phép `report-worker` kết nối tới data API, backend vẫn phải kiểm tra `action=report:read`, tenant và report ID theo job/grant có thẩm quyền. Một URI SAN chính xác không cấp quyền sử dụng mọi dữ liệu.

## 12. Thực hành kiểm tra certificate bằng công cụ phổ biến

Những lệnh sau là **ví dụ tham khảo**, không phải kết quả đã chạy. Chỉ dùng trên endpoint hoặc tệp được phép kiểm tra; thay hostname/file path theo hệ thống thật.

### 12.1. Xem thông tin certificate từ file

```sh
openssl x509 -in server.crt -noout -text
```

Khi đọc, tập trung vào SAN, Subject/Issuer, validity, Basic Constraints, Key Usage/EKU, thuật toán và serial. **Đọc file cert không cho biết private key an toàn hay endpoint runtime đang dùng chính cert đó.**

### 12.2. Kiểm tra chuỗi với trust store dự kiến

```sh
openssl verify \
  -CAfile trusted-roots.pem \
  -untrusted intermediate-chain.pem \
  -purpose sslserver \
  -verify_hostname api.example.test \
  server.crt
```

`trusted-roots.pem` phải chứa root/anchor **đã xác minh độc lập**, không phải root do peer tự gửi và chưa review. Hành vi chi tiết của lệnh/flag có thể khác theo phiên bản OpenSSL và cách xử lý trust anchor. Kiểm tra chain bằng lệnh không thay kiểm thử TLS handshake qua thư viện ứng dụng thực tế.

### 12.3. Kiểm tra HTTPS server qua mạng

```sh
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile trusted-roots.pem \
  -showcerts
```

`-servername` gửi SNI; `-verify_hostname` yêu cầu so khớp hostname. Lệnh cần diễn giải **mã kết quả xác minh, version TLS và chain**; `CONNECTED` đơn thuần không chứng minh certificate hợp lệ.

Lệnh minh họa chỉ kiểm tra **một endpoint** và ở thời điểm cụ thể. Khi có ingress/CDN/LB, kiểm tra đúng host và port theo từng trust boundary.

### 12.4. Đối với mTLS

Khi được ủy quyền và có client certificate **test** riêng:

```sh
openssl s_client \
  -connect report-data.internal.example:443 \
  -servername report-data.internal.example \
  -verify_hostname report-data.internal.example \
  -verify_return_error \
  -CAfile trusted-server-roots.pem \
  -cert test-client.crt \
  -key test-client.key
```

Đừng đưa private key test hoặc production vào terminal history, log hay artifact ngoài phạm vi. Nếu công cụ nào in secret, cần xử lý phù hợp. Không dùng key của service admin chỉ để chứng minh một endpoint có hỗ trợ mTLS.

## 13. Kubernetes và certificate: tách vận hành secret khỏi quyền phát hành

Kubernetes có thể mount certificate/key từ Secret hoặc từ hệ thống cấp workload identity. Một Ingress HTTPS có thể tham chiếu TLS Secret:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: billing-public
  namespace: billing
spec:
  ingressClassName: nginx
  tls:
    - hosts:
        - billing.example.test
      secretName: billing-server-tls
  rules:
    - host: billing.example.test
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: billing-api
                port:
                  number: 8080
```

**Đây là cấu hình minh họa**; `ingressClassName`, TLS termination, Secret reload và cách bảo vệ upstream phụ thuộc controller.

### 13.1. Những câu hỏi bắt buộc sau khi có Ingress TLS

- `billing-server-tls` được tạo/renew bằng issuer nào? SAN có khớp `billing.example.test` không?
- Ai được đọc/thay Secret, create Pod để mount Secret hoặc sửa Ingress?
- Ingress controller có dùng certificate mới khi rotation không?
- Từ ingress tới backend port 8080 có **plaintext** không? Có mTLS/HTTPS cho hop này không?
- API backend có thể được gọi ngoài ingress? Nếu có, authorization ở backend thế nào?
- `X-Forwarded-*` và identity headers có bị client giả mạo không?
- NetworkPolicy, admission, IAM và service account có ngăn một Pod khác chiếm trust bundle/private key không?

### 13.2. Kubernetes Secret và certificate manager

Kubernetes Secret thường chứa dữ liệu biểu diễn dạng **Base64**, không phải một hình thức mã hóa bí mật. Quyền đọc Secret còn phụ thuộc RBAC, quyền tạo Pod/mount, node/container và chính sách nền tảng. Bật encryption at rest khi cần cũng **không thay** kiểm soát quyền truy cập runtime.

Các controller tự động phát hành/rotate cert giúp giảm thao tác thủ công, nhưng phải giới hạn quyền:

- Namespace/service nào được yêu cầu certificate?
- Có thể tự yêu cầu SAN của workload khác không?
- Issuer nào được dùng cho staging/production?
- Có ai tự tạo `ClusterIssuer` hoặc chỉnh CA trust store được không?
- Nếu issuer bị lỗi, ứng dụng có tắt TLS verification hay tiếp tục theo lifetime đã định?

**Tự động hóa issuance là một control plane có quyền cao**; nó phải được bảo vệ khỏi input không tin cậy từ workload.

## 14. Kiểm soát nguồn phát hành và trust anchor cho SaaS nhiều tenant

Một SaaS phục vụ nhiều tenant có thể kết nối API của nhiều đối tác qua TLS. Nếu team thêm **CA do đối tác gửi** vào trust store toàn hệ thống, mọi dịch vụ dùng chung store có thể tin root đó, làm tăng bề mặt tấn công.

Thay vì tin rộng:

1. Xác định endpoint/partner nào cần trust riêng.
2. Xác minh CA/trust bundle của đối tác bằng kênh có thẩm quyền **ngoài kết nối đang thiết lập**.
3. Giới hạn trust store cho đúng client/adapter cần liên lạc đối tác.
4. Bảo đảm hostname/SAN và chính sách redirect/allowlist vẫn được xác minh.
5. Không dùng certificate đối tác để xác thực internal admin API.
6. Quản lý rotation/expiry/compromise của CA đối tác riêng với CA dịch vụ nội bộ.
7. Ghi ADR về mức chia sẻ trust domain chấp nhận được.

### 14.1. Per-tenant certificates

Nếu mỗi tenant có custom domain hoặc mTLS đối tác, có thể cần cert/identity riêng theo tenant. Điều này giảm một số rủi ro dùng chung key/identity nhưng tăng công việc issuance, renewal, SNI mapping và revocation. Đừng để tenant A tự yêu cầu certificate với SAN thuộc tenant B chỉ vì cung cấp tên miền trong API.

### 14.2. TLS đảm bảo đúng domain, không đảm bảo nội dung đối tác đáng tin

Một kết nối tới endpoint đối tác có certificate hợp lệ vẫn có thể trả JSON độc hại hoặc dữ liệu lỗi. Cần validate schema, kích thước, định dạng, quy tắc nghiệp vụ và chống SSRF/deserialization. **Secure communication không thay input validation.**

## 15. Vòng đời certificate: từ phát hành đến ngừng tin

Một certificate có vòng đời tương ứng với sự thay đổi của identity và quyền.

```mermaid
flowchart LR
    A["Identity/CSR được xác minh"] --> B["Issuer phê duyệt SAN/EKU/scope"]
    B --> C["Cấp leaf cert có hạn"]
    C --> D["Triển khai và xác minh trust"]
    D --> E["Theo dõi handshake + expiry"]
    E --> F{"Gia hạn / rotate / revoke?"}
    F -- "Gia hạn" --> B
    F -- "Revoke" --> R["Chặn sử dụng theo policy, thu hồi key/identity"]
    F -- "Tiếp tục" --> E
    R --> G["Audit, incident response, kiểm thử lại"]
```

### 15.1. Cấp phát

Issuer cần xác minh caller có quyền yêu cầu identity (DNS/SAN/URI) được khai báo. Một CSR có thể chứa tên do client tự chọn; **issuer phải kiểm tra tên đó**, không ký tùy ý vì request đã qua TLS.

### 15.2. Triển khai

Private key phải được giữ trong phạm vi server/workload dùng nó. Nếu copy một private key phục vụ nhiều domain/app không cần thiết, compromise một bên ảnh hưởng nhiều endpoint. Cân nhắc key storage, filesystem permissions, secret injection, HSM/KMS khi phù hợp.

### 15.3. Gia hạn

Cần tự động hóa trước hạn, có buffer cho lệch giờ/CA outage, hỗ trợ đổi key và reload có kiểm thử. Không chỉ thay file cert trên disk rồi cho rằng listener đã dùng cert mới. Phải xác minh certificate runtime qua handshake.

### 15.4. Thu hồi

Khi key bị lộ, service bị ngừng, tenant mất quyền hoặc issuer bị chiếm, cần có chính sách thu hồi và phát hành lại. **Certificate expiration không đủ** nếu key còn hạn dài mà đã bị lộ.

### 15.5. Kiểm tra dư âm credential

Một certificate client đã bị thu hồi ở control plane có thể vẫn tồn tại trong Pod memory, session cache hoặc bản sao backup. Cần kiểm tra **độ trễ từ lúc thu hồi đến lúc mọi verifier từ chối** theo threat model.

## 16. Rotation trust anchor: làm sao đổi root mà không tắt TLS?

**Thay leaf certificate** và **thay CA root/trust anchor** có phạm vi khác nhau.

- Thay leaf có thể giữ nguyên CA/trust anchor; client vẫn xác minh chain như trước.
- Thay intermediate có thể yêu cầu phân phối chain/trust bundle và kiểm tra path building.
- Thay root có thể khiến **mọi client chưa cập nhật anchor** không thể kết nối.
- Nếu root bị chiếm, tiếp tục tin root đó trong thời gian chuyển tiếp có thể bị attacker lợi dụng.

### 16.1. Rotation bình thường: có overlap có kiểm soát

Ví dụ từ `Root-A` sang `Root-B` khi A **chưa** bị chiếm:

1. Phê duyệt kế hoạch, backup/recovery, phân quyền issuer mới và phạm vi trust domain.
2. Phân phối `Root-B` tới client **qua kênh cập nhật trust store đã có thẩm quyền**.
3. Cho một giai đoạn overlap A/B có hạn, quan sát client/agent offline.
4. Phát leaf/intermediate mới dưới B theo policy, kiểm tra handshake và identity thực.
5. Xác định node còn tin A, xử lý khả năng cập nhật offline.
6. Rút A khỏi trust store/issuer theo lịch, thu hồi quyền ký, cảnh báo mọi phiên bản cũ.
7. Test rollback **có kiểm soát** mà không tự thêm root bất kỳ hoặc hạ cấp verification.

Không phải mọi client hay thiết bị đều hỗ trợ đồng thời hai anchor; rollout phải tính tới đặc tính triển khai.

### 16.2. Root bị chiếm: overlap có thể nguy hiểm

Nếu private key của A đã bị lộ, giai đoạn “tin cả A và B” có thể cho attacker tiếp tục phát certificate hợp lệ dưới A. Cần một đường **recovery độc lập hoặc root dự phòng bảo vệ trước**, xử lý danh sách tin cậy, phiên bản trust bundle và thời gian thu hồi. Không tự cài B chỉ vì bundle được **B tự ký** rồi phát qua kênh chưa tin.

### 16.3. Những node offline lâu

Thiết bị không nhận cập nhật A→B có thể mất kết nối vĩnh viễn sau khi A bị loại bỏ. Thiết kế rotation cần định nghĩa chế độ nâng cấp offline, thời hạn hỗ trợ agent cũ và phương án khôi phục có xác thực. Không tạo một endpoint “bootstrap-any-CA” vô điều kiện.

### 16.4. State chống rollback

Nếu trust bundle được version hóa và ký, cần kiểm tra chống replay/rollback. Một gói cũ từng hợp lệ nhưng chứa Root-A có thể được attacker phát lại để khôi phục niềm tin vào CA đã bị loại.

**Revision/epoch cần được bảo vệ** và tồn tại qua restart/failover theo khả năng nền tảng. Rollback an toàn có thể phát một **bản bundle mới có revision tăng** với nội dung đã được phê duyệt, không giảm số revision tùy tiện.

## 17. Revocation, trạng thái offline và short-lived certificates

Các cơ chế thu hồi certificate phổ biến có thể gồm **CRL**, **OCSP**, OCSP stapling hoặc hệ thống identity nội bộ dùng certificate rất ngắn hạn và tái phát thường xuyên. Chúng có đặc tính khác nhau về độ mới, tính sẵn sàng và khả năng thực thi.

| Cơ chế | Lợi ích | Giới hạn cần đánh giá |
|---|---|---|
| Certificate hết hạn ngắn | Giảm cửa sổ lộ key nếu không thể gia hạn | Không thu hồi tức thời trong thời gian còn hạn |
| CRL | Có danh sách certificate bị thu hồi theo issuer | Độ trễ phát hành/tải, cache, quy mô và xử lý offline |
| OCSP | Truy vấn trạng thái của cert theo cơ chế phù hợp | Chính sách fail-open/fail-closed, latency, privacy, availability |
| OCSP stapling | Server có thể đưa response status cho client | Hỗ trợ/độ mới và hành vi client không đồng nhất |
| Workload identity rotation + policy | Có thể đổi identity/cert nhanh trong nội bộ | Phụ thuộc control plane, issuer, bundle propagation |
| Trust anchor removal | Loại cả miền issuer khỏi tập tin cậy | Blast radius lớn; client offline, rollback và recovery |

**Không có một cơ chế áp dụng giống nhau cho mọi client và CA.** Phải nêu rõ **SLA thu hồi** theo mức rủi ro. Với internal service quyền cao, có thể cần cert ngắn hạn + kiểm tra issuer/policy/authorization online trong những thao tác nhạy cảm, không chỉ đợi cert hết hạn.

### 17.1. Certificate Transparency là gì trong bối cảnh này?

Với HTTPS public, **Certificate Transparency (CT)** giúp phát hiện/giám sát việc phát hành certificate trong hệ sinh thái được hỗ trợ. CT **không tự thay** chain validation, hostname verification hoặc authorization theo đối tượng. PKI nội bộ không mặc nhiên sử dụng CT công khai theo cùng cơ chế.

### 17.2. Khi revocation service bị lỗi

Không nên viết một quy tắc chung rằng “mọi OCSP timeout phải cho phép” hoặc “mọi dịch vụ đều phải ngừng hoàn toàn”. Chính sách phụ thuộc mức bảo đảm, giao thức, client capabilities, thời hạn cert và độ nhạy thao tác. **Không được để ứng dụng tự bỏ mọi xác minh** khi không lấy được trạng thái revocation.

## 18. Phản mẫu certificate và trust anchor

| Phản mẫu | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| `verify=False` trong HTTP client | Không xác thực peer, MITM vẫn có thể nhận secret | Dùng TLS verification với CA/trust đúng |
| `check_hostname=False` | Cert cho hostname khác có thể bị chấp nhận | Xác minh SAN đối với endpoint đích |
| Tải `root.pem` từ peer rồi thêm trust | Cho nguồn chưa tin tự cấp niềm tin | Bootstrap anchor độc lập có phê duyệt |
| Trust mọi cert tự ký | “Tự ký” không chứng minh chủ sở hữu | Chỉ tin anchor đã được phân phối an toàn |
| ClientCert signed by CA → admin | Nhầm authentication với authorization | Ràng buộc identity + action/resource |
| Dùng cert staging trong production | Mở trust domain sai môi trường | Tách CA/issuer/policy và kiểm thử cross-env |
| Cert SAN wildcard quá rộng | Mất key ảnh hưởng nhiều hostname | Giảm chia sẻ key, cấp theo service/domain |
| Không giới hạn quyền issuer | Workload yêu cầu SAN của admin | Validation CSR và issuer policy |
| Dùng root CA private key trực tiếp trên mọi Pod | Compromise Pod có thể giả cert toàn domain | Root bảo vệ kỹ, leaf riêng và intermediate khi cần |
| Chỉ bật HTTPS ở public ingress | Backend hop vẫn plaintext/bypass | Xác định từng hop và xác minh peer |
| Sidecar mTLS nhưng direct backend mở | Caller bypass policy ở ingress | Network/IAM và backend authorization |
| Coi `X-Forwarded-Client-Cert` do client gửi là sự thật | Giả danh client identity | Gateway strip/ghi header có nguồn xác minh, backend trust đúng boundary |
| Cert hết hạn → fallback HTTP | Lộ credential và cho MITM | Fail secure, sửa renewal/issuer/trust |
| Bỏ mTLS lúc policy service lỗi | Outage tạo đường bypass | Giữ policy đã xác minh trong hạn hoặc từ chối |
| Một trust store công khai cho signing control config | Quá nhiều issuer có thể bị tin cho config | Anchor riêng theo purpose |
| Redirect chuyển Authorization header tùy ý | Lộ bearer tới domain khác | Giới hạn redirect, host và credential forwarding |

### 18.1. “Private network” không thay certificate validation

VPC, namespace, private DNS hoặc firewall giúp giảm khả năng truy cập nhưng không chứng minh endpoint không bị giả mạo hoặc Pod khác không nằm trong mạng. Một máy bị xâm nhập nội bộ có thể tấn công ngang. **mTLS + service identity + authorization** bổ sung các lớp mà network isolation không giải quyết một mình.

### 18.2. “Certificate hợp lệ” không cho phép bỏ validate input

TLS có thể xác thực đúng service đối tác; payload có thể vẫn độc hại. Cần giới hạn request size, schema, dữ liệu và action. Một máy chủ hợp lệ bị chiếm quyền vẫn có thể gửi dữ liệu giả hoặc lệnh ngoài quyền.

### 18.3. HSTS không khắc phục xác minh certificate bị tắt

HSTS giúp browser ưu tiên HTTPS cho host đã được áp dụng theo cơ chế phù hợp, nhưng không sửa lỗi backend client `verify=False`, không tạo authorization và không tự mã hóa các hop nội bộ. Chỉ áp dụng HSTS/subdomain preload sau khi đánh giá vận hành và quản lý certificate.

## 19. Failure mode và lựa chọn fail secure

| Sự cố | Phản ứng nguy hiểm | Phản ứng an toàn |
|---|---|---|
| Server cert không khớp hostname | `check_hostname=False` | Từ chối, sửa SAN/endpoint config |
| CA không có trong trust store | Tự tải root từ peer | Kiểm chứng/phân phối anchor qua kênh tin cậy |
| Chain thiếu intermediate | Bỏ chain verification | Sửa chain server, kiểm thử client thực |
| Cert hết hạn | Cho HTTP hoặc cert lỗi “tạm thời” | Rotate/renew, xác minh trước khi mở |
| Client mTLS cert bị thu hồi | Tiếp tục cho admin action | Áp dụng revoke SLA/policy, kiểm tra role |
| Issuing CA outage | Tạo shared cert/key vĩnh viễn | Dùng cert còn hợp lệ trong hạn, phục hồi CA |
| Trust store rollout một phần | Mở `trust all` cho node cũ | Chuyển đổi có kiểm soát, xử lý node offline |
| Proxy TLS lỗi | Gửi user token qua backend plaintext | Không hạ cấp không phê duyệt |
| STS/PDP lỗi sau mTLS | Coi connection là PERMIT | Không làm tác vụ nhạy cảm thiếu quyết định quyền |
| Clock sai | Bỏ thời hạn cert vô hạn | Sửa time source hoặc chế độ recovery đã thiết kế |
| Cert reload thất bại | Cho service dùng file/key không xác minh | Giữ cert còn hợp lệ theo chính sách, cảnh báo |
| Root CA bị lộ | Tiếp tục trust root cũ vô hạn | Recovery anchor độc lập, revoke và thay trust bundle |
| Certificate pin lỗi | Gỡ mọi pin/tắt TLS verification | Rotation pin/anchor có kiểm soát |
| 0-RTT replay | Lệnh tài chính bị thực thi lặp | Chặn early data với operation không idempotent |

**Fail secure** không nhất thiết là tắt mọi tài nguyên public khi một CA không hoạt động. Một kênh đã xác lập hợp lệ có thể tiếp tục trong giới hạn được thiết kế; nhưng không được biến lỗi xác minh hoặc thiếu quyền thành mặc định `allow`.

## 20. Ma trận kiểm thử SC01–SC28

| ID | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| SC01 | Client HTTPS gọi đúng host với chain hợp lệ | Xác minh peer thành công, rồi kiểm tra quyền ứng dụng |
| SC02 | Server certificate tự ký không nằm trong trust store | Bị từ chối |
| SC03 | Server gửi root CA tự tạo trong handshake | Root không tự trở thành anchor |
| SC04 | Certificate đúng chain nhưng sai DNS SAN | Kết nối tới hostname dự kiến bị từ chối |
| SC05 | Certificate hết hạn hoặc chưa đến `notBefore` | Bị từ chối theo policy thời gian |
| SC06 | Thiếu intermediate hoặc chain không thể xây | Không âm thầm tắt verification |
| SC07 | Leaf không đủ usage/EKU cho server TLS | Từ chối mục đích không hợp lệ |
| SC08 | Intermediate thiếu CA constraints hoặc cấp ngoài scope | Path validation từ chối |
| SC09 | Client kết nối theo IP nhưng cert chỉ có DNS SAN | Từ chối name mismatch theo chính sách |
| SC10 | Client bị cấu hình `verify=False` trong release | Build/review test phát hiện và chặn |
| SC11 | Client bị cấu hình `check_hostname=False` | Security configuration test chặn |
| SC12 | Kết nối đổi SNI/hostname hoặc redirect sang domain khác | Không gửi credential tới peer ngoài policy |
| SC13 | Client có mTLS cert hợp lệ nhưng sai workload URI | Resource server từ chối |
| SC14 | Client workload đúng identity nhưng thiếu action/resource | DENY, không side effect |
| SC15 | Pod không được phép tự yêu cầu SAN của `admin-api` | Issuer policy từ chối CSR |
| SC16 | Worker ít quyền thử đọc private key CA hoặc cert của service khác | RBAC/IAM/storage policy từ chối |
| SC17 | Cert staging được dùng tại API production | Không chấp nhận sai trust domain |
| SC18 | Public ingress dùng TLS nhưng backend hop plaintext | Review/runtime evidence phát hiện, xử lý theo threat model |
| SC19 | Gọi backend trực tiếp bỏ gateway mTLS | Network/backend authorization vẫn bảo vệ |
| SC20 | Client gửi header `X-Forwarded-Client-Cert` giả | Không tự biến thành mTLS peer identity |
| SC21 | CA phát leaf cert mới khi service đã rotate | Client có trust bundle đúng và kiểm tra identity |
| SC22 | Root A→B rollout còn node offline | Có lộ trình hỗ trợ/khôi phục không cần `trust all` |
| SC23 | Phát lại trust bundle cũ chứa root đã loại bỏ | Anti-rollback/policy chặn |
| SC24 | Private key root/intermediate bị lộ | Thử quy trình revoke/anchor recovery theo môi trường test |
| SC25 | Không truy cập được nguồn revocation | Thực hiện chính sách độ mới/failure đã định |
| SC26 | TLS 1.3 0-RTT với thao tác có side effect | Không thực thi trái chính sách replay |
| SC27 | Cert hợp lệ nhưng token hoặc object thuộc tenant khác | API/DB vẫn chặn truy cập chéo tenant |
| SC28 | Rollback sau lỗi cert/ingress/mesh | Không để lại `verify=False`, plaintext listener hoặc quyền IAM thừa |

### 20.1. Những điều cần quan sát trong mỗi test

1. **Trust anchor:** client thực sự đọc từ nguồn nào? Có bị thay bởi response/server/environment không?
2. **Handshake:** TLS version, certificate chain, SAN/identity, EKU và thời điểm.
3. **Authorization:** workload/user action, tenant và resource có được kiểm tra không?
4. **Dữ liệu:** credential, payload, object có bị gửi ra ngoài trước khi TLS xác minh xong không?
5. **Side effect:** DB, queue, storage, IAM và audit có thay đổi sau request bị từ chối không?
6. **Runtime identity:** role/pod/service account hiện hành có quyền ngoài dự kiến không?
7. **Lifecycle:** qua restart, failover, renewal và CA rollover có xuất hiện kết nối bỏ xác minh không?
8. **Bằng chứng:** thu thập log đã redacted, cert metadata, policy version và test result; không ghi private key.

**Một lệnh `openssl s_client` trả “CONNECTED” không tương đương test PASSED.** Cần kiểm tra `Verify return code`, hostname, trust anchor cụ thể và logic API phía sau.

### 20.2. Mẫu lưu bằng chứng

```text
TEST_ID: SC13
ENVIRONMENT: staging cô lập, dữ liệu tổng hợp
ACTOR: workload có client certificate test hợp lệ
TARGET: report-data API / report-42 của tenant-a
CERT_CHAIN: CA test hợp lệ; URI SAN thuộc workload không được cấp phép
EXPECTED: TLS identity có thể xác minh nhưng API authorization DENY
OBSERVED: <điền sau kiểm thử>
TLS_EVIDENCE: <cert SAN/EKU/trust bundle đã được lọc thông tin nhạy cảm>
AUTHZ_EVIDENCE: <policy decision, actor/action/resource>
SIDE_EFFECT: <DB/queue/storage/audit không thay trái phép>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Không kết luận PASS khi chưa chạy. Các thử nghiệm CA rotation, revocation, mTLS hoặc fault injection phải làm trên môi trường đã được ủy quyền và có phương án khôi phục. Không sử dụng private key production trong tài liệu kiểm thử.

## 21. Tình huống thực hành: hệ thống thanh toán và báo cáo nhiều tenant

Một nền tảng SaaS triển khai:

- Browser kết nối `https://app.example.test` qua CDN có TLS hợp lệ.
- CDN gửi **HTTP plaintext** tới API gateway trên mạng nội bộ.
- Billing API gọi Payment API bằng Python với `verify=False` vì certificate nội bộ tự ký.
- Một private CA key được đặt trong Secret mà mọi worker đều có thể mount.
- Issuer nội bộ ký mọi SAN trong CSR mà không kiểm tra service account.
- `report-worker` và `admin-api` dùng chung một client cert để “đỡ phải rotate”.
- Payment API cho phép thao tác `refund` nếu request đi qua mTLS, không kiểm tra role/transaction.
- Client xác minh signature cert nhưng không kiểm tra SAN/hostname.
- Một đối tác yêu cầu thêm root CA của họ vào **global trust store** của toàn bộ ứng dụng.
- Khi certificate hết hạn, runbook hướng dẫn “đặt `TLS_VERIFY=false` tạm thời”.
- Root CA bị rotate bằng cách gửi root mới qua cùng endpoint mà client chưa thể xác minh.
- Các ứng dụng không có test failover/rollback và không kiểm tra listener/runtime certificate sau deploy.

### 21.1. Phân tích rủi ro

| Vấn đề | Ranh giới bị phá | Hướng cải thiện |
|---|---|---|
| TLS public nhưng plaintext CDN → gateway | Giao tiếp nội bộ không còn TLS protection | Re-encrypt/mTLS theo threat model và xác minh upstream |
| `verify=False` tại Billing | Không biết đang gọi đúng Payment API | Phân phối CA đáng tin và bật hostname validation |
| CA private key dùng chung với worker | Worker bị chiếm có thể phát cert giả | CA signing role/secret riêng, issuer có policy |
| CSR cho phép mọi SAN | Caller có thể xin cert `admin-api` | Validate identity/namespace/service trước issuance |
| Worker/admin dùng chung cert | Mất identity separation | Credential riêng, quyền riêng, rotate riêng |
| mTLS ⇒ refund PERMIT | Nhầm authentication với authorization | Policy `refund` trên actor/transaction/tenant |
| Không kiểm tra hostname | Chấp nhận cert cho dịch vụ khác | SAN/hostname verification theo đích |
| Root đối tác trong global store | Tăng phạm vi tin cậy toàn hệ thống | Trust bundle per adapter/partner và approval |
| Runbook tắt xác minh | Outage thành MITM/bypass | Renewal, root rollover và recovery an toàn |
| Root mới qua nguồn chưa tin | Trust bootstrap tự tham chiếu | Cập nhật trust bundle qua kênh hiện có hoặc recovery độc lập |
| Không kiểm tra runtime | File cấu hình đúng nhưng endpoint dùng cert sai | Kiểm tra thật trên các hop và các phiên bản rollout |

### 21.2. Kiến trúc cải tiến

1. **Xác định TLS boundary** cho browser→CDN, CDN→gateway, gateway→Billing, Billing→Payment và các kết nối DB.
2. **Chia trust domain theo mục đích**: CA public cho endpoint public, workload CA/trust bundle theo môi trường và mức nhạy cảm.
3. **Xác thực đúng server** ở mọi outgoing connection: chain, SAN, usage, thời hạn và hostname.
4. **Cấp mTLS cert theo workload**; issuer chỉ ký identity mà service account được phép.
5. **Không đặt CA private key tại worker**; dùng issuer/service identity có quyền chặt và audit.
6. **Billing và Payment kiểm tra authorization** trên `refund`/transaction, không dựa riêng vào certificate.
7. **Giới hạn CA của đối tác** trong client adapter/partner trust store, không cho mọi service tin root mới.
8. **Tự động renewal và theo dõi expiry**; kiểm thử hot reload/cold start/CA outage.
9. **Có kế hoạch root rotation/compromise** gồm overlap có kiểm soát, trust bundle version, anti-rollback và thiết bị offline.
10. **Negative tests** SC01–SC28 và kiểm tra runtime cả certificate, IAM, side effects.

### 21.3. Bài tập thiết kế

**Bài tập 1 — Bản đồ chứng chỉ.** Vẽ tất cả kết nối giữa public ingress, gateway, Billing, Payment, report worker, database và đối tác. Tại mỗi hop ghi issuer, trust store, SAN, identity và nơi TLS kết thúc.

**Bài tập 2 — Phân quyền mTLS.** Viết policy cho `report-worker` chỉ được gọi `GET /reports/{id}` trên resource đã được cấp; `admin-api` có quyền khác nhưng không thể dùng cert của worker. Nêu cách test với đúng runtime identities.

**Bài tập 3 — Sự cố root CA.** Giả định một CA nội bộ bị lộ và 25% worker offline. Đề xuất lộ trình thu hồi/khôi phục không bật `trust all`, tính đến token/cert đã phát và khả năng không nhận kịp trust bundle.

**Bài tập 4 — Sai SAN.** Client kết nối `payments.internal.example`, server gửi cert của `reports.internal.example`, cùng intermediate. Giải thích vì sao chữ ký đúng vẫn phải từ chối.

**Bài tập 5 — Review một helper.** Một thư viện HTTP tự bật retry và redirect, thêm `Authorization` từ request cũ vào request mới. Nêu rủi ro gửi bearer sai domain và các kiểm thử ngăn hành vi đó.

### 21.4. Câu hỏi tự kiểm tra

**1. Self-signed certificate có an toàn không?** Có thể phù hợp khi **được thiết lập làm trust anchor qua kênh tin cậy và xác minh đúng identity**, không phải vì tự ký. Chấp nhận mọi self-signed certificate là nguy hiểm.

**2. Client thấy certificate chain hợp lệ thì có thể bỏ hostname validation?** Không. Chain xác minh issuer/path; hostname chứng minh kết nối tới **đúng đích cần gọi**.

**3. mTLS hợp lệ có thể thay object-level authorization?** Không. Certificate xác thực workload, không xác định quyền với từng invoice/payment.

**4. Private key CA nằm trong HSM có hết nguy cơ?** Không. Quyền gọi `Sign` hoặc cấp SAN trái phép vẫn có thể bị lạm dụng. Cần issuer policy và IAM.

**5. Root mới được server gửi kèm chain có tự tin được không?** Không. Anchor phải được tin **độc lập** trước khi xác minh kết nối.

**6. Cert ngắn hạn có thay revocation toàn diện?** Không tự động. Nó giới hạn thời gian tối đa của credential, nhưng trong khoảng còn hiệu lực vẫn có thể bị lạm dụng.

**7. Service mesh bật mTLS có phải toàn bộ đường dữ liệu end-to-end TLS?** Không chắc. Cần kiểm tra điểm terminate, đường bypass, egress, backend và service-specific policy.

**8. Lỗi CA renewal có thể tạm tắt TLS verification?** Không nên. Phải có runbook recovery bảo vệ ranh giới; không mở quyền trong lỗi xác minh.

## 22. Architecture Decision Record (ADR) mẫu

> **ADR-SEC-COMM-004 — Certificate và trust anchor cho secure communication**
>
> **Bối cảnh:** Nền tảng SaaS nhiều tenant có HTTPS public, mTLS nội bộ và API đối tác. Certificate/CA được quản lý rời rạc; một số client dùng `verify=False`, quyền issuer rộng và có đường nội bộ plaintext.
>
> **Mục tiêu:** Mọi kênh chứa credential hoặc dữ liệu nhạy cảm được bảo vệ theo từng hop; peer identity được xác minh tới trust anchor có thẩm quyền, đúng SAN/usage/tenant môi trường; mất cert/CA không tạo bypass.
>
> **Phương án:** (A) Chỉ HTTPS ngoài, trust mọi cert nội bộ; (B) TLS/mTLS theo boundary, trust store có scope, issuance có identity policy, lifecycle tự động; (C) Tách CA/hạ tầng theo miền rủi ro cao trên nền B.
>
> **Quyết định:** Dùng B làm nền và C khi blast radius yêu cầu. Client dùng TLS stack đáng tin, kiểm tra chain, hostname/identity và purpose. mTLS xác thực workload; authorization trên action/resource được thực hiện riêng tại API/data service.
>
> **Trust bootstrap:** Root/CA của public HTTPS theo OS/platform; internal CA/trust bundle theo kênh cấp phát đã được xác minh. Không thêm root được peer gửi và không dùng global trust store cho mọi partner tùy ý.
>
> **Vòng đời:** Tách private key CA/leaf, issuer/role theo môi trường và service, automatic renewal, monitoring expiry và runbook revoke/rotation/compromise; cập nhật trust bundle có version và recovery.
>
> **Chế độ lỗi:** Không `verify=False`, `trust all`, hạ cấp HTTP hoặc mặc định admin khi TLS/PKI/STS/PDP lỗi. Last-known-good được xử lý theo thời hạn/chính sách đã xác định, không mở thêm quyền.
>
> **Đánh đổi:** Tăng automation PKI, IAM, giám sát, rotation và integration tests; đổi lại giảm MITM, mạo danh workload và lan truyền thiệt hại từ một CA/secret bị lộ.
>
> **Bằng chứng:** Test SC01–SC28, kiểm tra certificate runtime ở mọi hop, issuer/IAM real identities, SAN/hostname validation, mTLS authorization, lỗi renewal, root rollover, direct backend và rollback.
>
> **Rủi ro còn lại:** Compromise CA/root, quản lý trust bundle sai, lỗi TLS implementation, service bị chiếm dù có cert hợp lệ, quyền cấp chứng chỉ rộng, sidecar bypass, clock skew và revocation propagation. Có owner và lịch review.

## 23. Checklist trước khi triển khai

- [ ] Đã vẽ bản đồ **mọi TLS hop**, nơi terminate, nơi re-encrypt và những đường vẫn plaintext.
- [ ] Mỗi client biết trước hostname/service identity **đích được phép**, không nhận endpoint tùy ý từ dữ liệu không tin.
- [ ] Mỗi TLS verifier dùng **trust anchor đã được bootstrap độc lập**, không tải root từ peer chưa xác minh.
- [ ] Public HTTPS và private workload/partner trust được tách phạm vi khi có nhu cầu, không mặc định thêm mọi CA vào global store.
- [ ] Certificate chain được xác minh với chữ ký, CA constraints, usage, validity và thuật toán phù hợp theo TLS stack.
- [ ] Hostname/DNS/IP SAN được kiểm tra với đích dự kiến; Common Name không được coi là thay thế tổng quát.
- [ ] mTLS client certificate được yêu cầu ở endpoint cần thiết, và identity URI/DNS được kiểm tra cùng policy.
- [ ] Authentication TLS được tách khỏi **authorization trên action/resource/tenant**.
- [ ] Client không dùng `verify=False`, `CERT_NONE`, `trust-all` hay `check_hostname=False` trong production.
- [ ] Không hạ cấp sang HTTP khi TLS verification/CA/renewal lỗi.
- [ ] Đã kiểm tra version TLS/cipher policy và không dùng giao thức cũ thiếu an toàn.
- [ ] Với 0-RTT, operation có side effect không được thực thi trái chính sách replay.
- [ ] Ingress/CDN/sidecar không tin header danh tính do client có thể tự giả; backend chống direct-call bypass.
- [ ] Issuer xác minh CSR/SAN/namespace/service account, không cấp leaf/cert CA cho actor không có quyền.
- [ ] Private CA key không mount vào worker thường, Secret/issuer IAM được bảo vệ theo least privilege.
- [ ] Kubernetes Secret, Pod mount permissions, RBAC và node/backup được đánh giá; Base64 không được coi là encryption.
- [ ] Certificate leaf, intermediate và trust anchor có owner, purpose, scope và môi trường rõ ràng.
- [ ] Có tự động gia hạn, kiểm tra hot reload, theo dõi expiry và cảnh báo handshake failure.
- [ ] Có chính sách revocation, độ trễ chấp nhận được và xử lý khi kiểm tra trạng thái không khả dụng.
- [ ] Root rotation có quy trình phân phối trust bundle, overlap có hạn, xử lý agent offline và anti-rollback.
- [ ] Trường hợp root bị chiếm có kênh recovery độc lập; không tiếp tục tin root cũ vô hạn.
- [ ] Không dùng chung certificate/key ngoài nhu cầu giữa admin, worker, staging, production hoặc tenant nhạy cảm.
- [ ] Redirect, proxy và outbound HTTP client không chuyển tiếp credential sang hostname sai quyền.
- [ ] Negative tests xác minh wrong SAN, wrong EKU, expired cert, forged root, wrong workload identity, wrong tenant và direct backend.
- [ ] Test kiểm tra **side effect** ở DB/queue/storage và audit sau request từ chối, không chỉ TLS handshake.
- [ ] Có ADR, owner, kiểm tra runtime sau rollout/rollback và lịch review trust boundary khi thay architecture.

**Ghi nhớ:** Certificate không tạo ra niềm tin chỉ vì được ký; chữ ký phải được kiểm tra theo **chuỗi về trust anchor đã được bảo vệ**, gắn với **đúng peer identity, mục đích, thời hạn và chính sách sử dụng**. TLS bảo vệ từng đoạn giao tiếp; mTLS xác thực workload; cả hai **không thay authorization** trên dữ liệu và tác vụ. Hãy bảo vệ trust store, giới hạn quyền issuer và private key, quản lý vòng đời cert, kiểm thử các trường hợp từ chối và tuyệt đối tránh mở đường `verify=False` khi vận hành gặp sự cố. Đây là cách xây secure communication giảm bề mặt tấn công và giữ lỗi cục bộ không biến thành quyền truy cập toàn hệ thống.
