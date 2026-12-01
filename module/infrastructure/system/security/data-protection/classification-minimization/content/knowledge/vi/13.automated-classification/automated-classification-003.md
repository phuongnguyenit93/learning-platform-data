# Regex detection — Phát hiện dữ liệu nhạy cảm bằng biểu thức chính quy

## 1. Regex detection là gì và đóng vai trò gì trong phân loại tự động?

**Regex detection** là kỹ thuật sử dụng **biểu thức chính quy** (*regular expression*) để tìm những chuỗi ký tự phù hợp với một quy luật xác định trong văn bản hoặc trường dữ liệu. Trong phân loại và tối thiểu hóa dữ liệu, regex thường là bước **phát hiện ứng viên** của các loại thông tin như địa chỉ email, số điện thoại, mã định danh, số thẻ thanh toán, giá trị giống khóa truy cập hoặc mẫu cấu trúc nội bộ.

Ví dụ, một thông điệp hỗ trợ có thể chứa:

~~~text
Khách: "Nhờ kiểm tra đơn ORD-1042; email liên hệ là demo@example.invalid."
Hệ thống: "Tôi sẽ kiểm tra trạng thái đơn trong phạm vi quyền của bạn."
~~~

Một mẫu regex có thể nhận ra chuỗi có **hình thức của địa chỉ email**. Tuy nhiên, nó **chưa chứng minh** email có thật, thuộc về ai, có được phép xử lý không, hoặc toàn bộ hội thoại cần nhãn gì. Địa chỉ `demo@example.invalid` chỉ là ví dụ giả lập, không phải dữ liệu liên hệ thật.

Regex detection thường là **một tầng** trong hệ thống **automated data classification**:

- **Detection:** tìm chuỗi có hình thức phù hợp.
- **Validation:** kiểm tra thêm độ dài, tiền tố, checksum, ngữ cảnh hoặc định dạng nghiệp vụ.
- **Classification:** gán loại dữ liệu, độ nhạy cảm và mức tin cậy cho span, trường, message hoặc dataset.
- **Policy decision:** kết hợp nhãn với mục đích, chủ thể, bên nhận và quyền để quyết định có được đọc, lưu, chia sẻ, masking hay xóa.
- **Enforcement:** thực thi hạn chế ở API, database, ETL, DLP, log hoặc kho tệp.

Như vậy, câu trả lời “regex có match” **không đồng nghĩa** “đã xác định chắc chắn PII”, và câu trả lời “không match” **không đồng nghĩa** “dữ liệu an toàn để công khai”.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích ưu điểm và giới hạn của regex trong phát hiện tự động dữ liệu nhạy cảm.
2. Xây dựng mẫu nhận diện ứng viên có cấu trúc, biết sử dụng nhóm, ranh giới và cờ xử lý hợp lý.
3. Kết hợp regex với kiểm tra ngữ cảnh, bộ xác minh và chính sách phân loại để giảm **false positive/false negative**.
4. Thiết kế pipeline không làm rò rỉ giá trị nhạy cảm trong kết quả quét hoặc log.
5. Đánh giá hiệu năng, nguy cơ **Regular Expression Denial of Service (ReDoS)** và đầu vào bị cố tình làm rối.
6. Phát hiện dữ liệu trong log, chat, PDF/text trích xuất, ETL và bản sao mà vẫn tôn trọng mục đích và phạm vi quyền.
7. Tạo bộ kiểm thử, chỉ số chất lượng, quy trình review và quản lý phiên bản quy tắc.

## 2. Regex phù hợp với loại dữ liệu nào?

Regex mạnh khi dữ liệu có **cấu trúc ký tự tương đối ổn định**. Nó yếu hơn khi phải hiểu ý nghĩa nghiệp vụ hoặc ngữ cảnh của văn bản.

| Loại thông tin | Regex có thể phát hiện gì? | Giới hạn phải lưu ý |
|---|---|---|
| Email | Dạng `local-part@domain` với quy tắc đơn giản | Không xác minh tài khoản tồn tại hay thuộc người nào; cú pháp email thực tế phức tạp hơn |
| Số điện thoại | Độ dài, dấu bắt đầu, nhóm chữ số thường gặp | Khác theo quốc gia, định dạng, đầu số và thời điểm; không chứng minh số đang hoạt động |
| Mã định danh | Chuỗi chữ/số theo mẫu xác định | Dễ nhầm với mã đơn hàng, mã lô, mã nhân viên hoặc số ngẫu nhiên |
| Số thẻ thanh toán | Chuỗi chữ số có độ dài thích hợp | Phải bổ sung kiểm tra checksum/ngữ cảnh; tránh lưu giá trị thô |
| Mã đơn hàng | Prefix và độ dài theo quy tắc doanh nghiệp | Mã có thể nối với thông tin cá nhân qua hệ thống khác |
| API key/secret | Mẫu gán biến, prefix đã biết hoặc cấu trúc token | Không phải mọi secret có định dạng cố định; nhiều chuỗi ngẫu nhiên hợp lệ không phải secret |
| Ngày/thời gian | Dạng ISO hoặc quy ước nội bộ | Không xác định đây là ngày sinh, ngày đặt hàng hay ngày công khai |
| Địa chỉ IP | Dạng IPv4/IPv6 ứng viên | Regex đơn giản không đủ xác minh giá trị và không quyết định mức nhạy cảm |
| Mã ngân hàng/IBAN | Hình thức và độ dài theo hệ thống | Cần validator theo quốc gia/quy tắc, không chỉ regex |
| Nội dung hợp đồng hay tình trạng cá nhân | Một số từ khóa liên quan | Khó hiểu ý nghĩa nếu chỉ kiểm tra hình thức văn bản |

Regex cũng có thể dùng làm **bộ lọc tiền xử lý** cho phương pháp tốn chi phí hơn: quét nhanh những trường hoặc đoạn có khả năng chứa định dạng cần kiểm tra rồi gửi vào validator hoặc bộ phân tích ngữ cảnh. Tuy nhiên, với loại dữ liệu không có dấu hiệu hình thức rõ, không nên chỉ quét các đoạn regex đã chọn vì sẽ bỏ sót toàn bộ những đoạn khác.

## 3. Các thành phần regex cần nắm chắc

Các ví dụ dưới đây dùng cú pháp phổ biến của Python `re` và một số engine tương thích; **mỗi engine có khác biệt về lookbehind, Unicode, cờ, timeout và hỗ trợ biểu thức**. Trước khi đưa vào sản xuất, phải kiểm tra khả năng tương thích với engine thực tế.

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `\d` | Ký tự chữ số theo cách engine định nghĩa | `\d{4}` |
| `[0-9]` | Chữ số ASCII từ 0 đến 9 | `[0-9]{4}` |
| `[A-Za-z]` | Chữ Latin ASCII | `[A-Za-z]{2,}` |
| `\s` | Khoảng trắng theo engine | `\s*` |
| `?`, `*`, `+` | Tùy chọn, lặp bất kỳ, lặp ít nhất một | `[0-9]+` |
| `{m,n}` | Số lần lặp trong khoảng | `[0-9]{9,12}` |
| `(?:...)` | Nhóm không bắt dữ liệu | `(?:\+84|0)` |
| `|` | Hoặc giữa các nhánh | `(?:email|e-mail)` |
| `^`, `$` | Neo đầu/cuối dòng hoặc chuỗi tùy cờ | `^ORD-[0-9]+$` |
| `(?<!...)` | Lookbehind phủ định khi engine hỗ trợ | Không đứng ngay sau một ký tự thuộc nhóm đã chỉ định |
| `(?!...)` | Lookahead phủ định | Không có chuỗi thuộc dạng cấm tiếp theo |
| `\b` | Ranh giới từ theo engine | Có thể không phù hợp mọi chuỗi Unicode hoặc dấu câu |

### 3.1. Phân biệt tìm trong văn bản và xác minh toàn giá trị

Giả sử muốn phát hiện mã đơn có dạng `ORD-1042`:

~~~regex
ORD-[0-9]{4,8}
~~~

Trong một đoạn văn, `search` có thể tìm thấy ứng viên. Nhưng để xác minh **toàn bộ trường** chỉ chứa mã đơn, hãy dùng thao tác tương đương `fullmatch` hoặc neo toàn chuỗi đúng cách:

~~~python
import re

ORDER_ID = re.compile(r"ORD-[0-9]{4,8}")

assert ORDER_ID.fullmatch("ORD-1042") is not None
assert ORDER_ID.fullmatch("ghi chú ORD-1042") is None
~~~

Nếu chỉ dùng `search` với mẫu quá lỏng, chuỗi dài có thể chứa một đoạn trùng tình cờ. Nếu chỉ dùng `fullmatch` cho cả đoạn chat, mẫu lại không phát hiện được thông tin nằm giữa câu. Cần phân biệt **use case kiểm tra một field** và **use case quét văn bản phi cấu trúc**.

### 3.2. Ranh giới và lựa chọn ký tự

Trong Python, `\d` có thể khớp chữ số Unicode, không chỉ `0–9`. Nếu một format chỉ chấp nhận số ASCII, `[0-9]` thường mô tả yêu cầu rõ hơn. Tương tự, `\b` dựa trên định nghĩa ký tự từ của engine; dấu gạch, dấu cộng và chữ Unicode có thể làm ranh giới không giống kỳ vọng.

Trường hợp số điện thoại có `+84`, cần kiểm tra cả dấu cộng, chữ số bên cạnh và quy tắc tách token. Không chỉ gắn `\b` hai đầu rồi cho rằng mọi số quốc tế sẽ được nhận đúng.

## 4. Các mẫu ứng viên minh họa

Các mẫu sau **chỉ dùng để minh họa kỹ thuật**, chưa phải quy tắc đầy đủ cho mọi vùng, provider hay phiên bản định dạng. Không đưa vào sản xuất mà không có test và validator phù hợp.

### 4.1. Email

Một mẫu đơn giản cho địa chỉ email thông dụng:

~~~regex
(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])
~~~

Mẫu này giúp phát hiện chuỗi giống email trong văn bản, nhưng có thể **bỏ sót địa chỉ hợp lệ đặc biệt** và **chấp nhận chuỗi không hợp lệ** (ví dụ dấu chấm đặt sai). Nếu cần xác nhận email làm dữ liệu liên hệ, phải dùng parser/validator phù hợp và quy trình xác minh riêng. Regex cũng không thể biết địa chỉ đó là công khai hay là dữ liệu riêng tư cần bảo vệ.

### 4.2. Số di động Việt Nam dạng chuẩn hóa

Sau khi chuẩn hóa cách viết, một mẫu ứng viên cơ bản cho số di động Việt Nam bắt đầu bằng `0` hoặc mã quốc gia `+84` và một chữ số đầu phổ biến:

~~~regex
(?<![0-9+])(?:\+84|0)[35789][0-9]{8}(?![0-9])
~~~

Ví dụ ứng viên giả lập: `0300000000` và `+84300000000`. Mẫu này không hỗ trợ dấu cách/gạch nối và **không bao phủ mọi loại số điện thoại, đầu số, chính sách phân bổ hoặc thay đổi trong tương lai**. Đặc biệt, chữ số đầu hợp lệ không bảo đảm phần số còn lại đã được cấp phát.

Hướng triển khai thận trọng:

1. Phát hiện vùng nghi là số liên hệ.
2. Chuẩn hóa các ký tự phân cách **trong phạm vi ứng viên đã xác định**.
3. Kiểm tra số bằng thư viện chuyên biệt và cấu hình vùng phù hợp nếu nghiệp vụ yêu cầu.
4. Kết hợp ngữ cảnh như “số liên hệ”, “gọi lại”, hoặc trường `contact_phone`.
5. Gắn nhãn theo chính sách bảo vệ thông tin liên hệ; không lưu số thô vào log detector.

Không loại mọi dấu câu và khoảng trắng trên **toàn bộ chat** để tìm số, vì cách đó có thể ghép nhầm các chuỗi số vốn không liên quan.

### 4.3. Dãy chữ số dài và mã định danh

Một detector ứng viên có thể tìm các nhóm 12 chữ số liên tục:

~~~regex
(?<![0-9])[0-9]{12}(?![0-9])
~~~

Nhưng **không được tự tuyên bố đó là số định danh của một quốc gia**. Mười hai chữ số còn có thể là số giao dịch, mã tracking, phần số ngẫu nhiên, hoặc chuỗi kiểm thử. Cần ngữ cảnh như tên trường, tiêu đề tài liệu, từ khóa gần vị trí, các quy tắc xác minh hợp lệ và kiểm tra nguồn.

### 4.4. Số thẻ thanh toán

Các dãy chữ số có độ dài nằm trong khoảng thường thấy ở thẻ thanh toán có thể là ứng viên. Quy trình cần:

- Xác định vùng có hình thức thẻ và loại bỏ dấu phân cách được cho phép.
- Kiểm tra độ dài và cấu trúc theo quy tắc nghiệp vụ/đơn vị phát hành nếu cần.
- Dùng **checksum Luhn** làm một tín hiệu bổ sung khi phù hợp.
- Kết hợp ngữ cảnh giao dịch hoặc tên trường.
- Nếu là dữ liệu thẻ thật, **không log, lưu trong test fixture hoặc chuyển sang hệ thống không được phê duyệt**.

Luhn đúng **không chứng minh** dãy số là thẻ thật hoặc hợp lệ để thanh toán. Cũng không phải mọi mã số tài chính đều sử dụng Luhn.

### 4.5. Secret và thông tin xác thực

Có thể phát hiện cấu trúc gán giá trị:

~~~regex
(?i)(?:api[_-]?key|access[_-]?token|secret)\s*[:=]\s*["']?[A-Za-z0-9_-]{16,}
~~~

Mẫu này minh họa **ngữ cảnh tên biến + giá trị đủ dài**. Nó bỏ sót nhiều kiểu secret, có thể nhầm chuỗi thử nghiệm với credential thật, và tùy engine/cấu hình có thể cần thêm quy tắc để tránh match quá dài. Với các provider có format token xác định, có thể xây detector riêng dựa trên **mẫu được xác minh** và cập nhật khi format thay đổi.

Khi nghi phát hiện secret thực:

- Không hiển thị hoặc ghi giá trị match vào hệ thống theo dõi lỗi.
- Đánh dấu cần xử lý theo quy trình bảo mật và giảm số người có quyền thấy giá trị.
- Xem xét thu hồi/luân chuyển secret theo đánh giá, không chỉ thay nhãn của file.
- Không gửi secret tới mô hình hoặc dịch vụ kiểm tra bên ngoài khi chưa được phê duyệt.

## 5. Pipeline phát hiện → xác minh → phân loại → kiểm soát

Regex có giá trị lớn nhất khi đặt đúng vị trí trong hệ thống dữ liệu. Một pipeline hợp lý:

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu<br/>API, DB, chat, file, log"] --> B["Xác định owner, mục đích<br/>và phạm vi được phép quét"]
    B --> C["Tiền xử lý có kiểm soát<br/>tách text và giữ offsets"]
    C --> D["Regex detectors<br/>tìm ứng viên"]
    D --> E["Validators + business context<br/>giảm kết quả sai"]
    E --> F{"Đủ bằng chứng<br/>để phân loại?"}
    F -->|"Chưa đủ"| G["needs_review<br/>bảo vệ thận trọng"]
    F -->|"Đủ"| H["Loại dữ liệu + mức nhạy cảm<br/>confidence + rule version"]
    G --> I["Policy: purpose, recipient,<br/>access, masking, DLP"]
    H --> I
    I --> J["Output tối thiểu<br/>cho người nhận được phép"]
    I --> K["Audit metadata + lineage<br/>không lưu match thô"]
    K --> L["Tái quét khi schema,<br/>mục đích, rule thay đổi"]
~~~

**Điểm kiểm soát trước quét:** một dịch vụ DLP cũng là bên xử lý dữ liệu. Phải giới hạn quyền đọc nguồn, mục đích, vị trí xử lý và retention của dữ liệu trong pipeline. Không sao chép toàn bộ database production sang một hệ thống quét bên ngoài khi có thể kiểm tra tại vùng tin cậy hoặc dùng mẫu đã giảm thiểu.

### 5.1. Tách ba loại kết quả

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| `candidate_match` | Chuỗi có hình thức giống dữ liệu nhạy cảm | Chưa kết luận cuối; chạy validator/context |
| `confirmed_by_policy` | Đủ bằng chứng theo bộ quy tắc được phê duyệt | Gắn nhãn, áp policy cho trường/span/tài sản |
| `unknown/needs_review` | Thiếu thông tin, file không đọc được hoặc tín hiệu mâu thuẫn | Không tự coi là Public; bảo vệ thận trọng và chuyển rà soát |

Không nên ghi trạng thái `safe` chỉ vì **một bộ regex không tìm được gì**. Một tài liệu chứa kế hoạch kinh doanh mật, thông tin cá nhân được diễn đạt bằng chữ hoặc ảnh giấy tờ vẫn có thể rất nhạy cảm.

## 6. Mã minh họa: detector ứng viên không ghi dữ liệu gốc

Ví dụ dưới đây dùng Python chuẩn để mô tả cách **biên dịch mẫu một lần**, quét văn bản và trả về **loại ứng viên + vị trí**. Đây là **mẫu học tập**; chưa có validator, chuẩn hóa đa dạng, policy, giới hạn thời gian đầy đủ hoặc đánh giá chất lượng để dùng trực tiếp trong production.

~~~python
import re
from dataclasses import dataclass

EMAIL_RE = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])"
)

VN_MOBILE_RE = re.compile(
    r"(?<![0-9+])(?:\+84|0)[35789][0-9]{8}(?![0-9])"
)

ORDER_RE = re.compile(r"(?<![A-Za-z0-9])ORD-[0-9]{4,8}(?![A-Za-z0-9])")

PATTERNS = [
    ("email_candidate", EMAIL_RE),
    ("vn_mobile_candidate", VN_MOBILE_RE),
    ("order_reference_candidate", ORDER_RE),
]

@dataclass(frozen=True)
class Finding:
    category: str
    start: int
    end: int

def detect_candidates(text: str) -> list[Finding]:
    # Ví dụ chỉ quét đầu vào kích thước vừa phải.
    # Giới hạn này không thay thế timeout/kiểm soát tài nguyên.
    if len(text) > 20_000:
        raise ValueError("input requires chunked scanning")

    findings = []
    for category, pattern in PATTERNS:
        for match in pattern.finditer(text):
            findings.append(Finding(
                category=category,
                start=match.start(),
                end=match.end()
            ))

    return sorted(findings, key=lambda f: (f.start, f.end, f.category))

sample = "Liên hệ demo@example.invalid, đơn ORD-1042."
result = detect_candidates(sample)

# Chỉ xử lý loại và vị trí; không log match.group() hoặc sample.
assert any(f.category == "email_candidate" for f in result)
assert any(f.category == "order_reference_candidate" for f in result)
~~~

**Giới hạn quan trọng của ví dụ:**

- `start` và `end` là offset trên chuỗi Python được quét; chúng **không tự tương ứng** offset byte UTF-8, code unit JavaScript hoặc văn bản đã chuẩn hóa.
- Kết quả có thể trùng/lồng nhau; nếu masking phải quyết định cách gộp vùng và thứ tự ưu tiên.
- Giới hạn 20.000 ký tự chỉ là giới hạn đơn giản minh họa; pipeline thật cần quản lý memory, chunk overlap, size cap, time budget và số kết quả.
- Để tránh mất giá trị ở ranh giới chunk, phải có **vùng chồng lấn có kiểm soát** hoặc cấu trúc parser thích hợp.
- `Finding` chưa có kết luận bảo vệ; bước tiếp theo là validator, ngữ cảnh, label và quyết định chính sách.
- Việc trả offset có thể đủ cho masking, nhưng chính offset cũng trở thành metadata cần bảo vệ nếu liên kết với bản gốc.

### 6.1. Ví dụ masking theo spans

Khi đã có những finding được phép dùng để che, cần áp masking trên **bản đang được xuất**, không chỉ trong UI.

~~~text
input:
  "Liên hệ demo@example.invalid, đơn ORD-1042."

candidate findings:
  email_candidate: [9, 29)     # vị trí minh họa, cần tính lại từ chuỗi thực
  order_reference_candidate: [35, 43)

policy:
  external_support_view:
    email_candidate -> [EMAIL_REDACTED]
    order_reference_candidate -> keep_if_authorized
~~~

Các offset ở đoạn minh họa này **không phải kết quả thực thi** và có thể thay đổi theo tiền xử lý; trong sản phẩm thật tuyệt đối không hard-code. Dùng `match.start()/end()` của cùng văn bản hiển thị, gộp spans trùng/lồng nhau, rồi xây đầu ra đã che.

Đặc biệt, **việc che không đồng nghĩa với được phép xử lý**. Nếu bên nhận không có quyền đọc thread thì không được cấp toàn bộ bản chat ngay cả khi email đã được che.

## 7. Bổ sung validation để giảm false positive

Một bộ regex có thể khớp đúng hình thức nhưng sai về ý nghĩa. Việc kiểm chứng nên tùy loại.

| Ứng viên | Validator có thể dùng | Điều validator không chứng minh |
|---|---|---|
| Email | Parser cú pháp phù hợp; xác minh domain khi có mục đích chính đáng | Chủ sở hữu, sự đồng ý hay quyền liên hệ |
| Điện thoại | Parser theo quốc gia, loại số, kiểm tra độ dài/đầu số | Số đang hoạt động hoặc thuộc người gửi |
| Mã giao dịch nội bộ | Đối chiếu format version và môi trường | Người đang quét có quyền tra cứu mã |
| Thẻ thanh toán | Độ dài, checksum Luhn, ngữ cảnh | Thẻ thật/còn hiệu lực hoặc được phép lưu |
| ID tài khoản | Schema/nguồn nghiệp vụ, loại định danh | Nhãn riêng tư khi có khả năng nối dữ liệu khác |
| Secret | Prefix/định dạng provider, vị trí khai báo, entropy có điều kiện | Chuỗi đang là credential có hiệu lực |
| IP | Parser địa chỉ, phân biệt IPv4/IPv6 | IP luôn định danh một cá nhân cụ thể |
| Ngày | Parser lịch, format và timezone khi cần | Giá trị là ngày sinh hay dữ liệu nhạy cảm |

### 7.1. Ví dụ hai giai đoạn cho dãy số dài

~~~text
candidate = regex_find_digit_sequence(document)
if not candidate:
    return no_candidate_from_this_detector

context = inspect_context_without_unnecessary_disclosure(candidate.position)
format_ok = run_applicable_format_validator(candidate)

if format_ok and context.indicates_sensitive_identifier:
    return sensitivity_finding_with_evidence
elif format_ok or context.is_ambiguous:
    return needs_review
else:
    return not_confirmed_by_this_rule
~~~

`not_confirmed_by_this_rule` **không có nghĩa tài liệu không nhạy cảm**. Dữ liệu có thể cần detector khác hoặc được phân loại từ metadata nguồn.

### 7.2. Ngữ cảnh có thể thay đổi nhãn

Chuỗi `ORD-1042` trong tài liệu public hướng dẫn định dạng là ví dụ kỹ thuật. Cùng chuỗi trong thread của khách hàng có thể truy ra thông tin giao dịch. Một mã khách hàng dạng UUID có thể có hình thức không nhạy cảm, nhưng vẫn là định danh có khả năng liên kết.

Vì vậy, ngoài match của regex, có thể xem xét:

- `dataset_id` và `field_name` (nguồn từ CRM, thanh toán, support).
- Vai trò của người gửi, người nhận và purpose ID.
- Từ khóa gần ứng viên, nhưng giới hạn phạm vi để không sao chép nguyên văn đoạn nhạy cảm.
- Quan hệ giữa ứng viên và các bản ghi khác trong ngữ cảnh được phép.
- Nguồn dữ liệu giả lập, test fixture hay production đã xác minh.
- Đối tượng sở hữu dữ liệu và nhãn đã được gắn ở nguồn.

Không sử dụng ngữ cảnh để **tự hạ nhãn** chỉ vì một câu văn có từ “test”. Một secret thật có thể bị dán vào tài liệu thử nghiệm.

## 8. Regex, Unicode và nội dung bị làm rối

Dữ liệu phi cấu trúc có thể chứa dấu, emoji, khoảng trắng đặc biệt, ký tự Unicode giống chữ Latin, ký tự zero-width, escape sequence hoặc mã hóa.

Ví dụ các biến thể **có thể trông giống nhau với người đọc** nhưng khác ở chuỗi ký tự:

~~~text
Email: demo@example.invalid
Email: demo [at] example [dot] invalid
Email: demo@exa​mple.invalid     # có thể có ký tự vô hình
Số:   0300000000
Số:   030 000 0000
Số:   +84 30 000 0000
Mã:   O R D - 1 0 4 2
~~~

Regex thông thường chỉ nhận dạng những biến thể được mô tả. Để tăng bao phủ cần một **chiến lược normalization**, nhưng phải bảo đảm không biến dữ liệu vốn khác nhau thành match sai.

### 8.1. Các vấn đề cần xử lý

1. **Unicode normalization:** NFC/NFKC có thể hữu ích, nhưng NFKC cũng có thể biến đổi một số ký tự theo nghĩa tương thích; không áp một cách mù quáng.
2. **Case folding:** có thể thay đổi biểu diễn hoặc số code point; cần mapping offset nếu masking đầu ra gốc.
3. **Khoảng trắng và dấu phân cách:** cho phép những biến thể có căn cứ, tránh phép chuẩn hóa ghép số từ nhiều câu hoặc nhiều trường.
4. **Ký tự zero-width và homoglyph:** có thể được dùng để né bộ dò; yêu cầu xử lý thận trọng và đánh giá false positive.
5. **HTML/JSON escaping:** dữ liệu có thể ở dạng entity, escape Unicode hoặc chuỗi lồng; cần xác định lớp đã decode và tránh double decode không an toàn.
6. **Định dạng nhiều ngôn ngữ:** cú pháp số liên hệ, ngày tháng và tên người khác nhau; không suy rộng rule của một vùng cho toàn bộ hệ thống.
7. **Metadata và ảnh/audio:** regex không đọc được hình ảnh hoặc âm thanh trực tiếp; cần trích xuất phù hợp trước khi quét và bảo vệ bản trích xuất.

### 8.2. Bản gốc và bản phục vụ phát hiện

Một thiết kế đáng tin cậy có thể giữ:

- **Original:** bản gốc trong vùng có quyền để làm bằng chứng khi cần.
- **Detection view:** bản đã normalize/parse phục vụ regex.
- **Offset mapping:** bản đồ từ vị trí phát hiện về vị trí gốc, hỗ trợ masking chính xác.
- **Result metadata:** loại dữ liệu, nhãn, rule version và trạng thái kiểm chứng.

Không nhất thiết lưu bản detection view lâu dài. Nếu chỉ phục vụ phân loại, có thể xử lý trong bộ nhớ với vòng đời ngắn, tùy nhu cầu audit và nghĩa vụ áp dụng.

## 9. ReDoS và thiết kế regex an toàn

Regex chạy trên văn bản không tin cậy có thể tạo nguy cơ **Regular Expression Denial of Service (ReDoS)**: một mẫu có backtracking tốn kém khiến CPU bị giữ lâu chỉ để kiểm tra một chuỗi.

Ví dụ một mẫu **nên tránh** trên đầu vào không tin cậy:

~~~regex
^(a+)+$
~~~

Các nhóm lặp lồng nhau và nhánh mơ hồ có thể khiến một số engine backtracking thử rất nhiều cách phân chia khi chuỗi gần khớp nhưng cuối cùng thất bại. Đây là minh họa về loại cấu trúc nguy hiểm, không phải quy tắc nhận diện dữ liệu.

### 9.1. Checklist an toàn hiệu năng

- **Giới hạn kích thước đầu vào** và số tài liệu/job có thể quét đồng thời.
- **Biên dịch mẫu một lần** khi engine cho phép, tái sử dụng pattern có kiểm soát.
- Tránh nhóm lượng tử lồng nhau, alternation quá mơ hồ và backreference không cần thiết.
- Sử dụng **character class và độ dài có giới hạn** khi format nghiệp vụ cho phép.
- Cân nhắc engine tuyến tính hoặc có cam kết an toàn hơn (ví dụ RE2 với các tính năng được hỗ trợ), nhưng phải kiểm tra tính tương thích; RE2 không hỗ trợ mọi cấu trúc như lookaround/backreference.
- Áp **time budget, cancellation hoặc timeout** khi engine/thư viện hỗ trợ; Python `re` chuẩn không cung cấp timeout trực tiếp cho mọi thao tác.
- Không nhận **regex do người dùng tự nhập** rồi chạy trên dữ liệu quan trọng mà thiếu sandbox và kiểm soát tài nguyên.
- Theo dõi thời gian xử lý, tỷ lệ timeouts, số match và kích thước text theo rule.
- Thử trên chuỗi dài, chuỗi lặp, Unicode bất thường và input gần khớp.
- Nếu rule lỗi, chuyển trạng thái quét `incomplete/needs_review` thay vì tự đánh dấu dữ liệu an toàn.

### 9.2. Không để detector tạo rò rỉ mới

Ngay cả khi regex chạy nhanh, kết quả quét cũng là thông tin có giá trị cao. Một bảng `findings` chứa toàn bộ email, số thẻ hay token **có thể trở thành kho dữ liệu nhạy cảm thứ hai**.

Nên lưu `category`, `asset_ref`, `offset`, `severity`, `rule_version`, `validation_status` và bằng chứng tối thiểu; chỉ giữ giá trị match trong bộ nhớ hoặc vùng chuyên biệt khi có mục đích rõ ràng. Không log nguyên văn `match.group(0)` hoặc gửi match vào hệ thống analytics chung.

## 10. Mapping kết quả phát hiện sang nhãn và policy

Mỗi tổ chức phải định nghĩa mức phân loại của mình. Ví dụ tham khảo:

| Finding | Nhãn gợi ý theo chính sách mẫu | Vì sao không thể kết luận từ regex đơn lẻ |
|---|---|---|
| Email trong chat hỗ trợ khách hàng | `Restricted` | Cần kiểm chứng ngữ cảnh, loại tài khoản và khả năng nhận diện |
| Số di động kèm tài khoản khách hàng | `Restricted` | Chuỗi số có thể là mã nghiệp vụ nếu chỉ có pattern |
| Mã đơn liên kết với khách hàng | `Confidential` | Mã tự nó có thể không tiết lộ cá nhân; cần xem khả năng tra cứu |
| Dữ liệu chiết khấu riêng đối tác | `Confidential` | Có thể không khớp regex nào nhưng vẫn là bí mật thương mại |
| Secret truy cập có khả năng hoạt động | `Restricted` hoặc chính sách bảo vệ secret nghiêm ngặt hơn | Regex chỉ thấy ứng viên, không xác minh hiệu lực và phạm vi |
| Thông cáo đã công bố | `Public` nếu đã được duyệt | Có thể vẫn chứa email cá nhân hoặc trường nhạy cảm khác |
| Kết quả detector mâu thuẫn | `unknown/needs_review` | Thiếu chứng cứ, không được tự coi là Public |

Không gán nhãn toàn bộ dataset thành Public chỉ vì không có match. Nhãn có thể đến từ **owner, hợp đồng, nguồn dữ liệu, ngữ nghĩa hoặc tác động bảo mật**, không phải chỉ từ mẫu hình ký tự.

### 10.1. Nhãn ở nhiều cấp độ

- **Span:** vùng ký tự có dữ liệu nhạy cảm.
- **Message/record:** có thể chứa nhiều span và metadata.
- **Column:** nhãn suy ra từ kiểu trường, mẫu quét và owner xác nhận.
- **Dataset/table:** nhãn bảo vệ của tài sản hoặc vùng chứa.
- **Document/attachment:** nội dung có thể gồm text layer, hình, metadata và file nhúng.
- **Derived output:** báo cáo, bản tóm tắt, view, vector index hoặc export cần đánh giá lại.

Một tài liệu có một span Restricted thường phải được **bảo vệ ở mức tương ứng** khi cấp quyền đọc toàn tài liệu, trừ khi có cơ chế phân vùng và kiểm soát thật. Khi đã tạo bản che và muốn hạ nhãn, phải xem **khả năng liên kết, các trường còn lại và metadata**; không tự hạ nhãn vì detector không còn match trên bản đã che.

## 11. Triển khai Regex detection trên toàn vòng đời dữ liệu

### 11.1. Tại thời điểm thu thập

API có thể giới hạn schema và từ chối **trường không cần thiết**, kết hợp detector để cảnh báo khi người dùng vô tình đưa dữ liệu bí mật vào ô mô tả tự do.

Ví dụ trường hỗ trợ `issue_description` có thể chứa token; hệ thống không cần ghi token vào ticket để xử lý câu hỏi. Một policy có thể thay token bằng cảnh báo, hướng dẫn đổi khóa hoặc chuyển trường hợp vào xử lý đặc biệt.

**Regex detection không thay thế validation nghiệp vụ**. Nếu email là trường định danh bắt buộc cho tài khoản, cần validator thích hợp; nếu mục đích không cần email, giải pháp tốt hơn là **không yêu cầu người dùng nhập** thay vì quét rồi lưu.

### 11.2. Tại kho lưu trữ, database và data catalog

Một job có thể quét **mẫu dữ liệu được chọn theo mục đích** để đề xuất nhãn cột, sau đó để data owner xác nhận. Không phải cứ quét càng nhiều bản ghi thì càng tốt; dữ liệu đọc để phân loại cũng có thể nhạy cảm và tạo rủi ro riêng.

Cần ghi:

- Dataset và trường nguồn, số lượng/loại dữ liệu đã kiểm tra.
- Rule/validator version, cách lấy mẫu và các giới hạn.
- Kết quả theo **loại thông tin**, không phải danh sách mọi giá trị thô.
- Nhãn tạm, owner, trạng thái `needs_review/confirmed`.
- Trigger quét lại khi schema, nguồn hoặc mục đích thay đổi.

### 11.3. ETL, analytics và data warehouse

Regex có thể phát hiện cột vừa được thêm vào payload hoặc văn bản tự do xuất hiện trong pipeline. Tuy nhiên, không nên để pipeline `SELECT *` rồi chỉ dựa vào detector để loại trường lạ: quy tắc an toàn hơn là **schema allowlist/projection**.

Quy trình:

1. Xác định các cột thật sự cần cho báo cáo.
2. Áp policy nguồn và quyền theo mục đích.
3. Dùng detector như một **lớp kiểm tra bổ sung** trong ETL hoặc kiểm thử dữ liệu.
4. Nếu phát hiện trường không được phép, chặn hoặc cách ly luồng thích hợp.
5. Ghi lineage, review và cơ chế xử lý dữ liệu tạm/queue lỗi.
6. Không chuyển bản sao chứa PII sang dashboard hoặc file xuất chung khi chưa được phép.

### 11.4. Chat, email, tệp và nội dung phi cấu trúc

Một message có thể chứa nhiều loại dữ liệu; regex cần phối hợp với ngữ nghĩa và attachment scanning. Với PDF scan, ảnh, audio hoặc video, cần trích xuất text/transcript **theo mục đích được phép** rồi phân loại chính bản gốc, bản trích xuất và đầu ra phái sinh.

Nếu tệp không thể phân tích được, trạng thái là `unscanned/needs_review`, **không phải Public**. Nội dung trích xuất để quét không nên bị đẩy vào log hoặc bộ dữ liệu huấn luyện theo mặc định.

### 11.5. Log, monitoring và backup

Log và backup dễ bị bỏ sót vì được xem là “dữ liệu vận hành”. Regex có thể giúp kiểm tra mẫu log để phát hiện email, token hoặc địa chỉ bị ghi ngoài ý muốn.

Biện pháp đúng thứ tự ưu tiên:

1. **Không log dữ liệu nhạy cảm ngay từ nguồn.**
2. Redact hoặc projection trước khi tạo log.
3. Áp detector để giám sát và phát hiện hồi quy.
4. Bảo vệ log, trace, snapshot và backup theo nội dung thực.
5. Có retention, kiểm soát restore và quy trình xóa theo vị trí.

Không dùng việc quét định kỳ để biện minh cho việc log nguyên request body hoặc lưu bản sao vô thời hạn.

## 12. Quản trị rule set và kiểm soát thay đổi

Một tập regex tốt cần có metadata và vòng đời, không chỉ là danh sách string không chủ sở hữu.

Ví dụ **manifest quy tắc** minh họa:

~~~yaml
ruleset_id: customer-data-detection
version: 2026-11-30
owner: data-security-team
rules:
  - rule_id: email_candidate_v2
    category: personal_contact
    engine: python_re
    pattern: '(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![\w.-])'
    scope: text_content
    validator: contextual_email_review
    candidate_only: true
    proposed_level: restricted
    on_uncertain: needs_review
  - rule_id: order_ref_candidate_v1
    category: transaction_reference
    engine: python_re
    pattern: '(?<![A-Za-z0-9])ORD-[0-9]{4,8}(?![A-Za-z0-9])'
    scope: text_content
    validator: authorized_business_context
    candidate_only: true
    proposed_level: confidential
runtime_controls:
  max_input_characters_per_item: 20000
  max_findings_per_item: 500
  failure_mode: needs_review
  raw_matches_in_logs: prohibited
governance:
  change_review: required
  regression_suite: required
  language_coverage_review: required
  privacy_review_for_new_data_sources: required
~~~

Các giá trị giới hạn chỉ là **minh họa thiết kế**, phải được điều chỉnh theo hệ thống thực tế. `contextual_email_review` và `authorized_business_context` là tên validator giả định, chưa có triển khai. Rule version giúp truy ra dữ liệu đã được đánh giá theo quy tắc nào và xác định tài sản nào cần quét lại khi rule thay đổi.

### 12.1. Quy trình thay đổi quy tắc

- Xác định nhu cầu: loại dữ liệu mới, định dạng mới, loại false negative hay false positive.
- Viết mẫu và validator với mục đích, phạm vi dữ liệu và engine rõ ràng.
- Tạo bộ ca dương/âm, chuỗi dài, Unicode, định dạng lạ và file không hỗ trợ.
- Kiểm tra **precision/recall theo category**, tác động tới người dùng và vận hành.
- Review bảo mật (ReDoS, lộ dữ liệu qua log), quyền truy cập và retention.
- Triển khai có giám sát; có thể chạy chế độ cảnh báo trước khi chặn ở khu vực ít rủi ro.
- Có đường rollback và kế hoạch quét lại những asset bị ảnh hưởng.
- Lưu bằng chứng phê duyệt và owner, không tự sửa nhãn dữ liệu lịch sử ngoài quy trình.

## 13. Kiểm thử chất lượng và những chỉ số quan trọng

### 13.1. Confusion matrix

Khi có tập kiểm thử được người có thẩm quyền gắn nhãn:

| Kết quả | Nghĩa |
|---|---|
| **True positive (TP)** | Dữ liệu thuộc loại cần phát hiện và rule phát hiện |
| **False positive (FP)** | Rule báo có nhưng thực tế không thuộc loại cần phát hiện |
| **False negative (FN)** | Dữ liệu thuộc loại cần phát hiện nhưng rule bỏ sót |
| **True negative (TN)** | Dữ liệu không thuộc loại và rule không báo |

Hai chỉ số cơ bản:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
~~~

Giả sử trong một tập kiểm thử giả lập:

- `TP = 80`, `FP = 20` → **precision = 80%**.
- `FN = 10` → **recall = 80/90 ≈ 88,9%**.

Precision cao không đồng nghĩa ít bỏ sót; recall cao không đồng nghĩa ít chặn nhầm. Đánh giá cần tách **theo loại dữ liệu, nguồn, ngôn ngữ, độ nghiêm trọng và tình huống xuất dữ liệu**. Không báo “regex accuracy 99%” nếu không có định nghĩa và tập mẫu đại diện.

### 13.2. Bộ kiểm thử đề xuất

| Ca | Input minh họa | Kỳ vọng |
|---|---|---|
| Email dạng đơn giản | `demo@example.invalid` | Detector email trả ứng viên; validator kiểm tra thêm |
| Email bị che/cách viết văn bản | `demo [at] example [dot] invalid` | Regex cơ bản có thể bỏ sót; test làm rõ giới hạn |
| Số điện thoại chuẩn hóa | `0300000000` | Ứng viên từ rule số di động minh họa |
| Số điện thoại có dấu cách | `030 000 0000` | Rule chuẩn hóa không nhận; pipeline phải có chiến lược riêng |
| Mã đơn | `ORD-1042` | Rule order reference phát hiện, không tự coi là PII |
| Dãy 12 số ngẫu nhiên | `123456789012` | Không tự kết luận là số định danh |
| Token trong log | `access_token=[REDACTED]` | Hệ thống phải tránh log giá trị thật; không yêu cầu match literal placeholder |
| Bí mật trong câu văn | “Tôi lỡ dán khóa truy cập” | Regex có thể không thấy giá trị; ngữ nghĩa vẫn có tín hiệu |
| Hồ sơ hợp đồng | “Chiết khấu riêng 14% cho đối tác A” | Có thể Confidential dù không chứa email/số điện thoại |
| Chuỗi dài gần khớp | Hàng nghìn ký tự lặp + ký tự cuối khác | Không treo CPU; có time budget và xử lý lỗi |
| PDF/ảnh không đọc được | Attachment không có text layer | Trạng thái `unscanned/needs_review` |
| Tiếng Việt không dấu | “so dt lien he...” | Có test ngữ cảnh đa dạng, không suy ra Public vì thiếu mẫu |
| Bản ghi tenant khác | Email được detector tìm ra trong record khác tenant | Detector không được dùng để vượt quyền đọc nguồn |
| Trường mới từ ETL | `SELECT *` phát cột email mới | Schema contract phải chặn xuất ngoài allowlist |
| Kết quả detector bị lỗi | Timeout/exception của rule | Đánh dấu `incomplete`, không auto-pass |

### 13.3. Kiểm thử end-to-end về chính sách

Không chỉ kiểm tra `re.search`:

- Một span Restricted có bị che **trước response API** khi người nhận chỉ được xem bản rút gọn không?
- Một report không có quyền có bị chặn kể cả khi không còn email ở đầu ra?
- Một file export sang vendor mới có bị yêu cầu review mục đích và bên nhận không?
- Giá trị match có xuất hiện trong audit, APM hoặc queue lỗi không?
- Bản sao sinh ra từ OCR hoặc data science có nhãn/retention/owner không?
- Khi xóa dữ liệu gốc, index, bản sao, embedding hoặc output phái sinh có được xử lý theo chính sách không?

## 14. Tình huống thực hành: tìm PII và secret trong dữ liệu hỗ trợ

Một nền tảng có bảng:

~~~text
support_tickets(
  ticket_id, customer_id, issue_description, created_at
)

support_messages(
  message_id, ticket_id, sender_type, content
)

ticket_attachments(
  attachment_id, ticket_id, mime_type, object_ref
)
~~~

Nhóm hỗ trợ muốn xây hệ thống **phân loại tự động** để bảo vệ ticket và tránh đưa dữ liệu nhạy cảm vào log/BI. Các tin giả lập:

~~~text
M1: "Đơn ORD-1042 của tôi chưa giao."
M2: "Email nhận thông báo: demo@example.invalid."
M3: "Số liên hệ theo định dạng 0300000000."
M4: "Tôi đính kèm ảnh hóa đơn và nhãn giao hàng."
M5: "Tôi vô tình gửi một API key trong tin trước, hãy hướng dẫn đổi khóa."
M6: "Cho biết tỷ lệ giao trễ theo tháng; không cần thông tin từng khách hàng."
~~~

Hệ thống có một dịch vụ OCR để lấy text từ ảnh, job tạo báo cáo BI, một nhà cung cấp LLM tóm tắt ticket và hệ thống APM từng ghi request body.

### 14.1. Yêu cầu

1. Xác định loại thông tin nào có thể nhận bằng regex, loại nào cần validator/ngữ cảnh/OCR.
2. Viết ít nhất **hai detector ứng viên** và mô tả điểm mạnh/giới hạn của mỗi detector.
3. Chỉ ra **ba false positive** và **ba false negative** có thể xảy ra khi quét dữ liệu hỗ trợ.
4. Thiết kế quy trình từ nguồn đến quyết định nhãn: `candidate → validation → classification → policy`.
5. Gắn nhãn tạm cho từng message và attachment; giải thích vì sao chat thread có thể cần mức bảo vệ cao hơn một message đơn.
6. Xác định chỗ nên **không thu thập, che, hạn chế truy cập hoặc tránh ghi log** thay vì chỉ tăng số regex.
7. Đề xuất dataset tối thiểu cho BI: ví dụ số ticket theo loại và thời gian, không cần raw message.
8. Lập kế hoạch kiểm thử ReDoS, Unicode, dữ liệu chunk, định dạng sai và quyền tenant.
9. Chỉ ra các đích nhận và bản sao: chat DB, OCR, APM, LLM, object store, warehouse, backup và test.
10. Mô tả retention và xóa khi mục đích hỗ trợ kết thúc hoặc có yêu cầu xử lý hợp lệ.

### 14.2. Gợi ý lời giải

| Nội dung | Tín hiệu phát hiện | Đánh giá tiếp |
|---|---|---|
| M1 mã đơn | Regex định dạng `ORD-...` | Mã có thể nối danh tính; đánh giá theo context, `Confidential` trong chính sách ví dụ |
| M2 email | Regex email ứng viên | Xác minh ngữ cảnh liên hệ và quyền xem, có thể `Restricted` |
| M3 số điện thoại | Regex điện thoại chuẩn hóa | Parser vùng/validator và ngữ cảnh, có thể `Restricted` |
| M4 ảnh hóa đơn | Regex trên text chưa đủ | OCR hoặc quét nội dung được phép, file chưa quét giữ `needs_review` |
| M5 đề cập API key | Từ khóa chỉ báo rủi ro, không đủ nhận ra giá trị đã gửi trước | Kiểm tra lịch sử được phép, không đưa secret vào log, thực hiện quy trình thu hồi nếu cần |
| M6 yêu cầu thống kê | Có thể không có PII trong câu | Báo cáo phải tổng hợp, không xuất nguyên transcript |

**False positive** ví dụ: dãy 12 số là tracking chứ không phải giấy tờ định danh; chuỗi giống email trong tài liệu test bị phân loại như email khách thật; mã phiên có prefix giống secret. **False negative** ví dụ: email viết `[at]`, số điện thoại có dấu cách, ảnh hóa đơn có thông tin mà bộ quét text không nhìn thấy.

Một bản thiết kế tốt không dừng ở rule match: khi phát hiện email trong ticket, phải đảm bảo API chỉ hiển thị cho người có quyền; BI nhận dữ liệu tổng hợp; nhà cung cấp OCR/LLM được đánh giá là bên nhận; dữ liệu tạm, log và bản sao có retention phù hợp.

### 14.3. Tiêu chí chấm bài

Bài đạt yêu cầu khi người học tách được **cú pháp, xác minh, ý nghĩa, nhãn, quyết định quyền và vòng đời dữ liệu**. Việc viết một regex rất dài nhưng không có test, cơ chế `needs_review` hoặc bảo vệ đầu ra **không được coi là giải pháp hoàn chỉnh**.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Coi mọi match là dữ liệu thật | False positive, chặn nhầm nghiệp vụ | Validator và ngữ cảnh |
| Coi không match là dữ liệu an toàn | Bỏ sót PII không theo mẫu, hợp đồng, file scan | Detector khác, semantic review, unknown state |
| Dùng regex làm lớp cấp quyền | Người không có quyền vẫn có thể đọc dữ liệu | Authorization theo actor, purpose, tenant và record |
| Dùng mẫu quá rộng cho số liên hệ/ID | Match nhầm tracking và số ngẫu nhiên | Giới hạn format, vùng và ngữ cảnh |
| Dùng mẫu quá hẹp | Bỏ sót Unicode, dấu cách, format mới | Test biến thể, chuẩn hóa được kiểm soát |
| Không quản lý Unicode/offset | Mask sai vùng, còn lộ ký tự | Offset mapping, kiểm thử văn bản gốc/normalized |
| Regex có backtracking nguy hiểm | CPU bị giữ lâu từ input không tin cậy | Review ReDoS, time budget và engine phù hợp |
| Log `match.group(0)` | Tạo kho bản rõ nhạy cảm thứ hai | Chỉ log category, rule và kết quả |
| Gửi toàn bộ file cho vendor để quét | Mở rộng bên nhận và phạm vi xử lý | Xác định mục đích, giới hạn file và review vendor |
| Nhận ra email rồi lưu vô hạn | Vi phạm mục tiêu minimization | Không thu thập nếu không cần, retention theo mục đích |
| Chỉ che trên UI | Payload API, cache/log đã chứa bản rõ | Projection/redaction trước response |
| Không kiểm tra file/ảnh/audio | Dữ liệu nhạy cảm vẫn nằm trong attachment | Extraction/quarantine có kiểm soát |
| Quét production bằng bản sao sang QA | Tạo thêm rủi ro dữ liệu thật | Quét tại nguồn hoặc dùng dữ liệu giả lập phù hợp |
| Không quản lý phiên bản rule | Không truy ra lý do kết quả, khó quét lại | Rule registry, version, owner, review và rollback |
| Chỉ đo một chỉ số accuracy | Bỏ qua lỗi nghiêm trọng theo category | Precision/recall, hiệu năng và test end-to-end |
| Quên log, warehouse, backup, vendor | Nhãn và dữ liệu không đi hết vòng đời | Inventory, data map, retention và deletion propagation |

## 16. Checklist triển khai Regex detection an toàn

- [ ] Đã xác định mục đích quét và tập dữ liệu được phép truy cập.
- [ ] Có owner và policy version cho từng rule.
- [ ] Phân biệt rõ candidate match, validated finding và classification decision.
- [ ] Biết engine regex đang dùng, hỗ trợ lookaround, Unicode, cờ và giới hạn runtime.
- [ ] Dùng pattern phù hợp format; không đánh đồng regex với validator hoàn chỉnh.
- [ ] Có xử lý false positive/false negative bằng context và `needs_review`.
- [ ] Chuẩn hóa đầu vào có kiểm soát; giữ mapping offset nếu cần masking.
- [ ] Có cơ chế đối với ảnh, PDF scan, audio/video và định dạng không thể quét.
- [ ] Đã kiểm thử ReDoS, input dài, chunk boundary và Unicode bất thường.
- [ ] Không lưu giá trị match thô trong log, telemetry hoặc dashboard.
- [ ] Kết quả phân loại có metadata tối thiểu: category, rule version, status, asset ref và provenance.
- [ ] Nhãn được áp ở span, trường, message, file, dataset hoặc đầu ra theo bối cảnh.
- [ ] Kết quả quét được kết hợp với quyền theo actor, tenant, mục đích, bên nhận và hành động.
- [ ] Masking/DLP được thực thi trước khi dữ liệu rời ranh giới tin cậy, không chỉ trên UI.
- [ ] API/ETL có schema allowlist; không trông chờ regex phát hiện mọi cột mới.
- [ ] Có kiểm soát log, cache, queue, staging, QA, backup và dữ liệu phái sinh.
- [ ] Có đánh giá nhà cung cấp phân loại/OCR/AI là bên nhận dữ liệu khi có chia sẻ.
- [ ] Retention, xóa và thu hồi quyền bao phủ cả nguồn và các bản sao hợp lệ.
- [ ] Có bộ test dương/âm, kiểm thử tích hợp và chỉ số theo từng loại dữ liệu.
- [ ] Rule thay đổi hoặc phát hiện phân loại sai kích hoạt rà soát lại nhãn và data lineage.

**Điểm cần ghi nhớ:** Regex detection là một công cụ mạnh để **tìm nhanh ứng viên dữ liệu có định dạng**, nhưng không tự quyết định dữ liệu nào được phép thu thập, công bố hoặc sử dụng. Bảo vệ dữ liệu hiệu quả cần kết hợp **regex + validation + ngữ cảnh + classification + policy enforcement + minimization**, đồng thời kiểm soát độ chính xác, ReDoS, log, bên nhận và vòng đời của mọi bản sao.

