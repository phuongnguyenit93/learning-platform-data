# Password hashing là gì?

## 1. Vì sao hệ thống không nên lưu mật khẩu gốc?

Khi người dùng đăng ký tài khoản, máy chủ cần một cách để kiểm tra mật khẩu ở những lần đăng nhập tiếp theo. Cách đơn giản nhất là lưu mật khẩu nguyên văn (*plaintext*) rồi so sánh, nhưng cách này tạo ra rủi ro nghiêm trọng: chỉ cần kẻ tấn công đọc được cơ sở dữ liệu, họ sẽ thấy ngay mật khẩu của mọi tài khoản. Những mật khẩu bị lộ còn có thể được thử trên dịch vụ khác nếu người dùng tái sử dụng chúng.

**Password hashing** (băm mật khẩu) là cách biến mật khẩu thành một giá trị dùng để xác minh về sau mà hệ thống **không cần lưu mật khẩu gốc**. Khi đăng nhập, hệ thống chạy một thuật toán băm mật khẩu đã được thiết kế chuyên dụng trên mật khẩu người dùng vừa nhập rồi kiểm tra kết quả với dữ liệu lưu trữ.

Điểm mấu chốt: giá trị băm không thể được “giải mã” trực tiếp để lấy lại mật khẩu, **nhưng vẫn có thể bị dò ra mật khẩu** bằng cách thử các ứng viên. Vì mật khẩu do con người đặt thường dễ đoán hơn khóa mật mã ngẫu nhiên, thuật toán băm mật khẩu cần làm mỗi lần thử đủ tốn tài nguyên để khiến việc dò hàng loạt trở nên đắt đỏ.

> **Mục tiêu:** Nếu cơ sở dữ liệu tài khoản bị đánh cắp, kẻ tấn công không thể đọc ngay mật khẩu và phải trả chi phí đáng kể để thử đoán từng mật khẩu. Password hashing làm giảm thiệt hại do lộ dữ liệu; nó không thể cứu những mật khẩu quá yếu và không thay thế các biện pháp bảo vệ đăng nhập.

## 2. Password hashing hoạt động như thế nào?

Một bản ghi băm mật khẩu an toàn thường phụ thuộc vào bốn thành phần:

1. **Mật khẩu người dùng**: bí mật mà người dùng nhập, chỉ được giữ trong bộ nhớ đủ lâu để xử lý yêu cầu.
2. **Salt**: chuỗi byte ngẫu nhiên, riêng cho mỗi lần tạo hash, giúp hai tài khoản cùng mật khẩu vẫn có hash khác nhau.
3. **Thuật toán và tham số chi phí**: ví dụ Argon2id cùng mức bộ nhớ, số lượt xử lý và độ song song; các tham số quyết định độ tốn kém của mỗi phép thử.
4. **Giá trị kết quả**: dữ liệu mà ứng dụng lưu để xác minh mật khẩu về sau.

Sơ đồ tổng quát:

```mermaid
flowchart TD
    A[Người dùng chọn mật khẩu] --> B[Thư viện sinh salt ngẫu nhiên]
    B --> C[Thuật toán băm mật khẩu<br/>Argon2id + tham số chi phí]
    A --> C
    C --> D[Lưu thuật toán, tham số,<br/>salt và hash vào cơ sở dữ liệu]
    E[Người dùng nhập mật khẩu khi đăng nhập] --> F[Đọc bản ghi đã lưu]
    D --> F
    F --> G[Thư viện xác minh với<br/>salt và tham số đã lưu]
    E --> G
    G --> H{Khớp?}
    H -->|Có| I[Xác thực thành công]
    H -->|Không| J[Từ chối đăng nhập]
```

Ở bước đăng ký hoặc đổi mật khẩu, thư viện tạo salt và hash mới. Ở bước đăng nhập, **không sinh salt mới để so với hash cũ**: thư viện lấy salt và tham số có trong bản ghi đã lưu, thực hiện phép tính tương ứng và xác minh kết quả.

Một bản ghi dạng chuẩn thường trông như sau (đây là **cấu trúc minh họa**, không phải hash thật):

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt-base64>$<hash-base64>
```

Trong đó `argon2id` cho biết thuật toán; `v` là phiên bản; `m`, `t`, `p` lần lượt là mức bộ nhớ (KiB), chi phí thời gian và độ song song; hai phần cuối chứa salt và kết quả hash đã mã hóa để lưu trữ. Các giá trị cụ thể cần được đo đạc và lựa chọn theo hệ thống. Thư viện uy tín thường tạo, phân tích và xác minh toàn bộ chuỗi này giúp ứng dụng.

### Ví dụ: cùng mật khẩu, hai kết quả khác nhau

Giả sử An và Bình đều chọn mật khẩu `CaPhe!2026`:

| Thành phần | Tài khoản An | Tài khoản Bình |
| --- | --- | --- |
| Mật khẩu nhập | `CaPhe!2026` | `CaPhe!2026` |
| Salt ngẫu nhiên | `salt_A` | `salt_B` |
| Hash lưu | `Hash(password, salt_A, cost)` | `Hash(password, salt_B, cost)` |

Vì `salt_A` khác `salt_B`, hai kết quả cũng khác nhau dù mật khẩu giống nhau. Salt **không phải bí mật**; nó được lưu cùng hash. Tính an toàn đến từ thuật toán, chi phí tính toán và độ khó đoán của mật khẩu, chứ không dựa vào việc giấu salt.

## 3. Khác gì với hash thông thường và mã hóa?

| Cơ chế | Mục đích chính | Khôi phục đầu vào? | Có phù hợp để lưu mật khẩu? |
| --- | --- | --- | --- |
| Hash nhanh như SHA-256, SHA-3 | Kiểm tra toàn vẹn, tạo định danh hoặc thành phần của giao thức | Không đảo ngược trực tiếp, nhưng dễ thử rất nhiều mật khẩu ứng viên | **Không**, nếu chỉ dùng trực tiếp trên mật khẩu, kể cả khi thêm salt một cách thủ công |
| Mã hóa đối xứng như AES-GCM | Giữ dữ liệu bí mật nhưng cho phép bên giữ khóa giải mã | **Có**, khi có khóa | **Không phải lựa chọn chuẩn** cho việc xác minh mật khẩu; lộ khóa có thể làm lộ toàn bộ mật khẩu đã mã hóa |
| Password hashing như Argon2id, bcrypt, scrypt, PBKDF2 | Xác minh mật khẩu với chi phí thử đoán có thể điều chỉnh | Không giải mã; chỉ kiểm tra mật khẩu ứng viên | **Có**, khi cấu hình đúng và sử dụng thư viện đáng tin cậy |

SHA-256 là một hàm băm mật mã tốt trong các mục đích phù hợp, nhưng được thiết kế để chạy **nhanh**. Nếu dùng `SHA256(password)` cho cơ sở dữ liệu người dùng, kẻ tấn công có thể thử khối lượng lớn mật khẩu mỗi giây trên phần cứng chuyên dụng. Việc tự lặp SHA-256 nhiều lần vẫn không thay thế một cơ chế password hashing đã được thiết kế và phân tích chuyên biệt.

**Password hashing là một dạng dẫn xuất khóa từ mật khẩu** (*password-based key derivation*) được dùng để lưu và xác minh thông tin xác thực. Một số thuật toán cùng họ còn dùng để dẫn xuất khóa mã hóa, nhưng trong bài toán đăng nhập ta chỉ lưu *verifier* (dữ liệu kiểm tra), không giữ một khóa giải mã mật khẩu.

## 4. Tại sao salt và chi phí tính toán quan trọng?

### Salt chống tái sử dụng kết quả dò đoán

Không có salt, hai người dùng có cùng mật khẩu thường có cùng hash. Kẻ tấn công có thể nhận ra các tài khoản dùng chung mật khẩu và tái sử dụng bảng hash tính sẵn, thường được gọi là *rainbow table*, để tra cứu nhiều bản ghi.

Salt ngẫu nhiên, đủ dài và duy nhất trên thực tế cho mỗi hash làm cho việc tính sẵn hoặc dùng chung kết quả tấn công khó hiệu quả. Khi người dùng đổi hoặc đặt lại mật khẩu, hệ thống nên tạo **salt mới**. Thực hành phổ biến là dùng salt ngẫu nhiên ít nhất 128 bit, nhưng cách tốt nhất là để thư viện password hashing tự sinh salt theo định dạng và khuyến nghị của nó.

Salt **không khiến một mật khẩu như `123456` trở nên mạnh**. Kẻ tấn công biết salt vẫn có thể thử `123456` trên từng bản ghi. Vì vậy, phải kết hợp salt với thuật toán tốn tài nguyên và chính sách mật khẩu tốt.

### Chi phí tính toán làm chậm việc thử mật khẩu

Kẻ tấn công đánh cắp cơ sở dữ liệu có thể dò **ngoại tuyến** (*offline cracking*): họ không cần gửi yêu cầu đến máy chủ, nên giới hạn số lần đăng nhập không còn tác dụng đối với bản hash bị lộ. Mỗi lần đoán sẽ tốn một lượng thời gian và/hoặc bộ nhớ mà thuật toán yêu cầu.

Ba trục chi phí thường gặp là:

- **Thời gian / số lượt xử lý:** tăng công việc phải thực hiện cho mỗi ứng viên.
- **Bộ nhớ:** buộc mỗi phép thử chiếm đáng kể RAM, làm giảm lợi thế của phần cứng chạy nhiều phép thử song song.
- **Độ song song:** điều chỉnh số luồng có thể sử dụng trong một phép tính, tùy thuật toán và cấu hình.

Cấu hình chi phí phải cân bằng giữa khả năng chống dò đoán và độ trễ, mức dùng RAM/CPU của máy chủ khi nhiều người đăng nhập cùng lúc. Không nên lấy một con số chung rồi áp dụng cho mọi máy, cũng không nên tự phát triển thuật toán riêng.

## 5. Những thuật toán thường gặp

| Thuật toán | Đặc điểm | Hướng sử dụng |
| --- | --- | --- |
| **Argon2id** | Kết hợp khả năng chống một số kiểu tấn công kênh kề với khả năng chống dò đoán bằng phần cứng; cho phép điều chỉnh thời gian, bộ nhớ và song song | Lựa chọn ưu tiên cho phần lớn hệ thống mới khi có thư viện và môi trường phù hợp |
| **scrypt** | Hàm dẫn xuất khóa tốn bộ nhớ, tăng chi phí tấn công song song | Lựa chọn phù hợp khi Argon2id chưa khả dụng và có thể cấu hình tài nguyên đúng cách |
| **bcrypt** | Thuật toán đã được dùng rộng rãi, có tham số `cost`; chủ yếu điều chỉnh thời gian tính toán | Thường gặp ở hệ thống cũ; cần lưu ý giới hạn đầu vào khoảng **72 byte** và cách thư viện xử lý mật khẩu dài |
| **PBKDF2** | Sử dụng hàm giả ngẫu nhiên như HMAC-SHA-256 và số vòng lặp; chủ yếu tăng chi phí CPU, không làm tốn nhiều bộ nhớ | Hữu ích khi yêu cầu tương thích, tiêu chuẩn hoặc môi trường tuân thủ chỉ cho phép các cơ chế đã phê duyệt |

Một số lưu ý khi chọn thuật toán:

- Đừng xem `bcrypt` và `PBKDF2` là “không an toàn trong mọi trường hợp”: mức an toàn còn tùy chi phí, thư viện, mật khẩu và cách vận hành. Tuy vậy, thuật toán dùng nhiều bộ nhớ như Argon2id thường có lợi thế trong việc chống dò đoán hiện đại.
- Với bcrypt, giới hạn **72 byte**, không phải 72 ký tự Unicode. Không âm thầm cắt mật khẩu dài hoặc tự tiền xử lý đầu vào theo cách không được thiết kế cẩn thận; nên hiểu rõ hành vi của thư viện và có phương án di chuyển sang thuật toán hiện đại.
- Với PBKDF2, lựa chọn biến thể HMAC và số vòng lặp phải theo hướng dẫn bảo mật hiện hành; các cấu hình từ nhiều năm trước có thể đã quá yếu.
- Không được tự thay thế Argon2id bằng `MD5(password)`, `SHA1(password)`, `SHA256(password + salt)` hoặc chuỗi biến đổi “tự chế”.

## 6. Ví dụ triển khai đăng ký, đăng nhập và nâng cấp hash

Ví dụ dưới đây dùng Python và thư viện `argon2-cffi`. Thư viện tự sinh salt khi gọi `hash()` và lưu thuật toán, tham số, salt cùng hash trong chuỗi kết quả. `verify()` sử dụng thông tin đã lưu; nếu sai mật khẩu, thư viện báo lỗi. Đây là ví dụ về luồng xử lý, chưa bao gồm truy vấn cơ sở dữ liệu hay quản lý phiên đăng nhập.

```python
# Cài đặt: pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

hasher = PasswordHasher()  # Điều chỉnh cấu hình sau khi đo đạc thực tế.


def create_password_record(password: str) -> str:
    # Chỉ lưu chuỗi trả về; không lưu mật khẩu gốc.
    return hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> tuple[bool, str | None]:
    try:
        hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    # Khi cấu hình hiện tại mạnh hơn cấu hình cũ, tạo hash mới sau khi
    # xác minh thành công để ứng dụng có thể cập nhật cơ sở dữ liệu.
    newer_hash = hasher.hash(password) if hasher.check_needs_rehash(stored_hash) else None
    return True, newer_hash
```

Luồng sử dụng:

1. **Đăng ký / đặt lại mật khẩu:** gọi `create_password_record(password)` và lưu chuỗi được trả về trong trường `password_hash` của tài khoản.
2. **Đăng nhập:** lấy `password_hash` của tài khoản, gọi `verify_password(password, stored_hash)`; chỉ xác thực khi kết quả đầu tiên là `True`.
3. **Nâng cấp:** nếu hàm trả về `newer_hash`, cập nhật lại bản ghi tương ứng sau khi đăng nhập thành công. Trong hệ thống có nhiều yêu cầu đồng thời, dùng cập nhật có điều kiện để không ghi đè phiên bản mới hơn.

Hàm `check_needs_rehash()` chỉ cho biết bản ghi có khớp **cấu hình hiện tại của thư viện** hay không. Muốn nâng cấp an toàn, hệ thống cần quản lý cấu hình theo chính sách đã chọn; không nên vô tình hạ chi phí do dùng cấu hình mặc định khác giữa các lần triển khai. Cũng cần cân nhắc ngân sách RAM/CPU dưới tải cao, nhất là với Argon2id.

> **Quy tắc thực hành:** Không tự tạo salt bằng thời gian hiện tại, tên đăng nhập hay số thứ tự; không tự so sánh hash bằng chuỗi nếu thư viện đã có API xác minh; không lưu hoặc ghi log mật khẩu gốc, kể cả khi xác minh thất bại.

## 7. Password hashing bảo vệ đến đâu?

Hãy phân biệt hai tình huống:

| Tình huống | Kẻ tấn công có gì? | Biện pháp chính |
| --- | --- | --- |
| **Dò trực tuyến** (*online guessing*) | Truy cập biểu mẫu đăng nhập và gửi các mật khẩu đoán thử | Giới hạn tốc độ, phát hiện bất thường, MFA, phản hồi lỗi không làm lộ sự tồn tại tài khoản |
| **Dò ngoại tuyến** (*offline cracking*) | Bản sao cơ sở dữ liệu chứa salt và password hash | Thuật toán password hashing chuyên dụng, salt riêng cho từng hash, tham số chi phí đủ mạnh, mật khẩu khó đoán |

Ngay cả khi hash được lưu đúng cách, kẻ tấn công có thể khôi phục một số mật khẩu yếu bằng từ điển, mật khẩu phổ biến và biến thể dựa trên thông tin cá nhân. Ngược lại, cơ chế giới hạn đăng nhập trên máy chủ không ngăn được dò ngoại tuyến sau khi cơ sở dữ liệu đã bị lộ. Vì thế, cần phối hợp cả hai nhóm biện pháp.

Một số hệ thống còn dùng **pepper**: một giá trị bí mật ở cấp hệ thống, được quản lý tách khỏi cơ sở dữ liệu, chẳng hạn trong trình quản lý bí mật hoặc HSM. Pepper có thể tăng độ khó khi chỉ cơ sở dữ liệu bị lộ, nhưng việc triển khai, xoay vòng và khôi phục khi mất pepper phức tạp hơn. Pepper **không thay thế salt, thuật toán phù hợp hay tham số chi phí**.

## 8. Checklist trước khi đưa vào sản phẩm

- [ ] Dùng thuật toán chuyên dụng được duy trì tốt; ưu tiên Argon2id khi phù hợp.
- [ ] Để thư viện sinh salt ngẫu nhiên, riêng cho mỗi lần hash; lưu cùng thuật toán và tham số.
- [ ] Đo độ trễ và mức dùng tài nguyên ở tải đăng nhập dự kiến; chọn chi phí đủ mạnh nhưng không gây nghẽn dịch vụ.
- [ ] Xác minh bằng API thư viện, xử lý hash hỏng như đăng nhập thất bại và không tiết lộ mật khẩu trong log.
- [ ] Lên kế hoạch nâng cấp hash dần khi người dùng đăng nhập thành công, kèm luồng đặt lại mật khẩu cho tài khoản không hoạt động.
- [ ] Bảo vệ luồng đăng nhập bằng TLS, giới hạn tốc độ, MFA khi phù hợp và thông báo lỗi tránh lộ tài khoản.
- [ ] Kiểm tra chính sách về độ dài mật khẩu và Unicode, đặc biệt nếu đang sử dụng bcrypt.

## 9. Tự kiểm tra kiến thức

1. **Nếu cơ sở dữ liệu bị lộ, tại sao chỉ dùng SHA-256 để băm mật khẩu vẫn chưa đủ?** Vì SHA-256 rất nhanh, khiến việc thử số lượng lớn mật khẩu ứng viên tương đối rẻ.
2. **Hai người dùng dùng chung mật khẩu có nên có cùng password hash?** Không. Salt ngẫu nhiên độc lập làm cho giá trị lưu trữ khác nhau.
3. **Salt có cần giữ bí mật không?** Không. Salt thường nằm cùng hash; mục tiêu của nó là ngăn tái sử dụng kết quả dò đoán, không phải làm khóa bí mật.
4. **Khi tăng tham số Argon2id, có cần bắt người dùng đổi mật khẩu ngay?** Không nhất thiết. Có thể xác minh bằng hash cũ rồi tạo hash mới với cấu hình mới khi người dùng đăng nhập thành công; những tài khoản lâu không đăng nhập cần chiến lược bổ sung.
5. **Hash mật khẩu có loại bỏ nhu cầu MFA và giới hạn đăng nhập không?** Không. Password hashing chủ yếu giảm tác hại nếu dữ liệu hash bị đọc trộm, còn MFA và giới hạn tốc độ bảo vệ luồng xác thực trực tuyến.

**Ghi nhớ:** Password hashing là cách **lưu dữ liệu để kiểm tra mật khẩu mà không lưu chính mật khẩu**. Một thiết kế tốt kết hợp thuật toán chuyên dụng như Argon2id, salt ngẫu nhiên, chi phí tính toán phù hợp, quy trình nâng cấp hash và các lớp bảo vệ đăng nhập.
