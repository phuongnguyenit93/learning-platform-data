# Tra cứu k-anonymity để phát hiện mật khẩu bị lộ

## 1. Vấn đề: mật khẩu mạnh về cách lưu vẫn có thể đã bị lộ

Khi xây hệ thống đăng nhập, dùng **Argon2id**, **scrypt**, **bcrypt** hoặc **PBKDF2** với salt và cost phù hợp giúp giảm tốc độ **dò đoán ngoại tuyến** nếu cơ sở dữ liệu password hash bị đánh cắp. Tuy nhiên, không có thuật toán password hashing nào làm cho mật khẩu **đã được công khai từ một vụ rò rỉ khác** trở nên bí mật trở lại. Người dùng có thể vô tình chọn một mật khẩu từng bị lộ, dù ứng dụng của chúng ta lưu hash rất đúng cách.

Trong chương **Mật khẩu bị lộ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta học một kỹ thuật kiểm tra mật khẩu mới có nằm trong tập dữ liệu mật khẩu đã bị lộ hay không: **tra cứu theo k-anonymity** (*k-anonymity range search*). Kỹ thuật được phổ biến rộng rãi qua **Pwned Passwords** của Have I Been Pwned (HIBP): client tính SHA-1 của mật khẩu **tại chỗ**, chỉ gửi **5 ký tự hex đầu** tới dịch vụ và tự so phần còn lại với danh sách trả về.

Ví dụ, một người dùng đề xuất đặt mật khẩu. Thay vì đưa mật khẩu đó hoặc toàn bộ SHA-1 của nó lên server bên thứ ba, ứng dụng gửi một **tiền tố hash ngắn**. Dịch vụ trả về nhiều phần hậu tố cùng tiền tố; ứng dụng tìm đúng hậu tố trong bộ nhớ và đưa ra quyết định. Đây là **cơ chế tra cứu tập dữ liệu mật khẩu bị lộ**, không phải cách lưu mật khẩu và cũng không phải chứng minh mật khẩu chưa từng xuất hiện ở bất kỳ nơi nào.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **mật khẩu từng bị lộ** vẫn nguy hiểm dù hệ thống lưu password hash an toàn.
2. Mô tả chính xác quy trình SHA-1 → **5 ký tự hex đầu** → danh sách hậu tố **35 ký tự hex** → đối chiếu cục bộ.
3. Phân biệt ý tưởng k-anonymity với **bảo mật tuyệt đối** và nhận biết những thông tin dịch vụ/người quan sát còn có thể biết.
4. Triển khai ví dụ tra cứu từ ứng dụng bằng Python với HTTPS, timeout, kiểm tra phản hồi và xử lý lỗi rõ ràng.
5. Xác định nơi nên áp dụng kiểm tra trong **đăng ký, đổi và reset mật khẩu**, cách tích hợp với KDF, cache, rate limiting và chính sách khi dịch vụ không sẵn sàng.
6. Kiểm thử kết quả có khớp, không khớp, phản hồi giả mạo/hỏng, dữ liệu đệm và sự cố mạng; tránh ghi bí mật vào log.

> **Thông điệp chính:** Dịch vụ kiểm tra mật khẩu bị lộ **không được trở thành nơi nhận mật khẩu rõ hoặc full SHA-1(password)**. SHA-1 trong quy trình này **chỉ dùng để tra cứu dữ liệu công khai**, **không dùng làm password hash lưu trong database**.

## 2. “Mật khẩu bị lộ” nghĩa là gì?

Một **breached password** trong ngữ cảnh kiểm tra theo tập dữ liệu là chuỗi mật khẩu đã được quan sát trong một hoặc nhiều nguồn dữ liệu rò rỉ/được tổng hợp. Điều đó khác với việc có bằng chứng **tài khoản cụ thể ở dịch vụ của chúng ta** đã bị chiếm.

| Tình huống | Có thể kết luận điều gì? | Không được kết luận |
| --- | --- | --- |
| Mật khẩu nằm trong corpus mật khẩu bị lộ | Đây là lựa chọn **không an toàn để dùng tiếp hoặc dùng mới**; kẻ tấn công có thể thử sớm | Tài khoản của chính người dùng chắc chắn đã bị xâm nhập |
| Mật khẩu không có trong tập dữ liệu đang tra | Không tìm thấy trong **corpus được tra tại thời điểm kiểm tra** | Mật khẩu chắc chắn chưa từng lộ hoặc không thể bị đoán |
| Cùng mật khẩu được dùng ở nhiều dịch vụ | Có nguy cơ **credential stuffing** nếu một nơi bị lộ | KDF của ứng dụng hiện tại tự ngăn việc nhập mật khẩu đúng |
| Database password hash bị lấy cắp | Kẻ tấn công có thể thử ứng viên **ngoại tuyến** theo cost/salt | Mọi lần thử sẽ tạo sự kiện ở login API |

**Số lần xuất hiện** do một dịch vụ cung cấp là thống kê của tập dữ liệu đó, không phải số tài khoản duy nhất bị chiếm, không phải xác suất chính xác một mật khẩu sẽ bị đoán và cũng không phải chứng minh dữ liệu vẫn còn mới. Dữ liệu rò rỉ có thể thiếu nguồn chưa công bố, nguồn không được đưa vào corpus hoặc những mật khẩu bị suy đoán nhưng chưa ghi nhận.

Vì thế, kiểm tra breached passwords **bổ sung** cho chính sách chọn mật khẩu dài, khó đoán, duy nhất, password manager, MFA/passkeys và bảo vệ cơ sở dữ liệu. Nó **không thay thế** những cơ chế đó.

## 3. Ý tưởng k-anonymity trong tra cứu mật khẩu

Trong k-anonymity cổ điển, một bản ghi được xem là khó phân biệt trong nhóm có ít nhất `k` bản ghi theo các thuộc tính công khai. Trong mô hình **hash-range lookup**, dịch vụ không nhận đủ hash để biết trực tiếp **hậu tố nào** là mục tiêu; nó chỉ thấy một nhóm giá trị chia sẻ **cùng tiền tố**.

Tên gọi *k-anonymity* ở đây mô tả **mô hình hạn chế thông tin gửi ra ngoài**, **không phải cam kết hình thức rằng mọi request đều đạt một giá trị `k` tối thiểu cố định**. Mỗi tiền tố có số phần tử khác nhau, phân phối mật khẩu rất lệch, và việc truy vấn có thể bị liên kết với IP, thời gian hay lịch sử request. Cần đánh giá riêng tư dựa trên **mô hình đe dọa thực tế**, không chỉ dựa vào tên kỹ thuật.

### 3.1. Tính SHA-1 cục bộ, không gửi mật khẩu

HIBP Pwned Passwords range API dùng **SHA-1 của chuỗi byte mật khẩu**. SHA-1 cho kết quả 160 bit, biểu diễn bằng **40 ký tự hexadecimal**. Chia chuỗi hex thành:

- `prefix`: **5 ký tự hex** đầu, tương ứng **20 bit**.
- `suffix`: **35 ký tự hex** còn lại, tương ứng **140 bit**.

```text
password (trong bộ nhớ của ứng dụng)
     |
     v
UTF-8 bytes (theo quy tắc nhập mật khẩu của ứng dụng)
     |
     v
SHA-1(password_bytes) -> 40 ký tự hex
     |
     +--> prefix = 5 ký tự đầu  ------> HTTPS GET /range/{prefix}
     |
     +--> suffix = 35 ký tự còn lại --> chỉ giữ cục bộ để đối chiếu
```

Vì mỗi ký tự hex có 16 khả năng, có:

```text
16^5 = 2^20 = 1.048.576 tiền tố có thể có
```

**Lưu ý:** Con số trên là **không gian tiền tố**; nó **không nói rằng mỗi request ẩn trong 1.048.576 mật khẩu**, cũng không cho biết có bao nhiêu mật khẩu chia sẻ một tiền tố cụ thể. Dịch vụ trả các hậu tố hiện có trong corpus cho tiền tố đó.

### 3.2. Gửi prefix, nhận các suffix và so sánh cục bộ

Một request minh họa (không phải password thật và không phải hash mẫu để thử):

```http
GET /range/ABCDE HTTP/1.1
Host: api.pwnedpasswords.com
```

Response theo ý tưởng `SUFFIX:COUNT`, mỗi dòng ứng với một hash trong corpus có cùng prefix:

```text
<35 ký tự hex của suffix A>:<số lần ghi nhận>
<35 ký tự hex của suffix B>:<số lần ghi nhận>
<35 ký tự hex của suffix C>:<số lần ghi nhận>
...
```

Đây là **sơ đồ minh họa**, không phải response thực có thể parse nguyên văn. Ứng dụng nhận những dòng dạng `35_HEX:COUNT`, dùng `suffix` cục bộ để tìm dòng trùng. Nếu trùng và `COUNT > 0` thì mật khẩu nằm trong tập dữ liệu hiện được tra. Nếu không trùng thì **không tìm thấy trong tập đó**.

**Không gửi suffix ngược lại cho dịch vụ. Không gửi full SHA-1. Không gửi email hoặc account ID làm query parameter.** Những hành động này loại bỏ phần lớn lợi ích riêng tư của range lookup.

### 3.3. Sơ đồ tổng thể

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng
    participant H as Dịch vụ range lookup
    U->>A: Mật khẩu được đề xuất qua HTTPS
    Note over A: SHA-1 cục bộ, tách 5 hex + 35 hex
    A->>H: GET /range/{prefix_5_hex}
    H-->>A: Danh sách suffix_35_hex:count
    Note over A: So sánh suffix cục bộ, không gửi password/full hash
    A-->>U: Chấp nhận hoặc yêu cầu chọn mật khẩu khác
```

Trong sơ đồ, ứng dụng đã có quyền nhận mật khẩu vì người dùng đang **đăng ký/đổi mật khẩu**. Nếu muốn giảm số bên thấy thông tin, có thể cân nhắc tra cứu ngay trong client/browser, nhưng việc đó cũng làm lộ **IP và các metadata của client** trực tiếp cho dịch vụ bên thứ ba; mô hình đe dọa và chính sách dữ liệu phải quyết định vị trí thực hiện.

## 4. SHA-1 ở đây KHÔNG phải thuật toán lưu mật khẩu

SHA-1 là hàm hash **nhanh**, không phù hợp để lưu mật khẩu người dùng vì cho phép kiểm tra ứng viên rất nhanh nếu bị lộ. Vì sao nó vẫn xuất hiện trong range lookup?

1. API sử dụng SHA-1 như một **định danh tra cứu** cho một corpus đã có sẵn các SHA-1.
2. Ứng dụng **không đưa full digest lên mạng**, chỉ dùng 20 bit tiền tố.
3. Sau khi kiểm tra, ứng dụng vẫn **hash mật khẩu để lưu** bằng KDF chậm/memory-hard được phê duyệt, chẳng hạn Argon2id với salt mới và tham số phù hợp.

| Mục đích | Đầu vào | Cách xử lý đúng | Những điều cần tránh |
| --- | --- | --- | --- |
| Tra cứu corpus mật khẩu đã lộ | Mật khẩu được đề xuất | SHA-1 **cục bộ**, chỉ gửi prefix 5 hex, so suffix tại chỗ | Gửi password, full SHA-1 hoặc account ID ra API |
| Lưu password verifier | Mật khẩu hợp lệ sau kiểm tra chính sách | Argon2id/bcrypt/scrypt/PBKDF2 với salt riêng, cost được duyệt | Lưu SHA-1, MD5, SHA-256 trực tiếp hoặc một chuỗi Base64 |
| Xác minh mật khẩu cũ | Mật khẩu nhập khi đăng nhập | KDF verify theo salt/param **đã lưu** | Dùng hash tra cứu SHA-1 làm verifier đăng nhập |
| Phòng đoán trực tuyến | Request đến endpoint | Rate limiting, MFA, giám sát, chống credential stuffing | Dựa vào kiểm tra breached passwords làm lớp bảo vệ duy nhất |

Mật khẩu **không nên bị chuẩn hóa tùy tiện** ở riêng bước tra cứu. Nếu trong verify/hashing quy tắc nhập là UTF-8 nguyên văn, hãy dùng đúng byte UTF-8 nguyên văn khi tính SHA-1 để tra. Không tự `strip()`, lowercase, thay dấu hoặc cắt phần cuối ở lớp tra cứu, vì có thể kiểm tra một chuỗi nhưng lại lưu một chuỗi khác. Nếu sản phẩm có quy tắc Unicode normalization rõ ràng, các bước phải **nhất quán với hợp đồng mật khẩu**; cần tránh biến hai mật khẩu vốn khác nhau thành cùng một giá trị ngoài ý muốn.

## 5. Đọc và hiểu kết quả của range API

Endpoint công khai điển hình của Pwned Passwords:

```text
https://api.pwnedpasswords.com/range/{FIRST_5_SHA1_HEX}
```

Trong response bình thường, các dòng có cấu trúc:

```text
SUFFIX:COUNT
```

Ở đây `SUFFIX` gồm 35 ký tự hex biểu diễn 140 bit còn lại và `COUNT` là số lần mật khẩu tương ứng được ghi nhận trong dữ liệu của dịch vụ (theo cách tính mà dịch vụ công bố). Không cần và không nên đưa nguyên danh sách này vào log ứng dụng.

### 5.1. Đối chiếu cục bộ

Quy trình:

1. Tính `digest = SHA1(password.encode("utf-8")).hexdigest().upper()`.
2. Lấy `prefix = digest[:5]`, `suffix = digest[5:]`.
3. Chỉ gọi `GET /range/{prefix}` qua HTTPS.
4. Kiểm tra response/status/kích thước, đọc từng dòng `remote_suffix:count`.
5. So `remote_suffix` với `suffix` của mật khẩu trong bộ nhớ.
6. Nếu có kết quả trùng với `count > 0`, xem là **breached/compromised** theo corpus.
7. Nếu không có hậu tố trùng, trả trạng thái **not found in this corpus**, **không** phải `guaranteed_safe`.

### 5.2. Padding để giảm thông tin qua kích thước response

Pwned Passwords hỗ trợ tùy chọn request header:

```http
Add-Padding: true
```

Khi bật, dịch vụ có thể bổ sung các dòng suffix **giả** với `count=0` để làm kích thước/số lượng dòng bớt phản ánh trực tiếp số mật khẩu thật có prefix đó. Vì vậy khi so khớp, **phải bỏ qua count bằng 0**, không chỉ kiểm tra sự xuất hiện của suffix.

Padding **giảm một loại tín hiệu phụ**, không xóa được IP, thời gian request, tiền tố được gửi, đặc điểm traffic hoặc mọi rủi ro liên kết. Thư viện và nhà cung cấp có thể thay đổi chi tiết hành vi; code nên xử lý theo **contract đã công bố**, không dựa vào một số dòng cố định.

### 5.3. Trả về count có ích nhưng không chứng minh việc bị chiếm tài khoản

Ví dụ kết quả hiển thị trong ứng dụng:

- **Found / count > 0:** “Mật khẩu này đã xuất hiện trong dữ liệu mật khẩu bị lộ. Vui lòng chọn mật khẩu khác chưa từng dùng.”
- **Not found:** “Chưa tìm thấy trong tập dữ liệu kiểm tra. Hãy tiếp tục dùng mật khẩu dài, khó đoán và duy nhất.”
- **Lookup unavailable:** “Hiện chưa thể hoàn tất bước kiểm tra mật khẩu đã lộ. Vui lòng thử lại hoặc theo chính sách của dịch vụ.”

Không hiển thị cho người dùng **full SHA-1** hoặc dữ liệu request/response của provider. Tránh những câu như “Tài khoản của bạn đã bị hack” chỉ vì mật khẩu được tìm thấy trong corpus; đó là **một suy luận không có bằng chứng**.

## 6. Giới hạn quyền riêng tư và mô hình đe dọa

### 6.1. Kẻ quan sát có thể biết gì?

| Vị trí quan sát | Có thể thấy | Không trực tiếp thấy nhờ range lookup |
| --- | --- | --- |
| Dịch vụ range API | Prefix 5 hex, IP/metadata kết nối, thời gian truy vấn và tần suất | Phần suffix mục tiêu nếu client không gửi lại |
| Reverse proxy của **ứng dụng** | Request đổi/đặt mật khẩu nếu ghi sai | Phải không ghi raw password/body |
| Proxy/TLS terminator trên đường gọi outbound | Prefix và header nếu có khả năng giải mã TLS | Không có full SHA-1 nếu app chỉ gọi theo prefix |
| Kẻ nghe lén mạng không giải mã TLS | Địa chỉ đích, một số metadata kết nối và kích thước/timing | Nội dung HTTPS của request/response |
| Nhân viên có quyền xem audit | Những trường audit được phép lưu | Không được log password, prefix theo account hoặc response full |

Prefix SHA-1 gồm 20 bit **không phải dữ liệu vô hại tuyệt đối**. Với một tập mật khẩu phổ biến, kẻ quan sát có thể tự băm ứng viên để tìm những ứng viên có cùng prefix và đánh giá xác suất. Một tiền tố gắn với IP/tài khoản/thiết bị và thời điểm gửi còn có thể làm tăng khả năng liên kết các hành vi.

Khi dùng **server-side lookup**, dịch vụ thứ ba thường thấy IP của **server ứng dụng** chứ không phải IP của người dùng cuối. Đây là một ưu điểm về giảm lộ định danh trực tiếp, nhưng server vẫn có thể **liên kết nội bộ prefix với tài khoản** nếu thiết kế log sai. Khi dùng browser/client-side lookup, bên thứ ba thấy request **trực tiếp từ thiết bị người dùng**, có thêm metadata trình duyệt/network.

### 6.2. “K-anonymity” không che giấu mọi thông tin

- Không có bằng chứng mặc định rằng mọi prefix đang có **ít nhất k mật khẩu thực**; số phần tử phụ thuộc corpus.
- Phân phối mật khẩu **không đều**; ứng viên phổ biến có xác suất trước khác hẳn một chuỗi ngẫu nhiên.
- Quan sát nhiều request cho cùng một người/tài khoản có thể hỗ trợ suy đoán hơn là chỉ một prefix độc lập.
- Padding giúp che bớt số lượng mục trong response, nhưng không che nội dung prefix đối với dịch vụ.
- Hệ thống tra cứu vẫn là một **dependency**; phải xem xét quyền riêng tư, độ tin cậy, logs và điều khoản sử dụng.

Nếu yêu cầu riêng tư nghiêm ngặt hơn, có thể kiểm tra trên **tập dữ liệu offline** được cấp phép hoặc giải pháp phù hợp khác, với chi phí lưu trữ/cập nhật/kiểm toán. Không tuyên bố k-anonymity là zero-knowledge proof, homomorphic encryption hay private information retrieval đầy đủ; đây là những mô hình khác nhau.

### 6.3. Không tạo kênh phụ qua log và telemetry

Không đưa các trường sau vào application log, tracing, SIEM thường, analytics hoặc URL query nội bộ:

- Mật khẩu được đề xuất, dưới dạng rõ hoặc Base64.
- Full SHA-1(password), suffix 35 hex hoặc password hash KDF đã lưu.
- Một bản ghi ghép `account_id + SHA1_prefix + timestamp` khi không có nhu cầu chính đáng và kiểm soát riêng.
- Dữ liệu raw response của provider; quá dài và không cần cho audit.
- Những thông điệp exception chứa request body, headers có token, mật khẩu hoặc dữ liệu cá nhân.

Audit an toàn có thể ghi **tên kiểm tra, kết quả theo enum, policy version, thời gian và loại lỗi**, không cần lưu mật khẩu hoặc fingerprint dùng để đoán ngược. Ví dụ `password_policy.breach_check=matched|not_found|unavailable` với quyền truy cập theo chính sách.

## 7. Thực hành Python: tra cứu theo prefix và xử lý lỗi

Ví dụ sau dùng Python 3 và thư viện chuẩn. **Không chạy ví dụ với mật khẩu thật trong notebook, log hay hệ thống chia sẻ; không gọi API từ một client chưa được phê duyệt.** Đây là code minh họa client-side processing, không phải framework đăng ký hoàn chỉnh.

```python
import hashlib
import re
from urllib import request
from urllib.error import HTTPError, URLError

RANGE_API = "https://api.pwnedpasswords.com/range/"
PREFIX_PATTERN = re.compile(r"[0-9A-F]{5}")
SUFFIX_PATTERN = re.compile(r"[0-9A-F]{35}")
MAX_RESPONSE_BYTES = 256 * 1024
TIMEOUT_SECONDS = 5


def split_sha1_for_lookup(password: str) -> tuple[str, str]:
    if not isinstance(password, str):
        raise TypeError("Mật khẩu phải là chuỗi")
    # Không trim, lowercase, cắt hoặc ghi log đầu vào.
    digest = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    return digest[:5], digest[5:]


def fetch_range_counts(prefix: str) -> dict[str, int]:
    if not PREFIX_PATTERN.fullmatch(prefix):
        raise ValueError("Prefix phải là đúng 5 ký tự hex viết hoa")

    req = request.Request(
        RANGE_API + prefix,  # Chỉ gửi 5 ký tự, không gửi suffix/password.
        headers={
            "User-Agent": "breached-password-policy-example/1.0",
            "Add-Padding": "true",
        },
        method="GET",
    )

    with request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:
        if response.status != 200:
            raise ValueError("Dịch vụ tra cứu trả HTTP status không hợp lệ")
        payload = response.read(MAX_RESPONSE_BYTES + 1)

    if len(payload) > MAX_RESPONSE_BYTES:
        raise ValueError("Phản hồi vượt giới hạn kích thước")

    # Reject dữ liệu lỗi, không parse trả về theo best-effort.
    lines = payload.decode("ascii").splitlines()
    counts = {}
    for line in lines:
        parts = line.strip().upper().split(":")
        if len(parts) != 2:
            raise ValueError("Dòng response không đúng định dạng")
        suffix, count_text = parts
        if not SUFFIX_PATTERN.fullmatch(suffix):
            raise ValueError("Suffix không phải 35 ký tự hex")
        if not count_text.isascii() or not count_text.isdigit():
            raise ValueError("Count không hợp lệ")
        if len(count_text) > 12:
            raise ValueError("Count dài bất thường")
        if suffix in counts:
            raise ValueError("Response có suffix lặp")
        counts[suffix] = int(count_text)
    return counts


def check_breached_password(password: str) -> tuple[str, int | None]:
    """Trả về (status, count): matched / not_found / unavailable."""
    prefix, suffix = split_sha1_for_lookup(password)
    try:
        counts = fetch_range_counts(prefix)
    except (HTTPError, URLError, TimeoutError, OSError, ValueError,
            UnicodeError):
        # Không log mật khẩu, digest, prefix/suffix hay raw response.
        return "unavailable", None

    count = counts.get(suffix, 0)
    if count > 0:
        return "matched", count
    return "not_found", 0
```

Trong code này:

1. `hashlib.sha1` được dùng **duy nhất để tạo chỉ mục tra cứu**. **Tuyệt đối không lưu `digest` này trong cột `password_hash`**.
2. `RANGE_API + prefix` là request duy nhất; 35 ký tự còn lại **chỉ tồn tại ở ứng dụng**.
3. `Add-Padding: true` có thể đưa vào những dòng `count=0`; do đó chỉ kết luận **matched** nếu count dương.
4. Có kiểm tra độ dài, kiểu dữ liệu và giới hạn thời gian, nên phản hồi lỗi không bị nhầm thành **not found**.
5. `unavailable` là trạng thái riêng, không được tự coi là `not_found`; quyết định có tiếp tục tạo mật khẩu hay không thuộc chính sách sản phẩm.
6. Parser cố ý bảo thủ và chỉ chấp nhận dữ liệu ASCII/hình thức dự kiến. Khi nâng phiên bản API hoặc thay nhà cung cấp, phải kiểm tra hợp đồng và test tương thích.
7. Thư viện HTTP và TLS của môi trường cần được cấu hình/duy trì phù hợp. Không tắt xác minh chứng chỉ TLS để “sửa lỗi kết nối”.

### 7.1. Kiểm thử tách prefix và suffix mà không gọi mạng

```python
# Chỉ dùng một chuỗi giả lập, không lấy mật khẩu người dùng thật.
sample = "password-policy-demo-only!"
prefix, suffix = split_sha1_for_lookup(sample)

assert len(prefix) == 5
assert len(suffix) == 35
assert PREFIX_PATTERN.fullmatch(prefix)
assert SUFFIX_PATTERN.fullmatch(suffix)
assert len(prefix + suffix) == 40
```

**Không** chụp màn hình hay ghi log `prefix`, `suffix`, full SHA-1 của mật khẩu thật trong môi trường production. Những biến này tồn tại trong bộ nhớ của luồng kiểm tra và nên bị loại khỏi telemetry.

### 7.2. Kiểm thử match bằng dữ liệu giả, không phụ thuộc provider

```python
# Minh họa so sánh bằng suffix có sẵn cục bộ.
candidate = "exercise-only-not-a-real-password"
prefix, suffix = split_sha1_for_lookup(candidate)

fake_range = {
    suffix: 7,  # Trong bài tập giả định corpus đã ghi nhận 7 lần.
    "0" * 35: 0,  # Dòng padding có count bằng 0.
}

assert fake_range.get(suffix, 0) > 0
assert fake_range.get("0" * 35, 0) == 0
```

Khi test integration thật, nên **mock HTTP response** hoặc dùng môi trường được phê duyệt; không gửi hàng nghìn request tới dịch vụ công khai và không ghi nhận hash của mật khẩu người dùng thật vào fixture.

### 7.3. Tại sao không chuyển toàn bộ logic sang frontend tùy tiện?

Tra cứu ở browser giảm việc backend phải gọi bên thứ ba theo user, nhưng API provider có thể nhìn thấy **IP và metadata client**, và JavaScript phía client có nguy cơ bị ảnh hưởng bởi third-party scripts/XSS. Nếu ứng dụng vốn nhận mật khẩu ở backend để tạo hash, server-side lookup dưới kiểm soát tổ chức thường dễ áp đặt chính sách và cache hơn.

Điều này **không có nghĩa frontend check luôn sai**. Chọn nơi thực hiện theo **threat model**, bảo vệ HTTPS, CSP, chống XSS, quyền riêng tư và chính sách dữ liệu; đặc biệt cần **kiểm tra server-side hoặc cơ chế không thể bị bypass** khi quyết định từ chối mật khẩu mới.

## 8. Tích hợp vào đăng ký, đổi và reset mật khẩu

### 8.1. Đăng ký tài khoản

Với mật khẩu người dùng **tự chọn**:

1. Nhận mật khẩu qua HTTPS, kiểm tra kích thước/encoding/chính sách hợp lý.
2. Tra corpus mật khẩu bị lộ qua phương pháp được duyệt.
3. Nếu **matched**, từ chối mật khẩu và gợi ý một mật khẩu dài, duy nhất, khó đoán; không công khai full SHA-1/count không cần thiết.
4. Nếu **not found**, tiếp tục chính sách khác (blocklist nội bộ, quy tắc độ dài, kiểm tra xác nhận, v.v.).
5. Chỉ khi mật khẩu được chấp nhận, hash bằng **Argon2id** (hoặc KDF được phê duyệt) với **salt mới** và cost phù hợp, rồi lưu verifier.
6. Ghi audit result an toàn, không ghi mật khẩu.

Đừng dùng kết quả `not_found` để bỏ qua tất cả kiểm tra khác hoặc tuyên bố mật khẩu không thể bị đoán.

### 8.2. Đổi mật khẩu

Khi người dùng đổi mật khẩu đang đăng nhập, phải xác thực chủ thể theo chính sách (ví dụ reauthentication hoặc MFA tùy rủi ro), kiểm tra mật khẩu mới **trước khi thay đổi verifier**, rồi commit thay đổi và thực hiện session policy. Không gửi mật khẩu hiện tại của người dùng ra dịch vụ tra cứu chỉ vì cần verify: password KDF verify cũ và kiểm tra breached của **mật khẩu mới** là hai bước khác nhau.

Nếu kiểm tra bị gián đoạn, không được bỏ qua một cách âm thầm rồi thông báo “mật khẩu đã vượt mọi kiểm tra”. Quyết định fail-open/fail-closed được mô tả riêng ở phần chính sách lỗi.

### 8.3. Reset mật khẩu

Sau khi xác minh **reset token** và quyền sử dụng token, mật khẩu mới cũng cần được kiểm tra breached passwords trước khi commit password hash. Nếu mật khẩu bị từ chối, không nên **tiêu thụ token reset** khi chưa thay đổi mật khẩu thành công; xử lý atomically để tránh người dùng bị khóa ngoài vì một lần nhập không đạt chính sách.

Đổi mật khẩu thành công phải tạo **hash mới với salt riêng**, đánh dấu reset token đã dùng, áp dụng quyết định thu hồi phiên và gửi **thông báo sau khi commit**. Việc kiểm tra corpus không thay thế bảo vệ reset token bằng entropy cao, TTL và giới hạn dùng một lần.

### 8.4. Kiểm tra lúc đăng nhập có phải luôn cần không?

Không nhất thiết. Gọi dịch vụ bên ngoài mỗi lần login sẽ:

- Làm tăng **độ trễ và phụ thuộc vào bên thứ ba**, tạo điểm nghẽn/DoS.
- Có thể làm lộ tiền tố SHA-1 của mật khẩu đang sử dụng theo tần suất đăng nhập.
- Gặp vấn đề riêng tư vì mật khẩu đúng được kiểm tra lặp lại; kẻ quan sát có thể liên kết các lần truy vấn.
- Gây khó xử với mật khẩu legacy đã biết trong corpus nhưng người dùng vẫn cần vào tài khoản để thay đổi.

Ưu tiên kiểm tra **khi đặt/chọn mật khẩu mới**. Với trường hợp hệ thống cần đánh giá tài khoản cũ theo chính sách, có thể xem xét **đánh dấu yêu cầu đổi mật khẩu sau khi xác minh hợp lệ**, phát hiện rủi ro hoặc quy trình bước-up được phê duyệt. Không nhất thiết kiểm tra mọi lần đăng nhập và không tự khóa hàng loạt tài khoản chỉ từ dữ liệu corpus không đủ ngữ cảnh.

## 9. Độ tin cậy, cache và chính sách khi dịch vụ không sẵn sàng

### 9.1. Dùng cache theo prefix — không cache theo mật khẩu

Response của range API gắn với **prefix 5 hex**, nên có thể lưu trong cache ở server để giảm latency và lượng request outbound.

| Điều nên làm | Điều nên tránh |
| --- | --- |
| Cache danh sách suffix/count theo **prefix** có TTL rõ ràng | Cache raw password, full SHA-1 hoặc mapping **account → prefix** |
| Bảo vệ cache, hạn chế quyền đọc/xuất dữ liệu | Đưa danh sách vào log, public dashboard hoặc trace |
| Giới hạn dung lượng, timeout, số request song song | Tạo request mới mỗi lần mà không có throttle/circuit breaker |
| Đặt chính sách làm mới corpus để không dùng dữ liệu quá cũ | Coi cache tồn tại mãi là bằng chứng luôn cập nhật |
| Đo hit/miss và tỷ lệ lỗi **không kèm mật khẩu** | Metrics label chứa prefix/suffix hoặc identifier người dùng |

**Lưu ý:** Cache theo prefix có thể bao gồm các suffix của nhiều mật khẩu; đây là dữ liệu corpus vốn có thể công khai, nhưng liên kết nó với user/account hoặc giữ log truy cập cache sẽ tạo rủi ro mới. Thiết lập retention và quyền truy cập dựa trên đánh giá riêng tư.

### 9.2. Timeout, rate limiting và circuit breaker

Gọi dịch vụ bên ngoài cần có **timeout hữu hạn**, giới hạn concurrency và retry có backoff trong ngân sách hợp lý; tránh cố gọi lại vô hạn trong request đăng ký/reset. Cân nhắc cache, queue hoặc offline fallback nếu nhu cầu xác minh thường xuyên và đáng tin cậy.

**Không** cho người dùng gửi prefix tùy ý vào một endpoint nội bộ để khiến server hoạt động như proxy truy vấn không giới hạn. Endpoint đặt mật khẩu cần rate limiting theo actor/flow, nhưng không được log giá trị mật khẩu hoặc SHA-1 đầy đủ.

### 9.3. Ba trạng thái, không phải một boolean

Một lời gọi tra cứu phải phân biệt:

```text
MATCHED      : Có trong corpus, số lần ghi nhận dương.
NOT_FOUND    : Không tìm thấy trong corpus được tra.
UNAVAILABLE  : Không có kết quả đáng tin vì timeout/HTTP lỗi/response lỗi.
```

| Trạng thái | Hướng xử lý phổ biến khi đặt mật khẩu mới | Lý do |
| --- | --- | --- |
| `MATCHED` | **Từ chối** và yêu cầu chọn mật khẩu khác | Đã có bằng chứng mật khẩu xuất hiện trong tập dữ liệu bị lộ |
| `NOT_FOUND` | Tiếp tục các kiểm tra khác | Không thấy trong tập dữ liệu, **không bảo đảm an toàn tuyệt đối** |
| `UNAVAILABLE` | Thông báo chưa hoàn tất kiểm tra hoặc áp dụng fallback đã được phê duyệt | **Không được đánh đồng với NOT_FOUND** |

Chính sách `UNAVAILABLE` phụ thuộc mức độ rủi ro:

- **Fail closed** khi kiểm tra breached là bắt buộc đối với mật khẩu mới: yêu cầu thử lại sau, có thời hạn và cách khôi phục hợp lý.
- **Fallback offline/secondary được phê duyệt** nếu hệ thống có dữ liệu đủ cập nhật, kiểm soát và log outcome minh bạch.
- **Fail open có kiểm soát** ở một số ngữ cảnh được chấp nhận rủi ro: đánh dấu check chưa hoàn tất, dựa vào chính sách còn lại và có kế hoạch xử lý; không nói “đã kiểm tra và an toàn”.

Không có một đáp án phù hợp cho mọi hệ thống; lựa chọn phải được quyết định trước dựa vào nghĩa vụ bảo mật, yêu cầu sẵn sàng và UX, không tự thay đổi âm thầm khi API lỗi.

## 10. Kết hợp với những cơ chế bảo vệ khác

| Biện pháp | Bảo vệ chủ yếu trước điều gì? | Tại sao vẫn cần dù đã check breached? |
| --- | --- | --- |
| Password KDF + salt | Dò đoán mật khẩu **ngoại tuyến** khi DB hash bị sao chép | Corpus không làm cho việc lưu SHA-1/MD5 trực tiếp trở nên an toàn |
| Mật khẩu dài, duy nhất/password manager | Đoán dựa trên thói quen và tái sử dụng | Không tìm thấy trong corpus không có nghĩa mật khẩu khó đoán |
| MFA/passkeys | Ngăn truy cập dù mật khẩu bị lộ/đánh cắp | Dịch vụ check không chặn kẻ đã có mật khẩu đúng |
| Rate limiting và phát hiện abuse | Thử đoán trực tuyến, credential stuffing | KDF và corpus check không thay được kiểm soát API login |
| Password reset an toàn | Khôi phục quyền khi mất/đổi thông tin xác thực | Check breached không bảo vệ reset token bị lộ |
| Audit và cảnh báo | Truy vết đăng nhập/thay đổi xác thực | Dò đoán ngoại tuyến không hiện trong event login |
| Bảo vệ DB/backup | Giảm khả năng trộm password verifier | Dữ liệu bị lấy đi vẫn có thể bị thử offline dù cost cao |

Khi xây hệ thống mới, Argon2id thường là lựa chọn ưu tiên nếu phù hợp hạ tầng và yêu cầu; nếu phải dùng bcrypt, scrypt hay PBKDF2 thì chọn thuật toán và cost được phê duyệt. **Số lần xuất hiện trong corpus** không thay thế đánh giá độ mạnh mật khẩu hoặc lựa chọn password hashing.

## 11. Tình huống vận hành và các giới hạn thực tế

### 11.1. Người dùng nhận cảnh báo “mật khẩu đã xuất hiện”

Thông điệp cần hướng đến hành động: “Mật khẩu này đã xuất hiện trong một tập dữ liệu rò rỉ; hãy chọn mật khẩu mới, duy nhất và khó đoán.” Tránh gọi người dùng là bất cẩn hoặc khẳng định tài khoản bị hack. Nếu đang đổi mật khẩu, đừng tiêu thụ reset token hoặc ghi hash mới khi người dùng chưa chọn mật khẩu đạt chính sách.

### 11.2. Một mật khẩu có count rất lớn

Một `COUNT` cao cho thấy dữ liệu tương ứng thường xuất hiện trong corpus được tra, nhưng không phải xác suất thống kê chính xác bị chiếm. Trong chính sách **blocklist**, chỉ cần `count > 0` đã đủ để từ chối mật khẩu; không cần in số đếm hoặc dùng ngưỡng tùy tiện như `count > 1000` mới xem là rủi ro.

### 11.3. Unicode và passphrase dài

Tính SHA-1 từ **byte input nhất quán với quy tắc mật khẩu**. Một chuỗi ký tự có thể có nhiều cách biểu diễn Unicode khác nhau; nếu một hệ thống normalize ở bước tạo hash nhưng không normalize khi lookup, hai bước có thể kiểm tra/lưu hai chuỗi khác nhau. Đừng tự cắt passphrase để khớp giới hạn cũ của bcrypt, vì sẽ làm bỏ sót rủi ro và thay đổi ý nghĩa mật khẩu. Đặt giới hạn kích thước byte hợp lý để tránh DoS nhưng cho phép passphrase đủ dài.

### 11.4. Một tài khoản legacy có mật khẩu thuộc corpus

Kết quả đó không phải bằng chứng tài khoản đã bị truy cập trái phép. Với các tài khoản cũ, có thể triển khai thông báo đổi mật khẩu theo rủi ro hoặc buộc reset theo chính sách được phê duyệt, kết hợp MFA/passkeys. **Không** ghi full SHA-1 của mật khẩu cũ hoặc password hash vào audit để lưu bằng chứng.

### 11.5. Dịch vụ ngoài thay đổi hoặc không khả dụng

Không tự chuyển sang gửi password rõ hay full hash cho một API khác để “có kết quả nhanh”. Mọi fallback phải có mô hình riêng tư tương đương, contract được kiểm thử và quyết định policy rõ ràng. Nếu cần khả năng hoạt động offline, đồng bộ corpus có nguồn gốc hợp lệ, cơ chế cập nhật và kiểm soát truy cập/retention.

## 12. Những hiểu lầm phổ biến

| Hiểu lầm | Giải thích đúng |
| --- | --- |
| “k-anonymity nghĩa là provider không biết gì về request.” | Provider vẫn thấy prefix và metadata kết nối; có thể liên kết theo thời gian/IP. |
| “5 ký tự đầu nghĩa là 5 bit.” | 5 ký tự **hex** = 20 bit, còn 35 hex = 140 bit. |
| “Có 2^20 tiền tố, vậy mọi query đều ẩn trong hơn một triệu mật khẩu.” | 2^20 là số tiền tố, không phải số mật khẩu chung nhóm. |
| “Gửi full SHA-1 thay password là an toàn tương đương range lookup.” | Full SHA-1 có thể đối chiếu thẳng với corpus/dictionary; range lookup chỉ gửi prefix. |
| “SHA-1 dùng để tra cứu nên dùng luôn SHA-1 lưu mật khẩu.” | Sai. Lưu mật khẩu cần KDF chậm/memory-hard phù hợp với salt/cost. |
| “Không thấy trong API nghĩa là mật khẩu chưa từng bị lộ.” | Chỉ không thấy trong tập dữ liệu hiện có; nguồn chưa ghi nhận vẫn tồn tại. |
| “Count càng cao thì chắc chắn tài khoản của tôi đã bị hack.” | Count là số liệu corpus của mật khẩu, không xác minh việc chiếm account cụ thể. |
| “Có suffix trong response là match, không cần xem count.” | Padding có thể tạo suffix giả với **count=0**. |
| “HTTPS bảo đảm không có dấu vết.” | Dịch vụ vẫn nhận prefix; log/telemetry của ứng dụng có thể làm lộ dữ liệu nếu sai. |
| “Có thể cache `account_id → SHA1(password)` để đỡ gọi lại.” | Tạo kho fingerprint nhạy cảm, trái mục đích giảm thiểu dữ liệu. |
| “Lỗi HTTP nên trả not found.” | Lỗi phải là trạng thái **unavailable** riêng. |
| “Kiểm tra breached mỗi lần login luôn tốt hơn.” | Tăng rủi ro riêng tư, độ trễ và dependency; thường ưu tiên lúc đặt mật khẩu mới. |
| “Blocklist thay thế MFA/rate limiter.” | Không; credential stuffing và tấn công trực tuyến vẫn cần lớp khác. |
| “Chỉ frontend kiểm tra là đủ để enforce chính sách.” | Client có thể bị bypass; quyết định bảo mật cần enforcement đáng tin cậy. |

## 13. Bài tập có lời giải

### Bài 1 — Tách SHA-1

**Đề:** SHA-1 có 160 bit, thường biểu diễn bằng 40 ký tự hex. Nếu lấy 5 ký tự đầu làm prefix thì còn bao nhiêu ký tự/bit cho suffix?

**Lời giải:** `40-5=35` ký tự hex = **140 bit**. Prefix 5 ký tự hex = 20 bit. Chỉ gửi prefix khi gọi range API.

### Bài 2 — Không gian prefix

**Đề:** Có bao nhiêu prefix khác nhau gồm 5 ký tự hexadecimal?

**Lời giải:** `16^5 = 2^20 = 1.048.576`. Đây là số **prefix có thể có**, không phải số mật khẩu cùng nhóm một prefix.

### Bài 3 — Matched và padded

**Đề:** Response có suffix đúng bằng suffix local, nhưng `count=0`. Ứng dụng có được kết luận mật khẩu nằm trong corpus không?

**Lời giải:** **Không.** Với response có padding, count bằng 0 là mục mô phỏng hoặc không có số lần ghi nhận dương. Chỉ kết luận **matched** khi suffix trùng **và** count dương.

### Bài 4 — Một lần lookup bị timeout

**Đề:** Backend gọi range API và timeout. Một dev viết `except Exception: return False` rồi xem mật khẩu chưa lộ. Có vấn đề gì?

**Lời giải:** Có. Timeout không đồng nghĩa mật khẩu không có trong dữ liệu. Phải trả **UNAVAILABLE**, dùng chính sách fail-closed/fallback/fail-open được phê duyệt, không báo `NOT_FOUND` hay “an toàn”.

### Bài 5 — Mật khẩu không xuất hiện

**Đề:** Người dùng nhập một mật khẩu ngắn, dễ đoán nhưng không tìm thấy trong corpus. Có nên cho qua mọi kiểm tra?

**Lời giải:** **Không.** Kiểm tra breached không thay độ dài/chính sách mật khẩu hợp lý. `NOT_FOUND` không chứng minh đủ entropy, duy nhất hoặc chưa từng lộ.

### Bài 6 — Client gửi full digest

**Đề:** Một ứng dụng gửi `SHA1(password)` đủ 40 ký tự hex đến bên thứ ba vì nghĩ như vậy đã che được mật khẩu. Vì sao làm mất lợi ích của range lookup?

**Lời giải:** Full hash có thể so trực tiếp với corpus/dictionary, tiết lộ giá trị hash của ứng viên. Mô hình range lookup chỉ gửi **5 ký tự hex đầu** và đối chiếu 35 ký tự cuối **tại chỗ**.

### Bài 7 — Đăng nhập liên tục và riêng tư

**Đề:** Có nên gửi prefix của mật khẩu đúng ra API mỗi lần đăng nhập, kể cả khi cùng tài khoản đăng nhập hàng chục lần/ngày?

**Lời giải:** Không nên mặc định. Tăng truy vấn, độ trễ/dependency và khả năng liên kết prefix theo IP/thời gian. Thường kiểm tra khi **đặt/chọn mật khẩu mới**; xử lý tài khoản legacy theo chính sách rủi ro được duyệt.

### Bài 8 — Cache và dữ liệu nhạy cảm

**Đề:** Cache nào phù hợp hơn: `prefix → suffix/count list` hay `account_id → full SHA-1(password)`?

**Lời giải:** Cache theo **prefix** có TTL và quyền phù hợp giúp giảm số request mà không xây kho fingerprint mật khẩu theo tài khoản. Không lưu password hoặc full SHA-1 trong cache/audit.

### Bài 9 — Reset mật khẩu bị từ chối bởi corpus

**Đề:** Người dùng mở reset link hợp lệ, nhập mật khẩu mới thuộc corpus bị lộ. Ứng dụng từ chối mật khẩu nhưng đánh dấu reset token đã dùng. Đây là thiết kế tốt?

**Lời giải:** **Không.** Không nên tiêu thụ token trước khi reset thành công. Phải cho nhập lại trong phạm vi TTL/chính sách và tiêu thụ token **nguyên tử với việc commit password hash mới**.

### Bài 10 — Vì sao k-anonymity không bằng riêng tư tuyệt đối?

**Đề:** Dịch vụ chỉ nhận prefix 5 hex, vậy có thể khẳng định không ai suy đoán được mật khẩu hoặc liên kết request với một người?

**Lời giải:** Không. Prefix vẫn thu hẹp tập ứng viên theo SHA-1; provider có thể biết IP/timing và một số dữ liệu kết nối. Padding giảm tín hiệu qua kích thước response nhưng không xóa metadata. Cần giới hạn log, TLS, chính sách riêng tư và cân nhắc corpus offline khi yêu cầu cao.

## 14. Checklist triển khai và tiêu chí hoàn thành

- [ ] Phân biệt mật khẩu **xuất hiện trong corpus** với bằng chứng tài khoản cụ thể bị xâm nhập.
- [ ] SHA-1 chỉ dùng làm **lookup fingerprint cục bộ**, không dùng làm password hash lưu.
- [ ] Tách đúng **5 ký tự hex prefix / 35 ký tự hex suffix**, chỉ gửi prefix.
- [ ] Gọi HTTPS và kiểm tra TLS; không cho provider nhận mật khẩu, full SHA-1, suffix, email hoặc account ID.
- [ ] Parse `SUFFIX:COUNT` có kiểm tra định dạng, kích thước, timeout, lỗi provider và giá trị count dương.
- [ ] Nếu dùng `Add-Padding: true`, loại các mục `count=0` khỏi kết luận matched.
- [ ] Không coi `NOT_FOUND` là chứng minh an toàn tuyệt đối hoặc `UNAVAILABLE` là `NOT_FOUND`.
- [ ] Chính sách xử lý `UNAVAILABLE` được phê duyệt và không downgrade âm thầm.
- [ ] Kiểm tra khi **đăng ký/đổi/reset mật khẩu** theo chính sách; tránh gọi provider vô tội vạ trên mọi login.
- [ ] Nếu dùng frontend lookup, có biện pháp enforcement ở nơi client không thể bypass.
- [ ] Cache theo prefix có TTL, quyền truy cập và capacity; không cache hoặc log theo mapping tài khoản → fingerprint.
- [ ] Chuẩn hóa/mã hóa đầu vào **nhất quán với mật khẩu được lưu/verify**, không tự trim/lowercase/cắt byte.
- [ ] Khi chấp nhận mật khẩu, lưu verifier bằng Argon2id hoặc KDF được phê duyệt, salt mới và cost thích hợp.
- [ ] Có rate limiting, chống credential stuffing, MFA/passkeys và bảo vệ DB/backup.
- [ ] Audit/metrics chỉ chứa kết quả/mã lỗi an toàn; không có password, digest/suffix hoặc response raw.
- [ ] Kiểm thử `MATCHED`, `NOT_FOUND`, `UNAVAILABLE`, padding zero, response hỏng, timeout, Unicode và concurrent request.
- [ ] Rà soát dữ liệu corpus, độ mới, dependency và chính sách riêng tư theo nhu cầu hệ thống.

**Tiêu chí hoàn thành:** Bạn giải thích và triển khai được **tra cứu k-anonymity theo hash range**: tính SHA-1 của mật khẩu **cục bộ**, gửi **5 ký tự hex đầu** qua HTTPS, so **35 ký tự hex cuối** trên response `SUFFIX:COUNT`, xử lý padding và lỗi độc lập, bảo vệ quyền riêng tư; đồng thời kết hợp kết quả đúng cách với chính sách mật khẩu, reset/đổi mật khẩu, password KDF an toàn, rate limiting và MFA.

### Tài liệu tham khảo

- [Have I Been Pwned — API documentation, Pwned Passwords](https://haveibeenpwned.com/API/v3#PwnedPasswords): range search, định dạng suffix/count, padding và cách tra cứu.
- [Pwned Passwords — thông tin dịch vụ](https://haveibeenpwned.com/Passwords): mục đích kiểm tra mật khẩu từng xuất hiện trong dữ liệu rò rỉ.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): chính sách xác thực, giảm enumeration và bảo vệ login.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password KDF, salt, cost và bảo vệ dữ liệu lưu.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): các nguyên tắc về lựa chọn và kiểm tra mật khẩu, đối chiếu với blocklist.
- [Python hashlib](https://docs.python.org/3/library/hashlib.html): API SHA-1 phục vụ tra cứu; không dùng hash nhanh trực tiếp làm verifier.
