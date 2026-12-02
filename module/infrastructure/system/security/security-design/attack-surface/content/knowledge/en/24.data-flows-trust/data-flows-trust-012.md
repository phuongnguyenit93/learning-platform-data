# Serialization boundary (ranh giới tuần tự hóa dữ liệu)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích serialization và deserialization tạo ra ranh giới xử lý dữ liệu như thế nào trong API, hàng đợi, tệp, cache và giao tiếp giữa dịch vụ.
- Nhận diện rủi ro khi dữ liệu không tin cậy đi vào parser hoặc được chuyển thành object có hành vi.
- Phân biệt tính hợp lệ về cú pháp, tính hợp lệ theo schema, ý nghĩa nghiệp vụ và quyền thực hiện hành động.
- Thiết kế quy trình giải tuần tự hóa có giới hạn kiểu, độ sâu, kích thước, thời gian và tài nguyên.
- Bảo vệ chữ ký, canonicalization, encoding và các bước chuyển đổi dữ liệu xuyên suốt luồng.
- Lập kế hoạch kiểm thử và giám sát các điểm tuần tự hóa trong bề mặt tấn công.

## 1. Serialization boundary là gì?

Serialization (tuần tự hóa) chuyển dữ liệu hoặc cấu trúc trong bộ nhớ thành một biểu diễn có thể lưu trữ hoặc truyền đi, chẳng hạn JSON, XML, YAML, Protocol Buffers, CBOR hoặc một định dạng nhị phân riêng. Deserialization (giải tuần tự hóa) đọc biểu diễn đó và tái tạo cấu trúc dữ liệu trong chương trình.

**Serialization boundary** là điểm mà dữ liệu đi qua một bộ mã hóa, bộ giải mã, parser hoặc bộ chuyển đổi kiểu để đổi từ một biểu diễn sang một biểu diễn khác. Ranh giới này xuất hiện ở nhiều nơi:

- Trình duyệt gửi JSON đến API và API phân tích request body.
- Dịch vụ ghi sự kiện vào message broker; worker đọc và dựng lại sự kiện.
- Ứng dụng lưu object vào cache hoặc database rồi khôi phục khi đọc.
- Người dùng tải tệp CSV, XML, YAML, ảnh hoặc tài liệu lên hệ thống.
- Dịch vụ nhận payload từ webhook hoặc tích hợp với đối tác.
- Một thành phần chuyển dữ liệu từ JSON sang Protobuf, XML sang object nội bộ hoặc từ schema cũ sang schema mới.

Mỗi ranh giới đều có thể mở rộng bề mặt tấn công vì parser phải xử lý dữ liệu có thể bị thay đổi, bị cắt cụt, sai định dạng hoặc được tạo có chủ đích để kích hoạt đường xử lý bất thường. Khi parser dựng dữ liệu thành object, lỗi có thể đi xa hơn việc từ chối một chuỗi sai cú pháp: chương trình có thể cấp phát quá nhiều bộ nhớ, đi vào vòng lặp tốn CPU, tạo object ngoài dự kiến hoặc gọi logic khởi tạo không an toàn.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, cần kiểm kê các điểm tuần tự hóa như một phần của điểm vào, luồng dữ liệu và ranh giới tin cậy. Hãy xác định nguồn dữ liệu, định dạng, thư viện parser, cấu hình, kiểu được phép, consumer và quyền mà dữ liệu có thể ảnh hưởng.

## 2. Phân biệt các bước kiểm tra

Một payload có thể hợp lệ ở một bước nhưng vẫn không an toàn ở bước tiếp theo. Không nên gộp tất cả thành một kết luận “dữ liệu hợp lệ”.

| Lớp kiểm tra | Điều được xác nhận | Ví dụ | Điều chưa được xác nhận |
|---|---|---|---|
| Framing và transport | Ranh giới thông điệp, độ dài và kênh truyền được xử lý đúng. | Request có body trong giới hạn; frame không bị cắt. | Nội dung bên trong có đúng định dạng hay không. |
| Cú pháp (syntax) | Byte hoặc văn bản tuân theo cú pháp định dạng. | JSON parse thành công; XML well-formed. | Các trường có đúng kiểu và ý nghĩa nghiệp vụ hay không. |
| Schema và kiểu | Cấu trúc, trường, kiểu, phiên bản và miền giá trị cơ bản phù hợp hợp đồng. | `amount` là số thập phân trong miền cho phép; trường bắt buộc có mặt. | Người gửi có quyền yêu cầu hành động đó hay không. |
| Ngữ nghĩa nghiệp vụ | Quan hệ và trạng thái dữ liệu hợp lý trong ngữ cảnh hệ thống. | Đơn hàng tồn tại; tiền tệ và số tiền khớp giao dịch. | Chủ thể có được phép thay đổi đơn hàng hay không. |
| Xác thực và phân quyền | Danh tính nguồn và quyền đối với tài nguyên, hành động được xác minh. | Token hợp lệ; người gọi có quyền cập nhật đúng đơn hàng. | Dữ liệu có an toàn khi render, truy vấn hoặc chuyển tiếp sang parser khác hay không. |

JSON parser chấp nhận `{"role":"admin"}` chỉ xác nhận đây là JSON hợp lệ. Schema có thể xác nhận `role` là chuỗi. Cả hai bước không chứng minh người gửi được quyền tự chọn vai trò. Tương tự, XML well-formed không đồng nghĩa XML an toàn; một object được dựng thành công không đồng nghĩa object đó đáng tin.

## 3. Vì sao ranh giới tuần tự hóa là điểm tấn công?

### Parser xử lý dữ liệu do nguồn khác kiểm soát

Parser thường là thư viện phức tạp, xử lý nhiều trường hợp biên và có thể có lỗi triển khai. Kẻ tấn công có thể gửi dữ liệu sai cấu trúc, nesting quá sâu, số lượng phần tử quá lớn, chuỗi rất dài, giá trị số cực đoan hoặc tổ hợp trường khiến parser tiêu tốn tài nguyên bất thường.

### Deserialization có thể tạo object mang hành vi

Một số framework và định dạng cho phép chỉ định kiểu cụ thể, kiểu đa hình, class name, tag hoặc object graph. Nếu ứng dụng cho phép payload chọn kiểu tùy ý, quá trình dựng object có thể kích hoạt constructor, hook, callback hoặc phương thức khôi phục trạng thái. Trong môi trường có class nguy hiểm hoặc thư viện phụ thuộc không an toàn, điều này có thể dẫn tới thực thi hành vi ngoài dự kiến, đọc/ghi tệp, truy cập mạng nội bộ hoặc thực thi mã.

Rủi ro thường được gọi là insecure deserialization. Không phải mọi định dạng serialization đều tự động thực thi mã; mức độ nguy hiểm phụ thuộc định dạng, thư viện, cấu hình, kiểu được phép và các gadget có sẵn trong runtime. Dù vậy, thiết kế an toàn nên tránh dựng object tùy ý từ dữ liệu không tin cậy.

### Khác biệt giữa các parser có thể làm lệch quyết định

Hai thành phần có thể diễn giải cùng một dữ liệu khác nhau do quy tắc về duplicate key, Unicode, số, ngày giờ, null, kiểu boolean, encoding hoặc canonicalization. Nếu gateway kiểm tra theo một cách nhưng dịch vụ phía sau parse theo cách khác, kẻ tấn công có thể vượt qua kiểm tra ở lớp trước và kích hoạt hành vi ở lớp sau.

### Dữ liệu có thể đi qua nhiều ranh giới liên tiếp

Một request có thể được parse thành object, chuẩn hóa, serialize vào queue, parse lại ở worker, lưu vào database rồi serialize cho một API khác. Mỗi bước có thể thay đổi biểu diễn, mất metadata nguồn gốc hoặc làm xuất hiện ý nghĩa mới. Kiểm tra ở điểm đầu không bảo đảm dữ liệu vẫn an toàn sau mọi biến đổi.

## 4. Các nhóm rủi ro cần nhận diện

| Nhóm rủi ro | Cách xảy ra | Hậu quả có thể có |
|---|---|---|
| Insecure object deserialization | Payload điều khiển class, type metadata hoặc object graph được dựng. | Gọi logic ngoài dự kiến, truy cập tài nguyên hoặc thực thi mã tùy điều kiện runtime. |
| Type confusion và polymorphic abuse | Bộ giải mã chấp nhận kiểu con hoặc subtype không nằm trong hợp đồng. | Bypass kiểm tra, ép kiểu sai, kích hoạt nhánh xử lý đặc quyền. |
| Parser differential | Các lớp parse cùng payload theo quy tắc khác nhau. | Bypass gateway, chữ ký hoặc kiểm tra schema; diễn giải sai trường. |
| Duplicate key và ambiguity | Một đối tượng chứa nhiều khóa trùng hoặc biểu diễn mơ hồ. | Gateway và ứng dụng chọn giá trị khác nhau. |
| Resource exhaustion | Payload lớn, sâu, nhiều phần tử, nén quá mức hoặc cấu trúc gây CPU cao. | Cạn RAM, CPU, thread, disk hoặc làm nghẽn dịch vụ. |
| XML external entity (XXE) | XML parser xử lý external entity hoặc DTD không cần thiết. | Đọc tài nguyên cục bộ, gọi mạng ngoài ý muốn hoặc gây SSRF tùy cấu hình. |
| Unsafe YAML tags / constructors | YAML loader cho phép tag hoặc constructor có thể tạo kiểu tùy ý. | Dựng object không mong muốn hoặc kích hoạt hành vi trong runtime. |
| Encoding và canonicalization | Các biểu diễn Unicode, percent encoding, dấu phân cách hoặc số được chuẩn hóa không nhất quán. | Vượt kiểm tra, sai chữ ký hoặc sai định danh tài nguyên. |
| Schema/version drift | Producer và consumer dùng hợp đồng khác phiên bản. | Mất trường, đổi ý nghĩa, fallback nguy hiểm hoặc lỗi xử lý. |
| Framing và truncation | Độ dài thông điệp, ranh giới frame hoặc giải nén không được kiểm tra. | Ghép thông điệp sai, bỏ qua phần dữ liệu hoặc parser mất đồng bộ. |

Khi đánh giá rủi ro, hãy xét cả khả năng khai thác lẫn vị trí của parser. Một parser trong worker có quyền đọc nhiều bucket hoặc gọi dịch vụ nội bộ có tác động lớn hơn parser cô lập chỉ có quyền xử lý một tệp tạm thời.

## 5. Thiết kế ranh giới giải tuần tự hóa an toàn

### Chọn định dạng và parser có chủ đích

Ưu tiên định dạng có hợp đồng rõ ràng và thư viện được duy trì. Với API và sự kiện, JSON có schema thường dễ kiểm soát hơn object serialization gắn chặt với runtime. Với giao tiếp nội bộ có yêu cầu hiệu năng hoặc schema chặt, có thể dùng Protobuf hoặc định dạng nhị phân có đặc tả rõ. Chọn định dạng không thay thế việc cấu hình parser an toàn.

Tránh dùng cơ chế native object serialization để trao đổi dữ liệu với người dùng, đối tác hoặc giữa các miền tin cậy khác nhau. Các định dạng như Java native serialization, PHP `unserialize`, Python `pickle` và các cơ chế tương tự có thể dựng object hoặc gọi hook đặc thù runtime; chỉ dùng khi dữ liệu và môi trường thực sự nằm trong ranh giới kiểm soát chặt, đồng thời có biện pháp bảo vệ phù hợp. Không giải tuần tự hóa dữ liệu không tin cậy bằng các cơ chế này.

### Dùng allowlist kiểu và cấu trúc

- Ánh xạ payload vào DTO hoặc cấu trúc dữ liệu đơn giản chỉ chứa trường cần thiết.
- Tắt polymorphic typing hoặc auto type nếu ứng dụng không cần.
- Nếu cần polymorphism, định nghĩa tập subtype cụ thể và allowlist rõ ràng.
- Không lấy tên class, tên module hoặc đường dẫn constructor từ payload để nạp động.
- Không cho payload điều khiển callback, factory, plugin, serializer tùy ý hoặc tham chiếu object tùy ý.
- Loại bỏ trường không được hỗ trợ theo chính sách rõ ràng; không âm thầm diễn giải trường lạ thành quyền hoặc cấu hình.

### Đặt giới hạn tài nguyên trước và trong khi parse

Giới hạn cần được áp dụng ở nhiều lớp vì kiểm tra sau parse có thể đã quá muộn:

- Kích thước body hoặc frame tối đa trước khi đọc toàn bộ vào bộ nhớ.
- Thời gian đọc, timeout parse và deadline xử lý tổng thể.
- Độ sâu nesting, số phần tử, số trường, độ dài chuỗi và kích thước số.
- Tỷ lệ giải nén tối đa và tổng dung lượng sau giải nén.
- Số object hoặc node được phép tạo; giới hạn bộ nhớ và concurrency của worker.
- Giới hạn số bản ghi trong batch và số lần retry.

Không chỉ dựa vào `Content-Length`, vì header có thể thiếu hoặc sai. Khi streaming, cần đếm byte thực tế và dừng khi vượt ngưỡng. Nếu có nén, phải giới hạn cả dữ liệu nén lẫn dữ liệu sau giải nén để tránh compression bomb.

### Kiểm tra schema nghiêm ngặt

Xác định trường bắt buộc, trường tùy chọn, kiểu dữ liệu, miền giá trị, độ dài, pattern, số lượng phần tử, quy tắc unknown field và phiên bản schema. Tránh ép kiểu ngầm như chuyển chuỗi tùy ý thành số hoặc chấp nhận nhiều định dạng ngày giờ không thống nhất. Với số tiền, định nghĩa chính xác đơn vị, scale, rounding và currency; không dựa vào số dấu phẩy động nhị phân nếu yêu cầu nghiệp vụ cần số thập phân chính xác.

Kiểm tra quan hệ giữa trường và trạng thái nghiệp vụ sau khi parse. Ví dụ `status=PAID` không được tự động chấp nhận chỉ vì enum hợp lệ; phải đối chiếu giao dịch và transition được phép từ trạng thái hiện tại.

### Xử lý lỗi an toàn

Parser lỗi phải dẫn tới từ chối hoặc cách ly payload theo chính sách. Không tự động chuyển sang parser ít nghiêm ngặt hơn, bỏ qua xác minh chữ ký hoặc dùng chế độ permissive để “cố đọc”. Thông báo lỗi trả cho client nên ngắn gọn; log nội bộ có mã lỗi và vị trí cần thiết nhưng không lưu nguyên payload nhạy cảm hoặc bí mật.

## 6. Encoding, canonicalization và chữ ký

Canonicalization là việc chuyển dữ liệu sang một biểu diễn chuẩn để các thành phần tính toán hoặc so sánh nhất quán. Đây là vấn đề quan trọng khi dữ liệu được ký, băm, so khớp chính sách hoặc dùng làm khóa định danh.

Ví dụ, hai JSON object có thể mang cùng ý nghĩa nhưng khác thứ tự khóa hoặc cách escape chuỗi. Nếu chữ ký được tính trên raw bytes, mọi thay đổi byte đều có thể làm chữ ký khác. Nếu chữ ký được tính trên canonical representation, producer và consumer phải dùng đúng cùng thuật toán canonicalization và cùng quy tắc parse.

Các nguyên tắc thực hành:

1. Xác định rõ chữ ký bao phủ raw bytes, một tập header, timestamp hay canonical representation; tuân theo đặc tả của giao thức.
2. Khi ký raw body, xác minh chữ ký trên đúng byte sequence đã nhận trước khi parse hoặc biến đổi nội dung.
3. Khi giao thức yêu cầu canonicalization, dùng implementation chuẩn và thống nhất phiên bản; không tự viết quy tắc sắp xếp khóa hoặc chuẩn hóa Unicode.
4. Từ chối duplicate key và các biểu diễn mơ hồ nếu chúng có thể khiến producer, gateway và consumer diễn giải khác nhau.
5. Xác định charset và encoding rõ ràng; tránh fallback tùy tiện giữa UTF-8, UTF-16 hoặc encoding theo locale.
6. Sau khi parse và xác minh chữ ký, vẫn phải kiểm tra schema, nguồn gốc, tính mới, quyền và ngữ nghĩa nghiệp vụ.

Chữ ký hợp lệ chỉ cung cấp bằng chứng theo phạm vi mà chữ ký bao phủ. Nó không chứng minh payload đúng nghiệp vụ, chưa bị phát lại, hoặc người gửi được phép thay đổi tài nguyên đích.

## 7. Ví dụ định dạng và cấu hình parser

### JSON API

Với JSON, cần quyết định cách xử lý duplicate key, số rất lớn, `null`, trường không biết và độ sâu nesting. Một số thư viện giữ giá trị cuối cùng khi khóa trùng, thư viện khác có thể giữ giá trị đầu tiên hoặc báo lỗi. Nếu API gateway và ứng dụng khác hành vi, request có thể được kiểm tra một nội dung nhưng thực thi nội dung khác.

Ví dụ payload:

```json
{
  "account_id": "acct-204",
  "amount": "125.50",
  "currency": "VND",
  "memo": "Thanh toán hóa đơn"
}
```

Ứng dụng nên parse bằng parser có giới hạn, từ chối khóa trùng, xác thực schema và kiểm tra `account_id` theo danh tính người gọi ở phía máy chủ. Trường `amount` nên có kiểu và quy tắc biểu diễn được định nghĩa trong hợp đồng; không để mỗi thành phần tự chọn cách parse số.

### XML

Nếu không cần DTD và external entity, hãy tắt chúng. Tắt external general entities, external parameter entities và truy cập mạng/tệp từ parser; giới hạn entity expansion, độ sâu và kích thước. Cấu hình cần được xác minh trên đúng thư viện và phiên bản runtime đang triển khai. Nếu chỉ cần trao đổi dữ liệu đơn giản, cân nhắc định dạng ít tính năng hơn.

### YAML

YAML có hệ thống tag và kiểu phong phú. Với nội dung từ bên ngoài, dùng safe loader chỉ tạo các kiểu dữ liệu cơ bản; không cho custom constructor hoặc tag tùy ý. Hạn chế alias expansion, độ sâu và số node. Tài liệu cấu hình nội bộ cũng cần được bảo vệ quyền ghi vì một file cấu hình có thể tác động đến hành vi của dịch vụ.

### Binary formats và schema registry

Protobuf, Avro hoặc CBOR vẫn cần giới hạn kích thước, độ sâu và số trường. Schema registry giúp quản lý tương thích nhưng không tự xác thực nguồn gửi hay quyền nghiệp vụ. Cần kiểm soát ai được publish schema, quy trình review thay đổi, compatibility mode và cách consumer xử lý field mới hoặc enum chưa biết.

## 8. Ví dụ thực tế: API nhận dữ liệu và chuyển vào queue

Giả sử API nhận request tạo lệnh chuyển tiền, sau đó phát sự kiện cho worker xử lý. Nếu API parse JSON rồi serialize object tùy ý vào queue, ranh giới tin cậy bị kéo dài sang worker. Worker không nên giả định sự kiện đã được xác thực chỉ vì nó đến từ broker nội bộ.

```mermaid
flowchart LR
    A[Client / T0] --> B[HTTP framing và giới hạn body]
    B --> C[JSON parser an toàn]
    C --> D[Schema và quy tắc nghiệp vụ]
    D --> E[Authentication và authorization]
    E --> F[DTO sự kiện allowlist]
    F --> G[Message broker]
    G --> H[Worker parse và kiểm tra schema/version]
    H --> I[Kiểm tra quyền, trạng thái và idempotency]
    I --> J[(Ledger / database)]
```

Ở API, kiểm tra kích thước trước khi parse, từ chối JSON mơ hồ, xác thực schema, đối chiếu tài khoản và quyền người gọi. Sau đó tạo một event DTO mới chỉ gồm các trường cần thiết, gắn event ID, schema version và metadata nguồn gốc. Không serialize nguyên object request hoặc object framework chứa session, quyền hay tham chiếu nội bộ.

Ở worker, xác minh producer hoặc quyền truy cập queue theo cơ chế của broker, kiểm tra version và schema lần nữa, giới hạn payload, chống xử lý lặp và kiểm tra trạng thái tài nguyên trước khi ghi. Worker có thể nhận message từ retry, dead-letter queue hoặc producer khác; do đó cần xác minh điều kiện tại consumer.

Ví dụ giả mã:

```text
function createTransfer(request, principal):
    body = readBodyWithLimit(request, MAX_BODY_BYTES)
    input = parseJsonStrict(body,
        rejectDuplicateKeys = true,
        maxDepth = 16,
        maxStringBytes = 4096,
        maxNumberDigits = 32)

    validateSchema(input, TransferRequestV1)
    validateBusinessRules(input)
    authorize(principal, "transfer:create", input.sourceAccount)

    event = TransferRequestedV1(
        eventId = newEventId(),
        sourceAccount = input.sourceAccount,
        destination = input.destination,
        amount = parseExactDecimal(input.amount),
        currency = input.currency,
        actorId = principal.subject)

    publishToAuthorizedQueue(serializeJson(event))
```

Đây là giả mã mô tả thứ tự và ranh giới kiểm soát. Các tên hàm, giới hạn và schema cần được thay bằng thư viện, hợp đồng và ngưỡng phù hợp với hệ thống thực tế. Worker vẫn phải thực hiện kiểm tra riêng trước khi áp dụng sự kiện.

## 9. Ví dụ thực tế: xử lý tệp do đối tác gửi

Một đối tác gửi tệp XML nén theo lịch. Pipeline nhận tệp có thể gồm các bước:

1. Xác thực kênh và nguồn gửi theo hợp đồng tích hợp; lưu mã đối tác, thời điểm nhận và hash của tệp gốc.
2. Giới hạn kích thước tệp nén, loại nội dung, thời gian tải và số lần gửi.
3. Giải nén trong vùng tạm cô lập, giới hạn tổng kích thước sau giải nén và số entry nếu là archive.
4. Dùng XML parser đã tắt DTD/external entity; giới hạn độ sâu, số node và thời gian parse.
5. Kiểm tra schema phiên bản được phép, sau đó kiểm tra quy tắc nghiệp vụ và quan hệ giữa các bản ghi.
6. Chuyển dữ liệu sang DTO nội bộ allowlist; không giữ lại class metadata hoặc cấu trúc tùy ý từ parser.
7. Đối chiếu tenant, quyền đối tác, khóa định danh và tính mới; xử lý idempotent trước khi ghi.
8. Cách ly tệp lỗi, ghi mã lý do và cho phép phát lại có kiểm soát sau khi xử lý nguyên nhân.

Hash của tệp giúp nhận diện nội dung byte đã nhận; nó không chứng minh nguồn gửi nếu không có cơ chế xác thực đi kèm. Chữ ký của đối tác giúp xác minh nguồn và tính toàn vẹn trong phạm vi đã ký; vẫn phải kiểm tra schema, quyền và nội dung nghiệp vụ.

## 10. Quản lý schema và thay đổi phiên bản

Serialization boundary thường tồn tại lâu hơn một phiên bản ứng dụng. Producer có thể được nâng cấp trước consumer, message có thể nằm trong queue nhiều giờ, dữ liệu cache có thể tồn tại qua một lần deploy và tệp lưu trữ có thể được đọc lại sau nhiều năm. Vì vậy, schema evolution là một phần của thiết kế an toàn.

- Gắn schema version rõ ràng vào thông điệp hoặc envelope.
- Định nghĩa chính sách tương thích: field mới có bắt buộc không, consumer cũ xử lý ra sao, enum mới được từ chối hay đưa vào trạng thái unknown.
- Không tái sử dụng field cũ cho ý nghĩa hoặc đơn vị mới.
- Với thay đổi không tương thích, dùng version mới hoặc migration có kiểm soát.
- Kiểm tra schema tại cả producer và consumer; không chỉ dựa vào registry.
- Kiểm soát quyền tạo và publish schema, review thay đổi có thể làm nới lỏng validation.
- Lưu mẫu dữ liệu kiểm thử đại diện và trường hợp biên cho các phiên bản còn được hỗ trợ.
- Có thời hạn loại bỏ schema cũ và kế hoạch xử lý message tồn đọng.

Khi chuyển đổi giữa hai schema, ghi lại phiên bản nguồn, phiên bản đích và quy tắc mapping. Trường bị bỏ, đổi tên hoặc chuyển kiểu có thể làm mất thông tin bảo mật hoặc quyền sở hữu nếu migration không được thiết kế cẩn thận.

## 11. Kiểm thử serialization boundary

Kiểm thử cần bao phủ định dạng, thư viện, cấu hình và các đường đi thực tế. Các nhóm ca nên có:

| Nhóm | Ca kiểm thử tiêu biểu | Kết quả mong đợi |
|---|---|---|
| Cú pháp | JSON/XML/YAML sai cú pháp, byte không hợp lệ, payload bị cắt. | Từ chối có kiểm soát; parser không crash hoặc rơi vào fallback yếu hơn. |
| Duplicate và ambiguity | JSON duplicate key, Unicode tương đương, encoding không thống nhất. | Từ chối hoặc xử lý theo một quy tắc duy nhất được tài liệu hóa. |
| Schema và kiểu | Thiếu field, field lạ, sai kiểu, enum chưa biết, số vượt miền. | Không tạo hành động ngoài hợp đồng; lỗi được phân loại rõ. |
| Object construction | Type metadata, class name, tag hoặc subtype không nằm trong allowlist. | Không nạp kiểu tùy ý; payload bị từ chối. |
| Resource exhaustion | Payload lớn, nesting sâu, nhiều phần tử, chuỗi dài, archive expansion. | Bị chặn trong giới hạn; dịch vụ vẫn đáp ứng các request hợp lệ khác. |
| XML/YAML đặc thù | DTD, external entity, alias expansion, custom tag. | Tính năng nguy hiểm bị vô hiệu hóa hoặc payload bị từ chối. |
| Chữ ký | Raw body thay đổi, canonicalization khác, timestamp cũ, chữ ký sai. | Xác minh thất bại đúng cách; không parse/áp dụng theo luồng tin cậy. |
| Schema evolution | Message phiên bản cũ/mới, field thêm/bỏ, enum mới. | Consumer xử lý theo compatibility policy và không nâng quyền ngoài ý muốn. |
| Luồng nhiều chặng | Parse → transform → serialize → queue → parse lại. | Metadata nguồn gốc và quy tắc kiểm soát được duy trì ở từng chặng. |

Fuzzing hữu ích để khám phá parser crash, vòng lặp, lỗi bộ nhớ và trường hợp biên. Chỉ fuzz trong môi trường được phép, có giới hạn tài nguyên và dữ liệu thử nghiệm. Regression corpus nên lưu payload đã phát hiện lỗi, sau khi loại bỏ bí mật và dữ liệu cá nhân.

## 12. Giám sát và phản ứng

Theo dõi các chỉ số và sự kiện gắn trực tiếp với parser:

- Số payload bị từ chối theo parser, định dạng, phiên bản schema và mã lỗi.
- Tỷ lệ parse timeout, giới hạn kích thước, giới hạn độ sâu hoặc giới hạn giải nén bị kích hoạt.
- CPU, RAM, số worker đang bận và độ trễ theo từng loại payload.
- Tần suất unknown field, schema mismatch và version không được hỗ trợ.
- Số lần chữ ký sai, duplicate event, message replay và dead-letter tăng bất thường.
- Thay đổi phiên bản thư viện parser, cấu hình parser, schema registry và quyền publish schema.

Log nên có correlation ID, producer identity, định dạng, schema version, kích thước, kết quả kiểm tra và mã lý do. Không ghi toàn bộ payload, token, khóa, mật khẩu hoặc dữ liệu nhạy cảm nếu không có nhu cầu và kiểm soát phù hợp. Với payload nghi vấn, lưu mẫu đã khử nhạy cảm trong kho cách ly có quyền truy cập hạn chế và thời hạn lưu rõ ràng.

Khi phát hiện khai thác hoặc parser bất thường, có thể tạm giới hạn loại payload hoặc producer liên quan, cô lập worker, giữ bằng chứng, rà soát message đã được xử lý và thu hồi credential nếu có dấu hiệu lộ lọt. Không xóa log hoặc message trước khi xác định yêu cầu điều tra và quy trình lưu giữ bằng chứng.

## 13. Checklist rà soát một serialization boundary

- [ ] Đã kiểm kê nguồn, đích, định dạng, parser, thư viện và phiên bản runtime.
- [ ] Đã xác định dữ liệu có thể do người dùng, đối tác hoặc producer nào kiểm soát.
- [ ] Có framing và giới hạn byte thực tế trước khi đọc toàn bộ payload.
- [ ] Parser được cấu hình an toàn; DTD, external entity, custom constructor hoặc auto type được tắt khi không cần.
- [ ] Kiểu và subtype được allowlist; payload không thể nạp class hoặc callback tùy ý.
- [ ] Có giới hạn độ sâu, số node, độ dài chuỗi, kích thước giải nén, thời gian và concurrency.
- [ ] Duplicate key, encoding và canonicalization có quy tắc nhất quán giữa gateway, producer và consumer.
- [ ] Schema, version, kiểu, miền giá trị và quy tắc nghiệp vụ được xác minh.
- [ ] Danh tính nguồn và quyền trên tài nguyên được kiểm tra độc lập với kết quả parse.
- [ ] Chữ ký được xác minh đúng phạm vi byte hoặc canonical representation theo đặc tả.
- [ ] Dữ liệu sau chuyển đổi giữ được provenance, event ID và metadata phiên bản cần thiết.
- [ ] Consumer kiểm tra lại payload và xử lý idempotent; không tin mù quáng message từ queue nội bộ.
- [ ] Có kiểm thử âm tính, fuzzing phù hợp, giám sát parser và quy trình cách ly payload lỗi.
- [ ] Thay đổi schema, parser hoặc quyền publish được review và theo dõi.

## 14. Tự kiểm tra

**Tình huống 1:** API gateway parse JSON và xác nhận trường `role` là chuỗi. Dịch vụ phía sau dùng giá trị đó để quyết định quyền quản trị. Đây có phải kiểm soát phân quyền hợp lệ không?

**Gợi ý trả lời:** Không. Kiểm tra kiểu chỉ xác nhận cấu trúc. Vai trò phải đến từ nguồn danh tính có thẩm quyền và được gắn với principal đã xác thực; quyền trên tài nguyên và hành động phải được kiểm tra ở phía máy chủ.

**Tình huống 2:** Một payload XML có chữ ký hợp lệ nhưng parser được cấu hình cho phép external entity. Có thể xử lý ngay không?

**Gợi ý trả lời:** Không. Chữ ký không vô hiệu hóa rủi ro parser. Cần xác minh đúng phạm vi chữ ký, dùng parser tắt DTD/external entity khi không cần, giới hạn tài nguyên, kiểm tra schema và ngữ nghĩa trước khi áp dụng dữ liệu.

**Tình huống 3:** Producer đã validate message trước khi gửi vào queue. Worker có cần parse và kiểm tra schema lại không?

**Gợi ý trả lời:** Có. Queue có thể nhận message từ nhiều producer, message có thể cũ hoặc được phát lại, schema có thể thay đổi và worker là điểm thực thi hành động. Consumer phải xác minh producer theo chính sách, kiểm tra schema/version, quyền, trạng thái và idempotency.

**Bài tập áp dụng:** Chọn một điểm serialization trong hệ thống, ví dụ API JSON, webhook, queue event, tệp XML/YAML hoặc cache object. Vẽ luồng byte → parser → cấu trúc dữ liệu → kiểm tra → hành động. Ghi rõ ai kiểm soát đầu vào, kiểu nào được phép, giới hạn tài nguyên, khác biệt parser có thể xảy ra, cách xác minh chữ ký và nơi kiểm tra quyền. Tạo ít nhất năm payload âm tính gồm sai cú pháp, sai schema, duplicate/ambiguous field, vượt giới hạn và kiểu không được phép; mô tả kết quả mong đợi ở parser và consumer.

## Kết luận

Serialization boundary là điểm chuyển đổi mà dữ liệu có thể bước vào parser, được dựng thành cấu trúc mới và ảnh hưởng tới hành động của ứng dụng. Thiết kế an toàn cần kiểm soát định dạng, parser, kiểu được phép, giới hạn tài nguyên, schema, canonicalization, nguồn gốc và quyền tại từng chặng. Hãy coi mọi lần parse và serialize lại là một phần của luồng dữ liệu cần kiểm kê, kiểm thử và giám sát; dữ liệu đã được parse thành công vẫn cần được xác minh theo ngữ cảnh trước khi hệ thống tin cậy hoặc thực thi.
