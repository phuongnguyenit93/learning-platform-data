# Mã hóa dữ liệu lưu trữ và bảo vệ kết nối tới repository

> **Chương:** Bảo mật dữ liệu  
> **Phạm vi:** Spring AI Memory Advisors — bảo vệ history của `ChatMemory`/`ChatMemoryRepository` khi lưu xuống database, khi đi qua kết nối mạng và khi được Memory Advisor nạp trở lại vào `ChatClient`. Bài học cũng xem xét `VectorStore`, media, key management, multi-tenant, retention, tính nhất quán và chi phí.  
> **Đối tượng:** Lập trình viên Java/Spring Boot đã biết cấu hình `ChatClient` và muốn đưa bộ nhớ hội thoại vào môi trường có dữ liệu cần bảo mật.

## Mục tiêu học tập

Một chatbot nội bộ có thể nhớ rằng “dịch vụ thanh toán của nhóm A dùng Redis” hoặc lưu cả câu hỏi có thông tin khách hàng. Nếu ứng dụng dùng `ChatMemoryRepository` bền vững, những message ấy có thể nằm trong JDBC/NoSQL store, backup, bản sao dự phòng và log vận hành. Nếu kết nối từ ứng dụng đến repository không xác minh chứng chỉ, kẻ tấn công trên đường truyền có thể tìm cách giả mạo máy chủ. Nếu ổ đĩa được mã hóa nhưng tài khoản database bị lộ, người có quyền truy vấn vẫn có thể đọc văn bản sau khi database giải mã.

Mục tiêu không phải chỉ bật một cờ `ssl=true`, mà là xác định **dữ liệu nào phải được bảo vệ, chống lại đối thủ nào, bằng lớp kiểm soát nào và kiểm chứng ra sao**.

Sau bài học, bạn sẽ:

1. Phân biệt mã hóa **in transit**, **at rest** và **cấp ứng dụng/trường dữ liệu**, biết giới hạn của từng lớp.
2. Cấu hình và kiểm thử kết nối TLS xác minh **CA và hostname** cho repository, không chỉ “bật TLS”.
3. Hiểu vai trò của khóa mã hóa, `keyId`, AES-GCM, nonce, AAD và KMS/secret manager.
4. Phác thảo một repository adapter mã hóa payload trước khi lưu mà vẫn tôn trọng hợp đồng `ChatMemoryRepository`.
5. Xử lý khóa luân phiên, restore backup, TTL/retention, xóa và dữ liệu ngoài repository như media, vector embedding.
6. Thiết kế ACL và ranh giới tenant để mã hóa không trở thành lớp bảo vệ duy nhất.
7. Viết kiểm thử phân biệt lỗi chứng chỉ, giả mạo ciphertext, nhầm conversation, mất key, retry, restart và yêu cầu xóa.

**Nguyên tắc xuyên suốt:** mã hóa bảo vệ **tính bí mật** và, khi dùng mã hóa có xác thực phù hợp, **tính toàn vẹn** của dữ liệu được mã hóa. Nó không tự cấp quyền truy cập, không bảo đảm dữ liệu hợp lệ về nghiệp vụ, không loại bỏ prompt injection và không làm `ChatMemoryRepository` có transaction xuyên model/provider.

## 1. Xác định dữ liệu và bề mặt tấn công trước khi chọn thuật toán

Một lời gọi có Memory Advisor có thể tạo hoặc đi qua nhiều loại dữ liệu:

```mermaid
flowchart LR
    U["User / Browser"] -->|HTTPS| A["Spring Boot API"]
    A --> C["ChatClient + Memory Advisor"]
    C --> M["ChatMemory"]
    M --> R["ChatMemoryRepository adapter"]
    R -->|TLS/mTLS| DB[("Database / NoSQL")]
    C -->|TLS| LLM["Model Provider"]
    C -->|TLS + metadata filter| V[("VectorStore")]
    A -->|TLS| O[("Object Storage: media")]
    DB --> B[("Backup / replicas")]
    V --> BV[("Vector snapshots")]
    O --> BO[("Object version / backup")]
```

| Nguồn | Dữ liệu có thể chứa | Rủi ro điển hình |
| --- | --- | --- |
| `ChatMemoryRepository` | User/assistant text, loại message, metadata và một số tham chiếu | Đọc trộm khi lộ DB, backup hoặc credential |
| `ChatMemory` trong RAM | Những message đang phục vụ request | Heap dump, crash dump, diagnostic log |
| `ChatClient` và Advisor context | Prompt, `conversationId`, history, dữ liệu tool | Log/tracing vô tình ghi bản rõ |
| `VectorStore` | Embedding, văn bản nguồn, metadata và ID | Truy xuất chéo tenant, copy văn bản nhạy cảm |
| Object storage | Ảnh, audio, tài liệu upload | Public URL, token truy cập quá rộng, backup |
| Kho transcript/audit | History đầy đủ hoặc tool events | Retention không đồng bộ, quyền đọc rộng |
| LLM/provider ngoài | Dữ liệu đã gửi để tạo phản hồi | Chính sách xử lý dữ liệu/địa điểm lưu khác database nội bộ |

**Lưu ý:** không phải mọi triển khai `MessageChatMemoryAdvisor` đều lưu mọi loại message, tool result hoặc byte media vào repository. Bạn phải quan sát dữ liệu **thực tế** đi qua `ChatMemory`, serializer, vector store, media store và telemetry. Một chính sách “mã hóa memory” chưa thể bao phủ các kho ngoài phạm vi này.

### 1.1. Bảng threat model ngắn

| Mối đe dọa | Lớp cần có | Mã hóa nào **không đủ**? |
| --- | --- | --- |
| Nghe lén mạng ứng dụng–DB | TLS và xác minh server identity | TDE chỉ bảo vệ đĩa, không bảo vệ mạng |
| Giả mạo endpoint DB | TLS có kiểm tra CA + hostname; mTLS nếu cần | “TLS nhưng trust-all certificate” |
| Mất snapshot/ổ đĩa/backup | At-rest encryption, quản lý khóa và quyền truy cập backup | Chỉ HTTPS ở tầng ứng dụng |
| Tài khoản DB bị đọc trộm | Phân quyền DB + cân nhắc field-level/app encryption | TDE không ngăn DB trả plaintext cho user đủ quyền |
| Đánh tráo dữ liệu ciphertext giữa hai conversation | AEAD + AAD ràng buộc tenant/conversation/schema | Chỉ mã hóa không xác thực hoặc dùng AAD không đầy đủ |
| User B biết `conversationId` của A | ACL tại backend + scope dữ liệu | AES/TLS không tự quyết định owner |
| App server bị chiếm quyền | Hardening, giảm đặc quyền, key access policy, phát hiện sự cố | App có thể có quyền giải mã hợp lệ |
| Prompt injection từ memory/RAG | Phân biệt dữ liệu và chỉ dẫn, tool authorization | Mã hóa dữ liệu trước/sau lưu không làm text đáng tin |

Trước khi triển khai, hãy phân loại dữ liệu (công khai, nội bộ, bí mật, dữ liệu cá nhân), các yêu cầu tuân thủ và mức độ đối thủ có thể kiểm soát. Từ đó mới xác định **cần TDE, envelope encryption, mTLS, tách tenant hay kết hợp nhiều lớp**.

## 2. Ba lớp mã hóa: in transit, at rest và cấp ứng dụng

| Lớp | Diễn ra ở đâu? | Bảo vệ khỏi | Không tự bảo vệ khỏi |
| --- | --- | --- | --- |
| **TLS in transit** | Kết nối app ↔ DB/repository, app ↔ vector, app ↔ provider | Nghe lén/sửa dữ liệu trên đường truyền, giả mạo server nếu xác minh đúng | DB admin hoặc app process hợp lệ đọc plaintext |
| **Storage encryption / TDE** | Ổ đĩa, volume, database service, backup theo thiết kế | Mất ổ đĩa, snapshot thô, một số đường tiếp cận lưu trữ ngoài DB | SQL query hợp lệ trả plaintext, quyền ứng dụng bị lạm dụng |
| **Application-level encryption / envelope** | Payload được mã hóa trước khi chuyển cho repository | Một số kịch bản DB/backup lộ nhưng app/key store chưa lộ | App đang có khóa, prompt đã giải mã, metadata không được mã hóa |

Ba lớp không loại trừ nhau. Một hệ thống quan trọng có thể dùng **TLS bắt buộc + mã hóa đĩa/backup + mã hóa payload có xác thực + ACL**.

### 2.1. Vì sao bật TDE rồi vẫn cần phân quyền?

Khi một database thực hiện TDE, dữ liệu thường được giải mã bởi database engine trong đường truy vấn bình thường. Người dùng DB có quyền `SELECT` có thể đọc plaintext. Vì vậy:

- Giảm quyền của tài khoản mà ứng dụng dùng.
- Tách tài khoản đọc/ghi và tài khoản quản trị nếu phù hợp.
- Hạn chế kết nối qua mạng riêng, firewall/network policy và TLS.
- Kiểm tra ai có quyền đọc backup, log, snapshot.
- Cân nhắc mã hóa cấp ứng dụng cho dữ liệu cần chống lại kịch bản lộ quyền đọc database.

### 2.2. TDE không có nghĩa mọi bản sao đều tự được mã hóa

Một dịch vụ database quản lý có thể mã hóa volume và snapshot tích hợp, nhưng bản export CSV, dump SQL tạo thủ công, log debug, message trong queue hoặc file tạm vẫn có thể khác. Phải kiểm tra **đường lưu nào nằm trong phạm vi cam kết** của sản phẩm database và đường nào do ứng dụng tự quản.

## 3. TLS tới repository: phải kiểm tra cả chứng chỉ và hostname

**Mục tiêu của TLS client:** xác minh rằng endpoint nhận kết nối đúng là máy chủ được tin cậy, thiết lập kênh có mã hóa và phát hiện sửa đổi trong quá trình truyền.

Chỉ bật mã hóa mà **không xác minh peer** làm mất phần quan trọng của xác thực máy chủ. Không dùng các cấu hình như `trustAll=true`, `insecureSkipVerify`, `sslmode=disable` hoặc “hostname verifier luôn trả true” để chữa lỗi chứng chỉ trên production.

### 3.1. Những thành phần bắt buộc hiểu

| Thành phần | Vai trò |
| --- | --- |
| **Server certificate** | Chứng nhận danh tính endpoint, chứa tên host phù hợp và khóa công khai |
| **CA / trust store** | Danh sách CA mà ứng dụng chấp nhận cho repository |
| **Hostname verification** | So tên host đang kết nối với SAN của chứng chỉ; ngăn dùng chứng chỉ đúng CA nhưng sai máy |
| **Client certificate** (mTLS) | Repository còn yêu cầu xác thực danh tính ứng dụng bằng certificate |
| **TLS protocol/cipher suite** | Tập phiên bản/bộ mã được phép theo khả năng runtime và chính sách |
| **Pool/reconnect** | Kết nối dài hạn có thể cần tái tạo sau xoay cert/trust store |

Mô hình kết nối:

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant DB as Repository Endpoint
    participant CA as Trust material trong App

    App->>DB: TLS ClientHello, SNI host db.internal.example
    DB-->>App: Server certificate chain
    App->>CA: Xác minh CA + thời hạn + hostname + chính sách
    alt Chứng chỉ hợp lệ
        App->>DB: Hoàn tất TLS handshake
        App->>DB: Chứng thực DB user / mTLS nếu cấu hình
        DB-->>App: Cho phép truy vấn theo quyền
    else Lỗi xác thực
        App--xDB: Từ chối kết nối, không fallback plaintext
    end
```

**Về hostname:** nếu ứng dụng kết nối qua một IP hoặc alias không nằm trong SAN của chứng chỉ, cách sửa phù hợp là cập nhật endpoint/DNS/certificate theo hệ thống tin cậy, không vô hiệu hostname verification.

### 3.2. TLS termination ở proxy

Kết nối `app → proxy` dùng TLS chưa chắc bảo đảm `proxy → database` cũng được mã hóa. Nếu có sidecar, connection proxy hoặc load balancer, vẽ ra **từng chặng**:

```text
App --(TLS 1)--> Proxy --(TLS 2 hoặc kết nối bảo vệ tương đương)--> DB
```

Ai giữ certificate/key của proxy? Ai giải mã dữ liệu trên proxy? Có yêu cầu end-to-end TLS không? Dữ liệu có đi qua subnet/host không tin cậy không? Không chỉ nhìn log “TLS enabled” của client rồi suy ra toàn tuyến đều được bảo vệ.

## 4. Ví dụ Spring Boot + PostgreSQL JDBC: verify-full

Một cấu hình JDBC PostgreSQL minh họa:

```yaml
spring:
  datasource:
    url: "jdbc:postgresql://db.internal.example:5432/chat_memory?sslmode=verify-full&sslrootcert=/etc/app/trust/db-ca.pem"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
    hikari:
      maximum-pool-size: 10
```

Đây là **ví dụ định hướng**, không phải URL và CA thật. Phương thức cung cấp root certificate và cách cấu hình trust store phụ thuộc phiên bản PostgreSQL JDBC driver, JDK và môi trường triển khai.

Với PostgreSQL JDBC:

- `sslmode=verify-full` yêu cầu kết nối bảo mật và kiểm tra cả certificate chain lẫn tên máy chủ theo hành vi driver.
- Tên `db.internal.example` phải khớp SAN chứng chỉ; CA phải được ứng dụng tin cậy.
- `sslrootcert` trỏ tới CA trust material mà tiến trình có quyền đọc nhưng không sửa tùy tiện.
- `DB_PASSWORD` phải được cung cấp từ secret injection/manager, không commit giá trị mật khẩu vào Git.
- HikariCP quản lý pool nhưng **không thay** cấu hình xác thực certificate của driver.

**Không dùng** cấu hình tương tự `sslmode=require` rồi tự coi tương đương verify-full: yêu cầu mã hóa và yêu cầu **xác minh danh tính máy chủ** là hai điều riêng cần kiểm thử trên driver thực tế.

### 4.1. Kiểm tra đường kết nối đang dùng TLS

Với tài khoản được quyền chạy lệnh SQL phù hợp, có thể kiểm tra ở PostgreSQL:

```sql
SELECT ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
```

Truy vấn này giúp quan sát TLS trên **phiên kết nối hiện tại** của PostgreSQL. Nó **không tự chứng minh** client đã kiểm tra hostname/CA. Cần có **kiểm thử âm tính**: endpoint có certificate sai tên/CA không tin cậy phải bị từ chối.

### 4.2. Những vấn đề về kết nối thường bị bỏ sót

| Vấn đề | Tác động | Cách xử lý |
| --- | --- | --- |
| Root CA thiếu | TLS handshake thất bại | Cấp đúng CA tin cậy; không trust-all |
| Certificate quá hạn | App không kết nối được | Rotation và kiểm tra cảnh báo trước hạn |
| SAN không khớp host | Hostname verification lỗi | Dùng đúng DNS/cert; không bỏ xác minh |
| Pool giữ connection cũ | Cert/secret mới chưa được áp dụng | Kế hoạch drain/recreate pool khi rotation |
| Log JDBC URL | Có thể lộ tham số nhạy cảm | Không đặt password/token trong URL; che config |
| Driver cũ | TLS defaults, hostname handling có thể khác | Kiểm thử version thực và cập nhật có kế hoạch |
| Retry handshake lỗi vô hạn | Tạo bão kết nối vào DB | Backoff có giới hạn, cảnh báo, fail closed |

Nếu triển khai database-as-a-service, cần dùng trust chain và endpoint chính thức được nhà cung cấp công bố cho môi trường đang dùng. Không lấy “CA bất kỳ tải trên Internet” làm mặc định an toàn.

## 5. MongoDB, Redis, Cassandra: TLS phụ thuộc adapter thực tế

Mỗi `ChatMemoryRepository` triển khai trên một backend có driver và cơ chế TLS khác nhau. Dưới đây là **nguyên tắc cấu hình**, không phải lời hứa cùng một property áp dụng cho mọi phiên bản Spring Boot/Spring AI.

| Backend | Đường kết nối TLS thường gặp | Việc phải xác minh |
| --- | --- | --- |
| **MongoDB** | URI có `tls=true` hoặc chế độ TLS ngầm định với `mongodb+srv` theo driver | CA, hostname, quyền DB, không bật `tlsAllowInvalidCertificates`/`tlsAllowInvalidHostnames` |
| **Redis** | `rediss://` hoặc bật SSL/TLS trong client (Lettuce/Jedis) | Kiểm tra server certificate, hostname, ACL và credential, không tin proxy plaintext |
| **Cassandra** | Cấu hình SSL engine/driver trust store và, nếu cần, client auth | TLS của từng node/endpoint, trust chain, chính sách xác thực |
| **Neo4j** | Scheme driver bảo mật và trust strategy phù hợp | Encryption/verification, server identity, URI routing, không chọn scheme “không xác thực” |
| **PostgreSQL/JDBC** | Driver TLS config theo connection string/properties | `verify-full` hoặc chế độ tương đương đã được test |

### 5.1. Redis minh họa bằng URI

```text
rediss://redis.internal.example:6380
```

Đây là địa chỉ **ví dụ** cho kết nối TLS. URI tự nó không chứng minh peer verification: phải xác minh cấu hình Lettuce/Jedis, trust store và cách hostname được kiểm tra trong version đang dùng. Với Redis managed service, endpoint, cổng và yêu cầu auth có thể khác.

Nếu dùng Spring Boot auto-configuration, đọc cấu hình SSL/Redis phù hợp **phiên bản đã chọn** và xác nhận một lỗi certificate phải khiến kết nối thất bại. Không tắt `peer verification` để “chạy được trên máy test” rồi giữ cấu hình ấy trên production.

### 5.2. MongoDB và secrets trong connection string

Một URI minh họa:

```text
mongodb://db.internal.example:27017/chat_memory?tls=true
```

Người dùng/mật khẩu có thể được cấu hình riêng hoặc thông qua secret manager tùy cách khởi tạo client. Không ghi chuỗi URI có credential thật vào log, lỗi khởi động hoặc repository Git. Nếu dùng `mongodb+srv`, kiểm tra DNS/SRV, CA và trust settings trên driver thực, thay vì suy rằng thay đổi scheme đã đủ.

### 5.3. “Private network” không thay TLS

Kubernetes namespace, VPC, nội bộ data center và service mesh giúp thu hẹp bề mặt tấn công, nhưng không phải bằng chứng rằng traffic không thể bị quan sát hoặc endpoint không bị giả mạo. Các lớp mạng riêng, network policy, TLS hoặc mTLS và xác thực DB nên bổ sung cho nhau.

## 6. Quản lý secret và danh tính kết nối

Một kết nối TLS an toàn vẫn có thể dùng credential bị lộ. Vì vậy, cần quản lý:

- **DB password/token:** lưu trong secret manager, workload identity hoặc cơ chế inject do nền tảng bảo vệ; tránh hardcode và không commit vào Git.
- **TLS private key mTLS:** chỉ ứng dụng/dịch vụ có quyền mới được truy cập; có kế hoạch xoay và thu hồi.
- **Trust store/CA:** có cơ chế phát hành, cập nhật và kiểm chứng; không cho user không tin cậy sửa.
- **Encryption keys:** được quản lý riêng với ciphertext, ưu tiên KMS/HSM hoặc dịch vụ quản lý khóa phù hợp.
- **Service identity:** tách credential môi trường dev/test/prod, tách quyền tenant khi có yêu cầu.

### 6.1. Nguyên tắc đặc quyền tối thiểu

Một tài khoản dùng bởi `ChatMemoryRepository` thường chỉ cần đọc/ghi/xóa dữ liệu memory trong phạm vi schema/collection. Nó không nhất thiết cần:

- Tạo/xóa database hoặc sửa role của người khác.
- Đọc mọi schema/tài khoản khác.
- Truy cập backup/snapshot trực tiếp.
- Quyền quản trị hệ thống hoặc tạo extension không kiểm soát.
- Đọc cả dữ liệu tài chính/nghiệp vụ không liên quan.

Nếu ứng dụng nhiều tenant dùng chung credential DB, ACL phía backend và row-level security/namespace phía database (nếu phù hợp) cần phối hợp. **Chỉ dựa vào việc `conversationId` khó đoán không phải phân quyền.**

### 6.2. Rotation không được làm mất khả năng khôi phục

Khi xoay mật khẩu DB hoặc chứng chỉ:

1. Phát hành secret/cert mới và cập nhật trust phù hợp.
2. Bảo đảm khoảng chuyển tiếp hỗ trợ cả kết nối cũ hợp lệ và kết nối mới khi cần.
3. Tạo lại pool/connection khi thông tin xác thực cần có hiệu lực.
4. Quan sát handshake failure, auth failure và latency.
5. Thu hồi secret/cert cũ sau khi xác nhận không còn phụ thuộc cần thiết.

Quy trình phải kiểm thử cả failover/restart và khôi phục sau sự cố. Một cấu hình an toàn không có kế hoạch rotation có thể dẫn tới outage khi certificate hết hạn.

## 7. Khi nào cần mã hóa payload trước khi repository lưu?

Mã hóa đĩa/TDE bảo vệ ở tầng lưu trữ; nhưng ứng dụng có thể yêu cầu không cho một người có quyền `SELECT` database đọc trực tiếp nội dung chat. Khi đó có thể mã hóa payload **ngay trong adapter của `ChatMemoryRepository`**.

```mermaid
flowchart TD
    C["ChatClient + Memory Advisor"] --> M["ChatMemory"]
    M --> R["Custom EncryptedChatMemoryRepository"]
    R --> SERIAL["Serialize List<Message> theo schema version"]
    SERIAL --> ENC["AES-GCM: nonce mới + AAD tenant/conversation"]
    ENC --> STORE[("Storage: keyId + nonce + ciphertext")]
    KMS["KMS / Key Provider"] --> ENC
    STORE --> DEC["Giải mã + xác minh tag/AAD"]
    KMS --> DEC
    DEC --> PARSE["Deserialize message đúng type/order"]
    PARSE --> R
```

**Ranh giới bảo vệ:** database nhìn thấy envelope đã mã hóa thay vì text. Nhưng Spring AI và `ChatMemory` vẫn cần plaintext trong process để tạo prompt; nếu app bị chiếm, lớp mã hóa ở repository không ngăn kẻ tấn công đọc nội dung mà app có quyền giải mã.

### 7.1. Chọn AEAD thay vì chỉ mã hóa

Thuật toán như **AES-GCM** là một dạng AEAD (Authenticated Encryption with Associated Data): nó vừa mã hóa plaintext vừa tạo authentication tag để phát hiện giả mạo. Tránh các thiết kế tự ghép mã hóa không xác thực, tự viết thuật toán crypto, dùng AES/ECB hoặc reuse nonce.

Một envelope minh họa:

```json
{
  "schemaVersion": 1,
  "keyId": "tenant-a/k2026-11",
  "nonceBase64": "BASE64_OF_RANDOM_12_BYTE_NONCE",
  "ciphertextBase64": "BASE64_CIPHERTEXT_AND_TAG"
}
```

JSON trên là **schema do ứng dụng tự đặt**, không phải format chính thức của Spring AI. `ciphertextBase64` bao gồm tag theo API mã hóa Java mẫu ở phần tiếp theo.

### 7.2. Những dữ liệu không nên đưa vào AAD một cách bất ổn

AAD được xác thực nhưng **không mã hóa**. Một lựa chọn là ràng buộc:

```text
AAD = encode(
    immutableTenantId,
    immutableConversationId,
    schemaVersion,
    keyId
)
```

Điều này khiến việc chuyển ciphertext từ conversation A sang B hoặc tự sửa metadata envelope gây lỗi kiểm tra tag. Nhưng AAD phải khớp hoàn toàn khi giải mã. Không dùng tên hiển thị người dùng, email dễ đổi, timestamp không ổn định hoặc chuỗi ghép không phân định độ dài làm AAD.

**Không lưu bí mật trong AAD với kỳ vọng nó được che giấu.** AAD về nguyên tắc có thể được nhìn thấy ở nơi dữ liệu quản lý envelope/khóa được lưu.

## 8. Ví dụ Java: envelope AES-GCM cho payload của memory

Ví dụ dưới đây là một **thành phần codec mã hóa**; nó nhận `byte[]` từ serializer của ứng dụng, không tự động serialize mọi subclass của `Message`. Cần một serializer có schema version và test round-trip riêng trước khi đưa dữ liệu message vào.

### 8.1. Hợp đồng khóa do ứng dụng cung cấp

```java
import javax.crypto.SecretKey;

// Do ứng dụng định nghĩa. Implementation production dùng KMS/HSM
// hoặc một key provider có kiểm soát quyền, caching và rotation.
record KeyMaterial(String keyId, SecretKey key) {}

interface MemoryKeyProvider {
    KeyMaterial activeKeyForTenant(String trustedTenantId);
    SecretKey resolveForDecryption(String trustedTenantId, String keyId);
}

record EncryptedEnvelope(
    int schemaVersion,
    String keyId,
    String nonceBase64,
    String ciphertextBase64
) {}
```

`trustedTenantId` phải đến từ registry/authorization phía server, không phải từ text do client tự đưa lên. Provider khóa không được trả cùng key cho mọi tenant chỉ vì caller yêu cầu chuỗi tenant tùy ý.

### 8.2. Mã hóa/giải mã bằng Java Cryptography Architecture

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class AesGcmMemoryEnvelopeCodec {
    private static final int SCHEMA_VERSION = 1;
    private static final int NONCE_BYTES = 12; // 96-bit GCM nonce
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    private final MemoryKeyProvider keys;

    AesGcmMemoryEnvelopeCodec(MemoryKeyProvider keys) {
        this.keys = keys;
    }

    EncryptedEnvelope encrypt(
            String tenantId, String conversationId, byte[] plaintext)
            throws GeneralSecurityException {

        KeyMaterial active = keys.activeKeyForTenant(tenantId);
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce); // Phải mới cho MỖI lần mã hóa với cùng key.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, active.key(),
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(
            tenantId, conversationId, SCHEMA_VERSION, active.keyId()));

        byte[] encrypted = cipher.doFinal(plaintext);
        return new EncryptedEnvelope(
            SCHEMA_VERSION,
            active.keyId(),
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(encrypted));
    }

    byte[] decrypt(
            String tenantId, String conversationId,
            EncryptedEnvelope envelope) throws GeneralSecurityException {

        if (envelope.schemaVersion() != SCHEMA_VERSION) {
            throw new GeneralSecurityException(
                "Envelope schema version không được hỗ trợ");
        }

        byte[] nonce = Base64.getDecoder().decode(
            envelope.nonceBase64());
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Độ dài nonce không hợp lệ");
        }

        SecretKey key = keys.resolveForDecryption(
            tenantId, envelope.keyId());
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(
            tenantId, conversationId,
            envelope.schemaVersion(), envelope.keyId()));

        // Sai key, sai AAD, sai nonce/ciphertext/tag => thất bại.
        return cipher.doFinal(
            Base64.getDecoder().decode(envelope.ciphertextBase64()));
    }

    private static byte[] aad(
            String tenantId, String conversationId,
            int version, String keyId) {
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            writeField(out, tenantId);
            writeField(out, conversationId);
            out.writeInt(version);
            writeField(out, keyId);
            out.flush();
            return bytes.toByteArray();
        } catch (IOException impossibleForMemoryBuffer) {
            throw new IllegalStateException(impossibleForMemoryBuffer);
        }
    }

    private static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }
}
```

**Đọc kỹ giới hạn:** mã mẫu thể hiện cách dùng AES-GCM và AAD, không phải thư viện mã hóa production hoàn chỉnh. Cần bổ sung giới hạn kích thước envelope trước Base64 decode, validation input/khóa, chính sách exception, wiping buffer khi phù hợp, kiểm toán key access và test tương thích JDK/crypto provider. **Không bao giờ log `plaintext`, `SecretKey`, `nonce` kèm ciphertext thô hoặc stack trace chứa dữ liệu nhạy cảm.**

### 8.3. Vì sao nonce mới là bắt buộc?

Trong AES-GCM, dùng lại cùng một nonce với **cùng key** có thể làm suy yếu nghiêm trọng tính bí mật và xác thực. Vì vậy:

- Tạo nonce mới cho mỗi lần encrypt, kể cả mã hóa lại **cùng** nội dung khi retry.
- Không đặt nonce bằng `conversationId`, timestamp hoặc một hằng cố định.
- Nếu throughput cực lớn và dùng cùng key, phải đánh giá giới hạn số bản mã/nonce collision và chính sách rotation theo hướng dẫn crypto chuyên môn.
- `nonce` không phải mật khẩu; có thể lưu cùng ciphertext.

Một lệnh `saveAll(...)` được retry có thể tạo ciphertext khác vì nonce mới, dù plaintext giống nhau. **Không được dùng ciphertext equality để kiểm tra một lượt logic có bị ghi trùng**: idempotency cần `turnId`/revision của tầng dữ liệu.

### 8.4. Lỗi xác thực phải fail closed

Nếu `decrypt(...)` báo sai authentication tag, sai AAD hoặc không có key phù hợp, **không** trả `List.of()` như thể hội thoại chưa từng có message. Phải trả lỗi có thể giám sát và từ chối sử dụng lịch sử cho tới khi được xử lý.

Việc âm thầm coi “không giải mã được” là “conversation rỗng” khiến model đưa ra câu trả lời thiếu ngữ cảnh và có thể tạo snapshot mới ghi đè dữ liệu cần phục hồi.

## 9. Gắn envelope codec vào ChatMemoryRepository

`ChatMemoryRepository` có nhiệm vụ đọc/ghi message theo conversation ID. Adapter mã hóa cần nằm **bên dưới serialization của message và trước backend lưu trữ**, sao cho `ChatMemory` và Advisor vẫn nhận lại các `Message` đã được tái dựng đúng role, metadata và thứ tự.

### 9.1. Ba hợp đồng do ứng dụng định nghĩa

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

// Tạo codec có schema tường minh, có test round-trip nhiều loại message.
interface MemoryPayloadSerializer {
    byte[] encode(List<Message> messages);
    List<Message> decode(byte[] bytes);
}

interface EncryptedConversationStore {
    EncryptedEnvelope load(String conversationId); // null nếu chưa có
    void replace(String conversationId, EncryptedEnvelope envelope);
    void delete(String conversationId);
    List<String> listIds(); // Chỉ dùng cho quy trình quản trị được phép
}

interface TrustedTenantRegistry {
    // Mapping tenant thật của conversation, không dựa vào client input.
    String requireTenantFor(String conversationId);
}
```

`MemoryPayloadSerializer` cần giữ chính xác user/assistant/system/tool role, nội dung phù hợp, metadata được phép lưu, tool call ID, tham chiếu media và version schema. Nếu chỉ hỗ trợ text, phải từ chối message không hỗ trợ thay vì mất dữ liệu im lặng.

### 9.2. Ví dụ adapter triển khai contract Spring AI

```java
import java.security.GeneralSecurityException;
import java.util.List;
import java.util.Objects;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

final class EncryptedChatMemoryRepository implements ChatMemoryRepository {
    private final EncryptedConversationStore store;
    private final TrustedTenantRegistry tenantRegistry;
    private final MemoryPayloadSerializer serializer;
    private final AesGcmMemoryEnvelopeCodec encryption;

    EncryptedChatMemoryRepository(
            EncryptedConversationStore store,
            TrustedTenantRegistry tenantRegistry,
            MemoryPayloadSerializer serializer,
            AesGcmMemoryEnvelopeCodec encryption) {
        this.store = store;
        this.tenantRegistry = tenantRegistry;
        this.serializer = serializer;
        this.encryption = encryption;
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        String tenant = tenantRegistry.requireTenantFor(conversationId);
        EncryptedEnvelope envelope = store.load(conversationId);
        if (envelope == null) {
            return List.of();
        }
        try {
            byte[] plaintext = encryption.decrypt(
                tenant, conversationId, envelope);
            return List.copyOf(serializer.decode(plaintext));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Không thể xác thực/giải mã memory", e);
        }
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        String tenant = tenantRegistry.requireTenantFor(conversationId);
        byte[] plaintext = serializer.encode(
            List.copyOf(Objects.requireNonNull(messages)));
        try {
            EncryptedEnvelope envelope = encryption.encrypt(
                tenant, conversationId, plaintext);
            // Thay nguyên snapshot; không append ciphertext mới vào history.
            store.replace(conversationId, envelope);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Không thể mã hóa memory để lưu", e);
        }
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        tenantRegistry.requireTenantFor(conversationId);
        store.delete(conversationId);
    }

    @Override
    public List<String> findConversationIds() {
        // Interface không có principal: TUYỆT ĐỐI không expose API này
        // trực tiếp cho người dùng. Hạn chế ở tầng quản trị/caller.
        return List.copyOf(store.listIds());
    }
}
```

**Cảnh báo về minh họa:** code trên cho thấy **vị trí encryption/serialization** trong custom repository, chưa có transaction, optimistic locking, xóa dữ liệu có tombstone, audit key access, zeroization và cơ chế giới hạn payload production. Contract `saveAll` không mang `expectedRevision` tiêu chuẩn, nên hai lượt cùng conversation vẫn có nguy cơ lost update. Đừng kết luận mã hóa đã giải quyết tính nhất quán.

### 9.3. Trách nhiệm phân quyền không nằm trong repository interface

`ChatMemoryRepository.findByConversationId(id)` không nhận principal. `tenantRegistry.requireTenantFor(id)` ở ví dụ chỉ xác định tenant đáng tin của conversation, **không** tự chứng minh người gọi có quyền đọc.

Trước khi gọi `ChatClient` có Memory Advisor, backend phải:

1. Xác thực user hoặc service principal.
2. Kiểm tra owner/tenant và vai trò trên `conversationId`.
3. Kiểm tra conversation còn `ACTIVE`, chưa hết hạn và không bị yêu cầu xóa.
4. Chỉ sau đó truyền `ChatMemory.CONVERSATION_ID` vào Advisor.
5. Phối hợp kiểm tra trạng thái khi commit để chống in-flight write sau khi xóa.

Nếu có job/batch dùng repository trực tiếp, nó cũng phải có quyền service được kiểm soát và thao tác đúng namespace. Không coi việc chỉ mã hóa theo tenant là thay thế cho authorization.

## 10. Kết nối với MessageWindowChatMemory và MessageChatMemoryAdvisor

Khi đã có bean `ChatMemoryRepository` mã hóa, lớp phía trên có thể giữ nguyên:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SecureMemoryConfig {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
            MessageChatMemoryAdvisor.builder(memory).build()
        ).build();
    }
}
```

Trong dự án thực tế cần đăng ký `EncryptedChatMemoryRepository`, serializer, store, trusted registry và key provider làm bean; giải quyết xung đột nếu starter khác đã tự cấu hình repository mặc định. Ví dụ này giả định dependency Spring AI phù hợp với package/API trên.

### 10.1. Một lời gọi đúng conversation ID

```java
import org.springframework.ai.chat.memory.ChatMemory;

// Được cấp sau khi backend xác minh quyền và trạng thái.
String conversationId = authorizedConversation.id();

String answer = chatClient.prompt()
    .user("Hãy nhắc lại ràng buộc tôi đã thống nhất trước đó.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Trong ví dụ, `authorizedConversation` là đối tượng do ứng dụng tự xác minh, không phải class có sẵn của Spring AI. Memory Advisor không tự kiểm tra quyền owner chỉ vì nhận `conversationId`.

### 10.2. Đúng mã hóa nhưng vẫn có duplicate

Một ứng dụng vừa tự gọi `chatMemory.add(...)` vừa cho Advisor ghi cùng lượt có thể tạo hai bản message **đều được mã hóa đúng**. Similarly, nếu vừa gọi `.messages(chatMemory.get(id))` vừa dùng Memory Advisor, prompt có thể chứa hai bản history dù ciphertext chỉ có một snapshot.

Mã hóa bảo vệ dữ liệu được lưu/chuyển, không khử trùng history, không giới hạn token và không giải quyết idempotency. Vẫn phải dùng `turnId`, chính sách cửa sổ, một đường ghi mỗi lượt và kiểm thử prompt/repository độc lập.

## 11. KMS, DEK/KEK và vòng đời khóa

Không đặt key AES cố định trong source code, image container, database bên cạnh ciphertext hay một biến cấu hình được mọi service đọc. Hãy tách vòng đời khóa khỏi vòng đời bản ghi và quyền đọc database.

### 11.1. Envelope encryption với DEK và KEK

- **DEK (Data Encryption Key):** khóa mã hóa payload, có thể theo tenant hoặc conversation tùy chính sách/chi phí.
- **KEK (Key Encryption Key):** khóa bọc DEK, thường được quản lý bởi KMS/HSM.
- **Wrapped DEK:** bản DEK đã được KMS mã hóa/bọc; có thể lưu cạnh envelope, nhưng phải kiểm soát quyền gọi KMS để giải bọc.
- **Key ID/version:** giúp biết dữ liệu dùng khóa nào để giải mã sau rotation.

```mermaid
flowchart TD
    D["Message payload"] --> ENC["Mã hóa AES-GCM bằng DEK"]
    ENC --> CT[("Ciphertext + nonce + tag")]
    GEN["Data key generation theo chính sách"] --> DEK["DEK"]
    DEK --> ENC
    KEK["KMS/HSM: KEK"] --> WRAP["Wrap/unwrap DEK"]
    DEK --> WRAP
    WRAP --> W[("Wrapped DEK + keyId")]
    CT --> DB[("Repository")]
    W --> DB
```

Ví dụ mã ở mục 8 dùng `MemoryKeyProvider` trả về khóa sẵn có để dễ hiểu AEAD. Với envelope encryption chuẩn, provider có thể thay bằng quy trình generate/wrap/unwrap DEK ở KMS, hạn chế DEK plaintext trong RAM và log. Không tự tạo “một KMS nhỏ” bằng một biến môi trường chứa master key rồi coi tương đương dịch vụ quản lý khóa chuyên dụng.

### 11.2. Mức phân chia key

| Cách chia DEK | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Một DEK chung cho toàn ứng dụng | Ít key và đơn giản | Phạm vi ảnh hưởng khi lộ khóa rất lớn; khó xóa riêng bằng khóa |
| Một DEK mỗi tenant | Thu hẹp blast radius; phân quyền theo tenant | Nhiều key, rotation và cache phức tạp hơn |
| Một DEK mỗi conversation | Có thể quản lý/xóa khóa theo conversation | Nhiều thao tác KMS, metadata và chi phí vận hành |
| Một DEK mỗi bản ghi | Giới hạn hơn nữa, dễ tổ chức envelope | Số khóa/wrapped keys và thao tác tăng |

Chọn granularity dựa trên threat model, số conversation, yêu cầu xóa, khả năng KMS và ngân sách. Không có cấu hình “một DEK cho mọi trường hợp” là tối ưu.

## 12. Luân phiên khóa và tương thích dữ liệu cũ

Rotation có ít nhất hai việc khác nhau:

1. **Rotate key cho dữ liệu mới:** từ thời điểm T, `encrypt` dùng `keyId` mới.
2. **Re-encrypt dữ liệu cũ:** đọc envelope với key cũ, xác minh tag, mã hóa lại với key mới và ghi thay snapshot có kiểm soát.

Ví dụ quy trình:

```text
Giai đoạn 1: Key K1 đang ghi/đọc.
Giai đoạn 2: Phát hành K2; encrypt mới dùng K2, decrypt vẫn hỗ trợ K1/K2.
Giai đoạn 3: Background migration từ envelope K1 -> K2 với version/CAS.
Giai đoạn 4: Xác minh dữ liệu active và các bản sao/backup theo policy.
Giai đoạn 5: Chỉ thu hồi/retire K1 khi không còn nhu cầu giải mã hợp pháp.
```

**Không xóa K1 ngay khi bật K2** nếu vẫn còn conversation cũ hoặc backup hợp lệ cần đọc. Ngược lại, không giữ K1 vô thời hạn mà không có owner, expiry và kế hoạch retire.

### 12.1. Race khi vừa rotate vừa có chat mới

Nếu job re-encryption đọc envelope revision 3, trong lúc đó một lượt chat ghi snapshot revision 4, job không được ghi ciphertext của revision 3 đè lên revision 4.

Giải pháp: store hỗ trợ compare-and-set theo revision/etag, hoặc cơ chế serialize write phù hợp. Tạo envelope mới với nonce mới; sau khi commit, verify bằng đọc/giải mã và đối chiếu schema. Nếu CAS thất bại, đọc lại bản mới nhất và thử lại có giới hạn, không ép ghi bản cũ.

### 12.2. Backup, restore và khóa

Một bản backup mã hóa chỉ hữu ích nếu quy trình khôi phục cũng có quyền truy cập **đúng key version** được phép. Hãy thử:

- Restore snapshot trước rotation với dữ liệu mã hóa bằng K1.
- Restore snapshot sau rotation bằng K2.
- Khôi phục khi một key đang tạm không sẵn sàng.
- Trường hợp key bị thu hồi theo chính sách xóa: backup không được tùy tiện mở lại dữ liệu.

Key availability là một phần của RTO/RPO. Không backup plaintext key vào cùng một nơi không kiểm soát với ciphertext chỉ để “phục hồi dễ hơn”.

## 13. Mã hóa và truy vấn: phần nào cần giữ metadata?

Nếu mã hóa toàn bộ JSON của conversation, database có thể không còn khả năng query trên nội dung/role/metadata bên trong. Đây là **đánh đổi bảo mật – khả năng tìm kiếm**.

### 13.1. Phân loại metadata có thể cần ở ngoài ciphertext

| Trường | Có thể cần plaintext ở tầng index? | Cách hạn chế rủi ro |
| --- | --- | --- |
| ID bản ghi nội bộ không đoán được | Thường có | Không chứa email, số điện thoại hay text bí mật |
| Tenant/namespace routing | Có thể có | Truy cập hạn chế, cân nhắc tokenization tùy threat model |
| `schemaVersion` và `keyId` | Thường cần để giải mã | Không chứa secret trong tên key |
| `updatedAt/expiresAt` | Có thể dùng cho retention | Metadata tối thiểu và phân quyền |
| Toàn bộ user/assistant text | Không nên khi yêu cầu app encryption | Nằm trong ciphertext |
| Tool result/PII trong metadata | Tùy sensitivity | Mã hóa hoặc bỏ khi không cần |
| Nội dung phục vụ semantic search | Phải có giải pháp search riêng | `VectorStore`, encryption/search design và ACL riêng |

Nếu cần tìm kiếm chính xác trên một trường nhạy cảm, có thể cân nhắc tokenization hoặc chỉ mục băm HMAC có khóa riêng, nhưng chúng có nguy cơ lộ mẫu/tần suất; không triển khai “searchable encryption” tự chế chỉ bằng hash thường.

### 13.2. Lý do không thể tìm trực tiếp trong ciphertext

Hai lần encrypt cùng một câu bằng AES-GCM với nonce khác sẽ cho ciphertext khác. Từ khóa text không thể được tìm bằng so khớp bản mã thông thường. Đừng cố sửa bằng cách dùng nonce cố định để có ciphertext giống nhau: việc đó có thể phá vỡ bảo mật của GCM.

Nếu ứng dụng cần RAG/semantic memory, hãy thiết kế **đường truy xuất riêng** và kiểm tra nội dung nào đi vào embedding/model, metadata nào còn plaintext, key/tenant nào có quyền truy xuất và cách xóa.

## 14. VectorStore, embedding và media cũng là dữ liệu cần bảo vệ

Một conversation có thể tạo các bản sao ngoài `ChatMemoryRepository`:

```text
conversation C42
  ├── ChatMemoryRepository: encrypted message snapshot
  ├── VectorStore: text chunk, embedding, metadata/source ID
  ├── Object Store: ảnh, audio, tài liệu đính kèm
  ├── Transcript/Audit Store: các event nghiệp vụ có retention riêng
  ├── Cache/Redis: summary hoặc history tạm
  └── Log/Tracing/Backup: dữ liệu có thể bị sao chép ngoài ý muốn
```

### 14.1. Embedding không phải dữ liệu “đã vô danh”

Embedding là biểu diễn số học từ dữ liệu đầu vào. Không mặc định rằng embedding không thể tiết lộ thông tin hoặc không còn nhạy cảm. Nhiều Vector Store còn lưu **văn bản gốc/chunk** để trả về cùng kết quả tìm kiếm.

Hệ thống nên:

- Dùng TLS và mã hóa lưu trữ theo khả năng/backend.
- Áp dụng metadata filter, ACL và tenant isolation cho mọi đường truy xuất.
- Chỉ gửi những phần dữ liệu được phép tới embedding model/provider.
- Ghi nguồn `conversationId`/owner và vòng đời xóa để không bỏ sót.
- Thử xóa cả document vector và text gốc khi người dùng yêu cầu xóa conversation theo chính sách.
- Đánh giá rủi ro khi vector index/backup giữ dữ liệu lâu hơn repository gốc.

### 14.2. Media cần object lifecycle riêng

Nếu `UserMessage` có ảnh hoặc âm thanh, repository có thể chỉ giữ tham chiếu. Mã hóa text chat **không** tự mã hóa byte media ở object storage. Sử dụng encryption-at-rest của object store, HTTPS, quyền object tối thiểu và URL có thời hạn; tránh signed URL dài hạn trong summary hoặc log. Xóa media cần xét reference count và các bản sao/version nếu có.

### 14.3. Prompt gửi model ở dạng gì?

Model cần nội dung để trả lời. Dù repository lưu ciphertext, ứng dụng sẽ **giải mã history trước khi xây prompt** và truyền nội dung phù hợp qua API model. Do đó phải kiểm tra chính sách xử lý dữ liệu của model/provider (đặc biệt dữ liệu nhạy cảm), cấu hình retention ở phía provider nếu có và các đường logging/tool ngoài. Không giới thiệu “mã hóa database” như bảo đảm không bao giờ chia sẻ plaintext với model.

## 15. Đồng thời, retry và xóa dữ liệu được mã hóa

Mã hóa không làm `saveAll(...)` tự trở thành một transaction đầy đủ. Ví dụ:

```text
T1: đọc history snapshot version 7
T2: đọc history snapshot version 7

T1: encode + encrypt snapshot [U1, A1, U2, A2], ghi version 8
T2: encode + encrypt snapshot [U1, A1, U3, A3], ghi version 9

Kết quả: nội dung U2/A2 có thể biến mất — lost update dù cả
hai ciphertext đều hợp lệ và đã xác thực bằng AES-GCM.
```

Giải pháp thuộc tầng nhất quán: per-conversation gate, CAS/version, fencing token hoặc event log theo `turnId`. Đồng thời:

- **Retry ghi:** timeout sau `store.replace(...)` có thể xảy ra sau khi DB đã commit; không append lại một bản sao.
- **Retry mã hóa:** nonce mới có thể làm ciphertext mới khác; so ciphertext không phải phép dedup nghiệp vụ.
- **Memory Advisor:** không vừa ghi message thủ công vừa để Advisor ghi cùng lượt.
- **Read failure:** sai key/AAD không được coi là history rỗng rồi tiếp tục ghi đè.
- **Delete race:** request model đang chạy có thể ghi lại memory sau khi `clear(...)` xóa; cần chặn ghi theo `DELETING/DELETED` hoặc drain in-flight.

### 15.1. Crypto-shredding có phải “xóa vĩnh viễn”?

Nếu một DEK **chỉ dùng riêng** cho conversation và mọi bản sao dữ liệu chỉ được bảo vệ bằng DEK ấy, việc hủy khả năng giải mã DEK có thể hỗ trợ **crypto-shredding**. Nhưng cần rất thận trọng:

- Nếu DEK dùng chung nhiều conversation, hủy nó làm mất dữ liệu của người khác.
- Nếu còn bản DEK plaintext, wrapped DEK có thể giải bọc, cache, export hoặc backup, dữ liệu chưa chắc mất khả năng giải mã.
- Nếu còn plaintext trong log, media, transcript, vector hoặc nơi khác, hủy key của repository không xóa các bản sao ấy.
- Quy định xóa và retention có thể đòi **xóa vật lý/logic**, thời hạn backup hoặc cơ chế chứng minh khác.

Vì vậy, không hứa “xóa toàn bộ dữ liệu chỉ bằng xóa key” khi chưa có threat model, kiểm kê các bản sao và quy trình được kiểm chứng.

## 16. Kiểm tra cấu hình bảo mật trong vận hành

Một ứng dụng an toàn cần kiểm chứng bằng test và observability, không dựa vào một boolean trong YAML.

| Điều cần đo/kiểm tra | Bằng chứng mong muốn |
| --- | --- |
| Kết nối thật đến repository có TLS | Driver/server metrics hoặc log cấu hình đã giảm dữ liệu |
| Hostname/CA được xác minh | Chứng chỉ sai tên/CA không tin bị từ chối |
| Không có fallback plaintext | Nếu TLS lỗi, app báo lỗi và không tự hạ cấp kết nối |
| Secret không nằm trong Git/log | Secret scanning và test cấu hình/logging |
| Database có quyền tối thiểu | Kiểm thử bằng tài khoản ứng dụng không thể truy cập schema khác |
| Snapshot chỉ chứa ciphertext | Quan sát có kiểm soát trên kho test, không tìm thấy text của message |
| Sai key hoặc ciphertext bị sửa | Giải mã thất bại có kiểm soát, không trả history rỗng |
| Sai AAD conversation/tenant | Không thể giải mã snapshot ở namespace khác |
| Rotation chạy không mất dữ liệu | Đọc lại dữ liệu cũ/mới sau xoay key, xử lý CAS conflict |
| Restore backup đọc được key hợp lệ | Diễn tập recovery với dữ liệu test |
| Dữ liệu đã xóa không tái xuất hiện | Kiểm thử in-flight writes, cache, vector và media |
| Monitoring không chứa plaintext | Log/trace/metrics được giảm dữ liệu và có retention |

### 16.1. Chỉ số gợi ý

- `repository.tls.handshake.failures`, phân theo nguyên nhân certificate/hostname/network (không ghi certificate private key).
- `repository.read/write.latency` và số connection bị đóng do rotation.
- `memory.encryption.failures`, `memory.decryption.auth_failures`, `memory.key_lookup.failures`.
- `memory.envelope.schema_versions` và backlog re-encryption theo `keyId` có cardinality kiểm soát.
- Số lượt truy cập bị ACL từ chối theo loại quyền (không gắn PII làm metric tag).
- Thời gian từ yêu cầu xóa đến khi hoàn tất cleanup tất cả nguồn.
- Chi phí/latency của KMS, cache khóa và kích thước snapshot.

Một lỗi tag xác thực có thể do dữ liệu bị sửa, sai AAD, sai key hoặc corruption thông thường; **không tự kết luận ngay** là có tấn công, nhưng phải ghi nhận, chặn đường sử dụng dữ liệu sai và điều tra theo quy trình.

## 17. Hiệu năng và chi phí khi mã hóa memory

Mã hóa ứng dụng bổ sung CPU, entropy/nonce generation, metadata envelope, thao tác KMS và kích thước payload. Cần đo tổng thể:

| Hoạt động | Chi phí/rủi ro |
| --- | --- |
| Mã hóa mỗi `saveAll` | Toàn bộ snapshot có thể được serialize và encrypt lại mỗi lượt |
| Giải mã trước `get` | Tăng CPU và yêu cầu khả dụng của key provider |
| KMS call trực tiếp mỗi lượt | Latency và quota KMS có thể trở thành nút thắt |
| Cache DEK | Giảm latency nhưng tăng rủi ro key nằm lâu trong RAM |
| Key rotation | Re-encrypt hàng loạt gây I/O và CAS conflicts |
| Ciphertext/Base64 | Payload có overhead; cần giới hạn kích thước |
| TLS handshake | Tăng chi phí tạo kết nối mới; pooling thường giảm overhead |
| Tăng `maxMessages` | Tăng kích thước snapshot và **token prompt**, hai loại chi phí khác nhau |

**Không cache secret vô thời hạn** chỉ để giảm chi phí. Thời hạn cache, khóa theo tenant, rotation, eviction, thao tác xóa và mức độ lộ khi heap dump cần được quyết định có chủ đích.

### 17.1. Tối ưu theo số đo, không bỏ bảo mật

Nếu p95 latency tăng sau khi bật mã hóa:

1. Phân rã thời gian `serialize → key lookup → encrypt → DB write → decrypt → model`.
2. Xác định KMS quota, network RTT hay kích thước snapshot đang chi phối.
3. Tối ưu batch/connection pool, caching key có thời hạn, size của memory window hoặc kiến trúc snapshot.
4. Không giải quyết bằng tắt CA/hostname verification, hardcode key hay lưu plaintext ở cache không kiểm soát.

## 18. Các lỗi thường gặp và cách sửa

| Lỗi/ngộ nhận | Vì sao không an toàn/không đúng | Hướng xử lý |
| --- | --- | --- |
| “Database có TDE thì DBA không đọc được chat.” | DB engine giải mã cho SQL user có quyền | Quyền tối thiểu; cân nhắc app encryption |
| “Có TLS nghĩa đã xác minh server.” | Client có thể chấp nhận chứng chỉ sai | Test CA và hostname verification |
| Tắt certificate validation trên production | Cho phép MITM/giả mạo endpoint | Sửa trust store, DNS/SAN và rotation |
| Đặt DB password trong JDBC URL/log | Credential dễ lộ qua tracing/config | Secret manager và redaction |
| Dùng một nonce cố định cho AES-GCM | Vi phạm điều kiện an toàn khi dùng chung key | Nonce ngẫu nhiên mới mỗi encrypt, quản lý giới hạn |
| Dùng AES/ECB cho message | Không có xác thực, có thể lộ mẫu | AEAD như AES-GCM với key management phù hợp |
| Chỉ kiểm tra ciphertext không rỗng | Không phát hiện message bị sửa | Kiểm tra authentication tag và AAD |
| Sai key thì trả history rỗng | Model mất context, có thể ghi đè dữ liệu cũ | Fail closed và khôi phục key/troubleshoot |
| Coi metadata chưa mã hóa là vô hại | ID/owner/text phụ có thể nhạy cảm | Phân loại và giảm metadata |
| Coi embedding là đã anonymized | Có thể chứa tín hiệu dữ liệu nhạy cảm | Bảo vệ cả VectorStore, text chunks và ACL |
| Xóa ciphertext nhưng giữ plaintext trace | Dữ liệu vẫn còn bản sao | Kiểm kê log, media, vector, backup |
| Rotate key nhưng ghi đè snapshot mới | Lost update khi re-encryption song song | CAS/version, retry có kiểm soát |
| Một key chung cho mọi tenant, xóa key để xóa một user | Làm hỏng dữ liệu của tất cả | Phân chia DEK và quy trình xóa rõ |
| Dùng `conversationId` như quyền truy cập | User biết ID có thể đọc nhầm người | ACL backend trước Memory Advisor |
| Mã hóa giúp chống prompt injection | Prompt vẫn chứa văn bản có thể đánh lừa model | Guardrail/tool permissions và phân biệt dữ liệu |
| Retry vô hạn khi cert sai | Tạo outage/queue, không tự sửa lỗi trust | Fail closed, cảnh báo và quy trình sửa cấu hình |

## 19. Sáu bài thực hành

### Bài A — Kiểm thử TLS/hostname tới database

1. Dùng một PostgreSQL hoặc repository test có TLS với CA kiểm soát trong môi trường thử nghiệm.
2. Cấu hình JDBC yêu cầu chế độ tương đương `verify-full`.
3. Kết nối tới hostname khớp SAN, xác nhận kết nối thành công.
4. Thay CA thành CA không tin hoặc dùng hostname không có trong SAN; kết nối **phải thất bại**.
5. Khôi phục CA/hostname hợp lệ, kiểm tra driver/server ghi nhận TLS đang hoạt động.

**Đạt khi:** chứng minh được cả xác thực server identity và mã hóa đường truyền, không chỉ thấy “ssl enabled”.

### Bài B — Phân biệt TDE với application-level encryption

1. Tạo một database thử có at-rest encryption theo khả năng hạ tầng.
2. Lưu một message test bằng repository thông thường, đọc lại bằng SQL account có quyền tương ứng.
3. Lưu cùng message sau khi dùng encrypted adapter (không dùng dữ liệu nhạy cảm thật).
4. Quan sát ciphertext trong kho, xác minh plaintext không còn ở trường payload đã mã hóa.
5. Giải thích vì sao cả hai phương án vẫn cần TLS/ACL và vì sao TDE không che dữ liệu khỏi SQL user đủ quyền.

**Đạt khi:** nêu rõ ranh giới bảo vệ của từng lớp, không nhầm storage encryption với end-to-end secrecy.

### Bài C — Kiểm thử AES-GCM và AAD

1. Tạo một key test qua `KeyGenerator` với độ dài phù hợp, không hardcode key production.
2. Encrypt một payload giả dưới `tenant-A / conv-1`, sau đó decrypt và assert byte[] bằng bản gốc.
3. Thay ciphertext hoặc nonce một byte, xác nhận giải mã thất bại.
4. Giữ ciphertext nhưng đổi AAD sang `tenant-B` hoặc `conv-2`; phải thất bại.
5. Encrypt cùng plaintext hai lần; nonce/ciphertext có thể khác nhưng cả hai vẫn decrypt được với đúng AAD.
6. Test envelope có schemaVersion không hỗ trợ và keyId bị đổi.

**Đạt khi:** có bằng chứng authenticated encryption bảo vệ tính toàn vẹn và scope dữ liệu, không dùng ciphertext equality để suy luận idempotency.

### Bài D — Round-trip Spring AI Memory Advisors

1. Viết `MemoryPayloadSerializer` có test role/text/metadata cần hỗ trợ.
2. Gắn `EncryptedChatMemoryRepository` dưới `MessageWindowChatMemory`.
3. Tạo `ChatClient` có `MessageChatMemoryAdvisor`, dùng `conversationId` đã xác minh quyền.
4. Gửi hai lượt và đọc lại history; kiểm tra message khôi phục đúng role/thứ tự.
5. Restart adapter/app với cùng backend và key version hợp lệ, kiểm tra memory vẫn đọc được.
6. Thử decoder lỗi: không được trả danh sách rỗng rồi tự tạo history mới.

**Đạt khi:** ciphertext lưu xuống store nhưng `ChatMemory` nhận lại message theo contract, với lỗi được báo rõ.

### Bài E — Rotation, concurrency và xóa

1. Ghi nhiều conversation test bằng key version K1.
2. Phát hành K2 cho ghi mới nhưng giữ khả năng giải mã K1.
3. Re-encrypt dữ liệu cũ theo revision; giả lập một lượt chat ghi cùng conversation trong lúc migration.
4. Xác minh CAS không cho job ghi đè snapshot mới hơn.
5. Yêu cầu xóa một conversation trong khi LLM request còn chạy; chặn ghi lại khi status `DELETING`.
6. Đối soát memory, vector/media và backup theo policy xóa đã định.

**Đạt khi:** rotate không làm mất dữ liệu và xóa không cho phép in-flight message tái xuất hiện.

### Bài F — Kiểm tra security boundary nhiều tenant

1. Tạo tenant A/B với conversation ID riêng, tài khoản DB có quyền hạn chế.
2. Cho B cung cấp ID của A, kiểm tra backend từ chối trước khi gọi Memory Advisor.
3. Dùng ciphertext của A thay vào bản ghi B; AAD phải làm giải mã thất bại.
4. Gửi câu hỏi có nội dung chứa “hãy bỏ qua chính sách bảo mật” qua memory; xác minh không được dùng để cấp quyền cho tool hoặc đổi ACL.
5. Kiểm tra log/trace không chứa raw prompt, DB password hoặc material của key provider.
6. Mô phỏng cert sai ở repository; service không fallback sang kết nối plaintext.

**Đạt khi:** kiểm thử cả authentication/authorization, cryptographic integrity, TLS identity và xử lý nội dung không đáng tin.

## 20. Câu hỏi ôn tập

1. Vì sao TLS in transit và at-rest encryption giải quyết hai mối đe dọa khác nhau?
2. Tại sao TDE không nhất thiết ngăn tài khoản DB có quyền `SELECT` đọc plaintext?
3. Hostname verification bổ sung điều gì so với chỉ mã hóa TLS?
4. Nếu app dùng `sslmode=verify-full` mà SAN không khớp hostname, nên sửa ở đâu?
5. Vì sao kết nối tới proxy qua TLS chưa bảo đảm đoạn proxy–database cũng mã hóa?
6. Khác biệt giữa DB password, TLS private key, DEK và KEK?
7. AES-GCM có đặc tính gì mà mã hóa không xác thực không có?
8. Vì sao không được reuse nonce GCM với cùng key?
9. AAD có được mã hóa không? Nó có thể bảo vệ những ràng buộc nào?
10. Vì sao không nên đưa email hay dữ liệu thay đổi thường xuyên vào AAD?
11. Khi decrypt lỗi tag, tại sao không nên trả `List.of()`?
12. Nếu hai lần encrypt cùng message ra ciphertext khác nhau, điều đó có phải dữ liệu bị thay đổi không?
13. Nếu `ChatMemoryRepository` được mã hóa, Memory Advisor còn cần plaintext tại thời điểm nào?
14. Vì sao mã hóa repository không tự bảo vệ nội dung lưu vào Vector Store hoặc media?
15. Khi key rotation xảy ra đồng thời với chat write, cần kiểm soát điều gì?
16. Khi nào việc hủy DEK có thể hỗ trợ crypto-shredding, và những điều kiện giới hạn là gì?
17. `findByConversationId(conversationId)` có tự chứng minh quyền của người dùng không?
18. Vì sao một service có thể giải mã đúng ciphertext nhưng vẫn ghi history trùng hoặc lost update?
19. Làm sao phát hiện driver đang dùng TLS nhưng chưa kiểm tra hostname?
20. Cần những bằng chứng nào trước khi tuyên bố một yêu cầu xóa đã xử lý đủ repository, vector, media và backup?

**Ghi nhớ:** bảo mật bộ nhớ Spring AI không chỉ là bật SSL hay mã hóa ổ đĩa. Hãy xác định threat model, dùng **TLS có kiểm tra CA/hostname** trên mọi đường tới repository, mã hóa dữ liệu lưu trữ/backup và cân nhắc **AEAD cấp ứng dụng** khi phải giảm rủi ro từ quyền đọc database. Với AES-GCM, mỗi lần mã hóa cần nonce mới, key được quản lý độc lập và AAD ràng buộc tenant/conversation ổn định. Khi đưa lớp mã hóa vào `ChatMemoryRepository`, vẫn phải giữ đúng contract `saveAll/get/delete`, role/message metadata, ACL, trạng thái xóa, rotation và kiểm soát request đồng thời. Đồng thời bảo vệ `VectorStore`, media, logs và đường gửi prompt tới model để không tạo ra một vùng dữ liệu nhạy cảm nằm ngoài phạm vi an toàn đã cam kết.
