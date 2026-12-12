# Không tin header hoặc metadata từ producer

Trong hệ thống xử lý message, producer gửi payload cùng các header hoặc metadata để mô tả sự kiện, định tuyến, phiên bản schema, tenant, trace hay cách xử lý tiếp theo. Consumer thường nhận message qua broker và có thể dùng những trường này trước khi xử lý nghiệp vụ. Vì producer có thể chứa lỗi, bị chiếm quyền hoặc chuyển tiếp dữ liệu do người dùng kiểm soát, mọi header và metadata do producer đặt phải được xem là dữ liệu không tin cậy.

Việc broker chấp nhận message hoặc xác thực producer ở tầng kết nối chỉ chứng minh một phần nguồn gửi. Điều đó không chứng minh mọi giá trị trong message là đúng, producer có quyền khai báo tenant hay vai trò được ghi trong header, hoặc dữ liệu an toàn khi đưa vào log, truy vấn, giao diện hay lệnh hệ thống. Consumer phải xác minh nguồn gửi và tự áp dụng hợp đồng dữ liệu cùng chính sách của mình.

## 1. Phân biệt nguồn gốc của metadata

Một message có thể chứa nhiều nhóm thông tin có mức độ tin cậy khác nhau:

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Metadata do producer đặt | **tenant-id**, **role**, **is-admin**, **event-type**, **schema-version**, **filename**, **redirect-url** | Xem là dữ liệu đầu vào; kiểm tra theo hợp đồng và chính sách consumer |
| Metadata vận chuyển do broker cung cấp | ID partition, offset, delivery attempt hoặc danh tính kết nối đã xác thực | Chỉ tin sau khi xác nhận trường đó thực sự do broker quản lý và được API của broker bảo vệ |
| Payload nghiệp vụ | Nội dung đơn hàng, hồ sơ, lệnh cập nhật | Xác thực cấu trúc, kiểu, quyền và quy tắc nghiệp vụ như mọi dữ liệu bên ngoài |
| Metadata quan sát | **traceparent**, **correlation-id**, baggage, request ID | Dùng để liên kết và chẩn đoán; không dùng làm bằng chứng xác thực hay phân quyền |

Tên header không nói lên nguồn gốc của nó. Ví dụ, trường có tên **producer-name** không chứng minh producer thực sự là dịch vụ đó. Consumer nên lấy danh tính producer từ thông tin xác thực của kết nối hoặc từ cơ chế xác minh chữ ký đã được cấu hình. Nếu thư viện broker gộp metadata của broker và metadata do producer đặt vào cùng một map, cần xác định rõ namespace và nguồn của từng trường trước khi sử dụng.

Một producer có thể được phép publish vào topic nhưng không có quyền quyết định mọi thuộc tính nghiệp vụ trong message. Ví dụ, quyền gửi sự kiện thanh toán không tự động cho phép producer tự khai báo **is-admin=true**, chọn tenant bất kỳ hoặc yêu cầu consumer bỏ qua bước kiểm tra hạn mức.

## 2. Rủi ro khi tin metadata từ producer

Các header ngắn thường được xử lý sớm và ít được kiểm tra hơn payload. Điều này tạo ra nhiều đường tấn công:

- **Giả mạo danh tính hoặc quyền:** producer gửi **role=admin**, **verified=true** hoặc **is-internal=true**; consumer dùng trực tiếp giá trị đó để bỏ qua kiểm tra quyền.
- **Nhầm lẫn tenant:** producer tự đặt **tenant-id** của khách hàng khác. Consumer truy vấn hoặc cập nhật dữ liệu theo tenant đó, tạo ra lỗi truy cập chéo tenant.
- **Điều khiển định tuyến:** trường **destination**, **reply-to** hoặc **routing-key** làm message được chuyển đến hàng đợi, dịch vụ hay đích callback ngoài dự kiến.
- **Sai lệch cách giải mã:** **content-type**, **encoding** hoặc **schema-version** không khớp payload khiến consumer chọn parser sai, diễn giải dữ liệu theo kiểu nguy hiểm hoặc rơi vào nhánh tương thích không an toàn.
- **Injection qua hệ thống phụ:** giá trị chứa CR/LF làm giả dòng log; chuỗi được ghép vào SQL, shell, URL, HTML hoặc JavaScript có thể tạo injection hay XSS.
- **Từ chối dịch vụ:** header quá dài, quá nhiều trường, giá trị lặp hoặc cấu trúc bất thường làm tăng bộ nhớ, chi phí parse và kích thước log.
- **Rò rỉ dữ liệu:** producer đưa token, cookie, địa chỉ email hoặc dữ liệu cá nhân vào header; consumer ghi toàn bộ header vào log hoặc trả lại qua API.

Không cần producer phải độc hại. Sai phiên bản ứng dụng, cấu hình nhầm, retry không đúng cách hoặc dữ liệu người dùng được chuyển tiếp nguyên trạng cũng có thể tạo ra các tình huống tương tự.

## 3. Quy trình xử lý ở ranh giới consumer

Hãy xử lý metadata ngay tại ranh giới nhận message, trước khi nó ảnh hưởng đến quyết định nghiệp vụ.

~~~mermaid
flowchart TD
    A[Message từ broker] --> B[Xác minh kênh và danh tính producer]
    B --> C[Đọc header theo quy tắc của protocol]
    C --> D[Giới hạn kích thước và số lượng]
    D --> E[Chuẩn hóa có kiểm soát]
    E --> F[Kiểm tra allowlist, kiểu và giá trị]
    F --> G[Đối chiếu quyền và ngữ cảnh tin cậy]
    G --> H[Tạo context nội bộ đã kiểm tra]
    H --> I[Xử lý nghiệp vụ]
    I --> J[Mã hóa an toàn theo từng nơi xuất dữ liệu]
~~~

Một quy trình thực tế nên có các bước sau:

1. **Xác minh nguồn gửi ở tầng vận chuyển.** Dùng cơ chế xác thực của broker, TLS hoặc danh tính workload và ACL topic/queue. Gắn danh tính đã xác thực vào context nội bộ. Không lấy danh tính này từ header do producer tự khai báo.
2. **Giới hạn trước khi parse sâu.** Đặt giới hạn tổng kích thước header, số trường, độ dài tên và giá trị, kích thước payload cùng thời gian xử lý. Từ chối message vượt giới hạn thay vì cắt chuỗi tùy tiện, vì cắt có thể làm thay đổi ý nghĩa hoặc tạo ra giá trị khác với producer đã gửi.
3. **Chuẩn hóa theo đúng protocol.** Chỉ chuyển chữ hoa/thường, khoảng trắng hoặc encoding khi đặc tả của giao thức quy định rõ. Không tự ý lowercase mọi tên header nếu giao thức phân biệt hoa thường. Không giải mã percent-encoding nhiều lần. Nếu hai biểu diễn khác nhau có thể được parser hiểu thành cùng một tên, hãy chuẩn hóa một lần tại biên và từ chối trường hợp mơ hồ.
4. **Phát hiện trường lặp và xung đột.** Nếu protocol hoặc thư viện cho phép nhiều giá trị cùng tên, xác định rõ trường nào được phép lặp và cách diễn giải. Với trường đơn trị như **tenant-id** hoặc **schema-version**, từ chối giá trị trùng thay vì mặc định lấy giá trị đầu hoặc cuối. Cách xử lý first-wins và last-wins khác nhau giữa các thành phần có thể tạo ra request smuggling hoặc lỗi kiểm soát chính sách.
5. **Kiểm tra theo allowlist và schema.** Chỉ nhận những khóa consumer cần. Kiểm tra kiểu dữ liệu, tập giá trị hợp lệ, độ dài, số lượng, định dạng và quan hệ giữa các trường. Trường không biết đến nên bị bỏ qua hoặc từ chối theo hợp đồng đã công bố; không để nó tự kích hoạt hành vi mới.
6. **Đối chiếu với quyền thực tế.** Kiểm tra producer đã xác thực có được phép gửi loại sự kiện, topic và tenant được yêu cầu hay không. Các giá trị có tác động đến quyền phải được lấy từ nguồn có thẩm quyền hoặc xác minh bằng token/chữ ký có issuer, audience, thời hạn và phạm vi phù hợp.
7. **Tạo context nội bộ có kiểu rõ ràng.** Chỉ chuyển những giá trị đã được kiểm tra vào logic nghiệp vụ. Giữ tách biệt dữ liệu thô để phục vụ điều tra có kiểm soát và dữ liệu đã xác thực dùng cho quyết định. Không để các hàm phía sau đọc lại header thô rồi tự diễn giải theo cách riêng.
8. **Mã hóa khi đưa dữ liệu ra khỏi ứng dụng.** Dữ liệu hợp lệ vẫn có thể nguy hiểm trong một ngữ cảnh xuất cụ thể. Dùng serializer, parameter binding và cơ chế encoding phù hợp với nơi nhận.

Nếu một bước kiểm tra quan trọng thất bại, từ chối message hoặc đưa vào dead-letter queue theo chính sách vận hành. Không tự động hạ mức bảo vệ, dùng giá trị mặc định có quyền cao hoặc tiếp tục xử lý với metadata mơ hồ.

## 4. Validation, canonicalization, sanitization và output encoding

Bốn khái niệm này giải quyết các vấn đề khác nhau và cần được đặt đúng vị trí.

| Kỹ thuật | Mục đích | Ví dụ với metadata |
|---|---|---|
| Validation (kiểm tra hợp lệ) | Quyết định dữ liệu có đáp ứng hợp đồng và chính sách hay không | Chỉ chấp nhận **schema-version** thuộc tập phiên bản consumer hỗ trợ; giới hạn **correlation-id** theo định dạng và độ dài |
| Canonicalization (chuẩn hóa dạng biểu diễn) | Đưa dữ liệu về một biểu diễn duy nhất theo quy tắc đã xác định để tránh cách hiểu khác nhau | Chuẩn hóa tên header theo quy tắc của protocol; chuẩn hóa định dạng ID trước khi so sánh |
| Sanitization (làm sạch theo mục đích) | Biến đổi hoặc loại bỏ phần không phù hợp cho một mục đích cụ thể | Loại ký tự điều khiển khỏi trường hiển thị trong giao diện quản trị nếu nghiệp vụ cho phép |
| Output encoding (mã hóa đầu ra) | Biểu diễn dữ liệu an toàn trong ngữ cảnh đích | HTML-escape khi hiển thị trong HTML; dùng JSON serializer khi tạo JSON |

Canonicalization phải có quy tắc cụ thể và thường diễn ra trước validation để kiểm tra trên dạng biểu diễn mà ứng dụng thực sự sẽ sử dụng. Tuy nhiên, không được tự tiện sửa dữ liệu theo phỏng đoán. Nếu một giá trị có nhiều cách diễn giải hoặc cần nhiều lần giải mã mới hiểu được, từ chối nó thay vì cố đoán ý định.

Validation không đồng nghĩa với việc chuỗi “trông có vẻ an toàn”. Một **correlation-id** có thể hợp lệ theo định dạng nhưng vẫn chứa nội dung không phù hợp với HTML. Sanitization chung chung cũng không thay thế output encoding: chuỗi đã loại một số ký tự vẫn có thể tạo JavaScript hoặc URL nguy hiểm. Hãy giữ dữ liệu dưới dạng giá trị, rồi dùng encoding dành riêng cho ngữ cảnh tại điểm xuất.

- **HTML:** dùng template có auto-escaping hoặc HTML-escape đúng vị trí text/attribute. Không ghép metadata trực tiếp vào markup.
- **JavaScript:** tránh chèn dữ liệu vào mã JavaScript. Nếu cần truyền dữ liệu, dùng cơ chế serialize an toàn và API DOM phù hợp; không tạo đoạn script bằng nối chuỗi.
- **URL:** parse URL bằng thư viện, kiểm tra scheme, host, port và đích được phép. URL encoding chỉ mã hóa thành phần URL; nó không chứng minh đích an toàn. Không dùng URL từ producer làm callback hoặc redirect tùy ý.
- **JSON:** dùng serializer của nền tảng thay vì tự nối chuỗi hoặc tự escape dấu ngoặc kép. Kiểm tra schema và giới hạn độ sâu, số phần tử trước khi xử lý.
- **SQL:** dùng prepared statement/parameterized query. Không nối header vào câu lệnh SQL, kể cả khi header đã qua regex.
- **Shell:** truyền đối số qua API tạo tiến trình với danh sách tham số cố định; tránh shell interpolation. Tốt nhất không cho metadata điều khiển lệnh hệ thống.
- **Log:** dùng logging có cấu trúc và serializer an toàn. Giới hạn độ dài, loại bỏ hoặc escape ký tự điều khiển theo định dạng log, đồng thời che token và dữ liệu nhạy cảm.

## 5. Những trường không được tự động xem là bằng chứng tin cậy

| Trường | Sai lầm thường gặp | Cách xử lý an toàn |
|---|---|---|
| **tenant-id**, **account-id** | Dùng trực tiếp để chọn bản ghi hoặc phạm vi dữ liệu | Đối chiếu với danh tính producer đã xác thực và quyền gửi cho tenant đó; lấy tenant từ context có thẩm quyền |
| **role**, **is-admin**, **verified** | Dùng để bỏ qua authorization | Bỏ qua các khẳng định quyền từ producer; kiểm tra quyền tại consumer hoặc xác minh claim được ký bởi issuer tin cậy |
| **producer-name**, **source** | Dùng làm danh tính hoặc để mở rộng quyền | Lấy danh tính từ broker/workload identity; header chỉ là nhãn mô tả |
| **schema-version**, **content-type** | Cho phép producer chọn tùy ý parser hoặc lớp cần deserialize | Chỉ hỗ trợ các phiên bản đã đăng ký; ánh xạ phiên bản sang parser cố định; từ chối loại không hỗ trợ |
| **routing-key**, **reply-to**, **destination** | Chuyển tiếp message hoặc gọi callback theo giá trị bất kỳ | Áp dụng allowlist đích và chính sách định tuyến do consumer/broker quản lý |
| **retry-count**, **delivery-attempt** | Tin số lần retry do producer tự đặt | Dùng delivery metadata do broker xác nhận; áp dụng giới hạn retry tại consumer |
| **filename**, **file-type** | Dùng làm đường dẫn lưu hoặc tin phần mở rộng | Sinh tên lưu trữ ở phía server; kiểm tra nội dung file, kích thước, loại thực tế và quét mã độc khi phù hợp |
| **traceparent**, **correlation-id** | Dùng làm danh tính hoặc khóa phân quyền | Chỉ dùng để liên kết quan sát; kiểm tra định dạng và giới hạn kích thước trước khi ghi log |

Nếu nghiệp vụ cần producer chọn một tenant hoặc đích xử lý, hãy coi trường đó là **yêu cầu lựa chọn**, không phải bằng chứng quyền. Consumer phải xác minh producer được phép chọn giá trị ấy trong phạm vi nào. Với claim cần truyền qua nhiều dịch vụ, có thể dùng token hoặc thông điệp ký số; consumer phải kiểm tra chữ ký, issuer, audience, thời hạn, phạm vi và khả năng chống phát lại. Chữ ký xác minh nguồn gốc và tính toàn vẹn, nhưng không tự chứng minh nội dung nghiệp vụ là đúng hoặc producer có quyền đưa ra mọi quyết định.

## 6. Ví dụ: tạo context đã kiểm tra

Ví dụ dưới đây minh họa cách tách header do producer gửi khỏi danh tính và chính sách do consumer kiểm soát. Các hàm xác minh và tra cứu chính sách là thành phần của ứng dụng, không phải giá trị được lấy từ header.

~~~python
ALLOWED_HEADERS = {"event-type", "schema-version", "tenant-id"}
MAX_HEADERS = 12
MAX_VALUE_LENGTH = 256

def build_trusted_context(message, authenticated_producer, policy):
    # Đọc dạng cặp để có thể phát hiện khóa lặp trước khi chuyển thành dict.
    pairs = message.header_pairs
    if len(pairs) > MAX_HEADERS:
        raise InvalidMessage("too many headers")

    checked = {}
    for raw_name, raw_value in pairs:
        name = canonicalize_name_using_protocol_rules(raw_name)

        if name not in ALLOWED_HEADERS:
            raise InvalidMessage("unsupported header")
        if name in checked:
            raise InvalidMessage("duplicate header")
        if not isinstance(raw_value, str):
            raise InvalidMessage("invalid header type")
        if len(raw_value) > MAX_VALUE_LENGTH:
            raise InvalidMessage("header value too long")
        if contains_disallowed_control_characters(raw_value):
            raise InvalidMessage("invalid header characters")

        checked[name] = raw_value

    event_type = require_allowed_event_type(checked.get("event-type"))
    schema_version = require_supported_schema_version(
        event_type, checked.get("schema-version")
    )

    # tenant-id là yêu cầu từ producer; policy phải xác minh quyền của producer.
    requested_tenant = checked.get("tenant-id")
    tenant_id = policy.resolve_authorized_tenant(
        producer_id=authenticated_producer.id,
        requested_tenant=requested_tenant,
        event_type=event_type,
    )

    return TrustedContext(
        producer_id=authenticated_producer.id,
        tenant_id=tenant_id,
        event_type=event_type,
        schema_version=schema_version,
    )
~~~

Điểm quan trọng của ví dụ:

- **authenticated_producer** đến từ cơ chế xác thực kết nối/broker, không phải từ **producer-name** trong message.
- Header được đọc dưới dạng các cặp để phát hiện khóa trùng. Nếu thư viện đã chuyển thành map và làm mất thông tin trùng lặp, hãy cấu hình hoặc dùng API giữ nguyên các giá trị thô.
- Tên header chỉ được canonicalize theo quy tắc của protocol. Hàm không tự giải mã hoặc sửa giá trị cho đến khi chúng “trông hợp lệ”.
- **tenant-id** vẫn là dữ liệu producer yêu cầu. Hàm policy phải kiểm tra mối quan hệ giữa producer, tenant và loại sự kiện; không được trả lại nguyên giá trị chỉ vì nó có mặt.
- Logic nghiệp vụ nhận **TrustedContext** đã có kiểu và nguồn tin cậy rõ ràng, thay vì tự đọc header ở nhiều nơi.

## 7. Ghi log và xử lý lỗi an toàn

Không ghi toàn bộ header hoặc payload vào log để tiện gỡ lỗi. Producer có thể đưa bí mật hoặc dữ liệu cá nhân vào bất kỳ trường nào, kể cả trường có tên tưởng như vô hại. Hãy chọn các trường cần thiết, che thông tin xác thực, giới hạn độ dài và dùng logger có cấu trúc.

Ví dụ, ghi một sự kiện từ chối với mã lỗi và danh tính producer đã xác thực sẽ hữu ích hơn việc ghi nguyên chuỗi header:

~~~python
logger.warning(
    "message_rejected",
    extra={
        "producer_id": authenticated_producer.id,
        "reason_code": "duplicate_header",
        "topic": broker_delivery.topic,
    },
)
~~~

Không đưa giá trị header thô vào tên metric, nhãn metric hoặc thông báo lỗi trả về cho client. Những giá trị có cardinality cao có thể làm hệ thống giám sát quá tải; chuỗi điều khiển có thể làm sai định dạng log; thông tin nhạy cảm có thể bị nhân bản sang hệ thống quan sát. Nếu cần lưu bằng chứng thô để điều tra, giới hạn quyền truy cập, thời gian lưu và quy trình che dữ liệu.

Với message không hợp lệ, ghi nhận lý do theo mã ổn định, tăng metric tổng hợp và chuyển vào dead-letter queue nếu chính sách cho phép. Tránh retry vô hạn một message chắc chắn không hợp lệ. Không đưa nguyên metadata nguy hiểm vào dead-letter dashboard mà không áp dụng giới hạn và encoding ở giao diện hiển thị.

## 8. Kiểm thử và vận hành

Hợp đồng message nên ghi rõ chủ sở hữu, nguồn của từng trường, kiểu dữ liệu, trường bắt buộc/tùy chọn, quy tắc lặp, giới hạn kích thước, ý nghĩa, phiên bản và mức độ tin cậy. Consumer vẫn phải tự kiểm tra hợp đồng vì producer có thể triển khai sai hoặc bị xâm nhập.

Bộ kiểm thử ở ranh giới nhận message nên bao gồm:

- Thiếu trường bắt buộc, trường lạ, sai kiểu, sai phiên bản và giá trị ngoài allowlist.
- Tên trường khác chữ hoa/thường, khoảng trắng hoặc encoding bất thường theo quy tắc protocol.
- Header lặp, hai giá trị xung đột và trường hợp các thư viện có cách chọn giá trị khác nhau.
- Giá trị quá dài, quá nhiều header, byte không hợp lệ, CR/LF, ký tự điều khiển và Unicode gây nhập nhằng.
- Tenant hoặc routing key mà producer không được phép chọn.
- **content-type** hoặc **schema-version** không tương thích payload.
- Metadata chứa token, dữ liệu cá nhân hoặc chuỗi có thể gây injection khi đưa vào log, dashboard và giao diện.
- Message được gửi lại, đến sai thứ tự hoặc mang claim đã hết hạn.

Kiểm thử cả đường thành công và đường từ chối. Fuzz parser ở ranh giới protocol khi phù hợp, và kiểm tra rằng mọi consumer áp dụng cùng quy tắc cho tên trường trùng hoặc khác cách viết. Theo dõi tỷ lệ message bị từ chối, nguyên nhân theo mã ổn định và producer liên quan; không dùng giá trị header tùy ý làm nhãn metric.

## 9. Checklist trước khi dùng header trong quyết định

- [ ] Đã xác định trường nào do broker quản lý và trường nào do producer đặt.
- [ ] Danh tính producer đến từ kênh xác thực hoặc chữ ký được kiểm tra, không đến từ header tự khai báo.
- [ ] Có giới hạn kích thước, số lượng, độ dài và thời gian parse.
- [ ] Có quy tắc canonicalization theo protocol và xử lý rõ trường lặp/mơ hồ.
- [ ] Chỉ nhận khóa cần thiết; kiểm tra kiểu, định dạng, giá trị và phiên bản.
- [ ] Tenant, role, quyền, routing và callback được đối chiếu với chính sách có thẩm quyền.
- [ ] Parser/deserializer được chọn từ danh sách hỗ trợ; không cho metadata điều khiển việc nạp lớp hoặc kiểu tùy ý.
- [ ] Context nội bộ chỉ chứa giá trị đã kiểm tra và có nguồn tin cậy rõ ràng.
- [ ] Log, HTML, JavaScript, URL, JSON, SQL và shell được xử lý theo đúng ngữ cảnh xuất.
- [ ] Có kiểm thử trường lặp, dữ liệu bất thường, giả mạo quyền, injection, replay và trường hợp từ chối.

Nguyên tắc vận hành là: **metadata từ producer có thể mô tả message hoặc đề xuất cách xử lý, nhưng consumer phải xác minh trước khi biến nó thành quyết định tin cậy**. Ranh giới consumer là nơi áp dụng hợp đồng, quyền hạn, giới hạn tài nguyên và encoding đầu ra để dữ liệu không tin cậy không lan thành quyền truy cập hoặc lệnh thực thi.
