# Giới hạn của bcrypt

**bcrypt** là một thuật toán password hashing được sử dụng rộng rãi để lưu và xác minh mật khẩu mà không giữ mật khẩu gốc trong cơ sở dữ liệu. bcrypt có **salt riêng** và hệ số chi phí (*cost factor*) để khiến việc thử một mật khẩu ứng viên tốn tài nguyên hơn so với dùng trực tiếp SHA-256 hoặc SHA-512. Tuy vậy, bcrypt có những **giới hạn về độ dài đầu vào, đặc tính bộ nhớ, tương thích phiên bản và hiệu chỉnh hiệu năng** mà đội phát triển cần hiểu trước khi triển khai hoặc duy trì một hệ thống đăng nhập.

Bài học thuộc chương **bcrypt** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trong mục tiêu lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, bài này trả lời câu hỏi: **bcrypt bảo vệ được đến đâu và những tình huống nào cần đặc biệt cẩn thận?** Nội dung liên hệ bcrypt với salt, lựa chọn cost, Argon2id, scrypt, PBKDF2, nâng cấp hash và các biện pháp bảo vệ luồng đăng nhập.

> **Thông điệp chính:** bcrypt vẫn có thể là một lựa chọn phù hợp để **xác minh các hash hiện có** nếu dùng thư viện được bảo trì, salt riêng và cost đủ mạnh. Tuy nhiên, nhiều triển khai bcrypt có giới hạn hiệu dụng **72 byte đầu vào**, không có tham số điều chỉnh dung lượng RAM như Argon2id, và không tự giải quyết các cuộc tấn công bằng mật khẩu đã bị lộ, phishing hay dò đoán trực tuyến.

## 1. bcrypt bảo vệ điều gì, và không bảo vệ điều gì?

Khi đăng ký, máy chủ có thể dùng bcrypt để tạo bản ghi:

```text
Mật khẩu mới
    |
    +-- salt ngẫu nhiên riêng cho bản ghi
    +-- cost do chính sách server quy định
    |
    v
  bcrypt  --------------------------> chuỗi hash để lưu

Khi đăng nhập:
Mật khẩu ứng viên + chuỗi hash đã lưu
    |
    v
  verify của thư viện bcrypt -------> đúng / sai
```

Sau khi database bị lộ, người có hash và salt không thể **giải mã** bcrypt để lấy ngay mật khẩu gốc. Nhưng họ có thể chọn một ứng viên, chạy bcrypt với salt và cost tương ứng rồi so với kết quả đã lưu. Vì vậy, bcrypt làm tăng **chi phí của từng lần đoán**, không làm quá trình đoán trở nên bất khả thi.

| Tình huống | bcrypt giúp được gì? | Giới hạn còn lại |
| --- | --- | --- |
| Lộ bản dump chứa hash và salt | Làm phép thử ứng viên tốn CPU hơn hàm băm nhanh | Mật khẩu yếu vẫn có thể bị thử ra bằng từ điển hoặc mẫu phổ biến |
| Hai người dùng chọn cùng mật khẩu | Salt riêng khiến hash thông thường khác nhau | Salt không ngăn người dùng tái sử dụng mật khẩu ở nhiều nơi |
| Kẻ tấn công đã biết plaintext từ dịch vụ khác | Hash của dịch vụ hiện tại không tiết lộ thêm mật khẩu gốc | Mật khẩu đúng vẫn có thể được nhập trực tiếp qua endpoint |
| Lừa nhập mật khẩu vào trang giả | Không có tác dụng trước khi mật khẩu tới server thật | Cần chống phishing, MFA/passkey và bảo vệ thiết bị |
| Dò đoán trực tuyến với nhiều yêu cầu | Mỗi lần xác minh có chi phí tính | Cần rate limiting, phát hiện lạm dụng và trần tài nguyên |
| Máy chủ bị chiếm quyền khi xử lý đăng nhập | Dữ liệu hash lưu trữ vẫn không phải plaintext | Đối thủ có thể ghi lại mật khẩu lúc người dùng nhập hoặc đánh cắp phiên |

bcrypt là **password hash một chiều**, khác với **mã hóa thông thường** có khóa cho phép giải mã. Hệ thống không được lưu mật khẩu mã hóa để giải mã ở mỗi lần đăng nhập chỉ vì muốn đơn giản hóa việc kiểm tra.

## 2. Giới hạn quan trọng nhất: 72 **byte**, không phải 72 ký tự

Đây là vấn đề dễ bị bỏ qua khi ứng dụng hỗ trợ mật khẩu dài hoặc mật khẩu Unicode. Theo thiết kế và thực tế của nhiều phiên bản bcrypt, đầu vào chỉ có **72 byte đầu** ảnh hưởng đến kết quả. Phần sau byte thứ 72 có thể bị **bỏ qua âm thầm** trong các thư viện cũ. Một số phiên bản thư viện hiện đại chuyển sang **báo lỗi** khi đầu vào vượt 72 byte; hành vi cụ thể phải được kiểm chứng theo phiên bản đang chạy.

Giả sử một triển khai cũ **âm thầm cắt** sau 72 byte:

```text
P1 = [72 byte giống nhau] + "A"
P2 = [72 byte giống nhau] + "B"

bcrypt_cu(P1, salt, cost) == bcrypt_cu(P2, salt, cost)
```

Ở tình huống đó, **phần đuôi khác nhau không tham gia xác minh**. Người dùng có thể tưởng họ có một mật khẩu dài hơn, nhưng hệ thống thực tế chỉ dựa vào một tiền tố. Ví dụ là cách minh họa *hành vi của triển khai có cắt ngầm*; không phải mọi phiên bản thư viện hiện nay đều chấp nhận đầu vào quá 72 byte.

### Vì sao Unicode khiến lỗi này dễ xảy ra?

Độ dài ký tự hiển thị không nhất thiết bằng số byte UTF-8:

| Mật khẩu mẫu minh họa | Số ký tự theo Python `len` | Số byte UTF-8 | Ý nghĩa |
| --- | ---: | ---: | --- |
| `"a" * 72` | 72 | 72 | Vừa đúng giới hạn 72 byte |
| `"a" * 73` | 73 | 73 | Vượt giới hạn một byte |
| `"é" * 36` | 36 | 72 | Có thể dùng hết giới hạn chỉ bằng 36 ký tự |
| `"é" * 37` | 37 | 74 | Vượt giới hạn dù ít hơn 72 ký tự |
| `"🔒" * 18` | 18 | 72 | Mỗi biểu tượng này chiếm 4 byte UTF-8 |
| `"🔒" * 19` | 19 | 76 | Vượt 72 byte dù chỉ có 19 biểu tượng |

Ví dụ đếm byte với Python:

```python
samples = [
    "a" * 72,
    "a" * 73,
    "é" * 36,
    "é" * 37,
    "🔒" * 18,
    "🔒" * 19,
]

for value in samples:
    print(len(value), len(value.encode("utf-8")))
```

Đoạn mã chỉ in **số lượng ký tự và byte của các chuỗi mẫu**, không dùng với mật khẩu thật và không ghi mật khẩu người dùng vào log. Với Unicode, ký tự có dấu có thể được biểu diễn theo các chuỗi mã khác nhau (*Unicode normalization*); số code point, số ký tự hiển thị và số byte đều có thể khác nhau.

### Hậu quả của cắt ngầm

- Hai mật khẩu khác nhau ở phần **sau byte thứ 72** có thể được chấp nhận như nhau.
- Một thay đổi mật khẩu chỉ ở phần đuôi có thể **không làm thay đổi bí mật hiệu dụng** trong hệ thống cũ.
- Kiểm tra độ dài dựa trên `len(password)` thay vì số byte UTF-8 có thể chấp nhận dữ liệu mà thư viện bcrypt không xử lý như người dùng kỳ vọng.
- Khi di chuyển sang thuật toán mới đọc **toàn bộ mật khẩu**, logic rehash có thể vô tình thay đổi bí mật thực tế dùng để xác minh.

**Không cắt mật khẩu âm thầm** trong ứng dụng. Nếu buộc phải tạo hash bcrypt mới và thư viện giới hạn 72 byte, cần có chính sách đầu vào rõ ràng, kiểm tra **số byte sau khi mã hóa**, phản hồi lỗi phù hợp và nhất quán khi đăng ký, đổi mật khẩu và đăng nhập. Với hệ thống cần hỗ trợ mật khẩu/passphrase dài hơn, nên cân nhắc **chuyển sang Argon2id** thay vì giới hạn trải nghiệm người dùng để phù hợp một thuật toán cũ.

## 3. Cắt ngầm, ký tự NUL và các vấn đề mã hóa đầu vào

Không thể coi `password` là “chuỗi ký tự” trừu tượng rồi để từng ngôn ngữ hoặc thư viện tự quyết định byte đưa vào bcrypt. Điều cần nhất quán qua mọi lần xác minh là **biểu diễn byte chính xác** của mật khẩu.

**Những khác biệt có thể làm thay đổi kết quả:**

1. **Mã hóa ký tự:** cùng ký tự trông giống nhau nhưng backend dùng UTF-8, UTF-16 hoặc một bộ mã khác sẽ tạo byte đầu vào khác nhau.
2. **Chuẩn hóa Unicode:** một chữ cái có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc ký tự cơ sở cộng dấu tổ hợp. Nếu hệ thống chuẩn hóa ở lúc đăng ký nhưng không làm tương tự khi đăng nhập, mật khẩu hợp lệ có thể bị từ chối.
3. **Cắt theo byte/chuỗi:** cắt chuỗi Unicode theo byte tùy tiện có thể tạo chuỗi byte không còn là UTF-8 hợp lệ, hoặc làm phần đuôi bị bỏ qua.
4. **Byte NUL (`0x00`):** các phiên bản triển khai dựa vào chuỗi kết thúc bằng NUL hoặc cách xử lý dữ liệu nhị phân đặc biệt có thể có hành vi khác nhau. Không được suy ra mọi thư viện bcrypt hiện đại xử lý byte NUL giống nhau.
5. **Tiền xử lý không nhất quán:** tự `trim` khoảng trắng, đổi chữ hoa thành chữ thường hoặc thêm/bỏ dấu khi tạo hash mà không làm tương ứng khi verify dẫn đến mất tương thích và có thể giảm độ khó đoán.

Với ứng dụng mới, tốt nhất là chọn một chính sách đầu vào **nhất quán, có thể kiểm thử, có tài liệu**, dùng thư viện đáng tin cậy và tránh tự thay đổi mật khẩu người dùng. Nếu triển khai cũ đã có quy tắc mã hóa/chuẩn hóa đặc biệt, phải giữ khả năng xác minh đúng bản ghi cũ trong giai đoạn chuyển đổi; không tự ý đổi quy tắc toàn hệ thống làm người dùng không đăng nhập được.

### Vì sao không tùy tiện “băm trước bcrypt”?

Một hướng thường được đề xuất để xử lý giới hạn 72 byte là tạo một digest nhanh từ toàn bộ mật khẩu, sau đó đưa digest vào bcrypt. Tuy nhiên, **tự thêm bước băm** có thể tạo lỗi mới:

- Digest dạng **byte nhị phân** có thể chứa byte NUL; với một số cách xử lý đầu vào bcrypt cũ, điều này gây mất dữ liệu hiệu dụng.
- Nếu dùng SHA-256 rồi biểu diễn dưới dạng **hex** hoặc Base64, kết quả có định dạng khác với byte digest gốc; chọn/đổi định dạng giữa các lần triển khai sẽ làm **không xác minh được bản ghi cũ**.
- Một số thiết kế “pre-hash rồi bcrypt” từng gặp vấn đề khi tiền xử lý không phân tách miền, có giá trị băm được dùng lại hoặc kết hợp sai với secret; không nên tùy tiện áp dụng công thức mạng xã hội.
- Việc tự thay đổi cách dẫn xuất mà **không ghi nhận phiên bản sơ đồ** làm nâng cấp, khôi phục và kiểm toán khó khăn.

Nếu có yêu cầu tương thích bắt buộc với bcrypt và cần hỗ trợ mật khẩu rất dài, chỉ sử dụng **sơ đồ pre-hashing đã được đánh giá và ghi lại chính xác** theo tài liệu bảo mật của thư viện/kiến trúc (ví dụ một sơ đồ có HMAC, mã hóa đầu ra an toàn và quản lý pepper đúng chuẩn nếu thiết kế yêu cầu). Trong phần lớn hệ thống mới, giải pháp rõ ràng hơn là dùng **Argon2id** với giao diện password hashing hiện đại.

## 4. bcrypt tăng chi phí CPU nhưng không có memory cost điều chỉnh như Argon2id

Thuật toán bcrypt dùng cơ chế dẫn xuất dựa trên Blowfish với bước thiết lập khóa được lặp theo cost. Người triển khai thường thấy tham số `rounds` hoặc `cost`, ví dụ `cost=12`. Mức công việc nội bộ tăng xấp xỉ theo lũy thừa hai khi cost tăng:

\[
\text{khối lượng công việc} \propto 2^{\mathrm{cost}}.
\]

Đây là mô hình chi phí tính toán tương đối; **không** có nghĩa `cost=12` chạy 12 lượt hoặc 12 giây. Một đơn vị tăng cost thường khiến số công việc tăng khoảng gấp đôi, nhưng độ trễ đo thực tế còn phụ thuộc thư viện, CPU, tải đồng thời, bộ nhớ đệm và môi trường máy.

| Cost minh họa | Quy mô công việc tương đối | So với cost 10 |
| ---: | ---: | ---: |
| 10 | \(2^{10}\) | 1× |
| 11 | \(2^{11}\) | 2× |
| 12 | \(2^{12}\) | 4× |
| 13 | \(2^{13}\) | 8× |
| 14 | \(2^{14}\) | 16× |

Bảng thể hiện **sự tăng tương đối theo cost**, không phải benchmark thời gian tuyệt đối, không phải ước lượng số mật khẩu mỗi giây trên GPU và không phải khuyến nghị mọi dịch vụ dùng cost 14.

### Giới hạn về memory hardness

bcrypt cần bộ nhớ nội bộ để tính toán, nhưng không có **tham số vùng nhớ lớn có thể điều chỉnh độc lập** như `memory_cost` của Argon2id, hoặc các tham số có thể tạo vùng làm việc lớn của scrypt. Vì vậy, bcrypt thường được mô tả là **chủ yếu tăng chi phí tính toán**, ít có khả năng làm tăng đáng kể **chi phí RAM/VRAM cho mỗi phép thử** theo chính sách.

Điều này quan trọng trong mô hình kẻ tấn công dùng GPU/ASIC để thử nhiều ứng viên song song:

- **Argon2id và scrypt** có thể đặt vùng làm việc bộ nhớ đáng kể cho mỗi phép tính, tác động tới dung lượng và băng thông cần thiết khi chạy hàng loạt ứng viên.
- **bcrypt** cũng có chi phí tính toán và không “miễn phí” trên GPU/ASIC, nhưng không thể tăng vùng nhớ làm việc hàng chục MiB theo kiểu Argon2id.
- **PBKDF2** thường tăng số lượt chạy PRF/HMAC và có đặc tính chi phí chủ yếu dựa trên CPU/tính toán, không có núm điều chỉnh bộ nhớ lớn tương tự.

Không có nghĩa bcrypt “đã bị phá” hoặc **mọi hash bcrypt đều không an toàn**. Giá trị bảo vệ phụ thuộc mật khẩu, salt, cost, thư viện, phần cứng tấn công và bối cảnh. Nhưng khi chọn cơ chế mới, **Argon2id** thường được ưu tiên nhờ khả năng điều chỉnh bộ nhớ, thời gian và song song.

## 5. Giới hạn cost và nguy cơ quá tải máy chủ

Tăng cost sẽ làm **đắt hơn** mỗi phép thử của kẻ tấn công nhưng cũng khiến **mỗi lần đăng ký/đăng nhập hợp lệ** tốn thêm thời gian. Một dịch vụ có vài lần verify mỗi giây sẽ chịu tải khác với dịch vụ có hàng nghìn yêu cầu cùng lúc.

Ví dụ định tính: nếu `cost=12` được đo là 200 ms cho một lần verify đơn lẻ trên máy thử nghiệm, tăng lên `cost=13` **có thể** khiến công việc tăng khoảng hai lần, nhưng không thể khẳng định độ trễ mọi request sẽ là đúng 400 ms. Khi nhiều request cùng tranh chấp CPU, p95/p99 có thể tăng mạnh hơn.

Khi hiệu chỉnh cost cần đo:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| **Độ trễ** | p50/p95/p99 cho một lần đăng nhập và reset mật khẩu là bao nhiêu? |
| **CPU và lượng request đồng thời** | Có bao nhiêu phép bcrypt có thể chạy song song mà không tăng hàng đợi quá mức? |
| **Giới hạn tài nguyên** | Container/host bị giới hạn CPU hoặc chung tài nguyên với dịch vụ khác không? |
| **Đăng nhập bất thường** | Bot có thể gửi hàng loạt request khiến server phải thực hiện KDF tốn CPU không? |
| **Hash cũ và hash mới** | Những tài khoản dùng cost cũ được xác minh và nâng cấp thế nào? |
| **Mục tiêu bảo vệ** | Cost tăng có đủ giá trị chống dò đoán ngoại tuyến so với ngân sách vận hành không? |

Nên bắt đầu từ hướng dẫn hiện hành của thư viện và chính sách tổ chức, sau đó **benchmark trên máy thực với tải đại diện**. Trần số phép verify hoạt động cùng lúc, rate limiting, phát hiện credential stuffing và xử lý hàng đợi có giới hạn giúp giảm rủi ro **từ chối dịch vụ** khi chi phí mỗi lần xác minh tăng cao.

Không được tăng cost đến mức người dùng hợp lệ không thể đăng nhập. Đồng thời, không giảm cost xuống mức quá thấp chỉ vì một bài benchmark đo trên thiết bị chậm; cần cân nhắc kiến trúc, nâng tài nguyên và cơ chế giới hạn truy cập.

## 6. Salt và định dạng hash của bcrypt: điểm mạnh nhưng cũng là yêu cầu tương thích

Một bcrypt hash phổ biến được lưu ở định dạng chuỗi `modular crypt` khoảng **60 ký tự**, có thể biểu diễn:

```text
$2b$12$<22 ký tự salt đã mã hóa><31 ký tự hash đã mã hóa>
 |  |             |                     |
 |  |             |                     +-- phần xác minh
 |  |             +-- salt riêng cho bản ghi
 |  +-- cost = 12
 +-- mã định danh biến thể bcrypt
```

**Cấu trúc trên là mô tả**, không phải một hash hợp lệ có thể đưa vào thư viện để xác minh. Chuỗi thực tế thường chứa:

- **Prefix/định danh biến thể** như `$2a$`, `$2b$` và trong một số hệ sinh thái `$2y$`.
- **Cost** được mã hóa để thuật toán verify dùng đúng giá trị lúc hash được tạo.
- **Salt ngẫu nhiên 128 bit**, thường được mã hóa thành 22 ký tự theo bảng mã bcrypt.
- **Phần kết quả hash**, thường mã hóa thành 31 ký tự.

Salt **không bí mật** và phải được sinh ngẫu nhiên **riêng cho mỗi bản ghi**; thư viện có thể tạo salt bằng API như `gensalt`. Hai tài khoản cùng mật khẩu nhưng salt khác nhau thường có hash khác nhau. Khi verify, thư viện đọc cost và salt từ bản ghi, không sinh salt mới.

### Lưu ý về các prefix `$2a$`, `$2b$`, `$2y$`

Các prefix phản ánh **lịch sử triển khai và cách sửa lỗi tương thích**, chứ không nên bị xử lý như những nhãn tùy ý có thể thay thế bằng thao tác sửa chuỗi. Một số phiên bản cũ từng có vấn đề khi diễn giải byte đầu vào, nên việc đổi prefix bằng cách thay ký tự **không tương đương rehash an toàn**.

Khi gặp dữ liệu bcrypt cũ, cần:

1. Xác định **thư viện và phiên bản đã tạo** hash, nếu có thể, cùng quy tắc mã hóa/mật khẩu đầu vào.
2. Kiểm tra phiên bản thư viện hiện tại **có hỗ trợ xác minh prefix đó** không; một số thư viện không hỗ trợ tất cả biến thể.
3. Dùng bộ **test vector tương thích** được chuẩn bị trong môi trường an toàn cho dữ liệu cũ, đặc biệt với mật khẩu chứa ký tự đa byte hoặc quá 72 byte.
4. Xác minh theo định dạng cũ trước khi **rehash bằng chính sách mới**; nếu không thể xác minh một cách đáng tin cậy, chuyển sang **đặt lại mật khẩu an toàn**.

Không tạo hash mới bằng một prefix cũ chỉ để giữ hình thức dữ liệu quen thuộc, và không tự sửa giá trị `$2a$` thành `$2b$` trong database để “nâng cấp” vì điều đó có thể làm mất khả năng xác minh hoặc thay đổi ý nghĩa của dữ liệu cũ.

## 7. Ví dụ Python: tạo và xác minh bcrypt trong giới hạn byte

Ví dụ sau sử dụng thư viện Python `bcrypt`. Nó **từ chối đầu vào dài hơn 72 byte UTF-8** trước khi tạo hash mới hoặc xác minh trong chính sách minh họa. Cách kiểm tra này tránh phụ thuộc vào việc phiên bản thư viện có cắt ngầm hay báo lỗi khi vượt giới hạn.

```python
import bcrypt

MAX_BCRYPT_PASSWORD_BYTES = 72
EXAMPLE_COST = 12  # Chỉ dùng minh họa; benchmark trước khi triển khai.


def _utf8_bcrypt_input(password: str) -> bytes:
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError("Password exceeds bcrypt's 72-byte input limit")
    return encoded


def create_bcrypt_record(password: str) -> bytes:
    candidate = _utf8_bcrypt_input(password)
    salt = bcrypt.gensalt(rounds=EXAMPLE_COST)
    return bcrypt.hashpw(candidate, salt)


def verify_bcrypt_record(password: str, saved_hash: bytes) -> bool:
    try:
        candidate = _utf8_bcrypt_input(password)
        return bcrypt.checkpw(candidate, saved_hash)
    except ValueError:
        # Ứng dụng thực tế cần phân biệt lỗi cấu hình/dữ liệu ở log kỹ thuật
        # an toàn, nhưng không tiết lộ chi tiết ra phản hồi đăng nhập.
        return False


record = create_bcrypt_record("example-only-unique-password")
assert verify_bcrypt_record("example-only-unique-password", record)
assert not verify_bcrypt_record("wrong-password", record)
```

Những điểm cần hiểu:

- `bcrypt.gensalt()` dùng nguồn ngẫu nhiên phù hợp của thư viện để tạo salt mới và gắn cost. **Mỗi lần tạo hash cần salt riêng**.
- `bcrypt.hashpw()` tạo hash; `bcrypt.checkpw()` xác minh ứng viên với hash lưu trữ. Không viết hàm so sánh hash tùy ý và không gọi `gensalt()` khi verify.
- `password.encode("utf-8")` được dùng nhất quán trong ví dụ; **không tự trim, viết thường hoặc sửa ký tự đầu vào**.
- Dịch vụ cần kiểm tra chính sách mật khẩu, không log plaintext, giới hạn tài nguyên và quản lý lỗi trước khi dùng trong production.
- Hash được lưu dưới dạng `bytes` trong ví dụ. Nếu database lưu chuỗi, chuyển đổi đúng định dạng ASCII mà thư viện cung cấp, không làm thay đổi nội dung hash.

**Giới hạn quan trọng của ví dụ:** cách từ chối đầu vào quá 72 byte chỉ thích hợp khi ứng dụng kiểm soát được chính sách bcrypt mới. Với dữ liệu **legacy đã cắt ngầm**, áp dụng thay đổi này có thể khiến người dùng từng đăng ký mật khẩu dài không còn đăng nhập được, mặc dù phần tiền tố từng được chấp nhận. Luồng chuyển đổi legacy cần được phân tích riêng ở phần sau.

## 8. Vì sao không được dựa vào hash bcrypt để nhận biết mật khẩu đã vượt 72 byte?

Bản ghi bcrypt có thể cho biết **cost, salt, kết quả và prefix**, nhưng thông thường **không chứa độ dài mật khẩu ban đầu**. Nếu thư viện cũ đã cắt từ byte 73 trở đi trước khi tạo hash, kết quả lưu không cho biết người dùng nhập 72 byte hay 100 byte.

Giả sử người dùng đã đăng ký chuỗi:

```text
P = <72 byte đầu> + <phần đuôi người dùng chọn>
```

Trong một hệ thống cũ cắt ngầm, bước verify có thể chấp nhận **bất kỳ đuôi nào** sau 72 byte đầu. Điều này gây khó khăn khi nâng cấp sang Argon2id (vốn xử lý toàn bộ đầu vào được truyền cho thuật toán):

1. Người dùng nhập `<72 byte đầu> + "suffix-1"`.
2. Bcrypt cũ xác minh thành công dù mật khẩu đã đăng ký ban đầu có thể kết thúc bằng `"suffix-2"`.
3. Nếu ứng dụng **tự động rehash toàn bộ chuỗi vừa nhập** bằng Argon2id, hệ thống đang chọn `"suffix-1"` làm mật khẩu mới, trong khi bcrypt cũ **chưa từng xác thực sự khác biệt giữa các đuôi**.

Đây không phải phép chuyển đổi tương đương và có thể gây **khóa tài khoản hoặc đổi bí mật ngoài ý muốn**. Nếu đối thủ biết tiền tố 72 byte, họ cũng có thể lựa chọn phần đuôi và gây ảnh hưởng tới việc chuyển đổi.

### Phương án an toàn cho legacy bị cắt ngầm

- **Nhận diện nhóm tài khoản rủi ro** dựa trên phiên bản/thư viện cũ, thời gian vận hành và đặc điểm chính sách đầu vào. Không giả định database hash tự chứa bằng chứng mật khẩu gốc dài bao nhiêu.
- **Không tự rehash toàn bộ ứng viên dài hơn 72 byte** sau khi chỉ xác minh nó bằng bcrypt có cắt ngầm. Xác minh bcrypt khi ấy chưa chứng minh giá trị của phần đuôi.
- **Yêu cầu đặt mật khẩu mới qua luồng an toàn** nếu không thể tin cậy toàn bộ mật khẩu cũ; áp dụng xác minh danh tính phù hợp, MFA và các biện pháp chống chiếm quyền trong bước reset.
- **Ghi phiên bản thuật toán và trạng thái chuyển đổi** trong metadata; xác minh legacy theo đúng sơ đồ cũ nếu còn được cho phép, rồi đưa người dùng sang chính sách mới.
- **Không âm thầm cắt 72 byte để chuyển sang Argon2id**, vì điều đó có thể cố định lại một bí mật mà người dùng tưởng là dài hơn, và làm quy tắc đăng nhập mới khó hiểu.

Với mật khẩu cũ chưa chắc vượt giới hạn, có thể nâng cấp từ bcrypt sang Argon2id **sau khi xác minh hợp lệ**, nhưng phải giải quyết chính sách mã hóa, tính tương thích và những ngoại lệ legacy ở trên. Những tài khoản không đăng nhập trong thời gian chuyển đổi có thể cần reset thay vì duy trì bcrypt cũ vô thời hạn.

## 9. Chuyển bcrypt sang Argon2id theo vòng đời hash

Một mô hình chuyển đổi tổng quát:

```mermaid
flowchart TD
    A["Người dùng đăng nhập"] --> B["Đọc algorithm, prefix và hash đã lưu"]
    B --> C{"Loại bản ghi?"}
    C -->|Argon2id hiện hành| D["Verify và tiếp tục các kiểm tra xác thực"]
    C -->|bcrypt legacy| E["Verify bằng bộ xác minh tương thích"]
    E --> F{"Độ dài / sơ đồ legacy đáng tin cậy?"}
    F -->|Không| G["Yêu cầu reset mật khẩu an toàn"]
    F -->|Có| H["Tạo hash Argon2id mới với salt riêng"]
    H --> I["Ghi cập nhật có điều kiện, giữ metadata"]
    I --> D
```

Những yêu cầu chính:

1. **Lưu nhận dạng thuật toán:** có thể dựa trên định dạng `$2b$...` hoặc metadata riêng; Argon2id có chuỗi dạng `$argon2id$...`. Không bắt tất cả bản ghi cũ dùng thuật toán mới mà không phân loại.
2. **Xác minh với thư viện đúng:** bcrypt hash cũ phải được xác minh bằng đúng quy tắc byte và phiên bản phù hợp. Đừng dùng `Argon2id.verify` với chuỗi bcrypt.
3. **Quyết định có thể rehash an toàn không:** đặc biệt xem xét legacy truncation, Unicode và tiền xử lý.
4. **Tạo hash mới từ mật khẩu vừa nhập sau xác minh hợp lệ:** thư viện Argon2id tự sinh **salt mới**, dùng memory/time cost đã hiệu chỉnh trên tải thật và lưu metadata.
5. **Cập nhật nguyên tử/có điều kiện:** chỉ thay bản ghi khi bản gốc chưa bị một luồng đổi mật khẩu khác thay thế, tránh ghi đè thay đổi hợp lệ.
6. **Giám sát tiến độ:** số bản ghi còn bcrypt, các phiên bản prefix, độ trễ đăng nhập, lỗi verify và số tài khoản cần reset.

Không thể “tăng cost” của bcrypt hoặc chuyển thành Argon2id **chỉ bằng cách hash lại chuỗi hash cũ** rồi coi như có bản ghi của mật khẩu gốc. Việc hash lại hash chỉ tạo một bí mật khác theo một giao thức khác, không thay thế được xác minh mật khẩu gốc.

Nếu database hash cũ đã bị đánh cắp, việc chuyển sang Argon2id **không thu hồi bản copy cũ** của kẻ tấn công. Cần đánh giá đặt lại mật khẩu, thu hồi phiên và thông báo người dùng theo mức độ sự cố.

## 10. bcrypt cũng có giới hạn ở cấp luồng đăng nhập

Một hệ thống có cost mạnh và salt riêng vẫn có thể bị chiếm tài khoản nếu luồng đăng nhập không được bảo vệ:

| Nguy cơ | bcrypt có tự giải quyết? | Biện pháp bổ sung |
| --- | --- | --- |
| **Credential stuffing** bằng mật khẩu lấy từ dịch vụ khác | Không; đối thủ đã biết plaintext đúng | Mật khẩu duy nhất từng dịch vụ, MFA/passkey, phát hiện đăng nhập bất thường |
| **Brute force trực tuyến** | Không chặn request; tăng cost còn làm server tiêu tốn CPU | Rate limit đa tín hiệu, quota, trần verify đồng thời, phát hiện bot |
| **Phishing/giả mạo trang đăng nhập** | Không; mật khẩu có thể bị lấy trước khi hash | Passkey/WebAuthn, phòng chống phishing, bảo vệ giao diện và domain |
| **Lộ mật khẩu qua log/trace** | Không | Redaction, không đưa mật khẩu vào URL, analytics hay hệ thống sự kiện |
| **Nghe lén đường truyền** | Không | TLS và bảo vệ phiên |
| **Mật khẩu yếu, phổ biến** | Mỗi phép thử tốn CPU hơn nhưng ứng viên có thể bị thử rất sớm | Kiểm tra giá trị đã lộ/phổ biến, hỗ trợ password manager và passphrase ngẫu nhiên |
| **Đánh cắp cookie/refresh token** | Không | Cookie an toàn, quản lý vòng đời token, thu hồi và giám sát phiên |
| **Khôi phục tài khoản kém an toàn** | Không | Token reset một lần, thời hạn ngắn, xác minh và chống lạm dụng |

**Salt** không cần bí mật. **Pepper**, nếu hệ thống sử dụng, cần được giữ tách khỏi database và quản lý như bí mật phía máy chủ, nhưng **không thay** KDF và salt. Không tự nối pepper vào mật khẩu rồi đưa qua bcrypt, bởi **72 byte đầu vào** có thể làm pepper bị cắt hoặc khiến sơ đồ không hoạt động như dự kiến. Thiết kế pepper với bcrypt phải là sơ đồ đã được kiểm chứng và có kế hoạch xoay khóa rõ ràng.

Đăng nhập thật cũng phải xử lý những bản ghi lỗi thời hoặc không hợp lệ mà không rò thông tin về tài khoản; điều này không có nghĩa mọi yêu cầu phải làm một phép bcrypt đắt bằng nhau trong mọi trường hợp mà cần thiết kế và đo phương án chống enumeration phù hợp.

## 11. Tình huống thực hành: chính sách 100 ký tự nhưng hash chỉ xét 72 byte

**Bối cảnh:** một ứng dụng cho phép mật khẩu dài tới 100 ký tự ở form đăng ký. Backend dùng một phiên bản bcrypt cũ có hành vi **âm thầm bỏ byte từ vị trí 73 trở đi**. Đội sản phẩm vừa triển khai chính sách mới cho phép Unicode và khuyến khích người dùng dùng passphrase rất dài.

Một người dùng tạo mật khẩu gồm 70 ký tự ASCII cộng hai biểu tượng `🔒`. Phần ASCII chiếm 70 byte, mỗi biểu tượng chiếm 4 byte, tổng cộng **78 byte**. Vì bcrypt cũ chỉ xử lý 72 byte đầu, dữ liệu sau 72 byte không tham gia hash.

**Hệ quả:**

- Giao diện có thể thông báo “mật khẩu dài 72 ký tự, rất mạnh”, nhưng backend chỉ xác minh **72 byte đầu**, có thể cắt ngay giữa biểu diễn UTF-8 của biểu tượng đầu tiên.
- Hai chuỗi chỉ khác ở các byte sau giới hạn có thể được xem như cùng một mật khẩu bởi bcrypt cũ.
- Nếu thư viện được nâng cấp lên phiên bản **báo lỗi** khi đầu vào vượt 72 byte mà ứng dụng không điều chỉnh, người dùng có thể bất ngờ không đăng nhập được.
- Nếu ứng dụng **tự rehash** toàn bộ mật khẩu vừa nhập sang Argon2id sau khi bcrypt cũ chấp nhận, có nguy cơ đưa một phần đuôi chưa từng được bcrypt xác thực thành bí mật mới.

**Kế hoạch khắc phục:**

1. Kiểm tra chính xác thư viện bcrypt và hành vi 72 byte, Unicode, prefix/version đang dùng; lập test vector với dữ liệu **giả**.
2. Không tạo bcrypt hash mới theo chính sách mập mờ. Với hệ thống cần mật khẩu dài, chọn KDF mới phù hợp như Argon2id.
3. Phân nhóm các bản ghi legacy; không tự suy luận độ dài mật khẩu cũ từ hash. Với trường hợp không đảm bảo xác minh trọn vẹn, yêu cầu **reset mật khẩu qua luồng an toàn**.
4. Ghi metadata thuật toán/phiên bản, chuyển dần các bản ghi hợp lệ, giới hạn thời gian giữ thuật toán cũ và theo dõi lỗi đăng nhập.
5. Bảo vệ endpoint reset/đăng nhập bằng MFA nếu phù hợp, rate limiting, giám sát và kiểm soát phiên; cập nhật hướng dẫn cho người dùng để tránh tái sử dụng mật khẩu.

Tình huống này cho thấy một quyết định **tại lớp UI về số ký tự** có thể không tương thích với **giới hạn byte của thư viện mật mã**. Việc chọn chính sách mật khẩu cần dựa trên hành vi thật của toàn bộ đường đi dữ liệu, không chỉ thuộc tính `maxlength` trong form.

## 12. Ngộ nhận phổ biến và checklist

### Những ngộ nhận cần tránh

**“bcrypt tự hỗ trợ mật khẩu dài tùy ý.”** Không thể khẳng định. Nhiều triển khai có giới hạn hiệu dụng 72 byte; một số thư viện cắt ngầm, một số báo lỗi.

**“72 ký tự tức là 72 byte.”** Sai với UTF-8 và nhiều hệ mã khác. Độ dài được kiểm soát phải tính theo **byte đầu vào mà thư viện thực nhận**.

**“Tăng cost đủ cao thì bcrypt sẽ có memory hardness như Argon2id.”** Không. Cost bcrypt chủ yếu tăng công việc tính toán; không cung cấp núm chỉnh vùng nhớ lớn tương đương `memory_cost` của Argon2id.

**“Hash bcrypt khác nhau chứng minh người dùng chọn mật khẩu khác nhau.”** Không. Salt riêng có thể làm hash khác nhau dù mật khẩu gốc trùng.

**“Muốn vượt 72 byte chỉ cần SHA-256(password) rồi bcrypt ngay.”** Cách pre-hash tùy tiện dễ gặp rủi ro về NUL, định dạng, tương thích và quản lý sơ đồ. Nên sử dụng KDF phù hợp hơn hoặc thiết kế đã được đánh giá.

**“Đổi prefix `$2a$` thành `$2b$` là đã nâng cấp hash.”** Không. Prefix gắn với lịch sử và hành vi triển khai; sửa chuỗi không thay phép băm đã tính.

**“Đổi thư viện bcrypt là không cần kiểm tra backward compatibility.”** Không đúng. Phải kiểm tra prefix, quy tắc Unicode, độ dài và các trường hợp dữ liệu legacy.

**“bcrypt có cost mạnh là không cần rate limiting hay MFA.”** Sai. Cost không chặn credential stuffing hoặc phishing, đồng thời có thể bị lợi dụng để làm cạn CPU server.

### Checklist cho người triển khai

- [ ] Thư viện bcrypt được duy trì, biết rõ phiên bản và hành vi **đầu vào vượt 72 byte**?
- [ ] Đã kiểm tra **byte UTF-8**, Unicode, NUL và khả năng tương thích prefix của dữ liệu cũ?
- [ ] Không có đường xử lý âm thầm cắt, trim hoặc chuẩn hóa mật khẩu mà chưa được thiết kế nhất quán?
- [ ] Mỗi bản ghi có salt ngẫu nhiên riêng do thư viện sinh; verify dùng salt/cost đã lưu?
- [ ] Cost được đo trên hạ tầng và tải thật, có giám sát p95/p99, CPU và giới hạn verify đồng thời?
- [ ] Ứng dụng không dùng SHA-256/SHA-512 trực tiếp để thay bcrypt hoặc tự chế pre-hash không có đánh giá?
- [ ] Có chính sách lưu algorithm/version/metadata và kế hoạch di chuyển an toàn sang Argon2id khi phù hợp?
- [ ] Các tài khoản legacy có nguy cơ truncation được xử lý bằng reset/migration có kiểm soát?
- [ ] Có hỗ trợ mật khẩu riêng, password manager, MFA/passkey, rate limiting, TLS và quản lý phiên?
- [ ] Không lưu plaintext trong database, log, analytics hay hệ thống lỗi/giám sát?

## 13. Câu hỏi tự kiểm tra

1. Vì sao hai mật khẩu dài 80 byte khác nhau ở 8 byte cuối có thể cùng xác minh được trong một triển khai bcrypt **cắt ngầm**?
2. Với 19 biểu tượng `🔒`, tổng số byte UTF-8 là bao nhiêu? Có phù hợp giới hạn đầu vào 72 byte không?
3. `cost=12` và `cost=13` khác nhau thế nào về khối lượng công việc tương đối? Vì sao không thể suy ra thời gian verify tuyệt đối?
4. Tại sao **bcrypt cost cao** chưa tương đương với **Argon2id memory cost cao**?
5. Trong một chuỗi dạng `$2b$12$...`, thư viện tìm được những thông tin nào để xác minh mà không cần lưu plaintext?
6. Vì sao **không được tự sửa prefix** hash bcrypt cũ để coi như nâng cấp?
7. Khi di chuyển từ bcrypt có cắt ngầm sang Argon2id, tại sao rehash **toàn bộ** ứng viên dài hơn 72 byte sau một lần verify có thể sai về mặt xác minh?
8. Trong những tình huống nào cần **đặt lại mật khẩu** thay vì rehash tự động khi đăng nhập?
9. bcrypt có thể làm gì khi database bị lộ, và tại sao vẫn cần bảo vệ khỏi credential stuffing, phishing, brute force trực tuyến và đánh cắp phiên?

**Ghi nhớ:** bcrypt là password KDF có salt và cost, có thể làm chậm dò đoán ngoại tuyến, nhưng **giới hạn 72 byte của nhiều triển khai**, thiếu tham số điều chỉnh bộ nhớ lớn và những vấn đề tương thích lịch sử cần được xử lý cẩn trọng. Khi duy trì bcrypt, hãy kiểm tra byte đầu vào, phiên bản thư viện, cost và tải đăng nhập thực tế. Khi hệ thống cần mật khẩu dài, khả năng hiệu chỉnh memory hardness và kế hoạch nâng cấp lâu dài, **Argon2id thường là lựa chọn phù hợp hơn**. Dù dùng thuật toán nào, vẫn cần salt riêng, mật khẩu khó đoán và duy nhất, nâng cấp hash có kiểm soát và bảo vệ luồng đăng nhập.
