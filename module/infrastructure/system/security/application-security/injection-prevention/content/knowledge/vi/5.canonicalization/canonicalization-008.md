# Canonical email: chuẩn hóa địa chỉ email an toàn

## 1. Canonical email là gì?

**Canonicalization** là quá trình đưa nhiều cách biểu diễn của một giá trị về một biểu diễn nhất quán theo **quy tắc tương đương đã định nghĩa**. Với địa chỉ email, ứng dụng có thể muốn chuẩn hóa để tìm tài khoản, kiểm tra trùng lặp, quản lý lời mời, giới hạn yêu cầu hoặc so khớp dữ liệu giữa nhiều hệ thống.

Ví dụ người dùng nhập:

~~~text
Alice.Sales+News@Example.COM
~~~

Phần domain `Example.COM` có thể được biểu diễn dưới dạng `example.com` vì tên miền DNS không phân biệt chữ hoa và chữ thường. Nhưng không được mặc định đổi phần trước ký tự `@` thành chữ thường, xóa dấu chấm hoặc bỏ đoạn `+News`. Cách máy chủ thư xử lý phần **local-part** tùy nhà cung cấp và cấu hình, trong khi việc thay đổi local-part có thể làm hai địa chỉ khác nhau bị ứng dụng xem thành một.

**Canonical email** không có một thuật toán phổ quát đảm bảo hai chuỗi nhận cùng thư hoặc thuộc cùng một người. Kết quả phụ thuộc **mục đích sử dụng**: tra cứu tài khoản, gửi thư, chống trùng lặp, xử lý alias của một nhà cung cấp cụ thể hay đánh giá domain.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, chương **Canonicalization** nhấn mạnh hệ quả bảo mật của việc các tầng có cách hiểu dữ liệu khác nhau. Canonical email giúp giảm sai lệch so khớp nếu được thiết kế đúng, nhưng nếu chuẩn hóa quá mức, hoặc validator và nơi sử dụng hiểu chuỗi khác nhau, hệ thống có thể gặp lỗi liên kết tài khoản, bỏ qua giới hạn, vượt kiểm tra quyền và thậm chí dẫn đến chiếm quyền tài khoản. Đồng thời, địa chỉ email đã chuẩn hóa **vẫn là dữ liệu không tin cậy** khi đi vào SQL/NoSQL, LDAP, XPath, shell, template, HTML hay tác nhân AI.

Sau bài này, bạn có thể:

1. Phân biệt định dạng địa chỉ, local-part, domain, display name và đường gửi thư.
2. Chỉ ra phép chuẩn hóa nào có cơ sở kỹ thuật chung, phép nào chỉ an toàn khi biết chính sách nhà cung cấp.
3. Thiết kế hàm tạo **lookup key** có hợp đồng ổn định, không tự ý gộp địa chỉ.
4. Xác định điểm có thể phát sinh account collision, authorization bypass và injection ở những sink khác nhau.
5. Đưa ra chiến lược kiểm thử, di chuyển dữ liệu và kiểm soát quyền khi thay đổi chính sách canonicalization.

## 2. Cấu trúc địa chỉ và ranh giới cần tôn trọng

Trong biểu diễn quen thuộc, một mailbox có dạng:

~~~text
local-part@domain
~~~

| Thành phần | Ví dụ | Ý nghĩa bảo mật |
| --- | --- | --- |
| **Local-part** | `Alice.Sales+News` | Do hệ thống nhận thư tại domain quyết định ý nghĩa; không thể suy ra quy tắc alias chung |
| **Domain** | `Example.COM` | Tên miền cần được phân tích, xác thực và chuẩn hóa nhất quán; phần chữ ASCII không phân biệt hoa/thường |
| **Display name** | `Alice from Support` | Tên hiển thị, không phải định danh mailbox; có thể chứa nội dung lừa đảo hoặc XSS khi render |
| **Địa chỉ dạng header** | `Alice <alice@example.com>` | Cú pháp header phức tạp hơn một ô nhập mailbox; không nên tự động chấp nhận ở form chỉ yêu cầu email |
| **Địa chỉ Unicode** | `người.dùng@ví-dụ.example` | Có thể cần SMTPUTF8 cho local-part và IDNA cho domain; hỗ trợ không đồng đều giữa các hệ thống |
| **Định danh tài khoản nội bộ** | `user_id=8721` | Nên là khóa bất biến do server quản lý, tách khỏi địa chỉ email có thể thay đổi |

**Local-part:** Trong mô hình SMTP truyền thống, local-part về nguyên tắc có thể phân biệt hoa/thường theo hệ thống nhận, dù nhiều nhà cung cấp lớn vận hành theo cách không phân biệt hoa/thường. Một số địa chỉ hợp lệ còn dùng dấu nháy hoặc các ký tự đặc biệt; vì vậy các ví dụ regex rút gọn chỉ mô tả **tập địa chỉ được ứng dụng chọn hỗ trợ**, không phải toàn bộ chuẩn email.

**Domain:** So sánh tên miền ASCII theo cách không phân biệt hoa/thường là hợp lý; nếu hỗ trợ tên miền quốc tế hóa, cần dùng một thư viện IDNA phù hợp với chính sách đăng ký/giải mã và lưu cùng một dạng so sánh đã quy định. Không dùng những phép thay ký tự Unicode tự chế để “biến giống chữ ASCII” thành một domain khác.

**Display name:** Ví dụ chuỗi `"Admin Support" <user@example.com>` xuất hiện trong email header. Ở form đăng ký tài khoản, thường chỉ nên nhận mailbox đơn lẻ theo hợp đồng, và lưu tên hiển thị thành trường riêng. Việc parse một header email tổng quát bằng phép tách chuỗi thô dễ tạo ra các cách hiểu khác nhau giữa frontend, backend và thư viện gửi mail.

## 3. Không đồng nhất biểu diễn, địa chỉ nhận thư và danh tính người dùng

Ba câu hỏi sau thường bị gộp thành một:

- **Biểu diễn có tương đương không?** Ví dụ `Alice@EXAMPLE.COM` và `Alice@example.com` có cùng local-part và domain khi so sánh domain không phân biệt hoa/thường.
- **Có chuyển đến cùng mailbox không?** Nhà cung cấp có thể hỗ trợ alias, bỏ qua dấu chấm hoặc không phân biệt chữ hoa trong local-part; điều này không phải quy tắc áp dụng cho mọi domain.
- **Có thuộc cùng người dùng hệ thống không?** Ngay cả khi hai địa chỉ chuyển đến cùng mailbox, ứng dụng vẫn cần chính sách liên kết account, bằng chứng kiểm soát mailbox và quyết định của chủ tài khoản.

Trong hệ thống authentication, **email không nên được coi là bằng chứng duy nhất về quyền sở hữu tài khoản**. Quyền đăng nhập và thay đổi email dựa trên quy trình xác thực, phiên/credential, cơ chế xác minh hộp thư và ràng buộc định danh nội bộ.

Một bảng minh họa:

| Chuỗi A | Chuỗi B | Có thể kết luận chung | Điều không nên suy ra |
| --- | --- | --- | --- |
| `user@EXAMPLE.COM` | `user@example.com` | Domain ASCII tương đương khi so sánh | Không cần kiểm tra quyền sở hữu mailbox |
| `Alice@example.com` | `alice@example.com` | Cùng domain, local-part khác chữ hoa/thường | Chắc chắn cùng mailbox trên mọi hệ thống |
| `first.last@some-domain.example` | `firstlast@some-domain.example` | Hai địa chỉ có cú pháp khác nhau | Dấu chấm luôn được bỏ qua |
| `buyer+promo@example.com` | `buyer@example.com` | Có thể là alias ở một số hệ thống | Phần sau dấu cộng luôn có thể bỏ |
| `paypaI@example.com` | `paypal@example.com` | Hai chuỗi hiển thị có thể dễ nhầm chữ `I` với `l` | Chúng là cùng một địa chỉ |
| `büro@company.example` | `büro@company.example` | Có thể giống nhau khi nhìn; mã Unicode có thể khác nhau | Chuẩn hóa Unicode toàn cục là an toàn cho mọi local-part |

Dòng cuối minh họa chuỗi Unicode có thể được biểu diễn bằng ký tự dựng sẵn hoặc ký tự kết hợp. Cách máy chủ đích xử lý Unicode local-part có thể khác chính sách tra cứu của ứng dụng; một phép chuẩn hóa Unicode chỉ an toàn khi **hợp đồng hỗ trợ địa chỉ quốc tế hóa** và thư viện gửi/nhận có cách xử lý tương thích.

## 4. Những quy tắc canonicalization thường gặp

### 4.1. Loại bỏ khoảng trắng ngoài trường theo chính sách UI

Một form có thể quyết định bỏ dấu cách hoặc tab ở **đầu/cuối ô nhập** trước khi kiểm tra, để xử lý thao tác copy/paste. Quy tắc này phải được công bố và áp dụng đồng nhất. Không dùng `trim()` tùy tiện nếu hệ thống cố gắng hỗ trợ local-part có trích dẫn đặc biệt, vì các trường hợp ấy có thể mang khoảng trắng với ngữ nghĩa cụ thể.

Điểm quan trọng là **không âm thầm xóa khoảng trắng trong local-part**, không bỏ ký tự điều khiển rồi dùng kết quả như thể chưa có vấn đề. Đối với input form hỗ trợ mailbox phổ thông, có thể từ chối control characters, newline và địa chỉ dạng header ngay từ đầu.

### 4.2. Chuẩn hóa domain

Với domain ASCII thông thường:

~~~text
Input:        account@EXAMPLE.COM
Lookup key:   account@example.com
~~~

Phần local-part vẫn là `account`. Với domain quốc tế hóa, một tên miền Unicode có thể có dạng **A-label** dùng ASCII Punycode (`xn--...`) và **U-label** dùng Unicode. Ứng dụng cần chọn một representation ổn định để lookup, dùng thư viện IDNA được cập nhật, đồng thời xác định rõ chính sách với tên miền không hợp lệ, dấu chấm cuối, ký tự phân cách Unicode, normalization và các khác biệt giữa IDNA2008/UTS #46 khi phù hợp.

Không tự suy luận rằng Unicode NFKC/casefold toàn bộ mailbox sẽ tạo ra địa chỉ gửi thư tương đương. NFKC có thể biến các ký tự compatibility thành ký tự khác và vô tình gộp những tên khác nhau.

### 4.3. Bảo toàn local-part theo mặc định

Một chính sách so khớp bảo thủ cho ứng dụng đa nhà cung cấp là:

- Giữ nguyên **chữ hoa/thường của local-part**, các dấu chấm và dấu cộng.
- Chỉ canonicalize domain theo quy tắc đã quy định.
- Không tự đoán alias dựa trên cách một nhà cung cấp nổi tiếng xử lý email.
- Nếu muốn hỗ trợ alias hoặc local-part không phân biệt hoa/thường, cần **quy tắc chính thức, phạm vi domain cụ thể và quy trình kiểm chứng danh tính**.

Lý do: quy tắc phân phối thư của một domain là quyền của hệ thống nhận. Ứng dụng bên ngoài không có cơ sở để biến hai local-part thành cùng mailbox chỉ vì chúng trông giống nhau.

### 4.4. Plus addressing và dot folding là chính sách của provider

Một số nhà cung cấp hỗ trợ **plus addressing** để tạo nhãn cho thư, chẳng hạn `person+invoices@provider.example`. Một số dịch vụ có thể bỏ qua dấu chấm trong tên mailbox cá nhân. Nhưng:

- Không phải domain nào cũng hỗ trợ `+tag`.
- Không phải domain nào cũng coi dấu chấm trong local-part là không có nghĩa.
- Chính sách có thể khác giữa tài khoản cá nhân, doanh nghiệp và domain tùy chỉnh.
- Cùng một chuỗi địa chỉ có thể được chuyển tiếp hoặc định tuyến theo cấu hình riêng.
- Việc gộp alias dùng cho chống lạm dụng có thể được thực hiện như **tín hiệu rủi ro**, nhưng không được biến thành bằng chứng tự động rằng hai tài khoản do một người sở hữu.

**Không được** viết thuật toán toàn hệ thống kiểu `email.lower().replace(".", "").split("+")[0]` để làm khóa danh tính. Thuật toán đó còn làm hỏng phần domain vì dấu chấm trong domain là dấu phân cấp.

### 4.5. Không tự động decode hoặc biến đổi nhiều lần

Một ô input nhận mailbox thường không có lý do để **URL-decode** hay **HTML-unescape** địa chỉ một cách tùy tiện. Chuỗi dạng `%40` có ý nghĩa trong URL encoding chỉ khi nằm ở ngữ cảnh URL tương ứng. Nếu validator kiểm tra trước decode còn sink dùng sau decode, ứng dụng có thể tạo **canonicalization mismatch**.

Tương tự, hai lần decode hoặc nhiều bước normalize khác nhau giữa WAF, API gateway, backend và database có thể làm giá trị mà mỗi tầng hiểu là “cùng địa chỉ” trở nên bất nhất. Hãy đặt quy tắc chuyển đổi ở một vị trí có chủ đích và dùng **giá trị đã được kiểm tra cuối cùng** cho thao tác tiếp theo.

## 5. Xác định hợp đồng canonical email theo mục đích

Nên phân biệt các sản phẩm dữ liệu sau:

| Trường | Mục đích | Quy tắc đề xuất |
| --- | --- | --- |
| `email_input` | Ghi nhận giá trị người dùng gửi | Giữ bản gốc khi có mục đích audit và tuân thủ chính sách lưu trữ dữ liệu |
| `email_routing` | Địa chỉ dùng gửi thông điệp | Được parser/validator hỗ trợ; không xóa local-part theo suy đoán |
| `email_lookup_key` | Tra cứu/unique theo chính sách hệ thống | Domain chuẩn hóa, local-part bảo toàn mặc định, thuật toán được version |
| `email_verified_at` | Bằng chứng gần nhất đã xác minh mailbox | Chỉ ghi khi token/code xác minh đúng trong quy trình được phép |
| `user_id` | Định danh tài khoản nội bộ | Khóa bất biến do hệ thống tạo, dùng cho foreign key và authorization |
| `email_display` | Chuỗi hiển thị cho con người | Escape theo ngữ cảnh UI; có thể khác lookup representation |

Tùy kiến trúc, không nhất thiết tạo đủ tất cả các cột riêng. Quan trọng là không dùng một chuỗi email vừa làm **định danh tài khoản bất biến**, vừa làm địa chỉ nhận thư và bằng chứng quyền sở hữu.

Một đặc tả lookup key nên nêu rõ:

1. Input nào được hỗ trợ: mailbox ASCII đơn giản, địa chỉ Unicode đầy đủ hay header mailbox phức tạp?
2. Có trim khoảng trắng nào, ký tự điều khiển nào bị từ chối?
3. Phần domain được parse/IDNA normalize ra sao và lưu ở A-label hay U-label?
4. Local-part giữ nguyên, chuẩn hóa NFC theo hợp đồng hay áp dụng alias theo domain nào?
5. Khi hai input tạo cùng key, đó là **unique constraint** hay chỉ tín hiệu chống abuse?
6. Khi thay đổi thuật toán, có chiến lược version/migration và kiểm tra collision không?
7. Các tầng xác thực, recovery, invitation, mail delivery và quản trị account dùng key nào?

**Một phép canonicalization tốt phải ổn định và có thể giải thích**, đồng thời tránh mất thông tin mà luồng gửi thư hoặc nhà cung cấp có thể cần.

## 6. Ví dụ Python: lookup key bảo thủ cho tập email ASCII giới hạn

Đoạn mã dưới đây là **ví dụ về một chính sách ứng dụng có chủ đích**, chỉ chấp nhận mailbox ASCII dạng `local@domain` phổ thông với local-part gồm chữ, số, dấu chấm, gạch dưới, cộng hoặc gạch nối. Nó không phải trình kiểm tra đầy đủ chuẩn RFC, không hỗ trợ quoted local-parts, các ký tự hợp lệ khác, EAI/SMTPUTF8 hoặc tên miền IDN Unicode. Nếu cần hỗ trợ rộng hơn, hãy dùng thư viện chuyên dụng cho email và IDNA được kiểm chứng, cấu hình chính sách rõ ràng.

~~~python
import re

LOCAL_PATTERN = re.compile(r"[A-Za-z0-9_+-]+(?:\.[A-Za-z0-9_+-]+)*\Z")
LABEL_PATTERN = re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\Z"
)

def canonical_email_ascii_subset(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Email must be a string")

    # Quy tắc giao diện: cho phép bỏ space/tab ở hai đầu ô nhập.
    if len(value) > 512:
        raise ValueError("Input too long")
    candidate = value.strip(" \t")
    if not candidate.isascii():
        raise ValueError("ASCII-only mailbox policy")
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in candidate):
        raise ValueError("Control/whitespace not allowed")

    # Chỉ hỗ trợ dạng mailbox đơn, không nhận display-name header.
    if candidate.count("@") != 1:
        raise ValueError("Expected one @")
    local, domain = candidate.split("@", 1)

    if not (1 <= len(local.encode("ascii")) <= 64):
        raise ValueError("Invalid local length")
    if LOCAL_PATTERN.fullmatch(local) is None:
        raise ValueError("Unsupported local syntax")

    if not (1 <= len(domain) <= 253) or "." not in domain:
        raise ValueError("Invalid domain length or structure")
    labels = domain.split(".")
    if any(LABEL_PATTERN.fullmatch(label) is None for label in labels):
        raise ValueError("Invalid ASCII domain label")

    lookup_key = local + "@" + domain.lower()
    if len(lookup_key.encode("ascii")) > 254:
        raise ValueError("Mailbox too long")
    return lookup_key
~~~

Ví dụ sử dụng:

~~~python
assert (
    canonical_email_ascii_subset(" Alice.Sales+News@Example.COM ")
    == "Alice.Sales+News@example.com"
)
assert (
    canonical_email_ascii_subset("Alice@example.com")
    != canonical_email_ascii_subset("alice@example.com")
)
assert (
    canonical_email_ascii_subset("john.smith+tag@example.com")
    != canonical_email_ascii_subset("johnsmith@example.com")
)

for invalid in (
    "john..smith@example.com",
    "user@-bad.example",
    "user@example.com\r\nBcc: other@example.com",
    "Display Name <user@example.com>",
):
    try:
        canonical_email_ascii_subset(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError(f"Unexpected acceptance: {invalid!r}")
~~~

Điểm quan trọng của ví dụ:

- **Giữ nguyên local-part**: `Alice.Sales+News` không bị đổi chữ thường, xóa dấu chấm hoặc bỏ `+News`.
- **Chỉ đổi domain ASCII sang lowercase** để so sánh nhất quán.
- **Từ chối CR/LF và địa chỉ dạng header** trong ô chỉ được phép nhập mailbox, giảm bề mặt gây header injection ở các bước sau.
- **Kiểu và chiều dài rõ ràng**: code không nhận object/array hay chuỗi rất dài từ JSON request.
- **Không tự tuyên bố hỗ trợ mọi địa chỉ hợp lệ**: các giới hạn regex là **chính sách hỗ trợ** của ví dụ. Mailbox hợp lệ về chuẩn vẫn có thể không được chấp nhận, vì vậy production cần quy định UX và quy trình xử lý trường hợp ngoại lệ.

Giới hạn độ dài, cách nhận local-part và domain phải theo giao thức/thư viện gửi thư cũng như yêu cầu sản phẩm cụ thể. Các giới hạn octet của SMTP không tương đương với đếm ký tự Unicode, do đó ứng dụng có SMTPUTF8 cần kiểm tra theo đúng biểu diễn mà thư viện giao vận sẽ gửi.

### 6.1. Vì sao không dùng hàm đơn giản `lower()` cho cả chuỗi?

Ví dụ:

~~~python
# Không nên dùng làm quy tắc chung cho mọi mailbox.
email_key = submitted_email.lower()
~~~

Nó đổi cả local-part từ `Alice` thành `alice`, làm mất sự phân biệt có thể quan trọng đối với domain đích. Phần lớn nhà cung cấp phổ biến không phân biệt case trong thực tiễn không có nghĩa mọi domain đều vậy.

Với một **tập domain do chính tổ chức kiểm soát**, bạn có thể định nghĩa local-part case-insensitive sau khi xác minh chính sách mail server và bảo đảm không có mailbox phân biệt case. Quy tắc đó cần có phạm vi domain, version và kế hoạch xử lý va chạm, thay vì áp cho toàn internet.

### 6.2. Hỗ trợ Unicode và IDNA phải là quyết định riêng

Để hỗ trợ `local@tên-miền-quốc-tế`, ứng dụng cần parser/validator có hỗ trợ IDNA phù hợp và phải xác định phiên bản/chế độ xử lý Unicode. Để hỗ trợ `người.dùng@domain` với Unicode local-part, đường gửi thư phải hỗ trợ SMTPUTF8 và các thành phần downstream phải giữ đúng biểu diễn.

Quy tắc nên được xem xét:

- Phần domain: so khớp qua **representation canonical theo IDNA policy**, thường là A-label lowercase.
- Phần local: giữ nguyên theo chính sách delivery; nếu áp dụng Unicode normalization, cần xác minh liệu mailbox đích có coi các biểu diễn đó như nhau hay không.
- Không tự làm `casefold()` hoặc `NFKC` cho toàn bộ địa chỉ rồi dùng kết quả làm chứng cứ duy nhất về chủ sở hữu.
- Xác minh khả năng gửi thư với nhà cung cấp giao vận đang sử dụng, không chỉ việc thư viện parse chấp nhận.
- Giữ khả năng hiển thị bản gốc an toàn để người dùng kiểm tra địa chỉ, hạn chế rủi ro homograph/phishing.

## 7. Canonicalization và injection liên quan với nhau thế nào?

**Canonicalization sai có thể tạo ra giá trị khác với giá trị đã được validate**, còn injection xảy ra khi giá trị đưa vào bộ diễn giải bị nâng thành cú pháp lệnh, truy vấn hoặc chỉ dẫn. Hai vấn đề thường phối hợp nhưng cần phân biệt về nguyên nhân và cách sửa.

Ví dụ một service kiểm tra đầu vào chứa không có ký tự `@` thứ hai, sau đó lại URL-decode input trước khi ghép vào SQL. Validator và sink đã nhìn thấy **hai biểu diễn khác nhau**. Điều này mở ra cơ hội vượt giới hạn định dạng hoặc logic, nhưng việc chống SQL injection vẫn phải thực hiện bằng **parameterized query**, kể cả khi canonicalization đã đúng.

| Sink sử dụng email | Nguy cơ nếu dùng sai | Bảo vệ đúng ngữ cảnh |
| --- | --- | --- |
| **SQL** | Ghép lookup key vào câu truy vấn gây SQL injection | Query tham số hóa; kiểm tra quyền theo `user_id`/tenant |
| **NoSQL** | Nhận object hoặc filter từ request thay vì một string email | Strict schema; server xây query với scalar đã validate |
| **LDAP** | Ghép email vào LDAP filter hoặc DN làm đổi điều kiện | Escape đúng LDAP filter/DN context; giới hạn quyền tra cứu |
| **XPath** | Ghép email vào biểu thức XPath làm thay đổi tập kết quả | Binding/variable theo engine; không nhận expression tùy ý |
| **Shell** | Dùng email trong chuỗi shell để chạy lệnh gửi/kiểm tra | API gửi thư hoặc argument array, không qua shell; allowlist option |
| **HTML/DOM** | Hiển thị email/display name từ input bằng HTML thô gây XSS | Output encoding hoặc `textContent`; sanitizer nếu cần rich HTML |
| **Template** | Biên dịch email/display name làm template source | Template cố định; email là data variable, autoescaping đúng context |
| **Email header** | Chèn CR/LF hoặc cả header field qua phép ghép chuỗi | Mail API có kiểm tra địa chỉ và header; không nối raw header |
| **LLM/agent** | Dùng display name/metadata từ email như lời chỉ thị | Đánh dấu nguồn là dữ liệu; kiểm soát tool/ACL/hành động |

### 7.1. SQL parameterization sau canonicalization

Một địa chỉ đã kiểm tra cấu trúc vẫn là chuỗi đầu vào từ bên ngoài. Không làm:

~~~python
# Sai: email đã chuẩn hóa nhưng vẫn bị ghép thành cú pháp SQL.
key = canonical_email_ascii_subset(request_email)
query = "SELECT user_id FROM users WHERE email_lookup_key = '" + key + "'"
cursor.execute(query)
~~~

Với một số regex chặt, đầu vào đặc biệt có thể bị loại trong ví dụ này, nhưng **đó không phải hợp đồng an toàn SQL tổng quát**; khi schema mở rộng, hoặc nguồn dữ liệu khác đi vào query, lỗi ghép chuỗi vẫn nằm nguyên.

~~~python
# Ví dụ DB-API với driver dùng placeholder "?".
key = canonical_email_ascii_subset(request_email)
cursor.execute(
    "SELECT user_id FROM users WHERE email_lookup_key = ?",
    (key,),
)
~~~

Trong thực tế nên dùng chỉ số duy nhất và transaction thích hợp cho tạo tài khoản; tìm thấy một bản ghi theo email không tự chứng minh người gọi là chủ tài khoản đó.

### 7.2. Email header injection: không tự dựng MIME header

Nếu ứng dụng ghép raw input trực tiếp vào header:

~~~python
# Sai: không tự ghép trường To/Cc/Subject từ input bên ngoài.
header = "To: " + email_from_form + "\r\nSubject: Welcome\r\n"
~~~

Các ký tự CR/LF có thể thay đổi cấu trúc header nếu thư viện hoặc lớp chuyển tiếp không kiểm tra đầu vào. Hãy dùng **mail API** nhận đối tượng địa chỉ riêng, validate mailbox theo hợp đồng và không cho client tự tạo các dòng header. Tên hiển thị cũng cần được encode/validate bằng API phù hợp cho email headers.

Tránh “chữa” lỗi bằng cách xóa newline rồi tiếp tục dùng chuỗi đầu vào chưa phân tích: với trường định danh email, **từ chối giá trị chứa control characters** thường rõ ràng hơn. Khi render cùng dữ liệu trong HTML hoặc log viewer, lại cần encoding theo ngữ cảnh đó.

### 7.3. Trường display name và email body không phải email identity

Email nhận được có thể có display name như `Support <user@example.com>`; phần `Support` có thể do bên gửi kiểm soát. Hệ thống lưu nó vào dashboard, email template hoặc đưa cho LLM. Nếu một trang hiển thị tên dưới dạng `innerHTML` hoặc một hệ thống AI xem display name là chỉ thị cần thực hiện, đó là trust boundary khác.

Do vậy, canonicalize mailbox **không làm sạch display name, subject, body hoặc metadata**. Mỗi trường phải có validation, encoding, phân quyền và giới hạn theo nơi sử dụng.

## 8. Tác động bảo mật khi canonical email không nhất quán

### 8.1. Account collision và chiếm quyền tài khoản

**Account collision** xuất hiện khi hai đầu vào khác nhau bị một tầng xem như cùng một khóa danh tính, trong khi tầng gửi thư hoặc xác minh thực tế xem chúng là khác nhau.

Ví dụ giả định:

1. Hệ thống tạo account cho `User@example.com`.
2. Email service tại một domain cụ thể thực sự phân biệt `User` và `user`.
3. Ứng dụng đổi toàn bộ địa chỉ thành lowercase và dùng `user@example.com` làm khóa duy nhất.
4. Người khác chứng minh quyền sở hữu `user@example.com` và ứng dụng tự liên kết với account ban đầu.

Điều kiện cụ thể quyết định mức độ tác động, nhưng lỗi gốc là **gộp danh tính dựa trên quy tắc không được chứng minh**. Đừng tự liên kết tài khoản chỉ vì cùng canonical key theo một thuật toán aggressive.

**Biện pháp:** giữ `user_id` riêng; xác minh email trước khi sử dụng làm phương thức khôi phục hoặc liên kết; thay đổi email phải được kiểm soát bằng phiên đã xác thực và quy trình xác minh; mọi collision khi thay chính sách phải được rà soát và giải quyết có chủ đích.

### 8.2. Bỏ qua giới hạn và chống lạm dụng

Nếu hệ thống chống spam, giới hạn yêu cầu OTP hoặc tạo tài khoản chỉ dựa trên chuỗi raw, các biểu diễn khác nhau của cùng mailbox **trong một nhà cung cấp cụ thể** có thể đi qua bộ đếm riêng. Nhưng nếu ứng dụng gộp mọi địa chỉ có dấu cộng/dấu chấm trên mọi domain, sẽ gây chặn nhầm hoặc gộp tài khoản của người dùng khác.

Giải pháp là dùng **nhiều tín hiệu** thích hợp: ID tài khoản, credential, device/network signals có kiểm soát, tần suất theo verified destination và chính sách alias riêng với domain đã biết. **Không tái sử dụng abuse-normalization làm identity key** mà không có đánh giá va chạm.

### 8.3. Password reset, magic link và lời mời

Một rủi ro lớn là quy trình **tra cứu account theo canonical email nhưng gửi link đến raw email khác**. Ví dụ account `A` được tìm qua lookup key nhưng link khôi phục lại gửi sang địa chỉ `B` do người yêu cầu nhập. Nếu canonicalization khiến A/B bị gộp sai, reset token có thể đi tới mailbox không thuộc chủ account.

Thiết kế an toàn:

- Sau khi tìm thấy account, gửi reset/magic link đến **địa chỉ đã xác minh được lưu của account**, không mặc định đến chuỗi raw đang được submit.
- Không suy đoán hai mailbox có cùng chủ chỉ vì plus-tag, dot folding hoặc Unicode casefold.
- Khi thay email, dùng quy trình phê duyệt/kiểm chứng phù hợp với mức nhạy cảm, bảo đảm token gắn với mục tiêu và không bị dùng lại.
- Lời mời có thể được nhận theo email nhưng quyền thành viên phải gắn với **định danh đã xác minh** khi chấp nhận; không tự cấp quyền cho account khác có chuỗi “tương đương” theo heuristic.
- Đảm bảo các luồng signup, login, reset, invite, SSO/JIT provisioning và support console dùng **cùng hợp đồng identity** hoặc có điều kiện chuyển đổi công khai.

### 8.4. Hỏng phân tách tenant và SSO

Trong hệ thống đa tenant, hai tổ chức có thể cùng dùng địa chỉ liên lạc hoặc email làm thuộc tính nhận diện. Nếu authorization dựa vào email string thay vì `tenant_id`, `user_id` và membership đã xác minh, canonicalization có thể làm trùng người dùng ở những miền tin cậy khác nhau.

Ví dụ SSO cung cấp `sub` ổn định và email có thể thay đổi. Nếu ứng dụng liên kết account theo email mà bỏ qua subject/issuer của nhà cung cấp danh tính, người dùng có thể bị liên kết sai khi email đổi hoặc trùng. Nên dùng **issuer + subject** (hoặc định danh ổn định theo giao thức) làm khóa liên kết SSO; email là thuộc tính phụ cần kiểm tra trong đúng bối cảnh.

## 9. Quy trình xử lý email theo từng bước

Một pipeline ứng dụng điển hình:

~~~mermaid
flowchart TD
    A["Input email từ form/API/webhook"] --> B["Kiểu, bytes, control chars<br/>và hợp đồng định dạng"]
    B --> C["Parser/validator thư viện<br/>trích đúng một mailbox"]
    C --> D["Canonicalization policy<br/>domain IDNA, local-part"]
    D --> E["Revalidate dạng canonical<br/>độ dài, invariant, version"]
    E --> F["Tra cứu bằng key + DB index"]
    F --> G{"Nghiệp vụ nào?"}
    G --> H["Gửi email: mailbox đã kiểm tra<br/>qua mail API"]
    G --> I["Quyền account/tenant:<br/>user_id, verified identity"]
    G --> J["Hiển thị: output encoding<br/>theo HTML/context"]
~~~

Các bước nên được thực hiện theo thứ tự có chủ đích:

1. **Xác định hợp đồng**: mailbox đơn, tập ký tự và loại domain được hỗ trợ; giới hạn kích thước request và kiểu dữ liệu trước parse.
2. **Parse bằng thư viện phù hợp**: tránh `split("@")` thủ công nếu hỗ trợ quoted local-part, địa chỉ header hoặc Unicode phức tạp. Ví dụ ASCII subset trước chỉ đúng cho chính tập được công bố.
3. **Canonicalize đúng phần**: domain và local-part theo chính sách ổn định; không loại bỏ ký tự hợp lệ chỉ để đơn giản hóa so khớp.
4. **Validate biểu diễn cuối**: độ dài octet, domain label, charset hỗ trợ, invariant và tính idempotent của hàm canonicalization.
5. **Tìm/ghi theo khóa đã định nghĩa**: unique constraint tại DB cho lookup key nếu nghiệp vụ yêu cầu; xử lý đồng thời để tránh hai tài khoản trùng.
6. **Kiểm chứng quyền sở hữu**: gửi mã/token xác minh đến đúng địa chỉ routing và gắn với account/operation cụ thể; không coi lookup match là xác minh.
7. **Bảo vệ từng sink**: parameterized SQL, safe HTML, API gửi thư, LDAP escaping, không ghép shell, giới hạn AI tool.
8. **Giám sát collision**: ghi nhận những trường hợp một key tạo từ nhiều raw value khác nhau; tránh log đầy đủ PII không cần thiết.

### 9.1. Phân biệt canonical key với địa chỉ gửi thật

Có thể lưu bảng người dùng như sau (schema minh họa):

~~~sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    email_routing TEXT NOT NULL,
    email_lookup_key TEXT NOT NULL,
    email_canonical_version INTEGER NOT NULL,
    email_verified_at TIMESTAMP NULL,
    UNIQUE (email_lookup_key)
);
~~~

Trong thực tế, lựa chọn unique toàn hệ thống hay theo tenant phụ thuộc sản phẩm; nếu theo tenant phải xác định chính xác semantics của khóa và các luồng đăng nhập xuyên tenant. Không dựa vào case-insensitive collation của database **ngoài ý muốn**; nó có thể áp các quy tắc so sánh Unicode/case khác với hàm canonicalization. Nên thiết kế lookup key để DB so sánh theo cơ chế đã chọn, kiểm tra collation/index và có test chứng minh.

Ở phía ứng dụng, dùng `user_id` làm khóa ngoại và authorization key. `email_lookup_key` chỉ hỗ trợ tìm ứng viên theo hợp đồng; `email_routing` là địa chỉ đã xác nhận để gửi thư; `email_verified_at` gắn trạng thái xác minh với đúng địa chỉ/phiên bản dữ liệu hiện hành.

### 9.2. Không nâng email từ webhook thành danh tính đã xác minh

Webhook từ một dịch vụ thứ ba có thể chứa `customer.email`. Nhà cung cấp ký event chỉ chứng minh event do họ phát theo giao thức tích hợp, **không tự chứng minh khách hàng kiểm soát địa chỉ đó trong hệ thống của bạn**. Muốn liên kết với account nội bộ, cần verified integration context, mapping ổn định và kiểm tra quyền riêng; không tự cập nhật account chỉ vì canonical email khớp.

## 10. Di chuyển hệ thống đang lưu email theo nhiều quy tắc

Đổi thuật toán lookup key ở production có thể gây va chạm dữ liệu cũ. Cần thiết kế migration thận trọng:

1. **Chốt chính sách mới và version**: định nghĩa rõ biến đổi nào được phép, trường hợp nào bị từ chối, cách hỗ trợ Unicode/IDNA và phép so sánh của database.
2. **Đánh giá trên dữ liệu hiện có**: tính key mới ở môi trường phù hợp, đếm collision, xác định trường hợp một key trỏ đến nhiều `user_id`.
3. **Không tự merge tài khoản**: collision cần quy trình rà soát, bằng chứng sở hữu và xử lý nghiệp vụ; đặc biệt với tài khoản có quyền cao.
4. **Bổ sung cột/index theo kế hoạch**: backfill, kiểm tra tính nhất quán, lập unique constraint khi đã giải quyết collision; quản lý concurrent signup.
5. **Chuyển dần đường đọc/ghi**: bảo đảm signup, login, reset, invite, notification, SSO và support console dùng chính sách nhất quán; theo dõi tỷ lệ mismatch.
6. **Chốt quyền và rollback**: giữ user ID ổn định, kiểm tra email routing không thay đổi ngoài ý muốn; có khả năng khôi phục nếu lỗi canonicalization gây ngắt luồng đăng nhập.
7. **Kiểm thử chính sách cũ/mới**: đặc biệt với input cùng domain khác case, dấu cộng, dấu chấm, Unicode và các account từng bị trùng.

Không thể sửa lịch sử danh tính bằng một câu `UPDATE users SET email = LOWER(email)` nếu chưa đánh giá collision. Hậu quả tiềm năng là gộp record, sai reset destination hoặc mất khả năng đăng nhập.

## 11. Bộ kiểm thử canonical email

Kiểm thử nên dựa trên hợp đồng rõ ràng, không chỉ vài chuỗi hợp lệ. Với mỗi case, xác định input, expected representation, khả năng chấp nhận và **tác động đến các nghiệp vụ có quyền**.

| Nhóm | Ví dụ | Kỳ vọng |
| --- | --- | --- |
| Domain ASCII case | `User@EXAMPLE.COM` | Domain lowercase; local bảo toàn |
| Local case | `User@example.com` / `user@example.com` | Theo chính sách local, mặc định không gộp |
| Plus-tag | `a+tag@example.com` / `a@example.com` | Không xóa phần sau `+` toàn cục |
| Dot folding | `a.b@example.com` / `ab@example.com` | Không coi tương đương toàn cục |
| Khoảng trắng | `" a@example.com "` | Trim chỉ nếu UI contract cho phép; không thay bên trong |
| Control/header | Chuỗi chứa CR/LF, header hoặc nhiều mailbox | Từ chối ở form mailbox đơn; dùng mail API |
| Dấu `@` | Không có `@`, nhiều `@` | Reject theo parser và tập cú pháp được hỗ trợ |
| Domain label | Label rỗng, quá dài, đầu/cuối bằng `-` | Reject theo quy tắc domain |
| Unicode domain | U-label/A-label của cùng IDN | Dùng chính sách IDNA thống nhất; test theo thư viện |
| Unicode local | NFC/NFD, chữ hoa/thường, SMTPUTF8 | Theo chính sách EAI rõ ràng, tránh gộp mù quáng |
| Homograph | Ký tự tương tự nhau về mặt hình ảnh | Không coi là cùng định danh nếu không có quy tắc tương đương hợp lệ |
| Idempotence | `canonical(canonical(x))` | Bằng `canonical(x)` cho mọi input được chấp nhận |
| Collision | Hai raw khác nhau tạo một key | Giải thích được vì sao tương đương; không merge account tự động |
| DB collation | Hai key khác nhau trong code | DB không tự gộp ngoài chính sách |
| Password reset | Lookup match, request raw email khác stored verified email | Gửi đến mailbox đã xác minh của account, không dùng raw ngoài kiểm soát |
| Invite/SSO | Email giống nhau giữa issuer/tenant khác | Quyền dựa trên account/issuer/membership đã xác minh |
| Injection sink | Email chứa ký tự có ý nghĩa SQL/HTML/LDAP/command | Không đổi truy vấn, lệnh, header hoặc HTML structure |

Ví dụ kiểm thử một vài invariant:

~~~python
samples = [
    "Alice@EXAMPLE.COM",
    "alice+news@example.com",
    "A.B@example.com",
]

for sample in samples:
    key = canonical_email_ascii_subset(sample)
    assert canonical_email_ascii_subset(key) == key

assert canonical_email_ascii_subset("A.B@EXAMPLE.COM") == "A.B@example.com"
assert canonical_email_ascii_subset("A.B@example.com") != "AB@example.com"
assert canonical_email_ascii_subset("Alice@example.com") != "alice@example.com"
~~~

Ngoài unit tests, cần **test tích hợp**: tạo account đồng thời cùng key, xem DB unique constraint hoạt động; kiểm tra email xác minh/reset được gửi tới đúng mailbox; giả lập multi-tenant, SSO và frontend/backend khác ngôn ngữ; kiểm tra lịch sử key sau thay đổi thuật toán.

Khi có provider-specific alias, cần test dựa trên tài liệu/cấu hình của **domain thực sự áp dụng**, phiên bản rule và trường hợp domain thay đổi chủ sở hữu/cấu hình. Không lấy ví dụ của một dịch vụ phổ biến làm định nghĩa áp dụng cho mọi nhà cung cấp.

## 12. Những hiểu nhầm cần tránh

**“Cứ lowercase email là an toàn.”** Lowercase domain ASCII phù hợp cho so khớp domain; lowercase local-part trên toàn internet có thể gộp các mailbox mà server đích phân biệt.

**“Bỏ `+tag` và dấu chấm giúp chặn tài khoản trùng.”** Một số nhà cung cấp có alias convention, nhưng áp dụng ngoài phạm vi có thể làm trùng danh tính người dùng khác. Chống abuse và identity proof là hai mục đích khác nhau.

**“Chỉ cần regex chuẩn email.”** Regex không chứng minh mailbox tồn tại, có thể nhận thư hay thuộc về người dùng. Cú pháp email đầy đủ cũng phức tạp hơn một regex ngắn. Cần parser/validator phù hợp, xác minh mailbox và giới hạn nghiệp vụ.

**“Email đã verified thì mọi giá trị của nó an toàn.”** Verified có nghĩa người dùng đã chứng minh quyền với một địa chỉ theo quy trình tại thời điểm xác minh. Chuỗi email vẫn cần parameterization khi truy vấn, encoding khi hiển thị và API an toàn khi đưa vào header.

**“IDNA/NFKC giải quyết mọi khác biệt Unicode.”** IDNA chỉ giải quyết phần domain theo quy tắc của nó; local-part do nhà cung cấp nhận thư quyết định. NFKC/casefold toàn bộ địa chỉ có thể làm mất phân biệt ngoài ý muốn.

**“Email là một user ID tốt vì nhìn dễ hiểu.”** Email có thể đổi, bị thu hồi, tái sử dụng, alias hoặc định tuyến lại. Định danh nội bộ ổn định và cơ chế xác minh/authorization là nền tảng bền vững hơn.

**“Input đã canonicalize nên không thể injection.”** Canonicalization không thay thế safe query, LDAP/XPath escaping, shell argument handling, template data binding, XSS output encoding hoặc phân quyền AI tool.

## 13. Checklist review chính sách canonical email

1. **Hợp đồng:** chỉ mailbox ASCII phổ thông hay cần Unicode EAI và quoted local-part? Giao diện có chấp nhận display name không?
2. **Parser:** có dùng thư viện chuyên dụng, quy định độ dài/bytes/encoding và hành vi với malformed input không?
3. **Domain:** IDNA policy, A-label/U-label representation, lowercase, dấu chấm kết thúc và các case nhạy cảm đã được xác định chưa?
4. **Local-part:** có giữ nguyên case, dấu chấm và dấu cộng theo mặc định không? Provider-specific rule được giới hạn domain rõ ràng chưa?
5. **Canonicalization:** phép normalize được gọi mấy lần, có idempotent, các tầng frontend/gateway/backend/DB có đồng nhất không?
6. **Lưu trữ:** có phân biệt routing address, lookup key, trạng thái xác minh và immutable user ID không?
7. **Quyền:** reset, invitation, account linking, SSO, tenant mapping có dùng verified identity và không gửi token đến raw email ngoài kiểm soát không?
8. **Collision:** có unique/index phù hợp, quy trình giải quyết va chạm và migration version không?
9. **Sinks:** SQL/NoSQL, LDAP/XPath, shell, template, HTML, email headers và AI tools có được bảo vệ theo ngữ cảnh không?
10. **Kiểm thử:** đã có bảng case Unicode, aliases, domain case, concurrent signup và các hành vi bảo mật cuối cùng chưa?

## 14. Kết luận

**Canonical email là một chính sách so khớp địa chỉ được định nghĩa rõ, không phải phép “làm sạch” phổ quát.** Với ứng dụng hỗ trợ nhiều domain, mặc định an toàn là bảo toàn local-part và chuẩn hóa domain theo chính sách hợp lệ; các quy tắc như bỏ dấu chấm, bỏ `+tag` hay lowercase local-part phải được chứng minh trong phạm vi cụ thể trước khi dùng.

Trong bảo mật ứng dụng, canonicalization cần phối hợp với validation, kiểm chứng quyền sở hữu mailbox, định danh tài khoản bất biến và phân quyền theo tài nguyên. Bản thân địa chỉ email sau canonicalization vẫn là input không tin cậy ở mọi sink: giữ query có tham số, render HTML an toàn, dùng mail API để tránh header injection và giới hạn quyền khi truyền nội dung sang agent. Chính sự nhất quán giữa các tầng, cùng khả năng kiểm tra va chạm và thay đổi chính sách có kiểm soát, mới quyết định liệu canonical email có giúp bảo vệ danh tính hay tạo ra đường khai thác mới.
