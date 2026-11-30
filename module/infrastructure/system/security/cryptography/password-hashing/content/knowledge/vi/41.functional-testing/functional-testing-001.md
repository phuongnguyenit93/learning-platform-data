# Test hash khác nhau: kiểm thử salt và password hashing đúng cách

## 1. Vì sao cùng một password lại phải tạo ra các hash khác nhau?

Trong chương **Kiểm thử chức năng**, bài **“Test hash khác nhau”** tập trung vào một thuộc tính quan trọng của password hashing: **cùng một password được hash nhiều lần phải tạo ra các encoded hash khác nhau khi mỗi lần sử dụng salt ngẫu nhiên riêng**.

Giả sử một người dùng đăng ký với password correct-horse-example. Nếu hệ thống luôn tạo cùng một hash cho cùng một password, hai tài khoản dùng chung password sẽ có cùng verifier. Người có database dump có thể nhận ra những tài khoản dùng cùng password, đồng thời có thể tận dụng một lần đoán để kiểm tra nhiều record.

Password KDF giải quyết vấn đề này bằng **salt riêng cho mỗi credential**. Salt được tạo ngẫu nhiên, lưu cùng encoded hash và đưa vào phép dẫn xuất. Vì salt khác nhau, kết quả hash khác nhau ngay cả khi password, thuật toán và work factor giống nhau.

Ví dụ minh họa:

~~~text
Password:       correct-horse-example
Algorithm:      Argon2id
Profile:        argon2id-v3

Lần tạo hash A:
  salt_A:       16 bytes ngẫu nhiên
  encoded_A:    $argon2id$...salt_A...digest_A

Lần tạo hash B:
  salt_B:       16 bytes ngẫu nhiên khác
  encoded_B:    $argon2id$...salt_B...digest_B

Kỳ vọng:
  salt_A != salt_B
  encoded_A != encoded_B
  verify(encoded_A, password) == true
  verify(encoded_B, password) == true
~~~

**Không được kiểm thử bằng cách yêu cầu hai hash giống nhau để chứng minh password đúng.** Với API password hashing an toàn, phép tạo hash thường sinh salt mới mỗi lần. Khi xác minh, hãy dùng API verify(encoded_hash, candidate_password) để thư viện đọc salt và tham số từ record đã lưu.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao cùng password có thể tạo ra nhiều encoded hash khác nhau.
2. Phân biệt password, salt, digest, encoded hash, thuật toán và work factor.
3. Viết kiểm thử chứng minh hai lần hash dùng salt khác nhau cho ra kết quả khác nhau.
4. Xác minh mỗi hash vẫn chấp nhận đúng password và từ chối password sai.
5. Phân biệt test xác định (deterministic unit test) và test dùng CSPRNG trong integration test.
6. Kiểm tra salt được lưu và đọc lại đúng, không tạo salt từ username/email.
7. Kiểm thử các thư viện Argon2id, bcrypt, scrypt và PBKDF2 qua API đúng.
8. Tránh test flaky do so sánh output của các lần hash ngẫu nhiên.
9. Kiểm tra malformed hash, tampering, cost/profile và lỗi tương thích.
10. Không log password, salt/digest hoặc full encoded hash trong test/CI.

**Phạm vi:** bài này kiểm thử hành vi của salt và encoded hash. Nó không thay thế đánh giá thuật toán, benchmark work factor, kiểm thử luồng login toàn hệ thống hoặc security review.

## 2. Những khái niệm cần phân biệt trước khi viết test

| Thành phần | Ý nghĩa | Có cần bí mật? |
|---|---|---|
| **Password** | Bí mật người dùng nhập | Có |
| **Salt** | Giá trị ngẫu nhiên riêng cho một lần tạo verifier | Không |
| **KDF/Password hashing algorithm** | Argon2id, bcrypt, scrypt, PBKDF2 | Không |
| **Work factor/parameters** | Memory, time, iterations, cost, parallelism... | Không, nhưng phải được kiểm soát |
| **Digest** | Kết quả dẫn xuất từ password, salt và parameters | Nhạy cảm; không nên công khai |
| **Encoded hash/record** | Chuỗi hoặc cấu trúc lưu thuật toán, parameters, salt và digest | Nhạy cảm; cần bảo vệ như verifier |
| **Pepper** | Secret phía server nếu thiết kế sử dụng | Có |
| **Verify API** | Kiểm tra password ứng viên với record đã lưu | Không trả password gốc |

### 2.1. Salt không phải password và không phải pepper

Salt được lưu cùng encoded hash để thư viện có thể xác minh. Salt không cần giấu trong KMS và không cần giải mã. Mỗi credential phải có salt riêng, được tạo từ nguồn ngẫu nhiên mật mã (CSPRNG).

Pepper là secret tùy chọn phía server. Nó có cách quản lý và threat model khác salt. **Không thay salt bằng pepper dùng chung**; cũng không log pepper hoặc đưa pepper vào test fixture thật.

### 2.2. Digest khác encoded hash

Với một số API, kết quả trả về là chuỗi tự mô tả gồm algorithm, version, parameters, salt và digest. Ví dụ PHC string của Argon2 có các trường được phân tách bằng dấu dollar. bcrypt có định dạng encoded riêng chứa variant/cost/salt/hash.

Không được giả định mọi thuật toán có cùng format hoặc cắt chuỗi theo một offset cố định. Test nên dùng parser/API chính thức hoặc wrapper của ứng dụng.

### 2.3. Cùng password, salt khác nhau

Mô hình khái niệm:

\[
H_1 = KDF(P, S_1, C)
\]

\[
H_2 = KDF(P, S_2, C)
\]

Với cùng password \(P\), cùng profile \(C\), nhưng salt \(S_1 \ne S_2\), kết quả dẫn xuất sẽ khác nhau với xác suất áp đảo trong điều kiện triển khai chuẩn.

Không cần salt bí mật. Điều quan trọng là salt phải **độc lập, ngẫu nhiên và không bị tái sử dụng sai cách**.

### 2.4. Cùng salt, cùng password và cùng parameters

Các KDF password thông dụng là hàm xác định khi đầu vào và parameters giống nhau. Vì vậy, với cùng password, cùng salt, cùng thuật toán/version và cùng parameters, kết quả dẫn xuất thường giống nhau.

Tính chất này hữu ích để kiểm thử một số vector xác định. Tuy nhiên, **production không nên cố định salt** để đạt kết quả giống nhau giữa các lần hash.

## 3. Hành vi cần kiểm thử

Một bài test tốt không chỉ assert rằng hai chuỗi hash khác nhau. Cần kiểm tra toàn bộ các thuộc tính liên quan:

| Thuộc tính | Hành vi mong đợi |
|---|---|
| Salt generation | Mỗi lần tạo credential mới sinh salt ngẫu nhiên |
| Salt uniqueness | Hai lần tạo dùng salt khác nhau trong test với salt cố định khác nhau hoặc CSPRNG integration |
| Encoded hash difference | Cùng password/profile, salt khác → encoded record khác |
| Positive verification | Mỗi record xác minh thành công với đúng password |
| Negative verification | Password khác bị từ chối |
| Persistence | Lưu và đọc lại record không làm thay đổi format |
| Parameters | Algorithm/version/cost được đọc đúng từ record |
| Upgrade | Record cũ vẫn verify; rehash dùng salt mới và profile mới |
| Tampering | Record hỏng hoặc bị sửa không được chấp nhận |
| Error handling | Malformed record không làm ứng dụng fail-open |
| Logging | Password, hash và secret không xuất hiện trong log/test report |

### 3.1. Test hai hash khác nhau chưa đủ

Một test sau đây là thiếu:

~~~python
assert hash_password(password) != hash_password(password)
~~~

Nó có thể bắt được một implementation luôn trả cùng một string, nhưng không chứng minh:

- Salt thực sự khác nhau.
- Cả hai record đều verify được.
- Record lưu database vẫn đọc lại được.
- Password sai bị từ chối.
- Work factor được giữ nguyên.
- Không có lỗi ngẫu nhiên hoặc race condition.

Một test đúng hơn kiểm tra **salt khác, encoded hash khác và verify đúng cho từng record**.

### 3.2. Không so sánh output giữa các thuật toán

Không có yêu cầu rằng Argon2id hash phải “lớn hơn”, “khác một tỷ lệ nhất định” hoặc có prefix giống bcrypt. Mỗi thư viện có format riêng.

Không dùng một digest của SHA-256 để so trực tiếp với encoded Argon2id rồi kết luận thuật toán nào đúng. Hãy kiểm thử qua contract của từng implementation.

## 4. Kiểm thử xác định bằng hai salt khác nhau

Một unit test deterministic có thể inject hai salt **khác nhau, được cố định trong test** vào hàm KDF thấp tầng. Mục tiêu là chứng minh quan hệ giữa salt và kết quả mà không phụ thuộc CSPRNG.

Ví dụ khái niệm:

~~~python
def test_same_password_different_salts_produce_different_hashes():
    password = b"synthetic-password-for-test"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    assert salt_a != salt_b

    hash_a = derive_for_test(password, salt_a, TEST_PROFILE)
    hash_b = derive_for_test(password, salt_b, TEST_PROFILE)

    assert hash_a != hash_b
~~~

Hàm derive_for_test và TEST_PROFILE ở đây là tên minh họa. Trong code thật, dùng API thư viện phù hợp hoặc một abstraction được ứng dụng kiểm soát.

### 4.1. Vì sao deterministic test hữu ích?

- Kết quả có thể lặp lại trong mọi lần chạy CI.
- Không phụ thuộc xác suất va chạm salt.
- Giúp phát hiện implementation vô tình bỏ qua salt.
- Có thể kiểm tra serialization/parser với input cố định.
- Không cần dùng credential hoặc salt production.

### 4.2. Không cố định salt trong production

Một số hệ thống thêm tham số salt vào API để test. Cần tránh việc test seam trở thành đường gọi production:

- Không cho client gửi salt.
- Không cho cấu hình production đặt salt cố định.
- Không dùng salt mặc định nếu caller quên truyền.
- Không chia sẻ một salt giữa mọi account.
- Không tái sử dụng salt chỉ vì cùng một user đổi password.
- Không lấy salt từ username, email, timestamp hoặc ID.

Nếu abstraction cho phép inject salt generator, chỉ expose seam đó ở test scope hoặc bảo vệ bằng cấu hình/constructor rõ ràng.

## 5. Kiểm thử production path dùng CSPRNG

Unit test với salt cố định chứng minh hàm KDF sử dụng salt. Nhưng cần thêm integration test gọi **đúng API mà signup/password change thực tế sử dụng**, để xác minh đường production tự tạo salt mới.

Quy trình test:

1. Tạo credential A bằng password giả.
2. Tạo credential B bằng chính password giả qua cùng production service.
3. Parse record bằng parser/library chính thức.
4. Kiểm tra salt A khác salt B.
5. Kiểm tra encoded hash A khác encoded hash B.
6. Verify A với password giả phải thành công.
7. Verify B với password giả phải thành công.
8. Verify cả hai với password khác phải thất bại.
9. Lưu/đọc lại qua repository test và lặp lại bước verify.

~~~mermaid
sequenceDiagram
    participant T as Test
    participant S as Password service
    participant R as Random salt source
    participant K as Password KDF
    participant DB as Test repository
    T->>S: create(password giả)
    S->>R: generate salt A
    R-->>S: salt A
    S->>K: hash(password, salt A, profile)
    K-->>S: encoded hash A
    S-->>T: record A
    T->>S: create(cùng password giả)
    S->>R: generate salt B
    R-->>S: salt B khác A
    S->>K: hash(password, salt B, profile)
    K-->>S: encoded hash B
    S-->>T: record B
    T->>T: assert salt A != salt B
    T->>T: assert encoded A != encoded B
    T->>S: verify(record A, password)
    S-->>T: true
    T->>S: verify(record B, password)
    S-->>T: true
    T->>DB: save/read record A và B
    DB-->>T: records giữ nguyên
~~~

### 5.1. Không dùng thời gian chạy để kết luận salt ngẫu nhiên

Test không nên chỉ kiểm tra hash được tạo trong hai millisecond khác nhau hoặc hai request cách nhau một giây. Salt phải được lấy từ CSPRNG; timestamp không phải salt an toàn.

### 5.2. Collision vẫn là khái niệm xác suất

Với salt đủ dài và CSPRNG đúng, xác suất trùng ngẫu nhiên là rất nhỏ nhưng không phải toán học bằng 0. Test production-path thường có thể assert hai salt khác nhau cho một số lượng nhỏ lần tạo, vì collision trong test nhỏ là cực kỳ không mong đợi. Không dùng một test nhỏ để tuyên bố đã chứng minh uniqueness tuyệt đối cho toàn bộ hệ thống.

Với quy mô rất lớn, có thể theo dõi thiết kế salt length, entropy và nguồn CSPRNG; không cần tạo một unique index trên salt nếu schema/thuật toán không yêu cầu và collision risk đã được xử lý đúng theo thiết kế.

## 6. Test contract cho Argon2id, bcrypt, scrypt và PBKDF2

Các thuật toán có API và encoded format khác nhau. Hãy tạo một abstraction chung ở cấp ứng dụng, nhưng để mỗi adapter gọi **API verify/hash chuẩn của thư viện**.

| KDF | Test hash mới | Test verify | Lưu ý |
|---|---|---|---|
| Argon2id | API hash tự sinh salt hoặc nhận salt test | API verify nhận encoded hash | PHC string chứa version, parameters, salt, digest |
| bcrypt | hashpw(password, gensalt(cost)) | checkpw(password, encoded) | Encoded string chứa salt/cost; giới hạn input theo byte |
| scrypt | Sinh salt và gọi API derive | Tính lại với salt/parameters đã lưu, so sánh an toàn | App cần lưu parameters/format rõ |
| PBKDF2-HMAC | Sinh salt, gọi PBKDF2 với PRF/iterations | Derive lại và constant-time compare | Phải lưu PRF, iterations, salt, output length |

### 6.1. Argon2id

Một thư viện Argon2 có thể cung cấp API cấp cao tự tạo salt và trả PHC encoded string. Test nên gọi API đó hai lần, sau đó dùng verify API:

~~~python
def test_argon2_same_password_gets_distinct_encoded_hashes():
    from argon2 import PasswordHasher

    ph = PasswordHasher(
        time_cost=TEST_TIME_COST,
        memory_cost=TEST_MEMORY_KIB,
        parallelism=TEST_PARALLELISM,
    )
    password = "synthetic-password-for-test"

    encoded_a = ph.hash(password)
    encoded_b = ph.hash(password)

    assert encoded_a != encoded_b
    assert ph.verify(encoded_a, password)
    assert ph.verify(encoded_b, password)

    assert not ph.verify(encoded_a, "wrong-password")
    assert not ph.verify(encoded_b, "wrong-password")
~~~

Các hằng TEST_... phải là profile test được chọn để test nhanh và ổn định; **không lấy test cost thay profile production**. Với thư viện cụ thể, password sai có thể được biểu diễn bằng exception chuyên biệt; test cần xử lý đúng contract, không mặc định mọi thư viện trả boolean.

### 6.2. bcrypt

~~~python
def test_bcrypt_same_password_uses_fresh_salt():
    import bcrypt

    password = b"synthetic-password-for-test"
    encoded_a = bcrypt.hashpw(password, bcrypt.gensalt(rounds=TEST_COST))
    encoded_b = bcrypt.hashpw(password, bcrypt.gensalt(rounds=TEST_COST))

    assert encoded_a != encoded_b
    assert bcrypt.checkpw(password, encoded_a)
    assert bcrypt.checkpw(password, encoded_b)
    assert not bcrypt.checkpw(b"wrong-password", encoded_a)
~~~

bcrypt encoded string có cả salt và cost. Không cần tự tách digest để so sánh. Dùng checkpw để xác minh.

**Giới hạn input:** nhiều implementation bcrypt xử lý tối đa 72 byte. Byte length khác character count; một chuỗi Unicode có thể vượt giới hạn dù số ký tự không lớn. Test boundary theo tài liệu phiên bản thư viện đang dùng; không tự cắt password âm thầm. Một số phiên bản mới có thể từ chối input quá dài thay vì truncate, nên test cần phản ánh runtime thực.

### 6.3. scrypt

scrypt API cấp thấp thường yêu cầu ứng dụng cung cấp salt và parameters. Test có thể tạo hai salt test khác nhau:

~~~python
def test_scrypt_same_password_different_salts():
    import hashlib

    password = b"synthetic-password-for-test"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    params = {
        "n": TEST_N,
        "r": TEST_R,
        "p": TEST_P,
        "dklen": TEST_DKLEN,
    }

    digest_a = hashlib.scrypt(password, salt=salt_a, **params)
    digest_b = hashlib.scrypt(password, salt=salt_b, **params)

    assert digest_a != digest_b
~~~

Đây là test primitive. Integration test phải xác minh wrapper của ứng dụng **tạo salt bằng CSPRNG, lưu N/r/p/dklen và verify record sau khi đọc DB**. Giới hạn maxmem và concurrency cũng cần được kiểm tra trong test vận hành.

### 6.4. PBKDF2-HMAC

PBKDF2 thường cần lưu rõ salt, PRF, iteration count, output length và version/format. Ví dụ test deterministic:

~~~python
import hashlib
import hmac

def test_pbkdf2_same_password_different_salts():
    password = b"synthetic-password-for-test"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    digest_a = hashlib.pbkdf2_hmac(
        "sha256", password, salt_a, TEST_ITERATIONS, dklen=TEST_DKLEN
    )
    digest_b = hashlib.pbkdf2_hmac(
        "sha256", password, salt_b, TEST_ITERATIONS, dklen=TEST_DKLEN
    )

    assert not hmac.compare_digest(digest_a, digest_b)
~~~

Test production-path cần gọi wrapper để tạo salt ngẫu nhiên và serialize toàn bộ metadata. Khi verify, dùng hmac.compare_digest cho digest nếu wrapper tự quản lý so sánh; tốt hơn là dùng thư viện password-hashing đã được đánh giá nếu có API verify đầy đủ.

### 6.5. Không cố tạo abstraction giả định tất cả KDF giống nhau

Một interface ứng dụng có thể là:

~~~text
create(password) -> encoded_record
verify(encoded_record, candidate_password) -> match / mismatch
needs_rehash(encoded_record) -> boolean
rehash(password, encoded_record) -> new_encoded_record
~~~

Nhưng mỗi adapter cần kiểm tra format, parameters, byte encoding, salt và lỗi theo thư viện. Không biến mọi thuật toán thành hash(password, salt, cost) với cùng quy tắc khi bcrypt, Argon2id và các API khác có khác biệt.

## 7. Test positive và negative verification

### 7.1. Positive test

Với mỗi record vừa tạo:

- Password chính xác phải verify thành công.
- Verify sau khi serialize/deserialize phải thành công.
- Verify sau khi ghi/đọc repository test phải thành công.
- Record A và B đều phải verify với cùng password nếu cả hai được tạo từ cùng password.
- Verify phải dùng parameters/salt đã lưu.

### 7.2. Negative test

Cần xác minh:

- Password khác không verify.
- Password rỗng hoặc null bị xử lý theo policy, không gây panic hoặc fail-open.
- Encoding khác nhau không bị âm thầm chuẩn hóa ngoài contract.
- Hash record bị cắt cụt/malformed bị từ chối an toàn.
- Salt/digest/parameter field bị thiếu không được tự điền default yếu.
- Cost ngoài whitelist không được chạy KDF với tài nguyên vô hạn.
- Hash thuộc scheme không còn được phép không được bypass policy.
- Exception nội bộ không biến thành true.

### 7.3. Đừng assert sai kiểu đối với exception

Một số verify API trả False; một số ném VerifyMismatchError hoặc exception tương đương. Test phải viết adapter thống nhất outcome ở cấp ứng dụng, nhưng vẫn phân biệt mismatch bình thường với malformed record, resource exhaustion và lỗi thư viện.

Ví dụ pseudocode:

~~~text
result = password_service.verify(record, candidate)

assert result == MATCH       # password đúng
assert result == MISMATCH    # password sai

assert malformed_record -> INVALID_RECORD
assert KDF resource error   -> TEMPORARY_FAILURE
assert unexpected exception -> INTERNAL_ERROR

# Không trường hợp lỗi nào được quy đổi thành MATCH.
~~~

## 8. Test salt persistence và database round trip

Salt chỉ hữu ích nếu ứng dụng lưu đúng record và đọc lại chính xác. Test cần bao phủ repository/serialization:

1. Tạo encoded hash từ password giả.
2. Ghi record vào test database.
3. Đọc record ở một connection/session mới.
4. Verify password giả với record đọc lại.
5. Kiểm tra scheme/profile/version không bị thay đổi.
6. Kiểm tra salt/digest bytes không bị trim, case-fold, normalize hoặc cắt cụt.
7. Kiểm tra schema column đủ độ dài cho format hiện tại và phiên bản tương lai theo policy.
8. Kiểm tra backup/restore hoặc serialization nếu thuộc scope integration.

### 8.1. Những lỗi persistence thường gặp

- Column quá ngắn làm encoded hash bị truncate.
- ORM trim whitespace hoặc thay encoding.
- Binary salt bị chuyển thành text không canonical.
- Base64/hex decode thiếu padding hoặc sai case.
- Migration schema bỏ cột cost/version.
- Serializer chỉ lưu digest nhưng bỏ salt.
- API đổi format nhưng parser cũ không đọc được.
- Cột hash bị log trong ORM debug.

Không test bằng cách chỉ so sánh database_value == original_hash; hãy **verify password sau khi đọc lại**. So sánh byte-for-byte có thể là một kiểm tra bổ sung cho storage fidelity, nhưng verify mới chứng minh contract xác thực vẫn hoạt động.

## 9. Test rehash và nâng cấp profile

Salt khác nhau cũng xuất hiện khi rehash cùng password theo profile mới. Khi nâng cost hoặc thuật toán:

- Hash cũ phải verify được trước khi nâng.
- needs_rehash phải nhận diện profile/cost cũ.
- Rehash tạo encoded hash mới với salt mới.
- Password đúng verify được với hash mới.
- Password sai vẫn bị từ chối.
- Metadata profile mới được lưu đúng.
- CAS/version ngăn rehash ghi đè password change đồng thời.
- Không ghi raw password hoặc encoded hash vào telemetry.

Test có thể xác minh:

~~~text
old_record = create_with_profile(password, OLD_PROFILE)

assert verify(old_record, password) == MATCH
assert needs_rehash(old_record) == true

new_record = rehash_after_successful_verify(old_record, password)

assert new_record != old_record
assert parse_profile(new_record) == CURRENT_PROFILE
assert verify(new_record, password) == MATCH
assert verify(new_record, wrong_password) == MISMATCH
assert needs_rehash(new_record) == false
~~~

### 9.1. Không so sánh encoded string để biết password đã đổi

Một password change và một rehash đều có thể tạo encoded hash khác nhau. Muốn biết password có thay đổi hay không, cần kiểm tra business event/credential version và flow được xác thực; không suy luận từ old_hash != new_hash.

### 9.2. Concurrency test

Giả lập hai request:

- Request A verify password cũ và bắt đầu rehash.
- Request B đổi password, tạo hash mới và commit.
- Request A hoàn tất sau.

Kỳ vọng: compare-and-swap của A không ghi đè record mới của B. Sau đó password cũ phải không còn verify nếu password change đã commit; password mới verify thành công.

## 10. Test malformed hash, tampering và parser limits

Không tin encoded record chỉ vì nó nằm trong database. DB có thể bị sửa, dữ liệu cũ có format khác, migration bị lỗi hoặc record bị truncate.

Test các trường hợp:

- Prefix/scheme không được hỗ trợ.
- Version thiếu hoặc không hợp lệ.
- Cost quá thấp/ngoài policy hoặc quá cao gây resource exhaustion.
- Salt sai length hoặc encoding.
- Digest thiếu/truncated.
- Base64/PHC delimiter malformed.
- Record chứa ký tự control/Unicode không hợp lệ theo format.
- Record có field lặp hoặc field dư bất thường.
- bcrypt prefix/variant không được runtime hỗ trợ.
- scrypt N/r/p không hợp lệ hoặc vượt maxmem.
- PBKDF2 iterations/PRF/output length không hợp lệ.

Kết quả phải là lỗi record có phân loại; không thử nhiều parser yếu theo kiểu fallback cho tới khi có parser chấp nhận. Không tự sửa cost/parameters trong encoded record để “cho verify chạy được”.

### 10.1. Tamper test

Nếu sửa một ký tự trong encoded hash, verify thường phải thất bại hoặc parser phải từ chối. Không assert mọi thay đổi một ký tự luôn tạo mismatch theo một kiểu exception duy nhất; tùy vị trí, format có thể malformed trước khi chạy KDF.

Mục tiêu là **không bao giờ trả MATCH cho record không hợp lệ** và không lộ nội dung nhạy cảm qua error output.

## 11. Test encoding, Unicode và giới hạn input

Password là chuỗi do người dùng chọn nhưng KDF API thường nhận bytes hoặc string theo encoding của thư viện. Phải có contract nhất quán.

Các test nên bao gồm:

- ASCII password.
- Unicode có dấu tiếng Việt.
- Ký tự ngoài BMP/emoji.
- Unicode dạng composed và decomposed.
- Khoảng trắng ở đầu/cuối nếu policy cho phép.
- Password dài và biên input của thuật toán.
- Chuỗi chứa null byte nếu API hỗ trợ hoặc phải từ chối.
- Byte length khác character length.

**Không tự normalize Unicode trong một version mới** nếu hệ thống cũ không làm vậy; thay đổi normalization có thể khiến password hiện có không verify được. Nếu policy định nghĩa normalization, phải áp dụng nhất quán cho create và verify, version hóa hành vi khi cần và kiểm thử tương thích.

### 11.1. bcrypt và giới hạn 72 byte

Một số implementation bcrypt chỉ dùng tối đa 72 byte đầu vào; cách xử lý input dài khác nhau theo phiên bản. Test cần:

- Kiểm tra password có byte length đúng 72.
- Kiểm tra password vượt 72 byte.
- Kiểm tra Unicode có thể vượt giới hạn byte dù ít ký tự.
- Xác nhận runtime hiện tại từ chối hay có behavior legacy đã được định nghĩa.
- Không cắt ngầm rồi coi hai password khác nhau là cùng credential.
- Khi migrate thư viện, test lại semantics của record cũ.

Không tự thêm pre-hash vào bcrypt mà không có thiết kế đã được review; điều đó thay đổi scheme và format.

## 12. Test salt generator và random source

### 12.1. Kiểm thử abstraction của CSPRNG

Nếu ứng dụng tự tạo salt trước khi gọi KDF, có thể mock salt source ở unit test để kiểm tra:

- Salt có đúng độ dài theo policy.
- Generator được gọi mỗi lần tạo credential mới.
- Kết quả được truyền vào KDF.
- Không lấy salt từ clock, username hoặc random generator không mật mã.
- Khi CSPRNG thất bại, tạo credential thất bại an toàn, không dùng salt mặc định.

Tuy nhiên, **nếu thư viện tự sinh salt** thì không cần viết generator riêng. Ưu tiên để thư viện tự xử lý salt theo API được khuyến nghị.

### 12.2. Không dùng PRNG thông thường

Không dùng random.random(), timestamp, counter hoặc UUID được dùng sai mục đích để thay CSPRNG. Trong Python, secrets hoặc os.urandom có thể cung cấp randomness mật mã; trong Node.js dùng crypto.randomBytes; trong Java dùng SecureRandom.

Không viết test thống kê nhỏ rồi kết luận CSPRNG an toàn. Test đơn vị kiểm tra contract/đường gọi; đánh giá nguồn entropy và thư viện thuộc security review.

### 12.3. Không assert “salt không bao giờ trùng” bằng số lượng nhỏ như bằng chứng tuyệt đối

Test có thể tạo hai record và assert salt khác nhau để bắt lỗi dùng salt cố định. Nhưng đó không chứng minh generator không bao giờ va chạm trong mọi lần chạy. Đảm bảo đến từ CSPRNG phù hợp, salt đủ dài và cách dùng đúng.

## 13. Property-based test và test matrix

Property-based testing giúp thử nhiều password/salt/record hơn một số ví dụ thủ công. Nhưng vẫn cần giới hạn profile để test không quá chậm hoặc gây quá tải CI.

Các property hữu ích:

1. Với password bất kỳ trong miền test, record tạo thành công phải verify password đó.
2. Password khác được chọn phải không verify, trừ trường hợp test cố tình chọn cùng bytes.
3. Hai salt khác nhau dưới cùng profile phải tạo digest khác nhau với test vector đã chọn.
4. Serialize rồi parse record phải giữ nguyên metadata và verify behavior.
5. Malformed record luôn fail closed.
6. Profile hiện hành được dùng cho credential mới.
7. Rehash nâng profile nhưng giữ khả năng verify password đã xác thực.
8. Không có event telemetry chứa canary secret.

### 13.1. Bảng test matrix

| Test case | Input/thiết lập | Kỳ vọng |
|---|---|---|
| Same password, salt A/B | Cùng password/profile, hai salt khác | Hash khác nhau |
| Same record, correct password | Một encoded hash hợp lệ | MATCH |
| Same record, wrong password | Password khác | MISMATCH |
| New credential twice | Production create path | Salt và encoded hash khác |
| Same salt/profile vector | Test-only fixed inputs | Output xác định theo KDF |
| Storage round trip | Write/read encoded record | Verify vẫn MATCH |
| Salt missing | Malformed record | INVALID_RECORD |
| Cost out of bounds | Metadata bất thường | Reject trước KDF |
| Tampered encoded hash | Sửa format/digest | Reject/MISMATCH, không MATCH |
| Rehash legacy | Profile cũ, password đúng | New profile, fresh salt |
| Concurrent password change | Race giữa rehash và change | CAS không ghi đè |
| Unicode password | UTF-8/contract test | Create/verify nhất quán |
| bcrypt >72 bytes | Boundary input | Behavior theo library/policy rõ |
| CSPRNG failure | Random source giả lập lỗi | Không fallback salt cố định |
| Telemetry canary | Synthetic secret | Không xuất hiện trong logs/traces |

## 14. Tránh flaky test và false confidence

### 14.1. Không so sánh hai hash tạo ra trong hai test process khác nhau bằng fixture cố định

Nếu API dùng random salt, output phải thay đổi giữa lần chạy. Đừng lưu một encoded hash kỳ vọng rồi assert hash(password) == expected_string khi hàm tạo hash sinh salt mới. Thay vào đó:

- Test output format bằng parser/regex/schema phù hợp.
- Test verify bằng API chính thức.
- Test deterministic vector ở tầng thấp với salt/parameters cố định.
- Test production path với hai lần tạo và xác minh cả hai.

### 14.2. Không dùng sleep để “chờ random”

CSPRNG không cần delay. Nếu test cần chờ background storage hoặc event, hãy chờ điều kiện/transaction hoàn tất theo cơ chế test framework, không sleep tùy tiện rồi hy vọng salt khác.

### 14.3. Không dùng test cost production quá cao trong mọi unit test

Argon2id/scrypt/PBKDF2 được thiết kế tiêu tốn tài nguyên. Unit test có thể dùng profile test thấp **chỉ trong môi trường test** để nhanh, trong khi integration/performance test riêng kiểm tra profile production. Phải có test bảo đảm production configuration được chọn đúng; không để test profile thấp lọt vào production.

### 14.4. Không mock verify trong test tích hợp

Unit test có thể mock dependency để kiểm tra orchestration. Nhưng integration test cần gọi thư viện KDF thực để phát hiện lỗi format, encoding, parameters và persistence. Không dùng mock verify trả True rồi tuyên bố password hashing hoạt động.

## 15. CI/CD: đưa kiểm thử hash vào pipeline

Một pipeline phù hợp có thể gồm:

~~~mermaid
flowchart TD
    A["Commit / pull request"]
    B["Static checks và dependency review"]
    C["Unit: fixed salt / deterministic vectors"]
    D["Unit: same password, distinct salts"]
    E["Integration: production hash/verify API"]
    F["Repository round-trip"]
    G["Negative/malformed/Unicode/bcrypt boundary"]
    H["Migration + concurrency tests"]
    I["Telemetry canary scan"]
    J["Build artifact"]
    K["Release approval"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K
~~~

### 15.1. Chia test theo chi phí

- **Fast unit tests:** deterministic salt, format parser, adapter contract, wrong-password.
- **Integration tests:** thư viện thật, repository/database test, serialization.
- **Security regression tests:** malformed hash, cost bounds, encoding, no secret in telemetry.
- **Concurrency tests:** rehash/password change CAS, worker limits.
- **Performance tests:** production profile, KDF latency, memory/concurrency trên hạ tầng phù hợp.

Không chạy hàng nghìn phép Argon2id memory-hard song song trên shared CI runner chỉ để “test nhiều hơn”. Điều đó có thể gây OOM hoặc làm các job khác thất bại.

### 15.2. Bảo vệ test report

Không in password, encoded hash, salt hoặc digest vào assertion failure. Thay vì:

~~~python
assert verify(encoded, password), f"Failed for {password=} {encoded=}"
~~~

hãy dùng message không chứa giá trị:

~~~python
assert verify(encoded, password), "Stored test credential did not verify"
~~~

Không lưu test artifacts chứa raw secrets trong CI logs, screenshots, trace attachments hoặc cache lâu dài. Dùng synthetic password không được dùng ở bất kỳ môi trường thật nào.

## 16. Những lỗi thực tế mà test “hash khác nhau” giúp phát hiện

| Lỗi implementation | Biểu hiện | Test bắt được |
|---|---|---|
| Salt cố định trong config | Cùng password/profile cho encoded hash giống nhau | Distinct salt integration test |
| Không truyền salt vào KDF | Digest không đổi theo salt | Deterministic distinct-salt test |
| Salt lấy từ username | Hai account dùng chung username/normalization có cùng salt | Salt source/independence test |
| Ghi đè salt bằng default | Nhiều record cùng salt | Persistence/profile tests |
| Lưu digest nhưng bỏ salt | Verify sau DB round-trip thất bại | Repository round-trip |
| Column truncate | Parser/verify lỗi với record dài | Schema boundary test |
| Verify bằng salt mới | Password đúng luôn mismatch | Correct-password test |
| So sánh hash string khi login | Password đúng bị từ chối vì salt khác | Authentication contract test |
| Không đọc cost từ record | Legacy credential không verify | Backward compatibility test |
| Client điều khiển cost | Có thể chọn cost yếu hoặc cực lớn | Input validation/parser limits |
| Rehash ghi đè password mới | Password cũ có thể quay lại | CAS concurrency test |
| Cắt password bcrypt âm thầm | Hai password dài khác nhau có thể cùng được chấp nhận | Byte boundary test |
| CSPRNG lỗi nhưng fallback hằng số | Salt lặp giữa credential | CSPRNG failure test |
| Log encoded hash | CI/log sink trở thành kho verifier | Telemetry canary/secret scan |

## 17. Checklist review trước khi merge

### 17.1. Salt và KDF

- [ ] Mỗi credential mới được tạo với salt riêng, sinh bằng CSPRNG hoặc API thư viện tự sinh salt.
- [ ] Salt không lấy từ username, email, timestamp, counter hoặc chuỗi hằng.
- [ ] Salt được lưu trong encoded record hoặc metadata cần thiết để verify.
- [ ] Cùng password/profile với salt khác cho ra encoded hash khác.
- [ ] Mỗi encoded hash xác minh được với đúng password gốc.
- [ ] Password sai bị từ chối.
- [ ] Verify sử dụng API của thư viện và parameters đã lưu.
- [ ] Test profile không bị dùng làm profile production.
- [ ] Cost/scheme được whitelist và kiểm tra trước khi chạy KDF.
- [ ] bcrypt input boundary được test theo byte và runtime thực.

### 17.2. Persistence và migration

- [ ] Write/read database giữ nguyên encoded record.
- [ ] Schema không truncate hash hoặc bỏ metadata.
- [ ] Legacy format có test tương thích.
- [ ] Rehash tạo salt mới và profile hiện hành.
- [ ] CAS/version chống ghi đè password change.
- [ ] Malformed record fail closed.
- [ ] Không tự fallback sang thuật toán yếu.

### 17.3. Telemetry và CI

- [ ] Không log password, full encoded hash, salt/digest, pepper hoặc token.
- [ ] Assertion/error message không chứa input nhạy cảm.
- [ ] CI artifacts không lưu credential thật.
- [ ] Secret canary không xuất hiện trong logs/traces/test reports.
- [ ] Integration test dùng thư viện thật; unit test mock đúng phạm vi.
- [ ] KDF concurrency được giới hạn trong test/performance environment.
- [ ] Test chạy ổn định, không dựa vào sleep hoặc giả định output random cố định.

## 18. Câu hỏi tự kiểm tra

1. Vì sao cùng một password phải tạo ra encoded hash khác nhau khi dùng salt ngẫu nhiên riêng?
2. Salt có cần bí mật không? Vì sao vẫn cần lưu nó?
3. Salt khác pepper ở mục đích và cách quản lý thế nào?
4. Digest khác encoded hash ra sao?
5. Tại sao không nên so sánh encoded hash để xác minh password?
6. Với cùng password, salt và parameters, tính xác định của KDF có ý nghĩa gì?
7. Unit test cố định hai salt khác nhau chứng minh thuộc tính nào?
8. Vì sao vẫn cần integration test gọi production hash API?
9. Test hai hash khác nhau mà không verify cả hai có thể bỏ sót lỗi gì?
10. Vì sao không nên lấy timestamp hoặc username làm salt?
11. API Argon2id/bcrypt có thể tự sinh salt như thế nào?
12. scrypt và PBKDF2 cần lưu những parameters nào để verify lại?
13. Tại sao output của các thuật toán không nên so sánh trực tiếp?
14. Password sai có thể được biểu diễn bằng boolean hay exception tùy thư viện ra sao?
15. Malformed hash khác password mismatch như thế nào?
16. Tại sao cost ngoài giới hạn phải bị reject trước khi gọi KDF?
17. Bcrypt giới hạn 72 byte có thể ảnh hưởng password Unicode thế nào?
18. Vì sao không tự normalize Unicode khi nâng phiên bản mà không kiểm thử tương thích?
19. Repository round-trip test chứng minh điều gì mà unit test không chứng minh?
20. Vì sao rehash cũng phải tạo salt mới?
21. CAS bảo vệ password change khỏi rehash race như thế nào?
22. Tại sao test cost thấp không được dùng làm bằng chứng production profile đúng?
23. Vì sao sleep không phải cách kiểm thử random salt?
24. Những secret nào không được đưa vào assertion message và CI artifact?
25. Một test “hash khác nhau” có chứng minh CSPRNG an toàn tuyệt đối không?

**Ghi nhớ:** **Hai encoded hash khác nhau cho cùng một password là hành vi mong đợi khi mỗi lần tạo credential sử dụng salt ngẫu nhiên riêng.** Kiểm thử đúng phải xác nhận salt khác, encoded hash khác, cả hai record đều verify với password đúng và đều từ chối password sai. Hãy kết hợp deterministic unit test với salt cố định khác nhau, integration test qua CSPRNG và API thật, repository round-trip, malformed/Unicode/bcrypt boundary, rehash và concurrency tests. Không cố định salt trong production, không so sánh hash string để login và không đưa password/hash vào log hoặc CI report.
