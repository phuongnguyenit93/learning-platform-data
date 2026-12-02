# Xác thực dữ liệu đầu vào

> Chương: Hardening controls  
> Đề bài: Input validation

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của input validation trong việc bảo vệ ranh giới giữa dữ liệu không tin cậy và logic ứng dụng.
- Thiết kế quy tắc allowlist cho kiểu dữ liệu, định dạng, độ dài, miền giá trị và cấu trúc.
- Phân biệt validation, parsing, canonicalization, sanitization, output encoding và authorization.
- Thực hiện kiểm tra ở server trước khi dữ liệu gây side effect hoặc đi vào hệ thống downstream.
- Xử lý an toàn dữ liệu lồng nhau, file upload, URL, Unicode và các định dạng đặc thù.
- Giới hạn kích thước, độ sâu, số lượng và thời gian xử lý để giảm nguy cơ tiêu thụ tài nguyên.
- Xây dựng kiểm thử positive, negative, boundary, fuzz và regression cho các điểm tiếp nhận dữ liệu.

## 1. Input validation là gì?

Input validation (xác thực dữ liệu đầu vào) là quá trình kiểm tra dữ liệu nhận từ bên ngoài có đáp ứng hợp đồng kỹ thuật và quy tắc nghiệp vụ mà ứng dụng cho phép hay không. Nguồn dữ liệu không tin cậy gồm request từ trình duyệt, API client, đối tác, message queue, file upload, webhook, dữ liệu import, biến môi trường và kết quả từ hệ thống khác.

Ứng dụng không thể giả định dữ liệu đã hợp lệ chỉ vì giao diện người dùng có kiểm tra. Caller có thể bỏ qua giao diện, gửi request trực tiếp, thay đổi tham số, phát lại message hoặc tạo payload khác với tài liệu. Vì vậy, validation phải được thực hiện tại server hoặc ranh giới tin cậy nơi dữ liệu được tiếp nhận.

Ví dụ, một API nhận số lượng sản phẩm. Giao diện có thể chỉ cho phép số nguyên từ 1 đến 20, nhưng caller có thể gửi `-5`, `999999999`, chuỗi `"many"`, số thập phân hoặc trường `isAdmin` ngoài hợp đồng. Server cần xác minh kiểu, miền giá trị, cấu trúc và quyền thay đổi trường trước khi xử lý.

Input validation giúp:

- Từ chối dữ liệu sai định dạng trước khi parser hoặc logic xử lý sâu hơn.
- Giảm nguy cơ injection, parser confusion, mass assignment và lỗi xử lý dữ liệu.
- Giới hạn tiêu thụ CPU, bộ nhớ, dung lượng lưu trữ và số kết nối.
- Bảo vệ invariant nghiệp vụ và tính toàn vẹn dữ liệu.
- Tạo hợp đồng rõ ràng giữa producer và consumer.
- Cải thiện khả năng quan sát thông qua lỗi validation có cấu trúc.

Validation là một lớp phòng vệ. Nó không thay thế parameterized query, output encoding, authorization, kiểm soát file, chống SSRF hoặc xử lý nghiệp vụ an toàn.

## 2. Xác định ranh giới tin cậy và nguồn đầu vào

Trước khi thiết kế quy tắc, liệt kê nơi dữ liệu đi vào hệ thống và đường đi tiếp theo.

| Nguồn | Ví dụ | Kiểm tra cần xem xét |
|---|---|---|
| HTTP request | Path, query, header, cookie, body | Kiểu, định dạng, độ dài, content type, số lượng |
| API đối tác | Webhook, callback, batch API | Schema, chữ ký, replay, giới hạn và contract |
| Message queue | JSON event, binary message | Schema, version, kích thước, producer identity |
| File upload | Ảnh, PDF, CSV, archive | Size, file type, parser, malware, decompression |
| Import dữ liệu | CSV, XML, spreadsheet | Encoding, delimiter, số cột, số hàng, giá trị |
| CLI/job | Tham số, file cấu hình, environment | Allowlist, kiểu, path, quyền truy cập |
| Database/legacy system | Record cũ, dữ liệu đồng bộ | Migration, nullability, encoding, dữ liệu lịch sử |
| Service nội bộ | Response từ downstream | Không mặc định tin cậy chỉ vì nằm trong mạng nội bộ |

Dữ liệu từ service nội bộ vẫn có thể sai do bug, cấu hình lỗi hoặc service bị xâm nhập. Mỗi ranh giới giữa các thành phần cần có hợp đồng và kiểm tra phù hợp.

Với mỗi nguồn, ghi nhận:

- Producer và danh tính của producer.
- Giao thức, parser và content type.
- Schema hoặc định dạng được chấp nhận.
- Kích thước tối đa, timeout và giới hạn số phần tử.
- Nơi dữ liệu được lưu hoặc chuyển tiếp.
- Những side effect có thể xảy ra.
- Owner và cơ chế giám sát lỗi.

## 3. Allowlist và denylist

**Allowlist** xác định rõ tập giá trị, kiểu hoặc cấu trúc hợp lệ. Dữ liệu chỉ được chấp nhận khi khớp với hợp đồng đã định nghĩa.

**Denylist** cố gắng liệt kê các giá trị hoặc mẫu bị cấm. Denylist có thể hữu ích như một lớp bổ sung, nhưng thường không đủ vì có nhiều cách biểu diễn hoặc biến thể mà danh sách không bao phủ.

Ví dụ, nếu một trường chỉ nhận mã quốc gia gồm hai chữ cái in hoa theo danh mục được hỗ trợ, hãy kiểm tra đúng danh mục đó. Không chỉ loại bỏ vài ký tự nguy hiểm rồi chấp nhận mọi chuỗi còn lại.

| Tình huống | Allowlist phù hợp | Denylist đơn lẻ không đủ vì |
|---|---|---|
| Trạng thái đơn hàng | `pending`, `paid`, `cancelled` | Có thể bỏ sót giá trị lạ hoặc trạng thái nội bộ |
| Loại file | MIME/format được hỗ trợ và xác minh nội dung | Đuôi file có thể bị giả mạo |
| Tên resource | Quy tắc ký tự và độ dài cụ thể | Có thể có biến thể Unicode hoặc encoding |
| Sort field | Tập cột cho phép | Chặn một số chuỗi SQL không ngăn mọi cú pháp |
| URL scheme | Chỉ `https` hoặc scheme đã phê duyệt | Chặn một vài scheme không bao phủ dạng khác |

Không dùng allowlist quá rộng như mọi ký tự, mọi scheme hoặc mọi MIME type. Quy tắc phải phù hợp chức năng và được kiểm thử.

## 4. Kiểm tra kiểu, cấu trúc và miền giá trị

Một quy tắc validation cần xác định ít nhất:

- **Type:** string, integer, decimal, boolean, object, array, date/time hoặc kiểu chuyên biệt.
- **Required:** trường bắt buộc hay tùy chọn.
- **Nullability:** có được phép là `null` không; phân biệt với trường bị thiếu.
- **Length/range:** độ dài chuỗi, miền số, số phần tử và kích thước.
- **Format:** UUID, email, timestamp, mã định danh hoặc định dạng đã được xác định.
- **Enum:** tập giá trị hợp lệ.
- **Object shape:** thuộc tính được phép và cấu trúc lồng nhau.
- **Uniqueness:** phần tử có cần duy nhất không.
- **Cross-field rule:** quan hệ giữa nhiều trường.
- **Resource limit:** độ sâu, kích thước, thời gian parse và số lượng thao tác.

Ví dụ, một API tạo yêu cầu hoàn tiền có thể yêu cầu:

- `orderId` là UUID hợp lệ.
- `amount` là số thập phân dương và không vượt số tiền có thể hoàn.
- `reason` thuộc tập lý do được chấp nhận.
- `currency` nằm trong danh sách tiền tệ được hỗ trợ.
- `attachments` không vượt số lượng và kích thước cho phép.

Kiểm tra kiểu và miền giá trị chưa chứng minh người gọi có quyền hoàn tiền. Server vẫn phải xác minh order thuộc tenant của caller, trạng thái đơn hàng cho phép hoàn và số tiền chưa vượt giới hạn nghiệp vụ.

## 5. Kiểm tra ở server và trước side effect

Client-side validation giúp người dùng nhập liệu dễ dàng hơn nhưng không tạo ranh giới bảo mật. Mọi dữ liệu đến server cần được xác thực trước khi:

- Ghi vào database.
- Tạo file hoặc object.
- Gọi service downstream.
- Thực hiện lệnh hoặc workflow.
- Gửi message vào queue.
- Cấp quyền, tạo tài khoản hoặc thay đổi trạng thái.
- Xử lý dữ liệu bằng parser tốn tài nguyên.

Đặt validation ở boundary của từng service. Gateway có thể giới hạn kích thước request hoặc kiểm tra schema tổng quát, nhưng service vẫn cần xác minh dữ liệu trước khi sử dụng. Nếu cùng một message được nhiều consumer xử lý, mỗi consumer cần xác minh contract và producer trust theo trách nhiệm của nó.

Với dữ liệu đã lưu, không mặc định rằng nó vẫn hợp lệ. Schema có thể thay đổi, dữ liệu cũ có thể được import từ nguồn khác và database có thể chứa record lỗi. Kiểm tra lại các invariant quan trọng tại thời điểm sử dụng.

## 6. Canonicalization và chuẩn hóa dữ liệu

Canonicalization chuyển các biểu diễn tương đương về dạng chuẩn để so sánh và xác thực nhất quán. Nếu kiểm tra trước khi giải mã hoặc chuẩn hóa, ứng dụng có thể bỏ sót dữ liệu được biểu diễn bằng encoding khác.

Ví dụ, một đường dẫn có thể chứa percent-encoding; tên file có thể chứa Unicode tổ hợp; chuỗi có thể có khoảng trắng hoặc dấu phân cách khác nhau. Các lớp proxy, gateway và ứng dụng nếu giải mã khác số lần có thể hiểu cùng request theo cách khác nhau.

Quy trình cần xác định:

1. Parser nào chịu trách nhiệm giải mã giao thức.
2. Encoding và charset được chấp nhận.
3. Số lần decode hợp lệ.
4. Quy tắc Unicode normalization nếu cần.
5. Biểu diễn chuẩn dùng cho so sánh và allowlist.
6. Cách từ chối encoding không hợp lệ hoặc dữ liệu mơ hồ.

Không decode lặp cho đến khi chuỗi “trông có vẻ sạch”. Việc này có thể biến dữ liệu ban đầu thành cú pháp nguy hiểm sau khi đã qua validation. Cần một chuỗi xử lý thống nhất giữa gateway, framework và ứng dụng.

Với path, dùng API xử lý đường dẫn của hệ điều hành và kiểm tra canonical path sau khi resolve. Không chỉ kiểm tra chuỗi có chứa `..` hay không. Với Unicode identifier, xác định normalization form và chính sách ký tự theo yêu cầu nghiệp vụ.

## 7. Kiểm tra số, ngày giờ và kiểu đặc biệt

Dữ liệu số và thời gian dễ gây lỗi do ép kiểu, độ chính xác hoặc khác biệt định dạng.

### Số

- Kiểm tra kiểu trước khi dùng.
- Giới hạn min/max và độ lớn.
- Từ chối NaN, Infinity và biểu diễn không hợp lệ nếu không được hỗ trợ.
- Dùng decimal hoặc integer minor units cho tiền tệ.
- Kiểm tra overflow trước phép tính.
- Không âm thầm cắt phần thập phân hoặc ép kiểu chuỗi.

Ví dụ:

```python
from decimal import Decimal, InvalidOperation

def parse_amount(raw):
    if not isinstance(raw, str):
        raise ValueError("amount must be a decimal string")

    try:
        amount = Decimal(raw)
    except InvalidOperation:
        raise ValueError("invalid amount")

    if not amount.is_finite() or amount <= 0 or amount > Decimal("100000"):
        raise ValueError("amount out of range")

    if amount.as_tuple().exponent < -2:
        raise ValueError("too many decimal places")

    return amount
```

Ví dụ này dùng chuỗi thập phân để tránh một số lỗi floating point. Giới hạn và số chữ số thập phân phải được xác định theo loại tiền tệ và nghiệp vụ. Cần kiểm tra cả kích thước chuỗi đầu vào để tránh parser xử lý số có hàng triệu chữ số.

### Ngày giờ

- Chấp nhận định dạng đã công bố, ưu tiên timestamp có timezone.
- Kiểm tra miền thời gian hợp lệ.
- Phân biệt thời điểm tuyệt đối với ngày lịch địa phương.
- Không tự giả định timezone của client.
- Xử lý leap year, daylight saving và độ chính xác theo contract.
- Giới hạn khoảng thời gian truy vấn hoặc đặt lịch.

### Boolean và enum

Không coi mọi giá trị truthy là boolean hợp lệ. Ví dụ `"false"` là chuỗi không rỗng và có thể bị chuyển thành true trong một số ngôn ngữ. Parse theo tập biểu diễn được chấp nhận và từ chối giá trị mơ hồ.

## 8. Validation cho JSON và API schema

Dùng schema rõ ràng cho request và message. Schema nên đóng object hoặc định nghĩa rõ cách xử lý trường không biết, giới hạn độ sâu, kích thước, kiểu và miền giá trị.

Ví dụ JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["quantity", "productId"],
  "properties": {
    "productId": {
      "type": "string",
      "format": "uuid"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 20
    },
    "note": {
      "type": "string",
      "maxLength": 300
    }
  }
}
```

Ví dụ này giới hạn trường được chấp nhận và quy định kiểu. Cần kiểm tra validator thực tế có hỗ trợ từ khóa `format` theo chế độ assertion hay chỉ annotation; không giả định mọi thư viện đều xác minh UUID khi thấy `format`.

Với API, duy trì schema theo operation và version. Request và response có contract riêng. Schema validation không thay thế authorization, business validation hoặc output encoding.

## 9. Trường lạ, mass assignment và dữ liệu lồng nhau

Mass assignment xảy ra khi ứng dụng bind toàn bộ object từ request vào entity hoặc model nội bộ. Caller có thể gửi thêm trường như `role`, `ownerId`, `tenantId`, `isAdmin`, `balance` hoặc trạng thái hệ thống.

Phòng tránh:

- Dùng DTO/input model riêng cho từng operation.
- Allowlist trường caller được phép thay đổi.
- Ánh xạ thủ công sang domain model.
- Từ chối hoặc bỏ qua trường không biết theo contract rõ ràng.
- Kiểm tra object lồng nhau và phần tử mảng.
- Xác minh authorization cho từng object.
- Không nhận trường nội bộ chỉ vì model có thuộc tính đó.

Ví dụ, API cập nhật hồ sơ có thể cho phép `displayName` và `phone`, nhưng không cho caller tự đặt `role` hoặc `accountStatus`. Nếu một object con chứa trường nhạy cảm, quy tắc phải được áp dụng ở object con; đóng object gốc không tự động đóng mọi cấp lồng nhau.

## 10. Kiểm tra path và file system

Path do caller kiểm soát có thể gây path traversal, truy cập file ngoài thư mục dự kiến hoặc ghi đè file quan trọng.

Không ghép trực tiếp input vào đường dẫn tuyệt đối. Dùng API path của hệ điều hành, resolve canonical path và xác minh kết quả vẫn nằm trong thư mục gốc được phép.

Ví dụ Python:

```python
from pathlib import Path

BASE = Path("/srv/app/uploads").resolve()

def safe_upload_path(filename):
    candidate = (BASE / filename).resolve()

    if candidate == BASE or BASE not in candidate.parents:
        raise ValueError("path outside upload directory")

    return candidate
```

Ví dụ minh họa cần điều chỉnh theo hệ điều hành và xử lý symlink. Trong môi trường có concurrent file operation, cần chống race condition giữa bước kiểm tra và bước mở file; ưu tiên API mở file an toàn tương đối với directory handle nếu nền tảng hỗ trợ.

Ngoài path traversal, cần kiểm tra:

- Tên file có độ dài giới hạn.
- Ký tự điều khiển và tên dành riêng của hệ điều hành.
- Collision và overwrite.
- Symlink/hardlink.
- Quyền owner và permission.
- Dung lượng lưu trữ và số lượng file.
- Đường dẫn archive khi giải nén.

Không dùng tên file do caller gửi làm tên lưu trữ duy nhất. Có thể tạo ID ngẫu nhiên phía server và lưu tên gốc như metadata đã kiểm tra.

## 11. File upload và kiểm tra nội dung

File upload cần nhiều lớp kiểm tra vì tên file, phần mở rộng và Content-Type do client cung cấp đều có thể bị giả mạo.

Quy trình tham khảo:

1. Xác thực caller và quyền upload vào resource.
2. Giới hạn request size, file size và số lượng file.
3. Allowlist định dạng nghiệp vụ hỗ trợ.
4. Kiểm tra extension, MIME type và file signature/magic bytes.
5. Parse bằng thư viện cập nhật và giới hạn tài nguyên.
6. Quét malware hoặc sandbox theo policy.
7. Đổi tên file thành ID do server tạo.
8. Lưu ngoài web root hoặc trong storage private.
9. Không thực thi file upload; phục vụ qua handler an toàn với Content-Type phù hợp.
10. Ghi metadata, hash và trạng thái kiểm tra.

Không dựa vào một kiểm tra MIME duy nhất. File có thể chứa nhiều định dạng, archive có thể nén lồng nhau hoặc metadata có thể gây lỗi parser. Với archive, giới hạn số entry, độ sâu, tổng kích thước sau giải nén và tỷ lệ nén để giảm nguy cơ decompression bomb.

Nếu ứng dụng tạo preview hoặc chuyển đổi tài liệu, chạy parser trong môi trường cô lập, giới hạn CPU/bộ nhớ/thời gian và quyền filesystem/network.

## 12. URL, redirect và SSRF

Khi nhận URL từ caller, xác định mục đích sử dụng: tạo liên kết, redirect trình duyệt hay server tải tài nguyên. Mỗi trường hợp có rủi ro khác nhau.

Với redirect:

- Ưu tiên relative URL hoặc destination ID do server quản lý.
- Nếu cần URL ngoài, kiểm tra scheme và host theo allowlist.
- Không chỉ kiểm tra chuỗi bắt đầu bằng tên miền mong muốn; parse bằng thư viện URL.
- Xử lý redirect chain và hostname sau redirect.
- Tránh URL dạng userinfo hoặc biểu diễn gây nhầm lẫn.

Với server-side fetch, cần phòng SSRF:

- Chỉ cho phép host hoặc destination đã phê duyệt.
- Chặn loopback, link-local, private network và metadata endpoint nếu không có yêu cầu rõ.
- Resolve DNS và kiểm tra địa chỉ IP theo từng hop.
- Xử lý DNS rebinding và redirect.
- Giới hạn port, protocol, response size và timeout.
- Dùng egress proxy hoặc network policy làm lớp bổ sung.
- Không gửi credential nội bộ tới URL do caller kiểm soát.

Validation URL chỉ là bước đầu; server cần kiểm tra đường mạng thực tế và địa chỉ đích trước khi kết nối.

## 13. Validation trong SQL, command và template

Input validation giúp giảm dữ liệu sai nhưng không nên được dùng thay cho cơ chế tách dữ liệu khỏi cú pháp.

### SQL

Dùng parameterized query hoặc prepared statement. Nếu caller được chọn sort field hoặc tên cột, map giá trị qua allowlist identifier; parameter placeholder thường chỉ áp dụng cho value, không thay thế tên bảng/cột.

```python
cursor.execute(
    "SELECT id, display_name FROM users WHERE tenant_id = %s AND id = %s",
    (tenant_id, user_id)
)
```

Không nối chuỗi user input vào câu SQL. Validation có thể kiểm tra định dạng UUID hoặc miền giá trị, còn parameterization bảo vệ ranh giới giữa dữ liệu và cú pháp SQL.

### Command

Tránh shell interpolation. Dùng API truyền executable và danh sách argument riêng, kiểm tra từng tham số theo allowlist và không cho caller quyết định executable tùy ý. Giới hạn working directory, environment và quyền process.

### Template/output

Input hợp lệ vẫn có thể chứa ký tự đặc biệt. Mã hóa đầu ra theo context ở nơi render. Không dùng validation để cố gắng loại bỏ mọi ký tự có thể gây XSS.

## 14. Parser, Content-Type và giới hạn tài nguyên

Parser là ranh giới quan trọng. Cần giới hạn trước khi parse và trong khi parse.

Các kiểm soát:

- Chỉ chấp nhận Content-Type được hỗ trợ.
- Giới hạn body size và header size.
- Giới hạn số trường, số phần tử và độ sâu object.
- Giới hạn thời gian parse và CPU.
- Giới hạn multipart boundary và số file.
- Từ chối encoding không hợp lệ hoặc mơ hồ.
- Cấu hình XML parser để vô hiệu hóa external entity và DTD không cần thiết.
- Giới hạn archive entries và kích thước sau giải nén.
- Giới hạn regex complexity và tránh catastrophic backtracking.
- Dùng parser được duy trì, cập nhật và có cấu hình an toàn.

Không đọc toàn bộ payload lớn vào bộ nhớ nếu có thể xử lý streaming. Không chỉ kiểm tra kích thước sau khi đã parse vì parser có thể tiêu thụ tài nguyên trước khi validation chạy.

Với JSON, giới hạn depth và số phần tử. Với XML, giới hạn entity expansion và external resource. Với image/document, giới hạn pixel, page, object và thời gian xử lý.

## 15. Unicode, encoding và dữ liệu mơ hồ

Unicode có nhiều cách biểu diễn ký tự nhìn giống nhau. Chuỗi có thể chứa combining mark, ký tự điều khiển, ký tự vô hình hoặc ký tự tương đồng về hình dạng. Điều này có thể gây nhầm lẫn trong tên tài khoản, domain, file path hoặc định danh.

Chính sách nên xác định:

- Charset được chấp nhận, thường là UTF-8 cho giao thức hiện đại.
- Unicode normalization form cho định danh nếu cần.
- Tập ký tự cho username, slug hoặc identifier.
- Cách xử lý control character, null byte và bidi control.
- Quy tắc so sánh không phân biệt hoa thường nếu nghiệp vụ yêu cầu.
- Cách hiển thị và audit giá trị có ký tự vô hình.

Không loại bỏ tùy tiện dấu tiếng Việt hoặc ký tự hợp lệ. Allowlist phải hỗ trợ ngôn ngữ và nghiệp vụ thực tế. Với domain name, dùng quy trình IDNA phù hợp và so sánh dạng canonical.

Validation cần thống nhất với database collation, filesystem và downstream parser để tránh cùng một giá trị được xem là khác ở lớp này nhưng tương đương ở lớp khác.

## 16. Input validation cho message queue và webhook

Message từ queue hoặc webhook cũng là input không tin cậy. Producer nội bộ có thể bị lỗi hoặc bị xâm nhập; message cũ có thể được phát lại.

Kiểm soát:

- Xác thực chữ ký webhook hoặc danh tính producer.
- Kiểm tra timestamp, nonce hoặc idempotency key để giảm replay.
- Validate schema và version.
- Giới hạn message size, array length và nested depth.
- Xác minh tenant/resource ownership.
- Kiểm tra state transition trước side effect.
- Đưa message lỗi vào dead-letter queue theo policy.
- Giới hạn retry và backoff.
- Không log toàn bộ payload nếu chứa secret hoặc dữ liệu cá nhân.
- Ghi correlation ID và producer identity.

Một message có schema hợp lệ vẫn có thể là replay hoặc không được phép trong trạng thái hiện tại. Authentication, replay protection và business validation cần được thực hiện riêng.

## 17. Validation và bảo vệ dữ liệu trong database

Validation nên tồn tại ở application boundary và được củng cố bằng constraint ở database cho invariant cần bảo vệ.

Ví dụ:

- NOT NULL cho trường bắt buộc.
- CHECK constraint cho miền giá trị.
- UNIQUE constraint cho định danh duy nhất.
- Foreign key cho quan hệ tham chiếu.
- Transaction để bảo vệ nhiều thay đổi liên quan.
- Giới hạn độ dài và kiểu dữ liệu ở schema.

Database constraint giúp bảo vệ dữ liệu ngay cả khi có nhiều ứng dụng ghi vào cùng database. Tuy nhiên, constraint không thay thế authorization và logic nghiệp vụ phức tạp.

Khi import dữ liệu lịch sử, xác định cách xử lý record không đạt schema mới. Không âm thầm bỏ dữ liệu hoặc chuyển đổi làm thay đổi ý nghĩa. Tạo báo cáo migration, quarantine record lỗi và lưu bằng chứng xử lý.

## 18. Thông báo lỗi và logging

Thông báo lỗi validation cần rõ ràng cho caller nhưng không làm lộ nội bộ.

Một response phù hợp có thể gồm:

- Mã lỗi ổn định.
- Tên trường hoặc vị trí lỗi.
- Quy tắc bị vi phạm ở mức cần thiết.
- Correlation ID để tra cứu.
- Không có stack trace, secret, SQL, filesystem path hoặc giá trị nhạy cảm.

Không phản hồi lại toàn bộ payload trong lỗi vì request có thể chứa password, token hoặc dữ liệu cá nhân. Log nội bộ cần ghi nguồn, operation, field path, rule ID và correlation ID; hạn chế ghi giá trị thực tế.

Cần phân biệt lỗi validation thông thường với dấu hiệu tấn công. Nhiều request sai định dạng, payload vượt giới hạn hoặc pattern probing có thể tạo cảnh báo, nhưng một request lỗi đơn lẻ không tự động chứng minh hành vi độc hại.

## 19. Kiểm thử input validation

Kiểm thử cần bao phủ dữ liệu hợp lệ, không hợp lệ, biên, biến thể encoding và các tương tác giữa trường.

| Nhóm | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Positive | Request đúng schema và nghiệp vụ | Được xử lý |
| Required | Thiếu trường bắt buộc | Bị từ chối |
| Type | Gửi string thay cho integer | Bị từ chối |
| Range | Số âm hoặc vượt max | Bị từ chối |
| Length | Chuỗi quá dài | Bị từ chối trước side effect |
| Nullability | Gửi null cho trường không nullable | Bị từ chối |
| Unknown field | Gửi role/isAdmin ngoài schema | Không được bind hoặc thay đổi quyền |
| Nested | Object sâu hoặc array quá lớn | Bị chặn theo giới hạn |
| Unicode | Ký tự kết hợp hoặc control character | Xử lý theo policy thống nhất |
| Path | Path traversal hoặc symlink | Không truy cập ngoài vùng cho phép |
| Upload | Extension giả, MIME không khớp, archive bomb | Bị từ chối hoặc quarantine |
| URL | Scheme/host ngoài allowlist | Bị từ chối |
| Parser | Content-Type sai hoặc payload malformed | Lỗi an toàn, không crash |
| Replay | Webhook timestamp/nonce lặp | Bị từ chối theo policy |
| Resource | Body lớn hoặc parse chậm | Giới hạn và timeout có hiệu lực |

Bổ sung:

- Boundary-value analysis cho min, max và giá trị sát biên.
- Property-based testing để sinh nhiều đầu vào theo invariant.
- Fuzz testing cho parser và endpoint có rủi ro.
- Regression test cho từng lỗi đã sửa.
- Contract test giữa service.
- Negative authorization test riêng để chứng minh validation không bị nhầm với quyền.

Dùng payload thử nghiệm trong môi trường được phép. Fuzz parser tốn tài nguyên cần chạy với timeout, memory limit và môi trường cô lập.

## 20. Quy trình triển khai validation

Một quy trình hardening thực tế:

1. Lập inventory tất cả input boundary và parser.
2. Xác định schema và business invariant của từng operation.
3. Định nghĩa allowlist, type, format, length, range và resource limit.
4. Chuẩn hóa dữ liệu theo một quy tắc nhất quán.
5. Chọn thư viện parser/validator được duy trì.
6. Validate server-side trước side effect.
7. Dùng parameterized query, safe API và output encoding tại sink tương ứng.
8. Thiết lập thông báo lỗi và logging không lộ dữ liệu.
9. Viết positive, negative, boundary, fuzz và regression test.
10. Triển khai theo từng service và theo dõi lỗi validation.
11. Đo tỷ lệ reject, top rule và false positive.
12. Rà soát schema khi API, data model hoặc dependency thay đổi.

Mỗi rule nên có owner, lý do nghiệp vụ, mức giới hạn, nguồn contract và test. Tránh tạo regex hoặc rule tùy tiện mà không có tài liệu và kiểm thử.

## 21. Tình huống minh họa: API import danh sách người dùng

Một API cho phép quản trị viên import danh sách người dùng bằng CSV. Phiên bản ban đầu chỉ kiểm tra phần mở rộng `.csv`, đọc toàn bộ file vào bộ nhớ và chuyển từng dòng trực tiếp vào database.

**Rủi ro phát hiện**

- File có thể không phải CSV thực sự.
- File rất lớn có thể tiêu thụ bộ nhớ.
- Một dòng có thể có quá nhiều cột hoặc ký tự không hợp lệ.
- Trường role/tenant có thể bị gửi từ file.
- Dữ liệu có thể chứa công thức bảng tính hoặc giá trị sai định dạng.
- Import có thể tạo người dùng trùng hoặc gán sai tenant.

**Thiết kế validation**

- Xác thực người upload và quyền import trong tenant.
- Giới hạn file size, số dòng, số cột và thời gian xử lý.
- Parse CSV bằng thư viện chuẩn, quy định encoding và delimiter.
- Xác minh header theo schema và từ chối cột không được hỗ trợ.
- Kiểm tra email, tên, enum và các trường bắt buộc.
- Server gán tenant và role theo policy; không tin các trường này từ file.
- Dùng transaction hoặc staging table để kiểm tra trước khi commit.
- Quarantine dòng lỗi và báo cáo lỗi theo row number mà không phản hồi dữ liệu nhạy cảm.
- Ghi audit log, import ID và người thực hiện.

**Kiểm chứng**

Thử file hợp lệ, file giả extension, file quá lớn, thiếu cột, thừa cột, dòng có dữ liệu sai kiểu, email trùng, tenant giả và file có encoding không hợp lệ. Xác nhận không có side effect một phần ngoài policy và dữ liệu không được gán sai quyền.

## 22. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ validate ở frontend | Request trực tiếp bỏ qua được | Validate ở server |
| Dùng denylist ký tự | Bỏ sót biến thể encoding và cú pháp | Allowlist theo schema và nghiệp vụ |
| Chỉ kiểm tra kiểu | Giá trị vẫn có thể vượt miền hoặc gây tốn tài nguyên | Thêm range, length, depth và limits |
| Validate trước canonicalization sai thứ tự | Dữ liệu có thể đổi nghĩa sau decode | Chuẩn hóa theo pipeline thống nhất |
| Bind toàn bộ request vào entity | Mass assignment và sửa trường nhạy cảm | DTO, allowlist và mapping thủ công |
| Tin dữ liệu từ service nội bộ | Lỗi hoặc compromise lan qua trust boundary | Validate tại mỗi service boundary |
| Dùng validation thay SQL parameterization | Injection vẫn có thể xảy ra | Prepared statement và allowlist identifier |
| Chỉ kiểm tra file extension | File giả hoặc parser exploit | MIME, magic bytes, parser và sandbox |
| Không giới hạn body/depth | DoS qua parser và tiêu thụ tài nguyên | Size, depth, timeout và concurrency limits |
| Regex phức tạp | Catastrophic backtracking | Regex đơn giản hoặc parser chuyên dụng |
| Trả toàn bộ payload trong lỗi | Rò rỉ secret và dữ liệu cá nhân | Lỗi tối thiểu, correlation ID |
| Không kiểm tra response/downstream | Dữ liệu sai tiếp tục lan truyền | Contract validation và kiểm tra tại boundary |

## 23. Checklist triển khai

### Thiết kế và ranh giới

- [ ] Đã liệt kê mọi nguồn input và parser.
- [ ] Có schema và owner cho từng operation/message.
- [ ] Dùng allowlist theo kiểu, định dạng, miền và cấu trúc.
- [ ] Phân biệt required, null, empty và unknown field.
- [ ] Xác định canonicalization và Unicode policy.
- [ ] Kiểm tra server-side trước side effect.

### Giới hạn và xử lý an toàn

- [ ] Có body size, field length, array count, depth và timeout limit.
- [ ] Parser và thư viện được cập nhật.
- [ ] File upload được kiểm tra nội dung và lưu ở vùng an toàn.
- [ ] Path được resolve và kiểm tra vùng gốc.
- [ ] URL và server-side fetch có allowlist, SSRF controls.
- [ ] SQL dùng parameterized query.
- [ ] Command không dùng shell interpolation không an toàn.
- [ ] Lỗi không tiết lộ stack trace hoặc dữ liệu nhạy cảm.

### Kiểm thử và duy trì

- [ ] Có positive, negative và boundary test.
- [ ] Có test unknown field và mass assignment.
- [ ] Có fuzz/property-based test cho parser phù hợp.
- [ ] Có regression test cho lỗi đã phát hiện.
- [ ] Có log rule ID, correlation ID và tỷ lệ reject.
- [ ] Schema được version và review khi thay đổi.
- [ ] Có owner và quy trình cập nhật validation rules.

## 24. Bài tập thực hành

**Bài tập 1: Thiết kế schema**

Chọn một API nhận thông tin người dùng hoặc đơn hàng. Viết schema gồm required, type, range, format, enum, nullability và unknown-field policy. Xác định trường nào server tự gán.

**Bài tập 2: Kiểm tra canonicalization**

Tạo bộ test cho URL path hoặc tên file có percent-encoding, Unicode normalization và ký tự điều khiển. Xác định pipeline decode/normalize và chứng minh cùng một giá trị không được hiểu khác nhau giữa gateway và ứng dụng.

**Bài tập 3: An toàn file upload**

Thiết kế quy trình upload ảnh hoặc tài liệu với giới hạn size, MIME/signature check, parser, sandbox, storage path và response. Tạo test cho extension giả, file quá lớn và archive có tổng dung lượng sau giải nén vượt ngưỡng.

**Bài tập 4: Ngăn mass assignment**

Tạo request cập nhật hồ sơ có thêm trường role, tenantId và accountStatus. Viết test chứng minh các trường này không được gán từ client và authorization vẫn được kiểm tra theo object.

**Bài tập 5: Kiểm thử parser và giới hạn**

Tạo payload hợp lệ, malformed, quá sâu, quá lớn và có số vượt range. Ghi lại response, resource usage, log và xác nhận không có side effect khi validation thất bại.

**Tiêu chí hoàn thành**

Người học hoàn thành khi xác định được input boundary, xây dựng allowlist và schema phù hợp, kiểm tra server-side trước side effect, giới hạn tài nguyên, xử lý dữ liệu mơ hồ và chứng minh bằng test rằng input không hợp lệ bị từ chối an toàn.

## Thuật ngữ

- **Input validation:** Xác thực dữ liệu đầu vào theo schema và quy tắc nghiệp vụ.
- **Allowlist:** Danh sách hoặc tập giá trị được phép.
- **Denylist:** Danh sách giá trị hoặc mẫu bị cấm.
- **Canonicalization:** Chuẩn hóa các biểu diễn tương đương về dạng chuẩn.
- **Schema:** Hợp đồng mô tả cấu trúc, kiểu và giới hạn dữ liệu.
- **Mass assignment:** Gán hàng loạt thuộc tính request vào model nội bộ mà không chọn lọc.
- **Parser:** Thành phần phân tích dữ liệu theo một định dạng.
- **Boundary value:** Giá trị nằm tại hoặc gần giới hạn hợp lệ.
- **Fuzz testing:** Kiểm thử bằng cách tạo nhiều đầu vào đa dạng hoặc bất thường.
- **SSRF:** Lỗ hổng khiến server gửi request tới đích ngoài ý muốn theo input của caller.
- **Decompression bomb:** File nén nhỏ nhưng tạo dữ liệu giải nén rất lớn.
- **Business invariant:** Điều kiện nghiệp vụ phải luôn đúng đối với dữ liệu hoặc trạng thái hệ thống.

Input validation tạo ranh giới rõ giữa dữ liệu không tin cậy và logic ứng dụng. Khi schema được thiết kế tối thiểu, dữ liệu được chuẩn hóa nhất quán, giới hạn tài nguyên được áp dụng trước khi parse và kiểm thử bao phủ các trường hợp bất thường, ứng dụng giảm được nhiều lỗi phát sinh từ dữ liệu sai hoặc có chủ đích gây hại. Kết hợp validation với authorization, parameterized query và output encoding giúp bảo vệ toàn bộ luồng xử lý dữ liệu.

