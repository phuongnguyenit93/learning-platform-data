# Fallback nhiều định dạng

**Fallback nhiều định dạng** trong migration thuật toán password hashing là khả năng một ứng dụng **tiếp tục xác minh các bản ghi mật khẩu được tạo bởi những scheme, phiên bản, tham số và quy tắc mã hóa đầu vào khác nhau**, trong khi **chỉ tạo mật khẩu mới bằng chính sách hiện hành**. Ví dụ, một cơ sở dữ liệu có thể đồng thời chứa bcrypt từ phiên bản ứng dụng cũ, PBKDF2-HMAC-SHA-256 của hệ thống đã nhập dữ liệu, scrypt từ một dịch vụ khác và Argon2id cho tài khoản mới.

Bài thuộc chương **Migration thuật toán** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trong phạm vi module, password hashing là phép dẫn xuất **một chiều**, không phải mã hóa thông thường có thể giải mã; **Argon2id, bcrypt, scrypt, PBKDF2** tăng chi phí thử mật khẩu ngoại tuyến khi hash bị lộ. Hệ thống cần salt riêng, tham số chi phí phù hợp, nâng cấp hash theo vòng đời và bảo vệ luồng đăng nhập. **Fallback đúng** giải quyết bài toán tương thích khi chuyển thuật toán **mà không cho phép kẻ tấn công chọn bộ xác minh yếu nhất**.

> **Nguyên tắc:** *một password record hợp lệ quyết định một verifier được cho phép*, dựa trên **metadata đã lưu và được kiểm tra**. Không thử lần lượt mọi thuật toán/normalization cho mỗi lần login; không tự đổi sang hash nhanh khi verifier gặp lỗi; không lưu mật khẩu rõ để “đổi thuật toán sau”. Sau khi xác minh thành công, nếu đủ điều kiện, tạo **hash mới từ mật khẩu ứng viên đã được chấp nhận** với **salt CSPRNG mới** rồi cập nhật có điều kiện.

## 1. Vì sao cần fallback khi migration?

Một ứng dụng trưởng thành có thể có nhiều thế hệ password record:

```text
Tài khoản U1 -> bcrypt $2b$...   (định dạng thư viện A)
Tài khoản U2 -> PBKDF2-SHA256... (record tự quản, legacy)
Tài khoản U3 -> scrypt ...       (dịch vụ nhập dữ liệu)
Tài khoản U4 -> argon2id $argon2id$v=19$... (current)
```

Việc tăng cấu hình hiện hành từ bcrypt sang Argon2id **không biến đổi** hash cũ. Password hash không chứa mật khẩu có thể giải mã; server không có đầu vào plaintext để tạo hash mới cho hàng triệu người dùng bất kỳ. Nếu lập tức xóa bcrypt verifier, tài khoản chưa từng đăng nhập sau migration có thể mất quyền truy cập dù mật khẩu vẫn đúng.

**Fallback** cho phép server tiếp tục xác minh bản ghi cũ khi người dùng nhập mật khẩu, rồi chuyển dần sang cấu hình mới nếu đủ cơ sở. Nhưng fallback đồng thời mở thêm **bề mặt tấn công**: nhiều parser, nhiều KDF, nhiều profile Unicode/pepper và các giới hạn chi phí khác nhau.

| Phương án | Lợi ích | Rủi ro/giới hạn |
| --- | --- | --- |
| Chỉ nhận thuật toán mới, buộc reset toàn bộ | Bỏ ngay legacy verifier | Khóa người dùng, tải hỗ trợ và recovery tăng |
| Hỗ trợ legacy có allowlist và metadata rõ | Login liên tục, nâng dần sau verify | Cần kiểm soát parser, cost, rollout và thời điểm bỏ legacy |
| Thử mọi thuật toán cho cùng ứng viên đến khi có một kết quả đúng | Có vẻ dễ “tự phát hiện” định dạng | Tốn CPU/RAM, mở rộng điều kiện chấp nhận, tạo oracle và mơ hồ |
| Chỉ bọc hash cũ vào hash mới mà không có plaintext | Có thể giữ một lớp bảo vệ lưu trữ trong sơ đồ được thiết kế riêng | **Không tương đương** việc tạo password KDF mới từ mật khẩu; phức tạp việc xác minh/rotation |
| Tạo password mới qua reset có xác minh quyền | Đặt lại bí mật rõ ràng, chọn policy mới | Phải bảo vệ reset token, MFA, email, rate limit và hỗ trợ |

Lựa chọn tốt thường là **hỗ trợ một danh sách legacy hữu hạn**, có thời điểm kết thúc và chiến lược xử lý từng nhóm tài khoản.

## 2. Fallback đúng khác fallback “thử tất cả” như thế nào?

**Fallback đúng:** từ password record do server lưu, chọn **một** scheme/profile đã được cho phép; dùng đúng thuật toán, salt, cost và pipeline Unicode của record để kiểm tra ứng viên.

**Fallback không an toàn:** gọi Argon2id, nếu fail thì gọi bcrypt, nếu fail thì gọi PBKDF2, nếu fail thì thử SHA-256, rồi thử UTF-8/NFC/NFKC/Latin-1... và chấp nhận khi **bất cứ nhánh nào** khớp.

```mermaid
flowchart TD
    A["Nhận candidate và tìm record"] --> B{"Record có scheme/profile đã xác định?"}
    B -->|Không hoặc không hợp lệ| C["Fail closed / recovery kiểm soát"]
    B -->|Có| D["Kiểm tra allowlist, kiểu, cost, kích thước"]
    D -->|Sai| C
    D -->|Đúng| E["Dispatch đúng MỘT verifier cho record"]
    E --> F{"Verify có khớp?"}
    F -->|Không| G["Lỗi xác thực công khai chung"]
    F -->|Lỗi kỹ thuật| H["Fail closed + audit mã lỗi"]
    F -->|Có| I{"Đủ điều kiện migration?"}
    I -->|Không| J["Tiếp tục MFA/session hoặc yêu cầu đặt lại"]
    I -->|Có| K["Tạo hash mới + salt mới theo policy"]
    K --> L["CAS update; không ghi đè credential mới"]
    L --> J
```

### Tại sao “thử mọi cách” dễ sai?

1. **Tăng công việc:** một lần login sai có thể chạy nhiều phép Argon2id/scrypt/bcrypt/PBKDF2, giúp attacker đốt CPU/RAM.
2. **Mở rộng tập password được chấp nhận:** thử nhiều quy tắc `trim`, `lower`, NFC/NFKC/Latin-1 có thể gộp các bí mật vốn khác nhau thành kết quả giống.
3. **Mất tính xác định:** cùng một request đôi khi xác minh được bởi nhánh khác kỳ vọng; khó truy vết format thực tế.
4. **Thời gian phản hồi khác nhau:** nhánh match sớm/muộn tạo tín hiệu về scheme/profile hoặc sự tồn tại của tài khoản.
5. **Downgrade:** một lỗi parser hoặc metadata có thể kích hoạt nhánh hash cũ quá yếu thay vì trả lỗi.
6. **Bỏ sót guard:** một nhánh legacy có thể không giới hạn số vòng, kích thước salt, pepper, chuẩn hóa hay độ dài input.

Thuật ngữ **fallback** vì vậy **không có nghĩa** “hãy thử hash khác nếu mật khẩu sai”. Nó là **compatibility dispatch theo bản ghi** và quy trình nâng cấp có điều kiện, không phải chiến thuật đoán tiếp.

## 3. Mô hình password record phải có metadata có kiểm soát

Một định dạng lưu trữ tốt giúp server xác định **đúng verifier**, kể cả khi current policy thay đổi nhiều lần.

| Trường metadata | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `scheme` | Thuật toán xác minh | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2-hmac-sha256` |
| `scheme_version` | Biến thể và phiên bản khi cần | Argon2 `v=19`, bcrypt prefix hợp lệ |
| `parameters` | Cost được áp khi tạo record | Argon2 `m/t/p`, bcrypt rounds, scrypt `N/r/p`, PBKDF2 iterations |
| `salt` | Salt riêng cho record | Thường nằm trong chuỗi PHC/bcrypt, hoặc field riêng |
| `derived_tag` | Đầu ra cần so | Độ dài/encoding theo scheme |
| `text_profile` | Cách chuyển password Unicode thành byte | `raw-utf8-v1`, `nfc-utf8-v1` |
| `pepper_key_id`, nếu có | Tham chiếu secret pepper đúng phiên bản | ID không bí mật, không chứa giá trị khóa |
| `hash_policy_version` | Policy sinh record và đánh giá nâng cấp | `argon2id-v3` |
| `password_record_version` | CAS tránh update ghi đè | Số nguyên hoặc revision token do server quản lý |

**Metadata là dữ liệu phải validate**, dù được lưu trong DB: import sai, migration lỗi, record bị sửa hoặc parser không đồng nhất đều có thể gây DoS hay định tuyến nhầm. Không để HTTP request tự cung cấp `scheme="weak_hash"`, `iterations=1` hay `text_profile="latin1"` để thay đổi verifier.

### Encoded hash có sẵn metadata

Ví dụ các chuỗi **minh họa, không phải record hợp lệ để sử dụng trực tiếp**:

```text
argon2id:
  $argon2id$v=19$m=65536,t=3,p=1$<salt>$<tag>

bcrypt:
  $2b$12$<salt-and-hash-encoded>

scrypt / PBKDF2 custom:
  JSON record có trường scheme, params, salt, digest, text_profile
```

Với Argon2id, `argon2-cffi` có thể xác minh PHC chứa thông tin salt/cost. Với bcrypt, thư viện thường dùng encoded hash chứa prefix/cost/salt. Còn `hashlib.scrypt()` và `hashlib.pbkdf2_hmac()` là API dẫn xuất cấp thấp: hệ thống cần tự thiết kế/kiểm chứng **record format**, không giả định chúng tự tạo PHC chuẩn chung.

**Không chỉnh sửa trực tiếp chuỗi cost** trong encoded hash để nâng chính sách: thay `m=32768` thành `m=65536` hoặc `$2b$12` thành `$2b$14` không thực hiện lại KDF và có thể làm record không thể verify.

## 4. Chọn verifier từ định dạng: explicit scheme tốt hơn đoán theo thứ tự

Có hai cách xác định format:

1. **Explicit metadata:** DB có `scheme` và `text_profile` rõ, nằm trong schema đã kiểm tra. Đây thường là lựa chọn dễ audit và migration nhất.
2. **Định dạng tự mô tả:** một chuỗi PHC Argon2id hoặc encoded bcrypt có prefix ổn định, parser được đánh giá có thể nhận diện scheme. Vẫn phải validate prefix/format/cost, không coi prefix là lệnh để chọn bất kỳ thuật toán nào.

**Không sử dụng “match đầu tiên thắng” nếu nhiều định dạng có thể bị nhận nhầm.** Với bản ghi cũ không có metadata, hãy xác định một quy tắc **không mơ hồ** qua đặc tính đã kiểm kê; nếu vẫn không biết, cần **password reset** thay vì thử vô hạn.

| Tình huống | Hành động phù hợp | Không nên làm |
| --- | --- | --- |
| Record có `scheme=argon2id`, PHC hợp lệ | Verify với Argon2id và tham số đã lưu | Thử bcrypt khi password Argon2id sai |
| Record có `scheme=bcrypt`, prefix được phép | Verify bcrypt bằng đúng library/profile legacy | Tự chuyển prefix sang biến thể khác |
| Record có `scheme=pbkdf2` và PRF/iterations/salt rõ | Verify PBKDF2 theo record | Dùng iterations mặc định hiện tại thay bản ghi |
| Dữ liệu import không xác định định dạng | Kiểm kê offline, gắn metadata sau khi xác định được | Thử mọi KDF theo request của người dùng |
| Record hỏng hoặc prefix xung đột metadata | Fail closed, audit lỗi, kích hoạt recovery | Bỏ qua mismatch rồi dùng hash “gần giống” |
| Record thuộc scheme đã hết hỗ trợ | Yêu cầu reset/rehabilitation theo policy | Bật lại SHA-1/MD5 chỉ vì user cần đăng nhập |

**Một trường `scheme` không phải “bằng chứng” record đáng tin nếu attacker có quyền ghi DB.** Cần bảo vệ quyền sửa DB, migration tool, audit và tính toàn vẹn bản ghi theo kiến trúc. Allowlist/cost bounds giảm thiệt hại của metadata xấu, nhưng không thể ngăn mọi trường hợp người có quyền sửa hash giả mạo một credential khác.

## 5. Bốn thuật toán, bốn bộ tham số và một nguyên tắc chung

| Scheme | Cost/record metadata | Đặc điểm xác minh | Rủi ro fallback |
| --- | --- | --- | --- |
| **Argon2id** | `memory_cost` (KiB), `time_cost`, `parallelism`, salt, tag/version | Memory-hard; verifier lấy cost từ PHC | Record m/t/p quá lớn gây cấp phát; dùng sai biến thể |
| **bcrypt** | Prefix như `$2b$`, rounds/cost, salt/encoded hash | CPU cost tăng xấp xỉ theo `2^cost` | Giới hạn **72 byte**, prefix/Unicode legacy, cost bị hạ |
| **scrypt** | `N`, `r`, `p`, `dklen`, salt | Memory-hard, ngân sách chính xấp xỉ `128*N*r` byte | `N/r/p` không giới hạn, vượt RAM, lỗi `maxmem` |
| **PBKDF2-HMAC** | PRF, iterations, `dklen`, salt | Vòng lặp HMAC, không memory-hard như Argon2id | Iterations sai, PRF sai, so đầu ra không an toàn |

Mọi scheme đều cần **salt riêng ngẫu nhiên từ CSPRNG** khi tạo hash mới và phải **dùng lại salt trong record khi verify**. Salt không bí mật, nhưng bản password hash có thể bị khai thác để dò đoán ngoại tuyến nếu lộ; cần kiểm soát quyền DB/log.

**Argon2id thường là lựa chọn phù hợp cho hash mới** khi hệ thống hỗ trợ và đã benchmark; một tổ chức có thể giữ bcrypt, scrypt hoặc PBKDF2 vì legacy/tương thích/tuân thủ. Không so “Argon2 t=3” với “PBKDF2 600000” bằng cách so số vòng: mô hình CPU/RAM khác nhau.

### Ngưỡng cost không phải luật chung

Một policy minh họa có thể dùng Argon2id `m=65536 KiB, t=3, p=1`, bcrypt `cost=12`, scrypt `N=2^15,r=8,p=1` và PBKDF2-HMAC-SHA-256 `iterations=600000`. **Các con số chỉ để học cấu hình và benchmark**, không phải mức tối thiểu hay giá trị production áp dụng mọi nơi. Hệ thống phải đo thời gian xác minh, RAM, tải đồng thời, giới hạn của container và nguy cơ offline attack trước khi phát hành.

## 6. Ví dụ cấu trúc policy: “được nhận để verify” không đồng nghĩa “được phép tạo mới”

Tách hai danh sách giúp tránh việc một nhánh legacy được dùng cho signup/reset:

```yaml
password_hash:
  current_creation_policy:
    id: "argon2id-v3"
    scheme: "argon2id"
    memory_cost_kib: 65536
    time_cost: 3
    parallelism: 1
    salt_length_bytes: 16
    tag_length_bytes: 32
    text_profile: "nfc-utf8-v1"

  legacy_verifiers:
    - policy_id: "bcrypt-v1"
      scheme: "bcrypt"
      text_profile: "raw-utf8-v1"
      mode: "verify_only"
    - policy_id: "scrypt-v1"
      scheme: "scrypt"
      text_profile: "raw-utf8-v1"
      mode: "verify_only"
    - policy_id: "pbkdf2-sha256-v1"
      scheme: "pbkdf2-hmac-sha256"
      text_profile: "raw-utf8-v1"
      mode: "verify_only"

  verify_guards:
    max_password_utf8_bytes: 2048
    max_record_bytes: 4096
    max_kdf_inflight_per_instance: 6
    max_waiting_requests: 24
```

Các con số và trường trong YAML là **mẫu ý tưởng**, không phải schema chuẩn của thư viện hoặc cấu hình áp thẳng vào production. Trong thực tế cần có **giới hạn riêng cho từng scheme** (Argon2 m/t/p, bcrypt rounds, scrypt N/r/p, PBKDF2 iterations), PRF allowlist, TTL/error policy của rate limiter và giới hạn tổng RAM.

**Nguyên tắc bất biến:** current creation policy có thể thay đổi trong tương lai, nhưng verifier vẫn đọc **profile của record được lưu**, không đoán theo “default hash algorithm hiện tại”.

## 7. Dispatch verifier một lần từ allowlist

Một kiến trúc gọn gồm ba bước rõ ràng:

1. **Phân loại record:** xác định scheme/profile một cách tin cậy từ metadata đã kiểm tra, không từ request client.
2. **Preflight guard:** validate kiểu, định dạng, kích thước, cost, Unicode profile và tài nguyên tối đa **trước khi chạy KDF nặng**.
3. **Xác minh đúng một nhánh:** gọi verifier chuyên dụng; trả về kết quả **match / mismatch / technical-error** nội bộ, mọi nhánh lỗi đều **không cấp quyền**.

```python
from dataclasses import dataclass
from enum import Enum


class VerifyOutcome(Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    ERROR = "technical_error"


@dataclass(frozen=True)
class PasswordRecord:
    scheme: str
    text_profile: str
    encoded: object             # PHC/bcrypt hoặc cấu trúc theo scheme.
    password_record_version: int


# Các hàm dưới đây là GIAO DIỆN GIẢ ĐỊNH của thư viện/adapter đã kiểm định.
# Chúng phải giới hạn cost/size và trả VerifyOutcome, không log password.
VERIFIERS = {
    "argon2id": verify_argon2id_record,
    "bcrypt": verify_bcrypt_record,
    "scrypt": verify_scrypt_record,
    "pbkdf2-hmac-sha256": verify_pbkdf2_record,
}


def dispatch_one(candidate: str, record: PasswordRecord) -> VerifyOutcome:
    verifier = VERIFIERS.get(record.scheme)
    if verifier is None:
        return VerifyOutcome.ERROR   # Không fallback sang hash nhanh.

    if not validate_record_against_allowlist(record):
        return VerifyOutcome.ERROR   # Chặn size/cost trước KDF.

    try:
        password_bytes = encode_by_record_profile(
            candidate, record.text_profile
        )
        return verifier(password_bytes, record)
    except (TypeError, ValueError, ResourceLimitError):
        return VerifyOutcome.ERROR
```

**Đây là pseudocode kiến trúc, không phải chương trình Python chạy độc lập.** Các hàm `verify_*`, `validate_record_against_allowlist`, `encode_by_record_profile` và `ResourceLimitError` phải được định nghĩa từ những thư viện/adapter đã chọn. Không để adapter tự “trả True” khi gặp exception. Trong một hệ thống thật, cần policy rõ để phân biệt **mật khẩu sai** với **lỗi hệ thống** trong audit nội bộ, trong khi phản hồi công khai tránh tiết lộ scheme của tài khoản.

### Vì sao không bắt exception rồi chuyển sang verifier tiếp theo?

Một exception từ Argon2id có thể do **record hỏng, bộ nhớ thiếu, tham số vượt ngân sách hoặc verifier lỗi**, không phải chỉ vì mật khẩu sai. Thử bcrypt trong tình huống này có thể mở **downgrade** hoặc chuyển một lỗi hạ tầng thành hành vi khác. Nhánh kỹ thuật phải **fail closed**, có mã sự kiện và xử lý vận hành, không vòng sang thuật toán yếu hơn.

## 8. Kiểm soát đầu vào và chi phí trước mỗi nhánh fallback

Không chỉ password do người dùng nhập mới cần giới hạn. **Metadata đọc từ DB cũng cần được xem là dữ liệu có rủi ro**, kể cả khi đã lưu lâu.

| Thành phần | Guard tối thiểu |
| --- | --- |
| HTTP body/password Unicode | Trần kích thước request, parse UTF-8 nghiêm ngặt, byte length theo text profile |
| Scheme/record version | Allowlist cố định được triển khai; không cho client chọn |
| Argon2id `m/t/p` | Cận theo policy, kích thước memory thực tế và tổng KDF concurrency |
| bcrypt prefix/cost | Prefix hợp lệ, cost trong dải, giới hạn đầu vào theo legacy profile |
| scrypt `N/r/p/dklen` | Dải hợp lệ, N lũy thừa hai, RAM ước tính, `maxmem` theo API |
| PBKDF2 PRF/iterations | PRF allowlist, vòng lặp có trần, salt và tag đúng cỡ |
| Salt, digest/tag, PHC | Encoding đúng, kích thước tối đa, parser không chấp nhận dữ liệu thừa ngoài schema |
| Pepper key ID | Đúng key version trong kho secret được kiểm soát |
| Số KDF được phép chạy đồng thời | Bounded semaphore/queue + timeout + rate limit trước KDF |

### Hai dạng DoS riêng cần dự phòng

**DoS bằng số request:** bot gửi rất nhiều login thất bại. Kiểm soát bằng rate limiting phân tán, theo nguồn/identifier, giới hạn KDF in-flight và cảnh báo.

**DoS bằng tham số record:** bản ghi có `memory_cost` cực lớn hoặc `iterations` khổng lồ. Chỉ cần ít request cũng có thể giữ nhiều CPU/RAM nếu verifier tin metadata không giới hạn. Cần guard **trước khi cấp phát**, giới hạn per-scheme và khả năng từ chối record hỏng.

**Đừng giả định thư viện luôn chặn trước cấp phát.** Có thư viện parse và phân bổ tài nguyên ngay khi gọi `verify`. Nếu yêu cầu guard nghiêm ngặt, phải kiểm tra API/version cụ thể, giới hạn chạy KDF và sử dụng parser/validator có kiểm soát.

## 9. Fallback và Unicode: cùng văn bản chưa chắc cùng byte

Password KDF nhận **byte**, nên fallback scheme phải gắn với đúng **cách biến chuỗi người dùng nhập thành byte**:

```text
Record legacy A: raw UTF-8 -> bcrypt
Record legacy B: NFC -> UTF-8 -> PBKDF2
Record hiện hành: NFC -> UTF-8 -> Argon2id
```

Ví dụ, `café` có `é` dựng sẵn và `cafe\u0301` có `e` cộng dấu sắc kết hợp; hai chuỗi có thể trông giống nhau nhưng UTF-8 khác nếu không chuẩn hóa NFC. Khi chuyển sang Argon2id, ứng dụng không được áp policy NFC mới **trước bước xác minh bằng verifier cũ** nếu bản ghi cũ dùng raw UTF-8.

| Text profile | Ý nghĩa | Lưu ý migration |
| --- | --- | --- |
| `raw-utf8-v1` | Không normalize, encode UTF-8 trực tiếp | Cùng grapheme có thể có byte khác |
| `nfc-utf8-v1` | Normalize NFC rồi encode UTF-8 | Thống nhất nhiều dạng tương đương chuẩn tắc |
| `nfkc-utf8-v1` | Compatibility normalize NFKC rồi UTF-8 | Có thể gộp chuỗi khác hình dạng, phải cân nhắc |
| `legacy-latin1-v1` | Dùng code page lịch sử | Chỉ cho record đã biết, có thể không biểu diễn Unicode đầy đủ |
| `legacy-utf16le-v1` | Byte UTF-16LE lịch sử | Không thể tự đổi sang UTF-8 mà vẫn verify hash cũ |

**Không tự `trim`, `lower`, bỏ dấu, casefold hoặc thử mọi normalization** để “cứu” login. Điều đó có thể tăng tập password được chấp nhận và làm nặng nhiều phép KDF. Phải version hóa pipeline và chỉ dùng đúng profile của record.

### Độ dài bcrypt là byte

Nhiều triển khai bcrypt lịch sử chỉ xử lý **72 byte đầu** của input, hoặc phiên bản thư viện mới có thể **báo lỗi** khi vượt mốc 72 byte. Mật khẩu chứa tiếng Việt/emoji thường vượt 72 byte trước khi đạt 72 ký tự hiển thị. Nếu fallback bcrypt cũ đã **cắt ngầm**, verifier thành công với ứng viên dài **không chứng minh byte phía sau mốc 72 đã được xác minh**.

Vì vậy, không âm thầm rehash toàn bộ ứng viên dài ấy thành Argon2id rồi khẳng định nó là cùng mật khẩu đã được chứng thực. Có thể yêu cầu **đặt mật khẩu mới** trong một quy trình an toàn, thay vì biến một trường hợp legacy mơ hồ thành hash mới có ngữ nghĩa khác.

## 10. Fallback không thể chuyển hash cũ thành hash mới nếu thiếu plaintext

Những việc **không thể** làm chỉ với một password hash đã lưu:

- Giải mã bcrypt/PBKDF2/scrypt/Argon2id để lấy password gốc.
- Thay salt và tham số trong record rồi mong tag hash cũ vẫn hợp lệ.
- Hash tiếp `old_encoded_hash` bằng Argon2id và coi đó là Argon2id của **mật khẩu người dùng**.
- Chạy một batch migration từ database dump để tạo lại **password KDF mới đúng nghĩa** cho tất cả người dùng khi không có password.

Có những thiết kế **bọc** hash legacy bằng một lớp KDF hoặc HMAC server-side được đánh giá, nhưng đó là **định dạng xếp lớp đặc thù**, không tương đương với việc đã tạo lại hash từ mật khẩu gốc. Nó cần verifier và metadata riêng, đánh giá kẻ tấn công biết hash bên trong, chi phí kiểm tra, pepper rotation, khả năng rollback và kế hoạch thoát khỏi lớp legacy. Không nên biến nó thành một shortcut mặc định.

### Hai con đường migration rõ ràng

1. **Login-driven rehash:** user nhập mật khẩu, record cũ xác minh đúng, ứng dụng tạo hash mới từ ứng viên đã được chấp nhận với salt và cost hiện hành.
2. **Password reset có xác minh quyền:** user không thể verify bằng profile cũ hoặc cần thay bí mật vì legacy quá yếu/mơ hồ; dùng reset token entropy cao, TTL, one-time, kênh đã xác minh và xử lý MFA/session theo chính sách.

**Không lưu plaintext trong cache, log hoặc queue “để batch rehash cuối tuần”.** Nếu cần rehash sau login, thực hiện trong khoảng thời gian request được kiểm soát hoặc quy trình không bền vững hóa plaintext, xóa buffer có thể kiểm soát sau lần sử dụng cuối.

## 11. Sau khi verifier cũ xác nhận đúng: nâng cấp hash như thế nào?

Quy trình **login-driven rehash** phải giữ hai quyết định tách biệt:

1. **Authentication decision:** password ứng viên có được verifier của **record hiện tại** xác nhận đúng không?
2. **Migration decision:** sau khi xác minh đúng, có đủ điều kiện an toàn để tạo record theo policy mới không, và việc ghi DB có xảy ra không?

```mermaid
flowchart TD
    A["Đọc record scheme/profile cũ"] --> B["Guard cost + format + text profile"]
    B --> C["Verify candidate theo RECORD CŨ"]
    C -->|Sai/lỗi| D["Không rehash, không cấp session"]
    C -->|Đúng| E{"Profile cũ có độ mơ hồ?\nVí dụ bcrypt 72-byte truncation"}
    E -->|Có| F["Đánh dấu cần đặt mật khẩu mới an toàn"]
    E -->|Không| G{"Policy hiện tại mạnh hơn?\nCó cho phép chuyển text profile?"}
    G -->|Không| H["Giữ record, tiếp tục xác thực"]
    G -->|Có| I["Tạo Argon2id hash mới từ candidate, salt CSPRNG mới"]
    I --> J["Compare-and-swap theo record version"]
    J --> K["Tiếp tục MFA/session theo policy"]
    F --> K
    H --> K
```

**Bước verify không dùng salt mới.** Với Argon2id/bcrypt, verifier đọc salt và cost từ encoded record; với scrypt/PBKDF2 custom, adapter đọc và validate salt/cost theo schema đã lưu, tính lại KDF rồi so digest bằng hàm phù hợp như `hmac.compare_digest`.

**Bước rehash dùng salt mới.** Password KDF mới phải được chạy **trên đầu vào password hợp lệ** (có text profile rõ), không chạy trên chuỗi hash cũ. Cấu hình mới chỉ áp dụng cho **record được tạo mới**, không làm “nâng cấp” thuật toán của record cũ cho tới khi ghi thay thế.

### Ví dụ thực hành: xác minh PBKDF2 legacy rồi tạo Argon2id

Ví dụ Python dưới đây giới hạn **chỉ một legacy profile cụ thể** để thấy luồng dữ liệu. Nó không phải framework đa KDF hoàn chỉnh; repository, transaction, kiểm soát phiên và các adapter khác cần tích hợp riêng.

```python
import base64
import binascii
import hashlib
import hmac
import unicodedata

from argon2 import PasswordHasher, Type

CURRENT = PasswordHasher(
    time_cost=3,
    memory_cost=65536,   # KiB, giá trị MINH HỌA.
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def candidate_bytes(password: str, profile: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("password must be str")
    if profile == "raw-utf8-v1":
        text = password
    elif profile == "nfc-utf8-v1":
        text = unicodedata.normalize("NFC", password)
    else:
        raise ValueError("unsupported profile")
    data = text.encode("utf-8", "strict")
    if not (1 <= len(data) <= 2048):
        raise ValueError("invalid byte length")
    return data


def verify_one_legacy_pbkdf2(password: str, record: dict) -> bool:
    # Không gọi hàm cho scheme không đúng.
    if record.get("scheme") != "pbkdf2-hmac-sha256":
        return False
    if record.get("text_profile") != "raw-utf8-v1":
        return False

    rounds = record.get("iterations")
    if type(rounds) is not int or not (100_000 <= rounds <= 2_000_000):
        return False          # Policy minh họa có cận cost.
    salt_text, tag_text = record.get("salt"), record.get("tag")
    if not isinstance(salt_text, str) or not isinstance(tag_text, str):
        return False
    if len(salt_text) > 64 or len(tag_text) > 128:
        return False

    try:
        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(tag_text, validate=True)
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", candidate_bytes(password, "raw-utf8-v1"),
            salt, rounds, dklen=32,
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, UnicodeError, binascii.Error):
        return False


def prepare_upgrade_after_verified_password(
    password: str, legacy_record: dict
) -> dict | None:
    if not verify_one_legacy_pbkdf2(password, legacy_record):
        return None

    # Sơ đồ này CHỈ minh họa khi migration sang NFC được policy cho phép.
    # Nếu raw -> NFC làm thay đổi ngữ nghĩa bí mật, cần giữ profile cũ
    # hoặc yêu cầu người dùng đặt mật khẩu mới, không tự ép mọi record.
    fresh_phc = CURRENT.hash(
        unicodedata.normalize("NFC", password)
    )  # argon2-cffi tự sinh salt CSPRNG mới.
    return {
        "scheme": "argon2id",
        "text_profile": "nfc-utf8-v1",
        "encoded": fresh_phc,
        "hash_policy_version": "argon2id-v3",
    }
```

Đoạn ví dụ này **không đưa exception của record/hạ tầng thành quyền truy cập**. Trong ứng dụng thật, cần tách `mismatch`, `invalid_record` và `infrastructure_error` ở bên trong (với thông báo công khai an toàn) và ghi sự kiện kỹ thuật không chứa secret. Các cận PBKDF2 trong code là **dải minh họa**, không tự bao phủ tất cả legacy: với record nằm ngoài dải, phải có profile migration riêng có kiểm soát hoặc quy trình reset.

**Điều phải thêm trong production:** bảo vệ rate limit trước KDF, KDF slots, kiểm tra schema record/giới hạn đầu vào, Argon2 verifier cho record hiện hành, các adapter scrypt/bcrypt, kiểm soát pepper, xử lý Unicode version, CAS update, MFA và session policy. Đừng lấy record hay `text_profile` từ body request của client.

## 12. Ghi thay thế có điều kiện: không để rehash cũ ghi đè mật khẩu mới

Hai request có thể đến cùng lúc:

```text
t0: record password = H_old
t1: Login A verify H_old đúng, bắt đầu rehash -> H_upgrade
t2: User reset password qua token hợp lệ -> H_reset, COMMIT
t3: Login A UPDATE password_hash = H_upgrade, không có điều kiện
=> H_reset bị ghi đè: mật khẩu mới của user không còn hiệu lực.
```

**Cách xử lý:** conditional update (*compare-and-swap*, CAS) theo revision/version hoặc record hash cũ. Ví dụ SQL minh họa:

```sql
UPDATE users
SET password_hash = :new_encoded_hash,
    password_scheme = 'argon2id',
    password_text_profile = :new_text_profile,
    hash_policy_version = :new_policy_version,
    password_record_version = password_record_version + 1
WHERE id = :user_id
  AND password_record_version = :version_seen_at_verify
  AND password_hash = :hash_seen_at_verify;

-- Chỉ coi đã nâng cấp khi số row cập nhật bằng 1.
-- Nếu 0: có thể một luồng khác đã đổi password/record; không ghi đè.
```

**Phân biệt hai loại version:**

- `password_record_version`: tăng khi metadata/hash record thay đổi, hỗ trợ CAS cho rehash.
- `credential_version`: có thể dùng để làm mất hiệu lực phiên sau khi **bí mật xác thực hoặc trạng thái quyền** thay đổi, ví dụ reset password. Rehash cùng password sang cost mới **không nhất thiết** cần làm mất hiệu lực mọi phiên.

Cơ chế thực tế phụ thuộc schema DB, mức cô lập giao dịch và các transaction cập nhật credential khác. **Mọi đường thay password** phải tuân thủ cùng quy tắc version/CAS; nếu một endpoint reset trực tiếp ghi đè mà không tăng revision, vẫn có thể phát sinh race.

### Thứ tự xử lý an toàn

1. Verify mật khẩu bằng **hash đã đọc**.
2. Chỉ nếu match, đánh giá policy/legacy đủ điều kiện rehash.
3. Tạo hash mới bằng **salt CSPRNG mới**; tránh giữ transaction lock trong thời gian KDF nặng nếu thiết kế cho phép.
4. CAS update với version/hash cũ.
5. Nếu CAS thất bại, **không retry ghi đè bằng H_upgrade**; đọc lại trạng thái nếu cần và xử lý theo policy.
6. Tiếp tục đánh giá MFA, trạng thái account và phiên; không hiểu “đã xác minh password cũ lúc t1” là quyền tự động dùng mãi sau khi credential đã thay ở t2.

**Không tạo background job chứa mật khẩu plaintext** chỉ để retry migration. Nếu CAS thất bại, bỏ hash thay thế tạm và xử lý lại trong một phiên xác thực hợp lệ sau này.

## 13. Rolling deployment: tránh verifier cũ làm hash yếu đi

Một rủi ro tinh vi nằm ở hai phiên bản ứng dụng chạy song song:

```text
Node A: current policy argon2id m=65536, t=3, p=1
Node B: current policy argon2id m=32768, t=3, p=1

A verify user, rehash -> m=65536
B verify user, thấy hash khác cấu hình B -> rehash -> m=32768
A lại nâng -> B lại hạ -> ...
```

Nhiều thư viện có hàm `check_needs_rehash` kiểm tra record có **khác cấu hình của instance đang chạy** không. Hàm đó **không tự biết** đâu là thứ tự mạnh/yếu của policy tổ chức, nên node B có thể tạo **downgrade** nếu dùng kết quả một cách máy móc.

### Phương án triển khai “đọc được trước, ghi mới sau”

1. **Phase A — Read compatibility:** triển khai verifier/format parser mới lên toàn bộ auth fleet. Vẫn tạo hash mới theo policy cũ cho tới khi mọi node **đọc được định dạng mới**.
2. **Phase B — Enable creation:** bật current creation policy mới có kiểm soát (feature flag/canary). Chỉ các node tương thích được phục vụ.
3. **Phase C — Opportunistic rehash:** bật rehash sau verify với cơ chế **chống downgrade**, CAS và guard tài nguyên.
4. **Phase D — Observe:** đo tỷ lệ record mới/cũ, lỗi login, tải KDF, rollback compatibility và hành vi tài khoản legacy.
5. **Phase E — Retire legacy:** chỉ tắt verifier cũ sau khi rủi ro, số lượng tài khoản và đường reset đã được xử lý.

**Quy tắc không downgrade:** chỉ rehash nếu chính sách mục tiêu **được cho phép là một bước tiến theo migration policy đã định nghĩa**, không chỉ vì `record != local_hasher_defaults`. Thứ tự chính sách không thể suy bằng cách so riêng một số `iterations` giữa Argon2id và PBKDF2; cần **policy version/transition graph** do tổ chức quản lý.

### Kế hoạch rollback phải tính đến record đã được ghi

Rollback binary không tự rollback password record. Nếu phiên bản cũ không hiểu định dạng mới, người dùng có hash Argon2id mới tạo trên bản phát hành vừa rollback có thể bị khóa đăng nhập. Vì vậy:

- Giữ **khả năng đọc format mới** trước khi bật ghi mới.
- Có thể dùng feature flag chỉ dừng **new creation/rehash**, không xóa verifier cần thiết.
- Không sửa hash mới về thuật toán cũ để “khôi phục login”.
- Giám sát khả năng verify sau rollback và có phương án recovery an toàn.

## 14. Import dữ liệu cũ không có scheme: xử lý thế nào?

Một số hệ thống cũ lưu:

```text
users.password_hash TEXT
  "vài chục ký tự hex"       hoặc
  "$2a$10$..."               hoặc
  "một chuỗi không có prefix"
```

Nếu không có metadata, điều tệ nhất là cho client “gửi lại scheme”, hoặc gọi tuần tự hàng loạt verifier cho đến khi một cái đúng. Thay vào đó, **kiểm kê và phân loại offline có kiểm soát** dựa vào nguồn nhập, phiên bản phần mềm từng tạo record, format có cấu trúc và tài liệu lịch sử.

### Các bước xử lý

1. Xác định các **nguồn dữ liệu** (ứng dụng/phiên bản/đợt import) và thời gian chúng được tạo.
2. Dựa trên bằng chứng, xác định những nhóm có prefix/format **không mơ hồ**; gắn `scheme` và `text_profile` với nhóm này.
3. Đối với record có format **xung đột hoặc mơ hồ**, không tự suy scheme từ độ dài hex (MD5 và các digest khác có thể dễ nhầm, và thông tin format không bảo đảm mật mã).
4. Lập danh sách tài khoản cần **password reset** hoặc hỗ trợ khôi phục an toàn nếu không thể chứng minh verifier lịch sử.
5. Theo dõi số bản ghi từng nhóm, không export plaintext hay password hash vào dashboard; hạn chế quyền của công cụ migration.
6. Sau khi đủ thông tin, triển khai adapter legacy có thời hạn và guard rõ, không thêm parser chung “đoán mọi thứ”.

Một số định dạng như bcrypt có prefix khá nhận diện được, nhưng vẫn phải kiểm tra **độ dài, alphabet, phiên bản, cost và thư viện**. Đặc biệt, **định dạng có vẻ hợp lệ không phải bằng chứng** dữ liệu có nguồn gốc an toàn nếu DB đã bị sửa.

### Có bao giờ được thử hai profile cho một record?

Một số hệ thống legacy thật sự **không lưu khác biệt giữa hai phiên bản encoding** nhưng đã biết nhóm dữ liệu lịch sử và phải có chính sách chuyển tiếp. Trong trường hợp đặc biệt, có thể nghiên cứu một adapter giới hạn chặt với **số nhánh cố định, profile có chứng cứ, rate limit/CPU budget, kiểm tra side-channel và thời hạn loại bỏ**. Tuy nhiên, đây là **ngoại lệ có đánh giá rủi ro**, không phải default.

Nếu hai profile cùng có thể match hoặc có ambiguity về bcrypt truncation, hệ thống cần định nghĩa rõ xử lý thay vì tùy tiện chọn “nhánh đầu tiên”. Khi không thể bảo đảm bí mật đã xác minh đúng, **yêu cầu thiết lập mật khẩu mới** thường rõ hơn và an toàn hơn.

## 15. Pepper, key rotation và lỗi kho bí mật trong fallback

Một migration có thể đồng thời chuyển:

- bcrypt không pepper sang Argon2id với cơ chế bảo vệ mới;
- pepper version cũ sang secret mới do KMS quản lý;
- sơ đồ `HMAC(password) -> KDF` sang một profile khác;
- thuật toán KDF và encoding profile cùng lúc.

Điều này đòi hỏi mỗi record hoặc nhóm record phải biết **pepper strategy/key ID** nếu sơ đồ có dùng pepper. Việc đổi pepper không phải là “lấy salt khác”; secret cần quản lý riêng.

| Tình huống | Hành động đúng |
| --- | --- |
| Record cũ dùng pepper key version A | Chọn đúng key A theo metadata server đã validate |
| Current policy dùng key version B | Tạo record mới theo sơ đồ B sau verify đầy đủ |
| KMS không sẵn sàng hoặc không tìm thấy key A | Fail closed, giám sát/khôi phục vận hành |
| Pepper A bị lộ | Ứng phó sự cố, đánh giá rotation/reset/rehash và ảnh hưởng DB |
| Client yêu cầu bỏ pepper vì “thiết bị cũ” | Từ chối; client không quyết định verifier policy |

**Không thử mọi pepper key chỉ vì đúng key không dùng được**, trừ khi một sơ đồ legacy đã được đánh giá và triển khai ngoại lệ cụ thể. Mỗi lần thử khác làm tăng work factor và có thể tạo tín hiệu về trạng thái record. Không lồng nhiều lớp pepper/HMAC tùy ý trong quá trình migration mà thiếu định dạng record và kế hoạch key rotation.

**Quan trọng:** pepper bị mất có thể khiến các record được bảo vệ bằng nó **không thể verify**. Trong trường hợp không phục hồi được secret đúng, phải dùng **password reset an toàn**, không “tạm bỏ pepper” rồi so KDF chưa được thiết kế cho nhánh ấy.

## 16. Account enumeration, timing và tài nguyên khi có nhiều KDF

Với cơ sở dữ liệu chứa nhiều thuật toán, login fail có thể mất thời gian khác nhau theo loại record:

```text
Identifier không có record: lookup -> lỗi nhanh
Identifier có bcrypt cost thấp: bcrypt -> lỗi
Identifier có Argon2id memory cao: Argon2id -> lỗi chậm hơn
Identifier có PBKDF2 cost legacy: PBKDF2 -> lỗi với latency khác
```

Attacker có thể đo lặp lại để suy đoán **sự tồn tại tài khoản, nhóm legacy hoặc trạng thái migration**. Không có một lời hứa “toàn HTTP login constant-time” thực tế chỉ bằng một phép so sánh thời gian cố định.

### Các lớp giảm rủi ro

1. **Thông báo lỗi chung:** không trả `“tài khoản này dùng bcrypt”`, `“PBKDF2 record expired”` hoặc `“username không tồn tại”` trong body/status không phù hợp.
2. **Chính sách rate limit nhất quán:** giới hạn trước KDF theo nguồn/identifier đã chuẩn hóa, tránh tạo khác biệt 429 giữa tài khoản thật và giả.
3. **Kiểm soát số phép KDF đồng thời:** tránh một request fallback kích hoạt nhiều phép hash/verify liên tiếp.
4. **Dummy verifier khi cần:** có thể giảm chênh lệch giữa tồn tại/không tồn tại, nhưng phải qua cùng admission control vì dummy KDF cũng tiêu tốn CPU/RAM; không làm mọi trường hợp timing tuyệt đối bằng nhau.
5. **Giới hạn thông tin audit/telemetry:** event nội bộ có thể ghi scheme hoặc policy version ở mức cần thiết; API công khai không tiết lộ.
6. **Phân tách mismatch và error:** bên trong cần phân loại để vận hành, nhưng cả hai **không được thành authentication success**.
7. **Không thêm độ trễ `sleep()` rồi gọi là constant-time:** độ trễ mạng, queue, cache và KDF khác nhau vẫn có thể lộ tín hiệu.

Với PBKDF2/scrypt tự triển khai ở cấp thấp, dùng `hmac.compare_digest(actual, expected)` cho derived key đúng kiểu/độ dài. Với Argon2id/bcrypt, ưu tiên **verifier của thư viện**. So sánh an toàn không khắc phục việc gọi nhiều KDF theo các nhánh hoặc lộ trạng thái account qua HTTP.

### Rate limiting không giảm nguy cơ hash bị crack offline

Rate limit phân tán, MFA/passkey và admission control giúp chặn lạm dụng **online**. Nếu attacker đánh cắp database chứa bcrypt cost thấp hoặc SHA-1 legacy, họ có thể thử ứng viên **trên máy riêng**. Cần kế hoạch rút ngắn thời gian tồn tại của hash yếu, chọn KDF/cost phù hợp và quản lý mật khẩu duy nhất/khó đoán; không coi API limiter là biện pháp giải quyết hash yếu đã rò.

## 17. Xử lý định dạng quá yếu và kế hoạch ngừng fallback

Không phải định dạng nào cũng nên được giữ lại bằng mọi giá. Một record lưu `MD5(password)`, `SHA1(password)`, `SHA256(password)` không có KDF hoặc một sơ đồ tự phát không salt/cost thường có rủi ro ngoại tuyến cao hơn đáng kể so với password hashing chuyên dụng.

### Quyết định theo rủi ro, không chỉ mức tương thích

| Loại legacy | Hướng xử lý có thể cân nhắc | Điều kiện |
| --- | --- | --- |
| **Argon2id cost cũ nhưng vẫn trong ngưỡng chấp nhận** | Tiếp tục verify có giới hạn, rehash opportunistic | Có thể xác minh đúng, cost/format hợp lệ |
| **bcrypt legacy hợp lệ** | Verify có hạn mức, chuyển sang KDF mới khi đủ cơ sở | Kiểm tra prefix, Unicode, giới hạn byte và mật khẩu dài |
| **PBKDF2-HMAC iteration cũ** | Giữ adapter có giới hạn để nâng sau verify | PRF, salt, cost và profile có metadata rõ |
| **scrypt profile cũ** | Verify bằng N/r/p cũ trong ngân sách RAM | Cần guard trước cấp phát và benchmark |
| **MD5/SHA-1/fast SHA-256 password, không salt** | Ưu tiên lộ trình reset/hạn chế thời gian hỗ trợ | Phân tích rủi ro lộ DB, chính sách tổ chức, dữ liệu legacy |
| **Định dạng tự chế không rõ thuật toán hoặc byte profile** | Từ chối đoán mò, dùng recovery có xác minh | Không có cơ sở để tin một kết quả “match” |
| **Hash nghi đã bị lộ trong sự cố** | Quyết định reset/risk response, session handling | Không coi rehash cũ là giải pháp xóa dữ liệu đã lộ |

**Không có một thời gian giữ legacy duy nhất cho mọi hệ thống.** Tính nhạy cảm tài khoản, rủi ro lộ database, tỷ lệ người dùng không quay lại, nghĩa vụ tổ chức và khả năng khôi phục phải được xem xét cùng nhau.

### Mô hình vòng đời support từng profile

```text
ACTIVE_CREATE
    -> VERIFY_ONLY
    -> VERIFY_ONLY_WITH_MIGRATION
    -> RESET_REQUIRED
    -> RETIRED
```

Các trạng thái này chỉ là khái niệm quy trình. Một profile đang `VERIFY_ONLY` không được dùng để tạo mật khẩu mới trong signup/reset. Khi chuyển sang `RESET_REQUIRED`, server không còn chấp nhận password verification theo scheme đó như cách cấp full access; người dùng cần quy trình thiết lập lại password phù hợp.

### “Đã nâng cấp hash” không xóa hậu quả khi bản dump cũ đã bị lấy

Giả sử attacker từng lấy hash SHA-1 hoặc bcrypt cost thấp. Sau đó hệ thống chuyển record lưu trữ sang Argon2id. Attacker **vẫn giữ bản hash cũ đã lấy** và có thể tiếp tục dò đoán ngoại tuyến. Nếu cùng password vẫn được sử dụng, nâng KDF của record hiện tại **không tự làm mất giá trị password đã bị suy ra từ bản cũ**.

Trong trường hợp nghi ngờ dump bị lộ, cần đánh giá **bắt buộc thay password**, mật khẩu tái sử dụng ở các dịch vụ khác, MFA/passkey, thu hồi session, thông báo và điều tra nguyên nhân. Đây là quyết định ứng phó sự cố riêng, không đồng nhất với việc chạy migration script thành công.

## 18. Audit, metrics và vận hành fallback

Một hệ thống migration cần biết:

- Có bao nhiêu record đang ở mỗi scheme/profile?
- Có bao nhiêu lần verify thành công, mismatch, lỗi format hoặc lỗi KDF resource?
- Tỷ lệ rehash thành công và CAS conflict là bao nhiêu?
- Có node nào **tạo record policy cũ** sau ngày bật policy mới không?
- Có tài khoản nào bị chặn do text profile/pepper key cũ không còn khả dụng?
- Tải CPU/RAM, KDF queue và p95/p99 đăng nhập thay đổi thế nào?

### Event và metric gợi ý

| Event/metric | Mục tiêu | Không nên chứa |
| --- | --- | --- |
| `password_verify_attempt_total{scheme,outcome}` | Theo dõi lỗi và phân bố format | Email, password, raw hash trong label |
| `password_kdf_duration_ms{scheme,profile}` | Quan sát thời gian verify | Identifier từng user |
| `password_kdf_inflight`, `password_kdf_queue_depth` | Phát hiện quá tải tài nguyên | Mật khẩu và token |
| `password_record_inventory{scheme,policy}` | Thống kê tiến độ migration | Xuất toàn bộ record ra dashboard |
| `password_rehash_total{from_policy,to_policy,outcome}` | Đo nâng cấp và phát hiện downgrade | Plaintext/hash nguyên vẹn |
| `password_migration_cas_conflict_total` | Theo dõi cập nhật đồng thời | Bản raw request |
| `password_unsupported_format_total{reason_class}` | Phát hiện định dạng hỏng/không hỗ trợ | Chuỗi hash đầy đủ trong lỗi |
| `password_policy_downgrade_blocked_total` | Phát hiện node muốn tạo hash yếu hơn | Pepper, secret config |

### Một bản ghi audit mẫu

```json
{
  "event_type": "PASSWORD_HASH_MIGRATION_COMMITTED",
  "event_id": "evt_demo_942",
  "subject_ref": "internal_user_41",
  "from_policy": "bcrypt-v1",
  "to_policy": "argon2id-v3",
  "reason": "verified_login_rehash",
  "result": "committed",
  "source": "auth-service",
  "request_ref": "req_demo_512"
}
```

Các giá trị là **dữ liệu giả**. Audit có thể ghi subject ref, policy ID, kết quả commit và thời điểm, nhưng **không ghi password, byte mật khẩu, encoded hash, salt, pepper, reset token, OTP hoặc cookie**. Tùy yêu cầu bảo mật, cần giảm định danh/địa chỉ IP trong log, phân quyền và quy định retention.

**Phân biệt attempted và committed:** việc verifier trả match hoặc hàm `hash()` tạo output thành công **không chứng minh** bản ghi DB đã được nâng. Chỉ phát `MIGRATION_COMMITTED` sau khi CAS/transaction commit; nếu row count = 0, ghi outcome `skipped_conflict` chứ không coi là thành công.

### Cảnh báo nên có

1. Tỷ lệ login error tăng đột biến sau khi loại một verifier.
2. Bản ghi Argon2id mới không được node version cũ nhận diện.
3. Có rehash về policy yếu hơn hoặc có hai nhóm node liên tục thay hash cùng tài khoản.
4. Redis/rate limiter ở degraded mode làm số verify KDF tăng mạnh.
5. Lỗi parser/cost bound vượt mức, có thể liên quan record hỏng hoặc thao tác DB bất thường.
6. Số record legacy không giảm theo kế hoạch, nhưng số lần reset thất bại tăng.
7. Pepper/KMS key version cũ hết khả dụng trước khi account liên quan được xử lý.

**Không suy ngay rằng tỷ lệ lỗi tăng là do attacker.** Một ứng dụng mobile cũ dùng encoding khác, rolling deployment sai thứ tự hoặc rate limit quá gắt cũng tạo mẫu tương tự. Cần phân tích cả cohort, release, policy và tải hạ tầng.

## 19. Ma trận kiểm thử fallback nhiều định dạng

Không nên chỉ kiểm thử “mật khẩu đúng” với Argon2id hiện hành. Cần mô phỏng **đường tương thích và đường từ chối**:

| Tình huống kiểm thử | Kết quả mong muốn |
| --- | --- |
| Argon2id PHC đúng mật khẩu | Xác minh đúng bằng salt/cost đã lưu |
| Argon2id PHC sai mật khẩu | Mismatch; **không** gọi bcrypt/PBKDF2 sau đó |
| bcrypt prefix/cost hợp lệ | Chọn đúng bcrypt adapter một lần |
| bcrypt candidate vượt 72 byte trên record legacy | Xử lý theo profile lịch sử, **không** tự rehash đuôi chưa được verify |
| scrypt record hợp lệ với N/r/p cũ | Verify bằng tham số cũ trong ngân sách |
| PBKDF2-HMAC record hợp lệ | Kiểm tra PRF, iterations, salt, digest và so byte phù hợp |
| Record bị sửa `scheme="unknown"` | Fail closed, không thử tất cả |
| Argon2 memory cực lớn hoặc PBKDF2 iterations khổng lồ | Từ chối trước khi tạo việc KDF nặng |
| Salt/tag Base64 sai hoặc quá dài | Từ chối, không log raw record |
| Scheme trong cột DB khác prefix encoded hash | Từ chối mismatch, không “tự sửa” |
| Tài khoản không tồn tại | Phản hồi không tạo account-enumeration oracle theo policy |
| Password Unicode composed/decomposed khác nhau | Theo **text profile của record**, không theo default mới |
| Legacy raw-UTF-8 không có metadata đủ | Không thử vô hạn; recovery nếu thiếu bằng chứng |
| Record dùng pepper key A, kho chỉ có key B | Không bỏ pepper; fail closed/recovery |
| Verifier throw exception/OOM guard | Không chuyển sang verifier yếu hoặc cấp session |
| Verify thành công nhưng rehash CAS conflict | Không ghi đè credential đã đổi |
| Node policy cũ đọc record do node mới tạo | Verify được, không hạ cost |
| Node policy mới sau rollout | Chỉ tạo hash theo current creation policy |
| Mất kết nối rate limiter | Áp đúng degraded mode đã định, bảo vệ KDF |
| Hash mới đã commit nhưng notification/audit sink chậm | Trạng thái DB nhất quán; outbox/retry khi áp dụng |
| Password verify xong, MFA chưa đạt | Không cấp full session |
| Ngừng hỗ trợ scheme legacy | Có đường reset an toàn, thông báo và giám sát |

### Kiểm thử về thời gian và tải đồng thời

Với hệ thống nhiều scheme, cần đo phân bố latency cho **đúng, sai, không có record, record hỏng**, tại **thời điểm bình thường và khi có nhiều yêu cầu đồng thời**. Thử các trường hợp:

- Một IP nhắm nhiều tài khoản (password spraying) và nhiều IP nhắm một tài khoản.
- Một số record Argon2id có cost cao cùng lúc với nhiều bcrypt/PBKDF2 record cũ.
- Một loạt record malformed được tìm tới trong một giờ cao điểm.
- Redis timeout, KDF worker pool hết slot, queue đạt trần và container gần OOM.
- Canary vừa bật create Argon2id trên một nhóm node; phần còn lại chỉ chạy verifier cũ.

Không biến bài kiểm thử thành hành vi dò mật khẩu của tài khoản thật. Dùng **fixture giả**, môi trường kiểm thử được phép, credential test riêng và giới hạn traffic. Không thu thập mật khẩu thật vào log/heap dump để “kiểm tra migration”.

### Những assertion quan trọng

```text
assert chosen_verifier_count == 1 for valid record
assert unknown_scheme_does_not_call_kdf
assert malformed_record_never_grants_session
assert cost_over_limit_is_rejected_before_KDF
assert verification_failure_does_not_rehash
assert CAS_conflict_does_not_replace_new_password
assert old_deployment_does_not_downgrade_new_hash
assert audit_events_never_include_plaintext_or_raw_hash
```

Các câu `assert` là **đặc tả bằng chữ**, không phải cú pháp Python chạy được nguyên văn; trong test thật cần fake/stub verifier, đo số lần gọi, kiểm tra DB row count và kiểm tra telemetry.

## 20. Tình huống thực hành: bốn thế hệ hash và một fallback sai

**Bối cảnh giả định:** một công ty đang hợp nhất ba dịch vụ xác thực. Sau khi nhập tài khoản, database có:

- **40%** record bcrypt `$2b$`, một số được tạo bởi thư viện cũ có thể cắt đầu vào ở 72 byte.
- **30%** record PBKDF2-HMAC-SHA-256 với số vòng và salt lưu trong JSON riêng.
- **20%** record scrypt từ ứng dụng mobile cũ, có chính sách raw UTF-8.
- **10%** record Argon2id với PHC format, được chọn làm policy tạo hash mới.

Để người dùng đăng nhập được, đội phát triển viết code:

```python
# ANTI-PATTERN: không dùng trong production.
def login(password, stored_value):
    for verifier in [
        try_argon2id,
        try_bcrypt,
        try_scrypt,
        try_pbkdf2,
        try_legacy_sha1,
    ]:
        try:
            if verifier(password, stored_value):
                return create_full_session()
        except Exception:
            pass  # "Thử thuật toán tiếp theo cho đến khi chạy được."
    return generic_login_error()
```

Sau khi triển khai, đội vận hành gặp:

1. Độ trễ login sai tăng, memory pressure lớn khi nhiều request đến cùng lúc.
2. Một người dùng bcrypt Unicode có mật khẩu dài hơn 72 byte không đăng nhập được sau khi đổi phiên bản thư viện.
3. Một bản ghi bị sửa metadata sang thuật toán yếu, và hệ thống vẫn thử nhánh đó.
4. Khi rolling deployment, node cũ sau verify lại tạo hash với policy thấp hơn node mới.
5. Khi người dùng reset password đúng lúc login cũ rehash, hash mới đôi khi bị ghi đè.
6. Dashboard được gắn label theo `username` và log nguyên `stored_value` để phân tích.

### Phân tích nguồn gốc vấn đề

| Dấu hiệu | Lỗi kiến trúc | Điều cần thay |
| --- | --- | --- |
| Mỗi login sai chạy nhiều KDF | “Try all” thay vì single dispatch | Chọn verifier theo scheme/profile của record |
| Trình xử lý nuốt mọi exception | Không phân biệt mismatch/lỗi vận hành | Fail closed; ghi reason class nội bộ |
| Hash legacy bcrypt dài thất bại | Thay đổi hành vi 72 byte và text profile | Verifier legacy có giới hạn, lộ trình reset khi mơ hồ |
| Metadata bị sửa dẫn tới nhánh yếu | Không có allowlist và bảo vệ record | Validation, phân quyền DB, chỉ legacy cần thiết |
| Node cũ rehash xuống cost | So default cục bộ, không có policy ordering | Rollout verifier trước, chống downgrade |
| Rehash ghi đè reset | UPDATE không có CAS | Ghi theo record version/hash cũ |
| Log/metrics có username/hash | Rò dữ liệu và high cardinality | Mã sự kiện, policy ID, correlation ID có kiểm soát |

### Kế hoạch xử lý theo các đợt

**Đợt 1 — Dừng đường bỏ kiểm soát:** loại nhánh `try_legacy_sha1` nếu không có migration policy rõ; không để exception từ Argon2id/scrypt kích hoạt thử thuật toán yếu khác. Áp rate limit trước KDF, trần số KDF in-flight và trần RAM.

**Đợt 2 — Phân loại dữ liệu:** từ nguồn import/record format, gắn `scheme`, `text_profile`, cost và pepper key ID nếu có. Những record không phân loại chắc chắn chuyển sang quy trình khôi phục, không đoán bừa.

**Đợt 3 — Tạo verifier adapter riêng:** mỗi adapter parse/validate đúng một định dạng, dùng salt/cost của record, kiểm tra input length, có time/resource limit, không log secret. Một record chỉ gọi **một adapter**.

**Đợt 4 — Chốt current policy:** tất cả bản ghi mới dùng Argon2id với salt CSPRNG riêng và tham số đã benchmark. Bật write policy mới **sau khi toàn bộ node đọc được format mới**, có canary, rollback plan và policy version.

**Đợt 5 — Nâng dần sau verify:** nếu password đúng và legacy profile không mơ hồ, tạo hash hiện hành từ ứng viên hợp lệ, CAS theo record version; khi bcrypt truncation hoặc profile không xác định làm yếu căn cứ verify, yêu cầu thiết lập mật khẩu mới an toàn.

**Đợt 6 — Chuyển tiếp yếu tố bảo vệ khác:** password đúng chưa tự cho full session. Duy trì MFA, session revocation sau reset, chống account enumeration, bảo vệ token khôi phục, auditing thay credential và notification.

**Đợt 7 — Rút legacy:** theo dõi số lượng record từng định dạng; quyết định thời hạn `VERIFY_ONLY`, `RESET_REQUIRED`, `RETIRED`. Xử lý nhóm người dùng không đăng nhập lâu thay vì để SHA-1/legacy branch tồn tại vô thời hạn.

### Câu hỏi thảo luận

1. Vì sao thêm thuật toán thứ năm vào vòng `try all` có thể khiến login thất bại tốn nhiều CPU hơn?
2. Khi ứng dụng đọc record bcrypt và password sai, có lý do gì để thử PBKDF2 cùng ứng viên không?
3. Nếu record không có metadata và chuỗi hex giống nhiều kiểu digest, nhóm nên làm gì?
4. Vì sao xác minh bcrypt legacy dài hơn 72 byte không đủ để chắc chắn toàn bộ password được chấp nhận?
5. Phép cập nhật nào tránh một lần rehash sau login ghi đè password reset đồng thời?
6. Trong rolling deployment, khi nào mới nên bật tạo record theo Argon2id policy mới?
7. Nếu attacker từng lấy password hash yếu trước migration, việc cập nhật DB hiện tại có thu hồi bản dump đó không?

## 21. Những ngộ nhận thường gặp

**“Fallback nghĩa là thử mọi thuật toán cho đến khi đúng.”** Sai. Nên chọn verifier **một lần theo metadata hợp lệ** và từ chối khi record không xác định.

**“Nếu Argon2id ném exception, thử bcrypt sẽ giúp hệ thống khả dụng hơn.”** Không. Exception có thể biểu thị lỗi record/tài nguyên, không phải mật khẩu sai; thử tiếp có thể tạo downgrade hoặc DoS.

**“Thêm verifier SHA-1 không ảnh hưởng nếu current policy là Argon2id.”** Có ảnh hưởng. Mỗi legacy branch được chấp nhận mở thêm trạng thái bảo mật cần quản lý; hash nhanh legacy bị crack ngoại tuyến nhanh hơn và có thể bị lạm dụng nếu phân loại sai.

**“Có prefix trong hash nghĩa là có thể tin tuyệt đối.”** Không. Phải validate định dạng, cost và nguồn record; DB có thể bị import sai hoặc bị sửa.

**“Cứ đổi default KDF là tất cả password hash đã được nâng cấp.”** Sai. Record cũ giữ thuật toán/salt/cost cũ cho tới khi được thay bằng hash mới sau verify hoặc reset.

**“Hash lại chuỗi bcrypt hash bằng Argon2id tương đương rehash mật khẩu.”** Sai. Đầu vào Argon2id khi ấy là chuỗi hash cũ, không phải password người dùng.

**“Sau khi bcrypt cũ verify ứng viên dài, mọi byte của ứng viên đều đã được chứng minh.”** Không chắc. Nếu thư viện cũ cắt 72 byte, phần đuôi không được kiểm tra.

**“Đăng nhập cũ dùng raw UTF-8, cứ normalize NFC rồi kiểm tra sẽ luôn thân thiện hơn.”** Không. Việc đổi byte đầu vào có thể làm mất khả năng verify hoặc mở rộng tập password được chấp nhận.

**“Một hash trong DB có cost quá lớn vẫn phải verify để giữ tương thích.”** Không. Metadata lỗi/ác ý có thể gây DoS; cần cận và profile được phép.

**“Có thể cho client chọn `scheme` để server khỏi phải phân loại.”** Không. Client không phải nguồn chính sách password verifier đáng tin.

**“Nếu pepper/KMS lỗi thì bỏ qua pepper để đăng nhập.”** Không. Điều này vi phạm sơ đồ xác minh; phải fail closed và dùng xử lý recovery/availability phù hợp.

**“`check_needs_rehash` luôn biết đâu là hash mạnh hơn.”** Không. Nó có thể chỉ so với tham số cục bộ của node, dẫn tới downgrade khi triển khai xen kẽ.

**“CAS conflict nghĩa là password verify trước đó đã sai.”** Không. Password có thể đã được xác minh đúng, nhưng record đã thay đổi đồng thời; không được ghi đè record mới.

**“Constant-time compare làm mọi nhánh fallback không lộ timing.”** Không. KDF khác cost, lookup khác, parser và network/queue vẫn tạo chênh lệch; cần đánh giá toàn luồng.

**“Có rate limit API thì bản dump hash bị lộ không thể crack.”** Không. Cracking offline diễn ra bên ngoài hệ thống; password KDF/salt/cost và mật khẩu khó đoán mới trực tiếp tăng chi phí.

**“Đã migrate hash xong là không cần nghĩ tới mật khẩu bị lộ trước đó.”** Không. Attacker có thể tiếp tục thử trên bản dump cũ; cần ứng phó và reset nếu rủi ro yêu cầu.

## 22. Checklist thiết kế và câu hỏi tự kiểm tra

### Checklist fallback nhiều định dạng

- [ ] Có **current creation policy** duy nhất được quản lý, với danh sách legacy **verify-only** rõ?
- [ ] Mỗi password record có scheme/version, salt, cost, tag, text profile và metadata/pepper key ID cần thiết?
- [ ] Verifier được **dispatch một lần** từ metadata hợp lệ, không thử tuần tự mọi thuật toán hoặc mọi normalization?
- [ ] Có allowlist schema, prefix, cost, kích thước, encoding và upper bound riêng cho Argon2id/bcrypt/scrypt/PBKDF2?
- [ ] Client không thể đặt `algorithm`, `iterations`, `memory_cost` hoặc text profile để điều khiển verifier?
- [ ] Record hỏng, scheme không biết hoặc KDF lỗi đều **fail closed**, không chuyển sang thuật toán yếu hay cấp session?
- [ ] Với Argon2id, `m/t/p` và tổng RAM KDF có giới hạn; với scrypt, `N/r/p` và `maxmem` được kiểm soát?
- [ ] Với bcrypt, đã hiểu prefix/phiên bản và **giới hạn 72 byte** của legacy, tránh rehash ứng viên dài mơ hồ?
- [ ] Với PBKDF2, có PRF/iterations/salt/dklen rõ và `hmac.compare_digest` khi so derived key tự quản?
- [ ] Unicode/UTF-8/NFC/NFKC được xử lý đúng **theo profile của record**, không thay đổi âm thầm?
- [ ] Salt mới là CSPRNG riêng cho hash mới, còn verify dùng salt/cost đã lưu?
- [ ] Pepper/KMS/secret version nếu có được bảo vệ, không thử mọi key hoặc bỏ qua khi lỗi?
- [ ] Không lưu plaintext password/byte vào queue, cache, log hoặc file để batch rehash?
- [ ] Rehash chỉ **sau verify đúng**, tạo hash từ candidate, dùng CAS và không ghi đè reset đồng thời?
- [ ] Có chính sách **không downgrade** khi các node chạy nhiều phiên bản trong rolling deployment?
- [ ] Verifier mới đã được triển khai cho toàn fleet **trước khi bật tạo** record theo policy mới?
- [ ] Có kế hoạch rollback compatibility, canary, giám sát và timeline **retire** từng verifier legacy?
- [ ] Có rate limit phân tán, admission control KDF, MFA/passkey, chống account enumeration và quản lý session?
- [ ] Audit/metrics chỉ ghi event, policy, kết quả, correlation ID ở mức cần thiết, không ghi password/raw hash/token?
- [ ] Đã thử format hỏng, cost injection, pepper outage, Unicode, bcrypt truncation, CAS race, rollout hỗn hợp và recovery?
- [ ] Đối với hash quá yếu hoặc dữ liệu không xác định, đã có quy trình **password reset có xác minh quyền** an toàn?

### Câu hỏi tự kiểm tra

1. “Fallback nhiều định dạng” giải quyết nhu cầu gì khi hệ thống đã chuyển default từ bcrypt sang Argon2id?
2. Tại sao một record hợp lệ chỉ nên gọi **một verifier** thay vì thử cả Argon2id, bcrypt, scrypt, PBKDF2?
3. Những metadata nào giúp verifier xác định đúng KDF, salt, cost và Unicode profile của record?
4. Vì sao không được sửa chuỗi `$2b$12` thành `$2b$14` để “nâng bcrypt”?
5. Nếu PBKDF2 record có iterations cực lớn, tại sao guard phải chạy **trước** khi gọi KDF?
6. Một record tự khai là Argon2id nhưng PHC có prefix không khớp cần được xử lý thế nào?
7. Tại sao profile `raw-utf8-v1` và `nfc-utf8-v1` có thể xác minh khác nhau với password nhìn giống hệt?
8. Với bcrypt legacy cắt 72 byte, vì sao rehash toàn bộ candidate dài sang Argon2id có thể tạo ý nghĩa mật khẩu mới?
9. Rehash sau login phải dùng mật khẩu ứng viên hay encoded hash cũ làm đầu vào?
10. Trong trường hợp reset password commit trước rehash cũ, CAS cần kiểm tra thông tin gì?
11. Vì sao một node cũ có thể hạ cost của record mới dù gọi `check_needs_rehash` “đúng API”?
12. Để rolling deployment an toàn, nên triển khai **khả năng đọc** format mới trước hay bật tạo hash mới trước?
13. Không có metadata và không biết scheme, có nên thử mọi thuật toán/pepper key hay yêu cầu khôi phục có kiểm soát?
14. Pepper key version A mất, có thể bỏ qua pepper và chỉ so KDF không?
15. Khi hỗ trợ nhiều KDF với latency khác nhau, những tín hiệu nào có thể làm lộ account existence?
16. Khi nào nên chuyển profile legacy từ `VERIFY_ONLY` sang `RESET_REQUIRED` và `RETIRED`?
17. Migrate từ hash yếu sang Argon2id có làm mất giá trị bản hash yếu mà attacker lấy được trước đó không?
18. Kể ba metric phát hiện lỗi rollout hoặc policy downgrade mà không cần ghi username/password vào dashboard.
19. Rate limiting và password KDF chống hai nhóm tấn công khác nhau như thế nào?
20. Nếu người dùng xác minh password đúng nhưng chưa hoàn tất MFA, hệ thống có thể cấp full session chỉ vì đã rehash thành công không?

**Ghi nhớ:** fallback nhiều định dạng nên là **một bảng tương thích có giới hạn, không phải chuỗi “thử mọi cách”**. Chọn verifier theo metadata record đã được kiểm tra, dùng đúng salt/cost/encoding của từng thế hệ, chặn tham số không hợp lệ và lỗi hệ thống, chỉ rehash **từ mật khẩu đã xác minh** với salt CSPRNG mới, cập nhật bằng CAS để tránh race và downgrade. Lập kế hoạch verifier-first rollout, reset an toàn cho định dạng mơ hồ/quá yếu, quan sát migration và rút dần legacy. Những lớp này bổ sung cho **Argon2id/bcrypt/scrypt/PBKDF2** được cấu hình đúng, rate limiting, MFA/passkey và bảo vệ phiên/khôi phục trong toàn bộ vòng đời tài khoản.
