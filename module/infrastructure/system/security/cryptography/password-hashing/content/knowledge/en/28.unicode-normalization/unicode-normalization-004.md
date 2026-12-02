# Encoding UTF-8

**Encoding UTF-8** là bước biến một chuỗi ký tự Unicode thành **dãy byte cụ thể** trước khi đưa vào password hashing hoặc một cơ chế xác minh dựa trên byte. Trong hầu hết API password KDF, thứ thực sự được xử lý ở cấp mật mã là **byte**, không phải hình ảnh chữ người dùng nhìn thấy trên màn hình. Hai chuỗi hiển thị trông giống nhau có thể tạo **hai dãy byte khác nhau**, dẫn đến password hash khác nhau và đăng nhập thất bại nếu hệ thống không có một chính sách xử lý Unicode nhất quán.

Bài thuộc chương **Unicode và chuẩn hóa** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu rộng hơn là lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa có thể giải mã; lựa chọn **Argon2id, bcrypt, scrypt, PBKDF2**, dùng salt riêng, điều chỉnh chi phí, nâng cấp hash và bảo vệ đăng nhập. Trọng tâm ở đây là **UTF-8 trong đường đi từ mật khẩu dạng văn bản tới byte của KDF**, cách phối hợp nó với chuẩn hóa Unicode và những hậu quả của việc thay đổi encoding trong vòng đời tài khoản.

> **Nguyên tắc cốt lõi:** hãy định nghĩa và kiểm thử một pipeline nhất quán cho **đăng ký → đăng nhập → đổi mật khẩu → đặt lại mật khẩu → rehash**. Nếu chính sách dùng chuẩn hóa Unicode, hãy thực hiện **trước** khi mã hóa UTF-8; sau đó dùng chính những byte đó cho password KDF. Không tự ý `trim()`, lowercase/casefold, bỏ dấu, thay ký tự lạ bằng `?` hoặc cắt dữ liệu theo số byte mà người dùng không biết.

## 1. Chuỗi Unicode và byte của password KDF là hai tầng khác nhau

Người dùng nghĩ về mật khẩu như một chuỗi ký tự:

```text
Mật khẩu hiển thị:   "café🔒"

Ứng dụng nhận text:  Unicode string
       |
       v
Chính sách text:     có/không chuẩn hóa NFC theo version đã công bố
       |
       v
Encoding:            UTF-8
       |
       v
Dãy byte:            đầu vào mật mã, không còn là "ký tự"
       |
       v
Password KDF:        Argon2id / bcrypt / scrypt / PBKDF2
                     + salt riêng + cost trong password record
       |
       v
Encoded hash:        thuật toán, phiên bản, tham số, salt, tag
```

Mô hình tổng quát cho bản ghi mới:

\[
P_{\mathrm{bytes}} = \mathrm{UTF8}(\mathrm{Normalize}_{policy}(P))
\]

\[
H = \mathrm{PasswordKDF}(P_{\mathrm{bytes}},S,C)
\]

Trong đó `P` là chuỗi mật khẩu do người dùng nhập; `S` là **salt ngẫu nhiên riêng** từ CSPRNG; `C` chứa thuật toán, phiên bản và chi phí. `Normalize_policy` có thể là **NFC** theo quyết định thiết kế hoặc là **không chuẩn hóa** đối với hệ thống cần giữ nguyên code point; đó **không phải một quy tắc có thể đổi tùy lúc**.

Khi verify, ứng dụng phải thực hiện **đúng chính sách text/encoding tương ứng với record đã lưu**, rồi để verifier dùng **salt và cost của record đó**. Không có bước giải mã hash để lấy mật khẩu gốc.

**Ranh giới quan trọng:** UTF-8 chỉ là **mã hóa ký tự**, không phải thuật toán bảo mật, không phải salt, không tăng entropy và không mã hóa bí mật theo nghĩa encryption. Cùng mật khẩu yếu dù được biểu diễn bằng UTF-8 đúng vẫn yếu trước việc đoán bằng từ điển.

## 2. Unicode code point, grapheme và byte UTF-8

Để xử lý mật khẩu đúng, cần phân biệt ba khái niệm:

- **Code point:** giá trị Unicode như `U+0041` (chữ `A`), `U+00E9` (chữ `é`), hoặc `U+1F512` (biểu tượng khóa). Một code point thường được viết dưới dạng `U+XXXX`.
- **Grapheme cluster:** một đơn vị ký tự người dùng cảm nhận được; có thể gồm **nhiều code point** (ví dụ chữ `e` cộng dấu sắc kết hợp, hoặc emoji có nhiều thành phần).
- **Byte:** đơn vị mà thư viện hash và nhiều API xử lý. UTF-8 mã hóa một Unicode scalar value thành **1–4 byte**; nhiều code point và nhiều byte có thể thuộc cùng một grapheme.

| Chuỗi minh họa | Code point | Byte UTF-8 (hex) | Số byte |
| --- | --- | --- | ---: |
| `A` | `U+0041` | `41` | 1 |
| `é` (dạng dựng sẵn) | `U+00E9` | `C3 A9` | 2 |
| `e◌́` (e + dấu sắc kết hợp) | `U+0065 U+0301` | `65 CC 81` | 3 |
| `đ` | `U+0111` | `C4 91` | 2 |
| `ắ` | `U+1EAF` | `E1 BA AF` | 3 |
| `😀` | `U+1F600` | `F0 9F 98 80` | 4 |

Dòng `e◌́` là cách trình bày trực quan hai thành phần; trong code, chuỗi là `"e\u0301"`. Trong một số font, hai dạng `é` và `e + ◌́` trông gần như giống hệt nhau dù số code point và byte khác nhau.

### Đếm độ dài không phải một phép tính duy nhất

```python
composed = "\u00e9"      # é: 1 code point, 2 byte UTF-8
decomposed = "e\u0301"   # e + combining acute: 2 code point, 3 byte

assert len(composed) == 1
assert len(decomposed) == 2
assert len(composed.encode("utf-8")) == 2
assert len(decomposed.encode("utf-8")) == 3
```

Trong Python, `len(str)` thường đếm **code point**, không phải số byte hay số grapheme người dùng thấy. Trong JavaScript, `string.length` đếm **UTF-16 code units**; emoji nằm ngoài Basic Multilingual Plane thường có độ dài 2 code units. Vì thế, những giới hạn như “72 ký tự” và “72 byte” **không tương đương**, và số “ký tự” mà UI hiển thị cũng cần định nghĩa rõ.

## 3. UTF-8 mã hóa Unicode như thế nào?

UTF-8 là dạng encoding **độ dài biến thiên**: ký tự ASCII cơ bản dùng 1 byte; các Unicode scalar value khác có thể dùng 2, 3 hoặc 4 byte. UTF-8 hợp lệ không dùng các chuỗi byte dài hơn mức cần thiết để biểu diễn cùng một scalar value (*overlong encoding*).

| Khoảng scalar value | Kích thước UTF-8 |
| --- | --- |
| `U+0000–U+007F` | 1 byte |
| `U+0080–U+07FF` | 2 byte |
| `U+0800–U+FFFF` (trừ surrogate) | 3 byte |
| `U+10000–U+10FFFF` | 4 byte |

**Các surrogate `U+D800–U+DFFF` không phải Unicode scalar value hợp lệ** để mã hóa trực tiếp bằng UTF-8 chuẩn. Không phải mọi đối tượng “string” trong mọi runtime đều luôn là chuỗi scalar value hợp lệ: một số ngôn ngữ có thể chứa **unpaired surrogate**, cần xử lý nhất quán khi nhận mật khẩu.

### UTF-8 không đồng nghĩa ASCII

Nếu ứng dụng chỉ thử với `password123`, lỗi encoding dễ không xuất hiện vì toàn bộ ký tự ASCII có mã byte trùng với ASCII. Khi người dùng nhập `MậtKhẩu🔒`, việc dùng nhầm Latin-1/Windows code page hoặc UTF-16 sẽ tạo dãy byte khác hoặc lỗi chuyển đổi.

Đối với password KDF, không nên dựa vào **default charset của hệ điều hành**. Hãy chỉ định rõ `UTF-8`, cùng chính sách chuẩn hóa và xử lý lỗi, ở mọi luồng tạo và xác minh mật khẩu.

### UTF-8 là encoding, không phải Unicode normalization

Hai việc khác nhau:

1. **Normalization** có thể biến một chuỗi Unicode thành một biểu diễn Unicode khác theo các quy tắc tương đương nhất định.
2. **Encoding UTF-8** biến chuỗi Unicode sau bước đó thành một dãy byte.

Đổi thứ tự hoặc bỏ bước thứ nhất sẽ ảnh hưởng hash nếu hệ thống đã thiết kế dựa trên chuẩn hóa.

## 4. NFC và NFD: hai chuỗi nhìn giống nhưng byte khác nhau

Unicode cho phép cùng một chuỗi hiển thị có những biểu diễn code point **tương đương chuẩn tắc** (*canonical equivalence*). Ví dụ:

```text
Dạng A:  café
         c a f U+00E9         (é dựng sẵn)

Dạng B:  cafe\u0301
         c a f e U+0301       (e + dấu sắc kết hợp)

Hai dạng có thể hiển thị như nhau nhưng UTF-8 khác:
  A -> 63 61 66 C3 A9
  B -> 63 61 66 65 CC 81
```

Nếu hệ thống không chuẩn hóa, đây là **hai chuỗi mật khẩu khác nhau** ở tầng byte. Nếu chính sách chuẩn hóa NFC **trước khi encoding**, cả hai có thể chuyển về cùng dạng và cho byte UTF-8 giống nhau.

```python
import unicodedata

a = "caf\u00e9"     # "café" với é dựng sẵn
b = "cafe\u0301"    # "cafe" + combining acute

assert a != b
assert a.encode("utf-8") != b.encode("utf-8")

assert unicodedata.normalize("NFC", a) == \
       unicodedata.normalize("NFC", b)
assert unicodedata.normalize("NFC", a).encode("utf-8") == \
       unicodedata.normalize("NFC", b).encode("utf-8")
```

| Dạng | Ý nghĩa | Ví dụ khi áp vào password |
| --- | --- | --- |
| **NFC** | Phân rã chuẩn tắc rồi kết hợp lại khi có thể | Có thể thống nhất `é` dựng sẵn và `e + dấu sắc` |
| **NFD** | Phân rã chuẩn tắc thành code point cơ sở và dấu kết hợp | Có thể tạo thêm byte dấu kết hợp |
| **Không normalize** | Bảo toàn code point đầu vào | Hai dạng tương đương chuẩn tắc vẫn có thể là hai password khác nhau |

**Không có yêu cầu tuyệt đối rằng mọi hệ thống legacy phải lập tức chuyển sang NFC.** Việc chọn và **giữ ổn định** policy quan trọng hơn một lần sửa code “cho nhất quán” nhưng khiến người dùng cũ không thể đăng nhập. Nếu hệ thống mới chọn NFC, phải áp dụng cùng một quy trình khi đăng ký, xác minh, reset và rehash.

## 5. NFKC và NFKD: tương đương tương thích không giống tương đương chuẩn tắc

NFKC/NFKD áp dụng cả **compatibility normalization**, có thể hợp nhất những ký tự **được Unicode định nghĩa là tương đương về mặt tương thích** nhưng vốn có hình dạng hoặc cách dùng khác. Ví dụ:

```python
import unicodedata

assert unicodedata.normalize("NFKC", "\u2460") == "1"  # ① -> 1
assert unicodedata.normalize("NFKC", "\uff21") == "A"  # Ａ -> A
assert unicodedata.normalize("NFC", "\u2460") == "\u2460"
assert unicodedata.normalize("NFC", "\uff21") == "\uff21"
```

Với mật khẩu, điều này có thể làm **những chuỗi người dùng xem là khác nhau trở thành cùng đầu vào KDF**. Một policy NFKC có thể hợp lý ở một sản phẩm sau khi đánh giá trải nghiệm/tương thích, nhưng **không nên áp dụng chỉ vì “Unicode cần normalize càng nhiều càng tốt”**.

**Không dùng NFC/NFKC như cách chống mọi ký tự giả mạo:** các ký tự tương tự nhau giữa bảng chữ khác nhau (*confusables/homoglyphs*) không nhất thiết có cùng biểu diễn sau normalization. Chống giả mạo **identifier** như username/domain có mô hình khác với xử lý **password**, nơi việc tự ý biến đổi chuỗi bí mật có thể làm giảm không gian các chuỗi được phân biệt.

### Không đồng nhất normalization với casefold

```text
NFC("Password")   -> "Password"
lower("Password") -> "password"

Hai thao tác khác mục đích.
```

**Không tự lowercase hoặc casefold mật khẩu**, không bỏ dấu tiếng Việt, không chuyển mọi chữ rộng thành ASCII, trừ khi đó là một chính sách chủ đích, được mô tả và triển khai nhất quán từ đầu. Với password thông thường, phân biệt chữ hoa/chữ thường là một phần của bí mật người dùng đã chọn.

## 6. Định nghĩa pipeline encoding nhất quán cho toàn vòng đời

Một cách thiết kế là đặt policy rõ ràng cho từng password record:

```text
Password input (Unicode string)
    |
    +--> validate hình thức/giới hạn an toàn (không sửa âm thầm)
    |
    +--> normalization theo policy, ví dụ NFC (nếu được chọn)
    |
    +--> UTF-8 encode nghiêm ngặt
    |
    +--> validate byte length / loại KDF đã chọn
    |
    +--> Password KDF với salt và cost
    |
    +--> record chứa scheme + params + salt + hash + encoding profile
```

Ví dụ tên profile nội bộ có thể là `unicode-nfc-utf8-v1` hoặc `unicode-raw-utf8-v1`. Tên này là **metadata không bí mật** trong password/credential record; nó chỉ cho verifier biết **cần xử lý mật khẩu ứng viên như thế nào** để tái tạo đúng đầu vào byte của hash lịch sử.

| Giai đoạn | Cần nhất quán ở đâu? | Sai lầm điển hình |
| --- | --- | --- |
| **Đăng ký** | Chọn policy text, encode UTF-8 rồi hash | Browser và backend xử lý khác nhau mà không kiểm tra |
| **Đăng nhập** | Dùng **profile của record đã lưu** | Áp ngay policy mới vào hash cũ |
| **Đổi mật khẩu** | Với mật khẩu mới, dùng profile hiện hành và salt mới | So byte password với hash cũ hoặc giữ salt cũ |
| **Đặt lại mật khẩu** | Reset token riêng; password mới được chuẩn hóa/encode theo policy mới | Lấy reset token làm salt/password hoặc lưu plaintext |
| **Rehash sau verify** | Verify bằng profile **cũ**, rồi tạo hash bằng profile **mới** từ ứng viên đã xác minh | Băm tiếp chuỗi hash cũ để “nâng cấp” |
| **Mobile/Web/CLI/API** | Tất cả cùng tuân thủ profile server đã chọn | Dùng charset mặc định theo nền tảng |

**Đừng tự sửa mật khẩu ở frontend và hy vọng backend luôn giống như vậy.** Nên xử lý/chốt chính sách tại **điểm xác minh tin cậy phía server**; frontend có thể hỗ trợ UX nhưng không phải nguồn quyết định dữ liệu mật mã.

## 7. Những phép biến đổi không nên làm âm thầm với password

Một vài dòng code có vẻ “thân thiện” thực ra làm thay đổi bí mật người dùng:

```python
# ANTI-PATTERN nếu không có chính sách minh bạch và tương thích.
candidate = candidate.strip()                # Xóa khoảng trắng đầu/cuối
candidate = candidate.lower()                # Không phân biệt hoa/thường
candidate = candidate.replace("đ", "d")       # Mất dấu/ký tự riêng
candidate = candidate.encode("ascii", "ignore")  # Mất toàn bộ ký tự non-ASCII
```

Những biến đổi này có thể khiến:

- Một mật khẩu có **dấu cách đầu/cuối** bị coi là bằng mật khẩu đã bỏ dấu cách.
- Hai chuỗi có hoa/thường hoặc dấu tiếng Việt khác nhau **bị gộp làm một**.
- Người dùng nhập đúng chuỗi họ đã lưu nhưng server **không còn dùng cùng byte** để verify.
- Ứng dụng vô tình **giảm số chuỗi bí mật có thể phân biệt**, dù không phải lúc nào cũng đủ để kết luận một mức giảm entropy cụ thể.

**Không tự từ chối toàn bộ ký tự tiếng Việt hoặc emoji** chỉ vì muốn khớp ví dụ ASCII. Đa số password manager và hệ thống hiện đại có thể làm việc với Unicode/UTF-8; vấn đề nằm ở việc cần encoding, policy và kiểm thử đúng.

### Ký tự vô hình và whitespace

Unicode có khoảng trắng không ngắt dòng, dấu kết hợp, dấu điều khiển định dạng và ký tự zero-width. Có những trường hợp người dùng sao chép mật khẩu từ tài liệu sẽ gặp ký tự mà mắt thường khó nhận biết. Giao diện có thể cung cấp **nút hiện mật khẩu**, thông tin về caps lock, hỗ trợ password manager và hướng dẫn nhập lại, nhưng không nên **âm thầm lọc hoặc chuyển đổi** một phần chuỗi chỉ ở bước login.

Nếu policy thực sự **cấm một nhóm ký tự**, nên kiểm tra ở **lúc tạo mật khẩu mới**, giải thích rõ và có lộ trình cho tài khoản cũ. Chính sách cấm ký tự không đồng nghĩa normalization; cần tránh hạn chế mật khẩu vô cớ gây giảm usability và khuyến khích reuse.

## 8. Giới hạn mật khẩu phải tính theo byte khi API mật mã yêu cầu

Một chuỗi có thể dài 20 ký tự nhìn thấy nhưng dùng nhiều hơn 20 byte UTF-8. Đối với bcrypt, giới hạn truyền thống **72 byte đầu vào** là ví dụ nổi bật.

| Mật khẩu (ví dụ) | Số code point | Số byte UTF-8 | Ý nghĩa |
| --- | ---: | ---: | --- |
| `"a" * 72` | 72 | 72 | Vừa chạm mốc 72 byte |
| `"é" * 36` | 36 | 72 | 36 code point có thể dùng hết 72 byte |
| `"😀" * 18` | 18 | 72 | 18 emoji mỗi emoji 4 byte |
| `"😀" * 19` | 19 | 76 | Có thể vượt giới hạn bcrypt 72 byte |
| `"e\u0301" * 24` không NFC | 48 | 72 | 24 grapheme, 48 code point và 72 byte |
| `NFC("e\u0301" * 24)` | 24 | 48 | Sau NFC, độ dài byte giảm |

**Điểm rất quan trọng:** thư viện bcrypt/phiên bản khác nhau có thể **âm thầm bỏ qua byte sau mốc 72** ở dữ liệu legacy, hoặc **báo lỗi** khi đầu vào quá dài. “72 ký tự” là diễn giải sai; một số mật khẩu Unicode vượt 72 **byte** dù có ít ký tự mà người dùng nhìn thấy.

### Đo độ dài đúng

```python
import unicodedata

def encoded_length(password: str) -> int:
    normalized = unicodedata.normalize("NFC", password)
    return len(normalized.encode("utf-8", "strict"))

assert encoded_length("a" * 72) == 72
assert encoded_length("é" * 36) == 72
assert encoded_length("😀" * 18) == 72
assert encoded_length("😀" * 19) == 76
assert encoded_length("e\u0301" * 24) == 48
```

Giới hạn này là đặc thù của bcrypt theo cách nhiều thư viện xử lý input, **không phải giới hạn Unicode phổ quát** và không phải lý do đặt mức tối đa 72 byte cho mọi Argon2id/PBKDF2/scrypt. Tuy vậy, ngay cả KDF không có giới hạn 72 byte cũng cần trần input hợp lý để tránh CPU/RAM DoS và khối lượng request không kiểm soát.

## 9. Bcrypt và Unicode: cắt 72 byte là lỗi tương thích nghiêm trọng

Giả sử một hệ thống cũ dùng bcrypt với hành vi cắt ngầm ở 72 byte. Hai mật khẩu có cùng **72 byte đầu**, khác phần sau, có thể được verifier legacy coi là tương đương. Nếu hệ thống mới đổi thư viện, bắt đầu **từ chối mật khẩu dài** hoặc đổi normalization, người dùng có thể không đăng nhập được.

**Không nên sửa dữ liệu cũ bằng cách tự cắt password ứng viên đến 72 byte trong toàn hệ thống.** Việc tự cắt có thể:

1. Làm mất khả năng phân biệt chuỗi ngay trong chính sách mới.
2. Cắt giữa một ký tự UTF-8 đa byte, tạo byte không phải UTF-8 hợp lệ nếu tiếp tục xử lý text.
3. Thay đổi hành vi xác minh lịch sử nếu trước đây có thêm preprocessing.
4. Che giấu một rủi ro legacy mà hệ thống nên xử lý có kế hoạch.

### Hướng xử lý migration bcrypt cũ

- **Xác định hành vi lịch sử** của thư viện và thứ tự các bước chuẩn hóa/encoding/cắt byte.
- Xác minh bản ghi cũ bằng **đúng verifier tương thích** của profile cũ, trong ranh giới kiểm soát. Không gửi lại mật khẩu plaintext qua log.
- Nếu một password legacy dài được **chấp nhận chỉ dựa trên 72 byte đầu**, chưa thể khẳng định các byte phía sau đã từng được xác minh. Không nên âm thầm dùng toàn bộ ứng viên dài làm mật khẩu Argon2id mới rồi mặc định đó là cùng một bí mật đã được kiểm chứng.
- Với trường hợp nhập dài mà legacy đã cắt ngầm, cân nhắc **bước đặt mật khẩu mới qua quy trình an toàn** để thiết lập một bí mật hoàn chỉnh, không tạo “assurance” sai.
- Với bản ghi legacy không gặp giới hạn/cắt mơ hồ, có thể **rehash sau verify thành công** sang Argon2id hoặc policy phù hợp, sinh salt mới và cập nhật có điều kiện để tránh ghi đè reset đồng thời.

Một số thiết kế dùng tiền xử lý như HMAC/hash trước bcrypt để tránh giới hạn byte, nhưng phải dùng sơ đồ được đánh giá kỹ về domain separation, salt/secret và tương thích. **Đừng tự thêm `SHA256(password)` hoặc `SHA256(UTF8(password))` trước bcrypt** như một cách sửa nhanh: nó tạo sơ đồ xác minh mới, có thể có rủi ro nhận dạng/encoding và làm dữ liệu cũ không tương thích.

## 10. Thực hành Python: quan sát UTF-8 một cách chính xác

Ví dụ dùng thư viện chuẩn Python để **kiểm tra byte đầu vào**, không ghi mật khẩu thật vào log:

```python
import unicodedata

examples = {
    "ascii": "A",
    "precomposed": "\u00e9",
    "decomposed": "e\u0301",
    "vietnamese": "đ",
    "emoji": "\U0001f600",
}

for label, value in examples.items():
    raw_bytes = value.encode("utf-8", "strict")
    nfc_bytes = unicodedata.normalize("NFC", value).encode("utf-8")
    # CHỈ chạy với chuỗi ví dụ công khai; KHÔNG in bytes mật khẩu thật.
    print(label, raw_bytes.hex(), nfc_bytes.hex())

assert examples["ascii"].encode("utf-8").hex() == "41"
assert examples["precomposed"].encode("utf-8").hex() == "c3a9"
assert examples["decomposed"].encode("utf-8").hex() == "65cc81"
assert examples["vietnamese"].encode("utf-8").hex() == "c491"
assert examples["emoji"].encode("utf-8").hex() == "f09f9880"
```

### Vì sao mã ví dụ in hex?

Hex hiển thị chính xác **giá trị byte**; bản thân UTF-8 không phải “dạng có dấu” của một mật khẩu. Việc so các dãy byte giúp kiểm thử một bug encoding. Nhưng khi debug production, **không in bytes, hex, base64 hoặc digest nhanh của password thật**. Ngay cả dữ liệu “chỉ để debug” cũng có thể bị lưu trong tập trung log nhiều tháng.

### Lưu ý về `str.encode`

`encode("utf-8", "strict")` chuyển đổi từ Python `str` sang bytes và báo lỗi khi gặp trạng thái Unicode không hợp lệ cho UTF-8 chuẩn, ví dụ một surrogate đứng lẻ. Không dùng `errors="ignore"` hoặc `errors="replace"` cho password: chúng có thể **xóa hoặc thay thế** dữ liệu người dùng mà không nhận ra.

## 11. Ví dụ hoàn chỉnh với Argon2id: chuẩn hóa rồi encode UTF-8

Thư viện `argon2-cffi` có API cấp thấp nhận **bytes**, hữu ích để thấy rõ ranh giới encoding. Ví dụ sau dùng định dạng encoded hash do thư viện tạo, có salt/chi phí đi kèm:

```python
import secrets
import unicodedata

from argon2.low_level import Type, hash_secret, verify_secret
from argon2.exceptions import InvalidHashError, VerificationError

ENCODING_PROFILE = "unicode-nfc-utf8-v1"
MAX_PASSWORD_BYTES = 1024  # Giới hạn minh họa, cần chọn theo sản phẩm.


def password_to_bytes(password: str) -> bytes:
    if not isinstance(password, str):
        raise TypeError("Expected a Unicode string")

    canonical = unicodedata.normalize("NFC", password)
    secret = canonical.encode("utf-8", "strict")
    if not (1 <= len(secret) <= MAX_PASSWORD_BYTES):
        raise ValueError("Password input size is invalid")
    return secret


def make_argon2id_record(password: str) -> dict:
    secret = password_to_bytes(password)
    encoded_hash = hash_secret(
        secret=secret,
        salt=secrets.token_bytes(16),  # Salt CSPRNG riêng.
        time_cost=3,
        memory_cost=65536,           # KiB = 64 MiB.
        parallelism=1,
        hash_len=32,
        type=Type.ID,
    )
    return {
        "encoding_profile": ENCODING_PROFILE,
        "encoded_hash": encoded_hash,  # bytes PHC; DB có thể lưu dạng text.
    }


def verify_argon2id_record(candidate: str, record: dict) -> bool:
    if record.get("encoding_profile") != ENCODING_PROFILE:
        # Profile khác cần đúng verifier/flow migration tương ứng.
        return False
    try:
        secret = password_to_bytes(candidate)
        return verify_secret(record["encoded_hash"], secret, Type.ID)
    except (ValueError, UnicodeError, InvalidHashError, VerificationError):
        return False


record = make_argon2id_record("caf\u00e9")
assert verify_argon2id_record("cafe\u0301", record)
assert not verify_argon2id_record("cafe", record)
```

**Phân tích:**

1. `password_to_bytes()` là **một điểm chung** cho cả tạo hash và verify, với policy `NFC → UTF-8` rõ ràng.
2. Salt được sinh mới từ `secrets.token_bytes(16)` cho từng bản ghi. Khi verify, `verify_secret()` sử dụng **salt/chi phí được mã hóa trong PHC record**; không tự gọi hàm tạo hash mới để so chuỗi.
3. Hai chuỗi `caf\u00e9` và `cafe\u0301` chỉ khớp vì **policy NFC được lựa chọn có chủ đích**. Nếu record cũ không dùng NFC, không thể áp mặc định cùng hành vi.
4. `memory_cost=65536`, `time_cost=3` và `parallelism=1` là giá trị **minh họa**, không phải cấu hình production thích hợp cho mọi máy. Cần benchmark độ trễ, RAM, các phép verify đồng thời và khả năng DoS.
5. Trong triển khai thật, cần validate **kiểu/độ dài/thuật toán/phiên bản/chi phí** của record, giới hạn đồng thời, xử lý hạ tầng lỗi và cập nhật rehash an toàn. Không lấy `encoding_profile` do client tự khai để thay policy.
6. `record` trong ví dụ dùng bytes của encoded PHC; tùy DB/framework, có thể cần lưu/đọc chuỗi ASCII một cách **nhất quán** mà không biến đổi nội dung record.

**Khả năng xác minh đúng một mật khẩu không thay thế MFA, chống brute force, kiểm soát phiên hay khôi phục tài khoản.** Password KDF chỉ là một phần trong luồng xác thực.

## 12. Thực hành PBKDF2: byte UTF-8, salt và phép so sánh an toàn

Khi dùng API cấp thấp như `hashlib.pbkdf2_hmac()`, ứng dụng phải tự quản lý **profile, salt, PRF, iterations, độ dài** và so đầu ra bằng primitive phù hợp:

```python
import base64
import binascii
import hashlib
import hmac
import secrets
import unicodedata

SCHEME = "pbkdf2-hmac-sha256"
PROFILE = "unicode-nfc-utf8-v1"
ITERATIONS = 600_000          # Minh họa, cần benchmark/so chính sách.
SALT_LEN = 16
DK_LEN = 32


def pbkdf2_password_bytes(password: str) -> bytes:
    return unicodedata.normalize("NFC", password).encode("utf-8", "strict")


def create_record(password: str) -> dict:
    salt = secrets.token_bytes(SALT_LEN)
    digest = hashlib.pbkdf2_hmac(
        "sha256", pbkdf2_password_bytes(password),
        salt, ITERATIONS, dklen=DK_LEN
    )
    return {
        "scheme": SCHEME,
        "profile": PROFILE,
        "iterations": ITERATIONS,
        "salt": base64.b64encode(salt).decode("ascii"),
        "digest": base64.b64encode(digest).decode("ascii"),
    }


def verify_record(candidate: str, record: dict) -> bool:
    if record.get("scheme") != SCHEME or record.get("profile") != PROFILE:
        return False
    try:
        rounds = record["iterations"]
        if type(rounds) is not int or not (100_000 <= rounds <= 2_000_000):
            return False
        salt_text = record["salt"]
        digest_text = record["digest"]
        if not isinstance(salt_text, str) or not isinstance(digest_text, str):
            return False
        if len(salt_text) > 64 or len(digest_text) > 128:
            return False

        salt = base64.b64decode(salt_text, validate=True)
        expected = base64.b64decode(digest_text, validate=True)
        if len(salt) != SALT_LEN or len(expected) != DK_LEN:
            return False

        actual = hashlib.pbkdf2_hmac(
            "sha256", pbkdf2_password_bytes(candidate),
            salt, rounds, dklen=DK_LEN
        )
        return hmac.compare_digest(actual, expected)
    except (KeyError, TypeError, ValueError, UnicodeError, binascii.Error):
        return False


record = create_record("cafe\u0301")
assert verify_record("caf\u00e9", record)
assert not verify_record("café!", record)
```

**Điều cần nhớ:** PBKDF2 là KDF cho mật khẩu nhưng **không memory-hard** như Argon2id/scrypt. Dùng `hmac.compare_digest()` giảm rò rỉ thời gian theo nội dung byte so sánh; nó **không bảo đảm toàn bộ HTTP login constant-time**. Các cận `100_000–2_000_000` vòng chỉ là ví dụ validate record, **không tự động bao phủ mọi bản ghi legacy**. Khi dùng sản phẩm thật cần kiểm tra các lỗi decode Base64 của thư viện, input quá lớn và exception tương ứng; nên ưu tiên verifier framework nếu nó đã hỗ trợ profile an toàn.

## 13. Scrypt và bcrypt: cùng byte đầu vào, khác giới hạn/tham số

UTF-8 là bước xác định **byte mật khẩu** trước KDF, nhưng mỗi thuật toán có đặc tính khác nhau.

### Scrypt

```python
import hashlib
import hmac
import secrets
import unicodedata

def utf8_nfc(password: str) -> bytes:
    return unicodedata.normalize("NFC", password).encode("utf-8", "strict")

salt = secrets.token_bytes(16)
encoded = hashlib.scrypt(
    utf8_nfc("đúng-mật-khẩu"), salt=salt,
    n=2**14, r=8, p=1, dklen=32
)
candidate = hashlib.scrypt(
    utf8_nfc("đúng-mật-khẩu"), salt=salt,
    n=2**14, r=8, p=1, dklen=32
)
assert hmac.compare_digest(encoded, candidate)
```

`n,r,p` và `dklen` phải được lưu cùng salt/derived key và **tái sử dụng khi verify**; các giá trị trong ví dụ không phải chuẩn cấu hình production. Hạn chế tài nguyên và validate tham số trước phép tính.

### Bcrypt

```python
import bcrypt
import unicodedata

def bcrypt_input(password: str) -> bytes:
    data = unicodedata.normalize("NFC", password).encode("utf-8")
    if len(data) > 72:
        raise ValueError("Password exceeds bcrypt 72-byte policy")
    return data

record = bcrypt.hashpw(bcrypt_input("Mật khẩu mẫu"), bcrypt.gensalt())
assert bcrypt.checkpw(bcrypt_input("Mật khẩu mẫu"), record)
```

Đây là ví dụ cho **bản ghi mới theo policy có giới hạn byte rõ**, không được dùng để từ chối tùy tiện mọi login của tài khoản bcrypt legacy cắt ngầm. Salt/cost của bcrypt nằm trong encoded record; `checkpw()` là API xác minh thích hợp, không tạo hash mới với salt khác rồi so chuỗi.

**Lựa chọn thuật toán:** Argon2id thường là lựa chọn phù hợp cho password hashing mới khi nền tảng hỗ trợ và policy cho phép; scrypt, bcrypt hoặc PBKDF2 có thể phù hợp với tương thích/tuân thủ. Không chọn giữa chúng dựa trên việc “có hỗ trợ tiếng Việt không” — chúng xử lý **byte**, và vấn đề tiếng Việt nằm ở pipeline Unicode/UTF-8 của ứng dụng.

## 14. Biên HTTP, JSON, trình duyệt, mobile và backend

Trong web app, password có thể đi qua nhiều lớp **trước khi vào KDF**:

```text
HTML password input / mobile UI
    |
    v
JavaScript / native app request
    |
    v
JSON serializer / HTTP body (thường UTF-8)
    |
    v
Gateway / framework JSON parser
    |
    v
Server Unicode string
    |
    v
Central password normalization/UTF-8 encoding policy
    |
    v
Password KDF verifier
```

### JSON escapes không phải byte password

Một JSON request có thể viết chuỗi ký tự `é` theo dạng trực tiếp hoặc escape:

```json
{"password": "caf\u00e9"}
```

Sau khi JSON được parse đúng, chuỗi Unicode có thể là `café`. **Không hash toàn bộ JSON text nguyên bản**, vì việc JSON dùng ký tự trực tiếp hay `\u...` là **chi tiết serialization**, không phải mật khẩu. Cũng đừng lấy raw HTTP body để cắt chuỗi mật khẩu bằng phép tìm dấu nháy.

### JavaScript và UTF-16

JavaScript `String` sử dụng các **UTF-16 code unit**, còn UTF-8 cần được tạo rõ khi đi tới API byte. Trong JavaScript:

```javascript
const text = "😀";
console.log(text.length);                   // 2 UTF-16 code units
console.log(new TextEncoder().encode(text).length); // 4 UTF-8 bytes

const a = "\u00e9";       // é
const b = "e\u0301";      // e + combining acute
console.log(a === b);                       // false
console.log(a.normalize("NFC") === b.normalize("NFC")); // true
```

Đừng dùng `string.length` của JavaScript để áp một giới hạn **byte** của bcrypt. Và đừng coi client-side `text.normalize("NFC")` là bằng chứng rằng dữ liệu tới server luôn chuẩn: client có thể bị thay thế; server phải **chốt và thực thi policy**.

**Lưu ý malformed surrogate:** một số API JavaScript chuyển unpaired surrogate thành ký tự thay thế `U+FFFD` khi encode; hành vi có thể khác với encoder `strict` ở Python. Nếu dữ liệu đầu vào không well-formed, server và client có thể tạo byte không nhất quán. Cần xác định policy **từ chối hoặc xử lý rõ** các chuỗi Unicode không hợp lệ, không để thư viện tự thay thế âm thầm trong một luồng và từ chối trong luồng khác.

### Java/.NET và charset

Trong Java, hãy chỉ định charset rõ, ví dụ `StandardCharsets.UTF_8`; đừng dựa vào default charset của process. Một số encoder có thể **thay thế input lỗi**, tùy API và cấu hình. Nếu cần chế độ nghiêm ngặt, dùng cơ chế encoder báo lỗi thay thế/malformed input rõ ràng. Tương tự, ở .NET và các runtime khác, cần kiểm tra hàm encode có **fallback thay thế** hay ném lỗi.

Với password, ưu tiên pipeline dễ kiểm thử và **không làm mất dữ liệu**; một chuỗi chứa ký tự mà runtime không biểu diễn hợp lệ cần được xử lý bằng lỗi kiểm tra đầu vào, không được bí mật đổi thành ký tự `?`.

## 15. Những lỗi encoding thường gây mất khả năng đăng nhập

| Lỗi | Triệu chứng | Hướng xử lý |
| --- | --- | --- |
| Đăng ký dùng UTF-8, login dùng Latin-1/locale khác | Mật khẩu ASCII vào được, tiếng Việt/emoji thất bại | Chỉ định UTF-8 rõ ở cả hai luồng |
| Đăng ký chuẩn hóa NFC, login giữ nguyên NFD | Mật khẩu trông giống nhưng byte khác | Dùng profile và cùng normalization |
| Một platform tự NFKC, platform khác chỉ NFC | Chỉ một số ký tự tương thích bị gộp | Chốt policy trung tâm, không sửa âm thầm |
| JavaScript dùng `string.length` để giới hạn bcrypt | 19 emoji vượt 72 byte nhưng UI không báo | Đo **UTF-8 byte length** sau policy |
| Đổi phiên bản thư viện bcrypt legacy | User có mật khẩu dài không còn verify được | Phát hiện cắt 72 byte và migration an toàn |
| Hash trực tiếp chuỗi UTF-16LE trên server cũ | Cùng text với UTF-8 tạo hash khác | Version hóa encoding legacy, không tự giả định |
| Dùng `errors="ignore"`/`"replace"` | Ký tự bị mất/đổi, giảm tính phân biệt | Encode/decode nghiêm ngặt, từ chối input hỏng |
| Hash raw JSON body thay cho giá trị `password` | Cách escape JSON/field order ảnh hưởng hash | Parse JSON, lấy string, sau đó chuẩn hóa/encode |
| Chuyển byte UTF-8 sang text rồi encode lại sai | Double encoding hoặc mojibake | Kiểm thử từng ranh giới bytes ↔ text |
| Dùng `trim()` tại login, không dùng ở đăng ký | Password có khoảng trắng không còn khớp | Không thay đổi bí mật tùy ý |
| Đếm độ dài trước normalization rồi sau đó encode | Vượt/trượt byte limit bất ngờ | Xác định policy và kiểm tra byte cuối cùng |
| Lấy metadata encoding từ request không tin cậy | Client có thể chọn biến thể verifier bất ngờ | Lấy profile từ password record server |

### BOM (Byte Order Mark) không nên tự thêm vào mật khẩu

UTF-8 **không cần BOM** để xác định byte order. Một số API file/charset có thể thêm hoặc bỏ BOM khi đọc văn bản. Password từ form không nên đi qua đường xử lý file rồi bị thêm `EF BB BF` ở đầu; nếu người dùng thật sự nhập code point `U+FEFF` trong mật khẩu, đó lại là **dữ liệu đầu vào** theo policy đã công bố. Cần phân biệt **BOM của định dạng file** với **ký tự nằm trong password string**, không tự strip một cách không nhất quán.

### Lỗi decode và ký tự thay thế

Khi nhận byte UTF-8 sai, decoder nghiêm ngặt có thể báo lỗi. Một decoder cấu hình `replace` có thể thay đoạn sai bằng `U+FFFD`, tạo **mật khẩu khác** mà người dùng không chủ động chọn. Nếu client và server xử lý khác nhau, cùng request trên hai đường API có thể cho kết quả verify khác. Nên validate đầu vào theo giao thức HTTP/JSON và **từ chối encoding không hợp lệ**, không tự sửa mất dữ liệu.

## 16. Migration khi hệ thống thay đổi encoding hoặc normalization

Đổi pipeline Unicode trong một hệ thống đã có password hash **không chỉ là refactor**: hash cũ lưu lại kết quả từ **byte đầu vào lịch sử**, còn server không biết mật khẩu gốc để hash lại hàng loạt. Nếu đổi từ “raw UTF-8” sang “NFC + UTF-8” mà áp ngay lúc login, các mật khẩu chứa chuỗi tương đương chuẩn tắc khác biểu diễn có thể gặp sai lệch.

### Phân loại hệ thống cũ

| Policy lịch sử | Rủi ro khi nâng cấp | Việc cần làm |
| --- | --- | --- |
| `raw-utf8` | Cùng hình dạng có nhiều chuỗi byte | Verify bằng raw UTF-8 cho record cũ; migration sau xác minh |
| `nfc-utf8` | Cần giữ cách normalization và Unicode data version phù hợp | Thử vector compatibility trước khi đổi runtime |
| `nfkc-utf8` | Một số chuỗi khác hình dạng đã được gộp | Không tự thu hẹp sang NFC và làm mất login |
| `latin1` hoặc code page phụ thuộc máy | Không biểu diễn được một số ký tự hoặc khác giữa host | Giữ verifier legacy có kiểm soát hoặc reset |
| `utf16le` | Byte hoàn toàn khác UTF-8 | Không áp bộ encode mới vào hash cũ |
| bcrypt cắt 72 byte sau encoding | Một số byte đuôi chưa từng được xác minh | Đánh giá migration/đặt mật khẩu mới, không tự mở rộng bí mật được tin cậy |

**Không suy ra policy cũ từ tên thư viện mới.** Cần xác định pipeline **đã chạy lúc tạo bản ghi**, kể cả thao tác frontend, server framework và prehash. Nếu metadata chưa lưu, một migration phải có cách phân loại tài khoản, kiểm thử trên dữ liệu giả hoặc hướng dẫn reset cho trường hợp không thể tái dựng an toàn.

### Luồng chuyển profile có kiểm soát

```mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Đọc password record"]
    B --> C["Chọn verifier và profile encoding lịch sử"]
    C --> D["Chuỗi → normalize/encode theo profile cũ"]
    D --> E{"Verify bằng KDF, salt/cost cũ?"}
    E -->|Sai| F["Lỗi đăng nhập chung; rate limit"]
    E -->|Đúng| G{"Có đủ cơ sở nâng profile?"}
    G -->|Không| H["Yêu cầu đặt mật khẩu mới bằng quy trình an toàn"]
    G -->|Có| I["Encode ứng viên theo profile mới"]
    I --> J["Hash lại bằng KDF/cost và salt mới"]
    J --> K["Cập nhật record nguyên tử có điều kiện"]
    K --> L["Tiếp tục MFA/session theo chính sách"]
```

**Không thể chuyển mọi password hash cũ sang profile mới chỉ bằng cách encode/hash lại chính chuỗi hash đã lưu.** Làm vậy tạo ra một bí mật khác: đầu vào mới là hash cũ, không phải mật khẩu mà người dùng biết.

### Tránh các “fallback thử đủ mọi cách” khó kiểm soát

Một cách sửa vội là mỗi lần login thử lần lượt `raw-utf8`, `nfc-utf8`, `nfkc-utf8`, Latin-1... cho **mọi tài khoản**, rồi chấp nhận nếu bất kỳ cách nào khớp. Điều này:

- Có thể **mở rộng tập mật khẩu được chấp nhận** ngoài policy người dùng đã đăng ký.
- Có thể làm lộ profile tài khoản qua thời gian phản hồi và tăng công việc KDF đáng kể.
- Dễ gây DoS nếu nhiều phép Argon2id/scrypt được chạy cho một request.
- Làm việc nâng cấp dữ liệu và quản lý verifier trở nên khó theo dõi.

Hãy dùng **profile gắn record** hoặc quy trình migration có giới hạn, audit được, thay vì tự thử mọi thuật toán/encoding không rõ nguồn gốc. Nếu không có cách xác minh lịch sử tin cậy, dùng **password reset an toàn** qua kênh đã xác minh.

## 17. Unicode version drift và tính ổn định giữa nền tảng

Bảng quy tắc và dữ liệu Unicode được cập nhật qua các phiên bản. Trong nhiều trường hợp đã được gán ký tự, normalization được thiết kế có **đặc tính ổn định**; nhưng hệ thống vẫn cần đánh giá thay đổi runtime/thư viện, xử lý ký tự mới, malformed input và khác biệt API.

### Những điều cần lưu trong hồ sơ triển khai

- **Encoding profile** rõ: ví dụ `nfc-utf8-v1`, thay vì chỉ một cờ boolean `normalized=true`.
- **Unicode normalization form** và nếu cần, phiên bản Unicode data/runtime được dùng khi phát hành chính sách.
- **Thư viện password KDF**, định dạng record, PRF/params/cost và cách xử lý byte.
- **Tính tương thích ở web, mobile, API và ứng dụng legacy** với bộ test vector Unicode.
- **Quy trình rehash/reset** khi nâng runtime và phát hiện mismatch thực tế.

Một production release có thể thay thư viện normalization, lớp JSON decoding hoặc API bcrypt mà không thay dòng code xác minh. Do đó cần **regression test ở cấp byte**, không chỉ test rằng UI hiển thị “café” đúng.

### “Byte ổn định” không có nghĩa bỏ chuẩn hóa

Giữ nguyên raw UTF-8 của code point đầu vào là một policy có thể xác định chính xác, nhưng người dùng có thể gặp cùng grapheme dưới nhiều cách gõ/bộ gõ. Một policy NFC có thể giảm vấn đề này với các trường hợp tương đương chuẩn tắc. Hai hướng đều đòi **tính nhất quán và tương thích**; đừng đánh giá theo cảm tính rằng chuẩn hóa lúc nào cũng tốt hơn, hoặc rằng tuyệt đối không bao giờ được chuẩn hóa password.

## 18. Bảo vệ luồng xác thực khi có Unicode và KDF tốn tài nguyên

Encoding có ảnh hưởng trực tiếp tới **độ dài byte**, dữ liệu đầu vào và thời gian xử lý. Một endpoint password verification cần:

1. **Giới hạn kích thước HTTP body** và parse JSON/UTF-8 với xử lý lỗi rõ ràng; không nhận payload cực lớn chỉ để đưa vào normalizer.
2. **Giới hạn số byte mật khẩu** sau normalization theo policy phù hợp, đủ rộng cho passphrase hợp lệ nhưng có trần để tránh lạm dụng.
3. **Rate limiting phân tán** theo tín hiệu nguồn/identifier và **KDF concurrency guard**, vì mỗi Argon2id/scrypt verify có thể tiêu thụ nhiều RAM.
4. **Thông báo lỗi tránh account enumeration (dò sự tồn tại tài khoản)**: username không tồn tại, password sai, profile lỗi cần phản hồi công khai phù hợp, không tiết lộ hash/encoding của tài khoản qua body, status hoặc thời gian xử lý.
5. **Constant-time compare** cho derived key khi tự dùng PBKDF2/scrypt ở cấp thấp; ưu tiên verifier của thư viện cho Argon2id/bcrypt.
6. **MFA/passkey và session policy** sau khi mật khẩu đúng; verify password không tự đủ để cấp full session.
7. **Không log dữ liệu text/byte bí mật** khi có encoding mismatch; chỉ ghi event code và correlation ID để điều tra.

### Chi phí tính hash không liên quan trực tiếp số byte UTF-8 của một mật khẩu mạnh

Một số KDF có thể chịu ảnh hưởng xử lý đầu vào, nhưng ý nghĩa bảo vệ chính là tham số chi phí của thuật toán và entropy mật khẩu, **không phải “càng nhiều byte Unicode thì càng an toàn”**. Một biểu tượng emoji phổ biến không tự làm mật khẩu khó đoán. Password manager có thể tạo chuỗi ngẫu nhiên đủ dài; Unicode và UTF-8 là yêu cầu **biểu diễn chính xác**, không phải phép tăng entropy.

### Đừng coi normalization như một cơ chế ngăn phishing

Normalization giúp xử lý các biểu diễn tương đương theo policy, **không chống** việc kẻ tấn công biết mật khẩu do phishing hoặc reuse. MFA kháng phishing như WebAuthn/passkey, quản lý phiên, kiểm soát khôi phục tài khoản và rate limiting xử lý những rủi ro khác.

## 19. Tình huống thực hành: mật khẩu tiếng Việt vào được web nhưng lỗi trên mobile

**Bối cảnh giả định:** một dịch vụ có tài khoản người dùng đặt mật khẩu với chữ có dấu và emoji. Phiên bản web mới dùng Python và `argon2-cffi`, chạy `unicodedata.normalize("NFC", password).encode("utf-8")` trước khi hash. Ứng dụng mobile cũ đã từng tạo mật khẩu với chuỗi Unicode gốc không normalize, rồi encode UTF-8. Khi nâng cấp backend, team áp ngay NFC cho tất cả user, kể cả record cũ.

Một số người dùng vẫn đăng nhập được (nhất là mật khẩu ASCII); một số dùng bộ gõ tiếng Việt báo “sai mật khẩu” dù đã nhập đúng chuỗi họ nhớ. Team định sửa bằng cách lower-case password và thử cả NFC/NFD nếu verify thất bại.

### Chẩn đoán theo lớp

| Quan sát | Giải thích có thể | Việc nên kiểm tra |
| --- | --- | --- |
| ASCII vẫn dùng bình thường | NFC không đổi nhiều chuỗi ASCII | Test Unicode thực tế thay vì chỉ happy path |
| Cùng một chuỗi trông giống nhưng hash khác | Composed/decomposed đã tạo byte khác | So vector **giả**, không log password người dùng |
| Mobile khác web khi tạo record lịch sử | Pipeline normalization/encoding khác | Gắn profile theo nguồn/phiên bản lưu trữ nếu xác định được |
| bcrypt legacy chỉ sai khi mật khẩu dài | Byte length và cắt 72 byte | Kiểm tra quy tắc legacy, không tự cắt tùy ý |
| Đăng nhập tăng độ trễ khi thử nhiều profile | Một request chạy nhiều KDF | Tránh fallback thử toàn bộ, hạn chế tài nguyên |

### Quy trình sửa

**Bước 1 — Xác định bản ghi:** phân loại tài khoản theo cách tạo password hash trước đây, nguồn/phiên bản đã lưu và khả năng xác định policy encoding lịch sử. Không cần và không được thu thập mật khẩu thật vào log.

**Bước 2 — Viết test vector:** dùng `caf\u00e9`/`cafe\u0301`, ký tự tiếng Việt, emoji, khoảng trắng và giới hạn byte. Kiểm tra **byte sau normalization**, không chỉ screenshot UI.

**Bước 3 — Verify theo profile cũ:** nếu có đủ bằng chứng, dùng chính pipeline cũ cho record cũ; không đổi hành vi toàn bộ trong một lệnh deploy.

**Bước 4 — Sau verify thành công:** có thể rehash từ ứng viên đã xác minh sang profile hiện hành với **salt mới, cost mới** và ghi có điều kiện. Nếu một profile cũ có đặc tính cắt input/loại ký tự khiến không đủ tin cậy về toàn bộ mật khẩu ứng viên, yêu cầu **đặt password mới** qua quy trình khôi phục an toàn.

**Bước 5 — Kiểm soát xác thực:** có rate limiting, MFA/passkey, thông báo lỗi chung, audit event không chứa bí mật; theo dõi tỷ lệ login thất bại/khôi phục tăng sau khi rollout, đặc biệt trên mobile.

### Tại sao không chỉ lower-case?

Lowercase sẽ thay đổi những chuỗi mà người dùng đang xem là khác nhau; nó không sửa đúng khác biệt composed/decomposed. Tự thử mọi kiểu encode/normalize cũng có thể làm rộng tập mật khẩu được chấp nhận và tạo thêm chi phí KDF. Giải pháp đúng là **profile rõ ràng, migration có kiểm soát và test byte**.

## 20. Những ngộ nhận thường gặp

**“UTF-8 là thuật toán mã hóa mật khẩu.”** Không. UTF-8 là encoding văn bản thành byte; bí mật cần được bảo vệ bằng password KDF một chiều có salt/cost phù hợp, không chỉ đổi encoding.

**“Người dùng nhìn thấy cùng ký tự thì byte chắc chắn giống nhau.”** Không. `é` dựng sẵn và `e + U+0301` có thể hiển thị tương đương nhưng khác byte nếu chưa normalization.

**“Cứ gọi `normalize("NFKC")` là an toàn nhất.”** Không. NFKC còn thực hiện compatibility folding, có thể làm những chuỗi khác nhau nhập vào trở nên tương đương. Phải chọn policy có chủ đích.

**“NFC biến password thành chữ thường.”** Không. NFC là canonical normalization, không phải casefold hay lowercase.

**“72 ký tự bcrypt có nghĩa 72 emoji.”** Sai. Giới hạn lịch sử là **72 byte**, và một emoji như `😀` dùng 4 byte UTF-8.

**“Một tài khoản bcrypt legacy thành công với password dài nghĩa là mọi byte đã được kiểm tra.”** Không chắc. Với triển khai cắt ngầm 72 byte, phần đuôi có thể chưa từng được xác minh.

**“Có thể sửa lỗi Unicode bằng `encode(errors="ignore")`.”** Không. Nó có thể xóa dữ liệu và khiến nhiều chuỗi khác nhau khớp bất ngờ.

**“Hash toàn bộ JSON body là cách chính xác vì JSON đã là UTF-8.”** Không. JSON là định dạng truyền, có escape, thứ tự trường và khoảng trắng không phải mật khẩu; phải parse rồi xử lý **giá trị password**.

**“Chỉ cần normalize ở frontend.”** Không. Client có thể bị thay thế, và nhiều nền tảng có hành vi khác nhau. Server phải có pipeline chuẩn.

**“Đổi sang NFC cho mọi hash cũ sẽ tự sửa đăng nhập.”** Không. Hash lưu từ byte cũ không thể tự đổi; phải verify theo profile cũ hoặc reset.

**“Unicode có nhiều byte nên mật khẩu Unicode luôn mạnh hơn ASCII.”** Không. Khó đoán phụ thuộc entropy và cách chọn mật khẩu, không phải chỉ số byte của biểu diễn.

**“Thêm MFA làm lỗi encoding không còn quan trọng.”** Không. Người dùng vẫn cần vượt qua yếu tố password đúng; lỗi encoding có thể khóa người dùng hợp lệ và khiến recovery bị lạm dụng.

## 21. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist Encoding UTF-8 cho password

- [ ] Có một **encoding profile rõ** cho password mới (ví dụ NFC → UTF-8), hoặc policy không normalization được ghi nhận rõ?
- [ ] Đăng ký, đăng nhập, đổi mật khẩu, reset và rehash dùng **đúng profile tương ứng với bản ghi**, không thay đổi âm thầm?
- [ ] Đã phân biệt **code point, grapheme cluster, UTF-16 code unit và byte UTF-8** khi đặt giới hạn và hiển thị độ dài?
- [ ] Password Unicode được encode bằng UTF-8 rõ ràng, **không dựa vào locale/default charset**?
- [ ] Các trường hợp Unicode không hợp lệ được xử lý rõ, không dùng `ignore`/`replace` làm mất dữ liệu bí mật?
- [ ] Không tự `trim`, `lower`, `casefold`, bỏ dấu tiếng Việt hoặc xóa ký tự vô hình của password?
- [ ] Đã đánh giá NFC/NFD/NFKC/NFKD, compatibility folding và tác động bảo mật/UX của mỗi lựa chọn?
- [ ] Bcrypt được kiểm tra giới hạn **72 byte sau encoding**, có xử lý tương thích riêng cho account legacy?
- [ ] Password record lưu thuật toán, phiên bản, salt, cost, encoding profile cần thiết; salt mới do **CSPRNG** tạo?
- [ ] Verifier dùng **salt/cost đã lưu**, không tạo hash mới với salt ngẫu nhiên rồi so chuỗi?
- [ ] Có bộ test vector gồm ASCII, dấu tiếng Việt, composed/decomposed, combining marks, emoji, whitespace và byte boundary?
- [ ] Các client web/mobile/API sử dụng cùng policy server, không hash raw JSON text hoặc UTF-16LE tùy nền tảng?
- [ ] Migration từ legacy encoding/normalization không thử mọi fallback bừa bãi và không băm lại hash cũ như plaintext?
- [ ] Có giới hạn input, rate limiting, KDF concurrency, thông báo lỗi chung, MFA/passkey và audit không ghi password?
- [ ] Đã kiểm tra tương thích khi thay runtime, framework, thư viện Unicode, bcrypt hoặc KDF?

### Câu hỏi tự kiểm tra

1. UTF-8 làm nhiệm vụ gì trong quá trình lưu password hash? Nó có làm tăng entropy hoặc thay thế KDF không?
2. `é` dựng sẵn và `e\u0301` khác nhau thế nào về code point và byte trước NFC? Sau NFC thì sao?
3. Một grapheme, một code point, một UTF-16 code unit và một byte có phải cùng đơn vị không?
4. Vì sao giới hạn 72 **byte** của bcrypt cần được kiểm tra sau khi normalize/encode, không dựa vào số ký tự UI?
5. `😀` có bao nhiêu byte UTF-8? 19 emoji này có thể vượt ngưỡng bcrypt như thế nào?
6. NFKC có tác động gì đối với `①` và `Ａ`? Vì sao không áp dụng bừa cho password?
7. Vì sao `lower()`, `strip()` hoặc `errors="ignore"` có thể làm thay đổi ý nghĩa của mật khẩu?
8. Với PBKDF2 tự xử lý byte, ứng dụng cần lưu những metadata nào và dùng hàm so byte nào?
9. Khi chuyển từ raw UTF-8 legacy sang NFC+UTF-8, có thể thay đổi verify của mọi hash cũ ngay lập tức không?
10. Nếu bcrypt legacy đã cắt 72 byte của password dài, có thể tự tin rehash toàn bộ ứng viên dài sang Argon2id như một bí mật đã được xác minh không?
11. Tại sao không nên ghi hex dump của mật khẩu thật vào log khi debug encoding?
12. Nếu frontend normalize NFC nhưng backend không kiểm tra, những client hoặc request nào có thể tạo sai lệch?
13. Đâu là khác biệt giữa việc chuẩn hóa Unicode và dùng salt riêng từ CSPRNG?
14. Khi login thất bại do profile cũ, hệ thống phải xử lý thông báo/rate limit/MFA như thế nào để không lộ tài khoản hay gây DoS?

**Ghi nhớ:** **UTF-8 xác định chính xác các byte được đưa vào password KDF**; Unicode normalization (nếu có) là **bước khác và phải được thiết kế nhất quán**. Không biến đổi mật khẩu âm thầm, không đếm code point như byte, không bỏ qua giới hạn bcrypt 72 byte và không áp policy mới lên hash legacy mà thiếu phương án di chuyển. Lưu password hash bằng **Argon2id/scrypt/bcrypt/PBKDF2 có salt riêng và chi phí thích hợp**, rồi bảo vệ đăng nhập bằng rate limiting, MFA/passkey, thông báo lỗi an toàn và quy trình khôi phục được kiểm soát.
