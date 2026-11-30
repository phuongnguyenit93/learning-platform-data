# Không gửi mật khẩu rõ khi kiểm tra mật khẩu bị lộ

## 1. Mục tiêu và phạm vi của bài học

Trong chương **Mật khẩu bị lộ**, bài **“Không gửi mật khẩu rõ”** tập trung vào một nguyên tắc thiết kế rất quan trọng: **khi kiểm tra xem mật khẩu người dùng chọn đã xuất hiện trong những bộ dữ liệu rò rỉ hay chưa, không chuyển mật khẩu nguyên văn đến một dịch vụ tra cứu bên thứ ba**.

Tính năng kiểm tra mật khẩu bị lộ (*breached-password screening*) thường được thêm vào luồng đăng ký, đổi mật khẩu hoặc đặt lại mật khẩu. Mục tiêu là ngăn người dùng chọn lại những chuỗi đã được biết rộng rãi trong các vụ lộ dữ liệu. Nếu triển khai sơ suất, chính tính năng bảo vệ này lại trở thành **nơi rò rỉ mật khẩu**: gửi password cho API ngoài, ghi password vào log, cho SDK theo dõi biểu mẫu đọc input hoặc đưa password vào URL.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, người học cần hiểu cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt và chi phí tính toán phù hợp, nâng cấp hash và bảo vệ luồng đăng nhập. Kiểm tra mật khẩu bị lộ là **một lớp phòng vệ bổ sung cho chất lượng mật khẩu**, không thay thế password KDF hoặc các cơ chế xác thực khác.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **gửi password qua TLS tới máy chủ xác thực của chính ứng dụng** với **gửi password cho dịch vụ tra cứu bên thứ ba**.
2. Nhận diện các đường rò rỉ mật khẩu qua HTTP, URL, log, SDK, telemetry, trình duyệt và nhà cung cấp bên ngoài.
3. So sánh hai cách kiểm tra: **danh sách mật khẩu bị lộ lưu cục bộ** và **truy vấn phạm vi theo tiền tố hash (*range/k-anonymity-style lookup*)**.
4. Giải thích vì sao chỉ gửi một **prefix SHA-1** khác với gửi toàn bộ mật khẩu hoặc toàn bộ hash, nhưng **vẫn không phải bảo đảm zero-knowledge**.
5. Viết logic đối chiếu suffix **ở phía tin cậy**, không xuất mật khẩu hoặc toàn bộ digest ra ngoài.
6. Xác định chính sách xử lý kết quả dương tính, âm tính, dữ liệu không cập nhật hoặc dịch vụ tra cứu lỗi.
7. Tích hợp kết quả screening với **Argon2id, bcrypt, scrypt hoặc PBKDF2**, giữ nguyên yêu cầu salt ngẫu nhiên và quản lý hash.
8. Xây dựng checklist kiểm thử quyền riêng tư và khả năng chống lạm dụng.

## 2. “Không gửi mật khẩu rõ” không có nghĩa “mật khẩu không bao giờ đi qua mạng”

Cần đặt ranh giới tin cậy chính xác để tránh một khẩu hiệu bảo mật bị hiểu sai.

Trong cơ chế xác thực mật khẩu thông thường, người dùng nhập mật khẩu ở ứng dụng và **gửi nó qua HTTPS/TLS tới backend xác thực được tin cậy**. Backend cần nhận password ứng viên để:

- Tính hoặc xác minh password KDF.
- Kiểm tra mật khẩu mới có đáp ứng chính sách hay không.
- Nếu được thiết kế, kiểm tra mật khẩu mới có nằm trong dữ liệu đã lộ hay không.
- Khi tạo credential mới, sinh salt mới và lưu password hash.

Điều bị cấm trong phạm vi bài này là **đưa nguyên văn password ra khỏi luồng xác thực được kiểm soát**, đặc biệt tới API công khai, nhà cung cấp phân tích, bộ công cụ hỗ trợ khách hàng, hệ thống log hoặc endpoint không đủ thẩm quyền.

| Luồng dữ liệu | Đánh giá | Lý do |
|---|---|---|
| Client → **Auth backend được tin cậy** qua HTTPS, bằng request body được bảo vệ | Hợp lý trong hệ thống mật khẩu truyền thống | Backend phải kiểm tra password ứng viên; cần tránh log và bảo vệ TLS |
| Auth backend → **dịch vụ tra cứu rò rỉ bên ngoài**, gửi nguyên văn password | **Không chấp nhận** | Bên thứ ba có thể thu thập, lưu, bị xâm nhập hoặc xử lý ngoài mục đích |
| Client → API tra cứu bên thứ ba, gửi password trực tiếp | **Không chấp nhận** | Lộ password và liên kết với IP/trình duyệt |
| Backend → API tra cứu, gửi **toàn bộ SHA-1/SHA-256(password)** | Không nên coi là ẩn danh an toàn | Digest nhanh không có salt của password yếu có thể bị đoán từ điển ngoại tuyến |
| Backend → dịch vụ range lookup, chỉ gửi **prefix hash ngắn** theo giao thức đã đánh giá | Có thể là phương án giảm tiết lộ | Vẫn lộ prefix và metadata truy vấn; cần biện pháp quyền riêng tư |
| Backend → danh sách bị lộ đã tải và lưu trong hạ tầng được kiểm soát | Phương án giảm việc gửi dữ liệu ứng viên ra ngoài | Phải bảo vệ bộ dữ liệu, kiểm soát cập nhật và khả năng vận hành |

**Không nên** tự băm password ở frontend rồi gửi **chỉ một hash tĩnh** cho server và khẳng định “không gửi mật khẩu rõ nên an toàn”. Nếu backend chấp nhận hash tĩnh đó như bằng chứng đăng nhập, nó có thể trở thành **password-equivalent credential**: người có hash có thể tái sử dụng nó. Muốn thiết kế giao thức không để server nhận password theo nghĩa mật khẩu truyền thống, cần giao thức được kiểm chứng riêng (ví dụ PAKE phù hợp) hoặc chuyển sang passkey, không tự phát minh quy trình `hash(password)` trên trình duyệt.

## 3. Mô hình đe dọa: tính năng chống rò rỉ có thể làm rò rỉ thêm

### 3.1. Ba loại đối thủ

**Đối thủ thứ nhất: bên ngoài quan sát mạng.** TLS giúp ngăn người không có quyền trên đường truyền đọc nội dung HTTP, nhưng không che mọi metadata kết nối và không bảo vệ dữ liệu tại endpoint nhận.

**Đối thủ thứ hai: bên nhận dữ liệu quá mức.** Nhà cung cấp kiểm tra password hoặc SDK bên thứ ba nếu được gửi password có thể nhận, ghi, liên kết với IP/thời gian và chịu rủi ro bị xâm nhập. Chính sách bảo mật của nhà cung cấp không thay thế nguyên tắc **không gửi bí mật không cần thiết**.

**Đối thủ thứ ba: nguồn rò rỉ bên trong.** Proxy, access log, APM, error tracking, session replay, screenshot, crash dump hoặc công cụ support có thể giữ bản sao password nếu ứng dụng gửi/ghi sai.

```mermaid
flowchart TD
    A["Người dùng chọn mật khẩu"]
    B["Auth service tin cậy"]
    C["Kiểm tra password policy"]
    D["Kiểm tra danh sách bị lộ"]
    E["Tạo password hash bằng KDF + salt mới"]
    F["Kho credential: chỉ lưu hash và metadata"]
    G["API / SDK bên thứ ba nhận password rõ"]
    H["Log / telemetry chứa password"]
    A --> B --> C --> D --> E --> F
    B -. "KHÔNG gửi password" .-> G
    B -. "KHÔNG log password" .-> H
```

Sơ đồ mô tả luồng **thiết kế đúng**, trong đó các đường nét đứt là đường **không được xảy ra**. Ngoài backend, chính trang nhập mật khẩu cũng phải kiểm soát script bên thứ ba có khả năng đọc input trước khi dữ liệu được gửi qua TLS.

### 3.2. Vì sao TLS không giải quyết được việc gửi sai nơi?

HTTPS/TLS bảo vệ dữ liệu **trên đường truyền** giữa hai đầu mối đã kết nối. Nếu ứng dụng gửi password tới đúng nhà cung cấp nhưng **nhà cung cấp không cần password nguyên văn**, thì dữ liệu vẫn được giải mã tại endpoint đó; nó có thể đi vào log, bộ nhớ hoặc hệ thống xử lý của bên nhận.

Ví dụ sai về mặt kiến trúc:

```text
# MÃ GIẢ SAI — KHÔNG TRIỂN KHAI
POST https://third-party.example/check-password
Content-Type: application/json

{"password": "<plaintext-password>"}
```

Thay HTTP bằng HTTPS trong ví dụ trên **không làm yêu cầu gửi password nguyên văn trở nên phù hợp**. Bí mật vẫn đã vượt ranh giới tin cậy mà không cần thiết.

### 3.3. Những dữ liệu khác cũng phải bảo vệ

Ngoài password nguyên văn:

- **Toàn bộ digest nhanh không có salt của password** có thể dễ bị đoán khi password phổ biến.
- **Prefix hash** có thể tiết lộ thông tin một phần và bị liên kết với metadata truy vấn.
- **Access token, session cookie, reset token, OTP và recovery code** là các bí mật khác cần kiểm soát riêng.
- **Password hash đã lưu** theo KDF chuyên dụng không nên được công bố ra ngoài: một bản dump có thể bị dò đoán ngoại tuyến.
- **ID người dùng, email và IP** có thể làm tăng khả năng liên kết một lần tra cứu với một cá nhân.

Nguyên tắc là **tối thiểu hóa cả giá trị lẫn metadata gửi ra bên ngoài**, không chỉ tránh một trường tên `password`.

## 4. Hai hướng kiểm tra mật khẩu đã lộ

Có nhiều kiến trúc, nhưng hai hướng được dùng rộng rãi là **screening tại hạ tầng của mình** và **truy vấn phạm vi theo prefix**.

| Tiêu chí | Danh sách bị lộ lưu cục bộ | Range lookup chỉ gửi prefix |
|---|---|---|
| Password rời khỏi Auth service? | Không cần | Không cần |
| Thông tin gửi cho nhà cung cấp mỗi lần kiểm tra? | Không có ở thời điểm tra cứu | Prefix hash cùng metadata kết nối |
| Kết nối runtime tới bên thứ ba | Không bắt buộc | Có, trừ khi dùng cache/proxy cục bộ |
| Vận hành dữ liệu | Tải, cập nhật, xác minh nguồn và lưu trữ danh sách | Quản lý HTTP client, TLS, timeout, cache và sự cố |
| Khả năng đối chiếu | Toàn bộ tập dữ liệu cục bộ trong phạm vi phiên bản đã tải | Phụ thuộc dữ liệu và phản hồi của nguồn được chọn |
| Quyền riêng tư | Giảm việc tiết lộ truy vấn trực tuyến | Giảm tiết lộ so với gửi nguyên văn, **không phải zero-knowledge** |
| Giới hạn quan trọng | Dung lượng, độ mới, quyền truy cập kho dữ liệu | Prefix leakage, rate limit, gián đoạn mạng, logger URL |

Với môi trường nhạy cảm hoặc yêu cầu không để bất kỳ thông tin ứng viên nào đi ra bên ngoài, **kiểm tra cục bộ** thường dễ đáp ứng ranh giới quyền riêng tư hơn. Với dịch vụ vừa và nhỏ, mô hình range lookup có thể thuận tiện, nhưng vẫn cần đánh giá dữ liệu tiết lộ và điều khoản sử dụng của nhà cung cấp.

### 4.1. Tra cứu cục bộ

Auth service hoặc một dịch vụ nội bộ được tin cậy có thể duy trì tập dữ liệu mật khẩu bị lộ và so khớp **tại chỗ**. Cách lưu có thể là tập digest, chỉ mục, hoặc bộ lọc xác suất dùng kết hợp với kiểm tra khẳng định.

- Nếu dùng **Bloom filter**, một kết quả “có thể tồn tại” có thể là *false positive*; nếu mục tiêu là chặn chắc chắn, cần xác minh thêm với nguồn chính xác hoặc có chính sách giải quyết.
- Nếu chỉ dùng danh sách mật khẩu phổ biến nhỏ, không được quảng bá rằng đã kiểm tra mọi dữ liệu bị lộ.
- Bộ dữ liệu cần nguồn được phép sử dụng, quản lý cập nhật, kiểm tra tính toàn vẹn và quyền truy cập.
- Tránh tải hoặc lưu **danh sách plaintext password bị lộ** trên máy developer hoặc kho không có kiểm soát. Có thể dùng dạng digest/index thích hợp và bảo vệ pipeline nhập dữ liệu.
- Nếu dữ liệu chứa thông tin nhạy cảm khác gắn với người dùng, cần đánh giá quyền riêng tư và mục đích sử dụng, không tự đưa vào sản phẩm.

**Ưu điểm:** không có request mạng theo mỗi password ứng viên. **Giới hạn:** danh sách cũ/thiếu vẫn có thể bỏ sót các password đã bị lộ ở nơi khác.

### 4.2. Range lookup theo prefix

Một mô hình tra cứu theo phạm vi thường hoạt động như sau:

1. Auth service nhận password **trong ranh giới tin cậy**.
2. Tính SHA-1 của password theo encoding đã được định nghĩa, **chỉ trong bộ nhớ** cho mục đích tra cứu.
3. Chia digest hex thành **5 ký tự hex đầu** và **35 ký tự hex còn lại**.
4. Gửi **5 ký tự prefix** tới API range lookup hoặc tra cache nội bộ của prefix đó.
5. Nhận danh sách các **suffix** ứng với cùng prefix, thường kèm số lần quan sát trong tập dữ liệu.
6. So khớp **suffix đầy đủ ở phía Auth service**, không gửi password, toàn bộ digest hoặc suffix ứng viên cho nhà cung cấp.
7. Trả về một quyết định policy, không log password hoặc digest của ứng viên.

Mô hình này thường được gọi là *k-anonymity-style* trong hệ sinh thái kiểm tra mật khẩu đã lộ. Tên gọi **không có nghĩa truy vấn hoàn toàn ẩn danh**; cần xét các giới hạn ở phần sau.

## 5. Cơ chế prefix/suffix và ví dụ minh họa

### 5.1. Tiền tố 5 ký tự hex biểu diễn điều gì?

SHA-1 tạo digest **160 bit**, thường biểu diễn bằng **40 chữ số hex**. Trong mô hình range lookup minh họa:

```text
SHA1(UTF8(password))  =>  40 hex characters

PREFIX:  first 5 hex chars    = 20 bits
SUFFIX:  remaining 35 chars   = 140 bits

lookup request:   /range/<PREFIX>
lookup response:  <SUFFIX_1>:<count_1>
                  <SUFFIX_2>:<count_2>
                  ...
local decision:   candidate SUFFIX appears with positive count?
```

Những token đặt trong `<...>` là **placeholder**, không phải mật khẩu thật. Phía tra cứu chỉ cần biết prefix để trả danh sách suffix thuộc một phạm vi; việc kiểm tra ứng viên khớp suffix nào thực hiện cục bộ.

Giả sử ứng viên tạo digest hex giả định:

```text
ABCDE0123456789ABCDEF0123456789ABCDEF012
^^^^^-----------------------------------
PREFIX        SUFFIX (35 hex)
```

Đây là **chuỗi giả định để minh họa việc tách vị trí**, không được coi là kết quả băm của một mật khẩu cụ thể. Không đưa các giá trị digest thực của người dùng vào tài liệu, log hoặc screenshot.

### 5.2. Vì sao SHA-1 được nhắc tới dù không phù hợp lưu mật khẩu?

Ở đây **SHA-1 chỉ là định danh tra cứu cho một giao thức range đã có dữ liệu tương ứng**. Nó **không phải password KDF**, không có salt riêng, không có work factor phù hợp và **không được dùng để lưu password hash đăng nhập**.

Khi lưu mật khẩu, tiếp tục dùng **Argon2id, scrypt, bcrypt hoặc PBKDF2** theo chính sách với salt ngẫu nhiên riêng, cost và metadata. Việc một giao thức tra cứu sử dụng SHA-1 không làm cho `SHA1(password)` trở thành cách lưu mật khẩu an toàn.

**Không tái sử dụng cùng một digest SHA-1** làm giá trị credential trong DB. Dữ liệu dùng để tra cứu và dữ liệu dùng để xác minh đăng nhập có mục đích, định dạng và yêu cầu bảo vệ khác nhau.

### 5.3. Tại sao không gửi nguyên toàn bộ SHA-1?

Với mật khẩu phổ biến hoặc có entropy thấp, kẻ tấn công nhận **toàn bộ SHA-1(password)** có thể thử từ điển ở tốc độ rất cao để tìm chuỗi tương ứng. Không có salt và cost khiến loại fingerprint đó dễ bị đảo ngược **bằng đoán ứng viên**, dù SHA-1 không có cơ chế giải mã trực tiếp.

Chỉ gửi prefix ngắn **giảm số bit của digest bị tiết lộ**, nhưng không xóa hoàn toàn nguy cơ: đối thủ biết tập ứng viên nhỏ hoặc có thông tin phụ vẫn có thể so prefix của từng mật khẩu ứng viên với prefix đã thấy.

## 6. Quy trình tích hợp screening vào tạo password mới

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service tin cậy
    participant C as Cache/danh sách nội bộ
    participant P as Range provider
    participant K as Password KDF
    participant DB as Credential store
    U->>A: Mật khẩu mới trong HTTPS request
    A->>A: Giới hạn input và kiểm tra policy cơ bản
    A->>A: Tính SHA-1 cục bộ, tách prefix/suffix
    A->>C: Tra prefix hoặc danh sách cục bộ
    alt Cache/danh sách đủ dữ liệu
        C-->>A: Các suffix trong phạm vi
    else Cần truy vấn nguồn ngoài
        A->>P: Chỉ gửi prefix
        P-->>A: Danh sách suffix/count
        A->>C: Có thể cache danh sách phạm vi
    end
    A->>A: So khớp suffix ở phía tin cậy
    alt Password được biết đã bị lộ
        A-->>U: Yêu cầu chọn mật khẩu khác
    else Password chưa thấy trong dữ liệu đang có
        A->>K: Hash password bằng KDF + salt MỚI
        K-->>A: Password hash tự mô tả
        A->>DB: Cập nhật credential có kiểm soát
        A-->>U: Hoàn tất theo account/session policy
    end
```

Sơ đồ thể hiện luồng **đặt mật khẩu mới**, không phải mọi lần xác minh login. Phần KDF vẫn cần worker pool, hạn mức CPU/RAM và transaction/version phù hợp; việc tra cứu range cũng cần timeout, cache, giới hạn đồng thời và không làm lộ metadata.

### 6.1. Nên kiểm tra tại đâu?

Các điểm thường được ưu tiên là:

- **Đăng ký tài khoản:** từ chối mật khẩu đã biết bị lộ trước khi lưu credential.
- **Đổi mật khẩu:** kiểm tra mật khẩu mới, không cần gửi lại mật khẩu cũ tới dịch vụ tra cứu.
- **Đặt lại mật khẩu sau recovery:** kiểm tra mật khẩu mới bằng cùng chính sách, không làm suy yếu quá trình recovery.
- **Nâng cấp password hash:** nếu chỉ rehash **cùng mật khẩu sau một lần verify hợp lệ**, có thể có chính sách screening/risk riêng, nhưng phải tránh làm tắc luồng đăng nhập và tránh gửi dữ liệu không cần thiết.

Không mặc định gọi dịch vụ ngoài cho **mọi lần thử đăng nhập sai**: đối thủ có thể khai thác login endpoint để gây nhiều truy vấn ra ngoài và DoS. Nếu cần đánh giá mật khẩu hiện tại lúc login, chỉ thực hiện khi đã xác minh phù hợp, theo chính sách và ngân sách tài nguyên.

### 6.2. Thứ tự giữa screening và password hashing

Với một mật khẩu mới, có thể kiểm tra policy và danh sách bị lộ trước khi thực hiện phép password KDF tốn tài nguyên. Nếu mật khẩu đã nằm trong danh sách cấm, ứng dụng không cần tạo hash để lưu nó.

Tuy nhiên, các endpoint đăng ký/đổi mật khẩu vẫn cần chống lạm dụng: kẻ tấn công có thể gửi rất nhiều password khác nhau để tạo prefix query và làm nghẽn API provider. **Không coi screening là thao tác “miễn phí”**.

## 7. Mã Python: tách prefix và đối chiếu suffix cục bộ

Ví dụ sau minh họa **phần xử lý dữ liệu thuần cục bộ**. Hàm không tự tạo HTTP request, không gửi dữ liệu qua mạng và không lưu password. Một thành phần khác được kiểm toán sẽ nhận `prefix`, lấy danh sách suffix từ cache hoặc API range và chuyển nội dung về cho hàm kiểm tra.

```python
import hashlib
import hmac
import re

HEX35 = re.compile(r"[0-9A-F]{35}\Z")
MAX_PASSWORD_BYTES = 2048
MAX_RANGE_RESPONSE_CHARS = 1_000_000
MAX_RANGE_LINES = 20_000

def range_parts(password: str) -> tuple[str, str]:
    if not isinstance(password, str):
        raise TypeError("Password phải là chuỗi Unicode")
    raw = password.encode("utf-8")
    if len(raw) > MAX_PASSWORD_BYTES:
        raise ValueError("Password vượt giới hạn byte của ứng dụng")

    # SHA-1 chỉ dùng định danh tra cứu, KHÔNG dùng lưu password.
    digest_hex = hashlib.sha1(raw).hexdigest().upper()
    return digest_hex[:5], digest_hex[5:]

def count_in_range(candidate_suffix: str, response_body: str) -> int:
    if not HEX35.fullmatch(candidate_suffix):
        raise ValueError("Suffix ứng viên sai định dạng")
    if not isinstance(response_body, str):
        raise ValueError("Phản hồi chưa được decode đúng")
    if len(response_body) > MAX_RANGE_RESPONSE_CHARS:
        raise ValueError("Phản hồi range quá lớn")

    found_count = 0
    for index, line in enumerate(response_body.splitlines()):
        if index >= MAX_RANGE_LINES:
            raise ValueError("Phản hồi có quá nhiều dòng")

        parts = line.strip().upper().split(":", 1)
        if len(parts) != 2:
            continue
        suffix, count_text = parts
        if not HEX35.fullmatch(suffix):
            continue
        if not count_text.isdecimal() or len(count_text) > 12:
            continue

        count = int(count_text)
        # Dùng so sánh byte/chuỗi tương thích. Phép so này chỉ là
        # một phần nhỏ của screening, không chứng minh toàn API constant-time.
        if hmac.compare_digest(candidate_suffix, suffix):
            found_count = count
            # Không return sớm: minh họa cách giữ luồng đối chiếu đơn giản.
    return found_count

def check_password_against_loaded_range(
    password: str, response_for_prefix: str
) -> bool:
    prefix, suffix = range_parts(password)
    # Tầng caller PHẢI bảo đảm response_for_prefix lấy đúng prefix.
    # Tuyệt đối không gửi password hoặc toàn bộ SHA-1 ra ngoài.
    _ = prefix
    return count_in_range(suffix, response_for_prefix) > 0

# Bộ test giả lập: không thực hiện HTTP request.
prefix, suffix = range_parts("demo-password-only-for-testing")
simulated_response = suffix + ":7\n" + ("A" * 35) + ":0\n"
assert count_in_range(suffix, simulated_response) == 7
assert check_password_against_loaded_range(
    "demo-password-only-for-testing", simulated_response
)

# Count=0 có thể là một dòng padding; không phải bằng chứng đã bị lộ.
assert count_in_range(suffix, suffix + ":0\n") == 0
```

**Lưu ý để không hiểu sai mã mẫu:**

- `check_password_against_loaded_range` giả định bên gọi đã **lấy đúng response của prefix cần tra**. Khi tích hợp, truyền prefix vào tầng cache/network và ràng buộc phản hồi với prefix tương ứng.
- Nếu response bị cắt cụt, dữ liệu lỗi hoặc provider không đáng tin, không được xem “không thấy suffix” là một kết luận chắc chắn chưa bị lộ. Cần phân biệt **tra cứu thành công không khớp** với **không thể tra cứu**.
- `hmac.compare_digest` giúp giảm rò rỉ trong bước đối chiếu digest có độ dài phù hợp, nhưng không khiến mọi branch, network call hay response timing trở thành constant-time.
- `MAX_PASSWORD_BYTES` chỉ là giá trị minh họa chống đầu vào bất thường; sản phẩm cần định nghĩa chính sách độ dài phù hợp với password/passphrase của mình.
- Password được encode UTF-8 **không tự trim hoặc chuyển chữ thường**. Nếu sản phẩm có quy tắc Unicode rõ ràng, nó phải nhất quán giữa create và verify.
- Không lưu full SHA-1, prefix/suffix ứng viên trong telemetry hoặc message queue. Sau khi hàm trả kết quả, hạn chế vòng đời dữ liệu nhạy cảm trong bộ nhớ.
- Nếu provider có định dạng phản hồi khác, phải dùng parser chính xác của provider, không suy đoán từ nội dung không tin cậy.

### 7.1. Adapter network cần làm những gì?

Phần kết nối mạng, nếu có, chỉ nhận **prefix đã kiểm tra** và trả lại response trong giới hạn:

```text
fetch_range(prefix):
    require prefix matches exactly 5 uppercase hex characters
    if trusted_local_cache.contains(prefix):
        return cached_range_response

    request HTTPS GET /range/<prefix> to the approved provider
    enforce connection timeout, response timeout, size and retry budget
    do not attach password, full digest, account ID or email
    do not log request URL/prefix without a privacy review
    validate response and cache only according to policy
    return response
```

Không chuyển password vào header, cookie, `User-Agent`, body, URL, query parameter hoặc retry context. Nếu dùng HTTP client hỗ trợ tự động tracing, phải **kiểm tra thông tin URL và headers được ghi ra ngoài**.

### 7.2. Vì sao không viết code gửi password tới API bên ngoài?

Ví dụ cố tình **không có** hàm `request_breached_api(password)`, vì đó chính là sai lầm của chủ đề này. Giao diện của adapter nên khiến hành vi sai khó xảy ra: **chỉ nhận prefix hợp lệ**, không nhận raw password hoặc đối tượng user chứa credential.

Nguyên tắc *privacy by construction* có thể được thể hiện ở type/interface:

```text
Auth service:          password string --> range_parts()
Range client:          validated prefix --> list of suffixes/counts
Local matcher:         candidate suffix + response --> yes/no/unknown
Password hasher:       password string --> Argon2id/scrypt/etc. hash
Credential store:      stores only final password hash + metadata
```

Giữ các đường dữ liệu này tách biệt giúp kiểm toán được điều gì có thể rời khỏi Auth service.

## 8. Giới hạn riêng tư của truy vấn theo prefix

### 8.1. Prefix SHA-1 không phải ẩn danh tuyệt đối

Năm ký tự hex tương ứng **20 bit thông tin từ digest**, tức có khoảng `16^5 = 1.048.576` giá trị prefix có thể có. Việc chỉ gửi prefix không cho nhà cung cấp biết trực tiếp toàn bộ digest, nhưng nó tiết lộ **một phần thông tin về ứng viên**.

Nếu password người dùng thuộc một tập nhỏ, dễ đoán, đối thủ biết prefix có thể tự tính prefix của các ứng viên trong tập đó và tìm ra những mật khẩu nào **phù hợp với prefix đã thấy**. Thông tin bổ sung về IP, account, thời gian và hành vi có thể làm việc suy đoán hiệu quả hơn.

Không được tuyên bố:

- “Chỉ gửi 5 ký tự nên bên nhận **không thể** đoán mật khẩu.”
- “Đây là giao thức **zero-knowledge**.”
- “Prefix không phải dữ liệu nhạy cảm nên có thể log tự do.”
- “Không gửi password nguyên văn đồng nghĩa hoàn toàn không tiết lộ thông tin.”

Cách diễn đạt chính xác hơn là: **range query giảm lượng thông tin trực tiếp bị tiết lộ so với gửi password hoặc toàn bộ digest, nhưng vẫn mang rủi ro thông tin phụ và linkability**.

### 8.2. Những metadata có thể bị quan sát

Một nhà cung cấp range lookup có thể biết:

- Địa chỉ IP/tổ chức đang gọi dịch vụ.
- Thời điểm, tần suất, pattern tra cứu và prefix được yêu cầu.
- Đặc điểm HTTP client, cache hoặc chính sách retry.
- Thông tin bổ sung nếu ứng dụng lỡ gắn account ID, email hoặc correlation ID vào headers/log.

Nếu chạy **trực tiếp từ browser**, provider có thể nhìn thấy IP của người dùng cuối. Nếu chạy từ **Auth backend**, provider thường nhìn thấy IP của hạ tầng/backend thay vì IP client, trừ khi ứng dụng cố tình chuyển tiếp dữ liệu nhận diện qua header. Nhưng backend vẫn phải bảo vệ các bản ghi request range của chính mình.

### 8.3. Cache và padding giúp gì?

**Cache theo prefix** có thể giảm số truy vấn ra ngoài và giảm khả năng liên kết mỗi thao tác người dùng với một network request. Tuy nhiên cache cũng là một bản sao dữ liệu cần cập nhật, đặt TTL và kiểm soát kích thước.

Một số giao thức range có thể hỗ trợ **padding response** để giảm rò rỉ thông tin về kích thước phản hồi. Padding làm việc suy đoán qua số dòng/độ dài response khó hơn nhưng **không che prefix đã gửi**. Bộ parser phải bỏ qua các entry có count bằng 0 nếu giao thức quy định đó là padding.

**Không thêm request giả hoặc delay ngẫu nhiên một cách tùy tiện** mà gọi đó là giải pháp toàn diện: nó có thể làm tăng tải và vẫn để lộ pattern. Chỉ áp dụng các biện pháp privacy được đánh giá theo threat model.

## 9. Đừng đưa password cho SDK, script hoặc công cụ quan sát

Một nguy cơ thực tế là ứng dụng không trực tiếp gửi password tới API bên ngoài, nhưng các **thư viện khác** trên cùng trang hoặc cùng backend vẫn có thể nhìn thấy nó.

### 9.1. Trên frontend

- Script analytics/session replay có thể thu input từ biểu mẫu nếu không được cấu hình che trường nhạy cảm.
- Bên thứ ba chạy JavaScript cùng origin hoặc trong trang có thể đọc trường password trước lúc gửi HTTPS.
- Browser extension độc hại có thể quan sát biểu mẫu; ứng dụng không thể coi mọi extension là đáng tin.
- Logging action/state store của frontend có thể ghi password vào developer tools hoặc telemetry.
- Crash report có thể đính kèm form state và request body.
- SDK đo “password strength” gọi API cloud có thể tự gửi chuỗi người dùng đang nhập.

**Biện pháp:** hạn chế script bên thứ ba trên trang chứa password, dùng CSP và cơ chế quản lý dependency/supply chain, bật masking thực sự cho password field, kiểm thử session replay và đảm bảo password không nằm trong state/log không cần thiết. Không gọi API breach lookup mỗi khi người dùng gõ một ký tự.

### 9.2. Trên backend

Các rủi ro thường gặp:

```text
# MÃ GIẢ SAI — KHÔNG SỬ DỤNG
logger.info("new password: " + password)
metrics.tag("password", password)
error_report.attach("request.body.password", password)
message_queue.publish({"password": password, "lookup": "breached"})
cache.set("last_checked_password", password)
```

Cần có danh sách **sensitive fields** để lọc:

- `password`, `new_password`, `current_password`, `confirm_password`.
- `password_hash`, nếu log đủ để dò offline.
- Reset token, recovery code, OTP, session ID và access/refresh token.
- URL/query/header có thể chứa secret.
- Các fingerprint nhanh hoặc prefix người dùng nếu chưa đánh giá về quyền riêng tư.

Đừng phụ thuộc hoàn toàn vào việc lập trình viên nhớ “không log”. Hãy dùng redaction tại HTTP middleware, tracing, APM, structured logger, API gateway và tích hợp kiểm thử ngăn credential xuất hiện trong log.

### 9.3. Người dùng cuối và bộ phận hỗ trợ

Không yêu cầu người dùng gửi mật khẩu qua email, chat, ticket, ảnh chụp màn hình hoặc cuộc gọi hỗ trợ để “kiểm tra xem đã bị lộ chưa”. Nhân viên hỗ trợ không cần biết mật khẩu gốc.

Nếu người dùng nghi ngờ đã gửi password vào nơi không tin cậy, xử lý theo hướng **mật khẩu có khả năng đã lộ**: đổi mật khẩu, kiểm tra tái sử dụng, thu hồi phiên theo rủi ro và bật MFA/passkey nếu phù hợp.

## 10. Positive, negative và unknown: diễn giải kết quả đúng

Một hệ thống cần phân biệt ba trạng thái thay vì chỉ `true/false`:

| Kết quả | Ý nghĩa chính xác | Hướng xử lý |
|---|---|---|
| **FOUND / positive** | Password ứng viên xuất hiện trong tập dữ liệu đã tra cứu ở phiên bản hiện có | Không cho chọn làm password mới; giải thích ngắn và hướng dẫn chọn chuỗi khác |
| **NOT_FOUND / negative** | Không tìm thấy trong **tập dữ liệu và phạm vi tra cứu hiện tại** | Có thể tiếp tục nếu các policy khác đạt; **không chứng minh password chưa từng lộ** |
| **UNKNOWN / lookup error** | Không có kết luận đáng tin vì timeout, mất kết nối, dữ liệu lỗi, nguồn không sẵn sàng | Áp dụng chính sách fallback rõ ràng, log lỗi kỹ thuật không chứa secret |

**Không xem “không tìm thấy” là chứng nhận mật khẩu an toàn.** Mật khẩu có thể yếu, dễ đoán, mới bị lộ chưa được đưa vào danh sách, hoặc nằm trong một nguồn không được bao phủ.

### 10.1. Count có nghĩa gì?

Một số nguồn trả số lần một password xuất hiện trong tập dữ liệu bị lộ. Count có thể hữu ích cho đánh giá mức độ phổ biến, nhưng:

- Không được suy diễn đó là số người hiện đang dùng password.
- Không bảo đảm phản ánh mọi vụ rò rỉ hoặc độ mới của các nguồn.
- Nếu count dương, thường đã đủ cơ sở để từ chối password mới theo policy.
- Count bằng 0 có thể là **padding**, không phải “mật khẩu đã lộ 0 lần” theo nghĩa có bằng chứng chắc chắn không bị lộ.

Không trả count hoặc toàn bộ suffix về browser nếu sản phẩm chỉ cần một thông báo “mật khẩu này không được phép sử dụng”.

### 10.2. Nếu nhà cung cấp tra cứu gặp lỗi?

Có hai lỗi chính sách cần tránh:

- **Fail open mà không biết:** provider timeout, code trả `not_breached=False` và hệ thống cho rằng đã kiểm tra thành công.
- **Fail closed không kiểm soát:** provider lỗi vài phút nhưng toàn bộ đăng ký/đổi mật khẩu bị khóa vô thời hạn, không có đường hỗ trợ hoặc xử lý suy giảm.

Giải pháp cần căn cứ vào tính nhạy cảm sản phẩm:

1. Dùng cache hoặc snapshot nội bộ cập nhật theo quy định nếu có.
2. Theo dõi trạng thái **UNKNOWN** riêng, không đánh đồng với NOT_FOUND.
3. Với tài khoản đặc quyền hoặc tác vụ rủi ro cao, có thể tạm chặn đặt password mới khi chưa đánh giá được, kèm giải thích phù hợp và phương án phục hồi.
4. Với sản phẩm đại chúng, có thể có chính sách xử lý suy giảm được phê duyệt, ví dụ giới hạn tạm thời và kiểm tra lại sau, nhưng không tuyên bố “mật khẩu đã được xác nhận an toàn”.
5. Đặt timeout ngắn, circuit breaker, bounded retries và monitoring; tránh biến provider outage thành DoS cho Auth service.
6. Không lưu raw password để kiểm tra lại ở nền sau đó. Nếu muốn xử lý hậu kiểm, dùng cơ chế bảo vệ được thiết kế riêng và không làm mất nguyên tắc tối thiểu hóa dữ liệu.

## 11. Kết hợp kiểm tra breached password với password KDF

### 11.1. Screening không thay password hashing

Ngay cả nếu một password **chưa thấy** trong danh sách bị lộ, server vẫn phải lưu nó bằng một password KDF chuyên dụng:

| Hệ thống | Công việc chính | Bí mật được lưu/tra cứu thế nào? |
|---|---|---|
| **Breach screening** | Xem password ứng viên có nằm trong tập dữ liệu đã biết không | So khớp danh sách cục bộ hoặc prefix/suffix range; **không lưu raw password** |
| **Argon2id** | Dẫn xuất password hash memory-hard để chống đoán offline | Salt mới, memory/time/parallelism, digest và metadata |
| **scrypt** | Dẫn xuất password hash memory-hard | Salt mới, N/r/p, derived key và version |
| **bcrypt** | Password hashing với work factor | Salt/cost nhúng trong format; quản lý giới hạn đầu vào thường 72 byte |
| **PBKDF2** | Password KDF nhiều vòng PRF/HMAC | Salt mới, iterations, PRF, digest, version |

Không dùng SHA-1 của quá trình range lookup làm `password_hash` trong DB. Không lưu cả plaintext “để lần sau kiểm tra”, kể cả khi DB được mã hóa at-rest. Và không thay screening bằng việc kiểm tra một mật khẩu chỉ có độ dài lớn: chuỗi dài nhưng đã phổ biến trong dump vẫn có rủi ro.

### 11.2. Password hashing và salt sau khi screening

Luồng tạo credential:

```text
password mới
    |
    v
chính sách đầu vào và breached-password screening
    |
    +-- FOUND --> yêu cầu chọn mật khẩu khác
    |
    +-- NOT_FOUND + các kiểm tra khác đạt
            |
            v
      password KDF được phê duyệt
      + salt ngẫu nhiên MỚI
      + cost hiện hành
            |
            v
      chỉ lưu encoded hash/metadata trong credential store
```

Khi **xác minh đăng nhập**, server dùng **salt/cost của hash cũ** để verify. Việc sinh salt mới chỉ diễn ra khi tạo credential mới (đăng ký, đổi/reset mật khẩu hoặc rehash có kế hoạch). Không trộn chức năng range lookup với cơ chế recompute bằng salt của credential: một bên kiểm tra tính phổ biến đã lộ, bên kia xác minh password của **một tài khoản cụ thể**.

### 11.3. Phân biệt mật khẩu bị lộ và dữ liệu hash bị lộ

- **Password bị lộ:** chuỗi có thể đã xuất hiện trong dump, dịch vụ khác hoặc công bố công khai. Người biết nó có thể thử credential stuffing.
- **Password hash bị lộ:** đối thủ có thể dò đoán offline từ hash/salt/cost của DB.
- **Password dễ đoán:** có thể chưa xuất hiện trong tập breached nhưng vẫn có entropy thấp.

Một password KDF mạnh làm quá trình dò đoán hash offline đắt hơn, **không ngăn** người đã biết đúng password đăng nhập. Screening giúp giảm nguy cơ **chọn lại** password đã lộ, nhưng cũng không thay MFA/passkey, rate limiting, phát hiện truy cập bất thường và bảo vệ phiên.

## 12. Bảo vệ luồng đăng nhập và các sự kiện cần kiểm tra

### 12.1. Đăng ký

Screening được dùng để kiểm tra password **trước khi lưu**. Không gửi password nguyên văn cho dịch vụ tra cứu; không trả về chi tiết digest/nguồn dump không cần thiết. Nếu không đạt, hướng dẫn chọn password mới.

### 12.2. Đổi mật khẩu

Một người dùng đã đăng nhập thường cần xác minh lại mật khẩu hiện tại hoặc step-up phù hợp, bảo vệ CSRF và giới hạn thử sai. **Chỉ password mới** cần screening để quyết định có được chọn hay không; password hiện tại được kiểm tra với **password KDF và salt/cost đã lưu**.

Sau đổi thành công, dùng password KDF với salt mới, cập nhật credential có điều kiện và **thu hồi session/refresh token cũ** theo chính sách. Không gửi mật khẩu cũ hoặc mới vào mail/telemetry.

### 12.3. Quên mật khẩu và account recovery

Recovery cần token ngẫu nhiên, ngắn hạn, một lần, đủ bằng chứng kiểm soát tài khoản. Sau khi token hợp lệ và chính sách cho phép đặt password mới, screening phải áp dụng cùng logic như đổi mật khẩu.

Không vì một password bị phát hiện trong danh sách mà tiết lộ địa chỉ email, account ID, nội dung reset token hoặc trạng thái account cho người chưa xác thực.

### 12.4. Login với password đã sử dụng lâu

Không mặc định chặn mọi đăng nhập chỉ vì một API bên ngoài đột ngột gắn nhãn password đã lộ: cần tránh lockout không kiểm soát, bảo đảm có recovery an toàn và không tạo thêm đường rò rỉ từ việc tra cứu không giới hạn.

Nếu chính sách phát hiện mật khẩu hiện tại bị lộ, có thể yêu cầu **đổi mật khẩu sau khi đã xác minh người dùng đủ tin cậy**, kết hợp MFA/step-up theo rủi ro. Không lưu password plaintext trong job nền để “kiểm tra lại sau”.

## 13. Mã giả tích hợp end-to-end và ranh giới bảo mật

Ví dụ thiết kế dưới đây tách những thao tác phải được kiểm toán. Không có phần nào gửi nguyên password tới dịch vụ ngoài.

```text
set_new_password(account, new_password, authorized_change_context):
    assert authorized_change_context.is_verified()
    assert request_over_TLS()
    assert anti_abuse_and_rate_limits_pass()
    assert new_password_input_size_is_reasonable()

    validate_local_password_policy(new_password)

    # Chính sách screening có ba trạng thái.
    result = breach_screening_service.check(new_password)
    # Bên trong check: local dataset hoặc local SHA-1 prefix lookup.
    # Range client chỉ nhận validated prefix, KHÔNG nhận password.

    if result == FOUND:
        return choose_another_password()
    if result == UNKNOWN:
        return apply_explicit_outage_policy()
    assert result == NOT_FOUND

    # Thư viện KDF chọn theo chính sách, sinh salt mới.
    encoded_hash = approved_password_hasher.hash(new_password)

    update_credential_with_expected_version(account, encoded_hash)
    revoke_old_sessions_if_policy_requires()
    audit_without_password_or_raw_hash()

    return generic_success()
```

**Đây là pseudocode**, không triển khai đủ transaction/session/reauth. Trong production cần bảo đảm:

- Thay hash và tăng phiên bản credential/session epoch là nhất quán.
- Không ghi đè mật khẩu mới khi hai request đổi mật khẩu chạy đồng thời.
- Rehash của scheme cũ không làm yếu chính sách thu hồi token.
- Không để kết quả screening ở trạng thái **UNKNOWN** vô tình được coi là NOT_FOUND.
- Không có đường cấp phiên bỏ qua MFA, trạng thái tài khoản hoặc recovery policy.
- Không chuyển password vào scheduler, webhook hay retry message.

### 13.1. Thiết kế interface để hạn chế sai lầm

Các hàm nên rõ nhiệm vụ:

```text
check_breached_password(password)      # chỉ chạy trong ranh giới Auth
split_digest_for_range(password)       # trả prefix/suffix tạm thời
range_client.fetch(prefix)             # CHỈ nhận prefix đã validate
range_matcher.match(suffix, response)  # so cục bộ
password_hasher.hash(password)         # tạo KDF hash có salt mới
password_hasher.verify(hash, password) # kiểm tra theo salt/cost đã lưu
credential_store.update(encoded_hash)  # chỉ lưu credential có định dạng đúng
```

Không viết một lớp HTTP client có phương thức `send_password_to_provider(password)` rồi hy vọng mọi lập trình viên gọi đúng. Type boundary, API contracts, secret redaction và kiểm thử egress có thể ngăn lỗi ngay từ thiết kế.

## 14. Kiểm thử quyền riêng tư: chứng minh dữ liệu không rời khỏi hệ thống

### 14.1. Ma trận kiểm thử

| Kịch bản | Điều cần xác minh |
|---|---|
| Đăng ký với password xuất hiện trong dataset thử | Chính sách từ chối; log/network **không chứa password** |
| Đăng ký với password chưa thấy | KDF tạo hash + salt mới; không lưu SHA-1 fingerprint làm credential |
| Đổi password hợp lệ | Verify current password đúng salt/cost; screening new password; chỉ lưu hash mới |
| Range lookup | Chỉ 5 ký tự hex prefix được gửi; không có password/full SHA-1/suffix/account ID |
| Range response có count dương | Suffix được khớp **trong Auth service**, từ chối password mới |
| Range response có count 0 hoặc padding | Không coi là phát hiện bị lộ |
| Range response không đúng định dạng hoặc quá lớn | UNKNOWN/error; không kết luận NOT_FOUND |
| Provider timeout/5xx | Chính sách outage tường minh, bounded retry, không log password |
| Tài khoản không tồn tại | Không lộ existence qua thông báo hoặc endpoint kiểm tra |
| Password có Unicode, dấu cách, emoji | Encoding nhất quán; không `trim`/lowercase ngầm |
| Password rất dài hoặc request flood | Chặn theo kích thước, rate limiting và admission control |
| Session replay/analytics/error tracking bật | Trường password được mask/redact; URL/traces không chứa secret |
| Cache prefix | TTL, quyền truy cập và chính sách cập nhật hoạt động đúng |
| Dịch vụ backend vô tình thêm header nhận diện | Contract test chặn account email/ID trong request range |
| Breach dataset offline bị cũ | Có ngày cập nhật, trạng thái nguồn và quy trình refresh |
| Password bị lộ sau khi đã đăng ký | Có đường cảnh báo và đổi password, không chỉ đếm một lần khi tạo |

### 14.2. Kiểm tra network egress và log bằng dữ liệu giả

Trong môi trường kiểm thử được cấp phép:

1. Dùng **password giả lập độc nhất cho test**, không dùng password của người thật.
2. Gắn mock provider/HTTP proxy kiểm thử để ghi lại **schema request được gửi ra ngoài**.
3. Kiểm tra request chỉ có prefix hợp lệ; không chứa password, full digest, suffix ứng viên, email hoặc account ID.
4. Kiểm tra query/body/header/URL của log, trace, error report và session replay đã che dữ liệu nhạy cảm.
5. Dùng test cho lỗi provider, retry, timeout và cache miss.
6. Kiểm tra không có script bên thứ ba lấy giá trị ô password.
7. Khi phát hiện đường lộ, sửa boundary/API contract và đánh giá có cần xử lý sự cố dữ liệu thật hay không.

**Không cần đưa password thật vào bài test**. Các bản chụp network có test secret cũng nên được lưu với quyền phù hợp; đừng xây một quy trình kiểm thử vốn tự tạo thói quen xuất bí mật.

### 14.3. Những câu hỏi privacy review phải trả lời

- Ai có thể nhận **bất kỳ dữ liệu dẫn xuất** nào từ password ứng viên?
- Prefix có bị log ở proxy, APM, provider hoặc gateway không?
- Có API call trực tiếp từ trình duyệt làm lộ IP và fingerprint của người dùng không?
- Provider có thể liên kết thời điểm truy vấn với tài khoản qua header hoặc request ID không?
- Có chính sách cache và xóa dữ liệu, cùng cam kết không lưu plaintext không?
- Nếu provider thay đổi định dạng API, parser có fail an toàn hay báo NOT_FOUND sai?
- Có một lựa chọn local/offline cho môi trường yêu cầu bảo mật cao không?
- Có đường kiểm toán/ngăn kết nối tới domain ngoài không được phê duyệt không?

## 15. Tình huống thực tế: “Tăng bảo mật” nhưng vô tình gửi mật khẩu đi

Một đội phát triển thêm chức năng thông báo nếu password bị lộ. Frontend tích hợp một SDK bên thứ ba, và SDK làm:

```javascript
// MÃ GIẢ SAI, CỐ Ý MINH HỌA LỖI THIẾT KẾ
async function checkPasswordWrong(password) {
  return fetch("https://outside.example/password-check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
}
```

Nhà phát triển giải thích rằng URL có HTTPS nên password “an toàn”. Sau đó đội kiểm toán nhận thấy SDK còn đính kèm email và device identifier vào telemetry. Có thể người dùng chỉ muốn **đăng ký tài khoản mới** nhưng mật khẩu nguyên văn đã được trao cho một đơn vị khác.

### 15.1. Phân tích lỗ hổng

1. **Sai ranh giới tin cậy:** third-party provider nhận password không cần thiết để thực hiện một range lookup.
2. **Rủi ro linkability:** email và device identifier giúp liên kết password với tài khoản.
3. **Rủi ro lưu trữ:** không kiểm soát việc vendor log request, retention và truy cập nội bộ.
4. **Rủi ro supply chain:** SDK của bên thứ ba chạy trong trang có input mật khẩu.
5. **Không được giải quyết bởi TLS:** TLS bảo vệ truyền tải tới chính vendor, không ngăn vendor biết password.
6. **Hash password trong frontend rồi gửi full SHA-1** vẫn có nguy cơ từ điển với password yếu, không phải giải pháp quyền riêng tư tương đương local screening.

### 15.2. Sửa kiến trúc

- Loại bỏ việc truyền plaintext cho bên thứ ba và kiểm tra egress/log trong khoảng thời gian có nguy cơ.
- Đưa screening về **Auth backend tin cậy** hoặc dùng danh sách breached cục bộ.
- Nếu dùng API range, chỉ gửi prefix theo giao thức đã phê duyệt; không gửi account ID, email, candidate suffix hoặc full hash.
- Loại SDK có quyền đọc password không cần thiết, thiết lập CSP và masking telemetry.
- Kiểm thử lại bằng proxy/mock, xác minh request của provider chỉ mang metadata được phép.
- Nếu có bằng chứng password thật từng bị chuyển ra ngoài, xử lý như **sự cố bảo mật có khả năng lộ credential**, đánh giá phạm vi, thông báo/đổi mật khẩu/thu hồi phiên theo chính sách và nghĩa vụ áp dụng.
- Không dùng password được người dùng từng cung cấp cho bất kỳ mục đích huấn luyện, phân tích hoặc thử nghiệm nào ngoài phạm vi họ đã đồng ý và quy trình bảo mật cho phép.

**Bài học:** một chức năng có mục đích phát hiện mật khẩu bị lộ vẫn có thể tạo ra rò rỉ mới nếu gửi chính mật khẩu đó tới dịch vụ không được quyền nhận.

## 16. Những nhầm lẫn cần tránh

| Nhầm lẫn | Giải thích đúng |
|---|---|
| “Không bao giờ gửi password qua mạng” | Trong đăng nhập password truyền thống, client thường gửi password qua **TLS tới Auth backend tin cậy**; điều cần tránh là gửi ra bên thứ ba hoặc kênh không an toàn |
| “HTTPS nghĩa là an toàn dù gửi password cho bất kỳ API nào” | TLS không ngăn endpoint nhận dữ liệu hoặc log bí mật |
| “Gửi toàn bộ SHA-1 là ẩn danh” | SHA-1(password yếu) không có salt/cost và có thể bị dò từ điển |
| “Prefix 5 hex không rò rỉ gì” | Nó tiết lộ 20 bit của digest và metadata truy vấn; không phải zero-knowledge |
| “Có prefix là biết chính xác mật khẩu” | Prefix không xác định duy nhất password; cần suffix match cục bộ, nhưng vẫn có nguy cơ suy đoán với tập ứng viên nhỏ |
| “Dùng SHA-1 để tra danh sách thì cũng dùng để lưu password được” | Lookup fingerprint và password KDF cho credential là hai bài toán khác nhau |
| “Không có trong danh sách là mật khẩu hoàn toàn an toàn” | Danh sách luôn có độ bao phủ, độ mới và chất lượng nguồn giới hạn |
| “Provider timeout thì cứ xem như không bị lộ” | UNKNOWN khác NOT_FOUND; phải có outage policy rõ |
| “Mật khẩu đã lộ nhưng vẫn dài thì có thể dùng” | Password đã biết rộng rãi có thể bị thử lại trong credential stuffing |
| “Salt làm việc so khớp danh sách breached dễ hơn” | Salt riêng khiến digest mỗi tài khoản khác nhau; range lookup thường dùng fingerprint deterministic cục bộ để đối chiếu tập dữ liệu |
| “Trình duyệt đã bật input type=password nên SDK không đọc được” | Script chạy trên trang vẫn có thể đọc giá trị input nếu có quyền |
| “Chỉ log hash chứ không log password là an toàn” | Full SHA-1 không salt và raw password hash của tài khoản vẫn là dữ liệu nhạy cảm |
| “Chỉ nên kiểm tra mật khẩu bị lộ khi login” | Đăng ký/đổi/reset password là các điểm quan trọng; login cần tránh lạm dụng và lockout |
| “Breach screening thay được Argon2id/bcrypt/scrypt/PBKDF2” | Không, screening giảm chọn password đã biết; KDF bảo vệ DB credential trước offline guessing |
| “MFA làm mật khẩu bị lộ không còn nguy hiểm” | MFA là lớp bổ sung, nhưng password vẫn có thể bị tái sử dụng, phishing hoặc tạo rủi ro ở nơi khác |

## 17. Checklist triển khai “Không gửi mật khẩu rõ”

- [ ] **Không gửi plaintext password** tới dịch vụ tra cứu breached passwords hoặc nhà cung cấp không cần biết password.
- [ ] Chỉ Auth backend được tin cậy nhận password trong luồng xác thực truyền thống, qua TLS; không đặt password trong URL/query.
- [ ] Không gửi **full SHA-1/SHA-256(password)** không salt thay cho plaintext và coi đó là ẩn danh an toàn.
- [ ] Nếu dùng range lookup, chỉ truyền prefix hợp lệ; suffix khớp được đối chiếu ở phía tin cậy.
- [ ] Có threat model về rò rỉ prefix, IP, thời điểm, correlation ID và log URL.
- [ ] Đã cân nhắc giải pháp kiểm tra offline/cục bộ khi yêu cầu quyền riêng tư cao.
- [ ] Không log password, full hash, reset token, OTP, bearer token hoặc dữ liệu dẫn xuất nhạy cảm.
- [ ] Frontend giảm scripts bên thứ ba, có CSP/masking và không để SDK đọc input password ngoài chức năng được phê duyệt.
- [ ] API breach lookup có timeout, response size limit, retry budget, circuit breaker, rate limit và cache policy.
- [ ] Parser kiểm tra cấu trúc suffix/count và phân biệt positive, negative với UNKNOWN.
- [ ] Count=0/padding không được nhầm với một mật khẩu xác nhận đã bị lộ.
- [ ] Screening ở đăng ký, đổi mật khẩu và reset phù hợp; không tạo external query không giới hạn từ mỗi lần nhập sai login.
- [ ] Mật khẩu bị phát hiện đã lộ bị từ chối khi **tạo password mới**, có thông điệp giải thích dễ hiểu.
- [ ] NOT_FOUND không được quảng bá là đảm bảo password chưa từng bị lộ hoặc đủ mạnh.
- [ ] Sau screening thành công, password mới vẫn được hash bằng **KDF chuyên dụng + salt mới**.
- [ ] Chi phí KDF được benchmark, giới hạn CPU/RAM và số tác vụ đồng thời.
- [ ] Luồng đổi/reset password vẫn có reauthentication/step-up, token recovery một lần và chính sách thu hồi session.
- [ ] Có kiểm thử mock/proxy chứng minh request ngoài không chứa password, full digest, suffix ứng viên hoặc danh tính người dùng.
- [ ] Có kế hoạch cập nhật nguồn breached-passwords, giám sát sự cố và xử lý nếu từng gửi credential ra ngoài.

## 18. Câu hỏi tự kiểm tra

1. “Không gửi mật khẩu rõ” áp dụng với **dịch vụ tra cứu bên thứ ba** khác gì với **Auth backend của chính ứng dụng**?
2. Vì sao HTTPS không làm việc gửi plaintext password cho một nhà cung cấp bên ngoài trở nên cần thiết hoặc an toàn về quyền riêng tư?
3. Nếu frontend băm SHA-1 rồi gửi toàn bộ digest cho provider, vì sao password yếu vẫn có thể bị suy đoán?
4. Một lookup theo 5 ký tự hex đầu của SHA-1 tiết lộ khoảng bao nhiêu bit thông tin?
5. Bên nhận prefix có thể thấy những loại metadata nào ngoài chính prefix?
6. Vì sao provider chỉ trả suffix list, còn việc so khớp candidate suffix phải được thực hiện nội bộ?
7. Vì sao SHA-1 có thể xuất hiện ở một giao thức tra cứu breached-passwords nhưng **không nên dùng để lưu password**?
8. Danh sách offline có những ưu và nhược điểm nào so với range lookup?
9. Nếu một Bloom filter trả “có thể xuất hiện”, vì sao có thể cần bước xác nhận thêm?
10. Có những đường nào khiến password bị lộ qua frontend SDK, session replay, APM hoặc access log?
11. Khi một API range timeout hoặc dữ liệu phản hồi sai, vì sao không được trả NOT_FOUND?
12. Vì sao một kết quả NOT_FOUND không đồng nghĩa password đủ mạnh hoặc chưa từng lộ?
13. Nên áp dụng screening tại những điểm nào của vòng đời password, và vì sao không mặc định truy vấn ngoài cho mọi lần login sai?
14. Password đã xuất hiện trong breached corpus nhưng vẫn dài có nên được chấp nhận khi người dùng tạo credential mới không?
15. Việc tạo password hash mới sau screening cần những thành phần gì ngoài password?
16. Khi đổi mật khẩu, tại sao cần xem xét thu hồi session/refresh token cũ?
17. Nếu SDK của bên thứ ba từng nhận password thật, đâu là những việc cần kiểm tra trong quá trình ứng phó sự cố?
18. Làm thế nào kiểm thử hệ thống không chuyển password hoặc toàn bộ digest ra khỏi ranh giới Auth service bằng dữ liệu giả lập?

**Ghi nhớ:** Tính năng kiểm tra mật khẩu bị lộ chỉ thực sự làm tăng an toàn khi nó **không tự trở thành một kênh lộ mật khẩu mới**. Hãy giữ plaintext password trong phạm vi cần thiết của Auth service qua TLS; **không gửi nguyên văn hoặc full hash dễ dò đoán cho API bên thứ ba**. Chọn danh sách cục bộ hoặc mô hình prefix/suffix có đánh giá quyền riêng tư, phân biệt FOUND/NOT_FOUND/UNKNOWN, chống rò rỉ qua SDK/log/telemetry, và tiếp tục dùng password KDF như Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt/cost phù hợp để lưu credential.
