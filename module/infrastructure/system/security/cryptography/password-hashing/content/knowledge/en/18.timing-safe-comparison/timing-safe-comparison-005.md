# Khác biệt thời gian theo nhánh trong xác minh mật khẩu

## 1. Một API trả cùng thông báo nhưng vẫn có thể làm lộ thông tin

Xét một dịch vụ đăng nhập có hai đường xử lý:

```python
# PHẢN VÍ DỤ: không áp dụng nguyên xi trong hệ thống thật.
def login(email: str, candidate_password: str) -> bool:
    account = find_account(email)
    if account is None:
        return False                # Trả về ngay.

    return verify_password(
        account.password_hash,
        candidate_password,         # Có thể tốn hàng chục/hàng trăm ms.
    )
```

Giả sử cả hai tình huống đều trả HTTP 401 và thông báo “Thông tin đăng nhập không hợp lệ”. Nếu địa chỉ email **không tồn tại**, ứng dụng bỏ qua password hashing; nếu email **có tồn tại**, ứng dụng chạy Argon2id/scrypt/bcrypt/PBKDF2 với work factor đáng kể. Sự khác biệt thời gian có thể lặp lại đủ nhiều để người quan sát **suy đoán tài khoản nào tồn tại**, dù nội dung phản hồi giống nhau.

Đây là ví dụ về **khác biệt thời gian theo nhánh xử lý** (*branch-dependent timing discrepancy*), một dạng kênh kề (*side channel*). Không nhất thiết có một vòng lặp so sánh hash sai: thời gian có thể khác nhau vì **toàn bộ nhánh ứng dụng thực hiện lượng công việc khác nhau**.

Bài thuộc chương **Timing và constant-time**, mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Trọng tâm là hiểu rò rỉ thời gian khi **xác minh mật khẩu** và bảo vệ luồng đăng nhập trước nguy cơ suy đoán dữ liệu hoặc dò đoán; đồng thời phân biệt rõ kỹ thuật so sánh an toàn với bảo vệ toàn bộ luồng xác thực.

Sau bài này, bạn cần trả lời được:

1. Những nhánh nào gây chênh lệch thời gian quan sát được?
2. Vì sao `hmac.compare_digest()` không tự sửa nhánh “không có tài khoản”?
3. Khi nào sử dụng **dummy password hash** để giảm chênh lệch, và nó có chi phí vận hành nào?
4. Vì sao thay đổi thuật toán, salt và work factor của hash cũ làm việc cân bằng thời gian khó hơn?
5. Cần kiểm thử và vận hành ra sao để giảm rò rỉ, đồng thời không tạo nguy cơ từ chối dịch vụ?

## 2. Thời gian xử lý có thể tiết lộ thông tin gì?

Một nhánh `if` hoặc `return` vốn là cấu trúc lập trình bình thường. Nó trở thành vấn đề bảo mật khi điều kiện của nhánh phụ thuộc **thông tin mà người gọi không được phép suy ra**, và thời gian xử lý cho phép phân biệt các trường hợp.

### 2.1. Những nhánh thường gặp trong xác thực

| Điều kiện | Nhánh nhanh | Nhánh chậm | Thông tin có thể bị suy ra |
| --- | --- | --- | --- |
| Tài khoản tồn tại? | Không tìm thấy tài khoản → trả lỗi | Có tài khoản → chạy password KDF | Danh sách email/tên đăng nhập hợp lệ |
| Tài khoản có mật khẩu hay chỉ SSO? | Không có hash → trả lỗi ngay | Có hash → verify | Kiểu đăng nhập hoặc trạng thái tài khoản |
| Hash lưu trữ hợp lệ? | Parse lỗi → thoát | Hash hợp lệ → KDF | Phân loại tài khoản hoặc lỗi nội bộ nếu người ngoài điều khiển được đầu vào liên quan |
| Hash cũ hay mới? | Thuật toán/cost nhẹ | Thuật toán/cost nặng | Dấu hiệu đời tài khoản/cấu hình bảo mật |
| Tài khoản bị khóa? | Thoát trước verify | Tài khoản thường → verify | Trạng thái khóa, hoạt động hoặc rủi ro của tài khoản |
| Pepper/KMS có sẵn? | Lỗi khóa → thoát | Lấy khóa và chạy verify | Trạng thái phụ thuộc hệ thống; đôi khi là trạng thái tài khoản |
| Mật khẩu khớp? | Sai → trả lỗi | Đúng → rehash, truy vấn MFA/session | Độ trễ của nhánh thành công khác nhánh thất bại; phải đánh giá theo mô hình đe dọa |

Không phải mọi chênh lệch đều là lỗ hổng có thể khai thác. Ví dụ, người dùng đã đăng nhập thành công thường nhận phản hồi khác hoàn toàn với khi thất bại; điều này có thể **được phép công khai**. Mối quan tâm chính là những đặc tính **không dự định tiết lộ** như sự tồn tại tài khoản, trạng thái tài khoản, phương thức đăng nhập hoặc thông tin liên quan đến secret.

### 2.2. Mô hình thời gian đơn giản

Có thể hình dung thời gian xử lý một request:

```text
T_response
  = T_network + T_lookup + T_validation + T_password_verify
  + T_policy + T_MFA_or_session + T_queue + T_noise
```

Nếu một nhánh bỏ qua `T_password_verify` vốn tốn đáng kể CPU/RAM, chênh lệch tổng có thể rõ. Độ trễ mạng, bộ nhớ cache và hàng đợi tạo nhiễu, nhưng **nhiễu không tự bảo đảm an toàn**: một khác biệt ổn định có thể được phát hiện bằng các quan sát lặp lại trong những điều kiện nhất định.

Ngược lại, một mẫu đo vài request trên laptop không đủ để chứng minh hệ thống bị rò rỉ từ xa hoặc đã an toàn. Việc đánh giá cần bám theo mô hình đe dọa, mức quan sát được và dữ liệu thống kê thực tế.

## 3. Constant-time comparison giải quyết đúng vấn đề nào?

Một lỗi truyền thống là so sánh hai dãy byte **và dừng ngay khi gặp byte khác**:

```python
# PHẢN VÍ DỤ: nội dung học thuật; KHÔNG dùng để so secret/verifier.
def unsafe_equal(actual: bytes, expected: bytes) -> bool:
    if len(actual) != len(expected):
        return False
    for a, b in zip(actual, expected):
        if a != b:
            return False
    return True
```

Nếu hai dãy có tiền tố khớp dài hơn, vòng lặp có thể đi qua nhiều byte hơn trước khi trả về. Thời gian **có thể** phụ thuộc vị trí khác biệt. Với một số giao thức, đây là loại tín hiệu gây lộ thông tin về secret hoặc mã xác thực.

Trong Python, khi thực sự cần so **hai verifier dạng byte** được dẫn xuất theo một KDF như PBKDF2, sử dụng:

```python
import hmac

matched = hmac.compare_digest(actual_verifier, stored_verifier)
```

Các điểm phải hiểu:

- `compare_digest` được thiết kế để tránh sự phụ thuộc rõ rệt của thời gian so sánh vào **nội dung** hai giá trị; không dùng vòng lặp trả về ngay khi sai ở byte đầu.
- Hai đầu vào nên **cùng kiểu, cùng độ dài mong đợi**. Khác kiểu/độ dài vẫn có thể biểu hiện khác và không được coi là không lộ bất kỳ thông tin nào. Định dạng verifier cần cố định, kiểm tra metadata hợp lệ trước khi so.
- Không trực tiếp so **mật khẩu rõ** với verifier; trước đó vẫn cần tính KDF đúng salt và tham số lịch sử.
- Với **Argon2id/bcrypt**, ưu tiên API `verify()` hoặc `checkpw()` của thư viện chuyên dụng, thay vì tự băm lại và so sánh.

**Quan trọng nhất:** một phép `compare_digest` diễn ra sau PBKDF2 chỉ xử lý **cách so hai mảng byte ở bước cuối**. Nó không làm cho nhánh **không có tài khoản** bỗng thực hiện PBKDF2, và không loại bỏ khác biệt do query database, tra pepper, khóa tài khoản hoặc rehash.

## 4. Khác biệt “tài khoản có” và “tài khoản không có”

Trong ví dụ mở đầu, nếu tài khoản không tồn tại, ứng dụng trả lỗi ngay. Để giảm tín hiệu từ việc bỏ qua password KDF, một kỹ thuật thường dùng là chuẩn bị **dummy hash hợp lệ** và thực hiện xác minh trên dummy hash cho nhánh không có tài khoản.

```mermaid
flowchart TD
    A["Nhận định danh + mật khẩu ứng viên"] --> B["Áp dụng giới hạn kích thước và chống lạm dụng"]
    B --> C["Tra cứu tài khoản"]
    C --> D{"Có hash hợp lệ được phép xác minh?"}
    D -->|Có| E["Dùng password hash của tài khoản"]
    D -->|Không| F["Dùng dummy hash hợp lệ của chính sách hiện tại"]
    E --> G["Thư viện verify mật khẩu ứng viên"]
    F --> G
    G --> H{"Tài khoản thật và verify đúng?"}
    H -->|Không| I["Phản hồi lỗi chung"]
    H -->|Có| J["Tiếp tục trạng thái tài khoản, MFA, session"]
```

### 4.1. Dummy hash có mục đích gì?

Khi không có bản ghi thật, ứng dụng dùng **một password hash đã tạo sẵn** với thuật toán và cost tương đương trường hợp phổ biến. Nó vẫn chạy phép verify với mật khẩu ứng viên, nhưng **kết quả không thể tạo ra một lần đăng nhập thật** nếu không có tài khoản hợp lệ.

Dummy hash:

- **Không phải một tài khoản dự phòng**; không được gắn với session hoặc quyền truy cập.
- **Không phải mật khẩu giả dùng chung để đăng nhập**; dù người gọi biết đầu vào tạo dummy hash, kết quả vẫn phải bị từ chối nếu không có tài khoản thực.
- Nên được tạo **một lần khi khởi tạo** hoặc quản lý dưới dạng verifier hợp lệ, không gọi `hash()` để tạo salt mới trong mỗi request không tồn tại.
- Chỉ làm giảm một nguồn chênh lệch thời gian; không bảo đảm mọi request có độ trễ đúng bằng nhau.

### 4.2. Các khác biệt vẫn có thể tồn tại

Dummy hash không làm truy vấn database thành đồng nhất. Cache hit/miss, cấu hình hash cũ, số lần KDF, kiểm tra trạng thái tài khoản và giao tiếp KMS vẫn có thể khác. Hơn nữa, nếu người dùng thật có bcrypt cost thấp, người dùng khác có Argon2id cost cao, một dummy Argon2id không thể đồng thời **khớp chi phí** của mọi tài khoản.

Để giảm khả năng liệt kê, cần giải quyết **đồng thời** nội dung HTTP, mã trạng thái, quy trình lỗi và các khác biệt thời gian lớn; ưu tiên chuẩn hóa phiên bản hash thông qua migration an toàn. Dummy verify là **một biện pháp giảm thiểu**, không phải bằng chứng endpoint đã constant-time theo nghĩa mật mã học.

## 5. Ví dụ Python: xác minh Argon2id với dummy hash

Ví dụ minh họa một dịch vụ **chỉ dùng Argon2id cho tài khoản có mật khẩu**, với hash có cấu trúc/chi phí đã được kiểm soát từ cơ sở dữ liệu. Mọi tương tác với database và session ở đây được giản lược; cần giới hạn truy cập và số phép hash đồng thời trong ứng dụng thật.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: khoảng 64 MiB, cần benchmark
    parallelism=1,
    salt_len=16,
    hash_len=32,
)

# Sinh một lần lúc khởi tạo ứng dụng, KHÔNG sinh ở mỗi lần đăng nhập.
# Đây không phải tài khoản đăng nhập được.
DUMMY_HASH = password_hasher.hash("dummy-only-not-an-account")
MAX_PASSWORD_BYTES = 4096


def check_password_step(
    stored_hash: str | None,
    candidate_password: str,
) -> bool:
    """Chỉ trả kết quả bước kiểm tra mật khẩu, không cấp session."""
    # Giới hạn kích thước phải áp dụng cho cả tài khoản tồn tại và không.
    # Hàm này nhận stored_hash từ dữ liệu server, không từ request client.
    if len(candidate_password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return False

    account_has_hash = stored_hash is not None
    verifier_hash = stored_hash if account_has_hash else DUMMY_HASH

    try:
        verified = password_hasher.verify(verifier_hash, candidate_password)
    except (VerificationError, InvalidHashError):
        verified = False

    # Điều kiện tài khoản thật BẮT BUỘC: dummy hash không đăng nhập được
    # ngay cả khi người gọi biết password dùng để tạo dummy.
    return account_has_hash and verified
```

Đây là mô hình một **bước** trong hệ thống, không phải `login()` hoàn chỉnh. Ví dụ sử dụng nhánh kiểm tra kích thước chung trước khi xác định tài khoản, nên nhánh input quá dài không phụ thuộc tài khoản. Tuy nhiên một hệ thống thật còn phải xử lý encoding sai, thư viện ném lỗi bất thường và kiểm soát metadata sai cấu trúc từ database.

### 5.1. Minh họa hành vi

```python
real_hash = password_hasher.hash("MatKhauRieng-ChiDeMinhHoa!")

assert check_password_step(real_hash, "MatKhauRieng-ChiDeMinhHoa!")
assert not check_password_step(real_hash, "khong-phai-mat-khau")
assert not check_password_step(None, "khong-phai-mat-khau")
assert not check_password_step(None, "dummy-only-not-an-account")
```

**Điều kiện để dùng mẫu:** giả định tất cả tài khoản hiện có đều lưu Argon2id hash hợp lệ và chi phí nằm trong phạm vi đã phát hành. Nếu hệ thống có bcrypt/PBKDF2/scrypt legacy, cần bộ định tuyến verify và chiến lược dummy tương thích **được thiết kế, benchmark riêng**; một dummy hash duy nhất không làm thời gian các thuật toán khác nhau ngang nhau.

Khi mật khẩu đúng, ứng dụng có thể cần kiểm tra `check_needs_rehash()` và tạo hash mới, nhưng **việc này chỉ nên xảy ra sau xác minh thành công**. Nhánh thành công vốn khác biệt có thể được nhận biết qua kết quả đăng nhập; vẫn cần xem xét đường xử lý MFA, kiểm soát session và nguy cơ rò trạng thái khác.

### 5.2. Vì sao không tạo dummy hash trong từng request?

`hash()` tạo một **hash mới** với salt ngẫu nhiên và work factor; rồi `verify()` lại chạy một phép hash khác. Nếu nhánh không có tài khoản tạo dummy hash mỗi lần còn nhánh có tài khoản chỉ verify, chênh lệch thời gian có thể **tăng lên**, và tài nguyên bị tiêu tốn thêm. Đây cũng là một điểm dễ bị lợi dụng để gây quá tải.

Vì vậy tạo/đăng ký dummy verifier hợp lệ từ trước, xác minh đúng một lần cho mỗi request tương ứng và đặt giới hạn số công việc KDF đồng thời.

## 6. Nhánh xác minh hash sai, tài khoản khóa và nhiều phương thức đăng nhập

Khác biệt thời gian không chỉ nằm ở `if account is None`.

### 6.1. Hash không hợp lệ hoặc thuật toán không được hỗ trợ

Ví dụ database có chuỗi bị hỏng, hoặc metadata công bố `iterations` lớn bất thường. Thư viện có thể **parse lỗi và trả về nhanh**, thay vì thực hiện phép KDF.

Không nên vì muốn đồng đều thời gian mà:

- Chấp nhận thuật toán hoặc tham số do client tùy ý chỉ định.
- Thử hàng loạt thuật toán với cùng mật khẩu cho đến khi có một biến thể khớp.
- Dùng giá trị cost cực cao hoặc không giới hạn từ bản ghi lỗi, gây DoS.
- Bỏ qua lỗi hash/pepper rồi cấp session bằng nhánh “dự phòng” yếu hơn.

Giải pháp là xác định **danh sách định dạng lịch sử hợp lệ**, giới hạn cost, xử lý lỗi vận hành trong log nội bộ không chứa secret, và có luồng reset/khôi phục phù hợp. Có thể dùng phép dummy verify trong đường lỗi được cân nhắc, nhưng phải đo chi phí và không che giấu sự cố dữ liệu hỏng kéo dài.

### 6.2. Tài khoản bị khóa hoặc tạm ngừng

Nhánh:

```text
if account.locked:
    return "Thông tin đăng nhập không hợp lệ"

verify_password(...)
```

có thể làm lộ trạng thái khóa thông qua thời gian nếu trạng thái đó không nên công khai. Cân nhắc thứ tự kiểm tra, phản hồi chung, chính sách xác thực và **có cần chạy KDF trong nhánh khóa hay không**. Không có một đáp án áp dụng mọi nơi: việc luôn chạy KDF khi tài khoản bị khóa làm tăng khả năng bị tấn công tài nguyên. Hãy đặt mục tiêu tiết lộ thông tin rõ ràng và đo nguy cơ thực tế.

### 6.3. Tài khoản SSO hoặc không có mật khẩu cục bộ

Nếu tài khoản chỉ dùng SSO không có password hash mà hệ thống trả về ngay, đường đăng nhập bằng mật khẩu có thể làm lộ **phương thức xác thực** của tài khoản. Tùy mô hình rủi ro, có thể xử lý như trường hợp không có mật khẩu với dummy verify, hoặc tách luồng SSO thành trải nghiệm riêng có chính sách phản hồi được đánh giá. Không tự gán mật khẩu mặc định hay tạo tài khoản giả để cân bằng thời gian.

### 6.4. Pepper và KMS/HSM

Nếu password hash dùng pepper, đường xác minh có thể gọi kho bí mật. Sự khác biệt giữa cache hit/miss, phiên bản khóa hoặc sự cố KMS có thể tạo ra chênh lệch đáng kể. Tuy nhiên **không được fallback sang kiểm tra không pepper** khi KMS lỗi; một xác minh chưa hoàn tất không được coi là hợp lệ. Tách biệt lỗi hạ tầng trong giám sát nội bộ và lỗi công khai phải được thiết kế có chủ đích.

## 7. Nhiều thuật toán và work factor khiến timing phức tạp hơn

Giả sử dịch vụ có ba nhóm tài khoản:

| Nhóm | Định dạng hash | Chi phí xác minh |
| --- | --- | --- |
| A | bcrypt cost cũ | Phụ thuộc cost và thư viện bcrypt |
| B | PBKDF2-HMAC-SHA256 với iterations cũ | Chủ yếu CPU, phụ thuộc số vòng |
| C | Argon2id với `m,t,p` hiện tại | CPU và RAM, phụ thuộc các tham số |

Thời gian xử lý có thể khác nhau theo nhóm. Kẻ tấn công không nhất thiết suy ra mật khẩu, nhưng có thể nhận được tín hiệu về **loại tài khoản hoặc đời hệ thống**; trong một số kiến trúc, tín hiệu đó có thể hỗ trợ lựa chọn mục tiêu.

### Nguyên tắc giảm thiểu

1. Lưu thuật toán, phiên bản, salt và cost chính xác trong verifier. Verify **bằng tham số lịch sử** trước khi nâng cấp.
2. Chỉ cho phép các định dạng đã phát hành và được kiểm tra; đặt giới hạn CPU/RAM và độ dài input.
3. **Nâng cấp hash sau đăng nhập đúng**: tạo salt mới và hash bằng cấu hình hiện tại rồi cập nhật có điều kiện.
4. Với tài khoản không đăng nhập lâu, cân nhắc lộ trình reset đã được xác minh nếu cần loại bỏ thuật toán cũ.
5. Đo phân phối thời gian theo nhóm để biết chênh lệch nào quan sát được; tránh tuyên bố “constant-time” cho toàn API khi còn legacy.

Không thể lấy digest bcrypt cũ rồi “sửa metadata” thành Argon2id. Hash là kết quả một chiều: muốn tạo đúng verifier mới phải có **mật khẩu người dùng vừa nhập và đã xác minh** hoặc mật khẩu mới qua quy trình reset hợp lệ.

### So sánh với mục tiêu chống dò đoán ngoại tuyến

| Thành phần | Giúp ích gì? | Không thay thế được điều gì? |
| --- | --- | --- |
| **Salt độc lập** | Giảm đối chiếu hash trùng và tái sử dụng bảng tính sẵn | Không tự làm mỗi phép thử chậm |
| **Work factor của Argon2id/scrypt/bcrypt/PBKDF2** | Tăng công việc/chi phí mỗi lần đoán mật khẩu trên dump | Không tự ngăn API bị liệt kê tài khoản |
| **So sánh constant-time cho verifier** | Giảm một loại rò rỉ theo byte/tiền tố | Không xử lý nhánh lookup bỏ qua KDF |
| **Dummy verify hợp lý** | Giảm khác biệt lớn giữa tài khoản tồn tại và không tồn tại | Không bảo đảm thời gian toàn API bằng nhau; tốn tài nguyên |
| **Rate limit + MFA** | Chống thử mật khẩu và chiếm tài khoản qua đường trực tuyến | Không trực tiếp giảm tốc độ thử hash trên bản dump |

## 8. Thử nghiệm timing mà không rơi vào bẫy kết luận

Kiểm thử cần vừa kiểm tra **tính đúng chức năng** vừa kiểm tra chênh lệch quan sát được. Đo một vài lần không chứng minh được hằng thời gian, vì độ trễ của môi trường chạy phụ thuộc scheduler, cache, GC, DB, network và các dịch vụ bên ngoài.

### 8.1. Những nhóm cần đo

Đo trên môi trường staging hoặc môi trường thử nghiệm được cho phép:

- Tài khoản tồn tại, mật khẩu **sai**.
- Tài khoản **không tồn tại**, mật khẩu có cùng độ dài.
- Tài khoản có hash legacy/cost cũ, mật khẩu sai.
- Tài khoản bị khóa, disabled hoặc dùng SSO, mật khẩu sai.
- Hash không hợp lệ hoặc thiếu pepper/KMS (qua bộ kiểm thử sự cố).
- Mật khẩu **đúng**, với và không cần rehash; đây có thể là nhánh được phép khác biệt nhưng vẫn cần đánh giá trạng thái nội bộ bị lộ.

Trong từng nhóm, giữ ổn định chiều dài input và môi trường, đo nhiều lần, quan sát **phân phối**, p50/p95/p99 và sự thay đổi ở các mức tải, thay vì chỉ so một số trung bình. Không khẳng định một nhánh là an toàn chỉ vì HTTP body giống nhau hoặc thời gian trung bình gần bằng.

### 8.2. Đo ở hai tầng

**Tầng hàm:** đo riêng lookup, password KDF, lấy pepper và các nhánh chính để hiểu nơi sinh ra khác biệt. Điều này giúp sửa nguyên nhân.

**Tầng API:** đo thời gian end-to-end ở điều kiện mạng/tải đại diện. Một hàm verify đơn lẻ có vẻ đồng đều nhưng endpoint vẫn khác do DB, cache hoặc session; ngược lại nhiễu mạng có thể che vấn đề ở phép đo ngắn mà không làm lỗ hổng biến mất.

Không nên đưa mã tự động dò email hàng loạt vào môi trường của người khác. Việc đánh giá account enumeration cần giới hạn phạm vi và tài khoản kiểm thử đã được cấp phép.

### 8.3. Bài đo Python nội bộ minh họa

Đo các nhánh của chính hàm `check_password_step` trong môi trường phát triển:

```python
from statistics import median
from time import perf_counter


def measure_local(stored_hash: str | None, candidate: str, runs: int = 8):
    durations_ms = []
    for _ in range(runs):
        start = perf_counter()
        check_password_step(stored_hash, candidate)
        durations_ms.append((perf_counter() - start) * 1000)
    return {
        "median_ms": round(median(durations_ms), 2),
        "min_ms": round(min(durations_ms), 2),
        "max_ms": round(max(durations_ms), 2),
    }


print("known/wrong:", measure_local(real_hash, "wrong-demo"))
print("unknown:", measure_local(None, "wrong-demo"))
```

Đây chỉ là **minh họa cách quan sát**, không phải phép thử đủ để chứng minh khả năng khai thác hay thuộc tính constant-time. Tám phép đo có thể dao động lớn và không xét tải đồng thời. Nếu dùng để lựa chọn chính sách bảo mật, cần thiết kế thí nghiệm đầy đủ hơn, có đo tài nguyên và đánh giá thống kê theo mô hình đe dọa.

## 9. Đánh đổi vận hành: giảm timing leak nhưng tránh DoS

Xác minh Argon2id hoặc scrypt thường tốn RAM và CPU có chủ đích. Dummy verify khiến **mỗi request tới định danh không tồn tại** cũng có thể tiêu tốn một phép KDF đắt đỏ. Kẻ tấn công có thể gửi hàng loạt định danh ngẫu nhiên, buộc dịch vụ phải trả chi phí cho các tài khoản không có thật.

Vì vậy không thể chỉ thêm dummy verify rồi tuyên bố đã khắc phục triệt để. Cần một chính sách có cả hai mục tiêu:

1. **Giảm các khác biệt thời gian lớn dựa trên trạng thái tài khoản.**
2. **Bảo đảm lượng công việc KDF được giới hạn và có thể phục vụ được.**

Các biện pháp thường cần phối hợp:

- Rate limit theo IP, định danh tài khoản đã chuẩn hóa, tín hiệu thiết bị và hành vi; tránh chỉ dựa vào một khóa có thể thay đổi liên tục.
- Giới hạn kích thước request, chiều dài mật khẩu và số tác vụ hash đồng thời; dùng hàng đợi có giới hạn và timeout phù hợp.
- Tách phần hash tốn CPU/RAM khỏi các công việc khác khi có thể, giám sát sức khỏe instance và độ trễ.
- Thông điệp lỗi chung và kiểm soát phản hồi ở cả đăng nhập lẫn “quên mật khẩu”, tạo tài khoản và xác minh email.
- MFA và cơ chế chống phishing khi phù hợp, cùng bảo vệ session và quy trình reset token.

**Không dựa vào `sleep(ngẫu nhiên)` như biện pháp duy nhất.** Việc thêm độ trễ có thể làm UX xấu đi, không loại bỏ chênh lệch nền và có thể hỗ trợ DoS; một mẫu quan sát đủ lớn vẫn có thể nhận ra khác biệt. Tương tự, không thể đơn giản “sleep đến đúng X ms” rồi coi toàn bộ endpoint constant-time khi tồn tại tình huống vượt mốc, hàng đợi hoặc mạng thay đổi.

### Phân biệt bảo mật thời gian với bảo mật mật khẩu

Ngay cả API có nhánh gần đồng đều cũng vẫn có thể dùng SHA-256 trực tiếp cho mật khẩu; lúc database bị lộ, kẻ tấn công sẽ dò rất nhanh **ngoại tuyến**. Ngược lại, một database dùng Argon2id mạnh vẫn có thể lộ danh sách tài khoản qua timing ở endpoint.

Hai mối đe dọa cần giải quyết **đồng thời nhưng bằng biện pháp khác nhau**:

```text
Tấn công vào bản sao database:
  mật khẩu khó đoán + salt riêng + KDF có work factor phù hợp

Tấn công vào API xác thực:
  hạn chế khác biệt theo nhánh + phản hồi chung
  + rate limit + MFA + quản lý session và tài nguyên
```

## 10. Tình huống thiết kế và câu hỏi tự kiểm tra

Một nền tảng học tập có 70.000 tài khoản. Nhóm A được tạo từ nhiều năm trước bằng bcrypt cost thấp, nhóm B dùng Argon2id có cost hiện tại. Endpoint đăng nhập:

```text
Nếu email không có: trả 401 ngay.
Nếu email có nhưng bị khóa: trả 401 ngay.
Nếu email có và không khóa: verify hash đã lưu.
Nếu verify đúng và cần rehash: tạo hash mới, lưu database.
Trả phản hồi theo kết quả.
```

Người phát triển thêm `hmac.compare_digest()` ở một chỗ so verifier rồi kết luận: “Endpoint đã constant-time, không có khả năng liệt kê tài khoản”.

### Phân tích

Kết luận đó **không được chứng minh**:

- Hai nhánh “email không có” và “bị khóa” **bỏ qua KDF**, trong khi tài khoản hoạt động phải chạy bcrypt/Argon2id. `compare_digest` ở cuối không cân bằng thời gian các nhánh đó.
- Các nhóm tài khoản có cost khác nhau, nên độ trễ có thể phụ thuộc **thuật toán và đời bản ghi**.
- Rehash chỉ diễn ra khi xác minh đúng; cần xem xét ảnh hưởng tải và kết quả được phép tiết lộ, không coi nó là bằng chứng về tài khoản không tồn tại.
- Dummy verify có thể giảm khoảng cách giữa “không có tài khoản” và “có tài khoản”, nhưng cần kiểm soát chi phí trước bot đăng nhập và giải quyết nhánh tài khoản khóa/SSO theo mô hình đe dọa.
- Phải đánh giá cả **mã HTTP, body, kích thước phản hồi, thông báo lỗi, retry và thời gian end-to-end**, không chỉ một lời gọi so sánh.

### Bài tập

1. Vẽ lại các nhánh của endpoint và ghi bên cạnh nhánh nào gọi database, bcrypt, Argon2id, pepper/KMS hoặc rehash.
2. Chỉ ra thông tin nào người gọi **được phép** biết và thông tin nào phải tránh làm lộ.
3. Thiết kế một đường dummy verify cho tài khoản không tồn tại mà **không bao giờ** cấp session nếu hash giả vô tình verify đúng.
4. Với tài khoản bị khóa hoặc chỉ dùng SSO, bạn chọn giảm chênh lệch bằng cách nào? Giải thích chi phí tài nguyên của lựa chọn đó.
5. Vì sao một dummy Argon2id cost hiện tại không khiến bcrypt cost cũ có độ trễ giống hệt?
6. Xây bộ thử nghiệm chức năng và timing trong staging, đo các nhóm với cùng độ dài mật khẩu và có giới hạn tải.
7. Đề xuất lộ trình chuyển hash cũ sang Argon2id mà không thay đổi mật khẩu gốc khi chưa xác minh và không ghi đè một lần đổi mật khẩu đồng thời.

### Câu hỏi tự kiểm tra

- `hmac.compare_digest()` giải quyết khác biệt thời gian ở bước nào, và không giải quyết bước nào?
- Vì sao trả cùng thông báo “Thông tin đăng nhập không hợp lệ” chưa đủ để chống liệt kê tài khoản?
- Tại sao không được tạo một dummy password hash mới **trong mỗi request** không có tài khoản?
- Những yếu tố nào khiến timing của hai lần Argon2id verify không nhất thiết bằng nhau trên hệ thống thật?
- Nếu gặp hash sai cấu trúc, có nên tự thử mọi thuật toán/cost đến khi có kết quả không?
- Vì sao một endpoint không thể tự nhận đã “constant-time” chỉ từ vài phép đo trung bình?
- Khi phải cân bằng giữa giảm timing leak và tránh DoS, cần những cơ chế bảo vệ tài nguyên nào?
- Khác biệt giữa phòng chống account enumeration **trực tuyến** và bảo vệ password hash khi database bị lộ **ngoại tuyến** là gì?

**Điểm cần nhớ:** rò rỉ timing có thể đến từ **việc chọn nhánh ứng dụng**, không chỉ từ phép so sánh verifier. Dùng API verify của thư viện password hashing và `compare_digest` khi thích hợp, nhưng cũng phải đánh giá nhánh tài khoản không tồn tại, bị khóa, SSO, hash legacy, pepper/KMS và rehash. Dummy verify có thể giảm khác biệt lớn song **không bảo đảm constant-time cho toàn API** và làm tăng chi phí tài nguyên. Bảo vệ đúng cần kiểm thử theo mô hình đe dọa, kiểm soát tải, phản hồi chung, MFA và password hashing có salt/work factor phù hợp.

### Tài liệu tham khảo

- MITRE, [CWE-208 — Observable Timing Discrepancy](https://cwe.mitre.org/data/definitions/208.html) — phân loại điểm yếu có khác biệt thời gian quan sát được.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — thông báo lỗi chung, chống liệt kê tài khoản và bảo vệ đăng nhập.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, work factor, thuật toán password hashing và nâng cấp.
- Python, [`hmac.compare_digest()`](https://docs.python.org/3/library/hmac.html#hmac.compare_digest) — so sánh dữ liệu xác thực nhằm giảm rò rỉ timing theo nội dung.
- IETF, [RFC 9106 — Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications](https://www.rfc-editor.org/rfc/rfc9106.html) — thuật toán, các tham số và chi phí tài nguyên Argon2id.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — hướng dẫn xác thực và lưu trữ mật khẩu.
