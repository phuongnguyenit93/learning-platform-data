# PBKDF2-HMAC-SHA512: dẫn xuất khóa và lưu mật khẩu an toàn

## 1. PBKDF2-HMAC-SHA512 là gì?

**PBKDF2** (*Password-Based Key Derivation Function 2*) là hàm dẫn xuất khóa từ mật khẩu, kết hợp một **PRF** (*pseudorandom function*, hàm giả ngẫu nhiên) với nhiều vòng lặp để làm mỗi phép thử đoán mật khẩu tốn thời gian hơn. Trong **PBKDF2-HMAC-SHA512**, PRF được lựa chọn là **HMAC sử dụng SHA-512**.

Khác với việc gọi `SHA512(password)` chỉ một lần, PBKDF2 áp dụng HMAC qua nhiều vòng, sử dụng **salt** và tham số **iteration count** để tạo đầu ra có độ dài xác định. Kết quả có thể dùng làm **password verifier** (giá trị xác minh mật khẩu), hoặc trong một số giao thức để dẫn xuất vật liệu khóa từ passphrase. PBKDF2 không cung cấp thao tác giải mã lấy lại mật khẩu.

Bài **“PBKDF2-HMAC-SHA512”** thuộc chương **PBKDF2** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. PBKDF2-HMAC-SHA512 đáng hiểu rõ vì nó xuất hiện trong nhiều ứng dụng cần tuân thủ chuẩn hoặc tương thích với hệ thống sẵn có.

Sau bài này, bạn có thể:

- Phân biệt **SHA-512**, **HMAC-SHA512** và **PBKDF2-HMAC-SHA512** theo mục tiêu và cơ chế.
- Giải thích vai trò của mật khẩu, salt, số vòng lặp, PRF và chiều dài khóa dẫn xuất.
- Hiểu cách các khối HMAC nối tiếp và phép XOR cấu thành kết quả PBKDF2.
- Tạo và xác minh password hash bằng Python `hashlib.pbkdf2_hmac` mà không làm sai vòng đời salt.
- Nhận diện giới hạn trước phần cứng dò đoán ngoại tuyến, benchmark tham số và thực hiện nâng cấp hash.

## 2. Ba khái niệm dễ bị nhầm lẫn

| Cơ chế | Đầu vào điển hình | Mục đích | Có dùng trực tiếp lưu mật khẩu? |
| --- | --- | --- | --- |
| **SHA-512** | Thông điệp byte bất kỳ | Hàm băm mật mã nhanh, tạo digest 512 bit. | **Không**: nhanh và không có work factor dành cho mật khẩu. |
| **HMAC-SHA512** | Khóa bí mật và thông điệp | Xác thực thông điệp bằng khóa chia sẻ; là PRF được dùng bên trong nhiều cấu trúc. | **Không dùng đơn lẻ** như giải pháp password hashing chung. |
| **PBKDF2-HMAC-SHA512** | Mật khẩu, salt, số vòng lặp, độ dài đầu ra | Dẫn xuất byte từ mật khẩu với chi phí tính toán điều chỉnh được. | **Có**, nếu chọn cấu hình và quy trình lưu/xác minh phù hợp. |

Ký hiệu `HMAC-SHA512` không nghĩa là mã hóa mật khẩu bằng SHA-512. HMAC là cấu trúc dùng hash và khóa để tạo giá trị xác thực, còn PBKDF2 sử dụng HMAC làm PRF lặp lại. Đầu ra là các byte đã dẫn xuất, không phải ciphertext có thể giải mã khi nắm một “khóa bí mật của hash”.

Điều quan trọng với password hashing là **sự tốn kém của từng phép thử**. Một mã 512 bit dài không tự làm mật khẩu `123456` khó đoán: đối thủ có thể thử đúng chuỗi này ngay lượt đầu tiên. PBKDF2 tăng chi phí thử đoán bằng iteration count, chứ không tăng entropy vốn có của mật khẩu.

## 3. PBKDF2-HMAC-SHA512 tính toán như thế nào?

PBKDF2 được mô tả trong PKCS #5 / RFC 8018. Gọi:

- `P`: mật khẩu biểu diễn thành byte, đóng vai trò khóa cho HMAC ở bước PRF.
- `S`: salt dạng byte.
- `c`: số vòng lặp nguyên dương (*iteration count*).
- `dkLen`: số byte kết quả muốn dẫn xuất.
- `PRF = HMAC-SHA512`: mỗi lần gọi PRF tạo đầu ra `hLen = 64` byte.

Để tạo khối kết quả thứ `i` (đánh số bắt đầu từ 1), PBKDF2 tính:

\[
U_1=\operatorname{PRF}(P,S\mathbin{\|\|}\operatorname{INT}_{32,\mathrm{BE}}(i))
\]

\[
U_j=\operatorname{PRF}(P,U_{j-1}),\quad 2\le j\le c
\]

\[
T_i=U_1\oplus U_2\oplus\cdots\oplus U_c.
\]

Trong đó `||` là phép nối byte, `INT32_BE(i)` là biểu diễn 32 bit *big-endian* của số thứ tự khối và `⊕` là XOR theo từng bit. Các `T_i` được nối lại; hệ thống lấy `dkLen` byte đầu tiên làm khóa/giá trị dẫn xuất.

```text
Mật khẩu P + salt S + số vòng c + dkLen
                       |
                       v
         U1 = HMAC-SHA512(P, S || INT32_BE(i))
                       |
         U2 = HMAC-SHA512(P, U1)
                       |
                     ...
                       |
         Uc = HMAC-SHA512(P, U(c-1))
                       |
              T_i = U1 XOR ... XOR Uc
                       |
          Nối T1, T2, ... rồi cắt còn dkLen byte
```

Sơ đồ là mô tả cho **một khối `i`**; PBKDF2 có thể tính nhiều khối nếu cần đầu ra dài hơn 64 byte. Đây là kiến thức để hiểu thuật toán, **không phải lời khuyên tự triển khai HMAC/XOR trong ứng dụng**. Các API chuẩn đã xử lý việc nối khối, thứ tự byte và điều kiện biên.

### Vì sao số vòng lặp lại quan trọng?

Nếu giữ nguyên mật khẩu, salt, PRF, độ dài đầu ra và môi trường, tăng `c` từ 200.000 lên 400.000 thường làm lượng công việc HMAC cho một khối tăng xấp xỉ hai lần. Máy chủ xác minh mật khẩu và đối thủ thử mật khẩu ngoại tuyến đều phải thực hiện chi phí này.

Tuy nhiên, đối thủ có thể chạy nhiều phép thử trên các lõi và thiết bị khác nhau. Không thể lấy **thời gian một lượt verify trên laptop** rồi suy ra tốc độ thử tối đa của một GPU hoặc cụm máy tấn công.

### SHA-512 tạo 64 byte, còn dkLen có thể là 32 byte

Một lần PRF HMAC-SHA512 trả 64 byte. PBKDF2 không bắt buộc đầu ra password verifier cũng phải dài 64 byte:

| `dkLen` | Số khối `T_i` cần tính với HMAC-SHA512 | Điều cần hiểu |
| ---: | ---: | --- |
| 32 byte | 1 | Dùng 32 byte đầu của chuỗi dẫn xuất. |
| 64 byte | 1 | Dùng trọn một khối `T_1`. |
| 65 byte | 2 | Phải tính `T_1` và một phần `T_2`; chi phí HMAC tăng đáng kể so với 64 byte. |

Số khối là `ceil(dkLen / 64)` khi PRF là HMAC-SHA512. **Độ dài digest không bằng entropy của mật khẩu**: tăng `dkLen` từ 32 lên 64 byte không khiến mật khẩu do người dùng đặt có thêm 256 bit bí mật. Để dùng trong password verifier, 32 hoặc 64 byte là ví dụ có thể gặp; hệ thống phải chọn và lưu chiều dài theo định dạng nhất quán.

## 4. Các tham số bắt buộc và cách lưu

| Thành phần | Vai trò | Lưu ý khi dùng PBKDF2-HMAC-SHA512 |
| --- | --- | --- |
| **Mật khẩu (P)** | Bí mật do người dùng cung cấp. | Phải sử dụng cùng cách chuyển từ chuỗi sang byte ở bước tạo và verify; không log. |
| **Salt (S)** | Dữ liệu ngẫu nhiên riêng cho từng bản hash. | Sinh mới bằng CSPRNG khi tạo hash; lưu cùng record; dùng lại salt cũ lúc verify. |
| **PRF** | `HMAC-SHA512` | Phải lưu/biết rõ thuật toán; không thể tự đổi từ SHA-256 sang SHA-512 mà mong kết quả khớp. |
| **Iteration count (c)** | Work factor, số vòng PRF. | Chọn bằng hướng dẫn hiện hành và benchmark; lưu vào record; giới hạn giá trị đọc từ dữ liệu. |
| **dkLen** | Độ dài kết quả, tính bằng byte. | Lưu hoặc cố định trong định dạng có phiên bản; không nhầm với entropy. |
| **Derived hash** | Kết quả dẫn xuất để xác minh. | Lưu dưới dạng byte hoặc Base64; không phải mật khẩu có thể giải mã. |
| **Phiên bản record** | Cách diễn giải metadata, bao gồm các profile được hỗ trợ. | Cần cho việc kiểm tra hash cũ và di chuyển tham số về sau. |

Ví dụ bản ghi ứng dụng **minh họa**:

```text
scheme:      pbkdf2-hmac-sha512
profile:     v2
iterations:  350000
salt_b64:    <base64-of-16-random-bytes>
dklen:       32
digest_b64:  <base64-of-derived-32-bytes>
```

Các giá trị trong ngoặc `<...>` là ký hiệu giữ chỗ, **không phải hash hợp lệ**. `350000` là con số minh họa cách lưu metadata, **không phải khuyến nghị cố định cho production**. Tiêu chuẩn, phần cứng và hướng dẫn cấu hình thay đổi theo thời điểm, nên cần rà soát và benchmark định kỳ.

### Salt có phải bí mật không?

**Không.** Salt phải ngẫu nhiên và riêng cho từng hash nhưng có thể được lưu công khai cạnh giá trị dẫn xuất. Salt ngăn hai người cùng mật khẩu tạo kết quả giống nhau và hạn chế việc tái sử dụng bảng tính sẵn trên nhiều tài khoản. Khi bảng xác thực bị lộ, đối thủ có thể biết cả salt và digest rồi thử các ứng viên với cùng `c`.

Một **pepper** có thể bổ sung bí mật do dịch vụ quản lý riêng theo thiết kế được đánh giá, nhưng pepper không phải salt và không được mặc định ghép tùy ý vào mật khẩu. Pepper cần cơ chế quản lý/khôi phục/xoay vòng vì mất pepper có thể khiến việc xác minh các record cũ không còn khả thi.

## 5. Cách chọn iteration count

Trong PBKDF2-HMAC-SHA512, số vòng `c` làm tăng công việc HMAC chủ yếu theo tỷ lệ gần tuyến tính khi các yếu tố khác cố định. Nó là tham số **chi phí tính toán**, không có ý nghĩa là dung lượng RAM lớn như `m` của Argon2id hoặc `N,r` của scrypt.

Để chọn `c` phù hợp:

1. Tham khảo tài liệu bảo mật được duy trì như **OWASP Password Storage Cheat Sheet**, các yêu cầu tuân thủ và hướng dẫn thư viện hiện hành; không áp dụng mãi một ngưỡng số vòng.
2. Benchmark trên máy chủ đại diện production, với PRF **HMAC-SHA512**, `dkLen` và các tham số thực tế.
3. Đo thời gian tạo hash, verify đơn lẻ và độ trễ p50/p95/p99 khi nhiều lượt xác minh đồng thời.
4. Kiểm tra CPU sử dụng, throughput, độ sâu hàng đợi, thời gian chờ và ảnh hưởng của đăng nhập thất bại.
5. Chọn số vòng vừa tăng chi phí dò đoán ngoại tuyến vừa giữ được ngân sách vận hành; ghi ngày đánh giá lại và kế hoạch nâng cấp.

**Tăng số vòng không phải luôn an toàn hơn trong thực tế** nếu khiến endpoint đăng nhập bị chiếm hết CPU bởi các yêu cầu giả mạo. Cần rate limit và giới hạn số phép xác minh song song để tránh tự tạo cơ hội từ chối dịch vụ.

### Ví dụ quan hệ giữa số vòng và chi phí

Nếu một phép tính với `c=200000` trên **một cấu hình máy giả định** mất `T` thời gian, tăng thành `c=400000` có thể khiến thời gian gần `2T`, nhưng không nên coi là chính xác trong mọi điều kiện.

Không suy ra được “một GPU chỉ thử được `1/T` mật khẩu mỗi giây”; đối thủ có thể tính trên nhiều bộ xử lý, tận dụng tối ưu HMAC và đầu tư thêm phần cứng. Việc đối chiếu với mức độ khó đoán của mật khẩu vẫn cần thiết: mật khẩu yếu có thể bị tìm ra trong vài lượt thử dù mỗi lượt đã tốn kém.

## 6. Thực hành: tạo và xác minh bằng Python

Python cung cấp API `hashlib.pbkdf2_hmac`. Thư viện xử lý toàn bộ các vòng HMAC và phép XOR theo đặc tả; ứng dụng cần đảm bảo tạo salt bằng CSPRNG, lưu đủ metadata và kiểm soát tham số trước khi chạy.

Ví dụ này chỉ để học, không phải một hệ thống xác thực hoàn chỉnh. Hai profile `v1` và `v2` minh họa cách chấp nhận hash cũ khi nâng cấp work factor; **các con số iteration không phải cấu hình khuyến nghị cho production**.

```python
import base64
import hashlib
import hmac
import secrets

SCHEME = "pbkdf2-hmac-sha512"
PROFILES = {
    "v1": {"iterations": 200_000, "dklen": 32, "salt_len": 16},
    "v2": {"iterations": 350_000, "dklen": 32, "salt_len": 16},
}
CURRENT_PROFILE = "v2"


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64decode(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def derive(password: str, salt: bytes, iterations: int, dklen: int) -> bytes:
    return hashlib.pbkdf2_hmac(
        "sha512",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=dklen,
    )


def create_password_record(password: str) -> dict:
    profile = PROFILES[CURRENT_PROFILE]
    salt = secrets.token_bytes(profile["salt_len"])
    derived = derive(password, salt, profile["iterations"], profile["dklen"])
    return {
        "scheme": SCHEME,
        "profile": CURRENT_PROFILE,
        "iterations": profile["iterations"],
        "dklen": profile["dklen"],
        "salt_b64": b64encode(salt),
        "digest_b64": b64encode(derived),
    }


def verify_password_record(password: str, record: dict) -> bool:
    # Chỉ nhận profile nằm trong danh sách cho phép để hạn chế DoS.
    if not isinstance(record, dict) or record.get("scheme") != SCHEME:
        return False
    profile = PROFILES.get(record.get("profile"))
    if profile is None:
        return False

    # Không tin các tham số lấy từ DB nếu chúng bị sửa hoặc hỏng.
    if (
        type(record.get("iterations")) is not int
        or type(record.get("dklen")) is not int
        or record["iterations"] != profile["iterations"]
        or record["dklen"] != profile["dklen"]
    ):
        return False

    try:
        salt = b64decode(record["salt_b64"])
        expected = b64decode(record["digest_b64"])
        if len(salt) != profile["salt_len"] or len(expected) != profile["dklen"]:
            return False
        actual = derive(password, salt, profile["iterations"], profile["dklen"])
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError):
        # Ứng dụng thật cần ghi nhận lỗi dữ liệu nội bộ riêng,
        # không tiết lộ chi tiết và không ghi mật khẩu vào log.
        return False


example = create_password_record("demo-only-not-a-real-password")
assert verify_password_record("demo-only-not-a-real-password", example)
assert not verify_password_record("wrong-demo-password", example)
```

Điểm cần rút ra:

- `secrets.token_bytes(16)` tạo **salt mới** bằng nguồn ngẫu nhiên mật mã mỗi lần tạo record.
- `hashlib.pbkdf2_hmac("sha512", ...)` chọn đúng PRF HMAC-SHA512.
- Password được chuyển thành UTF-8 **nhất quán** giữa tạo và verify. Tránh tự thay đổi quy tắc normalize Unicode hoặc cắt mật khẩu giữa hai giai đoạn.
- Salt, iteration count, `dklen` và tên scheme được lưu cùng digest. Hàm verify dùng **salt cũ đã lưu**, không sinh salt mới.
- `hmac.compare_digest` hỗ trợ so sánh byte theo cách giảm rò rỉ thời gian; nó không sửa được lỗi quản lý dữ liệu, rate limit hoặc phân quyền.
- Ví dụ chỉ hỗ trợ những profile đã cho phép. Khi thêm profile mới, phải lưu khả năng xác minh các profile cũ được cho phép trong giai đoạn di chuyển.

Trong Python, kiểu `str` và `bytes` có thể tồn tại trong bộ nhớ cho đến khi runtime thu hồi; đừng hứa có thể xóa hoàn toàn mật khẩu khỏi RAM chỉ bằng việc gán lại một biến. Hạn chế vòng đời dữ liệu bí mật, không gửi vào log/telemetry và dùng TLS khi truyền mật khẩu.

### Vì sao không băm lại với salt mới rồi so record?

```text
ĐÚNG:
  stored_record -> đọc salt, PRF, iterations, dklen cũ
  password vừa nhập -> PBKDF2-HMAC-SHA512 theo cấu hình cũ
  compare_digest với digest lưu

SAI:
  password vừa nhập -> tạo salt mới -> tạo record mới
  so toàn bộ record mới với record cũ
```

Với salt ngẫu nhiên khác nhau, cùng một mật khẩu thường cho digest khác nhau. Kết quả đó là hành vi mong muốn khi tạo hash, nhưng **không phải** cách xác minh mật khẩu cũ.

## 7. Benchmark số vòng HMAC-SHA512

Độ trễ password hashing phụ thuộc phần cứng, thư viện HMAC, cấu hình tiến trình và tải. Ví dụ sau chỉ minh họa cách **đo trên dữ liệu giả**; không dùng mật khẩu người dùng và không chạy benchmark tải cao trên dịch vụ production.

```python
from statistics import median
from time import perf_counter
import hashlib
import secrets

demo_password = secrets.token_bytes(24)
demo_salt = secrets.token_bytes(16)

for iterations in (200_000, 350_000):
    samples_ms = []
    for _ in range(8):
        started = perf_counter()
        hashlib.pbkdf2_hmac(
            "sha512",
            demo_password,
            demo_salt,
            iterations,
            dklen=32,
        )
        samples_ms.append((perf_counter() - started) * 1_000)
    print(iterations, "median_ms", round(median(samples_ms), 1))
```

Đoạn mã chưa đo p95/p99 dưới tải và không mô phỏng giới hạn throughput của đối thủ. Trên production, cần ghi nhận thêm số request đang xác minh đồng thời, CPU cực đại, độ trễ hàng đợi và lỗi khi bị rate limit. Một cấu hình “tốt” trên máy phát triển có thể khác đáng kể với máy xác minh thực tế.

**Đặc điểm cần nhớ:** PBKDF2-HMAC-SHA512 chủ yếu tăng chi phí **CPU**, chứ không đặt một mức bộ nhớ làm việc lớn tương tự memory cost của Argon2id/scrypt. Đối thủ có phần cứng tăng tốc vẫn có thể thử song song nhiều ứng viên. Nếu hạ tầng cho phép, nên cân nhắc Argon2id; trong các môi trường phải dùng PBKDF2, cần chọn iteration count phù hợp và áp dụng các lớp phòng vệ bổ sung.

## 8. So sánh với PBKDF2-HMAC-SHA256 và các KDF khác

| Cơ chế | PRF/chi phí chính | Bộ nhớ | Ghi chú thực hành |
| --- | --- | --- | --- |
| **PBKDF2-HMAC-SHA512** | HMAC-SHA512 lặp `c` vòng cho mỗi khối 64 byte. | Tương đối nhỏ. | Phù hợp trong một số môi trường tương thích/tuân thủ; cần benchmark số vòng. |
| **PBKDF2-HMAC-SHA256** | HMAC-SHA256 lặp `c` vòng cho mỗi khối 32 byte. | Tương đối nhỏ. | Không tự thay SHA256 bằng SHA512 khi verify hash cũ. |
| **Argon2id** | Memory cost `m`, time cost `t`, parallelism `p`. | Memory-hard. | Thường ưu tiên cho hệ thống mới khi thư viện và hạ tầng hỗ trợ. |
| **scrypt** | `N,r,p`, có yêu cầu bộ nhớ đáng kể. | Memory-hard. | Lựa chọn phù hợp theo ràng buộc hạ tầng và tương thích. |
| **bcrypt** | `cost` tăng chi phí tính toán gần theo hàm mũ. | Không có tham số bộ nhớ lớn như Argon2id/scrypt. | Phổ biến trong hệ thống cũ; nhiều triển khai chỉ xử lý 72 byte đầu của mật khẩu. |
| **SHA-512 đơn lẻ** | Một phép hash nhanh, không có work factor. | Nhỏ. | **Không dùng trực tiếp** để lưu mật khẩu. |

HMAC-SHA512 tạo digest dài hơn HMAC-SHA256 nhưng không có nghĩa nó “mạnh gấp đôi” khi dẫn xuất từ mật khẩu do con người chọn. Trên một số hệ thống 64 bit, các phép SHA-512 có thể có hiệu năng thuận lợi; trên những phần cứng khác quan hệ có thể thay đổi. Cấu hình PBKDF2-HMAC-SHA512 và PBKDF2-HMAC-SHA256 **không thể so sánh chỉ bằng số vòng lặp** vì PRF, tốc độ triển khai, số khối cần tính và khả năng tăng tốc khác nhau.

### Khi nào nên dùng PBKDF2-HMAC-SHA512?

- Hệ thống cũ đã dùng đúng scheme này, có đủ metadata và cần duy trì verifier đáng tin cậy.
- Giao thức, thư viện hoặc yêu cầu tuân thủ cho phép/chỉ định PBKDF2 với HMAC-SHA512.
- Hạ tầng chưa hỗ trợ lựa chọn memory-hard phù hợp và đã cân nhắc rủi ro trước phần cứng tấn công.

**PBKDF2 có trong một tiêu chuẩn không tự chứng nhận toàn bộ ứng dụng đạt FIPS hay chuẩn tuân thủ nào đó.** Tính tuân thủ còn phụ thuộc module mật mã được kiểm định, môi trường, cấu hình và quy trình vận hành. Với hệ thống mới, lựa chọn Argon2id thường đáng cân nhắc hơn khi không có ràng buộc khác.

## 9. Nâng cấp PBKDF2-HMAC-SHA512 khi số vòng cũ đã thấp

Số vòng lặp phù hợp tại thời điểm tạo tài khoản có thể không còn đáp ứng mức độ bảo vệ mong muốn vài năm sau. Hệ thống nên lưu phiên bản hoặc tham số theo record và có kế hoạch **rehash sau khi xác minh mật khẩu đúng**.

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Đọc record PBKDF2 có scheme, salt, iterations"]
    B --> C["Kiểm tra profile cũ được hỗ trợ và giới hạn tài nguyên"]
    C --> D["Verify với PRF, salt, iterations, dklen cũ"]
    D --> E{"Mật khẩu đúng?"}
    E -- "Không" --> F["Từ chối, trả lỗi chung và giới hạn thử"]
    E -- "Có" --> G{"Hash cần nâng cấp?"}
    G -- "Không" --> J["Kiểm tra tài khoản và MFA"]
    G -- "Có" --> H["Tạo hash mới bằng cấu hình hiện hành và salt mới"]
    H --> I["Ghi có điều kiện theo bản ghi cũ"]
    I --> J
    J --> K["Cấp phiên khi đủ mọi điều kiện xác thực"]
```

Sau khi `verify_password_record` trả kết quả đúng, có thể kiểm tra `record["profile"] != CURRENT_PROFILE` để tạo hash mới. Nếu chính sách hiện hành ưu tiên Argon2id, thay vì tăng vòng PBKDF2 có thể tạo **Argon2id hash mới** từ chính mật khẩu người dùng vừa nhập (sau khi verify thành công với scheme cũ).

Không thể chuyển trực tiếp một digest PBKDF2 cũ thành digest của **cùng mật khẩu gốc** dưới Argon2id hay số vòng PBKDF2 mới nếu không biết mật khẩu. Việc “băm tiếp hash cũ” sẽ tạo ra verifier có ngữ nghĩa khác và làm phức tạp thiết kế.

Để tránh một lần đăng nhập ghi đè việc đổi mật khẩu diễn ra đồng thời, hãy cập nhật hash theo bản ghi hoặc phiên bản đã đọc:

```sql
UPDATE user_accounts
SET password_hash = :new_hash
WHERE user_id = :user_id
  AND password_hash = :old_hash;
```

Nếu không có bản ghi nào được cập nhật, trạng thái có thể đã thay đổi; không ghi đè hash mới một cách cưỡng bức. Rehash phải có **salt mới**. Nếu tài khoản không đăng nhập trong thời gian dài và hash cũ không được phép tiếp tục xác minh, có thể cần quy trình đặt lại mật khẩu an toàn.

## 10. Bảo vệ luồng đăng nhập khi dùng PBKDF2

PBKDF2 làm **mọi lần xác minh** tốn CPU, kể cả yêu cầu đăng nhập sai. Tăng iteration count mà không điều tiết tài nguyên có thể khiến kẻ tấn công gửi nhiều yêu cầu song song làm quá tải dịch vụ.

Một hệ thống cần:

1. **Rate limit đa tín hiệu** theo tài khoản, nguồn yêu cầu và hành vi, tránh khóa tài khoản dễ bị lạm dụng.
2. **Giới hạn số phép KDF đồng thời** và tài nguyên worker; có timeout và hàng đợi có giới hạn.
3. **Giới hạn đầu vào**: độ dài mật khẩu theo chính sách, định dạng record, chiều dài salt/digest và tập iteration count được phép.
4. **Thông báo lỗi chung**, không trả cho người dùng biết tài khoản có tồn tại hay không. Nếu dùng dummy KDF cho tên đăng nhập không tồn tại để hạn chế chênh lệch thời gian, phải tính vào ngân sách CPU.
5. **MFA và quản lý phiên**: mật khẩu đúng không mặc nhiên cấp phiên; cần thêm bước khi chính sách yêu cầu.
6. **Bảo vệ dữ liệu xác thực và bản sao lưu** bằng phân quyền, mã hóa lưu trữ thích hợp, giám sát, và tránh ghi mật khẩu, hash hoặc pepper vào log.

**Rate limit bảo vệ đường đăng nhập trực tuyến, không chặn trực tiếp phép thử ngoại tuyến** nếu đối thủ đánh cắp bản hash. Ngược lại, tăng iteration count không thay thế MFA hoặc một chính sách mật khẩu dài, duy nhất và khó đoán.

## 11. Những lỗi thường gặp

| Sai lầm | Hậu quả hoặc hiểu lầm | Cách xử lý |
| --- | --- | --- |
| “SHA-512 có 512 bit nên mật khẩu rất mạnh.” | Digest dài không tăng entropy của mật khẩu do người dùng tự chọn. | Dùng mật khẩu khó đoán và KDF phù hợp; không đánh giá dựa trên số bit digest. |
| Dùng `SHA512(password)` thay PBKDF2-HMAC-SHA512. | Bỏ qua chi phí vòng lặp và salt riêng, khiến phép thử rẻ. | Dùng API PBKDF2 chuẩn với PRF rõ ràng và salt ngẫu nhiên. |
| Thêm salt vào SHA-512 rồi gọi là PBKDF2. | `SHA512(salt || password)` không có cấu trúc PBKDF2. | Dùng `pbkdf2_hmac("sha512", ...)` hoặc thư viện tin cậy. |
| Tạo salt mới ở bước đăng nhập. | Mật khẩu đúng không còn khớp digest đã lưu. | Dùng lại salt cũ trong record; sinh salt mới khi tạo hash mới. |
| Chỉ lưu digest, bỏ PRF, salt, iterations hoặc dkLen. | Không thể verify record cũ khi thay đổi cấu hình. | Lưu đủ metadata, có schema/profile và phiên bản rõ ràng. |
| Nhận iteration count từ DB mà không giới hạn. | Record hỏng hoặc bị sửa có thể gây tiêu thụ CPU ngoài ngân sách. | Chấp nhận các profile/giá trị đã phê duyệt và giới hạn thực thi. |
| Coi HMAC-SHA512 luôn mạnh hơn HMAC-SHA256 ở cùng số vòng. | Bỏ qua đặc tính PRF, hiệu năng và mô hình phần cứng. | So sánh theo tiêu chuẩn, cấu hình và benchmark thực tế. |
| Tự viết HMAC, XOR và khối `T_i` để tối ưu. | Dễ sai thứ tự byte, số vòng và cách cắt kết quả. | Dùng API PBKDF2 chuẩn và kiểm thử khả năng tương thích. |
| Dùng `==` để so byte digest trong verifier. | Có thể tạo khác biệt thời gian không cần thiết trong đường xác thực. | Dùng `hmac.compare_digest` hoặc API `verify` đã kiểm chứng. |
| Tăng vòng lặp vô hạn để chống brute force. | Gây độ trễ cao và tạo cơ hội DoS qua đăng nhập giả mạo. | Benchmark, rate limit và kiểm soát KDF đồng thời. |
| Cho rằng pepper và salt có cùng vai trò. | Quản lý bí mật sai và mất khả năng xác minh khi xoay khóa. | Salt công khai riêng từng hash; pepper nếu có được bảo vệ và có kế hoạch xoay vòng. |

## 12. Tình huống thực hành

**Tình huống A — Hai tài khoản dùng một mật khẩu.** Hệ thống dùng PBKDF2-HMAC-SHA512 với `c` và `dkLen` giống nhau, nhưng hai giá trị digest khác nhau.

*Phân tích:* Nếu salt được sinh độc lập, đây là điều mong đợi. Không cần tìm cách khiến digest giống nhau; chỉ cần verify mật khẩu đối với salt của từng record.

**Tình huống B — Chuyển từ HMAC-SHA256 sang HMAC-SHA512.** Đội phát triển đổi tên PRF trong mã và dùng HMAC-SHA512 để tính lại từ record PBKDF2-HMAC-SHA256 cũ, khiến mọi người dùng bị từ chối.

*Phân tích:* PBKDF2-HMAC-SHA256 và PBKDF2-HMAC-SHA512 tạo kết quả khác nhau. Phải verify với PRF **đã ghi trong record**, rồi mới tạo hash bằng cấu hình hiện hành sau khi người dùng nhập đúng mật khẩu.

**Tình huống C — CPU tăng mạnh trong giờ cao điểm.** Dịch vụ nâng iterations lên gấp bốn nhưng không tăng tài nguyên và không giới hạn phép xác minh chạy đồng thời.

*Phân tích:* Work factor tăng chi phí của cả đăng nhập hợp lệ lẫn yêu cầu xấu. Cần benchmark, giới hạn KDF đồng thời, rate limit và đánh giá lại cấu hình theo p95/p99.

**Tình huống D — Nhân viên kết luận PBKDF2-HMAC-SHA512 64 byte tương đương mật khẩu có 512 bit entropy.**

*Phân tích:* Kết quả dẫn xuất có 64 byte không chứng minh mật khẩu người dùng được chọn ngẫu nhiên từ không gian `2^512` khả năng. Đối thủ có thể thử mật khẩu phổ biến rất sớm; cần password manager, mật khẩu dài/duy nhất và chính sách chống mật khẩu đã lộ.

### Checklist triển khai PBKDF2-HMAC-SHA512

- [ ] Xác nhận mục đích là password hashing hoặc dẫn xuất khóa theo một thiết kế phù hợp, không nhầm hash với encryption.
- [ ] Dùng PRF `HMAC-SHA512` và API PBKDF2 được duy trì; không tự viết vòng HMAC/XOR.
- [ ] Tạo salt riêng bằng CSPRNG cho từng password hash, thường dùng ít nhất 16 byte.
- [ ] Chọn iteration count dựa trên hướng dẫn hiện hành, chuẩn áp dụng và benchmark thực tế.
- [ ] Lưu scheme/PRF, phiên bản, iterations, salt, dkLen và digest để verify record cũ.
- [ ] Kiểm tra profile/độ dài dữ liệu trước khi chạy KDF; so sánh digest an toàn.
- [ ] Khi đăng nhập, sử dụng **salt và PRF cũ**; không tự tạo hash mới để so chuỗi.
- [ ] Rehash sau khi xác minh đúng nếu cần nâng cấp, sinh salt mới và ghi có điều kiện.
- [ ] Giới hạn CPU, số lượt verify đồng thời, hàng đợi và áp dụng rate limit.
- [ ] Bảo vệ cơ sở dữ liệu, phiên đăng nhập, MFA, backup và dữ liệu bí mật.
- [ ] Có kế hoạch di chuyển sang Argon2id nếu phù hợp với nền tảng và yêu cầu bảo mật.

## 13. Ghi nhớ

**PBKDF2-HMAC-SHA512** sử dụng HMAC-SHA512 làm PRF lặp `c` vòng để dẫn xuất byte từ mật khẩu và salt. Nó khác với SHA-512 đơn lẻ ở cấu trúc, mục đích và khả năng điều chỉnh chi phí tính toán. Khi lưu mật khẩu, salt ngẫu nhiên riêng, metadata đầy đủ, số vòng phù hợp và phép so sánh an toàn là các thành phần bắt buộc.

PBKDF2 chủ yếu làm chậm thử đoán bằng **CPU**, không có memory hardness lớn như Argon2id hoặc scrypt. KDF mạnh không thay thế mật khẩu khó đoán, bảo vệ bảng hash, MFA hoặc giới hạn đăng nhập. Khi thay PRF hay nâng iterations, phải verify đúng hash cũ trước, sau đó mới tạo hash mới bằng salt mới và ghi cập nhật an toàn.

### Tài liệu tham khảo

- RFC 8018, [PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — thuật toán PBKDF2, PRF, salt, iteration count và phép tính các khối `T_i`.
- NIST, [SP 800-132: Recommendation for Password-Based Key Derivation](https://csrc.nist.gov/pubs/sp/800/132/final) — nguyên tắc sử dụng PBKDF2 để dẫn xuất vật liệu khóa.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — lựa chọn KDF, salt, work factor và di chuyển hash.
- Python, [`hashlib.pbkdf2_hmac` documentation](https://docs.python.org/3/library/hashlib.html#hashlib.pbkdf2_hmac) — API và ý nghĩa các tham số.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — bảo vệ mật khẩu và quy trình xác minh bí mật xác thực.
