# Định dạng bcrypt

## 1. Vì sao cần hiểu định dạng của một password hash?

Trong chương **bcrypt** thuộc module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta học cách lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến (offline guessing)**. Mục tiêu của module còn gồm phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.

**bcrypt** là thuật toán password hashing được thiết kế có chi phí tính toán điều chỉnh được, dựa trên cơ chế mở rộng khóa liên quan đến Blowfish (*EksBlowfish*). Khác với việc dùng trực tiếp một lượt SHA-256, bcrypt cố ý làm phép thử mật khẩu tốn thời gian. Khi lưu kết quả, bcrypt thường biểu diễn bằng **một chuỗi 60 ký tự ASCII** chứa đủ các thành phần để thư viện xác minh lại.

Vì thế, một giá trị như `$2b$12$...` **không chỉ là các byte hash**. Nó còn cho biết **biến thể thuật toán, cost và salt**. Đọc đúng cấu trúc giúp chúng ta:

- Xác định thư viện cần dùng để kiểm chứng một hash đã lưu.
- Hiểu tại sao hai lần hash cùng một mật khẩu thường tạo chuỗi khác nhau.
- Giữ tương thích với bản ghi cũ khi tăng cost hoặc chuyển sang Argon2id.
- Phát hiện sai lầm khi cắt chuỗi, xử lý ký tự Unicode hoặc giới hạn độ dài mật khẩu.
- Tránh nhận nhầm một chuỗi hash là “mật khẩu đã mã hóa, có thể giải mã”.

> **Nguyên tắc:** Hãy đọc format để hiểu và vận hành hệ thống; **đừng tự triển khai thuật toán bcrypt hoặc tự tách các đoạn chuỗi để thay thế API `hashpw`/`checkpw` của thư viện**.

## 2. Cấu trúc tổng quát của chuỗi bcrypt

Một dạng phổ biến của bcrypt hiện đại có cấu trúc:

```text
$2b$12$<22 ký tự biểu diễn salt><31 ký tự biểu diễn kết quả>
```

Đây là **sơ đồ cấu trúc**, không phải một hash có thể dùng để đăng nhập. Chuỗi bcrypt đầy đủ không có dấu `<`, `>` hoặc dấu cách trong phần salt/hash.

| Thành phần | Độ dài trong chuỗi | Ví dụ | Ý nghĩa |
| --- | ---: | --- | --- |
| Tiền tố biến thể | 4 ký tự | `$2b$` | Định danh họ bcrypt và phiên bản xử lý |
| Cost | 2 ký tự | `12` | Số mũ cơ số 2 điều chỉnh khối lượng công việc |
| Dấu phân cách | 1 ký tự | `$` | Kết thúc trường cost |
| Salt đã mã hóa biểu diễn | 22 ký tự | 22 ký tự thuộc alphabet bcrypt | Salt ngẫu nhiên tương ứng **16 byte** |
| Hash đã mã hóa biểu diễn | 31 ký tự | 31 ký tự thuộc alphabet bcrypt | Kết quả kiểm chứng, thường biểu diễn **23 byte** đầu ra |
| **Tổng** | **60 ký tự** | | Định dạng bcrypt thông dụng |

Phép cộng chiều dài:

```text
4 + 2 + 1 + 22 + 31 = 60 ký tự ASCII
```

Khác với các định dạng có nhiều trường tách biệt bằng dấu `$`, trong bcrypt **salt và digest được viết liền nhau** sau dấu `$` cuối cùng. Chúng được tách theo **độ dài cố định**, chứ không có dấu phân cách riêng.

### 2.1. Bản đồ vị trí ký tự

Với dạng `$2b$12$...`, các vị trí theo chỉ số **tính từ 0** trong chuỗi 60 ký tự là:

| Khoảng chỉ số | Vai trò |
| --- | --- |
| `0..3` | `$2b$` — tiền tố 4 ký tự |
| `4..5` | `12` — cost gồm hai chữ số |
| `6` | `$` — dấu phân cách |
| `7..28` | 22 ký tự mã hóa salt |
| `29..59` | 31 ký tự mã hóa digest |

Đây là **cách đọc cấu trúc** để hỗ trợ giám sát và di trú dữ liệu; không phải lời khuyên tự giải mã chuỗi và tự tính bcrypt. Thư viện xác minh phải được coi là nguồn quyết định tính hợp lệ của hash.

### 2.2. bcrypt dùng dạng “modular crypt”, không phải PHC string của Argon2

Các tiền tố như `$2b$` thuộc họ định dạng lịch sử *modular crypt* (thường được gọi là *bcrypt hash string*). Còn một chuỗi Argon2id hay gặp có dạng:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<hash>
```

Đừng giả định hai kiểu chuỗi có cùng parser, cùng thuật toán hay cùng cách mã hóa Base64. Khi một hệ thống chứa cả bcrypt và Argon2id, phải **định tuyến sang đúng verifier**, sau đó mới xem xét nâng cấp.

## 3. Tiền tố phiên bản: `$2a$`, `$2b$`, `$2x$`, `$2y$`

Tiền tố cho biết cách diễn giải bản hash theo lịch sử triển khai, không chỉ là nhãn tùy ý.

| Tiền tố | Ý nghĩa thực tế | Lưu ý |
| --- | --- | --- |
| `$2a$` | Biến thể bcrypt được dùng rộng rãi trong nhiều triển khai cũ | Từng có các lỗi tương thích liên quan đến cách xử lý byte ở một số thư viện; cần xác minh bằng verifier tương thích |
| `$2b$` | Biến thể hiện đại, thường được tạo mặc định trong nhiều thư viện | Lựa chọn phổ biến khi hệ thống vẫn sử dụng bcrypt và thư viện hỗ trợ |
| `$2x$` | Nhãn lịch sử đánh dấu một kiểu hash liên quan đến lỗi xử lý byte trong một số triển khai | Không được tạo cho mật khẩu mới; cần xử lý dữ liệu legacy theo tài liệu thư viện |
| `$2y$` | Nhãn dùng trong một số hệ sinh thái, đặc biệt gắn với quá trình sửa lỗi tương thích | Cần kiểm tra thư viện có hỗ trợ và diễn giải đúng hay không |

**Đặc biệt với mật khẩu chứa byte không phải ASCII**, không nên tự đổi `$2a$` thành `$2b$`, `$2x$` hay `$2y$` chỉ để “sửa phiên bản”. Các tiền tố có thể mang ngữ nghĩa khác nhau trong bản triển khai đã tạo hash. Thay nhãn không tạo ra một phép tính lại hợp lệ.

Trong di trú:

1. Xác định thư viện và chính sách mã hóa đầu vào từng được dùng cho các tài khoản cũ nếu có thể.
2. Dùng verifier được thử nghiệm với **đúng định dạng legacy**.
3. Sau khi người dùng cung cấp mật khẩu hợp lệ, tạo hash mới bằng phiên bản/thuật toán hiện hành cùng **salt mới**.
4. Lưu có điều kiện để tránh ghi đè thay đổi mật khẩu đồng thời.

Nếu gặp tiền tố không được hỗ trợ, phải trả về lỗi xác minh an toàn và đánh giá di trú; **không đoán rồi thay tiền tố trong DB**.

## 4. Cost: hai chữ số thay đổi giá thành mỗi phép đoán

Phần cost là **hai chữ số thập phân**, ví dụ `10`, `12`, `13`. Trong bcrypt, công việc mở rộng khóa được điều chỉnh theo số mũ `2^cost`:

```text
cost = 10  ->  2^10 = 1024 đơn vị lặp mở rộng khóa theo thiết kế
cost = 12  ->  2^12 = 4096 đơn vị lặp
cost = 13  ->  2^13 = 8192 đơn vị lặp
```

Đây là diễn giải **mức tăng công việc theo thuật toán**, không có nghĩa “cost 12 thực hiện chính xác 4096 lần gọi bcrypt hoàn chỉnh” hay “mất đúng 4096 mili giây”.

Nếu cùng thư viện và phần cứng, **tăng cost thêm 1** thường làm phần công việc chủ đạo xấp xỉ **gấp đôi**; tăng từ 10 lên 12 có hệ số khoảng **4 lần**. Thời gian thực tế còn phụ thuộc CPU, triển khai, tải đồng thời và tầng ứng dụng.

### 4.1. Không nên chọn cost theo một con số bất biến

Cost càng cao càng làm tấn công ngoại tuyến đắt hơn, nhưng server cũng phải trả chi phí tương tự mỗi khi đăng nhập. Một dịch vụ có nhiều yêu cầu đồng thời cần benchmark thời gian hash/verify (p50, p95, p99), CPU và năng lực phục vụ trước khi quyết định.

Cost quá thấp làm việc dò đoán rẻ; cost quá cao có thể khiến người dùng chờ lâu hoặc tạo nguy cơ **từ chối dịch vụ (DoS)** khi kẻ tấn công gửi nhiều request. Một triển khai cần có rate limiting, giới hạn số tác vụ xác minh đồng thời và phương án giám sát.

### 4.2. Cost nằm trong bản ghi cũ

Giả sử tài khoản A có hash `$2b$10$...`, tài khoản B có `$2b$12$...`. Tăng cấu hình server lên cost 12 **không tự đổi** hash A đã lưu. Khi A đăng nhập:

```text
1. Đọc hash A với cost=10.
2. Verify mật khẩu dựa trên cost/salt trong hash A.
3. Nếu hợp lệ và chính sách yêu cầu cost mới, hash lại với salt mới, cost=12.
4. Cập nhật bản ghi có điều kiện.
```

Không thể chỉ sửa hai chữ số `10` thành `12`. Kết quả hash đã được tạo từ cost cũ; đổi nhãn sẽ làm phép xác minh thất bại.

## 5. Salt: công khai, ngẫu nhiên và nằm cùng bản hash

Trong chuỗi bcrypt tiêu chuẩn, **16 byte salt ngẫu nhiên** được biểu diễn thành **22 ký tự**. Salt thường được thư viện tạo bằng nguồn ngẫu nhiên an toàn mật mã (CSPRNG) cho mỗi lần gọi hash.

Hệ quả:

- Hai người dùng chọn cùng mật khẩu nhưng có salt khác nhau thường sẽ có hash khác nhau.
- Bảng hash tính sẵn cho salt này không đem so trực tiếp với hash có salt khác.
- Để xác minh, thư viện phải đọc **salt đã lưu**; không sinh salt mới rồi so hai chuỗi hash.
- Salt **không cần giữ bí mật**, và số bit salt **không cộng vào entropy bí mật của mật khẩu**.

Nếu kẻ tấn công có bản sao DB chứa bcrypt hash, họ đọc được salt và cost, rồi có thể thử từng ứng viên mật khẩu ngoại tuyến bằng đúng giá trị đó. Salt **không** khiến mật khẩu phổ biến trở nên mạnh; nó cản trở tái sử dụng bảng tính sẵn và chia sẻ phép tính giữa các salt.

### 5.1. bcrypt Base64 không phải Base64 thông thường

Phần salt và digest của bcrypt được mã hóa biểu diễn bằng một **biến thể Base64 riêng**, với alphabet và quy tắc đóng gói khác Base64 RFC 4648 mà nhiều API tiêu chuẩn cung cấp.

Alphabet thường được trình bày là:

```text
./ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789
```

Đặc điểm cần nhớ:

| Thuộc tính | bcrypt encoding | Base64 thông thường |
| --- | --- | --- |
| Bảng ký tự | Bắt đầu bằng `.` và `/`, sau đó chữ cái và chữ số theo thứ tự riêng | Thường bắt đầu bằng `A-Z`, `a-z`, `0-9`, rồi `+`, `/` |
| Đệm `=` | Không dùng cho các đoạn bcrypt chuẩn | Có thể có đệm `=` |
| 16 byte salt | Biểu diễn thành **22 ký tự** | Base64 phổ thông có thể dài **24 ký tự** nếu có đệm |
| Có thể hoán đổi decoder? | **Không** | **Không** |

Vì vậy không lấy trường salt bcrypt rồi tùy tiện giải mã bằng `base64.b64decode` thông thường, cũng không tự chuyển `+` thành `.` để sửa lỗi. Hãy để thư viện bcrypt xử lý biểu diễn chuẩn của nó.

**Các ký tự đã mã hóa biểu diễn không phải một lớp mã hóa bảo mật**. Ai có chuỗi bcrypt đều có thể biết salt theo định dạng của nó; độ an toàn đến từ việc chọn salt riêng và hàm KDF, không phải che giấu alphabet.

## 6. Phần digest: 31 ký tự không nói lên độ mạnh mật khẩu

Phần cuối là **31 ký tự bcrypt Base64** biểu diễn kết quả tính toán bcrypt. Đầu ra bcrypt truyền thống lấy **23 byte được mã hóa** thành đoạn này, phù hợp định dạng lịch sử.

Không nên nhầm:

- 31 ký tự sau cùng **không phải mật khẩu rõ**.
- Không thể “giải mã Base64 digest” để thu lại mật khẩu; giải mã biểu diễn chỉ trả về dữ liệu hash, không đảo được KDF.
- Độ dài digest không chứng minh mật khẩu có 184 bit entropy hay một mức “độ mạnh” tương đương.
- Hai digest khác nhau không chứng minh hai người có mật khẩu khác nhau; chúng có thể được tạo với salt khác nhau.

Với cùng mật khẩu, **cùng salt**, **cùng biến thể** và **cùng cost**, phép tính bcrypt có tính xác định để xác minh. Nhưng trong đăng ký thông thường, salt mới khiến kết quả khác nhau ngay cả với cùng mật khẩu. Đây là lý do không xác minh bằng cách gọi `hashpw(password, gensalt())` rồi so chuỗi với hash đã lưu.

## 7. Giới hạn 72 byte: lỗi dễ gặp nhất khi đọc bcrypt

Nhiều triển khai bcrypt cổ điển chỉ xử lý **72 byte đầu vào** của mật khẩu. Đây là giới hạn theo **byte**, không phải số “ký tự người dùng nhìn thấy”. Một số thư viện/phiên bản mới có thể **từ chối** đầu vào dài hơn thay vì âm thầm cắt; bạn phải kiểm tra hành vi cụ thể của thư viện đang triển khai.

Ví dụ:

| Đầu vào UTF-8 | Số byte minh họa |
| --- | ---: |
| `a` | 1 byte |
| `á` ở dạng Unicode được mã hóa UTF-8 thông thường | 2 byte |
| `🙂` | 4 byte |
| 72 ký tự ASCII, mỗi ký tự 1 byte | 72 byte |
| 40 ký tự `🙂` | 160 byte |

Một mật khẩu có **40 ký tự Unicode** hoàn toàn có thể vượt 72 byte. Nếu thư viện cũ cắt thầm lặng, hai mật khẩu chỉ khác ở phần sau byte 72 có thể được coi như một khi xác minh — không phù hợp với kỳ vọng người dùng.

### 7.1. Không được cắt chuỗi âm thầm để “sửa lỗi”

Những cách xử lý **không nên** áp dụng:

```text
password = password[:72]                # có thể cắt theo ký tự, không phải byte
password_bytes = utf8(password)[:72]    # cắt thầm lặng; có thể cắt giữa ký tự UTF-8
password = trim(lowercase(password))    # thay đổi bí mật người dùng nhập
```

Nếu hệ thống còn dùng bcrypt cho mật khẩu **mới**, hãy có kiểm tra độ dài theo byte rõ ràng trước khi hash, trả lỗi dễ hiểu khi vượt giới hạn và không cắt im lặng. Nếu muốn hỗ trợ mật khẩu/passphrase dài mà không bị giới hạn này, **Argon2id** thường phù hợp hơn cho thiết kế mới.

Với **hash bcrypt đã tồn tại**, cần thử tương thích chính xác theo quy tắc mã hóa, chuẩn hóa và giới hạn của phiên bản từng tạo hash. Thay đổi chính sách quá đột ngột có thể làm người dùng không đăng nhập được hoặc tạo chênh lệch không mong muốn giữa đầu vào cũ và mới.

### 7.2. Unicode normalization và byte NUL

Hai chuỗi hiển thị giống nhau có thể có biểu diễn Unicode khác nhau, ví dụ một ký tự có dấu dạng dựng sẵn so với chữ cái cộng dấu kết hợp. Nếu một node chuẩn hóa Unicode, node khác không chuẩn hóa, bcrypt sẽ nhận các byte khác nhau và có thể xác minh sai. Cần một chính sách **nhất quán giữa đăng ký, đăng nhập, đổi mật khẩu và di trú**.

Một số wrapper bcrypt cũ còn có cách xử lý byte NUL (`0x00`) hoặc chuỗi đầu vào kiểu C khác nhau. Không giả định mọi thư viện và phiên bản có hành vi giống nhau. Đặc biệt, không tự **pre-hash rồi gửi byte thô** vào bcrypt khi chưa đánh giá khả năng gặp byte NUL, giới hạn 72 byte và tương thích với dữ liệu đã lưu.

Các phương án pre-hash mật khẩu cho bcrypt (nếu thật sự cần vì ràng buộc hệ thống) phải được đánh giá kỹ, có định dạng nhất quán và tránh các lỗi liên quan đến tiền xử lý/hash đã biết (*password shucking*). Với hệ thống mới, ưu tiên dùng password KDF nhận mật khẩu đúng theo chính sách thay vì tự lắp ghép nhiều lớp.

## 8. Thực hành Python: lưu đúng format, xác minh bằng thư viện

Ví dụ dùng thư viện **`bcrypt`** cho Python. Đoạn mã cố tình kiểm tra 72 byte để mô tả chính sách **tạo hash bcrypt mới**, không khẳng định đó là cách duy nhất kiểm chứng mọi hash legacy.

```bash
pip install bcrypt
```

```python
import bcrypt

BCRYPT_COST = 12  # Giá trị minh họa; benchmark trước khi dùng production.
MAX_BCRYPT_BYTES = 72


def encode_for_new_bcrypt(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Mật khẩu cần là chuỗi")

    raw = password.encode("utf-8")
    if len(raw) > MAX_BCRYPT_BYTES:
        raise ValueError("Mật khẩu vượt giới hạn 72 byte của chính sách bcrypt")

    # Không trim(), không đổi chữ hoa/thường, không cắt byte.
    return raw


def create_bcrypt_hash(password: str) -> str:
    raw = encode_for_new_bcrypt(password)
    generated_salt = bcrypt.gensalt(rounds=BCRYPT_COST, prefix=b"2b")
    # Hash trả về chứa version, cost, salt và digest.
    return bcrypt.hashpw(raw, generated_salt).decode("ascii")


def verify_bcrypt_hash(password: str, stored_hash: str) -> bool:
    try:
        raw = encode_for_new_bcrypt(password)
        stored = stored_hash.encode("ascii")
        return bool(bcrypt.checkpw(raw, stored))
    except (TypeError, ValueError, UnicodeError):
        # Hash hỏng, đầu vào không phù hợp hoặc mật khẩu sai chính sách.
        # Không lộ mật khẩu/hash trong log.
        return False


# Chỉ là giá trị thử nghiệm, không sử dụng làm mật khẩu thật.
example_password = "Mat-khau-minh-hoa-2026!"
saved = create_bcrypt_hash(example_password)

assert len(saved) == 60
assert saved.startswith("$2b$12$")
assert verify_bcrypt_hash(example_password, saved)
assert not verify_bcrypt_hash("mat-khau-sai", saved)
```

**Điều quan trọng trong đoạn mã:**

1. `bcrypt.gensalt()` sinh salt ngẫu nhiên mới và đưa cost/phiên bản vào dữ liệu để hash.
2. `bcrypt.hashpw()` trả về **toàn bộ chuỗi bcrypt**, không chỉ 31 ký tự digest.
3. `bcrypt.checkpw()` sử dụng **đúng cost và salt trong hash đã lưu** để xác minh; không gọi `gensalt()` khi verify.
4. `len(saved) == 60` là kiểm tra minh họa **dạng bcrypt `$2b$` chuẩn**, không phải bộ xác thực đầy đủ cho mọi biến thể lịch sử.
5. Hàm `verify_bcrypt_hash` ví dụ dùng chính sách không chấp nhận đầu vào dài hơn 72 byte. Khi **di trú hash legacy**, phải có verifier tương thích được kiểm thử riêng; không dùng hàm mẫu để tuyên bố hỗ trợ mọi mật khẩu cũ.

Không in `saved` ra log trong ứng dụng thực tế; bcrypt hash là dữ liệu có thể dùng để tấn công dò đoán ngoại tuyến nếu bị lộ. Ví dụ trên cũng chưa bao gồm rate limiting, quản lý phiên, MFA hay kiểm tra mật khẩu nằm trong danh sách bị rò rỉ.

### 8.1. Hai lần hash giống mật khẩu có bằng nhau không?

```python
first = create_bcrypt_hash("mot-vi-du-khac-2026!")
second = create_bcrypt_hash("mot-vi-du-khac-2026!")

assert first != second  # Salt ngẫu nhiên khác nhau, xác suất trùng cực nhỏ.
assert verify_bcrypt_hash("mot-vi-du-khac-2026!", first)
assert verify_bcrypt_hash("mot-vi-du-khac-2026!", second)
```

Đây là **hành vi mong muốn**. Nếu bạn tự tính hash mới với salt mới rồi so sánh hai chuỗi, việc không bằng nhau **không có nghĩa người dùng nhập sai mật khẩu**.

### 8.2. Đọc metadata mà không sửa nội dung hash

Ví dụ chuỗi mô tả:

```text
$2b$12$[22 ký tự salt][31 ký tự digest]
  | |       |
  | |       +-- Salt và digest đã được mã hóa biểu diễn
  | +---------- Cost = 12
  +------------ Biến thể bcrypt = 2b
```

Ứng dụng có thể ghi **chỉ số tổng hợp** như tỷ lệ hash `2b` hoặc cost 10/12 trong đợt nâng cấp. Nhưng **không** đăng toàn bộ hash người dùng lên dashboard/telemetry và không lấy việc parse bằng biểu thức chính quy làm điều kiện duy nhất để chấp nhận hash.

## 9. Định dạng bcrypt trong cơ sở dữ liệu và API

Một mô hình lưu trữ hỗ trợ nâng cấp về sau:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    login_id VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

Nếu ứng dụng chỉ dùng bcrypt, trường `password_hash` thường nhận chuỗi dài **60 ký tự ASCII** và **không cần cột salt riêng**, vì salt đã nằm trong chuỗi. Tuy nhiên, nếu hệ thống định chuyển dần sang Argon2id hoặc hỗ trợ nhiều KDF, dùng kiểu dữ liệu có sức chứa **dài hơn 60 ký tự** sẽ tránh phải đổi schema mỗi lần nâng cấp.

Đừng lưu riêng 31 ký tự digest mà bỏ salt/cost/phiên bản. Làm vậy có thể làm bản ghi không thể xác minh đúng và gây mất dữ liệu xác thực. Không lưu mật khẩu rõ, không đưa chuỗi hash vào API response, URL, log hoặc kết quả debug.

### 9.1. Luồng xác minh và nâng cấp cost

```mermaid
flowchart TD
    A["Người dùng gửi mật khẩu qua TLS"] --> B["Nhận diện bản hash đang lưu"]
    B --> C["Kiểm tra loại hash có được hỗ trợ?"]
    C --> D{"Đúng định dạng được hỗ trợ?"}
    D -- "Không" --> E["Từ chối an toàn; ghi metric không chứa bí mật"]
    D -- "Có" --> F["Verifier tương ứng đọc version, cost, salt"]
    F --> G{"Mật khẩu hợp lệ?"}
    G -- "Không" --> H["Từ chối và áp dụng throttling"]
    G -- "Có" --> I{"Cần nâng cost hoặc đổi thuật toán?"}
    I -- "Có" --> J["Tạo hash mới từ mật khẩu vừa xác minh, salt mới"]
    J --> K["Cập nhật có điều kiện"]
    I -- "Không" --> L["Kiểm tra MFA/trạng thái tài khoản và phiên"]
    K --> L
```

Chi tiết quan trọng: **không tự phân tích hash rồi chọn tham số từ request của client**, và cần chặn format hoặc cost bất thường nếu nó có thể gây lạm dụng CPU. Tham số bcrypt có trong dữ liệu server quản lý, nhưng vẫn cần xử lý dữ liệu hỏng hoặc sai kiểu an toàn.

### 9.2. Chuyển từ bcrypt sang Argon2id

Khi dịch vụ quyết định lưu mật khẩu mới bằng Argon2id:

1. Phần đăng ký và đổi mật khẩu mới tạo **PHC Argon2id** với salt ngẫu nhiên riêng và tham số đã benchmark.
2. Phần đăng nhập đọc định dạng hash để gọi **bcrypt verifier** cho bản ghi bcrypt cũ, **Argon2id verifier** cho bản ghi mới.
3. Nếu một tài khoản bcrypt được xác minh thành công, dùng **mật khẩu vừa nhập hợp lệ** để tạo Argon2id mới và salt mới.
4. Cập nhật hash có điều kiện để không ghi đè đổi mật khẩu đồng thời.
5. Với tài khoản không đăng nhập, duy trì xác minh legacy trong thời gian được chấp nhận hoặc yêu cầu đặt lại mật khẩu an toàn.

Ví dụ cập nhật có điều kiện:

```sql
UPDATE users
SET password_hash = :new_argon2id_phc
WHERE id = :user_id
  AND password_hash = :old_bcrypt_hash;
```

Nếu update trả về 0 hàng, có thể bản ghi đã thay đổi bởi request khác. Không ghi đè mù quáng; quyết định cấp phiên cũng phải xét trạng thái thông tin xác thực còn hiệu lực, đặc biệt khi có thay đổi mật khẩu đồng thời.

**Không thể chuyển đổi hash bcrypt đã lưu thành hash Argon2id của mật khẩu gốc mà không biết mật khẩu đó.** Cũng không thể bảo đảm chỉ đổi hai ký tự tiền tố thành `$argon2id$` là tương đương thuật toán mới; hai format và phép tính hoàn toàn khác.

## 10. Đánh giá an toàn của hệ thống dùng bcrypt

### 10.1. Khác biệt giữa kiểm tra API trực tuyến và dò đoán ngoại tuyến

- **Trực tuyến:** kẻ tấn công phải gọi API đăng nhập; giới hạn thử, MFA/passkeys, giám sát và chống credential stuffing có thể giảm rủi ro. bcrypt không thay thế các lớp này.
- **Ngoại tuyến:** nếu lấy được bcrypt hash, kẻ tấn công có thể thử mật khẩu với cost/salt đã lưu trên phần cứng riêng. Càng nhiều mật khẩu dễ đoán thì càng nguy hiểm; bcrypt làm tăng chi phí thử nhưng không loại bỏ khả năng đoán.
- **Mật khẩu đã bị lộ rõ:** nếu bị phishing, malware hoặc tái sử dụng từ hệ thống khác, người tấn công có thể biết ngay mật khẩu; độ dài hash hay cost không giải quyết triệt để sự cố đó.

### 10.2. bcrypt và tính memory-hard

bcrypt chủ yếu điều chỉnh **chi phí tính toán** qua tham số cost; nó không cung cấp cách điều chỉnh lượng bộ nhớ làm việc độc lập tương tự Argon2id hoặc scrypt. Đó là một lý do nhiều hệ thống mới ưu tiên **Argon2id**: thuật toán có tham số bộ nhớ/thời gian và mục tiêu làm tăng giá thành tấn công song song khi hash bị lộ.

Tuy nhiên, một hệ thống bcrypt đang dùng thư viện bảo trì tốt, salt riêng, cost được đo phù hợp và các kiểm soát bổ sung vẫn có thể duy trì mức phòng vệ nhất định. Không “nâng cấp” bằng cách bỏ qua tương thích hash cũ hoặc chấp nhận lỗi đăng nhập hàng loạt.

### 10.3. Phân biệt salt và pepper

Salt trong bcrypt **công khai** và có sẵn ở chuỗi hash. Pepper (nếu dùng) là **bí mật bổ sung** phải được quản lý ngoài DB, có kế hoạch phân phối/luân chuyển. Không thêm pepper theo một phép nối tùy tiện rồi giả định không có rủi ro với 72 byte, byte NUL hay hệ thống nhiều node. Nếu một scheme peppering được triển khai, phải ghi nhận phiên bản và quy tắc mã hóa để có thể xác minh, rehash và xử lý mất khóa an toàn.

## 11. Bài tập có lời giải

### Bài 1 — Phân tích chiều dài chuỗi

**Đề:** Một chuỗi dạng `$2b$12$` theo sau bởi 22 ký tự salt và 31 ký tự digest. Tổng số ký tự là bao nhiêu? Salt và digest có ngăn cách bằng `$` riêng hay không?

**Đáp án:** `4 + 2 + 1 + 22 + 31 = 60` ký tự ASCII. Salt và digest được **nối liền**, không có dấu `$` phân cách riêng giữa chúng; thư viện biết vị trí nhờ độ dài biểu diễn cố định.

### Bài 2 — Cost tăng có làm hash cũ tự đổi?

**Đề:** DB có nhiều hash `$2b$10$...`. Hôm nay server cấu hình cost 12. Người dùng chưa đăng nhập lại. Cost của bản ghi cũ đang là bao nhiêu?

**Đáp án:** Vẫn là **10**; cost được ghi vào chuỗi khi hash được tạo. Sau khi xác minh đúng mật khẩu theo hash cũ, mới tạo hash mới với cost 12 và salt mới, rồi lưu có điều kiện. Không đổi trực tiếp `10` thành `12` trong chuỗi.

### Bài 3 — Vì sao không dùng Base64 thông thường?

**Đề:** Một lập trình viên lấy 22 ký tự salt của bcrypt rồi dùng một thư viện Base64 RFC 4648 để decode như salt chuẩn. Việc này có đáng tin không?

**Đáp án:** **Không.** bcrypt dùng alphabet và cách đóng gói riêng, không tương đương Base64 phổ thông. Phải dùng thư viện bcrypt hoặc API được thiết kế cho đúng định dạng, không tự sửa bảng ký tự.

### Bài 4 — Passphrase 40 ký tự vẫn bị giới hạn?

**Đề:** Một mật khẩu gồm 40 emoji `🙂`. Nếu mỗi emoji được mã hóa thành 4 byte UTF-8, bcrypt legacy có giới hạn 72 byte thì điều gì cần chú ý?

**Đáp án:** `40 × 4 = 160 byte`, vượt giới hạn 72 byte. Một số triển khai cũ có thể cắt thầm lặng, một số thư viện mới từ chối. Chính sách mới phải kiểm tra theo **byte**, không cắt. Để chấp nhận mật khẩu dài mà không gặp ràng buộc này, ưu tiên KDF như Argon2id; di trú legacy cần kiểm thử tương thích.

### Bài 5 — Cùng mật khẩu, hash khác nhau

**Đề:** Hash hai lần cùng mật khẩu `MotViDu!` bằng `bcrypt.gensalt(rounds=12)` cho hai chuỗi không giống nhau. Đó có phải lỗi?

**Đáp án:** **Không.** Mỗi lần sinh salt mới nên chuỗi hash thường khác nhau. Cả hai vẫn có thể xác minh đúng cùng mật khẩu bằng `bcrypt.checkpw` vì salt được lưu ngay trong chuỗi.

### Bài 6 — Thay tiền tố có an toàn không?

**Đề:** Hệ thống có các hash `$2a$` cũ. Nhóm kỹ thuật muốn chạy SQL `REPLACE(password_hash, '$2a$', '$2b$')` để “nâng cấp”.

**Đáp án:** Không làm thế. Các tiền tố thể hiện lịch sử xử lý đầu vào và có thể khác nhau giữa triển khai, nhất là với byte không phải ASCII. Phải xác minh bằng verifier legacy tương thích, rồi **hash lại từ mật khẩu đã xác minh** để tạo một bản ghi hiện đại.

### Bài 7 — Nên lưu 60 ký tự hay nhiều hơn?

**Đề:** Bảng `users.password_hash` hiện là `CHAR(60)`. Nhóm muốn hỗ trợ Argon2id song song với bcrypt.

**Đáp án:** Trường 60 ký tự có thể không đủ cho PHC Argon2id và gây cắt dữ liệu. Nên dùng cột có sức chứa phù hợp như `TEXT` hoặc `VARCHAR` đủ dài theo chính sách DB, bảo đảm không cắt im lặng và kiểm thử cả quá trình lưu, đọc, xác minh trước khi di trú.

## 12. Checklist và tiêu chí hoàn thành

- [ ] Biết phân biệt **tiền tố, cost, salt và digest** trong bcrypt 60 ký tự.
- [ ] Hiểu các tiền tố `$2a$`, `$2b$`, `$2x$`, `$2y$` có thể phản ánh khác biệt triển khai; không sửa nhãn thủ công.
- [ ] Hiểu cost là tham số số mũ và đánh giá cost bằng benchmark trên hạ tầng thực tế.
- [ ] Salt được sinh riêng cho mỗi hash và lưu cùng kết quả; không tự sinh salt mới lúc verify.
- [ ] Không dùng Base64 decoder thông thường để tự đọc salt/digest bcrypt.
- [ ] Không nhầm 31 ký tự digest với mật khẩu hoặc số bit entropy bí mật của mật khẩu.
- [ ] Kiểm tra giới hạn 72 **byte**, Unicode và phiên bản thư viện; không cắt mật khẩu im lặng.
- [ ] Gọi API bcrypt chuẩn để hash/verify, không so sánh hai hash có salt khác nhau.
- [ ] Lưu toàn bộ bcrypt hash, chuẩn bị schema đủ rộng cho Argon2id và KDF tương lai.
- [ ] Có cơ chế phát hiện hash legacy, rehash sau xác minh thành công và cập nhật có điều kiện.
- [ ] API đăng nhập có giới hạn thử, MFA khi phù hợp, kiểm soát tải và bảo vệ phiên.
- [ ] Không lưu mật khẩu rõ, không ghi hash thật vào log và bảo vệ DB/backup trước truy cập trái phép.

**Tiêu chí hoàn thành:** Bạn có thể phân tích đúng cấu trúc bcrypt `$2b$<cost>$<salt><digest>`, nêu ý nghĩa và giới hạn của từng trường, giải thích vì sao hash dùng salt không thể so trực tiếp, viết hàm tạo/xác minh hash bằng thư viện và thiết kế di trú an toàn sang Argon2id khi cần.

### Tài liệu tham khảo

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): lựa chọn bcrypt, Argon2id, salt, pepper, giới hạn đầu vào và nâng cấp hash.
- [Python bcrypt — tài liệu dự án](https://github.com/pyca/bcrypt): API `hashpw`, `gensalt`, `checkpw`, hỗ trợ tiền tố và thay đổi hành vi độ dài mật khẩu giữa các phiên bản.
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn đối với mật khẩu và cơ chế xác minh.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106): tham khảo khi cân nhắc di trú bcrypt sang Argon2id.
