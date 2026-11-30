# Password hash record: cấu trúc và định dạng lưu trữ an toàn

## 1. Password hash record là gì?

**Password hash record** là bản ghi chứa đủ dữ liệu để hệ thống **xác minh** một mật khẩu được nhập sau này, mà không phải lưu mật khẩu ở dạng rõ hoặc dạng mã hóa có thể giải mã. Một record tốt không chỉ chứa dãy byte kết quả băm, mà còn mô tả chính xác **thuật toán, tham số chi phí, salt và phiên bản định dạng** cần thiết để lặp lại phép xác minh.

Bài **“Password hash record”** thuộc chương **Định dạng lưu trữ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Việc thiết kế record chính xác là điều kiện để các cơ chế đó **vẫn hoạt động sau nhiều năm và nhiều lần nâng cấp thuật toán**.

Sau bài này, bạn có thể:

- Liệt kê dữ liệu tối thiểu cần thiết trong một password hash record và phân biệt với các dữ liệu **không bao giờ được lưu**.
- Đọc định dạng **PHC string** của Argon2id và **Modular Crypt Format (MCF)** thường gặp ở bcrypt.
- Thiết kế định dạng có phiên bản cho scrypt/PBKDF2 khi thư viện chỉ trả về byte dẫn xuất.
- Xác minh mật khẩu với **salt và tham số của chính record đã lưu**, không dùng nhầm cấu hình hiện hành.
- Đặt giới hạn khi đọc record để tránh chi phí KDF tùy ý gây quá tải.
- Nâng cấp thuật toán hoặc work factor bằng rehash sau đăng nhập đúng và cập nhật dữ liệu có điều kiện.

## 2. Vì sao chỉ lưu một digest là chưa đủ?

Giả sử cơ sở dữ liệu lưu một giá trị:

```text
password_hash = "dãy hex bất kỳ"
```

Từ dãy hex đó không thể suy ra một cách đáng tin cậy liệu ứng dụng đã dùng SHA-256, PBKDF2-HMAC-SHA512, scrypt hay Argon2id; nếu dùng KDF còn cần biết salt, số vòng lặp, bộ nhớ và phiên bản. Hai kết quả cùng 32 byte **không có nghĩa được tạo bằng cùng thuật toán**.

Với password KDF, mô hình khái quát là:

```text
          password vừa nhập
                 |
                 v
      [Password KDF được chỉ định] <--- algorithm/version
                 ^                <--- cost parameters
                 |                <--- salt của record
                 |
          derived_hash mới
                 |
           verify/compare
                 |
        derived_hash đã lưu
```

Ở bước đăng ký, hệ thống **sinh salt ngẫu nhiên mới** và dùng cấu hình KDF được phê duyệt để tạo record. Ở bước đăng nhập, hệ thống **đọc record cũ**, kiểm tra format/giới hạn, rồi xác minh bằng salt và tham số trong record. Không tự sinh salt mới khi kiểm tra mật khẩu; nếu làm vậy digest sẽ thường khác dù người dùng nhập đúng.

Khi bảng dữ liệu bị đánh cắp, đối thủ có thể dùng chính record này để thử đoán mật khẩu **ngoại tuyến**. Vì vậy record phải được bảo vệ khỏi truy cập trái phép, nhưng bảo mật không thể dựa vào việc giấu tên thuật toán, salt hay tham số. Giá trị phòng vệ đến từ **mật khẩu khó đoán** và **password KDF có chi phí thích hợp**.

## 3. Những trường cấu thành record

| Trường / thành phần | Cần lưu? | Vai trò và lưu ý |
| --- | --- | --- |
| **Algorithm / variant** | **Có** | Ví dụ `argon2id`, `bcrypt`, `scrypt` hoặc `pbkdf2-hmac-sha512`; không suy từ độ dài digest. |
| **Algorithm version** | Khi thuật toán có phiên bản | Ví dụ `v=19` của Argon2; cho biết cách thuật toán đã xử lý dữ liệu. |
| **Cost parameters** | **Có** | Argon2id: `m,t,p`; bcrypt: `cost`; scrypt: `N,r,p`; PBKDF2: PRF và `iterations`. |
| **Salt** | **Có** | Byte ngẫu nhiên riêng cho mỗi bản hash, được lưu cùng record; không cần bí mật. |
| **Derived hash / tag** | **Có** | Giá trị dẫn xuất dùng để xác minh; không phải mật khẩu và không thể giải mã về mật khẩu gốc. |
| **Output length** | Khi không cố định bởi format | Ví dụ `dklen=32` của PBKDF2/scrypt; giúp diễn giải đúng byte kết quả. |
| **Record schema version** | Nên có khi dùng format riêng | Phân biệt các cách tuần tự hóa và quy tắc parse của ứng dụng. |
| **Pepper key ID** | Tùy thiết kế | Chỉ là định danh phiên bản khóa nếu dùng pepper; **không lưu chính pepper** trong record. |
| **Account ID / thời điểm thay đổi** | Tách ở metadata DB | Dùng để liên kết tài khoản, kiểm toán, quản lý cập nhật; không phải đầu vào thay thế salt. |

Các giá trị **không nên lưu trong password hash record**:

- Mật khẩu dạng rõ, gợi ý có thể khôi phục mật khẩu hoặc mật khẩu đã mã hóa đối xứng chỉ để đăng nhập.
- Khóa bí mật của dịch vụ, pepper hoặc nội dung bí mật của HSM.
- Dữ liệu phiên (session token, refresh token), mã OTP, câu hỏi khôi phục hoặc thông tin xác thực khác không thuộc record.
- Một bản mật khẩu “tạm” dùng để thực hiện rehash về sau.

**Thuật toán và tham số là metadata công khai về mặt mật mã**, nhưng cả record vẫn là **dữ liệu nhạy cảm về bảo mật**: người đọc được nó có thể tiến hành tấn công dò đoán ngoại tuyến. Vì vậy cần phân quyền chặt, kiểm soát backup và tránh xuất record ra log/telemetry.

## 4. Định dạng PHC string của Argon2id

Nhiều thư viện Argon2 lưu toàn bộ dữ liệu xác minh trong một chuỗi tự mô tả theo **PHC string format**:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<hash_b64>
```

Các đoạn `<...>` là ký hiệu giữ chỗ, **không phải chuỗi hash hợp lệ**.

| Thành phần | Diễn giải |
| --- | --- |
| `argon2id` | Biến thể Argon2 dùng cho password hashing. |
| `v=19` | Phiên bản Argon2 `0x13`, không phải số phiên bản schema DB. |
| `m=65536` | Tổng memory cost 65.536 KiB, tương đương 64 MiB. |
| `t=3` | Time cost / số lượt xử lý trong Argon2. |
| `p=1` | Mức song song của Argon2; không đồng nghĩa tổng bộ nhớ nhân `p`. |
| `<salt_b64>` | Salt đã mã hóa dạng text theo quy tắc Base64 của format. |
| `<hash_b64>` | Tag / derived hash đã mã hóa dạng text. |

Trong PHC Argon2id, salt và derived hash thường được mã hóa bằng **Base64 không đệm**. Salt 16 byte thường cho 22 ký tự Base64 không có dấu `=`; hash 32 byte thường cho 43 ký tự. Số ký tự Base64 **không phải** số byte của salt hay tag gốc.

Điểm cần phân biệt:

- **`m` là bộ nhớ lúc tính KDF**, không phải số byte cần lưu trong database.
- **Salt** thường công khai trong chính PHC string, không cần cột bí mật riêng.
- **Derived hash** có kích thước khác salt và không cho biết mật khẩu dài hay ngắn.
- **Phiên bản thuật toán** (như `v=19`) khác **phiên bản định dạng record của ứng dụng** nếu ứng dụng đóng gói PHC trong JSON.

Với Argon2id và thư viện cấp cao hỗ trợ định dạng này, cách đơn giản là **lưu nguyên chuỗi được trả về** và dùng `verify` của thư viện. Đừng tự cắt một đoạn chuỗi để chỉ lưu digest; làm vậy mất salt và tham số cần để xác minh.

## 5. Bcrypt MCF, scrypt và PBKDF2: không phải thuật toán nào cũng chung format

### 5.1. Bcrypt: cấu trúc MCF

Một chuỗi bcrypt thường có dạng:

```text
$2b$12$<53-ky-tu-ma-hoa-salt-va-hash>
```

Trong một dạng bcrypt thường gặp, chuỗi dài **60 ký tự ASCII**, bắt đầu bằng định danh thuật toán `2b`, sau đó là cost `12` và phần mã hóa salt + kết quả. Các định danh `2a`, `2b`, `2y` xuất hiện trong những hệ thống khác nhau và có lịch sử tương thích riêng; verifier phải hỗ trợ **đúng biến thể đã dùng**, không thay tiền tố tùy ý.

Bcrypt sử dụng cách mã hóa riêng tương tự Base64 chứ **không thể giả định** tương đương Base64 chuẩn của JSON hoặc PHC. Hãy lưu chuỗi bcrypt do thư viện tạo và gọi API `verify` tương ứng. Một số triển khai bcrypt chỉ xử lý **72 byte đầu** của mật khẩu; cần hiểu hành vi của thư viện đang dùng thay vì tự cắt dữ liệu gây mất thông tin.

### 5.2. scrypt: thông số cần lưu rõ ràng

Khi gọi một API scrypt mức thấp như `hashlib.scrypt`, ứng dụng thường nhận được **byte dẫn xuất**, không tự động nhận một record tự mô tả. Nếu phải thiết kế format riêng, cần lưu `N,r,p`, salt và độ dài đầu ra, ví dụ:

```json
{
  "schema": 1,
  "scheme": "scrypt",
  "n": 32768,
  "r": 8,
  "p": 1,
  "dklen": 32,
  "salt_b64": "<base64-salt>",
  "digest_b64": "<base64-derived-bytes>"
}
```

Đây là **format ứng dụng minh họa**, không phải một chuẩn tuần tự hóa scrypt phổ quát. Các trường trong dấu `<...>` là chỗ giữ chỗ. Nếu một thư viện cung cấp encoding đã được kiểm chứng, nên ưu tiên dùng format của thư viện để tránh tự xây parser/serializer.

### 5.3. PBKDF2: PRF và số vòng là metadata quan trọng

PBKDF2-HMAC-SHA256 và PBKDF2-HMAC-SHA512 có thể cùng trả về digest 32 byte; chúng **không tương đương**. Một record PBKDF2 cần nêu rõ PRF, số vòng lặp, salt và `dklen`:

```json
{
  "schema": 1,
  "scheme": "pbkdf2-hmac-sha512",
  "iterations": 350000,
  "dklen": 32,
  "salt_b64": "<base64-salt>",
  "digest_b64": "<base64-derived-bytes>"
}
```

Giá trị `350000` chỉ minh họa định dạng metadata, **không phải work factor khuyến nghị cố định**. Số vòng phù hợp cần được lựa chọn theo hướng dẫn hiện hành, yêu cầu môi trường và benchmark.

**Không so sánh những con số tham số giữa các thuật toán như thể cùng thang đo**: `Argon2id t=3`, `bcrypt cost=12`, `scrypt N=32768` và `PBKDF2 iterations=350000` điều khiển các loại chi phí khác nhau.

### 5.4. Bảng so sánh format lưu trữ

| Thuật toán | Format thường gặp | Những phần phải đọc khi verify |
| --- | --- | --- |
| **Argon2id** | PHC string có phiên bản, `m,t,p`, salt, tag. | Biến thể/version, tham số, salt, tag. |
| **bcrypt** | Chuỗi bcrypt MCF chứa tiền tố, cost, salt và hash. | Biến thể, cost, phần salt/hash đúng encoding. |
| **scrypt** | Format của thư viện hoặc schema ứng dụng rõ ràng. | `N,r,p`, salt, `dklen`, digest và schema version. |
| **PBKDF2-HMAC** | Format của thư viện hoặc schema ứng dụng rõ ràng. | PRF, iterations, salt, `dklen`, digest và schema version. |

Không nên định tuyến verifier **chỉ dựa vào độ dài chuỗi**. Ví dụ bcrypt thường có độ dài cố định, nhưng một chuỗi giả có cùng độ dài vẫn có thể không hợp lệ. Bộ parser phải kiểm tra đầy đủ prefix, giới hạn tham số và cú pháp trước khi gọi KDF.

## 6. Thiết kế cột cơ sở dữ liệu cho password hash record

Một thiết kế đơn giản với Argon2id là lưu **một chuỗi PHC duy nhất** trong cột đủ rộng. Ví dụ SQL mang tính minh họa theo cú pháp PostgreSQL:

```sql
CREATE TABLE account_credentials (
    user_id              UUID PRIMARY KEY,
    password_hash_record TEXT NOT NULL,
    record_revision      BIGINT NOT NULL DEFAULT 1,
    password_updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

- `password_hash_record` là **nguồn dữ liệu xác minh chính**. Với Argon2id, nó chứa trọn PHC string. Không cần tách `salt` sang cột riêng nếu không có nhu cầu cụ thể.
- `record_revision` dùng cho kiểm soát ghi đồng thời hoặc *optimistic locking* khi đổi mật khẩu/rehash.
- `password_updated_at` hỗ trợ nghiệp vụ quản trị và rà soát; **không phải salt** và không được ghép vào mật khẩu làm salt.
- Kiểu `TEXT` tránh việc cắt chuỗi PHC khi thay đổi độ dài salt hoặc digest; vẫn phải có giới hạn kích thước ở tầng ứng dụng.

Nếu phải dùng nhiều thuật toán, có thể lưu các record có nhãn định dạng nhận diện rõ ràng; ví dụ chuỗi PHC cho Argon2id và một JSON phiên bản hóa cho legacy scrypt/PBKDF2. Tuy nhiên, phải chỉ định **quy tắc điều phối verifier không nhập nhằng** và có giới hạn; không dùng JSON không có `schema`/ `scheme` hoặc các prefix tự chế dễ va chạm nhau.

Ở hệ thống thực tế, khóa ngoại, ràng buộc dữ liệu, kiểu định danh, kiểm toán và truy cập bảng cần đi theo thiết kế DB hiện có. Đừng buộc một bảng ứng dụng đã tồn tại phải dùng SQL trên nếu nền tảng không phải PostgreSQL.

### Record có cần cột `algorithm` riêng?

Không bắt buộc nếu format đã **tự mô tả đầy đủ** như PHC. Một cột chỉ mục `algorithm` có thể hữu ích cho thống kê/migration, nhưng nếu có thì cần đảm bảo nó **không mâu thuẫn** với dữ liệu ở `password_hash_record`. Verifier không được tin một giá trị cột do hệ thống khác đặt sai rồi dùng thuật toán yếu hơn để kiểm tra record.

## 7. Đọc record an toàn: parse trước khi chạy KDF

Password hash record là dữ liệu nhạy cảm nhưng vẫn phải được coi là **dữ liệu đầu vào cần kiểm tra**. Một bản ghi bị hỏng hoặc bị chỉnh sửa có thể mang thuật toán không hỗ trợ, salt lỗi, hash ngắn bất thường hoặc work factor cực lớn. Nếu chuyển nguyên tham số tùy ý vào KDF, ứng dụng có thể phải dùng rất nhiều CPU/RAM rồi rơi vào từ chối dịch vụ.

Những bước quan trọng:

1. **Giới hạn độ dài record** trước khi parse. Không chấp nhận một chuỗi dài hàng MB chỉ vì cột DB dùng `TEXT`.
2. **Nhận diện format và thuật toán đúng cách**, theo danh sách thuật toán còn được phép xác minh; không fallback sang SHA-256 hoặc một hash nhanh khi format không nhận diện được.
3. **Kiểm tra phiên bản và profile tham số**: thuật toán, `m,t,p`, `cost`, `N,r,p`, iterations, `dklen` phải thuộc miền được hỗ trợ.
4. **Kiểm tra salt và digest**: cách mã hóa, ký tự hợp lệ, độ dài đã giải mã và khả năng tương thích thư viện.
5. **Gọi verifier tin cậy**, cho nó đọc salt/params từ record khi format tự mô tả; hoặc truyền đúng dữ liệu đã parse khi API mức thấp được dùng.
6. **Từ chối an toàn** record không hợp lệ và giám sát lỗi nội bộ; không log mật khẩu, pepper hoặc toàn bộ record.

Lưu ý rằng `m,t,p` có thể thay đổi **hợp pháp** khi thư viện/nhóm hạ tầng nâng cấp. Vì vậy danh sách profile được phép phải hỗ trợ **những cấu hình cũ đã thực sự sử dụng**, không ép mọi bản ghi cũ phải giống cấu hình tạo hash mới.

### Ví dụ triển khai có giới hạn bằng `argon2-cffi`

Ví dụ sau minh họa cách chỉ chấp nhận **Argon2id v=19** với hai profile đã được phê duyệt, salt 16 byte và tag 32 byte. Các profile là **giá trị demo**, không phải khuyến nghị triển khai sản xuất. Trong ứng dụng thật, cần chọn dựa trên chuẩn, benchmark, lịch sử cấu hình và thử tải.

```python
import re
from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

CURRENT = (65536, 3, 1)  # m (KiB), t, p; demo
ALLOWED_PROFILES = {
    (32768, 2, 1),  # Ví dụ profile legacy
    CURRENT,
}

# Định dạng demo của riêng ứng dụng: salt 16 B -> 22 char;
# hash 32 B -> 43 char trong Base64 không đệm.
PHC_ARGON2ID = re.compile(
    r"\A\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,3}),"
    r"p=([0-9]{1,3})\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})\Z"
)

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=CURRENT[0],
    time_cost=CURRENT[1],
    parallelism=CURRENT[2],
    salt_len=16,
    hash_len=32,
)


def approved_argon2id_record(stored_hash: str) -> bool:
    if not isinstance(stored_hash, str) or len(stored_hash) > 256:
        return False
    match = PHC_ARGON2ID.fullmatch(stored_hash)
    if match is None:
        return False
    profile = tuple(int(x) for x in match.group(1, 2, 3))
    return profile in ALLOWED_PROFILES


def create_hash(password: str) -> str:
    # Thư viện tạo salt ngẫu nhiên mới trong mỗi lời gọi.
    return hasher.hash(password)


def verify_and_prepare_upgrade(password: str, stored_hash: str):
    if not approved_argon2id_record(stored_hash):
        return False, None
    try:
        # verify đọc đúng salt và profile đã nhúng trong stored_hash.
        hasher.verify(stored_hash, password)
        upgrade = hasher.check_needs_rehash(stored_hash)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False, None

    return True, hasher.hash(password) if upgrade else None
```

Đây là **ví dụ verifier giới hạn một tập record cụ thể**, không phải bộ parser PHC tổng quát. Regex có chủ ý chỉ nhận một thứ tự trường, một độ dài salt/tag và một phiên bản được ứng dụng demo hỗ trợ. Một PHC string hợp lệ do thư viện khác tạo có thể bị từ chối; nếu hệ thống cần nhiều biến thể hợp lệ, phải dùng parser đáng tin và danh sách profile đã phê duyệt tương ứng. Regex chỉ sàng lọc cú pháp, còn thư viện Argon2 vẫn cần kiểm tra nội dung thực sự hợp lệ.

Trong tầng ứng dụng, việc từ chối hash lỗi phải được ghi nhận như **lỗi bản ghi/bảo mật cần điều tra**, không đánh đồng hoàn toàn với việc người dùng nhập sai. Ví dụ không triển khai rate limit, kiểm tra trạng thái tài khoản, bảo vệ timing hoặc MFA; các chức năng đó phải tồn tại trong hệ thống đăng nhập hoàn chỉnh.

## 8. Vòng đời record: tạo, xác minh, thay mật khẩu và rehash

Một password hash record được **tạo mới** khi đăng ký, đổi mật khẩu, đặt lại mật khẩu hoặc nâng cấp hash sau khi xác minh đúng. Không nên lưu lại salt cũ chỉ vì account ID vẫn như trước.

| Sự kiện | Cách xử lý record |
| --- | --- |
| **Đăng ký** | Dùng thuật toán/cost hiện hành, sinh salt mới và lưu toàn bộ record. |
| **Đăng nhập** | Đọc record cũ; xác minh bằng chính thuật toán, salt và cost đã lưu. |
| **Đăng nhập đúng, hash lỗi thời** | Tạo record mới bằng salt mới và cấu hình hiện hành; ghi cập nhật có điều kiện. |
| **Đổi mật khẩu** | Sau khi hoàn tất bước xác thực/quy trình cho phép, băm mật khẩu mới với salt mới, cập nhật record. |
| **Đặt lại mật khẩu** | Băm mật khẩu mới và lưu record mới; xử lý phiên/công cụ khôi phục theo chính sách. |
| **Khôi phục backup** | Phải khôi phục **đúng cặp salt + hash + tham số**; không thay một trường riêng lẻ. |
| **Di chuyển từ KDF cũ** | Verify theo format/thuật toán cũ; nếu đúng thì băm **mật khẩu vừa nhập** bằng KDF mới. |

```mermaid
flowchart TD
    A["Nhận mật khẩu qua kênh an toàn"] --> B["Đọc password hash record"]
    B --> C["Kiểm tra format, thuật toán, cost có được hỗ trợ?"]
    C -- "Không" --> X["Từ chối an toàn và ghi lỗi nội bộ"]
    C -- "Có" --> D["Verify bằng salt/params cũ"]
    D --> E{"Mật khẩu đúng?"}
    E -- "Không" --> F["Từ chối và áp dụng bảo vệ đăng nhập"]
    E -- "Có" --> G{"Record cần nâng cấp?"}
    G -- "Có" --> H["Tạo record mới với salt và cost mới"]
    H --> I["Cập nhật có điều kiện theo record cũ"]
    I --> J["Tiếp tục trạng thái tài khoản và MFA"]
    G -- "Không" --> J
    J --> K["Chỉ cấp phiên khi mọi điều kiện được đáp ứng"]
```

### Vì sao nâng cấp hash cần mật khẩu gốc vừa nhập?

Từ một bản hash Argon2id hoặc PBKDF2 đã lưu, không thể tạo được hash tương đương của **chính mật khẩu gốc** dưới tham số hay thuật toán mới nếu không có mật khẩu. Không nên lấy chuỗi hash cũ làm mật khẩu đầu vào của thuật toán mới rồi coi đó là migration chuẩn.

Khi người dùng nhập đúng mật khẩu, hệ thống tạm thời có bí mật cần thiết để tính record mới. Lúc đó:

1. Verify hash cũ bằng cấu hình đã lưu.
2. Kiểm tra hash cần nâng cấp hay không (`check_needs_rehash` của Argon2 hoặc chính sách tương đương).
3. Băm mật khẩu vừa nhập bằng thuật toán/cost mới và **salt mới**.
4. Ghi thay thế **có điều kiện** để không ghi đè một thao tác đổi mật khẩu đồng thời.
5. Chỉ cấp phiên khi các điều kiện xác thực khác như MFA hoàn tất.

### Cập nhật có điều kiện: tránh ghi đè hash mới

Ví dụ SQL mang tính minh họa:

```sql
UPDATE account_credentials
SET
    password_hash_record = :new_record,
    record_revision = record_revision + 1,
    password_updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND record_revision = :old_revision
  AND password_hash_record = :old_record;
```

Ứng dụng cần kiểm tra số hàng bị cập nhật. Nếu là **0**, bản ghi đã thay đổi hoặc điều kiện không còn đúng; không được cưỡng bức ghi `new_record` đè lên mật khẩu mới. Sử dụng **tham số truy vấn được bind**, không ghép SQL chứa record hay mật khẩu. Khi dùng cột với collation đặc biệt hoặc format JSON, cần bảo đảm điều kiện so sánh record đúng tính chất byte/phiên bản mong muốn.

Việc lưu record mới cũng phải nhất quán với phần metadata khác trong giao dịch DB. Nếu có nhiều yếu tố xác thực, không được dùng việc rehash thành công làm dấu hiệu rằng tất cả bước xác thực đã được hoàn thành.

## 9. Thiết kế migration nhiều thuật toán

Trong hệ thống tồn tại lâu năm có thể có nhiều thế hệ record:

```text
Thế hệ cũ       PBKDF2-HMAC-SHA256 + salt + iterations cũ
Thế hệ kế tiếp  bcrypt MCF + cost khác
Hiện hành        Argon2id PHC + m/t/p hiện hành
```

Không chuyển đổi **vô điều kiện** toàn bộ record cũ bằng cách tính lại hash từ hash đã lưu. Thay vào đó, verifier chỉ chấp nhận những thuật toán legacy còn được cho phép, có cách phân biệt format rõ ràng:

```text
identify(record)
   |
   +-- Argon2id PHC --> kiểm tra params --> verify Argon2id
   |
   +-- bcrypt MCF  --> kiểm tra variant/cost --> verify bcrypt
   |
   +-- legacy JSON PBKDF2/scrypt --> kiểm tra schema/profile --> verify đúng KDF
   |
   +-- không biết/không hợp lệ --> từ chối, không fallback
```

Nếu mật khẩu nhập vào khớp record cũ, tạo **Argon2id PHC mới** theo cấu hình hiện hành. Giới hạn thời gian cho giai đoạn chấp nhận legacy, giám sát tỷ lệ record cũ và có quy trình đặt lại mật khẩu cho tài khoản không đăng nhập trong thời gian dài.

Đối với các bản ghi lịch sử, phải xử lý cả dữ liệu không chuẩn: salt từng được mã hóa khác cách, vòng lặp không được lưu, bcrypt có tiền tố đặc biệt, hoặc một phần hệ thống từng xử lý Unicode khác nhau. **Không đoán để verify hoặc âm thầm hạ cấp thuật toán**; cần xác minh từ cấu trúc hệ thống cũ đã được kiểm chứng và có kế hoạch khôi phục tài khoản.

### Đổi định dạng record khác với đổi thuật toán

- **Đổi định dạng**: chuyển metadata từ nhiều cột sang chuỗi tự mô tả trong khi vẫn giữ nguyên giá trị thuật toán/salt/hash. Có thể thực hiện nếu biết cách ánh xạ **chính xác**, không thay đổi kết quả kiểm tra.
- **Đổi KDF/cost**: cần tạo một derived hash mới; thông thường phải có mật khẩu gốc vừa được xác minh hoặc dùng quy trình đặt lại.

Việc đặt tên `v1`, `v2` cho schema của ứng dụng **không** có nghĩa thuật toán mật mã tự thay đổi phiên bản. Phải quản lý riêng hai khái niệm để tránh lỗi tương thích.

## 10. Pepper và các trường nhạy cảm nằm ngoài record

**Salt** và tham số work factor có thể nằm trong record. **Pepper** là bí mật bổ sung ở mức dịch vụ hoặc nhóm hệ thống và phải được bảo vệ ngoài database chứa password hash — ví dụ trong hệ thống quản lý khóa/HSM theo thiết kế được đánh giá.

| Thành phần | Được đặt trong record? | Mục đích |
| --- | --- | --- |
| Salt ngẫu nhiên của hash | **Có** | Làm các hash độc lập, cản tính sẵn kết quả dùng chung. |
| Algorithm/version/cost | **Có** | Cho phép xác minh chính xác và nâng cấp theo thời gian. |
| Derived hash | **Có** | Đối chiếu ứng viên mật khẩu. |
| Pepper bí mật | **Không** | Tạo thêm trở ngại nếu database hash bị lộ nhưng pepper vẫn an toàn. |
| Pepper key ID | Có thể, nếu thiết kế cần | Nhận diện phiên bản khóa khi xoay vòng, không tiết lộ giá trị khóa. |

Pepper không đơn giản là “salt được giấu kín”. Thiết kế có pepper phải cân nhắc cách dùng HMAC/khóa, phân tách bí mật, rotation và trường hợp mất khóa. **Không** ghi pepper vào cùng một JSON với salt/hash, bởi như vậy mất đi lợi thế khi chỉ database bị lộ.

## 11. Bảo mật lưu trữ và quan sát vận hành

Password hash record không phải mật khẩu dạng rõ, nhưng **không phải dữ liệu công khai cho mọi thành phần**. Những biện pháp cơ bản:

- Giới hạn quyền đọc/ghi bảng xác thực theo vai trò ứng dụng và tách biệt tài khoản dịch vụ.
- Bảo vệ bản sao lưu, export, snapshot, crash dump và kênh đồng bộ dữ liệu; kiểm soát quyền truy cập tương đương dữ liệu sản xuất.
- Không xuất toàn bộ record, salt/hash hoặc mật khẩu vào log, tracing, exception, analytics, email hay URL. Nếu cần thống kê, ghi tên thuật toán, nhóm cost và số lượng record mà không kèm dữ liệu xác thực.
- Có kiểm soát thay đổi schema/định dạng, migration có kiểm thử, backup và phương án rollback; tránh thay đổi metadata khiến account không thể đăng nhập.
- Xử lý record lỗi theo cơ chế **fail closed**, theo dõi cảnh báo nội bộ và dùng phản hồi người dùng chung để tránh lộ sự tồn tại tài khoản.
- Giới hạn số phép KDF chạy cùng lúc để tránh CPU/RAM bị chiếm hết bởi đăng nhập giả mạo; kết hợp rate limit, MFA và quản lý phiên an toàn.

**Mã hóa ổ đĩa / mã hóa database at rest** có thể bổ sung bảo vệ trước một số tình huống lộ thiết bị hoặc bản sao, nhưng không thay thế việc dùng password KDF. Nếu đối thủ lấy được bản record đã giải mã, họ vẫn có thể thử đoán mật khẩu ngoại tuyến.

## 12. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Chỉ lưu digest, không lưu salt hoặc cost. | Khó hoặc không thể verify khi thay đổi tham số. | Lưu record đủ thuật toán, phiên bản, tham số, salt và tag. |
| Giả định chuỗi 64 ký tự hex luôn là SHA-256. | Có thể định tuyến sai thuật toán hoặc bỏ qua metadata. | Dùng format tự mô tả/nhãn scheme rõ ràng. |
| Lấy salt mới ở endpoint đăng nhập rồi so chuỗi mới với record cũ. | Mật khẩu đúng cũng thường không khớp. | Verify với salt đã lưu. |
| Cắt ngắn PHC string để vừa cột `VARCHAR(60)`. | Mất tag hoặc metadata, làm record không hợp lệ. | Thiết kế cột đủ rộng, có kiểm tra chiều dài hợp lệ ở tầng ứng dụng. |
| Đổi `m,t,p` hay iterations bằng cách sửa văn bản record. | Digest cũ không tương ứng với tham số mới; verify sai. | Rehash khi biết mật khẩu đúng, dùng salt mới. |
| Nhận cost tùy ý từ record mà không giới hạn. | Có thể gây quá tải CPU/RAM và DoS. | Danh sách profile được cho phép, giới hạn tài nguyên và kiểm soát đồng thời. |
| Cho parser fallback sang MD5/SHA-1 nếu không nhận diện được record. | Tạo đường hạ cấp nguy hiểm và khó kiểm soát. | Từ chối format không hỗ trợ; chỉ cho phép migration đã phê duyệt. |
| Lưu pepper chung với record. | Khi DB lộ, pepper cũng lộ và mất tác dụng bổ sung. | Quản lý pepper tách rời trong hệ thống bí mật. |
| Ghi hash đầy đủ vào log để debug đăng nhập. | Làm tăng bề mặt rò rỉ dữ liệu có thể dùng dò đoán ngoại tuyến. | Log metadata/ID sự kiện đã giới hạn, không log record. |
| Rehash rồi ghi đè record bất kể trạng thái hiện tại. | Có thể ghi đè mật khẩu mới trong race condition. | Cập nhật có điều kiện với revision/old hash. |
| Dùng cùng một format tùy tiện cho bcrypt và Argon2id. | Mất thông tin biến thể, salt encoding và thông số khác nhau. | Tôn trọng encoding của thư viện và các schema rõ ràng. |

## 13. Tình huống thực hành

**Tình huống A — Hash đã lưu bỗng ngắn hơn.** Bảng được đổi từ cột `TEXT` sang `VARCHAR(60)` do đội phát triển nghĩ mọi password hash có độ dài như bcrypt.

*Phân tích:* PHC Argon2id thường dài hơn và có thể thay đổi kích thước khi thông số hoặc độ dài salt/tag thay đổi. Cần kiểm tra lại kiểu cột, bảo toàn chuỗi hoàn chỉnh, kiểm soát lỗi ghi/truncation và thử đăng nhập bằng các record mẫu từ nhiều thế hệ.

**Tình huống B — Không đăng nhập được sau khi tăng cost Argon2id.** Mã xác minh dùng `hash(password)` với cấu hình mới rồi so chuỗi với hash đã lưu.

*Phân tích:* Hàm `hash` tạo salt mới, cost mới và chuỗi mới, nên không thể dùng cách so chuỗi. Phải gọi `verify(old_record, password)` để xác minh theo salt và cost cũ, sau đó `check_needs_rehash` và ghi record mới có điều kiện.

**Tình huống C — Đội di chuyển PBKDF2 sang Argon2id.** Họ định duyệt mọi record rồi lấy `PBKDF2_digest` làm “password” cho Argon2id để không cần chờ người dùng đăng nhập.

*Phân tích:* Cách này không tạo Argon2id hash của mật khẩu gốc, thay đổi ngữ nghĩa xác minh và có thể giữ những điểm yếu khác. Phải verify mật khẩu thật bằng PBKDF2 đúng metadata cũ rồi mới tạo Argon2id hash. Với tài khoản lâu không đăng nhập, có thể cần quy trình đặt lại mật khẩu.

**Tình huống D — Tấn công làm tài khoản chờ rất lâu.** Một bản record Argon2id bị sửa thành giá trị `m` cực lớn; ứng dụng chuyển thẳng chuỗi vào verifier.

*Phân tích:* Record phải được kiểm tra trước khi cấp phát tài nguyên. Giới hạn format, phiên bản và bộ tham số đã phê duyệt, đồng thời dùng kiểm soát KDF đồng thời, rate limit và giám sát bộ nhớ/CPU. Lỗi cấu hình cần được ghi nhận nội bộ nhưng không tiết lộ record hoặc thông số nhạy cảm trong phản hồi.

### Checklist thiết kế password hash record

- [ ] Mỗi record chứa đủ thuật toán, phiên bản (nếu có), cost, salt và derived hash.
- [ ] Dùng PHC string cho Argon2id và encoding chuẩn của thư viện cho bcrypt khi có thể.
- [ ] Nếu tự đóng gói scrypt/PBKDF2, có schema/version, PRF hoặc tham số tương ứng, `dklen`, encoding rõ ràng.
- [ ] Sinh salt bằng CSPRNG cho mỗi record mới; verify bằng salt **đã lưu**.
- [ ] Không lưu mật khẩu dạng rõ, mã hóa hai chiều chỉ để login, hoặc pepper trong record.
- [ ] Parser có giới hạn kích thước, giới hạn cost và danh sách các thuật toán/profile hợp lệ.
- [ ] Không fallback sang hash yếu hoặc tự suy thuật toán từ độ dài digest.
- [ ] Cột DB và serializer bảo toàn đầy đủ chuỗi; có kiểm thử format của nhiều thế hệ.
- [ ] Rehash sau khi mật khẩu được xác minh đúng, tạo salt mới và cập nhật có điều kiện.
- [ ] Giám sát lỗi record mà không log mật khẩu, salt/hash đầy đủ hay bí mật của dịch vụ.
- [ ] Bảo vệ DB/backup, kết hợp rate limit, MFA và quản lý phiên.
- [ ] Đánh giá lại cấu hình KDF và lộ trình loại bỏ format/thuật toán legacy theo thời gian.

## 14. Kết luận

**Password hash record** không đơn thuần là “cột chứa dãy ký tự hash”. Đó là một **gói thông tin xác minh có phiên bản**, cho phép hệ thống tái hiện đúng phép tính mật mã: thuật toán, tham số, salt và kết quả dẫn xuất. Với Argon2id và bcrypt, thư viện thường cung cấp chuỗi hash tự mô tả; với scrypt và PBKDF2, ứng dụng có thể cần lưu các trường bổ sung theo một format rõ ràng.

Record được thiết kế đúng cho phép xác minh mật khẩu cũ, tăng work factor và di chuyển sang thuật toán mới mà không phá đăng nhập. Nó phải được parse có giới hạn, lưu nguyên vẹn, bảo vệ khỏi rò rỉ và cập nhật an toàn. **Salt riêng, password KDF phù hợp, mật khẩu khó đoán, MFA và bảo vệ luồng đăng nhập** vẫn là những lớp phòng vệ song hành, không thể thay thế lẫn nhau.

### Tài liệu tham khảo

- RFC 9106, [Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106) — tham số và phiên bản Argon2, yêu cầu salt.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — định dạng/hash, salt, work factor, nâng cấp thuật toán.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.hash`, `verify` và `check_needs_rehash`.
- RFC 7914, [The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — các tham số scrypt `N,r,p`.
- RFC 8018, [PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2, PRF, salt và iteration count.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — lưu trữ và xác minh bí mật xác thực.
