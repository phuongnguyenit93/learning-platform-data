# Nhận diện hash cũ: bước đầu tiên để migration thuật toán mật khẩu an toàn

## 1. Vì sao phải nhận diện hash cũ trước khi nâng cấp?

Một hệ thống học tập đã hoạt động nhiều năm có thể lưu nhiều loại password verifier. Tài khoản mới sử dụng Argon2id, một phần tài khoản cũ sử dụng bcrypt, một nhóm trước đó dùng PBKDF2 và thậm chí một vài bản ghi rất cũ chỉ chứa chuỗi hex của hàm băm nhanh. Nếu ứng dụng đột ngột đổi mọi lần đăng nhập sang `Argon2id.verify()` mà không đọc được format cũ, hàng nghìn người dùng hợp lệ có thể bị khóa tài khoản.

Nguy hiểm hơn, nếu ứng dụng **đoán thuật toán bằng độ dài chuỗi** và tự thử nhiều kiểu băm tùy tiện, nó có thể mở rộng những mật khẩu được chấp nhận, tạo lỗi timing/account enumeration hoặc tiêu tốn CPU/RAM bất thường. Một hash có hình thức hợp lệ cũng **chưa chứng minh** nó được tạo bằng đúng thuật toán mà ta suy đoán.

Trong chương **Migration thuật toán** của mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, bài **“Nhận diện hash cũ”** hướng dẫn kiểm kê, phân loại và xác minh metadata của các password hash lịch sử trước khi chuyển dần sang cấu hình được duyệt. Đây là bước phục vụ mục tiêu lớn của mô-đun: **lưu/xác minh mật khẩu an toàn trước dò đoán ngoại tuyến**, không nhầm hashing với mã hóa có thể giải mã, dùng salt và work factor đúng cách, so sánh Argon2id/bcrypt/scrypt/PBKDF2, nâng cấp verifier và bảo vệ luồng đăng nhập.

Sau bài, bạn có thể:

1. Phân biệt **password hash, salted password hash, mật khẩu mã hóa và dữ liệu không rõ nguồn gốc**.
2. Đọc các dấu hiệu định dạng như `$argon2id$`, `$2b$`, các format PBKDF2/scrypt theo framework; biết giới hạn của nhận diện bằng prefix/regex.
3. Thu thập **metadata và thống kê an toàn**, không ghi secret hay hash người dùng vào log, ticket và báo cáo.
4. Thiết kế **registry verifier lịch sử** chỉ chấp nhận thuật toán/profile được phép, có trần chi phí và chính sách Unicode/pepper rõ ràng.
5. Phân luồng **rehash-on-login**, reset được xác minh hoặc xử lý đặc biệt cho các bản ghi không thể nhận diện, không làm mất dữ liệu và không tạo bypass.
6. Lập bộ kiểm thử cho format cũ, tài khoản đa phiên bản, cập nhật đồng thời, rollout và rollback.

**Nguyên tắc xuyên suốt:** nhận diện format là **phân loại ứng viên dựa trên bằng chứng**, không phải một phép xác thực. **Chỉ một verifier được chọn theo metadata đáng tin cậy** mới quyết định mật khẩu nhập vào có khớp hay không.

## 2. Password hash khác dữ liệu nào?

Một cơ sở dữ liệu cũ có cột `password`, `password_hash` hoặc `credential_value`; tên cột không đủ xác định nội dung.

| Dữ liệu nhìn thấy | Có thể là gì? | Điều không được suy ra |
| --- | --- | --- |
| Chuỗi `$argon2id$...` | Argon2id dạng PHC/string có tham số và salt | Không bảo đảm tham số đủ mạnh hoặc chuỗi chưa bị sửa |
| Chuỗi `$2b$...` | Một bcrypt verifier theo biến thể cụ thể | Không bảo đảm input policy, giới hạn byte hay work factor phù hợp |
| Chuỗi dài 32 ký tự hex | Có thể là MD5, token, ID, random bytes hay format riêng | **Không được khẳng định** là MD5 chỉ vì dài 32 hex |
| Chuỗi dài 40 ký tự hex | Có thể là SHA-1 hoặc dữ liệu khác | Không thể biết có salt/pepper hoặc tiền xử lý không |
| Chuỗi Base64 | Encoding của bytes hoặc verifier riêng | Base64 **không phải** thuật toán password hashing |
| Dữ liệu binary/hex được đặt tên `encrypted_password` | Có thể là ciphertext với IV/tag, hoặc hash | Không tự thử “giải mã” nếu chưa hiểu format và thẩm quyền |
| Cặp `salt` và `digest` trong hai cột | Có thể là PBKDF2/scrypt/hash tự thiết kế | Thiếu thuật toán, phiên bản, cost thì chưa thể verify đáng tin |
| Chuỗi có prefix của một framework | Verifier có cấu trúc theo framework | Không được diễn giải bằng parser của framework khác chỉ vì gần giống |

**Password hashing** tạo verifier một chiều: khi đăng nhập, tính/kiểm tra kết quả của mật khẩu ứng viên với salt/chi phí đã lưu. **Encryption** có khả năng giải mã nếu có khóa. Nếu một hệ thống cũ thật sự lưu mật khẩu có thể giải mã, đó là sự cố thiết kế cần đánh giá riêng; **không** được lợi dụng khả năng giải mã để đưa mật khẩu rõ vào log hoặc migration hàng loạt mà không có thiết kế kiểm soát phù hợp.

### 2.1. Salt, work factor và pepper là những chiều độc lập

- **Salt:** giá trị ngẫu nhiên riêng cho từng hash, thường lưu công khai cùng verifier; giúp ngăn tái sử dụng bảng hash tính sẵn và phân biệt hai tài khoản dùng cùng mật khẩu.
- **Work factor:** số vòng lặp, bộ nhớ, thời gian hoặc tham số song song làm tăng chi phí đoán mật khẩu. Argon2id và scrypt có yếu tố memory-hard; bcrypt và PBKDF2 dùng mô hình chi phí khác.
- **Pepper:** bí mật tùy chọn ở ngoài database, thường qua KMS/HSM/secret manager. Pepper không thay thế salt; cần quản lý phiên bản khóa và quy trình xử lý khi khóa cũ không còn.

Một chuỗi hash có salt và cost **không mặc nhiên** chứng minh các giá trị đó đủ mạnh hoặc được tạo bằng CSPRNG tốt. Phải đối chiếu policy và lịch sử phát hành.

## 3. Bắt đầu từ bằng chứng: nguồn gốc đáng tin hơn hình dáng chuỗi

Đừng mở đầu dự án bằng câu “viết regex để đoán tất cả hash”. Hãy ưu tiên thông tin nguồn:

1. **Schema và migration history đáng tin:** cột `algorithm`, `hash_version`, `iterations`, `input_policy`, `pepper_version`, timestamp thay đổi format.
2. **Lịch sử triển khai/phiên bản ứng dụng:** thời điểm thư viện hoặc framework nào tạo bản ghi; không suy toàn bộ từ ngày đăng ký nếu dữ liệu từng bị import.
3. **Định dạng tự mô tả của verifier:** prefix, tham số, salt và digest có thể được parser chính thức đọc.
4. **Fixture tổng hợp** tạo bằng những phiên bản đã sử dụng: chứng minh verify tương thích ở môi trường được kiểm soát.
5. **Bằng chứng vận hành sau thử nghiệm:** tỷ lệ legacy verify, exception, fallback và nhu cầu reset; không dùng mật khẩu thật để “đoán thuật toán”.

### 3.1. Ba mức tin cậy trong quá trình phân loại

| Mức | Ví dụ | Có thể làm gì? |
| --- | --- | --- |
| **Đã xác định bằng provenance** | Metadata server ghi thuật toán/phiên bản và parser đúng | Chọn verifier đã được phép với tham số được kiểm tra |
| **Ứng viên theo cấu trúc** | Prefix bcrypt/PHC hợp lệ nhưng thiếu lịch sử rõ ràng | Đưa vào báo cáo/điều tra; đối chiếu registry, **không tự cấp quyền** |
| **Không rõ hoặc xung đột** | Hex 40 ký tự không biết công thức, format tự chế, metadata sai | Quarantine/đường reset hợp lệ; **không thử bừa** |

Một dấu hiệu nhận diện không phải lời bảo đảm an toàn. Parser chuyên dụng giúp tránh lỗi, nhưng **nguồn gốc và chính sách chấp nhận format** mới là cơ sở quyết định verifier nào được gọi.

## 4. Các định dạng thường gặp: biết dấu hiệu và giới hạn suy luận

### 4.1. Argon2id, Argon2i và Argon2d

Chuỗi PHC-like của Argon2 thường có cấu trúc:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<digest-base64>
```

Các phần chính:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `argon2id` | Prefix | Biến thể Argon2 được dùng |
| `v=19` | Version | Phiên bản thuật toán/encoding được thư viện hỗ trợ |
| `m=65536` | KiB | Tham số bộ nhớ được mã hóa trong verifier |
| `t=3` | Passes | Tham số thời gian/iterations của Argon2 |
| `p=1` | Lanes | Parallelism |
| `salt` | Base64-like | Salt của bản ghi; không bí mật |
| `digest` | Base64-like | Kết quả dẫn xuất dùng để verify |

Hai prefix `$argon2i$` và `$argon2d$` cũng có thể tồn tại trong dữ liệu lịch sử. Nếu chiến lược hiện tại ưu tiên **Argon2id**, không nên tạo hash mới bằng biến thể yếu/không phù hợp chỉ để giữ tương thích; thay vào đó **chỉ cho phép verify lịch sử khi đã đánh giá rủi ro**, sau đó migrate về Argon2id khi có mật khẩu hợp lệ.

**Cảnh báo:** các thư viện/phần mềm có thể dùng định dạng bọc khác nhau (ví dụ thêm tiền tố framework). Regex trên `$argon2id$` chỉ nhận diện **ứng viên PHC**, không đủ làm hàm verify hoặc khẳng định độ an toàn của tham số. Nếu `m` hoặc `t` trong hash do kẻ tấn công kiểm soát bị đặt quá cao, một lời gọi verify thiếu giới hạn có thể gây **cạn RAM/CPU**.

### 4.2. bcrypt và các prefix lịch sử

Bcrypt hash thường bắt đầu bằng những prefix như:

```text
$2a$<cost>$<salt-and-hash-data>
$2b$<cost>$<salt-and-hash-data>
$2y$<cost>$<salt-and-hash-data>
```

Một số môi trường lịch sử có `$2x$` hoặc biến thể đặc thù. Không kết luận các prefix có **cùng semantics trên mọi thư viện**; cần đối chiếu thuật toán/bản vá và cách phần mềm đã tạo hash. Chuỗi bcrypt thường dài **60 ký tự ASCII**, chứa cost và phần salt/hash theo bảng ký tự riêng, nhưng **60 ký tự không phải bằng chứng duy nhất**.

Đặc biệt, nhiều triển khai bcrypt truyền thống chỉ xét **tối đa 72 byte** đầu vào; một số phiên bản cũ cắt phần dư, trong khi phiên bản mới có thể ném lỗi. Đây là vấn đề **byte UTF-8**, không phải 72 ký tự hiển thị.

```python
password = "🔒" * 19
assert len(password) == 19
assert len(password.encode("utf-8")) == 76
```

Nếu tài khoản legacy từng được tạo bởi phiên bản bcrypt có cắt input, verifier tương thích phải được thiết kế có phạm vi và kiểm thử rõ ràng; không **âm thầm** cắt mật khẩu mới hay thử nhiều phiên bản đầu vào tùy tiện.

### 4.3. PBKDF2: không có một prefix chung cho mọi thư viện

PBKDF2 là một họ hàm dẫn xuất khóa dựa trên HMAC, ví dụ **PBKDF2-HMAC-SHA256**. Một số framework lưu chuỗi dạng:

```text
pbkdf2_sha256$<iterations>$<salt>$<digest>
```

Đây là ví dụ cấu trúc được nhiều người biết từ **Django**, không phải cú pháp chuẩn chung của mọi ứng dụng. Ứng dụng khác có thể lưu:

```text
algorithm = pbkdf2_hmac_sha256
iterations = 600000
salt = <binary/base64/hex>
digest = <binary/base64/hex>
input_policy = <version>
```

Thấy một digest 32 byte hoặc 64 ký tự hex **không cho biết** nó được tạo bằng PBKDF2, SHA-256 trực tiếp hay công thức riêng. Nếu thiếu số iterations, salt và encoding, không thể “tự dựng” verifier đáng tin chỉ từ tên cột.

### 4.4. scrypt: nhiều cách serialize

Scrypt có tham số chi phí thường được biểu diễn dưới dạng `N, r, p`, salt và derived key. Các thư viện có thể dùng `$scrypt$...`, format riêng theo framework hoặc cột metadata tách rời.

**Không có một quy tắc duy nhất** rằng cứ `$scrypt$` là đọc được bằng mọi thư viện scrypt. Cần biết rõ library/format đã tạo bản ghi, đơn vị tham số, kích thước khóa dẫn xuất và cách mã hóa salt/digest. Khi kiểm tra, đặt trần CPU/RAM cho dữ liệu metadata **trước** khi gọi scrypt.

### 4.5. MD5, SHA-1, SHA-256 trực tiếp và chuỗi tự chế

Một hệ thống rất cũ có thể lưu:

```text
md5(password)
sha1(password)
sha256(password)
sha256(salt || password)
sha256(password || salt)
sha256(sha256(password))
sha256(username || ":" || password)
```

Đây là **các ví dụ công thức không phù hợp để lưu mật khẩu mới**. SHA-256/MD5/SHA-1 đơn thuần quá nhanh, nhiều công thức tự chế dễ mắc lỗi, và cả việc có salt cố định cũng không tạo work factor thích hợp.

Chỉ riêng độ dài hex **không giúp phân biệt** những công thức này. Đặc biệt, đừng chọn một thuật toán khác sau mỗi lần thất bại rồi tiếp tục cho đến khi có một kết quả khớp. Nếu không có metadata/lịch sử đáng tin để nhận diện, phải dùng **quy trình reset đã xác minh** hoặc điều tra riêng.

## 5. Kiểm kê an toàn: ưu tiên số liệu tổng hợp, không xuất verifier hàng loạt

Việc mở rộng báo cáo “bao nhiêu tài khoản dùng thuật toán nào?” không đòi hỏi đưa tất cả hash vào spreadsheet, log CI hoặc dashboard.

### 5.1. Metadata inventory nên có gì?

| Thuộc tính tổng hợp | Giá trị mẫu | Mục đích |
| --- | --- | --- |
| `scheme_category` | Argon2id, bcrypt, PBKDF2, scrypt, unknown | Nhìn tỷ lệ nhóm legacy |
| `format_version` | PHC v19, bcrypt variant, framework version | Nhận diện yêu cầu parser/verify |
| `cost_bucket` | Argon2id theo `m,t,p` hoặc bcrypt cost | Đánh giá phân bố work factor |
| `salt_length_bucket` | 8/16/32 byte, missing, unknown | Tìm vấn đề dữ liệu lịch sử |
| `input_policy_version` | `raw_utf8_v0`, `nfc_utf8_v1` | Đảm bảo tương thích Unicode |
| `pepper_key_version` | key id/alias, không phải giá trị secret | Lập kế hoạch KMS/rotation |
| `last_hash_update_period` | Theo tháng/quý, không chứa bí mật | Ước lượng tốc độ migration |
| `count` | Số tài khoản theo nhóm | Lập ngân sách và đánh giá tiến độ |

**Không ghi** password hash đầy đủ, salt+hash theo từng người, password ứng viên, OTP, reset token hoặc pepper vào metrics/log. Hash vẫn là dữ liệu nhạy cảm: một người có bản sao có thể thử mật khẩu **ngoại tuyến**.

Nếu cần truy vấn trực tiếp database để kiểm kê, dùng tài khoản **read-only được phân quyền**, audit query, giới hạn dữ liệu trả về, không xuất bản sao dư thừa. Với dữ liệu người dùng, tuân thủ chính sách riêng tư và lưu trữ của hệ thống.

### 5.2. Báo cáo tránh đưa định danh rõ

Ví dụ:

```text
argon2id_current:       61.2%
argon2id_legacy_cost:   16.7%
bcrypt_legacy:          13.8%
pbkdf2_legacy:           5.4%
scrypt_legacy:           1.7%
unknown_or_malformed:    1.2%
```

Các tỷ lệ trên **hoàn toàn giả định để minh họa báo cáo**, không phải dữ liệu thực tế hoặc benchmark. Chỉ dùng tỷ lệ tổng hợp đã được phép công bố. Trong nhóm nhỏ, ngay cả số liệu có ít bản ghi cũng có thể gián tiếp tiết lộ trạng thái tài khoản; cần chính sách k-anonymity hoặc trần hiển thị nếu áp dụng.

## 6. Nhận diện bằng parser: bộ phân loại chỉ đưa ra ứng viên

Regex hữu ích cho **inventory ngoại tuyến có kiểm soát**, nhưng không nên để nó quyết định “mật khẩu đúng”. Ví dụ Python dưới đây phân loại một số dạng thường gặp **không gọi KDF**, không thử password, không trả về giá trị hash. Đây **không phải parser đầy đủ** cho mọi format và **không được dùng thay verifier**.

### 6.1. Python: phân loại prefix/format ở mức thận trọng

```python
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Classification:
    candidate_family: str
    confidence: str
    note: str


_BCRYPT = re.compile(
    r"\A\$2(?P<variant>[abxy])\$(?P<cost>[0-9]{2})\$"
    r"(?P<payload>[./A-Za-z0-9]{53})\Z"
)
_ARGON2 = re.compile(
    r"\A\$(?P<variant>argon2id|argon2i|argon2d)"
    r"\$v=(?P<version>[0-9]{1,3})"
    r"\$m=(?P<m>[0-9]{1,9}),t=(?P<t>[0-9]{1,6}),"
    r"p=(?P<p>[0-9]{1,6})"
    r"\$(?P<salt>[A-Za-z0-9+/]+)"
    r"\$(?P<digest>[A-Za-z0-9+/]+)\Z"
)
_HEX = re.compile(r"\A[0-9a-fA-F]+\Z")


def classify_candidate(stored: object) -> Classification:
    if not isinstance(stored, str):
        return Classification("unknown", "none", "Non-text input")
    if not 1 <= len(stored) <= 1024 or "\x00" in stored:
        return Classification("unknown", "none", "Invalid size or NUL")

    bcrypt_match = _BCRYPT.fullmatch(stored)
    if bcrypt_match:
        cost = int(bcrypt_match["cost"])
        if 4 <= cost <= 31:
            return Classification(
                "bcrypt", "format_candidate",
                "Prefix/shape only; check library and policy",
            )
        return Classification("unknown", "none", "Invalid bcrypt cost")

    argon2_match = _ARGON2.fullmatch(stored)
    if argon2_match:
        return Classification(
            argon2_match["variant"], "format_candidate",
            "PHC-like; validate version, cost and bytes",
        )

    # Chỉ nhận diện format CỤ THỂ của một framework.
    if stored.startswith("pbkdf2_sha256$"):
        return Classification(
            "django_pbkdf2_sha256", "prefix_candidate",
            "Needs framework-specific parser and provenance",
        )

    if stored.startswith("scrypt$") or stored.startswith("$scrypt$"):
        return Classification(
            "scrypt_unknown_format", "prefix_candidate",
            "No universal scrypt serialized format",
        )

    if _HEX.fullmatch(stored) and len(stored) in (32, 40, 64):
        return Classification(
            "ambiguous_hex_digest", "ambiguous",
            "Length is not sufficient to identify an algorithm",
        )

    return Classification("unknown", "none", "Needs investigation")
```

Mã cố ý có một số giới hạn:

1. Regex PHC minh họa giả định **thứ tự `m,t,p` cụ thể** và một số biến thể encoding. Hash hợp lệ do thư viện khác serialize có thể bị phân loại `unknown`; **không vì vậy kết luận hash bị hỏng**.
2. Một chuỗi do kẻ tấn công cố tình giả dạng có thể khớp pattern. Kết quả `format_candidate` chỉ là **bằng chứng cấu trúc**, không phải `algorithm_verified`.
3. Với Argon2, code **chưa** kiểm tra phiên bản được hỗ trợ, salt/digest length sau giải mã, giới hạn CPU/RAM hoặc ý nghĩa tham số. Các kiểm tra này phải được làm bởi **parser chính thức + policy server** trước khi gọi verify.
4. Với Django PBKDF2 và scrypt, code chỉ đánh dấu prefix; không dùng `split("$")` tùy tiện trên dữ liệu lạ rồi chạy KDF ngay.
5. Bỏ qua các format không biết là lựa chọn **cố ý an toàn hơn đoán bừa**. Hệ thống có thể bổ sung parser có kiểm thử khi xác định được nguồn gốc.
6. Việc phân loại trong quá trình kiểm kê vẫn xử lý dữ liệu nhạy cảm; chạy trên môi trường phân quyền phù hợp, không log nguyên văn `stored`.

### 6.2. Test cho bộ phân loại

```python
def test_classification_candidates():
    bcrypt_shape = "$2b$12$" + "a" * 53
    phc_shape = (
        "$argon2id$v=19$m=65536,t=3,p=1$"
        + "c29tZXNhbHQ" + "$" + "c29tZWRpZ2VzdA"
    )

    assert classify_candidate(bcrypt_shape).candidate_family == "bcrypt"
    assert classify_candidate(phc_shape).candidate_family == "argon2id"

    # Những giá trị HEX này chỉ để test format, không phải hash thật.
    ambiguous = "a" * 40
    assert (
        classify_candidate(ambiguous).candidate_family
        == "ambiguous_hex_digest"
    )
    assert classify_candidate("not-a-verifier").candidate_family == "unknown"
```

**Quan trọng:** `bcrypt_shape` và `phc_shape` trong test chỉ **giống về cấu trúc**, không phải password verifier thực có thể verify. Bộ compatibility test mật mã cần **fixture được tạo thật bằng thư viện lịch sử** với password tổng hợp.

## 7. Khi nào phải từ chối metadata hoặc chi phí quá lớn?

Nhiều KDF đọc tham số ngay từ hash. Nếu một endpoint có thể bị ép chạy với tham số không được kiểm soát, nó có thể dùng quá nhiều CPU/RAM dù mật khẩu sai.

| Trường | Ví dụ rủi ro | Kiểm soát |
| --- | --- | --- |
| Argon2 `m` | Yêu cầu bộ nhớ cực lớn | Giới hạn memory cost và tổng concurrency theo cấu hình |
| Argon2 `t`, `p` | CPU/thời gian và số lanes bất thường | Tập profile được phép, benchmark và quota |
| scrypt `N,r,p` | Vượt memory cap hoặc tốn CPU | Bound metadata, dùng memory cap của API và rate limit |
| PBKDF2 `iterations` | Số vòng lặp không hữu hạn thực tế | Allowlist/versioned profile hoặc trần iterations |
| bcrypt `cost` | Cost rất cao làm nghẽn xử lý | Chỉ verify các mức cost legacy đã từng phát hành hoặc được duyệt |
| Input password | String rất dài hoặc Unicode lỗi | Giới hạn payload/bytes và strict encoding trước KDF |
| Hash string | Độ dài vô lý, delimiter lặp | Giới hạn kích thước và parse fail-closed |

### 7.1. Không bác bỏ hash yếu chỉ vì không đạt profile mới

Một profile legacy dùng bcrypt cost thấp hơn hiện tại có thể vẫn cần được **verify tạm thời** để người dùng chuyển sang hash mạnh. Phải phân biệt:

- **Floor để tạo hash mới:** chỉ dùng policy hiện hành, không phát hành thêm verifier yếu.
- **Tập profile cho phép verify legacy:** có thể gồm cost thấp từng tồn tại, nhưng phải được phê duyệt và theo dõi.
- **Upper bound chống DoS:** chặn metadata gây tiêu thụ không kiểm soát dù có prefix hợp lệ.

Không đơn giản dùng một ngưỡng duy nhất như “iterations phải lớn hơn 600.000” cho tất cả hash legacy, vì làm vậy có thể khóa các tài khoản cần migration.

### 7.2. Parameter injection và giá trị từ client

Ứng dụng không được nhận `algorithm=md5` hoặc `work_factor=1` từ JSON đăng nhập rồi dùng làm quyết định verify. Các tham số thuật toán chỉ được lấy từ **record đã xác định bởi server** và phải đi qua parser/registry có kiểm soát. Nếu database bị sửa độc hại, validation metadata giúp giảm rủi ro resource exhaustion, dù không thể thay thế bảo vệ toàn vẹn database.

## 8. Từ kết quả nhận diện đến verifier registry

Sau khi nhận diện và xác minh nguồn gốc, ứng dụng cần một **registry các verifier được hỗ trợ**. Registry không chỉ là bảng tên hàm; nó là chính sách bao gồm thuật toán, phiên bản định dạng, input policy và giới hạn chi phí.

```text
credential_profile_id    -> verifier chính xác
----------------------------------------------------------
argon2id_phc_v19         -> Argon2id PHC parser + verify
legacy_bcrypt_2b         -> bcrypt 2b + legacy input policy
legacy_bcrypt_2y         -> bcrypt variant có hỗ trợ rõ ràng
legacy_pbkdf2_django     -> Django PBKDF2 SHA256 verifier
legacy_scrypt_v1         -> scrypt custom format v1 parser
unknown                  -> không có verifier tự động
```

**Không cho client chọn profile.** Giá trị profile nên được lưu ở server hoặc suy từ format đã được parser/nguồn gốc phê duyệt. Một record có format không khớp profile đáng tin cậy cần bị từ chối/điều tra, không “thử profile khác cho đến khi khớp”.

### 8.1. Pseudocode luồng verify theo profile

```python
def authenticate_with_profile(account, candidate_password, registry):
    """
    PSEUDOCODE: adapter triển khai verify thực phải đến từ
    thư viện mật mã đã kiểm thử; không tự viết KDF.
    """
    profile_id = account.credential_profile_id
    verifier = registry.get(profile_id)
    if verifier is None:
        return "RECOVERY_REQUIRED"  # Không bypass xác thực.

    # Verifier biết đúng input policy, parser, salt, cost và bounds.
    verifier.validate_stored_record(account.credential_record)
    matched = verifier.verify(
        account.credential_record, candidate_password
    )
    if not matched:
        return "INVALID_CREDENTIALS"

    # Chưa phải full login: còn risk/MFA/account state.
    if verifier.needs_migration(account.credential_record):
        propose_rehash_after_verified_password(
            account, candidate_password
        )
    return "PASSWORD_VERIFIED_ONLY"
```

Đây **không phải code chạy độc lập**; các tên class/hàm adapter là ký hiệu kiến trúc. Trong thực tế, lỗi parser/hash hỏng phải được xử lý có giám sát, trả lỗi công khai chung và không phát hành session; không để exception lạ tự động chuyển sang một verifier yếu hơn.

### 8.2. Chống timing và account enumeration

Nếu chỉ tài khoản có hash lạ trả `500 Unsupported hash` trong khi tài khoản không tồn tại trả `401`, kẻ tấn công có thể suy ra trạng thái. Cần có **lỗi công khai nhất quán**, theo dõi chi tiết qua audit nội bộ tối thiểu.

Dummy verify có thể giúp giảm chênh lệch giữa tài khoản có/không có, nhưng gây CPU/RAM thật. Đặt giới hạn thử và KDF concurrency **trước** bước hash, đặc biệt trong giai đoạn nhiều thuật toán lịch sử có cost rất khác nhau.

## 9. Mật khẩu Unicode, byte encoding và bcrypt legacy

Nhận diện đúng `$2b$` hoặc `$argon2id$` vẫn chưa đủ để verify nếu hệ thống đã thay đổi **biến đổi mật khẩu trước khi hash**.

Ví dụ hai chuỗi thường hiển thị gần như giống nhau:

```python
import unicodedata

composed = "\u00e9"
decomposed = "e\u0301"

assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
assert composed.encode("utf-8") != decomposed.encode("utf-8")
```

Nếu hash legacy được tạo bằng `raw_utf8_v0`, không thể tự bật `nfc_utf8_v1` khi verify và tuyên bố behavior giữ nguyên. Thay đổi normalization có thể khiến một số chuỗi trước kia khác nhau giờ được chấp nhận như nhau.

| Khác biệt lịch sử | Ảnh hưởng | Quyết định cần lưu |
| --- | --- | --- |
| UTF-8 raw vs NFC | Composed/decomposed có thể verify khác | `input_policy_version` |
| UTF-8 vs encoding cũ khác | Password có dấu/emoji có thể thất bại | Nguồn dữ liệu và kế hoạch chuyển đổi |
| Trim/lowercase ngầm | Biến mật khẩu khác nhau thành giống nhau | Không áp lại mù quáng; chỉ giữ legacy có kiểm soát |
| bcrypt cắt 72 byte | Hai mật khẩu chung tiền tố có thể khớp | Quy tắc xác minh legacy theo phiên bản cụ thể |
| NUL byte trong thư viện cũ | Có thể bị cắt ở NUL trong API cũ | Fixture kiểm thử và giới hạn đường xác minh |
| Pepper trước/sau KDF | Thay đổi công thức bảo vệ | Metadata phiên bản, quyền truy cập khóa |

Không “chữa” bằng cách thử mọi dạng Unicode, cắt byte ở nhiều vị trí hay encode Latin-1 rồi UTF-8 cho đến khi một hash khớp. **Chỉ duy trì những đường legacy đã xác định, được đánh giá và có kế hoạch loại bỏ**.

## 10. Những hash quá cũ hoặc không rõ nguồn gốc cần xử lý ra sao?

Không phải record nào cũng có thể tự động migrate trong một lần đăng nhập.

### 10.1. Có metadata đủ, nhưng thuật toán đã yếu

Ví dụ ứng dụng xác định được bản ghi từng dùng **unsalted SHA-1**. Có thể xem xét verifier lịch sử **tạm thời và có kiểm soát** chỉ để xác minh người dùng và chuyển sang thuật toán mạnh, nhưng phải cân nhắc rằng hash rất yếu có thể đã bị dò đoán trước. Nếu có bằng chứng compromise hoặc rủi ro không chấp nhận được, **không nên chỉ tin mật khẩu có thể đã lộ**; thay bằng reset/step-up/recovery phù hợp.

Lựa chọn phụ thuộc nguồn bằng chứng, chính sách bảo mật và khả năng chứng minh chủ thể. Không có một quy tắc rằng mọi hash yếu đều được phép giữ verifier legacy mãi mãi.

### 10.2. Không biết công thức hoặc format mâu thuẫn

Nếu chỉ biết một chuỗi `64 hex` mà không có thuật toán/salt/cost/encoding, **không thể xác định chắc chắn** bằng trực giác. Đừng so thử lần lượt MD5, SHA-1, SHA-256, double-hash và các công thức tùy ý trên mật khẩu người dùng.

Các lựa chọn an toàn hơn:

1. Đối chiếu lịch sử phát hành/schema, backup metadata được phép truy cập và thông tin provenance của hệ thống.
2. Nếu vẫn không đủ bằng chứng, đánh dấu record **unknown** và không tự verify bằng bất kỳ công thức đoán mò nào.
3. Cung cấp **password reset/recovery đã được xác minh** theo kênh và mức rủi ro phù hợp.
4. Theo dõi số tài khoản còn lại, không ghi hash/secret vào hệ thống hỗ trợ.
5. Có ngày dừng hỗ trợ legacy và phương án cho tài khoản lâu không hoạt động.

### 10.3. Không rehash hash cũ thành Argon2id

Sai:

```text
new_hash = Argon2id( old_sha1_hash )
```

Nếu chỉ băm lại **digest** cũ, chuỗi SHA-1 có thể trở thành **password-equivalent secret**: kẻ nắm digest cũ có thể mô phỏng bước tạo verifier mới hoặc hưởng lợi từ tính dễ đoán của hash gốc. “Double hash” không tự chuyển rủi ro của password legacy sang mật khẩu mạnh; còn có thể phá khả năng đăng nhập của người dùng.

Đúng:

```text
1. Nhận password ứng viên qua kênh an toàn.
2. Verify theo thuật toán/encoding legacy đã được xác định.
3. Đánh giá trạng thái compromise + MFA/risk policy.
4. Khi được phép migrate, hash chính password ứng viên bằng
   Argon2id hiện tại với salt CSPRNG mới.
5. Cập nhật verifier có điều kiện, không ghi đè password change.
```

**Không thể giải mã password hash để lấy password gốc**. Nếu không có password ứng viên được xác minh, con đường đúng là reset/recovery hợp lệ.

## 11. Chiến lược migration: read old, write new

Mục tiêu lâu dài là giảm dần số tài khoản dùng thuật toán/cost cũ mà không làm người dùng hợp lệ bị khóa.

```mermaid
flowchart TD
    A["Nhận username + password qua TLS"] --> B["Rate limit, input limit, KDF concurrency"]
    B --> C["Lấy profile/metadata đáng tin từ DB"]
    C --> D{"Profile có trong allowlist?"}
    D -->|Không| E["Từ chối an toàn / recovery đã xác minh"]
    D -->|Có| F["Parse có giới hạn, verify bằng legacy hoặc current"]
    F --> G{"Khớp password?"}
    G -->|Không| H["Lỗi chung, không cấp session"]
    G -->|Có| I["Đánh giá account compromise/MFA/risk"]
    I --> J{"Có đủ điều kiện rehash?"}
    J -->|Không| K["Tiếp tục theo login policy"]
    J -->|Có| L["Hash password ứng viên bằng Argon2id profile mới + salt mới"]
    L --> M["Conditional update, ghi audit tối thiểu"]
    M --> K
```

### 11.1. Điều kiện chọn thuật toán đích

Với phần lớn hệ thống mới, Argon2id là lựa chọn đáng cân nhắc khi thư viện được duy trì và hạ tầng cho phép. Scrypt, bcrypt hoặc PBKDF2 có thể thích hợp tùy yêu cầu lịch sử, môi trường và chính sách tuân thủ. **Không chỉ xem tên thuật toán**: cần chọn work factor có benchmark, salt độc lập, input policy và khả năng verify lâu dài.

Nếu có ràng buộc FIPS hay yêu cầu chuyên biệt, lựa chọn thuật toán và provider phải được phê duyệt theo ngữ cảnh, không suy ra một cấu hình duy nhất áp dụng cho mọi tổ chức.

### 11.2. Một số chính sách hỗ trợ chuyển đổi

| Hướng | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| **Rehash-on-login** | Người dùng thường xuyên đăng nhập, legacy verify còn an toàn để hỗ trợ tạm | Tài khoản không hoạt động vẫn ở format cũ; verify + rehash tăng KDF tải |
| **Buộc reset có kiểm chứng** | Verifier quá yếu, không nhận diện được hoặc có bằng chứng lộ | Tăng ma sát, cần kênh khôi phục tin cậy và hỗ trợ |
| **Grace period cho legacy** | Cần duy trì khả năng truy cập trong thời gian chuyển đổi | Cần hạn thời gian, giám sát và giới hạn rủi ro |
| **Ngừng hỗ trợ format** | Dữ liệu đã migrate hoặc có đường reset an toàn | Có thể ảnh hưởng tài khoản cũ không hoạt động |
| **Pepper/key rotation theo phiên bản** | Kiến trúc dùng pepper bảo vệ verifier | Cần quản lý khóa cũ và mới, không thể bỏ secret cũ tùy tiện |

## 12. Tránh race condition giữa rehash và đổi/reset mật khẩu

Một lỗi nguy hiểm:

```text
Request A: verify mật khẩu cũ thành công, bắt đầu rehash.
Request B: người dùng reset và đặt mật khẩu mới, DB ghi hash mới.
Request A: rehash xong, ghi đè DB bằng hash của mật khẩu cũ.

=> Mật khẩu cũ lại trở nên hợp lệ.
```

Không cập nhật hash bằng thao tác `UPDATE accounts SET password_hash = :new WHERE account_id = :id` không điều kiện.

### 12.1. Conditional update minh họa

```sql
-- Pseudocode; cú pháp tùy hệ quản trị.
UPDATE accounts
SET password_hash = :new_argon2id_hash,
    credential_profile_id = 'argon2id_current',
    hash_updated_at = :now
WHERE account_id = :account_id
  AND password_hash = :previous_hash
  AND credential_profile_id = :previous_profile
  AND credential_version = :expected_credential_version;
```

Đọc số hàng được cập nhật: **0 hàng** nghĩa là có xung đột hoặc trạng thái đã đổi; không retry mù quáng ghi hash cũ. Với schema không lưu hash trong cột text đơn hoặc có metadata tách rời, phải đảm bảo cập nhật **cùng transaction**.

Khi chỉ rehash **cùng password**, không được tự cập nhật `password_changed_at` như thể người dùng đã chọn mật khẩu mới, và không xóa cờ compromise/forced reset. Khi người dùng đổi mật khẩu thật, thao tác đó nên tăng `credential_version` và xử lý session/refresh token theo chính sách.

### 12.2. Kết hợp với MFA và authorization

Password verification đúng mới là **một bước xác thực**; không tự cấp session đầy đủ nếu tài khoản yêu cầu MFA, step-up hoặc đang trong quy trình khôi phục. Nếu mục tiêu là migration, có thể tạo hash mới sau verify đúng theo chính sách bảo mật của ứng dụng, nhưng việc cấp quyền phiên **vẫn phụ thuộc** vào toàn bộ login flow và trạng thái account.

Không coi việc thay thuật toán thành lý do tắt MFA, bỏ rate limit hay bỏ qua nguy cơ mật khẩu đã bị lộ.

## 13. Migration khi có pepper hoặc công thức lịch sử đặc thù

Một số hệ thống bổ sung **pepper bí mật ngoài database**, có thể thông qua HMAC trước/sau password KDF hoặc HSM/KMS. Điều này ảnh hưởng trực tiếp đến nhận diện và verify:

- Chuỗi verifier có thể nhìn như bcrypt/Argon2id hợp lệ nhưng input thực tế từng được tiền xử lý bằng HMAC/pepper.
- Dữ liệu `pepper_key_version` phải được lấy từ nguồn tin cậy hoặc quy tắc version đã xác định, **không lấy từ người gọi**.
- Khi khóa cũ không còn, có thể không verify được các bản ghi lịch sử; không nên tự thử tất cả secret đang có.
- Nếu KMS không sẵn, **không bỏ qua pepper rồi xác minh bằng hash không pepper**.
- Khi rehash chuyển phiên bản pepper, cần chính sách key rotation, hạn mức gọi KMS và rollback.

Ví dụ bản ghi metadata:

```text
credential_profile = legacy_bcrypt_2b_with_hmac_pepper_v2
input_policy       = nfc_utf8_v1
pepper_key_id      = key-alias-v2
hash_value         = <bcrypt-verifier>
```

Đây là **ví dụ định dạng metadata**, không phải đề xuất mặc định “luôn HMAC rồi bcrypt”. Phần mềm phải dựa vào thiết kế thực tế từng chạy, thư viện an toàn và chính sách quản lý secret, không tự phát minh công thức mới trong quá trình migration.

## 14. Kiểm thử phân loại và tương thích bằng fixture tổng hợp

Một kiểm thử chỉ tạo Argon2id hash mới rồi verify ngay bằng cùng phiên bản thư viện **chưa chứng minh** dịch vụ mới đọc được bcrypt/PBKDF2/scrypt hay Unicode lịch sử.

### 14.1. Bộ fixture nên được tạo như thế nào?

Lưu fixture **mật khẩu giả** và verifier tạo dưới những version đã từng dùng:

```text
fixture_id: legacy-bcrypt-2b-01
creator_version: <library/framework version in test environment>
profile_id: legacy_bcrypt_2b
input_policy: raw_utf8_v0
synthetic_password: <non-production test string>
stored_verifier: <format-valid value produced by old version>
expected_correct: true
expected_wrong: false
```

Các placeholder trên **không phải fixture thực thi**. Không sao chép hash mật khẩu của người dùng thật vào repository chỉ vì “đã hash rồi”, vì nó vẫn có thể bị đoán ngoại tuyến.

### 14.2. Ma trận kiểm thử đề xuất

| ID | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| HM-01 | PHC Argon2id v19 đúng format | Phân loại ứng viên; parser chính thức xác minh metadata |
| HM-02 | Argon2i/d legacy trong allowlist | Chỉ verify nếu profile được phê duyệt |
| HM-03 | Argon2 tham số quá cao/cấu trúc hỏng | Không gọi KDF không kiểm soát; lỗi an toàn |
| HM-04 | Bcrypt `$2a$`/`$2b$`/`$2y$` | Không đánh đồng semantics giữa các thư viện |
| HM-05 | Bcrypt legacy dưới 72 byte | Correct verify success, wrong verify failure |
| HM-06 | Bcrypt legacy trên 72 byte | Có phương án tương thích cụ thể, không cắt ngầm password mới |
| HM-07 | PBKDF2 Django có iterations/salt | Chỉ parser đúng format/framework; KDF theo metadata lịch sử |
| HM-08 | scrypt custom version đã biết | Parser, `N/r/p` và memory limit đúng |
| HM-09 | Digest 32 hex không nguồn gốc | `ambiguous`, không tự kết luận MD5 |
| HM-10 | Digest 40/64 hex không nguồn gốc | Không tự xác nhận SHA-1/SHA-256 |
| HM-11 | Hash format trông như bcrypt nhưng sai bảng ký tự | Từ chối và điều tra; không fallback yếu |
| HM-12 | Metadata `algorithm` mâu thuẫn prefix | Fail-closed, không thử mọi thuật toán |
| HM-13 | Thư viện verify ném exception | Không cấp phiên; ghi sự kiện an toàn |
| HM-14 | Input Unicode composed/decomposed | Theo `input_policy` lịch sử |
| HM-15 | Mật khẩu có dấu cách đầu/cuối, emoji, NUL | Không tự trim/truncate/encode sai |
| HM-16 | Pepper key version lịch sử hợp lệ | Verify theo đúng key/quy trình được duyệt |
| HM-17 | KMS/pepper unavailable | Không bỏ qua bước pepper |
| HM-18 | Wrong password trên mọi format | Không rehash, không cấp session |
| HM-19 | Correct password trên format legacy | Verify đúng, rehash mới bằng salt/cost mục tiêu khi được phép |
| HM-20 | Rehash chạy đồng thời reset password | Không ghi đè hash của mật khẩu vừa reset |
| HM-21 | Rehash cùng password | Không đổi `password_changed_at` |
| HM-22 | Account không tồn tại so với hash unknown | Không rò account qua body/status/timing rõ rệt |
| HM-23 | Bot gửi nhiều request verify legacy | Rate limit và KDF concurrency có hiệu lực |
| HM-24 | Deploy nhiều instance cũ/mới | Reader cũ không bị ép đọc format mới chưa hỗ trợ |
| HM-25 | Rollback sau khi bản mới ghi hash | Có chiến lược tương thích hoặc giữ writer cũ tới khi an toàn |
| HM-26 | Reset tài khoản unknown format | Token reset entropy cao, một lần và đúng account |
| HM-27 | Tài khoản có MFA nhưng password verify đúng | Không cấp full session trước MFA |
| HM-28 | Import dữ liệu thiếu profile | Không tự suy bằng ngày tạo/tên cột |
| HM-29 | Dashboard inventory | Chỉ hiển thị tổng hợp, không xuất hash/pepper |
| HM-30 | Deprecation deadline | Có số tài khoản legacy còn lại và kế hoạch hỗ trợ người dùng |

### 14.3. Unit test Python cho classify candidate

```python
def test_unknown_is_not_assumed_sha256():
    candidate = "a" * 64
    result = classify_candidate(candidate)
    assert result.candidate_family == "ambiguous_hex_digest"
    assert result.confidence == "ambiguous"


def test_malformed_and_unbounded_are_not_accepted():
    assert classify_candidate("bad-format").candidate_family == "unknown"
    assert classify_candidate("x" * 2000).candidate_family == "unknown"
    assert classify_candidate("a\x00b").candidate_family == "unknown"


def test_bcrypt_cost_validation_is_structural():
    valid_shape = "$2b$12$" + "a" * 53
    invalid_cost_shape = "$2b$00$" + "a" * 53
    assert classify_candidate(valid_shape).candidate_family == "bcrypt"
    assert classify_candidate(invalid_cost_shape).candidate_family == "unknown"
```

Test này xác minh **phân loại format**, không thực hiện hash/verify. Trong QA tích hợp, phải có fixture **được tạo bằng phiên bản thư viện lịch sử** và kiểm thử đúng/sai, giới hạn tham số, DB, MFA và điều kiện cạnh tranh.

## 15. Vận hành migration: rollout, metrics và rollback

### 15.1. Triển khai “reader trước, writer sau”

Một release an toàn khi nhiều instance chạy song song thường đi theo thứ tự:

1. **Kiểm kê** các profile/format lịch sử và chốt allowlist verifier.
2. Viết **test fixture** tương thích từng profile; chạy load test theo cả KDF cũ và mới.
3. Deploy code mới có khả năng **đọc/verify tất cả format cần hỗ trợ**, chưa bật ghi format mới nếu các instance cũ không đọc được.
4. Khi toàn bộ đường đọc đã hỗ trợ, **bật tạo Argon2id hash mới/rehash** theo feature flag server-side được kiểm soát.
5. Theo dõi tác động, giảm dần legacy verifier theo kế hoạch; cung cấp reset an toàn cho những bản ghi không thể migrate.
6. Chỉ loại bỏ code legacy khi kết thúc cửa sổ tương thích/rollback và đã xử lý người dùng còn lại.

### 15.2. Các chỉ số quan trọng

| Chỉ số | Ý nghĩa |
| --- | --- |
| Tỷ lệ `current/legacy/unknown` | Tiến độ migration không lộ dữ liệu người dùng |
| `legacy_verify_success/failure` theo profile | Phát hiện regression đúng/sai |
| `malformed_record_count` | Nhận diện dữ liệu hỏng cần điều tra |
| `rehash_attempt/success/conflict` | Theo dõi migration và race |
| `password_verify_exception_rate` | Thấy lỗi parser/API sau upgrade |
| p95/p99 verify và peak RAM | Bảo vệ tài nguyên Argon2id/scrypt |
| `account_recovery_rate` | Phát hiện nhiều người dùng bị khóa bởi hash legacy |
| Tỷ lệ MFA hoàn tất | Không nhầm password verified với login success |
| `app_version/crypto_lib_version` | Định vị canary có lỗi |

Không ghi **password verifier đầy đủ, password ứng viên, token, OTP, pepper hoặc cookie** trong event. Một `profile_id` và event code là đủ cho nhiều mục tiêu quan sát.

### 15.3. Rollback phải tính cả dữ liệu được ghi

Nếu phiên bản mới đã tạo Argon2id hash nhưng phiên bản cũ chỉ biết bcrypt, rollback code về bản cũ có thể khóa tài khoản vừa đổi mật khẩu hoặc vừa rehash. Cần **compatibility matrix hai chiều**: bản rollback có thể đọc mọi format đã được ghi từ lúc bắt đầu canary không?

Giải pháp có thể là trì hoãn writer mới, triển khai lớp reader trước hoặc duy trì một bản rollback đã hỗ trợ verifier mới. **Không chuyển hash mạnh về thuật toán yếu chỉ để rollback dễ hơn** và không xóa dữ liệu mới như một biện pháp xử lý khẩn cấp.

## 16. Case study: kho dữ liệu có ba thế hệ password hash

Một nền tảng học tập nhập dữ liệu từ ba hệ thống:

| Nhóm | Dữ liệu được phát hiện | Thông tin nguồn |
| --- | --- | --- |
| A | `$2b$10$...` | Có bằng chứng dùng bcrypt trước đây |
| B | `pbkdf2_sha256$...` | Có lịch sử import từ framework xác định |
| C | 64 ký tự hex | Không có metadata thuật toán, cost hoặc salt |

Đội phát triển đề xuất một hàm:

```text
Nếu 60 ký tự: dùng bcrypt.
Nếu có "pbkdf2": dùng PBKDF2 với iterations mặc định.
Nếu 64 ký tự hex: thử SHA-256(password);
  nếu không khớp thì thử SHA-256(salt || password);
  nếu không khớp nữa thì cho người dùng reset mà không cần xác minh.
```

### 16.1. Những vấn đề trong đề xuất

1. **Độ dài 60 ký tự không đủ** xác định bcrypt: cần prefix/format, provenance và kiểm tra thư viện.
2. Với PBKDF2, **iterations phải lấy từ record lịch sử** và được kiểm soát, không dùng số vòng mặc định mới.
3. 64 ký tự hex **không chứng minh là SHA-256 của mật khẩu**; thử nhiều công thức tự chế làm behavior khó kiểm toán, có thể tạo đường xác minh ngoài ý muốn và tiêu hao CPU.
4. “Reset không cần xác minh” là một **bypass account recovery** nghiêm trọng; nếu không có verifier được tin cậy, phải dùng kênh khôi phục đủ bảo đảm.
5. Chỉ kiểm tra thuật toán mà bỏ qua Unicode, pepper, MFA, session và update đồng thời dễ tạo regression/chiếm tài khoản.

### 16.2. Kế hoạch sửa

- Với **A**, xác minh nguồn bcrypt/cost/input policy; viết fixture legacy, giới hạn số lần thử, chỉ verify bằng adapter tương ứng, sau thành công chuyển Argon2id khi phù hợp.
- Với **B**, dùng parser đúng framework/format, đọc iterations/salt/digest lịch sử, kiểm tra trần chi phí, thử tương thích bằng fixture.
- Với **C**, giữ trạng thái `unknown`, đối chiếu provenance còn lại; nếu không thể xác định an toàn, chuyển **reset/recovery đã xác minh**, không “đoán SHA-256”.
- Với toàn bộ hệ thống, lập danh mục profile, log sự kiện tối thiểu, bảo vệ MFA, dùng CAS khi rehash và triển khai reader trước writer.

### 16.3. Câu hỏi phân tích

1. Tại sao tên cột `password_hash` không đủ để nhận diện thuật toán?
2. Có nên xem chuỗi 64 hex là SHA-256 nếu không có metadata? Vì sao?
3. Vì sao bcrypt `$2a$`, `$2b$` và `$2y$` cần đối chiếu version/library?
4. Argon2id `m,t,p` nằm trong hash có ý nghĩa thế nào khi verify legacy?
5. Với PBKDF2/scrypt, vì sao không dùng default mới để kiểm tra hash cũ?
6. Tại sao thuật toán mới không thể “giải mã” hash cũ để tạo Argon2id hash?
7. Nếu hash cũ bị lộ và mật khẩu có thể đã bị đoán, liệu verify đúng password cũ có đủ để migration an toàn không?
8. Nếu hai request rehash và reset password chạy đồng thời, điều kiện update DB phải bảo vệ điều gì?
9. Khi một bản ghi unknown cần reset, làm sao tránh đường recovery trở thành bypass MFA?
10. Vì sao rollback code và rollback định dạng dữ liệu cần được lập kế hoạch cùng nhau?

## 17. Checklist triển khai và kết luận

- [ ] Chỉ đọc/ghi đúng dữ liệu trong phạm vi được phân quyền; kiểm kê hash bằng **metadata tổng hợp**, không xuất dữ liệu nhạy cảm.
- [ ] Ưu tiên provenance/schema/version tin cậy trước regex hay độ dài.
- [ ] Phân loại `candidate` khác **verified scheme**; chuỗi hex 32/40/64 không đủ xác định MD5/SHA-1/SHA-256.
- [ ] Nhận diện Argon2 PHC và bcrypt prefix/cost bằng parser/thư viện được kiểm thử.
- [ ] Biết PBKDF2/scrypt có nhiều định dạng serialization theo framework; không áp parser chung tùy tiện.
- [ ] Lưu/đọc algorithm, version, salt, cost, input policy, pepper key version từ metadata đáng tin.
- [ ] Kiểm soát tham số `m/t/p`, `N/r/p`, iterations, bcrypt cost và kích thước input **trước** KDF.
- [ ] Không cho client tự chọn thuật toán, cost hoặc normalizer trong request login.
- [ ] Chọn đúng một verifier legacy theo allowlist; không thử hàng loạt công thức tùy ý.
- [ ] Không chấp nhận hash malformed/unknown bằng cách bypass hay cấp session.
- [ ] Có fixture tổng hợp được tạo bằng **các phiên bản thư viện lịch sử**, kiểm thử đúng/sai và Unicode.
- [ ] Phân biệt **verify legacy** với **tạo hash mới**; không tiếp tục phát hành format yếu.
- [ ] Chỉ rehash từ mật khẩu ứng viên **đã verify** và đủ điều kiện policy; tạo salt/cost mới khi cần.
- [ ] Không “rehash hash”, không giải mã verifier, không sửa metadata cost thay cho rehash.
- [ ] Dùng CAS/transaction để rehash không ghi đè password change/reset và không đổi ngày chọn mật khẩu.
- [ ] Bảo vệ đường đăng nhập với rate limit, giới hạn KDF concurrency, MFA/step-up và session policy.
- [ ] Có reader-first/writer-later rollout, monitoring, migration deadline và rollback tương thích.
- [ ] Với record không rõ/không thể verify, sử dụng **password reset và account recovery đã được xác minh**.

**Điểm cần nhớ:** **nhận diện hash cũ là xác định thuật toán, định dạng, metadata và nguồn gốc có thể tin cậy**, chứ không phải đoán qua độ dài hoặc tự thử tất cả hàm hash. Phân loại Argon2id, bcrypt, scrypt, PBKDF2 và format tự chế phải có giới hạn, kiểm thử với fixture lịch sử và không làm yếu login. Migrate bằng cách verify password ứng viên theo quy tắc cũ đã được phê duyệt rồi tạo verifier mới bằng **Argon2id (hoặc KDF phù hợp) với salt và work factor hiện hành**, cập nhật nguyên tử và giữ MFA/session. Nếu không thể xác định an toàn, **reset đã xác minh tốt hơn một verifier đoán mò**.

### Tài liệu tham khảo

- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — hash hiện đại, salt, work factor, pepper và chiến lược nâng cấp.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — lỗi xác thực chung, reauthentication, rate limiting và session.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — reset/recovery an toàn cho tài khoản không thể verify.
- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — các biến thể Argon2 và tham số.
- RFC 7914, [scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914.html) — công thức và tham số scrypt.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification v2.1](https://www.rfc-editor.org/rfc/rfc8018.html) — PBKDF2 và định nghĩa tham số.
- Python, [argon2-cffi PasswordHasher](https://argon2-cffi.readthedocs.io/en/stable/api.html) — API verify và `check_needs_rehash`.
- Python, [bcrypt package](https://pypi.org/project/bcrypt/) — những hành vi phụ thuộc phiên bản và giới hạn đầu vào.
- Django, [Password management](https://docs.djangoproject.com/en/stable/topics/auth/passwords/) — định dạng `pbkdf2_sha256` và migration password hasher.
- NIST, [SP 800-63B Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — lưu memorized secrets và xác thực theo yêu cầu áp dụng.
