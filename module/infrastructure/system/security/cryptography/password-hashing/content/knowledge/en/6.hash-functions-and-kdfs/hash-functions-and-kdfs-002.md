# Key derivation function

Một ứng dụng muốn xác minh mật khẩu đăng nhập, một công cụ sao lưu muốn tạo khóa mã hóa từ cụm mật khẩu, và một giao thức bảo mật muốn tạo các khóa riêng cho mã hóa và xác thực từ cùng một bí mật ban đầu. Cả ba đều liên quan đến **key derivation function (KDF)**, nhưng không thể dùng cùng một thuật toán và cấu hình mà không xem xét **nguồn đầu vào** và **mục đích đầu ra**.

Bài học nằm trong chương **Hash function và KDF** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm module là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành salt, chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Từ nền tảng đó, bài này giải thích KDF là gì, khi nào phải dùng **password-based KDF**, khi nào dùng **HKDF** và cách bảo vệ khóa được dẫn xuất.

## 1. KDF giải quyết vấn đề gì?

**KDF** là hàm hoặc quy trình mật mã dùng một **bí mật đầu vào** (*input keying material*, IKM) và các tham số liên quan để tạo ra một hoặc nhiều **khóa đầu ra** phù hợp cho mục đích sử dụng. Cùng đầu vào và tham số, KDF chuẩn thường cho cùng kết quả; nhờ tính xác định đó, hệ thống có thể tái tạo khóa khi cần mà không phải lưu khóa dẫn xuất ở dạng rõ.

Tuy nhiên, “KDF” là tên gọi của một **nhóm bài toán**. Hai tình huống quan trọng nhất là:

1. **Đầu vào là mật khẩu do con người chọn.** Mật khẩu có thể có entropy thấp và dễ bị đoán. Cần một **password-based KDF** hoặc password hasher với chi phí tính toán đủ cao, chẳng hạn Argon2id, scrypt hoặc PBKDF2.
2. **Đầu vào là khóa/bí mật mật mã có entropy cao.** Ví dụ một bí mật chung từ trao đổi khóa. Hệ thống cần trích xuất và dẫn xuất các khóa con có mục đích tách biệt. **HKDF** là công cụ điển hình; nó được thiết kế cho bài toán khác với kéo giãn mật khẩu yếu.

Một KDF không tự biến đầu vào dễ đoán thành bí mật có entropy thực sự cao. Ví dụ, tạo ra 32 byte từ mật khẩu `123456` không làm mật khẩu gốc trở thành bí mật 256 bit: đối tượng tấn công vẫn có thể thử các ứng viên, dẫn xuất khóa tương ứng và kiểm tra kết quả nếu nắm được dữ liệu phù hợp.

### “Hash” và “KDF” không phải hai tên của cùng một thao tác

| Cơ chế | Mục đích thông thường | Đặc điểm đáng chú ý |
| --- | --- | --- |
| **Hash mật mã nhanh** (SHA-256, SHA-512) | Tạo digest để kiểm tra toàn vẹn, làm thành phần của các cấu trúc mật mã khác | Được thiết kế để tính nhanh; không phù hợp để lưu mật khẩu bằng `SHA-256(password)` |
| **Password hasher** (ví dụ Argon2id với định dạng verifier) | Lưu giá trị xác minh mật khẩu mà không lưu bản rõ | Kết hợp salt, tham số chi phí và đầu ra hash; thường trả chuỗi tự mô tả để kiểm tra lúc đăng nhập |
| **Password-based KDF** (Argon2id dạng xuất byte, scrypt, PBKDF2) | Dẫn xuất khóa từ mật khẩu, làm mỗi lần đoán thử trở nên tốn kém | Nhận mật khẩu, salt, chi phí và độ dài khóa; có thể dùng để tạo khóa mã hóa |
| **HKDF** | Dẫn xuất các khóa con theo mục đích từ IKM thích hợp, thường có entropy cao | Dùng HMAC với bước *extract* và *expand*; không thay thế password-based KDF |
| **Mã hóa xác thực** (ví dụ AES-GCM) | Bảo mật và kiểm tra tính toàn vẹn dữ liệu với khóa đã có | Cần khóa thích hợp, nonce đúng quy tắc; bản thân nó không kéo giãn mật khẩu |

**Phân biệt cách gọi:** Argon2id có thể dùng để tạo password verifier, đồng thời có thể dùng như KDF xuất các byte khóa. Trong khi đó, **bcrypt** thông thường là cơ chế password hashing; không nên tự lấy chuỗi bcrypt (chứa salt, cost, hash) làm khóa AES. Một số hệ sinh thái có `bcrypt_pbkdf` riêng, nhưng đó là giao diện khác với cách dùng `bcrypt.hash(password)` để xác minh đăng nhập.

## 2. Hai luồng dẫn xuất khóa khác nhau

```mermaid
flowchart TD
    A[Bí mật đầu vào] --> B{Bản chất đầu vào?}
    B -->|Mật khẩu người dùng, dễ đoán| C[Password-based KDF: Argon2id / scrypt / PBKDF2]
    C --> D[Khóa dẫn xuất hoặc password verifier]
    B -->|IKM có entropy cao| E[HKDF Extract + Expand]
    E --> F[Khóa con tách theo ứng dụng và ngữ cảnh]
    D --> G[Ứng dụng: mã hóa hoặc xác minh]
    F --> H[Ứng dụng: mã hóa / MAC / giao thức]
```

Để quyết định đúng, hãy đặt ba câu hỏi trước khi chọn thư viện:

- **Đầu vào có thể đoán bằng từ điển không?** Nếu có, cần password hashing hoặc password-based KDF có cost thích hợp; HKDF đơn lẻ không đủ.
- **Đầu ra được dùng để làm gì?** Lưu verifier để đăng nhập khác với lấy một khóa raw 256 bit cho AES-256-GCM.
- **Sau này cần tái tạo, thay đổi hay thu hồi khóa ra sao?** Salt, phiên bản thuật toán, tham số, cách mã hóa mật khẩu và định danh mục đích phải được quản lý nhất quán.

## 3. Cấu trúc của password-based KDF

Một password-based KDF có thể biểu diễn ở mức khái niệm:

```text
derived_key = KDF(
    password_bytes,
    salt,
    cost_parameters,
    output_length,
    algorithm_version
)
```

Trong đó:

| Đầu vào/thuộc tính | Vai trò | Cần lưu hoặc bảo vệ thế nào? |
| --- | --- | --- |
| **Password bytes** | Bí mật ban đầu; thường là UTF-8 của mật khẩu người dùng | Không ghi vào DB, log, URL hoặc telemetry; xử lý tạm thời |
| **Salt** | Giá trị ngẫu nhiên riêng cho mỗi lần dẫn xuất/ngữ cảnh, làm các kết quả giống mật khẩu khác nhau | **Không cần bí mật**; lưu cùng metadata và sinh bằng CSPRNG |
| **Cost parameters** | Chi phí CPU/thời gian, bộ nhớ, độ song song hoặc số vòng lặp | Không bí mật; phải lưu để tái tạo và điều chỉnh về sau |
| **Output length** | Số byte khóa cần cho mục đích sử dụng, ví dụ 32 byte cho khóa AES-256 | Theo yêu cầu thuật toán tiêu thụ khóa |
| **Algorithm/version** | Cách tính và phiên bản tương thích khi tái tạo khóa | Ghi rõ; không suy đoán từ độ dài hoặc mẫu đầu ra |
| **Derived key** | Khóa được tạo từ mật khẩu và các tham số trên | **Bí mật**, không log và không lưu rõ cạnh dữ liệu đã mã hóa |

Nếu salt và tham số giữ nguyên, cùng mật khẩu và cùng phiên bản thuật toán sẽ tái tạo **cùng khóa**. Đổi salt, tham số hoặc mật khẩu thường làm đầu ra thay đổi. Đối với dữ liệu đã mã hóa bằng khóa cũ, điều đó có nghĩa hệ thống phải có chiến lược **giải mã bằng khóa cũ rồi mã hóa lại hoặc bọc lại khóa dữ liệu** khi cần đổi mật khẩu/cấu hình, chứ không thể chỉ cập nhật một trường metadata.

### Salt phải ngẫu nhiên và riêng theo ngữ cảnh

Với một ứng dụng mới, salt ngẫu nhiên dài chẳng hạn **16 byte (128 bit)** là cách bố trí thực tế thường gặp; để thư viện uy tín sinh salt khi thư viện hỗ trợ. Hai người chọn cùng mật khẩu nhưng có salt riêng sẽ nhận đầu ra khác nhau. Salt làm giảm hiệu quả bảng dò tính sẵn và việc tận dụng một kết quả cho nhiều bản ghi.

Salt **không làm mật khẩu khó đoán hơn về bản chất**. Khi kẻ tấn công lấy được bản ghi, họ thường biết cả salt và tham số, vì chúng cần thiết để xác minh. Nếu mật khẩu yếu, kẻ tấn công vẫn có thể thử đoán offline, nhưng phải tính theo các salt và cost tương ứng.

Không dùng email, username, thời gian hiện tại dễ đoán hoặc một hằng số chung cho mọi tài khoản làm “salt ngẫu nhiên”. Một hệ thống mã hóa tệp có thể dùng salt khác cho từng tệp hoặc lần tạo khóa; khi đó phải lưu salt cùng tệp để tái tạo khóa về sau.

### Cost là tham số an ninh và vận hành

Cost lớn hơn thường khiến **mỗi ứng viên mật khẩu** tốn nhiều tài nguyên hơn. Nó cũng khiến lần đăng nhập, mở tệp hay đặt lại mật khẩu hợp lệ chậm và tiêu thụ bộ nhớ hơn.

- **Argon2id:** có tham số bộ nhớ, số lượt xử lý và độ song song.
- **scrypt:** có các tham số điều chỉnh chi phí bộ nhớ và tính toán, thường ký hiệu `N`, `r`, `p`.
- **PBKDF2:** số vòng lặp của một PRF như HMAC-SHA-256 là tham số quan trọng; chủ yếu nâng chi phí tính toán.
- **bcrypt:** có cost factor dạng lũy thừa hai cho password hashing; cần hiểu giới hạn đầu vào thường **72 byte**, tùy thư viện.

Không có một bộ tham số “tốt nhất” bất biến cho mọi máy chủ. Cần đo trên hạ tầng thực tế, xem xét lượng đăng nhập đồng thời, rủi ro từ chối dịch vụ, giới hạn bộ nhớ container, độ trễ chấp nhận được và khả năng nâng cấp về sau. Không đưa các tham số từ một ví dụ học tập vào production mà chưa benchmark.

## 4. Các KDF và thuật toán password hashing thường gặp

| Thuật toán | Có dùng trực tiếp cho mật khẩu không? | Cơ chế làm chậm / tách khóa | Tình huống phù hợp |
| --- | --- | --- | --- |
| **Argon2id** | Có | Kết hợp sử dụng bộ nhớ và tính toán; có cấu hình thời gian, bộ nhớ, song song | Thường ưu tiên cho password verifier và dẫn xuất khóa từ mật khẩu ở hệ thống mới khi được hỗ trợ |
| **scrypt** | Có | Yêu cầu bộ nhớ và tính toán theo tham số | KDF từ mật khẩu khi chưa dùng được Argon2id hoặc hệ sinh thái đã hỗ trợ tốt scrypt |
| **PBKDF2-HMAC-SHA-256** | Có | Lặp PRF nhiều lần, chi phí chủ yếu là tính toán | Tương thích, triển khai lâu năm hoặc có yêu cầu chuẩn hóa/tuân thủ |
| **bcrypt** | Có, chủ yếu cho password hashing | Cost factor và salt; có giới hạn byte đầu vào | Xác minh mật khẩu trong hệ thống sử dụng bcrypt; không lấy chuỗi hash làm khóa mã hóa |
| **HKDF-SHA-256** | **Không nên dùng đơn lẻ để kéo giãn mật khẩu yếu** | Trích xuất và mở rộng từ IKM bằng HMAC; dùng `info` tách ngữ cảnh | Dẫn xuất khóa con từ bí mật có entropy cao hoặc từ vật liệu khóa phù hợp |
| **SHA-256(password)** | **Không** | Rất nhanh, không có salt hay work factor nếu dùng trực tiếp | Không phải cách lưu mật khẩu hay KDF chống dò đoán offline |

Một vài lưu ý triển khai:

**Argon2id** là biến thể kết hợp đặc điểm của Argon2i và Argon2d nhằm cân bằng phòng vệ với các kiểu tấn công liên quan đến truy cập bộ nhớ và phần cứng song song. Không nên tự triển khai lõi Argon2 hoặc tự chọn một “biến thể tương đương”; hãy dùng thư viện được duy trì và giao diện phù hợp cho password hashing hay raw key derivation.

**scrypt** có mục tiêu làm quá trình thử đoán trở nên tốn tài nguyên bộ nhớ; nếu cấu hình quá thấp, lợi thế phòng vệ giảm. Các tham số `N`, `r`, `p` có ý nghĩa riêng, không thể so trực tiếp bằng số vòng lặp PBKDF2.

**PBKDF2** dựa trên PRF, thường dùng HMAC. Nó là lựa chọn được tiêu chuẩn hóa và triển khai rộng; tuy nhiên chi phí tính toán đơn thuần có thể đem lại lợi thế cho phần cứng chuyên dụng hơn so với một KDF thiết kế sử dụng nhiều bộ nhớ, tùy cấu hình và bối cảnh.

**bcrypt** vẫn có giá trị trong những hệ thống xác thực hiện hữu khi được cấu hình phù hợp. Nhưng chuỗi verifier bcrypt không phải API chung để sinh khóa AES. Với mật khẩu dài hoặc Unicode, cần xác định rõ cách chuyển sang byte và giới hạn đầu vào của thư viện; tuyệt đối tránh cắt bớt mật khẩu một cách im lặng.

## 5. HKDF: dẫn xuất khóa con từ bí mật có entropy cao

**HKDF** (HMAC-based Extract-and-Expand Key Derivation Function, RFC 5869) tổ chức dẫn xuất thành hai giai đoạn:

1. **Extract:** lấy IKM và salt tùy chọn để tạo một *pseudorandom key* (PRK).
2. **Expand:** dùng PRK, số byte đầu ra và trường `info` để sinh vật liệu khóa cần thiết.

```text
PRK       = HKDF-Extract(salt, IKM)
key_enc   = HKDF-Expand(PRK, info="my-app/v1/encryption", L=32)
key_mac   = HKDF-Expand(PRK, info="my-app/v1/authentication", L=32)
```

`info` đóng vai trò **phân tách miền sử dụng** (*domain separation*). Cùng một bí mật gốc có thể dẫn xuất các khóa khác nhau cho mục đích khác nhau bằng các nhãn không nhập nhằng, có phiên bản và ngữ cảnh rõ ràng. Không nên tái dùng cùng một khóa một cách tùy tiện cho mã hóa, HMAC, ký token và những thành phần độc lập.

**HKDF không phải password hasher.** Nó được tối ưu cho trường hợp IKM đã có entropy thích hợp, không có work factor được thiết kế để cản trở việc thử hàng loạt mật khẩu yếu. Nếu lấy trực tiếp `HKDF(password)` rồi lưu một verifier hoặc dùng để mã hóa dữ liệu, một kẻ tấn công có bản ghi có thể thử đoán nhanh. Với đầu vào là mật khẩu, hãy dùng Argon2id, scrypt hoặc PBKDF2 phù hợp **trước**; nếu cần nhiều khóa con, có thể kết hợp với HKDF trên vật liệu khóa đã dẫn xuất, với đánh giá kiến trúc và quản lý khóa rõ ràng.

Lưu ý rằng HKDF cũng **không tự tạo entropy mới** từ mật khẩu yếu sau khi qua một password KDF. Việc kết hợp HKDF giúp tách mục đích sử dụng khóa; mức chống đoán mật khẩu vẫn chủ yếu phụ thuộc vào mật khẩu ban đầu và chi phí của password KDF.

## 6. Password KDF và password verifier: cùng họ công cụ, hai mục đích

Trong xác thực đăng nhập, thông thường ta chỉ cần trả lời **“Mật khẩu vừa nhập có đúng không?”**. Thư viện password hashing có thể tạo verifier tự mô tả, ví dụ:

```text
$argon2id$v=19$m=<memory>,t=<iterations>,p=<parallelism>$<salt>$<hash>
```

Chuỗi minh họa chứa tên thuật toán, phiên bản, tham số, salt và hash. Đây **không phải mật khẩu có thể giải mã**. Luồng điển hình:

```mermaid
flowchart LR
    P[Mật khẩu người dùng nhập] --> H[Password hasher]
    H --> V[Verifier: thuật toán + cost + salt + hash]
    V --> DB[(Cơ sở dữ liệu)]
    IN[Mật khẩu ở lần đăng nhập sau] --> VERIFY[API verify]
    DB --> VERIFY
    VERIFY --> RESULT{Hợp lệ?}
    RESULT -->|Có| LOGIN[Xác lập phiên an toàn]
    RESULT -->|Không| DENY[Từ chối với lỗi chung]
```

Đối với ứng dụng đăng nhập, ưu tiên API cấp cao kiểu `hash(password)`, `verify(verifier, password)` và `needsRehash(verifier)`. Chúng giúp quản lý salt, định dạng, tham số và nâng cấp. Không tự so sánh chuỗi digest theo cách dễ tạo lỗi hoặc tự xây một giao thức xác thực khi thư viện đã cung cấp API phù hợp.

Ngược lại, một công cụ **mã hóa tệp bằng mật khẩu** cần **byte khóa bí mật** để dùng cho thuật toán mã hóa xác thực như AES-GCM. Khi đó ta dùng API password KDF tạo vật liệu khóa có độ dài yêu cầu, nhưng phải bảo vệ khóa tạm thời trong bộ nhớ, xử lý nonce và lưu metadata đủ để mở lại tệp.

| Yêu cầu | Nên dùng | Cần lưu |
| --- | --- | --- |
| Xác minh mật khẩu đăng nhập | Password hasher như Argon2id dạng verifier | Verifier có salt, cost, version; **không lưu mật khẩu rõ** |
| Tạo khóa mã hóa từ mật khẩu mở tệp | Password KDF sinh raw key, sau đó AEAD | Tên/phiên bản KDF, salt, cost, thông số AEAD, nonce, ciphertext và tag |
| Sinh khóa con cho nhiều chức năng từ một bí mật khóa | HKDF với `info` theo từng mục đích | Context/phiên bản cần cho việc dẫn xuất, không lưu lộ bí mật gốc |

Đặc biệt, việc mã hóa dữ liệu bằng khóa dẫn xuất từ mật khẩu tạo ra một **mục tiêu thử đoán ngoại tuyến**: ai có ciphertext và thông số liên quan có thể thử một mật khẩu rồi kiểm tra thành công bằng tag xác thực. Salt và KDF chậm giúp giảm tốc độ, nhưng không khiến mật khẩu yếu trở nên an toàn tuyệt đối.

## 7. Ví dụ thực hành: dẫn xuất khóa bằng Argon2id để mã hóa

Ví dụ Python sau minh họa từng bước: sinh salt ngẫu nhiên, dùng Argon2id tạo khóa 32 byte, dùng **AES-256-GCM** mã hóa nội dung và lưu metadata để tái tạo khóa. Ví dụ dùng các thư viện `argon2-cffi` và `cryptography`; chỉ để học nguyên lý, chưa phải định dạng tệp production hoặc hệ thống quản lý khóa hoàn chỉnh.

```python
import json
import secrets

from argon2.low_level import Type, hash_secret_raw
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# Đơn vị memory_cost của argon2-cffi là KiB: 65.536 KiB = 64 MiB.
# Đây là cấu hình minh họa; cần benchmark trước khi triển khai thực tế.
PARAMS = {"time_cost": 3, "memory_cost": 65536, "parallelism": 1}


def derive_key(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        secret=password.encode("utf-8"),
        salt=salt,
        time_cost=PARAMS["time_cost"],
        memory_cost=PARAMS["memory_cost"],
        parallelism=PARAMS["parallelism"],
        hash_len=32,
        type=Type.ID,  # Argon2id
        version=19,     # Cố định phiên bản thuật toán
    )


def header_bytes(header: dict) -> bytes:
    # Biểu diễn nhất quán để AES-GCM xác thực cả metadata.
    return json.dumps(
        header, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def encrypt_note(password: str, plaintext: bytes) -> dict:
    salt = secrets.token_bytes(16)
    nonce = secrets.token_bytes(12)
    header = {
        "format": 1,
        "kdf": "argon2id",
        "argon2_version": 19,
        "params": PARAMS.copy(),
        "cipher": "AES-256-GCM",
        "salt": salt.hex(),
        "nonce": nonce.hex(),
    }

    key = derive_key(password, salt)
    ciphertext_with_tag = AESGCM(key).encrypt(
        nonce, plaintext, header_bytes(header)
    )
    return {**header, "ciphertext": ciphertext_with_tag.hex()}


def decrypt_note(password: str, record: dict) -> bytes:
    fields = ("format", "kdf", "argon2_version", "params", "cipher", "salt", "nonce")
    header = {name: record[name] for name in fields}
    # Chỉ chấp nhận phiên bản và chi phí đã được ứng dụng đánh giá.
    # Triển khai thật cần bộ phân tích phiên bản có giới hạn tài nguyên.
    if (header["format"] != 1 or header["kdf"] != "argon2id"
            or header["argon2_version"] != 19
            or header["cipher"] != "AES-256-GCM"
            or header["params"] != PARAMS):
        raise ValueError("Unsupported encryption format or KDF params")

    salt = bytes.fromhex(header["salt"])
    nonce = bytes.fromhex(header["nonce"])
    if len(salt) != 16 or len(nonce) != 12:
        raise ValueError("Invalid salt or nonce length")

    key = derive_key(password, salt)
    return AESGCM(key).decrypt(
        nonce, bytes.fromhex(record["ciphertext"]), header_bytes(header)
    )
```

Với cùng mật khẩu, salt và cấu hình, hàm `derive_key` tạo lại đúng 32 byte khóa để giải mã. Mỗi lần tạo bản ghi mới sử dụng salt và nonce mới; mã hóa bằng AEAD giúp phát hiện ciphertext hoặc header bị thay đổi. Nếu nhập sai mật khẩu hoặc dữ liệu bị sửa, giải mã AES-GCM sẽ không xác thực được tag (thường ném ngoại lệ như `InvalidTag`). Ứng dụng nên xử lý lỗi phù hợp mà không tiết lộ chi tiết nhạy cảm.

Ví dụ cố định `PARAMS` cho **format 1** nên chỉ đọc được những bản ghi cùng cấu hình. Muốn hỗ trợ nhiều phiên bản, cần nhánh giải mã rõ ràng theo metadata với **giới hạn tham số hợp lệ**, sau đó có thể giải mã bằng cấu hình cũ và mã hóa lại bằng cấu hình mới. Không tùy ý đưa các tham số từ tệp chưa tin cậy vào hàm KDF: giá trị bộ nhớ quá lớn có thể làm ứng dụng cạn tài nguyên. Hệ thống production còn cần giới hạn kích thước dữ liệu, quản lý lỗi, lưu tệp an toàn, quản lý phiên bản và quy trình xoay khóa.

**Không đưa đoạn mã lên máy chủ đăng nhập để thay password hasher cấp cao.** Trường hợp xác minh đăng nhập cần verifier; trường hợp này cần khóa mã hóa, và hai vòng đời không giống nhau.

### Khi người dùng đổi mật khẩu thì sao?

Giả sử một tệp được mã hóa bằng `key_old = Argon2id(password_old, salt_old, params_old)`. Sau khi người dùng đổi sang mật khẩu mới, không thể chỉ viết đè `password_hash` của tài khoản hoặc thay chuỗi salt trong header tệp rồi kỳ vọng tệp tự giải mã bằng mật khẩu mới.

Có hai hướng thiết kế:

1. **Mã hóa lại:** khi còn truy cập được mật khẩu/khóa cũ, giải mã tệp rồi mã hóa lại bằng khóa dẫn xuất từ mật khẩu mới, salt mới và cấu hình mới.
2. **Envelope encryption:** sinh **data encryption key (DEK)** ngẫu nhiên để mã hóa dữ liệu; dùng khóa dẫn xuất từ mật khẩu làm **key-encryption key (KEK)** để bọc DEK. Khi đổi mật khẩu, nếu đã giải bọc được DEK bằng KEK cũ, có thể bọc lại DEK bằng KEK mới mà không cần mã hóa lại toàn bộ dữ liệu lớn.

Envelope encryption giúp quản lý vòng đời, nhưng cần thiết kế xác thực, bảo vệ bản bọc khóa, nonce và thuật toán phù hợp. Nó không tự giải quyết vấn đề khôi phục dữ liệu khi người dùng mất mật khẩu cũ mà hệ thống không có cơ chế recovery độc lập.

## 8. Đánh giá mối đe dọa dò đoán ngoại tuyến

Đối tượng có **password verifier** hoặc ciphertext mã hóa bằng khóa bắt nguồn từ mật khẩu có thể lựa chọn một ứng viên, chạy KDF với salt và tham số lấy từ bản ghi, rồi kiểm tra ứng viên đó có khớp hay giải mã hợp lệ không. Trong bối cảnh offline, kẻ tấn công dùng phần cứng của họ; giới hạn lượt đăng nhập qua API **không trực tiếp làm chậm** những phép thử đó.

Vì vậy cần tách:

- **Độ mạnh của mật khẩu:** độ khó đoán của nguồn sinh mật khẩu và phân phối lựa chọn thực tế của người dùng.
- **Chi phí của KDF:** thời gian, bộ nhớ, độ song song mà mỗi phép thử phải chi trả trên phần cứng tương ứng.
- **Phạm vi dữ liệu lộ:** có bao nhiêu verifier/ciphertext và salt, có lộ pepper hoặc những bí mật khác không.
- **Lớp bảo vệ sau khi mật khẩu bị đoán:** MFA, giám sát đăng nhập, vô hiệu hóa phiên, recovery và cảnh báo bất thường.

Ví dụ định lượng chỉ để hiểu quan hệ: nếu **một luồng xử lý** cần trung bình 200 ms cho mỗi phép thử thì một triệu ứng viên sẽ cần khoảng `1.000.000 × 0,2 = 200.000 giây`, tương đương **55,6 giờ chạy nối tiếp**. Không được dùng số này như dự đoán thời gian bẻ khóa thật: phần cứng chuyên dụng, chạy song song, giới hạn bộ nhớ và thứ tự đoán có thể làm kết quả rất khác, còn mật khẩu phổ biến có thể xuất hiện trong vài lần đầu.

Lưu trữ verifier được thiết kế tốt còn giúp **chuyển đổi thuật toán/chi phí**. Ví dụ, sau khi xác minh thành công bằng hash cũ, hệ thống kiểm tra `needsRehash` rồi tạo hash mới với salt và tham số hiện tại. Đối với tệp được mã hóa, chuyển đổi KDF cần cách tiếp cận quản lý khóa như phần trước, không thể cập nhật metadata đơn thuần.

## 9. Những sai lầm dễ gặp và cách sửa

| Sai lầm | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Dùng `SHA-256(password)` làm khóa mã hóa hoặc password verifier | Thử đoán offline rất nhanh; không có salt và cost chuyên dụng | Dùng password KDF phù hợp, salt riêng và cấu hình chi phí được đo |
| Dùng `HKDF(password)` thay Argon2id vì đầu ra đã dài 32 byte | HKDF không có cơ chế kéo giãn chi phí dành cho mật khẩu yếu | Dùng password KDF trước, chỉ dùng HKDF bổ sung khi có nhu cầu dẫn xuất khóa con |
| Dùng cùng salt hằng số cho mọi tài khoản | Các đầu vào giống nhau cho đầu ra giống nhau, thuận lợi cho việc dùng chung phép đoán | Sinh salt ngẫu nhiên riêng cho mỗi verifier/ngữ cảnh |
| Giấu thuật toán hoặc salt như bí mật duy nhất | Phụ thuộc vào “bảo mật bằng che giấu”; bản ghi có thể tiết lộ cấu hình | Dùng thuật toán được đánh giá; lưu tham số minh bạch, bảo vệ mật khẩu và pepper nếu dùng |
| Lấy chuỗi bcrypt verifier làm khóa AES | Chuỗi được tạo cho xác minh, không phải vật liệu khóa raw có ngữ nghĩa thích hợp | Dùng API raw-key KDF được thiết kế và tài liệu hóa |
| Coi output 256 bit là có 256 bit entropy | Đánh giá quá mức độ khó đoán của mật khẩu yếu | Đánh giá đầu vào, quy trình sinh mật khẩu, cost và kịch bản tấn công |
| Chỉ thay salt/cost của tệp đã mã hóa khi đổi mật khẩu | Không thể tái tạo khóa cũ, dẫn đến mất khả năng giải mã | Giải mã rồi mã hóa lại, hoặc bọc lại DEK bằng KEK mới |
| Nhận tham số KDF không giới hạn từ file/token | Có thể bị lợi dụng để dùng hết CPU/bộ nhớ | Kiểm tra định dạng, phiên bản và giới hạn tài nguyên trước khi chạy KDF |
| Coi rate limiting thay thế password hashing | Tấn công offline không qua API đăng nhập | Phối hợp rate limiting, MFA, password hasher và bảo vệ dữ liệu |

## 10. Bài tập tư duy và kiểm tra thiết kế

**Tình huống A:** một dịch vụ cần lưu password verifier của người dùng. Nhóm phát triển đề xuất `HKDF-SHA256(password, salt)` vì đầu ra dài 32 byte. **Đánh giá:** không phù hợp. HKDF không làm việc thử hàng loạt mật khẩu yếu tốn tài nguyên theo cách password KDF. Dùng Argon2id/scrypt/PBKDF2 hoặc một password hasher chuyên dụng, với salt và cost phù hợp, và ưu tiên API verify/rehash.

**Tình huống B:** một ứng dụng mã hóa ghi chú bằng mật khẩu người dùng. Sau khi nâng tham số Argon2id, ghi chú cũ không giải mã được. **Nguyên nhân:** cùng mật khẩu và salt nhưng **cost parameters khác có thể cho khóa khác**. Phải lưu cấu hình ban đầu, giải mã theo cấu hình cũ và chuyển đổi dữ liệu/khóa có kiểm soát.

**Tình huống C:** một giao thức có khóa phiên 32 byte ngẫu nhiên và cần hai khóa độc lập cho hai mục đích. **Hướng xử lý:** dùng HKDF với các nhãn `info` khác nhau, ví dụ `app/v1/encryption` và `app/v1/authentication`; giữ bí mật IKM và không dùng lại cùng khóa cho các mục đích tùy tiện.

**Tình huống D:** nhân viên vận hành lấy được bản sao DB chứa Argon2id verifier, salt và tham số, nhưng không có quyền truy cập máy chủ. **Đánh giá:** vẫn có nguy cơ dò đoán mật khẩu ngoại tuyến. Salt không bí mật; KDF chỉ làm từng lần thử tốn tài nguyên. Cần phân quyền để giảm khả năng lấy verifier, thiết lập chi phí phù hợp, xử lý sự cố và bảo vệ đăng nhập bằng MFA.

**Tình huống E:** ứng dụng nhập mật khẩu Unicode, dùng bcrypt và cắt đầu vào ở 72 byte mà không báo người dùng. **Đánh giá:** các chuỗi dài có thể trở nên không phân biệt được ở phần bị cắt, phụ thuộc thư viện. Cần tránh cắt im lặng, hiểu giới hạn byte, chọn thuật toán và chính sách nhập phù hợp.

## 11. Những nguyên tắc cần nhớ

- **KDF dẫn xuất khóa từ bí mật ban đầu; chọn KDF theo bản chất của nguồn bí mật.** Mật khẩu do con người chọn khác với khóa mật mã ngẫu nhiên.
- **Đối với mật khẩu, dùng password-based KDF hoặc password hasher** có salt, tham số chi phí phù hợp và thư viện được duy trì. Argon2id thường được ưu tiên khi điều kiện triển khai cho phép; scrypt và PBKDF2 có tình huống sử dụng riêng.
- **Đối với bí mật có entropy cao cần tách khóa con, dùng HKDF** với nhãn ngữ cảnh rõ ràng. HKDF đơn lẻ không phải phương án chống dò đoán mật khẩu ngoại tuyến.
- **Một khóa đầu ra dài không làm tăng entropy của mật khẩu yếu.** Salt cản trở dùng chung kết quả đoán; work factor làm mỗi phép thử tốn tài nguyên; pepper là lớp bổ sung nếu được quản lý tách biệt.
- **Xác minh đăng nhập và mã hóa dữ liệu có vòng đời khác nhau.** Verifier có thể rehash sau đăng nhập thành công; dữ liệu đã mã hóa cần tái tạo khóa cũ để giải mã, rồi mới chuyển đổi.
- **Lưu đủ metadata và kiểm tra tham số đầu vào.** Đó là điều kiện để tái tạo khóa, nâng cấp an toàn và tránh bị lợi dụng tiêu thụ tài nguyên.

### Tài liệu tham khảo

- [OWASP — Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn Argon2id, scrypt, bcrypt, PBKDF2; salt, pepper, cost và nâng cấp.
- [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106): thiết kế, các biến thể và tham số Argon2.
- [RFC 5869 — HMAC-based Extract-and-Expand Key Derivation Function (HKDF)](https://www.rfc-editor.org/rfc/rfc5869): hai bước extract/expand và vai trò của `info`.
- [RFC 7914 — The scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914): cấu trúc và tham số scrypt.
- [RFC 8018 — PKCS #5: Password-Based Cryptography Specification Version 2.1](https://www.rfc-editor.org/rfc/rfc8018): PBKDF2 và ứng dụng dẫn xuất khóa từ mật khẩu.
