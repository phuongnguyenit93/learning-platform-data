# Password policy: chính sách mật khẩu an toàn và dễ sử dụng

## 1. Chính sách mật khẩu giải quyết vấn đề gì?

**Password policy** (chính sách mật khẩu) là tập hợp quy tắc về cách người dùng tạo, sử dụng, thay đổi và khôi phục mật khẩu, cùng những điều hệ thống phải làm để bảo vệ mật khẩu trong suốt vòng đời tài khoản. Một chính sách tốt vừa hạn chế các mật khẩu dễ đoán, vừa không buộc người dùng thực hiện hành vi khiến mật khẩu yếu đi.

Trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chính sách mật khẩu phải phối hợp với **password hashing có salt và chi phí tính toán thích hợp** (Argon2id, scrypt, bcrypt hoặc PBKDF2), quy trình xác minh mật khẩu, nâng cấp hash và bảo vệ luồng đăng nhập. Chính sách kiểm tra mật khẩu **không thay thế** các biện pháp kỹ thuật này: ngay cả một mật khẩu mạnh cũng có thể bị lộ qua phishing, malware hoặc log sai cách.

Hai mục tiêu chính:

1. **Chống đoán mật khẩu:** ngăn người dùng chọn mật khẩu phổ biến, bị lộ hoặc đoán được từ thông tin công khai; tăng khả năng chống tấn công trực tuyến và dò đoán ngoại tuyến khi database bị lộ.
2. **Hỗ trợ sử dụng an toàn:** cho phép mật khẩu dài, passphrase và trình quản lý mật khẩu; tránh các quy tắc gây phiền nhưng không tăng bảo mật, chẳng hạn ép thay mật khẩu định kỳ khi không có dấu hiệu bị lộ.

### Kẻ tấn công có thể làm gì?

| Kịch bản | Năng lực kẻ tấn công | Vai trò của password policy |
| --- | --- | --- |
| Đoán trực tuyến tại trang đăng nhập | Gửi mật khẩu thử qua API | Giảm mật khẩu dễ đoán; kết hợp giới hạn tốc độ và giám sát |
| Credential stuffing | Thử các cặp tài khoản/mật khẩu đã lộ ở dịch vụ khác | Khuyến khích mật khẩu riêng cho từng dịch vụ; kết hợp MFA/passkey và phát hiện đăng nhập bất thường |
| Database chứa hash bị rò rỉ | Thử ứng viên trực tiếp trên bản sao hash, không cần gọi API | Mật khẩu khó đoán giúp tăng công sức; hash chuyên dụng có chi phí cao mới làm mỗi phép thử tốn kém |
| Phishing, malware, đánh cắp session | Lấy trực tiếp mật khẩu hoặc quyền truy cập | Chính sách độ dài không tự ngăn được; cần MFA chống phishing, quản lý session và nhận diện gian lận |
| Lạm dụng quy trình quên mật khẩu | Chiếm email, đoán mã khôi phục hoặc lách MFA | Cần chính sách reset token, khôi phục danh tính và xác thực lại riêng |

Không có một «thang điểm độ mạnh» nào bảo đảm mật khẩu không bị đoán. Mức rủi ro phụ thuộc cách người dùng chọn mật khẩu, dữ liệu kẻ tấn công biết được, thuật toán lưu trữ và các lớp phòng vệ khác.

## 2. Quy tắc nền tảng: ưu tiên độ dài, tính khó đoán và tính duy nhất

### 2.1. Độ dài tối thiểu

Độ dài giúp tăng số lượng ứng viên nếu mật khẩu được chọn đủ khó dự đoán. Theo hướng dẫn NIST SP 800-63B, một mốc chính sách thường áp dụng là:

- **Ít nhất 15 ký tự** khi mật khẩu có thể được dùng như **yếu tố xác thực duy nhất**.
- **Ít nhất 8 ký tự** khi mật khẩu **chỉ** được dùng cùng các yếu tố xác thực bổ sung (MFA) trong mọi đường đăng nhập phù hợp.
- **Cho phép độ dài tối đa ít nhất 64 ký tự** để người dùng có thể dùng passphrase hoặc mật khẩu do trình quản lý tạo.

Đây là **mốc tối thiểu để thiết kế**, không phải cam kết mật khẩu đạt 15 ký tự thì chắc chắn mạnh. Dịch vụ có thể chọn mức tối thiểu 15 ký tự cho mọi tài khoản để chính sách thống nhất, nhất là khi MFA chưa bắt buộc trên mọi luồng xác thực.

Không nên giảm mức yêu cầu chỉ vì người dùng **có thể bật MFA**: hệ thống phải xem MFA có thực sự được cưỡng chế ở tất cả đường đăng nhập liên quan hay không. Nếu có ngoại lệ như đăng nhập ứng dụng cũ, reset qua kênh yếu hoặc «bỏ qua MFA», hãy đánh giá tài khoản theo đường yếu nhất.

### 2.2. Password và passphrase

**Password** có thể là chuỗi ký tự tùy ý, thường được trình quản lý mật khẩu sinh ngẫu nhiên. **Passphrase** là chuỗi dài gồm nhiều từ, dễ nhớ hơn đối với một số người dùng. Cả hai đều có thể an toàn **nếu được tạo khó đoán**.

| Kiểu | Ví dụ minh họa | Nhận xét |
| --- | --- | --- |
| Chuỗi ngẫu nhiên do password manager sinh | `g8V!rQ7n?5PaL2#x` | Tính khó đoán cao khi thực sự sinh bằng bộ sinh ngẫu nhiên phù hợp; không cần dễ nhớ |
| Passphrase từ các từ được chọn ngẫu nhiên | `vo-canh / bao-tang / mau-xanh / cua-so / dong-ho` | Dễ gõ/nhớ hơn; độ an toàn phụ thuộc danh sách từ, số từ và cách chọn ngẫu nhiên |
| Câu văn quen thuộc | `ToiYeuGiaDinhCuaMinh2026` | Dài nhưng có thể dự đoán theo câu thường gặp hoặc thông tin cá nhân |
| Mật khẩu «đáp ứng đủ loại ký tự» | `Password@1234` | Có hoa, thường, số, ký tự đặc biệt nhưng vẫn rất phổ biến, dễ đoán |

*Các chuỗi trên chỉ để phân tích, không nên sử dụng làm mật khẩu thật.*

Một passphrase gồm nhiều từ **do người dùng tự chọn theo một câu có nghĩa** không tự động an toàn chỉ vì dài. Kẻ tấn công có thể dùng từ điển, cụm từ phổ biến, nội dung mạng xã hội và biến thể có quy luật. Nếu dùng passphrase từ danh sách từ, hãy chọn các từ **độc lập và ngẫu nhiên**, có đủ số lượng từ cho mức rủi ro cần bảo vệ.

Ví dụ lý thuyết: nếu mỗi từ được chọn độc lập, đồng xác suất từ danh sách 7.776 từ, năm từ có khoảng `5 × log₂(7776) ≈ 64,6 bit` entropy. Con số này **chỉ đúng khi quy trình chọn thật sự ngẫu nhiên**; nó không áp dụng cho năm từ tự nghĩ ra theo một câu dễ nhớ.

### 2.3. Mật khẩu phải khác nhau giữa các dịch vụ

Khi dịch vụ A bị lộ mật khẩu, kẻ tấn công có thể thử lại trên dịch vụ B. Không có thuật toán hash nào của B ngăn được đăng nhập nếu người dùng dùng **cùng mật khẩu** và không có lớp bảo vệ khác.

Chính sách nên khuyến khích người dùng sử dụng **trình quản lý mật khẩu** để sinh và lưu mật khẩu riêng cho từng tài khoản. Trình duyệt hoặc password manager cần được phép tự động điền, dán mật khẩu và tạo mật khẩu mới. Cấm dán mật khẩu hoặc chặn trình quản lý thường làm người dùng quay về mật khẩu ngắn, dễ nhớ và tái sử dụng.

## 3. Nên yêu cầu và không nên yêu cầu những gì?

| Thành phần chính sách | Khuyến nghị | Vì sao? |
| --- | --- | --- |
| **Độ dài tối thiểu** | Đặt mốc theo mô hình xác thực; ưu tiên 15 ký tự nếu dùng mật khẩu đơn yếu tố | Giảm khả năng chọn mật khẩu ngắn |
| **Độ dài tối đa** | Cho phép ít nhất 64 ký tự; nếu có trần, đặt đủ rộng và công bố rõ | Hỗ trợ passphrase, password manager, tránh cắt âm thầm |
| **Ký tự được phép** | Hỗ trợ khoảng trắng, ký tự in được và Unicode khi hệ thống có thể xử lý nhất quán | Không làm giảm khả năng chọn mật khẩu mạnh |
| **Danh sách chặn** | Từ chối mật khẩu phổ biến, có trong dữ liệu rò rỉ, dễ đoán hoặc có tính liên hệ trực tiếp | Chặn các ứng viên kẻ tấn công thường thử đầu tiên |
| **Quy tắc thành phần** | **Không ép** đồng thời có chữ hoa, chữ thường, số và ký hiệu | Người dùng thường đáp ứng theo mẫu đoán được như thêm `1!` |
| **Đổi mật khẩu định kỳ** | **Không ép đổi theo lịch** nếu không có bằng chứng lộ/chiếm quyền | Dễ tạo ra mật khẩu có mẫu lặp và làm tăng gánh nặng |
| **Đổi khi có sự cố** | Buộc đặt lại khi có bằng chứng mật khẩu đã lộ hoặc tài khoản bị xâm nhập | Xử lý rủi ro thực tế |
| **Gợi ý mật khẩu và câu hỏi bảo mật** | Không dùng lời gợi ý tiết lộ mật khẩu hoặc câu hỏi dễ tìm câu trả lời | Tránh tạo đường đoán hoặc đường khôi phục yếu |
| **Dán và tự động điền** | Cho phép; hỗ trợ các thuộc tính autocomplete thích hợp | Tăng khả năng dùng mật khẩu duy nhất và mạnh |
| **Hiển thị/ẩn mật khẩu** | Cho phép người dùng chủ động xem để sửa lỗi gõ; mặc định che nội dung khi phù hợp | Giảm lỗi nhập mà không buộc lưu trữ kém an toàn |

Ví dụ một chính sách **không tốt**:

> Mật khẩu phải đúng 8–12 ký tự, gồm chữ hoa, chữ thường, số và ký tự đặc biệt; không được có dấu cách; không được dán; phải đổi 30 ngày một lần.

Chính sách này khiến passphrase dài và mật khẩu ngẫu nhiên khó dùng; người dùng dễ hình thành mẫu như `MuaDong2026!` rồi tăng số sau mỗi lần đổi.

Ví dụ một chính sách **phù hợp hơn**:

> Hãy dùng mật khẩu riêng cho tài khoản này, dài ít nhất 15 ký tự. Bạn có thể dùng khoảng trắng, ký tự Unicode hoặc trình quản lý mật khẩu. Hệ thống sẽ từ chối mật khẩu quá phổ biến hay đã xuất hiện trong dữ liệu rò rỉ. Chỉ cần đổi mật khẩu khi bạn muốn hoặc khi có dấu hiệu không an toàn.

Nội dung hiển thị nên được điều chỉnh theo chính sách thực tế của sản phẩm, không sao chép nguyên văn nếu hệ thống chưa hỗ trợ Unicode hoặc đang dùng bước xác thực khác.

## 4. Danh sách chặn mật khẩu yếu và bị lộ

Chỉ dựa vào số ký tự là chưa đủ. `123456789012345` dài 15 ký tự nhưng dễ bị thử. Một danh sách từ chối có thể chứa:

- Các mật khẩu phổ biến và những biến thể có quy luật rõ ràng.
- Mật khẩu đã xuất hiện trong các tập dữ liệu rò rỉ đáng tin cậy.
- Chuỗi có liên hệ trực tiếp với dịch vụ, tên tài khoản, địa chỉ email hoặc ngữ cảnh cá nhân nếu thông tin đó dễ suy đoán.
- Các chuỗi mẫu từ hướng dẫn nội bộ, tài liệu demo hoặc mật khẩu mặc định.

Việc kiểm tra nên xảy ra **ở bước tạo, đổi hoặc đặt lại mật khẩu**, trước khi lưu hash mới. Nếu dữ liệu blocklist được lưu cục bộ, bảo vệ tập dữ liệu và kiểm soát cập nhật; nếu tra cứu bên ngoài, không gửi mật khẩu rõ của người dùng cho nhà cung cấp không đáng tin cậy. Có thể sử dụng các cơ chế tra cứu bảo vệ riêng tư, nhưng cần đánh giá giới hạn của từng thiết kế.

Một danh sách chặn hiệu quả cần tập trung vào các mật khẩu **khả năng bị thử cao**, không nên chặn tất cả từ điển một cách máy móc. Ví dụ một passphrase nhiều từ ngẫu nhiên có thể chứa các từ phổ biến nhưng tổng thể vẫn khó đoán.

Khi mật khẩu bị từ chối, thông báo rõ **cách cải thiện** mà không tiết lộ nội dung mật khẩu trên log hoặc phản hồi của hệ thống:

> Mật khẩu này quá phổ biến hoặc đã xuất hiện trong dữ liệu bị lộ. Hãy chọn một mật khẩu khác, riêng cho tài khoản này.

Đừng dùng quy tắc kiểm tra ngây thơ như chỉ tìm substring `password` bên trong mọi passphrase: nhiều quy tắc đơn giản tạo tỷ lệ từ chối sai và không tương quan tốt với rủi ro thực tế.

## 5. Unicode, khoảng trắng, độ dài tính theo ký tự hay byte

Một người dùng có thể tạo passphrase tiếng Việt có dấu, dấu cách hoặc emoji. Ứng dụng cần quyết định **cách xử lý đầu vào ổn định từ lúc đăng ký tới lúc đăng nhập**.

Các nguyên tắc triển khai:

1. **Không tự động bỏ dấu, chuyển chữ hoa thành chữ thường hoặc xóa khoảng trắng** của mật khẩu. Các thao tác này làm nhiều mật khẩu khác nhau bị coi là một và có thể khiến người dùng không đăng nhập được.
2. Nếu dùng Unicode normalization (ví dụ **NFC**), phải chọn một chiến lược rõ ràng và áp dụng nhất quán trước khi **hash và verify**. Không thay đổi quy tắc normalization của tài khoản cũ mà thiếu lộ trình tương thích.
3. Phân biệt **ký tự người dùng nhìn thấy**, Unicode code point, UTF-8 byte và cách đếm của ngôn ngữ lập trình. Một emoji hoặc ký tự có dấu có thể chiếm nhiều byte và có thể gồm nhiều code point.
4. Xác định giới hạn đầu vào hợp lý để ngăn tiêu thụ CPU/RAM cực đoan, nhưng **không cắt mật khẩu âm thầm**. Khi vượt giới hạn, trả lỗi rõ ràng ở bước tạo mật khẩu.
5. Đừng dùng giới hạn byte của thư viện làm trần độ dài UI một cách mù quáng: **bcrypt truyền thống thường chỉ xử lý 72 byte đầu vào**. Cần kiểm tra thư viện, encoding, chính sách đầu vào và phương án chuyển đổi trước khi áp dụng bcrypt cho mật khẩu Unicode/dài.

Ví dụ:

```text
Một số chuỗi nhìn giống nhau có biểu diễn Unicode khác nhau.
Tiếng Việt có dấu có thể chiếm nhiều byte UTF-8 hơn số ký tự hiển thị.
Mật khẩu chứa một dấu cách đầu/cuối phải được kiểm tra nhất quán,
không tự ý gọi trim() tại trang đăng nhập.
```

Khi hệ thống chuyển từ bcrypt sang Argon2id, hãy cho phép độ dài lớn hơn, nhưng không giả định toàn bộ mật khẩu cũ đều có thể kiểm chứng bằng quy tắc mới. Phải duy trì bộ xác minh cũ đúng chuẩn cho đến khi đăng nhập hợp lệ hoặc reset thành công, rồi mới tạo hash mới theo cấu hình hiện tại.

## 6. Password policy được áp dụng ở đâu trong vòng đời tài khoản?

```mermaid
flowchart TD
    A["Đăng ký / Đổi / Reset mật khẩu"] --> B["Kiểm tra độ dài và blocklist"]
    B --> C{"Đạt chính sách?"}
    C -->|Không| D["Giải thích lý do để người dùng chọn lại"]
    C -->|Có| E["Hash bằng thuật toán chuyên dụng + salt riêng"]
    E --> F["Chỉ lưu password_hash và metadata cần thiết"]
    F --> G["Đăng nhập"]
    G --> H["Verify với hash và tham số đã lưu"]
    H --> I{"Xác minh thành công?"}
    I -->|Không| J["Lỗi chung, rate limit và giám sát"]
    I -->|Có| K["MFA và cấp phiên theo chính sách"]
    K --> L{"Hash cần nâng cấp?"}
    L -->|Có| M["Rehash mật khẩu vừa xác minh"]
    L -->|Không| N["Giữ hash hiện tại"]
```

### 6.1. Khi đăng ký tài khoản

Hệ thống kiểm tra mật khẩu người dùng chọn **trước khi tạo hash**, rồi sinh salt riêng và lưu hash. Phản hồi cần giải thích lỗi độ dài hoặc blocklist. Chỉ lưu thông tin cần thiết; không lưu mật khẩu rõ vào request log, analytics, tracing, event queue hoặc email.

Trình duyệt nên hỗ trợ password manager:

```html
<label for="new-password">Mật khẩu mới</label>
<input id="new-password"
       name="new_password"
       type="password"
       autocomplete="new-password"
       minlength="15"
       spellcheck="false">
```

Đây chỉ là **hỗ trợ giao diện**. `minlength` không có giá trị bảo vệ server; backend vẫn phải thực hiện kiểm tra đầy đủ. Không áp dụng `minlength="15"` nếu chính sách hiện hành của tài khoản cho phép mốc khác và giao diện chưa thống nhất.

### 6.2. Khi đăng nhập

Ứng dụng cần **xác minh mật khẩu đã lưu**, không áp dụng lại toàn bộ quy tắc tạo mật khẩu mới để từ chối người dùng trước khi verify. Một tài khoản cũ có mật khẩu ngắn có thể vẫn cần được xác minh để được hướng dẫn nâng cấp an toàn.

Nếu xác minh thành công:

- Kiểm tra MFA hoặc phương thức xác thực khác theo chính sách.
- Tạo session an toàn, thực hiện đánh giá rủi ro và ghi log sự kiện **không chứa mật khẩu**.
- Nếu tham số hash đã cũ, tạo hash mới từ mật khẩu vừa được xác minh thành công, với salt mới, và cập nhật nguyên tử để tránh ghi đè thay đổi đồng thời.
- Nếu phải đổi mật khẩu vì có bằng chứng bị lộ hoặc tài khoản bị chiếm, đưa người dùng vào luồng đổi/reset có xác thực phù hợp.

**Online rate limit** giúp hạn chế số lần gọi API đăng nhập; nó **không** giới hạn số phép thử khi kẻ tấn công đã có database hash và dò đoán ngoại tuyến. Vì vậy chất lượng mật khẩu và cấu hình hashing phải cùng được chú trọng.

### 6.3. Khi người dùng đổi mật khẩu

Một phiên đang hoạt động có thể bị đánh cắp. Vì vậy thao tác đổi mật khẩu là hành động nhạy cảm: cần xác thực lại bằng mật khẩu hiện tại hoặc một cơ chế mạnh tương đương, bảo vệ CSRF khi dùng cookie, xử lý session sau thay đổi và thông báo tới kênh đáng tin cậy.

Mật khẩu **mới** phải đáp ứng chính sách hiện tại; mật khẩu **cũ** chỉ cần xác minh đúng theo cách hệ thống đang lưu, kể cả khi yếu hơn chính sách mới. Tránh tự động đặt mật khẩu mới bằng giá trị mặc định hoặc gửi mật khẩu mới qua email.

### 6.4. Khi người dùng quên mật khẩu

Không có «giải mã hash để gửi lại mật khẩu cũ». Hệ thống phải xác minh quyền khôi phục bằng token ngẫu nhiên, một lần, giới hạn thời gian và gửi tới kênh đã xác minh; sau đó kiểm tra mật khẩu mới và lưu hash mới. Token reset cũng cần được bảo vệ khỏi lộ qua log, đường dẫn hoặc bên thứ ba.

Khôi phục mật khẩu không tự động gỡ MFA. Nếu mất cả MFA hoặc kênh khôi phục, cần quy trình xác minh danh tính phù hợp, tránh dùng câu hỏi bảo mật dễ suy đoán làm phương án thay thế.

## 7. Ví dụ hiện thực backend: kiểm tra chính sách và hashing

Ví dụ Python dưới đây minh họa việc **tách quy tắc tạo mật khẩu khỏi phép xác minh hash**. Sử dụng thư viện `argon2-cffi` cho Argon2id; bộ kiểm tra blocklist được truyền vào như một hàm để ứng dụng tự quản lý dữ liệu chặn phù hợp.

```python
from collections.abc import Callable
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

ph = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB: 64 MiB, chỉ là ví dụ cần benchmark
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


def normalize_password(value: str) -> str:
    # Thống nhất NFC tại cả lúc tạo hash và verify.
    # Không trim(), lower(), casefold() hoặc loại bỏ dấu cách.
    return unicodedata.normalize("NFC", value)


def validate_new_password(
    raw_password: str,
    *,
    mfa_enforced: bool,
    is_blocklisted: Callable[[str], bool],
) -> list[str]:
    value = normalize_password(raw_password)
    min_length = 8 if mfa_enforced else 15
    errors: list[str] = []

    if len(value) < min_length:
        errors.append(f"Mật khẩu cần ít nhất {min_length} ký tự.")

    # Giới hạn vận hành đủ rộng; hỗ trợ ít nhất 64 ký tự.
    if len(value) > 256:
        errors.append("Mật khẩu vượt quá giới hạn 256 ký tự.")

    # Hàm này chỉ kiểm tra mật khẩu phổ biến/bị lộ, không log đối số.
    if is_blocklisted(value):
        errors.append("Mật khẩu quá phổ biến hoặc đã bị lộ.")

    return errors


def create_password_hash(
    raw_password: str,
    *,
    mfa_enforced: bool,
    is_blocklisted: Callable[[str], bool],
) -> str:
    errors = validate_new_password(
        raw_password,
        mfa_enforced=mfa_enforced,
        is_blocklisted=is_blocklisted,
    )
    if errors:
        raise ValueError("; ".join(errors))

    return ph.hash(normalize_password(raw_password))


def verify_existing_password(
    stored_hash: str, candidate: str
) -> bool:
    # Không gọi validate_new_password() ở đây:
    # tài khoản cũ có thể dùng chính sách tạo mật khẩu khác.
    try:
        return ph.verify(stored_hash, normalize_password(candidate))
    except (VerificationError, InvalidHashError):
        return False
```

**Giới hạn của ví dụ:** `mfa_enforced` phải do **backend xác định** sau khi kiểm tra cấu hình xác thực và mọi đường đăng nhập của tài khoản, tuyệt đối không tin cờ do client gửi lên. `is_blocklisted` là hàm do ứng dụng cung cấp, cần xử lý chính sách so khớp và bảo mật dữ liệu. Tham số Argon2id phải đo trên hạ tầng thực tế, tính cả số yêu cầu xác minh đồng thời và khả năng gây cạn RAM. Code này không bao gồm lưu database, xử lý concurrency, CSRF, session hoặc rate limiting.

Việc chuẩn hóa Unicode phải được quyết định **trước khi triển khai**. Nếu hash cũ được tạo từ byte đầu vào chưa chuẩn hóa, phải xác minh hash cũ bằng đúng quy tắc đã dùng ban đầu rồi nâng cấp sau khi thành công; áp dụng NFC ngay cho tất cả dữ liệu cũ có thể khiến mật khẩu trước đây hợp lệ bị từ chối.

Khi người dùng đăng nhập thành công, có thể dùng `ph.check_needs_rehash(stored_hash)` để xác định hash còn phù hợp với tham số hiện tại hay không. Nếu cần, gọi `ph.hash(normalize_password(candidate))` để tạo hash mới rồi cập nhật theo điều kiện hash cũ chưa thay đổi. **Không thể tự nâng cấp toàn bộ hash ngoại tuyến mà không biết mật khẩu thật**.

## 8. Lưu trữ mật khẩu là trách nhiệm tách biệt với policy giao diện

Các quy tắc ở giao diện cần được hỗ trợ bằng lưu trữ và xác minh đúng:

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| **Argon2id** | Thuật toán memory-hard, lựa chọn ưu tiên phổ biến cho hệ thống mới | Chọn bộ nhớ, lượt tính và mức song song theo benchmark |
| **scrypt** | Thuật toán memory-hard thay thế | Hiệu chỉnh `N`, `r`, `p` và chi phí RAM/CPU |
| **bcrypt** | Dùng rộng rãi trong hệ thống hiện có | Kiểm tra giới hạn 72 byte, xử lý Unicode và kế hoạch nâng cấp |
| **PBKDF2-HMAC** | Phù hợp một số môi trường cần tương thích/chuẩn mật mã cụ thể | Số vòng lặp cần theo hướng dẫn cập nhật; không memory-hard như Argon2id |
| **Salt** | Dữ liệu ngẫu nhiên riêng cho từng mật khẩu, giảm khả năng dùng lại kết quả tính sẵn | Salt được lưu công khai cùng hash, không cần giữ bí mật |
| **Pepper (tùy chọn)** | Bí mật bổ sung nằm ngoài database | Cần quản lý secret, xoay vòng và kế hoạch khôi phục khi mất/lộ pepper |

Một ví dụ chuỗi hash Argon2id có định dạng gồm thuật toán, tham số, salt và hash:

```text
$argon2id$v=19$m=65536,t=3,p=1$[salt-base64]$[hash-base64]
```

Chuỗi trên là **minh họa định dạng**, không phải giá trị hash hợp lệ để kiểm thử. Ứng dụng không cần lưu mật khẩu gốc hoặc tự «mã hóa mật khẩu» có thể giải mã. Khi kiểm tra, thư viện đọc tham số và salt từ chuỗi hash đã lưu, tính lại với mật khẩu người dùng vừa nhập và xác minh kết quả.

SHA-256/MD5 hoặc các hash nhanh thông thường **không phù hợp để lưu mật khẩu con người** nếu sử dụng độc lập, kể cả khi có salt. Chúng được thiết kế cho mục tiêu khác và có thể bị thử rất nhanh khi hash bị đánh cắp.

### Độ dài mật khẩu và phòng chống từ chối dịch vụ

Hash mật khẩu có chi phí cao cũng là tài nguyên mà kẻ tấn công có thể lạm dụng bằng các yêu cầu đăng nhập đồng thời. Để cân bằng, đặt giới hạn kích thước đầu vào đủ rộng nhưng hữu hạn, giới hạn số phép xác minh đồng thời, rate limit và giám sát CPU/RAM. Đừng đặt một giới hạn quá nhỏ làm passphrase bị cấm; cũng đừng âm thầm cắt byte rồi hash, vì hai mật khẩu khác nhau có thể bị coi là giống nhau.

## 9. Soạn chính sách cho sản phẩm: cấu hình tham khảo

Giả sử một nền tảng học tập có học viên, giảng viên và quản trị viên. Một bộ yêu cầu có thể viết thành tiêu chí kiểm tra được:

| ID | Yêu cầu sản phẩm | Cách xác minh |
| --- | --- | --- |
| P-01 | Mật khẩu mới dài ít nhất 15 ký tự với đường đăng nhập chỉ dùng mật khẩu | 14 ký tự bị từ chối; 15 ký tự hợp lệ được xét tiếp |
| P-02 | Cho phép tối thiểu 64 ký tự, khoảng trắng và Unicode | Passphrase 64+ ký tự có dấu và khoảng trắng được xử lý nhất quán |
| P-03 | Không yêu cầu đủ bốn loại ký tự | Passphrase dài chỉ gồm chữ và dấu cách vẫn có thể hợp lệ |
| P-04 | Chặn mật khẩu phổ biến/bị lộ | Mật khẩu blocklist bị từ chối cả khi dài |
| P-05 | Cho phép dán, tự điền và trình quản lý mật khẩu | Thử trên trình duyệt, thiết bị di động và extension |
| P-06 | Không cưỡng bức đổi mật khẩu theo chu kỳ nếu không có sự cố | Không có bộ đếm ngày làm mật khẩu tự hết hạn vô cớ |
| P-07 | Đăng nhập cũ vẫn verify theo cấu hình hash lịch sử | Hash legacy xác minh đúng; nâng cấp sau login thành công |
| P-08 | Lưu hash bằng thuật toán chuyên dụng và salt riêng | Hai tài khoản cùng mật khẩu không sinh cùng chuỗi hash |
| P-09 | Có rate limit, chống liệt kê tài khoản, giám sát bất thường | Đăng nhập thất bại nhiều lần bị điều tiết; phản hồi không lộ tài khoản |
| P-10 | Reset mật khẩu dùng token an toàn và không lách MFA | Token hết hạn/dùng lại bị chặn; reset không tự xóa MFA |
| P-11 | Mật khẩu không xuất hiện trong log, analytics hoặc email | Kiểm tra log và luồng sự kiện trong môi trường kiểm thử |
| P-12 | Quản trị viên và tài khoản quyền cao cần xác thực mạnh | MFA/passkey và xác thực lại cho thao tác nhạy cảm |

Nếu sản phẩm bắt buộc MFA chống phishing cho toàn bộ tài khoản và mọi đường đăng nhập, nhóm thiết kế có thể đánh giá chính sách tối thiểu 8 ký tự theo hướng dẫn áp dụng. Tuy nhiên, **chính sách nhất quán 15 ký tự** thường dễ kiểm chứng hơn khi hệ thống còn nhiều khách hàng và ứng dụng cũ. Mọi ngoại lệ cần có lý do, phạm vi và kiểm thử rõ ràng.

### Ví dụ thông báo cho người dùng

Khi tạo mật khẩu:

> Sử dụng mật khẩu riêng cho tài khoản này, dài từ 15 ký tự. Bạn có thể dùng nhiều từ, dấu cách, tiếng Việt có dấu hoặc trình quản lý mật khẩu. Hệ thống sẽ từ chối mật khẩu đã bị lộ hoặc quá phổ biến.

Khi đăng nhập thất bại:

> Không thể đăng nhập bằng thông tin đã cung cấp. Hãy kiểm tra lại hoặc dùng chức năng khôi phục tài khoản.

Khi cần đổi vì nguy cơ bị lộ:

> Để bảo vệ tài khoản, bạn cần đặt mật khẩu mới. Hãy chọn mật khẩu chưa dùng ở dịch vụ khác; nếu có thể, hãy bật MFA hoặc dùng passkey.

Thông báo cần **hữu ích nhưng không lộ** tài khoản có tồn tại hay không và không phản chiếu mật khẩu người dùng vừa nhập.

## 10. Tình huống phân tích và câu hỏi tự kiểm tra

Một dịch vụ đang dùng chính sách: mật khẩu 8–16 ký tự, bắt buộc chữ hoa/chữ thường/số/ký hiệu, thay đổi mỗi 60 ngày, không được dán. Cơ sở dữ liệu lưu `bcrypt` với cost cũ. Một học viên muốn dùng passphrase 45 ký tự; một quản trị viên dùng cùng mật khẩu ở nhiều dịch vụ.

**Phân tích:**

1. Học viên bị ép rút ngắn passphrase; đây là giới hạn cần sửa. Hệ thống nên chấp nhận tối thiểu 64 ký tự, hỗ trợ khoảng trắng và Unicode phù hợp.
2. Quy tắc đủ loại ký tự và đổi 60 ngày có thể khuyến khích mẫu mật khẩu dễ dự đoán; nên thay bằng độ dài, blocklist và đổi khi có nguy cơ thực.
3. Cấm dán làm trình quản lý mật khẩu khó hoạt động, tăng nguy cơ tái sử dụng mật khẩu. Nên cho phép dán và tự điền.
4. Với bcrypt cũ, phải kiểm tra giới hạn byte, cost và kế hoạch chuyển sang Argon2id hoặc cấu hình phù hợp khác; tăng policy UI **không tự làm hash cũ mạnh hơn**.
5. Quản trị viên dùng lại mật khẩu vẫn có nguy cơ credential stuffing; cần mật khẩu riêng, MFA chống phishing và giám sát.

### Câu hỏi tự kiểm tra

1. Vì sao `Password@1234` không trở thành mật khẩu mạnh chỉ vì có đủ bốn loại ký tự?
2. Khi nào mức tối thiểu 8 ký tự có thể được cân nhắc, và vì sao không nên dựa vào cờ MFA do client gửi?
3. Vì sao passphrase dài gồm những từ người dùng tự chọn theo một câu quen thuộc có thể dễ đoán hơn passphrase sinh ngẫu nhiên?
4. Vì sao server cần kiểm tra blocklist ở bước đổi mật khẩu nhưng không được từ chối đăng nhập ngay chỉ vì mật khẩu cũ hiện không đạt policy?
5. Salt giúp gì khi hai người chọn cùng mật khẩu, và vì sao salt không thay thế Argon2id?
6. Vì sao `bcrypt` có thể tạo vấn đề khi người dùng nhập passphrase Unicode dài?
7. Vì sao giới hạn tốc độ đăng nhập không ngăn trực tiếp việc dò đoán hash trên bản sao database?
8. Nếu thay chính sách Unicode normalization, phải lưu ý điều gì với các hash đã tạo từ trước?

**Ghi nhớ:** một password policy tốt ưu tiên **độ dài đủ lớn, mật khẩu khó đoán, không tái sử dụng, blocklist và trải nghiệm tương thích password manager**. Nền tảng bảo mật còn cần **password hashing chuyên dụng với salt và chi phí phù hợp**, MFA, giới hạn thử đăng nhập và luồng khôi phục an toàn. Không nên biến «mạnh» thành một bộ quy tắc ký tự hình thức.

### Tài liệu tham khảo

- NIST, [Digital Identity Guidelines — Authentication and Authenticator Management (SP 800-63B)](https://pages.nist.gov/800-63-4/sp800-63b.html) — yêu cầu và khuyến nghị về memorized secrets, độ dài, blocklist và xử lý đầu vào.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — lựa chọn chính sách mật khẩu, chống brute force, xác thực lại và MFA.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, scrypt, bcrypt, PBKDF2, salt, pepper và tham số chi phí.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — yêu cầu khôi phục và đặt lại mật khẩu.
