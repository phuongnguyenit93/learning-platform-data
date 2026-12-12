# Chọn format dữ liệu có schema rõ ràng

Serialization chuyển dữ liệu trong ứng dụng thành representation để lưu trữ hoặc truyền qua mạng; deserialization phân tích representation đó thành cấu trúc mà chương trình có thể sử dụng. Nếu format quá linh hoạt, parser không được kiểm soát hoặc schema không rõ ràng, dữ liệu đầu vào có thể tạo object ngoài dự kiến, làm sai kiểu, gây tiêu thụ tài nguyên quá mức hoặc kích hoạt hành vi nguy hiểm trong thư viện deserialization.

**Chọn format dữ liệu có schema rõ ràng** nghĩa là chọn format có grammar được xác định, mô hình dữ liệu có thể kiểm tra, quy tắc versioning và parser được duy trì. Hệ thống cần biết trường nào được phép, kiểu dữ liệu nào hợp lệ, giới hạn kích thước/độ sâu ra sao và cách xử lý dữ liệu không tương thích. Schema giúp các bên hiểu cùng một hợp đồng dữ liệu; nó không tự chứng minh nguồn gửi đáng tin, không cấp quyền và không làm một parser nguy hiểm trở nên an toàn.

Với API công khai, JSON kết hợp JSON Schema thường dễ quan sát và tương thích. Với giao tiếp service-to-service hoặc event có schema quản lý chặt, Protocol Buffers hoặc Avro có thể phù hợp hơn. CBOR hữu ích khi cần biểu diễn nhị phân gọn, còn XML/XSD phù hợp với hệ thống đã có hợp đồng XML hoặc cần namespace và cấu trúc tài liệu. Dù chọn format nào, hãy tránh native object serialization có thể khôi phục class tùy ý hoặc kích hoạt constructor/gadget trong quá trình deserialize.

## 1. Format, schema và parser là ba thành phần khác nhau

Một hệ thống an toàn cần xác định riêng ba lớp:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Data format | Quy định cách biểu diễn byte hoặc text, token và cấu trúc | JSON, XML, Protocol Buffers, Avro, CBOR |
| Schema/contract | Quy định trường, kiểu, required/optional, enum, giới hạn và version | JSON Schema, `.proto`, Avro schema, XSD, CDDL |
| Parser/serializer | Chuyển representation thành cấu trúc trong runtime và ngược lại | JSON parser, protobuf runtime, Avro decoder, XML parser |

Format có grammar chuẩn không đồng nghĩa mọi payload đều hợp lệ. Schema hợp lệ không đồng nghĩa parser được cấu hình an toàn. Parser chạy thành công không đồng nghĩa dữ liệu đáp ứng quy tắc nghiệp vụ.

Một pipeline thường có các bước:

1. Giới hạn byte, số header và thời gian nhận dữ liệu trước khi buffer toàn bộ body.
2. Kiểm tra `Content-Type`, encoding và protocol version theo hợp đồng endpoint.
3. Parse bằng thư viện được duy trì, có giới hạn tài nguyên và không bật tính năng nguy hiểm không cần thiết.
4. Validate cấu trúc theo schema server tin cậy.
5. Ánh xạ sang DTO/command chỉ chứa trường endpoint cho phép.
6. Thực hiện business validation, authentication và authorization.
7. Serialize response bằng thư viện chuẩn và schema/response DTO tương ứng.

Không bỏ qua một bước chỉ vì bước trước đã thành công. Ví dụ, JSON parse thành object chỉ chứng minh cú pháp JSON hợp lệ; JSON Schema pass chỉ chứng minh cấu trúc khớp schema; authorization vẫn phải xác minh principal có quyền trên resource cụ thể.

## 2. Vì sao schema rõ ràng giúp giảm rủi ro?

Schema tạo một ranh giới có thể kiểm tra giữa dữ liệu ngoài và mô hình nội bộ. Khi schema được định nghĩa theo từng endpoint/message, ứng dụng có thể từ chối hoặc xử lý có chủ đích:

- Trường không biết hoặc trường không được phép trong thao tác hiện tại.
- Kiểu dữ liệu sai, giá trị vượt miền, chuỗi quá dài hoặc array quá lớn.
- Field bắt buộc bị thiếu, nullable bị hiểu nhầm hoặc enum không được hỗ trợ.
- Nested object có trường đặc quyền hoặc cấu trúc lồng quá sâu.
- Version cũ/mới không tương thích với consumer.
- Payload không khớp `Content-Type` hoặc schema registry đã chọn.

Schema cũng làm rõ contract giữa producer và consumer, hỗ trợ code generation, review thay đổi và kiểm thử compatibility. Tuy nhiên, schema không thể thay thế việc giới hạn tài nguyên parser, kiểm tra quyền, bảo vệ secret hoặc xử lý output theo context.

### 2.1. Schema phải do hệ thống chọn

Không để request tự quyết định schema được tải từ URL hoặc file path. Một XML có thể chứa `xsi:schemaLocation`; một payload có thể gửi schema URL trong metadata; một message có thể tự khai báo class/type. Những giá trị đó không được dùng để tải hoặc chọn định nghĩa tùy ý.

Endpoint nên gắn với schema/version đã cấu hình ở server hoặc registry có kiểm soát. Nếu schema có import/include, resolver chỉ được phép truy cập nguồn đã allowlist. Việc thay đổi schema cần qua review và rollout có kiểm soát.

### 2.2. Schema validation không phải authorization

Một schema có thể cho phép `role` là enum `reader`, `editor`, `admin`; điều đó chỉ xác nhận giá trị thuộc tập cú pháp. Nó không có nghĩa caller được tự chọn `admin`. Tương tự, `tenantId`, `ownerId`, `accountId` hoặc `approved=true` có thể đúng kiểu nhưng không được tin làm nguồn phân quyền.

Lấy principal từ session/token/mTLS đã xác minh. Xác định resource trong phạm vi tenant của principal. Kiểm tra action và field-level permission ở phía server. Ánh xạ trường server-owned từ context hoặc workflow, không từ payload.

## 3. So sánh các format có schema

Không có format tốt nhất cho mọi hệ thống. Hãy chọn dựa trên khả năng tương thích, hiệu năng, khả năng quan sát, tooling, kích thước, yêu cầu ký/xác minh và năng lực vận hành.

| Format | Schema/contract thường dùng | Điểm mạnh | Rủi ro/điểm cần kiểm soát |
|---|---|---|---|
| JSON | JSON Schema, OpenAPI hoặc contract tương đương | Dễ đọc, phổ biến với web API, tooling rộng | Duplicate key, number precision, coercion/defaults và parser resource limits |
| Protocol Buffers | `.proto` và generated code | Binary gọn, typed, field number hỗ trợ evolution | Quản lý field number/reserved, unknown fields và compatibility giữa runtime |
| Avro | Writer/reader schema, schema registry | Phù hợp event/data pipeline, schema resolution rõ | Schema registry/version policy, compatibility và union/default semantics |
| CBOR | CDDL hoặc schema ứng dụng | Binary representation linh hoạt, phù hợp thiết bị/IoT | Cần profile rõ về map key, tag, duplicate key, deterministic encoding và parser limits |
| XML | XSD, namespace-aware contract | Hệ sinh thái enterprise, namespace và cấu trúc tài liệu | XXE, external schema/DTD, entity expansion và parser complexity |

### 3.1. JSON và JSON Schema

JSON dễ tích hợp với HTTP API và có thể mô tả bằng JSON Schema. Schema định nghĩa `type`, `properties`, `required`, `enum`, `minimum`, `maximum`, `minLength`, `maxLength`, `items` và các ràng buộc cấu trúc khác.

Ưu điểm là contract dễ review, có thể dùng ở nhiều ngôn ngữ và phù hợp với OpenAPI. Hạn chế là JSON bản thân không mang schema bắt buộc; hai phía phải thống nhất schema/version. Parser cũng cần xử lý duplicate object key, number range, depth và payload size rõ ràng.

### 3.2. Protocol Buffers

Protocol Buffers dùng schema `.proto` để định nghĩa message, field number, scalar type, enum, nested message và repeated field. Generated code giúp producer/consumer có kiểu dữ liệu nhất quán và binary encoding thường nhỏ hơn JSON.

Field number là một phần của wire contract. Không tái sử dụng number đã dùng cho field khác; khi xóa field, đánh dấu number/name là `reserved` để tránh payload cũ bị diễn giải nhầm. Thay đổi `string` thành `int32` hoặc thay đổi semantics mà không xét compatibility có thể làm dữ liệu cũ bị đọc sai dù parser không báo lỗi.

Unknown field có thể được giữ hoặc bỏ tùy runtime/API và quá trình chuyển đổi. Không giả định mọi implementation đều xử lý giống nhau; kiểm thử hành vi trên phiên bản runtime thực tế. Schema vẫn không ngăn mass assignment nếu ứng dụng map mọi field vào entity có quyền ghi rộng.

### 3.3. Avro

Avro thường dùng writer schema để mô tả dữ liệu được serialize và reader schema để consumer đọc. Schema resolution xác định cách reader xử lý field mới/cũ, default và union khi hai version khác nhau. Schema registry có thể quản lý schema ID, version và compatibility policy.

Điểm cần chú ý là schema registry phải được xác thực và giới hạn quyền ghi. Producer không được tự đăng ký schema tùy ý nếu không có quyền. Consumer phải kiểm tra schema ID/version, giới hạn payload và không mặc định tin mọi schema chỉ vì nó tồn tại trong registry.

### 3.4. CBOR và CDDL

CBOR biểu diễn dữ liệu dạng nhị phân với nhiều loại giá trị, tag và map. CDDL có thể mô tả cấu trúc dữ liệu CBOR/JSON. Với hệ thống dùng CBOR, cần quy định rõ profile: tag nào được chấp nhận, map key có kiểu gì, duplicate key xử lý ra sao, độ sâu và số phần tử tối đa.

Nếu cần chữ ký hoặc hash trên representation, phải thống nhất deterministic/canonical encoding. Hai payload có thể mang ý nghĩa tương đương nhưng byte serialization khác nhau nếu map key order hoặc encoding khác. Không tự giả định parser nào cũng tạo cùng byte representation.

### 3.5. XML và XSD

XML/XSD phù hợp khi hệ thống cần namespace, tài liệu phức tạp hoặc tích hợp legacy/enterprise. XSD có thể mô tả element, attribute, type, sequence, occurrence, enumeration và một số ràng buộc định danh.

Parser XML cần được cấu hình chống XXE: tắt DTD/external entity và XInclude nếu không cần, cấm tải schema ngoài và giới hạn entity expansion, độ sâu cùng kích thước. Chọn XSD từ nguồn server tin cậy; không tải schema URL do request chỉ định. Schema validation không chứng minh principal có quyền thực hiện action trong tài liệu.

## 4. Tránh native object serialization không an toàn

Một số ngôn ngữ có cơ chế serialize object runtime trực tiếp, ví dụ Java native serialization, Python `pickle` hoặc PHP `unserialize` với object. Các format này có thể khôi phục class/object phức tạp, gọi hook/constructor hoặc kích hoạt method trong quá trình deserialize. Khi input đến từ nguồn không tin cậy, gadget chain trong dependency có thể dẫn tới thực thi mã, truy cập file hoặc hành vi ngoài dự kiến.

Không deserialize native object từ request, cookie, queue hoặc file upload do người dùng kiểm soát. Ưu tiên format dữ liệu đơn giản với schema rõ ràng như JSON/Protobuf/Avro/CBOR và ánh xạ sang DTO có kiểu. Nếu một hệ thống legacy bắt buộc dùng native serialization, cần trust boundary rất chặt, xác thực tính toàn vẹn/nguồn gửi, allowlist class cụ thể nếu runtime hỗ trợ và kế hoạch loại bỏ; không coi chữ ký số là thay thế cho kiểm tra parser/gadget.

### 4.1. Không để payload chọn class/type tùy ý

Tránh metadata như `@class`, `$type`, `__type`, `className` hoặc type discriminator do client điều khiển để yêu cầu runtime khởi tạo một class tùy ý. Nếu polymorphism là nhu cầu thực, dùng discriminator enum/union giới hạn trong schema và mapping rõ ràng sang một tập DTO được phép.

Ví dụ, API thanh toán có thể chấp nhận `paymentMethod` thuộc `card`, `bank_transfer` hoặc `wallet`; server ánh xạ từng lựa chọn sang handler cụ thể sau authentication và authorization. Không dùng tên class đầy đủ do client gửi để reflection instantiate.

### 4.2. Schema không làm mọi object an toàn

Một object có thể đúng schema nhưng vẫn chứa path traversal, URL nội bộ, biểu thức, template hoặc command nguy hiểm. Schema kiểm tra shape/type; từng field vẫn cần validation theo ngữ nghĩa và context sử dụng. Trước khi dùng giá trị làm URL, file path, SQL parameter, shell argument hoặc HTML output, áp dụng cơ chế bảo vệ đúng cho sink đó.

## 5. Ví dụ JSON Schema cho một API có allowlist

Ví dụ sau mô tả request tạo địa chỉ. Schema chỉ nhận các trường client được phép gửi; trường server-owned như `ownerId`, `tenantId`, `verified` hoặc `createdAt` không thuộc contract.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/profile-address-create.json",
  "type": "object",
  "additionalProperties": false,
  "required": ["street", "city", "postalCode"],
  "properties": {
    "street": { "type": "string", "minLength": 1, "maxLength": 120 },
    "city": { "type": "string", "minLength": 1, "maxLength": 80 },
    "postalCode": { "type": "string", "minLength": 3, "maxLength": 16 },
    "label": { "type": "string", "maxLength": 40 }
  }
}
```

`additionalProperties: false` yêu cầu validator từ chối key không khai báo. Nếu API cần bỏ qua trường lạ để tương thích, phải chọn policy khác một cách có chủ đích và vẫn chỉ ánh xạ field allowlist vào command. Không bỏ qua unknown field rồi merge toàn bộ object vào entity.

### 5.1. Validate trong ứng dụng

Ví dụ TypeScript với Ajv:

```ts
import Ajv from 'ajv';

const ajv = new Ajv({
  strict: true,
  allErrors: true,
  coerceTypes: false,
  useDefaults: false,
  removeAdditional: false
});

const validateAddress = ajv.compile(addressSchema);

function parseAddressRequest(rawBody: unknown): CreateAddressInput {
  if (!validateAddress(rawBody)) {
    throw new BadRequestError('request does not match the address schema');
  }

  const input = rawBody as CreateAddressInput;
  return {
    street: input.street,
    city: input.city,
    postalCode: input.postalCode,
    label: input.label
  };
}
```

Ví dụ giả định `addressSchema` là schema server quản lý và `CreateAddressInput` được định nghĩa tương ứng. Tắt coercion/default/removal ngầm giúp validator không âm thầm biến đổi hoặc bỏ trường ngoài hợp đồng. Ứng dụng vẫn cần giới hạn body trước khi parse JSON và dùng parser có khả năng từ chối duplicate key nếu duplicate key không được phép.

Sau validation, lấy `ownerId` và `tenantId` từ principal đã xác thực, kiểm tra quyền tạo địa chỉ trong tenant đó, rồi gọi service bằng command tường minh. Không dùng `rawBody` hoặc object parse trực tiếp để cập nhật entity.

## 6. Duplicate key, number precision và parser ambiguity

Schema validation thường chạy sau khi parser đã tạo object. Nếu format cho phép nhiều cách biểu diễn một giá trị hoặc parser tự giải quyết ambiguity, schema có thể không còn thấy representation ban đầu.

### 6.1. Duplicate JSON object keys

RFC JSON khuyến nghị tên member trong object nên duy nhất; khi key lặp, hành vi giữa parser có thể khác nhau. Một số parser giữ giá trị cuối, một số công cụ có thể báo lỗi hoặc giữ nhiều occurrence. Nếu proxy/WAF kiểm tra key đầu nhưng application parser dùng key cuối, validation và thực thi có thể không đồng nhất.

Với API nhạy cảm, dùng parser có chế độ từ chối duplicate key hoặc kiểm tra raw token stream trước khi tạo object. Không dựa vào `JSON.parse()` trong JavaScript để phát hiện duplicate key vì sau parse, object đã không còn thông tin về các occurrence trùng. Kiểm thử cùng payload qua gateway, validator và application parser.

### 6.2. Number range và precision

JSON number không gắn sẵn miền integer/decimal của ngôn ngữ đích. Một giá trị lớn có thể vượt safe integer của JavaScript hoặc bị làm tròn; decimal tiền tệ có thể mất độ chính xác nếu chuyển sang floating point. Schema có `minimum`, `maximum` hoặc `multipleOf` nhưng ứng dụng phải parse bằng kiểu số phù hợp.

Với ID lớn hoặc số nguyên cần chính xác, cân nhắc biểu diễn dưới dạng string có grammar rõ ràng. Với tiền, dùng decimal type/fixed-point integer theo đơn vị nhỏ nhất và kiểm tra range. Không để một parser làm tròn rồi một service khác dùng giá trị gốc để quyết định nghiệp vụ.

### 6.3. Unicode, normalization và encoding

Quy định charset cho transport (thường UTF-8 với JSON) và từ chối encoding không được hỗ trợ. Nếu một field được so sánh như identifier, username hoặc key, xác định chính sách Unicode normalization/case folding ở một nơi duy nhất. Không normalize tùy tiện sau khi authorization hoặc signature đã kiểm tra một representation khác.

Canonicalization cần được áp dụng trước các phép kiểm tra phụ thuộc biểu diễn, theo một contract nhất quán. Giữ raw representation khi cần audit, nhưng không dùng raw và canonical value lẫn lộn cho routing, lookup hoặc authorization.

## 7. Giới hạn parser và chống resource exhaustion

Schema có thể giới hạn `maxLength`, array size hoặc nesting trong dữ liệu logic, nhưng parser đã phải tiêu thụ tài nguyên để đọc và tạo cấu trúc trước khi validator chạy. Vì vậy, giới hạn phải được áp dụng ở nhiều lớp:

- Request body bytes trước khi buffer toàn bộ.
- Header size, số header và thời gian đọc request.
- Độ sâu nesting, số node/member, độ dài string và số phần tử array.
- Số lượng object/record trong một batch hoặc message.
- Thời gian parse/validate và bộ nhớ sử dụng.
- Kích thước sau giải nén nếu payload dùng compression.
- Số lượng lỗi validation được thu thập; tránh `allErrors` tạo output rất lớn với payload độc hại.

Với JSON rất lớn, cân nhắc streaming parser và xử lý record theo batch. Với XML, tắt external entity/DTD không cần thiết và giới hạn expansion. Với Protobuf/Avro/CBOR, cấu hình parser/runtime theo giới hạn message, recursion và collection mà implementation cung cấp. Không giả định binary format tự động chống DoS.

## 8. Versioning và schema evolution

Schema thay đổi theo thời gian. Producer và consumer có thể được triển khai không đồng thời, nên cần quy tắc compatibility rõ ràng.

### 8.1. Quy tắc thay đổi an toàn

- Thêm field optional thường dễ tương thích hơn thêm field required.
- Không đổi ý nghĩa hoặc kiểu field hiện có mà không có version/migration plan.
- Không tái sử dụng field number trong Protocol Buffers.
- Định nghĩa default và union resolution rõ với Avro.
- Xác định cách xử lý unknown field của từng runtime và version.
- Giữ contract endpoint/version tách biệt khi semantics thay đổi lớn.
- Kiểm thử producer mới với consumer cũ và ngược lại.

Backward compatibility và forward compatibility không giống nhau. Một consumer cũ có thể bỏ qua field mới nhưng producer cũ không thể tạo field mà consumer mới yêu cầu. Chính sách registry cần chỉ rõ loại compatibility được enforce và phạm vi subject/topic.

### 8.2. Unknown field policy

Tùy format, unknown field có thể bị từ chối, bỏ qua hoặc giữ lại. Quyết định phụ thuộc mục tiêu compatibility và security boundary:

| Tình huống | Hành vi phù hợp |
|---|---|
| Public write API có nguy cơ mass assignment | Thường từ chối unknown field để phát hiện client gửi sai hoặc overpost |
| Event consumer cần forward field mới mà không hiểu | Có thể giữ unknown field nếu runtime/contract hỗ trợ và dữ liệu được bảo vệ đúng |
| Endpoint có trường server-owned | Không nhận trường đó vào write DTO; từ chối hoặc bỏ qua theo contract nhưng tuyệt đối không bind vào entity |
| Signed/canonical payload | Dùng schema/version và canonicalization đã thống nhất; không loại field âm thầm sau khi xác minh chữ ký |

Không dùng một chính sách unknown field toàn cục cho mọi endpoint. Hành vi phải được công bố và kiểm thử ở producer, gateway, consumer và persistence layer.

### 8.3. Schema registry và supply chain

Nếu dùng schema registry, xác thực service được phép đăng ký hoặc thay đổi schema, kiểm soát quyền đọc theo subject/topic và ghi audit cho thay đổi. Pin hoặc xác minh schema ID/version mà consumer hỗ trợ. Không tải schema từ URL trong payload; không thực thi code generation từ schema chưa review trong pipeline build.

Schema là một phần của supply chain: một schema độc hại hoặc thay đổi không tương thích có thể làm consumer crash, diễn giải sai dữ liệu hoặc mở rộng field được chấp nhận. Quản lý schema như source code có review, version, test và quy trình release.

## 9. Chữ ký, hash và canonical serialization

Nếu dữ liệu được ký hoặc băm, producer và consumer phải thống nhất representation được bảo vệ. Hai object có cùng ý nghĩa có thể serialize thành byte khác nhau do thứ tự map key, whitespace, number formatting, Unicode hoặc default fields. Hash/signature trên raw bytes chỉ xác minh đúng representation byte đó.

Với JSON, không tự giả định stringify của mọi runtime tạo byte giống nhau. Nếu cần ký JSON, chọn một canonicalization scheme được chuẩn hóa và dùng implementation tương thích ở cả hai phía. Với CBOR, dùng deterministic encoding profile khi yêu cầu chữ ký/hash. Với XML, dùng XML Signature và canonicalization theo chuẩn, đồng thời xác định chính xác node được ký.

Chữ ký hợp lệ chỉ hỗ trợ xác minh tính toàn vẹn và nguồn ký theo trust policy. Nó không chứng minh principal có quyền thực hiện nghiệp vụ. Sau khi xác minh signature, vẫn cần schema validation, replay protection, audience/recipient checks và authorization.

Không canonicalize sau khi kiểm tra chữ ký rồi xử lý một object khác với object đã xác minh. Parser và canonicalizer phải nhất quán; tránh signature wrapping hoặc chọn nhầm node cùng tên trong XML.

## 10. Chọn format theo bối cảnh

Một cách lựa chọn thực tế:

| Bối cảnh | Lựa chọn thường phù hợp | Lý do và điều kiện |
|---|---|---|
| Public REST API | JSON + JSON Schema/OpenAPI | Dễ debug và tích hợp; cần strict validation, duplicate-key policy và body limits |
| Service-to-service hiệu năng cao | Protobuf + `.proto` | Typed, binary, code generation; cần quản lý field number và compatibility |
| Event streaming/data lake | Avro + schema registry | Writer/reader schema resolution và compatibility; registry cần access control |
| Thiết bị/IoT hoặc constrained network | CBOR + CDDL/profile | Binary compact; phải định nghĩa tags, deterministic encoding và parser limits |
| Enterprise/legacy document integration | XML + XSD | Namespace và schema tooling; parser phải chống XXE và external resource loading |
| Cấu hình nội bộ | JSON/YAML theo parser an toàn và schema rõ | Không cho cấu hình không tin cậy tạo object/class tùy ý hoặc gọi constructor |

Không chọn binary format chỉ vì nghĩ nó an toàn hơn text. Một protobuf message vẫn có thể chứa URL độc hại, IDOR target hoặc dữ liệu vượt hạn mức; một JSON API vẫn có thể an toàn nếu parser, schema, mapping và authorization đúng. Hãy chọn format mà đội có thể vận hành, kiểm thử và nâng cấp an toàn.

## 11. Checklist triển khai

- [ ] Format có grammar chuẩn và parser được duy trì.
- [ ] Schema/contract được quản lý ở server hoặc registry tin cậy, có version rõ.
- [ ] Mỗi endpoint/message dùng schema phù hợp, không dùng một entity chung cho mọi thao tác.
- [ ] `Content-Type`, charset, protocol version và compression được kiểm tra.
- [ ] Body bytes, header, depth, string, array, record count và parse time có giới hạn.
- [ ] Parser từ chối hoặc xử lý rõ duplicate key, malformed encoding và ambiguity.
- [ ] Không deserialize native object/class tùy ý từ nguồn không tin cậy.
- [ ] Polymorphic type discriminator chỉ chọn từ union/enum allowlist.
- [ ] Schema validation được tách khỏi business validation, authentication và authorization.
- [ ] DTO/command allowlist ngăn mass assignment; field server-owned lấy từ server context.
- [ ] Unknown field policy được định nghĩa theo endpoint và format.
- [ ] Version evolution có compatibility test hai chiều và migration plan.
- [ ] Schema registry có authentication, authorization, audit và review.
- [ ] Nếu ký/hash, canonical serialization được chuẩn hóa và xác minh trước khi xử lý.
- [ ] Response được serialize bằng thư viện chuẩn; output encoding được áp dụng theo sink tiếp theo.
- [ ] Có test malformed payload, oversized/deep input, duplicate keys, unknown fields, schema mismatch và parser version.

Format dữ liệu có schema rõ ràng giúp các bên thống nhất cấu trúc, kiểu, version và cách xử lý dữ liệu không tương thích. JSON Schema, Protobuf, Avro, CDDL và XSD đều có chỗ phù hợp; lựa chọn nên dựa trên bối cảnh và khả năng vận hành. Bảo mật còn phụ thuộc parser an toàn, giới hạn tài nguyên, mapping allowlist, canonicalization nhất quán và authorization phía server. Tránh native object deserialization từ input không tin cậy và không nhầm schema validation với bằng chứng rằng dữ liệu hoặc người gửi được phép thực hiện hành động.
