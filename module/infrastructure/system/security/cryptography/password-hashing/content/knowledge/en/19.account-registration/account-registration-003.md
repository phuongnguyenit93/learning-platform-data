# Kiểm tra mật khẩu bị lộ khi đăng ký tài khoản

Người dùng có thể chọn một mật khẩu dài và trông phức tạp nhưng đã xuất hiện trong các vụ rò rỉ dữ liệu. Khi đó, đối thủ có thể đưa mật khẩu ấy vào một danh sách thử đoán sẵn có. **Argon2id, scrypt, bcrypt hoặc PBKDF2 được cấu hình đúng** sẽ làm từng phép thử hash tốn tài nguyên, nhưng không biến một mật khẩu đã bị nhiều đối thủ biết thành bí mật khó đoán. Do vậy, **kiểm tra mật khẩu bị lộ** (*compromised-password screening*) là bước quan trọng khi đăng ký, đổi và đặt lại mật khẩu.

Mục đích của bước kiểm tra không phải chứng minh một mật khẩu “chắc chắn an toàn”. Nó giúp từ chối những lựa chọn đã biết là rủi ro cao, rồi để người dùng chọn mật khẩu riêng hoặc passphrase ngẫu nhiên. Sau khi vượt qua kiểm tra, ứng dụng vẫn phải **tạo salt ngẫu nhiên riêng, hash bằng thuật toán password hashing chuyên dụng, lưu verifier chứ không lưu mật khẩu bản rõ**, và bảo vệ luồng đăng nhập bằng MFA, rate limiting, quản lý phiên cùng biện pháp bảo vệ backup.

Bài học này tập trung vào **cách xây dựng bước kiểm tra mật khẩu bị lộ mà không tạo thêm đường rò rỉ chính mật khẩu đang kiểm tra**: lựa chọn nguồn dữ liệu, tra cứu tại chỗ hoặc bằng cơ chế chia sẻ một phần giá trị băm, xử lý lỗi dịch vụ, trải nghiệm người dùng và tích hợp với password hashing.

## 1. Thế nào là một mật khẩu “bị lộ”?

Một mật khẩu có thể được coi là đáng chặn khi **giá trị mật khẩu hoặc một giá trị được tạo từ mật khẩu đó** xuất hiện trong tập dữ liệu mật khẩu đã bị thu thập từ các vụ xâm phạm. Ví dụ, mật khẩu phổ biến `123456789` có thể bị đối thủ thử từ rất sớm, dù tài khoản hiện tại chưa từng bị xâm phạm.

Cần phân biệt các tình huống:

| Tình huống | Kết luận hợp lý | Điều không được kết luận |
| --- | --- | --- |
| Mật khẩu đang chọn xuất hiện trong một danh sách mật khẩu bị lộ đáng tin cậy | Lựa chọn có rủi ro cao; nên từ chối và yêu cầu chọn mật khẩu khác | Không khẳng định chính tài khoản này đã bị tấn công |
| Không tìm thấy mật khẩu trong danh sách đang dùng | Không có kết quả khớp trong **phạm vi dữ liệu đã tra cứu** | Không bảo đảm mật khẩu chưa từng bị lộ ở nơi khác |
| Người dùng dùng một mật khẩu trùng với tài khoản ở dịch vụ khác | Có nguy cơ **password reuse** và credential stuffing | Không nhất thiết có bằng chứng trong danh sách đã công bố |
| Mật khẩu ngắn, dễ đoán nhưng chưa nằm trong danh sách | Vẫn có thể là lựa chọn yếu và cần xử lý theo chính sách mật khẩu | Không được suy ra nó mạnh chỉ vì tra cứu cho kết quả âm tính |
| Dữ liệu hash của chính ứng dụng bị đánh cắp | Có nguy cơ đối thủ thử đoán ngoại tuyến | Không tự động có nghĩa mọi mật khẩu đã bị khôi phục |

**Mật khẩu bị lộ** không đồng nghĩa với **password hash bị lộ**. Một database dump chứa hash Argon2id kèm salt có thể bị đánh cắp, nhưng đối thủ vẫn phải thử đoán để tìm mật khẩu gốc. Ngược lại, một mật khẩu xuất hiện trong kho mật khẩu đã khôi phục hoặc được công bố có thể bị thử ngay trong cuộc tấn công nhắm vào hệ thống của bạn.

### Vì sao hash chậm chưa đủ?

Giả sử một người đặt mật khẩu rất phổ biến. Salt riêng ngăn dùng lại chính xác phép tính hash giữa nhiều bản ghi; Argon2id làm một phép thử tốn RAM và thời gian. Tuy nhiên, nếu đối thủ thử mật khẩu đó đầu tiên, họ chỉ cần **rất ít phép tính**. Một mật khẩu sinh ngẫu nhiên dài, chưa bị lộ và không dùng lại sẽ khó bị đoán hơn nhiều, dù cùng thuật toán hashing.

Kiểm tra mật khẩu bị lộ vì vậy là **một bước trong chính sách chọn bí mật**, không phải lựa chọn thay thế cho password hashing.

## 2. Kiểm tra ở những thời điểm nào?

Chính sách nên áp dụng khi **người dùng thiết lập hoặc thay đổi mật khẩu**, thay vì chỉ kiểm tra một lần lúc đăng ký.

| Thời điểm | Việc cần làm | Lưu ý |
| --- | --- | --- |
| Đăng ký tài khoản mới | Kiểm tra mật khẩu theo blocklist và các quy tắc đầu vào trước khi lưu verifier | Không tạo tài khoản có mật khẩu bị chặn rồi coi là đã kiểm tra xong |
| Đổi mật khẩu sau khi đăng nhập | Kiểm tra mật khẩu mới, giữ nguyên mật khẩu cũ nếu bước đổi thất bại | Xác thực lại người dùng khi cần và không log mật khẩu cũ/mới |
| Đặt lại mật khẩu qua kênh khôi phục | Kiểm tra mật khẩu mới trước khi hoàn tất reset | Token reset phải có thời hạn, một lần dùng và không lộ qua log |
| Tạo mật khẩu tạm thời do hệ thống sinh | Ưu tiên sinh chuỗi đủ entropy bằng CSPRNG, giới hạn vòng đời | Không dựa vào danh sách phổ biến để thay thế tính ngẫu nhiên |
| Phát hiện tài khoản có rủi ro cao | Cân nhắc yêu cầu đổi mật khẩu theo chính sách ứng phó | Không thể suy mật khẩu gốc chỉ từ password hash đã lưu |

Việc bắt người dùng **đổi mật khẩu định kỳ vô điều kiện** không tự làm tốt hơn bước kiểm tra mật khẩu bị lộ. Cần ưu tiên thay đổi khi có dấu hiệu xâm phạm, mật khẩu bị lộ, yêu cầu khôi phục hoặc sự kiện rủi ro cụ thể.

### Trình tự trong luồng đăng ký

```mermaid
flowchart TD
    A[Người dùng nhập mật khẩu khi đăng ký] --> B[Kiểm tra đầu vào, Unicode và byte limit]
    B --> C[Áp dụng chính sách chuẩn hóa nhất quán nếu có]
    C --> D[Kiểm tra blocklist cục bộ / dữ liệu bối cảnh]
    D --> E{Khớp danh sách cần chặn?}
    E -->|Có| F[Thông báo chọn mật khẩu khác, không lưu verifier]
    E -->|Không| G[Kiểm tra mật khẩu bị lộ theo nguồn đã chọn]
    G --> H{Kết quả?}
    H -->|Bị lộ| F
    H -->|Không tìm thấy| I[Hash bằng Argon2id với salt ngẫu nhiên riêng]
    H -->|Không thể xác định| J[Xử lý lỗi theo chính sách, không coi là đã đạt]
    I --> K[(Lưu hash, tham số và metadata)]
    K --> L[Tiếp tục xác minh email / kích hoạt theo thiết kế]
```

Đừng gửi yêu cầu tra cứu mật khẩu trực tiếp từ trình duyệt sang một nhà cung cấp bên ngoài nếu chưa đánh giá rõ **dữ liệu và metadata có thể bị lộ**, cũng như quyền kiểm soát CORS, telemetry, địa chỉ IP và thời điểm truy vấn. Một dịch vụ backend chuyên trách hoặc danh sách cục bộ giúp tập trung việc kiểm soát riêng tư, xác thực dịch vụ và giới hạn lưu lượng.

## 3. Blocklist mật khẩu: chặn lựa chọn đã biết là yếu

**Blocklist** là tập những mật khẩu ứng dụng không cho phép dùng để đăng ký hoặc đặt mật khẩu mới. Nó có thể kết hợp:

- Mật khẩu đã xuất hiện trong các nguồn rò rỉ đáng tin cậy.
- Những mật khẩu quá phổ biến hoặc có thể dễ dàng đoán được.
- Biến thể có liên hệ rõ ràng với bối cảnh người dùng, chẳng hạn mật khẩu chính xác bằng email hoặc định danh tài khoản; khi đánh giá theo bối cảnh, cần có quy tắc rõ ràng, không thu thập thông tin cá nhân không cần thiết.
- Mật khẩu mặc định đã được biết đến của ứng dụng hoặc loại thiết bị liên quan.

Nếu một mật khẩu khớp blocklist, nên **từ chối ngay tại điểm thiết lập mật khẩu**, kèm lời giải thích dễ hiểu và cách chọn mật khẩu khác.

### Không lấy “đủ chữ hoa, chữ thường, số và ký tự đặc biệt” làm thay thế

Những biến đổi như `Password123!` có thể vượt qua kiểm tra thành phần ký tự nhưng vẫn nằm trong những ứng viên dễ đoán. Ngược lại, một passphrase dài gồm các từ được **chọn ngẫu nhiên độc lập** có thể thuận tiện và khó đoán dù không chứa nhiều loại ký tự.

Chính sách nên ưu tiên:

1. Mật khẩu hoặc passphrase đủ dài theo yêu cầu sản phẩm và mức đảm bảo xác thực.
2. Kiểm tra blocklist mật khẩu phổ biến/đã bị lộ.
3. Cho phép password manager sinh mật khẩu ngẫu nhiên, cho phép dán, không ép đổi mật khẩu chỉ vì lịch.
4. Không tự động `trim`, xóa dấu, chuyển thành chữ thường hoặc cắt mật khẩu mà không có chính sách xác minh nhất quán.

### Blocklist cần đủ thực tế, không phải vô hạn

Danh sách quá nhỏ bỏ sót nhiều mật khẩu phổ biến. Danh sách rất lớn có thể tăng chi phí lưu trữ, đồng bộ và tra cứu. Cần cân nhắc quy mô phù hợp, nguồn dữ liệu hợp lệ, cập nhật định kỳ, chỉ số false negative và hiệu quả của cách tra cứu. Mục tiêu là **chặn những giá trị mà đối thủ có nhiều khả năng thử**, không phải chứng minh mọi chuỗi chưa có trong danh sách đều an toàn.

## 4. Ba cách triển khai tra cứu

| Cách triển khai | Dữ liệu rời khỏi hạ tầng đăng ký | Ưu điểm | Hạn chế cần kiểm soát |
| --- | --- | --- | --- |
| **Blocklist cục bộ** | Không cần gửi mật khẩu/giá trị tra cứu ra ngoài | Chủ động quyền riêng tư, độ trễ thấp, không phụ thuộc API ngoài | Cần cập nhật dữ liệu, dung lượng và cơ chế phân phối đáng tin cậy |
| **Tra cứu tiền tố hash (k-anonymity/range lookup)** | Chỉ gửi **một tiền tố** của giá trị băm tra cứu, không gửi mật khẩu bản rõ | Không cần tải toàn bộ tập dữ liệu và có thể giảm tiết lộ trực tiếp bí mật | Nhà cung cấp vẫn thấy tiền tố, IP/metadata nếu gọi trực tiếp; không bảo đảm riêng tư tuyệt đối |
| **Dịch vụ kiểm tra nội bộ qua API** | Mật khẩu hoặc giá trị đại diện đi vào dịch vụ nội bộ tùy thiết kế | Tập trung audit, cập nhật và chính sách | Phải hạn chế log, phân quyền, TLS và không để thành “kho thu thập mật khẩu” |

Một ứng dụng có thể dùng **blocklist cục bộ cho nhóm mật khẩu phổ biến** và một nguồn dữ liệu lớn hơn để kiểm tra các mật khẩu đã bị lộ. Cách kết hợp phụ thuộc SLA, bảo mật dữ liệu, điều khoản sử dụng nguồn và ngân sách vận hành.

**Không nên gọi API bên ngoài bằng mật khẩu bản rõ**, truyền mật khẩu qua query string/URL, log lại dữ liệu đã chuẩn bị hoặc gửi toàn bộ unsalted hash nếu không thật sự có cơ sở về bảo vệ riêng tư và nhu cầu thiết kế.

## 5. Tra cứu theo tiền tố hash hoạt động như thế nào?

Một giao thức phổ biến cho kiểm tra mật khẩu bị lộ là **range lookup kiểu k-anonymity**. Cách vận hành điển hình của dịch vụ Pwned Passwords là:

1. Ứng dụng tính **SHA-1 trên các byte của mật khẩu cần kiểm tra** theo giao thức tra cứu.
2. Biểu diễn digest SHA-1 thành **40 ký tự hex**.
3. Chia thành **5 ký tự hex đầu** (*prefix*) và **35 ký tự còn lại** (*suffix*).
4. Gửi **prefix** đến endpoint range lookup, không gửi mật khẩu và không gửi nguyên digest.
5. Dịch vụ trả về nhiều dòng có dạng `SUFFIX:COUNT` cho những digest mang tiền tố đó.
6. Ứng dụng tìm suffix của mình trong phản hồi. Nếu có mục tương ứng với tần suất dương, mật khẩu được xem là nằm trong tập dữ liệu cần chặn.

```text
Mật khẩu cần kiểm tra
      |
      v
SHA-1(password bytes) -> 40 ký tự hex
      |
      +-- 5 ký tự đầu (prefix) ---------> Range endpoint
      |
      +-- 35 ký tự sau (suffix)          |
                                        v
                                   Suffix:Count
                                        |
                      So sánh suffix tại phía ứng dụng
                                        |
                             Bị lộ / Không tìm thấy
```

Ví dụ cấu trúc giả lập:

```text
SHA-1 HEX:  ABCDE01234567890123456789012345678901234
PREFIX:     ABCDE
SUFFIX:          01234567890123456789012345678901234

Phản hồi giả lập:
01234567890123456789012345678901234:42
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA:5
```

Các chuỗi trên chỉ nhằm minh họa **cách cắt 5/35 ký tự**, không phải dữ liệu mật khẩu đã lộ thực tế. Số `42` là giá trị giả định trong ví dụ, không khẳng định một mật khẩu cụ thể xuất hiện 42 lần.

### SHA-1 ở đây không phải thuật toán lưu mật khẩu

Trong giao thức tra cứu này, SHA-1 chỉ được dùng để **tạo chỉ mục tra cứu** một tập dữ liệu vốn lưu dưới dạng digest SHA-1. Việc dùng SHA-1 tại bước đó **không** cho phép ứng dụng lưu `SHA1(password)` làm password verifier.

Để lưu tài khoản đăng nhập vẫn phải dùng thuật toán password hashing **chuyên dụng, có salt ngẫu nhiên riêng và work factor phù hợp**, chẳng hạn Argon2id. Hash nhanh không đủ làm chậm thử đoán ngoại tuyến khi CSDL bị lấy cắp. Hai thao tác có mục đích hoàn toàn khác nhau:

| Mục đích | Dữ liệu/mô hình | Công cụ |
| --- | --- | --- |
| **Tra cứu mật khẩu đã lộ** | Biểu diễn digest theo giao thức nguồn blocklist | SHA-1 chỉ để tạo tiền tố/suffix tìm kiếm |
| **Lưu verifier của tài khoản** | Salt ngẫu nhiên và work factor để chống thử đoán ngoại tuyến | Argon2id/scrypt/bcrypt/PBKDF2 phù hợp |
| **Xác minh mật khẩu lúc đăng nhập** | So khớp ứng viên với verifier đã lưu | Hàm `verify` hoặc cơ chế xác minh chuẩn của password KDF |

### k-anonymity không có nghĩa riêng tư tuyệt đối

Gửi 5 ký tự hex đầu không tiết lộ đầy đủ digest và không gửi mật khẩu bản rõ. Tuy nhiên:

- Nhà cung cấp vẫn biết **prefix được hỏi**, nguồn mạng, thời gian và tần suất yêu cầu trong phạm vi giao thức thực tế.
- Với một tập mật khẩu ứng viên nhỏ, một đối thủ có thêm ngữ cảnh có thể suy luận về các nhóm mật khẩu có khả năng được kiểm tra.
- Nếu client gọi trực tiếp, địa chỉ IP và đặc điểm phiên truy cập có thể liên kết với yêu cầu.
- Dịch vụ trung gian có thể cache theo prefix và cân nhắc các tùy chọn padding của giao thức nếu nguồn hỗ trợ, nhưng cần hiểu giới hạn riêng tư và kiểm thử hành vi.

Vì vậy, k-anonymity **giảm** lượng thông tin bí mật phải gửi nhưng không cung cấp bằng chứng mật mã rằng nhà cung cấp không thể suy đoán gì. Với môi trường có yêu cầu riêng tư cao, danh sách cục bộ hoặc cơ chế proxy/kiểm tra nội bộ được kiểm soát có thể phù hợp hơn.

## 6. Quy tắc Unicode và dữ liệu đầu vào

Người dùng có thể chọn mật khẩu tiếng Việt có dấu, ký tự ngoài ASCII hoặc emoji. Để tránh đăng ký một giá trị và xác minh bằng giá trị khác, hệ thống phải xác định rõ **quy tắc biến chuỗi thành byte**.

Ví dụ:

- Nếu chính sách là **UTF-8 nguyên bản**, cả bước tra cứu và bước password hashing phải sử dụng cùng byte của chuỗi được chấp nhận.
- Nếu chính sách là **chuẩn hóa NFC trước UTF-8**, cần chuẩn hóa trước khi kiểm tra blocklist **và** trước khi tạo verifier, rồi áp dụng y hệt khi đăng nhập.
- Không tự thêm `lowercase`, `trim`, bỏ dấu hoặc thay ký tự nhìn giống nhau chỉ để tăng khả năng khớp blocklist; các thao tác tùy tiện làm thay đổi bí mật đăng ký.
- Kiểm tra kích thước đầu vào theo byte UTF-8 để tránh truyền/chuyển đổi chuỗi quá lớn, đồng thời không cắt âm thầm mật khẩu.

Lưu ý một tập dữ liệu mật khẩu bị lộ có thể được xây dựng từ byte gốc hoặc các quy ước nhập liệu khác nhau. **Không tìm thấy** trong một danh sách không đồng nghĩa không có biến thể liên quan đã bị lộ. Ngược lại, nếu ứng dụng cố thử hàng trăm biến đổi tùy ý, nó có thể làm tăng chi phí tra cứu và gây khó hiểu cho người dùng. Chính sách kiểm tra phải được công bố rõ và thử nghiệm thống nhất.

### Không truyền password hash lưu trong CSDL vào dịch vụ tra cứu

Hash Argon2id đã lưu chứa salt và thông số chi phí; nó **không phải giá trị SHA-1 của mật khẩu gốc** mà nguồn tra cứu tiền tố yêu cầu. Không thể suy ra mật khẩu gốc từ chuỗi Argon2id để tra cứu.

Điều này cũng giải thích tại sao khi muốn kiểm tra mật khẩu của tài khoản cũ, hệ thống thường phải chờ **người dùng nhập lại mật khẩu** trong một lần xác minh hợp lệ, hoặc kích hoạt một quy trình đặt lại mật khẩu phù hợp, thay vì cố tìm mật khẩu từ CSDL hash.

## 7. Ví dụ Python: kiểm tra mật khẩu bằng danh sách cục bộ

Ví dụ đầu tiên chỉ để minh họa một blocklist cục bộ rất nhỏ. Trong sản phẩm, nguồn dữ liệu phải có quy trình cập nhật và đánh giá đáng tin cậy; **không** coi ba giá trị mẫu là một danh sách đủ dùng.

```python
import unicodedata

BLOCKED_EXAMPLES = frozenset({
    "password",
    "123456789",
    "qwerty123",
})

MAX_PASSWORD_BYTES = 1024


def prepare_password(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("Password must be a Unicode string")

    # Chính sách minh họa: chuẩn hóa NFC, không trim hoặc casefold.
    prepared = unicodedata.normalize("NFC", raw)
    encoded = prepared.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError("Password is too long")
    return prepared


def is_locally_blocked(prepared: str) -> bool:
    return prepared in BLOCKED_EXAMPLES


assert is_locally_blocked(prepare_password("password"))
assert not is_locally_blocked(
    prepare_password("Ví dụ mật khẩu chưa có trong tập mẫu")
)
```

**Điểm cần ghi nhớ:** phép kiểm tra membership không làm biến mật khẩu thành một giá trị khó đoán. Danh sách cục bộ muốn có ích phải đủ đại diện và được cập nhật; hàm `prepare_password` phải thống nhất với chính sách tiền xử lý của password hashing thực tế.

Một blocklist lớn có thể dùng cấu trúc tìm kiếm hiệu quả, cơ chế lưu trữ cục bộ, chỉ mục hoặc dạng dữ liệu được cập nhật theo phiên bản. Nếu dùng hash để lập chỉ mục trong nội bộ, cần biết định dạng byte chính xác và không coi chỉ mục đó là password verifier an toàn để lưu trong CSDL tài khoản.

## 8. Ví dụ Python: range lookup mà không gửi mật khẩu bản rõ

Ví dụ tiếp theo minh họa thuật toán tra cứu theo tiền tố SHA-1. Để nội dung có thể kiểm thử an toàn, hàm lấy phản hồi range được **truyền vào** như một dependency. Đoạn mã **không tự gọi mạng**, không in mật khẩu hoặc digest, và không lưu hash tra cứu.

```python
import hashlib
import string
from typing import Callable


class ScreeningUnavailable(Exception):
    """Nguồn kiểm tra không thể cung cấp kết quả đáng tin cậy."""


HEX = set(string.hexdigits)
MAX_RANGE_RESPONSE_CHARS = 2_000_000


def sha1_prefix_and_suffix(prepared_password: str) -> tuple[str, str]:
    # Chỉ dùng SHA-1 để TRA CỨU trong tập digest tương thích;
    # KHÔNG dùng kết quả SHA-1 để lưu password verifier.
    digest = hashlib.sha1(
        prepared_password.encode("utf-8")
    ).hexdigest().upper()
    return digest[:5], digest[5:]


def find_occurrence_count(response: str, wanted_suffix: str) -> int:
    if not isinstance(response, str):
        raise ScreeningUnavailable("Invalid range response")
    if len(response) > MAX_RANGE_RESPONSE_CHARS:
        raise ScreeningUnavailable("Range response is too large")

    matched_count = 0
    for line in response.splitlines():
        suffix, separator, count_text = line.partition(":")
        if (
            separator != ":"
            or len(suffix) != 35
            or any(ch not in HEX for ch in suffix)
            or not count_text.isdecimal()
        ):
            raise ScreeningUnavailable("Malformed range response")

        if suffix.upper() == wanted_suffix:
            matched_count = int(count_text)

    return matched_count


def is_compromised(
    prepared_password: str,
    fetch_range: Callable[[str], str],
) -> bool:
    prefix, suffix = sha1_prefix_and_suffix(prepared_password)
    # fetch_range được tích hợp ở backend, chỉ nhận prefix 5 ký tự.
    try:
        response = fetch_range(prefix)
    except Exception as exc:
        raise ScreeningUnavailable("Range lookup failed") from exc

    return find_occurrence_count(response, suffix) > 0


def fake_range_service_for_test(prefix: str) -> str:
    # Test fixture: giả vờ một mật khẩu cụ thể có trong tập dữ liệu.
    # KHÔNG phải kết quả thực từ bất kỳ dịch vụ nào.
    expected_prefix, expected_suffix = sha1_prefix_and_suffix(
        "password"
    )
    if prefix == expected_prefix:
        return f"{expected_suffix}:42"
    return "A" * 35 + ":0"


assert is_compromised("password", fake_range_service_for_test)
assert not is_compromised(
    "Một mật khẩu thử nghiệm khác",
    fake_range_service_for_test,
)
```

Giải thích:

- Chỉ `prefix` (5 ký tự hex) được truyền vào `fetch_range`. Giá trị mật khẩu và 35 ký tự suffix **không được gửi** trong cơ chế tra cứu minh họa.
- Dịch vụ trả danh sách suffix của một prefix; ứng dụng **so sánh tại chỗ**.
- `COUNT > 0` nghĩa là có kết quả khớp trong dữ liệu trả về; số lượng đó **không phải thước đo entropy** và không xác nhận tài khoản nào đã bị lộ.
- Nếu phản hồi hỏng, quá lớn hoặc lookup thất bại, hàm ném `ScreeningUnavailable` thay vì trả `False` như thể mật khẩu đã qua kiểm tra.
- Với dữ liệu thực, cần kiểm soát TLS, timeout, số lần retry, kích thước phản hồi, cache, chính sách quyền riêng tư và điều khoản sử dụng nguồn. Lớp fetcher cần giới hạn endpoint, tránh SSRF/redirect không mong muốn và không log request chứa bí mật.

**Giới hạn ví dụ:** parser dùng quy tắc `SUFFIX:COUNT` và giới hạn thô để minh họa. Nhà cung cấp có thể thay đổi giao thức, trả header/định dạng khác hoặc thêm dữ liệu padding; trong sản phẩm phải tuân theo tài liệu hiện hành của dịch vụ được chọn. Không dùng đoạn mã demo làm thư viện HTTP production hoàn chỉnh.

## 9. Kết hợp screening với lưu hash Argon2id

Sau khi mật khẩu đã qua kiểm tra, ứng dụng mới nên tạo và lưu verifier mật khẩu. **Không lưu digest SHA-1 của bước range lookup vào bảng tài khoản** và cũng không lưu giá trị mật khẩu chuẩn hóa ở dạng rõ.

Đoạn mã dưới đây nối các hàm ví dụ ở mục 7–8 với `argon2-cffi`. Nó chỉ tập trung vào thứ tự xử lý, không có kết nối CSDL hoặc đăng ký danh tính hoàn chỉnh.

```python
from dataclasses import dataclass

from argon2 import PasswordHasher, Type


class PasswordNotAllowed(Exception):
    pass


@dataclass(frozen=True)
class RegistrationResult:
    password_hash: str
    input_policy: str


hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=65536,  # KiB: ví dụ 64 MiB, phải benchmark
    time_cost=3,
    parallelism=1,
)


def create_password_verifier(password: str, fetch_range) -> RegistrationResult:
    prepared = prepare_password(password)

    if is_locally_blocked(prepared):
        raise PasswordNotAllowed("Choose another password")

    if is_compromised(prepared, fetch_range):
        raise PasswordNotAllowed("Choose another password")

    # Salt ngẫu nhiên do PasswordHasher tạo; không lưu mật khẩu bản rõ.
    return RegistrationResult(
        password_hash=hasher.hash(prepared),
        input_policy="nfc-utf8-v1",
    )


# Chạy với dịch vụ giả, không có network.
try:
    create_password_verifier("password", fake_range_service_for_test)
except PasswordNotAllowed:
    pass  # Phù hợp: mật khẩu bị chặn
else:
    raise AssertionError("Compromised password must be rejected")
```

Ở môi trường thực:

1. **Kiểm tra password input trước KDF** với giới hạn độ dài hợp lý, không cắt ngầm.
2. **Kiểm tra blocklist và nguồn bị lộ** với cùng chuẩn hóa Unicode mà verifier sẽ sử dụng.
3. **Chỉ sau khi có kết quả hợp lệ**, tạo verifier bằng thuật toán password hashing được cấu hình và benchmark.
4. **Lưu CSDL theo giao dịch phù hợp** để tránh tạo tài khoản hoặc thay đổi mật khẩu ở trạng thái chưa được kiểm tra.
5. Dùng token/phiên, xác minh email, chống abuse và rate limiting theo yêu cầu ứng dụng; bước kiểm tra mật khẩu bị lộ không thay thế chúng.

### Phân biệt ba loại dữ liệu

| Loại | Có lưu trong CSDL tài khoản không? | Lý do |
| --- | --- | --- |
| Mật khẩu bản rõ hoặc dạng NFC đã chuẩn hóa | **Không** | Là bí mật trực tiếp của người dùng |
| SHA-1 của mật khẩu dùng để lookup | **Không** | Giá trị tra cứu nhanh, không phải verifier an toàn để chống brute force |
| Argon2id verifier có salt, tham số và hash | **Có**, với quyền truy cập hạn chế | Dùng để xác minh mật khẩu ở lần đăng nhập sau |

## 10. Xử lý khi dịch vụ kiểm tra không sẵn sàng

Hệ thống có thể thất bại ở bước tra cứu vì mất mạng, nhà cung cấp chậm, vượt rate limit hoặc nguồn dữ liệu bị lỗi. Không nên tự coi mọi thất bại là “không có mật khẩu bị lộ”.

Các lựa chọn vận hành cần cân nhắc theo mức rủi ro:

| Chính sách | Hành vi khi không thể kiểm tra | Đánh đổi |
| --- | --- | --- |
| **Không hoàn tất thao tác đặt mật khẩu cho đến khi kiểm tra được** | Trả thông báo dịch vụ tạm thời chưa sẵn sàng, cho thử lại sau | Bảo vệ yêu cầu kiểm tra nhưng ảnh hưởng availability |
| **Dùng cache hoặc blocklist nội bộ đã được phê duyệt** | Tra cứu được bằng nguồn đã lưu có version và thời hạn hiệu lực | Tăng tính sẵn sàng nhưng dữ liệu có thể chưa mới nhất |
| **Cho phép thao tác ở trạng thái chờ kiểm tra** | Không kích hoạt đăng nhập bằng mật khẩu chưa xác minh đủ; hoàn tất sau khi kiểm tra hoặc yêu cầu chọn lại | Phức tạp hơn, phải thiết kế vòng đời trạng thái và bảo vệ phiên |
| **Bỏ qua nguồn lỗi và coi mật khẩu đã đạt** | Đăng ký/đổi mật khẩu bình thường mà không ghi nhận thiếu dữ liệu | Có thể trái chính sách kiểm soát; không nên coi là kiểm tra thành công |

Nếu yêu cầu tổ chức bắt buộc phải sàng lọc tại thời điểm đặt mật khẩu, cách an toàn là **không xác nhận hoàn tất thao tác khi chưa kiểm tra**. Nếu sản phẩm có cơ chế dự phòng được phê duyệt, phải ghi rõ dữ liệu nào được dùng, thời điểm cập nhật và cách bù kiểm tra về sau.

### Giao diện khi có lỗi dịch vụ

Thông báo hữu ích:

> **Hiện chưa thể kiểm tra mật khẩu. Vui lòng thử lại sau.**

Không nói “Mật khẩu của bạn an toàn” khi chưa tra cứu xong. Cũng không nên trả lỗi thư viện, nguyên SHA-1 digest, URL nội bộ hoặc chi tiết secret manager cho frontend.

Retry phải có timeout và backoff giới hạn; không để mỗi request đăng ký tạo hàng chục lần gọi API và gây quá tải dây chuyền. Theo dõi tỷ lệ unavailable, latency, cache hit và lỗi provider để đội vận hành có thể xử lý.

## 11. Trải nghiệm người dùng khi mật khẩu bị chặn

Một thông báo không nên gây xấu hổ, phán xét hoặc làm người dùng đoán “có phải tài khoản cũ của tôi đã bị hack?”.

Ví dụ:

> **Mật khẩu này đã xuất hiện trong dữ liệu bị lộ hoặc quá phổ biến. Hãy chọn một mật khẩu khác chưa từng dùng cho tài khoản khác.**

Thông điệp phải giúp người dùng **chọn lựa mới**, không chỉ “Mật khẩu không đủ mạnh” một cách mơ hồ. Gợi ý password manager sinh mật khẩu riêng hoặc một passphrase dài được tạo từ các lựa chọn ngẫu nhiên.

Nên tránh:

- Nêu tên một vụ rò rỉ hay địa chỉ email liên quan nếu nguồn dữ liệu không chứng minh hoặc người dùng không có quyền biết.
- Hiển thị tần suất xuất hiện như thể đó là xác suất bị hack chính xác.
- Chỉ yêu cầu thêm `!` hoặc đổi `a` thành `@`; biến đổi đơn giản có thể vẫn dễ đoán.
- Buộc người dùng dùng thành phần ký tự tùy tiện nhưng vẫn cho qua mật khẩu đã bị lộ.
- Tự động sửa hoặc thay mật khẩu người dùng nhập.
- Cấm dán vào trường mật khẩu, gây khó dùng password manager.

Nếu chỉ định danh người dùng chưa được xác minh, giao diện nên tránh thông báo tiết lộ thêm thông tin về việc **định danh đã có tài khoản hay chưa**. Bước kiểm tra mật khẩu nên độc lập với việc email đang tồn tại, và luồng đăng ký phải có chính sách chống account enumeration riêng.

## 12. Kiểm tra tài khoản cũ và sự kiện bị lộ sau này

Một mật khẩu có thể không nằm trong danh sách lúc đăng ký nhưng được bổ sung sau một vụ rò rỉ khác. Đó là lý do cần có **cập nhật dữ liệu và chính sách ứng phó**.

### Có thể quét toàn bộ CSDL hash để biết ai dùng mật khẩu bị lộ không?

**Không thể thực hiện tra cứu thông thường trực tiếp bằng password hash đã lưu**. Hash Argon2id/scrypt/bcrypt/PBKDF2 có salt và work factor không phải digest dùng trong nguồn blocklist. Hệ thống không biết mật khẩu gốc, và không nên giải mã hoặc thử đoán mật khẩu người dùng để thực hiện việc này.

Các phương án khả thi:

- Sàng lọc khi người dùng nhập mật khẩu trong luồng **đổi, reset hoặc đăng nhập hợp lệ** theo chính sách và quyền riêng tư đã định, rồi yêu cầu thay mật khẩu nếu bị phát hiện.
- Với dấu hiệu xâm phạm cụ thể, yêu cầu reset cho nhóm tài khoản bị ảnh hưởng theo quy trình ứng phó.
- Dùng thông tin tình báo sự cố ở cấp tài khoản hoặc dịch vụ nếu có căn cứ, nhưng không tự suy ra mật khẩu từ hash.
- Cải thiện bảo vệ MFA, phát hiện đăng nhập bất thường và giới hạn tốc độ.

Trong luồng đăng nhập, khi phát hiện mật khẩu ứng viên vừa được **xác minh đúng nhưng đã bị lộ**, có thể đưa người dùng vào trạng thái bắt buộc đổi mật khẩu trước khi cấp quyền đầy đủ. Phải bảo vệ quy trình đổi mật khẩu bằng MFA hoặc xác minh bổ sung khi thích hợp và tránh làm lộ trạng thái tài khoản cho người chưa được xác thực.

**Nâng cấp tham số hash** là thay đổi khác với kiểm tra mật khẩu bị lộ. Rehash một mật khẩu đã bị lộ bằng Argon2id cost cao hơn **không làm mật khẩu đó trở nên bí mật trở lại**. Người dùng cần chọn một mật khẩu mới nếu bí mật đã bị nhiều bên biết.

## 13. Bảo vệ riêng tư, lưu lượng và nguồn dữ liệu

Mật khẩu vừa nhập là bí mật nhạy cảm. Khi kiểm tra nguồn bên ngoài, cần đánh giá:

- **Vị trí xử lý:** trình duyệt, backend, proxy nội bộ hoặc dịch vụ độc lập; dữ liệu nào được gửi qua mỗi ranh giới.
- **Bảo vệ đường truyền:** TLS, endpoint được cấu hình cố định, kiểm soát redirect, timeout và chính sách outbound.
- **Log và telemetry:** không lưu mật khẩu, bản chuẩn hóa, SHA-1 digest đầy đủ, suffix, token hoặc request body. Prefix có thể được lưu tạm trong cache theo mục đích, nhưng vẫn phải đánh giá liên kết metadata.
- **Caching:** nếu cache phản hồi theo prefix, xác định TTL/version, dung lượng và chính sách cập nhật; không cache theo mật khẩu bản rõ.
- **Nguồn dữ liệu:** provenance, điều khoản sử dụng, tần suất cập nhật, chất lượng và ràng buộc pháp lý/riêng tư của tập mật khẩu.
- **Khả năng chống abuse:** giới hạn số lần tra cứu và lượng request đăng ký, không tạo endpoint cho phép bên ngoài dùng dịch vụ của bạn làm password-check oracle không kiểm soát.
- **An toàn vận hành:** xử lý nguồn lỗi, response hỏng, phản hồi quá lớn, giới hạn đồng thời và quan sát latency.

Nếu phải lưu một bản snapshot blocklist nội bộ, hãy bảo vệ quá trình tải và cập nhật khỏi dữ liệu độc hại, kiểm tra integrity theo cơ chế phù hợp và tránh đưa dữ liệu đó vào các hệ thống log công khai. Bản thân danh sách mật khẩu đã lộ không phải dữ liệu mà ứng dụng nên hiển thị hoặc phát tán lại cho người dùng.

## 14. Những lỗi triển khai thường gặp

| Sai lầm | Vì sao nguy hiểm hoặc thiếu chính xác? | Cách sửa |
| --- | --- | --- |
| Dùng `SHA1(password)` làm hash lưu trong CSDL vì đã có SHA-1 tra cứu | SHA-1 quá nhanh, không có salt/work factor cho password hashing | Chỉ dùng SHA-1 theo giao thức lookup; lưu Argon2id/scrypt/bcrypt/PBKDF2 |
| Gửi mật khẩu bản rõ hoặc toàn bộ SHA-1 digest đến API range không cần thiết | Tăng thông tin bí mật chia sẻ và rủi ro telemetry | Chỉ gửi prefix theo giao thức, hoặc dùng blocklist nội bộ |
| Tin rằng k-anonymity che mọi thông tin | Metadata mạng và prefix vẫn có thể bị quan sát | Đánh giá quyền riêng tư, proxy/caching và ranh giới tin cậy |
| Khi API lỗi, coi trả về `False` = “không bị lộ” | Bỏ qua bước kiểm tra mà không ghi nhận | Phân biệt **không tìm thấy** và **không thể kiểm tra** |
| Sàng lọc sau khi đã lưu và kích hoạt mật khẩu mới | Có cửa sổ tài khoản dùng mật khẩu đã bị chặn | Kiểm tra trước khi xác nhận thao tác; transaction phù hợp |
| Chỉ kiểm tra khi đăng ký, bỏ qua đổi/reset | Mật khẩu mới trong các luồng khác có thể bị lộ | Áp dụng cùng chính sách khi mọi mật khẩu mới được đặt |
| Ghi password hoặc SHA-1 digest đầy đủ vào log để debug | Tạo nguồn rò rỉ thứ cấp | Log metadata/trạng thái đã lọc, không lưu bí mật tra cứu |
| Xem “không tìm thấy” là chứng nhận mạnh | Blocklist không bao phủ mọi bí mật bị lộ | Kết hợp entropy, mật khẩu riêng, MFA và password hashing |
| Chuyển chữ thường/xóa dấu trước lookup nhưng hash chuỗi gốc | Tra cứu và bí mật lưu có ý nghĩa không nhất quán | Dùng một chính sách đầu vào có phiên bản, áp dụng đồng bộ |
| Chỉ ép thêm ký tự đặc biệt khi mật khẩu bị chặn | Có thể tạo biến thể cũng dễ đoán | Khuyến khích mật khẩu hoàn toàn mới hoặc random passphrase |
| Tự quét mật khẩu gốc từ CSDL Argon2id | Không có mật khẩu bản rõ; thử đoán làm tăng rủi ro | Chỉ sàng lọc khi nhận mật khẩu hợp lệ hoặc yêu cầu reset |
| Trả nguyên dữ liệu nguồn rò rỉ cho người dùng | Tiết lộ thông tin không cần thiết, có thể trái chính sách | Thông báo ngắn gọn rằng mật khẩu cần được thay |

## 15. Kiểm thử toàn bộ quy trình đăng ký

| Ca kiểm thử | Kết quả cần đạt |
| --- | --- |
| Mật khẩu có trong blocklist cục bộ | Bị từ chối trước khi tạo hash/verifier |
| Mật khẩu có trong phản hồi range với `COUNT > 0` | Bị từ chối, không ghi mật khẩu vào log |
| Không tìm thấy trong tập dữ liệu | Được tiếp tục nếu qua các chính sách khác; không khẳng định “chắc chắn an toàn” |
| Endpoint range timeout hoặc trả dữ liệu sai định dạng | Trạng thái `UNAVAILABLE` riêng; không coi là kết quả âm tính |
| Dùng prefix đúng nhưng suffix khác | Không bị chặn chỉ vì có các mật khẩu khác cùng prefix |
| Mật khẩu Unicode dựng sẵn và dạng kết hợp theo chính sách NFC | Bước tra cứu và tạo verifier dùng cùng chuỗi sau chuẩn hóa |
| Mật khẩu chứa khoảng trắng đầu/cuối | Không tự trim nếu chính sách không cho phép |
| Mật khẩu vượt giới hạn byte | Từ chối đầu vào có kiểm soát; không cắt ngầm |
| Hai lần tạo verifier với cùng mật khẩu không bị chặn | Hash khác nhau nhờ salt ngẫu nhiên riêng |
| Tập blocklist được cập nhật | Dịch vụ đọc phiên bản mới theo quy trình cập nhật |
| Thử đăng ký liên tục bằng bot | Rate limiting, giới hạn concurrency và không log bí mật |
| Đổi mật khẩu với kết quả `COMPROMISED` | Mật khẩu cũ không bị ghi đè; yêu cầu chọn mật khẩu mới |
| Reset mật khẩu khi nguồn tra cứu không sẵn sàng | Không đánh dấu kiểm tra thành công; xử lý theo chính sách fallback |
| Đăng nhập một tài khoản đã tồn tại | Password verify dùng Argon2id/hash cũ, không dùng SHA-1 lookup thay thế |
| Quan sát telemetry và HTTP logs | Không có password, SHA-1 digest đầy đủ, suffix, salt/hash không cần thiết |

### Kiểm thử bằng dữ liệu giả, không dùng mật khẩu khách hàng

Nên dùng một **fake range provider** kiểm soát được prefix, suffix, số lượng giả và các lỗi có chủ đích. Không dùng mật khẩu thực hoặc dump production để viết unit test. Với tích hợp thực, kiểm thử trong môi trường staging, kiểm soát quyền truy cập, xác minh tính tương thích giao thức và tuân thủ điều khoản dịch vụ.

Để kiểm tra khả năng xử lý lỗi, mô phỏng: HTTP timeout, rate limit của nhà cung cấp, phản hồi rỗng, dòng sai định dạng, body quá lớn và nhiều yêu cầu đồng thời. Để kiểm tra không rò rỉ, rà soát cả HTTP access logs, exception monitoring, analytics của frontend, session replay và công cụ ghi lại request body.

## 16. Bài tập tình huống

### Tình huống A — Kiểm tra “đạt” nhưng mật khẩu vẫn yếu

Một người đăng ký với một mật khẩu rất ngắn, dễ đoán nhưng không có trong danh sách bị lộ đang dùng. Đội phát triển hiển thị “Mật khẩu của bạn hoàn toàn an toàn”.

**Câu hỏi:** Có nên đưa ra kết luận đó không?

**Gợi ý:** Không. Tra cứu âm tính chỉ cho biết không tìm thấy trong tập dữ liệu đã kiểm tra. Cần đánh giá chính sách độ dài, khả năng đoán, password manager và các lớp bảo vệ khác; tránh lời hứa không có căn cứ.

### Tình huống B — Dùng SHA-1 sai chỗ

Ứng dụng tính SHA-1 của mật khẩu để tra cứu và sau đó lưu chính giá trị SHA-1 đó trong bảng người dùng, vì “đã có hash rồi”.

**Câu hỏi:** Điều gì sai?

**Gợi ý:** SHA-1 tra cứu là một chỉ mục nhanh, không có cơ chế password hashing chuyên dụng. Khi CSDL lộ, đối thủ có thể thử mật khẩu rất nhanh. Cần tạo verifier Argon2id/scrypt/bcrypt/PBKDF2 với salt riêng và work factor thích hợp.

### Tình huống C — API range lỗi nhưng vẫn hoàn tất đăng ký

Đường truyền đến nguồn kiểm tra bị lỗi. Backend bắt exception, trả `is_compromised = False` và cho người dùng hoàn tất đặt mật khẩu.

**Câu hỏi:** Vì sao đây là lỗi chính sách?

**Gợi ý:** “Không thể kiểm tra” khác “không có kết quả khớp”. Cần đánh dấu trạng thái unavailable, sử dụng fallback đã được phê duyệt hoặc tạm dừng hoàn tất đặt mật khẩu, không báo rằng bước kiểm tra đã đạt.

### Tình huống D — k-anonymity bị hiểu quá mức

Nhóm phát triển cho rằng vì chỉ gửi 5 ký tự hex của SHA-1 nên không nhà cung cấp nào có thể thu được thông tin liên quan người dùng.

**Câu hỏi:** Điều gì cần xem xét thêm?

**Gợi ý:** Prefix, thời điểm và nguồn mạng vẫn có thể bị quan sát. Cần đánh giá khả năng liên kết metadata, cache/proxy, quyền riêng tư và rủi ro gửi từ client trực tiếp.

### Tình huống E — Cập nhật danh sách sau khi đăng ký

Một mật khẩu đã được chấp nhận hôm trước, nhưng hôm nay nguồn mới ghi nhận nó trong tập bị lộ. CSDL chỉ lưu hash Argon2id với salt.

**Câu hỏi:** Có thể biết ngay tất cả tài khoản dùng mật khẩu ấy chỉ từ hash đang lưu không?

**Gợi ý:** Không thể tra cứu trực tiếp bằng salt-hash như với SHA-1 của mật khẩu gốc. Phải dựa vào luồng xác minh khi người dùng nhập lại bí mật, quy trình đặt lại mật khẩu hoặc thông tin sự cố riêng phù hợp; không tự lưu mật khẩu bản rõ để tiện quét.

### Tình huống F — Thông báo vô tình làm người dùng tái sử dụng mật khẩu

Giao diện từ chối mật khẩu bị lộ rồi gợi ý “thêm 2026! vào cuối để tiếp tục”. Người dùng làm đúng như vậy.

**Câu hỏi:** Gợi ý có tốt không?

**Gợi ý:** Không. Biến đổi đơn giản trên mật khẩu cũ thường dễ đoán. Hãy hướng dẫn tạo **một mật khẩu hoàn toàn mới, riêng cho dịch vụ**, ưu tiên password manager hoặc passphrase được sinh ngẫu nhiên.

## 17. Checklist đưa vào sản phẩm

1. **Xác định chính sách:** những loại mật khẩu nào bị từ chối, nguồn dữ liệu nào đáng tin, phạm vi và tần suất cập nhật.
2. **Áp dụng đúng điểm đặt mật khẩu:** đăng ký, đổi và reset; không chỉ kiểm tra khi người dùng đăng nhập.
3. **Bảo vệ input:** cho phép mật khẩu Unicode theo chính sách nhất quán; kiểm tra byte limit và không cắt/trim tùy tiện.
4. **Chọn mô hình tra cứu:** cục bộ, range lookup có kiểm soát hoặc dịch vụ nội bộ; đánh giá riêng tư và metadata.
5. **Không gửi bí mật ra ngoài:** không gửi mật khẩu bản rõ hoặc toàn digest khi giao thức chỉ cần prefix.
6. **Phân biệt trạng thái rõ ràng:** `COMPROMISED`, `NOT_FOUND`, `UNAVAILABLE`; không biến timeout thành kết quả âm tính.
7. **Đảm bảo thứ tự xử lý:** chỉ lưu verifier sau khi kiểm tra được hoàn tất theo chính sách; không tạo trạng thái đăng nhập bằng mật khẩu chưa đạt.
8. **Hash đúng cách:** Argon2id hoặc thuật toán password hashing phù hợp với salt riêng, chi phí benchmark, metadata để verify/rehash.
9. **Thông báo hữu ích:** yêu cầu chọn mật khẩu mới, khuyến khích password manager, không gợi ý biến thể dự đoán được.
10. **Bảo vệ luồng đăng nhập:** TLS, rate limiting, MFA, phiên và khôi phục tài khoản; không coi blocklist là lớp bảo mật duy nhất.
11. **Không tạo kho bí mật mới:** loại bỏ password và digest tra cứu đầy đủ khỏi log, telemetry, cache trái phép, crash dump và công cụ debug.
12. **Vận hành có giới hạn:** timeout, retry/backoff, cache phù hợp, kiểm soát lưu lượng, cập nhật dữ liệu và giám sát nguồn kiểm tra.
13. **Bảo vệ dữ liệu cũ:** chỉ sàng lọc khi có mật khẩu người dùng nhập hợp lệ hoặc sự kiện ứng phó phù hợp; không cố đảo ngược password hash.
14. **Kiểm thử nhiều đường:** nguồn có kết quả, không có kết quả, lỗi, Unicode, chuyển đổi hash, lộ metadata và điều kiện tải đỉnh.

**Kiểm tra mật khẩu bị lộ làm giảm khả năng người dùng bắt đầu với một bí mật mà đối thủ đã biết hoặc rất dễ đoán.** Nó phải được tích hợp theo cách không làm lộ chính mật khẩu được kiểm tra: dùng blocklist nội bộ hoặc cơ chế tra cứu hạn chế thông tin, xử lý lỗi có chủ đích và không lưu kết quả SHA-1 của bước tra cứu làm password verifier. Sau bước này, hệ thống vẫn cần salt ngẫu nhiên riêng, thuật toán password hashing như Argon2id với chi phí phù hợp, khả năng nâng cấp hash và những lớp bảo vệ đăng nhập độc lập.
