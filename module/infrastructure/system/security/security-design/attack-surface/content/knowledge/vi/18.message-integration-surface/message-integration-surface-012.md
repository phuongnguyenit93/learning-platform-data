# Message serializer: bề mặt tấn công của quá trình tuần tự hóa message

**Message serializer** là thành phần chuyển dữ liệu trong bộ nhớ thành chuỗi byte để truyền qua queue, event bus, API, file hoặc lưu trữ; **deserializer** thực hiện chiều ngược lại, chuyển byte nhận được thành cấu trúc dữ liệu mà ứng dụng xử lý. Serializer và deserializer xuất hiện trong hầu hết hệ thống tích hợp: REST/JSON, gRPC/Protocol Buffers, message broker, event streaming, XML integration, cache, session store và các định dạng nhị phân.

Đây là một ranh giới tin cậy quan trọng. Dữ liệu có thể được tạo bởi service khác, đối tác, webhook, người dùng, pipeline hoặc một hệ thống đã bị xâm phạm. Khi consumer parse dữ liệu, parser phải xử lý byte không tin cậy và có thể tạo object, cấu trúc lồng nhau, kiểu dữ liệu hoặc hành vi phức tạp. Cấu hình deserialization không an toàn có thể dẫn đến thực thi mã, truy cập file, gọi mạng, ghi đè thuộc tính nhạy cảm, cạn tài nguyên hoặc làm sai lệch ý nghĩa message giữa các hệ thống.

Trong quản lý message và integration surface, cần kiểm kê định dạng, serializer, deserializer, schema, phiên bản thư viện, producer, consumer, parser option, giới hạn kích thước/độ sâu, nguồn gốc message, chữ ký, encryption, retry và nơi lưu message lỗi. Mục tiêu là bảo đảm dữ liệu được giải mã theo một hợp đồng rõ ràng, parser không tạo object tùy ý, consumer kiểm tra cả cấu trúc lẫn quyền nghiệp vụ và mọi message có thể được truy vết qua vòng đời.

## Serialization và deserialization hoạt động như thế nào?

Serialization biến cấu trúc dữ liệu trong ứng dụng thành một representation có thể truyền hoặc lưu. Representation đó có thể là JSON text, XML, YAML, Protocol Buffers, Avro, CBOR hoặc định dạng nhị phân riêng. Consumer nhận byte, xác định format/version, parse, ánh xạ vào kiểu dữ liệu, kiểm tra schema rồi thực hiện hành động nghiệp vụ.

~~~mermaid
flowchart LR
    SOURCE[Producer data] --> MODEL[Application object]
    MODEL --> SERIALIZE[Serializer]
    SERIALIZE --> BYTES[Encoded bytes]
    BYTES --> TRANSPORT[Queue / API / file / stream]
    TRANSPORT --> RECEIVE[Consumer receives bytes]
    RECEIVE --> LIMIT[Size and framing limits]
    LIMIT --> VERIFY[Verify signature / origin if required]
    VERIFY --> PARSE[Safe deserializer]
    PARSE --> SCHEMA[Schema and type validation]
    SCHEMA --> BUSINESS[Business authorization and rules]
    BUSINESS --> ACTION[Database / API / side effect]
    PARSE --> REJECT[Reject / quarantine / DLQ]
    SCHEMA --> REJECT
    BUSINESS --> REJECT
~~~

Các bước trên không nhất thiết được triển khai trong một thư viện. Một API gateway có thể giải mã JSON trước backend; message broker có thể chỉ chuyển byte; consumer có thể giải nén rồi parse; schema registry có thể cung cấp schema; một lớp middleware có thể xác minh chữ ký. Cần xác định chính xác lớp nào làm việc gì, byte nào được ký, byte nào được giải nén và representation nào được dùng cho validation.

### Serializer không phải validator

Serializer thường bảo đảm dữ liệu được biểu diễn theo format, nhưng không chứng minh nội dung hợp lệ về nghiệp vụ. JSON hợp lệ vẫn có thể chứa order ID của tenant khác, số tiền âm, URL không được phép hoặc trạng thái thanh toán giả. Schema hợp lệ vẫn không chứng minh caller có quyền thực hiện hành động.

### Deserializer không phải sandbox

Deserializer có thể tạo object và gọi constructor, hook, converter hoặc resolver tùy định dạng và thư viện. Với các định dạng hỗ trợ native object serialization, dữ liệu có thể kích hoạt hành vi phức tạp trong quá trình khôi phục object. Không nên coi parse dữ liệu là thao tác thụ động.

## Vì sao message serializer thuộc attack surface?

Serializer và deserializer có thể bị tấn công ở nhiều lớp:

- **Unsafe object deserialization:** dữ liệu điều khiển kiểu object hoặc gadget chain, dẫn đến hành vi ngoài dự kiến, đọc/ghi file, gọi mạng hoặc thực thi mã.
- **Type confusion:** consumer diễn giải cùng một field thành kiểu khác với producer hoặc service trung gian.
- **Schema mismatch:** producer và consumer dùng schema khác phiên bản, làm thay đổi ý nghĩa field hoặc quyền.
- **Parser differential:** hai hệ thống parse cùng byte theo quy tắc khác nhau, dẫn đến bypass validation hoặc chữ ký.
- **Duplicate-key ambiguity:** một object có khóa trùng nhưng parser chọn giá trị đầu hoặc cuối khác nhau.
- **Resource exhaustion:** message quá lớn, lồng sâu, nhiều phần tử, alias/entity hoặc dữ liệu nén phình lớn.
- **Injection through decoded values:** giá trị sau parse được đưa vào SQL, shell, template, URL, path hoặc HTML mà không được xử lý theo ngữ cảnh.
- **Integrity/provenance failure:** consumer tin field producer hoặc tenant do payload tự khai báo mà không xác minh.
- **Replay and duplicate processing:** message hợp lệ được phát lại hoặc giao nhiều lần, gây side effect lặp.
- **Sensitive data exposure:** payload, token hoặc dữ liệu cá nhân bị ghi vào log, trace, DLQ hoặc artifact.

Một parser an toàn không thể tự sửa lỗi phân quyền ở consumer. Tương tự, chữ ký hợp lệ không chứng minh message còn hiệu lực hoặc hành động được phép tại thời điểm xử lý.

## Phân loại định dạng message

Mỗi định dạng có semantics, khả năng mở rộng và rủi ro riêng. Việc chọn format nên dựa trên hợp đồng tích hợp, yêu cầu tương thích, khả năng kiểm tra và mức độ phức tạp của parser.

| Định dạng | Đặc điểm | Rủi ro và kiểm soát |
|---|---|---|
| JSON | Text, phổ biến, dễ quan sát và tương thích rộng | Duplicate key, number precision, depth/size, type coercion và parser differences |
| XML | Cấu trúc cây, namespace, attribute và schema | DTD/XXE, external entity, entity expansion, XInclude và parser option |
| YAML | Cấu trúc cấu hình, hỗ trợ alias và tag | Unsafe object constructor, alias expansion, custom tag và parser differences |
| Protocol Buffers | Binary, schema qua .proto, field number | Schema evolution, unknown fields, field number reuse và parser limits |
| Avro | Binary hoặc JSON encoding, schema writer/reader | Schema registry access, compatibility và resolution |
| CBOR | Binary representation cho kiểu dữ liệu phong phú | Tag handling, indefinite length, depth/size và implementation differences |
| MessagePack | Binary object representation | Type mapping, extension type và parser resource limits |
| Native object format | Khôi phục object theo runtime/language | Constructor/hook/gadget execution và phụ thuộc class/library |
| Custom binary | Format riêng theo ứng dụng | Framing, length overflow, parser complexity và thiếu tooling |

Không có định dạng nào tự động an toàn. JSON hoặc Protobuf thường dễ giới hạn thành plain data hơn native object serialization, nhưng vẫn cần schema, bounds, authorization và parser được cập nhật.

## Unsafe deserialization và native object serialization

Một số runtime có cơ chế serialize object trực tiếp, bao gồm metadata kiểu, class name, object graph hoặc reference. Khi consumer deserialize dữ liệu không tin cậy, runtime có thể khởi tạo object hoặc gọi hook đặc biệt. Nếu classpath chứa các thành phần có side effect trong constructor, callback hoặc lifecycle hook, dữ liệu có thể kích hoạt một chuỗi hành vi ngoài ý muốn.

Các cơ chế cần đặc biệt thận trọng:

- Python pickle và các biến thể tương tự có thể thực thi callable khi unpickle; không unpickle dữ liệu không tin cậy.
- Java native serialization có thể kích hoạt method/hook khi khôi phục object; tránh dùng với dữ liệu bên ngoài, dùng allowlist/filter nếu không thể thay ngay.
- PHP unserialize có thể gọi magic method của object; không dùng với payload không tin cậy.
- .NET BinaryFormatter là cơ chế nguy hiểm và đã bị đánh dấu không an toàn; không dùng để deserialize dữ liệu không tin cậy, chuyển sang format dữ liệu có schema rõ.
- Các cơ chế object serialization riêng của framework hoặc cache cần được rà soát tương tự; không giả định chỉ vì payload đến từ queue nội bộ nên có thể tin.

Ưu tiên trao đổi plain data transfer object hoặc schema-defined message thay vì object graph tùy ý. Dùng JSON, Protobuf, Avro hoặc format dữ liệu có parser an toàn, giới hạn kiểu và không tự động khôi phục class tùy ý.

### Gadget chain và side effect

Gadget chain là chuỗi class/method có sẵn trong ứng dụng hoặc dependency mà quá trình deserialization có thể kích hoạt thông qua object graph được chế tạo. Một gadget có thể đọc file, gọi URL, thay đổi thuộc tính hoặc kích hoạt hành vi khác. Không nhất thiết phải có class độc hại mới; dependency hợp lệ cũng có thể chứa gadget phù hợp.

Kiểm soát:

- Không deserialize native object từ nguồn không tin cậy.
- Giảm classpath và loại bỏ dependency không cần.
- Nếu bắt buộc dùng, áp dụng deserialization filter/allowlist theo class và giới hạn độ sâu, số reference, kích thước.
- Không cho payload chọn class name, type name hoặc implementation tùy ý.
- Cập nhật runtime và dependency; theo dõi advisory về gadget chain.
- Cô lập consumer với quyền filesystem, network và cloud tối thiểu.
- Chuyển dần sang format dữ liệu thuần có schema.

Allowlist class giúp giảm bề mặt nhưng không biến native deserialization thành lựa chọn mặc định an toàn. Cần đánh giá mọi constructor, hook và hành vi của class được phép.

## Type confusion và polymorphic deserialization

Type confusion xảy ra khi một giá trị được diễn giải thành kiểu dữ liệu khác với ý định của producer hoặc hợp đồng API. Ví dụ, một field được kỳ vọng là chuỗi nhưng parser chấp nhận object; một số tiền được đọc thành floating-point; một field role do payload khai báo được ánh xạ thành quyền nội bộ; hoặc type discriminator chọn một class không dự kiến.

Polymorphic deserialization cho phép một field đại diện nhiều subtype. Tính năng này tiện cho message có nhiều loại event nhưng nguy hiểm nếu client có thể điều khiển type name hoặc class discriminator.

Nguyên tắc:

- Dùng tập message type rõ ràng, được định nghĩa trong schema.
- Map type discriminator sang enum/registry nội bộ cố định.
- Không cho payload cung cấp class name đầy đủ hoặc package name tùy ý.
- Tắt default typing hoặc polymorphic auto-discovery nếu không cần.
- Kiểm tra field bắt buộc, kiểu dữ liệu, range và enum.
- Từ chối kiểu không hỗ trợ theo chính sách; không tự chuyển sang object chung.
- Tách event type khỏi role/permission của actor.

Ví dụ envelope nên dùng type như order.created.v1 hoặc invoice.paid.v2 và consumer map đến handler đã đăng ký. Không nên dùng tên class Java/Python/.NET trực tiếp làm type message.

## JSON: duplicate key, kiểu dữ liệu và number precision

JSON dễ dùng nhưng các parser không phải lúc nào cũng diễn giải mọi trường hợp giống nhau. Một object có thể chứa cùng một key nhiều lần. Một số parser lấy giá trị đầu, một số lấy giá trị cuối, hoặc báo lỗi. Nếu gateway kiểm tra giá trị đầu nhưng backend dùng giá trị cuối, validation có thể bị bypass.

Ví dụ JSON có khóa trùng:

~~~json
{
  "tenant_id": "tenant-a",
  "tenant_id": "tenant-b",
  "amount": 100
}
~~~

Nên từ chối duplicate key ở ranh giới parse hoặc dùng parser có chế độ strict. Không để gateway, signature verifier, schema validator và business service diễn giải cùng message khác nhau.

Các vấn đề khác:

- JSON number thường được ánh xạ sang kiểu số có giới hạn precision; số nguyên rất lớn có thể mất chính xác trong JavaScript Number.
- Floating-point không phù hợp để biểu diễn chính xác tiền tệ hoặc số thập phân cần độ chính xác tài chính.
- Một số parser chấp nhận NaN hoặc Infinity dù chúng không thuộc JSON chuẩn.
- Boolean, null, string và number không nên tự động coercion thành nhau.
- Unicode có thể có nhiều representation; cần xác định normalization policy ở nơi so sánh identifier.
- Field không biết có thể bị bỏ qua, giữ lại hoặc forward; phải có chính sách rõ cho version và unknown field.
- Object lồng sâu hoặc array rất lớn có thể làm tăng memory/CPU.

Với tiền tệ, ưu tiên integer theo đơn vị nhỏ nhất hoặc decimal string với scale rõ; không dùng floating-point tùy tiện. Với ID, tránh chuyển identifier dạng chuỗi dài sang number.

### Ví dụ parse JSON nghiêm ngặt bằng Python

~~~python
import json

MAX_MESSAGE_BYTES = 256 * 1024

def reject_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

def reject_nonstandard_constant(value):
    raise ValueError("non-standard JSON number")

def parse_message(raw: bytes):
    if len(raw) > MAX_MESSAGE_BYTES:
        raise ValueError("message too large")

    text = raw.decode("utf-8", errors="strict")
    value = json.loads(
        text,
        object_pairs_hook=reject_duplicate_keys,
        parse_constant=reject_nonstandard_constant,
    )

    if not isinstance(value, dict):
        raise ValueError("message root must be an object")

    return value
~~~

Ví dụ từ chối duplicate key, encoding UTF-8 lỗi và constant không chuẩn. Giới hạn byte trước parse chưa thay thế giới hạn depth, số phần tử hoặc thời gian parse; cần dùng parser/runtime có hỗ trợ resource limit hoặc áp dụng giới hạn bổ sung sau khi đánh giá. Sau parse vẫn phải validate schema và business rule.

## XML: DTD, XXE và entity expansion

XML parser có thể hỗ trợ Document Type Definition (DTD), external entity, XInclude và cơ chế mở tài nguyên ngoài. Nếu parser xử lý XML không tin cậy với cấu hình mặc định nguy hiểm, message có thể khiến ứng dụng đọc file cục bộ, gửi request đến endpoint nội bộ hoặc tiêu thụ tài nguyên qua entity expansion.

Các kiểm soát:

- Tắt DTD nếu không cần.
- Tắt external general entities và external parameter entities.
- Tắt XInclude nếu không sử dụng.
- Không cho parser tải schema hoặc entity từ URL tùy ý.
- Dùng resolver chỉ cho phép schema đã được đóng gói hoặc allowlist.
- Giới hạn kích thước input, entity expansion, độ sâu và thời gian parse.
- Cập nhật XML parser và thư viện tích hợp.
- Kiểm tra mọi đường parse: SOAP, SAML, SVG, XML config, import file và message broker.

Không chỉ dựa vào WAF hoặc validation sau parse. Nếu parser đã đọc external entity trước khi validation chạy, side effect có thể đã xảy ra.

## YAML: safe loader và giới hạn tài nguyên

YAML hỗ trợ tag, anchor và alias. Một số loader có thể khởi tạo object theo tag hoặc gọi constructor tùy ý. Dùng loader không an toàn với YAML không tin cậy có thể dẫn đến thực thi code hoặc tạo object ngoài dự kiến.

Nguyên tắc:

- Dùng safe loader chỉ tạo kiểu dữ liệu cơ bản, không dùng unsafe loader.
- Từ chối custom tag không nằm trong allowlist.
- Giới hạn kích thước, độ sâu, số node và số alias.
- Kiểm soát merge key và duplicate key theo chính sách thống nhất.
- Không tải include/schema từ đường dẫn hoặc URL do payload cung cấp.
- Validate schema và business rule sau khi parse.

Safe loader giảm rủi ro khởi tạo object tùy ý nhưng không tự ngăn parser DoS hoặc dữ liệu sai nghiệp vụ. Cần xác minh loader và version cụ thể.

## Protocol Buffers, Avro và schema evolution

Schema-defined format giúp producer và consumer thống nhất cấu trúc, nhưng thay đổi schema cần được quản lý. Một field mới, field bị xóa hoặc thay đổi ý nghĩa có thể làm consumer cũ hiểu sai dữ liệu.

### Protocol Buffers

Protocol Buffers dùng field number làm định danh trên wire format. Khi thay đổi schema:

- Không tái sử dụng field number đã xóa.
- Reserve field number và field name đã bỏ để tránh dùng lại.
- Thêm field mới theo quy tắc tương thích của hệ thống.
- Tránh thay đổi type hoặc cardinality theo cách làm sai wire semantics.
- Xác minh consumer cũ xử lý unknown field và default value đúng.
- Giới hạn message size, repeated field count, recursion depth và parse time.
- Kiểm soát extension/custom option nếu hệ thống dùng.

Ví dụ:

~~~protobuf
syntax = "proto3";

message OrderCreatedV1 {
  string event_id = 1;
  string order_id = 2;
  string tenant_id = 3;
  int64 amount_minor = 4;
  string currency = 5;

  reserved 6, 7;
  reserved "legacy_status";
}
~~~

Field number và tên đã reserve không được dùng lại cho ý nghĩa khác. Ví dụ dùng amount_minor dạng integer để tránh floating-point precision; đơn vị nhỏ nhất phải được định nghĩa rõ theo currency/domain.

### Avro và schema registry

Avro thường dựa vào writer schema và reader schema để resolve dữ liệu. Cần kiểm soát:

- Ai được đăng ký hoặc thay đổi schema.
- Compatibility mode được cấu hình ra sao.
- Consumer lấy đúng schema version nào.
- Schema ID trong message có được xác minh trong registry tin cậy không.
- Registry endpoint có authentication và authorization không.
- Schema evolution có thay đổi semantic hoặc field default không.
- Consumer xử lý unknown/removed field thế nào.

Không để message tùy ý chỉ định URL schema hoặc registry endpoint. Dùng registry được cấu hình sẵn, cache an toàn và allowlist schema ID/subject phù hợp.

## CBOR, MessagePack và custom binary format

Binary format có thể giảm kích thước và tăng hiệu năng, nhưng parser thường cần xử lý length prefix, tag, nested structure, extension type và dữ liệu không đầy đủ.

Kiểm soát:

- Kiểm tra frame length trước khi cấp phát buffer.
- Từ chối length âm, overflow, truncated frame và trailing data không được phép.
- Giới hạn depth, số item, string length và binary blob size.
- Chỉ chấp nhận tag/extension type đã được định nghĩa.
- Không ánh xạ extension payload sang class tùy ý.
- Kiểm soát endianness, integer range và signedness.
- Dùng parser được duy trì và fuzz test trong môi trường phát triển.
- Định nghĩa version và compatibility rule cho custom format.

Không tự viết binary parser nếu có thư viện chuẩn đã được duy trì. Nếu bắt buộc có format riêng, cần tài liệu framing, parser state machine đơn giản, test malformed input và giới hạn tài nguyên ở từng trường.

## Envelope, message type và schema version

Một message envelope giúp consumer xác định loại event, version, thời gian và correlation. Envelope cần tối thiểu và có schema rõ.

Ví dụ:

~~~json
{
  "message_id": "01JEXAMPLE0000000000000000",
  "message_type": "order.created",
  "schema_version": 1,
  "issued_at": "2026-11-28T10:30:00Z",
  "expires_at": "2026-11-28T11:00:00Z",
  "producer_id": "orders-api",
  "correlation_id": "req-7f3a",
  "payload": {
    "order_id": "ord-123",
    "tenant_id": "tenant-a"
  }
}
~~~

Các trường producer_id, tenant_id, issued_at hoặc role trong payload không tự trở thành bằng chứng tin cậy. Consumer phải xác minh provenance bằng broker ACL, workload identity, chữ ký hoặc cơ chế tin cậy phù hợp. Timestamp do producer khai báo có thể sai lệch; cần áp dụng clock skew và expiry policy. Message ID cần được dùng cho idempotency/replay tracking chứ không chỉ để log.

Schema version nên là version của hợp đồng dữ liệu, không phải tên class hoặc version runtime. Consumer cần xác định:

- Version nào được hỗ trợ.
- Có cho phép backward/forward compatibility không.
- Unknown field được bỏ qua, giữ lại hay từ chối.
- Field deprecated còn được đọc đến khi nào.
- Consumer cũ có thể xử lý event mới theo cách an toàn không.
- Có thể rollback producer mà không làm consumer hiểu sai không.

## Content-Type, framing và parser consistency

Một số hệ thống xác định format qua Content-Type, header, magic bytes hoặc schema ID. Nếu các lớp không thống nhất, một byte sequence có thể được parse khác nhau.

Nguyên tắc:

- Chọn format dựa trên cấu hình endpoint/topic hoặc allowlist Content-Type.
- Không cho client tự chọn parser class, serializer plugin hoặc schema URL.
- Từ chối Content-Type không hỗ trợ hoặc không khớp payload.
- Xác định rõ charset, encoding và byte order nếu format yêu cầu.
- Kiểm tra framing và length prefix trước khi parse.
- Không parse một lần ở gateway theo format này rồi parse lại ở backend theo format khác.
- Nếu có canonicalization, ký/verify trên representation được định nghĩa rõ.
- Từ chối trailing bytes hoặc concatenated document nếu hợp đồng không cho phép.

Parser differential giữa WAF, gateway, schema validator và consumer có thể tạo bypass. Cần dùng cùng parser/semantic hoặc kiểm thử mọi khác biệt có thể ảnh hưởng quyết định bảo mật.

## Xác minh nguồn gốc, chữ ký và tính toàn vẹn

Broker authentication chứng minh producer được phép publish theo policy broker; nó không luôn chứng minh từng message được tạo bởi đúng service nghiệp vụ nếu nhiều producer dùng chung credential hoặc broker ACL quá rộng. Với message có tác động lớn, cần cân nhắc xác minh provenance ở mức message.

Các cơ chế:

- HMAC với secret riêng giữa producer và consumer.
- Chữ ký số với private key producer và public key được consumer tin cậy.
- Broker ACL và workload identity gắn với topic/queue cụ thể.
- mTLS giữa producer và broker.
- Integrity protection trong envelope hoặc giao thức.

Khi xác minh chữ ký:

- Xác định chính xác byte sequence được ký, bao gồm header/metadata nào.
- Không parse rồi serialize lại trước verify trừ khi có canonicalization chuẩn và thống nhất.
- Dùng thuật toán hiện đại và cấu hình cố định; không để payload tự chọn thuật toán tùy ý.
- Chọn key theo key ID tra cứu trong trust store đã cấu hình; không fetch public key từ URL do message cung cấp.
- Dùng constant-time comparison cho MAC khi thư viện hỗ trợ.
- Có key rotation, key revocation và versioning.
- Ràng buộc chữ ký với message type, audience/topic, producer và thời hạn để tránh dùng chữ ký ở ngữ cảnh khác.

Ví dụ, chữ ký của order.created không nên được chấp nhận như bằng chứng cho payment.refund. Dùng domain separation hoặc ký envelope bao gồm message type, topic/audience, message ID và payload bytes.

Chữ ký không ngăn replay. Consumer vẫn cần expiry, idempotency key, nonce hoặc trạng thái đã xử lý. Encryption cũng không thay thế integrity; nếu cần bảo vệ đồng thời bí mật và toàn vẹn, dùng authenticated encryption hoặc giao thức đã được kiểm chứng.

## Compression và giới hạn tài nguyên

Message có thể được nén để giảm chi phí truyền và lưu. Nếu consumer giải nén dữ liệu do bên ngoài kiểm soát mà không giới hạn, một payload nhỏ có thể tạo dữ liệu đầu ra rất lớn, tiêu thụ CPU/memory hoặc làm cạn disk.

Kiểm soát:

- Giới hạn kích thước compressed bytes.
- Giới hạn kích thước sau giải nén.
- Giới hạn tỷ lệ nén và thời gian giải nén.
- Giới hạn số lớp compression; tránh nested compression không cần thiết.
- Kiểm tra checksum/integrity theo format.
- Giải nén theo streaming với quota nếu thư viện hỗ trợ.
- Không cấp phát buffer theo length do message khai báo trước khi kiểm tra bounds.
- Giới hạn độ sâu cấu trúc, số field, array length, string length và tổng node.
- Áp dụng timeout và concurrency limit cho parser.

Giới hạn ở broker không thay thế giới hạn ở consumer. Broker có thể giới hạn message size nhưng consumer còn có thể nhận payload qua HTTP, file, archive hoặc một lớp giải nén trung gian.

## Schema validation và business validation

Validation nên có nhiều lớp:

1. **Transport/framing:** message có đủ byte, đúng Content-Type, length và encoding không?
2. **Parser safety:** parser có giới hạn resource và không thực thi object constructor tùy ý không?
3. **Schema validation:** field, type, required, range và version có đúng hợp đồng không?
4. **Semantic validation:** giá trị có hợp lý theo nghiệp vụ không?
5. **Authorization:** producer/actor có quyền thực hiện hành động trên resource/tenant không?
6. **State validation:** thao tác có hợp lệ với trạng thái hiện tại và chưa bị xử lý trước đó không?

Ví dụ, message có schema hợp lệ với order_id và tenant_id vẫn không chứng minh producer có quyền cập nhật đơn hàng. Consumer cần tra cứu order ở backend, xác minh tenant và trạng thái, rồi mới thực hiện side effect.

Không dùng validation chỉ ở producer. Consumer phải tự xác minh vì message có thể được tạo bởi producer cũ, producer bị xâm phạm, replay hoặc công cụ vận hành. Không tin field role, is_admin, user_id hoặc tenant_id chỉ vì chúng xuất hiện trong payload.

## Injection sau deserialization

Sau khi parse, dữ liệu có thể được đưa vào sink nguy hiểm. Serializer không làm sạch dữ liệu theo ngữ cảnh sử dụng.

| Sink | Rủi ro | Kiểm soát |
|---|---|---|
| SQL query | SQL injection | Parameterized query, allowlist identifier và quyền DB tối thiểu |
| Shell/process | Command injection | Không ghép chuỗi lệnh; dùng API argument array và allowlist |
| URL fetcher | SSRF | Scheme/host allowlist, DNS/redirect validation và egress control |
| Filesystem | Path traversal | Resource ID, canonicalization và containment check |
| HTML/template | XSS/template injection | Contextual output encoding và template sandbox phù hợp |
| LDAP/query language | Injection | Parameterized API hoặc escaping theo grammar |
| Log | Log injection hoặc lộ secret | Structured logging, sanitize field và redact |
| Configuration loader | Unsafe object construction hoặc config override | Safe loader, allowlist field và schema validation |

Không nối dữ liệu parse trực tiếp vào câu lệnh, path, URL hoặc template. Dùng API có parameter và xác thực quyền ngay tại nơi thực hiện hành động.

## Replay, duplicate và idempotency

Message hợp lệ về chữ ký hoặc schema vẫn có thể được gửi lại. Queue có thể cung cấp at-least-once delivery, retry hoặc redrive; event stream có thể cho phép consumer đọc lại offset. Vì vậy, consumer cần kiểm soát duplicate và replay.

- Gán message ID hoặc idempotency key ổn định.
- Lưu trạng thái xử lý trong kho dữ liệu có tính nhất quán phù hợp.
- Kiểm tra message đã được xử lý trước khi thực hiện side effect.
- Dùng issued_at/expiry với clock skew có giới hạn khi phù hợp.
- Ràng buộc chữ ký với audience/topic và message type.
- Không dùng timestamp đơn lẻ làm chống replay.
- Có quy trình redrive DLQ và replay event lịch sử được phê duyệt.
- Thiết kế transaction/outbox/inbox khi cần phối hợp message với database.

Nếu consumer crash sau side effect nhưng trước acknowledgement, message có thể được giao lại. Idempotency cần bảo vệ chính side effect, không chỉ đánh dấu message đã đọc.

## Error handling, quarantine và DLQ

Message parse lỗi hoặc schema không hợp lệ cần được xử lý theo chính sách. Không nên retry vô hạn một payload chắc chắn không thể parse.

Phân loại:

- **Transient error:** database tạm lỗi, timeout hoặc downstream unavailable; có thể retry với backoff.
- **Permanent validation error:** schema sai, field không hợp lệ hoặc type không hỗ trợ; nên reject/quarantine.
- **Security validation failure:** chữ ký sai, producer không được phép, replay hoặc payload nghi ngờ; cần audit và cảnh báo.
- **Poison message:** luôn khiến consumer lỗi; cần giới hạn số lần thử và chuyển DLQ.

DLQ có thể chứa payload độc hại, secret hoặc dữ liệu cá nhân. Cần mã hóa, giới hạn quyền đọc, retention, audit và quy trình redrive. Không chỉnh sửa message thủ công rồi đưa lại queue mà không có validation, owner và bằng chứng. Log lỗi nên ghi message ID, schema version, parser error category và correlation ID; tránh log toàn bộ payload.

## Thiết kế Message serializer inventory

Mỗi luồng message nên có bản ghi serializer/deserializer để xác định format, producer, consumer, parser và kiểm soát.

| Trường | Nội dung cần ghi |
|---|---|
| Message flow ID | Định danh luồng tích hợp |
| Topic / queue / endpoint | Tài nguyên truyền message |
| Producer / owner | Workload tạo message và nhóm chịu trách nhiệm |
| Consumers | Workload, service, function hoặc partner nhận message |
| Format / encoding | JSON, XML, YAML, Protobuf, Avro, CBOR hoặc custom |
| Serializer library | Tên, version và cấu hình |
| Deserializer library | Tên, version, parser option và runtime |
| Schema / version | Schema ID, subject, compatibility và owner |
| Type mapping | Message type, discriminator và handler allowlist |
| Content-Type / framing | Header, charset, length prefix và format detection |
| Size / depth limits | Compressed/uncompressed size, depth, node, array và string limit |
| Compression | Codec, ratio limit và decompression policy |
| Provenance / integrity | Broker identity, HMAC/signature, key ID và audience |
| Encryption | TLS, payload encryption, key reference và rotation |
| Validation | Schema, semantic, authorization và state validation |
| Replay / idempotency | Message ID, deduplication store, expiry và replay policy |
| Error handling | Retry, quarantine, DLQ, redrive và retention |
| Sensitive data | Classification, redaction và data retention |
| Monitoring | Parse failure, unknown schema, signature failure và latency |
| Lifecycle / evidence | Active/deprecated, test, owner và ngày xác minh |

Không lưu private key, HMAC secret, token hoặc payload nhạy cảm vào inventory. Dùng key reference và schema registry reference được bảo vệ. Ghi rõ parser có native object deserialization hay polymorphic typing không; đây là thuộc tính quan trọng của bề mặt tấn công.

## Quy trình khám phá và đánh giá Message serializer

### 1. Xác định phạm vi message flow

Liệt kê queue, topic, stream, API endpoint, webhook, file exchange, cache và integration thuộc phạm vi. Xác định producer, consumer, owner, environment và loại dữ liệu. Bao gồm DLQ, retry path, replay tool và schema registry.

### 2. Tìm serializer và deserializer

Rà soát source code, dependency manifest, runtime config, framework middleware, message handler và deployment. Tìm native object serialization, polymorphic typing, custom converter, XML parser, YAML loader, schema registry client và compression library.

### 3. Xác định format và schema

Ghi Content-Type, encoding, framing, schema ID/version, type discriminator và compatibility rule. Xác định parser nào được dùng ở gateway, broker adapter và consumer. Kiểm tra các hệ thống có diễn giải cùng payload nhất quán không.

### 4. Đánh giá parser safety

Xác minh parser không khởi tạo object tùy ý, không tải external entity/schema, không cho type resolver tùy ý và có giới hạn byte, depth, node, array, string, decompression và parse time. Kiểm tra dependency version và cấu hình thực tế.

### 5. Đánh giá provenance và integrity

Xác định broker ACL, workload identity, mTLS, HMAC hoặc chữ ký. Kiểm tra byte nào được ký, key lookup, audience/topic binding, rotation, expiry và replay control. Không coi producer_id trong payload là bằng chứng nếu không được xác minh.

### 6. Đánh giá validation và business action

Kiểm tra schema, type, range, duplicate key, unknown field, tenant, object ownership, role, state và idempotency. Lần theo dữ liệu sau parse đến SQL, shell, URL, path, template, file hoặc API call.

### 7. Kiểm thử có phạm vi

Dùng fixture và message giả lập. Kiểm tra malformed input, duplicate key, unknown type, oversized/deep payload, invalid signature, expired message, replay, schema mismatch, compression limit và DLQ. Không gửi payload khai thác hoặc message phá hoại vào hệ thống ngoài phạm vi.

### 8. Ghi nhận, ưu tiên và cập nhật inventory

Ghi flow, producer/consumer, format, parser, schema, key reference, limits, validation, owner, evidence và mức ưu tiên. Theo dõi remediation và cập nhật khi đổi library, schema, message type, producer, consumer hoặc transport.

## Ví dụ: event thanh toán được serialize và xử lý

Một Payment API phát event payment.completed lên topic. Billing worker nhận message, cập nhật hóa đơn và gửi thông báo. Message chứa event ID, payment ID, order ID, tenant ID, currency và amount. Topic chỉ cho Payment API publish; Billing worker chỉ được consume topic đã khai báo.

~~~json
{
  "message_id": "evt-01JEXAMPLE",
  "message_type": "payment.completed",
  "schema_version": 2,
  "issued_at": "2026-11-28T10:30:00Z",
  "producer_id": "payment-api",
  "audience": "billing-worker",
  "payload": {
    "payment_id": "pay-123",
    "order_id": "ord-456",
    "tenant_id": "tenant-a",
    "amount_minor": 12500,
    "currency": "VND"
  }
}
~~~

Consumer không nên tin producer_id hoặc tenant_id chỉ vì payload khai báo. Luồng xử lý:

1. Broker xác minh workload identity của publisher và policy publish vào topic.
2. Consumer nhận byte, kiểm tra Content-Type, size và schema version được hỗ trợ.
3. Nếu có chữ ký message, consumer xác minh trên byte representation đã quy định trước khi parse.
4. Deserializer dùng parser an toàn và giới hạn tài nguyên.
5. Consumer kiểm tra schema, event type, amount range, currency và required fields.
6. Consumer tra cứu payment/order trong database, xác minh tenant và trạng thái hiện tại.
7. Idempotency store xác định event ID đã được xử lý hay chưa.
8. Consumer cập nhật invoice trong transaction và ghi trạng thái xử lý.
9. Sau khi commit, consumer acknowledge message; lỗi vĩnh viễn được quarantine/DLQ theo policy.

Nếu payload khai báo amount khác với payment record, consumer dùng nguồn dữ liệu nghiệp vụ có thẩm quyền hoặc từ chối theo quy tắc. Nếu event được phát lại, idempotency ngăn cập nhật hoặc gửi thông báo lặp. Nếu schema version không hỗ trợ, message được cách ly thay vì đoán cấu trúc.

### Tình huống cần xác minh

| Tình huống | Kết quả mong đợi |
|---|---|
| Publisher hợp lệ gửi event đúng schema | Consumer parse và xử lý theo quyền |
| Principal khác publish vào topic | Broker từ chối |
| Message có type không nằm trong allowlist | Từ chối/quarantine |
| JSON có duplicate key | Parser strict từ chối |
| Message quá lớn hoặc quá sâu | Từ chối trước khi tiêu thụ quá nhiều tài nguyên |
| Chữ ký sai hoặc key không tin cậy | Không xử lý payload |
| Audience không đúng consumer | Từ chối |
| Tenant trong payload không khớp payment record | Từ chối và audit |
| Event ID đã xử lý | Không lặp side effect |
| Schema version không hỗ trợ | Quarantine/DLQ và cảnh báo |

## Ưu tiên rủi ro Message serializer

Các yếu tố cần xem xét khi xếp hạng:

- Consumer deserialize native object hoặc cho payload chọn class/type tùy ý.
- Parser có external entity, unsafe YAML constructor hoặc schema URL tùy ý.
- Message đến từ Internet, partner hoặc producer có quyền publish rộng.
- Không có size/depth/decompression limit.
- Gateway và backend parse cùng payload khác nhau.
- Duplicate key hoặc numeric precision có thể thay đổi ý nghĩa giao dịch.
- Consumer tin tenant, role, producer hoặc amount từ payload.
- Message có chữ ký nhưng không ràng buộc audience/topic/type hoặc không chống replay.
- Payload sau parse đi đến SQL, shell, URL, path hoặc template mà không có kiểm soát.
- DLQ/log/trace chứa dữ liệu nhạy cảm hoặc payload độc hại.

| Mức ưu tiên | Dấu hiệu gợi ý | Hành động |
|---|---|---|
| Khẩn cấp | Unsafe deserialization từ nguồn không tin cậy có thể kích hoạt code/side effect; parser có thể truy cập dữ liệu hoặc mạng đặc quyền | Ngừng đường parse nguy hiểm theo quy trình ứng phó, cô lập consumer và chuyển sang format an toàn |
| Cao | Type resolver rộng, parser limits thiếu, signature/provenance không xác minh hoặc business authorization dựa vào payload | Thu hẹp type, giới hạn parser, xác minh producer và kiểm tra quyền tại consumer |
| Trung bình | Schema version, duplicate key, numeric range, DLQ hoặc monitoring chưa đầy đủ | Bổ sung strict validation, inventory và test theo thời hạn |
| Thấp | Format/schema rõ, parser an toàn, provenance và giới hạn được kiểm thử | Duy trì review theo vòng đời |

Mức ưu tiên thực tế phụ thuộc nguồn message, quyền consumer, dữ liệu, khả năng khai thác và hành động sau parse. Một parser chỉ nhận message nội bộ vẫn có rủi ro nếu nhiều producer hoặc workload có thể publish.

## Kiểm thử và xác minh sau khắc phục

Kiểm thử nên chứng minh parser từ chối dữ liệu sai một cách an toàn và consumer chỉ thực hiện hành động được phép:

- Format và Content-Type không hỗ trợ bị từ chối.
- Parser không khởi tạo class/object tùy ý từ payload.
- XML DTD/external entity bị tắt nếu không cần.
- YAML dùng safe loader và giới hạn alias/depth/resource.
- JSON duplicate key, non-standard number và kiểu sai bị từ chối theo policy.
- Protobuf/Avro schema version và unknown field được xử lý đúng hợp đồng.
- Type discriminator chỉ chọn handler trong allowlist.
- Payload byte size, decompressed size, depth, array count và parse time có giới hạn.
- Signature/HMAC được xác minh trên representation chính xác và key thuộc trust store.
- Audience, topic, message type, expiry và producer identity được kiểm tra.
- Message replay/duplicate không lặp side effect.
- Tenant, object, role và business state được xác minh từ nguồn có thẩm quyền.
- Giá trị sau parse được dùng qua parameterized API hoặc encoding phù hợp.
- Error log không ghi secret hoặc toàn bộ payload nhạy cảm.
- DLQ, quarantine và redrive có quyền, retention và audit phù hợp.

Dùng message fixture, parser unit test, contract test và integration test trong môi trường được phê duyệt. Fuzz testing nên chạy trong môi trường cô lập, có giới hạn CPU/memory và không kết nối dữ liệu production. Không thử gadget chain hoặc payload thực thi mã trên hệ thống đang phục vụ người dùng.

## Duy trì inventory theo vòng đời

Message serializer surface thay đổi khi thêm producer/consumer, nâng thư viện, đổi schema hoặc thay broker. Cần cập nhật inventory khi:

- Thêm hoặc xóa topic, queue, endpoint, producer hoặc consumer.
- Thay JSON/XML/YAML/Protobuf/Avro/CBOR hoặc custom format.
- Thay serializer/deserializer library, version hoặc parser option.
- Bật polymorphic typing, custom converter hoặc native serialization.
- Thay schema, field type, field number, default hoặc compatibility mode.
- Thay Content-Type, charset, framing, compression hoặc size limit.
- Thay HMAC/signature algorithm, key, audience hoặc trust store.
- Thay retry, DLQ, redrive, replay hoặc idempotency logic.
- Phát hiện parser vulnerability, type confusion, duplicate-key ambiguity hoặc resource exhaustion.

Đưa schema compatibility check, dependency scanning, parser config review và malformed-input test vào CI/CD. Thay đổi schema cần owner và consumer impact review. Khi ngừng message type, thu hồi producer permission, dừng consumer, xử lý retention/DLQ và cập nhật schema registry.

Các chỉ số hữu ích gồm tỷ lệ flow có schema/owner, số consumer dùng native deserialization, số parser chưa có resource limits, số unknown schema/type, parse failure rate, signature failure, duplicate/replay count, DLQ age, số message có payload nhạy cảm bị log và thời gian cập nhật consumer sau schema change.

## Những nhầm lẫn thường gặp

- **JSON luôn an toàn.** JSON tránh nhiều rủi ro native object deserialization nhưng vẫn có duplicate key, type confusion, parser DoS và injection sau parse.
- **Message đến từ broker nội bộ thì đáng tin.** Producer có thể bị xâm phạm hoặc policy publish quá rộng; consumer vẫn phải xác minh dữ liệu.
- **Schema hợp lệ đồng nghĩa hành động hợp lệ.** Schema không chứng minh quyền trên tenant, object hoặc giao dịch.
- **Chỉ cần validate sau deserialize.** Side effect của unsafe constructor hoặc external entity có thể xảy ra trong lúc parse.
- **Safe YAML loader ngăn mọi DoS.** Nó giảm nguy cơ object construction nhưng vẫn cần giới hạn alias, depth, size và thời gian.
- **Chữ ký hợp lệ ngăn replay.** Chữ ký xác minh integrity/provenance; consumer vẫn cần expiry và idempotency.
- **Encryption bảo đảm message không bị giả mạo.** Encryption không nhất thiết cung cấp integrity nếu không dùng authenticated encryption hoặc MAC/signature.
- **Unknown field luôn nên bỏ qua.** Tùy hợp đồng, field mới có thể thay đổi semantics; cần compatibility policy rõ.
- **Polymorphic typing tiện nên có thể bật toàn cục.** Type discriminator do payload điều khiển có thể mở rộng class được khởi tạo.
- **Broker giới hạn message size là đủ.** Giải nén và cấu trúc lồng sâu có thể tiêu thụ nhiều tài nguyên hơn byte truyền.
- **Producer khai báo tenant_id là đủ để phân vùng dữ liệu.** Consumer phải xác minh tenant từ identity và nguồn dữ liệu có thẩm quyền.
- **DLQ chỉ chứa message lỗi nên không nhạy cảm.** DLQ có thể chứa payload độc hại, secret hoặc dữ liệu cá nhân.

## Tự kiểm tra

1. Serialization và deserialization khác nhau thế nào và vì sao deserializer là trust boundary?
2. Unsafe native object deserialization có thể tạo gadget chain ra sao?
3. Duplicate JSON key có thể gây parser differential như thế nào?
4. Vì sao XML parser cần tắt DTD và external entity khi xử lý dữ liệu không tin cậy?
5. Safe YAML loader vẫn cần giới hạn tài nguyên nào?
6. Protobuf field number và Avro schema compatibility cần được quản lý ra sao?
7. Chữ ký message cần ràng buộc những trường/ngữ cảnh nào để giảm replay và cross-context use?
8. Phân biệt parser validation, schema validation, business validation và authorization.
9. Những giới hạn nào cần có cho compressed và nested message?
10. Những thay đổi nào cần kích hoạt rà soát lại Message serializer inventory?

## Kết luận

Message serializer quyết định cách dữ liệu được biểu diễn, truyền và khôi phục giữa các thành phần, vì vậy serializer/deserializer là một phần của integration attack surface. Quản lý an toàn cần ưu tiên format dữ liệu có schema rõ, tránh native object deserialization, giới hạn kiểu và tài nguyên parser, xử lý nhất quán encoding/framing, xác minh nguồn gốc và toàn vẹn khi cần, đồng thời kiểm tra quyền nghiệp vụ sau parse. Chống replay, idempotency, DLQ có kiểm soát và inventory theo vòng đời giúp message không trở thành đường đưa dữ liệu độc hại hoặc hành động trái phép vào hệ thống.
