# API tạo hash: chọn thư viện và tạo password hash đúng cách

Khi xây dựng chức năng đăng ký, đổi mật khẩu hoặc đặt lại mật khẩu, lập trình viên cần gọi một **API tạo password hash** (*password hashing API*) để biến mật khẩu người dùng thành bản ghi có thể dùng để xác minh về sau. Điểm quan trọng nhất không phải viết được một hàm tên `hashPassword()`, mà là **chọn đúng loại API, cấu hình thuật toán và chi phí tính toán, tạo salt ngẫu nhiên mới, lưu đủ metadata và tránh để lộ mật khẩu trong quá trình xử lý**.

Không nên dùng một hàm hash nhanh như `SHA256(password)` chỉ vì ngôn ngữ đã có sẵn API. Các password KDF như **Argon2id, bcrypt, scrypt và PBKDF2-HMAC** được thiết kế hoặc cấu hình để mỗi lần thử mật khẩu tốn tài nguyên, giúp giảm tốc độ **dò đoán ngoại tuyến** khi cơ sở dữ liệu password hash bị lộ. **Salt ngẫu nhiên riêng cho từng lần tạo hash** làm cho việc dùng lại kết quả tính trước giữa các bản ghi kém hiệu quả.

Bài thuộc chương **Thư viện và API** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module hướng tới việc hiểu cách lưu và xác minh mật khẩu an toàn, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id/bcrypt/scrypt/PBKDF2, thực hành salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Trọng tâm của bài này là **API tạo hash** và các hợp đồng kỹ thuật mà ứng dụng phải thực hiện xung quanh API ấy.

**Nguyên tắc thực hành:** ưu tiên **thư viện password hashing cấp cao đã được kiểm chứng**, có API `hash`/`verify`, tự sinh salt an toàn và xuất ra chuỗi hash chứa metadata. Chỉ dùng KDF mức thấp khi cần vì yêu cầu môi trường và khi nhóm hiểu rõ trách nhiệm tự quản lý salt, tham số, định dạng và so sánh an toàn.

## 1. “Tạo hash” cho mật khẩu khác “băm dữ liệu” thông thường

Một hàm hash mật mã thông thường như SHA-256 rất hữu ích cho nhiều bài toán khác, nhưng tính **quá nhanh** để trực tiếp bảo vệ mật khẩu do con người chọn. Nếu đối thủ sao chép được `SHA256(password)`, họ có thể thử các mật khẩu phổ biến với tốc độ cao bằng phần cứng của mình.

Password KDF cần một hợp đồng khác:

~~~text
register / change / reset:
    candidatePassword
         |
         v
    Chuẩn hóa/encoding theo policy đã định
         |
         v
    passwordHasher.hash(passwordBytes, currentPolicy)
         |
         +--> sinh salt CSPRNG mới
         +--> thực hiện password KDF với work factor
         +--> mã hóa thuật toán, version, cost, salt, digest
         |
         v
    storedEncodedPasswordHash

login:
    passwordHasher.verify(storedEncodedPasswordHash, candidatePassword)
         |
         +--> đọc salt và cost CŨ từ record
         +--> tính và so kết quả theo thư viện
         |
         v
    true / false
~~~

**API tạo hash không phải API xác minh.** Mỗi lần tạo hash mới, thư viện phải sinh một salt mới. Trong lần xác minh, server **phải sử dụng salt của hash đã lưu**. Nếu gọi `hash(candidatePassword)` lần nữa với salt mới rồi so hai chuỗi hash, mật khẩu đúng thường bị từ chối.

| Nhu cầu | API phù hợp | Không nên làm |
|---|---|---|
| Tạo credential lần đầu | `passwordHasher.hash(newPassword)` | `sha256(newPassword)` |
| Xác minh đăng nhập | `passwordHasher.verify(storedHash, candidate)` | `hash(candidate) == storedHash` với salt tự sinh mới |
| Đổi mật khẩu | Verify cũ, hash mật khẩu **mới** với salt mới | Lấy salt cũ rồi tái sử dụng một cách tùy tiện |
| Reset mật khẩu | Xác minh quyền reset, tạo hash mới với salt mới | Lưu reset token làm mật khẩu vĩnh viễn |
| Nâng cấp tham số hash | Verify thành công rồi hash lại từ plaintext hợp lệ | Băm chuỗi hash cũ như thể đó là plaintext |
| So sánh đầu ra KDF mức thấp | Primitive so sánh timing-safe | So sánh byte bằng vòng lặp tự viết, dừng ở byte khác đầu tiên |

## 2. Ba tầng API dễ bị nhầm lẫn

### 2.1. API hash nhanh

Ví dụ: `crypto.createHash('sha256')`, `hashlib.sha256(...)`, `MessageDigest.getInstance("SHA-256")`.

Các API này **không tự tạo salt và work factor dành cho mật khẩu**. Chúng vẫn có ứng dụng hợp pháp trong kiểm tra toàn vẹn hoặc trong các giao thức khác, nhưng **không được dùng trực tiếp làm nơi lưu password của người dùng**.

### 2.2. API password KDF mức thấp

Ví dụ: `hashlib.scrypt`, `hashlib.pbkdf2_hmac`, `crypto.scrypt`, `crypto.pbkdf2`.

Các API này thực hiện thuật toán KDF nhưng **thường yêu cầu caller tự cung cấp** salt, các tham số chi phí và quy ước lưu trữ. Lập trình viên còn phải thiết kế định dạng record, parse an toàn, kiểm tra giới hạn cost và so digest bằng primitive thích hợp.

### 2.3. API password hasher cấp cao

Ví dụ: `argon2.PasswordHasher` trong Python `argon2-cffi`, `argon2.hash` trong Node.js `argon2`, hoặc API `bcrypt.hash`/`bcrypt.compare` của một thư viện tương thích.

Các API này thường có những trách nhiệm đã được bao gói:

- Sinh salt ngẫu nhiên bằng nguồn phù hợp.
- Thực hiện thuật toán với tham số cấu hình.
- Xuất ra hash tự mô tả hoặc định dạng đã được chuẩn hóa.
- Verify hash đã lưu và dùng đúng salt/chi phí nằm trong record.
- Có thể hỗ trợ kiểm tra hash cũ có cần rehash theo policy hiện hành không.

**Không phải mọi API có tên `hash` đều là password hashing API.** Phải xem hợp đồng thư viện, loại thuật toán, cách salt được tạo và dữ liệu cần lưu, không quyết định dựa trên tên hàm.

## 3. Hợp đồng đầu vào và đầu ra của API tạo hash

Một lớp `PasswordCredentialService` có thể có giao diện khái niệm:

~~~text
hashNewPassword(
    newPassword,
    approvedPolicy
) -> EncodedPasswordHash

verifyPassword(
    candidatePassword,
    storedEncodedHash,
    storedEncodingPolicy
) -> true / false

needsRehash(
    storedEncodedHash,
    approvedPolicy
) -> true / false
~~~

**Đầu vào** gồm:

- Mật khẩu do người dùng vừa đặt, trong phạm vi xử lý bảo mật.
- Chính sách encoding/Unicode có phiên bản, áp dụng thống nhất.
- Chính sách thuật toán và work factor do **server phê duyệt**.
- Salt CSPRNG mới, thường **do thư viện cấp cao tự tạo**.
- Nếu có pepper, cách tích hợp và phiên bản pepper do chính sách riêng quy định.

**Đầu ra** không nên chỉ là một chuỗi hex digest thiếu metadata. Nó cần cho hệ thống biết cách verify bản ghi trong tương lai:

~~~text
algorithm      = "argon2id"
algorithm_ver  = "... theo định dạng KDF ..."
parameters     = { memoryCost, timeCost, parallelism }
salt           = random bytes, encoded for storage
digest         = derived password hash bytes
encodingPolicy = "utf8_policy_v1"
~~~

Không phải thuật toán nào cũng dùng đúng các trường `memoryCost`, `timeCost` hoặc `parallelism`. Những tên trường trên minh họa ý tưởng lưu **metadata cần thiết cho đúng thuật toán**; với PBKDF2 sẽ là PRF/iterations/derived-key length, còn bcrypt chủ yếu có cost và salt trong định dạng riêng.

**Đầu ra không chứa plaintext password.** Salt và work factor không cần giữ bí mật; pepper nếu dùng thì **không được** đưa vào record database hoặc trả về client.

## 4. Ưu tiên chuỗi hash tự mô tả

Định dạng tự mô tả giúp tránh tình trạng hệ thống quên những tham số đã dùng để tạo hash. Với Argon2id, một chuỗi dạng PHC minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
~~~

Đây là **định dạng sơ đồ**, không phải password hash hợp lệ để đem đi verify. Nó cho thấy tên thuật toán, version, memory cost, time cost, parallelism, salt và digest cùng nằm trong một record.

Với bcrypt, chuỗi mã hóa thường thể hiện phiên bản, cost, salt và digest:

~~~text
$2b$12$<salt-and-hash-encoded>
~~~

Một số thư viện cũng có định dạng riêng cho scrypt hoặc PBKDF2. Nếu không có format cấp cao, có thể lưu record có schema version rõ:

~~~json
{
  "schemaVersion": 1,
  "algorithm": "scrypt",
  "n": 16384,
  "r": 8,
  "p": 1,
  "dkLen": 32,
  "salt": "<base64url-random-salt>",
  "digest": "<base64url-derived-key>",
  "passwordEncodingPolicy": "utf8_raw_v1"
}
~~~

Các số trong ví dụ chỉ minh họa schema, **không phải lựa chọn cost được khuyến nghị cố định**. Khi lưu, nên dùng một format thống nhất với kiểu dữ liệu ràng buộc, chính sách giới hạn giá trị và migration schema; không nối tham số bằng dấu phẩy rồi tự parse thiếu kiểm soát.

### Vì sao không được lưu mỗi digest?

Nếu database chỉ có:

~~~text
password_hash = "4fbb..."
~~~

thì về sau không biết digest được tạo bởi SHA-256, PBKDF2-HMAC với bao nhiêu iterations, hay một thuật toán khác; salt có thể bị mất; việc tăng cost trở nên phức tạp. **Lưu đầy đủ metadata ngay từ đầu là điều kiện để verify và nâng cấp an toàn**.

## 5. Salt: ai tạo, tạo lúc nào và lưu ở đâu?

**Salt** là giá trị ngẫu nhiên được kết hợp vào mỗi phép tạo password hash. Trong triển khai thường gặp, salt cỡ **16 byte (128 bit)** sinh từ **CSPRNG** là một lựa chọn phổ biến; phải tuân thủ yêu cầu cụ thể của thuật toán/thư viện và chính sách ứng dụng.

| Hành vi | Đúng/sai | Giải thích |
|---|---|---|
| Để `argon2.hash(password)` hoặc `PasswordHasher.hash(password)` tự sinh salt | **Đúng** | API cấp cao tự lo salt và mã hóa record |
| Với PBKDF2/scrypt mức thấp, gọi CSPRNG cho **mỗi hash mới** | **Đúng** | Caller chịu trách nhiệm cấp salt |
| Lưu salt cùng password hash | **Đúng** | Salt công khai, verifier cần nó khi xác minh |
| Sinh salt khi **verify**, rồi hash lại để so chuỗi | **Sai** | Salt mới tạo kết quả khác ngay cả với mật khẩu đúng |
| Dùng email, account ID hoặc timestamp làm salt | **Sai** | Dễ dự đoán, thiếu tính ngẫu nhiên riêng cho mỗi hash |
| Dùng chung một salt cho toàn bộ database | **Sai** | Cho phép tái sử dụng phép tính giữa nhiều bản ghi |
| Tái sử dụng salt khi đổi mật khẩu hoặc rehash | **Không nên** | Mỗi lần tạo bản ghi mới cần salt ngẫu nhiên mới |
| Giữ salt kín như password hoặc pepper | **Không cần** | Nhầm vai trò salt với khóa bí mật |

Với CSPRNG 128 bit lấy mẫu độc lập, xác suất trùng giữa những salt được tạo ngẫu nhiên rất nhỏ; không cần quét toàn bộ database để tìm salt trùng ở mỗi lần đăng ký.

**Salt không tăng độ ngẫu nhiên vốn có của mật khẩu.** Một mật khẩu quá phổ biến vẫn có thể bị đoán; salt giúp tách phép tính giữa các bản ghi, còn work factor quyết định chi phí cho từng phép thử.

## 6. So sánh API Argon2id, bcrypt, scrypt và PBKDF2-HMAC

| Thuật toán | API tạo hash thường dùng | Ai sinh salt? | Metadata quan trọng | Lưu ý chính |
|---|---|---|---|---|
| **Argon2id** | `PasswordHasher.hash` / `argon2.hash` | Thư viện cấp cao thường tự sinh | `m`, `t`, `p`, version, salt, digest | Memory-hard; giới hạn RAM và concurrency |
| **bcrypt** | `bcrypt.hash(password, cost)` | Thư viện cấp cao thường tự sinh | Prefix/version, cost, salt, digest | Nhiều bản triển khai chỉ xử lý 72 **byte** đầu vào |
| **scrypt** | `hashlib.scrypt`, `crypto.scrypt` | Caller thường cấp salt cho API mức thấp | `N/n`, `r`, `p`, salt, `dkLen` | Memory-hard; chú ý memory limit và chi phí CPU |
| **PBKDF2-HMAC** | `hashlib.pbkdf2_hmac`, `crypto.pbkdf2` | Caller thường cấp salt | PRF, iterations, salt, `dkLen` | Chủ yếu tốn CPU; iterations phải được hiệu chuẩn |

**Argon2id** thường là lựa chọn được ưu tiên trong thiết kế password hashing mới khi thư viện/hạ tầng đáp ứng yêu cầu; **bcrypt, scrypt và PBKDF2-HMAC** có vai trò hợp lệ trong các hệ thống, ràng buộc tương thích và môi trường tuân thủ khác nhau. Việc lựa chọn còn phụ thuộc chính sách bảo mật, yêu cầu nền tảng, khả năng vận hành và thiết bị thực tế.

Không thể so sánh trực tiếp `bcrypt cost = 12` với `Argon2id t = 3` rồi nói chúng tương đương. Các work factor đó có ý nghĩa khác nhau, dùng tài nguyên khác nhau và phải được **benchmark, xem xét bởi người phụ trách an toàn thông tin**.

## 7. Ví dụ Python: API cấp cao với argon2-cffi

Gói Python `argon2-cffi` cung cấp `PasswordHasher`, có thể tạo chuỗi Argon2id tự mô tả. Ví dụ bên dưới tập trung vào API tạo hash, verify và xác định cần rehash. Các tham số chỉ là **minh họa để học**, không được tự coi là cấu hình production cho mọi môi trường.

~~~python
from argon2 import PasswordHasher, Type, exceptions

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,   # Đơn vị KiB: ~64 MiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def create_password_hash(new_password: str) -> str:
    # Mỗi lần gọi hash, thư viện tạo salt ngẫu nhiên MỚI.
    return hasher.hash(new_password)


def verify_password(encoded_hash: str, candidate: str) -> bool:
    try:
        return hasher.verify(encoded_hash, candidate)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        # Trong service thật: báo lỗi dữ liệu/hạ tầng cho vận hành,
        # trả lỗi chung cho client, không làm lộ encoded hash.
        return False


def should_upgrade_hash(encoded_hash: str) -> bool:
    return hasher.check_needs_rehash(encoded_hash)


def example():
    password = "correct horse battery staple -- DEMO"
    stored_hash = create_password_hash(password)

    assert verify_password(stored_hash, password)
    assert not verify_password(stored_hash, "not-the-password")

    # Cùng plaintext vẫn thường tạo hash khác nhau do salt mới.
    another_hash = create_password_hash(password)
    assert another_hash != stored_hash
    assert verify_password(another_hash, password)
~~~

Vì salt là ngẫu nhiên, việc `another_hash != stored_hash` là kỳ vọng thực tế với salt đủ lớn, **không phải định lý rằng trùng salt có xác suất bằng 0**. Trong unit test ổn định, nên kiểm tra định dạng record, salt có độ dài đúng và verify hợp lệ; không phụ thuộc một chuỗi hash cố định khi mỗi lần gọi sinh salt mới.

### Lưu ý khi dùng PasswordHasher

- **Không lưu plaintext** trong database, log, queue hoặc test snapshot.
- Kiểm tra input type, kích thước byte, Unicode và giới hạn request **trước** phép KDF tốn tài nguyên.
- Hash là công việc nặng: giới hạn số lượng thao tác đồng thời, cả với đăng ký/reset.
- Đọc hash cũ với thuật toán/định dạng được cho phép; không tin cost hoặc algorithm không giới hạn từ dữ liệu chưa xác thực.
- `check_needs_rehash` **chỉ báo khác biệt tham số**, không tự cập nhật database; cần xác minh đúng và cập nhật có điều kiện.
- Khi thay policy sau deployment, benchmark và kiểm tra bản ghi cũ vẫn verify được.

**Phạm vi ví dụ:** đây chưa phải endpoint đăng ký/đổi mật khẩu. Thiết kế thật còn cần TLS, xác thực quyền, rate limiting, lưu trữ nguyên tử, MFA và chính sách xử lý lỗi.

## 8. Ví dụ Node.js: API cấp cao với argon2

Trong Node.js, gói `argon2` cung cấp API Promise để tạo và xác minh hash. Một ứng dụng có thể đóng gói việc này trong service thay vì gọi trực tiếp từ từng controller.

~~~javascript
import argon2 from 'argon2';

const CURRENT_HASH_OPTIONS = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 65536, // KiB, minh họa: ~64 MiB
  timeCost: 3,
  parallelism: 1,
  hashLength: 32,
});

export async function createPasswordHash(password) {
  // Thư viện tạo salt mới; KHÔNG truyền salt cố định.
  // Controller phải kiểm tra input và giới hạn tải trước đó.
  return argon2.hash(password, CURRENT_HASH_OPTIONS);
}

export async function verifyPassword(storedHash, candidatePassword) {
  // Metadata của storedHash phải qua validation/allowlist,
  // nhất là khi hỗ trợ nhiều thuật toán và tham số legacy.
  try {
    return await argon2.verify(storedHash, candidatePassword);
  } catch (error) {
    // Tách lỗi hạ tầng/định dạng để theo dõi nội bộ.
    // Không trả storedHash hoặc password cho client/log.
    return false;
  }
}

export async function demo() {
  const examplePassword = 'demo-only--long-and-unique';
  const storedHash = await createPasswordHash(examplePassword);
  const valid = await verifyPassword(storedHash, examplePassword);
  if (!valid) throw new Error('Unexpected verification failure');
}
~~~

**Đoạn mã chỉ minh họa hợp đồng thư viện.** Không nên xem cấu hình `memoryCost=65536, timeCost=3` là đúng cho mọi hệ thống. Hãy đo CPU, RAM, latency và mức chịu tải trên hạ tầng cụ thể; bảo đảm các phiên bản thư viện thật được sử dụng hỗ trợ đúng các tùy chọn và dạng dữ liệu đầu vào.

Trong ứng dụng Node.js, phép tạo hash tốn CPU/RAM không nên chạy không giới hạn khi có nhiều Promise cùng được tạo. Một **KDF semaphore/work queue hữu hạn** giúp chặn cạn tài nguyên; request quá tải cần được từ chối hoặc xử lý trong giới hạn rõ, không lưu mật khẩu plaintext vào queue bền vững.

## 9. Ví dụ bcrypt: một API đơn giản nhưng có giới hạn byte

Với thư viện `bcrypt` trong Node.js, một luồng điển hình là:

~~~javascript
import bcrypt from 'bcrypt';

// Giá trị cost ở đây chỉ minh họa, phải được benchmark.
const approvedBcryptCost = 12;

async function createBcryptPasswordHash(newPassword) {
  const bytes = Buffer.byteLength(newPassword, 'utf8');
  if (bytes > 72) {
    throw new Error('Password exceeds this bcrypt policy');
  }

  // bcrypt.hash sinh salt mới và mã hóa cost vào chuỗi.
  return bcrypt.hash(newPassword, approvedBcryptCost);
}

async function verifyBcryptPassword(encodedHash, candidate) {
  // Verify bằng salt/cost của hash đã lưu.
  return bcrypt.compare(candidate, encodedHash);
}
~~~

Giới hạn **72 byte** liên quan đến nhiều triển khai bcrypt truyền thống, **không phải 72 ký tự Unicode**. Một emoji có thể chiếm bốn byte trong UTF-8; dùng `newPassword.length` của JavaScript không kiểm tra đúng số byte. Một số thư viện hoặc wrapper có cách xử lý khác, nên phải kiểm tra tài liệu và hành vi của **phiên bản đang chạy**.

Nếu hệ thống đã có bản ghi bcrypt từ nhiều năm trước với hành vi cắt byte, việc thêm check 72 byte ngay ở **verify** có thể khiến người dùng nhập mật khẩu cũ đúng nhưng dài hơn 72 byte bị khóa. Cần thiết kế tương thích legacy, kiểm thử và kế hoạch đổi/reset mật khẩu phù hợp; không đơn giản áp dụng chính sách tạo hash mới cho mọi bản ghi cũ.

**Không tự động prehash password bằng SHA-256 rồi đưa cho bcrypt** nếu chưa có giao thức đã được thẩm định và phiên bản hóa. Một wrapper prehash có thể thay đổi byte, tạo rủi ro tương thích hoặc các vấn đề với đầu vào nhị phân. Khi cần hỗ trợ passphrase dài, cân nhắc KDF phù hợp hơn thay vì tự chế chuỗi phép băm.

## 10. Scrypt mức thấp: tự chịu trách nhiệm tạo salt và metadata

Trong Python, `hashlib.scrypt` là một API KDF mức thấp. Nó **không tự sinh salt và không trả về một chuỗi PHC tự mô tả**. Caller phải định nghĩa chính sách cùng schema lưu trữ:

~~~python
import base64
import hashlib
import secrets


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def hash_with_scrypt(new_password: str) -> dict:
    password_bytes = new_password.encode("utf-8")
    salt = secrets.token_bytes(16)  # SALT MỚI từ CSPRNG.

    # Các tham số chỉ để minh họa API; cần benchmark trước khi dùng.
    n, r, p, dklen = 2 ** 14, 8, 1, 32

    derived = hashlib.scrypt(
        password_bytes,
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=dklen,
    )
    return {
        "algorithm": "scrypt",
        "schemaVersion": 1,
        "n": n, "r": r, "p": p, "dkLen": dklen,
        "salt": b64u(salt),
        "digest": b64u(derived),
        "encodingPolicy": "utf8_raw_v1",
    }
~~~

Đây là **một nửa của giao thức**: để verify, ứng dụng phải đọc record, xác thực schema/algorithm/cost/độ dài byte, giải mã salt/digest, tính `hashlib.scrypt` với **tham số đã lưu** và dùng so sánh digest timing-safe như `hmac.compare_digest`.

Những lỗi dễ mắc khi dùng KDF mức thấp:

- Cố định `salt` thành cùng một chuỗi trong source.
- Không lưu `n/r/p/dkLen`, khiến verify sau nâng cấp không còn khớp.
- Cho một bản ghi bị sửa khai `n` cực lớn, khiến server cấp phát RAM ngoài giới hạn.
- Bỏ giới hạn độ dài input, cho mỗi request chưa xác thực chiếm nhiều CPU/RAM.
- Dùng sai base64, cắt bớt byte khi lưu record hoặc nhầm salt/digest.
- So digest bằng phép so sánh tự viết thoát sớm, thay vì primitive an toàn.
- Không version hóa Unicode normalization hoặc byte encoding.

**Scrypt và Argon2id đều có memory hardness**, nhưng tham số cũng như chi phí trên từng hạ tầng không thể xem là tương đương chỉ vì cùng dùng một lượng RAM được cấu hình.

## 11. PBKDF2-HMAC mức thấp: lưu rõ PRF và iterations

`hashlib.pbkdf2_hmac` hoặc API tương đương cần salt CSPRNG và số lần lặp. Ví dụ:

~~~python
import base64
import hashlib
import secrets


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def hash_with_pbkdf2(new_password: str) -> dict:
    salt = secrets.token_bytes(16)

    # Số lần lặp minh họa cách truyền tham số, không phải khuyến nghị
    # cố định; policy tuân thủ/benchmark có thể yêu cầu giá trị khác.
    iterations = 300_000
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        new_password.encode("utf-8"),
        salt,
        iterations,
        dklen=32,
    )
    return {
        "algorithm": "pbkdf2-hmac",
        "schemaVersion": 1,
        "prf": "sha256",
        "iterations": iterations,
        "dkLen": 32,
        "salt": b64u(salt),
        "digest": b64u(digest),
        "encodingPolicy": "utf8_raw_v1",
    }
~~~

**PBKDF2-HMAC-SHA-256 khác với SHA-256 trực tiếp.** PBKDF2 dùng HMAC theo nhiều vòng lặp để tăng chi phí một lần thử; tên `sha256` ở tham số PRF **không** có nghĩa record được lưu là `SHA256(password)`.

Những metadata phải đi cùng record: **PRF, iterations, salt, độ dài đầu ra**, encoding policy và schema version. Khi verify phải dùng tham số **đã lưu**, còn khi tạo hash mới theo chính sách hiện hành mới dùng iterations mới. Không ghi đè iterations trong record cũ mà không có mật khẩu để tính lại digest.

### Vì sao không nên tự thiết kế “SHA256 lặp nhiều lần”?

Một vòng lặp tự viết như:

~~~text
digest = SHA256(password + salt)
repeat N times:
    digest = SHA256(digest)
~~~

không tương đương PBKDF2-HMAC đã được tiêu chuẩn hóa và kiểm chứng. Nó có thể mắc lỗi kết hợp đầu vào, thiếu domain separation, sai encoding hoặc có cấu trúc dễ tối ưu tấn công hơn dự kiến. **Dùng API PBKDF2-HMAC chuẩn, không tự xây KDF.**

## 12. So sánh đầu ra từ KDF mức thấp một cách an toàn

Ở API cấp cao, `verify` của thư viện nên là cách so sánh chính. Khi tự dùng KDF mức thấp, ứng dụng cần so sánh **các digest đã dẫn xuất** sau khi kiểm tra tham số.

~~~python
import hashlib
import hmac


def verify_pbkdf2_record(candidate: str, record: dict) -> bool:
    # validate_record() phải kiểm tra:
    # - algorithm/schema/PRF được cho phép,
    # - iterations và dkLen nằm trong giới hạn,
    # - salt/digest giải mã đúng và độ dài hợp lệ,
    # - encoding policy thuộc danh sách hỗ trợ.
    validated = validate_record(record)  # Hàm minh họa, chưa triển khai.

    derived = hashlib.pbkdf2_hmac(
        validated.prf,
        candidate.encode("utf-8"),
        validated.salt_bytes,
        validated.iterations,
        dklen=validated.dk_len,
    )
    return hmac.compare_digest(derived, validated.digest_bytes)
~~~

Đoạn này là **mã giả gần Python**: `validate_record` chưa được triển khai cố ý, vì một hàm production phải quyết định rõ schema, PRF allowlist, giới hạn cost và cơ chế báo lỗi. Không nên bỏ `validate_record` để chạy trực tiếp các tham số chưa tin cậy.

**Timing-safe comparison không khiến cả endpoint đăng nhập trở thành constant-time.** Khác biệt giữa tài khoản tồn tại/không tồn tại, cost hash cũ/mới, truy vấn database, nhánh logic và rate limit vẫn có thể gây lộ thông tin; cần phân tích toàn hệ thống.

## 13. Unicode, độ dài và byte đầu vào

Password KDF cuối cùng làm việc với byte. Nếu hệ thống có mật khẩu Unicode, cùng một chuỗi trông giống nhau có thể được biểu diễn bằng code point khác và mã hóa thành byte khác, ví dụ `é` dạng dựng sẵn so với `e` + dấu kết hợp.

Chính sách nên xác định:

1. **Input password có bị Unicode-normalize không**, nếu có thì theo NFC/NFKC hay quy tắc khác được phê duyệt?
2. **Mã hóa byte** là UTF-8 hay một encoding legacy có phiên bản?
3. Quy tắc có **cấm biến đổi tự động** như trim, lowercase, xóa dấu hoặc ký tự zero-width không?
4. Giới hạn input nào được kiểm tra **trước và sau** normalization?
5. Khi verify hash cũ, có dùng lại **đúng encoding/normalization policy cũ** không?

**Không lấy quy tắc xử lý email áp dụng cho password.** Email/username có thể cần trim hoặc chuẩn hóa định danh; password là bí mật mà việc sửa ký tự có thể làm thay đổi hoàn toàn quyền xác thực.

| Kiểm soát | Ví dụ sai | Cách xử lý |
|---|---|---|
| Khoảng trắng | `password.trim()` tùy tiện | Giữ nguyên theo policy, hoặc từ chối rõ nếu policy cấm |
| Hoa/thường | `password.toLowerCase()` | Không casefold trừ khi có chính sách đặc thù được đánh giá |
| NFC/NFKC | Register dùng NFC, login dùng NFKC | Một policy có version trên backend cho cả create/verify |
| Độ dài bcrypt | Dùng `string.length <= 72` của JS | Kiểm tra **UTF-8 byte** và hành vi thư viện |
| Chuỗi lớn bất thường | Đưa thẳng vào Argon2id mà không giới hạn | Request/byte limit và resource admission trước KDF |
| Legacy encoding | Tất cả record được verify bằng encoding mới | Lưu `encodingPolicyId`, hỗ trợ đúng version |

Khi thay đổi chính sách Unicode, đó có thể là **thay đổi ngữ nghĩa mật khẩu**. Không được âm thầm thay policy cho toàn bộ hash cũ, vì có thể khóa người dùng hoặc chấp nhận những chuỗi trước đây khác nhau.

## 14. Chọn work factor bằng benchmark, không bằng cảm tính

Argon2id, bcrypt, scrypt và PBKDF2-HMAC đều có tham số làm phép tính đắt hơn. Nhưng API tạo hash chạy trên **máy chủ thật**, có giới hạn CPU, RAM, timeout, request concurrency và khả năng chịu bot traffic.

Một quy trình lựa chọn:

1. **Xác định phần cứng** và giới hạn hạ tầng: CPU, memory quota, số instance, ngôn ngữ, runtime, thư viện.
2. **Chọn ứng viên chính sách** từ hướng dẫn bảo mật/tuân thủ đang áp dụng cho tổ chức.
3. **Benchmark `hash` và `verify`** với đầu vào đại diện; đo latency p50/p95/p99, CPU, memory/RSS.
4. **Chạy tải đồng thời** cho login/registration/change/reset, không chỉ một phép hash riêng lẻ.
5. **Giới hạn số tác vụ KDF** và hàng đợi hữu hạn để tránh cạn tài nguyên.
6. **Đánh giá khả năng chịu sự cố** khi email reset gửi diện rộng hoặc bot làm tăng login sai.
7. **Ghi policy version và lịch rà soát**; tham số mới chỉ áp dụng khi tạo hash mới hoặc rehash sau xác minh phù hợp.

### Ví dụ ngân sách RAM Argon2id

Giả sử **chỉ để minh họa**:

- Một phép Argon2id cấu hình `memoryCost = 65_536 KiB` (xấp xỉ 64 MiB).
- Instance cho tối đa **6** phép KDF đồng thời.
- Không tính memory của HTTP parser, heap, cache, worker và hệ điều hành.

Vùng làm việc KDF cấu hình khi chạy đủ sáu suất xấp xỉ:

\[
M_{\text{KDF}} \approx 6 \times 64\,\mathrm{MiB} = 384\,\mathrm{MiB}.
\]

**384 MiB không phải tổng RSS** của tiến trình. Bộ nhớ KDF có thể nằm ở vùng native/external ngoài managed heap, còn overhead và sự tranh chấp băng thông bộ nhớ có thể làm latency tăng. Vì vậy hãy đo số liệu thực, không chỉ suy từ cấu hình.

Một endpoint login sai mật khẩu vẫn có thể tiêu tốn một phép KDF **trước khi tới bước MFA**. MFA, CAPTCHA hay rate limit không thay thế cơ chế **admission control và KDF concurrency limit**.

### Cần tránh điều gì khi quá tải?

- Không tự động đổi sang SHA-256 nhanh để hệ thống “đỡ CPU”.
- Không tự giảm cost của những hash được tạo trong đợt quá tải.
- Không xếp mật khẩu plaintext vào hàng đợi bền vững để hash nhiều giờ sau.
- Không tăng `m/t/p` hoặc `N/r/p` đến mức hệ thống không thể phục vụ người dùng hợp lệ.
- Không để một record bị sửa tùy ý điều khiển KDF dùng bộ nhớ gần như vô hạn ở bước verify.

## 15. Cấu hình hash qua policy của server, không qua client

Một lỗi thiết kế là cho request gửi:

~~~json
{
  "password": "<người dùng nhập>",
  "algorithm": "sha256",
  "cost": 1,
  "salt": "fixed"
}
~~~

rồi server làm đúng theo các trường này. Đối thủ có thể buộc tạo hash rất yếu hoặc không có salt.

**Cách đúng:** client chỉ cung cấp dữ liệu cần đặt mật khẩu qua kênh đã xác thực/quyền reset hợp lệ. Server quyết định:

~~~text
currentPasswordHashPolicy:
    algorithm: Argon2id
    memory/time/parallelism: configured and approved
    salt: randomly generated by password library
    encodingPolicy: configured and versioned
    pepperPolicy: separate if enabled
~~~

Khi verify hash cũ, server đọc thông số từ **bản ghi đáng tin theo schema** và kiểm tra allowlist/giới hạn. Không tin record đã bị sửa thành thuật toán lạ, cost quá lớn, salt sai độ dài hay chuỗi có kích thước bất thường.

**Đừng có “fallback sang thuật toán yếu” khi KDF gặp lỗi.** Nếu Argon2id hoặc KMS/pepper provider không sẵn có, thất bại phải được xử lý an toàn và có quan sát vận hành, thay vì ghi SHA-256 để hoàn tất đăng ký cho nhanh.

## 16. Pepper khi dùng API tạo hash

**Pepper** là một bí mật ở phía máy chủ, khác với salt công khai. Nó có thể tăng khả năng bảo vệ khi **chỉ database hash bị lộ** và pepper được lưu/điều khiển riêng qua secret manager, KMS hoặc HSM theo thiết kế thích hợp.

| Đặc điểm | Salt | Pepper |
|---|---|---|
| Mục tiêu | Tạo sự độc lập giữa các lần hash | Bổ sung bí mật không nằm chung với bản ghi hash |
| Có cần bí mật? | **Không** | **Có** |
| Ai tạo? | CSPRNG mỗi lần hash | Chính sách quản lý khóa/secret của server |
| Có lưu cạnh hash? | Thường **có** | **Không** |
| Có thay cho work factor? | Không | Không |
| Có cần kế hoạch rotation? | Sinh mới khi tạo hash; không cần giữ bí mật | Có, có thể ảnh hưởng khả năng verify và migration |

**Không tự nối `password + pepper` rồi gửi vào bất kỳ API nào mà không đánh giá.** Cách tích hợp pepper phải phù hợp thuật toán, giới hạn input, encoding và giao thức verify; ví dụ một cơ chế pre-hash/post-hash phải được thiết kế sao cho **không vô tình lưu một KDF output không được bảo vệ ở nơi đối thủ có thể thử mật khẩu mà không cần pepper**.

Một API Argon2id cấp cao không tự nhiên hỗ trợ **mọi** kiểu pepper. Khi hệ thống yêu cầu pepper, hãy dùng cách tích hợp được thẩm định và version hóa, xác định rõ:

- Pepper nằm ở đâu và có được trả raw key về heap ứng dụng không?
- Mỗi bản ghi dùng `pepperKeyVersion` nào và cách verify bản ghi cũ?
- Nếu pepper/KMS mất khả dụng, hệ thống có fail closed không?
- Khi cần rotate, có đường rehash từ plaintext đã xác minh đúng hoặc reset an toàn không?
- Khi database và memory dump cùng bị lộ, phạm vi bảo vệ bổ sung còn như thế nào?

Không đưa pepper vào URL, log, database record hoặc câu trả lời API.

## 17. Cách tích hợp API hash vào đăng ký, đổi và reset mật khẩu

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Credential API
    participant Policy as Password Policy
    participant KDF as Password Hashing Library
    participant DB as Credential Store
    participant Sess as Session/Token Manager

    U->>API: Đăng ký, đổi hoặc reset với password mới qua TLS
    API->>API: Kiểm tra quyền thực hiện và giới hạn request
    API->>Policy: Kiểm tra độ dài, Unicode, breached-list
    Policy-->>API: Chấp nhận hoặc từ chối
    API->>KDF: hash(newPassword, approvedServerPolicy)
    Note over KDF: Sinh salt CSPRNG mới, dùng KDF có cost
    KDF-->>API: Encoded hash chứa metadata
    API->>DB: Ghi hash + encoding policy + credential version
    DB-->>API: Commit thành công hoặc conflict
    alt Commit thành công
        API->>Sess: Xử lý phiên và security epoch theo policy
        API-->>U: Xác nhận hoàn tất
    else Conflict hoặc lỗi
        API-->>U: Không báo thành công; xử lý thử lại an toàn
    end
~~~

### Đăng ký

1. Kiểm tra input/định dạng, rate limit, điều kiện tài khoản và chính sách mật khẩu.
2. Hash mật khẩu **một lần khi thực sự cần tạo credential**, với salt mới và cost hiện hành.
3. Lưu encoded hash và version metadata, không lưu plaintext.
4. Tránh giữ transaction database dài trong lúc KDF chạy; xử lý cạnh tranh tài khoản/định danh bằng unique constraint hoặc điều kiện cập nhật phù hợp.
5. Nếu cần xác minh email, thiết kế trạng thái `PENDING`/hạn mức để bot không ép server dùng KDF vô hạn.

### Đổi mật khẩu

1. Xác nhận phiên và **recent reauthentication/MFA** tùy rủi ro.
2. Verify mật khẩu hiện tại bằng **hash và tham số đã lưu**.
3. Kiểm tra mật khẩu mới, tránh dùng lại bí mật cũ khi policy yêu cầu.
4. Hash mật khẩu mới với **salt khác được sinh CSPRNG**, cost hiện hành.
5. Dùng `credential_version`/CAS để không ghi đè nếu có request đổi/reset/rehash khác.
6. Xử lý phiên, refresh token và thông báo thay đổi theo chính sách.

### Đặt lại mật khẩu

1. Kiểm tra quyền reset thông qua **token ngẫu nhiên đủ entropy, TTL, single-use** hoặc cơ chế recovery được phê duyệt.
2. Không cấp full session chỉ vì mở link hoặc có mã reset.
3. Kiểm tra policy mật khẩu mới, hash với salt mới.
4. **Kiểm tra lại token trước commit**, vì token có thể hết hạn trong lúc chạy KDF.
5. Consume token và cập nhật credential trong transaction nguyên tử; nếu thất bại thì rollback.
6. Thu hồi/giới hạn phiên và giữ yêu cầu MFA/recovery theo policy, không tự hủy yếu tố thứ hai.

**Không cần biết mật khẩu hiện tại để đặt lại qua quyền recovery hợp lệ**, nhưng điều đó khiến luồng reset và đặc quyền của support trở thành bề mặt tấn công nhạy cảm. API hash mạnh không cứu được một token reset dự đoán được hoặc quá hạn vẫn được chấp nhận.

## 18. Rehash và nâng cấp thuật toán

Định dạng password hash có thể chứa dữ liệu nhiều thế hệ:

~~~text
user A -> bcrypt cost thấp từ phiên bản ứng dụng cũ
user B -> PBKDF2-HMAC với iterations cũ
user C -> Argon2id m/t/p hiện hành
~~~

Đường nâng cấp thường:

~~~text
function verifyAndMaybeRehash(account, candidatePassword):
    stored = loadCredentialWithVersion(account)
    requireAllowedStoredHashFormatAndCost(stored)

    if not passwordVerifier.verify(stored, candidatePassword):
        return INVALID

    # Những bước MFA/account policy cần thiết phải hoàn tất
    # trước khi sử dụng kết quả xác thực để cấp quyền.
    if not shouldMigrate(stored, currentPolicy):
        return VERIFIED

    newHash = passwordHasher.hash(
        preparePasswordWithApprovedPolicy(candidatePassword)
    )  # Salt CSPRNG mới, chi phí hiện hành.

    updateCredentialIfVersionMatches(
        account,
        expectedVersion = stored.credentialVersion,
        encodedHash = newHash,
        encodingPolicyId = currentEncodingPolicyId
    )
    return VERIFIED
~~~

Mã trên là **mã giả**, chưa thể hiện toàn bộ ràng buộc khi **đổi Unicode/encoding policy**. Nếu thay đổi quy tắc byte, việc rehash có thể thay đổi tập chuỗi được chấp nhận; cần kế hoạch migration riêng. Khi chỉ nâng cost, có thể **giữ nguyên encoding policy cũ** để không thay đổi bí mật ngoài ý muốn.

### Vì sao dùng compare-and-swap (CAS)?

Giả sử request đăng nhập đã verify mật khẩu cũ, chuẩn bị rehash. Trong lúc đó người dùng đổi mật khẩu ở thiết bị khác. Nếu rehash ghi đè vô điều kiện sau yêu cầu đổi, password cũ có thể được **khôi phục** một cách ngoài ý muốn.

Ví dụ update có điều kiện:

~~~sql
UPDATE account_credentials
SET password_hash = :replacement_hash,
    encoding_policy_id = :encoding_policy,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version;
~~~

Nếu số dòng cập nhật bằng 0, bỏ rehash đó vì bản ghi đã đổi; không coi đây là lý do để ghi đè lần nữa hoặc tự suy tài khoản hỏng. **Chỉ rehash từ plaintext vừa được xác minh đúng**, không rehash trực tiếp digest cũ như một mật khẩu.

## 19. Kết hợp với MFA và quản lý phiên

**Password KDF** bảo vệ hash khi database bị lộ; **MFA** kiểm soát quyền đăng nhập online; **session management** xử lý quyền đã được cấp. Ba lớp không thay thế nhau.

Một luồng đăng nhập:

~~~text
Input password
    -> rate limit
    -> passwordHasher.verify(storedHash, candidate)
    -> nếu đúng: tạo trạng thái pre-MFA có scope rất hẹp
    -> verify MFA challenge nếu policy yêu cầu
    -> kiểm tra account/risk/force-reset
    -> chỉ cấp phiên có quyền đầy đủ sau đủ điều kiện
~~~

Không phát hành token truy cập đầy đủ ngay sau bước password rồi chỉ hiển thị màn hình OTP ở client. Nếu MFA service lỗi, không tự động bypass MFA để giảm downtime; cần fail closed hoặc đường phục hồi đã được kiểm soát.

Khi đổi/reset credential do sự cố, **thay password hash không tự thu hồi session/refresh token đã có**. Hệ thống cần chính sách vô hiệu phiên, security epoch hoặc cơ chế tương ứng được các dịch vụ nhận token thực thi thực sự.

## 20. Không làm lộ secret khi gọi API tạo hash

Một password KDF mạnh vẫn có thể đi kèm triển khai ứng dụng không an toàn nếu mật khẩu bị ghi ra các hệ thống khác trước khi hash:

| Vị trí có thể lộ | Sai lầm thường gặp | Kiểm soát cần có |
|---|---|---|
| HTTP log/tracing | Log nguyên request body chứa password | Redact/không thu trường password, raw token, OTP |
| Crash report | Đính kèm request object hoặc heap dump | Giới hạn dữ liệu và quyền artifact chẩn đoán |
| Queue/background job | Gửi plaintext password để hash về sau | Không đưa plaintext vào queue bền vững; giới hạn KDF pool |
| Monitoring | Gắn password, digest hoặc secret làm label | Chỉ dùng metric không nhạy cảm, có cardinality hợp lý |
| Exception handler | In input hoặc đối tượng credential | Trả lỗi chung ra ngoài, log mã lỗi an toàn |
| Client-side analytics | Theo dõi nội dung form password | Chặn thu dữ liệu nhạy cảm, bảo vệ client |
| Source code/config | Hardcode pepper hoặc salt toàn cục | Secret manager/approved key policy, salt CSPRNG |
| Memory artifact | Heap/core dump chứa password/pepper/session token | Quyền debug tối thiểu, encryption và retention |

**Password hashing là một chiều, không phải mã hóa thông thường.** Không lưu mật khẩu dạng ciphertext để rồi giải mã lúc login; điều đó tạo điểm yếu nếu khóa giải mã bị lấy. Nếu cần bảo vệ các secret khác như TOTP seed hoặc API key có thể phải đọc lại, thiết kế quản lý khóa sẽ khác, không nên dùng password hash thay cho mọi loại mã hóa.

### Xóa buffer tạm có đủ không?

Nếu ứng dụng dùng buffer mutable, việc zero buffer sau phép KDF có thể giảm thời gian tồn tại của **bản sao ấy**. Nhưng JavaScript/Python string, HTTP parser và thư viện native có thể vẫn giữ bản sao khác. Không hứa rằng gọi `fill(0)` hoặc GC làm mọi plaintext biến mất khỏi RAM. Bảo vệ heap dump, quyền debug và giảm dữ liệu được sao chép vẫn cần thiết.

## 21. Anti-pattern thường gặp khi dùng API tạo hash

| Anti-pattern | Hậu quả | Thiết kế đúng |
|---|---|---|
| Dùng `SHA256(password)` trực tiếp | Dò đoán offline rất nhanh | Password KDF có salt/cost |
| Tự ghép SHA-256 lặp nhiều lần | Sai giao thức KDF, khó đánh giá | Dùng Argon2id/bcrypt/scrypt/PBKDF2 chuẩn |
| Salt dùng email, timestamp hoặc cố định | Mất salt riêng/ngẫu nhiên | Salt CSPRNG mới cho mỗi hash |
| Tạo hash mới lúc verify | Hash khác salt, người dùng đúng bị từ chối | Dùng `verify(storedHash, candidate)` |
| Lưu mỗi digest, bỏ metadata | Không verify/migrate đúng khi policy thay | Chuỗi hash tự mô tả hoặc schema có version |
| Để client chọn cost/algorithm | Có thể tạo hash yếu hoặc gây DoS | Policy server và allowlist |
| Dùng cùng cost mọi môi trường mà không benchmark | Quá tải hoặc quá yếu trên hạ tầng cụ thể | Đo thực tế và rà soát định kỳ |
| Cho cost trong record tùy ý rất lớn | Có thể gây OOM/DoS lúc verify | Validate cost/định dạng trước KDF |
| Lấy bcrypt “72 ký tự” | Truncation vì giới hạn thực tế theo byte | Kiểm tra UTF-8 bytes và legacy |
| Tự `trim/lowercase` password | Đổi bí mật ngoài ý muốn | Encoding/Unicode policy version |
| Prehash bcrypt tự chế | Có thể lỗi encoding/nhị phân và thay hợp đồng | Dùng phương án được kiểm chứng hoặc KDF khác |
| Rehash digest cũ như plaintext | Không tạo đúng hash từ mật khẩu người dùng | Rehash từ plaintext đã verify hoặc reset |
| Rehash ghi đè vô điều kiện | Race hồi sinh mật khẩu cũ | CAS/credential_version |
| Bỏ pepper khi KMS lỗi | Giảm âm thầm mức bảo vệ | Fail closed, policy rotation |
| Hash plaintext trong queue không giới hạn | Lộ bí mật và cạn tài nguyên | Admission control, queue hữu hạn, không lưu plaintext |
| Sau reset vẫn giữ mọi refresh token dù ATO | Đối thủ có thể tiếp tục dùng phiên | Revocation/epoch theo rủi ro |
| Chỉ test `hash != password` | Không chứng minh KDF, salt hoặc verify đúng | Test metadata, thuật toán, verify, random salt |
| Tự sửa cost trong chuỗi hash cũ | Digest không còn khớp phép tính thật | Tạo hash thay thế từ plaintext đã xác minh |

## 22. Tình huống thực hành

### Tình huống A — “API SHA-256 đã có sẵn nên dùng cho password”

Một nhóm dùng `crypto.createHash('sha256')` rồi lưu hex digest, vì hệ thống đã có MFA.

**Đánh giá:** SHA-256 trực tiếp không làm mỗi phép đoán offline đủ tốn chi phí. MFA có thể giảm chiếm quyền online, nhưng không bảo vệ bản sao hash khi đối thủ tự chạy phép tính. Cần password KDF với salt và work factor phù hợp.

### Tình huống B — Hash từ cùng mật khẩu cho kết quả khác

Lập trình viên gọi `argon2.hash("demo-pass")` hai lần, thấy hai chuỗi khác nhau rồi cho rằng thư viện không đáng tin.

**Đánh giá:** Đây là hành vi mong đợi do salt ngẫu nhiên khác nhau. Dùng `verify` để kiểm tra từng chuỗi; không so hai hash mới tạo với nhau để quyết định mật khẩu có đúng không.

### Tình huống C — Bcrypt và emoji

Frontend giới hạn 72 `string.length` rồi tin chắc password không vượt giới hạn bcrypt, nhưng người dùng nhập emoji.

**Đánh giá:** `string.length` trong JavaScript đếm UTF-16 code units, không phải UTF-8 bytes. Cần kiểm tra byte count theo encoding policy và hành vi thư viện, tránh truncation âm thầm, đồng thời có kế hoạch cho hash cũ.

### Tình huống D — Tự dùng `hashlib.scrypt` nhưng không lưu N/r/p

Ứng dụng lưu chỉ digest và salt. Sau khi tăng N trong code, tài khoản cũ không đăng nhập được.

**Đánh giá:** Verify phải dùng N/r/p/dkLen **đã lưu** cho từng record. Tạo record mới với chi phí mới, giữ khả năng verify legacy và rehash an toàn sau khi xác minh.

### Tình huống E — Cho cost theo request của client

Request đăng ký có thể gửi `{"cost": 1}` hoặc `{"memory": 999999999}`; server đưa nguyên giá trị vào thư viện.

**Đánh giá:** Client có thể ép tạo hash yếu hoặc gây cạn bộ nhớ. Cost phải do policy server quyết định; chỉ chấp nhận tham số từ record cũ sau khi validate theo allowlist/bounds.

### Tình huống F — Đổi mật khẩu rồi rehash cũ ghi đè

Request A đổi mật khẩu, request B vừa verify mật khẩu cũ và chuẩn bị nâng cost. B ghi hash cuối cùng.

**Đánh giá:** Nếu B không dùng CAS, hash của password cũ có thể quay trở lại. Phải dùng `credential_version` hoặc điều kiện khớp bản ghi, và bỏ rehash khi gặp conflict.

### Tình huống G — Reset token hết hạn khi KDF đang chạy

Backend kiểm tra link reset còn hạn, chạy Argon2id, nhưng lúc commit token đã hết TTL.

**Đánh giá:** Kiểm tra sớm không đủ; phải **kiểm tra lại trong transaction cuối**. Nếu hết hạn, không cập nhật credential và không consume token như một lần reset thành công.

### Tình huống H — Pepper dùng từ secret manager nhưng mất kết nối

Khi KMS lỗi, service tự fallback sang hash không pepper để người dùng đăng ký được.

**Đánh giá:** Đây là **hạ mức bảo vệ âm thầm**, có thể tạo record không nhất quán và làm khó verify. Cần fail closed hoặc quy trình dự phòng được phê duyệt, có quan sát sự cố và kế hoạch rotation.

### Tình huống I — Đăng ký hàng loạt gây OOM

Ứng dụng cho nhiều trăm phép Argon2id chạy đồng thời theo số lượng request, không giới hạn RAM.

**Đánh giá:** Hash mạnh nhưng dịch vụ dễ bị DoS. Đặt rate limit, admission control, semaphore KDF và queue hữu hạn; không giảm cost để chạy được số request vô hạn.

### Tình huống J — Hệ thống đổi NFC/NFKC cùng lúc nâng Argon2id

Một nhóm tăng work factor và đổi Unicode normalization trong cùng bản triển khai. Một số người dùng cũ không đăng nhập được.

**Đánh giá:** Đây là hai thay đổi khác nhau: **KDF policy** và **mật khẩu → byte policy**. Phải version hóa encoding, verify theo bản ghi cũ và chuyển đổi có kiểm soát; không mặc định mọi normalization tương đương và an toàn để đổi ngầm.

## 23. Bộ kiểm thử nghiệm thu API tạo hash

| Ca kiểm thử | Hành vi mong đợi |
|---|---|
| Hash password mới bằng Argon2id | Có encoded hash hợp lệ, salt và cost/metadata hiện hành |
| Hash cùng password hai lần | Hai salt được sinh độc lập; hai record thường khác nhau |
| Verify password đúng với hash đã lưu | Trả kết quả đúng theo salt/cost stored |
| Verify password sai | Trả sai, không tạo hoặc thay đổi credential |
| Chuỗi hash bị hỏng | Bị xử lý lỗi an toàn, không cấp quyền, không crash không kiểm soát |
| Record dùng thuật toán không được phê duyệt | Không chạy fallback tùy tiện hoặc chấp nhận hash lạ |
| Record khai cost vượt giới hạn | Từ chối/fail closed trước khi cấp RAM/CPU lớn |
| Đăng ký nhiều tài khoản cùng password | Salt riêng và hash khác nhau theo xác suất thực tế |
| Hash từ đầu vào UTF-8 có dấu | Encoding/normalization nhất quán với policy |
| Password có khoảng trắng đầu/cuối | Không bị trim ngoài policy |
| Input quá dài | Bị giới hạn trước KDF, không lưu plaintext vào queue |
| Bcrypt tại 72 byte | Hành vi giới hạn rõ, không cắt ngầm khi tạo hash mới |
| Bcrypt dài hơn 72 byte trong legacy | Có xử lý tương thích hoặc recovery rõ, không khóa nhầm |
| Scrypt/PBKDF2 record thiếu salt hoặc params | Schema validator không cho verify mù |
| PBKDF2-HMAC đổi iterations | Record cũ vẫn verify theo iterations cũ |
| Nâng Argon2id m/t/p | Record mới có policy mới, record cũ verify và có thể rehash |
| Password KDF tạo hash mới lúc reset | Fresh salt và current policy; token reset chỉ dùng một lần |
| Reset token hết hạn khi chạy KDF | Recheck tại commit, không thay credential |
| Hash mới bị ghi lỗi DB | Không báo thành công, không log plaintext |
| Hai request đổi mật khẩu đồng thời | CAS/version ngăn ghi đè |
| Rehash song song với đổi password | Không khôi phục password cũ |
| Pepper/KMS lỗi nếu có | Fail closed, không tạo hash fallback yếu |
| KDF pool quá tải | Giới hạn concurrency/queue, không giảm work factor |
| Client gửi algorithm/cost/salt tùy ý | Bị bỏ qua hoặc từ chối; server giữ policy |
| Login password đúng nhưng MFA chưa xong | Chưa cấp phiên đầy đủ |
| Đổi/reset credential khi có phiên cũ | Revocation/epoch đúng chính sách |
| Log, trace, exception và analytics | Không chứa plaintext password, token, pepper hoặc hash không cần thiết |
| Sử dụng thư viện phiên bản mới | Có kiểm thử tương thích record cũ và format |
| Kiểm tra syntax/phạm vi thư viện KDF | Gói được ghim version và kiểm soát dependency theo quy trình |
| Chạy benchmark đồng thời | Đo p95/p99, CPU/RAM và tải registration/login/reset thực tế |

**Không dùng một chuỗi hash cố định để kiểm thử “tạo hash” khi API luôn sinh salt mới.** Thay vào đó kiểm tra cấu trúc thuật toán/cost, khả năng verify, tính độc lập của salt và xử lý sai mật khẩu. Test vector với salt cố định có thể hữu ích cho **kiểm thử riêng ở mức thuật toán**, nhưng **không được biến salt cố định thành hành vi tạo credential production**.

## 24. Checklist trước khi dùng API tạo hash ở production

- [ ] API được chọn là **password KDF** phù hợp, không phải SHA-256/MD5 nhanh trực tiếp.
- [ ] Ưu tiên thư viện cấp cao được duy trì và kiểm chứng, không tự viết KDF hay parser nếu không cần.
- [ ] Có xác định rõ Argon2id/bcrypt/scrypt/PBKDF2 theo yêu cầu hạ tầng, bảo mật và tuân thủ.
- [ ] Mỗi lần hash mới sinh **salt CSPRNG mới**; không dùng salt từ email/timestamp hoặc một salt toàn ứng dụng.
- [ ] Lưu encoded hash hoặc record đủ algorithm/version/cost/salt/digest và encoding policy.
- [ ] Verify dùng metadata đã lưu, không gọi hash với salt mới rồi so hai chuỗi.
- [ ] Tham số tạo hash do server quản lý và được benchmark; client không quyết định algorithm/cost.
- [ ] Cost/thuật toán trong record cũ được validate trước khi chạy KDF nặng.
- [ ] Input có giới hạn byte/Unicode/kiểu dữ liệu, không tự trim/lowercase password.
- [ ] Nếu dùng bcrypt, có kiểm soát giới hạn 72 byte và chính sách legacy phù hợp.
- [ ] Nếu dùng scrypt/PBKDF2 mức thấp, đã tự quản lý salt, schema, version, PRF/iterations hoặc N/r/p, và timing-safe compare.
- [ ] Nếu dùng pepper, có giao thức tích hợp được đánh giá, key version và kế hoạch rotate/fail closed.
- [ ] Không có password plaintext, reset token, pepper hoặc TOTP secret trong log, queue, exception hoặc artifact debug.
- [ ] Có rate limit và giới hạn KDF concurrent/queue hữu hạn cho đăng ký, đăng nhập, đổi và reset.
- [ ] Không tự hạ work factor hoặc fallback sang hash yếu khi quá tải hoặc KMS lỗi.
- [ ] Đổi mật khẩu verify hash cũ trước khi tạo hash mới, dùng CAS chống race.
- [ ] Reset dùng token scope hẹp, TTL, one-time use và cập nhật credential nguyên tử.
- [ ] Rehash từ plaintext đã verify, với salt mới; không băm lại digest cũ như password.
- [ ] MFA và session revocation được thực thi theo policy, không coi password hash mạnh là đủ bảo vệ mọi đường truy cập.
- [ ] Có kế hoạch migration hash legacy, encoding policy và các thư viện/phiên bản khác nhau.
- [ ] Có bộ kiểm thử hash/verify, random salt, cost bounds, concurrency, memory và sự cố phụ thuộc.
- [ ] Có monitoring CPU/RAM/KDF latency, audit phù hợp và lộ trình rà soát work factor định kỳ.

**Kết luận:** **API tạo hash** là một thành phần nhỏ nhưng cực kỳ quan trọng trong vòng đời mật khẩu. Dùng `argon2.hash`, `PasswordHasher.hash`, `bcrypt.hash` hoặc một KDF mức thấp được tích hợp đúng giúp chuyển **mật khẩu mới** thành bản ghi xác minh **một chiều**, với **salt ngẫu nhiên mới**, **work factor phù hợp** và **metadata đủ để verify, migrate và nâng cấp**. API cấp cao giúp giảm lỗi tự quản lý salt/format; API mức thấp đòi hỏi caller tự chịu trách nhiệm về mọi chi tiết đó. Tuy nhiên, thư viện tốt không tự bảo vệ toàn bộ ứng dụng: **chính sách encoding, giới hạn tài nguyên, bảo vệ secret trong bộ nhớ, quyền đổi/reset, MFA, session management và cập nhật nguyên tử** vẫn phải được thiết kế ở cấp hệ thống. Quy tắc thực hành quan trọng nhất là **tạo hash mới bằng salt mới, verify bằng dữ liệu đã lưu, và không bao giờ đánh đổi mức bảo vệ mật khẩu chỉ để API chạy nhanh hơn**.
