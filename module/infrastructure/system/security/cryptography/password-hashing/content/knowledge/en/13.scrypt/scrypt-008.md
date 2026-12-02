# Giới hạn triển khai scrypt: tài nguyên, tham số và bảo vệ luồng đăng nhập

## 1. Vì sao scrypt có giới hạn triển khai riêng?

Trong chương **scrypt**, bài **“Giới hạn triển khai scrypt”** không chỉ giải thích thuật toán mà còn đặt câu hỏi: **Máy chủ có thể dành bao nhiêu CPU, RAM và thời gian cho mỗi lần tạo hoặc xác minh mật khẩu mà không đánh mất khả năng phục vụ?**

scrypt là một *password-based key derivation function* (KDF) có tính **memory-hard**. Bằng cách yêu cầu bộ nhớ đáng kể và công việc tính toán có thể điều chỉnh, scrypt làm tăng chi phí dò đoán ngoại tuyến trên một bản sao cơ sở dữ liệu password hash bị lộ. Đổi lại, mỗi yêu cầu đăng nhập hợp lệ cũng tiêu tốn tài nguyên của hệ thống xác thực.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, người học cần nắm cách lưu và xác minh mật khẩu an toàn, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt và PBKDF2**, thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Các **giới hạn triển khai scrypt** ảnh hưởng trực tiếp tới tất cả những yêu cầu đó.

Sau bài này, người học có thể:

- Giải thích đúng các tham số `N`, `r`, `p` và điều kiện hợp lệ.
- Ước lượng bộ nhớ lõi, phân biệt với **peak memory thực tế** và `maxmem` của thư viện.
- Xác định ngân sách đồng thời của nhiều phép verify trên VM/container và trong worker pool.
- Thiết kế kiểm tra tham số hash trước khi chạy KDF, tránh lỗi cấp phát và nguy cơ DoS.
- Tạo salt, lưu thuật toán/tham số/digest, xác minh an toàn và lên kế hoạch nâng cấp hash.
- Benchmark và so sánh scrypt với Argon2id, bcrypt, PBKDF2 trên phần cứng thực tế.

## 2. Vai trò của scrypt trong mô hình đe dọa

### 2.1. Khi password hash bị đánh cắp

Nếu kẻ tấn công có bản sao DB chứa hash, salt và tham số, họ có thể kiểm tra các mật khẩu ứng viên **ngoại tuyến**, không thông qua endpoint đăng nhập. CAPTCHA, rate limiting và giới hạn số lần thử trên server không hạn chế trực tiếp số phép tính ở phía họ.

Nếu ứng dụng lưu `SHA256(password)` hoặc `SHA256(salt || password)`, mỗi phỏng đoán có thể khá rẻ. Salt riêng giúp chống bảng tính sẵn, nhưng **không làm SHA-256 trở thành KDF chậm**.

scrypt yêu cầu nhiều CPU và bộ nhớ hơn cho mỗi phỏng đoán. Đây là mục tiêu bảo mật của thuộc tính memory-hard: làm việc kiểm tra số lượng lớn ứng viên song song trở nên tốn tài nguyên.

```mermaid
flowchart LR
    A["Mật khẩu người dùng"]
    B["Salt ngẫu nhiên riêng"]
    C["scrypt(N, r, p)"]
    D["Lưu scheme + tham số + salt + digest"]
    E["DB hash bị lộ"]
    F["Kẻ tấn công thử ứng viên ngoại tuyến"]
    G["Mỗi lần thử tiêu tốn CPU và RAM"]
    A --> C
    B --> C
    C --> D --> E --> F --> G
```

**Không được hiểu sai:** scrypt không tăng entropy của mật khẩu đã được người dùng chọn. Mật khẩu rất phổ biến vẫn có thể bị đoán trong ít lần thử. Mật khẩu đã lộ qua phishing hoặc tái sử dụng có thể bị đưa vào credential stuffing; cần kết hợp MFA/passkey, chính sách mật khẩu và bảo vệ phiên.

### 2.2. Khi kẻ tấn công sử dụng giao diện đăng nhập

Trong tấn công trực tuyến, chính server phải chạy scrypt mỗi khi kiểm tra mật khẩu. Nếu một bot gửi nhiều request, CPU và bộ nhớ của server có thể bị tiêu hao dù mọi mật khẩu đều sai. Vì vậy **chi phí bảo vệ trước tấn công ngoại tuyến trở thành bề mặt DoS trực tuyến** nếu không có kiểm soát.

| Bối cảnh | Scrypt giúp gì? | Cần thêm gì? |
|---|---|---|
| Dò hash ngoại tuyến | Tăng giá thành mỗi lần thử, đặc biệt về RAM | Salt riêng, mật khẩu khó đoán, bảo vệ DB/backup |
| Thử mật khẩu online | Vẫn kiểm tra được mật khẩu đúng | Giới hạn tốc độ, ngân sách KDF, chống bot |
| Credential stuffing | Không xác định được ai là người biết đúng mật khẩu | MFA/passkey, phát hiện đăng nhập bất thường |
| Hash hoặc metadata hỏng | Không tự phòng lỗi tham số cực lớn | Parser và allowlist tham số trước khi chạy |
| Nâng cấp hash | Có thể xác minh bản ghi cũ bằng tham số cũ | Metadata tự mô tả và đường rehash an toàn |

## 3. Ba tham số N, r, p

Trong thuật toán scrypt, ba tham số chi phí chính được ký hiệu **`N`, `r` và `p`**. Trong Python `hashlib.scrypt`, tên tham số viết thường là `n`, `r`, `p`.

| Tham số | Ý nghĩa | Khi tăng | Giới hạn cần xem |
|---|---|---|---|
| `N` | CPU/memory cost, quy mô công việc ROMix | Bộ nhớ và chi phí tính tăng gần cùng tỷ lệ trong nhiều cấu hình | Phải là lũy thừa của 2 lớn hơn 1; thư viện còn có giới hạn khác |
| `r` | Block size | Tăng kích thước khối, bộ nhớ và công việc | Phải dương và không làm tràn phép tính kích thước |
| `p` | Parallelization parameter, số phần công việc | Tăng tổng công việc; mức tăng peak RAM tùy cách triển khai | Phải dương; không phải số yêu cầu login đồng thời |

Với các implementation thông dụng, phần bộ nhớ lõi thường được ước lượng bởi:

```text
M_core ≈ 128 × N × r (byte)
```

Khối lượng công việc có thể được hình dung thô là tăng theo `N × r × p`, nhưng không thể dùng biểu thức này thay benchmark hoặc suy ra chính xác độ trễ trên phần cứng cụ thể.

### 3.1. Ví dụ tính bộ nhớ lõi

Giả sử `r=8`:

| N | M_core xấp xỉ | Diễn giải |
|---:|---:|---|
| 2¹⁴ = 16.384 | 16 MiB | Cấu hình minh họa |
| 2¹⁵ = 32.768 | 32 MiB | Gấp đôi N, khoảng gấp đôi bộ nhớ lõi |
| 2¹⁶ = 65.536 | 64 MiB | Có thể tạo áp lực RAM khi nhiều verify |
| 2¹⁷ = 131.072 | 128 MiB | Phải đánh giá đồng thời và giới hạn container |

**Bảng không phải danh sách ngưỡng an toàn được khuyến nghị.** Hướng dẫn cấu hình tối thiểu có thể thay đổi theo thời gian; trước khi triển khai cần đối chiếu chính sách và tài liệu chuyên môn đang áp dụng.

### 3.2. Bộ nhớ lõi không phải RSS peak

Phép scrypt cần thêm buffer, bộ nhớ runtime, hoạt động của thư viện nền, stack và các tài nguyên khác. Một triển khai có thể cấp phát nhiều hơn `128 × N × r`; cách triển khai `p` và chạy song song cũng có thể ảnh hưởng memory peak.

Do đó, **32 MiB bộ nhớ lõi không có nghĩa một phép scrypt luôn tiêu thụ đúng 32 MiB RSS**, và không thể đặt memory limit của container bằng cách nhân thẳng số liệu lý thuyết mà bỏ overhead.

### 3.3. p không phải concurrency của máy chủ

Nếu `p=2`, nghĩa là tham số song song của **một phép scrypt**, không phải server được chạy tối đa hai lần xác minh. Số tác vụ KDF được phép chạy đồng thời phải do **worker pool, semaphore và ngân sách CPU/RAM** của server quyết định.

Không thể lấy `cost=12` của bcrypt, `time_cost=3` của Argon2id hay một số vòng lặp PBKDF2 để so trực tiếp với `N`, `r`, `p` của scrypt.

## 4. Giới hạn từ thuật toán, API và OpenSSL

Một triển khai scrypt có thể từ chối thực hiện ngay cả khi code đã gọi đúng hàm. Các nguyên nhân thường gặp:

1. `N` không hợp lệ (không phải lũy thừa của 2 hoặc quá nhỏ).
2. `r` hoặc `p` không dương, hoặc tổ hợp tham số không được implementation hỗ trợ.
3. Phép tính kích thước bộ nhớ hoặc bộ đếm công việc vượt giới hạn kiểu số/kiến trúc.
4. Tham số đòi hỏi bộ nhớ lớn hơn giới hạn cho phép của thư viện.
5. RAM thực tế của process/container không đủ để cấp phát.
6. Công việc vượt timeout, CPU quota hoặc làm nghẽn hàng đợi.
7. Phiên bản runtime/OpenSSL khác có giới hạn mặc định và cách xử lý lỗi khác.

### 4.1. maxmem của hashlib.scrypt

Trong Python, `hashlib.scrypt` cho phép truyền `maxmem` — giới hạn bộ nhớ của **hoạt động scrypt ở tầng thư viện/OpenSSL**. Nếu tham số đòi hỏi nhiều hơn mức thư viện cho phép, thao tác có thể trả lỗi.

```python
import hashlib

derived = hashlib.scrypt(
    b"mat-khau-gia-lap",
    salt=b"random-salt-demo",  # Chỉ để minh họa API, không dùng salt cố định thực tế
    n=2**14, r=8, p=1,
    dklen=32,
    maxmem=64 * 1024 * 1024,
)
```

Đây là **ví dụ cách gọi API**, không phải thiết kế lưu hash hoàn chỉnh và không phải ngưỡng production. Việc đặt `maxmem` cần phù hợp với profile đã chọn và được thử trên bản Python/OpenSSL đích.

**maxmem không đồng nghĩa memory limit của container.** Nó cũng không giới hạn tổng số phép scrypt đang chạy. Nếu mỗi phép được cấp phép tới vài chục MiB mà có hàng chục phép chạy đồng thời, pod vẫn có thể OOM.

### 4.2. Không sửa lỗi bằng cách tăng vô hạn maxmem

Nếu gặp lỗi kiểu “memory limit exceeded”, cần điều tra:

- Tham số `N,r,p` có đúng profile đã duyệt không?
- `maxmem` có tương thích với yêu cầu bộ nhớ của profile không?
- OpenSSL/Python bản chạy có giới hạn khác với máy phát triển không?
- Memory cgroup, RAM thực và số KDF đồng thời có đủ không?
- Có request hoặc hash hỏng nào cố yêu cầu tham số rất lớn không?

Việc tăng `maxmem` vô điều kiện có thể biến lỗi được xử lý sớm thành **OOM kill** hoặc nghẽn toàn dịch vụ.

### 4.3. Không cho client điều khiển N/r/p

Tham số KDF phải đến từ **chính sách xác thực**, hoặc từ metadata hash hợp lệ sau khi được parser kiểm chứng. Không được lấy trực tiếp từ query parameter hay body của request đăng nhập. Bản ghi DB bị lỗi hoặc bị sửa cũng cần bị chặn trước khi chạy KDF.

Dùng **allowlist các profile được chấp nhận** cho hash mới và hash legacy, giới hạn kích thước salt/digest, giới hạn cost theo tài nguyên, và phân loại lỗi kỹ thuật thành phản hồi an toàn.

## 5. Ngân sách RAM/CPU cho nhiều phép verify

Một pod/container có giới hạn memory riêng, có thể nhỏ hơn nhiều so với RAM vật lý của host. Chi phí bộ nhớ native của scrypt cũng có thể không hiện đầy đủ trong managed heap metrics.

Đặt:

- `L`: memory limit thực tế của instance/container (MiB).
- `B`: bộ nhớ nền của ứng dụng khi có tải (MiB).
- `R`: dự phòng cho biến động, GC, buffer và phần mềm khác (MiB).
- `M`: **peak memory tăng thêm đo được** của một phép scrypt (MiB).
- `C`: số phép scrypt **thực sự đang chạy đồng thời**.

Cận trên lập kế hoạch theo RAM:

```text
C_mem ≤ floor((L − B − R) / M)
```

Nếu `L ≤ B+R`, hiện không còn ngân sách RAM cho tác vụ mới. Đây chỉ là **cận theo RAM**; CPU và memory bandwidth có thể bão hòa trước cận đó.

### Ví dụ: một pod 2 GiB

Giả định:

| Thành phần | Giá trị giả định |
|---|---:|
| Container limit L | 2.048 MiB |
| Memory nền B | 600 MiB |
| Dự phòng R | 400 MiB |
| Peak tăng thêm M trên một phép | 40 MiB |
| RAM còn cho KDF | 1.048 MiB |

Suy ra `floor(1048/40) = 26` phép đồng thời theo cận RAM. **Không đặt ngay limit 26**: hệ thống có thể chỉ có vài vCPU hoặc bị bão hòa băng thông bộ nhớ từ mức thấp hơn. Cần thử các mức đồng thời trên phần cứng thực, đo RSS/cgroup peak, CPU throttling, p95/p99 và tỷ lệ lỗi.

Nếu pod có **4 process**, mỗi process đặt semaphore **8 slot**, cận đồng thời thực tế có thể là **32 phép**, chứ không phải 8. Phải điều phối theo phạm vi chia sẻ memory limit.

### Hash mới và rehash cũng tiêu thụ ngân sách

Các đường đăng ký, đổi mật khẩu, reset mật khẩu và nâng cấp hash cũng tạo tác vụ KDF. Nếu login verify hash cũ rồi hash lại ở cost mới, tổng CPU/thời gian có thể tăng đáng kể. Không chỉ giới hạn `/login` mà bỏ sót các đường tạo hash khác.

## 6. Bảo vệ luồng đăng nhập trước DoS

```mermaid
flowchart TD
    A["Login request"]
    B["Giới hạn input, kiểm tra bot và rate limiting"]
    C{"Chấp nhận?"}
    D["Từ chối/challenge an toàn"]
    E["Lấy permit KDF"]
    F{"Có permit hoặc chỗ chờ?"}
    G["Backpressure / giảm tải"]
    H["Đọc credential + kiểm tra profile"]
    I["Verify bằng scrypt"]
    J["MFA, chính sách phiên, risk checks"]
    K["Phản hồi"]
    A --> B --> C
    C -- "Không" --> D
    C -- "Có" --> E --> F
    F -- "Không" --> G
    F -- "Có" --> H --> I --> J --> K
```

Ba lớp cần kết hợp:

1. **Kiểm soát sớm**: giới hạn body/password length hợp lý, tốc độ theo tài khoản/nguồn và tổng hệ thống; giảm lưu lượng đáng ngờ trước phép KDF.
2. **Giới hạn tác vụ KDF thực thi**: semaphore hoặc worker pool được tính theo CPU/RAM và số process cùng chia sẻ container.
3. **Hàng đợi hữu hạn**: timeout, backpressure và hành vi retry không khuếch đại lưu lượng khi hệ thống quá tải.

Một lỗi tinh vi: HTTP request bị cancel làm code **trả permit**, nhưng thread native chạy scrypt vẫn còn hoạt động. Nếu nhận tác vụ mới, số KDF thực sự chạy có thể vượt quota. **Chỉ trả permit khi công việc KDF thực sự kết thúc hoặc đã được dừng chắc chắn.**

### Trường hợp tài khoản không tồn tại

Nếu hệ thống bỏ qua KDF đối với user ID không tồn tại, thời gian phản hồi có thể vô tình lộ sự tồn tại tài khoản. Một số thiết kế dùng **dummy hash** với cost tương đương nhằm giảm chênh lệch, nhưng phép này cũng cần được tính vào ngân sách RAM/CPU và giới hạn chống lạm dụng.

Không trả thông báo làm lộ tài khoản, mật khẩu hay tham số hash. Lỗi xác minh, lỗi format và lỗi memory cần được theo dõi trong telemetry nội bộ mà không cấp phiên sai.

## 7. Salt và định dạng lưu trữ cho scrypt

scrypt là KDF trả về một **dãy byte dẫn xuất**. API trực tiếp như `hashlib.scrypt` không nhất thiết đóng gói sẵn thuật toán, salt và tham số thành một chuỗi password hash tương thích giữa mọi framework.

Vì vậy, bản ghi cần có tối thiểu:

```text
scheme      = scrypt
version     = 1  (phiên bản định dạng ứng dụng)
N, r, p     = tham số đã dùng
salt        = byte ngẫu nhiên riêng, lưu ở dạng mã hóa
derived_key = byte kết quả, lưu ở dạng mã hóa
```

**Salt** do CSPRNG tạo mới cho **mỗi lần hash**; có thể được lưu cùng digest và không cần bí mật. **Pepper** (nếu có) là khóa bí mật ngoài DB, có yêu cầu quản lý/rotation khác, không thay salt. Hash không phải mật khẩu đã mã hóa để có thể giải mã.

Tránh tự `trim()`, chuyển chữ thường, thay đổi Unicode hoặc cắt mật khẩu một cách thiếu nhất quán. Giới hạn độ dài đầu vào để tránh DoS nhưng phải tương thích nhu cầu dùng passphrase và API đang chọn.

### Xác minh hash cũ đòi hỏi metadata đáng tin

Không dùng một cấu hình N/r/p hiện tại để verify **mọi hash đã lưu trước đây**. Cần chọn đúng profile từ bản ghi cũ, sau khi kiểm tra schema và giới hạn. Nếu không có thông tin để tái tạo phép KDF cũ, có thể phải dùng quy trình đặt lại mật khẩu an toàn.

## 8. Thực hành Python: sinh salt, lưu và verify

Đoạn mã dùng `hashlib.scrypt`, `secrets`, `hmac.compare_digest` và một JSON schema minh họa. Mục đích là hiểu **cách đóng gói dữ liệu và giới hạn tham số trước khi gọi KDF**. Trong production, nên dùng một password-hashing layer hoặc framework đã được đánh giá thay vì tạo một chuẩn lưu trữ mới khi không cần.

```python
import base64
import binascii
import hashlib
import hmac
import json
import secrets

# Chỉ minh họa API; không xem các tham số là chính sách production.
PROFILE = (2**14, 8, 1)
MAXMEM = 64 * 1024 * 1024
SALT_BYTES = 16
DK_BYTES = 32
MAX_INPUT_BYTES = 2048

def utf8_password(password: str) -> bytes:
    raw = password.encode("utf-8")
    if len(raw) > MAX_INPUT_BYTES:
        raise ValueError("Input quá dài")
    return raw

def derive(password: str, salt: bytes) -> bytes:
    n, r, p = PROFILE
    return hashlib.scrypt(
        utf8_password(password),
        salt=salt,
        n=n, r=r, p=p,
        dklen=DK_BYTES,
        maxmem=MAXMEM,
    )

def make_record(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    dk = derive(password, salt)
    n, r, p = PROFILE
    record = {
        "scheme": "scrypt", "version": 1,
        "n": n, "r": r, "p": p,
        "salt": base64.b64encode(salt).decode("ascii"),
        "dk": base64.b64encode(dk).decode("ascii"),
    }
    return json.dumps(record, separators=(",", ":"))

def decode_field(obj: dict, field: str, size: int) -> bytes:
    value = obj[field]
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError("Trường hash không hợp lệ")
    raw = base64.b64decode(value, validate=True)
    if len(raw) != size:
        raise ValueError("Sai độ dài")
    return raw

def verify_record(password: str, stored: str) -> bool:
    try:
        if not isinstance(stored, str) or len(stored) > 512:
            return False
        obj = json.loads(stored)
        if not isinstance(obj, dict):
            return False
        if obj.get("scheme") != "scrypt" or obj.get("version") != 1:
            return False
        n, r, p = PROFILE
        # Chính sách allowlist: không lấy cost tùy ý từ metadata.
        if (obj.get("n"), obj.get("r"), obj.get("p")) != (n, r, p):
            return False
        salt = decode_field(obj, "salt", SALT_BYTES)
        expected = decode_field(obj, "dk", DK_BYTES)
        actual = derive(password, salt)
        return hmac.compare_digest(expected, actual)
    except (KeyError, ValueError, TypeError, OverflowError, binascii.Error):
        # Lỗi kỹ thuật cần được phân loại nội bộ; không cấp phiên.
        return False

stored = make_record("mat-khau-vi-du-khong-dung-thuc-te")
assert verify_record("mat-khau-vi-du-khong-dung-thuc-te", stored)
assert not verify_record("sai", stored)
```

**Giới hạn của ví dụ:**

- `PROFILE` được cố định để dễ học; khi hệ thống có hash legacy cần một **allowlist profile** riêng có kiểm soát, không xóa validation.
- `MAXMEM` chỉ điều khiển một phép tính ở tầng thư viện/OpenSSL, không thay semaphore, limit container hoặc rate limiting.
- `compare_digest` giúp so sánh digest phù hợp, nhưng **không bảo đảm toàn bộ thời gian login đồng nhất** vì DB, parse, KDF và nhánh xử lý vẫn khác nhau.
- Mã chưa có DB transaction, MFA, login attempt tracking, session, migration, secret management và chống bot. Lỗi thiếu tài nguyên bất thường cần được ghi nhận an toàn, không chỉ coi là mật khẩu sai.
- Password string trong Python không bảo đảm bị xóa sạch khỏi RAM; tránh giữ lâu hoặc ghi vào log/queue.
- Các tham số trong ví dụ **không phải ngưỡng tối thiểu được khuyến nghị**; phải chọn theo chính sách, hướng dẫn hiện hành và benchmark.

## 9. Đo hiệu năng trên môi trường thật

Một kết quả chạy nhanh trên laptop không đủ cơ sở để đặt tham số cho Kubernetes, VM nhỏ hoặc máy chủ chia sẻ tài nguyên. Phải xác định **CPU quota, RAM limit, thư viện/OpenSSL, số process, độ trễ DB và tải người dùng**.

| Chỉ số | Mục tiêu đo |
|---|---|
| KDF hash/verify p50, p95, p99 | Độ trễ khi ít tải và khi nhiều verify |
| RSS/cgroup memory current và peak | Bộ nhớ thật, gồm cấp phát native ngoài managed heap |
| CPU utilization, throttling | Phát hiện nghẽn CPU do N/r/p hoặc concurrency |
| Worker active, queue depth, wait time | Xác định hàng đợi và giới hạn thực thi |
| Tỷ lệ admission rejected | Quan sát khi vượt ngân sách KDF |
| OOM, memory allocation errors, timeout | Phát hiện cấu hình không bền vững |
| Tỷ lệ rehash | Đo tác động của verify cũ + hash mới |
| Login end-to-end p95/p99 | Kiểm tra SLO, tính cả DB, MFA, session |

Quy trình thử tải nên tăng dần số request đồng thời trên môi trường được phép; thêm các tình huống đăng nhập sai, tài khoản không tồn tại, dummy hash, reset và rehash; kiểm tra khi mất một node và khi client timeout. Ghi lại **bộ tham số, phiên bản thư viện, phần cứng, limit và kết quả** để đánh giá lại khi môi trường đổi.

Không tự điều chỉnh bằng cách đặt `N` hoặc `r` thật thấp cho “nhanh hơn” khi đang bị bot tấn công. Ưu tiên chống lạm dụng, giới hạn tài nguyên, backpressure và tăng capacity theo số đo; thay đổi mức bảo vệ phải qua đánh giá an ninh.

## 10. Nâng cấp N/r/p và chuyển đổi thuật toán

### 10.1. Rehash sau khi verify thành công

Đổi cost không khiến các hash cũ tự được cập nhật. Quy trình chuẩn:

1. Đọc hash và metadata cũ, kiểm tra profile legacy nằm trong allowlist.
2. Xác minh **mật khẩu người dùng vừa nhập** theo cost/salt đã dùng trước đây.
3. Thực hiện các bước xác thực bổ sung theo chính sách.
4. Nếu cần nâng cấp, dùng **mật khẩu vừa nhập** để tạo hash mới với cost hiện hành và salt mới.
5. Cập nhật DB **có điều kiện**, tránh ghi đè một lần đổi mật khẩu đồng thời.
6. Theo dõi tỷ lệ rehash, đỉnh CPU/RAM và lỗi tương thích.

Không “hash lại digest cũ” rồi tuyên bố tương đương hash từ mật khẩu thật; không tự thay salt trong hash cũ mà giữ digest. Nếu tài khoản không đăng nhập lâu hoặc hash quá yếu, dùng **đường đặt lại mật khẩu an toàn**.

### 10.2. Tương thích canary và rollback

Nếu phiên bản ứng dụng mới đã tạo một số hash với profile mới, phiên bản được rollback vẫn phải **verify các bản ghi đó**. Rollback policy tạo hash không làm hash mới tự quay về profile cũ. Hãy kiểm tra tất cả instance hỗ trợ các scheme cần thiết trước khi rollout.

### 10.3. Chọn scrypt hay một thuật toán khác?

| Thuật toán | Đặc tính | Lưu ý lựa chọn |
|---|---|---|
| **scrypt** | Memory-hard, N/r/p | Phù hợp khi hạ tầng và thư viện hỗ trợ, cần quản lý RAM/CPU và phiên bản |
| **Argon2id** | Memory-hard, memory/time/parallelism | Thường được ưu tiên cho hệ thống mới khi khả thi; benchmark RAM và CPU |
| **bcrypt** | Cost chủ yếu tăng CPU | Có nhiều hệ thống legacy; nhiều triển khai giới hạn **72 byte** mật khẩu |
| **PBKDF2** | Số vòng HMAC, chủ yếu CPU | Có thể dùng do yêu cầu tương thích/kiểm định cụ thể; không memory-hard tương tự |

Không suy ra hai thuật toán có cùng mức chống phần cứng tấn công chỉ vì thời gian verify trên server trùng nhau. Phần cứng bên tấn công và các đặc tính bộ nhớ khác nhau.

## 11. Tình huống thực hành: pod scrypt OOM

Một pod đăng nhập có giả định:

- Container limit **1.536 MiB**.
- Baseline **500 MiB**, dự phòng **300 MiB**.
- Mỗi scrypt có memory core khoảng **64 MiB**, nhưng peak thực đo tăng **76 MiB**.
- Có **4 worker process**, mỗi process tự cho phép **5 verify** đồng thời.

Tính:

```text
RAM còn cho KDF = 1536 − 500 − 300 = 736 MiB
Cận memory ≈ floor(736 / 76) = 9 phép / pod
Cấu hình hiện tại = 4 × 5 = 20 phép / pod
Peak thêm từ KDF ≈ 20 × 76 = 1520 MiB
```

Cấu hình hiện tại có thể vượt xa memory limit nếu nhiều request đồng thời. **Ngay cả `maxmem` được đặt ở từng phép cũng không quản lý được tổng số phép cùng chạy.**

Cách khắc phục: xác nhận peak trên cgroup, điều phối permit trong phạm vi cả pod, thử giới hạn đồng thời thấp hơn cận 9, bổ sung bounded queue/backpressure, chặn bot trước KDF, thử tải khi mất một instance và nâng capacity nếu cần. Không đổi sang SHA-256 thuần để tránh OOM.

### Câu hỏi phân tích

- Nếu chỉ nhìn memory core 64 MiB mà bỏ peak 76 MiB, ước lượng concurrency sai theo hướng nào?
- Nếu tất cả request đang chạy bị client hủy, ai chịu trách nhiệm giữ permit tới khi scrypt thật sự dừng?
- Nếu đổi N/r/p trong khi nhiều tài khoản còn hash cũ, profile nào phải được hỗ trợ?
- Hệ thống có thể giảm tải mà không làm lộ thông tin tài khoản không?

## 12. Lỗi triển khai thường gặp

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Coi scrypt an toàn dù cost quá thấp | Dò đoán offline có thể rẻ | Đối chiếu khuyến nghị cập nhật, benchmark |
| Cho N/r/p đến từ request | Có thể kích hoạt tác vụ tốn RAM/CPU ngoài ý muốn | Allowlist profile và xác thực schema |
| Coi `p` là số login đồng thời | Sai phân bổ ngân sách | Phân biệt tham số thuật toán với worker pool |
| Tin `M_core` bằng RSS peak | Thiếu buffer/overhead | Đo peak trên runtime/container thật |
| Chỉ dùng `maxmem` | Nhiều phép đồng thời cộng dồn làm OOM | Semaphore toàn phạm vi RAM, bounded queue |
| Bỏ qua tình huống client timeout | Permit có thể được trả trước khi native KDF dừng | Gắn permit với vòng đời công việc |
| Lưu digest không có salt/params | Khó verify và di trú hash | Lưu scheme, version, N/r/p, salt, digest |
| Bỏ validate hash metadata | Cost độc hại hoặc lỗi định dạng gây DoS | Parse an toàn, giới hạn độ dài/cost |
| Coi salt là bí mật | Nhầm với pepper | Salt riêng và công khai; pepper tùy chọn lưu riêng |
| Dùng SHA-256 để “tiết kiệm RAM” | Mất tính bảo vệ trước offline guessing | Dùng password KDF và giải quyết capacity |
| Rehash trực tiếp digest cũ | Không phải nâng cấp tương đương | Rehash từ mật khẩu đã verify |
| Nghĩ scrypt thay MFA | Mật khẩu bị lộ vẫn đăng nhập được | MFA/passkey và kiểm soát đăng nhập |

## 13. Checklist nghiệm thu

- [ ] Scrypt được dùng như **password KDF**, không dùng SHA-256 thuần hay mã hóa có thể đảo ngược để lưu mật khẩu.
- [ ] N/r/p hợp lệ, được ghi cùng scheme/version và nằm trong allowlist profile được phép.
- [ ] Salt mới được tạo bằng CSPRNG cho mỗi lần hash, lưu đủ metadata và digest.
- [ ] Kích thước đầu vào/record, byte encoding và format hash được kiểm tra trước khi gọi KDF.
- [ ] `maxmem` được đặt có lý do và thử trên đúng phiên bản OpenSSL/runtime.
- [ ] Đã đo RSS/cgroup peak, CPU, p95/p99 và concurrency trên phần cứng production tương đương.
- [ ] Số verify/hash/rehash đồng thời có giới hạn theo pod/instance, không chỉ per-process.
- [ ] Có admission control, rate limiting, bounded queue và backpressure.
- [ ] Hủy request không giải phóng KDF permit khi tác vụ native vẫn chạy.
- [ ] Các profile legacy được hỗ trợ có kiểm soát; rehash sau verify dùng salt mới và cập nhật có điều kiện.
- [ ] MFA/passkey và cơ chế khôi phục tài khoản được bảo vệ tương ứng.
- [ ] Không log mật khẩu, OTP, session token hoặc nguyên vẹn chuỗi hash.
- [ ] Có kế hoạch canary/rollback và mốc rà soát cost sau nâng cấp phần cứng/thư viện.

## 14. Câu hỏi tự kiểm tra

1. Vì sao scrypt thuộc nhóm memory-hard và điều này có ý nghĩa gì trước offline password cracking?
2. Khi `N=2^15`, `r=8`, bộ nhớ lõi scrypt khoảng bao nhiêu MiB?
3. `p=2` có đồng nghĩa server được chạy tối đa hai verify đồng thời không?
4. Tại sao không thể đặt memory limit bằng đúng `128 × N × r`?
5. `maxmem` của `hashlib.scrypt` có thay thế memory limit và semaphore không?
6. Vì sao cần kiểm tra tham số từ DB trước khi gọi KDF?
7. Trong pod có bốn worker mỗi worker giới hạn 8 verify, cận đồng thời của pod là bao nhiêu?
8. Tại sao timeout của HTTP request có thể gây vượt số slot KDF nếu xử lý cancellation sai?
9. Khi tăng N/r/p, cần làm gì để verify hash cũ và cập nhật hash mới?
10. Trong những trường hợp nào Argon2id, bcrypt hoặc PBKDF2 có thể phù hợp hơn scrypt?
11. Vì sao tăng chi phí hash sau khi DB bị rò rỉ không sửa được một bản dump cũ?
12. Những metrics nào cần theo dõi để phân biệt nghẽn CPU, RAM và hàng đợi?

**Ghi nhớ:** Giới hạn triển khai scrypt là **giao điểm giữa khả năng chống dò đoán ngoại tuyến và khả năng vận hành máy chủ xác thực**. Chọn tham số được đánh giá, tạo salt riêng, lưu đủ metadata, kiểm soát bộ nhớ cho mỗi phép và **tổng số phép KDF đồng thời**, chống lạm dụng trước khi verify, và nâng cấp hash có kế hoạch — không có một tham số `N` đơn lẻ bảo đảm an toàn cho mọi phần cứng.
