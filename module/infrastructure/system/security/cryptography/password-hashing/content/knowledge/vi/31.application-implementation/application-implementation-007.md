# Dependency update: nâng cấp thư viện password hashing an toàn trong ứng dụng

## 1. Vì sao cập nhật dependency là một phần của bảo mật mật khẩu?

Giả sử nền tảng học tập lưu mật khẩu bằng Argon2id, có salt ngẫu nhiên riêng cho mỗi hash và work factor đủ mạnh. Một ngày, nhóm phát triển cập nhật thư viện password hashing. Unit test đăng ký mới vẫn xanh, nhưng nhiều tài khoản cũ không thể đăng nhập vì phiên bản mới thay đổi cách chấp nhận tham số, giới hạn độ dài đầu vào hoặc API xác minh. Nhóm vận hành vội quay lại bản cũ dù bản đó đang có lỗi bảo mật.

Đây không chỉ là “lỗi cập nhật package”. **Thư viện mật mã là một thành phần của giao thức lưu và xác minh mật khẩu**. Thay đổi dependency có thể ảnh hưởng:

- Khả năng **verify các hash đã lưu từ nhiều năm trước**.
- Thuật toán và tham số **hash mới**: Argon2id, bcrypt, scrypt, PBKDF2, salt, work factor, kiểu encoding.
- Cách **xử lý Unicode, mật khẩu quá dài**, lỗi hash hỏng và exception.
- Chi phí **CPU/RAM**, hiệu năng khi nhiều lượt đăng nhập đồng thời và nguy cơ DoS.
- An toàn **supply chain**: nguồn package, lockfile, artifact, thư viện native, bản vá CVE.
- Chiến lược **rolling deployment, rollback và nâng cấp hash** trên tài khoản thật.

Trong chương **Cài đặt ứng dụng** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, bài **“Dependency update”** tập trung vào cách thay đổi những thành phần phần mềm này mà vẫn bảo đảm mục tiêu cốt lõi: lưu/xác minh mật khẩu chống dò đoán ngoại tuyến, không nhầm password hashing với mã hóa có thể giải mã, dùng salt đúng cách, chọn chi phí tính toán phù hợp và duy trì luồng đăng nhập an toàn.

Sau bài này, bạn cần:

1. Nhận diện **dependency trực tiếp và bắc cầu** liên quan tới password hashing và crypto provider.
2. Hiểu sự khác nhau giữa cập nhật **thư viện**, cập nhật **tham số KDF**, **chuyển thuật toán** và **đổi mật khẩu người dùng**.
3. Thiết kế **compatibility test** với hash lịch sử, bao gồm Unicode, bcrypt 72 byte và phiên bản định dạng.
4. Xây pipeline **kiểm tra nguồn gốc, lockfile, SBOM, advisory, thử nghiệm tải và triển khai từng bước**.
5. Lập kế hoạch **rehash-on-login**, rollback không gây khóa tài khoản và giám sát rủi ro sau release.

**Nguyên tắc:** đừng chỉ kiểm tra `hash(new_password)`. Đường triển khai phải bảo toàn khả năng **verify đúng dữ liệu cũ** và bảo vệ được **hash mới** ngay cả khi phiên bản package, runtime hoặc provider thay đổi.

## 2. Dependency nào ảnh hưởng đến password hashing?

Không phải chỉ package mang tên `argon2`, `bcrypt` hay `password-hashing` mới quan trọng. Một ứng dụng thường có nhiều lớp:

```mermaid
flowchart TD
    A["Ứng dụng đăng ký / đăng nhập / reset"] --> B["Password hashing adapter"]
    B --> C["Argon2id / bcrypt / scrypt / PBKDF2 library"]
    C --> D["Native crypto library hoặc runtime provider"]
    D --> E["Hệ điều hành, CPU/RAM và thư viện hệ thống"]
    A --> F["Framework HTTP, parser Unicode, session, rate limit"]
    A --> G["Database driver và schema lưu verifier"]
    A --> H["KMS / pepper / secret manager (nếu có)"]
    A --> I["Build, package registry, lockfile, CI/CD"]
```

| Thành phần | Ví dụ | Rủi ro khi thay đổi |
| --- | --- | --- |
| **Thư viện password hashing** | `argon2-cffi`, `bcrypt`, thư viện scrypt/PBKDF2 | Đổi API, exception, thuật toán mặc định, giới hạn input và tham số |
| **Native binding/thư viện bắc cầu** | `cffi`, `libargon2`, mã native trong wheel | Thay đổi ABI, nền tảng CPU, cách xử lý bộ nhớ/lỗi |
| **Crypto provider/runtime** | OpenSSL, Python `hashlib`, Java JCE, Node `crypto` | Khả năng hỗ trợ thuật toán, chế độ FIPS, cấu hình bảo mật, mã lỗi |
| **Framework đăng nhập** | Bộ chuyển đổi input, middleware authentication | Thứ tự normalization, lookup, verify và MFA/step-up |
| **Database/ORM** | Column type, collation, migration tool | Cắt chuỗi hash, encode sai, đọc metadata cũ không tương thích |
| **KMS/pepper client** | SDK secret manager, HSM integration | Rotation, cache key, lỗi xác thực khi provider không sẵn |
| **Build và artifact** | Package manager, lockfile, container image | Supply-chain compromise, dependency confusion, bản build không tái lập |
| **Hạ tầng thực thi** | Linux/Windows image, architecture, RAM limit | Throughput, OOM, timeout và giới hạn đồng thời KDF |

**Dependency trực tiếp** là thư viện ứng dụng khai báo rõ. **Dependency bắc cầu** là thư viện do package khác kéo theo. **System dependency** là thư viện/provider được cài trong runtime hoặc OS image. Một bản cập nhật “không sửa file password code” vẫn có thể thay đổi những lớp này.

### 2.1. Bốn thay đổi khác nhau cần ghi riêng

| Thay đổi | Ví dụ | Có cần password người dùng? |
| --- | --- | --- |
| Cập nhật phiên bản thư viện nhưng giữ thuật toán và policy | Bản vá `argon2-cffi` tương thích | Thường không cần đổi mật khẩu; vẫn phải test verify |
| Nâng **work factor** cho hash mới | Tăng Argon2id `m/t/p` hoặc PBKDF2 iterations | Rehash cần **mật khẩu ứng viên đã verify**, không sửa metadata đơn thuần |
| Chuyển thuật toán lưu mật khẩu | bcrypt sang Argon2id | Cần verify bằng thuật toán cũ rồi tạo hash mới sau khi có password hoặc reset hợp lệ |
| Thay mật khẩu do lộ hoặc do người dùng chọn | Người dùng đặt passphrase mới | Phải tạo hash mới với **salt mới**; xử lý phiên/MFA theo chính sách |

Thay `pip install -U ...` không tự nâng những hash đã lưu. **Hash có work factor được lưu theo từng bản ghi**; thư viện mới cần xác minh dữ liệu lịch sử đúng cách.

## 3. Phát hiện nhu cầu cập nhật và xác định phạm vi rủi ro

Một cuộc cập nhật có thể xuất phát từ CVE, thông báo bảo mật của maintainer, lỗi tương thích runtime, yêu cầu FIPS, hết hạn hỗ trợ hoặc kế hoạch nâng mật độ tài nguyên cho Argon2id.

### 3.1. Triage một cảnh báo dependency

Không phải mọi cảnh báo “high severity” đều áp dụng trực tiếp tới đường verify mật khẩu. Ngược lại, package có điểm CVSS vừa phải nhưng cho phép bỏ qua xác minh có thể là sự cố nghiêm trọng.

Đặt các câu hỏi:

1. Package bị ảnh hưởng **có thực sự nằm trong artifact production** không?
2. Phiên bản bị ảnh hưởng có phù hợp với lockfile, container image và thư viện native đang chạy?
3. Điều kiện khai thác là gì: input tùy ý từ client, hash trong database, secret bị lộ, quyền local hay chỉ một code path không dùng?
4. Có **bản vá, workaround hoặc biện pháp cô lập tạm thời** không?
5. Lỗi ảnh hưởng **bảo mật**, **khả dụng**, **tính đúng của password verify** hay **chi phí tài nguyên**?
6. Có kiểm tra được đường tấn công ở môi trường staging bằng dữ liệu tổng hợp mà không đụng tài khoản thật?
7. Nếu đang dùng thư viện native hoặc system OpenSSL, bản package Python/Node/Java đã phản ánh đúng phiên bản binary được chạy chưa?

**Không suy đoán mức độ ảnh hưởng chỉ từ tên thư viện.** Đọc advisory chính thức và đối chiếu phiên bản/đường mã khi lên kế hoạch thực tế. Đặc biệt, package **bị thay thế/từ bỏ hỗ trợ** có thể nguy hiểm dù chưa có advisory công khai.

### 3.2. Không tin một nguồn thông báo duy nhất

Nguồn hữu ích gồm advisory của nhà phát triển, OSV/GitHub Security Advisories, dữ liệu CVE, thông báo distro/runtime và công cụ SCA. Kết quả quét có thể có false positive hoặc không thấy lỗi chưa công bố. Cần **kết hợp danh mục phần mềm đang chạy, mức độ sử dụng và threat model**, không xem một badge “no vulnerabilities” là chứng nhận an toàn hoàn toàn.

## 4. Bảo vệ supply chain khi nâng cấp

Quá trình cập nhật cũng là lúc ứng dụng tải code mới. Nếu package bị thay thế hoặc build pipeline bị chiếm, việc “vá CVE” có thể vô tình đưa code độc hại vào chính đường nhận mật khẩu.

### 4.1. Chọn đúng package và nhà cung cấp

- Dùng **tên package chính thức** từ dự án/registry tin cậy, tránh package tương tự tên (*typosquatting*).
- Xác nhận repository, maintainer, chữ ký/attestation khi hệ sinh thái hỗ trợ và lịch sử phát hành.
- Ưu tiên thư viện được duy trì, có security policy, test và bản vá; không tự viết thuật toán Argon2id/bcrypt.
- Xem nguồn dependency được tải khi build: public registry, registry mirror nội bộ và khả năng **dependency confusion**.
- Giới hạn quyền của CI/CD; không cho build script mới đọc bừa production pepper, token, secret manager hay credential môi trường.

### 4.2. Pin version và giữ lockfile

**Dependency manifest** ghi yêu cầu phiên bản; **lockfile** ghi phiên bản cụ thể, cây dependency và trong nhiều hệ sinh thái có integrity/hash. Khi cập nhật:

1. Chỉnh dependency manifest trong một pull request có giải thích.
2. Tạo lại lockfile bằng package manager được hỗ trợ, review **cả manifest lẫn lockfile**.
3. Giữ build production theo cơ chế **frozen/locked install**, không tự tải `latest` khi khởi động.
4. Đảm bảo container/image, binary/native wheels và runtime được cố định hợp lý; lockfile không tự khóa toàn bộ dependency của OS.
5. Lưu provenance của artifact và khả năng triển khai lại phiên bản cũ **đã biết an toàn** nếu cần.

Lockfile bảo đảm tính nhất quán hơn giữa các môi trường, **không tự chứng minh package không độc hại**. Hash artifact xác minh nội dung tải được có khớp lockfile; nó không xác nhận maintainer có hành vi tốt hay mã không có lỗi.

### 4.3. SBOM và khả năng truy vết

Một **SBOM** (*Software Bill of Materials*) liệt kê thành phần và phiên bản của artifact, hữu ích khi hỏi “những instance nào đang dùng phiên bản crypto provider bị ảnh hưởng?”. SBOM cần có quy trình tạo, cập nhật và liên hệ tới bản build cụ thể; bản SBOM của development có thể khác container production.

Nếu deploy qua nhiều vùng hoặc nhiều tenant, hãy biết **phiên bản nào đang chạy ở mỗi nơi**. Không thể đánh giá việc thư viện mới tương thích với hash cũ nếu không xác định được đa phiên bản trong giai đoạn rolling release.

## 5. Hợp đồng tương thích: dữ liệu password hash phải sống lâu hơn phiên bản package

Trong thực tế, hash có thể được tạo nhiều năm trước khi dependency được nâng cấp. **Backward compatibility** phải dựa trên định dạng lưu thực tế và các phiên bản đã từng sử dụng.

### 5.1. Lưu dữ liệu có thể tự mô tả

Với Argon2id, chuỗi PHC có dạng **minh họa**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
```

Đây là mẫu cấu trúc, **không phải hash thực để xác minh**. Chuỗi chứa biến thể thuật toán, phiên bản, tham số tính toán, salt và verifier. Đối với bcrypt, một chuỗi hash thường mang prefix phiên bản, cost, salt và kết quả theo định dạng của bcrypt.

PBKDF2 và scrypt được gọi trực tiếp qua nhiều API không tự cung cấp một chuỗi chuẩn chung; ứng dụng cần lưu **tên thuật toán, salt, iterations hoặc `N/r/p`, độ dài digest và input policy**.

| Metadata | Vai trò khi cập nhật | Lỗi cần tránh |
| --- | --- | --- |
| `algorithm` / prefix | Chọn đúng verifier cho hash lịch sử | Gọi duy nhất Argon2id cho cả bản ghi bcrypt cũ |
| `algorithm_version` | Tương thích phiên bản định dạng/biến thể | Xóa tiền tố `$2b$` hoặc `$argon2id$` |
| `salt` | Dẫn xuất lại đúng verifier | Sinh salt mới khi verify |
| `cost / m,t,p / N,r,p / iterations` | Verify bằng tham số cũ | Thay số cost trong metadata mà không rehash |
| `digest_length` / encoding | Xác định kích thước và biểu diễn kết quả | Cắt cột database khiến hash thiếu byte |
| `input_policy_version` | Unicode/UTF-8, raw/NFC và xử lý byte | Đổi normalization ngầm làm login sai |
| `pepper_key_version`, nếu có | Chọn đúng cách bảo vệ/secret theo chính sách | Chỉ còn khóa mới nên không verify được hash cũ |
| `created_at` / `hash_updated_at` | Audit và đo tiến độ nâng cấp | Coi rehash là lần đổi mật khẩu của người dùng |

### 5.2. Không dùng default mới làm công thức verify hash cũ

Ví dụ thư viện có thể thay đổi **tham số mặc định khi tạo hash** qua các phiên bản. Điều này không có nghĩa mọi hash cũ cần được diễn giải bằng default mới. **Verifier** phải đọc tham số từ hash đã lưu; **hash mới** nên dùng profile được ứng dụng chọn và thử tải rõ ràng.

Sai:

```python
# PHẢN VÍ DỤ: tự hash lại bằng salt mới rồi so toàn bộ chuỗi.
new_hash = password_hasher.hash(candidate_password)
return new_hash == stored_hash
```

Đúng về nguyên tắc:

```python
# Dùng API verify của thư viện có hỗ trợ định dạng lịch sử.
return password_hasher.verify(stored_hash, candidate_password)
```

Khi verify thất bại, **không tự động thử mọi thuật toán, mọi cách chuẩn hóa và mọi cost có thể nghĩ ra**. Việc đó mở rộng không gian mật khẩu được chấp nhận, làm tăng CPU/RAM và tạo kênh timing. Chọn verifier theo **metadata đáng tin cậy của server** và tập định dạng được phép.

## 6. Những thay đổi dễ gây regression khi nâng cấp

| Nhóm thay đổi | Ví dụ có thể xảy ra | Test bắt buộc |
| --- | --- | --- |
| API | Đổi tên hàm, keyword, kiểu trả về | Compile/import và integration test |
| Exception | Hash sai/hỏng ném loại lỗi khác | Sai mật khẩu không gây HTTP 500; hash hỏng bị xử lý an toàn |
| Default Argon2id | Thay memory/time/parallelism mặc định | Pin profile, đo RAM/latency và kiểm tra hash mới |
| bcrypt input | Thay hành vi với input vượt 72 byte | Regression cho đăng ký mới và verify legacy |
| Unicode | Thay encoding, normalization hoặc tiền xử lý | Round-trip NFC/decomposed, emoji, whitespace |
| Native ABI | Wheel/library không tương thích OS/CPU | Smoke test trong đúng container/architecture |
| OpenSSL/FIPS | Provider/thuật toán không khả dụng hoặc có policy khác | Test đúng runtime/chế độ cấu hình |
| Định dạng hash | Phân tích prefix hoặc delimiter chặt hơn | Verify fixture của từng định dạng lịch sử |
| KMS/pepper | Thay SDK, retry và phiên bản khóa | Test lỗi KMS, rotation và không fail-open |
| Performance | Thư viện mới tiêu CPU/RAM khác dù cost như cũ | Benchmark throughput, concurrency, p95/p99, peak RAM |
| Thời gian xử lý | Nhánh tài khoản không tồn tại chạy khác tài khoản có hash | Test timing leak và account enumeration có kiểm soát |
| Logging | Exception hoặc debug có nội dung request | Không rò password/OTP/pepper/hash vào log |

### 6.1. Bcrypt: 72 byte là giới hạn byte, không phải ký tự

Nhiều triển khai bcrypt truyền thống xử lý tối đa **72 byte đầu vào**; có phiên bản thư viện **âm thầm cắt**, có phiên bản khác **báo lỗi** nếu vượt giới hạn. Một bản nâng cấp có thể biến đường verify legacy vốn chấp nhận mật khẩu dài thành lỗi `ValueError` hoặc trạng thái không đăng nhập được.

Ví dụ:

```python
password = "🔒" * 19
assert len(password) == 19
assert len(password.encode("utf-8")) == 76
```

Thiết kế an toàn:

- Với **mật khẩu mới** trên bcrypt, kiểm tra giới hạn byte và **không cắt âm thầm**; ưu tiên Argon2id khi phù hợp nhu cầu passphrase dài.
- Với **hash bcrypt lịch sử**, biết rõ phiên bản và quy tắc xử lý input đã áp dụng khi tạo. Cần duy trì verifier tương thích **có kiểm soát** cho giai đoạn chuyển đổi.
- Không thử nhiều phép cắt, NFC/NFKC, SHA-256 trước bcrypt theo kiểu đoán mò để làm người dùng “vào được”.
- Cân nhắc nâng cấp sau verify thành công hoặc reset an toàn cho những tài khoản không thể chuyển đổi tương thích.

**Không khẳng định mọi phiên bản bcrypt đều hành xử giống nhau.** Khi xây kế hoạch thực tế, đọc release notes của đúng thư viện/ngôn ngữ và kiểm thử bằng fixture sản xuất mô phỏng.

### 6.2. Argon2id: default không phải policy

Không để việc nâng package vô tình làm tất cả hash mới tốn RAM cao gấp nhiều lần hoặc yếu đi. Các profile `memory_cost`, `time_cost` và `parallelism` nên được **quản lý bằng cấu hình đã kiểm chứng** của ứng dụng.

Nếu thư viện thay đổi default, chưa chắc là lỗi: cập nhật có thể phản ánh lời khuyên bảo mật mới. Tuy nhiên **việc thay work factor là một quyết định vận hành và bảo mật riêng**, cần benchmark trong điều kiện tải và đo tài nguyên.

### 6.3. PBKDF2, scrypt và crypto provider

Nếu dùng `hashlib.pbkdf2_hmac` hoặc `hashlib.scrypt`, cập nhật Python/OpenSSL/OS có thể ảnh hưởng khả năng hỗ trợ thuật toán, memory cap, exception hoặc hiệu năng. Với Java, nhà cung cấp `SecretKeyFactory`/JCE và dạng mã hóa password cần được kiểm tra. Với Node.js, bản Node/OpenSSL có thể tác động các API `crypto`.

Không chỉ chạy test ở máy phát triển: **test trong image và cấu hình gần giống production**, nhất là khi hệ thống có FIPS hoặc giới hạn RAM/cgroup khác nhau.

## 7. Xây compatibility test với hash lịch sử

Đây là phần quan trọng nhất của một dependency update trong dịch vụ xác thực: **một bản ghi có thể được tạo bởi phiên bản cũ, nhưng được xác minh bởi phiên bản mới**.

### 7.1. Dùng fixture nhân tạo, không lấy mật khẩu người dùng thật

Lập bộ fixture có kiểm soát trong môi trường thử nghiệm:

```text
fixture_id
algorithm + version
input_policy_version (raw_utf8, nfc_utf8, ...)
cost parameters / known library generation
stored_hash
synthetic_password (chỉ trong test fixture)
expected_verify_correct
expected_verify_wrong
```

Nguồn fixture nên bao gồm **các phiên bản từng chạy trong production**, không chỉ phiên bản hiện tại. Tạo chúng bằng công cụ thử nghiệm được phê duyệt và dữ liệu **giả lập**, không sao chép hash/mật khẩu thực sang repository.

Nếu test chứa cặp password–hash, dùng password **không dùng ở bất kỳ tài khoản thật nào**. Đánh dấu fixture rõ ràng để không nhầm thành dữ liệu production; không ghi fixture secret vào logs CI nếu không cần.

### 7.2. Ma trận kiểm thử tối thiểu

| Nhóm fixture | Verify đúng | Verify sai | Điều cần quan sát |
| --- | --- | --- | --- |
| Argon2id với profile cũ | Có | Có | Đọc đúng `m,t,p` và salt lịch sử |
| Argon2id profile hiện tại | Có | Có | Tạo hash mới đúng cấu hình, không phụ thuộc default |
| bcrypt có password dưới 72 byte | Có | Có | Prefix, cost, Unicode |
| bcrypt legacy từng xử lý input dài | Có điều kiện theo policy legacy | Có | Khác biệt truncate/exception ở phiên bản mới |
| scrypt với `N,r,p` cũ | Có | Có | Giới hạn bộ nhớ và metadata server quản lý |
| PBKDF2-HMAC-SHA256 với iterations cũ | Có | Có | Salt, số vòng và digest length |
| Unicode NFC/decomposed | Có theo input policy | Có | Giữ tương thích chính sách lịch sử |
| Whitespace và NUL | Có nếu legacy cho phép | Có | Không tự `trim()` hoặc cắt kiểu C-string |
| Hash hỏng/truncated/algorithm lạ | Không | Không | Không cấp phiên; không để exception thành bypass |
| Pepper key version lịch sử | Có nếu khóa còn được cho phép | Có | KMS không sẵn phải xử lý an toàn |

Một hash hỏng không được “sửa” bằng cách bỏ kiểm tra và cấp phiên; phải từ chối an toàn, ghi sự kiện nội bộ vừa đủ và có đường khôi phục hợp lệ cho người dùng.

### 7.3. Những phép kiểm không nên dùng

Không khẳng định hai hash tạo từ cùng password phải bằng nhau — **salt mới** làm chuỗi khác nhau. Không lấy sự trùng lặp của hash mới làm điều kiện pass.

Các assertion có ích là:

- `verify(stored_old_hash, correct_password)` thành công.
- `verify(stored_old_hash, wrong_password)` thất bại.
- Hash mới có **thuật toán, salt và cost hiện hành**.
- Hệ thống không đổi `password_changed_at` chỉ vì rehash cùng mật khẩu.
- Đường đăng nhập không bypass MFA/rate limit/session policy.

## 8. Ví dụ Python: cố định Argon2id profile và thử tương thích

Đây là **mã minh họa cách dùng `argon2-cffi`**, không chạy trực tiếp trong bài học và không thay thế bước benchmark/QA. Nó tạo fixture tổng hợp và phân biệt hash với verify.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError


# Chỉ minh họa cấu hình đã được ứng dụng lựa chọn.
# Cần benchmark lại với CPU/RAM và concurrency production.
CURRENT_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB (~64 MiB cho mỗi tác vụ).
    parallelism=1,
    salt_len=16,
    hash_len=32,
)


def create_new_argon2id_hash(new_password: str) -> str:
    # Trước khi gọi: password policy, compromised blocklist và Unicode
    # normalization/encoding phải được áp dụng theo contract ứng dụng.
    return CURRENT_HASHER.hash(new_password)


def verify_existing_argon2id_hash(
    stored_hash: str, password_candidate: str
) -> bool:
    try:
        # Lấy salt/cost từ stored_hash; không tạo salt mới khi verify.
        return CURRENT_HASHER.verify(stored_hash, password_candidate)
    except (InvalidHashError, VerificationError):
        return False
```

Ví dụ round-trip:

```python
test_password = "Synthetic-Strong-Passphrase-For-Tests!🔒"
first = create_new_argon2id_hash(test_password)
second = create_new_argon2id_hash(test_password)

assert first != second               # Hai salt ngẫu nhiên thường khác.
assert verify_existing_argon2id_hash(first, test_password)
assert verify_existing_argon2id_hash(second, test_password)
assert not verify_existing_argon2id_hash(first, "wrong-password")
```

Trong test nâng cấp package, **không chỉ tạo fixture bằng package mới rồi test nó với chính package mới**. Việc đó kiểm tra đường hiện tại, không chứng minh tương thích ngược. Cần lưu **fixture synthetic đã được tạo bằng phiên bản lịch sử** rồi chạy verify bằng phiên bản chuẩn bị triển khai.

### 8.1. Dùng `check_needs_rehash` đúng mục đích

`argon2-cffi PasswordHasher` có API `check_needs_rehash(stored_hash)` để xem tham số trong hash có khác profile hiện tại hay không. Nhưng một **khác biệt tham số không chứng minh profile hiện tại mạnh hơn**. Nếu cấu hình bị thay thấp xuống do nhầm lẫn, gọi rehash sẽ vô tình **hạ chuẩn bảo mật**.

Một đường đăng nhập tham khảo:

```python
def verify_and_offer_rehash(
    stored_hash: str, candidate: str
) -> tuple[bool, str | None]:
    if not verify_existing_argon2id_hash(stored_hash, candidate):
        return False, None

    # Chỉ chạy khi policy hiện tại đã được phê duyệt là phù hợp;
    # không dựa vào default thư viện mới hoặc dữ liệu client.
    if CURRENT_HASHER.check_needs_rehash(stored_hash):
        return True, CURRENT_HASHER.hash(candidate)  # Salt mới.
    return True, None
```

Đây là **đề xuất hash mới**, chưa phải lệnh ghi DB. Production phải:

1. Xác minh account/MFA/session và các điều kiện luồng đăng nhập.
2. Kiểm soát ngân sách CPU/RAM trước khi làm rehash thứ hai.
3. Dùng **compare-and-swap/conditional update** để tránh ghi đè mật khẩu vừa được đổi hoặc reset.
4. Không thay `password_changed_at` nếu chỉ rehash cùng password.
5. Có cơ chế xử lý trường hợp định dạng hash không nằm trong danh sách được hỗ trợ.

### 8.2. Ngoại lệ và API đổi giữa phiên bản

Một số phiên bản API có thể khác nhau về loại exception, typing hoặc hỗ trợ input. Bộ test phải xác nhận:

```text
correct password   -> verify succeeds
wrong password     -> controlled authentication failure
malformed hash     -> controlled authentication failure + internal alert
unsupported format -> controlled failure / recovery, never bypass
resource limit     -> controlled rejection, no secret in error/log
```

Không catch toàn bộ mọi exception rồi mặc định cấp quyền. Với lỗi hệ thống như KMS unavailable hoặc memory allocation failure, **không được coi là verify thành công**; cần xử lý availability riêng thay vì nuốt lỗi mà không giám sát.

## 9. Ví dụ Python: quy tắc tương thích PBKDF2 và Unicode

Để thấy vì sao dependency update liên quan nhiều hơn một version string, xét PBKDF2 được gọi trực tiếp. Ứng dụng phải lưu salt, iterations và quy tắc chuyển Unicode thành bytes.

```python
import hashlib
import hmac
import secrets
import unicodedata

PBKDF2_PROFILE = {
    "algorithm": "pbkdf2_hmac_sha256",
    "iterations": 600_000,  # Giá trị minh họa; kiểm tra policy thực tế.
    "dklen": 32,
    "salt_bytes": 16,
    "input_policy": "nfc_utf8_v1",
}


def encode_for_password_kdf(password: str, policy: str) -> bytes:
    if policy == "nfc_utf8_v1":
        return unicodedata.normalize("NFC", password).encode("utf-8")
    if policy == "raw_utf8_v0":
        return password.encode("utf-8")
    raise ValueError("Unsupported input policy")


def pbkdf2_new_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(PBKDF2_PROFILE["salt_bytes"])
    prepared = encode_for_password_kdf(
        password, PBKDF2_PROFILE["input_policy"]
    )
    digest = hashlib.pbkdf2_hmac(
        "sha256", prepared, salt,
        PBKDF2_PROFILE["iterations"], dklen=PBKDF2_PROFILE["dklen"]
    )
    return {
        "algorithm": PBKDF2_PROFILE["algorithm"],
        "input_policy": PBKDF2_PROFILE["input_policy"],
        "iterations": PBKDF2_PROFILE["iterations"],
        "salt_hex": salt.hex(),
        "digest_hex": digest.hex(),
    }


def pbkdf2_verify_record(record: dict[str, object], password: str) -> bool:
    try:
        if record["algorithm"] != "pbkdf2_hmac_sha256":
            return False
        iterations = int(record["iterations"])
        if not 100_000 <= iterations <= 2_000_000:
            return False  # Trần và floor phụ thuộc profile lịch sử thực.
        salt = bytes.fromhex(str(record["salt_hex"]))
        expected = bytes.fromhex(str(record["digest_hex"]))
        if len(salt) != 16 or len(expected) != 32:
            return False
        prepared = encode_for_password_kdf(
            password, str(record["input_policy"])
        )
        actual = hashlib.pbkdf2_hmac(
            "sha256", prepared, salt, iterations, dklen=32
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError):
        return False
```

Ví dụ:

```python
legacy_text = "Cafe\u0301-For-Test"
record = pbkdf2_new_record(legacy_text)

assert pbkdf2_verify_record(record, "Caf\u00e9-For-Test")
assert not pbkdf2_verify_record(record, "Cafe-For-Test")
```

**Lưu ý:** mã giới thiệu profile, encoding và validation metadata; không hoàn chỉnh cho production. Cần trần kích thước mật khẩu, quota KDF, bảo vệ giao dịch, input policy dành cho các hash legacy khác, MFA và log an toàn.

Khi cập nhật dependency hoặc runtime, nếu vô tình chuyển từ `raw_utf8_v0` sang `nfc_utf8_v1` cho **mọi hash cũ**, tập mật khẩu được chấp nhận sẽ thay đổi. **Không tự sửa metadata input policy theo mặc định mới**. Khi người dùng đổi/reset mật khẩu hoặc có một kế hoạch migration đã đánh giá, mới tạo hash mới theo policy tương ứng.

## 10. Rehash và migration: nâng thư viện không đồng nghĩa nâng mọi tài khoản

Một ứng dụng lâu năm có thể chứa nhiều loại hash:

```text
User A: Argon2id với m/t/p cũ
User B: bcrypt cost cũ
User C: PBKDF2-HMAC-SHA256 iterations cũ
User D: scrypt N/r/p cũ

Ứng dụng mới: muốn tạo mọi hash mới bằng Argon2id profile hiện hành.
```

Đường xử lý cần có **dispatcher theo metadata**, không chọn thuật toán chỉ dựa vào một biến global.

```mermaid
flowchart TD
    A["POST /login: account + password"] --> B["Rate limit, giới hạn input và KDF concurrency"]
    B --> C["Đọc hash + thuật toán + input policy từ DB"]
    C --> D{"Định dạng lịch sử được phép?"}
    D -->|Không| E["Từ chối an toàn / đường khôi phục"]
    D -->|Có| F["Verify bằng thuật toán, salt, cost và encoding cũ"]
    F --> G{"Password đúng?"}
    G -->|Không| H["Lỗi chung; không cấp session"]
    G -->|Có| I["Account state, MFA/step-up và risk policy"]
    I --> J{"Cần rehash theo policy đã phê duyệt?"}
    J -->|Không| K["Hoàn tất xác thực; session phù hợp"]
    J -->|Có| L["Hash lại với salt mới + Argon2id profile hiện tại"]
    L --> M["Conditional update, không ghi đè đổi mật khẩu"]
    M --> K
```

### 10.1. Không thể rehash từ hash cũ nếu không có mật khẩu

Password hashing **không phải mã hóa có thể giải mã**. Nếu chỉ có bcrypt/PBKDF2 hash cũ mà không có password, không thể tính `Argon2id(password)` mới từ verifier đó. Các lựa chọn thực tế:

- **Rehash-on-login:** sau khi verify mật khẩu người dùng nhập đúng.
- **Password change/reset có xác minh:** với tài khoản lâu không đăng nhập hoặc định dạng cũ phải loại bỏ.
- **Duy trì verify legacy trong giai đoạn chuyển tiếp**: giám sát và đặt ngày ngừng hỗ trợ theo rủi ro.

Không bao giờ yêu cầu logging password rõ “tạm thời để migration”. Không dùng reversible encryption cho mật khẩu để giải quyết vấn đề nâng cấp.

### 10.2. Cập nhật có điều kiện để tránh race

Giả sử:

1. Request A verify password cũ, bắt đầu tính hash Argon2id mới.
2. Request B hoàn tất **đổi mật khẩu** và ghi hash cho password mới.
3. Request A hoàn tất, ghi đè bằng hash của **password cũ**.

Nếu không có điều kiện cạnh tranh, request A có thể làm password cũ hợp lệ trở lại.

```sql
-- Pseudocode; cú pháp phụ thuộc hệ quản trị DB.
UPDATE accounts
SET password_hash = :rehash_result,
    hash_updated_at = :now
WHERE account_id = :account_id
  AND password_hash = :old_hash
  AND credential_version = :expected_credential_version;
```

Chỉ coi rehash thành công nếu số hàng cập nhật đúng yêu cầu. **Không tự cập nhật `password_changed_at` hoặc xóa cờ compromise** khi chỉ làm rehash. Luồng đổi/reset mật khẩu phải tăng `credential_version` và xử lý session phù hợp.

### 10.3. Không tự hạ work factor khi cập nhật dependency

`check_needs_rehash` báo **khác profile**, không có nghĩa profile mới mạnh hơn. Có thể xảy ra trường hợp thư viện mới có default thấp hơn, test không phát hiện, và rehash khiến hàng nghìn hash bị **hạ chi phí**.

Policy phải được **duyệt riêng**, ghi lại cấu hình hiện hành cùng lý do lựa chọn, benchmark và điều kiện phần cứng. Khi một tham số thay đổi, đánh giá **cả bảo mật và khả dụng**; đặc biệt Argon2id/scrypt có chi phí RAM.

## 11. Benchmark sau khi cập nhật: CPU, RAM, latency và nguy cơ DoS

Hai phiên bản thư viện cùng chạy một hash với `m=65536, t=3, p=1` không nhất thiết có cùng latency trên mọi runtime, CPU hoặc binary. Cần benchmark **đúng artifact chuẩn bị deploy**.

### 11.1. Các phép đo cần có

| Chỉ số | Vì sao cần? |
| --- | --- |
| Latency verify p50/p95/p99 | Người dùng và timeout có bị ảnh hưởng? |
| Peak resident memory / RSS | Argon2id/scrypt có làm vượt memory limit? |
| CPU utilization và throughput | Năng lực đăng nhập đồng thời sau upgrade |
| Queue length/timeout/rejection | Backpressure có hoạt động? |
| Số tác vụ KDF đồng thời | Có chặn DoS trước khi cạn RAM không? |
| Tỷ lệ sai mật khẩu/exception | API có regression, case legacy bị từ chối không? |
| Thời gian rehash và khối lượng rehash | Rolling upgrade có tạo thác tải không? |
| Tỷ lệ MFA/login hoàn tất | Verify đúng có tiếp tục qua MFA và session không? |

### 11.2. Ước lượng bộ nhớ song song

Ví dụ một phép Argon2id dùng khoảng **64 MiB bộ nhớ làm việc** và instance cho chạy tối đa **24 phép KDF đồng thời**:

```text
24 × 64 MiB = 1536 MiB ≈ 1,5 GiB
```

Đây chỉ là ước lượng sơ bộ; còn overhead của runtime, native library, web server, bộ đệm, các task khác và cơ chế allocator. **Không chọn concurrency bằng phép nhân này rồi triển khai luôn**; đo trên container với giới hạn thực tế, bao gồm cả rehash.

Một update có thể tăng chi phí thêm dù không đổi policy. Nếu tải vượt ngưỡng, điều chỉnh **quota KDF, admission, queue hữu hạn, khả năng phục vụ hoặc lộ trình rollout**, không âm thầm hạ tham số hash để “chữa” CPU.

### 11.3. Rate limiting và dummy verify

Để hạn chế timing leak/liệt kê tài khoản, hệ thống có thể thực hiện **dummy verify** khi account không tồn tại. Việc này có chi phí KDF thật. Sau khi nâng dependency, nếu latency hoặc RAM tăng, bot thử các định danh lạ có thể gây quá tải.

Đặt rate limit đa chiều và giới hạn concurrency **trước** bước KDF. Không tạo dummy hash mới cho mỗi request, không để việc xử lý lỗi dependency khiến nhánh không có tài khoản chạy nhanh vượt trội.

## 12. Triển khai theo giai đoạn, rollback và tính tương thích hai chiều

Một bản cập nhật thư viện mật mã thường triển khai trên nhiều instance. Có lúc **bản cũ và bản mới cùng chạy**. Nếu bản mới tạo hash theo định dạng hay tham số mà bản cũ **không verify được**, người dùng có thể đăng nhập thành công trên instance mới nhưng thất bại ở instance cũ.

### 12.1. Compatibility matrix cho rolling deploy

| Kịch bản | Phiên bản cũ | Phiên bản mới | Yêu cầu |
| --- | --- | --- | --- |
| Verify hash legacy | Phải hoạt động theo quy tắc cũ | Phải tiếp tục hoạt động | Test với fixture lịch sử |
| Verify hash tạo bởi bản mới | Có thể chưa hỗ trợ thuật toán/định dạng mới | Phải hoạt động | Không bật ghi định dạng mới trước khi mọi reader hỗ trợ |
| Rehash-on-login | Có thể không biết profile mới | Có thể viết profile mới | Feature flag/compatibility gate |
| Rollback application | Bản cũ phải verify dữ liệu đã được ghi khi nâng cấp | Bản mới có thể đã phát hành verifier mới | Kiểm tra rollback trước khi bật writer mới |
| Rollback DB schema | Có thể mất metadata mới | Cần metadata đầy đủ | Ưu tiên schema additive/expand-contract |

### 12.2. Quy trình triển khai “reader trước, writer sau”

1. **Đánh giá định dạng mới**: bản cũ có đọc được không? Nếu không, phải quyết định một giai đoạn tương thích.
2. Triển khai bản mới có **khả năng verify cả cũ lẫn mới** nhưng **vẫn tạo hash theo profile cũ** trong giai đoạn đầu khi cần.
3. Xác nhận toàn bộ instance và worker liên quan đã chạy reader tương thích.
4. Bật việc tạo hash mới/rehash bằng **feature flag server-side** sau khi QA và benchmark.
5. Giám sát error rate, thất bại đăng nhập, rehash, memory, MFA, khôi phục.
6. Chỉ loại bỏ verifier legacy khi không còn account phụ thuộc hoặc có quy trình reset hợp lệ, và đã duyệt phương án rollback.

Không chạy migration đồng loạt tự “chuyển hash” mà không có mật khẩu. Và **không** dùng một feature flag do client gửi để cho phép dùng thuật toán yếu hoặc bypass verify.

### 12.3. Rollback code không tự rollback dữ liệu

Nếu package mới đã ghi Argon2id hash mà package cũ chỉ hỗ trợ bcrypt, quay code về bản cũ có thể khiến tài khoản mới/đã rehash **không đăng nhập được**. Rollback phải tính **tính tương thích của dữ liệu đã ghi**, không chỉ file image.

Một kế hoạch phù hợp có thể giữ đường verifier mới trong bản rollback đã chuẩn bị trước, hoặc trì hoãn bật writer mới cho đến khi cửa sổ rollback an toàn. Không hạ đồng loạt hash mới về thuật toán yếu để tiện rollback nếu không có quyết định rủi ro và cơ chế an toàn.

## 13. Pipeline kiểm tra cập nhật dependency theo từng lớp

Một ví dụ workflow:

```mermaid
flowchart TD
    A["Nhận đề xuất / advisory cập nhật"] --> B["Xác nhận package, phiên bản, phạm vi ảnh hưởng"]
    B --> C["Review source, lockfile, SBOM, changelog"]
    C --> D["Build hermetic / frozen install từ nguồn tin cậy"]
    D --> E["Static/security scan + kiểm tra artifact"]
    E --> F["Test API/hash mới + fixture hash lịch sử"]
    F --> G["Test Unicode, bcrypt 72 byte, exception, MFA"]
    G --> H["Benchmark CPU/RAM, concurrency, latency, DoS"]
    H --> I{"Có tương thích và đạt guardrail?"}
    I -->|Không| J["Giữ bản ổn định, sửa kế hoạch / blocker"]
    I -->|Có| K["Canary + shadow metrics"]
    K --> L["Triển khai reader tương thích"]
    L --> M["Bật writer/rehash có kiểm soát"]
    M --> N["Theo dõi, xử lý sự cố, cập nhật SBOM/tài liệu"]
```

### 13.1. Static scan và review không thay behavior test

Lint/test có thể xanh dù ứng dụng **không thể verify hash cũ**. Mặt khác, compatibility test có thể xanh nhưng package mới có vulnerability. Hai nhóm kiểm tra phải **cùng tồn tại**:

- **Supply-chain/security review:** nguồn package, advisory, license, SBOM, lockfile, registry, artifact provenance.
- **Behavior/cryptographic review:** hash/verify, salt, cost, input policy, exception, pepper, timing, migration, session, MFA.
- **Operational review:** CPU/RAM, concurrency, load test, canary, rollback và runbook.

### 13.2. Không chạy thử nghiệm trên tài khoản production

Không sử dụng mật khẩu thật để tạo fixture. Nếu cần thống kê mức độ hash legacy, có thể query **metadata không chứa mật khẩu** từ cơ sở dữ liệu qua quy trình vận hành được phép; không đưa password hash hoặc dữ liệu định danh cần bảo vệ vào CI/log.

Việc thử password hash ở staging nên dùng dữ liệu **tổng hợp**. Không brute force hoặc fuzz tải lớn lên endpoint production để xem thư viện có chịu được không.

## 14. Quan sát sau release: biết lỗi trước khi người dùng phải gọi hỗ trợ

Không chỉ dựa vào số package đã cập nhật. Đo **đường đăng nhập và trạng thái hash**:

| Chỉ số | Đọc như thế nào? |
| --- | --- |
| `login_verify_success_rate` | Giảm đột ngột có thể do regression, nhưng cũng do bot/tăng sai mật khẩu |
| `login_verify_exception_rate` theo algorithm/profile | Tăng sau upgrade có thể là mất tương thích định dạng |
| `login_legacy_profile_distribution` | Biết còn bao nhiêu hash bcrypt/PBKDF2/cost cũ |
| `rehash_attempted/succeeded/conflicted` | Đo hiệu quả migration và race |
| `argon2_verify_p95/p99` và RAM | Chi phí thư viện mới có vượt guardrail? |
| `mfa_completion_rate` | Không nhầm password đúng với login hoàn tất |
| `account_recovery_rate` | Tăng có thể báo hiệu người dùng bị khóa bởi lỗi verify |
| `rate_limit_rejection_rate` | Tránh tưởng lỗi thư viện là do bị bot chặn |
| `app_version / crypto_lib_version` | Định vị canary/instance bị lỗi |

Audit event có thể ghi **tên thuật toán, profile, phiên bản thư viện, rule ID và kết quả**, nhưng **không ghi mật khẩu, token reset, TOTP, pepper, session cookie, request body**. Password hash là dữ liệu nhạy cảm có thể hỗ trợ tấn công ngoại tuyến; không đưa toàn bộ verifier vào hệ thống metrics công khai.

### 14.1. Phân biệt lỗi khách hàng và lỗi hệ thống

| Dấu hiệu | Không nên kết luận vội | Hành động phù hợp |
| --- | --- | --- |
| Nhiều mật khẩu sai | Thư viện mới sai | Xem nguồn bot, rate limit và phân bố theo phiên bản |
| Hash hỏng tăng ở phiên bản mới | Người dùng quên mật khẩu | Kiểm tra parser, encoding, DB column và compatibility |
| Verify chậm | Kẻ tấn công chắc chắn đang hoạt động | So sánh KDF cost, library, CPU, RAM, rehash và workload |
| MFA hoàn tất giảm | Lỗi hash duy nhất | Xem session/IdP/MFA cùng đợt deploy |
| Nhiều tài khoản phải reset | Người dùng đặt mật khẩu kém | Có thể do mất tương thích bcrypt/Unicode/pepper |

### 14.2. Runbook khi phát hiện regression nghiêm trọng

1. **Dừng mở rộng rollout**, tắt writer/rehash mới nếu feature flag cho phép và không hạ an toàn.
2. Phân tách ảnh hưởng theo version/algorithm/profile, kiểm tra log **không có secret** và fixture synthetic.
3. Nếu cần rollback, đảm bảo phiên bản nhận rollback **verify được tất cả định dạng đã được ghi**.
4. Nếu có lỗ hổng bypass hoặc dữ liệu bị chiếm, chuyển incident response; đánh giá phiên đang hoạt động, reset và thông báo.
5. Sửa tương thích/triển khai bản vá trong staging, rồi canary lại. Không “chữa” bằng cách bỏ exception và cấp session, tắt MFA hoặc giảm work factor tùy tiện.

## 15. Bảo mật các thao tác đăng ký, đăng nhập, reset và đổi mật khẩu sau cập nhật

Dependency update phải được thử **xuyên vòng đời**, không chỉ hàm hash:

| Luồng | Cần bảo đảm sau update |
| --- | --- |
| **Đăng ký** | Salt CSPRNG mới, password policy/Unicode nhất quán, hash với profile được duyệt |
| **Đăng nhập** | Verify hash lịch sử đúng, lỗi chung, không account enumeration, rate limit trước KDF |
| **MFA/step-up** | Không cấp full session ngay khi password đúng nếu còn MFA; grant scope hẹp |
| **Đổi mật khẩu** | Xác thực lại, tạo hash với salt mới, revoke session theo chính sách |
| **Reset mật khẩu** | Token entropy cao, hạn ngắn, dùng một lần, tạo hash/salt mới sau xác minh |
| **Khôi phục MFA** | Không mặc định xóa MFA vì reset password hoặc thư viện lỗi |
| **Rehash-on-login** | Sau verify đúng, cấu hình mới được duyệt, cập nhật có điều kiện |
| **Pepper/KMS** | Đọc đúng key version, xử lý outage an toàn, không bỏ bước verify |

### 15.1. Account enumeration trong giai đoạn upgrade

Khi thư viện mới xử lý exception khác, một lỗi hash hỏng có thể khiến backend trả `500` cho tài khoản tồn tại, trong khi định danh không tồn tại vẫn trả `401`. Đó là một **kênh liệt kê** có thể phát sinh sau dependency update.

Kiểm thử phản hồi/status/timing cho trường hợp account có/không có và hash hợp lệ/hỏng. Không nhất thiết toàn bộ thời gian phản hồi phải bằng nhau tuyệt đối, nhưng nên giảm chênh lệch dễ khai thác, dùng dummy verify nếu thích hợp và có **quota để tránh DoS**.

### 15.2. Không đánh đổi hash mạnh để “đăng nhập lại được”

Nếu update làm bcrypt legacy thất bại cho một nhóm password Unicode dài, không giải quyết bằng cách chuyển toàn bộ ứng dụng sang `SHA256(password)` hoặc bỏ MFA. Cần duy trì verifier legacy có kiểm soát, hỗ trợ reset an toàn hoặc sửa input compatibility theo chính sách đã áp dụng trong quá khứ.

**Không chấp nhận hash do client tự gửi thay password** nếu giao thức không được thiết kế để chống replay: hash có thể trở thành password-equivalent secret.

## 16. Bộ kiểm thử cần có trước khi chấp thuận dependency update

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| DU-01 | Tạo hash Argon2id mới sau update | Thuật toán/profile được duyệt, salt mới cho mỗi hash |
| DU-02 | Verify hash Argon2id tạo bởi phiên bản cũ | Đúng password thành công, sai password thất bại |
| DU-03 | Verify bcrypt legacy dưới 72 byte | Vẫn tương thích prefix/cost/input policy |
| DU-04 | bcrypt legacy đã chấp nhận password dài | Có kế hoạch tương thích rõ; không khóa tài khoản ngoài dự kiến |
| DU-05 | Tạo password bcrypt mới vượt 72 byte | Không cắt âm thầm; từ chối rõ hoặc dùng KDF phù hợp |
| DU-06 | Verify PBKDF2 iterations cũ | Sử dụng salt/cost lịch sử, không tự áp iterations mặc định mới |
| DU-07 | Verify scrypt N/r/p cũ | Không bị lỗi crypto provider/giới hạn RAM không dự kiến |
| DU-08 | Unicode NFC, decomposed, emoji, whitespace | Hành vi theo input policy của từng tài khoản |
| DU-09 | Hash malformed/truncated/algorithm không hỗ trợ | Từ chối an toàn, không cấp phiên, không lộ lỗi nội bộ |
| DU-10 | Pepper key version cũ | Verify hợp lệ theo chính sách và secret tương ứng |
| DU-11 | KMS/pepper không khả dụng | Không fail-open hoặc bỏ pepper |
| DU-12 | Hai lần hash cùng password | Hash thường khác do salt; cả hai verify đúng |
| DU-13 | Wrong password | Không nâng hash/không cấp phiên |
| DU-14 | Rehash do nâng cost | Sau verify đúng, salt mới, update có điều kiện |
| DU-15 | Rehash cũ chạy cùng password change | Không ghi đè password mới |
| DU-16 | Rehash không phải đổi password | Giữ nguyên `password_changed_at` |
| DU-17 | Hash mới của instance canary gặp instance cũ | Verify được hoặc writer mới vẫn tắt |
| DU-18 | Rollback sau khi có hash mới | Bản rollback còn đọc được format đã ghi |
| DU-19 | API password verify ném exception mới | Mapping lỗi an toàn, không `500` rò dữ liệu hoặc bypass |
| DU-20 | Account không tồn tại và hash tồn tại bị lỗi | Không có thông điệp/timing rõ rệt để liệt kê tài khoản |
| DU-21 | Bot gửi request KDF đồng thời | Quota CPU/RAM, queue và rate limit giữ tải an toàn |
| DU-22 | Argon2id/scrypt benchmark ở container production-like | p95/p99, peak RSS và throughput đạt guardrail |
| DU-23 | Đăng nhập đúng nhưng MFA chưa hoàn tất | Không cấp full session |
| DU-24 | Password reset bằng token còn hiệu lực | Token dùng một lần, hash mới với salt mới |
| DU-25 | Thư viện mới được build lại trên OS/architecture khác | Verify fixture và smoke test vẫn đúng |
| DU-26 | CI chạy với lockfile | Reproducible/frozen install, dependency source đúng |
| DU-27 | SBOM và advisory scan | Artifact có inventory và cảnh báo được triage |
| DU-28 | Log/tracing khi lỗi verify | Không chứa password, verifier, pepper, token hoặc OTP |
| DU-29 | Cập nhật có thay đổi default cost | Cấu hình server hiện hành vẫn được kiểm soát rõ |
| DU-30 | Failover/rolling deploy nhiều instance | Kết quả verify nhất quán trên mọi instance |

### 16.1. Mẫu pytest cho hành vi quan trọng

```python
def test_new_argon2id_hash_uses_fresh_salt():
    candidate = "Synthetic-Passphrase-A!🔒"
    a = create_new_argon2id_hash(candidate)
    b = create_new_argon2id_hash(candidate)
    assert a != b
    assert verify_existing_argon2id_hash(a, candidate)
    assert verify_existing_argon2id_hash(b, candidate)


def test_wrong_password_stays_wrong():
    stored = create_new_argon2id_hash("Synthetic-Passphrase-A!🔒")
    assert not verify_existing_argon2id_hash(stored, "wrong-password")


def test_pbkdf2_nfc_contract():
    record = pbkdf2_new_record("Cafe\u0301 test!")
    assert pbkdf2_verify_record(record, "Caf\u00e9 test!")
    assert not pbkdf2_verify_record(record, "Cafe test!")
```

Test trên giúp bảo vệ hợp đồng hiện tại nhưng **không thay thế fixture hash lịch sử**. Cần bổ sung test với dữ liệu synthetic được tạo ở các phiên bản đã từng deploy, integration test với database/KMS/session và test tải/rolling rollback. Không chạy lại quá nhiều phép KDF nặng không cần thiết trong từng build; có thể tách suite nhanh và suite compatibility/performance chạy ở pipeline được kiểm soát.

## 17. Tình huống thực hành: cập nhật bcrypt gây lỗi đăng nhập

Một dịch vụ có lịch sử:

1. Nhiều năm trước dùng bcrypt; thư viện cũ **âm thầm cắt input sau 72 byte**.
2. Sau đó cho phép người dùng nhập passphrase Unicode rất dài, nhưng giao diện **không kiểm tra byte UTF-8**.
3. Nhóm phát triển cập nhật package bcrypt để vá lỗi; phiên bản mới bắt đầu **báo lỗi cho input vượt 72 byte** thay vì xử lý như trước.
4. Test chỉ tạo password mới dài dưới 72 byte và verify chính hash mới, nên CI xanh.
5. Khi phát hành, một nhóm tài khoản cũ không đăng nhập được; nhóm hỗ trợ đề nghị “tắt bcrypt verify, cho vào bằng OTP email”.

### Phân tích

**Nguyên nhân gốc:** bộ test không có fixture và chính sách tương thích cho input bcrypt legacy. Đổi hành vi ở ranh giới **thư viện × encoding × password policy**, không phải chỉ lỗi vài tài khoản “gõ sai”.

**Đề xuất “tắt verify để vào bằng email” không an toàn** nếu email không phải kênh khôi phục đủ bảo đảm và có thể làm bypass MFA. Không được đổi nguồn chứng minh quyền truy cập chỉ để sửa regression.

### Kế hoạch giải quyết hợp lý

1. **Ngăn rollout mở rộng**, ghi nhận nhóm tài khoản có thể bị ảnh hưởng qua metadata/log an toàn.
2. Tạo fixture synthetic tái hiện chính xác kiểu hash/password dài dưới **phiên bản cũ**.
3. Đánh giá và triển khai **verifier legacy tương thích có phạm vi hẹp** hoặc quy trình reset có xác minh độc lập. Không đưa phép cắt âm thầm vào đường tạo hash mới.
4. Khi verify legacy thành công, **rehash sang Argon2id** với salt/cost hiện hành, kiểm soát việc thay đổi input policy và bảo vệ ghi đè đồng thời.
5. Đảm bảo MFA/session/rate limit không bị bỏ qua, kể cả khi có nhánh fallback.
6. Cập nhật CI bằng fixtures, kiểm thử Unicode 72-byte và ma trận rolling deployment/rollback.
7. Sau khi đủ tài khoản chuyển đổi, mới lên kế hoạch loại bỏ verifier legacy theo mức rủi ro.

### Câu hỏi thảo luận

1. Vì sao unit test tạo hash mới rồi verify ngay chưa đủ chứng minh dependency update an toàn?
2. Hash bcrypt chứa salt/cost, vậy tại sao vẫn có thể có lỗi đăng nhập sau nâng package?
3. Vì sao **72 byte** khác 72 ký tự, nhất là với emoji?
4. Tại sao không thể chuyển bcrypt cũ sang Argon2id chỉ bằng cách lấy hash cũ?
5. Nếu bản mới tạo format mà bản cũ không verify được, rollback code có còn an toàn không?
6. Khi `check_needs_rehash()` trả `True`, điều gì phải được xác minh trước khi tạo hash mới?
7. Vì sao cần giới hạn số KDF chạy đồng thời cả khi dùng dummy verify cho tài khoản không tồn tại?
8. Tại sao không nên đưa password hash fixture từ tài khoản thật lên repository để test?
9. Nếu xảy ra lỗi KMS/pepper sau update, tại sao không được tạm bỏ pepper?
10. Cần ghi những metrics nào để phát hiện lỗi compatibility trong vài phút đầu của canary?

## 18. Checklist triển khai dependency update

- [ ] Xác định dependency trực tiếp/bắc cầu, crypto provider, native library và runtime production thực tế.
- [ ] Đọc advisory, release notes, breaking changes và trạng thái duy trì của package.
- [ ] Xác thực nguồn registry, artifact, lockfile, provenance; cập nhật SBOM của build.
- [ ] Dùng frozen/locked install trong CI/CD; không tải `latest` không kiểm soát lúc chạy.
- [ ] Ghi rõ **password hashing profile** của ứng dụng, không phụ thuộc vào default mới.
- [ ] Lưu thuật toán, salt, work factor, input policy và pepper version để verify hash lịch sử.
- [ ] Có **synthetic fixtures của các phiên bản từng triển khai**, không sử dụng mật khẩu người dùng thật.
- [ ] Test đúng/sai/hỏng format, Unicode, NUL, whitespace, bcrypt 72 byte, exception và KMS lỗi.
- [ ] Với Argon2id/scrypt, benchmark CPU, RAM, latency p95/p99 và concurrency trên image production-like.
- [ ] Giữ rate limit, dummy verify có quota, chống account enumeration, MFA và session.
- [ ] Phân biệt **dependency update**, **rehash**, **đổi mật khẩu** và **pepper rotation**.
- [ ] Chỉ rehash sau verify đúng, dùng salt/cost mới được duyệt và conditional update.
- [ ] Không đổi `password_changed_at` hoặc xóa compromise flag chỉ vì rehash.
- [ ] Kiểm tra **reader trước writer**, dual-version rolling deploy và tính tương thích rollback.
- [ ] Có canary, feature flag server-side, metrics, alert và runbook dừng rollout.
- [ ] Không log password, token, OTP, pepper hay password hash vào báo cáo test/production.
- [ ] Đảm bảo mọi đường đăng ký, đăng nhập, đổi/reset và MFA recovery vẫn an toàn sau update.

**Điểm cần nhớ:** **dependency update của password hashing là thay đổi bảo mật, dữ liệu và vận hành cùng lúc**. Cập nhật library để nhận bản vá là cần thiết, nhưng phải bảo toàn khả năng verify những hash lịch sử, kiểm soát rõ thuật toán/salt/cost/Unicode, đề phòng thay đổi API và hành vi bcrypt 72-byte, đồng thời đo tải KDF và bảo vệ nguồn package. Triển khai theo giai đoạn, có ma trận tương thích/rollback, chỉ rehash sau xác minh thành công và không bao giờ đánh đổi MFA, phiên hay chất lượng mật mã để xử lý regression.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, salt, work factor, pepper và nâng cấp thuật toán/hash.
- OWASP, [Software Component Verification Standard](https://owasp.org/www-project-software-component-verification-standard/) — đánh giá thành phần phần mềm và quản lý rủi ro dependency.
- OWASP, [Software Supply Chain Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html) — kiểm soát nguồn gốc, dependency và build.
- OpenSSF, [Scorecard](https://securityscorecards.dev/) — tín hiệu về thực hành bảo mật dự án mã nguồn mở; không thay thế code review.
- OpenSSF, [SLSA](https://slsa.dev/) — provenance và mức bảo vệ chuỗi cung ứng build.
- OSV, [Open Source Vulnerabilities](https://osv.dev/) — cơ sở dữ liệu advisory cho dependency mã nguồn mở.
- Python, [`argon2-cffi PasswordHasher` API](https://argon2-cffi.readthedocs.io/en/stable/api.html) — verify, profile và `check_needs_rehash`.
- Python, [`bcrypt` package](https://pypi.org/project/bcrypt/) — release notes/version-specific behavior, đặc biệt giới hạn đầu vào bcrypt.
- Python, [`hashlib` — PBKDF2 và scrypt](https://docs.python.org/3/library/hashlib.html) — API và phụ thuộc runtime/provider.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106.html) — tham số Argon2id, định dạng và cân nhắc memory hardness.
- IETF, [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — scrypt và tham số chi phí.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — quản lý xác thực và lưu memorized secrets theo mức bảo đảm áp dụng.
