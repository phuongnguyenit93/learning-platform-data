# Test định dạng record password hash: kiểm tra khả năng đọc, xác minh và nâng cấp an toàn

> **Chương:** Kiểm thử chức năng
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu:** Thiết kế bộ kiểm thử chức năng cho **định dạng record password hash** từ lúc tạo, lưu, đọc, parse, verify đến migration. Biết phân biệt PHC string của Argon2, Modular Crypt Format của bcrypt và định dạng PBKDF2 phụ thuộc thư viện; kiểm tra metadata, salt, digest, cost, version, input profile và pepper version; xử lý record lỗi/không hỗ trợ theo hướng fail closed; dùng fixture, test vector, property-based/fuzz testing và integration tests mà không để lộ mật khẩu thật.

## 1. Vì sao cần kiểm thử định dạng record?

Một password hash record không chỉ là một chuỗi để so sánh. Nó là **gói dữ liệu mô tả cách verifier phải xác minh mật khẩu ứng viên**: thuật toán, biến thể, tham số công việc, salt, digest và đôi khi cả metadata bên ngoài như input profile hoặc pepper version.

Ví dụ, Argon2id thường được biểu diễn bằng PHC string:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
~~~

Khi ứng dụng đọc record, parser phải hiểu đúng các trường; verifier phải chạy đúng thuật toán và cost; migration phải ghi record mới mà mọi phiên bản ứng dụng còn phục vụ đều có thể đọc. Một lỗi nhỏ trong serialization có thể gây ra:

- Người dùng nhập đúng mật khẩu nhưng không đăng nhập được sau deploy.
- Hai phiên bản ứng dụng hiểu cùng một record theo cách khác nhau.
- Record bị cắt cụt hoặc sai Base64 làm exception lan ra API.
- Tham số m/t/p hoặc scrypt N/r/p quá lớn khiến parser/verifier cấp phát tài nguyên bất thường.
- Hệ thống bỏ qua pepper hoặc input profile, tạo ra kết quả verify sai.
- Record không hỗ trợ bị fallback sang thuật toán yếu hơn.
- Migration ghi hash mới nhưng transaction thất bại hoặc app cũ không đọc được.
- Log/test report vô tình chứa password, PHC string, salt, digest hoặc pepper.

**Test định dạng record** xác minh hợp đồng giữa code tạo hash, storage, parser và verifier. Nó không thay thế kiểm thử chất lượng mật khẩu, chống brute force hay kiểm thử bảo mật toàn hệ thống.

## 2. Cấu trúc một password-hash record

Có thể lưu một record theo hai cách chính:

1. **Self-describing encoded hash:** scheme và parameters được nhúng trong chuỗi, ví dụ Argon2 PHC hoặc bcrypt MCF.
2. **Tách trường trong database:** scheme, version, salt, digest, cost và metadata nằm ở các cột riêng.

Một schema ứng dụng minh họa:

~~~text
password_credentials
--------------------
credential_id
user_id
encoded_hash
scheme
algorithm_version
input_profile
pepper_version
policy_version
credential_revision
created_at
updated_at
~~~

Không phải hệ thống nào cũng cần lưu cả scheme/version riêng nếu encoded format đã tự mô tả; nhưng metadata ngoài chuỗi như **input_profile, pepper_version, policy_version và revision** có thể cần thiết để verifier chọn đúng quy trình.

### Những thuộc tính cần xác minh

| Thuộc tính | Ý nghĩa | Điều cần test |
| --- | --- | --- |
| **scheme** | Argon2id, bcrypt, scrypt, PBKDF2 hoặc legacy verifier. | Chỉ nhận scheme trong allowlist. |
| **variant/version** | Ví dụ Argon2id v=19, bcrypt prefix/version. | Parse đúng; version lạ không bị đoán hoặc tự fallback. |
| **parameters** | m/t/p, cost, N/r/p, PRF/iterations/dklen. | Kiểu dữ liệu, range, profile được phép và resource bound. |
| **salt** | Giá trị ngẫu nhiên riêng cho mỗi hash. | Decode đúng, độ dài đúng policy; tạo mới bằng CSPRNG/library. |
| **digest/hash** | Kết quả dẫn xuất được lưu. | Decode đúng, độ dài đúng profile, không so sánh plaintext. |
| **input_profile** | Quy tắc encoding/Unicode/preprocessing password. | Signup, login, change/reset dùng cùng phiên bản. |
| **pepper_version** | Phiên bản khóa bí mật ngoài DB nếu có pepper. | Lấy đúng key version; thiếu key thì fail closed. |
| **policy_version** | Chính sách cost/hash cho credential. | Phân biệt current, legacy và cần nâng cấp. |
| **credential_revision** | Phiên bản trạng thái credential. | CAS/migration không ghi đè reset/change mới hơn. |

**Không thể chỉ nhìn record rồi chứng minh mọi thuộc tính bảo mật.** Salt có vẻ đủ dài không chứng minh nó được sinh bằng CSPRNG; việc đó cần kiểm thử đường tạo hash và tin cậy vào thư viện. Tương tự, encoded string có scheme Argon2id không tự chứng minh m/t/p là policy tốt.

## 3. PHC string của Argon2id: kiểm tra cấu trúc và semantics

Argon2 thường dùng định dạng PHC string với các phần phân cách bằng dấu dollar:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$c2FsdFZhbHVlMTIzNDU2Nw$ZGlnaWVzdFZhbHVlLi4u
~~~

Chuỗi trên chỉ minh họa cấu trúc. Salt và digest là Base64 theo quy ước PHC; ví dụ không phải một password hash fixture để dùng trong production.

Các thành phần:

| Phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Identifier | argon2id | Biến thể Argon2id. |
| Version | v=19 | Phiên bản thuật toán được biểu diễn trong PHC. |
| Parameters | m=65536,t=3,p=1 | Memory cost KiB, time cost, parallelism. |
| Salt | chuỗi Base64 | Salt riêng cho lần hash. |
| Digest | chuỗi Base64 | Kết quả hash được lưu. |

### Kiểm thử cấu trúc

- Đúng số thành phần theo grammar mà thư viện hỗ trợ.
- Scheme identifier chính xác; argon2i/argon2d không được hiểu nhầm là argon2id.
- Version hiện hành hoặc legacy version được policy cho phép.
- Parameter names không bị thiếu, trùng hoặc viết sai.
- Giá trị parameter là số nguyên hợp lệ, không có overflow hoặc biểu diễn gây mơ hồ.
- Salt và digest Base64 parse được, không bị cắt cụt hoặc chứa ký tự ngoài grammar.
- Salt/digest length đáp ứng profile ứng dụng.
- Parser xử lý đúng chuỗi rỗng, whitespace, null, ký tự Unicode bất thường và dữ liệu rất dài.
- PHC malformed phải trả lỗi có kiểm soát; không tạo session, không làm process crash.

### Kiểm thử semantics và resource guard

Một PHC string có thể đúng cú pháp nhưng vẫn không được phép chạy. Ví dụ m rất lớn, t rất lớn hoặc p ngoài ngân sách có thể tạo DoS.

**Tách hai lớp test:**

1. **Parser acceptance:** chuỗi có đúng grammar và được parser đọc thành metadata không?
2. **Policy acceptance:** metadata đó có nằm trong allowlist/range được phép verify ở runtime này không?

Ví dụ một record có m=1048576 KiB có thể parse hợp lệ nhưng không được ứng dụng chạy nếu policy không cho phép mức memory đó. Đừng gộp “parse được” với “được phép verify”.

### Ví dụ PHC hợp lệ về hình thức nhưng không nên tự động chấp nhận

~~~text
$argon2id$v=19$m=999999999,t=999999,p=999$<salt>$<digest>
~~~

Parser phải tránh cấp phát theo parameter trước khi kiểm tra range. Không gọi KDF chỉ để xem provider có từ chối hay không; **guard trước KDF** bảo vệ tài nguyên.

## 4. bcrypt Modular Crypt Format: kiểm tra prefix, cost và giới hạn input

bcrypt thường được lưu theo dạng modular crypt string, ví dụ:

~~~text
$2b$12$<22-char-salt><31-char-checksum>
~~~

Đây là dạng minh họa, không phải checksum thực. Một record bcrypt phổ biến có tổng chiều dài 60 ký tự, nhưng test cần tuân theo prefix và format mà thư viện của ứng dụng hỗ trợ.

Các điểm kiểm tra:

- Prefix/version như 2a, 2b hoặc biến thể được thư viện hỗ trợ; không tự coi mọi prefix là tương đương.
- Cost được parse đúng và nằm trong range policy/runtime.
- Salt encoding và checksum alphabet đúng grammar.
- Độ dài tổng thể/field length không bị truncation khi lưu database.
- Verify bằng API của thư viện; không tự tách checksum rồi so chuỗi tùy tiện.
- Các hash cũ được tạo bởi implementation khác cần fixture tương thích trước khi nâng thư viện.

### Giới hạn 72 byte

Nhiều triển khai bcrypt truyền thống chỉ xử lý tối đa 72 byte đầu vào; hành vi với input dài hơn phụ thuộc implementation và version. Vì vậy test phải xác định **contract thực tế của thư viện**:

- Input 71, 72 và 73 byte được xử lý ra sao?
- Thư viện có từ chối input quá dài, cắt cụt hay áp dụng một cơ chế tương thích khác?
- Phiên bản trước và sau nâng cấp có cùng hành vi không?
- Unicode password được tính theo byte UTF-8 hay số ký tự?
- Có input preprocessing/version nào làm thay đổi bytes trước bcrypt không?

**Không tự truncate password** để làm test pass. Truncate có thể khiến hai password khác nhau có cùng prefix và làm thay đổi khả năng xác thực. Nếu hệ thống dùng bcrypt legacy với giới hạn input, phải tài liệu hóa hành vi và có migration/input profile được kiểm soát.

## 5. PBKDF2 và scrypt: định dạng lưu trữ phụ thuộc thư viện

Không có một chuỗi serialization duy nhất mà mọi ứng dụng PBKDF2 đều phải dùng. Một thư viện có thể lưu:

~~~text
pbkdf2_sha256$<iterations>$<salt>$<digest>
~~~

Thư viện khác có thể dùng PHC-style string, modular format riêng hoặc nhiều cột database. **Không được lấy một ví dụ serialization của framework này rồi coi là format PBKDF2 universal.**

Với PBKDF2, test phải kiểm tra:

- PRF/hash function, ví dụ HMAC-SHA-256 hoặc HMAC-SHA-512, được ghi rõ.
- Iterations là số nguyên dương trong allowlist.
- Salt và derived key length được ghi đúng.
- Encoding của salt/digest theo đúng format thư viện.
- Format version và tên scheme không mơ hồ.
- Reader cũ/mới có thể verify fixture đã lưu.
- Iterations quá lớn hoặc malformed bị guard trước khi chạy.

Với scrypt, cần kiểm tra:

- N, r, p và dkLen được parse chính xác.
- N đáp ứng điều kiện của implementation (thường là lũy thừa của 2 với API phổ biến).
- Memory/work factors nằm trong range policy và giới hạn provider.
- Salt/digest length hợp lệ.
- Tham số maxmem/provider không bị bỏ qua.
- Record malformed không gây cấp phát tài nguyên quá mức.

### Ma trận so sánh format

| Thuật toán | Format thường gặp | Test đặc thù |
| --- | --- | --- |
| Argon2id | PHC string | Identifier/version, m/t/p, Base64 salt/digest, length. |
| bcrypt | Modular Crypt Format | Prefix/version, cost, salt/checksum, input limit. |
| scrypt | PHC hoặc format riêng của thư viện | N/r/p/dkLen, maxmem, salt/digest. |
| PBKDF2 | Format framework/library-specific hoặc cột riêng | PRF, iterations, salt, dkLen, serialization version. |

**Test format phải gắn với thư viện và version đang dùng.** Nếu nâng package, hãy có fixture được tạo từ version cũ và xác minh được bởi version mới trước khi deploy.

## 6. Không nhầm password-hash record với dữ liệu có thể giải mã

Password hashing là một chiều. Verifier nhận password candidate và kiểm tra xem nó có tạo ra kết quả khớp record đã lưu hay không.

Luồng đúng:

~~~text
candidate password
      |
input profile đã version hóa
      |
KDF verify(candidate, salt + parameters + stored digest)
      |
match / mismatch / verification error
~~~

Không có bước giải mã password từ PHC string. Không nên lưu password đã mã hóa đối xứng để “dễ kiểm tra” và cũng không được giải mã digest.

### Các kiểm thử phải từ chối

- Code cố decode PHC string như ciphertext.
- So sánh password plaintext với encoded hash.
- Hash lại encoded hash rồi coi là password mới.
- So sánh hai encoded hash tạo độc lập bằng cùng password: salt mới khiến chuỗi thường khác nhau.
- Thay scheme label mà không tính lại hash từ password gốc.
- Bỏ salt hoặc thay salt trong record nhưng giữ digest cũ.
- Đổi m/t/p, bcrypt cost, scrypt N/r/p hoặc PBKDF2 iterations trong chuỗi rồi coi credential đã nâng cấp.

**Để verify, dùng verify/check API của thư viện password hashing.** Nếu cần so sánh raw digest ở một tầng thấp hơn, phải dùng primitive constant-time phù hợp; ứng dụng thông thường nên để thư viện KDF xử lý.

## 7. Test fixture: tạo dữ liệu thử mà không dùng mật khẩu thật

Fixture là record kiểm thử được tạo có chủ đích và lưu cùng expected behavior. Không dùng password của nhân viên, khách hàng, tài khoản production hoặc dữ liệu rò rỉ.

Một bộ fixture nên có:

| Fixture | Mục đích | Kỳ vọng |
| --- | --- | --- |
| Argon2id current valid | Happy path | Password đúng match, sai mismatch. |
| Argon2id legacy valid | Tương thích/migration | Verify đúng; policy đánh dấu cần rehash nếu phù hợp. |
| bcrypt supported prefix | Reader compatibility | Verify đúng với thư viện hiện hành. |
| scrypt supported profile | Reader compatibility | Verify đúng và memory guard hoạt động. |
| PBKDF2 framework format | Serialization compatibility | Verify đúng theo đúng adapter/framework. |
| Wrong password | Negative path | Mismatch, không session. |
| Truncated PHC/MCF | Corruption | Parse error được phân loại, không crash. |
| Invalid Base64 | Parser boundary | Reject an toàn. |
| Unsupported scheme/version | Forward compatibility | Không fallback tự động. |
| Cost out of range | Resource guard | Reject trước KDF. |
| Missing pepper version/key | Dependency/metadata | Fail closed hoặc recovery theo policy. |
| Input profile mismatch | Unicode/encoding | Kết quả được xác định theo profile, không đoán. |
| Duplicate/conflicting metadata | Schema integrity | Reject hoặc xử lý theo contract rõ ràng. |

### Fixture nên lưu những gì?

- Tên fixture và mục đích.
- Thư viện/phiên bản đã tạo record.
- Scheme, format version và policy profile.
- Password test giả hoặc cách tạo trong test setup; **không dùng password production**.
- Expected verify result.
- Expected parser/policy classification.
- Expected migration decision.
- Test owner và thời điểm cập nhật.

Nếu fixture chứa encoded hash, đó vẫn là dữ liệu xác thực nhạy cảm ở một mức độ nhất định. Không đưa nó vào log công khai hoặc tài liệu có thể bị dùng như credential; dùng password giả, scope test và storage phù hợp.

### Test vector và fixture khác nhau thế nào?

**Test vector chuẩn** giúp xác minh implementation tương thích với một thuật toán/specification. **Fixture ứng dụng** xác minh serializer, database mapping, input profile, pepper lookup và migration behavior của sản phẩm. Cả hai đều cần: test vector không thay thế integration test, còn fixture tự tạo không thay thế kiểm tra tương thích tiêu chuẩn.

## 8. Test quá trình tạo record mới

Một test tạo hash cần xác minh cả format lẫn tính chất của dữ liệu:

1. Hàm hash dùng đúng scheme/policy mục tiêu.
2. Salt được thư viện tạo mới bằng nguồn ngẫu nhiên an toàn.
3. Record được serialize theo format được hỗ trợ.
4. Parser đọc lại được record vừa tạo.
5. Verify đúng password candidate thành match.
6. Verify password khác thành mismatch.
7. Tạo hash lần thứ hai với cùng password thường tạo record khác do salt khác.
8. Hai record độc lập vẫn verify đúng cùng password.
9. Metadata ngoài chuỗi (input profile, pepper version, policy version) được lưu cùng credential theo transaction.
10. Password bản rõ không được lưu trong record, log, trace, event hoặc exception.

### Ví dụ pytest với PasswordHasher

~~~python
from argon2 import PasswordHasher, Type


def test_argon2id_record_round_trip():
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=1,
        salt_len=16,
        hash_len=32,
        type=Type.ID,
    )
    password = "correct-horse-test-only"

    encoded = hasher.hash(password)

    assert encoded.startswith("$argon2id$")
    assert hasher.verify(encoded, password) is True
    assert hasher.check_needs_rehash(encoded) is False


def test_same_password_gets_independent_salts():
    hasher = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=1,
        type=Type.ID,
    )
    password = "fixture-password-only"

    first = hasher.hash(password)
    second = hasher.hash(password)

    assert first != second
    assert hasher.verify(first, password) is True
    assert hasher.verify(second, password) is True
~~~

Ví dụ dùng parameters minh họa; trong test suite thật nên có fixture policy nhẹ hơn nếu cần tốc độ, nhưng **test tích hợp production-like** vẫn phải xác minh đúng profile được deploy. Không thay đổi cost của production chỉ để unit tests chạy nhanh.

## 9. Test parser: cú pháp đúng, sai và trường hợp biên

Parser phải xử lý dữ liệu lưu trữ như **input không đáng tin cậy**. Database thường được xem là nguồn nội bộ, nhưng record có thể bị hỏng do migration, bug, import, rollback, dữ liệu cũ hoặc sự cố integrity.

### Nhóm positive tests

- Một PHC Argon2id đúng format/version.
- Salt và digest Base64 hợp lệ ở độ dài biên được policy cho phép.
- Parameter hợp lệ theo profile current.
- Profile legacy được allowlist và có verifier tương thích.
- bcrypt prefix/version được hỗ trợ.
- PBKDF2 format đúng phiên bản adapter/framework.
- scrypt record với N/r/p được policy chấp nhận.
- Round-trip serialize → parse giữ nguyên semantics.

### Nhóm negative tests

- Chuỗi rỗng, null hoặc chỉ có whitespace.
- Thiếu identifier/version/parameter/salt/digest.
- Có separator thừa hoặc field bị lặp.
- Base64 sai alphabet hoặc bị cắt cụt.
- Numeric parameter âm, bằng 0 khi không hợp lệ, overflow hoặc quá lớn.
- Scheme giả mạo, variant không hỗ trợ hoặc version không được allowlist.
- Hash string dài bất thường.
- Encoding chứa NUL/control characters hoặc Unicode không hợp lệ theo contract.
- Salt/digest rỗng hoặc length sai.
- PBKDF2 thiếu PRF/iterations hoặc adapter không nhận diện format.
- bcrypt cost không hợp lệ hoặc prefix không hỗ trợ.
- Metadata ngoài chuỗi mâu thuẫn với scheme trong encoded hash.
- Record có scheme Argon2id nhưng metadata policy lại khai bcrypt.
- Pepper version thiếu hoặc không tồn tại.

### Phân biệt parse error và policy rejection

| Kết quả | Ví dụ | Xử lý |
| --- | --- | --- |
| **Malformed** | Thiếu trường, Base64 sai, syntax hỏng. | Không chạy KDF; fail closed; ghi lỗi dữ liệu đã chuẩn hóa. |
| **Unsupported** | Scheme/version không có reader. | Không fallback; alert và recovery/migration có kiểm soát. |
| **Out of policy** | Cú pháp hợp lệ nhưng cost vượt giới hạn runtime. | Từ chối trước KDF; triage record. |
| **Legacy allowed** | Scheme/cost cũ còn trong allowlist. | Verify bằng đúng verifier; có thể rehash sau match. |
| **Current compliant** | Đạt policy mục tiêu. | Verify bình thường. |
| **Metadata conflict** | Input profile/pepper version không khớp. | Fail closed hoặc xử lý theo quy tắc version rõ ràng; không đoán. |

Một record có cú pháp hợp lệ nhưng parameters ngoài ngân sách **không nên gọi KDF để xem thử**. Parser và guard phải chặn trước khi cấp phát tài nguyên.

## 10. Test metadata ngoài encoded hash

Không phải mọi thông tin cần thiết đều nằm trong PHC/MCF. Đặc biệt, **Unicode input profile và pepper version** thường được quản lý ở tầng ứng dụng.

### Input profile

Giả sử ứng dụng có hai phiên bản:

~~~text
raw_utf8_v0
utf8_nfc_v1
~~~

Một mật khẩu Unicode có thể được biểu diễn bằng nhiều chuỗi code point tương đương về mặt hiển thị. Nếu signup dùng NFC nhưng login cũ dùng raw UTF-8, kết quả bytes đưa vào KDF có thể khác nhau.

Test cần:

- Tạo fixture theo từng input_profile.
- Verify cùng chuỗi theo đúng profile đã lưu.
- Không tự nâng profile của record legacy chỉ bằng cách đổi metadata.
- Kiểm tra các trường hợp Unicode composed/decomposed, emoji và supplementary characters.
- Xác nhận signup/change/reset đều dùng profile current.
- Migration profile cần có password candidate đã được verify hoặc quy trình reset; không thể chuyển đổi hash một chiều từ profile cũ sang mới mà không có password gốc.

### Pepper version

Nếu hệ thống dùng pepper, record phải xác định key version cần dùng theo thiết kế. Test:

- Key version hiện hành có thể truy cập.
- Record legacy dùng key version cũ còn được phép verify.
- Key bị revoke/không truy cập được tạo dependency error rõ ràng.
- Không thay pepper version bằng current version rồi coi digest vẫn hợp lệ.
- Không bỏ pepper hoặc dùng key mặc định khi KMS lỗi.
- Cache key và failover tuân theo TTL/revocation policy.
- Test fixture không chứa secret pepper thật; mock key provider hoặc dùng test key cô lập.

### Policy version

Policy version cho biết record được tạo theo cấu hình nào; không nhất thiết trùng algorithm version hoặc phiên bản package. Test phải phân biệt:

- **Algorithm version:** phiên bản thuật toán như Argon2 v=19.
- **KDF policy version:** m/t/p, cost, salt/digest length được phê duyệt.
- **Input profile version:** quy tắc chuẩn bị password bytes.
- **Pepper version:** key ID/version nếu có.
- **Serializer version:** cách biểu diễn record trong DB.
- **Library version:** phiên bản dependency tạo/đọc record.

Không gộp các version này vào một trường chung rồi không thể xác định vì sao hash cũ không verify được.

## 11. Test verify: match, mismatch và lỗi phải khác nhau

Một verifier cần có kết quả rõ ràng để ứng dụng phân biệt:

| Kết quả | Điều kiện | Hành vi |
| --- | --- | --- |
| **Match** | Password candidate khớp record hợp lệ. | Có thể tiếp tục account/MFA/revision/session checks. |
| **Mismatch** | Record hợp lệ, verifier chạy và password không khớp. | Trả invalid credentials chung; tăng tín hiệu mismatch. |
| **Malformed record** | Parser không đọc được format. | Fail closed; không coi là password sai thông thường. |
| **Unsupported scheme/version** | Không có verifier được phép. | Fail closed, alert và recovery. |
| **Resource guard rejection** | Cost vượt policy/budget. | Không chạy KDF; bảo vệ tài nguyên. |
| **Pepper/provider error** | Key hoặc backend không sẵn sàng. | Không bỏ pepper; trả lỗi dịch vụ phù hợp. |
| **Internal error** | Lỗi bất ngờ trong adapter/storage. | Không cấp session; ghi reason code an toàn. |

**Không bắt mọi exception rồi trả false.** Nếu library/native binding lỗi, người dùng có thể bị báo sai password và bị khóa tài khoản; đội vận hành cũng không nhận ra outage.

### Timing-safe verification

Test ứng dụng nên gọi API verify chính thức của thư viện. Không tự so sánh digest bằng toán tử string equality nếu thư viện đã cung cấp verifier. Test về constant-time primitive ở tầng mật mã thuộc phạm vi khác; ở cấp ứng dụng cần kiểm tra không có đường code tự decode rồi so sánh thiếu an toàn.

## 12. Test storage/database round trip

Một record đúng khi ở memory chưa đủ; phải test cách database lưu và đọc lại.

### Kiểm tra schema và mapping

- Cột encoded_hash đủ độ dài cho format hiện hành và legacy; không bị truncate.
- Collation không làm thay đổi hoặc so sánh chuỗi theo cách không mong muốn.
- Binary/text encoding được xác định rõ.
- Nullability/defaults của scheme, revision và metadata phù hợp.
- Transaction lưu hash và metadata cùng nhau; không có record nửa vời.
- Unique constraints/foreign keys gắn đúng credential/user.
- Backup/restore giữ nguyên bytes của encoded hash và metadata.
- ORM serializer/deserializer không trim whitespace hoặc normalize chuỗi ngoài ý muốn.
- Migration schema không đổi kiểu dữ liệu làm cắt cụt PHC/MCF.
- Read replica/backup phục hồi đúng revision và không làm sống lại credential đã revoke.

### Test round-trip

~~~text
1. Tạo password hash bằng policy fixture.
2. Ghi encoded_hash + scheme + input_profile + pepper_version
   + policy_version + credential_revision vào test database.
3. Commit transaction.
4. Đọc lại record bằng repository thực.
5. So sánh byte/string representation theo contract.
6. Parse record đã đọc.
7. Verify đúng password fixture -> match.
8. Verify password khác -> mismatch.
9. Kiểm tra password plaintext không xuất hiện trong DB.
10. Rollback một transaction test và xác nhận không có record dở dang.
~~~

**Không chỉ test mock repository.** Cần ít nhất một integration test dùng database/driver/ORM thật trong môi trường kiểm thử để phát hiện truncation, collation, encoding và transaction issues.

## 13. Test migration và tương thích reader/writer

Trong rolling deployment, nhiều phiên bản ứng dụng có thể cùng đọc/ghi credential.

Ví dụ:

- App v1 đọc bcrypt và PBKDF2 legacy.
- App v2 đọc bcrypt, PBKDF2 và Argon2id.
- App v3 tạo Argon2id với policy mới và input profile mới.

Nếu v3 ghi record mới trong khi v1 vẫn nhận login, request được route sang v1 có thể không verify được.

### Read-new-before-write-new

1. Deploy reader hỗ trợ old + new format lên tất cả instance/region.
2. Kiểm thử fixture của từng scheme/profile trên binary thực tế.
3. Xác nhận standby và rollback version đọc được format mới.
4. Bật writer mới theo canary.
5. Quan sát parse errors, mismatch, provider errors, latency và login success.
6. Rehash-on-login bằng password candidate vừa verify, salt mới và CAS theo revision.
7. Chỉ retire legacy reader khi không còn credential hợp lệ cần nó hoặc có recovery được duyệt.

### Kiểm thử CAS khi có thay đổi đồng thời

~~~text
Given:
    credential revision = 10, hash = H_legacy

Request A:
    login verify H_legacy thành công
    tính H_argon2id mới

Request B:
    password reset commit revision = 11, hash = H_reset

When:
    Request A thử CAS theo revision = 10

Expect:
    CAS không ghi đè revision 11
    rehash_committed không tăng
    account state được đọc lại
    không cấp session dựa trên snapshot credential cũ
~~~

**Không rehash encoded hash cũ.** Rehash cần password candidate đã được xác minh. Nếu CAS conflict, đó không phải lý do để retry ghi đè.

## 14. Property-based testing và fuzzing parser

Một parser password-hash record nhận dữ liệu có thể bị hỏng hoặc bị thao túng. Ngoài unit tests với một số chuỗi mẫu, có thể dùng property-based tests và fuzzing.

### Các thuộc tính mong muốn

- Parse record do serializer hợp lệ tạo ra rồi serialize lại phải giữ nguyên semantics.
- Parser không crash với bất kỳ chuỗi byte/text nào trong giới hạn test.
- Malformed/unsupported record không gọi KDF.
- Parameter ngoài allowlist bị từ chối trước cấp phát.
- Verify match chỉ xảy ra với password candidate đúng theo fixture và input profile.
- Salt khác nhau không làm hỏng khả năng verify độc lập của hai record.
- Record bị cắt cụt hoặc đổi ký tự không được âm thầm parse thành một credential khác.
- Không có exception/log output chứa password candidate hoặc encoded hash đầy đủ.
- Thời gian parse malformed record bị giới hạn; không có catastrophic backtracking hoặc memory blowup.
- Serializer không ghi mất version, cost, pepper/input metadata hoặc revision.

### Ví dụ Hypothesis minh họa

~~~python
from hypothesis import given, strategies as st


@given(st.text(max_size=4096))
def test_untrusted_record_never_crashes_parser(value):
    try:
        parsed = parse_password_record(value)
    except (MalformedRecord, UnsupportedRecord, PolicyRejected):
        return

    # Nếu parser chấp nhận, record phải nằm trong schema/allowlist.
    assert parsed.scheme in ALLOWED_SCHEMES
    assert parsed.parameters_are_bounded()
    assert parsed.salt_length_is_valid()
    assert parsed.digest_length_is_valid()


@given(st.binary(max_size=8192))
def test_arbitrary_bytes_do_not_crash_decoder(raw):
    try:
        parse_password_record_bytes(raw)
    except (MalformedRecord, UnsupportedRecord, PolicyRejected):
        pass
~~~

Các tên parse/exception/strategy ở trên là **interface giả định**; cần thay bằng API của parser thực. Fuzz test không nên chạy KDF với parameter tùy ý. Chia riêng **parser fuzz target** và **bounded verifier integration target**; nếu parser chấp nhận một record, policy guard vẫn phải chạy trước KDF.

### Fuzzing có kiểm soát

- Chạy trong process/container giới hạn memory, CPU và thời gian.
- Dùng corpus gồm fixture valid/legacy/malformed đã khử dữ liệu nhạy cảm.
- Giới hạn input size để tránh chính harness trở thành DoS.
- Bắt crash, hang, excessive allocation và parser inconsistency.
- Không để fuzz target gọi KMS production hoặc truy cập database người dùng.
- Khi phát hiện crash, tạo regression fixture tối giản không chứa secret.
- Chạy lại regression test trên các phiên bản thư viện trước khi rollout.

## 15. Test compatibility giữa thư viện và runtime

Một record có thể hợp lệ theo thư viện tạo ra nhưng không tương thích với reader khác do prefix, version, encoding, maxmem hoặc input handling.

### Ma trận tương thích

| Writer | Reader | Điều cần chứng minh |
| --- | --- | --- |
| Phiên bản library cũ | Library hiện tại | Legacy fixtures verify được. |
| Library hiện tại | Standby/runtime dự phòng | Đọc và verify được hash mới. |
| Runtime Linux | Runtime Windows/container khác | Encoding/native provider nhất quán theo contract. |
| Python adapter | Java/Go adapter nếu có | Serialization và input bytes tương thích. |
| Old schema | New schema sau migration | Không truncation/mất metadata. |
| Current writer | Rollback reader | Rollback không làm người dùng mất khả năng đăng nhập. |

Không cần mọi ngôn ngữ phải tự triển khai parser nếu dùng chung format chuẩn và thư viện đã được hỗ trợ. Nhưng nếu nhiều service cùng xác minh một credential, phải có **interoperability tests** với fixture chung và quy tắc input profile rõ.

### Unicode và byte semantics

- Password được chuyển thành bytes theo input profile đã lưu.
- UTF-8, normalization NFC/NFKC và xử lý Unicode phải được xác định bởi policy; không đổi tùy tiện giữa các phiên bản.
- Test composed/decomposed forms, emoji, ký tự ngoài BMP, null byte và ký tự control theo contract.
- Không dùng số ký tự để thay thế giới hạn số byte khi thư viện có giới hạn theo byte.
- Không tự trim, lowercase hoặc canonicalize password.
- Bản ghi legacy cần profile cũ; không đổi metadata để ép verify thành công.

## 16. Kiểm thử an toàn dữ liệu và lỗi quan sát

Test record format cũng cần kiểm tra dữ liệu không bị lộ trong hệ thống vận hành.

Không được ghi:

- Password candidate hoặc password sau normalization.
- PHC/MCF đầy đủ, salt và digest.
- Pepper/key material.
- Reset token, recovery code, session cookie hoặc bearer token.
- Toàn bộ database row trong exception/debug dump.

Có thể ghi reason code hữu hạn như:

~~~text
password_record_parse_error{reason="invalid_base64"}
password_record_policy_reject{reason="cost_out_of_range"}
password_verify_total{scheme="argon2id",result="mismatch"}
password_verify_dependency_error{component="pepper_provider"}
~~~

Metric labels phải cardinality thấp. Nếu cần điều tra một credential cụ thể, sử dụng audit store có ACL/retention và correlation ID được kiểm soát; không đưa user ID hoặc hash vào label Prometheus.

### Test redaction

- Dùng password giả có marker dễ nhận diện trong test.
- Gọi login/reset/change với marker đó.
- Thu thập log, trace, APM và error report của test.
- Quét xem marker, encoded hash và dummy secret có xuất hiện không.
- Xác nhận exception không in object credential đầy đủ.
- Kiểm tra cả reverse proxy/request-body capture và telemetry agent, không chỉ logger ứng dụng.

## 17. Ma trận kiểm thử chức năng end-to-end

| Luồng | Test | Kết quả mong đợi |
| --- | --- | --- |
| Signup | Tạo password credential mới | Record theo current policy, salt mới, parse/verify thành công. |
| Login đúng | Đọc record và verify candidate | Match, sau đó account/MFA/session policy mới quyết định cấp session. |
| Login sai | Record hợp lệ, candidate sai | Mismatch; không đổi record, không cấp session. |
| Password change | Verify cũ và hash mới | Record mới hợp lệ, revision tăng, session policy được áp dụng. |
| Password reset | Token hợp lệ và password mới | Hash mới, token consumed, revision/epoch cập nhật nguyên tử. |
| Rehash-on-login | Legacy verify đúng | Tạo record mới từ candidate đã verify, CAS/commit thành công. |
| Rehash conflict | Reset xảy ra đồng thời | CAS không ghi đè, không báo migration thành công. |
| Unsupported scheme | Record không có verifier | Fail closed, recovery/alert; không fallback yếu. |
| Malformed PHC/MCF | Parser không đọc được | Lỗi có kiểm soát, không crash hoặc leak record. |
| Out-of-range cost | Record parse được nhưng cost vượt policy | Policy reject trước KDF. |
| Pepper unavailable | Key version không truy cập được | Dependency error, không bỏ pepper. |
| Input profile mismatch | Profile metadata không đúng | Không đoán profile; xử lý theo version/recovery policy. |
| DB round-trip | Ghi/đọc record qua ORM | Bytes/metadata nguyên vẹn, không truncate. |
| Rolling deploy | Reader cũ/mới cùng phục vụ | Writer chỉ bật khi reader cần thiết hỗ trợ format. |
| Backup/restore | Khôi phục record và revision | Không làm sống lại password/token đã revoke ngoài RPO được duyệt. |
| Telemetry | Gửi test password marker | Marker/PHC/pepper không xuất hiện trong logs/traces/metrics. |

## 18. Tình huống thực hành: deploy thư viện mới làm login thất bại

Một hệ thống đang lưu Argon2id PHC, bcrypt và PBKDF2 legacy. Sau khi nâng thư viện password hashing, một nhóm người dùng báo nhập đúng mật khẩu nhưng bị từ chối.

### Điều tra có thứ tự

1. Phân loại lỗi: mismatch, malformed, unsupported version, provider/KMS error hay DB truncation?
2. Lấy **fixture test** cùng scheme/profile đã được tạo bằng library version cũ và verify bằng version mới.
3. Kiểm tra encoded hash còn nguyên sau database round-trip không.
4. Kiểm tra Argon2id PHC parser, bcrypt prefix/cost và PBKDF2 adapter serialization.
5. Kiểm tra input profile/Unicode bytes có thay đổi giữa hai version không.
6. Kiểm tra pepper version/key retrieval, không tự bỏ pepper để “thử”.
7. Kiểm tra legacy parameter guard có vô tình loại hash hợp lệ không.
8. Kiểm tra tất cả instance/standby có cùng reader capability.
9. Nếu cần rollback, bảo đảm rollback version đọc được các hash đã tạo; không sửa scheme label hoặc hash lại encoded hash.
10. Chỉ bật lại writer sau khi test fixture và canary verify thành công.

### Bằng chứng cần có trước khi kết luận

- Test vector/fixture tái hiện lỗi.
- Phân loại parser vs verifier vs input profile vs dependency.
- Kết quả database byte round-trip.
- Kết quả verify bằng version cũ và mới.
- Bằng chứng không có fallback/downgrade.
- Đánh giá ảnh hưởng tới reset/change/rehash và account recovery.
- Kết quả kiểm thử reader compatibility trên toàn bộ fleet.

## 19. Checklist xây dựng test suite cho record format

1. **Ghi rõ format contract** cho từng scheme và phiên bản serializer.
2. **Phân biệt PHC Argon2, bcrypt MCF, scrypt và PBKDF2 format theo thư viện**; không giả định một serialization universal.
3. **Kiểm tra parser và policy guard riêng biệt**; parse được không đồng nghĩa được phép chạy.
4. **Allowlist scheme/version/profile**; unknown không fallback tự động.
5. **Giới hạn parameter trước KDF** để tránh record gây DoS.
6. **Kiểm tra salt/digest encoding và length**, nhưng nhớ tính ngẫu nhiên của salt thuộc test đường tạo hash.
7. **Test bcrypt input byte limit** và hành vi chính xác của thư viện.
8. **Test PBKDF2 PRF/iterations/dkLen** và adapter format.
9. **Test scrypt N/r/p/dkLen/maxmem** theo provider.
10. **Duy trì fixture legacy/current** được tạo bởi đúng library versions cần hỗ trợ.
11. **Test round-trip database/ORM/backup/restore**, phát hiện truncation/collation/encoding.
12. **Test input profile/Unicode/pepper version** và không đổi metadata để ép verify.
13. **Test match/mismatch/parse/provider/policy errors** thành các kết quả riêng.
14. **Test signup/login/change/reset/rehash** end-to-end, gồm CAS conflict và transaction rollback.
15. **Test rolling deploy/rollback** theo nguyên tắc reader hỗ trợ trước writer.
16. **Dùng property-based/fuzz tests** cho parser trong sandbox có CPU/RAM/time limits.
17. **Test không rò password/hash/pepper/token** qua logs, traces, metrics và error reports.
18. **Chạy regression tests trên mỗi lần nâng thư viện, schema hoặc policy**, giữ lại fixture không chứa credential production.

**Ghi nhớ:** Định dạng record là hợp đồng giữa thuật toán, thư viện, database và các phiên bản ứng dụng. Test tốt phải xác minh **parser, policy guard, salt/digest, input profile, pepper version, round-trip storage, verify semantics và migration compatibility**. Argon2id PHC, bcrypt MCF và PBKDF2 serialization không nên bị đánh đồng; record sai hoặc không hỗ trợ phải fail closed trước khi cấp tài nguyên KDF hay session. Dùng fixture giả, test vector, property-based/fuzz tests và integration tests để bảo đảm deploy/rollback không làm mất khả năng xác minh mật khẩu.

**Tài liệu tham khảo:** [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106), [RFC 8018 — PKCS #5: Password-Based Cryptography Specification](https://www.rfc-editor.org/rfc/rfc8018), [Password Hashing Competition — PHC String Format](https://github.com/P-H-C/phc-string-format), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [argon2-cffi API](https://argon2-cffi.readthedocs.io/en/stable/api.html), [Python hashlib](https://docs.python.org/3/library/hashlib.html), [Hypothesis Documentation](https://hypothesis.readthedocs.io/), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Khi triển khai, xác nhận serialization và exception contract theo đúng thư viện/version thực tế đang sử dụng.
