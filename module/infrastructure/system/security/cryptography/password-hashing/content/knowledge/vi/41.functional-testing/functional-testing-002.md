# Test verify đúng mật khẩu

**Test verify đúng mật khẩu** kiểm tra rằng password người dùng nhập chính xác được hệ thống xác minh thành công bằng **password hash đã lưu**, đúng thuật toán, salt, tham số và quy tắc chuyển đổi chuỗi thành byte đã dùng khi tạo credential. Đây là phép kiểm tra cốt lõi của luồng đăng nhập: người dùng hợp lệ phải đăng nhập được sau khi đăng ký, sau khi đổi mật khẩu và sau khi dữ liệu credential được đọc lại từ kho lưu trữ.

Một test chỉ gọi hàm hash rồi so sánh hai chuỗi kết quả là sai cách. Password KDF thường sinh **salt ngẫu nhiên**, vì vậy hai lần hash cùng một password có thể tạo encoded hash khác nhau. Muốn kiểm tra password đúng, test phải **verify candidate password với encoded hash đã lưu** bằng API của thư viện KDF.

Bài thuộc chương **Kiểm thử chức năng** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng dẫn cách lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Bài này tập trung vào **hành vi xác minh thành công khi người dùng nhập đúng mật khẩu** và những điều kiện cần đúng để kết quả ấy đáng tin cậy.

**Kết quả mong đợi:** với một credential hợp lệ, password đúng phải được verify thành công trên record đã lưu; password sai, record hỏng hoặc trạng thái tài khoản không cho phép phải không được cấp quyền. Test cũng phải xác nhận ứng dụng không lưu plaintext, không tự thay salt/cost lúc verify và không nhầm “password đúng” với “đã được phép cấp full session”.

## 1. Hợp đồng của phép verify

Một phép verify nhận hai thành phần chính:

1. **Candidate password:** chuỗi người dùng vừa nhập.
2. **Stored credential:** encoded hash hoặc record chứa thuật toán, version, salt, cost, digest và metadata liên quan.

Verifier chuẩn bị candidate thành byte theo encoding policy của record, sau đó gọi đúng implementation KDF để xác minh. Về mặt khái niệm:

~~~text
candidateBytes = prepare(candidatePassword, stored.encodingPolicy)
valid = KDF_Verify(
    algorithm = stored.algorithm,
    parameters = stored.parameters,
    salt = stored.salt,
    digest = stored.digest,
    candidate = candidateBytes
)
~~~

Với password đúng, kết quả verify phải là true. Với password khác, kết quả phải là false hoặc một mismatch exception theo API thư viện. **Không tự tính một hash mới bằng salt mới rồi so sánh chuỗi**, vì kết quả sẽ khác ngay cả khi password đúng.

### Phân biệt ba kết quả

| Kết quả | Ý nghĩa | Có được cấp full session? |
|---|---|---|
| Password verify thành công | Candidate khớp với credential record | Chỉ khi các kiểm tra account/MFA khác cũng đạt |
| Password mismatch | Candidate không khớp | Không |
| Verify không thể thực hiện | DB, KMS, KDF capacity hoặc record format gặp lỗi | Không được giả định password sai hay tự bypass |

**Verify đúng là điều kiện cần, không phải điều kiện đủ cho đăng nhập thành công.** Account có thể bị disable, yêu cầu reset, cần MFA hoặc bị security hold dù password khớp.

## 2. Luồng cần được kiểm thử

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Login API
    participant DB as Credential store
    participant P as Encoding policy
    participant KDF as Password KDF
    participant S as Account / session policy

    U->>API: Gửi identifier và password
    API->>DB: Đọc credential record
    DB-->>API: Encoded hash + metadata
    API->>P: Chuẩn bị password theo policy của record
    P-->>API: Candidate bytes
    API->>KDF: Verify candidate với encoded hash
    KDF-->>API: Match / mismatch
    alt Password mismatch
        API-->>U: Phản hồi đăng nhập chung
    else Password match
        API->>S: Kiểm tra account, MFA và security state
        S-->>API: Full auth / step-up / deny
        API-->>U: Session hoặc challenge có scope phù hợp
    end
~~~

Test nên theo dõi được các ranh giới:

- API nhận đúng candidate password.
- Credential được đọc từ nguồn lưu trữ.
- Verifier dùng metadata đã lưu.
- Kết quả match được truyền đúng tới bước kiểm tra account.
- Không có session đầy đủ nếu MFA hoặc account policy chưa đạt.
- Không ghi password vào log, trace, event hoặc database.

## 3. Test đúng tầng

| Tầng test | Điều cần xác minh | Ví dụ |
|---|---|---|
| **Unit test** | KDF adapter xác minh đúng candidate với encoded hash | Hash fixture rồi verify cùng password |
| **Repository integration** | Hash và metadata được lưu/đọc nguyên vẹn | Tạo credential, đọc lại từ database, verify |
| **Service integration** | Login service gọi đúng verifier và xử lý kết quả | Password đúng tạo authenticated result |
| **API end-to-end** | Người dùng đăng nhập qua HTTP thành công | Đăng ký, đăng xuất, login lại |
| **Cross-node test** | Node khác có thể verify record đã tạo | Node A hash, node B verify |

Một unit test gọi trực tiếp thư viện KDF không chứng minh API login đang đọc đúng cột database. Một API test chỉ mock verifier trả true cũng không chứng minh thư viện KDF được gọi đúng. Nên có ít nhất **unit test cho adapter và integration test đi qua credential store**.

## 4. Chuẩn bị fixture an toàn

Sử dụng account và password giả dành riêng cho test:

~~~json
{
  "account_id": "verify-demo-001",
  "identifier": "alice@example.test",
  "test_password": "Synthetic-Password-42!",
  "encoding_policy_id": "utf8_nfc_v1",
  "credential_version": 1,
  "account_status": "ACTIVE"
}
~~~

Fixture này chỉ dùng trong môi trường test. Trường test_password là input của test runner, **không phải cột được lưu vào bảng credential**.

### Fixture nên có

- Một password ASCII hợp lệ.
- Một password Unicode có dấu.
- Một password có khoảng trắng đầu/cuối để xác nhận không tự trim.
- Một password sai khác một ký tự.
- Một encoded hash hợp lệ cho từng thuật toán được hỗ trợ.
- Một record legacy có cost/encoding policy cũ.
- Một record hỏng hoặc metadata không hợp lệ.
- Account active, disabled, reset-required và MFA-required.

Không dùng password thật của khách hàng/nhân viên, hash production, pepper production hoặc KMS key thật trong CI. Nếu cần kiểm thử KMS, dùng sandbox key riêng theo quyền đã phê duyệt.

## 5. Test positive path: password đúng phải verify thành công

Đây là test cơ bản nhất:

~~~text
Given:
  password = synthetic test password
  storedHash = KDF_Hash(password, freshSalt, approvedPolicy)

When:
  result = KDF_Verify(password, storedHash)

Then:
  result == true
~~~

Trong hệ thống thật, cần thêm bước lưu và đọc lại:

~~~text
1. Gửi password giả vào registration service.
2. Service tạo encoded hash với salt mới.
3. Database commit encoded hash và metadata.
4. Test đọc lại credential bằng repository.
5. Test gọi login service với chính password ban đầu.
6. Login service verify thành công.
7. Account active và không yêu cầu MFA thì nhận session theo policy.
~~~

**Điểm quan trọng:** test phải dùng record đọc lại từ storage, không dùng biến hash còn nằm trong memory của registration function. Như vậy mới phát hiện lỗi serialize, truncate, mapping cột, encoding hoặc transaction.

## 6. Không so sánh hai lần hash

Với salt ngẫu nhiên:

~~~text
encoded_1 = Hash(password, salt_1, policy)
encoded_2 = Hash(password, salt_2, policy)

salt_1 != salt_2
encoded_1 != encoded_2       # Hành vi bình thường

Verify(password, encoded_1) == true
Verify(password, encoded_2) == true
~~~

Không viết assertion:

~~~text
Hash(password) == storedHash
~~~

vì lần gọi Hash mới thường tự sinh salt mới. Assertion đúng là:

~~~text
Verify(password, storedHash) == true
~~~

Test salt riêng có thể kiểm tra hai lần hash sinh salt khác nhau, nhưng **test verify phải dùng đúng encoded hash đã tạo**. Không cố định salt production chỉ để hai output giống nhau.

## 7. Test password sai để chứng minh ranh giới

Một test chỉ chứng minh password đúng được chấp nhận là chưa đủ. Cần kiểm tra một candidate sai bị từ chối:

~~~text
storedHash = Hash("Synthetic-Password-42!", freshSalt, policy)

Verify("Synthetic-Password-42!", storedHash) == true
Verify("Synthetic-Password-43!", storedHash) == false
~~~

Các biến thể hữu ích:

- Sai một ký tự ở đầu, giữa hoặc cuối.
- Sai chữ hoa/chữ thường.
- Thiếu hoặc thừa khoảng trắng.
- Chuỗi rỗng.
- Password Unicode có byte khác.
- Password gần giới hạn byte của ứng dụng/KDF.

Không để test password sai làm thay đổi credential. Không cấp session, refresh token hoặc MFA-complete state khi verify mismatch.

## 8. Test theo từng thuật toán KDF

Verifier phải đọc đúng định dạng và tham số của record. Một hệ thống có thể hỗ trợ nhiều thuật toán trong giai đoạn migration.

| Thuật toán | Metadata cần có | Test password đúng |
|---|---|---|
| **Argon2id** | Version, memory cost, time cost, parallelism, salt, digest | PHC encoded hash được verify bởi thư viện Argon2 |
| **bcrypt** | Prefix/version, cost, salt, digest | API checkpw xác minh đúng password theo legacy behavior |
| **scrypt** | N, r, p, derived-key length, salt, digest | Derive lại bằng đúng tham số rồi so sánh an toàn |
| **PBKDF2-HMAC** | PRF, iterations, derived-key length, salt, digest | Dùng đúng PRF và iterations được lưu |

### Argon2id

Một PHC string minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Test xác nhận:

- Chuỗi được parse bởi thư viện tương thích.
- Candidate password đúng được verify.
- Candidate sai bị mismatch.
- Memory/time/parallelism được đọc từ encoded record.
- Cost ngoài giới hạn được từ chối trước khi cấp phát tài nguyên lớn.

### bcrypt

Test cần kiểm tra prefix/version, cost và hành vi đầu vào. Nhiều implementation bcrypt truyền thống chỉ xử lý **72 byte đầu**, không phải 72 ký tự. Phiên bản thư viện có thể cắt hoặc từ chối input dài hơn.

Test password đúng phải dùng input có độ dài nằm trong policy đã xác định. Test riêng input dài hơn 72 byte và xác nhận application behavior tương thích giữa các node/thư viện đang phục vụ. Không tự prehash để né giới hạn nếu chưa có giao thức được version hóa.

### scrypt và PBKDF2

Nếu adapter tự derive output bằng thư viện nền tảng, test phải xác nhận toàn bộ tham số đọc từ record. Với output dạng byte, dùng hàm so sánh constant-time do nền tảng cung cấp, ví dụ hmac.compare_digest trong Python, thay vì tự so sánh từng byte hoặc dùng nhánh dừng sớm.

Không tự triển khai thuật toán KDF chỉ để test. Test adapter qua thư viện đã được phê duyệt.

## 9. Test encoding và Unicode

Password KDF xử lý byte. Hai chuỗi nhìn giống nhau có thể có biểu diễn UTF-8 khác nhau:

~~~text
NFC: U+00E9        -> UTF-8 C3 A9
NFD: U+0065 U+0301 -> UTF-8 65 CC 81
~~~

Nếu lúc đăng ký ứng dụng chuẩn hóa NFC nhưng lúc đăng nhập dùng raw UTF-8, password có thể không verify được. Test phải xác nhận **cùng một encoding policy được dùng ở hai luồng**.

| Input | Kết quả cần xác nhận |
|---|---|
| ASCII | Verify thành công với password đúng |
| Tiếng Việt NFC | Byte preparation đúng policy |
| Tiếng Việt NFD | Hành vi đúng policy đã chọn |
| Emoji/non-BMP | Không cắt hoặc encode sai |
| Khoảng trắng đầu/cuối | Được giữ nếu policy không nói trim |
| Password dài nhiều byte | Kiểm tra byte limit, không chỉ character count |
| Password legacy | Verify theo encoding policy đã lưu |

Không tự lowercase, trim, bỏ dấu hoặc normalize password nếu đó không phải một phần policy được version hóa. Không để frontend và backend tự chọn cách chuẩn hóa khác nhau.

## 10. Test stored metadata thay vì default config

Một lỗi phổ biến là verify record cũ bằng cấu hình KDF hiện tại. Ví dụ hash được tạo với Argon2id memory cost cũ, nhưng verifier bỏ qua metadata và dùng default mới.

Test nên tạo ít nhất hai record:

~~~text
record_old = Argon2id(password, oldParameters, salt_old)
record_new = Argon2id(password, currentParameters, salt_new)

Verify(password, record_old) == true
Verify(password, record_new) == true
~~~

Cần xác nhận verifier:

- Dùng đúng algorithm/version được lưu.
- Đọc đúng cost parameters của từng record.
- Dùng đúng salt và digest.
- Chuẩn bị candidate theo encoding policy của record.
- Không thay cost cũ bằng current default trong bước verify.
- Từ chối record malformed hoặc cost vượt allowlist trước KDF.

**Hash mới** được tạo theo policy hiện hành; **hash cũ** được verify theo metadata của nó trong thời gian tương thích được cho phép.

## 11. Test cost bounds và record malformed

Record database là dữ liệu cần được validate. Nếu metadata bị sửa để memory cost hoặc iteration count quá lớn, một login request có thể gây DoS.

Test negative path:

| Record | Kết quả mong đợi |
|---|---|
| PHC string hợp lệ | Verify bình thường |
| Hash bị cắt | Reject an toàn, không crash |
| Prefix/algorithm lạ | Không fallback sang thuật toán nhanh |
| Salt rỗng hoặc sai format | Reject |
| Digest sai encoding/độ dài | Reject |
| Memory cost vượt giới hạn | Reject trước khi chạy KDF |
| Iterations vượt giới hạn | Reject trước khi chạy KDF |
| Thiếu metadata bắt buộc | Không tự đoán default |
| Record legacy nằm trong allowlist | Verify theo verifier legacy |

Không trả stack trace hoặc thông tin chi tiết về thuật toán cho client. Internal telemetry cần ghi đúng loại lỗi để vận hành điều tra.

## 12. Test cross-node và cross-version

Trong môi trường nhiều instance, người dùng có thể đăng ký trên node A và đăng nhập trên node B. B phải verify được record A đã lưu.

~~~text
Node A:
  record_A = Hash(password, salt_A, approvedPolicy)
  persist(record_A)

Node B:
  loaded_A = readCredentialFromStore(account)
  Verify(password, loaded_A) == true

Node B:
  record_B = Hash(password, salt_B, approvedPolicy)
  persist(record_B)

Node A:
  Verify(password, readCredentialFromStore(account)) == true
~~~

Không yêu cầu node A và B tạo ra cùng encoded hash. Test phải xác nhận chúng cùng hiểu format, encoding policy và metadata.

Chạy contract test với những phiên bản thư viện có thể cùng phục vụ trong rolling deployment. Nếu node mới ghi format mà node cũ không đọc được, cần deploy reader hỗ trợ trước khi bật writer format mới.

## 13. Test tích hợp với credential store

Một test repository/integration nên kiểm tra toàn bộ vòng:

1. Tạo account test.
2. Gọi service tạo credential từ password giả.
3. Xác nhận transaction commit.
4. Đóng/recreate repository context hoặc đọc từ connection khác.
5. Load credential record.
6. Verify password đúng.
7. Verify password sai.
8. Kiểm tra metadata không bị truncate hoặc đổi encoding.
9. Kiểm tra database không chứa plaintext password.

### Kiểm tra persistence

Không chỉ assert trường password_hash khác null. Hãy xác nhận:

- Encoded hash có định dạng được hỗ trợ.
- Algorithm/policy version đúng.
- Credential version đúng.
- Encoding policy ID đúng.
- Salt và digest còn nguyên sau serialize/deserialize.
- Không có trường phụ hoặc audit payload lưu password raw.

Không ghi giá trị encoded hash đầy đủ vào test log hoặc snapshot report. Chỉ báo trạng thái pass/fail và metadata không nhạy cảm cần thiết.

## 14. Test API login khi password đúng

API end-to-end có thể kiểm tra:

~~~text
Given an active test account with a stored password hash
When the client submits the correct password over TLS
Then password verification succeeds
And account policy is evaluated
And the expected authentication result is returned
~~~

Kết quả phụ thuộc trạng thái:

| Account state | Password đúng | Kết quả |
|---|---|---|
| Active, không yêu cầu MFA | Match | Có thể cấp session đầy đủ |
| Active, MFA bắt buộc | Match | Chỉ cấp pre-auth/challenge hạn chế |
| Disabled | Match | Từ chối full authentication |
| Reset required | Match | Chuyển sang luồng đặt lại mật khẩu |
| Security hold | Match | Áp dụng deny/review theo policy |
| Credential version stale | Match với record cũ | Yêu cầu xác minh lại hoặc từ chối |

Test cần xác nhận API không coi kết quả KDF true là quyền tự động cấp session. MFA, account state và session security epoch vẫn phải được kiểm tra.

## 15. Test sau password change

Một cách xác nhận verify đúng sau khi thay mật khẩu:

~~~text
1. Account ban đầu lưu hash(P_old).
2. Người dùng xác minh P_old và đổi sang P_new.
3. Hệ thống hash P_new bằng salt mới và commit.
4. Login bằng P_new -> verify true.
5. Login bằng P_old -> verify false.
~~~

Nếu database commit thất bại, credential cũ phải còn nguyên. Nếu hai yêu cầu đổi mật khẩu chạy đồng thời, cập nhật phải dùng transaction/CAS để không ghi đè thay đổi mới hơn.

Test không nên chỉ gọi service đổi password rồi kiểm tra biến trả về. Hãy đọc lại credential từ store và đi qua login service.

## 16. Test sau rehash

Khi người dùng nhập password đúng và record cần nâng cấp:

1. Verifier xác nhận password bằng metadata legacy.
2. Service đánh giá record cần rehash.
3. Tạo encoded hash mới từ password vừa verify với salt mới và policy hiện hành.
4. Cập nhật bằng CAS theo credential version đã đọc.
5. Đọc lại record và verify password lần nữa.

Kết quả mong đợi:

~~~text
Verify(password, oldRecord) == true
Rehash commits with fresh salt
Verify(password, newRecord) == true
Verify(wrongPassword, newRecord) == false
~~~

Nếu rehash chạy đồng thời với password reset, CAS phải ngăn hash từ password cũ ghi đè credential mới. Rehash lỗi không được ghi nhận thành password mismatch.

## 17. Test timing-safe behavior đúng phạm vi

Functional test có thể xác nhận code gọi API verify/compare an toàn của thư viện và xử lý kết quả đúng. Nó **không chứng minh constant-time** bằng cách đo vài lần rồi so sánh thời gian.

Độ trễ thực tế chịu ảnh hưởng bởi CPU, scheduler, cache, GC, mạng và tải hệ thống. Timing analysis cần phương pháp thống kê và môi trường kiểm soát riêng.

Yêu cầu functional/code review:

- Dùng API verify của thư viện Argon2/bcrypt.
- Với scrypt/PBKDF2 tự derive, dùng constant-time compare được nền tảng cung cấp.
- Không tự viết vòng lặp so sánh dừng sớm.
- Không log digest hoặc candidate password để debug.
- Không dùng elapsed-time assertion cứng trong functional CI thông thường.

## 18. Phân biệt mismatch với lỗi hạ tầng

Password đúng có thể không được verify nếu dependency lỗi. Không được quy mọi exception thành “password sai”.

| Tình huống | Phân loại nội bộ | Hành vi |
|---|---|---|
| Candidate không khớp | Password mismatch | Từ chối đăng nhập |
| Encoded hash malformed | Credential data error | Không cấp session, alert phù hợp |
| Algorithm không hỗ trợ | Compatibility/configuration error | Không fallback yếu |
| Database unavailable | Infrastructure error | Không cấp session, cho retry theo policy |
| KMS/pepper unavailable | Key dependency error | Không bỏ pepper |
| KDF worker hết capacity | Capacity error | Từ chối/thử lại an toàn |
| Account disabled | Account policy denial | Không cấp full session |
| MFA chưa hoàn tất | Step-up pending | Chỉ cấp challenge có scope hạn chế |

Public response có thể chung để chống account enumeration. Internal telemetry vẫn phải phân loại rõ để support không hướng người dùng đổi password khi nguyên nhân là DB/KMS outage.

## 19. Ví dụ pytest với Argon2id

Ví dụ sau dùng argon2-cffi và password giả. Cần khóa phiên bản thư viện trong môi trường test; cost dưới đây **chỉ minh họa**, phải benchmark và phê duyệt riêng trước khi dùng production.

~~~python
import pytest
from argon2 import PasswordHasher, Type, exceptions


@pytest.fixture
def hasher():
    return PasswordHasher(
        type=Type.ID,
        time_cost=3,
        memory_cost=65536,  # KiB; illustrative only
        parallelism=1,
        hash_len=32,
        salt_len=16,
    )


def test_correct_password_verifies(hasher):
    password = "Synthetic-Password-42!"
    encoded_hash = hasher.hash(password)

    assert hasher.verify(encoded_hash, password) is True


def test_wrong_password_does_not_verify(hasher):
    encoded_hash = hasher.hash("Synthetic-Password-42!")

    with pytest.raises(exceptions.VerifyMismatchError):
        hasher.verify(encoded_hash, "Wrong-Synthetic-Password")


def test_each_hash_uses_a_fresh_salt(hasher):
    password = "Synthetic-Password-42!"
    first_hash = hasher.hash(password)
    second_hash = hasher.hash(password)

    assert first_hash != second_hash
    assert hasher.verify(first_hash, password)
    assert hasher.verify(second_hash, password)


def test_malformed_encoded_hash_is_rejected(hasher):
    with pytest.raises(exceptions.InvalidHashError):
        hasher.verify("not-a-valid-hash", "Synthetic-Password")
~~~

Các test trên chứng minh API Argon2id tạo hash, verify password đúng/sai, sinh salt mới và từ chối format hỏng. Chúng **không chứng minh** database persistence, API login, MFA, CAS, distributed rate limit, backup restore hoặc cost production phù hợp.

## 20. Contract test cho adapter KDF

Nếu ứng dụng hỗ trợ nhiều thuật toán, định nghĩa contract chung:

~~~text
Verifier.verify(storedRecord, candidatePassword)
  -> MATCH | MISMATCH | INVALID_RECORD | UNSUPPORTED | DEPENDENCY_ERROR
~~~

Với mỗi adapter được hỗ trợ:

1. Tạo record từ password tổng hợp.
2. Xác nhận metadata algorithm/cost nằm trong policy.
3. Verify cùng password phải MATCH.
4. Verify password khác phải MISMATCH.
5. Làm hỏng từng trường metadata phải trả INVALID_RECORD.
6. Thay algorithm bằng giá trị không allowlist phải trả UNSUPPORTED.
7. Dependency lỗi phải trả DEPENDENCY_ERROR, không bị đổi thành MISMATCH.

Contract test giúp mọi adapter có hành vi nhất quán mà vẫn dùng API KDF riêng của thư viện.

## 21. Test không lưu hoặc lộ password trong quá trình verify

Một password đúng đi qua nhiều thành phần: API, middleware, verifier, tracing và logging. Test cần xác nhận candidate không bị ghi lại.

Có thể gửi một marker giả làm password, capture log ở môi trường test rồi xác nhận marker không xuất hiện trong:

- Application logs.
- Error messages/stack context.
- Trace attributes và span names.
- Metrics labels.
- Audit event.
- Database credential table.

Không đưa password hash đầy đủ, pepper, reset token, OTP hoặc session token vào log. Chỉ ghi outcome, error code và metadata không nhạy cảm cần cho vận hành.

## 22. Bộ test nghiệm thu

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| V01 | Verify password đúng với Argon2id record | MATCH |
| V02 | Verify password sai | MISMATCH |
| V03 | Verify hash được đọc lại từ DB | MATCH |
| V04 | Hai lần hash cùng password | Salt riêng; cả hai record đều verify |
| V05 | So sánh hash output thay vì verify | Test phát hiện assertion sai cách |
| V06 | Verify bcrypt record hợp lệ | MATCH theo prefix/cost |
| V07 | Verify scrypt record hợp lệ | MATCH theo N/r/p/dkLen |
| V08 | Verify PBKDF2 record hợp lệ | MATCH theo PRF/iterations |
| V09 | Verify legacy record | Dùng đúng metadata cũ |
| V10 | Verify hash malformed | INVALID_RECORD, không crash |
| V11 | Algorithm không hỗ trợ | UNSUPPORTED, không fallback yếu |
| V12 | Cost vượt bounds | Reject trước KDF |
| V13 | Salt/digest sai format | Reject |
| V14 | Unicode NFC | Match theo encoding policy |
| V15 | Unicode NFD | Hành vi theo policy đã lưu |
| V16 | Emoji/non-BMP | Byte handling đúng |
| V17 | Khoảng trắng đầu/cuối | Không trim ngoài policy |
| V18 | Bcrypt input trên 72 byte | Hành vi theo library/application policy |
| V19 | Password đúng, account active | Được đi tiếp theo auth policy |
| V20 | Password đúng, account disabled | Không cấp full session |
| V21 | Password đúng, MFA pending | Chỉ có restricted challenge |
| V22 | Password đúng, reset-required | Chuyển sang reset flow |
| V23 | Password đúng sau password change | MATCH với hash mới |
| V24 | Password cũ sau change | MISMATCH |
| V25 | Password đúng sau rehash | MATCH với record mới |
| V26 | Rehash đồng thời với reset | CAS không ghi đè credential mới |
| V27 | Node A tạo, node B verify | MATCH |
| V28 | DB unavailable | DEPENDENCY_ERROR, không cấp session |
| V29 | KMS/pepper unavailable | Không bypass pepper |
| V30 | KDF capacity hết | Capacity error, không tăng mismatch counter |
| V31 | Marker password trong logs | Không xuất hiện |
| V32 | Timing check đơn giản | Không được dùng làm bằng chứng constant-time |
| V33 | Record cost legacy hợp lệ | Verify theo stored parameters |
| V34 | Record thiếu encoding policy bắt buộc | Không tự đoán hoặc normalize tùy tiện |

Các ca trên là baseline. Bổ sung fixture cho từng phiên bản thư viện, schema, encoding policy và loại credential thực tế của hệ thống.

## 23. Checklist triển khai test verify đúng mật khẩu

- [ ] Test tạo credential bằng password tổng hợp.
- [ ] Test đọc encoded hash từ database rồi mới verify.
- [ ] Password đúng trả MATCH; password sai trả MISMATCH.
- [ ] Không so sánh hai kết quả hash mới để quyết định password đúng.
- [ ] Salt được sinh mới; test không ép salt production cố định.
- [ ] Verifier dùng algorithm, salt, cost và encoding policy đã lưu.
- [ ] Có test Argon2id/bcrypt/scrypt/PBKDF2 theo thuật toán được hỗ trợ.
- [ ] Có test legacy record và cross-version/cross-node.
- [ ] Có test Unicode, whitespace và byte boundary.
- [ ] Bcrypt input dài hơn 72 byte có behavior rõ theo implementation.
- [ ] Metadata cost được validate trước KDF.
- [ ] Malformed/unsupported record không fallback sang hash nhanh.
- [ ] Account disabled/reset-required không được cấp full session dù password đúng.
- [ ] MFA pending chỉ nhận restricted challenge.
- [ ] DB/KMS/KDF capacity failure không bị phân loại nhầm là password sai.
- [ ] Rehash chỉ xảy ra sau verify thành công và không ghi đè credential mới.
- [ ] Không lưu plaintext password hoặc đưa nó vào log/trace/metrics.
- [ ] Functional test không tuyên bố chứng minh constant-time hoặc cost đủ mạnh.
- [ ] Performance/security testing được thực hiện ở pipeline phù hợp.
- [ ] Test fixture và secret test tách biệt hoàn toàn với production.

## 24. Kết luận

Test verify đúng mật khẩu phải chứng minh rằng **candidate password được xác minh thành công với encoded hash đã lưu**, qua đúng thuật toán, salt, work factor và encoding policy. Test phải đi qua dữ liệu persistence để phát hiện lỗi mapping/schema, và nên có cả unit test cho KDF adapter lẫn integration/API test cho luồng đăng nhập.

Các lỗi quan trọng thường đến từ việc so sánh hai lần hash có salt khác nhau, bỏ qua metadata cũ, xử lý Unicode không nhất quán, đọc record sai, nhầm lỗi hạ tầng với password mismatch hoặc cấp session trước khi kiểm tra MFA/account state. Một bộ test tốt cũng phải xác nhận password sai bị từ chối và không có secret bị ghi ra log.

**Kết luận:** Hãy kiểm tra password đúng bằng **API verify của thư viện KDF với chính record đã lưu**, không bằng cách tạo hash mới rồi so chuỗi. Kết hợp fixture tổng hợp, test persistence, cross-node compatibility và các đường lỗi sẽ giúp xác nhận người dùng hợp lệ đăng nhập được mà không làm yếu các bảo đảm bảo mật của password hashing.
