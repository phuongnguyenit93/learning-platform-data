# Độ dài tối thiểu của mật khẩu và passphrase

## 1. Vì sao cần quy định độ dài tối thiểu?

Khi một hệ thống cho người dùng đặt mật khẩu, **độ dài tối thiểu** (*minimum password length*) là số ký tự ít nhất mà hệ thống chấp nhận cho mật khẩu mới. Quy định này giúp loại bỏ những mật khẩu quá ngắn, vốn dễ bị dò đoán, đồng thời tạo điều kiện để người dùng chọn **passphrase**: một cụm từ hoặc nhiều từ được ghép thành bí mật đăng nhập.

Độ dài là một phần của chính sách mật khẩu, không phải thước đo duy nhất về độ an toàn. Hai mật khẩu dài bằng nhau có thể rất khác về khả năng chống dò đoán. Ví dụ, chuỗi `aaaaaaaaaaaaaaa` có 15 ký tự nhưng cực kỳ dễ dự đoán; một passphrase ghép từ các từ **chọn ngẫu nhiên và độc lập** có thể khó đoán hơn nhiều.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu cuối cùng là lưu và xác minh mật khẩu an toàn trước các cuộc tấn công dò đoán ngoại tuyến. Độ dài tối thiểu thuộc về **chất lượng bí mật do người dùng chọn**; còn **password hashing** (Argon2id, scrypt, bcrypt hoặc PBKDF2), salt và tham số chi phí giúp tăng giá mỗi lần thử đoán khi dữ liệu xác thực bị lộ. Chỉ một trong hai phía là chưa đủ.

> **Ý chính:** Đặt ngưỡng độ dài đủ cao, cho phép mật khẩu/passphrase dài, từ chối những mật khẩu đã biết là yếu và dùng password hashing chuyên dụng. Không bắt người dùng thêm chữ hoa, số hoặc ký tự đặc biệt chỉ để vượt qua một quy tắc hình thức.

## 2. Độ dài giúp chống những kiểu tấn công nào?

### Dò đoán trực tuyến và ngoại tuyến

| Tình huống | Kẻ tấn công làm gì? | Độ dài tối thiểu giúp gì? | Phòng vệ đi kèm |
| --- | --- | --- | --- |
| **Đoán trực tuyến** (*online guessing*) | Thử mật khẩu qua biểu mẫu hoặc API đăng nhập | Loại bỏ các lựa chọn quá ngắn và phổ biến trong khâu tạo mật khẩu | Giới hạn tốc độ, phát hiện bất thường, MFA, thông báo lỗi an toàn |
| **Dò ngoại tuyến** (*offline cracking*) | Có được bản sao password hash và thử các mật khẩu trên máy của họ | Tăng phạm vi ứng viên phải xem xét **nếu mật khẩu được chọn đủ khó đoán** | Salt riêng từng bản ghi; Argon2id/scrypt/bcrypt/PBKDF2 với chi phí phù hợp |
| **Credential stuffing** | Thử mật khẩu/tài khoản lấy từ một vụ rò rỉ khác | Độ dài một mình có tác dụng hạn chế vì mật khẩu đã bị lộ | Chặn mật khẩu đã lộ, khuyến khích mật khẩu riêng cho từng dịch vụ, MFA |
| **Dò bằng từ điển** | Thử mật khẩu phổ biến, lời bài hát, tên người, mẫu quen thuộc | Độ dài chỉ hiệu quả nếu không chọn chuỗi dài nhưng dễ đoán | So khớp danh sách mật khẩu phổ biến/bị lộ, hướng dẫn chọn passphrase ngẫu nhiên |

Đối với tấn công ngoại tuyến, máy chủ không thể dùng rate limit để hạn chế phép thử trên phần cứng của kẻ tấn công. Lúc này, độ khó đoán của mật khẩu và chi phí password hashing là hai yếu tố quyết định.

### Độ dài và không gian tìm kiếm

Giả sử mỗi ký tự được chọn **đều, độc lập** từ một bảng ký tự có `N` phần tử. Với chuỗi dài `L` ký tự, số khả năng lý thuyết là:

\[
  S=N^L, \qquad H=L\log_2(N)\text{ bit}
\]

Trong đó `H` là entropy lý thuyết. Ví dụ với một chuỗi **được sinh ngẫu nhiên thực sự** từ 26 chữ cái thường:

| Độ dài | Số khả năng `26^L` | Entropy lý thuyết |
| --- | --- | --- |
| 8 ký tự | Xấp xỉ `2,09 × 10^11` | 37,6 bit |
| 12 ký tự | Xấp xỉ `9,54 × 10^16` | 56,4 bit |
| 16 ký tự | Xấp xỉ `4,36 × 10^22` | 75,2 bit |

**Giả định ngẫu nhiên là bắt buộc để các con số trên có ý nghĩa.** Mật khẩu do con người tự nghĩ thường không được chọn độc lập, đều nhau; tên riêng, năm sinh, từ quen thuộc, mẫu bàn phím hoặc các biến thể như thêm `!2026` khiến không gian đoán thực tế nhỏ hơn nhiều. Không nên dùng công thức này để gán “số bit an toàn” chính xác cho mật khẩu tự chọn.

## 3. Chọn độ dài tối thiểu bao nhiêu?

Không tồn tại một con số phù hợp cho mọi môi trường. Mốc thực hành quan trọng từ **NIST SP 800-63B** (hướng dẫn dành cho bộ xác minh trong hệ thống định danh số) là:

| Cách dùng mật khẩu | Ngưỡng tối thiểu tham khảo | Điều kiện áp dụng |
| --- | ---: | --- |
| Mật khẩu là **yếu tố xác thực duy nhất** | **15 ký tự** | Người dùng có thể hoàn tất đăng nhập chỉ bằng mật khẩu |
| Mật khẩu luôn là **một yếu tố trong xác thực đa yếu tố** | **8 ký tự** | Hệ thống thực sự yêu cầu yếu tố thứ hai ở mọi đường đăng nhập liên quan |
| Độ dài tối đa mà hệ thống nên hỗ trợ | **Ít nhất 64 ký tự** | Không hạn chế người dùng chọn passphrase dài chỉ vì thiết kế giao diện hoặc lưu trữ |

Đây là mốc tham khảo cho **bộ xác minh mật khẩu** theo bối cảnh áp dụng, không phải lý do để tự động hạ mức tối thiểu từ 15 xuống 8 chỉ vì tài khoản “đã bật MFA”. Nếu có một đường đăng nhập, khôi phục hoặc đăng nhập dự phòng cho phép dùng mật khẩu đơn lẻ, hệ thống vẫn phải xem xét rủi ro của đường đó. Chính sách nội bộ, yêu cầu pháp lý hoặc mức rủi ro của ứng dụng có thể đặt ngưỡng cao hơn.

Ví dụ một dịch vụ thông thường không yêu cầu MFA khi đăng nhập nên cân nhắc **tối thiểu 15 ký tự cho mật khẩu mới**. Dù ngưỡng này giúp tránh nhiều mật khẩu ngắn, hệ thống vẫn cần từ chối các mật khẩu phổ biến, đã lộ hoặc quá dễ đoán.

### Đừng đặt trần quá ngắn

Mật khẩu dài và passphrase cần có chỗ để được nhập, truyền, xử lý và lưu hash. Một trường chỉ cho phép 16 hoặc 20 ký tự có thể buộc người dùng chọn mật khẩu kém thuận tiện hoặc loại bỏ passphrase vốn có khả năng chống đoán tốt.

Hãy chấp nhận tối thiểu 64 ký tự và có thể nhiều hơn, với giới hạn kỹ thuật rộng nhưng hữu hạn để ngăn gửi dữ liệu đầu vào khổng lồ gây tiêu tốn tài nguyên. Ví dụ, một ứng dụng có thể chọn trần 256 **ký tự Unicode sau chuẩn hóa** nếu đã kiểm thử đường xử lý. Giới hạn này là ví dụ thiết kế, **không phải yêu cầu chung từ NIST**.

Trần ở giao diện, API, proxy, thư viện hash và cơ sở dữ liệu phải nhất quán. Không được cắt mật khẩu thừa ký tự một cách âm thầm.

## 4. Password và passphrase: dài hơn có luôn tốt hơn?

**Password** có thể là chuỗi ký tự ngắn hoặc dài, với chữ cái, chữ số, khoảng trắng và dấu câu. **Passphrase** thường là nhiều từ được ghép lại thành một chuỗi dễ nhớ hơn; nó vẫn là **một mật khẩu** từ góc nhìn xác thực và password hashing.

| Kiểu bí mật | Ví dụ chỉ để giải thích | Nhận xét |
| --- | --- | --- |
| Mẫu ngắn, quen thuộc | `Minh123!` | Dễ có mặt trong từ điển đoán; cũng có thể không đạt ngưỡng độ dài |
| Chuỗi dài nhưng có quy luật | `PasswordPassword2026!` | Dài nhưng vẫn dự đoán được từ những mẫu phổ biến |
| Câu nổi tiếng, lời bài hát | Một câu trích dẫn phổ biến | Có thể dài nhưng vẫn có thể được đưa vào từ điển và quy tắc biến thể |
| Các từ được chọn ngẫu nhiên, độc lập | `den-buom-mua-dao-rung` | Có tiềm năng mạnh hơn nếu từng từ được sinh ngẫu nhiên từ danh sách đủ lớn; ví dụ này không dùng làm mật khẩu thật |
| Chuỗi từ trình quản lý mật khẩu | Chuỗi ngẫu nhiên do công cụ tạo | Phù hợp khi không cần tự ghi nhớ và không bị giới hạn bất hợp lý |

Một cách tạo passphrase là lấy các từ **ngẫu nhiên độc lập** từ một danh sách đủ lớn, thay vì tự nghĩ ra một câu có ý nghĩa. Nếu danh sách gồm `W` từ, mỗi từ được chọn đều và độc lập, thì với `k` từ:

\[
  H=k\log_2(W)\text{ bit}
\]

Ví dụ về **mô hình**, không phải cam kết an toàn cho mọi danh sách: với `W = 7.776` từ, 4 từ ngẫu nhiên mang khoảng **51,7 bit**, còn 5 từ khoảng **64,6 bit** entropy lý thuyết. Thực tế còn phụ thuộc vào chất lượng bộ sinh ngẫu nhiên, cách chọn từ và việc danh sách có thực sự được dùng như giả định hay không.

Khoảng trắng và dấu gạch nối có thể giúp dễ đọc passphrase. Chúng là phần của mật khẩu nếu người dùng đã nhập; không tự động xóa, rút gọn hoặc thay thế khi lưu hay xác minh.

## 5. Đếm “ký tự” như thế nào để không làm sai mật khẩu?

Với mật khẩu chỉ gồm ASCII, độ dài ký tự và số byte trùng nhau. Với tiếng Việt và Unicode, **ký tự người dùng nhìn thấy**, **Unicode code point** và **byte UTF-8** có thể khác nhau.

| Đơn vị | Diễn giải | Vì sao quan trọng? |
| --- | --- | --- |
| **Unicode code point** | Mỗi điểm mã Unicode trong chuỗi | Có thể dùng làm đơn vị đếm nhất quán cho ngưỡng chính sách; Python `len(str)` đếm code point |
| **Grapheme cluster** | Một ký tự mà người dùng thường nhìn như một đơn vị | Một chữ có dấu tổ hợp hoặc một emoji ghép có thể chứa nhiều code point |
| **Byte UTF-8** | Dung lượng sau khi mã hóa chuỗi | Quyết định kích thước đầu vào ở một số thư viện, đặc biệt các giới hạn theo byte của bcrypt |
| **Đơn vị UTF-16** | Biểu diễn chuỗi trong một số runtime hoặc giao diện | JavaScript `.length` đếm UTF-16 code unit, nên có thể khác số code point |

Ví dụ, chữ `é` có thể được biểu diễn bằng một code point dựng sẵn (`U+00E9`) hoặc hai code point (`e` và dấu sắc kết hợp `U+0301`). Hai cách có thể nhìn giống hệt nhau nhưng cho chuỗi byte khác nhau. Emoji kết hợp nhiều người hoặc ký hiệu cũng có thể gồm nhiều code point, dù người dùng nhìn thấy một hình.

Để tránh lỗi nhập/xác minh, chính sách cần xác định một cách xử lý Unicode nhất quán; **chuẩn hóa NFC** trước khi kiểm tra độ dài và hash là một lựa chọn phổ biến phù hợp với hướng dẫn NIST cho Unicode. Khi kiểm tra theo code point, phải đếm sau cùng phép chuẩn hóa đó ở cả bước **tạo mật khẩu, đổi mật khẩu, đặt lại và đăng nhập**.

Ví dụ Python:

```python
import unicodedata

composed = "\u00e9"       # é: 1 code point
decomposed = "e\u0301"    # e + dấu sắc: 2 code point

assert len(composed) == 1
assert len(decomposed) == 2
assert unicodedata.normalize("NFC", decomposed) == composed

text = unicodedata.normalize("NFC", decomposed)
code_points = len(text)           # 1
utf8_bytes = len(text.encode("utf-8"))  # 2 byte
```

**Tránh các biến đổi gây bất ngờ:**

- Không tự `strip()` khoảng trắng đầu/cuối, xóa dấu, chuyển toàn bộ sang chữ thường hoặc thay nhiều khoảng trắng bằng một khoảng trắng. Những thao tác này có thể làm hai mật khẩu khác nhau trở thành một hoặc khiến người dùng không đăng nhập được.
- Nếu quyết định dùng Unicode normalization, phải thống nhất phiên bản và cách xử lý giữa các dịch vụ; khi thay đổi quy tắc trên hệ thống cũ, cần kế hoạch tương thích để không làm hash đã lưu trở nên không xác minh được.
- Không tin duy nhất vào bộ đếm ký tự phía trình duyệt. API máy chủ phải tự kiểm tra, và bộ đếm giao diện phải phù hợp để tránh thông báo mâu thuẫn.
- Không đánh đồng giới hạn **72 byte** của nhiều triển khai bcrypt với **72 ký tự**. Một passphrase chứa tiếng Việt hoặc emoji có thể chạm ngưỡng byte sớm hơn dự kiến. Phải hiểu hành vi thư viện (cắt, từ chối hoặc xử lý đặc biệt); tốt nhất chọn thuật toán và giao diện không âm thầm mất dữ liệu.

## 6. Độ dài tối thiểu không thay thế kiểm tra mật khẩu yếu

Hãy xét một chuỗi dài `123456789012345`: nó đạt 15 ký tự nhưng gồm mẫu số dễ dự đoán. Một attacker thường sẽ thử các mật khẩu đã rò rỉ, mẫu bàn phím, câu nói quen thuộc, biến thể theo tên dịch vụ và năm hiện tại trước khi thử tất cả tổ hợp ngẫu nhiên.

Do đó, hệ thống nên:

1. **Kiểm tra độ dài** theo chính sách đã chọn.
2. **So sánh với danh sách mật khẩu bị lộ, phổ biến và dễ dự đoán**, gồm các biến thể gắn với tên ứng dụng hoặc tên người dùng khi phù hợp. Nguồn danh sách phải được cập nhật và xử lý bảo vệ dữ liệu người dùng.
3. **Cho phép paste và trình quản lý mật khẩu** để người dùng có thể dùng bí mật dài, riêng biệt cho từng dịch vụ.
4. **Không yêu cầu công thức hình thức** như “ít nhất một chữ hoa, một chữ thường, một số và một dấu đặc biệt” nếu nó khiến người dùng đặt mật khẩu theo các mẫu dự đoán được.
5. **Không buộc đổi mật khẩu định kỳ vô cớ**. Việc thay mật khẩu nên có lý do như có bằng chứng bị lộ, rủi ro cao hoặc yêu cầu hệ thống cụ thể.

Điểm cần phân biệt: danh sách chặn (*blocklist*) và password hashing giải quyết hai câu hỏi khác nhau. Blocklist cố ngăn người dùng **chọn bí mật dễ đoán**; password hashing làm một lần kiểm tra ứng viên trên dữ liệu hash bị lộ **tốn tài nguyên**.

## 7. Ví dụ triển khai kiểm tra độ dài và lưu hash

Ví dụ Python dưới đây minh họa chính sách tham khảo: 15 ký tự nếu chỉ xác thực bằng mật khẩu, 8 ký tự nếu **MFA được bảo đảm ở tất cả đường xác thực tương ứng**, và tối đa 256 code point sau chuẩn hóa NFC. Ứng dụng dùng Argon2id qua thư viện `argon2-cffi`, tự sinh salt cho mỗi hash.

Đây là ví dụ học tập. Tập `BLOCKED_EXAMPLES` rất nhỏ để minh họa cách kiểm tra; trong sản phẩm phải dùng dữ liệu chặn đầy đủ, cập nhật và bảo vệ quyền riêng tư.

```python
# Cài đặt: pip install argon2-cffi
import unicodedata
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_SINGLE_FACTOR = 15
MIN_WITH_MFA = 8
MAX_CODE_POINTS = 256

BLOCKED_EXAMPLES = {
    "password", "passwordpassword2026!", "123456789012345",
}

hasher = PasswordHasher()  # Benchmark và chọn cost cho hạ tầng thực tế.


def normalize_password(password: str) -> str:
    # Không strip khoảng trắng, không đổi chữ hoa/thường.
    return unicodedata.normalize("NFC", password)


def validate_new_password(raw_password: str, *, mfa_enforced: bool) -> str:
    password = normalize_password(raw_password)
    minimum = MIN_WITH_MFA if mfa_enforced else MIN_SINGLE_FACTOR

    if len(password) < minimum:
        raise ValueError(f"Mật khẩu cần ít nhất {minimum} ký tự.")
    if len(password) > MAX_CODE_POINTS:
        raise ValueError(f"Mật khẩu được phép tối đa {MAX_CODE_POINTS} ký tự.")

    # Chỉ là ví dụ tối thiểu: thay bằng kiểm tra danh sách bị lộ thực tế.
    if password.casefold() in BLOCKED_EXAMPLES:
        raise ValueError("Hãy chọn mật khẩu khó đoán hơn.")
    return password


def create_password_hash(raw_password: str, *, mfa_enforced: bool) -> str:
    password = validate_new_password(
        raw_password, mfa_enforced=mfa_enforced
    )
    return hasher.hash(password)  # Salt ngẫu nhiên mới ở mỗi lần hash.


def verify_existing_password(raw_password: str, stored_hash: str) -> bool:
    # Không áp chính sách độ dài mới lên mật khẩu đã lưu:
    # các tài khoản cũ có thể cần lộ trình nâng cấp riêng.
    password = normalize_password(raw_password)
    try:
        return hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False
```

Một số điểm cần làm rõ trong triển khai thực:

- `mfa_enforced` là kết quả **quyết định bảo mật ở máy chủ**, không phải cờ do trình duyệt tự gửi. Nếu có cách đăng nhập không bắt MFA, dùng chính sách dành cho đăng nhập một yếu tố.
- Cùng hàm `validate_new_password()` nên được dùng trong **đăng ký, đổi và đặt lại mật khẩu**; tránh mỗi endpoint có ngưỡng riêng.
- `verify_existing_password()` không kiểm tra độ dài tối thiểu mới vì một mật khẩu cũ hợp lệ có thể chưa đạt chính sách mới. Cần lộ trình nâng cấp hợp lý, thay vì vô tình khóa người dùng sau khi triển khai.
- Dữ liệu mật khẩu phải được bảo vệ trong quá trình truyền qua TLS, không ghi vào log; sau khi hash, chỉ lưu kết quả do thư viện trả về. Khi đổi mật khẩu, tạo salt mới và cập nhật hash theo giao dịch an toàn.
- Các mặc định của `PasswordHasher()` có thể thay đổi theo phiên bản thư viện; cần quản lý cấu hình, đo độ trễ/bộ nhớ và quyết định khi nào rehash sau xác minh thành công.
- Nếu hệ thống đang có hash từ trước được tạo với quy tắc xử lý Unicode khác, **không tự ý thay** quy tắc xác minh của chúng. Lưu metadata hoặc duy trì đường xác minh tương thích, rồi di chuyển an toàn.

## 8. Thiết kế biểu mẫu để người dùng thực sự chọn được mật khẩu dài

Chính sách đúng có thể thất bại nếu giao diện khiến người dùng không nhập được mật khẩu phù hợp.

| Thiết kế không phù hợp | Thiết kế nên dùng |
| --- | --- |
| Chỉ chấp nhận tối đa 20 ký tự | Hỗ trợ passphrase dài (ít nhất 64 ký tự) |
| Cấm khoảng trắng hoặc dấu tiếng Việt vô lý | Cho phép ký tự in được, khoảng trắng và Unicode trong phạm vi được hỗ trợ |
| Ngăn paste vào ô mật khẩu | Cho phép paste, autofill và dùng trình quản lý mật khẩu |
| Bắt buộc đổi sau mỗi 30 ngày dù không có dấu hiệu rủi ro | Yêu cầu đổi khi có bằng chứng lộ bí mật hoặc lý do rõ ràng |
| Bắt dùng chữ hoa, số, ký tự đặc biệt theo mẫu cố định | Hướng dẫn độ dài, tránh mật khẩu bị lộ và khuyến khích bí mật riêng biệt |
| Hiển thị “Quá yếu” mà không giải thích | Thông báo rõ ngưỡng tối thiểu, lý do bị từ chối và cách cải thiện |
| Cắt bỏ ký tự vượt trần mà không báo | Từ chối với thông báo rõ ràng hoặc tăng giới hạn hệ thống |

Thông điệp biểu mẫu tham khảo: **“Sử dụng ít nhất 15 ký tự; bạn có thể dùng nhiều từ tạo thành một passphrase. Đừng dùng mật khẩu phổ biến hoặc mật khẩu đã sử dụng ở dịch vụ khác.”**

Nên có nút hiện/ẩn mật khẩu, hỗ trợ dán từ trình quản lý mật khẩu, và phản hồi độ dài khi nhập mà không gửi mật khẩu tới hệ thống phân tích. Thước đo “mật khẩu mạnh” cần tránh tạo cảm giác an toàn sai: chuỗi đạt ngưỡng chiều dài chưa chắc chống được từ điển.

## 9. Kiểm thử và các tình huống biên

Một bộ kiểm tra chức năng cần bao phủ các trường hợp sau:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Mật khẩu 14 code point, đăng nhập chỉ bằng mật khẩu, ngưỡng 15 | Từ chối với thông báo tối thiểu 15 |
| Mật khẩu 15 code point nhưng trùng mật khẩu phổ biến | Từ chối do blocklist |
| Mật khẩu 15 code point và không nằm trong blocklist | Có thể vượt qua **hai** bước kiểm tra đó; chưa có nghĩa chắc chắn an toàn trong mọi trường hợp |
| Passphrase chứa nhiều khoảng trắng hợp lệ | Giữ nguyên khoảng trắng khi lưu hash và xác minh |
| Chuỗi Unicode dựng sẵn và chuỗi dấu tổ hợp tương đương NFC | Có cách chuẩn hóa và đếm nhất quán trên đăng ký/đăng nhập |
| Chuỗi chứa emoji nhiều code point | Giao diện và máy chủ đếm nhất quán theo chính sách |
| Mật khẩu dài vượt 72 byte trên hệ thống bcrypt cũ | Không được âm thầm cắt; phải phát hiện/giải quyết hành vi thư viện |
| Tạo mật khẩu hợp lệ trong lúc MFA bật, sau đó tắt MFA | Đánh giá lại yêu cầu của đường đăng nhập một yếu tố; không tự hạ mức bảo vệ |
| Tài khoản có hash cũ tạo theo quy tắc độ dài trước đây | Có đường xác minh và kế hoạch nâng cấp, không tự khóa tài khoản |
| Đầu vào rất dài hoặc nhiều yêu cầu đồng thời | Có giới hạn tài nguyên hợp lý, tránh gây quá tải bộ băm |

Các kiểm tra trên quan trọng vì lỗi về ký tự Unicode hoặc xử lý input có thể biến một chính sách đúng về mặt lý thuyết thành trải nghiệm lỗi hoặc lỗ hổng xác thực.

## 10. Độ dài kết hợp với salt, cost và các lớp phòng vệ

Để chống mất an toàn mật khẩu, hãy nhìn toàn bộ chuỗi:

```mermaid
flowchart TD
    A["Người dùng chọn password hoặc passphrase"] --> C["Chuẩn hóa Unicode nhất quán"]
    C --> B["Kiểm tra độ dài + blocklist"]
    B -->|"Đạt"| D["Argon2id/scrypt/bcrypt/PBKDF2<br/>salt ngẫu nhiên + tham số chi phí"]
    D --> E["Lưu hash, salt và tham số<br/>không lưu mật khẩu gốc"]
    F["Người dùng đăng nhập"] --> G["Chuẩn hóa đầu vào + giới hạn tốc độ"]
    G --> H["Xác minh hash bằng thư viện"]
    E --> H
    H -->|"Khớp"| I["MFA + giám sát rủi ro"]
    I --> J["Cấp phiên an toàn nếu đủ điều kiện"]
```

Quy tắc chuẩn hóa được áp dụng **trước khi kiểm tra độ dài và blocklist**, và cũng được áp dụng khi xác minh. Không được dùng hai cách diễn giải đầu vào khác nhau giữa bước kiểm tra và bước hash.

Một hệ thống có thể chọn Argon2id vì khả năng điều chỉnh chi phí theo **bộ nhớ, thời gian và độ song song**. Với scrypt, chi phí bộ nhớ cũng là đặc tính quan trọng; bcrypt có tham số cost và ràng buộc đầu vào theo byte; PBKDF2 dựa trên số vòng lặp và biến thể HMAC. Các tham số phải được benchmark trên hạ tầng thực và nâng cấp theo thời gian.

Salt ngẫu nhiên, riêng cho mỗi hash ngăn khả năng tái sử dụng các bảng tính trước (như rainbow table) trên nhiều tài khoản. Nhưng salt **không biến mật khẩu yếu thành mật khẩu mạnh**. Ngược lại, một passphrase đủ dài không có nghĩa hệ thống được phép lưu `SHA256(password)` hoặc dùng mã hóa có thể giải ngược thay vì password hashing.

Khi chi phí băm tăng, không nên xác minh một mật khẩu bằng cách **băm lại với salt mới rồi so trực tiếp hai chuỗi hash**. Hãy dùng API `verify` của thư viện với salt và tham số đã lưu; nếu cấu hình cũ cần nâng cấp, chỉ rehash sau khi xác minh thành công.

## 11. Triển khai chính sách mới cho hệ thống đang hoạt động

Giả sử hệ thống cũ chỉ yêu cầu 8 ký tự và nay muốn nâng lên 15 ký tự cho đăng nhập một yếu tố. Việc đổi chính sách cần tránh khiến người dùng hiện tại bị mất quyền truy cập:

1. **Áp dụng ngưỡng mới** cho lần đăng ký, đổi mật khẩu và đặt lại mật khẩu tiếp theo.
2. **Giữ đường xác minh tương thích** cho mật khẩu hiện tại nếu không có sự cố bảo mật bắt buộc thu hồi; không kiểm tra lại độ dài mới khi đăng nhập bằng hash cũ.
3. **Thông báo rõ chính sách** và cho người dùng thời gian chọn passphrase mới; ưu tiên hỗ trợ password manager.
4. **Rà soát thuật toán lưu hash**: nếu đang dùng MD5/SHA-1/SHA-256 trực tiếp, phải có kế hoạch nâng cấp sang Argon2id/scrypt/bcrypt/PBKDF2. Việc đổi ngưỡng độ dài không sửa được hash yếu đã lưu.
5. **Theo dõi tín hiệu vận hành** như lỗi đăng ký, lỗi đổi mật khẩu, yêu cầu khôi phục, và độ trễ xác minh; không thu thập hoặc log mật khẩu để đo độ dài thực tế.
6. Nếu có **bằng chứng mật khẩu hoặc hash đã lộ**, áp dụng quy trình thu hồi/đặt lại tương ứng. Đừng nhầm nâng ngưỡng độ dài với vô hiệu hóa bí mật đã bị đánh cắp.

Riêng với bcrypt cũ, kiểm tra kỹ giới hạn 72 byte trước khi mở rộng chính sách cho passphrase Unicode dài; không để phía giao diện hiển thị “chấp nhận” trong khi thư viện băm chỉ xử lý một phần chuỗi.

## 12. Các hiểu nhầm thường gặp

**“15 ký tự luôn an toàn hơn 12 ký tự.”** Không tuyệt đối. Mật khẩu 15 ký tự rất dễ đoán có thể yếu hơn chuỗi 12 ký tự sinh ngẫu nhiên. Mốc tối thiểu là hàng rào chống các lựa chọn quá ngắn, không phải bảo đảm mức entropy.

**“Passphrase dài có thể lấy từ câu thơ nổi tiếng.”** Không nên. Câu nổi tiếng có thể nằm trong từ điển đoán; các từ nên được chọn ngẫu nhiên, độc lập khi dùng phương pháp passphrase nhiều từ.

**“Nếu bắt chữ hoa, số và dấu đặc biệt thì có thể bỏ qua độ dài.”** Sai. Công thức thành phần dễ dẫn tới mẫu `Tên+Năm+!`. Ưu tiên độ dài và blocklist; việc bắt nhiều loại ký tự không thay thế được bí mật khó đoán.

**“MFA bật rồi thì mọi tài khoản chỉ cần 8 ký tự.”** Không nhất thiết. Phải xét MFA có được thực thi trên mọi đường xác thực hay không và yêu cầu rủi ro cụ thể; hệ thống có thể chọn ngưỡng cao hơn.

**“64 ký tự là số tối đa bắt buộc.”** Sai. Hướng dẫn nói hệ thống nên **hỗ trợ ít nhất** mức độ dài này; ứng dụng có thể hỗ trợ nhiều hơn với giới hạn tài nguyên hợp lý.

**“72 byte bcrypt nghĩa là 72 chữ cái tiếng Việt.”** Sai. Byte UTF-8 và số ký tự có thể khác nhau; không chấp nhận việc cắt thầm lặng.

**“Có salt và Argon2id thì mật khẩu `123456789012345` đã đủ tốt.”** Sai. Kẻ tấn công vẫn có thể đoán chuỗi quá phổ biến; salt và chi phí băm chỉ thay đổi chi phí mỗi lần thử.

## 13. Checklist chính sách độ dài tối thiểu

- [ ] Xác định đường đăng nhập một yếu tố hay đa yếu tố được bắt buộc; chọn ngưỡng phù hợp (tham khảo 15/8 ký tự của NIST).
- [ ] Chấp nhận password và passphrase dài, ít nhất 64 ký tự; không cắt âm thầm.
- [ ] Thống nhất chuẩn hóa Unicode và cách đếm ký tự giữa giao diện, API, đăng ký và đăng nhập.
- [ ] Kiểm tra blocklist mật khẩu phổ biến, bị lộ hoặc dễ đoán; không dựa hoàn toàn vào độ dài.
- [ ] Hỗ trợ paste, autofill, password manager và khoảng trắng/ký tự Unicode khi môi trường hỗ trợ.
- [ ] Không bắt quy tắc chữ hoa/số/dấu đặc biệt chỉ để tăng “độ phức tạp” hình thức.
- [ ] Dùng password hashing chuyên dụng với salt ngẫu nhiên và tham số chi phí được đo đạc.
- [ ] Kiểm tra giới hạn **byte** của thư viện hashing, đặc biệt với bcrypt và passphrase Unicode.
- [ ] Có kế hoạch giữ tương thích và nâng cấp mật khẩu/hash cũ khi đổi chính sách.
- [ ] Bảo vệ đăng nhập trực tuyến bằng rate limit, MFA và giám sát bất thường.

## 14. Câu hỏi tự kiểm tra

1. **Vì sao `aaaaaaaaaaaaaaa` chưa phải mật khẩu mạnh dù có 15 ký tự?** Vì nó rất dễ đoán; độ dài không đồng nghĩa với độ ngẫu nhiên hay entropy.
2. **Vì sao cần để hệ thống chấp nhận ít nhất 64 ký tự?** Để không loại bỏ password/passphrase dài và các bí mật do trình quản lý mật khẩu sinh ra.
3. **Mốc 8 ký tự trong bối cảnh MFA có nên tự áp dụng nếu người dùng có thể tắt MFA?** Không; phải xem xét tất cả đường đăng nhập và yêu cầu bảo vệ thực tế.
4. **Một chữ có dấu tiếng Việt có luôn bằng một byte UTF-8 không?** Không. Code point, grapheme cluster và byte là các đơn vị khác nhau.
5. **Vì sao chặn mật khẩu bị lộ vẫn cần thiết khi đã đặt tối thiểu 15 ký tự?** Vì nhiều mật khẩu dài vẫn nằm trong từ điển đoán hoặc từng xuất hiện trong dữ liệu rò rỉ.
6. **Nâng ngưỡng tối thiểu từ 8 lên 15 có tự nâng mức an toàn của hash đã lưu không?** Không. Hash cũ và mật khẩu cũ vẫn cần được đánh giá, nâng cấp theo quy trình; độ dài mới chỉ kiểm soát lựa chọn mật khẩu ở các lần tạo/thay đổi.

**Ghi nhớ:** Độ dài tối thiểu là một **hàng rào chất lượng đầu vào** cho password và passphrase. Nó phát huy tác dụng khi hệ thống cho phép bí mật dài, dùng blocklist để ngăn lựa chọn dễ đoán, xử lý Unicode nhất quán và lưu mật khẩu bằng thuật toán chuyên dụng với salt cùng chi phí tính toán phù hợp.
