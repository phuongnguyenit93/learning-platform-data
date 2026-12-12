# Encode payload theo serializer được duy trì

Ứng dụng thường gửi dữ liệu ra message broker, queue, event bus hoặc webhook để service khác xử lý. Payload có thể chứa dữ liệu người dùng, trạng thái nghiệp vụ, định danh tài nguyên và metadata. Nếu ứng dụng tự ghép JSON/XML bằng nối chuỗi hoặc dùng một serializer tự viết, dữ liệu có thể làm hỏng cấu trúc thông điệp, bị diễn giải sai hoặc tạo ra injection ở consumer. Khác biệt về encoding giữa producer và consumer còn có thể làm sai chữ ký, sai dữ liệu hoặc gây lỗi tương thích khi triển khai.

Serializer được duy trì là thư viện hoặc công cụ serialization có cộng đồng/nhà cung cấp hỗ trợ, tài liệu rõ, được cập nhật bảo mật và tương thích với định dạng message đã chọn. Dùng serializer đúng định dạng giúp chuyển object thành bytes theo quy tắc đã định nghĩa, xử lý escaping và kiểu dữ liệu nhất quán, đồng thời giảm nhu cầu tự viết parser/encoder.

Bài học này thuộc phạm vi bảo vệ dữ liệu khi ứng dụng phát message ra hệ thống khác. Trọng tâm là xác thực dữ liệu theo schema, dùng serializer được duy trì cho đúng định dạng, quản lý encoding bytes, giữ hợp đồng giữa producer và consumer, và kiểm thử payload thực tế trước khi publish.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt serialization, character encoding, escaping, compression, encryption và signing.
- Chọn serializer được duy trì phù hợp với định dạng message.
- Serialize JSON, XML và schema-based binary payload mà không nối chuỗi thủ công.
- Xác thực payload trước khi serialize và kiểm tra kích thước sau khi encode.
- Xử lý Unicode, số lớn, decimal, timestamp, null và giá trị không biểu diễn được.
- Thiết lập content type, charset, schema version và message metadata rõ ràng.
- Tránh serializer/parser khác nhau diễn giải cùng một payload theo cách không tương thích.
- Duy trì schema evolution giữa producer và consumer.
- Tạo chữ ký trên đúng bytes hoặc canonical representation.
- Kiểm thử payload, dependency, lỗi serialization và đường publish thực tế.

## 1. Serialization là gì?

Serialization chuyển một cấu trúc dữ liệu trong chương trình thành representation có thể truyền hoặc lưu trữ. Representation có thể là văn bản như JSON/XML hoặc bytes theo schema như Protocol Buffers, Avro hay MessagePack.

Ví dụ object trong ứng dụng:

~~~ts
const event = {
  eventId: "evt_1042",
  eventType: "invoice.paid",
  occurredAt: "2026-12-12T10:30:00.000Z",
  invoiceId: "inv_2007",
  amountMinor: 125000,
  currency: "VND"
};
~~~

Producer serialize object này thành bytes theo định dạng được hợp đồng message quy định. Broker lưu/chuyển bytes đó; consumer parse bytes theo cùng định dạng và schema tương thích.

Serialization không tự xác định dữ liệu có hợp lệ về nghiệp vụ hay caller có quyền phát message hay không. Nó cũng không mã hóa bí mật. Đó là các lớp kiểm soát riêng.

### 1.1 Phân biệt các thao tác thường bị nhầm

| Thao tác | Mục đích | Ví dụ |
|---|---|---|
| Validation | Kiểm tra dữ liệu có đúng hợp đồng và quy tắc không | eventType hợp lệ, amountMinor không âm |
| Serialization | Chuyển object thành representation | Object thành JSON bytes |
| Character encoding | Chuyển ký tự thành bytes | UTF-8 |
| Escaping | Biểu diễn ký tự có ý nghĩa cú pháp trong định dạng | Quote trong JSON string |
| Compression | Giảm kích thước payload | Gzip hoặc Zstandard |
| Encryption | Giữ bí mật nội dung | Mã hóa payload theo key policy |
| Signing / MAC | Xác minh nguồn gốc và tính toàn vẹn | HMAC trên message bytes |

Không dùng Base64 như encryption. Không dùng JSON escaping như validation. Không coi serializer là sanitizer HTML hoặc SQL encoder. Mỗi thao tác giải quyết một vấn đề khác nhau.

### 1.2 Vì sao không tự ghép payload?

Ví dụ không an toàn:

~~~ts
const payload =
  '{"eventType":"' + eventType +
  '","displayName":"' + displayName + '"}';

await broker.publish(topic, Buffer.from(payload));
~~~

Nếu displayName chứa dấu nháy, dấu gạch chéo ngược hoặc ký tự điều khiển, chuỗi JSON có thể sai cú pháp hoặc bị thay đổi cấu trúc. Một lỗi tương tự trong XML có thể làm hỏng markup hoặc tạo element/attribute ngoài dự kiến.

Dùng serializer:

~~~ts
const payload = JSON.stringify({
  eventType,
  displayName
});

await broker.publish(topic, Buffer.from(payload, "utf8"));
~~~

Serializer xử lý escaping theo JSON grammar. Ứng dụng vẫn phải kiểm tra schema, field được phép, độ dài và ý nghĩa nghiệp vụ trước khi publish.

## 2. Chọn serializer được duy trì

Serializer nên được chọn theo định dạng message, môi trường runtime và hợp đồng giữa producer/consumer.

Tiêu chí lựa chọn:

- Có tài liệu chính thức và API rõ.
- Được duy trì, có lịch phát hành và bản vá bảo mật.
- Hỗ trợ định dạng và phiên bản schema mà hệ thống dùng.
- Xử lý đúng Unicode, kiểu dữ liệu và lỗi parse/serialize.
- Có khả năng giới hạn hoặc kiểm soát các tính năng nguy hiểm.
- Không yêu cầu bật chế độ thực thi mã khi deserialize.
- Có test, cộng đồng hoặc nhà cung cấp đáng tin.
- Tương thích với runtime và dependency policy của tổ chức.
- Có cách quản lý schema version và compatibility.
- Không tự ý bỏ qua field hoặc chuyển đổi kiểu mà không có cấu hình rõ.

Không chọn thư viện chỉ vì API ngắn hoặc phổ biến trong một ví dụ. Kiểm tra phiên bản, maintenance status, security advisory, transitive dependencies và cách cấu hình mặc định.

### 2.1 Một số định dạng thường gặp

| Định dạng | Serializer thường dùng | Khi phù hợp |
|---|---|---|
| JSON | JSON serializer của runtime hoặc thư viện được duy trì | API/event dễ đọc, nhiều ngôn ngữ hỗ trợ |
| XML | XML serializer có API tạo node/element | Hợp đồng tích hợp dùng XML hoặc SOAP |
| Protocol Buffers | Compiler và runtime chính thức | Schema typed, payload nhị phân, đa ngôn ngữ |
| Avro | Runtime Avro và schema registry nếu có | Event streaming và schema evolution |
| MessagePack | Thư viện MessagePack được duy trì | Payload nhị phân compact khi hai bên cùng hỗ trợ |
| CBOR | Thư viện CBOR được duy trì | Dữ liệu nhị phân có kiểu và hệ sinh thái phù hợp |

Không đổi định dạng tùy tiện ở một phía. Producer và consumer phải thống nhất media type, schema, encoding và quy tắc xử lý phiên bản.

## 3. JSON: dùng serializer chuẩn và kiểm tra kiểu dữ liệu

JSON thường là lựa chọn cho event và message vì dễ quan sát, có hỗ trợ rộng và có thể kiểm tra bằng công cụ thông thường.

Ví dụ Node.js:

~~~ts
type InvoicePaidEvent = {
  eventId: string;
  eventType: "invoice.paid";
  occurredAt: string;
  invoiceId: string;
  amountMinor: number;
  currency: string;
};

function serializeInvoicePaid(event: InvoicePaidEvent): Buffer {
  const json = JSON.stringify(event);
  return Buffer.from(json, "utf8");
}
~~~

Trong ứng dụng thực tế, kiểu TypeScript không xác thực dữ liệu runtime. Dữ liệu từ request, database hoặc message khác vẫn phải qua schema validator trước khi được đưa vào event.

### 3.1 Các trường hợp JSON cần chú ý

JSON có quy tắc biểu diễn giá trị cụ thể:

- String phải được escape dấu nháy, backslash và control character.
- Number không biểu diễn NaN hoặc Infinity như các giá trị JSON hợp lệ.
- Undefined không phải JSON value; trong object, property undefined thường bị bỏ qua bởi JSON.stringify, còn trong array có thể được chuyển thành null.
- BigInt không được JSON.stringify mặc định serialize trực tiếp.
- Date cần chuyển thành representation có quy ước rõ, thường là ISO 8601 UTC.
- Decimal tiền tệ không nên vô tình chuyển sang floating-point không chính xác.
- Circular reference có thể khiến serializer báo lỗi.
- Hàm và symbol không phải JSON value.

Không để serializer tự bỏ field quan trọng mà không phát hiện. Nếu event bắt buộc có amount hoặc occurredAt nhưng giá trị thành undefined, validation phải từ chối trước publish.

### 3.2 Số lớn và decimal

JavaScript Number chỉ biểu diễn chính xác số nguyên trong một miền giới hạn. Nếu event chứa account number, identifier dạng số lớn hoặc integer vượt giới hạn an toàn, chuyển thành string theo hợp đồng hoặc dùng định dạng hỗ trợ integer chính xác.

Với tiền tệ:

- Dùng integer theo đơn vị nhỏ nhất nếu nghiệp vụ phù hợp, ví dụ amountMinor.
- Hoặc dùng decimal type và serializer có quy tắc decimal rõ.
- Không chuyển Decimal thành Number nếu có thể mất độ chính xác.
- Quy định scale, rounding và currency.
- Consumer phải parse cùng quy ước.

Không dựa vào cách hiển thị số trong log để xác định payload đã giữ nguyên chính xác.

### 3.3 Timestamp và timezone

Không serialize timestamp theo locale của máy chạy. Dùng định dạng thống nhất, có timezone rõ ràng, thường là ISO 8601 UTC hoặc epoch theo hợp đồng.

Ví dụ:

~~~json
{
  "occurredAt": "2026-12-12T10:30:00.000Z"
}
~~~

Quy định rõ độ chính xác, UTC offset, cách biểu diễn null và trường hợp timestamp thiếu. Không để consumer tự suy luận timezone theo locale.

### 3.4 JSON escaping không phải HTML escaping

JSON serializer tạo JSON hợp lệ. Nó không tự làm JSON an toàn để nhúng vào HTML hoặc script block. Nếu payload JSON được render trong trang web, phải xử lý theo context HTML/JavaScript riêng và dùng cơ chế script-safe embedding của framework.

Tương tự, JSON string không được nối vào SQL, shell hoặc HTML mà không áp dụng cơ chế đúng cho sink tiếp theo. Serialization bảo vệ grammar của JSON, không phải mọi grammar sau đó.

## 4. XML: dùng XML serializer, không nối chuỗi

XML có các ký tự và cấu trúc riêng. Dấu nhỏ hơn, dấu ampersand, dấu nháy trong attribute và namespace đều có ý nghĩa cú pháp.

Không tạo XML bằng cách nối input:

~~~ts
const xml =
  "<customer><name>" + customerName +
  "</name></customer>";
~~~

Dùng XML builder/serializer được duy trì để tạo element và text node:

~~~ts
const document = xmlBuilder.create({ version: "1.0", encoding: "UTF-8" });
document.ele("customer")
  .ele("name", {}, customerName);

const xml = document.end({ prettyPrint: false });
~~~

API cụ thể phụ thuộc thư viện XML đang dùng; ví dụ chỉ minh họa việc thêm dữ liệu như text node. Không tự viết XML escaping bằng replace một vài ký tự.

### 4.1 Namespace và attribute

- Dùng namespace URI cố định theo schema.
- Tên element và attribute do ứng dụng định nghĩa.
- Giá trị từ dữ liệu được truyền vào API text/attribute của serializer.
- Không lấy tên element, namespace hoặc attribute tùy ý từ request.
- Không chèn raw XML fragment nếu chưa được kiểm tra theo schema và context.
- Kiểm thử ký tự đặc biệt và Unicode.

Nếu cần extension element động, ánh xạ loại extension sang namespace/name được allowlist. Không cho dữ liệu bên ngoài tạo cấu trúc XML tùy ý.

### 4.2 XML declaration và encoding

Nếu XML declaration ghi UTF-8, bytes thực tế phải được encode UTF-8. Không tạo string UTF-16 rồi gửi bytes theo encoding khác trong khi header hoặc declaration nói UTF-8.

Đặt Content-Type hoặc message metadata theo hợp đồng, ví dụ application/xml; charset=utf-8. Kiểm thử bytes thực tế, không chỉ nhìn chuỗi trong log.

### 4.3 XML serializer không thay thế kiểm tra schema

Serializer có thể tạo XML well-formed nhưng payload vẫn sai XSD hoặc vi phạm nghiệp vụ. Nếu consumer yêu cầu XSD, validate output theo schema tương ứng trước publish hoặc trong test. Không bật DTD hoặc external entity feature ở parser consumer một cách không cần thiết; parser configuration là kiểm soát phía nhận riêng.

## 5. Schema-based binary serializer

Với Protocol Buffers, Avro hoặc định dạng tương tự, schema định nghĩa field và kiểu dữ liệu. Công cụ sinh code hoặc runtime serializer chuyển object sang bytes theo wire format.

Lợi ích:

- Contract rõ ràng giữa nhiều ngôn ngữ.
- Kiểu dữ liệu và field được mô tả.
- Có thể giảm kích thước so với JSON.
- Có cơ chế tương thích schema theo quy tắc của định dạng.
- Ít cần tự parse cấu trúc bytes.

Nhưng schema-based serializer không tự xác nhận quyền hoặc mọi business rule. Một message vẫn có thể hợp lệ theo schema nhưng không hợp lệ theo nghiệp vụ.

### 5.1 Protocol Buffers

Quy trình phổ biến:

1. Định nghĩa message trong file schema.
2. Sinh code từ compiler tương ứng.
3. Validate giá trị và required business fields ở ứng dụng.
4. Dùng generated API để tạo message.
5. Serialize thành bytes bằng runtime chính thức.
6. Publish bytes kèm content type/schema metadata theo hợp đồng.
7. Consumer parse bằng schema/code tương thích.

Không tự ghi wire format bằng thao tác bit hoặc nối byte. Không tự thay field number đã phát hành; field number là một phần của contract. Đánh dấu field đã xóa là reserved theo hướng dẫn định dạng để tránh tái sử dụng ngoài ý muốn.

### 5.2 Avro và schema registry

Avro thường dùng schema writer/reader và có thể kết hợp schema registry. Producer serialize record theo writer schema; consumer dùng reader schema tương thích để đọc.

Cần quản lý:

- Schema subject và version.
- Compatibility mode được chọn.
- Default value cho field mới theo quy tắc Avro.
- Field bị xóa hoặc đổi kiểu.
- ID schema hoặc framing metadata trong message.
- Chính sách khi consumer không tìm được schema.
- Quyền truy cập registry và cache schema.

Không chỉ kiểm tra schema registry đã nhận schema. Cần test producer và consumer thực tế với các phiên bản được hỗ trợ.

## 6. Đừng serialize object nội bộ trực tiếp

Không gửi nguyên domain entity hoặc database record ra message. Object nội bộ có thể chứa field không thuộc event contract:

- Password hash, reset token hoặc API credential.
- Internal note, risk score hoặc moderation state.
- Tenant/owner metadata không cần cho consumer.
- ORM relation, lazy proxy hoặc metadata.
- Field mới được thêm vào model sau này.
- Dữ liệu cá nhân không cần cho mục đích event.

Tạo event DTO riêng bằng allowlist:

~~~ts
type InvoicePaidPayload = {
  eventId: string;
  eventType: "invoice.paid";
  occurredAt: string;
  invoiceId: string;
  amountMinor: number;
  currency: string;
};

function toInvoicePaidPayload(
  invoice: InvoiceEntity,
  eventId: string,
  occurredAt: string
): InvoicePaidPayload {
  return {
    eventId,
    eventType: "invoice.paid",
    occurredAt,
    invoiceId: invoice.publicId,
    amountMinor: invoice.amountMinor,
    currency: invoice.currency
  };
}
~~~

Chỉ các field đã công bố mới được đưa vào payload. Không dùng spread toàn bộ entity rồi xóa field nhạy cảm. DTO cũng giúp schema review và versioning rõ hơn.

## 7. Validate trước khi serialize

Serializer kiểm tra cú pháp representation, nhưng không nhất thiết kiểm tra hợp đồng nghiệp vụ. Trước khi serialize:

- Kiểm tra event type nằm trong danh sách được phép.
- Kiểm tra required fields và kiểu runtime.
- Giới hạn độ dài string và số phần tử array.
- Giới hạn nested depth và tổng kích thước dữ liệu.
- Kiểm tra enum và numeric range.
- Kiểm tra timestamp và timezone.
- Kiểm tra field nhạy cảm có bị đưa vào DTO không.
- Kiểm tra tenant, owner và quyền phát event.
- Xác định cách xử lý null, missing và default.
- Kiểm tra payload không chứa dữ liệu không được phép chia sẻ với consumer.

Không tự động ép mọi kiểu về string hoặc bỏ field không hợp lệ để message vẫn publish. Nếu payload không đáp ứng contract, từ chối publish, đưa vào error handling có kiểm soát hoặc tạo event lỗi theo thiết kế.

### 7.1 Reject unknown field trong event DTO

Nếu payload được xây từ request hoặc object không tin cậy, dùng schema runtime với chính sách unknown field rõ ràng. Với producer tạo event nội bộ, DTO allowlist vẫn là lớp chính để ngăn field nội bộ lọt ra.

Unknown field trong message do producer khác gửi vào cần xử lý theo compatibility contract: có thể bỏ qua field optional mới trong consumer tolerant, nhưng không được bỏ qua field mới có ý nghĩa bảo mật bắt buộc.

## 8. Character encoding và bytes trên transport

Một chuỗi trong runtime không phải lúc nào cũng là bytes trên wire. Producer cần quy định encoding rõ ràng.

Với JSON/XML text, UTF-8 là lựa chọn phổ biến và cần được ghi trong contract hoặc content metadata. Ví dụ Node.js:

~~~ts
const json = JSON.stringify(payload);
const bytes = Buffer.from(json, "utf8");
~~~

Consumer phải giải mã bằng encoding đã thống nhất. Không tự đoán charset từ byte đầu hoặc locale máy.

Kiểm tra:

- Encoding khai báo khớp bytes thực tế.
- Không có double encoding hoặc double decoding.
- Unicode supplementary characters được giữ nguyên.
- Ký tự kết hợp được xử lý theo contract.
- Invalid byte sequence bị từ chối hoặc xử lý rõ.
- Không thay ký tự lỗi bằng dấu hỏi một cách âm thầm nếu dữ liệu nghiệp vụ cần bảo toàn.

Với binary serializer, không chuyển bytes thành string theo UTF-8. Dùng byte array/Buffer trực tiếp. Chuyển binary sang Base64 chỉ khi transport hoặc envelope yêu cầu text representation, và phải giải mã đúng một lần ở consumer.

## 9. Compression, encryption và signing

Các bước này thường xuất hiện quanh serialization nhưng có mục đích khác.

Một pipeline message có thể là:

1. Validate payload.
2. Tạo event DTO.
3. Serialize theo định dạng và schema.
4. Nén nếu cần.
5. Ký hoặc tạo MAC trên representation đã quy định.
6. Mã hóa nếu yêu cầu bảo mật nội dung.
7. Đóng gói envelope và publish.

Thứ tự thực tế phụ thuộc giao thức và thiết kế. Producer/consumer phải thống nhất chính xác bytes nào được ký, mã hóa hoặc nén.

### 9.1 Signing cần representation ổn định

Nếu chữ ký được tính trên JSON bytes, thay đổi thứ tự key, khoảng trắng, escaping hoặc format timestamp có thể làm chữ ký khác dù dữ liệu logic tương đương.

Có hai hướng thường gặp:

- Ký chính xác bytes đã serialize và truyền cùng bytes đó không thay đổi.
- Dùng canonicalization được đặc tả rõ rồi ký canonical bytes.

Không tự viết JSON canonicalization bằng cách sort key đơn giản rồi giả định đã xử lý hết số, Unicode, escaping và duplicate key. Dùng tiêu chuẩn/thư viện được duy trì phù hợp với giao thức chữ ký.

Không parse rồi serialize lại payload trước khi xác minh chữ ký nếu giao thức yêu cầu xác minh trên raw bytes. Trình tự parse, canonicalize và verify phải đúng đặc tả.

### 9.2 Encryption không thay serialization

Encryption giữ bí mật bytes; nó không xác minh payload có đúng schema hay không. Một ciphertext hợp lệ có thể giải mã thành dữ liệu sai contract. Cần validate sau decrypt và trước khi consumer thực hiện nghiệp vụ.

Quản lý key, nonce/IV, algorithm và rotation theo giao thức bảo mật riêng. Không tự xây thuật toán mã hóa hoặc dùng Base64 thay encryption.

## 10. Message envelope và metadata

Payload thường đi kèm metadata như:

- Message ID hoặc event ID.
- Event type.
- Schema version hoặc schema ID.
- Content type.
- Encoding/charset.
- Occurred-at timestamp.
- Correlation ID và causation ID.
- Producer identity hoặc source.
- Trace context.
- Idempotency key nếu cần.

Chỉ đưa metadata cần thiết. Không đặt token, secret hoặc thông tin cá nhân vào header broker nếu không có lý do và policy phù hợp.

Ví dụ envelope JSON:

~~~json
{
  "eventId": "evt_1042",
  "eventType": "invoice.paid",
  "schemaVersion": 2,
  "occurredAt": "2026-12-12T10:30:00.000Z",
  "data": {
    "invoiceId": "inv_2007",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
~~~

Hợp đồng phải xác định field nào thuộc envelope, field nào thuộc data, và metadata nào được broker truyền ngoài payload. Không để cùng một field xuất hiện ở cả header và body với giá trị mâu thuẫn mà không có quy tắc ưu tiên.

## 11. Schema evolution và tương thích producer/consumer

Message có thể được giữ trong queue lâu hơn vòng đời một deployment. Producer mới và consumer cũ có thể cùng hoạt động trong thời gian rollout. Do đó, thay đổi schema cần được quản lý.

Các loại thay đổi:

- Thêm field optional.
- Thêm field required.
- Xóa field.
- Đổi tên field.
- Đổi kiểu dữ liệu.
- Thay enum.
- Thay nested structure.
- Đổi semantics dù kiểu không đổi.

Một thay đổi cú pháp tương thích chưa chắc tương thích nghiệp vụ. Ví dụ field status vẫn là string nhưng ý nghĩa mới có thể khiến consumer cũ xử lý sai.

### 11.1 Quy tắc triển khai an toàn

- Định nghĩa compatibility policy: backward, forward hoặc full compatibility.
- Thêm field mới dưới dạng optional/default nếu định dạng hỗ trợ và hợp đồng cho phép.
- Triển khai consumer có thể đọc cả schema cũ và mới trước khi producer phát field mới.
- Không đổi kiểu field đã phát hành nếu consumer cũ chưa được nâng cấp.
- Không tái sử dụng field number/tag đã xóa trong Protobuf.
- Với Avro, kiểm tra writer/reader schema và default.
- Với JSON, quy định unknown field, missing và null riêng.
- Version hóa event khi semantics thay đổi đáng kể.
- Giữ consumer có thể xử lý message cũ trong thời gian retention/replay.

### 11.2 Unknown enum và giá trị tương lai

Consumer có thể nhận enum value mới mà phiên bản hiện tại không biết. Nếu enum ảnh hưởng quyền, thanh toán hoặc trạng thái bảo mật, không mặc định map sang trạng thái an toàn hoặc bỏ qua.

Xác định rõ:
- Unknown enum có thể được giữ như opaque value không?
- Có thể bỏ qua event hay cần dead-letter?
- Consumer có thể tiếp tục các phần không phụ thuộc field đó không?
- Field mới có thay đổi authorization hoặc side effect không?

Fail closed hoặc cách ly message khi không thể diễn giải an toàn. Không biến unknown security state thành success mặc định.

## 12. Serializer phải an toàn với nội dung không tin cậy

Một serializer chuẩn giúp giữ cú pháp của định dạng nhưng không ngăn mọi dạng lạm dụng dữ liệu.

Ví dụ:

- JSON serializer tạo JSON hợp lệ nhưng payload vẫn có thể quá lớn hoặc chứa field nhạy cảm.
- XML serializer escape text nhưng dữ liệu vẫn có thể chứa nội dung nghiệp vụ không mong muốn.
- Binary serializer giữ kiểu nhưng consumer vẫn có thể bị cạn tài nguyên bởi message lớn hoặc nested structure sâu.
- CSV serializer tạo hàng/cột đúng cú pháp nhưng spreadsheet có thể diễn giải cell bắt đầu bằng dấu bằng hoặc ký tự điều khiển thành công thức.

Cần áp dụng giới hạn kích thước, số field, array length, nested depth và thời gian xử lý. Nếu payload sau serialization vượt giới hạn broker, từ chối hoặc chia nhỏ theo giao thức thay vì cắt bytes tùy tiện.

### 12.1 CSV và spreadsheet formula injection

Nếu message hoặc export tạo CSV để người dùng mở trong spreadsheet, cell có thể bị diễn giải như công thức khi bắt đầu bằng một số ký tự đặc biệt như =, +, - hoặc @ tùy ứng dụng spreadsheet và locale.

CSV serializer xử lý dấu phẩy, quote và newline theo CSV grammar. Nó không tự bảo vệ spreadsheet khỏi formula injection.

Nếu output hướng tới spreadsheet:
- Xác định consumer thực tế và policy của sản phẩm.
- Áp dụng biện pháp neutralize formula theo hướng dẫn đã kiểm thử với spreadsheet mục tiêu.
- Giữ dữ liệu gốc riêng nếu cần kiểm toán.
- Không coi CSV quoting là formula protection.
- Test trên ứng dụng spreadsheet thực tế.

Không áp dụng biến đổi spreadsheet cho mọi CSV machine-to-machine nếu nó làm sai dữ liệu contract; hãy phân biệt định dạng dành cho máy và export dành cho người dùng.

## 13. Giới hạn kích thước và cấu trúc payload

Message lớn hoặc sâu có thể gây cạn tài nguyên ở producer, broker và consumer.

Giới hạn theo contract:

- Tổng kích thước bytes sau serialization.
- Số field trong object.
- Độ dài string.
- Số phần tử array.
- Độ sâu nested object.
- Số lượng binary attachment.
- Kích thước sau và trước compression.
- Thời gian serialize/deserialize.
- Số lần retry và tổng thời gian giữ message.

Không cắt chuỗi JSON/XML hoặc bytes nhị phân để ép payload vào giới hạn. Việc cắt có thể làm message không hợp lệ hoặc thay đổi semantics. Nếu payload quá lớn, dùng object storage có quyền truy cập riêng và gửi reference có kiểm soát, hoặc thiết kế chunking theo giao thức.

Compression bomb thường liên quan đến consumer giải nén: giới hạn kích thước giải nén và tỷ lệ nén. Serializer không giải quyết giới hạn đó.

## 14. Lỗi serialization và xử lý publish

Serialization có thể thất bại vì circular reference, kiểu không hỗ trợ, schema mismatch, thiếu field hoặc dữ liệu vượt giới hạn.

Quy tắc:

- Validate trước khi serialize.
- Xử lý exception có kiểm soát.
- Không publish payload rỗng hoặc một phần.
- Không tự fallback sang format khác mà consumer không biết.
- Ghi operation/event ID và mã lỗi, không log toàn payload nhạy cảm.
- Phân biệt lỗi dữ liệu vĩnh viễn với lỗi broker tạm thời.
- Không retry vô hạn lỗi serialization deterministic.
- Dùng dead-letter hoặc quarantine theo policy khi message không hợp lệ.
- Bảo đảm idempotency nếu retry publish có thể tạo bản sao.

Nếu serialization thành công nhưng publish thất bại, quản lý transaction/outbox theo kiến trúc. Không giả định message đã tới broker chỉ vì serializer trả bytes.

### 14.1 Transactional outbox

Trong hệ thống cần đồng bộ thay đổi database và event, transactional outbox có thể ghi event record cùng transaction nghiệp vụ. Một publisher riêng đọc outbox, serialize theo contract và gửi broker.

Outbox record vẫn phải được validate và serialize. Nếu schema mới không tương thích với event cũ đang chờ, publisher cần có chiến lược xử lý version thay vì ép dữ liệu qua serializer mới một cách âm thầm.

## 15. Không dùng serializer để thực thi object tùy ý

Tránh cơ chế deserialize có thể khởi tạo class, gọi constructor, setter hoặc hook tùy ý từ payload không tin cậy. Một số serializer tổng quát hoặc định dạng object native có tính năng polymorphic type metadata có thể tạo rủi ro khi consumer deserialize dữ liệu từ nguồn không đáng tin.

Ưu tiên:
- Schema dữ liệu rõ ràng.
- Plain data object/record.
- Type allowlist.
- Không bật polymorphic typing mặc định.
- Không deserialize native object graph từ nguồn không tin cậy.
- Validate type discriminator nếu hợp đồng cần.
- Giới hạn class/subtype có thể được tạo.

Dù bài học tập trung vào output serializer của producer, lựa chọn định dạng và metadata phải xét cả consumer. Payload do producer phát có thể được nhiều service hoặc hệ thống bên ngoài nhận.

## 16. Kiểm thử serializer và payload

Test phải xác nhận bytes được tạo đúng theo contract và consumer có thể đọc lại.

### 16.1 Unit test

- Dấu nháy, backslash, newline và control character.
- Unicode tiếng Việt, ký tự kết hợp và supplementary characters.
- Null, missing và optional field.
- Số nguyên lớn, decimal và timestamp.
- Array rỗng, nested object và giá trị biên.
- Kiểu không hỗ trợ, circular reference và invalid value.
- Unknown field và field nội bộ bị cấm.
- Payload vượt giới hạn bytes.
- XML namespace, text và attribute escaping.
- Binary serializer với schema version chính xác.

### 16.2 Round-trip và cross-language test

- Serialize bằng producer runtime.
- Deserialize bằng consumer runtime/ngôn ngữ khác.
- So sánh dữ liệu theo semantics, không chỉ chuỗi format.
- Kiểm tra default, null, missing và enum.
- Kiểm tra bytes UTF-8 hoặc binary framing.
- Kiểm tra schema ID/version.
- Kiểm tra chữ ký trên đúng bytes/canonical representation.
- Test message cũ với consumer mới và message mới với consumer cũ theo compatibility policy.

Round-trip trong cùng một thư viện chưa đủ. Producer và consumer có thể cùng mắc một giả định sai; cross-language test giúp phát hiện khác biệt encoding và schema.

### 16.3 Integration test với broker

- Publish message thực tế vào topic/queue test.
- Consumer đọc đúng content type và schema.
- Broker metadata và payload không mâu thuẫn.
- Retry không tạo side effect trùng ngoài policy.
- Message lỗi đi vào dead-letter/quarantine đúng cách.
- Message quá lớn bị từ chối có kiểm soát.
- Không có secret hoặc field nội bộ trong payload.
- Log không ghi raw payload nhạy cảm.
- Schema registry unavailable được xử lý theo policy.

### 16.4 Kiểm thử dependency

- Kiểm tra version serializer đang dùng.
- Theo dõi security advisory và CVE.
- Khóa dependency qua lockfile hoặc dependency management.
- Quét transitive dependencies.
- Có lịch nâng cấp và test tương thích.
- Không giữ thư viện tự fork không được cập nhật nếu không có ownership rõ.
- Kiểm tra release artifact dùng đúng version đã được test.

## 17. Các lỗi triển khai thường gặp

- **Tự ghép JSON/XML bằng nối chuỗi:** ký tự đặc biệt có thể phá cấu trúc.
- **Dùng regex để escape định dạng:** không triển khai đầy đủ grammar.
- **Dùng serializer không còn được duy trì:** bỏ lỡ bản vá và thay đổi chuẩn.
- **Serialize entity nội bộ:** field secret hoặc metadata mới có thể lọt ra.
- **Tin type annotation compile-time:** không thay runtime validation.
- **Không xác định UTF-8:** producer và consumer có thể giải mã khác nhau.
- **Chuyển binary bytes thành UTF-8 string:** làm hỏng payload.
- **Dùng Base64 thay encryption:** chỉ đổi biểu diễn, không giữ bí mật.
- **Dùng JSON serializer làm HTML encoder:** sai context ở nơi render tiếp theo.
- **Không quy định decimal/timestamp:** mất chính xác hoặc sai timezone.
- **Ký object trước khi serialize rồi serialize lại:** bytes ký có thể khác bytes gửi.
- **Đổi schema không theo compatibility policy:** consumer cũ có thể parse sai hoặc bỏ field quan trọng.
- **Bật polymorphic deserialization rộng:** consumer có thể khởi tạo type ngoài allowlist.
- **Cắt payload quá lớn:** tạo message hỏng hoặc mất dữ liệu.
- **Retry lỗi serialization vô hạn:** lặp lại lỗi deterministic và gây backlog.
- **Chỉ test round-trip cùng runtime:** bỏ sót khác biệt giữa ngôn ngữ/driver.

## 18. Checklist trước khi phát hành

- [ ] Định dạng message và schema được công bố rõ.
- [ ] Serializer được duy trì, có tài liệu và bản vá bảo mật.
- [ ] Dependency version được khóa và quét advisory.
- [ ] Không tự ghép JSON, XML hoặc binary payload.
- [ ] Payload được validate runtime trước khi serialize.
- [ ] Event DTO dùng allowlist, không serialize entity nội bộ.
- [ ] JSON xử lý undefined, BigInt, decimal, date và number range rõ ràng.
- [ ] XML dùng builder/serializer, namespace và encoding nhất quán.
- [ ] Binary serializer dùng generated/runtime API chính thức.
- [ ] UTF-8 hoặc binary encoding được quy định và kiểm tra trên wire.
- [ ] Content type, schema ID/version và message metadata nhất quán.
- [ ] Không dùng Base64 thay encryption hoặc JSON escaping thay HTML encoding.
- [ ] Signing/MAC áp dụng trên bytes hoặc canonical form đúng đặc tả.
- [ ] Schema evolution có compatibility policy và rollout plan.
- [ ] Unknown enum/field có chính sách an toàn.
- [ ] Payload size, depth, string và collection có giới hạn.
- [ ] Không bật unsafe polymorphic deserialization.
- [ ] Lỗi serialization không publish payload một phần hoặc retry vô hạn.
- [ ] Log không chứa raw payload nhạy cảm.
- [ ] Có unit, round-trip, cross-language và broker integration tests.
- [ ] Artifact phát hành dùng đúng serializer version đã kiểm thử.

## Kết luận

Encode payload an toàn bằng serializer được duy trì bắt đầu từ một hợp đồng message rõ ràng. Hãy validate dữ liệu runtime, tạo DTO theo allowlist và dùng serializer chuyên dụng cho JSON, XML hoặc định dạng nhị phân. Không tự ghép payload, không nhầm serialization với validation, escaping HTML, encryption hay signing. Quy định UTF-8/bytes, kiểu số, timestamp, schema version và giới hạn kích thước; kiểm thử producer-consumer qua nhiều runtime và broker thực tế. Quản lý dependency và schema evolution như một phần của bảo mật. Payload chỉ nên được publish khi cấu trúc, encoding và semantics đều phù hợp với contract đã công bố.
