# Test salt khác nhau: kiểm thử tính độc lập của password hash

## 1. Vì sao cần kiểm thử salt khác nhau?

**Salt** là dữ liệu ngẫu nhiên được đưa vào phép password hashing/key derivation function (KDF) cùng với mật khẩu. Mỗi lần tạo password verifier cần một salt riêng, được sinh bằng nguồn ngẫu nhiên mật mã an toàn (CSPRNG). Salt thường được lưu cùng password hash record để verifier có thể tái tạo phép tính khi người dùng đăng nhập.

Nếu hai tài khoản dùng cùng mật khẩu và hệ thống dùng lại cùng salt, chúng có thể có cùng verifier khi thuật toán và tham số giống nhau. Điều này làm lộ sự trùng lặp mật khẩu giữa các tài khoản. Một bảng rainbow table hoặc kết quả dò đoán đã tính trước cũng có thể được tái sử dụng cho nhiều record có cùng salt. **Salt riêng cho từng lần tạo verifier** khiến đối thủ phải tính lại cho từng salt.

Bài **“Test salt khác nhau”** thuộc chương **Kiểm thử chức năng** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung kiểm thử hành vi: **cùng một password được hash nhiều lần với salt khác nhau phải tạo ra các password verifier khác nhau, trong khi mỗi verifier vẫn xác minh được đúng password tương ứng**.

### Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích salt làm gì và vì sao salt không cần giữ bí mật.
- Phân biệt salt với pepper, password hash và encryption key.
- Viết kiểm thử xác nhận cùng password + salt khác nhau tạo record khác nhau.
- Xác minh mỗi record vẫn chấp nhận password đúng và từ chối password sai.
- Kiểm tra salt được lưu/đọc lại cùng record, không bị mất hoặc tráo giữa tài khoản.
- Kiểm thử Argon2id, bcrypt, scrypt và PBKDF2 bằng API phù hợp.
- Kiểm tra registration, password change, reset, rehash và xử lý concurrency.
- Tránh các test sai như yêu cầu hash phải giống nhau, lưu salt cố định trong production hoặc tự viết thuật toán KDF.

## 2. Salt là gì và không phải là gì?

Salt là một chuỗi byte ngẫu nhiên, được tạo riêng cho mỗi lần sinh password verifier. Về khái niệm:

\[
\text{verifier} = \operatorname{KDF}(\text{password}, \text{salt}, \text{parameters})
\]

Cùng password và cùng tham số nhưng salt khác nhau sẽ tạo ra kết quả khác nhau. Khi người dùng đăng nhập, hệ thống lấy salt và tham số từ record đã lưu rồi chạy KDF để so sánh với verifier.

| Thành phần | Mục đích | Có cần bí mật? | Cách lưu |
| --- | --- | --- | --- |
| **Password** | Bí mật người dùng nhập để chứng minh danh tính. | **Có.** | Không lưu dạng rõ; chỉ giữ trong phạm vi xử lý tối thiểu. |
| **Salt** | Làm mỗi verifier có đầu vào riêng, ngăn tái sử dụng bảng dò đoán giữa các record. | **Không.** | Lưu cùng hash record hoặc được mã hóa trong định dạng record. |
| **Password hash/verifier** | Kết quả KDF dùng xác minh password. | Nhạy cảm; bảo vệ như credential data. | Credential database, với quyền truy cập và backup được kiểm soát. |
| **Pepper** | Bí mật bổ sung ngoài database trong một thiết kế password verifier có pepper. | **Có.** | KMS/HSM/secret manager; không lưu chung plaintext với hash. |
| **Encryption key** | Mã hóa dữ liệu có thể giải mã. | **Có.** | KMS/HSM/secret manager theo key lifecycle. |
| **KDF parameters** | Xác định thuật toán và cost như memory/time/iterations. | Không cần bí mật. | Lưu trong PHC/MCF hoặc các cột metadata được quản lý. |

**Salt không phải password thứ hai và cũng không phải pepper.** Kẻ tấn công có thể đọc salt cùng database dump; lợi ích của salt đến từ việc nó ngăn một verifier chung cho các tài khoản có cùng password và làm vô hiệu hóa việc tái sử dụng bảng dò đoán tính sẵn cho một salt khác. Độ khó dò đoán vẫn phụ thuộc KDF phù hợp, cost đủ cao và mật khẩu đủ mạnh.

### Ví dụ trực quan

~~~text
Cùng password: "correct horse battery staple"

Record A:
  salt = 16 bytes ngẫu nhiên A
  verifier = Argon2id(password, salt A, profile)

Record B:
  salt = 16 bytes ngẫu nhiên B
  verifier = Argon2id(password, salt B, profile)

Kỳ vọng:
  salt A != salt B
  verifier A != verifier B
  verify(record A, password) == true
  verify(record B, password) == true
~~~

Hai record vẫn xác minh cùng password, nhưng không để lộ việc hai tài khoản có cùng password qua một digest giống hệt nhau.

## 3. Những thuộc tính cần kiểm thử

Bài test tốt không chỉ kiểm tra hai chuỗi hash khác nhau. Nó cần chứng minh cả vòng đời của salt và verifier.

| Thuộc tính | Điều kiện kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Salt được sinh mới | Hash cùng password hai lần bằng API tạo record. | Hai salt độc lập; record khác nhau với xác suất áp đảo. |
| Salt được lưu | Tạo record và đọc lại từ storage. | Salt/PHC metadata được giữ nguyên. |
| Verify dùng đúng salt | Verify record vừa đọc bằng password gốc. | Thành công. |
| Password sai bị từ chối | Verify cùng record bằng password khác. | Không khớp. |
| Không tái sử dụng salt giữa account | Hai account đăng ký cùng password. | Mỗi record có salt riêng. |
| Password change tạo salt mới | Đổi password hoặc tạo verifier mới. | Salt mới; record mới xác minh password mới. |
| Rehash tạo salt mới | Verify record legacy rồi nâng profile. | Hash mới dùng salt mới; record cũ vẫn verify trong giai đoạn tương thích. |
| Không tráo salt | Đổi chéo salt hoặc record giữa account. | Verify thất bại, không fallback. |
| Record bị sửa | Thay salt/digest/parameters trong record. | Không xác minh thành công ngoài dự kiến; lỗi được phân loại an toàn. |
| Concurrency | Nhiều request tạo verifier cùng password. | Mỗi lần tạo dùng salt độc lập; không có shared static salt. |
| Restart/persistence | Khởi động lại service và đọc record đã lưu. | Verify vẫn thành công với salt được lưu. |
| Secret hygiene | Chạy test và kiểm tra log/trace. | Không log password, hash đầy đủ hoặc pepper. |

### Cần phân biệt hai kiểu test

- **Deterministic unit test:** cấp hai salt cố định nhưng khác nhau để kiểm tra thuật toán/serializer/verifier có sử dụng salt đúng cách. Salt cố định chỉ được dùng trong test fixture.
- **Randomness integration test:** gọi API production-like để tạo nhiều record, kiểm tra salt được sinh mới và record được lưu/đọc đúng. Test này có xác suất va chạm cực nhỏ, nhưng không thể chứng minh CSPRNG đạt chất lượng chỉ bằng một lần so sánh.

Không dùng test fixture salt cố định cho registration thật hoặc password change thật.

## 4. Salt nên có độ dài và nguồn ngẫu nhiên như thế nào?

Salt cần được tạo từ **CSPRNG của hệ điều hành hoặc thư viện password hashing đáng tin cậy**. Không dùng:

- Timestamp hiện tại.
- Username, email, account ID.
- Tên ứng dụng hoặc chuỗi cố định.
- random.random() hoặc PRNG không dành cho mục đích mật mã.
- Hash của password làm salt.
- Một salt toàn cục được tái sử dụng cho mọi tài khoản.

Một lựa chọn thường gặp là **16 byte ngẫu nhiên (128 bit)** cho các password KDF hiện đại; cần tuân theo yêu cầu của thuật toán và thư viện. Argon2 yêu cầu salt tối thiểu theo đặc tả và các profile phổ biến dùng salt 16 byte. bcrypt có salt được mã hóa trong định dạng bcrypt riêng. Với scrypt/PBKDF2, ứng dụng thường lưu salt riêng cùng metadata hoặc dùng một định dạng record có version.

### Xác suất trùng salt

Nếu salt được lấy ngẫu nhiên đều từ không gian b bit, xác suất có ít nhất một va chạm trong n salt có thể ước lượng bằng:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

Với salt 128 bit và một tỷ record, xác suất va chạm xấp xỉ \(1.47 \times 10^{-21}\). Đây là xác suất cực nhỏ, **không phải bằng chứng tuyệt đối rằng không thể trùng**. Mục tiêu là dùng CSPRNG đủ mạnh và không cố tình tái sử dụng salt.

### Kiểm tra generator

- Ưu tiên API tự sinh salt của thư viện password hashing.
- Nếu phải tạo salt cho KDF thủ công, dùng CSPRNG như secrets.token_bytes() hoặc os.urandom() trong Python.
- Không tự chế cách sinh salt bằng cách ghép timestamp và account ID.
- Không ghi salt vào log để “chứng minh random”; kiểm tra qua test interface và dữ liệu fixture.
- Không cần kiểm tra thống kê randomness bằng vài chục mẫu rồi tuyên bố CSPRNG an toàn. Chất lượng nguồn ngẫu nhiên dựa trên hệ điều hành/thư viện và cấu hình nền tảng.

## 5. Salt được lưu ở đâu?

Hai kiểu lưu trữ thường gặp:

### Kiểu A: định dạng hash tự chứa salt

Các định dạng phổ biến như PHC string của Argon2id chứa tên thuật toán, version, tham số, salt và digest. bcrypt modular crypt format cũng chứa cost, salt và checksum trong một chuỗi.

Ví dụ minh họa, các phần salt/digest dưới đây chỉ là placeholder:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<tag_base64>
$2b$12$<bcrypt_salt_and_checksum>
~~~

Ưu điểm:

- Một record có đủ dữ liệu cần để verify.
- Giảm nguy cơ lưu salt ở cột riêng rồi vô tình ghép sai account.
- Dễ hỗ trợ nhiều profile qua parser có allowlist.

Rủi ro:

- Không được log nguyên chuỗi vì digest là credential verifier nhạy cảm.
- Phải validate scheme, version, cost và kích thước trước khi chạy KDF.
- Phải giới hạn độ dài record và xử lý định dạng hỏng.

### Kiểu B: lưu salt và digest ở các cột riêng

Ví dụ schema khái quát:

~~~sql
CREATE TABLE account_credentials (
    account_id BIGINT PRIMARY KEY,
    password_scheme VARCHAR(32) NOT NULL,
    password_version INTEGER NOT NULL,
    password_salt BYTEA NOT NULL,
    password_digest BYTEA NOT NULL,
    password_cost_profile VARCHAR(64) NOT NULL,
    password_updated_at TIMESTAMPTZ NOT NULL
);
~~~

Ưu điểm:

- Metadata có cấu trúc, dễ truy vấn profile và migration.
- Có thể kiểm tra length/constraints theo schema.

Rủi ro:

- Update salt và digest phải **atomic trong cùng transaction**.
- Không ghép salt của account này với digest account khác.
- Không cho client tự chọn scheme/cost.
- Cần version hóa schema/record và giữ reader tương thích.

Không cần lưu đồng thời salt trong PHC string và một cột riêng nếu không có lý do thiết kế rõ ràng. Dữ liệu lặp có thể lệch nhau khi cập nhật.

## 6. Kiểm thử Argon2id: cùng password, salt khác nhau

Argon2id là memory-hard password KDF. Thư viện argon2-cffi cung cấp API cấp cao tự sinh salt, và API low-level cho phép truyền salt rõ ràng để viết unit test có tính xác định.

### Unit test với salt tường minh

~~~python
import pytest
from argon2.low_level import (
    Type,
    hash_secret,
    verify_secret,
    ARGON2_VERSION,
)
from argon2.exceptions import VerifyMismatchError


PASSWORD = b"correct horse battery staple"
SALT_A = bytes.fromhex("00112233445566778899aabbccddeeff")
SALT_B = bytes.fromhex("ffeeddccbbaa99887766554433221100")


def argon2id_record(password: bytes, salt: bytes) -> bytes:
    return hash_secret(
        secret=password,
        salt=salt,
        time_cost=1,       # Test-only cost; production profile riêng.
        memory_cost=8192,  # KiB; test không đại diện cấu hình production.
        parallelism=1,
        hash_len=32,
        type=Type.ID,
        version=ARGON2_VERSION,
    )


def test_same_password_with_different_salts_has_different_records():
    record_a = argon2id_record(PASSWORD, SALT_A)
    record_b = argon2id_record(PASSWORD, SALT_B)

    assert SALT_A != SALT_B
    assert record_a != record_b

    assert verify_secret(record_a, PASSWORD, Type.ID)
    assert verify_secret(record_b, PASSWORD, Type.ID)


def test_wrong_password_does_not_verify():
    record = argon2id_record(PASSWORD, SALT_A)

    with pytest.raises(VerifyMismatchError):
        verify_secret(record, b"not the original password", Type.ID)
~~~

Trong ví dụ, hai salt được cố định **chỉ để unit test có thể lặp lại**. Không đưa SALT_A hoặc SALT_B vào production. Cost trong test cũng không phải khuyến nghị mặc định; chọn profile production qua hướng dẫn hiện hành và benchmark.

### Integration test với API tự sinh salt

~~~python
from argon2 import PasswordHasher


def test_password_hasher_generates_a_new_salt_per_hash():
    hasher = PasswordHasher(
        time_cost=1,
        memory_cost=8192,
        parallelism=1,
        salt_len=16,
        hash_len=32,
    )
    password = "same test password"

    record_a = hasher.hash(password)
    record_b = hasher.hash(password)

    # Với cùng password và cùng profile, salt độc lập tạo record khác.
    assert record_a != record_b
    assert hasher.verify(record_a, password)
    assert hasher.verify(record_b, password)
~~~

Đây là integration test dựa vào API tự sinh salt của thư viện. So sánh record khác nhau là một kiểm tra hữu ích, nhưng nên kết hợp với kiểm tra contract thư viện và test lưu/đọc record. Không tự parse hoặc viết lại PHC string trong production nếu thư viện đã cung cấp parser/verifier.

## 7. Kiểm thử bcrypt: salt nằm trong modular crypt format

bcrypt tạo salt qua API gensalt() và lưu thông tin salt/cost trong chuỗi kết quả. Khi gọi hashpw() hai lần với cùng password nhưng salt mới, chuỗi hash sẽ khác; checkpw() xác minh từng record.

~~~python
import bcrypt


def test_bcrypt_same_password_gets_different_salts():
    password = b"same test password"

    record_a = bcrypt.hashpw(password, bcrypt.gensalt(rounds=4))
    record_b = bcrypt.hashpw(password, bcrypt.gensalt(rounds=4))

    assert record_a != record_b
    assert bcrypt.checkpw(password, record_a)
    assert bcrypt.checkpw(password, record_b)
    assert not bcrypt.checkpw(b"wrong password", record_a)
    assert not bcrypt.checkpw(b"wrong password", record_b)
~~~

Lưu ý:

- gensalt() là API tạo salt; không tự ghép chuỗi salt.
- rounds=4 chỉ là ví dụ test-only để test chạy nhanh, không phải profile production.
- bcrypt có giới hạn độ dài password theo implementation/variant; cần test input boundary và hành vi thư viện đang dùng.
- Không lưu salt ở một nơi khác rồi gọi checkpw() với salt tự ghép. Dùng nguyên record bcrypt đã tạo.
- Không so sánh raw bcrypt record giữa hai lần hash như một cách kiểm tra password đúng; dùng checkpw().

## 8. Kiểm thử scrypt: salt và tham số phải được lưu cùng nhau

API hashlib.scrypt() trả về derived key; nó không tự cung cấp một PHC record thống nhất như Argon2id. Ứng dụng phải lưu scheme, tham số, salt và digest theo định dạng record có version.

Ví dụ helper cho test:

~~~python
import hashlib
import hmac


SCRYPT_N = 2 ** 12
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
SCRYPT_MAXMEM = 64 * 1024 * 1024


def scrypt_derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password,
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
        maxmem=SCRYPT_MAXMEM,
    )


def test_scrypt_same_password_different_salts():
    password = b"same test password"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    digest_a = scrypt_derive(password, salt_a)
    digest_b = scrypt_derive(password, salt_b)

    assert salt_a != salt_b
    assert not hmac.compare_digest(digest_a, digest_b)

    assert hmac.compare_digest(scrypt_derive(password, salt_a), digest_a)
    assert hmac.compare_digest(scrypt_derive(password, salt_b), digest_b)
~~~

Trong ứng dụng thật, mỗi record phải mang đầy đủ N,r,p, output length, salt và scheme version. maxmem là giới hạn vận hành của implementation; cần cấu hình và test theo thư viện/OpenSSL đang dùng. Không tin tham số từ record chưa validate vì một record có cost cực lớn có thể gây DoS.

## 9. Kiểm thử PBKDF2: cùng nguyên tắc salt độc lập

PBKDF2-HMAC không memory-hard như Argon2id/scrypt, nhưng vẫn cần salt ngẫu nhiên riêng cho từng verifier và iteration count phù hợp policy.

~~~python
import hashlib
import hmac


PBKDF2_ITERATIONS = 10_000  # Test-only; production theo policy được duyệt.
PBKDF2_DKLEN = 32


def pbkdf2_derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password,
        salt,
        PBKDF2_ITERATIONS,
        dklen=PBKDF2_DKLEN,
    )


def test_pbkdf2_same_password_different_salts():
    password = b"same test password"
    salt_a = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt_b = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    digest_a = pbkdf2_derive(password, salt_a)
    digest_b = pbkdf2_derive(password, salt_b)

    assert salt_a != salt_b
    assert not hmac.compare_digest(digest_a, digest_b)

    assert hmac.compare_digest(pbkdf2_derive(password, salt_a), digest_a)
    assert hmac.compare_digest(pbkdf2_derive(password, salt_b), digest_b)
~~~

10.000 iterations là giá trị test-only để tránh làm unit test chậm; không phải cấu hình production. Record production cần lưu PRF, iterations, salt, output length và version để verifier biết chính xác cách tái tạo.

## 10. So sánh test contract giữa bốn thuật toán

| Test | Argon2id | bcrypt | scrypt | PBKDF2 |
| --- | --- | --- | --- | --- |
| Sinh salt tự động | PasswordHasher.hash() | gensalt() + hashpw() | Ứng dụng/CSPRNG hoặc wrapper | Ứng dụng/CSPRNG hoặc wrapper |
| Salt lưu ở đâu? | Trong PHC string | Trong bcrypt record | Schema/format của ứng dụng | Schema/format của ứng dụng |
| Verify | verify() / verify_secret() | checkpw() | Derive lại + constant-time compare | Derive lại + constant-time compare |
| Cùng password, salt khác | Record khác | Record khác | Digest khác | Digest khác |
| Sai password | Mismatch exception/false theo API | checkpw false | Compare false | Compare false |
| Cost | m,t,p | bcrypt cost | N,r,p | PRF/iterations/dkLen |
| Cần tự quản lý format? | Thường không nếu dùng PHC-aware library | Thường không nếu dùng bcrypt record | Có, nếu API chỉ trả derived key | Có, nếu API chỉ trả derived key |

**Không dùng cùng một cách verify cho mọi thuật toán.** Với Argon2id/bcrypt, thư viện thường quản lý record format và salt. Với scrypt/PBKDF2 ở API mức thấp, ứng dụng phải thiết kế format có version và bảo vệ parser. Tất cả đều cần constant-time comparison khi ứng dụng tự so sánh derived key.

## 11. Kiểm thử salt qua luồng đăng ký và đăng nhập

Một unit test riêng lẻ không chứng minh toàn bộ luồng lưu trữ hoạt động đúng. Cần kiểm thử end-to-end ở mức service với test database và password giả.

### Luồng đăng ký

1. Client gửi password qua TLS.
2. Service kiểm tra input length và policy.
3. Service gọi thư viện tạo password verifier; thư viện sinh salt mới hoặc adapter gọi CSPRNG.
4. Service lưu record hoàn chỉnh bằng transaction.
5. Response không trả password, salt hoặc digest.

**Kỳ vọng:** hai tài khoản test đăng ký cùng password sẽ có hai record verifier khác nhau, cả hai đều đăng nhập được bằng password đó.

### Luồng đăng nhập

1. Service lookup đúng credential record theo account.
2. Parse scheme/cost/salt từ record và validate theo allowlist.
3. Gọi verifier với password ứng viên và record đã lưu.
4. Không sinh salt mới để verify.
5. Nếu password đúng, tiếp tục MFA/account-state checks; chỉ cấp session khi policy hoàn tất.

**Kỳ vọng:** password đúng xác minh được; password sai bị từ chối; salt từ record được sử dụng chính xác; không có fallback nếu record lỗi.

### Luồng đổi/reset mật khẩu

- Password mới tạo verifier với salt mới.
- Salt/digest/parameters được ghi atomically.
- Password cũ không còn xác minh sau khi transaction commit.
- Nếu đổi password và login đồng thời, optimistic locking/CAS ngăn rehash cũ ghi đè credential mới.
- Reset token hoặc recovery proof được tiêu thụ theo transaction/policy riêng.

### Luồng rehash

- Verify record cũ bằng scheme và salt cũ.
- Chỉ sau khi password đúng mới tạo verifier mới.
- Hash mới dùng profile writer và salt mới.
- CAS bảo vệ khỏi race với password change/reset.
- Record cũ chỉ được thay khi CAS thành công; conflict không được retry update mù.

## 12. Ví dụ kiểm thử tích hợp với repository giả lập

Pseudocode sau minh họa contract service; credential_store và auth_service là dependency giả lập của ứng dụng.

~~~python
def test_two_accounts_with_same_password_get_distinct_verifiers(
    auth_service, credential_store
):
    password = "same password for test only"

    account_a = auth_service.register("a@example.test", password)
    account_b = auth_service.register("b@example.test", password)

    record_a = credential_store.get(account_a.id)
    record_b = credential_store.get(account_b.id)

    assert record_a.verifier != record_b.verifier

    assert auth_service.verify_password(account_a.id, password)
    assert auth_service.verify_password(account_b.id, password)

    assert not auth_service.verify_password(account_a.id, "wrong password")
    assert not auth_service.verify_password(account_b.id, "wrong password")
~~~

Test này cần đảm bảo registration gọi salt generator riêng cho mỗi record. Nếu test dùng mock generator, cấu hình mock trả về hai salt fixture khác nhau và xác nhận cả hai lần gọi; đồng thời có integration test dùng thư viện/CSPRNG thật trong môi trường test.

Không dùng hai account test chung một salt chỉ để test dễ hơn. Nếu muốn kiểm tra behavior với salt cố định, tách thành test helper cấp thấp và đặt fixture trong test code, không lưu vào database dùng chung.

## 13. Các test âm và kiểm tra lỗi dữ liệu

Salt khác nhau là một thuộc tính quan trọng, nhưng parser và storage cũng có thể làm sai hành vi.

| Trường hợp | Cách tạo lỗi trong test | Kết quả mong muốn |
| --- | --- | --- |
| Salt bị thiếu | Xóa field salt trong record dạng custom. | Reject record, không tự tạo salt mới khi verify. |
| Salt rỗng | Lưu salt length 0. | Từ chối theo format/profile policy. |
| Salt quá ngắn | Dùng salt ngắn hơn policy/algorithm requirement. | Từ chối record không hợp lệ. |
| Salt quá dài | Record vượt giới hạn parser/schema. | Từ chối trước KDF, không cấp phát không giới hạn. |
| Salt bị tráo account | Gắn salt của A với digest của B. | Verify không thành công. |
| Digest bị tráo | Dùng digest của account khác. | Verify không thành công. |
| Salt bị sửa một bit | Thay byte trong salt. | Password cũ không verify với record bị sửa. |
| Cost bị sửa | Thay m/t/p hoặc N/r/p ngoài allowlist. | Reject trước khi chạy KDF. |
| Scheme bị sửa | Đổi Argon2id prefix thành scheme khác. | Reject/parse theo scheme thực; không fallback mù. |
| Base64/encoding lỗi | Cắt chuỗi salt hoặc digest. | Parser trả lỗi an toàn. |
| Record bị cắt | Truncate PHC/MCF hoặc custom record. | Không xác minh thành công. |
| Password sai encoding | Input bytes/string không đúng contract. | Xử lý theo encoding policy, không fallback. |
| DB read lỗi | Credential row không đọc được. | Verifier error, không coi là password mismatch hoặc success. |
| Duplicate registration | Cùng account được tạo hai lần do retry. | Transaction/idempotency policy tránh tạo record sai; mỗi credential record có salt đúng. |
| Rehash conflict | Password reset xảy ra giữa verify và update. | CAS không ghi đè record mới. |

**Không yêu cầu mọi sửa đổi salt đều phải tạo một lỗi parser.** Salt có thể là byte string hợp lệ nhưng khác giá trị; khi đó phép KDF tạo ra digest khác và password cũ không khớp. Đây là hành vi bình thường của verifier.

## 14. Kiểm thử concurrency và tính độc lập giữa các request

Một lỗi triển khai có thể xuất hiện khi salt được tạo một lần ở cấp module/process rồi tái sử dụng cho tất cả request.

Ví dụ anti-pattern:

~~~python
# SAI: salt toàn cục được tạo một lần và tái sử dụng.
GLOBAL_SALT = b"fixed-test-salt-1234"

def create_password_hash(password):
    return kdf(password, GLOBAL_SALT)
~~~

Cách đúng là để thư viện tự sinh salt mỗi lần hash, hoặc gọi CSPRNG trong hàm tạo record:

~~~python
import secrets

def create_salt():
    return secrets.token_bytes(16)


def create_record(password: bytes, kdf):
    salt = create_salt()
    digest = kdf(password, salt)
    return {
        "salt": salt,
        "digest": digest,
    }
~~~

Đoạn helper trên chỉ minh họa việc tạo salt bằng CSPRNG; hàm kdf phải là password KDF đã được phê duyệt và record thực tế phải lưu thêm scheme/parameters/version. Không tự viết KDF.

### Test concurrency

- Chạy nhiều registration test đồng thời.
- Ghi lại salt từ test store hoặc test adapter, không log password/hash.
- Xác nhận generator được gọi một lần cho mỗi lần tạo verifier.
- Kiểm tra các salt không bị dùng chung do cache/global variable.
- Đọc lại từng record và xác minh bằng password tương ứng.
- Thử restart process giữa các lần đăng ký để đảm bảo không phụ thuộc state RAM.
- Kiểm tra transaction rollback: record chưa commit không được dùng như credential hợp lệ.
- Không chạy test tải với profile production quá nặng mà không có resource limit.

Với salt 128 bit, xác suất hai salt ngẫu nhiên trùng là cực thấp. Test có thể kiểm tra một tập salt trong fixture, nhưng **đừng dùng thống kê một tập nhỏ để chứng minh nguồn CSPRNG an toàn**.

## 15. Kiểm thử migration: salt mới sau khi nâng profile

Khi nâng từ PBKDF2/bcrypt/scrypt hoặc Argon2id profile cũ sang profile hiện hành, rehash phải tạo salt mới. Không lấy salt cũ rồi chỉ sửa cost trong record.

~~~mermaid
flowchart TD
    A["Load legacy password record"] --> B["Validate old scheme and cost"]
    B --> C["Verify candidate with stored salt"]
    C --> D{"Password matches?"}
    D -- "No" --> E["Reject; no new salt/hash"]
    D -- "Yes" --> F{"Needs rehash?"}
    F -- "No" --> G["Continue authentication policy"]
    F -- "Yes" --> H["Generate fresh salt"]
    H --> I["Hash with current writer profile"]
    I --> J["CAS old record/version to new record"]
    J --> K{"CAS success?"}
    K -- "Yes" --> L["Record migration metadata"]
    K -- "No" --> M["Do not overwrite; reconcile state"]
    L --> G
    M --> G
~~~

Test cần bao gồm:

- Password sai không tạo salt/hash mới.
- Password đúng và profile cũ cần nâng tạo record mới với salt khác.
- Record mới verify password đúng.
- Record mới không verify password sai.
- CAS conflict không ghi đè password đã đổi/reset.
- Login tiếp theo không rehash lặp nếu profile đã hiện hành.
- Nếu rehash bị hoãn do capacity, record cũ vẫn được verify theo policy và được theo dõi.
- Không lưu plaintext để chờ MFA hoặc queue migration.

## 16. Lưu ý về Unicode, encoding và password normalization

Salt là byte string; password đầu vào cũng phải được chuyển thành bytes theo contract rõ ràng của thư viện. Những khác biệt về Unicode có thể làm hai chuỗi hiển thị giống nhau nhưng có byte representation khác nhau.

Ví dụ, một ký tự có thể được biểu diễn dưới dạng code point dựng sẵn hoặc một chuỗi gồm ký tự nền và combining mark. Hệ thống cần có **chính sách encoding/normalization ổn định** từ đăng ký tới đăng nhập, nhưng không được tự thay đổi password đã tồn tại mà không có kế hoạch migration.

Test cần:

- Password ASCII.
- Password có dấu tiếng Việt.
- Password có emoji và ký tự ngoài BMP.
- Password chứa combining characters.
- Chuỗi có khoảng trắng đầu/cuối.
- Password dài ở ranh giới giới hạn input.
- Cùng chuỗi Unicode được encode nhất quán trong registration và login.
- Không normalize hoặc trim password tùy tiện ở một endpoint mà endpoint khác không làm.

**Không normalize salt như text.** Salt là bytes được lưu/đọc theo encoding của record; base64 chỉ là biểu diễn khi serialize.

## 17. Đừng viết test sai: những khẳng định không đúng

| Khẳng định sai | Vì sao sai? | Cách kiểm thử đúng |
| --- | --- | --- |
| Cùng password phải tạo cùng hash. | Salt mới làm verifier khác nhau. | Kiểm tra mỗi record verify đúng password. |
| Hai account cùng password có thể dùng chung salt để tiết kiệm. | Làm lộ password reuse và giảm hiệu quả chống bảng dò đoán. | Mỗi record tạo salt riêng. |
| Salt phải được mã hóa vì là secret. | Salt không cần bí mật; quản lý bí mật là vai trò của pepper/key. | Lưu salt cùng verifier, bảo vệ record như credential data. |
| Verify phải sinh salt mới. | Verifier cần salt đã lưu để tái lập phép KDF. | Verify sử dụng salt trong record. |
| Có thể đổi salt trong PHC string mà không rehash. | Digest không còn khớp đầu vào. | Verify password rồi tạo record mới với salt mới. |
| Salt khác nhau bảo đảm password mạnh. | Salt không làm password khó đoán hơn theo entropy. | KDF/work factor, password policy và MFA vẫn cần thiết. |
| Salt thay thế pepper. | Salt công khai; pepper là bí mật bổ sung. | Quản lý pepper riêng nếu kiến trúc dùng. |
| Salt khác nhau làm KDF không cần chậm. | Kẻ tấn công vẫn có thể thử từng record. | Dùng Argon2id/scrypt hoặc KDF được phê duyệt với cost phù hợp. |
| Có thể log salt/hash để debug. | Full verifier là dữ liệu nhạy cảm; log làm tăng nơi rò rỉ. | Log profile ID và kết quả kiểm thử. |
| Một test 100 salt không trùng chứng minh CSPRNG an toàn. | Mẫu nhỏ không chứng minh entropy/nguồn ngẫu nhiên. | Dựa vào CSPRNG tin cậy, test integration và review cấu hình. |

## 18. Tình huống thực hành

**Tình huống A — Hai account dùng cùng password và có hash giống nhau.** Khi kiểm tra database, hai PHC strings có cùng digest và salt.

*Phân tích:* Có thể ứng dụng dùng một salt tĩnh hoặc tái sử dụng salt. Kiểm tra salt generation và record serialization; tạo salt riêng cho từng verifier. Nếu database đã lưu record có salt dùng chung, cần kế hoạch rehash khi password được xác minh hoặc reset password cho account không hoạt động.

**Tình huống B — Test yêu cầu hash giống nhau để chứng minh login hoạt động.** Test chạy hai lần hash cùng password và so sánh chuỗi.

*Phân tích:* Assertion sai vì salt mới làm hash khác. Kiểm tra verify(record_a, password) và verify(record_b, password) thay vì so sánh record bằng nhau.

**Tình huống C — Developer lưu salt cố định để kết quả test ổn định.** Giá trị test được copy vào code production.

*Phân tích:* Fixture deterministic chỉ dùng trong unit test. Production phải dùng CSPRNG hoặc API tự sinh salt của thư viện; kiểm tra cấu hình và code path để không phát hành fixture.

**Tình huống D — Salt được lưu ở cột riêng nhưng update không transaction.** Request cập nhật digest trước, rồi lỗi trước khi cập nhật salt.

*Phân tích:* Record trở thành cặp salt/digest không tương thích. Cập nhật cả scheme, parameters, salt và digest atomically; dùng CAS khi thay password/rehash.

**Tình huống E — Salt bị tráo giữa hai account.** Một lỗi mapping trong ORM lấy salt của account A nhưng digest của account B.

*Phân tích:* Password verify thất bại hoặc record bị hỏng. Kiểm tra khóa ngoại/primary key, truy vấn theo account ID ổn định, transaction và integration test đọc lại đúng row.

**Tình huống F — Login tự tạo salt mới trước khi verify.** Developer nghĩ mỗi lần login phải có salt mới nên gọi generator trước KDF.

*Phân tích:* Salt mới chỉ dùng khi tạo verifier. Login phải đọc salt đã lưu; nếu thay salt rồi verify, password đúng sẽ không khớp. Rehash mới tạo salt sau verify thành công.

**Tình huống G — Rehash dùng lại salt cũ.** Khi tăng memory cost Argon2id, service giữ nguyên salt và thay tham số.

*Phân tích:* Có thể tính lại digest, nhưng policy tốt nên tạo salt mới cho verifier mới để mỗi lần tạo record có đầu vào độc lập. Không sửa cost trong string; tạo record mới bằng thư viện và CAS.

**Tình huống H — PBKDF2 và scrypt lưu digest nhưng quên salt.** Sau restart, service không thể verify record.

*Phân tích:* Salt/parameters là một phần record cần thiết. Lưu đủ metadata, có version và kiểm tra restore; không tự đoán salt hoặc fallback sang một giá trị mặc định.

**Tình huống I — CSPRNG lỗi và code dùng timestamp làm salt.** Service muốn tiếp tục đăng ký khi nguồn random trả lỗi.

*Phân tích:* Không downgrade sang timestamp, username hoặc random không an toàn. Fail closed đối với thao tác tạo verifier, cảnh báo sự cố entropy/runtime và khôi phục nguồn CSPRNG.

**Tình huống J — Test random salt thỉnh thoảng fail.** Test tạo hai salt ngẫu nhiên và assert khác nhau.

*Phân tích:* Va chạm có xác suất cực thấp nhưng không bằng 0. Với unit test xác định, dùng hai fixture salt khác nhau; integration test CSPRNG có thể kiểm tra sample đủ lớn nhưng không coi nó là chứng minh toán học hay chứng nhận generator.

**Tình huống K — Salt bị log cùng password hash.** Nhóm nghĩ salt công khai nên có thể log cả record.

*Phân tích:* Salt không bí mật nhưng digest vẫn là verifier để dò offline. Không log PHC/MCF hoặc cặp salt/digest gắn account; chỉ log scheme/profile và outcome.

**Tình huống L — Password Unicode được đăng ký và đăng nhập khác encoding.** Một endpoint trim/normalize, endpoint khác không làm.

*Phân tích:* Password có thể không verify dù salt đúng. Thống nhất byte/Unicode policy từ đầu và kiểm thử Unicode; không tự thay đổi password hiện có khi chưa có migration plan.

## 19. Ma trận kiểm thử chức năng

| Ca kiểm thử | Kết quả mong muốn |
| --- | --- |
| Cùng password, hai salt fixture khác nhau, Argon2id | Hai record khác nhau; cả hai verify đúng. |
| Cùng password, API Argon2id tự sinh salt hai lần | Hai record khác nhau với xác suất áp đảo; cả hai verify đúng. |
| Password sai với Argon2id record | Mismatch; không tạo record mới. |
| Cùng password, bcrypt gensalt() hai lần | Hai bcrypt records khác nhau; checkpw đúng với cả hai. |
| Password sai với bcrypt | checkpw trả false. |
| Cùng password, scrypt với hai salt khác nhau | Derived keys khác; mỗi key tái tạo đúng với salt tương ứng. |
| Cùng password, PBKDF2 với hai salt khác nhau | Derived keys khác; verify bằng compare constant-time. |
| Salt/digest được lưu rồi đọc lại | Record nguyên vẹn và password đúng verify được sau restart. |
| Hai account cùng password | Verifier độc lập, không dùng chung salt. |
| Password change | Salt mới, password mới verify; password cũ không còn khớp. |
| Reset/recovery | Salt mới sau khi reset hợp lệ; token consume theo policy. |
| Rehash legacy | Verify bằng salt cũ; hash mới có salt mới và profile mới. |
| Rehash CAS conflict | Không ghi đè password vừa đổi/reset. |
| Salt bị thiếu hoặc rỗng | Record bị từ chối trước KDF theo policy. |
| Salt length ngoài giới hạn | Parser từ chối an toàn. |
| Salt bị tráo account | Verify thất bại; không fallback. |
| Cost parameters ngoài allowlist | Từ chối trước cấp phát tài nguyên. |
| Concurrent registration | Mỗi lần tạo record gọi generator riêng; không dùng global salt. |
| Process restart | Verify dựa vào salt đã lưu, không dựa vào state RAM. |
| Unicode/password boundary | Encoding ổn định, behavior đúng policy. |
| Logging | Không chứa password, full hash, salt gắn account, pepper hoặc token. |
| Backup/restore test | Salt và verifier được khôi phục đồng bộ; test login pass. |

## 20. Checklist trước khi release

- [ ] Mỗi lần tạo password verifier dùng salt mới từ CSPRNG hoặc API an toàn của thư viện.
- [ ] Không có global/static salt hoặc salt tạo từ username, timestamp hay password.
- [ ] Salt có độ dài phù hợp thuật toán/profile; 16 byte ngẫu nhiên là lựa chọn phổ biến cần được kiểm tra theo thư viện.
- [ ] Salt được lưu cùng hash record hoặc trong cột liên kết đúng account.
- [ ] Verify dùng salt và tham số đã lưu, không sinh salt mới.
- [ ] Cùng password với hai salt khác nhau tạo verifier khác nhau và cả hai verifier đều verify được.
- [ ] Password sai bị từ chối cho tất cả scheme.
- [ ] Argon2id/bcrypt/scrypt/PBKDF2 dùng API và record format phù hợp, không tự viết KDF.
- [ ] Với scrypt/PBKDF2, scheme, parameters, salt, output length và version được lưu đầy đủ.
- [ ] Với PHC/MCF, không log full verifier và validate record trước KDF.
- [ ] Password change/reset/rehash tạo salt mới và cập nhật record atomically.
- [ ] CAS/optimistic locking ngăn rehash ghi đè password change/reset.
- [ ] Unit tests deterministic dùng fixture salts riêng; fixture không thể được chọn trong production.
- [ ] Integration tests gọi thư viện/CSPRNG thật trong môi trường kiểm thử.
- [ ] Concurrency tests không phát hiện salt dùng chung do cache/global variable.
- [ ] Restart/backup/restore giữ đúng salt và verifier pair.
- [ ] Unicode/encoding/normalization được xác định và test nhất quán.
- [ ] Không log password, password-derived fast hash, salt/digest pair, pepper hoặc token.
- [ ] KDF cost được benchmark; test salt khác nhau không thay thế test work factor và rate limit.
- [ ] Có test lỗi CSPRNG/entropy: tạo verifier thất bại an toàn, không fallback yếu.

## 21. Ghi nhớ

**Salt phải khác nhau giữa các lần tạo password verifier; cùng một password với salt khác nhau phải tạo record khác nhau, nhưng mỗi record vẫn phải xác minh đúng password đó.** Đây là thuộc tính cần kiểm thử cho Argon2id, bcrypt, scrypt và PBKDF2.

Trong production, dùng CSPRNG hoặc API salt generation của thư viện, lưu salt cùng scheme/parameters/digest và verify bằng đúng salt đã lưu. Khi đổi password hoặc rehash, tạo salt mới và ghi record atomically. Salt được phép công khai nhưng password hash record vẫn nhạy cảm; **salt không thay thế pepper, work factor, mật khẩu mạnh, rate limit hay MFA**.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, password KDF, Argon2id, bcrypt, scrypt và PBKDF2.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id, salt và tham số KDF.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt parameters và salt.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — password verifiers, salt và bảo vệ mật khẩu.
- Python, [hashlib documentation](https://docs.python.org/3/library/hashlib.html) — scrypt và pbkdf2_hmac.
- Python, [secrets documentation](https://docs.python.org/3/library/secrets.html) — tạo dữ liệu ngẫu nhiên an toàn cho mục đích mật mã.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — API tạo và xác minh Argon2id PHC records.
- [bcrypt package documentation](https://pypi.org/project/bcrypt/) — gensalt, hashpw và checkpw.
