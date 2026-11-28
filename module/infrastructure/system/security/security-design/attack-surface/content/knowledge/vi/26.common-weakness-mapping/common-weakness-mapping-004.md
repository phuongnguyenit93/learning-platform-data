# Cryptographic failure

Cryptographic failure là tình trạng hệ thống không bảo vệ được tính bí mật, toàn vẹn, xác thực hoặc khả năng chứng minh nguồn gốc của dữ liệu vì thiếu cơ chế mật mã, dùng thuật toán không còn phù hợp, quản lý khóa sai hoặc triển khai giao thức không an toàn. Lỗi có thể nằm ở một API, một thư viện, một chứng thư, một kho lưu trữ, một pipeline triển khai hoặc toàn bộ quy trình vòng đời dữ liệu.

Trong thiết kế bề mặt tấn công, mật mã là lớp bảo vệ xuyên suốt nhiều ranh giới: người dùng và ứng dụng, dịch vụ và dịch vụ, workload và nền tảng, ứng dụng và cơ sở dữ liệu, hệ thống nội bộ và nhà cung cấp. Một cấu hình mã hóa tốt ở một điểm không bảo đảm toàn bộ luồng dữ liệu an toàn. Dữ liệu có thể được mã hóa khi truyền nhưng bị lộ trong log; bản sao lưu có thể được mã hóa nhưng khóa lại nằm cạnh bản sao; API có thể dùng TLS nhưng không xác minh chứng thư của máy chủ; mật khẩu có thể được băm nhưng dùng thuật toán quá nhanh để chống dò đoán.

Bài học này hướng dẫn cách kiểm kê tài sản mật mã, xác định dữ liệu và ranh giới cần bảo vệ, lựa chọn cơ chế phù hợp, quản lý khóa và chứng thư, kiểm tra cấu hình TLS, bảo vệ mật khẩu và token, phát hiện lỗi triển khai, kiểm thử có phạm vi và xử lý sự cố liên quan đến mật mã.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cryptographic failure và phân biệt mã hóa, băm, MAC, chữ ký số, dẫn xuất khóa và quản lý khóa.
- Xác định dữ liệu, khóa, chứng thư, secret, thư viện và giao thức nằm trên bề mặt tấn công.
- Chọn cơ chế mật mã dựa trên mục tiêu bảo mật và vòng đời dữ liệu.
- Nhận diện thuật toán yếu, cấu hình TLS sai, nonce trùng, entropy thấp và lỗi xác minh chứng thư.
- Thiết kế quy trình tạo, lưu trữ, sử dụng, xoay vòng, thu hồi và hủy khóa.
- Đánh giá cách bảo vệ mật khẩu, token, dữ liệu lưu trữ, bản sao lưu và giao tiếp liên dịch vụ.
- Xây dựng trường hợp kiểm thử cho cả truy cập hợp lệ và hành vi phải bị từ chối.
- Đề xuất cách khoanh vùng, thay khóa và phục hồi khi nghi ngờ mật mã hoặc khóa bị xâm phạm.

## 1. Cryptographic failure là gì?

Mật mã là tập hợp các kỹ thuật toán học và giao thức giúp bảo vệ thông tin trước những chủ thể không được phép. Cryptographic failure xảy ra khi thuộc tính bảo mật mong muốn không đạt được do thiết kế, lựa chọn thuật toán, triển khai, cấu hình hoặc vận hành.

Các thuộc tính thường cần bảo vệ:

| Thuộc tính | Ý nghĩa | Cơ chế thường dùng |
|---|---|---|
| Tính bí mật (confidentiality) | Chỉ chủ thể được phép mới đọc được dữ liệu. | Mã hóa đối xứng hoặc bất đối xứng. |
| Tính toàn vẹn (integrity) | Phát hiện dữ liệu bị sửa đổi trái phép. | AEAD, MAC, chữ ký số, hash kết hợp giao thức phù hợp. |
| Xác thực (authentication) | Xác minh danh tính hoặc nguồn gửi. | Chứng thư, chữ ký số, MAC, giao thức xác thực. |
| Không thể chối bỏ ở mức phù hợp | Có bằng chứng mật mã hỗ trợ xác minh hành động ký. | Chữ ký số cùng quản lý khóa và quy trình kiểm soát. |
| Tính mới và chống phát lại | Phân biệt thông điệp mới với thông điệp cũ bị gửi lại. | Nonce, sequence number, timestamp, expiry và trạng thái chống replay. |

Không có một thuật toán duy nhất giải quyết mọi mục tiêu. Hash không phải mã hóa; Base64 không phải mã hóa; TLS không thay thế phân quyền; chữ ký số không che giấu nội dung; và mã hóa không tự chứng minh dữ liệu đầu vào là đúng.

Một hệ thống có thể gặp cryptographic failure dù đang sử dụng một thuật toán mạnh. Ví dụ, AES-GCM có thể mất khả năng bảo vệ nghiêm trọng nếu nonce bị dùng lại với cùng khóa; một chứng thư có chữ ký hợp lệ vẫn có thể bị chấp nhận sai nếu ứng dụng bỏ qua hostname; một khóa riêng mạnh vẫn có thể bị đánh cắp nếu được ghi vào log hoặc nhúng trong image.

## 2. Xác định bề mặt tấn công mật mã

Kiểm kê mật mã phải theo luồng dữ liệu và vòng đời của tài sản, không chỉ theo danh sách thư viện. Bắt đầu từ dữ liệu cần bảo vệ, các điểm dữ liệu đi qua, chủ thể sử dụng, cơ chế bảo vệ và nơi lưu khóa.

Những khu vực cần đưa vào kiểm kê:

- Ứng dụng web, mobile, desktop, API và giao thức giữa các dịch vụ.
- Cơ sở dữ liệu, cache, object storage, file system, search index và kho tài liệu.
- Bản sao lưu, snapshot, archive, log, trace, crash dump và dữ liệu xuất.
- Hệ thống đăng nhập, kho mật khẩu, session, refresh token, API key và credential của workload.
- TLS termination, reverse proxy, load balancer, service mesh, VPN và kết nối quản trị.
- PKI, CA, certificate, trust bundle, HSM, KMS, secret manager và hệ thống cấp token.
- CI/CD, image container, package, artifact, cấu hình triển khai và hệ thống ký phần mềm.
- Tích hợp với nhà cung cấp, webhook, đối tác và dịch vụ cloud.
- Thiết bị đầu cuối, thiết bị IoT, firmware, phần cứng bảo mật và khóa gắn với thiết bị.

Mỗi mục cần có chủ sở hữu, mục đích, loại dữ liệu, môi trường, thuật toán, kích thước khóa, thư viện hoặc dịch vụ thực hiện, nơi giữ khóa, thời hạn, quy trình xoay vòng và bằng chứng kiểm tra.

### Bảng kiểm kê tài sản mật mã

| Tài sản | Câu hỏi cần trả lời | Bằng chứng |
|---|---|---|
| Dữ liệu | Dữ liệu nào cần mã hóa, ký hoặc xác minh? | Data inventory và phân loại dữ liệu. |
| Khóa | Ai tạo, ai dùng, lưu ở đâu và ai có quyền? | Key inventory, KMS policy, audit log. |
| Chứng thư | Subject, issuer, SAN, mục đích và thời hạn là gì? | Certificate inventory và trust bundle. |
| Giao thức | Phiên bản, cipher suite và xác minh peer ra sao? | Cấu hình TLS và kết quả kiểm tra. |
| Thư viện | Phiên bản nào, nguồn nào, có cập nhật bảo mật không? | Dependency inventory và SBOM. |
| Bí mật ứng dụng | Secret được cấp, phân phối, xoay vòng và thu hồi thế nào? | Secret manager policy và rotation record. |
| Bản sao | Bản sao, archive và export có được bảo vệ cùng mức không? | Backup policy và restore test. |
| Vòng đời | Khi đổi owner hoặc ngừng dịch vụ, tài sản được xử lý thế nào? | Quy trình revoke, destroy và decommission. |

Không đưa giá trị khóa, token hoặc secret vào tài liệu kiểm kê. Chỉ lưu định danh tham chiếu, vị trí quản lý và metadata cần thiết.

## 3. Mô hình đe dọa và tác động

Khi đánh giá lỗi mật mã, hãy xem xét khả năng của đối thủ, vị trí dữ liệu, thời gian dữ liệu cần được giữ bí mật và hậu quả khi một khóa bị lộ.

| Tình huống | Điểm yếu có thể bị khai thác | Tác động |
|---|---|---|
| Nghe lén lưu lượng | HTTP không mã hóa hoặc TLS yếu. | Lộ thông tin đăng nhập, dữ liệu cá nhân hoặc token. |
| Giả mạo máy chủ | Client không xác minh chứng thư hoặc hostname. | Người dùng gửi dữ liệu cho endpoint của kẻ tấn công. |
| Sửa thông điệp | Dùng mã hóa không có xác thực hoặc bỏ qua kiểm tra MAC. | Thay đổi giao dịch hoặc lệnh điều khiển. |
| Đoán khóa | Khóa ngắn, entropy thấp hoặc dùng chung. | Giải mã dữ liệu hoặc giả mạo chữ ký/MAC. |
| Lặp nonce | Nonce trùng với cùng khóa trong chế độ yêu cầu nonce duy nhất. | Phá vỡ tính bí mật và toàn vẹn của AEAD. |
| Dò mật khẩu ngoại tuyến | Lưu mật khẩu bằng hash nhanh hoặc không có salt riêng. | Chiếm tài khoản hàng loạt sau khi kho dữ liệu bị lộ. |
| Lộ khóa gốc | Khóa mã hóa hoặc private key được lưu cạnh dữ liệu. | Giải mã diện rộng hoặc giả mạo danh tính. |
| Hạ cấp giao thức | Cho phép phiên bản/cipher yếu hoặc fallback không an toàn. | Khai thác cấu hình cũ và giảm mức bảo vệ. |
| Sai xác minh chữ ký | Không kiểm tra đầy đủ thuật toán, issuer, key ID hoặc ngữ cảnh. | Chấp nhận artifact, token hoặc message giả mạo. |
| Khóa không được thu hồi | Credential bị lộ vẫn còn hiệu lực. | Đối thủ tiếp tục truy cập sau khi phát hiện sự cố. |

Phân biệt tác động trực tiếp và tác động lan truyền. Khóa của một dịch vụ có thể bảo vệ nhiều loại dữ liệu hoặc được dùng trong nhiều môi trường. Khi đó phạm vi sự cố lớn hơn tài nguyên ban đầu.

Đánh giá cả dữ liệu đang lưu, dữ liệu đang truyền và dữ liệu đang được xử lý. Dữ liệu có thể giải mã trong bộ nhớ, xuất hiện trong log hoặc bị lộ qua crash dump dù ổ đĩa và đường truyền đều được mã hóa.

## 4. Chọn đúng cơ chế mật mã

Cần xác định mục tiêu trước khi chọn thuật toán. Dùng cơ chế sai mục đích là nguồn lỗi phổ biến.

| Cơ chế | Dùng để | Không dùng thay cho |
|---|---|---|
| Mã hóa đối xứng | Bảo vệ nội dung dữ liệu bằng khóa bí mật chung. | Chữ ký số hoặc phân quyền. |
| Mã hóa bất đối xứng | Trao đổi khóa hoặc bảo vệ dữ liệu theo mô hình public/private key phù hợp. | Một giải pháp lưu trữ khóa riêng an toàn. |
| Hash mật mã | Tạo dấu vết một chiều hoặc làm thành phần của giao thức. | Mã hóa hoặc lưu mật khẩu trực tiếp. |
| MAC/HMAC | Xác minh tính toàn vẹn và nguồn gốc giữa các bên cùng giữ secret. | Chữ ký công khai có thể xác minh bởi bên thứ ba. |
| Chữ ký số | Xác minh nguồn ký và tính toàn vẹn. | Mã hóa nội dung. |
| KDF | Dẫn xuất khóa hoặc làm chậm việc đoán mật khẩu theo mục đích của KDF. | Một nguồn entropy mới. |
| AEAD | Mã hóa đồng thời xác thực dữ liệu và metadata liên quan. | Kiểm tra quyền nghiệp vụ. |
| CSPRNG | Sinh số ngẫu nhiên mật mã. | Bộ sinh giả ngẫu nhiên thông thường phục vụ mô phỏng. |

Ưu tiên thư viện và API mật mã đã được duy trì, có tài liệu rõ ràng và được tổ chức phê duyệt. Tránh tự thiết kế thuật toán, chế độ mã hóa hoặc giao thức riêng. Các wrapper nội bộ chỉ nên chuẩn hóa cách gọi thư viện đã được kiểm chứng, quản lý tham số và xử lý lỗi.

### 4.1. Mã hóa dữ liệu

Đối với mã hóa đối xứng, AES-GCM và ChaCha20-Poly1305 là các lựa chọn AEAD phổ biến khi được triển khai đúng. Chúng bảo vệ nội dung và phát hiện thay đổi. Cần tuân thủ yêu cầu nonce của chế độ đang dùng, quản lý khóa và xác minh tag trước khi sử dụng plaintext.

AES-XTS thường được dùng cho mã hóa sector/thiết bị lưu trữ. Nó không cung cấp xác thực dữ liệu như AEAD và không phù hợp để thay thế mã hóa thông điệp ứng dụng.

Không tự động chọn CBC hoặc chế độ cũ chỉ vì thư viện còn hỗ trợ. Nếu hệ thống cũ buộc phải duy trì, cần đánh giá threat model, xác thực ciphertext theo thiết kế phù hợp, giới hạn khả năng tương thích và có kế hoạch di chuyển.

### 4.2. Hash và chữ ký

SHA-256 hoặc SHA-384 có thể phù hợp cho nhiều mục đích hash mật mã hiện đại. Không dùng MD5 hoặc SHA-1 cho chữ ký mới hoặc mục tiêu chống giả mạo. Việc dùng hash đơn lẻ để kiểm tra mật khẩu là không phù hợp vì tốc độ cao giúp đối thủ thử rất nhiều phỏng đoán.

Với chữ ký, dùng thuật toán và thư viện được hỗ trợ, kiểm tra đầy đủ thuật toán được phép, public key, key usage, ngữ cảnh ký và dữ liệu đã ký. Ví dụ các lựa chọn thường gặp gồm Ed25519, ECDSA với đường cong và tham số phù hợp, hoặc RSA-PSS với kích thước khóa hiện hành theo chính sách tổ chức.

Không tự suy luận thuật toán từ dữ liệu không tin cậy rồi chấp nhận mọi lựa chọn. Chính sách phải quy định thuật toán cho phép và từ chối thuật toán không phù hợp.

### 4.3. Khóa và kích thước khóa

Kích thước khóa cần theo tiêu chuẩn hiện hành, yêu cầu pháp lý, nền tảng và thời gian bảo mật dữ liệu. Không tự chọn con số theo thói quen cũ hoặc sao chép từ ví dụ trên mạng. Với hệ thống dài hạn, cần xem xét cả thời gian lưu trữ, khả năng di chuyển và lộ trình thay thế thuật toán.

## 5. Sinh số ngẫu nhiên và entropy

Nhiều cơ chế mật mã phụ thuộc vào giá trị không thể đoán trước: khóa, nonce, salt, token reset, session identifier và challenge. Nếu dùng nguồn ngẫu nhiên yếu, thuật toán mạnh vẫn có thể thất bại.

Các lỗi thường gặp:

- Dùng hàm random phục vụ mô phỏng hoặc giao diện thay cho CSPRNG.
- Khởi tạo bộ sinh bằng timestamp, process ID hoặc giá trị dễ đoán.
- Dùng lại seed giữa các instance hoặc container.
- Tự viết bộ sinh pseudo-random.
- Dùng nonce hoặc IV cố định khi chế độ mã hóa yêu cầu giá trị duy nhất hoặc khó đoán.
- Sinh salt từ một giá trị chung hoặc dùng lại salt cho nhiều mật khẩu.
- Tạo token bằng cách nối các giá trị có entropy thấp.

Hãy dùng CSPRNG của hệ điều hành hoặc API mật mã cấp cao của runtime. Không tự quản lý entropy pool nếu không có chuyên môn và lý do được phê duyệt.

### 5.1. Nonce, IV và salt

Các khái niệm này có vai trò khác nhau:

- **Nonce:** giá trị dùng một lần trong một giao thức hoặc lần mã hóa; yêu cầu cụ thể tùy chế độ.
- **IV:** tham số khởi tạo của một chế độ mã hóa; yêu cầu về duy nhất hoặc ngẫu nhiên tùy thuật toán.
- **Salt:** giá trị ngẫu nhiên công khai, riêng cho từng mật khẩu hoặc đầu vào KDF; giúp ngăn bảng tra cứu dùng chung.

Không dùng các từ này thay thế nhau. Không phải mọi IV đều phải bí mật và không phải mọi nonce đều phải ngẫu nhiên. Với AES-GCM, việc dùng lại nonce với cùng khóa có thể phá vỡ các bảo đảm bảo mật; thiết kế cấp phát nonce phải có tính duy nhất được chứng minh trong phạm vi khóa, kể cả khi nhiều tiến trình mã hóa song song.

Nếu hệ thống khởi động lại, scale ngang hoặc restore từ snapshot, cần đánh giá nguy cơ bộ đếm nonce bị quay về giá trị cũ. Không giả định rằng UUID hoặc timestamp tự động đáp ứng mọi yêu cầu của một chế độ mật mã.

## 6. Mã hóa và xác thực dữ liệu bằng AEAD

AEAD (Authenticated Encryption with Associated Data) mã hóa plaintext đồng thời tạo tag xác thực. Associated Data (AAD) là metadata không mã hóa nhưng được xác thực cùng ciphertext, chẳng hạn tenant ID, record type hoặc version.

Luồng xử lý khái quát:

~~~mermaid
flowchart TD
    P[Plaintext] --> E[AEAD Encrypt]
    K[Secret key] --> E
    N[Unique nonce] --> E
    A[AAD metadata] --> E
    E --> C[Ciphertext plus authentication tag]
    C --> S[Store or transmit]
    S --> D[AEAD Decrypt and verify tag]
    K2[Same key] --> D
    N2[Nonce] --> D
    A2[Expected AAD] --> D
    D --> V{Tag valid?}
    V -->|Yes| O[Use plaintext]
    V -->|No| X[Reject and record safe error]
~~~

Các nguyên tắc quan trọng:

- Nonce đáp ứng yêu cầu của thuật toán và không bị lặp trong phạm vi khóa.
- Key được quản lý theo mục đích, môi trường và phạm vi dữ liệu.
- AAD được tái tạo từ metadata đáng tin cậy và xác minh đúng.
- Không sử dụng plaintext nếu tag không hợp lệ.
- Không trả lỗi chi tiết làm lộ thông tin nội bộ hoặc tạo oracle giải mã.
- Không ghi plaintext, khóa hoặc toàn bộ ciphertext nhạy cảm vào log nếu không có mục đích được duyệt.
- Có version hoặc key identifier để hỗ trợ giải mã trong thời gian chuyển đổi khóa.

Không tự bỏ qua tag khi giải mã thất bại. Không thử lần lượt nhiều khóa hoặc thuật toán theo cách khiến attacker suy luận được khóa đúng từ phản hồi khác nhau mà không có thiết kế kiểm soát.

## 7. Quản lý khóa mật mã

Khóa là tài sản có giá trị cao. Bảo vệ dữ liệu bằng mã hóa nhưng quản lý khóa yếu có thể khiến toàn bộ cơ chế trở nên vô nghĩa.

Vòng đời khóa gồm:

1. Xác định mục đích và chủ sở hữu.
2. Tạo khóa bằng nguồn mật mã phù hợp.
3. Phân phối khóa qua kênh được bảo vệ.
4. Lưu khóa trong KMS, HSM hoặc secret manager phù hợp.
5. Cấp quyền sử dụng theo vai trò và mục đích.
6. Theo dõi việc sử dụng, thay đổi và truy cập.
7. Xoay vòng theo cryptoperiod hoặc khi có sự kiện.
8. Thu hồi khi hết hạn, bị lộ hoặc không còn cần thiết.
9. Hủy khóa an toàn khi hết vòng đời và đã xử lý yêu cầu lưu giữ dữ liệu.

### 7.1. Phân loại khóa

| Loại khóa | Mục đích | Kiểm soát quan trọng |
|---|---|---|
| Data Encryption Key (DEK) | Mã hóa một nhóm dữ liệu hoặc đối tượng. | Phạm vi hẹp, rotation và versioning. |
| Key Encryption Key (KEK) | Mã hóa DEK trong mô hình envelope encryption. | Lưu trong KMS/HSM, hạn chế quyền unwrap. |
| Private signing key | Ký artifact, token hoặc thông điệp. | Kiểm soát quyền ký và audit từng lần dùng. |
| TLS private key | Xác thực endpoint hoặc workload. | Certificate lifecycle và bảo vệ private key. |
| HMAC key | Xác thực message hoặc request giữa các bên. | Tách theo đối tác, endpoint và môi trường. |
| Password pepper | Bí mật bổ sung cho quy trình bảo vệ mật khẩu nếu được thiết kế. | Lưu tách khỏi kho mật khẩu và có kế hoạch thay thế. |
| Recovery key | Khôi phục dữ liệu hoặc hệ thống. | Quy trình hai người, kiểm soát ngoại tuyến và audit. |

Không dùng một khóa cho nhiều mục đích độc lập. Phân tách khóa ký, khóa mã hóa, khóa TLS và khóa HMAC để giảm phạm vi ảnh hưởng khi một khóa bị lộ.

### 7.2. Envelope encryption

Envelope encryption dùng DEK để mã hóa dữ liệu, sau đó dùng KEK trong KMS/HSM để bảo vệ DEK. Ứng dụng lưu ciphertext và DEK đã được bọc, còn quyền truy cập KEK được kiểm soát riêng.

~~~mermaid
flowchart TD
    D[Application data] --> E[Encrypt with DEK]
    DEK[Data Encryption Key] --> E
    E --> C[Ciphertext]
    DEK --> W[Wrap DEK with KEK]
    KEK[Key Encryption Key in KMS/HSM] --> W
    W --> WD[Wrapped DEK]
    C --> DB[(Encrypted storage)]
    WD --> DB
    DB --> R[Authorized application]
    R --> U[Unwrap DEK through KMS]
    KEK --> U
    WD --> U
    U --> DEK2[DEK in protected memory]
    C --> DEC[Decrypt data]
    DEK2 --> DEC
    DEC --> P[Plaintext for authorized use]
~~~

Mô hình này giúp thay KEK hoặc giới hạn quyền giải mã mà không cần mã hóa lại toàn bộ dữ liệu trong mọi trường hợp. Tuy nhiên, cần bảo vệ quyền gọi KMS, kiểm soát metadata, giới hạn số lần unwrap và bảo đảm DEK không bị lưu vào log hoặc file tạm.

### 7.3. Quyền truy cập khóa

Áp dụng least privilege cho các thao tác create, encrypt, decrypt, wrap, unwrap, sign, verify, rotate, disable và delete. Không cấp quyền quản trị khóa cho ứng dụng chỉ cần giải mã một nhóm bản ghi.

Tách vai trò người vận hành, người phê duyệt và workload sử dụng khóa. Với thao tác có tác động lớn, cân nhắc approval nhiều bên, thời hạn quyền ngắn và quy trình khôi phục độc lập.

### 7.4. Xoay vòng và cryptoperiod

Cryptoperiod là khoảng thời gian khóa được phép sử dụng theo chính sách. Thời hạn phụ thuộc loại khóa, thuật toán, khối lượng dữ liệu, mức nhạy cảm, khả năng phát hiện lộ khóa và yêu cầu tổ chức.

Kế hoạch rotation cần xác định:

- Thời điểm cấp khóa mới.
- Giai đoạn hai phiên bản cùng tồn tại.
- Cách ghi key ID/version vào metadata.
- Thời điểm dừng mã hóa bằng khóa cũ.
- Cách giải mã dữ liệu cũ và re-encrypt nếu cần.
- Cách thu hồi khóa cũ.
- Cách kiểm chứng bản sao, cache và hệ thống downstream đã cập nhật.

Rotation định kỳ không tự khắc phục khóa đã bị lộ. Khi có dấu hiệu compromise, cần quy trình incident response và revoke khẩn cấp.

## 8. PKI, chứng thư và xác minh danh tính

Public Key Infrastructure (PKI) hỗ trợ cấp, phân phối, xác minh và thu hồi chứng thư số. Chứng thư liên kết public key với danh tính và thông tin sử dụng theo chính sách của issuer.

Các thành phần thường gặp:

- Root CA và intermediate CA.
- Registration Authority hoặc quy trình xác minh danh tính.
- Certificate issuance và renewal.
- Certificate repository hoặc trust bundle.
- CRL, OCSP hoặc cơ chế thu hồi tương đương.
- Hệ thống tự động phân phối và xoay vòng chứng thư.
- Quy trình xử lý khi CA hoặc private key bị xâm phạm.

Khi xác minh chứng thư, cần kiểm tra chuỗi tin cậy, thời hạn, SAN/hostname hoặc URI identity, key usage, extended key usage, mục đích sử dụng, trạng thái thu hồi theo chính sách và trust domain. Không chỉ kiểm tra rằng chứng thư có chữ ký hợp lệ.

### 8.1. Lỗi xác minh chứng thư thường gặp

- Tắt kiểm tra certificate validation để tránh lỗi môi trường.
- Chấp nhận mọi chứng thư tự ký mà không có pinning hoặc trust policy được thiết kế.
- Bỏ qua hostname/SAN mismatch.
- Tin vào Common Name cũ khi chính sách yêu cầu SAN.
- Không kiểm tra chain hoặc cho phép CA không liên quan.
- Không cập nhật trust bundle khi CA thay đổi.
- Dùng cùng private key cho nhiều máy chủ hoặc nhiều môi trường.
- Không thu hồi chứng thư sau khi workload bị xóa.
- Đặt certificate hết hạn nhưng ứng dụng vẫn bỏ qua lỗi.

Client cần xác minh server; server cần xác minh client khi yêu cầu mTLS. Mỗi phía phải kiểm tra danh tính đúng với dịch vụ dự kiến và áp dụng authorization sau xác thực.

## 9. Bảo vệ dữ liệu khi truyền bằng TLS

TLS tạo kênh bảo mật giữa hai đầu kết nối. Cấu hình an toàn cần xác định phiên bản giao thức, cipher suite, certificate validation, hostname verification, key exchange và xử lý session.

Khuyến nghị vận hành:

- Ưu tiên TLS 1.3; dùng TLS 1.2 khi còn cần tương thích và cấu hình cipher suite an toàn.
- Vô hiệu hóa SSL và các phiên bản TLS lỗi thời theo chính sách.
- Loại bỏ cipher suite yếu, thuật toán lỗi thời và chế độ không cung cấp xác thực phù hợp.
- Bật xác minh certificate chain và hostname ở client.
- Dùng certificate có SAN phù hợp, quản lý expiry và rotation.
- Không cho phép downgrade tùy tiện khi handshake thất bại.
- Bảo vệ private key ở máy chủ, proxy, load balancer và service mesh.
- Kiểm tra các hop sau điểm TLS termination.
- Dùng HSTS cho website HTTPS khi phù hợp.
- Kiểm soát redirect, cookie, token và header nhạy cảm.
- Theo dõi handshake failure, certificate sắp hết hạn và phiên bản TLS không mong đợi.

TLS kết thúc tại reverse proxy không có nghĩa dữ liệu được mã hóa xuyên suốt đến backend. Nếu backend nằm qua một ranh giới mạng hoặc trust domain khác, cần xác định yêu cầu bảo vệ cho đoạn tiếp theo, chẳng hạn TLS hoặc mTLS nội bộ.

### 9.1. Downgrade và cấu hình fallback

Một số hệ thống cố gắng tự động chuyển sang giao thức hoặc cipher yếu hơn khi kết nối thất bại. Fallback có thể mở ra đường tấn công nếu đối thủ có thể can thiệp handshake hoặc ép client dùng chế độ cũ.

Cần cấu hình một tập giao thức được phép, loại bỏ lựa chọn lỗi thời, kiểm thử tương thích và có thời hạn kết thúc cho ngoại lệ. Không dùng tùy chọn "accept all" hoặc "insecure" trong production để giải quyết sự cố certificate.

### 9.2. TLS termination và ranh giới tin cậy

Sơ đồ minh họa:

~~~mermaid
flowchart LR
    C[Client] -->|TLS| E[Edge proxy]
    E -->|TLS or mTLS| A[Application service]
    A -->|TLS| D[(Database)]
    A -->|TLS/mTLS| Q[Message broker]
    A -->|TLS| X[External provider]
    K[KMS/PKI] -.-> E
    K -.-> A
    K -.-> D
~~~

Mỗi đoạn có endpoint, certificate, trust anchor và owner riêng. Kiểm tra cả kết nối phụ trợ, health check, metrics và cổng quản trị. Một endpoint phụ không được bảo vệ có thể bỏ qua lớp TLS của đường chính.

## 10. Bảo vệ mật khẩu và thông tin xác thực

Mật khẩu người dùng không nên được lưu bằng mã hóa có thể giải mã hoặc hash nhanh thông thường. Hệ thống xác thực nên lưu password verifier bằng thuật toán chuyên dụng để làm chậm việc đoán mật khẩu, có salt riêng và tham số chi phí phù hợp.

Các lựa chọn thường dùng gồm Argon2id, scrypt, bcrypt hoặc PBKDF2 theo yêu cầu nền tảng và tiêu chuẩn tuân thủ. Cần theo dõi khuyến nghị hiện hành của thư viện và tổ chức. Không tự đặt tham số quá thấp chỉ để tăng tốc đăng nhập.

### 10.1. Salt, pepper và tham số chi phí

- Salt phải được tạo ngẫu nhiên, riêng cho mỗi mật khẩu và lưu cùng password verifier.
- Pepper là bí mật bổ sung tùy kiến trúc, phải được lưu tách khỏi cơ sở dữ liệu mật khẩu.
- Tham số chi phí cần đủ cao để tăng chi phí đoán ngoại tuyến nhưng không làm hệ thống dễ bị DoS.
- Khi người dùng đăng nhập thành công, có thể nâng cấp verifier sang tham số mạnh hơn.
- Không ghi mật khẩu, password verifier đầy đủ hoặc pepper vào log.

SHA-256 đơn lẻ không phải password hashing scheme. Hash nhanh cho phép attacker thử số lượng lớn mật khẩu khi có bản sao database.

### 10.2. Token, session và API key

Token thường là bearer credential: bất kỳ ai sở hữu token có thể sử dụng nó trong phạm vi được cấp. Vì vậy:

- Dùng token có thời hạn ngắn phù hợp với mục đích.
- Giới hạn audience, scope, tenant và loại thao tác.
- Bảo vệ refresh token và có cơ chế revoke.
- Không đặt token trong URL hoặc log.
- Không chia sẻ API key giữa nhiều ứng dụng hoặc môi trường.
- Cấp key riêng cho từng đối tác, endpoint hoặc workload.
- Xác minh chữ ký, issuer, audience, expiry và token type.
- Không tin claim chỉ vì token có định dạng JWT; phải xác minh chữ ký và chính sách.
- Có quy trình phát hiện và thay thế token bị lộ.

## 11. Chữ ký số, MAC và xác thực thông điệp

Chữ ký số dùng private key để ký và public key để xác minh. MAC dùng secret chung để xác thực thông điệp giữa các bên cùng nắm khóa. HMAC là một cấu trúc MAC phổ biến dựa trên hash mật mã.

Khi thiết kế xác thực thông điệp, cần quy định rõ:

- Byte sequence nào được ký; cách chuẩn hóa dữ liệu.
- Thuật toán và key identifier nào được chấp nhận.
- Ngữ cảnh, mục đích và đối tượng nhận của chữ ký.
- Cách xác minh thời hạn, nonce hoặc sequence để chống replay.
- Cách quản lý và thu hồi khóa.
- Cách xử lý signature invalid và thông báo lỗi.
- Cách bảo toàn provenance qua proxy, queue hoặc broker.

Không ký một phần dữ liệu nhưng lại dùng các trường không được ký để quyết định quyền. Với JSON hoặc dữ liệu có nhiều biểu diễn tương đương, cần canonicalization hoặc một định dạng ký đã được chuẩn hóa để tránh khác biệt giữa bên ký và bên xác minh.

### 11.1. Xác minh chữ ký

Bên nhận cần từ chối khi chữ ký sai, khóa không đáng tin, thuật toán ngoài allowlist, key usage không phù hợp hoặc nội dung đã thay đổi. Không tự động thử thuật toán khác sau khi chữ ký thất bại.

Chữ ký hợp lệ chỉ chứng minh dữ liệu được ký bằng khóa tương ứng và không bị thay đổi theo phép kiểm tra. Ứng dụng vẫn phải xác minh quyền của signer, trạng thái nghiệp vụ, thời hạn, audience và nguồn cấp khóa.

### 11.2. Ký artifact và chuỗi cung ứng

Đối với package, container image, firmware và bản phát hành, chữ ký cần gắn với danh tính signer, quy trình build, nguồn artifact và metadata provenance. Bảo vệ private signing key trong HSM hoặc dịch vụ ký có kiểm soát; giới hạn ai có thể yêu cầu ký và audit mọi lần ký.

Không chấp nhận artifact chỉ vì có file chữ ký. Cần xác minh chữ ký, trust root, signer identity, policy phát hành và artifact digest đúng với nội dung được triển khai.

## 12. Mã hóa dữ liệu lưu trữ và bản sao

Mã hóa at rest bảo vệ dữ liệu khi thiết bị, volume hoặc bản sao bị truy cập ngoài dự kiến. Phải xác định rõ lớp nào mã hóa và ai có quyền giải mã.

Các lớp cần xem xét:

- Database tablespace, volume hoặc field-level encryption.
- Object storage, file share và file export.
- Cache, search index, temporary file và spool directory.
- Backup, snapshot, replica, archive và disaster recovery copy.
- Laptop, thiết bị di động, removable media và thiết bị edge.
- Log, trace, analytics warehouse và data lake.

Mã hóa volume không nhất thiết bảo vệ dữ liệu khỏi ứng dụng có quyền đọc volume. Field-level encryption có thể giảm khả năng đọc dữ liệu ở một số tầng nhưng làm tăng độ phức tạp tìm kiếm, rotation và xử lý khóa. Chọn lớp mã hóa theo threat model và yêu cầu truy cập.

### 12.1. Bản sao lưu

Bản sao lưu phải được bảo vệ bằng khóa và quyền truy cập phù hợp. Cần tách quyền quản trị backup khỏi quyền quản trị dữ liệu production, kiểm soát việc restore và kiểm tra khóa có thể sử dụng khi phục hồi.

Nếu backup được mã hóa bằng một khóa duy nhất không có bản sao phục hồi an toàn, mất khóa có thể khiến dữ liệu không thể khôi phục. Ngược lại, nếu khóa backup được lưu chung với backup và cùng quyền truy cập, attacker có thể lấy cả hai.

### 12.2. Xóa dữ liệu và crypto-erasure

Crypto-erasure là phương pháp làm dữ liệu mã hóa không thể giải mã bằng cách hủy hoặc thu hồi an toàn khóa cần thiết. Phương pháp này chỉ đáng tin khi mọi bản sao khóa, DEK đã bọc, replica, cache và bản export được xử lý đúng. Xóa một alias trong KMS không chứng minh tất cả bản sao khóa đã biến mất.

Cần xác định thời gian lưu giữ, yêu cầu legal hold, bản sao lưu, bản sao downstream và bằng chứng hủy theo chính sách.

## 13. Quản lý secret trong ứng dụng và pipeline

Secret gồm mật khẩu dịch vụ, API key, token, private key, database credential và bootstrap credential. Secret có thể bị lộ trong source code, image, CI logs, command history, biến môi trường, file cấu hình hoặc crash dump.

Kiểm soát cần áp dụng:

- Lưu secret trong secret manager hoặc KMS được phê duyệt.
- Không commit secret vào repository; dùng secret scanning và pre-commit/CI checks.
- Không nhúng secret trong container image hoặc package.
- Cấp secret lúc runtime theo workload identity và quyền tối thiểu.
- Tách secret theo môi trường và dịch vụ.
- Giới hạn ai có thể đọc, cập nhật hoặc export secret.
- Dùng secret ngắn hạn hoặc tự động xoay vòng khi có thể.
- Che secret trong log, error message và trace.
- Có quy trình revoke và thay thế khi phát hiện lộ.
- Kiểm tra secret còn tồn tại trong lịch sử repository, artifact và bản sao.

Xóa một dòng secret khỏi commit mới không loại bỏ secret khỏi lịch sử Git hoặc artifact đã phát hành. Khi secret đã bị lộ, cần coi nó là compromised và thay thế theo quy trình; việc rewrite history chỉ là bước vệ sinh bổ sung.

## 14. Sai lầm triển khai mật mã

Một số lỗi phổ biến xuất phát từ việc gọi API sai, xử lý lỗi không đúng hoặc bỏ qua các thuộc tính mà thư viện yêu cầu.

### 14.1. Dùng thuật toán tự chế

Tự tạo cipher, tự trộn hash và encryption hoặc thiết kế giao thức riêng có thể tạo ra lỗ hổng khó nhận ra. Dùng thư viện mật mã đã được duy trì và API cấp cao. Nếu cần wrapper, chỉ chuẩn hóa cách sử dụng chứ không thay đổi thuật toán.

### 14.2. Dùng chế độ mã hóa không xác thực

Mã hóa chỉ bảo vệ nội dung khỏi đọc lén. Nếu không có cơ chế toàn vẹn, attacker có thể sửa ciphertext và tạo tác động lên dữ liệu giải mã. Ưu tiên AEAD hoặc một cấu trúc đã được thiết kế và kiểm chứng.

### 14.3. Dùng lại nonce hoặc IV

Dùng lại nonce trong chế độ yêu cầu tính duy nhất có thể làm lộ thông tin hoặc cho phép giả mạo. Thiết kế cơ chế cấp nonce có kiểm soát trên toàn bộ instance sử dụng cùng khóa. Theo dõi rotation và trạng thái bộ đếm sau restart/restore.

### 14.4. Không kiểm tra kết quả xác minh

Không được tiếp tục xử lý khi tag, MAC, chữ ký hoặc certificate validation thất bại. Kiểm tra kết quả ở mọi nhánh và tránh fallback sang chế độ không xác thực.

### 14.5. So sánh thời gian không an toàn

Khi so sánh MAC hoặc token secret, dùng hàm constant-time được thư viện cung cấp nếu phù hợp. So sánh thông thường có thể làm lộ thông tin qua thời gian phản hồi trong một số bối cảnh.

### 14.6. Lộ thông tin qua lỗi và side channel

Thông báo lỗi khác nhau cho padding, tag, key ID hoặc trạng thái giải mã có thể tạo oracle. Cần thống nhất phản hồi bên ngoài, giới hạn tốc độ và giữ chi tiết chẩn đoán trong log được bảo vệ. Xem xét side channel về thời gian, cache, điện năng hoặc truy cập bộ nhớ khi hệ thống xử lý khóa và dữ liệu có giá trị cao.

### 14.7. Không bảo vệ plaintext sau giải mã

Sau khi giải mã, dữ liệu có thể xuất hiện trong bộ nhớ, file tạm, log hoặc telemetry. Giảm thời gian tồn tại của plaintext, giới hạn quyền truy cập tiến trình, tránh dump bộ nhớ không cần thiết và xóa dữ liệu nhạy cảm khỏi vùng nhớ khi nền tảng hỗ trợ đáng tin cậy.

## 15. Lỗi giao thức và cấu hình thường gặp

| Lỗi | Cách phát hiện | Cách xử lý |
|---|---|---|
| HTTP cho dữ liệu nhạy cảm | Quan sát endpoint và luồng thực tế trong môi trường được duyệt. | Chuyển sang HTTPS và bảo vệ mọi hop. |
| TLS lỗi thời | Kiểm tra cấu hình endpoint và handshake. | Loại bỏ phiên bản/cipher yếu. |
| Certificate không được xác minh | Rà soát client code và cấu hình trust. | Bật chain, SAN/hostname và expiry validation. |
| Private key dùng chung | Đối chiếu key ID, fingerprint và inventory. | Tách key theo service/môi trường và rotate. |
| Secret hardcode | Secret scanning và kiểm tra artifact. | Thu hồi, cấp lại, chuyển sang secret manager. |
| Token không có audience phù hợp | Kiểm tra claim và policy của resource server. | Ràng buộc audience và scope. |
| Không chống replay | Kiểm thử request/message lặp. | Nonce, expiry, sequence hoặc idempotency phù hợp. |
| Bỏ qua lỗi giải mã | Kiểm tra nhánh lỗi và phản hồi. | Fail closed và xử lý an toàn. |
| Khóa không xoay vòng | Kiểm tra tuổi khóa và audit. | Lập rotation plan và thu hồi khóa cũ. |
| Backup thiếu khóa phục hồi | Restore test trong môi trường được duyệt. | Bảo vệ bản sao khóa và quy trình recovery. |

## 16. Tích hợp mật mã trong hệ thống phân tán

Một request có thể đi qua gateway, service, broker, worker, database và nhà cung cấp. Mỗi hop có thể sử dụng danh tính, khóa và giao thức khác nhau.

Sơ đồ luồng tham chiếu:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant G as API Gateway
    participant A as Application
    participant K as KMS
    participant D as Database
    participant Q as Message Broker
    U->>G: HTTPS request
    G->>G: Verify server/client identity
    G->>A: TLS or mTLS request
    A->>A: Authenticate and authorize
    A->>K: Request data key operation
    K-->>A: Wrapped key or authorized result
    A->>A: AEAD encrypt sensitive fields
    A->>D: Store ciphertext and key metadata
    A->>Q: Publish authenticated event
    Q-->>A: Acknowledge
    A-->>U: Response over protected channel
~~~

Không nên chuyển nguyên một khóa hoặc token qua tất cả các hop. Mỗi dịch vụ chỉ nhận credential và dữ liệu cần cho chức năng của nó. Nếu cần delegation, xác định actor, subject, audience và scope.

Với message bất đồng bộ, cần giữ metadata provenance và kiểm tra chữ ký/MAC theo thiết kế. Consumer không được tin message chỉ vì nó đi qua broker nội bộ. Với nhà cung cấp bên ngoài, đánh giá endpoint, chứng thư, cách ký request, scope token, lưu giữ dữ liệu và quy trình xử lý sự cố.

## 17. Kiểm thử cryptographic failure

Kiểm thử phải xác minh hành vi bảo mật trong môi trường và phạm vi được phê duyệt. Dùng test identity, test key và dữ liệu giả lập. Không thử giải mã dữ liệu production, trích xuất private key thật hoặc làm thay đổi trust root production khi chưa được cấp phép.

### 17.1. Thuật toán và cấu hình

- Endpoint từ chối giao thức hoặc cipher ngoài allowlist.
- Client xác minh certificate chain và hostname.
- Certificate hết hạn hoặc không đúng SAN bị từ chối.
- Client không chấp nhận certificate từ CA không tin cậy.
- Downgrade không thể đưa kết nối về chế độ yếu.
- API không tiếp tục khi xác minh MAC, signature hoặc AEAD tag thất bại.

### 17.2. Khóa và nonce

- Khóa được tạo bằng CSPRNG.
- Mỗi mục đích và môi trường có key scope riêng.
- Nonce đáp ứng yêu cầu của thuật toán và không bị lặp trong test.
- Restart/scale/restore không làm bộ đếm nonce quay lại giá trị cũ.
- Quyền encrypt/decrypt/sign/unwrap được giới hạn.
- Rotation tạo khóa mới và dừng sử dụng khóa cũ theo kế hoạch.
- Revocation làm credential không còn được chấp nhận.

### 17.3. Mật khẩu và token

- Password verifier dùng KDF chuyên dụng, salt riêng và tham số chi phí được phê duyệt.
- Token sai issuer, audience, signature, expiry hoặc scope bị từ chối.
- Token bị thu hồi hoặc hết hạn không thể tiếp tục sử dụng theo policy.
- Secret không xuất hiện trong log, trace, URL hoặc error response.
- Refresh token và API key có quy trình rotate/revoke.

### 17.4. Dữ liệu và backup

- Ciphertext bị sửa đổi không được giải mã thành dữ liệu được chấp nhận.
- AAD không khớp làm thao tác thất bại.
- Backup được mã hóa và chỉ vai trò được cấp mới có thể restore.
- Quy trình recovery có thể truy cập khóa cần thiết mà không mở rộng quyền quá mức.
- Bản export, cache và file tạm được kiểm tra theo data lifecycle.

### 17.5. Kiểm thử giới hạn

Dừng kiểm thử khi thao tác có thể làm hỏng dữ liệu thật, khóa production, trust root, dịch vụ xác thực hoặc hệ thống thanh toán; khi phát hiện dữ liệu ngoài scope; hoặc khi kiểm thử có nguy cơ gây gián đoạn. Ghi lại môi trường, test key identifier, endpoint, thuật toán, phiên bản, thời điểm và correlation ID. Không lưu secret hoặc private key trong báo cáo.

## 18. Giám sát và phát hiện dấu hiệu bất thường

Telemetry cần cho phép truy vết việc sử dụng khóa mà không làm lộ khóa. Nên ghi key ID, principal, operation, resource scope, policy decision, kết quả và correlation ID.

Các tín hiệu cần theo dõi:

- Nhiều lần decrypt, unwrap hoặc sign bất thường.
- Một workload sử dụng khóa ngoài baseline.
- Truy cập KMS từ môi trường hoặc danh tính mới.
- Thay đổi policy, key alias, trust bundle hoặc CA.
- Certificate sắp hết hạn, gia hạn thất bại hoặc chứng thư bị thu hồi.
- TLS handshake failure tăng đột biến hoặc xuất hiện phiên bản không mong đợi.
- Tăng password verification failure hoặc credential reset bất thường.
- Token có audience sai hoặc signature validation thất bại.
- Nhiều lỗi AEAD tag/MAC/signature trong một khoảng thời gian ngắn.
- Secret scanning phát hiện khóa hoặc token trong repository/artifact.
- Backup không thể xác minh hoặc restore do thiếu khóa.
- Khối lượng dữ liệu giải mã tăng bất thường.

Không ghi raw key, token, mật khẩu hoặc plaintext nhạy cảm. Log cần được bảo vệ khỏi sửa đổi, giới hạn quyền đọc và có retention phù hợp. Metric label không nên chứa token hoặc định danh cá nhân thô.

## 19. Ứng phó khi khóa hoặc mật mã bị xâm phạm

Khi nghi ngờ private key, secret hoặc khóa mã hóa bị lộ, cần coi đây là sự cố bảo mật có thể ảnh hưởng đến dữ liệu và danh tính đã được bảo vệ bởi khóa đó.

### 19.1. Khoanh vùng

1. Xác định key ID, loại khóa, owner, mục đích và hệ thống sử dụng.
2. Xác định thời điểm có thể bị lộ và các nguồn có thể chứa bản sao.
3. Chặn hoặc giới hạn thao tác sử dụng khóa theo incident policy.
4. Thu hồi certificate, token hoặc credential bị ảnh hưởng.
5. Giữ audit log, KMS event, deployment record và evidence liên quan.
6. Kiểm tra các workload, môi trường và đối tác dùng chung khóa.
7. Đánh giá dữ liệu đã được giải mã, ký hoặc xác thực trong khoảng thời gian bị ảnh hưởng.

### 19.2. Thay khóa và phục hồi

- Tạo khóa mới từ nguồn mật mã an toàn.
- Cấp certificate/token mới và cập nhật trust policy.
- Xoay vòng secret ở mọi nơi sử dụng.
- Re-encrypt dữ liệu nếu khóa mã hóa dữ liệu đã bị lộ và rủi ro yêu cầu.
- Thu hồi khóa cũ sau khi xác định khả năng phục hồi và yêu cầu lưu giữ.
- Kiểm tra backup, replica, cache và downstream copy.
- Cập nhật inventory, owner, rotation schedule và cảnh báo.
- Xem xét dữ liệu đã bị đọc hoặc giả mạo; thay khóa không thể thu hồi bản sao plaintext mà đối thủ đã lấy.

### 19.3. Khi CA hoặc trust root bị xâm phạm

Đây có thể là sự cố có phạm vi lớn vì chứng thư giả có thể được cấp và được các hệ thống tin cậy chấp nhận. Cần xác định CA/issuer bị ảnh hưởng, dừng cấp phát theo quy trình, thu hồi hoặc thay trust anchor, phát hành lại chứng thư hợp lệ, cập nhật trust bundle và xác minh tất cả service peer.

Không xóa log hoặc certificate cũ trước khi bảo toàn bằng chứng phục vụ điều tra. Không chỉ thay private key của một endpoint nếu root hoặc intermediate CA có thể đã bị xâm phạm.

## 20. Ví dụ: thiết kế mã hóa dữ liệu khách hàng

Một ứng dụng lưu thông tin định danh khách hàng và cần chia sẻ một số thuộc tính với dịch vụ xử lý đơn hàng. Thiết kế có thể dùng envelope encryption:

1. Ứng dụng xác thực workload và người dùng theo policy.
2. Ứng dụng yêu cầu KMS tạo hoặc cấp quyền sử dụng DEK.
3. DEK mã hóa trường nhạy cảm bằng AEAD.
4. Metadata tenant, record type và schema version được đưa vào AAD.
5. DEK được bọc bởi KEK và lưu cùng ciphertext dưới dạng wrapped key.
6. Database chỉ lưu ciphertext, key version và metadata cần thiết.
7. Dịch vụ đọc dữ liệu phải có quyền unwrap phù hợp và kiểm tra tenant/resource.
8. Log chỉ ghi key ID, principal, operation và kết quả; không ghi khóa hoặc plaintext.
9. Khi rotation, hệ thống ghi dữ liệu mới bằng key version mới và xử lý dữ liệu cũ theo kế hoạch.
10. Khi service ngừng hoạt động, thu hồi quyền KMS, secret và certificate liên quan.

Ví dụ metadata minh họa:

~~~yaml
cryptographic_record:
  algorithm_profile: approved-aead-profile
  key_reference: kms://customer-data/dek-version-7
  key_version: 7
  nonce: stored-per-record
  authentication_tag: stored-with-ciphertext
  associated_data:
    tenant_id: tenant-identifier
    record_type: customer-profile
    schema_version: 3
  access:
    allowed_workload: customer-profile-service
    operation: decrypt
    tenant_binding: required
  lifecycle:
    rotation_policy: managed
    audit: required
~~~

Đây là cấu trúc minh họa để mô tả metadata và policy. Nó không phải schema chuẩn của một KMS cụ thể. Nonce phải tuân theo yêu cầu của thuật toán được chọn; key reference không được chứa secret; và AAD phải được tạo từ nguồn đáng tin cậy để tránh attacker thay đổi metadata.

## 21. Tình huống thực hành

Một dịch vụ nội bộ mã hóa dữ liệu khách hàng trước khi lưu vào object storage. Nhóm vận hành phát hiện private key được đóng gói trong container image, client TLS bỏ qua lỗi certificate trong môi trường staging và một số bản ghi mới không giải mã được sau khi dịch vụ scale ngang.

Hãy phân tích:

1. Những tài sản mật mã và luồng dữ liệu nào cần kiểm kê?
2. Việc private key nằm trong image tạo ra rủi ro nào với registry, build pipeline và mọi instance?
3. Vì sao bỏ qua certificate validation có thể khiến staging trở thành đường tấn công?
4. Những nguyên nhân nào có thể làm bản ghi không giải mã được khi scale ngang, đặc biệt liên quan đến nonce, key version hoặc metadata?
5. Cần phân biệt lỗi nonce, lỗi tag, sai AAD và sai key như thế nào mà không tạo oracle giải mã?
6. Cần thu hồi và thay thế khóa nào, theo thứ tự nào?
7. Cần kiểm tra image cũ, artifact, cache, backup và log ra sao?
8. Những test nào cần bổ sung trước khi triển khai lại?

Một hướng xử lý phù hợp là cô lập image có secret, thu hồi private key đã lộ, cấp credential runtime qua secret manager hoặc KMS, bật xác minh certificate đầy đủ, kiểm tra cơ chế tạo nonce trên mọi instance, xác minh key version/AAD và thử khôi phục dữ liệu trong môi trường cô lập. Sau đó đánh giá các bản ghi đã tạo, thay khóa theo kế hoạch và thêm kiểm thử cho restart, scale, restore và lỗi xác minh.

## 22. Quy trình rà soát cryptographic failure

Có thể dùng quy trình sau cho một ứng dụng hoặc nhóm dịch vụ:

1. Xác định dữ liệu, mức nhạy cảm, thời gian cần bảo vệ và chủ sở hữu.
2. Vẽ data flow qua client, gateway, service, broker, database, backup và vendor.
3. Liệt kê thuật toán, giao thức, thư viện, certificate, key, secret và nơi lưu.
4. Xác định mục tiêu của từng cơ chế: confidentiality, integrity, authentication hay signature.
5. Kiểm tra thuật toán, tham số, key size, nonce/IV, salt và CSPRNG.
6. Kiểm tra TLS, certificate chain, hostname, SAN, trust bundle và downgrade policy.
7. Rà soát KMS/HSM, quyền sử dụng khóa, key separation, rotation và revocation.
8. Kiểm tra password hashing, token, API key và secret distribution.
9. Kiểm tra dữ liệu at rest, backup, export, cache, log và file tạm.
10. Xác minh signature, MAC, AEAD tag và chống replay.
11. Kiểm tra dependency, phiên bản thư viện và quy trình cập nhật.
12. Thực hiện negative test trong scope và kiểm tra xử lý lỗi.
13. Rà soát audit, alert, incident response và recovery.
14. Ghi nhận rủi ro, chủ sở hữu, mức ưu tiên và thời hạn khắc phục.
15. Cập nhật inventory khi thuật toán, khóa, endpoint, dữ liệu hoặc vendor thay đổi.

### Bảng bằng chứng rà soát

| Hạng mục | Tiêu chí | Bằng chứng cần thu thập |
|---|---|---|
| Data inventory | Dữ liệu nhạy cảm và bản sao đã được xác định. | Data flow, classification, retention. |
| Algorithm | Thuật toán được phê duyệt và đúng mục đích. | Crypto configuration, dependency docs. |
| Randomness | CSPRNG và nonce/salt đáp ứng yêu cầu. | Code review, API usage, test evidence. |
| Key management | Khóa có owner, scope, rotation và revoke. | KMS policy, audit events, key inventory. |
| PKI/TLS | Peer identity và certificate được xác minh. | TLS config, certificate chain, test results. |
| Passwords | Dùng password KDF và tham số phù hợp. | Password verifier metadata và configuration. |
| Integrity | MAC/signature/AEAD tag được xác minh. | Negative tests và error handling. |
| Storage | Data, backup, export và cache được bảo vệ. | Storage policy, restore test. |
| Secrets | Secret không nằm trong source/image/log. | Secret scan, image scan, CI evidence. |
| Monitoring | Hoạt động khóa và lỗi mật mã được theo dõi. | Audit, alerts, dashboard. |
| Recovery | Có thể thay khóa và khôi phục dữ liệu an toàn. | Rotation/recovery exercise. |

## 23. Những sai lầm thường gặp cần tránh

**Xem Base64 là mã hóa.** Base64 chỉ là biểu diễn dữ liệu; bất kỳ ai cũng có thể giải mã. Dùng mã hóa thực sự khi cần bảo mật nội dung.

**Dùng hash nhanh để lưu mật khẩu.** Hash tổng quát không làm chậm việc dò đoán đủ mức. Dùng password KDF được duy trì và tham số chi phí phù hợp.

**Tự tạo thuật toán hoặc protocol.** Một thiết kế nhìn đơn giản vẫn có thể sai ở nonce, padding, xác thực hoặc quản lý khóa. Dùng thư viện và giao thức chuẩn.

**Dùng chung khóa cho mọi môi trường.** Lộ khóa staging có thể ảnh hưởng production nếu cùng khóa. Tách khóa và quyền theo môi trường.

**Bỏ qua certificate validation.** Mã hóa vẫn có thể thiết lập tới máy chủ giả mạo. Xác minh chain, SAN/hostname, expiry và mục đích chứng thư.

**Chỉ mã hóa bản chính.** Export, backup, cache, log hoặc replica có thể chứa dữ liệu rõ. Theo dõi toàn bộ vòng đời và bản sao.

**Không có kế hoạch khôi phục khóa.** Mất khóa có thể làm dữ liệu không thể đọc. Bảo vệ recovery path và kiểm thử restore.

**Chỉ rotation định kỳ.** Khóa đã bị lộ cần revoke và thay ngay theo incident process. Rotation theo lịch không thay thế ứng phó sự cố.

**Bỏ qua thông tin lỗi.** Phản hồi khác nhau có thể tạo oracle hoặc tiết lộ nội bộ. Chuẩn hóa lỗi bên ngoài và bảo vệ log chẩn đoán.

**Tin chữ ký hợp lệ là đủ.** Cần xác minh signer, ngữ cảnh, audience, thời hạn và quyền. Chữ ký không thay thế authorization.

## 24. Tiêu chí hoàn thành

Một hệ thống có kiểm soát cryptographic failure khi có thể chứng minh:

- Dữ liệu và ranh giới cần bảo vệ đã được kiểm kê theo luồng.
- Mỗi cơ chế mật mã có mục đích rõ ràng và dùng đúng loại primitive.
- Thuật toán, tham số và thư viện phù hợp chính sách hiện hành.
- Khóa được tạo an toàn, tách mục đích, lưu trữ bảo vệ và cấp quyền tối thiểu.
- Nonce, IV, salt và entropy tuân thủ yêu cầu của thuật toán.
- TLS và certificate validation xác minh đúng danh tính hai đầu.
- Mật khẩu dùng password KDF chuyên dụng; token có audience, scope và expiry.
- Chữ ký, MAC và AEAD tag được xác minh trước khi sử dụng dữ liệu.
- Backup, export, cache, log và bản sao downstream được đưa vào phạm vi bảo vệ.
- Secret không bị nhúng trong source, image, artifact hoặc telemetry.
- Có quy trình rotation, revocation, recovery và hủy khóa.
- Có kiểm thử negative case và giám sát hoạt động mật mã.
- Có quy trình ứng phó khi khóa, CA, token hoặc dữ liệu bị xâm phạm.

Nếu không xác định được ai sở hữu khóa, khóa đang bảo vệ dữ liệu nào, dịch vụ nào có thể sử dụng hoặc cách thu hồi khi bị lộ, đó là khoảng trống cần được ưu tiên xử lý.

## Thuật ngữ cần nhớ

- **Cryptographic failure:** thất bại trong bảo vệ dữ liệu hoặc xác thực do thiếu, yếu, sai hoặc triển khai sai cơ chế mật mã.
- **CSPRNG:** bộ sinh số giả ngẫu nhiên an toàn cho mục đích mật mã.
- **Nonce:** giá trị dùng một lần theo yêu cầu của giao thức hoặc thuật toán.
- **IV:** tham số khởi tạo của một chế độ mật mã.
- **Salt:** giá trị ngẫu nhiên riêng cho từng đầu vào KDF, thường dùng khi lưu password verifier.
- **AEAD:** mã hóa có xác thực, bảo vệ nội dung và metadata liên quan.
- **AAD:** dữ liệu phụ không mã hóa nhưng được xác thực cùng ciphertext.
- **KDF:** hàm dẫn xuất khóa từ secret hoặc đầu vào khác.
- **HMAC:** cơ chế xác thực thông điệp dựa trên hash và secret chung.
- **PKI:** hạ tầng quản lý chứng thư và khóa công khai.
- **KMS:** dịch vụ quản lý khóa mật mã.
- **HSM:** phần cứng bảo mật dùng để bảo vệ và thực hiện thao tác với khóa.
- **DEK:** khóa mã hóa dữ liệu.
- **KEK:** khóa dùng để bảo vệ khóa khác.
- **Cryptoperiod:** khoảng thời gian khóa được phép sử dụng theo chính sách.
- **Crypto-erasure:** làm dữ liệu không thể giải mã bằng cách hủy khóa cần thiết.

