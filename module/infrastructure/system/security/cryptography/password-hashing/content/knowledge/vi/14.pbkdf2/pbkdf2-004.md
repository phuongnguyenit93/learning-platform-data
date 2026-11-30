# Salt trong PBKDF2

**Salt trong PBKDF2** là một chuỗi byte được sinh ngẫu nhiên cho **từng bản ghi mật khẩu**, rồi truyền vào hàm dẫn xuất khóa từ mật khẩu PBKDF2 (*Password-Based Key Derivation Function 2*). Salt khiến hai tài khoản dùng cùng một mật khẩu thường tạo ra **hai giá trị dẫn xuất khác nhau**, hạn chế khả năng sử dụng chung bảng tính trước hoặc một kết quả thử đoán cho nhiều bản ghi khi cơ sở dữ liệu bị lộ.

Đây là bài thuộc chương **PBKDF2** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu của module là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, so sánh Argon2id, bcrypt, scrypt, PBKDF2, hiệu chỉnh chi phí và nâng cấp hash. Trong phạm vi đó, bài này đi sâu vào **vai trò và vòng đời của salt khi sử dụng PBKDF2**, từ thời điểm sinh salt đến lúc xác minh và thay đổi chính sách.

> **Nguyên tắc then chốt:** PBKDF2 phải có **salt ngẫu nhiên đủ dài, riêng cho mỗi bản ghi**, được lưu cùng thuật toán, số vòng lặp và kết quả dẫn xuất. Salt **không phải bí mật**, không cộng thêm entropy cho mật khẩu, và **không thay thế** số vòng lặp đủ lớn hoặc mật khẩu khó đoán.

## 1. PBKDF2 hoạt động với mật khẩu và salt như thế nào?

PBKDF2 nhận một mật khẩu, một salt, số vòng lặp và độ dài đầu ra, rồi lặp lại một hàm giả ngẫu nhiên (*pseudorandom function*, PRF) như **HMAC-SHA-256** để tạo ra một dãy byte dùng trong xác minh mật khẩu:

\[
\mathrm{DK}=\mathrm{PBKDF2}_{\mathrm{PRF}}(P,S,c,\mathrm{dkLen})
\]

Trong đó:

| Ký hiệu | Ý nghĩa | Có phải bí mật? |
| --- | --- | --- |
| `P` | Mật khẩu của người dùng, được mã hóa thành byte nhất quán | **Có** |
| `S` | Salt ngẫu nhiên của riêng bản ghi | Không |
| `c` | Số vòng lặp (*iteration count*) | Không |
| `dkLen` | Độ dài byte đầu ra cần lưu | Không |
| `PRF` | Hàm được lặp lại, thường là HMAC với một hàm băm như SHA-256 | Không |
| `DK` | Khóa dẫn xuất (*derived key*) dùng làm giá trị xác minh | Không phải plaintext; phải bảo vệ như password hash |

Một luồng đăng ký điển hình:

```text
Người dùng đặt mật khẩu P
           |
           v
Server kiểm tra chính sách, không ghi plaintext vào log
           |
           v
Sinh salt S riêng bằng CSPRNG
           |
           v
PBKDF2-HMAC-SHA256(P, S, c, dkLen)
           |
           v
Lưu {scheme, prf, iterations, dkLen, salt, derived_key}
```

Khi đăng nhập, server lấy **salt và tham số đang lưu** của tài khoản, chạy lại PBKDF2 trên mật khẩu ứng viên rồi so sánh kết quả với `derived_key`. Nếu ứng viên đúng và các đầu vào giống nhau, PBKDF2 tạo **cùng một dãy byte**. Nếu tạo salt mới trong lần verify, kết quả thường khác ngay cả khi mật khẩu nhập đúng.

Đây là cơ chế **dẫn xuất và xác minh một chiều**, không phải cơ chế mã hóa có thể giải mã. Server không cần và không nên lưu mật khẩu gốc để lấy lại về sau.

## 2. Salt nằm ở đâu trong phép tính PBKDF2-HMAC?

PBKDF2 có quy tắc xử lý salt **nội tại**, không phải phép ghép chuỗi tùy ý trước hoặc sau hàm băm. Với một khối đầu ra có chỉ số `i`, PBKDF2-HMAC được mô tả khái niệm như sau:

\[
U_1=\mathrm{PRF}(P,S\,\|\,\mathrm{INT}_{32,\mathrm{BE}}(i))
\]

\[
U_j=\mathrm{PRF}(P,U_{j-1})\quad (j=2,\ldots,c)
\]

\[
T_i=U_1\oplus U_2\oplus\cdots\oplus U_c.
\]

Các khối `T_i` được ghép và cắt theo `dkLen` để có `DK` cuối cùng.

Ý nghĩa các ký hiệu:

- `PRF` thường là **HMAC-SHA-256**; trong mô hình PBKDF2-HMAC, byte của mật khẩu đóng vai trò **khóa HMAC**, còn salt cùng chỉ số khối là dữ liệu đưa vào lần PRF đầu tiên.
- `\|` là phép nối byte; `INT₃₂,BE(i)` là chỉ số khối được mã hóa thành số nguyên 32 bit big-endian, không phải văn bản `"1"`, `"2"`.
- `\oplus` là XOR của các khối byte.
- `c` là số lần áp dụng PRF cho **mỗi khối đầu ra**, không phải số giây. Nếu `dkLen` dài hơn một khối PRF, PBKDF2 phải tạo thêm khối.

Điều quan trọng nhất của bài không phải tự viết các công thức này bằng tay, mà là hiểu: **salt được đưa vào đúng API PBKDF2**, và thư viện đảm bảo việc nối, đánh số khối và tính vòng lặp theo tiêu chuẩn. Không thay bằng `SHA256(password + salt)` hay `SHA256(PBKDF2(password))` rồi gọi đó là PBKDF2 chuẩn.

### Ví dụ hai bản ghi có cùng mật khẩu

Giả sử cả A và B đều dùng mật khẩu `P`:

```text
                         +-- PBKDF2(P, salt_A, c, 32) --> DK_A
Mật khẩu P --------------|
                         +-- PBKDF2(P, salt_B, c, 32) --> DK_B

salt_A khác salt_B  =>  DK_A và DK_B thông thường khác nhau
```

Hai kết quả khác nhau không có nghĩa hai mật khẩu gốc khác nhau. Chính việc dùng **salt riêng** đã tạo ra sự tách biệt mong muốn.

## 3. Vì sao phải sinh salt **riêng cho mỗi bản ghi**?

Hãy xét một database có 100.000 tài khoản. Kẻ tấn công lấy được các password record và muốn thử mật khẩu phổ biến `123456`.

**Trường hợp không salt hoặc salt chung:** nếu tất cả bản ghi có cùng PRF, `c`, `dkLen` và salt, đối tượng tấn công có thể tính **một** kết quả PBKDF2 cho ứng viên `123456` rồi so sánh kết quả đó với nhiều bản ghi. Với những mật khẩu phổ biến, họ cũng có thể tính trước bảng ứng viên theo cấu hình dùng chung.

**Trường hợp salt riêng:** để thử cùng ứng viên `123456` trên 100.000 tài khoản có salt khác nhau, họ phải tính PBKDF2 với **salt tương ứng** của từng bản ghi. Một kết quả tính cho `salt_A` không thể trực tiếp sử dụng để xác minh bản ghi có `salt_B`.

| Thiết kế | Có lộ ngay hai tài khoản dùng chung mật khẩu không? | Khả năng dùng lại một phép tính PBKDF2 cho nhiều bản ghi |
| --- | --- | --- |
| Không có salt | Thường có, nếu các tham số giống nhau | Cao |
| Một salt cấu hình chung cho toàn ứng dụng | Thường có, nếu các tham số giống nhau | Cao trong phạm vi salt chung |
| Salt sinh từ username/email | Salt có thể khác nhau, nhưng có tính dự đoán và không đáp ứng yêu cầu ngẫu nhiên | Khó dùng một kết quả cho username khác, nhưng có thể chuẩn bị trước cho các giá trị dự đoán được |
| Salt ngẫu nhiên, riêng cho từng bản ghi | Thông thường không thể suy ngay từ hash bằng nhau | Một phép tính không dùng lại trực tiếp giữa các salt khác nhau |

Salt riêng làm giảm lợi ích của **rainbow table** và các phép tính tiền xử lý dùng lại cho nhiều tài khoản. Đây là đặc tính chống dò đoán **ngoại tuyến ở quy mô lớn**; không phải một khóa bí mật.

### Từng tài khoản hay từng lần tạo hash?

Quy tắc tốt là **mỗi bản ghi password hash mới có salt mới**:

1. Tài khoản A tạo mật khẩu lần đầu: sinh `salt_A1`.
2. Tài khoản B tạo mật khẩu: sinh `salt_B1`, độc lập với `salt_A1`.
3. A đổi mật khẩu: sinh `salt_A2` mới, kể cả nếu người dùng vô tình chọn lại mật khẩu cũ.
4. A được rehash bằng số vòng lặp cao hơn khi đăng nhập hợp lệ: tạo bản ghi mới với **salt mới**, cùng metadata chính sách mới.

Ngược lại, khi **xác minh cùng một bản ghi**, phải dùng lại **salt đã lưu của bản ghi đó**. “Salt riêng mỗi lần hash mới” không có nghĩa “salt mới mỗi lần đăng nhập”.

## 4. Đặc điểm của salt tốt: ngẫu nhiên, độc lập, đủ dài

Với PBKDF2, một cách chọn thực hành phổ biến là salt ngẫu nhiên **16 byte (128 bit)** hoặc dài hơn khi thư viện/chính sách áp dụng yêu cầu. Salt phải được tạo từ **CSPRNG** (*cryptographically secure pseudorandom number generator*) qua API an toàn của hệ điều hành hoặc thư viện mật mã được bảo trì.

Ví dụ Python:

```python
import secrets

salt = secrets.token_bytes(16)  # 16 byte = 128 bit
```

`secrets.token_bytes()` phù hợp cho việc tạo salt bảo mật. Không dùng `random.random()`, số người dùng, timestamp, ngày đăng ký hay một seed cố định để thay cho salt ngẫu nhiên.

### Tại sao 128 bit thường đủ để các salt không bị trùng?

Nếu `n` salt được chọn **độc lập và đồng đều** trong không gian `2^b` giá trị, xác suất có ít nhất một cặp trùng có thể được ước lượng bằng *birthday bound* khi xác suất nhỏ:

\[
P(\text{trùng ít nhất một cặp})\approx\frac{n(n-1)}{2^{b+1}}.
\]

Với `b=128` và `n=10^6` bản ghi, xác suất gần đúng chỉ khoảng `1{,}5\times10^{-27}`. Đây là phép tính trong **mô hình CSPRNG hoạt động đúng**; không có nghĩa khóa hay mật khẩu được an toàn nếu nguồn ngẫu nhiên thực tế yếu hoặc bị thao túng.

Nếu một hệ thống thấy salt bị trùng hàng loạt, vấn đề cần điều tra là **nguồn sinh, việc sao chép bản ghi hoặc quy trình tạo salt**, chứ không phải âm thầm thêm username vào salt để chữa cháy.

### Salt cần duy nhất nhưng không cần bí mật

Salt được lưu cùng password hash và thường hiển thị trong chuỗi mã hóa bản ghi. Kẻ tấn công lấy được database có thể biết salt; **mô hình bảo mật PBKDF2 giả định như vậy**. Salt không tăng số khả năng bí mật mà người dùng chọn.

Ví dụ, mật khẩu sáu chữ số ngẫu nhiên đều chỉ có:

\[
\log_2(10^6)\approx 19{,}9\ \text{bit entropy}.
\]

Thêm một salt công khai dài 128 bit **không nâng entropy mật khẩu lên 147,9 bit**. Salt chủ yếu loại bỏ khả năng dùng chung kết quả KDF giữa các bản ghi, còn PBKDF2 tăng chi phí tính một ứng viên bằng số vòng lặp.

## 5. Phân biệt salt với mật khẩu, pepper và tham số vòng lặp

| Thành phần | Nơi quản lý | Có phải giữ bí mật? | Khi nào thay đổi? |
| --- | --- | --- | --- |
| **Mật khẩu** | Người dùng và luồng nhập mật khẩu an toàn; server chỉ xử lý tạm thời | **Có** | Khi người dùng đổi, reset hoặc có dấu hiệu bị lộ |
| **Salt** | Lưu cùng bản ghi PBKDF2 | Không | **Mỗi lần tạo password hash mới** |
| **Số vòng lặp `c`** | Metadata của hash và chính sách server | Không | Khi chính sách hiệu chỉnh chi phí được nâng cấp |
| **PRF/HMAC** | Metadata/thuật toán đã chọn | Không | Khi thay đổi cấu hình KDF hoặc di chuyển sơ đồ |
| **`dkLen`** | Metadata/định dạng bản ghi | Không | Theo mục tiêu sử dụng và chính sách của sơ đồ |
| **Pepper** (nếu dùng) | Kho bí mật phía server, tách khỏi database | **Có** | Theo chính sách quản lý khóa hoặc khi nghi bị lộ |

**Pepper** là lớp bảo vệ bổ sung trong một thiết kế đã được kiểm chứng. Pepper không thay thế salt: nếu pepper là một khóa chung cho nhiều tài khoản nhưng không có salt riêng, việc tính thử vẫn có thể chia sẻ giữa các bản ghi trong những sơ đồ nhất định. Nếu pepper bị lộ cùng bản dump database, đối tượng tấn công lại có thể sử dụng thông tin đó khi thử mật khẩu.

Đừng tự nối các byte `password + pepper + salt` theo công thức tùy ý rồi đưa vào PBKDF2 mà không có thiết kế, kiểm thử tương thích và kế hoạch xoay khóa. Salt đã có **tham số riêng** trong API chuẩn; pepper cần kiến trúc quản lý riêng.

## 6. Salt không cứu được PBKDF2 có vòng lặp quá thấp

PBKDF2 là KDF tăng **công việc tính toán** bằng cách lặp PRF. Nếu số vòng lặp `c` quá thấp, đối tượng tấn công có bản dump database vẫn có thể thử nhiều ứng viên cho **từng** salt với chi phí thấp.

Giả sử `c=1.000` và `c=600.000` trong cùng môi trường. Về mặt số lượt PRF cho mỗi khối đầu ra, phương án thứ hai cần số vòng **gấp 600 lần** phương án thứ nhất. Nhưng đây **không phải** ước lượng chính xác thời gian đo được hoặc số mật khẩu mỗi giây trên GPU: còn có overhead, tối ưu thư viện, độ dài đầu ra và phần cứng.

### Tác động của các tham số

| Tham số | Thay đổi gì? | Không thay đổi gì? |
| --- | --- | --- |
| **Salt dài và ngẫu nhiên** | Giảm trùng salt và khả năng chia sẻ phép tính/tiền tính toán | Không làm mỗi lượt PRF tốn nhiều RAM theo kiểu Argon2id |
| **`c` lớn hơn** | Tăng số lần áp dụng PRF cho mỗi khối dẫn xuất | Không tăng entropy mật khẩu gốc; không tạo memory hardness dung lượng lớn |
| **PRF khác** | Ảnh hưởng phép tính, kích thước khối và khả năng tương thích | Không làm thay đổi nguyên tắc salt phải riêng |
| **`dkLen` dài hơn** | Có thể cần nhiều khối đầu ra hơn và làm tổng công việc tăng | Không thay thế chọn `c` thích hợp |

Nên chọn số vòng lặp PBKDF2-HMAC-SHA256 theo **khuyến nghị hiện hành của tiêu chuẩn/thư viện** và benchmark trên phần cứng thực tế, không sao chép một số cố định từ ví dụ rồi coi là đúng vĩnh viễn. Điều kiện tương thích hoặc tuân thủ có thể khiến PBKDF2 được lựa chọn; ở hệ thống mới có khả năng triển khai memory-hard KDF, **Argon2id** thường là lựa chọn được ưu tiên.

### So sánh với các KDF khác

| Thuật toán | Cơ chế tạo chi phí chính | Mối liên hệ với salt |
| --- | --- | --- |
| **PBKDF2-HMAC** | Số vòng lặp PRF/HMAC, chủ yếu tăng công việc CPU | Salt là tham số chuẩn của hàm; cần riêng từng bản ghi |
| **Argon2id** | Bộ nhớ, số pass và mức song song; có tính memory-hard | Salt ngẫu nhiên riêng, thường được thư viện tạo và mã hóa cùng tham số |
| **scrypt** | Chi phí tính và bộ nhớ có thể điều chỉnh bằng `N, r, p` | Salt riêng cho mỗi bản ghi, giúp hạn chế tiền tính toán |
| **bcrypt** | Hệ số cost ảnh hưởng công việc tính | Salt thường được mã hóa trong hash; nhiều triển khai có giới hạn đầu vào **72 byte** |

Không có thuật toán nào tự khiến mật khẩu phổ biến trở nên ngẫu nhiên. Người dùng cần chọn mật khẩu **dài, khó đoán và duy nhất**; server phải kết hợp KDF với salt, kiểm soát luồng đăng nhập, MFA/passkey và kế hoạch nâng cấp hash.

## 7. Lưu bản ghi PBKDF2: cần những gì ngoài salt?

Nếu chỉ lưu `DK` mà không lưu salt, PRF hoặc số vòng lặp, server có thể không xác minh được mật khẩu sau khi cấu hình thay đổi. Bản ghi có thể được biểu diễn ở mức logic:

```text
password_record = {
    scheme: "PBKDF2",
    prf: "HMAC-SHA256",
    iterations: 600000,
    dk_len: 32,
    salt: "<16 byte ngẫu nhiên được mã hóa>",
    derived_key: "<kết quả PBKDF2 được mã hóa>"
}
```

`600000` là **giá trị minh họa cho luồng dữ liệu**; khi sử dụng production phải xác minh khuyến nghị phù hợp và đo tải. Không có yêu cầu phải lưu dưới JSON hay thành sáu cột riêng: hệ thống có thể sử dụng chuỗi hash chuẩn hóa do framework cung cấp, miễn là thông tin đủ và được phân tích an toàn.

### Những yêu cầu quan trọng về định dạng

- **Lưu byte nguyên vẹn:** dùng mã hóa lưu trữ như Base64 cho salt và `DK` nếu cần biểu diễn trong JSON/SQL text. Base64 **không mã hóa bí mật**.
- **Ghi thuật toán rõ ràng:** HMAC-SHA256 và HMAC-SHA512 là các PRF khác nhau; không thay tên PRF rồi dùng lại `DK` cũ.
- **Ghi số vòng lặp trên từng bản ghi:** bản ghi cũ và mới có thể dùng `c` khác nhau; verify phải đọc chính số vòng lặp của bản ghi mục tiêu.
- **Ghi kích thước đầu ra hoặc suy ra theo định dạng đã khóa:** `dkLen` cần khớp số byte đã dẫn xuất.
- **Không cho client tự gửi tham số tự do** để yêu cầu server chạy `c` cực lớn hoặc một `dkLen` khổng lồ. Bản ghi và API phải được kiểm soát, giới hạn và kiểm chứng.
- **Không coi salt là secret:** cho phép lưu cùng hash nhưng vẫn phải phân quyền database vì bảng hash có giá trị với đối tượng tấn công.

Nếu thư viện/framework tự mã hóa các trường trong một chuỗi, ưu tiên API chính thức để tránh parser tự viết, lỗi thứ tự byte, Base64 khác biến thể hoặc thiếu kiểm tra tính hợp lệ.

## 8. Ví dụ Python: mỗi tài khoản một salt và xác minh an toàn

Python có `hashlib.pbkdf2_hmac()`, được dùng để minh họa API chuẩn. Mã dưới đây tạo bản ghi PBKDF2-HMAC-SHA256, dùng CSPRNG để lấy salt mới, mã hóa bản ghi cho lưu trữ và dùng `hmac.compare_digest()` để so sánh kết quả. Các hằng số chi phí mang tính **minh họa cần benchmark**, không phải chính sách production phổ quát.

```python
import base64
import hashlib
import hmac
import secrets

PRF = "sha256"
ITERATIONS = 600_000     # Ví dụ; hiệu chỉnh theo chính sách và hạ tầng.
SALT_BYTES = 16         # 128 bit; mỗi lần tạo record lấy salt mới.
DK_BYTES = 32


def make_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_BYTES)
    dk = hashlib.pbkdf2_hmac(
        PRF,
        password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=DK_BYTES,
    )
    return {
        "scheme": "pbkdf2",
        "prf": PRF,
        "iterations": ITERATIONS,
        "dk_len": DK_BYTES,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "dk_b64": base64.b64encode(dk).decode("ascii"),
    }


def verify_record(password: str, record: dict) -> bool:
    # Giả định record đã qua lớp validate về schema/giới hạn tài nguyên,
    # không lấy tham số tùy ý từ input công khai của client.
    if record["scheme"] != "pbkdf2" or record["prf"] != PRF:
        return False
    salt = base64.b64decode(record["salt_b64"], validate=True)
    expected = base64.b64decode(record["dk_b64"], validate=True)
    if len(salt) != SALT_BYTES or len(expected) != record["dk_len"]:
        return False
    actual = hashlib.pbkdf2_hmac(
        record["prf"],
        password.encode("utf-8"),
        salt,  # Đọc lại salt cũ; KHÔNG tạo salt mới khi verify.
        record["iterations"],
        dklen=record["dk_len"],
    )
    return hmac.compare_digest(actual, expected)


record_a = make_record("example-password-not-for-real-use")
record_b = make_record("example-password-not-for-real-use")

assert record_a["salt_b64"] != record_b["salt_b64"]
assert record_a["dk_b64"] != record_b["dk_b64"]
assert verify_record("example-password-not-for-real-use", record_a)
assert not verify_record("wrong-password", record_a)
```

**Lưu ý về ví dụ:**

1. Hai bản ghi với **mật khẩu giống hệt** thường có salt và `DK` khác nhau vì salt được sinh độc lập.
2. Khi verify, hàm đọc `salt_b64` và `iterations` từ **bản ghi đã lưu**, không dùng các hằng số hiện tại để thay thế số vòng lặp cũ.
3. `compare_digest()` giúp tránh một số rò rỉ thời gian do so sánh byte theo kiểu thông thường; nó không tự giải quyết toàn bộ vấn đề **timing leak** và dò tên tài khoản.
4. Mã trên giả định dữ liệu record hợp lệ. Ứng dụng thật phải **validate kiểu dữ liệu, kích thước, giới hạn iteration và PRF được cho phép** trước khi cấp phát/tính toán; cần xử lý lỗi Base64, định dạng hỏng và các trường thiếu.
5. Không ghi mật khẩu thật, salt nếu không cần thiết, `DK` hoặc request body vào log. Dù salt công khai, không có lý do phát tán toàn bộ password record.
6. Nếu hệ thống lưu nhiều PRF khác nhau, bộ xác minh cần phân luồng có kiểm soát theo metadata lịch sử, không chỉ cố định `PRF` như hàm minh họa.

Đối với dự án thực tế, nên ưu tiên cơ chế password hashing của framework hoặc thư viện bảo mật có **chuẩn định dạng, giới hạn đầu vào, chính sách nâng cấp và kiểm thử** thay vì xây dựng toàn bộ cơ chế lưu trữ riêng chỉ từ đoạn mã học tập này.

## 9. Quy trình đăng nhập: vì sao không được sinh salt mới?

Giả sử lúc đăng ký server tạo:

\[
\mathrm{DK_{saved}}=\mathrm{PBKDF2}(P,S_{\mathrm{saved}},c_{\mathrm{saved}},\mathrm{dkLen}).
\]

Lúc đăng nhập, user cung cấp `P'`. Server phải dùng:

\[
\mathrm{DK_{candidate}}=\mathrm{PBKDF2}(P',S_{\mathrm{saved}},c_{\mathrm{saved}},\mathrm{dkLen}).
\]

So sánh `DK_candidate` với `DK_saved` bằng phương thức phù hợp. Nếu server tạo salt mới `S_new` ngay trong lúc verify, đầu ra hầu như luôn khác, làm mật khẩu đúng bị từ chối.

```text
Đăng ký:  P  + S1 + c1 -> DK1 -> lưu S1, c1, DK1

Đăng nhập:
  P' + S1 + c1 -> DK' -> so với DK1    [ĐÚNG QUY TRÌNH]
  P' + S2 + c1 -> DK''                 [SAI: dùng salt mới]
```

Sự khác nhau giữa **salt mới cho bản ghi mới** và **salt cũ để verify bản ghi đang lưu** là quy tắc quan trọng xuyên suốt vòng đời mật khẩu.

### Cần làm gì nếu password record không hợp lệ?

Thư viện hoặc tầng lưu trữ phải nhận diện và xử lý bản ghi hỏng mà không rơi về thuật toán yếu hay bỏ qua bước so sánh. Không để client quyết định iterations bằng tham số tùy ý và không cố “thử tất cả PRF” không kiểm soát. Với yêu cầu đăng nhập, phản hồi bên ngoài nên đủ chung để hạn chế dò tên tài khoản; log kỹ thuật chỉ ghi loại lỗi/ID tương quan, không ghi plaintext.

## 10. Khi nào phải thay salt: đổi mật khẩu và nâng cấp PBKDF2

Khi người dùng đổi/đặt lại mật khẩu, cần **tạo bản ghi mới với salt mới** cùng chính sách hiện hành. Khi chính sách số vòng lặp hoặc PRF được nâng cấp, bản ghi cũ vẫn cần xác minh bằng tham số đã lưu trước khi rehash.

Quy trình:

1. **Xác minh mật khẩu ứng viên** bằng PRF, salt, số vòng lặp và `dkLen` của bản ghi cũ.
2. Nếu xác minh đúng và chính sách mới yêu cầu nâng cấp, **tạo salt mới bằng CSPRNG**.
3. Tính PBKDF2 (hoặc Argon2id nếu chuyển thuật toán) trên **mật khẩu người dùng vừa nhập hợp lệ** với tham số mới.
4. Ghi bản ghi mới cùng metadata mới bằng cập nhật **nguyên tử hoặc có điều kiện**, tránh ghi đè một lần đổi mật khẩu đồng thời.
5. Tiếp tục bảo vệ luồng đăng nhập: chống lạm dụng, xác thực bổ sung, cấp phiên và thu hồi phiên khi chính sách yêu cầu.

```text
PBKDF2-HMAC-SHA256, c_cu, salt_cu, DK_cu
       |
       |  người dùng đăng nhập với mật khẩu hợp lệ
       v
       |  xác minh bằng c_cu và salt_cu
       v
PBKDF2-HMAC-SHA256, c_moi, salt_moi, DK_moi
       |
       v
Lưu bản ghi mới, thay bản ghi cũ có kiểm soát
```

**Không thể biến `DK_cu` thành `DK_moi` của cùng mật khẩu gốc chỉ bằng cách chạy PBKDF2 thêm vòng trên `DK_cu`.** Đầu vào của PBKDF2 là **mật khẩu gốc**, không phải một hash cũ tùy tiện. Nếu không còn cách xác minh tương thích hoặc mật khẩu có nguy cơ bị lộ, có thể cần **đặt lại mật khẩu an toàn** thay vì rehash tự động.

### Lưu ý khi nâng cấp từ PBKDF2-HMAC-SHA1

Một số hệ thống cũ dùng PBKDF2-HMAC-SHA1 vì lý do lịch sử. Không thể chỉ thay chuỗi `"sha1"` thành `"sha256"` trong metadata của bản ghi và xem là đã nâng cấp: **PRF thay đổi làm kết quả khác**. Cần xác minh bản ghi theo PRF cũ rồi tạo record mới với PRF và tham số hiện hành, hoặc yêu cầu reset nếu không thể xác minh.

Việc PBKDF2 dùng HMAC-SHA1 trong hệ thống cũ **không đồng nghĩa mật khẩu plaintext có thể khôi phục bằng một phép giải mã**. Mức bảo vệ vẫn phụ thuộc số vòng, độ mạnh mật khẩu và những yếu tố khác. Song hệ thống nên có kế hoạch nâng cấp phù hợp với quy định và thư viện hiện hành.

## 11. Rủi ro vận hành và các lỗi salt thường gặp trong PBKDF2

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Không dùng salt** | Hash giống nhau khi mật khẩu và tham số trùng; thuận lợi cho bảng tính trước | Dùng salt ngẫu nhiên riêng |
| **Dùng một salt cố định toàn ứng dụng** | Một kết quả ứng viên có thể dùng lại với nhiều tài khoản cùng cấu hình | Sinh salt mới cho mỗi bản ghi |
| **Dùng username, email hoặc timestamp làm salt** | Dễ đoán và không đáp ứng yêu cầu salt ngẫu nhiên | Dùng CSPRNG, salt đủ dài |
| **Salt chỉ vài byte** | Dễ trùng, thuận lợi cho tiền tính toán với tập salt nhỏ | Tăng độ dài theo khuyến nghị, ví dụ 16 byte |
| **Salt ngẫu nhiên nhưng số vòng quá thấp** | Vẫn rẻ khi thử từng mật khẩu yếu trên bản dump | Hiệu chỉnh `c`, rà soát định kỳ, cân nhắc KDF memory-hard |
| **Dùng salt mới trong mỗi lần đăng nhập** | Không tái tạo được `DK` đã lưu | Đọc salt từ bản ghi khi verify |
| **Đổi mật khẩu nhưng giữ nguyên salt cũ** | Không tận dụng việc tách biệt bản ghi mới, dễ tạo liên hệ không cần thiết | Sinh salt mới cùng record mới |
| **Chỉ lưu DK, quên salt/PRF/iterations** | Không thể xác minh/di chuyển chính xác bản ghi | Lưu đầy đủ metadata hoặc chuỗi hash chuẩn |
| **Tưởng Base64 che giấu salt/DK** | Đánh giá sai bảo mật dữ liệu lưu trữ | Hiểu Base64 chỉ là mã hóa biểu diễn, bảo vệ database bằng phân quyền |
| **Dùng `SHA256(password + salt)` thay PBKDF2** | Hàm băm nhanh khiến việc thử mật khẩu rất rẻ | Sử dụng API PBKDF2-HMAC hoặc KDF chuyên dụng khác |
| **Cho client tùy ý chọn `c`/`dkLen`** | Có thể gây quá tải CPU hoặc tài nguyên | Giới hạn và kiểm tra metadata, cấu hình chính sách phía server |
| **Ghi plaintext/hash vào log để debug** | Có thể làm lộ dữ liệu không cần tấn công KDF | Redact log/trace, bảo vệ luồng thu thập dữ liệu |

### PBKDF2 không có memory hardness như Argon2id

PBKDF2 chủ yếu khiến mỗi phép thử tốn thêm **công việc PRF**, nhưng không yêu cầu vùng nhớ lớn có thể cấu hình độc lập. Kẻ tấn công có thể khai thác tính song song của GPU/ASIC cho nhiều phép thử. Argon2id và scrypt bổ sung **chi phí RAM/băng thông** để làm việc thử quy mô lớn đắt hơn trong nhiều mô hình phần cứng. Chọn PBKDF2 khi có yêu cầu tương thích/tuân thủ có thể hợp lý, nhưng **không nên coi tăng iteration là tương đương tăng memory cost** của Argon2id.

Một PBKDF2 có salt tốt vẫn không ngăn được **credential stuffing** nếu mật khẩu plaintext bị lấy từ dịch vụ khác. Nó cũng không ngăn phishing, mã độc, token phiên bị đánh cắp hay việc người dùng đặt mật khẩu phổ biến. Cần giới hạn đăng nhập, phát hiện lạm dụng, MFA/passkey, bảo vệ phiên, mật khẩu duy nhất và quản lý khôi phục tài khoản.

## 12. Tình huống thực hành: một salt chung và kế hoạch sửa lỗi

**Bối cảnh:** một dịch vụ có 50.000 người dùng. Từ bản phát hành đầu tiên, code đặt:

```python
APPLICATION_SALT = b"same-salt-for-every-user"  # Ví dụ SAI.
```

Mọi tài khoản đều dùng `PBKDF2-HMAC-SHA256(password, APPLICATION_SALT, 100_000, 32)`. Các bản ghi không lưu salt riêng. Đội bảo mật phát hiện vấn đề và dự kiến đổi thành 600.000 vòng, salt ngẫu nhiên 16 byte cho mỗi người.

**Câu hỏi 1 — Vì sao salt chung có vấn đề?** Nếu các tài khoản dùng cùng PRF, iteration và salt, mỗi ứng viên chỉ cần chạy PBKDF2 một lần để kiểm tra nhiều bản ghi. Các mật khẩu giống nhau cũng có đầu ra giống nhau; hệ thống chưa cô lập công sức dò đoán theo từng tài khoản.

**Câu hỏi 2 — Đổi ngay cấu hình salt chung thành salt ngẫu nhiên mà không cập nhật dữ liệu có được không?** Không. Server sẽ không tái tạo được các `DK` cũ khi dùng salt khác. Cần giữ bộ xác minh bản ghi legacy trong giai đoạn chuyển tiếp hoặc yêu cầu đặt lại mật khẩu theo kế hoạch.

**Câu hỏi 3 — Có thể tự sinh salt mới từ DK cũ rồi coi như đã sửa không?** Không. `PBKDF2(DK_cu, salt_moi, ...)` không tương đương `PBKDF2(password, salt_moi, ...)`. Để tạo record mới đúng nghĩa phải có mật khẩu gốc từ lần xác minh hợp lệ hoặc do người dùng đặt lại.

**Câu hỏi 4 — Nếu database hash cũ đã bị đánh cắp thì việc đổi salt có đủ không?** Không. Kẻ tấn công vẫn có bản dump cũ cùng salt chung và tham số cũ; họ có thể tiếp tục thử ứng viên ngoại tuyến. Cần đánh giá reset mật khẩu, thu hồi phiên, thông báo người dùng và thay mật khẩu đã tái sử dụng theo mức độ sự cố.

### Kế hoạch khắc phục

1. **Phân loại các bản ghi legacy:** xác định thuật toán, số vòng lặp, salt chung và phiên bản định dạng; không suy đoán từ username hoặc bảng hash.
2. **Ngừng tạo hash mới bằng salt chung:** mọi tài khoản mới và mật khẩu đặt lại dùng salt ngẫu nhiên riêng, PRF/iteration theo chính sách đã được đo.
3. **Xác minh bản ghi cũ bằng đúng tham số cũ** khi còn được cho phép, sau đó tạo record mới từ mật khẩu hợp lệ với salt mới và số vòng hiện hành.
4. **Xử lý tài khoản không hoạt động** bằng quy trình reset an toàn trước khi loại bỏ hoàn toàn cơ chế legacy.
5. **Theo dõi tiến độ:** tỉ lệ record đã chuyển, đăng nhập thất bại, độ trễ, CPU, tài nguyên hàng đợi và dấu hiệu lạm dụng.
6. **Chuẩn bị ứng phó sự cố:** nếu bản dump cũ đã bị lộ, việc di chuyển record hiện tại không thu hồi được dữ liệu đã đánh cắp.

Kế hoạch này cho thấy sửa **salt sai** là một **bài toán vòng đời dữ liệu**, không chỉ thay một hằng số trong source code.

## 13. Checklist và câu hỏi tự kiểm tra

### Checklist triển khai PBKDF2 với salt

- [ ] Mỗi password record có **salt riêng**, ngẫu nhiên từ CSPRNG, đủ dài theo khuyến nghị của thư viện/chính sách?
- [ ] Salt được truyền vào **tham số salt của API PBKDF2**, không dùng cách ghép hoặc băm tùy ý?
- [ ] Lưu PRF, số vòng lặp, `dkLen`, salt và kết quả dẫn xuất, có định dạng rõ để xác minh về sau?
- [ ] Xác minh dùng **salt và tham số đã lưu**, không lấy salt mới hoặc tự thay iteration bằng cấu hình hiện tại?
- [ ] So sánh giá trị dẫn xuất bằng API an toàn như `compare_digest()`, đồng thời kiểm soát enumeration và lỗi dữ liệu?
- [ ] Iteration được chọn theo khuyến nghị cập nhật và benchmark trên tải thực, có trần KDF đồng thời để tránh DoS?
- [ ] Khi đổi mật khẩu hoặc rehash, tạo bản ghi mới với salt mới và tham số mới, cập nhật có điều kiện?
- [ ] Không ghi mật khẩu plaintext vào DB/log, có TLS, bảo vệ reset/phiên và hỗ trợ MFA/passkey?
- [ ] Có kế hoạch chuyển từ các bản ghi PBKDF2 cũ hoặc KDF khác sang chính sách phù hợp mà không mất khả năng xác minh?
- [ ] Hiểu rằng salt không làm tăng entropy mật khẩu và không thay thế mật khẩu khó đoán, duy nhất?

### Câu hỏi tự kiểm tra

1. Trong `PBKDF2(P,S,c,dkLen)`, salt được sử dụng thế nào ở lượt PRF đầu tiên? Vì sao không nên tự thay bằng `SHA256(P + S)`?
2. Hai người dùng có cùng mật khẩu nhưng salt khác nhau sẽ có kết quả dẫn xuất giống nhau không? Vì sao?
3. Vì sao **salt công khai** vẫn có ích khi database hash bị lộ?
4. Nếu salt dài 128 bit, mật khẩu sáu chữ số có tăng thêm 128 bit entropy bí mật không?
5. Khi verify một tài khoản, phải sử dụng salt vừa sinh hay salt đã lưu? Khi đổi mật khẩu, nên dùng salt nào?
6. Một ứng dụng chỉ tăng `c` từ 1.000 lên 600.000 nhưng vẫn dùng salt chung đã giải quyết vấn đề salt chưa? Vì sao?
7. Tại sao đổi PRF từ HMAC-SHA1 sang HMAC-SHA256 hoặc tăng iteration không thể áp dụng cho bản ghi cũ chỉ bằng sửa metadata?
8. Vì sao PBKDF2 với số vòng lớn không có đặc tính memory-hard giống Argon2id/scrypt?
9. Nếu bản dump PBKDF2 cũ đã lộ, việc rehash toàn bộ tài khoản hiện tại có xóa được nguy cơ từ bản dump đó không?

**Ghi nhớ:** salt trong PBKDF2 là **đầu vào ngẫu nhiên, công khai và riêng cho từng password record**, được dùng ở phép PRF đầu tiên và phải được lưu để xác minh đúng về sau. Salt ngăn chia sẻ một kết quả thử đoán giữa các bản ghi và hạn chế bảng tính trước, nhưng **không tăng entropy mật khẩu** và không thay thế iteration/PRF phù hợp. Một hệ thống an toàn cần **salt riêng + PBKDF2 được cấu hình và nâng cấp đúng + mật khẩu khó đoán, duy nhất + bảo vệ luồng đăng nhập**, hoặc cân nhắc Argon2id khi cần tính memory-hard và môi trường cho phép.
