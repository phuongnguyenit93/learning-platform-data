# Giới hạn độ dài đầu vào của bcrypt: 72 byte và những hệ quả bảo mật

## 1. Vì sao phải quan tâm đến độ dài mật khẩu khi dùng bcrypt?

Trong chương **bcrypt**, chủ đề **“Giới hạn độ dài đầu vào”** xử lý một khác biệt có thể ảnh hưởng trực tiếp đến tính đúng đắn của đăng nhập: **nhiều triển khai bcrypt chỉ sử dụng tối đa 72 byte đầu vào**. Một số thư viện cũ hoặc cách dùng có thể **cắt phần vượt quá mà không báo lỗi**, trong khi một số phiên bản/thư viện khác chủ động **từ chối** mật khẩu vượt giới hạn.

Vì vậy, người dùng có thể nhập hai chuỗi mật khẩu khác nhau nhưng hệ thống cũ vẫn xem chúng là tương đương nếu hai chuỗi có cùng 72 byte đầu. Đây là rủi ro về **xác minh bí mật**, không chỉ là vấn đề giao diện nhập liệu.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Khi triển khai bcrypt, phải xem giới hạn đầu vào là một phần của thiết kế xác thực và di trú thuật toán.

Sau bài học, bạn sẽ có thể:

- Giải thích **vì sao 72 byte không đồng nghĩa 72 ký tự** và tác động của UTF-8.
- Phân biệt bcrypt **cắt ngầm**, **báo lỗi** và các biến thể có bước tiền xử lý.
- Thiết kế kiểm tra độ dài nhất quán cho **tạo hash, đăng nhập và đổi mật khẩu**.
- Nhận diện rủi ro xác thực đối với **bcrypt hash legacy** từng được tạo bằng cơ chế cắt ngầm.
- Lập phương án chuyển sang Argon2id hoặc một KDF phù hợp khác mà không vô tình xác nhận phần mật khẩu chưa được kiểm tra.
- Tính đến salt, work factor, giới hạn tài nguyên và chống lạm dụng trong quá trình chuyển đổi.

## 2. Bcrypt giới hạn điều gì?

**Giới hạn 72 byte đề cập tới mật khẩu được đưa vào hàm bcrypt**, không phải độ dài salt, cost hoặc độ dài chuỗi bcrypt hash lưu trong DB.

Bcrypt là cơ chế password hashing được xây dựng quanh thiết kế Blowfish/EksBlowfish, với cấu hình chi phí tính toán (cost/work factor) và salt riêng. Các định dạng phổ biến như `$2a$`, `$2b$` hay `$2y$` được lưu dưới dạng chuỗi chứa thông tin phiên bản, cost, salt và digest. Một bcrypt hash truyền thống được biểu diễn bằng khoảng **60 ký tự ASCII**; con số này **không liên quan trực tiếp** đến giới hạn 72 byte của mật khẩu đầu vào.

Hai yếu tố cần tách biệt:

| Yếu tố | Bản chất | Giới hạn/liên hệ |
|---|---|---|
| **Mật khẩu đầu vào** | Dữ liệu người dùng nhập, được chuyển thành byte theo quy ước ứng dụng | Nhiều bcrypt implementation chỉ dùng tối đa **72 byte** |
| **Salt** | Byte ngẫu nhiên riêng cho từng lần tạo hash | Bcrypt truyền thống dùng salt **128 bit**, mã hóa trong chuỗi hash |
| **Cost** | Tham số điều chỉnh khối lượng công việc | Ảnh hưởng thời gian tính, **không mở rộng** 72 byte đầu vào |
| **Digest và chuỗi hash lưu trữ** | Kết quả một chiều cùng metadata | Thường có định dạng `$2b$<cost>$...`; không phải mật khẩu được mã hóa để giải mã |

**Salt đúng, cost cao và phiên bản bcrypt phù hợp đều cần thiết**, nhưng không sửa được trường hợp ứng dụng chỉ kiểm tra tiền tố 72 byte của một mật khẩu dài.

### 2.1. Cắt ngầm gây ra loại lỗi nào?

Giả sử hai mật khẩu biểu diễn theo byte có dạng:

```text
P1 = [72 byte giống nhau] + [đuôi A]
P2 = [72 byte giống nhau] + [đuôi B]
```

Trong một triển khai **cắt về 72 byte trước khi tính**, phần khác nhau ở đuôi không tham gia vào phép xác minh. Vì vậy hai chuỗi có thể được chấp nhận như cùng mật khẩu với **cùng bcrypt hash đã lưu**, dù người dùng tin rằng toàn bộ chuỗi dài đang được bảo vệ.

Sự tương đương này là hệ quả của **quy tắc cắt đầu vào**, không phải bằng chứng đã tìm được va chạm mật mã của thuật toán.

Nếu ứng dụng kiểm tra chuỗi thô sau khi lưu rồi đối chiếu bcrypt, công việc lưu/verify vẫn có thể có hành vi khác nhau giữa các phiên bản thư viện. Cần dùng **hàm verify chính thức** của thư viện với chính sách độ dài đầu vào nhất quán.

### 2.2. Mọi thư viện đều tự cắt ở 72 byte?

**Không.** Hành vi phải được xác nhận theo **thư viện, phiên bản, API và dạng đầu vào**:

- Một số implementation truyền thống **chỉ dùng 72 byte đầu** và có thể không phát cảnh báo.
- Một số phiên bản mới có thể **ném lỗi** khi đầu vào vượt 72 byte để tránh cắt ngầm.
- Một số API wrapper hoặc định dạng đặc thù có **tiền xử lý mật khẩu trước bcrypt**, làm thay đổi giới hạn và tính tương thích; cần đánh giá riêng.
- Một số binding có quy ước khác nhau với byte NUL, Unicode hoặc chuyển chuỗi thành byte.

Không dựa vào giả định “bcrypt của tôi giống bcrypt ở ngôn ngữ khác”. Cần kiểm tra hành vi **đúng trong phiên bản sẽ triển khai**, kể cả khi nâng cấp dependency hoặc chuyển môi trường chạy.

## 3. Vì sao 72 byte khác 72 ký tự?

Độ dài người dùng nhìn thấy được tính theo **ký tự** hoặc cụm ký tự hiển thị. Bcrypt thường xử lý một **dãy byte**. Với UTF-8, một ký tự Unicode có thể chiếm **1 đến 4 byte**, và một ký tự nhìn như một chữ có dấu đôi khi được biểu diễn bằng nhiều code point.

| Ví dụ mật khẩu giả lập | Số ký tự Unicode theo cách đếm Python `len(str)` | Số byte UTF-8 | Ý nghĩa đối với giới hạn 72 byte |
|---|---:|---:|---|
| `"a" * 72` | 72 | 72 | Đúng giới hạn khi chỉ gồm ASCII |
| `"a" * 73` | 73 | 73 | Vượt giới hạn |
| `"a" * 71 + "é"` | 72 | 73 | **72 ký tự nhưng 73 byte** |
| `"đ" * 36` | 36 | 72 | Đúng 72 byte vì một `đ` UTF-8 dùng 2 byte |
| `"🔒" * 18` | 18 | 72 | Đúng 72 byte vì emoji này dùng 4 byte |
| `"🔒" * 19` | 19 | 76 | Vượt giới hạn dù chỉ 19 ký tự |

Các ví dụ chỉ nhằm **minh họa encoding**, không phải gợi ý mật khẩu thật. Số ký tự “nhìn thấy được” có thể khác `len(str)` nếu dùng dấu kết hợp hay chuỗi emoji ghép nhiều code point.

**Vấn đề thường gặp:** Frontend kiểm tra `password.length <= 72` trong JavaScript, nhưng `length` thường đếm **UTF-16 code units**, còn backend bcrypt xử lý **UTF-8 bytes**. Kết quả hai phía có thể không nhất quán.

### 3.1. Cách đo độ dài byte đúng

Trong Python:

```python
def utf8_length(password: str) -> int:
    return len(password.encode("utf-8"))

assert utf8_length("a" * 72) == 72
assert utf8_length("a" * 71 + "é") == 73
assert utf8_length("đ" * 36) == 72
assert utf8_length("🔒" * 19) == 76
```

Trong JavaScript ở trình duyệt hiện đại:

```javascript
const utf8ByteLength = (password) =>
  new TextEncoder().encode(password).length;

console.assert(utf8ByteLength("a".repeat(71) + "é") === 73);
console.assert(utf8ByteLength("🔒".repeat(19)) === 76);
```

**Backend phải thực thi kiểm tra quyết định** bằng đúng quy ước encoding dùng cho bcrypt. Frontend chỉ hỗ trợ phản hồi sớm, không phải ranh giới bảo mật.

### 3.2. Có nên tự chuẩn hóa Unicode không?

Không nên tùy tiện `trim()`, chuyển chữ thường, thay ký tự, chuyển NFC/NFKC hoặc xóa dấu trước khi hash, vì các thao tác đó **thay đổi bí mật mà người dùng đã chọn**. Nếu ứng dụng có chính sách chuẩn hóa Unicode, phải định nghĩa rõ ngay từ đầu và dùng nhất quán ở cả lúc tạo hash lẫn verify.

Đặc biệt khi di trú: nếu hệ thống cũ không chuẩn hóa mà hệ thống mới bắt đầu chuẩn hóa, cùng mật khẩu người dùng nhập có thể tạo dãy byte khác trước đây. Hãy quản lý chính sách theo phiên bản và kiểm tra tương thích; tránh tự ý sửa dữ liệu trước khi gọi hàm xác minh legacy.

Có thể đặt **giới hạn độ dài đầu vào tối đa hợp lý** để phòng DoS và tránh chuỗi cực lớn, nhưng giới hạn đó phải tương thích với thuật toán được chọn. Không dùng riêng hạn chế 72 byte của bcrypt để áp một chính sách bất lợi lên toàn bộ dịch vụ nếu kiến trúc có thể chuyển sang thuật toán hỗ trợ mật khẩu dài.

## 4. Rủi ro của việc cắt ngầm đối với xác thực

Bcrypt cắt ngầm có ít nhất bốn hệ quả quan trọng.

### 4.1. Mật khẩu khác nhau có thể được coi là tương đương

Người dùng có thể nghĩ mật khẩu dài 100 byte bảo vệ toàn bộ 100 byte. Nếu chỉ 72 byte đầu được kiểm tra, **28 byte phía sau không ảnh hưởng tới kết quả**. Một người biết đúng phần tiền tố có thể nhập phần đuôi khác và vẫn vượt qua bước kiểm tra mật khẩu của hệ thống có hành vi cắt ngầm.

Điều này không có nghĩa kẻ tấn công dễ đoán được 72 byte đầu. Rủi ro thực tế phụ thuộc **độ khó đoán của tiền tố, chất lượng mật khẩu, các dữ liệu đã lộ và phương thức xác thực bổ sung**.

### 4.2. Đổi mật khẩu có thể không đổi bí mật hiệu dụng

Nếu người dùng đổi từ:

```text
[72 byte đầu giống nhau] + suffix_1
```

sang:

```text
[72 byte đầu giống nhau] + suffix_2
```

thì trong hệ thống cắt ngầm, phần mật khẩu mà bcrypt thực sự kiểm tra **không thay đổi**. Salt mới có thể khiến chuỗi hash mới khác, nhưng **bí mật hiệu dụng của người dùng vẫn giữ nguyên tiền tố**. Không thể xem việc thay đuôi là đã khắc phục một mật khẩu bị lộ nếu tiền tố vẫn bị lộ.

### 4.3. Lỗi khi nâng cấp thư viện

Một hệ thống trước đây chấp nhận mật khẩu dài do cắt ngầm có thể bắt đầu **từ chối chính mật khẩu đó** sau khi nâng cấp sang thư viện phát hiện và báo lỗi đầu vào trên 72 byte. Điều này có thể biểu hiện như đợt lỗi đăng nhập diện rộng, dù dữ liệu DB không thay đổi.

Vì vậy, nâng cấp dependency phải đi kèm **kiểm thử tương thích đầu vào dài** và kế hoạch xử lý hash cũ.

### 4.4. Nguy cơ nâng cấp mật khẩu không đúng bằng chứng

Nếu hash legacy chỉ xác minh được **72 byte đầu**, việc người dùng nhập `prefix + suffix` và được báo “mật khẩu đúng” **không chứng minh phần suffix là mật khẩu gốc**. Nếu ứng dụng tự động tạo Argon2id hash cho toàn bộ chuỗi vừa nhập, nó có thể đặt **mật khẩu mới dựa trên phần đuôi chưa hề được xác minh**.

Đặc biệt, nếu một kẻ tấn công biết tiền tố 72 byte nhưng không biết suffix, họ vẫn có thể vượt qua kiểm tra legacy cắt ngầm và làm thay đổi credential khi ứng dụng rehash toàn bộ đầu vào một cách thiếu kiểm soát. **Không tự động tin cậy phần vượt 72 byte chỉ vì bcrypt legacy trả về khớp.**

## 5. Thiết kế chính sách cho hệ thống mới dùng bcrypt

Nếu một ứng dụng **buộc phải** tiếp tục dùng bcrypt chuẩn cho mật khẩu mới, cách dễ kiểm chứng nhất là:

1. Nhận chuỗi mật khẩu qua kết nối bảo vệ và giữ nguyên chuỗi trong phạm vi chính sách.
2. Chuyển sang **UTF-8 bytes** bằng một quy ước ổn định.
3. **Từ chối có thông báo rõ ràng** khi đầu vào vượt giới hạn mà thư viện hỗ trợ; không cắt ngầm.
4. Dùng thư viện bcrypt có uy tín, để thư viện sinh **salt ngẫu nhiên riêng** và tạo hash với work factor đã được benchmark.
5. Lưu chuỗi bcrypt hash nguyên vẹn, không lưu mật khẩu rõ hoặc bản mã có thể giải mã.
6. Khi verify, áp dụng cùng chính sách byte và gọi **hàm verify chính thức** của thư viện.
7. Có chiến lược hỗ trợ passphrase dài hơn bằng việc chuyển sang **Argon2id hoặc password KDF phù hợp**, thay vì cố giữ một giới hạn bất lợi mãi mãi.

Giao diện có thể nói rõ: “Mật khẩu này vượt giới hạn số byte mà hệ thống hiện tại hỗ trợ; hãy chọn chuỗi phù hợp.” Nếu sản phẩm muốn cho phép mật khẩu dài, giải pháp dài hạn nên là **nâng cấp thuật toán/lớp credential**, không phải cắt đoạn bí mật mà người dùng không biết.

Không dùng quy tắc “tối đa 72 ký tự” vì nó vẫn cho lọt mật khẩu **vượt 72 byte** khi có Unicode.

## 6. Ví dụ Python: bcrypt với kiểm tra độ dài rõ ràng

Đoạn mã sử dụng package `bcrypt` và kiểm tra độ dài UTF-8 **trước khi hash hoặc verify**. Đây là ví dụ cho **đường tạo credential mới theo chính sách không cắt ngầm**. Nó không tự cung cấp DB, rate limiting, MFA, xử lý phân tán hay chính sách di trú.

```python
import bcrypt

BCRYPT_MAX_BYTES = 72

def password_bytes_for_bcrypt(password: str) -> bytes:
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError("Mật khẩu vượt giới hạn 72 byte của bcrypt")
    return raw

def create_bcrypt_hash(password: str) -> str:
    raw = password_bytes_for_bcrypt(password)
    # rounds=12 chỉ để minh họa; phải benchmark trước khi triển khai.
    return bcrypt.hashpw(raw, bcrypt.gensalt(rounds=12)).decode("ascii")

def verify_bcrypt_password(password: str, stored_hash: str) -> bool:
    try:
        raw = password_bytes_for_bcrypt(password)
        return bcrypt.checkpw(raw, stored_hash.encode("ascii"))
    except ValueError:
        # Bao gồm mật khẩu vượt giới hạn và hash sai định dạng.
        # Ứng dụng thật cần phân loại lỗi an toàn trong telemetry nội bộ.
        return False

stored_hash = create_bcrypt_hash("mat-khau-vi-du-khong-dung-production")

assert verify_bcrypt_password(
    "mat-khau-vi-du-khong-dung-production", stored_hash
)
assert not verify_bcrypt_password("sai-mat-khau", stored_hash)

try:
    create_bcrypt_hash("a" * 71 + "é")
except ValueError:
    pass  # Đúng: 73 byte, không tự cắt.
else:
    raise AssertionError("Đầu vào quá 72 byte phải bị từ chối")
```

**Điều cần chú ý:**

- `bcrypt.gensalt(...)` tạo salt riêng cho mỗi lần hash; không truyền salt cố định cho nhiều tài khoản.
- Cost ở ví dụ **không phải cấu hình được khuyến nghị phổ quát**. Chọn work factor theo hướng dẫn hiện hành, phần cứng, độ trễ và ngân sách CPU.
- Hàm `verify` trả `False` cho đầu vào quá dài **theo chính sách hệ thống mới**; với hash legacy từng cắt ngầm, cần một đường di trú được kiểm soát **riêng**, không áp đặt thẳng logic này nếu làm mất khả năng đăng nhập của người dùng hợp lệ.
- Trong hệ thống thật, cần xử lý thêm kiểu dữ liệu không hợp lệ và lỗi kỹ thuật, trả phản hồi đăng nhập chung và không để thông báo từ thư viện làm lộ chi tiết tài khoản.
- **Không log password, bản hash đầy đủ, mã MFA hoặc session token** trong quá trình debug.

### Kiểm thử độ dài quan trọng

| Kiểm thử | Mong đợi khi hệ thống chọn chính sách không cắt ngầm |
|---|---|
| 71 byte ASCII | Tạo và verify thành công |
| 72 byte ASCII | Tạo và verify thành công |
| 73 byte ASCII | Từ chối rõ ràng khi tạo mới |
| 71 chữ ASCII + `é` (73 byte UTF-8) | Từ chối rõ ràng khi tạo mới |
| 18 emoji `🔒` (72 byte) | Trong giới hạn byte, nếu chính sách khác cho phép |
| 19 emoji `🔒` (76 byte) | Từ chối rõ ràng khi tạo mới |
| Hash sai định dạng hoặc cost không được hỗ trợ | Không cấp phiên; phân loại lỗi kỹ thuật an toàn |
| Cùng mật khẩu hash hai lần | Hai chuỗi hash thường khác do salt riêng; cả hai verify được |

Không nên kiểm thử bằng credential thật của người dùng. Dùng dữ liệu giả lập và đúng thư viện/phiên bản sẽ chạy production.

## 7. Nếu cần hỗ trợ mật khẩu dài hơn 72 byte

Có hai hướng tiếp cận có tính chất vận hành khác nhau.

### 7.1. Ưu tiên chuyển sang một password KDF khác

Với hệ thống mới hoặc khi có điều kiện nâng cấp, **Argon2id** thường là lựa chọn ưu tiên khi thư viện và hạ tầng hỗ trợ. **scrypt** là lựa chọn memory-hard khác. **PBKDF2** có thể phù hợp với yêu cầu tương thích hoặc tuân thủ cụ thể.

Các cơ chế này vẫn cần giới hạn độ dài đầu vào **hợp lý để tránh quá tải**, nhưng không có cùng quy tắc cắt ngầm 72 byte mang tính lịch sử như bcrypt thông dụng.

Bảng so sánh ở góc độ độ dài:

| Giải pháp | Xử lý mật khẩu dài | Ràng buộc cần lưu ý |
|---|---|---|
| **bcrypt chuẩn** | Nhiều triển khai giới hạn 72 byte; có thể cắt hoặc từ chối tùy phiên bản | Cần chính sách byte rõ ràng, tương thích legacy |
| **Argon2id** | Hỗ trợ đầu vào dài trong giới hạn API/thư viện | Memory cost, time cost, parallelism, giới hạn request và concurrency |
| **scrypt** | Hỗ trợ đầu vào dài trong giới hạn API/thư viện | Tham số N/r/p, bộ nhớ và chi phí xác minh |
| **PBKDF2** | Hỗ trợ đầu vào dài trong giới hạn API/thư viện | Số vòng lặp, biến thể HMAC, khả năng tuân thủ và hiệu năng |

**Không chọn thuật toán chỉ dựa trên độ dài tối đa.** Rủi ro dò đoán ngoại tuyến và chi phí RAM/CPU vẫn là yếu tố quyết định; chỉ giới hạn đầu vào mà lưu bằng SHA-256 thuần không trở thành phương án an toàn.

### 7.2. Tiền băm trước bcrypt là một thiết kế riêng, không phải mẹo sửa nhanh

Một số hệ thống sử dụng một biến thể **pre-hash + bcrypt** nhằm nhận mật khẩu dài. Đây **không phải bcrypt chuẩn ở dạng có thể thay thế trực tiếp**, mà là một **scheme credential riêng** phải có version, encoding và cách verify nhất quán.

Cần tránh các lỗi như:

- Hash mật khẩu bằng SHA-256 rồi đưa **byte nhị phân trực tiếp** vào API bcrypt có quy ước chuỗi kết thúc ở byte NUL; có thể bị cắt bất ngờ.
- Dùng digest nhanh công khai làm đầu vào bcrypt một cách tùy tiện; phải đánh giá rủi ro *password shucking* và tính tương thích với các nguồn hash từ bên ngoài.
- Dùng `hash(password)` rồi biểu diễn chuỗi mà không cố định thuật toán, encoding hoặc phiên bản, dẫn đến verify khác khi di trú.
- Gọi một cơ chế `bcrypt_sha256` từ framework nhưng lưu chung prefix với bcrypt chuẩn, khiến hệ thống không phân biệt được hai cách tính.
- Coi pre-hash là lý do bỏ salt ngẫu nhiên, cost phù hợp hoặc bảo vệ luồng đăng nhập.

Nếu bắt buộc sử dụng một scheme pre-hash, nên chọn cơ chế đã được thư viện/framework thiết kế và đánh giá. Trường hợp đưa pepper/HMAC vào thiết kế phải có khóa bí mật quản lý riêng, phương án rotation/recovery và cách mã hóa đầu ra an toàn; **không tự ghép thuật toán** để xử lý giới hạn 72 byte.

Với hệ thống có thể triển khai Argon2id, **di trú thuật toán thường rõ ràng và dễ duy trì hơn** so với tự thiết kế một lớp tiền băm tùy biến trước bcrypt.

## 8. Hash legacy đã từng cắt ngầm: cần nhận diện thế nào?

Một bản ghi bcrypt **thường không mang thông tin “người dùng đã nhập bao nhiêu byte”** khi hash được tạo. Vì vậy, chỉ nhìn chuỗi `$2b$...` không thể kết luận mật khẩu ban đầu dài 50 byte hay 100 byte, cũng không thể khẳng định nó có từng bị cắt ngầm hay không.

Nguồn thông tin có thể sử dụng khi đánh giá legacy:

- Phiên bản thư viện và binding đã chạy tại thời điểm tạo hash.
- Quy tắc kiểm tra độ dài và encoding của ứng dụng trong phiên bản đó.
- Lịch sử thay đổi API đăng ký, đặt lại mật khẩu và cập nhật credential.
- Metadata phiên bản chính sách credential được lưu nếu có.
- Bộ kiểm thử mô phỏng cho thư viện cũ với các mật khẩu **giả lập** dài 72, 73, 100 byte.

Không thu thập mật khẩu người dùng thật để điều tra; bản hash và audit log cũng là tài sản nhạy cảm, chỉ kiểm tra theo phạm vi được phân quyền.

### 8.1. Thế nào là “xác minh được” từ hash legacy?

Nếu implementation cũ cắt ở 72 byte, một lần `verify` thành công chỉ có thể chứng minh **đầu vào tương đương theo ngữ nghĩa kiểm tra cũ**. Nó **không chứng minh tất cả các byte sau giới hạn** trùng với mật khẩu mà người dùng đã nhập khi tạo hash.

Điều này tạo ra khác biệt khi ứng dụng muốn:

1. Cho phép người dùng đăng nhập vào tài khoản cũ.
2. Chuyển hash từ bcrypt sang Argon2id.
3. Tuyên bố đã xác minh toàn bộ chuỗi dài và dùng nó làm bí mật mới.

Bước (1) có thể được xử lý bằng một đường xác thực legacy được quản lý rủi ro. Bước (3) **không thể được suy ra chỉ từ phép verify bcrypt bị cắt**.

### 8.2. Đường di trú có kiểm soát

Một phương án thiết kế ở mức kiến trúc:

```mermaid
flowchart TD
    A["Nhận mật khẩu và xác định scheme credential"]
    B{"Hash Argon2id hoặc scheme mới?"}
    C["Verify toàn bộ đầu vào theo scheme mới"]
    D["Legacy bcrypt: xác định chính sách/phiên bản"]
    E{"Đầu vào UTF-8 vượt 72 byte?"}
    F["Verify legacy trong cơ chế được kiểm soát"]
    G["Yêu cầu xác minh bổ sung và đặt mật khẩu mới"]
    H["Nếu mật khẩu hợp lệ và đủ điều kiện: cân nhắc nâng cấp an toàn"]
    I["Chỉ cấp phiên khi các bước xác thực bắt buộc đạt"]

    A --> B
    B -- "Có" --> C --> I
    B -- "Không" --> D --> E
    E -- "Có" --> F --> G --> I
    E -- "Không" --> F --> H --> I
```

**Nhánh mật khẩu vượt 72 byte:** nếu legacy chỉ kiểm tra phần tiền tố, không tự động rehash **toàn bộ** chuỗi người dùng vừa nhập sang Argon2id dựa duy nhất vào kết quả đó. Có thể yêu cầu **step-up MFA độc lập, chứng minh quyền sở hữu qua quy trình an toàn, rồi chọn mật khẩu mới**. Việc cần cấp phiên hạn chế hoặc bắt buộc reset ngay tùy mô hình rủi ro của sản phẩm.

**Nhánh mật khẩu không vượt 72 byte:** khi scheme legacy được xác minh chính xác và chính sách cho phép, ứng dụng có thể cân nhắc rehash sang Argon2id sau một lần đăng nhập hợp lệ. Tuy nhiên nếu lịch sử ứng dụng từng cho phép mật khẩu >72 byte, một ứng viên 72 byte khớp có thể chỉ là **tiền tố** của mật khẩu dài ban đầu; trường hợp nhạy cảm cần đánh giá thêm rủi ro và bước xác minh bổ sung trước khi thay credential.

**Không có thuật toán chung để khôi phục suffix bị bỏ qua** từ bcrypt hash cũ. Nếu ứng dụng cần mật khẩu mới có hiệu lực trên toàn bộ chuỗi, người dùng phải **chọn lại mật khẩu** trong luồng đã xác thực với mức độ tin cậy phù hợp.

### 8.3. Nâng cấp thư viện trong hệ thống đang chạy

Trước khi đổi phiên bản bcrypt hoặc wrapper:

1. Kiểm tra hành vi đầu vào >72 byte của **phiên bản cũ và mới**, với dữ liệu kiểm thử tổng hợp.
2. Xác định tỷ lệ hash/credential đang dùng scheme legacy (nếu có metadata).
3. Đảm bảo các instance đang rollout/rollback đều có thể verify hash hợp lệ theo định dạng đã hỗ trợ.
4. Thống nhất mã hóa UTF-8 và các quy tắc xử lý Unicode.
5. Thiết kế đường thông báo và khôi phục cho người dùng có mật khẩu legacy dài, tránh khóa diện rộng.
6. Đo lỗi `verify`, lỗi byte-length, tỷ lệ reset và hiệu suất khi triển khai từng phần.

Không bật một cơ chế cắt ngầm trên toàn hệ thống mới chỉ để che lỗi tương thích. Phạm vi di trú cần được khoanh vùng, theo dõi và có tiêu chí dừng sử dụng.

## 9. Chuyển từ bcrypt sang Argon2id và các KDF khác

Một hệ thống có thể lưu nhiều scheme credential trong giai đoạn chuyển đổi, miễn là mỗi bản ghi chứa đầy đủ **thuật toán, phiên bản, tham số chi phí, salt và digest** hoặc có metadata đáng tin cho phép chọn verifier chính xác.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service
    participant DB as Credential store
    participant K as Password KDF
    U->>A: Đăng nhập
    A->>A: Anti-abuse, kiểm tra giới hạn đầu vào
    A->>DB: Đọc hash và metadata scheme
    DB-->>A: bcrypt legacy hoặc hash mới
    A->>K: Verify theo đúng scheme/phiên bản
    K-->>A: Kết quả + cảnh báo giới hạn legacy nếu có
    alt Legacy bị giới hạn và cần xác minh bổ sung
        A->>U: Step-up / khôi phục an toàn
        U->>A: Chứng minh bổ sung, đặt mật khẩu mới
        A->>K: Hash mật khẩu mới bằng Argon2id, salt mới
        K-->>A: Hash mới
        A->>DB: Cập nhật có điều kiện
    else Đủ điều kiện nâng cấp từ đầu vào đã xác minh
        A->>K: Rehash bằng thuật toán/cost hiện hành
        K-->>A: Hash mới
        A->>DB: Cập nhật có điều kiện
    end
    A->>A: Kiểm tra trạng thái và MFA/rủi ro còn lại
    A-->>U: Cấp phiên sau xác thực đầy đủ
```

Những nguyên tắc cần giữ:

- **Verify theo đúng thông số của hash cũ.** Không dùng salt mới rồi so sánh hai chuỗi hash.
- **Rehash từ mật khẩu mới hoặc mật khẩu đã được xác minh với mức tin cậy phù hợp.** Không băm lại digest bcrypt cũ rồi coi đó là thay thế password hash đúng nghĩa.
- **Sinh salt riêng cho mỗi hash mới.** Salt không cần bí mật nhưng phải đến từ nguồn ngẫu nhiên mật mã.
- **Benchmark tham số KDF.** Argon2id memory-hard cần giới hạn RAM/CPU và số phép verify đồng thời; scrypt cũng cần ngân sách bộ nhớ, bcrypt và PBKDF2 chủ yếu dùng work factor CPU.
- **Đảm bảo cập nhật nguyên tử/có điều kiện** để không ghi đè đổi mật khẩu tại một phiên khác, chẳng hạn so sánh version credential hoặc giá trị hash cũ khi cập nhật.
- **Duy trì khả năng verify hash mới khi rollback code.** Hạ cấu hình tạo hash trong một bản triển khai không thể tự biến các bản ghi đã nâng cấp về thuật toán cũ.

Nếu nghi ngờ mật khẩu đã bị lộ, chỉ tăng cost hoặc chuyển hash **không** loại bỏ nguy cơ kẻ tấn công dùng đúng mật khẩu đó tại luồng đăng nhập. Khi ấy cần đổi mật khẩu, bảo vệ phiên, MFA/passkey và xử lý sự cố.

## 10. Ràng buộc đầu vào và chống từ chối dịch vụ

Giới hạn 72 byte của bcrypt khác với một **giới hạn kích thước request** để tránh lạm dụng. Với bất cứ KDF nào, ứng dụng cần từ chối đầu vào cực lớn, giới hạn số request và không cho phép việc xác minh gây cạn CPU/RAM.

Các kiểm soát có ích:

| Điểm kiểm soát | Mục tiêu |
|---|---|
| Giới hạn kích thước request / password trước KDF | Tránh xử lý chuỗi cực lớn hoặc cấp phát không cần thiết |
| Kiểm tra byte-length của bcrypt | Tránh cắt ngầm hoặc lỗi không nhất quán giữa create/verify |
| Rate limiting theo tài khoản, nguồn và tổng lưu lượng | Giảm brute force trực tuyến, credential stuffing và bot phân tán |
| Giới hạn tác vụ KDF đồng thời | Tránh quá tải CPU/RAM khi nhiều lần verify và rehash diễn ra |
| Hàng đợi có giới hạn và backpressure | Tránh dồn request chờ không hạn chế |
| Phản hồi đăng nhập thất bại chung | Giảm thông tin về tài khoản tồn tại và lỗi scheme |
| MFA/passkey, kiểm soát phiên | Giảm thiệt hại nếu mật khẩu bị đoán hoặc lộ |
| Theo dõi lỗi thư viện và lỗi migration | Nhận diện sự cố tương thích khi nâng cấp |

Không log mật khẩu thô, tiền tố 72 byte, hash nguyên văn, OTP, reset token hoặc session token. Nếu cần đo lượng người gặp lỗi độ dài, chỉ thu thập **số liệu tổng hợp/nhóm độ dài** và metadata phiên bản policy trong phạm vi cần thiết, tuân thủ quyền riêng tư.

Cần lưu ý khác biệt phản hồi giữa “tài khoản không có”, “mật khẩu quá dài” và “sai mật khẩu” có thể vô tình trở thành kênh **liệt kê tài khoản**. Thiết kế phản hồi theo ngữ cảnh: ở màn hình tạo/đổi mật khẩu đã xác thực có thể báo giới hạn rõ; ở màn hình login công khai nên áp dụng thông báo an toàn và kiểm tra timing phù hợp.

## 11. Tình huống thực hành: đổi thư viện bcrypt sau nhiều năm

Một ứng dụng học tập có ba nhóm tài khoản:

- **Nhóm A:** bcrypt được tạo bằng hệ thống cũ, từng cho phép mật khẩu UTF-8 dài hơn 72 byte và có thể cắt ngầm.
- **Nhóm B:** bcrypt tạo gần đây, ứng dụng đã từ chối chuỗi vượt 72 byte.
- **Nhóm C:** Argon2id được triển khai cho tài khoản mới.

Nhóm phát triển định nâng cấp thư viện bcrypt để từ chối mọi đầu vào >72 byte, đồng thời tự động **rehash toàn bộ mật khẩu sau đăng nhập** sang Argon2id.

### Phân tích

**Nhóm B:** chính sách nhất quán, có thể verify theo bcrypt rồi chuyển sang Argon2id nếu đủ các điều kiện bảo mật.

**Nhóm C:** tiếp tục verify bằng Argon2id. Nếu tham số cũ cần nâng cấp, dùng cơ chế rehash theo chính sách; có thể nhận mật khẩu dài trong giới hạn an toàn của API.

**Nhóm A:** nếu chỉ áp dụng hàm bcrypt mới từ chối >72 byte, người dùng có mật khẩu dài trước đây có thể không đăng nhập được. Nếu tái tạo hành vi cắt ngầm rồi tự động hash toàn bộ đầu vào sang Argon2id, ứng dụng có thể coi một suffix không được kiểm chứng là bí mật hợp lệ.

### Phương án triển khai

1. Kiểm thử hoạt động cũ/mới với mật khẩu giả lập 72, 73, 100 byte và dữ liệu Unicode.
2. Phân định scheme hoặc policy version nếu có; nếu không thể phân nhóm chính xác, xử lý nhóm bcrypt legacy theo chính sách thận trọng.
3. Với nhóm A, cung cấp **đường xác minh bổ sung và đặt mật khẩu mới** được kiểm soát, ưu tiên yếu tố xác thực độc lập khi có rủi ro không xác minh được suffix.
4. Với nhóm B và C, nâng cấp có điều kiện khi mật khẩu được kiểm chứng theo đúng chính sách.
5. Theo dõi lỗi đăng nhập và reset, không xuất dữ liệu mật khẩu hoặc hash; chuẩn bị hỗ trợ người dùng bị ảnh hưởng.
6. Đảm bảo tất cả phiên bản ứng dụng có thể verify cả bcrypt legacy cần giữ và Argon2id mới trong thời gian chuyển đổi.
7. Khi đủ điều kiện, ngừng tạo bcrypt hash mới và lên kế hoạch loại bỏ đường verifier legacy theo tỷ lệ di trú thực tế.

Không có “thủ thuật” tăng salt, cost hay mã hóa thêm cột DB nào có thể khôi phục phần mật khẩu đã bị bỏ qua bởi hàm bcrypt cũ.

## 12. Các sai lầm cần tránh

| Nhận định / thao tác sai | Hệ quả | Cách xử lý đúng |
|---|---|---|
| “bcrypt hỗ trợ tối đa 72 **ký tự**” | Unicode có thể vượt 72 byte dù số ký tự nhỏ hơn | Kiểm tra byte sau encoding ổn định |
| “Mật khẩu 100 byte sẽ an toàn hơn vì dài hơn” | Với bcrypt cắt ngầm, byte 73 trở đi không được xác minh | Không cắt ngầm; chuyển sang KDF hỗ trợ dài |
| “Cost cao sửa được giới hạn 72 byte” | Chi phí thử tăng nhưng suffix vẫn bị bỏ qua | Xử lý giới hạn đầu vào và tương thích riêng |
| “Hash khác sau đổi mật khẩu tức bí mật đã thay đổi” | Salt mới có thể tạo hash khác dù 72 byte hiệu dụng không đổi | Đánh giá chính sách đổi mật khẩu và legacy truncation |
| “Thư viện bcrypt nào cũng cắt ngầm” | Một số phiên bản báo lỗi, gây mất đăng nhập khi di trú | Kiểm thử đúng thư viện, phiên bản và API |
| “`len(password)` là độ dài byte” | Đếm code point hoặc UTF-16 code unit thay vì UTF-8 byte | Đo `len(password.encode("utf-8"))` hoặc tương đương |
| “Tiền băm SHA-256 tùy ý trước bcrypt là xong” | Có thể tạo schema mới khó kiểm soát, lỗi NUL/encoding và các rủi ro khác | Chọn scheme đã đánh giá hoặc chuyển Argon2id |
| “bcrypt legacy khớp nghĩa là xác minh toàn bộ suffix dài” | Có thể chấp nhận hoặc đặt lại credential từ dữ liệu chưa chứng minh | Step-up/đặt lại mật khẩu theo chính sách |
| “Cứ hash thêm digest bcrypt cũ bằng Argon2id” | Không tạo bảo vệ tương đương việc hash từ mật khẩu thực và không xóa rủi ro cũ | Rehash từ mật khẩu mới/được xác minh, hoặc reset |
| “MFA cho phép bỏ qua việc lưu password hash an toàn” | Password vẫn có thể bị lộ, tái sử dụng ở dịch vụ khác | Kết hợp KDF mạnh với MFA/passkey và chống lạm dụng |

## 13. Checklist triển khai và câu hỏi tự kiểm tra

**Checklist:**

- [ ] Đã kiểm tra hành vi bcrypt >72 byte của đúng thư viện/phiên bản đang triển khai.
- [ ] Luồng tạo hash bcrypt mới **không cắt ngầm** và có chính sách byte-length rõ ràng.
- [ ] Frontend và backend hiểu khác biệt ký tự Unicode, UTF-16 code unit và UTF-8 byte.
- [ ] Không tự trim/normalize hoặc thay encoding làm thay đổi mật khẩu giữa create/verify.
- [ ] Đã phân loại hoặc có chiến lược an toàn cho bcrypt legacy từng cho phép đầu vào vượt 72 byte.
- [ ] Không tự động coi suffix vượt 72 byte đã được chứng minh chỉ vì verify legacy khớp.
- [ ] Có phương án step-up, reset và phục hồi an toàn khi đổi thư viện/thuật toán.
- [ ] Bcrypt hash dùng salt ngẫu nhiên riêng, cost đã benchmark và định dạng lưu trữ đầy đủ.
- [ ] Có lộ trình Argon2id/scrypt hoặc KDF thích hợp cho mật khẩu dài, cùng giới hạn tài nguyên.
- [ ] Luồng đăng nhập có rate limiting, giới hạn verify đồng thời, MFA/passkey khi phù hợp.
- [ ] Không log mật khẩu, tiền tố mật khẩu, hash đầy đủ, OTP hoặc token.
- [ ] Triển khai canary/rollback không làm mất khả năng verify hash đã tạo bằng thuật toán mới.

**Câu hỏi tự kiểm tra:**

1. Vì sao `"a" * 71 + "é"` vượt giới hạn 72 byte dù có 72 ký tự theo Python?
2. Nếu hai mật khẩu có cùng 72 byte đầu nhưng suffix khác nhau, verifier bcrypt legacy cắt ngầm có thể trả kết quả gì?
3. Vì sao tăng cost hoặc thay salt không sửa được việc suffix bị bỏ qua?
4. Tại sao không nên chỉ dùng `password.length` của JavaScript để áp giới hạn bcrypt UTF-8?
5. Khi thư viện bcrypt mới bắt đầu báo lỗi cho mật khẩu >72 byte, những người dùng nào có thể bị ảnh hưởng?
6. Điều gì chưa được chứng minh nếu bcrypt legacy verify thành công với một đầu vào 100 byte?
7. Vì sao việc tự động rehash toàn bộ 100 byte sang Argon2id có thể làm thay đổi bí mật mà hệ thống chưa kiểm chứng?
8. Khi nào nên chuyển sang Argon2id thay vì xây dựng cơ chế tiền băm tùy biến trước bcrypt?
9. Một hash bcrypt 60 ký tự có nói lên độ dài mật khẩu ban đầu hay không?
10. Tại sao di trú thuật toán phải có cơ chế giữ tương thích khi rollback ứng dụng?

**Ghi nhớ:** giới hạn lịch sử của bcrypt là **72 byte đầu vào** ở nhiều triển khai thông dụng. Byte khác ký tự; việc cắt ngầm có thể khiến những mật khẩu dài khác nhau được xác minh như nhau. Thiết kế an toàn cần xác định chính xác hành vi thư viện, kiểm tra byte-length rõ ràng, tránh tự sửa bí mật người dùng và **đặc biệt thận trọng với hash legacy khi nâng cấp**. Salt, cost, MFA và thuật toán KDF mạnh hơn là các lớp bảo vệ bổ sung, nhưng không thể chứng minh một phần mật khẩu mà verifier cũ chưa từng kiểm tra.
