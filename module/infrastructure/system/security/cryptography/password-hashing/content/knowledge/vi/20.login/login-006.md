# Thông báo lỗi không lộ thông tin

Khi một lần đăng nhập thất bại, ứng dụng cần cho người dùng biết **chưa thể hoàn tất xác thực**. Tuy nhiên, thông báo như “Email này không tồn tại”, “Sai mật khẩu của tài khoản này”, “Tài khoản bị khóa” hoặc “Tài khoản đã bật MFA” có thể cung cấp thêm thông tin cho người chưa chứng minh được mình là chủ tài khoản. Kẻ tấn công có thể khai thác các khác biệt đó để **dò sự tồn tại của tài khoản** (*account enumeration*), lập danh sách mục tiêu hoặc tìm hiểu cấu hình bảo vệ của nạn nhân.

**Thông báo lỗi không lộ thông tin** là thiết kế trong đó phản hồi bên ngoài chỉ tiết lộ lượng thông tin cần thiết để người dùng tiếp tục thao tác an toàn, trong khi **nguyên nhân chi tiết được phân loại và giám sát ở phía máy chủ**. Mục tiêu không phải che giấu mọi sự cố hay bắt người dùng đoán mò, mà là **không biến màn hình đăng nhập thành một công cụ tra cứu tài khoản và trạng thái bảo mật**.

Đây là bài thuộc chương **Đăng nhập** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Chủ đề gắn với cách lưu và xác minh mật khẩu bằng **Argon2id, bcrypt, scrypt hoặc PBKDF2**, dùng salt riêng, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Một password hash tốt chống dò đoán **ngoại tuyến** tốt hơn hàm băm nhanh, nhưng **không tự ngăn rò rỉ thông tin** từ API hoặc giao diện đăng nhập. Việc xác minh mật khẩu một chiều cũng khác với mã hóa mật khẩu để giải mã lấy lại plaintext.

> **Nguyên tắc cốt lõi:** trước khi xác thực đủ quyền, **“không tìm thấy tài khoản” và “mật khẩu không đúng” nên có phản hồi công khai tương đương**, đồng thời không để header, mã trạng thái, thời gian xử lý, hành vi khôi phục hay nhánh MFA vô tình tiết lộ khác biệt đáng kể. Những sự cố **khác loại thực sự** như máy chủ không sẵn sàng có thể cần thông báo khác, nhưng cũng không được tiết lộ bí mật hoặc tình trạng của tài khoản cụ thể.

## 1. Đối tượng tấn công muốn học được điều gì từ lỗi đăng nhập?

Giả sử một người có danh sách email của nhân viên một tổ chức. Họ thử đăng nhập mỗi email với một mật khẩu sai. Nếu hệ thống trả:

```text
email_a@example.test -> "Không tìm thấy người dùng"
email_b@example.test -> "Mật khẩu không đúng"
email_c@example.test -> "Tài khoản đã bị tạm khóa"
```

thì kẻ tấn công không cần biết mật khẩu thật cũng có thể suy ra email nào có tài khoản và email nào bị khóa. Những thông tin này có thể giúp họ chọn mục tiêu cho **credential stuffing**, phishing, quấy rối qua khôi phục tài khoản hoặc các bước tấn công khác.

| Thông tin bị lộ | Vì sao có giá trị với đối tượng tấn công? | Ví dụ nguồn rò |
| --- | --- | --- |
| **Tài khoản có tồn tại hay không** | Xác thực danh sách username/email mục tiêu | “Không tìm thấy email” khác “Sai mật khẩu” |
| **Tài khoản bị vô hiệu hóa/khóa** | Tiết lộ trạng thái và chính sách vận hành | Phản hồi riêng cho tài khoản khóa |
| **Tài khoản có bật MFA** | Cho biết một phần cấu hình xác thực | Bật màn hình MFA trước khi kiểm chứng mật khẩu |
| **Mật khẩu đúng nhưng bước khác sai** | Làm lộ sự chính xác của một yếu tố xác thực khi chưa đủ điều kiện | “Mật khẩu đúng nhưng bạn chưa đủ quyền” ở nhánh công khai |
| **Thuật toán hoặc phiên bản hash** | Gợi ý hệ thống legacy hoặc cấu hình yếu | Trả lỗi `Invalid bcrypt salt`, `Argon2 decode failed` |
| **Tình trạng backend** | Có thể hỗ trợ nhận diện hạ tầng hoặc thời điểm can thiệp | Stack trace, tên bảng DB, endpoint KMS, phiên bản thư viện |

Mức độ nguy hiểm phụ thuộc bối cảnh. Một dịch vụ công khai có hồ sơ người dùng có thể vốn công khai một số định danh, nhưng điều đó **không đồng nghĩa** endpoint đăng nhập nên tiết lộ thêm trạng thái mật khẩu, MFA hoặc khóa tài khoản.

## 2. Thông báo đăng nhập sai nên viết thế nào?

Với **thất bại của bước kiểm tra thông tin xác thực ban đầu**, có thể dùng một phản hồi chung như:

> **“Thông tin đăng nhập không hợp lệ. Vui lòng kiểm tra lại hoặc sử dụng chức năng khôi phục tài khoản.”**

Thông điệp này không xác nhận email tồn tại, không nói mật khẩu sai hay đúng, cũng không tiết lộ trạng thái khóa tài khoản. Nội dung có thể được điều chỉnh ngắn gọn cho giao diện và người dùng thực tế, miễn là **không phụ thuộc vào sự tồn tại của tài khoản hoặc kết quả từng kiểm tra nhạy cảm**.

| Thông báo công khai nên tránh khi chưa xác thực | Thông báo phù hợp hơn |
| --- | --- |
| “Email chưa đăng ký.” | “Thông tin đăng nhập không hợp lệ.” |
| “Email chính xác, mật khẩu sai.” | “Thông tin đăng nhập không hợp lệ.” |
| “Mật khẩu đúng nhưng tài khoản đã khóa.” | Phản hồi không xác nhận mật khẩu hoặc trạng thái; hướng dẫn hỗ trợ an toàn |
| “Tài khoản này phải đăng nhập bằng Google.” | Phản hồi/chỉ dẫn về các phương thức đăng nhập không tạo phép tra cứu tài khoản trái phép |
| “Không có tài khoản nào bật MFA với email này.” | Không tiết lộ trạng thái MFA trước khi hoàn thành yếu tố xác thực cần thiết |
| “Sai mật khẩu lần thứ 4, còn 1 lần trước khi khóa tài khoản của email X.” | Có thể cảnh báo chung về giới hạn số lần thử; không công khai bộ đếm theo tài khoản |

**Thân thiện với người dùng không nhất thiết phải chi tiết về nguyên nhân.** Ứng dụng có thể cung cấp liên kết “Quên mật khẩu?”, “Thử phương thức đăng nhập khác” hoặc “Liên hệ hỗ trợ” cho **mọi người**, thay vì chỉ hiện những lựa chọn đó khi username tồn tại.

### Khi nào có thể hiển thị thông tin cụ thể hơn?

Sau khi người dùng đã chứng minh quyền sở hữu tài khoản qua một bước xác thực phù hợp, hệ thống có thể đưa ra thông tin cần thiết để **hoàn thành quy trình tiếp theo**. Ví dụ, sau khi mật khẩu đã được xác minh và phiên đăng nhập ở **trạng thái chưa cấp quyền đầy đủ**, giao diện có thể yêu cầu mã MFA.

Tuy nhiên, thông báo cụ thể về trạng thái khóa, quyền truy cập hay lý do kiểm tra bảo mật vẫn phải được xem xét theo chính sách và mô hình đe dọa. **Biết mật khẩu không luôn chứng minh danh tính đầy đủ**: mật khẩu có thể đã bị đánh cắp, và có thể phải qua MFA hoặc bước khôi phục bổ sung.

## 3. Một thông điệp chung không đủ nếu API còn lộ qua kênh khác

Đối tượng tấn công không chỉ đọc **câu chữ** trên màn hình. Họ có thể quan sát phản hồi HTTP và hành vi của ứng dụng:

| Kênh quan sát | Cách bị lộ dù phần chữ đã giống nhau |
| --- | --- |
| **HTTP status** | Tài khoản không tồn tại trả `404`, sai mật khẩu trả `401` |
| **Response body** | Hai nhánh cùng thông báo nhưng `errorCode`, `reason` hoặc `userExists` khác nhau |
| **Độ dài/định dạng phản hồi** | Một nhánh trả JSON ngắn, nhánh kia có metadata hoặc URL khôi phục chỉ dành cho tài khoản tồn tại |
| **HTTP header** | `X-Account-State`, `Retry-After`, `Location`, `WWW-Authenticate` hoặc `Set-Cookie` khác theo sự tồn tại tài khoản |
| **Chuyển trang** | Một nhánh redirect sang trang “account disabled”, nhánh khác giữ tại form |
| **Thời gian phản hồi** | Username không tồn tại bỏ qua password KDF; username tồn tại chạy Argon2id/PBKDF2 |
| **Yêu cầu phụ** | Gọi thêm API MFA, tải avatar, logo tổ chức, thông tin thiết bị chỉ khi username tồn tại |
| **Rate limit/lockout** | Bộ đếm hoặc trạng thái khóa được trả khác cho tài khoản có thật |
| **Email/SMS** | Luồng “Quên mật khẩu” phản hồi khác theo có/không có tài khoản |

Do vậy, **cần kiểm thử phản hồi thực tế ở cấp HTTP**, không chỉ kiểm tra đoạn text hiển thị trong component giao diện.

### Ví dụ phản hồi chuẩn cho thông tin đăng nhập sai

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Cache-Control: no-store

{
  "code": "AUTHENTICATION_FAILED",
  "message": "Thông tin đăng nhập không hợp lệ."
}
```

Trong ví dụ này, **cả username không tồn tại lẫn mật khẩu sai** dùng cùng `401` và cùng cấu trúc phản hồi. Một `request_id` ngẫu nhiên do server cấp có thể khác giữa các request để hỗ trợ điều tra, **miễn là không mã hóa trạng thái tài khoản** vào ID. Không gửi chi tiết nội bộ như `reason: "USER_NOT_FOUND"` hoặc `hash_type: "legacy_pbkdf2"` cho client.

`401` chỉ là ví dụ phổ biến cho một API đăng nhập. Trong nhiều ứng dụng form, có thể dùng các lựa chọn status/redirect khác nếu giao thức yêu cầu, **nhưng phải nhất quán giữa những trường hợp xác thực thất bại cần được che giấu**. Đừng mặc định “trả `200` cho mọi lỗi” là an toàn: nó có thể làm hỏng semantics, giám sát và xử lý của client mà không sửa được kênh timing.

## 4. Phân loại lỗi nội bộ và phản hồi bên ngoài

Một hệ thống tốt phải **phân biệt nguyên nhân ở nội bộ để vận hành**, đồng thời **giảm chi tiết công khai** khi chưa xác thực.

| Kết quả nội bộ | Phản hồi công khai gợi ý | Xử lý tại máy chủ |
| --- | --- | --- |
| Username/email không tồn tại | Lỗi thông tin đăng nhập chung | Ghi nhận thất bại theo cơ chế bảo vệ dữ liệu |
| Username tồn tại, mật khẩu sai | Lỗi thông tin đăng nhập chung | Tăng tín hiệu chống brute force theo chính sách |
| Tài khoản bị khóa hoặc vô hiệu hóa trước khi đủ quyền xác thực | Không xác nhận trạng thái tài khoản trái phép | Giữ chính sách khóa; chỉ hướng dẫn khôi phục an toàn |
| Bản ghi hash hỏng hoặc định dạng không hỗ trợ | Không gửi chi tiết thuật toán/hash | **Fail closed**; ghi sự cố kỹ thuật, cân nhắc reset/khôi phục |
| Pepper/KMS hoặc verifier không sẵn sàng | Thông báo dịch vụ tạm gián đoạn nếu là lỗi hạ tầng | Giám sát, cảnh báo, không bỏ qua bước xác minh |
| Mật khẩu đúng nhưng MFA chưa hoàn tất | Chuyển sang **bước xác thực bổ sung được kiểm soát** | Chỉ cấp trạng thái xác thực tạm, không cấp full session |
| Mã MFA sai | Thông báo lỗi phù hợp trong phiên MFA tạm đã thiết lập hợp lệ | Rate limit mã MFA, không tiết lộ bí mật yếu tố xác thực |
| Yêu cầu quá nhiều/vi phạm giới hạn | Thông báo chậm lại hoặc thử sau | Giới hạn theo tín hiệu không làm lộ tài khoản |
| Request sai cú pháp hoặc vượt giới hạn kích thước | Lỗi kiểm tra đầu vào công khai | Từ chối trước KDF để tránh cấp phát vô ích |

**Không bắt mọi lỗi đều trả cùng một câu.** Lỗi backend không sẵn sàng khác với sai mật khẩu. Nếu database hoặc KMS ngừng hoạt động, có thể trả **`503 Service Unavailable`** và thông báo “Dịch vụ tạm thời không khả dụng”; nếu vượt giới hạn tốc độ, có thể trả **`429 Too Many Requests`**. Nhưng phải thiết kế để sự khác biệt đó **không trở thành tín hiệu tra cứu sự tồn tại của tài khoản**, ví dụ chỉ kích hoạt 429 theo bản ghi có thật mà không bảo vệ các identifier khác.

Nguyên tắc là **phân biệt theo loại sự cố công khai hợp lý, không phân biệt theo sự thật bí mật**. Đồng thời, mọi lỗi KDF/parse/secret phải **từ chối quyền truy cập**; không được tự chuyển sang xác minh bằng thuật toán yếu hoặc mặc định trả `success`.

## 5. Rò rỉ qua thời gian phản hồi: account enumeration

Một lỗi thiết kế thường gặp:

```python
# PSEUDOCODE: ví dụ có nguy cơ rò thông tin qua đường thực thi.
def login_naive(identifier, candidate):
    user = users.find_by_identifier(identifier)
    if user is None:
        return auth_failure()  # Không phải chạy KDF.

    if not verify_password(candidate, user.password_hash):
        return auth_failure()  # Có chạy KDF tốn CPU/RAM.

    return finish_login(user)
```

Hai nhánh trả **cùng câu chữ**, nhưng đường đi không giống nhau:

- Với tài khoản không tồn tại, server chỉ tra database rồi trả lỗi.
- Với tài khoản tồn tại, server có thể phải chạy KDF như Argon2id cần hàng chục MiB RAM, bcrypt với cost lớn hoặc PBKDF2 hàng trăm nghìn vòng.

Độ trễ khác nhau không nhất thiết đo được trong mọi môi trường; mạng, CPU scheduler, cache và hàng đợi tạo nhiễu. Nhưng nếu đối tượng tấn công có thể lặp đủ request và thu được tín hiệu thống kê, đó là một **kênh dò tài khoản**.

### Dummy hash: biện pháp giảm chênh lệch, không phải phép màu

Một phương án là giữ **bản ghi KDF giả hợp lệ** để chạy verifier cho username không tồn tại:

```text
Tra user theo identifier đã chuẩn hóa
             |
             +-- Có user -> verify ứng viên với password record thật
             |
             +-- Không có -> verify ứng viên với dummy password record
             |
             v
Chỉ nhận đăng nhập nếu user thật + verify đúng + mọi yêu cầu khác đạt
```

Dummy hash là **hash của một mật khẩu giả ngẫu nhiên không được dùng làm thông tin xác thực cho tài khoản thật**, được chuẩn bị trước, không tạo lại trên mỗi request. Mục tiêu là làm cả hai đường đi thực hiện công việc KDF tương tự; tuyệt đối không cho phép **dummy verify thành công** dẫn đến cấp phiên cho identifier không tồn tại.

**Các giới hạn quan trọng:**

1. Nếu database chứa cả **bcrypt cũ** và **Argon2id mới**, mỗi bản ghi có thể dùng cost khác nhau. Một dummy hash duy nhất không bảo đảm thời gian giống tất cả tài khoản.
2. KDF phụ thuộc CPU/RAM; dùng dummy hash đắt cho mọi username ngẫu nhiên có thể giúp đối tượng tấn công tạo **DoS** nếu thiếu rate limiting và giới hạn số verify chạy đồng thời.
3. Tốc độ database lookup, trạng thái cache, nhánh MFA, kết cấu JSON và các endpoint phụ vẫn có thể khác nhau.
4. Tính “gần tương đương” phải được **đo trên hạ tầng thực tế**, không được quảng bá là toàn bộ HTTP request chạy constant-time.

Không nhất thiết mọi hệ thống phải dùng dummy hash; lựa chọn cần dựa trên mức độ rủi ro dò tài khoản, quy mô tấn công có thể xảy ra và năng lực vận hành. Nhưng **phản hồi chung + chống lạm dụng + xem xét timing** là những kiểm soát quan trọng.

## 6. Constant-time comparison không giải quyết toàn bộ vấn đề

Trong xác minh password hash, so sánh dừng tại byte khác đầu tiên có thể làm thời gian phụ thuộc nội dung:

```python
# ANTI-PATTERN nếu dùng để so giá trị xác thực nhạy cảm.
def byte_equal_early_exit(a: bytes, b: bytes) -> bool:
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x != y:
            return False
    return True
```

Nếu phải tự so **derived key** của PBKDF2 hoặc scrypt, nên dùng primitive phù hợp như `hmac.compare_digest()` cho byte đầu ra đã được kiểm tra kiểu/độ dài. Với Argon2id và bcrypt, nên dùng **API verifier của thư viện** (ví dụ `PasswordHasher.verify()` hoặc `bcrypt.checkpw()`), không tự hash lại rồi so chuỗi.

```python
import hmac

def compare_fixed_length_keys(candidate: bytes, stored: bytes) -> bool:
    if len(candidate) != 32 or len(stored) != 32:
        return False
    return hmac.compare_digest(candidate, stored)
```

Một phép so sánh thời gian gần như cố định chủ yếu nhằm giảm rò rỉ **theo nội dung byte**, không biến toàn bộ endpoint thành constant-time. Những điều sau vẫn khác nhau: username có tồn tại, hash cần parse, thuật toán legacy, cost, trạng thái tài khoản và các bước xác thực tiếp theo.

**Không tự khẳng định** kẻ tấn công có thể đọc từng ký tự mật khẩu chỉ vì một hàm so hash dừng sớm: đầu ra KDF được dẫn xuất từ mật khẩu ứng viên, không phải dãy byte tùy ý mà người ngoài luôn kiểm soát được. Ngược lại, vẫn nên dùng primitive so sánh đúng để không tạo rò rỉ trong những giao thức như MAC hoặc token có cách kiểm soát đầu vào khác.

## 7. Thông báo lỗi phải phù hợp với từng giai đoạn xác thực

“Không tiết lộ” không có nghĩa một câu lỗi duy nhất cho cả quá trình. Hệ thống nên có **các trạng thái xác thực rõ ràng**, không cấp quyền truy cập đầy đủ khi chỉ hoàn thành một bước.

```mermaid
flowchart TD
    A["Nhận yêu cầu đăng nhập"] --> B{"Request hợp lệ / qua giới hạn?"}
    B -->|Không| C["Lỗi đầu vào hoặc giới hạn không tiết lộ tài khoản"]
    B -->|Có| D["Tìm record và verify KDF"]
    D -->|Không hợp lệ| E["Lỗi thông tin đăng nhập chung"]
    D -->|Hợp lệ| F{"Có yêu cầu MFA / kiểm tra bổ sung?"}
    F -->|Có| G["Tạo trạng thái auth tạm, chưa cấp full session"]
    G --> H["Xác minh yếu tố bổ sung"]
    H -->|Sai| I["Lỗi MFA trong luồng được phép, giới hạn lượt thử"]
    H -->|Đúng| J["Quyết định cấp phiên / quyền truy cập"]
    F -->|Không| J
```

### Trước khi biết mật khẩu đúng

Hạn chế lộ sự tồn tại tài khoản, trạng thái bị khóa, kiểu đăng nhập bắt buộc và việc đã bật MFA. Có thể hiển thị hướng dẫn chung như “Kiểm tra thông tin hoặc khôi phục tài khoản”, áp dụng cho tất cả người dùng.

### Sau khi mật khẩu đã được xác minh

Tại một số ứng dụng, có thể chuyển sang bước MFA với **trạng thái xác thực tạm thời, giới hạn thời gian và mục đích**. Nhưng đừng phát hành session token có quyền đầy đủ rồi mới hỏi mã MFA; đó là **lỗ hổng bỏ qua chính sách xác thực**, không chỉ vấn đề câu chữ.

### Sau khi xác thực đầy đủ

Ứng dụng có thể cung cấp thông tin cụ thể phù hợp quyền đã được cấp, ví dụ hướng dẫn cập nhật phương thức xác thực hoặc thay mật khẩu. Dù vậy, không hiển thị password hash, salt, pepper, secret key hay kết quả nội bộ của KDF cho người dùng thông thường.

Một phản hồi về tài khoản bị khóa có thể giúp chủ tài khoản thực sự, nhưng **thời điểm và kênh thông báo** cần được thiết kế để không làm thành chức năng dò tài khoản công khai. Với sự cố nhạy cảm, gửi hướng dẫn qua kênh đã được xác minh hoặc quy trình hỗ trợ có kiểm soát có thể phù hợp hơn.

## 8. Quên mật khẩu và khôi phục tài khoản cũng có thể bị dò

Ứng dụng đã sửa màn hình đăng nhập nhưng vẫn có thể lộ tồn tại tài khoản tại endpoint `/forgot-password`:

```text
POST /forgot-password { email: "person@example.test" }

Không có tài khoản  -> "Email chưa đăng ký."
Có tài khoản        -> "Đã gửi đường dẫn reset."
```

Phản hồi phù hợp hơn:

> “Nếu thông tin cung cấp khớp với một tài khoản đủ điều kiện, chúng tôi sẽ gửi hướng dẫn khôi phục qua kênh đã đăng ký.”

Câu này nên được dùng nhất quán **dù tài khoản có tồn tại hay không**. Đồng thời, server chỉ gửi email/SMS thật khi có tài khoản phù hợp và chính sách cho phép; tránh gửi thư đến địa chỉ tùy ý chỉ để “làm giống nhau”.

**Các rủi ro cần xử lý thêm:**

- Thời gian phản hồi khác nhau nếu hệ thống gửi email **đồng bộ** cho tài khoản có thật, nhưng không làm gì với tài khoản không tồn tại. Có thể dùng hàng đợi và thiết kế phản hồi được đo, không cần hứa thời gian tuyệt đối giống nhau.
- Endpoint reset có thể bị dùng để **gửi thư quấy rối** cho người dùng. Cần rate limit, hạn chế gửi trùng và giám sát.
- Token reset phải có **đủ entropy, thời hạn phù hợp, dùng một lần**, gắn với đúng mục đích và không xuất hiện trong log hoặc URL referrer không tin cậy.
- Phản hồi khác nhau ở API “đổi mật khẩu”, “mời tham gia”, “xác nhận email” hay đăng ký cũng có thể làm lộ sự tồn tại tài khoản. Cần đánh giá **trọn vòng đời**, không chỉ một trang.

**Không có biện pháp che giấu hoàn hảo nếu sản phẩm công khai danh sách người dùng hoặc thông báo “email đã được dùng” ở đăng ký.** Khi có yêu cầu chống enumeration, cần thiết kế tổng thể trải nghiệm đăng ký/xác minh/khôi phục phù hợp, chứ không chỉ sửa thông báo ở login.

## 9. Rate limiting, khóa tài khoản và thông báo giới hạn

Thất bại đăng nhập cần đi cùng kiểm soát chống **dò đoán trực tuyến**. Nhưng cơ chế giới hạn cũng có thể tạo tín hiệu không mong muốn nếu chỉ hoạt động đối với username có thật.

| Thiết kế | Rủi ro | Hướng cải thiện |
| --- | --- | --- |
| Sau 5 lần sai với email có thật, trả “Tài khoản đã khóa”; email không tồn tại luôn trả lỗi chung | Lộ tài khoản tồn tại và trạng thái khóa | Phân biệt trong nội bộ, giới hạn và phản hồi công khai không tạo oracle |
| Chỉ rate limit theo IP | Botnet/proxy phân tán dễ tránh giới hạn | Kết hợp nhiều tín hiệu, phát hiện bất thường và quản lý ngân sách |
| Chỉ rate limit theo username có thật | Người ngoài có thể thử để nhận biết tài khoản; dễ gây khóa mục tiêu | Thiết kế theo identifier đã chuẩn hóa và các tín hiệu phía client, không buộc phụ thuộc lookup thành công |
| Tăng cost KDF lên cực cao thay vì rate limit | Máy chủ tự chịu tải lớn và có thể bị DoS | Hiệu chỉnh KDF, giới hạn đồng thời, rate limit, hàng đợi có trần |
| Công khai số lần sai còn lại của một tài khoản trước xác thực | Tiết lộ trạng thái tài khoản | Cảnh báo chung hoặc thông tin riêng chỉ sau xác thực phù hợp |

Về mã HTTP, `429 Too Many Requests` và header `Retry-After` có thể có ích khi ứng dụng giới hạn tốc độ. Nhưng **điều kiện phát 429 không được vô tình phân biệt “có tài khoản” với “không có tài khoản”**. Một chính sách theo client, network hoặc identifier được chuẩn hóa và đo lường có thể giúp giảm rủi ro này. Không hứa rằng mọi request luôn có cùng status: điều cần là status **không phụ thuộc vào bí mật cần giấu**.

Giới hạn đăng nhập phải cân nhắc **khả năng bị người khác cố tình khóa tài khoản của nạn nhân**. Các hình thức giảm lạm dụng có thể gồm backoff, kiểm soát rủi ro theo tín hiệu, xác thực bổ sung và kênh hỗ trợ an toàn; không tự động coi một loạt mật khẩu sai là lý do công khai trạng thái tài khoản.

## 10. KDF mạnh nhưng thông báo lỗi vẫn có thể yếu

Password KDF có vai trò riêng trong chuỗi bảo vệ:

| Thuật toán | Vai trò khi lưu/verify mật khẩu | Điều thông báo lỗi không được tiết lộ |
| --- | --- | --- |
| **Argon2id** | Password hashing memory-hard; cấu hình bộ nhớ `m`, pass `t` và lanes `p` | `m/t/p` lịch sử của tài khoản, chuỗi PHC hỏng, lỗi parse chi tiết |
| **bcrypt** | Password hashing với salt và cost; nhiều triển khai có giới hạn **72 byte** | Prefix/cost và chi tiết lỗi “invalid salt” gắn với một tài khoản |
| **scrypt** | Password KDF có tham số `N/r/p` và chi phí bộ nhớ | Tham số gây lỗi, phân biệt tài khoản legacy theo response |
| **PBKDF2** | KDF lặp HMAC/PRF, số vòng và salt riêng | Số vòng lặp tài khoản, PRF đang dùng, lỗi định dạng record |

Một KDF tốt luôn đi cùng **salt ngẫu nhiên riêng** do CSPRNG/thư viện tạo. Khi xác minh, ứng dụng phải dùng **salt và tham số đã lưu** của bản ghi, không tạo salt mới rồi so hai hash ngẫu nhiên.

**Đặc biệt:** khi record sai định dạng, thư viện có thể phát sinh những ngoại lệ khác nhau như `InvalidHashError` hoặc `VerificationError` ở Argon2id, lỗi invalid salt của bcrypt, hay lỗi giới hạn tài nguyên ở PBKDF2/scrypt. **Không trả nguyên văn exception ra client.** Nội bộ cần phân biệt sai mật khẩu, dữ liệu bị hỏng và lỗi hạ tầng để xử lý an toàn; bên ngoài chỉ tiết lộ loại sự cố đủ cho người dùng.

Không vì muốn giảm khác biệt thời gian mà **bỏ validate chi phí**: kẻ tấn công không được chỉ định `memory_cost`, `iterations` hoặc `dkLen` tùy ý khiến máy chủ cấp phát rất nhiều RAM/CPU. Dữ liệu hash lưu trữ cũng cần được kiểm tra đúng schema và giới hạn trước KDF.

### KDF và mã hóa không giải quyết cùng một vấn đề

Mã hóa AES cho phép người có khóa **giải mã** dữ liệu; password hash nhằm **xác minh** mà không lưu plaintext có thể lấy lại. Không xử lý lỗi đăng nhập bằng cách giải mã mật khẩu người dùng để so chuỗi, và không đưa plaintext hoặc kết quả giải mã vào thông báo lỗi.

Nếu có **pepper** trong thiết kế hash, pepper phải được quản lý như bí mật phía máy chủ; thông báo công khai không được tiết lộ pepper, key ID nhạy cảm, lỗi KMS cụ thể hoặc việc tài khoản gắn với phiên bản secret nào. Khóa cũ/phiên bản pepper lỗi phải được **fail closed** và điều tra, không bỏ qua lớp kiểm tra để người dùng đăng nhập.

## 11. Mẫu xử lý lỗi đăng nhập ở cấp ứng dụng

Đoạn mã sau là **pseudocode theo cú pháp Python** để minh họa cách tách quyết định nội bộ khỏi thông báo công khai. Nó không phải một ứng dụng có thể chạy nguyên xi: `users`, `verifier`, `rate_limits`, `audit` và `auth_flow` đại diện các thành phần hệ thống cần được thiết kế, triển khai và kiểm thử độc lập.

```python
GENERIC_AUTH_ERROR = {
    "code": "AUTHENTICATION_FAILED",
    "message": "Thông tin đăng nhập không hợp lệ.",
}


def login(identifier, candidate_password, request_context):
    # Validation theo schema CÔNG KHAI, giới hạn kích thước request.
    if not valid_request_shape(identifier, candidate_password):
        return public_input_error()  # Không dựa trên account existence.

    normalized = normalize_identifier(identifier)

    # Chính sách rate limit không trở thành oracle tài khoản.
    if rate_limits.blocked(normalized, request_context):
        audit.record("LOGIN_THROTTLED", request_context)
        return public_retry_later()

    try:
        user = users.find(normalized)

        # Dummy record hợp lệ được chuẩn bị trước và giới hạn tải.
        selected_hash = (
            user.password_hash if user is not None
            else auth_config.dummy_password_hash
        )

        password_ok = verifier.verify(selected_hash, candidate_password)

    except InvalidStoredHash:
        # Dữ liệu hỏng: từ chối, ghi sự cố nội bộ không chứa hash.
        audit.record("AUTH_RECORD_INVALID", request_context)
        return public_auth_error(GENERIC_AUTH_ERROR)
    except AuthBackendUnavailable:
        # Không coi backend lỗi là mật khẩu sai hoặc thành công.
        audit.record("AUTH_BACKEND_UNAVAILABLE", request_context)
        return public_service_unavailable()

    # Dummy hash không bao giờ được phép xác thực tài khoản không tồn tại.
    if user is None or not password_ok:
        audit.record("LOGIN_FAILED", request_context)
        return public_auth_error(GENERIC_AUTH_ERROR)

    # Trạng thái account và chính sách truy cập vẫn phải kiểm tra.
    if not auth_policy.may_continue(user, request_context):
        audit.record("LOGIN_NOT_PERMITTED", request_context)
        return public_auth_error(GENERIC_AUTH_ERROR)

    # Tới đây password mới là một yếu tố đã được xác minh.
    if auth_policy.requires_mfa(user, request_context):
        return auth_flow.start_limited_mfa_challenge(user)

    # Chỉ sau khi các kiểm tra xác thực đạt yêu cầu mới cấp phiên.
    return auth_flow.finish_and_issue_session(user, request_context)
```

### Những ranh giới phải được làm rõ khi biến mã giả thành code thật

1. **Không dùng `except Exception: return success`**. Lỗi KDF hoặc dữ liệu hỏng phải được xử lý fail closed và có giám sát.
2. **Chính sách lỗi không phụ thuộc account existence.** `public_auth_error` dùng cùng cấu trúc/status cho nhánh không tồn tại và mật khẩu sai; không tự thêm `reason=user_not_found` ở HTTP.
3. **Dummy hash phải được chuẩn bị và quản lý đúng.** Nó chỉ giảm một số chênh lệch; không thể dùng như bảo đảm timing tuyệt đối, và không được làm hệ thống dễ DoS.
4. **Các bản ghi cũ có thể dùng KDF khác nhau.** `verifier` cần phân luồng theo metadata an toàn, có giới hạn tài nguyên và xử lý tương thích.
5. **MFA là trạng thái chưa hoàn tất.** `start_limited_mfa_challenge` không phải full session; token tạm chỉ có phạm vi, thời hạn và lượt thử phù hợp.
6. **Không log mật khẩu hay hash.** `audit.record` chỉ nhận mã sự kiện, ID tương quan và dữ liệu tối thiểu được phép; nếu cần xác định tài khoản trong log, dùng cơ chế kiểm soát quyền và hạn chế PII.
7. **Nâng cấp hash khi cần** phải sử dụng mật khẩu vừa xác minh hợp lệ với salt mới, cập nhật có điều kiện; điều đó không thay thế MFA hoặc quyết định cấp phiên.

Mẫu trên cố tình trả **lỗi dịch vụ khác với lỗi thông tin xác thực** khi backend không sẵn sàng. Đây là cách tôn trọng khả năng hỗ trợ người dùng và vận hành mà không xác nhận một identifier có tài khoản hay không.

## 12. Nhật ký nội bộ có thể chi tiết nhưng không được chứa bí mật

Để phản hồi công khai ngắn gọn, đội vận hành vẫn cần biết vì sao lỗi xảy ra. Có thể phân loại sự kiện nội bộ:

| Mã sự kiện nội bộ minh họa | Ý nghĩa | Thông tin tối thiểu có thể ghi |
| --- | --- | --- |
| `LOGIN_FAILED` | Thông tin xác thực không hợp lệ | Thời điểm, request ID, nhóm tín hiệu chống lạm dụng |
| `LOGIN_THROTTLED` | Yêu cầu bị giới hạn | Chính sách rate-limit được kích hoạt, mức độ tải |
| `AUTH_RECORD_INVALID` | Password record không parse được hoặc vi phạm schema | ID nội bộ được bảo vệ, loại lỗi, không ghi hash |
| `KDF_RESOURCE_ERROR` | Thiếu RAM/CPU hoặc tham số gây lỗi | Dịch vụ/node, mã lỗi kỹ thuật đã làm sạch |
| `MFA_CHALLENGE_FAILED` | Bước MFA tạm chưa thành công | Challenge ID không mang bí mật, nhóm nguyên nhân |
| `PASSWORD_REHASHED` | Bản ghi được nâng cấp hợp lệ | Từ sơ đồ/cost cũ sang chính sách mới ở mức thông tin vận hành cần thiết |

**Tuyệt đối tránh ghi:** mật khẩu plaintext, mật khẩu ứng viên sai, phần đầu/cuối mật khẩu, session/refresh token, mã OTP, token reset, secret pepper, dữ liệu đầu vào HMAC nhạy cảm và password hash đầy đủ. Dù salt không phải bí mật, cũng không cần đưa toàn bộ record vào log hoặc analytics để giải thích một lỗi đăng nhập.

Một số hệ thống cần nhận diện hoạt động đáng ngờ theo identifier. Có thể cân nhắc **ID nội bộ hạn chế quyền** hoặc cơ chế ẩn danh/pseudonym có khóa với thời hạn lưu thích hợp, thay vì ghi tràn lan email/điện thoại vào log. Việc log có IP, thiết bị hoặc định danh cá nhân phải tuân theo chính sách bảo vệ dữ liệu và quyền truy cập nội bộ.

**Đừng để các công cụ giám sát tự hiển thị nguyên văn exception** bao gồm tên bảng, truy vấn hoặc đường dẫn cấu hình trong frontend. Hệ thống thông báo nên dùng **request ID** và tài liệu hỗ trợ nội bộ; nhân viên hỗ trợ không cần đọc mật khẩu để xử lý sự cố.

## 13. Kiểm thử chống rò thông tin: không chỉ so nội dung thông báo

Một bài kiểm thử cần có **ma trận trường hợp** dùng dữ liệu giả được tạo trong môi trường kiểm thử:

| Trường hợp | Kỳ vọng phản hồi công khai | Điều cần kiểm chứng thêm |
| --- | --- | --- |
| Identifier không tồn tại + mật khẩu bất kỳ | Lỗi đăng nhập chung | Status, body, header, redirect và timing |
| Identifier có thật + mật khẩu sai | **Cùng lớp phản hồi** với trường hợp trên | Không lộ `WRONG_PASSWORD`, số lượt sai hoặc hash type |
| Identifier có thật nhưng bị vô hiệu hóa | Không lộ trạng thái trước khi đủ xác thực | Không tạo route đặc biệt để tra cứu người dùng |
| Identifier có thật + mật khẩu đúng + MFA bật | Chuyển đến MFA an toàn | Chỉ có trạng thái tạm; không cấp full session |
| Identifier có thật + mật khẩu sai + MFA bật | Lỗi đăng nhập chung | Không báo “Cần nhập OTP” trước khi verify đúng |
| Hash dữ liệu hỏng | Từ chối an toàn, không lộ lỗi nội bộ | Log kỹ thuật an toàn; không fallback thuật toán yếu |
| Database/KMS không khả dụng | Lỗi dịch vụ thích hợp | Không mặc định thành công; không lộ host/secret |
| Quá ngưỡng rate limit | Phản hồi hạn chế nhất quán theo chính sách | Không tạo khác biệt chỉ vì username có thật |
| Quên mật khẩu với email không tồn tại | Thông điệp khôi phục trung tính | Không lộ khác biệt body, thời gian, redirect |
| Quên mật khẩu với email có thật | **Cùng thông điệp công khai** | Gửi mail an toàn, rate limit và token reset đúng |

### Những phép kiểm tra nên thực hiện

- **Snapshot HTTP:** đối chiếu status, các trường JSON, header, cookie, body length, redirect và lỗi hiển thị ở UI giữa các trường hợp cần che giấu.
- **Kiểm thử thời gian có kiểm soát:** đo **phân phối** latency (median, p95/p99) cho nhóm identifier tồn tại/không tồn tại, có xét tải, cache, loại KDF và mạng. Không suy từ một request rằng hệ thống đã “constant-time”.
- **Kiểm thử ngôn ngữ và thiết bị:** bản dịch tiếng Việt/Anh, màn hình di động, form cũ, API web và app mobile phải cùng nguyên tắc; không để thông báo cũ tồn tại ở một client.
- **Kiểm thử lỗi và DoS:** password record lỗi, KDF quá tải, broker gửi mail không sẵn sàng và tốc độ yêu cầu cao không được gây bypass hoặc làm lộ secret.
- **Kiểm thử state machine:** mật khẩu đúng nhưng MFA chưa hoàn tất không được tạo full session; khi reset có token hết hạn hoặc đã dùng, không được cấp quyền.
- **Kiểm thử log:** xác minh không xuất hiện plaintext, hash, OTP, refresh token và chi tiết exception nhạy cảm trong tracing/analytics.

Khác biệt thời gian có thể do nhiều nguồn; một thử nghiệm không phát hiện chênh lệch **không chứng minh không có kênh kề**. Ngược lại, một chênh lệch thống kê chưa đủ để kết luận khai thác thực tế nếu chưa xét khả năng đo của đối tượng tấn công và các kiểm soát chống lạm dụng.

## 14. Trải nghiệm người dùng: bảo mật mà không gây bối rối

Một thông báo chung không nên trở thành “Có lỗi” vô nghĩa. Người dùng hợp lệ cần biết **bước tiếp theo** mà không được xác nhận sự tồn tại tài khoản trước khi thích hợp.

**Gợi ý giao diện:**

- Một câu chính ngắn gọn: **“Thông tin đăng nhập không hợp lệ.”**
- Một câu hướng dẫn bổ sung nếu cần: **“Hãy kiểm tra thông tin hoặc sử dụng khôi phục tài khoản.”**
- Liên kết “Quên mật khẩu?” **luôn hiển thị**, không dựa vào kết quả lookup.
- Trường nhập giữ lại **identifier** nếu phù hợp trải nghiệm và riêng tư thiết bị; không hiển thị hoặc ghi log mật khẩu.
- Vùng lỗi có liên kết ngữ nghĩa với form và hỗ trợ trình đọc màn hình; không chỉ dùng màu đỏ để báo lỗi.
- Hỗ trợ phương thức xác thực được phép (ví dụ passkey) theo cách không trở thành phép dò tài khoản chưa đăng nhập.

### Tránh mâu thuẫn giữa client và server

Trên frontend có thể kiểm tra **định dạng công khai** như email thiếu ký tự `@` hay request vượt giới hạn kích thước; đây không phải thông tin bí mật của một tài khoản. Nhưng không nên dùng API kiểm tra `exists(email)` để hiển thị “Email có đăng ký, tiếp tục nhập mật khẩu” nếu mục tiêu là chống enumeration.

Nếu có yêu cầu chuyển người dùng sang một nhà cung cấp đăng nhập cụ thể (SSO), cần thiết kế trải nghiệm **discovery** và chính sách tiết lộ theo bối cảnh tổ chức. Không mặc định “đăng nhập bằng email X” phải công khai toàn bộ nhà cung cấp và trạng thái tài khoản khi chưa xác thực; đôi khi một số thông tin này vốn đã được công bố, nhưng đó là quyết định sản phẩm và bảo mật có chủ đích.

## 15. Tình huống thực hành: API đã đổi câu lỗi nhưng vẫn lộ tài khoản

**Bối cảnh:** một dịch vụ chuyển cả hai trường hợp “Không tồn tại email” và “Sai mật khẩu” sang chung thông báo `"Thông tin đăng nhập không hợp lệ"`. Đội phát triển kết luận đã chống được account enumeration. Nhóm kiểm thử quan sát:

```text
Người dùng không tồn tại:
  HTTP 404, body {code: "AUTHENTICATION_FAILED"}, 12 ms

Người dùng tồn tại, mật khẩu sai:
  HTTP 401, body {code: "AUTHENTICATION_FAILED"}, 190 ms

Người dùng có thật, mật khẩu sai và đã bật MFA:
  HTTP 401, thêm header X-MFA-Enabled: true
```

Các con số `12 ms` và `190 ms` là **minh họa**, không phải số đo có thể áp cho mọi hệ thống.

**Bài toán 1: Câu chữ đã giống nhau, còn kênh nào tiết lộ?** Mã HTTP `404` so với `401`, thời gian khác nhau do bỏ qua KDF và header `X-MFA-Enabled` đều có thể mang thông tin.

**Bài toán 2: Chỉ đổi status thành `401` có đủ không?** Không. Cần loại bỏ header lộ trạng thái, bảo đảm body/cookie/redirect không phân nhánh theo tài khoản và đánh giá timing, đặc biệt nếu username không tồn tại bỏ qua KDF.

**Bài toán 3: Có nên chạy Argon2id ở cost tối đa với mọi username ngẫu nhiên để che timing?** Không tự động. Dummy verification có thể giảm chênh lệch nhưng cần rate limit, giới hạn concurrent KDF và đo tài nguyên; nếu không kẻ tấn công sẽ biến giải pháp chống rò thành **DoS**.

**Bài toán 4: Nếu người dùng nhập đúng mật khẩu nhưng MFA thất bại, có thể trả chi tiết gì?** Sau khi tạo một trạng thái xác thực **tạm thời, ràng buộc mục đích và thời gian**, có thể báo lỗi mã MFA theo chính sách. Tuy nhiên, không được cấp session đầy đủ trước khi hoàn thành yêu cầu xác thực, không làm lộ secret hoặc trạng thái tài khoản cho người ngoài.

### Hướng sửa

1. Định nghĩa **hợp đồng phản hồi** chung cho thất bại thông tin xác thực chưa đủ quyền: status, code, body và các header không account-dependent.
2. Tách **mã lỗi nội bộ** khỏi mã phản hồi công khai; loại bỏ header và dữ liệu debug gắn trạng thái tài khoản.
3. Thiết kế lookup/verifier và đánh giá dummy KDF nếu cần; kết hợp **rate limit** và trần số phép KDF đồng thời.
4. Kiểm tra toàn bộ các nhánh locked, disabled, legacy-hash, KMS lỗi, password-reset, MFA và SSO discovery.
5. Dùng test tự động kiểm tra response, đối chiếu timing trên dữ liệu giả và kiểm tra log không chứa bí mật.

Kết quả mong muốn là **không thể phân biệt đáng tin cậy các trường hợp cần được che giấu chỉ từ phản hồi công khai**, trong giới hạn mô hình đe dọa đã đánh giá. Không nên tuyên bố “không thể enumerate ở mọi điều kiện” nếu chưa xét các điểm lộ khác ngoài login.

## 16. Những ngộ nhận thường gặp

**“Hai câu lỗi giống nhau là đã chống được account enumeration.”** Không. Status, header, redirect, body length, timing, các yêu cầu phụ và endpoint reset vẫn có thể khác.

**“Mọi request lỗi đều phải trả 200 với cùng thông điệp.”** Không. Lỗi định dạng công khai, rate limit hoặc hạ tầng có thể cần semantics khác. Điều quan trọng là **không phân biệt dựa trên thông tin tài khoản nhạy cảm khi chưa được phép**.

**“Constant-time comparison làm toàn bộ đăng nhập constant-time.”** Không. Nó chủ yếu giảm rò rỉ **theo nội dung byte khi so sánh**, không kiểm soát lookup, cost KDF, MFA hoặc đường truyền.

**“Chạy dummy hash luôn là cách tốt nhất.”** Không nhất thiết. Nếu không giới hạn tài nguyên, nó có thể tạo điểm DoS. Một số thiết kế có thể chọn biện pháp khác tùy mức độ rủi ro.

**“Hash mạnh như Argon2id sẽ ngăn mọi loại dò tài khoản.”** Sai. Password KDF bảo vệ chống thử hash ngoại tuyến; endpoint có thể vẫn lộ username qua response.

**“Cứ ghi nguyên exception ra log và gửi mã lỗi nội bộ cho frontend để dễ debug.”** Không an toàn. Frontend không cần biết thuật toán hash hay trạng thái mật khẩu; log phải giới hạn PII và dữ liệu xác thực.

**“Chỉ cần ẩn nút Quên mật khẩu khi email không tồn tại.”** Ngược lại, điều đó có thể tiết lộ sự tồn tại tài khoản. Liên kết trợ giúp nên hiển thị nhất quán và workflow reset phải tránh tiết lộ tương tự.

**“Khi mật khẩu đúng, có thể báo mọi thông tin về tài khoản.”** Chưa chắc. MFA và chính sách rủi ro có thể chưa hoàn thành; mật khẩu có thể đã bị đánh cắp.

**“Thông báo lỗi chung khiến bộ phận vận hành không thể tìm nguyên nhân.”** Không đúng. Mã sự kiện, request ID và log nội bộ được phân quyền vẫn có thể cung cấp thông tin phục vụ điều tra mà không đưa bí mật ra ngoài.

## 17. Checklist và câu hỏi tự kiểm tra

### Checklist thiết kế và kiểm thử

- [ ] Những trường hợp **username không tồn tại, mật khẩu sai, tài khoản bị khóa/chưa đủ điều kiện** đã được đánh giá về tiết lộ thông tin công khai?
- [ ] Phản hồi có **status, body, header, redirect, cookie và mã lỗi** nhất quán trong các trường hợp cần che giấu?
- [ ] Có kiểm tra timing account enumeration và giới hạn của kỹ thuật dummy hash, nếu sử dụng?
- [ ] Có rate limiting, phát hiện lạm dụng, giới hạn KDF chạy đồng thời, biện pháp chống DoS?
- [ ] Có sử dụng verifier chuyên dụng với **salt/chi phí đã lưu**, không log plaintext/hash và không tiết lộ lỗi KDF?
- [ ] Các lỗi hash hỏng, KMS/pepper, database và kiểm tra MFA đều **fail closed**, không mở đường cấp phiên?
- [ ] Luồng khôi phục mật khẩu có thông báo trung tính và **reset token một lần, có thời hạn, chống lạm dụng**?
- [ ] Giao diện luôn cung cấp liên kết hỗ trợ/khôi phục phù hợp mà không cần xác nhận trước username tồn tại?
- [ ] Mã lỗi nội bộ chỉ nằm trong log phân quyền; có request ID và chính sách lưu dữ liệu an toàn?
- [ ] Có kiểm thử web/mobile, ngôn ngữ, API legacy, SSO, MFA, rate limit, lỗi hạ tầng và đo timing trên dữ liệu giả?
- [ ] Đã xác định những thông tin thật sự **công khai có chủ đích** của sản phẩm để không tuyên bố chống enumeration vượt phạm vi?

### Câu hỏi tự kiểm tra

1. Vì sao “Email không tồn tại” khác “Sai mật khẩu” có thể biến login thành công cụ dò tài khoản?
2. Nếu cùng nội dung lỗi nhưng một nhánh trả `404` và nhánh khác trả `401`, có còn rò thông tin không?
3. Khi username không tồn tại và server bỏ qua password KDF, thời gian có thể tiết lộ gì? Dummy hash giúp và gây rủi ro nào?
4. `hmac.compare_digest()` cải thiện khía cạnh nào, và tại sao không bảo đảm toàn bộ login HTTP constant-time?
5. Lỗi `Argon2 InvalidHashError` hay `bcrypt invalid salt` nên được xử lý khác nhau thế nào giữa **log nội bộ** và **phản hồi công khai**?
6. Có phải mọi lỗi phải trả cùng status không? Trường hợp nào có thể dùng `429` hoặc `503` mà vẫn giảm rò tài khoản?
7. Vì sao không nên công khai “Tài khoản này đã bật MFA” trước khi kiểm chứng các yếu tố cần thiết?
8. Khi người dùng nhập đúng mật khẩu nhưng chưa qua MFA, hệ thống có được cấp full session không?
9. Endpoint quên mật khẩu có thể làm lộ tài khoản dù login đã sửa bằng những cách nào?
10. Vì sao việc tăng cost Argon2id không thay thế rate limiting và còn có thể làm DoS nghiêm trọng hơn?
11. Những thông tin nào nên có trong log để điều tra mà không ghi plaintext, hash hay token?

**Ghi nhớ:** thông báo lỗi đăng nhập an toàn phải **tách sự thật nội bộ khỏi thông tin công khai**. Trước khi xác thực đủ quyền, đừng xác nhận một identifier tồn tại hay tiết lộ trạng thái mật khẩu/MFA qua câu chữ, mã HTTP, header, thời gian hoặc endpoint liên quan. Hãy kết hợp **phản hồi trung tính**, xác minh password KDF đúng với salt/chi phí đã lưu, kiểm soát dò đoán trực tuyến, giới hạn tài nguyên, MFA/passkey, quy trình reset và log an toàn. Mục tiêu là giảm khả năng khai thác thông tin qua phản hồi, đồng thời vẫn giúp người dùng hợp lệ khôi phục truy cập bằng **kênh được xác minh phù hợp**.
