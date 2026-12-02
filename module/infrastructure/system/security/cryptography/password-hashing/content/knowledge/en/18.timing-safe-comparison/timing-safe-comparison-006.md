# Timing qua mạng: phát hiện và giảm rò rỉ thời gian trong đăng nhập

## 1. Timing qua mạng là gì?

**Timing qua mạng** (*remote timing side-channel*) là hiện tượng một người quan sát thời gian phản hồi của hệ thống từ xa có thể suy luận một phần thông tin mà ứng dụng không chủ định công bố. Trong ứng dụng đăng nhập, tín hiệu có thể đến từ cách so sánh bí mật, việc tồn tại hay không tồn tại của tài khoản, thuật toán xác minh mật khẩu, trạng thái khóa tài khoản hoặc các nhánh xử lý khác.

Ví dụ, hai yêu cầu đăng nhập đều nhận thông báo **“Thông tin đăng nhập không hợp lệ”**, nhưng:

- Với tài khoản **không tồn tại**, máy chủ trả lời sau khi tra cứu rồi bỏ qua bước xác minh hash.
- Với tài khoản **tồn tại**, máy chủ gọi Argon2id hoặc bcrypt trước khi trả lời.

Nếu sự chênh lệch thời gian có tính hệ thống, kẻ quan sát có thể tìm cách suy ra **tài khoản nào đã được đăng ký**, dù nội dung phản hồi giống nhau. Đây là một dạng *account enumeration* qua thời gian.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, cần hiểu timing để xây dựng luồng **lưu và xác minh mật khẩu an toàn**, không chỉ chọn Argon2id/bcrypt/scrypt/PBKDF2 với salt và work factor tốt. Một KDF mạnh chống dò đoán ngoại tuyến không tự đảm bảo mọi nhánh của API đăng nhập đều tránh được rò rỉ qua thời gian.

> **Ý chính:** “Constant-time” là đặc tính mong muốn của một **phép xử lý bí mật cụ thể**, không phải lời hứa rằng **mọi request HTTP có cùng độ trễ**. An toàn đòi hỏi thiết kế cả so sánh bí mật, đường xử lý xác thực, phản hồi, kiểm soát lạm dụng và giám sát.

## 2. Vì sao kẻ quan sát từ xa có thể thấy thời gian?

Khi client gửi request đến server, client có thể đo khoảng thời gian từ lúc gửi tới lúc nhận phản hồi. Thời gian này gồm nhiều thành phần:

\[
T_{\text{response}} \approx
T_{\text{network}}+
T_{\text{gateway}}+
T_{\text{queue}}+
T_{\text{database}}+
T_{\text{KDF}}+
T_{\text{logic}}+
T_{\text{response-body}}.
\]

Đây là cách phân rã **khái niệm**, không phải các đại lượng luôn tách được bằng đồng hồ của client. Một số công đoạn có thể chồng lấp hoặc bị ảnh hưởng bởi lập lịch luồng, cache, truyền dữ liệu và tải hệ thống.

Yếu tố gây dao động bao gồm:

- Khoảng cách mạng, độ trễ đường truyền và thay đổi tuyến.
- TCP/TLS handshake, connection reuse và kết nối bị tái lập.
- Reverse proxy, CDN, API gateway, load balancer và giới hạn tốc độ.
- DB/cache nóng hay lạnh, contention, hàng đợi của worker.
- CPU scheduling, GC, bộ nhớ, các request đồng thời và thao tác I/O.
- Sự khác biệt về kích thước nội dung phản hồi, redirect, cookie hoặc header.

**TLS mã hóa nội dung truyền**, nhưng không tự làm các request có cùng thời lượng. Khách hàng vẫn biết lúc mình gửi request và lúc có phản hồi. Do đó không thể coi “đã dùng HTTPS” là biện pháp xử lý toàn bộ timing side-channel.

~~~mermaid
flowchart LR
    A["Client gửi HTTPS request"] --> B["Internet / proxy / gateway"]
    B --> C["Tra cứu tài khoản"]
    C --> D{"Nhánh xử lý xác thực"}
    D -->|"Có hash cần verify"| E["Argon2id / bcrypt / scrypt / PBKDF2"]
    D -->|"Bỏ qua verify"| F["Trả về ngay"]
    E --> G["Response HTTPS"]
    F --> G
    G --> H["Client quan sát thời gian"]
~~~

Sơ đồ cho thấy rò rỉ có thể xuất hiện **ngay cả khi bản thân phép so sánh hash đã được thực hiện bằng hàm an toàn**. Nhánh “bỏ qua verify” làm lộ một khác biệt chi phí lớn hơn nhiều so với phép so byte.

## 3. Rò rỉ timing ở so sánh bí mật

Một hàm so sánh thông thường có thể dừng ngay khi tìm thấy byte khác nhau:

~~~python
def unsafe_equals(expected: bytes, supplied: bytes) -> bool:
    if len(expected) != len(supplied):
        return False
    for a, b in zip(expected, supplied):
        if a != b:  # Thoát sớm tại vị trí khác đầu tiên.
            return False
    return True
~~~

Nếu chi phí xử lý phụ thuộc vào số byte đầu tiên trùng nhau, thời gian chạy có thể phụ thuộc vào thông tin bí mật. Trong điều kiện thuận lợi, nhiều lần đo có thể giúp phân biệt một số trường hợp. **Đây là ví dụ mã không nên dùng để so sánh bí mật**.

Trong Python, dùng `hmac.compare_digest()` khi so sánh hai giá trị bí mật đã được chuyển sang **cùng kiểu dữ liệu** và có định dạng mong đợi:

~~~python
import hmac

def compare_fixed_size_tags(
    expected_tag: bytes, supplied_tag: bytes
) -> bool:
    # Trong giao thức thực, phải kiểm tra định dạng/độ dài ở biên.
    if len(expected_tag) != 32 or len(supplied_tag) != 32:
        return False
    return hmac.compare_digest(expected_tag, supplied_tag)
~~~

Hàm trên là ví dụ cho **tag/HMAC hoặc digest 32 byte**, không phải thay thế hàm xác minh **mật khẩu**. Với Argon2id/bcrypt/scrypt/PBKDF2, dùng **API xác minh của thư viện password hashing**. Đừng tự lấy digest rồi so sánh bằng `==` hoặc tự tạo công thức hashing.

### “Constant-time” chính xác đến mức nào?

Trong ngữ cảnh so sánh, một triển khai *timing-safe* thường tránh để **vị trí byte khác đầu tiên** quyết định số công việc; tuy nhiên:

- Đầu vào **khác độ dài hoặc khác kiểu** vẫn có thể dẫn đến đường xử lý khác. Tài liệu `compare_digest()` không hứa giấu mọi thông tin về độ dài.
- Việc chuyển mã, phân tích JSON, parse Base64, cấp phát bộ nhớ, exception và I/O bên ngoài hàm so sánh vẫn có thể mất thời gian khác.
- Lệnh mức cao `==` trong Python/JavaScript không có cam kết *constant-time* cho dữ liệu bí mật.
- Ngay cả thư viện mật mã tối ưu cũng cần được cập nhật, kiểm thử trong runtime/phần cứng và mô hình đe dọa phù hợp.

**Không nên nói:** “Dùng `compare_digest()` là endpoint đăng nhập sẽ phản hồi trong thời gian hằng số.” Điều đúng là hàm này hạn chế một **loại rò rỉ cụ thể trong so sánh**.

## 4. Rò rỉ lớn hơn thường nằm ở nhánh xác thực

Nhiều lỗi timing từ xa không xuất phát từ phép so byte nhỏ mà đến từ các nhánh nghiệp vụ:

| Tình huống | Nhánh có thể nhanh hơn | Nhánh có thể chậm hơn | Thông tin có nguy cơ lộ |
| --- | --- | --- | --- |
| Tài khoản không tồn tại | Bỏ qua password KDF | Tài khoản tồn tại, chạy bcrypt/Argon2id | Tồn tại tài khoản |
| Mật khẩu sai hoặc đúng | Trả về ngay sau verify | Xử lý MFA, ghi session, cập nhật lịch sử | Trạng thái xác thực hoặc bước tiếp theo |
| Tài khoản bị khóa/vô hiệu hóa | Từ chối trước KDF | Tài khoản hoạt động, chạy KDF | Trạng thái tài khoản |
| Hash cũ và hash mới | SHA-256 legacy rất nhanh | Argon2id có work factor cao | Loại/tuổi bản ghi credential |
| Đăng nhập cần rehash | Chỉ verify | Verify và tạo hash mới | Trạng thái nâng cấp hash |
| Tra cứu DB/cache | Cache hit | Cache miss hoặc truy vấn DB tốn thời gian | Sự tồn tại hoặc trạng thái đối tượng |
| Token không hợp lệ | Parse lỗi sớm | MAC hoặc chữ ký được xác minh đầy đủ | Loại sai khác của token |

Không phải mọi khác biệt thời gian là lỗ hổng có thể khai thác. Một rủi ro trở nên đáng quan tâm khi attacker có thể **điều khiển đầu vào**, đo đủ chính xác và suy ra thông tin cần được bảo vệ với mức tin cậy đáng kể.

### Case study: account enumeration

Giả sử ứng dụng trả HTTP 401 với cùng thông báo cho mọi lần nhập sai. Logic:

~~~text
user = database.find(username)
if user is None:
    return generic_auth_failure()

valid = password_hasher.verify(user.password_hash, password)
if not valid:
    return generic_auth_failure()
~~~

Trong trường hợp này, nhánh không tồn tại thiếu hoàn toàn chi phí KDF. Dù cả hai trả lỗi giống nhau, **thời gian phục vụ có thể khác**. Một cách giảm khác biệt là chạy **dummy password hash verification** với tham số được kiểm soát cho trường hợp không tìm thấy tài khoản, sau khi đã áp dụng rate limit và các kiểm soát tài nguyên.

Việc bổ sung dummy hash **không đủ bảo đảm** chống mọi dạng account enumeration. Cần kiểm tra cả trạng thái HTTP, nội dung lỗi, kích thước phản hồi, redirect, cookie, header và các bước xử lý liên quan.

## 5. Mô hình nhiễu: timing qua mạng có luôn khai thác được không?

**Không.** Độ trễ mạng chứa nhiều biến thiên. Một khác biệt ở cấp microsecond trong một phép so sánh đơn lẻ có thể rất khó quan sát qua Internet; một khác biệt hàng chục hoặc hàng trăm millisecond do bỏ qua Argon2id có thể nổi bật hơn trong một số điều kiện.

Nhưng **nhiễu không phải biện pháp bảo mật đáng tin cậy**. Nếu chênh lệch có hệ thống và người quan sát có thể thu thập nhiều mẫu, thống kê đôi khi giúp phân biệt các nhóm dù từng phép đo riêng lẻ không rõ.

Ví dụ **số liệu giả định, không phải kết quả đo thực tế**:

| Loại yêu cầu | p50 tổng phản hồi | p95 tổng phản hồi | Cách diễn giải |
| --- | ---: | ---: | --- |
| Nhóm A, bỏ qua KDF | 42 ms | 88 ms | Nhanh hơn về trung vị |
| Nhóm B, chạy Argon2id | 168 ms | 230 ms | Chi phí KDF có thể làm chênh đáng kể |
| Nhóm C, cùng KDF nhưng DB/cache khác nhau | 166 ms | 305 ms | Độ trễ đuôi cao không chứng minh lỗi so sánh bí mật |

Các con số chỉ minh họa tại sao cần xem **phân bố thời gian**, không chỉ một request hoặc một giá trị trung bình. Chênh lệch giữa hai nhóm có thể do cache, database hoặc proxy chứ không nhất thiết do việc lộ mật khẩu; cần điều tra bằng **quan sát phía server** và thử nghiệm trong môi trường được phép.

### Những sai lầm khi diễn giải

- “Có jitter nên timing attack chắc chắn không thể thực hiện”: **sai**.
- “Hai request khác nhau 20 ms chứng minh một lỗ hổng”: **không đủ dữ liệu**.
- “p50 gần bằng nhau nghĩa là không có rò rỉ”: **không đủ**; còn p95/p99 và các nhóm trường hợp khác.
- “Độ trễ đầu-cuối là thời gian của hàm so sánh”: **sai**; nó gồm nhiều thành phần.
- “Không có khác biệt trong một máy thử là chứng minh constant-time”: **sai**; độ nhạy phép đo và mô hình đe dọa có giới hạn.

## 6. Phân biệt thời gian tính password KDF với timing leak

Password KDF được thiết kế để **cố ý tốn tài nguyên**. Đây là một phần của cơ chế bảo vệ trước dò đoán ngoại tuyến.

| Thuật toán | Chi phí nổi bật | Điều cần lưu ý về timing đăng nhập |
| --- | --- | --- |
| **Argon2id** | Bộ nhớ `m`, số lượt `t`, song song `p` | Các bản ghi cost khác nhau có thể mất thời gian verify khác nhau; cần quản lý tải RAM |
| **bcrypt** | Cost tăng theo thang gần lũy thừa 2 | Hai bản ghi có cost khác nhau có thể có thời gian verify khác biệt rõ |
| **scrypt** | Chi phí bộ nhớ và CPU qua `N, r, p` | Độ trễ và bộ nhớ đỉnh còn phụ thuộc tải và implementation |
| **PBKDF2** | Số vòng lặp với HMAC/PRF | Độ trễ thường tăng khi số vòng tăng; ít đặc tính memory-hard hơn Argon2id/scrypt |

Khi xác minh, thư viện thường dùng **salt và cost của bản ghi đã lưu**. Vì vậy, trong giai đoạn di chuyển hệ thống, người dùng có hash cũ và hash mới có thể tạo ra những phân bố thời gian khác nhau.

Không nên cố xử lý khác biệt bằng cách **giảm work factor** hoặc bỏ KDF. Cần ưu tiên:

1. Tạo hash mới bằng cấu hình bảo mật được phê duyệt.
2. Có kế hoạch rehash khi người dùng xác minh thành công và cập nhật bản ghi có điều kiện.
3. Xác định thời hạn hỗ trợ thuật toán cũ hoặc áp dụng đặt lại mật khẩu khi cần.
4. Giám sát timing và độ trễ tổng thể, không để sự khác biệt vô tình tiết lộ thông tin không cần thiết qua API.

Không có quy tắc rằng mọi bản ghi phải **tốn đúng cùng số mili giây**. Việc cần làm là giảm rò rỉ có ý nghĩa trong những nhánh không cần công khai, đồng thời duy trì an toàn KDF và khả năng phục vụ.

## 7. Thiết kế phòng thủ cho tài khoản không tồn tại

Một kỹ thuật hữu ích là sử dụng **dummy hash** có cấu hình KDF hợp lệ cho trường hợp không có tài khoản. Server vẫn trả chi phí xác minh tương tự, thay vì trả lỗi ngay sau tra cứu.

Ví dụ Python dưới đây minh họa logic xác minh bằng **argon2-cffi** trên dữ liệu thử **trong bộ nhớ**. Nó không phải API production hoàn chỉnh; để đơn giản, không bao gồm HTTP, repository, MFA và rate limit thật.

~~~python
# Cài đặt: python -m pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB; benchmark trước production.
    parallelism=1,
    hash_len=32,
    salt_len=16,
)

TEST_USERS = {
    "demo@example.test": {
        "hash": hasher.hash("vi-du-passphrase-chi-dung-cho-test"),
        "enabled": True,
    }
}

# Tạo trước và giữ ổn định; cùng chính sách cost với bản ghi đang dùng.
DUMMY_HASH = hasher.hash("dummy-credential-khong-dung-dang-nhap")


def check_credentials(identifier: str, supplied_password: str) -> bool:
    # Production phải rate-limit và giới hạn input trước khi gọi hàm.
    record = TEST_USERS.get(identifier)
    stored_hash = record["hash"] if record is not None else DUMMY_HASH

    try:
        password_matches = hasher.verify(stored_hash, supplied_password)
    except (VerificationError, InvalidHashError):
        password_matches = False

    return bool(
        record is not None
        and record["enabled"]
        and password_matches
    )


assert check_credentials(
    "demo@example.test", "vi-du-passphrase-chi-dung-cho-test"
)
assert not check_credentials("nobody@example.test", "bat-ky")
assert not check_credentials("demo@example.test", "mat-khau-sai")
~~~

Điểm chính trong code:

- Tài khoản không tồn tại cũng chạy phép `verify()` với một hash hợp lệ, cùng họ thuật toán và cost đã định.
- Kết quả **không thể được coi là đăng nhập hợp lệ** khi record thực không tồn tại, dù phép verify với dummy hash vô tình trả `True`.
- Không tạo dummy hash mới **trong mỗi request**, vì đó là công việc tạo KDF thêm không cần thiết và làm độ trễ biến thiên khó kiểm soát.
- Chỉ xác minh password hash bằng **API thư viện**. Không tự so byte password với hash hay đưa mật khẩu plaintext vào database.

### Giới hạn của cách tiếp cận

**Dummy hash không bảo đảm hai loại request có thời gian hằng số:**

1. Tra cứu tài khoản có thể có hit/miss cache và thời gian DB khác nhau.
2. Hash cũ có thể dùng cost khác dummy hash hiện hành.
3. Tài khoản bị khóa, vô hiệu hóa, chuyển MFA hoặc cần rehash có nhánh riêng.
4. Số phép KDF đồng thời làm CPU/RAM/hàng đợi thay đổi.
5. HTTP response, cookie, redirect, logging và exception có thể tạo khác biệt.

Mặt khác, dummy hash làm tăng chi phí cho **tất cả username giả**. Nếu không có rate limit, bot có thể khiến máy chủ tốn CPU/RAM chỉ bằng các yêu cầu vào tài khoản không tồn tại. Do đó cần **giới hạn tốc độ trước KDF**, giới hạn số phép KDF đồng thời, hàng đợi hữu hạn và giám sát khả năng chịu tải.

## 8. Phản hồi HTTP cũng là một kênh tiết lộ

Ngay cả khi tổng thời gian gần nhau, endpoint đăng nhập vẫn có thể vô tình lộ thông tin:

| Quan sát từ client | Ví dụ sai | Biện pháp |
| --- | --- | --- |
| **Nội dung lỗi** | “Tài khoản không tồn tại” so với “Mật khẩu sai” | Dùng thông báo chung cho thất bại xác thực |
| **HTTP status** | 404 cho username không có, 401 cho password sai | Thiết kế mã trạng thái nhất quán cho cùng lớp thất bại |
| **Độ dài response** | Một nhánh có thêm nhiều thông tin chi tiết | Cân nhắc thống nhất schema/body cho lỗi nhạy cảm |
| **Redirect** | Nhánh tài khoản thật chuyển tới một trang khác dù chưa xác thực | Chỉ chuyển bước theo chính sách và mức xác minh thích hợp |
| **Set-Cookie / session** | Tạo phiên đặc biệt ở một nhánh thất bại | Không cấp phiên đăng nhập trước khi xác thực đủ |
| **Rate-limit behavior** | Ngưỡng throttle khác nhau vô tình giúp dò username | Đánh giá sự khác biệt như một phần mô hình đe dọa |
| **Timing** | Bỏ qua KDF hoặc gọi DB khác nhau | Kiểm thử các nhánh thật và giảm chênh có ý nghĩa |

**Không phải mọi bước sau khi mật khẩu đúng đều phải ngụy trang thành lỗi.** Một ứng dụng có thể yêu cầu MFA sau khi xác minh yếu tố đầu tiên. Mục tiêu là không tiết lộ **thông tin không cần thiết** trước mức xác minh thích hợp, không phải biến tất cả luồng HTTP thành cùng một phản hồi bất kể trạng thái.

### TLS giúp gì và không giúp gì?

TLS bảo vệ bí mật mật khẩu và nội dung response khi truyền, nên phải dùng cho đăng nhập. Nhưng TLS **không che được thời gian request/response** khỏi chính client đang gửi yêu cầu. Nó cũng không tự ngăn cache, redirect, kích thước phản hồi hoặc các trường hợp thành công/thất bại có hành vi khác.

## 9. Có nên thêm thời gian trễ ngẫu nhiên để che timing?

Thêm `sleep(random_delay)` hoặc cố định phản hồi tối thiểu có thể **làm số đo khó phân biệt hơn** trong một số tình huống, nhưng không phải biện pháp bảo vệ cốt lõi.

Ví dụ:

~~~python
# Không coi đây là biện pháp đủ để chống timing attack.
import random
import time

def weak_timing_mask():
    time.sleep(random.uniform(0.05, 0.15))
~~~

Vì sao không nên phụ thuộc vào cách này?

- Nếu hai nhánh có độ trễ **hệ thống khác nhau**, thêm jitter ngẫu nhiên không nhất thiết loại bỏ khả năng phân biệt khi có đủ mẫu.
- Ngủ theo thời gian cố định có thể làm tăng queue, tiêu thụ kết nối/worker và giảm khả năng chịu tải.
- Độ trễ ngẫu nhiên có thể không che được **lỗi trả khác**, redirect, trạng thái HTTP hoặc kích thước phản hồi.
- Việc kiểm tra “đã chờ đủ lâu chưa?” cũng có thể bị ảnh hưởng bởi scheduling, timeout và các bước xử lý sau đó.

Nếu một hệ thống có biện pháp đệm thời gian ở tầng giao thức cho một đe dọa cụ thể, nó phải được thiết kế và đánh giá độc lập. **Ưu tiên sửa nguyên nhân rò rỉ**: dùng phép so sánh thích hợp, tránh bỏ qua KDF theo trạng thái nhạy cảm, thống nhất phản hồi, áp dụng chính sách xác thực và kiểm soát tải.

## 10. Đánh giá timing trong môi trường kiểm thử được phép

Timing side-channel đòi hỏi đánh giá bằng **mô hình đe dọa**, kiểm thử và số đo. Không nên tự suy đoán từ cảm giác “endpoint trả hơi chậm” hay chạy thử trên một dịch vụ bên ngoài khi chưa có quyền kiểm thử.

### 10.1. Xây bộ trường hợp kiểm thử

Tạo tài khoản **giả lập do đội kiểm thử quản lý** và xác định tình huống:

1. Username **không tồn tại** + mật khẩu thử.
2. Username **có tồn tại** + mật khẩu sai.
3. Tài khoản bị **vô hiệu hóa**, với dữ liệu do đội kiểm thử kiểm soát.
4. Tài khoản có **hash cũ** và **hash mới** ở các tham số KDF đã được phê duyệt.
5. Tài khoản cần MFA và tài khoản không cần MFA ở mức đã xác thực phù hợp.
6. Token giả lập có đúng/sai định dạng, nếu cùng endpoint kiểm tra token.

Giữ cố định những biến không cần thay đổi: môi trường, cấu hình, proxy, CPU quota, kích thước request, kết nối TLS và tình trạng DB/cache khi có thể. Tránh gửi khối lượng request gây ảnh hưởng hệ thống production.

### 10.2. Đo cả phía client lẫn server

**Phía client** theo dõi thời gian tổng thể và các trạng thái HTTP quan sát được. **Phía server** nên có metric nội bộ theo giai đoạn: tra cứu, KDF verify, queue wait, xử lý MFA, rehash và ghi phiên.

Không ghi **mật khẩu, hash, token, salt nhạy cảm hoặc pepper** vào log. Với salt công khai vẫn nên tránh log giá trị thực nếu không phục vụ điều tra; metric thường chỉ cần thuật toán, nhóm cấu hình và trạng thái tổng hợp.

### 10.3. Đọc phân bố thay vì một mẫu

Sử dụng nhiều mẫu từ **mỗi nhóm**, chạy xen kẽ các trường hợp thử để giảm sai lệch do biến động tải theo thời gian; ghi p50, p95, p99 nếu số mẫu đủ lớn và quan sát mức biến thiên.

| Chỉ số | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **Median / p50** | Độ trễ điển hình | Có thể che đuôi chậm và tải ngắn hạn |
| **p95 / p99** | Phân vị đuôi của độ trễ | Cần đủ mẫu, dễ nhiễu nếu mẫu nhỏ |
| **Spread / khoảng phân tán** | Mức dao động, giúp nhận biết nhiễu | Không tự chứng minh có/không có kênh rò rỉ |
| **Tỷ lệ timeout/throttle** | Hành vi khi quá tải/giới hạn | Có thể tạo độ lệch đo nếu hai nhóm bị xử lý khác |
| **KDF duration phía server** | Xác nhận đã chạy hash với cost dự kiến | Không bao quát mọi đường HTTP và DB |

Không có **một ngưỡng mili giây cố định** chứng minh an toàn. Cần xem mức thông tin bị lộ, khả năng lấy mẫu, tải giả định và cấu trúc response. Việc không thấy khác biệt trong một phép thử **không phải bằng chứng toán học của constant-time**.

## 11. Ví dụ Python phân tích số đo đã thu thập

Ví dụ dưới dùng **dữ liệu giả định được nhập sẵn**, hoàn toàn không gửi request qua mạng. Nó minh họa cách tổng hợp p50/p95 cho hai nhóm kết quả mà đội kiểm thử đã thu thập.

~~~python
import math
import statistics

# Thời gian giả định theo mili giây, KHÔNG phải kết quả kiểm thử thật.
missing_user_ms = [82, 79, 101, 75, 89, 88, 93, 84, 110, 78]
wrong_password_ms = [156, 143, 151, 164, 147, 171, 160, 154, 182, 149]


def summary(samples_ms: list[float]) -> dict:
    ordered = sorted(samples_ms)
    p95_idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return {
        "count": len(ordered),
        "median_ms": statistics.median(ordered),
        "p95_ms": ordered[p95_idx],
        "min_ms": ordered[0],
        "max_ms": ordered[-1],
    }


print("No such user:", summary(missing_user_ms))
print("Wrong password:", summary(wrong_password_ms))
~~~

Vì chỉ có **10 mẫu** cho mỗi nhóm, p95 rất thiếu ổn định và không nên báo là bằng chứng về lỗ hổng. Các con số giả định chỉ cho thấy **cách đọc thống kê**. Trong đánh giá thực tế cần số mẫu phù hợp, phân tích biến thiên, điều kiện tải, các yếu tố gây nhiễu và thông tin instrumentation từ server.

### Một lần đo mạng có thể kết luận gì?

Thông thường chỉ là **một quan sát về độ trễ đầu-cuối** trong điều kiện cụ thể. Ngay cả 1.000 mẫu cũng chưa bảo đảm phân biệt đúng nếu cách thử bị sai lệch (ví dụ tất cả trường hợp A xảy ra lúc cache còn lạnh và B lúc cache đã nóng). Phương pháp thu thập quan trọng không kém số lượng mẫu.

Nếu thấy chênh lệch đáng kể, ưu tiên kiểm tra **log/metric nội bộ đã ẩn thông tin nhạy cảm** để xác định công đoạn gây khác biệt, rồi sửa thiết kế, chạy lại thử nghiệm.

## 12. Liên hệ với nâng cấp hash và đăng nhập đa thuật toán

Hệ thống thường có giai đoạn chuyển từ SHA-256 legacy, bcrypt hoặc PBKDF2 sang Argon2id. Tùy bản ghi, quá trình xác minh có thể tốn thời gian rất khác.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as API
    participant D as Database
    participant K as Password KDF
    U->>A: Login qua TLS
    A->>A: Rate limit và giới hạn input
    A->>D: Lấy credential + trạng thái
    D-->>A: Scheme + hash + version
    A->>K: Verify theo scheme đã lưu
    K-->>A: Kết quả
    alt Thất bại
        A-->>U: Phản hồi lỗi thống nhất
    else Thành công
        A->>A: Chính sách rủi ro / MFA
        opt Hash cần nâng cấp
            A->>K: Tạo hash mới với salt và cost mới
            A->>D: CAS theo phiên bản credential
        end
        A-->>U: Cấp phiên nếu đủ điều kiện
    end
~~~

Quy trình an toàn cần bảo đảm:

- **Không cho fallback về thuật toán legacy** nếu một bản ghi đã nâng cấp sang Argon2id.
- Không dùng SHA-256 trực tiếp để lưu mật khẩu mới; dùng password KDF chuyên dụng với salt và work factor phù hợp.
- Nâng hash **sau khi xác minh thành công**; cập nhật có điều kiện để tránh ghi đè lần đổi mật khẩu khác.
- Nếu mật khẩu đã bị lộ, **rehash cùng mật khẩu không vô hiệu hóa nó**; cần đặt lại/thu hồi credential và các phiên có nguy cơ.
- Đánh giá sự khác biệt timing do cost lịch sử, vì một số nhóm tài khoản có thể dễ bị phân loại qua thời gian. Lộ tuổi hash không đồng nghĩa ngay với chiếm đoạt mật khẩu, nhưng có thể là tín hiệu không cần thiết.
- Không hy sinh bảo mật KDF hoặc khả năng phục vụ chỉ để cố “san bằng” mọi độ trễ.

### Timing không thay thế bảo vệ dữ liệu hash

Một API có so sánh an toàn vẫn có thể lưu SHA-256 trực tiếp và dễ bị dò ngoại tuyến khi DB bị lộ. Ngược lại, một DB dùng Argon2id với salt đúng vẫn có thể lộ account enumeration nếu endpoint bỏ qua KDF theo username.

Hai lớp bảo vệ phải được thiết kế riêng: **password hashing chống dò ngoại tuyến** và **giảm side-channel trên đường xác thực trực tuyến**.

## 13. Ngăn lạm dụng và DoS khi áp dụng dummy hash

Vì Argon2id/scrypt cần RAM và bcrypt/PBKDF2 cần nhiều CPU, một kỹ thuật “đường đăng nhập thất bại nào cũng verify” có thể khiến bot gây quá tải bằng hàng loạt username bất kỳ.

| Biện pháp | Mục đích | Lưu ý |
| --- | --- | --- |
| **Rate limit trước KDF** | Giảm số request phải trả chi phí hash | Áp dụng nhiều tín hiệu, tránh khóa cứng người dùng hợp pháp quá dễ |
| **Giới hạn đồng thời** | Không chạy vô hạn Argon2id/scrypt cùng lúc | Có hàng đợi hữu hạn và chính sách từ chối khi quá tải |
| **Giới hạn kích thước input** | Không để request khổng lồ làm tốn tài nguyên | Không âm thầm cắt mật khẩu; vẫn hỗ trợ passphrase dài |
| **Giám sát CPU/RAM/queue** | Phát hiện áp lực tải và sự khác biệt nhánh | Tránh log bí mật người dùng |
| **Thống nhất lỗi xác thực** | Giảm user enumeration qua status/body | Còn phải kiểm tra timing, redirect, cookie và header |
| **MFA khi phù hợp** | Giảm rủi ro credential stuffing và chiếm tài khoản | Không giải quyết offline cracking nếu database hash bị lộ |
| **Theo dõi rehash** | Quản lý chi phí bổ sung khi đăng nhập đúng | Không đưa password plaintext sang job nền hoặc lưu log |

Một cấu hình dummy hash có thể được chọn theo **chính sách cost hiện hành**, nhưng nếu database đang chứa hash cũ có cost thấp hơn, timing vẫn có thể khác. Phải xem đây là **biện pháp giảm rò rỉ một phần**, không phải “chống timing tuyệt đối”.

## 14. Sai lầm phổ biến

**“Chỉ cần HTTPS thì server timing không bị nhìn thấy.”** Sai. Chính client vẫn đo được thời gian request-response, dù nội dung được mã hóa.

**“Nhiễu mạng ngăn mọi tấn công timing.”** Sai. Nhiễu làm việc đo khó hơn, nhưng chênh lệch có hệ thống có thể vẫn bị quan sát bằng phương pháp thích hợp.

**“Dùng `hmac.compare_digest()` là mọi luồng xác thực đều constant-time.”** Sai. Hàm này giải quyết phần so sánh thích hợp, không xử lý nhánh DB/KDF/MFA/HTTP.

**“Cần tự so hash Argon2id bằng compare_digest thay cho thư viện verify.”** Sai. Phải dùng API xác minh password KDF để xử lý salt, cost và định dạng lưu trữ.

**“Nếu HTTP status và thông báo lỗi giống nhau thì không có user enumeration.”** Không chắc. Có thể còn khác biệt timing, redirect, cookie, body length hoặc phản hồi của rate limiter.

**“Để che timing, thêm sleep ngẫu nhiên là đủ.”** Sai. Random delay không loại bỏ nguyên nhân rò rỉ và có thể giảm năng lực phục vụ.

**“Tài khoản không tồn tại luôn nên trả ngay để tiết kiệm CPU.”** Cần cân bằng. Trả ngay có thể lộ thời gian; dummy hash là một lựa chọn giảm rò rỉ nhưng cần kiểm soát lạm dụng vì tiêu tốn tài nguyên.

**“Phải làm mọi request mất đúng 200 ms.”** Không thực tế và không phải định nghĩa constant-time. Mạng, scheduling và tải thay đổi; biện pháp có ý nghĩa phải nhắm đúng thông tin cần bảo vệ.

**“Không quan sát được timing leak trong 10 mẫu nên đã an toàn.”** Sai. Mẫu và môi trường đo chưa đủ cho kết luận đó.

**“Timing-safe login giúp chống dò hash khi database bị đánh cắp.”** Không. Ngoại tuyến cần KDF, salt, chính sách mật khẩu và quản lý sự cố; timing-safe xử lý một nhóm rủi ro khác của endpoint.

## 15. Checklist phòng thủ timing qua mạng

- [ ] Xác định thông tin có thể bị suy ra từ endpoint: tài khoản tồn tại, trạng thái, scheme/cost hash, MFA và phiên.
- [ ] Chạy phép so sánh dữ liệu bí mật với API phù hợp, ví dụ `hmac.compare_digest()` cho tag/digest có kiểu và độ dài hợp lệ.
- [ ] Với mật khẩu, dùng API `verify()` của Argon2id/bcrypt/scrypt/PBKDF2; không tự viết so sánh hash.
- [ ] Không để nhánh không tồn tại bỏ qua toàn bộ KDF mà chưa đánh giá nguy cơ account enumeration.
- [ ] Nếu dùng dummy hash, chọn cấu hình hợp lý và bảo vệ tài nguyên bằng rate limit trước KDF cùng giới hạn đồng thời.
- [ ] Đánh giá cả status code, body, redirect, cookie, header, kích thước phản hồi và thời gian.
- [ ] Kiểm thử bằng tài khoản giả trong môi trường có quyền, thu thập mẫu đủ đại diện và đo cả phía server.
- [ ] Theo dõi p50/p95/p99, queue wait, DB latency, KDF latency, tỷ lệ timeout và hành vi dưới tải burst.
- [ ] Không coi random sleep hoặc padding thời gian là biện pháp thay cho sửa thiết kế.
- [ ] Lập chính sách nâng cấp hash/cost, xác minh hash legacy có kiểm soát và không fallback sau chuyển đổi.
- [ ] Không log mật khẩu, token, pepper hoặc verifier nhạy cảm; bảo vệ credential DB và backup.
- [ ] Dùng TLS, MFA khi phù hợp, rate limit, giám sát và quản lý phiên để bảo vệ đăng nhập trực tuyến.

## 16. Câu hỏi tự kiểm tra

1. **Timing qua mạng là gì?** Là việc quan sát thời gian phản hồi từ xa để suy luận thông tin nội bộ mà ứng dụng không chủ định tiết lộ.
2. **Vì sao TLS không loại bỏ timing side-channel?** TLS bảo mật nội dung truyền, không che hoàn toàn lúc client gửi và nhận phản hồi.
3. **So sánh dừng sớm có nguy cơ gì?** Thời gian chạy có thể phụ thuộc vào vị trí đầu tiên khác nhau giữa các byte bí mật và đầu vào.
4. **`hmac.compare_digest()` có làm toàn bộ endpoint đăng nhập constant-time không?** Không. Nó chỉ hỗ trợ giảm rò rỉ ở thao tác so sánh phù hợp, không bao trùm DB/KDF/HTTP.
5. **Tại sao username không tồn tại có thể trả lời nhanh hơn username có mật khẩu sai?** Vì server có thể bỏ qua KDF khi không tìm thấy tài khoản.
6. **Dummy hash giải quyết gì và tạo thêm rủi ro gì?** Giảm khác biệt thời gian giữa một số nhánh, nhưng tiêu tốn CPU/RAM và có thể bị bot lợi dụng gây quá tải.
7. **Nhiễu mạng chứng minh không thể có timing leak không?** Không; nhiễu có thể che khác biệt trong một phép đo nhưng chênh có hệ thống vẫn có thể quan sát được.
8. **Mục đích của Argon2id/scrypt/bcrypt/PBKDF2 khác timing-safe comparison thế nào?** KDF tăng chi phí thử mật khẩu ngoại tuyến; so sánh an toàn giảm rò rỉ phụ thuộc dữ liệu trong thao tác xác minh hoặc kiểm tra bí mật.
9. **Nếu hash mới có cost cao hơn hash cũ, phải làm gì?** Duy trì xác minh legacy có kiểm soát, nâng hash khi đăng nhập hợp lệ, kiểm thử sự khác biệt timing và bảo vệ khả năng chịu tải.

**Ghi nhớ:** **Timing qua mạng** là một kênh rò rỉ thông tin có thể tồn tại **dù dùng HTTPS và thông báo lỗi chung**. Để giảm rủi ro, phải dùng phép so sánh bí mật phù hợp, xem lại các nhánh bỏ qua KDF, cân nhắc dummy hash, đo hành vi từ xa và trong server, đồng thời giữ rate limit/MFA và password hashing có salt, work factor thích hợp. Không có một lệnh `sleep()` hay một hàm `compare_digest()` đơn lẻ thay thế được thiết kế xác thực an toàn.
