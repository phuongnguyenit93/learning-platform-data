# Salt trong scrypt

**Salt** là dãy byte được sinh riêng cho mỗi lần tạo password hash, rồi được đưa cùng mật khẩu vào thuật toán dẫn xuất khóa dựa trên mật khẩu. Với **scrypt**, salt giúp hai người dùng có cùng mật khẩu vẫn có kết quả hash khác nhau, làm giảm khả năng dùng lại bảng hash tính trước và buộc kẻ tấn công dò đoán ngoại tuyến phải xử lý từng salt.

Bài **“Salt trong scrypt”** thuộc chương **scrypt** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là hiểu đúng nơi salt tham gia thuật toán, cách sinh/lưu/xác minh salt bằng thư viện, cách nó kết hợp với chi phí tính toán và bộ nhớ, và các lưu ý khi nâng cấp hash. Nội dung đặt scrypt trong bối cảnh lưu/xác minh mật khẩu an toàn, phân biệt password hashing với mã hóa thông thường, đồng thời đối chiếu với Argon2id, bcrypt và PBKDF2.

> **Ghi nhớ:** Salt **không phải bí mật** và **không làm mật khẩu yếu trở thành mạnh**. Giá trị của nó nằm ở sự khác nhau giữa các lần băm; scrypt cung cấp thêm chi phí tính toán và bộ nhớ cho mỗi lần thử.

## 1. Vì sao scrypt cần salt?

Giả sử hai tài khoản đều dùng mật khẩu `mau-mat-khau`. Nếu một hệ thống dùng công thức băm nhanh không có salt, hai hash trùng nhau và kẻ tấn công chỉ cần tính một lần cho ứng viên đó:

```text
Tài khoản A: SHA256("mau-mat-khau")  -> H
Tài khoản B: SHA256("mau-mat-khau")  -> H
                         Hai hash giống nhau
```

Khi dùng scrypt với **salt khác nhau**, ta có:

```text
Tài khoản A:
  password = "mau-mat-khau"
  salt     = S_A (ngẫu nhiên, riêng)
  hash     = scrypt(password, S_A, N, r, p, dkLen) -> H_A

Tài khoản B:
  password = "mau-mat-khau"
  salt     = S_B (ngẫu nhiên, riêng)
  hash     = scrypt(password, S_B, N, r, p, dkLen) -> H_B

Thông thường S_A != S_B và H_A != H_B.
```

Kẻ tấn công có database vẫn **biết được salt của từng tài khoản**; họ có thể tính lại scrypt với một mật khẩu dự đoán và salt đó. Nhưng một cặp giá trị tính sẵn cho `S_A` không trực tiếp thay cho phép tính với `S_B`. Đây là khác biệt quan trọng so với việc dùng chung một salt cho cả hệ thống.

### 1.1. Salt chống được điều gì?

| Mối đe dọa hoặc hiện tượng | Không có salt / salt dùng chung | Salt ngẫu nhiên riêng trong scrypt |
| --- | --- | --- |
| Hai người dùng chọn cùng mật khẩu | Có thể tạo cùng hash khi thuật toán và tham số giống nhau | Thường tạo hash khác nhau |
| Bảng tra cứu hash tính sẵn | Có thể sử dụng một bộ kết quả tính trước cho nhiều tài khoản | Phải xét salt cụ thể; khó dùng chung một bảng |
| Rainbow table | Bảng dành cho công thức không salt có thể áp dụng lại | Bảng đó không khớp trực tiếp; chuẩn bị bảng cho mọi salt là không thực tế với không gian salt đủ rộng |
| Dò mật khẩu ngoại tuyến của **một** tài khoản | Có thể thử ứng viên bằng hash đã lấy | **Vẫn có thể thử** khi biết salt; mỗi thử phải chạy scrypt với tham số tương ứng |
| Mật khẩu dễ đoán | Dễ bị thử sớm | **Vẫn dễ đoán** dù có salt |
| Tấn công đăng nhập trực tuyến | Gửi nhiều request lên máy chủ | Salt không thay thế rate limit, MFA hay kiểm soát chống lạm dụng |

Salt ngăn **tái sử dụng phép tính ở quy mô nhiều bản ghi** tốt hơn việc chỉ tăng độ dài mật khẩu theo quy luật cố định. Tuy nhiên, với một bản ghi có salt đã biết, kẻ tấn công vẫn có thể thử từ điển hoặc tập ứng viên ưu tiên. Chính **work factor memory-hard của scrypt** mới làm mỗi phép thử đó tốn tài nguyên hơn so với SHA-256 thuần.

## 2. Salt đi vào scrypt ở đâu?

scrypt là một hàm dẫn xuất khóa dựa trên mật khẩu; các đầu vào quan trọng thường được ký hiệu như sau:

\[
\operatorname{scrypt}(P,S,N,r,p,dkLen)\longrightarrow DK
\]

Trong đó:

- `P` (*password/passphrase*): dữ liệu mật khẩu đầu vào, được biến đổi sang byte theo chính sách nhất quán.
- `S` (*salt*): dãy byte bổ sung, thông thường được sinh ngẫu nhiên riêng khi tạo hash.
- `N`: tham số chi phí CPU/bộ nhớ; trong những API phổ biến phải là lũy thừa của 2 lớn hơn 1.
- `r`: tham số kích thước khối, ảnh hưởng mức dùng bộ nhớ và công việc.
- `p`: tham số song song hóa/công việc theo cấu trúc scrypt.
- `dkLen`: số byte đầu ra dẫn xuất (`DK`, *derived key*).

Theo cấu trúc scrypt trong RFC 7914, **salt `S` tham gia giai đoạn PBKDF2-HMAC-SHA-256 ban đầu**, tạo dữ liệu cho các bước trộn bộ nhớ như `ROMix`; kết quả tiếp tục được xử lý để dẫn xuất đầu ra cuối cùng. Không nên hiểu scrypt đơn giản là “SHA-256 nhiều lần cộng salt” hay “lấy hash SHA-256 xong nối thêm salt”.

Hệ quả quan trọng là **salt phải được cung cấp lại chính xác** khi kiểm tra mật khẩu. Salt khác dù chỉ một byte thường cho kết quả khác và làm xác minh thất bại.

### 2.1. Salt và chi phí bộ nhớ có chức năng khác nhau

**Salt** làm đầu ra thay đổi theo từng bản ghi; **N/r/p** quyết định lượng công việc mà một phép dẫn xuất cần thực hiện. Với scrypt, bộ nhớ làm việc cốt lõi thường được ước lượng gần:

\[
\text{Memory}\approx128\times N\times r\ \text{byte}
\]

Đây là ước lượng cho phần chính, **không phải tổng RAM chính xác** của một tiến trình: triển khai, `p`, overhead, bộ đệm và concurrency còn ảnh hưởng mức sử dụng thực tế.

Ví dụ minh họa với `N=2^{14}=16384`, `r=8`:

\[
128\times16384\times8=16\,777\,216\ \text{byte}\approx16\ \text{MiB}.
\]

Nếu chạy 20 tác vụ băm cùng lúc, chỉ riêng bộ nhớ lõi theo mô hình đơn giản có thể đạt khoảng **320 MiB**, chưa tính overhead. Tăng `salt` từ 16 byte lên 32 byte **không tương đương** việc tăng `N` hay làm bộ nhớ cốt lõi tăng gấp đôi.

Các số trên dùng cho **giải thích**, không phải một bộ tham số production tối ưu hoặc khuyến nghị bảo mật cố định. Cần đánh giá cấu hình hiện hành, khả năng chống dò đoán và tài nguyên hạ tầng thật.

### 2.2. Vì sao scrypt được gọi là memory-hard?

scrypt sử dụng cấu trúc trộn có vùng dữ liệu trung gian lớn; nếu đối thủ cố giảm RAM cho một lần thử, họ có thể phải tái tính toán dữ liệu và trả thêm chi phí thời gian. Điều này hạn chế lợi thế của việc triển khai hàng loạt phép thử trên GPU/ASIC chỉ có nhiều đơn vị tính toán nhưng bộ nhớ và băng thông hữu hạn.

Memory-hard **không có nghĩa** GPU hoặc ASIC không thể chạy scrypt. Thiết bị chuyên dụng vẫn có thể được thiết kế để đáp ứng yêu cầu bộ nhớ, và hiệu quả còn tùy phần cứng, cấu hình `N/r/p`, băng thông, chi phí điện và mức song song. Salt giải quyết vấn đề **bảng tính sẵn dùng chung**; memory hardness giải quyết vấn đề **chi phí của từng phép thử**.

## 3. Cách sinh salt đúng cho scrypt

### 3.1. Sử dụng CSPRNG

Khi tạo hash lần đầu (đăng ký, đặt lại hoặc đổi mật khẩu), ứng dụng cần tạo một salt **mới** bằng bộ sinh số ngẫu nhiên an toàn về mật mã (*CSPRNG*). Độ dài **16 byte = 128 bit** là một lựa chọn thực tế phổ biến cho salt; sử dụng kích thước thích hợp với thư viện và chính sách, không tự suy luận rằng salt càng dài sẽ làm mật khẩu có thêm entropy.

Một salt 128 bit được sinh ngẫu nhiên độc lập có không gian giá trị rất lớn, nên xác suất trùng ngẫu nhiên giữa số lượng tài khoản thông thường cực nhỏ. Giá trị mới nên được tạo **mỗi khi tạo một hash mới**, kể cả khi cùng người dùng xác thực lại mật khẩu cũ.

Python minh họa tạo salt:

```python
import secrets

salt = secrets.token_bytes(16)  # 16 byte salt mới; không phải mật khẩu
assert len(salt) == 16
```

**Không dùng** một trong các cách sau để thay CSPRNG:

- Salt cố định chung cho tất cả tài khoản, ví dụ `"system-salt-2026"`.
- Email, username, mã định danh người dùng hoặc ngày sinh làm trực tiếp salt.
- Timestamp, số thứ tự trong database hoặc tên máy chủ, vì chúng có thể dự đoán và/hoặc trùng.
- `random.random()` hay các bộ sinh giả ngẫu nhiên không được thiết kế cho mục đích mật mã.
- Salt lấy từ một tài khoản rồi tái sử dụng khi tạo hash cho tài khoản khác.

**Không nhất thiết salt phải bí mật**. Salt có thể và thường nên được lưu cùng hash; việc giữ bí mật salt không phải cơ chế bảo mật chính. Dữ liệu cần bảo mật tuyệt đối hơn là **mật khẩu bản rõ**, các khóa bí mật bổ sung (nếu có) và khả năng truy cập cơ sở dữ liệu/hash.

### 3.2. Lưu salt ở dạng byte hay Base64/hex?

Salt do CSPRNG tạo là **byte bất kỳ**, có thể chứa ký tự không in được. Khi lưu vào database có thể dùng cột nhị phân hoặc mã hóa thành Base64/hex để biểu diễn an toàn dưới dạng text. Cả Base64 lẫn hex chỉ là **mã hóa biểu diễn**, không phải mã hóa bảo mật.

| Biểu diễn | Ưu điểm | Điều cần nhớ |
| --- | --- | --- |
| Binary (`BLOB`/`BYTEA`) | Giữ nguyên byte, không cần chuyển đổi text | DB/driver phải xử lý đúng kiểu nhị phân |
| Base64 | Gọn hơn hex với cùng dữ liệu | Giải mã chính xác trước khi đưa vào scrypt |
| Hex | Dễ đọc trong một số công cụ, triển khai đơn giản | Chiếm khoảng hai ký tự cho một byte |

Hai chuỗi Base64 khác nhau về cách viết có thể làm người đọc nhầm, nên luôn định nghĩa **một định dạng lưu nhất quán**, validate chặt và không biến đổi salt như text người dùng. Khi dùng Base64, giá trị `salt_b64` phải được **giải mã lại thành byte gốc** trước khi gọi API.

## 4. Hash, lưu và xác minh bằng thư viện Python

Python cung cấp `hashlib.scrypt` để dẫn xuất byte đầu ra, nhưng khác với một số API password hashing cấp cao, hàm này **không tự sinh salt** và **không tự tạo chuỗi lưu gồm tham số**. Ứng dụng phải tổ chức đúng bản ghi chứa thuật toán, phiên bản/định dạng, `N`, `r`, `p`, salt và đầu ra.

> **Phạm vi ví dụ:** Đoạn code sau minh họa cách sử dụng API và kiểm tra salt trong **môi trường học tập**, không phải module xác thực production hoàn chỉnh. `N=2^{14},r=8,p=1` chỉ được chọn để ví dụ dễ chạy; chính sách thực tế cần cập nhật theo hướng dẫn bảo mật hiện hành và benchmark hạ tầng. Ví dụ chỉ chấp nhận **một bộ tham số được cho phép** để tránh xử lý chi phí tùy ý từ dữ liệu, nên chưa minh họa toàn bộ khả năng xác minh các hash lịch sử.

### 4.1. Tạo bản ghi có đầy đủ tham số và salt

```python
import base64
import hashlib
import hmac
import secrets


# Chính sách CHỈ MINH HỌA, cần thay bằng giá trị đã được review/benchmark.
N = 1 << 14
R = 8
P = 1
DK_LEN = 32
SALT_LEN = 16
MAXMEM = 64 * 1024 * 1024  # ngưỡng tài nguyên của API, không phải cost


def encode_b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def derive(password: str, salt: bytes) -> bytes:
    # Luôn chuyển password theo cùng một chính sách mã hóa byte.
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=N,
        r=R,
        p=P,
        dklen=DK_LEN,
        maxmem=MAXMEM,
    )


def create_password_record(password: str) -> dict[str, object]:
    salt = secrets.token_bytes(SALT_LEN)  # salt mới ở MỖI lần tạo hash
    digest = derive(password, salt)
    return {
        "algorithm": "scrypt",
        "format_version": 1,
        "n": N,
        "r": R,
        "p": P,
        "dklen": DK_LEN,
        "salt_b64": encode_b64(salt),
        "hash_b64": encode_b64(digest),
    }
```

Bản ghi được trả về chứa **cả tham số và salt**, vì nếu chỉ lưu `hash_b64`, hệ thống không thể xác minh chính xác khi người dùng đăng nhập. Với ứng dụng thật, hãy dùng định dạng dữ liệu có phiên bản và schema được kiểm thử; **không coi dictionary này là một chuẩn tương thích liên nền tảng**. Việc chọn thư viện hoặc wrapper được duy trì, có giao diện password hashing cấp cao và định dạng ổn định, thường giảm đáng kể lỗi tích hợp.

### 4.2. Xác minh với salt đã lưu

```python
def verify_password_record(password: str, record: dict[str, object]) -> bool:
    try:
        if record.get("algorithm") != "scrypt":
            return False
        if record.get("format_version") != 1:
            return False

        # Ví dụ cho phép DUY NHẤT chính sách đã duyệt.
        # Production cần allowlist/giới hạn cho các cấu hình cũ hợp lệ.
        if any(type(record.get(key)) is not int for key in ("n", "r", "p", "dklen")):
            return False
        if (record["n"], record["r"], record["p"], record["dklen"]) != (
            N, R, P, DK_LEN
        ):
            return False

        salt_text = record["salt_b64"]
        hash_text = record["hash_b64"]
        if not isinstance(salt_text, str) or not isinstance(hash_text, str):
            return False
        if len(salt_text) > 128 or len(hash_text) > 256:
            return False  # tránh decode dữ liệu rất lớn trong ví dụ

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(hash_text, validate=True)
        if len(salt) != SALT_LEN or len(expected) != DK_LEN:
            return False

        # KHÔNG sinh salt mới khi xác minh.
        candidate = derive(password, salt)
        return hmac.compare_digest(candidate, expected)
    except (KeyError, ValueError, TypeError, OverflowError, MemoryError):
        # Trong dịch vụ thật cần ghi mã lỗi an toàn để phát hiện bản ghi hỏng.
        # Không log mật khẩu hoặc nội dung record.
        return False
```

**Vì sao dùng `hmac.compare_digest`?** Khi so sánh hai giá trị digest, việc sử dụng API so sánh phù hợp tránh tạo ra sai khác thời gian dễ quan sát từ cách so sánh thủ công. Nó là lớp phòng vệ bổ sung, không thay thế các biện pháp ngăn dò đoán mật khẩu. Ví dụ đã kiểm tra kích thước hai digest trước khi so sánh.

**Vì sao phải giới hạn tham số?** Một bản ghi hash bị lỗi hoặc bị sửa thành `N` cực lớn có thể khiến chương trình cấp phát RAM quá mức. Production cần bảo vệ tính toàn vẹn của dữ liệu, validate schema và giới hạn tài nguyên, đồng thời **hỗ trợ tường minh** các chính sách cũ vẫn còn được phép xác minh. Hàm ví dụ từ chối mọi tham số ngoài cấu hình hiện tại để giữ phạm vi đơn giản, nên không thể dùng nguyên xi cho rehash các bản ghi có `N/r/p` khác.

### 4.3. Kiểm chứng các thuộc tính quan trọng

```python
example_password = "only-a-classroom-example-do-not-use"

record_a = create_password_record(example_password)
record_b = create_password_record(example_password)

assert record_a["salt_b64"] != record_b["salt_b64"]
assert record_a["hash_b64"] != record_b["hash_b64"]

assert verify_password_record(example_password, record_a)
assert verify_password_record(example_password, record_b)
assert not verify_password_record("different-password", record_a)

changed_salt = dict(record_a)
changed_salt["salt_b64"] = record_b["salt_b64"]
assert not verify_password_record(example_password, changed_salt)
```

Hai bản ghi cùng mật khẩu có salt khác nhau và hash khác nhau là **hành vi mong đợi**. Khi sửa salt trong bản ghi A bằng salt của bản ghi B nhưng giữ hash của A, phép xác minh thất bại vì scrypt không còn nhận đúng đầu vào đã sử dụng để tạo hash A.

Đây chỉ là kiểm tra hành vi API, không phải chứng minh bảo mật hoặc benchmark thuật toán. Không thực thi các ví dụ với mật khẩu của tài khoản thật, và không ghi bản ghi hash vào log/telemetry vì chúng vẫn có giá trị cho tấn công ngoại tuyến khi bị lộ.

## 5. Sử dụng scrypt ở Node.js

Trong Node.js, module `node:crypto` cung cấp `randomBytes` và `scrypt`. Hàm `scrypt` tiêu chuẩn có giao diện bất đồng bộ theo callback; có thể dùng `promisify` để đợi kết quả. Ví dụ sau tập trung vào việc sinh salt và giữ nguyên tham số để lưu:

```javascript
const { randomBytes, scrypt } = require("node:crypto");
const { promisify } = require("node:util");

const scryptAsync = promisify(scrypt);

// Thông số chỉ minh họa, cần review/benchmark trước khi dùng thực tế.
const parameters = {
  N: 1 << 14,
  r: 8,
  p: 1,
  maxmem: 64 * 1024 * 1024,
};

async function createPasswordRecord(password) {
  const salt = randomBytes(16);
  const digest = await scryptAsync(password, salt, 32, parameters);
  return {
    algorithm: "scrypt",
    formatVersion: 1,
    n: parameters.N,
    r: parameters.r,
    p: parameters.p,
    dklen: digest.length,
    saltBase64: salt.toString("base64"),
    hashBase64: digest.toString("base64"),
  };
}

// verify cần đọc saltBase64 và n/r/p từ bản ghi,
// kiểm tra chúng theo allowlist, dẫn xuất lại và so sánh digest an toàn.
// Không dùng randomBytes() để tạo salt mới cho bước verify.
```

Tên tham số và giới hạn mặc định có thể khác nhau giữa thư viện hoặc phiên bản runtime. `maxmem` là **giới hạn tài nguyên cho lời gọi thư viện**, không phải tham số thay cho `N`, `r` hay `p` và không nên được dùng để suy ra chi phí tấn công.

Khi triển khai Node.js thực tế, cần dùng API so sánh kết quả có đặc tính an toàn thích hợp (ví dụ `timingSafeEqual` sau khi kiểm tra độ dài), bảo vệ lỗi đầu vào và xây dựng format lưu có phiên bản. Không tự giả định một chuỗi encode scrypt của framework A sẽ tự động tương thích với framework B chỉ vì cùng tên `scrypt`.

## 6. Vì sao không sinh salt mới lúc đăng nhập?

Đây là lỗi tích hợp phổ biến khi lập trình viên hiểu “salt phải ngẫu nhiên” nhưng chưa hiểu vòng đời dữ liệu.

```text
KHI TẠO HASH:
  password + salt_MOI -> scrypt -> hash
  lưu: thuật toán | N | r | p | salt | hash

KHI XÁC MINH:
  password_vua_nhap + salt_DA_LUU -> scrypt -> candidate
  so sánh candidate với hash_DA_LUU

SAI:
  password_vua_nhap + salt_MOI -> scrypt -> candidate_khac
  so sánh với hash_DA_LUU => thường luôn sai
```

Mỗi salt mới tạo ra một phép dẫn xuất khác. Vì vậy **đăng ký, đổi mật khẩu, đặt lại mật khẩu và rehash** là những thời điểm tạo salt mới; **xác minh mật khẩu** phải sử dụng salt đã lưu cùng hash đó. Khi nâng cấp chính sách, verify trước bằng tham số cũ rồi hash lại bằng salt mới sau khi đã xác minh đúng.

Không nên tự thay salt của bản ghi trong database mà giữ nguyên digest: điều này làm bản ghi không còn nhất quán và người dùng không thể đăng nhập bằng mật khẩu đúng.

## 7. Salt và rainbow table: chi phí tái sử dụng tính toán

**Rainbow table** là phương pháp chuẩn bị các chuỗi hash/reduction để đánh đổi chi phí tính toán trước với dung lượng lưu trữ. Nếu nhiều tài khoản sử dụng cùng công thức băm không có salt, một bảng được tạo từ trước có thể được dùng lại để tìm một số mật khẩu ứng viên.

Với salt đủ rộng và độc lập, bảng tính cho `scrypt(password, S_A, ...)` không trực tiếp áp dụng cho `scrypt(password, S_B, ...)`. Muốn bao phủ mọi giá trị salt có thể dùng sẽ cần khối lượng tiền tính toán không thực tế khi salt được chọn ngẫu nhiên từ không gian lớn.

| Giả định minh họa | Tài khoản không có salt riêng | Tài khoản có salt ngẫu nhiên riêng |
| --- | --- | --- |
| 1.000.000 mật khẩu ứng viên, 1.000 tài khoản | Có thể tính trước cùng một công thức một lần rồi tra nhiều bản ghi | Để thử **toàn bộ** một triệu ứng viên với **cả** 1.000 salt khác nhau, có thể cần tới khoảng một tỷ phép dẫn xuất riêng |
| Hai người dùng đặt cùng mật khẩu | Hash giống nhau nếu thuật toán và tham số giống nhau | Hash thường khác nhau; không suy ra mật khẩu trùng chỉ bằng so chuỗi |
| Đã tìm được mật khẩu của một tài khoản | Có thể nhận diện trực tiếp các bản ghi trùng hash | Không tự chứng minh mật khẩu của tài khoản khác cũng vậy |

Các con số **không phải dự báo thời gian crack**: kẻ tấn công có thể chỉ tập trung một tài khoản, ưu tiên ứng viên phổ biến hoặc dừng sớm. Ngay cả khi salt đã làm bảng tính sẵn không dùng chung được, việc thử một mật khẩu yếu vẫn có thể thành công; vì thế cần vừa **salt riêng**, vừa **scrypt với tham số chi phí phù hợp**, vừa **bí mật đầu vào khó đoán**.

## 8. Salt, pepper và mã hóa khác nhau thế nào?

| Thành phần | Cần bí mật? | Vai trò trong password storage |
| --- | --- | --- |
| **Password/passphrase** | Có | Giá trị được người dùng biết hoặc bộ sinh mật khẩu tạo ra, cần khó đoán |
| **Salt** | Không | Làm khác nhau giữa các lần tạo hash, chống tra cứu tính sẵn dùng chung |
| **scrypt cost `N/r/p`** | Không | Điều chỉnh lượng tính toán và bộ nhớ cho mỗi ứng viên |
| **Pepper** (nếu dùng) | Có | Bí mật bổ sung giữ ngoài DB theo thiết kế được đánh giá; không thay salt |
| **Hash/digest** | Không phải mật khẩu bản rõ, nhưng cần bảo vệ truy cập | Chứng cứ xác minh; khi bị lấy, đối thủ có thể thử đoán ngoại tuyến |
| **Khóa mã hóa** | Có | Dùng để giải mã dữ liệu cần khôi phục; không thay thế hash mật khẩu |

**Password hashing không phải mã hóa thông thường.** Với xác thực website, hệ thống cần `verify` từ mật khẩu nhập; không cần giải ngược digest. Với kho mật khẩu cần điền lại mật khẩu dịch vụ, phải có thiết kế mã hóa có xác thực và quản lý khóa riêng. scrypt cũng có thể được dùng làm KDF dẫn xuất khóa mã hóa trong một thiết kế phù hợp, nhưng **việc dẫn xuất khóa không tự cung cấp mã hóa, nonce, tính toàn vẹn hay cơ chế quản lý khóa**.

Pepper không nên bị nhét tùy ý vào chuỗi password/salt qua một công thức tự chế. Nó phải được quản lý như một bí mật có vòng đời, chính sách xoay vòng và đánh giá tác động khi mất hoặc bị lộ, đồng thời vẫn dùng salt độc lập cho mỗi hash.

## 9. Nâng cấp hash scrypt và salt trong quá trình di trú

Theo thời gian, phần cứng và khả năng tấn công thay đổi; một cấu hình `N/r/p` từng phù hợp có thể trở nên quá rẻ. Ứng dụng cần lưu metadata đủ để nhận diện chính sách của bản ghi và tạo hash mới khi cần.

### 9.1. Một quy trình rehash an toàn

```text
1. Lấy bản ghi hiện có: algorithm, version, N/r/p, salt, hash.
2. Kiểm tra định dạng và giới hạn các tham số được cho phép.
3. Tính scrypt từ password vừa nhập với salt/tham số ĐÃ LƯU.
4. So sánh kết quả bằng API so sánh phù hợp.
5. Nếu sai: không tạo hash thay thế, không cấp phiên.
6. Nếu đúng và chính sách đã cũ:
      sinh salt MỚI bằng CSPRNG
      tạo hash MỚI với N/r/p theo chính sách hiện tại
      cập nhật DB có điều kiện, tránh ghi đè thay đổi đồng thời
7. Tiếp tục các kiểm soát tài khoản, MFA và cấp phiên theo chính sách.
```

**Cập nhật có điều kiện** (*compare-and-swap*) nghĩa là chỉ ghi hash mới nếu bản ghi hiện tại trong DB vẫn đúng bằng bản ghi đã đọc và xác minh. Nếu người dùng đổi mật khẩu trong một luồng song song trước khi rehash hoàn tất, không được ghi đè hash của mật khẩu mới bằng hash của mật khẩu cũ.

Ví dụ pseudocode:

```text
old_record = db.read_password_record(account_id)
verified = verify_using_approved_legacy_policy(input_password, old_record)

if verified:
    if record_needs_upgrade(old_record):
        new_record = hash_with_current_scrypt_policy(input_password)
        db.replace_password_record_if_unchanged(
            account_id,
            expected=old_record,
            replacement=new_record,
        )
    continue_login_checks_and_mfa()
else:
    deny_with_generic_message()
```

Lớp `verify_using_approved_legacy_policy` phải xác định đúng định dạng và tham số cũ **được phép**; tuyệt đối không chấp nhận `N` cực lớn từ bản ghi hỏng rồi cấp phát RAM không kiểm soát. Hàm Python minh họa ở phần 4 chỉ hỗ trợ một chính sách để đơn giản; hệ thống di trú cần tách rõ các policy lịch sử, giới hạn số lượng thuật toán và kiểm thử thêm.

### 9.2. Di trú từ các thuật toán khác

- **Argon2id:** nếu là mục tiêu chính sách mới, xác minh scrypt cũ bằng đúng thư viện scrypt; khi mật khẩu đúng, tạo hash Argon2id mới với salt mới.
- **bcrypt:** hash cũ có định dạng và giới hạn đầu vào riêng; không thể đổi tiền tố bcrypt thành scrypt hay ngược lại.
- **PBKDF2:** xác minh bằng PRF, vòng lặp và salt của bản ghi cũ; sau đó mới tạo hash mới khi được phép.
- **Hash nhanh/không salt:** cân nhắc rủi ro và yêu cầu đặt lại mật khẩu. Không thể biến một hash cũ thành hash mạnh tương đương với mật khẩu gốc chỉ bằng cách thay nhãn, nối salt hay băm lại chuỗi hash cũ.

Không đổi **chỉ** `salt` hoặc `N` trong bản ghi đang lưu rồi giữ nguyên digest. Hai giá trị đó là một phần của phép tính tạo digest, nên metadata mới sẽ không còn khớp. Hash cũ đã bị đánh cắp cũng không biến mất chỉ vì database hiện tại được rehash; xử lý sự cố phải tính tới bản sao đã lộ.

## 10. Kiểm soát đăng nhập để việc dùng scrypt an toàn

scrypt memory-hard giúp tăng chi phí crack ngoại tuyến nhưng tạo chi phí thật cho máy chủ. Vì vậy người triển khai cần:

1. **Rate limiting đa tín hiệu** theo tài khoản, nguồn truy cập và hành vi để giảm tấn công trực tuyến; giới hạn đồng thời cho các phép verify tốn RAM.
2. **Giới hạn kích thước đầu vào** phù hợp, tránh request chứa mật khẩu rất lớn gây chiếm tài nguyên; không âm thầm cắt ngắn mật khẩu.
3. **Quy tắc byte/Unicode nhất quán:** quyết định rõ encoding, có/không normalization, giữ nguyên ý nghĩa khoảng trắng; đăng ký và xác minh phải dùng cùng chính sách.
4. **Phản hồi lỗi chung:** không tiết lộ tài khoản có tồn tại qua thông báo khác biệt. Nếu dùng phép KDF giả cho tài khoản không có thật để giảm sai khác thời gian, cần tính chi phí RAM để tránh bị lợi dụng gây tải cao.
5. **Không log bí mật:** loại bỏ mật khẩu bản rõ, hash, token và pepper khỏi request logs, APM/tracing, exception, crash dump và bản export debug.
6. **Bảo vệ database/backup:** phân quyền và quản lý bản sao hash; tuy salt không cần bí mật, bảng hash bị lộ vẫn cho phép dò ngoại tuyến.
7. **Theo dõi chi phí:** benchmark p50/p95/p99, CPU, RAM/peak RSS, thông lượng, lỗi OOM và số công việc verify đồng thời trong môi trường gần production.
8. **Rà soát định kỳ:** thư viện và tham số có thể lỗi thời; lên kế hoạch nâng cấp hash thay vì tin rằng một cấu hình sẽ an toàn mãi mãi.

Không giải quyết nghẽn tải bằng cách tự động tạo **hash yếu hơn** cho người dùng đăng ký trong giờ cao điểm. Cần kiểm soát tiếp nhận request, tài nguyên và kế hoạch mở rộng, thay vì làm yếu chính sách lưu mật khẩu một cách khó dự đoán.

## 11. Các hiểu nhầm cần loại bỏ

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “Salt được giấu đi thì scrypt mới an toàn.” | **Sai** | Salt được lưu cùng hash; an toàn phụ thuộc vào sự khác biệt giữa các salt và chi phí KDF |
| “Cùng một mật khẩu phải tạo cùng hash để dễ xác minh.” | **Sai** | Salt riêng thường tạo hash khác nhau; xác minh bằng salt đã lưu |
| “Khi login phải sinh một salt mới để bảo mật hơn.” | **Sai** | Thay salt sẽ khiến kết quả không khớp hash cũ |
| “Salt 128 bit làm mật khẩu có thêm 128 bit entropy.” | **Sai** | Entropy của mật khẩu xuất phát từ cách chọn mật khẩu, không từ salt công khai |
| “scrypt có salt thì một mật khẩu phổ biến không thể crack.” | **Sai** | Salt không ngăn thử ứng viên phổ biến; `N/r/p` làm mỗi phép thử đắt hơn |
| “maxmem=64 MiB nghĩa là chi phí scrypt đang dùng 64 MiB.” | **Sai** | `maxmem` giới hạn tài nguyên thư viện; bộ nhớ làm việc do tham số và triển khai quyết định |
| “Chỉ lưu digest của scrypt là đủ.” | **Sai** | Cần salt, `N/r/p`, `dkLen` và định dạng/thuật toán để xác minh và nâng cấp |
| “Một salt cố định ngẫu nhiên 256 bit cho cả hệ thống là tốt.” | **Sai** | Dùng chung làm mất sự cô lập và cho phép tái sử dụng tính toán giữa các tài khoản |
| “Tăng độ dài salt gấp đôi làm scrypt chậm gấp đôi.” | **Sai** | Không có quan hệ nhân đôi chi phí như vậy; điều chỉnh work factor bằng tham số phù hợp |

## 12. Bài tập áp dụng

### Tình huống A: hai người dùng cùng mật khẩu

Hệ thống dùng `scrypt(P,S,N,r,p,dkLen)` với `N/r/p` giống nhau. Hai người dùng chọn cùng mật khẩu nhưng mỗi người có salt 16 byte khác nhau.

**Câu hỏi:** có nên xem hai hash khác nhau là dấu hiệu thư viện hoạt động lỗi?

**Giải thích:** Không. Đó là kết quả mong đợi khi salt khác nhau. Mỗi hash cần được xác minh bằng chính salt đã dùng lúc tạo.

### Tình huống B: tính ngân sách bộ nhớ

Để minh họa, dịch vụ dùng `N=2^{15}`, `r=8`. Hãy ước lượng bộ nhớ làm việc cốt lõi cho một phép scrypt và cho 12 phép đồng thời, bỏ qua `p` và overhead triển khai.

**Giải thích:**

\[
128\times32768\times8=33\,554\,432\ \text{byte}=32\ \text{MiB/hash}.
\]

Với 12 phép đồng thời: `12 × 32 MiB = 384 MiB`. Đây là ước lượng lõi, không phải tổng RAM thực tế; cần benchmark và quản lý số tác vụ để tránh OOM.

### Tình huống C: chuyển salt qua Base64

Một ứng dụng lưu salt bằng Base64 nhưng khi verify lại truyền **các byte ký tự của chuỗi Base64** vào scrypt thay vì giải mã Base64.

**Giải thích:** Scrypt nhận một salt khác byte gốc nên kết quả không khớp. Cần xác định format và giải mã nhất quán; Base64 không phải một lớp bảo mật.

### Tình huống D: thay tham số trực tiếp trong DB

Nhóm phát triển đổi `N=16384` thành `N=32768` trong record cũ, giữ nguyên salt và digest vì muốn tăng chi phí mà không đợi người dùng đăng nhập.

**Giải thích:** Không hợp lệ; digest cũ được tạo theo `N` ban đầu. Cần verify với bộ tham số cũ, rồi khi mật khẩu đúng tạo hash mới có salt mới và tham số mới; hoặc thực hiện reset an toàn.

### Tình huống E: kẻ tấn công có bản sao database

Một kỹ sư đề xuất chỉ bật CAPTCHA và rate limiting vì hash đã có salt, không cần quan tâm cấu hình `N/r/p`.

**Giải thích:** CAPTCHA và rate limiting giảm thử mật khẩu **trực tuyến**, nhưng đối thủ có bản sao database có thể thử ứng viên **ngoại tuyến**. Salt cản bảng tính sẵn dùng chung; scrypt với cost phù hợp làm mỗi phép thử tốn tài nguyên. Cả hai đều cần thiết.

### Checklist thiết kế và code review

- [ ] Salt được sinh bằng CSPRNG mới cho **mỗi lần tạo hash**, ít nhất đáp ứng độ dài theo chính sách/thư viện.
- [ ] Không dùng chung salt, không lấy trực tiếp email/username/timestamp làm salt.
- [ ] Salt được lưu chính xác (binary/Base64/hex) với thuật toán, phiên bản, `N/r/p`, `dkLen` và hash.
- [ ] Lúc verify luôn dùng salt/tham số của **record đang lưu**, không sinh salt mới.
- [ ] Các tham số trong bản ghi được kiểm tra với schema/allowlist và giới hạn tài nguyên; không tin dữ liệu hỏng.
- [ ] So sánh digest bằng API phù hợp như `hmac.compare_digest`, không tự thiết kế phép so sánh khác biệt thời gian.
- [ ] Phân biệt salt, pepper, work factor và khóa mã hóa; không dùng SHA-256 thuần làm password hashing.
- [ ] Benchmark cấu hình scrypt dưới tải đồng thời trên phần cứng gần production, đo RAM và lỗi OOM.
- [ ] Có chính sách xác minh hash cũ được phép, rehash với salt mới sau xác minh, cập nhật DB có điều kiện.
- [ ] Không lộ mật khẩu, hash, token hoặc pepper qua log, debug, tracing và bản backup thiếu bảo vệ.

**Kết luận:** salt trong scrypt là đầu vào công khai nhưng **phải được sinh mới và gần như duy nhất cho mỗi lần tạo hash**. Salt làm hạn chế việc nhận diện mật khẩu trùng và tái sử dụng kết quả tính sẵn, còn `N/r/p` và cấu trúc memory-hard quyết định chi phí mỗi phép đoán. Một hệ thống an toàn phải lưu salt/metadata đầy đủ, xác minh với giá trị đã lưu, giới hạn tài nguyên, nâng cấp hash khi có mật khẩu hợp lệ và kết hợp chống lạm dụng trong toàn bộ luồng đăng nhập.
