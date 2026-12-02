# Phân biệt mã hóa bí mật với việc chỉ thay đổi cách biểu diễn dữ liệu

Khi lưu hoặc truyền một bí mật, ta thường thấy dữ liệu được chuyển thành chuỗi Base64, đặt trong YAML, đưa vào biến môi trường hoặc ghi vào một Secret của Kubernetes. Những thao tác này có thể làm dữ liệu trông khác đi hoặc thuận tiện hơn khi trao đổi, nhưng không phải thao tác nào cũng bảo vệ được bí mật.

**Mã hóa (encryption)** biến dữ liệu rõ thành bản mã bằng một thuật toán và khóa mật mã. Người không có khóa phù hợp không thể khôi phục nội dung chỉ từ bản mã trong điều kiện thuật toán và khóa được sử dụng an toàn. **Encoding (mã hóa biểu diễn)** như Base64 chỉ chuyển dữ liệu sang một dạng biểu diễn khác; bất kỳ ai cũng có thể giải mã ngược mà không cần bí mật. Serialization chuyển cấu trúc dữ liệu sang định dạng lưu trữ hoặc truyền tải. Obfuscation làm nội dung khó đọc hơn nhưng không tạo ra bảo đảm mật mã.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần quản lý cấu hình và bí mật an toàn cho workload Kubernetes. Phân biệt encryption với encoding giúp tránh đưa mật khẩu, token hoặc khóa vào Git, log, manifest hay kho lưu trữ với cảm giác an toàn giả tạo.

## 1. Bốn thao tác dễ bị nhầm lẫn

| Thao tác | Mục đích | Có thể khôi phục nội dung ban đầu? | Có bảo vệ bí mật không? |
|---|---|---|---|
| Encoding (Base64, hex, URL encoding) | Thay đổi cách biểu diễn byte để thuận tiện lưu/truyền | Có, không cần khóa bí mật | Không |
| Serialization (JSON, YAML, Protocol Buffers) | Chuyển cấu trúc dữ liệu thành định dạng trao đổi/lưu trữ | Có, nếu có schema/decoder phù hợp | Không |
| Obfuscation | Làm nội dung khó đọc hoặc khó nhận biết hơn | Thường có thể đảo ngược hoặc phân tích | Không phải bảo đảm mật mã |
| Encryption | Bảo vệ tính bí mật bằng thuật toán và khóa | Có khóa phù hợp mới giải mã được | Có, nếu thuật toán, khóa và quy trình được dùng đúng |

Ví dụ, chuỗi `password123` có thể được:

- Base64 encode thành một chuỗi ký tự khác.
- Đặt trong trường `password` của JSON.
- Đổi tên biến hoặc làm rối bằng obfuscation.
- Mã hóa bằng một thuật toán mật mã với khóa được quản lý an toàn.

Ba cách đầu không ngăn người đọc lấy lại mật khẩu. Chỉ encryption cung cấp tính bí mật; mức bảo vệ thực tế còn phụ thuộc vào độ mạnh của thuật toán, cách dùng nonce/IV, bảo vệ khóa và quyền truy cập.

## 2. Encoding chỉ thay đổi cách biểu diễn

Encoding chuyển byte hoặc ký tự từ một dạng biểu diễn sang dạng khác để dữ liệu phù hợp với một giao thức, định dạng hoặc môi trường. Encoding không yêu cầu khóa bí mật.

### Ví dụ Base64

Chuỗi văn bản `secret` khi chuyển sang Base64 có dạng:

~~~text
c2VjcmV0
~~~

Người nhận có thể decode trực tiếp:

~~~bash
printf 'c2VjcmV0' | base64 --decode
~~~

Kết quả là:

~~~text
secret
~~~

Không cần mật khẩu, khóa hoặc quyền đặc biệt để decode. Vì vậy, Base64 hữu ích khi cần biểu diễn dữ liệu nhị phân trong văn bản, nhưng không phù hợp để bảo vệ mật khẩu hay token.

### Hex và URL encoding cũng không phải encryption

Hex biểu diễn từng byte bằng các chữ số thập lục phân. URL encoding thay một số ký tự bằng dạng phần trăm để chúng có thể xuất hiện trong URL. Cả hai đều có thể đảo ngược theo quy tắc công khai.

Ví dụ:

- Byte `0x41` được biểu diễn bằng hex là `41`.
- Ký tự khoảng trắng trong URL có thể được biểu diễn là `%20`.

Những biểu diễn này có thể làm chuỗi trông khác, nhưng không che giấu nội dung trước người có thể đọc dữ liệu.

### Serialization không bảo mật dữ liệu

JSON, YAML, XML hoặc Protocol Buffers mô tả cách tổ chức và truyền dữ liệu. Một trường mật khẩu trong JSON vẫn là mật khẩu rõ nếu không có lớp bảo vệ khác:

~~~json
{
  "username": "service-user",
  "password": "example-password"
}
~~~

Chuyển JSON sang YAML hoặc Protocol Buffers không tự mã hóa trường password. Nếu file được lưu trên Git, gửi qua mạng hoặc ghi vào log, nội dung vẫn có thể bị đọc.

## 3. Obfuscation không thay thế bảo vệ mật mã

Obfuscation có thể đổi tên biến, xáo trộn chuỗi hoặc làm mã nguồn khó phân tích. Mục tiêu thường là tăng độ khó khi đọc hoặc đảo ngược chương trình. Nó không tạo ra ranh giới bí mật đáng tin cậy.

Ví dụ, đặt token trong một chuỗi bị chia nhỏ rồi ghép lại khi chạy chỉ khiến việc tìm token khó hơn một chút. Người có thể chạy hoặc phân tích chương trình vẫn có thể quan sát token sau khi ghép. Nếu token được đóng gói trong image hoặc ứng dụng client, người có quyền lấy image/chương trình có thể trích xuất nó.

Không nên:

- Đổi tên biến hoặc đảo chuỗi rồi coi đó là mã hóa.
- Lưu mật khẩu trong script đã minify hoặc obfuscate.
- Đưa API key vào image với giả định người dùng không thể tìm thấy.
- Dùng một chuỗi “bí mật” được giấu trong manifest thay cho Secret store và kiểm soát quyền.

Obfuscation có thể là một lớp làm khó phân tích trong một số sản phẩm, nhưng không thay thế encryption, authentication hoặc access control.

## 4. Hashing là gì và khác encryption ra sao?

Hashing tạo ra một digest có độ dài cố định từ dữ liệu đầu vào. Một hàm hash mật mã tốt được thiết kế để rất khó tìm đầu vào từ digest và khó tìm hai đầu vào khác nhau có cùng digest. Hashing thông thường là một chiều; không có thao tác giải mã để lấy lại dữ liệu ban đầu.

| Đặc điểm | Encryption | Hashing |
|---|---|---|
| Mục tiêu chính | Bảo mật nội dung | Kiểm tra/đối chiếu dữ liệu |
| Có khóa bí mật không? | Có khóa mã hóa/giải mã hoặc cặp khóa tương ứng | Hàm hash thông thường không cần khóa |
| Có khôi phục plaintext không? | Có, nếu có khóa giải mã phù hợp | Không được thiết kế để khôi phục |
| Ví dụ sử dụng | Mã hóa credential cần dùng lại, file, volume, backup | Kiểm tra integrity; lưu verifier mật khẩu bằng password hashing |

### Không dùng SHA-256 đơn thuần để lưu mật khẩu

Mật khẩu thường có entropy thấp và người dùng hay chọn các chuỗi dễ đoán. Nếu chỉ lưu SHA-256(password), kẻ tấn công có thể thử hàng tỷ ứng viên bằng từ điển hoặc GPU, rồi so sánh digest.

Để lưu mật khẩu xác thực, dùng password hashing/KDF chuyên dụng như Argon2id, scrypt, bcrypt hoặc PBKDF2 với tham số phù hợp. Mỗi mật khẩu cần salt ngẫu nhiên riêng. Salt không phải mật khẩu và không cần giữ bí mật; nó ngăn các mật khẩu giống nhau tạo ra cùng verifier và làm giảm hiệu quả của bảng tra cứu dựng sẵn. Có thể bổ sung pepper được giữ riêng trong secret manager nếu mô hình đe dọa và quy trình vận hành phù hợp.

### Khi nào cần hash, khi nào cần encryption?

- Nếu hệ thống chỉ cần xác minh người dùng nhập đúng mật khẩu, lưu password hash bằng KDF chuyên dụng.
- Nếu ứng dụng cần lấy lại API credential để gọi dịch vụ đối tác, cần lưu secret trong kho bí mật được bảo vệ hoặc lưu bản mã có thể giải mã bằng khóa quản lý riêng.
- Nếu cần kiểm tra dữ liệu có bị thay đổi, dùng hash hoặc MAC phù hợp với mô hình tin cậy.
- Nếu cần chứng minh dữ liệu do một bên giữ khóa riêng ký, dùng chữ ký số.

Hash không thay thế encryption khi ứng dụng cần khôi phục giá trị gốc.

## 5. Encryption: bảo vệ tính bí mật bằng khóa

Encryption nhận plaintext và khóa, sau đó tạo ciphertext. Người có khóa giải mã phù hợp có thể khôi phục plaintext.

Mô hình đơn giản:

~~~mermaid
flowchart LR
    P["Plaintext: secret"] --> E["Thuật toán mã hóa + khóa"]
    K["Encryption key"] --> E
    E --> C["Ciphertext"]
    C --> D["Thuật toán giải mã + khóa phù hợp"]
    K2["Decryption key"] --> D
    D --> P2["Plaintext được khôi phục"]
~~~

Nếu kẻ tấn công chỉ lấy được ciphertext nhưng không lấy được khóa, dữ liệu có thể vẫn được bảo vệ. Nếu khóa nằm cạnh ciphertext trong cùng file, image hoặc repository, encryption gần như không còn giá trị trước người có quyền đọc cả hai.

### Symmetric encryption

Mã hóa đối xứng dùng cùng một khóa bí mật (hoặc khóa tương đương) cho thao tác mã hóa và giải mã. Nó phù hợp để mã hóa lượng dữ liệu lớn vì hiệu năng tốt.

Các lựa chọn phổ biến gồm AES-GCM và ChaCha20-Poly1305. Đây là các chế độ/thuật toán authenticated encryption, giúp bảo vệ cả tính bí mật và tính toàn vẹn/xác thực của ciphertext.

Khi dùng AES-GCM, nonce phải được tạo và quản lý đúng cách; đặc biệt không được tái sử dụng nonce với cùng khóa theo cách vi phạm yêu cầu của chế độ. Không tự thiết kế thuật toán hoặc ghép các primitive mật mã tùy tiện. Hãy dùng thư viện được duy trì và API cấp cao đã được kiểm chứng.

### Asymmetric encryption

Mật mã bất đối xứng dùng một cặp khóa công khai và khóa riêng. Tùy thuật toán và giao thức, khóa công khai có thể được dùng để mã hóa hoặc xác minh chữ ký; khóa riêng được dùng để giải mã hoặc ký. Nó thường được dùng trong trao đổi khóa, chữ ký số và thiết lập kênh bảo mật, thay vì mã hóa trực tiếp khối dữ liệu ứng dụng lớn.

Trong TLS, các cơ chế khóa công khai giúp xác thực máy chủ và thiết lập bí mật phiên; dữ liệu ứng dụng sau đó thường được bảo vệ bằng mã hóa đối xứng hiệu quả.

### Authenticated encryption

Chỉ mã hóa để che nội dung là chưa đủ nếu hệ thống không phát hiện dữ liệu bị sửa. Authenticated encryption with associated data (AEAD) như AES-GCM hoặc ChaCha20-Poly1305 cung cấp ciphertext cùng authentication tag. Khi giải mã, nếu ciphertext, tag hoặc associated data không khớp, thao tác xác thực thất bại.

Không nên tự bỏ qua lỗi xác thực hoặc trả plaintext một phần khi tag không hợp lệ. Hãy dùng API thư viện đúng cách và xử lý lỗi giải mã như một lỗi bảo mật.

## 6. Mã hóa khi truyền và mã hóa khi lưu

Secret có thể đi qua nhiều nơi: máy người triển khai, pipeline CI/CD, API server, etcd, node, container, database, backup và hệ thống log. Một lớp mã hóa không tự bảo vệ tất cả các chặng.

### Encryption in transit

Mã hóa khi truyền bảo vệ dữ liệu trên đường mạng giữa hai đầu kết nối. TLS là cơ chế phổ biến cho HTTPS và nhiều giao thức dịch vụ.

TLS giúp:

- Mã hóa dữ liệu trên đường truyền.
- Phát hiện sửa đổi dữ liệu trong phiên.
- Xác thực máy chủ qua certificate; mutual TLS có thể xác thực cả client nếu được cấu hình.

TLS không tự bảo vệ dữ liệu sau khi endpoint giải mã. Nếu ứng dụng log mật khẩu, process bị xâm nhập hoặc máy chủ có quyền đọc secret, TLS không ngăn được việc lộ secret ở endpoint.

### Encryption at rest

Mã hóa khi lưu bảo vệ dữ liệu trên đĩa, volume, database hoặc backup khi hệ thống lưu trữ bị truy cập trái phép theo phạm vi mà cơ chế mã hóa bao phủ.

Các lớp thường gặp:

- Mã hóa thiết bị hoặc volume ở tầng storage.
- Mã hóa dữ liệu trong database.
- Mã hóa đối tượng hoặc file trước khi ghi vào storage.
- Mã hóa backup và snapshot.
- Mã hóa các trường nhạy cảm ngay trong ứng dụng.

Disk encryption giúp bảo vệ thiết bị hoặc snapshot bị lấy khỏi môi trường đang chạy, nhưng không nhất thiết bảo vệ trước người dùng đã có quyền truy cập hợp lệ vào filesystem đang mount. Application-level encryption có thể giới hạn dữ liệu nhạy cảm ở tầng ứng dụng, nhưng làm tăng trách nhiệm quản lý khóa và truy vấn.

### So sánh hai lớp

| Lớp | Bảo vệ điều gì? | Không tự giải quyết điều gì? |
|---|---|---|
| TLS/in transit | Dữ liệu khi đi qua mạng giữa hai endpoint | Lộ dữ liệu tại endpoint, log hoặc bộ nhớ tiến trình |
| Storage/at rest | Dữ liệu trên đĩa, volume hoặc backup theo phạm vi cấu hình | Người có quyền đọc dữ liệu sau khi đã mount/giải mã |
| Application-level encryption | Trường dữ liệu nhạy cảm ngay cả khi lưu trong DB/storage | Lộ khóa, lỗi ứng dụng sau giải mã hoặc quản lý quyền sai |

Một hệ thống thường cần kết hợp nhiều lớp thay vì chọn một lớp duy nhất.

## 7. Quản lý khóa quan trọng không kém thuật toán

Encryption chỉ hữu ích khi khóa được bảo vệ tốt. Nếu khóa bị lộ, người tấn công có thể giải mã dữ liệu; nếu khóa bị mất, tổ chức có thể không còn cách khôi phục dữ liệu đã mã hóa.

### Nguyên tắc quản lý khóa

- **Tách khóa khỏi ciphertext:** không lưu khóa giải mã cạnh dữ liệu đã mã hóa trong cùng repository hoặc image.
- **Giới hạn quyền:** chỉ service hoặc workload cần thiết mới được sử dụng khóa; tránh cấp quyền giải mã rộng cho mọi Pod.
- **Dùng KMS/HSM khi phù hợp:** hệ thống quản lý khóa tập trung có thể cung cấp kiểm soát truy cập, audit và rotation.
- **Có kế hoạch rotation:** thay khóa theo chính sách và khả năng của hệ thống; phải giữ khả năng giải mã dữ liệu cũ trong giai đoạn chuyển đổi.
- **Có backup/escrow phù hợp:** bảo vệ khóa cần thiết cho dữ liệu lưu lâu dài, đồng thời kiểm soát nghiêm ngặt bản sao dự phòng.
- **Ghi audit:** theo dõi ai hoặc workload nào yêu cầu dùng khóa và vào thời điểm nào.
- **Không đưa khóa vào log hoặc command history:** tránh lộ qua shell history, pipeline output, debug dump hoặc crash report.

### Envelope encryption

Envelope encryption dùng một Data Encryption Key (DEK) để mã hóa dữ liệu. Một Key Encryption Key (KEK) được quản lý bởi KMS dùng để mã hóa hoặc “wrap” DEK. Dữ liệu được lưu cùng DEK đã bọc; KEK không cần nằm trong ứng dụng hoặc cùng nơi với ciphertext.

~~~mermaid
flowchart TD
    D["Dữ liệu rõ"] --> A["Mã hóa bằng DEK"]
    DEK["Data Encryption Key"] --> A
    A --> C["Ciphertext"]
    DEK --> W["Wrap DEK bằng KEK"]
    KEK["KEK trong KMS/HSM"] --> W
    W --> E["Encrypted DEK"]
    C --> S["Lưu ciphertext + encrypted DEK"]
    E --> S
    S --> R["Ứng dụng yêu cầu KMS unwrap DEK"]
    R --> U["DEK được dùng để giải mã dữ liệu"]
~~~

Khi cần rotation KEK, hệ thống có thể bọc lại DEK bằng KEK mới mà không nhất thiết mã hóa lại toàn bộ dữ liệu. Cách thực hiện cụ thể phụ thuộc KMS và thiết kế lưu metadata/nonce/tag.

## 8. Kubernetes Secret: Base64 không phải encryption

Kubernetes có đối tượng `Secret` để lưu dữ liệu nhạy cảm mà Pod cần sử dụng, chẳng hạn username/password, token hoặc certificate. Trường `data` của Secret biểu diễn giá trị dưới dạng Base64. Đây là encoding để lưu dữ liệu trong cấu trúc API, không phải mã hóa bí mật.

Ví dụ minh họa:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: database-credentials
  namespace: shop
type: Opaque
data:
  username: c2VydmljZS11c2Vy
  password: ZXhhbXBsZS1wYXNzd29yZA==
~~~

Các chuỗi trong `data` có thể decode mà không cần khóa. Nếu ai có quyền đọc Secret, họ có thể lấy giá trị gốc bằng cách decode Base64.

Có thể dùng `stringData` để cung cấp giá trị dạng văn bản khi tạo Secret:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: database-credentials
  namespace: shop
type: Opaque
stringData:
  username: service-user
  password: example-password
~~~

`stringData` là trường tiện dụng để ghi dữ liệu rõ; API server chuyển các giá trị sang `data` khi xử lý. Nó không mã hóa nội dung. Không commit Secret chứa giá trị thật vào Git chỉ vì trường được đặt tên là Secret hoặc vì `data` trông như chuỗi khó đọc.

### Secret được lưu ở đâu?

Kubernetes lưu đối tượng Secret trong datastore của control plane, thường là etcd. TLS bảo vệ kết nối đến API server không đồng nghĩa dữ liệu Secret được mã hóa khi lưu trong etcd. Muốn bảo vệ at rest, quản trị viên cần cấu hình encryption at rest cho các tài nguyên phù hợp, chẳng hạn Secret, bằng provider được hỗ trợ như KMS hoặc provider mã hóa khác theo chính sách cluster.

Nếu không cấu hình encryption at rest, Base64 không ngăn người có quyền đọc datastore hoặc bản backup etcd lấy được giá trị Secret. Nếu có encryption at rest, cần quản lý khóa/provider và quyền truy cập KMS an toàn; mất khóa có thể làm cluster không giải mã được dữ liệu.

### RBAC và quyền đọc Secret

Người hoặc service account có quyền `get`, `list` hoặc `watch` Secret trong namespace có thể đọc dữ liệu tương ứng. Quyền `list` đặc biệt nhạy cảm vì có thể trả về nhiều Secret cùng lúc. Hãy áp dụng least privilege:

- Chỉ cấp quyền đọc Secret cho controller hoặc workload thật sự cần.
- Tránh cấp `list`/`watch` trên toàn namespace nếu chỉ cần một Secret cụ thể.
- Tách namespace theo ranh giới tin cậy và quyền quản trị.
- Dùng audit policy để theo dõi truy cập nếu môi trường yêu cầu.
- Bảo vệ bản backup etcd và file manifest như dữ liệu nhạy cảm.

### Cách Pod nhận Secret

Secret có thể được mount thành volume hoặc đưa vào biến môi trường:

- **Volume mount:** ứng dụng đọc file từ mountPath. Kubernetes có thể cập nhật nội dung projected Secret volume sau một khoảng thời gian khi Secret thay đổi, tùy cách mount và kubelet sync. Nếu dùng `subPath`, cập nhật Secret không được phản ánh tự động vào mount đó.
- **Environment variable:** giá trị được đưa vào môi trường container khi container được tạo. Secret đổi sau đó không tự thay đổi biến môi trường của tiến trình đang chạy; thường cần tạo lại Pod/container để nhận giá trị mới.

Khi dùng Secret, ứng dụng vẫn có thể làm lộ nội dung qua log, endpoint debug, crash dump hoặc process inspection. Việc đưa dữ liệu vào Secret không tự động bảo vệ mọi nơi sau khi workload nhận được nó.

## 9. Secret manager và external secrets

Với hệ thống production, có thể dùng secret manager chuyên dụng hoặc KMS-backed store để quản lý credential và khóa. Một số cách tích hợp:

- Ứng dụng gọi secret manager qua API bằng workload identity hoặc cơ chế xác thực ngắn hạn.
- CSI Secrets Store Driver mount secret từ external provider vào Pod.
- External Secrets Operator đồng bộ giá trị từ secret manager thành Kubernetes Secret.
- Pipeline triển khai chỉ tham chiếu tên secret, không nhúng giá trị rõ vào manifest.

Các giải pháp này giảm nhu cầu lưu secret lâu dài trong repository, nhưng vẫn cần cấu hình quyền, rotation, audit và bảo vệ dữ liệu khi secret được mount hoặc đồng bộ vào cluster.

Không nên giả định dùng external secret đồng nghĩa Kubernetes không còn chứa secret. Nếu operator đồng bộ thành Kubernetes Secret, giá trị vẫn tồn tại trong API/etcd và cần chính sách bảo vệ tương ứng.

## 10. Chọn cách bảo vệ theo mục tiêu

| Nhu cầu | Cơ chế phù hợp | Điều cần tránh |
|---|---|---|
| Gửi dữ liệu nhị phân trong JSON hoặc YAML | Base64 hoặc encoding phù hợp | Gọi encoding là encryption |
| Lưu mật khẩu người dùng để xác minh đăng nhập | Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng | Lưu plaintext hoặc SHA-256 đơn thuần |
| Lưu API token để ứng dụng dùng lại | Secret manager hoặc encryption có quản lý khóa | Hash token nếu ứng dụng cần khôi phục giá trị |
| Bảo vệ dữ liệu trên đường truyền | TLS với xác thực certificate đúng | Chỉ mã hóa file nhưng truyền qua kết nối không bảo vệ |
| Bảo vệ dữ liệu trên đĩa/backup | Encryption at rest và quản lý khóa | Cho rằng Base64 hoặc quyền file đơn lẻ là đủ |
| Bảo vệ một trường nhạy cảm trong database | Application-level authenticated encryption | Tự tạo thuật toán hoặc lưu khóa cạnh ciphertext |
| Kiểm tra dữ liệu bị thay đổi | Hash, MAC hoặc chữ ký số tùy mô hình tin cậy | Dùng encryption mà không kiểm tra tính toàn vẹn |

## 11. Vòng đời secret: tạo, sử dụng, xoay vòng và thu hồi

Một secret không chỉ cần được bảo vệ lúc lưu. Nó cần được quản lý trong toàn bộ vòng đời:

1. **Tạo:** sinh secret/khóa bằng nguồn ngẫu nhiên mật mã phù hợp; không dùng mật khẩu dễ đoán hoặc timestamp.
2. **Lưu:** đưa vào secret manager hoặc Kubernetes Secret với encryption at rest, RBAC và audit phù hợp.
3. **Phân phối:** workload nhận đúng secret cần thiết qua identity hoặc volume/env có kiểm soát.
4. **Sử dụng:** không ghi secret vào log, metrics label, URL, exception hoặc debug output.
5. **Rotation:** cấp credential mới, cập nhật workload, xác nhận hoạt động rồi thu hồi credential cũ theo quy trình tránh downtime.
6. **Revocation:** thu hồi ngay khi có dấu hiệu lộ hoặc không còn cần dùng.
7. **Xóa và lưu giữ:** xóa bản sao không cần thiết, nhưng giữ key/metadata cần thiết để giải mã dữ liệu được phép lưu lâu dài theo chính sách.

Rotation cần được thiết kế theo cách hệ thống xác thực chấp nhận hai credential trong một giai đoạn chuyển tiếp nếu cần. Với khóa mã hóa dữ liệu, không được xóa khóa cũ trước khi dữ liệu dùng khóa đó đã được re-encrypt hoặc có kế hoạch giữ khóa để giải mã.

## 12. Tình huống thực tế: Secret Base64 bị lộ trong Git

Một nhóm triển khai đưa Secret vào repository:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: payment-api
type: Opaque
data:
  token: c2VjcmV0LXRva2Vu
~~~

Nhóm nghĩ rằng giá trị token đã được bảo vệ vì chuỗi không đọc được bằng mắt. Một người có quyền clone repository decode Base64 và lấy token. Đây là lộ secret, dù manifest vẫn là một đối tượng Kubernetes Secret hợp lệ.

Quy trình xử lý nên gồm:

1. Coi token đã lộ và thu hồi/rotate tại hệ thống cấp token.
2. Kiểm tra phạm vi sử dụng và log/audit để đánh giá tác động.
3. Loại secret khỏi lịch sử và bản sao repository theo quy trình ứng phó; việc xóa commit mới nhất không tự xóa lịch sử Git đã được clone.
4. Chuyển giá trị sang secret manager hoặc quy trình cấp Secret an toàn.
5. Cấu hình encryption at rest cho Secret trong etcd nếu chưa có.
6. Giới hạn RBAC và quyền truy cập pipeline.
7. Kiểm tra log, artifact, image và backup có chứa token hay không.

Chỉ đổi token trong manifest nhưng giữ credential cũ còn hiệu lực không xử lý được rủi ro. Tương tự, xóa file khỏi nhánh hiện tại không làm credential đã lộ trở lại bí mật; phải rotate/revoke.

## 13. Chẩn đoán và kiểm tra cấu hình bảo vệ

### Kiểm tra Secret đang được lưu dưới dạng nào

~~~bash
kubectl get secret database-credentials -n shop -o yaml
~~~

Trường `data` sẽ hiển thị Base64. Điều này chỉ cho biết cách biểu diễn API, không cho biết etcd encryption at rest đã bật hay chưa.

Có thể decode một giá trị để kiểm tra trong môi trường thử nghiệm:

~~~bash
printf 'c2VjcmV0' | base64 --decode
~~~

Không decode secret production ra terminal/log trừ khi thực sự cần và đã kiểm soát nơi hiển thị.

### Kiểm tra Pod có nhận đúng Secret không

~~~bash
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml
~~~

Kiểm tra tên Secret, key được tham chiếu, volumeMount hoặc env/envFrom và Events. Tránh dùng lệnh hiển thị giá trị biến môi trường hoặc in toàn bộ nội dung Secret vào log chia sẻ.

### Kiểm tra quyền truy cập

~~~bash
kubectl auth can-i get secrets -n shop --as=system:serviceaccount:shop:orders-api
kubectl auth can-i list secrets -n shop --as=system:serviceaccount:shop:orders-api
~~~

Đánh giá cả quyền của người dùng, service account, controller và pipeline. Một workload chỉ cần đọc một Secret nhưng được cấp quyền list toàn bộ Secret trong namespace có thể có phạm vi truy cập quá rộng.

### Kiểm tra encryption at rest

Việc xác nhận encryption at rest cần xem cấu hình control plane/encryption provider và quy trình vận hành cluster. `kubectl get secret -o yaml` không chứng minh etcd đang lưu plaintext hay ciphertext. Hãy dùng tài liệu và công cụ quản trị của nền tảng cluster để xác nhận provider, tài nguyên được mã hóa, trạng thái KMS và quy trình rotation key. Không truy cập hoặc trích xuất khóa production chỉ để kiểm tra.

### Khi giải mã thất bại

Các nguyên nhân có thể gồm:

- Dùng sai khóa hoặc key version.
- Metadata, nonce/IV hoặc authentication tag không khớp.
- Ciphertext bị cắt hoặc thay đổi.
- Workload không có quyền gọi KMS.
- KMS/provider không khả dụng.
- Key đã bị thu hồi hoặc xóa trước khi dữ liệu được re-encrypt.

Không nên bỏ qua lỗi xác thực AEAD hoặc thử khóa ngẫu nhiên trên dữ liệu production. Hãy kiểm tra key ID/version, metadata, audit log và quy trình phục hồi khóa.

## 14. Những nhầm lẫn thường gặp

**“Base64 là mã hóa nên an toàn để lưu mật khẩu.”** Base64 chỉ là encoding và có thể decode công khai. Nó không bảo vệ bí mật.

**“JSON/YAML khó đọc hơn plaintext nên đã được bảo vệ.”** Serialization chỉ thay đổi cấu trúc biểu diễn. Giá trị bên trong vẫn có thể đọc được.

**“Hash có thể giải mã khi cần dùng lại token.”** Hash là một chiều. Nếu ứng dụng cần khôi phục token để gọi dịch vụ, phải dùng secret store hoặc encryption.

**“Mọi hash đều phù hợp để lưu mật khẩu.”** SHA-256 đơn thuần quá nhanh cho password storage. Dùng password hashing/KDF chuyên dụng với salt và tham số phù hợp.

**“Kubernetes Secret tự động mã hóa dữ liệu trong etcd.”** Trường `data` dùng Base64. Encryption at rest cần được cấu hình ở cluster/control plane.

**“TLS nghĩa là secret luôn an toàn.”** TLS bảo vệ đường truyền giữa endpoint; dữ liệu vẫn có thể lộ ở bộ nhớ, log, file hoặc endpoint đã bị xâm nhập.

**“Mã hóa dữ liệu là đủ, không cần bảo vệ khóa.”** Ai có cả ciphertext và khóa có thể giải mã. Khóa cần được tách biệt, phân quyền, audit và rotation.

**“Xóa secret khỏi Git là đủ sau khi lộ.”** Credential đã lộ cần được revoke/rotate. Lịch sử Git, clone, artifact và log có thể vẫn chứa giá trị cũ.

## 15. Tự kiểm tra

1. Vì sao Base64 không thể bảo vệ mật khẩu dù chuỗi kết quả không giống plaintext?
2. Encoding, serialization và encryption khác nhau thế nào về mục tiêu và khả năng khôi phục dữ liệu?
3. Khi nào nên dùng password hashing thay cho encryption? Vì sao không nên dùng SHA-256 đơn thuần để lưu mật khẩu?
4. Một ứng dụng cần đọc lại API token để gọi đối tác. Vì sao hash token không đáp ứng yêu cầu này?
5. TLS bảo vệ những phần nào của luồng dữ liệu và không bảo vệ những phần nào sau khi endpoint giải mã?
6. Kubernetes Secret có trường `data` chứa Base64. Cần cấu hình thêm gì để bảo vệ Secret khi lưu trong etcd?
7. Envelope encryption tách DEK và KEK như thế nào? Vì sao cách này hỗ trợ rotation?
8. Một token Base64 đã được commit lên Git. Những hành động nào cần thực hiện ngoài việc xóa dòng YAML?

Khi phân biệt được mã hóa bí mật với việc chỉ thay đổi cách biểu diễn dữ liệu, người học có thể chọn đúng cơ chế cho từng mục tiêu: encoding để trao đổi dữ liệu, hashing để xác minh, encryption để bảo vệ nội dung có thể khôi phục, TLS để bảo vệ đường truyền và secret manager/KMS để quản lý khóa. Đây là nền tảng để bảo vệ cấu hình và bí mật của workload Kubernetes trong suốt vòng đời triển khai.
