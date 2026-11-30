# bcrypt là gì? Cách dùng và giới hạn trong lưu trữ mật khẩu

## 1. Vấn đề bcrypt được tạo ra để giải quyết

Khi người dùng đăng ký một tài khoản, ứng dụng cần kiểm tra mật khẩu ở những lần đăng nhập sau nhưng **không cần biết hoặc khôi phục mật khẩu gốc**. Nếu chỉ lưu mật khẩu dạng rõ, một lần lộ database có thể làm lộ ngay toàn bộ mật khẩu. Nếu thay mật khẩu bằng `SHA256(password)`, kẻ tấn công đọc được hash vẫn có thể thử số lượng rất lớn mật khẩu đoán được, bởi SHA-256 được thiết kế để tính nhanh.

**bcrypt** là một thuật toán *password hashing* có thể điều chỉnh chi phí tính toán (*work factor* hoặc *cost*). Nó được thiết kế để mỗi lần kiểm tra mật khẩu tốn công hơn so với hàm băm nhanh; khi máy tính mạnh lên, hệ thống có thể tăng tham số cost cho các hash mới.

Đây là bài mở đầu chương **bcrypt** trong mô-đun **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Nội dung giúp người học:

- Hiểu bcrypt là gì, vì sao khác hàm hash thông thường và mã hóa có thể giải mã.
- Giải thích vai trò của **salt** riêng và tham số **cost** trong chống dò đoán ngoại tuyến.
- Nhận diện định dạng hash, cách xác minh mật khẩu và cách nâng cấp cost.
- Nắm giới hạn **72 byte** và các rủi ro xử lý Unicode, mật khẩu dài, cấu hình cũ.
- Biết khi nào nên duy trì bcrypt và khi nào chọn **Argon2id, scrypt hoặc PBKDF2**.

**Thông điệp cốt lõi:** bcrypt vẫn là một lựa chọn thực tế cho nhiều hệ thống hiện có nếu dùng đúng cách, nhưng với ứng dụng mới có điều kiện phù hợp, **Argon2id thường được ưu tiên** nhờ cơ chế memory-hard.

## 2. bcrypt hoạt động ở mức khái niệm như thế nào?

bcrypt được xây dựng từ cơ chế thiết lập khóa của **Blowfish** và kỹ thuật *EksBlowfish* (*expensive key schedule*). Thuật toán biến mật khẩu, salt và tham số cost thành một giá trị xác minh; ứng dụng lưu giá trị này thay vì lưu mật khẩu gốc.

```mermaid
flowchart TD
    A["Mật khẩu người dùng nhập"] --> B["Mã hóa thành byte theo quy tắc nhất quán"]
    B --> C["bcrypt(password_bytes, salt, cost)"]
    D["Salt ngẫu nhiên riêng cho mỗi hash"] --> C
    E["Cost do hệ thống cấu hình"] --> C
    C --> F["Chuỗi hash chứa phiên bản, cost, salt và kết quả"]
    F --> G[("Database: password_hash")]
    H["Đăng nhập: mật khẩu ứng viên"] --> I["bcrypt.verify với hash đã lưu"]
    G --> I
    I --> J{"Khớp?"}
    J -->|Có| K["Tiếp tục bước MFA/session"]
    J -->|Không| L["Từ chối bằng thông báo chung"]
```

Quy trình cơ bản:

1. **Tạo hash:** thư viện tạo salt ngẫu nhiên, sử dụng cost được chọn, tính bcrypt và trả chuỗi hash có đủ thông tin để kiểm tra sau này.
2. **Lưu hash:** database lưu chuỗi kết quả. Không cần lưu thêm bản mật khẩu dạng rõ hoặc mã hóa có thể giải mã.
3. **Xác minh:** thư viện lấy phiên bản, salt và cost từ chuỗi hash cũ, tính phép kiểm tra cho mật khẩu người dùng vừa nhập và trả đúng/sai.
4. **Nâng cấp:** khi mật khẩu vừa nhập đúng và cost hiện tại cao hơn cost cũ, ứng dụng có thể tạo hash mới với salt mới và lưu thay thế.

Không có thao tác «giải mã bcrypt» để lấy lại mật khẩu ban đầu. Khi người dùng quên mật khẩu, hệ thống cần quy trình **đặt lại mật khẩu** thông qua bằng chứng khôi phục được xác minh, thay vì gửi mật khẩu cũ.

### Salt và cost đảm nhận hai nhiệm vụ riêng

| Thành phần | Vai trò | Điều nó không giải quyết |
| --- | --- | --- |
| **Salt** | Chuỗi ngẫu nhiên khác nhau cho mỗi hash, giảm khả năng hai tài khoản cùng mật khẩu tạo cùng hash và hạn chế bảng tính sẵn | Không làm mỗi phép thử mật khẩu trở nên chậm theo thiết kế |
| **Cost** | Điều chỉnh số bước làm việc của bcrypt, làm mỗi lần thử mật khẩu tốn thời gian xử lý hơn | Không khiến mật khẩu phổ biến trở nên khó đoán, không ngăn kẻ tấn công dùng nhiều thiết bị |
| **Mật khẩu khó đoán** | Làm tăng số ứng viên kẻ tấn công cần kiểm tra | Không thay thế salt, cost, MFA hoặc phòng chống lộ dữ liệu |

Salt không cần bí mật. Khi lộ database, kẻ tấn công thường lấy được salt và cost; tính bảo mật phải dựa trên **độ khó đoán của mật khẩu và chi phí thử**, không dựa vào việc «giấu thuật toán».

## 3. Định dạng chuỗi bcrypt hash

Một bcrypt hash thường có dạng:

```text
$2b$12$[22 ký tự salt mã hóa][31 ký tự kết quả mã hóa]
```

Đây là **minh họa cấu trúc**, không phải hash hợp lệ để đưa vào API xác minh. Chuỗi bcrypt thông dụng có độ dài **60 ký tự ASCII**, trong đó:

| Phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Tiền tố phiên bản | `$2b$` | Nhận diện biến thể/định dạng bcrypt mà thư viện hỗ trợ |
| Cost | `12$` | Tham số điều chỉnh độ tốn kém |
| Salt | 22 ký tự theo bảng mã bcrypt | Biểu diễn **16 byte salt** |
| Phần xác minh | 31 ký tự theo bảng mã bcrypt | Kết quả được lưu để đối chiếu mật khẩu |

Một số hệ thống còn có tiền tố **`$2a$` hoặc `$2y$`**. Các biến thể này có lịch sử tương thích và sửa lỗi triển khai khác nhau. Không nên xóa hoặc sửa tiền tố bằng thao tác chuỗi rồi hy vọng mọi thư viện đều xác minh được. Hãy kiểm tra định dạng được hỗ trợ, đặc biệt khi di chuyển hash giữa ngôn ngữ hoặc thay thư viện.

Các ký tự trong phần salt/hash dùng **biến thể Base64 riêng của bcrypt**; không thay thế trực tiếp bằng hàm Base64 thông thường nếu tự xử lý định dạng. Cách an toàn là dùng API hash/verify của thư viện đã được duy trì.

### Cost có ý nghĩa gì?

Cost của bcrypt thường được biểu diễn là một số nguyên `c`; lượng công việc thiết lập khóa tăng theo cấp số nhân, về mặt định tính tỷ lệ với **`2^c`**. Ví dụ tăng cost từ `12` lên `13` làm tăng số bước làm việc trọng tâm khoảng gấp đôi, nhưng thời gian thực tế còn phụ thuộc phần cứng, thư viện và tải.

```text
cost = 10  -> mức công việc tham chiếu
cost = 11  -> xấp xỉ 2 lần mức 10
cost = 12  -> xấp xỉ 4 lần mức 10
cost = 13  -> xấp xỉ 8 lần mức 10
```

Đây là so sánh **tương đối**, không phải tuyên bố «bcrypt cost 12 mất N mili-giây». Tham số phù hợp phải được chọn theo khuyến nghị an toàn hiện hành và **benchmark trên hạ tầng triển khai thật**.

## 4. Bcrypt bảo vệ trước tấn công nào?

### 4.1. Tấn công đoán mật khẩu ngoại tuyến

Giả sử kẻ tấn công chiếm được bảng `users` gồm email và bcrypt hash. Họ sẽ lấy một hash làm mục tiêu rồi lần lượt kiểm tra các ứng viên mật khẩu từ danh sách phổ biến hoặc dữ liệu rò rỉ. Mỗi phép thử phải sử dụng salt và cost đã lưu cho hash đó.

```text
database bị lộ
    ↓
hash mục tiêu: version + cost + salt + verifier
    ↓
thử "123456", "Password123!", các biến thể...
    ↓
bcrypt kiểm tra ứng viên theo cost của hash mục tiêu
    ↓
khớp thì tìm được một mật khẩu được chấp nhận
```

Tăng cost làm mỗi phép thử khó thực hiện hàng loạt hơn so với SHA-256 trực tiếp. Salt riêng khiến kẻ tấn công khó dùng lại cùng một kết quả tính sẵn cho toàn bộ tài khoản. Tuy nhiên:

- **Mật khẩu cực kỳ phổ biến vẫn có thể bị tìm thấy sớm** trong danh sách ứng viên.
- Kẻ tấn công có thể **song song hóa các ứng viên độc lập** trên phần cứng riêng của họ.
- bcrypt có chi phí tính toán điều chỉnh được nhưng **không memory-hard như Argon2id hoặc scrypt**; vì vậy không tạo cùng áp lực về dung lượng/băng thông bộ nhớ trên phần cứng chuyên dụng.

### 4.2. Tấn công trực tuyến

Khi kẻ tấn công gửi thử mật khẩu qua API đăng nhập, bcrypt làm máy chủ phải chi CPU cho mỗi lần xác minh, nhưng **không tự giới hạn số lần thử**. Dịch vụ cần rate limit, giám sát truy cập bất thường, chống liệt kê tài khoản và MFA phù hợp. Phải giới hạn đồng thời của công việc password hashing để tránh bị làm cạn tài nguyên qua lượng request lớn.

### 4.3. Phishing, chiếm email và đánh cắp phiên

bcrypt chỉ bảo vệ **mật khẩu đang được lưu**. Nếu kẻ tấn công lấy mật khẩu qua trang giả mạo, trộm session cookie hoặc lạm dụng chức năng khôi phục tài khoản, hash mạnh không tự động ngăn được sự cố. Cần thêm MFA chống phishing khi phù hợp, quản lý phiên, bảo vệ token và quy trình đặt lại mật khẩu một lần, có hạn dùng.

## 5. Giới hạn quan trọng nhất: bcrypt thường chỉ xử lý 72 byte

Nhiều triển khai bcrypt truyền thống chỉ sử dụng tối đa **72 byte đầu tiên** của mật khẩu. Đây là **72 byte**, không phải 72 ký tự hay 72 chữ cái. Với UTF-8, một ký tự tiếng Việt có dấu hoặc emoji có thể chiếm nhiều byte.

Một số thư viện/phiên bản cũ có thể **âm thầm bỏ qua phần sau 72 byte**; một số phiên bản mới có thể **báo lỗi** khi đầu vào vượt giới hạn. Vì vậy, không được giả định hành vi nhất quán giữa mọi thư viện. Đây cũng là lý do mật khẩu dài và chuyển đổi hash bcrypt có thể gây lỗi đăng nhập nếu không có kế hoạch.

### 5.1. Hệ quả an toàn của việc cắt dữ liệu

Trong cách triển khai chỉ đọc 72 byte đầu:

```text
password A = [72 byte tiền tố giống nhau] + "X"
password B = [72 byte tiền tố giống nhau] + "Y"
```

Nếu phần khác nhau nằm **sau** 72 byte, hai chuỗi có thể được coi như một đầu vào để tính bcrypt. Điều này làm người dùng tưởng có sự khác biệt trong mật khẩu, nhưng hệ thống thực tế không phân biệt. Cắt giữa một chuỗi UTF-8 còn có thể tạo vấn đề xử lý encoding.

**Không tự động `password[:72]`** trong Python hoặc cắt 72 byte tại giao diện rồi gửi lên server. Cắt ký tự không đồng nghĩa cắt byte; cắt âm thầm là một quyết định bảo mật khó giải thích và khó thay đổi.

### 5.2. Cách xử lý khi sản phẩm còn dùng bcrypt

1. **Kiểm tra chính xác thư viện và phiên bản** trên môi trường tạo hash và verify; hiểu hành vi khi gặp quá 72 byte, byte NUL, Unicode và tiền tố phiên bản.
2. Với **tài khoản mới** dùng bcrypt trực tiếp, nên từ chối rõ ràng đầu vào có hơn 72 byte thay vì âm thầm cắt; đồng thời xem xét tác động lên chính sách mật khẩu dài/passphrase.
3. Với **hash lịch sử**, phải xác minh theo **quy tắc đầu vào lịch sử** tương thích với cách đã tạo hash, rồi chuyển đổi sau khi mật khẩu được xác minh. Áp đặt hành vi mới đột ngột có thể làm một số tài khoản không đăng nhập được.
4. Nếu sản phẩm cần hỗ trợ passphrase dài, Unicode phong phú và chính sách cho phép tối đa ít nhất 64 ký tự, hãy cân nhắc **chuyển sang Argon2id** thay vì tiếp tục ràng buộc người dùng vào 72 byte.
5. Nếu bắt buộc dùng kỹ thuật tiền xử lý mật khẩu trước bcrypt, phải dùng một **thiết kế được đánh giá**, mã hóa đầu ra rõ ràng, có quản lý secret khi dùng pepper; không tự tiện nối SHA-256 với bcrypt.

**Tình huống điển hình:** chuỗi 40 ký tự ASCII thường chiếm 40 byte UTF-8, còn 40 ký tự tiếng Việt có dấu có thể vượt 72 byte tùy biểu diễn Unicode. Mật khẩu «trông ngắn» trên màn hình vẫn có thể vượt giới hạn byte.

### 5.3. Unicode normalization

Đôi khi hai chuỗi trông giống nhau nhưng được biểu diễn bằng các code point Unicode khác nhau. Ứng dụng cần quyết định có dùng **Unicode normalization** (ví dụ NFC) hay không, rồi thực hiện nhất quán ở lúc tạo hash và verify.

Không âm thầm `trim()`, `lower()`, xóa dấu hoặc đổi cách normalization chỉ ở một trong hai đường. Nếu thay đổi chính sách encoding của mật khẩu cũ, cần lộ trình xác minh tương thích trước khi nâng cấp hash.

## 6. Ví dụ Python: tạo và xác minh bcrypt hash

Ví dụ dùng thư viện Python `bcrypt`. Thư viện tự sinh salt khi gọi `gensalt()`; ứng dụng lưu nguyên chuỗi hash và dùng `checkpw()` để xác minh. Phần kiểm tra 72 byte dưới đây **chỉ áp dụng cho hệ thống mới có chính sách bcrypt trực tiếp**; tài khoản legacy cần đường xử lý tương thích riêng.

```python
import bcrypt

CURRENT_COST = 12  # Giá trị minh họa; chọn sau benchmark
BCRYPT_MAX_BYTES = 72


def encode_new_password(password: str) -> bytes:
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > BCRYPT_MAX_BYTES:
        raise ValueError(
            "Mật khẩu vượt giới hạn 72 byte của chính sách bcrypt hiện tại."
        )
    return password_bytes


def create_password_hash(password: str) -> str:
    # Phải kiểm tra password policy (độ dài, blocklist...) riêng.
    raw = encode_new_password(password)
    stored = bcrypt.hashpw(raw, bcrypt.gensalt(rounds=CURRENT_COST))
    return stored.decode("ascii")  # Lưu chuỗi này trong database


def verify_password(stored_hash: str, candidate: str) -> bool:
    try:
        raw = encode_new_password(candidate)
        return bcrypt.checkpw(raw, stored_hash.encode("ascii"))
    except (ValueError, TypeError, UnicodeError):
        # Trả phản hồi đăng nhập thất bại chung; log sự kiện an toàn.
        return False
```

Minh họa:

```python
first = create_password_hash("ViDuMatKhauDuDai!2026")
second = create_password_hash("ViDuMatKhauDuDai!2026")

assert first != second  # Salt mỗi lần băm khác nhau
assert verify_password(first, "ViDuMatKhauDuDai!2026")
assert verify_password(second, "ViDuMatKhauDuDai!2026")
assert not verify_password(first, "khong-dung-mat-khau")
```

**Giới hạn của ví dụ:** chưa bao gồm chính sách mật khẩu tối thiểu, kiểm tra mật khẩu bị lộ, rate limit, MFA, lưu database, quản lý session, CSRF, khóa tạm hoặc đo tải. Không đưa mật khẩu thử nghiệm hay hash thật vào log sản xuất. Kết quả hash ở ví dụ có thể thay đổi qua mỗi lần gọi vì salt ngẫu nhiên.

Đối với tài khoản cũ được tạo bởi thư viện **âm thầm cắt dữ liệu trên 72 byte**, hàm `encode_new_password()` sẽ không tương thích hoàn toàn: nó từ chối ngay đầu vào dài mà phiên bản cũ từng chấp nhận. Khi migration, hãy đặt đường verify legacy riêng, hạn chế thời gian duy trì và chuyển sang cấu hình mới ngay sau xác minh thành công.

## 7. Nâng cấp cost và chuyển từ bcrypt sang Argon2id

Một lợi ích của bcrypt là **cost được ghi trong chuỗi hash**. Ứng dụng có thể kiểm tra hash cũ bằng cost đã lưu, sau đó tạo hash mới với cost cao hơn khi người dùng đăng nhập đúng.

```text
hash cũ: $2b$10$...  -> verify bằng cost 10
hash mới: $2b$12$... -> hash lại mật khẩu vừa verify với salt mới
```

Không thể lấy hash cost 10 rồi «thêm vòng tính» để tạo hash cost 12 tương đương khi không biết mật khẩu gốc. Hash mới phải được tạo **từ mật khẩu vừa được người dùng cung cấp và đã xác minh** hoặc từ một lần đặt lại mật khẩu hợp lệ.

### 7.1. Ví dụ nâng cấp cost

```python
def verify_and_maybe_upgrade(
    stored_hash: str, candidate: str
) -> tuple[bool, str | None]:
    try:
        raw = encode_new_password(candidate)
        encoded_hash = stored_hash.encode("ascii")
        if not bcrypt.checkpw(raw, encoded_hash):
            return False, None

        old_cost = int(stored_hash.split("$")[2])
        if old_cost >= CURRENT_COST:
            return True, None

        # Chỉ băm lại SAU khi xác minh mật khẩu đúng.
        upgraded = bcrypt.hashpw(
            raw, bcrypt.gensalt(rounds=CURRENT_COST)
        ).decode("ascii")
        return True, upgraded
    except (ValueError, TypeError, IndexError, UnicodeError):
        return False, None
```

Nếu có `upgraded`, cập nhật database theo điều kiện `password_hash` vẫn là hash cũ vừa xác minh. Cách này tránh ghi đè một lần đổi mật khẩu đồng thời; cần lưu đúng transaction/kiểm soát cạnh tranh của hệ quản trị dữ liệu.

### 7.2. Chuyển sang Argon2id trong hệ thống có hash bcrypt cũ

Với hệ thống mới hoặc ứng dụng cần tăng chi phí bộ nhớ, **Argon2id thường là lựa chọn ưu tiên**. Có thể chuyển đổi theo từng lần đăng nhập:

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B{"Nhận diện định dạng hash đã lưu"}
    B -->|bcrypt cũ| C["Xác minh theo bcrypt và quy tắc lịch sử"]
    B -->|Argon2id| D["Xác minh theo Argon2id"]
    C --> E{"Đúng?"}
    D --> E
    E -->|Không| F["Đăng nhập thất bại, giới hạn thử"]
    E -->|Có| G{"Hash có cần nâng cấp?"}
    G -->|Có| H["Argon2id với salt mới, cost hiện tại"]
    H --> I["Cập nhật nguyên tử nếu hash cũ chưa đổi"]
    G -->|Không| J["Không thay hash"]
    I --> K["Tiếp tục MFA và tạo session"]
    J --> K
```

Ứng dụng cần **định danh thuật toán từ định dạng/metadata đáng tin**, không đoán tùy tiện theo độ dài chuỗi. Lưu ý mọi đường verify với Unicode hoặc mật khẩu quá 72 byte cần tương thích với cách hệ thống trước đây đã tạo hash; đừng chặn một tài khoản hợp lệ chỉ vì đã đổi thư viện.

Tài khoản không đăng nhập trong thời gian dài sẽ chưa được nâng cấp. Nếu cần loại bỏ thuật toán cũ theo hạn chót, hệ thống có thể yêu cầu **đặt lại mật khẩu có xác minh**; không thể nâng cấp ngoại tuyến mọi hash mà không biết mật khẩu gốc.

## 8. So sánh bcrypt với Argon2id, scrypt và PBKDF2

| Thuật toán | Đặc điểm | Ưu điểm nổi bật | Cần lưu ý |
| --- | --- | --- | --- |
| **bcrypt** | Chi phí CPU điều chỉnh theo `cost`, có salt riêng | Hỗ trợ rộng và dễ nâng cấp cost cho hệ thống đang dùng | Không memory-hard hiện đại; giới hạn đầu vào thường là 72 byte; cần tương thích định dạng |
| **Argon2id** | Memory-hard, điều chỉnh `m`, `t`, `p` | Làm mỗi phép thử tốn tài nguyên CPU và bộ nhớ; thường được ưu tiên cho thiết kế mới | Cần benchmark mức RAM khi nhiều lượt xác minh đồng thời |
| **scrypt** | Memory-hard, điều chỉnh `N`, `r`, `p` | Lựa chọn tốt khi không dùng được Argon2id | Cần định cấu hình và đo bộ nhớ/CPU cẩn thận |
| **PBKDF2-HMAC** | Tăng công việc bằng số lượt lặp HMAC | Tương thích cao; phù hợp một số yêu cầu chuẩn/FIPS | Không memory-hard như Argon2id/scrypt, phải đặt iterations phù hợp |
| **SHA-256/MD5 trực tiếp** | Hash nhanh thông thường | Hữu ích cho một số bài toán khác | **Không dùng trực tiếp để lưu mật khẩu**; salt riêng vẫn không làm đủ chậm |

Không có một con số cost phổ quát tương đương giữa các thuật toán. `bcrypt cost=12` không thể so trực tiếp với `Argon2id t=3` hoặc `PBKDF2 600000 iterations` chỉ bằng trị số. Phải đánh giá chi phí thực tế và rủi ro trước tấn công ngoại tuyến trên hạ tầng tương ứng.

**bcrypt và memory hardness:** bcrypt có bộ nhớ làm việc tương đối nhỏ so với Argon2id/scrypt có cấu hình RAM lớn. Kẻ tấn công có thể song song hóa nhiều mật khẩu ứng viên trên phần cứng chuyên dụng. Điều này không làm bcrypt vô dụng, nhưng là lý do cần xem xét thuật toán memory-hard khi xây mới hoặc nâng cấp.

## 9. Bảo vệ toàn bộ luồng đăng nhập, không chỉ thuật toán

Một hệ thống dùng bcrypt đúng cách vẫn có thể bị chiếm tài khoản nếu bỏ qua những phần khác của vòng đời mật khẩu:

| Giai đoạn | Cơ chế bảo vệ cần có |
| --- | --- |
| Đăng ký | Mật khẩu khó đoán, đủ dài; chặn mật khẩu phổ biến/bị lộ; tạo salt riêng; cost được đo |
| Đăng nhập | `checkpw` với hash đã lưu, lỗi chung chống liệt kê, rate limit và giám sát hành vi |
| Xác thực bổ sung | MFA, ưu tiên phương thức chống phishing khi thích hợp, bảo vệ session và refresh token |
| Đổi mật khẩu | Xác thực lại cho thao tác nhạy cảm, hash mới với salt mới, xem xét thu hồi phiên |
| Quên mật khẩu | Token reset ngẫu nhiên, thời hạn ngắn, một lần, gửi đến kênh đã xác minh, không tự bỏ qua MFA |
| Nâng cấp thuật toán/cost | Kiểm tra hash cũ theo tham số lịch sử, rehash khi đã biết mật khẩu hợp lệ |
| Sự cố database bị lộ | Đánh giá thuật toán/cost, chất lượng mật khẩu, token liên quan; thông báo và reset khi có căn cứ |

### Benchmark cost trong triển khai thực

Khi chọn cost, đội phát triển nên đo thời gian **hash và verify**, không dựa hoàn toàn vào ví dụ mặc định trên mạng:

1. Dùng phần cứng gần với môi trường production, thư viện và phiên bản sẽ triển khai.
2. Đo nhiều lần ở các mức cost khả thi; xem độ trễ trung vị và phân vị cao.
3. Đo cả **nhiều xác minh đồng thời**, tải cao điểm, CPU và hàng đợi.
4. Thử tình huống lượng đăng nhập sai tăng đột biến để phát hiện nguy cơ cạn tài nguyên.
5. Thiết lập chính sách tăng cost dần khi phù hợp và theo dõi tỷ lệ hash cũ còn tồn tại.

Mục tiêu là tăng công việc của kẻ đoán mật khẩu trong khi vẫn đảm bảo người dùng thật đăng nhập được. Đặt cost quá thấp làm dò đoán offline dễ hơn; đặt quá cao không kiểm soát tải có thể khiến dịch vụ bị từ chối phục vụ.

## 10. Tình huống thực tế và bài tập

Một nền tảng học tập có 80.000 tài khoản. Các hash cũ sử dụng bcrypt cost 10. Người dùng có thể nhập mật khẩu Unicode và mật khẩu dài; nhóm phát triển dự kiến nâng cost lên 13, đồng thời thay thư viện bcrypt sang phiên bản mới.

**Câu hỏi phân tích thiết kế:**

1. Nếu thư viện cũ từng âm thầm cắt phần sau 72 byte và thư viện mới từ chối đầu vào dài, điều gì có thể xảy ra với người dùng trước đây vẫn đăng nhập được?
2. Vì sao chỉ sửa chuỗi `$2b$10$` thành `$2b$13$` không nâng cấp được hash?
3. Nếu tăng cost nhưng không đo CPU và tải đồng thời, hệ thống có thể gặp rủi ro gì?
4. Argon2id có lợi thế gì trước các phép thử trên phần cứng chuyên dụng so với bcrypt?
5. Với người dùng không đăng nhập trong nhiều năm, làm cách nào hoàn thành lộ trình ngừng dùng hash cũ?

**Gợi ý:** phải duy trì xác minh hash lịch sử theo đúng hành vi lúc tạo, rồi sau lần xác minh thành công mới hash lại bằng cấu hình hiện tại, có thể chuyển hẳn sang Argon2id. Thư viện mới cần được đánh giá riêng ở các trường hợp Unicode và vượt 72 byte. Những tài khoản không đăng nhập có thể cần quy trình reset có kiểm tra quyền sở hữu.

### Checklist triển khai bcrypt

- [ ] Dùng thư viện bcrypt đáng tin, được cập nhật; kiểm tra các tiền tố hash được hỗ trợ.
- [ ] Sinh salt CSPRNG riêng cho từng hash; lưu nguyên chuỗi phiên bản/cost/salt/hash.
- [ ] Đặt cost theo hướng dẫn bảo mật và benchmark trên hạ tầng thật.
- [ ] Có chính sách đầu vào byte/Unicode rõ ràng; không âm thầm cắt mật khẩu.
- [ ] Xác minh mật khẩu bằng API `checkpw()`, không tự ghép phép hash và so sánh.
- [ ] Xử lý hash legacy tương thích trước khi nâng cấp hoặc chuyển thuật toán.
- [ ] Có rate limit, MFA, bảo vệ phiên, reset an toàn và giám sát.
- [ ] Không log mật khẩu, pepper, reset token hoặc dữ liệu nhạy cảm.

### Câu hỏi tự kiểm tra nhanh

- Vì sao bcrypt khác với việc gọi `SHA256(password)` dù cả hai đều cho kết quả khó đảo ngược?
- Salt và cost đóng vai trò gì trong tấn công đoán mật khẩu ngoại tuyến?
- Khi dùng Unicode, vì sao giới hạn **72 byte** có thể bị vượt trước khi đạt 72 ký tự?
- Chi phí bcrypt tăng theo quan hệ nào khi nâng cost một đơn vị?
- Nếu đã có bcrypt và muốn hỗ trợ passphrase rất dài, vì sao Argon2id là một lựa chọn đáng cân nhắc?
- Vì sao một bản ghi hash bcrypt cần lưu phiên bản, salt và cost cùng kết quả?

**Ghi nhớ:** bcrypt là thuật toán lưu mật khẩu **có salt và chi phí tính toán điều chỉnh được**, hữu ích cho hệ thống hiện có và khác căn bản hash nhanh thông thường. Hạn chế lớn cần quản lý là **72 byte**, khả năng song song hóa thử mật khẩu và sự khác nhau giữa thư viện/phiên bản. Một thiết kế tốt cần kết hợp bcrypt hoặc Argon2id phù hợp với chính sách mật khẩu, nâng cấp hash, MFA, giới hạn đăng nhập và khôi phục tài khoản an toàn.

### Tài liệu tham khảo

- Niels Provos và David Mazières, [A Future-Adaptable Password Scheme (USENIX 1999)](https://www.usenix.org/legacy/events/usenix99/provos/provos.pdf) — nền tảng thiết kế bcrypt.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — cách chọn thuật toán, salt, work factor, lưu ý bcrypt và nâng cấp.
- Python bcrypt, [pyca/bcrypt documentation](https://github.com/pyca/bcrypt) — API `hashpw`, `gensalt`, `checkpw` và hành vi thư viện.
- NIST, [SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html) — khuyến nghị mật khẩu, xác minh và lưu trữ.
