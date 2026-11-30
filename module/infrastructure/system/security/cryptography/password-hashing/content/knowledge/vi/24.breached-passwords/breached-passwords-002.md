# Password denylist: chặn mật khẩu phổ biến, dễ đoán và đã bị lộ

## 1. Password denylist là gì và tại sao cần nó?

**Password denylist** (còn gọi là *password blocklist*) là tập mật khẩu hoặc mẫu bí mật **không được chấp nhận khi đặt mật khẩu mới**, vì chúng quá phổ biến, đã xuất hiện trong dữ liệu rò rỉ hoặc dễ dự đoán từ ngữ cảnh của người dùng/dịch vụ.

Ví dụ, một ứng dụng có thể từ chối các lựa chọn như `123456`, `password`, một mật khẩu từng được ghi nhận trong tập dữ liệu rò rỉ, hoặc chuỗi chứa tên dịch vụ cùng một năm dễ đoán. **Đây là ví dụ minh họa**, không phải một danh sách đầy đủ: một tập denylist thực tế cần nguồn dữ liệu được duy trì và quy tắc có thể kiểm thử.

Mục tiêu của denylist khác với một thuật toán băm mật khẩu:

- **Denylist:** đánh giá **bí mật người dùng dự định chọn** có nên được chấp nhận hay không.
- **Password KDF:** sau khi bí mật được chấp nhận, tạo *password verifier* khó thử đoán ngoại tuyến bằng Argon2id, bcrypt, scrypt hoặc PBKDF2, với salt và work factor phù hợp.
- **Rate limit/MFA:** giảm nguy cơ dò đoán trực tuyến và sử dụng trái phép tài khoản sau khi có credential.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, denylist là lớp bảo vệ **trước khi lưu mật khẩu** nhằm ngăn người dùng chọn bí mật mà attacker có thể thử ngay ở những vị trí đầu tiên của danh sách đoán.

> **Nguyên tắc chính:** Mật khẩu **có mặt trong denylist** phải được chọn lại khi tạo/đổi/đặt lại credential theo chính sách. Mật khẩu **không nằm trong danh sách** không tự nhiên trở thành mạnh; vẫn phải lưu bằng password KDF có salt/cost, dùng TLS và bảo vệ đăng nhập.

## 2. Mô hình đe dọa: tại sao cost cao vẫn chưa đủ?

Khi database chứa password hash bị lộ, kẻ tấn công có thể thử các mật khẩu ứng viên **ngoại tuyến**. Họ không cần gửi mỗi phép thử đến API đăng nhập, nên giới hạn tốc độ hoặc CAPTCHA của hệ thống không giới hạn hoạt động trên bản sao dữ liệu.

Giả sử một tài khoản dùng mật khẩu nằm ở **vị trí đầu tiên** trong danh sách đoán. Dù Argon2id buộc attacker dùng nhiều CPU/RAM hơn SHA-256 cho mỗi phép thử, họ có thể chỉ cần **một lần thử** đối với tài khoản này.

~~~mermaid
flowchart TD
    A["Attacker có bản sao verifier và salt"] --> B["Thử mật khẩu phổ biến/bị lộ trước"]
    B --> C["Tính đúng KDF với salt và cost của bản ghi"]
    C --> D{"Có khớp?"}
    D -->|"Có"| E["Mật khẩu có thể đã bị đoán ra"]
    D -->|"Không"| F["Thử ứng viên tiếp theo"]
    F --> C
~~~

| Lớp bảo vệ | Giảm được rủi ro nào? | Không tự giải quyết được |
| --- | --- | --- |
| **Denylist** | Ngăn lựa chọn mật khẩu được biết là phổ biến/bị lộ hoặc quá dễ dự đoán | Không chứng minh mật khẩu ngoài danh sách có entropy cao |
| **Salt ngẫu nhiên riêng** | Làm cho cùng mật khẩu có thể cho hash khác giữa các bản ghi, hạn chế bảng tính trước dùng chung | Không ngăn attacker kiểm tra ứng viên với salt đã lộ |
| **Argon2id/scrypt/bcrypt/PBKDF2** | Tăng chi phí mỗi phép thử mật khẩu ngoại tuyến | Mật khẩu phổ biến vẫn thường bị thử đầu tiên |
| **MFA/passkey** | Giảm phụ thuộc vào một mật khẩu nếu bị đoán hoặc tái sử dụng | Không làm password hash yếu trở nên mạnh |
| **Rate limit, giám sát** | Chống dò qua API trực tuyến và lạm dụng endpoint | Không hạn chế tốc độ thử trên database bị đánh cắp |

**Denylist và KDF bổ sung nhau.** Chỉ chạy denylist rồi lưu `SHA256(password)` vẫn sai vì một mật khẩu ngoài danh sách có thể bị đoán bằng công cụ thử nhanh. Chỉ tăng cost nhưng chấp nhận mọi mật khẩu đã lộ cũng không đạt mục tiêu phòng ngừa.

## 3. Denylist nên chứa những gì?

Một chính sách tốt không chỉ chứa vài chuỗi như `123456`; nó có thể kết hợp nhiều nguồn:

| Nguồn | Ví dụ loại dữ liệu | Lợi ích | Lưu ý |
| --- | --- | --- | --- |
| **Mật khẩu bị lộ** | Các giá trị từng xuất hiện trong tập dữ liệu credential bị xâm phạm | Chặn bí mật attacker thường đã đưa vào danh sách thử | Phải có nguồn hợp pháp, đáng tin, cập nhật và bảo vệ dữ liệu tải về |
| **Mật khẩu phổ biến** | Các chuỗi người dùng hay chọn, biến thể bàn phím và số tăng dần | Chặn lựa chọn dễ đoán dù chưa có bằng chứng bị lộ | Cần dữ liệu đủ rộng, không chỉ top 10 |
| **Từ ngữ theo ngữ cảnh dịch vụ** | Tên sản phẩm, miền dịch vụ, tên công ty và biến thể rõ ràng | Chặn mật khẩu liên hệ trực tiếp với nơi đăng nhập | Tránh cấm quá rộng làm mất UX |
| **Thông tin gắn với người dùng** | Tên đăng nhập, email local-part, tên hiển thị nếu phù hợp | Chặn password gắn với identifier dễ biết | Không dùng thông tin nhạy cảm một cách tùy tiện hoặc log dữ liệu |
| **Mẫu dễ đoán đã được nhận diện** | Chuỗi lặp, bàn phím tuần tự, biến thể thông dụng | Giảm một số bí mật yếu chưa nằm trong danh sách exact | Không giả định vài regex có thể thay thế một tập mật khẩu bị lộ |

### Mật khẩu từng bị lộ và mật khẩu yếu có giống nhau không?

Không hoàn toàn:

- Một mật khẩu **đã bị lộ** có thể trông dài và phức tạp, nhưng attacker đã có nó trong tập thử. Nếu tái sử dụng mật khẩu ấy ở dịch vụ khác, credential stuffing có thể thành công.
- Một mật khẩu **chưa có trong nguồn dữ liệu bị lộ** vẫn có thể yếu, vì đơn giản hoặc gắn với tên người dùng.
- Một mật khẩu dài được sinh ngẫu nhiên có thể không khớp denylist; điều đó **không tự xác nhận** nó chưa từng bị lộ ở nguồn dữ liệu chưa thu thập được.

Vì thế, cần xem denylist là **bằng chứng loại trừ những lựa chọn không nên dùng**, chứ không phải máy chấm điểm entropy toàn năng.

## 4. Kiểm tra denylist vào thời điểm nào?

Thời điểm quan trọng nhất là **khi người dùng tạo mật khẩu mới**:

1. Đăng ký tài khoản bằng mật khẩu.
2. Đổi mật khẩu trong phiên đã xác thực.
3. Đặt lại mật khẩu qua luồng khôi phục được ủy quyền.
4. Tạo hoặc thay mật khẩu của credential phụ nếu sản phẩm hỗ trợ.
5. Chuyển tài khoản từ cơ chế đăng nhập khác sang mật khẩu cục bộ theo chính sách.

Tại các điểm này, ứng dụng có **plaintext của mật khẩu do chính người dùng vừa gửi qua TLS** để kiểm tra trước khi gọi KDF. Sau khi xử lý, không lưu plaintext hoặc đưa mật khẩu vào log/job.

~~~mermaid
flowchart TD
    A["Người dùng đề xuất mật khẩu mới qua TLS"] --> B["Kiểm tra giới hạn input và chính sách độ dài"]
    B --> C["Denylist: phổ biến, bị lộ, từ ngữ theo ngữ cảnh"]
    C --> D{"Được chấp nhận?"}
    D -->|"Không"| E["Yêu cầu chọn mật khẩu mới; không tạo credential"]
    D -->|"Có"| F["Password KDF có salt ngẫu nhiên và cost phù hợp"]
    F --> G["Lưu verifier + thuật toán/tham số"]
    G --> H["Cập nhật credential có điều kiện và xử lý phiên"]
~~~

**Không kiểm tra denylist sau khi đã lưu mật khẩu mới rồi mới thông báo lỗi**, vì khi đó database có thể tạm chứa credential không được phép. Hãy xác định thứ tự xử lý cùng điều kiện transaction để không có trạng thái cập nhật dở dang.

### Có nên tra denylist ở mỗi lần đăng nhập?

Không nên thay phép **xác minh mật khẩu** bằng kiểm tra denylist hoặc kiểm tra denylist trước khi xác minh:

- Khi đăng nhập, phải dùng **password verifier của tài khoản** với API thư viện; một mật khẩu bị denylist **không chứng minh** người nhập là chủ tài khoản.
- Với hệ thống cũ, có thể kiểm tra mật khẩu vừa được **xác minh thành công** rồi yêu cầu người dùng **đổi mật khẩu** nếu nó nằm trong danh sách mới, theo một luồng có kiểm soát.
- Không tự khóa tài khoản dựa trên chuỗi mật khẩu **do người lạ gửi sai**: attacker có thể chủ động gửi mật khẩu phổ biến để gây từ chối dịch vụ.
- Nếu có bằng chứng mật khẩu tài khoản đã bị lộ, chính sách có thể yêu cầu reset và thu hồi phiên, độc lập với việc người dùng có đăng nhập hay không.

**Không thể tra denylist chính xác của mật khẩu gốc chỉ từ Argon2id/bcrypt/scrypt hash đã lưu.** KDF được thiết kế để ứng dụng không cần biết lại plaintext sau khi tạo verifier. Muốn đánh giá một bí mật đã lưu, cần người dùng cung cấp lại nó trong lần xác thực hợp lệ hoặc sử dụng luồng đổi/đặt lại mật khẩu.

## 5. Quy trình đánh giá mật khẩu mới

Một pipeline hợp lý:

| Bước | Mục tiêu | Lưu ý |
| --- | --- | --- |
| 1. **Input validation** | Kiểm tra loại dữ liệu, giới hạn byte/ký tự và định dạng request | Không cắt mật khẩu âm thầm; vẫn hỗ trợ passphrase dài |
| 2. **Chính sách cơ bản** | Kiểm tra độ dài tối thiểu và các điều kiện sản phẩm | Không lạm dụng bắt buộc “hoa/thường/số/ký tự đặc biệt” như thước đo duy nhất |
| 3. **Denylist phổ biến/bị lộ** | Tìm khớp chính xác hoặc biến thể đã xác định theo chính sách | Nêu rõ quy tắc chuẩn hóa; quản lý phiên bản nguồn |
| 4. **Denylist theo ngữ cảnh** | Tránh mật khẩu chứa tên dịch vụ hoặc định danh dễ biết | Không tạo quy tắc quá rộng và gây false positive |
| 5. **Cho phép hoặc từ chối** | Nếu bị từ chối, báo lý do **có ích nhưng không lộ dữ liệu nhạy cảm** | Không đưa mẫu mật khẩu vào log/analytics |
| 6. **Password KDF** | Argon2id/scrypt/bcrypt/PBKDF2 với salt và cost phù hợp | Chỉ chạy khi mật khẩu đã qua chính sách; giới hạn tài nguyên |
| 7. **Lưu nguyên tử** | Lưu hash và metadata, cập nhật credential/version an toàn | Xử lý race nếu có nhiều luồng đổi mật khẩu |

Ví dụ thông báo:

> **Mật khẩu này quá phổ biến hoặc từng xuất hiện trong dữ liệu bị lộ.** Hãy chọn một mật khẩu khác, dài và khó đoán, tốt nhất do trình quản lý mật khẩu tạo.

Tránh chỉ báo mơ hồ như “Mật khẩu không đủ phức tạp” mà không giúp người dùng biết phải làm gì. Cũng không nên hiển thị **số lần xuất hiện trong dữ liệu rò rỉ** hoặc nguồn cụ thể nếu điều đó không cần thiết cho UX và quyền riêng tư.

## 6. Danh sách cục bộ hay dịch vụ tra cứu?

Có hai kiến trúc thường gặp:

| Phương án | Ưu điểm | Đánh đổi và yêu cầu |
| --- | --- | --- |
| **Denylist cục bộ (offline)** | Không phải gửi truy vấn sang bên thứ ba khi người dùng nhập mật khẩu; độ trễ dự đoán được | Phải tải, kiểm chứng, cập nhật dữ liệu; cần dung lượng lưu và chính sách truy cập |
| **Dịch vụ tra cứu dạng range/k-anonymity** | Có thể tra cứu tập dữ liệu rất lớn mà không tải toàn bộ; cập nhật thông qua nhà cung cấp | Cần kết nối ngoài, đánh giá riêng tư, độ trễ, rate limit, availability và quy trình fallback |
| **Bộ lọc xác suất (Bloom filter)** | Giảm bộ nhớ khi kiểm tra membership trên tập lớn | Có thể có **false positive**; cần quyết định có tra cứu xác minh khớp hay chấp nhận rủi ro từ chối nhầm |
| **Kết hợp** | Dùng local list phổ biến + range lookup cho danh sách bị lộ lớn | Có nhiều nguồn dữ liệu và trạng thái lỗi hơn để quản lý |

### Ưu tiên cục bộ khi nào?

Có thể ưu tiên khi yêu cầu quyền riêng tư nghiêm ngặt, không muốn tiết lộ **bất kỳ thông tin phát sinh từ mật khẩu đề xuất** tới bên ngoài, hoặc hệ thống cần ổn định khi mạng tới dịch vụ tra cứu không sẵn sàng.

Dữ liệu cục bộ cần:

- Nguồn hợp pháp và có độ tin cậy; không phân phối lại tập dữ liệu bí mật chứa thông tin nhận diện người dùng.
- Phiên bản, ngày cập nhật và kiểm tra toàn vẹn/chữ ký từ nguồn tin cậy nếu có.
- Cơ chế cập nhật atomically, rollback về phiên bản đã kiểm chứng và giám sát độ cũ.
- Quyền truy cập tối thiểu; không đưa dữ liệu nguồn vào response HTTP hay log người dùng.
- Chỉ số vận hành như kích thước, tỷ lệ khớp tổng hợp, lỗi tải/cập nhật và mức sử dụng bộ nhớ.

**Denylist cục bộ không tự động đồng nghĩa kiểm tra hoàn hảo.** Dữ liệu có thể thiếu, lỗi thời hoặc không phản ánh những mật khẩu đã lộ gần đây.

## 7. Range lookup: giảm lộ mật khẩu khi dùng dịch vụ bên ngoài

Một kiểu tra cứu được dùng trong thực tế là **k-anonymity theo tiền tố hash**, chẳng hạn ý tưởng của dịch vụ Pwned Passwords. Thay vì gửi mật khẩu gốc hoặc toàn bộ hash của nó, client phía server có thể:

1. Tính **SHA-1 digest** của mật khẩu đề xuất ở dạng byte được xác định rõ.
2. Biểu diễn digest thành **40 ký tự hex viết hoa**.
3. Chỉ gửi **5 ký tự hex đầu** (20 bit tiền tố) tới endpoint range.
4. Nhận danh sách các **hậu tố hash** trong nhóm đó, thường đi kèm số lần được ghi nhận.
5. So sánh **35 ký tự hex cuối** của digest với kết quả trả về để biết mật khẩu có được liệt kê hay không.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Máy chủ ứng dụng
    participant R as Dịch vụ range
    U->>A: Đề xuất mật khẩu qua HTTPS
    A->>A: SHA-1(password), lấy 5 ký tự hex đầu
    A->>R: Chỉ gửi prefix của digest
    R-->>A: Các suffix trong nhóm + số lần xuất hiện
    A->>A: So suffix cục bộ; không gửi raw password
    A-->>U: Chấp nhận hoặc yêu cầu chọn mật khẩu khác
~~~

### Tại sao SHA-1 ở đây không mâu thuẫn với khuyến nghị password hashing?

SHA-1 **không được dùng để lưu password verifier**. Nó chỉ phục vụ **tra cứu membership** trong tập dữ liệu mật khẩu đã lộ, theo giao thức đã chọn. Mật khẩu được chấp nhận vẫn phải lưu bằng **Argon2id, scrypt, bcrypt hoặc PBKDF2** với salt và cost thích hợp.

Không thay `SHA-1` trong giao thức range bằng SHA-256 một cách tùy tiện nếu nhà cung cấp quy định đầu vào SHA-1; việc truy vấn phải tuân thủ đúng hợp đồng API. Ngược lại, không dùng một lần `SHA1(password)` hoặc `SHA256(password)` làm cơ chế lưu mật khẩu.

### k-anonymity có che giấu hoàn toàn thông tin không?

**Không.** Một tiền tố 5 ký tự hex đại diện cho một nhóm hash thay vì một giá trị đầy đủ, giúp giảm mức lộ so với gửi plaintext hoặc toàn digest. Nhưng nhà cung cấp/đường truyền vẫn có thể thấy **prefix, địa chỉ mạng, thời điểm và tần suất truy vấn**; dữ liệu có thể tạo tương quan trong một số mô hình đe dọa.

Cần xác định rõ:

- Chỉ gửi **prefix**, không gửi plaintext, toàn bộ digest, email, username hoặc dữ liệu tài khoản.
- Dùng HTTPS, timeout và host đáng tin cậy; kiểm soát proxy, retry và log.
- Nếu phía frontend trực tiếp gọi dịch vụ bên ngoài, địa chỉ IP client và thông tin trình duyệt có thể lộ thêm; cân nhắc tra cứu qua backend hoặc dữ liệu cục bộ.
- Có thể cache kết quả **theo prefix**, không cache mật khẩu người dùng hoặc full hash cùng danh tính.
- Không suy rằng một mật khẩu không có trong kết quả chắc chắn chưa từng bị lộ.

## 8. Thực hành Python: denylist cục bộ trước khi hash Argon2id

Đoạn code sau mô phỏng một denylist rất nhỏ cho mục đích **học tập**. Không dùng tập ví dụ này làm danh sách production: nó không đủ rộng và không có cập nhật từ dữ liệu bị lộ.

Tại đây, danh sách được lưu dưới dạng **SHA-256 digest chỉ để tra cứu khớp mẫu**. Digest này **không phải password verifier** và không được dùng thay thế Argon2id. Mã minh họa kiểm tra ngữ cảnh bằng bản sao *casefold* **chỉ cho quyết định denylist**; khi tạo Argon2id hash, dùng **đúng mật khẩu người dùng đề xuất**, không tự biến nó thành lowercase.

~~~python
# Cài đặt: python -m pip install argon2-cffi
import hashlib
from argon2 import PasswordHasher

EXAMPLE_BLOCKED = (
    "password",
    "123456",
    "qwerty",
    "matkhau123",
    "password1234",
    "password-password",
)

# Ví dụ membership lookup; KHÔNG phải hash lưu tài khoản.
EXAMPLE_DIGESTS = {
    hashlib.sha256(word.casefold().encode("utf-8")).digest()
    for word in EXAMPLE_BLOCKED
}

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB; phải benchmark trước production.
    parallelism=1,
)


def deny_reason(
    proposed: str, username: str, service_label: str
) -> str | None:
    if not isinstance(proposed, str):
        return "invalid_input"
    # Ngưỡng demo; sản phẩm thật cần chính sách độ dài được phê duyệt.
    if len(proposed) < 15:
        return "too_short"
    if len(proposed.encode("utf-8")) > 1024:
        return "too_large"

    # Chỉ chuẩn hóa cho mục đích so denylist, không cho password KDF.
    lookup = proposed.casefold()
    digest = hashlib.sha256(lookup.encode("utf-8")).digest()
    if digest in EXAMPLE_DIGESTS:
        return "common_or_breached"

    # Quy tắc ngữ cảnh minh họa; kiểm soát độ dài để giảm false positive.
    context_terms = (username.casefold(), service_label.casefold())
    if any(len(term) >= 4 and term in lookup for term in context_terms):
        return "context_specific"
    return None


def hash_new_password(
    proposed: str, username: str, service_label: str
) -> str:
    reason = deny_reason(proposed, username, service_label)
    if reason is not None:
        # Không trả proposed, digest hoặc nguồn match vào log.
        raise ValueError("Hãy chọn mật khẩu khác, dài và khó đoán hơn.")
    # Thư viện tự tạo salt; lưu nguyên chuỗi PHC cùng metadata.
    return hasher.hash(proposed)


assert deny_reason(
    "password-password", "nguoidung", "hocvien"
) == "common_or_breached"
assert deny_reason(
    "password1234-longer", "nguoidung", "hocvien"
) is None  # Ví dụ nhỏ không chặn mọi biến thể.
assert deny_reason(
    "hocvien-mat-khau-2026", "nguoidung", "hocvien"
) == "context_specific"

verifier = hash_new_password(
    "nhung-ngay-mua-ben-hang-cay", "nguoidung", "hocvien"
)
assert hasher.verify(verifier, "nhung-ngay-mua-ben-hang-cay")
~~~

**Điểm cần lưu ý về ví dụ:**

- Quy tắc có thể **bỏ sót biến thể**: `password1234-longer` không khớp exact denylist dù chứa từ phổ biến. Đây là minh họa rằng một danh sách rất nhỏ **không thể thay thế nguồn breached passwords thực tế**.
- Nếu chỉ kiểm tra exact match, `password` khác `password1`; các lựa chọn gần giống phải được xử lý bằng dữ liệu đủ rộng hoặc chính sách bổ sung có kiểm soát, không bằng regex tùy tiện chặn mọi chuỗi chứa từ phổ biến.
- `casefold()` chỉ áp dụng cho **lookup** trong bài demo. Việc chuyển đổi Unicode, loại khoảng trắng hoặc đổi chữ hoa/thường **trước khi băm/xác minh mật khẩu** có thể làm các mật khẩu khác nhau trở thành tương đương và phải được định nghĩa rất rõ nếu hệ thống muốn làm vậy.
- Một hash SHA-256 của từ điển nhỏ **không bảo mật được những từ trong từ điển**. Không lưu plaintext mật khẩu của người dùng thật trong danh sách hay log; các ví dụ đều là chuỗi giả.
- Thư viện password hashing vẫn phải xác minh bằng API `verify()`; không so mật khẩu với chuỗi hash bằng `==`.

## 9. Thực hành Python: xử lý phản hồi range không gọi mạng thật

Ví dụ dưới minh họa logic **chuẩn bị prefix** và **đối chiếu suffix** theo một dịch vụ range giả lập. Nó **không gửi request mạng** và không tự tuyên bố kết quả từ cơ sở dữ liệu rò rỉ thật. Lớp mạng production phải áp dụng hợp đồng API, TLS, timeout, giới hạn tải và kiểm tra định dạng response.

~~~python
import hashlib
import string

HEX = set(string.hexdigits.upper())


def range_query_parts(proposed: str) -> tuple[str, str]:
    digest_hex = hashlib.sha1(
        proposed.encode("utf-8")
    ).hexdigest().upper()
    return digest_hex[:5], digest_hex[5:]


def suffix_seen_in_range(
    response_text: str, expected_suffix: str
) -> bool:
    # Hợp đồng minh họa: mỗi dòng SUFFIX:COUNT.
    if len(expected_suffix) != 35:
        raise ValueError("Invalid suffix length")
    if not set(expected_suffix).issubset(HEX):
        raise ValueError("Invalid suffix encoding")

    for line in response_text.splitlines():
        suffix, separator, count_text = line.strip().partition(":")
        if separator != ":" or len(suffix) != 35:
            continue
        if not set(suffix.upper()).issubset(HEX):
            continue
        if not count_text.isdecimal():
            continue
        # Dữ liệu padding của API có thể có COUNT = 0.
        if suffix.upper() == expected_suffix and int(count_text) > 0:
            return True
    return False


test_password = "mat-khau-demo-khong-dung-that"
prefix, suffix = range_query_parts(test_password)
assert len(prefix) == 5
assert len(suffix) == 35

# Dữ liệu giả để xác nhận thuật toán lookup, không phải leak thực tế.
fake_range_response = f"{suffix}:2\n" + ("A" * 35) + ":0"
assert suffix_seen_in_range(fake_range_response, suffix)
assert not suffix_seen_in_range(("B" * 35) + ":0", suffix)
~~~

Khi tích hợp nhà cung cấp:

1. Truy vấn **chỉ prefix** theo đúng endpoint/method đã được phê duyệt.
2. Không gửi mật khẩu, **không gửi full SHA-1 digest** và không đưa thông tin tài khoản vào query, header hoặc telemetry.
3. Kiểm tra response về kích thước, định dạng, hậu tố hợp lệ và giới hạn xử lý để tránh dữ liệu bất thường.
4. Diễn giải **count dương** là xuất hiện trong tập được nhà cung cấp ghi nhận; count 0 ở mục padding **không phải** bằng chứng mật khẩu bị lộ.
5. Xử lý timeout hoặc lỗi mạng theo một chính sách có chủ đích; đừng tự động tuyên bố “mật khẩu an toàn”.

**Không dùng kết quả range check để xác minh đăng nhập.** Nó chỉ hỗ trợ **chặn đề xuất mật khẩu mới**; việc kiểm tra mật khẩu cũ khi đăng nhập phải đi qua password KDF đã lưu.

## 10. Unicode, chữ hoa/thường và biến thể gần giống

Việc chuẩn hóa ảnh hưởng mạnh đến khả năng khớp denylist và khả năng đăng nhập:

| Câu hỏi | Hướng xử lý |
| --- | --- |
| So khớp `Password` và `password` thế nào? | Có thể xem như cùng nhóm khi **chặn lựa chọn** nếu chính sách định nghĩa, nhưng không tự biến chữ hoa/thường của mật khẩu trước KDF |
| Có `é` dạng ký tự dựng sẵn và dạng kết hợp? | Cần chính sách Unicode nhất quán; tránh đổi quy tắc sau khi tài khoản đã có hash |
| Có tự trim khoảng trắng đầu/cuối? | Không làm âm thầm nếu khoảng trắng là ký tự mật khẩu hợp lệ; điều này có thể đổi bí mật |
| Có chặn toàn bộ chuỗi chứa “password”? | Có thể tăng false positive cho passphrase dài hợp lệ; cần đánh giá ngữ cảnh và chất lượng tập dữ liệu |
| Có áp NFKC/casefold cho toàn bộ mật khẩu trước hash? | Không tự làm trừ khi đã thiết kế rõ, kiểm thử và có kế hoạch tương thích |
| Username/email là Unicode hoặc có biến thể? | Xác định cách so ngữ cảnh theo chính sách, tránh đưa PII vào dịch vụ tra cứu |

**Ví dụ:**

- `Password123` có thể bị chặn nhờ nguồn dữ liệu phổ biến hoặc một chính sách case-insensitive denylist.
- `mat khau bi lo` không đương nhiên yếu chỉ vì chứa khoảng trắng; cần đánh giá cả độ dài, tính dự đoán và dữ liệu bị lộ.
- Một passphrase dài do người dùng tự chọn có thể chứa một từ thông dụng mà vẫn khó đoán hơn nhiều chuỗi ngắn “phức tạp”. Đừng để một quy tắc substring sơ sài loại bỏ hàng loạt lựa chọn tốt.

Với **bcrypt**, nhiều thư viện có giới hạn lịch sử **72 byte** đầu vào. Đây là lý do bổ sung để cân nhắc Argon2id cho ứng dụng mới cần passphrase Unicode dài. Kiểm tra denylist **không giải quyết** giới hạn byte của bcrypt hoặc việc nâng cấp các bản ghi cũ có xử lý đầu vào khác nhau.

## 11. Vấn đề false positive, false negative và trải nghiệm người dùng

Một denylist **không toàn diện** có thể bỏ sót mật khẩu đã bị lộ (*false negative theo tập dữ liệu thực tế*). Ngược lại, nếu nguồn hỏng hoặc bộ lọc xác suất báo có mặt dù không có, người dùng có thể bị từ chối nhầm (*false positive*).

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Danh sách quá nhỏ | Bỏ sót phần lớn mật khẩu phổ biến/bị lộ | Dùng nguồn có độ phủ rộng và lịch cập nhật |
| Bloom filter báo khớp giả | Từ chối một mật khẩu ngoài tập denylist | Có thể xác nhận bằng lookup chính xác trước khi chặn |
| Chặn mọi mật khẩu chứa tên phổ biến ngắn | Tỷ lệ từ chối nhầm cao, UX xấu | Đặt ngưỡng ngữ cảnh và đánh giá chất lượng chính sách |
| Danh sách có dữ liệu không đáng tin | Chặn tùy tiện hoặc đưa dữ liệu độc hại vào pipeline | Kiểm chứng nguồn, chữ ký/checksum, giới hạn định dạng |
| Dịch vụ range lỗi | Không biết mật khẩu có xuất hiện trong nguồn hay không | Chính sách fail-safe minh bạch; không tuyên bố “đã kiểm tra và an toàn” |
| Mật khẩu không khớp list | Người dùng tưởng được xác nhận là “không bị lộ” | Chỉ thông báo rằng nó **đáp ứng kiểm tra hiện tại**, không bảo đảm tuyệt đối |

### Phản hồi cho người dùng nên như thế nào?

Một phản hồi tốt vừa **cụ thể** vừa **không tiết lộ bí mật**:

> Mật khẩu này nằm trong nhóm phổ biến hoặc có nguy cơ đã bị lộ. Vui lòng chọn một mật khẩu khác mà bạn chưa dùng ở dịch vụ nào, hoặc tạo mật khẩu mới bằng trình quản lý mật khẩu.

Tránh yêu cầu đổi ký tự nhỏ trong mật khẩu bị chặn (ví dụ “thêm dấu ! là được”) — các biến thể như vậy thường vẫn dự đoán được. Cũng không nên buộc người dùng nhớ mật khẩu ngẫu nhiên không có công cụ hỗ trợ; hãy hỗ trợ **password manager** và passphrase dài.

## 12. Riêng tư và an toàn khi kiểm tra mật khẩu bị lộ

Để so với denylist, ứng dụng phải xử lý **plaintext password đề xuất** trong thời gian rất ngắn. Đây là vùng dữ liệu nhạy cảm:

- Không gửi plaintext password qua **third-party API**, log, crash reporter, analytics, APM hoặc event bus.
- Nếu dùng range lookup, chỉ gửi prefix digest theo giao thức đã kiểm tra; không kèm email, account ID, IP user hoặc user agent vào dữ liệu tùy biến.
- Dùng TLS với dịch vụ ngoài; kiểm tra chứng chỉ, tên host, timeout và giới hạn retry.
- Không cache plaintext password hoặc full password digest theo user; cache **response theo prefix** có thời hạn và dung lượng giới hạn nếu chính sách cho phép.
- Tránh lấy dữ liệu denylist bằng cách thu thập mật khẩu thật từ các log đăng nhập.
- Không để công cụ support/admin truy cập được mật khẩu người dùng chỉ vì cần kiểm tra denylist; chỉ báo kết quả ở mức cần thiết.
- Nếu lưu danh sách nguồn có thể chứa dữ liệu từ sự cố, phải tuân thủ yêu cầu riêng tư, giấy phép và chính sách xử lý dữ liệu.

**Một sự phân biệt mật mã quan trọng:**

| Dữ liệu | SHA-1/SHA-256 có phù hợp làm giá trị lưu? |
| --- | --- |
| **Mật khẩu người dùng** thường có entropy thấp | **Không** — cần password KDF có salt và work factor |
| **Digest tra cứu danh sách bị lộ** | Có thể dùng theo giao thức index/range đã được đánh giá, **không phải password verifier** |
| **Token ngẫu nhiên đủ entropy** | Digest SHA-256 có thể phù hợp để lưu token verifier, tùy thiết kế |

Không nhầm việc tra cứu mật khẩu bị lộ bằng SHA-1/SHA-256 với việc “băm mật khẩu bằng SHA-1/SHA-256 để lưu database”.

## 13. Xử lý khi nguồn denylist không khả dụng

Nếu denylist là bước kiểm soát bắt buộc mà dịch vụ tra cứu lỗi, ứng dụng phải có **chính sách rõ ràng**, không tùy tiện xử lý theo may rủi.

Một số lựa chọn:

1. **Denylist cục bộ dự phòng:** chặn tập phổ biến/bị lộ đã có, ghi nhận việc nguồn nâng cao đang lỗi và giới hạn retry. Độ phủ có thể thấp hơn bình thường; cần nêu rõ và giám sát.
2. **Tạm hoãn thao tác đặt mật khẩu mới:** nếu chính sách yêu cầu kiểm tra đầy đủ và không có nguồn tin cậy, trả lỗi kỹ thuật thân thiện, không thay credential cũ.
3. **Cho phép ở chế độ suy giảm được phê duyệt:** chỉ khi mô hình rủi ro của tổ chức cho phép, có metric/cảnh báo và quy trình xử lý hậu kỳ phù hợp; không được mặc định coi đó là “đã an toàn”.

Phân biệt **không có match** với **không kiểm tra được**. Nếu API timeout, không coi trạng thái đó là “mật khẩu chắc chắn chưa bị lộ”. Không ghi plaintext để kiểm tra lại trong job nền; nếu cần kiểm tra lại, phải thiết kế một luồng có quyền xác minh và không giữ bí mật của người dùng ngoài thời gian cần thiết.

### Khả năng chịu tải và chống DoS

Một endpoint đăng ký/đổi mật khẩu có thể bị bot lạm dụng để tạo hàng nghìn yêu cầu denylist và Argon2id:

- **Rate limit, kiểm tra kích thước và quyền** trước các bước tốn CPU/RAM hoặc gọi dịch vụ ngoài.
- Cache theo prefix (không theo password) có thể giảm số request range, nhưng cần giới hạn bộ nhớ và TTL.
- Giới hạn đồng thời và timeout cho range API, tránh queue vô hạn hoặc làm cạn connection pool.
- Chỉ chạy KDF khi mật khẩu mới **được chấp nhận**, với cấu hình đã benchmark.
- Không hiển thị khác biệt dễ khai thác để liệt kê tài khoản ở endpoint reset/đổi mật khẩu công khai.

Khi tăng work factor Argon2id hoặc scrypt, cần kiểm tra **RAM đỉnh và số KDF đồng thời**, chứ không chỉ thời gian một phép hash ở tải nhẹ.

## 14. Cập nhật denylist, xử lý mật khẩu cũ và sự cố rò rỉ

Nguồn denylist thay đổi theo thời gian. Một mật khẩu được chấp nhận năm trước có thể xuất hiện trong dữ liệu bị lộ sau đó.

**Không thể tự xem toàn bộ password hash trong DB là “có bị lộ không”** bằng một phép tra cứu denylist đơn giản. Password KDF không cho phép khôi phục plaintext của mọi tài khoản.

Các hướng vận hành:

1. Khi người dùng **đổi/đặt lại mật khẩu**, luôn kiểm tra theo phiên bản denylist hiện hành.
2. Sau **đăng nhập thành công** bằng mật khẩu cũ, ứng dụng có thể kiểm tra bí mật vừa được nhập hợp lệ nếu chính sách và riêng tư cho phép, rồi yêu cầu đổi mật khẩu nếu bị chặn.
3. Nếu nhận cảnh báo credential bị lộ có **bằng chứng gắn với tài khoản cụ thể**, áp dụng phản ứng phù hợp: thông báo, buộc thay hoặc vô hiệu hóa mật khẩu và xem xét MFA/session.
4. Với nguồn denylist mới, có thể gửi **thông báo khuyến nghị đổi mật khẩu** theo chiến lược bảo mật mà không tuyên bố một tài khoản cụ thể đã lộ nếu không có bằng chứng.
5. Không dùng “rehash cùng mật khẩu với cost cao hơn” như cách xử lý bí mật đã bị attacker biết; **phải đổi bí mật** hoặc thu hồi credential.

### Nâng cấp hash không đồng nghĩa kiểm tra denylist

Một bản ghi bcrypt/PBKDF2/scrypt có thể được di chuyển sang Argon2id bằng cách **verify thành công mật khẩu người dùng nhập**, sau đó tạo hash mới với salt và tham số Argon2id. Tuy nhiên:

- Nếu mật khẩu đầu vào **nằm trong denylist**, ưu tiên hướng người dùng **chọn mật khẩu mới** thay vì rehash và tiếp tục sử dụng cùng bí mật.
- Nếu chỉ tăng cost trong đợt migration, không khẳng định mật khẩu cũ đã được kiểm tra chất lượng.
- Với tài khoản đã bị xâm nhập, phải đánh giá thu hồi session/refresh token và kênh khôi phục, không chỉ thay thuật toán lưu trữ.

## 15. Phương pháp kiểm thử denylist

Đội triển khai nên kiểm thử bằng **mật khẩu giả và dữ liệu thử**, không dùng mật khẩu thật của người dùng hoặc dữ liệu rò rỉ chứa thông tin nhận dạng.

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Mật khẩu nằm chính xác trong denylist | Bị từ chối trước khi lưu verifier |
| Biến thể hoa/thường đã được chính sách bao phủ | Bị từ chối; không tự thay đổi mật khẩu trước KDF |
| Mật khẩu chứa tên dịch vụ hoặc username rõ ràng | Bị từ chối theo ngưỡng ngữ cảnh đã quy định |
| Passphrase dài không khớp denylist | Được chấp nhận nếu đáp ứng toàn bộ các điều kiện khác |
| Mật khẩu UTF-8 có dấu/emoji | Xử lý byte/ký tự nhất quán, không cắt/truncate âm thầm |
| Mật khẩu vượt giới hạn input | Bị từ chối có kiểm soát trước KDF và external lookup |
| Range API trả suffix đúng với count > 0 | Kết luận có trong tập nhà cung cấp; từ chối theo chính sách |
| Range API chỉ có suffix với count = 0 | Không coi mục padding là password bị lộ |
| Range API lỗi hoặc timeout | Theo đúng chính sách suy giảm/hoãn; không kết luận “an toàn” |
| Bloom filter báo match giả | Có cơ chế xác nhận hoặc xử lý false positive theo thiết kế |
| Tập denylist được cập nhật | Phiên bản mới được nạp nguyên tử, có metadata và rollback |
| Mật khẩu nằm ngoài denylist | Vẫn được hash bằng Argon2id/scrypt/bcrypt/PBKDF2, salt mới |
| Nhiều request đăng ký đồng thời | Rate limit và giới hạn KDF/lookup hoạt động theo năng lực |
| Đăng nhập mật khẩu sai nhưng nằm trong denylist | Không tự suy ra account, không bỏ qua verify hoặc khóa nạn nhân |
| Đăng nhập thành công với mật khẩu hiện bị chặn | Quy trình đổi mật khẩu diễn ra sau xác minh, có bảo vệ phiên |
| Kiểm tra log/APM/analytics | Không thấy plaintext, full hash tra cứu hay thông tin truy vấn nhạy cảm |

### Chỉ số vận hành nên theo dõi

- Tỷ lệ mật khẩu mới bị từ chối **theo nhóm lý do tổng hợp**; không ghi giá trị mật khẩu.
- Tuổi và phiên bản nguồn denylist, lỗi cập nhật, số bản ghi và tỷ lệ tải thành công.
- Thời gian tra cứu p50/p95/p99, cache hit rate theo prefix và số timeout/rate-limit upstream.
- Tỷ lệ nhánh xử lý suy giảm, lỗi create/change/reset do hệ thống denylist không sẵn sàng.
- CPU/RAM và số phép KDF đồng thời ở luồng thay mật khẩu.
- Chỉ số người dùng phải thử nhiều lần để chọn mật khẩu, để nhận diện quy tắc chặn quá rộng.

Không biến metric thành **cơ sở dữ liệu những mật khẩu người dùng đã thử**. Ngay cả token/digest một chiều của mật khẩu đề xuất cũng có thể bị thử từ điển nếu bị ghi lại và liên kết với người dùng.

## 16. Những hiểu nhầm thường gặp

**“Mật khẩu qua denylist thì chắc chắn an toàn.”** Không. Danh sách có thể thiếu dữ liệu; còn phải xét độ dài, khả năng đoán, không tái sử dụng, KDF và bảo vệ đăng nhập.

**“Chỉ cần bật Argon2id, không cần denylist.”** Sai về mục tiêu phòng ngừa mật khẩu phổ biến. Cost tăng giá mỗi phép thử; mật khẩu đã lộ có thể bị thử rất sớm.

**“Denylist có thể thay thế salt.”** Sai. Salt ngẫu nhiên riêng cho mỗi hash là thành phần khác; denylist chỉ quyết định chấp nhận bí mật mới hay không.

**“Chỉ dùng vài regex yêu cầu hoa/thường/số/ký tự đặc biệt là đủ.”** Không. Các mật khẩu đã bị lộ có thể đáp ứng các quy tắc hình thức. Nên kiểm tra nguồn phổ biến/bị lộ và ngữ cảnh.

**“Cứ cấm mọi chuỗi chứa một từ trong denylist là an toàn nhất.”** Không. Chặn substring quá rộng có thể làm passphrase dài khó dùng, tăng false positive mà không bảo đảm chống các biến thể khác.

**“Gửi plaintext password cho dịch vụ kiểm tra bị lộ là bắt buộc.”** Không. Có thể dùng dữ liệu cục bộ hoặc giao thức range/k-anonymity gửi chỉ phần prefix.

**“k-anonymity đảm bảo nhà cung cấp không suy ra bất kỳ điều gì.”** Không. Nhà cung cấp vẫn có thể thấy prefix và metadata mạng/thời gian; cần đánh giá quyền riêng tư và mô hình đe dọa.

**“Dùng SHA-1 khi range lookup nghĩa là SHA-1 an toàn để lưu mật khẩu.”** Sai. SHA-1 ở đây chỉ là công cụ tra chỉ mục; verifier vẫn phải dùng password KDF.

**“Range API không trả match tức là mật khẩu chắc chắn chưa bị lộ.”** Không. Kết quả chỉ phản ánh phạm vi dữ liệu và thời điểm của nhà cung cấp.

**“Nếu dịch vụ denylist timeout, có thể báo mật khẩu đã kiểm tra là an toàn.”** Sai. Đây là **không kiểm tra được**, phải xử lý riêng theo chính sách.

**“Kẻ lạ nhập mật khẩu bị chặn vào trang đăng nhập là lý do khóa tài khoản.”** Sai. Đừng dùng dữ liệu do người chưa xác thực gửi để gây denial of service cho chủ tài khoản.

**“Mật khẩu cũ đã được hash thì có thể lấy lại để so denylist khi cập nhật danh sách.”** Sai. KDF được thiết kế để không giải ngược; có thể kiểm tra khi người dùng xác minh hợp lệ hoặc qua quy trình đặt lại.

## 17. Checklist triển khai password denylist

- [ ] Xác định phạm vi: đăng ký, đổi mật khẩu, reset và credential phụ được hỗ trợ.
- [ ] Dùng nguồn phổ biến/bị lộ uy tín, được cập nhật, có quyền sử dụng hợp lệ và phiên bản rõ ràng.
- [ ] Bổ sung các quy tắc ngữ cảnh đã kiểm thử (tên dịch vụ, username/email), tránh chặn quá rộng.
- [ ] Hỗ trợ passphrase dài và password manager; không cắt mật khẩu âm thầm.
- [ ] Định nghĩa rõ cách xử lý Unicode, hoa/thường và byte ở bước **tra denylist**, không vô ý thay mật khẩu trước KDF.
- [ ] Kiểm tra mật khẩu mới **trước** khi tạo/lưu hash; phản hồi lý do dễ hiểu mà không log bí mật.
- [ ] Nếu dùng nguồn local, có kiểm chứng bản cập nhật, rollback và metric độ cũ.
- [ ] Nếu dùng Bloom filter, đánh giá false positive và cơ chế xác nhận.
- [ ] Nếu dùng range API, chỉ gửi prefix, dùng TLS, timeout, giới hạn retry và xử lý count 0 đúng.
- [ ] Không gửi plaintext hoặc full digest gắn account tới nhà cung cấp; không log prefix kèm danh tính nếu không cần.
- [ ] Có chính sách suy giảm khi nguồn không hoạt động; không coi lỗi tra cứu là “không bị lộ”.
- [ ] Dùng rate limit và giới hạn đồng thời trước những thao tác nặng hoặc gọi mạng.
- [ ] Chỉ lưu mật khẩu được chấp nhận bằng Argon2id/scrypt/bcrypt/PBKDF2 với salt và work factor đã benchmark.
- [ ] Khi cần nâng cấp hash cũ, xác minh trước; nếu mật khẩu đang bị chặn, hướng đổi sang **bí mật mới**.
- [ ] Không khóa tài khoản chỉ vì một người chưa xác thực thử mật khẩu có trong denylist.
- [ ] Kiểm thử account enumeration, concurrency, Unicode, lỗi upstream, false positive và không lộ log.
- [ ] Khi có bằng chứng credential bị lộ, xử lý sự cố, buộc đổi/thu hồi password và session nếu phù hợp.

## 18. Câu hỏi tự kiểm tra

1. **Password denylist dùng để làm gì?** Chặn việc chọn mật khẩu quá phổ biến, đã bị lộ hoặc dễ đoán theo ngữ cảnh trước khi lưu credential.
2. **Vì sao Argon2id không tự làm mật khẩu `123456` mạnh?** Vì mật khẩu ấy có thể là ứng viên đầu tiên attacker thử, dù mỗi phép thử tốn tài nguyên.
3. **Denylist có thay thế salt không?** Không. Salt giúp mỗi password hash có bài toán riêng; denylist giúp loại bí mật không nên chọn.
4. **Kiểm tra denylist nên làm ở thời điểm nào?** Khi tạo, đổi hoặc đặt lại mật khẩu; với credential cũ có thể đánh giá sau xác minh thành công và yêu cầu đổi.
5. **Có thể biết mật khẩu gốc trong Argon2id hash có nằm trong denylist chỉ bằng cách đọc DB không?** Không. KDF được thiết kế để không giải ngược plaintext.
6. **Range lookup thường gửi dữ liệu gì?** Theo giao thức đã mô tả, chỉ 5 ký tự hex đầu của SHA-1 digest, không phải mật khẩu hoặc full digest.
7. **Tại sao SHA-1 ở range lookup không có nghĩa nên lưu mật khẩu bằng SHA-1?** Vì một bên là chỉ mục tra cứu, bên kia là password verifier chống dò ngoại tuyến.
8. **Một mục trong range response có count = 0 nghĩa là gì?** Có thể là padding; không được coi là bằng chứng mật khẩu xuất hiện trong nguồn.
9. **Khi upstream denylist không truy cập được, có được báo “mật khẩu an toàn” không?** Không. Phải theo chính sách fallback/hoãn và giám sát lỗi.
10. **Bloom filter có điểm yếu nào?** Có thể báo match giả, dẫn tới từ chối nhầm nếu không có bước xác nhận phù hợp.
11. **Vì sao không nên lowercase mật khẩu thật trước khi băm chỉ để check denylist?** Vì điều đó thay đổi bí mật được xác minh và có thể làm nhiều mật khẩu khác nhau thành tương đương.
12. **Nếu mật khẩu đã lộ, tăng work factor và rehash cùng mật khẩu có đủ không?** Không. Phải đổi hoặc vô hiệu hóa bí mật đã lộ; xem xét thu hồi phiên và MFA.

**Ghi nhớ:** **Password denylist** giúp ngăn người dùng chọn **mật khẩu phổ biến, đã bị lộ hoặc dễ đoán**, đặc biệt hữu ích khi attacker thử các ứng viên ưu tiên ngoại tuyến. Hãy kiểm tra denylist **trước khi tạo hash mới**, bảo vệ plaintext trong quá trình tra cứu, cân nhắc danh sách cục bộ hoặc range lookup với đánh giá quyền riêng tư, và xử lý nguồn không sẵn sàng đúng chính sách. Mật khẩu được chấp nhận vẫn phải lưu bằng **Argon2id, scrypt, bcrypt hoặc PBKDF2** với salt và cost phù hợp, cùng rate limit, MFA và quản lý phiên.
