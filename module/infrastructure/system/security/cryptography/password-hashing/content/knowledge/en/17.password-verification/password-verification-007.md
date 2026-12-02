# Thông báo lỗi xác minh mật khẩu: an toàn, rõ ràng và không làm lộ tài khoản

Một màn hình đăng nhập cần trả lời người dùng khi không thể tiếp tục xác thực. Nhưng **cách diễn đạt lỗi** có thể vô tình tiết lộ thông tin: tài khoản có tồn tại không, mật khẩu đã đúng chưa, tài khoản đang bị khóa hay chưa, hệ thống dùng loại password hash nào. Những khác biệt đó có thể bị tự động khai thác để **dò danh sách tài khoản** (*account enumeration*), lựa chọn mục tiêu thử mật khẩu hoặc thu thập thông tin về hệ thống.

Mục tiêu không phải là giấu mọi vấn đề sau một câu “Có lỗi xảy ra”. Hệ thống phải vừa **tránh tiết lộ chi tiết nhạy cảm**, vừa **phân biệt đúng lỗi do thông tin đăng nhập không khớp với sự cố hạ tầng** để người dùng và đội vận hành có hướng xử lý phù hợp.

Trong module password hashing, xác minh mật khẩu thường gồm: đọc bản ghi, xác định thuật toán và tham số, chạy Argon2id/bcrypt/scrypt/PBKDF2 với salt tương ứng, so khớp kết quả, kiểm tra trạng thái tài khoản, sau đó xử lý MFA, phiên đăng nhập và nâng cấp hash nếu cần. Bài này tập trung vào **đường báo lỗi** của quy trình đó, không nhầm báo lỗi với biện pháp chống dò đoán ngoại tuyến.

## 1. Vì sao thông báo lỗi cũng là một phần của bảo mật?

Hãy so sánh ba thông báo thường gặp:

| Thông báo khi đăng nhập thất bại | Người dùng hiểu gì? | Đối thủ có thể học được gì? |
| --- | --- | --- |
| “Email này không tồn tại.” | Định danh vừa nhập không có tài khoản | Có thể kiểm tra hàng loạt email thuộc hệ thống |
| “Mật khẩu của tài khoản này không đúng.” | Tài khoản tồn tại và mật khẩu sai | Xác nhận tài khoản là mục tiêu có thật |
| **“Email hoặc mật khẩu không đúng.”** | Thông tin đăng nhập chưa được chấp nhận | Không khẳng định riêng định danh hay mật khẩu nào sai |

Ví dụ, một bot có một danh sách địa chỉ email từ nguồn công khai. Nếu ứng dụng trả “Email không tồn tại” với địa chỉ A nhưng trả “Mật khẩu sai” với địa chỉ B, bot có thể thu được danh sách tài khoản hợp lệ mà chưa cần biết mật khẩu nào. Sau đó, danh sách đó có thể được dùng cho credential stuffing, lừa đảo cá nhân hóa hoặc tấn công vào quy trình khôi phục tài khoản.

**Nguyên tắc:** Với các lý do mà người gửi yêu cầu chưa được xác thực không có quyền phân biệt, **trả thông điệp và hành vi bên ngoài nhất quán**. Cụ thể, không nên để người dùng chưa được xác thực biết liệu **định danh không tồn tại** hay **mật khẩu không khớp**.

Tuy nhiên, tính nhất quán không chỉ nằm ở văn bản. HTTP status, cấu trúc JSON, thời gian phản hồi, cookie, thông báo email, hành vi CAPTCHA và khả năng đặt lại mật khẩu cũng có thể làm lộ sự khác biệt.

## 2. Phân loại lỗi trước khi chọn thông báo

Trong nội bộ, hệ thống cần biết chính xác lý do xử lý thất bại để bảo trì và điều tra. Phía người dùng chỉ nên thấy **mức thông tin tối thiểu để hành động**.

| Trường hợp nội bộ | Ý nghĩa | Phản hồi bên ngoài phù hợp |
| --- | --- | --- |
| Tài khoản không tồn tại | Không tìm được định danh | **Lỗi đăng nhập chung**, không xác nhận tài khoản |
| Mật khẩu ứng viên không khớp hash | Không xác minh được bí mật | **Cùng lỗi đăng nhập chung** |
| Tài khoản bị vô hiệu hóa hoặc không được phép đăng nhập | Chính sách tài khoản ngăn truy cập | Khi chưa xác thực, thường dùng thông báo chung; hướng dẫn hỗ trợ qua kênh độc lập |
| Tạm hạn chế thử đăng nhập do nhiều yêu cầu | Hệ thống đang điều tiết lưu lượng | **Thông báo thử lại sau**; không nói tài khoản nào bị khóa nếu điều đó tiết lộ sự tồn tại |
| CSDL hoặc secret manager không sẵn sàng | Không thể hoàn tất việc kiểm tra | **Lỗi dịch vụ tạm thời**, không nói mật khẩu sai |
| Dữ liệu hash hỏng hoặc định dạng chưa hỗ trợ | Bản ghi hoặc quy trình xác minh gặp lỗi | **Lỗi dịch vụ/khôi phục có kiểm soát**, ghi nhận nội bộ; không tiết lộ thuật toán/hash |
| Request thiếu trường hoặc quá kích thước được phép | Đầu vào không hợp lệ theo giao thức chung | **Lỗi dữ liệu đầu vào**; có thể nêu ràng buộc công khai không tiết lộ trạng thái tài khoản |
| Mật khẩu đúng nhưng chưa hoàn thành MFA | Xác thực mới đạt một phần | Chuyển sang bước xác minh bổ sung phù hợp, **chưa cấp phiên đăng nhập hoàn chỉnh** |
| Mã MFA sai hoặc hết hạn | Yếu tố bổ sung chưa được xác minh | Thông báo chung cho bước MFA, có hướng dẫn thử lại an toàn |

**Không đánh đồng lỗi hệ thống với sai mật khẩu.** Nếu không lấy được pepper từ secret manager, thư viện xác minh báo lỗi bất thường hoặc CSDL timeout, ứng dụng không có đủ bằng chứng để khẳng định mật khẩu sai. Trả “Sai mật khẩu” trong mọi sự cố khiến người dùng liên tục thử lại, tạo thêm tải và che giấu lỗi vận hành.

## 3. Mẫu thông báo đăng nhập không khớp

Một thông báo tiếng Việt ngắn, dễ hiểu:

> **Không thể đăng nhập. Vui lòng kiểm tra email hoặc mật khẩu và thử lại.**

Nếu ứng dụng chấp nhận username, số điện thoại hoặc một loại định danh khác, hãy viết khớp với giao diện:

> **Thông tin đăng nhập không đúng. Vui lòng kiểm tra và thử lại.**

Thông điệp chung này áp dụng khi tài khoản không tồn tại hoặc mật khẩu sai. Với một số trạng thái tài khoản nhạy cảm chưa thể tiết lộ, cũng có thể dùng cùng thông điệp tùy chính sách và luồng hỗ trợ.

### Những câu nên tránh ở giai đoạn chưa xác thực

- “Không tìm thấy email này trong hệ thống.”
- “Tài khoản này có tồn tại nhưng bạn nhập sai mật khẩu.”
- “Bạn đã nhập đúng mật khẩu, nhưng tài khoản đang bị đình chỉ.” nếu việc tiết lộ trạng thái không được phép.
- “Hash của bạn đã quá cũ, thuật toán đang dùng là bcrypt với cost 10.”
- “Secret pepper-v3 không thể đọc từ KMS.”
- “Thư viện Argon2 báo chuỗi PHC không hợp lệ ở user 1582.”

Những chi tiết cuối là thông tin vận hành hoặc thông tin về bản ghi xác thực. Người dùng cuối không cần chúng để sửa lỗi, còn kẻ tấn công có thể dùng chúng để tìm hiểu công nghệ và cấu trúc hệ thống.

### Giữ trải nghiệm sử dụng hữu ích

Đặt liên kết **“Quên mật khẩu?”**, hỗ trợ phương pháp xác thực thay thế đã được cấp phép hoặc hướng dẫn liên hệ hỗ trợ chung. Không tự động xác nhận rằng địa chỉ email tồn tại khi người dùng bấm liên kết khôi phục.

Một biểu mẫu đăng nhập tốt vẫn có thể thông báo các điều kiện không nhạy cảm, ví dụ “Bạn chưa nhập mật khẩu” hoặc “Dữ liệu vượt giới hạn độ dài được hỗ trợ”. Nhưng những quy tắc này phải **áp dụng giống nhau cho mọi định danh**, không tiết lộ việc tài khoản có trong CSDL hay không.

## 4. Mã lỗi API và HTTP status nên thiết kế thế nào?

API nên có **mã lỗi máy có thể hiểu** ổn định và thông báo hiển thị đã được kiểm soát. Không để frontend dựa vào chuỗi lỗi gốc của CSDL hoặc thư viện mật mã.

| Nhóm tình huống | HTTP status thường hợp lý | Mã lỗi công khai ví dụ | Thông điệp người dùng |
| --- | --- | --- | --- |
| Không xác thực được định danh/mật khẩu | **401 Unauthorized** | `AUTH_FAILED` | “Thông tin đăng nhập không đúng.” |
| Request không hợp lệ về cấu trúc hoặc vượt giới hạn công khai | **400 Bad Request** | `INVALID_REQUEST` | “Dữ liệu đăng nhập không hợp lệ.” |
| Quá nhiều yêu cầu, bị rate limit | **429 Too Many Requests** | `TRY_LATER` | “Có quá nhiều lần thử. Vui lòng thử lại sau.” |
| Dịch vụ xác minh tạm thời không hoạt động | **503 Service Unavailable** (khi phù hợp) | `AUTH_UNAVAILABLE` | “Tạm thời chưa thể đăng nhập. Vui lòng thử lại sau.” |
| Cần hoàn thành bước MFA sau khi mật khẩu đã hợp lệ | Theo giao thức MFA của hệ thống, chưa tạo phiên đầy đủ | `MFA_REQUIRED` hoặc trạng thái bước kế tiếp | “Vui lòng hoàn thành bước xác minh bổ sung.” |

Đây là **gợi ý thiết kế**, không phải quy định rằng mọi sản phẩm phải trả đúng một status cho mọi tình huống. Một số nền tảng có chuẩn phản hồi riêng. Điều cốt yếu là **các nguyên nhân nhạy cảm như “tài khoản không tồn tại” và “mật khẩu sai” không được phân biệt được qua API**.

### Ví dụ JSON cho đăng nhập không hợp lệ

```json
{
  "code": "AUTH_FAILED",
  "message": "Thông tin đăng nhập không đúng.",
  "request_id": "req_7f82e"
}
```

Trong kịch bản này, **cả định danh không tồn tại và mật khẩu sai đều nhận cùng HTTP status, mã lỗi, định dạng JSON và thông điệp**. `request_id` là mã tương quan phi bí mật, không chứa email, user ID hay nội dung mật khẩu; hệ thống có thể dùng để hỗ trợ điều tra mà không đưa log nội bộ tới client.

### Ví dụ cho sự cố dịch vụ

```json
{
  "code": "AUTH_UNAVAILABLE",
  "message": "Tạm thời chưa thể đăng nhập. Vui lòng thử lại sau.",
  "request_id": "req_0da61"
}
```

Lỗi này có thể phản ánh CSDL mất kết nối, xác minh gặp sự cố thư viện hoặc không thể đọc pepper. **Không trả thành công, không bỏ qua hash/pepper và không tự đổi sang thuật toán yếu hơn** khi gặp lỗi này.

### Rate limit không đồng nghĩa mật khẩu sai

Khi áp dụng giới hạn lượt thử, có thể sử dụng `429` và header `Retry-After` nếu chính sách cho phép. Nhưng phải cân nhắc **cách tính rate limit và thông tin rò rỉ**: nếu chỉ địa chỉ email đang tồn tại mới bị giới hạn theo tài khoản, còn email không tồn tại luôn được thử vô hạn, sự khác nhau có thể tiết lộ sự tồn tại tài khoản.

Thiết kế điều tiết nên áp dụng các nguyên tắc nhất quán cho định danh đã chuẩn hóa, kết hợp địa chỉ nguồn, thiết bị, tín hiệu rủi ro và ngưỡng toàn hệ thống. Không đặt một chính sách khóa tài khoản có thể bị lợi dụng để chặn lâu dài người dùng hợp lệ.

## 5. Account enumeration còn đi qua những kênh nào?

Ngay cả khi thông điệp màn hình đã thống nhất, những dấu hiệu khác có thể để lộ thông tin.

| Kênh quan sát | Ví dụ rò rỉ | Cách phòng ngừa |
| --- | --- | --- |
| **HTTP status/JSON** | Không tồn tại → 404; mật khẩu sai → 401 | Dùng cùng biểu diễn cho các nguyên nhân cần che giấu |
| **Thời gian phản hồi** | Không tìm thấy user trả ngay, user thật phải chạy Argon2id | Dùng đường xử lý tương đương khi thích hợp, benchmark và kiểm thử chênh lệch |
| **Kích thước phản hồi, header, cookie** | Chỉ user có thật mới nhận header hoặc cookie đặc biệt | Kiểm tra tổng thể phản hồi, không chỉ câu chữ |
| **CAPTCHA/khóa tài khoản** | CAPTCHA chỉ xuất hiện nếu email có tài khoản | Thiết kế chính sách đánh giá rủi ro không làm lộ trạng thái tài khoản |
| **Quên mật khẩu** | “Đã gửi email” khác “không tìm thấy người dùng” | Phản hồi chung: nếu tài khoản phù hợp tồn tại, hướng dẫn sẽ được gửi |
| **Đăng ký tài khoản** | “Email này đã đăng ký” | Cân nhắc chính sách chống enumeration phù hợp nhu cầu UX và rủi ro sản phẩm |
| **Email/SMS xác nhận** | API trả ngay chỉ với tài khoản tồn tại; email khác loại nội dung | Bảo vệ thông tin qua kênh được kiểm soát, tránh khác biệt API nhạy cảm |
| **MFA** | Chỉ sau mật khẩu đúng mới xuất hiện trạng thái yêu cầu MFA | Phân biệt rõ bước MFA là bước xác thực tiếp theo, không lộ thông tin ở bước mật khẩu sai |

**Không có một kỹ thuật duy nhất bảo đảm “thời gian không thể phân biệt hoàn toàn”** trên hệ thống phân tán với CSDL, queue và nhiều phiên bản hash. Mục tiêu thực tế là tránh các nhánh xử lý khác biệt rõ ràng, giảm rò rỉ có thể khai thác, đo đạc và áp dụng rate limiting cùng giám sát.

### Dummy hash cho định danh không tồn tại

Với password hashing chậm, một kỹ thuật giảm chênh lệch thời gian là **dùng một password verifier giả đã được tạo trước** cho các định danh không tồn tại. Khi đó, cả request đến tài khoản thật và không tồn tại đều phải chạy một phép kiểm tra KDF.

- Dummy verifier phải ở **định dạng hợp lệ** và có chi phí đại diện.
- Sinh verifier giả **một lần khi khởi tạo/chuẩn bị**, không sinh hash mới cho mỗi request không tìm thấy tài khoản.
- Tuyệt đối không coi việc dummy verify khớp là xác thực thành công cho tài khoản không tồn tại.
- Đặt rate limiting và giới hạn tác vụ KDF trước hoặc xung quanh đường này; nếu không, đối thủ có thể dùng tên ngẫu nhiên để ép máy chủ chạy KDF liên tục.
- Khi CSDL chứa nhiều tham số/thuật toán legacy, chênh lệch thời gian vẫn có thể tồn tại. Dummy verifier **không phải bằng chứng bảo đảm chống timing attack tuyệt đối**.

Việc dùng dummy hash cũng không thay thế **so sánh an toàn** của thư viện, chính sách che giấu trạng thái tài khoản và kiểm soát số lượt thử.

## 6. Lỗi thư viện password hashing phải được xử lý riêng

Các thư viện thường phân biệt **mật khẩu không khớp** với **bản ghi không hợp lệ** hoặc **lỗi khi tính toán**.

Ví dụ với thư viện `argon2-cffi`:

- `VerifyMismatchError`: ứng viên không khớp với verifier được lưu, nếu đường xử lý được thực thi hợp lệ.
- `InvalidHashError`: chuỗi hash không hợp lệ theo định dạng mà thư viện chấp nhận.
- `VerificationError`: một lỗi khác phát sinh khi xác minh; tùy nguyên nhân có thể cần điều tra.

**Không nên bắt tất cả exception rồi coi chúng đều là “sai mật khẩu”.** Một verifier bị hỏng, thiếu metadata hoặc một lỗi native có thể yêu cầu sửa dữ liệu, khôi phục có kiểm soát hoặc xử lý sự cố. Cũng không được đưa nguyên nội dung exception cho người dùng.

| Kết quả xử lý nội bộ | Quyết định nghiệp vụ | Hành động vận hành |
| --- | --- | --- |
| Verify thành công; account có quyền truy cập | Chuyển sang MFA hoặc cấp phiên theo policy | Có thể xem xét rehash sau khi xác minh đúng |
| `VerifyMismatchError` | Từ chối với thông báo lỗi thông tin đăng nhập chung | Ghi metric đăng nhập thất bại đã lọc bí mật |
| Không tìm được account | Từ chối với **cùng** thông báo chung | Có thể dùng dummy verifier theo thiết kế |
| Chuỗi hash sai format hoặc chưa hỗ trợ | Không xác minh được; không giả định mật khẩu sai | Ghi cảnh báo nội bộ, điều tra parser/migration; báo lỗi dịch vụ chung |
| Không đọc được pepper | Không xác minh được; **không bỏ pepper** | Báo lỗi dịch vụ, kiểm tra secret manager, quyền và cache hợp lệ |
| CSDL timeout hoặc lỗi hạ tầng KDF | Không có kết luận về mật khẩu | Báo lỗi dịch vụ, quan sát SLO, áp dụng cơ chế phục hồi |
| Tài khoản chưa đủ điều kiện đăng nhập | Từ chối theo policy, tránh lộ trạng thái khi chưa xác thực | Hướng dẫn liên hệ hỗ trợ hoặc quy trình xử lý riêng |

Nếu phiên bản thư viện hoặc ngôn ngữ triển khai sử dụng tên exception khác, cần xem tài liệu của **đúng phiên bản** đang dùng. Không giả định cùng một tên hàm có hành vi y hệt giữa Argon2id, bcrypt, scrypt và PBKDF2.

## 7. Ví dụ Python: phân loại kết quả xác minh mà không lộ trạng thái tài khoản

Ví dụ sau minh họa phần lõi xác minh với `argon2-cffi`. Nó trả về một **kết quả nghiệp vụ nội bộ**; tầng API chịu trách nhiệm chuyển kết quả sang HTTP status và thông báo công khai. Ví dụ **không** triển khai kết nối CSDL, rate limiting, MFA hay phát hành phiên.

```python
import secrets
from dataclasses import dataclass
from enum import Enum

from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)


class VerifyResult(Enum):
    PASSWORD_VALID = "password_valid"
    AUTH_FAILED = "auth_failed"
    AUTH_UNAVAILABLE = "auth_unavailable"


@dataclass(frozen=True)
class Account:
    password_hash: str
    login_allowed: bool


hasher = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB: ví dụ 64 MiB; cần benchmark
    parallelism=1,
)

# Tạo một verifier hợp lệ duy nhất trước khi nhận request.
# Không log mật khẩu giả, không hash lại cho mỗi tài khoản vắng mặt.
dummy_verifier = hasher.hash(secrets.token_urlsafe(32))


def check_password(
    account: Account | None,
    candidate: str,
) -> VerifyResult:
    # Lớp API phải kiểm tra kiểu/giới hạn input và rate limit trước hàm này.
    # Kể cả tài khoản bị vô hiệu hóa, vẫn cố gắng thực hiện đường
    # xác minh đại diện trước khi trả kết quả chung.
    encoded_hash = (
        account.password_hash
        if account is not None
        else dummy_verifier
    )

    try:
        matched = hasher.verify(encoded_hash, candidate)
    except VerifyMismatchError:
        matched = False
    except (InvalidHashError, VerificationError):
        # Hash hỏng hoặc lỗi thư viện; KHÔNG coi là nhập sai mật khẩu.
        # Tầng trên ghi lỗi nội bộ theo request_id, không ghi bí mật.
        return VerifyResult.AUTH_UNAVAILABLE

    if account is None or not account.login_allowed or not matched:
        return VerifyResult.AUTH_FAILED

    # Chỉ hợp lệ ở bước kiểm tra mật khẩu.
    # Chưa được coi là phiên đăng nhập thành công nếu còn yêu cầu MFA.
    return VerifyResult.PASSWORD_VALID


# Mô phỏng một tài khoản thử nghiệm và một định danh không tồn tại.
stored = hasher.hash("Passphrase thử nghiệm có dấu")
known = Account(password_hash=stored, login_allowed=True)

assert check_password(known, "Passphrase thử nghiệm có dấu") == (
    VerifyResult.PASSWORD_VALID
)
assert check_password(known, "Sai mật khẩu") == VerifyResult.AUTH_FAILED
assert check_password(None, "Sai mật khẩu") == VerifyResult.AUTH_FAILED
```

**Vì sao ví dụ dùng dummy verifier?** Khi tài khoản không tồn tại, ứng dụng vẫn thực hiện một phép Argon2id tương tự thay vì trả kết quả ngay. Sau đó, nó **luôn** trả `AUTH_FAILED` vì không có tài khoản hợp lệ. Điều này giảm một nguồn chênh lệch thời gian nhưng không loại bỏ mọi khác biệt do truy vấn CSDL, cache, hash legacy hoặc hạ tầng.

**Không nhầm lỗi hash hỏng với mật khẩu sai.** Nếu `encoded_hash` tồn tại nhưng không đúng định dạng, hàm trả `AUTH_UNAVAILABLE` để tầng API ghi cảnh báo và trả thông báo dịch vụ không thể xử lý. Trong hệ thống thật, lỗi CSDL cũng phải được phân loại tương tự tại tầng lưu trữ. Những lỗi vận hành này không được tự động chuyển thành đăng nhập thành công hoặc bỏ qua bước KDF.

### Chuyển kết quả sang phản hồi API

```python
def public_response(result: VerifyResult) -> tuple[int, dict]:
    if result == VerifyResult.AUTH_FAILED:
        return 401, {
            "code": "AUTH_FAILED",
            "message": "Thông tin đăng nhập không đúng.",
        }
    if result == VerifyResult.AUTH_UNAVAILABLE:
        return 503, {
            "code": "AUTH_UNAVAILABLE",
            "message": "Tạm thời chưa thể đăng nhập. Vui lòng thử lại sau.",
        }

    # PASSWORD_VALID chỉ cho phép bước xác thực tiếp theo.
    # Nếu MFA được yêu cầu, chưa cấp session/token đầy đủ.
    return 200, {"code": "PASSWORD_VERIFIED"}
```

Mẫu `public_response` để **minh họa phân loại**, không phải bộ xử lý HTTP hoàn chỉnh. Trong sản phẩm thật, quá nhiều yêu cầu cần được chặn theo rate limit; dữ liệu đầu vào quá lớn cần được từ chối trước KDF; yêu cầu có MFA phải có state và token thử thách giới hạn quyền, thời hạn và số lượt thử. Không trả `PASSWORD_VERIFIED` một cách công khai nếu thiết kế ứng dụng không cần tiết lộ trạng thái của bước này; thông thường frontend chỉ cần chuyển sang giao diện MFA an toàn.

### Lưu ý khi dùng Argon2id, bcrypt, scrypt và PBKDF2

Với Argon2id, thư viện thường đọc tham số và salt từ chuỗi hash tự mô tả. Với bcrypt, phải lưu ý giới hạn **72 byte đầu vào** phổ biến trong nhiều triển khai, không được cắt ngầm mật khẩu. Với scrypt hoặc PBKDF2 dùng định dạng tự quản lý, ứng dụng cần xác minh `N/r/p` hoặc iterations/PRF, salt, chiều dài digest và phiên bản chính sách **trước khi chạy KDF**.

Một bản ghi bị sửa thành `iterations=2_000_000_000` hoặc `memory_cost` cực lớn có thể gây quá tải khi xác minh. Validation và hạn chế công suất phải nằm trong thiết kế xác thực; thông báo lỗi công khai không thay thế kiểm soát tài nguyên.

## 8. Lỗi đầu vào: khi nào có thể hướng dẫn cụ thể?

**Lỗi cú pháp không liên quan trạng thái tài khoản** có thể được hướng dẫn rõ hơn để người dùng sửa:

- Trường định danh hoặc mật khẩu đang để trống.
- Request không đúng JSON/schema bắt buộc.
- Dữ liệu vượt kích thước tối đa được công bố.
- Mật khẩu chứa chuỗi không thể xử lý theo chính sách encoding của dịch vụ, nếu kiểm tra này **không phụ thuộc vào tài khoản**.

Ví dụ, “Mật khẩu vượt giới hạn kích thước cho phép” có thể an toàn nếu cùng một giới hạn được áp dụng trước khi tra cứu bất kỳ tài khoản nào. Nhưng không nên nói “Tài khoản này đang dùng bcrypt nên mật khẩu của bạn dài quá 72 byte”, vì thông điệp đó có thể tiết lộ thuật toán của một tài khoản cụ thể.

### Unicode và tính nhất quán

Một mật khẩu có dấu tiếng Việt có thể có nhiều biểu diễn Unicode: ký tự dựng sẵn và chuỗi ký tự kết hợp. Ứng dụng cần xác định rõ chính sách như **UTF-8 nguyên bản** hoặc **NFC trước UTF-8**, và dùng cùng chính sách khi đăng ký và xác minh cho từng bản ghi.

Nếu hai thiết bị gửi byte khác nhau, kết quả verify có thể không khớp. Tuy nhiên, **đừng tự động chuyển chữ thường, xóa dấu, trim khoảng trắng hoặc thử hàng loạt phép biến đổi** để làm mật khẩu “dễ khớp hơn”. Các thao tác đó thay đổi ý nghĩa của bí mật và có thể tạo những mật khẩu khác nhau cùng mở khóa một tài khoản.

Đừng âm thầm cắt mật khẩu quá dài để vừa giới hạn thư viện. Với bcrypt, 72 là **byte**, không phải 72 ký tự Unicode; phải hiểu và kiểm soát hành vi cắt/từ chối của phiên bản thư viện trước khi triển khai.

## 9. Thông báo lỗi khi có MFA và khôi phục tài khoản

Xác thực mật khẩu và hoàn tất đăng nhập không phải lúc nào cũng là cùng một bước. Hệ thống có thể cần OTP, passkey, thiết bị tin cậy hoặc bước phê duyệt bổ sung.

### Chỉ chuyển MFA sau khi bước mật khẩu hợp lệ

Nếu bước mật khẩu thất bại, giữ phản hồi chung như các tình huống không tồn tại tài khoản. Nếu mật khẩu đã được xác minh và người dùng có quyền tiếp tục, dịch vụ có thể gửi **thử thách MFA** thông qua giao thức đã thiết kế.

- Không cấp access token đầy đủ chỉ vì password verify thành công khi policy còn yêu cầu MFA.
- Token hoặc state dành cho MFA phải **giới hạn phạm vi**, thời gian sống và lượt thử.
- Thông báo “Mã xác minh không hợp lệ hoặc đã hết hạn” có thể hữu ích nhưng không nên phân biệt quá chi tiết các trạng thái nhạy cảm hoặc số lượng mã hợp lệ.
- Khi dịch vụ MFA không hoạt động, không tự động bỏ qua yếu tố thứ hai; báo lỗi tạm thời và cung cấp phương thức dự phòng đã được thiết kế.

### Quên mật khẩu mà không xác nhận email

Một phản hồi phù hợp cho biểu mẫu khôi phục:

> **Nếu thông tin phù hợp với một tài khoản, chúng tôi sẽ gửi hướng dẫn khôi phục qua kênh đã đăng ký.**

Ở đây hệ thống không xác nhận địa chỉ vừa nhập thuộc tài khoản nào. Email hoặc hướng dẫn thật chỉ được gửi khi phù hợp và theo quy trình an toàn. Cần bảo vệ token đặt lại mật khẩu: đủ ngẫu nhiên, thời hạn hợp lý, dùng một lần, giới hạn thử đoán và tránh đưa token vào log hoặc đường truyền không an toàn.

**Không sử dụng lỗi đăng nhập chung để che giấu lỗi khôi phục nghiêm trọng** một cách vĩnh viễn. Nếu hệ thống gửi email/OTP bị lỗi trên diện rộng, đội vận hành cần phát hiện và sửa; người dùng có thể được thông báo dịch vụ tạm thời không sẵn sàng mà không bị lộ thông tin tài khoản.

## 10. Logging nội bộ và phản hồi bên ngoài phải tách biệt

Người dùng thấy thông báo chung, nhưng hệ thống vẫn cần đủ dữ liệu để phân tích sự cố, giám sát tấn công và cải thiện luồng xác thực. Điều này đòi hỏi **hai lớp thông tin khác nhau**.

### Lớp bên ngoài: tối thiểu, ổn định và có thể hỗ trợ

Nên bao gồm mã lỗi công khai, thông báo đã được rà soát theo ngôn ngữ sản phẩm và tùy chọn `request_id` không chứa dữ liệu nhạy cảm. Không kèm stack trace, chi tiết SQL, pepper ID, hash string, salt hay tham số của tài khoản cụ thể.

### Lớp nội bộ: có phân loại nhưng không chứa bí mật

Có thể ghi:

| Trường/sự kiện nội bộ | Tác dụng | Lưu ý |
| --- | --- | --- |
| `request_id` và timestamp | Liên kết log, trace và báo cáo hỗ trợ | Tránh đưa email, password hay secret vào ID |
| `outcome`: invalid credentials, throttled, unavailable | Phân loại chất lượng dịch vụ/tấn công | Chỉ nhân sự/hệ thống được phép truy cập |
| `reason_code` ở mức kỹ thuật | Ví dụ `DB_TIMEOUT`, `PEPPER_UNAVAILABLE`, `HASH_FORMAT_INVALID` | Không gửi nguyên reason code ra client |
| Thời gian DB lookup, KDF và queue | Phân tích SLO và timing discrepancy | Không gắn kèm mật khẩu |
| Tín hiệu nguy cơ/rate-limit theo chính sách | Nhận diện brute force/credential stuffing | Bảo vệ dữ liệu cá nhân, quyền truy cập và thời hạn lưu |
| Số lượng lỗi theo phiên bản verifier hoặc dịch vụ | Phát hiện rollout/migration lỗi | Không cần log toàn bộ hash hoặc salt |

**Không ghi** mật khẩu ứng viên (kể cả sai), mật khẩu đã chuẩn hóa, HMAC pepper trung gian, khóa secret manager, session token, reset token, verifier đầy đủ hay request body đăng nhập. Việc log nguyên body khi HTTP 401 là một đường rò rỉ rất phổ biến nếu hệ thống quan sát chưa được cấu hình lọc.

### Ví dụ log có cấu trúc, không chứa bí mật

```json
{
  "event": "auth.password_verify",
  "request_id": "req_7f82e",
  "outcome": "unavailable",
  "reason_code": "HASH_FORMAT_INVALID",
  "service": "authentication",
  "duration_ms": 182
}
```

Đây chỉ là dữ liệu giả để mô tả schema. Log nội bộ vẫn cần phân quyền truy cập, chính sách lưu giữ và bảo vệ khi xuất sang hệ thống giám sát. Nếu muốn theo dõi số lần thử của một tài khoản, cân nhắc sử dụng định danh nội bộ được kiểm soát thay cho việc ghi trực tiếp email trong mọi log.

## 11. Đảm bảo thông báo lỗi không làm tăng rủi ro từ chối dịch vụ

Khi dùng Argon2id hoặc scrypt, một lượt verify có thể tiêu tốn hàng chục MiB RAM. Nếu một đối thủ gửi nhiều yêu cầu với định danh ngẫu nhiên, hệ thống dùng dummy hash sẽ chạy KDF nhiều lần. Đây là đánh đổi rõ ràng:

**Đường kiểm tra đồng đều giúp hạn chế enumeration, nhưng nếu không có rate limiting và kiểm soát đồng thời thì có thể trở thành mục tiêu DoS.**

Một kiến trúc cơ bản:

```mermaid
flowchart TD
    A[Request đăng nhập] --> B[Kiểm tra schema và kích thước chung]
    B --> C[Rate limiting và tín hiệu rủi ro]
    C --> D{Được phép xử lý?}
    D -->|Không| E[429: Thử lại sau]
    D -->|Có| F[Đọc bản ghi theo định danh]
    F --> G{Có bản ghi?}
    G -->|Có| H[Chọn verifier của tài khoản]
    G -->|Không| I[Chọn dummy verifier đã chuẩn bị]
    H --> J[Kiểm soát số KDF chạy đồng thời]
    I --> J
    J --> K[Verify với thư viện phù hợp]
    K --> L{Hợp lệ và account được phép?}
    L -->|Không| M[401: Thông tin đăng nhập không đúng]
    L -->|Có| N[MFA hoặc hoàn tất xác thực]
    O[Lỗi DB, KDF, secret manager] -.-> P[503: Dịch vụ tạm thời không sẵn sàng]
```

Nếu số lượt KDF chạy đồng thời vượt năng lực RAM, yêu cầu có thể bị xếp hàng hữu hạn hoặc trả lỗi tải theo thiết kế. **Không tự giảm chi phí password hashing theo từng request hoặc bỏ pepper khi hệ thống quá tải.**

### Kiểm tra dưới tải thực tế

Khi đánh giá luồng lỗi, cần kiểm thử cả các trường hợp người dùng thật và bot:

- Hàng trăm định danh không tồn tại với mật khẩu ngẫu nhiên.
- Nhiều lượt sai mật khẩu trên tài khoản thật.
- Một số lượt đúng mật khẩu và yêu cầu MFA.
- Hash cũ dùng tham số khác so với hash mới.
- Lỗi truy cập CSDL, KMS/secret manager, thư viện hashing.
- Burst lưu lượng và giới hạn CPU/RAM của container.

Đo p95/p99 toàn API, queue wait, số verify đang chạy, peak memory, CPU throttling, số lỗi 429/503 và tỷ lệ phát hiện hành vi bất thường. Nếu không thiết kế trước, nỗ lực “làm đồng đều thời gian” có thể khiến hệ thống đắt đỏ tới mức không thể vận hành.

## 12. Bảng kiểm thử bảo mật cho thông báo xác minh

| Ca kiểm thử | Kết quả cần đạt |
| --- | --- |
| Email chưa từng đăng ký và mật khẩu tùy ý | `401 AUTH_FAILED`, không xác nhận email tồn tại |
| Email có tài khoản, sai mật khẩu | **Cùng** status, code, message và cấu trúc phản hồi như trường hợp trên |
| Khác biệt về chữ hoa/thường hoặc Unicode của mật khẩu | Không tự sửa mật khẩu ngoài policy, verify đúng bản ghi |
| Tài khoản không được phép đăng nhập | Không tiết lộ trạng thái nhạy cảm cho người chưa xác thực |
| Hash Argon2id hỏng hoặc parser báo lỗi | Không trả “mật khẩu sai” như thể verify thành công; báo lỗi dịch vụ, ghi reason nội bộ |
| Pepper không truy cập được | Không bỏ pepper, không fail-open; báo lỗi dịch vụ |
| Request mật khẩu vượt byte limit chung | Từ chối đầu vào có kiểm soát, không cắt ngầm; không phụ thuộc email có tồn tại |
| Định danh không tồn tại, có dummy verifier | Vẫn chạy đường KDF đại diện; không thể xác thực thành công |
| Vượt rate limit | Điều tiết nhất quán; không làm lộ việc tài khoản có trong CSDL |
| Tài khoản đúng mật khẩu nhưng cần MFA | Chỉ cấp quyền hoàn chỉnh khi MFA hoàn tất |
| Mã MFA sai/hết hạn | Thông báo MFA phù hợp; token thử thách bị giới hạn |
| Quên mật khẩu với email có/không tồn tại | Phản hồi chung không tiết lộ tài khoản qua API |
| Thử nhiều lần với tài khoản và hash khác cost | Quan sát độ trễ; không kết luận chỉ dựa vào câu chữ |
| Quan sát log ở các lỗi 401/429/503 | Không có mật khẩu, token, salt, hash đầy đủ hoặc pepper |
| Sau nâng cấu hình Argon2id | Chỉ rehash sau xác minh đúng, không xảy ra khi sai mật khẩu |

### Phương pháp kiểm thử enumeration

Tạo bộ định danh thử nghiệm có cả tài khoản tồn tại và không tồn tại, dùng **mật khẩu sai cố định để so sánh các đường xử lý**. Quan sát status, body, header, cookie, kích thước, thời gian và dấu hiệu rate limiting qua nhiều mẫu trong cùng điều kiện. Không chỉ so sánh một request đơn lẻ vì thời gian bị ảnh hưởng bởi mạng, cache, CSDL và tài nguyên chia sẻ.

Nếu chênh lệch được phát hiện, điều tra theo từng lớp (lookup, KDF, policy, response, queue). Không che lỗi bằng cách thêm `sleep()` ngẫu nhiên vào mọi request: cách đó có thể tăng tài nguyên bị giữ và không giải quyết nguyên nhân rò rỉ một cách đáng tin cậy.

## 13. Các lỗi thiết kế thường gặp

| Sai lầm | Rủi ro | Cách xử lý phù hợp |
| --- | --- | --- |
| Trả “Không tìm thấy tài khoản” và “Sai mật khẩu” khác nhau | Dò danh sách tài khoản | Dùng cùng lỗi chung cho các nguyên nhân nhạy cảm |
| Gửi stack trace Argon2id/bcrypt cho client | Lộ công nghệ, metadata và lỗi nội bộ | Map lỗi thư viện sang mã dịch vụ chung; log kỹ thuật ở kênh hạn chế |
| Bắt mọi exception thành `AUTH_FAILED` | Che lỗi DB/pepper/hash hỏng, khiến người dùng thử liên tục | Phân biệt mismatch hợp lệ và lỗi xác minh không sẵn sàng |
| Khi KDF lỗi, bỏ hash/pepper hoặc chấp nhận đăng nhập | Fail-open, có thể dẫn tới chiếm tài khoản | Fail-closed, có thông báo tạm thời không sẵn sàng |
| Không tồn tại user thì trả ngay, user thật chạy KDF | Lộ tồn tại tài khoản qua thời gian | Cân nhắc dummy verifier và đo đạc; giới hạn tải |
| Tạo dummy hash mới cho mỗi tên không có tài khoản | Tăng chi phí và cơ hội DoS | Dùng verifier giả được chuẩn bị trước, kiểm soát KDF concurrency |
| Dùng 429 chỉ cho tài khoản đã tồn tại | Lộ trạng thái qua rate limit | Thiết kế key/chính sách điều tiết tránh tiết lộ tài khoản |
| Ghi request body khi login thất bại | Lộ mật khẩu và dữ liệu nhạy cảm | Lọc log body, token và các giá trị bí mật ở mọi trạng thái |
| Báo “Mật khẩu đúng” khi chưa hoàn thành MFA | Lộ bước xác thực và gây hiểu nhầm | Chuyển sang bước MFA được ràng buộc, chưa cấp phiên đầy đủ |
| Tự trim/lowercase/xóa dấu khi mật khẩu sai | Tăng số chuỗi được chấp nhận, làm sai chính sách | Xử lý Unicode đúng phiên bản, không sửa tùy tiện |
| Tự cắt mật khẩu quá giới hạn bcrypt | Nhiều mật khẩu khác nhau có thể xác minh như nhau | Ràng buộc đầu vào rõ ràng, kiểm tra hành vi thư viện |
| Trả “Chúng tôi đã gửi email reset” chỉ khi tài khoản tồn tại | Enumeration qua luồng khôi phục | Dùng phản hồi khôi phục chung và kênh bảo mật phù hợp |
| Thay đổi giao diện lỗi nhưng không kiểm tra cookie/header | Rò rỉ tồn tại tài khoản ở lớp khác | Test toàn bộ phản hồi, kể cả timing và side effects |

## 14. Tình huống tự đánh giá

### Tình huống A — Thông báo đẹp nhưng vẫn làm lộ email

Hai trường hợp đăng nhập sai đều hiển thị “Thông tin đăng nhập không đúng”. Tuy nhiên, email không tồn tại trả HTTP 404, còn email có thật trả HTTP 401.

**Câu hỏi:** Có chống được account enumeration chưa?

**Gợi ý trả lời:** Chưa. Đối thủ có thể đọc HTTP status mà không cần giao diện. Nên thống nhất status, mã lỗi và biểu diễn phản hồi cho những nguyên nhân cần che giấu, đồng thời kiểm tra header, cookie và độ trễ.

### Tình huống B — Secret manager không hoạt động

Máy chủ không lấy được pepper khi xác minh và trả “Sai mật khẩu” cho mọi người dùng.

**Câu hỏi:** Vì sao thông báo này chưa đúng?

**Gợi ý trả lời:** Hệ thống **không thể xác minh** nên không thể kết luận mật khẩu sai. Cần trả lỗi dịch vụ tạm thời, không bỏ pepper hoặc dùng verifier khác; ghi nhận sự cố nội bộ và phục hồi theo kế hoạch.

### Tình huống C — Dummy hash gây tải bất thường

Sau khi thêm dummy verifier, bot gửi hàng chục nghìn username ngẫu nhiên mỗi phút. CPU/RAM xác thực tăng cao.

**Câu hỏi:** Có nên xóa dummy verifier để giải quyết ngay?

**Gợi ý trả lời:** Cần giải quyết bài toán công suất và rate limiting đồng thời. Có thể điều chỉnh kiến trúc theo threat model, nhưng bỏ dummy mà trả ngay khi tài khoản không tồn tại có thể làm lộ timing. Giới hạn số phép KDF đồng thời, hàng đợi và lưu lượng đầu vào; đo lại trên tải đại diện.

### Tình huống D — Hash legacy bị lỗi

Một người dùng có verifier bcrypt legacy bị hỏng khi chuyển dữ liệu. Backend bắt tất cả lỗi thư viện rồi phản hồi “Mật khẩu không đúng”.

**Câu hỏi:** Tại sao đội hỗ trợ không thể chẩn đoán?

**Gợi ý trả lời:** Bản ghi hỏng là lỗi dữ liệu hoặc migration, khác với mật khẩu sai. Backend phải phân loại và ghi reason kỹ thuật an toàn để xử lý, không trả stack trace cho client, đồng thời cung cấp đường khôi phục/đặt lại mật khẩu khi cần.

### Tình huống E — Đã đúng mật khẩu nhưng chưa MFA

API gửi mã xác minh bổ sung rồi lập tức cấp access token đầy đủ trước khi người dùng nhập OTP.

**Câu hỏi:** Vấn đề nằm ở thông báo hay logic?

**Gợi ý trả lời:** Lỗi chính nằm ở **logic xác thực**. Thông báo “Cần xác minh bổ sung” phải đi cùng state quyền hạn hạn chế; chỉ cấp phiên đầy đủ sau khi MFA đạt yêu cầu.

### Tình huống F — Khôi phục tài khoản

API `/forgot-password` trả “Email không tồn tại” trong 50 ms, nhưng trả “Hướng dẫn đã gửi” sau 400 ms với email có thật.

**Câu hỏi:** Chỉ sửa câu chữ có đủ không?

**Gợi ý trả lời:** Không. Cần thiết kế phản hồi chung và xem xét cả side effect/thời gian, xử lý email bất đồng bộ hoặc cơ chế phù hợp, chống abuse và kiểm thử bằng nhiều mẫu. Không hứa có thể triệt tiêu mọi tín hiệu thời gian chỉ nhờ thêm một độ trễ cố định.

## 15. Checklist cho code review và vận hành

1. **Thông báo chung:** tài khoản không tồn tại và sai mật khẩu dùng cùng phản hồi bên ngoài, không tiết lộ trạng thái nhạy cảm trước xác thực.
2. **Phân loại nội bộ:** tách mismatch khỏi lỗi CSDL, KMS/secret manager, hash hỏng, format cũ và sự cố thư viện.
3. **Hợp đồng API:** mã lỗi ổn định, HTTP status phù hợp, message dễ hiểu và request ID không chứa dữ liệu nhạy cảm.
4. **Không fail-open:** khi không thể xác minh, không chấp nhận đăng nhập, không bỏ pepper, không chuyển sang SHA-256/hash yếu.
5. **Bảo vệ đường xác minh:** dùng thư viện chuyên dụng Argon2id/scrypt/bcrypt/PBKDF2 đúng tham số/salt; không tự so sánh dữ liệu mật mã tùy tiện.
6. **Chống enumeration đa kênh:** kiểm tra status, JSON, header, cookie, timing, CAPTCHA, rate limiting và luồng khôi phục.
7. **Giới hạn tải:** request validation chung, rate limiting, hàng đợi hữu hạn và số phép KDF đồng thời phù hợp tài nguyên.
8. **Đầu vào nhất quán:** cho phép Unicode theo policy; không trim/casefold/cắt ngầm; kiểm soát byte limit và định dạng bản ghi trước KDF.
9. **MFA và phiên:** không coi password verify thành công là hoàn thành đăng nhập nếu còn yếu tố bắt buộc.
10. **Log có chọn lọc:** chỉ ghi thông tin cần điều tra, không log password, pepper, hash đầy đủ, token, request body hay dữ liệu bí mật khác.
11. **Kiểm thử tự động:** cả lỗi mật khẩu, tài khoản vắng mặt, hash hỏng, secret manager mất kết nối, rate limit, MFA và account recovery.
12. **Theo dõi rollout:** khi đổi thuật toán/tham số, kiểm tra lỗi verify, tỷ lệ hash legacy, p95/p99, bộ nhớ và sự khác biệt giữa các replica.

**Thông báo lỗi xác minh tốt phải nói đủ để người dùng biết bước tiếp theo, nhưng không nói quá mức về tài khoản hoặc hạ tầng.** Đối với trường hợp định danh không tồn tại hay mật khẩu không khớp, hãy dùng lỗi chung và kiểm tra cả những khác biệt phi ngôn ngữ. Với lỗi KDF, dữ liệu hash hay secret manager, hãy từ chối an toàn, thông báo dịch vụ tạm thời không thể xử lý và ghi sự kiện nội bộ đã lọc bí mật. Kết hợp cách báo lỗi này với password hashing có salt và work factor phù hợp, rate limiting, MFA, bảo vệ backup và kiểm thử toàn bộ luồng đăng nhập sẽ giảm được cả nguy cơ lộ thông tin lẫn sự cố vận hành.
