# Password manager

**Password manager** (trình quản lý mật khẩu) là công cụ tạo, lưu, tổ chức và điền thông tin đăng nhập thay cho việc yêu cầu người dùng ghi nhớ nhiều mật khẩu riêng lẻ. Khi dùng đúng cách, nó giúp mỗi tài khoản có một mật khẩu **dài, ngẫu nhiên và duy nhất**, giảm nguy cơ mật khẩu bị đoán và nguy cơ tái sử dụng mật khẩu sau một vụ rò rỉ dữ liệu.

Trong chương **Mật khẩu và passphrase** thuộc module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, password manager là cầu nối giữa việc tạo bí mật khó đoán và cơ chế lưu/xác minh mật khẩu. Người dùng có thể tạo mật khẩu mạnh cho từng dịch vụ; phía máy chủ vẫn phải **lưu hash**, sinh salt và điều chỉnh chi phí bằng Argon2id, bcrypt, scrypt hoặc PBKDF2. Bản thân password manager lại thường phải bảo vệ một **kho có thể mở và đọc lại**, nên dùng mã hóa dữ liệu cùng quản lý khóa. Hai bài toán này cần được phân biệt rõ.

## 1. Vì sao cần password manager?

Một người có hàng chục tài khoản thường gặp ba lựa chọn bất lợi: dùng lại một mật khẩu, nghĩ ra các biến thể dễ nhớ như `TenToi@2026` hoặc ghi mật khẩu vào nơi thiếu bảo vệ. Nếu một website bị lộ mật khẩu, kẻ tấn công có thể thử cặp tên đăng nhập và mật khẩu ấy ở dịch vụ khác (*credential stuffing*). Nếu mật khẩu có cấu trúc dễ đoán, kẻ tấn công cũng có thể thử sớm trong danh sách dò đoán ngoại tuyến.

Password manager thay đổi thói quen này. Người dùng chỉ cần ghi nhớ **mật khẩu chính** (*master password/master passphrase*) hoặc dùng cơ chế mở khóa đáng tin cậy theo thiết kế của sản phẩm; các mật khẩu riêng có thể được sinh ngẫu nhiên và cất trong kho (*vault*).

| Nhu cầu | Công cụ hỗ trợ | Điều người dùng vẫn cần làm |
| --- | --- | --- |
| Tạo bí mật mạnh | Sinh chuỗi dài, ngẫu nhiên từ nguồn ngẫu nhiên an toàn | Chọn độ dài phù hợp, không sửa bằng quy luật dễ đoán |
| Không dùng lại mật khẩu | Lưu riêng từng tài khoản, phát hiện mục trùng | Thay mật khẩu cũ đã dùng ở nhiều nơi |
| Giảm nhập tay | Điền thông tin đăng nhập theo website/app | Kiểm tra tên miền và cảnh giác phishing |
| Đồng bộ | Chuyển kho đã mã hóa giữa thiết bị, tùy sản phẩm | Bảo vệ tài khoản đồng bộ, thiết bị và quy trình khôi phục |
| Nhận diện rủi ro | Một số sản phẩm cảnh báo mật khẩu yếu, trùng hoặc có khả năng bị lộ | Kiểm tra cảnh báo và đổi các mật khẩu có nguy cơ |
| Chia sẻ trong nhóm | Một số sản phẩm hỗ trợ phân quyền và chia sẻ an toàn | Giới hạn người nhận và thu hồi quyền đúng lúc |

Password manager **không tự sửa** thuật toán hash yếu trên máy chủ dịch vụ và **không tự bảo vệ** khi mã độc đọc được kho đã giải mã trên thiết bị.

## 2. Kho mật khẩu khác bảng hash của dịch vụ như thế nào?

### 2.1. Mật khẩu dịch vụ: dùng password hashing để xác minh

Khi người dùng đăng nhập website, máy chủ chỉ cần biết mật khẩu nhập vào có đúng hay không. Máy chủ nên lưu một chuỗi password hash gồm thuật toán, tham số chi phí, salt ngẫu nhiên riêng và kết quả băm. Khi đăng nhập, thư viện thực hiện `verify`; mật khẩu gốc không cần được khôi phục từ database.

Các thuật toán password hashing có đặc tính cố ý tốn tài nguyên để làm chậm thử mật khẩu ngoại tuyến. Argon2id thường là lựa chọn phù hợp cho hệ thống mới khi môi trường hỗ trợ; scrypt cũng tốn bộ nhớ, bcrypt phổ biến nhưng cần chú ý giới hạn độ dài đầu vào theo byte, PBKDF2 chủ yếu điều chỉnh số vòng lặp CPU và có thể phù hợp với một số yêu cầu tương thích/tuân thủ. Không dùng SHA-256 hoặc MD5 thuần để lưu mật khẩu.

### 2.2. Kho password manager: phải lấy lại được mật khẩu để điền

Password manager cần **khôi phục** mật khẩu chính xác của một website khi người dùng được phép sử dụng. Vì thế, nó phải bảo vệ nội dung bằng **mã hóa có thể giải mã** theo thiết kế có quản lý khóa an toàn, thường với mã hóa có xác thực (*authenticated encryption*). Nếu chỉ lưu hash một chiều của từng mật khẩu website, công cụ sẽ không thể điền lại mật khẩu đó.

Một kiến trúc điển hình, mang tính minh họa:

1. Ứng dụng sinh một **khóa dữ liệu ngẫu nhiên** để mã hóa nội dung vault.
2. Master password được xử lý qua hàm dẫn xuất khóa dựa trên mật khẩu (*password-based KDF*) với salt ngẫu nhiên và tham số chi phí; khóa dẫn xuất có thể dùng để bảo vệ hoặc mở khóa khóa dữ liệu.
3. Kho đã mã hóa cùng dữ liệu cần cho việc mở khóa được lưu trên thiết bị hoặc đồng bộ. Dữ liệu rõ và khóa phải được kiểm soát khi ứng dụng hoạt động.
4. Khi mở khóa thành công, ứng dụng giải mã mật khẩu cần điền và hạn chế giữ bí mật trong bộ nhớ khi đã khóa lại, theo khả năng của nền tảng.

Các sản phẩm có thể dùng kiến trúc khác: khóa dữ liệu dẫn xuất trực tiếp, khóa riêng trên thiết bị, *key wrapping*, khóa phần cứng hoặc các cơ chế khôi phục. **Không mặc định tất cả sản phẩm đều có cùng đường đi của khóa**; cần đánh giá tài liệu thiết kế và phiên bản thực tế.

```mermaid
flowchart TD
    A[Người dùng mở khóa kho] --> B[Password manager]
    B -->|KDF / khóa được bảo vệ| C[(Vault đã mã hóa)]
    B -->|Giải mã và điền mật khẩu riêng| D[Trang đăng nhập qua TLS]
    D --> E[Máy chủ website]
    E -->|Xác minh bằng Argon2id / scrypt / bcrypt / PBKDF2| F[(Hash, salt và tham số)]
```

| Tiêu chí | Password manager | Máy chủ dịch vụ |
| --- | --- | --- |
| Mục tiêu | Bảo vệ **và đọc lại** mật khẩu của nhiều tài khoản | **Xác minh** một mật khẩu, không cần đọc lại |
| Cơ chế chính | Mã hóa vault, quản lý khóa, KDF cho master password khi áp dụng | Password hashing với salt riêng và chi phí phù hợp |
| Khi dữ liệu lưu bị đánh cắp | Có thể phải đối mặt với việc đoán master password để mở bản mã | Có thể bị dò đoán mật khẩu từ các hash đã lộ |
| Nâng cấp | Có thể tăng chi phí KDF, bọc lại khóa hoặc tái mã hóa theo thiết kế | Rehash sau xác minh thành công hoặc buộc đặt lại mật khẩu |

Một số nhà cung cấp quảng bá kiến trúc **“zero-knowledge”**, nghĩa là theo thiết kế máy chủ không giữ thông tin cần thiết để giải mã nội dung vault. Phạm vi cam kết phụ thuộc cơ chế đồng bộ, chia sẻ, xác thực, khôi phục, metadata và client. Nhãn này không tự chứng minh rằng nhà cung cấp không thể quan sát **bất kỳ** dữ liệu nào hoặc không tồn tại rủi ro ở thiết bị người dùng.

## 3. Mô hình đe dọa đối với password manager

Password manager tập trung nhiều thông tin đăng nhập tại một chỗ. Tính tập trung đem lại lợi ích về mật khẩu duy nhất nhưng cũng yêu cầu bảo vệ master password, thiết bị và bản sao lưu.

| Tình huống | Tài sản kẻ tấn công có thể lấy | Rủi ro đặc trưng |
| --- | --- | --- |
| Một website bị lộ bảng password hash | Hash và salt của một dịch vụ | Dò đoán ngoại tuyến; mật khẩu riêng giúp hạn chế ảnh hưởng sang dịch vụ khác |
| Máy chủ đồng bộ manager lộ vault đã mã hóa | Bản mã và metadata cần thiết | Có thể thử đoán master password ngoại tuyến nếu thiết kế cho phép |
| Master password bị lộ qua phishing hoặc log | Bí mật mở khóa, tùy yếu tố bảo vệ bổ sung | Kho có thể bị mở trực tiếp; KDF mạnh không giải quyết việc lộ bản rõ |
| Máy tính có keylogger hoặc extension độc hại | Phím nhập, màn hình, mật khẩu đã giải mã, token hoặc phiên | Có thể trích dữ liệu ngay lúc người dùng mở kho, vượt qua bảo vệ khi lưu |
| Trang giả mạo giống trang thật | Thông tin người dùng tự nhập hoặc dán vào | Chiếm tài khoản dù mật khẩu được sinh ngẫu nhiên |
| Mất thiết bị đã đăng nhập | Bản sao vault, phiên hoặc dữ liệu đang mở | Mức rủi ro phụ thuộc khóa thiết bị, cơ chế mở khóa và thu hồi phiên |
| Người nhận quyền chia sẻ đã rời nhóm | Mật khẩu hoặc bản export từng được xem | Thu hồi quyền không thể xóa bản sao bí mật đã biết |

### 3.1. Dò đoán ngoại tuyến vào kho đã mã hóa

Giả sử kẻ tấn công lấy bản mã vault và thông số KDF công khai. Nếu họ có thể kiểm tra master password ứng viên trên máy mình, đây là **dò đoán ngoại tuyến**: rate limiting của trang đăng nhập nhà cung cấp không nhất thiết chặn được. Salt riêng giảm hiệu quả bảng tra cứu tính sẵn; KDF làm mỗi lần thử tốn chi phí; **master password khó đoán** làm tăng số ứng viên cần xem xét.

Argon2id và scrypt có đặc tính tiêu tốn bộ nhớ; PBKDF2 tăng chi phí theo số vòng lặp nhưng không memory-hard tương đương; bcrypt có hành vi và giới hạn đầu vào cần biết. Không nên coi một số vòng lặp cụ thể là cấu hình an toàn cho mọi thiết bị. Đánh giá cả máy tính và điện thoại cần mở kho, chi phí RAM, độ trễ mở khóa và khả năng nâng cấp theo thời gian.

**Salt không tăng entropy của master password**: nếu người dùng tự đặt một cụm dễ đoán, kẻ tấn công vẫn có thể đưa cụm đó vào danh sách thử. Ngược lại, nếu bản rõ master password đã lộ qua logger, mã độc hoặc phishing, số vòng lặp KDF không còn là trở ngại chính.

### 3.2. Thiết bị đang mở khóa là điểm yếu khác với bản mã lưu trữ

Mã hóa vault bảo vệ dữ liệu ở trạng thái lưu; ứng dụng vẫn cần giải mã bí mật khi điền. Keylogger, malware, phần mở rộng trình duyệt không đáng tin hoặc công cụ ghi màn hình có thể thấy dữ liệu **sau khi giải mã**. Vì vậy cập nhật hệ điều hành, khóa màn hình, hạn chế extension, sử dụng thiết bị đáng tin và quản lý phiên là thành phần của mô hình đe dọa, không phải việc phụ.

### 3.3. Phishing và lừa người dùng thao tác

Một trang giả có thể dùng tên miền gần giống trang thật, nhãn hiệu giống hệt hoặc liên kết chứa subdomain gây nhầm. Trình quản lý có thể giúp bằng cách chỉ đề xuất autofill với origin phù hợp, nhưng **không phải công cụ chống phishing tuyệt đối**. Người dùng vẫn có thể tự chép mật khẩu rồi dán sang trang giả; quy tắc khớp trang sai hoặc trang nhúng cũng có thể làm giảm bảo vệ.

## 4. Chọn và bảo vệ master passphrase

Master password cần **duy nhất**, khó đoán và có thể nhập lại chính xác. Một cách tạo đáng tin cậy là chọn các từ **độc lập, đồng xác suất** từ một danh sách từ đủ lớn bằng xúc xắc công bằng hoặc bộ sinh số ngẫu nhiên an toàn về mật mã (*CSPRNG*). Một passphrase dài nhưng lấy nguyên một câu hát, câu trích dẫn hoặc mẫu theo sở thích vẫn dễ đoán hơn nhiều so với cách sinh ngẫu nhiên.

Với danh sách 7.776 từ và `k` lần chọn độc lập, cho phép lặp, entropy lý thuyết:

\[
H = k\log_2(7776) \approx 12{,}925k\ \text{bit}.
\]

Ví dụ, **sáu từ** chọn theo quy trình này có khoảng **77,5 bit**. Đây là entropy của **quy trình sinh**; không thể gán con số đó cho mọi câu sáu từ do người dùng tự nghĩ ra. Dấu cách cố định, viết hoa theo quy tắc hay thêm hậu tố `123!` không tự cộng thêm các bit ngẫu nhiên độc lập.

Một số nguyên tắc thực hành:

- Tạo master passphrase bằng bộ sinh tin cậy, không biến thể từ mật khẩu cũ và không dùng lại cho email hay website khác.
- Bật MFA cho tài khoản đồng bộ nếu có, ưu tiên phương thức chống phishing khi khả thi. **MFA của dịch vụ đồng bộ không nhất thiết làm chậm dò đoán trên một bản vault mã hóa đã bị đánh cắp.**
- Không ghi master password vào log, bản chụp màn hình, ticket, chat hoặc ghi chú công khai.
- Chuẩn bị vật liệu khôi phục theo cơ chế của sản phẩm và bảo vệ tách khỏi thiết bị dễ bị mất cùng lúc; không để **duy nhất** mã khôi phục trong kho mà mã đó dùng để mở.
- Hiểu rõ mở khóa bằng PIN, sinh trắc học hoặc thiết bị tin cậy: chúng có thể bảo vệ khóa lưu trên thiết bị nhưng không nhất thiết thay thế hoàn toàn master password và phương án khôi phục.
- Kiểm tra quy tắc Unicode, độ dài, khoảng trắng của sản phẩm; không tự ý thay đổi passphrase khi nhập hoặc cắt ngắn đầu vào.

### Đổi master password có đổi hết mật khẩu dịch vụ không?

**Không.** Việc đổi master password có thể khiến khóa bảo vệ vault được dẫn xuất lại, khóa dữ liệu được bọc lại hoặc kho được mã hóa lại, tùy kiến trúc. Những mật khẩu của website bên trong có thể vẫn y nguyên. Nếu kẻ tấn công đã đọc được vault ở dạng rõ, chỉ đổi master password sẽ không thu hồi các mật khẩu website mà họ đã biết.

Một cơ chế **khôi phục mà không biết master password** cần có con đường khác tới khóa hoặc dữ liệu. Hãy tìm hiểu ai có quyền dùng con đường đó, điều kiện kích hoạt, khả năng ghi nhận sự kiện và hậu quả nếu tài khoản/thiết bị khôi phục bị chiếm.

## 5. Chọn loại password manager phù hợp

| Hình thức | Thuận lợi | Cần kiểm tra |
| --- | --- | --- |
| Tích hợp trình duyệt hoặc hệ điều hành | Dễ dùng, ít thao tác, đồng bộ trong hệ sinh thái | Bảo vệ khi thiết bị hoặc tài khoản hệ sinh thái bị chiếm, export và khôi phục |
| Ứng dụng độc lập có đồng bộ | Hỗ trợ nhiều trình duyệt/thiết bị, nhiều tính năng | Thiết kế khóa, mã hóa, metadata, MFA, kiểm toán và cập nhật |
| Kho cục bộ hoặc tự quản lý | Kiểm soát vị trí lưu trữ và đồng bộ | Trách nhiệm sao lưu, bảo vệ thiết bị, xung đột file và khôi phục |
| Công cụ cho nhóm/tổ chức | Chia sẻ mục, phân quyền, thu hồi, nhật ký | Quyền quản trị, xuất dữ liệu, quy trình rời nhóm và bảo vệ secret dùng chung |

Tiêu chí đánh giá nên dựa trên **phiên bản và tài liệu sản phẩm cụ thể**:

1. **Mật mã:** dùng mã hóa có xác thực nào, thiết kế khóa ra sao, KDF cho master password có salt và chính sách nâng cấp chi phí không?
2. **Quyền truy cập:** MFA, nhận diện thiết bị, khóa tự động, quản lý phiên, đăng nhập máy mới và cơ chế thu hồi.
3. **Khôi phục:** quy trình khi quên master password, mất máy, hỏng bản sao lưu; ai có thể mở khóa qua cơ chế phục hồi?
4. **Autofill:** có kiểm tra origin của website/app, cảnh báo trang không khớp và hạn chế đưa mật khẩu vào vùng không đáng tin không?
5. **Dữ liệu và vận hành:** nhà cung cấp nhìn thấy metadata nào, giữ bao lâu, ai có quyền export, có quy trình công bố và vá lỗ hổng không?
6. **Tính di động:** hỗ trợ xuất/nhập an toàn, sao lưu mã hóa và chuyển sang sản phẩm khác khi cần.

Mã nguồn mở, báo cáo kiểm toán hoặc chứng nhận có thể góp phần đánh giá, nhưng không bảo đảm mọi phiên bản, mọi client và mọi chế độ cấu hình đều an toàn. Tương tự, nhãn “zero-knowledge” phải được hiểu trong phạm vi kỹ thuật mà sản phẩm thực sự chứng minh.

## 6. Thiết lập và sử dụng hằng ngày

### Bước 1 — Tạo kho và phương án khôi phục

Chọn ứng dụng đang được duy trì từ nguồn phát hành chính thức; xác minh extension trình duyệt đúng nhà phát hành. Tạo master passphrase khó đoán, bật MFA cho tài khoản đồng bộ khi có và thiết lập phương án khôi phục/bản sao lưu mã hóa. **Thử khôi phục** theo quy trình của sản phẩm trước khi phụ thuộc hoàn toàn vào kho. Không để mã khôi phục duy nhất trong chính kho khi mã đó cần thiết để mở kho.

### Bước 2 — Tạo mật khẩu độc lập cho từng dịch vụ

Dùng bộ sinh của manager để tạo mật khẩu mới đủ dài, ngẫu nhiên, tương thích với chính sách của website. Với các mật khẩu chỉ cần lưu và tự điền, chuỗi ký tự ngẫu nhiên thường phù hợp; passphrase ngẫu nhiên phù hợp khi người dùng phải nhập thủ công thường xuyên.

Ví dụ Python sau chỉ minh họa **sinh mật khẩu**, không triển khai mã hóa vault:

```python
import math
import secrets
import string


def generate_password(length: int = 24) -> tuple[str, float]:
    alphabet = string.ascii_letters + string.digits  # 62 ký tự
    if length < 16:
        raise ValueError("Ví dụ yêu cầu tối thiểu 16 ký tự")

    # secrets.choice dùng CSPRNG và lựa chọn đều từ alphabet.
    password = "".join(secrets.choice(alphabet) for _ in range(length))
    theoretical_bits = length * math.log2(len(alphabet))
    return password, theoretical_bits


# password, bits = generate_password(24)
# Lưu password qua giao diện/kho đáng tin cậy; không in hoặc log giá trị.
```

Với **24 ký tự** được chọn đồng đều, độc lập từ 62 ký tự, entropy lý thuyết khoảng `24 × log₂(62) ≈ 143 bit`. Đây không phải đánh giá một mật khẩu do con người tự đặt. Nếu website cấm một số ký tự, hãy điều chỉnh alphabet theo chính sách thực tế và tính lại số khả năng; không thêm quy luật cố định rồi giả định đã tăng entropy.

### Bước 3 — Nhập tài khoản cũ và thay các mật khẩu yếu

Nhập dữ liệu qua tính năng chính thức. File xuất từ trình duyệt ở dạng **CSV/văn bản rõ** rất nhạy cảm: không đưa lên chat/email, không lưu trong thư mục chia sẻ và dọn dẹp theo quy trình phù hợp sau khi kiểm tra import. Lưu ý các bản sao trong backup, lịch sử file hoặc thư mục đồng bộ có thể vẫn tồn tại.

Ưu tiên thay mật khẩu **trùng lặp, yếu, đã rò rỉ** và mật khẩu của tài khoản email/đồng bộ quan trọng. Đưa một mật khẩu yếu vào manager không tự khiến nó trở thành mật khẩu mạnh; cần tạo và sử dụng mật khẩu mới.

### Bước 4 — Đăng nhập an toàn

- Mở trang từ đường dẫn đáng tin và kiểm tra tên miền thật, không chỉ giao diện hoặc logo.
- Dùng autofill khi password manager nhận diện đúng website/app. Nếu không gợi ý đúng mục, kiểm tra lại địa chỉ trước khi copy/paste.
- Hạn chế dùng clipboard vì có thể bị ứng dụng khác đọc hoặc ghi lịch sử; dùng tính năng tự xóa clipboard nếu phù hợp.
- Khóa vault khi rời máy, bảo vệ màn hình, cập nhật trình duyệt/hệ điều hành và giới hạn extension.
- Sử dụng MFA và passkey khi có thể. Đặc biệt với tài khoản quan trọng, cân nhắc yếu tố xác thực được bảo vệ độc lập với cùng một vault.

### Bước 5 — Kiểm tra định kỳ

Rà soát thiết bị có quyền đồng bộ, các mục chia sẻ, cảnh báo mật khẩu trùng/bị lộ và khả năng khôi phục. Thu hồi quyền khi thành viên rời nhóm. Không cần đổi toàn bộ mật khẩu theo lịch cố định nếu không có lý do; ưu tiên thay khi có bằng chứng lộ bí mật, chiếm tài khoản hoặc thay đổi quyền truy cập liên quan.

## 7. Autofill, passkey và mã xác thực

### Autofill có phải công cụ chống phishing?

Autofill có thể giúp phát hiện trang đáng ngờ vì ứng dụng thường gắn thông tin đăng nhập với một website hoặc ứng dụng cụ thể. Nếu địa chỉ không khớp, manager có thể không tự điền. Tuy nhiên, đây **không phải bảo đảm tuyệt đối**: quy tắc nhận diện không giống nhau giữa sản phẩm, trang lừa đảo có thể dùng kỹ thuật gây nhầm, và người dùng có thể tự dán mật khẩu vào trang giả.

Vì vậy, cần kiểm tra địa chỉ trước khi nhập, tránh truy cập từ liên kết bất ngờ, dùng MFA/chìa khóa bảo mật chống phishing khi có thể và cẩn trọng với extension có quyền đọc trang.

### Passkey khác mật khẩu ra sao?

**Passkey** sử dụng cơ chế xác thực dựa trên khóa công khai, có thể được password manager hoặc hệ điều hành giữ và đồng bộ. Khi triển khai đúng, xác thực gắn với dịch vụ đích và có thể giảm đáng kể phishing so với việc nhập mật khẩu vào trang web. Nhưng thiết bị, tài khoản đồng bộ, khóa/đường khôi phục vẫn cần được bảo vệ. Không phải mọi dịch vụ đều hỗ trợ passkey.

### Có nên lưu cả TOTP trong manager?

Lưu mật khẩu và mã TOTP cùng một vault giúp thao tác thuận tiện. Đổi lại, nếu kẻ tấn công mở được vault, họ có thể lấy **cả hai thành phần**. Với tài khoản rủi ro cao, cân nhắc khóa bảo mật phần cứng hoặc công cụ giữ yếu tố bổ sung độc lập, dựa trên nhu cầu khôi phục và thực tế vận hành.

## 8. Log, debug, chia sẻ và sao lưu: các đường rò rỉ dễ quên

Mã hóa vault tốt vẫn không cứu được mật khẩu đã bị ghi vào log ở dạng rõ. Ứng dụng, extension, bộ thu thập sự cố và dịch vụ đăng nhập nên tránh:

- Ghi master password, mật khẩu dịch vụ, recovery code, token đồng bộ, cookie hay đầu ra giải mã vault vào log hoặc telemetry.
- Ghi nguyên request body, header `Authorization`, trường `password`/`newPassword`, SQL bind values hoặc exception chứa biến cục bộ.
- Đưa bản export vault dạng rõ lên email, chat, công cụ chia sẻ tệp, ticket hỗ trợ hoặc thư mục tự động đồng bộ không được bảo vệ.
- Ghi khóa mã hóa, vật liệu dẫn xuất khóa hoặc pepper (nếu có) vào crash report hay dump dễ truy cập.

Nên **ghi theo danh sách cho phép**: sự kiện mở khóa thành công/thất bại, thời gian xử lý tổng hợp, loại lỗi đã kiểm soát và mã tham chiếu kỹ thuật; không log đầu vào bí mật. Bộ lọc ẩn trường nhạy cảm là biện pháp bổ sung vì có thể bỏ sót trường đổi tên, dữ liệu lồng nhau hoặc nội dung exception.

Khi chia sẻ mật khẩu cho đồng nghiệp, ưu tiên tính năng chia sẻ được kiểm soát của sản phẩm. Dù đã thu hồi quyền, người từng xem vẫn có thể giữ bản sao, nên cần **đổi mật khẩu hoặc thu hồi token** nếu không còn tin tưởng việc giữ bí mật.

## 9. Ứng phó các sự cố phổ biến

| Phát hiện | Hành động cần xem xét | Lý do |
| --- | --- | --- |
| Một website thông báo rò rỉ mật khẩu | Đổi mật khẩu ở website đó nếu có nguy cơ, kiểm tra các nơi từng dùng lại và phiên đáng ngờ | Mật khẩu riêng biệt giảm khả năng bị chiếm dây chuyền |
| Nhà cung cấp manager thông báo lộ bản mã vault | Xác định phạm vi, đánh giá KDF và độ mạnh master password, thực hiện hướng dẫn bảo mật phù hợp; xem xét đổi bí mật trọng yếu theo rủi ro | Bản mã có thể bị thử đoán ngoại tuyến tùy thiết kế |
| Master password có thể đã bị lộ | Xử lý nguyên nhân từ thiết bị hoặc phishing, đổi master password từ thiết bị đáng tin và đánh giá mật khẩu trong vault có thể bị lộ | Đổi master password không làm vô hiệu các mật khẩu website đã bị đọc |
| Mất thiết bị có kho đồng bộ | Thu hồi thiết bị/phiên nếu hỗ trợ, xác minh khóa màn hình và khả năng vault đang mở | Phiên đã mở có thể rủi ro hơn bản mã được khóa |
| Thiết bị bị nhiễm mã độc | Ngừng nhập bí mật trên máy, làm sạch/khôi phục hệ thống theo quy trình, đổi mật khẩu và thu hồi phiên liên quan từ thiết bị sạch | Malware có thể trích dữ liệu khi kho đã giải mã |
| Người từng được chia sẻ bí mật rời tổ chức | Thu hồi quyền, thay mật khẩu/token họ có thể đã truy cập | Gỡ quyền không thu hồi bản sao mật khẩu đã biết |

Đánh giá sự cố theo **loại dữ liệu thực sự lộ**, phạm vi quyền truy cập, thời gian tồn tại và khả năng đã có bản sao. Không nhập master password vào website được gửi kèm email “kiểm tra an ninh” hoặc yêu cầu bất thường từ người tự xưng là hỗ trợ.

## 10. Tự kiểm tra kiến thức và thực hành

**Câu 1.** Vì sao không thể chỉ lưu SHA-256 của mật khẩu dịch vụ trong vault rồi dùng để autofill?

**Giải thích:** Hash một chiều không cung cấp mật khẩu gốc để điền. Vault phải dùng mã hóa có thể giải mã khi được phép, trong khi máy chủ website nên dùng password hashing để xác minh.

**Câu 2.** Vault đã mã hóa và tài khoản đồng bộ bật MFA thì có thể dùng master password dễ đoán không?

**Giải thích:** Không. Nếu kẻ tấn công lấy bản mã và có thể thử master password ngoại tuyến, MFA của dịch vụ đồng bộ không nhất thiết giới hạn tốc độ thử. Cần master passphrase khó đoán và KDF phù hợp.

**Câu 3.** Dùng cùng mật khẩu phức tạp cho email, diễn đàn và ngân hàng nhưng lưu tất cả trong password manager có an toàn trước credential stuffing không?

**Giải thích:** Không. Manager không làm các bản sao mật khẩu trở nên độc lập. Cần thay bằng mật khẩu ngẫu nhiên, **riêng cho từng tài khoản**.

**Câu 4.** Password manager không tự điền ở một trang web. Có thể kết luận chắc chắn trang đó giả mạo không?

**Giải thích:** Không; có thể do cấu hình, tên miền khác hoặc cơ chế autofill. Tuy nhiên, đó là tín hiệu cần kiểm tra URL và không tự dán mật khẩu trước khi xác minh.

**Câu 5.** Đổi master password sau khi mã độc đã đọc kho đang mở có bảo vệ mọi tài khoản bên trong không?

**Giải thích:** Không. Kẻ tấn công có thể đã giữ mật khẩu hoặc token của dịch vụ. Cần khắc phục thiết bị, thu hồi phiên và đổi các bí mật có nguy cơ lộ.

### Checklist triển khai

- [ ] Mỗi website quan trọng dùng một mật khẩu ngẫu nhiên và duy nhất.
- [ ] Master passphrase khó đoán, không dùng lại, có phương án khôi phục được bảo vệ.
- [ ] Tài khoản đồng bộ và thiết bị có MFA/khóa màn hình, phần mềm được cập nhật.
- [ ] Đã hiểu cơ chế mã hóa vault, KDF, salt, các đường khôi phục và phạm vi truy cập nhà cung cấp.
- [ ] Autofill nhận diện đúng website/app; người dùng biết kiểm tra phishing.
- [ ] Export, backup, mã khôi phục và chia sẻ được bảo vệ, có quy trình thu hồi.
- [ ] Log, debug, APM và hỗ trợ khách hàng không ghi mật khẩu, token hay khóa.
- [ ] Có kế hoạch xử lý khi thiết bị, bản mã vault hoặc tài khoản dịch vụ bị lộ.

Password manager giúp người dùng **tạo và duy trì nhiều mật khẩu khó đoán**, còn password hashing giúp máy chủ **xác minh mà không giữ mật khẩu gốc**. Khi thiết kế hệ thống, cần đồng thời hỏi: “Nếu bảng hash website bị lộ, tài khoản khác có bị ảnh hưởng không?”, “Nếu bản mã vault bị lấy, master password và KDF bảo vệ đến đâu?” và “Nếu thiết bị đang mở khóa bị chiếm, những bí mật nào cần thu hồi?”.
