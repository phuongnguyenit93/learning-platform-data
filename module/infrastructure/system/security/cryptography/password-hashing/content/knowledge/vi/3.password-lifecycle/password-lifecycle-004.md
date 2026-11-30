# Hành vi đổi mật khẩu

> **Chương:** Vòng đời mật khẩu
>
> **Học phần:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; sử dụng Argon2id, bcrypt, scrypt, PBKDF2, salt, tham số chi phí, cơ chế nâng cấp hash và các biện pháp bảo vệ luồng đăng nhập.

## 1. Đổi mật khẩu là một thao tác bảo mật nhạy cảm

**Đổi mật khẩu (password change)** là thao tác người dùng đã đăng nhập chủ động thay thế mật khẩu hiện tại bằng mật khẩu mới. Kết quả mong muốn không chỉ là cột `password_hash` thay đổi. Hệ thống cần bảo đảm **người yêu cầu có quyền thực hiện thao tác**, **mật khẩu mới đáp ứng chính sách**, **hash mới được tạo đúng cách**, **các phiên cũ được xử lý**, và **người dùng nhận được xác nhận**.

Ví dụ: Lan phát hiện mình đã dùng cùng một mật khẩu trên nhiều website. Lan mở **Cài đặt → Bảo mật → Đổi mật khẩu**, xác thực lại bằng mật khẩu hiện tại, nhập mật khẩu mới, xác nhận và lưu. Khi thao tác thành công, tài khoản của Lan phải xác minh được mật khẩu mới và không chấp nhận mật khẩu cũ. Những phiên đăng nhập đã mở trên thiết bị khác cần được xử lý theo chính sách bảo vệ tài khoản.

Trong chương **Vòng đời mật khẩu**, thao tác đổi mật khẩu kết nối các công đoạn:

`Mật khẩu hiện tại → Xác minh quyền đổi → Chấp nhận mật khẩu mới → Tạo hash mới → Cập nhật an toàn → Xử lý phiên → Thông báo`.

**Phân biệt thuật ngữ:** đổi mật khẩu thường yêu cầu người dùng biết mật khẩu hiện tại; **đặt lại mật khẩu (password reset)** là luồng khôi phục khi họ quên mật khẩu hoặc không thể xác thực bằng mật khẩu cũ. Hai luồng có bước tạo hash mới tương tự, nhưng cách chứng minh quyền kiểm soát tài khoản khác nhau.

## 2. Khi nào người dùng cần đổi mật khẩu?

Không nên coi việc đổi mật khẩu định kỳ theo lịch cứng là giải pháp bảo vệ mặc định. Việc ép người dùng thay đổi liên tục dù không có dấu hiệu rủi ro có thể khiến họ chọn mật khẩu dễ đoán hoặc chỉ sửa một ký tự cuối. Thay vào đó, hệ thống nên hỗ trợ đổi mật khẩu bất cứ lúc nào và yêu cầu đổi khi có căn cứ bảo mật phù hợp.

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Người dùng chủ động nâng cao bảo mật | Có thể đổi trong phần cài đặt tài khoản sau khi xác thực lại phù hợp. |
| Có bằng chứng hoặc nghi ngờ mật khẩu bị lộ | Đổi sớm, kiểm tra phiên đang hoạt động, thu hồi phiên có rủi ro và cân nhắc MFA. |
| Tài khoản bị xâm nhập | Vô hiệu hóa truy cập đáng ngờ, yêu cầu thiết lập mật khẩu mới qua quy trình an toàn, rà soát sự cố và phiên cũ. |
| Người dùng quên mật khẩu hiện tại | Dùng quy trình **reset**; không tạo ngoại lệ bỏ qua xác minh trong luồng đổi thông thường. |
| Hệ thống nâng tham số Argon2id hoặc chuyển từ bcrypt/PBKDF2 | Thường **rehash khi đăng nhập thành công**, không nhất thiết bắt người dùng tự đổi mật khẩu. |

Thay đổi cấu hình thuật toán hashing và thay đổi chính mật khẩu là hai sự kiện riêng. **Rehash** có thể diễn ra mà mật khẩu người dùng không thay đổi; **đổi mật khẩu** cần tạo hash của một bí mật mới và xử lý tác động lên phiên.

## 3. Các đe dọa cần tính đến

Một chức năng đổi mật khẩu có thể bị lạm dụng ngay cả khi thuật toán password hashing rất mạnh:

- **Chiếm phiên (session hijacking):** kẻ tấn công có cookie đăng nhập hợp lệ có thể thử đổi mật khẩu để chiếm quyền lâu dài. Một phiên còn hiệu lực chưa luôn đủ để cho phép thay đổi.
- **CSRF:** nếu endpoint chỉ dựa vào cookie trình duyệt, website độc hại có thể kích hoạt request từ phiên nạn nhân. Cần chống CSRF phía server.
- **Dò đoán mật khẩu hiện tại:** endpoint đổi mật khẩu trở thành nơi thử mật khẩu nếu không có giới hạn tốc độ.
- **Mật khẩu mới yếu hoặc dùng lại:** chuyển `MatKhauCu#1` thành `MatKhauCu#2` thường không cải thiện nhiều về an toàn.
- **Cập nhật tranh chấp:** đăng nhập đang nâng cấp hash hoặc hai yêu cầu đổi mật khẩu cùng lúc có thể ghi đè lẫn nhau.
- **Phiên cũ vẫn hợp lệ:** kẻ tấn công giữ session hoặc refresh token bị đánh cắp vẫn truy cập được dù mật khẩu đăng nhập đã đổi.
- **Rò rỉ bí mật:** request body, log, exception, telemetry, URL hoặc sự kiện phân tích có thể vô tình giữ mật khẩu gốc.

Vì vậy, thiết kế phải kết hợp **xác thực lại, bảo vệ yêu cầu, password hashing, tính nhất quán dữ liệu và quản lý phiên**.

## 4. Luồng đổi mật khẩu từ phía người dùng

Giao diện thường có ba trường: **Mật khẩu hiện tại**, **Mật khẩu mới**, **Nhập lại mật khẩu mới**. Trường xác nhận tránh gõ nhầm ở phía giao diện; server vẫn phải kiểm tra toàn bộ điều kiện. Trình quản lý mật khẩu cần được phép tạo, dán và tự điền mật khẩu dài; không nên vô hiệu hóa paste.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Trình duyệt
    participant API as Dịch vụ xác thực
    participant DB as Cơ sở dữ liệu
    participant S as Quản lý phiên
    U->>UI: Nhập mật khẩu hiện tại và mật khẩu mới
    UI->>API: POST qua HTTPS kèm bảo vệ CSRF
    API->>API: Kiểm tra session và xác thực lại
    API->>DB: Đọc hash hiện tại và version
    DB-->>API: Hash + version
    API->>API: Verify mật khẩu hiện tại, kiểm tra mật khẩu mới
    alt Không hợp lệ
        API-->>UI: Báo lỗi phù hợp, áp dụng giới hạn thử
    else Hợp lệ
        API->>API: Hash mật khẩu mới với salt mới
        API->>DB: Cập nhật có điều kiện và tăng version
        alt Tranh chấp cập nhật
            DB-->>API: 0 dòng được cập nhật
            API-->>UI: Yêu cầu xác minh lại
        else Cập nhật thành công
            API->>S: Thu hồi hoặc làm mới phiên
            API-->>UI: Xác nhận đổi thành công
            API-->>U: Thông báo bảo mật
        end
    end
~~~

Các bước phía server:

1. **Xác định đúng tài khoản bằng session:** không tin `userId` do client gửi làm nguồn quyết định tài khoản cần đổi; kiểm tra session còn hợp lệ và không bị thu hồi.
2. **Bảo vệ request:** HTTPS, chống CSRF nếu dùng cookie, giới hạn tốc độ, kích thước input và số phép hash chạy đồng thời.
3. **Xác thực lại:** kiểm tra mật khẩu hiện tại hoặc cơ chế reauthentication được chấp nhận; yêu cầu MFA/step-up khi phù hợp mức rủi ro.
4. **Kiểm tra mật khẩu mới:** áp dụng độ dài, chính sách mật khẩu yếu/đã lộ, xác nhận nhập lại, không trùng mật khẩu hiện tại.
5. **Tạo hash mới:** thuật toán chuyên dụng với salt ngẫu nhiên mới và tham số chi phí hiện hành; lưu chuỗi hash đầy đủ.
6. **Cập nhật có điều kiện:** chỉ thay mật khẩu nếu hash/phiên bản đọc lúc xác minh vẫn là phiên bản hiện hành.
7. **Xử lý phiên và thông báo:** vô hiệu hóa hoặc luân chuyển các phiên theo chính sách, thông báo qua kênh đã xác minh và hiển thị kết quả rõ ràng.

Không gửi mật khẩu mới qua email/SMS; thông báo chỉ nên nói thông tin xác thực đã thay đổi, thời điểm thay đổi và cách báo cáo nếu đây không phải hành động của chủ tài khoản.

## 5. Xác minh mật khẩu hiện tại và xác thực lại

Hệ thống không so sánh mật khẩu người dùng nhập với plaintext lưu trong DB, cũng không “giải mã” hash. Dịch vụ lấy **hash đang lưu** rồi dùng hàm `verify` của thư viện tương ứng. Ví dụ với Python và thư viện `argon2-cffi`:

~~~bash
pip install argon2-cffi
~~~

~~~python
from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

# Ví dụ Argon2id: memory_cost là KiB, tương ứng 64 MiB RAM.
# Tham số sản xuất cần được benchmark trên hạ tầng thật.
hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def is_correct_password(password: str, stored_hash: str) -> bool:
    try:
        return hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def hash_new_password(new_password: str) -> str:
    # Thư viện tự sinh salt mới cho mỗi lần gọi.
    return hasher.hash(new_password)
~~~

`verify` sử dụng salt và thông số chi phí mã hóa trong `stored_hash`; tạo salt mới khi xác minh sẽ làm kết quả kiểm tra sai. Nếu hệ thống có hash cũ theo bcrypt, scrypt hoặc PBKDF2, lớp xác minh cần chọn đúng verifier dựa trên định dạng được lưu, thay vì đoán thuật toán theo độ dài chuỗi. Mật khẩu mới nên dùng thuật toán được phê duyệt theo chính sách hiện hành; **Argon2id** phù hợp với nhiều hệ thống mới nhờ khả năng dùng nhiều bộ nhớ để tăng chi phí dò đoán ngoại tuyến. bcrypt cần chú ý giới hạn đầu vào **72 byte** ở nhiều thư viện; scrypt và PBKDF2 có những yêu cầu chi phí/tương thích riêng.

### Recent authentication và MFA

Session có thể đã được cấp từ nhiều ngày trước. Vì đổi mật khẩu là thao tác nhạy cảm, ứng dụng có thể yêu cầu nhập lại mật khẩu, hoàn thành yếu tố xác thực bổ sung hoặc thực hiện reauthentication theo rủi ro. Nếu có một “vé” cho phép thay đổi thông tin bảo mật sau khi xác thực lại, vé đó cần **thời hạn ngắn, gắn với tài khoản/session và mục đích sử dụng**, chống phát lại.

Số lần nhập sai mật khẩu hiện tại cần được kiểm soát theo tài khoản và tín hiệu nguồn request; tránh khóa vĩnh viễn khiến kẻ xấu gây từ chối dịch vụ. Ghi nhận số lần thất bại và loại sự kiện, **không log giá trị mật khẩu**.

## 6. Tiếp nhận mật khẩu mới đúng cách

Chính sách mật khẩu nên hướng tới khả năng chống đoán thay vì ép các quy tắc tổ hợp khó nhớ. Khuyến khích mật khẩu dài, passphrase và trình quản lý mật khẩu; kiểm tra mật khẩu phổ biến hoặc đã lộ khi có nguồn đáng tin cậy. Không ép đổi định kỳ vô lý.

| Kiểm tra | Nên làm | Tránh |
| --- | --- | --- |
| Độ dài | Mức tối thiểu theo chính sách, giới hạn trên đủ rộng nhưng an toàn tài nguyên. | Cắt mật khẩu âm thầm khi quá dài. |
| Ký tự | Cho phép khoảng trắng, Unicode và passphrase khi thư viện hỗ trợ. | Tự ý `trim`, đổi hoa/thường hoặc chuẩn hóa thiếu nhất quán. |
| Không dùng lại | Từ chối mật khẩu mới trùng mật khẩu hiện tại; xử lý password history khi có chính sách. | Hash mật khẩu mới rồi so sánh chuỗi với hash cũ (salt làm các chuỗi khác nhau). |
| Chất lượng | Từ chối mật khẩu quá phổ biến/đã lộ; giải thích đủ rõ để chọn lại. | Chỉ dựa vào quy tắc có chữ hoa, số và ký tự đặc biệt. |
| Xác nhận | Hỗ trợ nhập lại và nút hiện/ẩn mật khẩu. | Coi validation trên client là đủ. |
| Truyền nhận | HTTPS, body request, hạn chế log/telemetry. | Đưa mật khẩu vào URL/query string/analytics. |

### Salt mới là bắt buộc cho hash mới

Salt là chuỗi byte ngẫu nhiên, thường được thư viện tạo tự động và lưu trong chuỗi hash cùng tên thuật toán và tham số. Salt **không cần bí mật**, nhưng phải riêng cho mỗi hash mới. Cùng một mật khẩu nếu được hash hai lần với salt khác nhau sẽ tạo chuỗi hash khác nhau. Không tái sử dụng salt cũ hoặc dùng email, username làm salt cố định.

Salt và work factor có hai vai trò riêng: salt hạn chế tính sẵn và dùng lại kết quả giữa bản ghi, còn phép hashing tốn CPU/RAM làm mỗi lần thử mật khẩu của kẻ tấn công đắt hơn. Salt không thể biến một mật khẩu quá yếu thành mật khẩu mạnh.

### Có cần lưu lịch sử mật khẩu?

Nếu chính sách yêu cầu không dùng lại một số mật khẩu trước đây, **không lưu plaintext** hoặc tạo một hash nhanh như SHA-256 để tra cứu. Có thể giữ số lượng giới hạn những hash mật khẩu cũ và gọi đúng verifier để kiểm tra mật khẩu ứng viên. Cách này tiêu tốn tài nguyên và làm tăng số hash nhạy cảm phải bảo vệ khi DB bị lộ; cần thời hạn lưu, quyền truy cập và giới hạn số bản ghi rõ ràng. Mật khẩu mới trùng mật khẩu hiện tại có thể được so sánh với mật khẩu hiện tại đã được người dùng cung cấp sau khi xác minh thành công.

## 7. Cập nhật mật khẩu phải chống ghi đè

Giả sử cả hai request cùng đọc `password_hash = H0`:

- Request A đổi mật khẩu từ `P0` thành `P1`, muốn lưu `H1 = hash(P1)`.
- Request B đăng nhập bằng `P0` và đang nâng cấp tham số hash cũ, muốn ghi `H0_new = rehash(P0)`.

Nếu A ghi `H1` rồi B ghi vô điều kiện `H0_new`, **mật khẩu mới bị mất và mật khẩu cũ có hiệu lực trở lại**. Vì vậy cả luồng đổi mật khẩu và rehash khi đăng nhập cần cập nhật có điều kiện hoặc một cơ chế khóa/phiên bản tương đương.

Ví dụ SQL với cột `credential_version`:

~~~sql
UPDATE users
SET password_hash = :new_argon2id_hash,
    credential_version = credential_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE id = :authenticated_user_id
  AND credential_version = :version_read_before_verify
  AND password_hash = :hash_read_before_verify;
~~~

Chỉ thông báo thành công khi số dòng được cập nhật là **1**. Nếu **0**, dữ liệu có thể đã được một request khác thay đổi; không ghi đè, không tự động giả định thành công, yêu cầu xác minh lại khi phù hợp.

**Phân biệt thay đổi mật khẩu và rehash:** nếu `credential_version` được dùng để thu hồi phiên khi mật khẩu đổi, quá trình rehash cho **cùng mật khẩu** không nên tự động khiến mọi session bị hủy. Có thể cập nhật rehash bằng điều kiện hash cũ mà không tăng version của thông tin xác thực, hoặc dùng version riêng cho thay đổi mật khẩu và version kỹ thuật của hash.

Sau khi đổi từ `P0` sang `P1`, ba bất biến cần giữ là:

~~~text
verify(P0, H0) == true        # Mật khẩu cũ hợp lệ trước khi đổi
verify(P1, H1) == true        # Mật khẩu mới hợp lệ sau khi đổi
verify(P0, H1) == false       # Mật khẩu cũ không còn được chấp nhận
~~~

Hash mới phải dùng salt mới, thuật toán/cost phù hợp chính sách và được lưu sau khi quyền thay đổi đã được kiểm tra.

## 8. Xử lý phiên và thông báo sau khi đổi

Đổi mật khẩu chỉ thay cách xác minh ở **những lần đăng nhập tiếp theo**. Cookie phiên hay refresh token cũ có thể vẫn có hiệu lực nếu không được thu hồi.

| Chính sách | Cách thực hiện | Đánh đổi |
| --- | --- | --- |
| **Thu hồi mọi phiên, kể cả phiên hiện tại** | Tăng version thông tin xác thực, từ chối session/token mang version cũ, thu hồi refresh token; yêu cầu đăng nhập lại. | Dễ kiểm chứng, có lợi khi nghi ngờ xâm nhập; gián đoạn phiên hiện tại. |
| **Giữ phiên vừa xác thực lại, thu hồi phiên khác** | Làm mới/luân chuyển phiên hiện tại sang version mới, thu hồi các phiên khác. | Trải nghiệm mượt hơn nhưng cần quản lý tính nhất quán DB/session/token chặt chẽ. |

Với hệ thống cần triển khai đơn giản, **thu hồi mọi phiên và yêu cầu đăng nhập lại** là lựa chọn dễ kiểm tra. Với JWT tự chứa, chỉ cập nhật hash trong DB không tự vô hiệu hóa token đã phát hành. Cần cơ chế kiểm tra version/tình trạng phiên ở backend, danh sách thu hồi hoặc giải pháp có thời hạn token và refresh token phù hợp.

Sau khi cập nhật thành công:

- Trả trạng thái chính xác và hướng dẫn người dùng đăng nhập bằng mật khẩu mới nếu phiên đã bị thu hồi.
- Gửi thông báo đến email/kênh **đã xác minh**, chỉ mô tả thay đổi, thời điểm và cách báo cáo khi không nhận ra. Không gửi mật khẩu hay hash.
- Ghi sự kiện audit như `password_changed`, `sessions_revoked`, `reauth_failed` với ID, timestamp, kết quả; loại mật khẩu, token, hash và mã khôi phục khỏi log.
- Phát thông báo sau khi commit qua hàng đợi/outbox nếu cần. Lỗi gửi email không được làm DB quay về mật khẩu cũ.

## 9. Đổi mật khẩu và đặt lại mật khẩu khác nhau thế nào?

| Nội dung | Đổi mật khẩu | Đặt lại mật khẩu |
| --- | --- | --- |
| Ban đầu | Thường đã đăng nhập. | Có thể chưa đăng nhập hoặc quên mật khẩu. |
| Chứng minh quyền kiểm soát | Session + xác thực lại, thường bằng mật khẩu hiện tại và có thể MFA. | Token khôi phục một lần hoặc cơ chế recovery được thiết kế an toàn. |
| Rủi ro chính | Chiếm session, CSRF, đoán mật khẩu hiện tại. | Lộ/tái sử dụng token, account enumeration, chiếm kênh khôi phục. |
| Tạo mật khẩu mới | Hash với salt mới, cập nhật có điều kiện. | Tương tự, nhưng chỉ sau khi quyền reset được xác minh hợp lệ. |
| Sau thành công | Quản lý session và thông báo. | Vô hiệu hóa token reset, quản lý session và thông báo. |

Liên kết reset cần token ngẫu nhiên khó đoán, thời hạn ngắn, chỉ dùng một lần, lưu dạng an toàn (chẳng hạn chỉ lưu hash token trên server), giới hạn thử và gắn đúng tài khoản. Endpoint yêu cầu reset nên có phản hồi chung dù email/tài khoản không tồn tại. Không dùng luồng “quên mật khẩu” làm đường tắt đổi mật khẩu mà không kiểm tra quyền kiểm soát tài khoản.

## 10. Phác thảo triển khai API đổi mật khẩu

Ví dụ sau là **pseudocode** cho endpoint `POST /account/password` sử dụng session cookie. Các hàm chỉ thể hiện trách nhiệm của thành phần được triển khai bằng thư viện đáng tin cậy.

~~~text
changePassword(request):
    requireHTTPS(request)
    actor = requireAuthenticatedSession(request)
    checkCsrf(request)
    rateLimitPasswordChange(actor.id, request.riskSignals)
    requireRecentReauthenticationOrStepUp(actor, request)
    validateRequestSize(request)

    oldPassword = request.body.currentPassword
    newPassword = request.body.newPassword
    confirmation = request.body.confirmPassword

    if newPassword != confirmation:
        return error("Hai mật khẩu mới không khớp")
    if not meetsPasswordPolicy(newPassword):
        return error("Mật khẩu mới chưa đáp ứng yêu cầu")

    record = db.loadCredentials(actor.id)  # hash + version
    if record is None:
        return error("Không thể hoàn tất yêu cầu")

    if not verifyPassword(oldPassword, record.password_hash):
        audit("password_change_failed", actor.id)
        return error("Mật khẩu hiện tại không đúng")

    if newPassword == oldPassword:
        return error("Mật khẩu mới phải khác mật khẩu hiện tại")
    if violatesPasswordHistoryPolicy(actor.id, newPassword):
        return error("Vui lòng chọn mật khẩu khác")

    freshHash = hashPassword(newPassword)  # Argon2id, salt mới

    updated = db.compareAndSwapCredentials(
        userId=actor.id,
        expectedHash=record.password_hash,
        expectedVersion=record.credential_version,
        newHash=freshHash,
        nextCredentialVersion=record.credential_version + 1
    )

    if not updated:
        return conflict("Thông tin xác thực đã thay đổi; hãy thử lại")

    revokeAllExistingSessionsAndRefreshTokens(actor.id)
    audit("password_changed", actor.id)
    enqueueVerifiedSecurityNotification(actor.id)
    return success("Đã đổi mật khẩu; vui lòng đăng nhập lại")
~~~

Trong hệ thống thật, việc lưu hash và lên kế hoạch thu hồi phiên/thông báo cần bảo đảm nhất quán phù hợp kiến trúc. Ví dụ, lưu `credential_version` trong DB và đối chiếu phiên bản ở **mỗi lần sử dụng session** có thể khiến phiên cũ mất hiệu lực ngay khi cập nhật mật khẩu commit, kể cả khi thao tác dọn refresh token thất bại. Nếu thu hồi phiên dựa trên một session store riêng, cần cơ chế retry và kiểm tra trạng thái tài khoản để không tạo khoảng hở.

Trường hợp sử dụng xác thực lại thay cho việc nhập mật khẩu hiện tại phải tuân thủ chính sách và mô hình xác thực của hệ thống. Không bỏ qua mọi bằng chứng xác thực chỉ vì session vẫn còn tồn tại.

## 11. Kiểm thử hành vi đúng và sai

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Mật khẩu hiện tại đúng, mật khẩu mới hợp lệ | Một cập nhật thành công; mật khẩu mới đăng nhập được. |
| Mật khẩu hiện tại sai | Hash không đổi, lượt sai được tính vào hạn mức. |
| Mật khẩu mới trùng mật khẩu cũ | Bị từ chối, không cập nhật hash. |
| Mật khẩu mới không đáp ứng chính sách | Báo lỗi; không tự cắt hoặc sửa input. |
| Hai yêu cầu đổi đồng thời | Tối đa một request cập nhật thành công theo version cũ. |
| Rehash khi login đồng thời với đổi mật khẩu | Rehash không thể khôi phục mật khẩu cũ sau khi đổi. |
| Session đã hết hạn hoặc chưa xác thực lại | Yêu cầu đăng nhập/xác thực lại; không thay DB. |
| Thiếu CSRF token khi dùng cookie | Request bị chặn trước khi ghi dữ liệu. |
| Phiên/token cũ dùng lại sau khi đổi | Bị từ chối theo chính sách thu hồi đã chọn. |
| Gửi thông báo thất bại sau khi commit | Hash mới vẫn tồn tại; có thể thử gửi lại mà không đổi mật khẩu lần nữa. |
| Input Unicode, dấu cách hoặc chuỗi dài | Xử lý nhất quán theo chính sách công bố, không biến đổi bí mật âm thầm. |

Một bài kiểm thử tích hợp nên xác minh cả **quyền đổi**, **thay hash**, **xung đột cập nhật**, **hiệu lực phiên**, **giới hạn tốc độ** và **không lộ bí mật trong log**. Đánh giá thời gian xử lý Argon2id/scrypt/bcrypt/PBKDF2 và giới hạn concurrency để tránh endpoint đổi mật khẩu gây cạn RAM/CPU.

## 12. Các sai lầm cần tránh

| Sai lầm | Cách xử lý |
| --- | --- |
| Session còn hiệu lực là đủ để đổi mật khẩu | Thực hiện reauthentication/step-up theo rủi ro và bảo vệ CSRF. |
| Lưu plaintext, mã hóa có thể giải mã hoặc dùng SHA-256 trực tiếp | Dùng password hashing chuyên dụng, salt riêng và work factor phù hợp. |
| Hash lại hash cũ để “đổi” mật khẩu | Hash **mật khẩu mới do người dùng nhập**. |
| Ghi DB mà không kiểm tra version | Dùng cập nhật có điều kiện và kiểm tra số dòng ảnh hưởng. |
| Chỉ đổi `password_hash`, bỏ mặc phiên/token cũ | Có chính sách thu hồi hoặc luân chuyển phiên thực thi ở backend. |
| Bắt đổi mật khẩu theo lịch dù không có rủi ro | Đổi khi có dấu hiệu lộ lọt, yêu cầu bảo mật cụ thể hoặc người dùng chủ động. |
| Gửi mật khẩu mới trong email | Chỉ gửi thông báo sự kiện và cách xử lý khi không nhận ra. |
| Chỉ kiểm tra ở giao diện | Server lặp lại tất cả điều kiện bắt buộc. |

**Tiêu chí hoàn thành:** người dùng có cách đổi dễ hiểu; quyền thay đổi được xác minh lại; mật khẩu mới được hash với salt mới và tham số có kiểm soát; dữ liệu được ghi chống xung đột; phiên cũ được xử lý; thông báo và audit không rò rỉ bí mật; đường thất bại giữ nguyên mật khẩu hiện tại.

**Tham khảo:** [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html). Các tham số hashing và chính sách phiên cần được đánh giá theo môi trường triển khai thực tế.
