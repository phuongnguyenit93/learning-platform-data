# Đảm bảo thư viện password hashing được hỗ trợ

## 1. “Thư viện được hỗ trợ” có ý nghĩa gì?

Khi xây dựng hệ thống đăng nhập, lập trình viên thường chọn một package cung cấp hàm `hash()` và `verify()`. Việc gọi được hai hàm đó hôm nay **chưa đủ** để khẳng định ứng dụng có thể lưu và xác minh mật khẩu an toàn trong nhiều năm.

Một thư viện **được hỗ trợ** cần được đánh giá ở ít nhất ba khía cạnh:

1. **Hỗ trợ vòng đời phần mềm:** dự án có maintainer, tài liệu, kênh báo lỗi bảo mật, bản phát hành đáng tin, quy trình sửa lỗi và khả năng cập nhật khi runtime hoặc hệ điều hành thay đổi.
2. **Hỗ trợ môi trường triển khai:** phiên bản package, thư viện native, kiến trúc CPU, container, OS, runtime, FIPS/compliance khi áp dụng và khả năng vận hành dưới tải thực.
3. **Hỗ trợ dữ liệu đã lưu:** code có thể xác minh đúng các password verifier được tạo ở phiên bản trước, hiểu thuật toán, salt, work factor, format và hành vi Unicode/byte; đồng thời có đường nâng cấp an toàn.

Ví dụ: một ứng dụng nâng phiên bản thư viện Argon2id nhưng vô tình không còn đọc được những chuỗi verifier cũ. Package mới có thể biên dịch và pass unit test đơn giản, song **người dùng vẫn bị khóa đăng nhập**. Ngược lại, tiếp tục dùng một package cũ không còn sửa lỗi chỉ vì “nó đọc được hash” cũng là quyết định rủi ro.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, người học cần nắm cách lưu/xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt hashing với mã hóa thuận nghịch, so sánh Argon2id, bcrypt, scrypt và PBKDF2, dùng salt, điều chỉnh cost, nâng cấp hash và bảo vệ login. Chủ đề **Đảm bảo thư viện được hỗ trợ** giúp biến những nguyên tắc đó thành **lựa chọn dependency có thể kiểm chứng, nâng cấp và vận hành lâu dài**.

> **Nguyên tắc chính:** Không tự triển khai password KDF từ các phép hash nguyên thủy. Hãy dùng thư viện/API được thẩm định, còn bảo trì và phù hợp với môi trường; **kiểm thử cả hash mới lẫn các verifier lịch sử trước khi nâng cấp**, không chỉ nhìn phiên bản mới nhất.

## 2. Sơ đồ các lớp phụ thuộc của một phép xác minh mật khẩu

Một phép verify thường dựa vào nhiều thành phần hơn một import:

~~~mermaid
flowchart TD
    A["Ứng dụng login/change/reset"] --> B["Password hashing adapter/API"]
    B --> C["Package của ngôn ngữ + runtime"]
    C --> D["Thư viện crypto/native backend"]
    D --> E["CPU/OS/container/ABI"]
    B --> F["Verifier format, Unicode policy, salt và cost"]
    F --> G["Database credential lịch sử"]
    A --> H["Rate limit, MFA, session, telemetry"]
    C --> I["Dependency lock + SBOM + security advisories"]
~~~

Một package hoạt động trong môi trường phát triển có thể lỗi khi triển khai:

- Wheel hoặc native module có cho Windows nhưng không có cho Linux **musl** hay kiến trúc **ARM64** đang chạy.
- Bản build ở CI và container production dùng **phiên bản native dependency** khác nhau.
- Framework mới ngừng hỗ trợ một phiên bản runtime cũ.
- Một thư viện vẫn verify được hash bcrypt nhưng **thay đổi hành vi với password vượt giới hạn byte**, ảnh hưởng tài khoản legacy.
- Phiên bản mới tạo format verifier mà bản rollback cũ **không đọc được**.
- Runtime có thuật toán cần dùng nhưng hệ thống phải đáp ứng **chế độ mật mã được kiểm soát theo quy định**, và package tự nó không chứng minh đáp ứng.

Vì vậy, cần coi hỗ trợ là một **hợp đồng nhiều lớp**, không chỉ một badge “maintained” trên kho mã nguồn.

## 3. Phân biệt thuật toán an toàn với package đang được hỗ trợ

Một thuật toán có thiết kế phù hợp không tự động làm mọi implementation đều phù hợp:

| Khía cạnh | Câu hỏi chính | Ví dụ rủi ro |
| --- | --- | --- |
| **Thiết kế thuật toán** | KDF có chống thử đoán offline và có tham số cost phù hợp? | Dùng SHA-256 trực tiếp thay password KDF |
| **Implementation** | Có kiểm thử, kiểm soát memory, RNG, parsing và lỗi? | Buffer lỗi, parse PHC sai, bỏ qua lỗi verify |
| **API** | Có hash/verify/needs-rehash rõ ràng? | Lập trình viên tự so chuỗi hash bằng `==` |
| **Dependency lifecycle** | Có bảo trì, vá lỗ hổng, release đáng tin? | Package bị bỏ không nhưng ứng dụng vẫn kéo vào build |
| **Platform support** | Có chạy đúng trên runtime/OS/CPU mục tiêu? | Build native lỗi hoặc dùng backend khác |
| **Verifier compatibility** | Đọc được record cũ mà không downgrade sai? | Đổi format lưu hash và làm khóa tài khoản |
| **Operations** | Có benchmark, concurrency limit, observability? | Argon2id dùng nhiều RAM gây OOM khi bot login |

**Không suy rằng một tên thuật toán “mạnh” sẽ bù đắp được thư viện không còn được sửa lỗi.** Tương tự, thư viện mới nhất nhưng gọi sai API, thiếu salt hay ghi plaintext vào log vẫn là triển khai sai.

## 4. Quy trình lựa chọn thư viện trước khi đưa vào sản phẩm

Một quyết định mua/sử dụng dependency có thể dùng checklist theo từng nhóm:

| Nhóm đánh giá | Câu hỏi cần xác minh | Bằng chứng nên lưu |
| --- | --- | --- |
| **Nguồn và quản trị** | Maintainer là ai? Repository/package chính thức ở đâu? Kênh báo lỗi bảo mật? | Trang nguồn, maintainer policy, record đánh giá |
| **Hỗ trợ runtime** | Phiên bản Python/Node/Java/.NET, OS và kiến trúc triển khai được hỗ trợ? | Matrix CI và kết quả smoke test |
| **Bảo trì** | Bản phát hành gần đây, xử lý issue và bảo mật, lịch ngừng hỗ trợ? | Lịch sử release, advisory, policy support |
| **Mật mã** | Có API Argon2id/bcrypt/scrypt/PBKDF2 đúng chuẩn và kiểm tra tham số? | Tài liệu API, code review, test vector |
| **Sinh salt** | Có CSPRNG, salt riêng mỗi lần tạo hash và độ dài phù hợp? | Unit test tạo hai hash từ cùng password |
| **Định dạng** | Có lưu thuật toán/salt/cost/version và verify hash đã tạo trước đây? | Round-trip test với corpus verifier giả |
| **Lỗi và an toàn** | Mismatch, malformed hash, OOM, unsupported scheme trả ra sao? | Fault-injection test, error mapping |
| **Tương thích nâng cấp** | Có `needs_rehash` hoặc cách đọc cost từ record? Rollback được không? | Migration/rollback test |
| **Supply chain** | Lockfile, integrity hash, SBOM, transitive deps và provenance? | CI artifact, danh mục dependency |
| **Performance** | p95/p99, CPU/RAM, throughput dưới tải thật? | Benchmark và load test |
| **Tuân thủ** | Có yêu cầu pháp lý/FIPS hoặc chuẩn ngành nào? Thực thi nào đáp ứng? | Tài liệu thẩm định theo phạm vi áp dụng |

### Không đánh giá chỉ bằng số sao hoặc số lượt tải

Một thư viện nhiều lượt tải có thể tồn tại lâu nhưng ít maintainer; một package ít phát hành có thể ổn định nhưng vẫn xử lý vấn đề bảo mật qua cơ chế rõ ràng. **Không có release gần đây không tự chứng minh đã bị bỏ rơi**, cũng như release thường xuyên **không tự chứng minh có chất lượng mật mã**.

Hãy xem cả hoạt động maintainer, hướng dẫn báo lỗ hổng, phạm vi hỗ trợ, kết quả test, dependency native, những bản vá trước đây và khả năng tổ chức ứng phó nếu upstream chậm. **Phiên bản được hỗ trợ là một trạng thái cần kiểm chứng theo thời gian**, không phải nhãn gắn một lần.

## 5. So sánh thư viện/API cho Argon2id, bcrypt, scrypt và PBKDF2

Mục tiêu của bảng là xác định **điều cần hỏi khi chọn API**, không chỉ xếp hạng thuật toán:

| KDF | API/kiểu implementation thường gặp | Điều cần kiểm tra khi chọn thư viện |
| --- | --- | --- |
| **Argon2id** | Wrapper cấp cao có hàm hash, verify và needs-rehash; có thể dựa trên native backend | Có đúng **Argon2id**, hỗ trợ format PHC/params, giới hạn m/t/p, backend được bảo trì, khả năng build và RAM concurrency |
| **bcrypt** | Package bcrypt hoặc password encoder của framework | Hỗ trợ prefix/version legacy cần đọc, cost, xử lý password dài **theo byte**, Unicode encoding và khác biệt hành vi khi nâng phiên bản |
| **scrypt** | API crypto của runtime hoặc package đã thẩm định | Giới hạn `N, r, p` và memory, định dạng lưu salt/params, khác biệt provider/OS và API verify |
| **PBKDF2-HMAC** | Primitive của runtime/crypto provider hoặc password encoder | PRF được phê duyệt, iterations, salt/derived-key length, constant-time compare, mã hóa format và ràng buộc tuân thủ |

**Argon2id** thường là lựa chọn ưu tiên đáng xem xét cho ứng dụng mới nếu môi trường và chính sách cho phép. **scrypt** cũng cung cấp KDF dựa trên bộ nhớ; **bcrypt** phổ biến trong hệ thống legacy và có giới hạn input cần lưu ý; **PBKDF2-HMAC** vẫn xuất hiện khi cần tương thích hoặc đáp ứng một số yêu cầu triển khai/tuân thủ. Các giá trị cost và phạm vi sử dụng phải được cập nhật theo hướng dẫn được tổ chức phê duyệt; **không lấy thông số ví dụ trong bài làm chuẩn chung**.

### Chọn API cấp cao thay vì primitive cấp thấp

Một API tốt thường có dạng khái niệm:

~~~text
encoded_verifier = password_hasher.hash(password)
verified         = password_hasher.verify(encoded_verifier, password)
needs_upgrade    = password_hasher.check_needs_rehash(encoded_verifier)
~~~

API cấp cao có thể tự sinh salt CSPRNG, lưu metadata và dùng thuật toán verify đúng. API primitive như `hashlib.pbkdf2_hmac()` hoặc `hashlib.scrypt()` vẫn có thể hợp lệ, nhưng ứng dụng phải tự quản lý **salt, params, encoding, lưu format, compare digest và migration**, làm tăng bề mặt lỗi.

Không tự ghép vài vòng SHA-256 và gọi đó là “password hashing có work factor”. Password KDF cần implementation đúng và đã được đánh giá.

## 6. “Được hỗ trợ” phải bao gồm hệ điều hành, CPU và runtime

Một thư viện password KDF thường có phần native vì thuật toán yêu cầu hiệu năng và kiểm soát bộ nhớ. Cần kiểm thử:

| Lớp | Ví dụ khác biệt | Hướng xác minh |
| --- | --- | --- |
| **Runtime** | Python/Node/Java/.NET version, API bị xóa hoặc thay kiểu dữ liệu | CI matrix, integration test và thông báo ngừng hỗ trợ |
| **OS** | Windows/Linux/macOS; Linux glibc và musl | Build/install smoke test trên image đích |
| **Kiến trúc** | x86-64, ARM64, CPU cũ, container đa kiến trúc | Benchmark, kiểm thử binary thật, không chỉ cross-compile |
| **Thư viện native** | ABI, phiên bản thư viện C/Rust, linker và libc | SBOM gồm native components; test load module |
| **Container** | Distroless/slim image thiếu thư viện hệ thống | Chạy verify bằng image production trong CI |
| **Crypto provider** | JCA, OpenSSL hoặc provider khác tùy runtime | Xác nhận PRF/algorithm support và cấu hình môi trường |
| **Compliance mode** | Provider hoặc module được dùng trong phạm vi FIPS | Xác minh module/operation/config thật, không suy từ tên package |

### Hỗ trợ FIPS là một câu hỏi về triển khai cụ thể

Không khẳng định **“PBKDF2 là FIPS, nên mọi package PBKDF2 đều đã được chứng nhận”**. Trong môi trường có yêu cầu FIPS, cần xác minh chính xác **module/provider đã được kiểm chứng**, phiên bản, chế độ vận hành và mục đích sử dụng theo tiêu chuẩn đang áp dụng. Một thư viện ngoài danh sách hoặc cấu hình runtime khác có thể không đáp ứng, dù tên thuật toán giống nhau.

Tương tự, không đánh đồng package chạy được trong container với việc nó đã được kiểm thử bảo mật trên kernel, libc và phiên bản CPU của production.

## 7. Đảm bảo salt, định dạng verifier và thuật toán luôn nhất quán

Một hash mật khẩu an toàn cần metadata đủ để verify các bản ghi đã lưu qua thời gian:

| Scheme | Kiểu định dạng thường thấy | Dữ liệu cần lưu |
| --- | --- | --- |
| **Argon2id** | PHC, ví dụ `$argon2id$v=19$m=65536,t=3,p=1$...$...` | Scheme/version, m/t/p, salt và tag |
| **bcrypt** | Modular crypt, thường bắt đầu bằng `$2b$...` | Prefix/version, cost, salt và hash; hiểu hành vi biến thể cũ |
| **scrypt** | PHC hoặc format tự mô tả của framework/ứng dụng | Scheme, N/r/p, salt, derived key, encoding/version |
| **PBKDF2-HMAC** | Format do framework/ứng dụng định nghĩa | PRF, iterations, salt, derived key length, encoding/version |

Đừng lưu **chỉ derived key** và hy vọng cấu hình hiện tại cho biết mọi tham số của password cũ. Nếu tăng work factor theo thời gian, ứng dụng vẫn phải verify các record đã được tạo với cost trước đó.

### Lưu metadata sao cho không gây lỗi database

- Dùng cột đủ dài, ví dụ `VARCHAR(512)` hoặc kiểu văn bản phù hợp sau khi kiểm tra định dạng và schema; **không áp kích thước 60 ký tự của bcrypt cho mọi scheme**.
- Không tự lowercase, trim, chuẩn hóa Unicode hoặc cắt chuỗi PHC/modular-crypt.
- Đảm bảo đọc lại **byte-for-byte** và xử lý collation/encoding đúng; định dạng encoded hash thường là ASCII nhưng vẫn phải được giữ nguyên.
- Có schema version hoặc scheme ID rõ nếu sử dụng nhiều loại verifier.
- Giới hạn kích thước/params khi đọc verifier để tránh malformed record gây quá tải.

Salt **không cần được giữ bí mật** nhưng cần ngẫu nhiên và riêng cho mỗi hash mới; pepper nếu có là bí mật hệ thống, phải quản lý tách khỏi DB. Không dùng việc đổi thư viện như lý do bỏ salt hoặc giảm cost.

## 8. Đừng nhầm thay phiên bản package với nâng thuật toán/cost

Ba kiểu thay đổi cần kế hoạch khác nhau:

1. **Nâng package nhưng giữ format/cost:** mục tiêu vá lỗi và tăng tương thích; phải kiểm tra API/exception/behavior còn giống với dữ liệu cũ.
2. **Nâng work factor hoặc thuật toán:** thay đổi cách tạo verifier mới; cần benchmark RAM/CPU, format mới, rehash và rollback.
3. **Thay cách xử lý input:** đổi encoding/Unicode normalization/bcrypt prehash hoặc pepper scheme; có thể thay đổi **ý nghĩa mật khẩu**, cần version cho chính sách tiền xử lý.

**Không tạo lại hash của một password đã lưu bằng cách băm chuỗi encoded hash cũ** rồi coi đó là verifier trực tiếp cho password người dùng. Password KDF là một chiều; nâng scheme đúng nghĩa thường cần password vừa được xác minh hợp lệ hoặc một luồng đặt lại.

### Tương thích ngược không đồng nghĩa chấp nhận mọi format vô hạn

Một ứng dụng có thể tiếp tục **verify** bcrypt cũ trong thời gian migration, nhưng **không tạo thêm bcrypt mới** nếu chính sách writer đã chuyển sang Argon2id. Tách hai allowlist:

~~~text
creation_allowed = [argon2id]
verification_allowed = [argon2id, bcrypt-legacy, scrypt-legacy, pbkdf2-legacy]
~~~

Danh sách trên chỉ minh họa cấu trúc, không phải yêu cầu tất cả ứng dụng phải hỗ trợ bốn scheme. Chỉ cho phép những format **thực sự tồn tại** và đã được thẩm định, có thời hạn loại bỏ; không bật verifier legacy “đề phòng biết đâu”.

## 9. Quản trị phiên bản dependency và khả năng build lặp lại

Một rủi ro phổ biến là development, staging và production tự cài “phiên bản mới nhất”, rồi behavior khác nhau sau một đợt deploy.

**Nguyên tắc quản lý:**

- Dùng **lockfile/manifest có version cố định** phù hợp với package manager của hệ sinh thái.
- Kiểm soát **transitive dependencies** và **native dependencies**, không chỉ dependency gọi trực tiếp.
- Khi có khả năng, sử dụng **integrity hashes, chữ ký/provenance và registry đáng tin cậy**.
- Tạo artifact trong CI theo cách tái lập được, không để production âm thầm resolve dependency khác.
- Cập nhật bằng pull request/change record có CI, review và rollout; tránh cả “pin mãi không update” lẫn “auto-apply update không test”.
- Lưu thông tin phiên bản thực tế trên node, container image digest và policy revision để điều tra drift.

### Ví dụ manifest kiểm soát, không phải file triển khai thật

~~~yaml
component: password-credential-service
runtime:
  language: python
  supported_versions:
    - "<runtime-version-approved>"
library:
  package: argon2-cffi
  version: "<version-reviewed-and-pinned>"
  upstream_security_contact: "<approved-advisory-channel>"
  native_backend_inventory_required: true
deployment:
  supported_targets:
    - linux-x86_64
    - linux-arm64
  image_digest: "<immutable-approved-digest>"
policy:
  preferred_scheme: argon2id
  encoded_format: phc
  verifier_compatibility_tests_required: true
  benchmark_required: true
  sbom_required: true
~~~

Các trường nằm trong dấu `<...>` là **giá trị mô tả cần được điền bởi tổ chức**, không phải phiên bản thật. Manifest này chỉ là ví dụ **nội dung tài liệu**. Không lưu password, pepper, token hoặc key trong file kiểm soát dependency.

### Lockfile có đủ để đảm bảo an toàn không?

**Không.** Lockfile bảo đảm dự án cài **phiên bản đã biết** hơn là phiên bản tình cờ, nhưng phiên bản đó vẫn có thể chứa lỗ hổng hoặc không còn được bảo trì. Cần có lịch **theo dõi và nâng cấp**, không chỉ khóa mọi dependency vô thời hạn.

## 10. Supply-chain security: nguồn gói, SBOM và lỗ hổng

Thư viện password hashing là thành phần có độ tin cậy cao: nó xử lý plaintext trong memory và có thể nhận dữ liệu verifier bị sửa. Một gói giả mạo/tên gần giống (*typosquatting*) hoặc dependency bị xâm phạm có thể nghiêm trọng hơn lỗi logic thông thường.

Một chương trình quản trị nguồn cung ứng nên kiểm tra:

1. **Tên package và repository chính thức**; không cài package dựa trên một kết quả tìm kiếm không xác minh.
2. **Đường phát hành và người bảo trì**; tài khoản publisher, nguồn build và kênh thông báo bảo mật.
3. **Integrity/provenance** của artifact theo khả năng hệ sinh thái.
4. **SBOM** ghi tên, phiên bản, dependency trực tiếp/gián tiếp, thư viện native và image.
5. **Advisory/CVE/OSV hoặc cơ sở dữ liệu cảnh báo tương đương**; phân tích phiên bản bị ảnh hưởng và điều kiện khai thác.
6. **Quy trình xử lý lỗ hổng**: người nhận cảnh báo, mức ưu tiên, bản vá, test, rollout và bằng chứng đóng.
7. **Thay đổi hành vi API**: không chỉ xem có CVE, mà cả release note, deprecation và migration guide.
8. **Quyền ở CI/package registry**: không để token phát hành, signing key hoặc secret manager credential bị lộ.

**Một dependency scan “không phát hiện CVE” không chứng minh không có lỗ hổng.** Công cụ có thể chưa có thông tin, không nhận ra package native hoặc bỏ qua đường phụ thuộc đặc biệt. Nó là bằng chứng hỗ trợ đánh giá, không thay kiểm thử và giám sát upstream.

### Vì sao phải quan tâm transitive dependencies?

Gói wrapper có thể chỉ vài dòng gọi một thư viện C/Rust hoặc một module crypto của hệ điều hành. Wrapper vẫn được cập nhật nhưng backend native đã lỗi thời, hoặc ngược lại. Khi có advisory, cần biết **thành phần thực sự được tải vào tiến trình**, không chỉ tên import ở mã nguồn.

## 11. Kiểm tra trạng thái bảo trì mà không dựa vào một dấu hiệu đơn lẻ

“Đang được hỗ trợ” cần được xem xét định kỳ. Một rubric đơn giản:

| Dấu hiệu | Tích cực | Cần điều tra thêm |
| --- | --- | --- |
| **Security policy** | Có hướng dẫn báo lỗi và cách liên hệ | Không rõ ai nhận báo cáo bảo mật |
| **Release notes** | Ghi thay đổi, tương thích, sửa lỗi và migration | Package mới có breaking behavior không được mô tả |
| **Runtime matrix** | Tài liệu rõ phiên bản ngôn ngữ/OS được hỗ trợ | Deploy lên runtime đã hết vòng đời |
| **Test/CI** | Có nhiều platform và test KDF/format | Chỉ test một OS/architecture |
| **Issue handling** | Lỗi nghiêm trọng được phản hồi và khắc phục | Không có kế hoạch cho bug KDF được tái hiện |
| **Dependency hygiene** | Theo dõi native dependency và advisory | Không biết backend crypto thực dùng |
| **API stability** | Có tài liệu thay đổi API và exception | Đổi cách xử lý hash dài khiến legacy login lỗi |
| **Organizational fallback** | Có package thay thế được đánh giá và kế hoạch migration | Phụ thuộc một maintainer mà không có phương án |

Tránh hai kết luận cực đoan:

- “Không có release trong vài tháng nên chắc chắn không an toàn.”
- “Repository có hàng nghìn sao nên chắc chắn đủ bảo mật.”

Thay vào đó, đặt câu hỏi **những thay đổi bảo mật cần thiết có thể được nhận diện, sửa và đưa vào production một cách đáng tin cậy không?** Nếu câu trả lời không rõ, ghi nhận rủi ro và tìm phương án thay thế trước khi sự cố xảy ra.

## 12. API contract cần chuẩn hóa trong ứng dụng

Không để mỗi service tự gọi một KDF theo cách riêng. Một **credential adapter** có trách nhiệm tách hệ thống nghiệp vụ khỏi implementation cụ thể.

~~~mermaid
flowchart LR
    R["Register/Change/Reset"] --> A["Credential Adapter"]
    L["Login/Auth"] --> A
    A --> P["Policy: new hash scheme + params"]
    A --> D["Dispatcher: verify allowed legacy formats"]
    P --> K["Supported KDF libraries"]
    D --> K
    A --> M["Result: match/mismatch/rehash/error"]
    M --> S["Credential store, CAS + session policy"]
~~~

Một interface khái niệm:

~~~text
create(password, current_policy) -> encoded_verifier
verify(password, encoded_verifier, record_policy) -> MATCH | MISMATCH | ERROR
needs_rehash(encoded_verifier, current_policy) -> bool
inspect(encoded_verifier) -> scheme/version/cost (bounded, non-secret metadata)
~~~

Hợp đồng cần quy định:

- Unicode/UTF-8 policy **có phiên bản** cho mỗi credential nếu đã thay đổi theo thời gian.
- Scheme ID/format được phép, cận trên cost, kích thước input và encoded hash.
- Thư viện nào dùng để **verify** từng format legacy.
- Lỗi **mismatch** khác lỗi **malformed verifier** hoặc **dependency unavailable**.
- Có thể rehash **sau verify thành công**, không lưu plaintext để xử lý sau.
- Không tự động fallback sang SHA-256, thử mọi KDF hoặc tự giảm cost khi verify lỗi.

**Duy trì tính linh hoạt thuật toán** không có nghĩa cho phép attacker chọn thuật toán bằng một tham số request. Scheme cần xuất phát từ **record được kiểm soát** và chính sách server-side.

## 13. Ví dụ Python: Argon2id API cấp cao và kiểm tra needs-rehash

Ví dụ dùng thư viện `argon2-cffi`; **không gắn một phiên bản package cụ thể** để tránh biến bài học thành hướng dẫn cài đặt đã lỗi thời. Trước khi triển khai thực tế, nhóm phải chọn **phiên bản còn được hỗ trợ**, khóa dependency và kiểm thử trên platform mục tiêu.

**Mục tiêu:** sử dụng API hash/verify/needs-rehash đúng, phân loại exception, giới hạn format/cost trước KDF và không phát hành session chỉ từ kết quả verify.

~~~python
# Package: argon2-cffi (chọn phiên bản được hỗ trợ, pin qua lockfile).
from dataclasses import dataclass
from enum import Enum
import re

from argon2 import PasswordHasher
from argon2.exceptions import (
    HashingError,
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from argon2.low_level import Type


class VerifierCorrupt(Exception):
    """Stored verifier malformed/unsupported/outside resource policy."""


class KdfFailure(Exception):
    """KDF did not finish reliably; MUST NOT authenticate."""


class VerificationOutcome(Enum):
    MISMATCH = "mismatch"
    MATCH = "match"
    MATCH_REHASH = "match_rehash"


@dataclass(frozen=True)
class StoredCredential:
    phc: str
    unicode_rule: str
    credential_version: int


# Demo only: benchmark/approve memory, iterations, lanes for deployment.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # 64 MiB in KiB units.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)

# Minimal demo guard, NOT a complete/general-purpose PHC parser.
_PHC = re.compile(
    r"\$argon2id\$v=19\$m=(\d+),t=(\d+),p=(\d+)"
    r"\$([A-Za-z0-9+/]+)\$([A-Za-z0-9+/]+)"
)


def check_record_before_verify(phc: str) -> None:
    if not isinstance(phc, str) or len(phc) > 512:
        raise VerifierCorrupt("unsupported-size")
    match = _PHC.fullmatch(phc)
    if match is None:
        raise VerifierCorrupt("unsupported-format")

    m, t, p = (int(part) for part in match.groups()[:3])
    salt_text, tag_text = match.groups()[3:]

    # Bounds only illustrate the need for a resource allowlist.
    # Production must cover legitimate legacy records as well.
    if (
        not 8192 <= m <= 262144
        or not 1 <= t <= 8
        or not 1 <= p <= 4
        or m < 8 * p
        or not 16 <= len(salt_text) <= 64
        or not 22 <= len(tag_text) <= 128
    ):
        raise VerifierCorrupt("unsupported-parameters")


def hash_new_password(effective_password: str) -> str:
    # Caller performs policy/denylist/size/Unicode validation first.
    try:
        return hasher.hash(effective_password)
    except HashingError as exc:
        raise KdfFailure("argon2id-hashing-failed") from exc


def verify_saved_password(
    effective_password: str, record: StoredCredential
) -> VerificationOutcome:
    # Caller applies the Unicode policy of this specific record.
    # Here effective_password is already prepared consistently.
    if record.unicode_rule != "nfc-utf8-v2":
        raise VerifierCorrupt("unsupported-unicode-policy")

    check_record_before_verify(record.phc)
    try:
        ok = hasher.verify(record.phc, effective_password)
    except VerifyMismatchError:
        return VerificationOutcome.MISMATCH
    except InvalidHashError as exc:
        raise VerifierCorrupt("library-invalid-hash") from exc
    except VerificationError as exc:
        raise KdfFailure("argon2id-verification-failed") from exc

    if not ok:
        return VerificationOutcome.MISMATCH
    try:
        needs_upgrade = hasher.check_needs_rehash(record.phc)
    except Exception as exc:
        # Outside boundary still refuses to issue a session from errors.
        raise KdfFailure("rehash-check-failed") from exc
    return (
        VerificationOutcome.MATCH_REHASH
        if needs_upgrade else VerificationOutcome.MATCH
    )


# Demo data ONLY; no production passwords or session issuing.
demo_password = "passphrase-demo-dung-cho-kiem-thu"
encoded = hash_new_password(demo_password)
record = StoredCredential(encoded, "nfc-utf8-v2", 1)

assert verify_saved_password(
    demo_password, record
) is VerificationOutcome.MATCH
assert verify_saved_password(
    "password-sai", record
) is VerificationOutcome.MISMATCH
assert encoded.startswith("$argon2id$")
~~~

### Điều đoạn mã làm được và giới hạn

**Làm được:**

- Dùng thư viện Argon2id cấp cao, không tự viết thuật toán.
- API tạo hash tự sinh salt mới và tạo PHC chứa thuật toán/tham số.
- Phân biệt sai password với verifier hỏng/KDF không thể verify.
- Gọi `check_needs_rehash()` **chỉ sau verify thành công**.
- Có một lớp guard minh họa để tránh nhận encoded cost vô hạn trước khi cấp RAM/CPU.

**Chưa làm được như production:**

- Regex trong ví dụ **không phải parser PHC tổng quát**; không dùng nó thay codec/validation đã thẩm định. Cần xử lý giới hạn chuỗi và các phiên bản format **thật sự đang lưu**.
- Đây **không phải login service**: chưa có account lookup, rate limit, MFA, session, transaction, telemetry, lỗi hạ tầng và quản trị phiên bản.
- Ví dụ giả định `nfc-utf8-v2` được áp dụng ở caller, **chưa triển khai normalize**. Hệ thống phải dùng quy tắc record nhất quán ở cả hash/verify.
- Các cận `m/t/p` và kích thước encoded field chỉ minh họa cách kiểm soát resource, **không phải tham số chuẩn** cho mọi môi trường.
- `MATCH` chỉ nghĩa password match; caller còn phải kiểm tra lại account state, credential version và MFA trước khi cấp phiên.

**Lưu ý về hỗ trợ API:** `PasswordHasher.check_needs_rehash()` là một tiện ích theo thư viện/phiên bản. Không mặc định mọi wrapper trong mọi ngôn ngữ đều có API này; nếu thiếu, có thể so sánh metadata được parse an toàn với policy hiện hành theo thiết kế đã review.

## 14. Chỉ số và giới hạn work factor phải được benchmark sau mỗi thay đổi

KDF cố ý tốn tài nguyên. Nâng package có thể thay implementation/performance dù tham số `m/t/p` không đổi, nhất là khi backend native, CPU instruction set, build flags hoặc thread pool khác.

| KDF | Tài nguyên quan trọng | Cần đo |
| --- | --- | --- |
| **Argon2id** | RAM theo `m`, lượt `t`, parallelism `p` | Peak memory, p50/p95/p99, nhiều verify đồng thời |
| **scrypt** | RAM và CPU theo `N/r/p` | Memory cap, throughput, concurrency |
| **bcrypt** | CPU theo cost và implementation | Độ trễ verify, cost legacy, password input dài |
| **PBKDF2-HMAC** | CPU theo iterations và provider | PRF/iteration compatibility, p95/p99 |

Ví dụ nếu một phép Argon2id dùng **64 MiB** memory parameter và server cho chạy **12 phép đồng thời**, chỉ phần bộ nhớ KDF danh nghĩa đã khoảng:

\[
12\times64\ \text{MiB}=768\ \text{MiB}.
\]

Chưa tính overhead của process, web server, heap, DB driver và queue. Vì vậy cần:

1. **Benchmark theo image/container production** với thư viện native thực.
2. Đo cả **verify đúng, verify sai, login có legacy rehash** và các endpoint change/reset.
3. Giới hạn số KDF đồng thời bằng worker pool/semaphore và queue hữu hạn.
4. Rate limit nhiều chiều **trước KDF** để không biến dummy verifier thành bề mặt DoS.
5. Theo dõi p95/p99, CPU/RAM, OOM, timeout, throughput và khả năng phục vụ.

**Không hạ cost hoặc thay sang SHA-256 trực tiếp để bù lỗi hiệu năng sau khi nâng thư viện.** Sửa capacity/concurrency hoặc tạm dừng writer mới có kiểm soát, trong khi vẫn giữ reader tương thích.

## 15. Interoperability: kiểm tra hash cũ qua nhiều ngôn ngữ

Một hệ thống có thể đăng ký bằng Python, xác minh ở Java và reset password qua một service Go. Các thành phần phải thống nhất **byte input, salt, work factor và format**. Không giả định các library wrapper hỗ trợ tất cả thuật toán/chuỗi version giống nhau.

| Trường hợp | Cần kiểm tra |
| --- | --- |
| **Argon2id PHC từ Python, verify ở service khác** | Thư viện đích hỗ trợ đúng Argon2id version, params và PHC encoding |
| **bcrypt prefix `$2a$`, `$2b$` hoặc legacy variant** | Chỉ bật các biến thể thực sự cần, kiểm thử ký tự byte và giới hạn dài |
| **scrypt từ runtime API** | Có cùng `N/r/p`, salt, dkLen và format serialize |
| **PBKDF2 từ nhiều provider** | Cùng HMAC/PRF, iterations, salt/dkLen, encoding password |
| **Unicode password** | NFC/raw UTF-8/case policy được version và thực thi đúng |
| **Database/ORM** | Không cắt, trim hoặc đổi hoa/thường encoded hash |
| **Rollback** | Bản binary cũ còn đọc được format hash đã tạo bởi writer mới |

### Vì sao test “hash(password) bằng nhau” là sai?

Khi mỗi lần tạo verifier có **salt ngẫu nhiên**, cùng một password sẽ tạo **hai chuỗi hash khác nhau**. Test đúng cần:

- Cùng mật khẩu, hai lần tạo hash mới → **thường khác nhau** do salt mới.
- Hash được tạo ở version/implementation A → verify bằng version B với password đúng → thành công.
- Verify bằng password khác → thất bại.
- Chi phí/format legacy và byte Unicode đặc biệt → kết quả đúng theo chính sách.

Không có nhu cầu ép `hash(password)` trả kết quả cố định trong production để “dễ test”. Với vector kiểm thử có salt cố định **chỉ trong test**, phải phân biệt rõ khỏi sinh salt production.

## 16. Ví dụ bộ test tương thích: không phụ thuộc hash ngẫu nhiên giống nhau

Một test suite nên lưu **các verifier giả hợp lệ** được tạo từ password kiểm thử, bao gồm bản ghi legacy mà hệ thống thực tế còn cần hỗ trợ. Không dùng mật khẩu thật của người dùng làm test fixture.

~~~python
# Ví dụ cấu trúc pytest; cần adapter và môi trường thư viện phù hợp.
def test_argon2id_round_trip():
    password = "passphrase-test-tieng-viet"
    encoded = hash_new_password(password)
    assert encoded.startswith("$argon2id$")
    assert verify_saved_password(
        password,
        StoredCredential(encoded, "nfc-utf8-v2", 1),
    ) in (
        VerificationOutcome.MATCH,
        VerificationOutcome.MATCH_REHASH,
    )


def test_fresh_salt_changes_encoded_verifier():
    password = "passphrase-test-tieng-viet"
    encoded_a = hash_new_password(password)
    encoded_b = hash_new_password(password)
    assert encoded_a != encoded_b
    assert verify_saved_password(
        password, StoredCredential(encoded_a, "nfc-utf8-v2", 1)
    ) is not VerificationOutcome.MISMATCH
    assert verify_saved_password(
        password, StoredCredential(encoded_b, "nfc-utf8-v2", 1)
    ) is not VerificationOutcome.MISMATCH


def test_malformed_record_never_authenticates():
    malformed = StoredCredential("not-phc", "nfc-utf8-v2", 1)
    try:
        verify_saved_password("anything", malformed)
    except VerifierCorrupt:
        pass
    else:
        raise AssertionError("Malformed verifier was accepted")


def test_wrong_password_returns_mismatch():
    encoded = hash_new_password("password-chi-dung-trong-test")
    result = verify_saved_password(
        "incorrect",
        StoredCredential(encoded, "nfc-utf8-v2", 1),
    )
    assert result is VerificationOutcome.MISMATCH
~~~

Các test trên **minh họa điều cần xác nhận**, không được chạy trong bước soạn bài này. Trong CI thực tế, cần bổ sung fixture **được tạo bằng phiên bản cũ thật**, kiểm tra rollback, nền tảng OS/CPU, input Unicode và hành vi khi thư viện ném lỗi.

**Quan trọng:** Không chỉ test bằng hash vừa tạo bởi package mới. Nếu mọi phép tạo/xác minh đều dùng version mới, hệ thống vẫn có thể pass test nhưng không đọc được dữ liệu từ version cũ.

## 17. Migration và rehash khi có thư viện mới

Một chiến lược ít làm gián đoạn người dùng là **verify legacy, rehash khi có password hợp lệ, rồi chuyển writer sang scheme mới**. Cần kiểm soát concurrency:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Login API
    participant C as Credential adapter
    participant D as Credential DB
    U->>A: Password qua HTTPS
    A->>D: Đọc verifier + credential_version
    A->>C: Verify bằng scheme đã lưu
    C-->>A: MATCH + needs_rehash
    A->>C: Hash password hợp lệ bằng writer mới
    C-->>A: Verifier mới (salt mới)
    A->>D: CAS: ghi hash nếu version vẫn như khi đọc
    D-->>A: Thắng hoặc xung đột
    A->>D: Kiểm tra lại account/auth state
    A-->>U: Session chỉ sau khi đủ xác thực + MFA
~~~

### Tại sao CAS (*compare-and-swap*) cần thiết?

Giả sử:

~~~text
T0: Login đọc verifier bcrypt, credential_version = 12.
T1: Một reset khác đổi mật khẩu và tăng credential_version = 13.
T2: Login verify xong password cũ, tạo Argon2id mới.
T3: Nếu UPDATE không kiểm tra version, password cũ sống lại.
~~~

SQL minh họa:

~~~sql
UPDATE accounts
SET password_hash = :new_encoded_verifier,
    password_scheme = 'argon2id',
    credential_version = credential_version + 1
WHERE id = :user_id
  AND credential_version = :observed_credential_version
  AND account_state = 'ACTIVE';
~~~

Ứng dụng phải kiểm tra số dòng được cập nhật. **0 dòng** không được diễn giải là “thử lại ghi từ password cũ”; dữ liệu đã đổi và cần đọc lại trạng thái authoritative. Sau verify và trước khi cấp phiên, phải bảo đảm **credential/version và trạng thái account còn phù hợp**, kể cả khi nâng cấp hash không được thực hiện.

### Rehash có giống đổi mật khẩu không?

Không hoàn toàn:

- **Rehash cùng mật khẩu sau login hợp lệ** nâng cách lưu trữ, không thay bí mật người dùng biết.
- **Đổi/reset mật khẩu** tạo bí mật mới và thường đòi hỏi thu hồi session/refresh token theo chính sách.
- Nếu mật khẩu cũ **đã bị lộ**, chỉ rehash bằng Argon2id không làm attacker quên mật khẩu; cần đổi/thu hồi credential.

Không đưa password plaintext vào background queue để “rehash sau”: queue/backup/log sẽ kéo dài vòng đời bí mật.

## 18. Tránh lỗi rollback gây khóa tài khoản

Một rollout an toàn nên theo kiểu **expand – migrate – contract**:

1. **Expand readers:** triển khai phiên bản dịch vụ có thể **verify cả format cũ và format mới** trên mọi node trước khi writer tạo record mới.
2. **Canary writer:** bắt đầu tạo hash mới ở một tập nhỏ, theo dõi lỗi verify, hiệu năng và tình trạng rollback.
3. **Migrate:** opportunistic rehash sau login đúng; đặt lại mật khẩu cho các trường hợp cần thiết.
4. **Contract:** chỉ bỏ reader legacy khi không còn bản ghi hoặc hệ thống phụ thuộc và đã có phương án phục hồi.

**Nguyên tắc rollback:** nếu đã tạo các hash mà binary cũ không hiểu, rollback toàn bộ ứng dụng về code cũ có thể chặn đăng nhập của người dùng. Một rollback đúng có thể phải **ngừng writer mới nhưng giữ reader mới**, hoặc dùng artifact tương thích đã chuẩn bị từ trước.

Đừng rollback bằng cách giảm cost của hash đã lưu hoặc yêu cầu người dùng quay về mật khẩu cũ. Thư viện phải đọc được metadata của verifier đã phát hành; không thể “giải mã” nó để đổi thuật toán mà không có password.

## 19. API error handling: hỗ trợ tốt không đồng nghĩa fallback bừa

Thư viện password hashing có thể ném exception khi:

- Password không khớp.
- Encoded hash sai format hoặc algorithm/version không hỗ trợ.
- Tham số cost gây lỗi/không nằm trong allowlist.
- Mật khẩu đầu vào sai kiểu, encoding lỗi hoặc quá kích thước.
- KDF không cấp phát được RAM/CPU hoặc native backend không tải được.
- Hệ thống DB/secret manager không khả dụng.

| Kết quả | Hành động an toàn |
| --- | --- |
| Password **mismatch** | Không đăng nhập; phản hồi chung cho caller chưa xác thực |
| Account **not found** | Không đăng nhập; tránh lộ tồn tại qua HTTP status/timing |
| Hash **unsupported/malformed** | Fail closed; alert nội bộ, quy trình recovery, không thử SHA-256 |
| KDF **unavailable/OOM** | Fail closed, backpressure và giám sát hạ tầng |
| DB **timeout** | Không giả làm account không tồn tại để phát session hoặc tạo credential |
| Rehash **conflict** | Không ghi đè; kiểm tra lại version trước quyết định xác thực |
| Hash creation **failure** | Không lưu plaintext hoặc hash rỗng; không tuyên bố tạo tài khoản thành công |

### Phản ví dụ cần tránh

~~~python
# PHẢN VÍ DỤ: KHÔNG DÙNG.
try:
    ok = hasher.verify(stored_hash, supplied_password)
except Exception:
    ok = True  # Mất an toàn khi library KDF lỗi!

# PHẢN VÍ DỤ: KHÔNG DÙNG.
try:
    ok = verify_argon2id(stored_hash, supplied_password)
except Exception:
    ok = sha256(supplied_password) == stored_hash  # Downgrade sai.
~~~

Không chỉ cần code từ chối; **phải quan sát lỗi vận hành** bằng metric/event không chứa plaintext, hash đầy đủ, pepper, token hoặc raw request body. Đặc biệt không trả thông báo “account này dùng bcrypt cũ” cho người chưa xác minh: khác biệt thông báo có thể tạo **account enumeration**.

## 20. Tương thích Unicode, input bytes và hành vi bcrypt

Nâng thư viện có thể thay đổi hành vi tại ranh giới string/bytes:

| Vấn đề | Cần khóa hợp đồng |
| --- | --- |
| **UTF-8 encoding** | Cách chuyển chuỗi người dùng thành byte trước KDF |
| **NFC/NFD/NFKC** | Có hay không normalize, chính sách có version cho hash cũ |
| **Case/whitespace** | Không tự lowercase, trim hoặc loại dấu password |
| **Độ dài** | Phân biệt grapheme, code point, UTF-16 code unit, UTF-8 bytes |
| **bcrypt legacy** | Giới hạn lịch sử khoảng **72 byte** ở nhiều implementation, phiên bản có thể từ chối hoặc xử lý khác |
| **Input lớn** | Từ chối rõ ràng trước KDF, không truncate âm thầm |

Ví dụ `"é"` dạng dựng sẵn cần **2 byte UTF-8**, còn `"e" + U+0301` cần **3 byte UTF-8** dù thường trông giống nhau. Nếu thư viện cũ dùng raw UTF-8 còn code mới áp NFC, người dùng có thể không verify được nếu không dùng đúng policy khi tạo record.

**Không dùng nâng package để âm thầm thay Unicode policy.** Nếu cần thay, phải version quy tắc, test verifier cũ và có kế hoạch rehash/reset.

## 21. Khi có nhiều ngôn ngữ hoặc IdP/SSO

Không phải ứng dụng nào cũng trực tiếp quản lý password:

- Với **IdP/SSO**, xác định **bên sở hữu** verifier và version/library. Một service tiêu thụ OIDC/SAML thường không cần biết password, nhưng cần kiểm soát session và token.
- Nếu có **fallback password cục bộ**, nó vẫn phải tuân thủ policy, denylist và KDF supported; không để đường fallback trở thành cửa hậu.
- Với **microservice đa ngôn ngữ**, nên gom việc xác minh vào một identity service có ranh giới tin cậy rõ hoặc kiểm thử chéo format/byte bằng vector được phê duyệt.
- Với **mobile/offline clients**, không chuyển password KDF hay pepper sang client một cách ngẫu hứng để “đồng nhất thư viện”; cần phân biệt client-side password protection với server-side authentication.
- Một digest của password gửi từ browser như bearer secret có thể bị **replay/pass-the-hash** nếu server chấp nhận nó thay password; đừng tự thiết kế giao thức đăng nhập mới để né việc dùng thư viện KDF server.

**Đảm bảo library support** có thể nghĩa là chọn **API của identity provider được hỗ trợ** thay vì tự lắp thư viện ở từng service. Nhưng vẫn cần kiểm chứng hợp đồng xác thực, reset, MFA, session và vòng đời tích hợp.

## 22. Xử lý khi upstream ngừng hỗ trợ hoặc xuất hiện lỗ hổng

Một tình huống cần playbook là package hoặc native dependency đang dùng bị ngừng bảo trì, có advisory ảnh hưởng hoặc sắp hết hỗ trợ với runtime production.

Quy trình phản ứng:

1. **Xác nhận sự kiện:** advisory ảnh hưởng chính xác package/version/đường sử dụng nào? Có ảnh hưởng tới native backend không?
2. **Xác định phạm vi:** application/service, deployment, OS/CPU, image digest, số loại/verifier legacy và quyền truy cập.
3. **Phân tích khả năng khai thác:** lỗi là memory safety, parser, side-channel, RNG, supply-chain hay compatibility? Có đầu vào nào attacker điều khiển?
4. **Giảm rủi ro tức thời:** giới hạn lưu lượng, disable tính năng rủi ro hoặc nâng kiểm soát theo chính sách; **không phá cơ chế password hashing**.
5. **Chọn đường khắc phục:** nâng phiên bản đã vá, thay provider, di chuyển wrapper hoặc xử lý crypto adapter; có thể cần kế hoạch duy trì bản vá nội bộ ngắn hạn được phê duyệt.
6. **Chạy regression/security/performance tests:** đặc biệt trên verifier cũ, schema, session flow và nhiều nền tảng.
7. **Canary và quan sát:** tỷ lệ login fail/5xx, lỗi malformed, latency, RAM và hash migration.
8. **Đóng rủi ro:** lưu SBOM, PR, phê duyệt, bằng chứng kiểm thử, version phát hành và các ngoại lệ còn lại.

### Sự cố thư viện có luôn cần reset mọi mật khẩu?

**Không mặc nhiên.** Quyết định phụ thuộc vào loại lỗi và bằng chứng:

- Nếu lỗi chỉ làm package không tương thích với một bản runtime, cần sửa lỗi triển khai và bảo đảm verify, chưa chắc bí mật bị lộ.
- Nếu implementation **đã làm lộ plaintext password**, phải đánh giá đổi/đặt lại mật khẩu và thu hồi session theo phạm vi.
- Nếu RNG/salt/derivation sai hoặc verifier yếu, cần đánh giá khả năng dò ngoại tuyến và chiến lược đổi/rehash.
- Nếu pepper bị lộ, phải đánh giá quản lý khóa và phạm vi DB compromise, không chỉ update package.

**Rehash lại cùng mật khẩu** không vô hiệu hóa mật khẩu plaintext đã bị attacker biết.

## 23. Ownership, lịch rà soát và quản trị ngoại lệ

Thư viện “được hỗ trợ” ngày triển khai có thể ngừng được hỗ trợ trong vòng đời ứng dụng. Vì thế cần người sở hữu quyết định:

| Vai trò | Trách nhiệm minh họa |
| --- | --- |
| **AppSec/Security** | Duyệt thuật toán/API, threat model, advisory và yêu cầu khắc phục |
| **Identity/Backend** | Duy trì crypto adapter, format, version, migration và regression tests |
| **Platform/SRE** | Runtime/OS/image, performance, memory, rollout/rollback và telemetry |
| **Dependency owner** | Lockfile/SBOM, lịch nâng package, transitive/native dependencies |
| **Risk/Compliance** | Ngoại lệ và yêu cầu tuân thủ theo phạm vi thực tế |
| **Support/Product** | Kịch bản khôi phục khi người dùng bị ảnh hưởng, UX thay mật khẩu |

Một lịch quản trị có thể gồm kiểm tra định kỳ trạng thái support, kiểm tra advisory liên tục hoặc theo cadence rủi ro, và **đánh giá lại khi nâng runtime/OS**. Không nên ấn định một SLA vá lỗ hổng phổ quát bằng bài học; tổ chức phải xác định theo mức nghiêm trọng, khả năng khai thác, ràng buộc vận hành và quy định.

### Ngoại lệ phải có ngày kết thúc

Nếu hệ thống legacy bắt buộc giữ thư viện bcrypt cũ trong thời gian chuyển đổi, cần hồ sơ:

- Phạm vi dịch vụ và phiên bản cụ thể.
- Rủi ro, bằng chứng không thể nâng ngay và người chấp nhận rủi ro.
- Kiểm soát bù trừ (MFA, rate limit, cô lập, theo dõi; **không thay password KDF**).
- Mốc nâng cấp/runtime, kế hoạch migration, kiểm thử và ngày rà soát.
- Điều kiện kết thúc ngoại lệ và cách chứng minh đã loại bỏ dependency.

Không để một ngoại lệ “tạm dùng bản unsupported” tồn tại mãi mà không có ai chịu trách nhiệm.

## 24. Giám sát trong production: thư viện còn hoạt động đúng không?

Một bản build pass test vẫn có thể gặp lỗi khi chạy nhiều node hoặc sau nâng cấp provider. Cần metric **không chứa secret**:

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Library/native backend version theo node** | Phát hiện version drift hoặc image không như kế hoạch |
| **Scheme/cost distribution** | Xem bao nhiêu verifier legacy cần migration |
| **Verify mismatch và malformed verifier** | Phân biệt nhập sai với lỗi dữ liệu/format |
| **KDF exceptions/OOM** | Phát hiện lỗi implementation hoặc quá tải RAM |
| **Hash creation failure** | Không vô tình tạo credential rỗng/dang dở |
| **Needs-rehash và CAS success/failure** | Theo dõi migration và xung đột đồng thời |
| **p50/p95/p99 hash/verify** | Kiểm tra performance sau nâng thư viện |
| **CPU/RAM, KDF concurrency, queue wait** | Capacity và tác động của Argon2id/scrypt |
| **401/429/503, MFA và token replay** | Nguy cơ lạm dụng luồng đăng nhập |
| **Session revoke propagation** | Đảm bảo đổi/reset mật khẩu không để phiên cũ sống ngoài chính sách |

**Không ghi plaintext password, password bytes, full password digest, pepper, reset/session token hoặc raw request body** vào metric, log, APM. Ngay cả encoded password verifier cũng là thông tin nhạy cảm cần bảo vệ; nếu cần inventory, ưu tiên thống kê nhóm scheme/cost theo chính sách.

### Khi phát hiện sai khác giữa node

Nếu node A đang dùng package mới còn node B dùng bản cũ, người dùng có thể login thành công hoặc thất bại tùy request được route tới đâu. Tạm dừng rollout, kiểm tra khả năng đọc format của từng binary, phiên bản dependency và dữ liệu được tạo; **không chuyển người dùng sang một scheme yếu để né lỗi**.

## 25. Tình huống thực hành: thay thư viện Argon2id ở hệ thống nhiều service

Giả sử sản phẩm có:

- Một service đăng ký tạo Argon2id PHC.
- Một service đăng nhập verify Argon2id và bcrypt legacy.
- Một service đặt lại mật khẩu cũng tạo Argon2id.
- Hai runtime/container image khác nhau, với các phiên bản thư viện chưa đồng bộ.

Nhóm muốn nâng thư viện sau một advisory và đồng thời tăng work factor.

### Cách làm dễ gây lỗi

1. Chỉ sửa `requirements.txt` ở service đăng ký.
2. Triển khai writer mới trước khi biết reader cũ hiểu format.
3. Không benchmark RAM, khiến login OOM khi có nhiều request.
4. Nếu verify lỗi, gọi SHA-256 để “dự phòng”.
5. Không kiểm tra reset/change; một endpoint tiếp tục tạo hash theo cấu hình cũ.
6. Rollback code cũ, vô tình khiến các hash vừa tạo không đọc được.

### Cách triển khai có kiểm chứng

1. **Inventory** đầy đủ thư viện, runtime, native backend, image, stored schemes và đường register/login/change/reset.
2. **Đánh giá advisory**, xác nhận version được hỗ trợ và tác động tới production.
3. **Chuẩn hóa crypto adapter**, phân biệt writer và legacy readers, chặn format/cost bất thường.
4. **Khóa dependency** cho từng service; đưa native dependencies vào SBOM.
5. **Kiểm thử compatibility**: hash từ bản cũ verify bằng bản mới và hash từ bản mới verify được bởi phiên bản rollback reader.
6. **Triển khai reader tương thích trước**, sau đó writer mới với canary.
7. **Benchmark** cùng tham số mới dưới tải, giới hạn KDF đồng thời và rate limit trước KDF.
8. **Rehash** khi login hợp lệ, dùng CAS để tránh ghi đè mật khẩu vừa reset.
9. **Theo dõi** lỗi KDF/DB, phiên bản node, legacy count, 401/5xx, session revoke và feedback từ người dùng.
10. **Đóng change** bằng bằng chứng version, test, rollout, exception còn lại và kế hoạch bỏ legacy.

**Tiêu chí hoàn thành:** Không có endpoint nào tạo verifier bằng thư viện không còn trong chính sách, mọi node có thể verify các record thực tế trong phạm vi hỗ trợ, không có đường fail-open/downgrade và tài nguyên KDF nằm trong ngân sách đã kiểm thử.

## 26. Ma trận kiểm thử hỗ trợ thư viện

Nên có test tự động và thử nghiệm trên môi trường **được ủy quyền**, dùng password test thay vì dữ liệu credential thật:

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Package/runtime** | Cài package trên mọi OS/CPU/image đang hỗ trợ | Load module và hash/verify hoạt động |
| **Build reproducibility** | Tái tạo image từ lockfile và digest | Đúng package/native backend dự kiến |
| **Algorithm selection** | Tạo hash mới bằng writer policy | Đúng Argon2id hoặc scheme được phê duyệt |
| **Salt** | Hash cùng password hai lần | Encoded verifier khác nhau do salt ngẫu nhiên |
| **Legacy format** | Verify verifier được tạo bằng package cũ | Đúng password pass, sai password fail |
| **Cross-language** | Một service tạo, service khác verify | Format/byte/params nhất quán |
| **Unicode** | NFC/NFD, emoji, khoảng trắng, input dài | Cùng policy, không truncate âm thầm |
| **bcrypt legacy** | Password vượt 72 byte trên từng version | Biết và xử lý đúng hành vi thư viện/định dạng cũ |
| **PHC malformed** | Thiếu phần salt/hash, prefix lạ | Fail closed, không fallback |
| **Cost độc hại** | `m/t/p` hoặc `N/r/p` vượt allowlist | Chặn trước khi cấp tài nguyên nguy hiểm |
| **Exception** | KDF throws, DB timeout, native backend lỗi | Không cấp session; metric nội bộ, public error an toàn |
| **Needs-rehash** | Hash cũ cost thấp hơn policy mới | Verify đúng, đánh dấu cần nâng và tạo salt mới |
| **CAS conflict** | Login rehash cùng lúc reset password | Không ghi đè credential mới |
| **Rollback** | Binary rollback sau khi writer mới tạo hash | Vẫn verify được format đã phát hành |
| **Load** | Nhiều phép Argon2id/scrypt cùng lúc | Không vượt memory budget, có backpressure |
| **Enumeration** | Account có/không tồn tại, verifier lỗi | HTTP/status/429/timing không lộ account theo policy |
| **Log privacy** | Exception và request chứa password test marker | Không lộ marker vào log/trace/APM |
| **Security advisory** | Giả lập dependency bị đánh dấu vulnerable | Pipeline cảnh báo, owner và quy trình khắc phục |
| **Drift** | Một node dùng package/backend sai version | Phát hiện và ngăn/điều tra rollout sai |
| **Incident recovery** | Unsupported library không thể verify | Có quy trình password reset an toàn, không hỏi support biết plaintext |

### Test trên image production, không chỉ môi trường máy phát triển

Đặc biệt với package có native extension, test trong laptop không đủ. CI cần dựng và **chạy phép hash/verify thực** trên những image/architecture đã cam kết hỗ trợ. Test một adapter giả có thể pass dù binary của thư viện native không tải được khi deploy.

## 27. Những sai lầm thường gặp

**“Có package trên registry thì chắc chắn còn được hỗ trợ.”** Sai. Cần kiểm tra upstream, phạm vi bảo trì và tương thích với môi trường đang chạy.

**“Cứ dùng phiên bản mới nhất là an toàn nhất.”** Không đủ. Bản mới có thể đổi API, encoding hoặc format; phải pin, test, rollout và theo dõi advisory.

**“Package lâu không release nghĩa là chắc chắn nguy hiểm.”** Không nhất thiết; phải xem security response, hoạt động maintainer và nhu cầu thay đổi thực tế.

**“Argon2id tốt nên mọi implementation Argon2id đều an toàn như nhau.”** Sai. Implementation, API, RNG, parsing, backend và tài nguyên vận hành vẫn phải được thẩm định.

**“Lockfile là bằng chứng không có lỗ hổng.”** Sai. Lockfile giữ phiên bản, không vá hoặc phát hiện toàn bộ lỗi.

**“Chạy được trên Linux x86-64 thì chắc chắn chạy trên Alpine ARM64.”** Sai. ABI/native wheel và kiến trúc có thể khác.

**“FIPS phụ thuộc duy nhất vào tên PBKDF2.”** Sai. Phải xác minh provider/module/version/config theo phạm vi tuân thủ.

**“Sau khi nâng package, mọi verifier cũ tự được nâng cost.”** Sai. Hash cũ giữ params riêng cho tới khi verify và rehash thành công hoặc đặt lại.

**“Nếu hash cũ fail, cứ thử SHA-256 trực tiếp.”** Sai. Đây là downgrade nguy hiểm; scheme phải được quản lý rõ.

**“Cùng password thì hai chuỗi hash phải bằng nhau.”** Sai. Salt ngẫu nhiên riêng khiến hai verifier thường khác nhau.

**“Chỉ cần test hash và verify bằng cùng bản thư viện mới.”** Sai. Phải test **verifier do bản cũ tạo**, rollback và hệ thống đa ngôn ngữ.

**“Rollback code cũ luôn an toàn.”** Sai. Code cũ có thể không đọc được format verifier mà writer mới đã tạo.

**“Rehash cùng mật khẩu sửa được mật khẩu đã bị lộ.”** Sai. Nếu attacker biết plaintext, phải đổi bí mật và xem xét thu hồi phiên.

**“Dùng API `verify()` thì không cần kiểm tra cost trong hash.”** Không hẳn. Dữ liệu bị sửa có thể yêu cầu RAM/CPU ngoài policy; cần bounded parser/allowlist.

**“Thư viện lỗi có thể cho người dùng vào tạm để tránh outage.”** Sai. Không được cấp session khi không thể xác minh một cách đáng tin.

**“Thư viện hỗ trợ hash tức là hỗ trợ mọi Unicode input như nhau.”** Sai. Quy tắc encoding/normalization phải có hợp đồng và test.

## 28. Checklist đảm bảo thư viện password hashing được hỗ trợ

- [ ] Có owner và phạm vi dịch vụ dùng password KDF; không để từng endpoint chọn package tùy ý.
- [ ] Xác minh package/repository chính thức, maintainer, security policy và kênh advisory.
- [ ] Xác định version còn được hỗ trợ và phù hợp với runtime/OS/CPU/container production.
- [ ] Ghi cả native backend, ABI, transitive dependencies và image digest vào inventory/SBOM.
- [ ] Dùng lockfile/integrity kiểm soát artifact; cập nhật qua CI, review và rollout có quan sát.
- [ ] Theo dõi CVE/advisory/deprecation và có kế hoạch thay thế khi upstream ngừng hỗ trợ.
- [ ] Chọn API password hashing cấp cao, dùng salt CSPRNG mới mỗi lần tạo verifier.
- [ ] Phân biệt writer scheme mới với legacy verifier readers có allowlist và thời hạn loại bỏ.
- [ ] Lưu algorithm/version/cost/salt/tag và Unicode policy cần thiết để verify record lịch sử.
- [ ] Bảo đảm DB/ORM không truncate hoặc đổi encoding/case của encoded hash.
- [ ] Giới hạn input size, format và cận trên KDF cost trước khi tính toán.
- [ ] Không fallback từ KDF lỗi sang SHA-256 trực tiếp; mismatch khác lỗi KDF/dữ liệu.
- [ ] Rate limit trước KDF, giới hạn concurrency và benchmark CPU/RAM/p95/p99 trên image thật.
- [ ] Kiểm thử hash mới, verify record cũ, sai password, salt ngẫu nhiên và needs-rehash.
- [ ] Kiểm thử interoperability đa ngôn ngữ, Unicode, bcrypt 72-byte và các variant thực sự cần.
- [ ] Triển khai reader tương thích trước writer mới; chuẩn bị rollback không làm mất login.
- [ ] Rehash sau verify hợp lệ và dùng CAS/version để không ghi đè lần đổi/reset mật khẩu khác.
- [ ] Kiểm tra lại trạng thái account/MFA trước khi cấp phiên; đổi/reset password phải quản lý revocation.
- [ ] Có fault injection cho malformed hash, OOM, DB timeout, native dependency missing, rollback và session store lỗi.
- [ ] Không log plaintext password, encoded verifier đầy đủ, pepper, reset token, session/refresh token hoặc request body nhạy cảm.
- [ ] Có metric về package version, scheme/cost legacy, rehash, exception, 401/429/5xx và resource usage.
- [ ] Có playbook bảo mật khi package/backend lỗi hoặc unsupported; exception quản trị có owner và ngày hết hạn.

## 29. Câu hỏi tự kiểm tra

1. **“Thư viện được hỗ trợ” chỉ có nghĩa còn tải được trên package registry đúng không?** Không. Cần xét bảo trì, bảo mật, runtime/OS/CPU và verifier compatibility.
2. **Vì sao phiên bản Argon2id mới có thể gây lỗi cho tài khoản cũ?** Vì API/format/encoding/behavior thay đổi hoặc binary rollback không đọc được record đã lưu.
3. **Ưu điểm của API hash/verify/needs-rehash cấp cao là gì?** Giảm việc ứng dụng tự xử lý salt/metadata và tạo đường nâng cấp có kiểm soát, dù vẫn phải validate và test.
4. **Có thể dùng SHA-256 trực tiếp khi thư viện Argon2id lỗi không?** Không. Nó phá bảo vệ chống dò đoán ngoại tuyến và tạo đường downgrade.
5. **Vì sao phải lưu cost với verifier?** Các hash được tạo ở nhiều thời điểm có tham số khác nhau; verify phải sử dụng tham số của record.
6. **Một lockfile có loại bỏ nhu cầu xem CVE không?** Không. Nó chỉ khóa dependency ở version xác định; vẫn cần giám sát và cập nhật.
7. **SBOM cần ghi native backend không?** Có, khi thực tế package phụ thuộc native component; chỉ liệt kê wrapper có thể bỏ sót phần bị ảnh hưởng.
8. **Tại sao test hai hash mới bằng nhau là sai?** Vì salt ngẫu nhiên nên cùng password thường có encoded hash khác nhau.
9. **Nếu nâng thư viện tạo format mới, nên triển khai reader hay writer trước?** Reader có khả năng đọc format mới nên được triển khai trước khi writer phát hành record mới.
10. **Tại sao verify mismatch và lỗi thư viện phải phân loại riêng?** Một bên là kết quả đăng nhập bình thường, bên kia cần fail closed và cảnh báo.
11. **Điều gì xảy ra nếu rehash sau login ghi đè một lần reset đồng thời?** Mật khẩu cũ có thể sống lại; dùng CAS/credential version và kiểm tra trạng thái trước cấp phiên.
12. **Vì sao “PBKDF2 có trong runtime” không tự chứng minh tuân thủ FIPS?** Yêu cầu tuân thủ có thể gắn với module/provider và cấu hình cụ thể, không chỉ tên thuật toán.
13. **Nếu package mất hỗ trợ nhưng dữ liệu cũ còn hàng triệu verifier, có phải xóa chúng ngay?** Không tự ý. Cần kế hoạch reader tương thích, migration/khôi phục có kiểm soát và giảm rủi ro.
14. **Số KDF đồng thời ảnh hưởng tới việc chọn thư viện như thế nào?** Nó quyết định mức RAM/CPU và khả năng chịu tải; benchmark phải đo dưới concurrency, không chỉ một request.
15. **Nếu lỗi thư viện từng làm lộ plaintext password, chỉ cập nhật package đã đủ chưa?** Chưa. Phải đánh giá phạm vi lộ, đổi/đặt lại bí mật, revoke token và thực hiện playbook sự cố.

**Ghi nhớ:** **Đảm bảo thư viện được hỗ trợ** là một hoạt động **liên tục**, không phải chọn một package rồi quên. Phải xác minh upstream còn bảo trì, package/native backend và runtime phù hợp, build có thể tái lập, bảo vệ chuỗi cung ứng, kiểm thử hash/verify và định dạng legacy, giám sát hiệu năng, chuẩn bị migration/rollback và xử lý lỗ hổng. Dù dùng Argon2id, bcrypt, scrypt hay PBKDF2, mật khẩu chỉ được bảo vệ khi **thuật toán, API, tham số salt/cost, dữ liệu đã lưu và toàn bộ luồng xác thực** cùng hoạt động an toàn trong những phiên bản phần mềm đang triển khai.
