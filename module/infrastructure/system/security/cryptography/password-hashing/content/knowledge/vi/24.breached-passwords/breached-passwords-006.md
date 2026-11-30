# Cập nhật nguồn breach: duy trì dữ liệu mật khẩu bị lộ an toàn và đáng tin cậy

## 1. “Cập nhật nguồn breach” nghĩa là gì?

**Nguồn breach** trong bài này là nguồn dữ liệu dùng để nhận biết **mật khẩu đã xuất hiện trong các tập dữ liệu bị lộ, hoặc mật khẩu quá phổ biến/dễ đoán cần bị chặn theo chính sách**. Nguồn có thể là dịch vụ tra cứu danh sách mật khẩu đã lộ hoặc một tập dữ liệu đã được xử lý, tải và kiểm tra để đối chiếu nội bộ (*offline blocklist*).

**Cập nhật nguồn breach** không chỉ là tải tệp mới. Đây là vòng đời gồm **lựa chọn nguồn đáng tin, kiểm tra nguồn gốc và tính toàn vẹn, nhập/chuẩn hóa dữ liệu, thử nghiệm, phát hành phiên bản, giám sát, khôi phục phiên bản cũ và điều chỉnh chính sách** khi nguồn không sẵn sàng.

Bài **“Cập nhật nguồn breach”** thuộc chương **Mật khẩu bị lộ** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module giúp lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt và PBKDF2; thực hành salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Kiểm tra mật khẩu đã lộ là **lớp chặn mật khẩu yếu/đã biết**, bổ trợ cho password KDF và các biện pháp bảo vệ đăng nhập, không thay thế chúng.

Sau bài này, bạn có thể:

- Phân biệt danh sách **mật khẩu đã lộ** với danh sách **tài khoản đã bị xâm phạm** và với kho **password hash** của ứng dụng.
- Lựa chọn cách cập nhật qua **dịch vụ tra cứu** hoặc **bản sao tập dữ liệu nội bộ** theo các ràng buộc riêng tư/vận hành.
- Giải thích cách tra cứu theo **SHA-1 prefix/range** mà không gửi nguyên mật khẩu cho nhà cung cấp, cùng các giới hạn riêng tư của cách này.
- Thiết kế quy trình nhập nguồn có xác thực nguồn gốc, kiểm tra toàn vẹn, định dạng, chất lượng và cập nhật nguyên tử.
- Quản lý trạng thái nguồn đang dùng, độ mới, cache, lỗi cập nhật, rollback và chính sách cho đăng ký/đổi mật khẩu.
- Kiểm thử chất lượng dữ liệu mà không biến log hoặc kho cập nhật thành một danh sách mật khẩu người dùng.

## 2. Phân biệt ba tập dữ liệu quan trọng

| Tập dữ liệu | Chứa gì? | Mục đích | Có được xem là thay thế cho loại khác? |
| --- | --- | --- | --- |
| **Breached-password corpus** | Các mật khẩu từng lộ hoặc giá trị băm dùng để tra cứu chúng, có thể kèm số lần xuất hiện. | Chặn ứng viên mật khẩu đã bị biết khi tạo/đổi mật khẩu. | **Không** phải danh sách người dùng của ứng dụng. |
| **Breached-account intelligence** | Thông tin liên quan địa chỉ email/tài khoản xuất hiện trong một vụ rò rỉ, tùy nguồn và quyền sử dụng. | Đánh giá nguy cơ của tài khoản và hỗ trợ ứng phó. | **Không** chứng minh mật khẩu hiện tại của tài khoản đó đã lộ. |
| **Ứng dụng: password hash records** | Argon2id/bcrypt/scrypt/PBKDF2 kèm salt, cost và digest của người dùng. | Xác minh mật khẩu mà không lưu plaintext. | **Không** thể trực tiếp so chuỗi với kho SHA-1 của breached-password corpus. |

Ví dụ: email của một người xuất hiện trong một sự cố bảo mật **không tự động chứng minh** mật khẩu hiện tại của họ có trong corpus. Ngược lại, một mật khẩu xuất hiện trong danh sách phổ biến có thể bị chặn khi đăng ký dù chưa có thông tin gì về email của người dùng.

**Đừng tải các bản dump chứa mật khẩu rõ từ nguồn bất hợp pháp hoặc không có quyền xử lý** để tự tạo danh sách. Ưu tiên dịch vụ và tập dữ liệu đã xử lý có nguồn gốc, điều khoản và quyền sử dụng phù hợp. Ngay cả bộ dữ liệu công khai cũng cần xét yêu cầu pháp lý, quyền riêng tư và điều kiện phân phối.

## 3. Vì sao phải cập nhật định kỳ?

Một bản danh sách từng hữu ích có thể bỏ sót mật khẩu mới xuất hiện trong các sự cố gần đây. Ngoài ra:

- Nguồn có thể bổ sung các tập mật khẩu đã được xác minh hoặc cải thiện độ bao phủ.
- Nhà cung cấp có thể thay **định dạng, giao thức API, giới hạn sử dụng, phương thức phân phối**.
- Nhóm bảo mật có thể thay chính sách chặn (ví dụ mở rộng tập mật khẩu quá phổ biến theo bối cảnh).
- Mô hình triển khai thay đổi: từ tra cứu trực tuyến sang cache/range hoặc bản sao offline để đáp ứng yêu cầu riêng tư/độ trễ.
- Một lần cập nhật có thể bị lỗi, chỉ tải được một phần, trùng nhiều dòng hoặc đưa dữ liệu sai định dạng.

**Không có một chu kỳ cập nhật bắt buộc cho mọi tổ chức.** Tần suất phù hợp phụ thuộc mức nhạy cảm, cơ chế cung cấp dữ liệu, tốc độ phát hành nguồn, điều khoản, ngân sách và rủi ro chấp nhận. Quan trọng hơn việc viết “mỗi ngày” là có **chỉ tiêu độ mới, người chịu trách nhiệm, tín hiệu lỗi và đường phục hồi**.

### Khi nào kiểm tra nguồn breach?

| Điểm trong vòng đời mật khẩu | Cách dùng dữ liệu breach | Lưu ý |
| --- | --- | --- |
| **Đăng ký** | Đối chiếu mật khẩu người dùng vừa chọn; yêu cầu đổi lựa chọn nếu bị chặn. | Không ghi plaintext/giá trị tra cứu theo người dùng vào log. |
| **Đổi mật khẩu** | Đối chiếu ứng viên mới trước khi tạo hash mới. | Không biến đổi mật khẩu tùy tiện để “tìm thêm trùng”. |
| **Đặt lại mật khẩu** | Đối chiếu mật khẩu mới được chọn trong luồng recovery đã xác thực. | Kiểm tra breach không thay thế kiểm tra recovery factor/token. |
| **Đăng nhập** | Có thể kiểm tra khi đang tạm giữ **mật khẩu vừa được người dùng nhập đúng**, tùy chính sách và ngân sách. | Không thêm độ trễ/tiết lộ không cần thiết; không log password. |
| **Rà soát tài khoản đang tồn tại** | Có thể áp dụng tín hiệu sự cố và buộc đổi khi có bằng chứng phù hợp. | **Không thể khôi phục plaintext từ hash đã lưu** để tra cứu trực tiếp một danh sách SHA-1. |

Hệ thống đã lưu Argon2id/bcrypt/scrypt/PBKDF2 **không thể lấy chuỗi hash rồi “chuyển” sang SHA-1 của mật khẩu gốc** để dò corpus mà không có mật khẩu. Nếu muốn kiểm tra lại các mật khẩu hiện tại khi nguồn mới được cập nhật, cần thiết kế các điểm kiểm tra hợp lệ (như lúc đăng nhập thành công) hoặc quy trình ứng phó có căn cứ; không lưu thêm plaintext hoặc digest nhanh riêng của mật khẩu người dùng để “kiểm tra định kỳ”.

## 4. Hai kiến trúc cập nhật thường gặp

### 4.1. Tra cứu trực tuyến qua dịch vụ đã đánh giá

Ứng dụng hỏi một dịch vụ cung cấp thông tin về mật khẩu đã lộ. Với kiểu **range API**, ứng dụng tính giá trị tra cứu cục bộ và chỉ gửi một phần có độ dài cố định; dịch vụ trả về tập ứng viên ứng với phần đó.

**Ưu điểm:** nguồn được nhà cung cấp cập nhật, không cần vận hành toàn bộ tập dữ liệu, phù hợp khối lượng thấp hoặc vừa. **Rủi ro:** phụ thuộc mạng, độ sẵn sàng, điều khoản, địa chỉ IP và metadata của request; phải quản lý cache, lỗi API và tránh lộ mật khẩu.

### 4.2. Tập dữ liệu ngoại tuyến (*offline corpus*)

Một quy trình nội bộ tải tập dữ liệu đã xử lý từ nguồn được cho phép, kiểm tra và phát hành bản mới cho các dịch vụ xác minh. Ứng dụng tra cứu **cục bộ** không gửi request mỗi khi người dùng đặt mật khẩu.

**Ưu điểm:** kiểm soát độ trễ, giảm phụ thuộc dịch vụ ngoài trong đường đăng ký/đổi mật khẩu, phù hợp yêu cầu dữ liệu không rời khỏi hệ thống. **Rủi ro:** dung lượng, phân phối, tính toàn vẹn, quyền truy cập, xử lý phiên bản và cập nhật nguyên tử.

| Tiêu chí | Tra cứu trực tuyến | Offline corpus |
| --- | --- | --- |
| Độ mới | Theo khả năng cập nhật của nhà cung cấp và TTL cache. | Theo lần tải/kiểm tra/triển khai thành công gần nhất. |
| Khả dụng khi mạng ngoài lỗi | Có thể dùng cache đã được phê duyệt hoặc chính sách degraded mode. | Tiếp tục dùng snapshot hiện tại nếu nó còn phù hợp chính sách. |
| Dữ liệu gửi ra ngoài | Có thể có prefix hash, IP/metadata tùy giao thức. | Không phải gửi password candidate cho nhà cung cấp ở thời điểm tra cứu. |
| Vận hành | Quản lý API, timeout, cache, bảo mật mạng. | Quản lý ingestion, index, lưu trữ, phân phối, rollback. |
| Tính toàn vẹn dữ liệu | Phụ thuộc giao thức và xác thực nhà cung cấp. | Phải xác minh artifact và nguồn, kiểm thử trước khi phát hành. |
| Khả năng kiểm toán | Theo log phiên bản API/cache và chính sách sử dụng. | Có snapshot ID, checksum, thời điểm phát hành và lịch sử rollback. |

Hai phương án có thể cùng tồn tại; ví dụ dùng corpus nội bộ để tra cứu nhanh và một nguồn online đã được phê duyệt để bổ sung. **Không** gửi plaintext ra ngoài chỉ vì một API khác dễ tích hợp hơn.

## 5. Tra cứu SHA-1 range và k-anonymity: hiểu đúng giới hạn

Một giao thức thường dùng với **Pwned Passwords** của Have I Been Pwned (HIBP) tính **SHA-1 của ứng viên mật khẩu tại client/server ứng dụng**, biểu diễn bằng 40 ký tự hex viết hoa và chia:

```text
candidate_password (chỉ giữ trong quá trình xử lý)
         |
         v
  SHA-1(UTF-8 candidate) -> 40 ký tự hexadecimal
         |
         +-- 5 ký tự đầu (prefix) -> gửi tới range endpoint
         |
         +-- 35 ký tự cuối (suffix) -> giữ tại ứng dụng
                                      |
Range response: các suffix:count ứng với prefix
                                      |
                         So sánh suffix cục bộ
```

Ví dụ minh họa cấu trúc (không phải hash thật):

```text
SHA1_HEX = ABCDE0123456789ABCDEF0123456789ABCDEF012
PREFIX   = ABCDE       (5 ký tự)
SUFFIX   = 0123456789ABCDEF0123456789ABCDEF012  (35 ký tự)

GET /range/ABCDE
Response body:
  <35-hex-suffix-A>:123
  <35-hex-suffix-B>:5
  ...
```

Các dòng `<...>` chỉ là chỗ giữ chỗ. Trong response thật, hậu tố là **35 ký tự hex**; `count` thường cho biết số lần xuất hiện được tổng hợp bởi nguồn, không phải điểm đo entropy hay xác suất tài khoản cá nhân bị xâm phạm.

### Điều nào được bảo vệ?

- Dịch vụ **không nhận nguyên mật khẩu hoặc toàn bộ SHA-1 digest** trong request range chuẩn; nó nhận prefix 5 ký tự.
- Phần suffix được đối chiếu **tại ứng dụng**, nhờ đó nhà cung cấp không nhận được kết quả khớp cuối cùng chỉ từ request range.
- Nếu dùng tùy chọn **padding** của nhà cung cấp khi được hỗ trợ, response có thể gồm dòng đệm với count 0 để giảm tiết lộ qua kích thước response; ứng dụng phải hiểu count 0 **không phải một lần bị lộ**.

### Điều nào không được bảo đảm?

- Đây là cách **giảm tiết lộ thông tin**, không phải bằng chứng rằng nhà cung cấp không thể biết gì: prefix tiết lộ một phần SHA-1, còn IP, thời điểm và metadata mạng có thể bị quan sát.
- Không đồng nghĩa với **k-anonymity hoàn hảo** ở mọi mức lưu lượng hoặc một cơ chế private set intersection có bảo đảm mạnh hơn. Nếu cần mức riêng tư cao hơn, cân nhắc corpus offline hoặc giao thức khác đã được đánh giá.
- **SHA-1 không được dùng làm password hash lưu trữ.** Trong giao thức này SHA-1 chỉ làm **dấu tra cứu cho một corpus đã xuất bản**, không thay thế Argon2id/bcrypt/scrypt/PBKDF2 có salt và work factor.
- Không tìm thấy trong corpus **không chứng minh mật khẩu chưa từng bị lộ**; nó chỉ có nghĩa nguồn/phiên bản đang dùng **không ghi nhận** một giá trị trùng.

## 6. Ví dụ Python: xử lý range response mà không gửi password

Đoạn mã này chỉ minh họa **phần tính prefix và parse response nhận sẵn**. Nó không gọi mạng, không log mật khẩu, không ghi SHA-1 digest vào hồ sơ người dùng và không triển khai toàn bộ HTTP client.

```python
import hashlib
import re

HEX_SUFFIX = re.compile(r"\A[0-9A-F]{35}\Z")


def sha1_range_parts(password: str) -> tuple[str, str]:
    if type(password) is not str:
        raise TypeError("invalid_password_type")
    # Không strip(), lowercase hay âm thầm đổi Unicode của password.
    digest = hashlib.sha1(password.encode("utf-8", "strict")).hexdigest().upper()
    return digest[:5], digest[5:]


class InvalidBreachResponse(ValueError):
    pass


def parse_range_body(body: str) -> dict[str, int]:
    if type(body) is not str or len(body) > 2_000_000:
        raise InvalidBreachResponse("invalid_response_size")

    results: dict[str, int] = {}
    for line in body.splitlines():
        parts = line.strip().split(":", 1)
        if len(parts) != 2:
            raise InvalidBreachResponse("invalid_line_format")
        suffix, count_text = parts
        suffix = suffix.upper()
        if HEX_SUFFIX.fullmatch(suffix) is None:
            raise InvalidBreachResponse("invalid_suffix")
        if not count_text.isascii() or not count_text.isdecimal():
            raise InvalidBreachResponse("invalid_count")
        count = int(count_text)
        if count < 0 or count > 10**12 or suffix in results:
            raise InvalidBreachResponse("invalid_count_or_duplicate")
        results[suffix] = count

    return results


def is_breached_in_range(password: str, body: str) -> bool:
    # Caller phải nhận body từ đúng prefix qua HTTPS tin cậy.
    _prefix, suffix = sha1_range_parts(password)
    counts = parse_range_body(body)
    return counts.get(suffix, 0) > 0
```

**Những yêu cầu còn thiếu nếu dùng ở production:**

1. Gọi chính xác range endpoint với **prefix** đã tính; không nhầm response của prefix khác. Dùng TLS, timeout, giới hạn kết nối/kích thước và cơ chế bảo vệ trước phản hồi bất thường.
2. Theo dõi HTTP status và giao thức nhà cung cấp; **không** diễn giải lỗi 429, 5xx, body bị cắt hoặc parse lỗi thành “không bị lộ”.
3. Giới hạn body/line count và chi phí parse phù hợp dịch vụ; hạn mức `2_000_000` trong ví dụ là **giới hạn minh họa**, không phải tiêu chuẩn cho endpoint.
4. Cấu hình client, proxy, APM và log không ghi candidate password, suffix đầy đủ gắn với người dùng hoặc response chứa dữ liệu tra cứu người dùng.
5. Chỉ cache **response theo prefix** trong một thời gian được chính sách phê duyệt; không cache một bản ghi `email -> SHA1(password)`.
6. Dùng danh sách mật khẩu yếu/đã lộ để **ra quyết định**, sau đó chỉ lưu password hash bằng Argon2id/scrypt/bcrypt/PBKDF2 nếu ứng viên đạt chính sách.

Trong đoạn minh họa, một mục count 0 (nếu padding được bật) được phân tích như không khớp với dữ liệu bị lộ, nhưng không làm cho cả corpus trở thành “trống”. Nếu response rỗng bất thường, không thể mặc nhiên coi là dữ liệu đầy đủ; HTTP client và lớp chất lượng dữ liệu cần kiểm soát.

## 7. Chọn và đánh giá nguồn dữ liệu trước khi cập nhật

Không phải mọi tệp rao bán hoặc công bố là một nguồn hợp lệ để nhập vào hệ thống. Trước khi chọn nguồn:

| Tiêu chí | Câu hỏi kiểm tra | Hành động |
| --- | --- | --- |
| **Nguồn gốc** | Ai phát hành? Có tài liệu về cách tạo và phạm vi dữ liệu? | Ưu tiên nguồn có nhà cung cấp và quy trình rõ ràng. |
| **Quyền sử dụng** | Có quyền tải, lưu, xử lý và phân phối lại dữ liệu không? | Tuân thủ điều khoản và pháp luật về dữ liệu cá nhân. |
| **Định dạng** | SHA-1 hex, SHA-256, plaintext hay dữ liệu tổng hợp? Có count/version? | Chọn định dạng đã xử lý phù hợp; không nhận plaintext dump tùy tiện. |
| **Xác thực nguồn phát hành** | Có TLS, chữ ký artifact hoặc kênh tin cậy để xác thực không? | Không chỉ dựa vào tên file hoặc URL trông hợp lệ. |
| **Tính toàn vẹn** | Có SHA-256 checksum từ **nguồn đáng tin** và cơ chế chống sửa manifest không? | Verify artifact trước khi dùng; chữ ký/authentication cần được đánh giá riêng. |
| **Độ mới** | Thời điểm phát hành và cập nhật mới nhất? | Lưu `source_version`, `published_at`, `imported_at`; theo dõi độ trễ. |
| **Độ bao phủ** | Chặn những kiểu mật khẩu nào? Có nguồn trùng, bỏ sót hoặc count bất thường? | Kiểm tra thống kê và test vector đại diện. |
| **Độ tin cậy vận hành** | API, quota, phân phối, SLA, dữ liệu bị rút lại? | Thiết kế fallback và rollback có giới hạn. |

### Tính toàn vẹn không đồng nghĩa tính xác thực

Một phép kiểm tra `SHA256(downloaded_file) == expected_checksum` chứng minh file phù hợp với **checksum đã tin cậy**. Nếu kẻ tấn công thay được **cả file và checksum trên cùng nguồn không được xác thực**, bước kiểm tra này không có nhiều giá trị.

Do đó cần nhận checksum/manifest qua kênh có xác thực hoặc kiểm tra chữ ký số của publisher, bảo vệ khóa tin cậy, kiểm soát phiên bản không cho rollback ngoài ý muốn. **TLS giúp bảo vệ vận chuyển**, nhưng không chứng minh rằng nội dung từ một publisher bị chiếm quyền vẫn đúng đắn. Cần cả kiểm tra ngữ nghĩa, kiểm thử và giám sát bất thường.

## 8. Quy trình cập nhật offline corpus có kiểm soát

Một pipeline có thể gồm các giai đoạn tách biệt:

```mermaid
flowchart TD
    A["Nguồn breach đã phê duyệt"] --> B["Tải vào vùng staging cách ly"]
    B --> C["Xác thực nguồn/manifest, kiểm tra checksum"]
    C --> D{"Đúng nguồn và artifact toàn vẹn?"}
    D -- "Không" --> X["Quarantine, cảnh báo, không phát hành"]
    D -- "Có" --> E["Parse, kiểm tra schema, normalize định dạng"]
    E --> F["Deduplicate, count, checksum và test vector"]
    F --> G{"Đủ tiêu chí chất lượng?"}
    G -- "Không" --> X
    G -- "Có" --> H["Xây index/snapshot phiên bản mới"]
    H --> I["Canary / thử tải / kiểm tra tương thích"]
    I --> J{"Đạt điều kiện release?"}
    J -- "Không" --> X
    J -- "Có" --> K["Chuyển active version nguyên tử"]
    K --> L["Theo dõi metric, rollback khi cần"]
```

### Giai đoạn 1 — Thu nhận vào staging

- Chỉ tải từ endpoint/artifact được phê duyệt; không tự crawl các diễn đàn rò rỉ hay tải dữ liệu mật khẩu rõ chưa có cơ sở xử lý.
- Tải xuống vùng có quyền truy cập hạn chế, không truy cập trực tiếp vào chỉ mục production đang phục vụ.
- Đặt giới hạn kích thước file, số file, tốc độ và khoảng thời gian tải; kiểm soát redirect/hostname để tránh tải từ địa chỉ bất thường.
- Ghi metadata nguồn và thời điểm ở cấp **tập dữ liệu**, không cần ghi bất kỳ mật khẩu ứng viên của người dùng nào.

### Giai đoạn 2 — Xác thực và kiểm tra định dạng

- Xác thực chữ ký/manifest nếu nguồn hỗ trợ; kiểm tra checksum SHA-256 đối chiếu với bản đã xác thực.
- Nhận đúng format: với ví dụ nguồn **SHA-1 hex**, mỗi digest chuẩn có 40 ký tự `0-9A-F`. Một số nguồn thêm `:count`; cần parse số nguyên không âm với giới hạn hợp lý.
- Kiểm soát BOM, CRLF, dòng rỗng, dòng hỏng, encoding, ký tự không hợp lệ, dữ liệu bị cắt và duplicate. Không âm thầm bỏ vô số dòng lỗi khiến corpus “cập nhật thành công” nhưng thiếu phần lớn dữ liệu.
- Nếu publisher thay schema mà parser chưa hỗ trợ, **quarantine**, không tự đoán ý nghĩa cột.

### Giai đoạn 3 — Chuẩn hóa và deduplicate

Chuẩn hóa **định dạng biểu diễn digest** (hex thành uppercase, cách tách trường, thứ tự dòng), **không tự sửa mật khẩu của người dùng** bằng cách trim/lowercase khi lookup. Những cách biểu diễn mật khẩu Unicode khác nhau có thể tạo digest khác nhau; quy tắc encoding cần nhất quán với nguồn và chính sách tạo hash.

Nếu nhiều nguồn có cùng digest, cần định nghĩa quy tắc xử lý count:

- Đối với chính sách **chặn nếu có mặt**, chỉ cần set membership; count không cần cộng để ra quyết định.
- Nếu giữ count để thống kê, không tự cộng các nguồn trùng nhau rồi tuyên bố đó là số mật khẩu/tài khoản duy nhất bị lộ. Có thể có cùng dữ liệu được nhà cung cấp tổng hợp lại.
- Ghi thống kê count/duplicate/chất lượng ở cấp batch để phát hiện nguồn bất thường.

### Giai đoạn 4 — Thử nghiệm và phát hành

Tạo **snapshot bất biến** với ID nội bộ, phiên bản nguồn, checksum, số record hợp lệ và ngày phát hành. Thử bằng các test vector và luồng đăng ký/đổi mật khẩu được kiểm soát. Sau đó chuyển con trỏ `active_version` nguyên tử; **không ghi đè dữ liệu đang được request khác đọc dở**.

Giữ bản snapshot đã biết tốt trong một thời gian có giới hạn để **rollback** nếu bản mới có lỗi. Không tự rollback xuống một nguồn cũ đã biết không đáng tin khi hệ thống phát hiện publisher hoặc artifact bị xâm phạm; cần quy trình ứng phó riêng.

## 9. Ví dụ Python: kiểm tra một bản offline dạng SHA-1

Ví dụ chỉ xử lý **danh sách digest giả lập đã tải và được phép sử dụng**. Nó không tải mạng, không xử lý plaintext từ dump, không lấy dữ liệu người dùng và không thay thế bước xác minh **chữ ký của publisher**.

```python
import hashlib
import re

SHA1_HEX = re.compile(r"\A[0-9A-F]{40}\Z")


class CorpusFormatError(ValueError):
    pass


def parse_corpus_lines(lines: list[str]) -> dict[str, int]:
    if type(lines) is not list or len(lines) > 100_000:
        raise CorpusFormatError("batch_too_large_for_demo")

    result: dict[str, int] = {}
    for raw in lines:
        if type(raw) is not str or len(raw) > 80:
            raise CorpusFormatError("invalid_line_size")
        parts = raw.strip().split(":", 1)
        if len(parts) not in (1, 2):
            raise CorpusFormatError("invalid_line")

        digest = parts[0].upper()
        if SHA1_HEX.fullmatch(digest) is None:
            raise CorpusFormatError("invalid_digest")

        count = 1
        if len(parts) == 2:
            text = parts[1]
            if not text.isascii() or not text.isdecimal():
                raise CorpusFormatError("invalid_count")
            count = int(text)
            if not 0 <= count <= 10**12:
                raise CorpusFormatError("invalid_count_range")

        if digest in result:
            raise CorpusFormatError("duplicate_digest")
        result[digest] = count
    return result


def candidate_in_offline_corpus(password: str, index: dict[str, int]) -> bool:
    if type(password) is not str:
        raise TypeError("invalid_password_type")
    # Không lưu SHA-1(candidate) theo user; chỉ dùng nhất thời để lookup.
    key = hashlib.sha1(password.encode("utf-8", "strict")).hexdigest().upper()
    return index.get(key, 0) > 0


# Dùng token giả để kiểm thử, không dùng mật khẩu của khách hàng.
known_demo = "not-a-real-user-password-for-testing"
known_digest = hashlib.sha1(known_demo.encode("utf-8")).hexdigest().upper()
snapshot = parse_corpus_lines([f"{known_digest}:2"])
assert candidate_in_offline_corpus(known_demo, snapshot)
assert not candidate_in_offline_corpus("another-demo-only-input", snapshot)
```

**Giới hạn quan trọng:** `list[str]` và `dict` trong ví dụ chỉ phù hợp **batch nhỏ để học**. Corpus thực tế có thể rất lớn, nên cần streaming parser, external sort/index/database hoặc data structure được benchmark. Không cấp phát một tập dữ liệu không giới hạn trong request đăng ký. Với dạng Bloom filter, cần hiểu **false positive** và chính sách xác nhận bằng index chính xác trước khi từ chối ứng viên.

Một parser chấp nhận `count=0` để xử lý trường hợp dữ liệu có dòng đệm/định dạng đặc biệt; khi kiểm tra membership, chỉ `count > 0` được coi là match. Với nguồn offline thực tế, quy tắc xử lý count 0/duplicate phải tuân thủ **hợp đồng format của publisher**; không tự suy rằng mọi tệp dùng cùng quy ước.

### Xác minh checksum của artifact

Ví dụ sau minh họa điều kiện kỹ thuật **sau khi đã xác thực nguồn cung cấp expected digest**. Không lấy expected digest từ một file không được bảo vệ cạnh artifact rồi coi nó là xác thực nguồn:

```python
import hashlib


def artifact_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_staged_artifact(path: str, trusted_sha256_hex: str) -> None:
    actual = artifact_sha256(path)
    if actual.lower() != trusted_sha256_hex.lower():
        raise ValueError("artifact_integrity_mismatch")
```

**Không dùng ví dụ này để tự tải file từ URL tùy ý hoặc tự xác thực chữ ký số.** Đó là hai trách nhiệm riêng: kiểm soát nguồn/URL/tải và xác thực manifest/chữ ký trước khi gọi hàm. Ứng dụng thực tế còn cần kiểm tra độ dài/hex của `trusted_sha256_hex`, giới hạn dung lượng file, chống path traversal và quyền truy cập thư mục staging.

## 10. Snapshot, phân phối và chuyển phiên bản nguyên tử

Khi nhiều instance phục vụ đăng ký, một lần cập nhật không nên khiến một instance dùng corpus v1 còn instance khác dùng dữ liệu dở dang của v2. Có thể cho phép **các snapshot khác phiên bản cùng tồn tại trong giai đoạn rollout**, nhưng mỗi request phải xem **một snapshot nhất quán**.

Ví dụ SQL mang tính thiết kế, dùng bản ghi active version:

```sql
-- Bảng metadata ví dụ; nội dung corpus được nhập vào một index riêng.
CREATE TABLE breach_corpus_versions (
    version_id       TEXT PRIMARY KEY,
    source_id        TEXT NOT NULL,
    artifact_sha256  TEXT NOT NULL,
    record_count     BIGINT NOT NULL,
    imported_at      TIMESTAMPTZ NOT NULL,
    state            TEXT NOT NULL
);

CREATE TABLE breach_corpus_control (
    singleton_id   INTEGER PRIMARY KEY,
    active_version TEXT NOT NULL
);
```

Trình tự mong muốn:

1. Nhập dữ liệu v2 vào bảng/index **phiên bản mới**, không thay v1 tại chỗ.
2. Kiểm tra v2 đã hoàn tất, có đủ record và chỉ mục sẵn sàng, bài kiểm thử đạt.
3. Thực hiện transaction chuyển `active_version` từ v1 sang v2 bằng CAS hoặc khóa thích hợp.
4. Mỗi request lấy active version **một lần** rồi tra cứu theo version ấy; không trộn v1/v2 giữa các bước.
5. Giám sát mismatch rate, lỗi lookup, latency và các instance chưa nhận v2.
6. Khi cần, chuyển con trỏ trở lại một bản đã biết tốt theo quy trình rollback; chỉ xóa bản cũ khi hết cửa sổ rollback/retention.

```sql
-- Pseudocode: chỉ sau khi v2 được xác nhận READY.
BEGIN;

UPDATE breach_corpus_control
SET active_version = :new_version
WHERE singleton_id = 1
  AND active_version = :expected_old_version;

-- Ứng dụng phải kiểm tra UPDATE đúng 1 hàng trước COMMIT.
-- 0 hàng: ROLLBACK và đánh giá lại, không cưỡng bức.
COMMIT;
```

**Không được coi update con trỏ là đủ** nếu index của v2 chưa tải xong trên các node. Cần thiết kế readiness, replication, cache invalidation và khả năng phục vụ một phiên bản cũ trong lúc node mới khởi động. Nếu lookup bằng file memory-mapped, có thể dùng đặt tên file theo version và hoán đổi con trỏ/handle theo cơ chế đồng bộ; không ghi đè file đang được các request khác sử dụng.

## 11. Chính sách khi nguồn lỗi hoặc quá cũ

Một lỗi phổ biến là viết:

```text
try:
    breached = check_source(candidate)
except Exception:
    breached = False  # SAI: "không kiểm tra được" khác "không bị lộ".
```

Một kết quả tra cứu nên phân biệt ít nhất ba trạng thái:

| Trạng thái | Ý nghĩa | Hành vi được xem xét |
| --- | --- | --- |
| **MATCH** | Mật khẩu nằm trong nguồn hiện được phê duyệt. | Từ chối ứng viên mới, giải thích chung và yêu cầu chọn mật khẩu khác. |
| **NO_MATCH** | Đã kiểm tra thành công nhưng không tìm thấy trong tập dữ liệu đang dùng. | Tiếp tục các kiểm tra chính sách khác; **không tuyên bố mật khẩu chắc chắn an toàn**. |
| **UNAVAILABLE / INDETERMINATE** | Lỗi mạng, hết quota, dữ liệu hỏng, snapshot không đủ mới, timeout hoặc parser lỗi. | Theo policy riêng, có thể từ chối tạm thời hoặc dùng snapshot/cơ chế dự phòng đã phê duyệt; ghi lỗi nội bộ. |

### Quyết định fail-closed, fail-open hay degraded mode

- **Tạo/đổi mật khẩu mới:** một chính sách bảo vệ cao có thể **từ chối tạm thời** khi không tra cứu được nguồn. Một sản phẩm cần khả dụng cao có thể dùng **snapshot offline gần nhất vẫn đạt độ mới tối thiểu**. Không biến lỗi nguồn thành `NO_MATCH` trong code.
- **Đăng nhập với mật khẩu đã tồn tại:** nếu kiểm tra breach tùy chọn đang lỗi, không nhất thiết khóa toàn bộ người dùng hợp lệ. Có thể tiếp tục xác thực theo cơ chế password verifier/MFA, đánh dấu kiểm tra chưa hoàn tất và xử lý rủi ro theo chính sách.
- **Khi có bằng chứng nguồn bị xâm phạm:** ngừng phát hành phiên bản bị nghi ngờ, rollback có kiểm soát, giữ dấu vết điều tra và đánh giá các quyết định đã dựa vào dữ liệu đó.

Chính sách phải được **duyệt trước khi có sự cố**, đặc biệt với môi trường cần độ sẵn sàng cao. Không làm fallback không được ghi nhận và không để một lỗi API biến thành đường bypass âm thầm.

## 12. Giám sát độ mới và chất lượng nguồn

Không ghi ứng viên password vào log để “debug” một lần tra cứu. Các metric hữu ích ở cấp tập dữ liệu:

| Metric / event | Tác dụng | Lưu ý |
| --- | --- | --- |
| `breach_source_last_success_at` | Biết lần cập nhật thành công gần nhất. | So với ngưỡng độ mới đã phê duyệt. |
| `source_published_at` / `active_version` | Biết dữ liệu đang phục vụ thuộc phiên bản nào. | Tách **ngày publisher phát hành** và **ngày hệ thống nhập**. |
| `artifact_checksum_verified` | Cho biết khâu kiểm tra artifact đã qua. | Không thay thế chữ ký/xác thực nguồn. |
| `records_ingested`, `invalid_lines`, `duplicate_count` | Phát hiện import bất thường, thiếu dữ liệu hoặc schema đổi. | Không ghi password/plaintext vào các sự kiện này. |
| `lookup_match_rate` tổng hợp | Theo dõi sự thay đổi đột ngột sau release. | Không thêm nhãn theo mật khẩu, email hoặc SHA-1 của ứng viên. |
| `lookup_error_rate`, `timeout_rate`, `latency_p95` | Giám sát chất lượng API/index. | Có SLO, alert và fallback. |
| `corpus_rollout_version_by_instance` | Phát hiện node dùng snapshot lỗi thời. | Không biến version thành trường phân loại quá nhiều giá trị. |

**Quy trình vận hành gợi ý:** đặt owner, tài liệu runbook, ngưỡng cảnh báo khi nguồn quá hạn, kiểm tra lịch cập nhật, phản ứng khi tăng bất thường số line lỗi và diễn tập rollback. Sự kiện `update_succeeded` chỉ được phát khi **đã chuyển active version và xác nhận tính sẵn sàng**, không chỉ sau khi download trả HTTP 200.

### Trách nhiệm con người và kiểm toán

- Thay đổi publisher, nguồn artifact, parser hoặc key xác thực phải qua review.
- Cập nhật chính sách blocking/retention phải ghi rõ phiên bản và lý do.
- Có log audit cho **hoạt động quản trị nguồn** nhưng không ghi mật khẩu từ người dùng hoặc toàn bộ corpus.
- Kiểm tra định kỳ quyền truy cập vào staging, cache, snapshots và backup; hạn chế dữ liệu chia sẻ ra bên thứ ba.
- Có quy trình thu hồi source key, xử lý artifact sai và phát lại phiên bản tốt mà không phải tắt toàn bộ xác thực.

## 13. Những sai lầm thường gặp

| Sai lầm | Vấn đề | Cách xử lý |
| --- | --- | --- |
| Xem HTTP 200 hoặc download thành công là dữ liệu đã dùng được. | File có thể bị cắt, sai schema, chứa dữ liệu cũ hoặc chưa được xác thực. | Kiểm tra nguồn, checksum/chữ ký, parser, chất lượng rồi mới phát hành. |
| Tải mật khẩu rõ từ một bản dump không rõ quyền xử lý. | Tạo thêm kho bí mật nhạy cảm, rủi ro pháp lý và bảo mật. | Dùng nguồn đã xử lý, được phép phân phối và có provenance rõ ràng. |
| Dựa duy nhất vào checksum được tải cạnh file từ cùng máy chủ bị chiếm. | Kẻ tấn công thay cả hai được. | Xác thực publisher/manifest, xác minh signature và kênh tin cậy. |
| Dùng SHA-1 làm hash lưu mật khẩu vì range API dùng SHA-1. | Mật khẩu yếu có thể bị dò ngoại tuyến rất nhanh. | SHA-1 chỉ dùng lookup tạm thời; lưu mật khẩu bằng password KDF và salt. |
| So Argon2id hash đã lưu với SHA-1 corpus. | Thuật toán/salt/cost khác, không thể phát hiện password gốc. | Kiểm tra ứng viên plaintext **khi được người dùng cung cấp hợp lệ**. |
| Gửi password hoặc full SHA-1 digest tới dịch vụ ngoài thay vì prefix. | Rò rỉ thêm thông tin bí mật. | Dùng API riêng tư đã được đánh giá hoặc corpus offline. |
| Ghi `email -> sha1(password)` vào cache/log. | Tạo kho dấu vân tay mật khẩu nhanh có thể bị khai thác. | Cache response theo prefix, không gắn với tài khoản/mật khẩu. |
| Parse lỗi rồi mặc định `NO_MATCH`. | Vô hiệu hóa blocklist khi nguồn bị lỗi. | Trạng thái `INDETERMINATE` và policy fallback rõ ràng. |
| Cập nhật index production ngay khi vẫn đang tải dữ liệu. | Request có thể nhìn thấy tập dữ liệu chưa đầy đủ. | Staging, snapshot bất biến, atomic switch và rollback. |
| Chỉ đo số dòng mà không kiểm tra định dạng/dedup. | Dữ liệu lỗi, nhiều dòng trùng hoặc thiếu nhóm vẫn qua kiểm tra. | Test vector, phân phối thống kê, lỗi parse và so sánh bản trước. |
| Coi số lần xuất hiện trong breach là xác suất account riêng bị xâm phạm. | Count tổng hợp không mang ý nghĩa cá nhân. | Dùng count đúng theo tài liệu nguồn; quyết định block theo chính sách. |
| Ghi token hoặc password vào error tracker khi API thất bại. | Mở thêm bề mặt rò rỉ. | Log mã lỗi, source/version và request ID an toàn. |
| Tăng tần suất cập nhật nhưng không theo dõi cảnh báo quá hạn. | Pipeline có thể ngừng chạy nhiều tháng mà không ai biết. | SLO độ mới, metric và owner chịu trách nhiệm. |

## 14. Tình huống thực hành

**Tình huống A — API range không trả kết quả.** Endpoint bị timeout và hàm trả về `False`; người dùng tạo được một password mà nguồn trước đây từng đánh dấu bị lộ.

*Phân tích:* `False` đang gộp `NO_MATCH` với `UNAVAILABLE`. Cần trả trạng thái ba nhánh. Với đăng ký/đổi mật khẩu, dùng snapshot dự phòng hoặc tạm hoãn theo chính sách; tránh âm thầm coi mọi mật khẩu an toàn.

**Tình huống B — Cập nhật file có ít dòng hơn thường lệ.** Bản v2 chỉ có 20% số dòng của v1, nhưng checksum từ cùng trang tải xuống khớp và job tự publish.

*Phân tích:* Kiểm tra checksum chưa chứng minh dữ liệu đầy đủ hoặc publisher không bị lỗi. Cần so sánh kích thước, tổng record, tỷ lệ parse lỗi, test vector và provenance; quarantine khi dữ liệu bất thường và điều tra trước khi chuyển active version.

**Tình huống C — Chuyển từ API sang offline corpus.** Đội vận hành dùng SHA-1 digests của một tập đã xuất bản để tra cứu nội bộ, nhưng lưu thêm SHA-1 mật khẩu của từng người dùng để “đánh giá định kỳ”.

*Phân tích:* Lưu unsalted SHA-1 theo tài khoản tạo thêm kho verifier nhanh, làm tăng rủi ro dò đoán ngoại tuyến nếu bị lộ. Nên kiểm tra ứng viên ở đăng ký/đổi mật khẩu hoặc điểm xác minh được phê duyệt, không lưu SHA-1 theo người dùng.

**Tình huống D — Rollout nhiều instance.** Một node dùng v1, node khác dùng v2; một số request nhìn thấy tập dữ liệu đang nhập giữa chừng.

*Phân tích:* Mỗi request phải đọc một snapshot đã hoàn tất và version pin rõ ràng. Dùng staging, readiness, atomic active pointer, cache invalidation và rollback khi chỉ số lỗi tăng; không ghi đè index đang chạy.

**Tình huống E — Dữ liệu breach mới chứa password rất phổ biến.** Trước cập nhật, người dùng đã đặt password ấy; sau cập nhật, hệ thống muốn quét toàn bộ Argon2id hashes để tìm trùng.

*Phân tích:* Không thể biến Argon2id hashes có salt thành SHA-1 của plaintext để đối chiếu. Cần chính sách kiểm tra khi ứng viên được cung cấp hợp lệ, xử lý bằng chứng tài khoản bị xâm phạm, MFA và biện pháp bảo vệ khác; không lưu plaintext để phục vụ quét.

**Tình huống F — Nguồn bị đổi định dạng count.** Parser đang mong `40-hex:count`, nguồn lại phát hành dữ liệu CSV thêm cột mới; parser cũ âm thầm bỏ mọi dòng lỗi.

*Phân tích:* Phải version hóa schema và từ chối import sai cấu trúc, cảnh báo đổi format; không coi tập dữ liệu trống là cập nhật thành công.

**Tình huống G — Nhà cung cấp range bị lỗi, login vẫn hợp lệ.** Password verifier xác minh đúng Argon2id, nhưng tra cứu breach ở thời điểm đăng nhập không khả dụng.

*Phân tích:* Không nên mặc định làm gián đoạn mọi lần đăng nhập hợp lệ nếu kiểm tra breach là tính năng bổ sung; dùng chính sách rủi ro đã phê duyệt, ghi nhận trạng thái chưa kiểm tra và có hành động follow-up thích hợp. Không thay thế MFA/rate limit bằng kết quả breach API.

### Ma trận kiểm thử trước release

| Ca kiểm thử | Kết quả mong muốn |
| --- | --- |
| Artifact đúng từ nguồn đã xác thực, checksum đúng | Cho qua bước integrity để tiếp tục kiểm tra format/chất lượng. |
| Artifact sai checksum hoặc chữ ký không hợp lệ | Quarantine, giữ active version cũ, phát cảnh báo. |
| Line digest sai độ dài/ký tự hex, BOM/CRLF bất thường | Parser phát hiện theo schema, không âm thầm bỏ dữ liệu. |
| Nhiều duplicate hoặc số record đột ngột giảm mạnh | Đánh giá chất lượng, không publish tự động ngoài ngưỡng. |
| Count 0 trong response padding | Không coi là match bị lộ. |
| Candidate có Unicode/whitespace | Dùng biểu diễn byte nhất quán, không thay đổi tùy ý. |
| API timeout/429/5xx/response parse lỗi | `UNAVAILABLE`, không trả `NO_MATCH`. |
| Cache response theo prefix đã quá TTL | Fetch/refresh có kiểm soát hoặc dùng degraded policy. |
| Hai lượt cập nhật cạnh tranh | CAS/locking bảo đảm chỉ một active version hợp lệ. |
| Một node chưa nhận index mới | Node không phục vụ snapshot dở dang; có readiness/version pin. |
| Rollback sau khi v2 gây lỗi | Trở lại snapshot tốt theo chính sách, audit đầy đủ. |
| Log/tracing/analytics | Không chứa plaintext password, full user lookup digest hoặc dữ liệu bí mật. |
| Đăng ký/đổi password match | Từ chối theo chính sách và hướng dẫn chọn password khác. |
| Đăng nhập với hash cũ, nguồn mới vừa cập nhật | Không giả vờ đọc được plaintext từ password hash đã lưu. |

## 15. Checklist vận hành nguồn breach

- [ ] Xác định mục tiêu **chặn password đã lộ** và phân biệt với intelligence về tài khoản bị xâm phạm.
- [ ] Chọn nhà cung cấp/tập dữ liệu có nguồn gốc rõ, quyền sử dụng phù hợp và định dạng tài liệu hóa.
- [ ] Không ingest plaintext leak dump tùy tiện hoặc tạo kho dữ liệu mật khẩu người dùng để phục vụ tra cứu.
- [ ] Với range API, chỉ gửi đúng prefix đã quy định; không gửi nguyên password hay full SHA-1.
- [ ] Hiểu rằng SHA-1 trong **lookup** không phải password KDF dùng để lưu mật khẩu.
- [ ] Lưu password người dùng bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt/cost phù hợp, không lưu thêm digest nhanh theo tài khoản.
- [ ] Có nguồn/manifest được xác thực, kiểm tra chữ ký/checksum và chống sửa/rollback ngoài ý muốn.
- [ ] Kiểm soát format, duplicate, record count, count 0, encoding và độ đầy đủ trước publish.
- [ ] Dùng staging, index theo version, canary, atomic switch và rollback.
- [ ] Có chính sách TTL cache, độ mới tối thiểu, retry/backoff, quota và timeout rõ ràng.
- [ ] Phân biệt `MATCH`, `NO_MATCH`, `UNAVAILABLE` trong code và quyết định sản phẩm.
- [ ] Đặt giám sát `last_success`, active version, parse errors, lookup latency và stale source alerts.
- [ ] Không log candidate password, request body hoặc full digest gắn với người dùng; hạn chế quyền truy cập snapshot/cache.
- [ ] Kiểm thử register/password change/recovery/login, Unicode, lỗi API và rollback với dữ liệu giả.
- [ ] Rà soát định kỳ theo chính sách, đánh giá nguồn bị rút lại và quy trình ứng phó khi publisher/artifact bị xâm phạm.

## 16. Ghi nhớ

**Cập nhật nguồn breach** là một **quy trình quản lý dữ liệu bảo mật**, không chỉ là tải danh sách mật khẩu mới. Phải biết nguồn đến từ đâu, có quyền xử lý không, dữ liệu có được xác thực và toàn vẹn không, parser đã kiểm tra đúng định dạng chưa, snapshot mới có chất lượng không và cách triển khai/rollback có giữ hệ thống hoạt động nhất quán không.

Khi kiểm tra password, kết quả **không tìm thấy** khác với **không kiểm tra được**, và kết quả **không tìm thấy** không bảo đảm mật khẩu an toàn. SHA-1 range chỉ dùng cho **đối chiếu dữ liệu breach**, không thay thế Argon2id, bcrypt, scrypt hay PBKDF2 khi lưu mật khẩu. Một hệ thống an toàn kết hợp **blocklist đã cập nhật, password KDF có salt và chi phí phù hợp, bảo vệ luồng đăng nhập, MFA, rate limit và quản lý sự cố**.

### Tài liệu tham khảo

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — kiểm tra mật khẩu được chọn với danh sách giá trị phổ biến/đã bị xâm phạm.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — chống credential stuffing, bảo vệ xác thực và chính sách mật khẩu.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, work factor, Argon2id, bcrypt, scrypt, PBKDF2.
- Have I Been Pwned, [Pwned Passwords API](https://haveibeenpwned.com/API/v3#PwnedPasswords) — range API, prefix SHA-1, kết quả suffix/count và tùy chọn padding.
- OWASP, [Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — nguyên tắc dùng primitives mật mã và quản lý dữ liệu.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — tránh thu thập mật khẩu và thông tin nhạy cảm trong log.
