# Dùng primitive đã được kiểm chứng

Một đội phát triển muốn tạo tính năng đăng nhập nhanh. Họ có thể tự ghép mật khẩu, mã hóa, token và chữ ký từ những hàm có sẵn; hoặc có thể sử dụng một cơ chế xác thực tiêu chuẩn, thư viện được bảo trì và cấu hình phù hợp. Phương án thứ nhất đôi khi trông ngắn gọn, nhưng một chi tiết nhỏ như **dùng số ngẫu nhiên không an toàn**, **không kiểm tra đối tượng nhận token** hoặc **tái sử dụng nonce** có thể phá vỡ toàn bộ bảo vệ.

Trong nguyên tắc **economy of mechanism** (cơ chế đơn giản, gọn và dễ kiểm chứng), “đơn giản” không có nghĩa là tự viết mọi thứ ít dòng nhất. Một thiết kế thường **đơn giản hơn về lập luận an toàn** khi dùng những khối chức năng đã được nghiên cứu, có hợp đồng rõ, ít trạng thái đặc biệt và ít trường hợp ngoại lệ, thay vì xây một giao thức riêng với nhiều giả định ẩn.

**Dùng primitive đã được kiểm chứng** nghĩa là ưu tiên những thuật toán, giao thức, thư viện và cơ chế bảo vệ có đặc tính đã được phân tích rộng rãi, được triển khai đúng mục đích và có bằng chứng phù hợp với yêu cầu hệ thống. Tuy nhiên, **không một primitive nào tự bảo đảm toàn bộ hệ thống an toàn**: lựa chọn sai, cấu hình sai, ghép các primitive không đúng hoặc bỏ qua phân quyền ở ranh giới tin cậy đều có thể gây lỗ hổng.

Bài học liên hệ trực tiếp đến mục tiêu của secure design: **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, xác định ranh giới tin cậy và giảm bề mặt tấn công trước khi triển khai**.

## 1. Primitive là gì, và “đã được kiểm chứng” nghĩa là gì?

Trong an toàn thông tin, **primitive** là khối cơ chế cơ bản thực hiện một nhiệm vụ xác định. Tùy ngữ cảnh, thuật ngữ có thể chỉ:

- **Primitive mật mã:** hàm băm mật mã, HMAC, mã hóa xác thực (AEAD), chữ ký số, bộ sinh số ngẫu nhiên mật mã, hàm dẫn xuất khóa hoặc hàm băm mật khẩu.
- **Giao thức bảo mật:** TLS, chuẩn xác thực/ủy quyền được triển khai bằng thư viện phù hợp. Giao thức không phải primitive mật mã đơn lẻ, nhưng là **cơ chế đã được chuẩn hóa** dùng để kết hợp nhiều primitive.
- **Cơ chế an toàn của nền tảng:** bộ truy vấn có tham số, API quản lý khóa, kiểm tra quyền theo tài nguyên, thư viện encode đầu ra theo ngữ cảnh, cơ chế phiên và chính sách cookie.

Việc nói “đã được kiểm chứng” **không có nghĩa chứng minh tuyệt đối không thể bị tấn công**. Nên phân biệt các tầng bằng chứng:

| Tầng | Đối tượng cần xem xét | Ví dụ câu hỏi |
|---|---|---|
| **Mô hình/thuật toán** | Đặc tính, giả định và giới hạn đã được nghiên cứu. | AEAD bảo vệ tính bí mật và xác thực dữ liệu trong điều kiện dùng key/nonce đúng không? |
| **Giao thức** | Cách kết hợp primitive, xác minh các bên và xử lý trạng thái. | TLS có xác minh danh tính máy chủ và cấm downgrade không phù hợp không? |
| **Thư viện/triển khai** | Chất lượng mã, API, bảo trì, bản vá và tính tương thích. | Thư viện có hướng dẫn dùng an toàn, test, quy trình xử lý lỗ hổng không? |
| **Tích hợp của sản phẩm** | Cấu hình, dữ liệu đầu vào, quyền, vận hành và trường hợp lỗi. | Token có được kiểm tra issuer/audience không? API có kiểm tra đúng tenant không? |

Một thuật toán tốt đi cùng thư viện không cập nhật, key bị lộ hoặc cấu hình bỏ xác thực vẫn là thiết kế không an toàn. Tương tự, “đạt chuẩn” hay “được nhiều người dùng” là tín hiệu có giá trị nhưng **không thay thế việc xác định mô hình đe dọa và dùng đúng API**.

## 2. Vì sao primitive tiêu chuẩn phù hợp với economy of mechanism?

### 2.1. Giảm logic bảo mật tự chế

Mỗi giao thức tự đặt ra nhiều câu hỏi: phân biệt bản tin cũ/mới thế nào, chống replay ra sao, xử lý timeout ra sao, chọn thuật toán thế nào, xác thực danh tính thế nào, lỗi có tiết lộ thông tin không? Khi tự phát minh, nhóm phải tự trả lời và kiểm chứng toàn bộ.

Dùng giao thức và API đã được nghiên cứu giúp nhóm tập trung vào **quyền nghiệp vụ, dữ liệu và ranh giới tin cậy** thay vì phân tích lại những vấn đề mật mã cơ bản.

### 2.2. Giảm số cách thực hiện cùng một kiểm soát

Nếu năm dịch vụ tự viết năm cách ký và xác minh token, rất dễ có một cách quên kiểm tra thời hạn, một cách cho đổi thuật toán và một cách chấp nhận token dành cho dịch vụ khác. Dùng thư viện chuẩn cùng chính sách xác minh thống nhất giúp giảm biến thể khó bảo trì.

**Nhưng tránh một điểm thất bại chung:** không đặt tất cả quyền bảo mật vào một flag “disableSecurity” hoặc một tài khoản quản trị duy nhất. Có thể chuẩn hóa thư viện và vẫn **phân tách quyền thực thi, cấu hình và kiểm soát tại từng tầng**.

### 2.3. Giúp đánh giá và kiểm thử khả thi

Một thiết kế có hợp đồng rõ như “token chỉ hợp lệ nếu chữ ký, issuer, audience và thời hạn đều hợp lệ” dễ đưa vào test hơn một thuật toán token tự tạo có ngoại lệ ngầm. API cung cấp trực tiếp các thao tác có giới hạn, như **encrypt/decrypt authenticated** hoặc **parameterized query**, còn giúp giảm trường hợp lập trình viên dùng sai.

### 2.4. Không đánh đồng ít code với ít rủi ro

| Phương án nhìn có vẻ đơn giản | Vấn đề ẩn | Cơ chế dễ kiểm chứng hơn |
|---|---|---|
| Lưu SHA-256 trực tiếp của mật khẩu. | Tốc độ băm quá nhanh để chống dò mật khẩu ngoại tuyến, thiếu cơ chế chi phí phù hợp. | Argon2id hoặc cơ chế password hashing phù hợp có salt và cấu hình được quản lý. |
| Tự mã hóa bằng XOR hoặc ghép AES với checksum tự tạo. | Không có bảo đảm xác thực, key/nonce sai, không phân tích được tính an toàn của tổ hợp. | AEAD được thư viện hỗ trợ, như AES-GCM hoặc ChaCha20-Poly1305. |
| Tự tạo token bằng Base64 của ID và vai trò. | Base64 chỉ là mã hóa biểu diễn, không chống sửa/giả mạo. | Phiên do máy chủ quản lý hoặc token có chữ ký được xác minh bằng thư viện tiêu chuẩn. |
| Tự tạo một hàm escape chung cho SQL, HTML và URL. | Mỗi ngữ cảnh có quy tắc khác, dễ bỏ sót ký tự nguy hiểm. | Parameterized SQL, output encoding và API an toàn theo từng ngữ cảnh. |
| Tự cài logic HTTPS và bỏ kiểm tra chứng chỉ khi gặp lỗi. | Mất xác minh danh tính máy chủ, dễ bị tấn công trung gian. | TLS stack được bảo trì với kiểm tra chứng chỉ và hostname đúng. |

Tư duy cốt lõi: **không tự mở rộng phạm vi bài toán mật mã hoặc phân tích bảo mật nếu đã có cơ chế phù hợp được kiểm chứng tốt**.

## 3. Danh mục primitive và cơ chế nên ưu tiên

| Nhu cầu | Primitive/cơ chế thường phù hợp | Điều kiện dùng đúng | Anti-pattern cần tránh |
|---|---|---|---|
| Sinh token bí mật, nonce hoặc khóa | **CSPRNG** của hệ điều hành/thư viện mật mã. | Số bit ngẫu nhiên phù hợp, lưu trữ an toàn, vòng đời/token TTL rõ. | Dùng random cho mô phỏng/thống kê, thời gian hiện tại hoặc bộ đếm dễ đoán để tạo token. |
| Lưu mật khẩu người dùng | **Argon2id** được thư viện hỗ trợ; hoặc lựa chọn phù hợp như scrypt/bcrypt trong bối cảnh tương ứng. | Salt riêng cho từng mật khẩu, tham số chi phí được chọn và nâng cấp phù hợp. | Băm nhanh SHA-256/MD5 trực tiếp, tự thiết kế nhiều vòng hash. |
| Mã hóa dữ liệu cần bí mật và toàn vẹn | **AEAD**, ví dụ AES-GCM hoặc ChaCha20-Poly1305. | Nonce đúng quy tắc, không lặp dưới cùng key, xử lý tag, AAD và key lifecycle đúng. | Mã hóa không xác thực rồi tự ghép checksum; bỏ kiểm tra tag. |
| Xác thực thông điệp với khóa chung | **HMAC** bằng hàm băm phù hợp. | Key bí mật đủ mạnh, xác định chính xác thông điệp và bên nhận; so sánh an toàn. | Dùng hash không khóa như “chữ ký”; nối secret vào chuỗi tùy ý rồi hash. |
| Ký và xác minh bằng khóa bất đối xứng | Thuật toán chữ ký đã được chuẩn hóa như **Ed25519** hoặc thuật toán phù hợp yêu cầu tương thích. | Quản lý private key, miền ngữ cảnh ký, định dạng và chính sách nội dung. | Tự phát minh sơ đồ ký hoặc ký dữ liệu chưa được xác minh nghiệp vụ. |
| Kết nối mạng cần xác thực | **TLS** qua thư viện/hệ điều hành được bảo trì. | Kiểm tra chain, hostname, phiên bản/cipher được hỗ trợ và cấu hình trust store. | Tắt verify certificate hoặc tin mọi chứng chỉ để “chạy được”. |
| Đăng nhập và ủy quyền người dùng | **OIDC/OAuth** qua SDK phù hợp, phiên server-side hoặc token tiêu chuẩn. | Kiểm tra state/nonce/PKCE theo luồng, redirect URI, audience, issuer, scope và quyền theo đối tượng. | Tự tạo giao thức đăng nhập, dùng access token sai đối tượng nhận. |
| Truy vấn DB với đầu vào không đáng tin | **Prepared/parameterized statements**. | Bind dữ liệu làm tham số; identifier động chỉ từ allowlist; DB role tối thiểu. | Nối chuỗi SQL từ request hoặc tự escape bằng regex. |
| Hiển thị dữ liệu do user nhập | **Output encoding theo ngữ cảnh** và cơ chế template an toàn. | Phân biệt HTML text, attribute, URL, JavaScript; tránh bypass escaping. | Một hàm escape tự tạo dùng cho mọi ngữ cảnh. |
| Bảo vệ secret/key trong vận hành | **KMS/HSM/secret manager** với chính sách phù hợp. | Workload identity, quyền theo key/operation, audit và rotation. | Copy secret vào source code, image, log hoặc nhiều service không cần. |

Bảng này không có nghĩa **một thuật toán luôn tốt nhất** cho mọi hệ thống. Ví dụ, lựa chọn mật mã phải cân nhắc nền tảng, khả năng tương thích, yêu cầu tuân thủ, threat model, thông lượng và hỗ trợ thư viện. Điều bất biến là **đừng tự phát minh cơ chế yếu khi có lựa chọn phù hợp được nghiên cứu và bảo trì**.

## 4. Quy trình chọn primitive: bắt đầu từ thuộc tính cần bảo vệ

Trước khi chọn thư viện, người thiết kế cần xác định **tài sản, mục tiêu bảo mật, đối tượng tấn công và điều kiện vận hành**. “Cần bảo mật dữ liệu” là mô tả quá mơ hồ.

### Bước 1 — Nêu thuộc tính đầu ra

Ví dụ:

- Không ai thiếu quyền có thể đọc nội dung lưu trữ (**confidentiality**).
- Bên nhận phát hiện dữ liệu bị sửa đổi và biết nó gắn với khóa nào (**integrity/authenticity**).
- Một token reset mật khẩu không thể bị đoán trong thời gian hiệu lực (**unpredictability**).
- Mật khẩu đã lưu vẫn khó bị dò ngay cả khi database hash bị lộ (**password hashing resistance**).
- Một API chỉ trả hóa đơn thuộc tenant được cấp phép (**authorization**, không phải bài toán chỉ dùng mật mã).

### Bước 2 — Xác định môi trường và mô hình đối thủ

Dữ liệu ở trạng thái lưu trữ, truyền qua mạng hay đang xử lý? Kẻ tấn công có thể sửa ciphertext, đọc DB, gửi request tùy ý hoặc chiếm một workload? Hệ thống có cần kiểm soát thu hồi quyền gần như tức thời, xử lý tỷ lệ giao dịch lớn hoặc hoạt động trong môi trường có yêu cầu tuân thủ?

### Bước 3 — Chọn lớp trừu tượng cao nhất phù hợp

Nếu cần truyền dữ liệu an toàn, dùng **TLS** thay vì tự ghép mã hóa và ký ở tầng socket. Nếu cần lưu mật khẩu, dùng **password hashing API** thay vì tự điều chỉnh một hàm băm. Nếu chỉ cần xuất báo cáo được phân quyền, dùng **API nghiệp vụ hẹp** thay vì expose SQL engine.

Chọn lớp cao hơn giúp giảm số quyết định kỹ thuật bảo mật nhóm phải tự thực hiện.

### Bước 4 — Kiểm tra các tiền điều kiện và chế độ lỗi

Mỗi cơ chế có hợp đồng: key/nonce phải được quản lý thế nào; token phải xác minh claims gì; DB driver bind dữ liệu ra sao; phiên hết hạn và thu hồi ra sao; thư viện trả lỗi gì khi xác minh không thành công?

Nếu không thể đáp ứng tiền điều kiện, **đổi kiến trúc hoặc chọn một cơ chế khác**, không bỏ kiểm tra để chạy tiếp.

### Bước 5 — Ghi lại lựa chọn và bằng chứng

Lưu tên cơ chế, thư viện, phiên bản hỗ trợ, cấu hình bắt buộc, giới hạn, người sở hữu, test, phương án nâng cấp và rủi ro còn lại. Quyết định nên có khả năng được kiểm chứng lại khi threat model hoặc nền tảng thay đổi.

## 5. Ví dụ mật khẩu: tránh tự xây password hashing

Mật khẩu do con người chọn thường có entropy thấp hơn secret được sinh ngẫu nhiên. Hàm băm nhanh như SHA-256 **được thiết kế để tính toán nhanh**, nên không phù hợp sử dụng trực tiếp làm cơ chế lưu mật khẩu: kẻ tấn công có bản hash có thể thử rất nhiều mật khẩu mỗi giây.

Thay vào đó, nên dùng password hashing chuyên dụng có chi phí tính toán/bộ nhớ, ví dụ Argon2id; scrypt hoặc bcrypt có thể phù hợp trong những môi trường/giới hạn cụ thể. Cần:

1. **Salt ngẫu nhiên riêng cho từng mật khẩu**; thư viện tốt thường tự sinh và lưu salt trong chuỗi hash đã mã hóa thông số.
2. **Tham số chi phí phù hợp** với giới hạn máy chủ, mục tiêu chống dò và khả năng đáp ứng; đánh giá định kỳ.
3. **Hash và verify qua API cùng thư viện**, không tự lưu mật khẩu plaintext hoặc tự viết hàm so sánh.
4. **Rehash khi cần** sau khi người dùng đăng nhập thành công, để tăng tham số theo khả năng mới.
5. **Giới hạn đăng nhập và bảo vệ luồng reset**, vì password hashing chỉ giải quyết một phần threat model.

Ví dụ Python với thư viện Argon2 (minh họa, cần xử lý vận hành đầy đủ):

~~~python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError

hasher = PasswordHasher()  # Tham số cụ thể cần được chọn theo môi trường.

def hash_new_password(password: str) -> str:
    return hasher.hash(password)  # Thư viện sinh salt và lưu metadata.

def verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        return bool(hasher.verify(stored_hash, candidate))
    except (VerifyMismatchError, VerificationError):
        return False

# Sau khi verify thành công, ứng dụng có thể xem
# hasher.check_needs_rehash(stored_hash) để nâng cấp tham số.
~~~

Đoạn code **không phải giải pháp xác thực hoàn chỉnh**: cần quản lý user, khóa phiên, rate limit, MFA khi phù hợp, phản hồi tránh dò tài khoản, chính sách reset và bảo vệ database. Nếu mật khẩu bị thay đổi, chuỗi hash mới phải được lưu bằng giao dịch phù hợp. Các giới hạn độ dài đầu vào cũng cần được thiết kế để tránh lạm dụng tài nguyên.

**Không nhầm salt với pepper:** salt không phải secret; pepper là bí mật bổ sung do hệ thống quản lý và nếu dùng thì cần quy trình riêng để bảo vệ/luân chuyển. Pepper không thay thế Argon2id hay salt và có thể tăng độ phức tạp vận hành.

## 6. Ví dụ mã hóa: dùng AEAD, không tự ghép các bước

Khi cần lưu trữ một đối tượng nhạy cảm, ứng dụng có thể muốn **bí mật và phát hiện sửa đổi**. AEAD (Authenticated Encryption with Associated Data) được thiết kế để cung cấp cả hai thuộc tính cho phần plaintext được mã hóa, với những tiền điều kiện cụ thể.

Ví dụ cơ chế phổ biến: **AES-GCM** hoặc **ChaCha20-Poly1305** qua thư viện được bảo trì. Các yếu tố phải xem cùng nhau:

- **Key:** được tạo bằng nguồn an toàn, lưu ở miền tin cậy và có chính sách cấp quyền, rotation, ngừng dùng.
- **Nonce:** phải tuân thủ yêu cầu của thuật toán. Với AES-GCM, **không được lặp nonce với cùng key**; một lựa chọn phổ biến là nonce 96 bit có chiến lược sinh phù hợp với tải và số thông điệp. Đừng tự ghép từ timestamp dễ trùng.
- **Ciphertext và authentication tag:** không sử dụng plaintext cho đến khi việc xác minh tag thành công; không xử lý dữ liệu như hợp lệ khi tag sai.
- **AAD (additional authenticated data):** có thể ràng buộc tenant, loại bản ghi hoặc phiên bản định dạng với dữ liệu mã hóa để ngăn tráo ngữ cảnh, miễn là hai phía thống nhất cách biểu diễn AAD.
- **Giới hạn thông điệp và vòng đời key:** cần xét số lượng lần mã hóa, giới hạn của mode và kế hoạch rotation theo hướng dẫn thư viện/chuẩn tương ứng.

Ví dụ mã giả ở mức API:

~~~text
Input:
  verifiedTenantId, recordId, plaintext, activeKey

aad = canonicalEncode(verifiedTenantId, recordId, schemaVersion)
nonce = generateNonceAccordingToAEADContract(activeKey)
ciphertext, tag = AEAD.encrypt(activeKey, nonce, plaintext, aad)

Lưu: keyId, schemaVersion, nonce, ciphertext, tag

Khi đọc:
  - xác thực người gọi và quyền trên recordId/tenant;
  - lấy đúng keyId và AAD theo metadata tin cậy;
  - AEAD.decrypt + xác minh tag;
  - chỉ trả plaintext khi xác minh và phân quyền đều thành công.
~~~

**Lưu ý:** mã giả không hướng dẫn tự triển khai AES-GCM; nó mô tả các tham số và ràng buộc của thư viện. Trong thực tế, nhiều thư viện gói tag vào ciphertext hoặc sử dụng định dạng riêng; cần làm theo đúng API và kiểm tra dữ liệu đầu vào.

**Sai lầm nghiêm trọng:** tái sử dụng nonce dưới cùng key; bỏ tag khi giải mã; dùng khóa riêng cho nhiều mục đích không được đánh giá; mã hóa nhưng không phân quyền người gọi API giải mã. AEAD bảo vệ dữ liệu trước một số kiểu sửa đổi, **không tự ngăn chủ thể có quyền Decrypt đọc dữ liệu ngoài phạm vi nghiệp vụ**.

## 7. Token, phiên đăng nhập và chữ ký: dùng thư viện, xác minh đúng ngữ cảnh

Một token có chữ ký hợp lệ **không đồng nghĩa người gửi được phép thực hiện mọi hành động**. Cần phân biệt:

- **Xác minh tính hợp lệ của token:** chữ ký/thuật toán phù hợp, issuer, audience, thời hạn, cấu trúc và các điều kiện liên quan.
- **Xác thực danh tính:** kết luận token được cấp cho chủ thể phù hợp trong ngữ cảnh sử dụng.
- **Phân quyền nghiệp vụ:** chủ thể có quyền thực hiện action trên object/tenant cụ thể hay không.

### 7.1. Tránh “token tự chế”

Ví dụ không an toàn: lấy JSON gồm userId, role và expiry rồi Base64 hóa để làm token. Base64 chỉ đổi cách biểu diễn. Client có thể giải mã, thay vai trò và mã hóa lại. Tự thêm một chuỗi secret ở cuối payload mà không theo MAC/chữ ký được chuẩn hóa cũng không bảo đảm an toàn.

Nếu dùng JWT, hãy dựa vào thư viện uy tín và **khóa thuật toán/chính sách xác minh từ cấu hình tin cậy**. Không chọn thuật toán theo đề xuất tùy ý của token.

Ví dụ TypeScript sử dụng thư viện JOSE (minh họa một dịch vụ đã lựa chọn RS256 theo chính sách; không thay cho xác minh quyền nghiệp vụ):

~~~typescript
import { createRemoteJWKSet, jwtVerify } from "jose";

const issuer = "https://identity.example.test/";
const audience = "reports-api";
// URL và khóa tin cậy lấy từ cấu hình đã duyệt, không lấy từ token.
const jwks = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

async function verifyAccessToken(token: string) {
  const result = await jwtVerify(token, jwks, {
    issuer,
    audience,
    algorithms: ["RS256"]
  });
  return result.payload;
}

// Sau xác minh phải kiểm tra quyền theo resource + action + tenant.
// Không dùng mỗi payload.role để cho phép đọc mọi báo cáo.
~~~

Trong ứng dụng thực tế cần kiểm tra thêm loại token, subject, claim bắt buộc, cách thu hồi, scope và các quy tắc về thời gian khi phù hợp. Đường dùng JWK từ xa cần bảo vệ cấu hình trust, timeout/cache và quá trình luân chuyển khóa. Không tự dùng nội dung header JWT để chọn URL tải khóa từ đích không tin cậy.

### 7.2. Khi nên dùng phiên server-side thay vì tự phát JWT

Với nhiều web app truyền thống, **opaque session ID** sinh bằng CSPRNG, lưu trạng thái phía máy chủ và cookie đúng chính sách có thể dễ thu hồi hơn một JWT tự chứa có hạn dùng dài. Cookie nên dùng **Secure, HttpOnly và SameSite** theo ngữ cảnh; ứng dụng vẫn cần kiểm soát CSRF với các thao tác đổi trạng thái khi cơ chế phiên/cookie khiến điều đó có liên quan.

**Không có quy tắc rằng JWT luôn an toàn hơn session**. Chọn primitive và cơ chế làm giảm số quyết định bảo mật phải tự quản lý, dựa trên kiến trúc và yêu cầu thu hồi.

### 7.3. OAuth/OIDC không thay cho phân quyền theo đối tượng

Dùng SDK và luồng phù hợp (ví dụ authorization code với PKCE cho client thích hợp); cấu hình redirect URI, state/nonce, issuer, audience và scope theo hướng dẫn của hệ thống danh tính. Một scope báo cáo không tự chứng minh user được đọc report của tenant khác. API phải kiểm tra đối tượng và quyền ở điểm thực thi.

## 8. Primitive ở ngoài mật mã: SQL, encoding và parsing

Economy of mechanism không chỉ là “đừng tự viết encryption”. Những cơ chế đã được kiểm chứng trong thư viện và nền tảng cũng giúp giảm lỗi khi dữ liệu không đáng tin đi qua ranh giới tin cậy.

### 8.1. SQL có tham số thay vì escape thủ công

Dữ liệu do người dùng nhập phải được truyền vào truy vấn **như dữ liệu**, không như một phần cú pháp SQL. Với driver hỗ trợ tham số, hãy dùng prepared/parameterized query:

~~~python
# Ví dụ với DB-API/driver dùng placeholder %s, như psycopg.
def get_invoice(conn, tenant_id, invoice_id):
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT id, amount, status
              FROM invoices
             WHERE tenant_id = %s AND id = %s
            """,
            (tenant_id, invoice_id)
        )
        return cursor.fetchone()
~~~

Điều kiện tenant phải lấy từ **ngữ cảnh đã xác thực và kiểm tra quyền**, không tin yêu cầu client tự khai. **Parameterized query ngăn dữ liệu được diễn giải thành cú pháp SQL ở vị trí tham số**, nhưng không tự bảo vệ khi ứng dụng cho xem invoice của tenant khác, hoặc khi tự nối tên bảng/cột/ORDER BY từ client. Những định danh động phải được chọn từ allowlist tin cậy; role DB vẫn cần đặc quyền tối thiểu.

### 8.2. Encode đầu ra theo ngữ cảnh thay vì một hàm escape chung

Hiển thị tên user trong HTML text, HTML attribute, URL hay JavaScript string là những ngữ cảnh khác nhau. Thư viện template/framework có auto-escaping phù hợp giúp tránh lỗi XSS, nhưng phải hiểu những nơi nó không tự bảo vệ: HTML được đánh dấu “trusted”, chèn trực tiếp vào DOM, URL nguy hiểm hoặc nội dung script động.

Sử dụng cơ chế output encoding, sanitization khi thực sự nhận nội dung HTML, chính sách nội dung phù hợp và API DOM an toàn. Không dùng một regex do nhóm tự viết để “lọc tất cả XSS”.

### 8.3. Parse và kiểm tra cấu trúc dữ liệu

Dùng parser JSON/XML/CSV đã được bảo trì với giới hạn kích thước, độ sâu và dạng dữ liệu phù hợp. Với XML, cần cấu hình kiểm soát thực thể và tính năng truy xuất tài nguyên ngoài nếu parser hỗ trợ các chế độ có rủi ro XXE. Với tệp nén hoặc tài liệu, dùng sandbox, hạn mức tài nguyên và kiểm tra kiểu nội dung thật thay vì chỉ dựa phần mở rộng.

Một parser tiêu chuẩn vẫn cần được **cấu hình và bao bọc** đúng; không thể coi việc “dùng thư viện” là lý do bỏ schema validation hoặc phân quyền trên dữ liệu đã parse.

## 9. Dùng đúng primitive ở đúng ranh giới tin cậy

Một cách tiếp cận có hiệu quả là chia nhiệm vụ bảo vệ thành các điểm thực thi có vai trò riêng:

~~~mermaid
flowchart LR
    USER["User hoặc hệ thống ngoài"] -->|"TLS, xác thực"| GW["Gateway"]
    GW -->|"Danh tính đã kiểm chứng"| API["API: quyền theo action/resource/tenant"]
    API -->|"Job hợp lệ"| QUEUE["Queue có schema và quota"]
    QUEUE -->|"Workload identity"| WORKER["Worker quyền tối thiểu"]
    WORKER -->|"Query tham số"| DB[("DB: role và tenant restriction")]
    WORKER -->|"AEAD / KMS theo key"| STORE[("Storage private")]
    API --> AUDIT[("Audit độc lập")]
    WORKER --> AUDIT
~~~

Ở mỗi tầng, **primitive được chọn để giải quyết đúng thuộc tính của tầng đó**:

| Ranh giới | Cơ chế phù hợp | Điều nó không tự làm được |
|---|---|---|
| Client ↔ Gateway | TLS, cookie/session hoặc token xác thực hợp lệ, kiểm soát request. | Không tự xác minh người dùng được đọc một hóa đơn cụ thể. |
| Gateway ↔ API | Xác thực workload và bảo toàn danh tính/ngữ cảnh tin cậy. | Không thay chính sách hành động theo resource và tenant. |
| API ↔ Queue/Worker | Schema validation, quyền tạo job, danh tính service, chống replay/idempotency. | Không bảo đảm worker không dùng credential DB quá rộng nếu cấu hình sai. |
| Worker ↔ DB | Prepared statement, quyền DB tối thiểu, ràng buộc tenant/RLS phù hợp. | Không biết đầy đủ quyền nghiệp vụ của user nếu không được truyền/xác minh ngữ cảnh đúng. |
| Worker ↔ KMS/Storage | AEAD/KMS, quyền theo key/operation và object, secret management. | Không tự chứng minh user được giải mã hoặc tải dữ liệu nhạy cảm. |
| Thành phần ↔ Audit | Nhật ký có cấu trúc, lưu bền và phân quyền riêng. | Không ngăn mọi hành vi tấn công; chủ yếu cung cấp phát hiện/điều tra. |

**Phòng vệ chiều sâu không có nghĩa nhân bản cùng một kiểm tra yếu.** Tính độc lập tương đối đến từ những ràng buộc khác nhau có thể ngăn/giới hạn lỗi ở lớp khác. Ví dụ, kiểm tra quyền tại API và RLS ở DB bổ trợ nhau nếu DB role/context được giới hạn đúng, nhưng cùng tin một header tenant giả mạo thì chúng có thể thất bại chung.

## 10. Ví dụ xuyên suốt: xuất báo cáo nhạy cảm trong SaaS nhiều tenant

Giả sử nhân viên tài chính tenant A cần xuất báo cáo CSV. Nhóm đề xuất xây một endpoint tùy biến cho phép gửi truy vấn, chọn thuật toán mã hóa và tự đóng gói token. Cách làm này tăng tính linh hoạt nhưng cũng tăng **số quyết định bảo mật tự tạo**, không trực tiếp phục vụ yêu cầu kinh doanh.

Một phương án theo economy of mechanism:

1. **Đăng nhập:** sử dụng cơ chế session hoặc OIDC/OAuth qua SDK phù hợp, không tạo token định dạng riêng.
2. **Xác thực trên API:** dùng middleware đã được kiểm chứng; xác minh danh tính, issuer/audience/expiry khi dùng token.
3. **Phân quyền nghiệp vụ:** kiểm tra quyền export theo user, report, tenant và trường dữ liệu. Đây là logic nghiệp vụ cần thiết, không thể giao hoàn toàn cho primitive mật mã.
4. **Truy vấn dữ liệu:** server chọn report template được phê duyệt, dùng tham số cho bộ lọc; không nhận SQL tùy ý từ client.
5. **Worker và quyền hạ tầng:** workload identity riêng với quyền đọc dữ liệu cần thiết và ghi bucket tạm, không có quyền quản trị IAM hoặc xóa backup.
6. **Bảo vệ dữ liệu:** sử dụng cơ chế mã hóa lưu trữ/AEAD phù hợp và key quản lý qua KMS; không tự phát triển thuật toán khóa.
7. **Tải xuống:** object private, giới hạn người nhận, thời hạn và quyền tải; URL ký sẵn nếu dùng phải được xem như bearer capability và không tự giải quyết thu hồi tức thời.
8. **Audit/phục hồi:** log các thao tác quan trọng nhưng không ghi CSV, token hoặc secret; khi lỗi phân quyền không mặc định cấp quyền.

Sơ đồ lựa chọn:

~~~mermaid
flowchart TD
    A["Nhu cầu: xuất báo cáo có phân quyền"] --> B["Xác định tài sản, ranh giới và điều kiện an toàn"]
    B --> C{"Có giao thức/API tiêu chuẩn phù hợp?"}
    C -- "Có" --> D["Chọn primitive và thư viện có hợp đồng rõ"]
    C -- "Chưa" --> E["Xem lại thiết kế, tích hợp hoặc lớp trừu tượng"]
    E --> C
    D --> F["Tích hợp theo quyền tối thiểu và secure defaults"]
    F --> G["Kiểm tra thành phần, cấu hình, key, luồng lỗi"]
    G --> H{"Test hành vi thường và khi bị tấn công/lỗi đạt?"}
    H -- "Không" --> I["Sửa cách dùng hoặc thay phương án"]
    I --> F
    H -- "Có" --> J["Triển khai, theo dõi, cập nhật và đánh giá lại"]
~~~

### 10.1. So sánh phương án kiến trúc

| Tiêu chí | Tự phát minh token, mã hóa và SQL engine | Dùng cơ chế tiêu chuẩn + API nghiệp vụ hẹp |
|---|---|---|
| Chi phí phát triển ban đầu | Có thể trông nhanh với demo nhỏ. | Cần hiểu thư viện, cấu hình và tích hợp đúng. |
| Khả năng phân tích an toàn | Phải kiểm chứng một giao thức mới cùng nhiều trường hợp ngoại lệ. | Tận dụng nghiên cứu và kiểm thử sẵn có, tập trung vào ràng buộc nghiệp vụ. |
| Khả năng cập nhật | Tự phát hiện, sửa và duy trì mọi chi tiết mật mã/giao thức. | Theo dõi bản vá, thay phiên bản và kiểm thử hồi quy. |
| Bề mặt tấn công | Endpoint tùy ý, lựa chọn thuật toán và nhiều quyền rộng. | Hợp đồng API hẹp, key/role/permission theo nhiệm vụ. |
| Rủi ro còn lại | Khó biết hết các giả định và đường bypass. | Vẫn có thể dùng sai primitive, cấp quyền sai hoặc lộ dữ liệu do logic ứng dụng. |
| Khả năng mở rộng tính năng | Linh hoạt nhưng khó kiểm soát điều kiện an toàn. | Mở rộng có chủ đích bằng các operation và policy được review. |

**Kết luận của ví dụ:** dùng primitive đã kiểm chứng giúp giảm những phần “tự chế”, nhưng **phân quyền đối tượng/tenant, giới hạn dữ liệu và quản lý trạng thái job** vẫn là trách nhiệm của kiến trúc sản phẩm.

## 11. Các lỗi thường gặp khi kết hợp primitive tốt

### 11.1. Chọn đúng thuật toán nhưng dùng sai tiền điều kiện

- Dùng AES-GCM nhưng lặp nonce với cùng key.
- Dùng HMAC đúng thuật toán nhưng lấy key yếu, dùng cùng key cho nhiều mục đích hoặc so sánh MAC thiếu an toàn.
- Dùng CSPRNG tạo token nhưng token không hết hạn hoặc bị log ra ngoài.
- Dùng TLS nhưng tắt xác minh hostname/chứng chỉ ở môi trường production.
- Dùng password hashing chuyên dụng nhưng chọn cấu hình không phù hợp hoặc không giới hạn luồng đăng nhập.

Một primitive có đặc tính tốt **trong điều kiện sử dụng xác định**; dùng sai điều kiện có thể làm mất bảo đảm đó.

### 11.2. Algorithm confusion và lựa chọn tham số theo input không đáng tin

Bên nhận token không nên tự động tin algorithm do token khai báo để quyết định cách kiểm tra. Cấu hình thuật toán và trust material phải do **bên xác minh** kiểm soát. Tương tự, API không nên chấp nhận client tự chọn keyId bất kỳ hoặc mode mã hóa yếu rồi dùng key quản trị của service để xử lý.

### 11.3. Canonicalization và tính nhất quán biểu diễn

Hai thành phần có thể ký, cache hoặc kiểm tra quyền trên những cách biểu diễn khác nhau của “cùng một” dữ liệu. Ví dụ, nếu hệ thống phê duyệt giao dịch dựa trên nội dung A nhưng ký một bản biểu diễn B được sửa sau phê duyệt, chữ ký vẫn hợp lệ cho nội dung sai nghiệp vụ.

Khi cần ràng buộc dữ liệu với phê duyệt hoặc chữ ký, phải định nghĩa **biểu diễn chuẩn**, phiên bản định dạng, trường được ký, thứ tự thao tác và cách phát hiện dữ liệu thay đổi. Tránh tự tạo “chuẩn hóa” không được review.

### 11.4. Ghép nhiều bước mà thiếu giao dịch hoặc trạng thái phục hồi

Một API có thể xác minh đúng token và ký đúng chữ ký nhưng vẫn sai **integrity** nếu crash sau khi ghi tiền mà trước khi trả phản hồi, khiến client retry tạo giao dịch trùng. Dùng idempotency key, giao dịch/transactional outbox, trạng thái được kiểm soát và đối soát khi cần. Primitive mật mã không thay thế logic nhất quán nghiệp vụ.

### 11.5. Để quyền gọi primitive trở thành quyền lạm dụng

KMS giữ private key không xuất được, nhưng service có quyền Sign có thể ký nội dung tùy ý nếu không kiểm tra. KMS Decrypt không xuất key nhưng có thể trả plaintext; vẫn phải xác minh quyền trên dữ liệu. API proxy giữ token đối tác nhưng nếu nhận URL tùy ý, nó vẫn có thể bị dùng để gọi dịch vụ trái phép.

**Tách quyền dùng khỏi quyền đọc secret** chỉ thực sự có ích khi thao tác sử dụng được giới hạn theo nghiệp vụ.

## 12. Chọn thư viện và cơ chế có bằng chứng, không chỉ có tên quen thuộc

Một primitive tiêu chuẩn vẫn cần **triển khai được bảo trì tốt**. Trước khi chọn, đánh giá:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| **Phạm vi bảo đảm** | Nó bảo vệ tính chất nào và không bảo vệ điều gì? Có giả định rõ về key, nonce, danh tính, tải hay môi trường không? |
| **Nguồn gốc/chuẩn** | Thuật toán/giao thức có đặc tả rõ, được cộng đồng phân tích hoặc có quá trình đánh giá phù hợp không? |
| **Bảo trì** | Thư viện có release và bản vá, hướng dẫn nâng cấp, quy trình báo cáo lỗ hổng, hỗ trợ phiên bản runtime đang dùng không? |
| **API dễ dùng đúng** | Có mặc định an toàn, tự quản lý salt/nonce theo hợp đồng, trả lỗi rõ, cấm thuật toán lỗi thời, tránh cấu hình nguy hiểm không? |
| **Kiểm thử và tương thích** | Có test vector, kiểm thử liên thông, negative test, kiểm thử lỗi và hỗ trợ định dạng/versioning không? |
| **Phụ thuộc và supply chain** | Có cơ chế khóa phiên bản, kiểm tra nguồn gói, rà soát dependency và cập nhật lỗi bảo mật không? |
| **Tuân thủ/vận hành** | Có đáp ứng yêu cầu pháp lý hoặc tiêu chuẩn áp dụng, hỗ trợ lưu key, audit và khôi phục không? |
| **Khả năng thay thế** | Nếu thư viện ngừng bảo trì hoặc thuật toán cần thay đổi, dữ liệu có phiên bản và đường migration không? |

Một thư viện có audit độc lập trong quá khứ vẫn có thể phát sinh lỗi ở phiên bản mới; một gói rất phổ biến vẫn có thể bị dùng sai. **Evidence phù hợp với phiên bản và cách tích hợp thực tế** quan trọng hơn danh tiếng.

### 12.1. Khi nào được tự xây logic?

Có thể phải tự viết **quy tắc nghiệp vụ** riêng như kiểm tra user có quyền duyệt chứng từ, xác định tenant của invoice hoặc tính hạn mức giao dịch. Những quy tắc đó không phải primitive mật mã; chúng cần được kiểm thử như policy.

Nếu thực sự không có giải pháp phù hợp và cần phát triển một cơ chế bảo mật mới, hãy coi đó là quyết định rủi ro cao: tài liệu hóa mô hình đe dọa, đặc tả hình thức khi cần, review bảo mật độc lập, kiểm thử liên thông, fuzzing, kế hoạch vận hành và phương án thay thế. **Không tự phát minh mật mã cho tính năng thông thường** chỉ để giảm dependency.

## 13. Thử nghiệm: chứng minh cả primitive lẫn cách tích hợp

Kiểm thử có hai cấp:

1. **Primitive/giao thức:** sử dụng test vector và bài test thư viện phù hợp; kiểm tra phiên bản, tham số và khả năng tương thích.
2. **Hệ thống:** chứng minh quyền, dữ liệu, ranh giới tin cậy và hành vi khi lỗi đúng với thiết kế thực tế.

| Kịch bản | Thử điều gì? | Điều kiện đạt |
|---|---|---|
| Mật khẩu sai | Hash đúng nhưng candidate không khớp. | Không đăng nhập; không lộ hash/secret hoặc cho dò thông tin vượt chính sách. |
| Hash cũ với tham số thấp | Đăng nhập hợp lệ vào tài khoản cần nâng cấp. | Có đường rehash an toàn sau xác minh thành công, không mất tính đúng đắn. |
| Token bị sửa hoặc sai chữ ký | Sửa payload/claim hoặc signature. | Bị từ chối; không có “bỏ verify khi lỗi”. |
| Token sai issuer/audience/hết hạn | Dùng token của một API khác hoặc token cũ. | Không được chấp nhận bởi API đích. |
| AEAD tag sai | Sửa ciphertext, tag hoặc AAD. | Giải mã thất bại, không trả plaintext và không ghi dữ liệu sai. |
| Nonce/khóa lỗi | Giả lập chiến lược sinh nonce bị trùng hoặc key không sẵn sàng. | Kiểm soát và cảnh báo phù hợp; không fallback sang mã hóa yếu. |
| SQL injection | Truyền chuỗi có dấu nháy, ký tự điều khiển hoặc cấu trúc SQL. | Đầu vào được bind như dữ liệu; không tạo câu lệnh ngoài ý định. |
| Truy cập cross-tenant | User A yêu cầu report của B dù token hợp lệ. | API/DB không trả dữ liệu B; không tạo job hay object trái quyền. |
| KMS timeout | Dịch vụ khóa không trả kết quả. | Tác vụ cần key tạm dừng/không thành công theo policy; không xuất key plaintext dự phòng. |
| Lộ token service | Dùng credential worker để gọi tài nguyên ngoài quyền. | IAM/API từ chối các hành động không thuộc nhiệm vụ. |
| Lỗi log/audit | Giả lập việc mất kết nối nơi ghi sự kiện quan trọng. | Có phương án lưu bền hoặc dừng thao tác nhạy cảm theo chính sách; không làm lộ secret. |
| Nâng cấp thư viện | Thay phiên bản và chạy kiểm thử hồi quy/bảo mật. | Dữ liệu/token còn tương thích trong phạm vi thiết kế; cấu hình và hành vi lỗi không bị nới lỏng. |

**Không chỉ nhìn kết quả HTTP.** Một API trả 403 nhưng worker vẫn tạo file nhạy cảm, hoặc trả lỗi decrypt nhưng log chứa plaintext, đều là thất bại ở mức hệ thống. Kiểm tra thêm trạng thái DB, queue, storage, credential, audit và khả năng phục hồi.

### 13.1. Fault injection và fail secure

Các câu hỏi cần thử:

- Nếu thư viện xác minh chữ ký ném ngoại lệ, API có từ chối thao tác nhạy cảm hay cho phép tiếp tục?
- Nếu JWKS/KMS/IdP không sẵn sàng, hệ thống có tự chọn thuật toán/key yếu hơn hoặc dùng cache vô thời hạn không?
- Nếu dịch vụ policy trả **INDETERMINATE**, nó có bị hiểu nhầm thành ALLOW không?
- Nếu một giao dịch đã commit nhưng phản hồi bị mất, retry có gây lặp không?
- Nếu key rotation diễn ra giữa luồng, bên đọc có xác định đúng phiên bản key và kiểm tra đầy đủ không?

**Mục tiêu:** sự cố không tự tạo capability hoặc đặc quyền mới. Hệ thống có thể suy giảm chức năng một cách có kiểm soát, đồng thời bảo vệ bí mật/toàn vẹn dữ liệu.

## 14. Mẫu ADR khi lựa chọn primitive đã được kiểm chứng

Một quyết định kiến trúc nên ghi đủ thông tin để nhóm khác có thể đánh giá và thay thế an toàn khi cần:

~~~text
Quyết định: Bảo vệ file export nhạy cảm của SaaS nhiều tenant.

Tài sản và mục tiêu:
  Dữ liệu khách hàng; giữ bí mật, toàn vẹn và quyền theo tenant.

Lựa chọn:
  - TLS qua stack được bảo trì để bảo vệ kết nối.
  - Session/OIDC qua thư viện xác thực phù hợp.
  - Prepared statements cho truy vấn động.
  - AEAD/KMS phù hợp để bảo vệ dữ liệu lưu trữ.
  - Workload identity và IAM tối thiểu cho worker.

Không tự xây:
  - Token có cấu trúc và chữ ký riêng.
  - Thuật toán mã hóa hoặc hàm escape SQL tùy biến.
  - API nhận câu SQL tùy ý từ người dùng.

Tiền điều kiện:
  Token được verify đầy đủ; tenant xác minh tại server.
  Key và nonce theo hợp đồng thuật toán.
  Worker không có DB admin và không đọc dữ liệu ngoài phạm vi.
  Quyền tải tệp được kiểm tra tại nơi cấp quyền tải.

Rủi ro còn lại:
  Lỗi kiểm tra quyền nghiệp vụ, service bị chiếm,
  quyền KMS dùng sai, URL tải bị phát tán.

Bằng chứng:
  Test token sai issuer/audience/chữ ký; test cross-tenant;
  test SQL injection; test ciphertext bị sửa;
  test IAM worker và fault injection khi IdP/KMS lỗi.

Vòng đời:
  Chủ sở hữu, phiên bản thư viện, bản vá, rotation key,
  chính sách migration, quan sát và ngày đánh giá lại.
~~~

ADR không thay cho threat modeling, code review hoặc kiểm thử. Nó liên kết **thuộc tính bảo vệ → cơ chế đã chọn → tiền điều kiện → quyền triển khai → bằng chứng**, giúp việc thay đổi và bảo trì không vô tình làm yếu thiết kế.

## 15. Những ngộ nhận cần tránh

**“Tự viết ít dòng sẽ đơn giản hơn dùng thư viện.”** Ít dòng code không tính hết chi phí phân tích mật mã, xử lý lỗi, quản lý key, phiên bản, test vector và rủi ro không ai phát hiện.

**“Dùng AES hoặc SHA-256 là đủ để gọi an toàn.”** Thuật toán có mục đích cụ thể. SHA-256 không thay cho password hashing chuyên dụng, AES không tự xác thực dữ liệu nếu dùng mode/thiết kế không phù hợp.

**“Có chữ ký hợp lệ thì mọi hành động đều hợp lệ.”** Chữ ký xác thực dữ liệu/khóa trong phạm vi xác định; API vẫn phải kiểm tra issuer, audience, user, quyền, tenant, hạn mức và trạng thái nghiệp vụ.

**“Thư viện phổ biến thì không cần review.”** Thư viện có thể chứa lỗ hổng hoặc cấu hình nguy hiểm. Bằng chứng phải xét phiên bản, tham số, quyền và cách sử dụng.

**“Không cần phân quyền vì dữ liệu đã mã hóa.”** Một API giải mã có thể trả plaintext cho user không đủ quyền; AEAD không thay thế policy trên dữ liệu.

**“Có WAF là có thể tự nối SQL an toàn.”** WAF có thể giảm một số tấn công, nhưng prepared statement và quyền DB tối thiểu mới là kiểm soát ngay tại nơi truy vấn.

**“Dùng một thư viện bảo mật chung nghĩa là defense in depth.”** Nhiều lớp gọi cùng một hàm sai hoặc tin cùng thông tin giả tạo ra lỗi chung. Cần kiểm soát bổ trợ và kiểm chứng ở từng ranh giới.

**“Khi thư viện lỗi thì tạm tắt xác minh cho người dùng khỏi chờ.”** Đó là fail open ở điểm nhạy cảm. Cần dự phòng, giới hạn retry và chế độ suy giảm đã được đánh giá; không mở quyền mặc định.

## 16. Câu hỏi tự đánh giá

1. Vì sao băm mật khẩu trực tiếp bằng SHA-256 không đáp ứng yêu cầu chống dò ngoại tuyến như cơ chế Argon2id phù hợp?
2. Một API dùng AES-GCM nhưng nonce bị lặp với cùng key. Điều gì xảy ra với các bảo đảm của cơ chế dù thuật toán là tiêu chuẩn?
3. JWT có chữ ký hợp lệ của nhà phát hành A nhưng audience là service khác. API hiện tại có nên chấp nhận không? Vì sao?
4. Một developer tự viết hàm thay ký tự nguy hiểm trong SQL. Cơ chế tiêu chuẩn nào phù hợp hơn, và nó vẫn không giải quyết vấn đề phân quyền nào?
5. KMS giữ key không xuất được nhưng service được quyền ký payload tùy ý. Vì sao rủi ro giả mạo hành động vẫn còn?
6. Vì sao nên lựa chọn API nghiệp vụ hẹp thay vì endpoint tổng quát nhận lệnh SQL của client?
7. Một thư viện được review nhưng nhiều năm không có bản vá. Những bằng chứng nào cần kiểm tra trước khi tiếp tục dùng?
8. Nếu kết quả phân quyền là INDETERMINATE do timeout, fail secure yêu cầu hệ thống phản ứng ra sao?
9. Một SaaS có TLS, JWT, AEAD và prepared SQL nhưng vẫn lộ hóa đơn tenant B cho user A. Primitive nào không thể tự thay thế kiểm tra quyền theo đối tượng?
10. Khi buộc phải phát triển cơ chế bảo mật chưa có lựa chọn tiêu chuẩn phù hợp, nhóm cần tài liệu, review, test và giới hạn rủi ro gì trước khi triển khai?

**Kết luận:** **Dùng primitive đã được kiểm chứng** giúp giữ cơ chế bảo mật đủ đơn giản để hiểu, rà soát và bảo trì. Hãy ưu tiên các thuật toán, giao thức, thư viện và API được nghiên cứu, có hợp đồng rõ và phù hợp với tài sản/mô hình đe dọa; đừng tự tạo mật mã, token, parser hay cơ chế escape khi đã có lựa chọn an toàn hơn. Đồng thời phải quản lý đúng key, nonce, cấu hình, quyền, ranh giới tin cậy, lỗi và vòng đời cập nhật. **Primitive đúng chỉ là một phần của kiến trúc đúng**: bảo vệ hệ thống còn cần đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm capability phơi lộ và kiểm thử thực tế cả khi thành phần thất bại.
