# Cho phép khoảng trắng trong mật khẩu và passphrase

> **Chương:** Mật khẩu và passphrase
>
> **Phạm vi:** `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING` — thiết kế chính sách mật khẩu giúp người dùng tạo bí mật đủ mạnh, đồng thời lưu và xác minh chúng bằng password hashing an toàn trước dò đoán ngoại tuyến. Bài này tập trung vào quyết định **cho phép khoảng trắng** và hệ quả của quyết định đó đối với giao diện, kiểm tra đầu vào, thuật toán hash và đăng nhập.

## 1. Vì sao một mật khẩu cần được phép có khoảng trắng?

Khi nghe từ *mật khẩu*, nhiều người nghĩ tới một chuỗi ký tự ngắn không có dấu cách, chẳng hạn `X7!qP2#v`. Trong thực tế, người dùng cũng có thể chọn một **passphrase** — cụm từ gồm nhiều từ được ngăn cách bởi khoảng trắng, dễ đọc, dễ nhớ và có thể dài hơn:

```text
Mật khẩu ngắn: X7!qP2#v
Passphrase:     giac mo xanh vuon troi mua
```

Hai chuỗi trên chỉ là ví dụ minh họa, không dùng làm mật khẩu thật. Passphrase **không tự động mạnh hơn** chỉ vì có nhiều từ: các câu nổi tiếng, lời bài hát, mẫu quen thuộc hoặc từ ngữ dễ dự đoán vẫn có thể bị đoán bằng từ điển. Tuy nhiên, **cho phép khoảng trắng** giúp người dùng tự do tạo mật khẩu dài và đa dạng mà không phải thay những dấu cách tự nhiên bằng ký tự đặc biệt khó nhớ.

Điều cần hiểu rõ là **khoảng trắng là một phần của mật khẩu**, tương tự chữ cái, chữ số hoặc dấu câu. Hệ thống không được tự ý bỏ khoảng trắng hay gộp nhiều khoảng trắng thành một khi nhận, lưu hash hoặc xác minh mật khẩu.

### Mục tiêu thiết kế

- Cho phép ký tự dấu cách thông thường `U+0020` trong mật khẩu, bao gồm **giữa các từ, ở đầu, ở cuối và nhiều dấu cách liên tiếp**.
- Bảo toàn chính xác giá trị người dùng đã đặt qua các luồng đăng ký, đăng nhập, đổi và đặt lại mật khẩu.
- Quy định rõ cách xử lý các loại *whitespace* khác như tab, xuống dòng hoặc dấu cách Unicode đặc biệt; không đồng nhất tất cả thành một mà không thông báo.
- Tiếp tục dùng **Argon2id hoặc thuật toán password hashing chuyên dụng** để lưu mật khẩu; cho phép dấu cách không thay thế salt, chi phí tính toán, giới hạn tốc độ và MFA.

## 2. “Khoảng trắng” là ký tự nào?

Trong giao diện, nhiều ký tự nhìn giống khoảng trắng nhưng có mã Unicode khác nhau. Một chính sách dễ triển khai cần phân biệt chúng.

| Ký tự | Cách biểu diễn | Quy tắc đề xuất | Lý do |
| --- | --- | --- | --- |
| Dấu cách thường | `U+0020`, ký tự ` ` | **Chấp nhận** ở mọi vị trí và giữ nguyên số lượng. | Là dấu cách người dùng nhập bằng phím Space, phù hợp với passphrase. |
| Dấu cách không ngắt dòng | `U+00A0` (NBSP) | Nếu ứng dụng hỗ trợ Unicode, xác định rõ việc chấp nhận và **không âm thầm đổi thành `U+0020`**. | Khi sao chép từ tài liệu/web, hai ký tự trông gần giống nhau nhưng chuỗi byte khác nhau. |
| Dấu cách Unicode khác | Chẳng hạn `U+2003` (EM SPACE) | Áp dụng chính sách Unicode nhất quán; không tự gộp về một dấu cách thường. | Tránh đăng ký và đăng nhập xử lý khác nhau. |
| Tab | `U+0009`, `\t` | Không bắt buộc chấp nhận như dấu cách; nếu cấm, cần kiểm tra và báo lỗi rõ. | Là ký tự điều khiển; trình duyệt có thể dùng Tab để chuyển trường nhập. |
| Xuống dòng | `U+000A`, `\n` và `U+000D`, `\r` | Có thể từ chối theo chính sách đầu vào; không tự cắt/xóa rồi tiếp tục. | Trường mật khẩu HTML thông thường không được thiết kế để nhập nhiều dòng. |

**Phạm vi tối thiểu quan trọng nhất:** dấu cách thường `U+0020` phải được phép xuất hiện trong mật khẩu. Điều này không có nghĩa mọi ký tự Unicode được phân loại là *whitespace* đều phải được xem là tương đương nhau.

Ví dụ, bốn mật khẩu sau là **bốn chuỗi khác nhau**:

```text
"mua tren pho"      # Một dấu cách giữa các từ
"mua  tren pho"     # Hai dấu cách liên tiếp giữa "mua" và "tren"
" mua tren pho"     # Có thêm một dấu cách đầu chuỗi
"mua tren pho "     # Có thêm một dấu cách cuối chuỗi
```

Nếu hệ thống chấp nhận cả bốn, mỗi chuỗi phải được hash và xác minh theo **đúng giá trị của chính nó**. Không được biến chúng thành cùng chuỗi bằng lệnh `trim()`, `strip()` hoặc thay thế khoảng trắng hàng loạt.

## 3. Không `trim` mật khẩu: lỗi phổ biến từ giao diện tới máy chủ

Với email hoặc tên hiển thị, ứng dụng thường loại bỏ khoảng trắng vô ý ở hai đầu. Thói quen ấy **không phù hợp với trường mật khẩu**: một ký tự bị loại bỏ sẽ thay đổi bí mật mà người dùng đang sử dụng.

```javascript
// SAI: thay đổi bí mật trước khi tạo hash hoặc xác minh.
const password = request.body.password.trim();

// SAI: gộp những dấu cách liên tiếp thành một dấu cách.
const password2 = request.body.password.replace(/\s+/g, " ");

// SAI: loại bỏ mọi whitespace, khiến passphrase bị biến dạng.
const password3 = request.body.password.replace(/\s/g, "");

// ĐÚNG: kiểm tra kiểu dữ liệu, rồi giữ nguyên chuỗi ký tự.
const rawPassword = request.body.password;
if (typeof rawPassword !== "string") {
  throw new Error("Password must be a string");
}
// Chuyển nguyên rawPassword tới bước kiểm tra chính sách và hash/verify.
```

Lỗi có thể xuất hiện ở nhiều tầng của hệ thống:

| Tầng | Sai sót cần tránh | Cách làm đúng |
| --- | --- | --- |
| Form trên web/mobile | Gọi `.trim()` trong `onChange`, `onBlur` hoặc trước khi submit. | Truyền đúng giá trị của input; cho phép nhập và dán dấu cách. |
| API/request validation | Dùng schema có `.trim()`, `.transform(v => v.trim())`, quy tắc “không có whitespace”. | Kiểm tra **kiểu, độ dài và các ký tự thực sự bị cấm** mà không thay đổi giá trị. |
| Lớp xác thực | Dùng `password.split(' ').join('')` hoặc chuẩn hóa khác giữa đăng ký và đăng nhập. | Cùng chính sách xử lý đầu vào cho mọi luồng; `verify` nhận nguyên mật khẩu ứng viên. |
| Di chuyển công nghệ | Chuyển sang thuật toán hash mới rồi tự động gộp khoảng trắng. | Giữ nguyên cách diễn giải chuỗi của các tài khoản cũ; chỉ rehash từ mật khẩu đã xác minh. |
| Logging/telemetry | Ghi mật khẩu gốc khi điều tra lỗi khoảng trắng. | Dùng mã lỗi và số đo tổng hợp; không ghi mật khẩu, hash hay chuỗi đã che một phần. |

Việc **từ chối một ký tự đầu vào** theo chính sách công khai khác với việc **âm thầm sửa mật khẩu**. Nếu hệ thống chỉ cho phép một số loại ký tự, hãy trả lỗi để người dùng sửa lúc tạo mật khẩu; đừng lặng lẽ thay bí mật mà sau đó họ phải nhớ.

## 4. Khoảng trắng và password hashing liên quan thế nào?

Hàm password hashing chuyên dụng nhận mật khẩu dưới dạng byte (thường là UTF-8) rồi tạo hash với **salt ngẫu nhiên riêng cho từng lần tạo** và các tham số chi phí tính toán. Dấu cách thông thường có giá trị byte `0x20` trong UTF-8, nên việc thêm hoặc bớt dấu cách làm thay đổi dữ liệu đầu vào.

```mermaid
flowchart TD
    A["Người dùng đặt passphrase có khoảng trắng"] --> B["Ứng dụng giữ nguyên giá trị đầu vào"]
    B --> C["Thư viện password hashing: Argon2id + salt ngẫu nhiên"]
    C --> D["Lưu chuỗi hash và tham số vào CSDL"]
    E["Người dùng đăng nhập"] --> F["Giữ nguyên mọi dấu cách đã nhập"]
    F --> G["Verify với chuỗi hash đã lưu"]
    D --> G
    G --> H{"Khớp?"}
    H -->|Có| I["Tiếp tục MFA/chính sách phiên"]
    H -->|Không| J["Trả lỗi xác thực chung"]
```

Salt khác nhau khiến hai lần hash **cùng một mật khẩu** cũng cho kết quả khác nhau; vì vậy không được tự tạo một hash mới rồi so sánh chuỗi hash bằng `===`. Hãy gọi API **verify** của thư viện với mật khẩu ứng viên và chuỗi hash đã lưu. Thư viện sẽ đọc salt và tham số từ hash cũ để xác minh.

### Ví dụ Python với Argon2id

Ví dụ dưới đây dùng thư viện `argon2-cffi`:

```bash
pip install argon2-cffi
```

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, tương đương 64 MiB
    parallelism=1,
)


def make_password_hash(raw_password: str) -> str:
    # Không gọi .strip(), .lower() hoặc thay thế khoảng trắng.
    return password_hasher.hash(raw_password)


def password_matches(raw_candidate: str, stored_hash: str) -> bool:
    try:
        return password_hasher.verify(stored_hash, raw_candidate)
    except VerifyMismatchError:
        return False


passphrase = "bien xanh va nhung vi sao"
stored = make_password_hash(passphrase)

assert password_matches("bien xanh va nhung vi sao", stored)
assert not password_matches("bien  xanh va nhung vi sao", stored)
assert not password_matches("bien xanh va nhung vi sao ", stored)
```

Các tham số `memory_cost`, `time_cost`, `parallelism` ở đây phục vụ minh họa, cần đo đạc trên hạ tầng thật để chọn cấu hình thích hợp. Thư viện tự sinh salt; ứng dụng **không** lưu mật khẩu gốc. Đoạn thử nghiệm dùng chuỗi giả lập, tuyệt đối không in hoặc ghi mật khẩu thực của người dùng vào log.

**Điểm cần phân biệt:** việc nhận dấu cách làm *nhiều chuỗi mật khẩu hợp lệ hơn*; còn việc chống dò đoán ngoại tuyến phụ thuộc vào chất lượng mật khẩu, thuật toán (ưu tiên Argon2id khi phù hợp), salt và work factor. `bcrypt`, `scrypt` và `PBKDF2` cũng có thể xác minh mật khẩu chứa dấu cách nếu input được bảo toàn, nhưng mỗi thuật toán có giới hạn và cấu hình riêng. Đặc biệt, nhiều triển khai bcrypt chỉ dùng **72 byte đầu** của mật khẩu — cần hiểu giới hạn này khi hỗ trợ passphrase dài hoặc tiếng Việt có dấu.

## 5. Thiết kế chính sách mật khẩu hỗ trợ passphrase

Cho phép dấu cách nên đi cùng chính sách khuyến khích mật khẩu dài, dễ nhập và không gây cản trở vô ích.

| Quyết định | Cách triển khai đề xuất | Vấn đề nếu làm ngược lại |
| --- | --- | --- |
| Chấp nhận `U+0020` ở bất kỳ vị trí nào | Không dùng regex `^\S+$` hay thông báo “mật khẩu không được có khoảng trắng”. | Chặn passphrase hợp lệ. |
| Giữ dấu cách đầu/cuối và dấu cách lặp | Hash đúng chuỗi vừa nhập; không `trim`, `collapse`. | Mật khẩu bị sửa âm thầm, xác minh sai hoặc tạo quy tắc khó hiểu. |
| Ưu tiên chiều dài hơn ép ký tự đặc biệt | Có ngưỡng độ dài tối thiểu phù hợp với mức xác thực; hỗ trợ ít nhất 64 ký tự theo khuyến nghị hiện đại. | Người dùng phải chọn chuỗi ngắn, khó nhớ theo mẫu cố định. |
| Chấp nhận dán mật khẩu | Hỗ trợ password manager và passphrase dài. | Cản trở người dùng sử dụng bí mật ngẫu nhiên, dài. |
| Kiểm tra mật khẩu yếu/đã lộ | Đối chiếu với danh sách mật khẩu phổ biến hoặc bị lộ theo phương pháp bảo vệ riêng tư. | Một cụm từ dài nhưng phổ biến vẫn dễ bị đoán. |
| Tránh giới hạn byte sai cách | Tính trước giới hạn cho thuật toán và tài nguyên; từ chối đầu vào quá dài với thông báo rõ ràng, không cắt bớt. | Dễ dẫn tới cắt mất dữ liệu hoặc gây tiêu tốn CPU/RAM. |

Ví dụ kiểm tra chính sách có thể tách khỏi bước hash:

```javascript
function validateNewPassword(password) {
  if (typeof password !== "string") {
    return { ok: false, reason: "Mật khẩu phải là chuỗi" };
  }

  // 15 code point là ngưỡng ví dụ cho hệ thống xác thực chỉ bằng mật khẩu;
  // chọn chính sách thực tế theo tiêu chuẩn và phương thức xác thực đang dùng.
  const codePoints = Array.from(password);
  if (codePoints.length < 15) {
    return { ok: false, reason: "Mật khẩu cần dài ít nhất 15 ký tự" };
  }

  // Giới hạn kỹ thuật chống input cực lớn; không thay đổi chuỗi bằng trim.
  const bytes = Buffer.byteLength(password, "utf8");
  if (bytes > 4096) {
    return { ok: false, reason: "Mật khẩu vượt giới hạn kích thước" };
  }

  return { ok: true, value: password };
}
```

Giới hạn 15 ký tự và 4.096 byte trong ví dụ thể hiện **một lựa chọn chính sách và giới hạn tài nguyên**, không phải thông số bắt buộc cho mọi dịch vụ. Khi đánh giá độ dài, cần phân biệt *code point*, *grapheme* (ký tự người dùng nhìn thấy) và *byte UTF-8*: một chữ tiếng Việt có dấu có thể dùng nhiều byte, thậm chí nhiều code point. Đảm bảo quy tắc đếm được mô tả thống nhất cho người dùng và được thực thi nhất quán trên các nền tảng.

## 6. Unicode, chuẩn hóa và khoảng trắng nhìn giống nhau

Với mật khẩu có tiếng Việt hoặc ký tự Unicode, tồn tại các chuỗi **trông giống nhau** nhưng có mã khác nhau. Ví dụ một ký tự có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc chữ cái cộng dấu kết hợp; khoảng trắng thường `U+0020` khác khoảng trắng không ngắt dòng `U+00A0`.

```python
ordinary_space = "hoa sen"       # U+0020
nonbreaking_space = "hoa\u00a0sen"  # U+00A0

assert ordinary_space != nonbreaking_space
assert ordinary_space.encode("utf-8") != nonbreaking_space.encode("utf-8")
```

Có hai vấn đề riêng:

1. **Chuẩn hóa Unicode ký tự tổ hợp:** một số tiêu chuẩn cho phép hoặc khuyến nghị dùng NFC để chuẩn hóa cách biểu diễn ký tự Unicode trước khi hash. Nếu áp dụng, phải làm **nhất quán từ lúc tạo mật khẩu đến mọi lần verify**, ghi rõ chính sách và xử lý tương thích hash đã tồn tại.
2. **Biến đổi khoảng trắng:** không dùng chuẩn hóa hay quy tắc tùy tiện để tự động gộp các dấu cách thành một. Đặc biệt, các phép biến đổi tương thích như NFKC có thể thay đổi những ký tự nhìn gần giống nhau (bao gồm một số loại dấu cách), nên cần xem xét tác động trước khi triển khai.

Một hệ thống mới có thể quyết định dùng NFC cho đầu vào Unicode một cách nhất quán, trong khi **vẫn giữ nguyên dấu cách thường ở đầu/cuối và số lần lặp**. Một hệ thống đang hoạt động không nên thay đổi quy tắc chuẩn hóa đột ngột: nếu cách diễn giải mật khẩu thay đổi, nhiều hash cũ có thể không còn xác minh được. Khi chuyển chính sách, cần giữ khả năng xác minh phiên bản cũ và có quy trình nâng cấp/đặt lại mật khẩu rõ ràng.

## 7. Hành vi giao diện và API cần kiểm tra

### Form tạo mật khẩu

```html
<label for="password">Mật khẩu hoặc passphrase</label>
<input
  id="password"
  name="password"
  type="password"
  autocomplete="new-password"
  aria-describedby="password-help"
/>
<small id="password-help">
  Có thể dùng dấu cách, kể cả ở đầu hoặc cuối. Dấu cách là một phần của mật khẩu.
</small>
```

Trong giao diện thật, cần thêm nhãn và lỗi thân thiện với công nghệ hỗ trợ, nút hiện/ẩn mật khẩu nếu phù hợp, cùng trường xác nhận khi quy trình yêu cầu. Không nên tự động biến dữ liệu nhập thành chữ thường, tự sửa dấu cách hay cấm paste. Nếu người dùng vô tình thêm dấu cách cuối chuỗi, ứng dụng có thể giúp **quan sát rõ** giá trị trong lúc đặt mật khẩu (ví dụ qua chế độ hiện mật khẩu), nhưng không được tự xóa dấu cách khi gửi đi.

### Luồng API đăng ký, đăng nhập, đổi mật khẩu

```text
ĐĂNG KÝ:
    nhận password như một chuỗi
    kiểm tra độ dài, danh sách mật khẩu yếu, giới hạn kích thước
    giữ nguyên dấu cách hợp lệ
    tạo hash(password) với salt mới; lưu hash, không lưu password

ĐĂNG NHẬP:
    nhận password như một chuỗi, không trim
    áp dụng rate limiting và giới hạn tác vụ hash đồng thời
    lấy hash của tài khoản rồi verify(password, stored_hash)
    nếu sai: trả lỗi chung, không tiết lộ tên tài khoản có tồn tại hay không
    nếu đúng: có thể nâng cấp hash cũ bằng chính mật khẩu vừa nhập
    tiếp tục MFA, chính sách tài khoản và cấp phiên an toàn

ĐỔI / ĐẶT LẠI MẬT KHẨU:
    áp dụng cùng quy tắc whitespace và Unicode như đăng ký
    tạo hash mới với salt mới, không tái sử dụng hash của mật khẩu cũ
    thu hồi phiên hoặc yêu cầu xác thực lại theo mức rủi ro
```

Rate limiting và MFA bảo vệ trước dò đoán **trực tuyến**; password hashing với salt và cost phù hợp giảm tốc độ dò đoán **ngoại tuyến** khi bảng hash bị lộ. Cả hai lớp bảo vệ vẫn cần thiết ngay cả khi mật khẩu chứa nhiều từ và khoảng trắng.

## 8. Kịch bản kiểm thử bắt buộc

Khi thay đổi chính sách để cho phép dấu cách, nên kiểm thử xuyên suốt từ form đến API và cơ sở dữ liệu, cả trong đăng ký lẫn đăng nhập và đổi mật khẩu.

| Trường hợp | Mật khẩu được đặt | Giá trị đăng nhập thử | Kết quả mong đợi |
| --- | --- | --- | --- |
| Dấu cách giữa các từ | `may trang troi xanh` | `may trang troi xanh` | Thành công. |
| Hai dấu cách liên tiếp | `may  trang troi xanh` | `may  trang troi xanh` | Thành công. |
| Không đúng số dấu cách | `may  trang troi xanh` | `may trang troi xanh` | Thất bại. |
| Dấu cách đầu chuỗi | ` may trang troi xanh` | ` may trang troi xanh` | Thành công. |
| Thiếu dấu cách đầu chuỗi | ` may trang troi xanh` | `may trang troi xanh` | Thất bại. |
| Dấu cách cuối chuỗi | `may trang troi xanh ` | `may trang troi xanh ` | Thành công. |
| Thiếu dấu cách cuối chuỗi | `may trang troi xanh ` | `may trang troi xanh` | Thất bại. |
| Chỉ gồm dấu cách | `                ` | Cùng chuỗi | Được kiểm tra theo **chính sách mật khẩu yếu**; thường phải từ chối lúc đặt mật khẩu, không vì có dấu cách mà xem là mạnh. |
| NBSP từ sao chép/dán | `may\u00a0trang troi xanh` | `may trang troi xanh` | Tuân theo chính sách Unicode; **không coi hai giá trị là giống nhau** nếu không có quy tắc chuẩn hóa đã công bố. |

Các ví dụ trên thể hiện cách xử lý dấu cách; khi chạy test thực tế, dùng các chuỗi đủ dài theo quy định của dịch vụ. Không tái sử dụng những chuỗi minh họa này làm mật khẩu người dùng.

### Những lỗi test dễ bỏ sót

- **Frontend gửi đúng, backend sửa sai:** UI vẫn hiển thị dấu cách nhưng một middleware hoặc schema validation đã gọi `.trim()`.
- **Đăng ký và đăng nhập không nhất quán:** đăng ký giữ nguyên `password`, đăng nhập lại chuẩn hóa khoảng trắng, khiến người dùng bị từ chối dù nhập đúng thứ họ đã đặt.
- **Đăng nhập đúng nhưng đổi mật khẩu sai:** luồng cập nhật mật khẩu có quy tắc validate khác và âm thầm cắt dấu cách cuối.
- **Kiểm thử chỉ dùng ASCII:** lỗi có thể xuất hiện khi sao chép từ tài liệu có NBSP hoặc khi gõ Unicode theo các bộ nhập liệu khác nhau.
- **Quá tập trung vào UX mà quên bảo mật:** passphrase dễ nhớ vẫn phải được hash đúng chuẩn; không lưu mật khẩu trong local storage, log, query string hoặc analytics.

## 9. Tình huống thực tế: sửa hệ thống đang cấm dấu cách

Một trang đăng ký cũ áp dụng regex `^\S+$`, rồi backend dùng `password.trim()` trước khi gọi bcrypt. Nhóm phát triển muốn hỗ trợ passphrase có dấu cách và chuyển dần sang Argon2id.

**Cách xử lý theo thứ tự hợp lý:**

1. Bỏ quy tắc cấm dấu cách `U+0020` trên giao diện và API; giữ kiểm tra kiểu, độ dài, mật khẩu yếu và giới hạn kích thước tài nguyên.
2. Loại bỏ mọi thao tác `.trim()`/thay thế khoảng trắng trong các luồng tạo, verify và đổi mật khẩu. Viết test xác minh rằng khoảng trắng đầu/cuối/lặp **làm thay đổi mật khẩu**.
3. Với các hash cũ, giữ thuật toán và hành vi xác minh tương thích để người dùng hiện tại đăng nhập được. Không thể khôi phục những khoảng trắng trước đây đã bị loại bỏ: **chỉ hash giá trị thực sự đã được hệ thống cũ lưu dưới dạng hash**.
4. Khi người dùng xác minh thành công, cân nhắc rehash mật khẩu vừa được xác minh sang Argon2id với salt và tham số mới, cùng cơ chế cập nhật có điều kiện. Nếu hành vi chuẩn hóa cũ ảnh hưởng việc đăng nhập, phải thiết kế luồng chuyển đổi rõ ràng thay vì tự đoán mật khẩu ban đầu.
5. Cập nhật hướng dẫn đặt mật khẩu, kiểm thử trên web/mobile và quan sát tỷ lệ lỗi đăng nhập bằng chỉ số tổng hợp **không chứa mật khẩu**.

### Ghi nhớ

Cho phép khoảng trắng nghĩa là **tôn trọng toàn bộ chuỗi mật khẩu người dùng đã chọn**. Đối với dấu cách thường, việc bảo toàn bao gồm dấu cách ở đầu, ở cuối và nhiều dấu cách liên tiếp. Chính sách này giúp hỗ trợ passphrase dài, nhưng an toàn thực tế vẫn đến từ mật khẩu khó đoán, password hashing chuyên dụng với salt và cost hợp lý, cùng cơ chế bảo vệ luồng đăng nhập.

**Tài liệu tham khảo:** [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) và [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html). Những tài liệu này hữu ích để đối chiếu quy tắc nhập mật khẩu, xử lý Unicode, giới hạn độ dài và lựa chọn thuật toán khi đưa hệ thống vào vận hành.
